# Giảm số lần gọi bằng thiết kế tác vụ và mức độ chi tiết phù hợp

## 1. Một màn hình, 42 request: vấn đề có phải chỉ là mạng?

Giả sử một ứng dụng quản lý kho cần hiển thị **20 đơn hàng cần đóng gói**, mỗi hàng có mã đơn, số kiện, thời hạn và trạng thái. Màn hình còn hiển thị tên người nhận và tên kho.

Một client đang thực hiện:

```text
1 GET /v1/orders?status=READY&limit=20

20 GET /v1/orders/{orderId}/customer
20 GET /v1/orders/{orderId}/warehouse

1 GET /v1/me/permissions

Tổng: 42 HTTP requests để dựng một màn hình.
```

Có thể tối ưu bằng cách mở nhiều request đồng thời, bật HTTP/2 hoặc đặt CDN, nhưng nếu mỗi đơn vẫn cần truy cập hai tài nguyên liên quan, ứng dụng tiếp tục tiêu tốn kết nối logic, CPU, xác thực, log, quota và lượt truy vấn backend. Đây là biểu hiện của một API **quá nhiều lượt trao đổi (*chatty API*)**.

Một nhóm đề xuất giải quyết bằng cách trả toàn bộ dữ liệu của đơn hàng, thông tin khách, kho, hóa đơn, thanh toán và lịch sử giao nhận trong một response cực lớn. Số request giảm, nhưng bytes, độ trễ xử lý, rủi ro lộ dữ liệu và độ phức tạp của server lại tăng.

**Bài toán đúng không phải “làm thế nào để chỉ còn một request bằng mọi giá”, mà là “tạo đúng biểu diễn cần thiết để consumer hoàn tất một tác vụ với tổng chi phí và độ phức tạp phù hợp”.**

Bài này thuộc chương **Hiệu năng, bộ nhớ đệm và sử dụng tài nguyên** của module `INTEGRATION_API_FUNDAMENTALS`. Module xây nền tảng thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**: request–response, dữ liệu trao đổi, HTTP, lỗi, phiên bản, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Những nội dung đó đều xuất hiện khi quyết định gom dữ liệu, chọn mức chi tiết và thiết kế một API hỗ trợ nhiều consumer.

**Sau bài học**, bạn có thể:

1. Nhận diện request waterfall, N+1 requests và **overfetching/underfetching**.
2. Đi từ **tác vụ của consumer** tới biểu diễn summary, detail, projection, expansion và composite phù hợp.
3. Cân nhắc **batch, aggregate/read model, Backend for Frontend (BFF)** và cache mà không biến API thành truy vấn vô hạn.
4. Thiết kế pagination, giới hạn kích thước, quyền theo tài nguyên, semantics lỗi và tính nhất quán khi gộp dữ liệu.
5. Đo tổng độ trễ, byte, backend fan-out và chi phí theo tác vụ thay vì chỉ đếm số request.
6. Kiểm thử tránh dữ liệu chéo tenant, batch partial failure, stale cache và tương thích khi schema thay đổi.

## 2. Bắt đầu từ việc người dùng cần hoàn thành

Không nên thiết kế một collection API chỉ bằng cách ánh xạ các bảng `orders`, `customers`, `warehouses` và `order_items` thành endpoint rồi để mỗi client tự xây lại cùng một màn hình.

Với một consumer, cần làm rõ:

| Câu hỏi | Ví dụ tác vụ đóng gói |
|---|---|
| **Consumer là ai?** | Nhân viên kho thuộc kho được phân quyền |
| **Quyết định cần đưa ra?** | Chọn đơn sắp đến hạn để bắt đầu đóng gói |
| **Tập bản ghi nào?** | Đơn `READY` trong kho được phép, 20 hàng một lần |
| **Độ chi tiết ngay trên danh sách?** | Mã đơn, tên hiển thị đã được phép, số kiện, hạn, trạng thái |
| **Thông tin cần khi mở một hàng?** | Dòng hàng, chỉ dẫn đóng gói, địa chỉ nhận theo quyền |
| **Dữ liệu thay đổi nhanh không?** | Trạng thái và hạn xử lý có thể đổi liên tục |
| **Có cần tổng số chính xác?** | Thường chỉ cần biết còn trang tiếp, không cần COUNT toàn bộ |
| **Điều kiện nhất quán?** | Danh sách có thể hơi trễ; thao tác đóng gói phải xác minh lại |
| **Tải dự kiến?** | Hàng trăm nhân viên refresh, cuộn trang và mở chi tiết |
| **Rủi ro quyền riêng tư?** | Không hiển thị số điện thoại, thanh toán khi không cần |

**Mục tiêu là một tập dữ liệu được thiết kế theo hành động hợp lệ mà client cần làm**, không phải xuất hết những gì service đang sở hữu.

### Ma trận các tác vụ sử dụng cùng dữ liệu

| Tác vụ | Cần dữ liệu gì? | Gợi ý cách giao tiếp |
|---|---|---|
| Danh sách đơn cần xử lý | 20 order summaries, số kiện, tên kho | GET collection với summary phù hợp |
| Mở chi tiết một đơn | Order, item lines, thông tin giao hàng được phép | GET item/detail |
| Tra nhiều ID đã được chọn | 30 order summaries cụ thể | Batch lookup có giới hạn nếu cần |
| Dashboard theo trạng thái | Count/tổng theo nhóm và mốc thời gian | Aggregate/read model |
| Xuất sổ đối soát | Toàn tập kết quả trong kỳ có snapshot | Export job và resource tải kết quả |
| Đồng bộ đơn đã đổi | Các thay đổi sau checkpoint | Change feed/webhook + truy vấn chi tiết nếu cần |
| Thanh toán đơn | Ý định tạo thanh toán và kết quả có thể đối soát | Command API có idempotency, không chỉ gộp GET |

Các hàng khác nhau không nhất thiết có cùng endpoint, cùng schema hay cùng độ mới.

## 3. Vì sao số lần gọi ảnh hưởng hiệu năng?

Mỗi request có thể kéo theo:

- Phần thời gian để request đi từ client tới gateway/service và response quay lại.
- Định tuyến, xác thực, phân quyền, tracing/logging, rate-limit checking.
- Truy vấn database/cache hoặc gọi các upstream khác.
- Mã hóa/giải mã JSON, nén/giải nén và cấp phát bộ nhớ.
- Rủi ro timeout, retry và thay đổi trạng thái giữa nhiều lần gọi.

Một request không đồng nghĩa một round-trip TCP/TLS mới: HTTP/2 hoặc HTTP/3 có thể ghép nhiều HTTP requests lên các kết nối phù hợp. **Tuy nhiên, số thao tác logic phía server và tổng fan-out không tự biến mất nhờ đổi protocol.**

### 3.1. Chi phí theo đường găng, không chỉ cộng số request

Nếu 40 calls **tuần tự**, total latency có thể gần tổng latency của từng call cộng xử lý client. Nếu nhiều call **song song**, elapsed time chịu ảnh hưởng của đường găng, giới hạn concurrency, tail latency và các nút nghẽn chia sẻ.

Ví dụ chỉ để minh họa:

```text
Tình huống A: 20 GET detail chạy tuần tự, mỗi GET 80 ms
→ riêng các GET này có thể tốn khoảng 20 × 80 ms = 1.600 ms

Tình huống B: cùng 20 GET chạy song song giới hạn 5 request
→ tối thiểu nhiều đợt; tổng thời gian không đơn giản là 80 ms

Tình huống C: một GET summary trả đủ trường UI cần
→ giảm số request, nhưng còn phụ thuộc size, DB query và cache
```

**Các con số không phải benchmark thực tế.** Không thể kết luận một composite endpoint nhanh hơn chỉ vì số request giảm; nó có thể thực hiện fan-out 40 upstream calls bên trong.

### 3.2. Mô hình đo tổng chi phí

Một cách nhìn:

```text
Task latency = thời điểm UI có đủ dữ liệu để cho người dùng hành động
             - thời điểm UI bắt đầu tải dữ liệu

Task cost = client/network bytes + API compute + upstream calls
          + DB/IO + cache/storage usage + retry/operational cost
```

Với từng tác vụ, hãy đo cả **thời gian phản hồi ở các percentiles, số requests, bytes, số truy vấn backend, tỷ lệ lỗi và độ mới dữ liệu**, thay vì chỉ báo “giảm 42 còn 1 request”.

## 4. Nhận diện request waterfall và N+1

**N+1 requests** là trường hợp lấy một danh sách gồm N phần tử rồi tiếp tục gọi một hoặc nhiều API cho từng phần tử.

```mermaid
sequenceDiagram
    participant UI as Warehouse UI
    participant API as Orders API
    participant C as Customers API
    UI->>API: GET /orders?limit=3
    API-->>UI: [o1, o2, o3]
    UI->>C: GET /customers/c1
    C-->>UI: customer c1
    UI->>C: GET /customers/c2
    C-->>UI: customer c2
    UI->>C: GET /customers/c3
    C-->>UI: customer c3
    Note over UI,C: 1 list request + N per-item requests
```

Nếu mỗi order còn gọi một warehouse, bài toán thành `1 + 2N`. Khi N tăng cùng page size, số calls tăng tuyến tính dù UI chỉ cần vài trường của các đối tượng liên quan.

### 4.1. Đừng chỉ sửa N+1 ở frontend

Kể cả khi UI nhận một response:

```text
GET /v1/warehouse-work-queue?limit=20
```

backend vẫn có thể âm thầm thực hiện:

```text
1 query orders
20 queries customers
20 queries warehouses
= 41 DB queries
```

Đây là **N+1 database queries** hoặc backend fan-out, không tự hết khi gộp HTTP response. Cần batch lookup, join/read model, dataloader hoặc truy vấn được tối ưu theo nguồn dữ liệu và quyền truy cập.

### 4.2. Đo đúng vị trí

- Client: số HTTP requests, request waterfall, bytes, time-to-interaction.
- Gateway: request rate, tail latency, cache hit, throttling.
- API: request tracing, số downstream calls mỗi request.
- DB: query count, index usage, scanned rows, lock contention.
- Related services: fan-out, p95/p99 và quá tải khi nhiều màn hình mở.

## 5. Mức độ chi tiết (*granularity*) là một quyết định hợp đồng

**Fine-grained API** cung cấp những tài nguyên nhỏ/đơn lẻ, rõ trách nhiệm nhưng client có thể cần nhiều calls. **Coarse-grained API** cung cấp dữ liệu/tác vụ lớn hơn trong một lời gọi, có thể giảm overhead nhưng tăng chi phí và mức độ phụ thuộc.

| Lựa chọn | Lợi ích | Rủi ro |
|---|---|---|
| Endpoint nhỏ theo từng resource | Tái sử dụng, phân quyền và cache theo item rõ | Client cần nhiều round trips |
| Summary collection | Đủ dữ liệu cho danh sách, page size giới hạn | Cần xác định những trường summary hữu ích |
| Item detail | Chi tiết có thể thay đổi độc lập | Chỉ phù hợp khi client đã chọn item |
| Expansion/include có giới hạn | Giảm số calls cho quan hệ thường cần | Body và query complexity có thể tăng |
| Batch lookup | Nhiều item theo ID trong một request | Partial failures, quota theo số item, cache phức tạp |
| Composite endpoint/BFF | Hỗ trợ một workflow cụ thể | Coupling với UI và orchestration nhiều service |
| Aggregate/read model | Trả KPI theo đúng quyết định | Freshness, update lag và consistency |
| Export/asynchronous | Lấy khối lượng lớn mà không giữ HTTP quá lâu | Cần trạng thái, quyền, retention và tải file |

**Không có mức hạt tối ưu cho mọi consumer.** Mục tiêu là ít request **đủ** để thực hiện tác vụ, không phải một siêu endpoint phục vụ tất cả màn hình và mọi dữ liệu.

## 6. Summary và detail: trả đủ cho danh sách, tải sâu khi cần

Một collection chỉ trả `id` và `status` có thể quá nghèo cho UI. Một collection nhúng toàn bộ order lines, notes, thanh toán và địa chỉ lại quá nặng.

### 6.1. Contract cho danh sách

```http
GET /v1/warehouse-work-queue?status=READY&sort=packingDeadlineAt,id&limit=2 HTTP/1.1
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
      "id": "ord_401",
      "orderNumber": "WEB-401",
      "status": "READY",
      "warehouse": {
        "id": "wh_9",
        "displayName": "Kho Quận 7"
      },
      "recipientDisplayName": "Nguyễn A.",
      "packageCount": 2,
      "packingDeadlineAt": "2026-11-27T12:00:00Z",
      "_links": {"self": "/v1/orders/ord_401"}
    },
    {
      "id": "ord_402",
      "orderNumber": "WEB-402",
      "status": "READY",
      "warehouse": {
        "id": "wh_9",
        "displayName": "Kho Quận 7"
      },
      "recipientDisplayName": "Trần B.",
      "packageCount": 1,
      "packingDeadlineAt": "2026-11-27T12:10:00Z",
      "_links": {"self": "/v1/orders/ord_402"}
    }
  ],
  "page": {
    "limit": 2,
    "nextCursor": "opaque-example-token",
    "hasMore": true
  }
}
```

Đây là **schema ứng dụng minh họa**, không phải định dạng bắt buộc của HTTP. Danh sách cung cấp **những trường cần để lựa chọn công việc**, không tự đưa đầy đủ địa chỉ hay thông tin khách nhạy cảm.

### 6.2. Khi mở chi tiết

```http
GET /v1/orders/ord_401 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

```json
{
  "id": "ord_401",
  "orderNumber": "WEB-401",
  "status": "READY",
  "warehouseId": "wh_9",
  "items": [
    {"sku":"sku_19","quantity":2,"packingType":"FRAGILE"},
    {"sku":"sku_31","quantity":1,"packingType":"STANDARD"}
  ],
  "shipping": {
    "recipient": "Nguyễn A.",
    "address": "Địa chỉ chỉ được trả cho người có quyền đóng gói đơn"
  }
}
```

Trong thực tế, trường shipping phải được kiểm tra quyền theo object, tenant và field. Việc hiển thị một giá trị mô phỏng ở đây **không** có nghĩa mọi người đọc summary đều được phép thấy địa chỉ đầy đủ.

### 6.3. Vì sao cách này tốt hơn “trả tất cả”?

Người dùng có thể lướt 100 hàng nhưng chỉ mở chi tiết 3 hàng. Trả 100 full-detail records sẽ chuyển nhiều dữ liệu không bao giờ dùng. Phân tách summary/detail giữ response list nhẹ, giúp cache riêng các thông tin thích hợp và giảm bề mặt lộ dữ liệu.

## 7. Mô hình hóa tài nguyên: khi nào gộp, khi nào tách?

Tài nguyên con độc lập đáng được tách nếu có vòng đời, phân quyền, phiên bản hoặc mục đích truy cập riêng. Nhưng **không phải mỗi field đều cần một endpoint**.

Ví dụ:

```text
GET /v1/orders/ord_401
GET /v1/orders/ord_401/status
GET /v1/orders/ord_401/amount
GET /v1/orders/ord_401/currency
GET /v1/orders/ord_401/customer-name
```

Nếu client luôn cần status, amount và currency để hiển thị một hàng, tách mọi field thành một GET là mức chi tiết quá nhỏ. Các thuộc tính ổn định, liên quan chặt tới representation đơn có thể đi cùng nhau.

Ngược lại:

```text
GET /v1/orders/ord_401
GET /v1/orders/ord_401/shipments/shp_99
GET /v1/orders/ord_401/refunds/ref_17
```

Shipment và refund có thể là resource độc lập vì có workflow, quyền truy cập và trạng thái riêng; không nhất thiết nhúng toàn bộ vào mỗi GET order.

**Nguyên tắc cân bằng:** chọn ranh giới tài nguyên theo ngữ nghĩa nghiệp vụ, rồi cung cấp biểu diễn summary/expansion/composite khi consumer thường cần dữ liệu phối hợp.

## 8. Sparse fieldsets: chỉ lấy những trường thực sự cần

Một API có thể cho phép client yêu cầu một tập field:

```http
GET /v1/orders?status=READY&fields=id,orderNumber,status,packingDeadlineAt&limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

`fields` là **tham số ví dụ do API định nghĩa**, không phải chuẩn mặc định của HTTP.

Lợi ích là giảm **bytes trả về** và tránh client phải nhận dữ liệu dư. Tuy nhiên, nếu backend vẫn fetch toàn bộ relation rồi mới lọc JSON, số DB/upstream calls có thể không giảm.

### Contract cho projection cần trả lời

- Field nào được phép yêu cầu, field nào luôn trả (`id`, `type`, version)?
- `fields` vắng mặt có default là gì?
- Field không có tên trong allowlist bị từ chối hay bị bỏ qua?
- `fields=` (rỗng) có hợp lệ không?
- Người dùng thiếu quyền field thì nhận `403` hay response chỉ loại field theo policy?
- Field path lồng nhau có được hỗ trợ không, sâu đến mức nào?
- Nếu cùng URI nhưng projection khác nhau, cache key và ETag được tính thế nào?
- Việc thêm/bớt field trong bản mặc định có ảnh hưởng client cũ không?

### Đừng biến projection thành cách vượt phân quyền

Client gửi:

```text
fields=id,status,customerPhone,paymentCardDetails
```

Server phải kiểm tra **field-level authorization** và hạn chế dữ liệu nhạy cảm; việc biết tên field hoặc quyền xem order không tự cấp quyền xem mọi thuộc tính.

## 9. Bounded include: giảm round trips cho quan hệ thường cần

Khi client cần order cùng một phần thông tin warehouse, có thể hỗ trợ:

```http
GET /v1/orders/ord_401?include=warehouse HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

Response có thể nhúng summary warehouse thay vì buộc client GET riêng:

```json
{
  "id": "ord_401",
  "status": "READY",
  "warehouseId": "wh_9",
  "warehouse": {
    "id": "wh_9",
    "displayName": "Kho Quận 7"
  }
}
```

**Quy ước `include` không phải tính năng tự có của REST hoặc HTTP.** Nếu hỗ trợ, cần:

1. Allowlist tên quan hệ, ví dụ `warehouse`, `summaryItems`.
2. Giới hạn số expansion và **độ sâu**, không cho vòng tham chiếu vô hạn.
3. Giới hạn số phần tử con, dung lượng response và chi phí truy vấn.
4. Kiểm tra object-level và field-level authorization cho **mọi tài nguyên được nhúng**.
5. Định nghĩa ngữ nghĩa khi relation không tồn tại, không có quyền hoặc upstream tạm lỗi.
6. Tính cache variation và conditional validators theo representation thực.
7. Đo backend fan-out để tránh “giảm GET client, tăng truy vấn server”.

### Vì sao include vô hạn nguy hiểm?

```text
include=customer.orders.items.product.supplier.orders...
```

Một đồ thị dữ liệu có quan hệ vòng hoặc fan-out cao có thể tạo hàng nghìn truy vấn, body cực lớn và bề mặt rò rỉ thông tin. Đừng cho client tùy ý yêu cầu mọi depth/relationship chỉ vì một use case cần thêm tên warehouse.

## 10. Batch lookup: nhiều ID trong một request

Một UI có 30 đơn được chọn và cần cập nhật nhãn trạng thái. Thay vì 30 GET, API có thể cung cấp **batch lookup** trong một lời gọi có giới hạn.

Ví dụ lựa chọn dựa trên `POST` để gửi danh sách ID trong request body:

```http
POST /v1/orders/batch-lookup HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json
Accept: application/json

{
  "ids": ["ord_401", "ord_402", "ord_403"],
  "fields": ["id", "status", "packingDeadlineAt"]
}
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "results": [
    {"id":"ord_401","status":"OK","item":{"id":"ord_401","statusValue":"READY"}},
    {"id":"ord_402","status":"OK","item":{"id":"ord_402","statusValue":"PACKING"}},
    {"id":"ord_403","status":"NOT_AVAILABLE"}
  ]
}
```

Đây là **hợp đồng tự định nghĩa**. `POST` được chọn vì dữ liệu đầu vào có thể dài hơn query string tiện dụng; **POST không tự động là safe/idempotent theo HTTP và caching khác GET**. API cần công bố batch-lookup là thao tác chỉ đọc ở tầng nghiệp vụ và không dựa vào default cache của GET. Với tập ID nhỏ, `GET /orders?ids=...` cũng có thể phù hợp nếu URL/semantics được thiết kế rõ.

### 10.1. Phải định nghĩa giới hạn batch

- Tối đa bao nhiêu ID, tổng body bytes, độ dài ID, số ID trùng?
- Kết quả có giữ thứ tự theo input không?
- Có trả một kết quả cho mỗi input hay chỉ các item tìm thấy?
- Item không tồn tại và item không có quyền có bị phân biệt không?
- Nếu một item lỗi, cả batch thất bại hay chỉ phần đó?
- Server có thể xử lý song song tới mức nào và có timeout tổng bao lâu?
- Quota được tính một batch hay theo **số phần tử/chi phí**?
- Batch có snapshot chung hay mỗi item có thể ở thời điểm khác?

### 10.2. Không để response phản ánh dữ liệu ngoài quyền

Một batch có thể chứa ID của nhiều tenant. Với ID mà caller không được phép đọc, API có thể chọn cùng một trạng thái `NOT_AVAILABLE` như “không tồn tại” để tránh tiết lộ. **Không trả lại item bị cấm** chỉ vì nó nằm giữa những ID hợp lệ.

### 10.3. HTTP 200 và lỗi từng item

Một `200 OK` cho batch-lookup có thể chỉ nói **batch request được xử lý thành công theo schema**, không có nghĩa mọi item thành công. Dùng `results[]` chứa status theo item theo contract là một lựa chọn rõ. `207 Multi-Status` thuộc hệ sinh thái WebDAV, **không phải mã bắt buộc cho mọi batch API**; không sử dụng chỉ vì trong batch có nhiều kết quả nếu chưa thiết kế và tài liệu hóa semantics.

## 11. Batch write phức tạp hơn batch read

Gộp 10 GET chỉ đọc thường khác bản chất so với gộp 10 lệnh cập nhật tồn kho.

Ví dụ:

```http
POST /v1/stock-adjustment-batches HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: stock-adjust-batch-771
Content-Type: application/json

{
  "adjustments": [
    {"sku":"sku_19","delta":-2},
    {"sku":"sku_31","delta":-1}
  ]
}
```

Trước khi chọn batch write, phải định nghĩa:

- **Atomicity:** tất cả cùng thành công hoặc từng item có thể thành công riêng?
- **Authorization:** caller có quyền với mỗi SKU/kho không?
- **Validation:** một item sai làm cả batch lỗi hay chỉ item đó?
- **Concurrency:** cùng SKU có bị update đồng thời từ batch khác không?
- **Idempotency:** retry sau timeout có lặp trừ tồn kho không?
- **Ordering:** thứ tự item có ảnh hưởng kết quả không?
- **Status/recovery:** client tìm lại outcome từng item thế nào sau mất response?
- **Giới hạn:** batch quá lớn có lock lâu, transaction nặng hoặc timeout không?

### 11.1. Hai kiểu semantics khác nhau

| Kiểu batch | Ngữ nghĩa | Hệ quả |
|---|---|---|
| **Atomic all-or-nothing** | Một transaction/điều phối phù hợp; nếu lỗi không commit item nào trong phạm vi bảo đảm | Dễ suy luận nhưng có thể tăng lock và chi phí; không dễ atomic xuyên các hệ thống |
| **Partial success** | Một số item được commit, số khác thất bại | Phải trả kết quả theo item, hỗ trợ đối soát và retry không tạo tác động trùng |

**Đừng quảng cáo một batch là atomic nếu nó gọi nhiều dịch vụ bên ngoài không có distributed transaction phù hợp.** Khi không thể atomic, phải công bố partial effects và cách client phục hồi.

### 11.2. Idempotency phải gắn với ý định batch

Nếu batch đã commit item đầu nhưng response mất, client gửi lại với key khác có thể trừ tồn kho lần hai. Cần idempotency key/fingerprint cho toàn batch hoặc ID từng item theo hợp đồng, cùng result store và cơ chế đối soát khi lỗi giữa chừng.

## 12. Composite endpoint và Backend for Frontend (BFF)

Một dashboard thường cần dữ liệu từ nhiều bounded context:

```text
Orders Service: đơn cần xử lý
Warehouse Service: tên kho/khả năng tiếp nhận
Permissions Service: thao tác user được phép
```

Thay vì frontend gọi từng service qua mạng, một **composite endpoint hoặc BFF** có thể gom kết quả cần thiết cho một tác vụ:

```http
GET /v1/warehouse-dashboard?warehouseId=wh_9&limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

```json
{
  "workQueue": [
    {
      "orderId": "ord_401",
      "orderNumber": "WEB-401",
      "deadlineAt": "2026-11-27T12:00:00Z",
      "packageCount": 2
    }
  ],
  "warehouse": {
    "id": "wh_9",
    "displayName": "Kho Quận 7"
  },
  "capabilities": {
    "canStartPacking": true
  },
  "generatedAt": "2026-11-27T09:00:00Z"
}
```

**BFF** thường phục vụ nhu cầu của một nhóm client (web/mobile), nhưng không nên chỉ sao chép mọi field của màn hình vào một endpoint thay đổi từng tuần mà không có chiến lược versioning/ownership.

### 12.1. Ai sở hữu ý nghĩa của dữ liệu?

Một BFF có thể *compose* dữ liệu; việc đổi trạng thái đơn và phân quyền nghiệp vụ vẫn nên thuộc **dịch vụ có thẩm quyền**. Không để BFF trở thành “source of truth” chỉ vì nó ghép nhiều response.

### 12.2. Backend cần tránh N+1

BFF phải dùng các API batch, aggregate hoặc read model được hỗ trợ; nếu nó thực hiện 1 + 2N upstream GET, số request của mobile giảm nhưng load phía sau chưa giảm.

### 12.3. Composite không đồng nghĩa mọi trường lấy tại cùng một thời điểm

Orders và Warehouse có thể đọc từ các snapshot/replica khác nhau. Field `generatedAt` chỉ nói response được tạo khi nào, **không tự chứng minh toàn bộ phần dữ liệu cùng snapshot**. Nếu nghiệp vụ cần nhất quán mạnh, phải thiết kế cơ chế cụ thể hoặc công bố độ mới theo từng nguồn.

## 13. Aggregate và read model cho câu hỏi cần kết quả tổng hợp

Một dashboard quản lý chỉ cần:

```text
Hôm nay có bao nhiêu đơn READY?
Có bao nhiêu đơn trễ SLA?
Tổng số kiện cần đóng gói theo kho?
```

Thiết kế kém:

```text
GET /orders?limit=10000
→ Client tải toàn bộ 10.000 đơn rồi tự count, group và sum.
```

Thiết kế theo tác vụ:

```http
GET /v1/warehouse-metrics?warehouseId=wh_9&from=2026-11-27T00%3A00%3A00Z&before=2026-11-28T00%3A00%3A00Z HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

```json
{
  "warehouseId": "wh_9",
  "asOf": "2026-11-27T09:00:00Z",
  "metrics": {
    "readyOrders": 84,
    "overdueOrders": 7,
    "packagesToPack": 121
  }
}
```

Aggregate/read model có thể dùng index, materialized view hoặc pipeline theo sự kiện. Nó giảm bytes và số lần truy vấn client, nhưng cần định nghĩa:

- **Nguồn có thẩm quyền** và cách dữ liệu được tổng hợp.
- Bộ lọc thời gian, timezone và ranh giới include/exclude.
- Độ trễ cập nhật tối đa/cam kết phù hợp.
- Phạm vi tenant/quyền khi tính count.
- Cách xử lý các bản ghi cập nhật muộn, bị hủy hoặc đổi trạng thái.
- Sự khác nhau giữa số liệu ước tính và số liệu chính xác phục vụ đối soát.

**KPI hiển thị nhanh không thay thế ledger/snapshot được chốt** khi cần chính xác tài chính.

## 14. Search, filter và pagination giúp client không phải gọi lại hàng loạt

Một client cần “20 đơn có deadline gần nhất của kho wh_9” không nên tải 500 đơn rồi lọc tại máy.

```http
GET /v1/orders?status=READY&warehouseId=wh_9&sort=packingDeadlineAt,id&limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

Server cần áp:

1. Authentication và **authorization scope** (tenant/kho/tài nguyên).
2. Filter theo yêu cầu được cho phép.
3. Sort theo allowlist với tie-breaker ổn định.
4. Pagination theo contract, **sau khi đã áp quyền**.
5. Summary fields phù hợp.
6. Metadata điều hướng, như `hasMore`/`nextCursor`.

### 14.1. Page size là giới hạn, không phải đòn bẩy vô hạn

Đặt `limit=100000` có thể giảm số HTTP requests nhưng tăng bộ nhớ, query latency, tải mạng và nguy cơ timeout. Chọn page size theo hành vi consumer và SLO, có default/max rõ; với tập lớn nên dùng cursor/snapshot/export tùy mục đích.

### 14.2. Cursor không tự tạo snapshot

Cursor/keyset hỗ trợ duyệt theo vị trí được ghi nhận, giảm vấn đề offset dịch khi có insert/delete, nhưng dữ liệu đổi status/sort key vẫn có thể trượt giữa trang. Với nhu cầu **đọc toàn bộ tập chính xác theo một mốc**, cần snapshot hoặc nguồn dữ liệu có checkpoint.

### 14.3. Không mặc định cần totalCount chính xác

Infinite-scroll UI có thể chỉ cần `hasMore`. Một câu `COUNT(*)` trên tập rất lớn hoặc nhiều quyền có thể đắt; nếu báo total, phải định nghĩa scope, thời điểm và độ chính xác.

## 15. Cache giảm lượt gọi thực sự đến origin

Nếu client lặp lại cùng GET cho dữ liệu không đổi, cache hợp lệ có thể giảm request đến backend. Nhưng **cache không thay thế thiết kế response đúng tác vụ**: một file JSON 10 MB được cache vẫn cần tải/giải mã nếu client không có bản local phù hợp.

Có hai kịch bản cần phân biệt.

### 15.1. Fresh cache: có thể không cần network request

Server công bố một phản hồi công khai có thể tái sử dụng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
ETag: "catalog-v17"

{"items":[{"sku":"sku_19","name":"Hộp đựng A"}]}
```

Trong cửa sổ freshness và nếu request/cache key phù hợp, cache có thể phục vụ representation mà không gọi origin. Đây là ví dụ **catalog công khai**; không được sao chép chính sách public này sang dữ liệu riêng tư của người dùng.

### 15.2. Revalidation: giảm bytes, có thể không giảm số HTTP calls

Khi cache stale, client có thể gửi:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v17"
```

Nếu representation chưa đổi và điều kiện hợp lệ:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v17"
Cache-Control: public, max-age=300
```

Client/cache dùng representation đã lưu, giảm bytes download. Nhưng vẫn có một request tới server để tái xác thực, nên **304 chủ yếu giảm băng thông và body processing, không tự giảm số lượt HTTP gửi đi**.

### 15.3. No-cache khác no-store

- `Cache-Control: no-store`: cache không được lưu request/response theo quy tắc directive; phù hợp khi không muốn giữ nội dung nhạy cảm.
- `Cache-Control: no-cache`: cache **có thể lưu** nhưng phải xác minh với origin trước khi sử dụng lại representation.
- `Cache-Control: private`: response dành cho private cache, không dùng bởi shared cache theo semantics.
- `max-age`: chỉ thời gian freshness theo quy tắc HTTP caching.

Tên `no-cache` dễ gây nhầm: nó **không có nghĩa “cấm lưu vào cache”**. Nếu muốn bảo vệ dữ liệu nhạy cảm, hãy chọn directive và chính sách truy cập phù hợp.

## 16. Cache key, quyền truy cập và biến thể dữ liệu

Hai request:

```text
GET /v1/orders?status=READY&limit=20
GET /v1/orders?status=SHIPPED&limit=20
```

không trả cùng representation. Nếu thêm `fields` hoặc `include`, response cũng có thể khác. Cache key phải phản ánh các thành phần ảnh hưởng dữ liệu:

- URI và query như filter, sort, page/cursor, fields, include.
- Những request headers làm biến thể representation theo `Vary`, như `Accept-Language` khi được công bố.
- Phạm vi user, app, tenant và authorization theo cache design.
- Phiên bản dữ liệu/representation khi dùng validator.
- Chính sách thu hồi/invalidating khi quyền hoặc dữ liệu thay đổi.

### Rủi ro cross-tenant cache

Một cache dùng chỉ `GET /v1/orders?limit=20` làm key nhưng bỏ qua tenant có thể phục vụ danh sách của tenant A cho tenant B. Đây là rò dữ liệu nghiêm trọng, dù status code đều là 200 và ứng dụng đã xác thực.

Response chứa thông tin riêng thường cần `Cache-Control: private` hoặc `no-store` theo sensitivity; shared cache có quy tắc riêng với request có `Authorization` theo RFC 9111. **Không mặc định cache sẽ tự phân vùng đúng tenant nếu cấu hình key hoặc headers sai.**

### ETag cũng cần theo representation

`ETag` của list summary với `fields=id,status` không được giả định có cùng ý nghĩa với representation có `include=customer`. Nếu representation khác, validator/conditional request phải phản ánh sự khác biệt theo HTTP caching semantics.

## 17. Tránh request trùng cùng lúc: coalescing và client cache

Một UI có ba widget đều cần profile người dùng hiện tại. Nếu mỗi widget tự gửi:

```http
GET /v1/me/profile HTTP/1.1
```

ngay lúc render, server có thể nhận ba request giống hệt trong cùng vài mili-giây.

**Request coalescing/in-flight deduplication** cho phép nhiều consumer trong cùng ứng dụng chờ **một promise/request chung** khi cùng credential, URI, method và tham số có ngữ nghĩa tương đương.

```text
Widget A ─┐
Widget B ─┼── shared in-flight GET /me/profile ──> API
Widget C ─┘
```

Cần kiểm soát:

- Không trộn request của **hai user/tenant/token context khác nhau**.
- Caller hủy một widget không nhất thiết phải hủy request chung khi widget khác còn cần.
- Failure retry cần dùng chung chính sách, không để mỗi subscriber retry riêng tạo bão.
- Cache invalidation khi profile hoặc quyền thay đổi.
- Không giữ response chứa PII quá thời gian policy.

Coalescing giảm request trùng **trên cùng client/app instance**; nó khác HTTP cache liên tầng và không tự tối ưu DB queries của backend.

## 18. BFF và GraphQL không tự loại bỏ backend fan-out

Một số ứng dụng dùng GraphQL để client mô tả đúng trường cần lấy, hoặc BFF để kết hợp nhiều REST resources. Những mô hình này **có thể** giảm calls giữa client và API gateway, nhưng còn ba rủi ro:

1. Resolver BFF/GraphQL thực hiện **N+1 queries** theo từng item.
2. Query động có thể yêu cầu quá sâu/quá nhiều relation.
3. Authorization theo object/field bị bỏ qua vì service tin rằng gateway đã xác thực.

### Ví dụ một query có thể tốn rất nhiều truy vấn

```graphql
query WarehouseQueue {
  orders(status: READY, limit: 20) {
    id
    orderNumber
    warehouse { displayName }
    items { sku quantity }
  }
}
```

Một HTTP request GraphQL không có nghĩa một DB query. Muốn hiệu quả phải thiết kế batch resolvers/dataloaders, query cost/depth limits, phân quyền từng object và có metrics backend.

### Khi nào không cần BFF/GraphQL?

Nếu một GET collection summary đã đáp ứng tốt tác vụ và các client khác dùng chung, thêm một lớp orchestration có thể chỉ tạo thêm latency, điểm lỗi và chi phí vận hành. **Độ phức tạp kiến trúc phải tương xứng lợi ích đo được**.

## 19. Tối ưu tổng số request nhưng không tạo response “khổng lồ”

Gộp dữ liệu có một **đường cong chi phí**:

| Mức gộp | Kết quả mong muốn | Rủi ro |
|---|---|---|
| Quá nhỏ | Tài nguyên riêng rõ ràng | Network/request overhead lớn, waterfall |
| Vừa đủ theo task | Ít calls, response vừa phải | Cần thống nhất summary/relations |
| Quá lớn | Có vẻ “one-shot” | Overfetch, memory spike, timeout, parser CPU, quyền phức tạp |
| Không giới hạn | Client tùy yêu cầu đồ thị/tập bản ghi | DoS/chi phí không kiểm soát, khó SLA |

Có thể đặt:

- Default/max page size.
- Max batch items và tổng bytes.
- Max include depth/relationship count.
- Max response bytes hoặc tối đa tài nguyên liên quan.
- Max query cost và thời gian xử lý.
- Bounded concurrency tới downstream.
- Deadline ở mỗi hop và toàn request.

Nếu dữ liệu thực sự rất lớn, giải pháp không phải nâng `limit` vô hạn, mà là **streaming/export job/checkpoint** có kiểm soát.

## 20. Độ mới và nhất quán khi kết hợp dữ liệu

Một API composite có thể trả:

```json
{
  "order": {
    "id": "ord_401",
    "status": "READY",
    "asOf": "2026-11-27T09:00:00Z"
  },
  "inventory": {
    "sku": "sku_19",
    "availableQuantity": 7,
    "asOf": "2026-11-27T08:59:50Z"
  }
}
```

Các thành phần có thể đến từ **hai hệ thống hoặc hai cache với độ trễ khác nhau**. Gom chúng vào một JSON không tự tạo **một transaction/snapshot chung**.

Một số lựa chọn:

- **Eventual consistency:** công bố độ trễ và mốc `asOf` nếu phù hợp.
- **Read-your-writes** cho những tác vụ cần thấy cập nhật vừa thực hiện.
- **Snapshot/watermark:** với báo cáo hoặc quét toàn tập.
- **Authority check trước lệnh ghi:** UI summary có thể stale; service sở hữu nghiệp vụ kiểm tra version/trạng thái lại.
- **ETag/If-Match:** kiểm soát cập nhật tránh lost update; không xem cache freshness là khóa đồng thời.

### Một màn hình có thể chấp nhận dữ liệu trễ, lệnh nghiệp vụ thì không

Danh sách đơn có thể hiển thị `READY` từ read model chưa đồng bộ, nhưng `POST /orders/ord_401/start-packing` cần xác minh trạng thái và quyền trên **nguồn có thẩm quyền**; không thực hiện chỉ dựa vào snapshot mà UI đã đọc vài giây trước.

## 21. Khi không nên gộp nhiều thao tác

Giảm request không được làm mất những ranh giới nghiệp vụ quan trọng:

- **Các thao tác có quyền khác nhau:** xem đơn và xem dữ liệu thanh toán nhạy cảm không nên luôn trả chung.
- **Các phần có độ mới khác nhau:** catalog tĩnh cache lâu, tồn kho thay đổi nhanh; gộp có thể làm mất hiệu quả cache.
- **Các phần có vòng đời khác nhau:** upload file, status job và kết quả báo cáo cần trạng thái/retention riêng.
- **Các thao tác ghi có side effect độc lập:** tạo đơn, thanh toán, giao hàng không nên biến thành một “mega POST” nếu không có workflow/compensation rõ.
- **Dữ liệu không thường được dùng cùng nhau:** tải dư tất cả quan hệ sẽ tăng overfetch.
- **Các nguồn ngoài có độ tin cậy kém:** composite chờ đồng bộ tất cả upstream có thể biến một lỗi nhỏ thành thất bại toàn màn hình.

Một API có thể trả **summary tối thiểu** cho màn hình chính và **link đến tài nguyên riêng** cho bước phụ. Tách có chủ ý đôi khi tốt hơn gộp.

## 22. Lỗi từng phần và tổng hợp từ nhiều nguồn

Một composite endpoint gọi Orders, Warehouse và Permissions. Nếu Warehouse API tạm chậm, server phải quyết định:

- Trả lỗi toàn bộ?
- Trả order list nhưng bỏ warehouse display name?
- Trả giá trị đã cache cùng metadata độ mới?
- Trả một trạng thái `partial` có thông tin rõ về phần thiếu?

**Không dùng giá trị giả như một kết quả chính xác nếu source thất bại.**

Một response **partial success theo hợp đồng riêng** có thể:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {"id":"ord_401","status":"READY"}
  ],
  "meta": {
    "completeness": "PARTIAL",
    "unavailableSections": ["warehouseDisplayNames"]
  }
}
```

Ở đây `200` là lựa chọn vì **request composite được trả bằng schema có thể diễn giải**, trong khi một phần dữ liệu bị thiếu đã được công bố bằng `completeness`. Một API khác có thể chọn thất bại toàn bộ nếu dữ liệu thiếu làm kết quả không sử dụng được; phải nêu rõ ranh giới.

**Không dùng `206 Partial Content` cho partial JSON theo nghĩa nghiệp vụ.** `206` có semantics HTTP range; `207 Multi-Status` không phải chuẩn bắt buộc cho composite/batch ngoài bối cảnh được thiết kế.

### 22.1. Fallback phải an toàn

Nếu Permissions Service bị timeout, **không mặc định `canStartPacking=true`**. Có thể chọn fail closed, không hiển thị nút hành động hoặc để API nghiệp vụ quyết định lại. Dữ liệu mô tả (tên kho) có thể có fallback khác dữ liệu quyết định quyền.

### 22.2. Timeouts và bulkhead

Composite nên có deadline và giới hạn concurrency tới upstream, tránh chờ vô hạn hoặc mở quá nhiều calls. Một source chậm không được chiếm hết pool khiến tất cả request khác bị kẹt. Retry nhiều tầng có thể gây khuếch đại tải; áp retry budget riêng.

## 23. Tác vụ dài: dùng async export thay vì tải mọi trang bằng client

Một bộ phận kế toán cần xuất **hàng triệu giao dịch** theo kỳ. Không nên để browser gọi hàng chục nghìn trang rồi ghép CSV nếu yêu cầu là dữ liệu đầy đủ, có mốc và kiểm toán.

Một giao thức có thể là:

```http
POST /v1/order-exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: export-orders-tenant9-2026-11-v1
Content-Type: application/json

{
  "settledFrom": "2026-11-01T00:00:00Z",
  "settledBefore": "2026-12-01T00:00:00Z",
  "format": "csv"
}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json
Cache-Control: private, no-store

{"operationId":"op_901","state":"QUEUED"}
```

Sau đó client poll status hoặc nhận webhook, tải file khi sẵn sàng.

**Async job không mặc định giảm tổng số HTTP requests**: polling có thể tạo nhiều calls. Nó giảm việc kéo dài một request, tách tải xử lý khỏi UI và cho phép snapshot/download phù hợp. Polling phải có backoff, rate limit và trạng thái bền vững. Với response mất sau POST, dùng idempotency key ổn định để không tạo job trùng.

## 24. Đừng đánh đổi quyền và an toàn để giảm số calls

Một request gộp nhiều tài nguyên có thể vượt các ranh giới quyền:

```text
GET /v1/orders?include=customers,payments,attachments
```

Caller được đọc order summary **không tự được đọc payment information, attachment hay dữ liệu của người khác**. Khi gộp, server phải kiểm tra quyền đối với **từng tài nguyên và field được nhúng**.

### 24.1. Các yêu cầu bảo mật trọng tâm

- Authentication và authorization theo app/user/tenant.
- BOLA protection cho mọi ID trong batch/relationship.
- Field-level authorization đối với thông tin cá nhân và tài chính.
- Cache partition/private/no-store phù hợp; không dùng một key shared cho nhiều tenant.
- Không trả toàn bộ PII chỉ để “phòng khi UI cần”.
- Giới hạn độ sâu, batch size, query cost và bytes trả.
- Rate limit dựa trên **chi phí** thay vì chỉ một count cho mọi batch.
- Chống truy vấn SQL, filter/sort/fields tùy ý từ client.
- Audit những tác vụ export/batch nhạy cảm.
- Bảo vệ token, URLs, traces và log trước việc lộ dữ liệu.

**Một response gộp càng nhiều dữ liệu càng cần chính sách quyền và kiểm soát truy cập chặt chẽ**, không thể bỏ qua vì nó “nhanh hơn”.

## 25. Khi thay đổi API để giảm calls, tương thích có thể bị ảnh hưởng

Một API ban đầu chỉ có item/detail endpoints. Nhóm sau đó thêm summary collection hoặc composite endpoint để đáp ứng client mới. Đây có thể là thay đổi bổ sung tương thích, nhưng cần xem xét:

- Client cũ có tiếp tục dùng endpoint cũ không?
- Response default có bị thêm/loại field hoặc đổi kiểu không?
- Nếu chuyển từ detail sang summary, những trường cũ có bị mất?
- `include` có thay đổi ngữ nghĩa khi quan hệ mới được bổ sung?
- Batch lookup có thay đổi thứ tự, cách xử lý item không tồn tại hoặc lỗi partial?
- Cache headers/ETags/TTL thay đổi có ảnh hưởng độ mới mà consumer kỳ vọng?
- Read model mới có độ trễ khác nguồn dữ liệu cũ không?
- Error contract có phân biệt toàn bộ thất bại với thành phần lỗi không?
- Rate-limit policy có thay đổi quota khi một request chứa nhiều item không?

**Không ép client cũ gửi một “mega response”** chỉ vì muốn tái sử dụng endpoint cho client mới. Có thể công bố endpoint/representation mới có version hoặc opt-in, giữ hợp đồng cũ tới khi migration hoàn tất.

## 26. Các chỉ số hiệu năng cần đánh giá theo tác vụ

Một thí nghiệm trước/sau cần đo trong điều kiện tải tương đương.

| Chỉ số | Vì sao quan trọng? | Cảnh báo |
|---|---|---|
| **Requests per completed task** | Số calls thật để user hoàn thành thao tác | Giảm calls nhưng vẫn thiếu dữ liệu nên phải reload |
| **Time to useful UI** | Khi người dùng có thể hành động | API p50 nhanh nhưng màn hình vẫn đợi nguồn phụ |
| **p95/p99 task latency** | Tail latency và waterfall nhiều services | Một upstream chậm kéo cả composite |
| **Bytes transferred/task** | Băng thông, chi phí mobile | One-shot response tăng từ 50 KB lên 5 MB |
| **Backend calls/task** | Fan-out ẩn phía API | UI 1 request nhưng backend vẫn 100 queries |
| **DB queries and scanned rows** | Hiệu quả read model/join/index | Query gộp tạo full table scan |
| **Cache hit/revalidation rate** | Cache có thực giảm origin tải không | 304 giảm bytes nhưng request count chưa giảm |
| **Error/partial success rates** | Chất lượng API dưới lỗi upstream | Một lỗi phụ biến mọi request thành 503 |
| **Tenant quota consumption** | Công bằng và chống lạm dụng | Batch 1000 ID được tính như 1 request miễn phí |
| **Memory/CPU per response** | Giải mã JSON, serialization, compress | File lớn gây GC pause, OOM |
| **Freshness and correctness** | Đúng nghiệp vụ, đặc biệt khi read model trễ | UI báo READY nhưng source đã SHIPPED |
| **Security findings** | Dữ liệu được trả đúng quyền | Tăng field/relations làm lộ PII |

### 26.1. Benchmark ví dụ: không diễn giải số liệu ngoài phạm vi đo

Giả sử một thử nghiệm nội bộ trên **cùng tập dữ liệu, cùng mức tải**, thu được:

| Chỉ số | Thiết kế cũ | Thiết kế mới |
|---|---:|---:|
| Calls từ UI để tải danh sách 20 đơn | 42 | 2 |
| Backend database queries trên một tác vụ | 41 | 5 |
| Response bytes tổng | 180 KiB | 55 KiB |
| Thời gian render p95 | 1.200 ms | 520 ms |
| CPU trung bình của endpoint | 15 ms | 35 ms |

Đây là **số liệu giả định để thực hành**, không phải benchmark phổ quát. Kết quả có thể cho thấy cải thiện client latency/bytes dù CPU endpoint mới tăng do có composition. Cần quyết định theo SLO, tổng tải, chi phí và correctness, không chỉ theo một cột đẹp nhất.

### 26.2. Đo cả khi cache lạnh và cache ấm

Một dashboard có thể tải rất nhanh khi cache warm, nhưng chậm khi cache miss hàng loạt sau deploy/TTL hết hạn. Test cache warm, cold, thundering herd và khi một upstream bị lỗi để đánh giá tính ổn định.

## 27. Hợp đồng mẫu OpenAPI 3.1: danh sách theo tác vụ

Một bản OpenAPI rút gọn để mô tả response summary và phân trang:

```yaml
openapi: 3.1.0
info:
  title: Warehouse Work Queue API
  version: 1.0.0
paths:
  /v1/warehouse-work-queue:
    get:
      summary: Danh sách công việc đóng gói theo quyền
      description: >
        Returns bounded order summaries for the authenticated caller.
        Scope and resource authorization are applied before pagination.
      parameters:
        - in: query
          name: status
          required: false
          schema:
            type: string
            enum: [READY, PACKING]
            default: READY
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
      responses:
        "200":
          description: Một trang summary theo quyền
          content:
            application/json:
              schema:
                type: object
                required: [items, page]
                properties:
                  items:
                    type: array
                    items:
                      $ref: "#/components/schemas/WorkItemSummary"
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
          description: Filter/cursor không hợp lệ
        "401":
          description: Chưa xác thực
        "403":
          description: Không có quyền
        "429":
          description: Quá hạn mức
components:
  schemas:
    WorkItemSummary:
      type: object
      required:
        - id
        - orderNumber
        - status
        - packageCount
        - packingDeadlineAt
      properties:
        id:
          type: string
        orderNumber:
          type: string
        status:
          type: string
          enum: [READY, PACKING]
        packageCount:
          type: integer
          minimum: 0
        packingDeadlineAt:
          type: string
          format: date-time
        warehouse:
          type: object
          properties:
            id:
              type: string
            displayName:
              type: string
```

**Đây là ví dụ đào tạo, chưa đủ production.** Cần security schemes, quy tắc quota, error body, tối đa response bytes, sort/tie-breaker và cursor scope, schema đầy đủ, caching/ETag policy và cam kết độ mới. Default trong schema là phần mô tả; server phải thực hiện đúng default chứ không tự giả định validator sẽ điền.

### Hợp đồng văn bản cần bổ sung

1. Bên tiêu thụ nào và task nào được hỗ trợ.
2. Trường summary có chủ đích và liên kết lấy detail.
3. Filter/sort/cursor/page size có semantics, giới hạn và tính nhất quán.
4. Những relations nào được nhúng, nguồn/độ mới, partial failure behavior.
5. Phạm vi quyền ở từng field, tenant và batch item.
6. Cache directives, private/shared handling, invalidation, ETag variation.
7. Quota tính theo request và chi phí dữ liệu.
8. Hành vi khi schema thay đổi/version mới được giới thiệu.

## 28. Ma trận kiểm thử hợp đồng và chi phí

Các bài test phải xác minh **giảm chi phí nhưng không làm sai dữ liệu và quyền**.

| Tình huống | Kỳ vọng |
|---|---|
| List 20 đơn trong kho được phép | Summary đủ cho UI; không cần N GET để hiển thị trường cơ bản |
| Mở một đơn | Chỉ tải chi tiết đơn được chọn, không tải 20 details từ trước |
| Page có timestamp trùng | Sort/tie-breaker xác định, điều hướng theo cursor đúng |
| Không gửi limit | Áp default; không tải toàn tập |
| limit quá max | Từ chối/clamp theo hợp đồng; không OOM |
| Chỉ còn 3 đơn hợp lệ | Trả 3 đúng quyền, không lấy 20 toàn hệ thống rồi lọc |
| Tenant A/B cùng query URL | Không trộn dữ liệu do cache hoặc query authorization |
| Một user không có quyền customer phone | Không lộ field qua include/projection/detail |
| Include relation không được hỗ trợ | Lỗi rõ; không tự mở rộng graph |
| Include depth/count quá giới hạn | Chặn trước query cost bùng nổ |
| 20 orders, cùng warehouse ID | Backend batch/join, không truy vấn warehouse 20 lần |
| Batch 30 IDs hợp lệ | Một response bounded với item mapping đúng contract |
| Batch gồm ID không tồn tại/cross-tenant | Không lộ thông tin forbidden; per-item response đúng |
| Batch có ID trùng | Theo policy dedup/order rõ ràng |
| Batch 10.000 IDs | Quota/size giới hạn hiệu quả; không làm cạn RAM |
| Batch write có item lỗi | Atomic hoặc partial results theo cam kết, không âm thầm commit |
| Retry batch write sau timeout | Idempotency/ledger ngăn tác động ghi lặp |
| Aggregate count theo tenant | Không tính dữ liệu ngoài quyền |
| Dashboard read model trễ | Có `asOf`/freshness policy; command xác minh nguồn authoritative |
| Cache public catalog | Shared cache sử dụng được theo header/representation |
| Cache riêng tư user A | Không trả response của A cho B, cả khi cùng URI |
| GET với If-None-Match hợp lệ | 304 đúng representation và quyền; không áp khi tài nguyên thay đổi |
| `no-store` response | Không được lưu/tái sử dụng trái directive |
| 3 widgets cùng GET profile | In-flight dedup giảm request trùng, không trộn user context |
| Composite thiếu Warehouse source | Partial/fail policy rõ, không tạo dữ liệu giả |
| Permissions source timeout | Không default allow thao tác nhạy cảm |
| Một upstream rất chậm | Có timeout, bulkhead và bounded fan-out |
| UI mạng chậm | Tổng bytes giảm, không dùng một mega response không cần |
| Ứng dụng mobile và web khác nhu cầu | Không buộc mọi client nhận một schema khổng lồ |
| Export hàng triệu bản ghi | Dùng job/snapshot/download, không nâng limit vô hạn |
| GraphQL query sâu hoặc fan-out cao | Có depth/cost limits và backend batching |
| Schema mới bổ sung field | Client cũ vẫn hoạt động theo compatibility policy |
| Cold cache và một lượng lớn request đồng thời | Không tạo thundering herd/DB overload |
| Traces và metrics | Đo số client calls, backend calls, bytes, p95/p99, lỗi và cache |

### 28.1. Ví dụ curl kiểm tra list summary

```bash
curl -i --max-time 15 \
  -H 'Authorization: Bearer <test_token>' \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/warehouse-work-queue?status=READY&limit=20'
```

`example.test` là miền minh họa. Không dùng token production trong tài liệu hoặc log. Ngoài HTTP status, phải so sánh **IDs đúng quyền, summary fields, size response, số backend queries và thời gian render**.

### 28.2. So sánh chi phí trước và sau với cùng dữ liệu

Một cách lập benchmark:

```text
Test dataset: 2.000 orders, 10 warehouses, 200 customers
Authorized scope: tenant_9, warehouse_9
UI task: render 20 closest-deadline orders

Before:
  Count outgoing HTTP requests
  Count backend SQL/downstream calls
  Record bytes and task latency p50/p95/p99

After:
  Repeat with same data, rate, concurrency and cache state
  Check returned IDs/fields/authz are equivalent
  Record same metrics and failure behavior
```

Không so trước ở cache lạnh với sau ở cache ấm, hoặc trước 100 người dùng với sau 1 người dùng rồi quy toàn bộ lợi ích cho thiết kế API.

## 29. Bài tập tình huống: giảm 42 calls mà vẫn đúng hợp đồng

Một đội xây màn hình điều phối kho:

```text
GET /v1/orders?status=READY&limit=20        → 1 request
GET /v1/orders/{id}/customer-summary         → 20 requests
GET /v1/orders/{id}/warehouse-summary        → 20 requests
GET /v1/me/permissions                       → 1 request
------------------------------------------------------------
Tổng 42 requests
```

Tình trạng hiện tại:

- UI chỉ hiển thị mã đơn, tên người nhận rút gọn, kho, số kiện, deadline và các nút thao tác được cho phép.
- Khi mở chi tiết mới cần địa chỉ đầy đủ và item lines.
- Backend dùng `N+1` SQL queries ngay cả với một endpoint tổng hợp thử nghiệm.
- User chỉ được xem kho được giao; trong một batch có thể chứa ID kho ngoài quyền.
- Tên kho gần như không đổi trong ngày, nhưng trạng thái đơn thay đổi liên tục.
- Một nhóm muốn bật `include=all` và `limit=10000` cho mọi client.
- Permissions API đôi khi timeout; nhóm đề xuất “mặc định user có quyền”.
- Khi thử chuyển sang GraphQL, UI chỉ gọi một request nhưng database queries tăng từ 41 lên 120.
- Ban quản lý cần số đơn trễ SLA, kế toán cần export toàn bộ đơn theo kỳ.
- Response cache hiện dùng chỉ URL làm key, không phân vùng tenant.

### Câu hỏi

1. Tìm ít nhất **sáu nguyên nhân** khiến giải pháp “gộp tất cả vào một request” vẫn có thể kém.
2. Hãy đề xuất representation summary đủ cho màn hình và endpoint detail khi người dùng mở một đơn.
3. Trình bày hai phương án: (a) mở rộng Orders collection có giới hạn, (b) BFF/composite theo work queue. So sánh coupling và ownership.
4. Backend giải quyết N+1 queries thế nào với batch lookup/join/read model?
5. Những trường nào có thể cache lâu hơn? Có nên gộp name warehouse tĩnh với order status động trong một cache public chung không?
6. Vì sao include tất cả và limit 10.000 có thể gây rủi ro hiệu năng, quyền và cache?
7. Khi Permissions API không sẵn sàng, client/server nên xử lý thế nào với nút tác vụ nhạy cảm?
8. Để tính số đơn trễ SLA, có nên tải mọi order về browser không? Hãy đề xuất aggregate API.
9. Để xuất toàn bộ đơn đối soát, nên dùng pagination liên tục hay export job/snapshot? Khi nào mỗi cách phù hợp?
10. Hãy đặt **ít nhất 10 contract tests** và một bảng metric trước/sau.
11. Nếu số request giảm nhưng p95 tăng, những điểm nghẽn có thể xuất hiện ở đâu?
12. Thay đổi schema/cache policy nào cần kế hoạch tương thích với client cũ?

### Gợi ý giải quyết

- **(1)** One-call không đảm bảo backend ít queries; response quá lớn, fan-out sâu, source chậm, cache mất hiệu quả, nhúng dữ liệu ngoài quyền, stale aggregate và schema quá rộng là những rủi ro.
- **(2)** Summary chứa `id`, `orderNumber`, `recipientDisplayName` đã rút gọn, `warehouse.displayName`, `packageCount`, `packingDeadlineAt`, `status` và link detail. Detail chỉ tải khi user chọn.
- **(3)** Collection summary phù hợp khi dùng chung cho nhiều client; BFF hữu ích nếu một tác vụ thật sự cần dữ liệu từ nhiều service, nhưng phải giữ ownership ở nguồn có thẩm quyền.
- **(4)** Batch lookup theo nhiều IDs, join/index, dataloader và bounded fan-out; đo SQL/downstream queries, không chỉ số calls từ UI.
- **(5)** Cache tên kho/catalog theo khả năng và scope; order status nhạy cảm, đổi nhanh cần policy khác. Không dùng public cache chung cho dữ liệu tenant.
- **(6)** Limit 10.000 và graph không giới hạn làm nặng query/bytes và tạo bề mặt rò quyền; phải có max size/depth/cost.
- **(7)** Không default allow. Fail closed cho thao tác cần quyền hoặc để API authoritative đánh giá lại khi người dùng thực hiện.
- **(8)** Aggregate/read model trả count theo trạng thái, tenant và `asOf`.
- **(9)** Với đối soát đầy đủ theo mốc, export job/snapshot thường phù hợp; pagination có thể dành cho duyệt UI và các tập vừa phải.
- **(10)** Test summary đủ, đúng quyền; batch cross-tenant; include sâu; pagination; cache key; lỗi source; freshness; read model; tải detail; export và metric p95.
- **(11)** Composite chờ upstream chậm, DB join/full scan, cold cache, JSON serialization, lock contention, rate limit và retry amplification.
- **(12)** Những thay đổi ở default fields, response shape, include semantics, cache/ETag, pagination, quota và lỗi partial đều cần thông báo/versioning theo chính sách.

**Bài tập mở rộng:** Vẽ sơ đồ sequence hai thiết kế: UI gọi 42 requests và UI gọi một work queue summary + một permissions request. Thêm những truy vấn SQL/downstream ở backend. Sau đó lập bảng chi phí trong tải 10, 100 và 1.000 user đồng thời, có cache warm/cold và một Warehouse Service bị timeout. Giải thích lúc nào bạn chọn **ít requests hơn** và lúc nào chọn **phân tách để cô lập lỗi/giữ hiệu quả cache**.

## 30. Checklist trước khi công bố API tối ưu theo tác vụ

- [ ] Đã mô tả consumer task và dữ liệu cần thiết để hoàn thành bước hiện tại.
- [ ] Đã đo requests/task, waterfall, p95/p99, bytes, backend calls và cache behavior.
- [ ] Summary collection đủ dùng mà không ép client gọi N GET chỉ để hiển thị một hàng.
- [ ] Detail và tài nguyên con được tách khi có vòng đời/quyền riêng.
- [ ] `fields`/projection nếu có được giới hạn và có field-level authorization.
- [ ] `include`/expansion nếu có allowlist, max depth, max relations và max cost.
- [ ] Batch lookup có max IDs, semantics ordering, partial failure và per-item auth.
- [ ] Batch write có atomicity/partial-success/idempotency contract, không phát lại side effects.
- [ ] BFF/composite không che giấu N+1 backend calls hoặc quyền ownership.
- [ ] Aggregate/read model công bố nguồn, freshness, timezone và scope tenant.
- [ ] Filter/sort/pagination áp quyền trước; không nâng limit vô hạn.
- [ ] Caching phân biệt fresh reuse với 304 revalidation; no-cache khác no-store.
- [ ] Cache keys/ETags được phân vùng theo query, representation và quyền user/tenant.
- [ ] Không đưa dữ liệu nhạy cảm vào shared/public cache trái policy.
- [ ] Coalescing không trộn credential/tenant và có cancellation/retry đúng.
- [ ] Composite có timeout, bounded concurrency, circuit breaker/retry budget theo nhu cầu.
- [ ] Partial failures có semantics rõ; quyền không mặc định allow khi upstream lỗi.
- [ ] Dữ liệu stale không được dùng như bằng chứng cho lệnh ghi mà không revalidate.
- [ ] Export/async được dùng khi tập dữ liệu cần trích xuất toàn bộ quá lớn cho UI.
- [ ] Thay đổi default shape, fields, quota, cache hoặc pagination có kế hoạch tương thích.
- [ ] Contract tests xác minh chính xác ID/tenant/field, backend cost và lỗi thực tế.
- [ ] Benchmark có cùng dữ liệu, tải, cache state và tiêu chí success trước/sau.

## 31. Ghi nhớ

**Giảm số lần gọi API hiệu quả bắt đầu bằng việc hiểu tác vụ của bên tiêu thụ và chọn mức độ chi tiết phù hợp.** Khi UI chỉ cần 20 bản summary, hãy trả đủ những trường cần thiết để chọn hành động, thay vì buộc client gọi thêm hàng chục GET hoặc trả toàn bộ object chi tiết. Với nhiều item, batch lookup có giới hạn; với nhiều nguồn, composite/BFF hoặc read model có thể hữu ích; với KPI, cung cấp aggregate; với dữ liệu rất lớn, dùng export/snapshot theo nhiệm vụ.

Tuy nhiên, **ít HTTP requests không tự đồng nghĩa hệ thống nhanh hơn**: backend vẫn có thể N+1 queries, response có thể quá lớn, cache bị mất hiệu quả, dữ liệu từ nhiều nguồn có thể không nhất quán và lỗi một upstream có thể kéo hỏng toàn composite. Hãy đo **task latency, bytes, backend fan-out, cache hit, tài nguyên và correctness** dưới tải thực tế.

Cuối cùng, việc gộp dữ liệu **không được bỏ qua quyền theo tenant, object và field**. Summary, expansion, batch, composite và cache đều phải có giới hạn và hợp đồng lỗi rõ. Một thiết kế tốt giảm trao đổi **đúng nơi cần giảm**, giữ các ranh giới tài nguyên có ý nghĩa, công bố độ mới và giúp client hoàn thành tác vụ đáng tin cậy mà không đánh đổi bảo mật hay khả năng tương thích.

**Tài liệu tham khảo:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (GET, representation, HTTP status và conditional requests); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (freshness, validators, Cache-Control, private/shared caches); [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288) (liên kết tài nguyên); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (lỗi có cấu trúc); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (mô tả API request/response); [OWASP API Security Top 10](https://owasp.org/API-Security/) (BOLA, Broken Function Level Authorization, resource consumption).
