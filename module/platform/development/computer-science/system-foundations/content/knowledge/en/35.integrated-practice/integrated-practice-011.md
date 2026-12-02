# Mô phỏng mất kết nối, thử lại, thông điệp trùng và phục hồi

Một hệ thống phân tán có thể gặp lỗi dù từng thành phần vẫn hoạt động đúng theo thiết kế. Client gửi yêu cầu nhưng không nhận được phản hồi; API đã ghi dữ liệu nhưng kết nối bị ngắt; message broker giao lại một thông điệp vì không nhận được acknowledgement; worker đã cập nhật database rồi dừng trước khi xác nhận message. Khi hệ thống hoạt động trở lại, cùng một ý định nghiệp vụ có thể xuất hiện nhiều lần ở các tầng khác nhau.

Bài thực hành này xây dựng một luồng xử lý đơn hàng nhỏ để mô phỏng các tình huống đó. Người học sẽ chủ động gây mất kết nối trong môi trường thử nghiệm, quan sát timeout và retry, tạo message trùng, dừng worker ở những thời điểm khác nhau, rồi khôi phục và kiểm tra trạng thái dữ liệu. Mục tiêu là hiểu cách các cơ chế ở client, API, database, message queue và worker phối hợp để giữ cho kết quả nghiệp vụ nhất quán.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học kết nối kiến thức về mạng, giao thức ứng dụng, lưu trữ bền vững, đồng bộ và hệ phân tán. Thay vì xem một lần gọi API là một hành động đơn lẻ, ta theo dõi toàn bộ vòng đời của một yêu cầu qua nhiều thành phần và các điểm có thể xảy ra lỗi.

## Mục tiêu học tập

Sau bài thực hành, người học có thể:

- Mô tả luồng xử lý một yêu cầu qua client, API, database, outbox, message broker và worker.
- Phân biệt lỗi trước khi server nhận yêu cầu với lỗi sau khi nghiệp vụ đã commit.
- Sử dụng cùng idempotency key khi retry một ý định nghiệp vụ.
- Giải thích vì sao message queue có thể giao cùng thông điệp nhiều lần.
- Thiết kế inbox/deduplication để xử lý message trùng an toàn.
- Mô phỏng worker dừng trước commit và sau commit nhưng trước acknowledgement.
- Áp dụng exponential backoff, jitter, timeout và deadline.
- Kiểm tra các bất biến nghiệp vụ sau lỗi và phục hồi.
- Đọc log, metric và trạng thái dữ liệu để xác định một thao tác đã hoàn tất hay chưa.
- Đánh giá kết quả theo tính đúng đắn, khả năng phục hồi và thời gian phục hồi.

## 1. Kịch bản thực hành

Ta xây dựng một dịch vụ đặt hàng đơn giản. Client gửi yêu cầu tạo đơn hàng; API lưu đơn hàng vào database và phát một sự kiện để worker xử lý. Worker giữ vai trò cập nhật tồn kho và trạng thái đơn hàng. Một payment provider giả lập có thể được gọi để minh họa tác dụng phụ nằm ngoài transaction nội bộ.

### 1.1. Luồng thành phần

~~~text
+--------+       HTTP        +-------------+
| Client | ----------------> | Order API   |
+--------+                   +-------------+
                                  |
                                  | DB transaction
                                  v
                         +---------------------+
                         | Database            |
                         | - orders            |
                         | - idempotency_keys  |
                         | - outbox            |
                         +---------------------+
                                  |
                                  | Outbox publisher
                                  v
                         +---------------------+
                         | Message broker     |
                         | order-created      |
                         +---------------------+
                                  |
                                  | At-least-once delivery
                                  v
                         +---------------------+
                         | Order worker       |
                         +---------------------+
                                  |
                                  | DB transaction
                                  v
                         +---------------------+
                         | Database            |
                         | - inbox             |
                         | - inventory         |
                         | - order status      |
                         +---------------------+
                                  |
                                  | Idempotent operation
                                  v
                         +---------------------+
                         | Mock payment API   |
                         +---------------------+
~~~

Sơ đồ mô tả một kiến trúc tham khảo. Một triển khai thực tế có thể dùng nhiều database, nhiều queue hoặc các dịch vụ riêng biệt. Trong bài thực hành, nên bắt đầu với một database và một broker thử nghiệm để dễ quan sát các transaction và điểm lỗi.

### 1.2. Yêu cầu nghiệp vụ

Client tạo một đơn hàng có mã khách hàng, mặt hàng, số lượng và số tiền. Hệ thống phải bảo đảm các điều kiện sau:

- Một ý định tạo đơn hàng chỉ tạo một đơn hàng nghiệp vụ.
- Một sự kiện order-created có thể được giao nhiều lần nhưng không làm giảm tồn kho nhiều lần.
- Một thao tác thanh toán giả lập không được tính phí nhiều lần cho cùng một payment operation.
- Nếu một thành phần tạm thời không sẵn sàng, công việc chưa hoàn tất phải có thể tiếp tục sau khi phục hồi.
- Trạng thái đơn hàng phải phản ánh kết quả thực tế của các bước xử lý.

### 1.3. Các bất biến cần bảo vệ

Trước khi gây lỗi, hãy viết rõ những điều luôn phải đúng:

1. Mỗi cặp phạm vi khách hàng và idempotency key chỉ gắn với một nội dung yêu cầu hợp lệ.
2. Cùng một ý định tạo đơn hàng không tạo ra hai order ID khác nhau.
3. Một event ID chỉ làm thay đổi tồn kho tối đa một lần.
4. Một payment operation ID chỉ tạo tối đa một khoản charge trong mock provider.
5. Một message chỉ được acknowledgement sau khi kết quả xử lý đã bền vững hoặc đã được ghi nhận là trùng.
6. Outbox chưa được publish phải còn khả năng được publisher xử lý lại.
7. Một message lỗi không được biến mất âm thầm; nó phải được retry, chuyển sang dead-letter queue hoặc ghi nhận theo chính sách.
8. Sau phục hồi, trạng thái dữ liệu phải thỏa các quan hệ nghiệp vụ đã định nghĩa.

Các bất biến này là tiêu chí để đánh giá kết quả. Việc một API trả HTTP 200 hoặc một worker log “success” không đủ để chứng minh toàn bộ luồng đúng.

## 2. Chuẩn bị môi trường thử nghiệm

Dùng môi trường local hoặc staging riêng, với dữ liệu giả lập. Không gây mất kết nối, dừng tiến trình hoặc xóa dữ liệu trên hệ thống sản xuất để thực hiện bài thực hành.

Có thể dùng các thành phần tương đương:

- Một client script hoặc công cụ gửi HTTP request.
- Một API server tạo đơn hàng.
- Một database quan hệ hoặc database hỗ trợ transaction.
- Một message broker có acknowledgement và redelivery.
- Một worker xử lý sự kiện.
- Một mock payment provider có thể lưu operation ID.
- Một proxy hoặc công cụ fault injection để tạo độ trễ, drop kết nối và ngắt phản hồi.

Không phụ thuộc vào một sản phẩm cụ thể. Điều quan trọng là môi trường phải cho phép kiểm soát thời điểm lỗi và quan sát trạng thái sau mỗi lần thử.

### 2.1. Cấu trúc dữ liệu tham khảo

Các bảng sau minh họa những dữ liệu cần lưu. Cú pháp thực tế phụ thuộc hệ quản trị database.

~~~sql
CREATE TABLE orders (
    order_id       VARCHAR(64) PRIMARY KEY,
    customer_id    VARCHAR(64) NOT NULL,
    status         VARCHAR(32) NOT NULL,
    amount         BIGINT NOT NULL,
    created_at     TIMESTAMP NOT NULL
);

CREATE TABLE idempotency_keys (
    scope          VARCHAR(128) NOT NULL,
    request_key    VARCHAR(128) NOT NULL,
    request_hash   VARCHAR(128) NOT NULL,
    status         VARCHAR(32) NOT NULL,
    response_data  TEXT,
    created_at     TIMESTAMP NOT NULL,
    expires_at     TIMESTAMP,
    PRIMARY KEY (scope, request_key)
);

CREATE TABLE outbox (
    event_id       VARCHAR(64) PRIMARY KEY,
    aggregate_id   VARCHAR(64) NOT NULL,
    event_type     VARCHAR(64) NOT NULL,
    payload        TEXT NOT NULL,
    status         VARCHAR(32) NOT NULL,
    created_at     TIMESTAMP NOT NULL,
    published_at   TIMESTAMP
);

CREATE TABLE inbox (
    consumer_name  VARCHAR(128) NOT NULL,
    event_id       VARCHAR(64) NOT NULL,
    processed_at   TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Bảng inventory và payment mock có thể được bổ sung để theo dõi số lượng hàng và số lần thực hiện payment operation. Cần dùng kiểu dữ liệu phù hợp cho tiền tệ, chẳng hạn số nguyên theo đơn vị nhỏ nhất, thay vì số thực dấu phẩy động.

### 2.2. Mẫu yêu cầu tạo đơn

Client gửi một yêu cầu có key ổn định cho ý định đặt hàng:

~~~http
POST /orders HTTP/1.1
Host: orders.local
Content-Type: application/json
Idempotency-Key: order-intent-7f83c1

{
  "customer_id": "customer-42",
  "item_id": "item-900",
  "quantity": 2,
  "amount": 250000
}
~~~

Nếu client timeout, nó phải gửi lại cùng key và cùng nội dung cho cùng ý định đặt hàng. Nếu người dùng thật sự tạo một đơn hàng mới, client tạo key mới.

### 2.3. Hợp đồng idempotency của API

Trong bài thực hành, thống nhất hợp đồng sau:

| Trường hợp | Hành vi API mong đợi |
|---|---|
| Key chưa tồn tại, payload hợp lệ | Tạo một order, lưu kết quả và outbox event |
| Cùng key, cùng payload, xử lý đã hoàn tất | Trả lại order/result đã lưu |
| Cùng key, payload khác | Trả lỗi xung đột, ví dụ 409 |
| Cùng key, request đầu đang xử lý | Trả trạng thái đang xử lý hoặc cho client truy vấn operation |
| Database chưa commit | Không được báo thành công; client có thể retry cùng key |
| Commit xong nhưng response mất | Retry cùng key phải lấy lại kết quả đã commit |

Key cần có phạm vi rõ ràng, chẳng hạn tenant hoặc customer kết hợp endpoint. Thời gian lưu key phải dài hơn khoảng thời gian client, gateway hoặc queue có thể gửi lại yêu cầu.

## 3. Thiết kế luồng xử lý an toàn

### 3.1. API ghi đơn hàng và outbox trong cùng transaction

Khi nhận yêu cầu hợp lệ, API thực hiện một transaction:

1. Tạo hoặc chiếm bản ghi idempotency key.
2. Nếu key đã tồn tại, kiểm tra request hash và xử lý theo trạng thái đã lưu.
3. Nếu key mới, tạo order.
4. Tạo event order-created trong outbox.
5. Lưu response hoặc order ID vào bản ghi idempotency.
6. Commit transaction.

Việc ghi order và outbox trong cùng transaction tránh tình huống order đã được tạo nhưng event cần phát lại không có bản ghi bền vững.

~~~text
BEGIN
  Insert idempotency record
  Insert order
  Insert outbox event
  Save response/order ID
COMMIT
~~~

Nếu transaction rollback, cả order và outbox event đều không được xem là đã tạo. Client có thể gửi lại cùng key.

Nếu database commit nhưng API dừng trước khi trả response, lần retry tra được idempotency record và trả lại order ID cũ.

### 3.2. Outbox publisher

Một tiến trình publisher đọc các outbox event chưa gửi và publish sang broker.

Trình tự thường dùng:

1. Claim một nhóm event đang pending bằng lease hoặc cơ chế khóa phù hợp.
2. Publish event lên broker.
3. Chờ broker xác nhận đã nhận theo mức bền vững mà cấu hình yêu cầu.
4. Đánh dấu event đã publish trong database.

Có một cửa sổ lỗi quan trọng: broker đã nhận event nhưng publisher dừng trước khi cập nhật outbox thành published. Khi khởi động lại, publisher có thể gửi event lần nữa.

Đây là hành vi giao ít nhất một lần thường gặp. Không nên cố giả định rằng publisher luôn có thể biết chắc một lần publish đã đến broker nếu acknowledgement bị mất. Consumer cần có cơ chế chống trùng.

### 3.3. Worker và inbox

Worker nhận event và thực hiện cập nhật nghiệp vụ. Bản ghi inbox được ghi cùng transaction với các thay đổi nội bộ.

~~~text
BEGIN
  Insert (consumer_name, event_id) into inbox
  If key already exists:
      COMMIT
      Return DUPLICATE

  Update inventory
  Update order status
COMMIT

Acknowledge message
~~~

Unique constraint trên cặp consumer_name và event_id giúp chỉ một lần xử lý được quyền thực hiện tác dụng phụ nội bộ. Nếu transaction thất bại, bản ghi inbox và thay đổi inventory cùng rollback. Khi message được giao lại, worker có thể xử lý lại từ đầu.

Nếu transaction commit thành công nhưng worker dừng trước acknowledgement, broker có thể giao lại message. Lần tiếp theo, inbox phát hiện event ID đã xử lý và worker xác nhận message mà không giảm tồn kho lần nữa.

### 3.4. Tác dụng phụ bên ngoài

Không nên giả định transaction database có thể rollback một lệnh đã gửi đến payment provider hoặc dịch vụ email. Nếu worker gọi hệ thống ngoài rồi database transaction thất bại, hai hệ thống có thể ở trạng thái khác nhau.

Trong bài thực hành, mock payment API hỗ trợ idempotency theo payment operation ID. Worker sử dụng cùng một operation ID trong mọi lần retry. Provider lưu kết quả đầu tiên và trả lại kết quả đó cho các lần gọi trùng.

Nếu hệ thống ngoài không hỗ trợ idempotency, cần một quy trình đối soát: truy vấn trạng thái giao dịch, dùng mã tham chiếu duy nhất và xử lý các trạng thái không chắc chắn. Không nên tạo operation ID mới chỉ vì client hoặc worker timeout.

## 4. Thiết lập đường cơ sở trước khi gây lỗi

Trước khi mô phỏng lỗi, chạy một giao dịch bình thường và ghi lại trạng thái.

### Bước 1: Khởi tạo dữ liệu

Tạo một mặt hàng có tồn kho ban đầu là 10. Tạo một khách hàng thử nghiệm và một mock payment account. Xóa dữ liệu của lần thử trước hoặc dùng ID mới cho từng lượt thử để tránh nhầm lẫn.

### Bước 2: Gửi yêu cầu tạo đơn

Gửi POST /orders với key order-intent-A và payload có quantity bằng 2. Lưu lại:

- HTTP status và response body.
- Idempotency key.
- Order ID.
- Event ID.
- Thời điểm request bắt đầu và kết thúc.

### Bước 3: Theo dõi xử lý bất đồng bộ

Chờ worker nhận event và hoàn tất. Kiểm tra:

- Có đúng một order.
- Order chuyển đến trạng thái mong đợi.
- Tồn kho giảm từ 10 xuống 8.
- Inbox có một event ID tương ứng.
- Outbox event được đánh dấu published.
- Mock provider có tối đa một payment operation thành công.

### Bước 4: Lưu đường cơ sở

Ghi lại số lượng bản ghi và trạng thái. Các giá trị này là mốc để so sánh sau khi fault injection.

| Thành phần | Trạng thái kỳ vọng sau luồng bình thường |
|---|---|
| orders | 1 order cho order-intent-A |
| idempotency_keys | 1 key hoàn tất, gắn với order ID |
| outbox | 1 event đã publish |
| inbox | 1 event đã xử lý |
| inventory | 10 - 2 = 8 |
| mock payment | Tối đa 1 charge cho operation ID |

## 5. Mô phỏng lỗi mạng tại các thời điểm khác nhau

Một timeout không cho biết server đã thực hiện nghiệp vụ hay chưa. Vì vậy, hãy tạo lỗi ở những điểm khác nhau của luồng và quan sát kết quả.

### 5.1. Tình huống A: request bị mất trước khi đến API

**Cách mô phỏng:** dùng proxy hoặc firewall trong môi trường thử nghiệm để drop kết nối trước khi request được chuyển đến API.

**Quan sát:**

- Client nhận connection error hoặc timeout.
- API không có log xử lý request.
- Database không có order hoặc idempotency record cho key đó.

**Hành động:** client retry cùng idempotency key và payload.

**Kết quả mong đợi:** API xử lý yêu cầu mới và tạo đúng một order.

Tình huống này cho thấy retry có thể cần thiết để hoàn tất yêu cầu khi lần gửi đầu chưa đến server.

### 5.2. Tình huống B: API commit xong nhưng response bị mất

**Cách mô phỏng:** đặt proxy drop response từ API sau khi database transaction đã commit. Có thể thêm một điểm fault injection sau commit và trước khi gửi response.

**Quan sát:**

- Client timeout.
- Database đã có order và idempotency record.
- Outbox event đã được tạo.
- Client không biết kết quả.

**Hành động:** retry cùng key và cùng payload.

**Kết quả mong đợi:** API phát lại response đã lưu, giữ nguyên order ID và không tạo order mới.

Đây là tình huống chứng minh vai trò của idempotency key. Nếu retry dùng key mới, API có thể hiểu đó là một ý định mới và tạo đơn trùng.

### 5.3. Tình huống C: kết nối bị ngắt trong lúc API đang xử lý

**Cách mô phỏng:** trì hoãn database hoặc ngắt kết nối API đến database trong khi transaction đang chạy.

**Quan sát:** API có thể rollback, commit hoặc để trạng thái kết quả chưa rõ với client tùy thời điểm lỗi.

**Hành động:** không suy luận từ timeout rằng transaction chắc chắn rollback. Sau khi database phục hồi, kiểm tra idempotency record và order. Retry cùng key.

**Kết quả mong đợi:** nếu transaction đã commit, API trả lại kết quả cũ; nếu transaction rollback, API có thể thực hiện lại. Không có hai order cho cùng ý định.

### 5.4. Tình huống D: broker tạm thời không sẵn sàng

**Cách mô phỏng:** dừng broker hoặc chặn kết nối publisher đến broker trong một khoảng thời gian.

**Quan sát:**

- Order đã commit trong database.
- Outbox event vẫn ở trạng thái pending hoặc retryable.
- Worker chưa nhận được event.
- Trạng thái đơn hàng có thể là ACCEPTED hoặc PENDING_PROCESSING.

**Hành động:** khôi phục broker và để publisher tiếp tục gửi outbox.

**Kết quả mong đợi:** event cuối cùng được publish và worker xử lý. Không cần client tạo lại order.

### 5.5. Tình huống E: broker nhận event nhưng publisher chưa đánh dấu outbox

**Cách mô phỏng:** publisher gửi event thành công, sau đó dừng ngay trước khi cập nhật outbox status.

**Quan sát:** broker đã có message nhưng database vẫn cho thấy outbox pending.

**Hành động:** khởi động lại publisher. Nó có thể gửi cùng event ID lần nữa.

**Kết quả mong đợi:** broker có thể giao hai bản message, nhưng worker chỉ thực hiện thay đổi nghiệp vụ một lần nhờ inbox deduplication.

### 5.6. Tình huống F: worker dừng trước khi commit

**Cách mô phỏng:** dừng worker sau khi bắt đầu transaction nhưng trước commit.

**Quan sát:** transaction bị rollback khi connection đóng hoặc transaction timeout. Inbox insert và cập nhật inventory không được commit.

**Hành động:** khởi động lại worker và cho broker giao lại message.

**Kết quả mong đợi:** worker xử lý message và giảm tồn kho đúng một lần.

### 5.7. Tình huống G: worker commit nhưng dừng trước acknowledgement

**Cách mô phỏng:** dừng worker sau khi database commit thành công nhưng trước khi gửi ack cho broker.

**Quan sát:**

- Inbox đã có event ID.
- Tồn kho đã giảm.
- Trạng thái order đã cập nhật.
- Broker chưa nhận acknowledgement nên message có thể được giao lại.

**Hành động:** khởi động worker và để broker redeliver message.

**Kết quả mong đợi:** worker thấy event ID đã có trong inbox, không thực hiện lại cập nhật tồn kho, rồi ack message.

Đây là tình huống quan trọng để kiểm chứng rằng deduplication và cập nhật nghiệp vụ nằm trong cùng transaction.

## 6. Bảng tổng hợp fault injection

| Tình huống | Điểm gây lỗi | Trạng thái có thể tồn tại | Hành động phục hồi | Điều cần xác minh |
|---|---|---|---|---|
| A. Request mất | Trước API | Chưa có order | Retry cùng key | Chỉ tạo một order |
| B. Response mất | Sau DB commit | Order đã tồn tại | Retry cùng key | Trả lại order ID cũ |
| C. DB gián đoạn | Trong transaction | Commit hoặc rollback tùy thời điểm | Kiểm tra key rồi retry | Không tạo order trùng |
| D. Broker ngừng | Trước publish | Outbox pending | Khởi động broker/publisher | Event được gửi sau phục hồi |
| E. Publisher dừng | Sau publish, trước đánh dấu | Message đã ở broker, outbox còn pending | Publisher gửi lại | Consumer xử lý hiệu ứng một lần |
| F. Worker dừng | Trước DB commit | Transaction rollback | Broker redelivery | Có thể xử lý lại an toàn |
| G. Worker dừng | Sau DB commit, trước ack | DB đã cập nhật, message chưa ack | Broker redelivery | Inbox chặn tác dụng phụ trùng |

Không phải mọi lần lỗi đều tạo ra cùng một trạng thái. Điểm quan trọng của bài thực hành là quan sát dữ liệu và log để xác định điều gì đã commit, điều gì còn pending và điều gì cần retry.

## 7. Retry với backoff, jitter và deadline

Client và các thành phần nội bộ không nên retry liên tục. Retry dồn dập có thể làm dịch vụ đang quá tải càng khó phục hồi.

Một chính sách minh họa:

- Timeout mỗi lần gọi: 3 giây.
- Số lần retry tối đa: 4.
- Backoff cơ sở: 0,5 giây.
- Backoff tăng theo cấp số nhân.
- Có jitter ngẫu nhiên.
- Deadline tổng thể: 20 giây.
- Chỉ retry lỗi được xác định là tạm thời và thao tác có thể retry an toàn.

Công thức backoff có giới hạn:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Full jitter chọn thời gian chờ ngẫu nhiên:

\[
d_n = \operatorname{random}(0, \min(d_{\max}, d_0 \times 2^n))
\]

Pseudo-code:

~~~text
attempt = 0
deadline = now + total_timeout

while attempt <= max_retries:
    remaining = deadline - now
    if remaining <= 0:
        return TIMEOUT_UNKNOWN

    result = send_request(
        same_idempotency_key,
        same_payload,
        timeout = min(per_attempt_timeout, remaining)
    )

    if result is success:
        return result

    if result is permanent_error:
        return result

    if operation_is_not_retry_safe:
        return UNKNOWN_RESULT_NEEDS_RECONCILIATION

    if attempt == max_retries:
        break

    wait = full_jitter(backoff(attempt))
    if now + wait >= deadline:
        break

    sleep(wait)
    attempt = attempt + 1

return RETRIES_EXHAUSTED
~~~

Điểm cần chú ý:

- Cùng một ý định nghiệp vụ phải dùng cùng idempotency key.
- Không retry lỗi validation hoặc lỗi phân quyền lặp đi lặp lại.
- Timeout sau khi gửi request là kết quả chưa chắc chắn.
- Khi retry hết ngân sách, cần trả trạng thái có thể đối soát thay vì tạo key mới.
- Nếu server trả Retry-After, client nên tôn trọng trong giới hạn deadline.
- Các tầng client, gateway và service cần phối hợp để tránh nhân số lần retry.

## 8. Kiểm tra trạng thái sau phục hồi

Sau mỗi tình huống lỗi, đừng chỉ xem service đã chạy lại hay chưa. Hãy kiểm tra các bất biến nghiệp vụ và mối quan hệ giữa các bảng.

### 8.1. Truy vấn trạng thái đơn hàng

~~~sql
SELECT order_id, customer_id, status, amount
FROM orders
WHERE customer_id = 'customer-42';
~~~

Đối với cùng một ý định tạo đơn, chỉ nên có một order ID.

### 8.2. Kiểm tra idempotency record

~~~sql
SELECT scope, request_key, request_hash, status, response_data
FROM idempotency_keys
WHERE request_key = 'order-intent-A';
~~~

Kết quả phải gắn với order ID đã tạo. Cùng key nhưng payload khác phải bị phát hiện là xung đột.

### 8.3. Kiểm tra outbox

~~~sql
SELECT event_id, event_type, status, created_at, published_at
FROM outbox
WHERE aggregate_id = '<order-id>';
~~~

Nếu broker tạm thời ngừng hoạt động, event có thể còn pending. Sau phục hồi, publisher phải tiếp tục gửi. Nếu publisher đã gửi nhưng chưa đánh dấu, cùng event ID có thể được gửi lại.

### 8.4. Kiểm tra inbox

~~~sql
SELECT consumer_name, event_id, processed_at
FROM inbox
WHERE event_id = '<event-id>';
~~~

Một event đã xử lý thành công chỉ có một bản ghi inbox theo khóa duy nhất của consumer và event. Số lần broker giao message có thể lớn hơn một, nhưng số lần áp dụng hiệu ứng nội bộ phải là một.

### 8.5. Kiểm tra tồn kho và thanh toán

Với mặt hàng có tồn kho ban đầu 10 và một đơn hàng quantity 2:

\[
\text{Expected inventory} = 10 - 2 = 8
\]

Tồn kho phải là 8 sau mọi lần retry và redelivery của cùng event. Mock payment provider cũng phải có tối đa một charge cho cùng payment operation ID.

Nếu hệ thống cho phép hủy đơn hoặc hoàn tiền, cần xét các chuyển trạng thái nghiệp vụ tiếp theo. Một khoản hoàn tiền là một thao tác mới có operation ID riêng, không phải retry của khoản charge ban đầu.

## 9. Quan sát hệ thống trong khi thử nghiệm

Để hiểu điều gì đã xảy ra, các thành phần cần ghi log có thể liên kết với nhau. Một bộ trường log tham khảo:

| Trường | Ý nghĩa |
|---|---|
| request_id | Định danh một lần gọi HTTP |
| idempotency_key | Định danh ý định nghiệp vụ |
| order_id | Tài nguyên được tạo |
| event_id | Định danh sự kiện trong outbox/broker |
| delivery_attempt | Số lần broker giao message |
| consumer_name | Worker xử lý message |
| payment_operation_id | Định danh thao tác thanh toán |
| trace_id | Liên kết các span qua nhiều dịch vụ |
| status | Kết quả của từng bước |
| duration_ms | Thời gian thực hiện |
| error_class | Nhóm lỗi, ví dụ timeout hoặc connection reset |

Không ghi token, mật khẩu, thông tin thẻ hoặc dữ liệu cá nhân không cần thiết vào log. Idempotency key có thể xuất hiện trong log để truy vết, nhưng cần kiểm soát quyền đọc và chính sách lưu giữ.

### 9.1. Metric hữu ích

Theo dõi các chỉ số:

- Số request timeout và tỷ lệ lỗi theo endpoint.
- Số lần retry ở client và service.
- Số request trùng theo idempotency key.
- Số outbox event đang pending và tuổi event lâu nhất.
- Độ trễ từ lúc tạo outbox đến lúc publish.
- Số message redelivery.
- Số event bị inbox nhận diện là duplicate.
- Độ sâu queue và tuổi message cũ nhất.
- Số message chuyển vào dead-letter queue.
- Thời gian xử lý worker.
- Số transaction rollback.
- Số payment operation bị truy vấn lại hoặc đối soát.

Một metric như số duplicate tăng không nhất thiết là lỗi nếu hệ thống đang phục hồi sau một lần publisher restart. Điều quan trọng là duplicate không làm thay đổi trạng thái nghiệp vụ thêm lần nữa.

### 9.2. Trace một ý định qua nhiều lần thử

Một ý định đặt hàng có thể có nhiều request ID vì client retry, nhưng phải giữ cùng idempotency key và cuối cùng gắn với một order ID.

~~~text
trace: T-100
  request R-1  -> timeout
  request R-2  -> response replayed
  order O-900  -> created once
  event E-700  -> published twice
  worker W-1   -> committed
  worker W-2   -> duplicate detected
  inventory    -> decremented once
~~~

Trace giúp phân biệt số lần truyền thông điệp với số lần thực hiện hiệu ứng nghiệp vụ.

## 10. Dead-letter queue và xử lý message không thể hoàn tất

Không phải message nào cũng sẽ xử lý thành công sau vài lần retry. Một message có payload không hợp lệ, tham chiếu tài nguyên không tồn tại hoặc vi phạm ràng buộc nghiệp vụ có thể thất bại mãi mãi.

**Dead-letter queue (DLQ)** giữ các message đã vượt chính sách retry hoặc được xác định là không thể xử lý tự động. DLQ cần có quy trình vận hành:

1. Ghi nguyên nhân và số lần thử.
2. Giữ event ID và thông tin truy vết.
3. Phân loại lỗi tạm thời hay lỗi dữ liệu.
4. Sửa nguyên nhân hoặc dữ liệu theo quy trình có kiểm soát.
5. Quyết định replay, bỏ qua hoặc xử lý thủ công.
6. Theo dõi kết quả sau replay.

Không nên tự động replay toàn bộ DLQ mà không kiểm tra. Nếu lỗi nghiệp vụ chưa được sửa, message sẽ tiếp tục thất bại; nếu tác dụng phụ đã xảy ra nhưng acknowledgement bị mất, replay cần dựa vào inbox và idempotency để tránh lặp.

## 11. Phục hồi khi database hoặc worker khởi động lại

### 11.1. Database phục hồi

Sau khi database khởi động lại:

- Kiểm tra trạng thái recovery và tính nhất quán của transaction.
- Xác định các transaction đã commit và rollback.
- Kiểm tra kết nối từ API, publisher và worker.
- Xác minh bản ghi idempotency, outbox và inbox còn tồn tại.
- Chỉ mở lại luồng xử lý khi database sẵn sàng nhận ghi.

Database có thể phục hồi transaction đã commit từ log bền vững. Tuy nhiên, kết quả phụ thuộc cấu hình durability, loại storage và chính sách backup. Không nên coi mọi lần database restart là bằng chứng rằng dữ liệu đã được ghi bền vững.

### 11.2. Worker khởi động lại

Worker cần có thể tiếp tục từ message chưa ack hoặc từ các message trong queue. Khi nhận lại message đã xử lý, inbox deduplication ngăn thực hiện tác dụng phụ lần nữa.

Worker cũng cần xử lý trạng thái đang dở dang. Nếu có một bản ghi operation IN_PROGRESS, hệ thống cần xác định nó còn đang chạy, đã hoàn tất bên ngoài hay cần đối soát trước khi thử lại.

### 11.3. Publisher khởi động lại

Publisher quét outbox còn pending hoặc lease đã hết hạn. Một event đã publish nhưng chưa đánh dấu có thể được gửi lại. Đây là lý do event ID phải ổn định và consumer cần chống trùng.

Không nên xóa outbox record ngay sau lần publish đầu nếu hệ thống cần khả năng điều tra hoặc đối soát. Chính sách retention phải cân bằng dung lượng, kiểm toán và khả năng replay.

## 12. Kế hoạch chạy lab theo thứ tự

Thực hiện các bước sau trong môi trường local/staging. Mỗi lần thử nên dùng ID riêng hoặc reset dữ liệu về một trạng thái xác định.

### Giai đoạn 1: Đường cơ sở

- Khởi động API, database, broker, publisher, worker và mock provider.
- Tạo mặt hàng tồn kho 10.
- Gửi một yêu cầu tạo đơn với key duy nhất.
- Chờ worker hoàn tất.
- Ghi lại order ID, event ID, payment operation ID và tồn kho.
- Xác minh các bất biến ban đầu.

### Giai đoạn 2: Retry phía client

- Drop request trước khi API nhận.
- Ghi nhận timeout.
- Retry cùng key và payload.
- Xác minh chỉ có một order.

Sau đó, drop response sau commit. Retry lại cùng key và xác minh API trả order ID cũ.

### Giai đoạn 3: Duplicate message

- Publish cùng event ID hai lần hoặc cấu hình broker redelivery.
- Xác minh worker chỉ giảm tồn kho một lần.
- Kiểm tra inbox chỉ có một record cho consumer/event.

### Giai đoạn 4: Crash window của worker

- Dừng worker trước commit và quan sát rollback.
- Khởi động lại worker, xác minh message được xử lý.
- Dừng worker sau commit nhưng trước ack.
- Để broker giao lại, xác minh inbox chặn tác dụng phụ trùng.

### Giai đoạn 5: Broker và publisher recovery

- Dừng broker khi có outbox pending.
- Khôi phục broker.
- Quan sát publisher gửi lại.
- Mô phỏng publisher dừng sau publish nhưng trước khi đánh dấu.
- Xác minh duplicate được consumer xử lý an toàn.

### Giai đoạn 6: Kiểm tra vận hành

- Xem queue depth, tuổi outbox pending và redelivery count.
- Kiểm tra trace xuyên các lần retry.
- Đưa một message lỗi có chủ đích vào DLQ.
- Thực hiện quy trình sửa nguyên nhân và replay có kiểm soát.
- Ghi lại thời gian phục hồi và các bước thủ công.

### Giai đoạn 7: Tổng kết bằng chứng

- Chạy lại truy vấn kiểm tra orders, idempotency, outbox, inbox, inventory và payment.
- So sánh với các bất biến.
- Ghi lại những trường hợp không đạt.
- Đề xuất thay đổi và chạy lại đúng kịch bản đã thất bại.

## 13. Tiêu chí chấp nhận

Một lượt thực hành được xem là đạt khi:

| Tiêu chí | Kết quả cần có |
|---|---|
| Retry sau khi request mất | Một order được tạo sau khi retry |
| Retry sau khi response mất | Trả lại cùng order ID, không tạo order mới |
| Cùng key, payload khác | Bị từ chối theo hợp đồng |
| Duplicate message | Tồn kho chỉ thay đổi một lần |
| Worker crash trước commit | Transaction rollback và message có thể xử lý lại |
| Worker crash sau commit trước ack | Redelivery không lặp tác dụng phụ |
| Broker ngừng tạm thời | Outbox còn pending và được publish sau phục hồi |
| Publisher crash sau publish | Duplicate event được consumer nhận diện |
| Payment provider timeout | Cùng operation ID không tạo charge thứ hai |
| Message không xử lý được | Được ghi nhận và đưa vào DLQ theo chính sách |
| Phục hồi dịch vụ | Các bất biến nghiệp vụ vẫn đúng |

Có thể chấm kết quả theo ba mức:

- **Đạt:** mọi bất biến đều đúng, các tình huống phục hồi đã được kiểm chứng.
- **Đạt có điều kiện:** trạng thái nghiệp vụ cuối cùng đúng nhưng cần thao tác thủ công hoặc có thời gian phục hồi vượt mục tiêu.
- **Chưa đạt:** có order, charge hoặc cập nhật tồn kho trùng; mất event; hoặc không xác định được trạng thái sau lỗi.

## 14. Phân tích các kết quả thường gặp

### 14.1. Hai order cùng được tạo sau retry

Nguyên nhân có thể là client tạo key mới cho mỗi lần thử, server không có unique constraint, hoặc kiểm tra key và tạo order không nằm trong một transaction an toàn.

Cách khắc phục: giữ key ổn định ở client, đặt unique constraint theo scope/key và lưu kết quả cùng transaction tạo order.

### 14.2. Tồn kho giảm hai lần sau redelivery

Nguyên nhân có thể là worker ack sau khi thay đổi dữ liệu nhưng không có inbox, hoặc inbox được ghi trong transaction riêng và không nguyên tử với cập nhật inventory.

Cách khắc phục: ghi inbox và thay đổi nghiệp vụ trong cùng transaction; chỉ ack sau commit.

### 14.3. Event bị mất khi publisher dừng

Nguyên nhân có thể là order đã commit nhưng event chỉ được gửi trực tiếp sau transaction, không có outbox bền vững. API dừng giữa hai bước làm mất event.

Cách khắc phục: ghi outbox cùng transaction với order và dùng publisher retry.

### 14.4. Payment bị charge trùng dù worker có inbox

Inbox chỉ bảo vệ các thao tác nằm trong transaction mà nó bao phủ. Nếu worker gọi provider trước, provider charge thành công, rồi worker chết trước khi ghi inbox/commit, message redelivery có thể gọi charge lần nữa.

Cách khắc phục: dùng payment operation ID ổn định và idempotency key của provider; bổ sung trạng thái operation và reconciliation.

### 14.5. Queue tăng mãi sau khi hệ thống phục hồi

Có thể worker bị lỗi liên tục, throughput thấp hơn tốc độ publish, message bị poison hoặc retry quá nhanh. Cần phân loại lỗi, backoff, DLQ, mở rộng worker có kiểm soát và theo dõi tuổi message cũ nhất.

### 14.6. Log cho thấy success nhưng dữ liệu sai

Log success có thể được ghi trước commit hoặc trước khi tác dụng phụ hoàn tất. Cần xác định rõ sự kiện nào được log là “accepted”, “committed”, “published”, “processed” và “acknowledged”. Trạng thái nghiệp vụ phải được xác minh từ dữ liệu bền vững.

## 15. Kết nối với RPO, RTO và khả năng phục hồi

Các tình huống mất kết nối và retry cũng liên quan đến mục tiêu phục hồi dữ liệu và dịch vụ.

- **RPO** đặt giới hạn dữ liệu có thể mất khi database hoặc storage gặp sự cố.
- **RTO** đặt giới hạn thời gian đưa API, broker, worker và các phụ thuộc trở lại trạng thái hoạt động.
- **Backup/restore** giúp phục hồi sau lỗi dữ liệu hoặc mất miền lưu trữ.
- **Replication** giúp duy trì bản sao gần nguồn, nhưng có thể sao chép cả thao tác xóa hoặc dữ liệu hỏng.
- **Outbox/inbox** giúp nối các bước bất đồng bộ và xử lý giao lại.
- **Idempotency** giúp retry không tạo tác dụng phụ nghiệp vụ trùng.

Một hệ thống có retry đúng nhưng không có backup vẫn có thể mất dữ liệu khi storage hỏng. Một hệ thống có backup nhưng không có idempotency vẫn có thể tạo đơn hoặc thanh toán trùng khi mạng không ổn định. Các cơ chế giải quyết những lớp rủi ro khác nhau và cần được kiểm thử cùng nhau.

### 15.1. Đo thời gian phục hồi trong lab

Ghi lại:

- Thời điểm phát hiện lỗi.
- Thời điểm xác định thành phần gây lỗi.
- Thời điểm broker/database/worker hoạt động trở lại.
- Thời điểm backlog được xử lý hết.
- Thời điểm đơn hàng và tồn kho đạt trạng thái nhất quán.
- Thời điểm nghiệp vụ xác nhận luồng hoàn tất.

Không nên xem việc process đã khởi động là thời điểm kết thúc phục hồi nếu queue vẫn còn backlog hoặc đơn hàng vẫn ở trạng thái không xác định.

## 16. Câu hỏi mở rộng

1. Nếu API tạo order và outbox trong hai transaction khác nhau, cửa sổ lỗi nào có thể làm mất event?
2. Nếu broker hỗ trợ exactly-once processing trong phạm vi nội bộ của nó, vì sao worker vẫn có thể cần inbox?
3. Nếu worker gửi email trước khi commit database, điều gì xảy ra khi transaction rollback?
4. Có thể xóa inbox record ngay sau khi xử lý không? Cần dựa vào khoảng thời gian nào để quyết định?
5. Nếu client timeout và retry sau khi idempotency key hết hạn, hệ thống cần làm gì?
6. Làm thế nào phân biệt một request bị mất trước khi đến server với một request đã commit nhưng response bị mất?
7. Nếu queue có thứ tự theo partition, điều đó có bảo đảm thứ tự giữa mọi partition không?
8. Nếu một message lỗi liên tục được retry, nó có thể ảnh hưởng đến message khác như thế nào?
9. Làm sao kiểm tra một payment operation đã thành công nếu provider timeout và không trả kết quả?
10. Vì sao phải kiểm tra trạng thái database sau khi process khởi động lại thay vì chỉ dựa vào log trước khi crash?

**Gợi ý thảo luận:**

- Outbox giúp commit trạng thái nghiệp vụ và ý định phát event cùng nhau.
- Exactly-once trong broker không tự bao phủ transaction của database hoặc tác dụng phụ bên ngoài.
- Tác dụng phụ gửi trước commit có thể tồn tại dù database rollback; cần outbox hoặc operation idempotent.
- Inbox retention phải dài hơn thời gian message có thể redeliver/replay, có tính đến chính sách vận hành và khôi phục.
- Sau khi key hết hạn, cần truy vấn trạng thái nghiệp vụ hoặc reconciliation trước khi tạo ý định mới.
- Trace ID, request ID, idempotency key và dữ liệu bền vững giúp xác định kết quả; timeout đơn lẻ không đủ.
- Ordering thường chỉ được bảo đảm trong phạm vi partition hoặc key theo hợp đồng broker.
- Poison message có thể gây retry storm hoặc chặn xử lý; dùng backoff, DLQ và phân loại lỗi.
- Dùng operation ID ổn định để truy vấn provider hoặc đối soát giao dịch.
- Log có thể chưa được flush hoặc có thể ghi trước commit; trạng thái bền vững mới là căn cứ kiểm chứng.

## 17. Kết luận

Mất kết nối, timeout và message trùng là những tình huống bình thường cần được dự liệu trong hệ thống phân tán. Một request có thể đã được commit dù client không nhận được phản hồi; một message có thể đã được xử lý dù broker chưa nhận acknowledgement; publisher hoặc worker có thể gửi lại cùng một event sau khi khởi động lại.

Thiết kế đáng tin cậy cần phối hợp idempotency key ở API, transaction và outbox ở phía ghi, inbox/deduplication ở consumer, operation ID cho tác dụng phụ bên ngoài, cùng retry có backoff và deadline. Fault injection và restore test giúp kiểm chứng các hợp đồng này trong điều kiện có lỗi.

Kết quả cần đánh giá bằng trạng thái nghiệp vụ bền vững: không tạo đơn hoặc thanh toán trùng, không mất event đã commit, tồn kho thay đổi đúng một lần và hệ thống có thể tiếp tục xử lý sau phục hồi.


