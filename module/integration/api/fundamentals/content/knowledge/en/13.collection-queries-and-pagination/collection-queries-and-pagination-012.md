# Giới hạn độ phức tạp của truy vấn để bảo vệ tài nguyên hệ thống

Một API truy vấn danh sách có thể rất dễ sử dụng lúc mới ra mắt: client gửi bộ lọc, sắp xếp, chọn trường và phân trang, server trả các tài nguyên phù hợp. Nhưng khi lượng dữ liệu, số lượng consumer và khả năng truy vấn tăng lên, **một request hợp lệ về cú pháp chưa chắc an toàn về chi phí**. Cùng endpoint `GET /v1/orders`, việc lọc theo mã đơn có thể mất vài mili giây, trong khi kết hợp hàng chục điều kiện `OR`, sắp xếp trên trường không có index, `expand` nhiều quan hệ và phân trang hàng triệu dòng có thể chiếm CPU, RAM, kết nối database và thời gian của các request khác.

Vì vậy, **giới hạn độ phức tạp của truy vấn là một phần của hợp đồng API**, không chỉ là cấu hình tối ưu hiệu năng bên trong server. Client cần biết khả năng truy vấn và các giới hạn được công bố; server cần **từ chối sớm** yêu cầu vượt ngân sách, **giới hạn tài nguyên thực sự** ở tầng thực thi, đồng thời trả phản hồi lỗi để client có thể sửa truy vấn mà không phải đoán.

Bài học thuộc chương **Thiết kế truy vấn, tập hợp và phân trang** của module `INTEGRATION_API_FUNDAMENTALS`. Nội dung tiếp cận API như hợp đồng giao tiếp giữa các hệ thống, kết nối ngữ nghĩa HTTP, representation và schema với độ tin cậy, bảo mật, hiệu năng, tương thích và nhu cầu tích hợp thực tế.

Trong bài, các con số như `limit <= 100`, tối đa 12 nút bộ lọc, thời gian thực thi 2 giây hoặc ngân sách 1.000 điểm là **chính sách minh họa**, **không phải quy định của HTTP hay ngưỡng tối ưu cho mọi hệ thống**. Ngưỡng vận hành thật phải được đo, kiểm thử, đánh giá theo dữ liệu, SLO và năng lực hạ tầng.

## 1. Vì sao cần bảo vệ hệ thống khỏi truy vấn quá phức tạp?

Xét ba request cùng tới collection đơn hàng:

```http
GET /v1/orders?status=confirmed&limit=25 HTTP/1.1
Accept: application/json
```

```http
GET /v1/orders?sort=-totalAmount&limit=100 HTTP/1.1
Accept: application/json
```

```http
GET /v1/orders?filter=(...many-OR-conditions...)&expand=items,payments,shipments&limit=100 HTTP/1.1
Accept: application/json
```

Request đầu có thể dùng index theo `tenantId`, `status` và khóa sắp xếp. Request thứ hai có thể cần sort nhiều bản ghi nếu chưa có index phù hợp. Request thứ ba có thể phát sinh nhiều phép nối hoặc nhiều truy vấn phụ và tạo **fan-out** dữ liệu lớn.

Dù một API hỗ trợ các tham số `sort`, `filter` và `expand`, không có nghĩa **mọi tổ hợp** của chúng phải được phép.

### Hậu quả thường thấy

- **Database quá tải:** scan bảng lớn, sort tốn bộ nhớ, aggregate, join tăng kích thước kết quả trung gian.
- **N+1 query:** lấy 100 đơn rồi mỗi đơn lại gọi riêng service thanh toán và vận chuyển.
- **Kết nối cạn:** request chạy lâu giữ connection, transaction hoặc worker thread.
- **Timeout dây chuyền:** gateway ngắt trước khi database ngừng xử lý; các retry tạo thêm tải.
- **Noisy neighbor:** một tenant hoặc consumer tạo truy vấn nặng khiến tenant khác chậm theo.
- **Chi phí bất ngờ:** băng thông, cache miss, memory, I/O và chi phí dịch vụ downstream tăng.
- **Rủi ro bảo mật:** truy vấn có thể gây từ chối dịch vụ (DoS), thăm dò trường nhạy cảm hoặc vượt scope tenant nếu triển khai sai.

**GET là phương thức an toàn (safe) theo ngữ nghĩa HTTP, không phải lời bảo đảm rằng truy vấn rẻ hoặc ít tiêu thụ tài nguyên.** Một GET có thể hợp lệ và không yêu cầu thay đổi dữ liệu nhưng vẫn tốn CPU/IO rất lớn.

## 2. Định nghĩa “độ phức tạp” gồm những chiều nào?

Không nên đo độ phức tạp bằng **độ dài URL** đơn thuần. Truy vấn ngắn như `sort=-largeTextField` có thể rất đắt; truy vấn dài gồm nhiều ID trên một index tốt có thể rẻ hơn. Các chiều cần đánh giá:

| Chiều | Ví dụ | Tài nguyên bị ảnh hưởng |
|---|---|---|
| **Kích thước đầu ra** | `limit=100000` hoặc trả payload có nhiều trường | Băng thông, RAM, serialization |
| **Độ sâu logic lọc** | `(A OR (B AND (C OR D)))` lồng nhiều cấp | Parser, planner, CPU |
| **Số nút/nhánh lọc** | Hàng trăm điều kiện `OR`, `IN` với hàng nghìn phần tử | Query planning, index, CPU |
| **Loại toán tử** | `contains`, regex, fuzzy matching, wildcard đầu chuỗi | Scan, CPU, ReDoS |
| **Sắp xếp** | Sort trên biểu thức tính toán hoặc trường không có index | CPU, memory, disk spill |
| **Join/expand** | `expand=items,payments,shipments` | DB joins, fan-out, downstream RPC |
| **Aggregate** | Count distinct, group-by nhiều chiều | Memory, scan, CPU |
| **Độ sâu phân trang** | `offset=500000` | I/O, đọc/bỏ qua nhiều dòng |
| **Tần suất và đồng thời** | 100 request nặng đồng thời | Queue, connection pool, tải tổng |
| **Kích thước dữ liệu theo tenant** | Tenant có 10 triệu đơn | Chi phí không đồng đều theo phân vùng |
| **Khả năng chọn lọc** | `status=confirmed` khớp 99% dữ liệu | Số dòng cần đọc |
| **Độ mới và nhất quán** | Tổng số bản ghi chính xác theo snapshot | Khóa, tính toán, thời gian xử lý |

Thay vì một cờ `tooComplex`, thiết kế thường cần **một tập giới hạn cứng** và **ngân sách chi phí tương đối**. Giới hạn cứng dễ kiểm tra trước khi truy cập database; ước lượng chi phí giúp phát hiện tổ hợp rất nặng dù từng tham số riêng lẻ đều hợp lệ.

## 3. Hợp đồng truy vấn minh họa cho collection đơn hàng

Giả sử API có endpoint:

```http
GET /v1/orders?status=confirmed&createdFrom=2026-01-01T00%3A00%3A00Z&sort=-createdAt,id&limit=25 HTTP/1.1
Accept: application/json
Authorization: Bearer <token>
```

Để tập trung vào thiết kế, ta giả định:

- Mọi request chỉ được truy vấn **đơn hàng trong tenant và phạm vi quyền hiện tại**.
- Các tham số `status` và `createdFrom` là cú pháp query được tài liệu hóa.
- `sort=-createdAt,id` nghĩa là `createdAt DESC, id ASC` theo quy ước API.
- `limit` mặc định 25 và tối đa 100.
- Client dùng `cursor` để lấy trang tiếp theo; không được tự phân tích cursor.
- Một số truy vấn không được phép dùng `expand` hoặc `aggregate`; nếu có hỗ trợ thì phải định nghĩa riêng.

### Bảng chính sách minh họa

| Thành phần | Chính sách ví dụ | Lý do |
|---|---|---|
| `limit` | Mặc định 25, tối đa 100 | Chặn response quá lớn |
| `filter` | Tối đa 12 node, depth tối đa 3 | Hạn chế parser/planner |
| `OR` | Tối đa 4 nhánh trong một nhóm | Giảm các tổ hợp khó tối ưu |
| `IN` | Tối đa 50 giá trị trên field được hỗ trợ | Giảm kích thước kế hoạch |
| `sort` | Tối đa 2 khóa business + tie-breaker ID | Giới hạn sort và bảo đảm total order |
| `expand` | Tối đa 2 quan hệ; không cho lồng tùy ý | Hạn chế fan-out |
| `fields` | Chỉ tên trường thuộc allowlist, giới hạn số lượng | Tránh projection bất ngờ |
| `offset` | Không hỗ trợ hoặc tối đa 1.000 cho API legacy | Hạn chế deep offset |
| `cursor` | Opaque, bị ràng buộc với filter/sort/tenant | Bảo vệ tính đúng của phân trang |
| `regex` | Không hỗ trợ ở endpoint này | Tránh ReDoS/full scan ngoài kiểm soát |
| Chi phí ước lượng | Tối đa 1.000 điểm theo mô hình nội bộ | Chặn tổ hợp nặng |
| Thời gian chạy truy vấn | Deadline minh họa 2 giây | Giữ SLO và tài nguyên |
| Đồng thời per-tenant | Ví dụ 5 truy vấn nặng | Giảm noisy neighbor |

Các con số chỉ là **một cấu hình thử nghiệm**. Không được sao chép vào hệ thống thật mà không xét số bản ghi, hạ tầng, peak traffic, độ chọn lọc, cache, quyền và ngân sách SLO.

### Ví dụ phản hồi có cấu trúc

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {"id":"ord_2048","status":"confirmed","createdAt":"2026-10-15T09:30:00Z"},
    {"id":"ord_2041","status":"confirmed","createdAt":"2026-10-15T08:40:00Z"}
  ],
  "page": {
    "limit": 25,
    "nextCursor": "opaque-page-token"
  }
}
```

`page.limit` là giá trị áp dụng; số phần tử thực tế có thể nhỏ hơn limit. `nextCursor` là giá trị ví dụ, server có thể trả `null` hoặc bỏ trường khi hết trang, nhưng **phải thống nhất contract**.

## 4. Lớp bảo vệ thứ nhất: cú pháp truy vấn hữu hạn và allowlist

Một API cho client gửi mọi chuỗi SQL-like rồi ghép trực tiếp thành truy vấn là rủi ro cả về **chi phí** lẫn **injection**. Thay vào đó nên có **ngôn ngữ truy vấn nhỏ, được kiểm soát và tài liệu hóa**.

Ví dụ API chỉ hỗ trợ:

```text
status        : eq, in
createdAt     : gte, lte
customerId    : eq
totalAmount   : gte, lte
sort          : createdAt, id, totalAmount (theo policy)
limit         : integer trong khoảng đã công bố
cursor        : opaque string
```

Đối với người dùng, danh sách trường/toán tử được phép là **một phần của hợp đồng**. Với nhà cung cấp, đó là ranh giới để ánh xạ query sang truy vấn database an toàn.

### Không nhận “tên cột bất kỳ”

**Không nên:**

```typescript
// VÍ DỤ SAI: không đưa tên cột client tự nhập thẳng vào SQL.
const sql = "SELECT * FROM orders ORDER BY " + request.query.sort;
```

Việc dùng prepared statement cho **giá trị** không tự giải quyết vấn đề **SQL identifier** như tên cột hay chiều sắp xếp. Server cần **allowlist + ánh xạ sang cột/biểu thức đã biết**, ví dụ:

```typescript
const sortColumns = {
  createdAt: "orders.created_at",
  totalAmount: "orders.total_amount",
  id: "orders.id"
} as const;

function sqlSortColumn(field: string): string {
  if (!Object.prototype.hasOwnProperty.call(sortColumns, field)) {
    throw new QueryValidationError("UNSUPPORTED_SORT_FIELD");
  }
  return sortColumns[field as keyof typeof sortColumns];
}
```

Đây là pseudocode; lúc xây SQL thật vẫn phải dùng binding cho **giá trị lọc**, kiểm tra chiều sort chỉ `ASC`/`DESC` đã cho phép và áp dụng tenant filter tin cậy.

### Trả lỗi sớm khi request ngoài hợp đồng

Ví dụ:

```http
GET /v1/orders?sort=rawDatabaseExpression&limit=25 HTTP/1.1
```

Server nên từ chối thay vì “thử chạy” biểu thức từ client. Status như `400 Bad Request` phù hợp nếu tham số không hợp lệ theo contract. Client cần nhận mã lỗi ổn định, ví dụ `UNSUPPORTED_SORT_FIELD`, thay vì phụ thuộc vào câu thông báo tiếng Việt/Anh.

## 5. Giới hạn filter: node, depth, OR, IN và toán tử đắt tiền

Filter thường là nguồn tạo chi phí không lường trước. Không đủ nếu chỉ giới hạn “tối đa 10 điều kiện” theo số dấu `=`, vì cú pháp có thể chứa cấu trúc lồng nhau, nhiều nhánh `OR` hoặc danh sách giá trị lớn.

### 5.1. Cây biểu thức (AST) để phân tích

Một biểu thức dạng:

```text
(status = confirmed OR status = shipped)
AND createdAt >= 2026-01-01T00:00:00Z
AND (totalAmount >= 100000)
```

có thể được chuyển thành cây:

```mermaid
flowchart TB
    A["AND"] --> B["OR"]
    A --> C["createdAt >= date"]
    A --> D["totalAmount >= 100000"]
    B --> E["status = confirmed"]
    B --> F["status = shipped"]
```

Sau khi parse thành AST, server có thể đếm chính xác:

- **Tổng số node**: operator và predicate.
- **Độ sâu**: số tầng expression lồng nhau.
- **Số nhánh OR**: mức fan-out logic.
- **Số phần tử IN**: kích thước của danh sách.
- **Loại toán tử**: so sánh theo index, prefix matching, fuzzy, full-text...
- **Số trường khác nhau** và cách kết hợp, nếu policy quan tâm.

Không nên áp dụng giới hạn trước khi decode và parse rồi tin rằng độ dài chuỗi đã bảo vệ đủ. Một biểu thức ngắn nhưng có toán tử tốn tài nguyên vẫn có thể nguy hiểm.

### 5.2. OR và IN làm kế hoạch biến động

Ví dụ:

```http
GET /v1/orders?status=in:(draft,confirmed,shipped)&limit=25 HTTP/1.1
```

là một hợp đồng query giả định và có thể chuyển về điều kiện theo danh sách nhỏ. Nhưng:

```text
customerId IN (10000 values)
OR notes CONTAINS "..."
OR totalAmount >= 0
```

có thể khiến tập kết quả quá rộng hoặc planner khó tìm kế hoạch tốt.

Giới hạn số phần tử `IN` và nhóm `OR` giúp tránh input cực đoan, nhưng **không thay thế đo chi phí truy vấn thực**. Đôi khi một nhóm OR nhỏ vẫn gây scan lớn vì trường không có index và độ chọn lọc thấp.

### 5.3. Regex, contains và wildcard

Các toán tử tìm kiếm có mức chi phí khác nhau:

| Toán tử giả định | Ví dụ | Nguy cơ |
|---|---|---|
| `eq` trên ID có index | `customerId = cus_17` | Thường thấp nếu dữ liệu/index phù hợp |
| `gte/lte` trên thời gian có index | Khoảng `createdAt` | Phụ thuộc kích thước khoảng và sort |
| `prefix` trên chuỗi | `name STARTS_WITH "Lan"` | Có thể tối ưu tùy collation/index |
| `contains` | `note CONTAINS "sale"` | Có thể cần full scan nếu không có search index |
| `regex` | Regex do client gửi | Có thể gây regex backtracking, scan, ReDoS |
| `fuzzy` | So gần đúng trên văn bản | Có thể cần search engine hoặc thuật toán đắt |
| `geoWithin` | Tìm theo hình đa giác lớn | Chi phí phụ thuộc hình học và index |

Nếu sản phẩm không cần regex tổng quát, **không hỗ trợ** là lựa chọn hợp lý. Nếu cần, phải dùng engine phù hợp, giới hạn độ dài/mẫu, thời gian và không gian tìm kiếm; một regex “hợp lệ” vẫn có thể nguy hiểm với input dài.

## 6. Sort: số khóa, index, giá trị null và total order

Sort không chỉ là thao tác trình bày. Với hàng triệu bản ghi, sort sai trường có thể làm database duyệt/sắp xếp rất nhiều dữ liệu.

### Giới hạn khóa sắp xếp

Ví dụ hợp đồng cho phép:

```http
GET /v1/orders?sort=-createdAt,id&limit=25 HTTP/1.1
```

Trong đó:

- `createdAt DESC` xác định thứ tự chính.
- `id ASC` là **tie-breaker duy nhất** để tạo total order.
- Nếu client bỏ `id`, server có thể **tự bổ sung tie-breaker cố định** theo contract.
- Chỉ cho sort những field được đánh giá chi phí/index và có ý nghĩa đối với consumer.

Không nên âm thầm chấp nhận `sort=-notesText,-customerName,-paymentHistory.totalAmount` trên collection mà chưa đo chi phí.

### Ổn định thứ tự và giới hạn độ sâu

`ORDER BY created_at DESC` một mình không định nghĩa thứ tự giữa các đơn cùng timestamp. Cursor có thể bị trùng/bỏ sót item khi thiếu khóa duy nhất. Thêm `id` bảo đảm thứ tự **xác định trong một snapshot của dữ liệu**, nhưng không tự bảo đảm tập kết quả bất biến khi dữ liệu đổi giữa các trang.

### Null/collation/timezone cũng là contract

Nếu sort theo tên, phải xác định cách so sánh chữ hoa/thường và dấu theo collation. Nếu sort theo số tiền, đơn vị và chuyển đổi currency có thể ảnh hưởng thứ tự. Nếu có `null`, phải quy định null đứng đầu/cuối hoặc không hỗ trợ sort trường nullable. Không để việc đổi database làm thay đổi thứ tự công khai mà không đánh giá tương thích.

## 7. Pagination: giới hạn page size vẫn chưa đủ

Một API có `limit <= 100` vẫn có thể bị quá tải bởi:

```http
GET /v1/orders?limit=100&offset=9000000 HTTP/1.1
```

Dù cuối cùng chỉ trả 100 bản ghi, nhiều cách thực thi OFFSET phải **duyệt hoặc bỏ qua lượng lớn hàng trước đó**. Chi phí thường tăng theo độ sâu offset và cách query/index được triển khai.

### 7.1. Offset pagination

```sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
```

Ưu điểm: dễ hiểu, hỗ trợ UI nhảy trang khi dữ liệu nhỏ, tương đối đơn giản. Nhưng deep offset có thể tốn tài nguyên và dữ liệu mới thêm/xóa giữa các trang làm item trùng hoặc mất trong trải nghiệm duyệt.

Chính sách có thể:

- Chỉ cho offset trong một phạm vi nhỏ, ví dụ `0..1000`.
- Dùng cursor cho duyệt sâu.
- Không cho offset trên những collection có dữ liệu rất lớn.
- Tách trường hợp cần **xuất toàn bộ** sang job bất đồng bộ.

### 7.2. Cursor/keyset pagination

Một request:

```http
GET /v1/orders?status=confirmed&sort=-createdAt,-id&limit=25 HTTP/1.1
```

Server trả:

```json
{
  "items": [
    {"id":"ord_2050","createdAt":"2026-10-20T12:00:00Z"},
    {"id":"ord_2049","createdAt":"2026-10-20T11:00:00Z"}
  ],
  "page": {
    "nextCursor": "opaque-signed-or-encrypted-token",
    "hasMore": true
  }
}
```

Trang tiếp theo:

```http
GET /v1/orders?status=confirmed&sort=-createdAt,-id&limit=25&cursor=opaque-signed-or-encrypted-token HTTP/1.1
```

Với sort cả hai khóa giảm dần, keyset SQL có thể có điều kiện:

```sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'confirmed'
  AND (
    created_at < :last_created_at
    OR (created_at = :last_created_at AND id < :last_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
```

Đây là **ví dụ có hai khóa cùng giảm dần**. Nếu chiều sort khác nhau, predicate keyset phải tương ứng; không sao chép công thức này cho `createdAt DESC, id ASC`.

Cursor nên:

- **Opaque** với client; không giả định token chứa ID đọc được.
- Bị ràng buộc với filter, sort, tenant và quyền nếu cần.
- Có tuổi thọ/phiên bản định dạng hợp lý; từ chối token bị sửa, hết hạn hoặc dùng với filter khác.
- Không nhúng dữ liệu bí mật dạng dễ đọc nếu không có lý do; ký hoặc mã hóa phù hợp mô hình đe dọa.
- Duy trì một giới hạn page size.
- Có phương án xử lý khi dữ liệu đổi giữa các lần đọc.

**Cursor không đồng nghĩa snapshot.** Keyset thường giảm vấn đề deep offset, nhưng record bị xóa, thêm, sửa sort key hoặc quyền thay đổi có thể làm kết quả qua nhiều trang không phản ánh một tập bất biến. Nếu cần báo cáo tại đúng một thời điểm, dùng snapshot/version token hoặc job phù hợp.

## 8. Expand và nested data: fan-out có thể bùng nổ

Truy vấn:

```http
GET /v1/orders?limit=100&expand=items,payments,shipments HTTP/1.1
```

có thể đơn giản với vài đơn, nhưng giả sử mỗi đơn có:

- 5 dòng hàng.
- 3 khoản thanh toán.
- 4 đợt vận chuyển.

Nếu ORM/SQL join trực tiếp **ba quan hệ một-nhiều cùng lúc**, kết quả trung gian có thể tới `5 × 3 × 4 = 60` hàng cho **một đơn**, hoặc `6.000` hàng cho 100 đơn trước khi ghép representation, dù response cuối chỉ có 100 đơn. Đây là ví dụ **cardinality multiplication**, không phải công thức cố định cho mọi query plan.

Nếu dùng N+1, API có thể gọi:

```text
1 query lấy 100 đơn
100 query lấy items
100 query lấy payments
100 query lấy shipments
--------------------------------
301 query nội bộ
```

Cả hai trường hợp đều có thể đắt. Server nên đánh giá **fan-out dự kiến** thay vì chỉ đếm số field `expand`.

### Giới hạn được công bố

Một chính sách minh họa:

- Cho phép `expand=items` và `expand=payments`, nhưng không cho cả `shipments.events` lồng không giới hạn.
- Tối đa hai quan hệ mở rộng; độ sâu tối đa một tầng.
- Mỗi collection lồng nhau cũng có giới hạn hoặc phải phân trang riêng.
- Không mở rộng các field có thể kéo dữ liệu từ service downstream đắt tiền nếu chưa có ngân sách.
- Một số expand có thể bị cấm khi `limit` lớn, ví dụ `expand=items` chỉ cho `limit <= 25`.

**Không nên gộp toàn bộ cây dữ liệu vào một response** chỉ để tránh thêm request nếu cái giá là làm mọi request nặng và khó giới hạn.

### Các phương án triển khai

- Batch-load theo danh sách ID thay vì N+1.
- Truy vấn riêng từng quan hệ và hợp nhất an toàn, có giới hạn số item.
- Dùng field selection hoặc API phụ như `GET /orders/{id}/shipments?limit=...`.
- Tạo read model/materialized view khi nhu cầu truy vấn lặp thường xuyên.
- Tách export/report tổng hợp sang async job.

Mọi lựa chọn phải giữ **authorization theo quan hệ**: có quyền xem order không tự động có quyền xem mọi payment detail.

## 9. Field selection không luôn đồng nghĩa rẻ hơn

API có thể hỗ trợ:

```http
GET /v1/orders?fields=id,status,createdAt&limit=100 HTTP/1.1
```

Projection thường giảm payload nhưng có những bẫy:

- Trường tính toán `totalRefunded` có thể cần gọi dịch vụ thanh toán hoặc aggregate.
- Trường `riskScore` có thể kích hoạt model inference đắt tiền.
- Một nested field `customer.address.history` có thể đi qua nhiều quan hệ.
- Trả ít byte không bảo đảm truy vấn DB ít công hơn.

Do đó **`fields` cũng cần allowlist và chi phí**. Nếu client chọn trường nặng, server có thể yêu cầu một endpoint chuyên dụng, giới hạn page size nhỏ hơn hoặc job async.

### Ví dụ mô hình “weight” cho field

| Field | Chi phí minh họa | Lý do |
|---|---:|---|
| `id` | 1 | Cột khóa có sẵn |
| `status` | 1 | Thuộc tính đơn giản |
| `createdAt` | 1 | Thuộc tính đơn giản |
| `totalAmount` | 2 | Có thể là giá trị lưu sẵn |
| `itemCount` | 5 | Cần aggregate nếu không materialized |
| `paymentSummary` | 15 | Có thể cần truy vấn quan hệ/dịch vụ |

**Điểm chỉ là thước đo tương đối**, không phải chi phí CPU thực hay cam kết độ trễ. Nếu đổi cách lưu trữ, trọng số có thể phải điều chỉnh mà không thay đổi semantics của field.

## 10. Aggregate, count, group-by và export: tách truy vấn tương tác với công việc lớn

Một collection endpoint có thể cung cấp:

```http
GET /v1/orders?status=confirmed&includeTotalCount=true&limit=25 HTTP/1.1
```

Nhưng `totalCount` chính xác có thể cần quét/đếm rất nhiều bản ghi cho filter phức tạp, kể cả khi client chỉ lấy 25 item. Nếu luôn trả `totalCount`, API có thể tạo tải âm thầm ở mọi request.

### Lựa chọn hợp đồng

1. **Không trả totalCount mặc định:** client dựa vào `hasMore`/`nextCursor`.
2. **Chỉ trả count khi yêu cầu và được phép:** có giới hạn query và chi phí cao hơn.
3. **Trả count ước lượng:** phải ghi rõ là approximation, không dùng làm số liệu kế toán.
4. **Trả count từ snapshot/index/materialized view:** chấp nhận độ trễ cập nhật đã công bố.
5. **Tạo job cho báo cáo chính xác trên tập lớn:** có trạng thái, giới hạn và quyền riêng.

Ví dụ:

```json
{
  "items": [{"id":"ord_2048"}],
  "page": {
    "nextCursor": "opaque-token",
    "hasMore": true
  },
  "count": {
    "value": 12500,
    "accuracy": "estimated",
    "asOf": "2026-11-27T00:00:00Z"
  }
}
```

Đây là schema ví dụ; tên `accuracy` và `asOf` do API tự định nghĩa. Không nên lấy `estimated` rồi hiển thị như số kiểm toán chính xác.

### Group-by và high-cardinality aggregation

`GROUP BY tenantId, customerId, skuId, day` có thể tạo số nhóm cực lớn. Nếu API cho group-by tùy ý, giới hạn:

- Danh sách trường group-by.
- Số chiều và số nhóm dự kiến.
- Khoảng thời gian.
- Số phép aggregate phức tạp.
- Kích thước dữ liệu tính toán.
- Quyền với field đang group.

Các báo cáo nặng thường phù hợp với **data warehouse/analytics service hoặc async export** hơn là endpoint GET phục vụ màn hình tương tác p95 thấp.

## 11. Không nên chỉ giới hạn số tham số: cần ngân sách chi phí

Giả sử hai request đều có ba tham số:

```http
GET /v1/orders?customerId=cus_17&sort=-createdAt&limit=25 HTTP/1.1
```

```http
GET /v1/orders?filter=notes_contains_risky_pattern&expand=payments&limit=25 HTTP/1.1
```

Chúng không có cùng chi phí chỉ vì có cùng số dấu `&`. Một cơ chế **query budget** có thể tính điểm dựa trên AST, page size, phép lọc, sort, expand và aggregate.

### Mô hình minh họa

Giả sử:

```text
estimatedCost =
    baseCost
  + filterNodeCost
  + expensiveOperatorCost
  + sortCost
  + expandFanoutCost
  + outputCost
  + aggregateCost
```

Ví dụ với chính sách nội bộ giả định:

| Thành phần | Cách tính điểm minh họa |
|---|---|
| Base | 10 |
| Mỗi predicate thông thường | +5 |
| Một `contains` chưa có search index | +100 hoặc không cho phép |
| Sort không thuộc index được hỗ trợ | +150 hoặc không cho phép |
| Expand `items` | +2 × pageSize |
| Expand `payments` | +5 × pageSize |
| Output | +pageSize |
| Yêu cầu exactCount | +200 hoặc yêu cầu job |
| Trần điểm | 1.000 |

Request `limit=100, expand=payments` sẽ có chi phí ước lượng ít nhất `10 + 500 + 100 = 610`, chưa kể filter/sort. Nếu thêm exactCount + nhiều filter, có thể vượt trần.

**Đây không phải thuật toán chuẩn hóa.** Trọng số cần được điều chỉnh từ đo đạc (query plans, thực tế p95/p99, DB load), và estimate có thể sai do phân bố dữ liệu. Do đó phải kết hợp **giới hạn cứng, giới hạn runtime và kiểm soát tải đồng thời**.

### Hard limits và soft budgets có nhiệm vụ khác nhau

| Loại kiểm soát | Phát hiện | Tác dụng |
|---|---|---|
| Hard limit | `limit > 100`, AST depth > 3, không hỗ trợ regex | Từ chối rẻ và sớm |
| Cost estimate | Tổ hợp sort + expand + count đắt | Từ chối trước khi chạy truy vấn |
| Deadline/timeout | Query thực chạy quá lâu | Bảo vệ khi estimate sai |
| Memory/output cap | Response hoặc hash/aggregate dùng quá nhiều RAM | Ngăn quá tải tiến trình |
| Rate/concurrency quota | Nhiều request nặng cùng lúc | Chống noisy neighbor |
| DB/resource governance | Scan, CPU, I/O vượt ngưỡng | Bảo vệ tầng lưu trữ |
| Circuit breaker/backpressure | Downstream chậm hoặc đang lỗi | Ngăn khuếch đại sự cố |

**Không có một lớp bảo vệ duy nhất đủ an toàn.** Ví dụ điểm ước lượng thấp vẫn có thể bị timeout nếu dữ liệu hoặc index thay đổi.

## 12. Thiết kế parser AST và bộ kiểm tra ngân sách

Quy trình thích hợp:

1. **Parse query theo một grammar rõ ràng**; từ chối cú pháp không biết.
2. **Xác thực danh tính/quyền** và áp bộ lọc tenant do server kiểm soát.
3. **Chuẩn hóa các tham số** theo contract (giá trị mặc định, alias được phép).
4. **Đếm hard limits**: page size, AST nodes/depth, OR, IN, expand, sort.
5. **Ước lượng chi phí** trên AST đã được parse và cấu hình server.
6. **Dùng query builder/parameterized SQL** và giới hạn ở tầng database.
7. **Thực thi với deadline**, ghi metric và trả kết quả có giới hạn.
8. **Trả lỗi có cấu trúc** khi vượt giới hạn và gợi ý cách làm request nhẹ hơn.

### Pseudocode TypeScript

```typescript
type FilterNode =
  | { kind: "and" | "or"; children: FilterNode[] }
  | {
      kind: "predicate";
      field: string;
      operator: "eq" | "in" | "gte" | "lte";
      value: unknown;
    };

type QueryRequest = {
  filter?: FilterNode;
  sort: string[];
  expand: string[];
  limit: number;
  cursor?: string;
  exactCount: boolean;
};

const POLICY = {
  defaultLimit: 25,
  maxLimit: 100,
  maxFilterNodes: 12,
  maxFilterDepth: 3,
  maxOrChildren: 4,
  maxInValues: 50,
  maxSortKeys: 3, // Bao gồm tie-breaker đã chuẩn hóa.
  maxExpand: 2,
  maxCost: 1000
} as const;

function measureFilter(node: FilterNode | undefined) {
  let nodes = 0;
  let maxDepth = 0;
  let expensiveCost = 0;

  function walk(n: FilterNode, depth: number): void {
    nodes++;
    maxDepth = Math.max(maxDepth, depth);

    if (n.kind === "predicate") {
      assertAllowedFieldOperator(n.field, n.operator);
      if (n.operator === "in") {
        assertInListSize(n.value, POLICY.maxInValues);
      }
      expensiveCost += predicateCost(n.field, n.operator);
      return;
    }

    if (n.kind === "or" && n.children.length > POLICY.maxOrChildren) {
      throw queryError("TOO_MANY_OR_BRANCHES");
    }
    for (const child of n.children) walk(child, depth + 1);
  }

  if (node) walk(node, 1);
  return { nodes, maxDepth, expensiveCost };
}

function validateQuery(q: QueryRequest) {
  if (!Number.isInteger(q.limit) || q.limit < 1 ||
      q.limit > POLICY.maxLimit) {
    throw queryError("PAGE_SIZE_EXCEEDED");
  }

  assertAllowedSort(q.sort);
  assertAllowedExpand(q.expand);

  if (q.sort.length > POLICY.maxSortKeys ||
      q.expand.length > POLICY.maxExpand) {
    throw queryError("QUERY_COMPLEXITY_LIMIT_EXCEEDED");
  }

  const m = measureFilter(q.filter);
  if (m.nodes > POLICY.maxFilterNodes ||
      m.maxDepth > POLICY.maxFilterDepth) {
    throw queryError("QUERY_COMPLEXITY_LIMIT_EXCEEDED");
  }

  const cost =
    10 +
    m.expensiveCost +
    q.limit +
    estimatedExpandCost(q.expand, q.limit) +
    estimatedSortCost(q.sort) +
    (q.exactCount ? 200 : 0);

  if (cost > POLICY.maxCost) {
    throw queryError("QUERY_COMPLEXITY_LIMIT_EXCEEDED");
  }

  return { estimatedCost: cost };
}
```

Đoạn code trên là **pseudocode minh họa**, chưa bao gồm định nghĩa helper, parser, giới hạn số byte, kiểm tra tenant, xác thực cursor và thực thi query. Trong triển khai production cần:

- Giới hạn size/độ sâu **ngay khi parse** để tránh client gửi cây cực sâu làm tràn stack trước khi kiểm tra.
- Không tin client gửi AST đã hợp lệ; validate mọi node/field/operator.
- Xử lý cả trường hợp **nhiều query parameter trùng tên** theo policy; không để framework parse khác nhau tạo bypass.
- Không cho client tự gửi `estimatedCost` rồi tin nó.
- Nếu query language hỗ trợ custom expression, chỉ biểu diễn thành AST thuộc allowlist; không thực thi code/SQL từ client.
- Ước lượng chi phí và dữ liệu phát sinh còn phụ thuộc tenant, quyền và thống kê database.

### Xác thực trước hay sau khi tính cost?

Có thể kiểm tra request size/syntax tổng quát trước auth để tránh tốn tài nguyên, nhưng cần cân nhắc lộ thông tin. **Đừng đọc dữ liệu tenant, tiết lộ tên field nhạy cảm hoặc trả chi tiết query plan cho caller chưa được xác thực**. Thứ tự hợp lý tùy mô hình bảo mật, nhưng quyền phải được kiểm tra trước khi trả kết quả hoặc thông tin nhạy cảm.

## 13. Ước lượng chỉ là lớp đầu: timeout và resource budgets thực thi

Ngay cả query đã qua kiểm tra AST và điểm ước lượng vẫn có thể chạy chậm vì:

- Dữ liệu phát triển nhanh hoặc phân phối thay đổi.
- Index thiếu, thống kê lỗi thời, query plan thay đổi.
- Hệ thống đang chịu tải cao.
- Deadlock/lock contention hoặc chờ kết nối.
- Service downstream chậm.
- Một tenant lớn hơn mức điển hình.

Vì vậy cần các ranh giới tại runtime.

### Deadline theo chuỗi xử lý

Giả sử SLO endpoint mong muốn p95 dưới 1 giây (chỉ ví dụ). API có thể chia budget:

```text
Gateway/client deadline:      3.0 s
API request budget:           2.5 s
Database statement timeout:  1.8 s
Serialization/response:       phần còn lại
```

Không nên đặt deadline database dài hơn rất nhiều so với gateway, vì request bên ngoài có thể đã ngắt nhưng query vẫn chạy và tiếp tục tiêu thụ tài nguyên.

Tốt hơn là **truyền deadline/cancellation** xuống các lớp khi được hỗ trợ:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as API service
    participant D as Database
    C->>G: GET /orders?filter=...
    G->>A: Request + deadline
    A->>A: Parse, authorize, estimate cost
    alt Vượt policy
      A-->>G: 422 + QUERY_COMPLEXITY_LIMIT_EXCEEDED
      G-->>C: 422 có hướng sửa query
    else Hợp lệ
      A->>D: Query có statement timeout
      alt Hoàn tất trong budget
        D-->>A: Page có giới hạn
        A-->>G: 200 JSON
        G-->>C: 200 JSON
      else Quá deadline
        A->>D: Hủy query nếu hỗ trợ
        A-->>G: Lỗi timeout/phụ thuộc phù hợp
        G-->>C: Lỗi có cấu trúc
      end
    end
```

**Timeout không thay thế cancellation.** Nếu client ngắt kết nối nhưng DB query không bị hủy, hệ thống vẫn có thể chịu tải. Cần xem khả năng huỷ statement/RPC của từng thư viện và đo lượng công việc “mồ côi” sau disconnect.

### Chặn response quá lớn

Bên cạnh `limit`, có thể cần giới hạn:

- Số byte serialized response.
- Tổng số nested item do expand.
- Kích thước từng trường blob/long text.
- Thời gian serialize.
- Số dòng scan/stream từ database theo policy.
- Bộ nhớ tối đa cho grouping và sort.

Nếu server đã stream một phần response rồi mới phát hiện vượt giới hạn, không phải lúc nào còn có thể đổi HTTP status sạch sẽ. Vì thế cần **dự trù kích thước, streaming có ràng buộc và cơ chế báo lỗi phù hợp**; tránh hứa rằng mọi lỗi trả Problem Details JSON sau khi response đã bắt đầu.

## 14. Rate limiting và giới hạn đồng thời theo chi phí

Trần `limit` xử lý kích thước **một request** nhưng không ngăn hàng nghìn request nhẹ hoặc hàng trăm request nặng chạy đồng thời.

Một kiến trúc hợp lý có nhiều tầng:

1. **Rate limit theo identity/API key/tenant**: ví dụ số request mỗi phút, chia nhóm endpoint.
2. **Weighted quota**: request ước lượng tốn 500 điểm tiêu thụ nhiều budget hơn request 10 điểm.
3. **Concurrency limit**: chỉ cho một số truy vấn nặng chạy cùng lúc theo tenant hoặc service.
4. **Global admission control**: từ chối tạm khi CPU/DB pool quá tải.
5. **Fairness**: tránh một khách hàng chiếm toàn bộ capacity, bảo vệ traffic quan trọng.

### Token bucket có trọng số — ý tưởng

```text
Tenant A budget: 3000 cost units / minute (ví dụ)
Request X estimatedCost: 100 -> tiêu thụ 100 units
Request Y estimatedCost: 850 -> tiêu thụ 850 units
Nếu không đủ budget, từ chối/tạm hoãn theo contract.
```

**Điểm cost là đơn vị quản lý nội bộ**, không phải thanh toán hay mức CPU chính xác. Cần công bố điều gì consumer nên biết (giới hạn, khi nào bị từ chối, retry), nhưng không nhất thiết tiết lộ mọi trọng số có thể bị lợi dụng để chơi hệ thống.

### 429 khác lỗi query quá phức tạp

- **Query bản thân vượt policy:** client phải **đổi truy vấn** (giảm field, limit, expand, OR...); một lỗi `400` hoặc `422` được định nghĩa nhất quán có thể phù hợp.
- **Query hợp lệ nhưng caller đang vượt tốc độ/quota tạm thời:** `429 Too Many Requests` thường phù hợp; có thể kèm `Retry-After`.
- **Server/service tạm quá tải:** `503 Service Unavailable` có thể phù hợp, và `Retry-After` khi biết thời điểm thử lại thích hợp.

Không nên trả `429` cho mọi query vĩnh viễn vượt độ phức tạp, vì client sẽ nghĩ chỉ cần đợi rồi gửi lại nguyên request.

## 15. Thiết kế lỗi để client có thể giảm chi phí truy vấn

Một lỗi tốt có **HTTP status đúng** và **mã máy ổn định**, nhưng không tiết lộ query plan, cấu trúc index, thông tin tenant khác hoặc chi tiết hạ tầng nhạy cảm.

Ví dụ yêu cầu vượt budget:

```http
GET /v1/orders?limit=100&expand=items,payments&includeTotalCount=true HTTP/1.1
Accept: application/problem+json
```

Giả sử cost vượt chính sách, server trả:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req_c42

{
  "type": "https://api.example.test/problems/query-too-complex",
  "title": "Query exceeds the allowed complexity",
  "status": 422,
  "code": "QUERY_COMPLEXITY_LIMIT_EXCEEDED",
  "detail": "Reduce the page size or the number of expanded relationships.",
  "requestId": "req_c42",
  "limits": {
    "maxPageSize": 100,
    "maxExpandRelations": 2
  },
  "suggestions": [
    "Reduce limit",
    "Request related resources separately",
    "Use an asynchronous export job for a large report"
  ]
}
```

`code`, `limits` và `suggestions` là **extension của API ví dụ**; RFC Problem Details không quy định cấu trúc riêng cho query budget. Server có thể cung cấp thêm danh sách vi phạm như `filterDepth` nhưng nên tránh phản hồi quá nhiều thông tin nội bộ.

### Bảng lỗi tham khảo

| Tình huống | HTTP status thường phù hợp | Mã ứng dụng ví dụ |
|---|---|---|
| `limit=-5` hoặc `sort` không hỗ trợ | `400 Bad Request` | `INVALID_QUERY_PARAMETER` |
| Filter syntax không parse được | `400 Bad Request` | `INVALID_FILTER_SYNTAX` |
| Query hợp lệ cú pháp nhưng vượt cost policy | `422 Unprocessable Content` hoặc `400` theo contract | `QUERY_COMPLEXITY_LIMIT_EXCEEDED` |
| Request body quá lớn trên endpoint tìm kiếm POST | `413 Content Too Large` | `REQUEST_TOO_LARGE` |
| Request URI quá dài | `414 URI Too Long` | `QUERY_URI_TOO_LONG` |
| API key/tenant quá hạn rate limit | `429 Too Many Requests` | `RATE_LIMITED` |
| Concurrent query quota bị vượt | `429` nếu gắn quota caller hoặc `503` khi quá tải service, theo contract | `TOO_MANY_ACTIVE_QUERIES` |
| Resource tạm quá tải | `503 Service Unavailable` | `SERVICE_OVERLOADED` |
| Gateway không nhận response downstream đúng hạn | `504 Gateway Timeout` ở gateway | `UPSTREAM_TIMEOUT` nếu gateway có lỗi có cấu trúc |
| User không được truy vấn trường tài nguyên | `403 Forbidden` hoặc `404` theo chính sách che tồn tại | `QUERY_FIELD_NOT_AUTHORIZED` |
| Cursor hết hạn/không khớp filter | `400` hoặc `422` theo contract | `INVALID_CURSOR` |

**`422` không phải quy tắc bắt buộc đối với mọi loại “quá phức tạp”.** Có API chọn `400` vì query bị từ chối theo chính sách input; điều quan trọng là mô tả và giữ nhất quán. Trong ví dụ HTTP `422` với GET, status có thể được API dùng để nói yêu cầu đúng cú pháp nhưng điều kiện truy vấn không được xử lý theo policy; đây là **lựa chọn thiết kế**, không phải HTTP tự đặt nghĩa query complexity.

### Không làm client retry vô hạn

Cần phân biệt:

- `QUERY_COMPLEXITY_LIMIT_EXCEEDED`: **sửa request**, không retry nguyên dạng.
- `RATE_LIMITED` với `429`: **đợi theo `Retry-After`/backoff** rồi thử lại nếu phù hợp.
- `SERVICE_OVERLOADED` với `503`: **retry có giới hạn**, chỉ khi an toàn, ưu tiên jitter.
- `INVALID_CURSOR`: thường cần bắt đầu lại truy vấn/pagination theo policy, không gửi mãi cursor cũ.

Bản dịch `title`/`detail` có thể đổi; logic client dựa vào code/status/header.

## 16. Cách chuyển truy vấn lớn sang công việc bất đồng bộ

Một người dùng muốn xuất 2 triệu đơn hàng trong năm. Không nên tăng `limit=2000000` để biến endpoint list thành job xuất dữ liệu chạy nhiều phút.

Một thiết kế riêng:

```http
POST /v1/order-export-jobs HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: export-tenant-a-2026-req-1

{
  "filter": {
    "createdFrom": "2026-01-01T00:00:00Z",
    "createdTo": "2027-01-01T00:00:00Z"
  },
  "format": "csv"
}
```

Nếu job resource được tạo ngay:

```http
HTTP/1.1 201 Created
Location: /v1/order-export-jobs/job_72
Content-Type: application/json

{
  "id":"job_72",
  "status":"queued",
  "statusUrl":"/v1/order-export-jobs/job_72"
}
```

**`201 Created` ở đây là tạo job resource**, không có nghĩa file export đã xong. Với thiết kế chỉ tiếp nhận để xử lý, `202 Accepted` có thể phù hợp và cần cơ chế theo dõi.

Client GET job để xem `queued → running → completed | failed`; khi hoàn thành có URL tải dữ liệu theo quyền đã xác minh.

### Async không có nghĩa bỏ giới hạn

Job xuất dữ liệu vẫn cần:

- Quota theo tenant và người dùng; hạn mức job đồng thời.
- Giới hạn thời gian, bytes, số bản ghi và dung lượng file.
- Chính sách snapshot, retention và thời hạn link tải.
- Kiểm soát quyền dữ liệu tại lúc tạo và lúc lấy kết quả.
- Tránh lặp job khi POST timeout bằng `Idempotency-Key` hoặc đối soát.
- Cách hủy, tiến độ, retry worker và trạng thái lỗi.
- Đưa công việc nặng vào queue/worker pool riêng để không làm nghẽn API tương tác.

**Chuyển từ synchronous sang asynchronous là thay đổi hợp đồng**, phải công bố tài nguyên job, trạng thái và cách client sử dụng.

## 17. Cache, precomputation và hiệu năng: giảm tải mà không phá semantics

Có nhiều cách làm query rẻ hơn, nhưng mỗi cách có yêu cầu tính đúng riêng.

### Cache theo filter/sort/cursor và scope

Nếu API cache kết quả collection, khóa cache có thể cần bao gồm:

- Tenant và quyền liên quan hoặc partition dữ liệu có thể xem.
- Bộ lọc, sort, limit, cursor đã **chuẩn hóa**.
- Phiên bản schema/representation hoặc field selection.
- Những chiều negotiation như `Accept` nếu response thay đổi theo header.
- Trạng thái nhất quán hoặc snapshot version nếu contract yêu cầu.

**Không dùng một cache key chỉ có đường dẫn `/v1/orders`** để phục vụ mọi tenant/query. Lỗi cache isolation có thể trở thành rò rỉ dữ liệu nghiêm trọng.

### Cache không thay thế cost protection

Một truy vấn hiếm, duy nhất hoặc có filter đổi liên tục có cache hit thấp. Kẻ tấn công có thể thay một tham số để tạo cache miss hàng loạt. Vì vậy admission/cost limits vẫn cần ngay cả khi có CDN hoặc Redis.

### Precomputation và materialized views

Với báo cáo hay dùng (ví dụ tổng đơn theo ngày), server có thể lưu read model đã tổng hợp, trả nhanh hơn `GROUP BY` trên dữ liệu thô. Hợp đồng cần ghi:

- Dữ liệu có thể trễ bao lâu.
- Thời điểm `asOf` hoặc `lastUpdatedAt`.
- Có thể dùng làm chứng từ/kiểm toán chính xác không.
- Hành vi khi nền tảng tổng hợp bị chậm.

Không đổi từ count chính xác sang count ước lượng mà giữ nguyên trường/ý nghĩa nếu consumer đang dựa vào độ chính xác cũ.

## 18. Quan sát chi phí thực và điều chỉnh chính sách

Một chính sách query budget viết ra từ đầu chỉ là **giả thuyết**. Phải dùng dữ liệu vận hành để hiệu chỉnh:

| Chỉ số | Mục đích |
|---|---|
| `request_count` theo route/tenant class | Biết tải và phân phối request |
| Tỷ lệ `QUERY_COMPLEXITY_LIMIT_EXCEEDED` | Biết query nào bị chặn và consumer bị ảnh hưởng |
| Estimated cost vs actual CPU/IO | Hiệu chỉnh trọng số |
| p50/p95/p99 latency theo query class | Phát hiện truy vấn chậm |
| DB rows examined/returned | Phát hiện scan lớn dù output nhỏ |
| Memory/disk spill khi sort/aggregate | Phát hiện kế hoạch đắt |
| Connection pool usage và wait time | Nhận biết saturation |
| Active expensive queries | Kiểm soát concurrency |
| Cache hit/miss theo query shape | Đánh giá cache/precomputation |
| Timeout, cancellation success | Xác nhận deadline bảo vệ thực sự |
| Downstream RPC count/fan-out | Phát hiện N+1 và expand bất thường |
| Queue depth của async jobs | Bảo vệ worker và thời gian chờ |

### Gắn telemetry vào query shape, không vào dữ liệu nhạy cảm

Một event ví dụ:

```json
{
  "route": "GET /v1/orders",
  "tenantClass": "large",
  "queryShape": "status_eq+created_range+created_desc",
  "pageSize": 100,
  "filterNodes": 3,
  "expandCount": 1,
  "estimatedCost": 230,
  "elapsedMs": 145,
  "rowsExamined": 350,
  "rowsReturned": 100,
  "status": 200
}
```

Không nên dùng **giá trị tìm kiếm, email, tên khách hàng, raw filter, raw cursor hoặc ID duy nhất** làm metric label; chúng có thể chứa dữ liệu cá nhân và làm nổ cardinality. Nếu cần debug một truy vấn, log có phân quyền và cơ chế redaction.

### Đo trước khi siết giới hạn

Nếu API đã chạy trong production, thay đổi trần `maxLimit` hoặc cấm field sort có thể phá consumer. Có thể:

1. Đo sử dụng hiện tại của các mẫu truy vấn.
2. Chạy **shadow evaluation**: tính cost nhưng chỉ ghi metric, chưa từ chối.
3. Chọn ngưỡng theo capacity/SLO và phân tích tenant quan trọng.
4. Công bố policy, thời hạn deprecation hoặc thêm endpoint thay thế.
5. Bật enforcement theo rollout có kiểm soát.
6. Theo dõi 4xx, 429, 503, latency và support tickets.
7. Điều chỉnh trọng số/limit mà vẫn giữ hành vi hợp đồng được công bố.

Đây là cách giảm rủi ro khi biến cơ chế bảo vệ thành thay đổi public API.

## 19. Kiểm thử: đúng kết quả, đúng giới hạn, đúng sự cô lập tài nguyên

Các test không chỉ xác minh “truy vấn trả dữ liệu đúng”; còn phải kiểm tra **những request không được thực thi tốn kém**.

### Ma trận contract tests

| Trường hợp | Kỳ vọng |
|---|---|
| Không gửi `limit` | Áp default công bố, ví dụ 25 |
| `limit=0`, âm, không nguyên | Trả lỗi tham số rõ, không coerce thành giá trị bất ngờ |
| `limit=101` khi max=100 | Bị từ chối hoặc được clamp **chỉ nếu hợp đồng công bố clamp** |
| Filter node đúng trần | Được xét tiếp theo policy |
| Filter node vượt trần | Từ chối sớm, không truy cập DB nặng |
| Filter lồng sâu quá policy | Parser/validator từ chối an toàn, không stack overflow |
| OR/IN cực dài | Chặn trước khi tạo kế hoạch |
| Trường/toán tử không cho phép | Trả lỗi ổn định, không SQL injection |
| Sort có field không index/không hỗ trợ | Từ chối hoặc route sang khả năng được hỗ trợ |
| Sort có timestamp trùng | Tie-breaker bảo đảm thứ tự xác định |
| Deep offset | Bị từ chối theo limit hoặc có phương án cursor |
| Cursor bị sửa/hết hạn/khác filter | Từ chối an toàn; không rò dữ liệu tenant |
| Expand vượt depth/count | Từ chối sớm, không N+1 |
| Expand một-nhiều có dữ liệu nhiều | Bảo đảm nested cap hoặc giới hạn fan-out |
| Exact count trên tập lớn | Đúng policy, không giấu chi phí |
| Vượt cost estimate | Lỗi query complexity với status/mã ổn định |
| Query ước lượng thấp nhưng runtime chậm | Timeout/cancellation/resource limits phát huy tác dụng |
| Nhiều tenant đồng thời | Fairness, không để tenant A làm tenant B tê liệt |
| Burst request hợp lệ | 429/backoff theo quota |
| Quá tải hệ thống | 503/backpressure, không retry storm |
| Auth không đủ | Không lộ schema/plan hoặc record tenant khác |
| Client ngắt giữa query | Query/RPC có thể bị hủy theo khả năng hạ tầng |
| Job export quá lớn | Quota và retention/permission được áp dụng |

### Property-based và fuzz testing

Hãy tạo ngẫu nhiên các filter AST hợp lệ/không hợp lệ:

- Độ sâu gần giới hạn, số node gần giới hạn.
- Chuỗi Unicode dài, nested object, empty groups.
- Nhiều tham số lặp/trùng tên.
- Các giá trị `IN` rất lớn, ID bất thường.
- Regex phức tạp nếu endpoint cho phép.
- Cursor bị tamper, đổi tenant, đổi filter, đổi sort.
- Combine expand + sort + exactCount + limit ở nhiều biên.

Kỳ vọng là: **parse không crash, dữ liệu không lộ, request vượt policy bị từ chối trước công việc đắt, request hợp lệ vẫn thực thi trong giới hạn**. Kiểm thử tải và fault injection với DB/downstream chậm để xác minh deadline thực sự cắt tải.

### Test truy vấn tương đương và phân trang

Nếu API hứa cùng filter/sort cho cùng snapshot, các trang nên ghép đúng thứ tự và không trùng ID. Tuy nhiên nếu contract không có snapshot, test phải tách:

- **Tính nhất quán của một response**.
- **Tính ổn định dưới cùng dữ liệu**.
- **Hành vi khi insert/update/delete xảy ra giữa các trang**.

Không áp yêu cầu snapshot tuyệt đối lên keyset đơn giản rồi cho rằng API sai khi dữ liệu thực đã thay đổi.

## 20. Bài tập tình huống

Giả sử API `GET /v1/orders` có chính sách minh họa: `limit` mặc định 25, tối đa 100; filter AST tối đa 12 node và depth tối đa 3; `expand` tối đa 2 quan hệ; chỉ cho sort `createdAt` và `id`; tối đa 1.000 điểm estimated cost; cursor phải giữ nguyên filter/sort/tenant; có rate limit riêng.

**Câu 1.** Client gọi `GET /orders?limit=5000`. Lỗi này thuộc giới hạn page size hay rate limiting? Có nên trả `429` và yêu cầu đợi rồi gọi lại không?

**Câu 2.** Client gọi `limit=25` nhưng `offset=9000000`. Tại sao page nhỏ không bảo đảm chi phí nhỏ? Có thể thay bằng cơ chế nào?

**Câu 3.** Client gửi 2.000 giá trị `IN` trên `customerId`. Body/query đúng cú pháp nhưng vượt giới hạn số phần tử. Server nên xử lý lúc nào?

**Câu 4.** Client yêu cầu sort theo `noteText` không có trong allowlist. Tại sao không ghép giá trị này trực tiếp vào `ORDER BY` rồi chạy thử?

**Câu 5.** Client xin `expand=items,payments,shipments` với `limit=100`. Dù chỉ có 3 tên quan hệ, vì sao có thể rất đắt?

**Câu 6.** GET collection luôn trả `totalCount` chính xác. UI cần 25 item, nhưng database có 20 triệu đơn. Có những phương án thiết kế nào thay thế?

**Câu 7.** Server đã giới hạn max filter depth=3 và cost <= 1000. Vậy có cần runtime timeout/cancellation nữa không?

**Câu 8.** Request hợp lệ bị `429 Too Many Requests` kèm `Retry-After: 20`. Client có nên ngay lập tức chia request thành 20 request nhỏ song song không?

**Câu 9.** Cursor của tenant A được chuyển cho tenant B. Server phải kiểm tra gì ngoài việc token đúng cú pháp?

**Câu 10.** Người dùng yêu cầu xuất 2 triệu đơn hàng thành CSV. Tại sao không tăng `limit` lên 2 triệu? Thiết kế resource nào phù hợp?

**Câu 11.** Một query có 1 field duy nhất nhưng là `contains` trên cột không có index và khớp 90% dữ liệu. Nó có nhất thiết rẻ hơn filter 8 điều kiện chính xác trên ID không?

**Câu 12.** Khi bật chính sách mới, nhiều client cũ dùng `limit=500` bị lỗi. Cách rollout nào giảm breaking change?

**Câu 13.** Hai request dùng cùng GET URI nhưng thuộc hai tenant. Có thể dùng chung cached response nếu chỉ có khóa URL không?

**Câu 14.** Một search API có field `riskScore` đòi gọi ML service 100 lần. Client chỉ chọn một field này với `fields=riskScore`. Vì sao field selection không đủ làm query rẻ?

**Câu 15.** Giới hạn cost estimate cao hơn threshold trong khi hệ thống hiện rất nhàn rỗi. Có nên bỏ qua policy cho request “có vẻ dễ” không?

### Đáp án và giải thích

1. Đây là **vi phạm giới hạn kích thước trang**. Thường trả `400` hoặc `422` có mã như `PAGE_SIZE_EXCEEDED` theo contract. **Không** dùng `429` chỉ để báo request vĩnh viễn không hợp lệ; chờ không giải quyết được.
2. `OFFSET` sâu có thể khiến database phải đọc/bỏ qua lượng lớn dòng. Dùng **cursor/keyset** hoặc giới hạn offset và tách export sang job.
3. **Parse/validate trước khi chạy query**, chặn bằng giới hạn `IN`, trả lỗi rõ; không để DB lập kế hoạch với danh sách cực lớn trước rồi mới timeout.
4. Có nguy cơ **injection và query không được tối ưu**. Chỉ nhận field trong allowlist, ánh xạ nội bộ tới cột được phép, bind giá trị.
5. Có thể xảy ra **fan-out join** (nhiều dòng con nhân lên) hoặc **N+1 RPC/SQL**, tăng nhiều lần chi phí dù parent page chỉ 100.
6. Bỏ count mặc định, dùng `hasMore`/cursor, cung cấp count có điều kiện, ước lượng có nhãn rõ, materialized view hoặc async report.
7. **Có.** Estimate sai khi dữ liệu và tải thay đổi; runtime timeout/cancellation, memory/output cap và concurrency quota là lớp bảo vệ bổ sung.
8. **Không.** Điều đó có thể tạo retry storm/vượt quota hơn. Tôn trọng `Retry-After`, backoff/jitter và giới hạn song song.
9. Kiểm tra tenant, identity/quyền, filter, sort, thời hạn và integrity của cursor; **không để token trở thành cơ chế vượt phân quyền**.
10. Tạo `POST /order-export-jobs` (trả 201 nếu job resource tạo ngay) và `GET /order-export-jobs/{id}` để theo dõi, giới hạn quota/retention/quyền và link tải.
11. **Không.** Loại toán tử, index, độ chọn lọc và thống kê dữ liệu quan trọng hơn số predicate đơn lẻ.
12. Đo usage, shadow cost evaluation, thông báo/deprecation, cung cấp cursor hoặc endpoint thay thế, gradual rollout và contract test với consumer.
13. **Không.** Cache key và chính sách phải cô lập theo tenant/quyền, filter và biến thể. Khóa URL đơn thuần có thể rò rỉ dữ liệu.
14. Vì field tính toán có thể gây **100 lần gọi dịch vụ downstream** hoặc N+1. Cần weighting, batch/caching hay endpoint chuyên biệt, và giới hạn.
15. **Không nên tùy tiện phá hợp đồng.** Có thể thiết kế adaptive admission control **có quy tắc và cơ chế bảo vệ runtime**, nhưng tính nhất quán với consumer và policy công bố phải được giữ.

## 21. Checklist cho API collection có query budget

- [ ] Mỗi tham số `filter`, `sort`, `fields`, `expand`, `limit`, `cursor` có cú pháp và ý nghĩa công bố rõ.
- [ ] Filter chỉ chấp nhận field/operator trong allowlist, không trực tiếp nhận SQL/code tùy ý.
- [ ] Có giới hạn **kích thước request, số node/depth, OR, IN, sort keys và expand depth/fan-out**.
- [ ] `limit` có default và max; `offset` sâu bị giới hạn hoặc thay bằng cursor.
- [ ] Thứ tự phân trang xác định, có tie-breaker; cursor opaque và gắn scope.
- [ ] Các trường có chi phí cao, quan hệ 1:N và exactCount được tính riêng.
- [ ] Hệ thống có **hard limits + estimated cost budget**, không chỉ một trần page size.
- [ ] Query runtime có timeout, cancellation và giới hạn memory/output.
- [ ] Có rate limiting, weighted quota, concurrency limits và bảo vệ noisy neighbor.
- [ ] Chính sách phân biệt lỗi query vĩnh viễn, quota tạm thời và service quá tải.
- [ ] Response lỗi có mã máy ổn định, gợi ý giảm truy vấn, không lộ DB plan/PII.
- [ ] SQL/query builder dùng binding an toàn, field allowlist và tenant filtering ở server.
- [ ] Caching/precomputation giữ nguyên quyền, semantics và độ mới dữ liệu được công bố.
- [ ] Job export/report có quyền, quota, thời hạn và idempotency/cancellation.
- [ ] Có telemetry về estimated-vs-actual cost, DB scanned rows, p95/p99, fan-out và timeout.
- [ ] Thử nghiệm biên, fuzz AST, concurrent load, cursor tamper và downstream failure.
- [ ] Thay đổi policy công khai có đo usage, thông báo và lộ trình tương thích phù hợp.

**Kết luận:** Một API collection tốt không chỉ trả đúng kết quả mà còn **giữ chi phí mỗi truy vấn và tổng tải trong giới hạn có thể dự đoán**. Hãy thiết kế một ngôn ngữ truy vấn hữu hạn, giới hạn filter/sort/expand/aggregation/pagination, kiểm tra sớm bằng AST và cost budget; sau đó vẫn bảo vệ bằng deadline, resource cap, quota và quan sát vận hành. Những truy vấn thực sự lớn nên chuyển sang job/report chuyên biệt. Khi các giới hạn này được công bố như **một phần của hợp đồng API**, consumer có thể tự tối ưu yêu cầu, còn server bảo vệ hiệu năng, bảo mật, tính công bằng và độ tin cậy cho toàn bộ hệ thống tích hợp.
