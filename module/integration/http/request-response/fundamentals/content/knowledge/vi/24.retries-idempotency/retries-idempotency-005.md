# Yêu cầu POST, khóa chống trùng và hợp đồng do ứng dụng xác định

## Mục tiêu bài học

Sau bài học, bạn có thể:

1. Giải thích vì sao **`POST` không được HTTP mặc định bảo đảm tính lũy đẳng** dù hai request có cùng method, URI, header và body.
2. Phân biệt **retry của một ý định nghiệp vụ** với **một ý định mới có dữ liệu giống hệt**, từ đó xác định lúc nào phải giữ nguyên hoặc tạo mới khóa chống trùng.
3. Hiểu vai trò của `Idempotency-Key`, fingerprint payload, scope theo người dùng/tenant/endpoint, thời hạn lưu (TTL) và các trạng thái đang xử lý/hoàn tất/thất bại.
4. Mô tả hợp đồng client–server cho request đầu, request retry, request trùng chạy đồng thời, cùng key nhưng payload khác, key thiếu và key đã hết hạn.
5. Thiết kế server-side deduplication đủ an toàn trước race condition, crash, timeout sau commit và phát lại message từ queue.
6. Lập chính sách retry cho `POST` có cơ sở về lỗi tạm thời, `Retry-After`, backoff, jitter, deadline và cách đối soát kết quả không xác định.
7. Đọc ví dụ HTTP, Java `HttpClient` và `curl`; kiểm thử **số tác dụng nghiệp vụ thực tế**, không chỉ hai status code.

Bài thuộc chương **Thử lại và lũy đẳng** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Module này nghiên cứu trọn hành trình HTTP request–response: URL, method, status code, header, body, phiên bản giao thức, kết nối, cache, redirect, content negotiation và lỗi truyền tải. Ở đây, vấn đề được thu hẹp vào **một request `POST` được gửi lại vì client không chắc lần trước đã hoàn tất hay chưa**.

> **Nguyên tắc trung tâm:** Khóa chống trùng không phải một phép màu của HTTP. Nó chỉ có ý nghĩa khi **ứng dụng định nghĩa một thao tác logic, server thật sự lưu và kiểm tra khóa, và hợp đồng quy định cách xử lý request lặp**. Client không thể khiến một endpoint trở nên lũy đẳng bằng cách tự ý thêm một header.

---

## 1. Tình huống: một lần bấm “Đặt hàng”, hai lần POST

Giả sử người dùng bấm nút tạo một đơn hàng. Client gửi:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"sku":"BOOK-42","quantity":1}
```

Server ghi đơn `#101` thành công, nhưng response bị mất:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Client
    participant S as Orders API
    participant D as Database
    U->>C: Bấm đặt một đơn
    C->>S: POST /orders, body B
    S->>D: Tạo đơn 101
    D-->>S: Commit OK
    S--xC: 201 Created bị mất
    Note over C: Chỉ thấy read timeout
    C->>S: Retry POST /orders, body B
    S->>D: Tạo đơn 102
    D-->>S: Commit OK
    S-->>C: 201 Created, đơn 102
```

Đối với client, lần đầu trông giống thất bại; đối với database, lần đầu **đã thành công**. Nếu mỗi `POST` nghĩa là “tạo thêm một đơn mới”, lần retry có thể tạo thêm đơn `#102`.

Tại thời điểm read timeout, client **không thể suy rằng server chưa thực hiện thao tác**. Tình trạng này gọi là **kết quả chưa xác định đối với phía client** (*unknown outcome*).

### Ba kết quả có thể cùng xuất hiện khi client thấy timeout

| Điều thực sự xảy ra | Client nhìn thấy | Hậu quả nếu retry mù |
| --- | --- | --- |
| Request chưa đến server | Timeout/kết nối lỗi | Một lần gửi lại có thể xử lý lần đầu |
| Server nhận và đang xử lý | Timeout | Hai attempt có thể chạy đồng thời |
| Server đã commit, response mất | Timeout | Attempt mới có thể tạo duplicate |

Chỉ dựa vào `IOException`, `504 Gateway Timeout` hoặc việc không thấy `201` là chưa đủ để phân biệt ba trường hợp. **Cần một cơ chế nhận diện cùng ý định nghiệp vụ** hoặc một endpoint đối soát kết quả.

## 2. `POST` theo HTTP: cùng nội dung không đồng nghĩa cùng ý định

HTTP cung cấp các ngữ nghĩa method khác nhau:

| Method | Safe? | Idempotent theo ngữ nghĩa HTTP? | Ví dụ tác dụng |
| --- | --- | --- | --- |
| `GET` | Có | Có | Lấy trạng thái tài nguyên |
| `HEAD` | Có | Có | Lấy metadata không có response content |
| `PUT` | Không | Có | Đặt trạng thái mong muốn của tài nguyên đích |
| `DELETE` | Không | Có | Xóa liên kết tới tài nguyên đích |
| `POST` | Không | **Không mặc định** | Xử lý nội dung theo nghiệp vụ của endpoint |
| `PATCH` | Không | **Không mặc định** | Áp dụng chỉ dẫn cập nhật một phần |

**Idempotent** nghĩa là nhiều request giống hệt có **tác dụng dự định trên server tương đương một request**. Nó không đòi response code hoặc body giống nhau ở mọi lần.

`POST` có thể đại diện nhiều kiểu hành động:

- `POST /orders`: tạo một order mới mỗi lần.
- `POST /payments`: yêu cầu ghi nhận hoặc thực hiện thanh toán.
- `POST /emails/send`: gửi một email.
- `POST /reports/calculate`: tính toán và trả kết quả mà không có tác dụng ghi, theo hợp đồng.
- `POST /jobs`: nhận một công việc xử lý bất đồng bộ.

Vì hành vi đa dạng, **HTTP không cam kết rằng mọi `POST` lặp lại đều giữ nguyên hiệu ứng nghiệp vụ**.

### Hai request giống byte vẫn có thể là hai ý định hợp lệ

```text
Ý định A: Người dùng đặt một cuốn BOOK-42.
    POST body {"sku":"BOOK-42","quantity":1}

Ý định B: Người dùng muốn đặt thêm một cuốn giống hệt.
    POST body {"sku":"BOOK-42","quantity":1}
```

Nếu chỉ so body và tự loại yêu cầu trùng, server có thể **xóa nhầm ý định B hợp lệ**. Cần phân biệt:

- **Duplicate attempt:** gửi lại để hoàn tất hoặc xác minh **cùng một ý định**.
- **New operation:** một thao tác độc lập, dù đầu vào trùng nhau.

**Khóa chống trùng nên gắn với ý định, không chỉ với nội dung body**.

## 3. Khóa chống trùng là gì?

Một cơ chế thường gặp là client tạo **idempotency key** cho một thao tác logic rồi gửi nó kèm `POST`:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-op-8d3f41

{"sku":"BOOK-42","quantity":1}
```

Hợp đồng giả định: server nhận diện những request **cùng scope, cùng key và cùng nội dung hợp lệ** là những attempt của **một thao tác tạo đơn**, không phải nhiều yêu cầu tạo đơn độc lập.

Nếu lần đầu đã tạo đơn `#101` nhưng response mất, client thử lại:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-op-8d3f41

{"sku":"BOOK-42","quantity":1}
```

Server có thể tìm được thông tin thao tác đã hoàn tất rồi **không tạo đơn thứ hai**.

### Khóa chống trùng không tự hoạt động

Gửi `Idempotency-Key` chỉ hữu ích nếu endpoint:

1. **Công bố** nó nhận header này.
2. Xác định **phạm vi** key: user/tenant, method, URI hoặc loại nghiệp vụ.
3. **Ghi nhận** trạng thái thao tác đủ bền vững để nhận biết request lặp.
4. **So khớp payload/ý định** nhằm từ chối việc dùng cùng key cho hai thao tác khác nhau.
5. **Điều phối request đồng thời** có cùng key.
6. **Ngăn nhân đôi tác dụng** ở database và các thành phần nghiệp vụ liên quan.
7. Công bố **thời hạn lưu**, response của duplicate và cách khắc phục khi kết quả không xác định.

Ngay cả khi một môi trường hỗ trợ header tên `Idempotency-Key`, điều đó **không buộc mọi endpoint tự động có deduplication**. Hợp đồng ứng dụng là nguồn quyết định khả năng cụ thể.

## 4. Vòng đời khóa ở phía client: tạo một lần, giữ đủ lâu

Một người dùng xác nhận thao tác tạo đơn:

```text
User click "Đặt hàng"
    |
    +-- Tạo operationKey K một lần
    +-- Tạo payload B cố định
    +-- Gửi POST với K + B
          |
          +-- Nếu response thành công: lưu kết quả
          +-- Nếu timeout mà server hỗ trợ dedup:
          |       gửi lại cùng K + B theo retry policy
          +-- Nếu kết quả vẫn chưa rõ:
                  truy vấn trạng thái / đối soát
```

### Quy tắc sử dụng key

| Tình huống | Dùng key nào? | Vì sao? |
| --- | --- | --- |
| Lần gửi đầu tiên của ý định A | Tạo key `K-A` | Nhận diện thao tác logic |
| Retry của ý định A sau read timeout | **Giữ `K-A`** | Server nhận biết attempt trùng |
| Retry của ý định A sau `503` | **Giữ `K-A`** | Không biến retry thành thao tác mới |
| App khởi động lại nhưng A còn trạng thái chờ | Khôi phục `K-A` đã lưu an toàn | Tránh mất khả năng đối soát |
| Người dùng tạo ý định B mới giống hệt A | Tạo key `K-B` mới | Hai thao tác độc lập |
| Người dùng sửa số lượng từ 1 thành 2 | **Không sử dụng `K-A` như retry của B** | Payload/ý định đã thay đổi |
| Key A hết TTL | Không mặc định retry an toàn | Server có thể đã quên A |

Khóa nên **khó đoán, có đủ entropy và không chứa dữ liệu nhạy cảm**, ví dụ UUID ngẫu nhiên. Đây là một khuyến nghị thiết kế; cú pháp/độ dài/định dạng key phải tuân theo hợp đồng API cụ thể.

### Key tồn tại qua restart hoặc mất mạng lâu

Một ứng dụng di động có thể:

1. Gửi `POST`, bị timeout.
2. Bị hệ điều hành đóng tiến trình.
3. Khởi động lại sau vài phút và muốn xác minh kết quả.

Nếu key chỉ lưu trong biến tạm và bị mất, client không còn định danh thao tác để hỏi lại hoặc gửi retry an toàn. Với thao tác quan trọng, ứng dụng cần lưu **operation key, payload identifier, trạng thái chờ và business reference** một cách bền vững, có bảo vệ dữ liệu phù hợp.

Không lưu key trong log công khai hoặc biến nó thành chuỗi mang token, số thẻ hay thông tin cá nhân. Khóa chống trùng **không phải thông tin xác thực**.

## 5. Server cần hiểu “cùng thao tác” theo scope

Chỉ so `Idempotency-Key` toàn cục thường không đủ hoặc quá rộng.

Giả sử hai tài khoản tình cờ dùng cùng key `K`:

```text
Account A: POST /orders, key K
Account B: POST /orders, key K
```

Server không được để key của A làm lẫn kết quả của B. Một scope thường được cân nhắc là:

```text
authenticated tenant/account
+ operation or endpoint
+ idempotency key
```

Một định danh khái niệm:

```text
(scope, key) = ("tenant-A:POST:/orders", "order-op-8d3f41")
```

**Scope cụ thể là lựa chọn của ứng dụng.** Nó có thể bao gồm user/tenant, tài khoản thanh toán, loại thao tác, method và endpoint. Nếu một thao tác logic trải qua nhiều URI hoặc service, hợp đồng phải quy định cách dùng lại ID xuyên các tầng.

### Bảo mật không được dựa vào key

- Vẫn phải **xác thực và phân quyền** cho mọi request, kể cả duplicate.
- Không cho một user truy vấn kết quả của user khác bằng cách đoán key.
- Không mặc định key một mình là bằng chứng sở hữu đơn/thanh toán.
- Tránh so sánh key với dữ liệu của tenant khác rồi lộ qua body lỗi.
- Áp dụng rate limit, quota và thời hạn lưu để tránh tạo vô hạn bản ghi dedup.

Việc lưu kết quả `POST` theo key **khác HTTP shared caching**. Response cá nhân hóa vẫn phải tuân thủ `Cache-Control` và chính sách quyền riêng tư; `Idempotency-Key` không biến một response nhạy cảm thành cacheable công khai.

## 6. Fingerprint payload: cùng key nhưng dữ liệu khác phải làm sao?

Một key không nên tự động hợp nhất **mọi** body gửi với nó.

Lần đầu:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-op-8d3f41

{"sku":"BOOK-42","quantity":1}
```

Lần sau cùng key nhưng quantity khác:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-op-8d3f41

{"sku":"BOOK-42","quantity":2}
```

Đây **không còn là retry cùng payload**. Hợp đồng nên định nghĩa server **từ chối việc dùng lại key với một nội dung khác**, thay vì trả kết quả cũ một cách im lặng hoặc tạo đơn thứ hai.

Ví dụ status **do API chọn**:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Idempotency key reused with different payload",
  "status": 422,
  "detail": "Key đã gắn với một thao tác có dữ liệu khác."
}
```

Một API khác có thể chọn `409 Conflict` hoặc status lỗi phù hợp theo hợp đồng. **Không có quy tắc tổng quát “cùng key khác payload luôn là 422” cho mọi API**.

### Fingerprint lấy từ đâu?

Có thể dùng:

- Hash của raw request body bytes nếu yêu cầu **byte giống hệt**.
- Hash của bản biểu diễn đã canonicalize nếu muốn coi JSON khác thứ tự trường là tương đương.
- Tập thuộc tính nghiệp vụ có ý nghĩa, ví dụ product ID, quantity, currency, destination, cùng thông tin liên quan.

Những lựa chọn này **không tương đương nhau**. Ví dụ:

```json
{"sku":"BOOK-42","quantity":1}
```

và:

```json
{"quantity":1,"sku":"BOOK-42"}
```

có thể biểu thị cùng đối tượng JSON, nhưng byte body khác. Nếu fingerprint chỉ hash raw bytes, server sẽ coi chúng khác. Nếu canonicalize, server phải định nghĩa rõ quy tắc encoding, số, Unicode, null, metadata và các trường bị bỏ qua.

**Không dùng cùng key với payload đã thay đổi rồi mong server tự quyết đó là retry.** Client nên giữ payload của thao tác logic ổn định và tuân cách so khớp được công bố.

## 7. Hợp đồng phản hồi khi cùng key được gửi lại

Xét một hợp đồng ví dụ cho `POST /orders`:

| Trạng thái key bên server | Request mới | Cách ứng xử có thể chọn |
| --- | --- | --- |
| Chưa tồn tại | Key + payload hợp lệ | Claim key, xử lý một lần |
| `IN_PROGRESS`, cùng fingerprint | Retry đến trong khi attempt đầu chưa xong | Đợi, trả trạng thái xử lý hoặc lỗi trùng đang xử lý |
| `COMPLETED`, cùng fingerprint | Retry sau khi đã commit | Trả kết quả đã lưu hoặc representation tài nguyên hiện có |
| `FAILED`, cùng fingerprint | Retry sau thất bại được ghi nhận | Replay lỗi hoặc cho xử lý lại theo quy tắc đã công bố |
| Key đã tồn tại, fingerprint khác | Cùng key nhưng dữ liệu thay đổi | Trả lỗi contract, không tạo thao tác khác dưới key cũ |
| Key thiếu khi endpoint yêu cầu | `POST` không có key | Trả lỗi phù hợp như `400` theo API |
| Key hết hạn và bản ghi đã bị xóa | Retry quá muộn | Có thể bị xem là thao tác mới; cần đối soát |

Một ví dụ hợp đồng cụ thể có thể quy định:

- **Lần đầu thành công:** `201 Created`, `Location` và body order.
- **Cùng key đã hoàn tất:** trả lại **chính `201` và body trước đó**.
- **Cùng key còn xử lý:** `409 Conflict` với một mã lỗi ứng dụng; client được phép hỏi trạng thái theo URI đã công bố.
- **Cùng key khác fingerprint:** `422`.
- **Không cung cấp key:** `400`.
- **Key lưu trong 24 giờ:** sau đó không cam kết dedup.

Đó chỉ là **một hợp đồng minh họa**. API hoàn toàn có thể trả `200 OK` cho duplicate đã hoàn tất hoặc dùng `202 Accepted` cho thao tác đang chờ. Không được đoán một status chuẩn bắt buộc từ tên `Idempotency-Key`.

### Response thành công của lần đầu

```http
HTTP/1.1 201 Created
Location: /orders/101
Content-Type: application/json
Cache-Control: no-store

{"orderId":101,"state":"CREATED"}
```

### Response retry theo chính sách replay

```http
HTTP/1.1 201 Created
Location: /orders/101
Content-Type: application/json
Cache-Control: no-store

{"orderId":101,"state":"CREATED"}
```

Cả hai lần nhận `201` **không chứng minh server đã tạo hai đơn**; cần kiểm tra order ID và trạng thái nghiệp vụ cuối.

### Response retry theo chính sách current-resource

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"orderId":101,"state":"CREATED"}
```

`201 → 200` cũng có thể biểu thị **một order logic**. Hợp đồng phải quy định để client không hiểu nhầm status khác thành thao tác khác.

## 8. Phân biệt retry trùng với POST hoàn toàn mới

```mermaid
flowchart TD
    A[Người dùng bắt đầu ý định A] --> B[Tạo key K1 và payload P1]
    B --> C[POST K1 P1]
    C --> D{Có response chắc chắn?}
    D -- Thành công --> E[Lưu orderId, hoàn tất A]
    D -- Không rõ kết quả --> F{API có dedup còn hiệu lực?}
    F -- Có --> G[Retry K1 P1 hoặc truy vấn trạng thái]
    G --> E
    F -- Không --> H[Đối soát A, không POST mù]
    E --> I[Người dùng bắt đầu ý định B mới]
    I --> J[Tạo key K2 mới, kể cả P2 giống P1]
```

Những sai sót dễ gặp:

- **Tạo key mới trong mỗi retry:** server tưởng đó là thao tác mới.
- **Tái sử dụng key cũ cho một đơn khác:** server có thể trả kết quả cũ và không tạo đơn mới.
- **Chỉ hash body thành key:** hai ý định độc lập có payload giống nhau bị nhập làm một.
- **Dùng key cho cả tài khoản/một ngày:** một key quá rộng khiến các thao tác khác nhau xung đột.
- **Đổi body giữa các attempt:** fingerprint không khớp; cần bắt đầu ý định mới hoặc sửa theo quy trình nghiệp vụ.

Client cần giữ rõ ba định danh:

| Định danh | Mục đích | Có được thay trên retry cùng ý định? |
| --- | --- | --- |
| **Idempotency key / operation ID** | Nhận diện một ý định logic để chống lặp | **Giữ nguyên** |
| **Attempt ID** | Gắn nhãn lần gửi cụ thể để đo độ tin cậy | Có thể tạo mới cho mỗi attempt |
| **Trace/correlation ID** | Liên kết log của client, gateway và service | Theo chiến lược tracing; không thay thế key |
| **Business reference** | Truy vấn trạng thái đơn/thanh toán | Thường giữ ổn định theo ý định |

## 9. Server phải claim key nguyên tử: tránh hai request đến cùng lúc

Mô hình sai:

```text
if chưa có key K:
    tạo order
    lưu K
else:
    trả order cũ
```

Hai request có thể chạy đồng thời:

```text
Request A: kiểm tra K -> chưa thấy
Request B: kiểm tra K -> chưa thấy
Request A: tạo order 101
Request B: tạo order 102
Request A: lưu K -> order 101
Request B: lưu K -> order 102 hoặc lỗi unique constraint
```

Dù lệnh lưu key thứ hai lỗi, **order 102 có thể đã được tạo** nếu thao tác không được bao trong transaction phù hợp. Đây là lỗi *check-then-act race*.

### Dữ liệu lưu key có thể gồm những gì?

Một bảng ý niệm:

| Trường | Mục đích |
| --- | --- |
| `scope` | Tenant/user/endpoint/loại thao tác |
| `idempotency_key` | Giá trị định danh từ client |
| `payload_fingerprint` | Phát hiện dùng lại key sai |
| `processing_state` | `IN_PROGRESS`, `COMPLETED`, `FAILED` |
| `business_resource_id` | `orderId` hoặc transaction reference |
| `response_status` / `response_body` | Phục vụ chính sách replay kết quả |
| `created_at` / `expires_at` | Quản lý TTL |
| `lease_owner` / `lease_expires_at` nếu có | Phục hồi attempt bị crash theo thiết kế |

Một unique constraint khái niệm:

```sql
UNIQUE (scope, idempotency_key)
```

Nó ngăn hai bản ghi key giống nhau trong cùng scope, nhưng **chỉ riêng unique constraint không bảo vệ được tất cả side effect**. Cần phối hợp việc claim key, thực hiện nghiệp vụ và commit kết quả.

### Luồng server tham khảo

```mermaid
flowchart TD
    A[Nhận POST với K và P] --> B[Xác thực, tính scope và fingerprint]
    B --> C{Claim K nguyên tử}
    C -- Chưa tồn tại --> D[Ghi IN_PROGRESS]
    D --> E[Thực hiện nghiệp vụ có kiểm soát]
    E --> F[Commit kết quả và trạng thái COMPLETED]
    F --> G[Trả response theo hợp đồng]
    C -- Đã tồn tại --> H{Fingerprint có khớp?}
    H -- Không --> I[Lỗi dùng lại key khác payload]
    H -- Có --> J{Trạng thái xử lý}
    J -- COMPLETED --> K[Trả kết quả đã lưu hoặc order hiện có]
    J -- IN_PROGRESS --> L[Đợi/trả trạng thái chờ theo hợp đồng]
    J -- FAILED --> M[Áp quy tắc failure đã công bố]
```

Đây là **sơ đồ thiết kế**, không phải thuật toán HTTP chuẩn hoặc một transaction chạy được trên mọi database.

### Claim, xử lý và commit cần nhất quán

Có hai tình huống phải giải quyết:

1. **Crash sau khi claim `IN_PROGRESS` nhưng trước khi ghi order.** Key bị kẹt; cần lease, timeout và quy trình retry/recovery an toàn.
2. **Crash sau khi commit order nhưng trước khi lưu kết quả vào bảng key.** Lần retry có thể không biết order đã tồn tại; cần phối hợp transaction hoặc ràng buộc định danh nghiệp vụ phù hợp.

Nếu order và idempotency record cùng một database, ứng dụng có thể dùng transaction và unique constraints để giữ chúng nhất quán. Nếu xử lý qua nhiều service hoặc nhà cung cấp ngoài, cần cơ chế bổ sung (outbox, dedup ở downstream, reconciliation).

## 10. Khi request trùng đến trong lúc attempt đầu vẫn chạy

Giả sử hai request cùng key và payload đến gần như đồng thời:

```mermaid
sequenceDiagram
    participant A as Attempt 1
    participant B as Attempt 2
    participant S as Orders API
    participant D as Idempotency Store
    A->>S: POST /orders K P
    S->>D: Claim K = IN_PROGRESS
    D-->>S: Claimed
    B->>S: POST /orders K P
    S->>D: Đọc K
    D-->>S: IN_PROGRESS, fingerprint P
    S-->>B: 409/202/trạng thái chờ theo hợp đồng
    S->>D: Commit order 101, K = COMPLETED
    S-->>A: 201 Created order 101
    B->>S: Truy vấn hoặc retry có giới hạn theo policy
    S-->>B: Kết quả order 101
```

Tại sao không cứ đợi vô hạn?

- Attempt đầu có thể xử lý lâu hoặc bị treo.
- Client/gateway có deadline.
- Tránh chiếm thread và connection pool quá lâu.
- Không nên tạo thêm request xử lý cùng key chỉ vì không nhận được response tức thì.

API cần công bố rõ cách báo `IN_PROGRESS`. Ví dụ `409` có thể là xung đột khi request cùng key đang được thực hiện; `202` có thể mô tả công việc đã được chấp nhận nếu endpoint có workflow bất đồng bộ. **Không mặc định mọi `409` đều cho phép retry**, vì `409` cũng có thể là xung đột nghiệp vụ khác.

Khi server cho phép polling, trả URI trạng thái **thực sự tồn tại** và bảo vệ quyền truy cập. Đừng bắt client lặp lại `POST` chỉ để hỏi xem job đã xong hay chưa nếu có endpoint theo dõi riêng.

## 11. Chính sách thất bại: có lưu lỗi vào idempotency record không?

Đây là phần mà nhiều API bỏ sót trong tài liệu.

### Request chưa được chấp nhận

Ví dụ:

- `400 Bad Request` do JSON sai cú pháp.
- `415 Unsupported Media Type` do request body XML không được endpoint hỗ trợ.
- `401 Unauthorized`/`403 Forbidden` do xác thực hoặc quyền không phù hợp.

Một API có thể quyết định **không claim key** trước khi vượt qua validation/xác thực. Nhưng đây là **quy ước của ứng dụng**, cần tài liệu và kiểm thử.

### Request đã bắt đầu xử lý rồi thất bại

Ví dụ:

- Server đã tạo order nhưng thất bại ở bước tạo response.
- Bên thanh toán trả timeout sau khi có thể đã ghi nợ.
- Transaction database rollback hoàn toàn.
- Worker xử lý queue bị crash sau side effect.

Những tình huống này **không thể gộp thành một nhãn FAILED chung mà chắc chắn an toàn retry**.

| Trạng thái thực tế | Hệ thống nên có thông tin gì? | Rủi ro nếu làm sai |
| --- | --- | --- |
| Chưa có tác dụng nghiệp vụ | Có thể xác nhận rollback/chưa xử lý | Giữ key mãi có thể khóa thao tác hợp lệ |
| Đã commit thành công | Định danh tài nguyên/kết quả cuối | Retry tạo duplicate nếu không lưu kết quả |
| Tác dụng ngoài hệ thống chưa chắc chắn | Mã tham chiếu để tra cứu/đối soát | Retry gọi bên thứ ba hai lần |
| Đang xử lý | Lease/trạng thái tiến độ | Hai worker cùng xử lý khi retry |
| Thất bại vĩnh viễn sau validation | Mã lỗi/hợp đồng sửa request | Retry y nguyên vô ích |

**Không thể từ một response `500` hay `504` kết luận server đã rollback**. Hợp đồng cần quy định cách client biết trạng thái thao tác cuối cùng.

### Replay cả response lỗi?

Một số API chọn lưu và replay cả **kết quả thành công hoặc lỗi cuối cùng** cho cùng key. API khác chỉ lưu kết quả đã commit và cho phép phục hồi một số lỗi tạm thời. Cả hai có thể là thiết kế có chủ đích.

Quan trọng là bảo đảm:

- Không phát sinh tác dụng nghiệp vụ mới khi trả kết quả đã lưu.
- Client biết khi nào lỗi là terminal và khi nào cần query trạng thái.
- Trạng thái `FAILED` không khiến server lặp vô hạn một side effect đã xảy ra.

## 12. TTL: khóa chỉ bảo vệ trong khoảng thời gian đã công bố

Giả sử server lưu key trong 24 giờ:

```text
Ngày 1, 10:00: POST /orders K -> order 101
Ngày 1, 10:01: POST /orders K -> nhận lại order 101
Ngày 2, 11:00: POST /orders K -> record K có thể đã bị xóa
```

Lần gửi cuối có thể bị coi là **thao tác mới** nếu server đã xóa lịch sử key và không có cơ chế business reference khác.

### Những yếu tố cần công bố

- TTL tính từ **lần nhận đầu**, lần hoàn tất hay lần truy cập gần nhất?
- Server có đảm bảo key tồn tại ít nhất một khoảng cụ thể không?
- Khi key hết hạn, client nên **truy vấn business reference** hay tạo operation mới?
- Response của API có cung cấp expiry/retention policy không?
- Thao tác xử lý kéo dài hơn TTL được bảo vệ bằng cách nào?
- Khi có nhiều instance/region, storage có thống nhất key và thời gian không?

**Đừng tự suy:** gửi lại sau 7 ngày với cùng key chắc chắn không tạo duplicate. Key hết hạn là ranh giới của lời hứa ứng dụng; với giao dịch quan trọng cần cơ chế tra cứu/đối soát **độc lập với TTL của key**.

## 13. Tác dụng phụ phân tán: chống trùng ở API chưa đủ

Tạo đơn hàng có thể gồm:

```text
POST /orders
    |
    +-- Ghi order vào database
    +-- Trừ tồn kho
    +-- Gọi payment provider
    +-- Phát message OrderCreated
    +-- Gửi email xác nhận
```

Server có thể chỉ tạo **một order row** nhưng vẫn:

- Gửi yêu cầu thanh toán hai lần do retry ở service thanh toán.
- Gửi hai email vì message `OrderCreated` được phát lại.
- Trừ tồn kho hai lần do worker crash sau side effect nhưng trước ack.
- Phát webhook duplicate cho đối tác.

### Bảo vệ theo từng ranh giới

| Ranh giới | Cách tiếp cận có thể dùng | Điều cần kiểm chứng |
| --- | --- | --- |
| API nhận `POST` | Idempotency key theo scope và fingerprint | Không tạo hai order logic |
| Database | Unique constraint, transaction, state machine | Không có race tạo record kép |
| Ghi order và phát sự kiện | Transactional outbox | Sự kiện cần phát không bị mất; consumer chịu được phát lại |
| Message broker/consumer | Event ID và dedup/inbox | Event xử lý lặp không nhân tác dụng |
| Payment provider | Định danh thanh toán/key được provider hỗ trợ | Không ghi nợ hai lần |
| Email/webhook | Dedup theo event hoặc notification ID | Không gửi hai thông báo nếu hợp đồng yêu cầu |
| Hệ thống đối soát | Transaction reference và query status | Phát hiện/khắc phục kết quả không chắc chắn |

Một cơ chế *at least once delivery* có thể phát lại message; điều đó **không nhất thiết là lỗi** nếu consumer đã được thiết kế idempotent.

### Không hứa “exactly once toàn hệ thống” chỉ nhờ key

Idempotency key có thể bảo đảm **không quá một hiệu ứng nghiệp vụ trong phạm vi key** nếu thiết kế đúng, nhưng không tự bảo đảm:

- Toàn bộ workflow chắc chắn hoàn tất.
- Mọi bên thứ ba đều hiểu key giống nhau.
- Không có crash ở ranh giới commit và gửi message.
- Không có side effect phát sinh ngoài scope.
- Lần retry sau TTL được nhận diện.

Hãy ghi rõ **phạm vi, thời gian và loại tác dụng** được chống lặp. Một tuyên bố mơ hồ “POST này exactly once” dễ làm client hiểu sai.

## 14. Khóa chống trùng khác precondition và URI do client chọn

Có những thiết kế không cần `Idempotency-Key` nhưng vẫn làm thao tác tạo tài nguyên dễ đối soát hơn.

### `PUT` với URI do client chỉ định

```http
PUT /orders/client-order-1001 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
```

Nếu API cho phép client chọn URI và `PUT` được triển khai đúng ngữ nghĩa, gửi lại cùng request sẽ đặt **cùng trạng thái tài nguyên tại cùng URI**.

Lần đầu có thể `201 Created`; lần sau `200` hoặc `204`.

### `If-None-Match: *` để tránh ghi đè tài nguyên đã tồn tại

```http
PUT /orders/client-order-1001 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-None-Match: *

{"sku":"BOOK-42","quantity":1}
```

Ý nghĩa: chỉ thực hiện khi chưa có current representation tại URI. Nếu lần đầu tạo thành công mà response mất, request giống hệt có thể nhận `412 Precondition Failed` vì URI đã tồn tại.

Điều đó **không chứng minh lần đầu thất bại**; client cần kiểm tra resource thực tế rồi đối soát.

### So sánh ba cơ chế

| Cơ chế | Nhận diện bằng gì? | Mục tiêu |
| --- | --- | --- |
| `PUT` vào URI định danh ổn định | Target URI và trạng thái đích | Tác dụng đặt/trạng thái tài nguyên lũy đẳng theo method |
| `If-None-Match: *` | Sự tồn tại current representation tại URI | Chỉ tạo khi chưa có |
| `POST` + idempotency key | Một operation ID trong scope ứng dụng | Chống lặp một ý định khi server tạo ID/tài nguyên |

Chúng có thể bổ sung cho nhau nhưng **không thể tự thay thế hoàn toàn**. Với payment/order workflow phân tán, một URI duy nhất vẫn cần bảo vệ các side effect ở downstream.

## 15. Phân biệt các status HTTP khi làm việc với POST và retry

| Status/hiện tượng | Ngữ nghĩa thường gặp | Hướng xử lý có cơ sở |
| --- | --- | --- |
| `201 Created` | Server đã tạo tài nguyên, có thể kèm `Location` | Lưu order ID/reference và kết thúc thao tác |
| `200 OK` | Xử lý thành công với response content | Xem hợp đồng: có thể là kết quả duplicate đã hoàn tất |
| `202 Accepted` | Đã nhận xử lý, có thể chưa hoàn tất | Theo dõi trạng thái theo contract; không tạo POST mới |
| `204 No Content` | Xử lý thành công, không có response content | Không cố parse body JSON từ 204 |
| `400 Bad Request` | Request không hợp lệ | Sửa request; một số API bắt buộc key sẽ dùng lỗi này |
| `409 Conflict` | Xung đột hiện tại, có thể do operation đang chạy | Đọc mã lỗi và contract; không mặc định retry mọi 409 |
| `415 Unsupported Media Type` | Request body có media type/content coding không hỗ trợ | Chuyển đổi serializer/body đúng |
| `422 Unprocessable Content` | Server hiểu content nhưng không xử lý được chỉ dẫn | Sửa nội dung; có thể dùng cho key-payload mismatch theo API |
| `429 Too Many Requests` | Vượt rate limit | Giảm tốc, tôn trọng `Retry-After` nếu có |
| `500 Internal Server Error` | Lỗi server không mong đợi | Không suy rollback; retry chỉ nếu an toàn theo key/contract |
| `502 Bad Gateway` | Gateway nhận phản hồi upstream không hợp lệ | Kết quả upstream có thể chưa rõ |
| `503 Service Unavailable` | Quá tải/bảo trì tạm thời | Backoff, `Retry-After`, retry đúng key khi an toàn |
| `504 Gateway Timeout` | Gateway chờ upstream quá hạn | Không chứng minh thao tác chưa commit |
| Read timeout / connection reset | Client không nhận được response đầy đủ | Xét kết quả không chắc chắn; đối soát hoặc retry có key |

**Một status 5xx không nói chắc rằng tác dụng chưa xảy ra**, nhất là khi response lỗi được tạo **sau** khi database hoặc payment provider đã commit.

### `Accept` không phải khóa chống trùng

`Accept: application/json` nói client muốn response JSON. `Content-Type: application/json` mô tả request body đang gửi. Chúng không nhận diện thao tác và không thay thế `Idempotency-Key`.

Ngoài ra, status code và error body phải được parse theo **`Content-Type` response thực tế**; một response lỗi có thể dùng `application/problem+json`, không mặc định cùng media type với thành công.

## 16. Retry có thể an toàn nhờ key, nhưng vẫn phải có giới hạn

Khi API đã hỗ trợ dedup, không có nghĩa client nên gửi lại `POST` vô hạn.

### Chính sách nên có

1. **Eligible failure:** lỗi mạng tạm thời, `408`, `429`, `502`, `503`, `504` được hợp đồng cho phép xử lý; `500` chỉ khi có cơ sở.
2. **Same operation:** giữ key và payload/fingerprint của thao tác.
3. **Replayable body:** body có thể được tạo lại chính xác; stream một lần cần thiết kế lại hoặc có protocol resume.
4. **Max attempts:** giới hạn tổng số lần gửi.
5. **Overall deadline:** giới hạn tổng thời gian gồm request và thời gian chờ.
6. **Per-attempt timeout:** một lần thử không bị treo vô hạn.
7. **Backoff và jitter:** tránh đồng loạt retry khi service quá tải.
8. **`Retry-After`:** tôn trọng gợi ý thời gian từ server khi có.
9. **Cancellation:** dừng khi người dùng/hệ thống hủy.
10. **Reconciliation:** khi hết thời gian hoặc key sắp hết hạn mà kết quả vẫn chưa rõ, chuyển sang tra cứu/đối soát.

### `Retry-After` có hai dạng

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
```

`5` là số giây không âm. Header cũng có thể mang HTTP-date:

```http
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
```

Client cần tính khoảng chờ còn lại nếu có ngày HTTP, lưu ý chênh lệch đồng hồ. Nếu server yêu cầu đợi lâu hơn deadline, client nên dừng hoặc bàn giao xử lý sau theo thiết kế, **không bỏ qua chỉ dẫn để retry sớm hơn**.

### Jitter và retry budget

Một chính sách mẫu:

```text
maxAttempts = 3              # bao gồm lần gửi ban đầu
perAttemptTimeout = 2s
overallDeadline = 8s
baseBackoff = 200ms
maxBackoff = 2000ms
jitter = full
respectRetryAfter = true
retryOnlyIfServerSupportsIdempotency = true
```

**Đây là thông số minh họa**, không phải thông số chuẩn của HTTP hay một SDK cụ thể.

Nếu SDK, gateway và service đều retry tối đa ba lần không điều phối, một thao tác có thể thành nhiều request ở tầng sâu. Server-side dedup chặn **duplicate effect**, nhưng không tự chặn tiêu hao CPU, kết nối, bộ nhớ, rate limit và truy vấn storage do các duplicate attempt gây ra.

## 17. Hợp đồng API mẫu cho `POST /orders`

Hãy xem ví dụ một hợp đồng đủ cụ thể để client và server có thể triển khai/kiểm thử.

| Hạng mục | Quy ước của API ví dụ |
| --- | --- |
| Method + URI | `POST /orders` |
| Request `Content-Type` | `application/json` |
| Response `Accept` | Hỗ trợ `application/json` |
| Request body | `sku` string, `quantity` integer dương; schema được công bố |
| Header idempotency | Bắt buộc `Idempotency-Key` |
| Phạm vi key | Tenant ID + endpoint/operation + key |
| Sinh key | Client tạo key duy nhất cho mỗi thao tác logic |
| So khớp payload | Fingerprint của input nghiệp vụ đã chuẩn hóa theo quy tắc công bố |
| Thời gian giữ | Ví dụ ít nhất 24 giờ kể từ khi hoàn tất |
| Kết quả lần đầu | `201 Created` + `Location` + order ID |
| Duplicate đã hoàn tất | Replay `201` và kết quả trước đó |
| Duplicate đang xử lý | `409 Conflict` và mã lỗi `OPERATION_IN_PROGRESS` |
| Cùng key khác payload | `422` với mã `KEY_PAYLOAD_MISMATCH` |
| Thiếu key | `400` với mã `IDEMPOTENCY_KEY_REQUIRED` |
| Lỗi cú pháp JSON | `400` theo error contract |
| Response lỗi | `application/problem+json`, lỗi có mã ổn định |
| Lỗi tạm thời | Có thể `429`/`503` và `Retry-After` |
| Truy vấn trạng thái | `GET /operations/{id}` hoặc theo business reference **nếu thực sự triển khai** |
| Bảo mật | Xác thực đầy đủ; scope theo tenant, không lộ dữ liệu cross-tenant |
| Cache | Response order dùng `Cache-Control: no-store` theo chính sách ví dụ |
| Bảo đảm nghiệp vụ | Tối đa một order logic cho key còn hiệu lực và cùng fingerprint, cùng scope |

**Đây là tài liệu thiết kế minh họa**, không phải các mã status/header bắt buộc của HTTP. Khi làm việc với API thực, thay toàn bộ giả định trên bằng hợp đồng chính thức của endpoint.

### Một thông điệp lỗi minh bạch

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Operation in progress",
  "status": 409,
  "code": "OPERATION_IN_PROGRESS",
  "detail": "Thao tác cùng idempotency key đang được xử lý."
}
```

`code` là trường mở rộng của API ví dụ. Client không nên suy rằng mọi `409` đều là duplicate đang xử lý; `409` còn có thể mô tả xung đột nghiệp vụ khác.

## 18. Java `HttpClient`: giữ cùng key qua các attempt

Mã dưới đây chỉ minh họa **client của API giả định đã cam kết chống lặp cho `POST /orders`**. Nó tạo key một lần, tạo body JSON một lần, và cho tối đa ba attempt khi gặp nhóm lỗi có khả năng tạm thời. Mã có `overall deadline` sơ bộ, full jitter và đọc `Retry-After` dạng số giây.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

public class CreateOrderWithIdempotency {
    private static final int MAX_ATTEMPTS = 3;

    private static boolean transientStatus(int code) {
        return code == 408 || code == 429 || code == 502
            || code == 503 || code == 504;
    }

    private static long backoffMs(int attempt) {
        long cap = Math.min(2_000L, 200L << (attempt - 1));
        return ThreadLocalRandom.current().nextLong(cap + 1);
    }

    private static long retryAfterMs(HttpResponse<?> response) {
        String value = response.headers()
            .firstValue("Retry-After").orElse("");
        try {
            // Chỉ xử lý delay-seconds trong mã học tập.
            long seconds = Long.parseLong(value);
            return Math.multiplyExact(Math.max(0L, seconds), 1_000L);
        } catch (NumberFormatException | ArithmeticException ignored) {
            // Production: phải hỗ trợ cả HTTP-date và chính sách fallback.
            return -1L;
        }
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        // Một key cho MỘT ý định đặt hàng, không tạo lại trong vòng lặp.
        String key = UUID.randomUUID().toString();
        String body = "{\"sku\":\"BOOK-42\",\"quantity\":1}";
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:8080/orders"))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .header("Idempotency-Key", key)
            .timeout(Duration.ofSeconds(2))
            .POST(HttpRequest.BodyPublishers.ofString(
                body, StandardCharsets.UTF_8
            ))
            .build();

        long deadline = System.nanoTime()
            + Duration.ofSeconds(8).toNanos();

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            HttpResponse<String> response = null;
            IOException transportFailure = null;

            try {
                response = client.send(
                    request, HttpResponse.BodyHandlers.ofString()
                );
            } catch (IOException ex) {
                transportFailure = ex;
            }

            if (response != null) {
                int status = response.statusCode();
                System.out.println("Attempt " + attempt + ": " + status);

                if (status >= 200 && status < 300) {
                    System.out.println("Kết quả: " + response.body());
                    return;
                }

                if (!transientStatus(status)) {
                    // 400/409/415/422... xử lý theo hợp đồng riêng.
                    System.out.println("Không retry status: " + status);
                    return;
                }
            }

            if (attempt == MAX_ATTEMPTS) {
                System.out.println("Hết số lần gửi; cần đối soát key " + key);
                if (transportFailure != null) {
                    System.out.println(transportFailure.getClass().getSimpleName());
                }
                return;
            }

            long delay = backoffMs(attempt);
            if (response != null
                    && (response.statusCode() == 429
                        || response.statusCode() == 503)) {
                long suggested = retryAfterMs(response);
                if (suggested >= 0) {
                    delay = Math.max(delay, suggested);
                }
            }

            long remainingMs = Duration.ofNanos(
                Math.max(0L, deadline - System.nanoTime())
            ).toMillis();

            if (delay >= remainingMs) {
                System.out.println("Hết deadline; cần đối soát key " + key);
                return;
            }

            Thread.sleep(delay);
        }
    }
}
```

### Giới hạn của đoạn mã

- **Chỉ được dùng khi endpoint thật sự hỗ trợ `Idempotency-Key` và deduplication** theo cùng key/payload/scope. Không sao chép vòng lặp này sang một `POST` bất kỳ.
- Body được tạo từ chuỗi ổn định để có thể replay. Với stream/file, cần kiểm tra khả năng tạo nguồn dữ liệu mới tương đương.
- Mã minh họa parse `Retry-After` **chỉ dạng số giây**; production phải xử lý HTTP-date và các giá trị không hợp lệ đúng chính sách.
- Deadline sơ bộ chưa điều chỉnh per-attempt timeout theo **thời gian còn lại**, nên một lần gửi có thể vượt thời gian tổng. Production cần truyền deadline tới từng lần gọi và chặn retry khi không đủ ngân sách.
- Không xử lý toàn bộ phân loại `IOException` (chứng chỉ TLS sai, DNS vĩnh viễn...). Production chỉ retry lỗi transport thực sự có khả năng tự hồi phục.
- Với `409 OPERATION_IN_PROGRESS`, `202` hoặc kết quả vẫn chưa rõ, cần logic **poll/đối soát** riêng, không tự tạo key mới.
- `UUID.randomUUID()` tạo key một lần trong tiến trình; ứng dụng cần lưu key bền vững nếu muốn phục hồi thao tác qua restart.
- Mã đọc response thành String; ứng dụng thật kiểm tra `Content-Type` và parse JSON/schema trước khi coi giao dịch thành công.
- Không bao gồm retry budget đa tầng, telemetry, cancellation từ caller và chính sách bảo mật.

**Thông điệp chính từ code:** Điều an toàn **không** đến từ `for` loop; nó đến từ **hợp đồng server đảm bảo một ý định chỉ gây tối đa một tác dụng nghiệp vụ trong phạm vi xác định**, cộng giới hạn retry thích hợp.

## 19. Thực hành với `curl` trên API thử nghiệm

Các lệnh sau dành cho server **do bạn tự triển khai** ở `http://localhost:8080`. Giả định `POST /orders` hỗ trợ `Idempotency-Key` như hợp đồng mục 17; không có cơ sở để tin một server bất kỳ sẽ thực hiện dedup chỉ vì nhận header.

### 19.1. Gửi thao tác A lần đầu

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: demo-order-A-1001' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

Ghi lại `status`, `Location`, `orderId` và số bản ghi nghiệp vụ đã tạo.

### 19.2. Retry A với cùng key và payload

Chạy **lại chính lệnh trên** trong môi trường thử nghiệm. Kiểm tra:

- Server có trả lại `orderId` trước đó không?
- Có tạo thêm row order không?
- Có gửi thêm yêu cầu thanh toán, trừ tồn kho hoặc email không?
- Status có đúng hợp đồng không, kể cả khi nó khác lần đầu?

Không tự kết luận dedup thành công chỉ vì thấy cùng status.

### 19.3. Thử cùng key nhưng đổi payload

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-order-A-1001' \
  --data '{"sku":"BOOK-42","quantity":2}' \
  http://localhost:8080/orders
```

Theo hợp đồng minh họa, đây là **sử dụng key sai**; API phải từ chối, không tạo đơn mới và không trả kết quả cũ như thể payload hợp lệ.

### 19.4. Một ý định mới B với nội dung giống A

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-order-B-1002' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

Đây là một ý định mới độc lập, nên API có thể tạo order mới. **Cùng body không có nghĩa duplicate**.

### 19.5. Kiểm thử key thiếu

```bash
curl -i \
  -H 'Content-Type: application/json' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

Nếu hợp đồng bắt buộc key, server nên từ chối theo mã lỗi đã công bố. Nếu endpoint không bắt buộc key, request có thể được xử lý **không có bảo đảm chống lặp tương đương**; cần nêu rõ với client.

### 19.6. Kiểm thử mất response sau commit

Trên môi trường fault-injection:

1. Gửi `POST` với key `K`.
2. Server commit order và record key thành công.
3. Test harness chủ động làm mất response.
4. Client gửi lại cùng `K`, cùng payload.
5. Tra cứu số bản ghi order và downstream side effects.
6. Xác nhận **một thao tác logic** theo phạm vi hợp đồng.

**Không dùng dữ liệu thanh toán, đặt hàng hoặc gửi email thật để thử fault injection.**

## 20. Ma trận kiểm thử dành cho client và server

| Ca | Tình huống | Kết quả/điều kiện cần xác minh |
| --- | --- | --- |
| T1 | `POST` có key mới + payload hợp lệ | Một order mới, status theo hợp đồng |
| T2 | Retry cùng key + payload sau hoàn tất | Không tạo order thứ hai |
| T3 | Duplicate đang `IN_PROGRESS` | Không xử lý song song; response đúng contract |
| T4 | Hai request cùng key gửi **đồng thời** | Claim key nguyên tử, không race tạo hai order |
| T5 | Retry sau commit nhưng mất response | Trả lại kết quả hoặc trạng thái mà không nhân effect |
| T6 | Cùng key, khác payload | Lỗi fingerprint mismatch; không thực hiện ý định mới |
| T7 | Cùng body, **key khác** | Hai ý định độc lập có thể tạo hai order |
| T8 | Cùng key từ **tenant khác** | Không lộ/cross-reference dữ liệu; scope tách biệt |
| T9 | Thiếu key khi endpoint bắt buộc | Lỗi hợp đồng, không xử lý như key hợp lệ |
| T10 | Key không hợp lệ về cú pháp/độ dài | Từ chối theo quy tắc công bố |
| T11 | Key hết TTL | Không mặc định dedup; phải có cơ chế đối soát |
| T12 | Crash ngay sau claim `IN_PROGRESS` | Có phục hồi lease/trạng thái, không kẹt vô hạn |
| T13 | Crash sau commit order nhưng trước response | Retry vẫn nhận diện thao tác đã hoàn tất |
| T14 | Crash sau gọi payment provider nhưng trước ghi nhận kết quả | Có downstream key/reference hoặc đối soát, không charge hai lần |
| T15 | Consumer nhận lại event từ queue | Không nhân side effect nghiệp vụ |
| T16 | `429` hoặc `503` có `Retry-After` | Client tôn trọng thời gian chờ, giữ cùng key |
| T17 | Read timeout khi outcome unknown | Không tạo key mới cho retry của thao tác cũ |
| T18 | Hai instance server xử lý cùng key | Dùng kho trạng thái chia sẻ, không chỉ memory local |
| T19 | Payload JSON cùng nghĩa nhưng khác thứ tự field | Kết quả khớp quy tắc fingerprint đã công bố |
| T20 | Đổi user/permission trong lúc retry | Không bỏ qua xác thực/phân quyền vì key tồn tại |
| T21 | Operation đã `FAILED` theo API | Replay/retry/đối soát đúng hợp đồng, không ngầm nhân tác dụng |
| T22 | Client hủy hoặc hết deadline | Dừng attempt mới, vẫn có cách truy vấn outcome |
| T23 | SDK và gateway cùng retry | Không tạo hiệu ứng kép và không khuếch đại tải vượt budget |
| T24 | Body stream không replayable | Client không phát lại body thiếu hoặc khác fingerprint |

### Kiểm thử theo kết quả nghiệp vụ, không chỉ theo status

Các assert quan trọng hơn `response1.status == response2.status` là:

```text
count(order where operationKey = K) <= 1
count(payment effect for K) <= allowed effect count
all retries K retain the same intended payload
client can query final state after response loss
no cross-tenant result leakage
```

Đây là **điều kiện khái niệm**, không phải câu SQL hay cú pháp test framework chạy trực tiếp. Trong hệ thống có workflow bất đồng bộ, cần đợi trạng thái cuối hợp lệ hoặc dùng cơ chế quiescence phù hợp trước khi đếm side effects.

## 21. Observability: đếm attempt, operation và side effect riêng biệt

Một hệ thống có retry cần phân biệt:

- **Request count:** tổng số HTTP attempt đi vào.
- **Operation count:** số ý định nghiệp vụ khác nhau đã nhận.
- **Successful business effects:** số order/payment/notification thực sự đã áp dụng.
- **Duplicate attempt count:** số request bị deduplicate hoặc đang chờ.
- **Mismatched key count:** số request cùng key nhưng payload khác.
- **Outcome unknown count:** số thao tác chưa có trạng thái cuối tin cậy sau timeout.

| Dữ liệu log/metric | Mục đích |
| --- | --- |
| Method, đường dẫn đã chuẩn hóa | Biết endpoint nào nhận retry |
| Operation ID / key fingerprint đã che phù hợp | Liên kết các attempt của cùng ý định |
| Attempt ID và trace/span ID | Đọc đường đi qua gateway/service |
| Server processing state | Phân biệt IN_PROGRESS, COMPLETED, FAILED |
| Request payload fingerprint | Phát hiện payload mismatch mà không log body nhạy cảm |
| HTTP status và exception | Phân loại lỗi transport/response |
| `Retry-After` và backoff | Đánh giá áp lực lên backend |
| Idempotency store hit/miss | Đo khả năng chống lặp |
| Business resource ID và trạng thái cuối | Đối soát tác dụng nghiệp vụ |
| Downstream transaction/event ID | Phát hiện duplicate ở payment/queue/email |

**Trace ID không phải idempotency key.** Trace chỉ giúp truy vết; key nhận diện thao tác cần chống lặp. Một operation có thể trải qua nhiều trace span/attempt, nhưng vẫn giữ key định danh ý định.

Cần giới hạn dữ liệu trong log, tránh ghi token, cookie, số thẻ, body nhạy cảm hoặc key do người dùng tự nhập có chứa thông tin riêng tư.

## 22. Những hiểu nhầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “`POST` luôn không thể retry.” | POST không mặc định lũy đẳng, nhưng API có thể thiết kế dedup để retry an toàn |
| “Hai POST có cùng body là duplicate.” | Có thể là hai ý định khác nhau |
| “Chỉ cần thêm `Idempotency-Key` ở client.” | Server phải thật sự hỗ trợ và cam kết hành vi |
| “Tạo key mới cho mỗi attempt là an toàn hơn.” | Làm mất nhận diện thao tác cũ, có thể tạo duplicate |
| “Dùng lại key cũ cho đơn mới giúp tiết kiệm.” | Server có thể trả order cũ thay vì tạo order mới |
| “Cứ hash JSON body là có operation key.” | Hai ý định có body giống nhau cần phân biệt |
| “Cùng key khác body thì server sẽ tự hiểu thay đổi.” | Phải áp hợp đồng mismatch; không coi đó là retry hợp lệ |
| “Kiểm tra key chưa tồn tại rồi tạo đơn là đủ.” | Race condition có thể làm hai request cùng tạo |
| “Một key lưu trong memory bảo vệ mọi instance.” | Retry có thể đến instance khác; cần storage/phối hợp chung |
| “Key không bao giờ hết hạn.” | Dedup thường có TTL; retry muộn có thể thành thao tác mới |
| “Cùng key phải luôn trả cùng status.” | Duplicate có thể replay result, trả resource hiện tại hoặc trạng thái đang xử lý |
| “`409` luôn retry ngay.” | `409` có nhiều ngữ nghĩa; phải đọc error contract |
| “`504` nghĩa server chưa commit.” | Upstream có thể đã hoàn tất nhưng response mất |
| “Chống trùng order trong DB thì thanh toán/email cũng đúng một lần.” | Cần bảo vệ tại mỗi side effect downstream |
| “Key chính là thông tin xác thực của order.” | Vẫn cần authentication, authorization, scope |
| “Có idempotency thì retry vô hạn cũng ổn.” | Retry còn tốn tài nguyên và làm tăng tải, cần budget/backoff |
| “`PUT` luôn thay thế được POST + key.” | Tùy URI ownership, workflow và các side effect của nghiệp vụ |

## 23. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Vì sao hai `POST /orders` có JSON giống nhau không tự động được xem là cùng một ý định đặt hàng?

**Câu 2.** Server đã commit đơn hàng rồi response mất. Client biết read timeout. Vì sao tạo một key mới khi retry là nguy hiểm?

**Câu 3.** Những dữ kiện nào cần nằm trong scope hoặc fingerprint của idempotency record?

**Câu 4.** Hai request cùng key đến đồng thời. Tại sao cách `SELECT chưa thấy key → INSERT order → lưu key` có thể sai?

**Câu 5.** Cùng key nhưng số lượng sản phẩm đổi từ 1 thành 2. Server nên ứng xử thế nào?

**Câu 6.** Lần đầu API trả `201 Created`, retry cùng key trả `200 OK` với cùng `orderId`. Điều này có mâu thuẫn với chống trùng không?

**Câu 7.** Nếu API chỉ lưu key 24 giờ và client retry sau 48 giờ, có bảo đảm không tạo đơn mới không?

**Câu 8.** Tại sao deduplicate thành công một bảng order chưa đủ để cam kết payment/email chỉ xảy ra một lần?

**Câu 9.** Khi `POST` trả `202 Accepted`, client nên lập tức gửi lại POST cho tới khi nhận `201` hay cần xem hợp đồng công việc bất đồng bộ?

**Câu 10.** `Retry-After` có những dạng giá trị nào? Vì sao không retry ngay khi nhận `429`?

**Câu 11.** Idempotency key và `If-Match` khác nhau ở điểm nào?

**Câu 12.** Vì sao auth/authorization vẫn phải được kiểm tra khi server đã có record cho key đó?

**Câu 13.** Những trường hợp nào cần đặt operation state thành `IN_PROGRESS` và cách phục hồi khi instance crash là gì?

**Câu 14.** Khi nào client được tạo key mới dù body giống hệt key cũ?

**Câu 15.** Nêu ít nhất sáu ca test bắt buộc trước khi công bố API `POST` hỗ trợ chống trùng.

### Gợi ý trả lời

1. Vì cùng dữ liệu có thể tương ứng hai đơn hàng độc lập; cần operation identity để tách ý định.
2. Server có thể coi key mới là thao tác mới và tạo order thứ hai dù attempt đầu thành công.
3. Scope theo tenant/account, endpoint/operation/method; fingerprint mô tả input nghiệp vụ cần giữ ổn định theo quy tắc công bố.
4. Hai request có thể cùng nhìn thấy key chưa tồn tại; cần claim nguyên tử, unique constraint và transaction nhất quán.
5. Từ chối theo mã lỗi mismatch đã công bố, không âm thầm tạo order khác hoặc trả kết quả cũ như thể payload khớp.
6. Không, nếu hợp đồng cho phép trả resource hiện có và server chỉ tạo một order logic.
7. Không. TTL là ranh giới bảo đảm; phải đối soát hoặc dùng reference bền vững.
8. Queue/worker/bên thanh toán có thể phát lại side effect; cần outbox, consumer dedup, downstream key và reconciliation.
9. Theo dõi trạng thái theo contract; `202` nghĩa request được nhận nhưng xử lý có thể chưa xong.
10. Số giây không âm hoặc HTTP-date; gửi ngay có thể làm rate limit/overload nặng hơn.
11. Key nhận diện thao tác logic cho dedup; `If-Match` kiểm tra validator trước cập nhật để chống ghi đè.
12. Key không phải credential; bỏ qua auth có thể lộ dữ liệu hoặc cho phép người khác nhận kết quả của tenant khác.
13. Khi claim đã thành công nhưng công việc chưa hoàn tất; cần lease/timeout, transaction và recovery theo thiết kế.
14. Khi người dùng/chương trình bắt đầu **một ý định mới** độc lập, kể cả body giống trước.
15. Ví dụ: retry sau commit mất response, duplicate đồng thời, key khác payload, key hết TTL, cross-tenant, crash tại ranh giới transaction, downstream duplicate, lỗi `429`/`503`, cancellation, body replayability.

## Ghi nhớ

- **`POST` không được HTTP mặc định bảo đảm lũy đẳng.** Hai request giống hệt có thể tạo hai tác dụng nghiệp vụ; read timeout hay `504` không chứng minh server chưa commit.
- **Idempotency key đại diện cho một ý định**, không chỉ một payload. **Giữ nguyên key cho retry cùng thao tác; tạo key mới cho thao tác mới**, dù body giống nhau.
- **Hợp đồng ứng dụng quyết định** scope, fingerprint, TTL, trạng thái đang xử lý/hoàn tất/thất bại, status của duplicate, key thiếu hoặc mismatch và khả năng đối soát.
- **Server phải chống race** bằng claim nguyên tử/transaction/unique constraint, và xem xét crash recovery. Chỉ kiểm tra key rồi mới tạo tài nguyên là không đủ.
- **Dedup ở API không tự bảo vệ toàn workflow.** Payment, queue, email, inventory và webhook cần cơ chế chống lặp hoặc đối soát riêng.
- **Retry vẫn cần ngân sách**, `Retry-After`, backoff, jitter, khả năng replay body và dừng khi caller hủy. Key không làm retry vô hạn trở nên vô hại.
- **Kiểm thử số tác dụng nghiệp vụ cuối** và sự tách biệt giữa các tenant/ý định, không chỉ so HTTP status của hai attempt.

Trong hành trình HTTP, hãy luôn nối **method + URI → request headers/body → idempotency key + scope → claim/transaction phía server → status/response → khả năng mất response → retry/đối soát → tác dụng nghiệp vụ cuối**. Khi các mối liên hệ này đã rõ trong hợp đồng, một lỗi kết nối tạm thời mới có thể được phục hồi mà không biến một lệnh `POST` thành nhiều giao dịch ngoài ý muốn.
