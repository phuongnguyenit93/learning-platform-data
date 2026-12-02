# Kiểm thử thử lại và số lần tạo hiệu ứng nghiệp vụ

Một client gửi `POST /orders` để tạo đơn hàng. Sau hai giây, kết nối bị ngắt và client **không nhận được response**. Nếu gửi lại request, điều gì xảy ra: đơn hàng vẫn chưa tồn tại, được tạo đúng một lần, hay bị tạo hai lần?

Không thể trả lời chỉ bằng status code, bởi request đầu tiên có thể đã đến máy chủ, dữ liệu đã được ghi và response bị mất trên đường về. Đây là lý do cần kiểm thử **retry** (gửi lại yêu cầu) song song với **số lần hiệu ứng nghiệp vụ thực sự được tạo**. Bài thuộc chương **Kiểm thử giao tiếp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, nơi người học khảo sát trọn hành trình HTTP request-response: URL, method, status code, header, body, phiên bản giao thức, kết nối, cache, redirect, thương lượng nội dung và lỗi truyền tải.

Mục tiêu của bài: sau khi hoàn thành, người học có thể phân biệt lần gửi HTTP với lần xử lý nghiệp vụ; xác định lúc nào retry an toàn; thiết kế tình huống kiểm thử mơ hồ do mất response; kiểm chứng cơ chế idempotency và phát hiện tác dụng phụ bị nhân đôi dù hệ thống trả về status có vẻ bình thường.

## 1. Một request có thể được gửi nhiều lần nhưng chỉ nên tạo một hiệu ứng

Xét một thao tác checkout với dữ liệu giả định:

```http
POST /v1/orders HTTP/1.1
Host: shop.example.test
Content-Type: application/json
Idempotency-Key: checkout-a51d

{"cartId":"cart-17","amount":250000,"currency":"VND"}
```

Hợp đồng của API mẫu: cùng một khách hàng, cùng một `Idempotency-Key` và cùng payload đại diện cho **một ý định đặt hàng**. Khi request đầu tiên thành công, origin tạo order `ord-901`. Các lần thử lại cùng khóa và dữ liệu không được tạo thêm đơn. Hệ thống ví dụ chọn trả lại status `201 Created` và header `Location` của đơn ban đầu; API khác có thể trả `200` hoặc `202` tùy hợp đồng.

Mốc thời gian gây lỗi thường gặp:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Gateway
    participant O as Order Service
    participant D as Database
    C->>P: POST /orders (attempt 1)
    P->>O: POST /orders
    O->>D: COMMIT order ord-901
    D-->>O: Thành công
    O-->>P: 201 Created
    Note over P,C: Response bị mất / timeout ở chặng trả về
    P--xC: Không nhận được 201
    C->>P: POST /orders (attempt 2, cùng key)
    P->>O: POST /orders
    O->>D: Tra cứu kết quả theo key
    D-->>O: ord-901 đã tồn tại
    O-->>P: 201 Created, Location: /orders/ord-901
    P-->>C: 201 Created
```

Nếu máy chủ tạo thêm `ord-902` ở attempt 2, hệ thống đã tạo **hai hiệu ứng nghiệp vụ từ một ý định**. Việc client cuối cùng nhận được `201` vẫn không chứng minh hành vi đúng.

### Bốn đại lượng khác nhau

| Ký hiệu | Ý nghĩa | Ví dụ |
|---|---|---|
| `S` | Số lần client chủ động gửi request | Client thử 2 lần |
| `A` | Tổng số lần request đến handler/upstream, kể cả retry do proxy | Gateway cũng retry nên origin nhận 3 lần |
| `R` | Số response HTTP hoàn chỉnh client thực sự nhận | Client chỉ nhận response ở lần thứ 2 |
| `E` | Số hiệu ứng nghiệp vụ đã commit cho cùng ý định | Có 1 đơn hàng, 1 lần trừ tiền |

Hệ thống có thể có `S = 2`, `A = 3`, `R = 1` và `E = 1`. Kiểm thử chống trùng phải đo **E**, không chỉ đếm request hoặc response. Với thao tác đặt hàng, cần đo riêng từng hiệu ứng liên quan: số đơn hàng được tạo, số lần giữ/trừ tồn kho, số lệnh thanh toán thành công và số sự kiện/notification phát sinh nếu hợp đồng chỉ cho phép một lần.

**Chú ý:** `E = 0` có thể đúng khi request bị validation từ chối. Với một ý định thành công, tiêu chí thường là `E = 1`. Bài test cần định nghĩa trước kết quả mong đợi, vì không phải mọi HTTP request đều phải tạo hiệu ứng nghiệp vụ.

## 2. Ngữ nghĩa method HTTP quyết định điều kiện retry

Hai khái niệm quan trọng:

- **Safe:** method được định nghĩa là chỉ yêu cầu truy xuất/quan sát, không yêu cầu tạo thay đổi trạng thái nghiệp vụ như mục đích chính.
- **Idempotent:** gửi cùng request một lần hoặc nhiều lần có **hiệu ứng dự kiến trên máy chủ tương đương nhau**. Response status và nội dung của từng lần không nhất thiết giống hệt.

| Method | Safe theo ngữ nghĩa HTTP? | Idempotent theo ngữ nghĩa HTTP? | Ý nghĩa khi retry |
|---|---|---|---|
| `GET` | Có | Có | Thông thường có thể thử lại khi lỗi tạm thời; không nên gắn hiệu ứng tạo đơn vào `GET` |
| `HEAD` | Có | Có | Có thể thử lại việc lấy metadata; response không có body |
| `OPTIONS` | Có | Có | Có thể thử lại truy vấn khả năng hỗ trợ; lưu ý cấu hình CORS/proxy |
| `PUT` | Không | Có | Ghi lại cùng trạng thái đích; lần sau có thể trả status khác nhưng trạng thái mục tiêu vẫn như nhau |
| `DELETE` | Không | Có | Xóa tài nguyên một lần hay nhiều lần hướng đến cùng trạng thái vắng mặt; lần sau có thể là `404` |
| `POST` | Không | Không mặc định | Không tự động retry nếu không có hợp đồng chống trùng hoặc chứng cứ request cũ chưa được áp dụng |
| `PATCH` | Không | Không mặc định | Tùy định nghĩa patch; phép tăng số dư lặp lại thường nguy hiểm |

Ví dụ `PUT /users/7/preferences` với body xác định có thể được gửi lại mà trạng thái cấu hình cuối cùng vẫn như trước. Ngược lại, `PATCH /wallets/7` với payload “cộng thêm 100.000” hai lần thường tăng số dư hai lần, trừ khi API bảo đảm idempotency.

Theo ngữ nghĩa HTTP, server vẫn có thể ghi access log, metric hoặc thống kê khi nhận `GET`, nhưng các tác dụng phụ phụ trợ đó không biến `GET` thành phương thức yêu cầu thay đổi trạng thái nghiệp vụ. Một API tự thiết kế khiến `GET /pay?amount=...` thực hiện thanh toán là vi phạm kỳ vọng thông thường về method an toàn và dễ gây lỗi khi browser, cache hay crawler gọi lại.

### Idempotent không đồng nghĩa response giống nhau

```http
PUT /v1/profile/7 HTTP/1.1
Content-Type: application/json

{"displayName":"Lan"}
```

Lần đầu có thể trả `200` hoặc `204`; lần sau cũng có thể trả status hợp lệ khác theo thiết kế, miễn hiệu ứng mong đợi là profile có `displayName = Lan`. Tương tự, `DELETE` lần một trả `204`, lần hai trả `404` vẫn không nhất thiết vi phạm tính idempotent.

Ngược lại, hai lần `POST` đều trả `201 Created` nhưng tạo hai order ID khác nhau chính là dấu hiệu tạo hiệu ứng trùng nếu cả hai thuộc cùng một ý định đã được định nghĩa.

## 3. Phân biệt “chưa được xử lý” và “không biết đã xử lý chưa”

Khi client nhận một **HTTP response hoàn chỉnh**, nó có thể đánh giá status, header và body. Khi chỉ nhận lỗi tầng truyền tải (timeout, TCP reset, TLS đóng bất thường, HTTP/2 stream bị reset...), client không có bằng chứng chắc chắn về trạng thái commit của nghiệp vụ.

```mermaid
flowchart TD
    A["Client gửi request"] --> B{"Đã nhận response cuối cùng?"}
    B -- "Có" --> C["Đánh giá status, body, hợp đồng API"]
    B -- "Không" --> D{"Có bằng chứng chắc chắn server chưa nhận/xử lý?"}
    D -- "Có" --> E["Có thể thử lại theo chính sách"]
    D -- "Không" --> F["Kết quả mơ hồ: có thể đã commit"]
    F --> G{"Thao tác có idempotency hoặc kiểm chứng trạng thái?"}
    G -- "Có" --> H["Thử lại cùng key / truy vấn trạng thái"]
    G -- "Không" --> I["Không gửi lại mù quáng; đối soát hoặc xử lý thủ công"]
```

Ba điểm có thể gây mất phản hồi:

1. **Trước khi request đến origin:** lỗi DNS, TLS hoặc kết nối đến edge; nếu xác định chắc chắn server chưa nhận request thì chưa có tác dụng phụ.
2. **Trong khi origin xử lý:** request có thể đang chạy, đã xử lý một phần hoặc đã commit. Timeout không làm transaction của origin tự động rollback.
3. **Sau khi origin commit:** response `201` đã phát nhưng mất trên đường từ gateway về client. Gửi lại mà không có cơ chế chống trùng có thể tạo thêm hiệu ứng.

Không được suy `E = 0` từ log `timeout` ở phía client. Trong một hệ thống có queue hoặc tác vụ nền, response `202 Accepted` cũng chưa khẳng định hiệu ứng cuối đã hoàn thành.

**HTTP/1.1, HTTP/2 và HTTP/3:** lỗi đóng kết nối hoặc reset stream có đặc điểm khác nhau, nhưng câu hỏi nghiệp vụ không đổi: server đã xử lý/commit chưa? Chỉ retry khi trạng thái xử lý có thể kết luận an toàn hoặc request có cơ chế bảo vệ phù hợp. Không suy “stream reset = chưa xử lý”.

## 4. Khi nào client hoặc proxy nên retry?

Chính sách retry phải xem **đồng thời** method, loại lỗi, tính lặp lại của request body, deadline và hợp đồng nghiệp vụ. Không có quy tắc “mọi mã 5xx đều retry” áp dụng an toàn cho mọi API.

| Tín hiệu quan sát | Có thể retry khi nào? | Cạm bẫy |
|---|---|---|
| Lỗi connect trước khi gửi request | Thường có thể thử lại theo budget | Xác định chính xác lỗi ở giai đoạn nào; proxy khác có thể đã nhận request |
| Read timeout / connection reset sau khi gửi | Chỉ khi thao tác idempotent, có idempotency key hoặc biết trạng thái | Lần đầu có thể đã commit |
| `408 Request Timeout` | Có thể thử lại nếu phù hợp ngữ nghĩa và kết nối | Không được suy mọi tác vụ nghiệp vụ chắc chắn chưa bắt đầu ở các tầng nội bộ |
| `429 Too Many Requests` | Khi API cho phép và còn deadline; tôn trọng `Retry-After` nếu có | Retry dồn dập làm tình trạng hạn mức tệ hơn |
| `502 Bad Gateway` | Có thể là lỗi tạm thời; cần chính sách an toàn | Gateway có thể không nhận được response từ upstream đã commit |
| `503 Service Unavailable` | Thường là ứng viên retry với backoff | Không bỏ qua quota, tải hệ thống hoặc deadline |
| `504 Gateway Timeout` | Chỉ retry an toàn về nghiệp vụ | Origin có thể đang xử lý hoặc đã commit |
| `500 Internal Server Error` | Chỉ khi lỗi được xác định là tạm thời và hợp đồng cho phép | Có API commit thành công rồi lỗi ở bước dựng response |
| `400`, `401`, `403`, `404`, `422` | Thường phải sửa request, quyền hoặc dữ liệu | Retry cùng yêu cầu không xử lý nguyên nhân |
| `409 Conflict`, `412 Precondition Failed` | Đọc lại trạng thái, xử lý xung đột theo hợp đồng | Gửi lại y nguyên có thể tiếp tục thất bại |
| `301`, `302`, `303`, `307`, `308` | Đây là **redirect**, không phải retry lỗi tạm thời | Chú ý method/body theo từng mã; redirect vẫn có thể đi qua nhiều tầng |
| Response `2xx` hoàn chỉnh | Thông thường kết thúc thao tác | Không retry chỉ vì muốn response “giống lần trước” |

Các tín hiệu là **ứng viên**, không phải mệnh lệnh retry. Nếu upload là stream không thể đọc lại, client có thể không tái tạo được body giống attempt trước. Với API gửi email hay chuyển tiền, client phải biết chính sách chống trùng trước khi bật tự retry.

Nếu server trả:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 4
Content-Type: application/problem+json

{"title":"Service temporarily unavailable"}
```

`Retry-After: 4` là gợi ý đợi ít nhất 4 giây trước khi thử lại. Header cũng có thể chứa một HTTP-date. Việc tôn trọng giá trị này vẫn phải nằm trong **deadline tổng** của thao tác. `429` có thể kèm `Retry-After`; không phải server nào cũng cung cấp.

## 5. Các mô hình số lần hiệu ứng cần kiểm thử

| Mô hình | Hành vi kỳ vọng đối với một ý định nghiệp vụ | Rủi ro |
|---|---|---|
| **At-most-once effect** | `E ≤ 1`: không lặp hiệu ứng, nhưng có thể không tạo được hiệu ứng | Nếu bỏ retry hoặc yêu cầu bị mất, `E = 0` |
| **At-least-once execution/delivery** | Cố gắng đến khi yêu cầu được xử lý ít nhất một lần | Không có dedup thì `E` có thể lớn hơn 1 |
| **Effectively-once business effect** | Có thể xử lý nhiều attempt nhưng trong điều kiện hợp đồng vẫn chỉ có một hiệu ứng đã commit | Phụ thuộc khóa, lưu kết quả, transaction, thời gian lưu và tích hợp downstream |
| **Exactly-once end-to-end** | Cụm từ thường bị dùng quá mức | Không thể suy ra chỉ từ HTTP hoặc từ việc nhận `200`; các side effect ngoài DB cần phối hợp và đối soát |

“Exactly once” là một yêu cầu rất mạnh khi có nhiều hệ thống độc lập. Ví dụ, lưu order trong DB và gọi nhà cung cấp thanh toán bên ngoài không tự động thuộc cùng một transaction. Do đó, khi kiểm thử cần viết điều kiện chính xác: “Với mỗi `checkoutId` hợp lệ trong phạm vi retention key 24 giờ, không quá một order đã commit và không quá một charge thành công”. Đây là tiêu chí đo được; câu “hệ thống đảm bảo exactly once tuyệt đối” không phải test case hữu ích.

### Đặt tên số lần theo từng ranh giới

Một SDK retry 3 attempt, gateway retry tối đa 2 upstream attempt cho mỗi request, rồi service proxy retry tối đa 3 lần, **về lý thuyết có thể tạo tới 3 × 2 × 3 = 18 lần gọi ở hop cuối** nếu mọi tầng đều kích hoạt. Không phải hệ thống nào cũng đạt số đó, nhưng ví dụ cho thấy cần có **retry budget toàn tuyến** và khả năng quan sát retry ở mỗi tầng.

Với thao tác tạo đơn, đích cuối vẫn là `E = 1`. Việc cấu hình idempotency chỉ ở SDK không bảo vệ hoàn toàn nếu gateway hay worker nền có thể tạo hiệu ứng lần nữa; cơ chế idempotency phải được áp dụng tại nơi có quyền **commit hiệu ứng**.

## 6. Thiết kế hợp đồng Idempotency-Key

Nhiều API `POST` cho phép client gửi khóa định danh một thao tác logic:

```http
POST /v1/orders HTTP/1.1
Host: shop.example.test
Content-Type: application/json
Idempotency-Key: checkout-a51d

{"cartId":"cart-17","amount":250000,"currency":"VND"}
```

`Idempotency-Key` là cơ chế do API cung cấp theo hợp đồng; không được mặc nhiên cho rằng mọi máy chủ HTTP đều hiểu header này. Khi hỗ trợ, hợp đồng nên công bố:

1. **Cách sinh khóa:** đủ khó trùng giữa các ý định; dùng cùng khóa cho mọi retry của *cùng* thao tác, tạo khóa mới khi người dùng có ý định tạo đơn độc lập.
2. **Phạm vi khóa:** ví dụ `tenantId + endpoint + Idempotency-Key`; không để hai người dùng khác nhau vô tình dùng chung một bản ghi chống trùng.
3. **Dấu vân tay request:** gắn khóa với method, route và payload có ý nghĩa. Nếu cùng key nhưng body khác, trả lỗi theo hợp đồng (ví dụ `409 Conflict`) thay vì âm thầm trả kết quả của body cũ.
4. **Thời gian lưu:** ví dụ 24 giờ; nếu quá hạn mà cùng key bị dùng lại, việc xử lý có thể khác. Test phải tôn trọng cửa sổ được công bố.
5. **Lần đầu còn đang chạy:** retry trùng đến khi attempt đầu kết thúc có thể được chờ, trả `202`, hoặc `409` kèm hướng dẫn truy vấn; chọn và kiểm thử theo hợp đồng API.
6. **Cách trả lại kết quả:** có thể replay status, header `Location`, body, hoặc trả trạng thái tài nguyên đã được tạo. Tính tương đương nghiệp vụ quan trọng hơn byte-for-byte.
7. **Loại lỗi nào được lưu:** quyết định kết quả thành công, lỗi validation, lỗi tạm thời có bị memoize không; tránh ghi nhớ vĩnh viễn lỗi tạm thời khiến retry hợp lệ không còn tiến triển.

Một khóa idempotency **không phải authorization**. Request vẫn phải xác thực và được phân quyền. Tránh đưa dữ liệu nhạy cảm như số thẻ, token truy cập hoặc email chưa cần thiết vào khóa hay log.

### Cùng key, khác payload

```http
POST /v1/orders HTTP/1.1
Idempotency-Key: checkout-a51d
Content-Type: application/json

{"cartId":"cart-17","amount":300000,"currency":"VND"}
```

Nếu key này trước đó đã gắn với số tiền `250000`, hệ thống mẫu nên từ chối việc dùng lại key với payload khác, và **không tạo thêm order**. Nếu muốn thay đổi checkout, client phải tạo ý định mới theo quy tắc nghiệp vụ. Một số API dùng `422` thay vì `409` cho mismatch; mã cụ thể phải được ghi trong hợp đồng, không suy từ HTTP chung.

### Cùng payload, khác key

Hai request giống body nhưng có hai khóa khác nhau **có thể** đại diện cho hai giao dịch cố ý. Với hợp đồng chỉ dedup theo idempotency key, việc tạo hai order có thể đúng. Nếu nghiệp vụ yêu cầu mỗi `cartId` chỉ được checkout một lần, phải có **ràng buộc nghiệp vụ riêng**, ví dụ unique constraint theo `cartId` hoặc `businessOperationId`. Không gán cho idempotency key khả năng phát hiện mọi giao dịch trùng nhau.

## 7. Cơ chế phía server để bảo đảm một hiệu ứng

Mô hình dữ liệu tối giản:

```sql
CREATE TABLE idempotency_records (
    tenant_id      VARCHAR(64) NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    fingerprint    VARCHAR(64) NOT NULL,
    state          VARCHAR(20) NOT NULL,
    response_code  INTEGER,
    response_body  TEXT,
    resource_id    VARCHAR(64),
    expires_at     TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, idempotency_key)
);

CREATE TABLE orders (
    id                VARCHAR(64) PRIMARY KEY,
    tenant_id         VARCHAR(64) NOT NULL,
    business_operation_id VARCHAR(128) NOT NULL,
    amount            BIGINT NOT NULL,
    UNIQUE (tenant_id, business_operation_id)
);
```

Ý tưởng xử lý (pseudo-code) khi **toàn bộ hiệu ứng thuộc cùng một database transaction**:

```text
handle POST /orders:
  authenticate and authorize
  identify tenant and validated operation input
  key = Idempotency-Key
  fingerprint = hash(method, route, canonical business payload)

  BEGIN TRANSACTION
    attempt to reserve (tenant, key) with unique constraint

    if reservation already exists:
      read existing record
      if fingerprint differs: reject conflict
      if completed: return stored business result
      if in progress: follow documented concurrent-request policy

    if reserved by this transaction:
      insert order with business_operation_id unique
      save completed result for (tenant, key)
  COMMIT

  return result
```

Ở mức triển khai, khóa unique và transaction phải xử lý race giữa **hai request đến đồng thời**. Chỉ dùng cấu trúc “SELECT chưa thấy key, rồi INSERT order” ở hai request song song là không đủ: cả hai có thể thấy “chưa có” trước khi cùng tạo hiệu ứng. Với một transaction, nếu nó rollback thì cả dấu khóa và hiệu ứng trong transaction đó cũng phải rollback; nếu commit thì lần retry sẽ tìm lại được kết quả.

**Ngoại lệ quan trọng:** transaction của một DB không thể tự rollback việc đã gửi lệnh thanh toán, email hoặc webhook sang hệ thống ngoài. Với các hiệu ứng này, có thể cần **transactional outbox**, consumer dedup/inbox, idempotency key riêng tại payment provider, retry có kiểm soát và reconciliation. Phải kiểm chứng bằng số lần charge thành công từ provider hoặc bản ghi settlement, không chỉ bằng số row trong bảng orders.

Một idempotency record ở trạng thái `IN_PROGRESS` cũng cần cách khôi phục khi process crash. Thời gian lease, lock, expiry và trạng thái cuối phải có quy tắc rõ ràng; không để request kẹt vô hạn chỉ vì worker cũ chết.

### `If-Match` cũng có ích nhưng giải quyết bài toán khác

Với cập nhật tài nguyên hiện hữu, API có thể dùng ETag và conditional request:

```http
PATCH /v1/accounts/7 HTTP/1.1
If-Match: "version-12"
Content-Type: application/json

{"change":100000}
```

Nếu lần đầu cập nhật tài khoản thành version 13, retry mang `If-Match: "version-12"` có thể nhận `412 Precondition Failed`. Điều kiện phiên bản giúp ngăn áp dụng lại thay đổi ngoài ý muốn, nhưng client vẫn phải **đọc trạng thái cuối** để biết lần đầu có thành công không. `If-Match` không tự thay thế idempotency key cho các nghiệp vụ tạo tài nguyên hay nhiều hiệu ứng.

## 8. Chính sách retry của client: giới hạn, backoff và giữ nguyên ý định

Một chính sách tốt phải kiểm soát ít nhất bốn thông số:

- **Max attempts:** ví dụ 3 lần gửi tổng cộng, không phải 3 lần thử lại cộng thêm lần đầu.
- **Per-attempt timeout:** ví dụ 2 giây cho một attempt; không mặc nhiên rằng request đã bị hủy ở origin khi timeout.
- **Overall deadline:** ví dụ 10 giây tính cả thời gian chờ; không cho chuỗi retry chạy vượt hạn.
- **Backoff có jitter:** khoảng chờ tăng dần và có ngẫu nhiên để nhiều client không đồng loạt đánh vào server lúc hồi phục.

Thuật toán minh họa:

```text
operationId = createOncePerBusinessIntent()
idempotencyKey = createOncePerBusinessIntent()
deadline = now + 10 seconds

for attempt in 1..3:
    remaining = deadline - now
    if remaining <= 0: report outcome unknown / reconcile

    send HTTP request with:
        same method, URL, business payload, idempotencyKey
        perAttemptTimeout = min(2 seconds, remaining)

    if response is terminal success:
        return response

    if response is permanent failure:
        return failure

    if failure is transient AND replay is business-safe:
        delay = boundedExponentialBackoffWithJitter(attempt)
        if Retry-After exists:
            apply server-provided delay within remaining deadline
        wait no longer than remaining deadline
        continue

    report outcome unknown / reconcile
```

Đây là pseudo-code về chính sách, chưa phải SDK hoàn chỉnh. Cần phân loại response đúng theo API; ví dụ `409` từ request đồng thời không nên được coi là lỗi retry bình thường nếu contract yêu cầu poll theo operation ID. Với `POST`, **giữ nguyên idempotency key, method và payload** qua mọi attempt. Đừng tự tạo key mới sau mỗi timeout vì làm mất tác dụng chống trùng.

Retry chỉ xử lý lỗi có khả năng tạm thời. Nếu token hết hạn thì refresh credential theo luồng xác thực trước khi gửi lại, còn nếu payload invalid thì retry cùng dữ liệu không tạo ra kết quả tốt hơn. Khi client hủy yêu cầu do hết thời gian, tác vụ server vẫn có thể chạy; nếu cần, nên có API truy vấn trạng thái theo `operationId`.

### Điều phối nhiều tầng retry

Cần biết retry diễn ra ở đâu: SDK, browser/service worker, API gateway, load balancer, service mesh, worker xử lý queue hoặc payment adapter. Việc mỗi tầng có 3 attempts không có nghĩa cả tuyến chỉ thử 3 lần.

Giải pháp thường dùng là quy định **một tầng chịu trách nhiệm retry nghiệp vụ**, các tầng mạng còn lại giới hạn retry chặt; truyền deadline/correlation ID, đo tổng số attempt và bảo vệ hiệu ứng tại điểm commit. Với hệ thống có nhiều proxy, test phải đi qua **đường gọi thật**, vì gọi thẳng origin sẽ không kích hoạt chính sách retry của gateway.

## 9. Ma trận kiểm thử hiệu ứng nghiệp vụ

Giả sử API test tạo một order cho một `businessOperationId`; khi thành công cần đúng một order và một charge. Chuẩn đo cần là **trạng thái đã commit**, thay vì chỉ status của response cuối.

| ID | Fault/đầu vào | Kiểm tra response và retry | Kiểm tra số hiệu ứng |
|---|---|---|---|
| **RT-01** | Gửi `POST` hợp lệ một lần | Thành công theo hợp đồng | `E_order = 1`, `E_charge = 1` |
| **RT-02** | Gửi lại cùng key + body sau response thành công | Nhận kết quả trỏ về cùng order, không phát sinh order mới | Vẫn `E_order = 1`, `E_charge = 1` |
| **RT-03** | Cắt response **sau khi server commit**, client retry | Attempt đầu báo timeout/reset, attempt sau xác nhận cùng operation | Vẫn đúng một order và một charge |
| **RT-04** | Ngắt request **trước khi server nhận** | Retry có thể đi tới kết quả thành công | Tổng hiệu ứng sau cùng `= 1` |
| **RT-05** | Hai request cùng key/body chạy đồng thời | Một request tạo, request kia chờ/nhận đang xử lý/replay theo contract | Không vượt quá 1 cho mỗi hiệu ứng |
| **RT-06** | Cùng key, body hoặc amount khác | Trả lỗi mismatch theo contract | Không tạo order/charge thứ hai |
| **RT-07** | Khác key, body giống hệt | Theo contract: có thể là hai ý định hợp lệ hoặc bị business rule từ chối | Số hiệu ứng đúng với quy tắc duy nhất của nghiệp vụ |
| **RT-08** | Gửi lại sau khi hết hạn key | Quan sát chính sách retention và trạng thái nghiệp vụ | Không giả định dedup vĩnh viễn nếu không có cam kết |
| **RT-09** | Gateway trả `502`/`504` trong khi origin commit | Retry chỉ khi có bảo đảm idempotency | Không nhân đôi order/charge |
| **RT-10** | `429`/`503` có `Retry-After` | Đợi đúng, tuân deadline và max attempts | Không phát sinh request dồn dập hoặc tác vụ trùng |
| **RT-11** | `400`/`401`/`422` do dữ liệu/quyền sai | Không lặp tự động cùng yêu cầu vô ích | `E = 0` |
| **RT-12** | Retry qua nhiều tầng SDK → gateway → worker | Đếm attempts mỗi hop và deadline | `E = 1` dù có nhiều lần xử lý |
| **RT-13** | Origin/process crash sau DB commit trước khi trả response | Retry tra được kết quả đã commit | `E = 1` |
| **RT-14** | Payment provider commit nhưng response đến order service bị mất | Dùng cùng provider key, đối soát trạng thái | Một charge thực tế, không chỉ một order row |
| **RT-15** | `PUT`/`DELETE` lặp lại hoặc `PATCH` có `If-Match` | Có thể đổi status giữa các lần | Trạng thái cuối đúng, không nhân hiệu ứng ngoài dự kiến |

Tối thiểu cần các test **success, lost response after commit, concurrency, changed payload, retry budget**. Không cần bật mọi loại lỗi trong production; sử dụng staging, sandbox của payment provider và dữ liệu kiểm thử để tạo tình huống kiểm soát được.

## 10. Thực hành với `curl` trên môi trường staging

Các host `shop.example.test`, mã đơn và dữ liệu trong bài chỉ để minh họa. Thay bằng staging được phép thử, không dùng tài khoản thanh toán thật. Thiết lập hợp đồng mẫu: cùng `Idempotency-Key` cùng payload trả về **cùng `Location`** và chỉ tạo một order.

### 10.1. Lần gửi đầu tiên

```bash
curl --verbose --include \
  --max-time 5 \
  -X POST 'https://shop.example.test/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: test-checkout-17' \
  --data '{"cartId":"cart-17","amount":250000,"currency":"VND"}'
```

Ghi lại status `201`, header `Location: /v1/orders/ord-901` và order ID thực nhận. `--max-time 5` chỉ giới hạn thời gian client chờ; **không chứng minh server sẽ dừng xử lý** khi hết hạn.

### 10.2. Thử lại cùng key và body

```bash
curl --verbose --include \
  --max-time 5 \
  -X POST 'https://shop.example.test/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: test-checkout-17' \
  --data '{"cartId":"cart-17","amount":250000,"currency":"VND"}'
```

Theo contract mẫu, response tiếp tục tham chiếu `ord-901`. Bước kiểm chứng bắt buộc là truy vấn nguồn sự thật để biết order có bị tạo trùng không. Chỉ so sánh response body chưa đủ.

### 10.3. Thử lại cùng key nhưng dữ liệu khác

```bash
curl --include \
  -X POST 'https://shop.example.test/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: test-checkout-17' \
  --data '{"cartId":"cart-17","amount":300000,"currency":"VND"}'
```

Kỳ vọng theo hợp đồng ví dụ: lỗi conflict và không có order mới cho amount `300000`. Cần xác nhận backend không âm thầm nhận request mới, không dùng response cũ như thể đúng với payload mới.

### 10.4. Mô phỏng mất response sau commit

Chạy một **fault-injection proxy** trước API staging. Đặt luật: chuyển toàn bộ request đến origin, chờ origin commit thành công, sau đó **drop response** trên đường trả về. Client nhận timeout/reset, rồi gửi lại request **cùng key/body**. Quan sát từ hai phía:

```text
Client -> Fault Proxy -> Gateway -> Order Service -> Database
                              (COMMIT ord-901)
Client <- X  Response bị fault proxy cắt sau commit

Client -> Fault Proxy -> Gateway -> Order Service
                              (find checkout-a51d -> ord-901)
Client <- 201 / cùng order
```

Nếu chỉ ngắt kết nối client trước khi request đến origin, bài test không mô phỏng được vấn đề khó nhất: **commit đã xảy ra nhưng client không biết**. Khi dùng proxy mô phỏng, cần xác nhận bằng log/transaction rằng commit hoàn tất trước khi response bị cắt. Cấu hình fault injection tùy công cụ test, không dùng lệnh mạng phá hoại bên ngoài môi trường kiểm thử.

### 10.5. Kiểm tra hiệu ứng thật bằng dữ liệu test

Giả sử staging cho phép truy vấn dữ liệu kiểm thử theo `businessOperationId`:

```sql
SELECT COUNT(*) AS created_orders
FROM orders
WHERE tenant_id = 'tenant-test'
  AND business_operation_id = 'checkout-17';

SELECT COUNT(*) AS successful_charges
FROM payment_transactions
WHERE tenant_id = 'tenant-test'
  AND business_operation_id = 'checkout-17'
  AND state = 'SUCCEEDED';
```

Kỳ vọng mỗi phép đếm đều bằng `1`. Nếu charging thông qua bên thứ ba, bảng local có thể chưa phản ánh hết giao dịch; cần đối chiếu thêm theo provider transaction ID trong sandbox. Nếu có event queue, cần đếm cả **sự kiện nghiệp vụ đã được xử lý có hiệu ứng**, không chỉ số message được phát.

## 11. Ví dụ kiểm thử integration bằng Java và JUnit 5

Bài test sau chạy trên Java 11+ cùng JUnit 5. Nó kiểm tra hai lần POST cùng key/body đều tham chiếu **một URL tài nguyên** theo hợp đồng mẫu. Cần cấu hình môi trường staging bằng biến `ORDERS_TEST_URL`; không chạy trên production vì test có tạo dữ liệu.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderRetryContractTest {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    @Test
    void sameIdempotencyKeyReturnsSameOrder() throws Exception {
        String endpoint = System.getenv("ORDERS_TEST_URL");
        assertTrue(endpoint != null && !endpoint.isBlank(),
                "Set ORDERS_TEST_URL to a staging /v1/orders URL");

        String key = "test-" + UUID.randomUUID();
        String cartId = "cart-" + UUID.randomUUID();
        String body = "{\"cartId\":\"" + cartId
                + "\",\"amount\":250000,\"currency\":\"VND\"}";

        HttpResponse<String> first = sendOrder(endpoint, key, body);
        HttpResponse<String> retry = sendOrder(endpoint, key, body);

        assertEquals(201, first.statusCode());
        assertEquals(201, retry.statusCode());
        String firstLocation = first.headers()
                .firstValue("Location").orElseThrow();
        String retryLocation = retry.headers()
                .firstValue("Location").orElseThrow();
        assertEquals(firstLocation, retryLocation);

        // Bước xác minh riêng qua test DB hoặc audit API:
        // countCommittedOrders(cartId) == 1
        // countSuccessfulCharges(cartId) == 1
    }

    private HttpResponse<String> sendOrder(
            String endpoint, String key, String body) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(URI.create(endpoint))
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", "application/json")
                .header("Idempotency-Key", key)
                .POST(HttpRequest.BodyPublishers.ofString(body))
                .build();
        return client.send(request, HttpResponse.BodyHandlers.ofString());
    }
}
```

Trong ví dụ, `cartId` mới được tạo bằng UUID để phân biệt từng lượt chạy; môi trường staging phải cho phép dùng ID này hoặc test fixture cần **tạo giỏ hàng hợp lệ trước khi gửi**. Nếu API yêu cầu giỏ đã tồn tại, việc gửi một ID ngẫu nhiên chưa đăng ký sẽ trả lỗi validation và không kiểm tra được retry.

Trong bài test này, so sánh `Location` **chỉ chứng minh tính nhất quán response**. Để khẳng định không có hiệu ứng trùng, test suite phải có một phép kiểm tra **độc lập** từ DB/audit API và payment sandbox (hai assertion được ghi chú). Khi muốn kiểm thử timeout sau commit, cần fault-injection proxy hoặc fixture server kiểm soát được thời điểm mất response; chỉ gửi hai lần thành công chưa bao phủ lỗi này.

Nên mở rộng kiểm thử dùng concurrent executor để phát hai request cùng key trong cùng thời điểm; sau khi các request kết thúc, chờ eventual consistency trong giới hạn đã công bố và xác nhận một order, một charge. Test cần kiểm soát trạng thái fixture và dùng key mới cho mỗi ca để tránh kết quả cũ từ lần chạy trước.

## 12. Ghi log và metric sao cho tìm được lần tạo trùng

Một lỗi retry khó truy vết nếu mỗi tầng chỉ có một HTTP request ID riêng và không có định danh chung cho ý định nghiệp vụ.

| Trường gợi ý | Mục đích |
|---|---|
| `business_operation_id` | Gom mọi attempt thuộc cùng một ý định, ví dụ checkout |
| `idempotency_key_hash` | Correlate khóa mà không phơi trực tiếp giá trị nhạy cảm |
| `trace_id` và `request_id` | Ghép đường đi qua CDN/gateway/service |
| `attempt_number` và `retry_source` | Phân biệt SDK, gateway, service mesh, worker |
| `method`, `route`, status, upstream_status | Biết tầng nào trả lỗi; có rewrite hay không |
| `order_id`, `payment_provider_txn_id` | Truy tới hiệu ứng đã commit |
| `dedup_outcome` | `new`, `replay`, `in_progress`, `payload_mismatch` |
| `duration`, `deadline_remaining` | Phân biệt timeout tầng mạng với xử lý chậm |

Ví dụ chuỗi sự kiện hợp lý:

```text
op=checkout-17 attempt=1 source=client method=POST edge_status=504
op=checkout-17 attempt=1 service_commit=ord-901 payment=pay-201
op=checkout-17 attempt=2 source=client method=POST edge_status=201
op=checkout-17 attempt=2 dedup_outcome=replay resource=ord-901
```

Đây là **một** lần commit dù có hai request. Từ đây đo được tỷ lệ retry, số lần retry tạo hiệu ứng mới ngoài dự kiến, tỷ lệ `dedup_outcome=replay`, số timeout không rõ kết quả và retry amplification theo từng gateway.

Giữa các hop, header correlation có thể bị chặn/thay đổi hoặc bị spoof từ bên ngoài. Cấu hình gateway chỉ tin các header đến từ thành phần tin cậy; không dùng `X-Request-ID` từ client như bằng chứng duy nhất của quyền truy cập hay idempotency.

## 13. Các lỗi triển khai và kiểm thử dễ mắc

**Lỗi 1 — Thấy `504` thì retry `POST` với key mới.** Nếu attempt đầu đã tạo order, attempt sau sẽ tạo order khác. Cách đúng là tái sử dụng cùng key hoặc kiểm tra trạng thái operation.

**Lỗi 2 — Kiểm tra request count thay vì effect count.** API có thể nhận 5 request nhưng chỉ tạo một order đúng; cũng có thể nhận 1 request, phát hai sự kiện và tạo hai charge sai. Cần đo tất cả side effect quan trọng.

**Lỗi 3 — Dùng cache HTTP như cơ chế chống trùng `POST`.** Cache thông thường giải quyết phân phối representation, không cung cấp uniqueness transaction. `Cache-Control`, `ETag`, `Vary` có vai trò khác với idempotency key.

**Lỗi 4 — Gửi lại mọi status `5xx` lập tức.** Retry storm khiến upstream quá tải hơn và có thể nhân hiệu ứng. Cần jitter/backoff, deadline, max attempts và phân loại lỗi phù hợp.

**Lỗi 5 — Bỏ qua race khi cùng key đến đồng thời.** Kiểm thử tuần tự hai request có thể pass dù hai request đồng thời cùng tạo order; cần concurrency test và unique constraint/transaction.

**Lỗi 6 — Chỉ dedup order, vẫn charge hai lần.** Một transaction DB không bảo vệ side effect tới payment provider. Cần idempotency downstream và đối soát kết quả thật.

**Lỗi 7 — Replay key đã hết TTL rồi kết luận hệ thống sai.** Phải dựa trên thời gian lưu được công bố. Nếu nghiệp vụ đòi chống trùng lâu hơn TTL, thiết kế cần thêm business uniqueness riêng.

**Lỗi 8 — Coi `202 Accepted` là hiệu ứng hoàn tất.** Tác vụ có thể đang chờ queue, bị retry nội bộ hoặc thất bại về sau; cần kiểm tra trạng thái cuối bằng operation ID.

**Lỗi 9 — Chỉ kiểm thử trực tiếp origin.** Gateway, service mesh, browser hoặc SDK có thể tự retry và thay đổi tổng số request. Bài test phải đi qua đường giao tiếp thật để phát hiện retry nhiều tầng.

## 14. Bài tập tình huống

### Bài A — Timeout sau khi commit

Client `POST /orders` với key `op-100`; máy chủ commit `ord-100`, sau đó gateway trả `504` cho client. SDK retry ba lần với ba key khác nhau và DB có bốn order.

**Câu hỏi:** Có bao nhiêu ý định nghiệp vụ? Nguyên nhân và sửa thế nào?

**Hướng giải:** Có một ý định nhưng bốn hiệu ứng tạo đơn. SDK phải giữ một key cho cùng ý định; server phải hỗ trợ chống trùng atomically ở nơi commit order; kiểm thử lại bằng drop response sau commit và xác nhận `E_order = 1`.

### Bài B — Hai request cùng thời điểm

Hai tab checkout gửi cùng `Idempotency-Key` và body. Code server thực hiện `SELECT` xem key chưa có, rồi mỗi request `INSERT` một order. Hai đơn được tạo.

**Câu hỏi:** Vì sao test tuần tự không phát hiện lỗi? Cách chứng minh đã sửa?

**Hướng giải:** Đây là race giữa kiểm tra và ghi. Dùng unique constraint và transaction/lock phù hợp; chạy test đồng thời nhiều lần với key mới, đo số order và charge thực tế sau khi các attempt hoàn tất.

### Bài C — Trạng thái mới nhất khác response cũ

Lần đầu `PATCH` có `If-Match: "v8"` tăng điểm thưởng, server commit thành `v9` nhưng response mất. Retry trả `412 Precondition Failed`.

**Câu hỏi:** `412` có chắc là lần đầu thất bại không?

**Hướng giải:** Không. Điều kiện version cũ không còn khớp có thể do lần đầu đã cập nhật hoặc do tác nhân khác sửa. Client phải truy vấn/audit trạng thái và operation ID để phân biệt; retry mù quáng với version mới có thể tăng điểm lần nữa.

### Bài D — Gateway và worker cùng retry

SDK 2 attempts; gateway 3 attempts mỗi request; worker xử lý queue 2 lần. Nếu không có dedup, tổng số lần xử lý có thể tăng lớn hơn dự kiến. Hãy đề xuất ít nhất ba số đo.

**Hướng giải:** Đo attempts tại từng hop, số message worker đã xử lý, số order/charge đã commit theo business operation ID; thêm metric dedup replay, timeout và retry budget. Cơ chế chống trùng phải bao trùm điểm tạo hiệu ứng.

## 15. Tiêu chí hoàn thành bài kiểm thử

Một phép thử retry đạt yêu cầu khi có thể chứng minh bằng dữ liệu:

- **Ý định nghiệp vụ được định danh rõ:** biết request nào là attempt của cùng thao tác và request nào là ý định mới.
- **Chính sách retry có điều kiện:** method, trạng thái mạng, status, `Retry-After`, timeout, backoff và tổng số attempts được xác định.
- **Lỗi mơ hồ được mô phỏng:** ít nhất có kịch bản origin **đã commit nhưng client không nhận response**.
- **Cạnh tranh được bao phủ:** hai hoặc nhiều request cùng key đến đồng thời không tạo nhiều hiệu ứng.
- **Đếm hiệu ứng thật:** kiểm tra order, thanh toán, tồn kho hoặc sự kiện downstream từ nguồn độc lập, không chỉ dựa vào HTTP status.
- **Key và payload tuân hợp đồng:** cùng key + cùng payload, cùng key + payload khác, khác key + payload giống nhau, và thời gian lưu key đều được kiểm tra.
- **Quan sát được toàn tuyến:** biết lần gửi từ client, lần thử lại của proxy/worker và lần commit cuối để chẩn đoán vấn đề.
- **Không dùng thành công HTTP thay cho thành công nghiệp vụ:** response `200`/`201`/`202` chỉ là một phần bằng chứng; hệ thống có thể hoàn tất bất đồng bộ hoặc từng phần.

Điểm quyết định là **retry có thể làm tăng số lần request đi qua mạng, nhưng không được làm tăng số hiệu ứng nghiệp vụ vượt quá hợp đồng**. Kiểm thử tốt phải tạo được lỗi ở đúng thời điểm, xác định mọi tầng đang retry và chứng minh trạng thái đã commit của một ý định nghiệp vụ.
