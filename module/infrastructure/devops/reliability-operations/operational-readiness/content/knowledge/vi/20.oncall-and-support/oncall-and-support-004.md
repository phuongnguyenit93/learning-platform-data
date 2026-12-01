# Chuẩn bị tuyến nâng mức xử lý theo chuyên môn và mức nghiêm trọng

Khi một cảnh báo hoặc yêu cầu hỗ trợ vượt quá khả năng xử lý của người trực đầu tiên, dịch vụ cần có tuyến nâng mức xử lý (escalation path) rõ ràng. Tuyến này phải đưa vấn đề đến đúng người có chuyên môn, đúng người có quyền quyết định và đúng thời điểm theo mức độ ảnh hưởng. Nếu chỉ gửi thông báo tới một nhóm chat chung, sự cố có thể bị bỏ sót; nếu gọi tất cả mọi người ngay từ đầu, đội ngũ nhanh chóng mệt mỏi vì cảnh báo và khó xác định ai đang chịu trách nhiệm.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, escalation là một phần của năng lực trực và hỗ trợ dịch vụ. Nhóm phải xác định ai nhận cảnh báo đầu tiên, ai hỗ trợ theo chuyên môn, ai điều phối sự cố, ai có quyền chấp nhận rủi ro hoặc quyết định ảnh hưởng tới khách hàng, và khi nào cần chuyển cấp. Operational Readiness Review (ORR) cần kiểm tra tuyến này bằng roster, ma trận định tuyến, thời hạn phản hồi, cơ chế dự phòng và kết quả diễn tập.

Một tuyến escalation tốt kết hợp bốn yếu tố: mức nghiêm trọng, loại vấn đề, phạm vi ảnh hưởng và quyền hạn cần thiết. Người trực không phải tự đoán nhóm nào nên gọi; hệ thống phải cung cấp đầu mối, điều kiện chuyển cấp và thông tin đủ để người nhận tiếp tục xử lý.

## 1. Escalation path giải quyết vấn đề gì?

Escalation path là quy trình chuyển trách nhiệm hoặc huy động thêm năng lực khi người/nhóm đang xử lý không thể giải quyết vấn đề trong thời gian hoặc phạm vi được giao. Nó bảo đảm sự cố không bị dừng ở một người thiếu quyền, thiếu kiến thức hoặc không thể liên lạc.

Một tuyến escalation cần trả lời:

- Ai là người nhận đầu tiên?
- Khi nào phải acknowledge và khi nào phải bắt đầu hành động?
- Vấn đề thuộc chuyên môn nào: ứng dụng, database, network, platform, security, data hay nhà cung cấp?
- Ai có quyền điều phối nhiều nhóm cùng lúc?
- Ai có quyền quyết định rollback, tắt chức năng, cô lập hệ thống hoặc chấp nhận tác động nghiệp vụ?
- Nếu người trực không phản hồi thì gọi ai tiếp theo?
- Nếu sự cố kéo dài qua ca trực hoặc múi giờ thì bàn giao thế nào?
- Khi nào cần thông báo cho support, business, security leadership hoặc khách hàng?
- Điều kiện nào cho phép hạ mức hoặc đóng escalation?

Không phải mọi escalation đều là sự cố production. Một yêu cầu hỗ trợ có thể được chuyển sang chuyên gia mà không cần kích hoạt incident command. Ngược lại, một incident nghiêm trọng có thể cần nhiều tuyến chuyên môn và tuyến quản lý chạy đồng thời.

## 2. Bốn loại escalation thường dùng

Nên phân biệt loại escalation để tránh nhầm lẫn giữa việc gọi chuyên gia và việc xin quyết định có thẩm quyền.

| Loại | Mục đích | Ví dụ |
|---|---|---|
| Functional escalation | Chuyển vấn đề đến người/nhóm có chuyên môn phù hợp | On-call ứng dụng gọi database on-call khi truy vấn và connection pool bất thường |
| Hierarchical escalation | Chuyển lên người có quyền quyết định, ưu tiên hoặc chấp nhận rủi ro | Incident commander gọi engineering manager khi cần điều phối nhiều team hoặc chấp nhận downtime |
| Time-based escalation | Tự động chuyển cấp khi chưa có phản hồi hoặc chưa đạt tiến triển trong thời hạn | Không có acknowledgement sau 5 phút thì gọi primary tiếp theo hoặc secondary |
| External/vendor escalation | Huy động nhà cung cấp hoặc đối tác sở hữu dependency | Cloud provider, payment gateway hoặc SaaS support nhận case theo mức hỗ trợ đã mua |

Một sự cố có thể cần cả bốn loại. Ví dụ, lỗi xác thực diện rộng cần security specialist để phân tích, incident commander để điều phối, manager để quyết định tắt luồng đăng nhập và nhà cung cấp identity để điều tra lỗi nền tảng.

### Functional escalation không đồng nghĩa chuyển giao trách nhiệm hoàn toàn

Người trực đầu tiên vẫn cần duy trì incident context và theo dõi cho đến khi người nhận xác nhận tiếp quản. Việc thêm chuyên gia không có nghĩa người đầu tiên được phép rời khỏi sự cố. Trách nhiệm chỉ chuyển khi có lời xác nhận rõ ràng hoặc incident commander phân công lại.

### Hierarchical escalation không thay thế chuyên môn

Quản lý có thể quyết định ưu tiên, nguồn lực và chấp nhận rủi ro trong phạm vi được ủy quyền. Quản lý không tự thay thế đánh giá kỹ thuật của chuyên gia về database, security hoặc data integrity. Quyết định cần ghi rõ ai cung cấp khuyến nghị kỹ thuật và ai có quyền phê duyệt.

## 3. Phân loại mức nghiêm trọng trước khi định tuyến

Severity mô tả mức độ nghiêm trọng của tác động hiện tại hoặc rủi ro có thể xảy ra. Priority thường biểu thị thứ tự cần xử lý so với các công việc khác. Hai khái niệm có liên quan nhưng không nên dùng thay thế nhau.

Tổ chức có thể dùng P1/P2/P3/P4 hoặc SEV-1/SEV-2/SEV-3/SEV-4. Tên gọi không quan trọng bằng tiêu chí, thời hạn và hành động nhất quán.

### Các chiều đánh giá

- **Customer impact:** Số lượng khách hàng, tenant hoặc người dùng bị ảnh hưởng.
- **Business criticality:** Hành trình nghiệp vụ có bị dừng, mất doanh thu hoặc vi phạm nghĩa vụ không.
- **Availability:** Dịch vụ ngừng hoàn toàn hay chỉ suy giảm một phần.
- **Data integrity:** Có nguy cơ mất, sai, trùng hoặc lộ dữ liệu không.
- **Security/privacy:** Có dấu hiệu xâm nhập, credential compromise hoặc truy cập trái phép không.
- **Scope:** Một instance, một region, một service hay toàn nền tảng.
- **Duration/trend:** Tác động đang tăng, ổn định hay đã được containment.
- **Workaround:** Có biện pháp thay thế an toàn và khả dụng không.
- **Detectability:** Nhóm có đủ telemetry để biết phạm vi và mức ảnh hưởng không.
- **Regulatory/reputation:** Có nghĩa vụ thông báo hoặc rủi ro pháp lý/danh tiếng không.

Không đánh giá severity chỉ bằng số lượng alert hoặc CPU. Một lỗi dữ liệu có thể ít alert nhưng gây hậu quả nghiêm trọng; một cảnh báo CPU cao có thể không ảnh hưởng người dùng nếu còn capacity.

### Ma trận severity minh họa

| Mức | Mô tả tác động | Hành động điển hình |
|---|---|---|
| SEV-1 / Critical | Dịch vụ cốt lõi ngừng hoặc suy giảm nghiêm trọng trên diện rộng; mất dữ liệu; rủi ro bảo mật đang hoạt động; không có workaround an toàn | Kích hoạt incident command ngay, page primary và secondary, huy động chuyên gia cần thiết, cập nhật liên tục |
| SEV-2 / High | Một chức năng quan trọng hoặc một nhóm khách hàng/region bị ảnh hưởng đáng kể; workaround hạn chế; nguy cơ lan rộng | Page nhóm sở hữu dịch vụ và chuyên gia liên quan, đặt incident lead, theo dõi sát |
| SEV-3 / Moderate | Tác động có phạm vi, chức năng phụ suy giảm hoặc có workaround chấp nhận được | Tạo incident/ticket theo quy trình, gọi chuyên gia trong giờ trực hoặc theo deadline |
| SEV-4 / Low | Câu hỏi, lỗi nhỏ hoặc suy giảm không ảnh hưởng đáng kể tới dịch vụ | Xử lý theo support queue, backlog hoặc giờ làm việc |

Các ngưỡng cụ thể phải được service owner và business owner phê duyệt. Nếu hệ thống có nghĩa vụ pháp lý, an toàn hoặc dữ liệu nhạy cảm, tiêu chí có thể yêu cầu mức phản ứng cao hơn dù phạm vi người dùng nhỏ.

### Severity có thể thay đổi theo thời gian

Khi containment làm giảm tác động, incident có thể được hạ từ SEV-1 xuống SEV-2. Khi phát hiện thêm region hoặc dữ liệu bị ảnh hưởng, mức có thể tăng. Mỗi lần thay đổi cần ghi người quyết định, thời điểm, bằng chứng và lý do; không hạ severity chỉ để giảm số lần page.

## 4. Kết hợp severity với chuyên môn

Severity quyết định tốc độ và mức huy động. Loại vấn đề quyết định chuyên môn cần tham gia. Cần dùng cả hai chiều thay vì một cây escalation tuyến tính.

### Ma trận định tuyến theo nhóm chuyên môn

| Dấu hiệu hoặc lĩnh vực | Nhóm đầu mối | Nhóm hỗ trợ có thể cần |
|---|---|---|
| 5xx, exception, request timeout trong ứng dụng | Service/application on-call | Database, platform, dependency owner |
| Latency truy vấn, lock, connection exhaustion | Database on-call | Service owner, storage/platform |
| DNS, routing, TLS handshake, packet loss | Network/platform on-call | Security, cloud provider, service owner |
| Pod/node scheduling, cluster pressure, ingress | Platform/SRE on-call | Network, cloud provider, application |
| Credential, suspicious login, policy violation | Security on-call | IAM/platform, service owner, incident commander |
| Dữ liệu thiếu, sai, trùng hoặc schema mismatch | Data/platform owner | Application, database, analytics |
| Queue backlog, consumer lag, poison message | Messaging/streaming owner | Application, database, provider |
| Backup/restore, replication hoặc storage failure | Backup/storage owner | Database, platform, data owner |
| SLI/SLO burn hoặc capacity exhaustion | SRE/service owner | Platform, application, business owner |
| External API/provider outage | Dependency owner | Vendor support, service owner, incident commander |
| Payment, identity hoặc giao dịch nghiệp vụ | Domain/business service owner | Security, data, provider, support |

Ma trận phải gắn với tên nhóm, kênh liên hệ và lịch trực thực tế. Tên chuyên môn chung như “Platform” không đủ nếu người trực không biết platform on-call cụ thể nào đang chịu trách nhiệm.

### Một incident có thể cần nhiều chuyên môn song song

Không nên chờ nhóm đầu tiên kết luận xong mới gọi nhóm thứ hai nếu có dấu hiệu liên quan. Ví dụ, database latency tăng đồng thời với queue backlog có thể là một chuỗi phụ thuộc: database chậm làm consumer giảm tốc, backlog tăng và API timeout. Service on-call giữ vai trò điều phối ban đầu, đồng thời mời database và messaging specialist kiểm tra phần của họ.

## 5. Thiết kế tầng trực và vai trò

Tổ chức có thể chia tuyến trực theo tầng, nhưng mỗi tầng phải có trách nhiệm và quyền hạn rõ. Một mô hình tham khảo:

| Tầng | Vai trò | Trách nhiệm |
|---|---|---|
| L1 / Service desk | Tiếp nhận và hỗ trợ ban đầu | Xác minh thông tin, phân loại, xử lý theo runbook đơn giản, tạo ticket |
| L2 / Primary on-call | Người trực chính của service hoặc platform | Acknowledge, đánh giá impact, containment theo quyền, điều tra ban đầu và gọi chuyên gia |
| L3 / Specialist on-call | Chuyên gia ứng dụng, database, network, security, data hoặc messaging | Chẩn đoán sâu, đề xuất/triển khai remediation theo quyền |
| Incident command | Incident commander và các vai trò điều phối | Điều phối nhiều team, ưu tiên, timeline, quyết định escalation và thông tin |
| Management/business | Engineering manager, service executive hoặc business owner | Quyết định nguồn lực, trade-off, customer/business impact và risk acceptance |
| External support | Nhà cung cấp hoặc đối tác | Điều tra phần dịch vụ thuộc quyền kiểm soát của vendor và cung cấp workaround/fix |

Không phải mọi tổ chức đều cần L1-L3 riêng. Nhóm nhỏ có thể gộp vai trò, nhưng vẫn phải xác định ai nhận đầu tiên, ai là chuyên gia dự phòng, ai điều phối và ai có thẩm quyền quyết định.

### Primary, secondary và tertiary

- **Primary:** Người trực chính, nhận page đầu tiên và chịu trách nhiệm phản hồi ban đầu.
- **Secondary:** Người dự phòng được gọi khi primary không acknowledge, không thể xử lý hoặc cần thêm năng lực.
- **Tertiary/specialist:** Chuyên gia hoặc owner của một thành phần đặc thù.
- **Incident commander:** Người điều phối tổng thể; có thể là một vai trò độc lập với người xử lý kỹ thuật.

Không mặc định secondary chỉ là bản sao của primary. Secondary cần biết cách tiếp quản và có quyền truy cập tương đương cần thiết.

## 6. Xây dựng ma trận escalation có thể sử dụng

Ma trận phải chuyển một tín hiệu hoặc tình huống thành hành động cụ thể. Mỗi dòng nên chỉ rõ trigger, người nhận, thời hạn, hành động nếu không có phản hồi và điều kiện kết thúc.

Các trường tối thiểu:

- Service/domain và environment.
- Alert hoặc incident category.
- Severity/priority.
- Primary contact và backup contact.
- Specialist group.
- Incident commander trigger.
- Management/business/security notification trigger.
- Acknowledge deadline và escalation deadline.
- Contact channel và fallback channel.
- Runbook hoặc service context link.
- Owner cập nhật roster.

### Ví dụ ma trận định tuyến

| Trigger | Severity | Nhận đầu tiên | Huy động thêm | Điều kiện chuyển cấp |
|---|---|---|---|---|
| Checkout 5xx vượt ngưỡng trên nhiều region | SEV-1 | Checkout primary | Secondary, incident commander, database/platform theo tín hiệu | Không ack trong 5 phút hoặc impact tiếp tục tăng |
| Một tenant không thể tạo đơn, các tenant khác bình thường | SEV-2 | Checkout primary | Domain owner, data specialist nếu record sai | Không có workaround trong 15 phút hoặc phạm vi mở rộng |
| Queue lag tăng nhưng API vẫn phục vụ | SEV-2/3 tùy SLO | Messaging primary | Consumer owner, database specialist | Oldest message age vượt deadline nghiệp vụ |
| Credential bị lộ trong repository | SEV-1/2 tùy scope và quyền | Security on-call | IAM/platform, service owner, incident commander | Credential có quyền cao hoặc có dấu hiệu bị dùng |
| Câu hỏi về dashboard không ảnh hưởng vận hành | SEV-4 | Support queue | Observability owner nếu cần | Chuyển backlog theo SLA support |

Ví dụ chỉ minh họa cách thiết kế. Các ngưỡng và thời gian phải khớp với SLO, hợp đồng hỗ trợ và năng lực trực thực tế.

## 7. Acknowledge, response và mitigation là ba mốc khác nhau

Một người nhận page có thể bấm acknowledge nhưng chưa bắt đầu điều tra. Vì vậy, chính sách cần phân biệt các mốc thời gian:

- **Acknowledge time:** Thời gian từ khi page được gửi đến khi người nhận xác nhận đã thấy và chịu trách nhiệm phản hồi.
- **Response time:** Thời gian từ khi page được gửi đến khi có hành động xử lý đầu tiên có ý nghĩa.
- **Mitigation time:** Thời gian đến khi tác động được giảm hoặc containment đạt.
- **Resolution time:** Thời gian đến khi dịch vụ được khôi phục hoàn toàn hoặc sự cố được xử lý theo định nghĩa.

Không dùng acknowledgement như bằng chứng incident đang được xử lý. Người trực cần cập nhật trạng thái và hành động đầu tiên, ví dụ mở dashboard, xác nhận phạm vi, kích hoạt incident channel hoặc thực hiện bước runbook được phép.

### Ví dụ mục tiêu phản hồi

| Severity | Acknowledge mục tiêu | Hành động đầu tiên | Escalation nếu không phản hồi |
|---|---:|---:|---|
| SEV-1 | 5 phút | Ngay sau acknowledge | Page secondary và incident commander |
| SEV-2 | 10 phút | Trong 15 phút | Page secondary/specialist theo policy |
| SEV-3 | 1 giờ trong giờ trực | Theo SLA support | Chuyển owner hoặc manager khi quá hạn |
| SEV-4 | Theo support queue | Theo lịch làm việc | Escalate theo SLA ticket |

Đây là ví dụ để xây dựng policy, không phải tiêu chuẩn chung. Hãy đặt mục tiêu theo mức độ tác động, thời gian khách hàng có thể chờ, coverage và khả năng xử lý.

## 8. Quy tắc time-based escalation

Time-based escalation cần có timer rõ ràng và một hành động kế tiếp xác định. Timer nên bắt đầu từ sự kiện đã thống nhất, thường là lúc alert được page hoặc incident được tạo.

Một chuỗi tham khảo:

1. Page primary.
2. Nếu không acknowledge trong thời hạn, page secondary.
3. Nếu vẫn không có phản hồi, gọi incident commander hoặc on-call manager.
4. Nếu incident là SEV-1/SEV-2, tiếp tục huy động specialist theo ma trận.
5. Nếu cần dependency ngoài, mở vendor case và gọi hotline theo support entitlement.
6. Nếu kênh chính không hoạt động, dùng fallback channel đã định nghĩa.

### Timer không được reset tùy tiện

Một alert được gửi lại hoặc một người chuyển trạng thái ticket không nên tự động reset escalation timer nếu chưa có người chịu trách nhiệm. Nếu thay đổi severity hoặc owner, ghi rõ thời điểm và chính sách timer mới.

### Không để vòng lặp escalation

Định tuyến sai có thể tạo vòng lặp: nhóm A gọi nhóm B, nhóm B trả lại A, rồi alert lại page nhóm A. Mỗi incident cần một accountable owner và một người điều phối. Nếu chưa rõ chuyên môn, primary giữ trách nhiệm trong khi incident commander phân công một người xác định owner.

## 9. Quy trình khi primary không phản hồi hoặc không thể xử lý

Người trực có thể không phản hồi vì mất kết nối, thiết bị lỗi, đang xử lý incident khác hoặc không đủ quyền. Quy trình phải hoạt động mà không phụ thuộc vào việc primary giải thích lý do.

Khi quá acknowledge deadline:

- Tự động page secondary qua kênh độc lập nếu có.
- Nếu secondary không phản hồi, gọi on-call manager hoặc incident commander.
- Với SEV-1, không chờ hết nhiều vòng tuần tự nếu tác động đang tăng; page các vai trò thiết yếu song song theo policy.
- Ghi lại lần page, delivery status, acknowledgement và người tiếp quản.
- Thu hồi hoặc chuyển trách nhiệm rõ ràng để tránh hai người cùng giả định người kia đang xử lý.

Nếu primary phản hồi muộn sau khi secondary đã tiếp quản, incident commander hoặc owner hiện tại quyết định phân công tiếp; không tự ý thay đổi người chịu trách nhiệm giữa chừng.

### Khi không liên lạc được bất kỳ ai

- Dùng fallback channel: phone tree, SMS, pager provider khác hoặc emergency bridge.
- Kích hoạt incident commander/manager theo danh sách dự phòng.
- Dùng quyền break-glass chỉ khi điều kiện và thẩm quyền đã được quy định.
- Thực hiện containment an toàn trong runbook nếu người trực có quyền.
- Ghi nhận mọi quyết định và tiếp tục thử liên lạc theo chu kỳ đã định.
- Sau sự cố, mở action để sửa roster, provider hoặc coverage gap.

Không dựa vào một kênh duy nhất nếu chính hệ thống đó có thể bị ảnh hưởng bởi incident, ví dụ dùng chat nội bộ duy nhất khi SSO hoặc mạng công ty đang lỗi.

## 10. Incident commander và điều phối nhiều nhóm

Khi incident cần nhiều nhóm hoặc có tác động lớn, một người nên giữ vai trò incident commander (IC). IC điều phối công việc, thời gian và thông tin; không nhất thiết là người có chuyên môn sâu nhất hoặc trực tiếp sửa lỗi.

Trách nhiệm của IC:

- Xác nhận severity và phạm vi hiện tại.
- Mở incident channel/bridge và ghi timeline.
- Chỉ định technical lead và các workstream.
- Gọi specialist, management, security, data hoặc vendor theo nhu cầu.
- Ưu tiên containment và quyết định cần phê duyệt.
- Đặt nhịp cập nhật trạng thái.
- Quản lý handoff giữa ca trực.
- Theo dõi action item, risk và quyết định.
- Xác nhận điều kiện de-escalation và closure.

### Phân vai trong incident lớn

| Vai trò | Trách nhiệm |
|---|---|
| Incident commander | Điều phối, severity, quyết định luồng công việc và escalation |
| Technical lead | Tổng hợp giả thuyết kỹ thuật, phân công điều tra và đề xuất remediation |
| Communications lead | Cập nhật support, business, leadership và khách hàng theo policy |
| Scribe | Ghi timeline, quyết định, bằng chứng và action |
| Specialist | Điều tra một miền chuyên môn |
| Service owner | Xác nhận hành vi dịch vụ, SLI/SLO và recovery |

Với incident nhỏ, một người có thể kiêm IC và technical lead. Khi tải công việc tăng, cần tách vai trò để IC không vừa điều phối vừa thực hiện mọi thao tác.

### Escalation khi có nhiều giả thuyết

IC không cần chờ root cause chắc chắn mới huy động nhóm. Có thể mở workstream song song: application, database, network và provider. Mỗi workstream cần owner, câu hỏi cần trả lời, bằng chứng cần thu thập và thời hạn cập nhật.

## 11. Escalation theo lĩnh vực chuyên môn

### Application/service owner

Gọi application on-call khi có exception, deployment regression, request failure, business transaction error hoặc hành vi không đúng hợp đồng API. Cung cấp release ID, endpoint, request/correlation ID đã redaction, error pattern và thời điểm bắt đầu.

### Database/data platform

Gọi database specialist khi có connection exhaustion, lock, replication lag, query latency, storage pressure, transaction failure hoặc nghi ngờ data integrity. Cung cấp database/cluster, query fingerprint, thời gian, connection pool, replica lag và tác động nghiệp vụ; tránh gửi dữ liệu nhạy cảm không cần thiết.

### Network/platform/cloud

Gọi network/platform khi có DNS, routing, TLS, ingress, load balancer, node/cluster, quota hoặc cloud control plane issue. Cung cấp region, zone, resource ID, deployment/config change và test từ nhiều failure domain.

### Security/IAM

Gọi security on-call khi có credential exposure, suspicious access, policy bypass, malware signal, data exfiltration hoặc vulnerability đang bị khai thác. Không trì hoãn escalation chỉ vì chưa đủ bằng chứng compromise. Giữ evidence, tránh lan truyền secret và tuân thủ kênh restricted.

### Data engineering/messaging

Gọi data hoặc messaging specialist khi có schema mismatch, missing event, consumer lag, poison message, replay, duplicate hoặc reconciliation mismatch. Cung cấp topic/queue, partition, offset, event type, consumer version và phạm vi dữ liệu.

### Business/domain specialist

Gọi domain owner khi cần đánh giá tác động của giao dịch, thanh toán, đơn hàng, tồn kho, báo cáo hoặc nghĩa vụ nghiệp vụ. Nhóm kỹ thuật không nên tự quyết định chấp nhận sai lệch dữ liệu hay bù trừ tài chính nếu không có thẩm quyền.

## 12. Escalation tới nhà cung cấp và đối tác

Một số lỗi nằm ngoài quyền kiểm soát trực tiếp: cloud region, identity provider, payment gateway, DNS provider, CDN, SaaS hoặc dịch vụ dữ liệu bên ngoài. Escalation vendor cần được chuẩn bị trước khi xảy ra incident.

Thông tin cần có:

- Vendor/service name và account/support plan.
- Support case ID và severity theo taxonomy của vendor.
- Tác động thực tế và dịch vụ nội bộ bị ảnh hưởng.
- Region, resource ID, request/correlation ID và timestamp UTC.
- Error code, latency, retry pattern và bằng chứng đã redaction.
- Workaround đã thử và kết quả.
- Mức hỗ trợ cần: technical support, incident manager hoặc executive escalation.
- Người liên hệ nội bộ chịu trách nhiệm theo dõi case.

### Không giao toàn bộ incident cho vendor

Vendor có thể điều tra phần dịch vụ của họ, nhưng service owner vẫn chịu trách nhiệm với khách hàng và hệ thống tích hợp. Nhóm nội bộ cần tiếp tục containment, workaround, SLI monitoring và cập nhật stakeholder.

### Vendor không phản hồi

Nếu vendor không phản hồi trong SLA hỗ trợ:

- Chuyển case lên mức hỗ trợ cao hơn theo hợp đồng.
- Dùng hotline hoặc emergency support channel.
- Yêu cầu incident manager nếu có.
- Kích hoạt workaround hoặc failover đã chuẩn bị.
- Cập nhật business owner về phụ thuộc và thời gian chưa chắc chắn.
- Ghi lại SLA breach và đưa vào vendor review sau incident.

Không tự suy đoán trạng thái toàn cầu của nhà cung cấp chỉ từ một dashboard; đối chiếu status page, case response và kiểm tra thực tế của dịch vụ.

## 13. Kênh liên lạc và thông tin trong page

Một escalation chỉ hữu ích nếu người nhận hiểu vì sao họ được gọi và cần làm gì. Alert payload cần ngắn, có cấu trúc và liên kết đến ngữ cảnh đầy đủ.

Thông tin nên có:

- Service và environment.
- Severity và impact summary.
- Alert/incident ID.
- Thời điểm bắt đầu và thời điểm phát hiện.
- SLI/SLO hoặc business journey bị ảnh hưởng.
- Scope: region, tenant, endpoint hoặc dependency.
- Tín hiệu chính và link dashboard/log/trace.
- Người đang chịu trách nhiệm.
- Hành động đã thực hiện và kết quả.
- Runbook link và escalation contact tiếp theo.

### Ví dụ nội dung page

~~~text
SEV-1 | checkout-api | production
Impact: Checkout requests failing in region-a and region-b.
Since: 10:42 UTC
Signal: 5xx rate 18%, checkout success below objective.
Owner: Checkout primary on-call
Action: Incident bridge opened; deployment rollback under evaluation.
Need: Database specialist to assess connection saturation.
Links: incident record, dashboard, runbook
Next update: 10:55 UTC
~~~

Không đưa token, password, session ID, dữ liệu cá nhân hoặc payload nhạy cảm vào page. Dùng reference và link có kiểm soát quyền.

### Chọn kênh theo mức độ

- SEV-1: Page/phone/pager có xác nhận, bridge trực tiếp và kênh status nội bộ.
- SEV-2: Page on-call và incident channel; gọi khi cần quyết định nhanh.
- SEV-3: Ticket/queue hoặc page theo policy và support hours.
- SEV-4: Support portal hoặc backlog.

Kênh thực tế phải dựa trên khả năng delivery, acknowledgement và fallback; không chỉ dựa vào thói quen của một nhóm.

## 14. Handoff giữa người trực và giữa các ca

Escalation không kết thúc khi đổi ca. Người tiếp nhận phải biết hiện trạng, việc đã thử, rủi ro còn lại và quyết định đang chờ.

Handoff tối thiểu:

- Incident ID, severity, service và impact.
- Current owner, IC và các specialist đang tham gia.
- Timeline và thời điểm cập nhật gần nhất.
- Những gì đã xác nhận, giả thuyết còn mở và bằng chứng.
- Hành động đã thực hiện, kết quả và thay đổi production.
- Risk/guardrail đang theo dõi.
- Decision pending và người có thẩm quyền.
- Vendor case và trạng thái.
- Next action, owner và deadline.
- Điều kiện escalation tiếp theo.

### Handoff có xác nhận

Người giao ca tóm tắt; người nhận xác nhận đã hiểu và chấp nhận ownership. Nếu incident SEV-1 đang hoạt động, nên có cuộc bàn giao trực tiếp hoặc bridge overlap. Không coi việc gửi một tin nhắn là hoàn tất handoff.

### Tránh mất ngữ cảnh

Ghi timeline và quyết định vào incident record có thẩm quyền. Chat là kênh phối hợp, không nên là nơi duy nhất lưu kết quả điều tra. Link đến log, dashboard và deployment record cần đủ quyền truy cập cho người nhận.

## 15. De-escalation và kết thúc tuyến nâng cấp

De-escalation là giảm mức huy động hoặc chuyển sự cố sang trạng thái xử lý thông thường khi điều kiện rủi ro đã thay đổi. Không de-escalate chỉ vì alert đã tự resolve trong một khoảng ngắn.

Điều kiện có thể gồm:

- Tác động người dùng đã giảm và ổn định trong cửa sổ quan sát.
- SLI/SLO hoặc business journey trở lại trong ngưỡng.
- Không còn dấu hiệu mở rộng phạm vi.
- Data integrity đã được kiểm tra hoặc có kế hoạch reconciliation rõ.
- Security containment vẫn có hiệu lực và điều tra còn lại có owner.
- Workaround ổn định và được business owner chấp nhận.
- Các nhóm không còn cần điều phối liên tục.

### Quyết định de-escalation

IC hoặc người được policy ủy quyền quyết định hạ severity. Ghi lý do, bằng chứng, thời điểm và các công việc còn mở. Các specialist có thể rời bridge khi workstream của họ đã bàn giao kết quả và owner tiếp theo.

### Đóng incident và đóng action

Incident có thể đóng khi dịch vụ ổn định theo tiêu chí đã định và không còn hành động khẩn cấp. Root cause analysis, security investigation hoặc data reconciliation có thể tiếp tục dưới ticket riêng với owner/deadline. Không để action quan trọng biến mất khi đóng incident chính.

## 16. Quản lý roster, coverage và khả năng liên lạc

Ma trận escalation chỉ hữu ích nếu thông tin liên hệ đúng và có người trực thật. Roster cần được quản lý như dữ liệu vận hành quan trọng.

Thông tin roster:

- Tên nhóm/service và timezone.
- Primary, secondary và escalation manager.
- Lịch trực, ca, ngày nghỉ và holiday coverage.
- Phone/pager/chat/email endpoint phù hợp.
- Kỹ năng hoặc domain chịu trách nhiệm.
- Quyền truy cập và quyền thực thi cần thiết.
- Người thay thế khi nghỉ hoặc không khả dụng.
- Ngày kiểm tra/cập nhật gần nhất.

### Coverage theo thời gian

Với dịch vụ hoạt động toàn cầu, cần xác định rõ follow-the-sun handoff hoặc coverage ngoài giờ. Không giả định nhóm ở múi giờ khác có thể phản hồi ngay nếu lịch trực không ghi nhận.

### Kiểm tra roster

- Xác nhận số điện thoại/pager endpoint còn hoạt động.
- Kiểm tra notification delivery và acknowledgement.
- Xác nhận primary/secondary đang có lịch trực.
- Kiểm tra backup khi một người đồng thời tham gia incident khác.
- Kiểm tra quyền truy cập dashboard, runbook, cloud console và incident tool.
- Xác nhận vendor contact và support entitlement.

Thay đổi nhân sự hoặc tổ chức cần cập nhật roster cùng ngày hiệu lực. Roster quá hạn là một rủi ro readiness, không phải lỗi tài liệu nhỏ.

## 17. Escalation policy và tự động hóa

Paging/incident platform có thể tự động hóa routing, timer, acknowledgement, deduplication và notification. Tuy nhiên, automation chỉ tốt khi rule và ownership được duy trì.

### Thành phần policy

- Service/alert routing key.
- Severity mapping.
- Primary schedule và override.
- Secondary/fallback schedule.
- Escalation delay và số lần retry.
- Notification channel và delivery confirmation.
- Suppression/maintenance window có expiry.
- Incident creation và deduplication key.
- Auto-resolve condition.
- Audit log và policy owner.

### Routing rule cần tránh

- Route mọi alert vào một người duy nhất.
- Dùng email làm kênh duy nhất cho SEV-1.
- Escalate cùng một alert vô hạn mà không có deduplication.
- Suppress alert critical khi maintenance không có expiry.
- Auto-resolve khi metric biến mất, vì no-data có thể là lỗi monitoring.
- Định tuyến dựa trên service name không chuẩn hóa.

### Kiểm tra automation sau thay đổi

Mỗi thay đổi service catalog, team name, on-call schedule hoặc alert label có thể làm route hỏng. Pipeline hoặc periodic check nên xác minh mọi critical alert có owner, schedule và fallback. Thử notification test khi thay đổi policy.

## 18. Bảo mật và quyền trong quá trình escalation

Escalation có thể mở rộng quyền truy cập vào hệ thống production, log hoặc dữ liệu nhạy cảm. Người được gọi cần có quyền phù hợp với vai trò, không mặc định mọi specialist đều cần quyền admin.

Kiểm soát:

- Least privilege cho dashboard, logs, shell và cloud console.
- Break-glass có MFA, time limit, approval và audit.
- Restricted channel cho security/privacy incident.
- Redaction thông tin xác thực và dữ liệu cá nhân trong alert.
- Ghi lại người truy cập và thay đổi production.
- Thu hồi quyền tạm thời sau incident.
- Chỉ chia sẻ evidence theo need-to-know.

Với incident security, không gửi chi tiết exploit hoặc credential vào kênh incident rộng nếu policy yêu cầu kênh hạn chế. IC vẫn cần một bản tóm tắt impact để điều phối.

## 19. Theo dõi hiệu quả escalation

Escalation cần được đo để tìm ra điểm nghẽn: page có đến không, ai phản hồi, mất bao lâu để gọi đúng chuyên gia và khi nào có quyết định.

Metric gợi ý:

| Metric | Ý nghĩa |
|---|---|
| Page delivery success | Tỷ lệ page được nhà cung cấp xác nhận gửi |
| Acknowledge time | Thời gian từ page đến acknowledgement |
| Time to first action | Thời gian đến hành động xử lý có ý nghĩa |
| Time to specialist | Thời gian đến khi đúng chuyên gia tham gia |
| Escalation count | Số lần chuyển cấp trong incident |
| Unacknowledged page rate | Tỷ lệ page không được acknowledge trong deadline |
| Wrong-team routing | Số lần định tuyến sai hoặc chuyển vòng |
| Handoff delay | Thời gian bàn giao ownership giữa ca |
| Vendor response time | Thời gian nhà cung cấp phản hồi theo case |
| Coverage gap | Số khoảng thời gian thiếu primary/secondary |
| Repeat escalation | Số incident lặp lại do cùng một khoảng trống routing |

Không tối ưu bằng cách làm giảm số lần escalation bằng mọi giá. Mục tiêu là gọi đúng người đủ sớm, không tạo page không cần thiết và không bỏ sót sự cố quan trọng.

### Phân tích sau incident

Xem xét:

- Severity ban đầu có đúng không?
- Alert có route đến đúng nhóm không?
- Primary/secondary có acknowledge đúng hạn không?
- Có phải gọi quá nhiều nhóm hoặc gọi sai chuyên môn không?
- IC có được chỉ định đủ sớm không?
- Quyền quyết định có làm chậm containment không?
- Vendor có được gọi đúng mức hỗ trợ không?
- Handoff có làm mất ngữ cảnh không?
- Roster, runbook hoặc policy nào cần sửa?

Chuyển phát hiện thành action có owner, deadline và cách xác minh.

## 20. Diễn tập tuyến escalation

Không thể xác minh một escalation path chỉ bằng cách đọc policy. Cần kiểm tra page, contact, timer, routing và khả năng tiếp quản trong điều kiện thực tế.

### Kịch bản diễn tập

| Kịch bản | Cách thử | Kết quả cần xác minh |
|---|---|---|
| Primary không acknowledge | Dùng test page và để hết timer | Secondary nhận page và xác nhận |
| Primary không khả dụng | Đánh dấu unavailable trong lịch test | Route chuyển sang backup |
| Sai chuyên môn ban đầu | Phát alert test cho một domain phụ thuộc | Functional escalation đến đúng specialist |
| SEV-1 nhiều team | Diễn tập incident giả lập | IC được chỉ định và workstream có owner |
| Vendor outage | Mở support exercise theo quy trình | Case ID, severity và escalation contact hoạt động |
| Handoff qua ca | Bàn giao incident giả lập | Người nhận xác nhận ownership và next action |
| Pager/chat provider lỗi | Mô phỏng kênh chính không khả dụng | Fallback channel hoạt động |
| Roster stale | Kiểm tra contact đã thay đổi | Có phát hiện và sửa contact sai |
| Alert storm | Phát nhiều alert liên quan | Deduplication/grouping giữ đúng severity và owner |
| De-escalation | Giả lập tác động ổn định | Có quyết định hạ mức và action còn lại có owner |

### Tiêu chí pass

- Page đến đúng người và đúng kênh.
- Acknowledge và time-based escalation diễn ra theo policy.
- Secondary/fallback thực sự có thể tiếp quản.
- Specialist nhận đủ context để bắt đầu.
- Incident commander được kích hoạt đúng điều kiện.
- Không có vòng lặp hoặc ownership mơ hồ.
- Vendor route và support entitlement có thể sử dụng.
- Handoff có xác nhận.
- Audit log và timeline ghi lại đầy đủ.
- Action sau diễn tập có owner và deadline.

Diễn tập cần dùng test contact và test incident để tránh gây hiểu nhầm hoặc page nhầm khách hàng. Thông báo trước cho người tham gia theo phạm vi bài tập nhưng vẫn kiểm tra được automation cần thiết.

## 21. Runbook khi cần nâng mức xử lý

### Khi nhận alert hoặc yêu cầu hỗ trợ

1. Xác minh service, environment, alert ID và thời điểm.
2. Xác định impact, severity sơ bộ và business journey bị ảnh hưởng.
3. Acknowledge page và ghi owner hiện tại.
4. Mở runbook/dashboard và kiểm tra tín hiệu chính.
5. Nếu vượt chuyên môn hoặc quyền, gọi specialist theo ma trận.
6. Nếu tác động nghiêm trọng hoặc nhiều nhóm, kích hoạt IC.
7. Ghi hành động đã thực hiện, kết quả và quyết định.

### Khi không có phản hồi

1. Kiểm tra delivery status của page.
2. Để automation chuyển sang secondary theo timer.
3. Nếu secondary không phản hồi, gọi manager/IC hoặc fallback channel.
4. Với SEV-1, huy động song song các vai trò thiết yếu theo policy.
5. Ghi lại ai đã tiếp quản và thời điểm.

### Khi cần vendor hoặc management

1. Chuẩn bị impact summary và evidence đã redaction.
2. Mở case theo support entitlement.
3. Ghi case ID, severity vendor và người theo dõi.
4. Escalate theo hợp đồng nếu quá thời hạn.
5. Tiếp tục workaround và monitoring nội bộ.
6. Xin quyết định management/business khi cần trade-off hoặc chấp nhận tác động.

### Khi bàn giao hoặc kết thúc

1. Tóm tắt timeline, impact, trạng thái và giả thuyết.
2. Ghi next action, owner, deadline và escalation trigger.
3. Người nhận xác nhận ownership.
4. IC quyết định de-escalation khi điều kiện đạt.
5. Đóng incident và chuyển follow-up sang ticket có owner.

## 22. Ví dụ: checkout lỗi tăng trên nhiều region

Dashboard phát hiện checkout success giảm mạnh ở hai region. API error rate tăng, queue lag cũng tăng. Primary on-call của Checkout nhận page SEV-1 và acknowledge trong thời hạn.

**Định tuyến ban đầu:** Primary mở incident record, xác nhận phạm vi hai region và kích hoạt incident commander. IC mở bridge, chỉ định Checkout technical lead và gọi database specialist cùng messaging specialist vì có tín hiệu connection saturation và queue lag. Communications lead cập nhật support và business owner.

**Phân tích song song:** Checkout specialist kiểm tra deployment gần nhất và request trace. Database specialist xác nhận connection pool cạn do query tăng thời gian chờ. Messaging specialist xác nhận consumer xử lý chậm vì cùng database dependency. Các nhóm cập nhật bằng chứng và đề xuất riêng cho IC.

**Quyết định:** Service owner đề xuất rollback một thay đổi query; IC điều phối kiểm tra guardrail. Nếu rollback ảnh hưởng schema hoặc có rủi ro dữ liệu, data owner tham gia quyết định. Business owner nhận cập nhật về thời gian gián đoạn dự kiến.

**Escalation ngoài:** Nếu database là managed service và có dấu hiệu platform issue, platform owner mở vendor case với request ID, region, timestamp và metric đã redaction. Vendor điều tra phần hạ tầng; nhóm nội bộ vẫn giữ incident ownership.

**Hạ mức:** Sau rollback, checkout success phục hồi và queue lag giảm ổn định trong cửa sổ quan sát. IC hạ severity, specialist bàn giao kết quả, support tiếp tục theo dõi khách hàng bị ảnh hưởng. Các đơn chưa xác định kết quả được giao data/domain owner đối soát riêng.

Ví dụ cho thấy escalation theo chuyên môn và severity phải chạy song song. Người trực đầu tiên giữ ownership cho tới khi IC hoặc người được chỉ định tiếp quản; các specialist chịu trách nhiệm workstream của họ và không tự đóng incident tổng thể.

## 23. Mẫu escalation policy

Mẫu YAML dưới đây minh họa một policy có routing theo service, severity, chuyên môn và timer. Tên nhóm, lịch trực và ngưỡng phải được thay bằng dữ liệu đã được tổ chức xác nhận.

~~~yaml
escalation_policy:
  service: "checkout-api"
  owner: "Checkout Platform"
  routes:
    - category: "application"
      severities:
        - "SEV-1"
        - "SEV-2"
      primary: "checkout-primary"
      secondary: "checkout-secondary"
      specialists:
        - "checkout-service-owner"
      incident_commander:
        trigger: "SEV-1"
    - category: "database"
      severities:
        - "SEV-1"
        - "SEV-2"
      primary: "database-primary"
      secondary: "database-secondary"
      specialists:
        - "data-platform-owner"
      incident_commander:
        trigger: "multi-service-impact"
    - category: "security"
      severities:
        - "SEV-1"
        - "SEV-2"
      primary: "security-oncall"
      secondary: "security-manager"
      specialists:
        - "iam-platform-owner"
      incident_commander:
        trigger: "active-compromise-or-broad-impact"
  timers:
    SEV-1:
      acknowledge_minutes: 5
      first_action_minutes: 5
      page_secondary_after_minutes: 5
      notify_incident_commander: "immediate"
    SEV-2:
      acknowledge_minutes: 10
      first_action_minutes: 15
      page_secondary_after_minutes: 10
    SEV-3:
      acknowledge_minutes: 60
      route: "support-queue"
  fallback:
    channels:
      - "pager"
      - "phone-tree"
      - "incident-bridge"
    owner: "oncall-manager"
  vendor:
    support_plan: "[support entitlement]"
    escalation_contact: "[vendor emergency contact]"
  audit:
    record_delivery: true
    record_acknowledgement: true
    record_owner_changes: true
~~~

Mẫu này không phải schema chuẩn của một paging platform cụ thể. Khi triển khai, cần xác minh công cụ hỗ trợ đúng semantics của timer, schedule, fallback và incident trigger.

## 24. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác minh escalation path tồn tại trong công cụ, có owner thật và hoạt động trong diễn tập.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| Severity model | Severity matrix, impact criteria và policy | Nhóm có phân loại nhất quán không? |
| Functional routing | Service/domain matrix và specialist roster | Alert có đến đúng chuyên môn không? |
| Hierarchical authority | Role matrix, manager/IC contact và risk authority | Ai có quyền quyết định và chấp nhận rủi ro? |
| Primary/secondary | On-call schedule và backup coverage | Có người trực chính và dự phòng ở mọi thời điểm cần thiết không? |
| Time-based escalation | Timer, retry và fallback configuration | Không phản hồi có tự động chuyển cấp không? |
| Incident command | IC trigger, role card và bridge procedure | Incident nhiều nhóm có người điều phối không? |
| Vendor support | Support plan, case workflow và hotline | Có thể gọi đúng mức hỗ trợ khi dependency lỗi không? |
| Alert payload | Page template và dashboard/runbook links | Người nhận có đủ context để hành động không? |
| Handoff | Handoff template, acknowledgement và timeline | Ownership có được chuyển giao rõ ràng không? |
| De-escalation | Exit criteria và incident closure record | Có hạ mức dựa trên bằng chứng không? |
| Access/security | RBAC, break-glass, restricted channel và audit | Người được gọi có quyền phù hợp và có kiểm soát không? |
| Exercise | Kết quả test primary failure, fallback, vendor và handoff | Tuyến escalation đã được thử thực tế chưa? |
| Metrics | Ack time, time to specialist, routing error và coverage gap | Nhóm có biết tuyến nào đang chậm hoặc sai không? |

### Tiêu chí sẵn sàng tối thiểu

Trước khi bàn giao dịch vụ, cần chứng minh:

- Severity có tiêu chí tác động và hành động tương ứng.
- Có ma trận định tuyến theo service, loại vấn đề và chuyên môn.
- Primary, secondary, specialist và incident commander có owner cụ thể.
- Acknowledge, first action và escalation timer được định nghĩa.
- Có fallback channel khi primary hoặc paging provider không khả dụng.
- SEV-1 có thể huy động các vai trò thiết yếu song song theo policy.
- Management/business/security được thông báo theo trigger và quyền hạn.
- Vendor support contact và entitlement đã được kiểm tra.
- Alert/page có context, runbook và incident link.
- Handoff có xác nhận ownership và next action.
- De-escalation có tiêu chí, người quyết định và evidence.
- Roster, quyền truy cập và contact được kiểm tra định kỳ.
- Diễn tập xác nhận routing, timer, fallback, vendor và handoff.
- Các khoảng trống có owner, deadline và risk acceptance.

Nếu primary không phản hồi mà không có secondary/fallback, hoặc không xác định được ai có quyền điều phối incident lớn, escalation readiness chưa đạt. Ghi nhận khoảng trống và khắc phục trước khi dựa vào tuyến này cho production.

## 25. Những sai lầm thường gặp

**Chỉ có một contact cho toàn dịch vụ.** Người đó có thể nghỉ, mất kết nối hoặc thiếu chuyên môn. Cần primary, secondary và escalation manager.

**Định tuyến chỉ theo severity.** Cùng SEV-1 nhưng lỗi database và credential compromise cần chuyên gia khác nhau. Kết hợp severity với category/domain.

**Định tuyến chỉ theo chuyên môn.** Một lỗi nhỏ và một incident diện rộng không cần cùng mức huy động. Severity quyết định tốc độ và phạm vi.

**Acknowledge được coi là đã xử lý.** Người nhận có thể chưa làm gì. Theo dõi first action và mitigation.

**Chờ primary hết mọi bước mới gọi chuyên gia.** Với SEV-1, có thể cần huy động song song để giảm thời gian chẩn đoán.

**Gửi tất cả alert tới mọi nhóm.** Alert fatigue làm giảm chú ý. Dùng routing, grouping, deduplication và severity.

**Không có fallback channel.** Paging provider hoặc SSO có thể cùng bị ảnh hưởng. Chuẩn bị kênh độc lập.

**Không chỉ định incident commander.** Nhiều specialist có thể làm việc nhưng không ai tổng hợp, ưu tiên hoặc cập nhật stakeholder.

**Vendor được xem là owner của incident.** Vendor chỉ kiểm soát phần dịch vụ của họ. Service owner nội bộ vẫn giữ trách nhiệm.

**Handoff chỉ là tin nhắn.** Người nhận có thể không hiểu hoặc không nhận ownership. Yêu cầu xác nhận và next action.

**Roster không được kiểm tra.** Số điện thoại, lịch trực và quyền có thể đã lỗi thời. Kiểm tra delivery và access định kỳ.

**Hạ severity khi alert resolve.** Dữ liệu có thể biến mất hoặc tác động chỉ tạm ngừng. Dựa vào SLI, business validation và cửa sổ ổn định.

## 26. Checklist kết thúc đánh giá

Trước khi ORR xác nhận tuyến escalation đã sẵn sàng, hãy kiểm tra:

- Severity model phản ánh customer impact, business impact, data và security risk.
- Functional, hierarchical, time-based và vendor escalation được phân biệt.
- Ma trận định tuyến chỉ rõ service, category, primary, secondary và specialist.
- Incident commander có trigger, quyền và role card.
- Acknowledge, first action, mitigation và resolution được đo riêng.
- Timer chuyển cấp và fallback channel đã cấu hình.
- Primary/secondary coverage phù hợp múi giờ, ngày nghỉ và lịch trực.
- SEV-1 có cơ chế huy động song song khi cần.
- Alert payload có impact, scope, owner, evidence và runbook link.
- Vendor contact và support entitlement đã được xác minh.
- Handoff có timeline, next action, deadline và xác nhận ownership.
- De-escalation và closure có điều kiện dựa trên bằng chứng.
- Quyền production, restricted channel và audit đáp ứng yêu cầu bảo mật.
- Diễn tập primary failure, specialist routing, incident command, vendor và fallback đã đạt.
- Metric escalation được theo dõi và action cải tiến có owner.
- Khoảng trống còn lại có deadline và người chấp nhận rủi ro đúng thẩm quyền.

Tuyến nâng mức xử lý chỉ đáng tin khi người trực biết ai cần được gọi, người nhận biết mình phải làm gì và trách nhiệm không bị đứt trong lúc chuyển cấp. Khi severity, chuyên môn, quyền quyết định, thời hạn và fallback được định nghĩa rõ rồi kiểm tra bằng diễn tập, dịch vụ có thể huy động đúng năng lực sớm hơn, giảm thời gian tác động và bàn giao sự cố an toàn giữa các nhóm.
