# Thiết kế luồng tạo, kiểm thử, triển khai và quan sát dịch vụ hoàn chỉnh

## Mục tiêu bài học

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) được thiết kế như **một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai theo lộ trình chuẩn (golden path). Các năng lực như service catalog, template, self-service API, chính sách bảo vệ và hệ thống vận hành chỉ tạo giá trị khi chúng liên kết thành một hành trình làm việc xuyên suốt.

Bài này tập trung thiết kế luồng **tạo → kiểm thử → triển khai → quan sát**. Kết thúc bài, bạn có thể:

1. Xác định đầu vào, đầu ra, điều kiện chuyển bước và người chịu trách nhiệm của từng giai đoạn.
2. Thiết kế hợp đồng giữa developer portal, service catalog, template, API tự phục vụ, hệ thống cấp tài nguyên, CI/CD và quan sát.
3. Đặt kiểm thử, chính sách bảo mật và cơ chế khôi phục vào đúng vị trí trong hành trình.
4. Truy ngược từ sự cố production về deployment, artifact, commit và kết quả kiểm thử.
5. Kiểm chứng golden path bằng một dịch vụ mẫu và đo trải nghiệm người phát triển.

**Tình huống xuyên suốt:** Nhóm **team-inventory** muốn tạo dịch vụ HTTP **inventory-api**, đưa lên môi trường **dev**, sau đó phát hành sang **staging** và **production**. Tên API, các manifest và công cụ trong ví dụ mang tính minh họa thiết kế; chúng không phải schema chính thức của một sản phẩm cụ thể.

## 1. Định nghĩa kết quả mong muốn trước khi xây công cụ

Một lần nhấn nút tạo repo không đồng nghĩa dịch vụ đã sẵn sàng phục vụ người dùng. Vì vậy, trước khi chọn portal, CI tool hay bộ quản lý Kubernetes, cần định nghĩa **Definition of Done (DoD) theo góc nhìn lập trình viên**.

Với golden path tạo HTTP API, một kết quả tối thiểu có thể kiểm chứng gồm:

- Repository được khởi tạo từ một template còn được hỗ trợ; mã mẫu build và chạy được.
- Có kiểm thử cơ bản, cấu hình pipeline, tài liệu bắt đầu và hướng dẫn vận hành.
- Service catalog có bản ghi dịch vụ, team sở hữu, repository và liên kết vận hành.
- Môi trường dev đã được cấp với quyền, quota, network và secret reference phù hợp.
- Một commit đi qua các kiểm tra cần thiết để tạo artifact có định danh bất biến.
- Một deployment sử dụng artifact đó, vượt readiness/smoke test và phục vụ request thử.
- Người dùng xem được trạng thái tạo dịch vụ, phiên bản đang chạy, logs và dashboard.
- Khi lỗi, giao diện cho biết bước nào lỗi, nguyên nhân và cách thử lại hoặc liên hệ hỗ trợ.

Với production, DoD bổ sung điều kiện phát hành theo mức rủi ro, bảo mật, chủ sở hữu cảnh báo, chiến lược rollback, sự tương thích dữ liệu và quy trình ứng cứu.

### Hai vòng đời cần phân biệt

**Provisioning lifecycle** tạo repo, ownership, môi trường, quyền và tài nguyên. Nó được kích hoạt khi tạo dịch vụ hoặc thay đổi nhu cầu hạ tầng.

**Delivery lifecycle** chạy lặp lại với mỗi thay đổi mã: commit, build, kiểm thử, publish artifact, promote, deploy, giám sát sau phát hành.

Hai vòng đời gặp nhau qua metadata dịch vụ, hợp đồng môi trường, quyền và chính sách. Tách chúng giúp một lỗi deploy ứng dụng không kéo theo việc cấp lại toàn bộ hạ tầng, đồng thời giữ được lịch sử riêng của mỗi thao tác.

## 2. Sơ đồ kiến trúc và các hợp đồng giữa thành phần

~~~mermaid
flowchart TD
    U["Developer"] --> Entry["Portal / CLI / Self-service API"]
    Entry --> Validate["Authentication + Schema + Policy"]
    Validate --> Orchestrator["Orchestrator: operation có trạng thái"]
    Orchestrator --> Scaffold["Scaffolder / Template"]
    Orchestrator --> Provision["IaC / Resource provider"]
    Scaffold --> Repo["Repository + Catalog descriptor"]
    Provision --> Env["Runtime / IAM / Network / Secret references"]
    Repo --> CI["CI: kiểm tra, test, scan, build"]
    CI --> Artifact["Artifact registry + metadata"]
    Artifact --> CD["CD / GitOps: promote, rollout"]
    Env --> CD
    CD --> Runtime["Dịch vụ đang chạy"]
    Runtime --> Obs["Logs / Metrics / Traces / Alerts"]
    Repo --> Catalog["Service catalog: owner + links"]
    CD --> Catalog
    Obs --> Catalog
    Catalog --> Feedback["Trải nghiệm, phản hồi, cải tiến"]
    Feedback --> Entry
~~~

Có ba luồng thông tin cùng tồn tại:

1. **Control plane:** Ai yêu cầu, được phép làm gì, cấp phát tài nguyên nào và tác vụ đang ở trạng thái gì.
2. **Software delivery:** Commit → test result → artifact → deployment ở một môi trường cụ thể.
3. **Operations:** Dịch vụ phát ra tín hiệu sức khỏe; alert và telemetry dẫn người vận hành tới log, trace, runbook và thao tác khôi phục.

Muốn điều tra một lỗi production hiệu quả, hệ thống cần cho phép đi theo cả hai chiều: từ catalog tìm pipeline và dashboard; từ một deployment/sự cố tìm artifact, commit, kết quả test và owner.

### Ma trận trách nhiệm

| Thành phần | Đội nền tảng cung cấp | Đội phát triển chịu trách nhiệm |
|---|---|---|
| Portal/CLI/API | Hành trình UX, xác thực, hợp đồng API, trạng thái lỗi | Nhập thông tin đúng, chọn template đáp ứng nhu cầu |
| Template & catalog | Cấu trúc chuẩn, integration và metadata schema | Mã nghiệp vụ, mô tả, owner, các phụ thuộc thực tế |
| Môi trường & cấp phát | Runtime, IaC, quota, mạng, quyền, secret integration | Khai báo nhu cầu tài nguyên, phân loại dữ liệu |
| CI/CD | Pipeline chuẩn, runner, cơ chế phát hành/rollback | Test nghiệp vụ, xem xét thay đổi, quyết định phát hành |
| Quan sát | Telemetry pipeline, dashboard và alerting platform | Instrumentation nghiệp vụ, SLI/SLO, runbook, phản ứng sự cố |
| Vòng đời | Version golden path, cải tiến và hỗ trợ | Nâng phiên bản ứng dụng và theo hướng dẫn migration |

Cần quy định rõ ranh giới hỗ trợ. Lỗi platform API cấp namespace thuộc đội nền tảng; bug tính tồn kho thuộc đội dịch vụ. Lỗi có nhiều nguyên nhân phải có quy trình phối hợp, không để nhà phát triển tự dò tìm nhiều nhóm hỗ trợ.

## 3. Giai đoạn A — Tạo dịch vụ bằng hợp đồng tự phục vụ

### 3.1. Xác định input tối thiểu, mặc định hữu ích

Với loại workload HTTP stateless, người dùng có thể khai báo:

~~~yaml
# Ví dụ manifest ý định, KHÔNG phải schema chuẩn Kubernetes hay Backstage.
apiVersion: idp.example/v1
kind: ServiceRequest
metadata:
  name: inventory-api
spec:
  template: http-api
  templateVersion: "1.4"
  owner: team-inventory
  runtime:
    type: container
    language: java
  environments: [dev, staging, production]
  resources:
    profile: small
  network:
    exposure: internal
  data:
    classification: internal
  deployment:
    strategy: rolling
  observability:
    profile: standard
~~~

Manifest là **ý định cần đạt**, không phải toàn bộ chi tiết triển khai. Đội nền tảng ánh xạ profile và chính sách thành namespace, service account, quota, network policy, secret reference, pipeline và dashboard. Người dùng không cần biết tên subnet, node pool hay địa chỉ secret store nếu các giá trị đó thuộc cấu hình nội bộ.

| Trường | Vì sao cần | Ví dụ kiểm tra |
|---|---|---|
| Tên dịch vụ | Định danh nhất quán trong Git, catalog, deployment | Hợp quy ước và không xung đột |
| Owner | Quy trách nhiệm phát triển và vận hành | Team tồn tại và người yêu cầu có quyền |
| Template/version | Đảm bảo đầu ra có thể tái lập | Phiên bản còn được hỗ trợ |
| Runtime | Chọn bộ khung build và môi trường thực thi | Thuộc danh sách runtime được hỗ trợ |
| Environments | Xác định phạm vi cấp phát | Người dùng có quyền cho từng môi trường |
| Resource profile | Cấp CPU/memory/quota theo chuẩn | Nằm trong hạn mức team |
| Exposure & data classification | Chọn policy mạng và dữ liệu | Không tạo endpoint public trái quy định |

**Kiểm tra đầu vào càng sớm càng tốt.** Nếu team chưa có quyền hoặc tên dịch vụ đã tồn tại, portal nên thông báo ngay. Không nên khởi chạy provisioning hàng phút rồi mới phát hiện lỗi có thể kiểm tra trước.

### 3.2. Trạng thái operation và idempotency

Tạo repo, môi trường hay database thường mất nhiều thời gian. API nên trả **mã tác vụ**, rồi cho phép truy vấn tiến độ:

~~~http
POST /platform/v1/services
Idempotency-Key: inventory-team-inventory-001
Content-Type: application/json

{ "name": "inventory-api", "owner": "team-inventory", "template": "http-api" }

HTTP/1.1 202 Accepted
Location: /platform/v1/operations/op-5721
Content-Type: application/json

{ "operationId": "op-5721", "state": "PENDING" }
~~~

**Idempotency key** giúp tránh tạo hai dịch vụ khi người dùng gửi lại yêu cầu sau lỗi mạng. API cần xác định phạm vi hiệu lực và quy tắc so sánh payload cho key này. Mỗi operation nên lưu requester, owner, thời điểm, trạng thái từng bước, tài nguyên đã cấp, mã lỗi có thể hành động và liên kết chẩn đoán.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> VALIDATING
    VALIDATING --> REJECTED: Không có quyền / sai schema / vi phạm policy
    VALIDATING --> PROVISIONING: Đầu vào hợp lệ
    PROVISIONING --> BOOTSTRAPPING: Cấp môi trường xong
    PROVISIONING --> FAILED: Lỗi cấp phát
    BOOTSTRAPPING --> READY: Repo và catalog hoàn tất
    BOOTSTRAPPING --> FAILED: Lỗi bootstrap
    FAILED --> RETRYING: Lỗi có thể thử lại
    RETRYING --> PROVISIONING
    READY --> [*]
    REJECTED --> [*]
~~~

Ở đây, **READY** chỉ có nghĩa phần *khởi tạo và cấp môi trường* xong. Nó không bảo đảm phiên bản ứng dụng đã chạy. Nếu UI hứa “dịch vụ đã triển khai”, phải theo dõi thêm **FIRST_DEPLOYMENT_HEALTHY** sau pipeline và smoke test. Việc công bố sai trạng thái làm mất lòng tin của lập trình viên.

### 3.3. Sinh repo, catalog và môi trường

Một template có thể tạo:

~~~text
inventory-api/
├── src/
│   ├── main/
│   └── test/
├── deploy/
│   ├── base/
│   └── overlays/
│       ├── dev/
│       ├── staging/
│       └── production/
├── .ci/
│   └── pipeline.yml
├── catalog-info.yaml
├── Dockerfile
├── README.md
└── docs/
    ├── runbook.md
    └── service-contract.md
~~~

Cấu trúc thực tế có thể khác. Điều quan trọng là **mã mẫu, test, pipeline, manifest, owner và hướng dẫn vận hành** có vị trí rõ ràng. Đội nền tảng cần định kỳ kiểm thử template bằng cách tạo dịch vụ mới, build và triển khai thử đến khi health check hoạt động.

**Service catalog** nên chứa tên, mô tả, owner, repository, pipeline, environment, artifact/deployment, dashboard, runbook và dependency. Metadata sở hữu có thể nằm trong descriptor version-controlled; trạng thái runtime phải được đồng bộ từ nguồn thực tế thay vì nhập tay và sớm lỗi thời.

**Provisioning** nên dùng IaC/controller/provider API có quản lý trạng thái để tạo namespace, quyền IAM, quota, network và secret reference. Không trả plaintext password, token hoặc private key trong kết quả của API tạo dịch vụ. Hệ thống nên hỗ trợ retry an toàn, phát hiện drift và thu hồi tài nguyên theo vòng đời khi dịch vụ ngừng hoạt động.

### 3.4. Mô tả output để nhà phát triển tự xác minh

Một operation thành công có thể cung cấp dữ liệu dạng:

~~~json
{
  "service": "inventory-api",
  "owner": "team-inventory",
  "operationId": "op-5721",
  "provisioningState": "READY",
  "firstDeploymentState": "PENDING",
  "links": {
    "repository": "https://git.example/org/inventory-api",
    "catalog": "https://portal.example/catalog/inventory-api",
    "pipeline": "https://ci.example/projects/inventory-api",
    "environment": "https://portal.example/environments/inventory-api/dev",
    "dashboard": "https://observe.example/d/inventory-api"
  }
}
~~~

Các URL có đuôi **example** là minh họa. Với tài nguyên chưa sẵn sàng, link có thể dẫn tới tiến độ hoặc mô tả phần đang chờ. Không báo “hoàn tất” khi còn bước quan trọng đang thất bại.

## 4. Giai đoạn B — Thiết kế kiểm thử và quality gates

Golden path phải khởi tạo pipeline có các kiểm tra mặc định và cho phép đội dịch vụ bổ sung kiểm thử nghiệp vụ. Hai yêu cầu cần cân bằng là **phản hồi nhanh cho người viết mã** và **đủ bằng chứng an toàn trước khi phát hành**.

### 4.1. Các lớp kiểm thử

| Lớp | Vị trí trong luồng | Mục đích | Ghi chú |
|---|---|---|---|
| Format/lint/static analysis | Pull request, commit | Phát hiện lỗi hiển nhiên nhanh | Phản hồi vị trí và cách sửa cụ thể |
| Unit tests | Pull request, commit | Kiểm tra logic trong đơn vị nhỏ | Chạy độc lập, ổn định |
| Contract/component tests | CI hoặc môi trường tạm | Phát hiện thay đổi API/phụ thuộc không tương thích | Định nghĩa hợp đồng giữa consumer/provider |
| Integration tests | CI có dependency hoặc staging | Kiểm tra database, queue, API thật | Dùng dữ liệu test cô lập |
| Security & supply-chain | CI, trước release | Secret, dependency, image, policy và provenance | Ngưỡng chặn theo rủi ro và quy định |
| Smoke/health tests | Ngay sau deploy | Xác nhận dịch vụ thực sự khởi chạy và phục vụ | Ít case trọng yếu, thời gian ngắn |
| End-to-end tests | Staging/môi trường tương đương | Kiểm tra nghiệp vụ xuyên nhiều dịch vụ | Giảm test dễ flake, quản lý test data |
| Load/resilience tests | Theo kế hoạch hoặc trước thay đổi lớn | Kiểm tra tải, độ bền và hành vi lỗi | Cần baseline và giới hạn chi phí |

Không phải tất cả loại test đều phải chạy và chặn mọi commit. Các kiểm tra nhanh nên ở luồng phản hồi sớm; bài test dài có thể chạy định kỳ hoặc trước phát hành trọng yếu. Tuy nhiên, đường lên production phải có bằng chứng đủ theo mức rủi ro dịch vụ.

### 4.2. Pipeline mang theo từ template

Đây là **pseudo-YAML mô tả ý định**; không phải cấu hình chạy trực tiếp của một nhà cung cấp CI:

~~~yaml
pipeline:
  triggers: [pull_request, merge_to_main]
  stages:
    - name: validate
      tasks: [format, lint, unit_test, contract_test]
    - name: security
      tasks: [secret_scan, dependency_scan, policy_check]
    - name: build
      tasks: [build_image, generate_sbom, record_provenance]
      produces: immutable_artifact
    - name: integrate
      tasks: [integration_test]
    - name: publish
      onlyWhen: main_and_required_checks_pass
      tasks: [push_artifact, publish_build_metadata]
    - name: deploy_dev
      onlyWhen: publish_success
      tasks: [deploy_by_digest, wait_for_readiness, smoke_test]
    - name: notify
      tasks: [update_catalog, publish_links_and_status]
~~~

Một build/release record nên liên kết **commit SHA, build ID, template version, test reports, artifact digest, các kiểm tra bảo mật và người/automation khởi chạy**. Dùng artifact bất biến, chẳng hạn một container image theo digest. Artifact đã được kiểm thử ở staging nên là **đúng artifact được promote lên production**, thay vì build lại với phụ thuộc hoặc môi trường khác.

### 4.3. Quality gate phải minh bạch

Một gate cần trả lời: điều kiện nào bắt buộc, bằng chứng nằm đâu, ai chịu trách nhiệm và làm gì khi vi phạm. Ví dụ:

- Unit tests và các kiểm tra quan trọng bắt buộc pass trước merge.
- Scan không phát hiện secret trong repository; sự cố liên quan secret phải xử lý theo quy trình.
- Artifact được tạo bởi pipeline tin cậy và có định danh rõ ràng.
- Manifest đáp ứng giới hạn quyền, network và cấu hình runtime theo policy.
- Production chỉ nhận release có bằng chứng và phê duyệt theo mức rủi ro.

Có thể cần cơ chế ngoại lệ có người quyết định và lưu audit để xử lý false positive, legacy constraint hoặc tình huống khẩn cấp. Không nên coi mọi cảnh báo từ công cụ quét là lỗi tuyệt đối mà không đánh giá mức nghiêm trọng và tác động.

## 5. Giai đoạn C — Triển khai có kiểm soát và có đường khôi phục

### 5.1. Phân biệt build, release, deploy và rollout

- **Build** biến source code thành artifact, ví dụ image hoặc package.
- **Release** quyết định artifact/phiên bản nào đủ điều kiện đưa tới môi trường hoặc người dùng.
- **Deploy** đưa artifact và cấu hình vào runtime cụ thể.
- **Rollout** mở rộng dần mức phục vụ của phiên bản mới; có thể tiến hành theo đợt hoặc theo tỷ lệ traffic.

Trong luồng tốt, mỗi bước tạo ra bằng chứng truy vết, nhưng không mặc định xảy ra ngay cùng một thời điểm. Đặc biệt, quyết định release production có thể đòi hỏi điều kiện bổ sung dù artifact đã build thành công.

### 5.2. Promote qua các môi trường

~~~mermaid
flowchart LR
    Commit["Commit / Pull request"] --> CI["CI + policy checks"]
    CI --> Artifact["Artifact bất biến"]
    Artifact --> Dev["Deploy dev + smoke test"]
    Dev --> Staging["Promote staging + integration tests"]
    Staging --> Gate{"Đủ điều kiện production?"}
    Gate -- "Chưa" --> Fix["Sửa lỗi / bổ sung bằng chứng"]
    Fix --> Commit
    Gate -- "Đủ" --> Rollout["Rollout production"]
    Rollout --> Verify{"Health / SLI đạt?"}
    Verify -- "Đạt" --> Record["Ghi nhận release"]
    Verify -- "Không" --> Recover["Dừng rollout / rollback / xử lý sự cố"]
~~~

Mỗi môi trường thường khác nhau về quyền, quota, dữ liệu và guardrails:

| Môi trường | Mục tiêu | Kiểm tra chủ yếu | Quyết định chuyển bước |
|---|---|---|---|
| Dev | Phản hồi nhanh cho người viết mã | Health, smoke, integration cơ bản | Tự động nếu đủ điều kiện |
| Staging | Kiểm chứng tích hợp, tương thích và vận hành | E2E, policy, khả năng rollback, kiểm thử theo rủi ro | Dựa vào bằng chứng của release |
| Production | Phục vụ người dùng thật với kiểm soát rủi ro | Readiness, từng bước rollout, telemetry và SLO | Chính sách triển khai và xác minh sau deploy |

**Điểm quan trọng:** phát hành cùng **digest artifact** qua các môi trường để giữ tính nhất quán. Cấu hình môi trường có thể khác, nhưng mọi khác biệt nên được khai báo, truy vết và kiểm tra.

### 5.3. Chọn mô hình triển khai

Hai cách triển khai phổ biến:

| Cách thực hiện | Dòng thao tác | Điểm mạnh | Điều cần kiểm soát |
|---|---|---|---|
| CD trực tiếp | Pipeline gọi API của deployer/runtime để cập nhật workload | Tận dụng hệ thống triển khai đã có | Quyền của pipeline, khả năng audit và drift |
| GitOps | Pipeline cập nhật cấu hình mong muốn trong Git; controller đồng bộ runtime | Lịch sử thay đổi và reconciliation dễ quan sát | Đồng bộ trạng thái thực tế, quyền cập nhật Git và bảo vệ branch |

Golden path có thể chọn một mô hình phù hợp theo môi trường. Tiêu chí chung là **trạng thái mong muốn rõ ràng, triển khai lặp lại được, audit và rollback có kế hoạch**.

### 5.4. Chiến lược rollout

**Rolling update:** thay dần instance cũ bằng instance mới. Phù hợp với nhiều API stateless, nhưng yêu cầu readiness chính xác và tương thích giữa phiên bản cũ/mới trong thời gian chuyển tiếp.

**Blue/green:** duy trì hai nhóm runtime rồi chuyển traffic. Hữu ích khi cần chuyển đổi nhanh nhưng đòi hỏi tài nguyên và hiểu rõ vấn đề dữ liệu/chia sẻ trạng thái.

**Canary:** gửi một phần request đến phiên bản mới, so sánh tín hiệu trước khi mở rộng. Cần phân tích theo phiên bản, đủ lưu lượng đo và điều kiện dừng rollout tin cậy.

Bất kể cách triển khai:

1. Kiểm tra artifact sẽ chạy có đúng digest được phê duyệt.
2. Chờ trạng thái readiness với timeout phù hợp.
3. Chạy smoke test cho đường nghiệp vụ quan trọng.
4. Theo dõi tỷ lệ lỗi, độ trễ, sự bão hòa và tín hiệu nghiệp vụ cần thiết.
5. Dừng hoặc lùi rollout khi ngưỡng rủi ro đã định bị vi phạm.
6. Ghi deployment ID, artifact/commit, môi trường, thời điểm và kết quả.

**Rollback mã ứng dụng không tự động hoàn tác dữ liệu.** Với migration database, cần thiết kế tương thích tiến/lùi hoặc theo chuỗi *expand → migrate → contract*: bổ sung cấu trúc mới, hỗ trợ song song phiên bản cũ/mới, chuyển dữ liệu an toàn rồi mới loại bỏ phần cũ. Backup/restore là một bài toán khôi phục riêng, có thể mất dữ liệu nếu áp dụng thiếu đánh giá.

### 5.5. Điều kiện xác nhận deploy thành công

Một job nói “đã áp manifest” chưa chứng minh dịch vụ hoạt động. Trạng thái **HEALTHY** nên dựa trên:

- Artifact đã chỉ định thực sự có mặt trên runtime.
- Số instance/replica sẵn sàng đạt yêu cầu trong thời gian giới hạn.
- Health và smoke test có kết quả chấp nhận được.
- Không có dấu hiệu bất thường đáng kể trong khoảng kiểm tra sau deploy.
- Lịch sử rollout và catalog cập nhật đúng bản phát hành thực tế.

Nếu telemetry đang gián đoạn, hệ thống phải nhận biết **độ tin cậy thấp của kết quả kiểm tra**. Có thể dừng rollout, sử dụng kiểm tra thay thế hoặc yêu cầu người vận hành quyết định theo policy; không giả định “không có metric lỗi” nghĩa là “không có lỗi”.

## 6. Giai đoạn D — Quan sát dịch vụ từ lúc đầu

**Observability** là khả năng suy ra và điều tra trạng thái bên trong hệ thống thông qua tín hiệu nó phát ra. Template và runtime nên trang bị các tín hiệu cốt lõi ngay từ lần deploy đầu tiên, đồng thời cho phép đội dịch vụ bổ sung chỉ số nghiệp vụ.

### 6.1. Tối thiểu cần quan sát điều gì?

| Tín hiệu | Ví dụ inventory-api | Khi dùng |
|---|---|---|
| **Logs** | Lỗi truy vấn tồn kho, timeout phụ thuộc, thay đổi trạng thái | Điều tra nguyên nhân của sự kiện cụ thể |
| **Metrics** | Request rate, error rate, latency histogram, CPU, memory | Nhìn xu hướng, dashboard, alert |
| **Traces** | HTTP request → inventory-api → database hoặc downstream API | Tìm nút thắt độ trễ và lỗi xuyên dịch vụ |
| **Health/synthetic checks** | Readiness, request thử chức năng chính | Xác minh ứng dụng phục vụ được |
| **Deployment events** | Thời điểm rollout, môi trường, artifact và commit | Liên hệ thay đổi với biến động hệ thống |
| **SLI/SLO** | Tỷ lệ request thành công, độ trễ theo mục tiêu | Theo dõi độ tin cậy từ góc nhìn người dùng |
| **Alert + runbook** | Tỷ lệ lỗi tăng kéo dài, queue lag hay tài nguyên bão hòa | Chủ sở hữu biết cần làm gì khi phát sinh vấn đề |

Với HTTP API, bốn **golden signals** thường được xem xét là **latency**, **traffic**, **errors** và **saturation**. Với worker hoặc batch job, tín hiệu hữu ích có thể là số message chờ, thời gian xử lý, retry, dead-letter count hoặc độ trễ hoàn tất job.

### 6.2. Chuẩn metadata để nối các hệ thống

Một khó khăn thực tế: pipeline biết commit, registry biết image digest, runtime biết pod, còn dashboard chỉ biết một tên ứng dụng khác. Golden path nên thống nhất các trường định danh:

| Trường | Nguồn và nơi sử dụng | Mục đích |
|---|---|---|
| **service.name** | Catalog, deployment, telemetry | Ghép tín hiệu theo một định danh dịch vụ |
| **environment** | Deployment, telemetry, portal | Phân biệt dev, staging, production |
| **service.version** | Artifact, runtime, dashboard | Biết lỗi thuộc bản phát hành nào |
| **commit.sha** | CI, artifact metadata, deployment event | Truy ngược tới source code |
| **artifact.digest** | Registry, release và runtime | Xác nhận đúng artifact đang chạy |
| **deployment.id** | CD, dashboard annotation | Liên kết sự cố với lần deploy |
| **owner** | Catalog, alert routing | Xác định người/nhóm chịu trách nhiệm |
| **trace_id** | Trace, logs liên quan | Điều tra một request xuyên thành phần |

Tên thuộc tính cụ thể có thể được ánh xạ theo semantic conventions mà hệ telemetry của tổ chức sử dụng. Giữ định danh ổn định qua các công cụ quan trọng hơn việc áp cùng một tên field cho mọi sản phẩm.

**Quy tắc dữ liệu:** không ghi secret, access token hoặc dữ liệu cá nhân nhạy cảm vào logs/traces. Không đưa định danh không giới hạn như user ID, order ID, request ID vào label metric có cardinality rất cao; dùng trace/log với phân quyền, sampling và retention thích hợp để điều tra chi tiết.

### 6.3. Tích hợp instrumentation trong template

Template có thể gắn SDK/agent hoặc cấu hình tự động thu thập telemetry. Ví dụ **manifest ý định**, không phải file cấu hình thực thi của một OpenTelemetry SDK/Collector:

~~~yaml
telemetry:
  serviceName: inventory-api
  environment: staging
  resourceAttributes:
    service.version: "1.8.2"
    team: team-inventory
  signals:
    traces: enabled
    metrics: enabled
    logs: enabled
  export:
    via: platform-collector
~~~

Ở runtime thật, platform sẽ ánh xạ các giá trị cần thiết sang cơ chế tích hợp cụ thể và quản lý endpoint, certificate/quyền truy cập bằng cấu hình an toàn.

Log có cấu trúc giúp truy vấn và liên kết với trace:

~~~json
{
  "timestamp": "2026-12-01T08:30:12Z",
  "severity": "ERROR",
  "service": "inventory-api",
  "environment": "staging",
  "version": "1.8.2",
  "trace_id": "52a1e3d43ad24da0bc2827072a4c4b19",
  "event": "inventory_lookup_failed",
  "dependency": "inventory-db",
  "error_type": "timeout"
}
~~~

**Template nên có instrumented health và dashboard mẫu**; đội dịch vụ vẫn phải thêm tín hiệu nghiệp vụ để phát hiện lỗi “HTTP 200 nhưng kết quả kinh doanh sai”.

### 6.4. SLI, SLO và cảnh báo

**SLI (Service Level Indicator)** là phép đo chất lượng cụ thể. **SLO (Service Level Objective)** là mức mục tiêu trong khoảng thời gian xác định.

Ví dụ minh họa với inventory-api:

~~~text
Availability SLI =
    số request hợp lệ có kết quả thành công
    / tổng số request hợp lệ

Latency SLI =
    số request hợp lệ hoàn tất dưới ngưỡng độ trễ
    / tổng số request hợp lệ

SLO availability, ví dụ giả định:
    ít nhất 99,9% request hợp lệ thành công trong 30 ngày
~~~

Phải định nghĩa rõ request nào được tính, trạng thái nào là thành công, phạm vi người dùng, trường hợp loại trừ và nguồn đo. Con số **99,9% chỉ là ví dụ**, không phải ngưỡng chung cho mọi loại dịch vụ.

Alert nên kích hoạt khi có vấn đề cần hành động, có owner và runbook. Ví dụ cảnh báo burn rate error budget hoặc tỷ lệ lỗi tăng bền vững có thể hữu ích hơn việc gửi hàng chục thông báo mỗi lần một instance khởi động lại. Cần tránh cảnh báo gây nhiễu.

### 6.5. Dashboard nối thẳng với hoạt động triển khai

Dashboard mặc định nên hiển thị:

- Traffic, error rate, latency, saturation và trạng thái các dependency quan trọng.
- Phiên bản đang chạy và mốc deployment/rollback dưới dạng annotation.
- SLO/SLI và cảnh báo đang hoạt động, có người nhận.
- Nút/đường liên kết lọc logs và traces theo service, environment, version, thời gian.
- Runbook và thông tin team chịu trách nhiệm.

Ví dụ: sau deploy, p95 latency tăng. Developer mở catalog → dashboard production → mốc deploy → trace của phiên bản mới → nhận ra truy vấn database chậm → rollback hoặc triển khai sửa lỗi theo chính sách. Đây là điểm chứng minh việc liên kết **deploy** với **observe** tạo ra giá trị thực tế.

## 7. Một hành trình cụ thể với inventory-api

| Bước | Hành động của developer | Hành động của nền tảng | Bằng chứng thành công |
|---|---|---|---|
| 1. Chọn golden path | Chọn template HTTP API, nhập tên và owner | Hiển thị phạm vi, chi phí/quota khi có, policy áp dụng | Input hợp lệ và có bản xem trước |
| 2. Khởi tạo | Xác nhận yêu cầu | API xác thực và tạo operation; scaffolder sinh repo | Repo và catalog entry đã liên kết |
| 3. Cấp môi trường | Theo dõi trạng thái | IaC/controller cấp quyền, quota, secret reference | Môi trường ready và có audit record |
| 4. Viết code | Tạo endpoint nghiệp vụ, unit tests | CI cung cấp runner, tiêu chuẩn test và scan | Pull request qua kiểm tra |
| 5. Build | Merge khi đủ điều kiện | CI build, sinh artifact, ghi commit/digest | Artifact bất biến được công bố |
| 6. Deploy dev | Xem kết quả và sửa lỗi nếu có | CD deploy, kiểm tra readiness/smoke | Endpoint hoạt động, deployment healthy |
| 7. Promote staging | Xác nhận integration test và thay đổi hợp đồng | Đưa **cùng artifact** lên staging | Test và release record |
| 8. Production | Thực hiện trách nhiệm phê duyệt khi cần | Policy gate, rollout, giám sát, rollback | Phiên bản đúng, SLI và health đạt |
| 9. Vận hành | Xem dashboard, xử lý cảnh báo | Telemetry và alert routing | Có thông tin để điều tra |
| 10. Cải tiến | Góp ý bước vướng mắc | Đo hoàn tất và nâng version lộ trình | Golden path cải tiến có kiểm chứng |

### Ví dụ API nghiệp vụ

Nhóm thêm endpoint tra cứu:

~~~http
GET /api/inventory/SKU-1001
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{ "sku": "SKU-1001", "available": 42 }
~~~

Kiểm thử tự động nên xác minh ít nhất: response đúng hợp đồng, mã SKU không tồn tại được xử lý rõ, lỗi dependency không làm hỏng toàn hệ thống và log không chứa dữ liệu nhạy cảm. Sau deploy, smoke test thực hiện request an toàn với dữ liệu thử và ghi liên kết tới trace của lần kiểm tra đó.

### Những liên kết người dùng nhận được

Khi mọi bước đầu tiên hoàn tất, portal/catalog nên có một trang nơi developer tìm thấy:

- Repository và commit hiện hành.
- Các job CI, test report, policy gate và image digest.
- Deployment ID, môi trường, trạng thái rollout và version.
- Endpoint, logs, dashboard, traces, alerts và runbook.
- Owner dịch vụ, kênh hỗ trợ, các tài nguyên phụ thuộc.
- Lịch sử thay đổi, liên kết rollback và cách xin mở rộng tài nguyên.

Không nên yêu cầu developer ghi nhớ một danh sách URL rời rạc. Catalog là điểm định tuyến tới các hệ thống nguồn có dữ liệu đáng tin.

## 8. Thiết kế đường lỗi từ đầu

Đường chuẩn đáng tin phải có hành vi có chủ đích khi thất bại, kể cả thất bại một phần.

| Tình huống | Nền tảng cần làm | Người dùng cần biết |
|---|---|---|
| Tên dịch vụ trùng | Từ chối trước khi cấp tài nguyên | Tên trùng với entry nào và cách đổi |
| Thiếu quyền/team owner không hợp lệ | Nêu policy và quyền bị thiếu | Cách được cấp quyền hoặc chọn đúng owner |
| Không đủ quota | Dừng có kiểm soát, không tạo resource thừa | Mức quota, profile khác hoặc kênh xin mở rộng |
| Gửi request tạo hai lần | Dùng idempotency key, kiểm tra payload | Trạng thái của operation đã tồn tại |
| Repo tạo xong nhưng IaC lỗi | Lưu trạng thái từng bước và tài nguyên đã tạo | Bước lỗi, khả năng retry và hỗ trợ |
| CI test hoặc scan fail | Không publish release thiếu điều kiện | Link test report, hướng sửa, ngoại lệ nếu được phép |
| Deploy timeout/không ready | Không xác nhận healthy, ghi sự kiện lỗi | Logs/sự kiện và điều kiện rollback |
| Canary gây lỗi | Dừng tăng traffic, rollback khi cần | Phạm vi ảnh hưởng, phiên bản trước, owner |
| Telemetry mất dữ liệu | Báo độ tin cậy kiểm tra thấp | Kiểm tra thay thế và trạng thái hệ quan sát |
| Migration dữ liệu không tương thích | Không tự rollback schema tùy tiện | Kế hoạch migration, backup/restore và người quyết định |

### Sáu nguyên tắc phục hồi

1. **Idempotency:** retry cùng một yêu cầu không tạo tài nguyên trùng ngoài ý muốn.
2. **Bounded retries:** có backoff và giới hạn số lần; chỉ retry lỗi có khả năng phục hồi.
3. **Bù trừ có phân loại:** có thể dọn tài nguyên thử không có dữ liệu theo policy; dữ liệu cần xem xét trước khi xóa.
4. **Trạng thái chi tiết:** mỗi bước có thời điểm, kết quả, mã lỗi, nguyên nhân có thể hành động.
5. **Không làm lộ bí mật:** logs của pipeline/provisioner ẩn dữ liệu nhạy cảm, tài khoản máy có quyền tối thiểu.
6. **Can thiệp con người khi cần:** thao tác hủy dữ liệu, đảo migration hoặc xử lý production không thể thực hiện mù quáng.

## 9. Chính sách bảo vệ tại từng điểm của hành trình

| Thời điểm | Guardrails cần xem xét |
|---|---|
| Khai báo dịch vụ | Owner hợp lệ, authorization, phân loại dữ liệu, naming, quota |
| Khởi tạo repository | Branch protection, cấu hình an toàn, không nhúng secret, template version |
| CI và đóng gói | Test, scan, policy, artifact origin và định danh bản build |
| Provisioning | IaC policy, IAM ít quyền, network, resource limits, audit |
| Promote/production | Artifact đủ bằng chứng, phê duyệt theo rủi ro, quyền deploy |
| Rollout | Readiness, giới hạn tác động, quan sát SLI, đường rollback |
| Vận hành | Alert owner, quyền xem telemetry, retention, bảo vệ dữ liệu |
| Ngừng dịch vụ | Thu hồi quyền, backup/retention và dọn tài nguyên có kiểm soát |

Nên phân biệt **mặc định khuyến nghị**, **cảnh báo chấp nhận được với điều kiện**, và **quy tắc bắt buộc**. Chính sách được áp ở nhiều lớp: kiểm tra đầu vào giúp phản hồi sớm; kiểm tra lúc cấp tài nguyên và triển khai giúp ngăn thay đổi không phù hợp; audit giúp truy vết.

## 10. Đo end-to-end thay vì chỉ đếm số repo đã tạo

IDP là sản phẩm nội bộ, nên đội nền tảng phải đo cả **khả năng hoàn tất nhiệm vụ** và **chất lượng trải nghiệm**.

| Chỉ số | Định nghĩa thực hành | Dùng để |
|---|---|---|
| Time to first healthy deployment | Từ yêu cầu tạo dịch vụ hợp lệ tới deployment đầu tiên đạt DoD và health/smoke | Phát hiện bước chờ và ma sát |
| Self-service completion rate | Yêu cầu hợp lệ hoàn tất không cần ticket thủ công / tổng yêu cầu hợp lệ | Đánh giá năng lực tự phục vụ |
| Thất bại theo giai đoạn | Tỷ lệ operation lỗi ở bootstrap, provisioning, test, deploy, observe | Ưu tiên sửa nguyên nhân lặp lại |
| Pipeline feedback time | Từ commit/PR đến kết quả kiểm tra cần thiết đầu tiên | Cải thiện tốc độ vòng phản hồi |
| Deployment reliability | Tỷ lệ rollout thành công và thời gian khôi phục khi lỗi | Cải thiện guardrail và khả năng rollback |
| Golden-path adoption | Tỷ lệ use case thuộc phạm vi hỗ trợ dùng lộ trình chuẩn | Kiểm tra đường chuẩn có hấp dẫn và đủ tính năng |
| Developer satisfaction | Khảo sát và phỏng vấn về khả năng tìm, dùng, debug, hỗ trợ | Điều chỉnh trải nghiệm như một sản phẩm |

Để số liệu có ý nghĩa, hãy định nghĩa **start = yêu cầu hợp lệ được nhận**, **end = deploy đầu tiên đạt health check theo DoD**. Phân biệt request bị hủy, policy reject, lỗi nền tảng và lỗi ứng dụng. Theo dõi cả trung vị và phân vị cao (chẳng hạn p90) để nhận ra những hành trình mất thời gian bất thường.

Nhóm chỉ số DORA có thể hỗ trợ đánh giá năng lực phân phối phần mềm rộng hơn, nhưng các thay đổi về deployment frequency, lead time, change failure hoặc recovery time còn chịu ảnh hưởng từ quy trình và đặc điểm đội sản phẩm; không nên quy toàn bộ cho golden path.

### Vòng phản hồi

1. Xem bước nào người dùng bỏ dở, phải mở ticket hoặc retry nhiều lần.
2. Đối chiếu telemetry của nền tảng với phản hồi từ developer.
3. Phân nhóm nguyên nhân: UX/tài liệu, template, quota/policy, CI, provisioning, observability.
4. Sửa theo mức ảnh hưởng, đưa vào backlog và phát hành phiên bản có ghi chú thay đổi.
5. Dùng dịch vụ mẫu để kiểm chứng lại hành trình, theo dõi các chỉ số trước/sau.

Đội nền tảng cần quản lý version và migration path của template: một template mới **không tự động cập nhật các repository đã sinh trước đây**. Phải có cơ chế nâng cấp và thời gian hỗ trợ hợp lý.

## 11. Lộ trình triển khai theo độ trưởng thành

| Mốc | Phạm vi thực hiện | Tiêu chí đạt |
|---|---|---|
| **MVP từ đầu đến cuối** | Một template HTTP API, repo, dev environment, CI, first deploy, log link | Developer thực đi hết luồng; có thể xác minh thành công/lỗi |
| **Tăng độ tin cậy** | Idempotency, policy, operation status, retries, catalog, dashboard | Tỷ lệ hoàn tất tăng, ticket hỗ trợ giảm |
| **Sẵn sàng production** | Promotion artifact bất biến, rollout có kiểm soát, alert/runbook và phân vai | Diễn tập rollback và ứng cứu được |
| **Mở rộng use case** | Worker, database/queue, nhiều runtime, template version/migration | Mỗi golden path mới có owner, DoD và chỉ số riêng |

Không cần xây mọi tích hợp từ ngày đầu, nhưng **MVP phải chạy hết một vòng nhỏ**: tạo → test → deploy → quan sát → xử lý lỗi phổ biến. Sau đó mới mở rộng số loại dịch vụ và độ phức tạp.

## 12. Checklist nghiệm thu và bài tập

### Checklist cho luồng tạo dịch vụ hoàn chỉnh

- [ ] Golden path ghi rõ đối tượng, use case, phạm vi hỗ trợ và cơ chế ngoại lệ.
- [ ] Portal/API có input contract, authorization, policy check và thông báo lỗi dễ hiểu.
- [ ] Provisioning có operation ID, idempotency, trạng thái từng bước, audit và retry có kiểm soát.
- [ ] Template tạo repo build được, có test, pipeline, descriptor catalog và tài liệu.
- [ ] Catalog có owner và liên kết Git, CI, môi trường, deployment, dashboard, runbook.
- [ ] Provisioning cấp quyền, quota, network và secret reference an toàn.
- [ ] CI chạy quality gates, cung cấp test report và tạo artifact bất biến có metadata.
- [ ] Môi trường tiếp theo dùng đúng artifact đã được xác minh.
- [ ] CD kiểm tra readiness/smoke và có phương án rollout/rollback theo rủi ro.
- [ ] Có kế hoạch tương thích dữ liệu khi deployment kèm migration.
- [ ] Logs, metrics, traces và deployment events đủ metadata để truy vết.
- [ ] Có owner của alert, SLI/SLO phù hợp, dashboard và runbook.
- [ ] Đã diễn tập ít nhất các tình huống: trùng request, thiếu quota, CI fail và deploy không ready.
- [ ] Có DoD và đo thời gian từ yêu cầu tới first healthy deployment.
- [ ] Golden path có owner sản phẩm, kênh hỗ trợ, version, changelog và kế hoạch cải tiến.

### Bài tập thiết kế

Hãy áp dụng cùng quy trình cho **notification-worker** nhận message từ hàng đợi và gửi thông báo. Hãy trả lời:

1. API tạo dịch vụ cần những đầu vào nào về queue, quyền, owner, môi trường, resource profile và phân loại dữ liệu?
2. Template nên sinh những test gì để kiểm tra xử lý lặp, retry và dead-letter?
3. Dịch vụ không phục vụ HTTP request của người dùng thì **first healthy deployment** cần được xác minh bằng những tín hiệu nào?
4. Thay vì HTTP latency, dashboard nên hiển thị queue lag, processing duration, retry rate và dead-letter count ra sao?
5. Nếu phiên bản mới làm số message bị retry tăng nhanh, pipeline, alert, dashboard và runbook phối hợp thế nào để dừng rollout và khôi phục?
6. Làm sao đo số lần developer phải nhờ người hỗ trợ trong hành trình đầu tiên?

**Tiêu chí đạt:** bản thiết kế cho thấy được đầu vào → provisioning → test → artifact → deploy → quan sát → xử lý lỗi; có owner và bằng chứng xác minh tại các điểm chuyển bước.

## Kết luận

Thiết kế golden path là thiết kế một **hành trình làm việc đầy đủ, lặp lại được và có thể hỗ trợ** cho lập trình viên trên Internal Developer Platform. Dòng công việc phải nối service catalog, template, self-service API, cấp tài nguyên, CI/CD, chính sách bảo vệ và quan sát thành một hệ thống nhất quán. Mỗi giai đoạn đều cần điều kiện thành công, đường lỗi và bằng chứng kiểm tra; mỗi deployment cần truy vết tới artifact/commit; telemetry cần giúp xác định ảnh hưởng release và hướng dẫn khôi phục. Khi đội nền tảng đo được việc người dùng thực sự tạo, kiểm thử, triển khai và vận hành dịch vụ dễ dàng hơn, golden path mới tạo ra giá trị như một sản phẩm nội bộ.


