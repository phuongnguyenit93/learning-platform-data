# Thiết kế chạy lại hoặc quay lui bằng quy trình triển khai đã kiểm chứng trên Bitbucket

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **rerun pipeline/step**, **retry thao tác triển khai**, **redeploy bản phát hành**, **rollback**, **roll-forward** và **git revert** theo hậu quả thực tế.
2. Thiết kế release record truy vết từ **pull request, commit SHA, build run, artifact digest, cấu hình và môi trường** đến kết quả triển khai.
3. Xác định một **known-good release** bằng bằng chứng test, artifact bất biến, cấu hình tương thích và dấu hiệu vận hành, không suy đoán từ tên branch/tag.
4. Tổ chức các bước **preflight → phê duyệt → thực thi → kiểm chứng → chốt/khôi phục** bằng Bitbucket Pipelines và deployment environment.
5. Hiểu hạn chế khi **rerun pipeline cũ**: artifact hết hạn, secret/config thay đổi, dependencies không ghim phiên bản, trạng thái database mới và kết quả chạy lại có thể khác lần trước.
6. Chọn chiến lược giảm tác động sự cố: **rollback ứng dụng, roll-forward sửa lỗi, feature flag, traffic switch, blue-green/canary**, kèm điều kiện an toàn đối với database/schema.
7. Bảo vệ production bằng **deployment permissions, branch restrictions, merge checks, secured variables, manual gates, least privilege**, và tránh chạy trùng khi có webhook/retry.
8. Đo hiệu quả phục hồi bằng **health checks, error rate, latency, business smoke tests, logs, tracing** và audit, không đánh đồng `Successful` với phục hồi thành công.
9. Viết runbook và thực hành mô phỏng ở **sandbox/staging**, có tiêu chí rollback, cách dừng an toàn và kế hoạch hậu kiểm.

Bài thuộc chương **Triển khai** của mô-đun **COLLABORATION_BITBUCKET**. Trong quy trình DevOps sử dụng workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook và runner, một pipeline có thể đã xây dựng bản phát hành đúng nhưng lần triển khai gặp lỗi do mạng, cấu hình hoặc mã không tương thích với dữ liệu mới. Khi đó nhóm cần **phục hồi dịch vụ có kiểm soát**, không đơn giản nhấn Run hoặc Re-run nhiều lần.

> **Phạm vi:** Các ví dụ mô tả **Bitbucket Cloud Pipelines** và kiến trúc triển khai mẫu. Ứng dụng, registry, môi trường, API, SHA, thời gian và log đều **giả định**. Bitbucket giúp tổ chức quy trình, nhưng **không tự cung cấp một lệnh rollback ứng dụng phổ quát** cho mọi nền tảng. Lệnh deploy/traffic-switch/DB phải do hệ thống Kubernetes, VM, PaaS, GitOps hoặc công cụ phát hành tương ứng đảm nhiệm. **Không chạy ví dụ thay đổi production nếu chưa được phê duyệt, chưa có kiểm tra quyền và runbook đầy đủ.**

## 1. Vì sao cần thiết kế chạy lại và quay lui từ trước khi phát hành?

### 1.1. Một sự cố rất thường gặp

Giả sử repository `acme-lab/checkout-api` vừa merge PR `PAY-142` vào `main`. Bitbucket Pipelines xây container image và triển khai lên production. Sau khi nhận traffic thật, lượng HTTP 500 tăng vì service mới đọc cấu hình khác với bản cũ.

Một người vận hành đề nghị **“chạy lại deployment pipeline”**. Câu hỏi quan trọng là:

- Pipeline trước thất bại giữa chừng hay đã triển khai thành công nhưng ứng dụng chạy lỗi?
- Muốn thử lại **cùng artifact** hay muốn quay về **artifact của lần phát hành trước**?
- Mã nguồn `main` đã thay đổi sau lần deploy chưa?
- Biến môi trường, database schema, secrets và chính sách traffic đã thay đổi chưa?
- Việc chạy lại có thao tác **không idempotent** như migrate, tạo tài nguyên hay gửi email không?
- Đâu là **bằng chứng** cho thấy bản cũ thật sự hoạt động tốt và vẫn tương thích dữ liệu hiện tại?

Nếu thiếu câu trả lời, hành động “Run again” có thể triển khai **một revision khác**, lặp lại migrate hoặc xóa trạng thái, và khiến sự cố nghiêm trọng hơn.

### 1.2. Quan sát quy trình từ commit đến production

```mermaid
flowchart TD
    A["PR + code review<br/>merge checks"] --> B["Merge vào branch được bảo vệ"]
    B --> C["Build / test / scan"]
    C --> D["Artifact bất biến<br/>digest + provenance"]
    D --> E["Staging / smoke checks"]
    E --> F{"Release gate:<br/>quyền + bằng chứng"}
    F -- "Chưa đạt" --> X["Dừng, khắc phục"]
    F -- "Đạt" --> G["Triển khai production"]
    G --> H["Health + SLO + business tests"]
    H --> I{"Đạt tiêu chí vận hành?"}
    I -- "Có" --> J["Chốt release record"]
    I -- "Không" --> K{"Quyết định phục hồi"}
    K --> L["Retry cùng artifact<br/>nếu lỗi tạm/idempotent"]
    K --> M["Rollback known-good<br/>nếu tương thích"]
    K --> N["Roll-forward / flag / traffic switch"]
    L --> H
    M --> H
    N --> H
```

Sơ đồ **không có ý nghĩa** cứ triển khai lỗi là phải rollback. Nhóm phải chọn **đúng hành động** theo nguyên nhân, độ khẩn cấp và tính tương thích hệ thống.

### 1.3. Mục tiêu của một quy trình khôi phục tốt

| Mục tiêu | Câu hỏi kiểm chứng |
| --- | --- |
| **Đúng bản phát hành** | Có nhận diện được artifact bằng digest/phiên bản bất biến không? |
| **Đúng môi trường** | Có triển khai vào staging hay production theo quyền được cấp không? |
| **Không chạy trùng** | Retry/webhook/manual click có làm deploy hai lần không? |
| **Không phá dữ liệu** | Schema/data mới có tương thích bản cũ không? |
| **Có điểm dừng** | Có timeout, rollback criteria, owner và kill switch không? |
| **Có bằng chứng phục hồi** | Health, error rate, latency, smoke test và business transactions đã ổn không? |
| **Truy vết được** | Ai phê duyệt, chạy pipeline nào, SHA và artifact nào, lúc nào? |

**Thành công** không chỉ là một step trả exit code 0. Đây là việc **khôi phục trạng thái phục vụ người dùng đã được chứng minh** theo tiêu chí được nhóm thống nhất trước.

## 2. Sáu thao tác rất dễ bị nhầm với nhau

### 2.1. Bảng phân biệt

| Thao tác | Bản chất | Nên dùng khi | Rủi ro |
| --- | --- | --- | --- |
| **Rerun pipeline** | Chạy lại pipeline run hoặc tạo run tương đương | Cần lặp test/build/job theo quy trình | Có thể dùng scripts, dependencies, secrets hoặc artifact khác; side effects lặp. |
| **Rerun step** | Chạy lại một step trong run theo tính năng UI/API hỗ trợ | Step lỗi tạm thời và được phép retry | Artifact đầu vào hết hạn, không idempotent, thay đổi trạng thái ngoài CI. |
| **Retry deploy cùng artifact** | Gọi lại thao tác deploy trên **cùng digest** | Upload/network lỗi nhất thời, deployment chưa hoàn tất | Có thể ghi đè/khởi tạo tài nguyên nhiều lần nếu công cụ không idempotent. |
| **Redeploy release đã biết** | Triển khai lại một release record/artifact rõ ràng | Khôi phục hạ tầng bị mất hoặc tái tạo môi trường | Config/DB hiện tại khác; artifact cũ không còn. |
| **Rollback** | Đưa runtime/traffic/config trở về **trạng thái hoạt động đã kiểm chứng** | Bản mới gây lỗi, bản trước vẫn an toàn tương thích | Mất thay đổi dữ liệu, đảo schema sai hoặc rollback traffic không đầy đủ. |
| **Roll-forward** | Sửa và đưa **bản mới hơn** để khắc phục | Rollback không an toàn/không khả thi; lỗi có fix nhanh đã test | Thêm thay đổi lúc incident, cần gate và kiểm chứng cẩn thận. |

**Git revert** là thao tác tạo commit đảo thay đổi Git; nó **không tự quay lại deployment đang chạy**. Revert GitOps manifest có thể khiến controller cập nhật môi trường sau khi qua quy trình review/sync, nhưng kết quả runtime vẫn phải kiểm chứng.

### 2.2. Ví dụ bằng các release

```text
R-101  source SHA A  -> OCI digest sha256:aaa... -> production ổn định
R-102  source SHA B  -> OCI digest sha256:bbb... -> production lỗi
R-103  source SHA C  -> OCI digest sha256:ccc... -> bản sửa tương lai
```

Nếu **R-102 thất bại vì mạng trước khi cập nhật runtime**, retry deploy **R-102** có thể hợp lý sau khi xác minh tính idempotent.

Nếu **R-102 đã lên production và tạo nhiều HTTP 500**, chạy lại R-102 không loại bỏ lỗi ứng dụng. Đội có thể chọn rollback về **R-101** nếu database tương thích, hoặc triển khai **R-103** sau khi kiểm thử và được phê duyệt.

Nếu `main` đã là SHA C, chạy pipeline build từ branch `main` để “quay về R-101” sẽ **xây artifact C**, không phải dùng lại artifact A.

### 2.3. Cần quyết định ở tầng nào?

| Tầng bị lỗi | Ví dụ | Hành động có thể phù hợp |
| --- | --- | --- |
| **CI/build** | Dependency registry tạm lỗi; build chưa tạo artifact | Rerun build sau khi kiểm tra reproducibility/đầu vào. |
| **Artifact publication** | Push image tới registry timeout, digest chưa xác nhận | Retry publish có kiểm tra digest và trạng thái registry. |
| **Deployment orchestration** | Controller tạm mất kết nối trước khi áp dụng | Retry apply idempotent hoặc reconcile desired state. |
| **Application/runtime** | Bản mới phản hồi sai, memory leak | Rollback release, disable feature, route traffic lại hoặc roll-forward. |
| **Configuration** | Sai environment variable | Khôi phục config version đã biết, test lại; không nhất thiết rollback code. |
| **Data/schema** | Migration làm mất cột phục vụ bản cũ | Rollback app có thể nguy hiểm; cần chiến lược data/roll-forward riêng. |
| **Infrastructure** | Load balancer/secret permissions thay đổi | Sửa hạ tầng hoặc rollback IaC có kiểm chứng, giữ audit. |

**Không có nút “Rollback” nào trong Bitbucket Cloud có thể tự giải quyết mọi tầng.** Pipeline chỉ là công cụ điều phối tác vụ của nền tảng đích.

## 3. Xác định “known-good” bằng artifact bất biến

### 3.1. Vì sao branch và tag thôi chưa đủ?

`main` là một ref **có thể tiến**. Tag Git có thể bị di chuyển nếu chính sách cho phép. Container tag `:latest` có thể trỏ tới image mới bất kỳ; ngay cả tag dạng `:1.4.2` cũng có thể bị đẩy lại nếu registry cho phép ghi đè.

Với một release cần khôi phục, nên gắn:

- **Commit SHA đầy đủ**: source code đã build.
- **Pipeline run ID/build number**: nơi build/test.
- **Artifact identity bất biến**: container image **digest**, checksum gói hoặc artifact ID được bảo vệ khỏi ghi đè.
- **Build provenance**: cấu hình, toolchain, các dependencies đã khóa, SBOM/signature khi policy yêu cầu.
- **Deployment manifest/config version**: các biến, chart/manifest/IaC version không nhạy cảm.
- **Environment và thời điểm**: staging/production, region/cluster/namespace.
- **Bằng chứng kiểm chứng**: test, scan, health, SLO và quyết định phê duyệt.

### 3.2. Release record mẫu

```yaml
release_id: "checkout-api-2026.12.15-042"
repository: "acme-lab/checkout-api"
source_commit: "<FULL_40_CHAR_GIT_SHA>"
pull_requests:
  - 142
build:
  pipeline_run: "<BITBUCKET_RUN_LINK>"
  build_number: 426
artifact:
  registry: "registry.example.invalid/checkout-api"
  digest: "sha256:<FULL_IMMUTABLE_DIGEST>"
  signature_verified: "<TRUE_OR_FALSE_WITH_EVIDENCE>"
config:
  revision: "<CONFIG_OR_GITOPS_COMMIT_SHA>"
  schema_compatibility: "<VERIFIED_RANGE_OR_NOT_TESTED>"
deployment:
  environment: "production"
  region: "<APPROVED_REGION>"
  started_at_utc: "<ISO8601>"
  completed_at_utc: "<ISO8601_OR_NULL>"
approval:
  ticket: "REL-042"
  actor: "<AUTHORIZED_ID>"
  decision: "<APPROVED_OR_REJECTED>"
verification:
  health: "<RESULT>"
  error_rate: "<OBSERVED_VALUE_AND_WINDOW>"
  latency_p95: "<OBSERVED_VALUE_AND_WINDOW>"
  business_smoke: "<PASS_FAIL_OR_NOT_RUN>"
result: "<SUCCEEDED_FAILED_ROLLED_BACK_OR_UNKNOWN>"
```

Đây là **mẫu metadata**, không phải một schema chuẩn Bitbucket tự sinh. Các giá trị trong dấu `<...>` cần điền từ **nguồn đáng tin**; không ghi token, secret hoặc dữ liệu khách hàng vào release record.

### 3.3. Xây một lần, quảng bá cùng artifact

Một mô hình đáng tin:

```text
Source SHA A
    |
    v
Build once + test + scan -> image digest D
    |
    +-> Deploy D to staging -> validate
    |
    +-> Promote the SAME digest D to production
    |
    +-> If needed, redeploy known-good digest D_previous
```

**Không rebuild từ Git commit cũ khi rollback nếu đã có artifact bất biến hợp lệ**, vì build lại có thể kéo package/image mới, dùng secrets mới hoặc tạo binary khác. Nếu artifact cũ không còn, phục hồi cần một quy trình **rebuild được kiểm chứng**, không giả định byte-for-byte giống bản trước.

### 3.4. Điều kiện để chọn bản known-good

Một release chỉ nên được xem là ứng viên rollback khi:

1. Có artifact bất biến và còn tải được từ registry/storage tin cậy.
2. Artifact có provenance/checksum/signature phù hợp policy.
3. Đã được triển khai thành công trước đây và có **runtime evidence**.
4. Tương thích database schema/dữ liệu/configuration **hiện tại**, hoặc có kế hoạch chuyển đổi an toàn.
5. Không có lỗ hổng/incident khiến việc quay lại bản đó trở nên nguy hiểm.
6. Có thể thực thi rollback bằng quyền, đường mạng và công cụ đang sẵn sàng.
7. Có **kế hoạch kiểm chứng** cùng thời gian quan sát sau rollback.

Một bản “chạy tốt tháng trước” **không tự động** là bản rollback an toàn hôm nay nếu migration hoặc API contract đã đổi.

## 4. Thiết kế runbook: ai được quyết định điều gì?

### 4.1. Các vai trò

| Vai trò | Trách nhiệm chính |
| --- | --- |
| **Incident commander / release owner** | Đánh giá mức ảnh hưởng, chọn phương án và điều phối truyền thông. |
| **Application owner** | Xác định bản known-good, kiểm tra API/DB compatibility và business impact. |
| **Platform/SRE** | Kiểm tra môi trường deploy, runner/CI, registry, traffic, observability và thực thi có quyền. |
| **Database owner** | Đánh giá migration, dữ liệu, backup/restore và hướng phục hồi. |
| **Security** | Xem quyền, secrets, supply chain, khả năng attacker kiểm soát artifact hoặc runner. |
| **Reviewer/approver** | Phê duyệt thay đổi theo chính sách, không tự coi việc có token là phê duyệt. |

Trong nhóm nhỏ một người có thể đảm nhiệm nhiều vai trò, nhưng vẫn cần **người phê duyệt và bằng chứng thực hiện** phù hợp chính sách.

### 4.2. Cổng quyết định tối thiểu

Trước khi retry/rollback:

- Xác nhận **môi trường** và repository bị ảnh hưởng.
- Ghi **incident/ticket ID**, mức độ tác động và người ra quyết định.
- Xác định **artifact đang chạy** và **target artifact** bằng digest, không chỉ tag.
- Ghi timestamp/SHA của deployment gần nhất.
- Kiểm tra database/data contract có thể quay lui không.
- Xác nhận có **backup/snapshot** theo RPO, nếu có rủi ro thay đổi dữ liệu.
- Chọn chính xác **hành động** (retry, redeploy, rollback hay roll-forward).
- Chốt **ngưỡng abort**, timeout, metric theo dõi và thời gian quan sát.
- Kiểm tra quyền dùng deployment environment và secrets; không dùng admin token chia sẻ.
- Sẵn sàng kênh cập nhật cho developer, QA, sản phẩm và người dùng bị ảnh hưởng.

### 4.3. Runbook không phải chỉ là một nút bấm

Một runbook thực tế phải trả lời ba vấn đề:

**Trước thao tác:** “Hành động nào an toàn, ai cho phép và bằng chứng lựa chọn artifact?”

**Trong thao tác:** “Bước nào đang được thực hiện, chạy idempotent chưa, quan sát lỗi nào để dừng?”

**Sau thao tác:** “Người dùng đã được phục vụ bình thường chưa, có đủ bằng chứng kết thúc incident không?”

Không nên đưa các lệnh phá hủy hoặc script rollback không giới hạn vào một pipeline mà bất kỳ developer có quyền Write cũng có thể bấm chạy với production credentials.

## 5. Thiết kế Bitbucket Pipelines cho retry và rollback

### 5.1. Ba lớp cấu hình

Trong Bitbucket Cloud, đội thường tách:

1. **CI pipeline:** build/test/scan và publish artifact bất biến.
2. **Promotion pipeline:** lấy artifact đã được kiểm chứng, triển khai qua môi trường theo quyền và gates.
3. **Recovery pipeline:** xác minh incident, release target và quyền, sau đó **chỉ** thực hiện loại thao tác đã được phê duyệt.

Không nhất thiết phải có ba file YAML: Bitbucket Pipelines thường định nghĩa ở **`bitbucket-pipelines.yml`**. Sự tách biệt ở đây là **quy trình và trách nhiệm**, không phải yêu cầu ba file.

### 5.2. Môi trường deployment trong Bitbucket

Với một deployment step, YAML khai báo tên môi trường:

```yaml
- step:
    name: Verify in staging
    deployment: staging
    script:
      - echo "Demo only - no real deployment command"
```

`deployment: staging` liên kết step với **deployment environment** để Bitbucket hiển thị và áp dụng những tính năng môi trường, variables, policies/permissions theo khả năng workspace. Nó **không tự triển khai** một ứng dụng: những lệnh trong `script` mới quyết định thao tác thực.

Nên chuẩn hóa:

| Môi trường | Quyền và dữ liệu | Quy tắc |
| --- | --- | --- |
| **Test / sandbox** | Dữ liệu giả, token hạn chế | Dùng để thử lại và diễn tập rollback. |
| **Staging** | Gần production nhưng không chứa thông tin nhạy cảm nếu chưa phê duyệt | Kiểm tra release candidate, DB/API compatibility, smoke tests. |
| **Production** | Bí mật và tài nguyên thật | Manual/approval gates theo chính sách, deployment permissions, audit, thời gian quan sát. |

Tùy gói dịch vụ và cấu hình Bitbucket, khả năng **deployment restrictions/permissions**, người được phép deploy và yêu cầu phê duyệt sẽ khác nhau. Phải kiểm tra hiệu lực thật trên workspace, không chỉ viết `deployment: production` rồi coi như mọi quyền đã khóa.

### 5.3. Ví dụ YAML: diễn tập recovery an toàn trong staging

Mẫu dưới đây **chỉ in thông tin và kiểm tra tham số**. Mẫu không có lệnh nào thay đổi hệ thống đích, do đó **không phải một công cụ rollback hoàn chỉnh**.

```yaml
image: alpine:3.20

pipelines:
  custom:
    recovery-rehearsal:
      - variables:
          - name: RELEASE_ID
            default: unset
            description: Approved immutable release identifier
          - name: INCIDENT_ID
            default: unset
            description: Incident or authorized change ticket

      - step:
          name: Validate recovery request
          script:
            - test "$RELEASE_ID" != "unset"
            - test "$INCIDENT_ID" != "unset"
            - echo "Validating non-secret release and incident identifiers"
            - echo "Pipeline source commit is $BITBUCKET_COMMIT"

      - step:
          name: Manual staging rehearsal
          deployment: staging
          trigger: manual
          script:
            - test "$RELEASE_ID" != "unset"
            - 'echo "REHEARSAL ONLY: inspect release record and target"'
            - echo "No environment was changed by this step"
```

Điểm phải hiểu:

- `custom.recovery-rehearsal` là pipeline **chủ động chọn chạy**, không tự khởi chạy khi push.
- Input `RELEASE_ID` và `INCIDENT_ID` phục vụ truy vết, **không phải secret**.
- Step đầu kiểm tra đầu vào; **manual step không đứng đầu pipeline**.
- Step sau được đánh dấu `deployment: staging`, có `trigger: manual` để người có quyền cho phép tiếp tục.
- Nếu Run thành công, kết quả **chỉ chứng minh đã chạy demo**, không có tác vụ deploy và không xác nhận môi trường đã phục hồi.
- `BITBUCKET_COMMIT` là SHA của **pipeline/run source**; **không nhất thiết là commit của release target** được truyền qua `RELEASE_ID`.

Với Bitbucket Cloud, custom pipeline variables được nhập khi chạy và có thể hiển thị trong ngữ cảnh run. **Không nhập password, API token, SSH key hoặc bí mật** vào input đó; sử dụng secured deployment/repository variables theo quyền.

### 5.4. Skeleton cho production: cố ý dừng an toàn

Trong một repo thật, mã triển khai cần được đội viết và review theo nền tảng đích. Khung dưới đây cho thấy vị trí kiểm soát mà **không giả vờ có thể rollback production chỉ bằng `echo`**:

```yaml
pipelines:
  custom:
    rollback-production:
      - variables:
          - name: APPROVED_RELEASE
            default: unset
          - name: INCIDENT_ID
            default: unset

      - step:
          name: Preflight release and incident
          script:
            - test "$APPROVED_RELEASE" != "unset"
            - test "$INCIDENT_ID" != "unset"
            - echo "Preflight must validate the immutable release"
            - echo "Preflight must check compatibility and approval"
            - exit 1  # Remove only after implementing verified preflight

      - step:
          name: Approved production recovery
          deployment: production
          trigger: manual
          script:
            - echo "Production recovery commands are not provided"
            - exit 1  # Fail closed; never pretend rollback succeeded
```

**Khung này cố ý thất bại (`exit 1`)**. Nó chỉ để dạy **preflight phải thành công trước bước production** và secret/deployment permissions thuộc step phù hợp. **Không** chỉ xóa hai dòng `exit 1` để biến skeleton thành workflow production: trước hết phải triển khai đầy đủ lookup manifest, xác minh digest, điều kiện DB, khóa chống trùng, chính sách quyền, lệnh triển khai thực, health checks và rollback-on-failure/stop rules.

### 5.5. Vị trí đặt secret và quyền

- **Repository/workspace variables**: dữ liệu dùng chung khi phù hợp phạm vi và ít quyền.
- **Deployment variables**: credential/endpoint dành riêng cho staging hoặc production; chỉ sẵn trong ngữ cảnh deployment step theo cấu hình.
- **Secured variables**: giảm nguy cơ lộ trực tiếp qua UI/log nhưng **không thay thế** quy tắc review YAML.
- **Deployment permissions**: giới hạn ai/nhánh được thực hiện thao tác ở môi trường khi tính năng khả dụng.
- **Runner policy**: không chạy code từ PR/fork chưa tin cậy trên runner có quyền tới production.
- **Manual approval**: tạo một điểm dừng có chủ đích; không tự đảm bảo người bấm là approver độc lập nếu quyền không được cấu hình.

**Không viết token vào `bitbucket-pipelines.yml`**, không gửi token trong URL/query hoặc log, và không dùng một secret production để chạy build/test của mọi pull request.

## 6. Thiết kế chạy lại một bước hoặc toàn pipeline

### 6.1. Rerun có nghĩa gì trong Bitbucket?

Bitbucket Pipelines có những luồng giao diện/API để **rerun pipeline** hoặc **rerun step** khi thao tác được hỗ trợ. Điều kiện cụ thể phụ thuộc trạng thái run, loại step, cấu hình, quyền và vòng đời artifacts.

Điều bắt buộc kiểm tra trước mọi lần rerun:

1. Pipeline/step nào đang được nhắm tới? Link và UUID/run number là gì?
2. Nó chạy trên **source commit SHA** nào?
3. Các scripts/YAML của bản cũ còn đúng không? Rerun có resolve lại cấu hình hay không, nhất là khi dùng **shared pipeline import** từ branch exporter?
4. **Input variables**, deployment variables và secrets hiện tại có thay đổi không?
5. Artifacts đầu vào còn tồn tại, có checksum/digest đúng không?
6. Docker base image và dependencies có được **pin** để tránh lấy bản khác không?
7. Lệnh side effect là idempotent hay có thể tạo/xóa tài nguyên trùng?
8. Lần chạy trước kết thúc ở đâu? Có thay đổi nào đã được áp dụng một phần lên môi trường?
9. Runner còn khả dụng, còn quyền truy cập registry/môi trường không?
10. Có release khác đã lên môi trường từ sau lần chạy cũ không?

### 6.2. Rerun CI build khác rerun deployment

| Rerun loại nào? | Ví dụ | Điều phải xác minh |
| --- | --- | --- |
| **Unit-test step** | Registry tạm lỗi khi tải dependency | Test dùng cùng source SHA, scripts, runtime và dữ liệu phù hợp; kết quả mới có bằng chứng. |
| **Build step** | Image build fail do lỗi mạng | Base image/dependency pinning; artifact mới không bị đánh đồng với artifact cũ. |
| **Publish artifact** | Upload registry bị timeout | Artifact đã tồn tại chưa? Digest đã đúng chưa? Không ghi đè tag ngoài ý muốn. |
| **Staging deploy** | API của orchestrator timeout | Hiện tại đã apply phần nào? Retry có idempotent không? |
| **Production deploy** | Step báo lỗi sau khi một phần traffic đã đổi | Phải kiểm tra runtime state/traffic/DB và release owner trước retry. |

**Không dùng một nút rerun làm cách thay thế điều tra.** Nếu nguyên nhân là lỗi code hoặc DB compatibility, chạy cùng các lệnh đó nhiều lần không giúp khôi phục.

### 6.3. Lưu ý về artifacts tạm của Bitbucket

Artifacts của Pipelines phục vụ trao đổi dữ liệu giữa steps hoặc tải kết quả trong **vòng đời lưu giữ có hạn**. Theo tài liệu Atlassian, artifacts truyền qua steps có thời hạn lưu giữ; các manual steps chờ lâu cũng có thể không dùng được artifacts đã hết hạn.

Nếu rollback cần image/binary từ nhiều tuần trước:

- Không phụ thuộc vào file `dist/**` của một run cũ còn nằm trong Pipelines.
- Dùng **registry hoặc kho release được quản trị**, có retention đủ cho mục tiêu khôi phục.
- Lưu digest/checksum và quyền truy xuất tách biệt với quyền push artifact mới.
- Định kỳ **kiểm tra khả năng truy xuất** artifact known-good (disaster recovery rehearsal).

### 6.4. Một số bước không nên retry mù

- Database schema migration, nhất là `DROP` hoặc rewrite dữ liệu.
- Thanh toán, phát hành hóa đơn, gửi email/SMS hoặc tạo đơn hàng thật.
- Cập nhật cấu hình có ghi đè secret/permissions.
- Thay đổi DNS/traffic nhưng chưa biết kết quả apply lần trước.
- Tạo resource cloud có tên ngẫu nhiên mỗi lần run.
- Chạy `terraform apply` trên state có thể đã thay đổi đồng thời.

Với các thao tác đó, cần **đọc trạng thái thật** và quyết định replay có an toàn không; có thể phải viết quy trình idempotency hoặc reconciliation riêng.

## 7. Rollback không phải chỉ là “deploy bản cũ”

### 7.1. Ba đối tượng có thể cần quay lui

**Ứng dụng:** Container/image/binary và process đang phục vụ traffic.

**Cấu hình/hạ tầng:** Feature flags, ConfigMap, secret reference, network/ingress, autoscaling và IaC desired state.

**Dữ liệu:** Database schema, định dạng event, cache, message queue và nội dung do bản mới ghi.

Quay về ứng dụng cũ mà bỏ qua hai đối tượng còn lại có thể khiến bản cũ **không đọc được dữ liệu** hoặc không kết nối được dịch vụ.

### 7.2. Tính tương thích là tiêu chí bắt buộc

| Thay đổi vừa triển khai | Bản cũ có an toàn chạy lại? | Điều cần làm |
| --- | --- | --- |
| Sửa validation, không đổi schema | Có thể, sau khi kiểm tra regression/rủi ro nghiệp vụ | Redeploy known-good artifact và smoke test. |
| Thêm cột DB nullable, bản cũ bỏ qua cột mới | Thường dễ tương thích hơn, nhưng vẫn phải test | Kiểm tra query/ORM, writes và backfill. |
| Xóa/đổi tên cột bản cũ đang dùng | **Rủi ro cao** | Không rollback app mù; cần migration tương thích hoặc roll-forward. |
| Bản mới ghi event schema khác | Tùy consumer/backward compatibility | Kiểm tra topic/event version và consumer cũ. |
| Đổi encryption/secrets/keys | Có thể không tương thích | Kiểm tra key rotation, dữ liệu đã mã hóa và quy trình khôi phục. |
| Bản mới ghi đơn hàng/dữ liệu người dùng | Không được “undo data” tùy tiện | Thiết kế nghiệp vụ bù trừ/restore có phê duyệt. |

### 7.3. Mô hình database **expand → migrate → contract**

Để tăng cơ hội rollback an toàn:

1. **Expand:** Thêm schema mới mà không phá API/schema cũ, ví dụ cột nullable hoặc bảng mới.
2. **Deploy tương thích:** Bản ứng dụng mới hiểu cả định dạng cũ và mới.
3. **Migrate/backfill:** Chuyển dữ liệu với job có checkpoints và khả năng chạy lại.
4. **Observe:** Kiểm tra consistency, errors, downstream consumers.
5. **Contract:** Chỉ xóa schema cũ sau khi bản cũ không còn được dùng và hết rollback window.

Nếu đang ở pha **Expand**, quay lại app cũ thường khả thi hơn so với sau khi đã **Contract**. Đây là **một chiến lược thiết kế**, không phải bảo đảm mọi DB rollback được.

### 7.4. Backup/restore là một quyết định khác

Khôi phục database từ backup có thể **làm mất các giao dịch hợp lệ** diễn ra sau snapshot. Cần đánh giá:

- **RPO**: mức mất dữ liệu tối đa chấp nhận được.
- **RTO**: thời gian khôi phục mục tiêu.
- Các giao dịch đang xử lý, replication và dữ liệu từ hệ ngoài.
- Khả năng thực hiện **point-in-time recovery** nếu được hỗ trợ.
- Kế hoạch reconcile/compensation cho đơn hàng, thanh toán, event.

**Không tự kết hợp “rollback app” với “restore DB backup”** trong một nút Run thiếu xác nhận nghiệp vụ. Nhiều hệ thống yêu cầu giữ dữ liệu mới và triển khai mã tương thích thay vì đảo database.

## 8. Chọn chiến lược phục hồi phù hợp

### 8.1. Retry cùng artifact

Hợp lý khi lỗi tạm thời của công cụ triển khai, ví dụ kết nối controller bị ngắt trước khi apply hoàn chỉnh. Quy trình:

1. Truy trạng thái môi trường hiện tại.
2. Xác minh release target digest không đổi.
3. Kiểm tra thao tác apply là **idempotent**.
4. Kiểm tra không có deployment khác đang thay đổi môi trường.
5. Được owner cho phép retry với giới hạn số lần.
6. Theo dõi kết quả và health, dừng nếu lỗi lặp.

Nếu ứng dụng thật đã lỗi ở tầng nghiệp vụ, retry cùng artifact không phải một cách chữa lỗi.

### 8.2. Rollback về known-good

Phù hợp nếu bản mới lỗi, bản trước có artifact và **đã được xác minh tương thích** dữ liệu/config hiện tại. Triển khai artifact cũ theo một **release record mới**, không xóa lịch sử sự cố. Rollback nên có **approval, runtime verification và quan sát sau chuyển traffic**.

### 8.3. Roll-forward

Nếu database đã contract không thể chạy bản cũ, hoặc biết được lỗi chỉ cần fix nhỏ có thể test nhanh, chọn roll-forward sau khi:

- Tạo PR/review trong flow khẩn cấp có kiểm soát.
- Build artifact bất biến mới.
- Chạy test tối thiểu và regression liên quan.
- Được phê duyệt theo incident policy.
- Deploy có giám sát và chuẩn bị phương án nếu fix tiếp tục lỗi.

Không dùng từ “hotfix” như lý do bỏ kiểm thử bắt buộc hoặc tải credential vào runner không an toàn.

### 8.4. Feature flag hoặc traffic switch

Trong một số kiến trúc, cách ít rủi ro nhất là **tắt tính năng gây lỗi**, chuyển traffic từ **green sang blue**, hoặc giảm canary từ 10% về 0%, **không cần build lại**.

Điều kiện:

- Flag/traffic route được quản lý phiên bản và quyền.
- Cả hai bản đang phục vụ đều có đủ capacity.
- DB và API backward compatibility đã được kiểm tra.
- Quy trình traffic switch có metric, timeout và cơ chế đảo lại.
- Trạng thái cache/session/consumer được xem xét.

“Quay về traffic cũ” **không bảo đảm** mã cũ giải quyết được vấn đề nếu hạ tầng hoặc database vẫn hỏng. Đo health thực sau chuyển.

### 8.5. Cây quyết định

```mermaid
flowchart TD
    A["Deployment xảy ra lỗi"] --> B{"Service runtime<br/>đã bị ảnh hưởng?"}
    B -- "Chưa, lỗi vận chuyển tạm" --> C{"Apply idempotent?<br/>digest cố định?"}
    C -- "Có" --> D["Retry có giới hạn<br/>sau preflight"]
    C -- "Không" --> E["Điều tra trạng thái<br/>không rerun mù"]
    B -- "Có" --> F{"Flag/traffic switch<br/>giảm tác động an toàn?"}
    F -- "Có" --> G["Disable flag / route back<br/>và verify"]
    F -- "Không" --> H{"Known-good tương thích<br/>DB/config/data hiện tại?"}
    H -- "Có" --> I["Rollback artifact đã xác minh"]
    H -- "Không" --> J["Roll-forward / xử lý dữ liệu<br/>có approval"]
    D --> K["Health + SLO + business checks"]
    G --> K
    I --> K
    J --> K
    E --> K
```

Không có một câu trả lời luôn đúng cho mọi hệ thống. Quyết định cần cân bằng thời gian khôi phục, rủi ro dữ liệu, tác động người dùng, bằng chứng kỹ thuật và chính sách an toàn.

## 9. Quy trình triển khai được kiểm chứng: từng cổng và điều kiện dừng

### 9.1. Cổng 0 — Nhận biết incident và khóa phạm vi thay đổi

Trước hành động khôi phục:

1. Tạo hoặc cập nhật **incident record** và người phụ trách.
2. Khoanh vùng môi trường/region/namespace/service bị ảnh hưởng.
3. Xác định có bao nhiêu triển khai khác đang chạy trên cùng môi trường.
4. Ghi baseline trước sự cố: tỷ lệ lỗi, latency, traffic, trạng thái pods/instances và business KPI.
5. Chọn chính xác deployment hiện tại theo **artifact digest** và config revision.
6. Nếu cần, **tạm dừng các lần triển khai khác** bằng quy trình được phê duyệt để tránh môi trường tiếp tục thay đổi; không tự stop các job chưa hiểu.

Các thao tác read-only để xác minh trạng thái khác với hành động freeze/stop có side effect. Thẩm quyền dừng deployment cần được phân công rõ.

### 9.2. Cổng 1 — Xác minh bản sẽ triển khai

Cho `CURRENT_RELEASE` và `TARGET_RELEASE`:

```text
current:
  release_id: R-102
  source_sha: B
  artifact_digest: sha256:bbb...
  config_version: C-12

candidate:
  release_id: R-101
  source_sha: A
  artifact_digest: sha256:aaa...
  config_version: C-11

checks:
  artifact_exists: true
  digest_verified: true
  provenance_valid: true
  compatible_with_current_database: needs_evidence
  production_approval: pending
```

Trên đây là **mẫu tình trạng giả định**. Vì `compatible_with_current_database` chưa có bằng chứng và `production_approval` còn pending, **không được phép tuyên bố rollback an toàn**.

Checklist trước khi tiến tiếp:

- SHA, digest và release ID lấy từ nguồn được kiểm soát, không từ chuỗi người dùng chưa xác thực.
- Registry/storage còn phục vụ artifact đúng bytes, không lấy tag mutable thay thế.
- Artifact đã qua scan/signature/provenance theo quy định.
- Có manifest/config version và môi trường tương ứng.
- DB migration compatibility được người có trách nhiệm xác nhận.
- Biết chính xác bước nào tạo side effect và có cơ chế bù trừ khi lỗi giữa chừng.

### 9.3. Cổng 2 — Phê duyệt theo rủi ro

Không phải mọi tác vụ đều cần cùng mức phê duyệt:

| Thao tác | Quy tắc tham khảo |
| --- | --- |
| Rerun unit test trên sandbox | Developer/QA có quyền thực hiện; không cần production credential. |
| Redeploy staging | Quyền staging, xác minh đúng release target và môi trường. |
| Chuyển canary traffic | Release owner hoặc on-call có quyền theo runbook, giám sát SLO. |
| Rollback production | Incident decision + người có quyền deployment + kiểm tra compatibility; audit. |
| Restore database snapshot | Quy trình dữ liệu riêng với DBA/business owner; kiểm soát RPO/RTO. |
| Thay IAM/firewall/secret production | Phê duyệt thay đổi hạ tầng và bảo mật, không gộp mù vào rollback app. |

Một manual step trong Bitbucket hỗ trợ **điểm dừng**, nhưng phải kết hợp **deployment permissions**, thiết kế quyền, branch restrictions và quy trình phê duyệt nếu muốn có kiểm soát thực.

### 9.4. Cổng 3 — Thực thi theo desired state

Một công cụ deploy đáng tin thường có các đặc tính:

- Nhận **artifact digest**, config/version và môi trường rõ ràng.
- Có thể **đọc trạng thái trước** khi sửa.
- Ghi **operation ID**/idempotency key để kiểm tra việc đã áp dụng.
- Áp dụng thay đổi **theo desired state** hoặc thao tác được thiết kế idempotent.
- Dừng khi vượt timeout hoặc lỗi xác thực; không retry vô hạn.
- Ghi đầy đủ kết quả từng phần; không che lỗi bằng `|| true`, `continue-on-error` không được kiểm soát.
- Không chạy DB migration phá hủy như một bước mặc định cho mọi rollback.
- Có chiến lược tránh **hai release chạy chồng vào cùng môi trường**.

Ví dụ **pseudocode**, không phải công cụ có sẵn trong Bitbucket:

```text
request = validate(
  incident_id,
  environment,
  target_release_id,
  approved_operation
)

assert request.is_authorized
assert artifact_registry.verify_digest(request.target.digest)
assert release_record.verify_provenance(request.target)
assert database_policy.is_compatible(request.target)

with deployment_lock(environment):
    current = environment.read_actual_state()
    if current.digest == request.target.digest:
        record("NO_CHANGE_ALREADY_AT_TARGET")
    else:
        apply_approved_strategy(request.target)
        wait_for_rollout_with_timeout()
        verify_health_and_business_signals()

record_actor_ticket_before_after_and_results()
```

Trong một triển khai thật, chức năng `deployment_lock`, `verify_digest`, `is_compatible` và `apply_approved_strategy` phải được xây dựng và kiểm thử. Đây **không phải API tự có** của Bitbucket.

### 9.5. Cổng 4 — Kiểm chứng runtime thay vì chỉ xem trạng thái CI

| Bằng chứng | Ví dụ cần kiểm tra | Giới hạn |
| --- | --- | --- |
| **Pipeline status** | Step deploy hoàn tất exit code 0 | Không chứng minh service khỏe hoặc transaction đúng. |
| **Release inventory** | Tất cả instance/pods đang chạy đúng digest và config | Không chứng minh business logic. |
| **Readiness/liveness** | Endpoint hoặc probe phản hồi tốt | Có thể không bao quát checkout flow. |
| **Error rate** | HTTP 5xx trong khoảng giám sát so với baseline | Cần traffic thật/mẫu đủ tin cậy. |
| **Latency** | p95/p99 của API quan trọng | Phụ thuộc tải, cần so cùng khung. |
| **Business smoke** | Tạo đơn giả lập trong sandbox hoặc luồng test production được kiểm soát | Không được tự phát sinh giao dịch thật gây chi phí. |
| **Database/data integrity** | Không có migration thất bại, mismatch, backlog bất thường | Thường cần DBA/owner kiểm tra thêm. |
| **External dependencies** | Queue/consumer/third-party downstream khỏe | Một thành phần xanh không bảo đảm cả luồng. |

**Không dùng số không có dữ liệu để tuyên bố “0 lỗi”.** Nếu traffic bằng 0, error rate có thể không có ý nghĩa; cần synthetic probe hoặc chỉ rõ “chưa có traffic đủ để kết luận”.

### 9.6. Cổng 5 — Quan sát sau thao tác

Sau khi target đã được apply, tiếp tục quan sát trong **cửa sổ đã định trước**. Ví dụ môi trường sandbox:

```text
T0       : triển khai/switch xong
T0–5m    : readiness, pod restarts, critical endpoint
T0–15m   : error rate, p95 latency, queue lag, DB errors
T0–30m   : business smoke và biến động tải sau warm-up
After    : quyết định CLOSE / OBSERVE / ESCALATE / APPLY_NEXT_ACTION
```

Đây là **khung minh họa**, không phải SLA chung. Với hệ thống ít traffic, dữ liệu có thể chưa đủ trong 30 phút; với hệ thống thời gian thực, có thể cần phản ứng nhanh hơn nhiều.

## 10. Dùng Kubernetes hoặc GitOps: ví dụ cho một nền tảng cụ thể

Bitbucket deployment pipeline có thể gọi Kubernetes CLI, Helm, GitOps controller hoặc công cụ cloud. Các ví dụ sau là để **hiểu điều phải kiểm tra**, không giả định mọi nhóm đều dùng Kubernetes.

### 10.1. Quan sát trạng thái Kubernetes trước khi thay đổi

Các lệnh **chỉ đọc**, với `kubectl` và quyền kubeconfig phù hợp trong môi trường sandbox:

```bash
kubectl config current-context
kubectl get deployment checkout-api -n staging -o wide
kubectl rollout history deployment/checkout-api -n staging
kubectl rollout status deployment/checkout-api -n staging --timeout=120s
kubectl get pods -n staging -l app=checkout-api -o wide
```

Trước khi dùng trong môi trường thật, phải kiểm tra **cluster context và namespace**. Sai context là một nguyên nhân gây sự cố rất nghiêm trọng. Lệnh `rollout status` chỉ báo tình trạng rollout theo Kubernetes, không tự thay thế business smoke và kiểm tra error rate.

### 10.2. Rollback theo Deployment revision

Kubernetes có cú pháp tham khảo:

```bash
# CHỈ LÀ MINH HỌA THAO TÁC CÓ TÁC ĐỘNG, KHÔNG TỰ CHẠY:
kubectl rollout undo deployment/checkout-api \
  -n staging --to-revision=<APPROVED_REVISION>
```

Trước khi dùng lệnh này:

- Xem `rollout history` và chi tiết template của revision.
- Xác minh revision đó tương ứng **artifact digest/config known-good**.
- Kiểm tra dữ liệu/schema vẫn tương thích.
- Có approval và độc quyền điều phối deployment.
- Sau undo, kiểm tra trạng thái pods, image thực, traffic, health và business flows.

**Giới hạn:** Lịch sử Kubernetes Deployment revision có thể bị giới hạn hoặc không giữ đủ artifact/config đã dùng; `rollout undo` **không rollback database**. Nếu GitOps controller liên tục reconcile desired state mới, nó có thể **đảo ngược thao tác undo thủ công**. Cần phối hợp với nguồn cấu hình GitOps.

### 10.3. Deploy artifact digest thay cho mutable tag

Một số nền tảng cho phép định nghĩa container theo digest:

```text
registry.example.invalid/checkout-api@sha256:<APPROVED_DIGEST>
```

Khi rollback, release orchestrator nên dùng **digest này**, không dùng `checkout-api:latest` hay `checkout-api:previous` nếu các tag còn có thể bị đổi.

Nếu dùng Helm, nên khóa chart version **và** image digest cùng values/config phù hợp. Nếu dùng PaaS có release IDs, phải xác minh release ID thực sự trỏ tới artifact/config nào.

### 10.4. GitOps: quay lui desired state nhưng không nhầm với revert code

Trong GitOps, repository deployment manifest chứa desired state:

```yaml
# Ví dụ rút gọn về version image; không đầy đủ schema Kubernetes.
service: checkout-api
environment: production
image: registry.example.invalid/checkout-api@sha256:<APPROVED_DIGEST>
config_revision: "<APPROVED_CONFIG_SHA>"
```

Quy trình:

1. Tạo thay đổi GitOps manifest trong repository được bảo vệ.
2. PR/approval xác nhận digest known-good và DB compatibility.
3. Merge theo quyền, để controller reconcile **desired state đã duyệt**.
4. Theo dõi controller sync và runtime rollout.
5. Kiểm chứng health/business, không dừng ở trạng thái Git merge.

Trong incident cần đổi nhanh, có thể có luồng emergency change được tổ chức định nghĩa; vẫn cần audit/owner và không trực tiếp sửa state ngoài luồng mà không tính đến reconcile.

### 10.5. VM, serverless hoặc PaaS

Nếu không dùng Kubernetes, nguyên tắc tương tự:

- **VM:** Triển khai binary đã kiểm chứng, quản lý service lifecycle và config; kiểm tra máy nào còn chạy bản cũ.
- **Serverless:** Ghim version/alias immutable, kiểm tra traffic split và thời gian cold start.
- **PaaS:** Dùng release/slug/package version đã xác minh, kiểm tra config variables và database add-ons.
- **CDN/frontend:** Rollback static assets bằng version và purge cache đúng phạm vi; đảm bảo API version compatibility.

Không copy lệnh `kubectl rollout undo` sang PaaS/VM nếu nền tảng không có semantics giống Kubernetes.

## 11. Chống triển khai trùng, race condition và tác động từ webhook

### 11.1. Sự cố chồng lệnh triển khai

Giả sử:

```text
T1: R-102 bị lỗi -> on-call chọn rollback về R-101.
T2: Một scheduled pipeline vẫn triển khai R-103 lên production.
T3: Một webhook retry khiến bot tạo thêm request deploy R-102.
T4: Các lệnh áp dụng xen kẽ, môi trường không rõ trạng thái.
```

Rủi ro không chỉ là “hai pipeline xanh”. Nó có thể tạo trạng thái hỗn hợp: một phần pods chạy R-101, một phần R-103, schema/traffic thay đổi nhưng release record không phản ánh thực tế.

### 11.2. Định danh thao tác recovery

Một khóa nghiệp vụ có thể gồm:

```text
environment_id
+ service_id
+ requested_target_artifact_digest
+ operation_type
+ incident_or_change_id
```

Ý nghĩa:

- Hai lần nhận cùng yêu cầu qua webhook/retry **không tạo hai deployment độc lập**.
- Hai yêu cầu hợp lệ khác nhau từ owner có thể cần quyết định thứ tự.
- Nếu state hiện tại đã là target digest, công cụ có thể trả **already at target** sau khi xác minh thực.
- Một lần roll-forward và một lần rollback không được chạy **song song** chỉ vì chúng có khóa khác nhau.

**Chống trùng (idempotency) khác khóa độc quyền môi trường (serialization).** Một cơ chế loại bỏ duplicate request không tự ngăn hai release **khác nhau** tranh nhau deploy.

### 11.3. Các điểm cần khóa

| Đối tượng | Ví dụ | Cách quản lý |
| --- | --- | --- |
| **Environment** | Production cluster/service | Serializing deploy operations hoặc environment lock. |
| **Release artifact** | Digest R-101/R-102 | Verify immutability và registry access. |
| **DB migration** | Schema version 25→26 | Migration lock, backwards compatibility và backup/restore plan. |
| **Traffic routing** | Blue/green switch | Một nguồn điều khiển và phiên bản route. |
| **Webhook/job** | PR merged / pipeline rerun | Correlation ID, dedup, ACK sau lưu queue. |
| **GitOps manifest** | Desired state commit | PR/merge controls, reconcile trạng thái và tránh sửa song song. |

Nếu tool triển khai có **built-in deployment concurrency control**, vẫn cần xác minh cơ chế đó chặn **đúng môi trường** và không có script/API khác triển khai ngoài hệ thống.

### 11.4. Webhook không phải tín hiệu deploy thành công

Bitbucket webhook có thể báo:

- `repo:push`: Git ref thay đổi.
- `pullrequest:fulfilled`: PR đã được merge.
- `repo:commit_status_updated`: build/commit status được cập nhật.

**Không sự kiện nào tự chứng minh application runtime đã phục hồi.** Nếu một webhook kích hoạt automation release, receiver phải xác minh HMAC/secret, repository allowlist, commit SHA, policy và idempotency. Tránh để cùng một hành động merge vừa kích hoạt webhook PR vừa kích hoạt push pipeline **tạo hai deployment** cho cùng artifact.

### 11.5. Không xây vòng lặp auto-rollback

Nếu logic “error rate tăng → rollback” và “artifact cũ cũng tăng error rate → rollout bản mới” được tự động hóa không có guard, hệ thống có thể **flip-flop** liên tục.

Nên có:

- Cooldown/circuit breaker và giới hạn số lần chuyển trạng thái.
- Release owner được báo nếu cả known-good và current đều lỗi.
- Chỉ số đáng tin với traffic tối thiểu và thời gian quan sát.
- Phân biệt lỗi code với sự cố hạ tầng/DB chung.
- Điều kiện dừng, freeze và escalation.
- Ghi lại mọi lần chuyển trạng thái, không xóa lịch sử fail.

## 12. Bảo mật và chứng cứ kiểm toán cho recovery

### 12.1. Tách quyền build, approve và deploy

| Thành phần | Quyền nên có |
| --- | --- |
| Developer/CI job | Build/test và publish artifact tới registry theo phạm vi hạn chế. |
| QA/staging automation | Đọc artifact và triển khai staging; không cần token production. |
| Release approver | Xem evidence, ra quyết định cho target release/môi trường. |
| Production deploy identity | Chỉ đủ quyền apply thay đổi vào service/môi trường được duyệt. |
| Audit collector | Đọc deployment/run/status; không cần quyền sửa hoặc secrets deploy. |
| Security/on-call | Điều tra sự cố và thu hồi credential theo runbook, có audit. |

Không dùng một **workspace admin token** để build, approve, deploy và audit toàn bộ pipeline.

### 12.2. Bảo vệ pipeline YAML

Vì `bitbucket-pipelines.yml` chứa các lệnh được chạy trong môi trường có quyền:

1. Quản lý qua PR với reviewer phù hợp.
2. Đặt branch restrictions và merge checks ở nhánh phát hành.
3. Kiểm tra các thay đổi `image`, `pipe`, `script`, `runs-on`, `deployment` và secret usage.
4. Pin image/tools bằng version hoặc digest theo chính sách supply chain.
5. Không cho code chưa tin cậy từ fork tự đọc production secured variables.
6. Kiểm soát ai được **Run custom pipeline** hoặc **rerun deployment steps** trên môi trường nhạy cảm.
7. Cân nhắc rằng người được phép sửa YAML có thể thay hành vi script trước khi một approver bấm chạy; xem lại **commit/config của run thực tế**.

### 12.3. Không lộ secrets trong quá trình debug

Không đưa vào logs:

- `Authorization: Bearer ...`, API tokens, private keys hoặc secret values.
- Full environment dump khi có secured variables.
- File kubeconfig, cloud credentials, registry password.
- Dữ liệu người dùng thật, database snapshot, payment payload.
- Webhook signed payload chứa dữ liệu nhạy cảm.

Nếu cần chia sẻ run logs với QA/reviewer, chỉ xuất **đoạn đã redact**, gắn link tới bản đầy đủ được bảo vệ theo quyền. Bitbucket masked variables giúp giảm rủi ro hiển thị một số giá trị nhưng không phải biện pháp thay thế cho phân quyền và kiểm tra scripts.

### 12.4. Release audit record phải có gì?

```text
Incident/change ticket:
Who requested:
Who approved:
Operation: RETRY / REDEPLOY / ROLLBACK / ROLL_FORWARD
Environment / service / region:
Previous release ID + digest:
Target release ID + digest:
Source commit + build run:
Approved configuration revision:
Pipeline run + deployment step link:
Time started/completed (UTC):
Database compatibility assessment:
Health + SLO evidence before/after:
Business smoke checks:
Decision and follow-up owner:
```

**Ghi lại thất bại và việc đã rollback** thay vì sửa lịch sử hoặc overwrite release record trước. Những bản ghi này hỗ trợ postmortem, kiểm toán, rollback rehearsal và truy vết supply chain.

## 13. Case study: checkout-api vừa deploy xanh nhưng tỷ lệ lỗi tăng

### 13.1. Bối cảnh

Nhóm Checkout có:

```text
Workspace:     acme-lab
Repository:    checkout-api
Main branch:   main
Environment:   production
Release R-101: source SHA A, image digest D-101, known-good
Release R-102: source SHA B, image digest D-102, vừa triển khai
CI:            Bitbucket Pipelines trên commit đã merge
Deployment:    qua release orchestrator có quyền production
```

PR `PAY-142` thay đổi bước validate quantity, đã qua code review và các build checks. R-102 deploy hoàn thành ở 09:00 UTC, step có trạng thái **Successful**. Nhưng sau 5 phút, hệ thống theo dõi cho thấy:

| Chỉ số | Trước R-102 | Sau R-102 | Đánh giá |
| --- | --- | --- | --- |
| Checkout HTTP 5xx | 0,2% | 4,8% | Vượt ngưỡng cảnh báo giả định 2%. |
| p95 latency | 220 ms | 1.400 ms | Dịch vụ suy giảm đáng kể. |
| Pod readiness | 100% | 100% | **Không phát hiện được lỗi nghiệp vụ.** |
| Thanh toán mô phỏng | Pass | Fail ở flow quantity hợp lệ | Business smoke phát hiện lỗi. |
| Build pipeline | Successful | Successful | **Không chứng minh runtime khỏe.** |

**Tất cả số liệu trên đều giả định.** Trường hợp này minh họa vì sao một deployment step xanh hoặc readiness 100% không đủ để đóng incident.

### 13.2. Phút 0–5: phát hiện và đóng băng các thay đổi khác

On-call:

1. Tạo incident `INC-2026-042` và thông báo release owner.
2. Ghi release R-102 đang chạy, digest D-102, config revision và thời gian chuyển traffic.
3. So sánh các metric trước/sau theo cửa sổ có traffic đủ đại diện.
4. Kiểm tra có rollout khác, feature flag change hoặc DB migration đồng thời không.
5. Theo quyền được cấp, yêu cầu **pause deployment song song** trong thời gian đánh giá.
6. Không bấm rerun R-102 vì chưa có bằng chứng lỗi mạng; đây là lỗi xảy ra **sau khi ứng dụng đã phục vụ traffic**.

### 13.3. Phút 5–10: chọn hành động

Team phát hiện:

- R-102 không chạy migration xóa hoặc đổi schema.
- R-101 có digest còn trong registry, được scan và đã phục vụ ổn định.
- Config hiện tại vẫn được R-101 hỗ trợ, dựa trên compatibility test và xác nhận application owner.
- Chưa có stateful transformation không đảo ngược mà R-101 không đọc được.
- Có runbook traffic switch/rollback đã được diễn tập ở staging.

Do đó **rollback R-101 là phương án hợp lý**, nhưng phải được phê duyệt và ghi target digest. Nếu thiếu một trong các điều kiện trên, hướng chọn có thể là disable feature hoặc roll-forward, **không tự rollback R-101**.

### 13.4. Phút 10–15: thực hiện rollback có kiểm soát

Một thao tác production **giả định** được tổ chức theo:

```text
OPERATION: ROLLBACK
INCIDENT: INC-2026-042
ENVIRONMENT: production
FROM_RELEASE: R-102 / D-102
TO_RELEASE:   R-101 / D-101
APPROVAL:     on-call release owner
PRECHECKS:    registry digest, config, DB compatibility, no concurrent deploy
EXECUTION:    approved deployment orchestration
POSTCHECKS:   rollout, actual digest, API, business smoke, SLO
```

Release orchestrator **đọc trạng thái trước khi apply** và dùng môi trường production đã khóa. Sau apply, kiểm tra các instances thực sự chạy **D-101**. Đây là metadata mô tả; không tự coi `TO_RELEASE=R-101` trong ticket nghĩa đã deploy xong.

### 13.5. Phút 15–45: xác nhận phục hồi

Giả sử hệ thống ghi được dữ liệu sau 30 phút quan sát:

| Bằng chứng sau thao tác | Kết quả giả định | Có thể kết luận gì? |
| --- | --- | --- |
| 100% instances chạy D-101 | Có | Artifact target đã áp dụng ở các instance được quan sát. |
| Error rate checkout | 0,3% | Đã giảm rõ so với 4,8%; cần so baseline/threshold. |
| p95 latency | 240 ms | Gần mức 220 ms trước sự cố. |
| Business smoke giả lập | Pass | Luồng test được thực thi thành công; không bao quát tất cả người dùng. |
| Queue/DB errors | Không tăng bất thường trong cửa sổ | Có thêm bằng chứng tương thích. |
| Customer incidents | Đang đối soát | **Chưa tự đóng mọi vấn đề khách hàng.** |

Nếu dữ liệu đủ theo policy và incident owner phê duyệt, mới chốt **recovered**. Cần lưu cả impact, timeline, root cause giả thuyết và hành động tiếp theo.

### 13.6. Sau sự cố: tránh lặp lại

- Viết test regression bao phủ contract quantity trên dữ liệu đã gặp ở production.
- Bổ sung business smoke sau staging và sau production.
- Mở PR sửa lỗi với reviewer phù hợp.
- Xem lại alert thresholds và release gate.
- Kiểm tra dashboard có hiển thị release markers.
- Rehearse rollback định kỳ để bảo đảm D-101 hoặc release tương tự vẫn còn truy xuất được.
- Theo dõi bảo mật artifact và kiểm soát write permissions của registry.

Không xóa lịch sử R-102 hoặc coi rollback là “chưa từng triển khai”. R-102 đã ảnh hưởng người dùng và phải được ghi nhận.

### 13.7. Phản ví dụ: rollback nguy hiểm vì migration

Một bản R-103 khác đã xóa cột `orders.legacy_status` và đổi payload Kafka. R-101 vẫn dùng cột đó; dù digest R-101 còn trong registry, quay về R-101 sẽ gây lỗi nặng.

**Quyết định:** Không thực hiện rollback ứng dụng mù. Team DBA/app lựa chọn một trong:

- Roll-forward bản mới sửa lỗi trên schema hiện tại.
- Tạo compatibility shim/schema expansion được kiểm thử.
- Tắt feature gây lỗi.
- Khôi phục dữ liệu có kiểm soát nếu được phép theo RPO/RTO, có đánh giá giao dịch hợp lệ và hệ thống phụ thuộc.

Điều quan trọng là **kiểm chứng tính tương thích với trạng thái dữ liệu hiện tại**, không chọn release chỉ vì nó có trạng thái `Successful` trong lịch sử.

## 14. Runbook xử lý lỗi khi rerun hoặc rollback

### 14.1. Bước 1 — Xác định đúng loại lỗi

Nhìn vào thực tế:

- Pipeline **chưa hoàn thành** và chưa có artifact?
- Artifact đã tạo nhưng **publish fail**?
- Deployment API trả 5xx trong lúc apply?
- Deployment step xanh nhưng **ứng dụng lỗi**?
- Ứng dụng khỏe nhưng **dữ liệu bị sai**?
- Một hệ thống khác gây lỗi ngay sau deploy?

Không dùng cùng một thao tác cho tất cả trường hợp.

### 14.2. Bước 2 — Đọc release records và trạng thái thật

Ghi:

```text
Incident ID:
Environment / region:
Current running artifact digest:
Previous known-good release:
CI source commit / pipeline run:
Deployment run / operation ID:
Current config / feature flags:
Database schema and migration status:
Recent deployment/traffic changes:
Current error rate, p95, business smoke:
Approver and authorization:
```

Nếu không có thông tin **current actual digest** hoặc dữ liệu tương thích DB, chưa đủ cơ sở chọn target rollback an toàn.

### 14.3. Bước 3 — Phân loại sự cố bằng cây quyết định

```mermaid
flowchart TD
    A["Run/deploy thất bại hoặc hệ thống suy giảm"] --> B{"Có lỗi runtime<br/>ảnh hưởng người dùng?"}
    B -- "Không" --> C{"Side effects lần trước<br/>đã rõ và idempotent?"}
    C -- "Có" --> D["Retry đúng digest,<br/>giới hạn số lần"]
    C -- "Không" --> E["Đọc actual state, reconcile<br/>và phê duyệt"]
    B -- "Có" --> F{"Giảm lỗi bằng feature flag<br/>hoặc traffic switch được không?"}
    F -- "Có" --> G["Áp dụng theo runbook<br/>và theo dõi SLO"]
    F -- "Không" --> H{"Known-good compatible<br/>với data/config hiện tại?"}
    H -- "Có" --> I["Rollback có phê duyệt<br/>tới artifact bất biến"]
    H -- "Không" --> J["Roll-forward hoặc data<br/>recovery chuyên biệt"]
    D --> K["Runtime verification<br/>+ audit"]
    E --> K
    G --> K
    I --> K
    J --> K
```

### 14.4. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Điều nên làm | Không nên làm |
| --- | --- | --- | --- |
| Rerun build tạo binary khác | Base image/dependency chưa pin, môi trường thay đổi | Dùng registry digest và kiểm tra provenance. | Gọi mọi output từ cùng SHA là cùng artifact. |
| Rerun không tìm thấy `dist/**` | Pipelines artifact đã hết hạn | Tải known-good từ release registry có retention. | Tin artifact tạm được lưu vĩnh viễn. |
| Rerun deploy tạo thêm resource | Lệnh không idempotent | Đọc actual state, dùng operation key và reconcile. | Retry vô hạn vì HTTP timeout. |
| Rerun lên SHA mới | Chạy `main` thay vì revision/release target | Ghi SHA/digest riêng và xác minh run. | Dùng tên branch thay cho artifact identity. |
| Deploy xanh nhưng HTTP 500 tăng | Lỗi ứng dụng/config, health check thiếu | So metrics, rollback/flag/roll-forward theo đánh giá. | Rerun deployment cũ vì nó “xanh”. |
| Rollback xong app vẫn lỗi | DB/schema/config hiện tại không tương thích | Kiểm tra compatibility và phương án phục hồi dữ liệu. | Restore DB mù hoặc flip-flop. |
| Rollback đụng deployment mới | Concurrent operations trên cùng môi trường | Environment lock/serialization, xác minh actual state. | Cho hai release race vì khác run ID. |
| Runner offline, deploy không bắt đầu | Runner/labels/network không khả dụng | Điều tra CI runner, khôi phục hoặc dùng pool được phê duyệt. | Gỡ security labels để chạy production trên host bất kỳ. |
| Token bị từ chối | Credential hết hạn/sai scope/deployment permission | Sửa định danh được cấp đúng quyền. | Mở rộng admin token và dán lên log. |
| Registry tag đã bị đổi | Tag mutable, không lưu digest | Tra release record và verify sha256 digest. | Triển khai `:latest` như bản known-good. |
| Kubernetes undo bị GitOps revert | Controller reconcile desired state mới | Sửa nguồn GitOps được bảo vệ, phối hợp controller. | Lặp `rollout undo` vô hạn. |
| Blue/green switch có session lỗi | State/session không tương thích giữa các version | Xem session store/API contract, theo dõi traffic và lỗi. | Chỉ đo readiness probe. |
| Canary ít traffic không báo lỗi | Mẫu kiểm chứng quá nhỏ hoặc không đại diện | Tăng test/synthetic probes theo policy, kéo dài quan sát. | Công bố 0% lỗi khi không có dữ liệu. |
| Revert Git nhưng production chưa đổi | Chưa có deploy/sync hoặc deploy artifact cũ vẫn chạy | Kiểm tra pipeline, controller và runtime digest. | Coi Git revert = runtime rollback. |
| Pipeline pass mà merge check block | SHA/check khác, required approvals chưa đủ | Xem PR và chính sách trên revision đúng. | Bỏ required checks để phát hành. |
| Webhook kích hoạt rollback hai lần | Retry/event trùng, không idempotent | Dedup, operation ID, serialize theo environment. | Xóa webhook signing để “dễ chạy”. |
| Partial data migration | Job fail giữa chừng, checkpoint không rõ | Đội DBA reconcile data và quyết định roll-forward/restore. | Rerun script migrate từ đầu mà không kiểm tra. |
| Recovery script in token | Debug mode/echo env | Thu hồi/rotate secret theo incident process, xóa quyền truy cập log sai. | Coi log masking là bảo vệ tuyệt đối. |
| Health pass nhưng order flow fail | Probe không bao phủ nghiệp vụ | Thêm business smoke test được kiểm soát. | Đóng incident chỉ từ status xanh. |
| Manual gate không được enforce | Người dùng có quyền quá rộng/cấu hình sai | Kiểm tra deployment restrictions thực tế. | Tin `trigger: manual` tự có tách nhiệm vụ. |

### 14.5. Runbook cụ thể theo pha

**Pha A — Preflight:** Đọc actual state, xác minh artifact/config/DB, kiểm tra concurrency, quyền và approval; nếu chưa đủ thì **STOP**.

**Pha B — Action:** Áp dụng một tác vụ có target và operation ID rõ ràng, ghi log; không khởi chạy thêm task đối nghịch trên cùng môi trường.

**Pha C — Verify:** Xem source/target digest thật, rollout status, error rate, latency, business smoke, queue/data health trong cửa sổ phù hợp.

**Pha D — Decide:** Nếu đạt, cập nhật incident/release record. Nếu không, dừng theo policy, báo người phụ trách và chọn phương án kế tiếp **được đánh giá lại**, tránh retry hoặc rollback vòng lặp.

### 14.6. Khi nào phải dừng thay vì thử tiếp?

Dừng hoặc chuyển incident commander/owner khi:

- Target artifact không xác minh được digest/provenance.
- Dữ liệu/schema không tương thích và chưa có kế hoạch phục hồi.
- Không xác định được trạng thái runtime thực sự đang chạy.
- Đã có deployment khác thay đổi môi trường.
- Deployment permissions/secret bị lỗi xác thực.
- Métrics đang suy giảm sau thao tác và vượt điều kiện abort.
- Không có đủ observability để kết luận phục hồi.
- Có dấu hiệu mã/runner/registry bị xâm phạm.
- RPO/RTO hoặc giao dịch tài chính yêu cầu quyết định của chủ nghiệp vụ.

**Không có quyền production không phải là lỗi cần “lách”.** Đó là một điều kiện chặn có chủ đích nhằm tránh sự cố lớn hơn.

## 15. Mẫu kế hoạch rollback được phê duyệt

### 15.1. Mẫu cho ticket hoặc release record

```markdown
## Recovery request

- Incident/change ID: ...
- Service / environment / region: ...
- Requested action: RETRY / REDEPLOY / ROLLBACK / ROLL_FORWARD
- Impact and reason: ...
- Current release ID / artifact digest: ...
- Target release ID / artifact digest: ...
- Repository / source SHA / build run: ...
- Target configuration revision: ...
- Database schema and data compatibility evidence: ...
- Backup/restore assessment (if applicable): ...
- Deployment operator / approval authority: ...

## Execution gate

- Target artifact exists and digest verified: YES / NO / UNKNOWN
- No conflicting deployment operation: YES / NO / UNKNOWN
- Permissions and secrets valid: YES / NO / UNKNOWN
- Preflight and staging rehearsal passed: YES / NO / UNKNOWN
- Business owner/DBA approval if required: YES / NO / UNKNOWN
- Go / No-go decision with timestamp: ...

## Verification

- Actual runtime artifact digest: ...
- Health checks: ...
- Error rate and p95 window: ...
- Business smoke result: ...
- Data integrity and downstream health: ...
- Observation period: ...
- Owner decision: RECOVERED / OBSERVING / ESCALATED
- Audit links: ...
```

**Không thay UNKNOWN bằng YES cho tiện thực hiện.** Các ô xác minh phải có link/bằng chứng và người chịu trách nhiệm. Với hệ thống nhiều region, ghi từng region/cluster riêng.

### 15.2. Tách lệnh triển khai khỏi phần xác minh

Một workflow nên có các pha rành mạch:

| Pha | Có side effect không? | Quyền |
| --- | --- | --- |
| Read release manifest và kiểm tra digest | Không (read-only) | Registry/release record read. |
| Check actual environment/DB compatibility | Chủ yếu read-only | Monitoring, deployment inspect, DB metadata. |
| Acquire deployment lock | Có thể có side effect metadata | Release orchestrator/service identity. |
| Apply target release | **Có** | Deployment write trong môi trường được phép. |
| Verify actual state và health | Không, trừ synthetic probes được cho phép | Read metrics/runtime. |
| Finalize audit/lock | Có side effect trong release records | CI/release audit writer. |

Sự tách này làm rõ **khối nào được phép chạy lại** và khối nào cần người kiểm tra trước khi retry. Một script dài duy nhất chứa mọi bước sẽ khó dừng và khó chứng minh đã áp dụng tới đâu nếu bị timeout.

### 15.3. Mẫu tiêu chí Go/No-go

Ví dụ chính sách giả định:

- **GO** nếu release target có digest được xác minh, DB compatible, owner phê duyệt, không có operation xung đột và có kênh giám sát hoạt động.
- **NO-GO** nếu còn dữ liệu không tương thích, registry không còn artifact, token thiếu quyền hoặc không có phương án dừng.
- **ABORT/ESCALATE** nếu error rate tiếp tục vượt ngưỡng sau cutover, hệ thống chậm hơn baseline đáng kể hoặc business smoke thất bại.
- **RECOVERED** chỉ khi các tiêu chí health, SLO, business và dữ liệu đạt trong cửa sổ phù hợp.

Không dùng `pipeline.state = SUCCESSFUL` như tiêu chí duy nhất cho GO hay RECOVERED.

## 16. Bài thực hành: diễn tập retry và rollback trong sandbox

**Bối cảnh:** Workspace giả định `devops-lab`, repository `checkout-recovery-practice`, environment `staging` và hai bản demo `R-001`, `R-002`. Mỗi bản có một **artifact giả định** với checksum/digest trong release record. Người học không cần quyền production; nếu không có môi trường sandbox thật, thực hành dưới dạng **mô phỏng và phân tích hồ sơ**.

**Mục tiêu:** Phân biệt quyết định chạy lại/rollback, thiết kế pipeline fail-closed, biết xác minh runtime và viết báo cáo có bằng chứng.

### Phần A — Đọc và phân loại release records

Giảng viên cung cấp dữ liệu minh họa:

```text
R-001:
  source_sha = aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  artifact_digest = sha256:<DIGEST_R001>
  config = C-01
  database_compatibility = schema_version 4..5
  staging_verification = PASS at T1

R-002:
  source_sha = bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
  artifact_digest = sha256:<DIGEST_R002>
  config = C-02
  database_compatibility = schema_version 5 only
  staging_verification = FAILED at T2

current staging DB:
  schema_version = 5
```

Học viên:

1. Xác định artifact nào đang chạy và bản nào đã từng đạt test.
2. Giải thích vì sao SHA, tag và digest khác nhau.
3. Xác định R-001 có phải ứng viên rollback **theo dữ liệu giả định** không.
4. Nêu những bằng chứng còn thiếu: registry availability, signatures, current config, DB writes và owner approval.
5. Không suy từ `staging_verification = PASS at T1` rằng R-001 chắc chắn an toàn ở T2.

### Phần B — Thiết kế pipeline rehearsal

1. Soạn `bitbucket-pipelines.yml` dựa trên mẫu **`custom.recovery-rehearsal` ở phần 5**.
2. Dùng `RELEASE_ID` và `INCIDENT_ID` giả định, không dùng token.
3. Step đầu kiểm tra hai tham số có mặt.
4. Step thứ hai đặt `deployment: staging` và `trigger: manual`.
5. Chỉ in thông báo **simulation**, không có `kubectl apply`, `helm rollback` hoặc cloud API write.
6. Commit vào branch lab và mở PR để reviewer kiểm tra YAML.
7. Nếu được cấp quyền, chạy pipeline trên sandbox và ghi build number/SHA/logs.
8. Kết luận đúng rằng job đã chạy **rehearsal**, chưa triển khai lại hệ thống.

### Phần C — Thử lỗi tham số

Với `RELEASE_ID=unset` hoặc `INCIDENT_ID=unset`:

- Dự đoán step preflight sẽ **fail** tại lệnh `test`.
- Step manual sẽ **không** trở thành đường tắt để bỏ qua preflight.
- Mô tả vì sao `default: unset` là cách tạo trạng thái chặn an toàn hơn việc tự chọn một release production mặc định.
- Giải thích vì sao không được dùng một `APPROVED_RELEASE` chứa lệnh shell hoặc URL chưa qua kiểm tra.

### Phần D — Đọc-only deployment status

Nếu sandbox có Kubernetes và được cấp quyền **chỉ đọc**, có thể:

```bash
kubectl config current-context
kubectl get deployment checkout-api -n staging -o wide
kubectl rollout history deployment/checkout-api -n staging
kubectl get pods -n staging -l app=checkout-api -o wide
```

Ghi bản đang chạy, revision đã biết và kết quả kiểm tra. **Không dùng `kubectl rollout undo` trong bài lab trừ khi giảng viên/phụ trách môi trường có phê duyệt riêng**.

Nếu không có cluster, dùng mô hình:

```text
Staging desired: R-002
Staging actual: R-002
Health: failed
Recovery target: R-001 (candidate)
Approval: pending
```

Học viên viết quyết định **NO-GO** vì thiếu approval và các kiểm chứng thực tế, rồi giải thích cần bổ sung bằng chứng gì để thành GO.

### Phần E — Giải thích rerun

Giảng viên đưa kịch bản:

1. Một step build R-002 fail do registry timeout, **chưa deploy**.
2. Một step deploy R-002 timeout, nhưng pods đã một phần chạy R-002.
3. R-002 chạy thành công nhưng business smoke fail.
4. R-002 đã migrate DB bỏ cột mà R-001 cần.
5. Pipeline cũ cần `dist/**` nhưng artifact của run đã hết hạn.

Với mỗi trường hợp, học viên chọn **retry, inspect/reconcile, rollback, roll-forward hoặc stop/escalate**, kèm lý do. Không có một đáp án `rerun pipeline` chung.

### Phần F — Viết kịch bản hậu kiểm

Soạn kế hoạch có:

- **Trước:** current/target artifact digest, người duyệt, data compatibility, traffic baseline.
- **Trong:** môi trường, operation ID, lock, timeout, audit.
- **Sau:** actual digest, rollout progress, error rate, p95, test API, business smoke, data health.
- **No-go/abort:** trường hợp dừng hoặc escalate.
- **Recovery declared:** điều kiện cụ thể, cửa sổ quan sát và người ký xác nhận.

### Phần G — So sánh một rollback hợp lệ với rollback chưa đủ bằng chứng

| Tình huống | Có nên thực thi? | Vì sao |
| --- | --- | --- |
| Target digest hợp lệ, data compatible, quyền đúng, approver ký, staging rehearsal đạt | Có thể, theo runbook và giám sát | Đã có đủ cổng cơ bản; vẫn phải theo dõi runtime. |
| Chỉ biết tag `:stable`, không có digest | **Không** | Tag có thể đổi và không chứng minh artifact target. |
| Artifact còn nhưng DB đã contract không tương thích | **Không rollback app mù** | Có thể cần roll-forward/compatibility shim. |
| Không có runner production online | Dừng/điều tra khả năng thực thi | Không dùng runner general trái policy. |
| Step deploy trả Successful nhưng error rate tăng | Chưa recovered | Trạng thái job không thay bằng chứng vận hành. |
| Một webhook gửi trùng yêu cầu rollback | Không chạy song song | Idempotency + environment serialization. |

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| **Phân biệt hành động** | Nêu được retry, redeploy, rollback, roll-forward, git revert khác nhau. |
| **Known-good** | Chọn candidate theo digest và compatibility, không chỉ `main`/tag. |
| **Preflight** | Có approval, checks, current actual state và no-go conditions. |
| **Pipelines** | Custom YAML có validate trước manual staging step, không thao tác production. |
| **Idempotency** | Giải thích cùng yêu cầu retry và hai release chồng nhau khác nhau. |
| **Dữ liệu** | Đánh giá schema/backward compatibility và rủi ro restore. |
| **Hậu kiểm** | Có runtime digest, SLO, health, business smoke và thời gian quan sát. |
| **Bảo mật** | Không làm lộ secrets, không dùng runner/quyền ngoài phạm vi. |
| **Trung thực** | Phân biệt demo/mô phỏng với kết quả triển khai thật. |

## 17. Checklist trước, trong và sau phục hồi

### 17.1. Trước khi chạy

- [ ] Có incident/change ID và owner?
- [ ] Đã xác nhận đúng workspace, repository, service, region và environment?
- [ ] Đã ghi release/digest/config **đang chạy thực tế**, không chỉ branch name?
- [ ] Đã biết **loại hành động**: retry, redeploy, rollback, roll-forward, feature flag hay traffic switch?
- [ ] Nếu rerun, đã đánh giá script side effect và trạng thái áp dụng một phần?
- [ ] Nếu rollback, artifact known-good còn tồn tại và **digest đã xác minh**?
- [ ] Đã đối chiếu source SHA, build run và artifact provenance?
- [ ] Đã kiểm tra DB schema, dữ liệu, event version, config và secrets compatibility?
- [ ] Có backup/restore assessment nếu ảnh hưởng dữ liệu?
- [ ] Không có deployment operation khác đang tranh môi trường?
- [ ] Pipeline YAML/runner/secret scopes đã qua review và đúng quyền?
- [ ] Có production approval/permission đúng theo chính sách?
- [ ] Có kế hoạch dừng, timeout, rollback tiếp theo hoặc escalation?
- [ ] Có alert, dashboard và business smoke test để đo sau hành động?

### 17.2. Trong khi chạy

- [ ] Đã xác minh `RELEASE_ID` trỏ đúng immutable artifact?
- [ ] Có lock/operation ID chống thao tác trùng?
- [ ] Không ghi credential/PII vào log?
- [ ] Không làm DB migration phá hủy không có phê duyệt?
- [ ] Có theo dõi deploy runner, orchestrator, traffic và health theo thời gian?
- [ ] Nếu fail, đã ghi trạng thái **thực tế đã apply tới đâu**?
- [ ] Không tự retry vô hạn hoặc cho hai release deploy song song?
- [ ] Có phương án stop/escalate nếu vượt ngưỡng abort?

### 17.3. Sau khi chạy

- [ ] Actual instances/containers/functions đã về **digest target**?
- [ ] Config revision/feature flags/traffic route đúng target?
- [ ] Database/schema và downstream consumers còn khỏe?
- [ ] Health/readiness/liveness phù hợp?
- [ ] Error rate và latency đạt ngưỡng trong cửa sổ quan sát đủ mẫu?
- [ ] Critical business smoke test thực thi đúng và có kết quả thật?
- [ ] Bitbucket run/step status và link audit đã được lưu?
- [ ] Incident owner quyết định **RECOVERED** hoặc tiếp tục giám sát/escalate?
- [ ] Đã ghi timeline, impact, root cause/giả thuyết và next actions?
- [ ] Có PR/test/change để ngăn lỗi tái phát, không chỉ rollback xong rồi quên?

## 18. Câu hỏi tự kiểm tra

**1. Rerun pipeline khác rollback production ở đâu?**  
Rerun lặp việc thực thi pipeline/step; rollback có mục tiêu **đưa runtime về trạng thái ổn định** đã kiểm chứng, với artifact/config/data compatibility và hậu kiểm.

**2. Vì sao rerun `main` không bảo đảm quay về release trước?**  
`main` có thể tiến tới SHA mới; build mới không nhất thiết tạo artifact cũ. Cần dùng release ID và digest bất biến.

**3. Commit SHA và artifact digest khác nhau thế nào?**  
SHA Git nhận diện source revision; digest nhận diện bytes artifact cụ thể. Build từ cùng SHA vẫn có thể tạo binary khác nếu toolchain/dependencies thay đổi.

**4. Tag `:stable` có luôn an toàn để rollback không?**  
Không. Tag registry có thể bị ghi đè. Phải lấy artifact digest từ release record tin cậy và xác minh trước khi dùng.

**5. Vì sao không chỉ dựa vào pipeline trạng thái Successful?**  
Vì step có thể chạy đúng lệnh nhưng service runtime bị lỗi nghiệp vụ, DB hoặc cấu hình. Cần health/SLO/business verification.

**6. Khi một deploy API bị timeout, có nên bấm Retry ngay không?**  
Không. Trước tiên đọc trạng thái đã apply một phần và xác định thao tác có idempotent, có lock và cùng digest hay không.

**7. Khi nào known-good artifact không còn rollback được?**  
Khi artifact mất/không xác minh được, secrets/config/DB/data hiện tại không tương thích, hoặc bản đó có rủi ro bảo mật nghiêm trọng.

**8. Git revert có làm production tự động đổi sang bản cũ không?**  
Không. Cần pipeline/deployment/GitOps sync tương ứng và xác minh runtime digest; git revert chỉ tạo commit đảo thay đổi Git.

**9. `deployment: production` có tự triển khai ứng dụng không?**  
Không. Nó liên kết step với deployment environment; những lệnh thực thi và công cụ đích mới thay đổi runtime.

**10. Manual step có thay thế deployment permissions không?**  
Không. Manual trigger chỉ tạo điểm chờ, còn việc ai được tiếp tục và deploy cần cấu hình quyền/chính sách thực tế.

**11. Có nên đặt manual step ở vị trí đầu tiên của pipeline không?**  
Không theo quy tắc manual step của Bitbucket Cloud; nếu muốn cả pipeline chạy theo yêu cầu, dùng **custom pipeline**, rồi đặt bước xác minh trước cổng triển khai thủ công.

**12. `BITBUCKET_COMMIT` có chắc là SHA của release rollback target không?**  
Không. Đó là source commit của pipeline run; rollback target phải được xác định độc lập bằng release record/digest.

**13. Vì sao artifact tạm Pipelines không đủ làm kho rollback lâu dài?**  
Vì thời hạn lưu giữ có giới hạn và các rerun/manual steps cũ có thể không còn artifacts. Cần registry hoặc kho release có retention, checksum và quyền phù hợp.

**14. Khi migration vừa xóa một cột mà bản cũ cần, có thể redeploy bản cũ ngay không?**  
Không. Cần đánh giá schema compatibility, có thể phải roll-forward hoặc mở lại schema an toàn trước khi quay lại code cũ.

**15. Expand–migrate–contract giúp rollback thế nào?**  
Nó tạo giai đoạn schema **tương thích ngược** trước khi xóa giao diện cũ, mở rộng khoảng thời gian có thể chạy cả bản cũ/mới.

**16. Restore DB snapshot luôn tốt hơn roll-forward không?**  
Không. Restore có thể làm mất giao dịch hợp lệ sau snapshot, cần đánh giá RPO/RTO và hệ thống phụ thuộc.

**17. Feature flag có thể là phương án khôi phục khi nào?**  
Khi có thể tắt tính năng lỗi mà không thay code/DB, với quyền, quan sát và compatibility được kiểm chứng.

**18. Rollback trong GitOps cần chú ý điều gì?**  
Sửa desired state ở repository bảo vệ; thao tác sửa runtime trực tiếp có thể bị controller reconcile về bản lỗi nếu source Git không đổi.

**19. Vì sao cần hai cơ chế idempotency và environment lock?**  
Idempotency chống xử lý **cùng một yêu cầu** nhiều lần; environment lock ngăn **các deployment khác nhau** thay đổi cùng môi trường đồng thời.

**20. Có nên coi `pullrequest:fulfilled` là bằng chứng production deploy thành công không?**  
Không. Nó chỉ báo PR merge; cần deployment status và actual runtime verification riêng.

**21. Khi Canary chỉ có vài request, error rate 0% có đủ để xác nhận ổn định không?**  
Chưa. Cần lượng traffic/độ bao phủ phù hợp hoặc synthetic/business checks và thời gian quan sát theo chính sách.

**22. Một pod readiness xanh có chứng minh toàn bộ checkout flow đúng không?**  
Không. Readiness thường không bao quát nghiệp vụ, downstream và dữ liệu. Cần business smoke và SLO.

**23. Vì sao không nên chạy một rollback tự động lặp vô hạn?**  
Vì dễ tạo vòng lặp phiên bản, tăng sự cố, che root cause; cần cooldown, max retries, abort và escalation.

**24. Ai quyết định rollback production?**  
Người/nhóm có thẩm quyền theo incident/release policy, với đánh giá application, database, platform và bảo mật tương ứng; việc có token không đồng nghĩa được phê duyệt.

**25. Một rollback có thể được ghi là thành công khi nào?**  
Khi target actual state đúng, hệ thống đáp ứng health, SLO, business/data checks trong cửa sổ phù hợp và owner xác nhận theo runbook.

**26. Đo khả năng phục hồi như thế nào?**  
Theo dõi thời gian phát hiện/quyết định/khôi phục, tỷ lệ rollback rehearsal thành công, artifact retrievability, rollback failure rate và hậu quả tới người dùng, có ghi rõ phạm vi.

**27. Nếu runner production offline, có nên chuyển job sang runner general có quyền rộng hơn?**  
Không. Kiểm tra runner/trust boundary, khôi phục đúng pool hoặc dùng phương án dự phòng được phê duyệt.

**28. Vì sao cần lưu release record mới khi quay về artifact cũ?**  
Vì thao tác rollback là một **sự kiện triển khai mới** tại thời điểm mới, với approval, config, dữ liệu và trạng thái quan sát riêng; không xóa lịch sử các release đã gây lỗi.

**29. Khi một pipeline cũ được rerun sau khi shared configuration thay đổi, cần kiểm tra gì?**  
Kiểm tra cấu hình thực sự được resolve, exporter ref/revision, script/image và artifact. Không giả định rerun toàn pipeline luôn dùng cùng YAML với lần trước.

**30. Nếu chưa biết actual running digest hoặc DB compatibility, câu trả lời an toàn là gì?**  
**STOP/NO-GO, thu thập thêm bằng chứng và escalation**, không tự suy đoán hoặc bấm rollback.

## Tài liệu tham khảo

1. [Bitbucket Cloud — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/) — Deployment steps/environments, cách theo dõi và cấu hình theo tính năng.
2. [Bitbucket Cloud — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/) — `deployment`, `trigger: manual`, giới hạn artifacts, runtime và điều kiện thực thi.
3. [Bitbucket Cloud — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/) — `branches`, `custom`, cách khởi chạy pipeline.
4. [Bitbucket Cloud — Scheduled and manually triggered pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/) — Khác biệt giữa custom pipeline và manual step.
5. [Bitbucket Cloud — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — Repository/workspace/deployment variables, secured variables và quyền.
6. [Bitbucket Cloud REST API — Pipelines](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pipelines/) — Lấy run/step/logs qua API, xác minh build/retry.
7. [Bitbucket Cloud — Share Pipelines Configurations](https://support.atlassian.com/bitbucket-cloud/docs/share-pipelines-configurations/) — Lưu ý shared YAML/config khi rerun và kiểm soát phiên bản.
8. [Bitbucket Cloud — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — Merge checks trước phát hành và trách nhiệm PR.
9. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Rollouts, Deployment revision và đặc điểm Kubernetes.
10. [Kubernetes — kubectl rollout undo](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/kubectl_rollout_undo/) — Cú pháp và phạm vi quay lui rollout Kubernetes; **không rollback database**.

## Tóm tắt

Một quy trình chạy lại hoặc quay lui có chất lượng trên Bitbucket cần bắt đầu từ **vấn đề thật**: lỗi CI tạm thời, triển khai dở dang, ứng dụng suy giảm hay dữ liệu/schema không tương thích. **Rerun** không đồng nghĩa **rollback**; việc quay lui phải chỉ rõ **artifact digest và release record known-good**, môi trường, cấu hình, dữ liệu, người phê duyệt và tác động dự kiến. Bitbucket Pipelines giúp tạo **custom workflow, deployment environment, manual gates, secured variables và audit links**, nhưng không thay thế công cụ deploy hay cơ chế khôi phục dữ liệu. Trước khi thực thi cần **preflight, xác minh artifact, kiểm tra compatibility, khóa tránh triển khai chồng**; sau khi thực thi phải đối chiếu **actual runtime digest, health, SLO, business smoke và dữ liệu** trong cửa sổ quan sát phù hợp. Nếu rollback không an toàn, hãy chọn **roll-forward, feature flag hoặc traffic switch** theo incident policy. Thiết kế, diễn tập và đo lường các bước này từ trước giúp đội nhóm cộng tác trên Bitbucket **khôi phục dịch vụ nhanh hơn mà vẫn bảo vệ dữ liệu, phân quyền và khả năng truy vết**.





