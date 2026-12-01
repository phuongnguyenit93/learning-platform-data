# Cung cấp luồng thăng cấp cùng artifact qua các môi trường

Một thay đổi phần mềm thường đi qua nhiều môi trường trước khi phục vụ người dùng: development, test, staging và production. Nếu mỗi môi trường tự build lại mã nguồn hoặc tạo artifact theo một cách khác nhau, nhóm phát triển khó chứng minh rằng phiên bản đã kiểm thử chính là phiên bản đang chạy production. Khác biệt về dependency, compiler, build argument hoặc base image có thể khiến hai artifact từ cùng một commit có nội dung khác nhau. Khi xảy ra sự cố, việc xác định chính xác binary nào đã được kiểm thử, phê duyệt và triển khai cũng trở nên khó khăn.

Một luồng phân phối đáng tin cậy xây dựng artifact một lần, lưu trữ artifact bất biến và thăng cấp chính artifact đó qua từng môi trường. Mỗi bước promotion bổ sung cấu hình môi trường, kiểm tra chất lượng, bằng chứng bảo mật và phê duyệt cần thiết. Artifact identity không thay đổi; deployment configuration và policy context có thể thay đổi theo môi trường. Nhờ vậy, nhóm có thể truy vết từ source commit tới build, artifact, test result, approval và deployment đang chạy.

Trong Internal Developer Platform (IDP), luồng này nên được cung cấp như một capability self-service: developer tạo release từ source revision, hệ thống build và ký artifact, triển khai vào môi trường đầu tiên, thu thập kết quả kiểm thử, rồi cho phép promotion qua các gate đã định nghĩa. Platform team duy trì pipeline service, artifact registry, policy và cơ chế promotion; application team sở hữu release intent, cấu hình ứng dụng, test và quyết định phát hành theo quyền được giao.

## Mục tiêu của luồng promotion

Luồng promotion tốt giúp tổ chức đạt được các mục tiêu sau:

- **Cùng một artifact xuyên suốt:** artifact đã được kiểm thử ở staging có cùng digest với artifact được triển khai production.
- **Nguồn gốc có thể xác minh:** biết artifact được build từ commit, pipeline, builder image và dependency nào.
- **Bằng chứng đi cùng release:** test result, scan, SBOM, signature và approval được liên kết với artifact cụ thể.
- **Cấu hình theo môi trường có kiểm soát:** endpoint, feature flag, secret reference và resource profile được cung cấp khi deploy, không làm thay đổi binary.
- **Gate nhất quán:** policy được đánh giá ở từng bước theo môi trường, mức rủi ro và loại thay đổi.
- **Promotion có thể audit:** ai yêu cầu, ai phê duyệt, artifact nào được triển khai, ở đâu và khi nào đều có thể truy vết.
- **Khả năng phục hồi:** release có health check, rollout strategy, rollback hoặc roll-forward plan phù hợp.
- **Trải nghiệm tự phục vụ:** developer theo dõi được trạng thái và lý do bị chặn mà không phải tự ghép nhiều công cụ.

“Build once, promote many” không có nghĩa là mọi môi trường phải dùng cùng một cấu hình hoặc có cùng quyền truy cập. Artifact giữ nguyên; môi trường cung cấp cấu hình, secret, network và policy riêng. Cũng không có nghĩa là có thể bỏ qua kiểm thử ở môi trường sau: mỗi môi trường vẫn có thể chạy thêm smoke test, integration test hoặc release validation phù hợp.

## Phân biệt build, artifact và deployment

Ba khái niệm này cần được tách rõ trong pipeline và trong giao diện IDP.

| Khái niệm | Nội dung | Kết quả |
| --- | --- | --- |
| Build | Biến source revision và dependency thành output có thể phân phối | Binary, container image, package, bundle hoặc chart |
| Artifact | Đơn vị đầu ra đã được định danh và lưu trữ bất biến | Digest, version, provenance, SBOM và signature |
| Deployment | Đưa artifact vào môi trường với cấu hình và policy cụ thể | Workload/resource đang chạy cùng deployment record |
| Promotion | Cho phép cùng artifact đi tới môi trường tiếp theo sau khi đạt gate | Promotion record và approval evidence |

Một commit có thể được build thành nhiều artifact nếu pipeline khác nhau, nhưng một release đã được chọn để promotion cần có định danh rõ ràng. Deployment không nên tự build lại source hoặc tự chọn tag mutable như `latest`, vì điều đó làm mất liên kết giữa artifact đã kiểm thử và artifact thực tế.

### Build một lần và lưu artifact bất biến

Pipeline build nên chạy từ source revision xác định, trong môi trường build được quản lý. Output được đẩy vào artifact registry với version và digest. Sau khi publish, nội dung của artifact không được thay đổi tại chỗ.

Ví dụ với container image:

```text
Source commit: 7f31c2a
Build run:     build-2026-1201-0042
Image:         registry.example.invalid/payments/ledger-api:1.8.0
Digest:        sha256:8a4d...f210
```

Tag `1.8.0` giúp con người nhận diện release; digest xác định chính xác nội dung image. Deployment manifest nên tham chiếu digest hoặc một release reference bất biến được hệ thống resolve thành digest. Nếu tag bị ghi đè, staging và production có thể vô tình chạy nội dung khác nhau dù hiển thị cùng version.

Các loại artifact khác cũng cần định danh bất biến:

- package theo version và checksum;
- binary theo digest;
- static web bundle theo build ID hoặc content hash;
- Helm chart theo version và package digest;
- function bundle theo object version hoặc checksum;
- firmware hoặc model artifact theo version và digest.

Registry cần giữ artifact đủ lâu để rollback và điều tra. Retention policy không nên xóa phiên bản đang được production sử dụng hoặc cần cho recovery.

## Luồng promotion qua các môi trường

Một pipeline điển hình có thể triển khai artifact qua các môi trường theo thứ tự. Mỗi bước có mục đích và gate riêng; chỉ sau khi đạt yêu cầu mới promotion tới môi trường kế tiếp.

```mermaid
flowchart LR
    SRC[Source commit] --> BUILD[Build once]
    BUILD --> REG[Immutable artifact registry]
    REG --> DEV[Development deploy]
    DEV --> T1[Smoke / component tests]
    T1 --> TEST[Test environment]
    TEST --> T2[Integration / contract / security tests]
    T2 --> STAGE[Staging deploy]
    STAGE --> T3[Acceptance / performance / release checks]
    T3 --> APPROVE[Production approval]
    APPROVE --> PROD[Production deploy]
    PROD --> OBS[Health checks and monitoring]
    OBS --> DONE[Release completed]
    OBS --> REC[Rollback or roll-forward]
```

Luồng thực tế có thể song song một số kiểm tra hoặc triển khai tới nhiều vùng, nhưng cần giữ thứ tự dependency và điều kiện promotion. Một release không nên bỏ qua gate chỉ vì pipeline được chạy từ một nhánh hoặc bởi một người có quyền cao.

### Vai trò của từng môi trường

| Môi trường | Mục tiêu | Kiểm tra thường gặp |
| --- | --- | --- |
| Development | Xác minh thay đổi nhanh trong môi trường gần với môi trường phát triển | Unit, component, smoke test, developer feedback |
| Test / QA | Kiểm thử tích hợp và hành vi với dependency đại diện | Integration, contract, regression, data validation |
| Staging / Pre-production | Xác minh cấu hình, topology và quy trình phát hành gần production | Acceptance, performance, migration rehearsal, security validation |
| Production | Phục vụ traffic thật theo rollout đã kiểm soát | Health check, SLO, error budget, canary analysis và monitoring |

Môi trường không nhất thiết phải giống nhau hoàn toàn. Production có thể dùng HA và scale lớn hơn; staging có thể dùng dataset nhỏ hơn. Nhưng sự khác biệt phải được khai báo và đánh giá, đặc biệt khi nó ảnh hưởng tới hành vi ứng dụng, network, storage hoặc performance.

### Promotion là thay đổi trạng thái release

Một release record nên thể hiện artifact đã ở môi trường nào, gate nào đã đạt, ai phê duyệt và bước tiếp theo là gì. Trạng thái có thể gồm:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `BUILT` | Artifact đã được tạo và publish |
| `VERIFIED` | Artifact có provenance, signature và các kiểm tra bắt buộc |
| `DEPLOYED_DEV` | Đã triển khai vào development |
| `TEST_PASSED` | Các test gate của test environment đã đạt |
| `DEPLOYED_STAGING` | Đã triển khai vào staging |
| `READY_FOR_PRODUCTION` | Đã đạt release gate và chờ approval nếu cần |
| `APPROVED` | Principal có thẩm quyền đã phê duyệt promotion |
| `DEPLOYING_PRODUCTION` | Đang rollout production |
| `RELEASED` | Đạt điều kiện hoàn tất rollout |
| `BLOCKED` | Một gate hoặc policy không đạt |
| `ROLLED_BACK` | Đã quay về release trước hoặc trạng thái an toàn |
| `SUPERSEDED` | Release được thay thế bởi release mới hơn |

Trạng thái release không nên bị suy ra chỉ từ tên branch hoặc tag. Cần có record và event từ pipeline/deployment controller để chứng minh bước đã thực sự hoàn tất.

## Artifact provenance và chuỗi cung ứng phần mềm

Để tin tưởng artifact, cần biết nó được tạo ra như thế nào. Provenance mô tả mối liên hệ giữa source, builder, pipeline, dependency và output. Nó giúp phát hiện artifact không đến từ pipeline được phép hoặc được build từ source revision không được review.

### Thông tin provenance cần lưu

- repository và source commit;
- build run ID và pipeline definition revision;
- builder image/toolchain version;
- dependency lockfile hoặc dependency metadata;
- build parameters có ảnh hưởng tới output;
- artifact name, version và digest;
- thời gian build và identity của builder;
- SBOM và kết quả vulnerability scan;
- signature hoặc attestation;
- liên kết tới test result và release record.

Provenance nên được phát hành dưới dạng attestation có thể xác minh, gắn với digest của artifact. Chỉ lưu một dòng text trong release note không đủ để bảo đảm tính toàn vẹn. Người deploy hoặc admission controller có thể kiểm tra signature và policy trước khi cho artifact chạy.

### SBOM và vulnerability scanning

Software Bill of Materials (SBOM) liệt kê component và dependency có trong artifact. SBOM giúp nhóm xác định release nào bị ảnh hưởng khi một thư viện hoặc base image có lỗ hổng mới.

Pipeline có thể thực hiện:

1. Tạo SBOM từ dependency và artifact.
2. Quét dependency, container image và package theo policy.
3. Phân loại finding theo severity, exploitability và exposure.
4. Chặn promotion nếu vi phạm policy bắt buộc.
5. Gắn kết quả scan với artifact digest và thời điểm quét.
6. Quét lại khi có advisory mới hoặc trước promotion production nếu policy yêu cầu.

Một scan pass ở thời điểm build không bảo đảm artifact an toàn mãi mãi. Advisory mới có thể xuất hiện sau đó. IDP nên hỗ trợ đánh giá lại artifact đã publish mà không cần rebuild tùy tiện; nếu cần rebuild để vá, đó là artifact mới với digest và provenance mới, phải đi qua luồng promotion tương ứng.

### Ký và xác minh artifact

Artifact signing giúp xác minh nguồn phát hành và tính toàn vẹn. Signing key nên được bảo vệ trong hệ thống quản lý key; pipeline dùng workload identity hoặc cơ chế ký được kiểm soát. Không lưu private signing key trong repository hoặc biến môi trường lâu dài.

Trước khi deploy, hệ thống có thể kiểm tra:

- digest có khớp release record không;
- signature có hợp lệ và đến từ identity được tin cậy không;
- provenance có chỉ ra builder/pipeline được phép không;
- SBOM có tồn tại và đáp ứng policy không;
- scan evidence còn trong thời hạn được chấp nhận không;
- artifact có được phép dùng cho environment mục tiêu không.

Nếu artifact không có signature hoặc provenance hợp lệ, không nên chỉ hiển thị warning rồi tiếp tục production nếu policy yêu cầu bắt buộc. Gate cần được thực thi ở server hoặc admission layer, không chỉ trong giao diện.

## Cấu hình môi trường tách khỏi artifact

Artifact cần giữ nguyên qua các môi trường, nhưng cấu hình ứng dụng thường khác nhau. Database endpoint, queue name, feature flag, resource limit, logging level hoặc external service URL có thể được cung cấp lúc deploy.

### Externalized configuration

Nên tách:

- **Artifact:** binary, container image hoặc package đã build.
- **Environment configuration:** tham số không bí mật như endpoint, feature flag, replica count và timeout.
- **Secret:** credential, token, certificate và key được cấp qua secret manager hoặc workload identity.
- **Deployment policy:** quota, network, approval, rollout strategy và security constraints.

Không bake secret hoặc endpoint production vào image. Nếu mỗi môi trường cần build image khác nhau, rất khó chứng minh cùng artifact được promotion. Thay vào đó, inject config khi deploy và version hóa cấu hình theo môi trường.

Ví dụ manifest deployment tham chiếu cùng digest nhưng dùng config riêng:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ledger-api
spec:
  template:
    spec:
      containers:
        - name: app
          image: registry.example.invalid/payments/ledger-api@sha256:8a4d...f210
          env:
            - name: APP_ENVIRONMENT
              value: staging
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: ledger-db-connection
                  key: url
```

Ví dụ chỉ minh họa cách tham chiếu image digest và secret. Secret value không nằm trong manifest. Cấu hình production sẽ có environment và secret reference riêng, còn image digest được giữ nguyên.

### Version hóa cấu hình và tránh drift

Cấu hình môi trường nên có source of truth, review và lịch sử thay đổi. Có thể dùng GitOps repository, configuration service hoặc platform API. Cần ghi nhận config revision được áp dụng cùng deployment record để có thể tái dựng trạng thái release.

Nếu config thay đổi giữa staging và production, cần phân biệt thay đổi được phép theo environment với thay đổi có thể làm thay đổi behavior. Ví dụ, endpoint database khác là bình thường; feature flag bật một luồng nghiệp vụ mới chỉ ở production có thể cần approval hoặc test bổ sung.

Secret không nên được lưu trong Git dưới dạng rõ. Cấu hình chỉ nên chứa reference; secret manager cấp giá trị cho workload theo identity và policy.

## Gate chất lượng và điều kiện promotion

Gate là điều kiện để một release được phép đi tới bước tiếp theo. Gate nên có tên, owner, input, tiêu chí pass/fail và hành động khi không đạt.

### Các nhóm gate phổ biến

| Nhóm gate | Ví dụ kiểm tra | Mục đích |
| --- | --- | --- |
| Source control | Required review, signed commit/tag, branch protection | Xác minh thay đổi được review |
| Build | Reproducible inputs, build success, artifact digest | Tạo artifact hợp lệ |
| Test | Unit, integration, contract, regression | Kiểm tra hành vi |
| Security | SAST, dependency scan, image scan, secret scan, signature | Giảm rủi ro chuỗi cung ứng |
| Quality | Coverage threshold, lint, static analysis, quality profile | Duy trì chất lượng code |
| Deployment | Manifest validation, policy, quota, image allowlist | Ngăn cấu hình không hợp lệ |
| Runtime | Smoke test, readiness, error rate, latency, SLO | Xác minh hệ thống sau deploy |
| Compliance | Change record, data classification, approval evidence | Đáp ứng yêu cầu quản trị |

Không phải gate nào cũng cần chạy lại ở mọi môi trường. Unit test có thể chạy ở build stage; smoke test cần chạy sau mỗi deployment; production gate có thể yêu cầu approval và change window. Điều quan trọng là gate được liên kết với artifact và deployment context chính xác.

### Gate tự động và approval của con người

Gate tự động phù hợp với điều kiện có thể đo và lặp lại như test result, scan threshold, policy validation, health check hoặc quota. Human approval phù hợp với quyết định cần cân nhắc business impact, release window hoặc rủi ro thay đổi.

Approval nên hiển thị:

- release và artifact digest;
- source commit và change summary;
- môi trường đích;
- test/scan/provenance evidence;
- dependency và migration impact;
- deployment strategy và rollback plan;
- ai đã approve và thời hạn hiệu lực.

Không nên có nút approve chung cho một release ID nếu artifact hoặc config có thể thay đổi sau đó. Approval cần gắn với artifact digest, config revision, target environment và plan/manifest revision. Nếu các thành phần này đổi, cần đánh giá lại gate.

### Progressive delivery

Có thể thăng cấp dần bằng canary, rolling update hoặc blue-green deployment. Thay vì chuyển toàn bộ traffic cùng lúc, hệ thống triển khai một phần, quan sát tín hiệu và mở rộng nếu đạt điều kiện.

Ví dụ canary:

1. Triển khai 5% traffic tới release mới.
2. So sánh error rate, latency và saturation với baseline.
3. Nếu metric nằm trong ngưỡng, tăng lên 25%, 50% rồi 100%.
4. Nếu vượt ngưỡng, dừng rollout và rollback hoặc roll-forward.

Ngưỡng và tỷ lệ thực tế cần theo loại ứng dụng và traffic. Canary không thay thế integration test hoặc approval; nó là một cơ chế quan sát rủi ro trong production.

## Quản lý release và promotion record

IDP nên cung cấp một release object làm trung tâm liên kết source, artifact, evidence, config và deployments.

Một release record có thể gồm:

| Trường | Ý nghĩa |
| --- | --- |
| `release_id` | Định danh release |
| `service_id` | Service được phát hành |
| `source_revision` | Commit hoặc revision nguồn |
| `artifact_digest` | Định danh bất biến của artifact |
| `artifact_signature` | Tham chiếu signature/verification |
| `provenance_ref` | Attestation nguồn gốc build |
| `sbom_ref` | SBOM của artifact |
| `test_evidence` | Test run và kết quả |
| `config_revision` | Cấu hình được dùng cho deployment |
| `environment_history` | Các môi trường đã promotion |
| `approvals` | Quyết định phê duyệt và principal |
| `deployment_records` | Deployment ID, time, strategy và outcome |
| `rollback_target` | Release an toàn trước đó |
| `status` | Trạng thái release hiện tại |

Ví dụ metadata khái niệm:

```yaml
apiVersion: delivery.platform.example/v1
kind: Release
metadata:
  id: ledger-api-1.8.0
spec:
  service: ledger-api
  source:
    repository: payments/ledger-api
    revision: 7f31c2a
  artifact:
    uri: registry.example.invalid/payments/ledger-api
    digest: sha256:8a4d...f210
    signature: sigstore://ledger-api/1.8.0
    provenance: attestation://build-2026-1201-0042
    sbom: sbom://ledger-api/1.8.0
  promotions:
    - environment: development
      status: passed
    - environment: test
      status: passed
    - environment: staging
      status: passed
    - environment: production
      status: pending-approval
```

Đây là ví dụ minh họa, không phải schema bắt buộc. Release record thực tế cần lưu reference có thể truy cập theo quyền và giữ bất biến các bằng chứng quan trọng.

### Promotion không được thay đổi artifact

Khi promotion từ staging sang production, hệ thống nên kiểm tra digest giống nhau. Nếu image bị rebuild, retag hoặc mutate, đó là artifact khác và cần tạo release record mới hoặc chạy lại các gate theo policy.

Một số hệ thống đóng gói chart, manifest hoặc deployment bundle cùng image. Cần xác định rõ thành phần nào là artifact bất biến và thành phần nào là config theo môi trường. Nếu chart thay đổi giữa staging và production, thay đổi đó cần được version hóa và review như một phần của deployment configuration.

## Chiến lược triển khai và rollback

Promotion chỉ hoàn tất khi hệ thống đã xác minh trạng thái sau triển khai. Việc API deploy trả success không đảm bảo ứng dụng đã sẵn sàng hoặc người dùng không bị ảnh hưởng.

### Các chiến lược phổ biến

| Chiến lược | Cách hoạt động | Ưu điểm | Rủi ro/cân nhắc |
| --- | --- | --- | --- |
| Rolling update | Thay instance theo từng đợt | Không cần nhân đôi toàn bộ môi trường | Hai version có thể cùng chạy trong lúc rollout; cần compatibility |
| Blue-green | Dựng môi trường mới rồi chuyển traffic | Cutover rõ và có đường quay lại nhanh | Cần capacity bổ sung và đồng bộ state |
| Canary | Chuyển một phần traffic trước | Phát hiện vấn đề với blast radius nhỏ | Cần metric, traffic routing và phân tích baseline |
| Recreate | Dừng version cũ rồi chạy version mới | Đơn giản cho workload không hỗ trợ song song | Có downtime |
| Progressive region/wave | Triển khai lần lượt theo vùng hoặc nhóm cluster | Giới hạn phạm vi lỗi | Rollout lâu hơn và cần kiểm soát consistency |

Chọn strategy theo khả năng ứng dụng, statefulness, traffic, database migration và yêu cầu availability. Không phải mọi workload đều phù hợp với canary hoặc blue-green.

### Health gate sau deploy

Sau khi deploy, hệ thống có thể kiểm tra:

- readiness/liveness và startup success;
- error rate, latency và saturation;
- crash loop, restart và resource pressure;
- dependency health và connection pool;
- business metric quan trọng;
- SLO burn rate hoặc alert liên quan;
- smoke test từ góc nhìn người dùng.

Gate cần có thời gian quan sát đủ để phát hiện vấn đề. Một health check pass sau vài giây không chứng minh release ổn định nếu lỗi chỉ xuất hiện khi có traffic hoặc batch job.

### Rollback và roll-forward

Rollback đưa hệ thống về release hoặc cấu hình trước đó. Roll-forward phát hành bản sửa mới để khắc phục vấn đề. Lựa chọn phụ thuộc vào tính tương thích và trạng thái dữ liệu.

Trước release, cần xác định:

- artifact trước đó có còn trong registry không;
- config revision trước đó có thể khôi phục không;
- schema migration có tương thích ngược không;
- message hoặc event đã phát ra có bị thay đổi semantics không;
- secret hoặc external resource đã thay đổi không;
- rollback có làm mất dữ liệu hoặc ghi đè state mới không;
- ai có quyền kích hoạt rollback và trong điều kiện nào.

Rollback application image không tự động rollback database schema hoặc dữ liệu. Với migration không tương thích, có thể cần expand-and-contract: mở rộng schema tương thích trước, deploy code mới, chuyển dữ liệu và chỉ xóa cấu trúc cũ sau khi xác nhận mọi version không còn dùng.

## Quản lý cấu hình và secret qua môi trường

Promotion cùng artifact chỉ hoạt động khi config được tách khỏi binary và được quản lý có kỷ luật.

### Cấu hình không bí mật

Ví dụ gồm endpoint, feature flag, timeout, replica count và log level. Cấu hình nên có schema, validation, version và owner. Những giá trị ảnh hưởng behavior hoặc data flow cần được review; không phải mọi config đều vô hại.

### Secret và identity

Secret cần được cấp qua secret manager hoặc workload identity. Mỗi môi trường dùng credential riêng; staging không dùng production database password chỉ để mô phỏng. Deployment record nên lưu secret reference hoặc version identifier nếu cần audit, không lưu secret value.

Khi rotate secret, cần xem xét tương thích giữa version cũ và mới, thời điểm rollout và khả năng rollback. Một release có thể dùng cùng image nhưng nhận secret version khác nhau theo môi trường.

### Kiểm soát drift cấu hình

Nếu staging đã được kiểm thử với config revision A nhưng production deploy dùng revision B, release cần xác định B có thay đổi semantics nào. IDP có thể so sánh cấu hình giữa môi trường, phân loại khác biệt được phép và yêu cầu approval cho khác biệt nhạy cảm.

Không nên ép config staging và production giống hệt nhau nếu endpoint, secret, capacity và network phải khác. Mục tiêu là làm khác biệt có chủ đích, được quản lý và có thể truy vết.

## Bảo mật pipeline và quyền promotion

Pipeline là một principal có quyền tạo artifact, ghi registry và deploy. Nếu token có quyền rộng hoặc được chia sẻ giữa nhiều job, một build không tin cậy có thể dùng quyền của production deployment.

Các nguyên tắc:

- tách identity build, test và deploy;
- dùng token ngắn hạn và audience/scope cụ thể;
- build job không cần production deploy permission;
- promotion job chỉ được triển khai artifact đã verify và đúng service/environment;
- approval được kiểm tra phía server, không dựa vào biến do client tự đặt;
- registry chỉ cho phép push từ builder identity được phép và deploy theo digest;
- bảo vệ pipeline definition và reusable workflow bằng review/ownership;
- audit mọi thay đổi quyền, approval và deployment;
- giới hạn secret exposure trong log và build step;
- kiểm soát artifact retention và quyền xóa.

Với fork hoặc pull request từ nguồn không tin cậy, không cấp secret production cho build job. Có thể chạy test trong sandbox, dùng token chỉ đọc hoặc tách workflow có quyền cao sang bước sau khi source đã được review.

## API và mô hình promotion trong IDP

IDP có thể biểu diễn release, promotion request và deployment như các resource có lifecycle riêng. Một API minh họa:

| Endpoint | Mục đích |
| --- | --- |
| `POST /v1/releases` | Tạo release từ source revision |
| `GET /v1/releases/{id}` | Xem artifact, provenance, test và trạng thái |
| `POST /v1/releases/{id}/promotions` | Yêu cầu promotion tới môi trường |
| `GET /v1/promotions/{id}` | Xem gate, approval và kết quả promotion |
| `POST /v1/promotions/{id}/approvals` | Ghi approval theo policy |
| `POST /v1/promotions/{id}/deploy` | Bắt đầu deployment đã đủ điều kiện |
| `POST /v1/deployments/{id}/rollback` | Yêu cầu rollback theo quyền và policy |

Request promotion ví dụ:

```json
{
  "releaseId": "ledger-api-1.8.0",
  "artifactDigest": "sha256:8a4d...f210",
  "targetEnvironment": "production",
  "configRevision": "prod-config-82",
  "strategy": "canary",
  "reason": "Promote release after staging acceptance"
}
```

API cần xác minh digest có khớp release, target environment có được phép, gate đã đạt, approval còn hiệu lực và config revision đã được review. Không cho client chỉ gửi image tag rồi backend tự resolve một artifact có thể thay đổi.

Promotion thường bất đồng bộ. API có thể trả operation ID và trạng thái như `QUEUED`, `VALIDATING`, `WAITING_APPROVAL`, `DEPLOYING`, `VERIFYING`, `SUCCEEDED` hoặc `FAILED`. Người dùng có thể theo dõi qua portal, CLI hoặc API bằng cùng một ID.

## Audit, telemetry và đo lường luồng delivery

Một luồng promotion cần có khả năng tái dựng release sau nhiều tháng. Event và record nên liên kết:

- service, repository và source revision;
- build run, builder identity và pipeline revision;
- artifact digest, signature, provenance và SBOM;
- test/scan evidence;
- config revision và target environment;
- gate result, policy version và approval principal;
- deployment strategy, rollout step và health result;
- rollback/roll-forward decision;
- timestamp và correlation ID.

Không ghi secret value hoặc dữ liệu nhạy cảm không cần thiết vào audit. Quyền đọc deployment record và artifact metadata cần phù hợp với project và environment.

### Chỉ số delivery

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Flow | Lead time for changes | Thời gian từ commit tới production |
| Flow | Deployment frequency | Tần suất release tới production |
| Reliability | Change failure rate | Tỷ lệ deployment dẫn tới rollback, hotfix hoặc incident theo định nghĩa |
| Recovery | Time to restore service | Thời gian khôi phục sau release gây sự cố |
| Pipeline | Build duration và queue time | Độ trễ của build service |
| Promotion | Time waiting at each gate | Xác định điểm nghẽn approval/test |
| Artifact integrity | Digest mismatch hoặc signature verification failure | Kiểm tra tính nhất quán artifact |
| Evidence | Tỷ lệ release có provenance, SBOM và scan evidence | Độ đầy đủ của supply-chain evidence |
| Deployment | Rollout success, canary abort, rollback rate | Đánh giá chất lượng phát hành |
| Configuration | Config drift và emergency change rate | Độ ổn định cấu hình theo môi trường |

Không tối ưu một chỉ số đơn lẻ. Tăng deployment frequency nhưng change failure rate và incident tăng không phải cải thiện. Giảm thời gian approval bằng cách bỏ gate có thể làm tăng rủi ro. Cần xem các chỉ số theo service tier, loại thay đổi và mức độ ảnh hưởng.

### DORA metrics và cách diễn giải

Các chỉ số như deployment frequency, lead time for changes, change failure rate và time to restore service giúp đánh giá hiệu quả delivery. Chúng nên được dùng để cải thiện hệ thống và quy trình, không dùng để xếp hạng cá nhân hoặc ép mọi service có cùng nhịp release.

Một service nội bộ có thể release nhiều lần mỗi ngày; một hệ thống có yêu cầu compliance hoặc migration phức tạp có thể có nhịp khác. So sánh cần cùng phạm vi và định nghĩa, đồng thời xem reliability và trải nghiệm developer.

## Ví dụ end-to-end: promotion ledger-api từ commit tới production

Team `payments-platform` chuẩn bị release `ledger-api` version `1.8.0`.

1. **Source:** pull request được review và merge vào commit `7f31c2a` trên nhánh release.
2. **Build:** pipeline chạy builder image được quản lý, lấy dependency theo lockfile và build container image.
3. **Publish:** image được đẩy vào registry với tag `1.8.0` và digest `sha256:8a4d...f210`.
4. **Evidence:** pipeline tạo SBOM, scan dependency/image, ký artifact và phát hành provenance attestation.
5. **Development:** IDP deploy digest vào development với config revision riêng; smoke test xác nhận startup và kết nối.
6. **Test:** cùng digest được promotion vào test; integration và contract tests chạy với dependency test.
7. **Staging:** cùng digest được deploy với staging config; acceptance test, migration rehearsal và performance check hoàn tất.
8. **Production gate:** release record tập hợp test, scan, provenance, SBOM, change summary, config revision và rollback plan.
9. **Approval:** service owner và approver theo policy xem đúng digest cùng target production và chấp thuận promotion.
10. **Pre-deploy validation:** API xác minh approval, signature, policy, config revision, artifact retention và deployment window.
11. **Canary:** 5% traffic được chuyển tới release mới; hệ thống theo dõi latency, error rate và business metric.
12. **Rollout:** nếu gate đạt, traffic tăng dần tới 100%; nếu không, controller dừng rollout và kích hoạt rollback/roll-forward theo runbook.
13. **Record:** deployment record lưu digest, config revision, approval, rollout history và health result; catalog cập nhật release đang chạy.

Nếu một bước cần rebuild image để sửa vulnerability, digest mới phải được coi là artifact mới. Nó cần scan, signature, provenance và test lại trước khi promotion. Không được thay nội dung dưới tag `1.8.0` rồi tiếp tục dùng approval cũ.

## Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Build riêng ở mỗi môi trường | Artifact khác nhau dù cùng source commit | Build một lần và promotion theo digest |
| Deploy bằng tag mutable như `latest` | Không xác định được binary thực tế | Pin digest hoặc release reference bất biến |
| Rebuild để đổi endpoint hoặc secret | Binary không còn giống artifact đã test | Externalize config và secret |
| Không lưu provenance | Khó truy nguồn build và dependency | Attestation gắn với artifact digest |
| Chỉ scan lúc build | Advisory mới có thể xuất hiện trước production | Re-evaluate evidence theo thời điểm và policy |
| Approval không gắn với artifact/config | Có thể deploy nội dung khác với nội dung đã duyệt | Bind approval vào digest, config revision và environment |
| Dùng chung token build/deploy | Build không tin cậy có thể có quyền production | Tách identity và scope |
| Coi staging pass là production chắc chắn an toàn | Khác biệt config/traffic/data có thể gây lỗi | Gate production và rollout health riêng |
| Không có rollback plan | Release lỗi kéo dài thời gian khôi phục | Xác định rollback/roll-forward trước deploy |
| Rollback app nhưng không xét schema | Ứng dụng cũ không tương thích database mới | Migration tương thích ngược và expand-contract |
| Gate chỉ chạy ở client | Có thể bị bỏ qua bằng API hoặc script | Thực thi policy ở server/admission layer |
| Xóa artifact cũ quá sớm | Không thể rollback hoặc điều tra | Retention theo release usage và recovery policy |

## Checklist trước khi phát hành luồng promotion

Trước khi đưa capability promotion vào IDP, platform team nên xác nhận:

- artifact được build từ source revision xác định và lưu bất biến;
- deployment tham chiếu digest hoặc release reference không thể bị ghi đè;
- provenance, SBOM, signature và scan evidence được liên kết với digest;
- cấu hình môi trường được tách khỏi artifact và có version/owner;
- secret được cấp qua identity/secret manager, không bake vào image;
- mỗi môi trường có mục tiêu, test gate và policy rõ;
- promotion giữ nguyên artifact và kiểm tra digest giữa các môi trường;
- approval gắn với artifact, config revision, target environment và thời hạn;
- quyền build, publish, approve và deploy được tách phù hợp;
- deployment strategy, health gate và rollback/roll-forward plan được xác định;
- migration dữ liệu có compatibility và recovery plan;
- release record lưu đầy đủ source, artifact, evidence, approval và deployment history;
- audit, telemetry và retention cho artifact đủ để điều tra và rollback;
- developer có thể theo dõi cùng release qua portal, CLI hoặc API.

Luồng promotion đáng tin cậy giúp tổ chức đưa cùng một artifact đã được kiểm chứng qua nhiều môi trường, đồng thời áp dụng cấu hình, policy và approval phù hợp ở từng bước. Khi artifact bất biến, provenance rõ, gate có thể thực thi và deployment được theo dõi tới khi ổn định, IDP giúp developer phát hành tự chủ hơn mà vẫn duy trì khả năng kiểm soát, truy vết và phục hồi của toàn bộ quy trình phân phối phần mềm.
