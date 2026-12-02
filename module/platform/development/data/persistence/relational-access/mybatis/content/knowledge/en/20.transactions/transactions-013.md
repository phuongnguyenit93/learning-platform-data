# Giới hạn giao dịch khi có nhiều DataSource hoặc dịch vụ bên ngoài

Một transaction local của MyBatis không tự bao phủ mọi thao tác trong cùng phương thức Java. Nó chỉ quản lý những tài nguyên thực sự tham gia transaction đó. Khi công việc đi qua hai DataSource hoặc gọi một dịch vụ HTTP, ranh giới commit và rollback phải được đánh giá lại.

Ví dụ tạo đơn ở cơ sở dữ liệu đơn hàng, giữ tồn ở cơ sở dữ liệu kho và gửi thông báo là ba tác động khác nhau. Rollback cơ sở dữ liệu đơn hàng không tự hoàn tác tồn đã commit ở kho hoặc thu hồi một thông báo đã được dịch vụ ngoài gửi đi.

Bài học giải thích giới hạn đó, phân biệt local transaction với điều phối phân tán và xây dựng một hướng xử lý bằng trạng thái nghiệp vụ, outbox, inbox và tác vụ bù.

## 1. Ranh giới nằm ở tài nguyên tham gia, không nằm ở số dòng code

Trong MyBatis thuần, một session dùng JDBC transaction thường làm việc với connection được cấu hình cho nó. Nhiều mapper lấy từ session đó có thể ghi nhiều bảng trong cùng phạm vi transaction local.

Nhưng các trường hợp sau không tương đương:

| Công việc | Có thể cùng local transaction không? |
| --- | --- |
| Ghi nhiều bảng qua cùng connection trên DB hỗ trợ transaction | Có thể, nếu được điều phối đúng |
| Ghi nhiều schema mà cùng một DB/connection hỗ trợ truy cập trong cùng transaction | Có thể theo khả năng DB và cấu hình |
| Hai session mở độc lập từ hai DataSource | Không tự động |
| Hai DataSource khác nhau nhưng cùng trỏ tới một DB | Không tự động; vẫn có thể là hai connection và hai transaction |
| Ghi DB rồi gọi HTTP/gRPC | Cuộc gọi mạng không tự trở thành tài nguyên rollback của JDBC |
| Ghi DB và sửa cache ứng dụng | Cache không tự tham gia transaction local chỉ vì được gọi cùng method |

Đổi tên phương thức thành `executeAtomically` hoặc đặt các lời gọi cạnh nhau không thay đổi những ranh giới này.

```mermaid
flowchart LR
    S[Service] --> A[MyBatis factory đơn hàng]
    S --> B[MyBatis factory kho]
    S --> H[Dịch vụ HTTP]
    A --> TA[Transaction local A]
    B --> TB[Transaction local B]
    H --> TH[Tác động do dịch vụ ngoài quản lý]
```

## 2. Một transaction manager local không điều khiển mọi DataSource

Trong ứng dụng Spring có nhiều DataSource, có thể có nhiều factory, mapper scan và transaction manager tương ứng.

Ví dụ một phương thức dùng:

```java
@Transactional(transactionManager = "orderTransactionManager")
public void placeOrder(...) {
    // Gọi mapper đơn hàng và một thành phần khác.
}
```

Annotation chọn transaction manager cho phạm vi đó. Nếu đây là manager local của DataSource đơn hàng, nó không tự biến connection kho thành cùng transaction nguyên tử.

Hành vi của thao tác kho phụ thuộc cấu hình thật: nó có thể thuộc transaction riêng, thực thi theo auto-commit hoặc có một vòng đời không khớp kỳ vọng nếu cấu hình sai. Không được mặc định transaction của order bao phủ cả stock chỉ vì cả hai đều dùng MyBatis-Spring.

Nếu một bean khác được gọi qua proxy và mở transaction local của kho, ta vẫn có thể có hai lần commit độc lập. Transaction kho đã commit không bị hủy bởi rollback của transaction đơn hàng xảy ra sau đó.

`REQUIRES_NEW` tạo hoặc yêu cầu một phạm vi transaction độc lập theo cơ chế quản lý tương ứng; nó không ghép hai DB thành một distributed transaction.

## 3. Commit lần lượt hai session không tạo atomicity

Luồng sau có khoảng hở:

```text
mở session đơn hàng
mở session kho
  INSERT đơn hàng
  UPDATE tồn kho
commit kho       -> thành công
commit đơn hàng  -> thất bại hoặc kết quả chưa xác định
```

Sau commit kho, rollback session đơn hàng không thể hoàn tác thay đổi kho. Đổi thứ tự commit chỉ đổi phía có thể bị lưu trước.

Tương tự, gọi rollback cả hai session trong một khối catch không tạo khả năng quay ngược transaction đã commit. Nó chỉ có thể xử lý những phần còn đang chưa hoàn thành theo hợp đồng của từng tài nguyên.

Nếu connection gặp lỗi tại commit, còn có thể không biết phía DB đã commit hay chưa. Một chiến lược đúng phải có cách đối chiếu và xử lý lặp, thay vì cho rằng exception đồng nghĩa chưa có dữ liệu nào được lưu.

## 4. Gọi dịch vụ ngoài giữa transaction có những khoảng hở khác

Xét hai thứ tự:

| Thứ tự | Khoảng hở |
| --- | --- |
| Ghi DB, commit, rồi gọi dịch vụ | DB đã lưu nhưng lời gọi ngoài có thể thất bại |
| Gọi dịch vụ trước, rồi commit DB | Dịch vụ đã tạo tác động nhưng DB có thể rollback |

Nếu gọi dịch vụ trong lúc giữ transaction DB mở, lời gọi đó vẫn không tự được rollback cùng DB. Ta còn giữ connection, khóa và tài nguyên trong lúc chờ mạng.

Một timeout HTTP cũng không chứng minh dịch vụ ngoài chưa xử lý. Có thể server đã hoàn thành nhưng phản hồi bị mất. Retry mà không có khóa idempotency có thể tạo thêm tác động.

Vì vậy, câu hỏi không chỉ là đặt lời gọi HTTP trước hay sau commit. Cần xác định hợp đồng về retry, trạng thái trung gian, đối chiếu kết quả và hành vi khi một phía thành công trước.

## 5. Khi nào xem xét XA/JTA?

Nếu yêu cầu thực sự cần một giao dịch phối hợp nhiều tài nguyên hỗ trợ chuẩn tương ứng, có thể đánh giá một coordinator như JTA với các tài nguyên XA đã được tích hợp phù hợp.

Điều kiện không chỉ là có hai DataSource:

- Driver và nguồn dữ liệu phải hỗ trợ cơ chế tham gia cần dùng.
- Coordinator phải được cấu hình đúng.
- MyBatis và framework phải lấy connection qua đường tích hợp phù hợp.
- Cần có recovery, log điều phối và cách xử lý transaction đang chờ quyết định.
- Phải đánh giá tác động tới thời gian giữ tài nguyên, độ sẵn sàng và vận hành.

`ManagedTransactionFactory` trong MyBatis không tự tạo coordinator JTA. `SpringManagedTransactionFactory` cũng không tự biến một local transaction manager thành distributed transaction manager.

Các cuộc gọi HTTP hoặc gRPC thông thường không tự là XA participant. Chọn XA cho hai DB không có nghĩa một email, một thông báo hay mọi API ngoài cũng được commit/rollback trong cùng giao thức.

Hãy kiểm chứng trên toàn bộ tổ hợp tài nguyên thật, không kết luận từ một bài test mà cả hai DataSource chỉ vô tình dùng một nguồn local đơn giản.

## 6. Hướng khác: các transaction local và trạng thái nghiệp vụ rõ ràng

Nhiều luồng liên dịch vụ có thể được mô hình hóa thành các bước local, chấp nhận trạng thái trung gian và có cơ chế tiếp tục hoặc bù.

Ví dụ đơn hàng cần được kho xác nhận:

```text
PENDING_STOCK
  -> CONFIRMED khi kho giữ hàng thành công
  -> REJECTED khi kho xác định không thể giữ hàng
```

Việc tạo đơn không được báo là đã hoàn tất giữ hàng chỉ vì transaction local đầu tiên thành công. API có thể trả một trạng thái đang xử lý và cho phép tra cứu tiến độ theo hợp đồng sản phẩm.

Đây là eventual consistency được thiết kế, không phải bỏ qua sai lệch. Cần có dữ liệu bền vững về công việc còn chờ, retry, chống xử lý lặp và cách phát hiện các trạng thái không tiến triển.

## 7. Transactional outbox: lưu công việc cần phát cùng dữ liệu nghiệp vụ

Một lỗi phổ biến là:

```text
commit đơn hàng
process dừng trước khi gửi sự kiện
```

Nếu thông tin cần gửi chỉ nằm trong bộ nhớ, không có cơ sở chắc chắn để tiếp tục.

Outbox giải quyết một ranh giới cụ thể: trong cùng local transaction của DB đơn hàng, lưu đơn và lưu sự kiện cần phát.

```text
transaction local của order DB
  INSERT purchase_order(status = PENDING_STOCK)
  INSERT outbox_event(type = StockReservationRequested)
commit
```

Nếu transaction rollback, cả đơn và outbox record của lần tạo đều không được giữ. Nếu commit thành công, có một bản ghi bền vững để worker xử lý tiếp.

Một schema minh họa theo PostgreSQL:

```sql
CREATE TABLE outbox_event (
    event_id     VARCHAR(36) PRIMARY KEY,
    aggregate_id BIGINT NOT NULL,
    event_type   VARCHAR(100) NOT NULL,
    payload      TEXT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ NULL
);
```

Đây chỉ là cấu trúc tối thiểu. Hệ thống thực tế có thể cần lease, số lần thử, thời điểm thử tiếp, phiên bản payload và thông tin lỗi phù hợp.

MyBatis thực thi hai INSERT qua cùng session hoặc transaction Spring phù hợp. Không đặt outbox trên DataSource khác rồi coi nó đã atomic với đơn hàng nếu không có cơ chế phối hợp tương ứng.

## 8. Outbox không làm việc phát sự kiện trở thành exactly-once

Worker có thể:

1. Nhận quyền xử lý một nhóm bản ghi outbox trong một transaction ngắn.
2. Gửi sự kiện qua kênh liên lạc phù hợp.
3. Đánh dấu đã phát trong một bước bền vững tiếp theo.

Có khoảng hở sau bước gửi thành công nhưng trước khi đánh dấu. Nếu worker dừng tại đó, cùng sự kiện có thể được gửi lại.

Vì vậy:

- Giữ nguyên `event_id` đã lưu khi retry.
- Thiết kế receiver xử lý lặp an toàn.
- Có cơ chế nhận việc và hết hạn lease để worker bị dừng không làm sự kiện kẹt mãi.
- Không coi việc đánh dấu đã gửi trước khi gửi là giải pháp, vì có thể làm mất sự kiện khi gửi thất bại.

Cơ chế claim hoặc khóa phải được thiết kế theo DB và số worker. Không kéo dài một transaction giữ khóa chỉ để chờ một cuộc gọi mạng có thời gian không kiểm soát nếu kiến trúc không cần cách làm đó.

## 9. Inbox và idempotency ở phía nhận

Phía kho cũng cần một ranh giới local. Một sự kiện giữ tồn có thể được xử lý theo transaction:

```text
transaction local của stock DB
  ghi nhận event_id chưa xử lý trong inbox
  thực hiện nghiệp vụ giữ tồn hoặc ghi nhận kết quả bị từ chối
  lưu sự kiện kết quả trong outbox của kho
commit
```

Khóa duy nhất cho inbox có thể gồm tên consumer và event ID, tùy cách phân chia trách nhiệm.

Với PostgreSQL, một thao tác nhận diện trùng có thể dùng cơ chế phù hợp như:

```sql
INSERT INTO inbox_event (consumer_name, event_id)
VALUES (#{consumerName}, #{eventId})
ON CONFLICT (consumer_name, event_id) DO NOTHING
```

Số hàng tác động cho biết record mới có được tạo theo hợp đồng câu lệnh đó không. Nếu đã xử lý, không thực hiện lại phép trừ tồn.

Không bắt một lỗi unique bất kỳ rồi mặc định có thể tiếp tục trong cùng transaction trên mọi hệ quản trị. Một số DB làm transaction không còn dùng được sau lỗi statement cho tới rollback; cần dùng một chiến lược duplicate handling tương thích.

### Inbox phải atomic với thay đổi được bảo vệ

Nếu đánh dấu inbox đã xử lý rồi commit trước khi cập nhật tồn, worker có thể dừng và lần retry bị bỏ qua dù tồn chưa thay đổi. Nếu giảm tồn rồi đánh dấu inbox bằng transaction khác, cùng sự kiện có thể giảm tồn nhiều lần.

Hai phần cần nằm trong cùng local transaction của kho để tạo hợp đồng chống xử lý lặp cho hiệu ứng đó.

## 10. Phân biệt từ chối nghiệp vụ với lỗi kỹ thuật

Kho không đủ tồn là một kết quả nghiệp vụ có thể hoàn tất xử lý sự kiện bằng `StockReservationRejected`. Không nhất thiết retry vô hạn cùng yêu cầu như thể mọi lần thiếu tồn đều là lỗi kết nối tạm thời.

Một hướng xử lý:

| Kết quả tại kho | Kết thúc transaction local |
| --- | --- |
| Giữ tồn được | Inbox + thay đổi tồn + outbox StockReserved cùng commit |
| Không đủ tồn theo hợp đồng | Inbox + kết quả từ chối + outbox StockReservationRejected cùng commit |
| Lỗi kỹ thuật khiến chưa có kết quả tin cậy | Rollback phần xử lý chưa hoàn thành, để có thể retry phù hợp |

Phía đơn hàng nhận sự kiện kết quả và chuyển trạng thái bằng một transaction local riêng. Nó cũng cần xử lý duplicate, kiểm tra trạng thái hiện tại và tránh một sự kiện đến muộn làm lùi trạng thái không hợp lệ.

Nếu sự kiện có thể đến không đúng thứ tự, cần version, sequence hoặc quy tắc chuyển trạng thái thích hợp. Một boolean “đã nhận sự kiện” không đủ mô tả mọi luồng cạnh tranh.

## 11. Event ID và business request ID bảo vệ hai loại lặp khác nhau

Một sự kiện bị gửi lại thường giữ cùng event ID. Inbox có thể ngăn cùng sự kiện tạo lại hiệu ứng.

Nhưng client có thể gửi lại cùng nghiệp vụ và hệ thống tạo một event ID mới. Nếu chỉ deduplicate theo event ID, kho vẫn có thể giữ hàng hai lần cho cùng một thao tác nghiệp vụ.

Do đó, tùy hợp đồng cần có thêm khóa nghiệp vụ ổn định như:

```text
request_key
order_id
reservation_operation_id
```

Dùng unique constraint hoặc kiểm tra trạng thái atomic theo khóa phù hợp. Khi cùng khóa được gửi với payload khác, phải xác định đó là yêu cầu hợp lệ, xung đột hay một thao tác mới; không chỉ trả thành công một cách mù quáng.

Idempotency là đặc tính của hiệu ứng và hợp đồng nghiệp vụ, không chỉ là việc dùng một UUID ở đầu mỗi request.

## 12. Saga và tác vụ bù không phải rollback JDBC xuyên dịch vụ

Giả sử kho đã giữ hàng rồi một bước nghiệp vụ khác thất bại. Nếu transaction kho đã commit, local rollback ở đơn hàng không thể hủy nó.

Một luồng bù có thể yêu cầu kho giải phóng reservation bằng một transaction mới. Điều đó cần:

- Định danh reservation cần bù.
- Tác vụ giải phóng idempotent.
- Trạng thái cho biết đang chờ bù hoặc bù thất bại.
- Retry và khả năng đối chiếu.
- Quy tắc cho các sự kiện đến muộn hoặc trùng.

Không đánh dấu đơn đã hủy hoàn toàn nếu việc giải phóng bắt buộc vẫn chưa được xác nhận. Có thể cần trạng thái như `CANCELLATION_PENDING` cho tới khi bước bù hoàn tất theo hợp đồng.

Bù là một hành động nghiệp vụ mới; nó có thể thất bại và không luôn khôi phục được mọi thứ như chưa từng xảy ra. Ví dụ thông báo đã được người nhận đọc không thể bị rollback theo nghĩa JDBC.

## 13. Trách nhiệm cụ thể của MyBatis trong các mô hình này

MyBatis vẫn quan trọng ở mỗi ranh giới local:

| Ranh giới | Công việc MyBatis có thể thực hiện |
| --- | --- |
| Order DB | Ghi đơn và outbox cùng transaction |
| Stock DB | Ghi inbox, cập nhật tồn và outbox kết quả cùng transaction |
| Consumer kết quả | Kiểm tra trạng thái, ghi inbox và chuyển trạng thái đơn |
| Worker phát sự kiện | Claim công việc và ghi nhận kết quả phát theo hợp đồng thiết kế |

Cần cấu hình đúng factory, DataSource và transaction manager cho từng phạm vi. Cache của MyBatis và cache ứng dụng cũng phải theo ranh giới dữ liệu tương ứng; xóa local cache của một session không làm mọi dịch vụ nhận trạng thái mới.

Không giữ một raw session qua các lần chờ sự kiện hoặc giữa nhiều request. Trạng thái dài hạn của quy trình nằm trong dữ liệu bền vững, không nằm trong một connection đang mở.

## 14. Kiểm thử tại các khoảng hở thực sự

| Điểm gây lỗi | Kỳ vọng cần kiểm chứng |
| --- | --- |
| Trước commit order + outbox | Không có phần dữ liệu mới nào được giữ riêng |
| Sau commit nhưng trước khi phát | Outbox còn công việc để tiếp tục |
| Phát thành công, chưa đánh dấu đã phát | Gửi lại cùng event ID không tạo thêm hiệu ứng nghiệp vụ |
| Stock đã commit, phản hồi hoặc ack bị mất | Retry không giữ tồn thêm lần nữa |
| Không đủ tồn | Có kết quả từ chối rõ, đơn không bị coi là đã xác nhận |
| Sự kiện đến muộn hoặc sai thứ tự | Không phá quy tắc chuyển trạng thái |
| Bước bù không hoạt động tạm thời | Trạng thái chờ bù được giữ, có retry và quan sát phù hợp |
| XA nếu được chọn | Recovery và các lỗi giữa giai đoạn điều phối được kiểm tra trên tài nguyên thực |

Đừng chỉ mô phỏng một exception trước mọi commit. Các lỗi sau commit hoặc sau khi dịch vụ ngoài đã tạo hiệu ứng mới là những điểm cho thấy giới hạn của rollback local.

Có thể dùng fault injection trong môi trường test để dừng worker ở các mốc cụ thể, gửi lại cùng sự kiện và đối chiếu số lần thay đổi tồn thực tế.

## 15. Quan sát trạng thái và khả năng đối chiếu

Một quy trình liên nhiều tài nguyên cần có dữ liệu để trả lời:

- Yêu cầu nghiệp vụ nào đang được xử lý?
- Transaction local nào đã hoàn tất?
- Sự kiện nào đã tạo, đã phát hoặc còn chờ?
- Consumer nào đã xử lý event đó?
- Bước bù có đang chờ hoặc bị lỗi không?

Dùng correlation ID, request key, event ID và trạng thái theo aggregate để liên kết log với dữ liệu bền vững. Không dựa vào việc một lời gọi HTTP đã trả 200 để suy ra mọi bước sau đã hoàn tất.

Cần có một cơ chế đối chiếu cho công việc không tiến triển theo hợp đồng, thay vì để trạng thái pending vô thời hạn mà không ai phát hiện. Ngưỡng thời gian và chính sách retry phụ thuộc yêu cầu vận hành của ứng dụng.

## 16. Chọn mô hình theo yêu cầu nhất quán

| Nhu cầu | Hướng đánh giá |
| --- | --- |
| Nhiều bảng cùng một tài nguyên local | Transaction JDBC hoặc Spring local phù hợp |
| Nhiều tài nguyên hỗ trợ XA, cần phối hợp nguyên tử | Đánh giá coordinator, driver, recovery và chi phí vận hành |
| DB + message hoặc API ngoài, chấp nhận xử lý theo bước | Outbox, idempotency, trạng thái và retry |
| Nghiệp vụ dài qua nhiều dịch vụ | Điều phối theo trạng thái, có thể cần saga và bù |
| Tác động ngoài không thể đảo ngược | Thiết kế thời điểm thực hiện và hợp đồng khôi phục phù hợp |

Không có một annotation MyBatis nào tự loại bỏ đánh đổi giữa tính nguyên tử, tài nguyên phân tán, độ sẵn sàng và khả năng vận hành. Cần chọn hợp đồng trước, rồi cấu hình các transaction local và cơ chế điều phối để thực hiện hợp đồng đó.

## 17. Những điểm cần nhớ

Local transaction chỉ rollback những thay đổi chưa commit thực sự tham gia phạm vi của nó. Hai DataSource, hai local transaction manager hoặc một cuộc gọi HTTP không tự trở thành một giao dịch chung.

Khi không dùng một cơ chế distributed transaction phù hợp, hãy mô hình hóa các bước local rõ ràng, lưu công việc cần tiếp tục bằng dữ liệu bền vững và thiết kế xử lý lặp. Outbox/inbox bảo vệ các ranh giới cụ thể; saga và tác vụ bù giải quyết các bước đã commit bằng hành động nghiệp vụ mới, thay vì giả định rollback có thể đi xuyên mọi dịch vụ.