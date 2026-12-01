# Kiểm tra chi phí tích hợp, nâng cấp, hỗ trợ và phụ thuộc nhà cung cấp

Chọn một giải pháp cho Internal Developer Platform (IDP) không nên chỉ dựa trên giá license hoặc subscription. Một nền tảng có giá mua thấp vẫn có thể tốn kém nếu cần nhiều connector tùy biến, nâng cấp khó, thiếu hỗ trợ khi xảy ra sự cố hoặc phụ thuộc sâu vào API và định dạng độc quyền. Ngược lại, một dịch vụ có phí định kỳ cao hơn có thể giảm thời gian vận hành, rút ngắn thời gian đưa capability mới vào sử dụng và chuyển một phần trách nhiệm hạ tầng cho nhà cung cấp.

Đánh giá giải pháp cần tính tổng chi phí sở hữu (Total Cost of Ownership - TCO) trong suốt vòng đời, bao gồm triển khai ban đầu, tích hợp, vận hành, nâng cấp, hỗ trợ, bảo mật, đào tạo, mở rộng và thoát khỏi giải pháp. Cùng lúc, cần đánh giá rủi ro phụ thuộc nhà cung cấp (vendor dependency), khả năng chuyển đổi dữ liệu, tính di động của workflow và quyền kiểm soát khi hợp đồng kết thúc.

Trong IDP, các thành phần thường được tích hợp gồm service catalog, source control, CI/CD, cloud providers, Kubernetes, identity provider, secrets, observability, incident management, cost management và policy engine. Mỗi kết nối có chi phí phát triển và duy trì riêng. Vì vậy, cần kiểm tra cả chi phí của từng adapter lẫn chi phí vận hành toàn bộ chuỗi tích hợp.

## 1. Phạm vi đánh giá giải pháp

Trước khi so sánh chi phí, xác định giải pháp đang được đánh giá ở phạm vi nào:

- Toàn bộ IDP hoặc developer portal.
- Service catalog và ownership registry.
- Workflow orchestration và self-service API.
- Template/GitOps/CI/CD integration.
- Policy-as-code và governance.
- Secrets, identity và certificate integration.
- Observability và developer experience analytics.
- Một capability riêng như provisioning database hoặc tạo service.

Không so sánh hai sản phẩm như thể chúng cung cấp cùng phạm vi nếu một bên bao gồm workflow engine, policy và support còn bên kia chỉ cung cấp portal. Hãy lập capability map, đánh dấu tính năng native, tính năng cần add-on và phần tổ chức phải tự xây dựng.

### 1.1. Xác định bối cảnh sử dụng

Ghi rõ:

- Số team, service, developer và environment.
- Số lượng workflow và request dự kiến.
- Cloud, Kubernetes và source control đang dùng.
- Hệ thống phải tích hợp trong 12-36 tháng.
- Yêu cầu availability, latency, RTO/RPO và data residency.
- Số region, tenant và trust domain.
- Yêu cầu audit, security và compliance.
- Mức độ tự chủ mong muốn của platform team và service team.

Một giải pháp có thể phù hợp với 20 service nhưng không phù hợp khi quản lý 2.000 service, nhiều region và nhiều policy domain. Dự báo quy mô giúp tránh chọn theo giá thử nghiệm nhỏ.

### 1.2. Phân loại khả năng

Với mỗi capability, đánh dấu một trong các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| Native | Có sẵn trong sản phẩm và được nhà cung cấp hỗ trợ |
| Configurable | Cần cấu hình nhưng không cần viết code riêng |
| Extension | Dùng plugin, SDK hoặc extension có contract rõ |
| Custom integration | Tổ chức phải tự viết và duy trì |
| External dependency | Phụ thuộc một sản phẩm hoặc dịch vụ khác |
| Not supported | Không có khả năng đáp ứng |

Phân loại này là đầu vào quan trọng cho TCO. Một tính năng được quảng cáo là supported nhưng thực tế cần custom adapter có thể tạo chi phí dài hạn lớn.

## 2. Tổng chi phí sở hữu theo vòng đời

TCO nên bao gồm chi phí trực tiếp, chi phí nhân lực nội bộ và chi phí rủi ro có thể ước lượng.

Một mô hình đơn giản:

\[
TCO_T = C_{initial} + \sum_{y=1}^{T}(C_{license,y}+C_{infra,y}+C_{integration,y}+C_{upgrade,y}+C_{support,y}+C_{operation,y}+C_{exit\_reserve,y})
\]

Trong đó:

- \(C_{initial}\): discovery, procurement, implementation, migration và initial integration.
- \(C_{license}\): license, subscription, seat, usage hoặc feature add-on.
- \(C_{infra}\): compute, database, storage, network, backup và telemetry.
- \(C_{integration}\): duy trì connector, adapter, mapping và API contract.
- \(C_{upgrade}\): chuẩn bị, kiểm thử và triển khai version mới.
- \(C_{support}\): premium support, managed service hoặc support contract.
- \(C_{operation}\): nhân lực platform, on-call, security, training và incident handling.
- \(C_{exit\_reserve}\): chi phí dự kiến cho export, migration hoặc thay thế giải pháp.

Đây là mô hình tổng hợp. Tránh tính trùng chi phí nhân lực nếu đã đưa person-days vào một dòng riêng. Nên ghi rõ khoản nào là tiền mặt, khoản nào là chi phí cơ hội và khoản nào là ước lượng rủi ro.

### 2.1. Chi phí một lần và chi phí định kỳ

| Chi phí | Một lần | Định kỳ |
|---|---:|---:|
| Discovery và solution design | Có | Khi mở rộng lớn |
| Procurement và legal review | Có | Gia hạn/đàm phán |
| Initial integration | Có | Bảo trì connector |
| Data migration | Có | Đồng bộ và reconciliation |
| Training ban đầu | Có | Onboarding người mới |
| License/subscription | Có thể | Có |
| Infrastructure | Thiết lập ban đầu | Có |
| Upgrade testing | Có thể | Theo release |
| Support contract | Thiết lập | Có |
| Security assessment | Ban đầu | Theo chu kỳ/thay đổi |
| Exit/migration | Khi rời giải pháp | Dự phòng hoặc phát sinh |

### 2.2. Tính chi phí nhân lực

Chi phí nhân lực thường bị bỏ sót vì được phân bổ vào nhiều team. Tính theo effort thực tế hoặc ước lượng:

\[
C_{labor} = \sum_i(PersonDays_i \times FullyLoadedCostPerDay_i)
\]

Fully loaded cost có thể bao gồm lương, phúc lợi, chi phí quản lý và overhead phù hợp với phương pháp tài chính của tổ chức. Nếu không được phép chia sẻ đơn giá nhân sự, có thể so sánh person-days và capacity tiêu thụ thay vì quy đổi thành tiền.

### 2.3. Chi phí cơ hội

Một connector cần 30 ngày công để xây dựng có thể trì hoãn một Golden Path hoặc security improvement khác. Chi phí này không luôn xuất hiện trong hóa đơn nhưng ảnh hưởng trực tiếp tới roadmap.

Ghi riêng:

- Thời gian platform engineer.
- Thời gian service owner tham gia.
- Thời gian security, legal và procurement review.
- Thời gian chờ vendor support.
- Chi phí chuyển hướng khỏi roadmap khác.

### 2.4. Phạm vi thời gian

Nên lập ít nhất ba kịch bản:

- 12 tháng: phù hợp cho pilot và chi phí triển khai.
- 36 tháng: phù hợp cho quyết định đầu tư thông thường.
- 60 tháng: hữu ích khi giải pháp có migration cost hoặc lifecycle dài.

Nếu thời hạn hợp đồng, support lifecycle hoặc thời gian khấu hao khác nhau, phải chuẩn hóa kỳ so sánh.

## 3. Chi phí tích hợp

Tích hợp thường là phần tạo khác biệt lớn giữa các giải pháp IDP. Một nền tảng có nhiều connector sẵn có vẫn cần đánh giá chất lượng, độ sâu và khả năng duy trì của chúng.

### 3.1. Chi phí discovery và mapping

Trước khi kết nối API, cần hiểu:

- Hệ thống nguồn và đích.
- Entity mapping: team, service, repository, environment, resource.
- Source of truth cho từng field.
- Identity và authorization mapping.
- Event semantics và consistency.
- Error model, quota và retry behavior.
- Data classification và retention.

Mapping sai có thể tạo duplicate service, ownership sai hoặc cấp quyền nhầm. Chi phí xác minh dữ liệu thường lớn hơn thời gian viết HTTP client.

### 3.2. Chi phí connector

Với mỗi connector, ước lượng:

- Cài đặt và cấu hình.
- Authentication, token rotation và workload identity.
- API client, SDK hoặc plugin development.
- Schema mapping và version compatibility.
- Pagination, rate limiting và retry.
- Webhook/event handling và deduplication.
- Reconciliation và drift detection.
- Observability, alerting và audit.
- Contract tests, sandbox và test data.
- Documentation và support runbook.

### 3.3. Chi phí tích hợp theo hệ thống

| Hệ thống | Công việc thường cần |
|---|---|
| Source control | Repository discovery, team mapping, webhook, permission và branch protection |
| CI/CD | Pipeline trigger/status, artifact reference, approvals và deployment events |
| Cloud provider | Account/project mapping, IAM, quota, resource inventory và lifecycle |
| Kubernetes | Cluster registration, namespace, workload ownership, GitOps và RBAC |
| Identity provider | SSO, group sync, role mapping, service identity và token lifecycle |
| Secrets manager | Secret reference, policy, rotation, certificate và audit |
| Observability | Service labels, dashboards, alerts, traces và retention |
| Incident management | On-call, service ownership, incident links và escalation |
| Cost management | Resource tags, allocation, budgets và billing export |
| Policy engine | Policy bundles, evaluation API, decision logs và exception workflow |

### 3.4. Chi phí duy trì connector

Connector không kết thúc khi chạy được lần đầu. Nó cần được cập nhật khi:

- Provider đổi API hoặc SDK.
- OAuth scope hoặc IAM permission thay đổi.
- Webhook payload thay đổi.
- Quota hoặc rate limit thay đổi.
- Provider thêm region hoặc resource type.
- Identity group hoặc organization structure thay đổi.
- Platform nâng cấp runtime hoặc plugin API.

Hãy đo số lần thay đổi mỗi năm, effort trung bình mỗi lần và thời gian phát hiện lỗi. Một connector ít code nhưng thường xuyên hỏng có thể đắt hơn connector lớn nhưng ổn định.

### 3.5. Shared integration layer

Nếu nhiều capability cùng cần kết nối một provider, dùng integration layer hoặc canonical model có thể giảm duplication. Tuy nhiên, lớp abstraction cũng có chi phí phát triển và có thể che mất tính năng đặc thù của provider.

Đánh giá:

- Có bao nhiêu consumer dùng connector?
- Schema có bao phủ use case thực tế không?
- Có thể mở rộng mà không fork core không?
- Có giữ được provider-specific capability không?
- Ai sở hữu và hỗ trợ integration layer?

## 4. Đánh giá chất lượng tích hợp

Không chỉ hỏi “có connector hay không”. Cần xác minh mức độ phù hợp với workload thực tế.

### 4.1. Functional coverage

Kiểm tra connector có hỗ trợ:

- Read/list/create/update/delete theo nhu cầu.
- Async operation và status polling.
- Idempotency.
- Webhook hoặc event.
- Pagination và filtering.
- Quota và rate limit.
- Resource tagging/ownership.
- Audit và error detail.
- API version selection.

### 4.2. Operational behavior

Test các tình huống:

- Provider timeout sau khi đã commit.
- 429 với Retry-After.
- 5xx kéo dài.
- Token hết hạn.
- Permission bị thu hồi.
- Event duplicate hoặc đến sai thứ tự.
- Pagination cursor hết hạn.
- Provider outage hoặc region unavailable.

### 4.3. Integration ownership

Hợp đồng cần nêu ai chịu trách nhiệm khi connector hỏng:

- Vendor sửa connector native.
- Platform team sửa adapter nội bộ.
- Provider upstream đổi API.
- Security team thay policy hoặc credential.
- Service owner sửa metadata hoặc permission.

Nếu không rõ ownership, sự cố thường bị chuyển qua nhiều team và kéo dài thời gian phục hồi.

## 5. Chi phí nâng cấp và compatibility

Upgrade cost gồm cả công việc của vendor lẫn tổ chức. Không chỉ tính thời gian chạy installer hoặc đổi version number.

### 5.1. Upgrade lifecycle

Một chu kỳ nâng cấp thường có:

1. Đọc release notes và security advisories.
2. Đánh giá breaking changes và deprecated APIs.
3. Kiểm tra compatibility matrix.
4. Nâng cấp môi trường test.
5. Chạy integration, contract, regression và security tests.
6. Kiểm thử backup/restore và migration.
7. Rollout theo canary hoặc wave.
8. Theo dõi health và rollback nếu cần.
9. Cập nhật runbook, documentation và training.

Mỗi bước cần effort và thời gian. Nếu vendor phát hành liên tục nhưng không có LTS hoặc compatibility window, tổ chức có thể phải nâng cấp thường xuyên hơn dự kiến.

### 5.2. Version compatibility

Đánh giá tương thích giữa:

- IDP core và plugin/extension.
- Portal và backend API.
- Workflow engine và provider adapters.
- Policy engine và policy bundles.
- Kubernetes version và controller.
- CI/CD runner và reusable actions.
- Database schema và migration tool.
- SDK và provider API version.

Một giải pháp có plugin ecosystem lớn nhưng compatibility yếu có thể làm upgrade trở thành dự án tích hợp lặp lại.

### 5.3. Breaking changes và deprecation

Hỏi vendor:

- Có semantic versioning hay release channel không?
- API có version và deprecation policy không?
- Thời gian hỗ trợ version cũ là bao lâu?
- Có migration guide và automated migration tool không?
- Có thể chạy song song hai version không?
- Có compatibility tests hoặc conformance suite không?
- Security fix có được backport cho LTS không?

### 5.4. Database và state migration

Upgrade có thể thay schema, queue format hoặc workflow state. Cần biết:

- Migration có reversible không?
- Backup có được test restore không?
- Có thể rollback binary sau khi migrate database không?
- Có yêu cầu downtime không?
- Upgrade có hỗ trợ rolling hoặc blue-green không?
- Có thể nâng cấp từng tenant hoặc region không?

Nếu migration irreversible, rollback plan có thể cần restore snapshot hoặc roll-forward fix. Đây là chi phí và rủi ro cần đưa vào đánh giá.

### 5.5. Upgrade cadence

Ước lượng:

\[
C_{upgrade,annual} = N_{upgrade} \times (Effort_{test}+Effort_{migration}+Effort_{rollout}+Effort_{recovery})
\]

Không chỉ dùng số release do vendor công bố. Hãy ước lượng số lần tổ chức thực sự phải nâng cấp theo security policy và support lifecycle.

## 6. Mô hình hỗ trợ và chi phí support

Hỗ trợ có thể đến từ vendor, community, system integrator hoặc đội platform nội bộ. Các mô hình khác nhau về response time, escalation, expertise và trách nhiệm.

### 6.1. Các hình thức hỗ trợ

| Mô hình | Ưu điểm | Hạn chế |
|---|---|---|
| Community support | Chi phí trực tiếp thấp, nhiều kinh nghiệm công khai | Không có SLA, thời gian phản hồi không đảm bảo |
| Standard vendor support | Có ticket và escalation chính thức | Response/coverage có thể giới hạn |
| Premium support | SLA tốt hơn, escalation nhanh, có thể có technical account manager | Phí cao |
| Managed service | Vendor vận hành một phần hoặc toàn bộ | Cần kiểm soát quyền truy cập và phụ thuộc dịch vụ |
| Internal support | Hiểu bối cảnh tổ chức và có thể tùy chỉnh | Cần staffing, on-call và duy trì tri thức |
| System integrator | Có thể hỗ trợ triển khai phức tạp | Phụ thuộc hợp đồng và năng lực đối tác |

### 6.2. Đọc SLA đúng cách

Phân biệt:

- Response time: thời gian vendor xác nhận ticket.
- Update cadence: tần suất cung cấp tiến độ.
- Workaround time: thời gian đưa ra giải pháp tạm.
- Resolution time: thời gian khắc phục hoàn toàn.
- Availability SLA: cam kết uptime của dịch vụ.
- Support coverage: giờ hỗ trợ, ngôn ngữ và timezone.

Response trong một giờ không đồng nghĩa sự cố được giải quyết trong một giờ. Hỏi rõ SLA có áp dụng cho lỗi do custom integration, plugin bên thứ ba hoặc cấu hình của khách hàng không.

### 6.3. Severity và escalation

Đối chiếu định nghĩa severity của vendor với impact thực tế của IDP:

- Critical: không thể cấp hoặc quản lý production resource, có nguy cơ bảo mật hoặc outage diện rộng.
- High: capability quan trọng suy giảm và chưa có workaround hợp lý.
- Medium: chức năng bị ảnh hưởng nhưng có workaround.
- Low: lỗi nhỏ, câu hỏi hoặc yêu cầu cải tiến.

Đảm bảo có escalation contact, incident bridge, status page và cơ chế cập nhật ngoài giờ nếu nền tảng phục vụ production.

### 6.4. Shared responsibility

Với managed service, xác định vendor chịu trách nhiệm tới đâu:

- Hạ tầng và control plane.
- Backup và disaster recovery.
- Patch và vulnerability response.
- Connector và integration runtime.
- Data protection và encryption.
- Incident communication.
- Customer configuration và custom code.

Một trách nhiệm không được ghi trong hợp đồng thường vẫn rơi vào đội nội bộ.

### 6.5. Chi phí hỗ trợ nội bộ

Đưa vào TCO:

- Platform on-call.
- SRE/operations.
- Security review.
- Support ticket triage.
- Incident coordination với vendor.
- Training và knowledge transfer.
- Thời gian chờ vendor trong incident.

Nếu vendor không hỗ trợ ngoài giờ nhưng IDP chạy 24/7, tổ chức cần có năng lực bridge hoặc workaround riêng.

## 7. Phụ thuộc nhà cung cấp và vendor lock-in

Vendor dependency không chỉ là dùng sản phẩm độc quyền. Nó xuất hiện khi dữ liệu, workflow, identity, automation hoặc kỹ năng vận hành gắn chặt với một nhà cung cấp.

### 7.1. Các dạng dependency

- **API dependency:** workflow gọi API riêng và phụ thuộc semantics độc quyền.
- **Data dependency:** catalog, audit hoặc state lưu ở format khó export.
- **Workflow dependency:** logic provisioning được định nghĩa bằng DSL không portable.
- **Identity dependency:** quyền và role gắn với identity model riêng.
- **Extension dependency:** custom code phụ thuộc SDK/plugin runtime riêng.
- **Infrastructure dependency:** giải pháp chỉ chạy trên một cloud hoặc region.
- **Operational dependency:** chỉ vendor mới có quyền hoặc kỹ năng sửa hệ thống.
- **Commercial dependency:** phí tăng theo seat, usage hoặc module sau khi adoption sâu.

### 7.2. Dấu hiệu lock-in tăng

- Không có API export đầy đủ.
- Không thể lấy raw data hoặc audit history.
- Không có cách chuyển workflow definition.
- Custom extension không có source code hoặc license cho phép tiếp tục dùng.
- Identity mapping không thể chuyển sang hệ thống khác.
- Phí data egress hoặc API export cao.
- Không có thời gian chuyển tiếp sau khi hợp đồng kết thúc.
- Tài liệu vận hành chỉ có trong portal của vendor.
- Tổ chức không có quyền truy cập backup hoặc encryption keys cần thiết.

### 7.3. Lock-in không phải lúc nào cũng xấu

Một managed service có thể tạo giá trị lớn nhờ tích hợp sâu, tự động hóa và support tốt. Mục tiêu không phải loại bỏ mọi dependency, mà là hiểu rõ dependency nào được chấp nhận, chi phí của nó và cách phục hồi nếu quan hệ thương mại thay đổi.

## 8. Portability và tiêu chuẩn mở

Portability là khả năng chuyển workload, dữ liệu, cấu hình hoặc quy trình sang môi trường khác với effort và rủi ro có thể kiểm soát.

### 8.1. Các lớp portability

| Lớp | Câu hỏi cần kiểm tra |
|---|---|
| Data | Có export đầy đủ và định dạng đọc được không? |
| API | Có API contract được version và tài liệu không? |
| Workflow | Có thể chuyển logic sang engine khác không? |
| Policy | Policy dùng ngôn ngữ hoặc model nào? |
| Identity | Có thể map role và principal sang IdP khác không? |
| Infrastructure | Resource definition có dùng chuẩn IaC không? |
| Observability | Logs/metrics/traces có export theo chuẩn không? |
| Extension | Plugin có thể build và chạy ngoài vendor runtime không? |
| Operations | Runbook, backup và audit có thể tự quản lý không? |

### 8.2. Standards và open interfaces

Ưu tiên API có contract rõ, OpenAPI hoặc schema versioned; OIDC/OAuth2 cho identity; Kubernetes API và OCI cho container; OpenTelemetry cho telemetry; Terraform-compatible provider hoặc chuẩn IaC khi phù hợp.

Tiêu chuẩn mở giúp giảm chi phí tích hợp và tăng lựa chọn, nhưng không bảo đảm portability hoàn toàn. Vendor có thể mở rộng chuẩn bằng proprietary fields hoặc semantics riêng. Cần test export/import thực tế.

### 8.3. Adapter và abstraction layer

Một adapter layer có thể che khác biệt giữa provider. Nhưng abstraction không nên làm mất khả năng truy cập tính năng đặc thù. Thiết kế tốt thường có:

- Canonical interface cho capability chung.
- Extension point cho provider-specific feature.
- Versioned adapter contract.
- Conformance tests.
- Error mapping minh bạch.
- Cơ chế truy cập external ID và native resource.

### 8.4. Data export test

Không chỉ hỏi vendor “có export không”. Thực hiện thử:

1. Export service catalog và ownership.
2. Export workflow definitions và version history.
3. Export policy bundles và decision records.
4. Export audit logs và metadata.
5. Export resource references và integration configuration.
6. Kiểm tra encoding, schema, pagination và completeness.
7. Import vào một environment độc lập.
8. Đo effort và những field không thể chuyển.

## 9. Exit strategy và khả năng thay thế

Exit strategy cần được chuẩn bị khi chọn giải pháp, không đợi đến khi hợp đồng sắp hết hạn.

### 9.1. Exit plan

Một exit plan nên xác định:

- Data cần export và format.
- Workflow cần chuyển hoặc viết lại.
- Credentials, tokens và certificates cần revoke.
- DNS, endpoint và webhook cần đổi.
- Resource ownership cần chuyển.
- Audit/retention obligations.
- Support trong giai đoạn transition.
- Thời gian read-only hoặc parallel run.
- Điều kiện xác nhận migration hoàn tất.

### 9.2. Exit cost

Chi phí thoát có thể gồm:

- Data extraction và transformation.
- Viết adapter hoặc workflow mới.
- Rebuild catalog và policy.
- Reissue identity và secrets.
- Migration, testing và parallel operation.
- Training và documentation.
- Contract termination và data egress.
- Decommission và secure deletion.

### 9.3. Contractual exit rights

Hợp đồng nên làm rõ:

- Quyền sở hữu dữ liệu.
- Quyền export và thời gian cung cấp export.
- Format và completeness của dữ liệu.
- Chi phí egress/export.
- Hỗ trợ transition.
- Thời hạn truy cập read-only sau termination.
- Retention và deletion certificate.
- Quyền dùng tiếp custom extensions hoặc source code.
- Thông báo khi vendor ngừng sản phẩm hoặc thay đổi giá lớn.

### 9.4. Exit rehearsal

Với giải pháp có criticality cao, thử exit rehearsal trên một tập dữ liệu hoặc environment không production. Đo thời gian, số bước thủ công, dữ liệu mất và capability không chuyển được. Kết quả là bằng chứng thực tế về lock-in.

## 10. Licensing và mô hình định giá

Mô hình định giá có thể ảnh hưởng mạnh tới chi phí khi IDP phát triển.

Các cách tính phổ biến:

- Theo developer seat.
- Theo managed service hoặc resource.
- Theo số workflow/API calls.
- Theo cluster, node hoặc environment.
- Theo usage hoặc compute.
- Theo module/feature tier.
- Theo mức support.
- Theo tenant hoặc organization.

### 10.1. Cost curve

Đánh giá chi phí tại quy mô hiện tại, gấp đôi và gấp năm. Một mô hình theo seat có thể rẻ lúc đầu nhưng tăng mạnh khi mở rộng developer. Một mô hình theo API calls có thể tăng theo mức tự động hóa.

### 10.2. Hidden charges

Hỏi rõ:

- Premium connectors có tính phí riêng không?
- Non-production environment có được tính như production không?
- Có phí API overage hoặc burst không?
- Có phí audit retention, backup hoặc export không?
- Có phí data egress hoặc cross-region transfer không?
- Có minimum commitment hoặc auto-renewal không?
- Support có bao gồm incident ngoài giờ không?
- Có phí cho additional tenant, sandbox hoặc DR instance không?

### 10.3. Pricing scenarios

Yêu cầu vendor báo giá theo các kịch bản:

- Pilot với số team nhỏ.
- Rollout toàn tổ chức.
- Tăng gấp đôi service và developer.
- Tăng usage do self-service automation.
- Chạy thêm DR/secondary region.
- Giữ song song hai version trong migration.

## 11. Rủi ro hỗ trợ và sức khỏe nhà cung cấp

Giải pháp có thể tốt về kỹ thuật nhưng phụ thuộc một vendor có năng lực support hoặc tài chính không phù hợp.

Đánh giá:

- Product roadmap và mức độ đầu tư.
- Release frequency và quality.
- Security advisories và vulnerability response.
- Support staffing và timezone coverage.
- Customer references ở quy mô tương đương.
- Partner ecosystem.
- Product lifecycle và end-of-life policy.
- Khả năng duy trì backward compatibility.
- Tình hình thay đổi ownership hoặc chiến lược sản phẩm.

Không dựa duy nhất vào lời giới thiệu bán hàng. Yêu cầu tài liệu chính thức, reference call và thử quy trình support bằng ticket trong PoC.

### 11.1. Community health

Với open-source solution, đánh giá:

- Số maintainer active.
- Release và security fix cadence.
- Bus factor.
- Issue/PR response time.
- Governance model.
- License và contributor agreement.
- Khả năng fork và tự duy trì nếu dự án ngừng.

Open source không đồng nghĩa không có vendor dependency. Một dự án có ít maintainer hoặc plugin độc quyền vẫn tạo dependency đáng kể.

## 12. Rủi ro kỹ thuật khi phụ thuộc plugin và extension

Plugin ecosystem có thể rút ngắn thời gian tích hợp nhưng cũng làm tăng rủi ro supply chain và compatibility.

Kiểm tra:

- Plugin có được vendor support không?
- Có source code và license rõ không?
- Có ký artifact và provenance không?
- Có permission scope riêng không?
- Plugin có thể chạy sandbox không?
- Có compatibility matrix theo core version không?
- Có test suite và release cadence không?
- Có thể thay plugin mà không migrate toàn bộ state không?

### 12.1. Plugin blast radius

Một plugin có quyền admin trên platform có thể ảnh hưởng mọi tenant. Cần đánh giá sandbox, least privilege, secret isolation, network egress và audit.

### 12.2. Chi phí nâng plugin

Tính riêng thời gian test và sửa plugin khi platform core đổi API. Nếu plugin do cộng đồng duy trì, tổ chức có thể phải fork hoặc tự sửa.

## 13. Phân bổ trách nhiệm vận hành

Chi phí phụ thuộc vào phần việc tổ chức phải tự vận hành.

| Hoạt động | Self-hosted | Managed service | Cần xác minh |
|---|---|---|---|
| Hạ tầng control plane | Nội bộ | Vendor | Ai chịu capacity và patch? |
| Database backup | Nội bộ | Có thể vendor | Ai test restore? |
| Upgrade | Nội bộ | Có thể vendor | Có maintenance window và opt-out? |
| Connector | Nội bộ hoặc vendor | Thường chia sẻ | Ai sửa khi API đổi? |
| Policy configuration | Nội bộ | Nội bộ | Ai chịu trách nhiệm decision? |
| Security response | Chia sẻ | Chia sẻ | Thời hạn thông báo và remediation? |
| DR | Nội bộ | Theo gói dịch vụ | RTO/RPO và trách nhiệm test? |
| Incident support | Nội bộ/vendor | Vendor + nội bộ | Severity và escalation? |

Managed service không loại bỏ trách nhiệm của customer về identity, policy, data classification, access và cấu hình. Cần ghi shared responsibility matrix.

## 14. Hard gates và tiêu chí chấm điểm

Không nên dùng weighted score để bù trừ một yêu cầu bắt buộc. Đầu tiên xác định hard gates:

- Đáp ứng security và compliance bắt buộc.
- Có data residency và encryption phù hợp.
- Hỗ trợ identity model và least privilege.
- Có backup/restore và availability cần thiết.
- Có export dữ liệu tối thiểu theo policy.
- Hợp đồng cho phép sử dụng và exit theo yêu cầu.
- Có support coverage phù hợp criticality.

Giải pháp không qua hard gate bị loại hoặc cần kiến trúc bù đắp được phê duyệt.

### 14.1. Weighted scoring

Sau hard gates, chấm điểm các tiêu chí còn lại:

| Tiêu chí | Trọng số tham khảo |
|---|---:|
| Functional fit và developer experience | 20% |
| Integration effort và connector quality | 20% |
| Upgradeability và compatibility | 15% |
| Support và operational model | 15% |
| Portability và vendor dependency | 15% |
| TCO 3-5 năm | 15% |

Điểm 1-5 có thể diễn giải:

- 1: Không đáp ứng hoặc effort rất lớn.
- 2: Đáp ứng một phần, cần nhiều workaround.
- 3: Đáp ứng yêu cầu chính, có giới hạn đã biết.
- 4: Đáp ứng tốt, effort và rủi ro kiểm soát được.
- 5: Đáp ứng đầy đủ, có bằng chứng PoC và hợp đồng hỗ trợ rõ.

Điểm tổng:

\[
Score = \frac{\sum_i Weight_i \times Rating_i}{\sum_i Weight_i}
\]

Ghi bằng chứng cho từng điểm. Không chấm cao chỉ dựa trên demo hoặc lời hứa roadmap.

### 14.2. Risk register

Mỗi rủi ro cần:

- Mô tả và nguyên nhân.
- Xác suất và impact.
- Owner.
- Mitigation.
- Residual risk.
- Trigger hoặc dấu hiệu cảnh báo.
- Chi phí xử lý dự kiến.

Vendor lock-in có thể chấp nhận được nếu lợi ích rõ và có exit plan, nhưng residual risk cần được lãnh đạo có thẩm quyền chấp thuận.

## 15. Proof of Concept để kiểm chứng chi phí

PoC cần mô phỏng công việc thật, không chỉ trình diễn UI.

### 15.1. Chọn use case đại diện

Một PoC IDP có thể bao gồm:

1. Đăng nhập qua enterprise identity.
2. Tạo service từ template.
3. Tích hợp source control.
4. Provision một resource qua cloud API.
5. Tạo hoặc liên kết secret.
6. Chạy deployment workflow.
7. Ghi service catalog và ownership.
8. Gửi telemetry và audit.
9. Áp policy và approval.
10. Export dữ liệu và workflow.

### 15.2. Đo effort thực tế

Ghi person-days theo vai trò: platform engineer, security, SRE, service owner, vendor engineer và procurement. Ghi thời gian chờ, số lần trao đổi và lỗi cần workaround.

### 15.3. Kiểm tra upgrade

Thử nâng một version trong PoC hoặc sandbox:

- Có release notes rõ không?
- Có breaking change không?
- Plugin có tương thích không?
- Có migration dữ liệu không?
- Có downtime không?
- Rollback có hoạt động không?

### 15.4. Kiểm tra support

Gửi ticket có kịch bản thực tế, ghi thời gian xác nhận, chất lượng câu trả lời, khả năng escalation và mức độ hiểu hệ thống. Không đánh giá support chỉ qua buổi presales.

### 15.5. Kiểm tra exit

Export catalog, workflow, policy và audit. Thử import vào một môi trường độc lập hoặc chuyển một workflow sang implementation khác. Ghi những gì không thể chuyển và effort cần thiết.

## 16. Mô hình tính TCO minh họa trong ba năm

Giả sử tổ chức đánh giá hai lựa chọn cho IDP. Các con số dưới đây chỉ minh họa cách lập mô hình, không phải báo giá thị trường.

Đơn vị: triệu VND. Giả định chi phí nhân lực fully loaded là 8 triệu VND/person-day.

| Khoản mục | Giải pháp A: self-hosted | Giải pháp B: managed |
|---|---:|---:|
| Initial integration | 90 ngày × 8 = 720 | 55 ngày × 8 = 440 |
| License/subscription mỗi năm | 0 | 1.050 |
| Infrastructure mỗi năm | 420 | 150 |
| Platform operations/on-call mỗi năm | 35 ngày × 8 = 280 | 12 ngày × 8 = 96 |
| Connector/integration maintenance mỗi năm | 30 ngày × 8 = 240 | 15 ngày × 8 = 120 |
| Upgrade effort mỗi năm | 20 ngày × 8 = 160 | 8 ngày × 8 = 64 |
| Premium support mỗi năm | 180 | 80 |
| Egress/other service fees mỗi năm | 60 | 140 |

Tính chi phí ba năm:

\[
TCO_A = 720 + 3(420+280+240+160+180+60)=4.740
\]

\[
TCO_B = 440 + 3(1.050+150+96+120+64+80+140)=5.540
\]

Theo giả định này, giải pháp A có TCO trực tiếp thấp hơn 800 triệu VND trong ba năm. Giải pháp B tiêu thụ ít hơn 50 person-days mỗi năm cho vận hành, maintenance và upgrade. Nếu năng lực platform team là nút thắt quan trọng, giá trị cơ hội của thời gian được giải phóng có thể làm thay đổi quyết định.

### 16.1. Đưa chi phí rủi ro vào mô hình

Ước lượng riêng:

- Khả năng downtime trong upgrade.
- Chi phí incident do connector lỗi.
- Chi phí migration khi vendor thay đổi API.
- Chi phí exit nếu hợp đồng kết thúc.
- Chi phí thiếu support ngoài giờ.

Không cộng một con số rủi ro giả chính xác vào TCO. Có thể dùng scenario low/base/high hoặc sensitivity analysis.

### 16.2. Sensitivity analysis

Thử thay đổi:

- Số developer tăng gấp đôi.
- Số connector tăng 50%.
- Vendor tăng giá 15%.
- Upgrade frequency tăng gấp đôi.
- Support contract chuyển sang premium.
- Data egress tăng khi mở thêm region.

Nếu lựa chọn đổi thứ hạng khi một giả định nhỏ thay đổi, quyết định cần thêm bằng chứng hoặc điều khoản hợp đồng bảo vệ.

## 17. Ví dụ đánh giá connector cho service catalog

Giả sử IDP cần tích hợp service catalog với source control, cloud inventory và incident management.

Một giải pháp có connector native cho source control nhưng không hỗ trợ ownership sync từ incident management. Đội platform phải viết adapter, map team ID và duy trì webhook. PoC phát hiện:

- Source control connector hỗ trợ repository và team discovery.
- Cloud inventory connector chỉ đọc một số resource type.
- Incident adapter cần custom mapping.
- API quota buộc phải cache và reconcile định kỳ.
- Provider webhook có thể duplicate và đến sai thứ tự.
- Upgrade connector phụ thuộc version của core platform.

Chi phí không chỉ là số ngày viết adapter. Cần tính test harness, event deduplication, observability, on-call, API change và thời gian xử lý drift.

### 17.1. Quyết định

Có thể chấp nhận giải pháp nếu:

- Custom adapter có owner và contract tests.
- Provider API có version/deprecation policy.
- Quota đủ cho quy mô dự kiến.
- Data export và service identity mapping rõ.
- Vendor support xác nhận ranh giới trách nhiệm.
- TCO bao gồm maintenance và upgrade của adapter.

Nếu không đáp ứng, có thể chọn giải pháp khác hoặc tách integration layer độc lập để giảm dependency.

## 18. Câu hỏi cần đặt cho vendor

### Tích hợp

- Connector nào native và connector nào do partner duy trì?
- Có API, SDK và schema versioned không?
- Có hỗ trợ pagination, rate limit, idempotency và webhook replay không?
- Có thể chạy custom adapter ngoài vendor runtime không?
- Ai sửa connector khi upstream API thay đổi?

### Nâng cấp

- Release cadence và LTS policy là gì?
- API deprecation window bao lâu?
- Plugin compatibility matrix ở đâu?
- Có automated migration và rollback không?
- Có thể trì hoãn upgrade security-sensitive không?

### Hỗ trợ

- Support coverage theo timezone và severity?
- Response time, update cadence và resolution commitment?
- Có support incident ngoài giờ?
- Custom code và integration có nằm trong phạm vi support?
- Có escalation manager và reference customer?

### Phụ thuộc và thoát

- Dữ liệu nào export được và ở định dạng gì?
- Có export workflow, policy, audit và history không?
- Có phí egress hoặc termination không?
- Sau termination còn read-only bao lâu?
- Vendor có thể chứng minh secure deletion không?
- Custom extension và source code thuộc quyền sở hữu của ai?
- Nếu vendor ngừng sản phẩm, transition support như thế nào?

## 19. Anti-patterns khi lựa chọn giải pháp

- **Chỉ so license:** bỏ qua integration, upgrade, support và nhân lực vận hành.
- **Tin connector list:** không kiểm tra functional coverage và ownership.
- **Coi custom integration là miễn phí:** không tính test, on-call và API drift.
- **Bỏ qua upgrade history:** không biết effort nâng cấp thực tế.
- **Đánh đồng response SLA với resolution SLA:** kỳ vọng support sai.
- **Không thử support trong PoC:** chỉ phát hiện chất lượng hỗ trợ sau khi ký hợp đồng.
- **Cho rằng managed service không cần SRE:** customer vẫn chịu trách nhiệm policy, identity và cấu hình.
- **Coi open source là không lock-in:** bỏ qua maintainer, plugin và operational expertise.
- **Không kiểm tra data export:** chỉ phát hiện format không portable khi muốn rời vendor.
- **Dùng weighted score để bỏ qua hard gate:** điểm tổng cao không bù được vi phạm compliance.
- **Dự báo theo quy mô pilot:** chi phí thay đổi mạnh khi số service và workflow tăng.
- **Không có exit rehearsal:** không biết thời gian và chi phí chuyển đổi thật.

## 20. Checklist đánh giá giải pháp

Trước khi chọn IDP hoặc một capability platform, hãy xác nhận:

- [ ] Phạm vi và capability map của từng lựa chọn đã rõ.
- [ ] TCO 3-5 năm gồm chi phí một lần và định kỳ.
- [ ] Effort nhân lực được ghi theo vai trò và person-days.
- [ ] Connector được phân loại native/configurable/custom.
- [ ] Có chi phí duy trì connector và xử lý API drift.
- [ ] Functional coverage đã được kiểm chứng bằng PoC.
- [ ] Compatibility matrix và deprecation policy rõ.
- [ ] Upgrade, migration, backup và rollback đã được thử.
- [ ] Support SLA phân biệt response, update và resolution.
- [ ] Shared responsibility matrix có owner.
- [ ] Community/vendor health và product lifecycle được đánh giá.
- [ ] Licensing và hidden charges được kiểm tra theo scale scenario.
- [ ] Data, workflow, policy và audit export đã được thử.
- [ ] Portability được đánh giá theo từng lớp.
- [ ] Exit rights và transition support được ghi trong hợp đồng.
- [ ] Vendor dependency có risk owner và mitigation.
- [ ] Hard gates được đánh giá trước weighted scoring.
- [ ] Risk register có residual risk và trigger.
- [ ] Có PoC cho integration, upgrade, support và exit.
- [ ] Decision record ghi giả định, bằng chứng và ngày review.

## 21. Lộ trình triển khai quy trình lựa chọn

1. **Xác định yêu cầu:** capability, scale, security, availability và operating model.
2. **Lập capability map:** phân biệt native, configurable, extension và custom.
3. **Thu thập pricing:** yêu cầu báo giá theo pilot, rollout, growth và DR.
4. **Ước lượng TCO:** integration, maintenance, upgrade, support, operation và exit.
5. **Đánh giá hard gates:** security, compliance, residency, identity, export và SLA.
6. **Chạy PoC đại diện:** tích hợp source control, cloud, identity, secrets, catalog và workflow.
7. **Thử upgrade:** kiểm tra migration, compatibility và rollback.
8. **Thử support:** tạo ticket và đo chất lượng escalation.
9. **Thử portability/exit:** export dữ liệu và chuyển workflow mẫu.
10. **Chấm điểm và sensitivity:** weighted scoring, scenario và risk register.
11. **Đàm phán hợp đồng:** giá, support, data ownership, exit và product lifecycle.
12. **Review định kỳ:** cập nhật TCO, dependency và exit readiness sau mỗi chu kỳ.

## 22. Kết luận

Lựa chọn giải pháp IDP cần dựa trên chi phí và rủi ro trong toàn bộ vòng đời. Chi phí tích hợp gồm discovery, mapping, connector, testing và maintenance; chi phí nâng cấp gồm compatibility, migration, rollout và recovery; chi phí hỗ trợ gồm hợp đồng vendor lẫn năng lực vận hành nội bộ. Vendor dependency cần được đánh giá qua API, data, workflow, identity, extension, infrastructure và quyền thoát khỏi hợp đồng.

Một quyết định tốt kết hợp hard gates, TCO 3-5 năm, PoC thực tế, support validation, upgrade rehearsal và exit test. Khi tổ chức biết rõ phần nào do vendor sở hữu, phần nào do platform team duy trì và dữ liệu/workflow có thể chuyển đi ra sao, lợi ích của giải pháp được cân nhắc cùng chi phí dài hạn và mức độ tự chủ cần thiết.
