# Truy vấn trường lồng nhau và phần tử mảng

## 1. Mục tiêu: tìm đúng dữ liệu trong document có cấu trúc

MongoDB lưu dữ liệu dưới dạng BSON document. Một đơn hàng có thể chứa document lồng nhau cho địa chỉ giao hàng, danh sách `items` cho từng dòng sản phẩm và mảng `tags` cho các đặc tính. Trong Java, việc tìm đơn theo `tenantId` hoặc `status` khá trực tiếp; phần dễ sai là **truy vấn một trường nằm trong document lồng nhau hoặc xác định các điều kiện phải đúng trên cùng một phần tử mảng**.

Ví dụ nghiệp vụ: “Tìm các đơn của cửa hàng `shop-vn` có ít nhất **một dòng hàng** mang SKU `BOOK-02` và số lượng từ 3 trở lên.” Nếu viết hai điều kiện theo dot notation mà không hiểu cách MongoDB xử lý mảng, truy vấn có thể trả **đơn sai**, vì SKU và số lượng nằm ở hai dòng hàng khác nhau.

Bài thuộc chương **Truy vấn MongoDB** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**: thực hành cách ứng dụng Java truy cập kho NoSQL qua driver và lựa chọn thiết kế truy vấn, chỉ mục, độ nhất quán và xử lý lỗi. Trọng tâm của bài này là **dot notation, toán tử truy vấn mảng, `$elemMatch`, projection, aggregation và multikey index** trong MongoDB; các công nghệ Redis, Cassandra và Neo4j chỉ là bối cảnh so sánh, không phải cú pháp thay thế cho MongoDB.

Sau bài này, bạn có thể:

1. Viết truy vấn tới trường lồng nhau và giải thích chính xác cách so khớp khi gặp mảng.
2. Phân biệt **điều kiện trên các phần tử bất kỳ** với **nhiều điều kiện trên cùng một phần tử**.
3. Dùng `$elemMatch`, `$in`, `$all`, `$size`, `$exists` và các toán tử phù hợp mà không đổi sai ý nghĩa nghiệp vụ.
4. Trả về trường cần thiết bằng projection và chỉ lấy các phần tử mảng khớp khi đó là yêu cầu thật.
5. Viết các truy vấn tương ứng bằng MongoDB Java synchronous driver với BSON filters, projections, indexes.
6. Thiết kế và kiểm tra multikey index, phân tích `explain("executionStats")`, phân trang và kiểm thử document biên.

## 2. Dữ liệu mẫu và quy tắc ánh xạ

Một collection `orders` có document như sau (dùng MongoDB Shell; `ISODate` là giá trị kiểu Date, không phải chuỗi thông thường):

```javascript
db.orders.insertMany([
  {
    _id: "ORD-1001",
    tenantId: "shop-vn",
    status: "PAID",
    customer: {
      id: "CUS-01",
      profile: { tier: "gold" }
    },
    shipping: {
      address: { city: "Hồ Chí Minh", district: "Quận 1" }
    },
    tags: ["express", "gift"],
    items: [
      {
        sku: "BOOK-02", quantity: 1, unitPrice: 40000,
        attributes: { color: "red" }
      },
      {
        sku: "PEN-01", quantity: 5, unitPrice: 12000,
        attributes: { color: "blue" }
      }
    ],
    createdAt: ISODate("2026-11-20T08:00:00Z")
  },
  {
    _id: "ORD-1002",
    tenantId: "shop-vn",
    status: "PAID",
    customer: { id: "CUS-02", profile: { tier: "silver" } },
    shipping: {
      address: { city: "Hà Nội", district: "Ba Đình" }
    },
    tags: ["gift"],
    items: [
      {
        sku: "BOOK-02", quantity: 4, unitPrice: 40000,
        attributes: { color: "green" }
      }
    ],
    createdAt: ISODate("2026-11-20T09:00:00Z")
  },
  {
    _id: "ORD-1003",
    tenantId: "shop-vn",
    status: "CREATED",
    shipping: {
      address: { city: "Hồ Chí Minh" }
    },
    tags: [],
    items: [
      { sku: "BOOK-02", quantity: 2 },
      { sku: "BOOK-02", quantity: 2 }
    ],
    createdAt: ISODate("2026-11-20T10:00:00Z")
  },
  {
    _id: "ORD-1004",
    tenantId: "other-shop",
    status: "PAID",
    shipping: { address: { city: "Hà Nội" } },
    tags: ["express"],
    items: [
      { sku: "BOOK-02", quantity: 8 }
    ],
    createdAt: ISODate("2026-11-20T11:00:00Z")
  }
]);
```

Các document không bắt buộc có cùng trường. `ORD-1003` không có `customer`; trường `items` là một mảng document, `tags` là mảng scalar. Việc thiếu trường là một trường hợp cần kiểm thử, không nên tự coi là lỗi driver.

Để so sánh kết quả của các truy vấn, có thể chạy:

```javascript
db.orders.find(
  { tenantId: "shop-vn" },
  { _id: 1, "shipping.address.city": 1, "items.sku": 1 }
);
```

Projection trên chỉ chọn các trường; nó **không làm mỗi phần tử trong `items` phải thỏa bộ lọc nào**. Chúng ta sẽ phân biệt rõ việc **lọc document** với việc **lọc phần tử của mảng được trả về**.

### 2.1. Các loại giá trị trong BSON

MongoDB phân biệt các kiểu BSON, ví dụ chuỗi `"4"` khác số `4`, giá trị `Date` khác chuỗi ISO và ObjectId khác chuỗi ký tự biểu diễn của ObjectId. Truy vấn từ Java nên truyền đúng kiểu BSON cho dữ liệu được lưu:

- `new Date(...)` hoặc codec được cấu hình nếu trường là BSON Date.
- Số lượng nên lưu và so sánh bằng kiểu số nhất quán.
- ID cần dùng đúng kiểu `String`, `ObjectId` hoặc UUID mapping đã lựa chọn.
- Trường ngày/timezone cần có quy ước chuyển từ `Instant` của Java.
- Không tự coi một path bị thiếu và một path có `null` là hoàn toàn tương đương.

Kiểu dữ liệu không nhất quán sẽ làm kết quả truy vấn và khả năng sử dụng chỉ mục khó dự đoán, dù cú pháp trông giống nhau.

## 3. Dot notation: đi qua document lồng nhau bằng đường dẫn

Khi document có trường:

```javascript
{
  shipping: {
    address: {
      city: "Hồ Chí Minh",
      district: "Quận 1"
    }
  }
}
```

truy vấn đúng trên trường lồng nhau là:

```javascript
db.orders.find({
  tenantId: "shop-vn",
  "shipping.address.city": "Hồ Chí Minh"
});
```

Kết quả trên dữ liệu mẫu là `ORD-1001` và `ORD-1003`. Dấu chấm `.` chỉ đường dẫn vào cấp lồng nhau; tên trường có dấu chấm phải đặt trong dấu nháy trong JavaScript object literal.

### 3.1. So khớp trường con khác so khớp cả embedded document

Câu sau yêu cầu trường `shipping.address` có một document phù hợp với giá trị được chỉ định:

```javascript
db.orders.find({
  "shipping.address": {
    city: "Hồ Chí Minh",
    district: "Quận 1"
  }
});
```

Với phép equality trực tiếp trên embedded document, **hình dạng và thứ tự trường** của document có thể ảnh hưởng đến việc so khớp; các trường phụ, thiếu trường hoặc khác thứ tự có thể khiến truy vấn không match. Vì vậy, nếu nghiệp vụ chỉ cần điều kiện về hai trường con, cách rõ ràng hơn là:

```javascript
db.orders.find({
  "shipping.address.city": "Hồ Chí Minh",
  "shipping.address.district": "Quận 1"
});
```

Đối tượng `shipping.address` có thể còn các trường khác như `postalCode` mà truy vấn vẫn match. Tuy nhiên, nếu các giá trị nằm trong **một mảng embedded documents** thay vì một document đơn lẻ, nhiều điều kiện dot notation có quy tắc khác; phần sau sẽ xử lý.

### 3.2. Kết hợp toán tử so sánh và logic

Tìm đơn đã thanh toán, giao tới Hà Nội, tạo sau một mốc thời gian:

```javascript
db.orders.find({
  tenantId: "shop-vn",
  status: "PAID",
  "shipping.address.city": "Hà Nội",
  createdAt: { $gte: ISODate("2026-11-20T00:00:00Z") }
});
```

Các điều kiện cấp cao trong object query mặc định có ý nghĩa AND. Nếu muốn điều kiện OR, dùng `$or` với từng nhánh:

```javascript
db.orders.find({
  tenantId: "shop-vn",
  $or: [
    { "shipping.address.city": "Hà Nội" },
    { "shipping.address.city": "Hồ Chí Minh" }
  ]
});
```

Dù query có chỉ mục tốt, vẫn phải giữ điều kiện phân quyền như `tenantId` hoặc khóa chủ sở hữu ở **mọi nhánh truy vấn có thể thực thi**. Không được coi bộ lọc đến từ HTTP request là đã đáng tin nếu chưa đối chiếu với principal được xác thực.

## 4. Dot notation trên mảng: một điều kiện có thể match bất kỳ phần tử nào

Trường `items` không phải document đơn mà là một **mảng document**:

```javascript
items: [
  { sku: "BOOK-02", quantity: 1 },
  { sku: "PEN-01", quantity: 5 }
]
```

MongoDB cho phép:

```javascript
db.orders.find({
  "items.sku": "BOOK-02"
});
```

Điều kiện này match document nếu **có ít nhất một phần tử phù hợp** trong mảng `items` chứa trường con `sku = "BOOK-02"`. Trên bộ mẫu, cả bốn đơn có một dòng hàng `BOOK-02`; muốn giới hạn tenant, thêm `tenantId: "shop-vn"`.

Tương tự:

```javascript
db.orders.find({
  "items.quantity": { $gte: 3 }
});
```

Một đơn match nếu có ít nhất một phần tử mảng có `quantity >= 3`. Trong bộ mẫu, `ORD-1001`, `ORD-1002` và `ORD-1004` match.

### 4.1. Cạm bẫy lớn: hai điều kiện có thể match hai phần tử khác nhau

Xét truy vấn:

```javascript
db.orders.find({
  tenantId: "shop-vn",
  "items.sku": "BOOK-02",
  "items.quantity": { $gte: 3 }
});
```

Nó có vẻ hỏi “đơn nào có BOOK-02 với số lượng ít nhất 3?”. Nhưng đây **không phải ý nghĩa được bảo đảm**. MongoDB có thể tìm:

- Một phần tử bất kỳ có `sku = "BOOK-02"`.
- Một phần tử **khác** có `quantity >= 3`.

Trong `ORD-1001`, `BOOK-02` có số lượng 1, còn `PEN-01` có số lượng 5. Truy vấn trên **vẫn match ORD-1001**. Nó cũng match `ORD-1002` vì BOOK-02 có quantity 4. Trong khi đó, nghiệp vụ chỉ muốn `ORD-1002`.

Đây là khác biệt cơ bản giữa:

> “Có phần tử đáp ứng A, và có phần tử đáp ứng B”  
> với  
> “Có **cùng một phần tử** đáp ứng cả A và B”.

Nếu chuyển nhầm từ một điều kiện thành hai điều kiện độc lập, ứng dụng có thể đưa ra quyết định sai về tồn kho, chiết khấu, phí vận chuyển hoặc kiểm tra đơn hàng.

## 5. `$elemMatch`: buộc các điều kiện thuộc cùng phần tử mảng

Dùng `$elemMatch` khi cần ít nhất một phần tử mảng thỏa **tập điều kiện cùng lúc**:

```javascript
db.orders.find({
  tenantId: "shop-vn",
  items: {
    $elemMatch: {
      sku: "BOOK-02",
      quantity: { $gte: 3 }
    }
  }
});
```

Trên dữ liệu mẫu, chỉ `ORD-1002` match. MongoDB yêu cầu tồn tại một phần tử của `items` mà cả `sku` và `quantity` đều đúng.

### 5.1. Bảng sự khác biệt trên dữ liệu mẫu

| Đơn | Nội dung `items` liên quan | Dot notation độc lập | `$elemMatch` cùng phần tử |
| --- | --- | --- | --- |
| `ORD-1001` | BOOK-02 ×1, PEN-01 ×5 | Match | **Không match** |
| `ORD-1002` | BOOK-02 ×4 | Match | Match |
| `ORD-1003` | BOOK-02 ×2, BOOK-02 ×2 | Không match | Không match |
| `ORD-1004` | BOOK-02 ×8 | Match nhưng khác tenant | Match nếu bỏ lọc tenant |

Bảng dùng điều kiện SKU BOOK-02, quantity từ 3 trở lên. `ORD-1003` có **hai** dòng BOOK-02 mỗi dòng 2; `elemMatch` không tự **cộng** thành 4. Nếu nghiệp vụ cần tổng số lượng theo SKU, hãy dùng aggregation hoặc duy trì trường tổng đã tính có quy tắc cập nhật đúng; không dùng `$elemMatch` cho phép tính tổng.

### 5.2. Một điều kiện hay nhiều điều kiện?

Với một điều kiện đơn:

```javascript
db.orders.find({ "items.sku": "BOOK-02" });
```

có thể đủ để kiểm tra tồn tại một phần tử mảng có SKU đó. Nhưng khi yêu cầu đồng thời **SKU, số lượng, giá, màu hoặc thuộc tính khác của cùng dòng**, hãy gom tất cả vào một `$elemMatch`:

```javascript
db.orders.find({
  items: {
    $elemMatch: {
      sku: "BOOK-02",
      quantity: { $gte: 3 },
      "attributes.color": "green"
    }
  }
});
```

`attributes.color` là trường lồng nhau **bên trong mỗi phần tử** của `items`. `ORD-1002` thỏa các điều kiện trên.

Không phải cứ dùng `$elemMatch` là kết quả projection tự chỉ chứa phần tử khớp; `$elemMatch` trong **filter** quyết định document nào được chọn. Muốn lọc cả nội dung mảng trả về, xem phần projection và aggregation phía dưới.

### 5.3. Hai `$elemMatch` khác nhau vẫn có thể match hai phần tử

```javascript
db.orders.find({
  $and: [
    { items: { $elemMatch: { sku: "BOOK-02" } } },
    { items: { $elemMatch: { quantity: { $gte: 5 } } } }
  ]
});
```

Ở đây mỗi `$elemMatch` có thể được thỏa bởi **phần tử khác nhau**. Muốn cả SKU và quantity nằm trên cùng dòng hàng, phải dùng **một** `$elemMatch` chứa cả hai điều kiện.

### 5.4. Mảng scalar cũng dùng được `$elemMatch`

Ví dụ một document lưu `scores: [65, 82, 94]`. Nghiệp vụ cần **có một điểm** nằm trong khoảng `[80, 90)`:

```javascript
db.assessments.find({
  scores: {
    $elemMatch: { $gte: 80, $lt: 90 }
  }
});
```

Nếu dùng:

```javascript
db.assessments.find({
  scores: { $gte: 80, $lt: 90 }
});
```

các điều kiện trên mảng có thể được thỏa bởi các phần tử khác nhau; một mảng như `[70, 95]` có thể thỏa cả hai điều kiện tổng thể nhưng không có phần tử nào thuộc khoảng yêu cầu. `$elemMatch` diễn đạt “cùng một điểm”.

Lưu ý: `$elemMatch` yêu cầu trường được match là **mảng**. Nếu schema đôi lúc lưu `scores` là số đơn, việc dùng dot/range query có thể cho kết quả khác truy vấn `$elemMatch`; dữ liệu không thống nhất kiểu cần được kiểm tra hoặc di chuyển trước.

## 6. Các toán tử thường dùng trên mảng

### 6.1. So khớp một giá trị nằm trong mảng

```javascript
db.orders.find({
  tenantId: "shop-vn",
  tags: "express"
});
```

Câu này match document nếu trường `tags` là mảng chứa phần tử `"express"`; trên mẫu là `ORD-1001`. Với trường scalar cùng giá trị, phép equality cũng có thể match. Nếu cần chắc chắn trường là mảng, bổ sung kiểm tra schema/type phù hợp.

### 6.2. `$in`: có ít nhất một giá trị thuộc tập cho phép

```javascript
db.orders.find({
  tags: { $in: ["express", "fragile"] }
});
```

Match nếu trường phù hợp với một trong các giá trị được chỉ định; khi trường là mảng, có thể match nếu ít nhất một phần tử phù hợp. `$in` không đòi **tất cả** giá trị của danh sách phải có mặt.

Với hàng trăm/hàng nghìn giá trị trong `$in`, chi phí query và kế hoạch index có thể thay đổi đáng kể. Hãy giới hạn đầu vào, dùng index phù hợp và đo hiệu năng; không nhồi vô hạn SKU từ HTTP request vào một query.

### 6.3. `$all`: chứa tất cả các giá trị đã cho

```javascript
db.orders.find({
  tags: { $all: ["express", "gift"] }
});
```

Điều kiện này yêu cầu mảng chứa cả hai tag, không đòi chúng ở thứ tự bất kỳ cố định; `ORD-1001` match. `$all` không có nghĩa mảng chỉ chứa đúng hai giá trị; những tag khác vẫn có thể hiện diện.

Đối với **mảng embedded documents**, cần cẩn trọng: dùng `$all` với nhiều điều kiện `$elemMatch` có thể mô tả rằng tồn tại **các phần tử** đáp ứng từng điều kiện khác nhau; nó không tự chứng minh tất cả các điều kiện nằm trên **một** phần tử. Đặt đúng cấu trúc query theo yêu cầu nghiệp vụ.

### 6.4. So khớp nguyên mảng khác với membership

```javascript
db.orders.find({
  tags: ["express", "gift"]
});
```

Phép equality với một array value thường yêu cầu cấu trúc mảng so khớp đầy đủ, bao gồm thứ tự phần tử. Nó khác hoàn toàn `tags: "express"` (kiểm tra membership) và `tags: { $all: ["express", "gift"] }` (kiểm tra có cả hai tag, không buộc chỉ có chúng).

Không dùng phép equality nguyên mảng khi người dùng chỉ muốn lọc một tag.

### 6.5. `$size`: kích thước chính xác của mảng

```javascript
db.orders.find({
  items: { $size: 2 }
});
```

Trong dữ liệu mẫu, `ORD-1001` và `ORD-1003` có 2 phần tử. Đây là **số dòng hàng**, không phải tổng số lượng sản phẩm. `$size` dùng giá trị nguyên cụ thể; nó không trực tiếp hỗ trợ điều kiện kiểu `$gte: 2` theo cách thông thường.

MongoDB không thể dùng index để tối ưu **phần điều kiện `$size`** theo cách giống equality/range đơn giản trên giá trị được lưu sẵn. Nếu nghiệp vụ thường xuyên lọc “đơn có từ 10 dòng hàng”, có thể duy trì trường `itemCount` và index trường đó, nhưng phải cập nhật `itemCount` cùng với `items` theo ranh giới nguyên tử thích hợp để tránh sai lệch.

### 6.6. Phần tử tại vị trí cụ thể

```javascript
db.orders.find({ "items.0.sku": "BOOK-02" });
```

Path `items.0.sku` chỉ quan tâm phần tử đầu tiên. `ORD-1001`, `ORD-1002`, `ORD-1003` và `ORD-1004` đều có BOOK-02 là phần tử đầu. Nhưng truy vấn dựa trên vị trí chỉ đúng nếu **thứ tự mảng mang ý nghĩa nghiệp vụ** và được duy trì khi thêm/xóa/sắp xếp. Với dòng đơn hàng thông thường, nên tra cứu theo SKU/ID của dòng, không theo index cố định của mảng.

## 7. Trường thiếu, `null`, mảng rỗng và sai kiểu

MongoDB document có thể thiếu `shipping.address.city`, có `city: null` hoặc lưu sai kiểu. Những trường hợp này có thể dẫn tới kết quả rất khác nhau.

| Filter | Ý nghĩa phổ biến | Cần lưu ý |
| --- | --- | --- |
| `{ "shipping.address.city": { $exists: true } }` | Path tồn tại | Có thể tồn tại với giá trị `null` |
| `{ "shipping.address.city": { $exists: false } }` | Path không tồn tại | Không đồng nghĩa giá trị `null` |
| `{ "shipping.address.city": null }` | Match `null` hoặc path bị thiếu theo ngữ nghĩa equality của MongoDB | Không đủ để phân biệt hai trường hợp |
| `{ "shipping.address.city": { $ne: null } }` | Kiểm tra giá trị không phải `null` theo ngữ nghĩa MongoDB | Không thay thế validation schema/kiểu cụ thể |
| `{ items: [] }` | Mảng có giá trị bằng mảng rỗng | Khác với trường `items` bị thiếu |
| `{ items: { $size: 0 } }` | Trường chứa mảng độ dài 0 | Không match trường chỉ thiếu |
| `{ items: { $type: "array" } }` | Kiểm tra thuộc tính có kiểu mảng theo ngữ nghĩa `$type` | Không bảo đảm phần tử bên trong đúng schema |

Ví dụ tìm document có đường dẫn thành phố được lưu:

```javascript
db.orders.find({
  "shipping.address.city": { $exists: true }
});
```

Muốn phân biệt `null` với path không có mặt, phải thiết kế điều kiện thích hợp hoặc chuẩn hóa schema, và kiểm thử trên dữ liệu mẫu có **trường thiếu, trường null, mảng rỗng, phần tử null và mixed types**.

Lưu ý bổ sung về phủ định: `$ne` và `$nin` có thể match cả document **không chứa trường** theo ngữ nghĩa của các toán tử này. Query “không có tag express” có thể bao gồm tài liệu không có `tags`; nếu nghiệp vụ đòi mảng tags có mặt, hãy kiểm tra điều kiện đó riêng. Với bộ lọc quan trọng về quyền truy cập hoặc tiền, phải thử các trường hợp biên trước khi đưa lên production.

## 8. Projection: lọc document không có nghĩa lọc phần tử mảng trả về

Giả sử filter chỉ chọn document chứa ít nhất một BOOK-02 số lượng từ 3:

```javascript
db.orders.find({
  items: {
    $elemMatch: {
      sku: "BOOK-02",
      quantity: { $gte: 3 }
    }
  }
});
```

Kết quả là các **document** match. Nếu không chỉ định projection, trường `items` có thể được trả với **toàn bộ dòng hàng**, không chỉ dòng đã đáp ứng điều kiện. Đây là khác biệt giữa **lọc tập document** và **biến đổi nội dung document trong response**.

### 8.1. Chỉ chọn các trường cần thiết

```javascript
db.orders.find(
  { tenantId: "shop-vn" },
  {
    _id: 1,
    status: 1,
    "shipping.address.city": 1,
    "items.sku": 1,
    "items.quantity": 1
  }
);
```

Projection giúp giảm payload khi document lớn, nhưng `"items.sku": 1` và `"items.quantity": 1` **không phải lệnh xóa các phần tử mảng không phù hợp**. Nó chọn trường từ mỗi phần tử trong mảng theo quy tắc projection.

Nếu có tài liệu chứa nhiều dòng hàng, các phép lọc thông thường vẫn có thể tải nhiều dữ liệu ngoài nhu cầu. Khi API chỉ muốn trả đúng một hoặc tất cả dòng hàng match điều kiện, hãy dùng projection/aggregation thích hợp.

### 8.2. `$elemMatch` trong projection: một phần tử match

```javascript
db.orders.find(
  {
    tenantId: "shop-vn",
    items: { $elemMatch: { sku: "BOOK-02", quantity: { $gte: 3 } } }
  },
  {
    _id: 1,
    items: { $elemMatch: { sku: "BOOK-02", quantity: { $gte: 3 } } }
  }
);
```

`$elemMatch` được dùng ở **vị trí projection** để chỉ trả **phần tử đầu tiên khớp** của trường mảng, theo hành vi projection operator. Nếu có nhiều dòng hàng cùng SKU đáp ứng điều kiện, câu trên **không** trả tất cả chúng.

Cũng cần phân biệt với toán tử positional `"$"` trong projection hoặc update: ký hiệu và điều kiện áp dụng có giới hạn riêng. Không dùng tùy tiện positional operator khi điều kiện chứa nhiều mảng phức tạp mà chưa kiểm tra kết quả thực tế.

### 8.3. `$slice` trong projection: vị trí chứ không phải điều kiện

```javascript
db.orders.find(
  { tenantId: "shop-vn" },
  { items: { $slice: 2 }, status: 1 }
);
```

`$slice` projection trả một số phần tử theo vị trí đầu/cuối hoặc cửa sổ; nó không chọn “mọi phần tử có SKU BOOK-02”. Nó phù hợp cho giao diện preview vài dòng đầu, không thay một query lọc giá trị.

## 9. Aggregation: chọn tất cả phần tử phù hợp, tính tổng và nhóm

Khi yêu cầu là “trả tất cả dòng hàng BOOK-02 thỏa điều kiện” hoặc “tổng số BOOK-02 trong đơn”, có thể dùng aggregation pipeline.

### 9.1. `$filter` giữ lại nhiều phần tử của mảng

```javascript
db.orders.aggregate([
  {
    $match: {
      tenantId: "shop-vn",
      items: {
        $elemMatch: { sku: "BOOK-02", quantity: { $gte: 2 } }
      }
    }
  },
  {
    $project: {
      _id: 1,
      matchingItems: {
        $filter: {
          input: "$items",
          as: "line",
          cond: {
            $and: [
              { $eq: ["$$line.sku", "BOOK-02"] },
              { $gte: ["$$line.quantity", 2] }
            ]
          }
        }
      }
    }
  }
]);
```

Kết quả sẽ chỉ chứa các dòng match trong `matchingItems` cho từng document đã được chọn. Với `ORD-1003`, cả **hai** dòng BOOK-02 số lượng 2 đều xuất hiện; với `ORD-1002`, một dòng số lượng 4. `ORD-1001` không qua `$match` vì dòng BOOK-02 có quantity 1.

Trong ví dụ này, `$match` trước `$project` giúp giới hạn document phải xử lý; có thể dùng index tùy thiết kế. `$filter` trong projection của aggregation là biểu thức biến đổi mảng **sau khi đã lấy document**, không phải một index mới tự động. Nếu schema có document mà `items` không phải mảng, `$filter` có thể lỗi; cần validate kiểu hoặc xây chính sách fallback. Với `items` thiếu/null, hành vi của `$filter` khác với một mảng hợp lệ rỗng.

### 9.2. `$unwind` để biến mỗi phần tử thành một bản ghi pipeline

```javascript
db.orders.aggregate([
  { $match: { tenantId: "shop-vn" } },
  { $unwind: "$items" },
  {
    $match: {
      "items.sku": "BOOK-02",
      "items.quantity": { $gte: 2 }
    }
  },
  {
    $project: {
      _id: 1,
      sku: "$items.sku",
      quantity: "$items.quantity"
    }
  }
]);
```

Sau `$unwind`, mỗi document pipeline đại diện cho **một phần tử items**. Hai điều kiện dot notation trên `items.sku` và `items.quantity` lúc này áp dụng cho cùng **dòng đã được bung ra**. Một đơn có thể xuất hiện **nhiều lần** nếu nhiều phần tử match.

Theo mặc định, `$unwind` có thể loại các document có mảng rỗng, thiếu trường hoặc null theo cách xử lý được cấu hình; `preserveNullAndEmptyArrays` điều chỉnh việc giữ các document đó nếu cần. Cần xác định rõ đơn vị kết quả của API là **đơn hàng** hay **dòng hàng**.

### 9.3. Tính tổng số lượng bằng `$group`

```javascript
db.orders.aggregate([
  { $match: { tenantId: "shop-vn" } },
  { $unwind: "$items" },
  { $match: { "items.sku": "BOOK-02" } },
  {
    $group: {
      _id: "$_id",
      bookQuantity: { $sum: "$items.quantity" }
    }
  },
  { $match: { bookQuantity: { $gte: 3 } } }
]);
```

Bây giờ `ORD-1003` **được chọn** vì có hai dòng BOOK-02 số lượng 2, tổng thành 4. Đây là **nghiệp vụ khác** với một `$elemMatch` yêu cầu có một dòng đơn lẻ đạt 3.

Cần xác định `quantity` là số dương hợp lệ và có kiểu số nhất quán; nếu dữ liệu bị lỗi như chuỗi `"2"` hoặc thiếu quantity, kết quả tổng có thể khác mong muốn. Việc áp dụng validation ở ranh giới ghi giúp truy vấn aggregation tin cậy hơn.

### 9.4. Chọn `$filter` hay `$unwind`?

| Nhu cầu | Gợi ý |
| --- | --- |
| Lọc **document** có ít nhất một dòng hàng match | `$elemMatch` trong filter |
| Trả một phần tử phù hợp đầu tiên | `$elemMatch` trong projection |
| Trả **toàn bộ** phần tử phù hợp trong từng document | `$filter` trong aggregation |
| Xử lý từng phần tử thành một hàng của pipeline | `$unwind` |
| Cộng tổng / nhóm theo SKU hoặc đơn hàng | `$unwind` + `$group`, hoặc biểu thức aggregation tương đương |
| Chỉ xem vài phần tử đầu tiên | `$slice` projection |
| Chỉ kiểm tra mảng có đủ các tag | `$all` |
| Kiểm tra một scalar/một giá trị nằm trong mảng | Equality hoặc `$in` |

Không chọn aggregation chỉ vì truy vấn “trông hiện đại hơn”. Đầu tiên xác định **đơn vị cần lấy** và **chi phí phù hợp với truy vấn**.


## 10. Viết truy vấn bằng MongoDB Java Driver

Ứng dụng Java nên xây filter bằng **BSON builder API** của MongoDB driver thay vì ghép chuỗi JSON bằng input của người dùng. Điều này giúp truyền đúng kiểu dữ liệu, giảm lỗi quoting và làm rõ ý nghĩa query.

Ví dụ sau dùng API của **MongoDB synchronous Java driver** với package `com.mongodb.client` và `com.mongodb.client.model`. Giả định `tenantId` được xác định từ ngữ cảnh người dùng đã xác thực, không tin vào một tham số do client tùy ý lựa chọn.

### 10.1. Truy vấn nested field và mảng document

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.conversions.Bson;

import java.util.ArrayList;
import java.util.List;

final class OrderQueryAdapter {
    private final MongoCollection<Document> orders;

    OrderQueryAdapter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    List<Document> findOrdersShippingToCity(
        String tenantId, String city, int size
    ) {
        int limit = pageSize(size);

        Bson filter = Filters.and(
            Filters.eq("tenantId", tenantId),
            Filters.eq("shipping.address.city", city)
        );

        return orders.find(filter)
            .projection(Projections.fields(
                Projections.include(
                    "_id", "status", "shipping.address.city", "createdAt"
                )
            ))
            .sort(Sorts.orderBy(
                Sorts.descending("createdAt"),
                Sorts.descending("_id")
            ))
            .limit(limit)
            .into(new ArrayList<>());
    }

    List<Document> findWithMatchingLine(
        String tenantId, String sku, int minQuantity, int size
    ) {
        int limit = pageSize(size);

        Bson sameLine = Filters.elemMatch(
            "items",
            Filters.and(
                Filters.eq("sku", sku),
                Filters.gte("quantity", minQuantity)
            )
        );

        Bson filter = Filters.and(
            Filters.eq("tenantId", tenantId),
            sameLine
        );

        return orders.find(filter)
            .projection(Projections.fields(
                Projections.include(
                    "_id", "status", "items.sku",
                    "items.quantity", "createdAt"
                )
            ))
            .sort(Sorts.orderBy(
                Sorts.descending("createdAt"),
                Sorts.descending("_id")
            ))
            .limit(limit)
            .into(new ArrayList<>());
    }

    private static int pageSize(int requested) {
        if (requested < 1 || requested > 100) {
            throw new IllegalArgumentException(
                "page size must be from 1 to 100"
            );
        }
        return requested;
    }
}
```

Những điểm cần chú ý:

- `Filters.eq("shipping.address.city", city)` dùng đường dẫn với dấu chấm, không tạo một embedded document để so sánh equality nguyên object.
- `Filters.elemMatch("items", ...)` xác định **cùng một phần tử** phải có SKU và quantity đạt yêu cầu.
- `Filters.and(...)` cấp ngoài đảm bảo vừa match tenant, vừa match phần tử mảng.
- `Projections.include("items.sku", "items.quantity")` **không loại bỏ dòng hàng không match**; chỉ chọn field trên tất cả phần tử được trả về.
- `limit` áp dụng tại database, tránh tải hàng nghìn document rồi cắt danh sách trong Java.
- Sort gồm `createdAt` và `_id` để có thứ tự phân xử ổn định khi timestamp trùng, với điều kiện kiểu và giá trị sort đúng schema.
- Ví dụ chưa triển khai cursor, timeout, error mapping, phép kiểm tra quyền cụ thể và các thuộc tính `null`/sai kiểu. Các phần đó phải được bổ sung cho adapter sản xuất.

### 10.2. Java dùng `$in`, `$all`, `$size` và `$exists`

Các builder tương ứng:

```java
import static com.mongodb.client.model.Filters.*;

Bson anyAllowedTag =
    in("tags", "express", "fragile");

Bson bothTags =
    all("tags", "express", "gift");

Bson exactlyTwoLines =
    size("items", 2);

Bson hasShippingCity =
    exists("shipping.address.city", true);

Bson query = and(
    eq("tenantId", "shop-vn"),
    bothTags,
    hasShippingCity
);
```

Bộ lọc ở trên là ví dụ cách tạo đối tượng `Bson`; để truy vấn, truyền `query` vào `orders.find(query)`. Sử dụng method builder giúp code dễ test và ít rủi ro do tự lắp JSON string, nhưng **không thay thế kiểm tra nghiệp vụ và quyền truy cập**.

### 10.3. Tạo client và tài nguyên đúng vòng đời

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

final class OrderQueryBootstrap {
    static void runExample(String uri) {
        // uri lấy từ cấu hình/secret management tin cậy.
        try (MongoClient client = MongoClients.create(uri)) {
            MongoCollection<Document> collection =
                client.getDatabase("commerce")
                    .getCollection("orders");

            OrderQueryAdapter adapter =
                new OrderQueryAdapter(collection);

            var matches = adapter.findWithMatchingLine(
                "shop-vn", "BOOK-02", 3, 20
            );

            matches.forEach(doc ->
                System.out.println(doc.getString("_id")));
        }
    }
}
```

Ví dụ này minh họa một chương trình ngắn. Trong web service chạy lâu, `MongoClient` nên thường được quản lý ở cấp ứng dụng và **tái sử dụng** cho nhiều request thay vì mở/đóng một client cho từng HTTP call. Driver quản lý connection pool và theo dõi topology; tạo client mới quá thường xuyên có thể gây tốn tài nguyên và độ trễ.

Khi test integration, dùng dữ liệu và URI dành riêng cho môi trường thử nghiệm. Không nhúng mật khẩu hoặc chuỗi kết nối chứa secret vào bài code/cấu hình được commit.

### 10.4. Phân biệt truy vấn trả document với truy vấn trả dòng hàng

Khi API thật sự cần **từng dòng hàng khớp**, port Java nên diễn đạt điều đó:

```java
record MatchingOrderLine(
    String orderId,
    String sku,
    int quantity
) {}

interface OrderLineSearch {
    List<MatchingOrderLine> findMatchingLines(
        String authenticatedTenantId,
        String sku,
        int minimumQuantity,
        int limit
    );
}
```

Adapter có thể dùng pipeline `$match` + `$unwind` + `$match` + `$project` với `Aggregates` hoặc `Document`. Không nên giả vờ rằng `findWithMatchingLine()` trả một dòng hàng duy nhất chỉ vì filter dùng `$elemMatch`; nó vẫn trả **document đơn hàng**.

## 11. Multikey index: chỉ mục khi một path dẫn tới mảng

MongoDB sử dụng **multikey index** khi chỉ mục liên quan tới field có giá trị mảng trong document. Index cần giúp hệ thống xác định tài liệu có phần tử phù hợp thay vì phải quét toàn bộ collection.

Ví dụ ứng dụng thường hỏi: “đơn thuộc tenant X có ít nhất một dòng SKU Y”:

```javascript
db.orders.createIndex({
  tenantId: 1,
  "items.sku": 1
});
```

Trường `items.sku` đi qua một mảng embedded documents. MongoDB có thể tạo index entries đại diện cho các giá trị phù hợp của path đó và dùng chỉ mục để lọc. Tuy nhiên, số phần tử trong mảng có thể làm tăng số entry chỉ mục, chi phí ghi, dung lượng lưu trữ và công việc cập nhật.

### 11.1. Chọn thứ tự field theo workload

Ví dụ query:

```javascript
db.orders.find({
  tenantId: "shop-vn",
  "items.sku": "BOOK-02"
});
```

Một index gồm `tenantId` và `items.sku` là ứng viên để thử nghiệm. Nếu ứng dụng cần sort theo `createdAt` giảm dần, có thể đánh giá một index ghép:

```javascript
db.orders.createIndex({
  tenantId: 1,
  "items.sku": 1,
  createdAt: -1,
  _id: -1
});
```

Không mặc định rằng mọi truy vấn có filter trên mảng và sort đều được index phục vụ hoàn toàn. Multikey index có các quy tắc đặc biệt cho sort, giới hạn field mảng và index bounds. Query planner có thể vẫn cần giai đoạn `FETCH` hoặc `SORT`; chỉ `explain` trên dữ liệu đại diện mới cho biết kế hoạch thật.

Cũng không tạo index mới cho mọi câu truy vấn nhỏ lẻ: mỗi index cần được cập nhật khi ghi và chiếm tài nguyên. Hãy ưu tiên workload thường dùng và thiết kế truy vấn thực tế.

### 11.2. Chỉ mục trên nhiều field cùng mảng và `$elemMatch`

Với câu hỏi “SKU là BOOK-02 **và quantity ≥ 3 trên cùng một dòng**”, ứng viên index:

```javascript
db.orders.createIndex({
  tenantId: 1,
  "items.sku": 1,
  "items.quantity": 1
});
```

Hai path `items.sku` và `items.quantity` cùng xuất phát từ **mảng `items`**, nên đây là trường hợp cần hiểu quy tắc compound multikey. Query nên thể hiện chính xác điều kiện đồng phần tử:

```javascript
db.orders.find({
  tenantId: "shop-vn",
  items: {
    $elemMatch: {
      sku: "BOOK-02",
      quantity: { $gte: 3 }
    }
  }
});
```

`$elemMatch` không chỉ là cú pháp đúng nghiệp vụ; trong những điều kiện lập chỉ mục phù hợp, nó còn cho MongoDB cơ sở để **kết hợp (intersect/compound) các ràng buộc index trên những field cùng phần tử mảng**. Nhưng mức tối ưu thực tế phụ thuộc index và query plan; đừng bảo đảm index-only scan chỉ vì có `$elemMatch`.

### 11.3. Giới hạn compound multikey với các mảng song song

MongoDB không cho phép một **compound multikey index** mà một document làm nhiều field được index thành các **mảng độc lập/song song** trong trường hợp vi phạm quy tắc compound multikey. Ví dụ xem xét một index chứa cả:

```javascript
{
  tags: 1,
  "items.sku": 1
}
```

Nếu document có `tags` là mảng và `items` cũng là mảng như dữ liệu mẫu, việc tạo index hoặc thêm document sau đó có thể bị từ chối do **parallel arrays**. Đây không phải vấn đề thêm RAM là giải quyết được; phải xem lại index và mô hình dữ liệu.

Nếu thật sự cần lọc theo cả tags và items, có thể đánh giá index riêng, kế hoạch intersection thực tế, thay đổi mẫu truy vấn hoặc xây read model phục vụ đường đọc nóng. Không thay schema chỉ để “làm vừa index” mà bỏ qua nghĩa nghiệp vụ.

### 11.4. Multikey không làm phép tính tổng trở thành query đơn giản

Index trên `items.quantity` hỗ trợ một số điều kiện tìm **phần tử thỏa quantity**, nhưng không tự lưu tổng số lượng BOOK-02 của cả mảng. Nếu thường xuyên cần tổng theo SKU và tính chính xác khi cập nhật:

- Xem xét aggregation theo document hoặc nhóm.
- Hoặc duy trì trường tổng theo SKU trong document như một read model có ràng buộc cập nhật.
- Hoặc thiết kế collection chi tiết theo mỗi order line và index riêng nếu số phần tử lớn hoặc query cần tra cứu/chỉnh sửa độc lập.

Phải cân nhắc tính nguyên tử của thao tác cập nhật items và tổng, độ phức tạp khi bổ sung/hủy dòng hàng, chi phí reindex và yêu cầu truy vấn theo nhiều tenant.

## 12. `explain()`: đo hiệu năng thay vì suy đoán

Chỉ mục tồn tại không đồng nghĩa database đã dùng nó. Kiểm tra query plan với data set thật hoặc đại diện:

```javascript
db.orders.find({
  tenantId: "shop-vn",
  items: {
    $elemMatch: {
      sku: "BOOK-02",
      quantity: { $gte: 3 }
    }
  }
}).explain("executionStats");
```

Quan sát các trường và stage tùy phiên bản MongoDB:

| Chỉ số/thành phần | Câu hỏi chẩn đoán |
| --- | --- |
| `winningPlan` | Query planner chọn chiến lược nào? |
| `IXSCAN` | Có quét index phù hợp không? |
| `COLLSCAN` | Có phải quét collection không? |
| `FETCH` | Có phải đọc lại document để kiểm tra điều kiện còn lại không? |
| `SORT` | Có phải sort trung gian do index chưa đáp ứng được không? |
| `totalKeysExamined` | Bao nhiêu index key đã được xem xét? |
| `totalDocsExamined` | Bao nhiêu document cần kiểm tra? |
| `nReturned` | Bao nhiêu kết quả thực tế được trả? |
| `executionTimeMillis` | Mốc đo thời gian thực thi của plan trong phép đo này |

Tỷ lệ `totalDocsExamined / nReturned` cao có thể là dấu hiệu query lọc chưa hiệu quả, nhưng không thể kết luận chỉ từ một tỷ lệ: một phép truy vấn rất chọn lọc, dữ liệu cache nóng/lạnh và pipeline phức tạp có thể có đặc tính khác. Với mảng nhiều phần tử, `totalKeysExamined` có thể cao đáng kể so với số document được trả.

### 12.1. Benchmark những điều kiện dữ liệu khó

Dữ liệu thử cần có:

- Một tenant rất lớn và nhiều tenant nhỏ.
- Đơn hàng có 1, 10, 100 và nhiều hơn dòng hàng.
- SKU phổ biến và SKU hiếm.
- Nhiều dòng trong cùng đơn có SKU giống nhau nhưng quantity khác.
- Document thiếu field hoặc có kiểu không nhất quán nếu dữ liệu thực tế cho phép.
- Query với và không có `$elemMatch` để đối chiếu cả **tính đúng** lẫn hiệu năng.
- Query có sort/limit/cursor so với query chỉ filter, và nhiều truy vấn chạy đồng thời.

Đừng chạy `explain` một document rồi suy ra hiệu năng ở 10 triệu đơn. Việc chọn index tốt phải dựa trên workload, độ chọn lọc, latency p95/p99, tỷ lệ ghi/đọc và nguồn lực.

## 13. Phân trang kết quả nested/array queries

Sau khi tìm đúng document, API thường phải phân trang. Không nên tải toàn bộ collection để lọc các đơn rồi `subList()` trong Java.

### 13.1. Sắp xếp xác định và giới hạn kết quả

```javascript
db.orders.find({
  tenantId: "shop-vn",
  items: {
    $elemMatch: { sku: "BOOK-02", quantity: { $gte: 3 } }
  }
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20);
```

`_id` giúp phá hòa khi nhiều đơn có cùng `createdAt` (trong phạm vi sort và kiểu dữ liệu đã thiết kế). Với offset pagination, MongoDB có thể dùng `skip` nhưng offset lớn phải đi qua nhiều phần tử trước đó; hãy đo chi phí trang sâu.

Với keyset pagination, cursor có thể giữ cặp khóa `(lastCreatedAt, lastId)` và áp dụng ranh giới khi sort giảm dần:

```javascript
db.orders.find({
  tenantId: "shop-vn",
  items: {
    $elemMatch: { sku: "BOOK-02", quantity: { $gte: 3 } }
  },
  $or: [
    { createdAt: { $lt: ISODate("2026-11-20T09:00:00Z") } },
    {
      createdAt: ISODate("2026-11-20T09:00:00Z"),
      _id: { $lt: "ORD-1002" }
    }
  ]
}).sort({ createdAt: -1, _id: -1 }).limit(20);
```

Đây là ví dụ dùng string `_id` theo dữ liệu mẫu. Nếu lưu `ObjectId`, phải xây filter bằng đúng kiểu BSON, không thay bằng string. Cursor phải ràng buộc **tenant, bộ lọc items, sort, phiên bản định dạng và thời hạn**, đồng thời có bảo vệ toàn vẹn để người dùng không sửa ranh giới/truy cập dữ liệu khác.

### 13.2. Phân trang document khác phân trang dòng hàng

Một đơn có thể chứa 300 dòng items. Query với `limit(20)` lấy **20 document**, chứ không có nghĩa trả 20 dòng hàng. Sau `$unwind`, một giới hạn 20 sẽ giới hạn **20 phần tử pipeline**; một đơn có thể xuất hiện nhiều lần.

Nếu giao diện muốn phân trang **dòng hàng**, cần thiết kế thứ tự và định danh duy nhất cho mỗi dòng, ví dụ `orderId` + `lineId`; với các array embedded, truy vấn deep pagination trên từng phần tử có thể đòi pipeline nặng. Đó là dấu hiệu cần xem lại mô hình lưu trữ nếu đây là đường đọc chủ đạo.

### 13.3. Dữ liệu thay đổi giữa các trang

Nếu đơn mới được thêm trước ranh giới hoặc trường sort thay đổi, offset có thể lặp/bỏ sót; keyset giảm một số rủi ro nếu khóa bất biến nhưng **không tự tạo snapshot**. Khi có yêu cầu duyệt không trùng/bỏ sót tuyệt đối trong báo cáo, cần thiết kế snapshot hoặc quá trình xuất dữ liệu có checkpoint theo khả năng kho.

## 14. Khi nào nên để mảng nhúng, khi nào tách collection?

Không phải mọi quan hệ one-to-many đều nên nhúng thành mảng không giới hạn trong một document. Mô hình MongoDB có giới hạn kích thước document BSON (thường 16 MiB theo giới hạn sản phẩm) và chi phí thao tác/index tăng theo số lượng phần tử.

| Mô hình | Hợp lý khi | Rủi ro hoặc giới hạn |
| --- | --- | --- |
| Embedded `items` trong `orders` | Số dòng giới hạn, thường đọc cùng đơn, cần atomic update trong document | Document lớn, tăng index entries, khó query dòng hàng độc lập trên tập rất lớn |
| Collection `order_lines` riêng | Số dòng có thể nhiều, truy vấn/search/update từng dòng thường xuyên | Cần quản lý liên kết, truy vấn bổ sung và ranh giới transaction nếu có bất biến đa document |
| Summary fields + mảng chi tiết | Đường đọc cần thống kê nhanh nhưng ít update | Dễ lệch summary khi update thất bại hoặc ngoài luồng |
| Read model/projection phục vụ SKU | Truy vấn theo sản phẩm trên nhiều đơn rất nóng | Đồng bộ/lag/rebuild và nguồn có thẩm quyền phải rõ |

Chọn nhúng hay tách dựa vào **mẫu truy cập và ranh giới bất biến**, không chỉ sở thích “document database thì phải nhúng”. Ví dụ chỉ cần xem các dòng trong một đơn, mảng embedded có thể là lựa chọn tự nhiên. Nhưng khi muốn truy vấn mọi dòng của một SKU trên hàng triệu đơn, index/mô hình đọc riêng có thể phù hợp hơn.

### 14.1. Document atomicity không phải transaction đa document

Một update trong MongoDB trên **một document** có tính nguyên tử trong phạm vi thao tác tương ứng, nhưng hai update trên hai document không tự tạo transaction. Nếu cùng lúc thay đổi `items`, tổng tiền và trạng thái tồn kho ở nơi khác, phải đánh giá transaction hoặc mô hình outbox/consistency phù hợp.

Đối với nested array, việc cập nhật đúng một dòng theo khóa duy nhất giúp tránh ghi đè khi nhiều request sửa cùng đơn. Đừng dựa vào vị trí index `items.0` khi user có thể chèn/xóa và làm dịch vị trí.

## 15. Từ query tới update: sửa đúng phần tử mảng

Bài tập trung truy vấn, nhưng sau khi tìm được phần tử, ứng dụng thường muốn cập nhật nó. Khi đó cần phân biệt điều kiện chọn **document** và phần tử **được sửa**.

### 15.1. Array filters với `$[identifier]`

Ví dụ cập nhật màu cho **mọi dòng** có SKU BOOK-02 trong một đơn:

```javascript
db.orders.updateOne(
  { _id: "ORD-1003", tenantId: "shop-vn" },
  {
    $set: {
      "items.$[line].attributes.color": "blue"
    }
  },
  {
    arrayFilters: [
      { "line.sku": "BOOK-02" }
    ]
  }
);
```

Vì `ORD-1003` có **hai** dòng BOOK-02, câu trên có thể sửa cả hai. Nếu nghiệp vụ muốn một dòng cụ thể, cần có `lineId` duy nhất trong mảng và dùng điều kiện dựa trên ID đó. Một SKU có thể xuất hiện nhiều lần do khuyến mại, lô hàng hoặc split shipment; đừng giả định SKU duy nhất nếu schema không đảm bảo.

### 15.2. Kiểm tra version khi ghi đồng thời

```javascript
db.orders.updateOne(
  { _id: "ORD-1002", tenantId: "shop-vn", version: 7 },
  {
    $set: { "shipping.address.city": "Đà Nẵng" },
    $inc: { version: 1 }
  }
);
```

Kiểm tra `matchedCount`; nếu bằng 0, có thể không tồn tại đơn, sai quyền hoặc đã có update khác. Phải phân loại dựa trên hợp đồng thay vì tự retry với một `version` đoán mới.

Nếu timeout sau khi gửi update, kết quả có thể **chưa biết đã hoàn tất chưa**. Với phép cộng `$inc`, thử lại không kiểm soát có thể tăng version lần nữa. Cần có request ID, điều kiện ghi/idempotency hoặc cách đối soát theo nguồn có thẩm quyền.

### 15.3. Kiểm tra array filter không làm thay đổi ý nghĩa của query

Việc dùng `$elemMatch` trong filter xác định đơn có ít nhất một dòng phù hợp. Nhưng một update path `items.$[]` có thể sửa **mọi** phần tử, còn `items.$[line]` chỉ sửa các phần tử thỏa `arrayFilters`. Hai cơ chế có trách nhiệm khác nhau.

Với thao tác có hiệu ứng nghiệp vụ quan trọng, test cả trường hợp document chứa **nhiều phần tử cùng SKU** để chắc chắn không sửa nhầm toàn bộ mảng.

## 16. An toàn truy vấn, validation và error handling

Các filter như `tenantId`, SKU, city và quantity thường nhận input từ API. Query builder của driver giúp truyền tham số theo kiểu BSON thay vì tự ghép chuỗi nhưng không tự bảo vệ khỏi tất cả lỗi nghiệp vụ.

### 16.1. Không nhận “query object” tùy ý từ client

Ví dụ một endpoint cho phép client tự gửi bất kỳ JSON filter rồi chuyển thẳng vào `collection.find(...)` có thể mở đường truy vấn trái tenant, quét dữ liệu lớn hoặc dùng operator không mong muốn. Nên:

1. Định nghĩa DTO input cụ thể: `city`, `sku`, `minQuantity`, `pageSize`.
2. Validate độ dài, kiểu, giá trị hợp lệ, giới hạn `pageSize` và số phần tử trong filter.
3. Xây query bằng `Filters` với **field names cố định/được whitelist**.
4. Thêm bộ lọc tenant từ identity context ở phía server.
5. Đặt max time/deadline theo chính sách, giám sát query chậm.
6. Không sử dụng `$where` hoặc diễn giải code do người dùng cung cấp.
7. Kiểm tra projection tránh vô tình trả PII hoặc fields nội bộ.

Nếu cung cấp sort động, whitelist các field được phép sort, không lấy trực tiếp một path tùy ý từ request rồi dùng nó để truy cập mọi trường trong document.

### 16.2. Regex, collation và so khớp chuỗi

Query equality theo chuỗi phụ thuộc quy tắc so sánh/collation. Nếu nghiệp vụ đòi không phân biệt hoa thường hoặc ngôn ngữ, phải đánh giá **collation** và chỉ mục được xây phù hợp. Dùng regex cho mọi tìm kiếm city/SKU có thể gây quét dữ liệu không cần thiết và tạo khác biệt về ngữ nghĩa.

Với dữ liệu nhập từ người dùng, không tự đưa chuỗi thành **regex pattern** mà không xử lý ký tự đặc biệt và giới hạn chi phí. Nếu yêu cầu tìm kiếm toàn văn, đó là một bài toán khác, cần index/search phù hợp thay vì dùng regex tùy tiện trên array lớn.

### 16.3. Truy vấn trả rỗng khác với lỗi

Không chuyển mọi MongoDB exception thành danh sách rỗng:

```java
// Không nên:
try {
    return orders.find(filter).into(new ArrayList<>());
} catch (Exception error) {
    return List.of(); // Che timeout, auth, network và schema lỗi.
}
```

Một danh sách rỗng hợp lệ nghĩa là **truy vấn thành công nhưng không có document match**. Nếu lỗi server selection, timeout, thiếu quyền, giải mã BSON thất bại hoặc bị hủy, adapter phải phân loại và báo lên application layer theo chính sách. Không được coi `network timeout` là “không có đơn”.

Với thao tác đọc có thể retry, vẫn phải có deadline và số lần thử giới hạn; khi primary chuyển vai trò, retry không có kiểm soát có thể tạo thêm tải. Với thao tác sửa mảng, timeout có thể dẫn tới kết quả ghi chưa xác định như phần trước.

## 17. Bộ kiểm thử truy vấn trường lồng nhau và mảng

Để phát hiện lỗi nghĩa của query, đừng chỉ thử “truy vấn có kết quả”. Phải tạo dữ liệu phản ví dụ khiến điều kiện dot notation **trông có vẻ đúng** nhưng trả sai.

### 17.1. Ma trận kết quả dự kiến trên dữ liệu mẫu

| ID | Truy vấn | Kết quả dự kiến | Vì sao? |
| --- | --- | --- | --- |
| Q1 | Tenant `shop-vn`, city `Hồ Chí Minh` | `ORD-1001`, `ORD-1003` | Đường dẫn nested field |
| Q2 | `"items.sku": "BOOK-02"` trên toàn collection | Cả bốn đơn | Mỗi đơn có ít nhất một BOOK-02 |
| Q3 | Tenant `shop-vn`, dot SKU BOOK-02 + quantity ≥3 độc lập | `ORD-1001`, `ORD-1002` | `ORD-1001` match từ hai dòng khác nhau |
| Q4 | Tenant `shop-vn`, một `$elemMatch` SKU BOOK-02 + quantity ≥3 | Chỉ `ORD-1002` | Cùng một phần tử |
| Q5 | Tenant `shop-vn`, `tags: "express"` | `ORD-1001` | Membership trong mảng tag |
| Q6 | `tags: { $all: ["express", "gift"] }` | `ORD-1001` | Cả hai tag |
| Q7 | Tenant `shop-vn`, `$size: 2` trên `items` | `ORD-1001`, `ORD-1003` | Đúng hai dòng hàng |
| Q8 | Tổng BOOK-02 theo đơn ≥3 | `ORD-1002`, `ORD-1003` | `ORD-1003` có 2 + 2 |
| Q9 | `$elemMatch` BOOK-02 quantity≥2 + `$filter` tương ứng | `ORD-1002` một dòng, `ORD-1003` hai dòng | Phân biệt lọc đơn và lọc phần tử |
| Q10 | Tenant khác và cùng SKU `BOOK-02` | Không được xuất hiện ở truy vấn tenant `shop-vn` | Quyền/truy vấn scope |
| Q11 | Thành phố không có field district | Filter city vẫn match nếu điều kiện không cần district | Không dùng embedded equality quá chặt |
| Q12 | Mảng rỗng, thiếu mảng, mảng có `null` | Kết quả đúng theo type/schema | Không đồng nhất ba trường hợp |

**Điểm kiểm thử cốt lõi:** Q3 và Q4 phải có kết quả **khác nhau**. Nếu cả hai chỉ trả `ORD-1002`, dữ liệu test có thể chưa tạo được trường hợp hai điều kiện thuộc hai phần tử khác nhau; test chưa đủ để phát hiện bug.

### 17.2. Kiểm thử Java adapter với collection thật

Có thể dùng môi trường MongoDB thử nghiệm để chèn các document mẫu và gọi `OrderQueryAdapter`. Ở mức integration test, kiểm tra:

1. Mã SKU, quantity và city được bind bằng đúng kiểu.
2. Kết quả của `findWithMatchingLine("shop-vn", "BOOK-02", 3, 20)` chỉ chứa `ORD-1002`.
3. Khi thêm document có hai dòng BOOK-02 nhưng quantity khác nhau, `$elemMatch` vẫn chọn đúng.
4. Khi chiếu `items.sku` và `items.quantity`, có thể còn phần tử không thỏa filter — đó là hành vi được phép của projection, không phải lỗi adapter.
5. Thử `$filter` trả toàn bộ phần tử match; `$elemMatch` projection chỉ trả phần tử match đầu.
6. Thử document thiếu `items`, `items=[]`, `items=null`, `quantity` kiểu chuỗi để kiểm tra validation và phản ứng query.
7. Kiểm tra tenant isolation và giới hạn page size; không cho người dùng thay tenant từ cursor.
8. So sánh `explain` khi có/không index ở quy mô đại diện, không dùng thời gian một request duy nhất để kết luận.

### 17.3. Property-based và test trường hợp biên

Một chiến lược kiểm thử mạnh là sinh những mảng items nhỏ ngẫu nhiên rồi so sánh kết quả truy vấn với **oracle thuần Java**:

```java
import java.util.List;

record OrderLine(String sku, int quantity) {}

final class OrderQueryOracle {
    static boolean containsQualifiedLine(
        List<OrderLine> lines, String sku, int minQuantity
    ) {
        return lines.stream().anyMatch(line ->
            sku.equals(line.sku())
                && line.quantity() >= minQuantity
        );
    }
}
```

Ý nghĩa `anyMatch(line -> A && B)` tương ứng với yêu cầu một `$elemMatch` trên cùng phần tử. Nếu implementation Java vô tình dùng `anyMatch(A) && anyMatch(B)`, nó tạo đúng lỗi dot notation độc lập.

Có thể sinh dữ liệu có hai dòng thỏa riêng từng điều kiện nhưng không dòng nào thỏa cả hai. Ngoài ra, nếu schema cho phép có trường sai kiểu, test cần mô tả policy đọc/loại/trả lỗi; oracle trên record Java typed không mô phỏng đầy đủ BSON mixed-type.

## 18. Bài thực hành: thiết kế API tìm đơn theo điều kiện dòng hàng

Một dịch vụ Java quản lý đơn thương mại điện tử sử dụng MongoDB `orders`. API cần tìm những đơn của tenant đang đăng nhập có:

- `shipping.address.city` thuộc một danh sách thành phố được cho phép.
- Có **một dòng hàng** mang SKU `BOOK-02` với quantity từ 3 trở lên.
- Có cả hai tag `express` và `gift` khi người dùng bật tùy chọn “đơn quà giao nhanh”.
- Kết quả sort theo `createdAt` giảm dần, ID để phân xử, trả tối đa 20 đơn.
- Màn hình chi tiết có thể chỉ cần **những dòng items đạt điều kiện** thay vì toàn bộ mảng.

Hãy thực hiện:

1. Viết MongoDB Shell query dùng dot notation cho city và **một** `$elemMatch` cho SKU/quantity.
2. Chứng minh vì sao hai điều kiện `"items.sku"` và `"items.quantity"` độc lập là sai bằng document phản ví dụ.
3. Thêm điều kiện `$all` cho tags, giải thích khác biệt với `$in`.
4. Viết Java method dùng `Filters.and`, `Filters.in`, `Filters.elemMatch` và giới hạn size/tenant.
5. Chọn `find` projection, `$elemMatch` projection hoặc `$filter` tùy response; giải thích vì sao mỗi cách trả số dòng items khác nhau.
6. Đề xuất hai ứng viên multikey index, nêu ràng buộc compound index với các array paths và đo bằng `explain("executionStats")`.
7. Thiết kế 8 test case bao gồm cùng SKU nhiều dòng, quantity khác SKU, không có field, mảng rỗng, kiểu sai, tenant khác và pagination.
8. Nếu số dòng có thể lên hàng chục nghìn mỗi đơn hoặc UI thường query từng SKU qua nhiều đơn, đánh giá ranh giới embedded document so với collection `order_lines` riêng.
9. Cho biết khi MongoDB timeout lúc đọc và lúc cập nhật một phần tử, API cần phân loại kết quả như thế nào.

**Tiêu chí đánh giá:** phương án đúng phải chỉ rõ đơn vị dữ liệu được lọc (document hay dòng hàng), điều kiện cùng phần tử, kiểu BSON, index thực tế, quyền tenant và hành vi khi dữ liệu thay đổi.

## 19. Checklist trước khi triển khai nested/array queries

1. **Schema rõ ràng:** field là scalar, embedded document hay mảng? Có thể thiếu/null/mixed type không?
2. **Đúng semantics:** điều kiện trên các phần tử bất kỳ hay **cùng một phần tử**?
3. **Có `$elemMatch` khi cần:** gom các điều kiện phải đúng đồng thời trên một item vào cùng operator.
4. **Không nhầm lọc document với lọc array trong response:** `find`, projection và aggregation thực hiện các công việc khác nhau.
5. **Chọn toán tử đúng:** membership, `$in`, `$all`, `$size`, `$exists`, `$filter`, `$unwind` và `$group`.
6. **Áp dụng scope:** tenant/user quyền truy cập luôn được thêm từ ngữ cảnh xác thực.
7. **Giữ đúng kiểu BSON:** Date, ID, số lượng và nested field được tạo/đọc nhất quán.
8. **Index dựa trên query:** multikey index có chi phí ghi và giới hạn parallel arrays.
9. **Đã kiểm tra `explain`:** không chỉ tạo index mà không xem plan.
10. **Giới hạn payload:** limit, projection, timeout, chiều sâu/page size và mảng document không phình vô hạn.
11. **Không che lỗi:** query trả rỗng khác timeout, authentication error hoặc driver failure.
12. **Kiểm thử phản ví dụ:** dữ liệu có điều kiện A/B trên hai phần tử khác nhau, duplicate SKU và nhiều document cùng tenant.
13. **Thao tác ghi độc lập:** array filters, ID dòng hàng và optimistic concurrency khi sửa nested data.
14. **Đã cân nhắc mô hình dữ liệu:** embedded array phù hợp với nhu cầu đọc cùng document; không cố nhét tập quan hệ tăng vô hạn vào một document.

**Kết luận:** trường lồng nhau của MongoDB được truy vấn bằng **dot notation**, nhưng khi đường dẫn đi qua **mảng document**, các điều kiện độc lập có thể được thỏa bởi **các phần tử khác nhau**. Hãy dùng `$elemMatch` cho yêu cầu “cùng một phần tử”, dùng projection/aggregation khi cần thay đổi hình dạng mảng trả về, và kiểm chứng multikey index cùng query plan trên dữ liệu đại diện. Với ứng dụng Java, tính đúng nghĩa của filter luôn quan trọng hơn việc truy vấn chạy nhanh nhưng trả sai đơn hàng.
