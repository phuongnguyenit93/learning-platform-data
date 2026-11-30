# Projection, sort, limit và phân trang theo khóa

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Xây dựng truy vấn MongoDB có **filter, projection, sort và limit** với đúng ngữ nghĩa của từng thành phần.
- Phân biệt việc giảm số trường trả về (*projection*) với giới hạn số document trả về (*limit*), tránh vô tình lộ dữ liệu không được phép.
- Thiết kế thứ tự sắp xếp **xác định** bằng trường sắp xếp chính và khóa phân biệt duy nhất.
- Giải thích tại sao `skip`/offset dễ chậm khi trang sâu và có thể dịch trang khi dữ liệu thay đổi.
- Viết điều kiện **keyset/seek pagination** cho nhiều trường với chiều sắp xếp hỗn hợp và tạo cursor an toàn.
- Hiện thực API truy vấn bằng **MongoDB Java Sync Driver** và kiểm tra compound index bằng `explain("executionStats")`.
- Kiểm thử dữ liệu có cùng timestamp, document được tạo/xóa giữa các trang, cursor sai, tenant khác và kết quả không còn nhất quán.

## 1. Bối cảnh của bài học

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java truy cập nhiều mô hình NoSQL: document qua MongoDB, key-value qua Redis, wide-column qua Cassandra và graph qua Neo4j. Bài học trong chương **Truy vấn MongoDB** tập trung vào những thao tác đọc một tập document theo điều kiện và trả kết quả qua API.

Giả sử hệ thống bán hàng lưu đơn trong collection `orders`:

~~~javascript
{
  _id: "o-101",
  tenantId: "shop-a",
  orderNo: "SO-2026-0101",
  customerId: "c-21",
  status: "PAID",
  createdAt: ISODate("2026-11-29T08:30:00.000Z"),
  totalAmountMinor: NumberLong(780000),
  shippingAddress: {
    recipient: "Khách hàng A",
    line1: "Địa chỉ giao hàng"
  },
  internalNote: "Cần kiểm tra thủ công",
  version: NumberLong(7)
}
~~~

API cần đáp ứng yêu cầu:

> Liệt kê **20 đơn `PAID` mới nhất của tenant đang đăng nhập**, có thể chuyển sang trang tiếp theo, chỉ trả ID, mã đơn, thời gian tạo và số tiền.

Đầu ra mong đợi:

~~~json
{
  "items": [
    {
      "id": "o-101",
      "orderNo": "SO-2026-0101",
      "createdAt": "2026-11-29T08:30:00Z",
      "totalAmountMinor": 780000
    }
  ],
  "nextCursor": "opaque-signed-token-or-null",
  "hasMore": true
}
~~~

Không nên giải quyết bằng `find()` không filter, lấy toàn bộ collection về Java, sort trong bộ nhớ và cắt 20 phần tử. MongoDB phải thực hiện **lọc, sắp xếp và giới hạn** ở server với index phù hợp; Java chỉ giải mã phần dữ liệu cần thiết.

### 1.1. Mẫu truy vấn (*query pattern*) cần ghi rõ

~~~text
Operation: orders.listPaid
Scope: tenantId từ security context
Filter: tenantId = ? AND status = PAID
Sort: createdAt DESC, _id ASC
Projection: _id, orderNo, createdAt, totalAmountMinor
Page size: 1..100, mặc định 20
Cursor: last createdAt + last _id + filter binding
Consistency: danh sách có thể thay đổi giữa các request
Auth: không cho caller tự chọn tenantId của người khác
~~~

Thiết kế trên quyết định loại index, format cursor và cả độ chính xác của phân trang. Nếu chỉ nói “sort mới nhất” nhưng không xác định cách xử lý hai đơn có cùng `createdAt`, thứ tự có thể không ổn định.

## 2. Các bước của một truy vấn MongoDB

### 2.1. `find`: xác định tập document ứng viên

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  status: "PAID"
});
~~~

Filter là điều kiện **ở phía server**. Với multi-tenant, `tenantId` phải lấy từ ngữ cảnh được xác thực, không tin giá trị bất kỳ trong query parameter của client.

Các toán tử cần biết:

| Toán tử | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Bằng giá trị | So khớp trường | `{status: "PAID"}` |
| `$in` | Thuộc tập giá trị | `{status: {$in:["PAID","SHIPPED"]}}` |
| `$gte`, `$gt` | Lớn hơn hoặc bằng, lớn hơn | `{createdAt: {$gte: ISODate(...)}}` |
| `$lte`, `$lt` | Nhỏ hơn hoặc bằng, nhỏ hơn | `{createdAt: {$lt: ISODate(...)}}` |
| `$and` | Kết hợp điều kiện | `{$and:[{tenantId:"shop-a"},{status:"PAID"}]}` |
| `$or` | Một trong các nhánh điều kiện | Dùng cho cursor nhiều trường |
| `$exists` | Có hoặc thiếu trường | `{deletedAt: {$exists:false}}` |

Không tự ghép JSON query từ chuỗi do người dùng nhập nếu có thể dùng builder và whitelist trường được truy vấn. Phân biệt rõ **lọc** với **projection**: loại một trường khỏi kết quả không khiến document chứa trường đó bị loại khỏi tập tìm kiếm.

### 2.2. `projection`: chọn trường cần trả

~~~javascript
db.orders.find(
  { tenantId: "shop-a", status: "PAID" },
  {
    _id: 1,
    orderNo: 1,
    createdAt: 1,
    totalAmountMinor: 1
  }
);
~~~

Kết quả **không chứa** `shippingAddress`, `internalNote`, `customerId` hoặc `version` vì projection chỉ giữ những trường được nêu.

Projection là cách hạn chế lượng dữ liệu trả về, **không thay thế phân quyền**. Người dùng cần được phép xem document ngay từ đầu, và những field nhạy cảm không nên được truy vấn/trả về vô điều kiện ở đường API công khai.

### 2.3. `sort`: xác định thứ tự

~~~javascript
db.orders.find({
  tenantId: "shop-a", status: "PAID"
}).sort({
  createdAt: -1,
  _id: 1
});
~~~

- `1` là chiều tăng dần (*ascending*).
- `-1` là chiều giảm dần (*descending*).
- `createdAt: -1` trả đơn mới nhất trước.
- `_id: 1` là **tie-breaker** khi nhiều document có cùng thời gian tạo.

Thứ tự của các trường trong sort là quan trọng. Nếu đổi thành `{_id:1,createdAt:-1}`, hệ sẽ ưu tiên ID trước thời gian, không còn là danh sách mới nhất.

### 2.4. `limit`: giới hạn số document trả về

~~~javascript
db.orders.find({
  tenantId: "shop-a", status: "PAID"
}).sort({
  createdAt: -1, _id: 1
}).limit(20);
~~~

`limit(20)` giới hạn tối đa 20 document. Nó không đảm bảo có đủ 20 kết quả; tenant có thể chỉ có 8 đơn `PAID`.

**Không sort mà chỉ limit** sẽ không bảo đảm “20 đơn mới nhất”. Một kết quả có vẻ đúng trên tập nhỏ không có nghĩa nó ổn định khi planner thay đổi hoặc collection có thêm dữ liệu.

### 2.5. Ghép bốn thành phần

~~~javascript
db.orders.find(
  {
    tenantId: "shop-a",
    status: "PAID"
  },
  {
    _id: 1,
    orderNo: 1,
    createdAt: 1,
    totalAmountMinor: 1
  }
).sort({
  createdAt: -1,
  _id: 1
}).limit(20);
~~~

Đây là câu truy vấn nền của bài. MongoDB có thể tối ưu thứ tự xử lý vật lý bằng query planner, nhưng **ngữ nghĩa kết quả** là: tập document khớp filter, trả các trường theo projection, sắp xếp và giới hạn.

## 3. Projection: nhỏ hơn, an toàn hơn, nhưng phải hiểu rõ luật

### 3.1. Inclusion và exclusion

Inclusion projection:

~~~javascript
// _id được bao gồm mặc định nếu không chỉ định loại bỏ.
db.orders.find(
  { tenantId: "shop-a" },
  { orderNo: 1, status: 1 }
);
~~~

Nếu không muốn `_id`:

~~~javascript
db.orders.find(
  { tenantId: "shop-a" },
  { _id: 0, orderNo: 1, status: 1 }
);
~~~

Exclusion projection:

~~~javascript
db.orders.find(
  { tenantId: "shop-a" },
  { internalNote: 0, shippingAddress: 0 }
);
~~~

**Không trộn inclusion và exclusion cho các field thông thường trong cùng projection.** Ngoại lệ quen thuộc là `_id: 0` có thể dùng cùng các field inclusion. Các toán tử đặc biệt có luật riêng và phải xem tài liệu theo phiên bản.

| Projection | Hiểu đúng |
| --- | --- |
| `{orderNo:1,status:1}` | Chỉ các field này và `_id` |
| `{_id:0,orderNo:1}` | Chỉ `orderNo`, không có `_id` |
| `{internalNote:0}` | Mọi field khác, trừ `internalNote` |
| `{orderNo:1,internalNote:0}` | Không phải tổ hợp inclusion/exclusion hợp lệ thông thường |
| `{}` | Không giới hạn field theo projection; trả document đầy đủ |

**Khuyến nghị cho public API:** ưu tiên whitelist inclusion projection. Exclusion có thể vô tình lộ một field mới khi schema phát triển mà danh sách loại trừ chưa được cập nhật.

### 3.2. Nested field và array

Document có:

~~~javascript
{
  customer: {
    id: "c-21",
    displayName: "Nguyễn A",
    email: "example@example.com"
  },
  tags: ["fragile", "priority", "export"]
}
~~~

Chỉ lấy một nested field:

~~~javascript
db.orders.find(
  { tenantId: "shop-a" },
  { "customer.displayName": 1, _id: 0 }
);
~~~

Kết quả vẫn giữ cấu trúc object con, nhưng chỉ chứa `customer.displayName` theo đường dẫn projection. Nếu cần đặt tên phẳng hoặc tính toán field, có thể dùng aggregation `$project` với khả năng biểu thức phù hợp.

Giới hạn phần tử array:

~~~javascript
db.orders.find(
  { tenantId: "shop-a" },
  { tags: { $slice: 2 }, orderNo: 1 }
);
~~~

`$slice` ở projection giới hạn phần tử array trong **document được trả về**. Nó **không** giới hạn số document của query. Muốn tối đa 20 document, vẫn cần `limit(20)`.

### 3.3. Covered query và chi phí đọc document

Một index có thể chứa đủ field cho điều kiện, sort và projection, cho phép một số truy vấn lấy kết quả từ index mà không fetch toàn document (*covered query*). Nhưng:

- Không phải thêm mọi field vào index luôn tốt: index lớn hơn làm tăng chi phí ghi, RAM/disk và công việc bảo trì.
- Query với array, collation, điều kiện đặc biệt hoặc projection ngoài index có thể vẫn cần FETCH.
- Với document nhỏ và page size 20, fetch vài document có thể rẻ hơn duy trì một index rất rộng.

Vì vậy hãy **đo `totalDocsExamined`, `totalKeysExamined`, `nReturned`** trước khi tối ưu bằng cách tăng field trong index.

### 3.4. Projection không phải cơ chế bảo mật duy nhất

Giả sử user chỉ được xem các đơn của `shop-a`, một inclusion projection chọn đúng bốn trường vẫn sai nếu filter cho phép lấy document của `shop-b`.

Thiết kế bảo vệ cần kết hợp:

1. Xác định tenant từ token/security context đáng tin cậy.
2. Bắt buộc đưa tenant vào filter.
3. Chỉ cho phép các trường/sort/filter được định nghĩa trong API.
4. Mapper trả DTO riêng, không serialize raw `Document`.
5. Kiểm soát log, trace, debug query và audit.

## 4. Sort phải ổn định mới phân trang đúng

### 4.1. Một timestamp không nhất thiết là duy nhất

Giả sử:

| `_id` | `createdAt` (UTC) |
| --- | --- |
| `o-102` | 08:30:00.000 |
| `o-103` | 08:30:00.000 |
| `o-101` | 08:30:00.000 |
| `o-104` | 08:29:00.000 |

Chỉ sort `{createdAt:-1}` không định nghĩa rõ thứ tự giữa `o-101`, `o-102` và `o-103`. MongoDB không cam kết giữ thứ tự ổn định giữa các document có cùng sort key qua nhiều lần truy vấn.

Thêm `_id:1`:

~~~text
Sort: createdAt DESC, _id ASC

08:30:00.000  o-101
08:30:00.000  o-102
08:30:00.000  o-103
08:29:00.000  o-104
~~~

Với `_id` duy nhất, mỗi document có một vị trí xác định **khi giá trị filter và sort không đổi**. Điều này thiết yếu cho keyset pagination.

### 4.2. Tie-breaker phải đồng nhất kiểu dữ liệu

Nếu `_id` được lưu dưới dạng `ObjectId`, thứ tự dùng so sánh BSON `ObjectId`. Nếu lưu string, dùng so sánh string theo collation phù hợp. Không lấy `ObjectId.toHexString()` làm cursor rồi dùng filter trên string nếu field thực tế là BSON `ObjectId`.

Ví dụ xuyên suốt ở đây dùng `_id` là **string** để code Java dễ đọc. Trong dự án thực, phải chọn và nhất quán codec `_id` giữa write, sort, cursor và filter.

### 4.3. Trường sort nên được giữ ổn định

Nếu `createdAt` có thể sửa, một document đã xuất hiện ở trang đầu có thể chuyển sang vị trí sau cursor và xuất hiện lại; một document chưa xuất hiện có thể chuyển lên trước cursor và bị bỏ qua.

Để phân trang theo lịch sử tạo:

- `createdAt` do server đặt khi tạo và xem là **immutable**.
- `_id` duy nhất và bất biến.
- Nếu sort theo `updatedAt` hoặc một điểm số thay đổi liên tục, chấp nhận semantics danh sách động hoặc chọn cơ chế snapshot/materialization khác.

### 4.4. Collation và sort chuỗi

Sort trên `orderNo`, tên người dùng hoặc mô tả có thể chịu ảnh hưởng bởi collation. Query collation không tương thích với collation của index có thể làm sort không dùng index như kỳ vọng.

Đối với cursor, so sánh giá trị phải dùng **cùng collation và kiểu BSON** với sort. Nếu không, một token tạo theo thứ tự A nhưng tìm trang kế theo thứ tự B có thể gây thiếu hoặc lặp phần tử.

## 5. `skip`/offset so với keyset/seek pagination

### 5.1. Offset pagination

Ví dụ yêu cầu page 101, mỗi page 20:

~~~javascript
db.orders.find({
  tenantId: "shop-a", status: "PAID"
}).sort({
  createdAt: -1, _id: 1
}).skip(2000).limit(20);
~~~

Offset dễ hiểu nhưng có hai nhược điểm:

**Chi phí trang sâu:** server thường phải đi qua một số lượng kết quả tương ứng với phần bị skip trước khi lấy page. Có index không khiến `skip(200000)` trở thành phép nhảy miễn phí tới đúng vị trí logic.

**Dịch trang khi dữ liệu thay đổi:** nếu một đơn mới được chèn ở đầu danh sách giữa page 1 và page 2, offset của các document phía sau thay đổi. Client có thể thấy trùng hoặc bỏ sót phần tử qua hai request.

`skip` vẫn phù hợp với danh sách nhỏ, công cụ nội bộ, pagination giới hạn độ sâu hoặc use case thực sự cần truy cập số trang cụ thể. Nhưng với timeline dài, feed và API dữ liệu lớn, keyset thường hợp lý hơn.

### 5.2. Keyset pagination lấy mốc từ phần tử cuối

Thay vì nói “bỏ qua 2000 document”, client nói:

> Cho tôi tối đa 20 đơn **đứng sau** `(createdAt, _id)` của phần tử cuối trang trước, theo cùng thứ tự.

Với sort:

~~~javascript
{ createdAt: -1, _id: 1 }
~~~

Nếu cursor ở `createdAt = T`, `_id = I`, phần tử **sau cursor** thỏa:

\[
(createdAt < T)
\quad \lor \quad
(createdAt = T \land \_id > I)
\]

Lý do:

- `createdAt` giảm dần: thời gian cũ hơn có giá trị **nhỏ hơn** `T`.
- Nếu cùng thời gian: `_id` tăng dần nên ID **lớn hơn** `I` nằm phía sau.

### 5.3. Query trang đầu và trang sau

Trang đầu:

~~~javascript
db.orders.find({
  tenantId: "shop-a", status: "PAID"
}, {
  _id: 1, orderNo: 1, createdAt: 1, totalAmountMinor: 1
}).sort({
  createdAt: -1, _id: 1
}).limit(21);
~~~

Tại sao `limit(21)` khi page size là 20? Đọc thêm **một phần tử sentinel** để biết còn trang kế tiếp. Nếu nhận 21, trả 20 item và tạo `nextCursor` từ **item thứ 20**, không phải item thứ 21.

Giả sử item cuối được trả:

~~~text
createdAt = 2026-11-29T08:00:00.000Z
_id       = o-105
~~~

Trang sau:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  status: "PAID",
  $or: [
    {
      createdAt: {
        $lt: ISODate("2026-11-29T08:00:00.000Z")
      }
    },
    {
      createdAt: ISODate("2026-11-29T08:00:00.000Z"),
      _id: { $gt: "o-105" }
    }
  ]
}, {
  _id: 1, orderNo: 1, createdAt: 1, totalAmountMinor: 1
}).sort({
  createdAt: -1, _id: 1
}).limit(21);
~~~

Điều kiện `$or` là phép so sánh từ điển cho hai trường có chiều sort khác nhau. Nếu chỉ dùng `{createdAt: {$lt:T}}`, mọi document cùng timestamp với cursor nhưng có `_id` lớn hơn sẽ bị **bỏ qua**.

### 5.4. Một ví dụ dữ liệu nhỏ

~~~text
Thứ tự: createdAt DESC, _id ASC     pageSize = 2

T = 10:00    o-001
T = 10:00    o-002      <- item cuối trang 1
T = 10:00    o-003
T = 09:59    o-004
T = 09:59    o-005

Trang 1: o-001, o-002
Cursor:  (10:00, o-002)

Trang 2 lọc:
  createdAt < 10:00
  OR (createdAt = 10:00 AND _id > o-002)

Trang 2: o-003, o-004
Cursor:  (09:59, o-004)
Trang 3: o-005
~~~

Thứ tự phần tử không phụ thuộc vào index có được tạo hay không về mặt logic; index ảnh hưởng **hiệu năng**. Tuy nhiên, nếu query không có sort phù hợp hoặc cursor không so sánh đúng kiểu, pagination sẽ không đúng.

### 5.5. Khóa phân trang không nhất thiết chỉ là `_id`

Nếu API sort duy nhất theo `_id`:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  _id: { $gt: "o-105" }
}).sort({ _id: 1 }).limit(21);
~~~

Đây cũng là keyset pagination. Nhưng nó không tương đương “mới nhất trước” nếu ID không được sinh theo đúng thứ tự thời gian yêu cầu. `ObjectId` chứa thông tin thời gian tạo tương đối, song không nên dựa vào đó để thay một trường thời gian nghiệp vụ có semantics riêng, nhất là khi ID đến từ nhiều nguồn.

**Tên gọi “phân trang theo khóa” không có nghĩa cứ thêm `WHERE _id > lastId` vào mọi query.** Predicate phải phản ánh **toàn bộ sort key**.

## 6. Thiết kế compound index cho filter và sort

### 6.1. Index ứng viên

Cho:

~~~javascript
db.orders.find({
  tenantId: "shop-a", status: "PAID"
}).sort({ createdAt: -1, _id: 1 }).limit(20);
~~~

Một index ứng viên tốt:

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    status: 1,
    createdAt: -1,
    _id: 1
  },
  { name: "orders_tenant_status_created_id" }
);
~~~

Hai trường đầu là **equality filters**; hai trường sau khớp thứ tự sort. MongoDB có thể dùng vùng key thuộc `(tenantId, status)` rồi đi theo `(createdAt DESC, _id ASC)`.

**Lưu ý:** một secondary index không phải lúc nào cũng tự có `_id` như một thành phần sort có thể sử dụng trong trường hợp tổng quát; nếu muốn khai thác `_id` như tie-breaker để sort ổn định, hãy thiết kế chỉ mục tương ứng và đo plan.

### 6.2. Thứ tự field trong index không tùy ý

| Index | Mức độ phù hợp với query đang xét |
| --- | --- |
| `{tenantId:1,status:1,createdAt:-1,_id:1}` | Ứng viên chính cho filter + sort |
| `{status:1,tenantId:1,createdAt:-1,_id:1}` | Có thể phục vụ hai equality filter cụ thể; đánh giá thêm query khác và prefix usage |
| `{tenantId:1,createdAt:-1,_id:1,status:1}` | Có thể ưu tiên thứ tự theo tenant, nhưng status không ở equality prefix nên có thể quét nhiều key hơn |
| `{createdAt:-1}` | Không định tuyến/sàng lọc tenant+status đủ tốt khi tập lớn |
| `{tenantId:1,status:1}` | Lọc được nhưng có thể cần sort riêng |
| `{tenantId:1,status:1,createdAt:1,_id:-1}` | Có thể đọc index theo chiều ngược để hỗ trợ sort đối hướng tương ứng; cần kiểm tra plan thực tế |

Quy tắc **Equality–Sort–Range (ESR)** là điểm khởi đầu hữu ích, không phải định luật tuyệt đối: độ chọn lọc, điều kiện range, các index khác, phiên bản optimizer và thống kê dữ liệu vẫn ảnh hưởng kế hoạch.

### 6.3. Có thể dùng `explain` để kiểm tra

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  status: "PAID"
}, {
  _id: 1, orderNo: 1, createdAt: 1, totalAmountMinor: 1
}).sort({
  createdAt: -1, _id: 1
}).limit(21).explain("executionStats");
~~~

Cần chú ý:

- `winningPlan`: dùng index nào? Có `IXSCAN`, `FETCH`, `SORT`, `COLLSCAN` hay plan shape khác?
- `totalKeysExamined`: đã đi qua bao nhiêu index key?
- `totalDocsExamined`: fetch bao nhiêu document?
- `nReturned`: trả bao nhiêu phần tử?
- `executionTimeMillis`: kết quả trong phép thử, không thay cho p95/p99 của API thực.

Một truy vấn trả 20 document nhưng quét 500.000 keys đáng quan tâm. Một truy vấn trả 20 document và examine 20–30 keys thường là tín hiệu tốt, nhưng phải xem tổng workload và độ phân bố theo tenant.

Stage hiển thị có thể khác theo phiên bản MongoDB hoặc query execution engine. Không lấy sự xuất hiện của chữ `IXSCAN` làm tiêu chí duy nhất: **index scan vẫn có thể rất đắt** nếu vùng key phải duyệt quá lớn.

### 6.4. Partial index và soft delete

Nếu API **luôn** chỉ liệt kê đơn chưa xóa:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  status: "PAID",
  deleted: false
}).sort({
  createdAt: -1, _id: 1
});
~~~

Một partial index có thể hữu ích khi phần lớn đơn đã bị xóa logic:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: 1 },
  {
    name: "active_orders_by_tenant",
    partialFilterExpression: { deleted: false }
  }
);
~~~

Query phải mang predicate khiến tập kết quả nằm trong tập document mà partial index chứa, nếu không optimizer không thể dùng index đó một cách an toàn. Ví dụ chuẩn hóa `deleted:false` khác với coi trường `deleted` vắng mặt là active. Phải quy định schema và giữ đúng semantics filter.

**Không** tạo partial index chỉ dựa vào một predicate rồi quên rằng API khác cũng có thể cần tìm đơn đã xóa.

### 6.5. Sharding và scatter–gather

Trong cluster sharded, index nói trên giúp truy cập **trên shard**, nhưng khả năng query chỉ chạm một shard còn phụ thuộc shard key và filter. Nếu filter không hỗ trợ targeted routing, router có thể phải gửi query tới nhiều shard rồi merge kết quả.

Đo cả:

1. Số shard query chạm.
2. Số key/document được xét trên mỗi shard.
3. Chi phí merge và sort toàn cluster.

Đừng khẳng định “có compound index nên luôn chỉ truy vấn một shard”.

## 7. Java Sync Driver: triển khai danh sách có cursor

### 7.1. Các kiểu dữ liệu ở application layer

Ví dụ dùng Java 17, MongoDB Sync Driver và `org.bson.Document`:

~~~java
import java.time.Instant;
import java.util.List;

record TenantId(String value) {
    TenantId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }
    }
}

record OrderCursor(Instant createdAt, String id) {
    OrderCursor {
        if (createdAt == null || id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid order cursor");
        }
    }
}

record ListOrdersQuery(
        TenantId tenant,
        String status,
        int pageSize,
        OrderCursor after) {
    ListOrdersQuery {
        if (tenant == null || status == null || status.isBlank()) {
            throw new IllegalArgumentException("Invalid filter");
        }
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("pageSize must be 1..100");
        }
    }
}

record OrderSummary(
        String id,
        String orderNo,
        Instant createdAt,
        long totalAmountMinor) {}

record OrderPage(
        List<OrderSummary> items,
        OrderCursor nextCursor,
        boolean hasMore) {}
~~~

`OrderCursor` trong code là cấu trúc **nội bộ đã được kiểm tra**. Không nên cho client tự gửi một JSON cursor rồi tin `tenantId`, `status` hoặc các điều kiện của nó là hợp lệ.

### 7.2. Dựng filter và sort bằng driver

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import com.mongodb.client.model.Sorts;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import org.bson.Document;
import org.bson.conversions.Bson;

final class MongoOrderQueryAdapter {
    private final MongoCollection<Document> orders;

    MongoOrderQueryAdapter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    OrderPage list(ListOrdersQuery query) {
        List<Bson> predicates = new ArrayList<>();
        predicates.add(Filters.eq("tenantId", query.tenant().value()));
        predicates.add(Filters.eq("status", query.status()));

        if (query.after() != null) {
            Date time = Date.from(query.after().createdAt());
            String id = query.after().id();

            predicates.add(Filters.or(
                    Filters.lt("createdAt", time),
                    Filters.and(
                            Filters.eq("createdAt", time),
                            Filters.gt("_id", id))));
        }

        Bson filter = Filters.and(predicates);
        Bson projection = Projections.include(
                "_id", "orderNo", "createdAt",
                "totalAmountMinor");
        Bson sort = Sorts.orderBy(
                Sorts.descending("createdAt"),
                Sorts.ascending("_id"));

        // Đọc 1 phần tử sentinel để biết còn trang tiếp theo.
        List<Document> documents = orders.find(filter)
                .projection(projection)
                .sort(sort)
                .limit(query.pageSize() + 1)
                .into(new ArrayList<>());

        boolean hasMore = documents.size() > query.pageSize();
        List<Document> visible = hasMore
                ? documents.subList(0, query.pageSize())
                : documents;

        List<OrderSummary> mapped = new ArrayList<>();
        for (Document doc : visible) {
            mapped.add(toSummary(doc));
        }

        OrderCursor next = null;
        if (hasMore && !mapped.isEmpty()) {
            OrderSummary last = mapped.get(mapped.size() - 1);
            next = new OrderCursor(last.createdAt(), last.id());
        }
        return new OrderPage(
                List.copyOf(mapped), next, hasMore);
    }

    private static OrderSummary toSummary(Document doc) {
        Date created = doc.getDate("createdAt");
        Number amount = doc.get("totalAmountMinor", Number.class);
        if (created == null || amount == null) {
            throw new IllegalStateException(
                    "Invalid stored order document");
        }
        return new OrderSummary(
                doc.getString("_id"),
                doc.getString("orderNo"),
                created.toInstant(),
                amount.longValue());
    }
}
~~~

Các giả định của ví dụ:

- `_id` của collection dùng **BSON string**, không phải `ObjectId`.
- `createdAt` lưu BSON Date với độ chính xác **mili giây** và có mặt ở mọi document cần phân trang.
- `totalAmountMinor` là số nguyên có thể map an toàn sang `long`; tiền được lưu bằng đơn vị nhỏ nhất, không dùng `double` cho nghiệp vụ tài chính.
- `tenantId`, `status`, `createdAt` có schema thống nhất; query không nhận operator tùy ý từ client.
- Các field thiếu/sai kiểu được coi là **lỗi dữ liệu** và cần log/giám sát, không âm thầm bỏ qua document làm thay đổi ranh giới trang.

`List.copyOf(mapped)` tạo snapshot bất biến của page ở tầng ứng dụng. Nó **không** có nghĩa MongoDB tạo snapshot nhất quán xuyên các lần request tiếp theo.

### 7.3. Tại sao sentinel không được trả cho client?

Giả sử page size 3, query trả 4 document:

~~~text
MongoDB trả:     A, B, C, D
API trả items:   A, B, C
nextCursor:      cursor(C)
hasMore:         true
~~~

`D` chỉ chứng minh có dữ liệu tiếp theo; nó phải được trả ở **trang sau**, không được dùng làm cursor của trang hiện tại. Nếu cursor từ `D`, `D` sẽ bị bỏ qua.

Khi query trả đúng 3 document, không thể biết chắc có phần tử thứ tư nếu không đọc thêm. Vì vậy `limit(pageSize + 1)` là mẫu phổ biến. Với `pageSize` được chặn ở 100, giới hạn truy vấn tối đa là 101, tránh cấp phát quá nhiều bộ nhớ.

### 7.4. Xử lý lỗi ở boundary

Nên tách:

| Kết quả | Diễn giải |
| --- | --- |
| `items=[]`, query thành công | Không có phần tử khớp filter của trang hiện tại |
| `MongoTimeoutException` | Chưa đọc được kết quả; không biến thành page rỗng |
| `MongoException` do hạ tầng | `DEPENDENCY_UNAVAILABLE` hoặc nhóm tương ứng |
| `_id`/`createdAt` sai kiểu | `BAD_STORED_DATA`, không giả thành hết trang |
| Cursor sai chữ ký | `INVALID_CURSOR`, không truy vấn database |
| Cursor thuộc tenant/status khác | `INVALID_CURSOR` theo contract |

Đặc biệt, **trang rỗng sau một cursor không khẳng định cả collection không có đơn hàng**; nó chỉ nghĩa không còn document nào nằm sau mốc đó theo filter/sort tại thời điểm đọc.

## 8. Cursor là một hợp đồng, không chỉ hai giá trị

### 8.1. Cursor cần mang những gì?

Một payload logic:

~~~json
{
  "formatVersion": 1,
  "tenantId": "shop-a",
  "status": "PAID",
  "createdAtMillis": 1795939200000,
  "lastId": "o-105",
  "pageSize": 20,
  "expiresAtEpochSeconds": 1795942800
}
~~~

Các timestamp trên chỉ minh họa schema cursor. Khi triển khai, thời điểm được lấy từ **last returned document** và thời hạn token được tạo từ thời gian server. Không tự sử dụng timestamp minh họa trong chương trình.

Những trường cần thiết:

- **Format/schema version:** có cách chuyển đổi hoặc từ chối cursor cũ khi API đổi cách sort.
- **Sort keys:** `createdAt` và `_id` chính xác theo kiểu BSON.
- **Filter binding:** tenant, status và những điều kiện khác mà API cho phép.
- **Page size:** có thể gắn để người dùng không dùng token của query khác.
- **Expiry:** ngăn token được tái dùng quá lâu khi dữ liệu và cấu trúc API đã thay đổi.

Nếu service có nhiều sort mode, token cần chứa **sort mode** và mọi thành phần của sort key. Nếu API cho phép lọc khoảng thời gian, cursor cũng phải gắn với khoảng đó; tốt hơn dùng **filter fingerprint chuẩn hóa** thay vì ghi tất cả dữ liệu nhạy cảm vào token.

### 8.2. Opaque cursor cần chống sửa đổi

Nếu API trả thẳng JSON cursor để client tự sửa `_id`, `status`, `tenantId`, service có thể nhận request không thuộc truy vấn ban đầu. Vì vậy có thể **mã hóa Base64URL và ký HMAC** (hoặc lưu cursor server-side). Base64 **không phải mã hóa bảo mật**: payload vẫn có thể đọc được nếu giải mã, nên không đưa bí mật/PII nhạy cảm vào token.

~~~text
Server:
  payloadBytes = UTF8(JSON cursor)
  signature = HMAC-SHA256(secretKey, payloadBytes)
  token = base64url(payloadBytes) + "." + base64url(signature)

Client:
  gửi lại token nguyên vẹn

Server:
  parse cấu trúc token
  verify chữ ký bằng constant-time comparison
  validate expiry, formatVersion, tenant/filter/sort/pageSize
  dựng predicate seek
~~~

**Không tin trường tenant trong cursor thay cho tenant của session.** Sau khi verify token, server phải so khớp nó với tenant từ security context. Một token hợp lệ về chữ ký nhưng của tenant khác vẫn phải bị từ chối.

### 8.3. Ví dụ Java ký và kiểm tra token

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

record CursorPayload(
        int formatVersion,
        String tenantId,
        String status,
        long createdAtMillis,
        String lastId,
        int pageSize,
        long expiresAtEpochSeconds) {}

final class SignedCursorCodec {
    private static final String HMAC = "HmacSHA256";
    private final byte[] secret;
    private final ObjectMapper mapper;
    private final Base64.Encoder encoder =
            Base64.getUrlEncoder().withoutPadding();
    private final Base64.Decoder decoder =
            Base64.getUrlDecoder();

    SignedCursorCodec(byte[] secret, ObjectMapper mapper) {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException("Need strong HMAC key");
        }
        this.secret = secret.clone();
        this.mapper = mapper;
    }

    String encode(CursorPayload cursor) {
        try {
            byte[] body = mapper.writeValueAsBytes(cursor);
            byte[] mac = sign(body);
            return encoder.encodeToString(body)
                    + "." + encoder.encodeToString(mac);
        } catch (Exception ex) {
            throw new IllegalStateException("Cannot encode cursor", ex);
        }
    }

    CursorPayload decode(
            String token, String expectedTenant,
            String expectedStatus, int expectedPageSize) {
        try {
            if (token == null || token.length() > 4096) {
                throw new IllegalArgumentException("Invalid cursor size");
            }
            String[] pieces = token.split("\\.", -1);
            if (pieces.length != 2) {
                throw new IllegalArgumentException("Invalid token");
            }
            byte[] body = decoder.decode(pieces[0]);
            byte[] signature = decoder.decode(pieces[1]);

            if (!MessageDigest.isEqual(sign(body), signature)) {
                throw new IllegalArgumentException("Invalid signature");
            }
            CursorPayload value =
                    mapper.readValue(body, CursorPayload.class);

            if (value.formatVersion() != 1
                    || value.pageSize() != expectedPageSize
                    || !expectedTenant.equals(value.tenantId())
                    || !expectedStatus.equals(value.status())
                    || value.lastId() == null
                    || value.lastId().isBlank()
                    || value.expiresAtEpochSeconds()
                        <= Instant.now().getEpochSecond()) {
                throw new IllegalArgumentException("Expired or mismatched cursor");
            }
            return value;
        } catch (IllegalArgumentException ex) {
            throw ex;
        } catch (Exception ex) {
            throw new IllegalArgumentException("Invalid cursor", ex);
        }
    }

    private byte[] sign(byte[] body)
            throws GeneralSecurityException {
        Mac hmac = Mac.getInstance(HMAC);
        hmac.init(new SecretKeySpec(secret, HMAC));
        return hmac.doFinal(body);
    }
}
~~~

Đây là ví dụ học thuật với Jackson. Trong production cần quản lý khóa qua secret manager/KMS, xoay vòng khóa bằng key ID, giới hạn kích thước/token, xử lý lỗi codec nhất quán, giới hạn thời gian sống và bảo vệ log khỏi chứa token nhạy cảm. Token ký HMAC có **tính toàn vẹn**, không có **tính bí mật**.

Hàm `decode` chỉ kiểm tra tenant/status/pageSize; nếu query thực tế có thêm filter hay sort mode, **bắt buộc bổ sung validation tương ứng**. Không được sử dụng code như thể nó hỗ trợ mọi filter động.

### 8.4. Chuyển cursor payload thành filter BSON

Sau khi xác thực token:

~~~java
import java.time.Instant;

static OrderCursor toCursor(CursorPayload payload) {
    return new OrderCursor(
            Instant.ofEpochMilli(payload.createdAtMillis()),
            payload.lastId());
}
~~~

Với MongoDB Date, giữ đúng **mili giây**. Nếu service encode với microsecond/nanosecond rồi decode làm tròn, so sánh equality ở trường `createdAt` có thể không khớp document thực. Cần giữ nguyên độ chính xác mà database lưu.

## 9. Những giới hạn khi dữ liệu thay đổi giữa các trang

### 9.1. Keyset không mặc định là snapshot nhất quán

Keyset pagination khắc phục nhiều vấn đề của offset nhưng **không đóng băng collection**. Giả sử:

~~~text
Page 1 lúc 10:00:  A, B, C
Cursor lấy từ C

10:01 có đơn X mới hơn A
Page 2 sau C:     D, E, F
~~~

`X` xuất hiện **trước cursor**, nên không có trong lượt duyệt bắt đầu từ page 1. Điều đó thường **đúng với semantics feed đang cuộn tiếp**, nhưng không phải snapshot đầy đủ của collection tại 10:01.

Trong thực tế:

- Document **mới chèn trước cursor** có thể không xuất hiện trong các page sau.
- Document **bị xóa** có thể biến mất trước khi page kế đọc.
- Document đổi **trạng thái filter** có thể gia nhập hoặc rời tập kết quả.
- Document đổi **sort key** có thể xuất hiện trùng hoặc bị bỏ qua.
- Replica/caches khác nhau có thể trả kết quả không cùng độ mới.

Vì vậy keyset bảo đảm **vị trí theo thứ tự khóa**, không mặc nhiên bảo đảm một snapshot xuyên nhiều request HTTP.

### 9.2. Muốn giới hạn danh sách theo một thời điểm?

Một cách thường dùng với feed là cố định **upper bound** của `createdAt` ở trang đầu:

~~~javascript
{
  tenantId: "shop-a",
  status: "PAID",
  createdAt: { $lte: ISODate("2026-11-29T09:00:00.000Z") }
}
~~~

Giữ `upperBound` trong cursor giúp không nhận **những bản ghi có createdAt mới hơn mốc**. Nhưng đó **không phải snapshot consistency**:

- Một document được backfill với `createdAt` cũ vẫn có thể xuất hiện.
- Document hiện có có thể đổi `status` hoặc bị xóa.
- Một replica có thể chưa áp dụng dữ liệu tại mốc đó.

Nếu nghiệp vụ đòi một danh sách **chính xác tại cùng một snapshot**, phải thiết kế đường đọc/transaction/session hoặc lưu tập kết quả tại thời điểm chốt theo khả năng backend và ngân sách vận hành. Không giữ transaction MongoDB mở xuyên nhiều lần lật trang HTTP trong thời gian dài mà không đánh giá tài nguyên và timeout.

### 9.3. Trường hợp sort theo `updatedAt`

Nếu sort `{updatedAt:-1,_id:1}`, mỗi lần sửa document có thể chuyển nó lên đầu danh sách. Khi client đang ở cursor cũ, document này có thể bị **bỏ qua trong lượt cuộn hiện tại**.

Với dashboard cần phản ánh cập nhật nhanh, có thể chấp nhận và cung cấp nút “tải mới”. Với báo cáo cần không thiếu record, cân nhắc **time window cố định, snapshot hoặc event log** thay vì dùng cursor trên `updatedAt` động như một cam kết exactly-once.

## 10. Các biến thể phân trang cần nhận diện

### 10.1. Phân trang tiến và lùi

Với sort gốc:

~~~javascript
{ createdAt: -1, _id: 1 }
~~~

**Trang tiếp theo (sau cursor):**

~~~javascript
{
  $or: [
    {createdAt: {$lt: T}},
    {createdAt: T, _id: {$gt: I}}
  ]
}
~~~

**Trang trước đó (trước cursor):**

~~~javascript
{
  $or: [
    {createdAt: {$gt: T}},
    {createdAt: T, _id: {$lt: I}}
  ]
}
~~~

Để lấy **những phần tử gần cursor nhất ở phía trước**, có thể truy vấn theo thứ tự **đảo ngược**:

~~~javascript
{ createdAt: 1, _id: -1 }
~~~

Sau khi lấy đủ `pageSize`, đảo thứ tự danh sách ở ứng dụng trước khi trả để khớp thứ tự hiển thị gốc. Cursor trang trước cần lấy từ **item đầu tiên của trang hiện tại**, không tự dùng last item như hướng forward.

Chức năng backward pagination cần thiết kế kỹ `hasPrevious/hasNext`, boundary và việc người dùng có thể thay filter giữa các request. Không chỉ đổi dấu `$lt` thành `$gt` ở một field rồi giữ các dấu khác như cũ.

### 10.2. Nhiều trạng thái hoặc điều kiện range

Giả sử filter là:

~~~javascript
{
  tenantId: "shop-a",
  status: {$in:["PAID", "SHIPPED"]},
  createdAt: {$gte: from, $lt: until}
}
~~~

Để phân trang theo `createdAt DESC, _id ASC`, điều kiện cursor phải được nối bằng `$and` với filter ban đầu và giữ nguyên khoảng `[from, until)`. Cursor payload cần gắn với cả danh sách status và range đã chuẩn hóa, không chỉ `"PAID"`.

Khi có hai trạng thái, index `(tenantId,status,createdAt,_id)` có thể yêu cầu nhiều vùng key rồi hợp nhất/sort; không mặc định có đúng cùng plan với một status bằng duy nhất. Cần đo `explain` riêng cho mẫu query mới.

### 10.3. Phân trang theo score hoặc text relevance

Với Atlas Search hoặc hệ search chuyên biệt, kết quả có thể được sắp xếp theo **score** và tie-breaker. Không thể dùng công thức `createdAt < T` cho một thứ tự không liên quan thời gian. Cursor phải tuân theo cơ chế của search engine hoặc chứa đúng toàn bộ sort keys và semantics của score.

Với sort theo giá tiền tăng dần:

~~~javascript
{ totalAmountMinor: 1, _id: 1 }
~~~

Điều kiện sau cursor là:

~~~javascript
{
  $or: [
    {totalAmountMinor: {$gt: amount}},
    {totalAmountMinor: amount, _id: {$gt: id}}
  ]
}
~~~

**Mỗi sort mode là một hợp đồng phân trang riêng.** Không dùng chung cursor giữa danh sách sort theo tiền và danh sách sort theo thời gian.

### 10.4. Aggregation pipeline

Khi cần tính toán projection, MongoDB có aggregation:

~~~javascript
db.orders.aggregate([
  { $match: { tenantId: "shop-a", status: "PAID" } },
  { $sort: { createdAt: -1, _id: 1 } },
  { $limit: 21 },
  { $project: {
      _id: 1,
      orderNo: 1,
      createdAt: 1,
      totalAmountMinor: 1,
      displayStatus: { $literal: "PAID" }
  }}
]);
~~~

Lợi điểm là có thể tạo trường tính toán trong `$project`. Nhưng vị trí stage có thể ảnh hưởng plan và kết quả: nếu `$project` bỏ `createdAt` trước `$sort`, bạn phải xem lại cách sort hoạt động; nếu `$limit` trước `$sort`, query chỉ sort tập đã bị cắt và có thể **không trả 21 đơn mới nhất toàn tập**. Optimizer có thể tối ưu các stage, nhưng không nên dựa vào giả định sai về thứ tự ngữ nghĩa.

## 11. Giới hạn số lượng, count và chi phí mạng

### 11.1. `batchSize` không phải `limit`

MongoDB cursor có thể tải document theo các batch. `batchSize` ảnh hưởng cách truyền dữ liệu qua các lần lấy batch, còn `limit` giới hạn số lượng document tối đa mà query trả về.

~~~java
orders.find(filter)
        .sort(sort)
        .limit(21)
        .batchSize(21);
~~~

Đặt `batchSize(21)` không thay thế `limit(21)`; nếu thiếu limit, cursor vẫn có thể đọc tiếp nhiều batch. Ngược lại, batch size quá nhỏ có thể tăng round-trip khi cần trả một page.

Không nên giữ cursor mở lâu qua nhiều request HTTP nếu không có lý do và chính sách timeout/cleanup tương ứng.

### 11.2. `countDocuments` khác `estimatedDocumentCount`

Nếu UI đòi `"total": 128930`, hệ có thể phải thực hiện một thao tác đếm bổ sung:

~~~javascript
db.orders.countDocuments({
  tenantId: "shop-a",
  status: "PAID"
});
~~~

`countDocuments` đếm tập khớp filter theo semantics của API MongoDB; có chi phí nhất định. `estimatedDocumentCount()` dựa trên metadata ước tính **tổng collection**, không thay thế phép đếm có filter theo tenant/status.

Với API keyset, nhiều khi chỉ cần:

~~~json
{
  "items": [],
  "hasMore": false,
  "nextCursor": null
}
~~~

và không cần tổng số trang. Thêm tổng count cho mọi request có thể tăng đáng kể tải mà không mang lại lợi ích cho người dùng.

### 11.3. Page size là hợp đồng tài nguyên

Một request `limit=1000000` có thể gây quá tải dù index tốt. Hạn chế `pageSize`, projection size và timeout. Khi có multi-tenant, một tenant có hàng triệu bản ghi cũng cần SLO phân trang xác định.

Đặt default hợp lý và hard cap:

~~~text
pageSize:
  default = 20
  min = 1
  max = 100
~~~

Các ngưỡng chỉ là ví dụ; điều chỉnh theo kích thước document, p95 latency, mạng và tải thực tế.

## 12. Hiệu năng, phân quyền và lỗi thường gặp

### 12.1. Ma trận sai lầm

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Có `limit` nhưng không có `sort` | Trang không có thứ tự xác định | Định nghĩa sort ổn định |
| Chỉ sort `createdAt` | Timestamp trùng làm thứ tự không xác định | Thêm tie-breaker duy nhất |
| Dùng `$lt` trên timestamp nhưng quên ID | Bỏ sót document có timestamp trùng | Predicate từ điển hai trường |
| Sort theo `{createdAt:-1,_id:1}` nhưng query cursor theo `_id` đơn | Đường phân trang sai thứ tự | Seek trên đầy đủ sort key |
| Dùng `skip` rất lớn | Công việc duyệt phần bị bỏ qua tăng | Chuyển sang keyset nếu phù hợp |
| Dùng `Projections.exclude("internalNote")` cho public API | Field mới có thể bị lộ | Whitelist inclusion + DTO |
| Trả raw `Document` cho client | Rò schema, field nội bộ, kiểu BSON | Map sang DTO |
| Không ràng buộc cursor với tenant/status | Có thể truy vấn khác scope | Ký token và validate filter |
| Cursor Base64 không có HMAC | Client có thể sửa offset/ID/filter | Ký hoặc giữ cursor server-side |
| Tạo cursor từ sentinel thứ 21 | Bỏ sót phần tử thứ 21 | Dùng item thứ 20 |
| Encode timestamp làm tròn sai | Predicate bằng timestamp không khớp | Giữ đúng precision BSON Date |
| Index chỉ trên `status` | Không tối ưu filter tenant và sort | Compound index + explain |
| Có index nhưng không đo scan | Scan vẫn lớn | `keysExamined/docsExamined`, p95/p99 |
| Đổi `status` giữa hai trang | Kết quả không còn snapshot | Công bố semantics, dùng snapshot khi thực sự cần |
| Chặn user qua projection nhưng bỏ tenant filter | Rò dữ liệu tenant khác | Auth scope trong filter |
| Catch timeout rồi trả `items=[]` | Client tưởng hết danh sách | Trả lỗi đọc, có thể retry hợp lệ |

### 12.2. Những metric hữu ích

- `orders_list_duration_seconds`: p50/p95/p99 latency theo query shape.
- `orders_list_page_size`: phân bố số item thực trả.
- `orders_list_cursor_invalid_total`: token lỗi chữ ký, hết hạn hoặc sai filter.
- `mongo_keys_examined_per_returned`: độ hiệu quả quét index.
- `mongo_docs_examined_per_returned`: số document fetch cho một kết quả.
- `mongo_query_timeout_total`: đọc không hoàn tất.
- `mongo_stale_read_indicators`: nếu ứng dụng có version/độ mới đo được.

Không dùng raw `_id`, `tenantId` hoặc token làm **metric label** vì cardinality cao và có thể lộ dữ liệu. Log có thể lưu request ID và query name, không ghi cursor có chứa thông tin nhạy cảm.

### 12.3. Quy trình kiểm tra production

1. Liệt kê query pattern và phân bố số đơn theo tenant/status.
2. Xác nhận kiểu BSON của `_id`, `createdAt`, amount và field soft delete.
3. Tạo index ứng viên theo filter/sort và đo explain trên dữ liệu tương đương production.
4. Đo page đầu, page sâu, tenant rất lớn, status phổ biến và status hiếm.
5. Kiểm tra query page sau với `$or`, xác minh không có sort in-memory không mong muốn.
6. Chạy benchmark có dữ liệu mới được tạo/xóa trong lúc lật trang.
7. Đo latency API **bao gồm driver, decode, mapping, network**, không chỉ `executionTimeMillis` của explain.
8. Giới hạn pageSize, token size, timeout và điều kiện filter do client kiểm soát.
9. Đặt cảnh báo khi tỷ lệ scan tăng mạnh sau deploy/index migration.
10. Khi thay sort hoặc API contract, tăng cursor schema version để từ chối token cũ không còn tương thích.

## 13. Kiểm thử logic phân trang

### 13.1. Các trường hợp bắt buộc

| Test case | Input | Kỳ vọng |
| --- | --- | --- |
| Ít hơn một trang | 5 document, pageSize=20 | 5 items, `hasMore=false` |
| Bằng một trang | 20 document, pageSize=20 | 20 items, `hasMore=false` |
| Hơn một trang | 21 document, pageSize=20 | 20 items, `hasMore=true`; trang 2 có item 21 |
| Timestamp trùng nhau | 30 document cùng `createdAt` | Không bỏ/lặp trong dữ liệu bất biến |
| Hai tenant | Trộn `shop-a`, `shop-b` | Không trả đơn tenant khác |
| Cursor sai status | Dùng cursor `PAID` cho query `SHIPPED` | `INVALID_CURSOR` |
| Cursor sửa một byte | Chữ ký HMAC không đúng | Bị từ chối trước khi query |
| Cursor hết hạn | `expiresAt` cũ | Bị từ chối |
| `pageSize=10000` | Vượt max | Validation error |
| Mất field `createdAt` | Dữ liệu sai schema | Lỗi dữ liệu/kiểm soát, không âm thầm skip |
| Insert document mới ở trước cursor | Giữa page 1 và 2 | Không tự xuất hiện trong page sau |
| Delete document chưa đến lượt | Giữa các page | Document biến mất theo semantics danh sách động |
| Query timeout | Không nhận đủ dữ liệu | Không biến thành page rỗng |

### 13.2. Kiểm thử từ đầu đến cuối với bộ dữ liệu cố định

Chuẩn bị một collection test độc lập, cùng tenant và status:

~~~text
createdAt = 12:00 -> id a, b, c, d
createdAt = 11:59 -> id e, f
createdAt = 11:58 -> id g
~~~

Khi pageSize=3:

~~~text
Page 1 = a, b, c
Page 2 = d, e, f
Page 3 = g
~~~

Đảm bảo:

~~~text
Concatenate(all pages) == Full query sorted results
No duplicate IDs across pages
No missing IDs in immutable test dataset
Every page has at most pageSize elements
Cursor advances monotonically by sort keys
~~~

Đây là kiểm thử **tính đúng đắn dưới dữ liệu bất biến**. Với dữ liệu thay đổi đồng thời, yêu cầu phải mô tả rõ hành vi được chấp nhận thay vì assert một snapshot không được đảm bảo.

### 13.3. Kiểm thử trực tiếp bộ dựng predicate

Cho cursor:

~~~text
T = 10:00, I = "b"
~~~

Các document:

| createdAt | `_id` | Có nằm sau cursor? |
| --- | --- | --- |
| 10:01 | `"z"` | Không |
| 10:00 | `"a"` | Không |
| 10:00 | `"b"` | Không |
| 10:00 | `"c"` | Có |
| 09:59 | `"a"` | Có |

Nếu adapter trả `"a"` ở timestamp 10:00 hoặc loại `"c"`, công thức `$or` hoặc chiều so sánh đang sai.

### 13.4. Property-based testing

Có thể sinh ngẫu nhiên hàng trăm document với:

- Nhiều timestamp trùng nhau.
- `_id` duy nhất.
- Nhiều tenant và status.
- `pageSize` 1 đến 100.

So sánh các trang ghép lại với kết quả chuẩn trong bộ dữ liệu cố định. Property-based test là phần bổ sung tốt cho integration test MongoDB thực; mock không thể xác nhận query planner, index bounds, BSON type ordering hoặc hành vi giữa các replica.

## 14. Bài tập tình huống: lịch sử thiết bị IoT

Một ứng dụng Java lưu hồ sơ thiết bị ở MongoDB:

~~~javascript
{
  _id: "pump-007",
  tenantId: "factory-a",
  siteId: "site-2",
  status: "ACTIVE",
  installedAt: ISODate("2026-09-15T09:00:00Z"),
  lastSeenAt: ISODate("2026-11-29T08:00:00Z"),
  critical: true,
  maintenanceNote: "Kiểm tra định kỳ",
  secretToken: "not-for-public-api"
}
~~~

API yêu cầu:

1. Liệt kê thiết bị `ACTIVE` của một nhà máy, cũ nhất theo `installedAt` trước, 30 thiết bị mỗi trang.
2. Chỉ trả `_id`, `siteId`, `status`, `installedAt`; không trả `secretToken` và `maintenanceNote`.
3. Có thể phân trang khi 10 thiết bị có cùng `installedAt`.
4. Tenant được lấy từ token xác thực.
5. Môi trường có hơn một triệu thiết bị và người dùng liên tục thêm/xóa thiết bị.
6. Nếu cần hiển thị tổng số thiết bị ở mỗi site, đánh giá có nên đếm mỗi request hay dùng projection riêng.

### 14.1. Bài làm đề xuất

**Filter:**

~~~javascript
{ tenantId: "factory-a", status: "ACTIVE" }
~~~

**Sort:**

~~~javascript
{ installedAt: 1, _id: 1 }
~~~

**Projection:**

~~~javascript
{ _id: 1, siteId: 1, status: 1, installedAt: 1 }
~~~

**Index ứng viên:**

~~~javascript
db.devices.createIndex(
  { tenantId: 1, status: 1, installedAt: 1, _id: 1 },
  { name: "devices_tenant_status_install_id" }
);
~~~

**Cursor page sau:** từ `(installedAt=T, _id=I)` với cả hai trường sort tăng dần:

~~~javascript
{
  $or: [
    { installedAt: { $gt: T } },
    { installedAt: T, _id: { $gt: I } }
  ]
}
~~~

**Limit:** đọc 31 phần tử, trả 30; tạo token từ item 30. **Không** lấy `_id` từ sentinel thứ 31.

**Phân quyền:** tenant do application cung cấp, cursor đã ký và ràng buộc với tenant/status/chiều sort; không cho client sửa index hint hoặc sort field tùy ý.

**Tổng số:** nếu chỉ hiển thị trang danh sách, có thể không cần `countDocuments`. Nếu báo cáo tổng theo site phải cập nhật liên tục, cân nhắc query có index hoặc projection/bảng tổng hợp được đồng bộ với chính sách độ mới đã công bố. **Không** dùng `estimatedDocumentCount()` làm count có filter theo tenant/site.

### 14.2. Câu hỏi vận dụng

1. Nếu không thêm `_id` vào sort, chuyện gì xảy ra khi 10 thiết bị có cùng `installedAt`?
2. Vì sao projection inclusion được ưu tiên hơn exclusion cho API public?
3. Đối với sort tăng dần `(installedAt, _id)`, vì sao predicate trang sau dùng `$gt` cho cả hai nhánh?
4. Vì sao index chỉ trên `status` không đủ tối ưu cho một tenant có rất nhiều thiết bị?
5. Tại sao thêm một thiết bị mới giữa hai request không thể luôn đảm bảo danh sách phân trang là snapshot?
6. Một cursor hợp lệ được dùng cho tenant khác có nên được chấp nhận không?
7. Vì sao `batchSize(31)` không thay cho `limit(31)`?
8. Với bộ dữ liệu một triệu document, cần xem những số liệu nào từ `explain` và API latency?

### 14.3. Đáp án gợi ý

- **Câu 1:** các document cùng sort key có thứ tự không được xác định, có nguy cơ bỏ/lặp khi phân trang.
- **Câu 2:** whitelist field giúp tránh rò dữ liệu khi có field mới trong document.
- **Câu 3:** sau cursor trong thứ tự tăng dần nghĩa giá trị lớn hơn `T`, hoặc cùng `T` thì ID lớn hơn `I`.
- **Câu 4:** cần lọc tenant và tận dụng thứ tự `installedAt`; index ghép là ứng viên phù hợp hơn, nhưng phải đo.
- **Câu 5:** keyset xác định mốc vị trí, không tự đóng băng dữ liệu hoặc trạng thái filter giữa hai request.
- **Câu 6:** không. So khớp tenant từ security context với filter binding của cursor sau khi kiểm tra chữ ký.
- **Câu 7:** `batchSize` điều chỉnh từng đợt tải, không giới hạn tổng số document.
- **Câu 8:** `totalKeysExamined`, `totalDocsExamined`, `nReturned`, plan có sort hay không, p95/p99 latency, phân bố tenant lớn và chi phí index.

## 15. Checklist thiết kế truy vấn MongoDB có phân trang

1. **Mô tả filter và tenant scope** như một query pattern ổn định.
2. **Whitelist field trả về** bằng projection và map sang DTO.
3. **Định nghĩa sort tường minh** với tie-breaker duy nhất.
4. **Giữ đúng kiểu BSON** của sort keys trong filter và cursor.
5. **Dùng `limit(pageSize+1)`** khi cần xác định `hasMore`.
6. **Tạo cursor từ item cuối được trả**, không từ sentinel.
7. **Dựng predicate từ điển** theo tất cả trường và chiều sort.
8. **Ký và validate cursor** gồm tenant, filter, sort, page size, version và expiry phù hợp.
9. **Không coi keyset là snapshot**; công bố cách xử lý dữ liệu thay đổi giữa các trang.
10. **Ưu tiên compound index** phục vụ equality filter + sort và đo `explain`.
11. **Đo trang sâu và tenant lớn**, không chỉ benchmark page đầu trên collection nhỏ.
12. **Giới hạn page size, timeout, độ dài token**, xử lý malformed cursor trước khi gửi query.
13. **Không trả page rỗng khi timeout**; giữ riêng lỗi hạ tầng và hết kết quả.
14. **Đo count riêng** nếu UI thực sự cần tổng số bản ghi.
15. **Kiểm thử timestamps trùng**, data type, null/missing, delete/insert giữa các trang và multi-tenant.

## Kết luận

Trong MongoDB, **projection** quyết định trường nào được trả, **sort** định nghĩa thứ tự, **limit** chặn lượng document mỗi lượt và **keyset pagination** tiếp tục từ giá trị khóa cuối trang trước. Bốn thành phần phải được thiết kế **cùng nhau**: filter có tenant, sort có tie-breaker, cursor mang đầy đủ sort keys, predicate dùng đúng chiều so sánh và compound index phục vụ cả lọc lẫn sắp xếp. Khi dùng Java Sync Driver, nên viết query bằng builder, map document sang DTO, ký và kiểm tra cursor, đọc thêm một sentinel để xác định `hasMore`, đồng thời đo `explain` và p95/p99. Keyset giúp tránh nhược điểm offset sâu nhưng **không tự cung cấp snapshot nhất quán** khi dữ liệu thay đổi; hãy đặt hợp đồng độ mới phù hợp với nhu cầu nghiệp vụ và kiểm thử bằng dữ liệu có timestamp trùng, tenant khác, lỗi và cập nhật đồng thời.
