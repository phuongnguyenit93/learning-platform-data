# Thiết kế kênh dự phòng độc lập cho cảnh báo khẩn cấp

Một cảnh báo khẩn cấp chỉ có giá trị khi người có trách nhiệm thực sự nhận được và có thể phản ứng. Nếu hệ thống chỉ gửi page qua một ứng dụng trên điện thoại, sự cố của nhà cung cấp push, kết nối Internet, thiết bị hoặc chính tài khoản đăng nhập có thể khiến cảnh báo quan trọng không đến được người trực. Kênh dự phòng cần tiếp tục hoạt động khi một phần của đường truyền chính bị lỗi.

Thiết kế dự phòng không đơn giản là gửi cùng một tin qua nhiều ứng dụng. Hai kênh có thể cùng phụ thuộc một nhà cung cấp, một mạng di động, một thiết bị hoặc một dịch vụ xác thực. Khi thành phần dùng chung gặp sự cố, cả hai cùng mất tác dụng. Cần xác định các failure domain, chọn kênh thay thế độc lập ở những điểm quan trọng, quy định cách xác nhận đã nhận và chuyển cấp khi không có phản hồi.

Sau bài học này, bạn có thể:

- Phân biệt kênh chính, kênh dự phòng và kênh thông tin không khẩn cấp.
- Phân tích các failure domain chung giữa ứng dụng push, SMS, voice call, email và chat.
- Thiết kế fan-out song song hoặc escalation tuần tự theo mức độ khẩn cấp.
- Xác định acknowledgement, timeout, retry và người nhận dự phòng.
- Phân chia trách nhiệm giữa alert manager, paging service và lịch trực.
- Kiểm tra sức khỏe đường truyền, diễn tập mất kênh chính và đánh giá khả năng nhận cảnh báo.

## 1. Kênh dự phòng độc lập giải quyết vấn đề gì?

Một cảnh báo page có thể đi qua nhiều bước trước khi tới người trực:

~~~mermaid
flowchart LR
    A["Alert rule"] --> B["Alertmanager"]
    B --> C["Paging service"]
    C --> D["Kênh chính: push"]
    C --> E["Kênh dự phòng: voice hoặc SMS"]
    D --> F["Người trực"]
    E --> F
    F --> G["Acknowledgement"]
    G --> C
    C --> H["Escalation nếu quá hạn"]
~~~

Đường truyền có thể hỏng ở nhiều vị trí:

- Alert rule không được đánh giá hoặc Prometheus không gửi alert.
- Alertmanager không hoạt động hoặc không thể gọi receiver.
- Paging service không nhận webhook hoặc xử lý queue bị chậm.
- Nhà cung cấp push gặp sự cố hoặc token thiết bị hết hạn.
- Điện thoại mất Internet, hết pin, tắt thông báo hoặc đang ở chế độ không làm phiền.
- Mạng di động hoặc nhà cung cấp SMS/voice không khả dụng.
- Người trực không nhìn thấy, không nghe thấy hoặc không xác nhận cảnh báo.
- Lịch trực hoặc danh sách liên hệ đã lỗi thời.

Kênh dự phòng nhằm giữ khả năng tiếp cận người trực khi một đường truyền không hoạt động. Nó không sửa lỗi của alert rule, không thay thế runbook và cũng không bảo đảm con người sẽ phản ứng nếu không có acknowledgement và escalation rõ ràng.

### Phân biệt các loại kênh

| Loại kênh | Ví dụ | Mục đích phù hợp |
|---|---|---|
| Kênh paging chính | Push notification trong ứng dụng trực. | Đánh thức người trực, hiển thị nội dung và nút xác nhận. |
| Kênh paging dự phòng | Voice call tự động, SMS hoặc thiết bị paging độc lập. | Tiếp cận người trực khi kênh chính không giao được hoặc không có acknowledgement. |
| Kênh cộng tác | Chat nhóm hoặc email. | Chia sẻ ngữ cảnh, cập nhật và phối hợp; thường không đủ tin cậy để làm đường page duy nhất. |
| Kênh quan sát | Dashboard, status page nội bộ hoặc báo cáo. | Theo dõi tình hình; không thay thế cơ chế đánh thức người trực. |
| Kênh khẩn cấp ngoài băng | Điện thoại trực chuyên dụng, số liên hệ độc lập hoặc quy trình gọi thủ công. | Dùng khi hệ thống paging hoặc hạ tầng liên lạc chính gặp sự cố diện rộng. |

SMS, voice call, email và push có độ tin cậy khác nhau tùy nhà cung cấp, khu vực, thiết bị và cấu hình. Không có kênh nào mặc định luôn hoạt động. Hãy kiểm tra thực tế trong môi trường của tổ chức và theo vùng địa lý mà đội trực làm việc.

## 2. Độc lập nghĩa là khác failure domain

Hai kênh chỉ tạo dự phòng có ý nghĩa khi không cùng phụ thuộc vào một thành phần có thể làm cả hai thất bại.

Ví dụ, push notification và email có thể trông như hai kênh khác nhau nhưng cùng phụ thuộc:

- Cùng điện thoại và cùng kết nối Internet.
- Cùng tài khoản identity provider đang bị khóa hoặc không thể đăng nhập.
- Cùng nền tảng SaaS hoặc cùng vùng dịch vụ.
- Cùng gateway outbound từ mạng doanh nghiệp.
- Cùng hệ thống quản lý danh bạ hoặc lịch trực.

Nếu một thành phần chung hỏng, cả hai đường có thể không đến người nhận.

### Các chiều cần kiểm tra tính độc lập

| Failure domain | Câu hỏi cần đặt ra | Ví dụ cách tạo dự phòng |
|---|---|---|
| Nhà cung cấp | Hai kênh có dùng cùng provider hoặc cùng hạ tầng gửi không? | Dùng provider paging chính và một tuyến voice/SMS khác đã được kiểm chứng. |
| Mạng truyền tải | Cả hai có phụ thuộc cùng Wi-Fi, Internet hoặc mạng di động không? | Có phương thức gọi qua mạng thoại hoặc số trực độc lập phù hợp với môi trường. |
| Thiết bị | Hai thông báo có chỉ đến cùng một điện thoại không? | Có thiết bị trực dự phòng hoặc quy trình liên hệ người trực thứ hai. |
| Ứng dụng | Push và chat có cùng cần một ứng dụng đang đăng nhập không? | Dùng cuộc gọi hoặc SMS có quy trình xác nhận riêng. |
| Danh tính và xác thực | Cả hai có phụ thuộc cùng SSO, MFA hoặc tài khoản không? | Có danh sách liên hệ khẩn cấp được bảo vệ và quy trình truy cập dự phòng đã phê duyệt. |
| Hạ tầng gửi | Alertmanager và receiver có cùng nằm trong một failure domain không? | Tách nơi nhận/điều phối dự phòng hoặc có quy trình gọi thủ công khi paging service lỗi. |
| Danh bạ và lịch trực | Các kênh có lấy số liên hệ từ cùng một dữ liệu sai hoặc cũ không? | Đồng bộ có kiểm tra, chủ sở hữu và cách xác minh lịch trực. |
| Nguồn điện | Thiết bị hoặc gateway có cùng phụ thuộc nguồn điện tại một địa điểm không? | Thiết bị dự phòng và nguồn cấp độc lập theo nhu cầu thực tế. |

Không cần tách mọi thành phần thành hai hệ thống hoàn toàn độc lập. Hãy ưu tiên những điểm lỗi có thể làm mất toàn bộ khả năng page và những alert có tác động đủ lớn để yêu cầu dự phòng.

### Ma trận phụ thuộc ví dụ

| Kênh | Provider | Mạng tới người nhận | Thiết bị | Xác nhận |
|---|---|---|---|---|
| Push trong ứng dụng paging | Paging SaaS | Internet/data | Điện thoại có ứng dụng | Nút acknowledge |
| SMS | SMS gateway | Mạng di động | Điện thoại nhận SMS | Reply hoặc xác nhận qua hệ thống |
| Voice call | Voice provider/PSTN | Mạng thoại | Điện thoại | Phím xác nhận hoặc callback |
| Email | Email provider | Internet/data | Máy tính hoặc điện thoại | Thường không có acknowledgement paging đáng tin cậy |
| Chat | Chat SaaS | Internet/data | Ứng dụng chat | Reaction hoặc thao tác tùy tích hợp |

Ma trận chỉ là ví dụ. Một nhà cung cấp paging có thể dùng cùng nhà cung cấp viễn thông cho SMS và voice; hai phương thức khi đó chưa độc lập hoàn toàn. Hãy hỏi nhà cung cấp về routing, carrier, region, retry và dependency của từng tích hợp thay vì chỉ dựa trên tên kênh.

## 3. Chọn mô hình gửi: song song hay tuần tự

Hai mô hình phổ biến là gửi nhiều kênh cùng lúc hoặc gửi theo thứ tự khi kênh trước chưa được xác nhận.

### Fan-out song song

Khi page được tạo, hệ thống gửi tới nhiều kênh hoặc nhiều người nhận đồng thời.

~~~text
Page khẩn cấp
   |----> Push tới on-call
   |----> Voice call tới on-call
   |----> Push tới secondary on-call
~~~

Ưu điểm:

- Giảm độ trễ khi một kênh không giao được.
- Không phải chờ timeout của kênh chính mới thử đường dự phòng.
- Phù hợp với sự cố có tác động lớn, cần nhiều người cùng biết ngay.

Hạn chế:

- Có thể đánh thức nhiều người dù người trực chính đã nhận được.
- Tạo nhiều notification và tăng nguy cơ xử lý trùng.
- Cần cơ chế acknowledgement và cập nhật trạng thái nhất quán trên mọi kênh.

Nếu dùng fan-out, mọi kênh nên trỏ tới cùng incident/page identity để acknowledgement hoặc resolve được đồng bộ. Người trực cần thấy rõ ai đang xử lý và cách tránh hai người cùng thực hiện một thao tác rủi ro.

### Escalation tuần tự

Hệ thống thử kênh hoặc người nhận đầu tiên; nếu không có acknowledgement trong thời hạn, nó chuyển sang bước tiếp theo.

~~~text
T+0       Push tới primary on-call
T+2 phút  Chưa acknowledge -> voice call primary
T+4 phút  Chưa acknowledge -> page secondary on-call
T+7 phút  Chưa acknowledge -> gọi incident commander
~~~

Ưu điểm:

- Hạn chế đánh thức quá nhiều người khi primary phản hồi nhanh.
- Có thể định nghĩa rõ vai trò và thứ tự chuyển cấp.
- Phù hợp với lịch trực có primary, secondary và người quản lý incident.

Hạn chế:

- Tổng thời gian phát hiện và chuyển cấp có thể dài.
- Nếu timeout quá lớn, sự cố nghiêm trọng bị chậm phản ứng.
- Nếu mỗi bước phụ thuộc cùng một provider hoặc danh bạ lỗi, escalation không tạo được dự phòng thật.

### Kết hợp hai mô hình

Một chính sách thường dùng là push tới primary ngay lập tức, đồng thời bắt đầu bộ đếm. Nếu không có acknowledgement trong một khoảng ngắn, voice hoặc SMS được gửi; sau đó mới chuyển tới secondary. Với mức độ nghiêm trọng cao nhất, có thể gửi song song tới primary và secondary ngay từ đầu.

Không có một timeline đúng cho mọi tổ chức. Thời gian phải dựa trên mức tác động, thời gian người dùng có thể chịu lỗi, thời gian phản ứng kỳ vọng và khả năng đội trực.

## 4. Thiết kế chính sách theo severity

Không phải mọi alert đều cần kênh dự phòng khẩn cấp. Nếu gửi voice call cho mọi warning, đội trực sẽ nhanh chóng mất niềm tin vào paging.

| Mức độ | Kênh chính | Kênh dự phòng | Phản ứng kỳ vọng |
|---|---|---|---|
| Critical / page | Push hoặc pager tới primary on-call. | Voice/SMS sau timeout ngắn; secondary theo escalation. | Xác nhận ngay và bắt đầu xử lý. |
| High / urgent | Push tới primary. | Voice/SMS nếu không acknowledge trong SLA nội bộ. | Xác nhận trong thời hạn đã quy định. |
| Warning / ticket | Ticket hoặc chat nhóm của owner. | Nhắc lại hoặc chuyển ticket theo giờ làm việc. | Xử lý theo ưu tiên, không đánh thức ngoài giờ nếu chính sách không yêu cầu. |
| Info | Dashboard hoặc báo cáo. | Không cần kênh paging. | Theo dõi, không yêu cầu phản ứng tức thời. |

Severity phải phản ánh mức độ khẩn cấp và hành động cần thiết. Không nâng severity chỉ để ép hệ thống gửi qua kênh dự phòng; hãy sửa điều kiện alert và chính sách route.

### Nội dung phải nhất quán trên các kênh

Thông điệp push có thể dài hơn SMS hoặc voice prompt, nhưng phải cùng chỉ về một page:

- Tên dịch vụ và môi trường.
- Mức độ nghiêm trọng.
- Triệu chứng hoặc tác động chính.
- Mã tham chiếu incident/page.
- Cách acknowledge.
- Liên kết runbook hoặc dashboard ở kênh hỗ trợ URL.

SMS và voice thường có giới hạn về độ dài hoặc cách trình bày. Hãy gửi một câu ngắn, mã tham chiếu dễ đọc và hướng dẫn xác nhận rõ ràng. Không đưa credential, dữ liệu cá nhân hoặc payload nhạy cảm vào kênh thoại/SMS.

## 5. Acknowledgement, timeout và escalation

Một lần gửi thành công ở tầng API không chứng minh con người đã nhận và hiểu cảnh báo. Cần phân biệt các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| Created | Alert hoặc page được tạo từ điều kiện firing. |
| Enqueued | Hệ thống đã đưa notification vào hàng đợi gửi. |
| Accepted by provider | Nhà cung cấp chấp nhận yêu cầu gửi. |
| Delivered | Có tín hiệu delivery từ provider hoặc thiết bị, nếu kênh hỗ trợ. |
| Acknowledged | Người trực xác nhận chịu trách nhiệm xử lý. |
| Resolved | Điều kiện cảnh báo đã hết hoặc incident được đóng theo quy trình. |

Delivered và acknowledged không giống nhau. SMS được nhà mạng giao tới thiết bị chưa chắc người trực đã đọc. Push được thiết bị nhận chưa chắc người trực đã nhìn thấy. Với cảnh báo khẩn cấp, escalation nên dựa trên acknowledgement rõ ràng, không chỉ trạng thái API accepted.

### Định nghĩa timeout theo thời gian phản ứng

Timeout cần đủ ngắn để bảo vệ người dùng nhưng cũng đủ thực tế cho người trực:

- Tính thời gian người trực có thể đang di chuyển, ngủ hoặc ở nơi không có sóng.
- Xem độ trễ trung bình và phân vị cao của từng kênh.
- Xác định mức độ alert và thời gian tác động có thể chấp nhận.
- Tránh nhiều tầng timeout cộng dồn vượt quá mục tiêu phản ứng.
- Có bước escalation cuối cùng nếu primary và secondary đều không xác nhận.

Ví dụ chính sách minh họa:

| Thời điểm | Hành động | Điều kiện tiếp tục |
|---|---|---|
| T+0 | Push tới primary on-call | Chờ acknowledgement. |
| T+2 phút | Voice call primary nếu chưa xác nhận | Chờ acknowledgement. |
| T+4 phút | Page secondary on-call qua kênh độc lập | Chờ một người nhận trách nhiệm. |
| T+7 phút | Gọi incident commander hoặc người quản lý trực | Tiếp tục đến khi có người xác nhận. |

Các mốc này chỉ là ví dụ để thiết kế. Hãy dùng dữ liệu delivery và thời gian acknowledge của tổ chức để chọn timeout thực tế.

### Quy tắc khi đã có người acknowledge

Khi primary acknowledge:

- Dừng các bước escalation chưa cần thiết theo chính sách.
- Cập nhật trạng thái trên mọi kênh để secondary biết đã có người nhận.
- Giữ khả năng gọi thêm hỗ trợ nếu primary yêu cầu hoặc incident vượt phạm vi.
- Không tự resolve alert chỉ vì đã acknowledge; alert chỉ resolved khi điều kiện hoặc incident thực sự kết thúc.

Nếu hệ thống không đồng bộ acknowledgement giữa các kênh, secondary có thể tiếp tục nhận cuộc gọi dù primary đã nhận. Hãy kiểm thử hành vi này và bảo đảm mọi kênh tham chiếu cùng một page identity.

## 6. Phân chia trách nhiệm giữa Alertmanager và paging service

Prometheus đánh giá rule và phát alert. Alertmanager xử lý labels, grouping, inhibition, silence, routing và gửi notification tới receiver. Lịch trực, acknowledgement workflow, nhiều phương thức liên lạc và escalation schedule thường được thực hiện bởi paging/on-call platform hoặc hệ thống tích hợp chuyên dụng.

Không nên giả định Alertmanager tự cung cấp đầy đủ lịch trực và quy trình gọi lần lượt nhiều người. Hãy xác định thành phần nào chịu trách nhiệm cho từng bước.

| Thành phần | Trách nhiệm điển hình |
|---|---|
| Prometheus | Đánh giá alert rule và trạng thái pending/firing/resolved. |
| Alertmanager | Group, deduplicate notification, inhibition, silence và route tới receiver. |
| Paging service | Lịch trực, gửi push/SMS/voice, acknowledgement, retry và escalation. |
| Notification provider | Vận chuyển thông điệp qua push, SMS, voice, email hoặc kênh khác. |
| Incident management | Điều phối người xử lý, timeline, cập nhật và đóng incident. |
| Runbook | Hướng dẫn chẩn đoán, giảm thiểu và xác minh phục hồi. |

### Sơ đồ luồng triển khai

~~~mermaid
flowchart TD
    A["Prometheus alert firing"] --> B["Alertmanager"]
    B --> C["Route theo service và severity"]
    C --> D["Paging service"]
    D --> E["Primary push"]
    D --> F["Backup voice/SMS"]
    E --> G["Acknowledgement state"]
    F --> G
    G --> H{"Đã acknowledge?"}
    H -->|Có| I["Gán owner và xử lý"]
    H -->|Không| J["Escalate secondary"]
    J --> K["Escalate incident commander"]
    I --> L["Resolve sau khi xác minh"]
~~~

Alertmanager có thể gửi tới nhiều receiver hoặc route khác nhau, nhưng việc dừng escalation sau acknowledgement cần được điều phối ở nơi quản lý page state. Tránh cấu hình nhiều lớp gửi cùng một page mà không có một nguồn trạng thái chung, vì có thể tạo notification lặp và escalation không nhất quán.

## 7. Xác định kênh dự phòng thực sự độc lập

Hãy vẽ dependency map của từng kênh. Ví dụ:

~~~text
Primary push:
Alertmanager -> Paging SaaS -> Push provider -> Internet -> Phone app

Backup voice:
Alertmanager -> Paging SaaS -> Voice provider -> PSTN/mobile voice -> Phone

Manual fallback:
Runbook/bridge contact -> Secondary phone tree -> On-call team
~~~

Nếu cả push và voice đều đi qua cùng paging SaaS, outage của paging SaaS vẫn làm cả hai thất bại. Có thể cần một phương thức ngoài băng đã được tổ chức phê duyệt, chẳng hạn số trực của nhà cung cấp thứ hai, hệ thống paging dự phòng hoặc quy trình gọi thủ công.

### Những câu hỏi cần hỏi nhà cung cấp

- Push, SMS và voice có dùng chung backend hoặc provider không?
- SMS và voice có cùng carrier hoặc cùng tuyến viễn thông không?
- Có nhiều region hoặc điểm gửi dự phòng không?
- Retry được thực hiện ở đâu và trong bao lâu?
- Có delivery receipt hoặc trạng thái call completion không?
- Có API hoặc status page để kiểm tra tình trạng dịch vụ?
- Có thể xuất hoặc xác minh lịch trực khi hệ thống chính không truy cập được không?
- Có giới hạn tốc độ, quota hoặc chính sách chống spam ảnh hưởng tới burst page không?
- Khi provider lỗi, có hỗ trợ failover tự động hoặc manual failover không?

Không dựa hoàn toàn vào cam kết uptime tổng thể. Một dịch vụ có uptime cao vẫn có thể lỗi ở đúng khu vực, nhà mạng hoặc loại tích hợp mà đội trực đang dùng.

## 8. Quản lý danh bạ và lịch trực

Kênh dự phòng chỉ hữu ích khi thông tin người nhận chính xác và được cập nhật:

- Mỗi service có primary và secondary on-call được chỉ định.
- Số điện thoại và thiết bị nhận đã được xác minh với chủ sở hữu.
- Lịch trực có timezone rõ ràng và xử lý đúng ngày nghỉ, đổi ca và bàn giao.
- Có quy trình thay người khi người trực nghỉ hoặc mất khả năng liên lạc.
- Có người sở hữu danh bạ và chu kỳ rà soát.
- Không lưu số điện thoại hoặc dữ liệu cá nhân trong metric labels hay alert payload công khai.
- Quyền truy cập danh bạ khẩn cấp được giới hạn và có audit.

Hãy kiểm tra lịch trực bằng cách mô phỏng đổi ca, thay primary, nghỉ đột xuất và không có người xác nhận. Một kênh kỹ thuật khỏe nhưng trỏ tới số cũ vẫn là một đường truyền thất bại.

## 9. Bảo vệ thông tin trong kênh dự phòng

SMS và voice thường có ít khả năng bảo vệ nội dung và quyền truy cập hơn hệ thống paging chuyên dụng. Chỉ gửi thông tin tối thiểu:

- Service, môi trường và severity.
- Triệu chứng ngắn.
- Mã page/incident không chứa thông tin cá nhân.
- Hướng dẫn mở ứng dụng hoặc gọi bridge đã được phê duyệt.

Không gửi password, API key, token, dữ liệu khách hàng, nội dung giao dịch hoặc chi tiết nhạy cảm qua SMS hay voice prompt. Không đưa signed URL hoặc URL có credential vào nội dung.

Nếu cần xác minh người acknowledge, dùng cơ chế xác thực của paging platform hoặc quy trình đã phê duyệt. Không yêu cầu người trực đọc lại secret qua điện thoại. Ghi nhận acknowledgement theo page ID và danh tính người trực trong hệ thống có kiểm soát.

## 10. Theo dõi sức khỏe của chính hệ thống notification

Hệ thống cảnh báo cần có cảnh báo về khả năng gửi cảnh báo:

- Tỷ lệ webhook từ Alertmanager tới paging service thành công.
- Độ trễ từ alert firing đến khi paging service nhận được.
- Tỷ lệ push/SMS/voice accepted và delivered theo provider.
- Tỷ lệ page được acknowledge trong thời hạn.
- Số lần escalation do không có phản hồi.
- Queue depth và tuổi notification cũ nhất.
- Số retry, timeout, lỗi xác thực và lỗi quota.
- Tình trạng đồng bộ lịch trực và freshness của danh bạ.
- Tình trạng provider hoặc region đang được sử dụng.

Tách biệt lỗi nội dung alert với lỗi đường truyền. Ví dụ, không có page nào được gửi có thể là vì không có alert firing, vì route không khớp, vì receiver lỗi hoặc vì paging provider không giao được. Cần telemetry ở từng chặng để xác định điểm hỏng.

### Synthetic notification

Tạo một notification tổng hợp định kỳ tới người trực thử nghiệm hoặc receiver kiểm tra. Notification này cần:

- Có nhãn và nội dung nhận diện rõ là test.
- Không tạo incident production hoặc đánh thức cả đội ngoài kế hoạch.
- Kiểm tra từ Alertmanager qua paging service tới kênh nhận.
- Có acknowledgement từ người hoặc endpoint thử nghiệm.
- Đo thời gian delivery và ghi nhận kết quả.
- Cảnh báo riêng nếu test không đến hoặc không được xác nhận.

Synthetic test chỉ kiểm tra đường đi mà nó thực sự sử dụng. Nếu test chỉ chạy push, nó không chứng minh SMS hoặc voice dự phòng hoạt động. Cần kiểm tra từng kênh theo lịch phù hợp.

## 11. Diễn tập mất kênh chính

Một kênh dự phòng chưa được thử trong điều kiện lỗi chỉ là giả định. Hãy tổ chức diễn tập có kiểm soát:

1. Chọn một service và receiver thử nghiệm.
2. Xác nhận primary và secondary on-call đang đúng lịch.
3. Ghi lại trạng thái bình thường của push, voice/SMS và acknowledgement.
4. Tắt hoặc mô phỏng lỗi kênh chính trong môi trường thử nghiệm.
5. Phát một page thử có nội dung nhận diện rõ.
6. Xác nhận kênh dự phòng được kích hoạt trong timeout đã đặt.
7. Acknowledge và xác nhận escalation dừng đúng chính sách.
8. Thử trường hợp không ai acknowledge để kiểm tra secondary và incident commander.
9. Khôi phục kênh chính, kiểm tra trạng thái không bị kẹt và không tạo page lặp.
10. Ghi nhận delivery time, acknowledgement time, lỗi và hành động cải tiến.

Không thử bằng cách cố ý làm hỏng hệ thống production hoặc đánh thức người trực thật nếu chưa có kế hoạch và thông báo được phê duyệt. Dùng staging, test receiver hoặc diễn tập đã được điều phối.

### Kịch bản kiểm thử tối thiểu

| Kịch bản | Kết quả mong đợi |
|---|---|
| Push thành công và primary acknowledge | Không kích hoạt kênh dự phòng nếu chính sách không yêu cầu fan-out. |
| Push provider timeout | Backup channel được kích hoạt theo timeout hoặc delivery failure policy. |
| Push delivered nhưng không acknowledge | Escalation vẫn diễn ra sau thời hạn. |
| Primary không phản hồi | Secondary nhận page qua đường truyền phù hợp. |
| Paging SaaS không khả dụng | Quy trình ngoài băng hoặc provider độc lập có thể được sử dụng. |
| Số điện thoại primary sai | Hệ thống phát hiện lỗi delivery và chuyển cấp. |
| Secondary acknowledge | Incident có owner; trạng thái được đồng bộ trên các kênh. |
| Alert resolved trước khi escalation | Các bước gửi tiếp được hủy hoặc cập nhật theo chính sách, không tiếp tục đánh thức không cần thiết. |
| Receiver retry cùng page | Không tạo nhiều incident hoặc side effect trùng. |
| Lịch trực đổi ca | Page được gửi tới người đang trực tại thời điểm sự cố theo timezone chính xác. |

## 12. Đánh giá hiệu quả kênh dự phòng

Theo dõi chất lượng theo cả delivery và phản ứng:

- **Delivery success rate:** tỷ lệ thông báo được provider chấp nhận hoặc giao thành công.
- **Fallback activation rate:** tần suất phải dùng kênh dự phòng.
- **Time to deliver:** thời gian từ firing đến delivery theo từng kênh.
- **Time to acknowledge:** thời gian từ page đến acknowledgement.
- **Escalation rate:** tỷ lệ page phải chuyển cấp.
- **Unreachable on-call rate:** tỷ lệ lần không liên hệ được người trực.
- **Duplicate page rate:** tỷ lệ page lặp hoặc nhiều kênh tạo side effect trùng.
- **Fallback test pass rate:** tỷ lệ diễn tập dự phòng thành công.
- **Coverage:** tỷ lệ dịch vụ quan trọng có primary, secondary và đường ngoài băng đã xác minh.

Fallback activation rate quá cao có thể cho thấy kênh chính không ổn định, timeout quá ngắn hoặc người trực không nhìn thấy thông báo. Fallback activation rate bằng 0 trong thời gian dài không tự động chứng minh kênh dự phòng tốt; có thể là vì chưa từng được thử.

Rà soát số liệu theo provider, khu vực, thời gian trong ngày và loại thiết bị để phát hiện failure domain có vấn đề.

## 13. Ví dụ chính sách cho một dịch vụ production

Giả sử checkout có SLO nghiêm ngặt và lỗi thanh toán diện rộng cần người trực phản ứng nhanh. Một chính sách minh họa:

| Thành phần | Cấu hình mẫu |
|---|---|
| Điều kiện page | Checkout payment success SLI suy giảm vượt ngưỡng khẩn cấp. |
| Receiver ban đầu | Paging service của đội checkout. |
| Kênh chính | Push tới primary on-call. |
| Fallback | Voice call qua tuyến provider đã kiểm tra độc lập với push. |
| Timeout fallback | Sau 2 phút nếu không có acknowledgement. |
| Escalation 1 | Secondary on-call sau 4 phút kể từ page ban đầu. |
| Escalation 2 | Incident commander sau 7 phút nếu chưa có người nhận. |
| Acknowledgement | Gắn với cùng page/incident ID và đồng bộ giữa các kênh. |
| Resolve | Chỉ khi alert/incident được xác minh đã phục hồi. |
| Kiểm thử | Synthetic push hàng ngày; voice fallback theo lịch diễn tập; kiểm tra danh bạ khi đổi ca. |

Các mốc thời gian chỉ là ví dụ. Trước khi áp dụng, cần đo thời gian delivery thực tế, thời gian phản ứng cần thiết và năng lực trực của đội. Nếu push và voice cùng phụ thuộc một paging SaaS, phải có phương thức ngoài băng khi chính SaaS đó mất khả dụng.

## 14. Lỗi thiết kế thường gặp

- Coi email hoặc chat nhóm là kênh paging dự phòng duy nhất.
- Gửi push và chat tới cùng điện thoại rồi cho rằng đã có hai đường độc lập.
- Dùng cùng provider hoặc cùng gateway cho cả primary và fallback mà không đánh giá failure domain.
- Chỉ kiểm tra provider accepted, không kiểm tra delivery hoặc acknowledgement.
- Escalation chỉ dựa vào delivery receipt mà không yêu cầu người trực nhận trách nhiệm.
- Timeout quá dài khiến người dùng chịu ảnh hưởng trước khi có người phản ứng.
- Timeout quá ngắn làm nhiều người bị đánh thức dù primary đang xử lý.
- Acknowledge không đồng bộ khiến secondary tiếp tục nhận page.
- Alert resolved nhưng hệ thống vẫn tiếp tục escalation.
- Danh bạ hoặc lịch trực cũ khiến page gửi sai người.
- SMS/voice chứa token, dữ liệu cá nhân hoặc thông tin giao dịch nhạy cảm.
- Không diễn tập kênh dự phòng hoặc chỉ thử một trong các kênh.
- Không có phương án khi paging service, identity provider hoặc hạ tầng gửi chung gặp sự cố.

## 15. Checklist trước khi đưa kênh dự phòng vào production

- [ ] Alert khẩn cấp có severity và điều kiện page rõ ràng.
- [ ] Primary và backup channel được xác định theo failure domain.
- [ ] Đã kiểm tra provider, network, device, identity và infrastructure dependency của từng kênh.
- [ ] Có đường ngoài băng hoặc quy trình thủ công cho sự cố của paging platform nếu mức độ rủi ro yêu cầu.
- [ ] Có primary, secondary và incident commander với lịch trực chính xác.
- [ ] Timeout, retry và escalation phù hợp thời gian phản ứng của dịch vụ.
- [ ] Acknowledgement gắn với cùng page identity và đồng bộ giữa các kênh.
- [ ] Delivery failure và no-acknowledgement được xử lý riêng.
- [ ] Alert resolve hoặc page cancel cập nhật các bước gửi tiếp.
- [ ] Nội dung SMS/voice/push chỉ chứa dữ liệu tối thiểu, không có secret hoặc PII.
- [ ] Webhook secret, quyền receiver, TLS và danh bạ được bảo vệ.
- [ ] Synthetic test kiểm tra riêng từng kênh và có acknowledgement.
- [ ] Đã diễn tập mất kênh chính, không có acknowledgement và provider outage.
- [ ] Có số liệu delivery, acknowledgement, fallback và escalation để rà soát.
- [ ] Có owner và lịch kiểm tra định kỳ cho toàn bộ đường truyền.

## Kết luận

Kênh dự phòng cho alert khẩn cấp phải độc lập ở những failure domain có thể làm mất đường truyền chính. Hãy xác định primary, fallback và phương án ngoài băng; chọn fan-out hoặc escalation tuần tự theo mức độ; dùng acknowledgement rõ ràng để quyết định chuyển cấp; và phân chia trách nhiệm giữa Alertmanager với paging service. Kiểm thử từng kênh, xác minh lịch trực và diễn tập khi provider hoặc đường truyền chính lỗi giúp chứng minh người trực thực sự có thể nhận được cảnh báo khi cần.
