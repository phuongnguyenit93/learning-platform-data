# Xử lý tác vụ nền, thông điệp đang nhận và công việc chưa hoàn tất

Khi một ứng dụng hoặc worker cần dừng để triển khai phiên bản mới, thu hẹp quy mô hoặc chuyển sang máy khác, công việc đang chạy chưa chắc đã kết thúc. Một consumer có thể đang xử lý message, worker có thể đang tạo báo cáo dài, scheduler có thể vừa khởi chạy một job định kỳ, hoặc một tác vụ có thể đã ghi dữ liệu nhưng chưa xác nhận hoàn tất với hàng đợi.

Nếu tiến trình bị dừng đột ngột, công việc có thể bị mất, chạy trùng, để lại trạng thái dở dang hoặc tiếp tục bị xử lý bởi cả instance cũ lẫn instance mới. Vì vậy, dừng và thay thế là một phần của vòng đời triển khai cần được thiết kế như một quy trình có kiểm soát.

Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, graceful shutdown bảo đảm instance ngừng nhận công việc mới, xử lý hoặc bàn giao công việc đang thực hiện, lưu trạng thái cần thiết và giải phóng tài nguyên trước khi kết thúc. Instance thay thế chỉ nên nhận việc theo chính sách đã xác định, tránh khoảng trống xử lý và tránh hai worker cùng thực hiện một tác vụ ngoài ý muốn.

## 1. Vì sao dừng worker cần được kiểm soát?

Một tiến trình web thường có request ngắn, nhưng worker nền có thể giữ công việc trong vài giây, vài phút hoặc lâu hơn. Ví dụ:

- Consumer đang xử lý một message thanh toán hoặc cập nhật trạng thái đơn hàng.
- Worker đang tạo file báo cáo từ hàng triệu bản ghi.
- Job đang đồng bộ dữ liệu giữa hai hệ thống.
- Tác vụ đang gọi API bên ngoài và chờ phản hồi.
- Scheduler vừa phát một job định kỳ và worker đang thực hiện.
- Consumer đã ghi kết quả vào database nhưng chưa commit offset hoặc ack message.
- Worker đã nhận lease cho một tác vụ nhưng chưa hoàn tất hoặc gia hạn lease.

Một lệnh dừng process có thể cắt ngang bất kỳ bước nào trong số đó. Hệ quả phụ thuộc vào thời điểm dừng:

| Thời điểm bị dừng | Rủi ro |
|---|---|
| Trước khi nhận việc | Thường chỉ cần ngừng nhận việc mới |
| Sau khi nhận nhưng trước khi bắt đầu | Message hoặc task có thể bị giữ đến hết lease/visibility timeout |
| Trong lúc xử lý | Tác vụ có thể phải chạy lại từ đầu hoặc từ checkpoint |
| Sau khi tạo tác dụng phụ nhưng trước khi ack | Tác vụ có thể chạy lại và tạo tác dụng phụ trùng |
| Sau khi ack nhưng trước khi lưu kết quả bền vững | Công việc có thể mất mà hàng đợi không giao lại |
| Trong lúc ghi checkpoint | Trạng thái có thể không nhất quán nếu checkpoint không nguyên tử |

Một quy trình shutdown tốt phải xác định được điểm an toàn để dừng, cách xử lý công việc chưa hoàn tất và điều kiện để instance thay thế tiếp tục.

## 2. Vòng đời của một worker khi shutdown

Có thể mô hình hóa vòng đời dừng một worker bằng các trạng thái:

1. **Serving:** nhận và xử lý công việc bình thường.
2. **Quiescing:** bắt đầu rút khỏi phục vụ, readiness chuyển false và không nhận thêm việc mới.
3. **Draining:** hoàn tất các request, message hoặc task đang chạy trong giới hạn thời gian.
4. **Checkpointing/Handing off:** lưu tiến độ hoặc trả công việc chưa hoàn tất về cơ chế phân phối.
5. **Closing:** flush telemetry, đóng connection và giải phóng tài nguyên.
6. **Stopped:** process đã kết thúc.

~~~mermaid
stateDiagram-v2
    [*] --> Serving
    Serving --> Quiescing: Nhận tín hiệu shutdown
    Quiescing --> Draining: Ngừng nhận việc mới
    Draining --> Checkpointing: Hoàn tất hoặc đến deadline
    Checkpointing --> Closing: Lưu tiến độ / trả việc
    Closing --> Stopped: Đóng tài nguyên
    Draining --> Closing: Không còn việc đang chạy
    Stopped --> [*]
~~~

Trạng thái Quiescing và Draining có ý nghĩa khác nhau. Quiescing ngăn công việc mới đi vào instance. Draining cho phép công việc đã nhận được hoàn tất. Nếu chỉ chuyển readiness false nhưng consumer vẫn tiếp tục poll queue, worker vẫn có thể nhận message mới. Ngược lại, nếu chỉ dừng poll nhưng không xử lý các message đang giữ, chúng có thể bị timeout và giao lại trong khi worker cũ vẫn còn chạy.

## 3. Các nguyên nhân kích hoạt shutdown hoặc replacement

Shutdown có thể xuất hiện trong nhiều tình huống:

- Rolling update triển khai artifact mới.
- Scale down khi autoscaler giảm số replica.
- Node drain để bảo trì hoặc nâng cấp cluster.
- Pod eviction do thiếu tài nguyên hoặc chính sách điều phối.
- Thay đổi cấu hình yêu cầu restart.
- Chuyển workload sang node pool, vùng hoặc cluster khác.
- Dừng dịch vụ hoặc decommission.
- Process nhận SIGTERM hoặc tín hiệu tương đương.
- Process bị crash, OOM kill, mất node hoặc mất kết nối đột ngột.

Graceful shutdown chỉ có thể xử lý những tình huống tiến trình còn thời gian thực thi logic kết thúc. Với crash, mất điện hoặc SIGKILL, mã shutdown không chạy. Vì vậy, độ tin cậy còn phụ thuộc vào cơ chế bền vững của queue, lease, checkpoint, idempotency và khả năng khôi phục sau khi worker biến mất.

Không nên xem graceful shutdown là cơ chế duy nhất bảo vệ công việc. Hệ thống phải chịu được việc một worker biến mất bất ngờ ở bất kỳ thời điểm nào.

## 4. Trình tự shutdown an toàn

Một trình tự tổng quát cho worker hoặc consumer:

~~~mermaid
flowchart TD
    A[Nhận tín hiệu shutdown] --> B[Đánh dấu Quiescing]
    B --> C[Readiness false / ngừng nhận việc mới]
    C --> D[Pause poll hoặc cancel consumer]
    D --> E[Theo dõi công việc đang chạy]
    E --> F{Có thể hoàn tất trước deadline?}
    F -->|Có| G[Hoàn tất tác vụ và lưu kết quả]
    F -->|Không| H[Checkpoint hoặc trả việc an toàn]
    G --> I[Ack/commit sau khi kết quả bền vững]
    H --> J[Release lease / Nack / để hết visibility timeout]
    I --> K[Flush và đóng tài nguyên]
    J --> K
    K --> L[Process exit]
~~~

### Bước 1: Nhận tín hiệu và đặt deadline

Khi nhận SIGTERM hoặc lệnh shutdown từ supervisor, ứng dụng ghi nhận thời điểm bắt đầu và deadline cuối cùng. Mọi bước tiếp theo cần dùng chung deadline để tránh một thành phần chờ vô hạn.

### Bước 2: Ngừng nhận công việc mới

Tùy loại workload:

- API: readiness chuyển false để ngừng nhận request mới.
- Message consumer: pause partition, cancel subscription hoặc dừng poll.
- Queue worker: ngừng lấy job mới.
- Scheduler: ngừng phát job mới hoặc ngừng nhận lịch mới.
- Worker dùng lease: không gia hạn lease cho công việc mới và không nhận thêm lease.

Chỉ readiness false không tự động dừng consumer. Ứng dụng cần gọi đúng API của queue hoặc broker để ngừng nhận việc mới.

### Bước 3: Chờ công việc đang chạy

Theo dõi số task đang thực hiện, thời gian còn lại và khả năng hoàn tất trước deadline. Nếu task có thể kết thúc trong giới hạn, cho phép nó hoàn tất.

### Bước 4: Lưu kết quả hoặc checkpoint

Kết quả cần được ghi bền vững trước khi xác nhận message hoàn tất. Nếu công việc quá dài, lưu checkpoint ở một ranh giới an toàn để worker khác có thể tiếp tục.

### Bước 5: Ack, commit hoặc trả công việc

Chỉ xác nhận hoàn tất sau khi kết quả đã được lưu an toàn. Nếu không thể hoàn tất, dùng cơ chế requeue, nack, release lease hoặc để visibility timeout hết theo semantics của hệ thống.

### Bước 6: Đóng tài nguyên

Flush log và metric, đóng connection, dừng thread pool, hủy timer và giải phóng file handle. Sau đó process mới kết thúc.

## 5. Ngừng nhận message mới mà không làm mất message đang giữ

Message consumer thường có hai nhóm trạng thái:

- Message đã được broker giao cho consumer nhưng chưa xác nhận.
- Message chưa được giao hoặc vẫn còn trong queue/partition.

Khi shutdown, cần dừng nhận nhóm thứ hai trước, rồi xử lý nhóm thứ nhất. Tùy broker, thao tác có thể là cancel subscription, pause fetch, pause partition hoặc dừng consumer loop.

### Consumer cancel và pause

**Cancel subscription** thường ngăn broker giao thêm delivery mới cho consumer, trong khi các delivery đã được giao vẫn cần được xử lý hoặc trả lại. **Pause** có thể ngăn fetch hoặc xử lý từ một partition nhưng giữ consumer session hoạt động. Semantics cụ thể phụ thuộc broker và client library.

Một worker cần biết:

- Lệnh pause/cancel có hiệu lực ngay hay có độ trễ?
- Có message nào đang trên đường truyền hoặc đã nằm trong local buffer không?
- Số message in-flight tối đa là bao nhiêu?
- Client có tiếp tục heartbeat trong lúc drain không?
- Consumer group có rebalance khi một consumer dừng không?
- Khi consumer đóng kết nối, message chưa ack được giao lại khi nào?

Không nên giả định gọi pause đồng nghĩa không còn message mới xuất hiện trong local buffer. Worker cần tính cả các message đã được fetch nhưng chưa bắt đầu xử lý.

### Prefetch và concurrency

Prefetch giới hạn số message được broker giao trước khi consumer xác nhận. Giá trị quá cao khiến worker giữ nhiều message in-flight khi shutdown, kéo dài drain và tăng khả năng redelivery. Giá trị quá thấp có thể giảm throughput.

Concurrency cũng cần giới hạn theo capacity của database và dependency. Khi shutdown, số tác vụ đang chạy có thể lớn hơn số thread đang hoạt động nếu có queue nội bộ. Cần dừng cả việc đưa message từ buffer nội bộ vào xử lý mới.

## 6. Ack, commit và thứ tự ghi kết quả

Thời điểm xác nhận message quyết định rủi ro mất hoặc chạy trùng công việc.

### At-most-once

Nếu xác nhận trước khi xử lý, message thường không được giao lại sau khi worker crash. Cách này tránh xử lý trùng nhưng có thể mất công việc nếu process dừng sau ack và trước khi hoàn tất.

### At-least-once

Nếu chỉ xác nhận sau khi kết quả đã được ghi bền vững, message có thể được giao lại khi worker crash trước ack. Điều này tránh mất công việc trong nhiều trường hợp nhưng có thể xử lý trùng. Consumer cần idempotency hoặc cơ chế deduplication.

### Exactly-once

Một số broker và hệ thống streaming cung cấp semantics exactly-once trong phạm vi transaction hoặc luồng được hỗ trợ. Điều đó không tự động bảo đảm một tác dụng phụ bên ngoài như gửi email, gọi payment gateway hoặc ghi vào một database khác chỉ xảy ra đúng một lần.

Cần xác định phạm vi bảo đảm cụ thể và thiết kế idempotency cho tác dụng phụ xuyên hệ thống.

| Cách xác nhận | Lợi ích | Rủi ro |
|---|---|---|
| Ack trước khi xử lý | Giảm khả năng xử lý trùng | Có thể mất công việc |
| Ack sau khi lưu kết quả | Hạn chế mất message | Có thể chạy lại nếu crash trước ack |
| Transaction kết hợp kết quả và offset/ack | Giảm cửa sổ không nhất quán trong phạm vi hỗ trợ | Phụ thuộc broker, database và transaction boundary |
| Ack theo checkpoint | Hỗ trợ công việc dài và xử lý theo lô | Cần checkpoint đúng thứ tự và có thể tiếp tục an toàn |

Nguyên tắc thường dùng là: kết quả nghiệp vụ phải được ghi bền vững trước khi message được xác nhận hoàn tất, trừ khi hệ thống có một transaction atomic bao trùm cả hai thao tác.

### Kafka và offset khi xử lý song song

Với hệ thống log/partition như Kafka, consumer commit offset là vị trí tiếp theo sẽ đọc. Nếu xử lý song song nhiều record trong cùng partition, không được commit vượt qua record chưa hoàn tất ở phía trước. Ví dụ, record offset 105 đã xong nhưng 104 vẫn đang xử lý; commit vị trí 106 có thể khiến lần khởi động sau bỏ qua 104.

Một cách an toàn là chỉ commit offset cao nhất mà mọi record trước nó trong partition đã hoàn tất liên tục. Có thể giữ completion map theo partition hoặc giới hạn xử lý tuần tự trong từng partition. Khi shutdown, dừng fetch, đợi các record đã nhận hoàn tất, rồi commit vị trí liên tục an toàn.

Khi rebalance, consumer có thể bị thu hồi partition trước khi drain xong. Cần dùng rebalance listener hoặc callback tương ứng để dừng xử lý, hoàn tất/commit phần an toàn và giải phóng ownership đúng thời hạn.

## 7. Xử lý tác vụ đang chạy và công việc dài

Một job có thể dài hơn thời gian shutdown cho phép. Không thể giả định mọi tác vụ sẽ hoàn tất trước khi process bị kết thúc.

Có ba chiến lược chính:

### Hoàn tất trong thời gian cho phép

Phù hợp với task ngắn, có thời gian xử lý tối đa rõ ràng. Worker ngừng nhận việc mới và chờ task hiện tại hoàn tất.

### Checkpoint và tiếp tục

Phù hợp với batch lớn, export, đồng bộ dữ liệu hoặc tính toán dài. Tác vụ lưu tiến độ ở các ranh giới an toàn, ví dụ sau mỗi batch đã commit.

Checkpoint nên chứa:

- Task ID và version của thuật toán.
- Input hoặc tham chiếu input bất biến.
- Vị trí đã hoàn tất, ví dụ page token, record ID hoặc batch number.
- Kết quả đã commit và checksum nếu cần.
- Thời điểm cập nhật và owner/lease hiện tại.
- Version schema hoặc format cần để tiếp tục.

Checkpoint phải được ghi nguyên tử hoặc có version để worker mới không đọc trạng thái nửa ghi. Không nên lưu checkpoint trước khi tác dụng phụ của batch đã được commit nếu việc chạy lại batch có thể tạo dữ liệu trùng.

### Hủy và đưa về hàng đợi

Nếu task không thể tiếp tục an toàn hoặc không đủ thời gian, worker yêu cầu hủy tại điểm kiểm tra an toàn, giải phóng lease hoặc trả task về queue. Hệ thống phân phối sẽ giao lại cho worker khác theo retry policy.

Hủy cần có tính hợp tác. Một tác vụ không thể bị dừng an toàn giữa một transaction hoặc thao tác ghi không thể đảo ngược; nó cần kiểm tra cancellation token ở ranh giới phù hợp.

## 8. Idempotency và chống xử lý trùng

Trong hệ thống at-least-once, retry và redelivery là điều bình thường. Worker có thể hoàn tất tác dụng phụ nhưng crash trước ack; message được giao lại và thao tác lặp.

**Idempotency** nghĩa là thực hiện cùng một yêu cầu nhiều lần vẫn cho kết quả nghiệp vụ tương đương với thực hiện một lần.

Một số cách triển khai:

- Dùng message ID hoặc task ID làm idempotency key.
- Lưu bảng inbox/deduplication có unique constraint.
- Dùng upsert hoặc transaction để kiểm tra trạng thái đã xử lý.
- Thiết kế thao tác cập nhật theo trạng thái mong muốn thay vì cộng/trừ không kiểm soát.
- Gửi yêu cầu đến API bên ngoài kèm idempotency key nếu nhà cung cấp hỗ trợ.
- Ghi kết quả và trạng thái xử lý trong cùng transaction khi có thể.

Ví dụ, worker nhận message tạo hóa đơn với ID INV-2048. Trước khi tạo hóa đơn, nó kiểm tra bảng processed_messages. Nếu ID đã tồn tại, worker không tạo hóa đơn lần nữa và có thể xác nhận message. Nếu chưa tồn tại, worker tạo hóa đơn và ghi message ID trong cùng transaction.

Deduplication cần giữ dữ liệu đủ lâu để bao phủ thời gian retry, replay và khôi phục. Nếu xóa bản ghi dedup quá sớm, một message cũ có thể tạo tác dụng phụ lặp lại.

## 9. Lease, visibility timeout và quyền sở hữu task

Nhiều hệ thống queue hoặc task scheduler giao công việc bằng lease hoặc visibility timeout. Worker nhận một task trong khoảng thời gian nhất định; nếu không hoàn tất hoặc không gia hạn, hệ thống có thể giao task cho worker khác.

Ví dụ, worker A nhận task T với lease 60 giây. Nếu xử lý kéo dài hơn, worker A phải heartbeat hoặc gia hạn lease. Nếu worker A dừng và lease hết hạn, worker B có thể nhận lại task.

### Rủi ro khi lease hết hạn trong lúc worker cũ vẫn chạy

Nếu worker A bị pause lâu do GC hoặc network partition, lease có thể hết hạn trong khi A vẫn tiếp tục xử lý. Worker B nhận task và cùng chạy. Lúc này hai worker có thể tạo tác dụng phụ đồng thời.

Các biện pháp:

- Heartbeat/renew lease theo chu kỳ có khoảng dự phòng.
- Dừng xử lý nếu không gia hạn được lease.
- Dùng fencing token hoặc monotonically increasing generation để hệ thống đích từ chối thao tác từ owner cũ.
- Dùng idempotency key để chống tác dụng phụ trùng.
- Đặt thời gian xử lý tối đa và checkpoint tại ranh giới an toàn.

Lease đơn thuần không phải khóa tuyệt đối. Một worker cũ có thể tiếp tục chạy sau khi mất lease nếu không kiểm tra quyền sở hữu trước thao tác ghi.

### Bàn giao lease khi replacement

Nếu nền tảng hỗ trợ release lease, worker cũ có thể chủ động nhả lease sau khi lưu checkpoint. Worker mới nhận task và tiếp tục từ checkpoint. Nếu process crash, hệ thống chờ lease hết hạn rồi giao lại. Cần tính thời gian lease vào thời gian phục hồi và tránh đặt lease quá dài khiến task bị treo lâu.

## 10. Scheduler và tác vụ định kỳ

Scheduler có thêm rủi ro: khi thay thế instance, lịch có thể được kích hoạt bởi cả instance cũ và mới.

Ví dụ, hai replica cùng chạy cron job gửi báo cáo lúc 02:00. Nếu không có coordination, cả hai có thể tạo báo cáo hai lần.

Một số cách kiểm soát:

- Dùng scheduler tập trung hoặc một leader được bầu.
- Dùng distributed lock/lease có TTL để chỉ một owner phát job.
- Gắn execution ID duy nhất cho mỗi lần chạy theo lịch.
- Lưu trạng thái job trong kho bền vững.
- Xác định chính sách overlap: bỏ qua, chờ, hoặc cho phép chạy song song.
- Xác định chính sách misfire khi scheduler không hoạt động đúng thời điểm.
- Dùng fencing token để owner cũ không ghi sau khi mất quyền.

Không nên chỉ dựa vào biến trong bộ nhớ để đánh dấu “job đã chạy”. Trạng thái đó mất khi process restart và không phối hợp được giữa nhiều replica.

### Shutdown scheduler

Khi shutdown:

1. Ngừng lập lịch hoặc phát job mới.
2. Không nhận thêm trigger mới từ timer.
3. Chờ job đang chạy hoặc yêu cầu checkpoint/cancel.
4. Lưu trạng thái lần chạy và lần tiếp theo.
5. Giải phóng leader lease hoặc lock theo đúng protocol.
6. Đóng scheduler sau khi trạng thái đã bền vững.

Nếu scheduler và worker tách biệt, dừng scheduler không có nghĩa phải dừng worker ngay. Cần xác định component nào sở hữu từng phần của vòng đời.

## 11. Thay thế worker trong rolling update

Trong rolling update, instance mới có thể khởi động trước khi instance cũ dừng. Cả hai có thể cùng tham gia consumer group hoặc nhận task. Điều này giúp duy trì capacity nhưng tạo khoảng chồng lấn cần quản lý.

Một trình tự tham khảo:

1. Triển khai worker mới với cùng hợp đồng message và schema tương thích.
2. Xác minh worker mới khởi động, cấu hình và dependency hợp lệ.
3. Đăng ký worker mới vào nhóm tiêu thụ theo chính sách.
4. Đánh dấu worker cũ quiescing và ngừng nhận task mới.
5. Drain message/task đang chạy trên worker cũ.
6. Commit offset/ack hoặc checkpoint các công việc hoàn tất.
7. Trả lại công việc chưa hoàn tất và giải phóng lease.
8. Xác minh worker mới tiếp tục xử lý bình thường.
9. Dừng worker cũ và theo dõi queue lag, retry, DLQ và lỗi nghiệp vụ.

Không phải hệ thống nào cũng nên để worker cũ và mới cùng consume. Nếu message schema hoặc hành vi xử lý không tương thích, cần triển khai theo giai đoạn, nâng cấp consumer trước hoặc dùng routing theo version.

### Tương thích message trong thời gian chuyển tiếp

Producer có thể phát message theo schema mới trong khi worker cũ vẫn còn hoạt động. Cần áp dụng thay đổi schema theo hướng mở rộng tương thích:

- Thêm trường tùy chọn với mặc định hợp lý.
- Giữ khả năng đọc message cũ trong thời gian chuyển tiếp.
- Không đổi ý nghĩa hoặc kiểu dữ liệu của trường hiện có một cách đột ngột.
- Chỉ ngừng hỗ trợ schema cũ sau khi mọi producer/consumer đã chuyển.
- Kiểm tra message tồn đọng trong queue trước khi loại bỏ consumer cũ.

Nếu cần thay đổi phá vỡ tương thích, có thể dùng versioned topic/queue hoặc routing theo message version, kèm kế hoạch drain queue cũ.

## 12. Retry, dead-letter queue và poison message

Khi worker dừng giữa chừng, message có thể được giao lại. Không phải mọi lỗi đều nên retry ngay hoặc vô hạn.

Phân loại lỗi:

- **Transient:** timeout mạng, dependency tạm thời không sẵn sàng; có thể retry với backoff.
- **Permanent:** dữ liệu không hợp lệ hoặc không được hỗ trợ; retry không giải quyết được.
- **Poison message:** message luôn làm consumer lỗi hoặc crash.
- **Shutdown interruption:** worker chủ động dừng trước khi hoàn tất; nên trả lại công việc theo cơ chế an toàn, không tính như lỗi nghiệp vụ thông thường nếu broker hỗ trợ phân biệt.

Retry policy cần giới hạn số lần, có exponential backoff và jitter. Khi vượt giới hạn, chuyển message vào dead-letter queue (DLQ) hoặc trạng thái lỗi cần xử lý thủ công.

DLQ cần có quy trình vận hành:

- Lưu lý do lỗi và số lần thử.
- Giữ correlation ID, message ID và thông tin nguồn.
- Không lưu secret hoặc dữ liệu nhạy cảm không cần thiết.
- Có công cụ kiểm tra, sửa dữ liệu và replay có kiểm soát.
- Theo dõi DLQ depth và tuổi message cũ nhất.
- Tránh replay toàn bộ message lỗi vào production mà chưa phân loại.

## 13. Quản lý deadline shutdown và termination grace period

Nền tảng thường cấp một khoảng thời gian hữu hạn để process kết thúc. Nếu worker không dừng trước deadline, supervisor có thể gửi SIGKILL hoặc cưỡng bức xóa container.

Cần lập ngân sách thời gian:

- Thời gian ngừng nhận việc mới.
- Thời gian propagation để routing/consumer group cập nhật.
- Thời gian tối đa cho task đang chạy.
- Thời gian checkpoint hoặc trả message.
- Thời gian flush telemetry và đóng kết nối.
- Khoảng dự phòng cho scheduler và hệ điều hành.

Tổng thời gian cần nhỏ hơn termination grace period. Nếu task có thể chạy hàng giờ, không thể giữ container sống hàng giờ chỉ để chờ; cần checkpoint, pause/resume hoặc chuyển task sang một execution system bền vững.

### Ví dụ Kubernetes

Kubernetes gửi tín hiệu TERM đến process trong container khi Pod bị kết thúc. Nếu có lifecycle preStop hook, hook được thực hiện trước khi gửi TERM và thời gian chạy hook cũng nằm trong termination grace period. Ứng dụng vẫn cần xử lý TERM đúng cách và không phụ thuộc hoàn toàn vào hook.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-worker
spec:
  replicas: 3
  selector:
    matchLabels:
      app: invoice-worker
  template:
    metadata:
      labels:
        app: invoice-worker
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: worker
          image: registry.example/invoice-worker:3.2.0
          lifecycle:
            preStop:
              exec:
                command: ["/app/worker", "quiesce"]
~~~

Đây là manifest minh họa. Lệnh quiesce phải là chức năng thực sự của ứng dụng; nó có thể đánh dấu worker ngừng nhận việc mới và chờ propagation. Thời gian preStop tiêu thụ một phần grace period, vì vậy cần tính toán tổng thời gian. Nếu hook và process cùng thực hiện logic shutdown, cần bảo đảm thao tác idempotent.

Ứng dụng nên bắt SIGTERM, ngừng poll/consume, drain trong thời gian còn lại, checkpoint hoặc release công việc chưa hoàn tất, flush telemetry và đóng tài nguyên. Khi hết grace period, process có thể bị buộc kết thúc; mọi tác vụ chưa hoàn tất phải có cơ chế phục hồi độc lập với shutdown hook.

PodDisruptionBudget có thể hạn chế số Pod bị gián đoạn trong một số voluntary disruption, nhưng không bảo vệ khỏi crash, node failure hoặc mọi loại eviction. Nó cũng không thay thế cơ chế xử lý in-flight work.

## 14. Quan sát quá trình drain và replacement

Không thể biết shutdown an toàn chỉ bằng việc Pod đã biến mất. Cần đo trạng thái công việc trước, trong và sau khi thay thế.

Metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| worker_inflight_tasks | Số task đang được xử lý |
| consumer_unacked_messages | Số message đã giao nhưng chưa ack |
| consumer_pause_duration_seconds | Thời gian consumer ngừng nhận việc mới |
| shutdown_duration_seconds | Tổng thời gian từ tín hiệu đến process exit |
| drain_duration_seconds | Thời gian hoàn tất hoặc bàn giao in-flight work |
| task_checkpoint_total | Số tác vụ đã lưu checkpoint |
| task_requeue_total | Số tác vụ được trả lại hàng đợi |
| task_retry_total | Số lần retry |
| task_duplicate_suppressed_total | Số lần idempotency/dedup ngăn xử lý trùng |
| lease_expiration_total | Số lease hết hạn |
| queue_oldest_message_age | Tuổi của message cũ nhất |
| dead_letter_queue_depth | Số message trong DLQ |

Log nên ghi nhận:

- Shutdown reason và deadline.
- Worker ID, release ID và instance ID.
- Số task đang chạy lúc bắt đầu drain.
- Task nào hoàn tất, checkpoint, retry hoặc release.
- Offset/partition hoặc message ID ở mức phù hợp.
- Kết quả đóng connection và flush telemetry.

Không đưa payload nhạy cảm, token hoặc dữ liệu cá nhân vào log. Dùng correlation ID và message ID để truy vết qua các thành phần.

### Chỉ số sau replacement

Sau khi worker mới nhận việc, theo dõi:

- Queue lag và tuổi message cũ nhất.
- Throughput và tỷ lệ hoàn tất.
- Error rate, retry rate và DLQ depth.
- Số task bị chạy lại hoặc dedup.
- Consumer group rebalance và partition assignment.
- Thời gian từ lúc worker cũ ngừng nhận việc đến lúc worker mới xử lý bình thường.

Một replacement thành công khi công việc tiếp tục tiến triển, không có mất dữ liệu và các tác dụng phụ trùng được kiểm soát.

## 15. Ví dụ thực tế: thay thế invoice-worker

Giả sử invoice-worker tiêu thụ message InvoiceRequested từ queue. Mỗi message chứa invoice ID và thông tin tham chiếu đến đơn hàng. Worker đọc dữ liệu, tạo file hóa đơn, lưu file vào object storage và cập nhật trạng thái trong database.

**Trạng thái bình thường:** worker nhận message, kiểm tra invoice ID, tạo file vào object storage bằng một object key xác định, ghi trạng thái hoàn tất trong transaction phù hợp rồi ack message.

**Bắt đầu replacement:** hệ thống triển khai phiên bản mới. Worker cũ nhận SIGTERM, chuyển sang Quiescing, ngừng nhận message mới và hủy các poll đang chờ.

**Drain:** worker cũ có hai message đang xử lý. Một message đã tạo file và ghi trạng thái database; worker commit kết quả rồi ack. Message còn lại đang tải dữ liệu lớn. Nếu có đủ thời gian, worker hoàn tất; nếu không, nó lưu checkpoint ở ranh giới batch và release/requeue message theo semantics của queue.

**Worker mới tiếp nhận:** phiên bản mới nhận message chưa hoàn tất. Nó kiểm tra invoice ID và trạng thái xử lý. Nếu file đã tồn tại và database đã ghi hoàn tất, idempotency check ngăn tạo hóa đơn lần hai. Nếu task có checkpoint hợp lệ, worker tiếp tục từ batch chưa hoàn tất.

**Xác minh:** nhóm theo dõi queue depth, tuổi message, retry, DLQ, tỷ lệ hóa đơn hoàn tất và số tác vụ dedup. Khi các chỉ số ổn định, replacement được xem là hoàn tất.

Ví dụ này cho thấy ack, checkpoint và idempotency phải được thiết kế cùng nhau. Chỉ drain process mà không kiểm soát trạng thái message vẫn có thể gây mất hoặc trùng công việc.

## 16. Những lỗi thường gặp

- **Chỉ đánh dấu readiness false:** worker vẫn tiếp tục poll queue và nhận task mới.
- **Dừng process ngay khi nhận SIGTERM:** message đang xử lý bị giao lại hoặc tác vụ dài bị cắt ngang.
- **Ack trước khi lưu kết quả:** công việc có thể mất nếu process dừng giữa hai thao tác.
- **Lưu kết quả rồi ack không có idempotency:** crash ở khoảng giữa có thể tạo tác dụng phụ trùng khi redelivery.
- **Commit offset vượt qua record chưa hoàn tất:** một record có thể bị bỏ qua sau restart.
- **Không tính local buffer và prefetch:** worker tưởng đã ngừng nhận nhưng vẫn còn message chưa bắt đầu xử lý.
- **Lease hết hạn trong lúc worker cũ còn chạy:** hai worker cùng thực hiện một task.
- **Không checkpoint tác vụ dài:** replacement phải chạy lại toàn bộ hoặc không thể tiếp tục.
- **Scheduler chạy trùng giữa hai replica:** một lịch được kích hoạt nhiều lần.
- **Retry vô hạn:** poison message làm queue bị nghẽn hoặc tạo tải liên tục.
- **Termination grace period quá ngắn:** process bị SIGKILL trước khi lưu trạng thái.
- **Chỉ kiểm tra Pod đã dừng:** bỏ sót queue lag, DLQ tăng hoặc công việc bị treo.
- **Thay consumer không tương thích message:** worker mới hoặc cũ không đọc được message còn tồn.
- **Giải phóng lock mà không fencing:** owner cũ vẫn có thể ghi sau khi mất quyền.

## 17. Checklist trước khi dừng hoặc thay thế worker

### Trước shutdown

- [ ] Biết loại công việc, semantics ack/commit và retry policy.
- [ ] Có deadline shutdown và termination grace period phù hợp.
- [ ] Có thể ngừng nhận việc mới mà không ngắt công việc đang chạy.
- [ ] Biết số task/message in-flight và local buffer.
- [ ] Có idempotency hoặc dedup cho tác dụng phụ có thể lặp.
- [ ] Có checkpoint cho tác vụ dài nếu cần tiếp tục.

### Trong shutdown

- [ ] Đánh dấu Quiescing và ngừng poll/consume/schedule.
- [ ] Chờ công việc đang chạy trong giới hạn thời gian.
- [ ] Ghi kết quả bền vững trước ack/commit.
- [ ] Commit offset theo thứ tự an toàn.
- [ ] Checkpoint hoặc release công việc chưa hoàn tất.
- [ ] Dừng gia hạn lease khi không còn quyền tiếp tục.
- [ ] Flush telemetry và đóng dependency trước deadline.

### Khi replacement

- [ ] Worker mới tương thích message/schema còn tồn.
- [ ] Có chính sách tránh hai owner cùng xử lý một task.
- [ ] Lease, lock hoặc partition assignment được bàn giao đúng.
- [ ] Queue và consumer group tiếp tục tiến triển.
- [ ] Retry và DLQ được theo dõi sau cutover.
- [ ] Không còn task bị giữ bởi instance cũ đã dừng.

### Sau replacement

- [ ] Queue lag và tuổi message cũ nhất trở về ngưỡng chấp nhận.
- [ ] Tỷ lệ hoàn tất và lỗi nghiệp vụ bình thường.
- [ ] Không có dấu hiệu mất hoặc tạo trùng tác dụng phụ.
- [ ] Checkpoint, lease và lock cũ đã được giải phóng.
- [ ] Có log/audit để truy vết release và shutdown reason.

## Kết luận

Dừng và thay thế worker an toàn cần ba việc phối hợp: ngừng nhận công việc mới, hoàn tất hoặc bàn giao công việc đang chạy, và xác nhận trạng thái bền vững trước khi process kết thúc. Ack/commit phải phù hợp với semantics của broker; tác vụ dài cần checkpoint; lease cần heartbeat và fencing; retry cần giới hạn; mọi tác dụng phụ có thể lặp cần idempotency.

Graceful shutdown giảm gián đoạn trong rolling update và scale down, nhưng hệ thống vẫn phải phục hồi được khi worker crash bất ngờ. Khi queue, task state, checkpoint, idempotency và telemetry được thiết kế đúng, worker mới có thể tiếp tục công việc mà không làm mất message, bỏ sót task hoặc tạo tác dụng phụ trùng.

