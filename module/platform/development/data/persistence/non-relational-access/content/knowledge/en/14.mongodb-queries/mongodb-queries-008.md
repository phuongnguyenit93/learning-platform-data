# Phép nối $lookup và đánh đổi so với tài liệu đã nhúng

Một API Java cần trả danh sách đơn hàng kèm tên khách hàng. MongoDB cho phép lưu tên khách hàng ngay trong document đơn hàng (**embedding**) hoặc chỉ lưu tham chiếu rồi dùng aggregation stage `$lookup` để lấy thông tin từ collection `customers` (**referencing + join**). Phương án thứ nhất có thể đọc nhanh hơn và giữ một snapshot tại thời điểm đặt hàng nhưng cần xử lý dữ liệu lặp; phương án thứ hai giảm trùng lặp dữ liệu gốc và tiện cập nhật hồ sơ khách hàng, song có thêm chi phí join, chỉ mục và quản lý tính nhất quán.

Bài học thuộc chương **Truy vấn MongoDB** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module khảo sát cách ứng dụng Java truy cập NoSQL dạng document, key–value, wide-column và graph, đồng thời đánh giá đọc/ghi, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Nội dung này tập trung sâu vào **MongoDB `$lookup` so với tài liệu đã nhúng**; Redis, Cassandra và Neo4j chỉ đóng vai trò bối cảnh kiến trúc nếu ứng dụng cần những mô hình truy cập khác, không được xem là nơi MongoDB tự động “join xuyên hệ”.

Sau bài học, người học có thể:

- Giải thích `$lookup` là phép nối kiểu **left outer join** trong aggregation pipeline, trả về **mảng kết quả**, và biết khi nào cần `$unwind`.
- Viết `$lookup` theo equality và theo pipeline có `let`, `$expr`, bộ lọc tenant, sort và limit.
- Phân tích **độ lớn dữ liệu, cardinality, tần suất cập nhật, vòng đời dữ liệu, chỉ mục, phân trang và tính nhất quán** để chọn embedding, referencing hoặc mô hình lai.
- Viết MongoDB Java Driver query với `Aggregates.lookup` và `Document`/`Bson`, đồng thời kiểm tra `explain` và lỗi dữ liệu.
- Thiết kế bài thử đo hiệu năng, phát hiện bản ghi mồ côi, chống lộ dữ liệu đa tenant và đánh giá hành vi khi cập nhật đồng thời.

## 1. Bài toán: cùng một nghiệp vụ có nhiều cách biểu diễn

Giả sử hệ thống bán hàng có đơn hàng, khách hàng và các dòng hàng. Tối thiểu có ba cách tổ chức:

### 1.1. Nhúng snapshot khách hàng ngay trong đơn

```json
{
  "_id": "T-1:O-101",
  "tenantId": "T-1",
  "status": "PAID",
  "totalMinor": 430000,
  "currency": "VND",
  "customer": {
    "customerId": "C-9",
    "displayName": "Minh",
    "tierAtPurchase": "GOLD"
  },
  "createdAt": {"$date": "2026-11-20T08:30:00Z"}
}
```

Một lần đọc document `orders` đã có đủ thông tin để hiển thị hóa đơn. Tên, hạng thành viên tại thời điểm mua có thể là **dữ liệu lịch sử có chủ đích**: khi khách đổi tên hoặc hạng, hóa đơn không nhất thiết phải thay đổi.

Tuy nhiên, nếu yêu cầu là “luôn hiển thị tên hiện tại của khách hàng”, nhúng bản copy khiến ứng dụng phải cập nhật nhiều đơn hàng, hoặc chấp nhận dữ liệu cũ. Đó là quyết định nghiệp vụ, không chỉ quyết định tối ưu query.

### 1.2. Lưu tham chiếu rồi nối khi đọc

Collection `orders`:

```json
{
  "_id": "T-1:O-101",
  "tenantId": "T-1",
  "customerRef": "T-1:C-9",
  "status": "PAID",
  "totalMinor": 430000,
  "currency": "VND",
  "createdAt": {"$date": "2026-11-20T08:30:00Z"}
}
```

Collection `customers`:

```json
{
  "_id": "T-1:C-9",
  "tenantId": "T-1",
  "customerId": "C-9",
  "displayName": "Minh",
  "currentTier": "PLATINUM",
  "deletedAt": null
}
```

Lúc đọc đơn, aggregation có thể kết hợp `orders.customerRef` với `customers._id`. Trong ví dụ, khóa tham chiếu là `tenantId:customerId` được **server tạo từ ngữ cảnh đã xác thực**, để tránh nhầm khách hàng cùng ID ở các tenant khác nhau. Không được dựa vào việc client tự khai `tenantId` rồi tin một khóa ghép bất kỳ.

### 1.3. Mô hình lai: snapshot + tham chiếu

```json
{
  "_id": "T-1:O-101",
  "tenantId": "T-1",
  "customerRef": "T-1:C-9",
  "customerSnapshot": {
    "displayNameAtPurchase": "Minh",
    "tierAtPurchase": "GOLD"
  },
  "status": "PAID",
  "totalMinor": 430000,
  "currency": "VND"
}
```

Mô hình lai thường thích hợp khi **hóa đơn cần snapshot bất biến**, nhưng chức năng hỗ trợ khách hàng muốn hiện thông tin liên hệ mới nhất. API hóa đơn đọc snapshot; API quản trị có thể nối sang `customers` khi thực sự cần. Dữ liệu sao chép phải được xác định **là snapshot lịch sử hay cache dẫn xuất**, tránh người lập trình sau này cập nhật “nhất quán” nhầm làm mất ý nghĩa lịch sử.

## 2. $lookup hoạt động như thế nào?

`$lookup` là một stage của **aggregation pipeline** để nối document từ một collection nguồn với document ở một collection khác trong **cùng database MongoDB** theo các cú pháp được hỗ trợ. Một dạng thông dụng:

```javascript
{
  $lookup: {
    from: "customers",
    localField: "customerRef",
    foreignField: "_id",
    as: "customer"
  }
}
```

Ý nghĩa:

- Với **mỗi document** đang đi qua pipeline, lấy giá trị trường `customerRef`.
- Tìm document của `customers` có `_id` khớp theo quy tắc equality của MongoDB.
- Gắn mảng kết quả vào trường `customer` của document đầu ra; nếu không tìm thấy thì mảng rỗng.
- Document bên trái vẫn được giữ lại: đây là **left outer join**, không phải inner join mặc định.
- Nếu trường `customer` đã tồn tại trên document nguồn, `as: "customer"` sẽ **ghi đè** trường đó trong kết quả aggregation. Chọn tên output không làm mất trường cần thiết.

Ví dụ đầy đủ:

```javascript
db.orders.aggregate([
  {
    $match: { tenantId: "T-1", status: "PAID" }
  },
  {
    $lookup: {
      from: "customers",
      localField: "customerRef",
      foreignField: "_id",
      as: "customer"
    }
  },
  {
    $project: {
      _id: 1,
      status: 1,
      totalMinor: 1,
      currency: 1,
      "customer.displayName": 1,
      "customer.currentTier": 1
    }
  }
]);
```

Kết quả điển hình:

```json
{
  "_id": "T-1:O-101",
  "status": "PAID",
  "totalMinor": 430000,
  "currency": "VND",
  "customer": [
    {
      "displayName": "Minh",
      "currentTier": "PLATINUM"
    }
  ]
}
```

`$lookup` **không phải khóa ngoại**. MongoDB không tự ngăn một đơn lưu `customerRef` đến khách hàng không tồn tại; không tự cascade delete/soft delete; không tự bảo đảm dữ liệu hai collection cập nhật cùng transaction. Các bất biến tham chiếu phải được application, chỉ mục duy nhất và/hoặc transaction thích hợp quản lý.

### 2.1. Không match, null và missing field

Với equality `$lookup`, MongoDB có những quy tắc đặc biệt cho field **thiếu** và giá trị `null`. Một trường local bị thiếu có thể được coi như `null` khi so khớp, và foreign field bị thiếu có thể cũng tham gia so khớp theo quy tắc đó. Vì thế, nếu dữ liệu có null/missing, không nên mặc định rằng “không có customerRef” luôn dẫn đến mảng rỗng.

Có thể áp dụng validation để `customerRef` luôn là chuỗi hợp lệ hoặc lọc riêng document chưa có tham chiếu:

```javascript
db.orders.aggregate([
  { $match: {
      tenantId: "T-1",
      customerRef: { $type: "string" }
  }},
  { $lookup: {
      from: "customers",
      localField: "customerRef",
      foreignField: "_id",
      as: "customer"
  }}
]);
```

Nhưng lọc như vậy cũng **loại những đơn không có customerRef**, nên chỉ áp dụng nếu phù hợp hợp đồng API. Nếu cần giữ lại đơn guest checkout không có khách hàng, có thể sử dụng nhánh logic khác hoặc thiết kế schema cho trường guest rõ ràng. Test riêng null, missing và kiểu dữ liệu không khớp.

### 2.2. Một local field có thể nối tới nhiều document

Equality lookup không cam kết `1:1` trừ khi foreign key có ràng buộc duy nhất, ví dụ `_id`. Nếu nối theo `customerId` mà collection `customers` có nhiều bản ghi trùng, mảng `customer` sẽ có nhiều phần tử. Trong mô hình nhiều tenant, nếu foreign key chỉ là `"C-9"` mà không kèm tenant, rất dễ nối nhầm dữ liệu tenant khác.

Số kết quả trả về của stage lookup có thể làm một document trung gian phình to. Nếu một đơn liên kết hàng chục nghìn bản ghi, cần cân nhắc query riêng, giới hạn fan-out hoặc thay đổi mô hình.

## 3. $unwind: từ mảng kết quả nối thành các dòng

`$lookup` luôn tạo một **mảng**, ngay cả khi khách hàng là quan hệ một-một. `$unwind` có thể biến mỗi phần tử của mảng thành một document pipeline, hữu ích cho DTO phẳng, group/sort hoặc filter sau join.

```javascript
db.orders.aggregate([
  { $match: { tenantId: "T-1" } },
  { $lookup: {
      from: "customers",
      localField: "customerRef",
      foreignField: "_id",
      as: "customer"
  }},
  { $unwind: {
      path: "$customer",
      preserveNullAndEmptyArrays: true
  }},
  { $project: {
      _id: 1,
      status: 1,
      customerName: "$customer.displayName"
  }}
]);
```

- `preserveNullAndEmptyArrays: true` giữ đơn **không tìm được customer**, phù hợp khi muốn phát hiện orphan hoặc vẫn hiển thị đơn guest.
- Nếu bỏ tùy chọn đó hoặc đặt `false`, những đơn có mảng kết quả rỗng có thể biến mất khỏi pipeline, khiến phép nối **hành xử gần với inner join**.
- Nếu `customer` chứa nhiều document, `$unwind` tạo nhiều document đầu ra cho **cùng một đơn**. Đây là nguồn lỗi đếm sai và phân trang sai.

Ví dụ, nếu một đơn nối ba shipment, `count(*)` sau `$unwind` sẽ đếm ba dòng pipeline, **không phải ba đơn hàng**. Khi cần đếm đơn duy nhất, đếm trước unwind hoặc `$group` theo khóa đơn/`$addToSet` tùy tình huống.

### Anti-join: tìm đơn có tham chiếu không hợp lệ

```javascript
db.orders.aggregate([
  { $match: {
      tenantId: "T-1",
      customerRef: { $type: "string" }
  }},
  { $lookup: {
      from: "customers",
      localField: "customerRef",
      foreignField: "_id",
      as: "matchedCustomers"
  }},
  { $match: { matchedCustomers: { $eq: [] } } },
  { $project: {
      _id: 1,
      customerRef: 1
  }}
]);
```

Truy vấn này là một ví dụ kiểm tra **orphan references**. Với dữ liệu lớn, nên chạy ở job kiểm tra có giới hạn/tối ưu index và theo dõi biến động trong lúc đối soát; không mặc định chạy toàn collection trong đường request trực tuyến.

## 4. Pipeline $lookup: nối có điều kiện theo tenant và thuộc tính

Dạng equality đơn giản phù hợp khi khóa ngoại đã được mã hóa đầy đủ và duy nhất. Khi cần nối nhiều điều kiện hoặc chỉ lấy một tập con, dùng `let` kết hợp pipeline của collection được nối.

Ví dụ muốn lấy khách còn hoạt động, kiểm tra **cùng tenant**, đồng thời chỉ trả các field cần thiết:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "T-1", status: "PAID" } },
  {
    $lookup: {
      from: "customers",
      let: {
        customerKey: "$customerRef",
        sourceTenant: "$tenantId"
      },
      pipeline: [
        {
          $match: {
            $expr: {
              $and: [
                { $eq: ["$_id", "$$customerKey"] },
                { $eq: ["$tenantId", "$$sourceTenant"] }
              ]
            },
            deletedAt: null
          }
        },
        {
          $project: {
            _id: 1,
            displayName: 1,
            currentTier: 1
          }
        }
      ],
      as: "activeCustomer"
    }
  }
]);
```

Trong `let`, `$customerRef` và `$tenantId` được lấy từ **document nguồn đang xử lý**. Bên trong foreign pipeline, biến được tham chiếu bằng `$$customerKey` và `$$sourceTenant`. `$expr` cho phép so sánh field của foreign document với biến được truyền từ source document.

**Lưu ý quyền:** điều kiện tenant trong `$lookup` là một phần bảo vệ **trên dữ liệu đã cho phép truy cập**, không thay thế authentication/authorization ở application. Phải xác nhận caller được đọc đơn của tenant đó và những trường nhạy cảm nào trong `customers` được phép công bố. Tránh trường hợp local document lưu `customerRef` do client tự nhập trỏ sang tenant khác; kiểm tra cả lúc ghi và lúc nối.

### 4.1. Điều kiện nào tận dụng index?

Có thể tạo index trên foreign collection:

```javascript
db.customers.createIndex(
  { tenantId: 1, customerId: 1 },
  { unique: true }
);

db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: -1 }
);
```

Nếu nối bằng `_id`, MongoDB thường đã có index đặc biệt trên `_id`. Composite index `(tenantId, customerId)` trong ví dụ phù hợp những truy vấn thực sự dùng **hai field này**, không nên nghĩ nó tự động cải thiện equality lookup đang so `_id`. Cần kiểm tra query shape bằng `explain`.

Trong `$lookup` pipeline, một số so sánh `$expr` giữa **field** và một **hằng số được xác định cho từng lần lookup** có thể tận dụng index của foreign collection, với các giới hạn quan trọng về operand trống/missing, loại biểu thức, multikey và phiên bản MongoDB. So sánh giữa **hai field động** không có cùng khả năng sử dụng index. Vì thế, không đoán chắc một pipeline phức tạp sẽ đi qua index chỉ vì đã tạo index.

Đối với dữ liệu nhiều tenant, một pattern ổn định hơn có thể là tạo khóa định danh ghép được server xác thực như `tenantId:customerId` và lookup đơn giản theo `_id`, rồi vẫn kiểm tra tenant trong application/query theo yêu cầu bảo mật. Đây là một **trade-off về schema**, không phải thủ thuật xóa bỏ nhu cầu phân quyền.

### 4.2. Có thể dùng pipeline để lấy số mục gần nhất

Giả sử có collection `order_items`:

```json
{
  "_id": "I-9001",
  "tenantId": "T-1",
  "orderRef": "T-1:O-101",
  "sku": "SKU-A",
  "quantity": 2,
  "createdAt": {"$date": "2026-11-20T08:31:00Z"}
}
```

Trên trang danh sách đơn, chỉ hiển thị tối đa ba dòng hàng gần nhất:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "T-1" } },
  { $sort: { createdAt: -1, _id: -1 } },
  { $limit: 20 },
  {
    $lookup: {
      from: "order_items",
      let: { orderKey: "$_id", tenant: "$tenantId" },
      pipeline: [
        { $match: { $expr: {
            $and: [
              { $eq: ["$orderRef", "$$orderKey"] },
              { $eq: ["$tenantId", "$$tenant"] }
            ]
        }}},
        { $sort: { createdAt: -1, _id: -1 } },
        { $limit: 3 },
        { $project: { sku: 1, quantity: 1, createdAt: 1 } }
      ],
      as: "recentItems"
    }
  }
]);
```

`$limit: 20` bên ngoài chọn **20 đơn** trước khi join. `$limit: 3` bên trong lookup giới hạn **tối đa ba item cho mỗi đơn**. Cách này thường hợp lý hơn nối mọi item rồi cắt bớt trong application, **nếu** đường đọc thực sự chỉ cần ba item.

Để kiểm tra hiệu năng, thử index foreign:

```javascript
db.order_items.createIndex(
  { tenantId: 1, orderRef: 1, createdAt: -1, _id: -1 }
);
```

Cần xác nhận query planner có dùng được index này với `$expr`/sort tương ứng; có thể cân nhắc schema/nối theo khóa đơn giản để cải thiện. Index không bảo đảm tự động loại bỏ chi phí join hoặc tránh mọi in-memory sort.

## 5. Embedding và referencing khác nhau trên những trục nào?

| Tiêu chí | Nhúng document/subdocument | Lưu tham chiếu + `$lookup` |
| --- | --- | --- |
| **Đọc một aggregate** | Thường một lần đọc lấy đủ dữ liệu đã nhúng | Phải kết hợp nhiều collection khi cần dữ liệu liên quan |
| **Độ mới của trường phụ thuộc** | Bản copy có thể cũ; cũng có thể là snapshot lịch sử mong muốn | Có thể lấy thông tin hiện hành từ collection gốc tại thời điểm đọc |
| **Tính nguyên tử** | Thay đổi trong **một document** có tính nguyên tử phù hợp với MongoDB | Thay đổi nhiều document có thể cần transaction hoặc eventual consistency |
| **Cập nhật một thực thể dùng chung** | Cần cập nhật nhiều bản sao, có chi phí fan-out | Sửa một document khách hàng; đơn tham chiếu không cần sửa |
| **Dung lượng** | Dữ liệu lặp trên nhiều document | Ít copy dữ liệu, nhưng phát sinh khóa tham chiếu/index |
| **Kích thước document** | Mảng nhúng lớn có nguy cơ vượt giới hạn BSON document | Các document nhỏ hơn, nhưng kết quả join có thể vẫn rất lớn |
| **Đọc phân trang/lọc liên quan** | Dữ liệu cục bộ dễ trả theo aggregate; lọc theo embedded array cần chú ý chỉ mục/multikey | Có thêm độ phức tạp join và sort/filter sau join |
| **Ràng buộc tham chiếu** | Quan hệ nội bộ một document dễ giữ nhất quán hơn | Cần quản lý orphan, cascade/soft delete và key duy nhất |
| **Đánh đổi hệ thống** | Tăng khối lượng ghi/cập nhật nhiều bản sao | Tăng độ phức tạp/trễ trên đường đọc có join |
| **Thay đổi schema** | Migration có thể cần cập nhật nhiều bản copy | Migration ở collection nguồn độc lập hơn, nhưng DTO/join contract có thể đổi |

**Không có quy tắc “nhúng luôn nhanh” hoặc “join luôn chậm”**. Một embedding lớn khiến document bị viết lại thường xuyên hoặc mảng tăng không giới hạn có thể đắt hơn tham chiếu. Ngược lại, một `$lookup` 1:1 theo `_id` trên tập 20 đơn với index tốt có thể hoàn toàn đáp ứng SLO. Quyết định phải dựa trên **workload và dữ liệu thật**.

### 5.1. Giới hạn kích thước document

MongoDB có giới hạn kích thước BSON document thông thường **16 MiB**. Embedding các sự kiện hoặc item tăng không giới hạn có thể khiến document nguồn chạm giới hạn. `$lookup` cũng có thể tạo một **document kết quả** chứa mảng join lớn đến mức vượt giới hạn áp dụng cho kết quả/giữa các stage; không dùng referencing rồi tự động nối hết hàng triệu document vào một mảng để né giới hạn.

Giải pháp thường gặp:

- Nhúng tập **nhỏ, có giới hạn**, thường được đọc cùng document.
- Lưu **collection riêng** cho phần tăng không giới hạn; truy vấn phân trang theo khóa liên kết.
- Giữ **summary/bounded preview** trong document chính, dữ liệu đầy đủ ở collection khác.
- Tránh lưu mọi revision, event và activity log vào một mảng nhúng duy nhất.

### 5.2. One-to-one, one-to-few, one-to-many

- **1:1** (địa chỉ cấu hình của một đơn tại thời điểm mua): embedding thường đơn giản nếu dữ liệu là một phần aggregate và cùng vòng đời.
- **1:vài phần tử có giới hạn** (ba ảnh thu nhỏ của sản phẩm): có thể nhúng nếu đọc cùng thường xuyên và cập nhật ít.
- **1:nhiều hoặc không giới hạn** (lịch sử đăng nhập, hàng triệu bình luận): thường nên tách collection và phân trang.
- **N:N** (sản phẩm thuộc nhiều chiến dịch, người dùng có nhiều role): referencing thường giúp tránh lặp không kiểm soát, nhưng vẫn phải thiết kế index/truy vấn cho các chiều cần đọc.

Không dùng số lượng phần tử hiện tại của dữ liệu demo làm tiêu chuẩn. Cần ước lượng tăng trưởng, giới hạn nghiệp vụ, số lần cập nhật/ngày, tỉ lệ read/write và kích thước BSON khi dữ liệu tăng.

## 6. Quyết định theo vòng đời và tính nhất quán của dữ liệu

Một câu hỏi quan trọng là **dữ liệu đang biểu diễn sự thật ở thời điểm nào**.

### 6.1. Snapshot lịch sử khác dữ liệu hồ sơ hiện tại

Với hóa đơn, `customerSnapshot.displayNameAtPurchase` và `unitPriceMinorAtPurchase` nên phản ánh thông tin lúc giao dịch. Nếu nối với hồ sơ khách và bảng giá hiện tại, hóa đơn cũ có thể “đổi nội dung” ngoài ý muốn khi khách sửa tên hoặc sản phẩm đổi giá.

Ngược lại, API “khách hàng hiện có bao nhiêu đơn” hoặc màn hình chăm sóc khách cần dữ liệu mới nhất ở `customers`, nên referencing/lookup là lựa chọn hợp lý. Mô hình lai có thể lưu **snapshot bất biến** và **foreign key chuẩn** trong một đơn.

### 6.2. Không tồn tại foreign key tự động

Nếu một khách hàng bị xóa:

- Các đơn còn giữ `customerRef`, dù không còn customer tương ứng.
- `$lookup` trả mảng rỗng, hoặc nhiều logic phía application có thể diễn giải là guest/anonymous.
- Nếu bị **xóa mềm** (`deletedAt`), simple lookup vẫn trả customer nếu không có filter loại bỏ.
- Việc xóa khách có thể không được phép vì ràng buộc pháp lý/nghiệp vụ, hoặc cần ẩn thông tin cá nhân nhưng vẫn giữ số liệu hóa đơn.

Phải định nghĩa chính sách: **restrict, anonymize, soft delete, detach reference, archive**, hay cascade có kiểm soát. MongoDB không tự quyết định policy nghiệp vụ này thay cho application.

### 6.3. Thay đổi hai collection có cần transaction?

Giả sử tạo đơn đồng thời cập nhật bộ đếm `totalOrders` của khách hàng, hoặc chuyển trạng thái đơn kèm ghi outbox event. Hai write sang hai document/collection khác nhau **không nằm trong một atomic single-document update**. Nếu bất biến yêu cầu tất cả hoặc không cái nào, cân nhắc MongoDB transaction theo khả năng server và chi phí thực tế.

`$lookup` giúp **đọc liên kết**, không tự tạo transaction ghi hay snapshot nhiều collection. Một aggregation không có read concern/transaction phù hợp không được hứa “toàn bộ dữ liệu từ các collection được quan sát tại cùng một thời điểm giao dịch”. Khi cần snapshot nhất quán cho nhiều lần đọc hoặc nhiều collection, xem `readConcern: "snapshot"` và transaction/session theo yêu cầu, với write concern phù hợp khi commit.

Nếu một collection là read model/cache dẫn xuất, có thể chấp nhận eventual consistency: lưu nguồn + outbox trong transaction phù hợp, rồi consumer cập nhật bản chiếu với `eventId`/`version`. Đây là một trade-off khác với join trực tiếp trong cùng database.

## 7. Chỉ mục: tối ưu đường match cả hai phía của phép nối

Trong một aggregation như:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "T-1", status: "PAID" } },
  { $sort: { createdAt: -1, _id: -1 } },
  { $limit: 20 },
  { $lookup: {
      from: "customers",
      localField: "customerRef",
      foreignField: "_id",
      as: "customer"
  }}
]);
```

Có hai nhóm truy cập khác nhau:

1. **Đường source**: tìm 20 đơn đúng tenant, status và thứ tự. Index ví dụ `{tenantId:1,status:1,createdAt:-1,_id:-1}` có thể giúp lọc/sort/limit.
2. **Đường foreign**: tìm customer theo `_id`. Index mặc định trên `_id` thường là đường truy cập có lợi.

Đo index theo **điều kiện lọc thực sự**: nếu source còn `deletedAt:null`, index cho số lượng dữ liệu sống/deleted và distribution cũng cần được đánh giá. Chỉ mục có chi phí bộ nhớ/đĩa và làm chậm ghi, nên không tạo mọi tổ hợp chỉ để thử cho có.

### Thứ tự stage có ý nghĩa

- Nếu chỉ cần 20 **đơn mới nhất** và hiển thị thông tin khách, thường đặt `$match → $sort → $limit` trước `$lookup`.
- Nếu yêu cầu là “20 đơn mới nhất của khách đang GOLD”, **phải xác định GOLD theo khách hiện tại hay snapshot**, và có thể phải lọc sau `$lookup` để đúng tập kết quả. Đẩy `$limit` trước join khi filter phụ thuộc foreign collection sẽ thay đổi nghĩa: có thể trả thiếu đơn đúng điều kiện.
- `$project` giúp giảm kích thước document đầu ra, nhưng query optimizer có thể đã tự tối ưu field dependency; không giả định thêm một stage `$project` đầu pipeline luôn làm nhanh hơn.
- `$unwind` trước `$limit` có thể thay đổi đối tượng phân trang từ “đơn hàng” sang “dòng kết quả đã join”. Cần đặc biệt chú ý khi foreign quan hệ 1:N.

### Index và sorting trên foreign collection

Nếu cần item mới nhất theo từng đơn, index `{tenantId:1,orderRef:1,createdAt:-1,_id:-1}` đáng để thử. Nhưng khi `$lookup` dùng `$expr`, khả năng tận dụng index và sort **có giới hạn**. Nên kiểm tra thực tế với `explain`; có thể dùng equality lookup theo một khóa foreign đơn giản đã chuẩn hóa nếu phù hợp, hoặc thay thiết kế truy vấn.

**Đừng nhầm index source với index foreign:** tạo `{customerRef:1}` trên `orders` không tự giúp MongoDB tìm `customers` nhanh hơn theo `_id`; nó có ích cho truy vấn ngược “tìm tất cả đơn của customer” hoặc những filter source dùng `customerRef`.

## 8. Đo hiệu năng $lookup bằng explain và benchmark

Một truy vấn đúng cú pháp chưa đủ để kết luận phù hợp production. MongoDB cung cấp `explain` để khảo sát kế hoạch truy vấn và thống kê thực thi:

```javascript
db.orders.explain("executionStats").aggregate([
  { $match: { tenantId: "T-1", status: "PAID" } },
  { $sort: { createdAt: -1, _id: -1 } },
  { $limit: 20 },
  { $lookup: {
      from: "customers",
      localField: "customerRef",
      foreignField: "_id",
      as: "customer"
  }}
]);
```

Những thứ cần kiểm tra (field hiển thị và dạng plan có thể khác theo phiên bản/engine):

| Dữ liệu quan sát | Câu hỏi |
| --- | --- |
| `totalDocsExamined`, `totalKeysExamined` hoặc metric tương ứng | Có đang quét quá nhiều so với số đơn cần trả không? |
| Các stage index scan / collection scan | Source và foreign có dùng đường truy cập phù hợp không? |
| Số document đầu vào/đầu ra `$lookup` | Độ lớn fan-out có vượt dự kiến không? |
| Thông số foreign collection/index trong explain nếu được hiển thị | Join có phải tìm đi tìm lại trên tập lớn không? |
| Memory/sort, thời gian thực thi, spill nếu có | Query có nguy cơ tốn RAM/đĩa khi dữ liệu tăng không? |
| Latency P50/P95/P99 đo từ Java | Có đáp ứng SLO dưới tải đồng thời, không chỉ trên shell không? |

Các phiên bản MongoDB có những tối ưu và biểu diễn plan khác nhau, gồm khả năng thực thi `$lookup` bằng **slot-based execution engine** trong các điều kiện phù hợp. Không suy ra mọi `$lookup` luôn chạy theo cùng một thuật toán hoặc mọi pipeline có `let` đều được tối ưu như equality join. Dùng `explain` trên server/version thật và giám sát sau nâng cấp.

### Benchmark phải so cùng nghiệp vụ

So sánh hai phương án:

- **Embedding**: đọc 20 đơn có customer snapshot ngay trong `orders`.
- **Referencing**: đọc 20 đơn rồi lookup current customer từ `customers`.

Nhưng nếu embedded version dùng snapshot ở thời điểm mua và reference version dùng current name, hai truy vấn **không trả cùng dữ liệu nghiệp vụ**. Trước khi so latency, phải chọn cùng semantics (ví dụ luôn hiển thị current customer name, hoặc luôn hiển thị snapshot), sau đó thiết kế hai phương án thực sự trả dữ liệu tương đương.

Phải đo cả **đường ghi**: khi khách sửa tên, embedding cần sửa bao nhiêu đơn? Nếu không cần sửa vì đó là snapshot bất biến, không nên tính công việc cập nhật thừa. Với referencing, đọc có join đắt hơn nhưng cập nhật hồ sơ ở một nơi có thể rẻ hơn.

## 9. Java Driver: equality lookup, unwind, sort và phân trang

MongoDB Java Sync Driver có các builder trong `com.mongodb.client.model.Aggregates` và các kiểu `Bson`. Ví dụ lấy tối đa 20 đơn hoạt động gần nhất của một tenant, kèm thông tin khách nếu còn tồn tại:

```java
import java.util.ArrayList;
import java.util.List;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Aggregates;
import com.mongodb.client.model.UnwindOptions;
import org.bson.Document;
import org.bson.conversions.Bson;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Projections.fields;
import static com.mongodb.client.model.Projections.include;
import static com.mongodb.client.model.Sorts.descending;
import static com.mongodb.client.model.Sorts.orderBy;

public final class MongoOrdersWithCustomers {
    private final MongoCollection<Document> orders;

    public MongoOrdersWithCustomers(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public List<Document> latestWithCustomer(String tenantId) {
        List<Bson> pipeline = List.of(
            Aggregates.match(and(
                eq("tenantId", tenantId),
                eq("deletedAt", null)
            )),
            Aggregates.sort(orderBy(
                descending("createdAt"),
                descending("_id")
            )),
            Aggregates.limit(20),
            Aggregates.lookup(
                "customers", "customerRef", "_id", "joinedCustomer"
            ),
            Aggregates.unwind(
                "$joinedCustomer",
                new UnwindOptions().preserveNullAndEmptyArrays(true)
            ),
            Aggregates.project(fields(include(
                "_id", "tenantId", "customerRef", "status",
                "totalMinor", "currency", "createdAt",
                "joinedCustomer.displayName",
                "joinedCustomer.currentTier"
            )))
        );
        return orders.aggregate(pipeline).into(new ArrayList<>());
    }
}
```

Các lưu ý quan trọng:

- `eq("deletedAt", null)` của MongoDB còn match khi field không tồn tại; cần xác định hợp đồng giữa missing và null.
- `customerRef` được ví dụ coi là khóa duy nhất theo tenant do server cấp. Nếu schema đang dùng `ObjectId` hay khóa khác, truyền đúng **kiểu BSON**; một chuỗi giống ObjectId không tự tương đương ObjectId.
- `$unwind` không nhân dòng khi foreign `_id` duy nhất; nếu đổi field nối sang non-unique, cách phân trang từ “20 đơn” có thể tạo hơn 20 row.
- Method chưa thêm authorization; application phải cung cấp tenant được xác thực. Không nối/trả thông tin khách nhạy cảm chỉ vì client gửi một tenant ID.
- Đây là dữ liệu thô `Document`; production thường ánh xạ sang DTO để kiểm soát null, kiểu số và danh sách trường được công bố.

### 9.1. Java với pipeline lookup dùng let/$expr

Khi không thể dùng equality đơn giản, có thể xây stage bằng `Document` để biểu diễn đúng cú pháp MongoDB. Ví dụ lấy ba item mới nhất cho mỗi đơn, cần giữ tenant và order key:

```java
import java.util.ArrayList;
import java.util.List;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Aggregates;
import org.bson.Document;
import org.bson.conversions.Bson;

import static com.mongodb.client.model.Filters.eq;

public final class MongoRecentItemsQuery {
    private final MongoCollection<Document> orders;

    public MongoRecentItemsQuery(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public List<Document> recentItemsForTenant(String tenantId) {
        Document join = new Document("$lookup",
            new Document("from", "order_items")
                .append("let", new Document("orderKey", "$_id")
                    .append("tenant", "$tenantId"))
                .append("pipeline", List.of(
                    new Document("$match", new Document("$expr",
                        new Document("$and", List.of(
                            new Document("$eq",
                                List.of("$orderRef", "$$orderKey")),
                            new Document("$eq",
                                List.of("$tenantId", "$$tenant"))
                        ))
                    )),
                    new Document("$sort",
                        new Document("createdAt", -1)
                            .append("_id", -1)),
                    new Document("$limit", 3),
                    new Document("$project",
                        new Document("sku", 1)
                            .append("quantity", 1)
                            .append("createdAt", 1))
                ))
                .append("as", "recentItems"));

        List<Bson> pipeline = List.of(
            Aggregates.match(eq("tenantId", tenantId)),
            Aggregates.limit(20),
            join
        );
        return orders.aggregate(pipeline).into(new ArrayList<>());
    }
}
```

Mã này minh họa API `Bson/Document`; `limit(20)` ở source **chưa có `sort` ổn định**, nên **không** dùng nguyên xi cho API “20 đơn mới nhất”. Nếu triển khai endpoint phân trang/thứ tự, thêm `sort(createdAt,-1,_id,-1)` trước `limit` và thử index tương ứng. Điểm được minh họa là **phạm vi của `$limit` trong foreign pipeline** và cách truyền biến `let` vào `$expr`.

Khi dựng query từ input bên ngoài, chỉ đưa giá trị vào vị trí dữ liệu theo API phù hợp, whitelist các trường được phép sort/filter và tránh tùy tiện ghép tên field/operator từ chuỗi client. Quy tắc này đặc biệt quan trọng với pipeline động.

## 10. Phân trang và join 1:N: tránh nhân số dòng

Giả sử một đơn có 200 item. Nếu API chỉ trả 20 đơn, pipeline sau có vấn đề:

```javascript
db.orders.aggregate([
  { $lookup: {
      from: "order_items",
      localField: "_id",
      foreignField: "orderRef",
      as: "items"
  }},
  { $unwind: "$items" },
  { $limit: 20 }
]);
```

`$limit:20` áp dụng cho **các dòng đã unwind**, không phải 20 đơn; có thể chỉ lấy item của **đơn đầu tiên**. Thứ tự chưa rõ cũng khiến kết quả thiếu ổn định.

Nếu UI cần 20 đơn kèm ba item preview, có thể dùng pipeline kiểu ở phần 4:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "T-1" } },
  { $sort: { createdAt: -1, _id: -1 } },
  { $limit: 20 },
  { $lookup: {
      from: "order_items",
      let: { orderKey: "$_id", tenant: "$tenantId" },
      pipeline: [
        { $match: { $expr: { $and: [
          { $eq: ["$orderRef", "$$orderKey"] },
          { $eq: ["$tenantId", "$$tenant"] }
        ] } } },
        { $sort: { createdAt: -1, _id: -1 } },
        { $limit: 3 },
        { $project: { sku: 1, quantity: 1, _id: 1 } }
      ],
      as: "recentItems"
  }}
]);
```

Còn nếu UI yêu cầu tất cả item của **một đơn**, thường đọc collection `order_items` riêng theo `orderRef` và phân trang có chỉ mục. Có thể dùng keyset pagination theo `(createdAt,_id)` thay vì `skip` lớn nếu dữ liệu/thứ tự phù hợp. Khi cần total count, tránh đếm số dòng sau unwind thay vì số đơn; cân nhắc query `countDocuments` ở source theo filter tương ứng.

### Có phải $lookup giải quyết N+1 query?

Một `$lookup` hợp lý có thể thay nhiều request application `findCustomer(id)` trong vòng lặp bằng một aggregation, giảm round-trip. Nhưng nếu mỗi document source gây một foreign lookup có chi phí lớn và fan-out cao, tổng công việc tại database vẫn đáng kể; giảm round-trip không đồng nghĩa giảm toàn bộ CPU/IO. Một phương án khác là **batch fetch**: lấy 20 customer ID khác nhau, truy vấn `$in` một lần rồi ghép trong Java. Cả hai cần đo hiệu năng và xem tính nhất quán với yêu cầu API.

## 11. Tính nhất quán và lỗi dữ liệu trong phép nối

### 11.1. Khi customer thay đổi đồng thời với lúc đọc đơn

Đường đọc join có thể gặp:

- Đơn tham chiếu customer vừa bị soft delete; foreign pipeline lọc customer nên trả mảng rỗng.
- Customer đổi tên giữa các thao tác; dữ liệu current display name không còn giống snapshot hóa đơn.
- Tên khách được copy vào `orders` nhưng job đồng bộ chưa chạy; embedded copy lệch nguồn.
- Một transaction sửa nhiều document chưa commit; ứng dụng yêu cầu snapshot báo cáo nhưng đọc theo policy không phù hợp.
- Read preference đưa truy vấn tới node/replica đang chậm, khiến thấy phiên bản khác mong đợi.

**Không hứa rằng `$lookup` tự cấp một snapshot nhất quán xuyên nhiều collection theo mọi cấu hình.** Nếu hợp đồng đòi đọc nhiều collection ở một mốc thống nhất, thiết kế session/transaction với read concern được hỗ trợ, kiểm tra topology và chi phí; nếu chỉ cần dữ liệu hiện tại “đủ mới” cho catalogue, có thể công bố mức stale cho phép.

### 11.2. Chỉ mục duy nhất và integrity

Với foreign key không phải `_id`, cần đặt ràng buộc đúng ngữ nghĩa:

```javascript
db.customers.createIndex(
  { tenantId: 1, customerId: 1 },
  { unique: true }
);
```

Index unique ngăn hai khách cùng `customerId` trong tenant ở collection đó, nhưng **không** bảo đảm mọi `orders.customerRef` đều có customer tương ứng. Phải có check lúc ghi, transaction nếu các điều kiện nghiệp vụ cần, và job audit orphan theo chu kỳ.

### 11.3. Kích thước kết quả và xử lý dữ liệu thiếu

Khi `$lookup` không có kết quả, ứng dụng phải phân biệt:

- Guest checkout được phép không có customer.
- Customer đã xóa mềm và cố tình ẩn danh.
- Tham chiếu sai hoặc record ngoại bị xóa ngoài policy.
- Read concern/replica hoặc pipeline filter khiến dữ liệu chưa thấy.

Không tự mặc định `customerName = ""` rồi coi đó là dữ liệu hợp lệ. DTO có thể biểu diễn `Optional<CustomerSummary>` và mã trạng thái liên kết riêng khi cần. Log cảnh báo orphan theo cách không lộ PII, và tránh phát sinh hàng triệu log trùng cho cùng dữ liệu trong mỗi request.

## 12. MongoDB sharding, giới hạn truy vấn và tác động mở rộng

Khi scale theo sharded cluster, join có thể phát sinh thêm chi phí tùy cách định vị dữ liệu, shard key của source/foreign và việc dữ liệu phải được xử lý giữa các shard. MongoDB hỗ trợ `$lookup` với sharded `from` collection ở các phiên bản server đủ mới (từ MongoDB 5.1); **không được giả định mọi phiên bản đều có khả năng/giới hạn giống nhau**.

### Điều cần ghi vào kế hoạch thiết kế

- **Phiên bản MongoDB:** khả năng join, `$lookup` pipeline, sharded source/foreign, index và giới hạn stage có thể khác nhau.
- **Shard key và tenant scope:** equality filter có đủ thông tin để khoanh vùng shard hay phải tìm trên nhiều shard?
- **Dữ liệu hot:** một tenant/customer có quá nhiều đơn hay không; những truy vấn nào tạo fan-out lớn?
- **Read/write concern và routing:** API có chịu stale read không; mức xác nhận ghi phù hợp không?
- **Bộ nhớ/đĩa:** stage sort/group/lookup có khả năng tiêu thụ tài nguyên cao; đánh giá khả năng/giới hạn spill và những stage không được spill theo phiên bản.
- **Giới hạn BSON và document size:** tránh mảng join hoặc mảng nhúng không giới hạn.
- **Nâng cấp/migration:** xác nhận query plan và kết quả sau nâng cấp, không áp đặt giả định từ một môi trường standalone sang sharded cluster.

Đừng dùng `allowDiskUse: true` như giải pháp vạn năng cho mọi phép join. Tùy stage và phiên bản, có giới hạn không thể giải quyết chỉ bằng spill; việc viết ra đĩa cũng tăng latency/IO. Đôi khi giải pháp đúng là **giới hạn fan-out, thay query shape, bổ sung chỉ mục hoặc thay data model**.

### MongoDB và các kiểu NoSQL khác

Nếu nghiệp vụ chủ yếu truy vấn **quan hệ sâu và nhiều bước**, graph database như Neo4j có thể là hướng xem xét theo workload; nếu cần key lookup/cache nhanh, Redis có vai trò khác; Cassandra tối ưu các đường đọc theo partition đã thiết kế. Tuy nhiên, thay engine không làm phép nối giữa các sản phẩm tự động trở thành giao dịch nguyên tử. Trong module này, trước khi thêm kho mới, hãy đo nhu cầu thực tế và đánh giá gánh nặng vận hành, dữ liệu dẫn xuất và độ trễ đồng bộ.

## 13. Khung quyết định và kiểm thử trước khi chọn embedding hay $lookup

Một quy trình chọn lựa thực dụng:

1. **Viết query contract**: API cần những field gì, snapshot hay dữ liệu hiện tại, tenant nào và có được stale không?
2. **Đo cardinality và tăng trưởng**: một đơn có bao nhiêu item hôm nay và sau một năm; một customer có bao nhiêu đơn?
3. **Xác định bounded/unbounded**: tập liên quan có giới hạn nghiệp vụ cứng không?
4. **Tính read/write amplification**: số request join trong một giờ so với số lần thay đổi customer/đơn cần cập nhật bản copy.
5. **Chọn schema**: embed cho phần cùng vòng đời và đọc chung thường xuyên; reference cho phần dùng chung/không giới hạn; hybrid cho snapshot + current state.
6. **Chọn index và query shape**: source filter/sort/limit, foreign join key, sort trong foreign pipeline, phân trang.
7. **Xác định consistency**: một document update, transaction nhiều document hay eventual propagation; hành vi khi xóa/khôi phục.
8. **Kiểm thử trên dữ liệu và topology đại diện**: correctness, tốc độ, fan-out, replica lag, malformed data và quyền tenant.
9. **Đo/đối soát sau triển khai**: P95/P99, documents examined, number of returned joined rows, orphan rate và kích thước document.

### Ma trận kiểm thử

| Kịch bản | Dữ liệu tạo thử | Kỳ vọng |
| --- | --- | --- |
| Lookup 1:1 | Một đơn trỏ tới một khách đúng tenant | Mảng join một phần tử |
| Customer không tồn tại | Một đơn có `customerRef` mồ côi | Mảng rỗng; `$unwind` có preserve giữ đơn |
| Missing/null reference | `customerRef` thiếu hoặc null | Kết quả theo semantics MongoDB đã kiểm tra; không nối nhầm |
| Multi-tenant collision | Hai tenant có cùng `customerId` | Không lộ thông tin tenant khác |
| Foreign duplicates | Nối theo field không unique | Phát hiện mảng nhiều phần tử; tránh nhân dòng khi unwind |
| Soft-deleted customer | `customers.deletedAt` có giá trị | Pipeline filtered lookup không trả khách đã xóa |
| One-to-many lớn | Đơn có hàng nghìn item | Giới hạn preview/đọc phân trang, không vượt giới hạn |
| Pagination | 20 đơn, mỗi đơn nhiều item | Trả 20 đơn theo thứ tự, không phải 20 dòng item |
| Snapshot thay đổi | Customer đổi tên sau khi đặt hàng | Hóa đơn giữ snapshot; view hiện tại theo hợp đồng riêng |
| Concurrent writes | Đơn và customer đổi khi đọc | Mức nhất quán phù hợp với read concern/session/transaction |
| Index absent | Bỏ index foreign trong môi trường test | `explain` và latency cho thấy chi phí, không giấu collection scan |
| Sharding/failover | Sharded foreign/replica delay theo topology được cấp quyền | Đúng semantics, log rõ đường đọc và lỗi |
| Data compatibility | Kiểu khóa khác nhau, field schema cũ | Mapper phát hiện và migration có kế hoạch |

### Bài tập: thiết kế trang lịch sử đơn và hóa đơn

Một ứng dụng Java có:

- `customers` chứa một triệu khách hàng, mỗi khách có thể có vài đơn hoặc hàng nghìn đơn.
- `orders` chứa lịch sử đơn nhiều năm; hóa đơn cần giữ **tên và hạng khách tại thời điểm mua**.
- `order_items` có thể chứa hàng trăm item cho một đơn lớn; trang danh sách chỉ cần ba dòng item preview.
- Màn hình hỗ trợ cần hiển thị **tên khách hiện tại**, nhưng không được đọc khách thuộc tenant khác.
- API `GET /orders` hiển thị tối đa 20 đơn/trang, sắp xếp mới nhất; có thể có xóa mềm và dữ liệu khách mồ côi.

**Yêu cầu:**

1. Đề xuất document schema embedding, referencing hoặc hybrid cho `orders`, giải thích trường nào là snapshot và trường nào là current data.
2. Viết aggregation lấy 20 đơn mới nhất theo tenant, nối customer hiện tại và giới hạn ba item cho mỗi đơn. Dự đoán kết quả khi customer không tồn tại hoặc bị soft delete.
3. Chọn index ở `orders`, `customers` và `order_items`; giải thích chỉ mục nào phục vụ source filter, chỉ mục nào phục vụ foreign lookup.
4. Giải thích vì sao `$unwind: "$items"` rồi `$limit:20` không trả đúng 20 đơn; đưa ra pipeline đúng.
5. Thiết kế test để tránh lộ dữ liệu đa tenant, duplicate foreign key, null/missing, một đơn có 50.000 item và cập nhật khách đồng thời.
6. Dùng `explain("executionStats")` và benchmark Java đo P95/P99 cho embedding và referencing với **cùng semantics**; kết luận dựa trên kết quả, không dựa vào định kiến “join lúc nào cũng chậm”.

**Gợi ý đối chiếu:** mô hình lai có thể giữ `customerSnapshot` trong `orders` và `customerRef` để nối khách hiện tại. Hóa đơn không phụ thuộc `customers` còn tồn tại; màn hình hỗ trợ dùng `$lookup` lọc cùng tenant và `deletedAt:null`. Truy vấn source nên `$match` theo tenant/trạng thái, `$sort` ổn định theo `createdAt,_id` rồi `$limit:20` trước khi join nếu filter không phụ thuộc foreign data. Foreign `order_items` dùng pipeline `$match` theo order/tenant, `$sort` và `$limit:3`; danh sách đầy đủ đọc phân trang riêng. Các chỉ mục phải được kiểm nghiệm với `explain`, nhất là khi `$expr` và sharding tác động optimizer. Lỗi orphan, dữ liệu xóa mềm, biến động version và quyền tenant phải có quy tắc xử lý tường minh.

**Điểm cần nhớ:** `$lookup` là công cụ **kết hợp document tại thời điểm truy vấn**, còn embedding là quyết định **đồng lưu dữ liệu theo ranh giới aggregate/vòng đời**. Chọn đúng dựa trên hình dạng dữ liệu, độ lớn fan-out, tần suất đọc/ghi, snapshot so với hiện tại, index và tính nhất quán. Trong ứng dụng Java, một phép join hiệu quả phải đúng **ngữ nghĩa, phạm vi tenant, cardinality và thứ tự phân trang** trước khi tối ưu độ trễ.

