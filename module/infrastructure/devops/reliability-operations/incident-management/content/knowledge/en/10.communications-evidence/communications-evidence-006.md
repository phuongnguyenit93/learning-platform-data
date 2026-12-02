# Liên kết commit, bản triển khai, cấu hình và thay đổi hạ tầng

Một báo động lỗi HTTP 5xx xuất hiện ngay sau đợt phát hành. Trong kênh ứng phó có người hỏi “commit nào vừa lên?”, người khác nói “CI/CD báo deploy xanh”, còn kỹ sư trực thấy một nhóm pod vẫn chạy image cũ. Cùng lúc đó, feature flag vừa được bật, policy của load balancer bị chỉnh và cơ sở dữ liệu đang thay đổi số kết nối. Nếu ghi đơn giản “lỗi do release mới”, đội có thể rollback nhầm thành phần và bỏ qua thay đổi thực sự ảnh hưởng đến luồng người dùng.

Trong mô-đun **DEVOPS_INCIDENT_MANAGEMENT**, người học xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra và giảm thiểu đến xác nhận khôi phục. Truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó đều dựa trên bằng chứng về **điều gì đã thay đổi trong hệ thống, thay đổi đó thực sự có hiệu lực tại đâu, vào lúc nào và kết quả ra sao**. Bài học thuộc chương **Thông tin và bằng chứng** sẽ hướng dẫn xây dựng chuỗi liên kết giữa mã nguồn, bản phát hành, cấu hình runtime và hạ tầng để điều tra có kiểm chứng.

> **Nguyên tắc:** “Đã merge”, “đã build”, “job deploy thành công”, “tài nguyên đã được cập nhật” và “100% request đang chạy thay đổi mới” là **những sự kiện khác nhau**. Mỗi nhận định cần nguồn, phạm vi, thời gian và trạng thái thực tế. Thay đổi xảy ra trước lỗi là một gợi ý điều tra, **chưa tự chứng minh quan hệ nhân quả**.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt commit, pull request, bản build, artifact, release, deployment, rollout thực tế, cấu hình, feature flag và thay đổi hạ tầng.
2. Tạo chuỗi truy vết từ **commit/PR → build và artifact digest → deployment/run → workload runtime**, kể cả trường hợp một release chứa nhiều commit hoặc một commit đi tới nhiều môi trường.
3. Gắn cấu hình hiệu lực, feature flag, bản IaC, thao tác thủ công và cloud audit event vào **Incident ID**, timeline và evidence log.
4. Xác minh thay đổi **đã được áp dụng** cho đúng môi trường, khu vực, instance và tập người dùng; không chỉ dựa vào trạng thái pipeline.
5. Dựng cửa sổ thay đổi so với khoảng bắt đầu triệu chứng, phân biệt tương quan thời gian với giả thuyết nhân quả.
6. Ghi quyết định rollback, tắt flag hoặc khôi phục cấu hình cùng điều kiện an toàn, owner và phép đo trước/sau.
7. Bảo toàn liên kết và metadata của thay đổi phục vụ bàn giao ca, truyền thông phù hợp, postmortem không đổ lỗi và cải tiến runbook.

## 2. Nhận diện đúng từng loại thay đổi

Trong một nền tảng DevOps, đường đi từ “kỹ sư viết mã” tới “người dùng nhìn thấy hành vi mới” có nhiều chặng. Khi điều tra sự cố, cần gọi tên đúng chặng.

| Đối tượng | Nó xác nhận điều gì? | Nó **không** tự xác nhận điều gì? |
| --- | --- | --- |
| **Commit** | Một snapshot thay đổi trong hệ quản lý mã nguồn, có SHA, tác giả và thời gian commit | Mã đã được build, triển khai hoặc đang phục vụ người dùng |
| **PR/MR và merge** | Thay đổi đã được đề xuất, review/merge vào một nhánh | Commit đã đi vào image hoặc runtime của production |
| **Build/pipeline** | Một job chạy với source revision và cấu hình build cụ thể | Artifact cuối cùng là phiên bản tất cả runtime đang sử dụng |
| **Artifact/image** | Gói thực thi có version và định danh nội dung như container image digest | Artifact đã được triển khai ở mọi vùng |
| **Release** | Một tập artifact/changelog được gắn version hoặc được phê duyệt phát hành | Release đã được bật cho mọi người dùng |
| **Deployment record** | Hệ triển khai đã chạy một lần phát hành trên target nào, trạng thái job ra sao | Mọi pod/instance đã sẵn sàng và nhận traffic mới |
| **Rollout/runtime state** | Workload nào đang chạy version/digest nào, được route traffic ra sao | Một version nhất định là nguyên nhân triệu chứng |
| **Runtime configuration** | Giá trị cấu hình hiệu lực tại service/pod hoặc snapshot theo phiên bản | Config trong Git đã chắc chắn được áp dụng đúng |
| **Feature flag** | Rule, phần trăm rollout và trạng thái bật/tắt của một tính năng | Mọi request đều đi qua cùng một nhánh tính năng |
| **Infrastructure as Code (IaC)** | Desired state của hạ tầng trong repo/plan/apply | Hạ tầng thực tế không có drift hay thao tác ngoài IaC |
| **Cloud/Kubernetes audit event** | Chủ thể nào yêu cầu thay đổi tài nguyên, lúc nào, thông qua API nào | Hành động được phản ánh tức thời tới toàn bộ luồng dữ liệu |
| **Thay đổi dependency** | Phiên bản, endpoint, quyền, policy hoặc trạng thái ở hệ phụ thuộc đã thay đổi | Tác động đó bắt nguồn từ mã của service đang lỗi |

Một commit có thể chứa code chưa được build, trong khi một image đang chạy có thể được build từ nhiều commit. Một release có thể bao gồm thư viện, base image, schema migration và cấu hình build. Vì vậy, **không nối trực tiếp một request lỗi với commit gần nhất theo thời gian** nếu chưa kiểm tra chuỗi provenance.

### 2.1. Phân biệt các mốc “đã xảy ra”

Ví dụ:

| Thời gian UTC giả định | Mốc | Điều cần kiểm chứng |
| --- | --- | --- |
| 09:40 | PR được merge | SHA/branch, review và tập commit thật |
| 09:46 | CI build thành công | Run ID, SHA nguồn, artifact digest |
| 09:51 | CD bắt đầu rollout | Deployment ID, target, strategy, owner |
| 09:54 | Job rollout báo hoàn tất | Đã quan sát đủ ready replicas, image digest, health gates chưa? |
| 09:56 | Ingress bắt đầu route phần lớn traffic vào version mới | Traffic split/canary, region, target thực tế |
| 10:01 | Feature flag bật cho 50% người dùng | Rule version, audience, evaluation time; không nhất thiết mọi request thấy flag |
| 10:04 | Metric checkout 5xx tăng | Query, cửa sổ, phạm vi và timestamp telemetry |

Commit lúc 09:40 không có nghĩa thay đổi bắt đầu tác động lúc 09:40. Ngay cả khi “deploy hoàn tất” lúc 09:54, một số request có thể còn đi qua instance cũ do drain, cache, sidecar, service discovery, routing hoặc session affinity. Feature flag bật 50% cũng có thể phân phối theo user ID, tenant, region hoặc tỷ lệ request. Phải kiểm tra **tập thực sự được tiếp xúc với thay đổi** (*exposure*).

### 2.2. Không phải mọi thay đổi đều nằm trong Git

Các nguyên nhân khả dĩ của một thay đổi hành vi gồm:

- Bật/tắt flag hoặc chỉnh tỷ lệ rollout trong hệ quản lý tính năng.
- Sửa ConfigMap, environment variable, secret reference hoặc dynamic config.
- Thay autoscaling policy, node pool, instance size, storage, load balancer, DNS, firewall hoặc network policy.
- Rotate certificate/credential hoặc cập nhật trust store.
- Thực hiện database schema migration, index change, parameter group, connection pool limit.
- Thay API contract, quota, endpoint hoặc tính sẵn sàng của dependency bên ngoài.
- Chỉnh thay đổi thủ công qua UI/CLI và tạo **configuration drift** ngoài quy trình IaC.
- Rollout tự động của platform component, sidecar, agent hoặc base image.

Một “change search” chỉ nhìn lịch sử merge và deployment của ứng dụng sẽ bỏ lỡ các nguồn này. Phạm vi tìm kiếm phải đi theo **đường đi của request bị lỗi**, không chỉ theo repo mà đội on-call sở hữu.

## 3. Chuỗi liên kết từ mã nguồn tới runtime

Mục tiêu của change provenance là trả lời: “Mã/giá trị nào thực sự xử lý request tại thời điểm lỗi?” Đường truy vết nên có định danh **đọc lại được** và mốc thời gian rõ ràng.

~~~mermaid
flowchart TD
    A["Commit SHA / Pull Request"] --> B["CI build run + source revision"]
    B --> C["Artifact/image digest + build metadata"]
    C --> D["Release manifest + approval"]
    D --> E["Deployment run / target env-region"]
    E --> F["Rollout: version, pod, traffic split"]
    F --> G["Request và telemetry: version/instance/trace ID"]
    H["Config revision / feature flag rule"] --> F
    I["IaC revision / apply event / cloud audit"] --> F
    G --> J["Incident timeline + Evidence IDs"]
    E --> J
    H --> J
    I --> J
~~~

### 3.1. Tại sao cần cả tag và digest?

Container image tag như `checkout-api:2.7.1` là tên dễ đọc, nhưng trong nhiều registry, tag có thể bị dịch chuyển hoặc được build lại. **Image digest** như `sha256:...` định danh nội dung artifact cụ thể. Khi có thể, ghi cả:

- Registry/repository, image tag, image digest.
- Source commit SHA và build run ID được gắn với artifact.
- Build time và thông tin nguồn của base image/dependency nếu hệ thống có sẵn.
- Environment, region, namespace, workload và rollout/deploy ID.
- Image digest **thực tế của container đang chạy**, khác với desired image nếu rollout chưa đồng bộ.

Digest xác định **artifact**, chưa đủ xác định runtime config, secrets, feature flags hoặc hạ tầng. Hai instance có cùng digest vẫn có thể có hành vi khác nhau do cấu hình, dữ liệu, dependency hoặc traffic. Vì vậy, ghi provenance theo chuỗi thay vì chỉ một SHA.

### 3.2. Một commit có thể thuộc nhiều artifact, một artifact có thể chứa nhiều commit

Khi CI build sử dụng source revision từ một nhánh, có thể có cherry-pick, merge commit, submodule, lockfile, generated code hoặc build argument. Hãy lấy **source revision theo build metadata thực tế**, không suy từ “latest commit trên main” tại thời điểm đang điều tra.

Nếu deploy một release bundle gồm ba service, mỗi service cần artifact digest riêng. Nếu có nhiều vùng/cụm, cùng một release có thể rollout lệch thời gian. Khi chỉ một vùng lỗi, câu hỏi “vùng đó có nhận artifact và config nào khác không?” có thể giá trị hơn việc xem toàn bộ changelog.

### 3.3. Chuỗi liên kết tối thiểu cho một thay đổi

Một change record có thể có dạng:

| Lớp | Dữ liệu minh họa |
| --- | --- |
| Source | Repo `platform/checkout`, PR `#842`, merge SHA `9e3f1a...` |
| Build | CI run `build-3172`, source SHA `9e3f1a...` |
| Artifact | Image `checkout-api:2.7.1`, digest `sha256:abc...` |
| Release | Release manifest `rel-20261014-09` |
| Deploy | CD run `deploy-541` tới `prod/sg`, bắt đầu `09:51Z` |
| Runtime | Workload version `2.7.1`, digest trùng artifact; bắt đầu nhận traffic theo quan sát lúc `09:56Z` |
| Config/flag | Config revision `cfg-18`; flag `new-payment-routing` đang bật 50% ở `sg` |
| Incident link | `INC-20261014-042`, evidence `E12`, timeline `T08`, giả thuyết `H03` |

Các ID trên hoàn toàn **giả định**. Khi làm thực tế, không được tự điền digest, link hay thời điểm “first serving” nếu không có dữ liệu từ runtime/ingress/telemetry.

## 4. Mẫu change evidence record có thể dùng lại

Một bản ghi nên tách **thông tin được quan sát**, **trạng thái áp dụng thực tế** và **giả thuyết về sự cố**. Không để bản ghi thay đổi trở thành một kết luận nhân quả không có kiểm chứng.

| Trường | Mục đích |
| --- | --- |
| `incident_id` và `change_id` | Liên kết ổn định giữa sự cố và thay đổi |
| `change_type` | CODE, BUILD, DEPLOY, FEATURE_FLAG, CONFIG, IAC, MANUAL, DEPENDENCY… |
| `what_changed` | Mô tả ngắn nội dung thay đổi mà người đọc hiểu được |
| `source_ref` | Repo/PR/commit, audit event, config revision hoặc IaC run |
| `build_and_artifact` | Build ID, source SHA, digest, version nếu phù hợp |
| `deployment_and_runtime` | CD run, environment/region, trạng thái rollout, exposure |
| `event_times_utc` | Merge/build/deploy/start serving/config effective, theo những mốc thực có |
| `captured_at_utc` | Lúc người điều tra thu thập bằng chứng |
| `scope` | Service, cluster, namespace, region, traffic cohort, tenant nếu có |
| `actor_or_automation` | Ai hoặc hệ thống nào thực hiện thay đổi, không mặc định là thủ phạm |
| `verification_source` | Link pipeline, audit log, runtime query, config snapshot |
| `confidence_and_gaps` | Bằng chứng đã xác nhận đến mức nào, dữ liệu còn thiếu |
| `related_evidence_ids` | Metric, log, trace, timeline, action, decision và hypothesis liên quan |

### 4.1. Ví dụ YAML cho nguồn thay đổi

~~~yaml
incident_id: INC-20261014-042
change_id: CHG-03
change_type: DEPLOY
what_changed: "Checkout API image v2.7.1 rolled out to prod/sg"
source:
  repo: "platform/checkout"
  pr: "PR-842"
  source_commit_sha: "9e3f1a-example"
  build_run_id: "build-3172"
  release_id: "rel-20261014-09"
  deployment_run_id: "deploy-541"
artifact:
  image_tag: "checkout-api:2.7.1"
  image_digest: "sha256:example-digest-from-registry"
scope:
  environment: prod
  region: sg
  workload: checkout-api
event_times_utc:
  merge_at: "2026-10-14T09:40:00Z"
  build_completed_at: "2026-10-14T09:46:00Z"
  deploy_started_at: "2026-10-14T09:51:00Z"
  deploy_completed_at: "2026-10-14T09:54:00Z"
  serving_traffic_from: "2026-10-14T09:56:00Z"
captured_at_utc: "2026-10-14T10:12:00Z"
runtime_verification:
  status: "CONFIRMED_FOR_OBSERVED_INSTANCES"
  reference: "E12: workload imageID plus traffic split"
assumptions_and_gaps:
  - "Chua doi chieu tat ca request da phuc vu tren canary"
  - "Feature flag va runtime config duoc ghi o evidence rieng"
related:
  timeline: [T04]
  hypotheses: [H01]
  decision_ids: [D01]
access: INTERNAL
~~~

Đây là **mẫu minh họa**, không phải schema bắt buộc của công cụ nào. SHA và digest giả trong ví dụ cố ý **không phải giá trị định danh hợp lệ**; ở production phải chép chính xác từ nguồn được xác minh. Nếu thiếu một trường, ghi `UNKNOWN` hoặc bỏ trống có chú thích; không giả lập ID cho đủ bảng.

### 4.2. Phân biệt thời điểm thay đổi và lúc phát hiện thay đổi

Một thay đổi có thể được áp dụng lúc 09:56 nhưng đội chỉ tìm thấy audit event lúc 10:21. Ghi:

- `effective_at_utc`: thời điểm có căn cứ cho rằng thay đổi hiệu lực ở runtime.
- `captured_at_utc`: thời điểm mở và lưu event.
- `recorded_at_utc`: thời điểm Scribe thêm vào tài liệu.
- `source_time_raw` và timezone gốc: cần giữ khi công cụ hiển thị giờ local.

Một log backend chậm ingest không làm thay đổi **thời gian xảy ra sự kiện**. Ngược lại, nếu chưa chắc server clock đồng bộ, cần chú thích clock skew; không xếp các mốc khác host cách vài giây như quan hệ nhân quả đã xác nhận.

## 5. Liên kết commit, PR và bản build

Từ mặt quản lý mã nguồn, một change có thể liên quan nhiều PR, review, squash/cherry-pick và merge. Người điều tra cần trả lời ba câu hỏi:

1. **Thay đổi mã nào?** Repo, PR link, source commit SHA, commit diff, đường dẫn file và mục đích được mô tả.
2. **Artifact nào thực sự được build từ source nào?** CI run, source revision, manifest, dependency lock, digest.
3. **Artifact đó có được triển khai và phục vụ lưu lượng bị lỗi không?** CD run và trạng thái workload/traffic.

### 5.1. Ví dụ truy vấn đọc lịch sử Git

Lệnh mẫu chỉ nhằm **đọc**, giả định đã có quyền vào repository tương ứng:

~~~bash
# Kiểm tra thông tin commit, danh sách file và thời điểm.
git show --no-patch --format=fuller <COMMIT_SHA>
git show --stat --format=short <COMMIT_SHA>

# So sánh hai revision được xác nhận từ build metadata.
git diff --stat <OLD_REVISION>..<NEW_REVISION>
git log --oneline <OLD_REVISION>..<NEW_REVISION>
~~~

Các lệnh này giúp mô tả **code diff**, nhưng tự chúng không trả lời artifact đang chạy ở production có build từ revision nào. Nếu `<COMMIT_SHA>` là SHA từ chat không đối chiếu được với build, hãy ghi nguồn đó là “đang xác minh”.

Không dùng `git log -1 main` tại thời điểm điều tra để tự xác định “đang chạy commit mới nhất”. Đội phải lấy commit từ metadata của build/artifact, vì production có thể đang ở revision cũ, cherry-pick hoặc release branch riêng.

### 5.2. Những chi tiết hay bị bỏ sót

- **Build flags** có thể thay đổi behavior mà source SHA giống nhau.
- Base image, package lock, dependency resolution có thể khác nếu build không hoàn toàn tái lập.
- Database migration, schema change hoặc sidecar được triển khai qua pipeline riêng.
- PR merge không chứng minh tất cả phần code đã bật: feature flag có thể vô hiệu nhánh mới.
- Một change có thể được canary ở 5% traffic; kiểm tra phân nhóm `version` hoặc `flag variant` thay vì chỉ tổng quan.
- Release notes do con người viết có thể thiếu hotfix; artifact manifest và provenance từ pipeline thường giúp xác minh chính xác hơn.

Khi một PR có vẻ đáng ngờ, tạo giả thuyết rõ điều kiện kiểm tra: “Nếu thay đổi xử lý timeout trong commit X gây 5xx, lỗi phải tập trung ở các instance dùng image digest Y khi gọi dependency Z”. Sau đó thu thập metric/log/trace theo version để kiểm tra, không gán nguyên nhân chỉ từ nội dung PR.

## 6. Xác minh deployment và rollout ở môi trường thật

Một pipeline báo `SUCCESS` có thể có nghĩa manifest đã áp dụng, workflow đã chạy xong hoặc rollout health gate đã đạt, tùy công cụ. Cần đọc chính xác semantic của status và xác minh bên **runtime**.

### 6.1. Những thứ cần đối chiếu

| Nguồn | Điều cần xem | Ví dụ giới hạn |
| --- | --- | --- |
| CD release/job | Run ID, source/artifact, environment, target, strategy, started/completed | Job thành công không bảo đảm mọi request đã chuyển |
| Kubernetes Deployment/ReplicaSet | Desired/updated/available replicas, rollout history, image template | Template có thể khác imageID của pod cũ |
| Pod/container state | Image ID/digest, restart count, ready status, node và config refs | Ready không đồng nghĩa một luồng nghiệp vụ thành công |
| Ingress/service mesh/load balancer | Traffic split, backend endpoints, region/route, weight | Route mới chưa chắc nhận đúng tỷ lệ nếu cache/session affinity |
| Application metric/log/trace | Version/instance labels của request thật | Chỉ đúng phần đã instrument và telemetry thu được |
| Synthetic/business checks | Hoàn thành hành trình người dùng qua route đã chọn | Một điểm kiểm thử không đại diện mọi đối tượng |

### 6.2. Ví dụ câu lệnh Kubernetes chỉ đọc

Đoạn dưới minh họa cách **xem trạng thái**, không phải runbook áp dụng cho mọi cluster. Thay placeholders bằng giá trị được xác nhận từ incident:

~~~bash
kubectl -n <NAMESPACE> get deployment <WORKLOAD> -o wide
kubectl -n <NAMESPACE> describe deployment <WORKLOAD>
kubectl -n <NAMESPACE> rollout history deployment/<WORKLOAD>

kubectl -n <NAMESPACE> get pods -l app=<APP_LABEL> -o wide
kubectl -n <NAMESPACE> get pods -l app=<APP_LABEL> -o json
~~~

Khi kiểm tra bản đang chạy, xem `imageID` hoặc container status từ pod thực tế, không chỉ trường template `image`. Tham số revision của Deployment hay lịch sử ReplicaSet giúp định vị quá trình rollout nhưng không tự tương ứng 1:1 với Git commit; cần liên kết qua artifact digest/build metadata.

Kubernetes event có retention hữu hạn, nên link hoặc snapshot event/rollout state khi phù hợp. Không sao chép toàn bộ output `-o json` vào incident document nếu nó có dữ liệu cấu hình nhạy cảm; giữ trích dẫn an toàn trong kho phân quyền.

### 6.3. Canary, blue-green và rolling update

- **Rolling update:** cùng lúc có thể có pod cũ/mới; lưu tỷ lệ updated/ready và traffic thực.
- **Canary:** chỉ một nhóm request/user nhận phiên bản mới; cần metric theo version/cohort và số lượng request thực tế.
- **Blue-green:** chuyển traffic giữa hai môi trường; ghi thời gian cutover, routing state và tính đúng đắn của data/schema.
- **Progressive delivery:** nhiều bước nâng tỷ lệ; mỗi bước có thời điểm, guardrail và decision/action owner riêng.

Nếu 5xx tăng ở một cohort nhỏ nhưng aggregate vẫn bình thường, chỉ xem biểu đồ tổng hợp sẽ bỏ qua tín hiệu. Ngược lại, nếu canary ít request, tỷ lệ lỗi có thể biến động mạnh; cần ghi mẫu số và mức độ bất định.

### 6.4. Rollback không chỉ là “deploy lại tag cũ”

Khi cân nhắc rollback, Technical Lead phải đánh giá:

- Artifact cũ có **digest xác định** và đường khôi phục hợp lệ không?
- Database schema, migrations và format dữ liệu có tương thích ngược không?
- Config/flag/secret refs có phải đổi cùng hay có thể giữ nguyên?
- Có state/backlog/giao dịch cần đối soát hay không?
- Điểm dừng, điều kiện quay lui khỏi rollback, người phê duyệt và phạm vi giảm thiểu là gì?
- Đo kết quả theo SLI/synthetic nào và trong bao lâu?

Trường hợp rollback code không khôi phục config hoặc schema, số lỗi có thể tiếp tục cao. **Job rollback hoàn tất** là một sự kiện triển khai; **dịch vụ phục hồi theo tiêu chí** là một đánh giá riêng với bằng chứng thực tế.

## 7. Liên kết cấu hình runtime và feature flag

Nhiều thay đổi không cần phát hành binary mới. Đội có thể chỉnh timeout, pool size, cache TTL, routing rules hoặc feature flag và thấy triệu chứng ngay sau khi cấu hình được áp dụng.

### 7.1. Ghi desired config và effective config riêng

| Lớp | Ví dụ | Cách xác minh |
| --- | --- | --- |
| Git config | Repo ghi `PAYMENT_TIMEOUT_MS=800` tại revision R1 | Diff/config file và commit |
| Configuration service | Phiên bản `cfg-18` được publish lúc 10:01 UTC | Audit event, config revision |
| Runtime process/pod | Instance thực tế đã load `cfg-18` hay vẫn giữ `cfg-17`? | Metric/log config version hoặc trạng thái runtime an toàn |
| Routing/feature rule | `new-payment-routing` bật cho `region=sg`, cohort 50% | Flag audit, rule version, evaluated variation theo context |
| Observed behavior | Timeout trên trace nhóm `flag_on` nhiều hơn nhóm khác? | Metric/trace phân đoạn theo version và cohort |

**Thời gian publish config không nhất thiết là thời gian hiệu lực trên từng instance.** Dịch vụ có thể refresh theo chu kỳ, cache cục bộ, watch event bị chậm hoặc chỉ đọc config khi khởi động. Lưu bằng chứng runtime nếu cần kết luận một cohort thật sự dùng giá trị mới.

### 7.2. Không lưu bí mật khi so cấu hình

Khác biệt cần lưu là **tên trường, phiên bản và ý nghĩa thay đổi**, không phải raw secret. Ví dụ:

> “Config revision `cfg-18` điều chỉnh payment timeout từ 1200 ms xuống 800 ms tại vùng sg; giá trị được kiểm chứng qua metric config version; không sao chép nội dung credential.”

Với secret rotation, nên ghi secret identifier, version, thời gian rotation và các service sử dụng nếu được phép, **không** đưa giá trị secret vào tài liệu. Các lệnh dump environment hoặc ConfigMap có thể chứa dữ liệu nhạy cảm; phải phân quyền đầu ra và chỉ chụp phần an toàn.

### 7.3. Feature flag phải đi kèm cohort và rule version

Một flag “ON” có thể thực chất là:

- Chỉ áp dụng cho region `sg`, nhóm internal users hoặc tenant thử nghiệm.
- Dựa trên hash của user ID, account ID, session hoặc request.
- Có prerequisites, percentage rollout và fallback variant.
- Được evaluate ở client, gateway hoặc backend khác nhau.
- Thay đổi tỷ lệ theo nhiều thời điểm, trong khi cache làm chậm hiệu lực.

Evidence record nên giữ **flag key, rule/flag revision, environment, cohort, phần trăm dự kiến, người chỉnh, audit timestamp, effective exposure được quan sát**. Khi đánh giá tác động, so error rate theo **actual evaluated variant** nếu instrumentation cho phép; đừng mặc định nhóm `flag_off` và `flag_on` có cùng phân bố traffic để tuyên bố quan hệ nhân quả ngay.

## 8. Hạ tầng: IaC, audit log và drift

Thay đổi hạ tầng có thể xảy ra ngoài đường CI/CD của ứng dụng. Một policy mạng, node image, storage class hoặc autoscaling rule có thể tác động nhiều service dù không có commit mới trong repo ứng dụng.

### 8.1. Chuỗi liên kết IaC

Với công cụ như Terraform, một đường ghi nhận minh họa là:

~~~mermaid
flowchart TD
    A["IaC commit / pull request"] --> B["Plan run và bản diff dự kiến"]
    B --> C["Apply run / actor / approval"]
    C --> D["Cloud API audit event"]
    D --> E["Resource thực tế: ID, version, properties"]
    E --> F["Runtime impact và telemetry"]
    F --> G["Incident timeline / change record"]
    H["Thao tác thủ công hoặc drift"] --> D
~~~

Cần phân biệt **plan được tạo** với **apply đã chạy**, và **apply thành công** với **resource thực tế đã hội tụ về trạng thái mong muốn**. Audit event có thể xác nhận một API call được gửi nhưng hệ thống downstream vẫn đang xử lý thay đổi. Một thay đổi ngoài IaC có thể tạo drift mà không có commit tương ứng.

### 8.2. Trường bằng chứng cho thay đổi hạ tầng

| Trường | Câu hỏi |
| --- | --- |
| Resource ID/ARN/UID | Tài nguyên nào thay đổi? |
| Environment/region/account | Tài nguyên thuộc phạm vi nào và có liên quan request bị lỗi không? |
| IaC commit/plan/apply ID | Desired state từ phiên bản nào, ai phê duyệt, apply khi nào? |
| Cloud/K8s audit event | Ai/automation nào gọi API, thao tác và kết quả gì? |
| Before/after properties | Thuộc tính nào thay đổi, có giá trị bí mật nào cần che? |
| Effective at / observed at | Khi nào thay đổi được thấy có hiệu lực, khi nào ghi nhận? |
| Drift status | Trạng thái thực tế có trùng IaC hay đã bị chỉnh ngoài hệ quản lý? |
| Downstream impact | Thành phần nào dùng tài nguyên và telemetry nào chứng minh tác động? |

### 8.3. Ví dụ sự cố từ network policy

Giả sử `payments-api` timeout khi gọi datastore. Có một Kubernetes NetworkPolicy cập nhật 10:00 UTC, và deployment của ứng dụng không thay đổi. Một change record phù hợp:

> “CHG-NET-04: API audit xác nhận policy `payments-egress` được cập nhật ở namespace payments lúc 10:00 UTC theo apply run `infra-331`. Config diff cho thấy danh sách đích egress đổi; hiện chưa xác nhận đường lưu lượng tới datastore có bị chặn hay không. SRE kiểm tra network telemetry, effective policy và kết quả synthetic connectivity. Bằng chứng: E21–E23.”

Đây là **giả thuyết cần kiểm tra**. Nếu trace chỉ ra timeout nhưng không có network flow/drop logs, chưa thể kết luận policy là nguyên nhân. Có thể so sánh namespace/cluster không đổi policy, xác minh effective dataplane, rồi mới đánh giá bằng chứng nhân quả.

### 8.4. Những thay đổi hạ tầng thường bị quên

- Cluster autoscaler hoặc HPA tự thay số replica và vị trí pod.
- Rolling node pool update hoặc OS/kernel change.
- Thay DNS records/TTL, cert rotation hoặc certificate expiration.
- Storage/network throughput limits và điều chỉnh database parameter.
- Load balancer/backend health check/routing, WAF/firewall rule.
- Quota, IAM role/policy hoặc secret permissions.
- Thiết bị phụ trợ/agent/service mesh được update ngoài release ứng dụng.
- Sự cố hoặc maintenance của provider bên ngoài với lịch và bằng chứng riêng.

Lưu bằng chứng theo **đường ảnh hưởng của triệu chứng**, không dồn mọi thay đổi trong toàn tổ chức vào danh sách làm nhiễu việc điều tra.


## 9. Quy trình điều tra thay đổi gắn với triệu chứng

Không phải lúc nào nguyên nhân cũng nằm trong lần deploy gần nhất. Một quy trình điều tra tốt bắt đầu từ triệu chứng đã được đo, sau đó **thu hẹp cửa sổ, phạm vi và các thay đổi có thể tác động**, thay vì mở mọi lịch sử thay đổi rồi chọn điều trông đáng ngờ.

### Bước 1: Chốt mô tả triệu chứng và cửa sổ quan sát

Ví dụ:

> “Từ khoảng 10:04 UTC ngày 14/10/2026, metric `checkout-api` ở `prod/sg` cho thấy tỷ lệ 5xx tăng, chủ yếu ở `POST /checkout`. Cửa sổ đầu tiên có dữ liệu bất thường là 10:04–10:05 UTC theo bucket một phút; thời điểm lỗi đầu tiên **chưa được xác định chính xác**.”

Cần lưu truy vấn metric/log/trace và thời gian nhận biết. Nếu không có baseline trước sự cố, việc khẳng định “tăng” có thể thiếu căn cứ. Cần ghi **request count**, tránh hiểu tỷ lệ lỗi bằng 0 khi luồng giao dịch đã mất traffic.

### Bước 2: Xác định những gì đã thay đổi trong vùng ảnh hưởng

Thu thập theo các nhánh:

| Nhánh | Hệ thống cần tra | Đối tượng cần lấy |
| --- | --- | --- |
| Code/build | Git hosting, CI, artifact registry | Source SHA, PR, build ID, artifact digest, SBOM/provenance nếu có |
| Release/deployment | CD/GitOps, cluster, platform runtime | Release/run ID, version, rollout phase, healthy replicas, traffic split |
| Config/flag | Configuration service, secrets audit, feature platform | Revision, key/rule version, thời gian publish/effective, cohort |
| Infrastructure | IaC runs, cluster events, cloud API audit | Plan/apply, resource ID, policy diff, actor, drift và trạng thái hiệu lực |
| Dependencies | Service catalog, provider status, connectivity tests | Endpoint/version/contract, health/latency, thay đổi phù hợp phạm vi |
| Thao tác khẩn cấp khác | Change ticket, incident log, audit | Ai chỉnh gì, lúc nào, vì sao và phạm vi |

Chỉ nhìn các thay đổi từ vài phút trước alert là một **điểm khởi đầu**, không phải giới hạn cứng. Thay đổi có thể tác động chậm vì cache TTL, batch job, traffic ramp, quá trình warm-up, migration, certificate rotation hoặc giá trị cấu hình chỉ được đọc khi request đầu tiên đến.

### Bước 3: Chuẩn hóa thời gian và đặt các mốc lên một timeline

Một bảng nên có:

| Thời gian UTC | Loại | Mô tả | Nguồn | Đã xác minh điều gì? |
| --- | --- | --- | --- | --- |
| 09:54 | DEPLOY | CD job báo hoàn tất | E10 | Trạng thái job |
| 09:56 | RUNTIME | Route traffic bắt đầu tăng tới digest mới | E11 | Exposure theo vùng/cohort đã đo |
| 10:01 | FEATURE_FLAG | Rule revision được bật | E12 | Audit event; cần xác minh evaluation |
| 10:04–10:05 | OBSERVATION | 5xx tăng trong bucket | E13 | Metric scope, không phải root cause |
| 10:07 | ALERT | Alert trigger | E14 | Phát hiện qua monitoring |
| 10:09 | INCIDENT | IC khai báo và phân cấp | D01 | Mốc điều phối |

Ghi đủ ngày và timezone, ưu tiên `YYYY-MM-DDTHH:mm:ssZ`. Nếu một nguồn có timestamp chưa rõ timezone hoặc clock skew, đánh dấu `UNVERIFIED_TIME` và giữ chuỗi gốc. Không ép sắp thứ tự chính xác đến giây khi nguồn chỉ có bucket một phút.

### Bước 4: So sánh **phạm vi tiếp xúc** thay đổi

Một phương pháp hữu ích là tìm những nhóm khác nhau về exposure:

- Có và không có image digest mới.
- Có và không có feature flag variant mới.
- Vùng đã rollout và vùng chưa rollout.
- Service gọi cùng dependency nhưng không thuộc release vừa triển khai.
- Request thành công và request lỗi với cùng route, tải, region, khoảng thời gian.

Cần cảnh giác **nhiễu**: nhóm canary có thể là người dùng nội bộ, traffic thấp, dữ liệu khác hoặc tần suất retry khác. Nếu lỗi tập trung ở `flag_on`, ghi “có tương quan với nhóm được bật flag” rồi kiểm tra cơ chế bằng trace/log; không lập tức kết luận flag là nguyên nhân gốc.

### Bước 5: Viết giả thuyết có dự đoán phân biệt

| Giả thuyết | Nếu đúng, dự đoán thấy | Phép kiểm tra ít rủi ro |
| --- | --- | --- |
| H1: Image mới làm gateway lỗi | Lỗi tăng trên instance chạy digest mới, kể cả flag off | Truy vấn lỗi theo image/version và variant |
| H2: Rule feature flag mở đường gọi mới tới dependency chậm | Lỗi tập trung ở nhóm evaluate flag on, trace đi qua dependency mới | Đối chiếu trace/log theo variant, xem audit rule revision |
| H3: Network policy thay đổi chặn dependency | Cả version cũ/mới trong namespace bị ảnh hưởng, flow/drop metric bất thường | Đối chiếu audit/IaC, network observability và caller độc lập |
| H4: Tăng tải cạn pool | Queue, connection utilization và p95 tăng theo RPS ở nhiều nhóm | So thời gian, RPS, saturation metrics và capacity |

Một giả thuyết chỉ có giá trị khi có thể thu thập dữ liệu khiến độ tin cậy của nó **giảm**. Nên ghi bằng chứng phản bác cùng với bằng chứng ủng hộ.

### Bước 6: Ra quyết định giảm thiểu có kiểm soát

IC có thể chọn rollback, tắt flag, giảm tỷ lệ rollout hoặc khôi phục IaC state **trước khi kết luận root cause**, dựa trên tác động, khả năng đảo ngược, rủi ro dữ liệu và thẩm quyền. Ghi Decision ID, owner, preconditions, stop trigger và verification owner.

Khi quyết định có nhiều hành động (chẳng hạn rollback và failover cùng lúc), cần lưu rõ từng mốc để biết yếu tố nào thay đổi; nếu không thể tách hiệu ứng, **ghi đó là giới hạn trong kết luận**.

### Bước 7: Đo lại sau thao tác và cập nhật mức tin cậy

So sánh cùng metric, cùng labels và số request trước/sau. Đối với failover, kiểm tra cả vùng/đường đích; đối với flag, xác minh **actual evaluation** đã đổi; đối với config, xác minh instance đã reload; đối với IaC, kiểm tra resource effective state. Một thao tác hoàn tất mà lỗi vẫn cao là thông tin cần giữ, không phải lỗi cần giấu.

## 10. Ví dụ xuyên suốt: deploy, feature flag và checkout 5xx

Tình huống sau **hoàn toàn giả định** để thực hành. Checkout API tại vùng Singapore có HTTP 5xx tăng. Mã sự cố là `INC-20261014-042`; mức `SEV-2` trong ví dụ chỉ để mô phỏng phân loại theo tác động, không phải chuẩn chung.

### 10.1. Các nguồn thay đổi ban đầu

| Mã | Event time UTC | Thông tin tìm được | Kết luận có căn cứ tại thời điểm phát hiện |
| --- | --- | --- | --- |
| CHG-01 | 09:40 | PR `#842` merge vào release branch, commit SHA theo Git | Code đã merge; chưa chứng minh production dùng |
| CHG-02 | 09:46 | CI run `build-3172` tạo image digest mới | Artifact được build; chưa chứng minh runtime exposure |
| CHG-03 | 09:51–09:54 | CD run `deploy-541` tới `prod/sg` báo rollout complete | Job báo hoàn tất; cần xem pod/digest và traffic |
| CHG-04 | 09:56 | Workload/ingress cho thấy khoảng 80% request đi qua bản mới | Runtime exposure trong phạm vi đã đo |
| CHG-05 | 10:01 | Rule `new-payment-routing` được bật cho cohort mục tiêu ~50% tại sg | Audit xác nhận rule publish; cần đối chiếu actual variant |
| CHG-06 | 10:02 | IaC audit ghi một apply điều chỉnh policy logging/metrics | Có thay đổi hạ tầng; chưa chứng minh liên quan checkout |

Scribe gắn CHG-01…CHG-06 vào mục “Recent Changes” của incident document, mỗi dòng có Evidence ID và link nguồn. **Không tự bỏ CHG-06** chỉ vì đây là thay đổi hạ tầng hoặc chọn CHG-03 là nguyên nhân chỉ vì deploy gần thời điểm lỗi.

### 10.2. Tín hiệu và giả thuyết

| Thời gian UTC | Sự kiện | Bằng chứng/nhận định |
| --- | --- | --- |
| 10:04–10:05 | Monitoring thấy tỷ lệ 5xx checkout tăng | E20: query có bucket một phút và cửa sổ tuyệt đối |
| 10:07 | Cảnh báo 5xx kích hoạt | E21: alert rule và trigger time |
| 10:09 | IC khai báo SEV-2 tạm thời, chỉ định Scribe và Technical Lead | D01 |
| 10:12 | SRE xác nhận image digest mới đang phục vụ ở vùng sg | E22: pod/runtime + traffic exposure |
| 10:14 | Flag audit xác nhận rule mới được publish lúc 10:01 | E23 |
| 10:17 | Dashboard phân nhóm cho thấy `flag_on` 5xx khoảng 34%, `flag_off` khoảng 1% trong cửa sổ được xét, với lưu lượng ở hai nhóm cùng cỡ | E24: query, numerator/denominator, window và giới hạn selection bias |

Với hai nhóm chiếm lưu lượng gần tương đương, tỷ lệ lỗi tổng có thể khoảng 17–18%, phù hợp một tín hiệu aggregate tăng. **Các tỷ lệ này là số liệu giả định**, không phải dữ liệu thật và không bảo đảm hai cohort so sánh công bằng.

Nhóm tạo ba giả thuyết:

- **H1:** artifact mới có lỗi xử lý checkout độc lập với flag; dự đoán `flag_off` trên digest mới cũng lỗi nhiều.
- **H2:** đường gọi thanh toán chỉ được bật bởi flag mới gặp timeout; dự đoán lỗi tập trung ở những request đã evaluate `flag_on` và trace đi vào nhánh mới.
- **H3:** policy hạ tầng mới làm mất connectivity hoặc telemetry; dự đoán các caller cùng scope chịu ảnh hưởng ngay cả khi flag off.

Đến 10:19, Technical Lead tìm thấy trace mẫu của nhóm `flag_on` timeout ở lời gọi mới; nhóm `flag_off` có nhiều request thành công trong cùng cửa sổ. Dữ kiện **ủng hộ H2**, làm yếu H1 ở dạng “tất cả request trên image mới đều lỗi”, nhưng vẫn chưa đủ kết luận dependency bên ngoài là nguồn gốc cuối cùng.

### 10.3. Quyết định giảm thiểu D02

IC và Payments Lead đánh giá phương án:

| Phương án | Ưu điểm | Rủi ro/cần kiểm tra |
| --- | --- | --- |
| Rollback toàn image | Trở về binary trước thay đổi | Có thể ảnh hưởng các tính năng khác, schema/config tương thích |
| Tắt `new-payment-routing` trong scope `prod/sg` | Tác động trực tiếp tới nhánh nghi vấn, phạm vi rõ | Phải kiểm tra cách xử lý giao dịch đang chạy và thời gian propagate |
| Chuyển toàn bộ traffic tới dependency khác | Có thể cách ly nhánh lỗi | Cần chứng minh idempotency, tương thích và năng lực tuyến dự phòng |
| Chờ thêm telemetry | Giữ nguyên hệ thống | Kéo dài ảnh hưởng khách hàng |

**D02, 10:20 UTC (giả định):** IC phê duyệt tắt flag trong scope `prod/sg` sau khi Payments Lead xác nhận không làm phát sinh giao dịch trùng hoặc sai trạng thái cho request đang xử lý. Action owner: Feature Platform Owner phối hợp Payments Lead. Verification owner: On-call SRE. Tiêu chí: xác nhận actual flag evaluation chuyển về nhánh cũ, tỷ lệ 5xx/latency/checkout success về ngưỡng runbook, synthetic thành công và không có backlog bất thường. Nếu xuất hiện lỗi dữ liệu hoặc tăng tác động, báo IC để kích hoạt phương án dự phòng.

Thời điểm **quyết định** khác thời điểm **thay đổi có hiệu lực**.

### 10.4. Kết quả sau thay đổi

| Thời gian UTC | Mốc | Loại bằng chứng |
| --- | --- | --- |
| 10:20 | IC phê duyệt tắt flag có điều kiện | D02, decision log |
| 10:21 | Owner publish rule revision mới | CHG-07, audit event |
| 10:22 | Runtime telemetry cho thấy actual variant trở về nhánh cũ ở scope kiểm tra | E25, query/log theo variant |
| 10:28 | 5xx giảm dưới ngưỡng 1% trong cửa sổ theo dõi đầu | E26, cùng phép đo và mẫu số |
| 10:38 | Đã có 10 phút chỉ số ổn định theo tiêu chí mô phỏng | E27, dashboard fixed time range |
| 10:40 | IC chuyển `MONITORING`, yêu cầu đối soát tồn đọng | D03 |
| 10:52 | Synthetic checkout và kiểm tra backlog đạt tiêu chí; IC xác nhận `RESOLVED` | E28, D04 |

Ngưỡng dưới 1% và cửa sổ 10 phút **chỉ là ví dụ học tập**. Hệ thống thực cần dùng SLO, đường cơ sở và runbook đã phê duyệt.

Tắt flag có kết quả thuận lợi trong dữ liệu mô phỏng, nhưng điều đó không chứng minh “chỉ flag có lỗi”. Nhánh code phía sau flag có thể gặp dependency chậm, logic retry hoặc cấu hình timeout sai. Postmortem cần kiểm tra điều kiện góp phần, cách rollout và khả năng phát hiện sớm. Đội giữ CHG-03, CHG-05, CHG-06 cùng bằng chứng phản bác để dựng lại nguyên nhân một cách công bằng.

### 10.5. Một bản ghi Change-to-Incident Summary

~~~markdown
## Change evidence — INC-20261014-042

- Triệu chứng: Checkout 5xx tăng ở prod/sg, từ khoảng 10:04–10:05 UTC.
- Mốc cảnh báo: 10:07 UTC, E21; thời điểm bắt đầu tác động chính xác chưa rõ.
- Artifact đang phục vụ: image digest từ build-3172, E22, ~80% traffic lúc 09:56.
- Thay đổi flag: new-payment-routing, rule revision mới lúc 10:01, E23.
- Thay đổi hạ tầng khác: logging policy apply lúc 10:02, chưa xác minh liên quan.
- Quan sát phân nhóm: E24, flag_on có 5xx cao hơn flag_off;
  cohort và mẫu số phải được kiểm tra.
- Quyết định: D02, IC duyệt tắt flag trong prod/sg lúc 10:20 UTC.
- Hiệu lực: E25 xác nhận variant cũ lúc 10:22 UTC trong scope theo dõi.
- Kết quả: E26–E28; SLI/synthetic/backlog đạt tiêu chí theo runbook ví dụ.
- Root cause: CHƯA KẾT LUẬN; điều tra cơ chế timeout trong nhánh mới.
- Owner follow-up: Technical Lead + Payments SME; link postmortem khi có.
~~~

Bản tóm tắt cần có URL hoặc mã tham chiếu thật của từng CHG/E/D. Không đưa placeholder vào thông báo thật như thể link đã tồn tại. Những dữ kiện mới chỉ được **tìm ra sau sự cố** phải có `captured_at` để không đánh giá quyết định cũ bằng thông tin chưa có khi đó.

## 11. Gắn thay đổi với quyết định và kiểm chứng khôi phục

Quá trình tìm ra thay đổi không tự đưa ra giải pháp. IC phải phân biệt **có thể đảo ngược**, **có rủi ro mất dữ liệu** và **cần phê duyệt chuyên trách**.

### 11.1. Các cách giảm tác động thường gặp

| Biện pháp | Điều kiện cần kiểm tra | Bằng chứng hoàn tất thao tác | Bằng chứng dịch vụ phục hồi |
| --- | --- | --- | --- |
| Rollback image | Version/digest cũ còn sẵn, tương thích schema và config | CD job, runtime imageID, rollout state | SLI, synthetic, business success, backlog |
| Tắt feature flag | Rule/cohort, propagation, giao dịch đang chạy, hiệu ứng fallback | Flag audit + actual evaluation | Metric theo variant, luồng người dùng |
| Khôi phục config | Revision trước hợp lệ, quá trình reload và dependency | Config audit, instance effective revision | Error/latency theo instance, synthetic |
| Revert IaC | Plan được review, trạng thái thực tế, dependency giữa tài nguyên | Apply audit, resource properties/effective dataplane | Connectivity và ứng dụng end-to-end |
| Failover | Capacity, data consistency, idempotency, vùng/đường đích | Routing state và traffic thực | SLI cả nguồn/đích, business transaction |
| Rate limit/degraded mode | Priority traffic, phạm vi khách hàng và khả năng quay lại | Rule version và applied scope | Tác động người dùng, latency, lỗi, load |

Không thể coi tất cả thao tác là “rollback được”. Database migration, phát lại giao dịch, thay đổi dữ liệu hoặc chuyển quyền truy cập có thể có hậu quả khó đảo ngược. Những quyết định này phải tuân theo giới hạn quyền, đánh giá rủi ro và cơ chế phê duyệt của tổ chức.

### 11.2. Tiêu chí phục hồi phải đo kết quả, không chỉ đo thay đổi

Một bộ câu hỏi khôi phục:

1. **Đã áp dụng đúng trạng thái mục tiêu chưa?** Image digest, config revision, flag variant, network policy hoặc routing state thực tế.
2. **Lỗi và độ trễ có giảm trong cùng phạm vi không?** SLI cùng bộ lọc, traffic count, baseline và cửa sổ ổn định.
3. **Người dùng thực sự hoàn tất luồng chính chưa?** Synthetic transaction, canary và business success.
4. **Có tồn đọng hay sai lệch dữ liệu không?** Queue, retries, dead-letter, giao dịch cần đối soát.
5. **Các cohort/vùng khác có bị ảnh hưởng bởi biện pháp không?** Kiểm tra phạm vi đích và những nhánh traffic không đi qua thay đổi.
6. **Ai xác nhận và lúc nào?** Verification Owner ghi bằng chứng; IC chốt trạng thái theo quy trình.

Một lỗi phổ biến là “image cũ chạy lại, dashboard ở vùng cũ 5xx = 0” trong khi toàn bộ traffic đã chuyển đi. Khi đó kết quả chỉ nói về **phạm vi có rất ít request**; không được tuyên bố người dùng đã hết lỗi.

### 11.3. Chọn một phép kiểm tra giúp phân biệt nguyên nhân

Nếu hai thay đổi diễn ra gần nhau, việc đảo đồng thời cả hai khiến khó tách nguyên nhân. Khi an toàn và khả thi, nhóm có thể:

- Thu thập phân đoạn theo version và flag trước khi can thiệp.
- Ưu tiên thay đổi có phạm vi nhỏ, điều kiện đảo ngược rõ.
- Chốt metric thành công trước thao tác.
- Kiểm tra có biến số đồng thời như traffic, dependency, autoscaling hay không.
- Giữ lịch sử từng hành động và kết quả theo thời gian UTC.

**Không hy sinh phục hồi an toàn để làm thí nghiệm nhân quả trên production.** Khi cần thay nhiều thứ cùng lúc để cứu hệ thống, ghi rõ giới hạn: “Sau các thay đổi A, B và C, lỗi giảm; chưa thể tách hiệu quả riêng của từng bước.” Phần phân tích chi tiết có thể thực hiện sau sự cố bằng kiểm thử an toàn.

## 12. Bàn giao và truyền thông khi có nhiều thay đổi liên quan

### 12.1. Gói bàn giao cho IC tiếp theo

Một gói bàn giao ngắn nên trả lời:

- Triệu chứng hiện tại, severity, phạm vi ảnh hưởng và bằng chứng E mới nhất.
- Những change ID nào **đã xác minh có hiệu lực** ở runtime, và change ID nào chỉ mới được đề xuất/merge/publish.
- Phần nào là giả thuyết nguyên nhân, mức tin cậy và phép kiểm tra phản bác.
- Quyết định D đang có hiệu lực, action owner, stop trigger, phương án quay lui và mốc kiểm tra.
- Các thay đổi đã giảm tác động ở đâu, còn cohort/vùng nào chưa kiểm tra.
- Kênh liên hệ, lịch cập nhật tiếp theo, nguồn audit/log sắp hết retention.

Scribe nên ghim một URL tài liệu chuẩn, liên kết tới pipeline, Git PR, flag revision, IaC plan/apply và snapshot metric. Nếu có bản dự phòng do công cụ chính lỗi, ghi rõ bản nào đang có hiệu lực và hợp nhất khi khôi phục.

### 12.2. Cách nói với các bên liên quan

| Người nhận | Điều cần truyền đạt | Điều cần tránh |
| --- | --- | --- |
| Nhóm ứng phó | Change IDs, trạng thái rollout, config/flag/IaC, bằng chứng và hành động | Nói “deploy gây lỗi” khi mới thấy tương quan |
| Lãnh đạo/đội nghiệp vụ | Tác động, tiến độ giảm thiểu, rủi ro, quyết định cần hỗ trợ, mốc cập nhật | Cam kết ETA thiếu bằng chứng |
| Khách hàng | Tính năng/vùng bị ảnh hưởng, đang xử lý hay đã khôi phục, lịch cập nhật | Công bố chi tiết nội bộ, secrets hoặc quy trách nhiệm chưa xác nhận |

Ví dụ bản cập nhật nội bộ:

> “10:20 UTC — 5xx checkout vùng sg còn cao. Chúng tôi xác nhận image mới đang phục vụ một phần lưu lượng và flag định tuyến vừa được bật. Số liệu phân nhóm cho thấy lỗi tập trung ở `flag_on`, nhưng nguyên nhân gốc chưa kết luận. IC đã phê duyệt tắt flag có điều kiện; owner đang triển khai và SRE sẽ kiểm tra actual variant, 5xx, synthetic và backlog. Cập nhật tiếp 10:30 UTC.”

Khi gửi thông báo ra ngoài, thường chỉ cần ảnh hưởng và hướng xử lý đã được xác nhận. Communications Lead ghi bản đã phát, thời điểm, người duyệt và đính chính khi cần; không tự gửi changelog hoặc thông tin hạ tầng nhạy cảm cho khách hàng.

### 12.3. Lưu bằng chứng cho postmortem không đổ lỗi

Postmortem cần trả lời:

- Tại thời điểm D02, đội biết chắc về image, flag và hạ tầng đến đâu?
- Có khoảng trống telemetry nào khiến đội khó phân biệt version và cohort?
- Pipeline hoặc policy nào cho phép config/flag được publish quá nhanh hoặc thiếu guardrail?
- Phép kiểm tra canary có phát hiện lỗi trước khi rollout rộng hay không?
- Runbook có hướng dẫn quay lui flag/config, kiểm chứng trạng thái runtime và xử lý giao dịch tồn đọng không?
- Có thể cải tiến tự động gắn metadata commit/build/digest/flag/IaC vào log/trace và alert không?

Kết quả mong đợi là những cải tiến hệ thống cụ thể: thêm version labels an toàn, guardrail theo SLO, quy trình approval cho thay đổi ảnh hưởng dữ liệu, dashboard cohort, snapshot audit có retention đủ dùng, và diễn tập rollback/flag/infra. Không dùng audit trail để mặc định người thay đổi cấu hình là “nguyên nhân”; con người hành động trong giới hạn hệ thống, công cụ và thông tin lúc đó.

## 13. Các lỗi thường gặp và cách sửa

| Dấu hiệu | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ ghi commit gần nhất | Bỏ qua build/release khác hoặc cherry-pick | Liên kết source SHA theo build ID và artifact digest |
| Đồng nhất merge với deploy | Sai thời điểm exposure của người dùng | Giữ mốc merge, build, deploy, runtime riêng |
| Dựa duy nhất vào “CD success” | Một số instance vẫn chạy bản cũ/không nhận traffic | Xác minh imageID, ready state, ingress và request version |
| Chỉ ghi image tag, không có digest | Không biết artifact chính xác khi tag bị đổi | Ghi tag + digest và provenance |
| Gắn deploy với root cause ngay vì gần alert | Bỏ sót config, flag, dependency hoặc thay đổi hạ tầng | Lập nhiều giả thuyết và phép kiểm chứng phân biệt |
| Chỉ tra Git, bỏ qua console/IaC audit | Không thấy thay đổi thủ công, autoscaling, policy | Tra change management, config/flag, cloud audit và drift |
| Coi config publish = effective trên mọi instance | Sai khoảng thời gian tác động | Đo actual config revision/runtime evaluation |
| Tắt flag mà không kiểm tra giao dịch đang chạy | Có thể gây mất/trùng transaction hoặc mất nhất quán | Kiểm tra idempotency, fallback, owner và stop trigger |
| Rollback code mà quên schema/config | Sự cố kéo dài hoặc nặng thêm | Đánh giá tương thích trạng thái và dữ liệu |
| Chỉ nhìn 5xx của vùng đã mất traffic | Báo khôi phục giả | Xem traffic nguồn/đích, business success và synthetic |
| Chỉ giữ change link động hoặc link riêng tư | Hậu kiểm không mở được | Lưu ID, metadata, snapshot theo quyền và retention |
| Chỉnh bản ghi cũ khi có dữ kiện mới | Mất bối cảnh quyết định lúc sự cố | Thêm correction/decision mới với thời gian và nguồn |
| Dump ConfigMap/secret vào tài liệu rộng | Rò rỉ thông tin nhạy cảm | Giữ key/revision và tham chiếu có phân quyền |
| Quên event time và timezone | Sắp thứ tự thay đổi với triệu chứng sai | UTC, source time, captured_at/recorded_at riêng |
| Xóa bằng chứng trái giả thuyết | Postmortem bị thiên lệch | Lưu dữ kiện ủng hộ/phản bác và mức tin cậy |

## 14. Bài tập thực hành: từ “deploy gần nhất” tới chuỗi bằng chứng

### 14.1. Tình huống

Bạn là Scribe của một incident đăng nhập trong hệ thống nhiều vùng. Các nguồn sau là **dữ kiện giả định**:

~~~text
08:50 UTC | Git: PR #912 merged, thay request timeout trong auth-api.
08:57 UTC | CI: build-980 hoàn tất, tạo image auth-api:3.4.1.
09:01 UTC | CD: deploy-410 bắt đầu rollout auth-api:3.4.1 ở region=sg.
09:04 UTC | CD: deploy-410 báo SUCCESS.
09:06 UTC | Flag service: bật new-auth-flow cho 30% cohort sg.
09:08 UTC | Monitoring: /login 5xx tăng.
09:10 UTC | Alert engine: error-rate alert triggered.
09:12 UTC | IC: khai báo incident, phân công SRE và Auth SME.
09:14 UTC | Auth SME: nhóm flag_on 5xx cao hơn flag_off theo dashboard.
09:16 UTC | Infra audit: security group thay đổi lúc 09:05,
          phạm vi và tính liên quan chưa xác minh.
09:18 UTC | On-call: "Chắc do deploy, hãy rollback".
~~~

### 14.2. Nhiệm vụ

1. Tạo danh sách ít nhất **bốn change IDs**: source/build/deploy, feature flag và security group; ghi rõ ai biết điều gì từ nguồn nào.
2. Nêu những **đường dẫn còn thiếu** để xác minh CI artifact thực sự chạy ở pod/instance nhận request lỗi. Có cần image digest, source SHA, runtime version và tỷ lệ traffic không?
3. Viết ít nhất **ba giả thuyết cạnh tranh**, mỗi giả thuyết có một dự đoán nếu đúng và một phép kiểm tra ít rủi ro.
4. Tách các mốc **merge, build, deploy complete, actual serving, flag effective, alert trigger**. Mốc nào chưa có dữ liệu thì đánh dấu cần xác minh.
5. Soạn một decision log ngắn cho IC cân nhắc **tắt flag trước**, nói rõ điều kiện an toàn, người phê duyệt, owner và cách xác nhận hiệu quả. Không tự ghi quyết định đã được duyệt khi đề chưa cung cấp.
6. Nêu bằng chứng cần lưu trước/sau can thiệp để xác nhận luồng đăng nhập đã phục hồi. Có thể dùng chỉ số 5xx một mình không?
7. Viết hai câu cho bản cập nhật nội bộ mà **không gán root cause** cho deployment hoặc security group.

### 14.3. Đáp án gợi ý

| Change ID | Loại | Bằng chứng hiện có | Điểm còn phải xác minh |
| --- | --- | --- | --- |
| CHG-01 | Source code | PR #912 merged 08:50 | Commit SHA thực và source revision build dùng |
| CHG-02 | Build/artifact | build-980 hoàn tất 08:57, tag `auth-api:3.4.1` | Digest, source SHA, base/build metadata |
| CHG-03 | Deployment | deploy-410 started 09:01, SUCCESS 09:04 | Pod imageID/ready, actual serving by region, % traffic |
| CHG-04 | Feature flag | new-auth-flow bật cohort dự kiến 30% lúc 09:06 | Rule revision, evaluated variant, effective time thực |
| CHG-05 | Hạ tầng | Security group audit có change 09:05 | Resource/scope, before-after rule, dataplane và traffic thực |

Giả thuyết:

- **H1:** Image 3.4.1 gây lỗi ở mọi request đi qua bản mới. Kiểm tra 5xx theo runtime digest và flag variant. Nếu `flag_off` ở cùng digest không lỗi đáng kể trong mẫu đủ đại diện, H1 dạng tổng quát yếu đi.
- **H2:** Nhánh `new-auth-flow` bị lỗi khi bật. Kiểm tra metric/trace theo actual variant, route và điều kiện người dùng. Nếu lỗi giống nhau giữa variant on/off sau khi kiểm soát phạm vi, H2 yếu đi.
- **H3:** Security group mới hạn chế đường tới dependency. Kiểm tra resource ID, rule diff, effective connectivity và các caller/version cùng mạng. Nếu lưu lượng bị lỗi không đi qua resource bị đổi, H3 yếu đi.

**Các khoảng trống cần ghi:** chưa có mốc actual serving, image digest, rule revision, kết quả cấu hình security group thực sự có hiệu lực. `09:04 CD SUCCESS` không tự chứng minh 100% request chạy 3.4.1; `09:06 flag publish` không tự chứng minh mọi target đã nhận rule.

**Quyết định D02 đề xuất, chưa được phê duyệt:** “IC cân nhắc tắt `new-auth-flow` tại sg nếu Auth SME xác nhận nhánh cũ tương thích session và không gây lỗi dữ liệu. Feature Platform Owner thực hiện sau khi được duyệt; SRE xác minh actual evaluation, 5xx theo cohort, login success, latency và retry/backlog. Nếu không đạt hoặc xuất hiện vấn đề session, dừng và báo IC.” Khi có quyết định thật, mới điền `decided_at_utc`, tên người chốt và điều kiện cụ thể.

Bản cập nhật nội bộ mẫu:

> “09:18 UTC — HTTP 5xx của luồng đăng nhập tại vùng sg đang tăng; nhóm xác nhận vừa có deployment, cập nhật feature flag và thay đổi security group trong cửa sổ gần triệu chứng. Dữ liệu phân nhóm bước đầu cho thấy lỗi cao hơn ở cohort bật flag, nhưng nguyên nhân gốc chưa xác nhận; đội đang kiểm chứng phạm vi runtime, đánh giá biện pháp giảm tác động và sẽ cập nhật tiếp theo lịch IC.”

### 14.4. Tiêu chí đánh giá

Một bài thực hành đạt yêu cầu nếu:

- Không viết “image 3.4.1 đang phục vụ toàn bộ người dùng” chỉ vì CD báo success.
- Có chuỗi commit/build/digest/runtime rõ trạng thái đã xác minh và điều còn thiếu.
- Có cả config/flag/infra và các thay đổi ngoài Git trong phạm vi điều tra.
- Không đánh đồng tương quan, giả thuyết và kết luận nhân quả.
- Đề xuất giảm thiểu có owner, phạm vi, điều kiện an toàn, phép đo kiểm chứng.
- Thông báo khẩn cấp nêu sự thật đã biết, chưa khẳng định nguyên nhân.
- Gói bằng chứng giúp ca sau mở lại được nguồn theo quyền được cấp.

## 15. Mẫu bảng “Recent Changes” đặt trong tài liệu sự cố

Đây là **mẫu thực dụng** để sắp các thay đổi cạnh timeline và phần trạng thái hiện tại. Có thể thêm cột phù hợp hệ thống nhưng giữ một Incident ID chuẩn.

~~~markdown
## Recent changes — INC-<YYYYMMDD-NNN>

Quy ước thời gian: UTC; phân biệt source time, effective time và captured time.

| Change ID | Type | Event/effective time UTC | Scope | Source/ref | Runtime verified? | Hypothesis |
| --- | --- | --- | --- | --- | --- | --- |
| CHG-01 | COMMIT | ... | repo/branch | PR/SHA | N/A | H01 |
| CHG-02 | BUILD | ... | service artifact | CI run + digest | N/A | H01 |
| CHG-03 | DEPLOY | ... | prod/sg, rollout % | CD run | PARTIAL/YES/UNKNOWN | H01 |
| CHG-04 | FLAG | ... | cohort, variant, region | Flag audit/rule rev | YES/UNKNOWN | H02 |
| CHG-05 | IAC | ... | resource ID/region | Apply + cloud audit | YES/UNKNOWN | H03 |

### Câu hỏi còn mở
- CHG-03: imageID thật trên pod nhận traffic lỗi? Owner / thời hạn...
- CHG-04: variant đã evaluate ở request lỗi hay chỉ mới publish? ...
- CHG-05: policy thực tế có áp dụng tới đường đi dependency? ...

### Quyết định có liên quan
- D01: ... (owner, đã chốt lúc nào, evidence, điều kiện dừng)
- A01: ... (started/completed riêng, kết quả quan sát)
~~~

Nếu bảng quá dài, giữ năm thay đổi có khả năng liên quan nhất ở phần đầu, còn danh sách đầy đủ đặt liên kết tới change search. **Không bỏ các thay đổi đã được kiểm tra và bác bỏ** khỏi lịch sử: nêu “đã đánh giá, không phù hợp với phạm vi lỗi” kèm căn cứ giúp nhóm khác không lặp lại công việc.

## 16. Checklist cuối bài

Trước khi bàn giao hoặc viết postmortem, kiểm tra:

- **Nguồn:** Có repo/PR/commit SHA và build ID thực tế, không lấy latest main thay cho revision production?
- **Artifact:** Có tag và digest, source/build provenance đủ để xác định gói được chạy?
- **Deployment:** Có CD run, release/version, environment, region, bắt đầu/kết thúc và trạng thái đúng nghĩa?
- **Runtime:** Có pod/instance imageID, rollout/ready state, traffic split và cohort exposure thực tế?
- **Cấu hình:** Có revision publish **và** giá trị hiệu lực đã xác minh, flag rule/variant/cohort, không lưu secrets?
- **Hạ tầng:** Có IaC plan/apply, resource ID, cloud audit và trạng thái drift hoặc thao tác thủ công khi liên quan?
- **Thời gian:** Merge/build/deploy/serving/flag effective/alert/incident/captured at được tách và chuẩn hóa UTC?
- **Chứng cứ:** Change IDs có liên kết với Evidence IDs, timeline, query metric/log/trace và decision/action?
- **Nhân quả:** Có giả thuyết cạnh tranh, điều kiện kiểm chứng/phản bác; không suy nguyên nhân từ “xảy ra gần nhau”?
- **An toàn:** Rollback/config/flag/IaC change có thẩm quyền, preconditions, owner và stop trigger phù hợp?
- **Khôi phục:** Có SLI, traffic count, synthetic/business success, backlog và khoảng ổn định; không chỉ dựa trên job success?
- **Truyền thông:** Người nhận được thông tin đúng phạm vi đã xác nhận, có mốc cập nhật và không lộ chi tiết nhạy cảm?
- **Hậu kiểm:** Lưu cả dữ kiện ủng hộ và phản bác, chỗ còn thiếu, thời gian bằng chứng được biết và quyết định khi đó?
- **Cải tiến:** Có action item để gắn version/config metadata vào telemetry, cải thiện canary/guardrails, runbook và diễn tập?

**Ghi nhớ:** commit, deployment, cấu hình và hạ tầng là những tầng khác nhau trong một chuỗi thay đổi. Muốn điều tra sự cố đáng tin, phải biết **điều gì được viết, điều gì được build, điều gì đã được áp dụng, request nào thực sự tiếp xúc với thay đổi và triệu chứng đã phản ứng thế nào**. Chuỗi bằng chứng đó giúp Incident Command chọn cách giảm tác động có kiểm soát, xác nhận khôi phục bằng kết quả người dùng, truyền thông trung thực và học hỏi từ postmortem không đổ lỗi.
