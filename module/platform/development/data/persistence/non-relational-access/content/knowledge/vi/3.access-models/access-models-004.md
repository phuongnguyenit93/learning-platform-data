# Nhúng dữ liệu hay tham chiếu theo mẫu truy cập

Trong thiết kế truy cập NoSQL, câu hỏi “nên **nhúng dữ liệu** (embedding) hay **tham chiếu** (referencing)?” không thể trả lời chỉ bằng quan hệ một–một hoặc một–nhiều. Cách ứng dụng **đọc, ghi và cập nhật dữ liệu trong thực tế** mới là điểm xuất phát. Một cấu trúc làm API đọc đơn giản hơn có thể khiến cập nhật đắt hơn; một cấu trúc giảm trùng lặp lại có thể buộc dịch vụ Java thực hiện nhiều lần truy vấn.

Bài học thuộc chương **Mô hình truy cập** của `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, tập trung trước hết vào document database như MongoDB, rồi đối chiếu với các cách tổ chức dữ liệu ở Redis, Cassandra và Neo4j. Mục tiêu là thiết kế đường đọc/ghi phù hợp, hiểu tác động đến chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi, thay vì mặc định có một quy tắc chung cho mọi loại NoSQL.

## 1. Bắt đầu từ mẫu truy cập, không bắt đầu từ bảng dữ liệu

**Mẫu truy cập (access pattern)** mô tả ứng dụng cần lấy hoặc thay đổi dữ liệu như thế nào: dùng tham số gì, trả về những trường nào, lấy bao nhiêu bản ghi, sắp xếp ra sao, tần suất bao nhiêu và cần mức nhất quán nào.

Xét hệ thống bán hàng có các API:

| Mẫu truy cập | Dữ liệu cần | Tần suất và đặc điểm |
| --- | --- | --- |
| `GET /orders/{orderId}` | Đơn hàng, từng dòng sản phẩm, giá tại lúc mua, địa chỉ giao | Đọc chung, cần phản ánh trạng thái đơn hàng nhất quán |
| `GET /customers/{customerId}/orders?limit=20` | Danh sách đơn mới nhất với tóm tắt | Một khách có thể có rất nhiều đơn; cần phân trang |
| `GET /products/{productId}` | Tên, mô tả, giá **hiện tại** của sản phẩm | Đọc độc lập với đơn hàng |
| `PATCH /products/{productId}/price` | Cập nhật giá bán mới | Không được làm thay đổi giá trong lịch sử đơn hàng |
| `PATCH /orders/{orderId}/status` | Trạng thái giao hàng, thời điểm xử lý | Cần kiểm soát cập nhật cạnh tranh và lỗi gửi lại |

Nếu chỉ nhìn sơ đồ thực thể `Customer — Order — OrderItem — Product`, rất dễ chọn nhúng hoặc tham chiếu theo cảm tính. Khi nhìn các API, ta thấy **dòng hàng và giá lúc mua thường được đọc cùng đơn hàng**, còn **sản phẩm hiện tại có vòng đời riêng**. Hai loại dữ liệu này có lý do để được lưu khác nhau.

Trước mỗi quyết định, cần trả lời:

1. **Đọc cùng nhau?** Hai nhóm dữ liệu có thường được trả về trong cùng một request không? Có yêu cầu tối ưu độ trễ một lần đọc không?
2. **Thay đổi cùng nhau?** Có cần cập nhật nhiều trường một cách nguyên tử không? Ai sở hữu và cập nhật từng phần?
3. **Lớn đến đâu?** Số phần tử có giới hạn đáng tin cậy không, hay tiếp tục tăng theo hoạt động người dùng?
4. **Dùng chung đến mức nào?** Một đối tượng có được nhiều đối tượng khác cùng tham chiếu và cập nhật độc lập không?
5. **Truy vấn riêng?** Có cần tìm, lọc, sắp xếp hoặc phân trang các phần tử con như một tập dữ liệu độc lập không?
6. **Nhất quán đến đâu?** Dữ liệu là bản chụp lịch sử hay phải luôn phản ánh nguồn hiện tại? Chậm đồng bộ vài giây có chấp nhận được không?

## 2. Hai cách tổ chức trong document database

### 2.1. Nhúng: dữ liệu con nằm bên trong tài liệu cha

Ví dụ một tài liệu MongoDB cho đơn hàng:

```javascript
// collection: orders
{
  _id: "o1001",
  customerId: "u42",
  placedAt: ISODate("2026-11-20T09:30:00Z"),
  status: "PAID",
  shippingAddress: {
    recipient: "An",
    city: "Đà Nẵng"
  },
  items: [
    {
      productId: "p10",
      productNameAtPurchase: "Bàn phím cơ",
      unitPriceAtPurchase: 1250000,
      quantity: 1
    },
    {
      productId: "p11",
      productNameAtPurchase: "Lót chuột",
      unitPriceAtPurchase: 150000,
      quantity: 2
    }
  ],
  totalAmount: 1550000,
  version: 1
}
```

`items` và `shippingAddress` được **nhúng** vào đơn hàng. Giá và tên sản phẩm ở thời điểm mua được giữ như một **bản chụp nghiệp vụ**; việc thay giá hay đổi tên sản phẩm trong catalog về sau không làm thay đổi lịch sử. Một lần đọc theo `_id` có thể trả về dữ liệu cần để hiển thị chi tiết đơn. MongoDB bảo đảm **thao tác ghi trên một tài liệu là nguyên tử**, kể cả khi sửa nhiều trường của tài liệu đó.

Nhúng phù hợp khi dữ liệu con có vòng đời gắn với cha, thường được đọc cùng cha, và số lượng hoặc kích thước dữ liệu con được kiểm soát. Tuy nhiên, “trong cùng tài liệu” **không có nghĩa** mọi nghiệp vụ đều nguyên tử: thao tác cập nhật tài liệu `orders` và tài liệu `products` vẫn liên quan hai tài liệu khác nhau.

**Giới hạn quan trọng:** MongoDB giới hạn kích thước một tài liệu BSON là **16 MiB**. Một mảng `items` hàng nghìn phần tử hoặc danh sách hoạt động không có giới hạn có thể làm tài liệu tăng mạnh, gây tốn dung lượng truyền tải, chi phí cập nhật và xung đột ghi. Giới hạn 16 MiB là ngưỡng kỹ thuật, không phải kích thước mục tiêu cho mọi tài liệu.

### 2.2. Tham chiếu: tài liệu lưu khóa định danh của đối tượng khác

Trong cùng ví dụ, `customerId` và `items[].productId` là **tham chiếu logic** đến dữ liệu khách hàng và sản phẩm:

```javascript
// collection: customers
{ _id: "u42", displayName: "An", membershipTier: "SILVER" }

// collection: products
{
  _id: "p10",
  name: "Bàn phím cơ",
  currentPrice: 1350000,
  inventoryAvailable: 24
}

// Trong orders, lưu customerId: "u42" và items[].productId: "p10"
```

Khi ứng dụng cần thông tin khách hàng **hiện tại** hoặc tồn kho **hiện tại**, nó đọc tài liệu được tham chiếu. Tham chiếu giúp một đối tượng có vòng đời riêng, tránh sao chép toàn bộ dữ liệu được dùng chung và cho phép truy vấn độc lập từng collection. Đổi lại, việc lấy đủ dữ liệu có thể cần thêm lần đọc, câu lệnh tổng hợp `$lookup` hoặc cơ chế lắp ghép ở tầng Java.

Trong MongoDB, một trường chứa ID **không mặc nhiên tạo khóa ngoại** như trong một số cơ sở dữ liệu quan hệ: ứng dụng cần có quy tắc kiểm tra tham chiếu, xử lý đối tượng bị xóa, và quy trình bảo trì dữ liệu. MongoDB hỗ trợ giao dịch nhiều tài liệu trong những tình huống cần thiết; tham chiếu không tự mang theo giao dịch hay bảo đảm tham chiếu hợp lệ.

### 2.3. Một tài liệu có thể dùng cả hai cách

Thiết kế trên là **lai (hybrid)**: nhúng thông tin cần đóng băng của dòng hàng, đồng thời tham chiếu đến sản phẩm đang hoạt động. Không cần ép mọi quan hệ của một hệ thống vào cùng một chiến lược.

```mermaid
flowchart LR
    O["Order o1001<br/>customerId: u42<br/>items: [{productId: p10, snapshot}, ...]"]
    C["Customer u42<br/>hồ sơ hiện tại"]
    P["Product p10<br/>giá và tồn kho hiện tại"]
    O -->|tham chiếu customerId| C
    O -->|tham chiếu productId| P
    O --- I["Nhúng: dòng hàng, giá lúc mua,<br/>địa chỉ giao và trạng thái"]
```

## 3. Bảng quyết định nhúng hay tham chiếu

| Tiêu chí | Thường nghiêng về **nhúng** | Thường nghiêng về **tham chiếu** |
| --- | --- | --- |
| Tần suất đọc | Phần con gần như luôn được đọc cùng phần cha | Phần con thường được lấy riêng hoặc theo nhiều đường truy cập |
| Kích thước/tăng trưởng | Số phần tử nhỏ, có giới hạn rõ | Danh sách lớn, tăng liên tục hoặc khó giới hạn |
| Quan hệ dữ liệu | Một–một, một–ít, do cha sở hữu | Một–nhiều rất lớn, nhiều–nhiều, đối tượng dùng chung |
| Cập nhật | Các trường thường thay đổi cùng nhau; cần một lần cập nhật nguyên tử | Phần con thay đổi độc lập, thường xuyên, bởi luồng khác |
| Đọc theo trường con | Chủ yếu lấy cả cụm thông tin | Cần lọc, tìm kiếm, phân trang từng phần tử độc lập |
| Tính nhất quán | Muốn quan sát một nhóm trường nhất quán trong cùng tài liệu | Muốn một nguồn chuẩn cho dữ liệu cập nhật độc lập; chấp nhận hoặc xử lý thao tác nhiều tài liệu |
| Lịch sử | Muốn giữ bản chụp tại thời điểm phát sinh | Muốn truy cập trạng thái hiện tại của đối tượng nguồn |
| Tải và mở rộng | Kích thước tài liệu, tần suất sửa được kiểm soát | Cần tách tải ghi/đọc, chia nhóm dữ liệu, giảm điểm nóng |

Bảng này là **hướng dẫn theo xu hướng**, không phải luật cứng. Một quan hệ một–nhiều có giới hạn như tối đa 3 phương thức liên hệ có thể nhúng; một quan hệ một–một giữa hai đối tượng được quản lý và cập nhật độc lập có thể tham chiếu. Quyết định còn phụ thuộc mục tiêu độ trễ, chi phí ghi, giới hạn từng hệ quản trị và rủi ro nhất quán.

## 4. Làm rõ khác biệt bằng ba tình huống

### 4.1. Hồ sơ người dùng và tùy chọn giao diện: thường nên nhúng

```javascript
{
  _id: "u42",
  displayName: "An",
  preferences: {
    language: "vi",
    theme: "dark",
    notifyByEmail: false
  }
}
```

Nếu mỗi lần mở trang hồ sơ đều cần tên và cài đặt, phần `preferences` nhỏ, được sở hữu bởi người dùng và không được dùng chung, thì nhúng giúp truy vấn đơn giản. Có thể cập nhật riêng trường lồng nhau bằng `$set` mà không phải thay cả tài liệu. Việc lưu riêng một tài liệu `preferences` cũng có thể hợp lý nếu bộ phận khác sở hữu dữ liệu, cài đặt có quy mô rất lớn hoặc có yêu cầu vòng đời đặc biệt.

### 4.2. Người dùng và lịch sử hoạt động: thường nên tách

**Thiết kế dễ gặp vấn đề:**

```javascript
{
  _id: "u42",
  displayName: "An",
  activities: [ /* tăng mãi theo thời gian */ ]
}
```

Nếu mỗi lần tương tác lại `$push` một phần tử vào `activities`, tài liệu sẽ phình lớn, mỗi người dùng hoạt động mạnh có thể gây điểm nóng ghi, và API phân trang lịch sử sẽ khó tối ưu. Tách sang collection hoạt động:

```javascript
// collection: activities
{
  _id: "evt9001",
  userId: "u42",
  occurredAt: ISODate("2026-11-25T10:00:00Z"),
  type: "LESSON_COMPLETED",
  lessonId: "lesson17"
}
```

Truy vấn hoạt động gần nhất dùng `userId` và sắp xếp theo `occurredAt`; chỉ mục phù hợp có thể là `{ userId: 1, occurredAt: -1, _id: -1 }`. Có thể giữ thêm **5 hoạt động gần nhất** trong hồ sơ để hiển thị nhanh nếu ứng dụng chấp nhận duy trì bản tóm tắt và xử lý chênh lệch nhất thời. Đây là một trường hợp **nhúng một tập con có giới hạn**, thay vì nhúng toàn bộ lịch sử.

### 4.3. Catalog sản phẩm và dòng đơn hàng: bản chụp kết hợp tham chiếu

Tại thời điểm đặt hàng, nếu sản phẩm `p10` có giá 1.250.000 đồng, dòng hàng nên giữ `unitPriceAtPurchase = 1250000`. Sau đó catalog cập nhật `currentPrice = 1350000`; chi tiết đơn đã thanh toán vẫn phải hiển thị giá lúc đặt. Tham chiếu `productId` hỗ trợ mở trang sản phẩm hiện tại, nhưng **không được dùng giá hiện tại để tái tính tiền của đơn đã phát sinh**.

Một số dữ liệu trông như “bị lặp” thực chất là **sự kiện nghiệp vụ đã đóng băng**. Ngược lại, bản sao tên khách hàng đang hoạt động trên hàng triệu đơn có thể gây chi phí đồng bộ không cần thiết nếu sản phẩm thực sự muốn hiển thị tên hiện tại. Phải phân biệt **snapshot có chủ ý** với **duplicate cần đồng bộ**.

## 5. Ảnh hưởng đến đọc/ghi từ Java và MongoDB

Ví dụ sử dụng **MongoDB Java Sync Driver**, giả sử `mongoDatabase` là kết nối đã được cấu hình, các collection dùng `_id` kiểu `String`, và những import tương ứng đã có. Những đoạn mã dưới đây minh họa cách truy cập; hệ thống thật cần xác thực, timeout, logging và xử lý ngoại lệ thích hợp.

### 5.1. Nhúng: đọc đơn hàng bằng một truy vấn

```java
MongoCollection<Document> orders = mongoDatabase.getCollection("orders");

Document order = orders.find(Filters.eq("_id", "o1001")).first();
if (order == null) {
    throw new IllegalArgumentException("Order not found");
}

List<Document> items = order.getList("items", Document.class);
String status = order.getString("status");
```

Vì `items` đã ở trong tài liệu `orders`, không cần đọc collection `order_items` cho màn hình chi tiết đơn. Dẫu vậy, nếu API chỉ cần vài trường để hiển thị danh sách, nên dùng **projection** nhằm giảm kích thước dữ liệu trả về thay vì luôn chuyển toàn bộ mảng lớn qua mạng.

### 5.2. Tham chiếu: đọc thêm dữ liệu hiện tại

```java
MongoCollection<Document> customers = mongoDatabase.getCollection("customers");

Document order = orders.find(Filters.eq("_id", "o1001")).first();
if (order == null) {
    throw new IllegalArgumentException("Order not found");
}

String customerId = order.getString("customerId");
Document customer = customers.find(Filters.eq("_id", customerId)).first();
// customer có thể null nếu dữ liệu bị xóa hoặc tham chiếu không hợp lệ.
```

Thiết kế tham chiếu khiến ứng dụng phải xác định chính sách khi `customer` không tồn tại: trả thông tin mặc định, trả lỗi nghiệp vụ, hoặc chủ động sửa dữ liệu. Không nên bỏ qua nhánh `null` và giả định có quan hệ khóa ngoại được bảo đảm tự động.

Khi cần hiển thị **20 đơn hàng và tên khách hàng**, không nên tự động gọi thêm một truy vấn khách hàng cho từng đơn (mẫu lỗi **N+1 queries**). Có thể gom các `customerId` duy nhất, truy vấn khách hàng bằng `$in` rồi ghép theo ID trong Java; hoặc đánh giá pipeline `$lookup` của MongoDB. Cả hai cách cần đo độ trễ, số truy vấn, dữ liệu trả về và tính phù hợp với shard/index.

Ví dụ ghép dữ liệu sản phẩm hiện tại bằng MongoDB aggregation:

```javascript
db.orders.aggregate([
  { $match: { _id: "o1001" } },
  {
    $lookup: {
      from: "products",
      localField: "items.productId",
      foreignField: "_id",
      as: "currentProducts"
    }
  }
]);
```

`currentProducts` chứa các tài liệu sản phẩm được tìm thấy, **không phải** danh sách đã khớp thứ tự từng dòng hàng. Ứng dụng cần nối theo `productId` nếu muốn hiển thị dữ liệu cạnh mỗi `items[]`. Giá lịch sử vẫn lấy từ `unitPriceAtPurchase` trong đơn hàng. `$lookup` có thể thuận tiện, nhưng không phải lời bảo đảm rằng join xuyên các tập dữ liệu lớn sẽ rẻ; cần kiểm tra execution plan và lưu lượng thực tế.

### 5.3. Cập nhật trường nhúng và điều kiện chống ghi đè

```java
import com.mongodb.client.result.UpdateResult;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

UpdateResult result = orders.updateOne(
    and(eq("_id", "o1001"), eq("version", 1), eq("status", "PAID")),
    combine(set("status", "PACKING"), inc("version", 1))
);

if (result.getMatchedCount() == 0) {
    // Đơn không tồn tại hoặc đã bị một thao tác khác cập nhật.
    throw new IllegalStateException("Order changed; reload before retry");
}
```

Đây là **optimistic concurrency control**: bộ lọc kiểm tra `version` và trạng thái kỳ vọng; cập nhật cùng tăng phiên bản diễn ra nguyên tử trên một tài liệu. Khi hai luồng cùng cố thay trạng thái từ `PAID`, chỉ một luồng phù hợp điều kiện phiên bản ban đầu. Nếu cập nhật đồng thời **hai tài liệu khác nhau**, ví dụ đơn hàng và tồn kho sản phẩm, tính nguyên tử một tài liệu không đủ để bảo đảm cả hai thay đổi thành công cùng nhau.

### 5.4. Khi nào cần giao dịch, khi nào cần cơ chế đồng bộ khác?

Ví dụ nghiệp vụ “xác nhận đơn hàng đồng thời trừ tồn kho” có thể yêu cầu một giao dịch nhiều tài liệu trong MongoDB nếu tất cả thay đổi nằm trong phạm vi giao dịch được hỗ trợ và mô hình vận hành cho phép. Ngược lại, với cập nhật chỉ phục vụ hiển thị như “tổng số đơn mới” trên hồ sơ khách hàng, có thể dùng cập nhật bất đồng bộ và đối soát định kỳ nếu nghiệp vụ chấp nhận dữ liệu trễ.

Nếu dùng tham chiếu hoặc bản sao dữ liệu cho mục tiêu đọc nhanh, cần ghi rõ **nguồn dữ liệu chuẩn**, thời điểm đồng bộ, cách xử lý thất bại, khả năng gửi lại thông điệp và quy trình sửa các bản sao sai lệch. Retry thao tác ghi không có tính idempotent có thể ghi nhận một sự kiện hoặc tăng đếm hai lần.

## 6. Chỉ mục, phân trang và phân phối dữ liệu

Nhúng hay tham chiếu quyết định **đường truy vấn**. Khi truy vấn thay đổi, chỉ mục và cách phân phối dữ liệu cũng phải được xem lại.

### 6.1. Truy vấn danh sách đơn hàng

Với collection `orders` tham chiếu khách hàng bằng `customerId`:

```javascript
db.orders.createIndex({ customerId: 1, placedAt: -1, _id: -1 });

db.orders
  .find({ customerId: "u42" }, { _id: 1, placedAt: 1, status: 1, totalAmount: 1 })
  .sort({ placedAt: -1, _id: -1 })
  .limit(20);
```

Thứ tự trường index hỗ trợ lọc theo khách hàng và trả về danh sách có thứ tự. `_id` là điều kiện phá hòa khi hai đơn có cùng `placedAt`, cần thiết nếu triển khai **phân trang theo cursor**. Hãy dùng `explain()` và các chỉ số truy vấn để kiểm tra kết quả thực tế. Với hệ thống đa tenant, thường phải đưa `tenantId` vào cả mẫu truy vấn và thiết kế chỉ mục, bảo đảm lọc đúng phạm vi dữ liệu của tenant.

**Không nên nhúng toàn bộ đơn hàng vào tài liệu khách hàng** chỉ để API này cần danh sách đơn: số đơn tăng không giới hạn, yêu cầu phân trang, truy vấn riêng theo trạng thái và biến động cập nhật đều là lý do để tách đơn thành collection riêng.

### 6.2. Cân nhắc truy vấn theo phần tử mảng

MongoDB có thể index trường bên trong array (multikey index), ví dụ `items.productId`. Tuy nhiên, index đó không giải quyết vấn đề nếu mảng `items` tăng không giới hạn hoặc nếu ứng dụng cần truy vấn/phân trang từng item như một đối tượng độc lập. Cần phân biệt **truy vấn được bằng chỉ mục** với **mô hình dữ liệu phù hợp khi mở rộng**.

### 6.3. Liên hệ với sharding

Khi collection `orders` được sharding, **shard key** giúp định tuyến và phân phối tài liệu. Nếu đa số truy vấn theo `customerId`, lựa chọn shard key cần được đánh giá dựa trên phân bố khách hàng, quy mô mỗi khách, tính duy nhất và các dạng truy vấn khác. Không có chuyện nhúng dữ liệu bảo đảm truy vấn “luôn nằm trên một máy”: điều đó phụ thuộc cách định tuyến, phân phối và kiến trúc của cluster. Trường hợp đặt các tài liệu được tham chiếu ở các shard khác nhau có thể phát sinh thêm lưu lượng giữa các nút và yêu cầu đánh giá giao dịch nhiều tài liệu.

## 7. Đối chiếu cách suy nghĩ trong Redis, Cassandra và Neo4j

Hai từ *nhúng* và *tham chiếu* có nguồn gốc dễ hình dung nhất trong document database. Khi áp dụng sang các mô hình NoSQL khác, cần đổi sang đơn vị lưu trữ, khóa truy cập và cơ chế nhất quán của chính hệ đó.

| Công nghệ | “Gom cùng nhau” thường trông như thế nào? | “Tách/Tham chiếu” thường trông như thế nào? | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| **Redis** (key–value) | Một key chứa hash với vài thuộc tính hoặc chuỗi JSON của một hồ sơ | Các key `user:u42:profile`, `user:u42:sessions`, set chứa danh sách ID liên quan | TTL, cập nhật nhiều key, đồng bộ cache, giới hạn thao tác nhiều key trong Redis Cluster |
| **Cassandra** (wide-column) | Những hàng cùng partition key được lưu theo nhóm; có thể dùng collection/UDT nhỏ trong một hàng khi phù hợp | Tạo nhiều bảng truy vấn có dữ liệu lặp và khóa truy cập riêng | Partition key, clustering key, kích thước partition, nhất quán và chi phí duy trì nhiều bảng |
| **Neo4j** (graph) | Các property thuộc cùng node/relationship | Node riêng được nối bằng relationship như `(:User)-[:FOLLOWS]->(:User)` | Khả năng duyệt quan hệ, chiều sâu truy vấn, chỉ mục tìm điểm bắt đầu và ràng buộc duy nhất |
| **MongoDB** (document) | Trường lồng nhau, mảng con trong cùng BSON document | ID tới document khác; truy vấn bổ sung hoặc `$lookup` | Kích thước tài liệu, index, atomicity theo tài liệu, transaction nếu cần |

### 7.1. Redis: truy cập theo key và quản lý trạng thái sao chép

Ví dụ một hồ sơ có thể nằm trong Redis hash:

```text
HSET user:u42:profile displayName "An" theme "dark"
SADD user:u42:following u13 u17 u25
```

Hash gom các trường thường dùng cùng nhau; set giữ các ID tham chiếu. Khi `u42` bỏ theo dõi `u17`, ứng dụng cần cập nhật set. Nếu còn lưu **số người đang theo dõi** trong một key khác để hiển thị nhanh, đó là một bản sao dữ liệu và phải có chiến lược đồng bộ.

Một lệnh Redis đơn thường được thực thi nguyên tử, nhưng cập nhật phối hợp trên nhiều key cần xét transaction, script hoặc cấu trúc tương ứng; trong Redis Cluster, nhiều thao tác nhiều key yêu cầu các key nằm cùng hash slot. Redis cũng thường dùng làm cache: TTL và cache miss phải được tính đến khi chọn nguồn dữ liệu để đọc.

### 7.2. Cassandra: thiết kế bảng theo truy vấn, không dựa vào join

Nếu cần danh sách 20 hoạt động gần nhất của một user theo tháng, có thể đặt các hàng trong cùng partition:

```sql
CREATE TABLE activities_by_user_month (
    tenant_id text,
    user_id text,
    event_month text,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((tenant_id, user_id, event_month), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

Thao tác đọc phải nêu đầy đủ partition key để tới đúng phần dữ liệu liên quan. Khi có API “xem hoạt động theo loại sự kiện trên toàn tenant”, một bảng khác theo truy vấn có thể cần thiết; việc lặp dữ liệu giữa nhiều bảng là một dạng **phi chuẩn hóa có chủ ý**, đòi hỏi quy tắc cập nhật và chấp nhận hoặc xử lý độ lệch. Cassandra không cung cấp join quan hệ tổng quát để ghép tùy ý như một cơ sở dữ liệu SQL; không nên chuyển thẳng thiết kế nhúng/tham chiếu của MongoDB sang cú pháp Cassandra.

### 7.3. Neo4j: quan hệ là thành phần dữ liệu hạng nhất

Nếu cần tìm “người dùng mà `u42` đang theo dõi”, một graph database phù hợp với quan hệ có thể truy vấn như sau:

```cypher
MATCH (u:User {id: 'u42'})-[:FOLLOWS]->(v:User)
RETURN v.id AS followedUserId
LIMIT 20;
```

Ở đây `FOLLOWS` là **relationship**, không phải một mảng ID buộc phải nhúng bên trong node `User`. Mỗi node có thể chứa các thuộc tính riêng, còn mối quan hệ mang tính kết nối và có thể có property như `since`. Index/constraint trên `User.id` giúp tìm node bắt đầu; sau đó engine duyệt các quan hệ theo mẫu. Nếu mô hình ứng dụng cần nhiều truy vấn duyệt kết nối đa bước, khả năng mô hình hóa graph có thể phù hợp hơn một mảng ID lồng sâu trong tài liệu.

## 8. Mẫu thiết kế trung gian để cân bằng đọc và cập nhật

Không phải lúc nào cũng chỉ có hai lựa chọn thuần túy. Một số chiến lược phổ biến:

| Chiến lược | Cách dùng | Rủi ro cần xử lý |
| --- | --- | --- |
| **Subset nhúng có giới hạn** | Lưu 5 bài viết mới nhất trên hồ sơ, còn toàn bộ bài viết ở collection riêng | Đồng bộ khi phát sinh bài mới, thay đổi/xóa và độ mới của bản tóm tắt |
| **Bản chụp thời điểm phát sinh** | Lưu tên, giá sản phẩm lúc đặt hàng trong order item | Phân biệt rõ snapshot với thông tin catalog hiện tại |
| **Denormalized read model** | Duy trì bảng/tài liệu tối ưu cho màn hình danh sách hoặc báo cáo | Chi phí cập nhật nhiều nơi, trễ đồng bộ, quy trình tái tạo dữ liệu |
| **Reference + batch read** | Lưu ID, truy vấn hàng loạt tài liệu con khi cần | N+1, giới hạn kích thước batch, thiếu đối tượng tham chiếu |
| **Reference + aggregation** | Dùng `$lookup` hoặc cơ chế truy vấn phù hợp của datastore | Hiệu năng join, index, lưu lượng mạng, vùng phân phối |

Khi kết hợp các chiến lược, nên đặt tên rõ các trường như `currentPrice`, `unitPriceAtPurchase`, `recentActivitiesPreview` để tránh nhầm ý nghĩa và nguồn dữ liệu. Với dữ liệu cần bảo toàn tính đúng đắn nghiệp vụ, đừng phụ thuộc vào một bản cache hoặc read model có thể chậm đồng bộ khi ra quyết định xác nhận thanh toán, số lượng tồn kho hay quyền truy cập.

## 9. Những sai lầm thường gặp và cách nhận biết

| Sai lầm | Triệu chứng | Hướng xử lý |
| --- | --- | --- |
| Nhúng danh sách không giới hạn | Tài liệu lớn dần; ghi và đọc nặng; khó phân trang | Chuyển phần tăng liên tục thành collection/partition riêng, có index theo API |
| Tham chiếu mọi thuộc tính nhỏ | Một request tạo nhiều lượt đọc nối tiếp | Nhúng dữ liệu nhỏ thường đọc cùng nhau hoặc dùng batch read |
| Lặp dữ liệu mà không xác định nguồn chuẩn | Tên hoặc số đếm khác nhau giữa các màn hình | Xác định ownership, cơ chế đồng bộ, sửa sai và khả năng chấp nhận độ trễ |
| Dùng dữ liệu hiện tại thay cho dữ liệu lịch sử | Giá đơn hàng cũ thay theo catalog mới | Lưu snapshot tại thời điểm giao dịch |
| Tin rằng ID tham chiếu luôn hợp lệ | Đọc trả `null`, dữ liệu mồ côi | Kiểm tra trong nghiệp vụ và đặt chính sách xóa/khôi phục |
| Tin rằng mọi cập nhật nhiều tài liệu là nguyên tử | Ghi phần A thành công, phần B thất bại | Dùng transaction khi cần/được hỗ trợ hoặc workflow bù trừ có kiểm soát |
| Bỏ qua index và phân phối | Truy vấn danh sách quét rộng, độ trễ tăng cùng quy mô | Thiết kế index từ điều kiện lọc/sort, kiểm tra `explain()`, xét shard key |
| Cập nhật dựa vào dữ liệu đã đọc từ lâu | Hai yêu cầu ghi đè trạng thái của nhau | Dùng điều kiện phiên bản, kiểm tra kết quả cập nhật và quy tắc retry |

## 10. Quy trình ra quyết định dùng trong thiết kế

```mermaid
flowchart TD
    A[Liệt kê API và mẫu đọc/ghi] --> B{Phần con có giới hạn kích thước rõ không?}
    B -->|Không| R[Ưu tiên tách dữ liệu và truy cập theo khóa]
    B -->|Có| C{Có thường đọc cùng cha và cập nhật trong một tài liệu không?}
    C -->|Có| E[Cân nhắc nhúng]
    C -->|Không| D{Phần con có vòng đời riêng hoặc được dùng chung không?}
    D -->|Có| R
    D -->|Không| H[So sánh bằng truy vấn và đo hiệu năng]
    E --> Q[Kiểm tra index, kích thước, nhất quán và tải ghi]
    R --> Q
    H --> Q
    Q --> F[Thử nghiệm với dữ liệu và lưu lượng gần thực tế]
```

Để quyết định có thể kiểm chứng, nên ghi lại ít nhất: **API chính**, điều kiện lọc và thứ tự sắp xếp; **phân bố kích thước** dữ liệu và tốc độ tăng; **số lần đọc/ghi** trong một luồng; **yêu cầu tính nguyên tử và độ mới**; **index/partition/shard key** dự kiến; và **cách xử lý lỗi khi cập nhật nhiều nơi**. Sau đó đo dưới dữ liệu và lưu lượng đại diện, không suy luận hiệu năng chỉ từ số collection hay số document.

## 11. Bài tập vận dụng

Một nền tảng học tập Java cung cấp các API:

- `GET /courses/{courseId}`: mô tả khóa học và danh sách 12 chương.
- `GET /courses/{courseId}/lessons?cursor=...`: duyệt hàng nghìn bài học theo thứ tự.
- `GET /users/{userId}/progress?courseId=...`: xem tiến độ của một người học theo khóa học.
- `POST /users/{userId}/progress/{lessonId}`: đánh dấu hoàn thành bài học; có thể gửi lại khi mạng lỗi.
- `GET /users/{userId}/recent-lessons`: hiển thị 5 bài đã học gần nhất.

Hãy đề xuất nơi lưu các trường, đường đọc và cách bảo vệ dữ liệu. Dùng các câu hỏi sau để tự đánh giá:

1. Danh sách 12 chương có nên nhúng trong tài liệu khóa học không? Những hàng nghìn bài học có nên nhúng cùng không? Vì sao?
2. Tiến độ học tập nên thuộc tài liệu người dùng, tài liệu bài học hay collection riêng theo `(userId, courseId, lessonId)`? API nào quyết định?
3. Nếu lưu `recentLessons` trong hồ sơ để giảm độ trễ, cần xử lý trường hợp nào để bản tóm tắt không sai lệch lâu dài?
4. Nếu `POST` bị gửi lại, làm thế nào để không tạo hai bản ghi hoàn thành hoặc tăng đôi số bài đã học?
5. Bạn sẽ tạo chỉ mục nào cho danh sách bài học, tiến độ theo người học và các bài gần nhất? Khi dữ liệu tăng, điều gì có thể gây điểm nóng hoặc truy vấn quét rộng?

**Gợi ý thiết kế:** Có thể nhúng 12 chương nhỏ, ổn định và hay đọc cùng phần giới thiệu khóa học; tách các bài học có vòng đời và nhu cầu phân trang riêng. Tiến độ của mỗi người học nên có khóa định danh duy nhất phù hợp với yêu cầu cập nhật idempotent, có index cho tra cứu theo người học và khóa học. Lưu 5 bài gần nhất dưới dạng preview có giới hạn là lựa chọn tối ưu đọc, nhưng cần nguồn chuẩn và cơ chế cập nhật/sửa sai. Trước khi chọn collection hoặc bảng cụ thể, cần đo số bài, số người học, tỷ lệ ghi và độ trễ yêu cầu.

## 12. Kết luận thực hành

**Nhúng** thường giúp gom dữ liệu nhỏ có vòng đời chung, giảm số lần đọc và hỗ trợ cập nhật nguyên tử trong phạm vi một tài liệu. **Tham chiếu** thường phù hợp với dữ liệu tăng không giới hạn, được dùng chung, có vòng đời riêng hoặc cần truy vấn độc lập. **Kết hợp có chủ đích** thường tốt hơn việc áp dụng một chiến lược duy nhất cho toàn bộ miền nghiệp vụ.

Khi lập trình Java với MongoDB, Redis, Cassandra hay Neo4j, hãy đưa quyết định này về câu hỏi có thể đo: **mỗi API sẽ dùng khóa nào, đọc bao nhiêu dữ liệu, đi qua bao nhiêu nút, ghi vào bao nhiêu đơn vị nhất quán, và phục hồi thế nào khi một bước thất bại?** Cấu trúc lưu trữ cần phục vụ các mẫu truy cập đó, đồng thời giữ đúng ý nghĩa nghiệp vụ của dữ liệu.
