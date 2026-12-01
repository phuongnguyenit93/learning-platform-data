# Xác định ranh giới với hướng dẫn triển khai chuyên sâu từng công cụ

## Tài liệu lựa chọn giải pháp cần giúp ra quyết định, không phải thay thế tài liệu triển khai

Khi xây dựng Internal Developer Platform (IDP), đội Platform phải lựa chọn nhiều thành phần: service catalog, developer portal, template engine, workflow orchestrator, policy engine, secrets integration, CI/CD, observability, resource provisioning và runtime platform. Mỗi thành phần có nhiều sản phẩm, framework và cách tích hợp. Người đọc cần hiểu vấn đề cần giải quyết, các phương án phù hợp, tiêu chí đánh giá, trade-off và lý do chọn một hướng đi.

Sau khi quyết định, họ lại cần những hướng dẫn khác: cài đặt công cụ, cấu hình identity provider, tạo connector, viết policy, triển khai chart, thiết lập database, vận hành cluster hoặc xử lý lỗi cụ thể. Đây là nội dung triển khai chuyên sâu theo từng công cụ.

Xác định ranh giới giữa hai loại tài liệu giúp tránh một tài liệu lựa chọn giải pháp trở thành bản sao dài và nhanh lỗi thời của tài liệu sản phẩm. Tài liệu lựa chọn cần giải thích tại sao một giải pháp phù hợp với bối cảnh IDP và quyết định nào đã được đưa ra. Hướng dẫn triển khai cần giải thích cách thực hiện quyết định đó với phiên bản, cấu hình và môi trường cụ thể.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, hai lớp tài liệu phải liên kết với nhau. Người đọc bắt đầu từ nhu cầu và quyết định kiến trúc, sau đó đi tới hướng dẫn triển khai phù hợp. Khi công cụ thay đổi phiên bản, hướng dẫn triển khai có thể được cập nhật độc lập; quyết định lựa chọn vẫn giữ giá trị lịch sử nếu bối cảnh và rationale không thay đổi.

Một ranh giới rõ cần trả lời:

- Tài liệu này đang giúp người đọc chọn giải pháp hay thực hiện một thao tác?
- Phần nào là yêu cầu và tiêu chí dùng chung, phần nào phụ thuộc sản phẩm/phiên bản?
- Cần ghi lại rationale và trade-off ở đâu?
- Khi đã chọn công cụ, người đọc cần theo liên kết nào để cài đặt và vận hành?
- Thông tin nào cần được lưu để đánh giá lại khi yêu cầu hoặc sản phẩm thay đổi?
- Làm sao tránh hai tài liệu mô tả cùng một cấu hình nhưng nhanh chóng không đồng bộ?

## Phân biệt solution selection với implementation guide

### Hai câu hỏi khác nhau

Tài liệu lựa chọn giải pháp (solution selection) trả lời:

- Vấn đề hoặc năng lực nào cần được giải quyết?
- Ai là người dùng và use case nào nằm trong phạm vi?
- Các yêu cầu bắt buộc và tiêu chí ưu tiên là gì?
- Những phương án nào đã được xem xét?
- Phương án nào đáp ứng tốt nhất bối cảnh và vì sao?
- Trade-off, rủi ro và chi phí sở hữu là gì?
- Quyết định có điều kiện hoặc giả định nào?
- Khi nào cần đánh giá lại?

Hướng dẫn triển khai (implementation guide) trả lời:

- Cần chuẩn bị tài khoản, quyền và dependency nào?
- Cài đặt hoặc deploy thành phần ra sao?
- Cấu hình endpoint, identity, storage và network thế nào?
- Những file, tham số hoặc resource nào cần tạo?
- Làm thế nào kiểm tra cấu hình hoạt động?
- Nâng cấp, backup, rollback và troubleshooting thế nào?

Một câu hỏi có thể xuất hiện ở cả hai loại tài liệu nhưng độ sâu khác nhau. Ví dụ, solution selection có thể yêu cầu công cụ hỗ trợ OIDC, RBAC và audit. Implementation guide mô tả cách cấu hình OIDC client, claim mapping và role binding trên sản phẩm đã chọn.

### Phạm vi nội dung nên có

| Nội dung | Solution selection | Implementation guide |
|---|---|---|
| Problem statement và use case | Trọng tâm | Tóm tắt khi cần |
| Functional/non-functional requirements | Trọng tâm | Dùng làm điều kiện cấu hình |
| Danh sách phương án | Trọng tâm | Không cần |
| Evaluation criteria và scoring | Trọng tâm | Không cần |
| Trade-off và rationale | Trọng tâm | Tham chiếu quyết định |
| Architecture boundary | Mức khái niệm và quan hệ | Sơ đồ triển khai chi tiết |
| Product-specific installation | Chỉ nêu hệ quả và liên kết | Trọng tâm |
| File cấu hình và command | Chỉ dùng snippet minh họa khi cần | Trọng tâm |
| Version compatibility | Nêu ràng buộc và version được đánh giá | Hướng dẫn từng version |
| Backup/restore procedure | Nêu yêu cầu và năng lực cần có | Các bước cụ thể |
| Troubleshooting | Nêu rủi ro và failure mode quan trọng | Triệu chứng, lệnh và cách khắc phục |
| Ownership và review trigger | Trọng tâm | Owner vận hành theo thành phần |

Solution selection không cần lặp lại mọi bước cài đặt. Implementation guide cũng không nên tự tạo một quyết định kiến trúc mới nếu quyết định đó đã được ghi ở nơi khác.

### Một tài liệu có thể chứa ví dụ kỹ thuật ngắn

Không phải mọi code block hoặc cấu hình đều thuộc implementation guide. Solution selection có thể dùng snippet ngắn để minh họa contract, dữ liệu cần trao đổi hoặc một khác biệt có ảnh hưởng tới lựa chọn.

Ví dụ, có thể minh họa một service catalog record cần có service ID, owner và lifecycle. Không cần đưa toàn bộ manifest cài catalog, database migration và ingress configuration vào tài liệu lựa chọn.

Quy tắc thực tế:

- Giữ ví dụ nếu nó giúp so sánh hoặc chứng minh một tiêu chí.
- Đưa chi tiết cài đặt có thể chạy vào implementation guide.
- Đưa danh sách tham số đầy đủ vào reference.
- Đưa thao tác khôi phục và phản ứng sự cố vào runbook.
- Liên kết tới nguồn chuẩn thay vì sao chép một đoạn dài.

## Xác định người đọc và quyết định cần hỗ trợ

### Persona của tài liệu lựa chọn

| Persona | Câu hỏi chính | Mức chi tiết phù hợp |
|---|---|---|
| Platform architect | Giải pháp phù hợp kiến trúc và failure boundary nào? | Integration model, extensibility, security, operability |
| Platform product owner | Giải pháp giải quyết nhu cầu người dùng nào? | Capability fit, adoption, UX, roadmap và cost |
| Engineering lead | Team sẽ phải thay đổi workflow gì? | Developer journey, compatibility, migration impact |
| Security/Compliance | Quyền, dữ liệu và audit được bảo vệ ra sao? | Trust boundary, control coverage, evidence và risk |
| SRE/Operations | Có thể vận hành và phục hồi được không? | SLO, failure modes, support model, DR và ownership |
| Procurement/Finance | Chi phí và điều khoản nào cần đánh giá? | TCO, licensing, commitment, support và exit cost |

Một tài liệu có thể phục vụ nhiều persona nhưng cần xác định người ra quyết định và người chịu trách nhiệm triển khai. Nếu không, danh sách tiêu chí có thể dài mà không ai biết ai có quyền chốt.

### Bắt đầu bằng decision statement

Trước khi nghiên cứu sản phẩm, viết một câu mô tả quyết định cần đưa ra:

> Chọn cách cung cấp service catalog cho các team phát triển để đăng ký ownership, dependency và lifecycle, tích hợp với Portal hiện có và có thể vận hành trong mô hình Platform team hiện tại.

Decision statement giúp giữ phạm vi. Nếu câu hỏi là chọn catalog capability, tài liệu không nên biến thành hướng dẫn triển khai toàn bộ developer portal, Kubernetes hoặc CI/CD.

### Tách vấn đề khỏi giải pháp được yêu cầu trước

Requester có thể nói “chúng ta cần cài công cụ X”. Trước khi đánh giá, cần hiểu vấn đề đằng sau:

- Họ thiếu capability nào?
- Quy trình hiện tại đang chậm hoặc rủi ro ở đâu?
- Ai bị ảnh hưởng và tần suất?
- Có giải pháp hiện tại nào đã được cấu hình nhưng chưa sử dụng đúng?
- Có thể cải thiện quy trình hoặc mở rộng hệ thống hiện tại không?

Nếu chấp nhận tên sản phẩm như một yêu cầu đã cố định, quá trình selection có thể chỉ còn là hợp thức hóa một lựa chọn có sẵn.

## Thiết lập yêu cầu và tiêu chí đánh giá

### Phân loại yêu cầu

Yêu cầu nên được chia thành:

- Functional: capability và workflow cần hỗ trợ.
- Non-functional: latency, availability, scale, reliability và performance.
- Security/compliance: authentication, authorization, audit, data handling và isolation.
- Integration: API, event, identity, source control, CI/CD và observability.
- Operational: backup, upgrade, support, monitoring và recovery.
- Developer experience: discoverability, self-service, error clarity và accessibility.
- Financial: license, infrastructure, support, maintenance và exit cost.
- Strategic: portability, extensibility, roadmap và vendor dependency.

Yêu cầu cần mô tả outcome có thể kiểm tra. “Dễ dùng” chưa đủ cụ thể; có thể chuyển thành “developer mới có thể hoàn tất quickstart mà không cần quyền admin và không cần ticket thủ công”.

### Must-have, should-have và nice-to-have

Không nên cho mọi tiêu chí trọng số ngang nhau. Có thể chia:

- Must-have: điều kiện loại trừ nếu không đáp ứng.
- Should-have: năng lực quan trọng, có thể chấp nhận workaround với chi phí rõ.
- Nice-to-have: lợi ích bổ sung, không quyết định lựa chọn.

Ví dụ, OIDC, audit và tenant isolation có thể là must-have. Plugin ecosystem có thể là should-have. Một giao diện tùy biến sâu có thể là nice-to-have nếu không liên quan trực tiếp tới use case.

Must-have nên được đánh giá theo pass/fail trước khi chấm điểm tổng. Một sản phẩm có điểm UX cao không thể bù cho việc không đáp ứng yêu cầu bảo mật bắt buộc.

### Tiêu chí cần có cách kiểm chứng

Mỗi tiêu chí nên ghi:

- Mô tả và lý do.
- Mức quan trọng.
- Phương pháp kiểm chứng.
- Bằng chứng được chấp nhận.
- Người đánh giá.
- Kết quả và ghi chú.

Ví dụ:

| Tiêu chí | Cách kiểm chứng | Bằng chứng |
|---|---|---|
| OIDC integration | Thử đăng nhập với identity provider và claim mẫu | Test result và flow diagram |
| RBAC | Kiểm tra quyền theo team/tenant và negative cases | Authorization test |
| Audit | Thực hiện thay đổi và truy vấn lịch sử actor/action | Audit event sample |
| API extensibility | Kiểm tra contract và khả năng tích hợp use case đại diện | API schema, POC |
| Backup/restore | Thực hiện restore trong môi trường thử nghiệm | Recovery report |
| Upgrade path | Nâng từ version được hỗ trợ sang version mục tiêu | Upgrade test notes |

Không nên đánh dấu “supported” chỉ vì tính năng xuất hiện trên trang marketing. Cần phân biệt native support, plugin, custom integration và workaround.

### Đánh giá theo bối cảnh, không theo danh sách tính năng chung

Một công cụ có hàng trăm tính năng không có nghĩa phù hợp hơn. Cần xem:

- Quy mô service, team và tenant hiện tại.
- Số lượng request và workflow dự kiến.
- Kỹ năng vận hành của Platform team.
- Các hệ thống đã có và chi phí thay thế.
- Trust boundary và data residency.
- Mức độ tùy biến cần thiết.
- Khả năng tự host hoặc dùng managed service.
- Năng lực hỗ trợ trong giờ làm việc và ngoài giờ.

Tiêu chí chỉ có ý nghĩa khi gắn với use case và bối cảnh thực tế.

## Lựa chọn giữa build, buy, extend và integrate

### Build

Build phù hợp khi capability có yêu cầu đặc thù tạo ra lợi thế hoặc không có giải pháp sẵn đáp ứng yêu cầu quan trọng. Cần tính:

- Thời gian phát triển ban đầu.
- Chi phí bảo trì và nâng cấp.
- On-call và incident ownership.
- Security patch và dependency management.
- Documentation và onboarding.
- Bus factor và khả năng bàn giao.
- Chi phí cơ hội so với roadmap khác.

Tự xây một capability nhỏ có thể nhanh lúc đầu nhưng trở thành sản phẩm dài hạn. Cần có owner và lifecycle plan ngay từ quyết định.

### Buy

Buy phù hợp khi sản phẩm có capability trưởng thành, giảm thời gian triển khai hoặc cung cấp support mà tổ chức khó tự xây. Cần xem:

- License và pricing model.
- Support tier và SLA.
- Data processing và contractual terms.
- Integration limits.
- Vendor roadmap và exit plan.
- Cost khi số user, service hoặc event tăng.

Không nên chỉ so giá license ban đầu. Cần tính tổng chi phí sở hữu trong thời gian dự kiến.

### Extend

Extend một nền tảng hiện có có thể giảm số hệ thống phải vận hành. Tuy nhiên, cần đánh giá plugin API, extension contract, upgrade compatibility và giới hạn customization.

Một plugin nội bộ gắn chặt vào implementation detail có thể bị hỏng khi nền tảng nâng version. Cần ưu tiên extension point được hỗ trợ và có contract rõ.

### Integrate

Integrate nhiều công cụ chuyên biệt có thể đem lại lựa chọn tốt cho từng capability, nhưng tăng chi phí đồng bộ identity, data model, workflow và support. Cần đánh giá end-to-end user journey, không chỉ chất lượng từng sản phẩm riêng.

Ví dụ, service catalog, CI system và observability backend đều có thể tốt riêng nhưng nếu service identity khác nhau hoặc event không liên kết được, developer phải tự chuyển ngữ cảnh và Platform phải duy trì nhiều mapping.

### So sánh tổng thể

| Hướng | Lợi ích | Rủi ro/chi phí cần xem |
|---|---|---|
| Build | Kiểm soát sâu, phù hợp yêu cầu đặc thù | Bảo trì, security, on-call và opportunity cost |
| Buy | Có sẵn capability và vendor support | License, lock-in, contract và roadmap |
| Extend | Tận dụng nền tảng hiện có | Compatibility, plugin lifecycle và upgrade |
| Integrate | Chọn công cụ tốt theo từng domain | Integration complexity, identity/data consistency và support |

Không có hướng nào luôn tốt hơn. Có thể dùng kết hợp: buy một capability, extend Portal hiện có và build một adapter nhỏ để nối catalog với hệ thống nội bộ.

## Đánh giá theo ranh giới kiến trúc IDP

### Experience layer

Khi lựa chọn Portal hoặc developer experience framework, cần xem:

- Task discoverability và navigation.
- Khả năng tích hợp service catalog và template.
- Extension model.
- Accessibility và localization.
- SSO, RBAC và tenant-aware views.
- API và plugin compatibility.
- Khả năng hiển thị operation status và error detail.

Tài liệu selection cần chỉ ra Portal có vai trò gì trong kiến trúc. Hướng dẫn triển khai riêng sẽ mô tả cài đặt frontend, plugin, auth callback và cấu hình deployment.

### Catalog và metadata

Khi chọn catalog solution hoặc data model, cần đánh giá:

- Entity và relationship model.
- Ownership, dependency và lifecycle.
- Schema extensibility và validation.
- Search, discovery và API.
- Import/sync từ source control hoặc cloud inventory.
- Metadata freshness và reconciliation.
- Audit và change history.

Selection cần xác định catalog là source of truth cho trường nào, dữ liệu nào được đồng bộ và hệ thống nào giữ quyền sở hữu. Implementation guide sẽ mô tả connector, schema migration và sync configuration cụ thể.

### Workflow và provisioning

Khi chọn workflow engine hoặc provisioning approach, cần xem:

- Synchronous/asynchronous operation model.
- Retry, idempotency và compensation.
- State persistence và observability.
- Human approval và policy gate.
- Connector ecosystem.
- Rate limiting và concurrency.
- Failure recovery và reconciliation.
- Multi-tenant isolation.

Không nên đánh giá chỉ bằng khả năng chạy một demo thành công. Cần thử cả timeout, duplicate event, worker restart và dependency unavailable.

### Policy, identity và secrets

Các tiêu chí có thể gồm:

- Identity federation và workload identity.
- RBAC/ABAC và policy evaluation.
- Tenant isolation và delegation.
- Secret lifecycle, rotation và audit.
- Policy-as-code, testing và versioning.
- Fail-open/fail-closed behavior.
- Break-glass và emergency access.

Selection phải nêu control nào cần được enforcement ở backend hoặc hệ thống đích. Implementation guide đi vào cấu hình cụ thể và kiểm thử positive/negative authorization.

### Runtime, delivery và observability

Đánh giá runtime và delivery theo:

- Deployment model và portability.
- Resource isolation và quota.
- Progressive delivery, rollback và health verification.
- SLO, logs, metrics, traces và correlation.
- Capacity, cost allocation và failure domains.
- Upgrade, backup và disaster recovery.

Không nên để một lựa chọn runtime quyết định toàn bộ developer workflow nếu có thể giữ abstraction phù hợp. Ngược lại, abstraction không nên che giấu những khác biệt quan trọng về failure mode hoặc chi phí.

## Dùng evaluation matrix mà không tạo ra điểm số giả chính xác

### Trọng số và thang điểm

Có thể chấm từng phương án theo thang 1-5:

- 1: không đáp ứng hoặc cần workaround lớn.
- 2: đáp ứng một phần, chi phí tích hợp cao.
- 3: đáp ứng yêu cầu cơ bản với giới hạn có thể chấp nhận.
- 4: đáp ứng tốt, ít workaround.
- 5: đáp ứng đầy đủ và có bằng chứng phù hợp.

Điểm tổng có thể tính:

    Weighted Score = Sum(Criterion Weight x Option Score)

Trọng số nên được thống nhất trước khi đánh giá sản phẩm để tránh thay đổi tiêu chí nhằm hợp thức hóa lựa chọn đã thích. Must-have vẫn là cổng pass/fail, không được bù bằng điểm số.

### Ví dụ evaluation matrix

Giả sử tổ chức đánh giá ba phương án giả định cho capability service catalog. Điểm dưới đây chỉ minh họa cách dùng ma trận, không phải đánh giá sản phẩm thật.

| Tiêu chí | Trọng số | Phương án A | Phương án B | Phương án C |
|---|---:|---:|---:|---:|
| Metadata model và ownership | 25% | 4 | 5 | 3 |
| API/extensibility | 20% | 4 | 3 | 5 |
| Identity và tenant controls | 20% | 4 | 4 | 3 |
| Developer experience | 15% | 3 | 5 | 4 |
| Operational fit | 10% | 4 | 3 | 2 |
| Total cost of ownership | 10% | 4 | 3 | 4 |

Với các trọng số trên, điểm minh họa:

    A = 3.85
    B = 4.00
    C = 3.55

Phương án A và B có điểm tổng bằng nhau nhưng trade-off khác nhau. A có operational fit tốt hơn; B có metadata model và developer experience cao hơn. Quyết định cuối cần xem must-have, POC evidence, rủi ro và năng lực vận hành, không chọn đơn giản theo điểm cao nhất.

### Ghi độ tin cậy của bằng chứng

Điểm số cần kèm confidence:

- Verified: đã thử nghiệm hoặc kiểm tra contract.
- Documented: có tài liệu chính thức nhưng chưa thử trong bối cảnh nội bộ.
- Assumed: giả định cần xác minh.
- Unknown: chưa có dữ liệu.

Một điểm 5 dựa trên giả định không tương đương điểm 5 được chứng minh qua POC. Có thể lưu evidence link, ngày kiểm tra và người đánh giá.

### Phân tích độ nhạy

Nếu thay đổi trọng số nhỏ làm phương án thắng thay đổi, quyết định nhạy với ưu tiên. Cần làm rõ tiêu chí nào thực sự quan trọng và liệu có thể giảm uncertainty bằng thử nghiệm.

Không cần giả vờ ma trận tạo ra độ chính xác khoa học. Nó là công cụ làm rõ trade-off và ghi lại cách suy nghĩ của nhóm.

## Proof of Concept để xác minh rủi ro quan trọng

### POC phải trả lời câu hỏi cụ thể

POC không nên là một bản cài đặt thu nhỏ không có tiêu chí. Trước khi thử, xác định:

- Giả thuyết cần xác minh.
- Must-have đang chưa rõ.
- Use case đại diện.
- Success criteria.
- Failure criteria.
- Timebox và owner.
- Môi trường, dữ liệu và quyền được phép.
- Cách thu thập evidence.

Ví dụ, POC catalog có thể kiểm tra liệu một service record có thể được đồng bộ từ source control, bổ sung owner từ identity group và hiển thị dependency mà không tạo nguồn dữ liệu ownership thứ hai.

### Chọn kịch bản happy path và failure path

Một POC có thể gồm:

- Tạo service record mới.
- Đồng bộ metadata và ownership.
- Cập nhật dependency.
- Từ chối thao tác của actor không đủ quyền.
- Xử lý duplicate event.
- Mất kết nối tới source system.
- Khôi phục sau khi worker restart.
- Export hoặc truy xuất audit history.

Failure path thường bộc lộ giới hạn quan trọng mà demo happy path không cho thấy.

### Không xây production prototype vô thời hạn

POC có thể tạo ra mã hoặc cấu hình tạm thời. Cần xác định:

- Có được phép dùng dữ liệu thật không?
- Ai chịu trách nhiệm credential?
- Resource nào phải cleanup?
- Code có được giữ lại hay bỏ đi?
- Nếu quyết định chọn giải pháp, phần nào cần thiết kế lại?

Không nên biến POC thành production service chỉ vì đã đầu tư nhiều giờ. Trước khi productionize, cần review security, operability, support, backup và ownership.

### Khi nào POC không cần thiết

Nếu tiêu chí đã được xác minh bằng contract, reference architecture hoặc kinh nghiệm vận hành có liên quan, có thể không cần POC riêng. Thử nghiệm có chi phí và cũng tiêu tốn capacity. Nên thử những điều có thể làm thay đổi quyết định, không thử mọi tính năng.

## Ghi lại quyết định bằng ADR

### Decision record cần lưu điều gì

Architecture Decision Record (ADR) ghi lại:

- Title và trạng thái quyết định.
- Context và problem statement.
- Decision drivers và constraints.
- Options considered.
- Decision và rationale.
- Consequences, trade-off và risks.
- Assumptions và unresolved questions.
- Evidence/POC references.
- Owner và ngày review.

ADR nên ngắn vừa đủ để người đọc hiểu vì sao lựa chọn được đưa ra. Danh sách cài đặt không thuộc phần rationale; liên kết tới implementation guide để giữ ranh giới.

### Ví dụ ADR ngắn

~~~markdown
# ADR-024: Chọn mô hình catalog làm nguồn ownership

Status: Accepted

## Context
Portal cần hiển thị service owner và dependency nhất quán cho nhiều team.

## Decision
Catalog giữ service identity, lifecycle và dependency metadata.
Identity provider tiếp tục là nguồn membership và group identity.

## Consequences
- Portal và provisioning workflow đọc ownership từ catalog.
- Membership được đồng bộ từ identity provider.
- Cần reconciliation khi sync bị trễ.
- Hướng dẫn connector và schema mapping được quản lý riêng.

## Review trigger
Đánh giá lại khi catalog không đáp ứng scale, audit hoặc tenant isolation.
~~~

Ví dụ này minh họa cấu trúc, không phải quyết định kiến trúc bắt buộc cho mọi tổ chức. Phần cài connector, mapping claim và schema sync sẽ nằm trong implementation guide tương ứng.

### Ghi nhận quyết định bị từ chối

Một quyết định tốt cũng lưu lý do loại phương án:

- Không đáp ứng must-have.
- TCO vượt ngân sách hoặc khả năng vận hành.
- Thiếu API/extension contract cần thiết.
- Không đáp ứng data residency hoặc audit.
- Tạo coupling quá lớn.
- Rủi ro upgrade hoặc support không chấp nhận được.

Ghi lý do loại giúp tổ chức không lặp lại cùng một cuộc đánh giá khi người hoặc ưu tiên thay đổi.

## Liên kết từ quyết định tới tài liệu triển khai

### Tạo chuỗi tài liệu có thể điều hướng

Một chuỗi hợp lý:

1. Problem statement và solution selection.
2. Architecture decision/ADR.
3. Reference architecture và integration contract.
4. Product-specific implementation guide.
5. Operational runbook.
6. Troubleshooting và upgrade guide.

Người đọc cần biết đang ở lớp nào và bước tiếp theo là gì. Solution selection nên có mục “Implementation entry points” với liên kết tới tài liệu cài đặt chính thức hoặc hướng dẫn nội bộ đã được kiểm chứng.

### Link tới nguồn chuẩn

Với hướng dẫn theo sản phẩm:

- Ưu tiên tài liệu chính thức theo đúng phiên bản được triển khai.
- Link tới trang cài đặt, cấu hình, upgrade và security hardening liên quan.
- Nêu version đã đánh giá và version đang chạy.
- Nếu tài liệu vendor không phản ánh cấu hình nội bộ, duy trì một implementation guide nội bộ.
- Không sao chép toàn bộ nội dung vendor vào tài liệu lựa chọn.

Link cần trỏ tới trang cụ thể, không chỉ homepage. Nếu tài liệu có version selector, chọn đúng version và ghi ngày kiểm tra.

### Implementation guide cần tham chiếu quyết định

Hướng dẫn triển khai nên ghi:

- ADR hoặc solution decision liên quan.
- Phạm vi áp dụng.
- Version được hỗ trợ.
- Prerequisites và owner.
- Các policy/architecture constraints phải giữ.
- Cách xác minh sau triển khai.
- Runbook và escalation.

Điều này giúp người triển khai biết vì sao một số cấu hình bắt buộc tồn tại. Nếu implementation guide đưa ra lựa chọn khác với ADR, cần mở review quyết định thay vì âm thầm thay đổi.

### Tránh sao chép cấu hình giữa nhiều trang

Nếu nhiều tài liệu cùng mô tả một endpoint, claim mapping hoặc version matrix, hãy tạo một reference chuẩn và liên kết tới nó. Bản sao dễ bị lệch khi có release mới.

Có thể sinh reference từ OpenAPI, schema hoặc configuration source nếu pipeline đủ tin cậy. Phần giải thích và rationale vẫn cần người chịu trách nhiệm.

## Quản lý version và vòng đời quyết định

### Quyết định và hướng dẫn có nhịp thay đổi khác nhau

Solution decision có thể tồn tại nhiều năm nếu context không đổi. Implementation guide có thể thay đổi theo mỗi minor release hoặc patch. Không nên cập nhật ngày quyết định mỗi khi sửa lệnh cài đặt.

Nên lưu riêng:

- Decision ID và decision date.
- Product/tool version evaluated.
- Version currently deployed.
- Version supported by implementation guide.
- Review date và review trigger.
- Status: proposed, accepted, superseded hoặc deprecated.

### Khi nào cần đánh giá lại

Review trigger có thể gồm:

- Use case hoặc quy mô thay đổi đáng kể.
- Sản phẩm mất hỗ trợ hoặc thay đổi licensing.
- Security vulnerability hoặc compliance requirement mới.
- TCO tăng vượt ngưỡng.
- Vendor thay đổi roadmap/API/extension model.
- Platform architecture chuyển đổi.
- Adoption hoặc reliability không đạt giả thuyết.
- Một phương án trước đây bị loại đã có capability mới.

Không cần mở lại selection chỉ vì có phiên bản mới. Cần xác định thay đổi có ảnh hưởng tới decision driver hay không.

### Deprecation và migration

Khi thay giải pháp:

- Ghi decision mới và liên kết decision cũ.
- Nêu lý do thay thế.
- Xác định service/tenant bị ảnh hưởng.
- Định nghĩa migration path và compatibility window.
- Cung cấp implementation guide cho phương án mới.
- Giữ runbook trong giai đoạn coexistence.
- Xác định ngày ngừng hỗ trợ và owner.

Không xóa tài liệu cũ khi còn workload phụ thuộc. Đánh dấu deprecated và chỉ rõ phương án thay thế.

## Ví dụ xuyên suốt: chọn cách cung cấp service catalog

Đội Platform cần một service catalog để developer tìm service, xem owner, dependency và lifecycle. Hiện thông tin phân tán giữa repository, spreadsheet và cloud tags. Portal hiện tại có thể mở rộng nhưng chưa có catalog model thống nhất.

**1. Decision statement:** Chọn cách cung cấp catalog cho nhiều team, tích hợp với Portal và source control, có API để workflow provisioning đọc ownership, có audit và có khả năng reconciliation.

**2. Requirements:** Must-have gồm service ID ổn định, owner, tenant boundary, audit và API. Should-have gồm dependency graph, search và plugin extension. Nice-to-have gồm UI customization sâu.

**3. Options:** Extend Portal hiện có bằng catalog module; adopt một catalog product chuyên biệt; hoặc build service catalog API nội bộ. Cả ba phương án được đánh giá theo cùng use case.

**4. Evaluation:** Nhóm so sánh metadata model, API, identity integration, operational fit, migration effort, TCO và vendor dependency. Các tiêu chí security bắt buộc được kiểm tra pass/fail trước scoring.

**5. POC:** Tạo một service record, đồng bộ owner từ source control, liên kết dependency, kiểm tra quyền cập nhật và mô phỏng event đến trễ. POC cũng kiểm tra export dữ liệu để đánh giá exit path.

**6. Decision:** Nhóm chọn phương án đáp ứng must-have với chi phí vận hành phù hợp nhất. ADR ghi rõ lý do, trade-off, assumption và điều kiện review.

**7. Handoff:** Solution selection liên kết tới reference architecture, catalog schema reference, connector implementation guide, sync runbook và troubleshooting. Tài liệu lựa chọn không chứa từng bước cài database hoặc cấu hình connector.

**8. Review:** Sau một giai đoạn adoption, Platform đánh giá tỷ lệ service có owner hợp lệ, metadata freshness, API reliability và chi phí vận hành. Nếu decision driver thay đổi, mở selection review.

~~~mermaid
flowchart TD
    A[Define problem and decision statement] --> B[Set requirements and must-have gates]
    B --> C[Identify build, buy, extend and integrate options]
    C --> D[Evaluate against shared criteria]
    D --> E[Run targeted POC for uncertain risks]
    E --> F[Record decision and trade-offs in ADR]
    F --> G[Link reference architecture and implementation guides]
    G --> H[Operate and collect evidence]
    H --> I{Decision drivers changed?}
    I -->|No| H
    I -->|Yes| A
~~~

Ví dụ cho thấy selection và implementation là hai phần của cùng một vòng đời. Quyết định định hướng triển khai; dữ liệu vận hành về sau có thể tạo lý do để xem xét lại quyết định.

## Mẫu cấu trúc cho tài liệu lựa chọn giải pháp

Một tài liệu solution selection có thể dùng cấu trúc:

1. **Decision statement:** cần chọn điều gì và vì sao lúc này?
2. **Context:** hiện trạng, người dùng, use case và constraints.
3. **Scope:** phần nằm trong và ngoài quyết định.
4. **Requirements:** must-have, should-have, nice-to-have.
5. **Options:** build, buy, extend, integrate và các phương án cụ thể.
6. **Evaluation method:** criteria, weight, evidence và POC.
7. **Comparison:** fit, gaps, TCO, risk và operational impact.
8. **Decision:** phương án được chọn và rationale.
9. **Consequences:** trade-off, migration và residual risk.
10. **Implementation entry points:** architecture, guide, reference và runbook.
11. **Ownership and review:** decision owner, date và review trigger.

Phần scope cần nói rõ nội dung nào thuộc tài liệu triển khai chuyên sâu. Điều này giúp reviewer biết tài liệu lựa chọn đã hoàn thành dù chưa chứa mọi lệnh cấu hình.

## Mẫu cấu trúc cho implementation guide được liên kết

Một implementation guide tương ứng có thể gồm:

1. Mục tiêu và phạm vi triển khai.
2. Decision/ADR liên quan.
3. Tool/product version và compatibility.
4. Prerequisites, access và dependency.
5. Architecture/deployment topology.
6. Cài đặt và cấu hình theo từng bước.
7. Security hardening và policy.
8. Integration và data mapping.
9. Validation/test và expected result.
10. Upgrade, rollback và recovery.
11. Monitoring, alert và runbook.
12. Troubleshooting, owner và support path.

Guide cần được kiểm tra với phiên bản thực tế. Nếu chỉ là ghi chú POC, phải ghi rõ không dùng cho production.

## Những sai lầm thường gặp

- **Nhồi toàn bộ lệnh cài đặt vào solution selection**: tài liệu dài và nhanh lỗi thời. Hãy chuyển các bước chạy được sang implementation guide.
- **Chỉ nêu tên sản phẩm được chọn**: người đọc không hiểu rationale. Hãy ghi requirements, options, evidence và trade-off.
- **Đánh giá theo danh sách tính năng marketing**: không phản ánh bối cảnh nội bộ. Hãy dùng use case và cách kiểm chứng.
- **Để scoring quyết định tự động**: điểm số có thể che giấu must-have failure và uncertainty. Hãy dùng gate, evidence và judgment.
- **Không ghi phương án bị loại**: lần đánh giá sau lặp lại công việc. Hãy lưu lý do loại và điều kiện có thể xem xét lại.
- **POC không có success criteria**: thử nghiệm kéo dài và không chốt được. Hãy timebox và xác định câu hỏi cần trả lời.
- **Biến POC thành production không review**: bỏ qua security, support và lifecycle. Hãy productionize theo quy trình riêng.
- **Copy tài liệu vendor vào nội dung nội bộ**: tạo bản sao khó đồng bộ. Hãy link nguồn chuẩn và bổ sung delta nội bộ.
- **Không ghi version đã đánh giá**: không biết kết luận áp dụng cho release nào. Hãy lưu evaluated/current/supported version.
- **Implementation guide tự thay đổi kiến trúc**: tài liệu mâu thuẫn với ADR. Hãy tham chiếu và mở review khi decision driver đổi.
- **Một cấu hình xuất hiện ở nhiều trang**: các bản sao nhanh lệch nhau. Hãy tạo reference chuẩn và liên kết.
- **Không có review trigger**: quyết định cũ tồn tại dù context đã đổi. Hãy định nghĩa sự kiện cần đánh giá lại.
- **Xóa hướng dẫn cũ ngay khi thay công cụ**: workload chưa migrate bị mất đường vận hành. Hãy deprecate và giữ migration window.
- **Không phân biệt selection với runbook**: người ra quyết định và người trực vận hành không tìm được thông tin phù hợp. Hãy tách lớp tài liệu và liên kết rõ.

## Checklist xác định ranh giới với hướng dẫn triển khai chuyên sâu từng công cụ

- [ ] Decision statement nêu rõ vấn đề và lựa chọn cần đưa ra.
- [ ] Xác định persona, decision owner và người chịu trách nhiệm triển khai.
- [ ] Scope ghi rõ nội dung nằm trong và ngoài tài liệu selection.
- [ ] Requirements được chia functional, non-functional, security, integration, operational, DX và financial.
- [ ] Must-have được kiểm tra pass/fail trước scoring.
- [ ] Criteria có cách kiểm chứng và evidence.
- [ ] Đã xem xét build, buy, extend và integrate.
- [ ] Evaluation phản ánh bối cảnh, kỹ năng và hệ thống hiện có.
- [ ] TCO bao gồm license, infrastructure, maintenance, support và exit cost.
- [ ] POC có hypothesis, success/failure criteria, timebox và owner.
- [ ] Có failure-path test cho rủi ro quan trọng.
- [ ] ADR ghi decision, rationale, trade-off, consequence và review trigger.
- [ ] Phương án bị loại và lý do được lưu.
- [ ] Solution selection không lặp lại installation/configuration tutorial.
- [ ] Implementation guide tham chiếu ADR và ghi version tương thích.
- [ ] Reference chuẩn được dùng thay cho cấu hình sao chép nhiều nơi.
- [ ] Link tới tài liệu sản phẩm đúng version và trang cụ thể.
- [ ] Có runbook, upgrade, rollback và troubleshooting riêng.
- [ ] Ownership và review cadence của từng lớp tài liệu rõ ràng.
- [ ] Deprecation/migration path tồn tại khi thay giải pháp.
- [ ] Evidence vận hành được dùng để xem xét lại quyết định khi decision driver thay đổi.

Xác định ranh giới với hướng dẫn triển khai chuyên sâu từng công cụ giúp tài liệu lựa chọn giải pháp tập trung vào quyết định, bằng chứng và trade-off. Khi ADR, reference architecture và implementation guide được liên kết nhưng có trách nhiệm riêng, tổ chức có thể giữ rationale lâu dài, cập nhật hướng dẫn theo phiên bản công cụ và giúp mỗi người đọc tìm đúng mức thông tin cho công việc của mình.
