# Truy vấn trên trường lồng nhau, mảng và thuộc tính tùy chọn

## 1. Vì sao kiểu dữ liệu linh hoạt khiến truy vấn dễ sai?

Trong ứng dụng Java truy cập kho NoSQL, một bản ghi có thể chứa **đối tượng lồng nhau**, **mảng** và **trường không bắt buộc**. Ví dụ, đơn hàng có địa chỉ giao hàng bên trong document, nhiều dòng sản phẩm và mã khuyến mại chỉ xuất hiện ở một số đơn. Cách lưu này thuận tiện cho nghiệp vụ, nhưng truy vấn không còn đơn thuần là so sánh một cột phẳng với một giá trị.

Ba tình huống dễ dẫn đến kết quả không đúng:

1. Muốn tìm đơn có sản phẩm `SKU-A` với số lượng ít nhất 2, nhưng hai điều kiện lại khớp **hai phần tử mảng khác nhau**.
2. Muốn tìm bản ghi “chưa có mã giảm giá”, nhưng truy vấn nhầm giữa **trường vắng mặt**, **trường có giá trị null** và **chuỗi rỗng**.
3. Thêm chỉ mục cho trường lồng nhau hoặc mảng, nhưng truy vấn vẫn quét nhiều tài liệu do **sai thứ tự index, thiếu điều kiện phù hợp hoặc khác cách tổ chức dữ liệu**.

Trong chương **Truy vấn và chỉ mục** thuộc module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, chúng ta sẽ học cách thiết kế và kiểm tra truy vấn trên MongoDB, rồi đối chiếu với Redis, Cassandra và Neo4j. Bốn kho tương ứng với **document, key–value, wide-column và graph**, có khả năng biểu diễn và truy vấn hoàn toàn khác nhau. Mục tiêu là chọn đường truy cập **đúng ngữ nghĩa**, đo hiệu năng, dùng driver Java an toàn và biết khi nào cần thay mô hình dữ liệu.

Sau bài học, bạn có thể:

- Viết truy vấn MongoDB theo **dotted path**, dùng `$elemMatch` khi nhiều điều kiện phải cùng khớp một phần tử mảng.
- Phân biệt `$exists`, `$type`, `null`, `$in`, `$all`, `$size` và các giới hạn liên quan.
- Đọc hiểu vai trò của **multikey index, compound index, partial index** và kết quả `explain`.
- Ánh xạ kết quả và tùy chọn tìm kiếm sang MongoDB Java Sync Driver mà không làm mất ý nghĩa missing/null.
- Chọn mô hình đọc tương ứng khi dữ liệu nằm ở Redis, Cassandra hoặc Neo4j, thay vì giả định chúng có cùng cú pháp truy vấn.

## 2. Một bộ dữ liệu mẫu và ngữ nghĩa nghiệp vụ

Giả sử collection `orders` của MongoDB có các document sau:

~~~javascript
{
  _id: "O-101",
  customerId: "C-7",
  createdAt: ISODate("2026-10-01T10:00:00Z"),
  shippingAddress: { city: "Hà Nội", district: "Ba Đình" },
  items: [
    { lineId: "L-1", sku: "SKU-A", quantity: 1 },
    { lineId: "L-2", sku: "SKU-B", quantity: 4 }
  ],
  tags: ["gift", "priority"],
  promotion: { code: "SAVE10", amount: 10000 }
}

{
  _id: "O-102",
  customerId: "C-7",
  createdAt: ISODate("2026-10-02T10:00:00Z"),
  shippingAddress: { city: "Hà Nội", district: "Đống Đa" },
  items: [
    { lineId: "L-1", sku: "SKU-A", quantity: 3 }
  ],
  tags: ["gift"]
  // Không có trường promotion.
}

{
  _id: "O-103",
  customerId: "C-8",
  createdAt: ISODate("2026-10-03T10:00:00Z"),
  shippingAddress: { city: "Đà Nẵng" },
  items: [],
  tags: [],
  promotion: null
}
~~~

Đây là các **document minh họa theo cú pháp JavaScript shell**, không phải JSON nghiêm ngặt vì có `ISODate` và chú thích. Khi kiểm thử, dùng dữ liệu thực với ID, ngày và các trường tương ứng.

Các nhu cầu đọc:

| Câu hỏi nghiệp vụ | Đường truy cập chính | Điểm cần lưu ý |
|---|---|---|
| Đơn của khách `C-7` giao tại Hà Nội | `customerId` + `shippingAddress.city` | Trường lồng nhau và compound index |
| Đơn chứa `SKU-A` với số lượng ≥ 2 **trong cùng dòng** | `items` array | Cần `$elemMatch` |
| Đơn có đồng thời nhãn `gift` và `priority` | `tags` array | `$all` để yêu cầu đủ hai giá trị |
| Đơn **thiếu hẳn** trường `promotion` | Đường dẫn trường tùy chọn | `$exists: false` |
| Đơn có `promotion` nhưng **giá trị null** | Đường dẫn trường tùy chọn | `$type: "null"` ở đúng trường |
| Đơn có `promotion.code` | Document lồng nhau tùy chọn | Kiểm tra đường dẫn con và kiểu dữ liệu |

Điều đầu tiên phải ghi rõ: **đơn nào nên được trả về?** Truy vấn đúng cú pháp nhưng trả sai tập kết quả là lỗi nghiệp vụ, dù thời gian chạy rất nhanh.

## 3. Truy vấn document lồng nhau trong MongoDB

### 3.1. Dotted path: truy cập trường con

MongoDB dùng dấu chấm để diễn đạt đường dẫn một trường trong document:

~~~javascript
db.orders.find({
  customerId: "C-7",
  "shippingAddress.city": "Hà Nội"
})
~~~

Theo bộ dữ liệu mẫu, truy vấn trả **O-101 và O-102**. Điều kiện trên `shippingAddress.city` chọn trường `city` bên trong `shippingAddress`, không yêu cầu các trường con khác phải giống nhau.

Điều này khác với truy vấn khớp **toàn bộ subdocument**:

~~~javascript
db.orders.find({
  shippingAddress: { city: "Hà Nội", district: "Ba Đình" }
})
~~~

Khi so một subdocument như một giá trị, cấu trúc và **thứ tự trường** có thể ảnh hưởng kết quả khớp chính xác trong BSON. Khi nghiệp vụ chỉ cần so một hoặc nhiều trường con, nên viết các đường dẫn con rõ ràng thay vì phụ thuộc vào khớp toàn bộ subdocument.

### 3.2. Nhiều điều kiện trên trường con

~~~javascript
db.orders.find({
  "shippingAddress.city": "Hà Nội",
  "shippingAddress.district": "Ba Đình"
})
~~~

Với một địa chỉ là **một document** như ví dụ, cả hai đường dẫn đều thuộc đối tượng địa chỉ của cùng đơn; truy vấn trả O-101.

Tuy nhiên, nếu `shippingAddresses` là **mảng các địa chỉ**, hai điều kiện dotted path có thể trúng hai phần tử mảng khác nhau. Khi đó phải xét `$elemMatch` như phần tiếp theo.

### 3.3. Index cho đường dẫn lồng nhau

~~~javascript
db.orders.createIndex({
  customerId: 1,
  "shippingAddress.city": 1,
  createdAt: -1
})

db.orders.find({
  customerId: "C-7",
  "shippingAddress.city": "Hà Nội"
}).sort({ createdAt: -1, _id: -1 }).limit(20)
~~~

Index là một **ứng viên** cho điều kiện bằng nhau theo khách và thành phố, sau đó sắp xếp thời gian. Nếu cần thứ tự ổn định khi `createdAt` trùng nhau, nên cân nhắc đưa `_id` vào index, ví dụ `{customerId: 1, "shippingAddress.city": 1, createdAt: -1, _id: -1}`, rồi đo lại truy vấn.

Không thể kết luận dùng index chỉ bằng việc tạo index: cần quan sát kế hoạch thực thi, số khóa/tài liệu quét, số kết quả, có `SORT` trong kế hoạch hay không và hiệu năng khi dữ liệu lớn.

## 4. Truy vấn trên mảng: điều kiện có khớp cùng phần tử?

### 4.1. Một điều kiện trên các phần tử

~~~javascript
db.orders.find({ "items.sku": "SKU-A" })
~~~

Với mảng các document, đường dẫn `items.sku` tìm đơn có **ít nhất một** phần tử có `sku = "SKU-A"`. Trong ví dụ: O-101 và O-102.

Nếu chỉ truy vấn một điều kiện trên phần tử, cú pháp dotted path thường là đủ.

### 4.2. Bẫy kinh điển: hai điều kiện độc lập trên array

~~~javascript
db.orders.find({
  "items.sku": "SKU-A",
  "items.quantity": { $gte: 2 }
})
~~~

Truy vấn này **không bắt buộc** `sku = "SKU-A"` và `quantity >= 2` nằm trong **cùng một dòng hàng**. Đơn O-101 có `SKU-A` với số lượng 1 nhưng một dòng khác `SKU-B` với số lượng 4, vì vậy **O-101 vẫn có thể khớp**. O-102 cũng khớp.

Nếu yêu cầu thật là “có **một dòng** chứa SKU-A và quantity ≥ 2”, dùng `$elemMatch`:

~~~javascript
db.orders.find({
  items: {
    $elemMatch: {
      sku: "SKU-A",
      quantity: { $gte: 2 }
    }
  }
})
~~~

Lúc này **chỉ O-102** khớp. Toàn bộ các điều kiện bên trong `$elemMatch` phải đúng trên **một phần tử array**.

~~~mermaid
flowchart LR
    A["Đơn O-101"] --> B["Dòng 1: SKU-A, quantity=1"]
    A --> C["Dòng 2: SKU-B, quantity=4"]
    D["Query hai dotted path"] --> E["SKU-A có ở dòng 1 và quantity>=2 ở dòng 2: KHỚP"]
    F["Query $elemMatch"] --> G["Không có một dòng đạt cả hai điều kiện: KHÔNG KHỚP"]
~~~

**Nguyên tắc:** khi business rule dùng cụm “cùng một phần tử/dòng/địa chỉ”, cần biểu diễn ranh giới đó trong truy vấn, không chỉ dựa vào tên đường dẫn.

### 4.3. Mảng giá trị đơn giản: `$in`, `$all`, `$size`

~~~javascript
// Có ít nhất một nhãn nằm trong danh sách này.
db.orders.find({ tags: { $in: ["gift", "vip"] } })

// Có cả hai nhãn "gift" và "priority" (không đòi đúng thứ tự).
db.orders.find({ tags: { $all: ["gift", "priority"] } })

// Mảng tags có đúng 0 phần tử.
db.orders.find({ tags: { $size: 0 } })
~~~

- `$in` nghĩa là **bất kỳ giá trị nào** trong tập cho trước phù hợp với trường, bao gồm hành vi khớp phần tử của array.
- `$all` đòi array chứa **đủ các giá trị chỉ định**, không phải “ít nhất một”.
- `$size` so **kích thước mảng đúng bằng** một số, không tương đương “trường thiếu” hay “trường null”.

Trong MongoDB, một multikey index có thể hỗ trợ nhiều truy vấn array, nhưng `$size` **không được index giải quyết trực tiếp như một phép tìm kiếm bằng độ dài array**. Nếu cần lọc thường xuyên theo số phần tử, có thể lưu thêm `tagCount` và giữ đồng bộ bằng đường ghi có thẩm quyền. Việc thêm trường count tạo ra một bất biến mới phải được bảo vệ.

### 4.4. Trường mảng lồng nhiều cấp

Ví dụ một document có:

~~~javascript
{
  _id: "O-201",
  deliveries: [
    { warehouse: "W1", packages: [{ sku: "SKU-A", weight: 4 }] },
    { warehouse: "W2", packages: [{ sku: "SKU-B", weight: 8 }] }
  ]
}
~~~

Nếu yêu cầu “có **một delivery tại W1** chứa package **SKU-A nặng ít nhất 3**”, dùng ranh giới `$elemMatch` phù hợp ở **hai cấp mảng**:

~~~javascript
db.orders.find({
  deliveries: {
    $elemMatch: {
      warehouse: "W1",
      packages: {
        $elemMatch: {
          sku: "SKU-A",
          weight: { $gte: 3 }
        }
      }
    }
  }
})
~~~

Không phải mọi dữ liệu nên nhúng sâu như vậy. Nhiều cấp array có thể làm truy vấn, multikey index và cập nhật phần tử trở nên khó dự đoán. Nếu một collection tăng nhanh hoặc cần truy vấn độc lập theo package, cân nhắc mô hình hóa thành các bản ghi riêng.

### 4.5. Truy vấn phần tử khác với projection phần tử

Một `find` lọc document bằng `$elemMatch` **không tự cắt mảng trả về** chỉ còn phần tử khớp. Nếu muốn API trả đúng những item phù hợp:

- Có thể dùng **projection `$elemMatch`** để trả về **phần tử khớp đầu tiên** theo quy tắc projection.
- Nếu cần **tất cả phần tử khớp** hoặc biến đổi dữ liệu, dùng **aggregation** với `$filter`, `$project` và giới hạn payload phù hợp.
- Nếu muốn trả đủ các dòng hàng như một aggregate, giữ nguyên `items` là hợp lý; ứng dụng phải công bố rõ semantics của API.

Không nên dùng kết quả document có `items` đầy đủ rồi ngầm cho rằng mọi phần tử đều đạt điều kiện lọc.

## 5. Thuộc tính tùy chọn: absent, null, empty và sai kiểu

### 5.1. Bốn trạng thái có thể khác nhau

~~~javascript
{ _id: "A" }                               // promotion vắng mặt
{ _id: "B", promotion: null }              // promotion hiện diện, null
{ _id: "C", promotion: {} }                // promotion là object rỗng
{ _id: "D", promotion: { code: "" } }      // code hiện diện, chuỗi rỗng
~~~

Chúng có thể mang ý nghĩa nghiệp vụ khác nhau:

- **Absent:** dữ liệu phiên bản cũ chưa có trường, hoặc tính năng không áp dụng.
- **Explicit null:** người ghi chủ động biểu diễn “không xác định”/“không có”.
- **Empty object/array:** đối tượng được tạo nhưng không có trường con/phần tử.
- **Empty string:** giá trị là chuỗi có độ dài 0, không phải null.

Đừng tự chuẩn hóa tất cả thành một trạng thái khi chưa có hợp đồng dữ liệu.

### 5.2. Bảng truy vấn MongoDB chính xác

| Mục tiêu | Truy vấn minh họa | Ghi chú |
|---|---|---|
| Trường **tồn tại**, kể cả null | `{ promotion: { $exists: true } }` | Khớp B, C, D |
| Trường **không tồn tại** | `{ promotion: { $exists: false } }` | Khớp A |
| Trường bằng null **hoặc vắng mặt** | `{ promotion: null }` | Khớp A, B theo ngữ nghĩa truy vấn MongoDB |
| Trường hiện diện và kiểu BSON null | `{ promotion: { $type: "null" } }` | Nhắm explicit null, không chọn trường vắng mặt |
| Đường dẫn con tồn tại | `{ "promotion.code": { $exists: true } }` | Khớp D; code rỗng vẫn tồn tại |
| Có code chuỗi khác rỗng | `{ "promotion.code": { $type: "string", $ne: "" } }` | Cần kiểm tra schema nếu dữ liệu hỗn hợp |

Nếu trường được dùng làm **array** ở một số bản ghi, các toán tử truy vấn kiểu có thể có thêm semantics phần tử array. Bảng đang xét `promotion` là **scalar null hoặc document**, theo bộ dữ liệu ví dụ; cần test riêng khi schema cho phép cả array.

**Điểm đặc biệt quan trọng:** `{field: null}` không phải truy vấn “chỉ explicit null”. Nó có thể chọn cả document **không có trường đó**. Khi cần phân biệt, dùng `$exists` hoặc `$type` phù hợp và kiểm thử bằng dữ liệu mẫu.

### 5.3. `$ne` không tự biến thành “trường tồn tại”

~~~javascript
db.orders.find({ "promotion.code": { $ne: "SAVE10" } })
~~~

Đối với một đường dẫn scalar như ví dụ, điều kiện “khác SAVE10” cũng có thể **khớp document thiếu trường**. Vì vậy, nếu nghiệp vụ là “có mã khuyến mại, nhưng không phải SAVE10”, cần nêu rõ:

~~~javascript
db.orders.find({
  "promotion.code": {
    $exists: true,
    $ne: "SAVE10"
  }
})
~~~

Nếu yêu cầu **mã không rỗng và đúng kiểu string**, thêm bộ lọc kiểu và giá trị hoặc quản lý bằng schema validation. Cần tránh suy diễn rằng mọi toán tử phủ định đều là lựa chọn an toàn cho optional fields.

### 5.4. Kiểu dữ liệu có ý nghĩa đối với truy vấn

MongoDB lưu BSON có kiểu. `"10"` (string) và `10` (number) không phải cùng một dữ liệu; phép so sánh, collation và các quy tắc BSON type có thể tác động kết quả. Với ngày, nên lưu bằng kiểu date khi ứng dụng truy vấn khoảng thời gian, thay vì trộn string ngày nhiều định dạng.

Ví dụ kiểm tra kiểu cho dữ liệu cũ:

~~~javascript
db.orders.find({ "promotion.amount": { $type: "number" } })
~~~

Nếu có document chứa `promotion.amount` là chuỗi hoặc object, hãy quyết định **migration**, xử lý dữ liệu không hợp lệ hoặc hợp đồng read-model; không im lặng ép mọi giá trị sang `double` vì có thể làm sai tiền tệ.

## 6. Thiết kế chỉ mục MongoDB cho nested fields và arrays

### 6.1. Dấu chấm trong index

Đường dẫn trong index phải khớp với cách truy vấn:

~~~javascript
db.orders.createIndex({
  customerId: 1,
  "shippingAddress.city": 1,
  createdAt: -1,
  _id: -1
})
~~~

Index này là ứng viên khi truy vấn bằng `customerId` và `shippingAddress.city`, rồi sắp xếp `createdAt` giảm dần và `_id` giảm dần. **Thứ tự trường trong compound index ảnh hưởng khả năng sử dụng** cho bộ lọc/sắp xếp. Index không “tối ưu cho mọi truy vấn có cùng tập trường”.

### 6.2. Multikey index cho array

Khi index một trường chứa array, MongoDB sử dụng **multikey index** cho các phần tử phù hợp. Ví dụ:

~~~javascript
db.orders.createIndex({
  customerId: 1,
  "items.sku": 1
})
~~~

Truy vấn `customerId` kết hợp `items.sku` có thể hưởng lợi từ index này. Tuy nhiên:

- Một document với nhiều giá trị mảng tạo thêm công việc/index entries.
- Một **compound multikey index** chịu các giới hạn đối với việc index **nhiều trường array độc lập** trong cùng document. Không tùy tiện đưa hai mảng song song vào một index ghép.
- Khi nhiều điều kiện cùng áp lên một mảng các document, cấu trúc `$elemMatch` và đường dẫn index ảnh hưởng đến việc kết hợp giới hạn truy vấn (*index bounds*).
- Truy vấn lấy document vẫn có thể phải **FETCH** để kiểm tra điều kiện hoặc trả dữ liệu; index scan không đồng nghĩa covered query.

Nếu cần tìm dòng có `sku` và `quantity` cùng thỏa, có thể đánh giá index ghép các trường dưới cùng mảng `items`, nhưng phải **xác minh với explain và dữ liệu thực**. Chỉ thêm index không sửa lỗi logic do quên `$elemMatch`.

### 6.3. Partial index và sparse index

Trường tùy chọn có thể xuất hiện trên ít document. Index mọi bản ghi đôi khi tốn không gian và công ghi không cần thiết.

~~~javascript
db.orders.createIndex(
  { "promotion.code": 1 },
  {
    partialFilterExpression: {
      "promotion.code": { $exists: true }
    }
  }
)
~~~

**Partial index** chỉ chứa các document thỏa bộ lọc đã cấu hình. Truy vấn phải có điều kiện **đủ để bộ tối ưu nhận biết không bỏ sót kết quả** thì index mới thích hợp. Kiểm tra bằng `explain`; không giả định mọi truy vấn khác null đều dùng được partial index.

**Sparse index** có hành vi loại bỏ một số document thiếu trường được index, nhưng khác partial index về mức độ điều khiển. Đối với index trường đơn, sparse index thường chỉ chứa document có trường đó (kể cả trường explicit null). Đừng dùng sparse index để thay một cách mù quáng khi cần truy vấn trường **vắng mặt**. Với compound/special index, semantics cần kiểm tra riêng theo tài liệu và phiên bản.

### 6.4. Index không miễn phí

| Yếu tố | Ảnh hưởng |
|---|---|
| Số index | Tăng chi phí ghi và lưu trữ; gây áp lực RAM/working set |
| Mảng lớn | Có thể sinh nhiều index entries và tăng thời gian cập nhật |
| Dữ liệu phân bố lệch | Index có thể kém chọn lọc, phải đọc nhiều document |
| Trường tùy chọn hiếm | Partial index có thể giảm footprint nếu truy vấn phù hợp |
| Sắp xếp và phân trang | Cần thứ tự index/khóa phụ, không chỉ index trường lọc |
| Schema thay đổi | Query/index cũ có thể không còn tối ưu hoặc không đúng nghĩa |

Hãy chọn **ít index phục vụ đúng truy vấn quan trọng**, không “index tất cả trường” để dự phòng.

## 7. Dùng `explain` để chứng minh đường truy cập

Ví dụ:

~~~javascript
db.orders.find({
  customerId: "C-7",
  "shippingAddress.city": "Hà Nội"
}).sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats")
~~~

Các chỉ số nên xem trong output thực:

| Chỉ số/khái niệm | Câu hỏi nó giúp trả lời |
|---|---|
| `winningPlan` | Database đã chọn phương án truy cập nào? |
| `IXSCAN`, `COLLSCAN`, `FETCH`, `SORT` | Quét index, quét collection, lấy document và sắp xếp ở đâu? |
| `totalKeysExamined` | Đã duyệt bao nhiêu khóa index? |
| `totalDocsExamined` | Đã kiểm tra bao nhiêu document? |
| `nReturned` | Trả về bao nhiêu document? |
| `executionTimeMillis` | Thời gian quan sát của lần thực thi này là bao nhiêu? |

Output và vị trí trường có thể khác theo MongoDB version và execution engine; đừng cố phân tích bằng một chuỗi đường dẫn cố định nếu chưa xác minh. Với dữ liệu ít, `COLLSCAN` chưa chắc là sai; khi số document lên hàng triệu, đường quét đó có thể thành nút thắt.

**Ví dụ suy luận:** nếu truy vấn trả 20 document nhưng kiểm tra 500.000 document, cần xem lại access pattern, index, điều kiện lọc, kích thước mảng và độ chọn lọc. Nếu `totalDocsExamined` thấp mà API vẫn chậm, xem thêm network, connection pool, payload, serialization và truy vấn khác trong request.

Đo **p50/p95/p99 ở repository/API dưới tải thật**, không dùng thời gian một lần explain làm bằng chứng duy nhất cho SLO.

## 8. Ví dụ Java Sync Driver: kết hợp nested và `$elemMatch`

Đoạn mã sau dùng MongoDB Java Sync Driver, với `MongoCollection<Document>` do application khởi tạo và quản lý. Nó tìm đơn của một khách ở một thành phố có **một dòng hàng** thỏa `sku` và `quantity`.

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.bson.conversions.Bson;

import java.util.ArrayList;
import java.util.List;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.elemMatch;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Projections.fields;
import static com.mongodb.client.model.Projections.include;
import static com.mongodb.client.model.Sorts.orderBy;
import static com.mongodb.client.model.Sorts.descending;

final class MongoOrderQueryAdapter {
    private final MongoCollection<Document> orders;

    MongoOrderQueryAdapter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    List<Document> findMatchingOrders(
        String customerId,
        String city,
        String sku,
        int minQuantity,
        int limit
    ) {
        if (minQuantity < 1 || limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid query limits");
        }

        Bson filter = and(
            eq("customerId", customerId),
            eq("shippingAddress.city", city),
            elemMatch("items", and(
                eq("sku", sku),
                gte("quantity", minQuantity)
            ))
        );

        Bson projection = fields(
            include("_id", "customerId", "createdAt",
                    "shippingAddress", "items")
        );

        return orders.find(filter)
            .projection(projection)
            .sort(orderBy(
                descending("createdAt"),
                descending("_id")
            ))
            .limit(limit)
            .into(new ArrayList<>());
    }
}
~~~

Lưu ý:

1. `elemMatch` bảo đảm **sku và quantity cùng thuộc một item**, tránh false positive như O-101.
2. `projection` ở trên **vẫn trả toàn bộ mảng items** của document được chọn, không chỉ item khớp.
3. `limit` phải được **giới hạn ở server**, không tải mọi kết quả về Java rồi `subList`.
4. Với sort có `_id` làm khóa phụ, index cần được xem xét theo đúng thứ tự lọc và sort.
5. Đoạn mã dùng `Document` để tập trung vào truy vấn; production adapter nên ánh xạ sang DTO/domain có validation rõ ràng.
6. Driver, pool, timeout, TLS, authentication và vòng đời client do infrastructure quản lý; không khởi tạo một `MongoClient` mới cho mỗi request.

Việc gọi `include("_id", ...)` giữ trường `_id` trong response. Nếu muốn chỉ trả một phần mảng item, hãy chọn projection/aggregation phù hợp thay vì cắt mảng sau khi tải về không kiểm soát.

### 8.1. Tùy chọn lọc không nên đồng nghĩa với `null`

Một API tìm kiếm có thể cho phép **không áp dụng điều kiện thành phố**, khác với tìm document có `shippingAddress.city = null`. Cách biểu diễn tốt là phân biệt **filter không được yêu cầu** và **filter theo giá trị cụ thể**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import org.bson.conversions.Bson;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;

final class OrderSearchFilters {
    private OrderSearchFilters() {}

    static Bson orderSearchFilter(
        String customerId,
        Optional<String> city
    ) {
        List<Bson> conditions = new ArrayList<>();
        conditions.add(eq("customerId", customerId));
        city.ifPresent(value ->
            conditions.add(eq("shippingAddress.city", value))
        );
        return and(conditions);
    }
}
~~~

`Optional.empty()` trong ví dụ nghĩa là **không lọc theo thành phố**. Nó không có nghĩa “tìm city vắng mặt”. Nếu API cần hỗ trợ cả `IS_MISSING`, `IS_NULL`, `HAS_VALUE`, hãy thiết kế kiểu filter khác với nhiều trạng thái, ví dụ một enum hoặc sealed type.

### 8.2. Phân biệt absent và explicit null khi đọc BSON

~~~java
import org.bson.Document;

static String promotionState(Document order) {
    if (!order.containsKey("promotion")) {
        return "ABSENT";
    }
    Object value = order.get("promotion");
    if (value == null) {
        return "EXPLICIT_NULL";
    }
    if (!(value instanceof Document)) {
        return "INVALID_TYPE";
    }
    Document promotion = (Document) value;
    return promotion.containsKey("code")
        ? "OBJECT_WITH_CODE_FIELD"
        : "OBJECT_WITHOUT_CODE_FIELD";
}
~~~

Đây là ví dụ về **sự hiện diện của trường**; `OBJECT_WITH_CODE_FIELD` vẫn có thể bao gồm `code = null` hoặc chuỗi rỗng. Nếu cần validation sâu, kiểm tra tiếp kiểu, độ dài và các bất biến. `getString("promotion")` hoặc ép kiểu không điều kiện có thể ném exception khi schema lệch.

## 9. Redis: tra cứu theo key không phải query engine document

Redis core ưu tiên thao tác qua **key** và cấu trúc dữ liệu như String, Hash, List, Set, Sorted Set. Không thể tự chuyển các ví dụ MongoDB thành `WHERE shippingAddress.city=...` trên một JSON String của Redis nếu không có cơ chế index/query bổ sung.

### 9.1. Ba cách biểu diễn thường gặp

~~~text
# 1. Lưu toàn bộ JSON (Redis String):
SET order:O-101:json '{"customerId":"C-7","shippingAddress":{"city":"Hà Nội"}}'

# 2. Hash phẳng, chọn trường thường đọc:
HSET order:O-101:summary customerId C-7 shippingCity "Hà Nội" status PAID

# 3. Bộ chỉ mục thứ cấp do ứng dụng duy trì:
SADD customer:C-7:orders O-101 O-102
SADD city:Hanoi:orders O-101 O-102
~~~

Trong ví dụ:

- Với **String JSON**, Redis core không tự tạo index trên `shippingAddress.city`. Muốn lọc bên trong, cần đọc/parse value ở ứng dụng (không phù hợp quét nhiều key), hoặc dùng mô-đun/giải pháp search hỗ trợ JSON với phiên bản và cấu hình phù hợp.
- Với **Hash**, `shippingCity` là trường phẳng do ứng dụng quy định; các field của Hash không tạo index truy vấn toàn kho.
- Với **Set**, ứng dụng có thể dùng `SINTER` để giao các tập ID, sau đó lấy dữ liệu từng ID. Nhưng mọi thao tác cập nhật nguồn và các set chỉ mục phải được **đồng bộ, đối soát và phục hồi**.

Một lệnh `SCAN` giúp duyệt key theo cursor, **không phải một query index được thiết kế để trả ngay tất cả bản ghi có thuộc tính bất kỳ**. Không nên sử dụng `KEYS *` như một cách tìm kiếm trực tiếp trên production.

### 9.2. Tập hợp và thuộc tính tùy chọn

~~~text
SADD order:O-101:tags gift priority
SISMEMBER order:O-101:tags gift
HGET order:O-101:summary promotionCode
HEXISTS order:O-101:summary promotionCode
~~~

`SISMEMBER` kiểm tra một thành viên trong Set, nhưng không có thứ tự. `HEXISTS` giúp phân biệt **field của Hash hiện diện hay không**. Redis Hash không có giá trị field dạng BSON null; nếu cần explicit null, bạn phải tự định nghĩa encoding/schema và không dùng một chuỗi sentinel tùy tiện khi nó có thể trùng giá trị thực.

**Khác biệt quan trọng:** lưu `promotionCode` ở Redis Hash và ở MongoDB document có thể là hai biểu diễn khác nhau. Đừng giả định chuỗi rỗng, field vắng mặt và `null` có cùng nghĩa trên hai hệ.

### 9.3. RedisJSON và các mô-đun truy vấn

Khi hạ tầng có RedisJSON hoặc khả năng tìm kiếm/index JSON tương ứng, có thể truy cập path bên trong JSON thay vì chỉ đọc toàn bộ String. Nhưng **cú pháp, index, độ nhất quán và khả năng triển khai** phụ thuộc sản phẩm, mô-đun và phiên bản. Điều đó không phải khả năng mặc định của Redis core.

Với ứng dụng Java, hãy chọn Lettuce/Jedis hoặc integration được hỗ trợ phù hợp; thiết kế index trước khi phục vụ truy vấn theo thuộc tính linh hoạt. Nếu access pattern là tìm kiếm tự do nhiều trường tùy chọn, có thể cần một search/read model thay vì tự xây tập hợp index Redis ngày càng phức tạp.

## 10. Cassandra: collection/UDT không đồng nghĩa với lọc mọi trường con

Cassandra là **wide-column database** định hướng truy vấn theo **primary key/partition key**. CQL có kiểu `list`, `set`, `map`, `udt`, nhưng không biến một bảng Cassandra thành document collection có thể lọc tùy ý theo mọi đường dẫn con.

### 10.1. Thiết kế bảng theo câu hỏi cần trả lời

Nếu ứng dụng thường xuyên hỏi: “Đơn của khách C-7 tại Hà Nội, mới nhất trước”, một read model có thể dùng:

~~~sql
CREATE TABLE orders_by_customer_city (
    customer_id text,
    city text,
    created_at timestamp,
    order_id text,
    status text,
    PRIMARY KEY ((customer_id, city), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);

SELECT order_id, status, created_at
FROM orders_by_customer_city
WHERE customer_id = 'C-7'
  AND city = 'Hà Nội'
LIMIT 20;
~~~

Đây là schema **được thiết kế cho một truy vấn cụ thể**, với partition key ghép `(customer_id, city)` và clustering theo thời gian. Nếu một khách/thành phố có số đơn cực lớn, có thể cần **time bucket** trong partition key để kiểm soát kích thước phân vùng; khi đó truy vấn nhiều bucket phải được điều phối. Hãy quyết định bằng phân bố dữ liệu, retention và p99 thực.

Nếu muốn lọc theo `items.sku`, không thể mặc định Cassandra quét một list UDT rồi `WHERE items.sku = ...` giống MongoDB. Cân nhắc:

- Bảng **orders_by_sku** hoặc một projection theo khóa SKU nếu truy vấn đó thường gặp.
- Một search/index capability được hỗ trợ bởi phiên bản/triển khai, được đánh giá chi phí riêng.
- Hệ tìm kiếm bên cạnh khi yêu cầu đa điều kiện linh hoạt đủ quan trọng.

### 10.2. Collection CQL, index và giới hạn

Cassandra hỗ trợ các toán tử và kiểu index cho collection trong những cấu hình/phiên bản nhất định, nhưng **không nên giả định mọi lệnh `CONTAINS`, `CONTAINS KEY`, path vào UDT hoặc collection đều hoạt động và scale hiệu quả**. Kiểu index có thể là SAI/secondary index với hạn chế về schema, partition và loại dữ liệu.

Trước khi chọn index cho collection/UDT:

1. Xác minh chính xác **Cassandra version, driver version và loại index** có sẵn.
2. Kiểm tra cú pháp/khả năng lọc trường con trên schema thật.
3. Đo độ chọn lọc, số partition liên quan và p95/p99.
4. Cân nhắc cập nhật collection lớn, tombstone/compaction và chi phí lưu trữ index.

`ALLOW FILTERING` không làm một truy vấn thiếu access path trở nên rẻ; nó có thể cho phép thực thi bằng cách lọc/quét dữ liệu rộng hơn. Không dùng như bản sửa lỗi thiết kế partition key trong workload lớn.

### 10.3. Optional columns không giống MongoDB absent/null

Trong Cassandra, khái niệm giá trị cột không tồn tại, bị xóa hoặc được ghi null tuân theo ngữ nghĩa cell/tombstone và giao thức bind của driver; không thể sao chép nguyên trạng cách MongoDB phân biệt BSON explicit null với trường absent.

Với Java Driver 4.x:

- `setToNull(...)` biểu thị ý định gửi giá trị null trong thao tác thích hợp, có thể tạo xóa/tombstone theo ngữ nghĩa Cassandra.
- `unset(...)` biểu thị **không cập nhật tham số/cột đó** trong những ngữ cảnh được hỗ trợ, không phải “ghi giá trị null”.
- Kiểu `Optional<T>` trong tầng application chỉ diễn đạt một phần yêu cầu; khi update patch cần phân biệt **không sửa**, **xóa giá trị**, và **đặt giá trị mới**.

Không viết một API `updateCustomer(Optional<String> city)` mà tự mặc định `Optional.empty()` nghĩa là xóa cột; điều đó có thể làm mất dữ liệu khi người gọi chỉ muốn bỏ qua điều kiện.

## 11. Neo4j: property đơn giản, list property và quan hệ đồ thị

Neo4j lưu **node/relationship và property**. Các property có thể là giá trị đơn hoặc danh sách các kiểu được hỗ trợ; **map tùy ý hoặc list các document lồng nhau không được lưu nguyên dạng như BSON property**. Trong Cypher, list/map có thể dùng làm **tham số và giá trị trung gian** để tạo node/quan hệ.

### 11.1. Truy vấn property tùy chọn

~~~cypher
MATCH (o:Order)
WHERE o.promotionCode IS NOT NULL
RETURN o.id, o.promotionCode;

MATCH (o:Order)
WHERE o.promotionCode IS NULL
RETURN o.id;
~~~

Trong graph property Neo4j, **null thường đồng nghĩa property không có mặt**; đặt property bằng `null` dẫn đến loại bỏ property theo ngữ nghĩa Cypher. Vì vậy không thể dùng cùng quy tắc “explicit null vs absent” của MongoDB cho Neo4j property. Nếu nghiệp vụ cần phân biệt “chưa nhập” với “đã xác nhận không có”, lưu một **trạng thái riêng** hoặc một node/quan hệ thể hiện sự kiện đó.

### 11.2. Truy vấn nhãn trong list property

~~~cypher
MATCH (o:Order)
WHERE $tag IN coalesce(o.tags, [])
RETURN o.id;
~~~

Lệnh kiểm tra thành viên trong danh sách property. `coalesce(o.tags, [])` biến trường thiếu thành list rỗng cho **mục đích lọc này**, chứ không kết luận hai trạng thái có cùng nghĩa trong domain. Khi yêu cầu nhiều nhãn, có thể dùng `all(tag IN $requiredTags WHERE tag IN coalesce(o.tags, []))` và đo kế hoạch thực thi. Nếu nhãn có danh tính, thuộc tính và quan hệ truy vấn riêng, mô hình `Tag` node và `HAS_TAG` relationship có thể phù hợp hơn.

### 11.3. Nested business objects thành node và relationship

~~~cypher
MATCH (o:Order {id: $orderId})-[:HAS_LINE]->(line:OrderLine)
WHERE line.sku = $sku AND line.quantity >= $minimum
RETURN o.id AS orderId, collect(line.id) AS matchingLineIds;
~~~

Hai điều kiện `sku` và `quantity` áp trên **cùng biến `line`**, tương đương về ý định với `$elemMatch` trên một phần tử mảng document của MongoDB.

Nếu phần địa chỉ là một node tùy chọn:

~~~cypher
MATCH (o:Order {id: $orderId})
OPTIONAL MATCH (o)-[:SHIP_TO]->(address:Address)
RETURN o.id AS orderId, address.city AS city;
~~~

`OPTIONAL MATCH` giữ dòng của `Order` khi không có quan hệ phù hợp và trả null cho các giá trị của phần mẫu không khớp. Cần đặt điều kiện `WHERE` đúng vị trí để không vô tình biến optional relationship thành bắt buộc hoặc loại bỏ các order không có address.

### 11.4. Chỉ mục và traversal

~~~cypher
CREATE CONSTRAINT order_id_unique IF NOT EXISTS
FOR (o:Order) REQUIRE o.id IS UNIQUE;

CREATE INDEX line_sku_index IF NOT EXISTS
FOR (line:OrderLine) ON (line.sku);
~~~

Index/constraint giúp tìm **nút khởi đầu** nhanh. Chúng không đảm bảo việc duyệt qua quan hệ rộng hay số lượng node lớn luôn rẻ. Sử dụng `EXPLAIN` hoặc `PROFILE` để kiểm tra kế hoạch, estimated/actual rows, page cache và bậc quan hệ; giới hạn độ sâu và kết quả khi có nhu cầu.

## 12. So sánh bốn kho theo câu hỏi nghiệp vụ

| Câu hỏi | MongoDB | Redis core | Cassandra | Neo4j |
|---|---|---|---|---|
| Trường con `address.city` | Dotted path, index trường con | Hash phẳng/key hoặc parse JSON; không có query nested mặc định | Read model theo khóa, UDT không tự tạo đường lọc tổng quát | Property trên node Address hoặc quan hệ |
| Một item có SKU và quantity cùng đạt | `$elemMatch` | Phải mô hình hóa key/sets/JSON extension | Table/query model theo item hoặc index hỗ trợ | Cùng biến `line` trong một pattern |
| Array chứa hai nhãn | `$all` | Set + membership/intersection | Collection query tùy index/phiên bản; ưu tiên mô hình theo truy vấn | Property list với `all` hoặc HAS_TAG edges |
| Field vắng mặt | `$exists:false` | Key/Hash field absent qua `EXISTS`/`HEXISTS` | Column value/UNSET/tombstone theo CQL semantics | `IS NULL` cho property không tồn tại |
| Field explicit null khác absent | Phân biệt bằng `$type:"null"` và `$exists` | Cần encoding riêng, Redis Hash không có BSON null | Không cùng mô hình BSON; cần domain status nếu cần phân biệt | Không có stored null property như BSON |
| Index | B-tree/multikey/partial theo truy vấn | Key lookup hoặc index phụ do app/module duy trì | Partition/clustering, index capabilities theo version | Property index/constraint + graph traversal |

**Bài học chung:** cùng một domain object không nhất thiết có cùng biểu diễn truy vấn ở bốn hệ. Nên dùng port/application contract diễn đạt **ý định đọc**, để adapter chọn truy vấn phù hợp với cơ chế của kho.

## 13. Quy trình từ truy vấn đến mô hình và chỉ mục

~~~mermaid
flowchart TD
    A["Mô tả câu hỏi nghiệp vụ + kết quả mong muốn"] --> B{"Đang lọc một trường con, array hay optional field?"}
    B --> C["Nested path: chọn điều kiện và index"]
    B --> D["Array: xác định cùng một phần tử?"]
    B --> E["Optional: absent/null/empty/value"]
    D --> F{"Cùng một phần tử?"}
    F -- "Có" --> G["$elemMatch hoặc pattern cùng biến"]
    F -- "Không" --> H["Các điều kiện độc lập theo yêu cầu"]
    C --> I["Chọn đường truy cập từng database"]
    E --> I
    G --> I
    H --> I
    I --> J["Kiểm tra tính đúng bằng dữ liệu đối chứng"]
    J --> K["Index/query plan + tải thực"]
    K --> L["Đo p95/p99, tài nguyên, chi phí"]
    L --> M["Chốt schema, migration, hợp đồng API"]
~~~

Quy trình có thể áp dụng theo các bước:

1. **Viết câu hỏi nghiệp vụ thành điều kiện logic**, ví dụ “tồn tại *một* dòng hàng với SKU-A và quantity≥2”.
2. **Thiết kế ví dụ đối chứng âm tính**, chẳng hạn O-101 có SKU-A ở dòng này và quantity≥2 ở dòng khác. Nếu query trả O-101 thì query sai.
3. **Chỉ định semantics của optional fields**, bao gồm null, absent, empty object, empty string và dữ liệu kiểu không hợp lệ.
4. **Chọn biểu diễn và access path** phù hợp MongoDB/Redis/Cassandra/Neo4j; không chỉ dịch tên lệnh.
5. **Chọn index theo bộ lọc + sort + pagination**, rồi đo trên dữ liệu và phân bố gần thực tế.
6. **Xác định quyền ghi và consistency** cho index/read model/cache, đặc biệt khi đồng bộ sang kho khác.
7. **Kiểm tra lỗi và migration**, xem tài liệu phiên bản cũ khi thiếu trường mới sẽ cho kết quả gì.

## 14. Kiểm thử đúng ngữ nghĩa, nhất quán và lỗi truy vấn

### 14.1. Ma trận kiểm thử tối thiểu

| Input/bản ghi | Điều cần khẳng định |
|---|---|
| `items` có SKU-A qty=1 và SKU-B qty=4 | Query cùng phần tử **không** khớp SKU-A qty≥2 |
| `items` có SKU-A qty=3 | Query cùng phần tử khớp |
| `items=[]` | Không được bị coi là một dòng hàng hợp lệ |
| `promotion` thiếu hoàn toàn | `$exists:false` đúng; `{promotion:null}` cũng có thể khớp |
| `promotion=null` | `$exists:true` và `$type:"null"` đúng |
| `promotion={}` | Có object nhưng thiếu `promotion.code` |
| `promotion.code=""` | Field tồn tại nhưng là chuỗi rỗng |
| `promotion.amount` lưu string thay vì number | Không được âm thầm ép sang giá trị tiền đúng |
| Nhiều document cùng `createdAt` | Có thứ tự ổn định nhờ khóa phụ khi phân trang |
| Một đơn thay đổi giữa hai lần đọc | API nêu rõ snapshot/consistency hoặc chấp nhận biến động |

### 14.2. Khi dữ liệu biến đổi trong lúc phân trang

`skip` lớn có thể tốn công bỏ qua nhiều document. Ngoài ra, thêm/xóa bản ghi giữa các trang có thể tạo trùng hoặc bỏ sót kết quả. Với danh sách theo `createdAt DESC, _id DESC`, **keyset pagination** dùng cặp khóa để xác định trang sau; điều kiện so sánh cần đúng thứ tự và kiểu dữ liệu. Khi yêu cầu một snapshot tuyệt đối ổn định qua nhiều request, chỉ keyset không đủ: cần chính sách snapshot/phiên bản hoặc chiến lược nghiệp vụ phù hợp.

Trong Cassandra, dùng paging state của driver theo đúng câu truy vấn và cấu hình tương ứng; không tự giả định nó là snapshot bền vững cho mọi thay đổi. Trong Neo4j, dùng ORDER BY rõ ràng và xem xét keyset/consistency theo trường hợp.

### 14.3. Index không sửa được stale read

Đọc từ replica, cache Redis hoặc read model Cassandra/Neo4j có thể thấy dữ liệu chưa cập nhật dù index rất tốt. Tính đúng đòi tách:

- **Query correctness:** chọn đúng tài liệu/phần tử theo dữ liệu đang được quan sát.
- **Read consistency:** dữ liệu tại node/replica/read model có mới đúng yêu cầu không.
- **Schema semantics:** missing/null/kiểu không hợp lệ có được diễn giải đúng không.
- **Write synchronization:** index phụ/projection có theo kịp nguồn có thẩm quyền không.

Trong ứng dụng Java, timeout hoặc mất kết nối không nên được diễn giải là kết quả rỗng. Tách `not found` khỏi lỗi I/O, lỗi codec/schema và trường hợp quyền truy cập bị từ chối.

## 15. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Hướng khắc phục |
|---|---|---|
| Dùng hai dotted path trên một array document mà cần cùng item | False positive | Dùng `$elemMatch` |
| Dùng `{field:null}` để tìm **chỉ** explicit null | Lấy cả document thiếu field | Dùng `$type:"null"` ở đúng schema |
| Dùng `$ne` rồi coi field chắc chắn tồn tại | Chọn document thiếu trường | Thêm `$exists:true`/validation nếu cần |
| Dùng `$all` thay `$in` hoặc ngược lại | Sai quan hệ AND/OR của tập giá trị | Viết bảng kết quả mong đợi trước |
| Tin index có nghĩa mọi query array đều nhanh | Quét nhiều index entries/FETCH lớn | Kiểm tra `explain`, selectivity, số phần tử |
| Dùng `$size` để kỳ vọng được index lọc trực tiếp | Scan tài liệu tốn công | Đo lại; chỉ denormalize count khi thật cần và giữ đồng bộ |
| Chuyển JSON MongoDB sang Redis String rồi tìm bằng SCAN | Full scan key, chậm và khó ổn định | Thiết kế key/index phụ hoặc chọn read model phù hợp |
| Dùng `ALLOW FILTERING` thay thiết kế Cassandra partition key | Quét dữ liệu lớn, p99 xấu | Thiết kế bảng theo truy vấn hoặc index có đánh giá |
| Lưu nested map tùy ý làm Neo4j property | Lỗi kiểu/không có graph traversal thực | Dùng node và relationship hoặc biểu diễn có chủ đích |
| Trộn `null`, absent, empty trong mapper Java | Mất ý nghĩa hoặc xóa dữ liệu | Hợp đồng schema và test từng trạng thái |
| Thêm mọi index có thể nghĩ tới | Tăng chi phí ghi, bộ nhớ, storage | Giữ index theo workload có số đo |
| Không kiểm tra kết quả sau migration | Query trả thiếu dữ liệu phiên bản cũ | Kiểm thử dữ liệu đa phiên bản, backfill và quan sát |

## 16. Bài tập thực hành

**Bối cảnh:** dịch vụ Java có MongoDB là nguồn đơn hàng; Redis cache tóm tắt; Cassandra lưu lịch sử theo khách hàng và Neo4j biểu diễn quan hệ khách–sản phẩm. API cần hỗ trợ các tiêu chí tìm kiếm:

- Lọc theo `customerId` (bắt buộc).
- Có thể lọc theo `shippingAddress.city`.
- Có thể chọn SKU và số lượng tối thiểu **trong một dòng hàng**.
- Chọn đơn có cả hai nhãn `gift` và `priority`.
- Chọn đơn **chưa từng có trường** `promotion`.
- Trả 20 đơn mới nhất, phân trang ổn định khi có thời gian tạo trùng nhau.

**Nhiệm vụ:**

1. Viết truy vấn MongoDB để lọc SKU-A, `quantity >= 2` trong **cùng item**, rồi giải thích vì sao O-101 không được khớp.
2. Viết điều kiện MongoDB để chọn đơn có **hai nhãn** và một điều kiện khác để chọn đơn có **ít nhất một** trong hai nhãn.
3. Viết ba truy vấn phân biệt `promotion` vắng mặt, explicit null và `promotion.code` hiện diện.
4. Đề xuất hai compound index ứng viên cho truy vấn có/không có điều kiện SKU. Giải thích thứ tự lọc, sort và chỉ mục multikey.
5. Nêu cách port Java biểu diễn một `city` không được yêu cầu lọc khác với trường `city` phải vắng mặt trong database.
6. Nếu Redis chỉ chứa JSON String và Cassandra được phân vùng theo `customerId`, hãy nêu truy vấn nào có thể phục vụ trực tiếp, truy vấn nào cần read model/index phù hợp.
7. Với Neo4j, viết pattern bảo đảm `sku` và `quantity` trên **cùng node dòng hàng**. Nêu cách biểu diễn một địa chỉ tùy chọn.
8. Lập kế hoạch kiểm tra hiệu năng gồm `explain`, số document/index key quét, p95/p99, độ trễ cache và sai lệch do projection chưa đồng bộ.

### Hướng giải có giải thích

**Câu 1:**

~~~javascript
db.orders.find({
  items: {
    $elemMatch: {
      sku: "SKU-A",
      quantity: { $gte: 2 }
    }
  }
})
~~~

O-101 có SKU-A với quantity 1, vì vậy không có item thỏa cả hai điều kiện. O-102 có SKU-A với quantity 3 nên khớp.

**Câu 2:** dùng `{tags: {$all:["gift","priority"]}}` cho **đủ cả hai**, và `{tags: {$in:["gift","priority"]}}` cho **ít nhất một**. Cần xác định rõ nghiệp vụ về trường tags thiếu hoặc sai kiểu.

**Câu 3:** dùng `{promotion: {$exists:false}}`, `{promotion: {$type:"null"}}` và `{"promotion.code": {$exists:true}}`. Đừng dùng `{promotion:null}` khi chỉ muốn explicit null.

**Câu 4:** một ứng viên là `{customerId:1, "shippingAddress.city":1, createdAt:-1, _id:-1}` cho query có điều kiện city; một ứng viên khác là `{customerId:1, "items.sku":1, createdAt:-1, _id:-1}` cho query theo SKU. Nhưng nếu query có `$elemMatch` thêm quantity và sort, cần kiểm tra tính hiệu quả của filter/sort và multikey index; có thể phải chọn index khác hoặc chấp nhận sort có giới hạn. Không mặc định cả hai index đã tối ưu cho tất cả tổ hợp filter.

**Câu 5:** dùng kiểu filter thể hiện trạng thái không được yêu cầu (ví dụ `Optional.empty()` cho **bỏ điều kiện**, và một enum riêng nếu API hỗ trợ **IS_MISSING**) thay vì truyền `null` không rõ nghĩa.

**Câu 6:** Redis cần các key/index phụ hoặc khả năng search bổ sung. Cassandra thuận tiện khi query bắt đầu bằng partition key đã thiết kế; lọc city, SKU, nhãn tùy ý thường yêu cầu read model theo access pattern hoặc index năng lực đã kiểm chứng.

**Câu 7:** dùng `MATCH (o:Order)-[:HAS_LINE]->(line:OrderLine) WHERE line.sku=$sku AND line.quantity >= $minQuantity`; hai điều kiện cùng trên `line`. Dùng `OPTIONAL MATCH` cho address relation khi muốn giữ order không có address.

**Câu 8:** chạy dữ liệu đối chứng, kiểm tra plan và số index/documents quét, đo độ trễ toàn API, error rate và độ trễ đồng bộ của read model. Một index nhanh không chứng minh query đúng nếu các phần tử khác nhau bị trộn điều kiện.

## 17. Ghi nhớ

**Trường lồng nhau** yêu cầu đường dẫn truy vấn rõ ràng; **mảng** yêu cầu hiểu mỗi điều kiện có phải khớp **cùng một phần tử** hay không; **trường tùy chọn** yêu cầu phân biệt **vắng mặt, null, rỗng và sai kiểu**. Trong MongoDB, các công cụ then chốt là dotted path, `$elemMatch`, `$exists`, `$type`, toán tử mảng, multikey index và `explain`.

Trong ứng dụng Java truy cập **MongoDB, Redis, Cassandra và Neo4j**, đừng cố ép cùng một cú pháp lên bốn mô hình lưu trữ. Hãy bắt đầu từ **câu hỏi nghiệp vụ và tập kết quả đúng**, chọn biểu diễn/index thích hợp, đặt giới hạn truy vấn và kiểm tra hiệu năng theo dữ liệu thực. Cuối cùng, xác nhận hợp đồng nhất quán, quyền sở hữu dữ liệu và cách xử lý lỗi để truy vấn vừa **đúng** vừa **có thể vận hành ổn định**.
