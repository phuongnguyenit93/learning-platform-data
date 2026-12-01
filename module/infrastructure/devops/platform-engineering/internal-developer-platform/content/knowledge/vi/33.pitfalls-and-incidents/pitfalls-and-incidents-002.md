# Template tạo dự án thành công nhưng không có quy trình vận hành tiếp theo

Một Internal Developer Platform (IDP) có thể tạo repository, mã nguồn mẫu, pipeline và cấu hình ban đầu chỉ trong vài phút. Developer chọn template, điền tên service, owner và runtime rồi nhận được một dự án mới. Tuy nhiên, việc scaffold thành công mới chứng minh rằng nền tảng đã tạo ra một bộ file. Nó chưa chứng minh service có thể được build, triển khai an toàn, quan sát, hỗ trợ, khôi phục và duy trì trong suốt vòng đời.

Đây là một khoảng trống vận hành thường gặp: template giúp developer bắt đầu nhanh nhưng không thiết lập đầy đủ những gì cần thiết để sở hữu và chạy service sau đó. Repository có thể thiếu production pipeline, secret rotation, dashboard, alert, runbook, backup/restore, cost owner hoặc quy trình incident. Khi service bắt đầu phục vụ người dùng, nhóm phát triển mới phát hiện các phần còn thiếu và phải nhờ platform team hoàn thiện thủ công.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, template cần được xem là điểm khởi đầu của một service lifecycle. Nó nên tạo ra những mặc định vận hành phù hợp, kết nối tới capability dùng chung và hướng dẫn owner hoàn thành các readiness gate. Bài học này phân tích dấu hiệu, nguyên nhân và hậu quả của khoảng trống sau scaffold, sau đó đưa ra cách thiết kế template, service catalog và golden path để một dự án mới có đường đi rõ ràng từ lúc tạo tới khi vận hành và nghỉ hưu.

## 1. Scaffold thành công chưa có nghĩa service sẵn sàng vận hành

Scaffolding là quá trình tạo cấu trúc ban đầu cho dự án: repository, source code, manifest, pipeline skeleton, tài liệu hoặc cấu hình mặc định. Đây là bước khởi đầu hữu ích nhưng chỉ bao phủ một phần công việc cần thiết.

Một service có thể được tạo thành công nhưng vẫn thiếu:

- Team owner và người chịu trách nhiệm vận hành.
- Quy trình build, test, scan và release đầy đủ.
- Deployment target, environment và promotion policy.
- Workload identity, secret storage và credential rotation.
- Logs, metrics, traces và dashboard.
- SLI/SLO, alert routing và on-call ownership.
- Runbook xử lý lỗi, rollback và escalation.
- Backup, restore và kiểm tra khả năng khôi phục nếu có dữ liệu bền vững.
- Resource quota, cost center, budget và lifecycle/TTL.
- Quy trình change, incident, support và decommission.

Ví dụ, template tạo một API có Dockerfile và GitHub Actions workflow. Developer có thể build image thành công trên branch chính, nhưng workflow chưa có quyền deploy vào staging, secret chưa được cấp qua workload identity, health check chưa được cấu hình và không có alert khi latency tăng. Service có thể chạy trong lần demo đầu tiên nhưng không có cách vận hành an toàn khi tải tăng hoặc khi xảy ra sự cố.

### 1.1. Ba trạng thái cần phân biệt

| Trạng thái | Điều đã chứng minh | Điều chưa chắc đã có |
|---|---|---|
| Scaffolded | Repository và file ban đầu đã được tạo | Build, security, deployment, ownership và operations |
| Buildable | Dự án cài dependency, test và tạo artifact thành công | Deployment, runtime readiness, support và recovery |
| Operable | Service có owner, telemetry, SLO, runbook, access và lifecycle rõ | Việc đáp ứng mọi yêu cầu production cụ thể vẫn cần readiness review |

Không nên hiển thị một trạng thái “success” duy nhất cho toàn bộ hành trình. Portal nên cho biết chính xác bước nào đã hoàn tất, bước nào còn thiếu và ai chịu trách nhiệm tiếp theo.

### 1.2. Template không thể tự quyết định mọi yêu cầu vận hành

Template có thể tạo baseline chung, nhưng mỗi service có criticality, dữ liệu, dependency và traffic khác nhau. Một worker xử lý batch nội bộ không nhất thiết cần cùng SLO và on-call model với API thanh toán production. Template cần cung cấp lựa chọn và hướng dẫn để owner hoàn thiện cấu hình theo tier.

## 2. Dấu hiệu nhận biết khoảng trống sau scaffold

Các dấu hiệu thường xuất hiện sau khi developer nhận repository:

- Developer hỏi “bây giờ deploy ở đâu?” dù template đã tạo pipeline.
- Pipeline chỉ chạy lint/build nhưng không có release, promotion hoặc rollback.
- Service dùng token cá nhân hoặc secret hard-code vì chưa có identity workflow.
- Không có dashboard, log query hoặc trace context để điều tra lỗi.
- Alert được gửi tới channel chung không có người trực.
- Service catalog có tên service nhưng thiếu owner, tier hoặc support contact.
- Runbook chỉ có nội dung placeholder hoặc không có bước xác minh.
- Database được tạo nhưng backup policy và restore procedure chưa được cấu hình.
- Không ai biết ai chịu trách nhiệm cập nhật dependency và runtime.
- Preview/staging resources tồn tại vô thời hạn vì không có TTL hoặc cleanup owner.
- Khi incident xảy ra, platform team phải tìm lại người tạo service để xác định owner.
- Khi team muốn ngừng service, không có quy trình retire consumer, dữ liệu và tài nguyên.

Một dấu hiệu quan trọng khác là tỷ lệ ticket tăng ngay sau khi template được sử dụng. Nếu mỗi dự án mới đều cần một chuỗi hỗ trợ riêng để hoàn tất deployment, secrets hoặc monitoring, template đang chuyển công việc từ bước khởi tạo sang support queue.

## 3. Vì sao template thường dừng ở bước tạo repository?

### 3.1. Đội template tối ưu cho tốc độ tạo mới

Template thường được đánh giá bằng thời gian scaffold, số lượt sử dụng hoặc số repository được tạo. Những metric này dễ thu thập nhưng không phản ánh service có đi tới production hay không và có vận hành được hay không.

Nếu success metric chỉ là `repository_created`, nhóm có động lực làm form ngắn và render nhanh. Các yêu cầu về ownership, monitoring, backup và support bị xem là phần việc sau này.

### 3.2. Ownership bị chia cắt

Platform team sở hữu template engine, application team sở hữu code, SRE sở hữu một phần observability, security sở hữu policy và infrastructure team sở hữu runtime. Nếu không có service lifecycle owner điều phối, mỗi nhóm có thể cho rằng phần còn lại thuộc nhóm khác.

### 3.3. Không có định nghĩa production readiness

Nếu tổ chức chưa xác định điều kiện tối thiểu để một service được triển khai production, template không biết cần tạo những gì và pipeline không biết phải chặn ở đâu. Readiness trở thành một checklist tùy ý được hỏi khi sắp go-live.

### 3.4. Golden path chỉ mô tả happy path

Template thường minh họa cách tạo và deploy thành công, nhưng không mô tả cách rollback, xử lý secret hết hạn, phục hồi database, chuyển owner hoặc dừng service. Vận hành thực tế cần cả đường đi bình thường và các nhánh lỗi.

### 3.5. Capability nền tảng chưa được tích hợp

IDP có thể đã có catalog, secrets manager, observability backend và deployment controller nhưng template không liên kết tới chúng. Developer phải tự tìm và cấu hình từng công cụ, làm mất lợi ích của self-service.

### 3.6. Không tính chi phí duy trì

Một template mới có thể tạo ra nhiều service với cấu hình riêng. Nếu không có chuẩn runtime, upgrade path và owner, platform team phải hỗ trợ nhiều biến thể. Chi phí này thường chỉ xuất hiện sau khi số lượng service tăng.

## 4. Service lifecycle cần bắt đầu từ lúc tạo dự án

Template nên dẫn developer vào một lifecycle có các giai đoạn và kết quả rõ ràng.

```mermaid
flowchart LR
    A[Discover] --> B[Scaffold]
    B --> C[Build and Verify]
    C --> D[Prepare Operations]
    D --> E[Deploy and Release]
    E --> F[Operate and Improve]
    F --> G[Change or Migrate]
    G --> F
    F --> H[Retire]
```

Mỗi giai đoạn cần có owner, automation, tài liệu và điều kiện hoàn tất. Việc tạo repository chỉ là một milestone trong lifecycle.

| Giai đoạn | Kết quả mong đợi | Bằng chứng cần có |
|---|---|---|
| Discover | Chọn đúng loại service và template | Use case, owner, tier và dependency |
| Scaffold | Repository và metadata được tạo | Repository URL, catalog entry, CODEOWNERS |
| Build and Verify | Source có thể kiểm thử và đóng gói | CI result, scan result, artifact digest |
| Prepare Operations | Có cấu hình vận hành tối thiểu | SLO, dashboard, alert, runbook, access model |
| Deploy and Release | Deploy được theo quy trình chuẩn | Deployment record, health check, rollback path |
| Operate and Improve | Service được theo dõi và hỗ trợ | On-call, incident process, cost/usage và review |
| Change or Migrate | Thay đổi có kiểm soát | Compatibility, migration plan, owner approval |
| Retire | Service và tài nguyên được đóng an toàn | Consumer migration, data disposition, resource cleanup |

## 5. Thiết kế template theo service profile và criticality

Không nên tạo một template duy nhất với mọi cấu hình cho tất cả loại workload. Hãy xác định service profile hoặc tier để tạo baseline tương ứng.

Ví dụ các profile:

| Profile | Ví dụ workload | Vận hành tối thiểu |
|---|---|---|
| Development/experimental | Prototype, internal experiment | Owner, basic CI, resource TTL, cleanup và giới hạn dữ liệu |
| Internal standard | API nội bộ, worker không critical | CI/CD, secrets, logs/metrics, health check, support owner và rollback |
| Production critical | API phục vụ giao dịch hoặc dữ liệu quan trọng | SLO, on-call, alert, runbook, backup/restore, security review và capacity plan |
| Scheduled/batch | Job định kỳ hoặc xử lý dữ liệu | Schedule owner, retry/dead-letter, freshness, idempotency và failure alert |
| Event-driven | Consumer/producer queue hoặc stream | Consumer lag, retry policy, schema compatibility, DLQ và replay procedure |

### 5.1. Thu thập lựa chọn có ảnh hưởng tới vận hành

Khi scaffold, template có thể yêu cầu hoặc suy ra:

- Owner team và service ID.
- Workload type và criticality tier.
- Runtime, framework và supported version.
- Environment mục tiêu.
- Data classification và persistence requirement.
- Dependency như database, queue, object storage hoặc external API.
- Availability/latency expectation.
- Support/on-call model.
- Cost center và resource profile.

Không nên yêu cầu developer tự nhập các trường đã có trong identity hoặc service catalog. Hãy prefill và yêu cầu xác nhận để giảm lỗi.

### 5.2. Tạo baseline theo tier

Template có thể tự động tạo file ownership, pipeline, health endpoint, telemetry configuration và runbook skeleton. Các profile production cần thêm readiness gate trước khi được phép deploy vào production.

### 5.3. Tránh tạo placeholder giả hoàn chỉnh

Một file `RUNBOOK.md` chỉ có dòng “TODO: add runbook” không chứng minh service có runbook. Nếu nội dung chưa được hoàn thiện, catalog phải hiển thị trạng thái pending và pipeline phải yêu cầu owner hoàn thành trước khi production readiness được thông qua.

## 6. Ownership và trách nhiệm vận hành

Mỗi service cần một owner team có trách nhiệm end-to-end đối với hành vi ứng dụng, dù platform team cung cấp hạ tầng dùng chung.

### 6.1. Service owner chịu trách nhiệm gì?

- Tính đúng đắn của code và cấu hình ứng dụng.
- Chọn SLO và theo dõi trải nghiệm người dùng.
- Quản lý dependency và cập nhật runtime.
- Xác định data owner, retention và recovery requirement.
- Duy trì runbook và dashboard ở cấp ứng dụng.
- Xử lý alert thuộc service và tham gia incident.
- Quản lý release, rollback và compatibility.
- Theo dõi cost, capacity và lifecycle của resource.
- Thực hiện migration và decommission khi cần.

### 6.2. Platform team chịu trách nhiệm gì?

- Cung cấp control plane, template, golden path và self-service API.
- Vận hành runtime, CI/CD, registry, identity integration và observability backend theo service contract.
- Duy trì policy, guardrail, quota và automation dùng chung.
- Cung cấp tài liệu, ví dụ, diagnostics và support path.
- Đảm bảo platform capability có SLO, monitoring và incident process riêng.
- Cải thiện các điểm ma sát lặp lại từ feedback và support data.

### 6.3. Ranh giới không có nghĩa là bàn giao trách nhiệm

Platform team chịu trách nhiệm cho độ tin cậy của capability nền tảng; application team chịu trách nhiệm cho service của họ. Nếu shared cluster gặp sự cố, platform owner dẫn dắt xử lý hạ tầng; nếu ứng dụng có memory leak, service owner xử lý code. Incident có thể cần cả hai nhóm phối hợp nhưng cần một incident commander hoặc owner điều phối.

## 7. Tạo Service Catalog entry ngay trong workflow

Repository mới cần được liên kết với một service catalog record có owner và metadata tối thiểu. Không nên yêu cầu developer tạo repository xong rồi tự tìm form đăng ký service ở một hệ thống khác.

Metadata có thể gồm:

- `service_id`, tên hiển thị và mô tả.
- `owner_team` và kênh hỗ trợ.
- Template ID/version và repository URL.
- Runtime, workload type và criticality tier.
- Environment, region và dependency.
- Data classification và persistence profile.
- SLO/documentation/runbook references.
- Cost center, budget và resource profile.
- Lifecycle state và ngày review.

Catalog entry nên được tạo tự động khi scaffold hoàn tất, nhưng trạng thái cần phản ánh mức độ sẵn sàng thực tế. Ví dụ `created`, `build_verified`, `operations_pending`, `production_ready`, `deprecated` hoặc `retired`.

### 7.1. Catalog là điểm tra cứu trách nhiệm

Khi developer hoặc on-call tìm service, họ cần biết owner, support route, runbook, dashboard, dependency và deployment history. Metadata thiếu owner là một vấn đề vận hành cần cảnh báo.

### 7.2. Không đánh dấu production-ready quá sớm

Repository được tạo hoặc pipeline build pass không đủ để chuyển catalog sang `production_ready`. Trạng thái này cần dựa trên readiness evidence và approval theo policy.

## 8. CI/CD phải bao phủ build, release và rollback

Một pipeline chỉ chạy lint và build là pipeline kiểm tra source, chưa phải quy trình delivery hoàn chỉnh.

Pipeline cần xem xét:

1. Validate metadata và policy.
2. Lint, type check và unit test.
3. Integration/contract test khi phù hợp.
4. Dependency, secret và container scanning.
5. Build artifact và tạo digest/provenance.
6. Publish vào registry được quản lý.
7. Deploy vào environment đầu tiên.
8. Smoke/readiness test.
9. Promotion qua environment với approval cần thiết.
10. Progressive rollout hoặc rollout strategy phù hợp.
11. Verify sau deploy và tự động rollback/stop khi điều kiện thất bại.
12. Ghi deployment record và liên kết commit/artifact.

### 8.1. Tách build khỏi deployment

Build artifact nên bất biến và được promote qua môi trường bằng cùng digest. Không build lại một image khác cho production chỉ vì đổi environment. Cấu hình environment được inject qua cơ chế quản lý config/secret.

### 8.2. Quyền pipeline

Workflow cần dùng workload identity hoặc credential ngắn hạn, giới hạn theo repository và environment. Không tạo token cá nhân mặc định hoặc cấp quyền admin toàn tổ chức cho pipeline.

### 8.3. Rollback phải được thiết kế trước

Template cần chỉ rõ cách rollback application và cách xử lý schema/data migration. Rollback code không tự động đảo ngược migration phá vỡ tương thích. Với thay đổi dữ liệu, cần backward-compatible migration hoặc forward-fix plan.

### 8.4. Pipeline failure phải có owner

Khi pipeline thất bại, developer cần biết lỗi thuộc source, dependency, runner, registry, policy hay provider. Thông báo phải chỉ ra bước lỗi, correlation ID và đường dẫn hỗ trợ phù hợp.

## 9. Identity, secrets và quyền truy cập

Service mới cần có danh tính runtime và cách lấy secret an toàn ngay từ đầu. Nếu không, developer thường dùng token cá nhân hoặc credential được chia sẻ qua chat.

Các yêu cầu cơ bản:

- Workload identity riêng cho từng service/environment.
- Least privilege cho API, database và cloud resource.
- Secret lưu trong secrets manager hoặc cơ chế được phê duyệt.
- Không commit secret vào repository hoặc image.
- Credential rotation và expiry được tự động hóa.
- Quy trình revoke khi service đổi owner hoặc nghỉ hưu.
- Audit truy cập và quyền đặc quyền.
- Tách quyền deploy development, staging và production.

### 9.1. Không để secret setup là bước ngoài luồng

Template nên tạo identity binding hoặc hướng dẫn self-service có thể thực hiện. Nếu secret cần được cấp thủ công, phải có workflow, owner và trạng thái hiển thị. Không để developer phải hỏi riêng platform operator để biết secret nằm ở đâu.

### 9.2. Phân biệt secret và configuration

Configuration không nhạy cảm có thể nằm trong config store hoặc manifest theo policy. Secret cần kiểm soát truy cập, rotation và audit. Không đưa cả hai vào một file `.env` được commit.

### 9.3. Access lifecycle

Khi team hoặc owner thay đổi, quyền cần được review. Khi service retire, workload identity, secret lease và role binding phải bị revoke sau khi xác minh dependency đã được chuyển đổi.

## 10. Observability phải có trước khi production

Một service không thể vận hành tốt nếu không thể xác định trạng thái, nguyên nhân lỗi và tác động tới người dùng.

Baseline observability nên gồm:

- Structured logs có service ID, environment và correlation/trace ID.
- Metrics về request rate, error rate, latency và saturation phù hợp workload.
- Distributed traces cho hành trình qua dependency.
- Health/readiness endpoint hoặc signal tương đương.
- Dashboard cho service owner và on-call.
- Alert có owner, severity, runbook và điều kiện clear.
- Retention và access policy cho telemetry.
- Kiểm tra telemetry pipeline không bị mất dữ liệu.

### 10.1. Alert phải phản ánh triệu chứng

Không tạo alert chỉ vì CPU tăng hoặc pod restart nếu chưa có hành động rõ. Ưu tiên SLI/SLO burn rate, request failures, queue age, consumer lag, data freshness hoặc resource readiness theo loại workload.

### 10.2. Không chỉ có dashboard chung

Dashboard của cluster không thay thế dashboard của service. Application owner cần thấy request, dependency, error và business flow của chính service mình. Platform dashboard giúp operator chẩn đoán tầng dùng chung.

### 10.3. Test telemetry như một phần readiness

Smoke test nên xác nhận service phát log/metric/trace với đúng service ID và dashboard nhận được dữ liệu. Alert rule cần được kiểm tra owner và route, tránh phát hành cấu hình không có người nhận.

## 11. SLO, on-call và support model

Không phải mọi service đều cần mức on-call giống nhau. Nhưng mọi service cần biết ai chịu trách nhiệm khi có vấn đề và hỗ trợ được cung cấp theo mức nào.

### 11.1. Chọn tier vận hành

| Tier | Mức hỗ trợ | Yêu cầu thường gặp |
|---|---|---|
| Experimental | Best effort, không có production commitment | Owner, TTL, dữ liệu không critical và giới hạn tài nguyên |
| Standard internal | Hỗ trợ theo giờ làm việc hoặc lịch nhóm | Support channel, dashboard, basic runbook và recovery owner |
| Production | On-call theo policy của tổ chức | SLO, alert routing, incident process, rollback và dependency map |
| Critical | Phản ứng ưu tiên cao, recovery được kiểm thử | SLO chặt, escalation rõ, DR/restore exercise và capacity plan |

Tier cần được chọn theo tác động kinh doanh và dữ liệu, không chỉ theo ý muốn của người tạo service.

### 11.2. SLO phải phù hợp workload

API đồng bộ có thể đo availability và latency; worker bất đồng bộ cần đo completion, queue age và deadline; batch job cần freshness và schedule adherence. Không sao chép một bộ SLO giống nhau cho mọi template.

### 11.3. On-call phải được xác nhận

Nếu service được đánh dấu production nhưng không có on-call route hoặc support owner, readiness chưa hoàn tất. Với service không yêu cầu 24/7, ghi rõ giờ hỗ trợ và cách escalation trong giờ ngoài lịch.

### 11.4. Runbook phải hành động được

Runbook cần có symptom, impact, dashboard, query/log reference, bước containment, recovery, rollback, quyền cần thiết và điều kiện đóng incident. Nội dung placeholder không được tính là runbook hoàn chỉnh.

## 12. Data lifecycle: backup, restore và retention

Nếu service lưu dữ liệu bền vững, template và readiness workflow cần hỏi về data classification, retention, backup và recovery requirement.

Các câu hỏi tối thiểu:

- Dữ liệu nào được lưu và ai là data owner?
- Có dữ liệu nhạy cảm hoặc dữ liệu cá nhân không?
- RPO và RTO mong muốn là bao nhiêu?
- Backup được tạo ở đâu và giữ trong bao lâu?
- Encryption at rest/in transit được áp dụng thế nào?
- Ai được phép restore và approval nào cần có?
- Restore có được kiểm thử định kỳ không?
- Khi retire, dữ liệu được giữ, chuyển hoặc xóa theo policy nào?

### 12.1. Backup không đồng nghĩa khả năng khôi phục

Job backup thành công chưa chứng minh dữ liệu có thể restore. Readiness cần có bằng chứng restore test hoặc cơ chế kiểm tra phù hợp với tier. Runbook cần nêu cách xác minh dữ liệu sau restore.

### 12.2. Migration và backward compatibility

Schema migration cần có kế hoạch tương thích với phiên bản ứng dụng đang chạy, rollback/forward fix và kiểm tra dữ liệu. Không để template tạo migration script nhưng thiếu quy trình triển khai an toàn.

### 12.3. Retention và deletion

Data retention phải được xác định trước khi service nhận dữ liệu thật. Khi service retire, cần xác định consumer, legal hold, retention period và bằng chứng xóa dữ liệu theo yêu cầu.

## 13. Cost, quota và capacity ownership

Service mới có thể tạo tài nguyên liên tục. Nếu không có owner và cost metadata, chi phí bị đẩy vào shared pool hoặc resource tồn tại không kiểm soát.

Template nên thu thập hoặc tạo:

- Owner team, business unit và cost center.
- Environment và resource tier.
- Quota/limit hoặc capacity profile.
- Resource tags gắn service ID.
- Budget/alert cho chi phí bất thường nếu phù hợp.
- TTL cho preview, development và temporary resources.
- Owner cho cleanup và rightsizing.

### 13.1. Phân biệt shared cost và direct cost

Cluster control plane hoặc shared runner có thể thuộc chi phí nền tảng; database hoặc dedicated load balancer của service có thể được gắn trực tiếp. Dù cách phân bổ nào, service owner cần nhìn thấy usage và chi phí liên quan.

### 13.2. Không mặc định resource được phép tồn tại vô thời hạn

Preview environment, test database và temporary namespace cần TTL hoặc review date. Production resource cần lifecycle policy riêng và không bị cleanup tự động như tài nguyên thử nghiệm.

### 13.3. Capacity cần có kế hoạch

Service owner khai báo traffic/volume expectation và growth signal; platform team cung cấp quota, autoscaling và capacity boundary. Khi tải tăng vượt giả định, cần có quy trình review thay vì chỉ tăng limit thủ công.

## 14. Production readiness gate

Readiness gate xác định service đã đáp ứng điều kiện trước khi được triển khai vào môi trường có tác động thật. Gate nên tự động hóa tối đa và chỉ yêu cầu con người ở những quyết định cần thẩm quyền.

Một readiness checklist có thể gồm:

| Nhóm | Điều kiện | Bằng chứng |
|---|---|---|
| Ownership | Có service owner, backup contact và support route | Catalog metadata và team directory |
| Delivery | CI test, scan, artifact và deploy pipeline đạt | Pipeline run và artifact digest |
| Security | Identity, secret, least privilege và policy đạt | Policy evaluation và access test |
| Observability | Logs, metrics, traces, dashboard và alert route hoạt động | Telemetry smoke test |
| Reliability | SLO, dependency, timeout/retry và rollback rõ | SLO record, runbook và test result |
| Data | Classification, backup/restore, retention và RPO/RTO | Data profile và restore evidence |
| Operations | On-call/support, incident và change process | Contact route và runbook review |
| Cost/capacity | Owner, quota, tags và budget/capacity plan | Cost metadata và resource policy |
| Documentation | Quickstart, architecture, runbook và troubleshooting | Docs links và owner review |
| Lifecycle | Upgrade, review và retirement path | Lifecycle metadata và owner |

### 14.1. Gate theo tier

Không cần áp dụng cùng checklist production critical cho prototype. Hãy định nghĩa điều kiện theo tier và ngăn service nâng tier nếu thiếu bằng chứng bắt buộc. Ví dụ, experimental service có thể không cần on-call nhưng phải có owner, TTL và dữ liệu không critical.

### 14.2. Trạng thái có thể quan sát

Portal nên hiển thị `pending`, `passed`, `failed`, `waived` hoặc `not_applicable` cho từng readiness item. Với `waived`, phải liên kết tới exception record có lý do, approver và expiry.

### 14.3. Không biến checklist thành hình thức

Một checkbox do người dùng tự tick không thay thế kiểm tra kỹ thuật khi có thể tự động xác minh. Ví dụ, `secret_scanning_enabled` cần pipeline evidence; `backup_configured` cần trạng thái provider và restore evidence phù hợp.

## 15. Quy trình sau khi scaffold

Sau khi tạo repository, IDP nên hướng developer qua các bước tiếp theo thay vì để họ tự tìm hiểu.

```mermaid
flowchart TD
    A[Template scaffold hoàn tất] --> B[Tạo service catalog record]
    B --> C[Assign owner và service profile]
    C --> D[CI build, test và security checks]
    D --> E{Build và policy đạt?}
    E -->|Không| F[Hiển thị lỗi, owner và hướng khắc phục]
    F --> D
    E -->|Đạt| G[Thiết lập identity, secrets và environments]
    G --> H[Deploy vào non-production]
    H --> I[Smoke test và telemetry verification]
    I --> J[Hoàn thiện SLO, runbook và support route]
    J --> K[Production readiness review]
    K --> L{Readiness đạt?}
    L -->|Chưa| M[Liệt kê gap, owner và due date]
    M --> J
    L -->|Đạt| N[Cho phép production promotion]
    N --> O[Operate, review và lifecycle management]
```

### 15.1. Next action phải cụ thể

Sau scaffold, portal có thể hiển thị một danh sách việc theo thứ tự ưu tiên: xác nhận owner, chạy build, cấu hình environment, kiểm tra secret, triển khai staging, xác nhận telemetry và hoàn tất readiness. Mỗi việc cần có mô tả, owner, trạng thái và liên kết thao tác.

### 15.2. Không giao một danh sách dài không có ngữ cảnh

Chỉ hiển thị các bước áp dụng cho profile đã chọn. Nếu service không có database, không yêu cầu backup database. Nếu service chạy batch, hướng dẫn queue/schedule và freshness thay vì HTTP latency dashboard.

### 15.3. Giữ trạng thái đồng bộ

Readiness status cần được cập nhật từ pipeline, policy engine, catalog và runtime. Không để portal hiển thị `passed` sau khi cấu hình đã thay đổi hoặc exception đã hết hạn.

## 16. Xử lý lỗi vận hành sau khi service được tạo

Một golden path cần mô tả cách xử lý khi các bước tiếp theo thất bại.

| Tình huống | Dấu hiệu | Hành động cần có |
|---|---|---|
| Build failure | Test/compile/scan thất bại | Hiển thị stage, log reference, owner và cách retry |
| Deployment failure | Rollout không đạt readiness | Stop promotion, rollback hoặc giữ traffic theo policy |
| Secret unavailable | Workload không lấy được credential | Kiểm tra identity binding, lease và secret policy |
| Dependency outage | Database/queue/provider không sẵn sàng | Dependency dashboard, timeout/retry và escalation |
| Telemetry missing | Không có log/metric/trace | Cảnh báo instrumentation/pipeline, không coi service healthy |
| SLO burn | Error budget tiêu thụ nhanh | Incident/alert route và runbook |
| Resource quota exceeded | Provisioning/autoscaling bị chặn | Hiển thị quota, owner và request path |
| Backup/restore failure | Backup không chạy hoặc restore test fail | Escalate data owner và chặn readiness nếu critical |
| Owner/contact missing | Không có người nhận alert | Đưa service vào ownership remediation |
| Expired temporary resource | TTL hết hạn | Notify owner, cleanup và verify |

### 16.1. Self-service diagnostics

Developer nên có khả năng xem trạng thái workflow, policy decision, deployment event và resource readiness mà không cần mở ticket chỉ để hỏi “đang ở đâu?”. Diagnostics cần che thông tin nhạy cảm nhưng hiển thị đủ context để tự xử lý.

### 16.2. Retry và idempotency

Workflow cần phân biệt lỗi transient với lỗi cấu hình. Retry phải có giới hạn, backoff và idempotency key. Không để developer phải gửi request mới nhiều lần khiến tạo resource trùng.

### 16.3. Escalation

Khi lỗi vượt quyền hoặc khả năng tự xử lý, portal cần tạo support case có correlation ID, service ID, environment và log reference. Request phải được định tuyến tới đúng owner thay vì queue chung không có trách nhiệm.

## 17. Incident response và change management

Service cần có quy trình phản ứng khi sự cố xảy ra sau khi đã được scaffold.

### 17.1. Incident readiness

Trước production, cần biết:

- Ai là service owner và incident contact?
- Ai có quyền rollback hoặc disable feature?
- Dashboard và alert nào phản ánh user impact?
- Dependency nào có thể gây lỗi dây chuyền?
- Cách containment và recovery là gì?
- Khi nào cần gọi platform, security, data hoặc provider team?
- Ai truyền thông tới consumer và stakeholder?

### 17.2. Change record và deployment history

Mỗi deployment cần liên kết commit, artifact digest, người/identity thực hiện, environment và kết quả. Khi incident xảy ra, on-call có thể xác định thay đổi gần nhất và rollback đúng artifact.

### 17.3. Post-incident learning

Nếu incident phát sinh vì template thiếu alert, thiếu timeout hoặc tạo cấu hình nguy hiểm, cần đưa cải tiến về template/golden path dùng chung. Không chỉ sửa riêng service bị ảnh hưởng nếu cùng lỗi có thể xuất hiện ở các dự án khác.

### 17.4. Thay đổi policy và exception

Nếu service cần khác policy chuẩn, dùng exception workflow có lý do, owner, approver và expiry. Không sửa trực tiếp template hoặc cấp quyền ngoài luồng mà không có audit.

## 18. Upgrade, maintenance và service health review

Service không kết thúc sau lần deploy đầu tiên. Runtime, dependency, base image, API và policy đều thay đổi.

Template nên tạo hoặc liên kết:

- Supported runtime/version policy.
- Dependency update automation và vulnerability alert.
- Base image update path.
- API/template compatibility guidance.
- Owner cho upgrade và security finding.
- Review cadence cho SLO, cost, access và documentation.
- Quy trình migration khi breaking change.

### 18.1. Theo dõi drift

Nếu service thay đổi cấu hình ngoài golden path, catalog hoặc policy engine cần phát hiện drift ở mức phù hợp. Không phải mọi khác biệt đều phải bị cấm, nhưng cần biết service đang ở trạng thái nào và ai chịu trách nhiệm.

### 18.2. Maintenance backlog

Owner cần theo dõi dependency hết hỗ trợ, image cũ, alert không có người nhận, runbook quá hạn và resource vượt budget. Nếu không có backlog, service có thể tiếp tục chạy nhưng ngày càng khó bảo trì.

### 18.3. Health review

Theo tier, review định kỳ SLO, incident, change failure, support demand, cost, capacity, security posture và owner validity. Review có thể nhẹ cho service nội bộ ít quan trọng và sâu hơn cho critical service.

## 19. Decommission và kết thúc vòng đời

Template và catalog nên giúp service owner biết cách nghỉ hưu service an toàn. Không nên để repository bị bỏ quên trong khi database, secrets, DNS và alert vẫn tồn tại.

Quy trình retire có thể gồm:

1. Xác nhận owner và lý do retire.
2. Tìm consumer, dependency và API caller.
3. Thông báo và thực hiện migration cho consumer.
4. Dừng nhận traffic hoặc job mới theo kế hoạch.
5. Export/archive dữ liệu cần giữ và xử lý retention.
6. Revoke workload identity, secret và certificate.
7. Xóa hoặc thu hồi compute, database, storage, network và queue.
8. Xóa alert, dashboard và scheduled workflow không còn cần.
9. Cập nhật catalog sang `retired` và lưu lịch sử.
10. Xác minh cost, access và resource không còn hoạt động ngoài ý muốn.

### 19.1. Không xóa trước khi kiểm tra consumer

Một service có thể còn được gọi bởi job định kỳ hoặc consumer ít hoạt động. Cần kiểm tra access log, dependency map và owner confirmation trước khi xóa endpoint hoặc dữ liệu.

### 19.2. Retention và bằng chứng

Một số log, audit hoặc dữ liệu cần được giữ theo policy. Retire service không đồng nghĩa xóa mọi dữ liệu ngay. Cần ghi rõ data owner, retention date và bằng chứng xóa khi đến hạn.

### 19.3. Thu hồi quyền sau retire

Workload identity và secret không còn cần phải bị revoke. Nếu chỉ xóa repository mà credential còn hiệu lực, bề mặt truy cập vẫn tồn tại.

## 20. Ví dụ: template tạo API nhưng chưa có vận hành

Giả sử developer tạo `invoice-api` từ template TypeScript. Repository có source, Dockerfile, unit test và pipeline build. Developer nhận thông báo “Project created successfully” và cho rằng đã sẵn sàng triển khai.

### 20.1. Những khoảng trống được phát hiện

- Catalog record có tên service nhưng chưa có team owner.
- Pipeline chỉ chạy lint/test/build, chưa scan image hoặc publish artifact.
- Không có workload identity; developer dùng token cá nhân để truy cập database.
- Deployment manifest thiếu readiness probe và resource request.
- Log không có service ID/correlation ID.
- Không có dashboard hoặc SLO.
- Alert route chưa được cấu hình.
- README không nói cách rollback hoặc xử lý migration.
- Database chưa có backup/restore evidence.
- Không có cost center và không rõ ai cleanup staging resources.

### 20.2. Cách khắc phục theo thứ tự

1. Xác nhận owner team và service profile.
2. Tạo catalog record đầy đủ và support route.
3. Hoàn thiện CI pipeline với security scan và artifact digest.
4. Cấp workload identity và secret reference qua IDP.
5. Thêm health/readiness probe và resource profile.
6. Kết nối logs/metrics/traces và chạy telemetry smoke test.
7. Định nghĩa SLI/SLO, dashboard, alert và runbook.
8. Xác nhận database backup/restore, retention và migration strategy.
9. Thiết lập quota, cost tags và TTL cho non-production resources.
10. Chạy production readiness review trước promotion.

### 20.3. Kết quả mong đợi

Sau khi hoàn tất, developer không chỉ có repository mà còn có service record, deployment path, identity, telemetry, support owner và lifecycle tasks. Catalog phản ánh trạng thái thật, ví dụ `operations_pending` cho tới khi đủ evidence, sau đó mới chuyển `production_ready`.

## 21. Ví dụ: worker bất đồng bộ cần vận hành khác API

Một template worker tạo consumer đọc message từ queue. Nếu template chỉ tạo code và Dockerfile, service có thể deploy nhưng không có cách phát hiện message bị kẹt hoặc xử lý poison message.

Các yêu cầu bổ sung:

- Queue/topic owner và schema compatibility.
- Consumer identity và quyền tối thiểu.
- Consumer lag và oldest message age metrics.
- Retry policy, backoff và dead-letter queue.
- Idempotency và duplicate processing behavior.
- Replay procedure và cách xử lý poison message.
- Alert khi lag/dead-letter vượt ngưỡng.
- Runbook cho queue outage và provider throttling.
- SLO về completion/freshness nếu workload có deadline.
- Capacity plan cho concurrency và downstream rate limit.

Điểm quan trọng là operational baseline phụ thuộc workload type. Template API và template worker có thể dùng chung ownership, identity, delivery và catalog pattern nhưng cần telemetry, SLO và runbook riêng.

## 22. Metrics đánh giá template có tạo service operable hay không

Không nên chỉ đo số repository được tạo. Cần theo dõi funnel từ scaffold tới vận hành.

| Metric | Ý nghĩa |
|---|---|
| Scaffold success rate | Tỷ lệ dự án được tạo thành công |
| First build success rate | Tỷ lệ dự án build thành công lần đầu |
| Time to first deployment | Thời gian từ scaffold tới deployment đầu tiên |
| Time to production readiness | Thời gian từ scaffold tới khi đủ readiness evidence |
| Operations completeness | Tỷ lệ service có owner, telemetry, SLO, runbook và support path phù hợp |
| Owner coverage | Tỷ lệ service active có owner hợp lệ |
| Alert routing coverage | Tỷ lệ production service có alert route tới người chịu trách nhiệm |
| Runbook coverage | Tỷ lệ service theo tier có runbook được review |
| Secret posture coverage | Tỷ lệ service dùng identity/secret mechanism được phê duyệt |
| Backup/restore coverage | Tỷ lệ service lưu dữ liệu có backup/restore evidence phù hợp |
| Manual operations per service | Số bước vận hành thủ công còn lại sau scaffold |
| Support cases per new service | Nhu cầu hỗ trợ phát sinh trong onboarding |
| Readiness gate failure rate | Tỷ lệ service chưa đạt từng nhóm điều kiện |
| Time to remediate readiness gaps | Thời gian đóng các gap sau scaffold |
| Orphan/expired resource count | Resource không owner hoặc quá TTL |
| Decommission completion rate | Tỷ lệ service retire được cleanup đầy đủ |

### 22.1. Theo dõi funnel

Một funnel hữu ích là:

`scaffolded → build_verified → nonprod_deployed → operations_ready → production_ready → first_successful_operation`.

Phân tích nơi service dừng lại. Nếu nhiều dự án dừng sau `build_verified`, có thể deployment path hoặc ownership chưa rõ. Nếu production readiness fail chủ yếu ở alert/runbook, template và enablement cần cải thiện ở phần operations.

### 22.2. Phân đoạn theo template và tier

So sánh tỷ lệ readiness theo template version, workload type, criticality và team cohort. Không so trực tiếp một prototype với critical production API.

### 22.3. Đo chất lượng cùng adoption

Adoption cao nhưng operations completeness thấp có thể làm tăng rủi ro vận hành. Cần theo dõi đồng thời adoption, first-use success, readiness, support demand và reliability.

## 23. Checklist trước khi cho phép production

- [ ] Service có ID, owner team và backup contact.
- [ ] Service catalog có metadata và lifecycle state chính xác.
- [ ] Runtime và dependency nằm trong supported policy.
- [ ] CI chạy lint, test, scan và build.
- [ ] Artifact được publish và định danh bằng digest.
- [ ] Deployment pipeline có environment promotion và rollback plan.
- [ ] Workload identity và secrets được cấu hình an toàn.
- [ ] Không có credential hard-code hoặc token cá nhân.
- [ ] Logs, metrics, traces và health checks hoạt động.
- [ ] Dashboard và alert có owner/route.
- [ ] SLI/SLO phù hợp workload và criticality.
- [ ] Runbook có bước chẩn đoán, containment, recovery và escalation.
- [ ] On-call/support model được xác nhận.
- [ ] Data classification, retention và data owner rõ ràng.
- [ ] Backup/restore được cấu hình và kiểm tra khi cần.
- [ ] Quota, resource tags, cost center và capacity plan đầy đủ.
- [ ] Preview/staging resources có TTL và cleanup owner.
- [ ] Documentation và example có owner, version và review date.
- [ ] Upgrade, vulnerability remediation và maintenance owner rõ.
- [ ] Có change, incident và decommission path.
- [ ] Các exception được duyệt có scope, approver và expiry.
- [ ] Readiness evidence được lưu và catalog phản ánh trạng thái thật.

## 24. Những sai lầm cần tránh

**Coi repository created là hoàn thành.** Scaffold chỉ tạo điểm bắt đầu. Hãy theo dõi tới first successful use và operational readiness.

**Một template cho mọi workload.** API, worker, batch và data service có nhu cầu vận hành khác nhau. Hãy dùng profile/tier với baseline phù hợp.

**Tạo file placeholder để đánh dấu đã có.** Runbook hoặc dashboard rỗng không tạo khả năng vận hành. Hãy yêu cầu evidence thực tế.

**Để application team tự tìm mọi capability.** Developer phải ghép thủ công secrets, monitoring và deployment. Hãy tích hợp các capability dùng chung vào golden path.

**Không có owner sau khi scaffold.** Alert và incident không có người nhận. Hãy yêu cầu owner trước khi tạo service và xác minh owner còn hợp lệ.

**Pipeline chỉ build.** Không có release, promotion, rollback hoặc artifact provenance. Hãy kiểm tra delivery path đầy đủ.

**Dùng credential cá nhân cho workload.** Credential khó rotate và không gắn với service lifecycle. Hãy dùng workload identity và secret manager.

**Không kiểm tra telemetry.** Service có thể chạy nhưng không thể chẩn đoán. Hãy chạy smoke test cho logs, metrics, traces và alert route.

**Không có backup/restore plan.** Dữ liệu có thể mất khi sự cố. Hãy xác định RPO/RTO và kiểm thử restore theo tier.

**Không quản lý cost và TTL.** Resource tạm tồn tại lâu dài và không có owner. Hãy gắn metadata, budget và cleanup policy.

**Không có decommission path.** Service đã ngừng dùng nhưng credential và resource còn tồn tại. Hãy quản lý retire ngay từ catalog/lifecycle.

## 25. Bài tập áp dụng

Một developer tạo service `orders-worker` từ template. Repository, Dockerfile và CI build đã được tạo thành công. Sau khi deploy thử, nhóm phát hiện worker không có consumer lag dashboard, không có dead-letter queue, credential lấy từ token cá nhân và không có on-call owner.

Hãy xác định vì sao trạng thái scaffold success không đủ để kết luận service sẵn sàng vận hành. Phân loại các gap theo ownership, delivery, identity/secrets, observability, reliability, support và lifecycle. Thiết kế readiness checklist cho worker, nêu bằng chứng tự động có thể kiểm tra và những quyết định cần owner phê duyệt.

Tiếp theo, xây dựng một workflow từ scaffold tới production readiness, bao gồm service catalog, build, deploy non-production, telemetry verification, SLO/runbook, approval và promotion. Mô phỏng tình huống consumer lag tăng và dead-letter queue tích tụ; mô tả alert, runbook, owner và recovery. Cuối cùng, đề xuất các metric để xác định template mới có giảm công việc thủ công và tạo ra service operable hay chỉ tăng số repository được tạo.

## Kết luận

Template tạo dự án thành công mới chỉ hoàn tất bước scaffold. Một service cần owner, delivery pipeline, identity/secrets, observability, SLO, support, recovery, cost và lifecycle rõ ràng trước khi được xem là sẵn sàng vận hành. IDP nên kết nối template với service catalog, readiness gate và capability dùng chung để developer biết bước tiếp theo, còn platform team có bằng chứng về mức độ hoàn thiện. Khi đo từ scaffold tới production readiness và first successful operation, tổ chức có thể phát hiện khoảng trống sớm, giảm hỗ trợ thủ công và tránh tạo ra nhiều service mới nhưng không có ai hoặc quy trình chịu trách nhiệm vận hành.
