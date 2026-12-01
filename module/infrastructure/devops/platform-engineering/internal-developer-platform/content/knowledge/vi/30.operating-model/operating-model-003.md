# Công bố cam kết hỗ trợ, giờ phục vụ và đường báo sự cố

Internal Developer Platform (IDP) là sản phẩm nội bộ mà nhiều team phụ thuộc để tạo service, cấp tài nguyên, triển khai workload và vận hành môi trường. Khi portal không truy cập được, provisioning bị kẹt, credential không cấp được hoặc deployment pipeline dừng, developer cần biết nơi báo sự cố, thời điểm có người tiếp nhận và thông tin nào sẽ được cập nhật.

Một operating model rõ ràng cần công bố **cam kết hỗ trợ (support commitments)**, **giờ phục vụ (service hours)** và **đường báo sự cố (incident reporting path)** theo từng capability. Cam kết hỗ trợ nêu kênh nào được giám sát, ai chịu trách nhiệm tiếp nhận, thời gian phản hồi ban đầu, cách phân loại và cách escalation. Giờ phục vụ nêu khoảng thời gian có người hỗ trợ theo múi giờ và ngày làm việc. Đường báo sự cố mô tả cách tạo ticket hoặc page on-call, thông tin cần cung cấp, cách theo dõi và cách liên hệ khi incident nghiêm trọng.

Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, những thông tin này cần xuất hiện tại service catalog, portal, documentation và các điểm developer thường dùng. Mỗi capability nên có support owner, service hours, severity definitions, contact channels, response targets, escalation route và trạng thái hiện tại. Cam kết phải phản ánh năng lực trực thật và dependency thực tế; không công bố hỗ trợ 24x7 nếu không có người trực, quy trình escalation và quyền xử lý ngoài giờ.

## 1. Vì sao cần công bố cam kết hỗ trợ

Developer thường chỉ nhìn thấy giao diện của platform. Họ không biết API, workflow engine, worker, cloud provider adapter hay identity service nào đang gặp vấn đề. Khi một thao tác thất bại, họ cần trả lời nhanh các câu hỏi:
- Đây là lỗi đã biết hay cần báo incident mới?
- Có kênh nào được giám sát ngay lúc này?
- Incident này có được tiếp nhận ngoài giờ không?
- Khi nào sẽ có phản hồi đầu tiên?
- Ai đang điều phối và cập nhật tình hình?
- Có workaround an toàn nào?
- Khi nào nên escalation hoặc chuyển sang incident bridge?

Cam kết hỗ trợ giúp giảm thời gian tìm đúng người, hạn chế báo trùng và tạo kỳ vọng thống nhất. Nó cũng giúp platform team đo năng lực support thay vì chỉ đo uptime của API.

### 1.1. Hỗ trợ là một phần của sản phẩm platform

Một IDP capability không hoàn chỉnh nếu developer chỉ biết cách dùng khi mọi thứ hoạt động bình thường. Sản phẩm cần có:
- Tài liệu onboarding và cách tự xử lý lỗi phổ biến.
- Service status và thông báo maintenance.
- Kênh hỗ trợ câu hỏi thông thường.
- Kênh báo incident với mức độ ưu tiên.
- On-call hoặc escalation cho sự cố critical.
- Hướng dẫn security incident và data exposure.
- Cách theo dõi ticket và nhận thông tin cập nhật.
- Quy trình đóng incident và chia sẻ post-incident review khi phù hợp.

### 1.2. Công bố đúng phạm vi

IDP có nhiều capability với mức độ critical khác nhau. Portal có thể cần hỗ trợ trong giờ làm việc; provisioning API production có thể cần on-call ngoài giờ; sandbox environment có thể chỉ được hỗ trợ best-effort. Không nên gộp tất cả thành một cam kết chung.

Ví dụ:
- Portal và service catalog: hỗ trợ sử dụng trong giờ làm việc, incident ảnh hưởng diện rộng có escalation.
- Provisioning production: on-call 24x7 cho incident severity cao nếu đã tổ chức đủ coverage.
- Template catalog: hỗ trợ theo giờ làm việc; lỗi template có workaround hoặc rollback.
- Sandbox/preview environment: hỗ trợ theo giờ làm việc, không có cam kết khôi phục ngoài giờ.
- Security incident: có đường báo riêng và escalation ngay theo quy trình security response.


## 2. Phân biệt các loại cam kết

Các thuật ngữ liên quan nhưng không thể dùng thay thế nhau.

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| Service hours | Khoảng thời gian capability được cung cấp hoặc duy trì | Portal sẵn sàng 24x7 |
| Support hours | Khoảng thời gian có người tiếp nhận yêu cầu hỗ trợ thông thường | Thứ Hai–Thứ Sáu, 09:00–17:00 ICT |
| On-call coverage | Khoảng thời gian có người được phân công nhận page và xử lý incident | 24x7 cho severity 1 |
| Initial response target | Mục tiêu từ lúc nhận báo cáo hợp lệ đến khi có người xác nhận và bắt đầu triage | P1: 15 phút |
| Triage target | Mục tiêu để xác định scope, severity, owner và bước tiếp theo | P2: 30 phút |
| Mitigation/restore target | Mục tiêu khôi phục capability hoặc giảm impact | Theo SLO/incident playbook |
| Resolution target | Mục tiêu giải quyết nguyên nhân và đóng issue | Có thể dài hơn thời gian restore |
| SLA | Cam kết dịch vụ chính thức giữa các bên, có phạm vi và hệ quả được thỏa thuận | Availability commitment theo hợp đồng nội bộ |
| SLO | Mục tiêu vận hành đo được của service | Availability 99.9% theo cửa sổ đo |
| OLA | Cam kết vận hành giữa các team nội bộ để hỗ trợ SLA/SLO | Identity team phản hồi dependency incident |
| UC | Cam kết với nhà cung cấp hoặc bên ngoài | Cloud provider support plan |

### 2.1. Service hours không phải support hours

Một API có thể hoạt động 24x7 nhưng đội hỗ trợ chỉ trực 08:00–18:00. Nếu API ngừng lúc nửa đêm, người dùng cần biết incident severity nào kích hoạt on-call. Ngược lại, một capability có thể chỉ được vận hành theo lịch, ví dụ môi trường thử nghiệm tự tắt ngoài giờ, dù support desk vẫn tiếp nhận ticket.

### 2.2. Response time không phải resolution time

Initial response là thời gian để con người hoặc hệ thống support xác nhận đã nhận yêu cầu, gán owner và bắt đầu triage. Nó không có nghĩa lỗi sẽ được sửa trong cùng khoảng thời gian.

Resolution phụ thuộc vào nguyên nhân, dependency, nhà cung cấp và mức độ phức tạp. Nên công bố riêng:
- Acknowledgement/initial response.
- Triage hoặc update đầu tiên.
- Mitigation/restore objective nếu có cơ sở.
- Update cadence khi incident còn mở.
- Resolution expectation hoặc trạng thái next review.

Không hứa “giải quyết trong 1 giờ” nếu team không kiểm soát được provider, data recovery hoặc thay đổi cần approval.

### 2.3. Target, commitment và guarantee

Một target nội bộ là mục tiêu vận hành để đo và cải thiện. Commitment là điều tổ chức công bố sẽ thực hiện trong một phạm vi cụ thể. Guarantee hoặc SLA có thể mang hệ quả chính thức. Tài liệu phải nói rõ loại nào đang được công bố.

Ví dụ, P1 initial response target 15 phút không tự động có nghĩa mọi P1 sẽ được giải quyết trong 15 phút. Nếu đây chỉ là mục tiêu nội bộ, hãy gọi đúng là target và ghi rõ cách đo.

## 3. Mô hình hỗ trợ theo capability

Service catalog nên công bố support profile cho từng capability hoặc service. Một profile tối thiểu gồm:
- Service/capability name và mô tả.
- Business criticality và supported environments.
- Service owner và support owner.
- Support hours và timezone.
- On-call coverage theo severity.
- Kênh self-service, ticket, chat và emergency page.
- Severity definitions.
- Initial response/triage targets.
- Update cadence.
- Escalation path.
- Dependencies và external support limitations.
- Maintenance window và status page.
- Link runbook, known issues và recovery guidance.

### 3.1. Ví dụ ma trận support profile

| Capability | Service hours | Hỗ trợ thường lệ | Incident ngoài giờ |
|---|---|---|---|
| Developer portal | 24x7 nếu nền tảng được thiết kế liên tục | Giờ làm việc | P1/P2 theo on-call policy |
| Service catalog | 24x7 read access | Giờ làm việc | Incident diện rộng theo severity |
| Provisioning API | 24x7 hoặc theo capability contract | Giờ làm việc | P1/P2 có on-call nếu được công bố |
| Template catalog | Theo availability của portal/repository | Giờ làm việc | Best-effort trừ incident diện rộng |
| Shared identity integration | Theo dependency contract | Giờ làm việc | Escalate theo security/availability severity |
| Sandbox/preview environments | Có thể có lịch hoạt động/TTL | Giờ làm việc | Không mặc định có restore ngoài giờ |
| Production deployment path | Theo lịch deploy và runtime service | Giờ làm việc | P1/P2 theo service on-call |
| Documentation | Thường truy cập 24x7 | Kênh feedback giờ làm việc | Incident nếu thông tin sai gây impact nghiêm trọng |

Bảng là ví dụ để thiết kế. Mỗi tổ chức phải thay bằng lịch và coverage thực tế.

### 3.2. Service owner và support owner

Service owner chịu trách nhiệm về kết quả, roadmap, SLO và quyết định sản phẩm. Support owner tổ chức tiếp nhận và điều phối yêu cầu. Hai vai trò có thể cùng một team nhưng trách nhiệm cần được nêu rõ.

Với shared dependency, platform team có thể là front door tiếp nhận incident, sau đó điều phối sang identity, network, cloud foundation hoặc security team. Developer không cần tự tìm sơ đồ tổ chức nội bộ để báo lỗi.

### 3.3. Support boundary

Công bố rõ điều platform team hỗ trợ và điều thuộc trách nhiệm consumer:
- Platform quản lý API, workflow, template chuẩn, provider integration và shared runtime.
- Service team quản lý application code, application configuration và business logic.
- Cloud foundation quản lý account/landing zone/network nền.
- Security team quản lý incident bảo mật và policy authority.
- Vendor/provider xử lý lỗi thuộc dịch vụ bên ngoài theo support plan.

Boundary không nên được dùng để đẩy ticket qua lại. Front door phải nhận báo cáo, giữ ownership điều phối và mời đúng resolver group.

## 4. Xác định giờ phục vụ và lịch trực

Một lịch hỗ trợ cần cụ thể tới ngày, giờ, timezone, ngày nghỉ và cách xử lý khi không có người trực.

### 4.1. Giờ hỗ trợ thông thường

Một công bố rõ ràng có thể viết:

> Hỗ trợ thông thường: Thứ Hai đến Thứ Sáu, 09:00–17:00, giờ Việt Nam (ICT, UTC+7), trừ ngày nghỉ theo lịch công ty. Ticket gửi ngoài khung giờ sẽ được tiếp nhận vào ngày làm việc tiếp theo.

Cần nêu:
- Ngày áp dụng.
- Giờ bắt đầu/kết thúc.
- Múi giờ và UTC offset.
- Lịch ngày nghỉ.
- Cách tính giờ phản hồi khi ticket gửi ngoài giờ.
- Kênh nào được giám sát trong khung giờ.
- Thời gian maintenance hoặc support blackout nếu có.

Tránh viết “giờ hành chính” vì mỗi quốc gia và tổ chức có thể hiểu khác nhau.

### 4.2. On-call coverage

On-call là phân công người có trách nhiệm nhận alert/page ngoài giờ. Công bố:
- Capability nào có on-call.
- Severity nào được page.
- Primary và secondary responder.
- Escalation nếu không acknowledge.
- Incident commander hoặc duty manager.
- Cách chuyển ca và handover.
- Quyền truy cập khẩn cấp.
- Backup nếu primary không phản hồi.
- Quy trình khi hệ thống paging bị lỗi.

Không công bố “24x7 support” chỉ vì có monitoring 24x7. Monitoring phát hiện vấn đề; on-call coverage đảm bảo có người được đánh thức và có khả năng hành động.

### 4.3. Lịch trực theo severity

Có thể dùng mô hình:
- P1: 24x7 page primary on-call; escalate secondary/incident commander nếu không acknowledge.
- P2: 24x7 hoặc theo service-specific coverage nếu impact lớn và đang lan rộng.
- P3: xử lý trong support hours theo queue.
- P4: xử lý best-effort hoặc theo backlog.

Mô hình phải khớp với staffing và service criticality. Không dùng P1 cho mọi request bị block; nếu page quá nhiều, on-call fatigue sẽ làm giảm khả năng phản ứng với incident thật.

### 4.4. Follow-the-sun và nhiều múi giờ

Nếu hỗ trợ qua nhiều khu vực, phải định nghĩa thời điểm handover và owner theo từng region. Tránh khoảng trống giữa ca hoặc hai team cùng nghĩ team kia đang trực. Ghi timestamp theo UTC trong incident record và hiển thị local timezone cho người báo cáo.

### 4.5. Maintenance window

Công bố:
- Lịch maintenance định kỳ.
- Thời gian thông báo trước.
- Capability bị ảnh hưởng.
- Mức degradation dự kiến.
- Workaround.
- Người liên hệ khi maintenance gây impact vượt kế hoạch.
- Cách phân biệt maintenance đã thông báo với incident ngoài kế hoạch.

Maintenance window không tự động miễn trách nhiệm xử lý nếu thay đổi gây outage vượt phạm vi công bố.

## 5. Phân loại severity theo impact và urgency

Severity phản ánh mức độ ảnh hưởng tới người dùng và dịch vụ. Priority có thể còn tính deadline, business criticality hoặc yêu cầu điều phối. Cần có định nghĩa nhất quán để người báo cáo và support team không dùng severity theo cảm tính.

### 5.1. Các yếu tố đánh giá

- **Impact:** số lượng developer, team, service hoặc environment bị ảnh hưởng.
- **Criticality:** workload production, release deadline hoặc business process có bị ảnh hưởng không.
- **Scope:** một user, một team, một region hay toàn platform.
- **Availability:** capability không dùng được hay chỉ degraded.
- **Data/security:** có mất dữ liệu, lộ secret hoặc vi phạm isolation không.
- **Workaround:** có đường thay thế an toàn không.
- **Urgency:** thời gian trước khi impact trở nên nghiêm trọng hơn.
- **Duration:** vấn đề kéo dài bao lâu và có xu hướng lan rộng không.

### 5.2. Ví dụ severity matrix

| Mức | Mô tả | Ví dụ | Hướng tiếp nhận |
|---|---|---|---|
| P1 Critical | Nhiều team hoặc production workload bị ảnh hưởng nghiêm trọng; không có workaround an toàn; hoặc có security/data incident nghiêm trọng | Provisioning production trên diện rộng dừng; credential compromise; cross-tenant exposure | Page 24x7, incident command và cập nhật thường xuyên |
| P2 High | Một capability quan trọng bị suy giảm; nhiều service/team bị ảnh hưởng; workaround hạn chế hoặc rủi ro | Deployment production thất bại diện rộng; identity integration lỗi cho một domain | On-call theo coverage đã công bố hoặc escalation nhanh |
| P3 Medium | Ảnh hưởng giới hạn; có workaround; không có nguy cơ lan rộng ngay | Một template lỗi; một team không tạo được sandbox | Ticket queue trong support hours |
| P4 Low | Câu hỏi, yêu cầu cải tiến hoặc lỗi nhỏ không chặn công việc | Cần thêm field trong catalog; tài liệu chưa rõ | Backlog hoặc support queue |

Severity cần được xác nhận bởi support/incident lead. Người báo cáo có thể đề xuất mức độ, nhưng incident commander có quyền điều chỉnh khi có thêm evidence.

### 5.3. P1 không chỉ là “rất gấp”

P1 cần có tiêu chí khách quan. Một developer gặp lỗi ở một sandbox có thể rất gấp với deadline cá nhân nhưng chưa chắc là incident critical của platform. Ngược lại, một lỗi âm thầm làm lộ secret có thể là P1 dù chưa có nhiều ticket.

### 5.4. Security incident có đường riêng

Nghi ngờ credential compromise, secret exposure, cross-tenant access, malicious activity hoặc data exfiltration phải dùng security incident path. Không đăng secret, token, personal data hoặc exploit detail trong kênh chat công khai. Kênh security cần hỗ trợ confidential reporting và escalation theo incident response policy.

### 5.5. Reclassify severity

Severity có thể tăng hoặc giảm khi có dữ liệu mới:
- Tăng khi scope lan rộng, workaround thất bại hoặc có data/security impact.
- Giảm khi impact đã được containment và service ổn định.
- Ghi lại người quyết định, timestamp và lý do.
- Thông báo thay đổi severity cho người báo cáo và resolver group.

## 6. Thiết kế đường báo sự cố

Đường báo sự cố cần đủ đơn giản để developer tìm thấy trong lúc hệ thống đang lỗi. Một đường báo tốt có front door rõ ràng, định tuyến theo capability và cơ chế escalation theo severity.

### 6.1. Các kênh tiếp nhận

| Kênh | Dùng cho | Giới hạn cần công bố |
|---|---|---|
| Service portal/support form | Câu hỏi, lỗi thông thường, request cần theo dõi | Không dùng cho P1 nếu form không tạo page |
| Ticketing system | P3/P4, yêu cầu có lịch sử và SLA/target | Có thể được xử lý trong support hours |
| Support chat | Hỏi nhanh, xác nhận known issue, phối hợp trong giờ hỗ trợ | Chat không thay ticket nếu cần theo dõi dài hạn |
| Incident hotline/page | P1/P2 theo coverage | Chỉ dùng khi impact đáp ứng tiêu chí; cần có backup path |
| Status page | Xem trạng thái và cập nhật incident đã xác nhận | Thường là kênh đọc, không thay thế báo cáo |
| Security reporting channel | Secret exposure, credential compromise, suspicious access hoặc data incident | Cần bảo mật nội dung và giới hạn người nhận |
| Email support | Câu hỏi hoặc ticket nếu email được tích hợp vào queue | Không bảo đảm page tức thời nếu không được thiết kế như emergency channel |

Cần nêu kênh nào được monitor theo giờ, kênh nào tạo ticket, kênh nào đánh thức on-call và cách liên hệ khi chính kênh hỗ trợ bị lỗi.

### 6.2. Một front door cho developer

Developer nên có một điểm bắt đầu thống nhất như nút Get help trong portal hoặc URL support ngắn. Front door hỏi capability, environment và impact rồi định tuyến đến resolver group. Người báo cáo không cần biết lỗi thuộc API, Kubernetes, IAM hay cloud network.

Khi incident lan rộng, nhiều ticket có thể được liên kết với một parent incident. Mỗi reporter vẫn cần nhận incident ID hoặc link theo dõi để không phải gửi lại toàn bộ thông tin.

### 6.3. Khi portal hoặc ticketing system không hoạt động

Công bố một fallback độc lập:
- Emergency hotline hoặc page channel có người trực.
- Status page bên ngoài hệ thống đang gặp lỗi.
- Email hoặc form dự phòng nếu được giám sát.
- Hướng dẫn báo cáo qua service owner/on-call khi công cụ chính unavailable.

Fallback phải được kiểm thử định kỳ. Không nên đặt hướng dẫn báo lỗi duy nhất bên trong portal mà portal đó có thể bị outage.

### 6.4. Kênh phù hợp theo mức độ

- P1: dùng emergency page/hotline; sau khi page, tạo hoặc liên kết incident record.
- P2: dùng ticket có escalation hoặc page theo support profile.
- P3: tạo ticket và cung cấp evidence.
- P4: gửi request/feedback vào backlog.
- Security incident: dùng kênh bảo mật được chỉ định; tránh chia sẻ chi tiết nhạy cảm ở chat chung.

## 7. Thông tin cần có trong một incident report

Báo cáo tốt giúp support rút ngắn thời gian triage. Form không nên yêu cầu developer điền quá nhiều trường khó biết, nhưng cần đủ dữ liệu để xác định scope và tái hiện vấn đề.

### 7.1. Các trường cốt lõi

- **Summary:** một câu mô tả triệu chứng.
- **Capability:** portal, catalog, provisioning, template, identity, runtime, deployment hoặc shared service.
- **Environment:** production, staging, development, sandbox hoặc preview.
- **Service/team:** tên service và owner nếu biết.
- **Impact:** ai và bao nhiêu workload/team bị ảnh hưởng.
- **Started at:** thời điểm bắt đầu, kèm timezone.
- **Frequency:** liên tục, gián đoạn hay chỉ xảy ra một lần.
- **Expected behavior:** điều người dùng mong đợi.
- **Actual behavior:** điều thực tế xảy ra.
- **Error/correlation ID:** request ID, operation ID, trace ID hoặc job ID.
- **Recent changes:** deployment, policy, template hoặc configuration change gần thời điểm lỗi.
- **Workaround:** đã thử gì và kết quả.
- **Suggested severity:** mức người báo cáo đề xuất.
- **Contact:** người có thể cung cấp thêm thông tin.

### 7.2. Thông tin bổ sung theo capability

| Capability | Evidence hữu ích |
|---|---|
| Provisioning | Request ID, operation ID, resource type, provider account/region đã mask theo policy |
| Deployment | Pipeline run ID, commit SHA, artifact digest, environment và stage lỗi |
| Identity/access | Principal ID phù hợp, tenant, role/binding và timestamp; không gửi token |
| Kubernetes/runtime | Cluster/namespace, workload name, event, pod condition và trace |
| Template/catalog | Template ID/version, generated repository hoặc catalog entity ID |
| Network | Source/destination, protocol, port, DNS result và thời điểm |
| Database/storage | Resource ID, operation status, endpoint metadata không nhạy cảm và error code |
| Cost/quota | Resource/profile, quota scope, request amount và quota decision ID |

### 7.3. Không gửi secret hoặc dữ liệu nhạy cảm

Incident report không được chứa:
- Password, access token, refresh token hoặc private key.
- Secret value hoặc connection string có credential.
- Customer data hoặc production payload không cần thiết.
- Personal data vượt mức cần thiết.
- Full exploit code trong kênh support thông thường.

Nếu evidence có thể chứa secret, dùng secure upload hoặc security channel. Support team cần có hướng dẫn redaction và quy trình xử lý khi reporter vô tình gửi credential.


### 7.4. Ví dụ incident report

Một incident report có thể chứa các trường sau:

- Summary: Provisioning request remains in Pending.
- Capability: provisioning-api.
- Environment: production.
- Service: orders-api.
- Affected teams: 3.
- Affected services: 7.
- Production deployments blocked: yes.
- Workaround available: no.
- Started at: 2026-12-01 02:15 UTC.
- Frequency: continuous.
- Expected: database provisioning completes and returns resource ID.
- Actual: operation remains Pending for 25 minutes.
- References: request ID, operation ID và trace ID.
- Recent changes: provisioning worker release lúc 01:55 UTC.
- Suggested severity: P1.

Đây là dữ liệu minh họa. Form thật cần validate schema, mask account identifiers nếu policy yêu cầu và tự gắn user/team identity từ nguồn đáng tin.

## 8. Cam kết phản hồi và cập nhật

Response target phải đo được, dễ hiểu và gắn với kênh tiếp nhận. Một target chỉ có ý nghĩa khi có timestamp bắt đầu, timestamp kết thúc và quy tắc pause/resume rõ.

### 8.1. Ví dụ response target

Bảng dưới đây là ví dụ cho một platform có P1 on-call 24x7 và support desk trong giờ làm việc. Đây không phải cam kết mặc định cho mọi tổ chức.

| Severity | Initial response target | Triage/owner target | Update cadence khi đang xử lý |
|---|---:|---:|---|
| P1 | 15 phút, 24x7 | 30 phút | 30 phút hoặc khi có thay đổi lớn |
| P2 | 30 phút trong coverage đã công bố | 1 giờ | 60 phút |
| P3 | 4 giờ làm việc | 1 ngày làm việc | Mỗi ngày làm việc hoặc khi có tiến triển |
| P4 | 1 ngày làm việc | 3 ngày làm việc để phân loại/backlog | Theo milestone hoặc backlog review |

Cần thay các con số bằng target mà tổ chức có thể đáp ứng. Nếu P2 chỉ được hỗ trợ trong giờ làm việc, ghi rõ ticket gửi ngoài giờ được tính từ đầu giờ làm việc kế tiếp.

### 8.2. Định nghĩa đồng hồ phản hồi

Một policy đo lường cần xác định:
- Bắt đầu khi ticket được tạo hay khi đủ thông tin tối thiểu?
- Kênh nào có timestamp authoritative?
- Ticket gửi ngoài support hours được tính từ lúc nào?
- Acknowledgement tự động có được tính là initial response không?
- Khi chờ reporter bổ sung dữ liệu, clock có pause không?
- Khi chuyển resolver group, clock có tiếp tục không?
- Duplicate ticket được liên kết với incident cha ra sao?

Khuyến nghị đo initial response khi một người có trách nhiệm xác nhận ticket, đưa ra severity sơ bộ và nêu bước tiếp theo. Auto-reply xác nhận đã nhận không phải phản hồi chuyên môn.

### 8.3. First response cần chứa gì

Một phản hồi đầu tiên hữu ích nên nêu:
- Incident/ticket ID.
- Người hoặc nhóm đang tiếp nhận.
- Severity tạm thời.
- Capability và scope đang điều tra.
- Thông tin còn thiếu.
- Thời điểm cập nhật tiếp theo.
- Workaround đã biết hoặc khuyến cáo tạm thời.

### 8.4. Update cadence

Trong incident đang mở, người dùng cần biết khi nào có bản cập nhật tiếp theo, kể cả khi chưa có root cause. Mỗi update nên gồm:
- Current status: investigating, identified, mitigating, monitoring hoặc resolved.
- Scope và impact hiện tại.
- Thay đổi kể từ lần cập nhật trước.
- Workaround hoặc action cần developer thực hiện.
- ETA chỉ khi có cơ sở; nếu chưa biết, nói rõ.
- Next update time.
- Link tới incident record/status page.

Không để người dùng phải hỏi “có update chưa?” trong chat liên tục.

### 8.5. Khi target không đạt

Nếu không đạt response target:
- Escalate tới support lead hoặc duty manager.
- Ghi lý do: staffing, routing, paging failure, ticket volume hoặc thiếu owner.
- Thông báo reporter về trạng thái và next update.
- Tạo action item nếu đây là vấn đề lặp lại.
- Không sửa timestamp hoặc severity để làm đẹp metric.

## 9. Incident lifecycle và trách nhiệm

Một quy trình incident nên có state rõ, owner ở mỗi giai đoạn và điều kiện chuyển trạng thái.

~~~mermaid
stateDiagram-v2
    [*] --> Reported
    Reported --> Acknowledged
    Acknowledged --> Triage
    Triage --> Investigating
    Triage --> Monitoring
    Investigating --> Identified
    Identified --> Mitigating
    Mitigating --> Monitoring
    Monitoring --> Resolved
    Resolved --> Closed
    Investigating --> Escalated
    Escalated --> Investigating
    Monitoring --> Investigating
    Closed --> [*]
~~~

### 9.1. Reported

Hệ thống tiếp nhận tạo ticket/incident ID, timestamp, channel và reporter identity. Nếu phát hiện incident đã tồn tại, liên kết vào parent incident.

### 9.2. Acknowledged

Một người hoặc resolver group xác nhận nhận trách nhiệm. Với P1, acknowledgement cần kích hoạt incident command và page các role cần thiết.

### 9.3. Triage

Xác định capability, scope, severity, affected service, owner và bước điều tra đầu tiên. Triage cũng xác định incident có liên quan security, data integrity hoặc vendor dependency không.

### 9.4. Investigating

Thu thập logs, traces, metrics, deployment history và provider status. Chỉ định technical lead và ghi hypothesis/evidence. Hạn chế thay đổi production ngoài incident plan.

### 9.5. Identified và mitigating

Khi có nguyên nhân khả dĩ hoặc biện pháp containment, ghi rõ evidence và risk. Mitigation có thể là rollback, disable feature, pause workflow, failover hoặc cung cấp workaround.

### 9.6. Monitoring

Sau mitigation, quan sát error rate, queue backlog, operation success, latency và user reports. Chưa đóng incident khi chỉ một request thử nghiệm thành công.

### 9.7. Resolved và closed

Resolved nghĩa capability đã được khôi phục theo tiêu chí đã định. Closed chỉ sau khi:
- Owner xác nhận acceptance criteria.
- Reporter hoặc affected teams nhận thông báo.
- Evidence và timeline được lưu.
- Follow-up/root-cause work có owner.
- Incident record liên kết change/PR/problem record nếu có.

Root cause analysis có thể tiếp tục sau khi incident được resolved. Không giữ service incident mở vô thời hạn chỉ vì action cải tiến dài hạn chưa hoàn tất.


## 10. Escalation path và incident command

Escalation xác định ai được gọi tiếp theo khi incident vượt khả năng của resolver hiện tại, không được acknowledge hoặc cần quyết định vượt quyền hạn kỹ thuật.

### 10.1. Các cấp escalation

| Cấp | Vai trò | Khi nào kích hoạt | Trách nhiệm |
|---|---|---|---|
| L1 | Support/front-door responder | Ticket mới, câu hỏi thông thường | Xác nhận, thu thập thông tin, phân loại và định tuyến |
| L2 | Capability resolver/on-call | Lỗi kỹ thuật cần điều tra hoặc xử lý | Chẩn đoán, mitigation và cập nhật kỹ thuật |
| L3 | Service owner/platform lead | Impact lớn, nhiều dependency hoặc cần quyết định ưu tiên | Điều phối resolver, phê duyệt thay đổi theo quyền và phân bổ nguồn lực |
| Incident command | Incident commander/duty manager | P1 hoặc incident kéo dài, nhiều team | Quản lý incident, nhịp cập nhật, quyết định escalation và stakeholder |
| Executive/business escalation | Business owner/technology leadership | Business impact nghiêm trọng hoặc kéo dài | Quyết định trade-off, business continuity và thông điệp cấp tổ chức |
| Specialist escalation | Security, network, identity, database, vendor | Có dấu hiệu thuộc chuyên môn hoặc dependency cụ thể | Xử lý domain và cung cấp evidence/ETA |

Một incident có thể kích hoạt nhiều resolver group cùng lúc. Không cần chờ một team chứng minh lỗi thuộc team nào mới mời specialist nếu evidence cho thấy dependency có liên quan.

### 10.2. Điều kiện escalation

- Không có acknowledgement trong target.
- Scope tăng hoặc nhiều team bị ảnh hưởng.
- Không có workaround an toàn.
- Incident chạm security, data integrity hoặc compliance.
- Resolver thiếu quyền hoặc expertise.
- Cần failover, rollback hoặc thay đổi có blast radius lớn.
- Dependency/vendor cần kích hoạt support contract.
- ETA vượt mục tiêu hoặc incident không tiến triển.
- Có mâu thuẫn về ownership hoặc quyết định ưu tiên.

### 10.3. Paging policy

Paging cần có:
- Severity và service profile.
- Primary responder.
- Retry/escalation timer.
- Secondary responder.
- Incident commander/duty manager.
- Ack condition.
- Backup channel khi paging service unavailable.
- Audit record cho page, acknowledgement và escalation.

Không page toàn bộ team cho mọi alert. Page người có khả năng hành động và mở rộng theo escalation policy. Alert cần có runbook, service identity, severity hint và link evidence.

### 10.4. Incident commander

Incident commander chịu trách nhiệm điều phối, không nhất thiết là người sửa lỗi. Nhiệm vụ:
- Xác nhận severity và scope.
- Chỉ định technical lead và communications lead.
- Mở incident bridge khi cần.
- Đặt nhịp cập nhật.
- Theo dõi quyết định và action owner.
- Escalate tới leadership/security/vendor.
- Quyết định khi nào chuyển sang monitoring và resolved.
- Đảm bảo incident record có timeline và evidence.

### 10.5. Technical lead

Technical lead tổ chức điều tra và mitigation:
- Chia nhỏ hypothesis.
- Phân công specialist.
- Chọn diagnostic query và action an toàn.
- Ghi rủi ro, precondition và rollback.
- Báo cáo tình trạng kỹ thuật cho incident commander.
- Đề xuất restore criteria.

### 10.6. Communications lead

Communications lead đảm bảo thông tin tới developer, service owner và stakeholder thống nhất:
- Duy trì status page/incident channel.
- Viết update dễ hiểu và đúng phạm vi.
- Gửi next update time.
- Liên kết ticket liên quan với parent incident.
- Tránh công bố dữ liệu nhạy cảm.
- Ghi lại thông điệp và timestamp.

Với incident nhỏ, một người có thể kiêm nhiều vai trò. Với P1, nên tách vai trò để technical lead tập trung khôi phục.

## 11. Truyền thông trong incident

Một đường báo tốt phải khép kín bằng phản hồi. Reporter cần biết ticket đã được nhận, ai xử lý, tác động ra sao và khi nào có thông tin tiếp theo.

### 11.1. Các kênh thông tin

- **Incident record:** nguồn lưu trạng thái, timeline, owner, action và evidence.
- **Status page:** thông tin có thể chia sẻ rộng cho developer.
- **Incident bridge/chat:** phối hợp kỹ thuật và quyết định trong nhóm xử lý.
- **Direct notification:** gửi tới affected service/team owner.
- **Leadership update:** tóm tắt business impact, risk, workaround và decision needed.
- **Security channel:** cập nhật hạn chế người nhận khi incident có dữ liệu nhạy cảm.

Không dùng chat room làm nguồn duy nhất. Người được thêm vào sau cần có thể đọc timeline và quyết định từ incident record.

### 11.2. Mẫu thông báo ban đầu

Một thông báo ban đầu nên nêu:
- Incident ID và thời điểm bắt đầu.
- Capability bị ảnh hưởng.
- Impact đã xác nhận và điều chưa rõ.
- Severity hiện tại.
- Workaround hoặc hướng dẫn tạm thời.
- Kênh theo dõi.
- Thời điểm update tiếp theo.

Không suy đoán root cause trước khi có evidence. Dùng câu “đang điều tra” khi chưa xác định được nguyên nhân.

### 11.3. Mẫu cập nhật tiến độ

Mỗi update nên có:
- Status hiện tại.
- Scope/impact mới nhất.
- Phát hiện kể từ update trước.
- Action đang thực hiện.
- Workaround.
- Risk hoặc dependency đang chờ.
- ETA nếu đã đủ cơ sở.
- Next update time.

### 11.4. Mẫu thông báo khôi phục

Khi capability được khôi phục, thông báo:
- Thời điểm mitigation/restore.
- Capability và nhóm người dùng đã được xác minh.
- Các giới hạn còn lại.
- Action mà developer cần thực hiện nếu có.
- Thời gian tiếp tục monitoring.
- Khi nào có post-incident review hoặc root-cause summary.

### 11.5. Audience và thông tin nhạy cảm

Thông tin cho developer cần tập trung vào impact và hành động. Thông tin cho resolver có thể chứa log/trace kỹ thuật theo quyền. Security investigation cần kênh giới hạn. Không đưa secret, exploit detail hoặc customer data lên status page công khai nội bộ.


## 12. Phối hợp với dependency và nhà cung cấp

IDP phụ thuộc identity provider, cloud control plane, Kubernetes service, network, DNS, source control, CI/CD, artifact registry, secret manager và observability platform. Một support commitment chỉ đáng tin nếu có cách điều phối dependency.

### 12.1. Dependency map

Service catalog nên ghi:
- Critical dependencies.
- Dependency owner và support channel.
- Service hours/coverage của dependency.
- External support tier.
- Escalation contact hoặc contract reference.
- Known limitation.
- Fallback/degraded mode.
- Dependency status page.

### 12.2. Xác định resolver group

Front door giữ ownership incident. Resolver group được mời dựa trên evidence:
- Identity token issuance lỗi: identity team.
- Provider API throttling: cloud foundation/provider support.
- Deployment webhook lỗi: source control/CI platform team.
- DNS resolution lỗi: network/DNS team.
- Secret fetch lỗi: secret manager/security platform.
- Worker queue backlog: IDP workflow/platform runtime team.

### 12.3. Vendor escalation

Khi mở case với vendor, chuẩn bị:
- Provider account/subscription reference đã được phép chia sẻ.
- Region/service/resource ID.
- Timestamp UTC.
- Request/correlation ID.
- Error code và sanitized evidence.
- Business impact và severity.
- Các bước đã thử.
- Support plan và case priority.
- Người nhận cập nhật.

Theo dõi vendor case trong incident record. Không để incident bị coi là “đã chuyển vendor” rồi mất owner nội bộ.

### 12.4. Degraded mode và workaround

Nếu dependency unavailable, service owner cần công bố:
- Capability nào tiếp tục hoạt động.
- Capability nào read-only hoặc bị pause.
- Operation nào không được retry.
- Data nào có thể bị trễ.
- Workaround nào an toàn.
- Điều kiện resume.
- Ai quyết định failover/failback.

Không khuyến khích developer tự gọi provider API hoặc dùng credential cá nhân để vượt qua IDP trong incident nếu hành động đó phá audit, ownership hoặc policy.

## 13. Quy trình xử lý sự cố từ đầu đến cuối

Runbook nên được viết theo các bước có thể thực hiện, có người chịu trách nhiệm và evidence.

### Giai đoạn A — Report và acknowledge

1. Developer chọn capability và severity gợi ý.
2. Support channel tạo incident/ticket ID.
3. Tự gắn reporter, service owner, timestamp và correlation ID nếu có.
4. Định tuyến theo support profile.
5. Responder acknowledge và nêu next update.
6. Nếu P1/P2, kích hoạt page và incident command theo policy.

### Giai đoạn B — Triage và điều tra

1. Xác định scope, impact và environment.
2. Xác nhận severity và affected teams.
3. Kiểm tra status page/known incident để liên kết ticket trùng.
4. Chọn technical lead và resolver groups.
5. Thu thập metrics, logs, traces và recent changes.
6. Xác định dependency và security/data impact.
7. Ghi hypothesis, evidence và action owner.

### Giai đoạn C — Mitigate và restore

1. Chọn mitigation có blast radius thấp nhất đáp ứng mục tiêu.
2. Đánh giá precondition, approval và rollback.
3. Thông báo action có thể ảnh hưởng developer.
4. Thực hiện rollback, failover, pause hoặc workaround.
5. Xác minh bằng health check và user journey.
6. Chuyển sang monitoring khi tiêu chí restore đạt.
7. Cập nhật status và next update time.

### Giai đoạn D — Close và learn

1. Xác nhận capability ổn định trong monitoring window.
2. Thông báo reporter và affected teams.
3. Đóng incident hoặc chuyển phần việc còn lại sang problem record.
4. Lưu timeline, evidence và quyết định.
5. Thực hiện blameless review theo severity/policy.
6. Giao action item có owner, deadline và cách verify.
7. Cập nhật runbook, support profile và known issue.

## 14. RACI cho support và incident

Một ma trận RACI giúp tránh trường hợp nhiều team cùng nghĩ người khác đang chịu trách nhiệm. RACI dưới đây là ví dụ; cần thay theo operating model thực tế.

| Hoạt động | Reporter | Support/front door | Resolver/on-call | Incident commander | Service owner |
|---|---|---|---|---|---|
| Báo incident | R | A | I | I | I |
| Tạo incident record | I | R/A | I | I | I |
| Xác nhận severity | C | R | C | A | C |
| Điều tra kỹ thuật | C | I | R | A | C |
| Chọn mitigation | I | I | R | A | C |
| Cập nhật status | I | R | C | A | I |
| Xác nhận restore | C | I | R | A | R/C |
| Post-incident review | C | C | R | A | R |
| Follow-up action | I | I | R | C | A/R |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Mỗi hoạt động nên có một Accountable rõ ràng.


## 15. Công bố support profile trong service catalog

Cam kết hỗ trợ phải dễ tìm và gắn với capability cụ thể. Service catalog là điểm phù hợp để developer xem owner, lifecycle, dependency và support contract trước khi sử dụng service.

### 15.1. Nội dung hiển thị cho developer

Một support profile công khai nội bộ nên có:
- Tên capability và mô tả phạm vi.
- Trạng thái hiện tại và status page.
- Service owner và support owner hoặc resolver group.
- Service hours, support hours và timezone.
- Severity definitions và ví dụ.
- Kênh ticket, chat, emergency page và security reporting.
- Initial response/triage target theo severity.
- On-call coverage và điều kiện page.
- Update cadence.
- Escalation path.
- Maintenance window.
- Known limitations và dependency.
- Link runbook, troubleshooting guide và incident history được phép chia sẻ.

Không đưa số điện thoại cá nhân hoặc credential trực vào trang công khai rộng. Dùng alias, rotation group hoặc paging endpoint được quản lý.

### 15.2. Effective support profile

Profile cần có version và thời điểm hiệu lực. Khi support hours, owner hoặc response target thay đổi, catalog phải hiển thị bản hiện hành và lịch sử thay đổi cần thiết. Một incident đang mở nên giữ snapshot của support profile đã áp dụng khi tiếp nhận để tránh tranh luận sau này về target.

### 15.3. Ví dụ cấu trúc support profile

~~~yaml
apiVersion: platform.example.internal/v1
kind: SupportProfile
metadata:
  id: provisioning-api
  version: 2
  effectiveFrom: "2026-12-01"
spec:
  service:
    name: Provisioning API
    owner: platform-provisioning
    criticality: tier-1
  hours:
    service: "24x7"
    support:
      days: ["Mon", "Tue", "Wed", "Thu", "Fri"]
      start: "09:00"
      end: "17:00"
      timezone: "Asia/Ho_Chi_Minh"
      holidays: "company-calendar"
  coverage:
    onCall:
      severities: ["P1", "P2"]
      primary: "platform-provisioning-primary"
      secondary: "platform-provisioning-secondary"
  channels:
    ticket: "idp-support-queue"
    chat: "platform-support"
    emergency: "idp-incident-page"
    security: "security-incident-intake"
  responseTargets:
    P1:
      initialMinutes: 15
      triageMinutes: 30
      updateMinutes: 30
    P2:
      initialMinutes: 30
      triageMinutes: 60
      updateMinutes: 60
    P3:
      initialBusinessHours: 4
    P4:
      initialBusinessHours: 8
  escalation:
    incidentCommander: "platform-duty-manager"
    resolverGroup: "platform-provisioning"
  status:
    page: "internal-status-provisioning"
~~~

Đây là schema minh họa, không phải định dạng bắt buộc. Tổ chức cần xác định contract, validate field, quyền đọc và cách đồng bộ profile với ticketing/paging system.

### 15.4. Tự động kiểm tra profile readiness

Trước khi publish, kiểm tra:
- Owner và resolver group còn hoạt động.
- Alias ticket/chat/page tồn tại.
- On-call schedule có primary và secondary.
- Kênh emergency đã được test.
- Response target có định nghĩa clock.
- Timezone và holiday calendar hợp lệ.
- Status page có thể truy cập khi portal lỗi.
- Runbook và escalation contact không stale.

Không publish support profile có contact chưa được kiểm chứng.

## 16. Hướng dẫn developer chọn đúng kênh

Support path nên có hướng dẫn ngắn, dễ nhớ và nhất quán trong portal, CLI help, template README và service catalog.

### 16.1. Cây quyết định đơn giản

~~~mermaid
flowchart TD
    START[Developer gặp vấn đề] --> SECURITY{Nghi ngờ lộ secret, data hoặc cross-tenant access?}
    SECURITY -->|Yes| SEC[Security incident channel ngay]
    SECURITY -->|No| IMPACT{Nhiều team hoặc production bị ảnh hưởng nghiêm trọng?}
    IMPACT -->|Yes| PAGE[Emergency page / hotline theo profile]
    IMPACT -->|No| WORK{Có workaround an toàn?}
    WORK -->|No| SEV[Submit ticket và chọn severity để triage]
    WORK -->|Yes| HELP[Knowledge base hoặc support form]
    SEV --> TRACK[Nhận incident ID và theo dõi update]
    HELP --> TRACK
    PAGE --> TRACK
    SEC --> TRACK
~~~

Cây quyết định chỉ giúp chọn kênh ban đầu. Support/incident lead vẫn xác nhận severity và điều phối.

### 16.2. Nội dung hướng dẫn ngắn

- Nếu nghi ngờ security/data incident: dùng security reporting channel, không đăng secret trong chat.
- Nếu nhiều team hoặc production bị dừng và không có workaround: page on-call theo support profile.
- Nếu lỗi giới hạn một team nhưng chặn công việc: tạo ticket, nêu service, environment và impact.
- Nếu có workaround và không có impact lớn: dùng knowledge base hoặc support queue.
- Nếu chỉ là yêu cầu cải tiến: gửi product feedback hoặc backlog request.

### 16.3. Sau khi gửi báo cáo

Developer cần nhận:
- Ticket/incident ID.
- Severity tạm thời.
- Resolver group.
- Link status hoặc parent incident.
- Thời điểm update tiếp theo.
- Cách bổ sung evidence an toàn.
- Hướng dẫn tránh tạo ticket trùng.

## 17. Metrics để đo chất lượng hỗ trợ

Support metrics cần phản ánh cả tốc độ lẫn chất lượng. Tối ưu một chỉ số riêng có thể tạo hành vi không mong muốn, ví dụ đóng ticket nhanh nhưng incident tái diễn.

| Metric | Cách đo | Ý nghĩa |
|---|---|---|
| Initial response compliance | Ticket có response trong target / ticket hợp lệ | Khả năng tiếp nhận đúng cam kết |
| Time to acknowledge | Created-to-human-acknowledgement | Thời gian có người nhận trách nhiệm |
| Time to triage | Created-to-severity/owner assignment | Tốc độ xác định scope và resolver |
| Time to mitigate | Incident start-to-impact reduced | Tốc độ giảm tác động |
| Time to restore | Incident start-to-service capability restored | Tốc độ khôi phục |
| Time to resolve | Incident start-to-resolution accepted | Thời gian xử lý hoàn tất |
| Update compliance | Update đúng cadence / update đến hạn | Chất lượng truyền thông |
| Reopen rate | Ticket/incident reopened / closed | Chất lượng xác minh và xử lý |
| Escalation rate | Ticket cần escalation / total | Độ chính xác routing và năng lực L1 |
| Misroute rate | Ticket chuyển sai resolver group / total | Chất lượng service catalog/support map |
| Duplicate rate | Ticket trùng được liên kết / total | Khả năng truyền thông và incident correlation |
| On-call page volume | Số page theo service/severity/ca | Tải trực và alert quality |
| No-ack page rate | Page không được acknowledge trong target | Rủi ro coverage và paging |
| Customer/developer effort | Số lần liên hệ, thông tin phải nhập lại | Độ dễ sử dụng support path |
| Support CSAT | Feedback sau ticket | Cảm nhận về hỗ trợ |

### 17.1. Phân đoạn metric

Phân tích theo:
- Capability và service tier.
- Severity.
- Support hours so với after-hours.
- Resolver group.
- Environment.
- Incident source: monitoring, developer report, provider alert.
- Internal dependency/vendor.
- New service so với established service.

Một con số tổng hợp có thể che giấu việc P1 đạt target nhưng P3 backlog kéo dài hoặc một dependency team thường xuyên chậm.

### 17.2. Tránh metric gây hành vi sai

- Không tính auto-reply là human acknowledgement.
- Không hạ severity để đạt response target.
- Không đóng ticket khi chưa xác minh restore.
- Không đo time-to-resolution mà bỏ qua time-to-mitigate.
- Không phạt team vì incident được report sớm và trung thực.
- Không tối ưu số ticket thấp bằng cách làm kênh báo lỗi khó tìm.

### 17.3. SLO và support target có quan hệ nhưng khác nhau

Availability SLO đo khả năng sử dụng capability. Support target đo tốc độ tiếp nhận và điều phối khi có vấn đề. Một service có SLO tốt vẫn có thể có support path kém; ngược lại, support phản hồi nhanh không bù được outage kéo dài. Dashboard cần đặt các chỉ số cạnh nhau để nhìn được trải nghiệm end-to-end.


## 18. Ví dụ end-to-end: provisioning production bị kẹt

Giả sử nhiều team không tạo được database production qua provisioning API. Request vẫn ở trạng thái Pending, deployment mới bị chặn và monitoring phát hiện queue backlog tăng.

### 18.1. Developer báo sự cố

Developer mở front door trong portal, chọn Provisioning API và production. Form tự điền service/team từ identity/catalog, yêu cầu request ID và operation ID. Developer cho biết ba team và bảy service bị ảnh hưởng, không có workaround an toàn, rồi đề xuất P1.

Nếu portal không truy cập được, developer dùng emergency page được ghi trong support profile. Không gửi token hoặc secret vào chat.

### 18.2. Support acknowledge và triage

Front-door responder:
- Tạo incident ID.
- Liên kết các ticket cùng triệu chứng.
- Xác nhận P1 tạm thời theo impact.
- Page primary on-call của provisioning.
- Gửi acknowledgement và thời điểm update tiếp theo.
- Mời incident commander khi scope vượt một resolver group.

Technical lead kiểm tra queue backlog, worker health, provider error rate và deployment gần đây. Nếu có dấu hiệu credential compromise hoặc cross-tenant issue, kích hoạt security incident path song song.

### 18.3. Mitigate và cập nhật

Resolver xác định worker release gần đây làm một nhóm operation bị kẹt. Team đánh giá rollback có an toàn không, xác định operation nào có side effect chưa rõ và giữ các job có nguy cơ duplicate ở trạng thái paused. Incident commander phê duyệt kế hoạch theo quyền hạn.

Communications lead cập nhật:
- Provisioning production đang bị ảnh hưởng.
- Các operation đã submit được giữ lại để tránh tạo resource trùng.
- Developer không nên gửi lại cùng request.
- Team đang rollback worker và reconcile operation state.
- Bản cập nhật tiếp theo sẽ được gửi sau 30 phút.

### 18.4. Xác minh restore

Sau rollback:
- Queue backlog giảm.
- Operation cũ được reconcile với provider request ID.
- Một request thử nghiệm trong sandbox hoàn tất.
- Một request production canary hoàn tất với resource ID hợp lệ.
- Error rate trở lại baseline.
- Service owner xác nhận developer có thể tiếp tục submit request.

Incident chuyển sang Monitoring. Sau monitoring window, status page thông báo đã khôi phục và ghi các operation cần người dùng kiểm tra. Root-cause work được chuyển sang problem record có owner.

### 18.5. Học từ incident

Review phát hiện support form không tự đính kèm operation ID, paging route thiếu secondary responder và runbook chưa có bước xử lý unknown provider outcome. Action items được giao:
- Thêm operation ID vào incident intake.
- Kiểm thử paging fallback.
- Bổ sung runbook reconcile-before-retry.
- Cập nhật support profile và onboarding guide.
- Đo lại no-ack page rate và time-to-mitigate trong quý tiếp theo.

Ví dụ cho thấy support commitment phải nối được từ điểm developer báo lỗi đến resolver, incident command, status update, restore verification và cải tiến sau sự cố.


## 19. Công bố, thay đổi và duy trì support commitment

Support profile là một phần của platform contract. Thay đổi giờ phục vụ, response target hoặc kênh báo incident có thể ảnh hưởng cách developer vận hành và escalation.

### 19.1. Trước khi công bố lần đầu

- Xác định capability và criticality.
- Chỉ định service owner, support owner và resolver group.
- Xác định service hours và support hours.
- Xác minh on-call coverage.
- Định nghĩa severity và page criteria.
- Đặt initial response/triage target.
- Xác định update cadence.
- Kiểm tra emergency/fallback channel.
- Xác nhận dependency/vendor coverage.
- Viết runbook và hướng dẫn reporter.
- Kiểm thử từ góc nhìn developer.
- Đưa support profile vào service catalog.

### 19.2. Khi thay đổi support hours hoặc target

Cần ghi:
- Giá trị cũ và mới.
- Lý do thay đổi.
- Capability và consumer bị ảnh hưởng.
- Ngày hiệu lực và timezone.
- Ticket/incident đang mở được xử lý theo policy nào.
- Kênh thay thế trong thời gian chuyển tiếp.
- Owner phê duyệt và thông báo.
- Cách đo xem thay đổi có đạt mục tiêu không.

Không đổi lịch trực trong service catalog mà quên cập nhật paging schedule hoặc ticket routing.

### 19.3. Review định kỳ

Review support profile theo chu kỳ phù hợp, ví dụ mỗi quý hoặc sau incident lớn:
- Contact và alias còn hoạt động không?
- Primary/secondary coverage có đủ không?
- Target có đạt thực tế không?
- Severity có bị dùng quá rộng không?
- Có dependency mới chưa được thêm vào không?
- Known issues/runbook có stale không?
- Kênh fallback đã được test chưa?
- Developer có tìm đúng đường báo không?
- Có ticket misroute hoặc duplicate tăng không?

### 19.4. Ownership khi team hoặc service thay đổi

Khi service chuyển team, đổi owner hoặc hợp nhất capability:
- Cập nhật catalog owner.
- Chuyển support queue và on-call schedule.
- Handover incident đang mở.
- Chuyển runbook, alert và dependency map.
- Xác minh access và break-glass role.
- Thông báo consumer về thay đổi contact.
- Giữ lịch sử support profile.

Không để support commitment trỏ tới team đã giải thể hoặc alias không còn người nhận.

## 20. Readiness checklist cho support model

Trước khi một capability được đưa vào production hoặc được công bố rộng, kiểm tra các điều kiện sau.

### 20.1. Service ownership

- [ ] Có service owner và support owner.
- [ ] Có resolver group và escalation owner.
- [ ] Có business criticality và environment scope.
- [ ] Có dependency map và owner cho dependency quan trọng.
- [ ] Có service catalog entry và support profile version.

### 20.2. Hours và coverage

- [ ] Service hours được phân biệt với support hours.
- [ ] Ngày làm việc, giờ, timezone và holiday calendar được nêu.
- [ ] Severity nào có on-call đã rõ.
- [ ] Primary và secondary responder có lịch trực.
- [ ] Paging fallback được kiểm thử.
- [ ] Maintenance window và thông báo được định nghĩa.

### 20.3. Intake và incident process

- [ ] Có front door dễ tìm.
- [ ] Có đường báo khi portal/ticketing unavailable.
- [ ] Security incident có kênh riêng.
- [ ] Form yêu cầu đủ thông tin triage và không yêu cầu secret.
- [ ] Severity definitions có ví dụ.
- [ ] Incident lifecycle và RACI được xác định.
- [ ] Có cách liên kết duplicate ticket với parent incident.

### 20.4. Response và communications

- [ ] Initial response target được định nghĩa.
- [ ] Triage/owner target được định nghĩa.
- [ ] Update cadence theo severity được công bố.
- [ ] Response clock có quy tắc ngoài giờ và pause/resume.
- [ ] Status page/incident record có owner.
- [ ] Có mẫu thông báo ban đầu, tiến độ và restore.
- [ ] Có cách escalation khi target không đạt.

### 20.5. Measurement và improvement

- [ ] Có dashboard response, triage, mitigation và restore.
- [ ] Có đo misroute, duplicate và reopen.
- [ ] Có đo page volume và no-ack rate.
- [ ] Có developer feedback/CSAT.
- [ ] Có review support profile định kỳ.
- [ ] Findings từ incident có owner và deadline.
- [ ] Runbook và contact được cập nhật sau thay đổi.

## 21. Những anti-pattern thường gặp

### 21.1. Một địa chỉ chat cho mọi mức độ

Chat có thể phù hợp để hỏi nhanh nhưng dễ trôi tin, thiếu owner và không có paging guarantee. Tách support chat, ticket queue và emergency page.

### 21.2. Công bố 24x7 nhưng không có on-call

Monitoring 24x7 không đồng nghĩa có người trực. Chỉ công bố coverage khi rotation, backup, paging và quyền hành động đã được kiểm chứng.

### 21.3. Dùng “giờ hành chính” không có timezone

Người dùng ở khu vực khác không biết thời gian bắt đầu tính target. Ghi ngày, giờ, timezone, holiday calendar và quy tắc ticket ngoài giờ.

### 21.4. Gộp initial response với resolution

Phản hồi nhanh không chứng minh service đã khôi phục. Đo acknowledgement, triage, mitigation, restore và resolution riêng.

### 21.5. Để developer tự xác định resolver team

Developer không nên phải hiểu sơ đồ nội bộ để biết lỗi thuộc identity hay cloud foundation. Front door giữ ownership và điều phối resolver.

### 21.6. Page mọi lỗi

Page noise gây on-call fatigue và làm P1 thật khó được chú ý. Dùng severity criteria, alert deduplication và routing theo service profile.

### 21.7. Không có fallback khi portal lỗi

Nếu hướng dẫn báo lỗi chỉ nằm trong portal, chính sự cố portal sẽ làm mất đường hỗ trợ. Dùng status page và emergency channel độc lập.

### 21.8. Không có update khi chưa tìm ra root cause

Im lặng làm developer tạo nhiều ticket và mất niềm tin. Gửi update theo cadence đã hứa, nêu rõ điều đã biết và bước tiếp theo.

### 21.9. Đóng incident ngay khi health check xanh

Health check có thể xanh trong khi queue backlog, operation cũ hoặc một nhóm region vẫn lỗi. Xác minh user journey, scope và monitoring window trước khi close.

### 21.10. Đẩy incident cho vendor rồi bỏ ownership

Vendor case là một dependency action. Incident commander nội bộ vẫn chịu trách nhiệm cập nhật và điều phối cho tới khi impact được xử lý.

### 21.11. Không cập nhật support profile sau thay đổi tổ chức

Alias và lịch trực stale khiến ticket không đến được người xử lý. Review profile sau reorg, service transfer và incident lớn.

### 21.12. Tối ưu response metric bằng cách hạ severity

Điều chỉnh severity phải dựa trên impact/evidence và có audit. Không dùng thay đổi severity để làm đẹp báo cáo SLA/target.


## 22. Lộ trình triển khai support model

Không cần triển khai mọi kênh và metric cùng lúc. Có thể đi theo các bước sau để đưa support commitment vào hoạt động và kiểm chứng từng phần.

1. **Inventory capability:** liệt kê portal, catalog, provisioning, templates, runtime, identity integration và shared services.
2. **Classify criticality:** xác định service tier, environment và business impact.
3. **Assign ownership:** chỉ định service owner, support owner, resolver group và escalation authority.
4. **Define support hours:** ghi service hours, support hours, timezone, holiday calendar và maintenance window.
5. **Define severity:** thống nhất P1–P4 theo impact, urgency, workaround và security/data impact.
6. **Set response targets:** đặt acknowledgement, triage và update target theo coverage thực tế.
7. **Build intake path:** tạo front door, ticket routing, emergency page và security channel.
8. **Prepare incident process:** thống nhất lifecycle, RACI, incident command, communications và close criteria.
9. **Publish support profile:** hiển thị trong service catalog, portal và documentation.
10. **Test fallback:** diễn tập portal outage, paging failure và handover giữa ca.
11. **Measure:** tạo dashboard response, triage, restore, misroute, duplicate và page load.
12. **Improve:** review incident, feedback và profile theo chu kỳ.

Bắt đầu với một capability critical như provisioning API. Chạy thử từ góc nhìn developer, tạo một ticket mẫu, page thử nghiệm theo quy trình được phê duyệt và xác nhận update/status page. Sau khi front door và escalation hoạt động, mở rộng sang shared identity, runtime và các capability khác.

## 23. Ví dụ công bố cam kết hỗ trợ cho developer

Một đoạn công bố ngắn có thể được đặt trong service catalog hoặc trang support của IDP. Các giá trị dưới đây là mẫu để tổ chức thay bằng thông tin thực tế.

> **Provisioning API — Support profile**
>
> Service hours: 24x7.
>
> Hỗ trợ thông thường: Thứ Hai–Thứ Sáu, 09:00–17:00 ICT (UTC+7), trừ ngày nghỉ theo lịch công ty.
>
> P1: page on-call 24x7 khi nhiều team hoặc production workload bị ảnh hưởng nghiêm trọng, không có workaround an toàn hoặc có security/data incident.
>
> P2: dùng ticket có escalation hoặc page theo coverage được công bố khi capability quan trọng bị suy giảm.
>
> P3/P4: gửi ticket qua IDP Support; xử lý theo support hours và backlog priority.
>
> Initial response target và update cadence được công bố trong bảng severity của service profile. Thời gian phản hồi là thời gian xác nhận và bắt đầu triage; thời gian khôi phục phụ thuộc incident và dependency.
>
> Khi báo lỗi, cung cấp capability, environment, service/team, impact, thời điểm bắt đầu và request/operation ID. Không gửi password, token, secret hoặc private key.
>
> Nếu portal không truy cập được, dùng emergency page hoặc status page dự phòng được liên kết trong service catalog. Security incident dùng security reporting channel riêng.
>
> Mọi incident nhận được incident ID và link theo dõi. Resolver sẽ thông báo severity, owner và thời điểm cập nhật tiếp theo.

Công bố ngắn cần trỏ tới chi tiết: severity matrix, escalation, maintenance calendar, support profile version, status page và incident reporting guide. Không để các con số mẫu tồn tại trong production nếu chưa xác nhận coverage.

## 24. Nguyên tắc thực hành

- Công bố service hours, support hours và on-call coverage riêng.
- Nêu rõ ngày, giờ, timezone, holiday calendar và maintenance window.
- Phân biệt initial response, triage, mitigation, restore và resolution.
- Chỉ công bố 24x7 khi có rotation, backup, paging và quyền hành động.
- Định nghĩa severity theo impact, urgency, workaround và security/data risk.
- Có một front door dễ tìm và một fallback độc lập khi portal lỗi.
- Giữ ownership điều phối dù incident thuộc dependency hoặc vendor.
- Yêu cầu incident report có correlation ID và evidence tối thiểu, không yêu cầu secret.
- Acknowledge bằng người chịu trách nhiệm, không tính auto-reply là phản hồi chuyên môn.
- Gửi update theo cadence đã hứa, kể cả khi chưa có root cause.
- Dùng incident command cho incident lớn và phân vai technical lead/communications lead.
- Xác minh restore bằng user journey, scope và monitoring window.
- Gắn support profile vào service catalog và version hóa thay đổi.
- Đo response, triage, restore, routing, page load và developer effort cùng nhau.
- Review support profile sau incident lớn, reorg hoặc thay đổi dependency.

Công bố cam kết hỗ trợ, giờ phục vụ và đường báo sự cố giúp developer biết nơi cần liên hệ, thời điểm có người tiếp nhận và thông tin sẽ được cập nhật. Với IDP đa nhóm, support profile theo capability, severity rõ, front door thống nhất, on-call có kiểm chứng và incident lifecycle có owner giúp giảm thời gian tìm đúng người, điều phối dependency nhanh hơn và giữ được niềm tin trong lúc nền tảng gặp sự cố.




