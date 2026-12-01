# Giữ đường liên lạc khẩn cấp độc lập khi kênh chính quá tải

Khi một dependency gặp sự cố, nhiều service có thể đồng loạt phát alert. Kênh chat, email hoặc nền tảng paging chính nhanh chóng nhận hàng trăm notification, queue tăng, provider rate limit hoặc người trực không thể phân biệt page quan trọng với thông báo lặp. Trong tình huống đó, chính hệ thống dùng để điều phối xử lý incident có thể trở thành điểm nghẽn.

Một đường liên lạc khẩn cấp độc lập giúp đội vận hành vẫn có thể triệu tập đúng người và trao đổi thông tin thiết yếu khi kênh chính quá tải hoặc mất khả năng gửi. Đường này phải được thiết kế trước, có người chịu trách nhiệm, điều kiện kích hoạt, danh sách liên hệ và quy trình diễn tập. Chỉ thêm một channel chat hoặc một receiver khác trong cùng nền tảng không tạo ra tính độc lập nếu chúng vẫn dùng chung provider, queue, tài khoản hoặc mạng.

Sau bài học này, bạn có thể:

- Nhận biết alert storm và phân biệt quá tải notification với incident thực sự lan rộng.
- Xác định kênh chính, kênh dự phòng và đường liên lạc ngoài băng (out-of-band).
- Phân tích failure domain chung giữa provider, queue, identity, network và thiết bị.
- Bảo vệ notification khẩn cấp bằng ưu tiên, grouping, deduplication và rate control.
- Xác định điều kiện kích hoạt đường khẩn cấp và quy trình acknowledge/escalation.
- Duy trì một kênh trao đổi ngắn gọn cho incident commander và đội xử lý.
- Kiểm thử, giám sát và khôi phục đường liên lạc sau một đợt quá tải.

## 1. Alert storm làm nghẽn cả hệ thống điều phối

Alert storm là tình trạng số lượng alert hoặc notification tăng đột biến đến mức vượt khả năng xử lý của hệ thống hoặc con người. Nó có thể xuất phát từ một nguyên nhân gốc tạo ra nhiều triệu chứng, một lỗi cấu hình khiến rule firing liên tục, một thay đổi làm nhiều target cùng mất health hoặc một dependency dùng chung bị gián đoạn.

Ví dụ:

~~~text
Database primary mất kết nối
       |
       +--> CheckoutDatabaseTimeout
       +--> OrdersQueryLatencyHigh
       +--> WorkerRetryRateHigh
       +--> ConnectionPoolExhausted
       +--> QueueAgeHigh
       +--> API5xxIncreased
                    |
                    v
       Hàng trăm notification trong vài phút
                    |
                    v
       Chat/paging queue tăng, provider rate limit
                    |
                    v
       Page quan trọng bị chậm hoặc bị bỏ lỡ
~~~

Trong tình huống này, có thể chỉ có một incident gốc nhưng hàng chục alert mô tả hệ quả. Nếu tất cả được gửi qua cùng một kênh với mức ưu tiên như nhau, người trực mất thời gian lọc nhiễu và notification quan trọng có thể bị chìm.

### Các dấu hiệu của alert storm

- Alert firing rate tăng nhanh so với baseline.
- Một service, dependency hoặc region tạo nhiều alert instance cùng lúc.
- Notification queue length hoặc tuổi notification cũ nhất tăng.
- Provider trả lỗi rate limit, timeout hoặc 5xx.
- Tỷ lệ notification thất bại tăng trong khi alert firing vẫn tăng.
- Người trực nhận nhiều message trùng lặp về cùng một triệu chứng.
- Acknowledgement latency tăng hoặc nhiều page không có người nhận.
- Chat channel bị flood, API quota cạn hoặc webhook bị retry liên tục.

Alert storm là vấn đề về lưu lượng cảnh báo. Nó không tự chứng minh phạm vi sự cố đã mở rộng. Một storm có thể do một nguyên nhân duy nhất tạo ra nhiều triệu chứng; ngược lại, một sự cố lan rộng thật sự có thể tạo ít alert nếu telemetry bị mất.

## 2. Phân biệt quá tải notification với incident lan rộng

Khi notification tăng đột biến, cần trả lời hai câu hỏi riêng:

1. Hệ thống cảnh báo có đang quá tải không?
2. Tác động tới người dùng hoặc dịch vụ có thực sự lan rộng không?

Không dùng số lượng notification làm đại diện duy nhất cho blast radius. Hãy so sánh alert với SLI, traffic, dependency, region và bằng chứng độc lập.

| Tín hiệu | Nghiêng về alert storm | Nghiêng về incident lan rộng |
|---|---|---|
| Alert count | Tăng rất nhanh, nhiều instance cùng alertname hoặc cùng dependency. | Tăng theo nhiều service/region có tác động thực tế. |
| User SLI | Có thể vẫn ổn hoặc chỉ một luồng bị ảnh hưởng. | Success ratio, latency hoặc business outcome xấu ở nhiều vùng. |
| Dependency | Nhiều alert cùng quy về một dependency. | Nhiều dependency hoặc failure domain độc lập cùng suy giảm. |
| Notification delivery | Queue, retry và provider errors tăng. | Có thể bình thường hoặc cũng quá tải do incident lớn. |
| Vantage points | Cùng một nguồn probe hoặc collector tạo nhiều alert. | Nhiều nguồn độc lập xác nhận lỗi ở các khu vực khác nhau. |
| Alert identity | Nhiều alert có cùng nguyên nhân, labels hoặc fingerprint gần nhau. | Có các triệu chứng độc lập, owner khác nhau và bằng chứng riêng. |
| Acknowledgement | Người trực không theo kịp số message. | Người trực xác nhận nhiều service thực sự cần hành động. |

### Quy trình xác minh phạm vi

- Gom alert theo service, dependency, region, cluster và failure domain.
- Xác định alert gốc có thể giải thích các alert hệ quả.
- So sánh SLI và business transaction trước/sau thời điểm bắt đầu.
- Kiểm tra synthetic probe từ nhiều vantage point.
- Kiểm tra logs, traces và network telemetry có cùng chỉ về một nguyên nhân không.
- Xác minh các alert ở nhiều region có phải do cùng collector hoặc remote-write pipeline hay không.
- Ghi rõ phần nào đã xác nhận và phần nào chỉ là giả thuyết.

Nếu notification pipeline mất dữ liệu, trạng thái không quan sát được phải được ghi là unknown. Không kết luận dịch vụ khỏe chỉ vì không thấy alert.

## 3. Thiết kế ba lớp liên lạc

Một thiết kế thực tế thường có ba lớp:

1. **Kênh vận hành chính:** nơi nhận alert thường ngày và phối hợp incident.
2. **Kênh paging dự phòng:** phương thức liên lạc khác để đánh thức primary/secondary on-call khi page chính không tới hoặc không được acknowledge.
3. **Đường ngoài băng:** phương án khẩn cấp khi nền tảng paging, provider hoặc hạ tầng chung không hoạt động.

~~~mermaid
flowchart TD
    A["Alert rules and incident signals"] --> B["Priority and incident coordinator"]
    B --> C["Primary channel: chat / paging"]
    B --> D["Backup paging: independent voice / SMS path"]
    D --> E["Primary and secondary on-call"]
    C --> F["Incident channel and updates"]
    E --> F
    G["Out-of-band contact tree"] --> H["Incident commander and service owners"]
    F --> H
~~~

Sơ đồ mô tả vai trò của các lớp. Để thực sự độc lập, đường ngoài băng không nên phụ thuộc hoàn toàn vào cùng coordinator, queue hoặc provider đang bị quá tải. Có thể cần danh sách liên hệ được bảo vệ, số trực chuyên dụng hoặc quy trình gọi thủ công đã được diễn tập.

### Kênh nào phù hợp?

| Kênh | Điểm mạnh | Giới hạn |
|---|---|---|
| Chat nhóm | Trao đổi nhiều người, chia sẻ link, timeline và quyết định. | Dễ bị flood; thường phụ thuộc Internet, workspace và bot provider. |
| Email | Phù hợp cập nhật dài và lưu vết. | Không phù hợp để đánh thức khẩn cấp; có thể trễ hoặc vào spam. |
| Push trong paging app | Có acknowledgement và escalation nếu nền tảng hỗ trợ. | Phụ thuộc ứng dụng, thiết bị, Internet và paging provider. |
| Voice call | Có thể đánh thức người trực và ít bị chìm trong chat flood. | Phụ thuộc voice provider, mạng thoại, số điện thoại và quy trình xác nhận. |
| SMS | Nội dung ngắn, có thể hoạt động khi app không có Internet. | Giới hạn nội dung, phụ thuộc carrier và có thể trễ. |
| Điện thoại trực/phone tree | Có thể dùng ngoài nền tảng chat hoặc paging chính. | Cần danh bạ cập nhật, người điều phối và diễn tập thủ công. |
| Bridge/voice conference | Hữu ích để incident commander điều phối khi chat không dùng được. | Cần số bridge, host và phương thức truy cập độc lập. |

Không có kênh nào luôn độc lập trong mọi tổ chức. Ví dụ, push và chat cùng chạy trên một điện thoại, cùng cần Internet và cùng phụ thuộc một identity provider. Voice call có thể dùng cùng paging SaaS nên vẫn hỏng nếu SaaS đó ngừng hoạt động. Hãy đánh giá dependency thực tế thay vì chỉ đếm số channel.

## 4. Kiểm tra tính độc lập theo failure domain

Hai đường liên lạc chỉ tạo dự phòng khi chúng không cùng phụ thuộc vào một thành phần có thể làm cả hai thất bại.

| Failure domain | Câu hỏi | Thiết kế dự phòng |
|---|---|---|
| Provider | Chat và paging có cùng SaaS hoặc cùng API gateway không? | Có provider hoặc quy trình liên hệ độc lập đã kiểm chứng. |
| Queue/dispatcher | Hai receiver có dùng chung queue đang bị nghẽn không? | Dành capacity riêng hoặc có đường gọi ngoài băng. |
| Identity | Cả hai có cần cùng SSO hoặc tài khoản workspace không? | Có danh tính và phương thức truy cập khẩn cấp được kiểm soát. |
| Network | Cả hai có cùng cần Internet hoặc VPN nội bộ không? | Có phương thức thoại hoặc đường liên lạc phù hợp khác. |
| Device | Cả hai chỉ gửi tới cùng một điện thoại không? | Có người nhận thứ hai hoặc thiết bị trực dự phòng. |
| Roster | Cả hai lấy số liên hệ từ cùng một danh bạ sai/cũ không? | Có bản liên hệ khẩn cấp được xác minh và owner. |
| Power | Thiết bị, gateway và router có cùng phụ thuộc một nguồn điện không? | Có phương án thiết bị/nguồn liên lạc dự phòng theo nhu cầu. |
| Control plane | Kích hoạt fallback có cần chính nền tảng đang lỗi không? | Có trigger thủ công và quy trình độc lập. |

### Ví dụ dependency map

~~~text
Primary:
Alertmanager -> Paging SaaS -> Push API -> Internet -> Paging app
             -> Chat bot API -> Chat SaaS -> Internet -> Chat app

Fallback:
On-call coordinator -> Voice provider B -> PSTN/mobile voice -> Primary on-call

Out-of-band:
Incident commander -> Approved contact tree -> Secondary on-call / service owner
~~~

Nếu cả push và chat cùng phụ thuộc Paging SaaS hoặc cùng gateway, chúng không phải hai đường độc lập. Nếu voice provider B cũng được gọi thông qua chính paging SaaS A, fallback có thể mất theo A. Cần xác minh đường thực thi, không chỉ tên sản phẩm.

## 5. Phân loại thông báo và bảo vệ page khẩn cấp

Trong alert storm, không phải mọi alert đều cần được gửi ngay. Phân loại theo hành động và tác động:

| Lớp | Nội dung | Đường gửi |
|---|---|---|
| P0 / Emergency | Mất dịch vụ diện rộng, nguy cơ an toàn dữ liệu hoặc cần điều phối khẩn cấp. | Paging ưu tiên cao; fallback độc lập nếu không acknowledge hoặc kênh chính lỗi. |
| P1 / Page | SLI/SLO bị đe dọa, cần người trực phản ứng ngay. | Primary on-call, escalation theo thời hạn. |
| P2 / Urgent | Suy giảm có tác động nhưng còn thời gian xử lý. | Ticket/chat có ưu tiên, không nhất thiết dùng voice. |
| P3 / Informational | Thông tin hoặc triệu chứng đã được bao phủ bởi incident gốc. | Dashboard, digest hoặc incident timeline. |

Severity cần dựa trên tác động và hành động, không dựa trên số lần alert firing. Một cảnh báo lặp 500 lần không tự động trở thành P0; một alert duy nhất về mất quyền ghi database có thể là P0.

### Quy tắc bảo vệ emergency path

- Chỉ P0/P1 đủ điều kiện dùng đường khẩn cấp.
- Mỗi incident có một incident ID hoặc page identity ổn định.
- Có giới hạn số lần gọi lại và escalation rõ ràng.
- Một người acknowledge sẽ cập nhật trạng thái cho các kênh khác.
- Alert hệ quả được group hoặc suppress khi nguyên nhân gốc đã được xác nhận.
- Emergency path có capacity riêng hoặc quy trình kích hoạt ngoài băng.
- Các thông báo P2/P3 được chuyển sang digest hoặc queue ít ưu tiên khi quá tải.

Không để mọi warning tự động kích hoạt voice call. Nếu fallback cũng bị flood, người trực sẽ mất niềm tin và page khẩn cấp có thể bị bỏ lỡ.

## 6. Kiểm soát lưu lượng trong kênh chính

Khi alert storm bắt đầu, cần giảm notification không cần thiết trong khi vẫn bảo toàn tín hiệu gốc và các cảnh báo độc lập.

### Grouping

Grouping gom nhiều alert liên quan thành một notification theo các labels như alertname, service, cluster, region hoặc dependency. Ví dụ, 40 pod cùng báo lỗi kết nối tới một database có thể được gom thành một nhóm để người trực thấy một sự kiện tổng hợp và danh sách instance liên quan.

Grouping nên giữ thông tin đủ để nhận diện phạm vi. Nếu group chỉ theo service và bỏ region/dependency, có thể che việc hai failure domain độc lập đang gặp sự cố.

### Deduplication

Deduplication hạn chế gửi lại cùng một trạng thái notification. Nó giúp tránh retry notification giống nhau nhưng không thay thế việc xác định alert gốc hay phân biệt incident độc lập.

### Inhibition

Inhibition có thể ức chế notification của alert hệ quả khi một alert nguyên nhân đáng tin cậy đang firing trong cùng failure domain. Ví dụ, DatabaseUnavailable có thể suppress một số alert timeout của service phụ thuộc cùng database.

Không dùng inhibition quá rộng để dập toàn bộ alert trong storm. Các lỗi độc lập hoặc ở region khác vẫn cần được thông báo.

### Rate limit và backpressure

- Giới hạn tốc độ gửi tới provider theo quota được hỗ trợ.
- Dùng queue có giới hạn và theo dõi queue age.
- Dành capacity ưu tiên cho P0/P1.
- Áp dụng exponential backoff và jitter cho retry.
- Không retry vô hạn khi provider đang trả 429 hoặc 5xx.
- Dùng dead-letter hoặc error queue để giữ bằng chứng gửi thất bại.
- Bảo đảm receiver idempotent để retry không tạo ticket/page trùng.

Rate limit chỉ giảm tốc độ gửi; nó không quyết định alert nào quan trọng. Cần kết hợp priority routing và grouping để giữ đường khẩn cấp.

## 7. Tách capacity cho đường khẩn cấp

Nếu mọi mức độ đều dùng chung một queue, một đợt flood P3 có thể đẩy P0 xuống cuối hàng đợi. Thiết kế tốt nên tách luồng hoặc dành capacity cho thông báo khẩn cấp.

Các lựa chọn:

- Queue riêng cho P0/P1 và queue riêng cho P2/P3.
- Worker hoặc connection pool dành riêng cho page quan trọng.
- Giới hạn concurrency của integration ít ưu tiên.
- Dùng digest cho thông báo thông tin.
- Bỏ qua hoặc gộp notification lặp theo incident identity.
- Có receiver ngoài băng không đi qua dispatcher đang quá tải.

Ví dụ mô hình ưu tiên:

~~~text
Incoming alerts
      |
      v
Priority classifier
      |
      +--> P0/P1 queue --> Reserved sender --> Primary pager
      |                         |
      |                         +--> Independent fallback trigger
      |
      +--> P2 queue --> Normal notification queue
      |
      +--> P3 queue --> Digest / dashboard
~~~

Nếu priority classifier hoặc queue manager là điểm lỗi chung, đường khẩn cấp vẫn có thể bị ảnh hưởng. Với sự cố của chính dispatcher, cần trigger độc lập hoặc quy trình gọi thủ công.

### Không bỏ mất alert quan trọng khi shedding

Khi quá tải, có thể gộp hoặc trì hoãn P2/P3, nhưng không nên xóa im lặng P0/P1. Nếu bắt buộc drop do giới hạn tài nguyên:

- Ghi metric và log số lượng bị drop theo priority.
- Tạo cảnh báo về dropped notification.
- Giữ incident summary và danh sách alert identity.
- Kích hoạt fallback nếu emergency delivery bị ảnh hưởng.
- Có cách replay hoặc tra cứu sau khi hệ thống phục hồi.

## 8. Điều kiện kích hoạt đường liên lạc khẩn cấp

Fallback nên được kích hoạt theo điều kiện rõ ràng, không chỉ theo cảm giác rằng chat đang ồn.

### Trigger kỹ thuật

- Primary provider không khả dụng hoặc trả lỗi liên tục.
- Notification queue age vượt ngưỡng khiến page trễ quá SLA.
- P0/P1 send failure hoặc delivery failure vượt ngưỡng.
- Không có acknowledgement sau timeout đã định.
- Chat/paging API rate limit làm mất khả năng gửi page.
- Synthetic notification test thất bại.
- Monitoring pipeline cho biết primary channel không thể quan sát được.

### Trigger vận hành

- Incident commander tuyên bố primary channel không còn dùng được.
- Đội trực không thể xác nhận page trong thời hạn.
- Một incident diện rộng cần triệu tập nhiều owner trong khi chat bị flood.
- Người điều phối cần chuyển sang bridge hoặc phone tree để tiếp tục ra quyết định.

### Ngưỡng ví dụ

| Điều kiện | Hành động |
|---|---|
| P0/P1 send failure liên tiếp trong 2 phút | Thử fallback độc lập và kiểm tra provider. |
| Queue age của P0 vượt 60 giây | Gửi qua fallback, thông báo incident commander. |
| Không có acknowledgement sau 2 phút | Escalate primary bằng voice hoặc SMS. |
| Synthetic primary-channel test thất bại 2 lần liên tiếp | Kích hoạt quy trình degraded-channel và xác minh đường ngoài băng. |
| Chat flood nhưng paging vẫn hoạt động | Chuyển trao đổi sang incident bridge; không gọi phone tree chỉ vì chat nhiều. |

Các ngưỡng là ví dụ để thiết kế. Chọn timeout theo SLA phản ứng, latency thực tế của provider và mức độ tác động của incident.

## 9. Quy trình kích hoạt và sử dụng emergency channel

Khi điều kiện fallback được thỏa:

1. Xác nhận incident hoặc lỗi primary channel bằng tín hiệu độc lập nếu có.
2. Chỉ định incident commander hoặc người điều phối.
3. Kích hoạt emergency channel theo runbook đã phê duyệt.
4. Gửi thông điệp ngắn gồm incident ID, severity, tác động, bridge/contact và người chịu trách nhiệm.
5. Yêu cầu primary on-call acknowledge.
6. Nếu không có phản hồi, liên hệ secondary và service owner theo escalation.
7. Chuyển các cập nhật định kỳ sang bridge hoặc kênh ngoài băng.
8. Giữ một incident log có timestamp và quyết định.
9. Khi primary channel phục hồi, thông báo nơi tiếp tục cập nhật và đồng bộ trạng thái.
10. Đóng emergency channel sau khi incident commander xác nhận không còn cần thiết.

### Mẫu thông điệp khẩn cấp

~~~text
EMERGENCY PAGE — INC-4821
Severity: P0
Service: checkout
Impact: payment success ratio giảm mạnh tại production
Action: primary on-call acknowledge ngay
Bridge: số bridge nội bộ đã được phê duyệt
Incident commander: vai trò/người điều phối theo roster
Fallback: gọi secondary nếu chưa acknowledge trong thời hạn
~~~

Không gửi secret, dữ liệu khách hàng hoặc chi tiết nhạy cảm trong SMS/voice. Chỉ truyền thông tin đủ để người trực nhận diện incident và kết nối tới môi trường được bảo vệ.

## 10. Thiết kế phone tree và bridge ngoài băng

Phone tree cần ngắn gọn và có thứ tự:

~~~text
Incident commander
       |
       +--> Primary on-call
       |        |
       |        +--> Acknowledge -> join bridge
       |
       +--> Secondary on-call (nếu quá hạn)
       |
       +--> Service owner / platform owner
       |
       +--> Executive incident contact (chỉ khi policy yêu cầu)
~~~

Một phone tree tốt có:

- Danh sách người và số liên hệ đã xác minh.
- Primary, secondary và người điều phối rõ ràng.
- Timeouts và giới hạn số lần gọi.
- Cách xác nhận đã nhận cuộc gọi.
- Quy tắc dừng escalation khi có người nhận trách nhiệm.
- Cách cập nhật người thay ca hoặc người không thể liên lạc.
- Kênh bridge có phương thức truy cập độc lập với chat chính.

Không dùng một danh sách số điện thoại cũ được lưu trong một chat room làm phương án duy nhất. Danh bạ khẩn cấp phải có owner, quyền truy cập giới hạn và lịch xác minh.

### Khi voice call không phù hợp

Nếu đội trực ở nơi không thể nhận cuộc gọi hoặc mạng thoại không ổn định, chọn phương án khác đã kiểm thử như thiết bị paging độc lập, provider thứ hai hoặc contact center. Không giả định SMS sẽ luôn tới nhanh hơn push; đo delivery thực tế theo carrier và khu vực.

## 11. Theo dõi sức khỏe của các kênh liên lạc

Kênh dự phòng cũng cần được giám sát. Một đường liên lạc không được thử trong nhiều tháng có thể đã hỏng do token hết hạn, số điện thoại đổi hoặc provider thay đổi API.

### Metric cần theo dõi

- Notification send attempts và send failures theo channel.
- Queue length và queue age theo priority.
- Provider latency và tỷ lệ 429/5xx.
- Delivery receipt success nếu provider hỗ trợ.
- P0/P1 acknowledgement latency.
- Fallback activation count.
- Escalation count và unreachable on-call rate.
- Synthetic notification test success.
- Roster freshness và số contact chưa xác minh.
- Số notification bị dropped hoặc gộp theo priority.

Phân biệt các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| Enqueued | Notification đã vào queue. |
| Sent/accepted | Sender hoặc provider chấp nhận request. |
| Delivered | Có bằng chứng provider giao tới endpoint/thiết bị theo khả năng hỗ trợ. |
| Acknowledged | Người trực nhận trách nhiệm xử lý. |
| Resolved | Incident hoặc alert được xác nhận kết thúc. |

Accepted không đồng nghĩa delivered; delivered không đồng nghĩa acknowledged.

### Synthetic test cho fallback

Một test định kỳ nên:

- Gửi thông báo có nhãn TEST tới receiver test.
- Kiểm tra primary channel.
- Kiểm tra fallback theo lịch đã duyệt.
- Xác nhận acknowledgement từ endpoint hoặc người thử nghiệm.
- Đo thời gian từng chặng.
- Cảnh báo qua đường độc lập nếu test thất bại.

Không gửi synthetic page production tới toàn đội trực ngoài lịch diễn tập. Test cần có recipient riêng và nhận diện rõ để không bị hiểu nhầm là incident.

## 12. Bảo vệ đường khẩn cấp khỏi lạm dụng

Emergency channel có quyền đánh thức con người và có thể phát sinh chi phí. Nếu ai cũng có thể kích hoạt, nó sẽ trở thành một kênh spam khác.

Kiểm soát nên có:

- Quyền kích hoạt giới hạn cho incident commander hoặc vai trò được ủy quyền.
- P0/P1 criteria rõ ràng.
- Audit người kích hoạt, thời điểm, incident ID và recipient.
- Rate limit theo incident identity nhưng không chặn escalation hợp lệ.
- Xác thực người gọi hoặc người gửi thông điệp.
- Quy trình cập nhật danh bạ và thu hồi quyền.
- Nội dung tối thiểu, không chứa secret hoặc dữ liệu cá nhân không cần thiết.
- Rà soát sau mỗi lần kích hoạt ngoài kế hoạch.

Nếu dùng provider voice/SMS bên ngoài, giới hạn quota và theo dõi chi phí bất thường. Bảo vệ API key, số gọi ra và danh sách recipient như các tài sản nhạy cảm.

## 13. Khôi phục sau khi kênh chính quá tải

Khi primary provider hoặc chat channel phục hồi, không nên đẩy toàn bộ backlog cũ ra cùng lúc. Điều đó có thể tạo một đợt flood thứ hai.

Quy trình khôi phục:

1. Xác minh provider và API đã ổn định qua synthetic test.
2. Xác nhận queue đang giảm và lỗi gửi không còn tăng.
3. Loại bỏ hoặc gộp notification đã hết giá trị theo policy.
4. Giữ incident summary và các alert P0/P1 chưa được acknowledge.
5. Replay có kiểm soát các event cần thiết; không gửi lại mọi bản sao.
6. Đồng bộ trạng thái incident giữa emergency channel và primary channel.
7. Thông báo rõ kênh nào là nguồn cập nhật chính sau khi phục hồi.
8. Đóng phone bridge hoặc phone tree theo quyết định của incident commander.
9. Kiểm tra provider quota, token và rate limit.
10. Ghi lại thời gian gián đoạn và các page bị trễ hoặc thất lạc.

### Tránh retry storm khi provider phục hồi

- Dùng exponential backoff và jitter.
- Giới hạn tốc độ replay.
- Ưu tiên incident còn mở và page chưa acknowledge.
- Dùng idempotency key để tránh tạo notification trùng.
- Theo dõi queue age thay vì chỉ queue length.
- Có dead-letter queue cho event không thể gửi.
- Không để retry của P3 chiếm capacity P0/P1.

## 14. Ví dụ diễn tập alert storm

**Mục tiêu:** xác minh P0 vẫn tới được người trực khi chat provider chính bị rate limit bởi nhiều alert P2/P3.

**Phạm vi:**

- Chỉ dùng staging và receiver test.
- Sinh alert tổng hợp với experiment ID.
- Không dùng workspace hoặc phone number production nếu chưa được phê duyệt.
- Giới hạn tốc độ và số lượng notification.

**Kịch bản:**

1. Bắt đầu từ baseline bình thường và xác nhận synthetic primary test thành công.
2. Tạo một đợt alert P2/P3 trong giới hạn đã định để mô phỏng flood.
3. Mô phỏng chat provider trả rate limit cho receiver test.
4. Phát một page P0 giả lập có incident ID riêng.
5. Xác nhận P2/P3 được group/digest hoặc trì hoãn.
6. Xác nhận P0 được ưu tiên qua reserved capacity hoặc fallback độc lập.
7. Acknowledge trên paging test và xác nhận escalation dừng đúng policy.
8. Gỡ fault, khôi phục provider và replay backlog có kiểm soát.
9. Xác minh không có duplicate incident hoặc notification ngoài scope.
10. Ghi lại queue age, delivery time, acknowledgement time và fallback activation.

### Tiêu chí thành công

- P0 được gửi trong thời hạn mục tiêu.
- P2/P3 không chiếm hết capacity khẩn cấp.
- Fallback hoạt động khi primary channel lỗi.
- Acknowledgement đồng bộ và escalation dừng đúng.
- Không có recipient hoặc hệ thống ngoài phạm vi bị ảnh hưởng.
- Backlog được xử lý sau phục hồi mà không tạo storm mới.

Các mốc và số lượng phải được phê duyệt theo năng lực môi trường thử nghiệm. Không tạo flood trên provider hoặc workspace production để kiểm tra giới hạn.

## 15. Checklist trước khi đưa emergency path vào vận hành

- [ ] Có định nghĩa alert storm và tiêu chí xác định primary channel quá tải.
- [ ] Phân biệt notification overload với incident blast radius.
- [ ] Có ba lớp liên lạc: primary, backup paging và out-of-band.
- [ ] Dependency map xác nhận failure domain độc lập.
- [ ] P0/P1 được ưu tiên; P2/P3 có thể group hoặc digest.
- [ ] Có capacity hoặc queue riêng cho emergency notification.
- [ ] Queue age, send failure, provider rate limit và delivery latency được theo dõi.
- [ ] Có điều kiện kích hoạt fallback rõ ràng.
- [ ] Có primary, secondary, incident commander và contact tree cập nhật.
- [ ] Có acknowledgement và escalation timeout.
- [ ] Có bridge hoặc phương thức điều phối độc lập với chat chính.
- [ ] Emergency channel được bảo vệ bằng quyền kích hoạt và audit.
- [ ] Synthetic test kiểm tra cả primary và fallback.
- [ ] Đã diễn tập provider outage, queue overload và không có acknowledgement.
- [ ] Có quy trình replay backlog và khôi phục không tạo storm mới.
- [ ] Runbook nêu rõ owner, người có quyền dừng và cách đóng emergency channel.

## Kết luận

Đường liên lạc khẩn cấp chỉ hữu ích khi vẫn hoạt động lúc kênh chính quá tải hoặc mất khả năng gửi. Hãy phân loại P0/P1/P2/P3, bảo vệ capacity cho page quan trọng, group và digest thông báo ít ưu tiên, đồng thời duy trì một phương thức dự phòng khác failure domain với primary. Đặt điều kiện kích hoạt, acknowledgement, escalation và phone tree rõ ràng; giám sát cả delivery lẫn khả năng con người nhận trách nhiệm; và diễn tập quá tải trong môi trường được phép. Sau khi kênh chính phục hồi, replay backlog có kiểm soát để tránh tạo thêm một alert storm.
