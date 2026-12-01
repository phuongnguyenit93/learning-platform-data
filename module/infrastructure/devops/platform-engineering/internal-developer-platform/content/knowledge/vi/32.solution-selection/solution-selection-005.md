# Phân biệt chọn portal với hoàn thiện các khả năng của IDP

Internal Developer Platform (IDP) là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi bắt đầu đầu tư, tổ chức thường nhìn thấy một giao diện portal có service catalog, nút tạo service và liên kết đến pipeline. Vì portal là phần dễ quan sát, việc lựa chọn giải pháp đôi khi bị thu hẹp thành câu hỏi “nên dùng portal nào?”.

Portal là một điểm truy cập quan trọng, nhưng bản thân giao diện không tạo nên toàn bộ năng lực của IDP. Đằng sau một hành động self-service cần có workflow, API, identity, policy, provisioning, runtime integration, trạng thái thực thi, observability, support và ownership. Nếu mua hoặc xây portal trước khi xác định các capability cần thiết, tổ chức có thể sở hữu một giao diện đẹp nhưng vẫn phải vận hành thủ công các bước phía sau.

Quyết định đúng cần bắt đầu từ công việc developer phải hoàn thành và năng lực nền tảng cần cung cấp để hoàn thành công việc đó. Sau đó mới đánh giá portal, platform tooling, integration và operating model như các phần của một sản phẩm thống nhất.

## 1. Phân biệt portal với IDP

Portal là giao diện người dùng để khám phá dịch vụ, xem tài liệu, gửi yêu cầu, theo dõi trạng thái và truy cập thông tin vận hành. IDP là tập hợp capability và quy trình giúp developer hoàn thành công việc một cách nhất quán, an toàn và có thể tự phục vụ.

| Khía cạnh | Portal | Năng lực IDP |
|---|---|---|
| Vai trò | Điểm tương tác và khám phá | Thực thi và quản lý công việc đầu-cuối |
| Nội dung | Catalog, form, dashboard, documentation | Workflow, API, template, policy, provisioning và runtime integration |
| Hành động | Thu thập input, hiển thị trạng thái, điều hướng | Validate, authorize, tạo/thay đổi tài nguyên, kiểm tra hậu điều kiện |
| Tích hợp | Kết nối UI với API và nguồn dữ liệu | Kết nối hệ thống danh tính, Git, CI/CD, cloud, secrets, observability và runtime |
| Độ tin cậy | Availability và usability của giao diện | Kết quả journey, tính đúng đắn của side effect và khả năng phục hồi |
| Ownership | Portal product/UI owner | Nhiều capability owner cùng operating model |

Portal có thể là một phần của IDP hoặc một trong nhiều client của IDP. CLI, API, chat interface và automation cũng có thể gọi cùng capability. Nếu workflow chỉ hoạt động khi người dùng mở portal, nền tảng có thể chưa có API contract đủ rõ hoặc chưa hỗ trợ automation tốt.

## 2. Bắt đầu từ outcome của developer

Lựa chọn giải pháp nên bắt đầu từ những công việc developer cần hoàn thành. Ví dụ:

- Tạo một service mới từ template đã được duy trì.
- Đăng ký service, owner, repository và dependency vào catalog.
- Cấp database, queue, bucket hoặc runtime theo policy.
- Tạo pipeline build/test/deploy theo chuẩn của tổ chức.
- Đưa artifact đã xác minh vào staging hoặc production.
- Lấy secret/certificate theo workload identity.
- Xem trạng thái operation, log, metric và hướng dẫn xử lý lỗi.
- Thay đổi cấu hình, scale, rotate credential hoặc deprovision tài nguyên.

Mỗi outcome cần có điểm bắt đầu, điều kiện hoàn tất, thời gian kỳ vọng và owner. “Có nút tạo database” chưa phải outcome; outcome là database được tạo đúng scope, policy được áp dụng, thông tin kết nối được cung cấp an toàn và resource được ghi nhận vào catalog.

## 3. Lập bản đồ capability trước khi chọn công cụ

Capability map mô tả những năng lực IDP cần có, bất kể chúng được cung cấp bởi một sản phẩm, nhiều công cụ hay phần mềm nội bộ.

| Nhóm capability | Năng lực cần đánh giá | Ví dụ kết quả |
|---|---|---|
| Developer experience | Portal, CLI/API, documentation, search, onboarding | Developer tìm được đường đi và hiểu bước tiếp theo |
| Service catalog | Service metadata, ownership, lifecycle, dependency | Có nguồn thông tin đáng tin về service và owner |
| Software templates | Template, scaffolding, versioning, customization | Tạo repository và cấu trúc service chuẩn |
| Workflow orchestration | Request lifecycle, approvals, retries, state, compensation | Operation được thực thi và theo dõi đầu-cuối |
| Self-service API | API contract, authentication, authorization, idempotency | Portal và automation dùng cùng capability |
| Infrastructure provisioning | Cloud resource, Kubernetes, database, network, queue | Resource được tạo theo policy và quota |
| Software delivery | CI/CD, artifact registry, release, deployment | Artifact được build, xác minh và triển khai |
| Runtime platform | Runtime profile, configuration, scaling, health | Service chạy trên môi trường được hỗ trợ |
| Security and governance | Identity, policy, secrets, certificates, audit | Hành động được giới hạn và có thể truy vết |
| Observability and reliability | Logs, metrics, traces, SLO, incident context | Developer và operator hiểu trạng thái hệ thống |
| Operations | Support, ownership, runbook, upgrade, backup/recovery | Nền tảng có thể được vận hành lâu dài |
| Cost and capacity | Quota, cost allocation, capacity planning | Sử dụng tài nguyên trong giới hạn minh bạch |

Capability map là cách xác định phạm vi đánh giá, không phải danh sách bắt buộc phải mua một sản phẩm cho từng hàng. Một capability có thể được cung cấp bởi hệ thống hiện có nếu integration, ownership và service level phù hợp.

## 4. Xem IDP như một hệ thống nhiều lớp

Một cách phân tích hữu ích là tách trải nghiệm người dùng, control plane và execution plane. Các lớp có thể được triển khai bằng nhiều công nghệ khác nhau nhưng cần có contract rõ ràng.

```mermaid
flowchart TD
    D[Developer / Service Owner / Automation] --> UX[Portal, CLI, API, Documentation]
    UX --> CP[IDP Control Plane]
    CP --> CAT[Service Catalog and Templates]
    CP --> POL[Identity, Policy and Approval]
    CP --> WF[Workflow Orchestration and State]
    WF --> EX[Execution Plane: Workers and Controllers]
    EX --> GIT[Git and CI/CD]
    EX --> INFRA[Cloud, Kubernetes and Data Services]
    EX --> SEC[Secrets, Certificates and KMS]
    EX --> RUN[Runtime and Observability]
    CP --> OBS[Audit, Metrics, Logs and Traces]
    EX --> OBS
```

Portal là lớp trải nghiệm. Control plane xác định ai được làm gì, với input nào và trạng thái nào. Execution plane thực hiện side effect trên các hệ thống đích. Observability và audit giúp xác minh hành động đã xảy ra. Một giải pháp portal-only thường bao phủ tốt lớp UX nhưng để lại nhiều capability ở trạng thái tích hợp rời rạc hoặc thủ công.

## 5. Đánh giá portal theo vai trò thực tế

Portal vẫn cần được đánh giá kỹ vì đây là nơi developer tương tác thường xuyên. Tuy nhiên, cần xem portal có giúp hoàn thành công việc hay chỉ tổng hợp liên kết.

Các tiêu chí hữu ích:

- Search và discovery theo service, template, resource offering và documentation.
- Service catalog có ownership, lifecycle, dependency và metadata có thể cập nhật.
- Form có validation, defaults và hướng dẫn theo ngữ cảnh.
- Hiển thị trạng thái workflow, lỗi, retry và bước tiếp theo.
- Hỗ trợ nhiều persona như developer, service owner, approver và operator.
- Trải nghiệm nhất quán trên desktop/mobile nếu cần.
- Accessibility, localization và khả năng tùy biến phù hợp.
- API/extension model để tích hợp capability mới.
- Phân quyền UI và backend được thực thi đúng.
- Khả năng đo task completion và feedback.

Một dashboard có nhiều widget không đồng nghĩa với self-service. Cần thử một hành trình hoàn chỉnh: từ chọn template đến repository sẵn sàng, từ yêu cầu resource đến resource usable, từ chọn artifact đến deployment đã xác minh.

## 6. Đánh giá service catalog như nguồn dữ liệu vận hành

Service catalog không chỉ là danh sách service được hiển thị trên portal. Nó là tập metadata có cấu trúc để kết nối ownership, lifecycle, dependency và thao tác vận hành.

Kiểm tra xem giải pháp có hỗ trợ:

- Service ID ổn định và schema metadata có phiên bản.
- Owner team, contact, support tier và lifecycle state.
- Repository, pipeline, runtime, environment và resource references.
- Quan hệ dependency và consumer/provider.
- Metadata do người dùng sở hữu và metadata đồng bộ từ hệ thống khác.
- API/import/export và cơ chế reconciliation.
- Audit khi ownership hoặc lifecycle thay đổi.
- Quy trình phát hiện entry cũ, trùng hoặc không có owner.

Nếu catalog chỉ hiển thị YAML hoặc annotation từ repository mà không có quy trình xác minh và cập nhật, dữ liệu có thể nhanh chóng lỗi thời. Cần xác định nguồn có thẩm quyền cho từng trường và cách giải quyết xung đột.

## 7. Đánh giá template và golden path

Template giúp developer bắt đầu từ một cấu hình đã được kiểm chứng. Nhưng template chỉ tạo ra giá trị nếu được duy trì như sản phẩm có version, owner và compatibility policy.

Một template capability nên có:

- Input schema, validation và default hợp lý.
- Tạo repository, cấu trúc source và pipeline cơ bản.
- Thiết lập catalog metadata và ownership.
- Runtime profile, security baseline và observability hooks.
- Versioning, changelog và upgrade guidance.
- Extension point cho use case hợp lệ.
- Test tự động cho output và workflow.
- Deprecation policy và cách migration service đã tạo.

Khi đánh giá một sản phẩm, hãy kiểm tra khả năng quản lý template sau khi service đã được tạo. Một số hệ thống chỉ scaffold repository một lần; thay đổi template về sau không tự cập nhật các service hiện có. Đây có thể là hành vi phù hợp, nhưng cần có cơ chế nâng cấp hoặc thông báo thay đổi rõ ràng.

## 8. Đánh giá workflow orchestration và self-service API

Self-service action thường cần nhiều bước và nhiều hệ thống. Một API trả `202 Accepted` chỉ xác nhận request đã được nhận; workflow cần tiếp tục xử lý, ghi trạng thái và cung cấp kết quả cuối.

Kiểm tra giải pháp có hỗ trợ:

- API contract rõ, có version và tài liệu.
- Authentication, authorization và policy evaluation.
- Input validation và idempotency key.
- Durable execution state và operation ID.
- Retry/backoff, timeout và cancellation.
- Approval step và separation of duties.
- Compensation hoặc reconciliation khi workflow lỗi một phần.
- Event/webhook và callback có bảo vệ.
- Audit đầy đủ cho hành động và actor.
- Tích hợp từ portal, CLI, API client và automation.

Không nên chọn công cụ workflow chỉ dựa vào khả năng kéo-thả. Cần kiểm tra cách nó xử lý timeout, retry, duplicate event, partial failure, secret và external operation đã thành công nhưng callback bị mất.

## 9. Đánh giá provisioning và runtime integration

IDP cần kết nối với hệ thống cung cấp tài nguyên và môi trường thực thi. Một portal có thể hiển thị resource offering, nhưng provisioning capability cần thực hiện đúng policy và xác minh trạng thái.

Các điểm đánh giá:

- Provider coverage: cloud, Kubernetes, database, network, storage và messaging.
- Resource catalog và parameter schema.
- Quota, budget, region và service tier.
- Idempotent provisioning, retry và cleanup.
- Drift detection và reconciliation.
- Resource tagging, ownership và lifecycle.
- Runtime profile và deployment integration.
- Hỗ trợ môi trường sandbox/development/staging/production.
- Provider API rate limit và concurrency control.
- Xử lý resource bị tạo một phần hoặc deprovision thất bại.

Không nên nhầm “có connector” với “có năng lực vận hành”. Connector chỉ là đường giao tiếp; vẫn cần policy, state management, observability, recovery và người chịu trách nhiệm.

## 10. Đánh giá security và governance như capability cốt lõi

Security không nên chỉ là một trang hiển thị trạng thái compliance. Nó cần tham gia vào mỗi hành động có side effect.

Kiểm tra:

- SSO, group mapping và workload identity.
- RBAC/ABAC và least privilege theo tenant/project/environment.
- Policy-as-code và policy versioning.
- Approval cho production hoặc resource nhạy cảm.
- Secret/certificate issuance, rotation và revocation.
- Artifact signing, provenance và deployment verification.
- Audit trail có actor, target, timestamp và outcome.
- Exception có owner, scope, lý do và expiry.
- Separation of duties và break-glass procedure.
- Quy trình thu hồi quyền khi user/team/service thay đổi.

Một portal ẩn nút “Delete production” không đủ bảo vệ. Backend API và execution worker phải kiểm tra quyền ở thời điểm thực thi. Cần thử trực tiếp các request không được phép và xác minh side effect không xảy ra.

## 11. Đánh giá observability và khả năng vận hành

Developer cần biết request đang ở trạng thái nào và vì sao thất bại. Operator cần truy vết từ hành động trên portal đến workflow, worker và provider.

Giải pháp nên hỗ trợ:

- Correlation ID hoặc operation ID xuyên suốt các bước.
- Workflow status và reason code dễ hiểu.
- Logs, metrics và traces có liên kết.
- Dashboard theo journey, tenant, service và dependency.
- SLI/SLO và error budget cho capability quan trọng.
- Alert, runbook và incident routing.
- Audit riêng với operational logs.
- Export telemetry sang hệ thống observability hiện có.
- Data retention, access control và masking.

Nếu công cụ có dashboard riêng nhưng không thể xuất telemetry hoặc nối với hệ thống vận hành hiện tại, tổ chức có thể tạo thêm một silo quan sát. Đánh giá cả khả năng tích hợp và quyền sở hữu dữ liệu.

## 12. Xem operating model là một phần của lựa chọn

IDP không thể tự vận hành chỉ bằng phần mềm. Cần có nhóm sở hữu sản phẩm nền tảng, capability owner, quy trình hỗ trợ và ngân sách duy trì.

Các trách nhiệm phải được xác định:

- Ai sở hữu portal và developer experience?
- Ai sở hữu catalog schema và chất lượng metadata?
- Ai duy trì template, golden path và version compatibility?
- Ai sở hữu workflow, API và integration adapter?
- Ai phê duyệt policy và exception?
- Ai trực khi provisioning hoặc deployment bị lỗi?
- Ai xử lý upgrade, backup, recovery và capacity planning?
- Ai thu thập feedback và ưu tiên roadmap?

Nếu vendor cung cấp managed service, vẫn cần xác định phần nào thuộc vendor, phần nào thuộc tổ chức và cách escalation. Managed portal không tự động làm rõ owner của workflow hoặc cloud integration phía sau.

## 13. Xác định build, buy hay extend

Ba hướng thường gặp có thể kết hợp với nhau:

| Hướng | Khi phù hợp | Điểm cần cân nhắc |
|---|---|---|
| Build | Nhu cầu khác biệt, capability là lợi thế nội bộ, cần kiểm soát sâu | Chi phí phát triển, bảo trì, bảo mật, upgrade và bus factor |
| Buy | Cần rút ngắn thời gian có portal/catalog/workflow capability đã có | License, lock-in, customization, data residency và integration limits |
| Extend existing tools | Đã có CI/CD, Git, cloud, catalog hoặc workflow tốt | Phân mảnh UX, ownership chồng lấn và contract không nhất quán |

Không nhất thiết chọn một hướng cho toàn bộ IDP. Ví dụ, tổ chức có thể mua portal, giữ Git/CI/CD hiện có, dùng IaC engine sẵn có và tự xây policy adapter hoặc workflow đặc thù. Cần đánh giá tổng thể các ranh giới tích hợp và chi phí vận hành.

## 14. Dùng fit-gap analysis để đánh giá sản phẩm

Fit-gap analysis so sánh nhu cầu đã xác định với khả năng thực tế của giải pháp. Mỗi capability nên được phân loại:

- **Native fit:** sản phẩm hỗ trợ sẵn và đáp ứng contract.
- **Configurable fit:** đáp ứng sau cấu hình thông thường.
- **Extension required:** cần plugin, adapter hoặc code bổ sung.
- **External dependency:** dựa vào hệ thống khác để cung cấp.
- **Gap:** chưa đáp ứng hoặc không thể đáp ứng trong giới hạn chấp nhận.

Ví dụ:

| Nhu cầu | Kết quả đánh giá | Bằng chứng cần có |
|---|---|---|
| Catalog ownership và dependency | Configurable fit | Demo metadata, API và reconciliation |
| Tạo service từ template | Native/configurable fit | Demo end-to-end với repository thật trong sandbox |
| Provision database theo quota | Extension required | Adapter, policy, state, retry và cleanup test |
| Production approval | Native fit | Demo separation of duties và audit |
| CLI automation | Gap | API contract hoặc client được hỗ trợ |
| Export trace sang observability hiện có | External dependency | Integration test và quyền sở hữu telemetry |

Đừng đánh giá dựa trên slide hoặc danh sách tính năng. Yêu cầu bằng chứng qua demo, sandbox, API test, tài liệu kỹ thuật và reference architecture phù hợp.

## 15. Xây dựng tiêu chí lựa chọn có trọng số

Sau khi xác định capability, có thể chấm điểm giải pháp theo trọng số. Trọng số phản ánh mục tiêu tổ chức và phải được thống nhất trước khi xem điểm vendor.

Ví dụ khung đánh giá:

| Tiêu chí | Trọng số minh họa | Nội dung đánh giá |
|---|---:|---|
| End-to-end developer journeys | 20% | Tạo service, provision, deploy và day-2 operations |
| Integration and extensibility | 15% | API, event, plugin, provider adapter và khả năng tái sử dụng |
| Security and governance | 15% | Identity, policy, secrets, approval, audit và artifact trust |
| Operations and reliability | 15% | Workflow state, retry, observability, backup/recovery và SLO |
| Developer experience | 10% | UX, search, documentation, accessibility và task completion |
| Lifecycle and catalog quality | 10% | Ownership, metadata, dependency, version và reconciliation |
| Cost and capacity | 10% | License, infrastructure, usage model, scaling và support cost |
| Portability and exit | 5% | Data export, API portability, migration và lock-in |

Chấm từng tiêu chí theo thang điểm thống nhất, ví dụ 1 đến 5, kèm bằng chứng. Điểm tổng có thể tính:

\[
\text{Weighted score} = \sum_i (\text{weight}_i \times \text{score}_i)
\]

Điểm số hỗ trợ so sánh nhưng không thay thế các điều kiện bắt buộc. Một giải pháp vi phạm yêu cầu bảo mật, không thể đáp ứng data residency hoặc thiếu API cần thiết có thể bị loại dù điểm tổng cao.

## 16. Đánh giá tổng chi phí sở hữu (TCO)

Giá license portal chỉ là một phần chi phí. TCO cần tính cả hạ tầng, integration, vận hành và thay đổi theo thời gian.

Các khoản cần xem:

- License theo developer, service, workflow run, resource hoặc feature tier.
- Compute, database, storage, network và observability.
- Chi phí tích hợp với Git, CI/CD, cloud, identity và secret manager.
- Công sức xây template, adapter, policy và workflow.
- Upgrade, support, training và incident response.
- Chi phí migration từ công cụ hiện tại.
- Chi phí lock-in, data export và chuyển đổi khi kết thúc hợp đồng.
- Chi phí tăng trưởng theo số team, service và workflow.

Nên so sánh TCO trong một khoảng thời gian đủ dài, với baseline và giả định tăng trưởng rõ. Một portal có giá thấp nhưng cần nhiều plugin tùy chỉnh và vận hành riêng có thể đắt hơn một giải pháp có license cao nhưng giảm công sức tích hợp. Ngược lại, giải pháp managed có thể tạo phụ thuộc lớn nếu dữ liệu hoặc workflow khó xuất.

## 17. Đánh giá khả năng tích hợp và ranh giới dữ liệu

Một IDP hiếm khi thay thế tất cả hệ thống hiện có. Nó cần kết nối và phối hợp với nguồn dữ liệu có thẩm quyền.

Đặt câu hỏi:

- Hệ thống nào là source of truth cho user/group, repository, resource và deployment?
- Dữ liệu được đồng bộ bằng API, webhook, polling hay import?
- Webhook duplicate, delay, loss và out-of-order được xử lý ra sao?
- API có pagination, rate limit, versioning và idempotency không?
- Có thể export catalog metadata, workflow state và audit không?
- Có thể thay portal mà vẫn giữ workflow/API không?
- Ai chịu trách nhiệm khi connector hoặc provider thay đổi API?
- Secret và credential được lưu ở đâu; vendor có thể truy cập đến mức nào?

Giải pháp cần có ranh giới rõ giữa dữ liệu do IDP sở hữu và dữ liệu chỉ tham chiếu. Không nên tạo một bản sao không được quản lý của identity, cloud inventory hoặc secret state rồi coi nó là nguồn có thẩm quyền.

## 18. Kiểm tra khả năng mở rộng và hiệu năng

Portal có thể phản hồi nhanh nhưng workflow phía sau bị queue backlog. Đánh giá cần đo end-to-end journey trong tải đại diện.

Các phép thử:

- Concurrent user và API request.
- Số lượng service/catalog entry và độ phức tạp dependency graph.
- Burst tạo service hoặc provision resource.
- Queue depth, queue age và worker scaling.
- Provider rate limit và retry behavior.
- Database growth, search indexing và audit retention.
- Multi-tenant fairness và noisy-neighbor isolation.
- Recovery khi worker, queue hoặc provider bị gián đoạn.

Đo p50/p95/p99 cho thời gian hoàn tất journey, không chỉ page load. Với workflow async, tách acknowledgement latency, queue wait, execution time và end-to-end completion time. Kiểm tra cả hành vi khi capacity cạn: hệ thống cần backpressure rõ ràng thay vì nhận request vô hạn.

## 19. Đánh giá khả năng tùy biến mà không tạo upgrade burden

Portal và IDP thường cần tùy biến để phản ánh quy trình nội bộ. Tuy nhiên, custom code sâu có thể khiến mỗi lần nâng cấp trở thành một dự án.

Nên đánh giá:

- Có extension API ổn định hay phải fork sản phẩm?
- Plugin chạy trong process của vendor hay service độc lập?
- Extension có thể được test và version hóa không?
- Custom UI có dùng cùng API và authorization contract không?
- Có thể thay đổi template/policy mà không sửa core product không?
- Upgrade có breaking change và deprecation window rõ không?
- Có sandbox và compatibility test cho plugin không?

Ưu tiên extension point được hỗ trợ chính thức và contract độc lập. Nếu phải fork core portal để thêm một form, cần tính chi phí merge, security patch và upgrade trong TCO.

## 20. Đánh giá lock-in và khả năng thoát

Lock-in không chỉ nằm ở portal UI. Nó có thể xuất hiện trong workflow DSL, catalog schema, policy language, plugin runtime, proprietary API và cách lưu execution state.

Trước khi chọn, cần xác định:

- Catalog metadata có export theo định dạng sử dụng được không?
- Workflow definition có thể chuyển sang engine khác hoặc tái triển khai không?
- API contract có tài liệu và versioning không?
- Audit/event history có thể xuất và giữ integrity không?
- Secret vẫn nằm trong secret manager của tổ chức hay bị sao chép vào vendor?
- Plugin và template có phụ thuộc SDK proprietary không?
- Có thể thay portal mà không phải viết lại provisioning logic không?
- Chi phí và thời gian exit được ước tính thế nào?

Không cần tránh mọi công nghệ proprietary. Cần biết chính xác phần nào tạo phụ thuộc, lợi ích nhận được là gì và kế hoạch thoát có khả thi trong thời gian tổ chức chấp nhận.

## 21. Thực hiện proof of concept theo journey

Proof of Concept (PoC) nên kiểm chứng một số hành trình đại diện bằng hệ thống thật trong sandbox. Không nên chỉ trình diễn login, dashboard và một form tĩnh.

Một PoC hữu ích có thể gồm:

1. Developer đăng nhập và được ánh xạ đúng team/project.
2. Tìm template và xem ownership, runtime, support metadata.
3. Tạo service từ template và repository được tạo.
4. Catalog entry được đăng ký với owner và resource references.
5. Workflow provision một resource sandbox theo quota/policy.
6. Developer theo dõi operation đến trạng thái hoàn tất.
7. Pipeline build artifact, tạo SBOM/provenance và lưu digest.
8. Deploy vào staging, xác minh policy và health gate.
9. Tạo lỗi có kiểm soát để kiểm tra retry, rollback và support routing.
10. Deprovision resource và xác minh cleanup.

PoC cần ghi thời gian, số bước thủ công, lỗi, API call, quyền cần thiết, chi phí và phần extension phải viết. Nếu một bước được thực hiện thủ công ngoài sản phẩm, ghi rõ đó là gap thay vì trình bày như capability sẵn có.

## 22. Thiết kế bộ câu hỏi demo cho vendor hoặc nhóm nội bộ

Yêu cầu demo bám theo scenario giúp so sánh giải pháp công bằng.

| Scenario | Bằng chứng cần quan sát |
|---|---|
| Onboard một service mới | Template, repository, catalog entry, owner và pipeline |
| Provision resource | Policy, quota, workflow state, retry và resource tagging |
| Request production deploy | Approval, artifact digest, signature/provenance và audit |
| Request bị từ chối | Reason code, hướng dẫn sửa và không có side effect |
| Provider timeout | Backoff, operation status, reconciliation và duplicate safety |
| User/team rời tổ chức | Ownership transfer, permission revocation và service lifecycle |
| Template nâng version | Compatibility, migration, notification và rollback |
| Portal unavailable | CLI/API hoặc automation có tiếp tục dùng capability không? |
| Data export/exit | Export catalog, workflow, audit và cách chuyển sang hệ thống khác |

Yêu cầu người demo chỉ rõ bước nào do sản phẩm thực hiện, bước nào do script bên ngoài và bước nào cần operator. Điều này giúp xác định ranh giới thực tế của giải pháp.

## 23. Nhận diện các anti-pattern khi lựa chọn

Một số dấu hiệu cho thấy tổ chức đang chọn portal thay vì giải quyết capability:

- Quyết định dựa chủ yếu trên ảnh chụp giao diện và danh sách widget.
- Service catalog chỉ là danh sách liên kết, không có owner/lifecycle đáng tin.
- Nút self-service tạo ticket cho team khác thay vì chạy workflow có trạng thái.
- Mỗi team phải tự viết lại pipeline, policy và provisioning script.
- API không được công bố; chỉ UI mới có thể kích hoạt hành động.
- Không có operation ID, audit hoặc cơ chế retry/reconciliation.
- Connector được xem là hoàn thành dù chưa có ownership và support.
- Mọi thứ được tích hợp vào một portal nhưng dữ liệu và workflow không có contract.
- Tùy biến bằng fork core khiến upgrade bị trì hoãn.
- Đo thành công bằng số login hoặc page view thay vì task completion.

Những dấu hiệu này không nhất thiết khiến một sản phẩm bị loại ngay. Chúng chỉ ra gap cần có owner, effort và kế hoạch khắc phục trước khi mở rộng.

## 24. Ví dụ: tổ chức có portal nhưng thiếu capability IDP

Một công ty đã triển khai portal nội bộ. Developer có thể tìm tài liệu, xem service catalog và nhấn nút “Tạo database”. Sau khi gửi form, portal tạo ticket cho nhóm cloud. Nhóm cloud cấp database thủ công, gửi connection string qua ticket; developer tự cập nhật pipeline và catalog metadata.

Portal giúp discovery và tạo điểm vào thống nhất, nhưng hành trình vẫn có nhiều bước thủ công. Các gap gồm:

- Không có workflow provisioning tự động và operation state.
- Chưa có policy evaluation nhất quán theo project/environment.
- Credential được chuyển qua ticket thay vì secret manager/workload identity.
- Catalog metadata có thể không đồng bộ sau khi cấp resource.
- Không có quota feedback hoặc cleanup lifecycle.
- Không đo được end-to-end completion time.

Tổ chức không nhất thiết phải thay portal. Có thể giữ portal làm UX, xây hoặc tích hợp self-service API, workflow engine, policy, secret integration và catalog reconciliation. Khi các capability này hoàn thiện, portal mới trở thành giao diện cho một IDP có khả năng thực thi thực sự.

## 25. Ví dụ: chọn giải pháp theo capability thay vì chọn một sản phẩm duy nhất

Một tổ chức có Git hosting, CI/CD, Kubernetes, cloud provider, identity provider và observability platform hiện hữu. Nhu cầu còn thiếu là catalog thống nhất, template có version, workflow provisioning và developer portal.

Nhóm đánh giá ba phương án:

- Mua một nền tảng bao gồm portal, catalog và workflow; tích hợp với hệ thống hiện tại.
- Mua portal/catalog, dùng workflow engine và IaC tool đã có.
- Xây portal nhẹ, mở rộng API và controller hiện tại.

PoC cho thấy phương án đầu có UX nhanh nhưng cần adapter đặc thù cho policy và cloud provisioning; phương án thứ hai tái sử dụng tốt workflow hiện tại nhưng cần thêm công sức nối trạng thái giữa portal và engine; phương án thứ ba có tính linh hoạt nhưng tạo gánh nặng bảo trì UI và catalog.

Nhóm so sánh TCO, API portability, security model, support ownership, workflow reliability và thời gian đạt outcome. Quyết định cuối cùng có thể là hybrid: mua portal/catalog, giữ workflow engine và IaC hiện có, tự xây adapter/policy integration. Điều quan trọng là capability contract, data ownership và support boundary được định nghĩa trước khi triển khai.

## 26. Lập roadmap hoàn thiện capability sau khi chọn portal

Nếu tổ chức đã chọn portal, vẫn cần roadmap để hoàn thiện các capability phía sau. Có thể chia thành các giai đoạn:

| Giai đoạn | Năng lực ưu tiên | Kết quả cần đạt |
|---|---|---|
| Foundation | Identity, API gateway, service catalog schema, ownership | Có danh tính, metadata và ranh giới quản trị rõ |
| First golden path | Template, repository creation, CI baseline | Tạo service mới qua một hành trình có thể lặp lại |
| Self-service provisioning | Workflow, policy, quota, resource adapter | Resource được tạo tự động và theo dõi đến trạng thái usable |
| Delivery integration | Artifact registry, signing, provenance, deploy workflow | Release được xác minh và promote theo policy |
| Day-2 operations | Runtime changes, secrets, scaling, deprovision, cleanup | Quản lý vòng đời service sau onboarding |
| Reliability and scale | SLO, observability, capacity, backup/recovery, support | Nền tảng vận hành được ở quy mô lớn hơn |
| Optimization | Adoption, developer feedback, cost, template lifecycle | Cải thiện liên tục theo outcome và dữ liệu sử dụng |

Roadmap cần ưu tiên theo pain point và mức độ quan trọng của journey. Không cần triển khai mọi capability cùng lúc; nhưng các gap về security, ownership và recovery phải được xử lý trước khi mở các hành động có rủi ro cao.

## 27. Đo kết quả sau khi lựa chọn và triển khai

Sau khi triển khai, cần đo xem giải pháp có tạo ra thay đổi tích cực trong công việc developer không.

Các chỉ số:

- Thời gian từ yêu cầu đến service usable.
- Tỷ lệ service mới tạo qua golden path.
- Tỷ lệ request hoàn tất self-service không cần ticket thủ công.
- Tỷ lệ workflow hoàn tất và p95/p99 completion time.
- Số bước thủ công còn lại trong mỗi journey.
- Tỷ lệ template và capability được sử dụng.
- Tỷ lệ deploy qua protected workflow.
- Số policy bypass, exception và security finding.
- Tỷ lệ resource được gắn owner và cleanup đúng hạn.
- Ticket volume, handoff count và developer satisfaction.
- Chi phí trên mỗi service onboarding hoặc workflow hoàn tất.

Không nên dùng số page view hoặc số người được cấp tài khoản làm chỉ số chính. Người dùng có thể mở portal nhiều lần nhưng vẫn phải nhờ platform engineer hoàn thành công việc. Đo task success và end-to-end time sẽ phản ánh giá trị rõ hơn.

## 28. Mẫu capability scorecard

Trước khi chọn giải pháp, nhóm có thể dùng scorecard sau để ghi nhận yêu cầu, mức hỗ trợ và bằng chứng.

| Capability | Priority | Current state | Candidate support | Evidence/gap | Owner |
|---|---|---|---|---|---|
| Portal and discovery | Must/Should/Could | Existing/Partial/Missing | Native/Config/Extension/Gap | Demo và task test | Product owner |
| Service catalog | Must/Should/Could | Existing/Partial/Missing | Native/Config/Extension/Gap | Schema, API, reconciliation | Catalog owner |
| Templates/golden paths | Must/Should/Could | Existing/Partial/Missing | Native/Config/Extension/Gap | Versioning, upgrade test | Template owner |
| Workflow/API | Must/Should/Could | Existing/Partial/Missing | Native/Config/Extension/Gap | Retry, state, idempotency | Workflow owner |
| Provisioning/runtime | Must/Should/Could | Existing/Partial/Missing | Native/Config/Extension/Gap | Sandbox end-to-end | Infrastructure owner |
| Security/governance | Must/Should/Could | Existing/Partial/Missing | Native/Config/Extension/Gap | Negative test, audit | Security owner |
| Delivery/artifact trust | Must/Should/Could | Existing/Partial/Missing | Native/Config/Extension/Gap | SBOM, signature, deploy gate | Delivery owner |
| Observability/operations | Must/Should/Could | Existing/Partial/Missing | Native/Config/Extension/Gap | Trace, SLO, runbook | Operations owner |
| Cost/capacity | Must/Should/Could | Existing/Partial/Missing | Native/Config/Extension/Gap | Load test, TCO model | Platform owner |
| Portability/exit | Must/Should/Could | Existing/Partial/Missing | Native/Config/Extension/Gap | Export and migration exercise | Architecture owner |

Scorecard cần được điền bằng kết quả đánh giá thực tế. “Native” chỉ có ý nghĩa khi capability đáp ứng nhu cầu và được kiểm chứng; một checkbox trong tài liệu vendor chưa phải bằng chứng hoàn tất.

## 29. Checklist trước khi phê duyệt lựa chọn

- Các developer journey ưu tiên và outcome đã được xác định.
- Capability map đã được thống nhất với platform, security, operations và application team.
- Portal được đánh giá như lớp UX, không đại diện cho toàn bộ IDP.
- Service catalog, template, workflow, API và provisioning đã có owner.
- Security, identity, policy, secrets và audit đã được kiểm chứng.
- Runtime, delivery và observability tích hợp với hệ thống hiện có.
- PoC đã chạy các hành trình đầu-cuối trong sandbox.
- Failure mode, retry, partial completion và cleanup đã được thử.
- TCO bao gồm license, integration, operations, upgrade và exit cost.
- API, data ownership, portability và lock-in đã được xem xét.
- Support model, SLO, runbook và escalation đã có.
- Gap có effort, owner, priority và roadmap.
- Success metrics sau triển khai được định nghĩa trước.

Phân biệt chọn portal với hoàn thiện các khả năng của IDP giúp tổ chức đầu tư đúng vào kết quả developer cần đạt. Portal cung cấp điểm tương tác, còn giá trị của IDP đến từ catalog, template, API, workflow, provisioning, delivery, security và operating model phối hợp thành các hành trình đáng tin cậy. Khi lựa chọn dựa trên capability map, fit-gap evidence, PoC đầu-cuối và TCO thực tế, tổ chức có thể chọn một giải pháp đơn lẻ hoặc kết hợp nhiều thành phần mà vẫn giữ được ownership, khả năng mở rộng và trải nghiệm nhất quán.
