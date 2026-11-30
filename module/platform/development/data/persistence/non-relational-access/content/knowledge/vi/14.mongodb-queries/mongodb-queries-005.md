# Thứ tự trường trong chỉ mục và đối chiếu với truy vấn thực tế

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — ứng dụng Java truy cập các mô hình lưu trữ NoSQL dạng document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra, Neo4j; thực hành thiết kế đọc/ghi, đánh giá chỉ mục, tính nhất quán, giao dịch, mở rộng và xử lý lỗi.  
> **Chương:** Truy vấn MongoDB. Bài này tập trung vào **thứ tự các field trong compound index**, sự tương thích giữa **filter – sort – projection – pagination**, và cách kiểm tra **query plan cùng số liệu thực thi** thay vì suy đoán chỉ từ việc index đã tồn tại.

Một developer tạo chỉ mục `{ tenantId: 1, status: 1, createdAt: -1 }` và cho rằng mọi truy vấn lọc theo `tenantId` đều được tối ưu vì “có đủ các field”. Nhưng API lại cần danh sách *tất cả* trạng thái theo `createdAt DESC`, không có điều kiện cố định cho `status`. Index có thứ tự **tenant → status → thời gian**, nên không tạo ra một dải kết quả duy nhất được sắp xếp theo thời gian cho mọi status. MongoDB có thể phải quét nhiều khóa, sort bổ sung hoặc chọn một plan khác.

Bản chất vấn đề: **Compound index là một thứ tự sắp xếp các khóa**, không phải một tập hợp field không có thứ tự. Chọn index phải dựa trên truy vấn thực tế, phân bố dữ liệu, các phép so sánh và thứ tự trả kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích được thứ tự khóa trong compound index và **leftmost prefix**, phân biệt một chỉ mục chứa field với một chỉ mục **hỗ trợ tốt đường truy cập**.
2. Áp dụng nguyên tắc **Equality – Sort – Range (ESR)** như điểm xuất phát có điều kiện, không biến nó thành công thức đúng cho mọi workload.
3. Phân tích ảnh hưởng của hướng sắp xếp `1`/`-1`, tie-breaker `_id`, điều kiện `$in`/`$or`/`$ne`, sort theo nhiều field và truy vấn pagination.
4. Biết khi nào multikey, collation, partial index, projection, dạng dữ liệu BSON hay shard key làm kế hoạch khác kỳ vọng.
5. Đọc `explain("queryPlanner")`, `explain("executionStats")`, `IXSCAN`/`FETCH`/`COLLSCAN`/`SORT`, `totalKeysExamined`, `totalDocsExamined` và `nReturned` để đánh giá giả định.
6. Viết MongoDB Java Sync Driver dùng filter/sort/index rõ ràng, có giới hạn tenant và bảo vệ dữ liệu đầu vào.
7. Đề xuất thí nghiệm so sánh index dưới dữ liệu đại diện, cân nhắc chi phí write amplification và đo p95/p99 ở tầng Java.

## 2. Bắt đầu từ truy vấn chứ không bắt đầu từ tên index

Xét document trong collection `orders`:

```json
{
  "_id": "ord-104",
  "tenantId": "tenant-a",
  "status": "PAID",
  "createdAt": "2026-11-20T09:00:00Z",
  "amountMinor": 1999,
  "currency": "USD",
  "customerId": "cust-42",
  "tags": ["priority", "gift"]
}
```

`createdAt` trong ví dụ JSON dễ đọc được biểu diễn là chuỗi ISO; **khi lưu thật**, giả định nó có kiểu **BSON Date**, không phải chuỗi. Thứ tự và index bounds phải dùng đúng loại BSON đã lưu. `amountMinor` là signed integer phù hợp miền nghiệp vụ; không dùng `double` cho tiền cần chính xác.

Giả sử sản phẩm có năm truy vấn:

| Query name | Bộ lọc | Sort | Giới hạn/đầu ra |
| --- | --- | --- | --- |
| `recent_paid_orders` | `tenantId = ?`, `status = PAID`, `createdAt >= ?` | `createdAt DESC, _id DESC` | 20 đơn |
| `recent_orders_any_status` | `tenantId = ?` | `createdAt DESC, _id DESC` | 20 đơn |
| `paid_orders_by_amount` | `tenantId = ?`, `status = PAID`, `amountMinor >= ?` | `amountMinor ASC, _id ASC` | 50 đơn |
| `paid_orders_by_date_with_min_amount` | `tenantId = ?`, `status = PAID`, `amountMinor >= ?` | `createdAt DESC, _id DESC` | 20 đơn |
| `orders_by_customer` | `tenantId = ?`, `customerId = ?` | `createdAt DESC, _id DESC` | 20 đơn |

Đây là **năm query shape**, không phải năm tên khác nhau của cùng một truy vấn. Một index có thể phục vụ tốt vài shape, nhưng khó tối ưu toàn bộ nếu filter/sort xung đột nhau.

Trước khi thiết kế, cần có:

- **Đối tượng** được đọc: một đơn theo ID, trang danh sách, hay báo cáo đếm?
- **Predicate**: equality, range, `$in`, array membership, text search?
- **Sort**: field nào, chiều nào, có tie-breaker duy nhất?
- **Projection**: field nào thực sự cần trả?
- **Tính chọn lọc**: tenant lớn/nhỏ, status phổ biến/hiếm, range rộng/hẹp?
- **Tần suất và SLO**: query chạy bao nhiêu lần mỗi giây, p95/p99, tải ghi và thời gian chấp nhận?
- **Điều kiện bảo mật và nhất quán**: tenant filter bắt buộc, read preference/concern, sharding nếu có.

Một index chỉ có ý nghĩa khi đối chiếu với các yếu tố này.

## 3. Compound index là thứ tự từ trái sang phải

Ví dụ tạo chỉ mục trong `mongosh`:

```javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: -1 },
  { name: "ix_orders_tenant_status_recent" }
);
```

Các khóa index có thứ tự từ trái sang phải theo tuple:

```text
(tenantId ASC, status ASC, createdAt DESC, _id DESC)

tenant-a / CANCELLED / 2026-11-29 / ord-9
tenant-a / CANCELLED / 2026-11-28 / ord-7
tenant-a / PAID      / 2026-11-29 / ord-8
tenant-a / PAID      / 2026-11-27 / ord-6
tenant-b / PAID      / 2026-11-29 / ord-3
...
```

Những dòng trên minh họa **cách nhóm và sắp xếp khóa**, không phải dump thực tế từ MongoDB. Bản chất là: khi khóa đứng trước đã cố định, các khóa phía sau mới tạo thành dải có thứ tự hữu ích.

### 3.1. Leftmost prefix giúp ích như thế nào?

| Query filter / sort | Đánh giá ban đầu đối với index trên | Vì sao |
| --- | --- | --- |
| `tenantId = ?` | Có thể dùng prefix `tenantId` | Truy cập một dải tenant, nhưng dải có thể rất lớn |
| `tenantId = ? AND status = ?` | Phù hợp prefix hai field | Thu hẹp theo tenant rồi status |
| `tenantId = ? AND status = ? ORDER BY createdAt DESC, _id DESC` | Có thể tận dụng thứ tự ngay trong dải | Hai field đứng trước là equality |
| `status = ?`, không lọc tenant | Không có prefix tenant liên tục thích hợp | Không thể mặc định seek hiệu quả theo field thứ hai |
| `tenantId = ? ORDER BY createdAt DESC`, không lọc status | Có thể dùng tenant prefix nhưng **không có global date order** qua mọi status | Date nằm sau status chưa cố định |
| `tenantId = ? AND status = ? AND createdAt >= ?` | Index có thể giới hạn range theo ngày trong dải tenant/status | Mức hiệu quả phụ thuộc selectivity và sort |

**Quan trọng:** MongoDB optimizer không tuyệt đối cấm dùng index khi thiếu field đầu; có thể scan index hoặc áp các chiến lược khác. Điều cần tránh là suy ra index sẽ cung cấp **seek hẹp hoặc sort tự nhiên** trên một suffix nếu thiếu equality của những field trước.

### 3.2. Thứ tự field trong query JSON không phải thứ tự khóa index

Hai truy vấn sau về mặt predicate giao hoán thường diễn đạt cùng tập điều kiện:

```javascript
db.orders.find({ tenantId: "tenant-a", status: "PAID" });

db.orders.find({ status: "PAID", tenantId: "tenant-a" });
```

Không cần đảo thứ tự trường trong JSON filter để “khớp” index. Điều quyết định là **cấu trúc index và kiểu điều kiện** sau khi query planner xử lý, không phải vị trí viết `tenantId` trước hay `status` trước trong code.

## 4. ESR: Equality – Sort – Range là điểm xuất phát

ESR được dùng như nguyên tắc thiết kế compound index:

1. **E — Equality:** Những field so sánh bằng (`=`), ví dụ `tenantId` và `status`.
2. **S — Sort:** Những field cần đọc theo thứ tự, ví dụ `createdAt DESC, _id DESC`.
3. **R — Range:** Những field điều kiện phạm vi (`$gt`, `$gte`, `$lt`, `$lte`), ví dụ `amountMinor >= 1000`.

Với truy vấn:

```javascript
db.orders.find({
  tenantId: "tenant-a",
  status: "PAID",
  amountMinor: { $gte: 1000 }
}).sort({ createdAt: -1, _id: -1 }).limit(20);
```

Index theo **ESR** ứng viên:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1,
  amountMinor: 1
});
```

Hai equality cô lập tenant/status, index đọc theo thời gian để trả 20 kết quả **theo thứ tự**; điều kiện `amountMinor >= 1000` có thể được áp trên khóa index, nhưng vì đứng sau cặp sort field nên **không nhất thiết thu hẹp quét thành một range nhỏ**. Nếu rất ít đơn đạt amount threshold, query có thể phải duyệt nhiều khóa để tìm đủ 20 kết quả.

Index **ERS** (Equality – Range – Sort) ứng viên:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  amountMinor: 1,
  createdAt: -1,
  _id: -1
});
```

Index này có thể cắt range tiền tốt hơn, nhưng sau khi `amountMinor` chạy qua **nhiều giá trị**, kết quả không được sắp xếp toàn cục theo ngày. Query có thể cần bước `SORT`/top-k trên các bản ghi phù hợp.

### 4.1. Chọn ESR hay ERS theo phân bố dữ liệu

| Tình huống | Ứng viên cần thử | Vì sao |
| --- | --- | --- |
| Phần lớn đơn PAID đạt ngưỡng tiền; cần trang mới nhất | **ESR** | Đọc theo sort và dừng sớm khi đủ số kết quả |
| Chỉ 0,01% đơn đạt amount threshold; truy vấn vẫn cần sort | **ERS** có thể tốt hơn | Giảm rất mạnh tập ứng viên trước khi sắp xếp |
| Chỉ lọc `tenantId, status` rồi sort thời gian | Index equality + sort | Không có range thêm; thiết kế đơn giản |
| Không sort nhưng lọc tiền ở một khoảng hẹp | Equality + range | Ưu tiên thu hẹp dải khóa |
| Nhiều tenant/status có selectivity rất khác nhau | Cần đo nhiều tập tham số | Một hint hoặc index duy nhất có thể không tối ưu mọi tenant |

**Không có câu trả lời “luôn sort trước range” hoặc “luôn field chọn lọc nhất trước”.** ESR là heuristic; điều kiện range rất chọn lọc có thể khiến ERS đáng thử. Quyết định dựa trên số khóa/document thực đọc và latency, kể cả chi phí sort.

### 4.2. Thứ tự giữa nhiều equality field

Nếu **cả `tenantId` và `status` luôn là equality**, thứ tự của chúng có thể cho phép cùng query shape sử dụng index tốt, nhưng khác nhau về **khả năng tái sử dụng prefix**:

- `{ tenantId: 1, status: 1, createdAt: -1 }` hỗ trợ các truy vấn chỉ lọc tenant tốt hơn ở prefix.
- `{ status: 1, tenantId: 1, createdAt: -1 }` có prefix status, có thể phù hợp workload toàn hệ theo status.
- Với dữ liệu đa tenant, filter bảo mật `tenantId` nên luôn được áp; không bỏ điều kiện tenant chỉ để tăng tốc.

Đừng dùng “field có nhiều giá trị phân biệt nhất luôn phải đứng đầu” như quy luật bất biến. Thứ tự equality còn chịu ảnh hưởng bởi **tập query khác, prefix được dùng lại, sharding, sort và mục tiêu quản trị index**.

## 5. Hướng sắp xếp 1/-1 và điều kiện khớp sort

Trong index:

```javascript
{ tenantId: 1, status: 1, createdAt: -1, _id: -1 }
```

Với `tenantId` và `status` đã cố định, thứ tự khóa còn lại là `createdAt DESC, _id DESC`. Query dùng sort đúng hai field này có thể đi theo index.

Một index có thể được duyệt **ngược chiều**; ví dụ:

```javascript
// Trong dải tenant/status đã cố định:
.sort({ createdAt: -1, _id: -1 })  // cùng chiều index
.sort({ createdAt:  1, _id:  1 })  // ngược chiều toàn bộ suffix
```

Cả hai hướng trên có thể được hỗ trợ. Tuy nhiên:

```javascript
.sort({ createdAt: -1, _id: 1 })
```

không phải chiều ban đầu cũng không phải đảo **toàn bộ** hai field, nên không thể mặc định index đó đáp ứng trực tiếp. Có thể phải tạo index khác nếu shape này rất quan trọng.

### 5.1. Sort trên field không thuộc prefix

Index `{ tenantId: 1, status: 1, createdAt: -1 }` có thể giúp sort `createdAt` khi query cố định **cả `tenantId` và `status`**. Nếu thiếu equality trên `status`, thứ tự toàn tập theo `createdAt` bị chia thành nhiều nhóm status. Đây là lỗi thiết kế phổ biến khi API muốn “mọi đơn mới nhất”, không phải “đơn mới nhất của từng trạng thái”.

Muốn hỗ trợ query thứ hai:

```javascript
db.orders.find({ tenantId: "tenant-a" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20);
```

một index khác có thể hợp lý:

```javascript
db.orders.createIndex(
  { tenantId: 1, createdAt: -1, _id: -1 },
  { name: "ix_orders_tenant_recent" }
);
```

Đây là ví dụ **hai query shape cần hai đường truy cập khác nhau**, không phải quy tắc “phải tạo một index cho mọi câu lệnh”. Nếu workload ít và dữ liệu nhỏ, có thể chấp nhận scan/sort có kiểm soát thay vì tăng chi phí ghi.

### 5.2. Tie-breaker giúp phân trang ổn định

Nhiều đơn có thể có cùng `createdAt` tới mili giây. Sort chỉ theo ngày tạo:

```javascript
.sort({ createdAt: -1 })
```

không định nghĩa thứ tự tuyệt đối giữa các document cùng timestamp. Thêm `_id` cùng hướng:

```javascript
.sort({ createdAt: -1, _id: -1 })
```

tạo một thứ tự tổng theo dữ liệu đang có vì `_id` duy nhất. Nếu sort khác hợp đồng API, index cũng phải được đối chiếu theo thứ tự đó. Nếu dùng ID chuỗi, bảo đảm kiểu và quy tắc so sánh phù hợp; nếu dùng `ObjectId`, ứng dụng không nên tự chuyển token thành string rồi so sánh sai BSON type.

## 6. Ma trận thiết kế theo các truy vấn thật

Từ năm query ở mục 2, một bộ index **ứng viên**:

| Query | Index ứng viên | Điều kỳ vọng | Cần xác minh |
| --- | --- | --- | --- |
| `recent_paid_orders` | `{tenantId:1,status:1,createdAt:-1,_id:-1}` | Equality prefix + date range/sort | Có `IXSCAN` bounds phù hợp, không sort lớn |
| `recent_orders_any_status` | `{tenantId:1,createdAt:-1,_id:-1}` | Sort xuyên các status trong tenant | Trả 20 kết quả với số khóa đọc hợp lý |
| `paid_orders_by_amount` | `{tenantId:1,status:1,amountMinor:1,_id:1}` | Range theo tiền, sort cùng range và ID | Không quét rộng khi ngưỡng thay đổi |
| `paid_orders_by_date_with_min_amount` | ESR hoặc ERS, phải đo | Cân bằng range selectivity và sort | Keys examined, sort stage, latency theo threshold |
| `orders_by_customer` | `{tenantId:1,customerId:1,createdAt:-1,_id:-1}` | Trả lịch sử theo customer | Cần số index này theo lưu lượng thực? |

Không vội tạo đủ năm index. Đánh giá **tần suất truy vấn, kích thước collection, tỷ lệ update/insert, RAM và đặc điểm dữ liệu** trước. Nhiều index trùng prefix có thể dư thừa đối với một số shape, nhưng việc xóa index cũng cần thận trọng vì unique/partial/collation/TTL hay query khác có thể phụ thuộc vào chúng.

### 6.1. Ví dụ lọc một tenant nhưng sort theo status

Xét:

```javascript
db.orders.find({ tenantId: "tenant-a" })
  .sort({ status: 1, createdAt: -1 })
  .limit(20);
```

Index `{tenantId:1,status:1,createdAt:-1}` thực sự **có thể hỗ trợ sort này**, dù `status` không được filter, vì query yêu cầu sort theo chính `status` trước rồi mới đến `createdAt`. Điều này khác query `sort({createdAt:-1})` bỏ qua status. Phải phân biệt **field thiếu trong filter** với **field thiếu trong sort**.

### 6.2. Truy vấn chỉ theo `_id`

Nếu API đọc một đơn cụ thể:

```javascript
db.orders.findOne({ _id: "ord-104", tenantId: "tenant-a" });
```

MongoDB có index unique mặc định trên `_id`. Truy vấn có thể tìm đúng một document theo `_id` rồi kiểm tra tenant; không nhất thiết cần compound index mới chỉ vì filter có tenantId. Dù vậy, **điều kiện tenant vẫn bắt buộc để phân quyền**. Kiểm tra plan thực tế trước khi thêm index không cần thiết.

## 7. Điều kiện range, $in, $or và toán tử ít chọn lọc

### 7.1. Range có thể dừng một phần chỉ mục

Các phép `$gt`, `$gte`, `$lt`, `$lte` tạo phạm vi. Nếu index:

```javascript
{ tenantId: 1, status: 1, amountMinor: 1, createdAt: -1 }
```

thì filter `amountMinor >= 1000` tạo nhiều giá trị tiền trong cùng tenant/status. Query yêu cầu sort chỉ theo `createdAt` không còn có thứ tự global theo date trên toàn range tiền. Có thể cần sort bổ sung. Không suy từ “cả amount và date đều có trong index” sang việc sort được tối ưu.

### 7.2. $in không nên bị đánh đồng tuyệt đối với equality

```javascript
db.orders.find({
  tenantId: "tenant-a",
  status: { $in: ["PAID", "SHIPPED"] }
}).sort({ createdAt: -1, _id: -1 });
```

Optimizer có thể tạo các dải index và merge kết quả được sắp xếp trong những điều kiện phù hợp. Hiệu năng phụ thuộc **số phần tử trong `$in`, kiểu sort, planner và phiên bản**. Không xem `$in` luôn tương đương một equality duy nhất, nhất là khi danh sách rất dài. Xem các stage merge/sort thật trong `explain` thay vì dựa vào một ngưỡng số phần tử truyền miệng.

### 7.3. $or có thể dùng nhiều nhánh truy cập

```javascript
db.orders.find({
  tenantId: "tenant-a",
  $or: [
    { status: "PAID" },
    { amountMinor: { $gte: 100000 } }
  ]
});
```

Một query `$or` có thể dùng các index khác nhau cho từng nhánh khi thích hợp; nếu có nhánh không được hỗ trợ hiệu quả, kế hoạch tổng thể có thể khác kỳ vọng. Kiểm tra từng nhánh, số bản ghi examined và các bước hợp nhất/dedup.

### 7.4. $ne, $nin, regex và phủ định

- `$ne`/`$nin` có thể ít chọn lọc vì phần lớn document đều thỏa điều kiện; index scan có thể vẫn rộng.
- Regex có tiền tố cố định và điều kiện tương thích có thể tận dụng một số dạng index hiệu quả hơn regex không neo đầu; không coi mọi regex là index-friendly.
- Các điều kiện lọc sau khi fetch nhiều document có thể làm `totalDocsExamined` cao dù index xuất hiện trong plan.
- Khi filter dựa trên giá trị computed, cast tại runtime hoặc transformation, cần kiểm tra optimizer có thể khai thác index của field gốc không.

**Mục tiêu không phải cấm các toán tử này**, mà là biết dữ liệu/cấu trúc nào khiến chúng đắt và đo bằng output thực tế.

## 8. Multikey index: array làm thay đổi đường truy vấn

MongoDB tạo **multikey index** khi một field được index chứa mảng. Ví dụ:

```javascript
db.orders.createIndex({ tenantId: 1, tags: 1 });

db.orders.find({
  tenantId: "tenant-a",
  tags: "priority"
});
```

Một document có nhiều tag tạo nhiều khóa index tương ứng. Điều này hữu ích cho tìm phần tử mảng, nhưng khác index trên scalar về cardinality và một số khả năng sort/covering.

### 8.1. Bẫy compound multikey và “parallel arrays”

Với compound multikey index, MongoDB có ràng buộc khi **nhiều field được index chứa array trên cùng document**. Đừng thiết kế index trên hai mảng độc lập rồi giả định MongoDB sẽ tạo mọi tích Descartes khóa như mong muốn; việc tạo index hoặc insert document có thể bị từ chối nếu vi phạm giới hạn multikey. Chọn mô hình dữ liệu/index theo pattern truy vấn thực tế.

### 8.2. Nhiều điều kiện trên cùng một mảng object

Giả sử `items` chứa:

```json
[
  { "sku": "A", "quantity": 1 },
  { "sku": "B", "quantity": 10 }
]
```

Truy vấn:

```javascript
db.orders.find({
  "items.sku": "A",
  "items.quantity": { $gte: 10 }
});
```

có thể được đáp ứng bởi **hai phần tử khác nhau** của array (A có quantity 1 và B có quantity 10). Nếu cần **cùng phần tử** vừa sku A vừa quantity >= 10, dùng `$elemMatch`:

```javascript
db.orders.find({
  items: {
    $elemMatch: { sku: "A", quantity: { $gte: 10 } }
  }
});
```

Điều này không chỉ ảnh hưởng tính đúng đắn mà còn cách index bounds của multikey được kết hợp. Index không thể sửa lỗi ngữ nghĩa của predicate sai.

### 8.3. Sort trên array và covered query

Sort với field multikey có giới hạn riêng: optimizer có thể cần `SORT` dù có index, phụ thuộc bounds và đường sort. Một multikey index cũng không mặc nhiên cover projection chứa chính giá trị array. **Kiểm chứng** bằng `explain`, không chuyển các quy tắc scalar sang array một cách máy móc.

## 9. Collation, kiểu BSON, partial và sparse indexes

### 9.1. Collation phải phù hợp ngữ nghĩa so sánh

Ví dụ tên người dùng cần so sánh/sort theo quy tắc ngôn ngữ và không phân biệt chữ hoa/chữ thường. Index tạo với collation:

```javascript
db.customers.createIndex(
  { tenantId: 1, displayName: 1 },
  {
    name: "ix_customers_tenant_name_locale",
    collation: { locale: "vi", strength: 2 }
  }
);
```

Truy vấn dùng collation tương thích:

```javascript
db.customers.find({
  tenantId: "tenant-a",
  displayName: "Lan"
}).collation({ locale: "vi", strength: 2 });
```

Index dùng collation khác truy vấn có thể không hỗ trợ phần so sánh/sort chuỗi như mong đợi. Với một số compound index, các phần prefix không phải chuỗi có thể vẫn hữu ích theo điều kiện, nhưng **đừng suy ra toàn bộ key index được khai thác đúng** khi collation không tương thích. Kiểm tra `winningPlan` và kết quả thực tế.

### 9.2. Kiểu BSON không nhất quán

Nếu `createdAt` trong một số document là string, số khác là BSON Date, sort và range theo date có thể cho kết quả khác kỳ vọng. Tương tự, `amountMinor` lúc NumberLong lúc string làm predicate range không còn diễn đạt cùng miền dữ liệu. Chuẩn hóa schema, validate khi ghi và migration dữ liệu cũ trước khi đổ lỗi cho index.

### 9.3. Partial index giảm chi phí nếu filter bao hàm điều kiện

Giả sử schema định nghĩa `isDeleted` là Boolean bắt buộc và phần lớn API chỉ xem đơn chưa xóa:

```javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: -1 },
  {
    name: "ix_active_orders_status_recent",
    partialFilterExpression: { isDeleted: false }
  }
);
```

Đây là index **chỉ chứa document thỏa partial predicate**. Để dùng cho query mà không bỏ sót dữ liệu, optimizer cần xác định query **bao hàm điều kiện của partial index**. Một query không nêu điều kiện xóa, hoặc diễn đạt điều kiện khác về mặt ngữ nghĩa, có thể không dùng được index này cho kết quả đầy đủ.

Ví dụ filter có điều kiện phù hợp:

```javascript
db.orders.find({
  tenantId: "tenant-a",
  status: "PAID",
  isDeleted: false
}).sort({ createdAt: -1, _id: -1 }).limit(20);
```

**Partial index không mặc định đúng cho query chỉ lọc `deletedAt: null`**: điều kiện đó có thể khớp cả missing và explicit null, nhưng không hàm ý `isDeleted: false` theo semantics truy vấn. Phải chuẩn hóa trạng thái soft delete và dùng predicate khớp với partial index; không đưa `$exists: false` vào `partialFilterExpression` như thể đó là toán tử được hỗ trợ.

### 9.4. Sparse, unique, TTL, hashed, wildcard: mỗi loại có hợp đồng riêng

- **Sparse index** bỏ qua document thiếu indexed field theo quy tắc sparse, nên query cần đầy đủ bản ghi có thể không dùng được.
- **Unique index** bảo đảm duy nhất theo khóa/index semantics; compound unique như `{tenantId:1,externalId:1}` bảo vệ cặp, khác index chỉ để tăng tốc.
- **TTL index** hỗ trợ xóa theo hạn nhưng không giải quyết sort/range chung và không bảo đảm xóa ngay tại thời điểm hết hạn.
- **Hashed index** phục vụ một số pattern equality/phân phối, không thay cho index giữ thứ tự phù hợp range/sort.
- **Wildcard index** có thể phù hợp schema động, nhưng không miễn yêu cầu xem đường truy cập, kích thước và giới hạn sử dụng.

Không bỏ hoặc thay một index chỉ vì nó trùng tên field với index khác; có thể nó đang bảo vệ **ràng buộc dữ liệu** hoặc **query semantics** khác.

## 10. Covered query và projection: khi nào có thể giảm FETCH?

Một truy vấn được xem là **covered** khi MongoDB có thể đáp ứng các field dùng để lọc và các field trả ra bằng index, không cần lấy document gốc, theo các điều kiện của loại index và truy vấn.

Giả sử có index:

```javascript
{ tenantId: 1, status: 1, createdAt: -1, _id: -1 }
```

và truy vấn:

```javascript
db.orders.find(
  { tenantId: "tenant-a", status: "PAID" },
  { _id: 1, createdAt: 1, status: 1, tenantId: 1 }
).sort({ createdAt: -1, _id: -1 }).limit(20);
```

Nó là **ứng viên** cho covered query vì filter, sort và projection đều dùng field của index. Cần xác minh `totalDocsExamined` thấp, trong trường hợp thực sự covered có thể bằng 0. Nếu projection thêm `shipping.addressLine` không có trong index, engine thường phải `FETCH` document để lấy field đó.

Lưu ý:

- Trong projection, `_id` được trả mặc định nếu không tắt; để loại bỏ, đặt `_id:0`.
- **Index covering không phải lý do tự động nhồi mọi field vào compound index**. Index rất rộng làm tốn RAM/disk, tăng chi phí ghi và hạn chế cache.
- Một số index dạng multikey, partial, collation hay điều kiện expression có hạn chế covering; phải xem plan/version.
- Projection chỉ giảm dữ liệu trả về, **không phải kiểm tra authorization**; API vẫn phải lọc theo quyền và tenant.

## 11. Đọc explain đúng: có IXSCAN chưa đủ kết luận

### 11.1. Dùng queryPlanner và executionStats có mục đích

Trong `mongosh`:

```javascript
const q = db.orders.find({
  tenantId: "tenant-a",
  status: "PAID",
  createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
}).sort({ createdAt: -1, _id: -1 }).limit(20);

q.explain("queryPlanner");

// Đo thực thi khi đã đánh giá phạm vi/tải; không chạy explain
// với query cực nặng trên production một cách tùy tiện.
db.orders.find({
  tenantId: "tenant-a",
  status: "PAID",
  createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
}).sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats");
```

Các mức phổ biến:

| Mức | Dùng để làm gì? | Giới hạn |
| --- | --- | --- |
| `queryPlanner` | Xem winning plan, index và các candidate được cân nhắc | Không có đầy đủ số liệu runtime |
| `executionStats` | Kiểm tra số index keys/docs examined, số kết quả, thống kê execution | Có chi phí chạy query; không đồng nghĩa p95 ứng dụng |
| `allPlansExecution` | Điều tra thông tin ứng viên trong quá trình chọn plan | Phụ thuộc phiên bản/engine; overhead và mức thống kê có giới hạn |

Tên stage và cấu trúc output thay đổi giữa **classic execution engine**, **slot-based execution (SBE)**, phiên bản MongoDB và loại truy vấn. Không viết logic phân tích chỉ dựa vào một đường JSON cố định mà chưa kiểm chứng.

### 11.2. Các dấu hiệu cần xem

| Dấu hiệu | Câu hỏi nên hỏi | Cảnh báo |
| --- | --- | --- |
| `IXSCAN` | Index nào được dùng? Bounds có hẹp theo tenant/status/date không? | IXSCAN vẫn có thể quét rất nhiều key |
| `COLLSCAN` | Vì sao collection scan được chọn? | Có thể hợp lý với collection rất nhỏ hoặc selectivity thấp |
| `FETCH` | Có bao nhiêu document phải đọc từ collection? | Cần lấy field ngoài index hoặc filter sau index |
| `SORT`/top-k sort | Có phải sort thêm nhiều candidate? | Không phải mọi sort đều tệ; phụ thuộc số lượng và memory |
| `totalKeysExamined` | Đọc bao nhiêu index entries? | Không nhất thiết gần `nReturned` khi filter phụ ít chọn lọc |
| `totalDocsExamined` | Có bao nhiêu document bị kiểm tra? | Có thể bằng 0 nếu query covered thực sự |
| `nReturned` | Số kết quả cuối cùng | `LIMIT 20` không hứa chỉ đọc 20 candidate |
| `indexBounds` | Dải scan ứng với equality/range ra sao? | Phải hiểu collation và BSON type |
| Sort/spill memory hoặc disk | Có phát sinh chi phí trung gian lớn không? | Cần đo trên dữ liệu đại diện |
| Shard targeting/merge | Có phải scatter-gather và merge sort giữa shard? | Index tốt trên từng shard chưa chắc routing tốt |

### 11.3. Đọc tỷ số scan amplification

Ví dụ **minh họa, không phải số đo hệ thống thật**:

```json
{
  "executionStats": {
    "nReturned": 20,
    "totalKeysExamined": 900000,
    "totalDocsExamined": 120000
  }
}
```

Một index được dùng nhưng phải đi qua 900.000 key để trả 20 document. Đây là tín hiệu mạnh để điều tra index bounds và query shape. So sánh với output **minh họa** sau khi thay index:

```json
{
  "executionStats": {
    "nReturned": 20,
    "totalKeysExamined": 24,
    "totalDocsExamined": 20
  }
}
```

Chỉ số tốt hơn là bằng chứng **chi phí đọc giảm cho đúng tập tham số đang đo**. Nó chưa chứng minh p95 của API dưới tải, cũng chưa tính chi phí tạo và duy trì index. Với query không có kết quả, ratio `examined/returned` vô nghĩa vì mẫu số bằng 0; báo trực tiếp số khóa/document đã đọc.

### 11.4. Những gì explain không tự trả lời

- Thời gian Java chờ pool, chọn server, round-trip mạng, deserialize và fetch batch.
- Mức độ nhất quán/khả năng failover và ảnh hưởng write concern của thao tác khác.
- Tập tham số khác tenant hoặc range có phân bố khác nhau.
- Tỷ lệ chậm p95/p99 dưới nhiều client concurrent.
- Chi phí cập nhật một index mới khi insert/update/delete.
- Tính đúng đắn nghiệp vụ khi sort/pagination giữa những trang có ghi đồng thời.

**Plan là bằng chứng về đường truy cập, không phải toàn bộ SLO.**

## 12. Ví dụ MongoDB Java Sync Driver: lọc, sort, tạo index và explain

### 12.1. Kết nối và dựng index theo migration

Giả sử `database` là `MongoDatabase` được cấu hình với URI/TLS và pooling phù hợp; `orders` là `MongoCollection<Document>`. Tạo index trong migration hoặc công đoạn triển khai, **không lặp mỗi HTTP request**:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import org.bson.Document;

MongoCollection<Document> orders =
    database.getCollection("orders");

String indexName = orders.createIndex(
    Indexes.compoundIndex(
        Indexes.ascending("tenantId", "status"),
        Indexes.descending("createdAt", "_id")
    ),
    new IndexOptions().name("ix_orders_tenant_status_recent")
);
```

Trước khi triển khai production, đánh giá thời gian build, tài nguyên, kích thước index và yêu cầu rollback. Tên index là metadata, không phải bằng chứng plan sẽ sử dụng nó.

### 12.2. Đọc trang đúng tenant và thứ tự

```java
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Sorts.*;
import static com.mongodb.client.model.Projections.*;

import org.bson.conversions.Bson;
import org.bson.Document;
import java.util.Date;
import java.util.ArrayList;
import java.util.List;

Bson filter = and(
    eq("tenantId", tenantId),
    eq("status", "PAID"),
    gte("createdAt", fromDate)
);
Bson sort = orderBy(
    descending("createdAt"),
    descending("_id")
);

List<Document> page = orders.find(filter)
    .sort(sort)
    .projection(fields(
        include("_id", "tenantId", "status", "createdAt", "amountMinor")
    ))
    .limit(20)
    .into(new ArrayList<>());
```

`tenantId` phải lấy từ authentication/authorization; `fromDate` là `java.util.Date` tương ứng BSON Date, không lấy chuỗi thời gian chưa validate. Projection có `amountMinor` ngoài index, nên query trên **không nhất thiết covered**. Nếu trả kết quả ra HTTP, còn cần encode cursor ổn định và ẩn các field không được phép truy cập.

### 12.3. Explain từ Java

Với API driver phiên bản hỗ trợ `FindIterable.explain`:

```java
import com.mongodb.ExplainVerbosity;
import org.bson.Document;

Document explanation = orders
    .find(filter)
    .sort(sort)
    .limit(20)
    .explain(ExplainVerbosity.EXECUTION_STATS);

Document stats = explanation.get("executionStats", Document.class);
long returned = stats.get("nReturned", Number.class).longValue();
long keys = stats.get("totalKeysExamined", Number.class).longValue();
long docs = stats.get("totalDocsExamined", Number.class).longValue();

System.out.printf(
    "query=recent_paid_orders returned=%d keys=%d docs=%d%n",
    returned, keys, docs
);
```

Ví dụ dành cho **staging/điều tra có kiểm soát**; không chạy explain cho mỗi request API. Trong một số phiên bản/engine, đường dẫn thống kê hoặc stage có thể khác; cần kiểm tra actual output và điều kiện query. Không đưa toàn bộ kết quả explain chứa thông tin filter hoặc định danh thật lên log không có kiểm soát.

### 12.4. Khi cần so sánh bằng hint

Trong môi trường thử nghiệm, có thể buộc một index để làm thí nghiệm:

```javascript
db.orders.find({
  tenantId: "tenant-a",
  status: "PAID"
})
.sort({ createdAt: -1, _id: -1 })
.hint("ix_orders_tenant_status_recent")
.limit(20)
.explain("executionStats");
```

**Hint là công cụ kiểm tra giả thuyết**, không phải bằng chứng index đó tối ưu cho mọi tenant, mọi range và mọi version. Hint cố định có thể phản tác dụng khi dữ liệu, phân bố hoặc index thay đổi. So sánh cùng workload **có và không hint**, ghi rõ nguồn tham số và xác minh kết quả đúng.

## 13. Pagination: field order phải khớp với seek cursor

Giả sử API sắp xếp:

```javascript
.sort({ createdAt: -1, _id: -1 }).limit(20);
```

Trang kế tiếp sau document cuối cùng có `createdAt = T` và `_id = I` dùng điều kiện:

```javascript
db.orders.find({
  tenantId: "tenant-a",
  status: "PAID",
  $or: [
    { createdAt: { $lt: T } },
    { createdAt: T, _id: { $lt: I } }
  ]
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
```

**`T` và `I` ở ví dụ là tham số đã decode đúng BSON type**, không phải string tùy tiện. Sort theo ngày rồi ID giúp xử lý trường hợp nhiều document cùng timestamp. Trong Java:

```java
Bson cursorFilter = or(
    lt("createdAt", lastCreatedAt),
    and(
        eq("createdAt", lastCreatedAt),
        lt("_id", lastId)
    )
);

Bson pageFilter = and(
    eq("tenantId", tenantId),
    eq("status", "PAID"),
    cursorFilter
);

List<Document> next = orders.find(pageFilter)
    .sort(orderBy(descending("createdAt"), descending("_id")))
    .limit(20)
    .into(new ArrayList<>());
```

Index ứng viên vẫn là `{tenantId:1,status:1,createdAt:-1,_id:-1}`; nhưng **predicate `$or` có thể tạo đường truy cập phức tạp**. Đọc explain của trang đầu, trang giữa và trang sâu, đặc biệt khi tỷ lệ trùng timestamp cao.

Cần ghi `sort`, filter chính và tenant vào token hoặc ký/verify token để tránh client thay đổi cursor và truy cập sai dữ liệu. Seek/keyset pagination giúp tránh quét offset sâu, **không tự tạo snapshot** nếu dữ liệu liên tục được thêm/sửa/xóa. Khi yêu cầu snapshot consistency, phải chọn hợp đồng đọc và cơ chế MongoDB phù hợp thay vì chỉ đổi index.

## 14. Kiểm tra từ query planner đến latency thực tế

### 14.1. Quy trình đo công bằng

1. Ghi lại **query shape** (filter, sort, projection, limit, collation, read preference/concern) và tham số test.
2. Ghi thống kê dataset: tổng document, tenant lớn/nhỏ, tỷ lệ `status`, khoảng ngày, số lượng tag, dữ liệu đã soft-delete, schema version.
3. Dùng `explain` để đo plan cơ sở; lưu index name, bounds, `nReturned`, keys/docs examined, sort, shard targeting.
4. Đề xuất **một** thay đổi index hoặc query cụ thể; không đổi cả filter, projection, concurrency và index trong cùng phép thử rồi tự kết luận nguyên nhân.
5. Chạy lại trên cùng dữ liệu/tải và nhiều phân bố tham số; ghi bằng chứng before/after.
6. Đo Java end-to-end p50/p95/p99 và timeout rate, không chỉ millisecond ở `executionStats`.
7. Kiểm tra chi phí ghi, dung lượng index, memory/IO, cache, quá trình build, write amplification và replica lag.
8. Test **correctness**: tenant isolation, thứ tự tổng, không missing/duplicate do paging, BSON types, kết quả lọc và quyền.
9. Thử concurrency, tải tăng, cache lạnh/nóng và failover trong môi trường được phép.
10. Quyết định giữ, điều chỉnh hoặc bỏ index dựa trên SLO và **toàn bộ workload**, không theo một screenshot plan.

### 14.2. Ma trận tham số cần đo

| Trường hợp | Ví dụ | Vì sao phải đo |
| --- | --- | --- |
| Tenant nhỏ | 500 order | Full scan có thể vẫn nhanh; optimizer lựa chọn khác |
| Tenant rất lớn | 10 triệu order | Index prefix và sort trở nên quan trọng |
| Status phổ biến | PAID = 80% | Equality không thu hẹp nhiều |
| Status hiếm | FAILED = 0,1% | Index theo status có lợi hơn |
| Range tiền thấp | `amount >= 100` khớp 95% | ESR có thể thuận lợi |
| Range tiền rất cao | `amount >= 1.000.000` khớp 0,02% | ERS đáng thử |
| Trang đầu | LIMIT 20 | Có thể dừng sớm |
| Trang sâu/seek | Cursor ngày rất cũ | Khả năng scan và phân bố khác |
| Có sort mảng/collation | tags/name | Các giới hạn index khác scalar |
| Ghi đồng thời nhiều | Insert/update/delete song song | Index mới tăng chi phí ghi |

Các con số trong bảng là **giả định minh họa**, không phải số đo production. Với shard cluster còn cần theo dõi một query có **targeted shard** hay `scatter-gather` và bước merge sort tại router. Index tốt trên từng shard không sửa được shard key/routing không phù hợp.

### 14.3. Đo từ Java

```java
long started = System.nanoTime();
try {
    List<Document> result = orders.find(filter)
        .sort(sort)
        .limit(20)
        .into(new ArrayList<>());
    recordResultCount("recent_paid_orders", result.size());
} finally {
    recordLatency(
        "mongodb",
        "recent_paid_orders",
        System.nanoTime() - started
    );
}
```

`recordLatency` và `recordResultCount` là helper metrics của ứng dụng (ví dụ triển khai bằng Micrometer/OpenTelemetry), không phải API driver. Đo latency gồm connection pool/network/deserialize; với reactive driver, phải đo tới thời điểm **tiêu thụ kết quả**, không dừng khi mới tạo publisher. Không dùng `userId` hoặc raw tenant ID làm nhãn metric cardinality rất cao.

## 15. Chi phí viết chỉ mục: tối ưu đọc có thể làm chậm ghi

Mỗi insert, delete và một số update trên field được index phải cập nhật những index liên quan. Nếu một collection có nhiều compound index rộng:

- Write latency và throughput có thể xấu đi, đặc biệt với workload ghi mạnh.
- Index chiếm thêm RAM/storage, gây áp lực cache và disk I/O.
- Việc tạo/rebuild index cần kế hoạch resource, rollout và theo dõi.
- Các sửa field indexed và thay đổi mảng multikey có thể làm tăng write amplification.
- Unique/partial/TTL indexes có ý nghĩa ràng buộc riêng; không bỏ chúng chỉ để tối ưu dung lượng.
- Ở sharded cluster, index design liên quan shard routing, dữ liệu lệch, phân bố load và yêu cầu triển khai.

Một quyết định cần ghi nhận:

```text
queryName: recent_paid_orders
indexCandidate: tenantId,status,createdAt(desc),_id(desc)
before: examined/returned, sort, p95, p99
after:  examined/returned, sort, p95, p99
writeImpact: insert/update/delete latency, index size, memory
correctness: filters, pagination, tenant isolation
decision: keep / revert / another experiment
```

Nếu tăng tốc một endpoint hiếm dùng nhưng khiến các ghi quan trọng chậm mạnh, phương án ấy có thể không đáng giữ.

## 16. Phân tích trường hợp: index có đủ field nhưng vẫn chậm

**Tình huống minh họa:** Collection có 8 triệu order; 60% `status=PAID`, tenant lớn nhất chiếm 30% dữ liệu. Có sẵn:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  amountMinor: 1,
  createdAt: -1,
  _id: -1
});
```

API thực tế:

```javascript
db.orders.find({
  tenantId: "tenant-largest",
  status: "PAID",
  amountMinor: { $gte: 100 }
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
```

Giả thuyết ban đầu sai: “Chỉ mục chứa đủ tất cả field nên MongoDB sẽ đọc đúng 20 dòng đã sort”. Thực tế `amountMinor` là range đứng trước `createdAt`, làm việc đi theo index không mặc nhiên tạo global ordering theo ngày.

**Hai phương án ứng viên:**

- **A — Range trước sort:** giữ index hiện tại; có thể thu hẹp tiền nhưng phải sắp xếp các dòng đạt điều kiện.
- **B — Sort trước range:** tạo thử `{tenantId:1,status:1,createdAt:-1,_id:-1,amountMinor:1}`; có thể đọc theo thứ tự ngày và kiểm tra tiền trên index, dừng khi đủ 20.

Nếu `amountMinor >= 100` khớp 99% đơn, B có thể có lợi; nếu `amountMinor >= 10.000.000` chỉ khớp vài chục đơn, A có thể thắng. Cần đo **cả hai mức threshold** và không tin kết quả một tenant/ngày duy nhất.

Đề xuất báo cáo:

| Thước đo | Candidate A | Candidate B | Kết luận |
| --- | --- | --- | --- |
| Query có filter tenant/status? | Có | Có | Bảo toàn quyền/truy vấn |
| Range amount có cắt dải đầu không? | Có khả năng tốt hơn | Có thể đọc rộng hơn | Phụ thuộc selectivity |
| Sort theo createdAt/_id được index hỗ trợ trực tiếp? | Thường không khi amount là range rộng | Có ứng viên đáp ứng | Xem `winningPlan` |
| Keys/docs examined | Đo thật | Đo thật | Không tự bịa số |
| p95/p99 | Đo thật | Đo thật | Kết quả dưới tải |
| Write overhead/index size | Đo thật | Đo thật | Quyết định cuối cùng |

Có thể tối ưu bằng **thay API/query shape** nếu người dùng không thực sự cần sort toàn bộ theo ngày và amount range; nhưng không tự thay sort hợp đồng chỉ để đẹp chỉ số.

## 17. Sai lầm thường gặp

1. **Nghĩ compound index là tập hợp field:** `{a:1,b:1,c:1}` không tự tương đương `{c:1,b:1,a:1}`.
2. **Chỉ nhìn `IXSCAN`:** Index scan có thể đọc hàng trăm nghìn khóa cho 20 kết quả.
3. **Bỏ qua prefix equality trước sort:** Index có `status` trước `createdAt` không đáp ứng global sort date nếu query không cố định hay sort theo status.
4. **Luôn chọn field có cardinality cao nhất đứng đầu:** Không xét khả năng tái dùng prefix, sort và query shape khác.
5. **Biến ESR thành luật bất biến:** Range cực chọn lọc có thể khiến ERS tốt hơn.
6. **Cho rằng mọi `$in` là equality:** Cần xem số phần tử, plan, merge/sort và phiên bản.
7. **Nhầm hướng sort:** Đảo ngược toàn bộ hướng có thể dùng index; đảo một trong hai field thường khác.
8. **Không thêm tie-breaker:** Trang có nhiều document trùng thời gian sẽ không có thứ tự tổng ổn định.
9. **Nhầm string/Date/Decimal128:** Kiểu BSON khác khiến filter/sort/compare sai kỳ vọng.
10. **Quên collation hoặc partial predicate:** Index tồn tại nhưng không đủ điều kiện sử dụng cho truy vấn thật.
11. **Áp quy tắc scalar sang array:** Multikey có giới hạn riêng về bounds, sort và covering.
12. **Dùng hint trên mọi request để “chắc chắn index được dùng”:** Plan cố định có thể phản tác dụng khi data skew thay đổi.
13. **Đo chỉ p50:** Một query chậm ở tenant lớn/trang sâu có thể bị che bởi median.
14. **Tạo index cho mọi filter:** Chi phí insert/update/delete, RAM và quá trình rollout tăng mạnh.
15. **Bỏ `tenantId` để index chạy tốt hơn:** Tối ưu làm sai dữ liệu/ủy quyền không được chấp nhận.
16. **Tin `LIMIT 20` tức chỉ scan 20:** Có thể phải lọc/sort tập ứng viên rất lớn trước khi trả 20.

## 18. Bài tập thực hành

**Bối cảnh:** Dịch vụ Java quản lý đơn hàng của nhiều tenant. Các query bắt buộc:

```text
Q1: tenantId=?, status=PAID, createdAt>=?, sort(createdAt DESC,_id DESC), limit 20
Q2: tenantId=?, sort(createdAt DESC,_id DESC), limit 20
Q3: tenantId=?, status=PAID, amountMinor>=?, sort(amountMinor ASC,_id ASC), limit 50
Q4: tenantId=?, status=PAID, amountMinor>=?, sort(createdAt DESC,_id DESC), limit 20
Q5: tenantId=?, customerId=?, sort(createdAt DESC,_id DESC), limit 20
```

### Bài tập A — Thiết kế index theo query

1. Đề xuất **ít nhất hai** compound indexes để phục vụ tốt Q1 và Q2; giải thích tại sao chỉ mục có `status` ở giữa không tự hỗ trợ sort date xuyên mọi status.
2. Đề xuất index cho Q3 và chỉ ra vai trò range amount + tie-breaker.
3. Với Q4, dựng **ESR và ERS**; nêu phân bố dữ liệu nào làm mỗi phương án có thể thắng.
4. Quyết định có cần index riêng cho Q5 nếu API đó rất hiếm dùng. Trình bày đánh đổi chi phí ghi.
5. Chỉ ra truy vấn `find({_id,tenantId})` có thể dùng index mặc định `_id` như thế nào mà không bỏ lọc tenant.

### Bài tập B — Đọc explain

Chạy `explain("executionStats")` trên staging, ghi cho từng query:

- Tên index thắng cuộc và index bounds.
- `nReturned`, `totalKeysExamined`, `totalDocsExamined`.
- Có sort/scan/fetch không và tại sao.
- Khác biệt giữa status hiếm và phổ biến, tenant nhỏ và lớn.
- Query nào vẫn chậm dù có `IXSCAN`; nếu có, nguyên nhân nằm ở range hay fetch?

### Bài tập C — Các trường hợp đặc biệt

1. Query `tags="priority"` dùng index multikey, trường hợp nào cần `$elemMatch`?
2. Query sort tên khách hàng bằng collation `vi`, cần thống nhất gì giữa index và query?
3. Partial index chỉ chứa `isDeleted:false`: query chỉ lọc `deletedAt:null` có đủ điều kiện để MongoDB sử dụng index này một cách an toàn không?
4. API seek page có cursor `createdAt` và `_id`; viết đúng điều kiện trang sau khi sort descending.
5. Nếu client gửi `createdAt` dạng string thay vì BSON Date, những sai sót nào có thể xảy ra?

### Bài tập D — Đánh giá chi phí production

Tạo một biên bản so sánh trước/sau cho Q4: hai thresholds `100` và `1.000.000`, hai tenant phân bố lệch, ít nhất hai mức concurrent clients. Báo cáo p95/p99, keys/docs examined, cost sort, dung lượng index và tác động đến insert/update. Không gọi phương án tối ưu nếu nó làm sai filter/sort hoặc phá giới hạn latency của các ghi quan trọng.

**Tiêu chí chấm:** Lời giải phải dùng **query shape và dữ liệu** để biện minh cho thứ tự field, có phép đo plan thực tế và chỉ rõ những trường hợp index không thể đáp ứng sort như kỳ vọng.

## 19. Checklist trước khi chấp nhận compound index

- [ ] Đã thống kê các truy vấn thực tế, filter, sort, projection, limit và mức độ sử dụng.
- [ ] Mỗi query có điều kiện tenant/quyền bắt buộc, không loại bỏ vì lý do hiệu năng.
- [ ] Hiểu leftmost prefix và thứ tự từ trái sang phải của các field.
- [ ] Thiết kế equality + sort + range có giải thích, không dùng ESR như quy tắc tuyệt đối.
- [ ] Hướng `1/-1`, thứ tự sort field và `_id` tie-breaker tương thích.
- [ ] Kiểm tra các query bỏ một equality prefix, ví dụ danh sách mọi status.
- [ ] Kiểm tra range selectivity, `$in`/`$or`/`$ne`, regex và phân bố khóa thực tế.
- [ ] Kiểm tra multikey, `$elemMatch`, sort theo array và các giới hạn covering.
- [ ] Kiểm tra BSON types, collation, partial predicate và mọi ràng buộc unique/TTL liên quan.
- [ ] Dùng explain xác minh `IXSCAN`/`FETCH`/`SORT`/`COLLSCAN`, index bounds, keys/docs examined.
- [ ] Không kết luận dựa trên một explain hoặc một tập tham số; test tenant nhỏ/lớn, trang sâu và data skew.
- [ ] Đo latency từ Java tới lúc lấy đủ kết quả, p95/p99 và retry/timeout dưới tải.
- [ ] Xem chi phí tạo/duy trì index, write amplification, RAM/disk và rollout.
- [ ] Không cố định hint trong production nếu chưa chứng minh ảnh hưởng qua các query shape.
- [ ] Có báo cáo before/after, kiểm thử đúng nghiệp vụ, kế hoạch rollback và người sở hữu index.

**Tiêu chí hoàn thành:** Với một compound index MongoDB, bạn phải giải thích được **vì sao field đứng theo thứ tự đó**, **truy vấn nào được lợi và truy vấn nào không**, **sort có được thỏa bởi index hay còn phải xử lý bổ sung**, và **số liệu `explain` cùng latency Java có xác nhận giả thuyết hay không**. Chỉ khi câu trả lời dựa trên dữ liệu thực, lựa chọn index mới hỗ trợ hệ thống an toàn và có khả năng mở rộng.

