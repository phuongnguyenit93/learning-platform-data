# Lưu kết quả theo khóa và kiểm tra nội dung khi khóa được sử dụng lại

## Mục tiêu bài học

Sau bài học này, bạn có thể:

1. Giải thích vì sao server phải **lưu kết quả xử lý gắn với một khóa chống trùng** thay vì chỉ ghi nhận rằng khóa đã từng xuất hiện.
2. Thiết kế cơ chế nhận diện **cùng một thao tác logic** bằng `Idempotency-Key`, phạm vi (*scope*) và **dấu vân tay request** (*request fingerprint*).
3. Phân biệt **khóa mới**, **khóa cũ với nội dung tương đương**, **khóa cũ với nội dung khác** và **khóa đang xử lý**, rồi chọn hành vi response đúng theo hợp đồng API.
4. Lưu, khôi phục và trả lại **status, dữ liệu và metadata kết quả** mà không vô tình thực thi lại tác dụng nghiệp vụ.
5. Hiểu những yêu cầu về **transaction**, claim khóa nguyên tử, tính nhất quán khi crash, TTL và side effect ở các hệ thống khác.
6. Nêu rõ sự khác nhau giữa **replay kết quả đã lưu**, **trả trạng thái tài nguyên hiện tại** và **thử lại thao tác xử lý thực sự**.
7. Kiểm thử đầy đủ bằng HTTP request–response, `curl`, Java, bảng quyết định và kiểm tra số hiệu ứng nghiệp vụ cuối cùng.

Bài thuộc chương **Thử lại và lũy đẳng** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Module nghiên cứu hành trình HTTP request–response thông qua URL, method, status code, header, body, phiên bản giao thức, kết nối và các cơ chế như cache, redirect, content negotiation, xử lý lỗi truyền tải. Trọng tâm ở đây là **làm sao nhận biết request được gửi lại có thật sự thuộc một thao tác cũ và trả lời nó mà không thực hiện tác dụng đó lần nữa**.

> **Nguyên tắc chính:** Cặp **`(scope, idempotency key)`** dùng để tìm thao tác đã biết; **fingerprint** kiểm tra nội dung có còn tương đương; **trạng thái xử lý và kết quả đã lưu** quyết định trả gì. Chỉ thấy khóa giống nhau **chưa đủ** để mặc định request mới là bản sao hợp lệ.

---

## 1. Bài toán: server đã hoàn tất nhưng response bị thất lạc

Giả sử người dùng xác nhận một đơn đặt hàng. Client gửi:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-op-9ac71b

{"sku":"BOOK-42","quantity":1}
```

Server tạo đơn hàng `#101`, lưu dữ liệu, chuẩn bị trả:

```http
HTTP/1.1 201 Created
Location: /orders/101
Content-Type: application/json
Cache-Control: no-store

{"orderId":101,"state":"CREATED"}
```

Nhưng kết nối bị đóng trước khi client nhận response. Client chỉ thấy **read timeout**. Từ phía client, kết quả của lần gửi đầu **chưa xác định**, chứ không phải chắc chắn thất bại.

Khi client retry cùng `Idempotency-Key` và body, có hai thiết kế khác nhau:

| Cách xử lý | Điều có thể xảy ra | Có đạt mục tiêu chống trùng không? |
| --- | --- | --- |
| **Xử lý lại `POST` từ đầu** | Tạo thêm đơn `#102` | **Không** |
| **Tìm key, xác minh request và trả kết quả đã lưu** | Trả thông tin đơn `#101` | **Có**, nếu không có side effect lặp |
| **Tìm key rồi trả dữ liệu order hiện tại** | Trả thông tin đơn `#101` ở trạng thái mới nhất | Có thể, nếu hợp đồng cho phép |
| **Thấy key cũ và báo lỗi chung** | Không tạo duplicate, nhưng client khó biết kết quả | Chống lặp một phần, trải nghiệm khôi phục chưa tốt |

Để giải quyết đủ bài toán, API phải biết **request đầu có ý định gì**, **đã thực hiện tới đâu**, **kết quả được ghi nhận là gì** và **request hiện tại có thật sự lặp đúng ý định đó không**.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Orders API
    participant I as Idempotency Store
    participant D as Database
    C->>A: POST /orders, key K, payload P
    A->>I: Claim (scope, K), fingerprint(P)
    I-->>A: Key mới, IN_PROGRESS
    A->>D: Tạo order 101
    D-->>A: Commit thành công
    A->>I: Lưu COMPLETED + kết quả order 101
    A--xC: 201 bị thất lạc
    C->>A: Retry POST, cùng key K và payload P
    A->>I: Tìm K, đối chiếu fingerprint
    I-->>A: Khớp, COMPLETED, kết quả order 101
    A-->>C: Trả kết quả order 101, không tạo order mới
```

Sơ đồ diễn đạt **đích thiết kế**. Trong triển khai thật, việc ghi kết quả nghiệp vụ và idempotency record cần được điều phối giao dịch để tránh khoảng hở khi crash, như sẽ phân tích ở các mục sau.

## 2. Vì sao chỉ “ghi key đã sử dụng” là chưa đủ?

Một cách cài đặt sơ sài:

```text
if key chưa tồn tại:
    thực hiện nghiệp vụ
    ghi key = USED
    trả response
else:
    trả "Duplicate request"
```

Cách này có ít nhất ba thiếu sót:

1. **Không biết kết quả nào cần trả:** nếu client mất response `201`, nó không có order ID để tiếp tục.
2. **Không biết nội dung có giống không:** client có thể tái sử dụng key nhưng đổi số lượng/tài khoản đích; trả “duplicate” một cách im lặng sẽ che giấu lỗi nghiêm trọng.
3. **Có khoảng hở giao dịch:** nếu đã tạo order nhưng crash trước khi ghi key, retry có thể tạo order thứ hai.

Một idempotency record hữu ích nên chứa hoặc cho phép xác định:

| Nhóm dữ liệu | Ví dụ | Mục đích |
| --- | --- | --- |
| **Phạm vi** | Tenant A, `POST /orders` | Không lẫn thao tác giữa tài khoản/endpoint |
| **Khóa** | `order-op-9ac71b` | Nhận diện ý định qua nhiều attempt |
| **Request fingerprint** | Digest của nội dung request theo quy tắc xác định | Phát hiện key được dùng lại với nội dung khác |
| **Processing state** | `IN_PROGRESS` / `COMPLETED` | Phân biệt chưa xong với đã xong |
| **Business reference** | `orderId=101` | Truy vấn/đối soát tác dụng |
| **Stored result** | `201`, `Location`, body hoặc dữ liệu đủ để tái tạo | Trả response hữu ích cho retry |
| **Lifetime** | `createdAt`, `expiresAt` | Xác định phạm vi thời gian chống trùng |
| **Recovery metadata** | Phiên bản, lease, attempt owner nếu có | Phục hồi crash và thao tác treo |

Không phải mọi API đều cần lưu **toàn bộ body response**. Có thể lưu **định danh tài nguyên và kết quả nghiệp vụ bất biến**, rồi xây lại response theo hợp đồng. Nhưng nếu API hứa trả lại **chính kết quả đã phát hành lần đầu**, nó phải lưu hoặc khôi phục dữ liệu đủ để giữ lời hứa đó.

## 3. Phân biệt khóa chống trùng với dữ liệu request

Hai khái niệm khác nhau:

- **Idempotency key:** client tạo cho **một thao tác logic** và giữ qua những lần retry của thao tác đó.
- **Fingerprint:** server tạo hoặc kiểm tra từ **nội dung request liên quan đến ý định**, để biết có đang dùng lại key cho cùng dữ liệu hợp lệ không.

Ví dụ:

```text
Ý định A: đặt một cuốn BOOK-42
    key K1, payload {"sku":"BOOK-42","quantity":1}

Retry của A:
    key K1, payload giống A -> có thể khớp

Ý định B: đặt thêm một cuốn BOOK-42
    key K2, payload giống A -> thao tác mới hợp lệ

Lỗi client:
    key K1, payload {"sku":"BOOK-42","quantity":2}
    -> key cũ, nội dung đã thay đổi
```

Một **hash của body** không thay thế được operation key: hai đơn hàng khác nhau có thể có JSON giống hệt. Ngược lại, operation key không thay thế fingerprint: nó không chứng minh client đã gửi cùng dữ liệu.

### Bảng bốn trường hợp nền tảng

| Key | Nội dung/fingerprint | Trạng thái key trong storage | Hướng xử lý |
| --- | --- | --- | --- |
| Mới | Payload hợp lệ | Chưa có | Claim và thực hiện một thao tác mới |
| Cũ | **Khớp** | `COMPLETED` | Trả kết quả đã lưu hoặc theo chính sách duplicate |
| Cũ | **Khớp** | `IN_PROGRESS` | Không chạy song song; báo đang xử lý/đợi |
| Cũ | **Không khớp** | Bất kỳ trạng thái đã claim | Từ chối dùng key cho ý định khác |

Status HTTP cụ thể của từng hàng là **phần hợp đồng ứng dụng**, không có một bảng status duy nhất áp dụng bắt buộc cho tất cả endpoint.

## 4. Scope: cùng một key phải được hiểu trong phạm vi nào?

Một key như `order-op-9ac71b` không có nghĩa toàn bộ hệ thống chỉ được sử dụng nó đúng một lần trong mọi hoàn cảnh.

Ví dụ hai tenant cùng gửi:

```text
Tenant A -> POST /orders, key K
Tenant B -> POST /orders, key K
```

Nếu storage tra cứu chỉ bằng `K`, request B có thể nhìn thấy kết quả của A, gây **lộ dữ liệu hoặc chặn nhầm thao tác**.

Một mô hình scope thường dùng:

```text
scope = authenticatedTenant + ":" + operationName
lookupKey = (scope, idempotencyKey)
```

Ví dụ:

```text
("tenant-A:POST:/orders", "order-op-9ac71b")
```

### Scope có thể bao gồm những gì?

| Yếu tố | Khi nào nên tính đến? |
| --- | --- |
| Tenant hoặc account đã xác thực | Hầu như luôn quan trọng cho API nhiều khách hàng |
| User ID | Nếu key được định nghĩa ở cấp từng người dùng |
| Method + endpoint/operation | Khi cùng key ở hai thao tác khác nhau phải độc lập |
| API version | Khi schema hoặc ý nghĩa nghiệp vụ thay đổi giữa version |
| Business entity / merchant | Khi payment/order key cần giới hạn theo đối tác/tài khoản |
| Region hoặc service | Khi có nhiều vùng xử lý và đồng bộ storage |
| Môi trường staging/production | Không được lẫn dữ liệu giữa môi trường |

Không có công thức scope chung bắt buộc. Cần **định nghĩa bằng hợp đồng**, dùng nhất quán ở nơi tạo key, lưu bản ghi, tra cứu duplicate và đối soát.

**Đặc biệt:** Không coi idempotency key là **authorization token**. Retry vẫn phải qua xác thực, phân quyền và kiểm tra quyền xem kết quả. Key được đoán ra không được phép làm lộ order hoặc transaction của người khác.

## 5. Fingerprint: so sánh byte hay so sánh ý nghĩa?

Giả sử request đầu:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: K-1001

{"sku":"BOOK-42","quantity":1}
```

Lần retry:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: K-1001

{"quantity":1,"sku":"BOOK-42"}
```

Hai JSON có thứ tự field khác nhau nhưng có thể diễn đạt **cùng một đối tượng JSON**. Chúng **không giống từng byte**.

Server phải chọn rõ một trong những cách so khớp:

| Chiến lược | Điều được so | Hệ quả |
| --- | --- | --- |
| **Raw-byte fingerprint** | Hash byte body thực tế | Đơn giản, nhưng khác whitespace/thứ tự field cũng có thể bị coi khác |
| **Canonical JSON fingerprint** | JSON parse và chuẩn hóa theo quy tắc xác định | Có thể coi biểu diễn khác byte nhưng tương đương là cùng request |
| **Business-input fingerprint** | Tập trường có ý nghĩa nghiệp vụ đã được chuẩn hóa | Bỏ qua metadata vô nghĩa, nhưng dễ sai nếu thiếu trường quan trọng |
| **Explicit operation reference** | Một mã nghiệp vụ bất biến kèm ràng buộc input | Hữu ích khi có định danh độc lập; vẫn cần chính sách payload mismatch |

### Raw-byte fingerprint

Ví dụ server hash byte body nhận được:

```text
body1 = {"sku":"BOOK-42","quantity":1}
body2 = {"quantity":1,"sku":"BOOK-42"}

Hash(body1) != Hash(body2) trong phần lớn trường hợp
```

Đây là một chính sách **nghiêm ngặt và dễ xác định** nếu hợp đồng yêu cầu retry phải gửi đúng byte ban đầu.

### Canonical JSON fingerprint

Nếu muốn coi hai JSON trên tương đương, server cần một quy trình chuẩn hóa rõ:

1. Parse JSON bằng parser được chọn.
2. Từ chối cú pháp lỗi và các trường hợp không hợp lệ theo schema.
3. Chuẩn hóa thứ tự object key theo quy tắc.
4. Định nghĩa cách biểu diễn số, Unicode, null, trường vắng mặt và dữ liệu nested.
5. Giữ **thứ tự mảng** khi thứ tự có ý nghĩa.
6. Serialize ra dạng canonical đã quy định.
7. Hash các byte canonical cùng những thuộc tính request bắt buộc.

**Không tự giả định mọi serializer JSON đều có cùng canonical form.** Các trường hợp như `1` và `1.0`, Unicode có nhiều dạng biểu diễn hoặc object trùng key cần chính sách cụ thể để tránh hai ngôn ngữ/libraries hiểu khác nhau.

### Business-input fingerprint

Một API order có thể chọn fingerprint từ:

```text
tenant = A
operation = create-order
sku = BOOK-42
quantity = 1
currency = VND
shippingDestination = ...
pricingContext = ...
```

Nhưng nếu bỏ quên trường làm thay đổi số tiền, địa chỉ giao hàng, người nhận hoặc phương thức thanh toán, server có thể **xác nhận sai rằng hai thao tác khác nhau là trùng**. Business-input fingerprint phải dựa trên **schema và ràng buộc nghiệp vụ**, không chỉ dựa vào vài trường tiện lấy.

## 6. Những thành phần request nào phải đi vào so khớp?

Không phải mọi header đều ảnh hưởng đến ý định; nhưng cũng không thể chỉ hash mỗi body trong mọi API.

| Thành phần | Có thể ảnh hưởng ý định không? | Gợi ý thiết kế |
| --- | --- | --- |
| HTTP method | Có | Bảo vệ theo operation/method |
| Target URI/path | Có | Tránh cùng key cho hai endpoint tạo khác loại resource |
| Query parameter nghiệp vụ | Có | Bao gồm hoặc chuẩn hóa đúng quy tắc |
| Request body | Thường có | Kiểm tra bằng fingerprint |
| `Content-Type` | Có thể | Media type/schema quyết định cách diễn giải byte |
| `Content-Encoding` | Có thể | Chọn chính sách hash byte nén hay dữ liệu sau giải mã |
| `API-Version` (nếu ứng dụng tự quy định) | Có | Tránh nhầm cùng byte với schema khác |
| Thông tin user/tenant đã xác thực | Có | Đưa vào **scope**, không tin header client tự khai |
| `Accept` | Thường liên quan **định dạng response** | Cần chính sách replay/negotiation; không mặc định là payload nghiệp vụ |
| `Accept-Language` | Có thể đổi cách diễn đạt response | Phải quyết định trả bản snapshot hay xây lại |
| `Date`, trace ID, request ID | Thường không định nghĩa ý định | Không nên làm fingerprint khác chỉ vì metadata mỗi attempt |
| `Authorization` token string | Có liên quan quyền, không nên hash token như payload ý định | Xác thực lại; dùng principal/scope ổn định |

### `Content-Encoding` gây một lựa chọn quan trọng

Client có thể gửi JSON giống nội dung sau giải nén, nhưng một lần gửi không nén, lần khác gửi gzip.

- Hash **wire bytes** sẽ cho kết quả khác.
- Hash **decoded representation data** có thể coi chúng tương đương.

Server phải chọn quy tắc. Nếu request có content coding mà server **không hỗ trợ**, cần xử lý phù hợp như `415 Unsupported Media Type` trước khi nhận diện nội dung đã được chuẩn hóa. Không tùy tiện giải mã dữ liệu không đáng tin mà bỏ qua giới hạn kích thước/độ sâu/CPU.

### Thay đổi `Accept` khi retry

Giả sử request đầu muốn response JSON, retry muốn HTML. Thao tác tạo order **có thể cùng ý định**, nhưng **response representation khác**.

API cần chọn một trong những chính sách rõ ràng:

1. **Replay snapshot của response gốc:** yêu cầu client giữ những header thương lượng liên quan ổn định; nếu khác, báo lỗi hợp đồng hoặc công bố rằng snapshot gốc được trả lại.
2. **Khôi phục kết quả nghiệp vụ rồi render response mới:** không tạo order nữa, nhưng chọn media type/ngôn ngữ theo request mới.
3. **Chỉ trả resource reference:** client dùng `GET` để thương lượng biểu diễn sau đó.

Không trả body/`Content-Type` mâu thuẫn. **Lưu kết quả theo key không miễn trừ nghĩa vụ đọc đúng `Accept`, `Content-Type`, `Content-Language`, `Content-Encoding` và chính sách cache**.

## 7. Thiết kế bảng lưu trạng thái và kết quả

Một record tham khảo:

| Trường | Kiểu khái niệm | Ý nghĩa |
| --- | --- | --- |
| `scope` | Chuỗi / structured ID | Phạm vi riêng của thao tác |
| `idem_key` | Chuỗi | Khóa client gửi |
| `request_fingerprint` | Digest | Xác minh request lặp |
| `fingerprint_version` | Số hoặc tên thuật toán | Tránh thay quy tắc canonicalization âm thầm |
| `state` | Enum | `IN_PROGRESS`, `COMPLETED`, `FAILED_FINAL`, `UNKNOWN` ... |
| `business_ref` | ID | Order ID, payment reference, job ID |
| `stored_status` | HTTP status | Phục vụ chính sách response replay |
| `stored_content_type` | Media type | Mô tả body được lưu |
| `stored_location` | URI | Giúp client đến tài nguyên đã tạo |
| `stored_result` | Dữ liệu/ảnh chụp kết quả | Body hoặc dữ liệu tái dựng |
| `created_at` | Thời điểm | Theo dõi lifecycle |
| `completed_at` | Thời điểm | Bắt đầu TTL nếu policy dùng mốc này |
| `expires_at` | Thời điểm | Giới hạn thời gian chống trùng |
| `lease_until` | Thời điểm tùy chọn | Phục hồi thao tác bị treo |

Ràng buộc tối thiểu:

```sql
UNIQUE (scope, idem_key)
```

Bảng lưu này là **idempotency store của ứng dụng**, **không phải HTTP cache thông thường**. Header `Cache-Control: no-store` có thể ngăn HTTP cache lưu response nhưng không tự cấm ứng dụng lưu bản ghi giao dịch nội bộ cần thiết theo hợp đồng và chính sách bảo mật/lưu giữ dữ liệu.

### Hai invariant cần bảo vệ

**Invariant 1 — không đổi ý định dưới cùng khóa:**

```text
Trong một scope và thời hạn hiệu lực:
    key K đã gắn fingerprint F
    thì request K với fingerprint G != F
    không được lặng lẽ dùng kết quả của F
    hoặc bắt đầu tác dụng nghiệp vụ mới như retry của F.
```

**Invariant 2 — một tác dụng đã commit không bị làm lại do duplicate:**

```text
Trong phạm vi bảo đảm của API:
    một (scope, K) hợp lệ tương ứng tối đa
    một thao tác tạo tác dụng nghiệp vụ dự định.
```

Invariant thứ hai **không tự đến từ unique key**; cần liên kết transaction, recovery và downstream side effect.

## 8. State machine: khóa mới, đang xử lý, hoàn tất, thất bại

Một mô hình state có thể là:

```mermaid
stateDiagram-v2
    [*] --> IN_PROGRESS: Claim key mới
    IN_PROGRESS --> COMPLETED: Commit nghiệp vụ và kết quả
    IN_PROGRESS --> FAILED_FINAL: Thất bại cuối theo contract
    IN_PROGRESS --> UNKNOWN: Cần đối soát sau lỗi không xác định
    UNKNOWN --> COMPLETED: Tìm thấy kết quả đã commit
    UNKNOWN --> FAILED_FINAL: Xác nhận không thể hoàn tất
    COMPLETED --> [*]: Hết thời hạn lưu, sau khi kiểm soát retention
    FAILED_FINAL --> [*]: Hết thời hạn lưu
```

**Đây là state machine minh họa**, không phải mọi API phải có đủ các trạng thái. Một thiết kế khác có thể dùng `RECEIVED`, `PROCESSING`, `SUCCEEDED`, `FAILED` hoặc thêm `CANCELLED`.

### Tại sao cần state?

Nếu chỉ ghi key sau khi xử lý hoàn tất:

```text
Request A: key K chưa tồn tại, bắt đầu tạo order
Request B: key K chưa tồn tại, cũng bắt đầu tạo order
```

Hai attempt có thể gây hai tác dụng **trước khi một bản ghi kết quả được lưu**.

Vì vậy cần **claim key nguyên tử trước khi thực hiện tác dụng**, và những request trùng đến trong thời gian đó phải nhìn thấy trạng thái `IN_PROGRESS`.

### Ma trận theo trạng thái

| Trạng thái record | Fingerprint khớp? | Phản hồi hướng client |
| --- | --- | --- |
| Chưa có | — | Claim và xử lý lần đầu |
| `IN_PROGRESS` | Có | Báo đang xử lý/đợi trong giới hạn; **không chạy nghiệp vụ lần thứ hai** |
| `IN_PROGRESS` | Không | Từ chối mismatch |
| `COMPLETED` | Có | Replay result hoặc trả current-resource theo policy |
| `COMPLETED` | Không | Từ chối mismatch |
| `FAILED_FINAL` | Có | Replay lỗi cuối hoặc theo quy tắc retry sau thất bại |
| `UNKNOWN` | Có | Đối soát/tra cứu, không vô điều kiện khởi tạo xử lý mới |
| Bản ghi hết hạn | — | Hợp đồng xác định cách xử lý; có thể bị xem là thao tác mới |

Một trường `FAILED` quá chung có thể che mất khác biệt giữa **thất bại trước khi có tác dụng** và **thất bại khi chưa chắc side effect có xảy ra hay không**. Với thanh toán, hai trường hợp cần đường phục hồi khác nhau.

## 9. Atomic claim và kiểm tra nội dung trong cùng quyết định

Mẫu sai:

```text
read key K
if not found:
    process order
    write key K
```

Khi hai request chạy đồng thời, cả hai có thể thấy `K` chưa tồn tại. Đó là lỗi *check-then-act*.

Mẫu đúng về ý tưởng:

1. Xác thực request và quyết định scope.
2. Validate request ở mức đủ để tính fingerprint theo contract.
3. Thử **claim `(scope, K)` nguyên tử** bằng unique constraint/transaction.
4. Nếu claim thành công, request này có quyền thực hiện nghiệp vụ.
5. Nếu claim thất bại vì key đã có, **đọc record đã tồn tại**, so khớp fingerprint rồi xử lý theo state; không thực hiện tác dụng trước bước so khớp.
6. Commit kết quả nghiệp vụ và record kết quả nhất quán.
7. Trả response cho client.

### Pseudocode

```text
handlePost(request):
    principal = authenticate(request)
    authorize(principal, operation)
    validateRequiredIdempotencyKey(request)

    scope = resolveScope(principal, request.method, request.target)
    decoded = validateAndDecode(request)
    fingerprint = fingerprintAccordingToContract(decoded, request)

    record, claimed = atomicClaimOrLoad(scope, key, fingerprint)

    if not claimed:
        if record.fingerprint != fingerprint:
            return contractError(KEY_PAYLOAD_MISMATCH)

        if record.state == COMPLETED:
            return replayOrRebuildResponse(record, request)

        if record.state == IN_PROGRESS:
            return contractResponse(OPERATION_IN_PROGRESS)

        return handleKnownFailureOrUnknown(record)

    result = executeBusinessOperationWithRecovery(scope, key, decoded)
    commitResultAndIdempotencyRecord(result)
    return buildInitialResponse(result)
```

Các hàm trên là **mô hình khái niệm**, không phải thư viện chuẩn. Đặc biệt, bước `atomicClaimOrLoad` phải chống race và không được trả cho request khác dữ liệu sai tenant.

### Thứ tự validation có thể khác nhau

Một API có thể từ chối JSON sai cú pháp trước khi claim key. API khác có thể ghi nhận một số lỗi cuối để replay. Quan trọng là **hợp đồng nói rõ lỗi nào làm tiêu thụ key**, và không cho phép cùng key làm hai tác dụng khác nhau vì thay đổi cách validation giữa các lần thử.

## 10. Transaction: khi nào kết quả phải được lưu cùng tác dụng nghiệp vụ?

Xem ba mốc:

```text
A. Claim key K = IN_PROGRESS
B. Commit order 101
C. Lưu K = COMPLETED, orderId=101, response
D. Gửi HTTP response
```

Nếu crash giữa **B và C**, server đã tạo order nhưng key vẫn `IN_PROGRESS`. Một worker phục hồi ngây thơ có thể chạy lại nghiệp vụ và tạo order `102`.

### Khi cùng một database có thể dùng chung transaction

Một thiết kế thường cân nhắc:

```text
BEGIN TRANSACTION

    claim/lock idempotency record K
    kiểm tra fingerprint, trạng thái

    INSERT order với operation reference duy nhất
    UPDATE idempotency record:
        state = COMPLETED
        business_ref = orderId
        stored_result = ...

COMMIT
```

Nếu phần ghi order và cập nhật record cùng transaction và các ràng buộc phù hợp, sau crash cơ sở dữ liệu có thể bảo đảm **hoặc cả hai được commit, hoặc cả hai không**. Tuy nhiên, việc **claim/đánh dấu `IN_PROGRESS`** qua nhiều transaction để client khác nhìn thấy trạng thái vẫn cần protocol phục hồi đúng khi crash và timeout.

Một ràng buộc nghiệp vụ phụ:

```sql
UNIQUE (tenant_id, operation_reference)
```

có thể bảo vệ thêm trước trường hợp nhiều worker cố tạo cùng operation. Kiểu schema này chỉ là ví dụ, phải chọn đúng định danh theo nghiệp vụ.

### Không giữ transaction database chờ dịch vụ ngoài vô hạn

Nếu xử lý order cần gọi payment provider, không nên giữ transaction database mở trong nhiều giây/phút chỉ để bao quanh một HTTP call bên ngoài. Database transaction thông thường **không làm side effect của nhà cung cấp ngoài rollback cùng**.

Với workflow phân tán, có thể cần:

- Transactional outbox cho sự kiện cần phát.
- Downstream idempotency key/reference khi gọi payment provider.
- Inbox/consumer dedup khi xử lý event có thể được phát lại.
- State machine và khả năng đối soát.
- Chính sách timeout/retry từng bước có giới hạn.

**Một kết quả được lưu trong DB không tự cam kết mọi email, payment hoặc webhook chỉ xảy ra một lần.**

## 11. Lưu kết quả như thế nào: snapshot hay reference?

Hai chiến lược phổ biến:

### Chiến lược A — Lưu ảnh chụp response (*response snapshot*)

Record có thể lưu:

```text
status = 201
Location = /orders/101
Content-Type = application/json
body = {"orderId":101,"state":"CREATED"}
```

Khi duplicate hợp lệ đến, server trả lại những phần được contract bảo đảm, không chạy lại `createOrder`.

**Ưu điểm:**

- Dễ tái hiện kết quả client lẽ ra đã nhận.
- Có thể bảo đảm các trường như ID, tổng tiền tại thời điểm tạo không đổi.
- Dễ trả lại response cho một lần retry bị mất kết nối.

**Cần cẩn trọng:**

- Không nhất thiết lưu/replay mọi HTTP header y nguyên. `Date`, trace ID, connection headers và những header phụ thuộc từng attempt có thể cần tạo lại.
- `Content-Length` phải phản ánh byte response gửi **ở lần này**.
- `Content-Encoding` phải khớp byte body đã mã hóa thực sự.
- `Set-Cookie`, dữ liệu xác thực và thông tin nhạy cảm cần chính sách riêng; không vô điều kiện phát lại snapshot đã cũ.
- Response snapshot có thể không còn phản ánh **trạng thái hiện tại** của order sau nhiều phút.
- Việc lưu body quá lớn có thể gây chi phí và rủi ro dữ liệu; cần giới hạn dung lượng/retention.

### Chiến lược B — Lưu business reference rồi xây response mới

Record lưu:

```text
state = COMPLETED
business_ref = orderId 101
result_version = v1
```

Khi retry, server:

1. Tìm record của `(scope, K)`.
2. Kiểm tra fingerprint.
3. **Không thực hiện lại tạo order**.
4. Truy vấn order `101` và tạo response theo hợp đồng.

Response có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"orderId":101,"state":"SHIPPED"}
```

Nếu ban đầu trả `201` với `state="CREATED"` nhưng nay order đã `SHIPPED`, việc trả trạng thái hiện tại có thể đúng **nếu contract công bố rõ duplicate trả current resource**, không hứa replay snapshot.

**Đừng gọi đây là “replay nguyên response ban đầu”** vì status và nội dung có thể thay đổi.

### Chiến lược C — Lưu domain result bất biến để tái dựng

Một phương án trung gian:

- Lưu ID order, thời điểm tạo, tổng tiền đã chốt và các trường kết quả bất biến.
- Dùng template/serializer được định phiên bản để xây lại response.
- Không chứa body snapshot lớn, nhưng vẫn bảo đảm ý nghĩa kết quả ban đầu.

Cách nào phù hợp phụ thuộc mức độ ổn định của schema, chi phí lưu trữ, khả năng khôi phục và lời hứa với client.

## 12. Hai HTTP response khác status vẫn có thể tương ứng một kết quả nghiệp vụ

Lần đầu:

```http
HTTP/1.1 201 Created
Location: /orders/101
Content-Type: application/json

{"orderId":101,"state":"CREATED"}
```

Khi retry:

- Nếu hợp đồng **replay snapshot**, server có thể trả lại `201 Created` và thông tin tương tự.
- Nếu hợp đồng **current-resource**, server có thể trả `200 OK` và trạng thái hiện tại của order `101`.
- Nếu operation đang chạy, server có thể trả status đang chờ hoặc lỗi trùng đang xử lý do API quy định.

| Lần đầu | Retry | Có nhất thiết tạo hai order không? |
| --- | --- | --- |
| `201` | `201` | **Không**: có thể replay đúng kết quả cũ |
| `201` | `200` | **Không**: có thể trả resource đã có |
| Không nhận response vì timeout | `201` | **Không**: kết quả đầu có thể đã commit |
| Không nhận response vì timeout | `409` đang xử lý | **Không**: request trước có thể vẫn chạy |
| `201` | `422` do payload mismatch | Không nhất thiết tạo thêm order; báo lỗi sử dụng key |
| `201` | `201` nhưng order ID **khác** | **Đáng nghi**: cần kiểm tra duplicate effect |

**Status bằng nhau không chứng minh không lặp, status khác nhau không chứng minh có lặp.** Hãy quan sát `business_ref` và các side effects.

## 13. Duplicate đang xử lý: không trả lại “kết quả thành công” giả định

Nếu request đầu đang xử lý, server chưa có kết quả cuối để replay.

Ví dụ:

```mermaid
sequenceDiagram
    participant A as Attempt 1
    participant B as Retry
    participant S as Server
    participant I as Idempotency Store
    A->>S: POST K P
    S->>I: Claim K
    I-->>S: IN_PROGRESS
    B->>S: POST K P
    S->>I: Read K, fingerprint matches
    I-->>S: IN_PROGRESS
    S-->>B: 409 hoặc 202 theo hợp đồng, không xử lý lần 2
    S->>I: Commit COMPLETED, order 101
    S-->>A: 201 order 101
    B->>S: Theo dõi trạng thái hoặc retry an toàn
    S-->>B: Kết quả order 101
```

### Hai hướng hợp đồng

**Hướng 1: trả xung đột đang xử lý**

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "title": "Operation in progress",
  "status": 409,
  "code": "IDEMPOTENCY_IN_PROGRESS"
}
```

**Hướng 2: dùng workflow bất đồng bộ**

```http
HTTP/1.1 202 Accepted
Location: /operations/op-101
Content-Type: application/json

{"operationId":"op-101","state":"IN_PROGRESS"}
```

Với `202`, contract phải thực sự có một công việc đã được nhận để xử lý và một cách tra cứu trạng thái nếu công bố `Location` như trên. Không coi `202` là “xong” và không gửi lại một POST mới chỉ để hỏi kết quả.

**Không có một status chung bắt buộc cho `IN_PROGRESS`** trong mọi API. Client phải dùng mã lỗi/metadata và quy trình được công bố, tránh retry vô hạn một `409` bất kỳ.

## 14. Cùng key nhưng payload khác: lỗi phải được phát hiện trước khi replay

Lần đầu:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-op-9ac71b

{"sku":"BOOK-42","quantity":1}
```

Retry sai:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-op-9ac71b

{"sku":"BOOK-42","quantity":2}
```

Nếu server chỉ thấy key cũ rồi trả kết quả order `101`, client có thể tin nhầm đơn `quantity=2` đã được tạo. Đó là lỗi âm thầm nguy hiểm.

Một API minh họa có thể trả:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Idempotency key payload mismatch",
  "status": 422,
  "code": "KEY_PAYLOAD_MISMATCH",
  "detail": "Khóa này đã gắn với một nội dung request khác."
}
```

Một API khác có thể chọn `409 Conflict`, tùy hợp đồng. **Không áp đặt rằng `422` bắt buộc** mỗi khi key được dùng lại với payload khác.

### Phải so khớp trước khi trả kết quả

Thứ tự quyết định:

```text
Tìm K trong scope
    |
    +-- Không có: xử lý theo đường key mới
    |
    +-- Có:
          so khớp fingerprint
              |
              +-- Khác: báo lỗi mismatch
              |
              +-- Khớp:
                    xét state và kết quả đã lưu
```

Cần bảo vệ việc đọc trạng thái và quyết định xử lý khỏi race. Không nên có khoảng thời gian giữa đọc fingerprint và việc chạy tác dụng nghiệp vụ làm một request khác có thể thay đổi owner/state không được kiểm soát.

### Nếu key đã hết hạn thì sao?

Khi record đã bị xóa theo TTL, server **có thể không còn fingerprint gốc để so khớp**. Do đó không được nói “cùng key khác payload luôn bị phát hiện mãi mãi”. Hợp đồng phải quy định retention và cách xử lý retry muộn.

## 15. Lỗi trước khi xử lý và lỗi sau khi đã có tác dụng: có lưu response lỗi không?

Một thiết kế không nên đánh đồng mọi lỗi HTTP.

### A. Lỗi không vượt qua validation

Ví dụ:

- `400 Bad Request` do JSON sai cú pháp.
- `415 Unsupported Media Type` do request content coding/media type không được hỗ trợ.
- `401 Unauthorized` hoặc `403 Forbidden` do xác thực/quyền.
- `422` do dữ liệu nghiệp vụ không hợp lệ trước khi thực thi tác dụng.

API có thể chọn **không claim key** cho những request bị từ chối trước khi bắt đầu nghiệp vụ, hoặc **lưu kết quả lỗi cuối** để replay; quan trọng là quy định và thực hiện thống nhất.

Không được lưu/mở rộng kết quả lỗi theo cách bỏ qua xác thực lại hoặc giúp user khác truy cập bản ghi của tenant trước.

### B. Thất bại tạm thời trước khi tạo tác dụng

Giả sử server trả `503 Service Unavailable` khi chưa nhận xử lý. Client có thể đợi theo `Retry-After` rồi thử lại cùng key, nếu API cho phép.

Nếu mọi response `503` đều bị lưu mãi và replay thành `503`, cơ chế retry có thể **không bao giờ tận dụng được việc server đã hồi phục**. Một hợp đồng có thể quyết định những thất bại transient chưa tạo tác dụng **không được coi là kết quả cuối cần replay**.

### C. Lỗi sau khi đã commit

Giả sử order đã được tạo, nhưng server gặp lỗi khi gửi email hoặc dựng response rồi trả `500`. Replay một `500` mà không cung cấp cách đối soát có thể làm client tưởng nghiệp vụ thất bại, dù order tồn tại.

Hợp đồng tốt cần lưu **business reference và trạng thái tác dụng** để lần sau có thể khôi phục hoặc báo kết quả chính xác, không chạy lại tạo order.

### D. Kết quả ngoài hệ thống không xác định

Gọi payment provider timeout: server không biết tiền đã bị trừ chưa. Đừng đánh dấu `FAILED` rồi cho retry như một giao dịch mới nếu chưa tra cứu provider. Dùng trạng thái `UNKNOWN` hoặc `RECONCILING`, transaction reference và quy trình xác minh phù hợp.

### Bảng gợi ý

| Tình huống | Có nên lưu như kết quả cuối? | Khuyến nghị |
| --- | --- | --- |
| JSON sai, chưa claim key | Tùy contract | Trả lỗi validation, nêu key có bị tiêu thụ hay không |
| `503` trước khi bắt đầu xử lý | Thường không như kết quả nghiệp vụ cuối | Cho retry theo backoff và hợp đồng |
| `201` sau commit order | **Có kết quả/ID cần giữ** | Replay hoặc current-resource theo policy |
| `500` sau commit order | Không chỉ lưu “500” rồi quên order | Lưu reference/đối soát trạng thái |
| Payment provider timeout | Chưa thể kết luận | Giữ trạng thái đối soát, không charge lần hai |
| Duplicate đang xử lý | Không có kết quả cuối để replay | Đợi, `409` hoặc `202` theo contract |
| Mismatch fingerprint | Không phải duplicate hợp lệ | Trả lỗi, không dùng lại kết quả cũ |

## 16. Java: tạo fingerprint nhất quán từ dữ liệu request

Ví dụ sau minh họa một **fingerprint của raw-byte request** bằng HMAC-SHA-256 trong Java. Nó không tự thay thế idempotency record hay transaction. HMAC giúp hạn chế khả năng suy đoán nội dung qua digest nếu secret được quản lý an toàn.

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import java.util.Locale;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public class RequestFingerprint {
    private static void updatePart(Mac mac, byte[] part) {
        // Length prefix tránh mơ hồ khi nối nhiều thành phần.
        byte[] len = ByteBuffer.allocate(4)
            .putInt(part.length)
            .array();
        mac.update(len);
        mac.update(part);
    }

    static String fingerprint(
            byte[] secret,
            String operation,
            String contentType,
            byte[] rawBody) throws Exception {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));

        updatePart(mac, operation.getBytes(StandardCharsets.UTF_8));
        updatePart(mac, contentType.toLowerCase(Locale.ROOT)
            .getBytes(StandardCharsets.UTF_8));
        updatePart(mac, rawBody);

        return HexFormat.of().formatHex(mac.doFinal());
    }

    public static void main(String[] args) throws Exception {
        // Demo: trong production lấy secret từ secret manager,
        // không hardcode hoặc ghi ra log.
        byte[] secret = "demo-secret-32-bytes-not-for-prod"
            .getBytes(StandardCharsets.UTF_8);

        byte[] body1 = "{\"sku\":\"BOOK-42\",\"quantity\":1}"
            .getBytes(StandardCharsets.UTF_8);
        byte[] body2 = "{\"sku\":\"BOOK-42\",\"quantity\":2}"
            .getBytes(StandardCharsets.UTF_8);

        String f1 = fingerprint(
            secret, "POST:/orders", "application/json", body1
        );
        String f2 = fingerprint(
            secret, "POST:/orders", "application/json", body2
        );

        System.out.println("Body 1 fingerprint: " + f1);
        System.out.println("Body 2 fingerprint: " + f2);
        System.out.println("Equal? " + f1.equals(f2));
    }
}
```

Đoạn mã dùng `HexFormat` (Java 17+) và thư viện chuẩn Java. Với hai body có quantity khác nhau, fingerprint sẽ khác.

### Những giới hạn bắt buộc hiểu

- Đây là **so sánh raw bytes**, không canonicalize JSON. Hai JSON cùng nghĩa nhưng thứ tự trường khác nhau có thể cho fingerprint khác.
- Trường `operation` và `Content-Type` là **input do code gọi cung cấp**; trong hệ thống thật phải lấy từ route/metadata đã xác thực và chuẩn hóa theo policy.
- Scope như tenant/account nên là một phần định danh record, không dựa vào chuỗi tenant do client tự khai.
- Secret minh họa **không an toàn cho production**. Phải lấy từ secret manager, thay đổi có kiểm soát, và tính đến khả năng đọc lại fingerprint đã lưu khi xoay khóa.
- Cần giới hạn kích thước body, parse và validation trước khi hash theo policy; không đọc vô hạn dữ liệu từ client.
- Hash không thay thế đối chiếu business fields khi schema thay đổi hoặc có metadata ảnh hưởng ý định.
- HMAC digest **không được xem là authorization token** và không nên cung cấp cho người gọi như bằng chứng sở hữu thao tác.

### Version hóa thuật toán fingerprint

Nếu phiên bản đầu tính fingerprint từ raw bytes, rồi bản sau đổi sang canonical JSON, cùng request có thể tạo digest khác. Để tránh từ chối sai những retry đang trong thời hạn lưu, nên giữ:

```text
fingerprint_version = "raw-v1"
request_fingerprint = HMAC(...)
```

Khi tìm record cũ, server dùng đúng thuật toán/version tương ứng để so khớp hoặc có một lộ trình chuyển đổi được kiểm soát. **Không đổi thuật toán âm thầm** trong khi những key cũ còn có hiệu lực.

## 17. Java `HttpClient`: client gửi lại cùng key và payload

Ví dụ dưới đây **chỉ cho API thử nghiệm đã công bố bảo đảm deduplication**. Đoạn mã dựng một request có key ổn định và cho thấy cách giữ nguyên dữ liệu qua các attempt; không tự động gửi lại vô hạn.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;

public class OrderClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        // Sinh đúng một lần cho một thao tác logic.
        String operationKey = UUID.randomUUID().toString();
        String json = "{\"sku\":\"BOOK-42\",\"quantity\":1}";

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:8080/orders"))
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .header("Idempotency-Key", operationKey)
            .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Operation key: " + operationKey);
        System.out.println("Body: " + response.body());

        // Nếu response thất lạc:
        // - chỉ retry khi API thật sự hỗ trợ chống trùng,
        // - cùng key và cùng payload,
        // - còn TTL, retry budget và deadline,
        // - hoặc tra cứu trạng thái/đối soát.
        //
        // Đừng tạo UUID mới chỉ vì lần gửi đầu timeout.
    }
}
```

Mã cố tình **không tự động retry một `POST` chưa biết kết quả**, vì lớp HTTP client **không có cách bảo đảm server thật sự đã triển khai deduplication**. Trên production, việc retry phải dựa vào **hợp đồng endpoint** và xử lý status/transport có giới hạn.

## 18. Hợp đồng API mẫu: quyết định rõ kết quả cho từng trường hợp

Một hợp đồng có thể viết như sau cho endpoint giả định `POST /orders`:

| Hạng mục | Quy định minh họa |
| --- | --- |
| Method và URI | `POST /orders` |
| Request media type | `application/json` |
| Header chống trùng | `Idempotency-Key` bắt buộc |
| Phạm vi key | Tenant + operation + key |
| Fingerprint | Canonical JSON theo thuật toán/version đã công bố |
| Trường tham gia fingerprint | SKU, quantity, currency, delivery target và tham số nghiệp vụ |
| TTL | Ít nhất 24 giờ kể từ `COMPLETED` |
| Trạng thái đang xử lý | `IN_PROGRESS`, duplicate trả `409` có mã `OPERATION_IN_PROGRESS` |
| Thành công lần đầu | `201 Created`, `Location` + JSON order |
| Duplicate đã hoàn tất | Replay `201`, `Location` và JSON kết quả ban đầu |
| Key cũ, fingerprint khác | `422` có mã `KEY_PAYLOAD_MISMATCH` |
| Thiếu key | `400` có mã `IDEMPOTENCY_KEY_REQUIRED` |
| JSON cú pháp sai | `400`, xử lý trước claim key |
| Media type không hỗ trợ | `415`, xử lý trước claim key |
| Lỗi tạm thời chưa tạo side effect | Cho phép retry cùng key theo chính sách |
| Kết quả không chắc chắn | Truy vấn `GET /operations/{id}` nếu API thực sự cung cấp |
| Trạng thái sau TTL | Không bảo đảm nhận diện retry; client phải đối soát |
| Bảo mật | Xác thực lại mọi request, không truy cập kết quả cross-tenant |
| Cache HTTP | Response chứa thông tin order dùng `Cache-Control: no-store` theo policy ví dụ |

Đây **không phải bộ quy tắc HTTP áp dụng mặc định**. Một API khác có thể sử dụng fingerprint raw bytes, `200` cho duplicate hoặc TTL khác. Điều quan trọng là **công bố nhất quán** để client biết khi nào key vẫn có tác dụng.

### Ví dụ lỗi dùng lại key sai nội dung

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Idempotency key reused",
  "status": 422,
  "code": "KEY_PAYLOAD_MISMATCH",
  "detail": "Cùng khóa đã được dùng với một nội dung khác."
}
```

Trường `code` là **mở rộng của ứng dụng**, không phải trường bắt buộc của Problem Details. Client dùng schema lỗi đã công bố thay vì kiểm tra mỗi `422` để đoán mọi nguyên nhân mismatch.

## 19. TTL và xóa bản ghi kết quả: giới hạn của lời hứa

Giả sử API lưu result theo key 24 giờ:

```text
10:00 ngày thứ nhất
  K -> order 101, COMPLETED

10:01 ngày thứ nhất
  K + cùng payload -> replay order 101

11:00 ngày thứ hai
  Record K có thể đã hết hạn và bị xóa
  K + cùng payload -> có thể bị xem là thao tác mới
```

**Không được hứa** rằng cùng key sẽ chống trùng vĩnh viễn nếu thực tế storage có TTL.

### Chính sách retention cần trả lời

1. TTL tính từ **lần claim đầu**, từ `COMPLETED` hay lần truy cập cuối?
2. Bản ghi `IN_PROGRESS` có TTL khác result đã hoàn tất không?
3. Có thể xóa record khi operation còn đang chạy không?
4. Retry sau TTL có bị từ chối, được xử lý như key mới hay bắt buộc tra cứu trạng thái?
5. Có business reference bền vững để đối soát khi key đã mất không?
6. Xóa snapshot lớn có ảnh hưởng đến audit/legal retention không?
7. Có cần mã hóa dữ liệu kết quả, giới hạn truy cập và chính sách xóa riêng tư không?

TTL quá ngắn làm tăng duplicate risk. TTL quá dài tăng chi phí lưu trữ và rủi ro giữ dữ liệu cá nhân không cần thiết. Cần cân bằng theo **hợp đồng sản phẩm và đặc tính mạng/retry của client**.

### TTL không phải retry deadline

- **Retry deadline:** client còn được thử lại trong bao lâu trong một thao tác đang chạy.
- **Idempotency retention:** server giữ dấu thao tác để nhận diện duplicate trong bao lâu.

Hai thời gian có thể khác nhau nhiều. Một retry sau vài phút có thể vẫn nằm trong TTL nhưng đã vượt deadline của request tương tác ban đầu; ứng dụng cần quyết định chuyển sang workflow đối soát hoặc công việc nền, không tiếp tục retry vô hạn.

## 20. Trường hợp response cần bảo mật hoặc biến đổi theo ngôn ngữ/định dạng

Khi replay một response đã lưu, phải đảm bảo **metadata và byte body khớp nhau**.

### `Content-Type` và schema

Nếu lưu body JSON:

```json
{"orderId":101,"state":"CREATED"}
```

response replay phải mô tả đúng media type:

```http
Content-Type: application/json
```

Nếu response lỗi được lưu theo Problem Details, media type có thể là `application/problem+json`, không tự động là `application/json` chỉ vì client gửi `Accept: application/json`.

### `Accept-Language` và nội dung bản địa hóa

Nếu client yêu cầu:

```http
Accept-Language: vi
```

nhưng lần retry thay thành:

```http
Accept-Language: en
```

server không nên phát lại một body tiếng Việt rồi khai báo `Content-Language: en`. Lựa chọn:

- Yêu cầu những header ảnh hưởng response ổn định cho retry.
- Hoặc tái tạo response từ **business result** và chọn ngôn ngữ mới theo contract.

### `Content-Encoding`

Một snapshot đã nén gzip không được gửi y nguyên cho client không chấp nhận gzip. Nếu lưu raw body trước nén, server có thể nén lại theo request mới; nếu lưu byte nén, phải kiểm tra content coding client chấp nhận và cập nhật headers phù hợp.

### `Vary` và cache

Nếu response công khai được chọn theo `Accept`, `Accept-Language` hoặc `Accept-Encoding`, `Vary` có thể cần thiết để HTTP caches không trả nhầm biến thể. Tuy nhiên, **idempotency store là lưu trạng thái thao tác của server**, không phải một shared cache của `GET`; không dùng `Vary` thay cho việc kiểm tra scope/key/fingerprint.

### Dữ liệu cá nhân

Không replay dữ liệu nhạy cảm cho một request **không còn được phép truy cập**, dù key và fingerprint khớp. Trước khi trả lại kết quả, server vẫn phải kiểm tra principal và authorization. Có thể cần `Cache-Control: private` hoặc `no-store` theo chính sách, đồng thời quản lý retention/encryption của idempotency store riêng biệt.

## 21. Retry và kết quả không chắc chắn: dùng key thôi chưa đủ

Những status thường được cân nhắc khi retry:

| Quan sát | Có thể là lỗi tạm thời? | Với `POST` có key/server dedup cần làm gì? |
| --- | --- | --- |
| Connect timeout trước khi gửi | Có thể | Có thể thử lại nếu còn budget và request replayable |
| Read timeout sau gửi | Có, kết quả không rõ | Giữ key; retry/tra cứu theo hợp đồng |
| `408 Request Timeout` | Có thể | Retry có điều kiện; không suy chắc chưa có tác dụng |
| `429 Too Many Requests` | Rate limit | Đợi `Retry-After` nếu có, không gửi dồn dập |
| `500 Internal Server Error` | Không luôn | Kiểm tra contract và khả năng side effect đã commit |
| `502 Bad Gateway` | Có thể | Upstream có thể đã xử lý; giữ key và đối soát nếu cần |
| `503 Service Unavailable` | Thường có thể | Backoff, `Retry-After`, giữ key |
| `504 Gateway Timeout` | Có thể, outcome unknown | Không tạo key mới; kiểm tra kết quả |
| `400` / `415` do request sai | Thường không | Sửa request; xét việc key đã bị claim chưa |
| `409` / `422` do key policy | Tùy contract | Đọc mã lỗi; không retry mù |
| `201` / `200` thành công | Không phải lỗi | Lưu business reference, dừng retry |

### Retry policy vẫn cần giới hạn

```text
maxAttempts: 3                  # gồm cả lần gửi đầu
perAttemptTimeout: 2s
overallDeadline: 8s
backoff: exponential + jitter
respectRetryAfter: true
onlyRetryReplayableRequest: true
sameKeyAndFingerprintAcrossAttempts: true
reconcileWhenOutcomeUnknown: true
```

Đây là **policy minh họa**. Không có tiêu chuẩn HTTP nào yêu cầu toàn bộ API dùng những con số trên.

Nếu SDK, gateway, service nội bộ đều tự retry mà không điều phối, một thao tác logic có thể gây **nhiều attempt tại hệ thống phụ**. Dedup ở API chặn một số hiệu ứng nhưng không tự loại chi phí CPU, network, DB lock, rate limit và phụ thuộc downstream.

## 22. Thực hành với `curl`: bốn request và một key

Các lệnh dưới đây dùng một API **do bạn tự tạo** ở `http://localhost:8080` với hợp đồng giả định `POST /orders` đã hỗ trợ `Idempotency-Key`. Không thể giả định server có thật hoặc hoạt động như mô tả chỉ vì ta gửi header.

### 22.1. Lần đầu: key mới, body P

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: demo-op-101' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

Kỳ vọng theo hợp đồng ví dụ:

```http
HTTP/1.1 201 Created
Location: /orders/101
Content-Type: application/json

{"orderId":101,"state":"CREATED"}
```

### 22.2. Retry cùng key và body P

Chạy lại **cùng lệnh trên**. Server cần nhận diện record đã `COMPLETED` và **không tạo order 102**. Tùy hợp đồng, có thể replay `201`/body hoặc trả tài nguyên hiện có.

### 22.3. Dùng key cũ với body Q khác

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-op-101' \
  --data '{"sku":"BOOK-42","quantity":2}' \
  http://localhost:8080/orders
```

Theo hợp đồng ví dụ, server trả lỗi mismatch và **không tạo order mới**.

### 22.4. Ý định mới với key mới nhưng body P cũ

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-op-102' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

Đây là **thao tác mới**, dù body giống `P`. Server có thể tạo order `102`.

### 22.5. Cùng nghĩa JSON nhưng khác byte

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-op-101' \
  --data '{"quantity":1,"sku":"BOOK-42"}' \
  http://localhost:8080/orders
```

Nếu contract dùng **raw-byte fingerprint**, đây có thể là mismatch. Nếu contract dùng **canonical JSON fingerprint**, đây có thể khớp. **Kết quả phải tuân quy tắc đã công bố**, không phụ thuộc ngẫu nhiên vào thứ tự field của parser.

### 22.6. Kiểm thử đồng thời và crash

Trong môi trường fault-injection:

1. Cho hai request cùng key/payload đến cùng lúc.
2. Xác minh chỉ một request claim được quyền tạo order.
3. Làm mất response sau commit nhưng trước khi client nhận.
4. Retry cùng key; xác minh kết quả được tìm lại.
5. Cho worker crash sau claim, trước commit; xác minh state có recovery.
6. Đếm order, payment, email, stock mutation — **không chỉ so status**.

**Chỉ thử bằng dữ liệu không có giá trị thật**, không gây lỗi cố ý trên payment hay order production.

## 23. Ma trận kiểm thử: lưu kết quả và kiểm tra reuse

| Ca | Điều kiện | Điều cần xác minh |
| --- | --- | --- |
| T1 | Key chưa có, payload hợp lệ | Claim nguyên tử, thực hiện đúng một thao tác |
| T2 | Key đã `COMPLETED`, fingerprint khớp | Không gọi lại handler tạo nghiệp vụ |
| T3 | Key đã `COMPLETED`, fingerprint khác | Trả lỗi mismatch, không replay sai kết quả |
| T4 | Key đang `IN_PROGRESS`, fingerprint khớp | Không chạy song song cùng ý định |
| T5 | Key đang `IN_PROGRESS`, fingerprint khác | Từ chối thay đổi nội dung khi đang xử lý |
| T6 | Hai request cùng key đồng thời | Không có race tạo hai business record |
| T7 | Response thất lạc sau commit | Duplicate vẫn nhận diện kết quả đã lưu |
| T8 | Crash sau claim, trước xử lý | Lease/state phục hồi, không kẹt vô hạn |
| T9 | Crash sau business commit, trước ghi result | Không tạo duplicate khi retry/recovery |
| T10 | Cùng key, payload mới có quantity khác | Bị phát hiện thay đổi nghiệp vụ |
| T11 | Hai JSON tương đương khác thứ tự field | Đúng policy raw/canonical đã công bố |
| T12 | Cùng key nhưng khác `Content-Type`/API version | Không hiểu sai cùng nội dung |
| T13 | Cùng key với query parameter nghiệp vụ khác | Không dùng result của ý định khác |
| T14 | Cùng key từ tenant khác | Không rò rỉ result cross-tenant |
| T15 | Principal mất quyền trong thời gian chờ | Không replay dữ liệu nếu không còn được phép |
| T16 | Key còn hiệu lực nhưng body response snapshot lớn | Giới hạn lưu trữ và response đúng |
| T17 | Retry đổi `Accept-Language`/`Accept-Encoding` | Body và metadata nhất quán theo policy |
| T18 | Thay đổi fingerprint algorithm version | Key cũ vẫn được xác minh theo version đã lưu |
| T19 | Key hết TTL | Có hành vi rõ; không hứa dedup vĩnh viễn |
| T20 | Record `FAILED_FINAL` | Replay lỗi hoặc xử lý theo contract, không nhân tác dụng |
| T21 | Payment provider timeout | Trạng thái UNKNOWN/đối soát, không charge hai lần |
| T22 | Queue phát lại event | Consumer không thực hiện side effect hai lần |
| T23 | Response lỗi `503` trước xử lý | Không khóa thao tác mãi bởi một lỗi transient theo policy |
| T24 | Stored `201` + `Location` | Retry trả URI/resource reference đúng |
| T25 | Stored result bị thay đổi/thiếu | Có recovery/đối soát thay vì xử lý lại mù |
| T26 | Request đã hủy hoặc hết deadline | Dừng attempt mới, giữ cách tra cứu kết quả |
| T27 | Key mới nhưng payload giống key cũ | Hai ý định độc lập có thể xử lý riêng |
| T28 | Sử dụng key sai định dạng/thiếu key | Trả lỗi hợp đồng mà không gây tác dụng |
| T29 | Storage idempotency tạm không sẵn sàng | Không bypass dedup để xử lý POST rủi ro |
| T30 | Retry qua nhiều instance/region | Cùng scope/key được điều phối nhất quán |

### Đừng chỉ assert HTTP status bằng nhau

Một bộ kiểm thử đáng tin nên kiểm tra:

```text
businessEffectsFor(scope, key) <= 1
allAcceptedAttemptsHaveSameFingerprint(scope, key)
duplicateCompletedDoesNotCallCreateOrderAgain()
noCrossTenantReplay()
storedResultPointsToOriginalBusinessResource()
recoveryAfterCrashCannotCreateSecondBusinessEffect()
```

Đây là **assert dạng giả mã**, không phải API có sẵn của một test framework.

Nếu API hứa replay đúng `201`, kiểm thêm `Location`, response body, schema và những metadata cần nhất quán. Nếu API hứa trả current-resource, xác minh rằng response có thể khác theo hợp đồng nhưng **vẫn thuộc cùng business reference**.

## 24. Observability và bảo mật khi lưu kết quả

Idempotency không chỉ là bảng dữ liệu. Khi vận hành, cần phân biệt **số request attempt** và **số tác dụng thực tế**.

| Thông tin | Tại sao cần? |
| --- | --- |
| Method, route/operation | Xác định endpoint bị retry |
| Tenant/scope đã ẩn danh phù hợp | Phân biệt phạm vi, tránh lộ dữ liệu |
| Key fingerprint hoặc operation reference | Gom attempt của cùng ý định |
| Request fingerprint version | Chẩn đoán mismatch do nâng cấp serializer |
| Attempt ID/trace ID | Truy vết qua client, gateway, worker |
| State `IN_PROGRESS`/`COMPLETED`/`UNKNOWN` | Phát hiện stuck operation |
| Stored result reference | Đối soát order/payment thật |
| Response status lần đầu và lần duplicate | So khớp hợp đồng |
| Retry count và `Retry-After` | Đo backpressure |
| Duplicate hit/mismatch | Phát hiện bug client hoặc cố tình tái dùng key |
| Crash recovery/lease timeout | Biết khi nào có worker bị kẹt |
| Downstream effect count | Kiểm tra payment/email/inventory không nhân đôi |

### Các rủi ro cần tránh

- **Lộ dữ liệu qua key:** không cho lookup result mà thiếu authorization.
- **Key dễ đoán:** sinh key đủ ngẫu nhiên, không nhúng token/thông tin cá nhân.
- **Log raw body/response nhạy cảm:** giới hạn logging và thời hạn lưu.
- **Trả snapshot cũ không hợp đồng:** dữ liệu có thể không còn đúng nếu current state đã đổi.
- **Tấn công lưu trữ:** attacker gửi vô hạn key mới làm idempotency store tăng kích thước; cần quota/rate limit.
- **Chạy tiếp khi store hỏng:** nếu dedup là điều kiện bắt buộc để an toàn của `POST`, không được lặng lẽ bỏ qua nó và thực thi nghiệp vụ không bảo vệ.
- **Rủi ro digest:** dùng hash/HMAC phù hợp, chống collision theo mức rủi ro, version hóa và quản lý secret.
- **Storage cross-region không đồng bộ:** hai region cùng claim key khác nhau có thể tạo duplicate nếu không có cơ chế nhất quán.

`Cache-Control: no-store` chỉ là một phần ngữ nghĩa HTTP cache; việc giữ idempotency record nội bộ vẫn phải tuân **chính sách bảo vệ và lưu trữ dữ liệu** của ứng dụng.

## 25. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Có key là server tự biết response trước đó.” | Phải lưu kết quả/reference và state đủ để phục hồi |
| “Chỉ cần biết key đã dùng.” | Không đủ nếu client cần order ID hoặc kiểm tra payload mismatch |
| “Cùng key luôn là cùng request.” | Cần so khớp fingerprint theo hợp đồng |
| “Cùng body là cùng ý định.” | Hai đơn hàng độc lập có thể cùng body nhưng phải dùng key mới |
| “Hash JSON là đủ, không cần định nghĩa chuẩn hóa.” | Raw byte và canonical JSON có kết quả so khác nhau |
| “Cùng key khác body cứ trả kết quả cũ.” | Che lỗi client; phải từ chối hoặc xử lý rõ theo contract |
| “Mọi header phải đi vào fingerprint.” | Nên chọn header ảnh hưởng ý định; trace/date thay đổi không nên gây mismatch vô cớ |
| “`Accept-Language` thay đổi không ảnh hưởng replay.” | Body/metadata có thể khác; phải có chính sách thương lượng |
| “Lưu response là lưu nguyên mọi header mãi mãi.” | Header động, bảo mật, content coding cần xử lý theo lần trả |
| “Key khác tenant vẫn nên trả cùng result.” | Nguy cơ rò rỉ và nhầm thao tác cross-tenant |
| “Record completed nên trả 201 dù thực tế chưa commit.” | Chỉ đánh dấu completed sau khi tác dụng đã được xác minh |
| “Có unique key thì không thể tạo hai order.” | Crash/transaction/downstream có thể vẫn tạo duplicate |
| “Request IN_PROGRESS có thể tự chạy lại ngay.” | Có thể tạo hai worker cùng xử lý; cần lease/recovery |
| “503 phải lưu và replay vô hạn vì đó là response đầu.” | Lỗi transient chưa xử lý có thể cần retry theo contract |
| “Key không bao giờ hết hạn.” | TTL giới hạn khả năng nhận diện duplicate |
| “Idempotency store giống HTTP cache.” | Một bên là trạng thái giao dịch ứng dụng, một bên là tái sử dụng response HTTP |
| “Response 201 rồi 200 nghĩa tạo hai order.” | Có thể cùng một order, trả current-resource |
| “Response 201 rồi 201 chứng minh chỉ có một order.” | Không, cần so business ID và side effect |
| “Có idempotency thì retry vô hạn.” | Retry vẫn tốn tài nguyên, phải có deadline/backoff/budget |
| “Một order row chứng minh toàn workflow chỉ chạy một lần.” | Payment/queue/email có thể bị nhân tác dụng riêng |
| “Key là token xác thực.” | Vẫn phải authenticate và authorize |
| “Chỉ test happy path là đủ.” | Lỗi khó nhất là đồng thời, mất response sau commit, crash và key expiry |

## 26. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao chỉ lưu một cờ `USED` cho idempotency key chưa đáp ứng tốt tình huống client timeout sau khi server đã tạo order?

**Câu 2.** Một request với key `K` và quantity `1` đã hoàn tất. Client gửi lại key `K` với quantity `2`. Server nên làm gì và vì sao?

**Câu 3.** Hai JSON cùng nghĩa nhưng khác thứ tự key, dùng cùng `Idempotency-Key`. Raw-byte và canonical fingerprint có thể cho kết quả khác nhau thế nào?

**Câu 4.** Vì sao một idempotency key nên được kết hợp với tenant/account/endpoint trong scope?

**Câu 5.** Một request mới và một retry có body giống hệt. Server có thể phân biệt chúng dựa trên điều gì?

**Câu 6.** Một duplicate đến khi key đang `IN_PROGRESS`. Vì sao server không nên chạy lại handler nghiệp vụ hoặc trả giả `201`?

**Câu 7.** Crash sau khi commit order nhưng trước khi lưu trạng thái `COMPLETED` nguy hiểm ra sao?

**Câu 8.** Khi API hứa **replay snapshot**, response retry có được tùy tiện đổi `Location` sang order mới không?

**Câu 9.** Khi API hứa **current-resource**, vì sao response retry có thể trả `200` và body khác `201` lần đầu mà vẫn an toàn?

**Câu 10.** Tại sao cần xử lý `Accept-Encoding` hoặc `Accept-Language` khi phục vụ response từ stored result?

**Câu 11.** Vì sao `Cache-Control: no-store` không đồng nghĩa ứng dụng không thể lưu một idempotency record cần thiết?

**Câu 12.** Cùng key được gửi lại sau TTL. Điều gì có thể thay đổi và client nên làm gì trước khi retry giao dịch quan trọng?

**Câu 13.** Nếu server gọi payment provider rồi timeout, có thể ghi record `FAILED_FINAL` và cho client tạo payment mới ngay không?

**Câu 14.** Một hệ thống chỉ tạo một order row nhưng gửi email hai lần do queue redelivery. Cam kết nào cần kiểm tra tiếp?

**Câu 15.** Nêu ít nhất năm dữ kiện cần ghi nhận để điều tra một key bị báo payload mismatch sau khi nâng cấp phiên bản API.

**Câu 16.** Vì sao idempotency store phải có chính sách khi không khả dụng thay vì lặng lẽ bypass kiểm tra key?

### Gợi ý trả lời

1. Client cần biết order nào đã tạo; cờ `USED` không có business reference/result để trả lại hoặc đối soát.
2. Phát hiện fingerprint mismatch, từ chối theo contract, không tự tạo order khác hoặc replay sai kết quả cũ.
3. Raw-byte hash thường khác; canonical JSON có thể khớp nếu quy tắc chuẩn hóa coi hai JSON tương đương.
4. Tránh va chạm key và lộ dữ liệu giữa tenant/operation khác nhau.
5. Operation key khác cho ý định mới; cùng key cho retry cùng ý định, kèm payload fingerprint.
6. Chưa có kết quả cuối; chạy lại có thể tạo duplicate, trả giả thành công có thể làm client hiểu sai.
7. Retry có thể tưởng operation chưa làm và tạo order thứ hai; cần transaction/recovery và khóa nghiệp vụ.
8. Không. Phải trỏ tới order gốc theo contract.
9. Server không tạo order mới mà chỉ đọc trạng thái mới nhất của cùng order ID; response đổi theo thời gian là chính sách có thể công bố.
10. Body/metadata phải tương thích với khả năng và sở thích client, không replay byte nén hoặc bản dịch sai.
11. `no-store` là chỉ thị HTTP cache; bản ghi giao dịch nội bộ có mục đích/retention riêng, vẫn cần bảo vệ dữ liệu.
12. Server có thể không còn record để nhận diện duplicate; client cần reference hoặc truy vấn/đối soát trước.
13. Không. Payment có thể đã thực hiện; cần xác minh provider/downstream reference.
14. Dedup ở consumer/email workflow, không chỉ ở API/order database.
15. Scope/tenant, endpoint/version, fingerprint algorithm version, Content-Type/body representation, payload canonicalization, key lifecycle và thời điểm record tạo.
16. Bỏ qua dedup có thể gây duplicate effect; nếu nó là điều kiện an toàn, nên từ chối/tạm dừng thay vì xử lý thiếu bảo vệ.

## Ghi nhớ

- **Lưu kết quả theo khóa là lưu bằng chứng của một thao tác logic**: scope, key, fingerprint, state, business reference, dữ liệu kết quả và thời hạn hiệu lực.
- **Kiểm tra fingerprint trước khi replay.** Cùng key nhưng nội dung khác không phải một retry hợp lệ; raw-byte và semantic/canonical matching cần được định nghĩa rõ.
- **Request trùng khi `IN_PROGRESS` không được tự chạy nghiệp vụ lần nữa.** Claim nguyên tử, unique constraint, transaction và crash recovery là các điều kiện nền tảng.
- **`COMPLETED` phải tương ứng một tác dụng nghiệp vụ đã commit/xác minh**. Lưu `201` mà chưa commit hoặc quên lưu result sau commit đều có thể phá an toàn.
- **Replay snapshot khác trả current-resource**. Cả hai có thể hợp lệ, nhưng cần công bố status/body/`Location` và cách xử lý thương lượng nội dung.
- **TTL giới hạn lời hứa chống trùng.** Retry muộn cần business reference hoặc đối soát, không mặc định key còn hiệu lực mãi.
- **Bảo vệ toàn workflow** gồm payment, queue, inventory, email và các service phụ, không chỉ một record trong database.
- **Retry vẫn cần giới hạn**, deadline, backoff, `Retry-After`, replayable body và quyền truy cập đúng.

Khi gặp một request `POST` lặp lại, hãy hỏi theo thứ tự: **“Nó thuộc scope nào? Key đã biết chưa? Fingerprint có khớp không? Operation đang ở state gì? Result đã commit và được lưu ở đâu? Client có quyền nhận response ấy không?”**. Trả lời đúng chuỗi câu hỏi này giúp biến một lần timeout không chắc chắn thành một kết quả có thể khôi phục mà không nhân đôi tác dụng nghiệp vụ.
