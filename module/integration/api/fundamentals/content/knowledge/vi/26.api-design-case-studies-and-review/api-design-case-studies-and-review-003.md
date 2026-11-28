# Thiết kế API truy vấn có lọc, phân trang và giới hạn kết quả

## 1. Tình huống: một endpoint trả đúng JSON vẫn có thể trả sai tập dữ liệu

Một nền tảng xử lý đơn hàng phục vụ ba bên: ứng dụng bán hàng tra cứu đơn của cửa hàng, nhân viên kho lấy danh sách cần đóng gói, và hệ thống đối soát tổng hợp dữ liệu theo kỳ. Ban đầu API cung cấp:

```http
GET /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

[
  {"id":"ord_101","status":"READY"},
  {"id":"ord_102","status":"PACKING"}
]
```

Khi số đơn tăng tới hàng triệu, team thêm `status`, `warehouseId`, `createdFrom`, `limit` và `cursor`. Một bản phát hành mới vẫn trả `200 OK` cùng JSON hợp schema, nhưng bắt đầu xuất hiện những sự cố:

- Người dùng tenant B nhận được một vài đơn của tenant A.
- Client tải “trang 2” có một đơn trùng trang 1 dù không có lỗi mạng.
- Khi có nhiều đơn có cùng `createdAt`, một số đơn bị bỏ sót.
- `limit=100000` làm database và gateway quá tải.
- Một client thay `status` rồi dùng lại cursor cũ, nhận tập dữ liệu khó giải thích.
- Người đối soát tin rằng `hasMore: false` nghĩa là đã có **toàn bộ** đơn trong khi truy vấn bị chặn bởi một giới hạn nội bộ.
- Ứng dụng thêm `sort=customerEmail` rồi vô tình tiết lộ thứ tự dữ liệu nhạy cảm.
- Cả API origin và SDK đều tính “tổng số đơn”, nhưng một bên đếm trước phân quyền, bên kia đếm sau phân quyền.

**Một API danh sách không chỉ hứa trả mảng JSON.** Nó hứa trả **đúng tập dữ liệu** theo phạm vi được phép, điều kiện lọc, thứ tự, kích thước trang, cách tiếp tục truy vấn và giới hạn tài nguyên đã được công bố.

Bài **“Thiết kế API truy vấn có lọc, phân trang và giới hạn kết quả”** thuộc chương **Tình huống tổng hợp và rà soát hợp đồng API** của module `INTEGRATION_API_FUNDAMENTALS`. Module xây nền tảng thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, từ mô hình request–response, dữ liệu trao đổi và HTTP đến lỗi, phiên bản, tương thích, bảo mật, độ tin cậy và hiệu năng. Bài học dùng một ca thiết kế tổng hợp để kết nối các lựa chọn đó thành một API có thể triển khai và kiểm chứng.

**Kết quả học tập:**

1. Phân tích nhu cầu truy vấn của consumer và chọn filter, search, sort, projection phù hợp.
2. Xây dựng hợp đồng GET collection có **mặc định, giới hạn kết quả, phân trang và lỗi validation** rõ.
3. Thiết kế **cursor/keyset pagination** với thứ tự toàn phần, bảo vệ quyền và ràng buộc cursor với truy vấn.
4. Chọn mức nhất quán/snapshot phù hợp khi danh sách thay đổi giữa các trang.
5. Rà soát cache, privacy, abuse, performance và quan sát vận hành của truy vấn.
6. Viết OpenAPI 3.1, SQL/pseudocode an toàn, ma trận contract tests và tiêu chí review.

## 2. Phân tích consumer trước khi chọn endpoint

Một API có thể được dùng bởi nhiều tác vụ, nhưng **tập dữ liệu cần trả** khác nhau.

| Consumer | Câu hỏi thực sự cần trả lời | Tính năng truy vấn cần thiết |
|---|---|---|
| Nhân viên kho | “Các đơn READY tại kho wh_17 mới nhất?” | `status`, `warehouseId`, thứ tự theo thời gian, page size vừa phải |
| Chăm sóc khách hàng | “Những đơn của khách cust_42 trong 30 ngày?” | `customerId` có kiểm quyền, khoảng thời gian, kết quả mới nhất |
| Quản lý vận hành | “Có bao nhiêu đơn SHIPPED theo từng ngày?” | Aggregate endpoint/report, không tải toàn bộ orders rồi tự đếm |
| Batch đối soát | “Xuất tất cả đơn thuộc kỳ tháng trước theo snapshot?” | Export job, snapshot/filter semantics, pagination hoặc file |
| Ứng dụng di động | “20 đơn gần đây của người đăng nhập?” | Projection nhẹ, giới hạn nhỏ, cursor ổn định |

Nếu chỉ một nhân viên kho cần 20 bản ghi để đóng gói, việc trả 10.000 đơn rồi để client lọc tại chỗ vừa tốn băng thông vừa có thể lộ dữ liệu ngoài quyền.

### 2.1. Câu hỏi thiết kế đầu vào

- Bên nào **sở hữu dữ liệu**; tenant/user lấy từ credential hay từ query?
- Consumer cần **list summaries** hay toàn bộ resource?
- Truy vấn có cần kết quả ổn định khi dữ liệu đang được thêm/sửa/xóa?
- Lọc theo chính xác, khoảng giá trị, prefix text hay full-text search?
- Sort nào thật sự cần? Có thể dùng một thứ tự mặc định nhất quán không?
- Khối lượng kết quả tối đa/độ lớn mỗi item và tần suất gọi dự kiến?
- Client muốn đọc một trang, duyệt nhiều trang hay export toàn bộ?
- Có dữ liệu nhạy cảm làm search/filter/sort phải bị giới hạn quyền không?
- Consumer có biết cách dùng cursor, xử lý invalid/expired cursor và dữ liệu thay đổi không?
- Hệ thống có phải bảo đảm kết quả **snapshot** hay chấp nhận live feed không?

### 2.2. Mục tiêu thiết kế thay vì “hỗ trợ mọi truy vấn”

Thiết kế tốt là cung cấp **đủ biểu thức truy vấn cho các tác vụ được hỗ trợ**, không biến API thành SQL tự do từ Internet. Mỗi filter/sort cần có nghĩa, validation, index/performance budget và quyền truy cập.

## 3. Từ yêu cầu đến một hợp đồng GET collection

Ta chọn endpoint:

```http
GET /v1/orders?status=READY&warehouseId=wh_17&createdFrom=2026-11-01T00%3A00%3A00Z&createdBefore=2026-12-01T00%3A00%3A00Z&sort=-createdAt,-id&limit=2 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "id": "ord_410",
      "status": "READY",
      "warehouseId": "wh_17",
      "createdAt": "2026-11-25T10:30:00Z",
      "totalAmountMinor": 125000,
      "currency": "VND"
    },
    {
      "id": "ord_409",
      "status": "READY",
      "warehouseId": "wh_17",
      "createdAt": "2026-11-25T10:15:00Z",
      "totalAmountMinor": 97500,
      "currency": "VND"
    }
  ],
  "page": {
    "limit": 2,
    "hasMore": true,
    "nextCursor": "cursor_example_page_2"
  }
}
```

`nextCursor` trong ví dụ chỉ là **giá trị giả** để đọc tài liệu; production phải sinh opaque token và bảo vệ nội dung theo chính sách. Dữ liệu trong ví dụ là synthetic, không dùng token hay tên khách thật.

### Hợp đồng ban đầu được chọn

| Đặc tính | Quyết định ví dụ | Lý do |
|---|---|---|
| Collection | `GET /v1/orders` | Đọc tập tài nguyên, không tạo effect nghiệp vụ |
| Quyền | Token xác thực + tenant/object-level access | Không cho caller tự xem toàn kho |
| Bộ lọc | `status`, `warehouseId`, `customerId`, `createdFrom`, `createdBefore` | Phục vụ tác vụ cụ thể |
| Sort | `-createdAt,-id` mặc định | Mới nhất trước, tie-breaker duy nhất |
| Page size | Mặc định 50; từ 1 đến 200 | Kết quả vừa phải, có mức trần |
| Pagination | Cursor, không lộ offset | Phù hợp tập dữ liệu biến động và quy mô lớn |
| Response | `items` + `page` | Bao rõ điều kiện đi tiếp |
| Consistency | Live keyset theo data committed nhìn thấy khi đọc | Không hứa snapshot tuyệt đối |
| Search toàn văn | Chưa mở trên endpoint này | Tránh ngữ nghĩa/chi phí không kiểm soát |
| Tổng số | Không trả `totalCount` mặc định | Tránh count nặng và gây nhầm lẫn |
| Cache | `private, no-store` cho ví dụ có dữ liệu người dùng | Tránh lưu ngoài ý định |
| Export hàng loạt | Một workflow riêng | Không ép list endpoint làm batch export |

Những giới hạn là **số giả định để minh họa thiết kế**, không phải quy định chung cho mọi API.

## 4. Xác định tập kết quả đúng: tập quyền trước, tập lọc sau

Một cách hình dung:

```text
S = Tất cả orders trong hệ thống
A = Những orders caller được phép đọc
F = Những orders thỏa filter nghiệp vụ
R = Những orders trong A ∩ F
P = Một trang được chọn từ R theo thứ tự đã công bố
```

Kết quả trả cho client là `P`, **không phải** chọn một trang từ `S` rồi xóa các đơn không thuộc `A`.

### Trình tự logic

```mermaid
flowchart TD
    A[Request + credential] --> B[Authenticate and authorize collection access]
    B --> C[Derive tenant/object/field scope]
    C --> D[Validate filter, sort, limit, cursor]
    D --> E[Build authorized filtered query]
    E --> F[Apply deterministic order]
    F --> G[Apply cursor boundary and page limit + 1]
    G --> H[Project allowed response fields]
    H --> I[Build page metadata, return response]
```

Trong implementation thật, phần validation và authorization có thể xảy ra ở nhiều tầng; điểm không đổi là **không để dữ liệu nằm ngoài scope lọt vào quá trình tạo response hoặc count**.

### Phản ví dụ

```text
Sai:
  SELECT all orders ORDER BY created_at DESC LIMIT 50
  filter unauthorized tenant in application memory

Hậu quả:
  - Người dùng có thể nhận trang rỗng dù còn đơn hợp lệ ở trang sau.
  - hasMore và cursor bị tính theo tập không có quyền.
  - totalCount có thể tiết lộ quy mô của tenant khác.
  - Rất khó bảo đảm không rò data qua logs/cache.
```

**Giới hạn và phân trang phải áp dụng trên tập đã được lọc theo quyền**, hoặc một cơ chế truy vấn tương đương có bằng chứng bảo đảm cùng kết quả.

## 5. Thiết kế bộ lọc theo tác vụ và type

Các query parameters của ví dụ:

| Parameter | Type/ngữ nghĩa | Quy tắc |
|---|---|---|
| `status` | Một giá trị enum `READY, PACKING, SHIPPED, CANCELLED` | Exact match; unknown value bị từ chối |
| `warehouseId` | ID của kho được cấp quyền | Exact match; không tiết lộ kho ngoài scope |
| `customerId` | ID khách hàng | Chỉ sử dụng khi consumer có quyền tra cứu khách |
| `createdFrom` | RFC 3339 timestamp inclusive | `createdAt >= createdFrom` |
| `createdBefore` | RFC 3339 timestamp exclusive | `createdAt < createdBefore` |
| `sort` | Chuỗi được cho phép, mặc định `-createdAt,-id` | Không nhận biểu thức SQL tự do |
| `limit` | Integer, default 50, max 200 | Không silently clamp |
| `cursor` | Token opaque server cấp | Gắn với scope/filter/sort và thời hạn |

### 5.1. Exact match khác text search

`status=READY` là exact enum filter. `customerName=an` có thể là substring, prefix, case-insensitive hay full-text; nếu không định nghĩa rõ, consumer không thể dự đoán kết quả. Trường hợp tìm tên có thể cần endpoint `/orders/search` với semantics riêng và kiểm quyền chặt hơn.

### 5.2. Ranh giới thời gian nửa mở

Dùng:

\[
createdAt \in [createdFrom,\ createdBefore)
\]

Ví dụ:

```text
createdFrom   = 2026-11-01T00:00:00Z  (bao gồm)
createdBefore = 2026-12-01T00:00:00Z  (không bao gồm)
```

Điều này giúp truy vấn các kỳ liên tiếp không trùng tại biên, miễn client dùng cùng timezone/precision và server hiểu thống nhất.

### 5.3. Không dùng `createdBefore=2026-11-30 23:59:59`

Timestamp có thể có microseconds/nanoseconds, khiến nhiều bản ghi sau 23:59:59 bị bỏ qua. **Biên exclusive** giảm lỗi này.

### 5.4. Ngày và timezone

Một query “đơn ngày 27/11 tại Việt Nam” không tương đương tự động với `2026-11-27T00:00:00Z` đến ngày sau UTC. Cần chuyển ngày theo timezone nghiệp vụ sang khoảng UTC tương ứng, tính đúng DST nếu timezone có DST. Server nên nhận ISO/RFC 3339 timestamp có offset rõ, hoặc định nghĩa local date + timezone như một filter riêng.

### 5.5. Giới hạn khoảng thời gian

Có thể áp giới hạn, ví dụ `createdBefore - createdFrom <= 90 ngày` cho interactive queries. Nếu cần kỳ dài hơn, dùng export workflow. **Đây là chính sách API**, phải công bố và kiểm thử, không phải tự silently cắt khoảng.

## 6. Ngữ nghĩa kết hợp filter và trường rỗng

Giả sử request:

```http
GET /v1/orders?status=READY&warehouseId=wh_17&createdFrom=2026-11-01T00%3A00%3A00Z HTTP/1.1
```

Hợp đồng nên ghi:

```text
status = READY
AND warehouseId = wh_17
AND createdAt >= 2026-11-01T00:00:00Z
AND order thuộc phạm vi caller được phép.
```

Nếu API sau này hỗ trợ nhiều statuses:

```http
GET /v1/orders?status=READY,PACKING HTTP/1.1
```

cần công bố `status=READY,PACKING` có nghĩa **status thuộc tập** chứ không phải literal string, và quy định whitespace, duplicate values, max số phần tử. Không tự nhận comma-separated nếu schema hiện tại chỉ hỗ trợ một enum.

### 6.1. Không có filter và giá trị rỗng

- Không gửi `status`: không giới hạn theo trạng thái trong scope được phép.
- `status=`: input không hợp lệ nếu contract chỉ nhận enum không rỗng.
- `status=null`: chuỗi literal `null`, không phải JSON null.
- `status=READY&status=PACKING`: phải có policy rõ; trong ví dụ này **reject duplicate singular parameter**.
- `status=ready`: reject nếu case-sensitive enum; không tự lower-case nếu hợp đồng chưa công bố.
- Query string có unknown key: reject theo policy, không âm thầm bỏ typo quan trọng.

### 6.2. Khi filter không match dữ liệu nào

Một request hợp lệ nhưng không có kết quả trả `200 OK` với:

```json
{"items":[],"page":{"limit":50,"hasMore":false,"nextCursor":null}}
```

Không trả `404` chỉ vì collection query hợp lệ không có item. `404` có nghĩa riêng với tài nguyên hoặc route không tìm thấy; tài nguyên collection vẫn tồn tại.

### 6.3. Phân biệt lỗi filter với không có quyền

`warehouseId` không thuộc quyền caller có thể được xử lý bằng empty result hoặc lỗi quyền/không tìm thấy theo chính sách bảo mật đã công bố. Không dùng error message tiết lộ “kho này tồn tại nhưng thuộc tenant khác” khi caller không có quyền biết thông tin đó.

## 7. Không biến query API thành SQL từ phía consumer

Các tham số cần được ánh xạ qua allowlist:

```text
Allowed filters:
  status, warehouseId, customerId,
  createdFrom, createdBefore

Allowed sort:
  "-createdAt,-id" (default)
  "createdAt,id"   (if explicitly supported)

Not allowed:
  sort=customerEmail
  where=status%3DREADY%20OR%201%3D1
  filter=arbitrary_sql_expression
  orderBy=someInternalDatabaseColumn
```

### 7.1. Tại sao chỉ parameterized values chưa đủ?

Trong SQL, **values** thường có thể bind parameter, nhưng tên column và hướng sort không nên nhận thẳng từ input rồi nối chuỗi. Dùng mapping field names sang cột/biểu thức đã duyệt, và chuẩn bị truy vấn có cấu trúc.

### 7.2. Quyền truy vấn một field khác quyền hiển thị field đó

Một consumer có thể không được xem email nhưng vẫn suy ra thông tin nhạy cảm qua filter `customerEmail=...` hoặc sort theo email. Field-level authorization cần xét cả **filter, search, sort, projection, count và error messages**, không chỉ body.

### 7.3. Không cho query tùy ý tính toán dữ liệu nhạy cảm

Những filter có thể bị lạm dụng để làm membership oracle, ví dụ thử hàng loạt email/phone IDs rồi phân biệt count=0 và count=1. Cần giới hạn field, mục đích, quota và logging an toàn.

## 8. Sắp xếp xác định để phân trang không bỏ sót

Chỉ dùng `ORDER BY created_at DESC` có thể không đủ. Nhiều đơn được tạo cùng một thời điểm:

```text
ord_410 createdAt=2026-11-25T10:30:00Z
ord_409 createdAt=2026-11-25T10:15:00Z
ord_408 createdAt=2026-11-25T10:15:00Z
ord_407 createdAt=2026-11-25T10:15:00Z
```

Nếu hai requests chạy ở các DB nodes khác nhau, thứ tự giữa những bản ghi có cùng `createdAt` có thể thay đổi. Một client dùng cursor chỉ chứa timestamp sẽ không phân biệt được `ord_409`, `ord_408`, `ord_407` tại cùng timestamp.

### Chọn thứ tự toàn phần

```sql
ORDER BY created_at DESC, id DESC
```

Giả sử `id` duy nhất và so sánh theo thứ tự ổn định tại DB, cặp `(created_at, id)` là khóa sắp xếp đủ phân biệt. Nếu `id` là text có collation không thống nhất, cần định nghĩa so sánh ổn định hoặc dùng một khóa tie-breaker kỹ thuật thích hợp.

### Nguyên tắc

- **Thứ tự phải xác định** trong phạm vi tập query.
- Có tie-breaker unique.
- Cursor phải mang đủ vị trí để đi tiếp.
- Nếu cho sort khác, mọi sort được hỗ trợ đều cần tie-breaker và index/chi phí tương ứng.
- Sort theo giá trị có thể đổi (`status`, `updatedAt`) có nguy cơ bản ghi di chuyển qua biên giữa các trang; phải công bố consistency policy.

**Mặc định nên chọn một thứ tự hữu ích cho tác vụ và giữ ổn định**. Không bắt client biết đến cột nội bộ vô nghĩa nhưng cũng không hứa mọi kết quả sẽ có thứ tự “tự nhiên” của database.

## 9. Chọn phân trang: offset hay cursor?

Hai cách phổ biến:

### 9.1. Offset/page number

```http
GET /v1/orders?limit=50&offset=5000 HTTP/1.1
```

Ưu điểm: client dễ hiểu trang số 1, 2, 3; phù hợp dữ liệu nhỏ, ổn định, bảng nội bộ.

Nhược điểm: DB có thể phải duyệt/bỏ nhiều hàng khi offset lớn; thêm/xóa item trước offset có thể làm **trùng hoặc thiếu kết quả** giữa hai requests.

### 9.2. Cursor/keyset

```http
GET /v1/orders?limit=50&cursor=<opaque_cursor> HTTP/1.1
```

Ưu điểm: hiệu quả cho nhiều trường hợp khi có index phù hợp; đi tiếp từ vị trí sort đã thấy thay vì bỏ N hàng. Dễ dùng cho feed theo thời gian.

Nhược điểm: khó nhảy trực tiếp tới “trang 17”; cần quản lý cursor, expiry, filter binding và consistency. Một cursor không tự bảo đảm snapshot.

### So sánh ra quyết định

| Tiêu chí | Offset | Cursor/keyset |
|---|---|---|
| Nhảy trang bất kỳ | Dễ hơn | Thường không trực tiếp |
| Dữ liệu lớn, offset sâu | Có thể tốn kém | Thường tốt khi query/index phù hợp |
| Có insert/delete đồng thời | Dễ thay đổi vị trí | Ít bị trượt vị trí, không loại bỏ mọi thay đổi |
| Điều kiện sort | Cần sort ổn định | Cần sort ổn định và biên seek |
| Kiểu client | UI số trang | Feed, infinite scroll, API integration |
| Tổng số trang | Cần count chính xác | Thường không có khái niệm trang cố định |
| Cursors an toàn | Không cần | Có token lifecycle và bảo vệ scope |

**Không có lựa chọn luôn đúng.** Ca này chọn cursor vì consumer thường duyệt danh sách theo thời gian và dữ liệu thay đổi liên tục.

## 10. Cursor phải gắn với trạng thái truy vấn, không chỉ vị trí

Một cursor hợp lệ cần đủ dữ liệu để server khôi phục **vị trí trong cùng tập kết quả**. Về mặt khái niệm:

```json
{
  "version": 1,
  "queryFingerprint": "hash_of_normalized_filters_and_sort",
  "scopeBinding": "opaque_tenant_and_authorization_scope_binding",
  "last": {
    "createdAt": "2026-11-25T10:15:00Z",
    "id": "ord_409"
  },
  "issuedAt": "2026-11-27T08:00:00Z",
  "expiresAt": "2026-11-27T08:15:00Z"
}
```

**Đây là nội dung khái niệm**, không được gửi JSON này như cursor công khai. Trong ví dụ production, server cấp một token opaque có integrity protection (ký/MAC hoặc tham chiếu tới state server). Nếu payload chứa thông tin nhạy cảm, **chữ ký không mã hóa**: cần tránh đưa thông tin nhạy cảm hoặc dùng encryption + integrity phù hợp.

### 10.1. Cursor cần ràng buộc những gì?

- API/contract version hoặc token version.
- Tập filter đã được chuẩn hóa.
- Sort order và tie-breaker.
- Tenant/principal scope theo chính sách quyền.
- Vị trí cuối cùng của trang.
- Expiry và thuật toán/key rotation nếu dùng token ký.
- Snapshot ID/high-water mark nếu API hứa snapshot.
- Có thể bao gồm page-size policy nếu việc đổi `limit` bị cấm hoặc cần kiểm soát.

### 10.2. Không cho dùng lại cursor khi đổi filter

```text
Page 1:
  status=READY, warehouseId=wh_17, limit=50
  → cursor K

Page 2 sai:
  status=SHIPPED, warehouseId=wh_17, cursor=K

Expected:
  Reject cursor/query mismatch, không trả tập lẫn lộn.
```

Một API có thể yêu cầu client gửi lại filter/sort cùng cursor, hoặc tự mã hóa query trong cursor rồi chỉ cho gửi cursor. **Chọn một contract**; ví dụ này yêu cầu query giữ nguyên, `limit` có thể giữ nguyên để đơn giản.

### 10.3. Cursor không phải authorization token

Dù token được ký, server phải tái xác minh quyền hiện tại ở mỗi request. Một cursor từng hợp lệ không cho caller quyền tiếp tục đọc khi tenant membership đã thay đổi.

## 11. Keyset query: cách lấy trang kế tiếp với sort giảm dần

Giả định một số thứ tự:

```text
Page 1, limit=2:
  ord_410  2026-11-25T10:30:00Z
  ord_409  2026-11-25T10:15:00Z

Cursor after ord_409.

Page 2:
  ord_408  2026-11-25T10:15:00Z
  ord_407  2026-11-25T10:15:00Z
```

Với `ORDER BY created_at DESC, id DESC`, biên seek đúng là:

```sql
WHERE
  (
    created_at < :last_created_at
    OR (
      created_at = :last_created_at
      AND id < :last_id
    )
  )
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
```

Đoạn này **chỉ minh họa phần cursor boundary**, còn truy vấn thật phải gắn tenant/permission filters, các filter nghiệp vụ, snapshot conditions và parameterization.

### 11.1. Vì sao cần dấu nhỏ hơn?

Nếu sort DESC, các phần tử **sau** cursor có sort keys nhỏ hơn. Nếu sort ASC, điều kiện đảo dấu. Khi sort gồm trường nullable hoặc nhiều hướng khác nhau, seek predicate phải được thiết kế theo total ordering có xử lý null/collation rõ ràng.

### 11.2. Lấy limit + 1 để xác định hasMore

Với `limit=2`, query lấy tối đa 3 bản ghi:

- Trả tối đa 2 trong `items`.
- Nếu có phần tử thứ ba thì `hasMore=true`.
- Cursor lấy vị trí **item cuối thực sự trả**, không lấy item thứ ba (vì sẽ bỏ qua nó).
- Nếu không có phần tử thứ ba thì `hasMore=false`, `nextCursor=null`.

**Không dùng limit+1 thay cho authorization**. Trước khi xét page size, truy vấn đã phải tạo tập được phép đọc.

### 11.3. Trang rỗng nhưng có more?

Trong hợp đồng đã lọc quyền trước khi phân trang, khi không còn kết quả thì `items=[]`, `hasMore=false`. Nếu dùng authorization hậu xử lý khiến trang rỗng nhưng phía dưới còn kết quả, đó là dấu hiệu thiết kế sai; đừng vá bằng cách vòng lặp fetch những trang không có quyền.

## 12. hasMore, nextCursor và totalCount: mỗi thứ có nghĩa riêng

Response:

```json
{
  "items": [],
  "page": {
    "limit": 50,
    "hasMore": false,
    "nextCursor": null
  }
}
```

Ý nghĩa `hasMore=false` trong thiết kế này: **không còn item nào sau boundary trong tập kết quả mà query vừa quan sát, theo semantics consistency của endpoint**. Nó không hứa những item mới sẽ không được tạo sau đó.

### 12.1. Không bắt buộc phải có totalCount

Count chính xác:

```json
{"totalCount": 1502387}
```

có thể gây full-scan/aggregate tốn chi phí, nhất là sau permission joins, filter phức tạp hoặc dataset thay đổi. Trong ca này **không trả totalCount mặc định**. Nếu UI cần count, có thể:

- Có endpoint count riêng có budget và quyền.
- Trả approximate count được đánh dấu rõ.
- Dùng async aggregate/report job.
- Tính count ở snapshot được chỉ định nếu nghiệp vụ đòi chính xác.

### 12.2. totalCount không được tính trước authz

Nếu client được xem 150 đơn nhưng toàn hệ thống có 1 triệu, `totalCount:1000000` có thể rò thông tin. Count phải theo **scope được phép và filter**, hoặc không trả.

### 12.3. Không có khái niệm “trang cuối vĩnh viễn” cho feed live

Ở `hasMore=false` hôm nay, ngày mai có thể có đơn mới. Một client muốn đồng bộ thay đổi liên tục nên dùng change feed/event/webhook với watermark/sequence theo contract thay vì chạy lại toàn bộ list như một CDC protocol không chính thức.


## 13. Danh sách thay đổi giữa hai lần gọi: hợp đồng nhất quán phải rõ

Một feed đơn hàng thường không đứng yên. Trong lúc client đang xem trang 1, các đơn mới được tạo, một đơn đổi trạng thái, hoặc một đơn bị hủy.

### 13.1. Có đơn mới ở phía trước cursor

Giả sử sort `-createdAt,-id` và trang 1 đã trả những đơn mới nhất đến `ord_409`. Trước khi client gọi trang 2, hệ thống tạo `ord_411` với `createdAt` mới hơn.

```text
T1: page 1 → [ord_410, ord_409], cursor after ord_409
T2: create ord_411 (mới hơn ord_410)
T3: page 2 → [ord_408, ord_407]

ord_411 không nằm trong lần duyệt đã bắt đầu.
```

Đó có thể là hành vi **chấp nhận được đối với live forward pagination**. Client muốn đơn mới nên **bắt đầu truy vấn mới** hoặc dùng change feed, không giả định cursor hiện tại có thể quay ngược về đầu.

### 13.2. Có đơn đổi status sau khi trang 1 được đọc

Nếu filter là `status=READY` và một đơn chuyển từ `PACKING` sang `READY` giữa hai trang, nó có thể xuất hiện trong lần duyệt dù trước đó chưa thuộc tập. Nếu đơn từ `READY` chuyển sang `PACKING` thì nó có thể biến mất khỏi các trang còn lại.

**Cursor ổn định về vị trí không có nghĩa tập thành viên được đóng băng.** Đặc biệt khi filter dựa trên trạng thái thay đổi, client không nên dùng “duyệt hết mọi trang live” để chứng minh đã xuất toàn bộ dữ liệu tại một thời điểm.

### 13.3. Sort key có thay đổi không?

`createdAt` thường là field bất biến sau khi tạo và phù hợp cho seek pagination. Nếu sort bằng `updatedAt`, một bản ghi có thể chuyển qua cursor boundary sau update, gây hiển thị trùng hoặc bỏ sót tùy thời điểm. Nếu chọn `sort=-updatedAt,-id`, phải mô tả kỳ vọng biến động hoặc cung cấp snapshot.

### 13.4. Offset và cursor không cùng bảo đảm

Offset pagination có thể trượt khi thêm bản ghi ở đầu; keyset thường giảm lỗi trượt do insert trước cursor. Nhưng nếu row bị xóa, đổi filter, đổi khóa sort hoặc query chạy trên replica khác nhau, keyset vẫn không cung cấp lịch sử snapshot tuyệt đối.

## 14. Chọn live, high-water mark hay snapshot?

Ba lựa chọn có mức đảm bảo khác nhau.

| Mô hình | Ý nghĩa | Phù hợp |
|---|---|---|
| **Live keyset** | Mỗi page query dữ liệu nhìn thấy lúc gọi, tiếp tục sau vị trí cursor | UI danh sách, infinite scroll, feed có biến động chấp nhận được |
| **High-water bound** | Giới hạn khóa trên được chụp từ đầu để ngăn các bản ghi mới hơn mốc đi vào lần duyệt | Chặn inserts mới vượt mốc trong một số mô hình dữ liệu |
| **Snapshot thực sự** | Mọi page cùng nhìn một phiên bản dữ liệu logic nhất quán | Đối soát, export chính xác, báo cáo pháp lý |

### 14.1. High-water mark không tự tạo snapshot

Giả sử ở trang đầu server lưu `maxCreatedAt` và `maxId` để chặn những order mới hơn. Cách này có thể ngăn insert mới sau mốc. Nhưng một order cũ vẫn có thể đổi trạng thái từ `READY` sang `SHIPPED` hoặc bị xóa; kết quả các trang sau vẫn thay đổi.

**Đóng biên thời gian không đồng nghĩa đóng băng nội dung.** Cần xác định những field filter/sort có bất biến hay không, dữ liệu có bị xóa/sửa không, và mức isolation thực tế.

### 14.2. Snapshot thật cần hạ tầng tương ứng

Một số cách thiết kế:

- Database snapshot/isolation token có tuổi thọ phù hợp (cẩn trọng với transaction kéo dài).
- Materialized result set/ID list có TTL và phân quyền.
- Export job chụp một dữ liệu tại thời điểm xác định, trả file hoặc collection snapshot riêng.
- Event sourcing/ledger với watermark và cơ chế tái tạo tại version nếu sản phẩm hỗ trợ.

Snapshot có chi phí storage, thời gian giữ phiên bản và semantics expiry. Không nên hứa “không thiếu/không trùng trong toàn bộ kỳ” nếu chỉ implement cursor vị trí.

### 14.3. Lựa chọn của ca học này

`GET /v1/orders` dùng **live keyset**, cho consumer UI và truy vấn tương tác. API công bố:

> Mỗi trang phản ánh những orders thuộc phạm vi caller có thể đọc tại thời điểm truy vấn trang đó. Cursor tiến theo thứ tự `createdAt DESC, id DESC`. Kết quả nhiều trang không phải snapshot nhất quán khi orders bị sửa/xóa hoặc chuyển trạng thái. Để xuất dữ liệu đối soát có tính toàn vẹn, sử dụng export workflow.

Đây là **một cam kết có thể kiểm chứng**, rõ hơn câu “phân trang ổn định” vốn có thể bị hiểu quá rộng.

## 15. Token cursor: vòng đời, an toàn và lỗi cần công bố

Một cursor cần được xử lý như **dữ liệu đầu vào không tin cậy** dù do server từng tạo ra.

### 15.1. Bốn loại lỗi

| Trường hợp | Contract ví dụ | Hướng phục hồi |
|---|---|---|
| Cursor không parse/không đúng version | `400` + `INVALID_CURSOR` | Bắt đầu truy vấn mới |
| Cursor bị sửa hoặc signature sai | `400` + `INVALID_CURSOR` | Không tiết lộ nội dung token |
| Cursor hết hạn | `400` + `CURSOR_EXPIRED` | Bắt đầu lại theo current data |
| Cursor hợp lệ nhưng filter/sort khác | `400` + `CURSOR_QUERY_MISMATCH` | Giữ filter cũ hoặc bắt đầu query mới |
| Cursor có scope không còn được phép | `403`/`404` theo privacy policy, hoặc lỗi cursor không tiết lộ thông tin | Xác thực lại/đổi quyền nếu hợp pháp |

**`400` và error code trong bảng là lựa chọn hợp đồng**, không phải HTTP quy định riêng cho cursor. Một API khác có thể chọn `422` hoặc một status khác hợp lý, nhưng phải nhất quán. Không tùy tiện dùng `410 Gone` cho cursor như thể nó là một resource URI đã bị xóa, trừ khi hợp đồng thực sự mô hình hóa resource như vậy.

### 15.2. Lỗi tham khảo

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-cursor",
  "title": "Pagination cursor is not valid",
  "status": 400,
  "code": "CURSOR_QUERY_MISMATCH",
  "detail": "Restart the query or reuse the original filters."
}
```

`code` là extension member do API định nghĩa theo mô hình Problem Details, không phải field bắt buộc của mọi `application/problem+json`.

### 15.3. Bảo vệ token

- Không nhận cursor chưa có integrity protection nếu nó cho phép thay `tenantId`, vị trí hoặc phạm vi truy vấn.
- Nếu dùng MAC/chữ ký, có thể dùng key ID/version phục vụ rotation.
- Chữ ký **không che nội dung** của một payload chỉ được base64; đừng đặt PII trực tiếp bên trong.
- Giới hạn chiều dài cursor, độ sâu payload và chi phí xác minh.
- Không log raw cursor/token; log code lỗi và hash/correlation an toàn khi thật sự cần.
- Không cấp quyền chỉ vì cursor hợp lệ; reauthorize trên request mới.
- Có expiry thật sự và thông báo cách bắt đầu lại.
- Không gắn cursor với địa chỉ IP một cách máy móc nếu làm hỏng client di động/roaming mà không có yêu cầu bảo mật tương ứng.

### 15.4. Ràng buộc cursor vào query

Trong ví dụ này client phải gửi lại `status`, `warehouseId`, `createdFrom`, `createdBefore`, `sort` và `limit` y như ý nghĩa đã chuẩn hóa. Cursor mang fingerprint của tập này. Nếu một trong các điều kiện đổi làm tập kết quả hoặc seek semantics thay đổi, server trả mismatch.

## 16. Giới hạn kết quả là ràng buộc hợp đồng và bảo vệ tài nguyên

Trong ca này:

```text
limit omitted  → default 50
limit=1        → valid
limit=200      → valid maximum
limit=0        → 400 INVALID_LIMIT
limit=-5       → 400 INVALID_LIMIT
limit=201      → 400 INVALID_LIMIT
limit=abc      → 400 INVALID_LIMIT
limit=10.5     → 400 INVALID_LIMIT
limit=         → 400 INVALID_LIMIT
duplicate limit → 400 DUPLICATE_PARAMETER
```

Có hệ thống chọn **clamp** `limit=10000` về 200. Đây cũng có thể là policy hợp lệ nếu công bố rõ. Tuy nhiên, **không nên silently clamp** rồi trả metadata `limit=10000` khiến client tin nó nhận đúng số phần tử đã yêu cầu. Ca này chọn **reject** và trả giới hạn tối đa trong docs/error.

### 16.1. limit là tối đa số item, không phải lời hứa đủ item

`limit=50` nghĩa là trả tối đa 50 item, không đảm bảo luôn có 50. Nếu chỉ còn 7 item sau cursor, trả 7 và `hasMore=false`. Nếu query có 50 items nhưng cả 50 bị lọc quyền sau khi phân trang, đó là lỗi implementation, không phải trường hợp “trang rỗng hợp lệ”.

### 16.2. Giới hạn nhiều tầng

| Giới hạn | Ví dụ chính sách | Vì sao |
|---|---|---|
| Page size | `1..200`, default 50 | Giữ body/CPU hợp lý |
| Interactive time range | Tối đa 90 ngày | Giảm scan quá rộng |
| Số filter values | Nếu có multi-select, tối đa 10 | Chặn query fan-out |
| Request URL length | Gateway limit đã công bố hoặc theo môi trường | Tránh query quá dài |
| Query execution deadline | Ví dụ 3 giây tại tầng ứng dụng | Ngăn chiếm DB resources |
| Response size budget | Ví dụ 1 MiB cho list summary | Bảo vệ mạng/client |
| Rate limit | Theo token/app/tenant và cost class | Chống abuse công bằng |
| Cursor TTL | Ví dụ 15 phút | Giới hạn vòng đời seek context |
| Export quota | Số job và bytes mỗi kỳ | Không buộc GET xử lý toàn tập |

Các con số là **tham số giả định của ca học**, cần chọn theo tải thực và consumer. Nếu response có thể vượt budget với 200 items, cần thiết kế **item summary có giới hạn**, projection hoặc giới hạn khác; không cắt body JSON giữa chừng rồi báo success.

### 16.3. Không tự giới hạn âm thầm “toàn bộ kết quả”

Nếu backend chỉ cho duyệt tối đa 10.000 bản ghi mỗi truy vấn, nhưng docs không nêu, server không được trả `hasMore=false` sau item thứ 10.000 khi thực tế còn kết quả. Có thể trả lỗi/định nghĩa cursor limit rõ, yêu cầu export workflow hoặc giới hạn phạm vi filter trước khi bắt đầu.

### 16.4. Không dùng 413 để báo “response quá lớn”

`413 Content Too Large` trong HTTP gắn với **request content** mà server từ chối nhận/xử lý vì quá lớn. Một backend sợ **response** lớn cần áp giới hạn truy vấn/projection sớm và chọn lỗi/chính sách phù hợp; đừng tùy tiện trả 413 cho server response budget.

## 17. Kích thước item, projection và field mở rộng

Đơn hàng có thể chứa hàng trăm dòng hàng, địa chỉ, payment metadata và lịch sử. Nếu collection GET trả toàn bộ resource thì `limit=50` vẫn có thể là vài MB.

### 17.1. Summary representation cho danh sách

```json
{
  "id": "ord_410",
  "status": "READY",
  "warehouseId": "wh_17",
  "createdAt": "2026-11-25T10:30:00Z",
  "totalAmountMinor": 125000,
  "currency": "VND"
}
```

Chi tiết đơn có thể xem qua `GET /v1/orders/{id}` sau khi kiểm quyền. Không đưa mặc định email, địa chỉ giao hàng, chi tiết thẻ hoặc toàn bộ items vào collection summary.

### 17.2. Có nên hỗ trợ fields/include?

Một số API cho:

```http
GET /v1/orders?fields=id,status,createdAt&limit=50 HTTP/1.1
```

Nếu hỗ trợ sparse fieldsets, cần quy định:

- Allowlist field nào được chọn và ai có quyền.
- Required structural fields và pagination keys có thể bị ẩn khỏi body không?
- Giới hạn số fields/expansions, depth, n+1 queries.
- Cache/ETag thay đổi theo projection.
- Cursor có bị gắn với projection không, và client có được đổi fields giữa các trang không?
- Unknown field bị từ chối hay bỏ qua?
- Có cho include nested resources hay bắt buộc call resource detail?

**Trong ca học này chưa đưa `fields` vào contract** để tránh mở rộng ngoài nhu cầu. Một API có thể thêm projection sau khi có consumer use case và kiểm thử hiệu năng/quyền. Không nên “future-proof” bằng cách nhận mọi field bất kỳ.

## 18. Thiết kế SQL/query plan bảo vệ tính đúng và hiệu năng

Một ví dụ SQL-like pseudocode (cần chỉnh theo DB engine) cho request có `warehouseId`, `status` và khoảng thời gian:

```sql
SELECT
  o.id,
  o.status,
  o.warehouse_id,
  o.created_at,
  o.total_amount_minor,
  o.currency
FROM orders AS o
WHERE o.tenant_id = :verified_tenant_id
  AND o.warehouse_id = :warehouse_id
  AND o.status = :status
  AND o.created_at >= :created_from
  AND o.created_at < :created_before
  AND EXISTS (
    SELECT 1
    FROM warehouse_access AS wa
    WHERE wa.tenant_id = o.tenant_id
      AND wa.warehouse_id = o.warehouse_id
      AND wa.principal_id = :verified_principal_id
      AND wa.can_read_orders = TRUE
  )
  AND (
    :first_page = TRUE
    OR o.created_at < :cursor_created_at
    OR (
      o.created_at = :cursor_created_at
      AND o.id < :cursor_id
    )
  )
ORDER BY o.created_at DESC, o.id DESC
LIMIT :page_size_plus_one;
```

**Đây là ví dụ giới hạn**: giả định các filter đều được cung cấp và `warehouse_access` là một phần quyền của domain. Không coi chính nó là SQL đã tối ưu hoặc đủ bảo mật cho mọi hệ thống. Trong implementation thật:

- Build query từ allowlisted optional predicates thay vì nối raw input vào SQL.
- Bind values theo parameterization, không nối `status`/`warehouseId` làm SQL expression.
- Nếu dùng row-level security ở DB, vẫn kiểm policy ở API và test đường đi thực.
- Cân nhắc index/query plans theo phân bố dữ liệu, không chỉ nhìn cú pháp.
- Dùng một nguồn authority cho tenant/principal từ credential.
- Nếu quyền có thể đổi giữa trang 1 và trang 2, request mới phải reauthorize.
- Kiểm data types, timezone, precision và collation của ID.

### 18.1. Index theo truy vấn thực

Một index gợi ý cho tập truy vấn thường dùng:

```sql
CREATE INDEX idx_orders_tenant_wh_status_created_id
ON orders (
  tenant_id,
  warehouse_id,
  status,
  created_at DESC,
  id DESC
);
```

Đây là **đề xuất để benchmark**, không phải index duy nhất hay tối ưu toàn năng. Khi consumer không filter `warehouseId` hoặc `status`, thứ tự cột của index có thể không phục vụ hiệu quả. Có thể cần index khác cho tác vụ `customerId` hoặc chọn thiết kế query chỉ hỗ trợ một số combinations.

### 18.2. Permission joins và index

Nếu quyền được lọc qua mapping bảng nhiều-nhiều, query plan có thể tốn chi phí. Cần đo số rows scanned, join cardinality, page latency và hiệu quả index dưới dữ liệu gần production, **không bỏ lọc quyền để tăng tốc**.

### 18.3. Keyset không bảo đảm truy vấn rẻ

Với filter text không có index hoặc sort tính toán phức tạp, keyset vẫn có thể scan nhiều rows. Chỉ so offset/cursor mà không đo kế hoạch truy vấn là chưa đủ.

### 18.4. Tránh N+1 khi dựng response

Lấy 50 orders rồi query riêng từng dòng hàng/khách hàng/kho có thể tạo hàng trăm calls. Collection summary nên chứa field phù hợp, và những expansions có chi phí phải có giới hạn hoặc batch fetch được kiểm soát.

## 19. Cursor và thứ tự null/precision/collation

Một thiết kế chạy đúng trong test nhỏ có thể sai ở trường hợp biên.

### 19.1. Timestamp có precision khác nhau

Nếu database lưu microseconds nhưng cursor serialize timestamp tới giây, nhiều bản ghi được gộp nhầm một biên, dẫn đến skip hoặc duplicate. Cursor phải bảo toàn **giá trị khóa sắp xếp ở precision thực sự so sánh**, hoặc dùng khóa monotonic khác có thứ tự ổn định.

### 19.2. ID so sánh dạng text

Nếu ID `ord_9` và `ord_10` là chuỗi, thứ tự lexical không giống thứ tự số. Điều đó không nhất thiết sai nếu hợp đồng không hứa numeric order, nhưng cursor và SQL phải dùng **cùng kiểu so sánh/collation**. Không encode ID dạng string rồi decode bằng quy tắc sort khác.

### 19.3. Sort field nullable

Nếu cho sort theo `shippedAt`, orders chưa giao có `null`. Phải chọn thứ tự nulls-first/nulls-last và seek predicate bao phủ null đúng. Một điều kiện `shippedAt < :last_shipped_at` không đủ cho mọi trường hợp null.

### 19.4. Sorting theo locale

Nếu sort tên khách dùng collation theo ngôn ngữ, thay version database/ICU có thể đổi thứ tự. Với cursor dài hạn hoặc nhiều DB regions, cần consistency và index policy hoặc từ chối sort không có thứ tự bền.

## 20. Search và filter không được đánh đồng

**Filter** giảm tập theo predicate có type/ngữ nghĩa cụ thể: `status=READY`, `warehouseId=wh_17`.

**Search** có thể xếp hạng kết quả theo độ liên quan, chuẩn hóa từ, dấu tiếng Việt, lỗi chính tả, prefix/substring/full-text. Nếu cho `q=hang dep`, cần mô tả:

- Tokenization, Unicode normalization và dấu/hoa thường.
- Tìm ở những fields nào và fields có được phép tra cứu không.
- Điều kiện match chính xác, prefix, substring hay relevance.
- Cách sort theo score; tie-breaker cho cùng score.
- Độ ổn định của score/index khi index được cập nhật.
- Cursor có gắn với index version hoặc search-after token không.
- Search timeout, max query length và quota riêng.
- Khác biệt giữa `no matches` với backend search unavailable.

**Trong ca này**, giữ GET collection với allowlisted filters và sort ổn định, không mở `q` tùy ý. Nếu yêu cầu search thực sự xuất hiện, thiết kế contract riêng và test relevance, privacy, concurrency/cursor trên search index.

### 20.1. Khi nào dùng POST search?

Query phức tạp có nested AND/OR, danh sách ID dài hoặc dữ liệu nhạy cảm trong query string có thể cần một `POST /v1/orders/search` với body JSON, validation và giới hạn riêng. Nhưng:

- POST search vẫn là thao tác đọc về nghiệp vụ nếu thiết kế như vậy; HTTP `POST` **không mặc định safe/cacheable như GET**.
- Đừng tự cho mọi intermediary cache POST search.
- Dữ liệu nhạy cảm **vẫn có thể bị log** trong body nếu logging sai.
- Cursor cần ràng buộc toàn bộ query body đã chuẩn hóa và scope.
- Một endpoint POST mới không giải quyết hiệu năng nếu predicate không có index.

Không chuyển sang POST chỉ vì thích body JSON khi tập filter nhỏ và URL vẫn rõ ràng.

## 21. Lỗi HTTP và thông báo phục hồi cho query consumer

Một API tích hợp cần phân biệt input sai với backend tạm không thể xử lý.

| Trường hợp | Status theo contract ví dụ | Mã lỗi/đường phục hồi |
|---|---|---|
| `limit` không phải integer hoặc vượt 200 | `400 Bad Request` | `INVALID_LIMIT`; dùng `1..200` |
| `createdFrom >= createdBefore` | `400` | `INVALID_TIME_RANGE` |
| Time range vượt 90 ngày | `400` | `TIME_RANGE_TOO_WIDE`; thu hẹp hoặc export |
| `status` không thuộc enum | `400` | `INVALID_FILTER_VALUE` |
| Query param lạ | `400` | `UNKNOWN_QUERY_PARAMETER` |
| `sort` không được hỗ trợ | `400` | `UNSUPPORTED_SORT` |
| Cursor sai signature/hết hạn/mismatch | `400` | `INVALID_CURSOR`/`CURSOR_EXPIRED`/`CURSOR_QUERY_MISMATCH` |
| Không gửi credential | `401 Unauthorized` | Xác thực và gửi credential hợp lệ |
| Không có quyền vào endpoint hoặc scope | `403 Forbidden` hoặc `404` che tồn tại theo policy | Không rò thêm metadata |
| Vượt quota đã công bố | `429 Too Many Requests` | Backoff/`Retry-After` nếu có |
| Query backend quá tải/tạm unavailable | `503 Service Unavailable` | Retry an toàn với backoff phù hợp |
| Không có item thỏa query hợp lệ | `200 OK`, `items=[]` | Đây là kết quả bình thường |
| Conditional GET cache hợp lệ không đổi | `304 Not Modified` khi supported | Dùng cached representation đúng scope |

Từ chối yêu cầu không hợp lệ có thể dùng `422 Unprocessable Content` theo convention khác. Ca này **chọn `400`** cho validation query; nhất quán quan trọng hơn tranh luận một status duy nhất bắt buộc.

### 21.1. Ví dụ lỗi rõ field

```http
GET /v1/orders?limit=500 HTTP/1.1
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-query",
  "title": "Invalid query parameter",
  "status": 400,
  "code": "INVALID_LIMIT",
  "invalidParams": [
    {
      "name": "limit",
      "in": "query",
      "reason": "Must be an integer between 1 and 200."
    }
  ]
}
```

`code` và `invalidParams` là extension fields theo RFC 9457, không phải những trường HTTP nào cũng phải có. Không echo toàn URL, bearer token hoặc raw customer identifier trong lỗi.

### 21.2. Query timeout không được trả `hasMore=false` giả

Nếu database query timeout, đừng trả `200` với `items=[]` vì client sẽ hiểu thật sự không có đơn. Trả lỗi/partial outcome **theo contract đã công bố**, đồng thời không tiết lộ SQL/cấu trúc nội bộ.

### 21.3. Không tự dùng 206 cho “lấy một trang”

Mỗi trang JSON của pagination là một **representation hợp đồng của trang truy vấn**, không phải HTTP range transfer. Bình thường trả `200 OK`, không dùng `206 Partial Content` chỉ vì còn `hasMore=true`. `206` gắn với Range request semantics.

## 22. Bảo mật và quyền riêng tư trong toàn đường truy vấn

Một API đọc danh sách có nhiều bề mặt rò dữ liệu hơn một `GET /orders/{id}`.

### 22.1. Object- và collection-level authorization

- Token phải được xác minh `issuer`, `audience`, expiry, scope theo hệ thống.
- Tenant được lấy từ nguồn tin cậy, không dựa vào query `tenantId` tự khai.
- Caller phải có quyền vào **collection**, warehouse hoặc customer scope đã yêu cầu.
- Filter theo quyền ở DB/authority path trước paging/count.
- Pagination pages phải kiểm quyền **mỗi lần**, không coi cursor là vé truy cập.
- Nếu quyền bị thu hồi giữa hai trang, truy vấn tiếp theo không được trả dữ liệu trái quyền.

### 22.2. Field-level authorization, search oracle và count leak

Ngay cả khi body không chứa email, lọc `email=secret@example.test` và trả 0/1 có thể tiết lộ **sự tồn tại của khách**. Sort theo field nhạy cảm cũng có thể tiết lộ quan hệ thứ tự. Restrict filter/sort/project/count dựa trên quyền.

### 22.3. Cursor, URL và log

Query string thường có thể xuất hiện trong browser history, logs, analytics, proxy và referrers. Không truyền token, mật khẩu hoặc dữ liệu nhạy cảm không cần thiết qua URL. Nếu phải tìm PII, cân nhắc query body qua endpoint riêng có hợp đồng và logging an toàn.

### 22.4. Cross-tenant pagination attack

Một tester có thể lấy cursor của tenant A, dùng lại với credential tenant B. Kết quả phải từ chối hoặc xử lý an toàn theo policy, **không trả trang tiếp của tenant A**. Không dựa chỉ vào chữ ký cursor; phải ràng buộc scope và reauthorize.

### 22.5. Chống query abuse

- Rate limiting theo verified caller/app/tenant và chi phí endpoint.
- Throttle khi nhiều concurrent expensive queries.
- Giới hạn values, range, cursor size, body/response bytes.
- Không cho sort/filter tùy ý chạm cột không index hoặc chứa PII.
- Theo dõi query timeout, rows scanned và hot partitions.
- Phân biệt `429` vì quota với `503` do platform unavailable theo hợp đồng.
- Không để user A khiến tenant B bị chặn vì dùng chung một global limiter không cân nhắc fairness.

## 23. Cache, ETag và pagination variants

Một query GET có thể được cache theo HTTP nếu đúng policy. Tuy nhiên, dữ liệu cá nhân và trạng thái đơn thường không phù hợp shared cache.

Trong ca này response có:

```http
Cache-Control: private, no-store
```

`no-store` yêu cầu HTTP caches không lưu message theo semantics caching; `private` bổ sung mô tả phân loại, dù `no-store` đã là chỉ thị mạnh hơn về lưu trữ. Cách chọn cho production tùy data classification và hiệu năng.

### 23.1. Nếu cần cache private với revalidation

Có thể chọn `Cache-Control: private, no-cache` ở một endpoint khác, với ETag và conditional GET được thiết kế đúng.

```http
GET /v1/orders?status=READY&limit=50 HTTP/1.1
If-None-Match: "query-variant-v7"
Authorization: Bearer <access_token>
```

Phải kiểm quyền trước khi trả `304`. ETag thuộc **selected representation**: filters, sort, cursor, projection, quyền/tenant và data version có thể ảnh hưởng representation. Không dùng ETag của một trang cho trang hoặc user khác rồi trả `304` sai.

### 23.2. Cache key không được bỏ query parameters

Nếu gateway chỉ cache theo `/v1/orders` mà bỏ `status`/`cursor`/`limit` hoặc authorization scope, có thể trả nhầm trang/bộ lọc hoặc rò dữ liệu. Không chỉ thêm `Vary: Authorization` rồi mặc định đã giải quyết mọi cách cache tùy biến; gateway/vendor phải được kiểm cấu hình thật, đặc biệt với private authenticated responses.

### 23.3. Không cache mã lỗi tùy tiện

Các kết quả `401`/`403`/`404` có thể thay đổi khi quyền/tài nguyên thay đổi. Nếu caching, cần policy đúng HTTP và privacy, không để một authorization failure của user A làm hỏng request user B. Với endpoint nhạy cảm, `no-store` cho response lỗi có thể là lựa chọn đơn giản.

## 24. Khi người dùng cần toàn bộ dữ liệu, đừng lạm dụng list endpoint

Một bên đối soát cần xuất **toàn bộ đơn tháng trước**:

```text
GET /v1/orders?createdFrom=...&createdBefore=...&limit=200
→ lặp hàng nghìn trang
→ dữ liệu đang thay đổi
→ một vài cursor hết hạn
→ khó chứng minh đúng toàn bộ kỳ
```

Đây thường là dấu hiệu cần **export workflow hoặc bulk query được thiết kế riêng**.

### Ví dụ workflow

```http
POST /v1/order-exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: export-intent-901
Content-Type: application/json

{
  "createdFrom": "2026-11-01T00:00:00Z",
  "createdBefore": "2026-12-01T00:00:00Z",
  "format": "csv"
}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_export_901
Content-Type: application/json

{"operationId":"op_export_901","state":"QUEUED"}
```

Consumer poll operation, chờ `SUCCEEDED` rồi tải file qua URL có kiểm quyền/TTL theo contract.

### Export cần hợp đồng khác list

- Snapshot hoặc business watermark đã chọn.
- Validation kỳ, quota, dung lượng và số concurrent jobs.
- Idempotency/retry, deadline, cancel và retention.
- Format/encoding, schema columns và version.
- Kiểm quyền cả lúc tạo job, đọc status và tải file.
- Mã hóa dữ liệu nhạy cảm nếu cần, audit và lifecycle/expiry.
- Kiểm row count/checksum nếu nghiệp vụ cần đối soát.
- Failure state không được báo `SUCCEEDED` khi file chưa sẵn sàng.

**Trang thứ N của live list không tự là một phần của snapshot export.**

## 25. Hướng dẫn consumer duyệt trang đúng

Một consumer có thể gọi lặp:

```typescript
type Page<T> = {
  items: T[];
  page: {
    limit: number;
    hasMore: boolean;
    nextCursor: string | null;
  };
};

async function fetchAllVisiblePages<T>(
  fetchPage: (cursor: string | null) => Promise<Page<T>>,
  maxPages: number
): Promise<T[]> {
  const results: T[] = [];
  let cursor: string | null = null;

  for (let i = 0; i < maxPages; i++) {
    const response = await fetchPage(cursor);
    results.push(...response.items);

    if (!response.page.hasMore) {
      return results;
    }

    if (!response.page.nextCursor) {
      throw new Error("API contract violation: hasMore without cursor");
    }

    cursor = response.page.nextCursor;
  }

  throw new Error("Page budget exceeded; do not assume results are complete");
}
```

**Đây là đoạn code minh họa cho small bounded traversal**, không phải giải pháp export production. Consumer thực tế còn cần:

- Giữ filter, sort và limit nhất quán giữa các trang.
- Retry GET với backoff/deadline và kiểm authorization.
- Xử lý `CURSOR_EXPIRED` bằng bắt đầu lại hoặc quy trình chuyên biệt, **không nối tùy tiện hai tập data**.
- Ngừng an toàn khi quota/timeout và lưu checkpoint nếu hợp đồng hỗ trợ.
- Giới hạn RAM; có thể xử lý/stream từng trang thay vì tích toàn bộ vào mảng.
- Dedupe theo resource ID khi live list cho phép biến động, nhưng không tự tuyên bố đã thu thập mọi bản ghi.
- Không tin cursor từ nguồn không rõ; không log nó hoặc dùng thay credential.
- Không dùng cơ chế này để cam kết full export nếu API chỉ cung cấp live consistency.

### 25.1. Chống vòng lặp cursor sai

Nếu server vô tình trả cùng `nextCursor` qua nhiều trang và `hasMore=true`, SDK có thể lặp vô hạn. Client nên có page budget/deadline, và test contract nên phát hiện cursor không tiến. Với feed live, một item có thể xuất hiện lại theo ngữ nghĩa thay đổi, nhưng **cùng cursor liên tục không có tiến triển** là dấu hiệu lỗi cần xử lý.


## 26. Đặc tả OpenAPI 3.1: hợp đồng GET collection hoàn chỉnh ở mức bài học

Một bản đặc tả rút gọn nhưng đủ biểu diễn những quyết định đã chọn:

```yaml
openapi: 3.1.0
info:
  title: Orders Query API
  version: 1.0.0
  description: >
    Query authorized order summaries using allowlisted filters
    and opaque cursor pagination. Pages are live, not snapshots.
servers:
  - url: https://api.example.test
paths:
  /v1/orders:
    get:
      operationId: listOrders
      summary: Truy vấn đơn hàng caller được phép đọc
      description: >
        Filters are combined with AND and authorization is applied
        before pagination. A live cursor does not guarantee a
        consistent snapshot across multiple requests.
        A time range, when used, must include both createdFrom
        and createdBefore and span at most 90 days.
      security:
        - bearerAuth: []
      parameters:
        - in: query
          name: status
          required: false
          description: Exact, case-sensitive status filter
          schema:
            type: string
            enum: [READY, PACKING, SHIPPED, CANCELLED]
        - in: query
          name: warehouseId
          required: false
          description: Filter to authorized warehouse
          schema:
            type: string
            minLength: 1
            maxLength: 128
        - in: query
          name: customerId
          required: false
          description: Requires authority to query customer scope
          schema:
            type: string
            minLength: 1
            maxLength: 128
        - in: query
          name: createdFrom
          required: false
          description: Inclusive RFC 3339 timestamp in a paired range
          schema:
            type: string
            format: date-time
        - in: query
          name: createdBefore
          required: false
          description: Exclusive RFC 3339 timestamp in a paired range
          schema:
            type: string
            format: date-time
        - in: query
          name: sort
          required: false
          description: Only the default stable ordering is supported
          schema:
            type: string
            enum: ["-createdAt,-id"]
            default: "-createdAt,-id"
        - in: query
          name: limit
          required: false
          description: Number of items per page, not total results
          schema:
            type: integer
            minimum: 1
            maximum: 200
            default: 50
        - in: query
          name: cursor
          required: false
          description: >
            Opaque, expiring token returned as nextCursor.
            Reuse with the same filters, sort and limit.
          schema:
            type: string
            minLength: 1
            maxLength: 4096
      responses:
        "200":
          description: >
            Authorized, filtered page ordered by createdAt DESC
            then id DESC. Empty collection yields an empty items array.
          headers:
            Cache-Control:
              description: Sensitive user-scoped results are not stored
              schema:
                type: string
              example: private, no-store
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrdersPage"
              examples:
                readyOrders:
                  summary: First page with a continuation cursor
                  value:
                    items:
                      - id: ord_410
                        status: READY
                        warehouseId: wh_17
                        createdAt: "2026-11-25T10:30:00Z"
                        totalAmountMinor: 125000
                        currency: VND
                    page:
                      limit: 2
                      hasMore: true
                      nextCursor: cursor_example_page_2
                empty:
                  summary: No matching orders
                  value:
                    items: []
                    page:
                      limit: 50
                      hasMore: false
                      nextCursor: null
        "400":
          description: Invalid filter, limit, sort, time range or cursor
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "401":
          description: Authentication required
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "403":
          description: Not authorized to query this scope
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "429":
          description: Contract-defined quota exceeded
          headers:
            Retry-After:
              description: Present when supported by throttling policy
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "503":
          description: Query service temporarily unavailable
          headers:
            Retry-After:
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    OrderSummary:
      type: object
      required:
        - id
        - status
        - warehouseId
        - createdAt
        - totalAmountMinor
        - currency
      properties:
        id:
          type: string
        status:
          type: string
          enum: [READY, PACKING, SHIPPED, CANCELLED]
        warehouseId:
          type: string
        createdAt:
          type: string
          format: date-time
        totalAmountMinor:
          type: integer
          minimum: 0
        currency:
          type: string
          pattern: "^[A-Z]{3}$"
      additionalProperties: true
    PageMetadata:
      type: object
      required: [limit, hasMore, nextCursor]
      properties:
        limit:
          type: integer
          minimum: 1
          maximum: 200
        hasMore:
          type: boolean
        nextCursor:
          type: [string, "null"]
          minLength: 1
      additionalProperties: false
    OrdersPage:
      type: object
      required: [items, page]
      properties:
        items:
          type: array
          maxItems: 200
          items:
            $ref: "#/components/schemas/OrderSummary"
        page:
          $ref: "#/components/schemas/PageMetadata"
      additionalProperties: false
    Problem:
      type: object
      required: [type, title]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
        invalidParams:
          type: array
          items:
            type: object
            properties:
              name:
                type: string
              in:
                type: string
                enum: [query]
              reason:
                type: string
      additionalProperties: true
```

### 26.1. Những quy tắc OpenAPI chưa tự thực thi

Bản YAML trên không tự bảo đảm:

- Token xác thực thuộc tenant nào và có quyền đọc warehouse/customer nào.
- Filter/query parameters không bị lặp và unknown keys bị từ chối.
- `createdFrom`/`createdBefore` phải đi cùng nhau và chênh tối đa 90 ngày.
- `limit` bị từ chối khi ngoài range thay vì framework tự clamp.
- `cursor` được ký, hết hạn sau 15 phút và gắn với query fingerprint.
- `hasMore` tương ứng với một bản ghi thứ `limit+1` trong tập có quyền.
- Sort key được so sánh với đúng precision và collation.
- 200 trả dữ liệu đúng nguồn; lỗi backend không bị chuyển thành danh sách rỗng.
- Rate limit/caching thực tế đúng gateway/CDN.
- Query không bị lộ PII qua logs hoặc metric labels.

Những quy tắc này cần **mô tả bằng văn bản, mã thực thi và contract tests**. Có thể thêm ràng buộc schema bằng các keywords ở chỗ phù hợp, nhưng không kỳ vọng OpenAPI thay logic nghiệp vụ và quyền.

### 26.2. Một chi tiết của schema: PageMetadata

`nextCursor` được khai báo có thể `null`. Khi `hasMore=false`, contract kỳ vọng `nextCursor=null`; khi `hasMore=true`, cần token. JSON Schema `if/then` có thể biểu đạt quan hệ này, hoặc test ứng dụng kiểm trực tiếp. **Chỉ nhìn từng field hợp type chưa đủ** để bảo đảm mối quan hệ.

### 26.3. Mặc định nằm ở docs phải được runtime thực hiện

`default: 50` và `default: "-createdAt,-id"` là thông tin schema. Server phải thật sự chọn 50 và sort đó khi client không gửi; các codegen/validator có thể xử lý `default` khác nhau. Test request **không có** `limit`/`sort` là bắt buộc.

### 26.4. Đường dẫn 200/400/429/503 không thay mọi thứ

Một public edge có thể trả `502`/`504`, hoặc kết nối mất trước response. Consumer cần xử lý những lỗi HTTP/network không được liệt kê hết trong OpenAPI bằng cơ chế fallback phù hợp. Không bao giờ xem HTTP timeout là bằng chứng list đã trả hết trang.

## 27. Pseudocode provider: một pipeline từ input đến page response

Dưới đây là pseudocode có chủ đích phân ranh giới tin cậy:

```text
function listOrders(request):
    identity = authenticateBearer(request)
    authorize(identity, "orders:list")

    query = parseAndValidateQuery(
        allowedKeys = {
            status, warehouseId, customerId,
            createdFrom, createdBefore, sort, limit, cursor
        },
        rejectDuplicateScalarKeys = true,
        rejectUnknownKeys = true
    )

    limit = query.limit ?? 50
    requireIntegerInRange(limit, 1, 200)

    sort = query.sort ?? "-createdAt,-id"
    require(sort == "-createdAt,-id")

    if query.createdFrom or query.createdBefore:
        require(both present)
        require(valid RFC3339 timestamps)
        require(createdFrom < createdBefore)
        require(range <= 90 days)

    scope = deriveAuthorizedTenantAndResourceScope(identity)
    requireCanQueryFilters(scope, query)

    normalizedQuery = canonicalize(
        allowed filters, sort, limit,
        contract/version semantics
    )

    if query.cursor exists:
        state = decodeAndVerifyOpaqueCursor(query.cursor)
        requireNotExpired(state)
        requireMatchesQueryAndScope(state, normalizedQuery, scope)
        seek = state.lastSortPosition
    else:
        seek = none

    rows = db.query(
        tenantScope=scope.tenant,
        authorizedWarehouses=scope.allowedWarehouses,
        customerScope=scope.customerPolicy,
        filters=query.filters,
        seek=seek,
        sort=(createdAt DESC, id DESC),
        limit=limit + 1
    )

    hasMore = rows.count > limit
    visible = rows.take(limit)
    items = projectAuthorizedSummaryFields(visible, scope)

    nextCursor = null
    if hasMore:
        nextCursor = signOrStoreCursor(
            query=normalizedQuery,
            scope=scope,
            lastSortPosition=visible.last.sortKey,
            expiry=now + 15min
        )

    return 200 {
        items: items,
        page: {limit: limit, hasMore: hasMore, nextCursor: nextCursor}
    }
```

**Pseudocode chỉ mang tính hướng dẫn**, không thể chạy trực tiếp. Một implementation thật cần xử lý:

- Nếu `visible` không có phần tử nhưng `hasMore=true`, đó có thể là lỗi dữ liệu/filter/policy cần được giải quyết, không thể lấy sort key của phần tử không tồn tại.
- Kiểm tra và áp quyền **trong query DB** hoặc kỹ thuật tương đương bảo đảm dữ liệu trả đúng; project sau fetch không thay thế row-level authorization.
- Nếu quyền theo field làm ẩn một field required, phải xác định một response representation khác hoặc từ chối, không trả schema sai.
- Query timeout/cancel và DB errors không được chuyển thành `200 []`.
- Cursor generation failures không được gây `hasMore=true` mà `nextCursor=null`.
- DB read consistency và replica selection phải phù hợp với live paging contract.
- Correlation IDs/logs không lưu raw cursor, token hay customer details.
- Unknown enum/field trong DB được xử lý theo contract version, không crash không kiểm soát.
- Query builder phải tránh nối raw field names vào SQL.

### 27.1. Vị trí xác minh yêu cầu hợp đồng

| Bước | Assertion thiết yếu |
|---|---|
| Authentication | Token hợp lệ cho API audience/issuer và chưa hết hạn |
| Authorization | Scope/tenant/object/field/filter permissions |
| Query parsing | Known keys, correct scalar/array types, duplicates policy |
| Business validation | Time range, status enums, filter combinations |
| Cursor verification | Integrity, expiry, binding, progress |
| Database selection | Auth scope và filters được áp trước limit |
| Ordering | Stable total sort, đúng tie-breaker |
| Page generation | maxItems, limit+1, hasMore/nextCursor |
| Serialization | JSON schema, privacy, headers |
| Observability | Metrics/logs phân loại đúng, không lộ PII |

## 28. Performance budget và query execution plan

API có thể đúng schema và không rò dữ liệu nhưng vẫn không đáp ứng được consumer nếu mỗi trang mất 20 giây.

### 28.1. Những phép đo có ý nghĩa

| Chỉ số | Vì sao cần |
|---|---|
| p50/p95/p99 latency tại public edge | Trải nghiệm latency ngoài handler |
| Query execution time tại database | Tìm query plan chậm |
| Rows examined vs rows returned | Phát hiện scan quá rộng/permission filter không hiệu quả |
| Buffer/cache hit, I/O | Giải thích tải hệ thống |
| Index use và sort spill | Kiểm index hỗ trợ filter+order |
| Response bytes và items/page | Hiểu tương quan page size–network |
| Cursor error rate | Client đang giữ query/scope/TTL sai? |
| `400` invalid filter/limit | Hợp đồng docs/SDK khó dùng? |
| `429` và quota-cost | Chống abuse và công bằng giữa clients |
| Timeouts/`503` | Capacity hay dependency không đáp ứng |
| Number of active queries | Tránh overload DB |
| Count/export demand | Dấu hiệu cần endpoint tổng hợp/batch riêng |

### 28.2. Benchmark theo bốn tình huống

1. **Trang đầu phổ biến:** `status=READY&warehouseId=wh_17&limit=50`.
2. **Trang sâu:** cursor ở sau hàng chục nghìn items, vẫn cùng filter.
3. **Filter thưa:** thời gian dài, ít kết quả, cần quyền phức tạp.
4. **High contention:** nhiều clients cùng kho trong giờ cao điểm.

Chỉ benchmark trang đầu trên test database 100 records chưa đủ. Hãy thử cùng engine, index, tenant distribution, concurrency và gateway config gần production.

### 28.3. Không chỉ tối ưu p95 bằng cách loại những query khó

Nếu product hứa hỗ trợ bộ lọc phức tạp trong 90 ngày nhưng backend thường timeout rồi team lặng lẽ thay `createdFrom` thành “7 ngày gần nhất”, đó là **breaking change**. Cần review lại task requirements, endpoint separation và version/migration, không làm khác contract để tạo dashboard đẹp.

### 28.4. Thiết kế SLO phù hợp tác vụ

Một ví dụ:

> Ít nhất 99% các GET collection requests hợp lệ trong quota trả kết quả đúng quyền, đúng filter/order và hoàn tất trong 700 ms tại public gateway, trên rolling 30 ngày.

Các con số là **target giả định**. Một SLI chỉ đếm HTTP `2xx` sẽ không phát hiện sai thứ tự, lọt quyền hoặc dữ liệu stale; cần contract/synthetic correctness guardrails riêng.

## 29. Sửa đổi filter, sort, limit và response theo thời gian

Vì API là hợp đồng tích hợp, mọi thay đổi phải được phân tích tương thích.

| Thay đổi | Tác động có thể xảy ra |
|---|---|
| Thêm optional filter mới | Client cũ thường không gửi, nhưng server cũ có thể không hiểu client mới |
| Đổi default sort | Trang đầu, thứ tự và cursor bị đổi; có thể breaking |
| Đổi `limit` mặc định 50 → 100 | Bytes, latency và UI pagination có thể đổi |
| Giảm `limit` max 200 → 100 | Client đang dùng 200 có thể bị lỗi |
| Đổi `createdBefore` từ exclusive sang inclusive | Trùng bản ghi ở biên kỳ; breaking semantics |
| Thay status enum hoặc nghĩa filter | Client nhận tập kết quả khác |
| Thêm `totalCount` | Có thể additive schema, nhưng có chi phí/PII count |
| Đổi cursor encoding/validation | Cursor cũ có thể bị reject giữa rollout |
| Đổi TTL cursor 15 phút → 2 phút | Client chậm bị lỗi, cần thông báo |
| Thêm sort field mới | Phát sinh index/consistency/security burden |
| Trả thêm PII field trong item | Security review bắt buộc dù parser cho phép |
| Thay live paging bằng snapshot paging | Có thể tăng chi phí và đổi freshness/semantics |

### 29.1. Version cursor trong rolling deploy

Một deployment có phiên bản A/B chạy đồng thời; cursor do server mới cấp có thể được route sang server cũ. Nếu server cũ không biết token version, client sẽ gặp lỗi ngẫu nhiên.

Cần kế hoạch:

- Version token rõ ràng và decoder hỗ trợ phiên bản trong thời hạn cần thiết.
- Hoặc sticky routing/feature gate có kiểm soát, không gây lẫn data scope.
- Expiry đã công bố và fallback an toàn.
- Revoke/rotate signing keys theo chính sách.
- Contract tests đa instance và region.

### 29.2. Hợp đồng sai không chữa bằng thay docs sau deploy

Nếu server v2 đổi sort/limit không được phê duyệt và đã triển khai, không nên chỉ chỉnh OpenAPI để hợp thức hóa. Cần xem consumer impact, sửa code/rollback hoặc migration được phê duyệt.

### 29.3. Thêm trường request khác thêm trường response

Client cũ đọc item summary có thể bỏ qua một field response mới. Nhưng client mới gửi filter mới tới server cũ có thể bị **400 UNKNOWN_QUERY_PARAMETER**. Server-first rollout hoặc version/capability negotiation có thể cần thiết.

## 30. Ma trận contract tests cho parsing và filtering

Những test dưới đây phải chạy với implementation thật theo khả năng, không chỉ JSON schema:

| # | Request/tình huống | Kỳ vọng |
|---|---|---|
| 1 | Không filter, không sort/limit | Mặc định sort `-createdAt,-id`, limit 50 |
| 2 | `status=READY` | Chỉ READY trong scope được phép |
| 3 | `warehouseId=wh_17` | Chỉ kho được quyền truy vấn |
| 4 | `customerId=cust_42` với quyền | Đúng customer scope, không lọt khác |
| 5 | `customerId` thiếu quyền | Không trả data, không leak existence |
| 6 | Nhiều filters | AND semantics đúng |
| 7 | `createdFrom` đúng biên | Gồm record tại đúng mốc from |
| 8 | `createdBefore` đúng biên | Loại record tại đúng mốc before |
| 9 | Hai kỳ thời gian kề nhau | Không trùng bản ghi chỉ vì biên |
| 10 | Thiếu một đầu mốc | `400` theo paired-time policy |
| 11 | `createdFrom >= createdBefore` | `400 INVALID_TIME_RANGE` |
| 12 | Time range 91 ngày | `400 TIME_RANGE_TOO_WIDE` |
| 13 | Timestamp sai format/offset | `400` rõ field, không đổi timezone âm thầm |
| 14 | Enum status chưa biết | `400 INVALID_FILTER_VALUE` |
| 15 | `status=ready` | Reject vì enum case-sensitive |
| 16 | `status=` | Reject empty value |
| 17 | `status=READY&status=PACKING` | Reject duplicate singular key |
| 18 | `limit=0` | `400 INVALID_LIMIT` |
| 19 | `limit=1` | Tối đa 1 item, hasMore đúng |
| 20 | `limit=200` | Tối đa 200 item |
| 21 | `limit=201` hoặc `limit=100000` | `400`, không silently clamp |
| 22 | `limit=abc` hoặc decimal | `400`, không ép kiểu sai |
| 23 | Duplicate `limit` | `400 DUPLICATE_PARAMETER` |
| 24 | `sort=-createdAt,-id` | Thứ tự chuẩn được hỗ trợ |
| 25 | `sort=customerEmail` | `400 UNSUPPORTED_SORT`, không leak |
| 26 | Unknown `shipingStatus` | `400 UNKNOWN_QUERY_PARAMETER` |
| 27 | Không có items sau filter | `200` và `items=[]`, `hasMore=false` |
| 28 | Record cùng `createdAt` | Thứ tự theo `id DESC` ổn định |
| 29 | Wrong type persisted/serialized | Không trả `200` schema sai lặng lẽ |
| 30 | Chặn quyền trước paging | Không thiếu trang/lọt data do filter hậu xử lý |

### 30.1. Thiết kế fixtures để test có ý nghĩa

Tạo dữ liệu synthetic:

```text
tenant_A:
  wh_17: 8 READY, 4 PACKING, 3 SHIPPED
  wh_18: 6 READY
tenant_B:
  wh_99: 7 READY

Đặc biệt:
  4 orders cùng createdAt nhưng id khác nhau.
  2 orders tại đúng createdFrom/createdBefore.
  1 order thuộc customer ngoài quyền caller.
```

Với `limit=2`, dùng dữ liệu có ít nhất ba kết quả hợp lệ để thử `limit+1` và `hasMore`; không test pagination chỉ trên hai bản ghi vì sẽ không thể biết cursor có tiến đúng không.

## 31. Ma trận contract tests cho cursor, consistency và quyền

| # | Tình huống | Kỳ vọng |
|---|---|---|
| 1 | Trang đầu có 3 items, `limit=2` | Trả 2, `hasMore=true`, cursor từ item thứ 2 |
| 2 | Trang thứ 2 | Không bỏ item thứ 3 |
| 3 | Trang cuối | `hasMore=false`, `nextCursor=null` |
| 4 | Cursor không thay đổi filter | Server tiếp tục đúng vị trí |
| 5 | Dùng cursor READY với filter SHIPPED | `400 CURSOR_QUERY_MISMATCH` |
| 6 | Đổi warehouse/customer filter | Không trộn tập; mismatch |
| 7 | Đổi limit trên request tiếp | Theo ví dụ reject mismatch |
| 8 | Cursor sai chữ ký/bytes | Lỗi, không có data |
| 9 | Cursor version chưa hỗ trợ | Lỗi có hướng phục hồi |
| 10 | Cursor expired | `CURSOR_EXPIRED`, restart theo policy |
| 11 | Cursor dài quá max | Reject trước xử lý tốn tài nguyên |
| 12 | Cursor của tenant A dùng với token B | Không trả dữ liệu A |
| 13 | Caller bị thu hồi quyền giữa hai trang | Request tiếp phải reauthorize |
| 14 | Người dùng đổi app/client scope | Không dùng cursor ngoài scope |
| 15 | Thêm order mới hơn cursor | Không lộn thứ tự của các trang sau |
| 16 | Order đổi status trong khi paging | Đúng live consistency policy, không hứa snapshot |
| 17 | Order bị xóa giữa hai trang | Không crash; cursor vẫn xử lý theo policy |
| 18 | Nhiều items cùng timestamp | Không trùng/thiếu chỉ vì tie |
| 19 | Timestamp microseconds | Không bị cắt precision trong cursor |
| 20 | Collation/ID compare thay đổi giữa nodes | Phát hiện mismatch hoặc có policy nhất quán |
| 21 | Hai API instances đọc cùng cursor | Cùng semantics và token support |
| 22 | Rolling deploy token version mới | Server cũ không làm hỏng khi được công bố hỗ trợ |
| 23 | Database replica lag | Không hứa consistency mạnh hơn thực tế |
| 24 | Query backend timeout | Trả lỗi; không `200 []` giả |
| 25 | Cursor tiến sai, lặp chính token | Contract test phát hiện vòng lặp |
| 26 | Page items > limit | Contract failure |
| 27 | hasMore true nhưng nextCursor null | Contract failure |
| 28 | hasMore false nhưng nextCursor non-null | Contract failure theo ca này |
| 29 | Count nếu được bổ sung | Không lộ tổng toàn hệ thống |
| 30 | Full export cần snapshot | Dùng workflow phù hợp, không nhầm live list |


## 32. Test bảo mật và khả năng chống lạm dụng: đừng chỉ thử dữ liệu đúng

Truy vấn collection có thể bị khai thác qua việc dò ID, thay filter, tạo các cursor giả hoặc ép backend scan dữ liệu lớn. Các test cần quan sát **response và side effects/telemetry**, không chỉ status.

| # | Đầu vào hoặc điều kiện | Kỳ vọng |
|---|---|---|
| 1 | Không token/credential không hợp lệ | `401` hoặc behavior xác thực đúng policy |
| 2 | Token đúng nhưng thiếu `orders:list` | `403`/policy, không trả trang |
| 3 | Tenant B dùng `warehouseId` của tenant A | Không trả item hoặc metadata ngoài quyền |
| 4 | Dùng cursor của tenant A trong session B | Không đọc tiếp tập A |
| 5 | Quyền bị thu hồi sau trang 1 | Trang 2 reauthorize, không dựa vào token cursor cũ |
| 6 | Filter `customerId` ngoài quyền | Không trở thành membership oracle |
| 7 | Sort/filter vào cột PII không khai báo | Reject mà không rò thông tin |
| 8 | `status=READY OR 1=1` | Không bị nối thành SQL |
| 9 | Cursor base64 chứa tenant giả | Integrity check và authz bảo vệ |
| 10 | Cursor chứa payload rất sâu/rất dài | Reject theo giới hạn trước khi gây resource exhaustion |
| 11 | Nhiều filters đắt hoặc time range rất rộng | Reject/route export theo hợp đồng |
| 12 | Một caller tạo nhiều concurrent queries nặng | Quota/concurrency guard bảo vệ các callers khác |
| 13 | Cache key thiếu tenant/scope/cursor | Test phát hiện cross-user response leak |
| 14 | Conditional 304 sau revoke | Không tái sử dụng quyền cũ |
| 15 | Raw URL chứa customer data | Logging/analytics policy không ghi trái phạm vi |
| 16 | Error response của cursor sai | Không echo token, signature detail hoặc SQL |
| 17 | Cùng tên route nhiều versions | Không lẫn phân loại metrics/API behavior |
| 18 | Gateway limit khác origin | Public contract được kiểm tại edge |
| 19 | Thực thi từ query chậm bị cancel | Không giữ DB transaction/connection vô hạn |
| 20 | Lặp request gây 429 | Không làm sai quota cho caller hợp lệ khác |

### 32.1. Kiểm quyền ở đâu cho query có count hoặc facet?

Nếu API bổ sung:

```json
{
  "items": [],
  "facets": {
    "READY": 205,
    "SHIPPED": 1904
  }
}
```

thì **facet counts cũng là dữ liệu**. Chúng phải tính từ tập đã được phép đọc, tránh để những con số phản ánh đơn của tenant khác. Việc không hiển thị field nhạy cảm trong `items` chưa đủ bảo vệ.

### 32.2. Kiểm thử với cache và cursor thực sự

Các unit tests thường gọi handler với một identity giả đã hợp lệ; chúng không bắt được lỗi gateway/cache. Cần ít nhất một bộ integration tests qua public routing với hai tenant synthetic và cursor thực do server cấp, rồi đổi credential, filter, quyền và conditionals.

### 32.3. Không dùng dữ liệu thật để kiểm security

Test phải tạo tenant và orders giả, làm sạch kết quả và không dùng email/token thực trong fixtures công khai. Đối với test liên quan PII, chỉ chứa dữ liệu tổng hợp theo chính sách cho phép.

## 33. Kiểm thử tải và vận hành: đúng nhưng có dùng được không?

Một endpoint có thể cho đúng kết quả ở 10 bản ghi nhưng không chịu được 1 triệu bản ghi và 500 requests/giây.

### 33.1. Phép thử và kết quả nên đo

| Kịch bản | Điều cần quan sát |
|---|---|
| Trang đầu filter phổ biến | p95 latency, index selectivity, rows examined |
| Trang thứ 1000 tương đương keyset | Latency có tăng tuyến tính theo độ sâu không? |
| Filter không có kết quả | Query time và scan cost |
| Warehouse có 90% toàn bộ orders | Hot partition và index/lock contention |
| Nhiều tenants cùng truy vấn | Công bằng, isolation và quota |
| Cursor bị sai liên tục | Chi phí validate trước DB và error rate |
| `limit=1` so với `limit=200` | Response bytes, CPU, memory và tail latency |
| 50 concurrent expensive GETs | Pool saturation, cancellation và load shedding |
| DB failover/read replica lag | Behavior tương thích consistency policy |
| CDN/gateway timeout | Trả lỗi rõ, không `200 []` hoặc trang cắt ngắn |
| Mixed-version deployment | Cursor compatibility và default filter behavior |
| Query cancellation | Không giữ session/connection sau request hết deadline |

### 33.2. Tối ưu phải giữ tính đúng và quyền

Không được bỏ permission join vì “query nhanh hơn”, thay `LIMIT 200` thành `LIMIT 10` âm thầm để giảm p99, hoặc trả data từ shared cache chưa có tenant isolation. Performance tốt nhưng sai hợp đồng không phải cải tiến.

### 33.3. Phân loại lỗi theo nguồn

- `400 INVALID_FILTER`: có thể là vấn đề DX/docs/client usage, không nhất thiết provider outage.
- `429` trong quota đã công bố: policy response.
- `429` xảy ra với caller hợp lệ dưới quota do overload: consumer harm theo SLO.
- `500/503`: thường là provider failure cho eligible requests.
- `200` nhưng thiếu items/khác sort/tenant: **correctness failure** dù status đẹp.

Metrics nên phân nhóm theo **route template, operation, region, result class và release**, không đặt raw cursor, ID hay query text làm metric labels.

## 34. Contract tests end-to-end từ góc nhìn consumer

Một client tích hợp đúng cần duyệt và sử dụng kết quả có kiểm soát.

### 34.1. Kịch bản chuẩn

```mermaid
sequenceDiagram
    participant C as Consumer
    participant G as API Gateway
    participant A as Orders API
    participant D as Orders DB
    C->>G: GET /orders?status=READY&limit=2
    G->>A: Authenticate and forward
    A->>D: Authorized + filtered + stable order, LIMIT 3
    D-->>A: 3 rows
    A-->>G: items 2 + hasMore + cursor
    G-->>C: 200 JSON page
    C->>G: GET same query + cursor
    G->>A: Reauthorize and verify token
    A->>D: Authorized seek after last item, LIMIT 3
    D-->>A: remaining rows
    A-->>G: 200 final page
    G-->>C: 200 items + hasMore=false
```

Sau hai trang, consumer kiểm:

1. Tất cả items thuộc caller scope và filter.
2. Từng trang sắp xếp `-createdAt,-id`.
3. Toàn bộ chuỗi kết quả giảm dần theo cùng thứ tự, theo mức live consistency đã cam kết.
4. Không có ID trùng trong fixture tĩnh.
5. Mỗi trang `items.length <= limit`.
6. `hasMore` và `nextCursor` nhất quán.
7. Không có một khoảng dữ liệu fixture cố định bị bỏ sót.
8. API không trả kết quả sai khi token/permission thay đổi.
9. Lỗi/timing được client xử lý theo contract.
10. Client không suy từ `hasMore=false` rằng database không bao giờ có order mới.

### 34.2. Test riêng dữ liệu tĩnh và dữ liệu biến động

Đối với dataset **tĩnh**, kiểm chính xác chuỗi IDs bằng golden fixtures. Với dataset **live**, kiểm những invariant hợp đồng vẫn đúng (quyền, thứ tự per-page, seek progression, chính sách snapshot), không ép kết quả bằng một snapshot giả nếu service không hứa.

### 34.3. Bắt lỗi frontend/SDK

Một số lỗi consumer:

- Dùng lại cursor nhưng quên gửi `status`/`warehouseId`.
- Chuyển query từ `status=READY` sang `PACKING` mà không reset cursor.
- Coi `items.length < limit` là trang cuối dù server đã cung cấp `hasMore`.
- Coi response `200 []` là “không có quyền”, thay vì kết quả rỗng hợp lệ.
- Retry vô hạn `400 INVALID_CURSOR` thay vì bắt đầu query mới.
- Lưu raw cursor vào analytics hoặc URL chia sẻ công khai.
- Nối các trang live như kết quả đối soát chính xác.
- Tích toàn bộ items vào RAM khi người dùng chỉ xem một trang.
- Không giới hạn số request khi một response sai làm cursor lặp.

**Chất lượng tích hợp là trách nhiệm của cả producer và consumer**, với hợp đồng đủ cụ thể để hai bên kiểm thử độc lập.

## 35. Rà soát thiết kế: một bản ghi quyết định có thể dùng trong review

Một đội nên có **Decision Record** cho những lựa chọn ảnh hưởng consumer:

```text
Decision ID: ORDERS-QUERY-001
Context:
  - Warehouse UI needs recent authorized READY orders.
  - Customer support needs time-bounded lookup.
  - Monthly reconciliation requires a consistent export.

Decision:
  - GET /v1/orders with allowlisted filters.
  - sort=-createdAt,-id, deterministic tie-breaker.
  - Cursor keyset paging, limit default 50, max 200.
  - Cursor TTL 15m, query/scope binding, opaque and protected.
  - Live results: no full snapshot guarantee.
  - Count omitted by default.
  - Interactive time range max 90 days when provided.
  - Reconciliation uses a separate async export endpoint.

Alternatives:
  - offset/page number (easy UI, weak deep-page behavior)
  - unbounded GET list (not acceptable for size/security)
  - snapshot for every query (high cost for ordinary UI)
  - generic SQL-like query language (security/performance burden)

Risks:
  - status may change between pages
  - cursor expiry during slow client traversal
  - index needs vary by query shape
  - cross-tenant leakage if auth predicate is misplaced

Mitigations:
  - consumer docs, tests and explicit consistency policy
  - query-bound signed cursor and per-page reauthorization
  - load tests, index review, performance budget
  - export job for exact period reconciliation

Owner:
  Orders API product owner and implementation owner

Validation:
  OpenAPI, provider tests, consumer tests,
  authz tests, cursor race tests and edge smoke checks
```

Những tên và con số là giả định của ca học. Điều có giá trị là **mỗi lựa chọn có lý do, phương án thay thế, rủi ro và cách kiểm chứng**.

### 35.1. Những câu hỏi của reviewer

- User journey nào chưa được hỗ trợ bởi bộ filter hiện tại?
- Có phải field nào cũng được tìm kiếm/sort không? Vì sao?
- Một thứ tự nhất quán được bảo đảm thế nào khi timestamps trùng?
- Cursor có thể lộ tenant/PII hoặc được dùng như credential không?
- `limit`/date range có đủ bảo vệ tài nguyên khi query có joins và filters thưa?
- Điều gì xảy ra khi data thay đổi giữa hai trang?
- Nếu consumer cần đúng **toàn bộ** dữ liệu trong một kỳ, workflow nào đáp ứng?
- Có thể kiểm chứng lỗi cursor expired/invalid mà không đoán nội dung token không?
- Có cặp consumer được hỗ trợ nào phụ thuộc vào default sort/page size cũ?
- Cấu hình gateway/cache có làm thay public contract không?

## 36. Anti-patterns: mẫu sai và cách sửa

### 36.1. Lấy một trang trước rồi lọc quyền

```text
Sai: SELECT global LIMIT 50 → filter tenant in memory.
Đúng: scope by trusted tenant/permissions → filter → order → LIMIT.
```

Hậu quả của cách sai: trang có ít items hơn, next cursor sai, count rò dữ liệu.

### 36.2. Chỉ sort theo timestamp

```text
Sai: ORDER BY created_at DESC
Đúng: ORDER BY created_at DESC, id DESC
      với tie-breaker unique và seek predicate tương ứng.
```

Hậu quả của cách sai: các item cùng timestamp bị bỏ sót hoặc trùng khi đi trang.

### 36.3. Bỏ qua cursor mismatch

```text
Sai: cursor READY được dùng tiếp với status=SHIPPED.
Đúng: verify normalized query fingerprint, scope and expiry.
```

Hậu quả: kết quả khó giải thích, có thể rò thông tin ngoài tập query.

### 36.4. Chặn trang ở giới hạn nội bộ nhưng báo đã hết

```text
Sai: hard stop after 10,000 items → hasMore=false dù vẫn còn.
Đúng: contract max traversal rõ + lỗi/continuation/async export.
```

Hậu quả: consumer tin rằng dữ liệu đã đầy đủ trong khi bị cắt.

### 36.5. Trả 200 [] khi database timeout

```text
Sai: catch all exceptions → return {items:[],hasMore:false}
Đúng: classify errors, return 503/appropriate failure with recovery.
```

Hậu quả: dashboard/xuất báo cáo bị thiếu dữ liệu mà không ai biết là lỗi.

### 36.6. Tính tổng count trước quyền

```text
Sai: SELECT COUNT(*) FROM all_orders;
Đúng: COUNT only within authorized, filtered scope, or omit.
```

Hậu quả: leak volume của người dùng khác và query đắt.

### 36.7. Dùng một GET để stream mọi record

```text
Sai: GET /orders?limit=1000000 rồi trả hàng GB dữ liệu.
Đúng: interactive pagination; async export with snapshot if needed.
```

Hậu quả: timeout, memory pressure, inconsistent traversal.

### 36.8. Nhận mọi filter/sort

```text
Sai: sort=<raw SQL expression>, filter=<JSON-to-SQL arbitrary tree>
Đúng: explicit allowlist, typed predicates, bounded query complexity.
```

Hậu quả: SQL injection, data probing, resource abuse.

### 36.9. Tự cho rằng cursor = snapshot

```text
Sai: "Using cursor guarantees no missing records during edits."
Đúng: document live/seek consistency; snapshot needs own mechanism.
```

Hậu quả: đối soát sai khi records đổi status hoặc bị xóa.

### 36.10. Chỉ đo success bằng HTTP 200

```text
Sai: 99.99% HTTP 200 means pagination contract is correct.
Đúng: test correctness, permissions, order, cursor and latency.
```

Hậu quả: API nhanh nhưng trả sai tập dữ liệu vẫn đạt chỉ số.

## 37. Bài tập tình huống tổng hợp: đánh giá API của một đội khác

Một nhóm đề xuất thay API trong ca học bằng phiên bản sau:

```http
GET /v1/orders?tenantId=t_9&status=READY&sort=createdAt&limit=10000&page=5 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

Họ đưa ra những quyết định:

1. Tenant ID lấy trực tiếp từ query parameter `tenantId`.
2. SQL dùng `SELECT *` vì “client có thể bỏ những field không cần”.
3. Dùng `ORDER BY created_at DESC`, không tie-breaker.
4. Dùng `OFFSET page*limit` với page bắt đầu từ 1 nhưng không công bố rõ.
5. Nếu `limit` lớn hơn 500, tự clamp về 500 và vẫn trả metadata theo giá trị client yêu cầu.
6. Đối với kho không có quyền, lấy từ DB trước rồi filter trong code.
7. Bỏ qua các unknown query parameters để “dễ mở rộng”.
8. Trả `totalCount` toàn hệ thống để UI tính số trang.
9. Khi DB query timeout, trả `200 {"items":[]}`.
10. Mọi response được cache public 60 giây bằng key chỉ chứa path.
11. Consumer được khuyên tải toàn bộ 1 triệu đơn bằng cách lặp trang số.
12. API docs chỉ có happy path 200, không có errors hoặc độ mới dữ liệu.
13. Cho `sort=customerEmail` mà không kiểm quyền.
14. Đếm request success ratio từ application handler, không đo gateway timeout.
15. Không có test khi timestamp trùng hoặc dữ liệu đổi giữa các trang.
16. Khi bug xuất hiện, team dự định đổi sort mặc định mà không nâng API contract.

### Bài tập

1. Xác định **ít nhất 12 lỗi thiết kế**, phân loại theo bảo mật, dữ liệu, HTTP, compatibility, performance và reliability.
2. Chọn lại tập filters phù hợp ba consumer đã nêu ở mục 2.
3. Giải thích vì sao `ORDER BY created_at DESC` chưa đủ để phân trang cursor.
4. Viết request/response ví dụ có `limit` và `nextCursor`.
5. Định nghĩa ngữ nghĩa ranh giới `createdFrom`/`createdBefore` bằng hai timestamps.
6. Đề xuất chính sách unknown/duplicate/invalid query parameters.
7. Với hai tenants cùng biết một warehouse ID, giải thích cách kiểm quyền trước paging/count.
8. So sánh offset với keyset cho các thao tác duyệt trang sâu.
9. Nêu sự khác biệt giữa live pagination và snapshot export.
10. Viết logic `limit+1` và chọn item dùng để tạo cursor.
11. Trình bày chính sách lỗi khi cursor hết hạn hoặc bị dùng sai filter.
12. Nêu những indexes cần benchmark và trường hợp query plan có thể chậm.
13. Lập một ma trận **ít nhất 15 contract tests**, gồm security và concurrency.
14. Đề xuất SLI/SLO cùng guardrails để phát hiện kết quả đúng/sai.
15. Phân tích kế hoạch rollout nếu hệ thống đã có clients dùng `page=5`.

## 38. Gợi ý lời giải và trade-off

### 38.1. Mười hai nhận xét đầu tiên cần phát hiện

- **Tenant ID từ query:** không đáng tin, có nguy cơ IDOR/BOLA. Dùng scope đã xác thực.
- **SELECT *:** body không được kiểm soát kích thước và field-level authorization, có thể lộ PII.
- **Thiếu tie-breaker:** thứ tự giữa timestamps trùng không xác định.
- **OFFSET deep pages:** tốn chi phí và có thể trượt vị trí khi insert/delete.
- **Clamping không công bố:** phản hồi không đúng yêu cầu đã ghi trong metadata.
- **Authorization sau LIMIT:** trang sai và có thể leak count/cursor.
- **Unknown parameter bị bỏ qua:** typo có thể tạo query khác ý định caller.
- **Total count toàn hệ thống:** leak quy mô và gây query nặng.
- **Timeout thành empty result:** false success nghiêm trọng.
- **Shared cache chỉ theo path:** rò dữ liệu giữa filter/tenant/users.
- **Duyệt 1 triệu records bằng list:** hiệu năng và consistency không đáp ứng export.
- **Docs không có lỗi/limits:** consumer không biết phục hồi.
- **Sort theo email:** có thể lộ thông tin nhạy cảm.
- **Handler-only metrics:** bỏ sót lỗi gateway người dùng thấy.
- **Không test dữ liệu biến động:** không chứng minh pagination contract.
- **Đổi default không qua review:** có thể breaking với SDK/client cũ.

### 38.2. Một thiết kế cân bằng hơn

```http
GET /v1/orders?status=READY&warehouseId=wh_17&createdFrom=2026-11-01T00%3A00%3A00Z&createdBefore=2026-12-01T00%3A00%3A00Z&limit=50 HTTP/1.1
Authorization: Bearer <access_token>
```

```json
{
  "items": [
    {
      "id": "ord_410",
      "status": "READY",
      "warehouseId": "wh_17",
      "createdAt": "2026-11-25T10:30:00Z",
      "totalAmountMinor": 125000,
      "currency": "VND"
    }
  ],
  "page": {
    "limit": 50,
    "hasMore": false,
    "nextCursor": null
  }
}
```

Mẫu chỉ có một item và `hasMore=false` là **fixture một phần tử**, không đại diện trường hợp còn nhiều trang. Một fixture khác cần trả `hasMore=true` và cursor dùng được.

### 38.3. Lựa chọn và giới hạn phải được giải thích

- **Default 50, max 200:** bảo vệ size/CPU; đo với workload thực.
- **Một sort mặc định:** đơn giản và ổn định, có unique tie-breaker.
- **Cursor live:** tốt cho UI, không bảo đảm snapshot khi data đổi.
- **Export async:** giải quyết kỳ đối soát với snapshot/retention.
- **No totalCount:** tránh chi phí/count leak, thêm sau khi có nhu cầu đã thẩm định.
- **Strict request validation:** tránh typo âm thầm; muốn chuyển policy phải xét client cũ.
- **Tenant scope authoritative:** áp permission trong DB query và kết quả.
- **Cache private/no-store:** đơn giản cho dữ liệu cá nhân; tối ưu cache sau nếu có bằng chứng an toàn.

### 38.4. Vấn đề tương thích nếu API đã tồn tại

Nếu clients đang dùng `page=5`, không thể tùy tiện xóa `page` và chuyển sang `cursor` mà không có migration. Có thể:

1. Duy trì v1 offset theo hỗ trợ đã cam kết trong thời hạn chuyển đổi.
2. Thêm v2 cursor hoặc capability opt-in rõ ràng.
3. Viết migration guide với ví dụ SDK lấy `nextCursor`.
4. Kiểm consumer-driven contracts cho clients được hỗ trợ.
5. Đo usage `page` vs `cursor` bằng metrics có thể chấp nhận về privacy.
6. Khi hết thời hạn deprecation, sunset v1 theo policy đã công bố.
7. Đảm bảo data/security filters tương đương trong cả hai versions.
8. Không dùng fallback tự trả cursor mà thiếu metadata của contract cũ.

**Kết quả design review phải có kế hoạch cho những consumers đang tồn tại**, không chỉ kiến trúc đích của team.

## 39. Rubric rà soát chất lượng thiết kế API truy vấn

Một rubric có thể dùng trong workshop hoặc review trước khi triển khai:

| Nhóm đánh giá | Trọng số gợi ý | Bằng chứng cần có |
|---|---:|---|
| **Đúng nhu cầu và ngữ nghĩa filter** | 20 | Consumer journeys, typed filters, temporal boundaries, errors |
| **Authorization và privacy** | 25 | Trusted tenant scope, row/field/filter permissions, negative tests |
| **Pagination và consistency** | 20 | Stable sort, cursor binding/expiry, hasMore, live vs snapshot |
| **Performance và giới hạn** | 15 | Max size/range, indexes, plans, quota, load tests |
| **Hợp đồng HTTP/OpenAPI và DX** | 10 | Spec, examples, errors, SDK instructions, backward compatibility |
| **Vận hành và testability** | 10 | Metrics/SLI, synthetic tests, runbooks, rollout/rollback |
| **Tổng** | **100** |  |

Trọng số này là **công cụ đào tạo**, không phải chuẩn ngành. Một thiết kế có 95/100 nhưng **lộ dữ liệu tenant** hoặc không thể bảo vệ truy vấn khỏi abuse vẫn có thể bị **chặn phát hành**; không cho phép điểm cao ở tài liệu bù cho lỗi bảo mật nghiêm trọng.

### Điều kiện “must pass” ngoài điểm số

- Không có truy cập chéo tenant ngoài quyền.
- Không để filter/count/cursor trở thành membership oracle ngoài chính sách.
- Query không bị SQL injection hoặc thực thi expression tùy ý.
- Không có `200` rỗng giả khi backend timeout.
- Cursor không thể bị giả mạo/đổi scope.
- Pagination trả đúng thứ tự, metadata và giới hạn.
- Có đường phục hồi cho lỗi cursor/quota và migration cho breaking change.
- Load test chứng minh các truy vấn được hỗ trợ hoạt động trong ngân sách.
- Có test cho ranh giới thời gian, null, timestamp tie và data mutation.
- Có owner cho contract, quota, security và vận hành.

## 40. Checklist trước khi phát hành API truy vấn

- [ ] Consumer journeys được xác định bằng nhiệm vụ, không chỉ nhu cầu “list tất cả”.
- [ ] Endpoint collection dùng method/URI nhất quán với ngữ nghĩa đọc.
- [ ] Các filter được allowlist, typed và có quyền tương ứng.
- [ ] Có định nghĩa AND/OR, exact/range/search và cách kết hợp filter.
- [ ] Khoảng thời gian dùng biên inclusive/exclusive và timezone rõ.
- [ ] Missing, empty, null-string, duplicate và unknown query params có policy.
- [ ] Query tối thiểu không filter có default/range rõ và được benchmark.
- [ ] Tenant/principal scope lấy từ nguồn xác thực, không tin header/query tùy ý.
- [ ] Authorization được áp trước limit/pagination/count.
- [ ] Không cho filter/sort/count theo field nhạy cảm nếu chưa có quyền.
- [ ] Sort được allowlist và có unique deterministic tie-breaker.
- [ ] Cursor lưu đủ seek position và dùng cùng collation/precision với DB.
- [ ] Cursor opaque, integrity-protected, có expiry và version hỗ trợ.
- [ ] Cursor được ràng buộc filter, sort, tenant/scope và page policy.
- [ ] Mỗi request dùng cursor phải được xác thực/phân quyền lại.
- [ ] Client đổi filter phải reset cursor.
- [ ] Có default/max page size và hành vi out-of-range rõ.
- [ ] `limit+1` tính hasMore; cursor lấy từ item cuối đã trả.
- [ ] `hasMore`/`nextCursor` có invariant test, không có vòng lặp vô hạn.
- [ ] Empty result là `200 items=[]`, không dùng `404` sai nghĩa.
- [ ] Không silently truncate tập kết quả rồi tuyên bố đã hết.
- [ ] `totalCount` nếu có phải theo scope/filter và chi phí được quản lý.
- [ ] Live paging khác snapshot/export được giải thích.
- [ ] Có workflow snapshot/export cho nghiệp vụ yêu cầu toàn vẹn dữ liệu.
- [ ] Query plan/index và permission joins được benchmark với data lớn.
- [ ] Response item là summary bounded, không tự trả PII/nested data lớn.
- [ ] API có giới hạn range, URL, response bytes, query time và concurrency.
- [ ] HTTP errors, Problem Details codes và retry/backoff được công bố.
- [ ] Không dùng 206 cho JSON page hoặc 413 cho response quá lớn.
- [ ] Cache-Control, cursor/filter cache variants và authz được kiểm ở edge.
- [ ] Gateway và origin có cùng giới hạn/hành vi public contract.
- [ ] OpenAPI 3.1 có schema, examples, auth, parameters, responses phù hợp.
- [ ] Runtime validation và code không dựa chỉ vào `default` trong schema.
- [ ] Provider/consumer contract tests có cả negative và security cases.
- [ ] Có fixtures nhiều timestamps trùng, biên thời gian và data đổi giữa trang.
- [ ] Rolling deploy/versioning đã xét cursor token compatibility.
- [ ] Có migration nếu thay offset/default sort/limit hoặc semantics cũ.
- [ ] Logs/metrics/traces không lưu raw token, cursor hay PII không cần thiết.
- [ ] SLI/SLO và guardrails đo đúng kết quả/lỗi gateway, không chỉ HTTP 200.
- [ ] Có runbook, owner, canary, rollback và tài liệu phục hồi khi cursor lỗi.
- [ ] Những giới hạn và trade-off đều được đánh giá dựa trên consumer task.

## 41. Ghi nhớ

**Thiết kế API truy vấn là thiết kế hợp đồng về một tập dữ liệu, không chỉ một URL trả array.** Consumer cần biết **tập nào mình có quyền đọc, các filter loại dữ liệu thế nào, thứ tự nào ổn định, một trang chứa tối đa bao nhiêu item, và khi nào có thể tiếp tục**.

Ba nguyên tắc quan trọng nhất:

1. **Đúng và an toàn trước khi nhanh:** áp tenant/object/field authorization trước pagination/count; không cho filter/search/sort trở thành đường vòng rò dữ liệu.
2. **Phân trang có ngữ nghĩa rõ:** sort có tie-breaker unique, cursor ràng buộc query/scope, giới hạn kết quả được công bố, `hasMore` và `nextCursor` phản ánh kết quả thật.
3. **Không hứa snapshot khi chỉ có live cursor:** dữ liệu thay đổi giữa trang; nếu consumer cần dữ liệu đầy đủ tại một mốc để đối soát, hãy dùng snapshot/export có contract riêng.

Về HTTP, một truy vấn hợp lệ không có kết quả vẫn có thể trả `200` với `items=[]`; lỗi query invalid khác query timeout; pagination không cần `206 Partial Content`. Về reliability và hiệu năng, `limit`, time ranges, quotas, indexes, cursor expiry và retry là một phần quan trọng của contract, không phải chi tiết triển khai vô hình.

Trong module `INTEGRATION_API_FUNDAMENTALS`, ca học này tổng hợp cách cân nhắc **đúng dữ liệu, đúng quyền, HTTP semantics, tương thích, hiệu năng và vận hành** để API truy vấn đáp ứng những tác vụ cụ thể của bên tích hợp và có thể được rà soát/kiểm thử trước khi đưa vào sử dụng.

**Tài liệu tham khảo:**

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): GET, status codes, request targets và conditional requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): Cache-Control, private/no-store, validators và shared caches.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): error types và extension fields có cấu trúc.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): query parameters, schemas, responses, security và examples.
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12): mô tả required/optional/null, arrays, enums và validation.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): Broken Object Level Authorization, resource consumption và các rủi ro API.
- [RFC 3339 — Date and Time on the Internet](https://www.rfc-editor.org/rfc/rfc3339): format thời gian và offset.
- [Google SRE Book — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): chọn SLI/SLO phản ánh nhu cầu consumer, hỗ trợ vận hành API.
