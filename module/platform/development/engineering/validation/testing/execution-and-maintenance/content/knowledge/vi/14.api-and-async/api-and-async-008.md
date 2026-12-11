# Kiểm tra idempotency khi yêu cầu hoặc message được gửi lại

Trong hệ thống phân tán, một yêu cầu có thể đã được xử lý nhưng phản hồi không đến được người gửi. Client nhìn thấy timeout và không biết thao tác đã thành công hay chưa. Nếu gửi lại yêu cầu, server có thể thực hiện nghiệp vụ lần thứ hai: tạo hai đơn hàng, trừ tiền hai lần hoặc phát hai thông báo. Với message queue, broker cũng có thể giao lại message khi consumer đã xử lý nhưng chưa kịp xác nhận (acknowledge).

Idempotency giúp việc gửi lại cùng một ý định nghiệp vụ không tạo thêm tác động ngoài dự kiến. Với API, hệ thống thường dùng idempotency key để nhận diện cùng một yêu cầu logic và trả lại kết quả đã ghi nhận. Với message, consumer lưu dấu việc xử lý message theo định danh ổn định và kết hợp dấu đó với thay đổi nghiệp vụ trong cùng transaction khi có thể.

Idempotency không có nghĩa mọi request giống nhau đều là một request. Hai lần mua cùng một sản phẩm có thể là hai ý định hợp lệ. Hệ thống cần phân biệt lần retry của cùng một ý định với một thao tác mới. Vì vậy, thiết kế phải xác định ai tạo key, key có phạm vi nào, payload nào được xem là cùng yêu cầu, trạng thái xử lý được lưu ở đâu và thời gian lưu dấu là bao lâu.

## Kết quả học tập

Sau bài học, người học có thể:

- Giải thích idempotency và phân biệt nó với deduplication.
- Thiết kế idempotency key cho API và giữ nguyên key khi retry cùng một ý định.
- Lưu fingerprint, trạng thái và kết quả để xử lý request lặp.
- Ngăn hai request đồng thời cùng key tạo ra side effect hai lần.
- Xây dựng consumer idempotent bằng inbox hoặc bảng processed message.
- Kết hợp transaction, transactional outbox và idempotency ở dịch vụ downstream.
- Phân loại lỗi có thể retry, dùng backoff và xử lý kết quả không xác định.
- Viết test cho retry tuần tự, retry đồng thời, redelivery và các điểm crash.

## 1. Idempotency là gì?

Một thao tác được gọi là idempotent nếu thực hiện nó nhiều lần với cùng một ý định và cùng điều kiện nghiệp vụ tạo ra hiệu ứng cuối tương đương với thực hiện một lần.

Có thể mô tả bằng công thức:

\[
f(f(x)) = f(x)
\]

Trong hệ thống thực tế, điều quan trọng là hiệu ứng nghiệp vụ và trạng thái quan sát được. Một thao tác đặt trạng thái tài khoản thành inactive có thể idempotent: gọi lại vẫn để tài khoản inactive. Một thao tác tăng số dư thêm 100 đơn vị không idempotent: gọi hai lần làm số dư tăng 200.

Ví dụ:

| Thao tác | Có thể idempotent không? | Lý do |
|---|---|---|
| Đặt trạng thái đơn hàng thành cancelled | Có | Gửi lại vẫn giữ trạng thái cancelled nếu không có side effect lặp |
| Xóa một tài nguyên theo ID | Thường có về hiệu ứng cuối | Tài nguyên vẫn ở trạng thái không tồn tại sau lần gọi tiếp |
| Tăng số lượng tồn kho thêm 1 | Không | Mỗi lần gọi làm số lượng tăng thêm |
| Tạo đơn hàng mới | Không mặc định | Mỗi lần gọi có thể tạo một đơn mới |
| Ghi nhận thanh toán | Không mặc định | Có thể tạo giao dịch hoặc thu tiền nhiều lần |
| Đặt cấu hình bằng một giá trị xác định | Thường có | Lặp lại vẫn đưa cấu hình về cùng giá trị |

Một API có thể làm thao tác vốn không idempotent trở nên an toàn khi retry bằng cách gắn một định danh duy nhất cho ý định nghiệp vụ và lưu kết quả của lần xử lý đầu tiên.

### 1.1. Idempotency khác deduplication thế nào?

Hai khái niệm có liên quan nhưng không hoàn toàn giống nhau:

- **Idempotency:** thiết kế hành vi để lặp lại cùng một ý định không làm thay đổi hiệu ứng nghiệp vụ ngoài dự kiến.
- **Deduplication:** nhận diện và loại bỏ lần giao trùng dựa trên một định danh hoặc tiêu chí trùng lặp.

Deduplication thường là một kỹ thuật để xây dựng consumer idempotent. Tuy nhiên, chỉ bỏ qua message trùng chưa đủ nếu lần xử lý đầu tiên đã ghi dấu message nhưng chưa hoàn tất thay đổi nghiệp vụ. Dấu đã xử lý và side effect cần được lưu một cách nhất quán.

### 1.2. Idempotency không đồng nghĩa exactly-once delivery

Mạng, broker và client có thể giao hoặc gửi lại cùng một thông điệp nhiều lần. Hệ thống thường dựa trên at-least-once delivery cùng xử lý idempotent để đạt hiệu ứng nghiệp vụ một lần trong phạm vi được thiết kế.

Không nên hiểu rằng broker hoặc API bảo đảm message chỉ đến đúng một lần. Một message có thể được giao lặp; một publisher có thể gửi lặp sau timeout; một consumer có thể xử lý xong rồi crash trước ack. Idempotency giúp những lần lặp đó không nhân đôi hiệu ứng.

## 2. Xác định một ý định nghiệp vụ

Trước khi tạo idempotency key, cần xác định điều gì được xem là cùng một thao tác. Ví dụ, client bấm nút thanh toán một lần rồi mạng timeout. Lần gửi lại sau đó vẫn thuộc cùng ý định thanh toán. Nếu khách hàng quay lại và chủ động mua thêm một đơn khác, đó là ý định mới dù payload có thể giống hệt.

Vì vậy, không nên tự động tạo key bằng cách hash toàn bộ payload rồi coi hai payload giống nhau là một ý định. Hai đơn hàng giống nội dung vẫn có thể là hai lần mua hợp lệ.

Key nên được tạo cho mỗi ý định nghiệp vụ ở phía client hoặc service điều phối, sau đó được giữ nguyên trong toàn bộ lần retry của ý định đó.

Ví dụ:

~~~text
Ý định thanh toán lần đầu:
  idempotency key = pay-intent-8f2...

Retry vì timeout:
  idempotency key = pay-intent-8f2...

Khách hàng tạo một ý định thanh toán mới:
  idempotency key = pay-intent-b91...
~~~

Key có thể là UUID hoặc giá trị ngẫu nhiên đủ khó trùng. Không dùng số thứ tự cục bộ có thể bị reset khi app khởi động lại nếu key đó có thể va chạm trong phạm vi lưu trữ.

### 2.1. Phạm vi của key

Một key cần được đặt trong một phạm vi rõ ràng. Ví dụ, có thể định danh bằng tổ hợp:

- Tenant hoặc tài khoản gọi API.
- Tên operation hoặc endpoint.
- Idempotency key do client cung cấp.

Không nên chỉ dùng key toàn cục nếu hai khách hàng độc lập có thể tạo cùng một giá trị. Ngược lại, cũng không nên gắn key với một phạm vi quá hẹp khiến cùng ý định bị xem là mới khi request đi qua instance hoặc region khác.

Phạm vi phải được áp dụng nhất quán ở tất cả instance xử lý cùng operation. Nếu mỗi server lưu key trong bộ nhớ riêng, request retry đến server khác có thể được thực hiện lần nữa.

### 2.2. Key không phải credential

Idempotency key dùng để nhận diện một ý định, không phải bằng chứng xác thực hoặc quyền truy cập. Server vẫn phải xác thực caller và kiểm tra caller có quyền đọc kết quả gắn với key hay không. Không được để người dùng đoán key của người khác rồi lấy response hoặc dữ liệu nhạy cảm.

Tránh đưa nguyên key hoặc payload nhạy cảm vào log nếu không cần. Có thể log một fingerprint hoặc giá trị đã rút gọn để truy vết.

## 3. Thiết kế idempotency cho API

Một API tạo tài nguyên hoặc thực hiện nghiệp vụ có side effect có thể nhận header idempotency key:

~~~http
POST /payments
Idempotency-Key: pay-intent-8f2c
Content-Type: application/json

{
  "orderId": "ORD-100",
  "amount": 250000,
  "currency": "VND"
}
~~~

Server dùng key trong phạm vi caller và operation để nhận diện lần retry. Nếu đây là lần đầu, server thực hiện nghiệp vụ và lưu kết quả. Nếu cùng key được gửi lại với cùng nội dung, server trả lại kết quả đã lưu hoặc trạng thái xử lý hiện tại. Nếu key cũ được dùng với nội dung khác, server cần từ chối theo hợp đồng đã công bố.

### 3.1. Fingerprint của request

Ngoài key, server thường lưu fingerprint của request để kiểm tra cùng key có đang được dùng cho cùng một nội dung hay không. Fingerprint có thể được tính từ payload đã chuẩn hóa cùng các trường có ý nghĩa nghiệp vụ.

Khi tạo fingerprint, cần xác định:

- Trường nào ảnh hưởng đến kết quả nghiệp vụ.
- Trường nào chỉ là metadata hoặc có thể thay đổi giữa các lần retry.
- Cách chuẩn hóa JSON, thứ tự field, số thập phân và encoding.
- Các giá trị mặc định có được áp dụng trước khi tính fingerprint không.
- Caller, tenant và operation có nằm trong phạm vi key riêng hay không.

Không nên hash chuỗi JSON thô nếu thứ tự field hoặc cách biểu diễn tương đương có thể thay đổi giữa các lần gửi. Hai payload có cùng ý nghĩa nghiệp vụ nên tạo fingerprint giống nhau theo quy tắc của API.

### 3.2. Lưu key và kết quả

Một bảng idempotency có thể chứa các trường:

| Trường | Mục đích |
|---|---|
| scope | Tenant, caller hoặc phạm vi operation |
| operation | Tên operation hoặc loại yêu cầu |
| idempotency_key | Key nhận từ caller |
| request_fingerprint | Dấu vân tay nội dung request |
| status | Trạng thái như IN_PROGRESS hoặc COMPLETED |
| response_status | Mã phản hồi đã lưu |
| response_body | Kết quả có thể phát lại |
| resource_id | ID tài nguyên nghiệp vụ đã tạo |
| created_at / expires_at | Thời điểm tạo và hết hạn |

Ràng buộc duy nhất thường được đặt trên tổ hợp scope, operation và idempotency_key. Unique constraint là lớp bảo vệ quan trọng khi nhiều request cùng key đến đồng thời.

Ví dụ DDL khái niệm:

~~~sql
CREATE TABLE idempotency_records (
    scope_id             VARCHAR(100) NOT NULL,
    operation            VARCHAR(100) NOT NULL,
    idempotency_key      VARCHAR(200) NOT NULL,
    request_fingerprint  VARCHAR(128) NOT NULL,
    status               VARCHAR(20) NOT NULL,
    response_status      INTEGER,
    response_body        TEXT,
    resource_id          VARCHAR(100),
    created_at           TIMESTAMP NOT NULL,
    expires_at           TIMESTAMP,
    PRIMARY KEY (scope_id, operation, idempotency_key)
);
~~~

Kiểu dữ liệu, độ dài key, kiểu JSON và cú pháp thời gian cần điều chỉnh theo database thực tế. Không lưu response chứa secret hoặc dữ liệu cá nhân vượt quá nhu cầu phát lại.

### 3.3. Quy trình xử lý request

Một luồng tổng quát:

1. Xác thực caller và kiểm tra quyền.
2. Kiểm tra key có được cung cấp và đúng định dạng.
3. Tính fingerprint từ request đã chuẩn hóa.
4. Tìm hoặc tạo bản ghi idempotency trong phạm vi đã xác định.
5. Nếu key đã hoàn tất và fingerprint khớp, phát lại kết quả đã lưu.
6. Nếu key đang xử lý, trả trạng thái theo hợp đồng, chẳng hạn 202 hoặc 409 kèm hướng dẫn retry.
7. Nếu key đã dùng với fingerprint khác, từ chối.
8. Nếu key mới, thực hiện nghiệp vụ và lưu kết quả theo chiến lược transaction.

Các mã HTTP cụ thể phụ thuộc API contract. Điều quan trọng là client biết khi nào nên chờ, khi nào có thể retry cùng key và khi nào phải sửa request hoặc tạo ý định mới.

### 3.4. Cùng key nhưng payload khác

Ví dụ lần đầu:

~~~http
Idempotency-Key: pay-intent-8f2c

{"orderId":"ORD-100","amount":250000}
~~~

Lần sau cùng key nhưng amount đổi:

~~~http
Idempotency-Key: pay-intent-8f2c

{"orderId":"ORD-100","amount":300000}
~~~

Server không nên âm thầm trả lại kết quả thanh toán cũ như thể request mới đã được xử lý, cũng không nên thực hiện khoản thanh toán thứ hai. Hãy trả lỗi xung đột theo hợp đồng, ví dụ HTTP 409, và ghi rõ key đã được dùng với request khác.

### 3.5. Phát lại response

Khi request lặp có cùng key và fingerprint, server có thể trả lại status code và response body đã lưu. Với một số API, response phát lại có thể thêm header chỉ ra đây là kết quả đã được xử lý trước đó.

Phải xác định rõ dữ liệu nào được lưu và phát lại. Không nên lưu response chứa token dùng một lần hoặc thông tin đã hết hiệu lực mà không xem xét semantics. Nếu tài nguyên đã thay đổi sau lần tạo, API cần quy định phát lại response gốc hay trả trạng thái hiện tại của tài nguyên.

## 4. Xử lý hai request cùng key đến đồng thời

Chỉ kiểm tra key bằng câu lệnh SELECT rồi mới INSERT là chưa đủ. Hai instance có thể cùng đọc thấy chưa có key, rồi cả hai cùng thực hiện nghiệp vụ. Đây là race condition.

Ví dụ trình tự lỗi:

~~~text
Request A: SELECT key -> không có
Request B: SELECT key -> không có
Request A: tạo payment
Request B: tạo payment
Request A: INSERT idempotency record
Request B: INSERT hoặc ghi nghiệp vụ trùng
~~~

Phải có cơ chế đồng bộ hóa ở nơi dùng chung, thường là unique constraint, row lock hoặc thao tác insert nguyên tử. Lock trong bộ nhớ của một instance không bảo vệ được các instance khác.

### 4.1. Claim key bằng unique constraint

Một chiến lược là tạo bản ghi IN_PROGRESS trước khi thực hiện side effect. Chỉ một request có thể insert thành công với khóa duy nhất. Request còn lại đọc bản ghi hiện có và xử lý theo trạng thái.

Pseudocode:

~~~text
BEGIN

INSERT idempotency_record(scope, operation, key, fingerprint, IN_PROGRESS)

Nếu insert thành công:
    thực hiện nghiệp vụ trong transaction phù hợp
    lưu response và chuyển trạng thái COMPLETED
    COMMIT

Nếu unique conflict:
    đọc bản ghi hiện có
    nếu fingerprint khác: trả conflict
    nếu COMPLETED: phát lại response
    nếu IN_PROGRESS: chờ hoặc trả trạng thái đang xử lý
~~~

Chi tiết xử lý unique conflict và khả năng đọc bản ghi phụ thuộc database và isolation level. Cần kiểm tra transaction có bị đánh dấu lỗi sau constraint violation hay không và cách lấy lại trạng thái trong transaction mới.

### 4.2. Giữ claim và nghiệp vụ trong cùng transaction

Nếu side effect chỉ nằm trong cùng database, cách mạnh là ghi idempotency record, dữ liệu nghiệp vụ và response trong cùng một transaction. Nếu transaction rollback, claim và thay đổi nghiệp vụ cùng rollback. Request retry sau đó có thể thử lại.

Nếu bản ghi IN_PROGRESS được commit riêng trước khi nghiệp vụ chạy, cần có cơ chế phục hồi khi process chết và để lại trạng thái đang xử lý. Có thể dùng lease, thời hạn sở hữu, heartbeat hoặc worker reconciliation. Không được xóa IN_PROGRESS chỉ dựa trên một timeout ngắn khi request cũ vẫn có thể đang thực thi.

### 4.3. Trạng thái đang xử lý kéo dài

Một request có thể bị treo hoặc process bị dừng sau khi claim key. Bản ghi IN_PROGRESS cần đủ thông tin để xác định:

- Ai đang sở hữu xử lý, chẳng hạn worker hoặc lease token.
- Thời điểm bắt đầu và heartbeat gần nhất.
- Lease hết hạn khi nào.
- Có thể retry an toàn hay cần kiểm tra side effect trước.
- Ai được phép tiếp quản.

Không nên cho request mới tiếp quản chỉ vì bản ghi cũ đã quá tuổi nếu thao tác bên ngoài có thể vẫn đang diễn ra. Với thanh toán hoặc API đối tác, trước khi retry cần truy vấn trạng thái bằng business ID hoặc idempotency key ở hệ thống đích.

## 5. Transaction và side effect bên ngoài

Lưu idempotency record cùng thay đổi nghiệp vụ trong một transaction bảo vệ được dữ liệu thuộc cùng database. Nó không tự bảo vệ email, message broker, object storage hoặc API bên ngoài.

Ví dụ:

1. Server claim key.
2. Gọi cổng thanh toán và cổng thanh toán thu tiền.
3. Server crash trước khi lưu kết quả vào database.
4. Client retry cùng key.

Nếu server gọi cổng thanh toán lại bằng một key mới hoặc không có cơ chế phối hợp, khách hàng có thể bị thu tiền hai lần.

### 5.1. Dùng cùng idempotency key ở dịch vụ downstream

Nếu dịch vụ thanh toán hỗ trợ idempotency key, truyền một định danh ổn định cho cùng ý định thanh toán. Khi retry, dùng lại key đó. Dịch vụ đích có thể phát lại kết quả hoặc trả trạng thái giao dịch trước đó.

Key nội bộ và key downstream có thể khác định dạng, nhưng phải ánh xạ ổn định với cùng business operation. Không tạo key mới cho mỗi lần retry.

### 5.2. Transactional outbox

Khi nghiệp vụ cần ghi database và phát message, transactional outbox giúp tránh khoảng trống giữa commit database và publish message:

1. Trong một transaction, ghi dữ liệu nghiệp vụ.
2. Trong cùng transaction, ghi một outbox event với event ID ổn định.
3. Commit.
4. Publisher đọc các outbox event chưa gửi và publish lên broker.
5. Sau khi broker xác nhận, publisher đánh dấu event đã gửi theo cơ chế có thể retry.
6. Consumer xử lý event theo cách idempotent.

Nếu transaction rollback, cả dữ liệu nghiệp vụ và outbox event đều không được commit. Nếu publisher gửi thành công nhưng crash trước khi đánh dấu đã gửi, event có thể được publish lại; consumer vẫn cần deduplication.

### 5.3. Compensation và Saga

Khi quy trình gồm nhiều hệ thống không cùng tham gia một transaction, có thể cần Saga. Mỗi bước có trạng thái riêng và một hành động bù trừ cho trường hợp bước sau thất bại.

Compensation là một thao tác nghiệp vụ mới, không phải rollback database. Nó cũng có thể thất bại hoặc cần retry. Mỗi bước và compensation nên có business ID, idempotency key và trạng thái lưu bền vững.

## 6. Idempotency cho message consumer

Message broker thường giao message theo at-least-once delivery. Consumer có thể nhận cùng message nhiều lần, ví dụ:

1. Consumer nhận message.
2. Xử lý và commit thay đổi database.
3. Process crash trước khi ack.
4. Broker giao lại message.

Nếu consumer không có idempotency, lần giao lại có thể áp dụng side effect lần thứ hai.

### 6.1. Message ID ổn định

Mỗi message nên có ID duy nhất được tạo ở producer và giữ nguyên qua các lần redelivery. Consumer dùng ID đó để xác định message đã được xử lý hay chưa.

Không dùng delivery tag hoặc receipt handle của broker làm business message ID nếu giá trị đó thay đổi theo lần giao. Cần phân biệt:

- **Message ID:** định danh một message cụ thể.
- **Business operation ID:** định danh ý định nghiệp vụ mà message đại diện.
- **Correlation ID:** liên kết các message hoặc request trong cùng một luồng.
- **Delivery attempt:** lần broker giao message; có thể thay đổi khi redelivery.

Một business operation đôi khi được biểu diễn bởi nhiều message khác nhau. Vì vậy, chỉ dedupe theo message ID chưa chắc ngăn được hai message khác ID cùng tạo một side effect nghiệp vụ. Cần chọn khóa chống trùng theo semantics của consumer.

### 6.2. Inbox hoặc bảng processed message

Consumer có thể lưu dấu message đã xử lý trong bảng inbox:

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    message_id    VARCHAR(200) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
~~~

Trong một transaction:

1. Thử insert message ID vào inbox.
2. Nếu đã tồn tại, đây là message đã xử lý; không lặp side effect và có thể ack.
3. Nếu insert mới thành công, thực hiện thay đổi nghiệp vụ.
4. Commit cả inbox record và thay đổi nghiệp vụ.
5. Sau commit, ack message.

Unique constraint ngăn hai consumer đồng thời xử lý cùng message ID như hai message mới. Nếu thay đổi nghiệp vụ và inbox record nằm trong cùng database transaction, chúng được commit hoặc rollback cùng nhau.

### 6.3. Vì sao phải ghi inbox cùng transaction?

Nếu consumer commit inbox trước rồi mới ghi nghiệp vụ, process có thể crash ở giữa. Message redelivery bị xem là đã xử lý dù side effect chưa xảy ra, dẫn đến mất công việc.

Nếu consumer ghi nghiệp vụ trước rồi mới commit inbox riêng, process có thể crash sau nghiệp vụ nhưng trước inbox. Message redelivery sẽ lặp side effect.

Vì vậy, khi cả hai nằm trong cùng database, hãy ghi dấu và thay đổi nghiệp vụ trong cùng transaction. Nếu side effect nằm ngoài database, cần thêm outbox hoặc idempotency ở hệ thống đích.

### 6.4. Ack sau commit

Thông thường, consumer nên ack sau khi transaction chứa thay đổi nghiệp vụ và inbox record commit thành công. Nếu ack trước commit rồi transaction rollback, broker sẽ không giao lại message và công việc có thể bị mất.

Nếu commit thành công nhưng ack thất bại, broker có thể giao lại. Inbox record giúp lần giao lại nhận ra message đã được xử lý.

## 7. Retry có kiểm soát

Retry giúp phục hồi lỗi tạm thời như timeout, mất kết nối ngắn hạn, rate limit hoặc dịch vụ chưa sẵn sàng. Retry không sửa được lỗi validation, quyền truy cập hoặc request sai định dạng.

### 7.1. Phân loại lỗi

| Loại lỗi | Ví dụ | Hành động thường phù hợp |
|---|---|---|
| Lỗi đầu vào/permanent | Payload không hợp lệ, thiếu trường bắt buộc | Không retry cho đến khi request được sửa |
| Lỗi quyền | 401 hoặc 403 | Xác thực/cấp quyền đúng; không retry mù |
| Xung đột nghiệp vụ | Trạng thái không cho phép chuyển tiếp | Đọc trạng thái và xử lý theo quy tắc |
| Lỗi tạm thời | 429, 503, timeout | Có thể retry theo backoff và giới hạn |
| Kết quả không xác định | Mất kết nối khi chờ phản hồi hoặc commit | Tra cứu bằng cùng key trước khi tạo thao tác mới |

Mã HTTP không phải lúc nào cũng đủ để phân loại. Cần xem error code và hợp đồng của dịch vụ. Ví dụ, 409 có thể là key đang xử lý hoặc xung đột nghiệp vụ; client phải hiểu response cụ thể.

### 7.2. Exponential backoff và jitter

Retry liên tục có thể làm dịch vụ đang quá tải càng quá tải. Exponential backoff tăng dần thời gian chờ; jitter thêm độ ngẫu nhiên để nhiều client không retry đồng loạt.

Ví dụ một chính sách khái niệm:

~~~text
delay = random(0, min(max_delay, base_delay * 2^attempt))
~~~

Chính sách thực tế cần có:

- Số lần retry tối đa.
- Thời gian chờ tối đa.
- Deadline tổng thể của request hoặc workflow.
- Tôn trọng Retry-After khi dịch vụ cung cấp.
- Danh sách lỗi được phép retry.
- Ghi nhận attempt và nguyên nhân retry.

### 7.3. Giữ nguyên key trong mọi lần retry

Retry cùng một ý định phải giữ nguyên idempotency key, business operation ID và payload có cùng ý nghĩa. Nếu tạo key mới cho mỗi attempt, server sẽ xem mỗi lần là một thao tác mới và cơ chế idempotency mất tác dụng.

Nếu người dùng sửa nội dung nghiệp vụ, đó có thể là ý định mới và cần key mới. Không thay đổi payload giữa các lần retry dưới cùng key; nếu cần thay đổi, hãy tạo yêu cầu mới theo hợp đồng API.

### 7.4. Tránh retry ở nhiều tầng không phối hợp

Client, API gateway, service và HTTP library có thể đều có retry riêng. Nếu mỗi tầng retry nhiều lần, số lần gọi downstream có thể tăng theo cấp số nhân. Cần xác định tầng chịu trách nhiệm retry, truyền cùng key xuyên suốt và đặt deadline tổng thể.

Không retry một thao tác không idempotent nếu không có key hoặc cơ chế bảo đảm tương đương. Với lỗi không xác định, tra cứu trạng thái trước khi quyết định gửi lại.

## 8. Thời hạn lưu key và dữ liệu deduplication

Idempotency record không thể luôn được lưu vô hạn trong mọi hệ thống. Nhưng xóa record quá sớm khiến một retry muộn bị xem là yêu cầu mới.

Thời hạn lưu nên dựa trên:

- Khoảng thời gian client được phép retry.
- Thời gian message có thể tồn tại hoặc được redeliver.
- Thời gian retry của broker và dead-letter workflow.
- Độ trễ của batch hoặc scheduler.
- Nghĩa vụ đối soát và lưu dấu nghiệp vụ.
- Chi phí lưu trữ và chính sách bảo mật.

Đối với thanh toán hoặc thao tác có hậu quả tài chính, có thể cần lưu business operation ID lâu hơn TTL của response cache. Không nên xóa dấu vết nghiệp vụ chỉ vì response idempotency hết hạn.

### 8.1. Hết hạn key

API cần công bố hoặc nội bộ hóa thời hạn key. Sau khi record hết hạn, cùng key có thể được xem là mới tùy chính sách. Điều này có thể gây side effect lặp nếu client retry quá muộn.

Đối với operation quan trọng, nên có ràng buộc nghiệp vụ bổ sung như order ID duy nhất, payment intent ID hoặc business uniqueness constraint để ngăn tạo giao dịch trùng kể cả khi idempotency record tạm thời đã bị dọn.

### 8.2. Dọn record an toàn

Tác vụ cleanup nên:

- Chỉ xóa record đã hết hạn theo chính sách.
- Không xóa request IN_PROGRESS còn lease hợp lệ.
- Có batch size và giới hạn tải database.
- Lưu metric số record đã xóa và record cũ bất thường.
- Giữ dấu vết audit cần thiết theo yêu cầu nghiệp vụ.

Không nên dùng TTL cleanup để thay thế trạng thái xử lý và reconciliation. Một record đang xử lý lâu có thể cần điều tra chứ không phải xóa.

## 9. Thiết kế test idempotency cho API

Test cần xác minh cả kết quả trả về và số lần side effect xảy ra. Chỉ kiểm tra hai response bằng nhau là chưa đủ nếu server vẫn tạo hai giao dịch nhưng tình cờ trả cùng một body.

### 9.1. Gửi cùng request hai lần

Kịch bản:

1. Gửi POST với key K và payload P.
2. Lưu response và ID tài nguyên.
3. Gửi lại cùng key K và payload P.
4. Xác minh response phát lại phù hợp hợp đồng.
5. Xác minh chỉ có một tài nguyên hoặc một giao dịch nghiệp vụ.

Ví dụ assertion khái niệm:

~~~java
var first = client.createPayment(key, request);
var second = client.createPayment(key, request);

assertEquals(first.statusCode(), second.statusCode());
assertEquals(first.body(), second.body());
assertEquals(1, paymentRepository.countByOrderId(request.orderId()));
verify(paymentGateway, times(1)).charge(any());
~~~

Ví dụ giả định API phát lại cùng response và gateway mock nằm trong test. Với API thực tế, cần xác minh cả database và hệ thống downstream hoặc sandbox phù hợp.

### 9.2. Cùng key nhưng payload khác

Gửi request đầu với key K và payload P1, sau đó gửi key K với payload P2. Xác minh server từ chối xung đột và không tạo side effect mới. Kiểm tra bản ghi đầu tiên vẫn giữ fingerprint và kết quả ban đầu.

### 9.3. Payload giống nhau nhưng key khác

Gửi hai request có payload giống nhau nhưng key K1 và K2. Nếu đó là hai ý định riêng biệt, hệ thống phải xử lý theo semantics cho phép hai operation. Test này giúp phát hiện implementation sai khi dedupe bằng hash payload và vô tình gộp hai lần mua hợp lệ.

### 9.4. Retry đồng thời

Khởi chạy nhiều request đồng thời với cùng key và cùng payload. Xác minh:

- Chỉ một request thực hiện side effect nghiệp vụ.
- Các request còn lại nhận response đã hoàn tất hoặc trạng thái đang xử lý theo hợp đồng.
- Không có bản ghi trùng.
- Không có hai worker cùng sở hữu key.
- Không xuất hiện lỗi unique constraint bị lộ ra ngoài như lỗi hệ thống không được xử lý.

Không chỉ test tuần tự. Race condition thường không xuất hiện nếu request thứ hai đến sau khi request đầu đã hoàn tất.

### 9.5. Timeout sau khi server đã xử lý

Mô phỏng trường hợp server đã commit nhưng client không nhận được response. Client retry cùng key. Xác minh server trả lại kết quả cũ và không lặp side effect.

Test này đặc biệt quan trọng với thao tác tạo đơn, thanh toán, đặt chỗ hoặc gửi lệnh không thể đảo ngược.

## 10. Thiết kế test idempotency cho message consumer

Test consumer cần mô phỏng redelivery và các điểm crash giữa xử lý, commit và ack.

### 10.1. Cùng message ID được giao lại

1. Publish message M với ID E-100.
2. Consumer xử lý và commit.
3. Giao lại đúng message ID E-100.
4. Xác minh consumer nhận ra message đã xử lý.
5. Xác minh side effect chỉ xảy ra một lần.

Nếu consumer có inbox table, kiểm tra chỉ có một record cho cặp consumer_name và message_id, và thay đổi nghiệp vụ chỉ được áp dụng một lần.

### 10.2. Crash sau commit nhưng trước ack

Đây là cửa sổ lỗi quan trọng:

1. Consumer ghi inbox và thay đổi nghiệp vụ trong transaction.
2. Transaction commit.
3. Consumer crash trước ack.
4. Broker redeliver message.
5. Consumer đọc inbox thấy message đã xử lý và ack mà không lặp side effect.

Test cần chứng minh trạng thái database sau redelivery vẫn chỉ có một hiệu ứng.

### 10.3. Crash trước commit

Nếu consumer crash trước commit, inbox record và thay đổi nghiệp vụ trong cùng transaction phải cùng rollback. Khi broker redeliver, consumer có thể xử lý lại message.

Test cần xác minh không tồn tại trường hợp inbox đã được commit nhưng business update chưa được commit.

### 10.4. Hai message khác ID nhưng cùng business operation

Có thể producer vô tình phát cùng một lệnh nghiệp vụ với hai message ID khác nhau. Nếu hai message cùng đại diện cho một operation, dedupe theo message ID sẽ không ngăn được side effect trùng.

Test cần xác minh business operation ID hoặc khóa duy nhất ở domain cũng ngăn tạo hiệu ứng trùng. Không được gộp hai message khác ID nếu chúng thực sự đại diện cho hai ý định hợp lệ.

## 11. Test các trạng thái và tình huống biên

Một bộ test đầy đủ nên bao phủ:

| Tình huống | Kết quả cần xác minh |
|---|---|
| Key mới | Tạo record và thực hiện nghiệp vụ đúng một lần |
| Cùng key, cùng payload, đã hoàn tất | Phát lại kết quả, không lặp side effect |
| Cùng key, payload khác | Từ chối xung đột, giữ nguyên kết quả cũ |
| Cùng key đang xử lý | Trả trạng thái/chờ theo hợp đồng, không xử lý song song lần hai |
| Hai request cùng key đồng thời | Chỉ một bên claim và thực hiện side effect |
| Transaction rollback | Không giữ record hoàn tất hoặc dữ liệu nghiệp vụ dở dang |
| Crash sau commit trước response | Retry nhận lại kết quả đã lưu |
| Crash sau commit trước ack | Redelivery không lặp side effect |
| Message ID đã xử lý | Consumer bỏ qua hiệu ứng lặp và ack đúng lúc |
| Message ID khác nhưng cùng business ID | Domain constraint ngăn thao tác trùng nếu cùng ý định |
| Key hết hạn | Hành vi đúng chính sách TTL và business uniqueness |
| Downstream timeout | Tra cứu hoặc retry cùng key, không tạo giao dịch mới |
| Outbox publish lặp | Consumer vẫn xử lý idempotent |
| Retry vượt giới hạn | Chuyển sang trạng thái lỗi hoặc DLQ có thể truy vết |

Test nên dùng database hoặc broker phù hợp khi cần xác minh semantics concurrency, unique constraint, transaction và redelivery. Mock đơn thuần có thể kiểm tra logic gọi hàm nhưng không chứng minh được cơ chế đồng bộ hóa ở hạ tầng thật.

## 12. Quan sát và vận hành idempotency

Idempotency cần được quan sát trong môi trường thật để phát hiện key bị dùng sai, record IN_PROGRESS tồn đọng hoặc retry tăng đột biến.

Một số metric hữu ích:

- Số request mới và số request được phát lại.
- Số lần cùng key nhưng payload fingerprint khác.
- Số request gặp key đang xử lý.
- Số record IN_PROGRESS vượt thời hạn dự kiến.
- Tỷ lệ message redelivery và duplicate được loại bỏ.
- Số lần retry theo loại lỗi và attempt.
- Số event vào dead-letter queue.
- Thời gian xử lý từ lần đầu đến khi hoàn tất.
- Số compensation hoặc reconciliation đang chờ.

Log nên liên kết request ID, idempotency key đã rút gọn, business operation ID, message ID, trace ID và resource ID. Không ghi token, credential hoặc payload nhạy cảm không cần thiết.

Khi có cảnh báo, nhóm cần phân biệt:

- Duplicate bình thường do retry hoặc redelivery.
- Client tạo key mới cho cùng ý định.
- Key bị tái sử dụng với payload khác.
- Worker chết khiến trạng thái IN_PROGRESS tồn tại.
- Downstream đã xử lý nhưng caller chưa nhận được kết quả.
- Consumer ack sai thời điểm hoặc transaction không bao phủ inbox.

## 13. Những sai lầm thường gặp

- **Tạo key mới cho mỗi lần retry:** server coi retry là operation mới.
- **Hash payload làm key duy nhất:** hai ý định hợp lệ có payload giống nhau bị gộp.
- **Chỉ kiểm tra key rồi mới insert:** hai request đồng thời có thể cùng vượt qua bước kiểm tra.
- **Không có unique constraint:** nhiều instance có thể claim cùng key.
- **Lưu idempotency record và business effect ở hai transaction không phối hợp:** có thể mất kết quả hoặc lặp side effect.
- **Ghi inbox trước business update rồi commit riêng:** crash giữa hai bước làm mất message.
- **Ack trước commit:** transaction rollback nhưng broker không giao lại.
- **Dùng message delivery tag làm message ID:** redelivery có thể mang định danh khác.
- **Chỉ dedupe theo message ID:** hai message khác ID nhưng cùng business intent vẫn tạo side effect trùng.
- **Xóa key quá sớm:** retry muộn bị xem là operation mới.
- **Để IN_PROGRESS vô hạn:** request mới không biết nên chờ, retry hay tiếp quản.
- **Retry lỗi permanent:** tăng tải và tạo log nhiễu mà không thể phục hồi.
- **Retry ở nhiều tầng không phối hợp:** khuếch đại số lần gọi.
- **Cho rằng broker cung cấp exactly-once cho mọi side effect:** database hoặc API bên ngoài vẫn có thể bị gọi lặp.
- **Chỉ kiểm tra response, không kiểm tra side effect:** hai request có thể trả giống nhau nhưng đã tạo hai giao dịch.

## Checklist kiểm tra idempotency

- [ ] Một ý định nghiệp vụ có một key ổn định qua mọi lần retry.
- [ ] Ý định mới được cấp key mới dù payload có thể giống ý định trước.
- [ ] Key có phạm vi caller/tenant và operation rõ ràng.
- [ ] Server xác thực và kiểm tra quyền trước khi phát lại kết quả.
- [ ] Request fingerprint phản ánh đúng nội dung nghiệp vụ đã chuẩn hóa.
- [ ] Cùng key nhưng payload khác bị từ chối.
- [ ] Unique constraint hoặc cơ chế atomic claim ngăn race condition.
- [ ] Trạng thái IN_PROGRESS có lease hoặc quy trình phục hồi.
- [ ] Business write và idempotency result dùng cùng transaction khi cùng database.
- [ ] Side effect bên ngoài có downstream key, outbox hoặc compensation phù hợp.
- [ ] Consumer dùng message ID ổn định và inbox/deduplication bền vững.
- [ ] Inbox record và business update được commit nguyên tử khi có thể.
- [ ] Message chỉ được ack sau khi xử lý bền vững.
- [ ] Retry có phân loại lỗi, backoff, jitter, deadline và giới hạn.
- [ ] TTL đủ dài so với cửa sổ retry/redelivery.
- [ ] Test tuần tự, đồng thời, crash trước/sau commit và redelivery.
- [ ] Test kiểm tra số side effect thực tế, không chỉ so sánh response.
- [ ] Metric và log cho phép truy vết request, message và business operation.

## Kết luận

Idempotency bảo đảm việc gửi lại cùng một ý định không nhân đôi hiệu ứng nghiệp vụ trong phạm vi được thiết kế. Với API, key ổn định, fingerprint, unique constraint và kết quả được lưu giúp server xử lý retry an toàn. Với message, inbox record cần được commit cùng thay đổi nghiệp vụ và ack chỉ nên diễn ra sau khi xử lý bền vững. Side effect ngoài database cần idempotency ở downstream, outbox hoặc compensation. Test phải bao phủ retry tuần tự, đồng thời, timeout, crash và redelivery; đồng thời xác minh số hiệu ứng thực tế để chứng minh hệ thống an toàn khi request hoặc message được gửi lại.
