# Ghi nhận tiêu chí không áp dụng cùng lý do cụ thể

Trong Operational Readiness Review (ORR), một checklist có thể chứa tiêu chí về database backup, multi-region failover, queue backlog, vendor support, public endpoint, dữ liệu cá nhân hoặc quyền truy cập production. Không phải tiêu chí nào cũng phù hợp với mọi dịch vụ. Một service không có queue có thể không cần kiểm tra consumer lag; một hệ thống không lưu dữ liệu bền vững có thể không có database backup riêng; một ứng dụng nội bộ không cung cấp public endpoint có thể không áp dụng một số kiểm soát dành cho Internet-facing service.

Tuy nhiên, ghi `N/A` mà không giải thích sẽ khiến reviewer không thể biết tiêu chí thực sự không liên quan, chưa được kiểm tra, thiếu dữ liệu hay đang bị bỏ qua. **Ghi nhận tiêu chí không áp dụng (Not Applicable)** là việc xác định một tiêu chí nằm ngoài phạm vi thực tế của dịch vụ hoặc không có điều kiện kích hoạt, sau đó ghi rõ phạm vi, lý do, bằng chứng, người xác nhận và điều kiện khiến kết luận phải được đánh giá lại.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, hồ sơ và bằng chứng là cơ sở để quyết định dịch vụ đã sẵn sàng vận hành hay còn gap. Module tập trung vào ownership, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; do đó trạng thái N/A phải giúp reviewer phân biệt yêu cầu thật sự không áp dụng với một kiểm soát vận hành còn thiếu. Một kết luận N/A tốt làm rõ vì sao tiêu chí không cần áp dụng cho kiến trúc, dữ liệu, workload hoặc ranh giới trách nhiệm hiện tại, đồng thời cho biết khi nào cần xem xét lại.

## 1. N/A có ý nghĩa gì trong ORR?

N/A là kết luận về **tính áp dụng của tiêu chí trong một phạm vi xác định**. Nó không phải kết quả kiểm thử và cũng không phải cách đánh dấu một việc chưa hoàn thành.

Ví dụ, tiêu chí “consumer lag có dashboard và alert” chỉ áp dụng nếu dịch vụ có luồng xử lý message bất đồng bộ hoặc một consumer tương đương. Nếu kiến trúc không có queue, broker, stream consumer hay background message worker, tiêu chí có thể được ghi N/A với bằng chứng kiến trúc. Nếu dịch vụ có queue nhưng dashboard chưa được tạo, tiêu chí vẫn áp dụng và kết quả là FAIL hoặc NOT_TESTED tùy mức độ đã kiểm tra.

### 1.1. N/A không đồng nghĩa với Pass

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| `PASS` | Tiêu chí áp dụng và bằng chứng cho thấy đã đáp ứng | Backup restore test đạt RTO/RPO mục tiêu |
| `FAIL` | Tiêu chí áp dụng nhưng không đáp ứng | Có database production nhưng chưa có backup/restore evidence |
| `PARTIAL` | Chỉ đáp ứng một phần hoặc một phần scope | Backup có nhưng chưa kiểm tra restore ở region dự phòng |
| `NOT_TESTED` | Tiêu chí áp dụng nhưng chưa thực hiện kiểm tra | Alert đã cấu hình nhưng chưa diễn tập notification |
| `UNKNOWN` | Chưa đủ thông tin để quyết định tính áp dụng hoặc trạng thái | Chưa xác định service có ghi dữ liệu bền vững ở dependency nào |
| `BLOCKED` | Không thể đánh giá do một precondition hoặc dependency bị chặn | Không có quyền truy cập dashboard để kiểm chứng alert |
| `NOT_APPLICABLE` | Tiêu chí không áp dụng trong scope đã xác định và có lý do/bằng chứng | Không có asynchronous consumer trong kiến trúc đã xác minh |
| `WAIVED` / `RISK_ACCEPTED` | Tiêu chí vẫn áp dụng nhưng có ngoại lệ được người có thẩm quyền chấp nhận | Backup restore test chưa đạt nhưng có waiver tạm thời và remediation plan |

Tên trạng thái có thể khác theo công cụ ORR, nhưng semantics phải được thống nhất. Không gộp `NOT_TESTED`, `UNKNOWN`, `BLOCKED` hoặc `WAIVED` vào N/A.

### 1.2. N/A không phải là miễn trừ rủi ro

Nếu một tiêu chí áp dụng nhưng nhóm chưa đáp ứng, cần ghi gap, remediation hoặc risk acceptance theo quy trình. N/A chỉ phù hợp khi yêu cầu không có đối tượng/điều kiện áp dụng trong phạm vi được đánh giá.

Ví dụ: dịch vụ có database production nhưng chưa có restore test. Không thể ghi “backup restore N/A vì database do cloud provider quản lý”. Trách nhiệm backup có thể được chia sẻ hoặc kế thừa, nhưng khả năng khôi phục dữ liệu của dịch vụ vẫn cần được chứng minh. Khi provider thực hiện một phần kiểm soát, cần ghi đó là inherited/shared control và dẫn evidence từ provider cùng trách nhiệm còn lại của service owner.

## 2. Vì sao cần ghi lý do cụ thể?

Một trạng thái N/A có thể ảnh hưởng trực tiếp đến quyết định go/no-go. Nếu lý do không rõ, reviewer không thể đánh giá liệu tiêu chí có thực sự ngoài phạm vi hay đang che giấu một điểm yếu.

Ghi lý do cụ thể giúp:

- Chứng minh tiêu chí đã được xem xét, không bị bỏ quên.
- Cho reviewer hiểu kiến trúc hoặc đặc tính workload khiến tiêu chí không áp dụng.
- Phân biệt N/A với thiếu evidence, thiếu owner hoặc chưa triển khai.
- Xác định kiểm soát thay thế hoặc kiểm soát kế thừa nếu có.
- Giới hạn kết luận theo service, environment, region, data class và thời điểm.
- Tạo cơ sở để đánh giá lại khi kiến trúc hoặc yêu cầu thay đổi.
- Giữ audit trail cho quyết định readiness và các lần review sau.

Một lý do tốt cần trả lời được: “Điều kiện nào khiến tiêu chí áp dụng không tồn tại trong scope này, bằng chứng nào xác nhận điều đó, và điều gì sẽ khiến kết luận thay đổi?”

## 3. Quy trình quyết định một tiêu chí có N/A hay không

Không nên chọn N/A chỉ vì người thực hiện không biết cách kiểm tra. Hãy đi qua một quy trình nhất quán.

### 3.1. Bước 1 — đọc đúng yêu cầu

Xác định tiêu chí đang yêu cầu điều gì, đối tượng nào, môi trường nào và mức độ bắt buộc ra sao. Một câu như “có backup” có thể bao gồm nhiều phần: backup policy, retention, encryption, restore test, RTO/RPO và owner. Không đánh dấu toàn bộ tiêu chí N/A chỉ vì một thành phần không áp dụng.

Tách tiêu chí lớn thành các phần có thể đánh giá độc lập nếu cần. Ví dụ, dịch vụ không tự quản lý database backup nhưng vẫn cần xác minh provider backup, retention, restore responsibility và access control.

### 3.2. Bước 2 — xác định phạm vi đánh giá

Ghi rõ:

- Service và phiên bản/kiến trúc được đánh giá.
- Environment: production, staging hoặc phạm vi khác.
- Region/zone/tenant áp dụng.
- Data class và loại workload.
- Dependency và ranh giới trách nhiệm.
- Thời điểm hoặc release/cutover liên quan.

Một tiêu chí có thể N/A ở staging nhưng áp dụng ở production. Một service có thể không có public endpoint tại thời điểm review nhưng feature sắp phát hành sẽ tạo endpoint công khai. N/A phải gắn với scope, không phải nhãn chung cho mọi môi trường và mọi phiên bản.

### 3.3. Bước 3 — kiểm tra điều kiện kích hoạt

Hỏi xem đối tượng hoặc rủi ro mà tiêu chí kiểm soát có tồn tại không. Ví dụ:

- Có persistent data store, object storage hoặc durable volume không?
- Có asynchronous task, queue, stream, scheduler hoặc event consumer không?
- Có public ingress hoặc endpoint nhận traffic từ Internet không?
- Có external vendor/API hoặc third-party identity không?
- Có nhiều region/zone hoặc yêu cầu continuity xuyên failure domain không?
- Có dữ liệu cá nhân, restricted data hoặc dữ liệu thuộc vùng pháp lý cụ thể không?
- Có thao tác production cần human approval hoặc privileged access không?
- Có on-call, alert, scheduled job hoặc operator workflow nào liên quan không?

Không giới hạn câu trả lời ở code repository. Một ứng dụng có thể không chứa thư viện queue nhưng vẫn dùng managed queue qua cấu hình hoặc integration platform.

### 3.4. Bước 4 — thu thập bằng chứng

Chọn evidence trực tiếp nhất để xác nhận điều kiện. Ví dụ: architecture diagram đã được owner xác nhận, service catalog, dependency inventory, data-flow map, deployment manifest, cloud resource inventory, API gateway configuration hoặc kết quả kiểm tra runtime.

Một câu “theo hiểu biết của team thì không dùng queue” là nhận định, chưa phải bằng chứng đủ mạnh nếu hệ thống có nhiều dependency. Cần dẫn nguồn có thể kiểm tra và ghi rõ giới hạn của nguồn.

### 3.5. Bước 5 — đánh giá kiểm soát thay thế hoặc kế thừa

Nếu service không trực tiếp thực hiện một kiểm soát, xác định liệu kiểm soát đó có được nền tảng hoặc vendor cung cấp không. Khi đó, thường nên đánh giá là `PASS` cho phần inherited control nếu có evidence và trách nhiệm shared-control rõ, thay vì N/A.

Nếu có biện pháp thay thế khác mục tiêu, ghi rõ control objective, cách kiểm soát thay thế, evidence và người chấp nhận. Không tự kết luận một giải pháp thay thế tương đương nếu chưa được owner/reviewer có thẩm quyền đánh giá.

### 3.6. Bước 6 — ghi kết luận và trigger đánh giá lại

Nếu đủ căn cứ, ghi `NOT_APPLICABLE` cùng lý do, evidence, scope, người xác nhận, ngày review và điều kiện đánh giá lại. Nếu chưa đủ căn cứ, dùng `UNKNOWN`, `NOT_TESTED` hoặc `BLOCKED` theo đúng tình trạng và tạo action item.

## 4. Công thức viết lý do N/A cụ thể

Một lý do tốt có thể theo cấu trúc:

> Tiêu chí **[ID/tên]** không áp dụng cho **[service/scope/environment]** vì **[điều kiện cần để tiêu chí áp dụng không tồn tại]**. Điều này được xác nhận bằng **[evidence cụ thể, version/time/reference]**. **[Kiểm soát thay thế/kế thừa hoặc rủi ro còn lại]** được xử lý như sau: **[mô tả hoặc ghi không có]**. Kết luận cần được đánh giá lại khi **[trigger cụ thể]**. Người xác nhận: **[role/owner]**, ngày **[date]**.

### 4.1. Năm thành phần cốt lõi

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| Điều kiện không tồn tại | Vì sao yêu cầu không áp dụng? | Service không có consumer hoặc message broker |
| Scope | Kết luận áp dụng cho đâu? | Production deployment hiện tại tại region A |
| Evidence | Ai có thể xác minh? | Architecture diagram revision 12 và runtime dependency inventory ngày X |
| Thay thế/giới hạn | Có control khác hoặc rủi ro còn lại không? | Không có queue control; background task được chạy đồng bộ trong request path |
| Reassessment trigger | Khi nào phải xem lại? | Khi thêm asynchronous workflow hoặc managed queue |

### 4.2. Lý do không đủ cụ thể

Các câu sau không đủ để hỗ trợ quyết định:

- “Không cần.”
- “Không dùng.”
- “Không nằm trong scope.”
- “Cloud lo rồi.”
- “Team khác quản lý.”
- “Chưa có kế hoạch.”
- “Không liên quan service.”

Hãy bổ sung điều kiện cụ thể, ranh giới trách nhiệm và evidence. Ví dụ, thay “Cloud lo backup” bằng “Database là managed service; provider thực hiện automated backup theo policy X, service owner vẫn chịu trách nhiệm cấu hình retention và kiểm thử restore. Evidence là backup policy reference và restore exercise report ngày Y.” Trường hợp này thường là inherited/shared control, không phải N/A.

## 5. Phân biệt N/A, inherited control, compensating control và waiver

Đây là các trạng thái dễ bị nhầm lẫn nhất trong ORR.

| Khái niệm | Khi dùng | Cách ghi |
|---|---|---|
| Not Applicable | Điều kiện/đối tượng của tiêu chí không tồn tại trong scope | Lý do, scope, evidence và reassessment trigger |
| Inherited control | Nền tảng/vendor thực hiện một phần hoặc toàn bộ control | Provider/control owner, shared responsibility, evidence và phần service owner còn lại |
| Compensating control | Một kiểm soát khác giảm cùng rủi ro khi control chuẩn không khả thi | Risk addressed, control thay thế, effectiveness evidence và approver |
| Waiver/Risk acceptance | Tiêu chí áp dụng nhưng chưa đáp ứng; người có thẩm quyền chấp nhận rủi ro tạm thời | Gap, risk, mitigation, approver, expiry/deadline và remediation plan |
| Out of scope | Phần hệ thống không thuộc lần review này | Boundary, lý do loại trừ, owner khác và dependency/handoff |

### 5.1. Inherited control không phải N/A

Ví dụ, cloud provider vá hypervisor và physical host. Service team không trực tiếp quản lý host patching, nhưng cần xác nhận trách nhiệm provider, assurance evidence phù hợp và cách service team quản lý guest OS/container/image. Không thể ghi “patching N/A” cho toàn bộ hệ thống nếu service vẫn chịu trách nhiệm với image, dependency hoặc runtime.

### 5.2. Compensating control cần chứng minh hiệu lực

Nếu tiêu chí yêu cầu public endpoint phải có WAF nhưng kiến trúc dùng API gateway có policy tương đương, không tự đánh dấu N/A. Ghi control thay thế, cách nó đáp ứng mục tiêu bảo vệ, test evidence và người phê duyệt.

### 5.3. Waiver không làm tiêu chí biến mất

Nếu database production chưa có restore test nhưng release được cho phép với điều kiện bổ sung, tiêu chí vẫn là applicable và chưa đạt. Ghi `WAIVED` hoặc trạng thái tương ứng, kèm risk acceptance có thời hạn và action plan. Không dùng N/A để làm checklist trông hoàn tất.

## 6. Mức độ bằng chứng cần thiết

Không phải mọi tiêu chí cần cùng một loại evidence. Mức độ chứng minh phải tương xứng với rủi ro và hậu quả nếu kết luận N/A sai.

### 6.1. Thứ tự ưu tiên nguồn bằng chứng

Có thể ưu tiên:

1. **Runtime/configuration evidence:** resource inventory, deployed config, network/API gateway rules, database/queue inventory.
2. **Architecture/dependency evidence:** diagram, data-flow, service catalog và dependency register có owner/version.
3. **Policy/contract evidence:** responsibility matrix, vendor contract, platform service description hoặc security policy.
4. **Test/exercise evidence:** integration test, synthetic check, runtime scan hoặc exercise report.
5. **Owner attestation:** xác nhận của service/domain/platform owner khi được hỗ trợ bởi nguồn phù hợp.

Một sơ đồ kiến trúc có thể đã lỗi thời; một lệnh inventory có thể bỏ sót resource được tạo thủ công. Với tiêu chí rủi ro cao, nên đối chiếu nhiều nguồn độc lập.

### 6.2. Evidence reference phải truy cập được

Ghi:

- ID/tên tài liệu hoặc hệ thống nguồn.
- Version/revision hoặc timestamp.
- Vị trí/query/reference cụ thể.
- Người hoặc role xác nhận.
- Phạm vi mà evidence bao phủ.
- Giới hạn, sampling hoặc phần chưa kiểm chứng.

Không đưa secret, token, private key, dữ liệu cá nhân hoặc payload nhạy cảm vào lý do N/A. Dùng link có RBAC hoặc reference đã được mask.

### 6.3. Bằng chứng âm tính cần được thiết kế cẩn thận

Khẳng định “không có X” khó chứng minh hơn khẳng định “có X”. Ví dụ, không tìm thấy queue trong repository không chứng minh hệ thống không dùng managed queue. Để hỗ trợ kết luận không có queue, cần kiểm tra dependency inventory, runtime resource, configuration và data-flow phù hợp.

Ghi rõ giới hạn tìm kiếm. Nếu inventory chỉ bao phủ production region A, không dùng nó để kết luận mọi region đều không có queue.

## 7. Ghi N/A theo phạm vi và thời gian

N/A không phải thuộc tính vĩnh viễn của một service. Nó phụ thuộc kiến trúc, feature, data flow, deployment model, hợp đồng và ranh giới review tại một thời điểm.

### 7.1. Phạm vi tối thiểu

Mỗi kết luận cần nêu:

- Service/module hoặc component.
- Release/architecture revision.
- Environment và region/zone.
- Tenant/data class/workload nếu liên quan.
- Tiêu chí và phần tiêu chí được đánh giá.
- Khoảng thời gian hoặc ngày xác nhận.

### 7.2. N/A có thể chỉ đúng một phần

Ví dụ, service không có public ingress nhưng vẫn có outbound connection tới vendor. Tiêu chí về Internet-facing inbound WAF có thể N/A; tiêu chí về outbound egress control và TLS verification vẫn áp dụng. Không gộp tất cả network security thành một trạng thái N/A.

Tương tự, một service có thể không dùng queue cho synchronous request nhưng có scheduler tạo background job. Tiêu chí asynchronous processing có thể vẫn áp dụng cho job queue hoặc scheduler execution.

### 7.3. Gắn thời hạn hoặc trigger review

N/A nên được xem lại khi có:

- Thay đổi kiến trúc hoặc dependency.
- Thêm endpoint, region, tenant hoặc data class.
- Thêm queue, scheduler, event stream hoặc background worker.
- Thay đổi vendor/platform hoặc ranh giới trách nhiệm.
- Bật feature mới hoặc thay đổi traffic pattern.
- Thay đổi contract, regulation hoặc policy.
- Incident phát hiện điều kiện mà kết luận N/A trước đó không bao phủ.
- Release/major version mới làm thay đổi phạm vi.

Với tiêu chí gắn với một trạng thái có thể thay đổi nhanh, đặt ngày hết hiệu lực/review date. Với tiêu chí kiến trúc ổn định, có thể dùng trigger-based review nhưng vẫn cần review lại trong mỗi ORR có thay đổi lớn.

## 8. Ví dụ thực tế: khi nào N/A phù hợp?

### 8.1. Tiêu chí queue backlog

**Tiêu chí:** Có dashboard và alert cho queue depth, consumer lag và oldest message age.

**N/A có thể phù hợp khi:** service xử lý request đồng bộ, không publish/consume message, không có managed queue, stream hoặc background message worker trong production scope.

**Evidence phù hợp:** architecture/dependency diagram, deployed resource inventory, configuration và runtime dependency scan đã được xác nhận.

**Reassessment trigger:** thêm event-driven integration, async job hoặc broker.

**Không được ghi N/A khi:** service có message broker do platform team quản lý. Khi đó service vẫn có dependency và cần xác minh platform dashboard/alert, owner và cách service team nhận cảnh báo.

### 8.2. Tiêu chí multi-region failover

**Tiêu chí:** Có phương án failover sang region thứ hai.

**N/A có thể phù hợp khi:** service được thiết kế và phê duyệt chỉ chạy trong một region, không có cam kết hoặc yêu cầu multi-region; continuity strategy được xác định bằng phương án khác phù hợp với business impact, ví dụ restore/rebuild trong RTO đã thống nhất.

**Evidence phù hợp:** deployment topology, service criticality/continuity decision và RTO/RPO approval.

**Reassessment trigger:** thay đổi tier/criticality, SLA/SLO, business requirement hoặc mở rộng region.

**Lưu ý:** N/A cho active-active hoặc cross-region failover không có nghĩa N/A cho backup, restore, zone resilience hoặc continuity plan. Các tiêu chí đó cần được đánh giá riêng.

### 8.3. Tiêu chí public endpoint/WAF

**Tiêu chí:** Public ingress phải đi qua WAF và có kiểm tra rule.

**N/A có thể phù hợp khi:** service không có inbound endpoint từ Internet; chỉ nhận traffic từ private network/service mesh được xác định rõ.

**Evidence phù hợp:** ingress/gateway configuration, network policy, endpoint inventory và external exposure scan.

**Reassessment trigger:** mở public API, custom domain, partner ingress hoặc thay đổi network boundary.

**Không được ghi N/A khi:** service không có public endpoint nhưng có outbound API đến vendor. Egress security, TLS, credential và vendor dependency vẫn áp dụng.

### 8.4. Tiêu chí dữ liệu cá nhân

**Tiêu chí:** Có quy trình xử lý request truy cập/xóa dữ liệu cá nhân.

**N/A có thể phù hợp khi:** data-flow và data classification được owner xác nhận cho thấy service không thu thập, xử lý, lưu hoặc chuyển tiếp dữ liệu thuộc phạm vi quy định liên quan.

**Evidence phù hợp:** data inventory, schema/data-flow review, log/payload classification và privacy assessment có version.

**Reassessment trigger:** thêm field, telemetry, analytics, user identity, export hoặc vendor data sharing.

**Lưu ý:** Không suy luận “không lưu dữ liệu” từ việc database không nằm trong service. Service có thể log, cache hoặc chuyển tiếp dữ liệu cá nhân.

### 8.5. Tiêu chí database backup/restore

**Tiêu chí:** Service có backup và restore test cho dữ liệu production.

**N/A có thể phù hợp khi:** service thực sự không giữ state/dữ liệu bền vững và không sở hữu resource nào cần backup; mọi state được tái tạo từ source of truth đã xác định.

**Evidence phù hợp:** architecture, storage inventory, volume/object store inventory, data-flow và xác nhận service owner.

**Reassessment trigger:** thêm persistent volume, object storage, local state, database, file upload hoặc dữ liệu cấu hình không thể tái tạo.

**Không được ghi N/A khi:** dùng managed database hoặc managed object storage. Provider có thể thực hiện backup nhưng service vẫn phải xác minh retention, restore responsibility và data recovery.

### 8.6. Tiêu chí vendor support escalation

**Tiêu chí:** Có support contract và escalation path cho vendor dependency critical.

**N/A có thể phù hợp khi:** dependency inventory chứng minh service không dùng third-party/vendor service trong runtime hoặc operational recovery scope.

**Evidence phù hợp:** dependency register, egress inventory, integration catalog và owner attestation.

**Reassessment trigger:** thêm SaaS/API provider, managed external service, support vendor hoặc outsourced operations.

**Lưu ý:** Cloud provider có thể là vendor dù service không gọi API của bên thứ ba trực tiếp. Cần đánh giá ranh giới trách nhiệm và support dependency của nền tảng đang sử dụng.

### 8.7. Tiêu chí on-call/paging

**Tiêu chí:** Có lịch on-call và paging cho production incident.

**N/A có thể phù hợp khi:** đối tượng thực sự nằm ngoài production scope và không có trách nhiệm vận hành production; tuy nhiên phải ghi rõ service owner/đội chịu trách nhiệm ở cấp hệ thống hoặc môi trường.

**Evidence phù hợp:** service tier, deployment scope, support model và ownership matrix.

**Reassessment trigger:** đưa service vào production, mở rộng user base hoặc tăng criticality.

**Không được ghi N/A chỉ vì:** team không có lịch on-call. Thiếu người trực là một readiness gap cần giải quyết, không phải lý do để bỏ tiêu chí.

## 9. Các trường hợp không được dùng N/A

Một số lý do nghe có vẻ hợp lý nhưng thực chất thể hiện thiếu kiểm soát.

| Lý do được nêu | Trạng thái phù hợp hơn | Vì sao |
|---|---|---|
| Chưa có dashboard/alert | `FAIL` hoặc `NOT_TESTED` | Điều kiện áp dụng có, kiểm soát chưa được chứng minh |
| Không biết service có queue không | `UNKNOWN` | Chưa xác định dependency |
| Cloud provider quản lý database | `PASS` cho inherited control nếu có evidence; hoặc `PARTIAL` | Trách nhiệm backup/restore thường được chia sẻ |
| Team khác chịu trách nhiệm | `OUT_OF_SCOPE` cho phần thực hiện, kèm owner/handoff; tiêu chí tổng thể vẫn phải có kết quả | Trách nhiệm không biến mất khi chuyển team |
| Chưa có thời gian kiểm thử | `NOT_TESTED` | Thiếu thời gian không làm tiêu chí không áp dụng |
| Không có người phê duyệt | `BLOCKED` hoặc `FAIL` theo policy | Thiếu governance/authority |
| Control quá khó hoặc tốn chi phí | `WAIVED`/`RISK_ACCEPTED` nếu được duyệt | Chi phí không làm rủi ro biến mất |
| Không có bằng chứng | `UNKNOWN` hoặc `NOT_TESTED` | Không thể xác minh điều kiện |
| Chưa triển khai tính năng | Tùy scope: N/A cho release hiện tại hoặc `NOT_READY` cho release sắp bật | Cần nêu chính xác thời điểm và feature flag state |
| Không có incident trước đây | Không phải lý do N/A | Không có incident không chứng minh control không cần thiết |

## 10. N/A trong checklist có tiêu chí điều kiện

Checklist nên diễn đạt rõ điều kiện áp dụng thay vì để reviewer tự đoán.

Ví dụ:

| Tiêu chí | Điều kiện áp dụng | Nếu điều kiện không tồn tại |
|---|---|---|
| Queue lag alert | Service có consumer hoặc async message workflow | N/A nếu evidence chứng minh không có consumer/queue trong scope |
| Database restore test | Service sở hữu hoặc phụ thuộc persistent data store | Nếu managed store, đánh giá inherited/shared control; chỉ N/A khi không có persistent state cần khôi phục |
| Public WAF | Service có public inbound endpoint | N/A nếu không có public ingress và network exposure evidence xác nhận |
| Cross-region failover | Service tier/business continuity yêu cầu multi-region | N/A chỉ khi continuity decision phê duyệt chiến lược khác; các recovery control khác vẫn áp dụng |
| Vendor support escalation | Có vendor dependency critical | N/A nếu dependency inventory chứng minh không có vendor trong scope |
| Personal data deletion | Service xử lý dữ liệu thuộc phạm vi yêu cầu | N/A nếu data-flow/classification xác nhận không xử lý dữ liệu đó |

Khi thiết kế checklist, có thể thêm `applicability_condition` và yêu cầu reviewer ghi evidence cho điều kiện. Nếu điều kiện chưa được đánh giá, trạng thái phải là `UNKNOWN` thay vì N/A.

## 11. Phê duyệt kết luận N/A

Không phải ai cũng có quyền loại một tiêu chí khỏi ORR. Người xác nhận cần hiểu cả tiêu chí và kiến trúc/phạm vi liên quan.

### 11.1. Vai trò

- **Criterion owner:** định nghĩa mục tiêu và điều kiện áp dụng của tiêu chí.
- **Service owner:** xác nhận kiến trúc, workload và phạm vi dịch vụ.
- **Domain owner:** xác nhận semantics dữ liệu hoặc nghiệp vụ khi liên quan.
- **Platform/dependency owner:** xác nhận kiểm soát kế thừa và ranh giới trách nhiệm.
- **Reviewer/ORR facilitator:** kiểm tra lý do, evidence và tính nhất quán.
- **Risk/security approver:** xem xét khi kết luận ảnh hưởng kiểm soát bảo mật, dữ liệu hoặc rủi ro lớn.

Một service owner có thể xác nhận service không dùng queue, nhưng tiêu chí liên quan platform shared queue có thể cần platform owner xác nhận. Một kết luận về dữ liệu cá nhân cần data/privacy owner nếu tổ chức yêu cầu.

### 11.2. Phê duyệt theo rủi ro

Tiêu chí có thể ảnh hưởng trực tiếp đến data loss, security, continuity hoặc customer impact cần reviewer có thẩm quyền phù hợp. Không yêu cầu nhiều cấp duyệt cho tiêu chí ít rủi ro nếu policy không cần; nhưng không để người viết tự phê duyệt kết luận N/A cho một kiểm soát high-impact khi cần independent review.

### 11.3. Reviewer cần kiểm tra gì?

1. Tiêu chí có được hiểu đúng không?
2. Scope có đủ rõ và đúng release/environment không?
3. Lý do có mô tả điều kiện không tồn tại hay chỉ là ý kiến?
4. Evidence có trực tiếp, mới và bao phủ scope không?
5. Có shared/inherited responsibility bị bỏ sót không?
6. Có control thay thế hoặc risk acceptance cần ghi riêng không?
7. Trigger đánh giá lại có cụ thể và có owner không?
8. Kết luận có nhất quán với các tiêu chí liên quan khác không?

## 12. Quản lý thay đổi và đánh giá lại N/A

Một N/A hợp lệ hôm nay có thể trở thành tiêu chí bắt buộc sau một thay đổi nhỏ.

### 12.1. Trigger đánh giá lại

Gắn N/A với các event cụ thể:

- Architecture/dependency change.
- New endpoint, region, tenant hoặc workload.
- New data store, queue, scheduler hoặc vendor integration.
- Data classification/privacy assessment change.
- Service tier, SLO, RTO/RPO hoặc business criticality change.
- Change owner/platform responsibility.
- Contract, regulation hoặc security policy update.
- Incident/postmortem phát hiện điều kiện chưa được bao phủ.
- Major release hoặc feature flag bật capability mới.

### 12.2. Tự động đưa N/A vào review queue

Nếu service catalog hoặc change management có event, có thể liên kết event với tiêu chí N/A để tạo review task. Ví dụ, khi thêm managed queue vào dependency inventory, hệ thống mở lại các tiêu chí queue monitoring, backlog alert và replay runbook đã được đánh dấu N/A trước đó.

Không tự động chuyển N/A thành PASS khi có thay đổi. Chỉ chuyển trạng thái sau khi tiêu chí được đánh giá và có evidence mới.

### 12.3. Lưu lịch sử, không ghi đè lý do cũ

Giữ lại ai đã đưa ra kết luận, evidence nào được dùng và khi nào kết luận thay đổi. Nếu N/A được thay bằng PASS/FAIL, lưu cả trạng thái trước đó và lý do đánh giá lại. Điều này giúp reviewer hiểu tại sao kết luận cũ từng hợp lệ trong scope trước.

## 13. Mẫu record cho tiêu chí N/A

Một record đầy đủ có thể dùng cấu trúc sau:

```yaml
criterion_assessment:
  criterion_id: ORR-ASYNC-OBS-001
  title: "Queue depth, consumer lag and oldest message age are monitored"
  status: NOT_APPLICABLE
  applicability:
    scope:
      service: "[service name]"
      release: "[release or architecture revision]"
      environment: production
      regions: ["[region list] "]
    condition: "A production asynchronous message consumer exists"
    condition_result: false
  rationale:
    statement: >-
      The assessed production service has no queue, stream consumer,
      message broker integration or background message worker.
      Requests are processed synchronously in the request path.
    evidence:
      - reference: "[architecture/dependency inventory reference]"
        revision: "[revision]"
        verified_at: "[UTC timestamp]"
      - reference: "[deployed resource/config inventory]"
        scope: "[environment and region coverage]"
        verified_at: "[UTC timestamp]"
    limitations:
      - "[coverage limitation, or none]"
  controls:
    inherited: false
    compensating: "[none or approved control reference]"
    residual_risk: "[none identified or describe]"
  reassessment:
    triggers:
      - "Add a queue, event stream or asynchronous worker"
      - "Introduce a vendor integration that processes messages asynchronously"
    owner: "[service owner/team]"
    review_by: "[date or next ORR/change event]"
  decision:
    assessed_by: "[role/identity]"
    reviewed_by: "[independent reviewer role]"
    approved_by: "[approver if required]"
    decided_at: "[UTC timestamp]"
    decision_reference: "[ORR record/reference]"
```

Đây là mẫu metadata, không phải schema bắt buộc của một công cụ cụ thể. Dùng trạng thái, field và format được ORR system hỗ trợ; giữ nguyên ý nghĩa của N/A, evidence, scope và reassessment trigger.

## 14. Mẫu câu lý do N/A có thể tái sử dụng

### 14.1. Không có queue/consumer

> Tiêu chí giám sát queue backlog không áp dụng cho service `X` trong production release `Y` vì service không publish/consume message và không có background message worker trong phạm vi đánh giá. Kết luận được xác nhận bằng dependency inventory revision `Z`, deployment resource inventory của các region `A/B` và xác nhận của service owner ngày `D`. Đánh giá lại khi thêm broker, stream hoặc asynchronous worker.

### 14.2. Không có public inbound endpoint

> Tiêu chí WAF dành cho public inbound endpoint không áp dụng cho component `X` vì component không expose endpoint từ Internet; traffic inbound chỉ đến từ gateway nội bộ theo network policy `P`. Bằng chứng gồm ingress inventory, gateway configuration và external exposure scan ngày `D`. Các kiểm soát outbound egress và TLS vẫn được đánh giá riêng. Đánh giá lại khi mở public API hoặc partner ingress.

### 14.3. Không giữ persistent state

> Tiêu chí backup dữ liệu do service sở hữu không áp dụng cho stateless component `X` vì component không lưu persistent data trên database, object store hoặc durable volume; state cần thiết được lấy từ source of truth `Y` và có thể tái tạo theo quy trình `Z`. Kết luận được hỗ trợ bởi storage/resource inventory và data-flow review revision `R`. Đánh giá lại khi thêm persistent storage hoặc local state không thể tái tạo.

### 14.4. Không xử lý data class cụ thể

> Tiêu chí xử lý dữ liệu thuộc class `C` không áp dụng cho service `X` trong scope `S` vì data inventory và data-flow assessment revision `R` xác nhận service không thu thập, lưu, xử lý hoặc chuyển tiếp loại dữ liệu này. Log/telemetry fields đã được kiểm tra theo reference `L`. Đánh giá lại khi thêm field, integration hoặc luồng dữ liệu mới.

Các mẫu trên cần thay bằng evidence thật và được owner phù hợp xác nhận. Không sao chép câu mẫu nếu điều kiện thực tế khác.

## 15. Những lỗi thường gặp khi ghi N/A

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ ghi `N/A` | Reviewer không biết lý do | Ghi điều kiện không tồn tại, scope và evidence |
| Dùng N/A cho việc chưa làm | Che giấu readiness gap | Dùng FAIL/NOT_TESTED/BLOCKED đúng nghĩa |
| Dùng N/A vì thiếu owner | Trách nhiệm vận hành bị bỏ trống | Xác định owner; escalates nếu chưa có |
| Dùng N/A vì platform quản lý | Bỏ sót shared responsibility | Ghi inherited control và evidence provider/platform |
| Không giới hạn scope | Kết luận bị áp dụng quá rộng | Nêu release, environment, region, tenant và data class |
| Evidence chỉ là lời xác nhận | Khó kiểm chứng độc lập | Dẫn inventory, config, architecture hoặc test evidence |
| Không ghi giới hạn evidence | Kết luận có vẻ chắc chắn hơn dữ liệu | Nêu coverage, sampling và nguồn chưa kiểm tra |
| Không có reassessment trigger | N/A tồn tại sau khi kiến trúc đổi | Gắn trigger, owner và review date |
| Gộp nhiều control vào một N/A | Một phần áp dụng bị bỏ qua | Tách tiêu chí theo control objective |
| Dùng waiver như N/A | Rủi ro chưa xử lý bị che đi | Ghi waiver/risk acceptance có expiry và remediation |
| Không lưu lịch sử | Không biết vì sao trạng thái thay đổi | Version hóa assessment và decision record |

## 16. Checklist reviewer cho một kết luận N/A

Reviewer có thể dùng các câu hỏi sau:

1. Tiêu chí và control objective có được diễn giải đúng không?
2. Điều kiện áp dụng đã được xác định rõ chưa?
3. Scope service/release/environment/region/tenant có đầy đủ không?
4. Lý do mô tả một điều kiện thực sự không tồn tại hay chỉ nêu sự bất tiện?
5. Evidence có nguồn, revision, timestamp và coverage rõ không?
6. Có đối chiếu runtime/configuration với architecture/dependency inventory không?
7. Có shared responsibility hoặc inherited control cần đánh giá không?
8. Có control thay thế/compensating control hay waiver bị nhầm thành N/A không?
9. Có phần nào của tiêu chí vẫn áp dụng và cần đánh giá riêng không?
10. Residual risk và limitation có được ghi rõ không?
11. Ai xác nhận và ai review độc lập khi cần?
12. Có trigger/date/owner để đánh giá lại không?
13. Kết luận có nhất quán với các tiêu chí phụ thuộc không?
14. Evidence reference có thể truy cập bằng quyền phù hợp không?

Nếu một câu hỏi trọng yếu chưa trả lời được, reviewer nên yêu cầu bổ sung evidence hoặc chuyển trạng thái sang UNKNOWN/BLOCKED thay vì chấp nhận N/A.

## 17. Checklist ORR cho quản lý N/A

Reviewer cần xác nhận:

1. Bộ tiêu chí có định nghĩa điều kiện áp dụng và trạng thái kết quả nhất quán.
2. N/A được phân biệt với PASS, FAIL, PARTIAL, NOT_TESTED, UNKNOWN, BLOCKED và WAIVED.
3. Mỗi N/A có rationale cụ thể, không chỉ có nhãn hoặc câu chung chung.
4. Scope bao gồm service/release/environment/region/tenant/data class liên quan.
5. Evidence có source, revision/time, reference và coverage.
6. Bằng chứng âm tính được hỗ trợ bởi inventory/config/runtime review phù hợp.
7. Inherited/shared controls được xác định và không bị loại bỏ nhầm.
8. Compensating control và risk waiver có approval/evidence riêng.
9. Người xác nhận và reviewer có thẩm quyền phù hợp với rủi ro.
10. Reassessment trigger, owner và review date được ghi.
11. Thay đổi kiến trúc/dependency có thể mở lại tiêu chí N/A.
12. Lịch sử quyết định và evidence được giữ theo retention policy.
13. Các N/A critical được xem xét trong ORR sign-off và không làm mất coverage của control objective.

Các thiếu sót có thể chặn ORR gồm: dùng N/A để che một control chưa triển khai; không có bằng chứng cho khẳng định không tồn tại dependency/data path; loại bỏ nhầm trách nhiệm của platform/vendor; hoặc bỏ qua tiêu chí high-impact mà không có reviewer có thẩm quyền. Nếu chưa đủ evidence, trạng thái phải phản ánh sự chưa chắc chắn và có owner/deadline xử lý.

## 18. Tiêu chí hoàn thành

Một kết luận N/A đủ rõ để đưa vào hồ sơ ORR khi người review độc lập có thể trả lời:

- Tiêu chí nào được đánh giá và mục tiêu kiểm soát của nó là gì?
- Phạm vi nào được kết luận N/A?
- Điều kiện nào khiến tiêu chí không áp dụng trong phạm vi đó?
- Bằng chứng nào xác nhận điều kiện, evidence bao phủ tới đâu và có giới hạn gì?
- Có inherited/shared responsibility hoặc control thay thế nào không?
- Có residual risk nào cần ghi nhận riêng không?
- Ai xác nhận, ai review và quyết định được lưu ở đâu?
- Thay đổi nào sẽ khiến kết luận cần được đánh giá lại?

Ghi nhận N/A có chất lượng giúp checklist phản ánh đúng kiến trúc và phạm vi dịch vụ, đồng thời giữ lại tính minh bạch của quyết định. Khi lý do cụ thể đi cùng evidence, owner, scope và trigger đánh giá lại, reviewer có thể phân biệt tiêu chí thật sự không áp dụng với một khoảng trống vận hành cần khắc phục, từ đó đưa ra quyết định readiness dựa trên bằng chứng.
