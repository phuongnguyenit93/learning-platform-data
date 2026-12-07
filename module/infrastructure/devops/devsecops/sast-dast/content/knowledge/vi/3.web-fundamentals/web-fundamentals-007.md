# Luồng dữ liệu giữa giao diện, API, dịch vụ và cơ sở dữ liệu

Khi người dùng nhấn nút **Xem đơn hàng**, giao diện không tự truy vấn cơ sở dữ liệu. Trình duyệt gửi một HTTP request tới API; API xác thực người gọi, kiểm tra dữ liệu và quyền truy cập, chuyển yêu cầu vào lớp nghiệp vụ; lớp nghiệp vụ truy xuất dữ liệu qua lớp truy cập cơ sở dữ liệu; kết quả được chuyển thành HTTP response để giao diện hiển thị. Một thao tác tưởng chừng đơn giản có thể đi qua nhiều lớp và nhiều **ranh giới tin cậy**.

Hiểu luồng này là nền tảng để sử dụng **SAST** và **DAST** hiệu quả: SAST (ví dụ Semgrep, CodeQL) phân tích cách dữ liệu di chuyển trong mã, còn DAST (ví dụ OWASP ZAP) quan sát hành vi ứng dụng đang chạy thông qua các request/response. Bài học thuộc phần **Nền tảng web** của module DevSecOps SAST/DAST, tập trung vào đường đi của dữ liệu và các điểm cần xác minh bảo mật.

Sau bài học, bạn có thể:

- Mô tả chiều đi và chiều về của dữ liệu khi đọc hoặc ghi tài nguyên.
- Phân biệt nhiệm vụ của giao diện, API, lớp dịch vụ, lớp truy cập dữ liệu và cơ sở dữ liệu.
- Xác định nguồn dữ liệu không tin cậy, nơi cần xác thực, phân quyền, kiểm tra đầu vào và truy vấn an toàn.
- Đọc một cặp HTTP request/response và lần theo nó tới mã xử lý, truy vấn SQL và bản ghi dữ liệu.
- Chọn chỗ áp dụng SAST, DAST và kiểm thử nghiệp vụ; giải thích các giới hạn bao phủ của từng kỹ thuật.

## 1. Các thành phần và trách nhiệm

Một ứng dụng web có thể đơn giản như trình duyệt gọi trực tiếp một API monolith, hoặc phức tạp như frontend, API gateway và nhiều microservice. Dù cách triển khai khác nhau, các vai trò logic thường xuất hiện như sau:

| Thành phần | Nhận gì? | Xử lý chính | Trả gì? | Lưu ý bảo mật |
| --- | --- | --- | --- | --- |
| **Giao diện** (browser/mobile frontend) | Hành động người dùng, dữ liệu form, phản hồi API | Thu thập đầu vào, quản lý trạng thái giao diện, hiển thị kết quả | HTTP request hoặc giao diện đã cập nhật | Mọi giá trị do client gửi đều phải xem là không tin cậy; không giữ khóa DB hay bí mật máy chủ |
| **API / HTTP controller** | URL, method, header, cookie/token, body | Routing, xác thực, parse và validate request; chuyển tới use case | HTTP status, headers, JSON/body | Kiểm tra quyền theo yêu cầu; giới hạn input; không rò rỉ stack trace |
| **Lớp dịch vụ** (service/domain) | Yêu cầu đã được diễn giải, danh tính/role, dữ liệu đầu vào | Áp dụng quy tắc nghiệp vụ, điều phối các bước, xác định transaction | Kết quả nghiệp vụ hoặc lỗi có ý nghĩa | Phân quyền theo đối tượng, ràng buộc trạng thái và quy tắc kinh doanh |
| **Lớp truy cập dữ liệu** (repository/DAO/ORM) | Điều kiện tìm kiếm, dữ liệu cần lưu | Truy vấn tham số hóa, đọc/ghi, ánh xạ hàng dữ liệu | Bản ghi, danh sách, kết quả thao tác | Không nối dữ liệu người dùng vào SQL; giới hạn quyền tài khoản DB |
| **Cơ sở dữ liệu** (DB) | Câu truy vấn qua kết nối có quyền | Đọc, ghi, kiểm tra khóa/ràng buộc, duy trì transaction | Bản ghi, số hàng cập nhật, lỗi DB | Áp dụng quyền, ràng buộc, sao lưu và mã hóa phù hợp |

**Quan trọng:** Các lớp là *vai trò kiến trúc*, không nhất thiết là năm máy chủ. API, service và repository có thể nằm trong cùng một tiến trình; gateway, cache, message queue hoặc nhiều service có thể nằm giữa các bước. Không phải mọi request đều cần DB: có request trả dữ liệu từ cache, gọi dịch vụ khác hoặc phát sự kiện xử lý nền.

```mermaid
flowchart LR
    U["Người dùng"] --> FE["Giao diện / trình duyệt"]
    FE -- "HTTPS request" --> GW["Reverse proxy / API gateway"]
    GW --> API["API: route, auth, validate"]
    API --> SVC["Service: nghiệp vụ, phân quyền"]
    SVC --> REPO["Repository / ORM"]
    REPO -- "SQL + tham số" --> DB[("Cơ sở dữ liệu")]
    DB -- "Bản ghi / kết quả" --> REPO
    REPO --> SVC
    SVC --> API
    API -- "HTTP response" --> FE
    FE --> U
```

Đường kẻ đi từ trái sang phải mô tả chiều gọi xử lý; đường ngược lại mô tả kết quả trả về. Mỗi lần đi qua một thành phần, dữ liệu có thể được **chuyển đổi, bổ sung, kiểm tra hoặc lọc bớt**.

## 2. Luồng đọc dữ liệu: xem một đơn hàng

Giả sử người dùng A đã đăng nhập ứng dụng bán hàng và nhấn xem đơn hàng có mã `42`.

### 2.1. Bước đi từ trình duyệt đến API

1. Giao diện tạo yêu cầu `GET /api/orders/42` và gửi bằng HTTPS. Nếu ứng dụng dùng cookie phiên, trình duyệt tự gửi cookie phù hợp theo quy tắc domain, path và `SameSite`; nếu dùng token, cách đính kèm token phải tuân theo thiết kế xác thực.
2. Reverse proxy hoặc API gateway nhận request, có thể áp dụng TLS termination, routing, giới hạn lưu lượng hoặc kiểm tra sơ bộ.
3. HTTP framework định tuyến `GET /api/orders/{id}` tới handler; parser xác định `id = 42` và kiểm tra dạng dữ liệu.
4. Middleware/handler xác định người gọi từ thông tin xác thực; nếu chưa đăng nhập hợp lệ, ứng dụng thường trả `401 Unauthorized`.
5. Handler gọi service với **ID đơn và danh tính đã xác minh**. Service kiểm tra người A có quyền xem đơn này theo chính sách sở hữu, vai trò hoặc tenant.

### 2.2. Bước đi tới DB và quay về giao diện

6. Repository tạo truy vấn an toàn, ví dụ chọn bản ghi có `id = 42` **và** `owner_id = A`, rồi truyền tham số tới driver/ORM.
7. DB thực thi truy vấn trong quyền của tài khoản ứng dụng và trả bản ghi phù hợp hoặc không có hàng nào.
8. Service xử lý kết quả; API chọn trường được phép công bố và tạo JSON. Không gửi cột nội bộ, thông tin thanh toán nhạy cảm hoặc dữ liệu người dùng khác ngoài mục đích cần thiết.
9. API gửi HTTP response kèm status và content type. Frontend parse JSON, cập nhật trạng thái, render vào DOM bằng cách an toàn.
10. Nếu có lỗi, frontend hiển thị thông báo phù hợp; log máy chủ giữ thông tin kỹ thuật cần thiết để điều tra nhưng không công bố secret hay chi tiết nội bộ.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng A
    participant F as Frontend
    participant A as API
    participant S as OrderService
    participant R as Repository
    participant D as Database
    U->>F: Nhấn “Xem đơn hàng 42”
    F->>A: GET /api/orders/42 + phiên
    A->>A: Route, xác thực, validate ID
    A->>S: getOrder(42, currentUser)
    S->>R: findOwnedOrder(42, userId)
    R->>D: SELECT ... WHERE id=? AND owner_id=?
    D-->>R: Bản ghi hoặc rỗng
    R-->>S: Order hoặc null
    S-->>A: DTO hoặc lỗi không tìm thấy
    A-->>F: 200 JSON hoặc 4xx
    F-->>U: Hiển thị đơn hoặc trạng thái lỗi
```

### 2.3. HTTP request và response tương ứng

Request minh họa:

```http
GET /api/orders/42 HTTP/1.1
Host: staging.example.test
Accept: application/json
Cookie: session=<redacted>
```

Response thành công minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: private, no-store

{
  "id": 42,
  "status": "PAID",
  "total_cents": 259000,
  "currency": "VND"
}
```

Các giá trị và host chỉ phục vụ học tập. Cookie được che giá trị; không sao chép thông tin phiên thật vào ví dụ, ticket hoặc báo cáo scan. Với dữ liệu riêng tư, cần cân nhắc chính sách cache: `no-store` là lựa chọn thận trọng khi phản hồi chứa thông tin nhạy cảm.

Một bản ghi DB có thể chứa thêm `owner_id`, `internal_note`, thời gian tạo và dữ liệu khác. API trả về **DTO / response schema** phù hợp; không nên biến hàng DB thành JSON công khai một cách tự động mà không kiểm soát trường.

## 3. Luồng ghi dữ liệu: tạo đơn hàng

Đường ghi thường có nhiều bước hơn đường đọc vì cần kiểm tra quy tắc nghiệp vụ và tính nhất quán.

Ví dụ người dùng nhấn **Đặt hàng**:

1. Giao diện gửi `POST /api/orders` với dữ liệu đầu vào như mã sản phẩm, số lượng và địa chỉ giao hàng được phép.
2. API xác thực và kiểm tra cấu trúc body: JSON hợp lệ, số lượng nguyên dương, độ dài chuỗi trong giới hạn, các trường bắt buộc.
3. Service lấy giá sản phẩm từ **nguồn tin cậy phía server**. Không tin tổng tiền do trình duyệt tự tính hoặc `user_id` do client tự khai báo.
4. Service kiểm tra quyền, trạng thái sản phẩm, tồn kho, hạn mức và quy tắc kinh doanh.
5. Service mở transaction phù hợp; repository tạo đơn và các dòng đơn, đồng thời cập nhật số lượng tồn kho theo thiết kế chống xung đột.
6. DB áp dụng các constraint như khóa ngoại, unique, `NOT NULL`; khi có lỗi, transaction phải rollback đúng.
7. API trả `201 Created` cùng mã đơn được cấp và dữ liệu cần thiết; frontend cập nhật màn hình.

```mermaid
sequenceDiagram
    autonumber
    participant F as Frontend
    participant A as API
    participant S as OrderService
    participant D as Database
    F->>A: POST /api/orders (items, address)
    A->>A: Auth + validate schema
    A->>S: createOrder(currentUser, input)
    S->>S: Tính giá, kiểm tồn kho, chính sách
    S->>D: BEGIN / ghi đơn & dòng đơn / cập nhật tồn
    alt Tất cả điều kiện hợp lệ
        D-->>S: COMMIT + order_id
        S-->>A: Order DTO
        A-->>F: 201 Created
    else Dữ liệu/đồng thời không hợp lệ
        D-->>S: ROLLBACK / lỗi có kiểm soát
        S-->>A: Lỗi nghiệp vụ
        A-->>F: 409 hoặc 4xx phù hợp
    end
```

### 3.1. Vì sao validate ở giao diện chưa đủ?

Giao diện có thể kiểm tra số lượng nhập là số dương để báo lỗi nhanh, nhưng người gọi có thể bỏ qua giao diện và gửi HTTP request tự tạo. Do đó:

- **Frontend validation:** cải thiện trải nghiệm, phản hồi ngay cho người dùng; không phải ranh giới bảo mật.
- **API validation:** đảm bảo kiểu dữ liệu, định dạng, kích thước, giá trị cơ bản và request contract.
- **Business validation:** kiểm tra quy tắc theo vai trò, đơn hàng, số dư/tồn kho, trạng thái và giới hạn theo ngữ cảnh.
- **DB constraints:** bảo vệ tính nhất quán dữ liệu cuối cùng, chẳng hạn khóa ngoại, unique, điều kiện dữ liệu phù hợp.

Các lớp này **bổ sung nhau**. Kiểm tra độ dài chuỗi không thay thế truy vấn tham số hóa, kiểm tra dữ liệu đúng kiểu không thay thế kiểm tra quyền, và constraint DB không tự hiểu mọi quy tắc nghiệp vụ.

### 3.2. Ghi nhiều bước phải xét transaction và request lặp

Giả sử một đơn hàng gồm bản ghi `orders` và nhiều bản ghi `order_items`. Nếu chỉ lưu được `orders` rồi ghi `order_items` thất bại, hệ thống có thể ở trạng thái không hợp lệ nếu không quản lý transaction.

Cũng cần xét request gửi hai lần do người dùng nhấn nút liên tiếp hoặc frontend retry khi mất kết nối. Với các thao tác như tạo đơn/thanh toán, hệ thống có thể dùng **idempotency key** do client cung cấp nhưng được **server kiểm tra và lưu theo scope phù hợp** để yêu cầu lặp không tạo tác dụng phụ nhiều lần. Chỉ có idempotency key trong header là chưa đủ; cần cách ràng buộc key với người gọi, payload và kết quả đã xử lý.

Trong kiến trúc nhiều dịch vụ, một transaction DB đơn lẻ không bao trùm được các dịch vụ khác. Khi có message broker, outbox pattern và xử lý idempotent có thể hữu ích; khi thiết kế phải nêu rõ quy tắc nhất quán và cách khôi phục lỗi.

## 4. Dữ liệu đi qua những “ngăn” nào của HTTP?

Một HTTP request có nhiều nguồn dữ liệu, mỗi nguồn có thể ảnh hưởng đến xử lý:

| Vị trí | Ví dụ | Thường dùng cho | Bất kỳ người gọi nào có thể tự sửa? |
| --- | --- | --- | --- |
| **URL path** | `/api/orders/42` | Định danh tài nguyên | Có, trước khi gửi request |
| **Query string** | `?page=2&sort=created_at` | Lọc, phân trang, tìm kiếm | Có |
| **HTTP method** | `GET`, `POST`, `PATCH`, `DELETE` | Mô tả thao tác yêu cầu | Có |
| **Request headers** | `Authorization`, `Accept`, `Content-Type` | Xác thực, content negotiation, định dạng body | Có; danh tính phải được xác minh, không tin header bất kỳ |
| **Cookie** | `session=...` | Phiên và trạng thái theo thiết kế | Trình duyệt tuân theo quy tắc cookie; server vẫn phải xác minh phiên |
| **Request body** | `{"quantity":2}` | Dữ liệu tạo/cập nhật | Có |
| **Context do server tạo** | `currentUser.id` từ phiên đã xác minh | Quyết định danh tính, quyền và audit | Không chấp nhận bản sao tự khai báo từ client thay thế |

Ví dụ: khi frontend gửi `{"owner_id": 9, "quantity": 2}`, server **không được dùng `owner_id` chỉ vì nó xuất hiện trong JSON**. Nếu người dùng có quyền tạo đơn cho chính mình, `owner_id` phải được lấy từ danh tính đã xác minh, trừ khi có use case quản trị rõ ràng được phân quyền riêng.

### 4.1. Status code truyền tải kết quả theo giao thức

| Status | Ý nghĩa thường gặp trong API | Ví dụ |
| --- | --- | --- |
| `200 OK` | Đọc hoặc thao tác thành công, có nội dung trả về | Lấy danh sách đơn hàng |
| `201 Created` | Tài nguyên mới đã được tạo | Tạo đơn |
| `204 No Content` | Thành công, không có body | Xóa hoặc cập nhật thành công theo contract |
| `400 Bad Request` | Request không hợp lệ theo quy ước API | Body JSON sai cú pháp |
| `401 Unauthorized` | Thiếu hoặc sai xác thực | Không có phiên hợp lệ |
| `403 Forbidden` | Đã được nhận diện nhưng không được phép | Buyer gọi chức năng admin |
| `404 Not Found` | Tài nguyên không tồn tại; đôi khi dùng để tránh tiết lộ sự tồn tại của tài nguyên ngoài quyền | Đơn không tồn tại hoặc không thuộc quyền theo chính sách |
| `409 Conflict` | Xung đột với trạng thái hiện tại | Yêu cầu trùng, trạng thái đơn không cho phép |
| `422 Unprocessable Content` | Nội dung có cấu trúc hợp lệ nhưng không đạt kiểm tra ngữ nghĩa (tùy framework/contract) | Số lượng không hợp lệ |
| `429 Too Many Requests` | Bị giới hạn lưu lượng | Rate limit |
| `500 Internal Server Error` | Lỗi máy chủ không được xử lý thành kết quả nghiệp vụ cụ thể | Lỗi nội bộ; không trả stack trace cho client |
| `503 Service Unavailable` | Dịch vụ tạm không sẵn sàng | Phụ thuộc tạm thời không truy cập được |

**HTTP status không tự là bằng chứng bảo mật.** Ví dụ `403` với một request chỉ chứng minh request ấy bị từ chối trong bối cảnh ấy; để kiểm tra phân quyền cần thử các đối tượng, vai trò, trạng thái và phương thức liên quan.

## 5. Ranh giới tin cậy và nơi lỗ hổng xuất hiện

Các lớp không chỉ chia nhiệm vụ mà còn chia **quyền và độ tin cậy**. Dữ liệu từ trình duyệt hoặc dịch vụ ngoài cần được kiểm tra trước khi ảnh hưởng đến SQL, hệ thống file, HTML hoặc quyết định phân quyền.

```mermaid
flowchart LR
    U["Trình duyệt: dữ liệu không tin cậy"] -->|HTTPS| API["API: xác thực, kiểm tra schema"]
    API --> S["Service: phân quyền theo đối tượng, nghiệp vụ"]
    S --> R["Repository: truy vấn tham số hóa"]
    R --> D[("DB: tài khoản quyền tối thiểu")]
    S -. "Có thể gọi" .-> X["Dịch vụ bên ngoài / message queue"]
```

### 5.1. SQL injection: đầu vào đi tới truy vấn

Ví dụ nguy hiểm (chỉ để học, không dùng trong sản phẩm):

```python
def find_order_bad(conn, order_id):
    query = "SELECT id, owner_id, total_cents FROM orders WHERE id = " + order_id
    return conn.execute(query).fetchone()
```

Ở đây dữ liệu `order_id` có thể đi từ URL path đến chuỗi SQL. Một người gọi có thể thay đổi ý nghĩa truy vấn nếu code nối thẳng dữ liệu vào SQL. Đây là một đường **source → sink** mà SAST có thể phát hiện nếu rule và phân tích luồng dữ liệu phù hợp.

Dùng truy vấn tham số hóa để tách cấu trúc SQL khỏi giá trị:

```python
def find_owned_order(conn, order_id: int, current_user_id: int):
    return conn.execute(
        "SELECT id, owner_id, total_cents, status "
        "FROM orders WHERE id = ? AND owner_id = ?",
        (order_id, current_user_id),
    ).fetchone()
```

Ví dụ này sử dụng placeholder `?` theo kiểu `sqlite3`; các driver/ORM khác có quy tắc placeholder riêng. Điều kiện `owner_id = ?` còn giới hạn truy vấn theo người dùng được xác minh, hỗ trợ ngăn lỗi phân quyền theo đối tượng. Với hệ thống có chia sẻ đơn hoặc vai trò admin, phải dùng chính sách quyền đúng theo nghiệp vụ, không mặc định mọi vai trò truy cập giống nhau.

**Không dùng việc ép kiểu đơn giản như biện pháp thay thế duy nhất cho parameterization**; kiểu hợp lệ làm giảm sai sót dữ liệu nhưng không giải quyết toàn bộ vấn đề injection.

### 5.2. BOLA/IDOR: đúng truy vấn vẫn có thể sai quyền

Giả sử API có truy vấn tham số hóa:

```sql
SELECT id, owner_id, total_cents
FROM orders
WHERE id = ?;
```

Đoạn này không nhất thiết bị SQL injection, nhưng nếu không có kiểm tra quyền ở nơi khác, người A có thể thay ID trong `/api/orders/42` thành ID của người B và đọc dữ liệu của B. Đây là **Broken Object Level Authorization (BOLA)**, thường được mô tả qua kiểu lỗi IDOR.

Để xác minh, cần ít nhất hai tài khoản và dữ liệu có chủ sở hữu khác nhau. Lỗi có thể **không được phát hiện** nếu DAST chỉ quét với một tài khoản hoặc không thực hiện kịch bản truy cập chéo. SAST cũng không đảm bảo phát hiện khi chính sách quyền nằm trong middleware hoặc phụ thuộc vào ngữ cảnh runtime.

### 5.3. XSS: dữ liệu trả về có thể trở thành mã trong trình duyệt

Dữ liệu từ DB hoặc API không mặc nhiên đáng tin chỉ vì nó được trả về từ server. Ví dụ tên sản phẩm có thể do người bán nhập và chứa HTML không mong đợi.

Tránh đặt chuỗi không tin cậy vào `innerHTML`:

```javascript
// Không an toàn nếu title là dữ liệu không tin cậy.
titleElement.innerHTML = order.title;
```

Khi cần hiển thị văn bản thuần, dùng:

```javascript
titleElement.textContent = order.title;
```

Nếu sản phẩm thực sự cần hiển thị HTML do người dùng nhập, cần cơ chế sanitization đúng ngữ cảnh và chính sách render phù hợp; việc mã hóa đầu ra phải tương ứng nơi dữ liệu được chèn (HTML, attribute, URL, JavaScript…), không có một cách escape chung cho mọi ngữ cảnh.

### 5.4. CSRF, CORS và xác thực

- **CSRF** liên quan tới việc trình duyệt có thể tự gửi thông tin xác thực dạng cookie trong một request được kích hoạt từ ngữ cảnh khác. Với thao tác thay đổi trạng thái, cần biện pháp phòng CSRF phù hợp như token hoặc kiểm tra origin theo thiết kế; `SameSite` hỗ trợ giảm rủi ro nhưng không nên được xem là biện pháp duy nhất cho mọi mô hình.
- **CORS** là cơ chế trình duyệt kiểm soát quyền đọc response cross-origin của mã JavaScript. Việc cho phép một origin đọc API **không thay thế xác thực và phân quyền**; CORS không phải lớp chặn truy cập API tổng quát của mọi HTTP client.
- **Xác thực (authentication)** trả lời “người gọi là ai?”; **phân quyền (authorization)** trả lời “người ấy được thực hiện thao tác này trên đối tượng này không?”. Kiểm tra quyền phải nằm ở phía server và được áp dụng nhất quán trên tất cả endpoint liên quan.
- **Bí mật máy chủ** như mật khẩu DB, API key nội bộ và signing key không được đưa vào JavaScript tải xuống trình duyệt hoặc gửi về client. Nên dùng hệ thống quản lý bí mật và quyền tối thiểu.

### 5.5. Một số biên khác cũng cần lưu ý

| Biên / điểm xử lý | Nguy cơ | Kiểm soát điển hình |
| --- | --- | --- |
| Client → API | Input vượt giới hạn, giả mạo danh tính, request bất thường | Validate schema/kích thước, auth, rate limiting, bảo vệ CSRF khi phù hợp |
| API → service | Tin thông tin quyền do client tự gửi, thiếu kiểm tra đối tượng | Lấy danh tính từ context đã xác minh; kiểm tra quyền nghiệp vụ |
| Service → DB | SQL injection, quyền DB quá rộng, mất nhất quán | Parameterized query/ORM đúng cách, least privilege, transaction, constraint |
| API → browser | Lộ PII, XSS, cache sai dữ liệu nhạy cảm | Response DTO, kiểm soát trường, encoding phù hợp, cache policy |
| Service → URL bên ngoài | SSRF khi người dùng điều khiển đích gọi | Allowlist đích, hạn chế truy cập mạng nội bộ, xử lý redirect và DNS theo chính sách |
| Logs/traces | Rò token, cookie, mật khẩu hoặc dữ liệu cá nhân | Redaction, phân quyền xem log, giới hạn retention |

## 6. Ví dụ ngắn: cùng một request nhìn từ frontend và backend

Ví dụ dùng **một API đọc đơn** để thấy rõ sự phối hợp. Backend minh họa sử dụng Python, FastAPI và `sqlite3`; frontend dùng JavaScript chạy cùng origin. Đây là phần mã giản lược, tập trung vào luồng dữ liệu; các thành phần đăng nhập, cấu hình DB, xử lý lỗi vận hành và rate limiting cần được triển khai riêng trong ứng dụng thực tế.

### 6.1. Giao diện gửi request và xử lý kết quả

```javascript
async function loadOrder(orderId, titleElement, errorElement) {
  errorElement.textContent = "";
  titleElement.textContent = "Đang tải...";

  const response = await fetch("/api/orders/" + encodeURIComponent(orderId), {
    method: "GET",
    credentials: "same-origin",
    headers: { Accept: "application/json" }
  });

  if (response.status === 401) {
    titleElement.textContent = "";
    errorElement.textContent = "Vui lòng đăng nhập.";
    return;
  }

  if (response.status === 404) {
    titleElement.textContent = "";
    errorElement.textContent = "Không tìm thấy đơn hàng.";
    return;
  }

  if (!response.ok) {
    titleElement.textContent = "";
    errorElement.textContent = "Không thể tải đơn hàng.";
    return;
  }

  const order = await response.json();
  titleElement.textContent = "Đơn #" + order.id + ": " + order.status;
}
```

Nếu mạng lỗi hoặc `response.json()` thất bại, hàm sẽ phát sinh exception; ứng dụng thực tế nên bắt lỗi ở tầng gọi để thông báo thích hợp và giữ giao diện nhất quán. `credentials: "same-origin"` chỉ phù hợp khi frontend và API thuộc cùng origin; nếu khác origin, cần thiết kế CORS, cookie/token và bảo vệ CSRF một cách nhất quán.

### 6.2. API chuyển request thành thao tác nghiệp vụ

```python
from contextlib import closing
import sqlite3
from fastapi import Depends, FastAPI, HTTPException

app = FastAPI()

# Hàm này giả định được cài ở module xác thực thật.
# Không lấy user_id trực tiếp từ query/body do client khai báo.
def get_current_user():
    raise NotImplementedError("Tích hợp hệ thống xác thực của ứng dụng")

def find_order_for_user(order_id: int, user_id: int):
    with closing(sqlite3.connect("demo.db")) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT id, status, total_cents "
            "FROM orders WHERE id = ? AND owner_id = ?",
            (order_id, user_id),
        ).fetchone()
        return dict(row) if row else None

@app.get("/api/orders/{order_id}")
def get_order(order_id: int, user=Depends(get_current_user)):
    order = find_order_for_user(order_id, user.id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order
```

Dấu `?` đảm bảo tham số được truyền tách biệt khỏi cú pháp SQL trong `sqlite3`. Bộ lọc `owner_id = ?` lấy ID từ user do hệ thống xác thực cung cấp; điều này bảo vệ trường hợp truy cập chéo đơn khi quy tắc là mỗi người chỉ xem đơn của mình. Sử dụng `404` cho đối tượng ngoài quyền có thể tránh tiết lộ sự tồn tại của đơn, nhưng cần thống nhất với chính sách bảo mật và API contract.

**Giới hạn ví dụ:** hàm `get_current_user` cố tình chưa cài vì cơ chế phiên/token phụ thuộc hệ thống; không nên chạy endpoint này như một ứng dụng sẵn sàng triển khai. Tài khoản DB trong thực tế phải có quyền phù hợp; kết nối, connection pooling, quản lý transaction và logging phải được thiết kế theo framework và tải dự kiến.

### 6.3. Gắn vị trí kiểm tra vào chuỗi

| Vị trí | Điều cần hỏi | Bằng chứng |
| --- | --- | --- |
| Frontend gọi `fetch` | URL nào được tạo? Dữ liệu có bị đưa vào HTML không an toàn không? | Source JavaScript, Network tab |
| Middleware xác thực | Session/token được kiểm tra thế nào? | Cấu hình, mã xác thực, response 401 |
| API handler | `order_id` được parse, validate và xử lý lỗi ra sao? | Route/handler, request hợp lệ và không hợp lệ |
| Service | Có kiểm tra quyền sở hữu/tenant theo nghiệp vụ không? | Kiểm thử nhiều tài khoản; code authorization |
| Repository | Giá trị có đi qua placeholder không? | Query, API driver, SAST source-to-sink |
| DB | Constraint và quyền DB có đúng không? | Schema, quyền DB, transaction test |
| Response | Trường nào được trả cho client? Có cache dữ liệu riêng không? | JSON response, header, schema |

## 7. Quan sát luồng dữ liệu khi xử lý sự cố

Khi có thông báo “không xem được đơn hàng”, nên lần theo đường đi thực tế theo thứ tự hợp lý.

1. **Tại trình duyệt:** mở Developer Tools → Network, xem URL, method, status và response. Không chia sẻ cookie/token thật trong ảnh chụp hay log.
2. **Tại API/gateway:** kiểm tra request có đến đúng host và route không; phân biệt lỗi CORS trong browser với HTTP response từ server; kiểm tra routing và auth.
3. **Tại service:** dựa vào request ID/trace ID, xem bước nào trả lỗi nghiệp vụ hoặc không tìm thấy tài nguyên.
4. **Tại repository/DB:** kiểm tra kiểu tham số, điều kiện lọc, transaction, thời gian truy vấn và quyền kết nối. Không thực thi những câu truy vấn làm thay đổi dữ liệu trên hệ thống ngoài phạm vi cho phép.
5. **Ở chiều response:** xác minh status, JSON contract và cách frontend xử lý lỗi.

Ví dụ dùng `curl` trên môi trường được cho phép, với danh tính kiểm thử phù hợp:

```bash
curl -i -H "Accept: application/json" \
  https://staging.example.test/api/orders/42
```

Nếu API yêu cầu phiên, request trên có thể trả `401` như mong đợi; điều đó không chứng minh route bên trong đã được kiểm thử. Địa chỉ `staging.example.test` chỉ là placeholder.

### 7.1. Correlation ID và distributed tracing

Trong hệ thống nhiều service, một request có thể qua frontend → gateway → order service → payment service → DB. Việc đưa **request ID** hoặc trace context qua các bước giúp ghép log và thời gian xử lý. Hãy phân biệt:

- **Log:** ghi sự kiện quan trọng như yêu cầu bị từ chối quyền, lỗi DB, retry.
- **Metric:** thống kê tỉ lệ lỗi, độ trễ, lượng request, thời gian truy vấn.
- **Trace:** mô tả những span/đoạn xử lý thuộc cùng một request, giúp xác định điểm nghẽn.

Mã định danh request không nên chứa PII hay credential. Cần redaction với header nhạy cảm và body có thông tin cá nhân. HTTP trace có thể giúp xác định **đường thực thi đã xảy ra**; bản thân nó không đảm bảo mọi hành vi đều an toàn.

### 7.2. Phân biệt nguyên nhân của các phản hồi tương tự

| Quan sát | Khả năng cần kiểm tra | Điều chưa thể kết luận |
| --- | --- | --- |
| Frontend báo lỗi mạng | DNS, TLS, kết nối, CORS, timeout, JavaScript | Chưa biết request đã tới handler hay chưa |
| API trả `401` | Session hết hạn, thiếu credential, token không hợp lệ | Chưa kiểm được logic nghiệp vụ sau xác thực |
| API trả `403` | Chính sách role/permission từ chối | Chưa chắc mọi object-level authorization đều đúng |
| API trả `404` | Sai route, tài nguyên không tồn tại, hoặc ẩn tài nguyên ngoài quyền | Chưa biết bản ghi DB có tồn tại |
| API trả `500` | Lỗi code, phụ thuộc, DB, cấu hình | Không thể suy nguyên nhân chỉ từ status |
| API trả `200` nhưng hiện sai dữ liệu | Lỗi chọn bản ghi, cache, serializer, thiếu phân quyền, frontend render | Không thể coi 200 là bằng chứng đúng chức năng hoặc bảo mật |

## 8. SAST và DAST nhìn vào luồng này ở đâu?

Đây là mối liên hệ trực tiếp giữa nền tảng web và mục tiêu module DevSecOps SAST/DAST.

### 8.1. Góc nhìn của SAST: phân tích đường đi của dữ liệu trong mã

Một rule SAST có thể theo dõi:

```text
Nguồn (source)                    Biến đổi                 Đích (sink)
order_id từ URL  ───────────> service / repository ───> SQL execute
search từ query  ───────────> render template ────────> HTML output
URL từ request   ───────────> HTTP client ────────────> request bên ngoài
```

Với Semgrep hoặc CodeQL, việc có phát hiện hay không tùy **tập source code thực sự quét**, rule, khả năng phân tích luồng dữ liệu, ngôn ngữ và framework. Một dòng SQL được xây từ đầu vào không tin cậy có thể được chỉ ra trước khi ứng dụng triển khai. Tuy nhiên, SAST có thể không biết gateway đang route thế nào, cookie thực tế có thuộc tính gì, session test có quyền nào hoặc dữ liệu trong DB tại thời điểm vận hành.

**Hành động khi có finding SAST:** lần từ dòng báo cáo tới nguồn dữ liệu, kiểm tra nhánh thực thi và các lớp kiểm soát khác; nếu phù hợp thì sửa mã, thêm regression test và quét lại. Không coi mọi cảnh báo tự động là đã khai thác được.

### 8.2. Góc nhìn của DAST: thử đường đi từ bên ngoài

Một lượt DAST có thể:

1. Gửi request tới `GET /api/orders/42` và các tham số thử nghiệm trong phạm vi được phép.
2. Quan sát status, body, header, cookie, độ trễ và các dấu hiệu lỗi ứng dụng đang chạy.
3. Dùng tài khoản A và B với dữ liệu thử nghiệm để kiểm tra phân quyền theo đối tượng.
4. Kiểm tra các route theo OpenAPI và workflow đã xác thực.

OWASP ZAP giúp khám phá và phân tích ứng dụng HTTP. **Quét baseline/passive** hữu ích cho kiểm tra ban đầu nhưng thường không đủ để chứng minh SQL injection hay BOLA; cần bài test thích hợp, tài khoản, dữ liệu và kiểm thử chủ động khi được cho phép.

DAST có thể quan sát lỗi do ứng dụng, gateway hoặc cấu hình kết hợp tạo ra, nhưng **không tự thấy mọi đường code**. API không được crawl, chưa đăng nhập, thiếu dữ liệu trạng thái hoặc chức năng chạy qua queue có thể nằm ngoài phạm vi.

### 8.3. Bảng đối chiếu vị trí và phép kiểm tra

| Vị trí trong luồng | Rủi ro minh họa | SAST có thể giúp | DAST / kiểm thử động có thể giúp |
| --- | --- | --- | --- |
| Frontend render dữ liệu API | DOM XSS | Tìm nguồn không tin cậy đi tới `innerHTML` / sink nguy hiểm | Thử dữ liệu có ký tự đặc biệt trong môi trường kiểm thử và quan sát DOM |
| API parse request | Input không an toàn, tham số không được kiểm tra | Xem validation và xử lý dữ liệu | Gửi request thiếu trường/sai kiểu/vượt giới hạn |
| API/session | Thiếu kiểm tra xác thực, cấu hình cookie không phù hợp | Soát middleware và sử dụng session | Thử anonymous, session hết hạn, kiểm tra response header/cookie |
| Service phân quyền | BOLA/IDOR, vượt vai trò | Gợi ý điểm thiếu kiểm tra quyền nếu rule hiểu code | So sánh kết quả giữa A/B/admin với đối tượng khác nhau |
| Repository/DB | SQL injection, sai điều kiện query | Tìm nối chuỗi SQL, source-to-sink | Thử input hợp lệ/bất thường trên endpoint đã bao phủ; quan sát kết quả |
| Hạ tầng runtime | Header/CORS/redirect/cấu hình sai | Có thể kiểm nếu cấu hình thuộc phạm vi rule/IaC phù hợp | Kiểm tra chính bản triển khai được phép |
| Message queue/job nền | Xử lý nội dung message không an toàn | Theo dõi dữ liệu trong consumer code | Dùng harness hoặc kịch bản tích hợp cho message; web DAST có thể không chạm tới |

**Không lấy kết quả của một kỹ thuật để phủ định ngay kỹ thuật kia.** Ví dụ DAST không phát hiện SQL injection có thể vì nó chưa gọi đúng endpoint hoặc chưa có kịch bản; SAST không phát hiện BOLA có thể vì quy tắc nghiệp vụ chỉ thể hiện khi dùng nhiều tài khoản.

## 9. Đưa phép kiểm tra vào CI/CD theo đường dữ liệu

```mermaid
flowchart LR
    A["Commit / Pull Request"] --> B["SAST: Semgrep / CodeQL"]
    B --> C["Build + unit / integration tests"]
    C --> D["Triển khai staging"]
    D --> E["DAST: ZAP / API scenarios"]
    E --> F["Xác minh, sửa, kiểm thử lại"]
    F --> G["Phê duyệt phát hành theo rủi ro"]
```

Cách phân chia có ích cho một API đơn hàng:

- **Trên pull request:** chạy SAST cho code frontend, controller, service và repository; kiểm tra query, xuất HTML, thao tác với tài nguyên, phân quyền. Thêm unit test cho business rule và integration test truy vấn DB.
- **Sau khi triển khai staging:** chạy DAST trên host hợp lệ; nhập API contract, cấu hình test account, session, dữ liệu A/B và các workflow cần xét. Ghi lại môi trường, phiên bản image, phương thức HTTP và role đã kiểm tra.
- **Khi có finding:** kết nối endpoint DAST tới handler và code tương ứng; hoặc từ finding SAST tới endpoint/case tái hiện. Phân loại cảnh báo sai bằng bằng chứng, tránh tắt rule quá rộng.
- **Trước khi phát hành:** xác minh lỗi đã sửa, regression test đã chạy và các khoảng trống kiểm thử quan trọng được nêu rõ.

Ví dụ lệnh khởi đầu, **không tự động thay cho việc cấu hình phạm vi**:

```bash
# Quét mã ở đường dẫn đã chọn; thay bằng cấu trúc repo thực tế.
semgrep scan --config auto services/order-api

# Quét baseline trên staging được cho phép.
zap-baseline.py -t https://staging.example.test -J zap-report.json
```

CodeQL là lựa chọn khác cho SAST khi có ngôn ngữ, cơ sở dữ liệu phân tích và query pack phù hợp. Với ZAP, baseline chủ yếu crawl và phân tích thụ động; các phép thử chủ động phải tuân thủ phạm vi, tài khoản và điều kiện kiểm thử được phê duyệt. Không chạy scan có khả năng thay đổi dữ liệu trên môi trường ngoài quyền kiểm thử.

## 10. Bài tập: lần theo dữ liệu và tìm điểm cần bảo vệ

### Bài tập A: “Đổi ID thì xem được đơn của người khác”

**Đề:** Người dùng A xem `/orders/42` bình thường. Khi đổi ID trên URL, API vẫn trả đơn thuộc người B.

**Phân tích:** Dữ liệu đi từ path frontend đến handler, service và repository. Dù câu SQL đã được tham số hóa, thiếu kiểm tra quyền theo đối tượng vẫn tạo lỗi BOLA. Cần sửa chính sách truy xuất theo danh tính server và kiểm thử A→A, A→B, B→A, cùng các vai trò đặc biệt nếu có.

### Bài tập B: “Nhập ký tự lạ làm lỗi tìm kiếm”

**Đề:** Khi nhập chuỗi chứa dấu nháy vào ô tìm kiếm, API trả `500`.

**Phân tích:** Cần kiểm tra request ở frontend, log API và câu query của repository. Có thể là lỗi escape, thiếu validation hoặc nối chuỗi SQL không an toàn; status `500` một mình không chứng minh SQL injection. Dùng SAST tìm đường source-to-sink, sửa truy vấn tham số hóa và thêm regression test với đầu vào đặc biệt.

### Bài tập C: “Máy quét báo sạch nhưng màn hình quản trị lỗi”

**Đề:** ZAP chạy không có tài khoản đăng nhập và không báo phát hiện; sau đó admin kiểm tra `/admin/orders` thấy response để lộ dữ liệu thừa.

**Phân tích:** Scope DAST không có quyền truy cập admin, vì vậy tính năng ấy chưa được đánh giá. Cần bổ sung context đăng nhập, API contract, tài khoản được cấp phép và kịch bản role; dùng SAST kiểm tra serializer/DTO và chính sách phân quyền.

### Bài tập D: “Người dùng gửi tổng tiền thấp hơn trên frontend”

**Đề:** Request tạo đơn chứa `total_cents` do frontend tính, người gọi sửa trường này thành `1` và server vẫn tạo đơn với giá tương ứng.

**Phân tích:** Đây là vi phạm ranh giới tin cậy client–server. API có thể nhận danh sách mã hàng/số lượng, nhưng service phải xác định giá thực tế từ nguồn server, áp dụng giảm giá hợp lệ và kiểm tra trạng thái trước khi ghi DB. Cần kiểm thử request tùy biến với các giá trị tổng tiền không đúng.

### Bài tập E: “UI báo không thành công nhưng DB đã tạo đơn”

**Đề:** Khi gửi `POST /api/orders`, frontend hết thời gian chờ và người dùng nhấn lại; DB có hai đơn giống nhau.

**Phân tích:** Response có thể thất lạc sau khi transaction đã commit. Cần phân biệt lỗi truyền thông với kết quả nghiệp vụ, thiết kế retry và idempotency cho yêu cầu tạo đơn, kiểm tra log/trace, bổ sung test khi request lặp.

## 11. Checklist đọc một luồng dữ liệu web

Dùng các câu hỏi sau khi review code hoặc kết quả kiểm thử:

1. **Điểm bắt đầu:** dữ liệu đến từ path, query, body, header, cookie, DB hay dịch vụ ngoài? Ai có quyền kiểm soát giá trị này?
2. **Đường đi:** frontend gọi endpoint nào; gateway rewrite ra sao; handler và service nào xử lý; repository/DB table nào liên quan?
3. **Danh tính và quyền:** người gọi được xác minh ở đâu; kiểm tra role, owner/tenant và trạng thái nghiệp vụ ở đâu?
4. **Kiểm soát đầu vào:** validate kiểu, độ dài, định dạng; có parameterized query và kiểm soát sink nguy hiểm không?
5. **Ghi dữ liệu:** có transaction, constraint, xử lý đồng thời và retry phù hợp không?
6. **Chiều response:** trường nào được phép trả, nội dung được escape/render thế nào, cache và log có vô tình lộ dữ liệu không?
7. **Bằng chứng:** SAST đã quét file/rule nào; DAST đã gọi host/method/role/workflow nào; kết quả có tái hiện được không?
8. **Kiểm thử hồi quy:** sau sửa đã có test cho đúng điều kiện gây lỗi và đối tượng/role liên quan chưa?

### Ghi nhớ

- Giao diện **thu thập và hiển thị**, API **nhận request và kiểm tra hợp đồng**, service **thực thi nghiệp vụ và quyền**, repository **truy cập dữ liệu**, DB **lưu trữ và duy trì ràng buộc**.
- Đường dữ liệu có **chiều đi** (request → xử lý → DB) và **chiều về** (DB → DTO → response → giao diện). Lỗ hổng có thể xuất hiện ở cả hai chiều.
- Dữ liệu do client gửi **không đáng tin**, kể cả khi đã validate bằng JavaScript hoặc khi một giá trị trông giống ID hợp lệ.
- **SAST** giúp theo dõi luồng dữ liệu và mẫu nguy hiểm trong mã. **DAST** giúp kiểm tra hành vi của bản triển khai cụ thể từ góc nhìn bên ngoài. Cả hai cần phạm vi và bằng chứng rõ ràng.
- Để xác minh một cảnh báo, hãy **lần từ HTTP request tới handler, quyền, truy vấn và response**, rồi kiểm thử lại sau khi sửa.
