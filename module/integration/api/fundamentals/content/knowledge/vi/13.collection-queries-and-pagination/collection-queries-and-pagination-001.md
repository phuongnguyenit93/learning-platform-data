# Chọn tập dữ liệu trả về theo tác vụ của bên tiêu thụ

## 1. Vì sao không thể chỉ trả “toàn bộ dữ liệu”?

Một nền tảng bán hàng có hàng triệu đơn hàng. Nhân viên kho chỉ cần 20 đơn sắp đến hạn đóng gói; nhân viên chăm sóc khách hàng muốn tìm đơn của một khách; kế toán cần đối soát tất cả giao dịch trong một kỳ. Ba bên cùng dùng dữ liệu đơn hàng nhưng **không cần cùng tập bản ghi, cùng trường dữ liệu, cùng thứ tự hay cùng độ mới**.

Nếu API `GET /v1/orders` trả mọi đơn, mỗi client phải tự lọc, vừa tốn tài nguyên vừa có thể lộ thông tin ngoài quyền. Nếu tạo một endpoint riêng cho mỗi màn hình mà không có quy tắc chung, API lại khó duy trì. Giải pháp là **chọn tập dữ liệu dựa trên tác vụ của bên tiêu thụ (consumer task)**, rồi thiết kế truy vấn, biểu diễn và phân trang theo nhu cầu đó.

Bài thuộc chương **Thiết kế truy vấn, tập hợp và phân trang** của module `INTEGRATION_API_FUNDAMENTALS`. Xây nền tảng API như hợp đồng giao tiếp giữa các hệ thống có nghĩa phải làm rõ cả request–response, dữ liệu trao đổi, HTTP, mã lỗi, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Các yếu tố này đặc biệt quan trọng với collection API vì một request có thể đụng tới rất nhiều bản ghi.

**Sau bài học**, bạn có thể phân tích consumer task, thiết kế filter/search/sort/projection, chọn offset hoặc cursor, công bố giới hạn và tính nhất quán, bảo vệ quyền truy cập, xử lý lỗi và kiểm thử truy vấn với tập dữ liệu đang thay đổi.

## 2. Bắt đầu từ câu hỏi “client cần quyết định điều gì?”

Thay vì mở sơ đồ database và chọn `SELECT *`, hãy hỏi bên tiêu thụ những điều sau:

| Câu hỏi thiết kế | Ví dụ màn hình đóng gói |
|---|---|
| Ai là consumer? | Nhân viên kho được phân quyền tại `warehouse_9`. |
| Họ cần làm gì? | Chọn những đơn sắp trễ hạn đóng gói. |
| Tập bản ghi nào? | Đơn `CONFIRMED` thuộc kho được phép xem. |
| Ưu tiên thứ tự nào? | Hạn đóng gói sớm trước, ID làm tie-breaker. |
| Cần trường nào trong mỗi hàng? | `id`, `orderNumber`, `packageCount`, `packingDeadlineAt`, `status`. |
| Khi nào cần chi tiết? | Chỉ khi mở đơn để xem dòng hàng/địa chỉ. |
| Khối lượng hợp lý? | 25 hàng mỗi trang, không phải toàn bộ lịch sử. |
| Có cần dữ liệu mới đến mức nào? | Gần thời gian thực; công bố độ trễ nếu có read model. |
| Có cần kết quả đầy đủ, bất biến? | Thường không với danh sách vận hành; có với đối soát. |

### Ma trận tác vụ của những consumer khác nhau

| Consumer task | Tập dữ liệu trả | Đầu ra cần thiết | Kiểu truy cập |
|---|---|---|---|
| Hộp thư vận hành | Đơn theo trạng thái và phạm vi kho | Summary ngắn, hạn công việc | GET collection có filter, sort, page |
| Lịch sử mua hàng | Đơn của khách đang đăng nhập | Mã đơn, tổng tiền, trạng thái, ngày | GET collection có phân trang |
| Hỗ trợ khách hàng | Đơn theo mã hoặc người mua được phép | Kết quả tìm kiếm và link chi tiết | Search/lookup |
| Xem một đơn | Một ID cụ thể | Dòng hàng, giao nhận, quyền thao tác | GET item |
| Dashboard KPI | Nhóm đơn trong khoảng thời gian | Count, tổng tiền, tỷ lệ | Aggregate/read model |
| Kế toán đối soát | Giao dịch quyết toán trong một kỳ | Bản ghi đầy đủ theo mốc chốt | Export job/snapshot |
| Đồng bộ hệ thống | Bản ghi thay đổi từ checkpoint | ID, version, loại thay đổi | Change feed |

**Một API tốt không tối đa hóa số trường trong response; nó tối ưu cho quyết định hợp lệ mà client cần đưa ra.**

## 3. Collection resource là một tập có ngữ nghĩa

Một endpoint có thể công bố:

```http
GET /v1/orders?status=PENDING&limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

Request này nghĩa là “lấy nhiều nhất 20 đơn đang chờ **trong phạm vi caller được phép xem**”. Nó không có nghĩa lấy 20 đơn toàn database rồi lọc quyền ở client.

Phân biệt:

```text
GET /v1/orders
GET /v1/orders/o_204
```

- **Collection:** phát hiện, tìm kiếm, lọc, sắp xếp và phân trang nhiều phần tử.
- **Item resource:** địa chỉ của một đơn được định danh riêng, phù hợp cho chi tiết hoặc các thao tác nghiệp vụ đã công bố.
- **Biểu diễn summary:** chứa những trường cần cho danh sách; không phải tất cả trường của item.

Nếu đơn `o_204` chuyển từ `PENDING` sang `SHIPPED`, nó sẽ biến mất khỏi tập `status=PENDING` nhưng **không có nghĩa đơn đã bị xóa**. Một bản ghi cũng có thể không xuất hiện do quyền, độ trễ read replica, một bộ lọc khác hoặc do nằm ở trang tiếp theo.

Collection không nhất thiết ánh xạ trực tiếp với một bảng. Backend có thể dùng chỉ mục, read model hoặc view tổng hợp miễn API công bố đúng ý nghĩa dữ liệu và nguồn có thẩm quyền.

## 4. Filter phải mô tả đúng tập dữ liệu của tác vụ

**Filtering** là chọn bản ghi thỏa điều kiện cấu trúc: trạng thái, khách hàng, kho, khoảng thời gian hoặc giá trị nghiệp vụ.

Ví dụ:

```http
GET /v1/orders?status=PENDING&createdFrom=2026-11-01T00%3A00%3A00Z&createdBefore=2026-11-27T00%3A00%3A00Z&limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

`status`, `createdFrom`, `createdBefore` và `limit` là **tham số do API ví dụ định nghĩa**, không phải tên mặc định bắt buộc của HTTP.

Mỗi filter cần công bố:

1. Tên, kiểu giá trị, enum và format; có phân biệt chữ hoa/thường không.
2. Toán tử: bằng, trong tập, lớn hơn, nhỏ hơn hoặc khoảng thời gian.
3. Cách các filter kết hợp: AND, OR hay quy tắc khác.
4. Giá trị mặc định khi tham số vắng mặt; khác gì với giá trị rỗng.
5. Cách truyền nhiều giá trị và cách xử lý tham số trùng.
6. Múi giờ, độ chính xác và tính bao gồm của ranh giới thời gian.
7. Giới hạn độ phức tạp: số giá trị, độ dài và khoảng thời gian.
8. Quyền sử dụng điều kiện, đặc biệt với những trường nhạy cảm.
9. Mã lỗi khi filter không được hỗ trợ hoặc sai kiểu.

### Khoảng thời gian nên dùng ranh giới rõ ràng

Một hợp đồng có thể quy định:

```text
createdFrom   → createdAt >= thời điểm được gửi
createdBefore → createdAt <  thời điểm được gửi
```

Đây là khoảng nửa mở `[from, before)`, giúp tránh tính sai khi độ chính xác timestamp khác nhau. Nếu consumer muốn “toàn bộ đơn ngày 26/11 theo giờ địa phương”, phải định nghĩa timezone và chuyển đúng sang mốc thời gian có offset/UTC. Không dùng máy chủ đang chạy ở múi giờ nào làm ngầm định khó kiểm thử.

### Lặp tham số không tự có nghĩa OR

Hai cú pháp sau không mặc định tương đương:

```text
?status=PENDING&status=CONFIRMED
?status=PENDING,CONFIRMED
```

Một API có thể dùng repeated parameters và định nghĩa đó là OR; API khác dùng danh sách phân tách bằng dấu phẩy. Cần chọn một quy tắc, mô tả trong OpenAPI và kiểm thử qua gateway, vì các thư viện có thể lấy giá trị đầu, cuối hoặc tạo mảng.

### Thiếu giá trị khác giá trị null và chuỗi rỗng

Khi `assignedTo` là ID người phụ trách:

- Không gửi filter: trả cả các đơn đã gán và chưa gán.
- `assignedTo=emp_8`: chọn đơn thuộc nhân viên đó.
- `assignmentState=UNASSIGNED`: chọn đơn chưa có người phụ trách, nếu API hỗ trợ.

Đừng tự hiểu `assignedTo=` là “IS NULL” khi hợp đồng chưa quy định. Với số nguyên, `limit=0` cũng khác `limit` vắng mặt.

## 5. Search khác filter và khác tra cứu ID

**Filter** thường dựa trên điều kiện có cấu trúc, chẳng hạn `status=PENDING` hoặc `customerId=c_17`. **Search** có thể xử lý từ khóa, bỏ dấu, prefix, lỗi gõ, nhiều trường và thứ hạng độ phù hợp.

```http
GET /v1/orders?q=WEB-204&limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

Nếu có `q`, hợp đồng phải trả lời:

- Search trên `orderNumber`, tên khách, ghi chú hay các trường nào?
- Có khớp hoàn toàn, prefix, substring, phân tích tiếng Việt hoặc fuzzy search không?
- Kết quả sắp theo relevance hay thời gian? Tie-breaker là gì?
- Search index có độ trễ tối đa bao nhiêu, và “không tìm thấy” có ý nghĩa gì?
- Có giới hạn độ dài query, rate limit và quyền xem những trường được tìm không?

Khi bên tiêu thụ biết **ID chính xác**, dùng GET item thường phù hợp hơn search. Khi biết **mã nghiệp vụ** có thể trùng giữa tenant/cửa hàng, endpoint lookup phải có phạm vi duy nhất rõ ràng. Search tên khách có thể trả nhiều người trùng tên; không chọn bản ghi đầu rồi tự thực hiện lệnh ghi.

**Không tìm thấy trong search index đang cập nhật trễ không chứng minh bản ghi không tồn tại ở nguồn có thẩm quyền.** Trước một thao tác nghiệp vụ quan trọng, hệ thống sở hữu dữ liệu vẫn cần kiểm tra trạng thái thực.

## 6. Sort là phần thiết yếu của phân trang đúng

Collection query không có thứ tự được công bố sẽ khó điều hướng ổn định. Với danh sách mới nhất:

```text
sort=-createdAt,-id
```

Ví dụ quy ước dấu `-` là giảm dần. Nếu hai bản ghi có cùng `createdAt`, trường `id` đóng vai trò **tie-breaker**, tạo một thứ tự xác định trong một trạng thái dữ liệu.

| Consumer task | Thứ tự hữu ích | Vấn đề cần xử lý |
|---|---|---|
| Đơn mới | `createdAt DESC, id DESC` | Timestamp có thể trùng. |
| Đơn sát SLA | `packingDeadlineAt ASC, id ASC` | Deadline có thể null. |
| Giao dịch đối soát | `settledAt ASC, id ASC` | Cần mốc settle có thẩm quyền. |
| Search từ khóa | Relevance rồi ID hoặc khóa phụ | Điểm relevance/index có thể đổi. |
| Lịch sử cập nhật | `updatedAt DESC, id DESC` | Bản ghi thay đổi sẽ di chuyển trong tập. |

Sort field phải nằm trong **allowlist**. Không chèn trực tiếp giá trị `sort` của client vào tên cột SQL hay biểu thức truy vấn. Hợp đồng cần quy định chiều, nulls first/last, định dạng và lỗi khi field không được phép.

**Tie-breaker bảo đảm thứ tự xác định tại một thời điểm, không tự tạo snapshot.** Bản ghi đổi `updatedAt`, priority, status hoặc bị xóa giữa các request vẫn có thể xuất hiện/trượt khỏi trang. Với tác vụ đòi quét đủ dữ liệu trong một mốc, cần snapshot hoặc watermark.

## 7. Summary, detail và projection để trả vừa đủ dữ liệu

Một màn hình hiển thị 20 đơn thường chỉ cần mã đơn, thời gian, trạng thái và số tiền. Trả toàn bộ địa chỉ, thông tin nhạy cảm, dòng hàng và lịch sử giao dịch cho mỗi đơn là **overfetching**.

### Một response collection tóm tắt

```http
GET /v1/orders?status=PENDING&sort=-createdAt,-id&limit=2 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "id": "o_303",
      "orderNumber": "WEB-303",
      "createdAt": "2026-11-26T09:30:00Z",
      "status": "PENDING",
      "totalAmount": 420000,
      "currency": "VND",
      "_links": {"self": {"href": "/v1/orders/o_303"}}
    },
    {
      "id": "o_302",
      "orderNumber": "WEB-302",
      "createdAt": "2026-11-26T09:30:00Z",
      "status": "PENDING",
      "totalAmount": 250000,
      "currency": "VND",
      "_links": {"self": {"href": "/v1/orders/o_302"}}
    }
  ],
  "page": {
    "limit": 2,
    "nextCursor": "opaque-example-cursor",
    "hasMore": true
  }
}
```

`_links` và `page` là **schema do API minh họa tự định nghĩa**, không phải format JSON mặc định của HTTP. `nextCursor` là token mờ đục; client **không được giả định cấu trúc nội bộ của token**.

Khi mở đơn, client dùng `GET /v1/orders/o_303` để nhận representation chi tiết với những trường được quyền truy cập. Tách summary khỏi detail giảm băng thông và hạn chế lộ dữ liệu.

### Projection tùy chọn

Một API có thể cho:

```http
GET /v1/orders?status=PENDING&fields=id,orderNumber,status,createdAt&limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

`fields` là quy ước ứng dụng, không phải tham số chuẩn của HTTP. Nếu hỗ trợ, phải định nghĩa:

- Danh sách field cho phép và quyền xem từng field.
- Các field tối thiểu luôn trả để client định danh bản ghi.
- Ý nghĩa khi field bị yêu cầu nhưng không tồn tại.
- Cách response schema thay đổi theo projection.
- Giới hạn số trường và độ sâu quan hệ được mở rộng.

Một endpoint summary cố định có thể dễ bảo trì hơn một hệ thống projection quá linh hoạt. **Không thêm tính linh hoạt vượt nhu cầu consumer**.

## 8. Overfetching và underfetching: tìm điểm cân bằng

**Overfetching:** trả dữ liệu không cần thiết, tăng băng thông, độ trễ và rủi ro riêng tư.

**Underfetching:** trả quá ít, buộc client gửi N+1 request để hoàn thành một màn hình.

| Thiết kế | Lợi ích | Rủi ro |
|---|---|---|
| List chỉ trả ID | Response nhỏ | 20 đơn cần 20 GET để lấy summary. |
| List trả toàn bộ object chi tiết | Ít lần gọi thêm | Body lớn, dễ rò dữ liệu nhạy cảm và khó cache. |
| List summary + item link | Cân bằng UI và tính rõ ràng | Thêm request khi xem chi tiết. |
| `include=items` có giới hạn | Hợp cho màn hình cần dòng hàng | Rủi ro độ sâu, hiệu năng và schema biến thể. |
| Read model chuyên dụng | Tối ưu một quyết định cụ thể | Phải quản lý nhất quán và quyền của nguồn tổng hợp. |

Quy tắc tốt là **trả đủ để consumer quyết định bước tiếp theo**, rồi cho phép tải sâu hơn khi thực sự cần. Trường hợp cần tập dữ liệu lớn hoặc dữ liệu của nhiều service nên được cân nhắc như một tác vụ tổng hợp/đọc riêng.

## 9. Phân trang là một phần của hợp đồng API

Collection có thể chứa hàng triệu bản ghi. API cần công bố **page size, thứ tự, cách đi tiếp, giá trị mặc định, mức nhất quán và xử lý các trang không còn hợp lệ**.

| Mô hình | Tham số minh họa | Phù hợp | Giới hạn |
|---|---|---|---|
| **Offset** | `?limit=20&offset=40` | Tập nhỏ, UI muốn nhảy trang | Offset lớn có thể chậm; thêm/xóa làm dịch trang. |
| **Page number** | `?page=3&pageSize=20` | UI số trang truyền thống | Thường dựa offset; phải định nghĩa trang bắt đầu từ 0 hay 1. |
| **Cursor/keyset** | `?limit=20&cursor=...` | Tập lớn, duyệt tuần tự theo sort xác định | Token gắn filter, sort, quyền; khó nhảy đến trang bất kỳ. |
| **Snapshot + cursor** | `?snapshot=...&cursor=...` | Đối soát hoặc quét tập cố định | Phức tạp hơn và có chi phí/trạng thái/TTL. |
| **Change feed** | `?since=checkpoint` | Đồng bộ thay đổi | Không tương đương danh sách trạng thái hiện tại. |

Các ví dụ `limit=20`, tối đa 100 chỉ là **lựa chọn minh họa**, không phải tiêu chuẩn chung của HTTP. Một hợp đồng có thể định nghĩa:

```text
limit: integer từ 1 đến 100
limit mặc định: 20
sort mặc định: -createdAt,-id
cursor: opaque string do server cấp
```

Không để `limit=0` hoặc giá trị âm mặc nhiên kích hoạt truy vấn không giới hạn. Nếu client yêu cầu vượt giới hạn, nên có validation/error rõ hoặc cơ chế clamp được công bố.

### Metadata của một trang

```json
{
  "items": [],
  "page": {
    "limit": 20,
    "nextCursor": null,
    "hasMore": false
  }
}
```

Collection tồn tại nhưng không có phần tử phù hợp thường trả **`200 OK` với `items: []`**. Không dùng `404` chỉ vì một bộ lọc không tìm thấy bản ghi.

`206 Partial Content` **không phải mã mặc định cho một trang JSON**. Status `206` gắn với HTTP range semantics, còn trang ứng dụng thông thường là `200` cùng metadata do contract quy định.

## 10. Offset: bản ghi có thể lặp hoặc bị bỏ sót

Giả sử trang có 2 đơn:

```text
Thời điểm T1: o_303, o_302, o_301, o_300, o_299

GET ?limit=2&offset=0
→ o_303, o_302
```

Một đơn `o_304` được thêm vào đầu trước lần gọi tiếp:

```text
Thời điểm T2: o_304, o_303, o_302, o_301, o_300, o_299

GET ?limit=2&offset=2
→ o_302, o_301
```

Client nhận lại `o_302`. Nếu một bản ghi ở trang trước bị xóa hoặc rời điều kiện lọc, client cũng có thể bỏ sót một bản ghi. Offset là tọa độ theo **vị trí hiện tại**, không phải theo vị trí vĩnh viễn của một ID.

Offset vẫn có thể phù hợp cho bảng dữ liệu tương đối tĩnh hoặc màn hình chấp nhận refresh. Với danh sách đổi liên tục và user cuộn qua nhiều trang, cần cân nhắc cursor.

## 11. Cursor/keyset: tiếp tục sau vị trí được ghi nhận

Với sort `createdAt DESC, id DESC`, server có thể tạo cursor chứa/ràng buộc tuple của phần tử cuối trang, điều kiện truy vấn và dữ liệu xác minh token.

Trang đầu:

```http
GET /v1/orders?status=PENDING&sort=-createdAt,-id&limit=2 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

```json
{
  "items": [
    {"id":"o_303","createdAt":"2026-11-26T09:30:00Z"},
    {"id":"o_302","createdAt":"2026-11-26T09:30:00Z"}
  ],
  "page": {
    "nextCursor": "opaque-next-page-token",
    "hasMore": true
  }
}
```

Client gọi trang sau với **đúng cursor**, không tự tạo token:

```http
GET /v1/orders?status=PENDING&sort=-createdAt,-id&limit=2&cursor=opaque-next-page-token HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

Một truy vấn keyset tương ứng về mặt logic trong backend có thể là:

```sql
SELECT id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :authorized_tenant
  AND status = :status
  AND (
    created_at < :cursor_created_at
    OR (created_at = :cursor_created_at AND id < :cursor_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
```

**SQL trên là pseudocode minh họa**. Để dùng thật, cần kiểm soát quyền, index, kiểu ID và các filter. `tenant_id` phải được suy ra từ danh tính đã xác thực, không tin tham số do caller tự khai.

### Cursor phải có quy tắc sử dụng

- Token chỉ hợp lệ với filter, sort, phạm vi quyền và tenant nào?
- Có hết hạn không, và lỗi khi hết hạn là gì?
- Server kiểm tra/tạo chữ ký token để chống sửa thế nào?
- Khi client đổi filter trong lúc duyệt, có phải bắt đầu từ trang 1 không?
- Khi tài nguyên đứng tại mốc cursor bị xóa, còn tiếp tục được không?
- Khi quyền caller thay đổi giữa các trang, có kiểm tra lại quyền không?

Cursor là **opaque**; không đặt bí mật không bảo vệ trong token, cũng không coi việc sở hữu cursor là quyền đọc dữ liệu.

### Cursor không tự tạo snapshot

Khi có đơn mới được thêm **trước** vị trí đã duyệt, keyset thường tránh lặp bản ghi do dịch offset. Nhưng một đơn cũ đổi status, đổi sort key, bị xóa hay đổi quyền vẫn có thể bị bỏ sót hoặc xuất hiện ngoài dự kiến. Nếu công việc đòi toàn bộ tập tại cùng một thời điểm, phải dùng **snapshot, watermark hoặc nguồn dữ liệu bất biến**.

## 12. Total count và câu hỏi có cần biết “bao nhiêu tất cả” không

Một UI có thể chỉ cần biết **còn trang tiếp hay không**, chứ không cần chính xác số dòng toàn tập.

| Metadata | Lợi ích | Chi phí và rủi ro |
|---|---|---|
| `hasMore` và `nextCursor` | Phù hợp cuộn vô hạn, đọc thêm nhanh | Không cho biết tổng. |
| `totalCount` chính xác | Hiển thị tổng, số trang nếu cần | Truy vấn đếm có thể đắt và không cùng snapshot với items. |
| `approximateCount` | Hiệu quả với dashboard lớn | Phải ghi rõ xấp xỉ; không dùng để đối soát. |
| Aggregate endpoint | Tính count/tổng tiền theo nhóm | Cần nguồn dữ liệu, mức trễ và định nghĩa phép tính. |
| Export/snapshot | Tập đầy đủ theo mốc đã chốt | Cần xử lý nền và lưu kết quả. |

Nếu `totalCount` có, cần nói **đếm trên filter/quyền nào**, có bao gồm trạng thái đang ẩn không, độ mới và mức bảo đảm nhất quán. Không để thư viện ORM tự thêm một `COUNT(*)` đắt đỏ vào mọi GET chỉ vì response template có chỗ cho total.

## 13. Quyền truy cập và tối thiểu hóa dữ liệu

Lọc theo tenant, kho hoặc danh sách khách được phép phải được thực hiện trong **truy vấn logic trước pagination**. Sai lầm thường gặp:

```text
Lấy 20 đơn toàn hệ thống → lọc quyền tại service/UI → còn 3 đơn
```

Đây không phải “20 đơn gần nhất của người dùng” và có thể làm lộ số lượng hoặc trật tự dữ liệu ngoài quyền. Đúng hơn:

```mermaid
flowchart TD
    A[Request collection] --> B[Xác thực và xác định quyền]
    B --> C[Kiểm tra allowlist filter/sort/projection]
    C --> D[Áp điều kiện tenant và quyền + filter]
    D --> E[Sắp xếp và phân trang]
    E --> F[Chọn trường được phép đọc]
    F --> G[Trả response và metadata điều hướng]
```

Một số trường nhạy cảm không nên được trả, **cũng không nên được dùng làm filter hoặc sort** nếu kết quả đếm/thứ tự có thể tiết lộ chúng. Ví dụ `?customerEmail=...` có thể bị lợi dụng để dò giao dịch của người khác.

Hãy áp dụng:

- Authorization theo đối tượng và tenant, không chỉ kiểm tra token hợp lệ.
- Allowlists cho trường filter/sort/projection, không chuyển chuỗi tùy ý thành SQL.
- Parameter binding, giới hạn độ dài query, số điều kiện và độ phức tạp.
- Rate limit và cơ chế chặn truy vấn quá nặng.
- Data minimization: không gửi địa chỉ/điện thoại nếu bảng chỉ cần mã và trạng thái.
- Không đưa token hay thông tin bí mật vào URL/query string có thể xuất hiện trong log.

Với bộ lọc nhạy cảm hoặc quá phức tạp, một endpoint search dùng POST body có thể thích hợp theo hợp đồng, nhưng POST **không tự có ngữ nghĩa safe/idempotent và caching giống GET**, nên phải công bố rõ hành vi.

## 14. Tính nhất quán và độ mới của tập dữ liệu

Một dashboard có thể chấp nhận dữ liệu trễ vài giây; một quy trình đối soát tiền phải có mốc dữ liệu chốt, không được mất giao dịch.

Phân biệt các nguồn:

- **OMS:** nguồn có thẩm quyền cho trạng thái đơn.
- **Search index:** tối ưu tìm kiếm, có thể nhận event và cập nhật trễ.
- **Analytics warehouse:** phục vụ tổng hợp theo kỳ, có lịch đồng bộ.
- **Replica:** phục vụ đọc, có thể trễ so với primary.

Nếu search index còn hiện đơn `PENDING` dù OMS đã chuyển sang `SHIPPED`, client không được kết luận một thao tác hủy còn hợp lệ chỉ từ dòng hiển thị. **Các lệnh ghi phải xác minh lại trạng thái nghiệp vụ tại nguồn có thẩm quyền.**

Với đối soát, cần xác định:

- Dữ liệu theo `createdAt`, `paidAt` hay `settledAt`?
- Khoảng thời gian dựa trên timezone nào?
- Bản ghi đến muộn có thuộc kỳ này không?
- Có snapshot ID, watermark hoặc checkpoint nào chốt tập kết quả?
- Refund/hủy phát sinh sau thời điểm chốt được phản ánh ở bản báo cáo nào?

Không thể bảo đảm tập kết quả “đầy đủ trong kỳ” chỉ bằng `limit=100` và cursor nếu các bản ghi còn đang xuất hiện trễ hoặc thay đổi nội dung.

### Change feed khác collection paging

Một client muốn đồng bộ **mọi thay đổi** không thể chỉ lặp `GET /orders?sort=-createdAt`: đơn cũ vừa cập nhật và bản ghi bị xóa có thể không được phát hiện. Cần change feed có cursor/checkpoint, version, loại sự kiện và tombstone nếu phù hợp. Chỉ dùng timestamp có thể bỏ sót thay đổi đồng thời có cùng độ chính xác timestamp; cần tie-breaker hay sequence đáng tin.

## 15. HTTP semantics, cache và lỗi truy vấn collection

### Response 200 cho collection rỗng

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [],
  "page": {
    "limit": 20,
    "nextCursor": null,
    "hasMore": false
  }
}
```

`404` thường dùng khi tài nguyên URI đích không tìm thấy, không phải vì filter trả 0 hàng. Tất nhiên, quyền có thể khiến endpoint cố ý không công bố sự tồn tại; điều đó phải theo chính sách bảo mật.

### Các status lỗi điển hình

| Status | Ví dụ | Hành vi client |
|---|---|---|
| `400 Bad Request` | Sort/filter/cursor sai cú pháp | Sửa query hoặc bắt đầu lại phân trang. |
| `401 Unauthorized` | Thiếu hoặc sai xác thực | Xác thực lại. |
| `403 Forbidden` | Không có quyền query hoặc filter nhạy cảm | Không đổi tham số để tìm cách vượt quyền. |
| `404 Not Found` | Collection/route không tồn tại hoặc được che | Kiểm tra URI và quyền. |
| `409 Conflict` | Snapshot/cursor không còn phù hợp theo chính sách API | Làm mới truy vấn. |
| `410 Gone` | Snapshot được xác nhận đã hết thời hạn | Bắt đầu snapshot mới nếu được phép. |
| `422 Unprocessable Content` | Query hợp cú pháp nhưng không hợp lệ theo quy tắc nghiệp vụ | Sửa filter/giới hạn. |
| `429 Too Many Requests` | Query quá thường xuyên | Backoff, tôn trọng `Retry-After` nếu có. |
| `503/504` | Service hoặc gateway chưa sẵn sàng | Retry GET có giới hạn, quan sát trạng thái. |

Với cursor hết hạn, API có thể chọn `400`, `409` hoặc `422` theo hợp đồng; **không có một status bắt buộc chung**. Cần lỗi ổn định và hướng phục hồi, thay vì buộc client giải mã token.

Ví dụ RFC 9457 Problem Details:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-query",
  "title": "Invalid collection query",
  "status": 400,
  "detail": "The requested sort field is not supported.",
  "invalidParams": [
    {"name":"sort","reason":"Use createdAt, updatedAt or orderNumber."}
  ]
}
```

`invalidParams` là extension member tự định nghĩa, không phải trường bắt buộc của RFC 9457.

### Cache và biến thể của truy vấn

GET có thể cache theo quy tắc HTTP, nhưng collection riêng tư thường cần `Cache-Control: private` hoặc `no-store` theo mức độ nhạy cảm. Cache key phải phân biệt query và các biến thể: `status`, `fields`, `limit`, `cursor`, `Accept`, `Accept-Language` khi phù hợp, cùng bối cảnh người dùng/tenant theo thiết kế. `ETag` giúp tái xác thực một biểu diễn, **không tự bảo đảm các trang thuộc cùng snapshot**. Khi đơn đổi status, nhiều cached collections có thể cần invalidation.

## 16. Giới hạn chi phí truy vấn và độ tin cậy

Một collection API cho mọi filter, mọi phép sort và page size vô hạn có thể bị khai thác để tạo truy vấn rất đắt. Cần giới hạn theo nhu cầu đã được xác định.

Một hợp đồng ví dụ:

```text
limit mặc định: 20
limit tối đa: 100
sort được hỗ trợ: createdAt, updatedAt, orderNumber
khoảng thời gian search tối đa: 90 ngày với vai trò tương ứng
độ dài q tối đa: 200 ký tự
cursor: chỉ dùng với filter/sort đã khởi tạo
```

Đây là **thông số giả định**, không phải chuẩn chung. Những giới hạn này giúp backend lựa chọn index và bảo vệ độ trễ. Tránh thực hiện phép đếm toàn tập hoặc sort chưa tối ưu chỉ vì client muốn thêm một trường metadata.

Theo dõi:

- p95/p99 latency theo từng kiểu query, page size thực tế và số lần mở chi tiết sau list.
- Cache hit/miss, CPU/IO, truy vấn count quá đắt và tỷ lệ `429`.
- Cursor lỗi, query bị giới hạn, số bản ghi lặp/bỏ sót trong bài kiểm thử đồng thời.
- Bytes response không cần thiết và số request N+1.
- Độ trễ search/read model so với nguồn có thẩm quyền.

**Hiệu năng tốt phải đi kèm kết quả đúng và an toàn.** Trả 20 đơn toàn hệ thống rồi lọc xuống còn 3 không phải một tối ưu hợp lệ cho tác vụ yêu cầu 20 đơn mà caller được phép xem.

## 17. Khi nào nên có endpoint tổng hợp, export hoặc read model theo tác vụ?

Không nên tạo một URL cho mỗi trang UI, nhưng cũng không nên biến `GET /v1/orders` thành một ngôn ngữ query không giới hạn.

| Nhu cầu | Lựa chọn thường phù hợp |
|---|---|
| Danh sách vài chục bản ghi để thao tác | GET collection với filter/sort/page |
| Xem dữ liệu của một đơn | GET item theo ID |
| Tìm từ khóa và nhiều tiêu chí | Endpoint search với semantics rõ |
| KPI theo nhóm hoặc trạng thái | Aggregate endpoint hoặc read model |
| Xuất toàn bộ dữ liệu đối soát | Export job, snapshot và download |
| Đồng bộ thay đổi liên tục | Change feed/checkpoint |

Ví dụ yêu cầu xuất giao dịch:

```http
POST /v1/order-exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json
Idempotency-Key: export-orders-2026-11-store9

{
  "settledFrom": "2026-11-01T00:00:00Z",
  "settledBefore": "2026-12-01T00:00:00Z",
  "format": "csv"
}
```

Nếu xử lý bất đồng bộ:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json
Cache-Control: private, no-store

{"operationId":"op_901","status":"PENDING"}
```

`Location` làm status URL trong response `202` là **quy ước của API**, không phải cơ chế HTTP bắt buộc cho mọi `202`. Endpoint status phải cho biết tác vụ `PENDING`, `SUCCEEDED` hay `FAILED`; file được tải qua link có quyền và thời hạn lưu được công bố. Nếu POST tạo export đã commit nhưng response mất, idempotency key/operation lookup giúp client không tạo job trùng.

## 18. Mô tả hợp đồng trong OpenAPI

Một bản OpenAPI **3.1 rút gọn**:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    get:
      summary: Danh sách đơn theo quyền và điều kiện
      parameters:
        - in: query
          name: status
          required: false
          schema:
            type: string
            enum: [PENDING, CONFIRMED, SHIPPED]
        - in: query
          name: sort
          required: false
          schema:
            type: string
            enum: ["-createdAt,-id", "createdAt,id"]
            default: "-createdAt,-id"
        - in: query
          name: limit
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - in: query
          name: cursor
          required: false
          schema:
            type: string
          description: Opaque token tied to the original filter, sort and access scope
      responses:
        "200":
          description: Trang kết quả
          content:
            application/json:
              schema:
                type: object
                required: [items, page]
                properties:
                  items:
                    type: array
                    items:
                      type: object
                      required: [id, orderNumber, createdAt, status]
                      properties:
                        id:
                          type: string
                        orderNumber:
                          type: string
                        createdAt:
                          type: string
                          format: date-time
                        status:
                          type: string
                  page:
                    type: object
                    required: [limit, hasMore]
                    properties:
                      limit:
                        type: integer
                      nextCursor:
                        type: [string, "null"]
                      hasMore:
                        type: boolean
        "400":
          description: Query không hợp lệ
        "401":
          description: Chưa xác thực
        "403":
          description: Không có quyền
        "429":
          description: Quá hạn mức
```

Đây là ví dụ **chưa đầy đủ để chạy production**: phải bổ sung security schemes, schema summary chính xác, lỗi chi tiết và tài liệu về consistency, giới hạn, cursor, rate limit. `default` trong schema là annotation; server phải thực thi default đúng theo hợp đồng, không mặc định validator tự điền.

## 19. Kiểm thử collection query qua các tình huống biên

Contract tests phải kiểm tra **đúng tập bản ghi và quyền** bên cạnh status và JSON schema.

| Tình huống | Kỳ vọng |
|---|---|
| User chỉ được xem warehouse A, không gửi filter warehouse | Chỉ nhận dữ liệu warehouse A. |
| User A gửi `warehouseId=B` | Không vượt quyền; từ chối hoặc giới hạn theo contract. |
| Filter `status=PENDING` | Mỗi item thuộc tập hợp lệ ở nguồn theo độ mới cam kết. |
| Timestamp đúng biên `createdFrom`/`createdBefore` | Include/exclude chính xác theo khoảng nửa mở. |
| Không gửi `limit` | Áp default đã công bố. |
| `limit=0` hoặc vượt max | Lỗi hoặc quy tắc xử lý được công bố, không truy vấn vô hạn. |
| Timestamp trùng | Sort có tie-breaker, trả thứ tự xác định. |
| Field sort không hợp lệ | Lỗi có cấu trúc, không sinh SQL tùy ý. |
| Tập kết quả rỗng | `200` + `items: []` với metadata phù hợp. |
| Cursor của filter A dùng cho filter B | Không dùng sai; trả lỗi phục hồi được. |
| Cursor tenant A dùng ở tenant B | Không rò dữ liệu hoặc quyền qua token. |
| Token bị sửa/hết hạn | Không bị chấp nhận như bằng chứng quyền. |
| Thêm một bản ghi ở đầu giữa hai request | Hành vi theo cursor/offset đã cam kết. |
| Bản ghi đổi status/sort key giữa hai request | Không hứa tính snapshot nếu không có; xử lý mức nhất quán rõ. |
| Summary thiếu hoặc thừa trường | UI đủ dữ liệu; không phát tán dữ liệu nhạy cảm. |
| `totalCount` (nếu có) | Đúng phạm vi, filter, quyền và thời điểm cam kết. |
| Hai user khác tenant cùng URL | Shared cache không trộn dữ liệu. |
| Search index trễ | Hành động ghi xác minh lại trạng thái tại nguồn. |
| Export sau mất response | Retry cùng idempotency key không tạo job mới ngoài ý định. |

### Ví dụ curl

```bash
curl -i --max-time 10 \
  -H 'Accept: application/json' \
  -H 'Authorization: Bearer <test_token>' \
  'https://api.example.test/v1/orders?status=PENDING&sort=-createdAt,-id&limit=20'
```

Khi gọi trang tiếp, dùng cách encode query parameter an toàn:

```bash
curl -i --max-time 10 \
  -H 'Authorization: Bearer <test_token>' \
  --get \
  --data-urlencode 'status=PENDING' \
  --data-urlencode 'sort=-createdAt,-id' \
  --data-urlencode 'limit=20' \
  --data-urlencode 'cursor=<opaque_cursor_from_previous_response>' \
  'https://api.example.test/v1/orders'
```

`example.test` chỉ là miền ví dụ. Với môi trường thật, dùng credential test an toàn và đối chiếu kết quả với dữ liệu có chủ đích; `items.length <= limit` chưa đủ chứng minh trả đúng bản ghi hoặc đúng quyền.

## 20. Bài tập tình huống: dashboard và đối soát đơn hàng

Một hệ thống bán lẻ có năm triệu đơn hàng và ba consumer:

- **Nhân viên kho:** 25 đơn `CONFIRMED` của kho mình, ưu tiên hạn đóng gói sớm, cần mã đơn và số kiện.
- **Nhân viên chăm sóc:** tìm bằng số đơn hoặc khách đã được chọn; xem lịch sử 30 ngày và mở chi tiết khi cần.
- **Kế toán:** xuất toàn bộ đơn đã quyết toán trong tháng để đối soát, yêu cầu không thiếu/trùng dữ liệu.

Orders Service là nguồn có thẩm quyền; Search Index chậm vài giây. Một nhóm đề nghị cung cấp `GET /orders?limit=5000000` và cho client tự lọc.

**Hãy trả lời:**

1. Mỗi consumer cần tập bản ghi, trường summary và thứ tự như thế nào?
2. Tác vụ nào dùng GET collection; tác vụ nào dùng lookup, read model hoặc export job?
3. Vì sao GET 5 triệu dòng không đáp ứng tốt yêu cầu đối soát chính xác?
4. Khi hai đơn có cùng hạn đóng gói, cần tie-breaker nào?
5. Offset có thể bị lặp/bỏ sót khi chèn đơn mới ra sao? Cursor giúp gì và còn thiếu bảo đảm gì?
6. Khi Search Index chưa có đơn mới, có thể kết luận đơn không tồn tại không?
7. Phải áp dụng quyền theo kho và tenant ở giai đoạn nào?
8. Nếu client gửi `sort=creditCardNumber` hoặc `limit=100000`, nên xử lý theo contract thế nào?
9. Khi kế toán cần số bản ghi chính xác, `totalCount` có phải đủ để xác minh một bản export không?
10. Nêu ít nhất năm contract tests cho tính đúng, bảo mật và hiệu năng.

**Gợi ý giải quyết:**

- **Kho:** filter `status=CONFIRMED` và kho theo quyền, sort `packingDeadlineAt ASC, id ASC`; trả `id`, `orderNumber`, `packageCount`, `packingDeadlineAt`, `status`; page 25.
- **Chăm sóc:** tìm mã đơn theo phạm vi duy nhất hoặc filter customer/time, trả summary và link GET item theo quyền.
- **Kế toán:** export job có snapshot/checkpoint và thời điểm chốt theo `settledAt`; trả URL theo dõi rồi file kết quả có phân quyền.
- **Phân trang:** offset dễ bị dịch bởi insert/delete. Cursor giảm dịch vị trí nhưng không tự tạo snapshot khi trạng thái và sort key đổi.
- **Độ mới:** không tìm thấy trong Search Index không có nghĩa Orders Service chưa có đơn.
- **Bảo mật:** đặt quyền vào truy vấn logic trước sort/page; không để filter/mã người dùng vượt tenant.
- **Lỗi:** tham số không hợp lệ trả `400` hoặc `422` theo hợp đồng; không cho sort trường bí mật.
- **Đối soát:** cần snapshot hoặc watermark, quy tắc bản ghi đến muộn và dữ liệu cuối cùng, không chỉ một count từ tập đang thay đổi.

Bài tập mở rộng: tạo sáu đơn có hai timestamp trùng, định nghĩa hai trang với `limit=2` và thêm một đơn mới sau trang đầu. Viết ra kết quả offset và cursor; đề xuất cơ chế snapshot cho trường hợp yêu cầu lấy đủ toàn bộ tập.

## 21. Checklist trước khi công bố collection API

- [ ] Có consumer task được mô tả bằng quyết định và mục đích cụ thể.
- [ ] Có định nghĩa tập bản ghi, phạm vi quyền và nguồn có thẩm quyền.
- [ ] Filter và search được phân biệt, có schema, toán tử, default và giới hạn.
- [ ] Khoảng thời gian có timezone, độ chính xác và tính bao gồm rõ.
- [ ] Sort dùng allowlist, có tie-breaker và quy tắc null.
- [ ] Response có summary đủ cho task, không overfetch dữ liệu nhạy cảm.
- [ ] Detail/`include`/projection có quyền và hạn mức.
- [ ] Pagination có default/max, cursor/offset, điều hướng và ngữ nghĩa hết hạn.
- [ ] `totalCount` nếu có phải nói rõ độ chính xác, phạm vi và chi phí.
- [ ] Empty collection khác với tài nguyên không tồn tại; lỗi có dạng ổn định.
- [ ] Cache, ETag, data minimization và quyền tenant được kiểm soát.
- [ ] Query không chứa các biểu thức/SQL tùy ý do client xây dựng.
- [ ] Có giới hạn query cost, rate limit và chỉ số quan sát thực tế.
- [ ] Dữ liệu phục vụ lệnh ghi được xác minh ở nguồn có thẩm quyền.
- [ ] Export và change feed được tách ra khi collection paging không phù hợp.
- [ ] Contract tests bao phủ đồng thời, dữ liệu trễ, cursor, quyền và tương thích.

## 22. Kết luận

**Tập dữ liệu trả về phải phù hợp tác vụ của bên tiêu thụ**, chứ không phải là mọi bản ghi và mọi trường hệ thống có thể truy vấn. Với mỗi collection API, cần làm rõ *bản ghi nào*, *được nhìn bởi ai*, *cần trường gì*, *sắp thứ tự ra sao* và *có thể lấy bao nhiêu ở một lần gọi*.

Filter, search, sort, summary/detail, pagination và metadata là **một phần của hợp đồng giao tiếp**. Offset dễ hiểu nhưng có thể lặp/bỏ sót khi dữ liệu thay đổi; cursor tốt cho việc duyệt theo thứ tự ổn định nhưng không tự bảo đảm snapshot. Với thống kê, đối soát và đồng bộ thay đổi, hãy thiết kế aggregate, export hay change feed có mức nhất quán và mốc dữ liệu phù hợp. Tính đúng, phân quyền, khả năng tương thích và hiệu năng phải được kiểm thử cùng nhau.

**Tài liệu tham khảo:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (GET, URI, status, representation); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (caching); [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) (query và encoding); [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288) (liên kết điều hướng); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (schema query/response).
