# Phân trang bằng cursor và yêu cầu có khóa sắp xếp ổn định

> **Chương:** Thiết kế truy vấn, tập hợp và phân trang  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Giả sử một API trả danh sách vận đơn theo thời điểm tạo mới nhất. Hệ thống đối tác đã đọc trang đầu và muốn đọc tiếp. Trong lúc đó, một vận đơn mới xuất hiện, một vận đơn cũ bị hủy, hoặc hai vận đơn có cùng `createdAt`. Nếu API chỉ trả “20 bản ghi tiếp theo” mà không định nghĩa **thứ tự ổn định và vị trí bắt đầu**, consumer có thể gặp bản ghi lặp, bỏ sót bản ghi hoặc nhận kết quả khác nhau qua mỗi lần gọi.

**Cursor pagination** là chiến lược phân trang trong đó client gửi một **dấu mốc tiếp tục** (cursor) do server cung cấp để lấy phần tiếp theo của tập kết quả. Tuy nhiên, cursor không phải phép màu: để một dấu mốc có ý nghĩa, provider phải có **quy tắc sắp xếp xác định**, khóa phân biệt bản ghi trùng giá trị sắp xếp, điều kiện lọc nhất quán, phạm vi quyền và chính sách khi dữ liệu thay đổi.

Trong học phần `INTEGRATION_API_FUNDAMENTALS`, API là **hợp đồng giao tiếp giữa các hệ thống**. Bài này kết nối ngữ nghĩa truy vấn tập hợp với request–response, JSON, HTTP status, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Trọng tâm không chỉ là cú pháp `cursor` trong URL mà là **những cam kết để consumer duyệt tập kết quả đúng và an toàn**.

Sau bài này, bạn có thể:

1. Phân biệt **offset pagination**, **cursor pagination** và **keyset/seek pagination**, bao gồm ưu điểm và giới hạn từng cách.
2. Giải thích vì sao khóa sắp xếp phải tạo ra một **thứ tự xác định**, thường cần thêm khóa phân xử khi các giá trị chính bị trùng.
3. Thiết kế truy vấn `ORDER BY` và điều kiện seek đồng nhất cho chiều tăng/giảm.
4. Định nghĩa hợp đồng HTTP/JSON cho `limit`, `nextCursor`, bộ lọc, sort, end-of-list và thông tin trang.
5. Thiết kế cursor opaque có giới hạn phạm vi, thời hạn, phiên bản và chống sửa đổi trái phép.
6. Phân biệt **trang liên tiếp trên dữ liệu đang biến đổi** với **snapshot nhất quán**; đánh giá duplicate/missing khi có insert, delete và update.
7. Viết kiểm thử, theo dõi hiệu năng và phương án tương thích khi schema, index hoặc quy tắc sort thay đổi.

## 1. Phân trang là một phần của hợp đồng dữ liệu

Một API liệt kê tài nguyên có thể cung cấp:

```http
GET /v1/shipments?limit=3 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Vấn đề: “trả 3 vận đơn” chưa cho biết **3 vận đơn nào**. Nếu cơ sở dữ liệu đổi thứ tự vật lý hoặc execution plan, kết quả có thể thay đổi ngay cả khi dữ liệu không đổi. API cần định nghĩa:

- **Tập ứng viên:** vận đơn của tenant nào, thuộc trạng thái nào, có quyền nhìn thấy bản ghi nào?
- **Thứ tự:** theo `createdAt` tăng/giảm, theo ID hay theo tiêu chí khác?
- **Quy tắc phân xử:** khi hai bản ghi cùng thời điểm, bản ghi nào đứng trước?
- **Kích thước trang:** default, giá trị tối đa, hành vi khi `limit=0` hoặc sai kiểu.
- **Điểm tiếp tục:** client lấy cursor từ đâu, được dùng cho truy vấn nào, khi nào hết hạn?
- **Mức nhất quán:** việc thêm/xóa/cập nhật trong lúc phân trang ảnh hưởng kết quả ra sao?

Đó đều là những điều khoản mà hệ thống tích hợp cần biết. Một API trả trang 200 OK nhưng đổi thứ tự ngầm có thể gây lỗi nghiệp vụ dù **không hề có HTTP 4xx/5xx**.

### 1.1. Danh sách không đồng nghĩa một ảnh chụp dữ liệu

Nếu người dùng mở danh sách vận đơn lúc 10:00, trang đầu có thể được đọc tại 10:00:01 và trang thứ hai tại 10:00:05. Dữ liệu có thể thay đổi giữa hai mốc. Cần chọn rõ một trong hai kỳ vọng:

1. **Live pagination:** mỗi trang đọc trạng thái hiện tại, theo một thứ tự xác định; kết quả có thể phản ánh thay đổi.
2. **Snapshot pagination:** các trang cùng gắn với một phiên bản/ảnh chụp nhất quán của tập dữ liệu, trong phạm vi và thời hạn được công bố.

Chỉ đặt tên tham số `cursor` **không tự biến truy vấn live thành snapshot**.

## 2. Vì sao offset/limit có thể gây lặp hoặc bỏ sót?

Offset pagination thường có dạng:

```http
GET /v1/shipments?limit=3&offset=0
GET /v1/shipments?limit=3&offset=3
```

Tại thời điểm T1, tập vận đơn theo thứ tự mới → cũ:

| Vị trí | ID | `createdAt` |
| ---: | --- | --- |
| 0 | `shp_F` | `2026-11-27T10:06:00Z` |
| 1 | `shp_E` | `2026-11-27T10:05:00Z` |
| 2 | `shp_D` | `2026-11-27T10:04:00Z` |
| 3 | `shp_C` | `2026-11-27T10:03:00Z` |
| 4 | `shp_B` | `2026-11-27T10:02:00Z` |
| 5 | `shp_A` | `2026-11-27T10:01:00Z` |

Client đọc trang đầu: `F, E, D`. Sau đó một vận đơn mới `G` được chèn lên đầu. Tại T2, vị trí trở thành `G, F, E, D, C, B, A`. Client gọi `offset=3` và nhận `D, C, B`: **D bị lặp**.

Nếu một bản ghi trước vị trí đang đọc bị xóa, các bản ghi phía sau dồn lên; client tăng offset cố định có thể **bỏ sót** bản ghi.

### 2.1. Offset còn có thể gây chi phí khi trang sâu

Với nhiều cơ sở dữ liệu, truy vấn `LIMIT 20 OFFSET 100000` phải đi qua hoặc xử lý một lượng lớn dòng trước khi chọn 20 dòng cần trả. Chi phí cụ thể tùy query plan/index/DB, nhưng **offset lớn thường khó mở rộng hơn** truy vấn seek có index phù hợp.

Offset vẫn có thể hợp lý cho:
- Tập dữ liệu nhỏ, ít thay đổi;
- Giao diện cần nhảy thẳng tới “trang 17”;
- Báo cáo có snapshot ổn định hoặc dữ liệu không cập nhật thường xuyên;
- Tình huống ưu tiên đơn giản và chấp nhận đánh đổi hiệu năng/độ ổn định.

Không nên gọi offset “sai” trong mọi trường hợp; cần chọn theo mục đích, tải và yêu cầu tính nhất quán.

### 2.2. Cursor giải quyết điều gì, và chưa giải quyết điều gì?

Thay vì nói “bỏ qua 3 dòng đầu tiên”, keyset pagination nói “lấy các dòng **đứng sau khóa sắp xếp của dòng cuối đã đọc**”. Do đó, một bản ghi mới được chèn **trước dấu mốc** thường không làm dịch vị trí đọc tiếp.

Nhưng nếu bản ghi cũ bị **đổi giá trị dùng để sort**, một bản ghi có thể nhảy qua ranh giới cursor. Nếu bộ lọc đổi hoặc bản ghi bị xóa, tập kết quả có thể thay đổi. **Keyset giảm một lớp bất ổn do dịch offset, không đảm bảo snapshot hay exactly-once trong mọi trường hợp.**

## 3. Cursor pagination và keyset pagination liên quan thế nào?

Hai thuật ngữ thường đi cùng nhưng không hoàn toàn đồng nghĩa:

- **Cursor pagination:** hợp đồng API cấp một token/dấu mốc để đọc trang tiếp theo, chẳng hạn `nextCursor`.
- **Keyset/seek pagination:** cách truy vấn DB bằng **giá trị khóa của bản ghi cuối trang trước**, ví dụ `created_at < t OR (created_at = t AND shipment_id < id)`.
- **Cursor có trạng thái ở server:** token có thể là khóa tra một snapshot/query session được lưu phía server, thay vì tự chứa giá trị keyset.
- **Cursor opaque:** consumer coi token như chuỗi không có ý nghĩa, không tự parse hoặc sửa.

Một API có thể dùng cursor opaque ở bên ngoài và keyset ở bên trong. Nhưng cũng có API dùng token trỏ tới snapshot server-side hoặc continuation token do search engine cấp. Điều quan trọng là **consumer được bảo đảm hành vi nào**, không bắt buộc biết thuật toán nội bộ.

### 3.1. Ba trách nhiệm của cursor

1. **Chỉ vị trí tiếp tục** trong tập đã sắp xếp.
2. **Ràng buộc ngữ cảnh truy vấn** nếu cần: sort, filter, phạm vi tenant và phiên bản chính sách.
3. **Giới hạn tính hợp lệ**: format, thời hạn, bảo vệ integrity, cách xử lý dữ liệu thay đổi.

Cursor **không** chứng minh quyền truy cập và **không** có tác dụng thay thế ID của từng tài nguyên. Một cursor thường chỉ có nghĩa với một truy vấn danh sách cụ thể.

## 4. Điều kiện tiên quyết: thứ tự xác định và khóa phân xử duy nhất

Giả sử chỉ sắp:

```sql
ORDER BY created_at DESC
```

Hai vận đơn cùng `created_at` thì thứ tự giữa chúng **chưa được quyết định**. Cơ sở dữ liệu có thể trả hai bản ghi theo thứ tự khác nhau giữa các lần chạy. Nếu trang kết thúc giữa nhóm trùng thời gian, việc dùng riêng timestamp làm cursor sẽ gây thiếu hoặc lặp.

Ví dụ:

| ID | `createdAt` |
| --- | --- |
| `shp_C` | `2026-11-27T10:00:00Z` |
| `shp_B` | `2026-11-27T10:00:00Z` |
| `shp_A` | `2026-11-27T10:00:00Z` |
| `shp_9` | `2026-11-27T09:59:00Z` |

Nếu trang đầu trả `C, B` rồi truy vấn tiếp bằng `createdAt < 10:00:00`, **A bị bỏ sót**, dù A chưa từng được trả.

### 4.1. Thêm một trường duy nhất làm tie-breaker

Chốt thứ tự:

```sql
ORDER BY created_at DESC, shipment_id DESC
```

Khi `created_at` bằng nhau, `shipment_id` phân biệt tất cả dòng trong phạm vi truy vấn. Cursor của bản ghi cuối trang đầu chứa cặp:

```text
lastCreatedAt = 2026-11-27T10:00:00Z
lastShipmentId = shp_B
```

Trang sau tiếp tục với các dòng có cặp khóa **nhỏ hơn** cặp đó theo thứ tự DESC. Nhờ vậy `shp_A` không bị bỏ sót chỉ vì trùng thời điểm.

**Tiêu chí quan trọng:** tổ hợp các trường trong `ORDER BY` phải tạo **thứ tự toàn phần xác định** đối với tập kết quả. Trường tie-breaker không nhất thiết phải là ID công khai nếu nội bộ có khóa duy nhất ổn định, nhưng việc dùng khóa nào và quy tắc so sánh phải được bảo đảm qua mọi lần đọc liên quan.

### 4.2. Khóa sắp xếp nên ổn định trong vòng duyệt

Các trường như `createdAt` và `shipmentId` thường ít thay đổi. Các trường như `status`, `priority` hoặc `updatedAt` có thể thay đổi sau mỗi thao tác. Nếu dùng `updatedAt DESC`, một bản ghi có thể chuyển từ sau cursor lên trước cursor khi nó được cập nhật; consumer sẽ không nhìn thấy nó trong phần chưa duyệt. Ngược lại, bản ghi có thể chuyển từ trước cursor về sau cursor và xuất hiện lại.

Vì vậy:
- Chọn **sort key bất biến** hoặc ít biến động khi yêu cầu duyệt một lần theo lịch sử tạo.
- Nếu nghiệp vụ phải sort theo trường thay đổi (độ ưu tiên, cập nhật gần nhất, giá), tài liệu hóa việc kết quả **có thể thay đổi giữa các trang** hoặc cung cấp snapshot.
- Không tự tuyên bố “không lặp/không thiếu” nếu sort key hoặc tập dữ liệu còn biến động.

### 4.3. Tính duy nhất theo tenant và collation

Một `shipmentId` có thể duy nhất toàn hệ thống hoặc chỉ duy nhất trong tenant. Nếu truy vấn luôn giới hạn tenant đúng cách, một cặp `createdAt + shipmentId` duy nhất trong tenant là đủ về mặt phân biệt dòng. Nhưng nếu truy vấn đa tenant, cần đưa thêm khóa tạo thứ tự duy nhất và bảo đảm quyền tương ứng.

Với ID dạng chuỗi, thứ tự so sánh phụ thuộc **collation** của DB. Quy tắc chữ hoa/thường, dấu, Unicode hoặc thay đổi collation sau migration có thể làm thay đổi thứ tự. Không suy ra ID opaque sinh ngẫu nhiên có ý nghĩa thời gian; nó chỉ dùng làm tie-breaker trừ khi hợp đồng chủ động quy định đặc tính khác.

## 5. Cơ chế keyset truy vấn trang tiếp theo theo chiều giảm

Giả sử query chỉ lấy vận đơn một tenant, sắp theo:

```sql
ORDER BY created_at DESC, shipment_id DESC
```

Với cursor chứa `last_created_at = T` và `last_shipment_id = I`, điều kiện cho **trang sau** là:

```sql
WHERE (
    created_at < :last_created_at
    OR (
      created_at = :last_created_at
      AND shipment_id < :last_shipment_id
    )
)
```

Lý do: vì thứ tự giảm dần, những bản ghi **đứng sau** dấu mốc có timestamp **nhỏ hơn T**, hoặc cùng timestamp nhưng ID **nhỏ hơn I**.

### 5.1. Truy vấn minh họa có đầy đủ phạm vi và filter

```sql
-- SQL khái niệm, cần điều chỉnh cú pháp/kiểu/collation cho DB đang dùng.
SELECT shipment_id, created_at, status, order_id
FROM shipments
WHERE tenant_id = :authenticated_tenant
  AND status IN ('CREATED', 'IN_TRANSIT')
  AND (
       created_at < :last_created_at
       OR (
           created_at = :last_created_at
           AND shipment_id < :last_shipment_id
       )
  )
ORDER BY created_at DESC, shipment_id DESC
LIMIT :limit_plus_one;
```

Những điều cần chú ý:

- `tenant_id` lấy từ **ngữ cảnh xác thực có thẩm quyền**, không chỉ tin vào cursor hoặc query param do client gửi.
- Bộ lọc `status IN (...)` phải nhất quán với yêu cầu ban đầu; nếu filter đổi, cursor cũ thường không được dùng lại.
- `ORDER BY` và điều kiện seek phải dùng **cùng giá trị/kiểu/collation**.
- `LIMIT :limit_plus_one` lấy thêm một dòng để xác định có khả năng còn trang sau.
- Các tham số SQL phải **bind** đúng kiểu để tránh SQL injection; không nối chuỗi token thành câu SQL.
- Truy vấn của trang đầu **không có điều kiện last key**, vì chưa có dấu mốc.

Một số DB cho phép so sánh tuple dạng `(created_at, shipment_id) < (:t, :id)` đối với cùng hướng DESC và các giá trị không null, nhưng khả năng/tính tương đương cần được xác nhận theo DB, kiểu và collation. Dạng mở rộng bằng OR dễ minh họa quy tắc và xử lý khác nhau nếu cần.

### 5.2. Ví dụ duyệt qua nhóm có cùng timestamp

Giả sử tất cả bản ghi sau đều thuộc cùng tenant và cùng filter:

| Vị trí theo `createdAt DESC, shipmentId DESC` | `shipmentId` | `createdAt` |
| ---: | --- | --- |
| 1 | `shp_D` | `2026-11-27T10:05:00Z` |
| 2 | `shp_C` | `2026-11-27T10:00:00Z` |
| 3 | `shp_B` | `2026-11-27T10:00:00Z` |
| 4 | `shp_A` | `2026-11-27T10:00:00Z` |
| 5 | `shp_9` | `2026-11-27T09:59:00Z` |

Với `limit=2`:
- Trang 1: `shp_D, shp_C`, cursor đặt theo khóa của `shp_C`.
- Trang 2: `shp_B, shp_A`, cursor đặt theo khóa của `shp_A`.
- Trang 3: `shp_9`, không có cursor tiếp nếu đã hết dữ liệu.

Nếu bỏ tie-breaker ID, trang 2 có thể không lấy đủ B/A.

### 5.3. Dấu mốc là **dòng cuối trả về**, không phải dòng thăm dò

Khi query lấy `limit + 1` dòng, dòng thứ `limit+1` chỉ để biết còn dữ liệu. **Không** dùng dòng thăm dò làm cursor nếu chưa trả nó cho consumer; nếu dùng, bản ghi đó sẽ bị bỏ qua ở trang sau.

Quy trình:
1. Đọc tối đa `limit + 1` dòng.
2. Nếu số dòng vượt `limit`, `hasNextPage = true`.
3. Chỉ trả `limit` dòng đầu.
4. Cursor cho trang sau được tạo từ **dòng thứ `limit` đã trả**.
5. Nếu không có dòng vượt giới hạn, trả `nextCursor = null` hoặc bỏ trường theo contract.

Tính `hasNextPage` phản ánh kết quả tại thời điểm truy vấn; với dữ liệu live, **nó không phải dự báo chắc chắn** về những bản ghi sẽ tồn tại ở tương lai.

## 6. Hướng tăng và thứ tự hỗn hợp cần điều kiện seek khác

### 6.1. Hai khóa đều tăng

Với:

```sql
ORDER BY created_at ASC, shipment_id ASC
```

trang tiếp theo dùng:

```sql
WHERE (
      created_at > :last_created_at
      OR (
          created_at = :last_created_at
          AND shipment_id > :last_shipment_id
      )
)
```

Không lấy điều kiện của DESC rồi dùng cho ASC. Nếu sai dấu so sánh, API sẽ quay ngược hoặc bỏ qua các bản ghi.

### 6.2. Sort hỗn hợp

Giả sử sắp `priority DESC, shipment_id ASC`. Sau cặp dấu mốc `P, I`, các dòng tiếp theo là:
- `priority < P`, hoặc
- `priority = P` và `shipment_id > I`.

```sql
WHERE priority < :last_priority
   OR (
      priority = :last_priority
      AND shipment_id > :last_shipment_id
   )
ORDER BY priority DESC, shipment_id ASC
```

Đó là **so sánh từ trái sang phải theo chính thứ tự đã công bố**. Không thể luôn dùng một phép so sánh tuple `<` cho mọi danh sách khi có cả ASC và DESC hoặc logic NULL phức tạp.

### 6.3. NULL cần quy tắc sắp xếp riêng

Nếu trường sort có thể null, phải định nghĩa `NULLS FIRST` hay `NULLS LAST`, hoặc chuẩn hóa giá trị bằng một biểu thức có thứ tự được công bố. Các DB có default NULL ordering khác nhau. Phép `=`, `<` hay `>` trên SQL NULL không có cùng ngữ nghĩa với so sánh giá trị thường, do đó truy vấn seek cần thêm điều kiện phù hợp.

Một cách giảm phức tạp là **chọn khóa sắp xếp không null, ổn định, có index** cho những endpoint cần cursor. Nếu buộc sort theo thuộc tính tùy chọn, phải thử các ranh giới null/không null và đảm bảo DB query cho ra đúng thứ tự.

## 7. Thiết kế HTTP contract với nextCursor

Một endpoint minh họa:

```http
GET /v1/shipments?limit=2&sort=createdAt:desc&status=CREATED HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
X-Request-Id: req_512

{
  "items": [
    {
      "shipmentId": "shp_D",
      "createdAt": "2026-11-27T10:05:00Z",
      "status": "CREATED"
    },
    {
      "shipmentId": "shp_C",
      "createdAt": "2026-11-27T10:00:00Z",
      "status": "CREATED"
    }
  ],
  "pageInfo": {
    "limit": 2,
    "sort": "createdAt:desc,shipmentId:desc",
    "nextCursor": "eyJ2IjoxLCJhbmNob3IiOiIuLi4ifQ.sig",
    "hasNextPage": true
  }
}
```

Các giá trị và token trong ví dụ là **giả định**; token `eyJ...sig` chỉ minh họa một chuỗi opaque, không phải token hợp lệ có thể giải mã/xác thực.

Để đọc tiếp, client gửi lại cursor cùng truy vấn đã được ràng buộc:

```http
GET /v1/shipments?limit=2&sort=createdAt:desc&status=CREATED&cursor=eyJ2IjoxLCJhbmNob3IiOiIuLi4ifQ.sig HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

**Quy tắc quan trọng:** client **không tự dựng cursor** từ `createdAt` hoặc `shipmentId`, không tự tăng số trang và không giải mã token để chọn chặng tiếp theo; chỉ gửi lại giá trị server cung cấp theo hợp đồng. Giá trị cursor thực cần URL-encode đúng khi đặt vào query.

### 7.1. Trường nào nên có trong pageInfo?

| Trường | Ý nghĩa theo hợp đồng minh họa | Lưu ý |
| --- | --- | --- |
| `limit` | Số bản ghi tối đa của mỗi trang theo yêu cầu hoặc giá trị hiệu lực. | Không nhất thiết bằng số phần tử thực trả ở trang cuối. |
| `nextCursor` | Token dùng lấy trang sau, `null` nếu đã hết ở thời điểm đọc. | Không dùng chuỗi rỗng thay cho null nếu không công bố. |
| `hasNextPage` | Có phát hiện phần tử tiếp theo trong kết quả hiện tại không. | Có thể suy ra từ nextCursor, không bắt buộc trả cả hai. |
| `sort` | Thứ tự thực sự áp dụng, gồm tie-breaker. | Không để mặc định ẩn khiến client hiểu sai. |
| `snapshotId` hoặc `asOf` | Phiên bản/ranh giới dữ liệu nếu API có hỗ trợ snapshot. | Không có nghĩa snapshot nếu backend chỉ truy vấn live. |
| `totalCount` | Tổng phần tử theo phạm vi và thời điểm xác định, nếu được hỗ trợ. | Có thể tốn chi phí và thay đổi theo thời gian. |

Không có schema HTTP chung bắt buộc mọi API dùng tên `pageInfo` hay `nextCursor`. Đây là **thiết kế ứng dụng** cần tài liệu hóa để SDK và consumer hiểu thống nhất.

### 7.2. Trang cuối và danh sách trống

Ví dụ trang cuối:

```json
{
  "items": [
    {
      "shipmentId": "shp_9",
      "createdAt": "2026-11-27T09:59:00Z"
    }
  ],
  "pageInfo": {
    "limit": 2,
    "nextCursor": null,
    "hasNextPage": false
  }
}
```

Nếu query không có bản ghi phù hợp ngay từ trang đầu, có thể trả `items: []` và `nextCursor: null`. Trả HTTP `200 OK` là cách thông thường cho **truy vấn danh sách thành công**; không bắt buộc trả `404` chỉ vì danh sách không có phần tử. Không nên dùng `206 Partial Content` chỉ vì kết quả phân trang là một phần của collection; `206` có ý nghĩa riêng trong HTTP range requests.

### 7.3. Có cần Link header?

Một API có thể cung cấp URI trang tiếp theo bằng header `Link` với `rel="next"`, đồng thời hoặc thay cho `pageInfo.nextCursor`, nếu đã định nghĩa. Hữu ích khi client muốn theo **liên kết đầy đủ** mà không tự ghép query param; nhưng phải bảo đảm liên kết bao gồm các filter/sort hợp lệ và không rò rỉ token nhạy cảm qua log hoặc chia sẻ. Tên, quy tắc encoding và khả năng cache cần được thống nhất.

## 8. Cursor nên opaque: client không phụ thuộc cấu trúc token

Một cursor có thể chứa hoặc tham chiếu tới:

```json
{
  "version": 1,
  "sort": [
    ["createdAt", "desc"],
    ["shipmentId", "desc"]
  ],
  "lastCreatedAt": "2026-11-27T10:00:00Z",
  "lastShipmentId": "shp_C",
  "filterFingerprint": "hash-of-normalized-filters",
  "scope": "tenant-bound",
  "issuedAt": "2026-11-27T10:05:10Z",
  "expiresAt": "2026-11-27T10:35:10Z"
}
```

Đây chỉ là **biểu diễn khái niệm của dữ liệu bên trong**, không phải format public mà consumer được phép tự tạo. API có thể dùng mã hóa/xác thực token, ký integrity, hoặc lưu trạng thái cursor phía server. Bản thân client chỉ thấy một chuỗi opaque, ví dụ `cur_...`.

### 8.1. Vì sao cần chống sửa đổi token?

Nếu token chứa tuple khóa sắp xếp hoặc scope, kẻ gọi có thể thử sửa nội dung để:
- Nhảy tới dữ liệu ngoài phạm vi filter/tenant;
- Vượt giới hạn phân trang;
- Truy vấn một vị trí bất kỳ mà API không cho phép;
- Khai thác lỗi parser hoặc tăng tải DB.

Với token tự chứa, có thể dùng **chữ ký hoặc MAC** (ví dụ HMAC với khóa bí mật phía server) để phát hiện sửa đổi. Với token có trạng thái, lưu mapping trong kho tin cậy và dùng khóa ngẫu nhiên khó đoán. Cần giới hạn chiều dài, định dạng và xác thực trước khi xử lý truy vấn tốn kém.

**Base64URL chỉ là encoding, không phải mã hóa bảo mật.** Nếu cursor chứa thông tin nhạy cảm (PII, ID nội bộ cần giấu, filter riêng tư), không chỉ dựa vào base64; cân nhắc mã hóa được xác thực, token tham chiếu server-side hoặc thiết kế payload tối thiểu.

### 8.2. Cursor không phải bearer token phân quyền

Biết cursor không đồng nghĩa được quyền đọc bản ghi. Ở **mỗi lần GET**, server vẫn phải xác thực user/ứng dụng, xác định tenant và áp kiểm tra quyền cho collection. Token có thể gắn với scope của người gọi để phát hiện dùng sai, nhưng **quyền thực tế vẫn do cơ chế authorization hiện tại quyết định**.

### 8.3. Phiên bản và hết hạn

Một cursor có thể có:
- **Version format** để server giải mã token cũ khi cấu trúc thay đổi;
- **Expiry** để giới hạn thời gian snapshot hoặc trạng thái tra cứu;
- **Filter/sort fingerprint** để từ chối dùng sai truy vấn;
- **Policy/index version** nếu backend cần bảo đảm cách đánh giá sort/filter;
- **Key ID** hoặc cơ chế rotation an toàn nếu có MAC/chữ ký.

Mỗi hệ thống cần công bố rõ TTL/hiệu lực theo nghiệp vụ. Không nhất thiết mọi cursor đều hết hạn sau 30 phút; đây là **lựa chọn thiết kế**, không phải quy tắc HTTP.

## 9. Cursor phải ràng buộc filter, sort và phạm vi quyền

Giả sử người dùng lấy trang đầu:

```text
GET /v1/shipments?status=CREATED&sort=createdAt:desc&limit=20
```

Sau đó gửi cursor nhưng đổi bộ lọc:

```text
GET /v1/shipments?status=CANCELLED&sort=createdAt:desc&limit=20&cursor=cur_...
```

Cursor trước chỉ vị trí trong tập `CREATED`, không phải tập `CANCELLED`. Nếu server áp token vào tập mới mà không kiểm tra, kết quả có thể vô nghĩa hoặc làm hỏng việc duyệt.

**Chính sách khuyến nghị:** từ chối cursor khi filter/sort/scope không khớp phiên truy vấn mà token đại diện. Với `limit`, có hai lựa chọn:
- Cố định hoặc ràng buộc `limit` trong cursor, thay đổi là lỗi;
- Cho phép thay `limit` trong khoảng hợp lệ nếu cursor chỉ đánh dấu vị trí và hợp đồng cho phép.

Cả hai có thể hợp lý. Cần quy định rõ để consumer không dựa vào hành vi ngẫu nhiên.

### 9.1. Chuẩn hóa bộ lọc trước khi tạo fingerprint

Hai truy vấn có thể tương đương về nghĩa:

```text
status=CREATED&region=VN
region=VN&status=CREATED
```

Nếu server ràng buộc cursor vào **chuỗi query gốc** thì có thể coi chúng khác nhau dù cùng filter. Một hệ thống có thể chuẩn hóa cấu trúc filter thành dạng canonical rồi tạo fingerprint, sau đó so sánh theo **giá trị có nghĩa**. Cần xem xét:
- Thứ tự các tham số không có ý nghĩa thứ tự;
- Mảng nhiều giá trị có thứ tự hay không;
- Giá trị default đã được chốt;
- Quy tắc timezone, chữ hoa/thường, Unicode và URL decoding;
- Cấu hình quyền/tenant được thêm bởi backend.

Nếu API không định nghĩa chuẩn hóa, nên yêu cầu client **giữ nguyên filter/sort/page size theo đúng URL truy vấn gốc**.

### 9.2. Không chấp nhận tenant từ cursor làm nguồn có thẩm quyền

Dù cursor có trường `tenantId`, server phải xác thực caller và so với scope được cấp. Nếu quyền user bị thu hồi giữa hai trang, token cũ **không được tiếp tục cấp quyền**. Nếu token được chia sẻ sang tài khoản khác, API cần từ chối hoặc chỉ cho phép trong phạm vi đã được thiết kế an toàn.

## 10. Dữ liệu thay đổi trong lúc duyệt: hiểu chính xác các rủi ro

Cursor với khóa sort ổn định giúp giữ dấu mốc có nghĩa, nhưng dữ liệu không nhất thiết đứng yên.

### 10.1. Insert mới nằm trước cursor

Tại T1, client đã đọc trang đầu với thứ tự DESC:

```text
shp_F (10:06)
shp_E (10:05)
shp_D (10:04) ← cursor
shp_C (10:03)
shp_B (10:02)
shp_A (10:01)
```

Tại T2, có `shp_G (10:07)` được thêm **trước** cursor. Trang tiếp theo dùng điều kiện `createdAt < 10:04` và vẫn trả `C, B, A` mà không lặp D. Nhưng bản ghi G mới **sẽ không được trả trong hành trình đọc tiếp này**, vì nó nằm ở phía đã đi qua. Đó có thể chính là hành vi mong muốn cho một lần duyệt lịch sử.

Để xem dữ liệu mới, consumer **bắt đầu một phiên duyệt mới** từ đầu hoặc dùng API event/change feed riêng. Không lấy cursor cuối cùng làm “checkpoint theo dõi thay đổi” trừ khi hợp đồng cam kết rõ tính chất đó.

### 10.2. Insert có timestamp lùi về sau cursor

Nếu hệ thống nhập dữ liệu cũ (backfill) và cho phép `createdAt` bị gán về quá khứ, một bản ghi mới có tuple **sau dấu mốc** có thể xuất hiện ở trang tiếp theo dù được tạo sau thời điểm bắt đầu duyệt. Vì vậy giới hạn `createdAt <= startTime` chỉ hạn chế một số dạng insert, **không tự bảo đảm snapshot** khi có backdate.

### 10.3. Delete bản ghi chưa đọc

Nếu `shp_B` bị xóa khỏi tập trước khi tới trang chứa B, client duyệt live có thể **không nhìn thấy B**. Không có lỗi seek: tại thời điểm truy vấn nó không còn thuộc collection theo policy. Nếu mục đích là kiểm kê mọi bản ghi từng tồn tại ở mốc T1, cần snapshot, audit hoặc cơ chế change log.

### 10.4. Update trường sort làm bản ghi “nhảy vị trí”

Ví dụ sort `updatedAt DESC`:
- Client đã đọc A ở trang đầu.
- A được cập nhật khiến `updatedAt` tăng, vẫn nằm trước cursor; thường không xuất hiện lại.
- B chưa được đọc nhưng được cập nhật và chuyển **lên trước cursor**; client có thể **bỏ sót B** khi tiếp tục.
- Một bản ghi đã đọc có thể thay đổi sang một khóa đứng **sau cursor** và có khả năng xuất hiện lại.

Nếu yêu cầu “duyệt mỗi tài nguyên đúng một lần” là bắt buộc, cần thiết kế tính nhất quán cao hơn keyset live.

### 10.5. Update trường filter làm đổi tập

Giả sử filter `status=CREATED`. Khi một vận đơn chuyển sang `IN_TRANSIT` giữa hai trang, nó có thể biến mất khỏi những trang chưa đọc. Ngược lại, vận đơn chuyển vào `CREATED` có thể xuất hiện nếu khóa đứng sau cursor. Thứ tự ổn định **không giữ cố định membership của bộ lọc**.

## 11. Phân biệt ba cấp độ cam kết nhất quán

| Cấp độ | Cam kết có thể đưa ra | Điều không nên hứa |
| --- | --- | --- |
| **A. Live keyset** | Các trang tiếp tục từ khóa cuối theo thứ tự và bộ lọc đã chốt, tại mỗi lần đọc. | Không lặp/không thiếu trước mọi insert, delete, update. |
| **B. High-watermark / cutoff** | Chỉ xét các bản ghi nằm trong ranh giới tạo/thứ tự được chốt tại lúc bắt đầu, nếu khóa và quy tắc đủ mạnh. | Snapshot thực sự khi có backfill, sửa sort/filter, xóa hoặc quyền thay đổi. |
| **C. Snapshot nhất quán** | Các trang cùng đọc một ảnh chụp/tập kết quả xác định trong thời hạn đã công bố. | Duy trì vô hạn, không có chi phí, hay bỏ qua việc kiểm tra quyền hiện hành. |

### 11.1. High-watermark dùng khi nào?

Có thể dùng một **watermark** ở lần gọi đầu, ví dụ thời điểm tạo tối đa hoặc mã trình tự bất biến, rồi chỉ trả những bản ghi thỏa watermark qua các trang. Nhưng:
- Nếu timestamp có thể bị backdate, bản ghi mới vẫn có thể lọt vào ranh giới.
- Nếu bản ghi cũ bị xóa hoặc đổi filter, kết quả vẫn thay đổi.
- Nếu cập nhật trạng thái đi qua nhiều dữ liệu khác nhau, watermark của một cột không có nghĩa toàn bộ representation là snapshot.
- Nếu phân tán nhiều shard với đồng hồ khác nhau, một timestamp có thể không phản ánh cùng thứ tự logic.

Chỉ hứa **giới hạn tập theo khóa được chốt**, không dùng từ “snapshot” nếu hệ thống không giữ được một ảnh chụp đọc nhất quán.

### 11.2. Snapshot có những lựa chọn nào?

- **Database snapshot/MVCC** trong phạm vi thời hạn transaction hoặc cơ chế snapshot được DB hỗ trợ, có chi phí tài nguyên và giới hạn thời gian.
- **Materialized result set**: ghi một tập ID có thứ tự tại thời điểm bắt đầu; các trang đọc lại theo tập đã chốt, vẫn cần chính sách xử lý bản ghi bị xóa/quyền bị thu hồi.
- **Search engine point-in-time (PIT)/search_after** nếu hạ tầng hỗ trợ và hợp đồng xác định hạn sử dụng, sorting/tie-breaker.
- **Export/job bất đồng bộ** cho báo cáo lớn cần tính toàn vẹn hơn là tương tác nhanh.

**Quan trọng:** giữ snapshot dữ liệu **không được bỏ qua phân quyền hiện tại**. Một tập ID đã lưu có thể chứa tài nguyên mà user không còn được phép đọc; API phải xác định và kiểm tra ranh giới quyền phù hợp.

### 11.3. Không đồng nhất cursor pagination với CDC/change feed

Nếu consumer cần nhận **mọi thay đổi kể từ checkpoint**, một API change feed/sự kiện với offset hoặc sequence có thứ tự và cam kết giữ log riêng thường phù hợp hơn. Cursor của danh sách tài nguyên theo `createdAt` chỉ phục vụ duyệt collection, **không tự là mã bù trừ cho các thay đổi và sự kiện**.

## 12. Phân trang ngược và điều hướng quay lại

Client đôi khi muốn nút “Trang trước”. Cursor `nextCursor` một chiều không nhất thiết đủ để đọc ngược.

Có một số thiết kế:
- **Chỉ hỗ trợ tiếp theo:** đơn giản, phù hợp cuộn vô hạn và đồng bộ một chiều.
- **Client giữ lịch sử cursor** đã nhận: có thể quay lại bằng cách gọi lại cursor của trang trước, nhưng dữ liệu live có thể đã đổi.
- **`beforeCursor`/`previousCursor`:** server định nghĩa khả năng đọc những bản ghi đứng trước dấu mốc trong thứ tự công bố.
- **Snapshot cursor** có thể phục vụ điều hướng ổn định hơn trong thời hạn snapshot.

### 12.1. Truy vấn ngược phải đảo comparator và sắp xếp khi cần

Với thứ tự công khai `createdAt DESC, shipmentId DESC`, muốn lấy những bản ghi **đứng trước** anchor, điều kiện so sánh là `createdAt > T OR (createdAt = T AND shipmentId > I)`. Để chọn **những phần tử gần nhất phía trước** anchor, có thể truy vấn nội bộ theo `createdAt ASC, shipmentId ASC` với LIMIT rồi **đảo thứ tự kết quả** trước khi trả client.

Nếu chỉ đổi dấu thành `>` nhưng vẫn `ORDER BY DESC LIMIT 20`, DB có thể lấy **những phần tử xa nhất ở đầu danh sách**, chứ không phải 20 phần tử sát anchor. Cần kiểm thử điều hướng hai chiều với tập dữ liệu lớn và timestamp trùng.

### 12.2. Không hứa số trang tuyệt đối khi dùng cursor live

Một token tiếp tục không nhất thiết xác định “trang 5/100”. Nếu cần nhảy ngẫu nhiên hoặc tổng số trang, phải có chiến lược khác như snapshot + index, offset cho tập nhỏ hoặc chức năng tìm theo điều kiện. Không suy ra vị trí trang chỉ bằng `totalCount / limit` khi dữ liệu và quyền thay đổi.

## 13. Thiết kế schema, index và nguồn tạo khóa sắp xếp

Để cursor hiệu quả và xác định, dữ liệu nguồn cần hỗ trợ những bất biến:

- **ID duy nhất** theo phạm vi kết quả; không tái cấp ID cho một tài nguyên khác nếu có tham chiếu công khai dài hạn.
- **Khóa sort chính có cách tạo rõ**, ví dụ `createdAt` do server ghi lúc tiếp nhận, không lấy tùy tiện từ client.
- **Độ chính xác thời gian** nhất quán giữa DB, service, JSON và cursor.
- **Sort key bất biến** nếu endpoint hứa thứ tự bền qua trang.
- **Collation/NULL ordering** ổn định và được thử sau migration.
- **Index phù hợp** với điều kiện tenant, filter, sort và seek.

### 13.1. Ví dụ index

Với bảng minh họa:

```sql
CREATE TABLE shipments (
    shipment_id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    status VARCHAR(32) NOT NULL,
    order_id VARCHAR(64) NOT NULL
);
```

Một index có thể cân nhắc:

```sql
CREATE INDEX idx_shipments_tenant_created_id
ON shipments (tenant_id, created_at DESC, shipment_id DESC);
```

Nếu truy vấn thường xuyên lọc `status` với độ chọn lọc phù hợp, có thể cân nhắc index gồm `tenant_id, status, created_at DESC, shipment_id DESC`. Tuy nhiên **index tối ưu phụ thuộc DB, thống kê dữ liệu, số status, kiểu query và chi phí ghi**; không tạo mọi tổ hợp index chỉ theo ví dụ. Với `status IN (...)`, việc duy trì thứ tự toàn cục qua nhiều trạng thái và cách DB chọn plan cần được kiểm chứng bằng thực nghiệm/EXPLAIN.

### 13.2. Timestamps có thể trùng

Timestamp có precision đến millisecond/microsecond vẫn có thể trùng, nhất là khi bulk insert, copy dữ liệu hoặc nhiều replica đồng thời ghi. Không dùng timestamp đơn độc như khóa duy nhất. Nếu timestamp được gửi/parse giữa các hệ thống với độ chính xác khác nhau, phải lưu **giá trị canonical đầy đủ** trong cursor, không cắt thành giây nếu DB sắp ở microsecond.

### 13.3. Quy tắc dữ liệu chuyển vùng và shard

Trong mô hình nhiều shard, một truy vấn toàn cục cần gộp các luồng theo **cùng thứ tự và tie-breaker toàn cục**, thay vì lấy `LIMIT 20` ở từng shard rồi ghép tùy ý. Nếu ID chỉ duy nhất trong shard, tổ hợp sort cần thêm shard/tenant hoặc khóa duy nhất toàn cục.

Khi di chuyển DB, nếu đổi collation hoặc cách chuẩn hóa timestamp, cursor đã phát hành trước có thể trở nên không tương thích. Cần chính sách phiên bản token, giải mã format cũ trong giai đoạn hỗ trợ hoặc trả lỗi cursor rõ ràng để client bắt đầu truy vấn mới.

## 14. Giới hạn trang, tổng số phần tử và hiệu năng

Một API cần chốt `limit`:

| Tình huống | Quy tắc minh họa |
| --- | --- |
| Không gửi `limit` | Default 20. |
| `limit=1` | Hợp lệ, trả tối đa một bản ghi. |
| `limit=100` | Hợp lệ, nếu max = 100. |
| `limit=0` | Lỗi validation; không thay âm thầm bằng default. |
| `limit=5000` | Lỗi vượt giới hạn, hoặc cap nếu **hợp đồng quy định rõ cap**. |
| `limit=abc` | Lỗi kiểu/dạng số nguyên. |
| `limit=20&limit=100` | Từ chối hoặc xử lý theo chính sách tham số lặp đã công bố. |

Không nên để consumer chọn một `limit` quá lớn khiến service truy vấn/serialize hàng triệu bản ghi trong một request. Ngược lại, max quá thấp có thể khiến client phải gọi rất nhiều trang, tăng latency và tải mạng. Hãy đo theo kích thước representation, index và nhu cầu tích hợp.

### 14.1. TotalCount có thể đắt và mơ hồ

`SELECT COUNT(*)` trên tập dữ liệu lớn, filter phức tạp và quyền theo từng bản ghi có thể gây chi phí đáng kể. Với dữ liệu live, `totalCount` ở trang 1 có thể không còn chính xác khi đọc trang 5.

API có thể:
- Không cung cấp total count, chỉ cung cấp next cursor.
- Cung cấp `estimatedTotalCount` với ý nghĩa **ước lượng** được ghi rõ.
- Cung cấp count chính xác theo snapshot/ranh giới đã chốt khi thực sự hỗ trợ.
- Cung cấp endpoint báo cáo bất đồng bộ cho thống kê nặng.

Không tự hiểu `hasNextPage` là một total count.

### 14.2. Theo dõi độ trễ trang sâu

Một ưu điểm của keyset với index phù hợp là khả năng truy tìm từ anchor thay vì quét/bỏ qua offset lớn. Nhưng performance vẫn phụ thuộc:
- Filter có chọn lọc hay không;
- Index có hỗ trợ thứ tự kết hợp không;
- Có join, sort trong bộ nhớ hoặc quy tắc phân quyền phức tạp không;
- Có nhiều shard cần fan-out/merge không;
- Token có cần tra kho snapshot/cache không;
- Page size và độ lớn từng item.

**Không tuyên bố keyset luôn O(1) hoặc nhanh hơn mọi offset trong mọi DB.** Cần đo truy vấn thực, index scan, CPU, network và p95/p99 theo trang.

## 15. Bảo mật: cursor không được mở rộng khả năng truy cập

Một số rủi ro cụ thể:

| Rủi ro | Biểu hiện | Kiểm soát |
| --- | --- | --- |
| **Bỏ lọt tenant từ token** | Token của tenant A được dùng bởi tenant B. | Xác thực mỗi request, bind token với tenant/scope và kiểm tra quyền hiện hành. |
| **Sửa cursor** | Client đổi anchor hoặc filter để truy dữ liệu khác. | Opaque token với integrity/MAC hoặc state server-side, validation nghiêm ngặt. |
| **Thông tin nhạy cảm trong token** | Base64 lộ email, DB PK, ID nội bộ. | Payload tối thiểu; encryption hoặc token tham chiếu khi cần. |
| **DoS qua cursor rác** | Token quá dài, parser giải mã quá tải, query không giới hạn. | Giới hạn kích thước, format, rate limit, xác thực trước truy vấn. |
| **Lạm dụng sort/filter động** | SQL injection hoặc truy vấn rất tốn tài nguyên. | Whitelist field/chiều sort, parameterized query, quota. |
| **Đổi quyền giữa các trang** | Người đã bị thu hồi quyền vẫn dùng token cũ. | Authorization mỗi trang; snapshot không được vượt quyền hiện tại. |
| **Lộ dữ liệu qua cache** | Response của tenant A được trả cho tenant B. | Cache policy và cache key theo quyền/tenant/cursor hoặc không cache khi cần. |
| **Replay token quá lâu** | Token cũ tiếp tục quét dữ liệu ngoài thời hạn dự kiến. | TTL và cơ chế thu hồi/chính sách phiên phù hợp. |

**Không dùng cursor như khóa phân quyền.** Một token có HMAC hợp lệ chỉ cho biết nó không bị sửa theo khóa xác thực, **không** chứng minh người gửi hiện tại có quyền đọc dữ liệu.

### 15.1. Error response tránh tiết lộ token nội bộ

Khi cursor sai, trả lỗi có mã đủ cho client sửa và request ID cho hỗ trợ. Không trả raw cấu trúc token, khóa ký, SQL, hostname, user ID của tenant khác hoặc chi tiết phân quyền trong body.

### 15.2. Một số cursor có thể là bí mật vận hành

Ngay cả token không mang credential, nó có thể chứa filter hoặc anchor theo dữ liệu nhạy cảm. Tránh ghi nguyên cursor dài vào log công khai, analytics URL hoặc ticket nếu không cần. Dùng hash/token fingerprint hoặc request ID để điều tra, với quyền log phù hợp.

## 16. Validation và HTTP status khi cursor không hợp lệ

Các tình huống thường gặp:

| Tình huống | Hành vi có thể chọn | Lưu ý |
| --- | --- | --- |
| Không gửi cursor ở request đầu | Bắt đầu từ đầu danh sách theo filter/sort. | Không đồng nghĩa cursor rỗng. |
| `cursor=` | `400 Bad Request` nếu không chấp nhận chuỗi rỗng. | Không âm thầm coi là trang đầu nếu contract không nói. |
| Cursor sai format/ký bị sửa | `400 Bad Request` hoặc lỗi validation theo hợp đồng. | Không chạy query bằng anchor chưa tin cậy. |
| Cursor đã hết hạn | `400` hoặc `410 Gone`/mã lỗi ứng dụng theo thiết kế. | `410` có thể phù hợp khi chủ động công bố cursor/snapshot không còn, không bắt buộc. |
| Cursor thuộc filter/sort khác | `400` hoặc `422` tùy taxonomy API. | Nên báo phải bắt đầu lại với query mới. |
| Cursor thuộc tenant khác | Từ chối theo chính sách quyền, có thể `403`/`404` để tránh tiết lộ. | Không tiết lộ dữ liệu tenant khác. |
| `limit` vượt max hoặc sai kiểu | Lỗi input có field và giới hạn hợp lệ. | Không tự cap nếu contract không hứa. |
| Sort field không hỗ trợ | `400`/`422` tùy schema. | Chỉ cho tập sort đã định nghĩa. |
| Service quá tải | `503 Service Unavailable` nếu ngữ nghĩa phù hợp. | Retry có giới hạn, không đánh mất quyền. |
| Gateway timeout | Có thể là `504 Gateway Timeout`. | Client không suy ra cursor đã bị “tiêu thụ”. |

Ví dụ response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_901

{
  "type": "https://api.example.test/problems/invalid-cursor",
  "title": "Invalid pagination cursor",
  "status": 400,
  "code": "CURSOR_QUERY_MISMATCH",
  "detail": "Cursor không hợp lệ với bộ lọc hoặc sắp xếp hiện tại.",
  "requestId": "req_901"
}
```

Các trường `code` và `requestId` là extension theo hợp đồng ứng dụng trong ví dụ Problem Details; không phải header hoặc field bắt buộc của mọi API. Client có thể **bắt đầu lại từ đầu** nếu token không còn hiệu lực theo chính sách, nhưng phải biết điều đó có làm lặp lại dữ liệu đã xử lý hay không.

## 17. Cache, retry và idempotency khi đọc nhiều trang

`GET` có ngữ nghĩa safe và idempotent theo HTTP, nhưng dữ liệu live có thể đổi giữa hai lần gọi cùng URL. Vì vậy:

- Gửi lại **cùng cursor** có thể trả khác kết quả nếu API live và dữ liệu thay đổi.
- Một cursor có trạng thái tiêu thụ từng lần (nếu API chọn như vậy) sẽ có ngữ nghĩa khác; cần công bố rõ, nhưng không phù hợp với giả định phổ biến rằng GET chỉ đọc và có thể retry.
- Với API keyset stateless thường nên để cursor là **dấu mốc**, không phải con trỏ phải tăng state khi dùng; điều đó giúp retry GET mà không tiêu thụ tiến trình trên server.
- Client phải xử lý `429`, `503`, timeout và backoff có giới hạn, không phát nhiều lần truy vấn cùng cursor song song nếu không chủ động quản lý kết quả.

### 17.1. Nếu cùng trang được tải lại, có thể nhận các item khác

Ví dụ một bản ghi vừa chuyển trạng thái ngoài filter và bị loại. Retry `GET ?cursor=curA` có thể trả một nhóm item khác. Nếu consumer đang xử lý kết quả bằng side effect (đồng bộ sang ERP), nên có **idempotency/dedup theo ID tài nguyên hoặc phiên bản sự kiện** ở tầng xử lý của mình khi phù hợp. Tuy nhiên dedup phía client **không thể tạo lại bản ghi đã bị bỏ sót** do dữ liệu thay đổi.

### 17.2. Cache theo trang và quyền

Một response phân trang có thể cache theo HTTP nếu policy và dữ liệu cho phép, nhưng phải xét:
- Filter, sort, limit, cursor và tenant/quyền là các yếu tố phân biệt kết quả.
- Cursor token có thể gắn với một phiên truy vấn ngắn hạn.
- `ETag` của trang chỉ áp dụng cho representation của **trang đó**, không bảo đảm toàn bộ collection bất biến.
- Không dùng chung cache response của hai tenant hoặc hai scopes.
- Nếu dữ liệu nhạy cảm, `Cache-Control: private` hoặc `no-store` có thể phù hợp tùy nhu cầu; không sao chép một cấu hình cho mọi API.

Một trang có ETag hợp lệ không có nghĩa phần tiếp theo của danh sách đã được snapshot.

## 18. Hệ thống phân tán, search index và eventual consistency

Dữ liệu có thể đi qua nhiều tầng:
- Ghi vào database chính;
- Đồng bộ sang search index;
- Truy vấn danh sách qua search cluster;
- Đọc chi tiết từ service nghiệp vụ.

Khi index cập nhật trễ, một tài nguyên vừa tạo có thể chưa xuất hiện trong trang đầu. Nếu search engine sort theo score hoặc trường thay đổi, các trang có thể bị xáo trộn giữa các lần refresh.

### 18.1. Search relevance cần tie-breaker xác định

Với tìm kiếm toàn văn, sort theo `score DESC` không đảm bảo score duy nhất; score cũng có thể đổi khi index refresh. Cần:
- Thứ tự phụ có ID duy nhất/canonical theo index;
- Cơ chế `search_after`/cursor phù hợp với sản phẩm search;
- Nếu cần duyệt nhất quán, cơ chế point-in-time/snapshot được sản phẩm hỗ trợ;
- Chính sách expired snapshot và xử lý xóa/quyền thay đổi.

Không trộn cursor từ phiên index A sang phiên B mà không có kiểm soát tương thích nếu sort/score có thể thay đổi.

### 18.2. Khi hợp nhất nhiều shard

Mỗi shard có thứ tự nội bộ, nhưng để trả top N toàn cục cần merge theo **cùng comparator**, tie-breaker đủ duy nhất. Cursor có thể chứa nhiều vị trí shard hoặc một anchor toàn cục và state tiếp tục, tùy backend. API không cần công khai các khóa này; consumer chỉ cần thấy một token opaque và hợp đồng rõ về kết quả, expiry, lỗi.

### 18.3. Eventual consistency không đồng nghĩa lỗi API

Nếu client tạo vận đơn rồi ngay lập tức list mà chưa thấy, có thể do chỉ số tìm kiếm cập nhật sau. Cần phân biệt:
- `GET /v1/shipments/{id}` đọc chi tiết từ nguồn chính;
- `GET /v1/shipments` đọc từ index eventual;
- Sự chậm xuất hiện được công bố theo SLA/consistency semantics.

Không tự hứa cursor giúp tài nguyên xuất hiện ngay trong collection. Nếu workflow yêu cầu xác nhận tạo thành công, hãy dùng **resource ID và endpoint tra cứu theo ID**, thay vì chỉ dựa vào việc quét danh sách.

## 19. Versioning: thay sort hoặc cursor có thể phá tương thích

Những thay đổi dễ bị đánh giá thấp:

| Thay đổi | Hệ quả có thể gặp | Cách quản trị |
| --- | --- | --- |
| Default sort từ `createdAt DESC` sang `updatedAt DESC` | Bản ghi dịch chuyển khi cập nhật, kết quả không tương thích. | Version/opt-in, thông báo và test. |
| Thêm tie-breaker mới | Thứ tự giữa bản ghi trùng khóa thay đổi. | Cần xác định token cũ và giá trị sort có tương thích không. |
| Đổi collation của ID | So sánh keyset khác trước. | Giữ comparator ổn định hoặc có cơ chế migration. |
| Đổi precision `createdAt` | Cursor cũ mất thông tin, gây thiếu/lặp. | Version token; dùng precision đầy đủ trong anchor. |
| Đổi format token | SDK hoặc token cũ có thể lỗi. | Opaque client, token version, giai đoạn hỗ trợ. |
| Đổi max page size | Số lượng request/độ trễ thay đổi. | Contract rõ, đánh giá consumer. |
| Thêm filter bắt buộc | Cursor cũ không xác định được tập dữ liệu mới. | Migration/expiry rõ, lỗi có hướng dẫn restart. |
| Chuyển DB/search backend | Index và thứ tự có thể thay đổi. | Contract tests với dữ liệu tie và migration cursor. |
| Đổi cách kiểm tra quyền | Token cũ không còn truy cập được. | Quyền hiện tại ưu tiên; xử lý lỗi an toàn. |

**Opaque token giúp giấu chi tiết triển khai và giảm phụ thuộc consumer**, nhưng không tự giải quyết tính tương thích của thứ tự. Nếu server thay comparator, những token còn hiệu lực có thể cần được giải mã theo policy cũ hoặc bị từ chối có hướng dẫn.

### 19.1. Consumer không nên tự suy ra thứ tự từ mã ID

Một public ID có thể là UUID, ULID hoặc chuỗi có prefix. Dù một định dạng có khả năng sắp theo thời gian, **không đồng nghĩa API hứa thứ tự theo thời điểm tạo chỉ bằng ID**. Nếu hợp đồng nêu `createdAt DESC, shipmentId DESC`, đó mới là comparator có thẩm quyền. Không tự parse timestamp từ ID hoặc tự tăng ID để dựng cursor.

## 20. Client duyệt tất cả trang đúng cách

Một client cần:
1. Gọi trang đầu với filter/sort/limit được chốt.
2. Xử lý `items` trả về.
3. Kiểm tra `nextCursor`; nếu null/không tồn tại theo contract, dừng.
4. Gửi lại cursor cùng query context được yêu cầu.
5. Khi lỗi tạm thời, retry **cùng request** có giới hạn.
6. Khi cursor invalid/expired, quyết định bắt đầu lại từ đầu hoặc dùng snapshot/export theo yêu cầu nghiệp vụ.
7. Có điều kiện dừng ngoài cursor khi API bị lỗi liên tục: total deadline, max pages, cảnh báo loop.
8. Không suy ra “mỗi ID chỉ xuất hiện một lần” nếu contract không hứa.

### 20.1. Ví dụ JavaScript

```js
async function listAllShipments(accessToken) {
  const limit = 50;
  const status = "CREATED";
  const sort = "createdAt:desc";
  const shipments = [];
  let cursor = null;
  const seenCursors = new Set();

  for (let page = 0; page < 1000; page += 1) {
    const query = new URLSearchParams({
      limit: String(limit),
      status,
      sort
    });
    if (cursor !== null) query.set("cursor", cursor);

    const response = await fetch("/v1/shipments?" + query.toString(), {
      headers: { Authorization: "Bearer " + accessToken }
    });

    if (!response.ok) {
      throw new Error("Pagination HTTP status: " + response.status);
    }

    const body = await response.json();
    if (!Array.isArray(body.items)) throw new Error("Invalid items");
    shipments.push(...body.items);

    const next = body.pageInfo?.nextCursor ?? null;
    if (next === null) return shipments;

    if (typeof next !== "string" || next.length === 0) {
      throw new Error("Invalid nextCursor");
    }
    if (seenCursors.has(next)) {
      throw new Error("Cursor loop detected");
    }
    seenCursors.add(next);
    cursor = next;
  }
  throw new Error("Max page count reached");
}
```

Đây là minh họa **quy trình điều hướng**, không phải SDK production hoàn chỉnh. Trong thực tế cần retry/backoff có kiểm soát, kiểm tra schema response, xử lý lỗi phân quyền/cursor expired, ghi log correlation ID, giới hạn bộ nhớ và **stream/batch processing** thay vì gom toàn bộ dữ liệu vào một mảng nếu collection rất lớn. Không đưa access token vào URL/log.

### 20.2. Với export lớn, đừng gom mọi item vào RAM

Một job đồng bộ hoặc export có hàng triệu bản ghi nên xử lý theo batch, ghi checkpoint phù hợp, kiểm tra khả năng tái chạy và trạng thái đích. Nếu cần **toàn vẹn chính xác tại một mốc**, chọn snapshot/export job thay vì cứ dùng live keyset và giả định đó là một ảnh chụp.

## 21. Tiêu chí chấp nhận Given–When–Then

Những test dưới đây kiểm tra **hành vi API qua ranh giới**, không ràng buộc vào một sản phẩm DB cụ thể.

### AC-01 — Tie-breaker không làm mất dòng trùng timestamp

```gherkin
Given có ba shipment cùng createdAt và ba shipmentId khác nhau
And API sắp theo createdAt DESC rồi shipmentId DESC
When client duyệt các trang với limit 2
Then cả ba shipment có cùng createdAt đều được trả qua các trang
And không bản ghi nào bị bỏ sót chỉ vì trùng createdAt
```

### AC-02 — Sắp xếp xác định khi dữ liệu không đổi

```gherkin
Given tập shipment và quyền đọc không thay đổi
And comparator, filter và dữ liệu sắp xếp giữ nguyên
When client bắt đầu hai lần duyệt với cùng tham số
Then mỗi lần duyệt có cùng thứ tự shipmentId
And API không phụ thuộc vào thứ tự vật lý của hàng trong DB
```

### AC-03 — Insert trước cursor không làm dịch trang kế

```gherkin
Given client đã đọc trang đầu theo createdAt DESC và giữ nextCursor C
And một shipment mới được thêm với khóa đứng trước anchor C
When client yêu cầu trang tiếp theo bằng C
Then API tiếp tục sau anchor C theo comparator đã công bố
And không trả lặp bản ghi cuối của trang đầu chỉ do insert mới
```

### AC-04 — Thay filter với cursor cũ bị từ chối

```gherkin
Given cursor C được phát cho filter status CREATED
When client dùng C nhưng đổi filter sang status CANCELLED
Then API trả lỗi cursor/query mismatch theo contract
And không silently dùng C để quét một tập dữ liệu khác
```

### AC-05 — Cursor không làm lộ quyền tenant

```gherkin
Given cursor C được phát trong phạm vi tenant A
And client tenant B không có quyền với shipment của tenant A
When client tenant B gửi request kèm C
Then API từ chối hoặc ẩn tài nguyên theo chính sách authorization
And không trả dữ liệu của tenant A
```

### AC-06 — Cursor bị sửa không được thực thi

```gherkin
Given API dùng cursor opaque có bảo vệ integrity hoặc state phía server
When client sửa một phần chuỗi cursor hợp lệ
Then API từ chối theo schema lỗi đã công bố
And không dùng anchor hoặc phạm vi bị sửa để truy vấn dữ liệu
```

### AC-07 — Trang cuối và danh sách trống

```gherkin
Given tập kết quả có 5 shipment và limit 2
When client duyệt các trang hợp lệ tới hết
Then ba trang lần lượt có tối đa 2, 2 và 1 shipment
And trang cuối có nextCursor null theo hợp đồng
And client dừng mà không cần đoán totalCount
```

### AC-08 — Không làm sai comparator khi đổi chiều

```gherkin
Given các shipment có createdAt trùng và ID khác nhau
And endpoint hỗ trợ sort createdAt ASC rồi shipmentId ASC
When client dùng cursor để lấy các trang tiếp theo
Then thứ tự tăng được giữ trên toàn bộ kết quả
And query seek dùng điều kiện phù hợp với ASC chứ không dùng nhầm DESC
```

### AC-09 — Sort field thay đổi không được hứa snapshot

```gherkin
Given endpoint dùng live pagination theo updatedAt DESC
And một shipment chưa đọc được cập nhật để nhảy lên trước cursor
When client tiếp tục duyệt bằng cursor cũ
Then API tuân theo live semantics đã công bố
And tài liệu không cam kết không bỏ sót trong trường hợp sort key biến động
```

### AC-10 — Snapshot thực sự có thời hạn và phạm vi

```gherkin
Given API cung cấp một snapshot cursor S có thời hạn xác định
And dữ liệu nguồn thay đổi sau khi S được tạo
When client đọc các trang trong thời hạn S còn hợp lệ
Then kết quả tuân theo snapshot semantics đã công bố
And hệ thống vẫn kiểm tra quyền hiện tại theo policy
And khi S hết hạn API trả lỗi rõ và hướng dẫn khởi động lại
```

### AC-11 — Limit không được dùng để vượt giới hạn tài nguyên

```gherkin
Given API có limit mặc định 20 và limit tối đa 100
When client gửi limit bằng 0, 10000 hoặc chuỗi không phải số
Then API trả lỗi validation theo hợp đồng
And không thực hiện truy vấn không giới hạn
```

### AC-12 — Retry GET với cùng cursor

```gherkin
Given client chưa nhận HTTP response của một trang do lỗi mạng
And cursor C còn hợp lệ
When client thử lại cùng GET và cùng query context với C
Then API không tiêu thụ hoặc làm hỏng cursor chỉ vì lần gọi trước
And client xử lý kết quả theo mức nhất quán đã công bố
```

## 22. Bài thực hành: API liệt kê chứng chỉ của nền tảng học

**Bối cảnh:** Một nền tảng học trực tuyến cung cấp:

```text
GET /v1/certificates?status=ISSUED&sort=issuedAt:desc&limit=20
```

Khách hàng doanh nghiệp dùng API để đồng bộ danh sách chứng chỉ đã cấp. Hệ thống có nhiều tenant, một số chứng chỉ được cấp hàng loạt nên có **cùng `issuedAt`**, có chứng chỉ bị thu hồi và có yêu cầu export kiểm kê tại thời điểm cuối tháng.

### 22.1. Yêu cầu thực hành

1. Định nghĩa **comparator xác định**, nêu rõ tie-breaker khi `issuedAt` trùng.
2. Viết truy vấn keyset cho trang kế theo `issuedAt DESC, certificateId DESC`, có tenant scope và filter status.
3. Đề xuất request/response đầu, response trang cuối, quy tắc `nextCursor` và `limit`.
4. Nêu những thông tin cần đặt trong cursor hoặc state server-side; quyết định có TTL và integrity protection hay không.
5. Giải thích khi chứng chỉ chuyển từ `ISSUED` sang `REVOKED` trong lúc duyệt live, consumer có thể gặp điều gì.
6. Thiết kế cách xuất **danh sách chứng chỉ tại mốc cuối tháng** mà không nhầm với live cursor.
7. Viết lỗi khi cursor thuộc tenant khác, bị sửa hoặc filter không khớp.
8. Đề xuất index, điều kiện validation, test timestamp trùng và test xuyên pagination.
9. Cho biết vì sao một sự kiện `CertificateIssued` trong change feed không tương đương việc chứng chỉ đang hiện diện trong danh sách `status=ISSUED` hôm nay.
10. Viết ít nhất ba tiêu chí Given–When–Then cho tie-breaker, quyền và snapshot.

### 22.2. Gợi ý lời giải

Một comparator:

```sql
ORDER BY issued_at DESC, certificate_id DESC
```

Điều kiện trang tiếp theo:

```sql
SELECT certificate_id, issued_at, status
FROM certificates
WHERE tenant_id = :authenticated_tenant
  AND status = 'ISSUED'
  AND (
       issued_at < :last_issued_at
       OR (
           issued_at = :last_issued_at
           AND certificate_id < :last_certificate_id
       )
  )
ORDER BY issued_at DESC, certificate_id DESC
LIMIT :limit_plus_one;
```

Response minh họa:

```json
{
  "items": [
    {
      "certificateId": "cert_103",
      "issuedAt": "2026-11-27T10:00:00Z",
      "status": "ISSUED"
    },
    {
      "certificateId": "cert_102",
      "issuedAt": "2026-11-27T10:00:00Z",
      "status": "ISSUED"
    }
  ],
  "pageInfo": {
    "limit": 2,
    "sort": "issuedAt:desc,certificateId:desc",
    "nextCursor": "opaque-next-cursor",
    "hasNextPage": true
  }
}
```

`cert_103` và `cert_102` có cùng thời gian nhưng ID khác, nên tie-breaker xác định thứ tự. Đối với export cuối tháng, dùng snapshot/export job hoặc nguồn dữ liệu có lưu lịch sử theo thời điểm. Chỉ lọc `issuedAt <= tháng-cuối` **chưa đủ** nếu chứng chỉ có thể bị thu hồi/xóa và filter `status` thay đổi sau thời điểm đó.

### 22.3. Câu hỏi phải chốt với nghiệp vụ

Một chứng chỉ đã bị thu hồi có được giữ lại trong export chứng chỉ từng cấp? Nếu người dùng chuyển tổ chức, tenant nào được xem lịch sử? Khóa `issuedAt` có thể thay đổi khi cấp lại chứng chỉ không? API cần chọn live status, lịch sử sự kiện hay snapshot theo mục đích; **không dùng cursor để thay thế những quyết định nghiệp vụ này**.

## 23. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `ORDER BY createdAt DESC` đơn độc. | Bản ghi trùng timestamp có thứ tự không xác định. | Thêm tie-breaker duy nhất và seek đủ bộ khóa. |
| Chỉ dùng timestamp trong cursor. | Bỏ sót bản ghi cùng thời điểm nằm sau ranh giới. | Cursor chứa đủ tuple comparator. |
| `ORDER BY` khác logic `WHERE` seek. | Trang tiếp bị đảo, lặp hoặc bỏ sót. | Thiết kế và kiểm thử comparator thống nhất. |
| Tạo cursor từ dòng thứ `limit+1` chưa trả. | Bỏ mất dòng thăm dò. | Anchor theo dòng cuối **đã trả**. |
| Dùng cursor với filter/sort khác. | Duyệt sai tập hoặc rò dữ liệu. | Bind token vào query context và từ chối mismatch. |
| Tin tenant ID trong token làm nguồn phân quyền. | Token bị chia sẻ/vượt quyền. | Xác thực và authorization ở mỗi request. |
| Nghĩ Base64 là mã hóa an toàn. | Lộ thông tin cấu trúc/PII nếu token bị decode. | Token tối thiểu, integrity và encryption/state nếu cần. |
| Nghĩ keyset luôn là snapshot. | Update/delete/backfill vẫn làm thay đổi membership. | Công bố live semantics hoặc có snapshot thật. |
| Dùng `updatedAt` rồi hứa không lặp/thiếu. | Bản ghi nhảy qua cursor. | Sort bất biến hoặc snapshot, nêu giới hạn. |
| Dùng timestamp làm duy nhất toàn cục. | Gặp collision ở bulk insert/đa replica. | Tie-breaker ổn định, duy nhất theo phạm vi. |
| Dùng ID opaque để suy ra thời gian. | Hành vi phụ thuộc cấu trúc chưa cam kết. | Sắp theo trường được công bố. |
| Trả `totalCount` chính xác nhưng đo ở mỗi trang live. | Count lệch và tốn chi phí. | Nêu semantics, ước lượng hoặc bỏ count. |
| Tăng `limit` không giới hạn. | Truy vấn/response quá lớn. | Default, max, quota và index. |
| Coi `nextCursor` như mã checkpoint CDC. | Không nhận đủ update/sự kiện mới. | Dùng change feed/event log nếu cần đồng bộ thay đổi. |
| Không version cursor khi đổi DB/collation. | Token cũ không seek đúng. | Token version, compatibility policy và test migration. |
| Dùng `206 Partial Content` chỉ vì có nhiều trang. | Nhầm với HTTP range semantics. | Dùng 200 và pageInfo/Link theo contract. |
| Không xử lý null hoặc collation. | Comparator không xác định giữa môi trường. | Chốt NULL ordering, kiểu và quy tắc so sánh. |
| Cache chung trang của hai tenant. | Lộ dữ liệu qua cache. | Cache key/policy theo quyền hoặc no-store. |
| Retry cùng cursor nhưng ghi dữ liệu đích trùng. | Consumer xử lý lặp khi kết quả live đổi. | Cân nhắc dedup ở client và checkpoint phù hợp. |

## 24. Checklist trước khi công bố cursor pagination

- [ ] Đã xác định collection, filter, sort, tenant scope và quyền đọc theo từng request.
- [ ] Thứ tự được công bố rõ và **xác định toàn phần**, có tie-breaker duy nhất.
- [ ] Các khóa sort có loại dữ liệu, độ chính xác, null handling và collation ổn định.
- [ ] Điều kiện seek đúng với thứ tự ASC/DESC hoặc hỗn hợp.
- [ ] Cursor chứa hoặc tham chiếu đủ giá trị anchor để tránh thiếu bản ghi trùng sort key.
- [ ] Anchor trỏ dòng cuối **đã trả**, không trỏ dòng thăm dò `limit+1`.
- [ ] Client chỉ gửi lại opaque cursor; không tự parse, sửa hoặc dựng token.
- [ ] Đã định nghĩa `limit` mặc định, tối đa, invalid values và tham số query trùng.
- [ ] Có schema JSON hoặc Link header cho trang tiếp và trang cuối.
- [ ] `nextCursor = null`/không có token được định nghĩa nhất quán.
- [ ] Filter, sort, scope và thay đổi page size được ràng buộc/kiểm tra với cursor.
- [ ] Cursor được validate và bảo vệ integrity; thông tin nhạy cảm không lộ qua encoding.
- [ ] Authorization áp dụng tại **mỗi trang**, kể cả khi token còn hiệu lực.
- [ ] Đã công bố TTL/version và mã lỗi cho cursor invalid/expired/mismatch.
- [ ] API nêu rõ **live keyset**, cutoff hay **snapshot**, không hứa quá mức.
- [ ] Đã kiểm thử insert trước/sau anchor, delete, update sort key và update filter.
- [ ] Với nhu cầu “đọc đúng một lần tại một mốc”, đã chọn snapshot/export/change feed phù hợp.
- [ ] Có index và đo query plan, p95/p99, số lần gọi, page size và độ trễ trang sâu.
- [ ] `totalCount` nếu có được định nghĩa về thời điểm/độ chính xác và chi phí.
- [ ] Có quy tắc caching, retry, deadline và tránh dùng token làm credential.
- [ ] Đã kiểm thử với hai tenant, timestamp trùng, nhiều shard và môi trường có collation khác.
- [ ] Thay đổi default sort/format cursor/DB được quản trị về tính tương thích.
- [ ] Consumer có hướng dẫn dừng, bắt đầu lại, xử lý lỗi và giới hạn số trang để tránh loop.
- [ ] Có acceptance tests chứng minh kết quả đúng khi **dữ liệu đứng yên** và mô tả rõ giới hạn khi **dữ liệu biến động**.

**Ghi nhớ:** **cursor chỉ đáng tin khi tồn tại một thứ tự sắp xếp xác định để nó đánh dấu vị trí**. Trong một tập hợp có bản ghi trùng thời gian, hãy thêm khóa phân xử duy nhất, dùng đúng điều kiện seek và trả opaque cursor theo dòng cuối đã cung cấp cho consumer. Tuy vậy, **cursor pagination không tự bảo đảm snapshot hoặc exactly-once** khi dữ liệu, trạng thái và quyền thay đổi. Một hợp đồng API tốt cần công bố phạm vi, sort, filter, TTL, quyền, lỗi và mức nhất quán, để hệ thống tích hợp duyệt dữ liệu hiệu quả mà vẫn bảo vệ độ tin cậy, bảo mật và khả năng tương thích.
