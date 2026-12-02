# Hàng đợi thông điệp, xử lý lặp và bảo đảm giao nhận

Hãy tưởng tượng một cửa hàng trực tuyến vừa tạo đơn hàng O100. Sau khi lưu đơn, dịch vụ bán hàng muốn gửi sự kiện để những hệ thống khác trừ tồn kho, gửi email, cập nhật thống kê và chuẩn bị vận chuyển. Thay vì gọi tuần tự bốn hệ thống và chờ tất cả hoàn thành, dịch vụ có thể **phát một thông điệp vào hàng đợi hoặc hệ thống phân phối sự kiện** để các worker xử lý sau.

Mô hình này làm các thành phần ít phụ thuộc vào thời gian đáp ứng của nhau hơn, nhưng tạo ra một câu hỏi khó:

> Nếu worker đã trừ tồn kho thành công rồi bị mất kết nối trước khi báo “đã xử lý”, hệ thống phân phối thông điệp có nên gửi thông điệp đó lần nữa?

Nếu **không gửi lại**, một lỗi thật trước khi xử lý có thể làm mất công việc. Nếu **gửi lại**, cùng một công việc có thể được thực hiện hai lần. Vì vậy thiết kế đúng không dừng ở việc “có queue”; nó cần phân biệt **bảo đảm giao nhận thông điệp, độ bền của dữ liệu, xử lý lặp, tính nguyên tử và tác dụng nghiệp vụ**.

~~~text
                       Thông điệp: OrderCreated
                               |
                               v
 [Order Service] ----publish---> [Broker / queue / log]
        |                               |
        |                               +--> [Consumer A] --> cập nhật tồn kho
        |                               |
        |                               +--> [Consumer B] --> gửi thông báo
        |                               |
        |                               +--> [Consumer C] --> dữ liệu phân tích
        v
   Database đơn hàng

Câu hỏi hệ thống phải trả lời:
- Nếu publish lỗi sau khi DB đã commit thì sao?
- Nếu broker nhận rồi nhưng producer không nhận ACK thì sao?
- Nếu worker đã commit tác dụng phụ nhưng ACK bị mất thì sao?
- Nếu thông điệp tới muộn, bị lặp, sai thứ tự hoặc không thể xử lý thì sao?
~~~

Bài học **“Hàng đợi thông điệp, xử lý lặp và bảo đảm giao nhận”** thuộc chương **Hệ thống phân tán** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung kết nối các nền tảng logic, thuật toán, tính đúng đắn, mạng, hệ điều hành, cơ sở dữ liệu và độ phức tạp với các hệ thống có nhiều tiến trình/máy giao tiếp qua thông điệp.

Chúng ta sử dụng những ví dụ SQL và giả mã Python mang tính minh họa; không giả định một broker hay DBMS cụ thể luôn có cùng hành vi. Các thuật ngữ như *at-most-once*, *at-least-once*, *exactly-once*, *acknowledgment*, *idempotency*, *transactional outbox*, *dead-letter queue* và *backpressure* sẽ được giải thích qua ranh giới lỗi rõ ràng. Không có ghi chú học thuật bổ sung ngoài phạm vi môn học được cung cấp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích lý do dùng **hàng đợi thông điệp** và phân biệt giao tiếp đồng bộ với bất đồng bộ.
2. Phân biệt **producer, broker, queue, topic, partition, consumer, consumer group** và các trường metadata của thông điệp.
3. Mô tả vòng đời **publish → lưu nhận → giao → xử lý → acknowledgment/commit offset**.
4. Phân biệt **publisher acknowledgment**, **consumer acknowledgment**, **business commit** và **retention**.
5. Giải thích bảo đảm **at-most-once**, **at-least-once** và phạm vi có điều kiện của **exactly-once**.
6. Phân tích các cửa sổ lỗi dẫn đến **mất thông điệp, gửi lại, xử lý lặp, kết quả một phần hoặc thứ tự sai**.
7. Thiết kế **idempotent consumer** dựa trên khóa nghiệp vụ, trạng thái và ràng buộc duy nhất.
8. Giải thích **transactional outbox** để tránh lỗi ghi DB xong nhưng chưa phát sự kiện.
9. Giải thích **inbox/deduplication table** và vì sao dedup + cập nhật nghiệp vụ nên nằm trong cùng transaction khi phù hợp.
10. Phân biệt **retry message**, **retry business operation** và tình huống tác dụng phụ đã xảy ra ngoài DB.
11. Thiết kế **retry có giới hạn, exponential backoff, jitter, poison-message handling** và **dead-letter queue (DLQ)**.
12. Xác định mức bảo đảm **thứ tự**, phân vùng theo khóa, xử lý các phiên bản sự kiện và giới hạn throughput.
13. Hiểu **consumer group, fan-out, competing consumers, checkpoint/offset, visibility timeout, lease** tùy mô hình broker.
14. Đọc các chỉ số **queue depth, consumer lag, age of oldest message, retries, DLQ, throughput và latency**.
15. Dùng **backpressure** để tránh producer tạo việc nhanh hơn consumer có thể xử lý.
16. Phân biệt **tính bền vững, nhất quán của broker** với tính nhất quán tại DB và hệ thống bên ngoài.
17. Đưa ra một hợp đồng **event schema, event_id, aggregate_id, version và correlation_id** có khả năng thay đổi.
18. Thiết kế tình huống kiểm thử lỗi, xử lý lặp và khôi phục sau crash để chứng minh bất biến nghiệp vụ.
19. Lựa chọn queue/log/stream, mức song song và retry policy theo loại công việc thay vì chọn bằng khẩu hiệu.
20. Trình bày ranh giới của bảo đảm end-to-end: thông điệp được giao một lần **không tự đồng nghĩa** email, thanh toán hay trừ kho chỉ diễn ra một lần.

## 2. Vì sao hệ thống phân tán cần hàng đợi thông điệp?

### 2.1. Gọi đồng bộ: dễ hiểu nhưng phụ thuộc thời gian

Một dịch vụ có thể xử lý đơn như sau:

~~~text
Client ──HTTP──> Order Service
                  |
                  ├──HTTP──> Inventory Service
                  ├──HTTP──> Email Service
                  ├──HTTP──> Analytics Service
                  └──HTTP──> Shipping Service
                  |
                  v
              HTTP response
~~~

Nếu phải đợi lần lượt cả bốn hệ thống, độ trễ phản hồi có thể tăng gần tổng thời gian các lần gọi, cộng xử lý và mạng. Nếu Email Service đang lỗi hoặc quá chậm, lệnh tạo đơn có thể bị giữ lại dù việc lưu đơn đã thành công.

Thực thi đồng bộ không phải sai: các bước cần kết quả ngay, ràng buộc có tính nguyên tử hoặc yêu cầu phản hồi trực tiếp có thể cần thiết kế đồng bộ/giao dịch. Nhưng khi nhiều công việc **có thể hoàn thành sau** và có chính sách retry, message queue có thể giảm phụ thuộc giữa các dịch vụ.

### 2.2. Gửi bất đồng bộ qua broker

~~~text
Client → Order Service → [Order DB] → Publish event → [Broker]
        ← response                                  |
                                                  ├─ Inventory worker
                                                  ├─ Notification worker
                                                  └─ Analytics worker
~~~

Order Service có thể phản hồi sau khi phần nghiệp vụ cốt lõi được commit theo hợp đồng, trong khi những tác vụ thứ cấp hoàn thành sau. Điều này cải thiện **time decoupling**: producer không cần chờ consumer thực thi xong từng tác vụ.

Nhưng câu hỏi quan trọng là **“đã chấp nhận đơn” nghĩa là gì?** Nếu nghiệp vụ hứa đơn đã được lưu bền và sự kiện chắc chắn có đường phát đi, cần thiết kế transaction/outbox hoặc cơ chế nhất quán thích hợp. Một lời gọi publish fire-and-forget không tự đáp ứng lời hứa ấy.

### 2.3. Những lợi ích thường gặp

- **Tách biệt thời gian:** producer và consumer không cần hoạt động cùng một khoảnh khắc.
- **Hấp thụ burst có giới hạn:** queue lưu một lượng việc tạm thời khi tốc độ đến tăng.
- **Tăng số worker:** nhiều consumer có thể chia tải khi các job độc lập.
- **Retry có điều kiện:** xử lý lỗi tạm thời mà không cần client giữ kết nối.
- **Độc lập triển khai:** worker email và worker phân tích có thể thay đổi nhịp triển khai.
- **Khai thác sự kiện:** một thay đổi đơn có thể được nhiều hệ quan tâm theo topology hỗ trợ.

Đây là **khả năng thiết kế**, không phải cam kết queue tự cung cấp các điều trên. Một queue không bền có thể mất thông điệp; một broker có giới hạn dung lượng có thể quá tải; một consumer không idempotent có thể gây tác dụng phụ trùng.

### 2.4. Những chi phí phải chấp nhận

- Dữ liệu có thể **chưa đồng bộ ngay** giữa các dịch vụ.
- Khó truy dấu một yêu cầu đi qua nhiều thành phần.
- Cần lưu ý thứ tự, version, retry, poison message và DLQ.
- Phải quản lý message retention, consumer lag, dung lượng và bảo mật.
- Xử lý “sự kiện thành công” có thể cần giao dịch, idempotency và đối soát.
- Chi phí broker, vận hành, giám sát và schema evolution tăng lên.

Nếu một chức năng nhỏ có hai hàm chạy trong cùng một process và cần transaction chung, thêm broker đôi khi làm hệ thống **phức tạp hơn mà không tăng giá trị**.

## 3. Thành phần và mô hình phân phối

### 3.1. Producer

**Producer** tạo và gửi message tới broker. Producer có thể là web API, job xử lý batch, worker khác hoặc hệ thống CDC (*change data capture*).

Thông điệp thường mang dữ liệu **bất biến về sự kiện đã xảy ra**, ví dụ “Order O100 đã được xác nhận”, hơn là yêu cầu tùy tiện “hãy sửa bảng X bằng câu SQL Y”. Một số queue cũng dùng các **command/job message** yêu cầu một worker thực hiện công việc; cần phân biệt hai ý nghĩa này.

### 3.2. Broker

**Message broker** tiếp nhận, lưu hoặc chuyển tiếp thông điệp theo protocol và cấu hình. Nó có thể cung cấp queue, topic, partition, routing key, retry/delivery policy, retention, consumer offset hoặc acknowledgment.

Không nên mặc định **mọi broker** đều có durable log, transaction, replay lịch sử, FIFO tuyệt đối và exactly-once. Các tính năng, giới hạn và tên gọi khác nhau giữa các sản phẩm.

### 3.3. Queue với competing consumers

Trong mô hình work queue thông dụng:

~~~text
                    [Queue Q]
Producer ──────────────┬───────────────┐
                       |               |
                     Worker 1        Worker 2
                       |               |
                   Một job có thể được giao
                   tới một worker trong nhóm
~~~

Mục tiêu là **chia công việc**. Nếu cùng một message bị gửi lại sau lỗi, worker khác có thể nhận nó; “một job hướng tới một worker tại một thời điểm” không có nghĩa **vĩnh viễn chỉ có một lần giao**.

### 3.4. Publish/subscribe và fan-out

Trong một mô hình topic/pub-sub:

~~~text
                    [Topic: OrderCreated]
                               |
                   +-----------+-----------+
                   |           |           |
                Group A     Group B      Group C
                Inventory   Email        Analytics
~~~

Mỗi **subscription/group độc lập** có thể nhận bản logic của cùng sự kiện. Trong một nhóm competing consumers, các thành viên thường chia những công việc/partition được nhóm sở hữu.

**Hai nhóm khác nhau** được xử lý cùng một sự kiện không phải “duplicate bug”: đó là fan-out có chủ đích. Nhưng **cùng một nhóm thực hiện một tác dụng phụ hai lần ngoài dự kiến** mới là vấn đề xử lý lặp cần chống.

### 3.5. Queue truyền thống và append-only log

Hai cách hiện thực phổ biến có khác biệt:

| Khía cạnh | Work queue hướng job | Log/stream có thứ tự theo partition |
|---|---|---|
| Dữ liệu chủ đạo | Các job đang chờ xử lý | Bản ghi có offset/vị trí theo partition |
| Tiến độ consumer | ACK/xóa/ẩn job theo policy | Offset/checkpoint theo group |
| Replay sau khi xử lý | Tùy retention/dead-letter/requeue | Có thể replay khi log còn bản ghi |
| Chia tải | Nhiều worker nhận job | Nhiều worker chia partitions trong group |
| Thứ tự | Có thể FIFO ở phạm vi được cam kết | Thường có thứ tự trong từng partition |
| Giữ bản ghi | Tùy ack, TTL, durability | Tùy thời hạn/kích thước retention và compaction |
| Duplicate | Có thể xảy ra khi retry/redelivery | Có thể xảy ra khi retry/replay/commit offset muộn |

Đây là **mô hình khái quát**, không đánh giá một sản phẩm cụ thể. Có broker kết hợp nhiều đặc tính.

### 3.6. Message metadata và payload

Một event mẫu:

~~~json
{
  "event_id": "evt-7c21",
  "event_type": "OrderConfirmed",
  "schema_version": 1,
  "aggregate_id": "O100",
  "aggregate_version": 3,
  "occurred_at": "2026-11-28T08:15:00Z",
  "correlation_id": "req-81d4",
  "payload": {
    "order_id": "O100",
    "customer_id": "C01",
    "items": [
      {"product_id": "P01", "quantity": 2}
    ]
  }
}
~~~

Các trường có tác dụng khác nhau:

- `event_id`: định danh **một sự kiện logic** để nhận diện bản được giao lại.
- `event_type` và `schema_version`: giúp consumer diễn giải payload.
- `aggregate_id`: đơn hàng/đối tượng mà sự kiện liên quan, có thể dùng làm partition key.
- `aggregate_version`: số phiên bản tuần tự **theo đối tượng** nếu producer bảo đảm.
- `occurred_at`: thời điểm ghi nhận sự kiện theo quy tắc đã xác định; không tự cung cấp thứ tự toàn cục.
- `correlation_id`: nối các bước trong trace của một yêu cầu.
- `payload`: dữ liệu sự kiện, nên chỉ gồm những trường cần thiết theo hợp đồng và chính sách quyền riêng tư.

Không đưa secret, token hay dữ liệu cá nhân không cần thiết vào message chỉ vì broker là “nội bộ”. Event có thể được giữ và replay lâu hơn HTTP request.

### 3.7. Event và command khác nhau

**Event:** mô tả điều đã xảy ra, như `OrderConfirmed`. Nó có thể được nhiều service dùng, consumer quyết định phản ứng.

**Command:** yêu cầu thực hiện việc, như `SendInvoiceEmail(order_id)`. Nó thường có owner xử lý cụ thể và có thể thất bại vì trạng thái hiện tại.

Cùng một event có thể kích hoạt nhiều command; không nên gộp “đã xác nhận đơn” với “đã gửi email” thành một trạng thái chỉ vì cả hai đi qua queue.

## 4. Vòng đời một message và các mốc ACK

### 4.1. ACK của producer chưa phải ACK của consumer

~~~text
Producer                 Broker                  Consumer
   |                       |                         |
   | -- publish(msg) ----> |                         |
   | <--- broker ACK ----- |                         |
   |                       | -- deliver(msg) ------> |
   |                       |                         | xử lý/DB commit
   |                       | <--- consumer ACK ------ |
   |                       |                         |
~~~

**Publisher acknowledgment** thường cho biết broker đã chấp nhận thông điệp theo **cấu hình bảo đảm tại broker**. Nó không nói rằng consumer đã chạy hay email đã gửi.

**Consumer acknowledgment/offset commit** thường cho biết consumer đã báo tiến độ theo protocol. Nó không tự chứng minh DB transaction đã commit nếu application ACK sai thời điểm.

### 4.2. “Broker đã nhận” có thể có nhiều cấp bền vững

Bảo đảm của publisher ACK phụ thuộc broker/config:

- Message có thể mới vào bộ nhớ của node.
- Có thể đã ghi journal/log cục bộ.
- Có thể đã được replica/quorum cần thiết xác nhận.
- Có thể còn cần flush fsync hoặc những ràng buộc durability khác.
- Nhà cung cấp managed service có thể có hợp đồng durability riêng.

Vì vậy **không được đồng nhất ACK với “không bao giờ mất message”**. Cần đọc hợp đồng của hệ thật: persistence, replication, quorum, retention, failure model và chính sách ack.

### 4.3. ACK quá sớm có nguy cơ mất công việc

~~~text
Consumer nhận message
  ├─ ACK ngay
  ├─ bắt đầu cập nhật DB
  └─ crash trước khi commit
~~~

Broker cho rằng message đã xử lý (hoặc checkpoint đã vượt qua nó), nhưng tác dụng nghiệp vụ chưa xảy ra. Nếu không có cơ chế replay/khôi phục khác, **công việc có thể bị mất**.

### 4.4. ACK sau commit giảm mất công việc nhưng tạo duplicate

~~~text
Consumer nhận message
  ├─ ghi DB và COMMIT thành công
  ├─ crash trước ACK
  └─ broker/redelivery đưa message lần nữa
~~~

Bản giao lại có thể khiến worker cố gắng cập nhật DB **lần thứ hai**. Đây là cửa sổ lỗi không thể loại bỏ bằng cách chỉ di chuyển ACK quanh COMMIT khi broker và DB là hai hệ thống giao dịch độc lập.

Giải pháp phổ biến là **ACK sau khi lưu tác dụng nghiệp vụ**, kết hợp **consumer idempotent/dedup**. Trong những giao dịch tích hợp chặt chẽ hơn, có thể dùng cơ chế transaction end-to-end theo phạm vi mà nền tảng thật hỗ trợ.

### 4.5. Consumer ACK và log offset

Một work queue có thể dùng `ACK/NACK` trên từng message; log consumer thường dùng `commit offset/checkpoint` để đánh dấu tiến độ.

Ví dụ partition lưu offset 100, 101, 102. Nếu consumer đã xử lý 100 và 102 nhưng chưa xử lý 101, **commit tiến độ vượt 101** có thể khiến 101 bị bỏ qua khi khôi phục, tùy protocol và cơ chế phối hợp. Khi xử lý song song, phải có chiến lược giữ **contiguous completed offset** hoặc cơ chế tracking được broker cho phép, không commit số lớn nhất chỉ vì một job hoàn tất trước.

### 4.6. ACK không nhất thiết xóa message vật lý

Trong hệ log, offset commit chỉ ghi tiến độ của consumer group; bản ghi vẫn tồn tại cho tới khi retention/compaction dọn. Trong work queue, ACK có thể khiến job được xóa/ẩn theo policy.

Không dùng một câu “ACK nghĩa là xóa tin” cho mọi broker. **Giao nhận, lưu bền và lưu giữ lịch sử là ba khái niệm cần tách biệt**.

## 5. Ba mức bảo đảm giao nhận: hiểu đúng phạm vi

### 5.1. At-most-once

**At-most-once delivery** có nghĩa một message được cố gắng giao **không quá một lần** trong phạm vi giao nhận đã định nghĩa; nếu lỗi xảy ra, công việc có thể **mất** thay vì được gửi lại.

Một mô hình đơn giản: broker/consumer đánh dấu đã nhận trước khi xử lý, không redeliver khi consumer chết. Tính đơn giản và không gây duplicate do chính cơ chế redelivery đổi lấy nguy cơ mất.

**Không được suy “at-most-once means chắc chắn được xử lý một lần”.** Nó cho phép **không xử lý lần nào**.

### 5.2. At-least-once

**At-least-once delivery** hướng tới việc **không bỏ cuộc** sau lỗi, nên một message hợp lệ có thể được giao lại cho tới khi tiến độ được xác nhận, trong những điều kiện availability/retention/retry policy được công bố.

Ưu điểm: giảm nguy cơ mất công việc do consumer crash trước ACK.

Đổi lại: **duplicate delivery là hành vi bình thường phải dự liệu**. Consumer phải an toàn nếu message được xử lý lại. Nếu message quá hạn retention, bị gửi DLQ hoặc retry bị dừng, không thể hứa một cách vô điều kiện “cuối cùng mọi message chắc chắn thành công”.

### 5.3. Exactly-once: cần hỏi “chính xác một lần của cái gì?”

Một hệ có thể cung cấp **exactly-once processing semantics** trong phạm vi cụ thể, ví dụ đọc từ log, tính toán và ghi kết quả vào một log đích cùng commit offset trong một transaction do nền tảng hỗ trợ.

Nhưng điều đó không tự bảo đảm rằng:

- Một email tới hộp thư người nhận đúng một lần.
- Một thanh toán bên ngoài bị timeout không bị thực hiện hai lần.
- Một webhook gọi sang hệ thứ ba không gây duplicate.
- Một DB khác broker nhận mọi thay đổi nguyên tử theo mặc định.

**Delivery exactly-once, processing exactly-once và business effect exactly-once không phải cùng một bảo đảm.** Phải chỉ rõ ranh giới hệ thống, nơi ghi nhận kết quả, cơ chế transaction và điều kiện lỗi.

### 5.4. Bảng so sánh

| Semantics trong phạm vi xác định | Message có thể bị mất? | Message có thể bị giao lặp? | Consumer phải làm gì? |
|---|---|---|---|
| **At-most-once** | Có thể, khi lỗi | Mô hình không chủ động redeliver | Chấp nhận mất hoặc thiết kế nguồn phục hồi |
| **At-least-once** | Nhắm tránh mất khi điều kiện hạ tầng còn đáp ứng; không tuyệt đối | **Có** | Idempotency, duplicate detection, retry policy |
| **Exactly-once (phạm vi hỗ trợ)** | Theo hợp đồng nền tảng | Có thể có retries nội bộ nhưng kết quả quan sát được trong phạm vi cam kết không nhân đôi | Hiểu ranh giới transaction, state và external side effects |

**Không có một phép chọn broker duy nhất** tự biến tất cả tác dụng phụ phân tán thành “chính xác một lần” dưới mọi lỗi.

### 5.5. “Effectively once” là một kết quả thiết kế ứng dụng

Nếu broker giao **at-least-once**, nhưng consumer ghi kết quả vào DB bằng một **idempotency key duy nhất** và transaction nguyên tử, tác dụng nghiệp vụ tại DB có thể **quan sát được như một lần**.

Ví dụ hai lần xử lý `OrderConfirmed(evt-7c21)` đều kết thúc với một bản ghi xác nhận, không có hai lần trừ kho. Đây thường được gọi mang tính thực hành là **effectively-once business effect trong DB**, với các điều kiện nhất định.

Từ “effectively” nhắc rằng broker vẫn có thể giao lại; an toàn đến từ **logic ứng dụng và ràng buộc dữ liệu**. Nếu có side effect ngoài DB, cần hợp đồng riêng.

### 5.6. Tính đúng quan trọng hơn nhãn marketing

Đối với từng tác dụng:

- **Ghi báo cáo:** có thể chấp nhận vài phút trễ và rebuild.
- **Cập nhật tồn kho:** không được trừ hai lần cho cùng một đơn.
- **Tạo thanh toán:** cần idempotency và đối soát với nhà cung cấp.
- **Gửi email thông báo:** có thể chấp nhận hoặc không chấp nhận thư trùng tùy loại; email không phải nguồn quyết định trạng thái đơn.
- **Ghi nhật ký kiểm toán:** có thể cần bảo đảm không bỏ sót và xử lý trùng theo event ID.

Chọn mô hình theo **bất biến nghiệp vụ và failure model**, không chỉ tên semantics.

## 6. Các cửa sổ lỗi gây mất thông điệp hoặc tác dụng lặp

Để lập luận đúng, hãy theo dõi **thứ tự của những thao tác đã commit bền vững**, không chỉ nhìn lời gọi thành công hay timeout trong log.

### 6.1. Producer gửi nhưng không nhận được ACK

~~~text
Producer                         Broker
   |                               |
   | ------ message M -----------> |  nhận và lưu M
   |                               |
   | <---- ACK bị mất trên mạng ---X
   |
   | timeout → retry message M
   | ------ message M -----------> |  có thể thêm bản thứ hai
~~~

Một timeout **không chứng minh publish thất bại**. Nếu broker đã nhận M nhưng ACK không về tới producer, retry có thể tạo hai bản ghi nếu không có idempotent producer/dedup phù hợp. Nên giữ **event_id ổn định qua retries của cùng một sự kiện**, không tạo event_id mới cho mỗi lần gửi lại.

### 6.2. DB commit nhưng publish chưa thành công

~~~text
Order Service:
  INSERT order O100
  COMMIT DB             → đơn đã tồn tại
  publish OrderCreated  → mạng/broker lỗi
~~~

Nếu chỉ gọi publish sau commit rồi bỏ qua lỗi, downstream **không biết O100 tồn tại**. Đây là bài toán **dual-write**: muốn hai thay đổi ở DB và broker có quan hệ nhất quán. Transactional outbox hoặc CDC thiết kế đúng là những hướng giải phổ biến.

### 6.3. Publish trước khi DB commit

~~~text
Order Service:
  publish OrderCreated(O100) → broker nhận
  INSERT/UPDATE order O100    → DB rollback
~~~

Consumer có thể thấy “đơn đã tạo” trước khi đơn thực sự commit, thậm chí đơn không bao giờ tồn tại. Chỉ đảo thứ tự hai thao tác **không sửa được** dual-write.

### 6.4. Consumer commit DB rồi crash trước ACK

~~~text
Broker                       Consumer                     DB
  | -- M -------------------> |                             |
  |                           | -- cập nhật đơn -----------> |
  |                           | <------- COMMIT OK --------- |
  |                           X crash / ACK chưa tới broker
  | -- redeliver M ---------> | worker mới                  |
~~~

Nếu worker mới chạy lại `UPDATE stock = stock - qty` không có dedup, tồn kho có thể bị trừ **hai lần**. Worker cần một dấu xử lý/khóa duy nhất **commit cùng tác dụng nghiệp vụ**.

### 6.5. ACK trước khi commit

~~~text
Consumer nhận M
→ ACK M
→ crash
→ chưa ghi DB
~~~

Broker có thể coi M hoàn tất và không gửi lại; công việc bị mất. Với mô hình at-least-once, thường **ACK sau khi kết quả đã commit**, đi kèm xử lý duplicate.

### 6.6. Bảng ranh giới lỗi

| Điểm lỗi | Điều đã có thể xảy ra | Rủi ro | Hướng bảo vệ |
|---|---|---|---|
| Trước broker nhận message | Chưa publish | Mất event nếu bỏ qua | Outbox/durable source và retry |
| Broker nhận nhưng ACK mất | Message đã lưu, producer không biết | Publish lặp | Event ID/idempotent producer |
| DB nguồn commit, broker chưa nhận | Đơn có nhưng không có event | Downstream bỏ sót | Outbox/CDC |
| Broker có event, DB nguồn rollback | Event không có sự thật tương ứng | Consumer xử lý sai | Publish gắn với commit nguồn |
| Consumer ACK trước DB commit | Tiến độ vượt tác dụng | Mất công việc | ACK sau commit |
| Consumer commit DB, ACK mất | DB đổi, broker redeliver | Tác dụng lặp | Inbox/dedup cùng transaction |
| Gọi bên ngoài rồi timeout | Bên ngoài có thể đã thực thi | Retry gây lặp | Idempotency provider/đối soát |
| Retry kéo dài, retention hết | Message không còn để replay | Chưa hoàn thành | DLQ/durable retry/alert |

Tại mọi dấu “crash”, hãy hỏi: **điều gì chắc chắn đã commit; điều gì chưa xác nhận; khi khôi phục, thành phần nào sẽ retry?**

## 7. Các nguồn tạo duplicate và ý nghĩa khóa nhận diện

### 7.1. Retry producer

Producer timeout rồi gửi lại dù broker đã nhận lần đầu. Một idempotent producer theo hợp đồng broker có thể giảm số bản ghi lặp trong phạm vi session/sequence cụ thể, nhưng vẫn phải hiểu những điều kiện fencing, restart và thời hạn dedup.

### 7.2. Redelivery broker

Consumer xử lý quá lâu, mất kết nối hoặc chưa ACK; broker chuyển message lại theo chính sách. Nếu visibility timeout hết trong khi A vẫn chạy, **worker B có thể bắt đầu cùng message song song với A**.

### 7.3. Consumer restart và rebalance

Trong mô hình log, consumer có thể hoàn thành DB update rồi crash trước khi commit offset. Khi restart hoặc phân phối partition lại, một số offset được đọc lại. Điều này phù hợp với at-least-once và **không tự là lỗi broker**.

### 7.4. Replay có chủ đích

Khi tái tạo projection hoặc sửa bug, hệ thống có thể replay hàng triệu sự kiện cũ. Consumer viết theo kiểu “cộng thêm vào tổng” nhưng không có idempotency/rebuild mode có thể **đếm đôi dữ liệu**.

### 7.5. Producer tạo hai sự kiện khác nhau cho cùng yêu cầu người dùng

~~~text
Người dùng bấm đặt hàng một lần
→ API tạo O100 thành công
→ response bị mất
→ client retry, API lại tạo O101
→ event evt-A và evt-B đều khác ID
~~~

Dedup theo event_id **không chặn** hai đơn O100/O101, vì đây là **hai sự kiện và hai đơn thật** về mặt dữ liệu. Phải bảo vệ tại **ranh giới tạo đơn** bằng idempotency key của yêu cầu, unique business key hoặc quy tắc tương ứng.

### 7.6. Phân biệt các loại ID

| ID | Ý nghĩa | Không nên dùng thay cho |
|---|---|---|
| `event_id` | Một sự kiện logic, giữ qua redelivery | Định danh mọi hành động trên một order |
| `order_id` / `aggregate_id` | Một thực thể nghiệp vụ | Định danh mọi event của thực thể |
| `idempotency_key` | Một ý định request qua retries | Tracing ID ngẫu nhiên mỗi request |
| `aggregate_version` | Thứ tự thay đổi trong một aggregate theo contract | Đồng hồ/thứ tự toàn cục |
| `correlation_id` | Kết nối trace các bước | Business uniqueness key |

Hai sự kiện hợp lệ `OrderConfirmed(O100)` và `OrderCancelled(O100)` có cùng order_id nhưng khác event_id. Nếu chỉ dedup theo order_id, consumer có thể bỏ qua cả hủy đơn.

### 7.7. Một event tới nhiều consumer là fan-out hợp lệ

Inventory và Email có thể cùng đọc evt-7c21 vì xử lý **hai loại tác dụng khác nhau**. Dấu processed thường cần scope như `(consumer_name, event_id)` hoặc bảng riêng mỗi consumer. Một marker chung chỉ theo event_id toàn hệ có thể làm Inventory đánh dấu khiến Email bỏ sót.

### 7.8. Duplicate delivery, processing và effect khác nhau

- **Duplicate delivery:** cùng event được broker giao hơn một lần.
- **Duplicate processing:** worker chạy lại code, có thể kiểm tra marker rồi no-op.
- **Duplicate business effect:** trạng thái nghiệp vụ bị thay đổi lần thứ hai không mong muốn.
- **Duplicate event creation:** upstream đã tạo hai sự kiện logic khác nhau cho một ý định.

Một hệ thống có thể chấp nhận nhiều delivery và một số lần processing để đảm bảo **không có duplicate effect**. Chính xác phải chỉ phạm vi bảo đảm.

## 8. Idempotency: xử lý lại mà không nhân đôi tác dụng

Một hàm \(f\) là **idempotent** nếu theo ý nghĩa trạng thái đang xét:

\[
f(f(x))=f(x).
\]

Với message processing, mục tiêu thường là **giao lại cùng một sự kiện nhưng không tạo thêm tác dụng nghiệp vụ**.

### 8.1. SET so với INCREMENT

~~~text
SET order.status = CONFIRMED
SET order.status = CONFIRMED
→ trạng thái cuối vẫn CONFIRMED

INCREMENT order.confirm_count BY 1
INCREMENT order.confirm_count BY 1
→ tăng hai lần
~~~

Nhưng SET status cũng không tự an toàn trước **event cũ tới sau event mới**: nếu đơn đã CANCELLED rồi sự kiện CONFIRMED cũ tới, ghi đè thành CONFIRMED là lỗi thứ tự. Idempotency cho cùng event và quản lý **version/state transition** là hai yêu cầu khác nhau.

### 8.2. Dedup table và unique key

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(80) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Định danh `(inventory-reserver, evt-7c21)` chỉ áp dụng cho tác dụng của worker inventory. Notification worker có thể có marker khác cho cùng event.

### 8.3. Marker và tác dụng cần cùng transaction

Một mô hình xử lý trong DB:

~~~text
RECEIVE message M(event_id=E)
BEGIN DATABASE TRANSACTION
    INSERT marker (consumer, E), UNIQUE constraint
    IF duplicate committed before:
         skip effect, end transaction, ACK
    VALIDATE business state
    UPDATE business rows once, with conditions
    IF business check failed:
         ROLLBACK, classify as business/transient failure
    ELSE:
         COMMIT
         ACK broker
~~~

Nếu insert marker thành công nhưng business update lỗi, **rollback cả marker**. Nếu update thành công và commit nhưng ACK mất, redelivery gặp marker trùng nên **không cập nhật lần nữa**.

### 8.4. SQL minh họa một effect

~~~sql
BEGIN;

INSERT INTO processed_messages(
    consumer_name, event_id, processed_at
)
VALUES (
    'inventory-reserver', 'evt-7c21', CURRENT_TIMESTAMP
);

UPDATE inventory
SET available = available - 2,
    reserved  = reserved + 2
WHERE product_id = 'P01'
  AND available >= 2;

-- Ứng dụng kiểm tra số hàng UPDATE = 1.
-- Nếu = 0: ROLLBACK gồm cả marker, xử lý theo trạng thái nghiệp vụ.
COMMIT;
~~~

Các dòng này **không phải một procedure hoàn chỉnh tự chạy được cho mọi DBMS**: cần bảng Inventory, bắt lỗi unique constraint, kiểm tra affected rows, xử lý rollback và quyết định thiếu kho là lỗi nghiệp vụ hay cần retry.

Trong hệ tồn kho thực, có thể dùng reservation theo order/line với khóa duy nhất để bảo đảm một đơn không đặt giữ cùng lượng hàng hai lần.

### 8.5. Đừng CHECK rồi ghi ở hai transaction

~~~text
Transaction A: INSERT processed_messages; COMMIT
Transaction B: UPDATE inventory; crash trước COMMIT
~~~

Nếu redelivery thấy marker đã tồn tại rồi bỏ qua, tồn kho **chưa được trừ**. Đảo thứ tự cũng không cứu được: effect có thể đã commit nhưng marker chưa ghi, dẫn tới trừ lặp.

Phải có **atomic commit** của marker và effect nếu chúng cùng DB hoặc cơ chế tương đương theo hợp đồng nghiệp vụ.

### 8.6. Race song song cần unique constraint thật

Hai worker có thể cùng thấy event “chưa xử lý” bằng SELECT trước khi một worker INSERT. Câu lệnh:

~~~text
IF NOT EXISTS(event_id):
    do_side_effect()
    INSERT marker
~~~

**không an toàn** nếu check/write/effect không nguyên tử. Một unique key được DB enforce và transaction phù hợp có thể loại bỏ race tại ranh giới DB. Lock trong một process không bảo vệ tất cả worker ở nhiều máy.

### 8.7. Key phải đúng phạm vi nghiệp vụ

Một order có thể có nhiều events: Created, Confirmed, Cancelled, Refunded; chúng đều dùng cùng order_id. Dedup chung bằng order_id làm mất sự kiện hợp lệ. Một event có thể cần nhiều hiệu ứng như hai email cho hai người nhận; key có thể là `(event_id, effect_type, recipient_id)` nếu đó là contract.

### 8.8. Marker retention và replay

Nếu dedup marker chỉ giữ 24 giờ nhưng replay có thể gửi sự kiện một tháng sau, bản lặp cũ không còn được phát hiện. Retention của marker phải phù hợp **redelivery window, replay/retention policy và nhu cầu chống side effect lặp**.

Nếu buộc phải replay rất dài, có thể dùng một business key bền vững, aggregate version, reconciliation hoặc rebuild projection, thay vì giữ mọi marker vô hạn.

### 8.9. Idempotency không chứng minh liveness

\[
\text{at-least-once delivery}
+
\text{unique idempotency key}
+
\text{atomic DB effect}
\Rightarrow
\text{at-most-one committed DB effect per key}.
\]

Công thức này không tự chứng minh **sẽ có một lần commit thành công**, vì worker có thể hỏng mãi hoặc event bị đưa tới DLQ. Nó cũng không bao gồm side effect tại dịch vụ ngoài không tham gia transaction. Để đạt **exactly one successful effect**, phải có thêm điều kiện eventual success, định nghĩa key đúng và bảo đảm của hệ ngoài.

## 9. Transactional outbox: nối commit DB với ý định phát sự kiện

API tạo đơn cần ghi DB và publish event; hai hệ thường **không cùng một transaction**. Nếu DB commit nhưng publish lỗi, downstream bỏ sót; nếu publish trước nhưng DB rollback, downstream thấy sự kiện không có sự thật tương ứng.

### 9.1. Ý tưởng

**Transactional outbox** ghi **thay đổi nghiệp vụ và bản ghi ý định publish** trong cùng một DB transaction. Sau commit, relay/CDC worker đọc outbox để publish tới broker. Khi API crash sau commit, outbox vẫn là bằng chứng bền vững để retry.

~~~text
Order Service transaction:
    INSERT/UPDATE Orders
    INSERT OutboxEvents
    COMMIT
         |
         v
       Relay / CDC → broker → consumer
                |         |
                |       broker ACK
                v
        mark published / checkpoint
~~~

### 9.2. Lược đồ mẫu

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(30) PRIMARY KEY,
    customer_id VARCHAR(30) NOT NULL,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE outbox_events (
    event_id VARCHAR(80) PRIMARY KEY,
    aggregate_type VARCHAR(50) NOT NULL,
    aggregate_id VARCHAR(60) NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    event_version INTEGER NOT NULL,
    payload TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    published_at TIMESTAMP NULL
);
~~~

`published_at` có thể cho biết relay đã xác nhận publish theo policy, **không phải mọi consumer đã xử lý xong**.

### 9.3. Một transaction ghi đơn và event

~~~sql
BEGIN;

INSERT INTO orders(order_id, customer_id, status)
VALUES ('O100', 'C01', 'CONFIRMED');

INSERT INTO outbox_events (
    event_id, aggregate_type, aggregate_id,
    event_type, event_version, payload, created_at
)
VALUES (
    'evt-7c21', 'Order', 'O100',
    'OrderConfirmed', 1,
    '{"order_id":"O100","customer_id":"C01"}',
    CURRENT_TIMESTAMP
);

COMMIT;
~~~

Rollback thì cả hai hàng biến mất; commit thì **sự thật nghiệp vụ và ý định phát** cùng được lưu.

### 9.4. Publish trùng sau khi relay crash

~~~text
Relay publish E → broker nhận và trả ACK
Relay crash trước khi đánh dấu published_at
Relay khác đọc lại E → publish E lần nữa
~~~

Đây là duplicate có thể xảy ra **ngay cả khi outbox đúng**. Cần event_id ổn định, producer idempotence trong phạm vi broker hỗ trợ, consumer dedup và xử lý retry phù hợp.

### 9.5. Nhiều relay, lease và retention

Nhiều relay polling có thể chọn cùng row. Có thể dùng DB row claim/lease, lock, skip-locked theo DBMS, partitioning hoặc CDC để giảm trùng. Tuy nhiên ranh giới giữa **broker ACK và DB checkpoint** vẫn có thể tạo gửi lại.

Không xóa outbox row trước khi broker xác nhận theo hợp đồng. Cleanup/retention cần xét replay, điều tra sự cố và khả năng đối soát.

### 9.6. Ghi payload/version tại thời điểm commit

Nếu relay chỉ giữ order_id rồi đọc Orders **về sau**, order có thể đã chuyển từ CONFIRMED sang CANCELLED. Event `OrderConfirmed` sẽ vô tình chứa status mới. Cần snapshot hoặc version đủ để diễn đạt **sự kiện đúng tại thời điểm phát sinh**, không dựa vào state hiện tại một cách ngẫu nhiên.

### 9.7. Polling hoặc Change Data Capture

- **Polling:** quét outbox theo lịch, cần index, claim, retry và cleanup; độ trễ phụ thuộc chu kỳ quét.
- **CDC:** dùng committed changes từ log DB nếu DBMS/công cụ hỗ trợ; cần checkpoint, schema compatibility, failover và giám sát.

Cả hai có thể redeliver; consumer vẫn cần xử lý lặp. Không chọn kỹ thuật dựa duy nhất vào “ít dòng code”.

### 9.8. Thứ tự và độ trễ outbox

Nếu order tạo version 1 rồi 2, relay song song và partition khác nhau có thể làm 2 tới trước 1. Cần `aggregate_id/aggregate_version`, key partition phù hợp và consumer versioning khi thứ tự quan trọng.

Sau DB commit nhưng trước relay publish, DB đã biết order còn các service khác chưa biết. Đây là **cửa sổ eventual consistency có chủ đích**; cần đo outbox lag và hiển thị trạng thái nghiệp vụ đúng.

**Outbox bảo vệ ý định phát event, không làm toàn bộ hệ thống nhất quán tức thì.**

## 10. Inbox: bảo vệ kết quả consumer khi thông điệp bị giao lại

### 10.1. Lưu kết quả đã xử lý trong DB đích

Một bảng inbox/dedup có thể dùng:

~~~sql
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(80) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Hãy định nghĩa `processed_at` là **thời điểm tác dụng tại DB đã commit**, không phải lúc worker vừa nhận message.

### 10.2. Hợp nhất marker, effect và outbox tiếp theo

~~~text
Receive OrderConfirmed(E)
    |
    v
BEGIN DB TRANSACTION
    INSERT consumer_inbox(Inventory, E)   [unique]
    VALIDATE current business state
    INSERT StockReservation(order_id, ...)
    UPDATE available_stock with conditions
    INSERT outbox(InventoryReserved)       [nếu cần]
COMMIT
    |
    v
ACK inbound E
~~~

Khi commit thành công, mọi thay đổi ở **DB này** được lưu cùng marker. Nếu worker crash trước commit, transaction rollback; retry có thể chạy. Nếu commit rồi crash trước ACK, lần nhận lại gặp unique key và **không chạy effect lần hai**.

### 10.3. Duplicate conflict cần được xử lý đúng

Nếu key đã tồn tại **do một transaction trước đã commit thành công**, worker có thể skip và ACK. Nhưng nếu một transaction khác **đang giữ key** chưa commit, cần chờ/giải quyết conflict theo isolation/lock policy, không bỏ qua tác vụ khi trạng thái còn chưa rõ.

Một `SELECT NOT EXISTS` rồi mới `INSERT` ở hai bước không nguyên tử có thể race giữa hai worker. **DB unique constraint và một transaction phù hợp** mạnh hơn một flag in-memory.

### 10.4. Marker không thay giao dịch với bên ngoài

Ví dụ worker gửi email:

~~~text
COMMIT inbox marker
CALL email provider
  ↳ worker crash trước khi gọi: email chưa gửi nhưng marker đã có
~~~

Đảo thứ tự cũng nguy hiểm:

~~~text
CALL email provider
COMMIT inbox marker
  ↳ crash sau email: redelivery có thể gửi email lần nữa
~~~

Một provider hỗ trợ **idempotency key** có thể giúp ngăn một hành động bị lặp theo hợp đồng của họ. Nếu provider không hỗ trợ, có thể cần **durable send-intent, tra cứu trạng thái, reconciliation**, hoặc chấp nhận khả năng duplicate có kiểm soát. Không được cam kết “một email chính xác” nếu không có cơ chế bảo vệ tác dụng ở phía nhận.

### 10.5. Inbox và outbox là hai ranh giới khác nhau

- **Outbox tại producer:** commit business state và ý định phát event cùng nhau.
- **Inbox tại consumer:** commit nhận diện event và tác dụng tại DB consumer cùng nhau.
- **Outbox tiếp theo của consumer:** commit tác dụng hiện tại và ý định phát event kế tiếp cùng nhau.

Mỗi service chỉ bảo đảm **transaction cục bộ**. Các service trao đổi qua broker với retry/idempotency, không phải một distributed transaction tự động xuyên mọi máy.

### 10.6. Phạm vi consumer ID

Nếu Inventory, Notification và Analytics cùng đọc evt-7c21, marker nên phân biệt nhóm/tác dụng. `(consumer_name,event_id)` là một cách; khi một event tạo nhiều tác dụng độc lập trong cùng consumer, có thể phải thêm `effect_type/recipient_id`.

Key quá rộng làm bỏ sót event hợp lệ; key quá hẹp tạo duplicate effect.

### 10.7. Đối soát inbox và dữ liệu nghiệp vụ

Chỉ có marker không đủ chứng minh tác dụng ở một hệ ngoài hoàn thành. Một thiết kế audit có thể gắn marker với business operation ID, trạng thái COMMITTED, số phiên bản, external request ID và thời điểm. Khi phát hiện bất nhất, chạy **reconciliation dựa trên nguồn thật**, không xóa mọi marker rồi replay bừa.

## 11. Retry, backoff, jitter và poison message

Retry là phản ứng với khả năng lỗi tạm thời, **không phải một giải pháp chung cho mọi loại lỗi**.

### 11.1. Phân loại lỗi trước khi retry

| Lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| **Tạm thời** | DB timeout, API 503, network reset | Retry có giới hạn, backoff và quan sát |
| **Thiếu tài nguyên / throttling** | API 429, pool đầy | Tôn trọng Retry-After/quota, giảm tải |
| **Payload lỗi không thể xử lý** | JSON sai schema, trường bắt buộc thiếu | Quarantine/DLQ, sửa producer/schema |
| **Vi phạm nghiệp vụ cố định** | Order đã hủy, số lượng âm | Phản hồi nghiệp vụ/compensation, không retry vô hạn |
| **Trạng thái chưa sẵn sàng** | Event B đến trước A, thiếu prerequisite | Buffer/reorder/wait có deadline hoặc reconcile |
| **Không rõ đã thành công** | Provider timeout sau POST | Tra trạng thái/idempotency trước khi retry |
| **Bug consumer** | Exception code trên mọi message loại X | Alert, deploy fix, giữ DLQ và replay |

Nếu retry liên tục một lỗi dữ liệu không thể sửa tự động, consumer có thể tạo **poison-message loop** làm nghẽn toàn queue.

### 11.2. Exponential backoff

Một công thức thông dụng cho lần thử thứ \(k\):

\[
d_k=\min(d_{\max},d_0\cdot 2^{k}),
\]

với \(d_0\) là độ trễ ban đầu, \(d_{\max}\) là giới hạn trên. Ví dụ \(d_0=1\) giây và cap 30 giây: 1, 2, 4, 8, 16, 30, 30...

Không bắt buộc mọi ứng dụng dùng cơ số 2; mục tiêu là **không đánh cùng một dependency đang lỗi với tốc độ cao liên tục**.

### 11.3. Jitter tránh retry đồng loạt

Nếu 10.000 worker cùng thất bại rồi cùng retry chính xác sau 1, 2, 4 giây, chúng tạo **thundering herd**, khiến dependency vừa hồi phục lại quá tải.

Có thể thêm jitter ngẫu nhiên theo một khoảng:

\[
d_k \sim \operatorname{Uniform}(0,\min(d_{\max},d_0\,2^k)).
\]

Đây là một dạng **full jitter** minh họa, không phải chính sách duy nhất. Khi API trả Retry-After hoặc rate-limit reset, cần tôn trọng contract thay vì chỉ dùng công thức chung.

### 11.4. Retry budget và deadline

Một job không nên retry vô hạn mà không có owner, deadline hoặc giới hạn:

- Số lần retry tối đa.
- Deadline hoặc tuổi job tối đa.
- Rate limit trên tổng retry.
- Timeout cho mỗi attempt.
- Chuyển trạng thái khi vượt giới hạn.
- Alert khi số lỗi đạt ngưỡng.
- Số lần lỗi được lưu trong metadata (có thể tính riêng loại lỗi).

**Đếm attempt** cần thống nhất: attempt đầu tiên có tính là số 1 không? Sau khi chuyển qua retry queue/broker, metadata có giữ nguyên hay reset? Nếu reset bất cẩn, vòng retry có thể không bao giờ dừng.

### 11.5. DLQ không phải thùng rác tự động

**Dead-letter queue (DLQ)** chứa message không xử lý được theo retry/validation policy để điều tra/sửa/replay.

Một DLQ tốt cần giữ:

- Original event ID, type, schema version, payload (theo bảo mật).
- Lỗi gần nhất, mã lỗi/phân loại, số attempts.
- Thời gian phát sinh và thời gian chuyển DLQ.
- Consumer/group/partition/offset nếu phù hợp.
- Correlation ID, aggregate ID/version.
- Cách quyết định replay, bỏ qua có phê duyệt hoặc áp compensation.

Không nên bí mật drop mọi message trong DLQ sau 24 giờ nếu chúng đại diện cho giao dịch tài chính hoặc dữ liệu không thể tái tạo.

### 11.6. Replay từ DLQ cũng có thể gây duplicate

Sau khi sửa bug, phát lại một event từ DLQ có thể trùng với bản đã được xử lý ở một nơi nào đó nhưng ACK thất bại. **Consumer vẫn phải idempotent**; bản DLQ không tự “mới” vì đã chuyển queue.

Nếu thay đổi schema/payload trước replay, phải phân biệt **cùng sự kiện sửa encoding** và **sự kiện nghiệp vụ mới**. Tự tạo event_id mới có thể phá dedup nếu thực chất đang replay cùng tác dụng.

### 11.7. Retry và thứ tự xung đột với nhau

Nếu message A thất bại, hệ thống chuyển A sang delayed retry queue và xử lý B ngay, B có thể hoàn tất **trước A**. Với tác vụ không phụ thuộc nhau thì tốt; với event status theo version của cùng order thì có thể sai.

Tùy yêu cầu cần:

- Chặn partition/key cho tới khi A xử lý được (ảnh hưởng throughput).
- Dùng version kiểm tra và buffer các event tới sớm.
- Cho qua nhưng khi thiếu predecessor thì retry/reconcile sau.
- Dùng state machine chỉ cho phép transition hợp lệ theo version.

Không có lựa chọn nào miễn phí.

### 11.8. Kết hợp circuit breaker và admission control

Nếu API bên ngoài đang lỗi nặng, chỉ tăng số consumer và retry sẽ khiến quá tải lan rộng. **Circuit breaker**, retry budget, bounded concurrency, rate limiter và backpressure giúp giảm lượng request đẩy vào dependency đang hỏng.

Consumer cần tránh giữ message “in flight” vô hạn khi external API không phản hồi; đặt deadline và giải phóng tài nguyên theo contract.

## 12. Visibility timeout, lease, heartbeat và fencing

### 12.1. Visibility timeout trong một số work queue

Trong một số queue, khi worker nhận message, message được **ẩn tạm thời** khỏi worker khác. Nếu worker ACK/xóa thành công trước hạn thì công việc được hoàn tất; nếu không, message có thể hiện lại để giao tiếp.

~~~text
t0:      Worker A receive M, visibility = 30 s
t0+25s:  A vẫn xử lý
t0+30s:  M có thể visible trở lại
t0+31s:  Worker B nhận M
t0+40s:  Worker A vẫn chạy, cả A và B có thể tác động
~~~

Việc visibility timeout hết **không tự giết worker A**. Nó chỉ làm thay đổi quyền giao nhận theo cơ chế queue. Vì vậy phải thiết kế idempotency hoặc fencing ở nguồn trạng thái.

### 12.2. Gia hạn lease/heartbeat

Nếu một job được dự đoán cần nhiều phút, worker có thể **gia hạn visibility/lease** định kỳ theo khả năng queue. Nhưng heartbeat không phải bảo đảm tuyệt đối:

- Mạng có thể chậm, worker tạm dừng vì GC hoặc bị treo.
- Gia hạn có thể thất bại sau khi lease đã hết.
- A có thể tiếp tục thực thi khi B đã nhận.
- Job quá lâu có thể cần chia checkpoint nhỏ thay vì giữ lease nhiều giờ.

Timeout dài làm chậm phát hiện worker chết; timeout ngắn làm tăng duplicate/concurrent processing. Đây là **tradeoff latency recovery và nguy cơ redelivery**.

### 12.3. Fencing token

Khi hai owner có thể cùng nghĩ đang giữ lease, một giải pháp là **fencing token tăng đơn điệu**:

~~~text
A nhận lease token=41 → bắt đầu xử lý
Lease A hết hạn
B nhận lease token=42 → là owner mới
A tiếp tục gửi write với token=41
Storage từ chối token < token đã chấp nhận
~~~

Fencing chỉ hiệu quả nếu **điểm ghi cuối cùng kiểm tra token một cách nguyên tử** với tác dụng, không chỉ worker tự kiểm tra trước khi gọi. Token tăng theo nguồn phân phối quyền đúng, và storage phải có quy tắc loại bỏ token cũ.

### 12.4. Fencing khác idempotency

- **Fencing** ngăn owner lỗi thời ghi sau khi lease đã chuyển.
- **Idempotency** ngăn cùng ý định tạo tác dụng lặp.
- **Version check** ngăn event cũ ghi đè state mới.
- **Transaction** gói những thay đổi liên quan vào một commit.

Một hệ thống xử lý job quan trọng có thể cần nhiều cơ chế cùng lúc.

### 12.5. Offset commit và rebalance khác visibility

Consumer log có thể dùng offset/partition ownership thay cho visibility timeout từng message. Khi rebalance, consumer cũ có thể chưa dừng ngay tác vụ async; nếu cả cũ và mới ghi cùng aggregate, vẫn cần idempotency/version/fencing phù hợp.

Không áp thuật ngữ visibility timeout cho **mọi broker**; hãy dùng mô hình chính xác của nền tảng đang triển khai.

## 13. Thứ tự, partition và phiên bản aggregate

### 13.1. Không có thứ tự toàn cục tự động

Một hệ có nhiều producer, partition và consumer không tự có **một thứ tự duy nhất của tất cả event**. Đồng hồ của các máy có thể lệch; timestamp sớm hơn không chứng minh event được xử lý trước.

Trong một append-only log, broker thường có thứ tự bản ghi **bên trong mỗi partition**; nhưng không có thứ tự toàn cục giữa partitions theo mặc định.

### 13.2. Partition key theo aggregate

Nếu mọi event của order O100 được gửi với key O100 tới cùng partition, một consumer group có thể xử lý chúng theo thứ tự log partition **nếu ứng dụng giữ thứ tự xử lý/checkpoint phù hợp**.

~~~text
Partition 0: O100.v1 → O100.v2 → O100.v3
Partition 1: O200.v1 → O200.v2
Partition 2: O300.v1 → O400.v1
~~~

Nhưng nếu producer không bảo đảm thứ tự phát, retry làm hoán vị publish, hoặc worker xử lý nhiều message trong một partition song song rồi commit lệch, việc chọn cùng partition **chưa đủ để bảo vệ state machine**.

### 13.3. Aggregate version và chuyển trạng thái có điều kiện

Một order có `version=3` nhận event `version=2` tới muộn. Một consumer có thể:

- Bỏ qua nếu đó là event đã xử lý và effect tương ứng đã commit.
- Dùng version để không ghi đè state mới bằng state cũ.
- Buffer/schedule retry nếu thiếu version 2 nhưng nhận version 3.
- Reconcile từ nguồn authoritative nếu có gap quá lâu.

Ví dụ conditional update mang ý tưởng:

~~~sql
UPDATE order_projection
SET status = 'CONFIRMED', version = 2
WHERE order_id = 'O100'
  AND version = 1;
~~~

Phải kiểm tra số hàng cập nhật. Nếu hiện tại version=3, event version=2 không được ghi đè. Nếu state chưa tồn tại, cần quy tắc create/upsert riêng. Nếu một event version biểu diễn phép biến đổi không thể bỏ qua, phát hiện gap cần **fetch/buffer/rebuild**, không chỉ drop mọi event cũ.

### 13.4. Ordering và parallelism

Muốn xử lý đúng thứ tự tất cả event của một aggregate có thể phải serialize xử lý theo key. Nếu một “hot key” chiếm 90% lượng event, partition chứa key đó thành nút thắt dù các partition khác nhàn rỗi.

Chia một aggregate rất nóng ra nhiều partition có thể tăng throughput nhưng **mất ordering đơn giản**; cần thiết kế lại invariant, subdivision/keying hoặc coordinator theo domain.

### 13.5. Không dùng timestamp làm total order một cách ngây thơ

Hai máy có thể phát event với timestamp khác nhau do clock skew, network delay, clock adjustment. Một event có occurred_at sớm hơn chưa chắc đến broker trước hoặc là nguyên nhân của event khác.

Khi cần thứ tự nghiệp vụ, dùng **sequence/version cấp bởi owner có quyền commit**, hoặc các cơ chế logic clock phù hợp, không dựa duy nhất vào wall-clock time.

### 13.6. Order delivery và order processing

Một broker có thể giao M1 rồi M2 đúng thứ tự, nhưng consumer:

~~~text
receive M1 → start async work (chậm)
receive M2 → start async work (nhanh)
M2 commits before M1
~~~

Thứ tự giao không tự bảo đảm **thứ tự hoàn tất tác dụng**. Nếu effect phụ thuộc nhau, cần xử lý tuần tự theo key, commit liên tiếp hoặc kiểm soát version/buffer.

### 13.7. Ordering và duplicate cùng xảy ra

Một message M1 có thể xử lý rồi redeliver sau khi M2 đã commit. Consumer vừa cần **dedup M1**, vừa không làm state từ version 2 quay lại version 1. Idempotency theo event_id chỉ bảo vệ số lần effect của M1, còn **version/transition checks** bảo vệ đúng thứ tự trạng thái.

## 14. Consumer group, competing consumers và fan-out

### 14.1. Một nhóm chia công việc

Trong work-queue hoặc log consumer group, nhiều worker cùng một **nhóm logic** có thể chia lượng message để tăng throughput:

~~~text
Topic / Queue: ShipOrder
          |
        Group shipping
        ├── Worker A
        ├── Worker B
        └── Worker C
~~~

Nếu có 100 công việc độc lập, nhóm có thể phân chia để hoàn thành nhanh hơn một worker, tới giới hạn CPU, DB, network và broker. Nhưng **một message bị retry** vẫn có thể được worker khác nhận; phải có idempotency trong toàn nhóm.

### 14.2. Nhiều nhóm để nhận cùng event

~~~text
Topic OrderConfirmed
      |
      ├── consumer group inventory
      ├── consumer group notification
      ├── consumer group analytics
      └── consumer group fraud-detection
~~~

Nếu ba nhóm đều cần event, không nên gộp chúng vào **một** competing group chỉ để “chia tải”, vì mỗi nhóm sẽ thiếu event nếu broker giao mỗi bản ghi logic cho đúng một worker trong group đó. Ngược lại, một nhóm có nhiều instance là để **chia nhiệm vụ của cùng trách nhiệm**.

### 14.3. Số worker và số partition

Trong một số hệ log có một active consumer cho mỗi partition trong group, một topic với bốn partition thường không thể chạy tám worker đều hoạt động độc lập để xử lý cùng partition tại một thời điểm theo cơ chế đơn giản. Worker vượt partition có thể nhàn rỗi.

Thêm partition có thể tăng parallelism nhưng thay đổi cách key được map, trật tự và tính ổn định routing. Trong work queue truyền thống, giới hạn parallelism có thể dựa vào số message in flight, prefetch, connection, concurrency cap, không nhất thiết là partition count.

### 14.4. Rebalance và công việc đang chạy

Khi worker join/leave hoặc partition ownership đổi, một partition có thể chuyển sang worker mới. Worker cũ có thể vẫn có một HTTP request/DB job **đang chạy** dù quyền đọc mới đã chuyển. Cần kiểm soát lifecycle, pause/cancel, checkpoint và idempotency/fencing theo mức yêu cầu.

Không cam kết “broker sẽ không bao giờ giao cùng event cho hai worker” dưới mọi network split, timeout và crash.

### 14.5. Prefetch và số message chưa ACK

Một consumer nhận trước 100 message nhưng chỉ thực thi 5 message đồng thời có thể giữ 95 message đang chờ trong memory/lease. Nếu worker chết, các message đó cần được giao lại; nếu timeout ngắn, duplicate có thể xảy ra khi chúng chưa từng được xử lý.

Prefetch phải phù hợp **memory budget, processing time, heartbeat/visibility và throughput**, không chỉ tối đa hóa tốc độ lấy message.

### 14.6. Pull và push consumer

- **Push:** broker chủ động chuyển message tới consumer theo cơ chế được cấu hình; cần flow control để tránh dồn quá nhiều.
- **Pull:** consumer yêu cầu batch/message theo khả năng; có thể tự điều chỉnh tốc độ nhưng vẫn có thể fetch/prefetch quá lớn.
- **Long polling/streaming:** giúp tránh vòng hỏi dồn dập khi queue trống.

Cách nào cũng có thể quá tải nếu thiếu bounded concurrency và retry budget.

## 15. Backpressure, queue growth và giới hạn tài nguyên

Queue giúp tách thời gian phát và xử lý, nhưng **không biến năng lực xử lý hữu hạn thành vô hạn**.

### 15.1. Khi tốc độ đến lớn hơn tốc độ phục vụ

Gọi \(\lambda\) là tốc độ message đến và \(\mu\) là tốc độ xử lý hoàn tất của toàn bộ consumer.

Trong khoảng thời gian mà \(\lambda>\mu\), backlog lý tưởng tăng xấp xỉ:

\[
\Delta Q \approx (\lambda-\mu)\,\Delta t.
\]

Ví dụ producer tạo 500 message/giây, nhóm consumer xử lý 300 message/giây trong 60 giây:

\[
\Delta Q \approx (500-300)\times60=12\,000.
\]

Đây là phép tính thô bỏ qua retry, message kích thước khác nhau và biến động tốc độ. Nó giải thích vì sao **queue dài lên liên tục** là dấu hiệu hệ thống không theo kịp trong điều kiện đó.

### 15.2. Little's Law và thời gian trong hệ thống

Với hệ **ổn định** và phạm vi đo nhất quán, định luật Little:

\[
L=\lambda W,
\]

trong đó \(L\) là số công việc trung bình đang nằm trong hệ, \(\lambda\) là throughput ổn định, \(W\) là thời gian một công việc ở trong hệ.

Nếu hệ hoàn thành 100 job/giây ổn định và mỗi job từ khi vào đến khi hoàn tất trung bình 0,5 giây, có trung bình khoảng 50 job đang ở trong hệ. Không suy từ đó rằng tạo 500 job in flight sẽ làm throughput tăng 10 lần nếu dependency đã bão hòa.

### 15.3. Backpressure là gì?

**Backpressure** là tín hiệu hoặc cơ chế khiến upstream **giảm tốc độ tạo/nhận việc** khi downstream thiếu khả năng xử lý.

Có thể thực hiện bằng:

- Bounded queue hoặc quota trên lượng backlog.
- Rate limiter/admission control tại API producer.
- Giới hạn batch size, prefetch và consumer concurrency.
- Trả HTTP 429/503 hoặc báo chờ theo hợp đồng.
- Chuyển việc sang lưu trữ bền khác có quota.
- Tạm dừng producer/partition hoặc giảm nhịp lấy dữ liệu.
- Tự động scale consumer khi **dependency thật còn năng lực**, có giới hạn.

Một queue vô hạn chỉ che quá tải cho tới khi bộ nhớ/disk/retention chạm ngưỡng, rồi gây lỗi khó phục hồi hơn.

### 15.4. Chỉ tăng worker không chắc giúp

Nếu bottleneck là DB chỉ xử lý được 100 transaction/giây, tăng consumer từ 10 lên 100 có thể làm:

- Pool connection đầy.
- DB lock wait tăng.
- Retry/timeout tăng.
- Độ trễ đuôi p99 tăng.
- Hàng đợi giảm ít hoặc không giảm.

Cần đo **service rate của stage chậm nhất**, không nhân worker vô hạn.

### 15.5. Retry storm góp phần vào backlog

Nếu 500 message mới/giây cộng 200 retries/giây cùng vào dependency chỉ xử lý 400/giây, effective arrival là 700/giây và backlog tăng nhanh hơn. Nên tách chỉ số **new messages, retries, redeliveries**, giới hạn tổng lưu lượng tới dependency và dùng backoff/jitter.

### 15.6. Kích thước message và chi phí storage

Queue có 100.000 message không nhất thiết cùng chi phí: 100.000 event 1 KiB khác 100.000 event 1 MiB. Với payload lớn, thường cân nhắc lưu object trong object storage rồi gửi **tham chiếu có kiểm soát**:

~~~text
message:
  event_id: evt-7c21
  object_key: bucket/orders/O100/report.json
  checksum: ...
  expires_at: ...
~~~

Nhưng object tham chiếu phải còn tồn tại đủ lâu, có quyền truy cập phù hợp và hỗ trợ retry; nếu object đã xóa trong khi message còn retention, consumer sẽ lỗi.

### 15.7. Queue age và user experience

Một message nằm chờ 30 phút có thể vẫn được xử lý thành công theo broker, nhưng với người dùng đợi email xác nhận trong 1 phút thì đó là **vi phạm SLA/SLO nghiệp vụ**. Cần theo dõi **age of oldest unprocessed message**, end-to-end completion time và deadline, không chỉ số message chưa ACK.

## 16. Exactly-once ở hệ log: phạm vi giao dịch và tác dụng ngoài hệ

### 16.1. Đọc từ log rồi ghi ra log khác

Một nền tảng stream có thể hỗ trợ transaction bao gồm **output records và consumer offsets**. Khi được cấu hình/triển khai đúng, kết quả của một phép đọc–xử lý–ghi **trong hệ log đó** có thể đạt exactly-once processing semantics theo hợp đồng.

~~~text
Input topic → stream processor → Output topic
                 |
          Transaction:
           output records
           + consumed offsets
~~~

Điều đó có thể tránh output bị ghi hai lần khi processor retry, trong phạm vi transaction và consumer isolation mà broker cung cấp.

### 16.2. Viết sang DB độc lập là vấn đề khác

Nếu processor vừa commit output topic vừa gọi một DB không tham gia transaction, crash giữa hai nơi vẫn gây kết quả một phần. Không thể lấy chữ “exactly once” của một stream framework rồi suy DB, email, payment API cũng sẽ được cập nhật nguyên tử.

Để bảo vệ DB effect, vẫn cần **idempotency keys, transactional inbox/outbox, upsert có version, hoặc cơ chế transaction ngoài được hỗ trợ**.

### 16.3. Producer idempotence và transactional producer

Một producer idempotent có thể ngăn duplicate records do retry trong **phạm vi** được broker xác định bằng session/sequence/partition/producer ID. Producer transaction có thể gộp nhiều writes và xử lý offset theo hợp đồng nền tảng.

Tuy nhiên:

- Một API có thể tạo hai sự kiện khác ID cho cùng một click.
- Consumer có thể replay.
- Side effect ngoài broker không nằm trong transaction.
- Retention, expiration và schema change vẫn có thể làm job thất bại.

**Idempotent producer không thay business idempotency.**

### 16.4. “Exactly once” không loại bỏ mọi lỗi

Ngay cả khi output log exactly-once, event có thể bị phân loại không hợp lệ và đưa vào DLQ; dependency có thể down quá deadline; service có thể cần compensation khi thay đổi đã commit ở hệ khác. *Exactly once* nói về **semantics của một thao tác trong phạm vi cụ thể**, không phải bảo đảm mọi workflow luôn hoàn tất.

### 16.5. Một checklist để đánh giá tuyên bố exactly-once

Hỏi người thiết kế hoặc tài liệu nền tảng:

1. Định nghĩa **một lần** là “delivery”, “record xuất hiện” hay “business effect”?
2. Phạm vi gồm broker, DB, object storage, email, external provider nào?
3. Bảo đảm có hiệu lực qua producer restart/consumer rebalance/network partition không?
4. Các điều kiện retention và retry/failure model ra sao?
5. Khi một message được replay có chủ đích, semantics còn áp dụng thế nào?
6. Có idempotency key/transaction nào bảo vệ external effect?
7. Đo/đối soát thế nào để phát hiện khác biệt so với nguồn sự thật?

Nếu không trả lời được, không nên dựa vào nhãn “exactly-once” để thiết kế giao dịch quan trọng.

## 17. Event schema, thay đổi phiên bản và hợp đồng dữ liệu

Một event có thể còn trong broker/retention khi đã có nhiều phiên bản consumer đang chạy. Producer đổi payload thiếu kiểm soát có thể làm thông điệp cũ thành **poison message**.

### 17.1. Các trường contract thường cần

~~~json
{
  "event_id": "evt-7c21",
  "event_type": "OrderConfirmed",
  "schema_version": 2,
  "aggregate_id": "O100",
  "aggregate_version": 3,
  "occurred_at": "2026-11-29T09:00:00Z",
  "correlation_id": "req-9d31",
  "payload": {
    "order_id": "O100",
    "currency": "VND",
    "total_amount": "65000.00",
    "items": [{"product_id": "P01", "quantity": 2}]
  }
}
~~~

Giá tiền biểu diễn dạng chuỗi thập phân là một **lựa chọn contract minh họa** tránh nhầm số thực nhị phân; schema thật cần quy định scale, currency, precision và validation cụ thể.

### 17.2. Tương thích ngược/xuôi

- **Backward compatibility:** consumer/reader mới đọc được dữ liệu/event từ producer cũ theo quy tắc định nghĩa.
- **Forward compatibility:** consumer/reader cũ xử lý được phần dữ liệu mới hoặc bỏ qua trường mới một cách an toàn theo hợp đồng.
- **Breaking change:** đổi tên/loại trường, đổi đơn vị tiền hoặc nghĩa của status có thể phá consumer dù JSON vẫn parse được.

Không mặc định mọi schema registry định nghĩa backward/forward giống nhau; cần xem loại schema và rule.

### 17.3. Thêm trường tùy chọn

Một thay đổi từ v1 sang v2 thêm `currency` có thể tương thích nếu consumer cũ bỏ qua trường không biết, consumer mới có default/validation phù hợp cho sự kiện cũ. Nhưng nếu đơn vị `total_amount` từ đồng sang nghìn đồng mà không đổi version/semantics, đó là **lỗi nghiêm trọng** dù cấu trúc dữ liệu vẫn tương tự.

### 17.4. Consumer mới phải tính tới message cũ

Consumer deploy hôm nay có thể đọc event được publish sáu tháng trước qua replay. Nếu chỉ test payload mới, bản cũ dễ vào DLQ. Nên có fixture theo version, bộ chuyển đổi dữ liệu và chính sách hỗ trợ hết hạn phiên bản.

### 17.5. Event type và semantic stability

Không dùng cùng tên `OrderConfirmed` để biểu diễn lúc thì “DB đã lưu DRAFT”, lúc thì “payment đã settled”, nếu người nhận dựa vào tên ấy để giao hàng. Event type là **hợp đồng nghiệp vụ**, không chỉ tên class nội bộ.

### 17.6. Tránh nhồi dữ liệu nhạy cảm

Broker có thể giữ event, sao chép tới nhiều subscription và cho phép replay. Giảm thiểu payload, không đưa mật khẩu/token hoặc thông tin cá nhân không cần thiết. Với event mang ID tham chiếu, consumer có thể fetch dữ liệu qua API đã phân quyền nếu cần, nhưng phải xét availability và khả năng dữ liệu đổi sau thời điểm event.

### 17.7. Thay đổi consumer không phá hàng đợi đang chạy

Một quá trình triển khai nên kiểm tra: producer mới ↔ consumer cũ, producer cũ ↔ consumer mới, các events trong retention và dữ liệu DLQ. Nếu không thể đọc mọi phiên bản, cân nhắc triển khai song song handler hoặc migration/replay theo phạm vi có kiểm soát.

## 18. Quan sát vận hành: biết khi nào queue khỏe

Một queue “không có lỗi đỏ” chưa chắc khỏe nếu message đang nằm chờ quá lâu hoặc bị xử lý lặp. Các metric quan trọng cần gắn với **dịch vụ, nhóm consumer, topic/queue và loại tác dụng**.

### 18.1. Độ sâu backlog (*queue depth*)

Số message đang chờ/chưa ACK có thể báo lượng công việc còn lại, nhưng ngữ nghĩa khác nhau theo queue/log: một log giữ record đã xử lý trong retention vẫn có physical record count rất lớn; dùng **consumer lag** thay vì đếm toàn bộ record làm backlog.

### 18.2. Consumer lag

Với log theo offset, một cách khái quát:

\[
\text{lag} \approx \text{latest available offset} - \text{committed consumer progress}.
\]

Offset, transaction isolation và partition count khác nhau theo broker; metric do hệ cung cấp nên dùng đúng định nghĩa. Lag lớn có thể do message đến nhanh, worker chậm hoặc bị kẹt ở một partition.

### 18.3. Age of oldest message

Một số metric hữu ích:

- Tuổi message cũ nhất chưa được xử lý.
- Thời gian từ producer commit nghiệp vụ tới event publish.
- Thời gian từ event publish tới consumer commit effect.
- Thời gian end-to-end một nghiệp vụ cần nhiều service.
- p50/p95/p99 của từng giai đoạn.

Thông lượng cao vẫn có thể đi cùng **một số message kẹt rất lâu**. Nếu chỉ nhìn average, người dùng có thể chịu hậu quả khó thấy.

### 18.4. Retry, duplicate và DLQ metrics

Theo dõi theo event_type/consumer:

- Attempt rate, redelivery count.
- Transient vs permanent error.
- DLQ ingress, age và chưa xử lý.
- Dedup hit rate (message lặp có thật).
- Idempotency conflict bất thường.
- Backlog outbox chưa publish.
- Business reconciliation mismatch.

Một đợt tăng dedup hit đột ngột có thể báo visibility timeout quá ngắn, consumer restart, producer retry storm hoặc relay lỗi checkpoint.

### 18.5. Trace qua nhiều dịch vụ

`correlation_id` giúp nối trace giữa API, outbox, relay, broker và consumer. Nhưng **event_id** và **business operation ID** mới giúp kiểm tra duplicate; correlation ID không tự cung cấp uniqueness. Ghi log cần tránh payload nhạy cảm và tuân thủ chính sách retention.

### 18.6. SLO được định nghĩa bằng tác dụng nghiệp vụ

Ví dụ:

- 99% đơn đã xác nhận có reservation trong 2 phút.
- 99.9% email thông báo được ghi nhận gửi trong 5 phút.
- Không có hơn một lần trừ tồn cho cùng reservation business key.
- DLQ critical không tồn quá một khoảng quy định.
- Outbox lag p99 nhỏ hơn một ngưỡng được quản trị.

Các tỷ lệ/ngưỡng trên chỉ là **ví dụ chỉ tiêu**, không phải mặc định phù hợp mọi hệ. Phải đo từ dữ liệu thật và định nghĩa phạm vi thành công.

### 18.7. Alert trên xu hướng, không chỉ một lần spike

Một spike ngắn queue depth trong giờ cao điểm có thể bình thường nếu hệ hấp thụ và giảm backlog trước deadline. Ngược lại lag liên tục tăng hoặc DLQ tuổi ngày càng cao cần điều tra. Alert nên kết hợp **tốc độ tăng backlog, tuổi message, error rate và resource saturation** để tránh nhiễu.

## 19. Bảo mật, quyền truy cập và vận hành an toàn

### 19.1. Producer/consumer identity

Broker cần chính sách authentication/authorization cho từng service: ai được publish topic nào, subscribe group nào, replay dữ liệu bao xa và quản lý DLQ. Không cấp mọi worker quyền đọc mọi topic chỉ vì cùng cluster.

### 19.2. Encryption và dữ liệu nhạy cảm

Sử dụng kênh bảo vệ phù hợp khi truyền dữ liệu, bảo vệ dữ liệu lưu trên broker theo threat model, quản lý secrets và giảm payload nhạy cảm. Retention dài và fan-out có thể khiến một thông tin cá nhân tồn tại ở nhiều hệ hơn dự kiến.

### 19.3. Multi-tenant isolation

Nếu queue chứa message của nhiều tenant, phải xác định tenant trong contract và kiểm tra quyền trước khi thực hiện side effect. Một consumer chỉ dựa vào `aggregate_id` mà không kiểm tra tenant scope có thể sửa nhầm dữ liệu giữa tenant khi ID trùng.

Idempotency key có thể cần thêm `tenant_id`, chẳng hạn `(tenant_id, consumer_name, event_id)`, tùy cách sinh event ID và phạm vi phân quyền.

### 19.4. Replay là hành động có tác dụng

Cho phép replay event lịch sử có thể khiến downstream chạy lại email, webhook hoặc thanh toán nếu consumer không idempotent. Quyền replay/clear DLQ nên được kiểm soát, có dry-run hoặc chọn phạm vi, kèm audit và rollback/compensation plan.

### 19.5. DLQ có thể chứa dữ liệu độc hại hoặc lỗi

Payload không parse được, quá lớn hoặc có dữ liệu do client kiểm soát vẫn cần validate/schema/rate limit khi replay. Không copy nguyên thông điệp lỗi vào log hoặc giao diện quản trị không che dữ liệu nhạy cảm.

### 19.6. Bảo vệ broker và đường vận hành

Cần backup/replication policy phù hợp, giám sát dung lượng/disk/network, certificate rotation, least privilege, resource quotas, capacity planning và kịch bản failover. Một queue giúp tách dịch vụ **không loại bỏ** nhu cầu vận hành broker như một thành phần quan trọng.

## 20. Case study: vòng đời một đơn hàng qua nhiều dịch vụ

Xét một hệ gồm Order Service, Inventory Service, Payment Service, Notification Service và Analytics Service. Mỗi service có database riêng và trao đổi event qua broker. Ta cần giữ bất biến: **một ý định tạo đơn không tạo nhiều đơn; một lần xác nhận đơn không trừ tồn nhiều lần; thanh toán không bị thu hai lần; dữ liệu báo cáo có thể trễ nhưng sửa được**.

### 20.1. Phân ranh giới ngay từ yêu cầu

| Tác vụ | Mức đúng đắn cần thiết | Được trễ? | Chống xử lý lặp bằng gì? |
|---|---|---|---|
| Tạo Order từ request người dùng | Một order cho mỗi idempotency key | Không thể mất sau khi báo thành công | Unique request key trong DB |
| Publish OrderCreated | Phải có đường phát từ committed order | Có thể trễ có giới hạn | Transactional outbox |
| Đặt giữ tồn kho | Một reservation hợp lệ/line | Có thể chờ | Business key + atomic DB transaction |
| Gọi payment provider | Không thu lặp một ý định thanh toán | Theo deadline nghiệp vụ | Provider idempotency + reconciliation |
| Gửi thông báo | Chính sách rõ về trùng và trễ | Thường có | Send intent, provider key nếu có |
| Cập nhật Analytics | Có thể rebuild/lag | Có | Version, dedup, reconcile |

**Chữ “một lần” cần gắn với khóa đúng:** một order có thể được refund nhiều phần, nhiều email hợp lệ có thể gửi cho nhiều người; không được khóa mọi effect chỉ theo order_id nếu nghiệp vụ có nhiều lần hợp lệ.

### 20.2. Sơ đồ xử lý

~~~text
Client
  |
  | POST /orders (Idempotency-Key = K)
  v
Order Service
  | DB transaction:
  |   unique(K) -> create O100
  |   insert outbox OrderCreated(evt-A)
  v
Order Database
  |
  | Outbox relay
  v
Broker [OrderCreated]
  |
  +--> Inventory group:
  |      DB transaction:
  |        inbox(evt-A)
  |        reservation unique(O100, item_key)
  |        outbox InventoryReserved(evt-B)
  |
  +--> Analytics group:
  |      idempotent read model/projection
  |
  v
Broker [InventoryReserved]
  |
  v
Order/Payment coordinator:
    check state/version
    create PaymentIntent unique(O100, payment_kind)
    durable send intent -> call provider with idempotency key
    reconcile status, then emit PaymentSettled
  |
  v
Order status → Notification outbox → Email worker
~~~

Sơ đồ là **một mô hình khả dĩ**, không phải giao dịch duy nhất toàn cục. Quy trình thanh toán cần hợp đồng/provider cụ thể, hạn mức, bảo mật và trạng thái lỗi.

### 20.3. Idempotency ngay ở request đầu vào

Giả sử client timeout rồi retry request tạo đơn với cùng idempotency key K:

~~~text
Request 1: K → tạo O100, DB commit; response bị mất
Request 2: K → đọc kết quả O100 đã commit; không tạo O101
~~~

Dùng unique constraint ở **điểm ghi nghiệp vụ** để chống hai request chạy song song. Có thể lưu hash của payload gốc với K để từ chối trường hợp cùng key nhưng input khác, thay vì trả nhầm kết quả cho một yêu cầu khác.

### 20.4. Reservation là nguồn sự thật

Nếu event OrderCreated bị giao ba lần, Inventory Service không tạo ba reservation. Một thiết kế có bảng:

~~~text
StockReservations(
  order_id, line_id, product_id, warehouse_id,
  quantity, state
)

Unique business key: (order_id, line_id, reservation_kind)
~~~

Một reservation đã được commit có thể trả lại cùng kết quả khi xử lý bản giao lại. Lưu ý **cancel reservation** là một event/chuyển trạng thái hợp lệ khác; không bỏ vì order_id từng được nhìn thấy.

### 20.5. Tồn kho thiếu là business failure, không phải retry vô hạn

Nếu chỉ còn 1 sản phẩm nhưng đơn yêu cầu 2, consumer cần quyết định **thiếu tồn kho** là kết quả nghiệp vụ có thể kết thúc, ví dụ phát `InventoryRejected`. Retry vô hạn không tự tạo thêm stock; nếu hệ có restock event thì phải có workflow chờ theo hợp đồng.

Ngược lại DB timeout có thể được retry vì chưa biết transaction đã commit chưa; dùng idempotency/đối soát để xác định trạng thái.

### 20.6. Thanh toán và trạng thái không xác định

Worker gọi Payment Provider với key `pay-O100-first-charge`, provider thực thi nhưng response bị mất. Worker **không** tạo key mới rồi gọi charge tiếp. Nó retry cùng key hoặc truy vấn trạng thái theo API provider, xử lý timeout theo contract. Nếu provider không hỗ trợ idempotency và truy vấn trạng thái, phải nói rõ không thể bảo đảm business effect exactly once chỉ bằng message queue.

### 20.7. Bù trừ trong workflow kéo dài

Có thể payment settled rồi reservation fail, hoặc reservation thành công nhưng payment bị từ chối. Các transaction cục bộ không rollback đồng bộ mọi service. Hệ cần workflow có trạng thái/saga và **compensating actions** phù hợp, ví dụ trả lại reservation hoặc refund theo chính sách.

Compensation không phải luôn “undo chính xác”: gửi email không thể thu hồi; refund có thể có phí và độ trễ. Mỗi bước cần idempotency, retry và quan sát.

### 20.8. Consumer không tự quyết định mọi sự thật

Notification nhận evt-OrderConfirmed quá muộn khi đơn đã cancelled. Nó có thể phải kiểm tra contract: event có nghĩa “gửi email xác nhận tại thời điểm đó” hay “chỉ gửi nếu đơn hiện còn CONFIRMED”? Câu trả lời thuộc **nghiệp vụ**, không thể suy chỉ từ tên topic.

### 20.9. Kết thúc workflow không đồng nghĩa broker hết message

Một đơn có thể đã DELIVERED nhưng event vẫn còn trong log do retention, hoặc có bản sao trong DLQ. Những bản ghi ấy không tạo lại giao dịch khi consumer có idempotency đúng. **Tiến độ nghiệp vụ** được quyết định bởi nguồn trạng thái authoritative và ràng buộc, không phải việc vật lý mọi bản ghi đã biến mất.

## 21. Ví dụ code thiết kế idempotent consumer với SQLite

Ví dụ nhỏ dưới đây dùng **SQLite để minh họa tính nguyên tử DB cục bộ**, không tự kết nối broker. Nó có tác dụng giúp người học hiểu chính xác logic xử lý lặp. Dùng trong sản phẩm cần lựa chọn isolation, schema, concurrency, connection pool và lỗi theo DBMS thật.

### 21.1. Tạo bảng

~~~python
import sqlite3


def create_schema(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS inventory (
            product_id TEXT PRIMARY KEY,
            available INTEGER NOT NULL CHECK (available >= 0),
            reserved INTEGER NOT NULL CHECK (reserved >= 0)
        );

        CREATE TABLE IF NOT EXISTS processed_messages (
            consumer_name TEXT NOT NULL,
            event_id TEXT NOT NULL,
            PRIMARY KEY (consumer_name, event_id)
        );

        CREATE TABLE IF NOT EXISTS reservations (
            order_id TEXT NOT NULL,
            line_no INTEGER NOT NULL,
            product_id TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK (quantity > 0),
            PRIMARY KEY (order_id, line_no)
        );
    """)
~~~

### 21.2. Xử lý một event bằng một transaction

~~~python
def reserve_once(
    conn: sqlite3.Connection,
    *,
    event_id: str,
    order_id: str,
    line_no: int,
    product_id: str,
    quantity: int,
) -> str:
    if not event_id or not order_id or not product_id:
        raise ValueError("ID không được rỗng")
    if line_no < 1 or quantity < 1:
        raise ValueError("line_no và quantity phải nguyên dương")

    # Giả định conn này không bị dùng đồng thời từ nhiều thread.
    try:
        conn.execute("BEGIN IMMEDIATE")
        marker = conn.execute(
            "INSERT OR IGNORE INTO processed_messages "
            "(consumer_name, event_id) VALUES (?, ?)",
            ("inventory-reserver", event_id),
        )
        if marker.rowcount == 0:
            conn.rollback()
            return "DUPLICATE"

        # Giữ bất biến một reservation cho mỗi (order_id, line_no).
        conn.execute(
            "INSERT INTO reservations "
            "(order_id, line_no, product_id, quantity) "
            "VALUES (?, ?, ?, ?)",
            (order_id, line_no, product_id, quantity),
        )

        changed = conn.execute(
            "UPDATE inventory SET available = available - ?, "
            "reserved = reserved + ? "
            "WHERE product_id = ? AND available >= ?",
            (quantity, quantity, product_id, quantity),
        )
        if changed.rowcount != 1:
            conn.rollback()  # Cả marker và reservation đều rollback.
            return "INSUFFICIENT_OR_UNKNOWN_PRODUCT"

        conn.commit()
        return "RESERVED"

    except Exception:
        conn.rollback()
        raise
~~~

Trong một consumer broker thật: **ACK chỉ sau kết quả RESERVE được commit hoặc DUPLICATE đã biết commit trước**. Với `INSUFFICIENT_OR_UNKNOWN_PRODUCT`, policy nghiệp vụ có thể phát rejection và commit một trạng thái thất bại bền vững; không ACK thành công/không retry vô hạn nếu chưa có quy trình xử lý trạng thái ấy.

### 21.3. Thử gọi hai lần với cùng event

~~~python
def demo() -> None:
    conn = sqlite3.connect(":memory:", isolation_level=None)
    try:
        create_schema(conn)
        conn.execute(
            "INSERT INTO inventory(product_id, available, reserved) "
            "VALUES ('P01', 5, 0)"
        )

        first = reserve_once(
            conn, event_id="evt-A", order_id="O100",
            line_no=1, product_id="P01", quantity=2,
        )
        again = reserve_once(
            conn, event_id="evt-A", order_id="O100",
            line_no=1, product_id="P01", quantity=2,
        )

        assert first == "RESERVED"
        assert again == "DUPLICATE"

        stock = conn.execute(
            "SELECT available, reserved FROM inventory "
            "WHERE product_id = 'P01'"
        ).fetchone()
        assert stock == (3, 2)
    finally:
        conn.close()


if __name__ == "__main__":
    demo()
~~~

Ví dụ có một connection và không thử race nhiều process. DBMS thật vẫn cần kiểm chứng concurrency/locking, xử lý unique conflict, lỗi transaction, timeout, và thống nhất business key/event payload.

### 21.4. Vì sao cần business key ngoài event ID?

Nếu cùng request người dùng tạo ra **hai event_id khác nhau** cho cùng reservation, dedup theo event_id không phát hiện. `PRIMARY KEY (order_id, line_no)` ở Reservations ngăn tạo hai reservation cho một dòng đơn theo mô hình, và transaction rollback cả marker khi gặp unique conflict. Cần thêm logic phân biệt “same operation replay với ID khác” và “đụng độ dữ liệu nghiêm trọng” theo hợp đồng.

### 21.5. Cơ chế no-op và kết quả quan sát được

Nhận lại evt-A không làm stock từ 3 xuống 1. Tuy nhiên nếu một event **khác** yêu cầu bổ sung 1 sản phẩm cho cùng đơn, cần một business key/operation version khác phù hợp; không được coi mọi thay đổi trên order là duplicate chỉ vì order_id trùng.

### 21.6. Giới hạn của demo

- Không có broker hay ACK thực, nên chỉ minh họa transaction/idempotency.
- SQLite trong memory không có khả năng phục hồi qua process crash như DB lưu bền trên đĩa.
- Không có multi-warehouse stock, refund, partial reservation hoặc saga.
- Chưa có timeout hay retry policy cho DB/lock.
- `INSERT OR IGNORE` là cú pháp SQLite, các DBMS khác có cách xử lý conflict khác nhau.
- Nên dùng event schema/validation nghiêm ngặt trước khi ghi DB.

Mục tiêu học tập là thấy **business effect và marker cùng transaction**, không tuyên bố đoạn code triển khai đầy đủ hệ thống kho thực.

## 22. Kiểm thử lỗi, crash và bất biến

Test một happy path không chứng minh hệ thống chịu được duplicate. Cần chủ động đặt lỗi ở **các ranh giới commit và ACK**.

### 22.1. Ma trận fault injection

| Vị trí giả lập lỗi | Kết quả mong muốn | Kiểm tra |
|---|---|---|
| Trước DB nguồn commit | Không có order, không có outbox | Transaction rollback |
| Sau DB commit, trước relay đọc | Order/outbox còn, relay phục hồi | Outbox backlog và publish sau |
| Broker nhận, ACK producer mất | Có thể publish lặp | Event ID ổn định, consumer dedup |
| Relay publish rồi crash trước checkpoint | Có thể publish lại | Không nhân đôi DB effect |
| Consumer nhận rồi crash trước BEGIN | Redelivery | Effect chưa ghi |
| Consumer rollback giữa marker/effect | Retry chạy lại | Không có marker “hoàn tất giả” |
| Consumer commit effect rồi crash trước ACK | Redelivery | Chỉ một effect được commit |
| Hai consumer nhận cùng event song song | Một transaction thắng/khác xử lý conflict | Business state không lặp |
| Event version 3 tới trước version 2 | Không được đảo state tùy ý | Gap buffer/retry/reconcile |
| Broker/DB down lâu hơn deadline | Job chưa hoàn tất, alert/DLQ | Không im lặng mất trạng thái |
| Provider timeout sau khi đã thu tiền | Không được thu hai lần | Provider key/status reconciliation |
| Replay sự kiện một tháng tuổi | Business effect vẫn đúng | Retention/dedup horizon |

### 22.2. Thuộc tính cần test

- **Safety:** cùng một idempotency key không tạo nhiều tác dụng không mong muốn.
- **Liveness:** nếu dependency hồi phục và retry policy còn hiệu lực, công việc có đường tiếp tục.
- **Ordering:** version không bị lùi, transition hợp lệ.
- **Durability:** sau commit theo hợp đồng, crash không làm mất nguồn sự thật.
- **Isolation:** hai worker race không vượt qua unique constraints/atomic update.
- **Observability:** lỗi không bị nuốt mà có trace, metric, DLQ hoặc business status.
- **Recoverability:** có thể replay/rebuild mà không làm hỏng state.

### 22.3. Kiểm thử kết quả thay vì đếm lời gọi

Một worker có thể chạy code xử lý cùng message ba lần mà vẫn đúng nếu chỉ một transaction tạo reservation. Test nên assert **số bản ghi reservation, tồn kho cuối, trạng thái đơn, số charge provider và số event downstream có hiệu quả**, không chỉ assert “handler được gọi đúng một lần”.

### 22.4. Kiểm thử consumer khi thiếu thứ tự

Tạo sự kiện `OrderCreated(v1)`, `OrderConfirmed(v2)`, `OrderCancelled(v3)` rồi thử các thứ tự delivery:

~~~text
v1, v2, v3
v1, v3, v2
v2, v1, v3
v3, v2, v1
v1, v1, v2, v3, v2
~~~

Cách ứng xử đúng phải được **định nghĩa theo state machine và source of truth**. Ví dụ nếu v3 tới trước v2, có thể buffer/reconcile thay vì áp v3 vào state không có predecessor. Nếu v2 tới muộn sau v3, không được khôi phục CONFIRMED.

### 22.5. Kiểm thử redelivery kéo dài

Cho một message xử lý lâu hơn visibility timeout, giả lập lease hết rồi cho worker khác nhận. Quan sát A và B đều chạy; xác nhận fencing/idempotency/transaction bảo vệ tác dụng. Không lấy thời gian xử lý thường ngày để khẳng định không thể vượt timeout trong khi GC pause, DB lock hoặc network delay xuất hiện.

### 22.6. Kiểm thử DLQ và replay

- Message sai schema → chuyển DLQ với metadata có ích.
- Fix consumer/schema → replay một bản có kiểm soát.
- Nếu event đã commit một phần trong hệ ngoài, replay phải không tạo tác dụng trùng.
- Nếu replay batch lớn, giới hạn tốc độ để không gây quá tải.
- Xác nhận DLQ giảm theo trạng thái nghiệp vụ chứ không chỉ bị xóa vật lý.

### 22.7. Chaos testing phải có giới hạn

Cố tình kill worker, ngắt mạng hoặc tạm dừng DB có thể giúp kiểm thử trong môi trường thử nghiệm được kiểm soát. Không dùng fault injection trên hệ sản xuất khi chưa được phê duyệt và có runbook/giới hạn blast radius. Bài học này giải thích phương pháp, không yêu cầu làm gián đoạn hệ thống thật.

## 23. Quy trình chọn mô hình queue, giao nhận và xử lý lặp

Không có một broker/mức bảo đảm đúng cho mọi bài toán. Hãy bắt đầu bằng **sự thật nghiệp vụ và điều kiện lỗi**, rồi mới chọn công nghệ.

### 23.1. Bước 1 — Viết rõ thao tác cần làm

Với mỗi message, xác định:

- Đây là **event** thông báo sự thật đã commit hay **command** yêu cầu thực hiện hành động?
- Có một owner chính hay nhiều consumer độc lập?
- Business effect là ghi DB, tạo file, gọi HTTP, gửi email hay trừ tiền?
- Nếu làm lại một lần, hậu quả là gì?
- Ai là nguồn sự thật và có thể query trạng thái đã xảy ra không?
- Khi job không thể hoàn thành, nghiệp vụ muốn hủy, bù trừ hay chờ?

Nếu không biết effect bị lặp có nguy hiểm hay không, chưa đủ thông tin để chọn at-most/at-least/exactly-once.

### 23.2. Bước 2 — Xác định loss budget

Có hệ chấp nhận mất một số sự kiện telemetry không quan trọng để tiết kiệm tài nguyên. Có hệ không chấp nhận mất một lệnh xác nhận đơn hay ghi bút toán.

- **Có thể mất một phần:** at-most-once hoặc best-effort có thể phù hợp khi được chấp nhận rõ.
- **Không được âm thầm bỏ sót:** cần durable publish/outbox và at-least-once cùng retry/DLQ.
- **Không được nhân đôi effect:** thêm business idempotency, marker/constraint hoặc transactional sink.
- **Cần kết quả bên ngoài chỉ một lần:** kiểm tra provider có idempotency/reconciliation hay không, không chỉ cấu hình broker.

### 23.3. Bước 3 — Phân biệt workflow và fan-out

- Một job chỉ một worker chịu trách nhiệm → work queue/competing consumers.
- Một sự kiện có nhiều dịch vụ quan tâm → topic/pub-sub với subscription/group riêng.
- Cần replay lịch sử hoặc xây read model → log/stream có retention/checkpoint phù hợp.
- Cần xử lý đồng bộ và commit cùng DB → cân nhắc transaction cục bộ trước khi thêm broker.

Đừng đặt Inventory và Email cùng một competing group nếu **cả hai đều cần event**.

### 23.4. Bước 4 — Chọn ordering scope

- Nếu các event độc lập, tối ưu throughput qua nhiều worker/partition.
- Nếu phải theo thứ tự của **một order**, dùng key theo order và version/state machine.
- Nếu phải theo thứ tự toàn hệ, yêu cầu mạnh hơn nhiều và có thể làm giảm throughput; cần xác định lý do nghiệp vụ trước.
- Nếu retry có thể làm reorder, thiết kế buffer/version/reconciliation thay vì giả định FIFO trọn vẹn.

### 23.5. Bước 5 — Thiết kế đường xử lý thành công và lỗi

Một message không nên chỉ có hai trạng thái “chưa nhận” và “xong”. Cần định nghĩa:

~~~text
NEW → ENQUEUED → DELIVERED → PROCESSING
                               |
                     +---------+----------+
                     |                    |
                 COMMITTED             FAILED
                     |                    |
                    ACK               retryable?
                                          |
                               +----------+----------+
                               |                     |
                              Yes                    No
                               |                     |
                        delay/backoff             DLQ/reject/
                          + retry                 compensation
~~~

Đây là **mô hình trạng thái khái niệm**. Broker thực có thể không lưu mỗi trạng thái và việc message vào DLQ chưa đồng nghĩa nghiệp vụ đã được xử lý.

### 23.6. Bước 6 — Chọn ranh giới transaction

Xác định ba commit độc lập có thể xảy ra:

1. Commit DB nguồn.
2. Broker publish ACK/durable commit.
3. Commit DB đích (và có thể provider bên ngoài).

Có thể áp **outbox** giữa bước 1 và 2, **inbox/unique key** giữa 2 và 3, **provider idempotency/reconciliation** nếu có side effect thứ tư ngoài DB. Không coi một DB transaction tự trải qua tất cả.

### 23.7. Bước 7 — Tính capacity và deadline

Ghi tốc độ đến, chi phí xử lý, dung lượng backlog, retention, số worker, số partition, retry rate và deadline nghiệp vụ. Nếu service mới có thể xử lý 50 job/s mà đầu vào 200 job/s lâu dài, queue sẽ tăng; không có TTL/giới hạn nào biến thiếu năng lực thành đủ năng lực.

### 23.8. Bước 8 — Kế hoạch vận hành trước khi phát hành

Có alert cho outbox lag, queue age, consumer lag, DLQ không? Ai có quyền replay? Thông điệp cũ có được parse bởi consumer mới không? Khi broker mất một vùng, service nào dừng nhận request và service nào dùng chế độ degraded?

Một hệ thống có queue nhưng **không có runbook xử lý stuck messages** vẫn có rủi ro vận hành lớn.

### 23.9. Bảng lựa chọn ngắn

| Nhu cầu | Mô hình cân nhắc | Cần bổ sung |
|---|---|---|
| Job nền độc lập, có thể retry | Durable work queue | Idempotent worker, ACK sau effect, DLQ |
| Một event nhiều nhóm đọc | Pub/sub topic, group/subscription độc lập | Consumer-scoped dedup |
| Phải replay/index lại dữ liệu | Retained log/stream | Offset management, deterministic rebuild |
| DB commit phải có ý định phát event | Transactional outbox/CDC | Relay retry, event_id ổn định |
| DB consumer không thể áp effect hai lần | Transactional inbox/unique business key | Transaction, concurrency test |
| API thanh toán ở hệ ngoài | Provider idempotency + status reconciliation | Deadline, compensation, audit |
| Telemetry có thể mất | Best-effort có loss budget rõ | Theo dõi sampling/loss |
| Event của aggregate phải đúng thứ tự | Partition key + aggregate version | State machine, gap/reorder policy |
| Burst mạnh, dependency có quota | Bounded queue + backpressure | Rate limit, retry budget, capacity |
| Sự kiện có schema sống lâu | Versioned event contract | Compatibility tests, replay fixtures |

## 24. Những ngộ nhận và lỗi thường gặp

| Ngộ nhận | Vì sao sai | Cách tư duy đúng |
|---|---|---|
| “Có queue tức không bao giờ mất dữ liệu” | Broker có retention, durability và failure model | Kiểm tra storage, ACK, replication, quotas |
| “Publish ACK là consumer đã hoàn tất” | ACK publish chỉ nói broker nhận theo contract | Theo dõi consumer/business commit |
| “ACK consumer nghĩa là side effect đã commit” | Consumer có thể ACK quá sớm | ACK sau durable effect |
| “At-most-once là đúng một lần” | Có thể không xử lý lần nào | Chấp nhận loss hoặc chọn mô hình khác |
| “At-least-once không có duplicate” | Retry/redelivery là phần của semantics | Consumer idempotent |
| “Exactly-once broker = exactly-once payment” | Payment ngoài transaction broker | Provider key/reconciliation |
| “Một timeout nghĩa thao tác chưa chạy” | ACK/response có thể mất sau khi commit | Kiểm tra trạng thái, retry cùng key |
| “Đặt unique event_id ở producer giải quyết mọi click lặp” | Hai request có thể tạo hai event khác ID | API business idempotency key |
| “Dedup theo order_id là đủ cho mọi event” | Order có nhiều event hợp lệ | Event ID + version/operation scope |
| “Dedup theo event_id toàn hệ” | Nhiều consumer độc lập cần cùng event | Consumer-scoped marker |
| “SELECT chưa có marker là có thể ghi an toàn” | Hai worker có thể cùng check trước INSERT | Unique constraint + transaction |
| “Insert marker trước rồi effect sau vẫn an toàn” | Crash giữa hai transaction tạo completed giả | Atomic marker + DB effect |
| “Outbox tự loại bỏ publish trùng” | Relay crash sau publish trước checkpoint | Consumer dedup |
| “Outbox tự làm mọi service nhất quán ngay” | Relay và consumers hoạt động sau commit | Eventual consistency + SLO |
| “Không cần version vì broker FIFO” | FIFO có phạm vi và app có thể xử lý song song | Partition/order + aggregate version |
| “Timestamp là thứ tự nhân quả toàn hệ” | Clock skew và network reorder | Owner sequence/state machine |
| “Tạo thêm consumer luôn tăng throughput” | DB/broker/partition là nút thắt | Đo capacity, quota, hot keys |
| “Queue vô hạn hấp thụ mọi burst” | Memory/disk/retention có hạn | Backpressure/bounded backlog |
| “Retry càng nhanh càng tốt” | Có thể tạo retry storm | Backoff, jitter, budget |
| “Lỗi schema cứ retry mãi” | Poison message không tự sửa | DLQ, fix/replay |
| “DLQ nghĩa là thành công nghiệp vụ” | Message chỉ được cách ly | Alert, xử lý và đối soát |
| “Xóa DLQ cho sạch nghĩa là đã khắc phục” | Có thể mất nghiệp vụ chưa hoàn tất | Triaging/replay/compensation |
| “Visibility timeout hết là worker cũ bị dừng” | Worker cũ có thể tiếp tục chạy | Idempotency/fencing |
| “Lease là bằng chứng độc quyền vĩnh viễn” | Lease có thể hết hạn trong khi code còn chạy | Fencing ở storage |
| “Commit offset lớn nhất là đủ” | Job nhỏ hơn chưa hoàn tất có thể bị skip | Contiguous progress/checkpoint |
| “Delivery theo thứ tự = commit theo thứ tự” | Async handler có thể hoàn thành ngược | Serialize per key/version checks |
| “Cùng một event trong hai nhóm là bug” | Pub/sub fan-out có chủ đích | Phân biệt group responsibilities |
| “Consumer không cần validate vì event nội bộ” | Producer/schema/attacker đều có thể sai | Schema validation, least privilege |
| “Replay có thể chạy bừa trên production” | Có thể gửi lại email/charge/tăng tổng | Idempotency + scoped replay |
| “Metric queue count = consumer lag ở mọi broker” | Log retention vẫn giữ bản ghi đã xử lý | Dùng metric đúng mô hình |
| “Throughput cao nghĩa mọi job có latency tốt” | Một số job có thể kẹt lâu | Theo dõi age, p99, deadline |
| “Một correlation ID đủ chống duplicate” | Correlation là trace, không phải action identity | Business/event idempotency keys |
| “Schema thêm trường luôn an toàn” | Consumer cũ có thể parse thất bại | Compatibility tests |
| “Có event log nghĩa khỏi cần DB transaction” | Các cập nhật nghiệp vụ vẫn cần atomicity | Transaction tại nguồn sự thật |
| “Broker replication giúp hết mọi rủi ro” | Còn logic, auth, data corruption, retention | Backup, audit, recovery plan |
| “Kafka/RabbitMQ/SQS là một loại queue y hệt” | Semantics/ACK/order/replay khác nhau | Đọc hợp đồng của broker cụ thể |
| “Một consumer crash là broker tự sửa tất cả” | External side effects/duplicates có thể còn | Reconciliation và invariants |

## 25. Bài luyện tập có lời giải định hướng

Các bài tập chú trọng **cửa sổ lỗi**, **bất biến nghiệp vụ** và ranh giới bảo đảm. Trước khi chọn “at-least-once” hay “exactly-once”, hãy viết rõ một thông điệp có thể làm thay đổi điều gì và **ai là nguồn sự thật**.

### Bài 1 — Queue khác gọi HTTP đồng bộ

Order Service gọi Email Service đồng bộ, thường chờ 3 giây mới phản hồi khách.

**Yêu cầu:** Nếu đổi sang queue, phần nào có thể được tách thời gian? Khi nào không được trả “email đã gửi”?

**Hướng giải:** Có thể commit đơn và durable email-send intent, rồi phản hồi “đã nhận đơn” trong khi worker gửi email sau. Không được trả “email đã gửi” khi chỉ mới enqueue, vì publish ACK không chứng minh consumer/provider hoàn tất.

### Bài 2 — Producer, broker và consumer

Một API phát `OrderConfirmed` tới topic; Inventory worker và Analytics worker xử lý.

**Yêu cầu:** Ai là producer? Ai là consumer? Message có cần được xử lý một lần duy nhất **trên mọi consumer** không?

**Hướng giải:** API là producer, broker lưu/phân phối, Inventory và Analytics là hai consumer trách nhiệm khác nhau. Cả hai cùng xử lý một event là **fan-out có chủ đích**, không phải duplicate bug.

### Bài 3 — Work queue và pub/sub

Một queue chứa job `GenerateThumbnail(image_id)`, cần mỗi ảnh được một worker tạo thumbnail. Một topic `ImageUploaded` cần cả Search và Analytics nhận.

**Yêu cầu:** Chọn topology cho hai loại công việc.

**Hướng giải:** GenerateThumbnail phù hợp work queue/competing consumers với idempotency theo image/job key. ImageUploaded phù hợp pub/sub có hai subscription/group độc lập; mỗi nhóm có thể có nhiều worker chia tải của nhóm đó.

### Bài 4 — Publisher ACK có nghĩa gì?

Producer nhận ACK từ broker sau publish `OrderCreated` nhưng consumer chưa được chạy vì hàng đợi đang dài.

**Yêu cầu:** Có thể nói đơn đã được Inventory xác nhận không?

**Hướng giải:** Không. Broker ACK chỉ cho biết broker đã chấp nhận theo durability policy; consumer business effect/ACK là giai đoạn khác. Cần trạng thái nghiệp vụ và metric downstream.

### Bài 5 — At-most-once và mất message

Consumer ACK ngay khi nhận, sau đó crash trước ghi DB. Broker không redeliver.

**Yêu cầu:** Hậu quả và semantics giao nhận?

**Hướng giải:** Công việc có thể bị mất; đây phù hợp rủi ro của at-most-once. Không phải “đúng một lần”, vì có thể **không có lần xử lý thành công nào**.

### Bài 6 — At-least-once và duplicate

Consumer ghi DB thành công rồi mất kết nối trước ACK; broker giao message lại.

**Yêu cầu:** Broker đã làm sai chưa? Worker cần gì?

**Hướng giải:** Không nhất thiết. Redelivery là bình thường theo at-least-once. Worker cần idempotency/unique marker/transaction để không nhân đôi effect.

### Bài 7 — Producer timeout

Producer gửi E, broker lưu E, nhưng ACK bị mất. Producer retry E.

**Yêu cầu:** Timeout chứng minh publish thất bại không? Event ID nên thay hay giữ?

**Hướng giải:** Timeout không cho biết broker đã nhận hay chưa. Giữ **event_id ổn định** cho cùng sự kiện logic; có thể dùng idempotent producer/dedup theo phạm vi broker hỗ trợ.

### Bài 8 — Dual-write: DB trước broker

Order Service commit O100 rồi crash trước publish `OrderCreated`.

**Yêu cầu:** Bất nhất nào xảy ra? Đề xuất cơ chế.

**Hướng giải:** DB có đơn nhưng downstream không biết. Ghi **OutboxEvent trong cùng transaction Orders**, relay publish sau; consumer idempotent vì relay có thể phát lại.

### Bài 9 — Dual-write: broker trước DB

API publish `OrderConfirmed(O100)` thành công rồi transaction Orders rollback.

**Yêu cầu:** Đổi thứ tự publish trước commit có giải quyết dual-write không?

**Hướng giải:** Không. Consumer có thể xử lý sự kiện mà DB không có đơn hợp lệ. Dùng outbox/CDC gắn với committed state.

### Bài 10 — Relay crash sau publish

Relay publish E, broker ACK; relay crash trước khi update `published_at`.

**Yêu cầu:** Sau restart chuyện gì có thể xảy ra? Có nên xóa outbox sớm không?

**Hướng giải:** E có thể được publish lại; không xóa outbox trước confirmation phù hợp. Consumer phải dedup theo event ID/khóa nghiệp vụ, ngoài producer idempotence nếu có.

### Bài 11 — Idempotency của SET và INCREMENT

Một message `SetOrderStatus(CONFIRMED)` được nhận hai lần; một message `IncrementSalesCount(1)` được nhận hai lần.

**Yêu cầu:** Cái nào có thể idempotent theo trạng thái đơn giản? Vì sao vẫn cần version?

**Hướng giải:** SET cùng giá trị có thể idempotent; INCREMENT thì tăng đôi. Nhưng SET event cũ có thể ghi đè status mới (CANCELLED), nên cần version/state transition để giữ thứ tự.

### Bài 12 — Inbox marker không cùng transaction

Worker commit marker “đã xử lý E”, sau đó crash trước UPDATE tồn kho.

**Yêu cầu:** Điều gì sai khi redelivery?

**Hướng giải:** Redelivery thấy marker rồi bỏ qua, dù tồn kho chưa đổi. Marker và effect phải commit **cùng transaction** hoặc cần workflow trạng thái/recovery bảo đảm tương đương.

### Bài 13 — Hai consumer cùng xử lý event

Worker A và B cùng thấy E chưa có trong bảng marker, cả hai cùng muốn trừ 2 sản phẩm.

**Yêu cầu:** Vì sao SELECT trước rồi INSERT marker sau không đủ? Giải pháp?

**Hướng giải:** Có race giữa check và write. Dùng unique constraint tại DB, transaction chứa marker và effect, kiểm tra conflict/rollback; không chỉ dùng lock in-memory trong một process.

### Bài 14 — Khóa dedup quá rộng

Inventory và Email cùng dùng bảng `processed_events(event_id PRIMARY KEY)`. Inventory xử lý E trước, Email thấy E đã tồn tại và bỏ qua.

**Yêu cầu:** Lỗi thiết kế là gì?

**Hướng giải:** Marker không phân biệt **consumer/effect scope**. Dùng khóa `(consumer_name,event_id)` hoặc bảng riêng; hai service có trách nhiệm độc lập với cùng event.

### Bài 15 — Khóa dedup quá hẹp về nghiệp vụ

Client retry một yêu cầu tạo đơn nhưng server sinh một event ID và order ID mới ở mỗi lần.

**Yêu cầu:** Inbox consumer theo event_id có bảo vệ khỏi hai đơn không?

**Hướng giải:** Không. Đây là duplicate **business operation** ở API nguồn. Cần idempotency key của yêu cầu và uniqueness/transaction tại điểm tạo đơn.

### Bài 16 — DLQ cho poison message

Consumer không parse được 1 message do thiếu trường bắt buộc; retry 10.000 lần đều cùng lỗi.

**Yêu cầu:** Nên làm gì thay vì retry vô hạn?

**Hướng giải:** Phân loại permanent schema error, đưa DLQ/quarantine sau policy, giữ event ID/version/error metadata, alert, sửa schema/consumer rồi replay có kiểm soát. Không im lặng drop nếu message là sự kiện quan trọng.

### Bài 17 — Exponential backoff

Retry delay theo \(d_k=\min(30,2^k)\) giây với \(k=0,1,2,3,4,5\).

**Yêu cầu:** Những delay là bao nhiêu?

**Hướng giải:** 1, 2, 4, 8, 16, 30 giây. Thêm jitter để tránh đồng loạt, và đặt tổng retry budget/deadline.

### Bài 18 — Jitter và thundering herd

5.000 worker đồng loạt nhận HTTP 503 rồi tất cả retry chính xác sau 1 giây.

**Yêu cầu:** Rủi ro? Cải tiến?

**Hướng giải:** Retry synchronized có thể làm dịch vụ vừa hồi phục quá tải lần nữa. Dùng random jitter, rate limit, circuit breaker, retry budget và tôn trọng Retry-After khi API cung cấp.

### Bài 19 — Visibility timeout

Job mất 45 giây. Queue visibility timeout 30 giây. Worker A nhận ở t=0, Worker B nhận lại ở t=31, A vẫn chạy.

**Yêu cầu:** Có thể có hai worker cùng xử lý không? Cần gì để bảo vệ?

**Hướng giải:** Có. Hết visibility không dừng A. Cần heartbeat/lease extension, idempotency/atomic effect hoặc fencing ở storage; chọn timeout theo workload và recovery tradeoff.

### Bài 20 — Fencing token

A có lease token 41, hết hạn; B có token 42. A đến storage sau B và cố ghi với 41.

**Yêu cầu:** Điều kiện để storage ngăn A ghi?

**Hướng giải:** Storage phải kiểm tra **monotonic fencing token** nguyên tử khi thực hiện write và từ chối token cũ. Worker tự kiểm tra “lease còn không?” trước lời gọi không đủ vì race.

### Bài 21 — Partition và thứ tự

Event O100.v1, v2, v3 được gửi cùng key O100 vào một partition.

**Yêu cầu:** Điều đó có bảo đảm effect DB được commit theo 1,2,3 khi consumer chạy 3 async task song song?

**Hướng giải:** Không. Delivery theo partition có thứ tự nhưng handler hoàn tất có thể đảo. Cần serialize processing theo key hoặc dùng version/conditional update và gap handling.

### Bài 22 — Event tới sai thứ tự

Projection của O100 đang version 3/CANCELLED; nhận event version 2/CONFIRMED.

**Yêu cầu:** Có nên ghi CONFIRMED không?

**Hướng giải:** Không nên lùi version. Có thể skip nếu effect v2 đã được áp, hoặc reconcile/gap theo hợp đồng; dùng version checks và state machine. Dedup event_id riêng không thay version checks.

### Bài 23 — Tính backlog

Producer gửi 600 message/giây; consumers xử lý 400 message/giây trong 120 giây, giả sử không có retry/drop.

**Yêu cầu:** Backlog tăng xấp xỉ bao nhiêu?

**Hướng giải:** \((600-400)\times120=24\,000\) message. Nếu tốc độ này kéo dài, queue sẽ tiếp tục tăng; cần backpressure hoặc tăng năng lực thực, không chỉ tăng storage vô hạn.

### Bài 24 — Little's Law

Hệ ổn định xử lý trung bình 150 job/giây; thời gian từ enqueue tới hoàn tất trung bình 0,4 giây.

**Yêu cầu:** Trung bình có bao nhiêu job trong hệ?

**Hướng giải:** \(L=\lambda W=150\times0{,}4=60\) job, giả sử phạm vi đo nhất quán và hệ ở trạng thái ổn định. Không suy tạo 600 job in flight sẽ tăng throughput mười lần.

### Bài 25 — DLQ giảm nhưng nghiệp vụ chưa thành công

Ops xóa mọi message DLQ để dashboard không báo đỏ; một số message là giao dịch thanh toán chưa đối soát.

**Yêu cầu:** Vì sao không thể coi đã khắc phục?

**Hướng giải:** Xóa queue không hoàn tất business effect, có thể làm mất nguồn điều tra. Cần triage theo loại lỗi, reconcile với nguồn sự thật/provider, replay/compensate có phê duyệt và lưu audit.

### Bài 26 — Exactly-once stream vs external DB

Một stream processor dùng transaction để ghi output topic và commit input offsets. Sau đó nó gọi API bên ngoài tăng điểm thưởng.

**Yêu cầu:** API tăng điểm có tự được bảo đảm exactly once không?

**Hướng giải:** Không. Giao dịch broker chỉ bao phần được hỗ trợ. API ngoài cần idempotency key, conditional write/transaction riêng và reconciliation khi timeout.

### Bài 27 — Schema evolution và replay

Consumer mới chỉ chấp nhận `schema_version=3`, nhưng topic còn v1/v2 từ vài tháng trước.

**Yêu cầu:** Rủi ro và biện pháp?

**Hướng giải:** Replay có thể gây poison message/DLQ hoặc mất business event. Cần versioned handlers, converter, compatibility tests và chính sách hỗ trợ/di trú các version cũ.

### Bài 28 — Consumer lag và log retention

Một log còn 10 triệu bản ghi trong retention, nhưng consumer group đã commit đến offset mới nhất.

**Yêu cầu:** Có phải backlog của consumer còn 10 triệu không?

**Hướng giải:** Không. Số bản ghi vật lý được retention giữ không bằng backlog. Dùng **consumer lag/unprocessed progress** theo group/partition, không đếm toàn log.

### Bài 29 — Thời gian xử lý đuôi

Consumer xử lý 99% message trong 1 giây, 1% message trong 30 phút do retries. Dashboard chỉ hiển thị throughput trung bình tốt.

**Yêu cầu:** Metric nào còn thiếu?

**Hướng giải:** Age of oldest pending, p95/p99 end-to-end completion time, retry/DLQ rate, deadline misses và outbox lag. Throughput cao không chứng minh mọi đơn được hoàn tất đúng hạn.

### Bài 30 — Thiết kế tổng hợp

Một hệ xử lý đơn với Order DB, Inventory DB, Payment Provider, Notification và Analytics. Có thể crash ở bất kỳ điểm nào; broker giao at-least-once; event có thể lặp/sai thứ tự.

**Yêu cầu:** Đề xuất ít nhất sáu biện pháp giữ đúng nghiệp vụ, cùng cách kiểm thử.

**Hướng giải:** (1) API dùng idempotency key ổn định để không tạo hai đơn cùng ý định; (2) Order DB commit order và outbox cùng transaction; (3) relay publish retry với event_id ổn định; (4) consumer Inventory dùng inbox/unique reservation business key và atomic DB update; (5) aggregate version/state machine ngăn event cũ ghi đè mới; (6) Payment Provider được gọi với idempotency key và tra cứu trạng thái sau timeout; (7) retry backoff/jitter/budget/DLQ; (8) bounded concurrency/backpressure; (9) event schema versioning; (10) metrics/reconciliation. Test các điểm crash trước/sau commit/ACK, duplicate concurrent delivery, producer retry, reordering, provider timeout, DLQ và replay. Kết quả đúng đo bằng **số đơn, số reservation, số payment thật và trạng thái cuối**, không chỉ số lần handler được gọi.

## 26. Tổng kết và checklist thiết kế giao nhận đáng tin cậy

### 26.1. Những ranh giới không được nhầm

| Ranh giới | Ai xác nhận? | Nó bảo đảm điều gì theo contract? | Nó không tự bảo đảm |
|---|---|---|---|
| API request accepted | Order Service | Đơn/yêu cầu đã được chấp nhận theo trạng thái định nghĩa | Các tác vụ hậu kỳ đã hoàn tất |
| DB commit | DBMS | Những thay đổi trong transaction đó được commit | Broker/event ngoài DB đã nhận |
| Producer publish ACK | Broker | Message được nhận theo durability policy | Consumer đã chạy |
| Consumer receive | Broker/transport | Message được giao cho một worker | Effect đã commit |
| Consumer business commit | DB/external sink | Tác dụng trong phạm vi hệ đích đã commit | ACK broker đã tới |
| Consumer ACK/offset commit | Broker/group | Tiến độ được ghi theo protocol | Không có message trùng trước/sau |
| Email/payment provider response | Hệ ngoài | Kết quả theo hợp đồng API riêng | Toàn bộ workflow khác đã nhất quán |
| DLQ insertion | Retry/dead-letter policy | Message được cách ly để xử lý tiếp | Nghiệp vụ đã thành công |
| Log retention | Broker | Record được giữ trong khoảng/chính sách | Message chưa xử lý được giữ mãi |

Trước khi gọi một workflow “xong”, hãy chọn **mốc hoàn thành nghiệp vụ** đúng, không lấy một mốc trung gian tiện quan sát thay thế.

### 26.2. Checklist producer và lưu nguồn

- [ ] Message có **event_id ổn định** trong mọi retries của cùng sự kiện?
- [ ] API đầu vào có idempotency key theo **ý định nghiệp vụ** khi cần?
- [ ] Thao tác DB nguồn và ý định phát sự kiện có quan hệ nguyên tử qua outbox/CDC hoặc cơ chế phù hợp?
- [ ] Không publish “sự thật đã xảy ra” trước khi transaction nguồn commit mà chưa có hợp đồng điều phối?
- [ ] Biết rõ broker ACK có durability/replication/quorum nào?
- [ ] Có retention/replay policy cho outbox và event log?
- [ ] Đã xác định failure mode khi broker không sẵn sàng quá deadline?
- [ ] Có đo thời gian event nằm trong outbox và số lần relay retry?
- [ ] Nếu nhiều relay chạy, có claim/lease/partition policy để giảm tranh chấp?
- [ ] Outbox payload/version mô tả đúng **sự kiện tại thời điểm xảy ra**?

### 26.3. Checklist consumer và tính đúng đắn

- [ ] Đã xác định message có thể được **giao lại** và xử lý đồng thời?
- [ ] Có khóa idempotency đúng **consumer/effect/business scope**?
- [ ] Marker và effect trong cùng DB có commit **nguyên tử**?
- [ ] Unique constraint thực được DB enforce, không chỉ check in-memory?
- [ ] ACK/commit offset chỉ sau mốc durable completion tương ứng?
- [ ] Duplicate đã hoàn tất trước đó được ACK/no-op theo contract?
- [ ] Conflict với transaction đang chạy được chờ/retry theo isolation thích hợp?
- [ ] Có version/state machine ngăn event cũ ghi đè state mới?
- [ ] Nếu thiếu event trước, có quy tắc buffer/retry/reconcile?
- [ ] Nếu consumer cần publish tiếp, có outbox trong transaction tương ứng?
- [ ] Nếu side effect ở hệ ngoài, có idempotency/reconciliation phù hợp?
- [ ] Không coi timeout từ hệ ngoài là bằng chứng tác dụng chưa xảy ra?

### 26.4. Checklist lỗi, retry và DLQ

- [ ] Có phân loại transient, permanent, business failure và “unknown outcome”?
- [ ] Retry có **attempt limit, deadline, backoff và jitter**?
- [ ] Có tôn trọng rate limit/Retry-After của dependency?
- [ ] Poison message không bị retry vô hạn làm kẹt queue?
- [ ] DLQ lưu được metadata cần điều tra và replay theo quyền hạn?
- [ ] Có owner xử lý DLQ, alert và quy trình giải quyết business status?
- [ ] Replay giữ đúng event ID/key khi thực chất là cùng sự kiện?
- [ ] Replay không tự chạy lại tác dụng nhạy cảm nếu chưa kiểm tra trạng thái?
- [ ] Retention dedup đủ dài so với redelivery/replay horizon?
- [ ] Khi retry làm sai thứ tự, có chiến lược theo aggregate/version?

### 26.5. Checklist năng lực và quan sát

- [ ] Tốc độ message đến \(\lambda\) và tốc độ hoàn tất \(\mu\) đã đo?
- [ ] Có giới hạn queue/backlog và **backpressure** khi \(\lambda>\mu\) lâu dài?
- [ ] Số worker/partition phù hợp với bottleneck thật, không oversubscribe DB/API?
- [ ] Prefetch phù hợp processing time, visibility timeout, memory budget?
- [ ] Có metric queue age, consumer lag, outbox lag, retry, DLQ và dedup?
- [ ] Có p95/p99 end-to-end completion time và deadline misses?
- [ ] Có alert khi một partition/hot key bị kẹt dù throughput tổng còn cao?
- [ ] Có log/trace theo event_id, correlation_id và business operation ID?
- [ ] Có giới hạn dữ liệu nhạy cảm trong message/log/DLQ?
- [ ] Quyền publish, subscribe, replay và quản lý DLQ được phân tách?

### 26.6. Checklist kiểm thử trước vận hành

- [ ] Crash trước và sau DB nguồn commit.
- [ ] Publish thành công nhưng ACK producer mất.
- [ ] Relay publish thành công rồi crash trước checkpoint.
- [ ] Consumer crash trước BEGIN, giữa transaction và sau COMMIT trước ACK.
- [ ] Hai consumer cùng message chạy song song khi lease hết.
- [ ] Duplicate business request tạo hai event ID nếu thiếu API idempotency.
- [ ] Rebalance/consumer restart và offset cũ được đọc lại.
- [ ] Message tới sai thứ tự, version bị gap hoặc event cũ replay.
- [ ] Poison message, retry limit, DLQ, sửa bug và replay.
- [ ] External provider timeout sau khi đã commit tác dụng.
- [ ] Broker/DB không sẵn sàng lâu hơn deadline.
- [ ] Schema version cũ còn trong retention khi consumer mới deploy.
- [ ] Đo business invariants sau từng fault, không chỉ lắng nghe ACK.

### 26.7. Mười điểm cần ghi nhớ

1. **Hàng đợi tách thời gian xử lý**, không loại bỏ mất mạng, downtime, transaction và concurrency.
2. **Publisher ACK, consumer ACK và business commit là các mốc khác nhau**.
3. **At-most-once** có thể mất công việc; **at-least-once** có thể giao lặp; **exactly-once** chỉ có ý nghĩa khi nêu rõ phạm vi giao dịch và tác dụng.
4. **Duplicate là tình huống bình thường** khi retry, rebalance, lease timeout hoặc replay; phải thiết kế xử lý lại an toàn.
5. **Event ID, request idempotency key và business key không thay nhau**: chúng nhận diện các phạm vi khác nhau.
6. **Transactional outbox** giữ ý định phát event cùng DB source commit; relay có thể publish lặp.
7. **Transactional inbox/unique business key** giúp một consumer tránh nhân đôi tác dụng trong DB; side effect ngoài DB cần hợp đồng riêng.
8. **Retry có giới hạn, DLQ và backpressure** giữ hệ ổn định; thêm worker vô hạn không sửa dependency bão hòa.
9. **Thứ tự theo partition không đồng nghĩa thứ tự mọi tác dụng**; version và state machine bảo vệ trạng thái khi event lặp hoặc tới muộn.
10. **Đúng đắn phải được kiểm tra qua fault injection, business invariants và đối soát**; không chỉ qua số lần message được giao hay throughput trung bình.

### 26.8. Sơ đồ kết nối kiến thức

~~~text
     Producer request
             |
        Business key
             |
     Source DB transaction
       |             |
  Business row   Outbox row
       |             |
       |         Relay / CDC
       |             |
       +------> Message broker
                     |
               Consumer group
                     |
                Receive/retry
                     |
               Inbox + idempotency
                     |
             Business DB transaction
                |             |
             Effect      Next outbox
                |             |
               ACK          Relay
                |
           Observability
   (lag / DLQ / p99 / reconciliation)
~~~

Mỗi dấu nối trong sơ đồ đều có thể gặp lỗi. Thiết kế đáng tin cậy bắt đầu bằng việc định nghĩa **sự thật đã commit ở đâu**, sau đó xác định cơ chế retry và xử lý lặp ở mỗi ranh giới.

**Kết luận:** Một hệ thống phân tán không thể giả định rằng gói tin, ACK, message và tác dụng nghiệp vụ luôn xảy ra đúng một lần hoặc theo cùng một thứ tự. Message queue giúp các dịch vụ giao tiếp bất đồng bộ, nhưng cũng đưa retry, redelivery và trạng thái trung gian vào bài toán. Cách tiếp cận thực dụng là **dùng nguồn sự thật bền vững, transaction cục bộ, outbox để không mất ý định phát, inbox hoặc business idempotency để không lặp tác dụng, versioning để bảo vệ thứ tự, và retry/DLQ/backpressure để phục hồi có giới hạn**. Chỉ khi quan sát và kiểm thử được những bất biến ấy qua các điểm crash, ta mới có cơ sở nói hệ thống giao nhận đáng tin cậy.
