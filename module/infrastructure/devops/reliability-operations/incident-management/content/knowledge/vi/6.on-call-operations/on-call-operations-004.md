# Xác nhận đã nhận cảnh báo và xử lý khi không có phản hồi

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **gửi cảnh báo**, **thiết bị nhận thông báo**, **người trực xác nhận (ACK)** và **người thực sự đang ứng phó**.
- Thực hiện quy trình nhận cảnh báo, xác nhận trách nhiệm, đánh giá tác động và bắt đầu xử lý theo runbook.
- Thiết kế điều kiện **không ACK (no-response/no-ACK)** và các mức leo thang đến trực dự phòng, đầu mối khẩn cấp hoặc người điều phối.
- Giải quyết tình huống ACK đến muộn, nhiều người ACK, ACK nhưng không có hành động, người trực mất kết nối và công cụ paging bị lỗi.
- Đo thời gian xác nhận (time to acknowledge, TTA), tỷ lệ leo thang, chất lượng bàn giao và kiểm thử quy trình bằng diễn tập có kiểm soát.

Bài thuộc chương **Trực vận hành** của **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ: **phát hiện → phân cấp mức độ ảnh hưởng → Incident Command → điều tra → giảm thiểu → xác minh khôi phục → truyền thông → postmortem không đổ lỗi và cải tiến runbook/diễn tập**. Bài học này tập trung vào một mắt xích thường bị xem nhẹ: **ai đã thực sự tiếp nhận trách nhiệm xử lý khi pager kêu, và làm gì nếu không ai phản hồi?**

> **Nguyên tắc cốt lõi:** Cảnh báo được gửi thành công không chứng minh sự cố đã có người phụ trách. **ACK chứng minh có người nhận trách nhiệm ban đầu, nhưng chưa chứng minh người đó đang xử lý hiệu quả hoặc hệ thống đã phục hồi.** Cần theo dõi cả quá trình tiếp nhận, hoạt động ứng phó, leo thang và bàn giao.

## 1. Vì sao ACK là bước vận hành quan trọng?

Một hệ thống monitoring có thể phát hiện lỗi chỉ sau vài chục giây, nhưng incident vẫn kéo dài nếu người nhận cảnh báo đang ngủ, tắt thông báo, đổi ca chưa cập nhật, không có quyền truy cập hoặc tin nhắn bị giữ trong hàng đợi. Việc quản lý ACK giúp:

1. Xác định **thời điểm có người nhận trách nhiệm** sau tín hiệu khẩn cấp.
2. Tạo **điểm chuyển giao** từ máy móc phát hiện sang con người đánh giá tác động và thực hiện runbook.
3. Kích hoạt **cơ chế leo thang tự động** nếu chưa có ACK trong thời gian cam kết.
4. Để lại bằng chứng ai được gọi, qua kênh nào, ai đã ACK, ai đã xử lý và lúc nào cần thêm người.
5. Phát hiện khoảng hở trong lịch trực, thông báo, quyền truy cập hoặc sức chịu tải của đội.

### 1.1. Các mốc khác nhau trong vòng đời một cảnh báo

| Mốc | Ý nghĩa | Có được xem là người đã nhận trách nhiệm? |
| --- | --- | --- |
| **Alert fired** | Monitoring tạo sự kiện cảnh báo | Chưa |
| **Routed** | Hệ thống chọn đội/lịch người nhận | Chưa |
| **Notification queued/sent** | Hệ thống gửi thông báo hoặc yêu cầu provider gửi | Chưa |
| **Delivered** | Provider xác nhận giao tới kênh/thiết bị theo khả năng báo cáo của nó | Chưa; người trực có thể không nhìn thấy |
| **Opened/read** | Có dấu hiệu ai đó xem thông báo, nếu công cụ hỗ trợ | Chưa; đọc không đồng nghĩa nhận trách nhiệm |
| **Acknowledged (ACK)** | Người đủ điều kiện xác nhận tiếp nhận công việc | **Có, ở mức tiếp nhận ban đầu** |
| **Engaged/responding** | Responder đang triage, ghi trạng thái, làm việc hoặc gọi hỗ trợ | Có bằng chứng ứng phó thực tế |
| **Mitigated** | Tác động chính được giảm theo tiêu chí | Chưa chắc khôi phục hoàn toàn |
| **Resolved/recovered** | Dịch vụ đạt tiêu chí khôi phục, incident đóng theo quy trình | Là kết quả xử lý, không phải ý nghĩa của ACK |

Không suy luận “delivered” = “read” hoặc “read” = “ACK”. Trong một số sản phẩm, nhấp ACK chỉ thay đổi trạng thái cảnh báo; trạng thái **incident**, **ticket**, **nhóm cảnh báo** và **cuộc gọi** có thể được quản lý riêng. Người trực cần hiểu chính xác nút ACK tác động lên **đối tượng nào** trong hệ thống đang sử dụng.

### 1.2. Thời gian đến ACK không phải thời gian đến khôi phục

Các khái niệm:

- **Time to detect (TTD):** từ lúc lỗi xuất hiện đến khi được hệ thống hoặc người dùng phát hiện.
- **Time to notify:** từ lúc alert phát sinh đến khi có thông báo đầu tiên được phát qua paging.
- **Time to acknowledge (TTA):** từ mốc phát page được chính sách chọn làm điểm bắt đầu đến ACK hợp lệ đầu tiên.
- **Time to engage:** từ mốc phát page đến khi có bằng chứng responder bắt đầu xử lý.
- **Time to mitigate/recover:** khoảng thời gian đến giảm ảnh hưởng hoặc xác nhận khôi phục; phạm vi và định nghĩa phải ghi rõ.

Một TTA thấp có thể tốt, nhưng nếu người trực thường ACK rồi mất liên lạc thì năng lực ứng phó vẫn yếu. Một số tổ chức gọi các chỉ số này bằng tên khác; cần **định nghĩa mốc đo nhất quán** để tránh so sánh sai.

## 2. Trách nhiệm của primary, backup và Incident Commander

| Vai trò | Trách nhiệm khi có cảnh báo | Khi nào phải chuyển/huy động hỗ trợ |
| --- | --- | --- |
| **Primary on-call** | Nhận page đầu tiên, ACK, đánh giá tác động, kiểm tra runbook, quyết định bước xử lý ban đầu | Không thể ACK, không đủ quyền/chuyên môn, tác động tăng, mệt/không còn khả năng theo dõi |
| **Backup on-call** | Sẵn sàng nhận escalation, thay primary khi primary không phản hồi, hỗ trợ khi có incident đồng thời | Cần bàn giao rõ người chịu trách nhiệm hoặc gọi thêm SME |
| **Incident Commander (IC)** | Khi incident được tuyên bố, điều phối mục tiêu, phân vai, quyết định nhịp cập nhật và huy động nguồn lực | Kích hoạt khi mức tác động/độ phức tạp đáp ứng chính sách, không phụ thuộc chờ hết timer no-ACK |
| **SME/đội phụ thuộc** | Xử lý thành phần chuyên sâu được phân công | Được gọi khi responder cần kiến thức, dữ liệu hoặc quyền của đội đó |
| **Đầu mối escalation cuối** | Bảo đảm có tuyến tiếp nhận khi cả primary và backup không đáp ứng | Huy động người thích hợp, chuyển sang kênh khẩn cấp dự phòng, xác nhận ownership |
| **Phụ trách truyền thông** | Truyền đạt tác động, hành động và nhịp cập nhật tới stakeholder theo chính sách | Bắt đầu khi incident yêu cầu thông báo; không chờ tìm xong nguyên nhân |

**Một người nhấp ACK không tự động trở thành IC.** Nếu lỗi ảnh hưởng nhiều đội, primary cần phối hợp với IC; người đang xử lý kỹ thuật không nhất thiết vừa trực tiếp sửa lỗi vừa điều phối mọi thông báo.

Người trực chỉ nhận ACK cho **dịch vụ và phạm vi mình có khả năng tiếp nhận**. Nếu page bị chuyển sai đội, người nhận phải kích hoạt quy trình chuyển giao/fallback có xác nhận, không “ACK cho biến mất cảnh báo” rồi bỏ đó.

## 3. Quy trình ACK chuẩn của người trực

### 3.1. Trước ca

Người trực cần xác minh:

- Đang có tên ở lịch **primary hoặc backup đúng khung giờ**, xem các override/thay ca đã có hiệu lực.
- Pager/điện thoại/ứng dụng push có thể nhận thông báo; mức âm thanh, mạng và nguồn điện phù hợp chính sách.
- Đường nhận page và đường **ACK hợp lệ** trên thiết bị/tài khoản đã được thử.
- Có quyền mở dashboard, log, trace, runbook, incident bridge và kênh escalation.
- Biết **ngưỡng ACK, tuyến backup, tuyến cuối** áp dụng cho severity và dịch vụ của ca.
- Biết fallback nếu thiết bị, mạng, MFA/VPN hoặc nền tảng paging không hoạt động.

Chỉ thấy tên mình trên lịch là chưa đủ. Cần kiểm tra thử có kiểm soát để xác định **notification thực sự tới được người trực**.

### 3.2. Khi page đến

Thao tác gợi ý:

1. **Nhận diện:** đọc dịch vụ, môi trường, severity ban đầu, timestamp, alert ID và liên kết runbook. Cảnh giác nếu có dấu hiệu sai owner hoặc cảnh báo giả mạo.
2. **ACK bằng định danh cá nhân** trong thời hạn được quy định, nếu bạn có thể nhận trách nhiệm và đáp ứng ca đó.
3. **Mở ngữ cảnh:** kiểm tra dashboard và SLI liên quan; xác định có ảnh hưởng khách hàng, dữ liệu hoặc an ninh không.
4. **Thông báo đã tiếp nhận khi cần:** trong kênh incident/đội, ghi bạn là responder, đang xem gì và dự kiến cập nhật lúc nào.
5. **Triage và phân cấp:** dùng tác động thực tế để quyết định xử lý alert thường hay tuyên bố incident.
6. **Bắt đầu runbook an toàn:** ưu tiên bước quan sát, sau đó giảm thiểu trong quyền hạn; gọi IC/backup/SME nếu vượt ngưỡng.
7. **Theo dõi đến khi bàn giao hoặc khôi phục:** ghi quyết định, tình trạng, chủ sở hữu hạng mục và điều kiện xác minh.

**ACK trước khi điều tra dài**, vì hệ thống escalation cần biết ai đã nhận trách nhiệm. Nhưng đừng ACK khi chắc chắn **không thể tham gia** chỉ để dừng timer: hãy báo không sẵn sàng hoặc kích hoạt chuyển cấp/nhờ backup theo cơ chế chính thức. Với tác động cực kỳ khẩn cấp, có thể đồng thời kích hoạt hỗ trợ ngay, không phải đợi hoàn thành đủ từng bước trên.

### 3.3. Thông điệp tiếp nhận mẫu

> **02:21 ICT – ACK Payment API production / Sev1 tạm thời.** Tôi là responder ban đầu, đang kiểm tra tỷ lệ thanh toán thành công và phạm vi region bị ảnh hưởng. Chưa xác định nguyên nhân. Đã gọi backup hỗ trợ kiểm tra dependency. Cập nhật tiếp lúc 02:30 hoặc ngay khi tác động thay đổi.

Nội dung mẫu cần phản ánh thông tin **đã xác minh**, ghi rõ điều chưa biết. Không hứa thời gian khôi phục hoặc công bố nguyên nhân khi chưa có bằng chứng. Thông tin khách hàng và dữ liệu nhạy cảm phải qua kênh phù hợp.

## 4. Thiết kế thời hạn ACK và escalation khi không có phản hồi

### 4.1. Xác định chính xác điểm bắt đầu timer

Một quy tắc mẫu nên nói rõ timer tính từ:

- Khi **page đầu tiên được gửi** từ hệ thống paging, hay
- Khi alert được tạo, nếu policy cam kết đo cả thời gian định tuyến, hay
- Mốc khác đã được thống nhất.

**Không được mơ hồ giữa thời điểm alert fired và notification sent.** Nếu routing đã chậm 10 phút, chỉ đo từ notification sent sẽ che mất phần chậm đó. Nên theo dõi cả tổng độ trễ từ alert đến ACK và thời gian ACK tính từ lúc page, với định nghĩa riêng.

Khi gửi lại cùng notification hoặc thiết bị retry, **không tự ý đặt lại đồng hồ escalation**, vì có thể khiến trang thái no-ACK kéo dài vô hạn.

### 4.2. Ví dụ policy no-ACK

Các thời hạn **T+5 và T+10 phút chỉ để minh họa**, không phải chuẩn cho mọi tổ chức. Tổ chức phải hiệu chỉnh theo tác động khách hàng, khả năng phản ứng và tải trực.

| Mốc từ page đầu tiên | Điều kiện | Hành động |
| --- | --- | --- |
| **T+0** | Alert đủ điều kiện page | Gọi primary theo lịch có hiệu lực |
| **T+5 phút** | Chưa có ACK hợp lệ | Gọi backup, lưu sự kiện escalation; có thể tiếp tục thông báo primary theo giới hạn chống spam |
| **T+10 phút** | Vẫn chưa có ACK hợp lệ từ người chịu trách nhiệm | Gọi tuyến escalation cuối bằng kênh được phê duyệt |
| **Ngay khi ACK** | Có người nhận trách nhiệm | Dừng **nhánh escalation chỉ vì không ACK** theo chính sách; tiếp tục triage |
| **Khi đã có ACK nhưng không xử lý được** | Thiếu quyền, thiếu chuyên môn, tác động vượt mức hoặc người ACK mất liên lạc | Kích hoạt **functional escalation/bàn giao**; không đợi timer no-ACK |
| **Khi incident nghiêm trọng được xác định** | Đạt tiêu chí mở incident | Gọi IC, huy động hỗ trợ và bắt đầu truyền thông theo quy trình |

### 4.3. Sơ đồ trạng thái

~~~mermaid
flowchart TD
    A["Alert đạt điều kiện page"] --> B["Page primary, bắt đầu đồng hồ"]
    B --> C{"ACK hợp lệ trước ngưỡng?"}
    C -- "Có" --> G["Ghi người nhận trách nhiệm"]
    C -- "Không" --> D["Page backup"]
    D --> E{"Có ACK hợp lệ trước ngưỡng kế tiếp?"}
    E -- "Có" --> G
    E -- "Không" --> F["Gọi tuyến cuối / fallback"]
    F --> G
    G --> H["Triage + ghi hoạt động ứng phó"]
    H --> I{"Đủ năng lực và đang tiếp tục ứng phó?"}
    I -- "Có" --> J["Giảm thiểu / kiểm tra khôi phục"]
    I -- "Không" --> K["Gọi hỗ trợ, bàn giao có xác nhận"]
    K --> J
    H --> L{"Đạt tiêu chí incident?"}
    L -- "Có" --> M["Kích hoạt IC / truyền thông / SME"]
    M --> J
    L -- "Không" --> J
~~~

Đây là sơ đồ **lý tưởng hóa**. Trong thực tế, trang thái “tuyến cuối” có thể vẫn chưa có ai ACK; hệ thống phải **tiếp tục retry, thông báo qua kênh độc lập và phát tín hiệu không có responder** cho đến khi có một điểm nhận trách nhiệm được xác nhận. Không được coi việc kích hoạt tuyến cuối là thành công chỉ vì đã gửi đi cuộc gọi.

### 4.4. Chọn ngưỡng và kênh theo mức độ

Thời hạn ACK phụ thuộc:

- **Severity/tác động:** chức năng trọng yếu mất khả năng sử dụng, nguy cơ dữ liệu hoặc an ninh cần phản ứng nhanh hơn lỗi nhỏ.
- **Thời gian dịch vụ cam kết hỗ trợ:** 24×7, giờ làm, ngoại lệ ngày lễ; ticket thường không cần timer đánh thức ngoài giờ.
- **Khả năng người trực:** số page, thời lượng ca, mức tải và tỷ lệ cảnh báo nhiễu.
- **Kênh liên lạc:** push, SMS, gọi điện; cần kiểm thử độ trễ và giới hạn thực của từng kênh.
- **Mức độ dự phòng:** backup có sẵn và đủ quyền, tuyến cuối hoạt động, có quy trình khi provider lỗi.

Không đặt ngưỡng ACK ngắn chỉ vì “nghe nghiêm khắc”. Ngưỡng không khả thi làm tăng page storm và có thể khuyến khích **ACK đối phó**. Nếu liên tục không đạt, xem lại hệ thống alert, lịch, staffing, khả năng nhận thông báo và quy trình.

## 5. Phân biệt các kiểu “không có phản hồi”

Không phản hồi có thể xảy ra ở nhiều tầng khác nhau. Mỗi tầng cần cách xử lý phù hợp.

| Tình huống | Dấu hiệu | Phản ứng cần có |
| --- | --- | --- |
| **Không gửi được page** | API lỗi, hàng đợi notification tích tụ, trả lỗi xác thực | Báo lỗi hệ thống paging; dùng tuyến dự phòng độc lập, ghi lại event |
| **Đã gửi nhưng không giao được** | Provider báo thất bại, số/thiết bị không hợp lệ | Thử kênh khác, page backup, sửa thông tin liên hệ sau sự cố |
| **Đã giao nhưng không ACK** | Có delivery event, quá hạn chưa có ACK | Tự động escalation đến backup/tuyến cuối; giữ đồng hồ gốc |
| **Không có người trên lịch** | Primary/backup rỗng hoặc không truy vấn được schedule | Fallback có người nhận; sửa coverage và lịch ngay |
| **ACK bởi người không đủ thẩm quyền** | Bot, người sai đội, tài khoản dùng chung hoặc người chỉ xem | Không coi là ACK hợp lệ cho ownership; kích hoạt người phù hợp |
| **ACK nhưng không có hoạt động** | Không phản hồi trong kênh, không thể xác minh đã triage | Liên hệ/kiểm tra hiện diện; huy động backup và bàn giao |
| **ACK rồi mất kết nối** | Responder biến mất khi incident đang chạy | IC/backup gọi lại; chỉ định người thay và cập nhật trạng thái |
| **ACK đến muộn** | Primary ACK sau khi backup đã nhận việc | Đồng bộ trách nhiệm, xác nhận một đầu mối hành động |
| **Hai người ACK gần đồng thời** | Race giữa primary và backup hoặc nhiều kênh | Điều phối một owner tiếp nhận; chia vai kỹ thuật khi cần |
| **Cảnh báo tự đóng trước ACK** | Metric phục hồi nhưng không ai kiểm tra | Áp dụng policy về auto-resolve, severity và xác minh tác động; không mặc nhiên bỏ qua incident nghiêm trọng |

**Không phản hồi của thiết bị** khác **không phản hồi của con người**. Đừng quy lỗi cá nhân khi thực chất quyền truy cập, thiết bị, mạng, routing hoặc hệ thống paging thất bại.

### 5.1. Một ACK hợp lệ cần điều kiện gì?

Policy nên nêu cụ thể:

- Người ACK thuộc nhóm chịu trách nhiệm hoặc được phân công tiếp nhận hợp lệ.
- ACK gắn với đúng alert/incident và định danh truy vết được.
- Thời điểm, kênh và nguồn thực hiện ACK được ghi lại.
- Người ACK có thể duy trì phản hồi hoặc đã kích hoạt chuyển giao có xác nhận.
- ACK của bot/automation (nếu được phép) có trạng thái riêng; không thay thế bằng chứng có người chịu trách nhiệm đối với cảnh báo cần con người.

Trong công cụ có **auto-ack**, cần kiểm tra xem hành vi đó có làm tắt escalation khi chưa có responder thật không. Chỉ dùng auto-ack khi chính sách đã chứng minh một cơ chế khác đảm bảo tiếp nhận.

## 6. Escalation phải duy trì trách nhiệm rõ ràng

### 6.1. No-ACK escalation và functional escalation

**No-ACK escalation:** Không ai đủ điều kiện xác nhận trong thời hạn, nên hệ thống tự gọi người khác.

**Functional escalation:** Đã có ACK nhưng việc xử lý cần chuyên gia, quyền production, thông tin phụ thuộc, nhân lực bổ sung hoặc sự chỉ huy incident.

Ví dụ Payment API tăng lỗi vì connection pool database: primary có thể ACK trong 30 giây, nhưng **phải chủ động gọi Data Platform** thay vì đợi T+5. Ngược lại, khi primary không ACK, hệ thống phải tự page backup **không phụ thuộc vào việc đồng nghiệp có nhớ nhắn tin hay không**.

### 6.2. Chuyển trách nhiệm có xác nhận

Khi backup tiếp nhận:

1. Backup ghi rõ đã ACK hoặc nhận trách nhiệm theo cơ chế hợp lệ.
2. Hệ thống/nhóm xác nhận **ai đang là owner của phản hồi ban đầu**.
3. Nếu primary xuất hiện muộn, primary nêu trạng thái sẵn sàng; hai người thỏa thuận ai xử lý, ai hỗ trợ, ai giao tiếp và ghi vào incident.
4. Nếu có IC, IC công bố phân công và điều phối thay đổi.
5. Trường hợp một người phải rời đi, họ bàn giao **triệu chứng, tác động, dữ liệu đã kiểm tra, thao tác đã thực hiện, rủi ro, bước tiếp theo và mốc cập nhật**; người nhận xác nhận.

**Đừng để hai người đều tin người kia đang xử lý.** Ngược lại cũng đừng để hai người đồng thời thay đổi một feature flag hay cấu hình mà không thống nhất.

### 6.3. ACK tại đúng phạm vi

Một số hệ thống gom nhiều alerts dưới một incident. ACK **một alert** có thể không ACK **cả nhóm**, và đóng **ticket** không có nghĩa đóng **incident**. Người trực cần biết:

- ID của đối tượng đang xử lý là alert, notification, incident hay ticket.
- ACK có làm dừng escalation cho những tín hiệu liên quan không.
- Khi severity tăng từ Sev2 lên Sev1, công cụ có tái page/huy động hỗ trợ đúng policy không.
- Khi xuất hiện một alert critical mới trong nhóm đã ACK, nó có bị che hay không.

Không xây giả định sản phẩm cụ thể khi viết quy trình chung. Diễn tập trên công cụ thực tế trước khi áp dụng.

## 7. Cấu hình minh họa: no-ACK, escalation và fallback

Ví dụ YAML **giả lập**, không phải cú pháp chạy được của PagerDuty, Alertmanager, Opsgenie hoặc nhà cung cấp nào khác.

~~~yaml
# PSEUDO-CONFIG cho mục đích học tập; không triển khai trực tiếp.
service: payment-api-production
time_zone: Asia/Ho_Chi_Minh

routing:
  on_critical_alert:
    owner_from: approved-service-catalog
    primary_from: core-payment-primary-schedule
    backup_from: core-payment-backup-schedule
    require_human_ack: true
    first_page: "T+0m"

ack_policy:
  ack_timer_starts_at: first_page_attempt
  no_ack_after_5m: page_backup
  no_ack_after_10m: notify_last_resort
  last_resort: incident-intake-oncall
  retry_notifications_do_not_reset_timer: true
  capture_ack_actor_and_timestamp: true
  auto_ack_as_human_response: false

engagement_policy:
  for_confirmed_sev1:
    start_incident_command: on_declaration
    request_initial_status_update: true
  if_responder_unavailable_after_ack:
    require_handover_to_backup_or_ic: true

fallback:
  if_paging_provider_unavailable:
    use: approved-independent-emergency-call-tree
    record_manual_ack: true

audit:
  record_alert_and_policy_versions: true
  record_schedule_resolution: true
  record_delivery_ack_escalation_events: true
  link_incident_and_handover: true
~~~

Các điểm cần làm rõ khi chuyển sang công cụ thật:

- “T+0” là thời điểm nào được ghi bền vững? Timer bắt đầu từ attempt đầu tiên hay khi provider xác nhận?
- Nếu hết hạn đúng lúc ACK xuất hiện, **hệ thống xử lý race condition** bằng cách nào?
- ACK từ điện thoại có cập nhật ngay trạng thái trung tâm hay có độ trễ/khả năng gửi lại?
- Ngưỡng no-ACK theo alert, notification hay incident? Khi gom nhóm, escalation có được reset không?
- Có cơ chế phát hiện người nhận **không còn theo dõi** sau khi đã ACK?
- Khi provider paging hỏng, ai chủ động chạy fallback và kiểm chứng đường dự phòng hoạt động?

## 8. Thiết kế xử lý ACK đến muộn và xử lý trùng

### 8.1. Race condition ở mốc leo thang

Giả sử ngưỡng gọi backup là **T+5 phút**. Primary nhấn ACK gần đúng T+5, nhưng ACK tới server chậm do mạng. Backup vừa được page.

Kết quả an toàn là:

1. Hệ thống lưu **timestamp sự kiện** và trạng thái chuyển cấp thực tế.
2. Không xóa dấu vết page backup đã xảy ra.
3. Cả primary và backup nhìn thấy cùng alert/incident hoặc liên kết thống nhất.
4. Người nhận thực sự xác nhận ai nắm trách nhiệm; nếu incident nghiêm trọng, IC phân vai.
5. Những retry sau được xử lý **idempotent**, không vô ý tạo nhiều nhiệm vụ không liên quan.

Không yêu cầu công cụ phải “hoàn tác cuộc gọi đã gửi” khi ACK đến muộn. Điều quan trọng là tránh mất ownership và thao tác xung đột.

### 8.2. Chống spam mà vẫn không làm mất cảnh báo

- **Dedup:** mỗi alert có ID/fingerprint đủ ổn định để tránh tạo page lặp không cần thiết.
- **Grouping:** nhiều cảnh báo liên quan có thể chia sẻ bối cảnh, nhưng vẫn nêu rõ sự kiện critical mới.
- **Throttling:** giới hạn kênh retry hợp lý, tránh cuộc gọi vô hạn khiến người trực không thể làm việc.
- **Inhibition/silence:** chỉ áp dụng khi có phạm vi, chủ sở hữu, thời hạn và kiểm tra không chặn tín hiệu khẩn cấp.
- **Re-notification:** nếu cùng sự cố kéo dài, có thể nhắc cập nhật theo policy; không đồng nghĩa reset trạng thái ACK hoặc severity.

Nếu alert tự kết thúc trước khi ai ACK, runbook phải nói rõ khi nào được đóng tự động, khi nào phải **đánh giá ảnh hưởng trong khoảng gián đoạn**; đặc biệt với giao dịch, dữ liệu và an ninh, hệ thống khỏe lại không chứng minh đã không có thiệt hại.

## 9. Nếu không thể liên hệ cả primary lẫn backup

Khi hai tuyến đầu không phản hồi, đây là **sự cố về năng lực ứng phó** bên cạnh sự cố kỹ thuật đang được báo.

### 9.1. Quy trình xử lý

1. Hệ thống kích hoạt **tuyến escalation cuối** có người chịu trách nhiệm và thời hạn xác nhận.
2. Nếu nền tảng paging còn hoạt động, thử các kênh được phép như cuộc gọi thoại/SMS/push khác nhau, tránh retry vô hạn thiếu kiểm soát.
3. Nếu nền tảng paging có vấn đề, dùng **đường liên hệ dự phòng đủ độc lập**, ví dụ danh bạ khẩn cấp/call tree được bảo vệ và một kênh liên lạc khác.
4. Người được huy động **xác nhận đã tiếp nhận**, đánh giá ngay tác động và mở incident khi đạt tiêu chí.
5. Chỉ định primary/backup tạm thời mới trên lịch chính thức hoặc ghi rõ người tiếp nhận khẩn cấp theo quy trình.
6. Ghi nhận mọi lần gọi, trạng thái, người đáp ứng và thời gian; khôi phục routing/lịch sai sau khi tình hình ổn định.
7. Đưa khoảng trống vào postmortem không đổ lỗi để sửa việc xếp ca, liên hệ, công cụ và kiểm thử.

Tuyến cuối chỉ là **một bước tiếp tục leo thang**, không phải trạng thái “đã có người nhận” nếu vẫn chưa có ACK. Hệ thống phải phát hiện và thông báo mức **unowned critical alert** cho đến khi xác nhận người chịu trách nhiệm thực sự.

### 9.2. Khi nền tảng paging gặp lỗi

Cần mô phỏng ít nhất:

- Nguồn alert hoạt động nhưng **API paging trả lỗi**.
- Router nhận alert nhưng **queue gửi notification bị ùn**.
- Provider thông báo trả thành công nhưng thiết bị không nhận; kênh dự phòng vẫn hoạt động.
- SSO/MFA bị gián đoạn, người trực **không ACK trên app được** nhưng vẫn liên hệ qua kênh thay thế.
- Lịch trực không truy vấn được khi đổi ca hoặc mất kết nối.

Phương án fallback nên ghi **ai phát hiện, ai kích hoạt, liên hệ qua đâu, ai xác nhận và cách ghi lại khi hệ thống chính phục hồi**. Không để thông tin cá nhân, token hoặc danh bạ khẩn cấp nhạy cảm trong tài liệu công khai; liên kết đến kho có phân quyền.

## 10. ACK nhưng không còn phản hồi: ranh giới của automation

Timer no-ACK giải quyết **thiếu xác nhận ban đầu**, nhưng không tự bảo đảm responder đang xử lý. Một người có thể ACK khi đang di chuyển, thiếu VPN hoặc sau đó bị mất mạng.

### 10.1. Tín hiệu cần theo dõi

- Responder đã ACK nhưng không vào kênh incident hay cập nhật được tình trạng như đã cam kết.
- Nhiều lần liên hệ không được hoặc responder thông báo không còn khả năng xử lý.
- Không có hoạt động trên bảng điều phối dù tác động còn gia tăng; đây là **tín hiệu cần xác minh**, không phải bằng chứng cá nhân vô trách nhiệm.
- Bản thân runbook hoặc quyền production ngăn bước giảm thiểu.
- Có nhiều incident đồng thời, primary cần hỗ trợ phân phối nguồn lực.

### 10.2. Quy trình chủ động

1. Tìm cách liên hệ responder đang được gắn ownership.
2. Hỏi rõ trạng thái: “Đã nhận? Đang xử lý bước nào? Có cần hỗ trợ? Ai cập nhật tiếp?”.
3. Nếu không liên hệ được hoặc không đủ khả năng tiếp tục, **gọi backup/IC** và chỉ định trách nhiệm mới.
4. Ghi việc chuyển giao, điều đã làm, rủi ro và trạng thái chưa xác minh.
5. Nếu incident diễn ra, duy trì nhịp truyền thông và các hoạt động giảm thiểu theo phân công.

Không nên ép nhân viên “luôn ACK rồi tự xoay xở”. **Biết báo không sẵn sàng và chuyển cấp sớm** là một phần của năng lực trực.

## 11. Tình huống thực hành: primary không ACK lúc nửa đêm

**Bối cảnh minh họa:** Payment API production có tỷ lệ giao dịch thành công giảm mạnh. Theo lịch, **An là primary**, **Chi là backup**, một người khác được phân công làm đầu mối escalation cuối. Đội có chính sách giả định: page primary T+0; backup T+5; tuyến cuối T+10.

| Giờ ICT | Diễn biến | Quyết định và trách nhiệm |
| --- | --- | --- |
| **02:14** | Monitoring phát alert Sev1 đủ điều kiện page, hệ thống gọi An | Bắt đầu đồng hồ no-ACK và ghi event |
| **02:19** | Chưa có ACK từ An | Tự page Chi, ghi escalation; không phụ thuộc thao tác thủ công |
| **02:21** | Chi ACK, bắt đầu xem SLI/giao dịch | Chi là responder ban đầu; dừng nhánh escalation no-ACK theo policy |
| **02:23** | Chi xác nhận giao dịch thất bại diện rộng | Mở/tuyên bố incident theo quyền hạn, gọi IC |
| **02:25** | IC tham gia; Chi gọi chuyên gia tích hợp thanh toán | IC điều phối, responder điều tra và giảm thiểu |
| **02:38** | Biện pháp giảm thiểu đã duyệt giúp tỷ lệ thành công tăng | Theo dõi điều kiện rollback, kiểm tra dữ liệu và backlog |
| **02:52** | Các SLI, giao dịch thử và hàng đợi đạt tiêu chí khôi phục giả định | IC xác nhận mốc khôi phục, giao việc còn mở và lên kế hoạch postmortem |

**Điểm cần phân tích:** routing có đến đúng primary/backup không? Thời hạn được đo từ đúng mốc chưa? Khi Chi ACK, hệ thống có dừng **nhánh no-ACK** chính xác không? Incident Command có được kích hoạt theo tác động không? Có kiểm tra hồi phục nghiệp vụ hay chỉ nhìn một biểu đồ?

### 11.1. Nhánh thay thế: không ai ACK

Nếu Chi cũng không ACK trước **02:24** (T+10 từ 02:14), công cụ phải gọi tuyến cuối theo policy. Người ở tuyến cuối chỉ được xem là đã tiếp nhận khi **xác nhận rõ** và biết ai chịu trách nhiệm kỹ thuật/điều phối. Nếu vẫn không được, chạy fallback khẩn cấp có giám sát, ghi tình trạng **chưa có responder** và tiếp tục huy động. “Đã page tuyến cuối” không phải là điểm kết thúc xử lý.

### 11.2. Nhánh thay thế: An ACK muộn

Giả sử An phản hồi lúc **02:22**, sau khi Chi đã ACK lúc 02:21. Cả hai cần xác nhận người điều phối hiện tại: Chi có thể tiếp tục triage; An hỗ trợ xác minh deployment. Nếu Sev1 đã được tuyên bố, IC phân vai rõ để tránh thay đổi production trùng nhau. Nhật ký giữ cả hai mốc ACK/escalation để đánh giá chất lượng lịch và thông báo.

### 11.3. Nhánh thay thế: Chi ACK rồi mất mạng

Nếu Chi ACK nhưng sau đó mất kết nối và không còn có thể tiếp tục, người điều phối phải dùng kênh khác để liên hệ, đưa An hoặc responder khác vào xử lý theo khả năng thực tế, và ghi bàn giao. **Timer no-ACK đơn thuần không thể tự xử lý tình huống này**.

Các tên, thời điểm và ngưỡng trong ví dụ đều giả định, cần điều chỉnh cho dịch vụ thật.

## 12. Đo lường và cải tiến chất lượng ACK

Đo lường phải phân biệt **nhanh xác nhận** với **có người ứng phó thực sự**. Nên xem theo dịch vụ, severity, ca ngày/đêm, người trực, ngày nghỉ và thay đổi cấu hình, đồng thời bảo vệ dữ liệu nhạy cảm.

| Chỉ số | Cách diễn giải | Điều nên điều tra khi xấu |
| --- | --- | --- |
| **Median/P95 TTA** | Thời gian từ mốc page được định nghĩa đến ACK hợp lệ đầu tiên | Gửi chậm, lịch sai, tải pager, kênh thông báo |
| **Từ alert đến ACK** | Tổng độ trễ từ khi giám sát tạo alert đến người nhận trách nhiệm | Detect/routing/queue chậm, không chỉ con người |
| **ACK within target** | Tỷ lệ page được ACK trong thời hạn áp dụng theo severity | Mục tiêu không khả thi, thiếu backup, thiết bị lỗi |
| **No-ACK escalation rate** | Tỷ lệ page phải gọi backup/tuyến cuối do thiếu ACK | Coverage, liên hệ, quá tải, nhiễu |
| **Unowned critical alerts** | Số và thời gian alert nghiêm trọng không có ACK/owner hợp lệ | Routing sai, tool failure, fallback không hoạt động |
| **ACK-to-engage latency** | Thời gian từ ACK đến cập nhật/hoạt động ứng phó đầu tiên theo định nghĩa | ACK đối phó, thiếu quyền, thiếu runbook |
| **Late/duplicate ACK rate** | Tỷ lệ sự kiện nhiều ACK, ACK sau khi backup đã nhận | Chậm đồng bộ, timer, hành vi race, phối hợp chưa rõ |
| **Coverage health** | Tỷ lệ thời gian cam kết có primary và backup hợp lệ | Lịch trống, hoán đổi ca chưa cập nhật |
| **Non-actionable page rate** | Page không dẫn tới quyết định/hành động hữu ích | Ngưỡng cảnh báo, dedup, gắn severity |
| **Fallback exercise success** | Tỷ lệ lần kiểm thử kênh dự phòng đạt điều kiện xác nhận | Danh bạ quá hạn, chưa diễn tập, công cụ phụ thuộc chung |

### 12.1. Công thức tham khảo

~~~text
TTA (giây) = thời điểm ACK hợp lệ đầu tiên
             - thời điểm bắt đầu đồng hồ page theo policy

ACK within target (%) =
  Số page cần ACK có ACK hợp lệ trong thời hạn được cam kết
  --------------------------------------------------------- x 100
           Tổng số page thuộc phạm vi đo
~~~

Quy định trước cách xử lý **alert trùng, auto-resolve, giờ hỗ trợ, escalation giữa nhiều người, ACK của bot và missing timestamps**. Khi tính P95, không loại bỏ các alert không ai ACK mà không giải thích, vì điều đó có thể khiến kết quả đẹp giả tạo. Có thể báo cáo riêng tỷ lệ **no-ACK** và thời gian chưa có owner.

Đừng dùng một con số TTA để đánh giá cá nhân độc lập. Phân tích hệ thống gồm routing, lịch trực, nghỉ ngơi, tải cảnh báo, công cụ và quyền truy cập. Postmortem không đổ lỗi nên tìm cách **giảm cảnh báo nhiễu, cải thiện delivery/fallback và khắc phục khoảng hở phản hồi**.

## 13. Diễn tập ACK và no-response trước khi đưa vào vận hành

### 13.1. Lập kế hoạch kiểm thử

Hai lớp thử nghiệm nên được tách bạch:

- **Mô phỏng logic:** sử dụng thời gian giả, alert mẫu và lịch giả để xác nhận timer, routing, retry, race condition và escalation; không tạo page thật.
- **Thử end-to-end có kiểm soát:** tạo alert thử có đánh dấu, gửi qua tích hợp thật đến người đã đồng ý tham gia; kiểm tra notification, ACK, backup, tuyến cuối và cách ghi log.

Không dùng sự cố production giả lập gây ảnh hưởng khách hàng để kiểm thử nếu chưa được phê duyệt. Một số công cụ có test notification, sandbox hoặc chính sách diễn tập riêng.

### 13.2. Ma trận kiểm thử

| ID | Tình huống | Điều kiện đạt |
| --- | --- | --- |
| **A01** | Page tới đúng primary đang trực | Người đúng nhận và ACK; log đầy đủ |
| **A02** | Primary không ACK hết hạn | Backup được page đúng thời điểm |
| **A03** | Primary và backup đều không ACK | Tuyến cuối được kích hoạt và có bằng chứng tiếp nhận hoặc tình trạng chưa có owner |
| **A04** | Primary ACK trước hạn | Không phát escalation no-ACK không cần thiết |
| **A05** | Primary ACK sát deadline, backup đã được page | Có lịch sử đầy đủ, ownership không mơ hồ |
| **A06** | Primary ACK rồi không thể tiếp tục | Gọi backup/IC, bàn giao có xác nhận |
| **A07** | Hai người ACK gần đồng thời | Một chủ sở hữu phản hồi ban đầu được công bố; không thao tác xung đột |
| **A08** | Alert bị gửi lại nhiều lần | Timer không bị reset vô hạn; dedup/idempotency đúng |
| **A09** | Sev1 được nâng từ Sev2 đã ACK | Quy tắc tái huy động đúng policy, không bị che bởi ACK cũ |
| **A10** | Alert tự trở về bình thường trước ACK | Policy về auto-resolve và xác minh hậu quả được áp dụng |
| **A11** | Thay ca/override đúng mốc | Page đến người mới có hiệu lực |
| **A12** | Hệ thống paging/API không hoạt động | Kênh fallback độc lập được kích hoạt và người thật xác nhận |
| **A13** | Pager/SSO/MFA người trực lỗi | Người trực sử dụng được tuyến liên hệ/bàn giao hợp lệ |
| **A14** | Sai owner hoặc người nhận thiếu quyền | Escalation và chuyển giao có xác nhận; sửa metadata/quyền |
| **A15** | Nhiều incident đồng thời | Backup/hỗ trợ được huy động, có IC khi cần và trách nhiệm rõ |

### 13.3. Bằng chứng của một bài test đạt

Ghi tối thiểu alert ID, nguồn, severity, giờ có timezone, policy version, lịch và người nhận, các sự kiện gửi/delivered/ACK/escalated, người xác nhận, hành động sau ACK và kết quả kênh dự phòng. Với test không đạt, có ticket sửa, người chịu trách nhiệm và kết quả test lại.

Điều cần chứng minh không chỉ là **nút ACK có hoạt động**, mà còn **không ACK thì quy trình vẫn tìm được người chịu trách nhiệm** và khi đã ACK nhưng không xử lý được vẫn chuyển giao an toàn.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Biện pháp phòng tránh |
| --- | --- | --- |
| Xem “notification sent” là đã xử lý | Không ai thật sự tiếp nhận | Yêu cầu ACK hợp lệ, theo dõi unowned critical |
| Nhấp ACK để tắt tiếng rồi bỏ đó | Dừng no-ACK escalation nhưng incident không được điều tra | Làm rõ ownership, kiểm tra trạng thái ứng phó, gọi hỗ trợ |
| Reset timer mỗi lần retry | Không bao giờ tới backup | Giữ mốc page đầu tiên và dùng retry idempotent |
| Gắn cứng một cá nhân vào rule | Sai người sau đổi ca/nghỉ phép | Phân giải theo lịch hiện hành |
| Backup trùng primary hoặc không đủ quyền | Escalation không tạo năng lực bổ sung | Kiểm tra coverage, trình độ và quyền trước ca |
| Không định nghĩa tuyến cuối | Hai người không ACK khiến cảnh báo bị bỏ quên | Có fallback vận hành, kiểm thử và người chịu trách nhiệm |
| ACK đến muộn làm hai người xử lý xung đột | Thao tác trùng, gây rủi ro production | Ghi mốc, đồng bộ trách nhiệm và phân vai với IC |
| Tin rằng ACK đồng nghĩa khôi phục | Đóng incident khi người dùng vẫn lỗi | Kiểm tra SLI, giao dịch end-to-end, dữ liệu và backlog |
| Mọi alert đều page 24×7 | Người trực kiệt sức, dễ bỏ lỡ Sev1 | Phân cấp tác động, giảm nhiễu, ticket cho việc không khẩn cấp |
| Dùng chỉ số ACK để quy trách nhiệm một người | Che lỗi công cụ, lịch, staffing hoặc alert rule | Phân tích xu hướng và hậu sự cố không đổ lỗi |

## 15. Bài tập tình huống và gợi ý giải

**Giả định:** dịch vụ Checkout API được hỗ trợ production Sev1 24×7. Lịch hiện hành có Lan primary, Minh backup. Quy tắc minh họa: backup ở T+5 phút, tuyến cuối ở T+10 phút. Alert phát page đầu lúc **08:40 ICT**.

### Tình huống A: Lan không ACK, Minh ACK lúc 08:46

- **08:45:** backup Minh được page vì chưa có ACK.
- **08:46:** Minh ACK, trở thành responder ban đầu và ghi trạng thái triage.
- Hệ thống dừng **no-ACK escalation** theo policy; nếu tác động Sev1 đã xác minh, Minh **gọi IC ngay**.
- Khi Lan có mặt sau đó, vai trò được thỏa thuận và ghi nhận, tránh thay đổi production song song.

### Tình huống B: Lan ACK lúc 08:42 nhưng mất VPN

- No-ACK timer không còn là lý do chuyển cấp tự động nếu ACK hợp lệ đã được ghi.
- Lan thông báo **không đủ khả năng truy cập để xử lý**, gọi Minh hoặc người có quyền theo **functional escalation** và bàn giao.
- Cập nhật incident ai chịu trách nhiệm, điều đã biết và mốc tiếp theo.
- Sau sự cố kiểm tra phương án dự phòng VPN/MFA và diễn tập trước ca.

### Tình huống C: Không ai ACK trước 08:50

- Hệ thống gọi tuyến cuối theo timer, phát trạng thái chưa có responder và kích hoạt đường fallback nếu cần.
- Chỉ khi có người đủ điều kiện **xác nhận tiếp nhận** mới có ownership thực.
- Đánh giá ngay tác động, mở incident khi đủ ngưỡng, bảo đảm truyền thông theo vai trò.
- Sau sự cố xem log gửi, trạng thái thiết bị, lịch, độ trễ provider và khả năng dự phòng.

### Tình huống D: Có ACK lúc 08:42 nhưng đến 08:55 không có cập nhật

- Không tự kết luận người trực đang làm việc hoặc đã bỏ việc.
- Dùng kênh được phê duyệt để **kiểm tra hiện diện và tình trạng**.
- Nếu không liên hệ được hoặc tác động tăng, huy động Minh/IC và **tái phân công trách nhiệm có xác nhận**.
- Ghi timeline, đánh giá liệu runbook yêu cầu nhịp cập nhật rõ hơn hoặc công cụ cần tín hiệu “engaged”.

### Câu hỏi tự kiểm tra

1. Tại sao không thể coi “delivered” là ACK?
2. Timer no-ACK phải xử lý thế nào nếu notification được gửi lại ba lần?
3. Đã ACK nhưng thiếu quyền production có cần đợi timer gọi backup?
4. Khi primary và backup cùng ACK, ai được phép thực hiện bước giảm thiểu?
5. Nếu cả ba tuyến escalation đều không nhận, đâu là trạng thái thực của alert nghiêm trọng?
6. Những tiêu chí nào cho biết dịch vụ đã khôi phục, độc lập với mốc ACK?

**Gợi ý trọng tâm:** ACK đánh dấu **nhận trách nhiệm ban đầu**; xử lý và khôi phục là những trạng thái khác. Khi thiếu phản hồi, dùng **escalation và fallback có người xác nhận**. Khi đã ACK nhưng thiếu khả năng xử lý, dùng **functional escalation** và bàn giao rõ; IC điều phối khi incident cần đa đội.

## 16. Checklist vận hành ACK và no-response

### Trước khi nhận ca

- [ ] Lịch primary/backup có hiệu lực, khác người, đủ quyền và không có khoảng hở.
- [ ] Pager, điện thoại, notification, SSO/MFA, liên hệ dự phòng đã được thử.
- [ ] Biết timer bắt đầu khi nào, thời hạn ACK và tuyến escalation của severity đang hỗ trợ.
- [ ] Truy cập được runbook, dashboard, incident bridge và danh bạ khẩn cấp có phân quyền.

### Khi nhận cảnh báo

- [ ] Xác minh dịch vụ, môi trường, severity, alert ID và owner.
- [ ] ACK hợp lệ khi có thể tiếp nhận; nếu không sẵn sàng thì kích hoạt chuyển cấp ngay.
- [ ] Triage tác động khách hàng, dữ liệu và an ninh; nêu rõ điều chưa chắc chắn.
- [ ] Sử dụng runbook, ghi nhật ký và gọi IC/SME/backup khi vượt ngưỡng.
- [ ] Duy trì cập nhật, theo dõi đến khi khôi phục hoặc bàn giao có xác nhận.

### Khi không có phản hồi

- [ ] Hệ thống có auto-escalation sang backup và tuyến cuối, không reset timer vì retry.
- [ ] Có người chịu trách nhiệm cả khi primary và backup không ACK.
- [ ] Kênh fallback xử lý được lỗi provider, lịch trực và thiết bị; có audit.
- [ ] ACK muộn/ACK đồng thời không tạo ownership mơ hồ hoặc thao tác xung đột.
- [ ] Có quy trình kiểm tra và chuyển giao khi ACK rồi mất liên lạc.
- [ ] Alert critical không bị bỏ qua chỉ vì auto-resolve, silence hoặc gộp nhóm sai.

### Sau ca và sau incident

- [ ] Mọi incident/ticket còn mở có người nhận bàn giao và mốc cập nhật tiếp.
- [ ] Có số liệu TTA, no-ACK escalation, unowned critical và độ phủ lịch.
- [ ] Rà soát lỗi giao thông báo, các page không hành động được và mức tải trực.
- [ ] Cập nhật policy, lịch, runbook và diễn tập; phân tích postmortem không đổ lỗi.

## Tổng kết

Một quy trình ACK đáng tin cậy kết nối cảnh báo kỹ thuật với **con người có trách nhiệm và năng lực ứng phó**. Cần phân biệt **phát hiện → gửi/nhận thông báo → ACK → thực sự xử lý → giảm thiểu → xác minh khôi phục**; từng mốc có mục đích và bằng chứng riêng.

Khi không có ACK, hệ thống phải **tự leo thang qua lịch backup, tuyến cuối và fallback hoạt động được**, đồng thời duy trì dấu vết và trách nhiệm rõ ràng. Khi đã ACK nhưng người nhận không còn khả năng xử lý, phải **huy động hỗ trợ và bàn giao có xác nhận**. Từ các số liệu, diễn tập và postmortem không đổ lỗi, đội có thể cải thiện cảnh báo, lịch trực, runbook, Incident Command và truyền thông để rút ngắn thời gian từ phát hiện đến khôi phục an toàn.
