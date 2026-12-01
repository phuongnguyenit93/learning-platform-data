# So sánh tự xây, dùng sản phẩm có sẵn và kết hợp nhiều thành phần

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi xây dựng IDP, tổ chức phải quyết định phần nào nên tự phát triển, phần nào nên mua hoặc dùng sản phẩm có sẵn, và phần nào nên kết hợp nhiều thành phần. Quyết định này ảnh hưởng trực tiếp đến thời gian đưa platform vào sử dụng, chi phí vòng đời, trải nghiệm developer, khả năng tích hợp và trách nhiệm vận hành lâu dài.

Không có một lựa chọn phù hợp cho mọi capability. Tự xây có thể tạo trải nghiệm phù hợp với quy trình riêng và giữ quyền kiểm soát, nhưng cần đầu tư đội ngũ phát triển, bảo trì và hỗ trợ. Dùng sản phẩm có sẵn giúp rút ngắn thời gian triển khai và tận dụng năng lực đã được nhà cung cấp xây dựng, nhưng có thể giới hạn khả năng tùy biến, tạo phụ thuộc và phát sinh chi phí license hoặc tích hợp. Mô hình kết hợp cho phép chọn sản phẩm phù hợp cho từng lớp, sau đó kết nối chúng qua API, event, identity và workflow thống nhất.

Lựa chọn tốt bắt đầu từ nhu cầu developer và capability cần cung cấp, sau đó đánh giá tổng chi phí sở hữu (TCO), time-to-value, mức độ khác biệt, rủi ro, khả năng tích hợp, năng lực vận hành và phương án thoát khỏi giải pháp. Mục tiêu là tạo ra một platform có thể được vận hành như sản phẩm nội bộ, không phải tập hợp công cụ rời rạc hoặc một dự án phần mềm không có owner sau khi bàn giao.

## Ba hướng lựa chọn chính

### Tự xây (build)

Tổ chức tự thiết kế, phát triển và vận hành capability. Có thể xây toàn bộ IDP hoặc chỉ xây lớp trải nghiệm, control plane, adapter hay workflow còn thiếu.

Ví dụ:

- Phát triển developer portal và service catalog riêng.
- Xây self-service API để tạo service và cấp môi trường.
- Xây orchestration controller để phối hợp nhiều provider.
- Xây policy workflow hoặc approval logic phù hợp quy trình nội bộ.
- Viết adapter riêng cho hệ thống nội bộ hoặc provider có API đặc thù.

Tự xây phù hợp khi capability là yếu tố tạo khác biệt, quy trình nội bộ có yêu cầu riêng, sản phẩm có sẵn không đáp ứng được integration quan trọng hoặc tổ chức cần kiểm soát sâu về data, policy và roadmap.

### Dùng sản phẩm có sẵn (buy/adopt)

Tổ chức mua license, đăng ký SaaS, dùng managed service hoặc áp dụng một sản phẩm open source đã có. Phạm vi này bao gồm cả phần mềm thương mại và sản phẩm cộng đồng, dù mô hình chi phí, support và trách nhiệm khác nhau.

Ví dụ:

- Dùng developer portal có sẵn và cấu hình catalog/plugin.
- Dùng CI/CD platform hoặc artifact registry managed.
- Dùng identity provider, secrets manager hoặc observability platform hiện có.
- Dùng cloud service catalog hoặc provisioning service của provider.
- Dùng sản phẩm policy engine hoặc vulnerability management.

Buy/adopt phù hợp khi capability phổ biến, thị trường đã có giải pháp trưởng thành, thời gian triển khai quan trọng và yêu cầu của tổ chức nằm trong phạm vi sản phẩm hỗ trợ.

### Kết hợp nhiều thành phần (hybrid/compose)

Tổ chức chọn sản phẩm có sẵn cho các capability phổ biến, tự xây lớp tích hợp và trải nghiệm tạo giá trị riêng. Các thành phần được kết nối bằng contract rõ ràng và có một operating model thống nhất.

Ví dụ:

- Dùng portal/catalog có sẵn nhưng tự xây template và Golden Path.
- Dùng CI/CD, registry và secrets manager hiện tại; tự xây self-service API điều phối chúng.
- Dùng Kubernetes/cloud managed service; tự xây resource model và policy abstraction.
- Dùng observability backend có sẵn; tự chuẩn hóa dashboard, alert và service metadata.
- Dùng identity provider chung; tự xây authorization mapping cho service catalog và workflow.

Hybrid thường là lựa chọn thực tế cho IDP vì nhiều capability nền tảng đã có sản phẩm trưởng thành, trong khi trải nghiệm developer, service model, Golden Path và integration thường phản ánh đặc thù của tổ chức.

## So sánh nhanh build, buy và hybrid

| Tiêu chí | Tự xây | Sản phẩm có sẵn | Kết hợp |
| --- | --- | --- | --- |
| Time-to-value | Thường dài hơn | Thường nhanh nếu fit tốt | Trung bình, phụ thuộc tích hợp |
| Khả năng tùy biến | Cao | Theo extension/config của sản phẩm | Cao ở lớp tổ chức kiểm soát |
| Quyền kiểm soát roadmap | Chủ động | Phụ thuộc vendor/community | Chia theo từng thành phần |
| Chi phí ban đầu | Nhân lực và thời gian xây dựng | License/setup/procurement | License cộng integration |
| Chi phí dài hạn | Bảo trì, nâng cấp, support | Subscription, usage, renewal | Nhiều cost pool và integration |
| Năng lực cần có | Product engineering và domain expertise | Product administration và vendor management | Cả integration engineering và product operations |
| Tích hợp hệ thống riêng | Có thể thiết kế theo nhu cầu | Có thể bị giới hạn bởi API/plugin | Có thể đặt adapter riêng ở lớp tích hợp |
| Vendor lock-in | Phụ thuộc kiến trúc và code nội bộ | Có thể cao theo data/API/workflow | Giảm ở một số lớp nhưng tăng độ phức tạp tích hợp |
| Bảo mật và compliance | Tổ chức tự thiết kế và chứng minh | Dựa một phần vào assurance của vendor | Chia sẻ trách nhiệm, cần kiểm soát boundary |
| Vận hành | Tổ chức chịu trách nhiệm toàn bộ | Vendor vận hành phần dịch vụ theo contract | Nhiều owner và ranh giới cần phối hợp |
| Nâng cấp | Chủ động nhưng phải tự làm | Theo release của vendor | Phải quản lý compatibility giữa các thành phần |
| Khả năng thay thế | Có thể tốt nếu thiết kế modular | Phụ thuộc export/API/contract | Tốt nếu có abstraction và contract test |

Các nhận định trên là xu hướng, không phải quy luật tuyệt đối. Một sản phẩm có sẵn có thể cần triển khai nhiều tháng nếu quy trình nội bộ khác biệt; một capability tự xây có thể rất nhỏ nếu chỉ là adapter mỏng. Cần đánh giá theo từng capability và workload thực tế.

## Bắt đầu từ capability, không bắt đầu từ tên sản phẩm

Một lỗi thường gặp là chọn một portal, framework hoặc vendor trước rồi cố đưa mọi nhu cầu vào sản phẩm đó. Cách tiếp cận tốt hơn là xác định capability developer cần, sau đó tìm cách cung cấp phù hợp.

IDP thường có các capability:

| Capability | Nhu cầu developer | Câu hỏi lựa chọn |
| --- | --- | --- |
| Developer portal | Một điểm vào để tìm và dùng platform | Có cần UI riêng hay portal hiện tại đủ khả năng mở rộng? |
| Service catalog | Tìm owner, dependency, lifecycle và tài liệu | Có thể tích hợp source metadata hiện tại không? |
| Template/scaffolding | Tạo service theo chuẩn | Template engine có sẵn có đáp ứng extension và versioning không? |
| Self-service API | Tạo resource và workflow tự động | Cần orchestration riêng hay dùng workflow engine có sẵn? |
| Resource provisioning | Cấp cloud, cluster, database và namespace | Provider đã có control plane phù hợp chưa? |
| CI/CD | Build, test, scan và deploy | Hệ thống CI/CD hiện tại có đáp ứng Golden Path không? |
| Secrets/identity | Cấp credential và kiểm soát quyền | Có thể dùng identity/secrets platform chung không? |
| Policy/governance | Thực thi guardrail và exception | Policy engine hiện có có tích hợp được không? |
| Observability | Log, metric, trace, alert và dashboard | Dùng backend hiện tại hay cần bổ sung capability? |
| Cost/capacity | Usage, quota, budget và showback | Dữ liệu billing và usage có thể liên kết không? |
| Support/operations | Diagnostics, status, incident và runbook | Có cần workflow hỗ trợ riêng hay tích hợp ticketing? |

Phân rã capability giúp tránh quyết định all-or-nothing. Tổ chức có thể dùng sản phẩm có sẵn cho portal nhưng tự xây resource orchestration, hoặc giữ CI/CD hiện tại và tập trung đầu tư vào catalog, template và developer workflow.

## Khi nào nên tự xây?

Tự xây đáng cân nhắc khi một hoặc nhiều điều kiện sau có bằng chứng rõ:

### Nhu cầu tạo khác biệt

Capability ảnh hưởng trực tiếp đến cách tổ chức phát triển, phát hành hoặc vận hành sản phẩm. Ví dụ, doanh nghiệp có hàng trăm loại service, nhiều provider và policy riêng; cách điều phối resource cùng Golden Path là một phần quan trọng của năng suất nội bộ.

### Quy trình hoặc domain đặc thù

Sản phẩm có sẵn không hỗ trợ workflow quan trọng, mô hình quyền phức tạp, data residency, integration nội bộ hoặc quy trình approval bắt buộc. Nếu phải dùng quá nhiều workaround, chi phí vận hành và độ khó nâng cấp có thể vượt chi phí tự xây.

### Cần kiểm soát sâu

Tổ chức cần kiểm soát data model, API contract, release cadence, security boundary hoặc cách xử lý dữ liệu nhạy cảm. Tự xây có thể cho phép thiết kế phù hợp hơn, nhưng tổ chức phải thực sự có năng lực duy trì mức kiểm soát đó.

### Có năng lực product engineering

Tự xây chỉ hợp lý khi có team chịu trách nhiệm discovery, roadmap, UX, engineering, support, security và on-call. Không nên xem một nhóm triển khai dự án ngắn hạn là đủ để sở hữu một platform capability lâu dài.

### Build cost thấp hơn tổng chi phí lựa chọn khác

So sánh phải tính cả chi phí ban đầu, bảo trì, nâng cấp, support, infrastructure, security review và cơ hội bị mất do triển khai chậm. Không chỉ so số developer cần để viết phiên bản đầu tiên với giá license năm đầu.

### Ví dụ phù hợp để tự xây

- Resource model thống nhất trên nhiều cloud/provider.
- Adapter cho hệ thống nội bộ không có API hoặc connector phù hợp.
- Workflow đặc thù cần phối hợp nhiều hệ thống với policy riêng.
- Developer experience cần tích hợp sâu với service ownership, cost center và lifecycle nội bộ.
- Policy orchestration cần kết hợp dữ liệu từ catalog, identity và risk engine.

Ngay cả khi tự xây capability khác biệt, nên tái sử dụng thư viện, protocol và sản phẩm nền tảng đã trưởng thành cho các phần phổ biến như authentication, database, queue, metrics hoặc artifact storage.

## Khi nào nên dùng sản phẩm có sẵn?

Buy/adopt thường phù hợp khi:

- Capability phổ biến và không tạo khác biệt cạnh tranh đáng kể.
- Sản phẩm đã có tính năng, độ ổn định và ecosystem phù hợp.
- Tổ chức cần time-to-value nhanh.
- Có support, security assurance và release cadence phù hợp.
- Sản phẩm có API, export và integration đủ tốt.
- Tổng chi phí sử dụng thấp hơn chi phí tự phát triển và vận hành.
- Tổ chức có thể chấp nhận giới hạn tùy biến và roadmap của vendor.

### Ví dụ phù hợp để mua hoặc tái sử dụng

- Identity provider và SSO.
- Secrets manager và KMS/HSM.
- Managed database, object storage và message broker.
- CI runner hoặc build service phổ biến.
- Artifact/container registry.
- Observability backend.
- Vulnerability database hoặc scanning engine.
- Ticketing, chat notification và incident management.

Những capability này thường có yêu cầu kỹ thuật phức tạp và cần đầu tư bảo mật, reliability liên tục. Nếu sản phẩm hiện tại đã đáp ứng policy và integration, tự xây lại có thể tạo thêm gánh nặng mà không tăng giá trị cho developer.

### Không nên mua chỉ vì demo hấp dẫn

Demo thường tập trung vào happy path. Trước khi chọn, cần kiểm tra:

- Các use case thực tế và edge case của tổ chức.
- API completeness, rate limit và webhook behavior.
- RBAC, SSO, audit và data retention.
- Export dữ liệu và khả năng rời sản phẩm.
- Multi-tenant isolation và permission boundary.
- Versioning, deprecation và backward compatibility.
- Support response, SLA và incident communication.
- Tổng chi phí theo số user, resource, operation và data volume.
- Khả năng chạy trong network/security architecture hiện tại.

## Khi nào nên kết hợp nhiều thành phần?

Hybrid phù hợp khi capability có phần phổ biến và phần đặc thù:

- Phần phổ biến được cung cấp bởi sản phẩm trưởng thành.
- Phần đặc thù được xây thành adapter, policy, template hoặc workflow.
- Một lớp tích hợp tạo trải nghiệm nhất quán cho developer.
- Data model và contract cho phép thay thế thành phần khi cần.

Ví dụ kiến trúc:

~~~mermaid
flowchart TD
    DEV[Developer] --> PORTAL[Developer portal]
    PORTAL --> CATALOG[Service catalog and Golden Paths]
    CATALOG --> API[Self-service API and orchestration]
    API --> POLICY[Policy and identity layer]
    API --> ADAPTERS[Integration adapters]
    ADAPTERS --> SCM[Existing source control]
    ADAPTERS --> CICD[Existing CI/CD]
    ADAPTERS --> CLOUD[Cloud and Kubernetes services]
    ADAPTERS --> SECRETS[Existing secrets manager]
    ADAPTERS --> OBS[Existing observability]
    API --> META[Platform metadata and audit]
    POLICY --> META
~~~

Trong mô hình này, portal hoặc một số backend có thể là sản phẩm mua sẵn; Golden Path, service metadata, orchestration và adapter có thể do platform team sở hữu. Các hệ thống SCM, CI/CD, secrets, cloud và observability tiếp tục cung cấp capability chuyên môn.

### Hybrid không tự động là lựa chọn tốt nhất

Kết hợp nhiều sản phẩm có thể tạo ra:

- Nhiều identity và permission model khác nhau.
- Data duplication giữa catalog, CI/CD, cloud và ticketing.
- Khó đồng bộ trạng thái khi webhook hoặc API bị lỗi.
- Nhiều contract và compatibility matrix.
- Chi phí license cộng chi phí tích hợp và vận hành.
- Khó điều tra incident do nhiều hệ thống cùng tham gia.

Hybrid cần một lớp tích hợp có ownership rõ, contract test, correlation ID, retry/idempotency và cơ chế reconcile. Nếu không, tổ chức chỉ chuyển sự phức tạp từ một sản phẩm sang nhiều công cụ.

## Khung đánh giá theo tiêu chí

Trước khi so sánh giải pháp, lập danh sách tiêu chí và phân loại thành:

- **Must-have:** thiếu là không thể sử dụng hoặc không đạt policy.
- **Should-have:** rất quan trọng nhưng có workaround chấp nhận được.
- **Could-have:** cải thiện trải nghiệm hoặc hiệu quả.
- **Out of scope:** không cần cho giai đoạn hiện tại.

### Nhóm tiêu chí chức năng

- Hỗ trợ journey developer từ tạo service đến run/retire.
- Service catalog, ownership và dependency mapping.
- Template, scaffolding và Golden Path.
- Self-service API và workflow orchestration.
- Provisioning, deployment và rollback.
- Identity, access, secret và policy integration.
- Observability, cost, quota và support workflow.
- Extension API, plugin và custom adapter.

### Nhóm tiêu chí kỹ thuật

- API/SDK, event/webhook và schema versioning.
- Scalability, availability, latency và recovery.
- Multi-tenancy và isolation.
- Authentication, authorization và audit.
- Data residency, encryption và retention.
- Backup/restore và disaster recovery.
- Upgrade, migration và backward compatibility.
- Observability và troubleshooting.

### Nhóm tiêu chí kinh tế

- License/subscription và usage charge.
- Hạ tầng, network và storage.
- Implementation/integration cost.
- Nhân lực vận hành và nâng cấp.
- Support/maintenance contract.
- Training và change management.
- Chi phí chuyển đổi và exit.
- Chi phí cơ hội do time-to-value.

### Nhóm tiêu chí tổ chức

- Năng lực hiện có và khoảng trống kỹ năng.
- Owner sản phẩm và khả năng on-call.
- Vendor dependency và procurement lead time.
- Compliance/security approval.
- Khả năng quản trị roadmap và ưu tiên.
- Sự phù hợp với operating model hiện tại.

## Tính tổng chi phí sở hữu (TCO)

TCO cần tính theo cùng một khoảng thời gian, thường là 3 đến 5 năm đối với platform capability có vòng đời dài. Khoảng thời gian cụ thể phụ thuộc chu kỳ ngân sách, tốc độ thay đổi công nghệ và độ dài hợp đồng.

Một mô hình đơn giản:

\[
TCO =
C_{\text{implementation}} +
C_{\text{license}} +
C_{\text{infrastructure}} +
C_{\text{integration}} +
C_{\text{operations}} +
C_{\text{upgrade}} +
C_{\text{exit}}
\]

Trong đó:

- Implementation: discovery, procurement, setup, migration và onboarding.
- License: subscription, usage, seat, feature tier hoặc support plan.
- Infrastructure: compute, storage, network, backup và observability.
- Integration: adapter, API gateway, data sync, workflow và testing.
- Operations: support, on-call, administration, security và reliability.
- Upgrade: compatibility work, migration, regression test và training.
- Exit: export, data migration, contract termination và thay thế giải pháp.

### Build cost

Build cost không dừng ở chi phí tạo phiên bản đầu:

- Product discovery và user research.
- Architecture, implementation và UX.
- Security design, threat modeling và compliance.
- Integration và migration.
- Documentation, training và support.
- SRE/on-call và incident response.
- Dependency upgrade, patching và technical debt.
- Product management và roadmap.

### Buy cost

Buy cost có thể gồm:

- License theo seat, tenant, resource hoặc operation.
- Minimum commitment và overage.
- Professional services và implementation partner.
- Connector/plugin hoặc custom extension.
- Data egress, storage và API usage.
- Support tier và premium feature.
- Renewal increase và currency risk.
- Migration/exit fee hoặc chi phí thay thế.

### Hybrid cost

Hybrid có cả license và build cost, đồng thời thêm chi phí integration, compatibility và coordination. Không giả định hybrid luôn rẻ hơn vì chỉ mua một phần sản phẩm.

### Ví dụ TCO minh họa

Giả sử tổ chức đánh giá một capability orchestration trong 3 năm. Các số sau là đơn vị chi phí giả định, không phải báo giá thị trường:

| Khoản mục | Tự xây | Sản phẩm có sẵn | Hybrid |
| --- | ---: | ---: | ---: |
| Implementation ban đầu | 180 | 35 | 90 |
| License 3 năm | 0 | 210 | 105 |
| Infrastructure 3 năm | 45 | 25 | 35 |
| Integration 3 năm | 30 | 25 | 75 |
| Operations/maintenance 3 năm | 210 | 60 | 105 |
| Upgrade/migration 3 năm | 45 | 25 | 40 |
| Exit reserve | 20 | 50 | 30 |
| **TCO 3 năm** | **530** | **430** | **480** |

Trong ví dụ này, sản phẩm có sẵn có TCO thấp nhất, nhưng quyết định cuối cùng còn phụ thuộc capability fit, data control, integration và mức độ khác biệt. Nếu sản phẩm không đáp ứng một must-have, TCO thấp không làm nó trở thành lựa chọn khả thi. Nếu hybrid cần nhiều adapter tùy biến, integration cost có thể tăng cao hơn dự kiến.

### Phân biệt cost và value

TCO là chi phí, không phải giá trị. Giá trị có thể đến từ:

- Giảm lead time từ ý tưởng đến môi trường chạy được.
- Giảm thời gian chờ cấp quyền và tài nguyên.
- Giảm lỗi do cấu hình không nhất quán.
- Tăng tỷ lệ self-service hoàn tất.
- Giảm toil và ticket hỗ trợ.
- Cải thiện security, audit và compliance.
- Giảm thời gian phát hiện và xử lý sự cố.

Có thể ước lượng lợi ích nhưng cần ghi giả định và tránh tính trùng. Ví dụ, nếu lead time giảm từ 5 ngày xuống 1 ngày, không mặc định toàn bộ 4 ngày là tiền tiết kiệm; cần xác định thời gian chờ nào thực sự tạo giá trị và có thể chuyển thành năng suất.

## Weighted scorecard để so sánh phương án

Scorecard giúp làm rõ trade-off và giảm quyết định theo cảm tính. Trước khi chấm điểm, loại các phương án không đạt must-have. Sau đó chấm điểm phần còn lại theo thang thống nhất, ví dụ 1 đến 5:

- 1: không đáp ứng hoặc rủi ro rất cao.
- 2: đáp ứng yếu, cần workaround lớn.
- 3: đáp ứng cơ bản, có hạn chế chấp nhận được.
- 4: đáp ứng tốt, ít workaround.
- 5: đáp ứng đầy đủ và có bằng chứng.

Ví dụ trọng số:

| Tiêu chí | Trọng số |
| --- | ---: |
| Capability fit với developer journey | 20% |
| Integration/API extensibility | 15% |
| Security, compliance và data control | 15% |
| TCO trong 3 năm | 15% |
| Time-to-value | 10% |
| Reliability và support | 10% |
| Vendor/technology lock-in và exit | 10% |
| Năng lực vận hành nội bộ | 5% |
| **Tổng** | **100%** |

Điểm tổng có thể tính:

\[
Score = \sum_{i=1}^{n} w_i \times s_i
\]

Trong đó \(w_i\) là trọng số của tiêu chí \(i\), tổng trọng số bằng 1; \(s_i\) là điểm 1-5. Có thể quy đổi điểm sang thang 100 nếu cần.

### Ví dụ scorecard

| Tiêu chí | Trọng số | Build | Buy | Hybrid |
| --- | ---: | ---: | ---: | ---: |
| Capability fit | 0,20 | 5 | 3 | 4 |
| Integration | 0,15 | 5 | 3 | 4 |
| Security/data control | 0,15 | 4 | 4 | 4 |
| TCO | 0,15 | 2 | 4 | 3 |
| Time-to-value | 0,10 | 2 | 5 | 4 |
| Reliability/support | 0,10 | 3 | 4 | 4 |
| Exit/lock-in | 0,10 | 4 | 2 | 3 |
| Internal operations fit | 0,05 | 3 | 4 | 3 |
| **Điểm có trọng số** | **1,00** | **3,70** | **3,55** | **3,70** |

Điểm số minh họa cho một bối cảnh giả định. Build và hybrid cùng đạt 3,70 nhờ capability fit và integration, trong khi buy đạt 3,55 nhờ time-to-value và TCO tốt hơn nhưng có điểm lock-in thấp. Hybrid cân bằng các yếu tố nhưng có integration overhead. Không nên coi chênh lệch 0,15 điểm là bằng chứng chắc chắn về ưu thế; cần xem sensitivity và bằng chứng cho từng điểm.

### Phân tích độ nhạy

Thay đổi trọng số để kiểm tra kết quả có đảo chiều không:

- Nếu time-to-value tăng trọng số do deadline gấp, buy có thể thắng.
- Nếu integration/data control là yếu tố chiến lược, build hoặc hybrid có thể vượt lên.
- Nếu năng lực on-call nội bộ hạn chế, sản phẩm có support tốt có thể phù hợp hơn.
- Nếu vendor lock-in không thể chấp nhận, phương án phụ thuộc proprietary API cần bị giảm điểm hoặc loại.

Scorecard chỉ hỗ trợ quyết định; không thay thế must-have, risk assessment, PoC và đánh giá của owner.

## Đánh giá khả năng tích hợp và kiến trúc

Với IDP, tích hợp thường quan trọng hơn số lượng tính năng có sẵn. Một sản phẩm có portal đẹp nhưng không kết nối được catalog, identity, CI/CD và provisioning workflow có thể làm trải nghiệm bị đứt đoạn.

Kiểm tra:

- API có đầy đủ capability cần thiết hay chỉ hỗ trợ UI?
- Có event/webhook để đồng bộ trạng thái không?
- Có stable resource ID và correlation ID không?
- Có idempotency, retry, pagination và rate limit rõ ràng không?
- Có schema/API versioning và deprecation policy không?
- Có hỗ trợ SSO, SCIM, RBAC và service identity không?
- Có export dữ liệu và audit event không?
- Có sandbox/test tenant và contract test không?
- Có thể quan sát latency, error và quota của integration không?
- Có cách reconcile khi event bị mất hoặc trạng thái hai bên lệch nhau không?

### Thiết kế contract trước khi chọn connector

Định nghĩa contract nội bộ cho những resource quan trọng, ví dụ Service, Environment, Deployment, SecretReference và ProvisioningOperation. Adapter chuyển đổi contract nội bộ sang API của vendor/provider.

Điều này giúp portal và workflow không phụ thuộc trực tiếp vào schema của một sản phẩm. Tuy nhiên, abstraction cần giữ được capability quan trọng của provider. Nếu model quá chung, developer không thể sử dụng tính năng riêng có giá trị; nếu model quá cụ thể, thay provider trở nên khó.

### Tránh abstraction quá mức

Một interface như createResource(type, config) có thể che giấu khác biệt về lifecycle, permission, networking, backup hoặc consistency. Cần xác định phần nào là common denominator và phần nào được biểu diễn qua extension hoặc provider-specific capability.

Một abstraction tốt:

- Chuẩn hóa identity, ownership, lifecycle và audit.
- Giữ resource ID và provider reference.
- Mô tả trạng thái async, retry và error semantics.
- Có extension point rõ.
- Có versioning và compatibility test.
- Không giả định mọi provider có cùng behavior.

## Đánh giá bảo mật, dữ liệu và compliance

Trước khi chọn sản phẩm, xác định data classification và trust boundary:

- Dữ liệu service catalog và dependency có thể tiết lộ kiến trúc nội bộ.
- Pipeline có thể xử lý source code, artifact và secret reference.
- Platform có quyền tạo/xóa resource và có thể sở hữu credential có phạm vi lớn.
- Audit log có thể chứa actor, resource ID và thông tin vận hành.
- SaaS có thể xử lý metadata hoặc dữ liệu ngoài vùng địa lý được phép.

Checklist bảo mật:

- SSO, MFA và lifecycle identity.
- RBAC/ABAC và tenant isolation.
- Least privilege cho user, service account và adapter.
- Secret storage, rotation và credential federation.
- Encryption in transit/at rest và key ownership.
- Audit log, export và retention.
- Data residency, subprocessors và privacy terms.
- Vulnerability management và patch cadence.
- Secure development/SDLC evidence.
- Backup, restore, incident notification và breach response.
- Compliance evidence phù hợp yêu cầu tổ chức.

Không chuyển toàn bộ trách nhiệm security cho vendor. Vendor có thể chịu trách nhiệm bảo vệ hạ tầng SaaS; tổ chức vẫn chịu trách nhiệm cấu hình tenant, user access, data classification, integration credential và cách sử dụng sản phẩm.

## Đánh giá lock-in và khả năng rời giải pháp

Lock-in có nhiều lớp:

- **Data lock-in:** metadata, catalog, workflow history hoặc audit khó export.
- **API lock-in:** logic phụ thuộc proprietary API hoặc behavior không chuẩn.
- **Workflow lock-in:** business process được mã hóa sâu trong sản phẩm.
- **Identity lock-in:** quyền và role không thể ánh xạ sang hệ thống khác.
- **Skill lock-in:** chỉ một nhóm nhỏ hiểu công nghệ hoặc DSL riêng.
- **Commercial lock-in:** minimum commitment, renewal terms và exit fees.

Đánh giá khả năng exit:

1. Có export đầy đủ dữ liệu và metadata không?
2. Có API/documentation để trích xuất tự động không?
3. Có thể tái tạo workflow/template ở hệ thống khác không?
4. Có thể giữ nguyên artifact, resource ID và audit history không?
5. Có thể chuyển identity/permission mapping không?
6. Thời gian và chi phí chuyển đổi ước tính là bao nhiêu?
7. Contract có quy định data return/deletion và thời hạn không?
8. Có thể chạy song song trong giai đoạn chuyển đổi không?

Exit plan nên được viết trước khi ký hợp đồng hoặc đưa sản phẩm thành dependency critical. Không cần loại mọi proprietary feature; cần hiểu giá trị của feature đó và chi phí nếu phải thay thế.

## Proof of Concept (PoC) và pilot

PoC nên kiểm tra một số journey thực tế, không chỉ demo feature. Một PoC phù hợp có thể chọn:

- Tạo service mới từ template.
- Tạo repository và cấu hình CI.
- Provision development environment.
- Cấp secret reference theo identity.
- Deploy artifact và quan sát trạng thái.
- Xem catalog owner/dependency.
- Xử lý một failure có kiểm soát và rollback.

### Thiết kế PoC

1. Xác định giả thuyết cần kiểm tra.
2. Chọn 2-3 team đại diện cho loại developer khác nhau.
3. Chọn service journey có giá trị và phạm vi rõ.
4. Đặt tiêu chí pass/fail trước khi bắt đầu.
5. Dùng dữ liệu và credential test được cô lập.
6. Đo elapsed time, human effort, success rate và integration errors.
7. Thử failure mode, upgrade và export.
8. Ghi các workaround và custom code cần thiết.
9. Ước lượng TCO/operating effort dựa trên bằng chứng.
10. Tổng kết gap, risk và điều kiện mở rộng.

### Tiêu chí PoC gợi ý

| Nhóm | Câu hỏi kiểm chứng |
| --- | --- |
| Developer journey | Team có tự tạo và deploy service mà không cần thao tác ngoài quy trình không? |
| Integration | API, event và identity có hoạt động theo contract không? |
| Reliability | Workflow xử lý retry, timeout và trạng thái async ra sao? |
| Security | Least privilege, audit và secret handling đạt không? |
| Operations | Có diagnostics, runbook, upgrade và support rõ không? |
| Economics | TCO và cost per journey có hợp lý không? |
| Exit | Có export dữ liệu, template và metadata được không? |

PoC thành công không đồng nghĩa sẵn sàng production. Trước khi mở rộng cần kiểm tra scale, DR, support coverage, security review, data migration và ownership lâu dài.

## Quy trình ra quyết định

Một quy trình lựa chọn có thể gồm:

1. **Discovery:** phỏng vấn developer và platform operator, quan sát journey hiện tại.
2. **Capability map:** chia IDP thành các capability độc lập.
3. **Must-have:** xác định yêu cầu bắt buộc về security, data, integration và operating model.
4. **Longlist:** xác định build, buy, open source và hybrid candidates.
5. **Shortlist:** loại giải pháp không đạt must-have.
6. **TCO/risk analysis:** tính cost 3-5 năm, lock-in, compliance và operational effort.
7. **PoC:** kiểm tra journey, API, failure, export và support.
8. **Scorecard:** chấm điểm bằng chứng theo trọng số đã thống nhất.
9. **Architecture decision:** ghi lựa chọn, lý do, trade-off và alternative đã xem xét.
10. **Pilot:** triển khai cho nhóm nhỏ, đo adoption và support burden.
11. **Scale:** mở rộng khi SLO, ownership, cost và developer feedback đạt.
12. **Review:** đánh giá lại khi nhu cầu, giá, vendor roadmap hoặc technology landscape thay đổi.

~~~mermaid
flowchart TD
    A[Developer needs and current journey] --> B[Capability map]
    B --> C[Must-have constraints]
    C --> D[Build / Buy / Hybrid candidates]
    D --> E[TCO, risk and integration assessment]
    E --> F[PoC with real journeys]
    F --> G{Meets must-haves and evidence?}
    G -->|No| H[Reject or revise scope]
    H --> D
    G -->|Yes| I[Weighted scorecard and ADR]
    I --> J[Pilot with selected teams]
    J --> K{Operational and product outcomes acceptable?}
    K -->|No| L[Fix gaps or reconsider choice]
    L --> D
    K -->|Yes| M[Scale and review]
~~~

## Ví dụ lựa chọn kiến trúc IDP

Một tổ chức có 40 team phát triển, sử dụng Git service, CI/CD, Kubernetes, cloud database, secrets manager và observability platform hiện có. Developer phàn nàn rằng phải mở nhiều portal, tạo ticket để cấp môi trường và tự ghép thông tin service.

Ba phương án được xem xét:

### Phương án A: tự xây toàn bộ

Team xây portal, catalog, orchestration, adapter, policy UI và workflow từ đầu.

Ưu điểm:

- Có thể thiết kế trải nghiệm thống nhất.
- Kiểm soát data model và roadmap.
- Tích hợp sâu với quy trình nội bộ.

Hạn chế:

- Thời gian triển khai dài.
- Phải tự duy trì portal, workflow engine, adapter và security.
- Rủi ro tạo một sản phẩm lớn vượt năng lực đội ngũ.

### Phương án B: mua một nền tảng all-in-one

Tổ chức dùng một sản phẩm cung cấp portal, catalog, template, provisioning và integration.

Ưu điểm:

- Có thể đưa một số journey vào sử dụng nhanh.
- Vendor cung cấp release, support và nhiều connector.
- Giảm lượng code nền tảng phải tự phát triển.

Hạn chế:

- Cần xác minh integration với hệ thống hiện có.
- Data model và workflow có thể không khớp operating model.
- Chi phí license, usage và lock-in cần được kiểm soát.

### Phương án C: hybrid

Tổ chức dùng portal/catalog có sẵn hoặc open source; tự xây service model, Golden Path, self-service API và adapter cho các workflow đặc thù; giữ lại CI/CD, secrets, Kubernetes và observability hiện tại.

Ưu điểm:

- Tận dụng hệ thống đã đầu tư.
- Tập trung engineering vào trải nghiệm developer và integration khác biệt.
- Có thể thay từng thành phần nếu contract được thiết kế tốt.

Hạn chế:

- Phải quản lý nhiều phiên bản và integration.
- Cần owner cho control plane và adapter.
- Cần reconciliation và observability xuyên hệ thống.

Trong bối cảnh này, hybrid có thể là phương án đáng thử vì tổ chức đã có nhiều capability chuyên môn. Tuy nhiên, quyết định cần được xác nhận qua PoC: portal có đọc được catalog hiện tại không, API có thể provision môi trường mà không tạo ticket không, identity mapping có đúng không và team có tự xem được trạng thái deployment không.

## Lộ trình triển khai sau khi lựa chọn

Sau khi quyết định build, buy hoặc hybrid, cần biến lựa chọn thành một sản phẩm vận hành được:

1. Chỉ định product owner và technical owner.
2. Xác định capability scope và service contract.
3. Chốt architecture, trust boundary và data flow.
4. Thiết lập identity, RBAC, audit và secret handling.
5. Xây hoặc cấu hình API/adapter và contract test.
6. Tích hợp service catalog, template và Golden Path.
7. Đưa observability, SLO, support và on-call vào ngay từ đầu.
8. Xây migration, upgrade và deprecation plan.
9. Chốt TCO, cost allocation và license ownership.
10. Pilot với nhóm developer đại diện.
11. Thu feedback, đo self-service success và support effort.
12. Mở rộng theo capability, không mở rộng toàn bộ cùng lúc.
13. Review vendor roadmap, cost và exit readiness định kỳ.

## Các sai lầm khi lựa chọn giải pháp

- **Chọn công cụ trước khi hiểu journey:** mua sản phẩm rồi mới tìm vấn đề để giải quyết.
- **So sánh feature checklist đơn thuần:** bỏ qua integration, support, security và operating cost.
- **Chỉ tính license:** không tính implementation, customization, operations và exit.
- **Chỉ tính build cost ban đầu:** quên maintenance, upgrade, on-call và product management.
- **Cho rằng open source là miễn phí:** bỏ qua hosting, security patch, support và skill cost.
- **Cho rằng hybrid luôn tối ưu:** đánh giá thấp integration và compatibility overhead.
- **Tự xây capability phổ biến:** tạo gánh nặng vận hành mà không tạo khác biệt.
- **Mua all-in-one không kiểm tra export:** bị khóa vào data model và workflow.
- **Abstraction quá mức:** che mất provider capability quan trọng và tạo interface yếu.
- **Không có owner:** sản phẩm được triển khai nhưng không ai chịu trách nhiệm roadmap và reliability.
- **PoC chỉ chạy happy path:** không kiểm tra failure, upgrade, scale và exit.
- **Không có tiêu chí dừng:** pilot kéo dài mà không có quyết định rõ.
- **Không đo outcome:** đánh giá thành công bằng số feature đã cài thay vì journey developer hoàn tất.

## Checklist lựa chọn build, buy hay hybrid

1. Nhu cầu developer và journey cần cải thiện đã được mô tả bằng dữ liệu chưa?
2. Capability đã được phân rã đủ nhỏ để lựa chọn độc lập chưa?
3. Must-have về security, compliance, data và integration đã rõ chưa?
4. Capability nào tạo khác biệt và cần kiểm soát roadmap?
5. Capability nào phổ biến và đã có sản phẩm trưởng thành?
6. Đội ngũ có năng lực product engineering và on-call nếu tự xây không?
7. Sản phẩm có sẵn có API, event, export và versioning phù hợp không?
8. Hybrid có lớp orchestration, adapter và contract ownership rõ không?
9. TCO có tính implementation, license, infrastructure, operations, upgrade và exit không?
10. Cost có cùng thời hạn và giả định giữa các phương án không?
11. Time-to-value và chi phí cơ hội đã được xem xét chưa?
12. Vendor lock-in ở data, API, workflow, identity và commercial terms đã được đánh giá chưa?
13. Có kiểm tra SSO, RBAC, audit, secret, data residency và retention không?
14. Có đánh giá support, SLA, incident communication và product roadmap không?
15. PoC có chạy developer journey thực tế và failure mode không?
16. Có đo self-service completion, human effort, reliability và developer feedback không?
17. Có kiểm tra upgrade, export và exit plan không?
18. Có ghi Architecture Decision Record với trade-off và lý do không?
19. Có product owner, technical owner và operating model sau triển khai không?
20. Có điều kiện pilot, scale, review và dừng rõ ràng không?

## Kết luận

So sánh tự xây, dùng sản phẩm có sẵn và kết hợp nhiều thành phần cần dựa trên capability và journey developer. Tự xây phù hợp với phần tạo khác biệt hoặc yêu cầu đặc thù khi tổ chức có năng lực sở hữu lâu dài. Dùng sản phẩm có sẵn phù hợp với capability phổ biến đã có giải pháp trưởng thành, miễn là sản phẩm đáp ứng security, integration và exit requirement. Hybrid cho phép kết hợp các sản phẩm chuyên môn với lớp trải nghiệm, orchestration và policy do tổ chức kiểm soát, nhưng cần quản lý chặt contract và chi phí tích hợp.

Quyết định nên dựa trên must-have, TCO nhiều năm, time-to-value, security, integration, lock-in, năng lực vận hành và bằng chứng từ PoC. Sau khi lựa chọn, IDP cần có product owner, service boundary, SLO, support và roadmap rõ. Thành công được đo bằng việc developer hoàn thành hành trình an toàn, nhanh và có thể tự vận hành, không chỉ bằng số công cụ hoặc tính năng đã triển khai.
