# Kiểm soát tác dụng phụ, tính lũy đẳng và cập nhật có điều kiện

## 1. Mục tiêu: API phải an toàn khi có lỗi và yêu cầu lặp

Trong **Data Oriented Programming (DOP)**, dữ liệu và hợp đồng được biểu diễn tường minh, còn phép xử lý được tách khỏi nơi đọc/ghi trạng thái. Khi đưa logic đó ra một API, ta phải đối mặt với mạng không ổn định, timeout, client gửi lại yêu cầu, nhiều người cùng cập nhật và tiến trình có thể dừng giữa chừng.

Một thao tác có thể đã được máy chủ thực hiện thành công nhưng phản hồi bị mất trên đường truyền. Client chỉ thấy timeout nên không biết thao tác đã xảy ra hay chưa. Nếu gửi lại yêu cầu tạo đơn hàng, hệ thống có thể tạo hai đơn. Nếu hai người cùng sửa một bản ghi, người ghi sau có thể vô tình xóa thay đổi của người ghi trước.

Bài học này tập trung vào ba kỹ thuật phối hợp với nhau:

1. **Kiểm soát tác dụng phụ (side effects):** xác định rõ API hoặc thành phần nào được phép đọc, ghi, gửi thông điệp hay gọi hệ thống bên ngoài.
2. **Tính lũy đẳng (idempotency):** cùng một ý định được gửi lại không làm tác dụng nghiệp vụ xảy ra thêm lần nữa.
3. **Cập nhật có điều kiện (conditional updates):** chỉ ghi khi trạng thái hiện tại vẫn thỏa điều kiện mà người gọi đã quan sát.

Sau bài này, bạn có thể thiết kế API dữ liệu có đầu vào/đầu ra rõ, phân biệt retry với thao tác mới, sử dụng idempotency key, version/ETag, compare-and-swap và transaction để bảo vệ dữ liệu khi nhiều yêu cầu cạnh tranh.

## 2. Tác dụng phụ là gì và nên đặt ở đâu?

Một phép tính thuần nhận dữ liệu và trả kết quả mà không thay đổi thế giới bên ngoài. Tác dụng phụ là mọi hành động có ảnh hưởng bên ngoài giá trị trả về của phép tính, chẳng hạn:

- Đọc hoặc ghi database, file hay cache.
- Gửi email, thông báo, webhook hoặc message vào queue.
- Gọi API thanh toán, kho hàng hay dịch vụ khác.
- Đọc đồng hồ hệ thống, số ngẫu nhiên hoặc cấu hình môi trường.
- Sửa trạng thái được chia sẻ với thành phần khác.

Không thể xây dựng ứng dụng thực tế mà không có tác dụng phụ. Mục tiêu là **làm cho chúng có vị trí, hợp đồng và thứ tự thực thi rõ ràng**.

~~~text
HTTP request / message
          |
          v
  Parse + validate dữ liệu
          |
          v
  Quy tắc nghiệp vụ thuần
  (đầu vào -> quyết định)
          |
          v
  Ranh giới tác dụng phụ
  - transaction
  - conditional write
  - gửi sự kiện
          |
          v
  Kết quả / phản hồi API
~~~

Ví dụ, hàm tính tổng tiền đơn hàng không cần tự kết nối database. Ứng dụng đọc các dòng hàng và chính sách giá, xác thực chúng, truyền vào hàm tính toán, rồi lưu kết quả trong một ranh giới ghi được kiểm soát. Nhờ vậy, có thể kiểm thử quy tắc giá mà không cần giả lập mạng hoặc database.

### 2.1. Tách quyết định khỏi hành động

~~~typescript
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceCents: number;
}>;

type OrderDraft = Readonly<{
  orderId: string;
  lines: readonly OrderLine[];
}>;

type PriceDecision =
  | Readonly<{ ok: true; totalCents: number }>
  | Readonly<{ ok: false; reason: "INVALID_LINE" | "TOTAL_OVERFLOW" }>;

function calculateTotal(order: OrderDraft): PriceDecision {
  let total = 0;
  for (const line of order.lines) {
    if (
      !Number.isSafeInteger(line.quantity) ||
      line.quantity <= 0 ||
      !Number.isSafeInteger(line.unitPriceCents) ||
      line.unitPriceCents < 0
    ) {
      return { ok: false, reason: "INVALID_LINE" };
    }
    total += line.quantity * line.unitPriceCents;
    if (!Number.isSafeInteger(total)) {
      return { ok: false, reason: "TOTAL_OVERFLOW" };
    }
  }
  return { ok: true, totalCents: total };
}
~~~

Hàm trên chỉ quyết định tổng tiền từ dữ liệu được truyền vào. Một hàm điều phối khác có thể đọc đơn hàng, gọi phép tính và lưu kết quả. Nếu việc lưu cần kiểm tra phiên bản, điều kiện đó phải được thực thi nguyên tử ở tầng lưu trữ.

### 2.2. Không giấu tác dụng phụ trong tên hàm

Một hàm tên `getOrderTotal()` nhưng bên trong tự đọc database, gọi dịch vụ tỷ giá và ghi cache có nhiều trách nhiệm hơn tên gọi thể hiện. Người gọi khó dự đoán độ trễ, lỗi, số lần I/O và thứ tự thực hiện.

Hãy làm rõ ranh giới qua tên và chữ ký, chẳng hạn `loadOrder()`, `calculateTotal(order, rates)` và `saveQuoteIfVersionMatches(...)`. Tên không thay thế hợp đồng, nhưng giúp người đọc nhận ra nơi có I/O và nơi chỉ tính toán.

## 3. Retry là điều bình thường trong hệ thống phân tán

Một request HTTP đi qua nhiều bước: client gửi, proxy chuyển tiếp, server xử lý, database commit, server trả phản hồi và client nhận được. Timeout có thể xảy ra ở bất kỳ bước nào.

~~~text
Client                 API                 Database
  |                      |                     |
  |------ request ------>|                     |
  |                      |------ write ------->|
  |                      |<------ commit -------|
  |       timeout        |                     |
  X                      |                     |
  |                      |                     |
  |------ retry -------->|                     |
  |                      |                     |
~~~

Client không thể suy ra rằng “timeout nghĩa là server chưa làm gì”. Có ít nhất ba tình huống:

1. Request chưa tới server.
2. Server đã nhận nhưng chưa commit.
3. Server đã commit, nhưng phản hồi bị mất hoặc đến quá muộn.

Nếu client gửi lại, hệ thống phải biết đó là **cùng một ý định cần tiếp tục** hay một **thao tác mới**. Đây là lý do idempotency quan trọng.

## 4. Tính lũy đẳng: định nghĩa và phạm vi

Một phép toán được gọi là lũy đẳng nếu áp dụng cùng một thao tác nhiều lần có hiệu ứng tương đương áp dụng một lần. Với trạng thái s và thao tác f:

\[
f(f(s)) = f(s)
\]

Ví dụ:

- Đặt trạng thái đơn hàng thành `cancelled` có thể là lũy đẳng: gọi lại không hủy thêm lần nữa.
- Đặt cấu hình thông báo thành `enabled = true` có thể là lũy đẳng.
- Tăng số lượng tồn kho thêm 1 không lũy đẳng: gọi hai lần làm tăng 2.
- Tạo một đơn hàng mới thường không lũy đẳng nếu mỗi lần gọi đều tạo ID mới.

**Lũy đẳng nói về hiệu ứng nghiệp vụ**, không bắt buộc phản hồi HTTP phải giống hệt từng byte. Ví dụ, lần đầu hủy đơn trả `200`, lần sau có thể trả `200` hoặc `already_cancelled`; điều quan trọng là trạng thái không bị thay đổi thêm và hợp đồng phản hồi được định nghĩa rõ.

### 4.1. Phân biệt HTTP method với tính lũy đẳng của nghiệp vụ

| Phương thức / thao tác | Ngữ nghĩa thường gặp | Lưu ý |
|---|---|---|
| GET | Đọc tài nguyên; không nên tạo tác dụng phụ nghiệp vụ | Logging/metrics nội bộ vẫn có thể thay đổi |
| PUT | Đặt trạng thái tài nguyên về biểu diễn được cung cấp | Thường lũy đẳng nếu là thay thế trạng thái có cùng ý nghĩa |
| DELETE | Xóa hoặc đánh dấu không còn tài nguyên | Gọi lại không nên xóa thêm tài nguyên khác; phản hồi có thể khác |
| POST | Thực hiện hành động hoặc tạo tài nguyên | Không mặc định lũy đẳng; có thể thiết kế với idempotency key |
| PATCH | Thay đổi một phần tài nguyên | Có thể lũy đẳng hoặc không tùy phép cập nhật |

Ví dụ, `PATCH /inventory/sku-1` với payload `{"available": 20}` có thể lũy đẳng nếu nó đặt giá trị thành 20. Payload `{"increment": 1}` không lũy đẳng nếu mỗi lần nhận đều tăng thêm một.

Không nên chỉ dựa vào tên method để quyết định có thể retry hay không. Cần đọc hợp đồng của thao tác, các tác dụng phụ liên quan và cách server nhận diện request lặp.

### 4.2. Lũy đẳng không đồng nghĩa với “chạy đúng một lần”

Client có thể gửi nhiều lần; server có thể nhận nhiều lần; queue có thể giao lại thông điệp. Hệ thống thường hướng đến **at-least-once delivery** kết hợp xử lý lũy đẳng/deduplication, thay vì giả định mạng bảo đảm đúng một lần.

“Exactly once” trên toàn bộ chuỗi client → API → database → message broker → dịch vụ ngoài là cam kết rất khó. Một transaction có thể bảo vệ một ranh giới lưu trữ, nhưng không tự tạo giao dịch nguyên tử xuyên mọi hệ thống. Hãy định nghĩa rõ phạm vi bảo đảm: một request key trong một API, một message ID trong một consumer, hay một giao dịch ở database.

## 5. Idempotency key cho thao tác tạo tài nguyên

Với thao tác tạo đơn hàng, client tạo một **idempotency key** duy nhất cho một ý định nghiệp vụ và gửi lại cùng key khi retry.

~~~http
POST /orders
Idempotency-Key: 7f3c9d2e-example
Content-Type: application/json

{
  "cartId": "cart-42",
  "shippingAddressId": "address-8"
}
~~~

Server lưu key cùng thông tin đủ để xác định request đã xử lý. Khi cùng key được gửi lại:

- Nếu request trước đã hoàn tất, trả lại kết quả đã ghi nhận theo hợp đồng.
- Nếu request đang xử lý, chờ, trả trạng thái đang xử lý hoặc cung cấp cách tra cứu.
- Nếu cùng key nhưng payload khác, từ chối vì key đang bị tái sử dụng cho ý định khác.

### 5.1. Idempotency record cần lưu gì?

Một bản ghi có thể chứa:

| Trường | Mục đích |
|---|---|
| `scope` | Phạm vi key, ví dụ tenant, người gọi và loại thao tác |
| `key` | Giá trị idempotency key từ client |
| `request_hash` | Dấu vân tay payload đã chuẩn hóa để phát hiện key bị dùng với nội dung khác |
| `status` | `processing`, `completed` hoặc trạng thái lỗi có thể retry theo chính sách |
| `resource_id` | ID đơn hàng/giao dịch đã tạo |
| `response_snapshot` | Kết quả cần trả lại khi retry, nếu hợp đồng yêu cầu |
| `created_at` / `expires_at` | Thời gian tạo và chính sách lưu key |

Phạm vi key phải đủ hẹp để hai người dùng không vô tình dùng chung key, nhưng ổn định qua các lần retry. Thực tế thường dùng khóa ghép như `(tenantId, clientId, operation, idempotencyKey)`. Không dùng key như cơ chế xác thực hoặc phân quyền.

### 5.2. Hash request phải có quy tắc chuẩn hóa

Không nên hash trực tiếp JSON thô nếu thứ tự thuộc tính, cách biểu diễn số hoặc các trường không liên quan có thể thay đổi. Hãy định nghĩa **payload chuẩn hóa** trước: những trường nào tạo nên ý định nghiệp vụ, giá trị mặc định được áp dụng ra sao, đơn vị và kiểu dữ liệu đã được xác thực thế nào.

Ví dụ, hai payload có thứ tự key khác nhau nhưng cùng giá trị nghiệp vụ nên được coi là cùng request. Ngược lại, đổi `shippingAddressId` là thay đổi ý định và phải tạo key mới.

Không đưa thông tin bí mật hoặc dữ liệu thẻ thanh toán nguyên văn vào log để phục vụ debug hash. Nếu cần lưu payload phục vụ replay, phải có chính sách bảo vệ dữ liệu và thời hạn lưu.

## 6. Xử lý idempotency an toàn trong database

Một cách triển khai phổ biến là lưu idempotency record và tài nguyên được tạo trong **cùng transaction**. Ví dụ minh họa với SQL:

~~~sql
CREATE TABLE idempotency_record (
  tenant_id VARCHAR(100) NOT NULL,
  operation VARCHAR(100) NOT NULL,
  idempotency_key VARCHAR(200) NOT NULL,
  request_hash VARCHAR(128) NOT NULL,
  status VARCHAR(20) NOT NULL,
  resource_id VARCHAR(100),
  response_json TEXT,
  created_at TIMESTAMP WITH TIME ZONE NOT NULL,
  expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
  PRIMARY KEY (tenant_id, operation, idempotency_key)
);
~~~

Luồng khái niệm:

~~~text
BEGIN TRANSACTION
  |
  v
Thử tạo idempotency record cho key
  |
  +-- key đã tồn tại?
  |      |
  |      +-- hash khác -> từ chối KEY_REUSED
  |      |
  |      +-- đã completed -> trả kết quả đã lưu
  |      |
  |      '-- đang xử lý -> xử lý theo chính sách chờ/trạng thái
  |
  '-- key mới
         |
         v
     Kiểm tra điều kiện nghiệp vụ
         |
         v
     Tạo đơn hàng
         |
         v
     Lưu resource_id + response + completed
         |
         v
     COMMIT
~~~

Trong triển khai thật, “thử tạo” cần dựa vào unique constraint và cách xử lý xung đột của database. Không được làm theo kiểu SELECT thấy chưa có rồi INSERT mà không có ràng buộc nguyên tử: hai request đồng thời có thể cùng vượt qua bước đọc.

Nếu idempotency record và đơn hàng nằm trong cùng database, transaction giúp chúng cùng commit hoặc cùng rollback. Nếu server dừng trước commit, cả hai thay đổi không tồn tại; retry có thể xử lý lại. Nếu commit thành công nhưng phản hồi bị mất, retry thấy record đã hoàn tất và trả lại kết quả.

### 6.1. Xử lý key đang được dùng đồng thời

Hai request cùng key có thể đến gần như cùng lúc. Unique constraint xác định chỉ một request thắng quyền tạo record. Request còn lại cần đọc trạng thái đã commit hoặc chờ transaction đầu hoàn tất, rồi:

- Trả response đã lưu nếu request đầu hoàn tất.
- Trả mã trạng thái “đang xử lý” có hướng dẫn retry nếu xử lý chưa kết thúc.
- Từ chối nếu hash payload không khớp.

Chi tiết khóa hàng, mức isolation và hành vi khi conflict khác nhau theo database. Hãy chọn một chiến lược đã được kiểm chứng trên hệ quản trị đang dùng; không dựa vào giả định rằng hai request sẽ luôn được chạy tuần tự.

### 6.2. Lỗi nào nên lưu lại?

Không phải mọi lỗi đều có cùng chính sách:

- **Lỗi validation trước khi nhận thao tác:** có thể không tạo idempotency record, hoặc lưu kết quả lỗi theo hợp đồng.
- **Lỗi nghiệp vụ chắc chắn không thể thành công với cùng dữ liệu:** có thể lưu kết quả từ chối để retry cùng key trả nhất quán.
- **Lỗi tạm thời trước commit:** transaction rollback; retry có thể thử lại.
- **Lỗi sau khi một hệ thống ngoài đã thực hiện tác dụng phụ:** không được giả định rollback database sẽ hoàn tác hệ thống ngoài; cần cơ chế đối soát hoặc idempotency phía nhà cung cấp.

Chính sách này phải rõ ràng để cùng key không lúc thì trả kết quả cũ, lúc lại thực hiện thao tác mới ngoài dự kiến.

## 7. Tác dụng phụ bên ngoài và transactional outbox

Giả sử tạo đơn hàng thành công rồi gửi thông báo sang message broker. Nếu ghi database thành công nhưng gửi message thất bại, đơn tồn tại mà các dịch vụ khác không biết. Nếu gửi message trước rồi transaction database rollback, consumer có thể nhận sự kiện về đơn hàng không tồn tại.

Một giải pháp thường dùng là **transactional outbox**:

~~~text
Một transaction database:
  - tạo Order
  - tạo OutboxEvent
  - hoàn tất IdempotencyRecord
            |
            v
          COMMIT
            |
            v
Worker đọc Outbox chưa gửi
            |
            v
Publish message có eventId ổn định
            |
            v
Đánh dấu Outbox đã gửi
~~~

Ví dụ bảng outbox:

~~~sql
CREATE TABLE outbox_event (
  event_id VARCHAR(100) PRIMARY KEY,
  aggregate_id VARCHAR(100) NOT NULL,
  event_type VARCHAR(100) NOT NULL,
  payload_json TEXT NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE NOT NULL,
  published_at TIMESTAMP WITH TIME ZONE
);
~~~

Worker có thể publish thành công rồi dừng trước khi đánh dấu `published_at`. Lần sau nó có thể publish lại cùng event. Vì vậy, **consumer cũng cần xử lý lũy đẳng**, thường bằng bảng inbox/dedup theo `event_id` và cập nhật trạng thái consumer trong cùng transaction với tác dụng phụ nội bộ.

Outbox bảo đảm sự kiện được ghi cùng thay đổi nghiệp vụ trong một transaction database; nó không tự đảm bảo broker chỉ nhận một message. Consumer idempotent giúp xử lý giao nhận lặp mà không nhân đôi tác dụng nghiệp vụ.

### Không gọi dịch vụ ngoài giữa transaction dài

Gọi API thanh toán trong khi giữ transaction database mở có thể làm khóa bị giữ lâu, tăng timeout và gây khó khăn khi rollback. Một hướng khác:

1. Ghi yêu cầu thanh toán ở trạng thái chờ cùng outbox.
2. Worker gọi nhà cung cấp bằng idempotency key ổn định.
3. Nhận kết quả và cập nhật trạng thái bằng conditional update.
4. Nếu callback hoặc message được giao lại, xử lý theo payment ID/event ID đã biết.

Đây là workflow nhiều bước, có trạng thái trung gian. Cần định nghĩa timeout, retry, đối soát và hành động bù trừ nếu nghiệp vụ không thể hoàn tất.

## 8. Cập nhật có điều kiện: chỉ ghi khi trạng thái vẫn đúng

Giả sử một tài liệu có trường `version`. Client đọc phiên bản 7, chỉnh sửa và gửi lại yêu cầu cập nhật với kỳ vọng phiên bản vẫn là 7.

~~~json
{
  "documentId": "doc-42",
  "expectedVersion": 7,
  "title": "Hợp đồng dữ liệu"
}
~~~

Server chỉ cập nhật nếu bản ghi hiện tại có `version = 7`; nếu người khác đã ghi phiên bản 8, yêu cầu bị từ chối để tránh ghi đè thay đổi mới.

### 8.1. Compare-and-swap bằng SQL

~~~sql
UPDATE course
SET title = :new_title,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE course_id = :course_id
  AND version = :expected_version;
~~~

Sau câu lệnh, ứng dụng kiểm tra số hàng được cập nhật:

- `1 row`: điều kiện phiên bản đúng và cập nhật thành công.
- `0 rows`: bản ghi không tồn tại hoặc phiên bản đã thay đổi; có thể cần phân biệt hai trường hợp bằng một bước đọc phù hợp.

Việc so sánh và ghi diễn ra trong **một câu lệnh nguyên tử**. Đừng thực hiện SELECT version rồi UPDATE không điều kiện, vì một request khác có thể thay đổi bản ghi giữa hai câu lệnh.

### 8.2. Cập nhật dựa trên điều kiện nghiệp vụ

Conditional update không chỉ dùng version. Ví dụ giữ một chỗ cuối cùng:

~~~sql
UPDATE session
SET registered_seats = registered_seats + 1
WHERE session_id = :session_id
  AND registered_seats < capacity;
~~~

Chỉ request còn thỏa điều kiện sức chứa mới cập nhật được. Đây là cách bảo vệ bất biến tại nơi ghi, tránh hai request cùng đọc còn chỗ rồi cùng đăng ký vượt sức chứa.

Với chuyển trạng thái, cũng có thể dùng điều kiện:

~~~sql
UPDATE order_record
SET status = 'cancelled',
    version = version + 1
WHERE order_id = :order_id
  AND status = 'pending'
  AND version = :expected_version;
~~~

Chỉ đơn đang chờ và đúng phiên bản mới được hủy theo phép chuyển này. Nếu đơn đã thanh toán, điều kiện không còn đúng; hệ thống cần trả kết quả xung đột hoặc áp dụng quy trình hoàn tiền riêng.

## 9. ETag và điều kiện HTTP

API có thể công khai phiên bản tài nguyên qua **ETag**:

~~~http
GET /courses/course-42

HTTP/1.1 200 OK
ETag: "course-42-v7"
Content-Type: application/json
~~~

Client gửi lại ETag đã đọc khi cập nhật:

~~~http
PUT /courses/course-42
If-Match: "course-42-v7"
Content-Type: application/json

{
  "title": "Hợp đồng dữ liệu"
}
~~~

Server chỉ chấp nhận nếu representation hiện tại vẫn khớp validator trong If-Match. Nếu không, trả `412 Precondition Failed`. Nếu điều kiện hợp lệ nhưng chuyển trạng thái vi phạm quy tắc nghiệp vụ, có thể trả `409 Conflict` với mã lỗi miền phù hợp.

Phân biệt:

- **412 Precondition Failed:** điều kiện HTTP do client gửi (ví dụ If-Match) không còn đúng.
- **409 Conflict:** thao tác xung đột với trạng thái hiện tại hoặc quy tắc nghiệp vụ, theo hợp đồng API.
- **404 Not Found:** tài nguyên không tồn tại hoặc không được công khai trong phạm vi người gọi.

Không phải mọi API đều cần ETag; một trường version trong payload cũng có thể được dùng. ETag có lợi khi muốn tận dụng cơ chế conditional request HTTP và không buộc client biết cấu trúc lưu trữ nội bộ.

### 9.1. ETag phải đại diện đúng phiên bản

Nếu ETag chỉ dựa vào một trường nhưng các dữ liệu liên quan khác có thể thay đổi mà không đổi ETag, server có thể chấp nhận cập nhật dựa trên một snapshot cũ. ETag cần phản ánh **representation hoặc trạng thái cần bảo vệ**. Với dữ liệu ghép từ nhiều nguồn, phải định nghĩa rõ phạm vi phiên bản và cách cập nhật nó.

Không được xem ETag là bí mật hay token phân quyền. Người dùng vẫn phải qua xác thực và kiểm tra quyền truy cập.

## 10. Phân biệt lỗi, xung đột và retry

Client không nên retry mọi lỗi như nhau. Một bảng chính sách cơ bản:

| Tình huống | Ví dụ phản hồi | Hành động thường phù hợp |
|---|---|---|
| Lỗi cú pháp/validation | `400` hoặc `422` | Sửa payload; không retry y nguyên |
| Chưa xác thực/không đủ quyền | `401` / `403` | Xử lý đăng nhập hoặc quyền; không retry liên tục |
| Tài nguyên không tồn tại | `404` | Kiểm tra ID hoặc trạng thái; không retry mù |
| Điều kiện phiên bản không khớp | `412` | Tải lại dữ liệu, merge hoặc yêu cầu người dùng giải quyết |
| Xung đột nghiệp vụ | `409` | Đọc trạng thái hiện tại và đưa ra quyết định mới |
| Giới hạn tốc độ | `429` | Tôn trọng Retry-After nếu có |
| Lỗi tạm thời máy chủ | `502`, `503`, `504` | Retry có giới hạn nếu thao tác an toàn |
| Timeout không rõ kết quả | Không có phản hồi | Dùng cùng idempotency key hoặc tra cứu trạng thái trước khi tạo ý định mới |

### Backoff và giới hạn retry

Retry liên tục ngay lập tức có thể làm hệ thống đang lỗi quá tải hơn. Thông thường:

- Dùng exponential backoff: thời gian chờ tăng theo số lần thử.
- Thêm jitter ngẫu nhiên để nhiều client không retry đồng loạt.
- Đặt giới hạn số lần thử, tổng thời gian và ngân sách retry.
- Tôn trọng Retry-After nếu server cung cấp.
- Không retry lỗi validation, quyền hoặc conflict như thể đó là lỗi mạng.
- Với thao tác không lũy đẳng, chỉ retry khi có idempotency key hoặc một cơ chế bảo vệ tương đương.

Thời gian chờ, số lần thử và mã lỗi cần được điều chỉnh theo SLO và khả năng hệ thống; không có một bộ số cố định phù hợp cho mọi API.

## 11. Ví dụ điều phối API: tạo yêu cầu giữ chỗ

Giả sử một phiên học có giới hạn số chỗ. API nhận yêu cầu giữ chỗ với idempotency key. Một hợp đồng có thể định nghĩa:

- Một key trong cùng tenant và thao tác chỉ đại diện cho một ý định.
- Cùng key và cùng payload trả lại kết quả đã xử lý.
- Cùng key nhưng payload khác bị từ chối.
- Chỉ giữ chỗ khi còn sức chứa.
- Tạo reservation và tăng số chỗ đã giữ phải cùng commit.
- Gửi thông báo qua outbox sau commit.

Luồng điều phối khái niệm:

~~~typescript
type ReserveRequest = Readonly<{
  sessionId: string;
  learnerId: string;
}>;

type ReserveResult =
  | Readonly<{ ok: true; reservationId: string }>
  | Readonly<{
      ok: false;
      reason: "SESSION_FULL" | "SESSION_NOT_FOUND" | "ALREADY_RESERVED";
    }>;

interface ReservationStore {
  reserveOnce(
    scope: string,
    idempotencyKey: string,
    requestHash: string,
    request: ReserveRequest
  ): Promise<ReserveResult>;
}

async function reserveSeat(
  input: unknown,
  idempotencyKey: string,
  store: ReservationStore
): Promise<ReserveResult> {
  const request = validateReserveRequest(input);
  if (!request.ok) {
    throw new Error("INVALID_REQUEST");
  }

  if (idempotencyKey.trim() === "") {
    throw new Error("IDEMPOTENCY_KEY_REQUIRED");
  }

  const requestHash = hashCanonicalRequest(request.data);
  return store.reserveOnce(
    "tenant-42:reserve-seat",
    idempotencyKey,
    requestHash,
    request.data
  );
}
~~~

`validateReserveRequest` và `hashCanonicalRequest` là các hàm minh họa cho bước xác thực và chuẩn hóa; chưa định nghĩa chi tiết trong ví dụ. Phần quyết định quan trọng nằm trong `store.reserveOnce`: implementation phải dùng transaction, unique key, conditional update sức chứa và outbox. Nếu chỉ kiểm tra số chỗ ở TypeScript rồi ghi sau đó, hai request đồng thời vẫn có thể vượt giới hạn.

Chữ ký interface làm lộ tác dụng phụ: đây là lời gọi bất đồng bộ tới store. Phần kiểm tra payload có thể là hàm thuần; phần lưu là ranh giới cần bảo vệ.

## 12. Kiểm thử tính lũy đẳng và cập nhật có điều kiện

Một bộ kiểm thử có giá trị cần mô phỏng cả retry và cạnh tranh:

### 12.1. Cùng key, cùng payload

1. Gửi request tạo reservation với key K.
2. Gửi lại request y hệt với key K.
3. Xác nhận chỉ có một reservation được tạo.
4. Hai lần gọi trả cùng reservation ID hoặc kết quả tương đương theo hợp đồng.

### 12.2. Cùng key, payload khác

1. Gửi request với key K và sessionId A.
2. Gửi lại key K nhưng sessionId B.
3. Xác nhận server trả lỗi key đã được dùng với payload khác.
4. Không tạo reservation thứ hai.

### 12.3. Hai request cùng tranh chỗ cuối

1. Đặt sức chứa còn lại bằng 1.
2. Gửi hai request đồng thời với hai key khác nhau.
3. Xác nhận chỉ một request thành công.
4. Số chỗ đã giữ không vượt sức chứa.

### 12.4. Hai client cập nhật cùng phiên bản

1. Cả hai đọc version 7.
2. Client A ghi với expectedVersion 7 và thành công, tạo version 8.
3. Client B ghi với expectedVersion 7 và phải thất bại do xung đột.
4. Client B đọc lại, hợp nhất hoặc yêu cầu người dùng giải quyết.

### 12.5. Lỗi sau commit nhưng trước phản hồi

Giả lập server commit thành công rồi mất phản hồi. Retry cùng key phải trả kết quả đã lưu, không lặp tác dụng nghiệp vụ. Đây là ca kiểm thử đặc biệt quan trọng vì nó mô phỏng đúng điều mà timeout khiến client không thể biết.

Ngoài test đơn vị cho hàm thuần, cần test tích hợp trên database/broker thật hoặc môi trường tương đương để xác nhận unique constraint, isolation, rollback, retry và outbox thực sự hoạt động.

## 13. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Giả định timeout nghĩa là server chưa xử lý | Client gửi lại và tạo tác dụng phụ trùng | Idempotency key và tra cứu kết quả |
| Tạo key mới ở mỗi lần retry | Server coi mỗi lần gửi là thao tác mới | Sinh key một lần cho một ý định, giữ nguyên khi retry |
| Cùng key nhưng không kiểm tra payload | Key bị tái sử dụng cho hành động khác | Lưu request hash chuẩn hóa |
| Kiểm tra key bằng SELECT rồi INSERT không có unique constraint | Hai request cùng tạo record | Unique key và xử lý conflict nguyên tử |
| Lưu idempotency record riêng transaction với tài nguyên | Một bên commit, bên kia thất bại | Cùng transaction khi cùng database |
| Gọi API ngoài rồi mới ghi database | Không biết rollback bên nào khi một bước lỗi | Outbox, workflow và idempotency ở dịch vụ ngoài |
| Nghĩ outbox bảo đảm chỉ publish một lần | Worker có thể publish lại sau crash | Consumer dedup theo event ID |
| Dùng version nhưng đọc rồi ghi không điều kiện | Lost update vẫn xảy ra | Compare-and-swap trong một câu lệnh/transaction |
| Dùng PATCH tăng số mà không có idempotency | Retry làm tăng nhiều lần | Conditional update hoặc command ID |
| Retry mọi lỗi | Tăng tải, lặp lỗi validation/conflict | Phân loại lỗi và retry budget |
| Dùng ETag như token quyền truy cập | Bỏ sót xác thực/phân quyền | ETag chỉ là validator; vẫn kiểm tra auth |
| Ghi nhận thành công trước khi commit | Client nhận kết quả cho thao tác chưa bền vững | Chỉ xác nhận sau commit hoặc trạng thái workflow được lưu rõ |

## 14. Quy trình thiết kế một API cập nhật dữ liệu

**Bước 1 — Xác định ý định nghiệp vụ.** Request muốn tạo, thay thế, chuyển trạng thái, tăng/giảm hay ghi nhận một sự kiện?

**Bước 2 — Liệt kê tác dụng phụ.** Database, cache, queue, email, thanh toán hoặc dịch vụ ngoài nào bị ảnh hưởng? Thành phần nào sở hữu từng tác dụng phụ?

**Bước 3 — Định nghĩa lũy đẳng.** Cùng ý định được gửi lại phải trả kết quả gì? Tác dụng phụ nào không được lặp? Key có phạm vi và thời hạn ra sao?

**Bước 4 — Xác định điều kiện cập nhật.** Cần đúng version, đúng trạng thái hiện tại, còn đủ số lượng hay chưa tồn tại quan hệ? Điều kiện phải được thực thi nguyên tử ở đâu?

**Bước 5 — Chọn ranh giới transaction.** Những ghi nào phải cùng thành công/thất bại? Nếu có hệ thống ngoài, cần outbox, inbox, idempotency của nhà cung cấp hay workflow bù trừ?

**Bước 6 — Thiết kế lỗi và retry.** Phân biệt validation, conflict, precondition failure, rate limit, lỗi tạm thời và timeout không rõ kết quả.

**Bước 7 — Kiểm thử failure mode.** Mô phỏng request trùng, crash trước/sau commit, giao message lặp, hai người cùng sửa và điều kiện hết hạn.

**Bước 8 — Theo dõi vận hành.** Ghi nhận tỷ lệ retry, xung đột version, key trùng, request hash mismatch, outbox backlog và số lần consumer dedup; không log dữ liệu nhạy cảm.

## 15. Checklist tự đánh giá

- [ ] Chữ ký API cho thấy dữ liệu đầu vào, kết quả và các phụ thuộc I/O quan trọng.
- [ ] Quy tắc nghiệp vụ thuần được tách khỏi đọc/ghi bên ngoài khi phù hợp.
- [ ] Đã xác định thao tác nào lũy đẳng và phạm vi bảo đảm.
- [ ] Retry giữ nguyên idempotency key cho cùng một ý định.
- [ ] Cùng key nhưng payload khác được phát hiện và từ chối.
- [ ] Idempotency record và tác dụng nghiệp vụ nội bộ có ranh giới transaction rõ.
- [ ] Cập nhật có điều kiện được thực thi nguyên tử bằng version hoặc điều kiện nghiệp vụ.
- [ ] ETag/If-Match được dùng đúng vai trò; 409 và 412 có ngữ nghĩa rõ.
- [ ] Tác dụng phụ sang hệ thống ngoài có outbox/workflow và consumer idempotent khi cần.
- [ ] Retry có backoff, jitter, giới hạn và phân loại lỗi.
- [ ] Có test cho request lặp, timeout sau commit, cạnh tranh và lost update.
- [ ] Log/metrics đủ để đối soát nhưng không lộ dữ liệu nhạy cảm.

## Kết luận

API dữ liệu đáng tin cậy cần làm rõ **tác dụng phụ nằm ở đâu, cùng một ý định được xử lý lặp ra sao và điều kiện nào cho phép cập nhật trạng thái**. Tách phép tính thuần khỏi I/O giúp quy tắc dễ kiểm thử; idempotency key giúp retry không nhân đôi tác dụng nghiệp vụ; conditional update và transaction bảo vệ dữ liệu khi trạng thái đã thay đổi hoặc nhiều request cạnh tranh.

Với tác dụng phụ xuyên nhiều hệ thống, hãy dùng outbox/inbox, ID sự kiện ổn định, consumer idempotent và quy trình đối soát phù hợp. Không giả định mạng chỉ gửi một lần hoặc timeout chứng minh thao tác chưa xảy ra. Hãy thiết kế theo failure mode thực tế, kiểm thử các tình huống lặp và ghi đồng thời, rồi mới tối ưu hiệu năng dựa trên số đo.
