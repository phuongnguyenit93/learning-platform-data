# Mô hình tài liệu: cấu trúc lồng nhau, nhúng và tham chiếu

## 1. Mô hình tài liệu giải quyết vấn đề gì?

Trong chương **Các mô hình dữ liệu** của học phần **DATABASE_FUNDAMENTALS**, mô hình tài liệu (*document model*) là một cách tổ chức dữ liệu phổ biến trong các hệ cơ sở dữ liệu phi quan hệ. Thay vì bắt đầu bằng nhiều bảng và hàng, hệ thống lưu các **tài liệu** (*document*) gồm những cặp tên trường – giá trị. Một tài liệu có thể chứa đối tượng con và mảng các phần tử.

Hãy hình dung màn hình chi tiết đơn hàng: người dùng muốn thấy thông tin đơn, địa chỉ nhận hàng và các sản phẩm đã mua. Nếu mô hình quan hệ thường lưu những thông tin này ở nhiều bảng liên kết bằng khóa, thì mô hình tài liệu có thể đặt những phần dữ liệu được đọc cùng nhau **bên trong một tài liệu đơn hàng**.

Cách tiếp cận này đặc biệt hữu ích khi các phần dữ liệu có quan hệ sở hữu rõ ràng, thường được đọc và cập nhật cùng nhau. Nhưng không có nghĩa mọi thứ đều nên nhúng: khách hàng, sản phẩm dùng chung hoặc danh sách tăng không giới hạn có thể phù hợp hơn với **tham chiếu**.

Sau bài này, người học có thể:

- Giải thích tài liệu, collection, đối tượng lồng nhau, mảng và trường định danh.
- Phân biệt **nhúng** (*embedding*) với **tham chiếu** (*referencing*) khi thể hiện quan hệ dữ liệu.
- Chọn cách tổ chức dữ liệu theo nhu cầu đọc/ghi, số lượng phần tử, vòng đời và tính nhất quán.
- Viết các ví dụ truy vấn, cập nhật đơn giản với dữ liệu lồng nhau.
- Nhận diện giới hạn của tài liệu lớn, dữ liệu trùng lặp và việc duy trì tham chiếu.

Ví dụ dùng cú pháp **MongoDB/mongosh** để minh họa. Ý tưởng thiết kế áp dụng rộng hơn cho nhiều cơ sở dữ liệu tài liệu, nhưng giới hạn kích thước, khả năng giao dịch, kiểm tra lược đồ và cú pháp truy vấn phải được xem theo từng DBMS.

## 2. Tài liệu, collection và cấu trúc lồng nhau

### 2.1. Tài liệu là gì?

Một tài liệu là một đơn vị dữ liệu có các trường, trong đó giá trị có thể là kiểu đơn giản hoặc cấu trúc phức hợp. Một hệ cơ sở dữ liệu tài liệu thường nhóm các tài liệu tương tự trong **collection** (tập hợp tài liệu).

Ví dụ một tài liệu khách hàng:

```javascript
{
  _id: "C001",
  fullName: "Nguyễn An",
  email: "an@example.com",
  contact: {
    phone: "0900000000",
    preferredChannel: "email"
  },
  addresses: [
    {
      label: "Nhà",
      city: "Đà Nẵng",
      street: "12 Lê Lợi"
    },
    {
      label: "Văn phòng",
      city: "Huế",
      street: "8 Trần Hưng Đạo"
    }
  ],
  active: true
}
```

Tài liệu trên có bốn dạng cấu trúc cần nhận ra:

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Trường định danh | `_id: "C001"` | Xác định duy nhất tài liệu trong collection. |
| Trường giá trị đơn | `fullName`, `email`, `active` | Chuỗi, số, boolean, thời gian… |
| **Đối tượng lồng nhau** | `contact: { ... }` | Gom các thuộc tính có cùng ý nghĩa thành một cấu trúc con. |
| **Mảng** | `addresses: [ ... ]` | Chứa nhiều giá trị hoặc đối tượng con, có thể thêm/bớt phần tử. |

Cách viết trên gần với JSON để dễ đọc. Trong MongoDB, tài liệu được lưu dưới dạng **BSON**, hỗ trợ các kiểu dữ liệu ngoài JSON thuần, chẳng hạn ngày giờ và ObjectId. Ví dụ trong `mongosh` có thể dùng `ISODate("2026-12-01T02:00:00Z")` cho thời điểm và `ObjectId(...)` cho định danh tự sinh. `_id` là trường bắt buộc đối với tài liệu được lưu; nếu không truyền, MongoDB thường tạo một ObjectId tự động.

**Cấu trúc lồng nhau** là đặc điểm về cách biểu diễn dữ liệu. **Nhúng** là quyết định thiết kế đặt thông tin của đối tượng phụ thuộc trực tiếp trong tài liệu cha. Hai khái niệm liên quan nhưng không đồng nghĩa: nhìn thấy một đối tượng con chưa đủ để kết luận cách lưu ấy phù hợp với nghiệp vụ.

### 2.2. Lược đồ linh hoạt có nghĩa là gì?

Hai tài liệu trong cùng collection có thể có tập trường khác nhau. Chẳng hạn một khách có `contact.phone`, khách khác chỉ có email. Điều này hỗ trợ dữ liệu có thuộc tính tùy chọn và thay đổi yêu cầu theo thời gian.

Tuy nhiên, **linh hoạt không có nghĩa là không cần lược đồ**. Ứng dụng vẫn cần biết trường nào bắt buộc, kiểu dữ liệu nào hợp lệ và trường nào có thể thiếu. MongoDB hỗ trợ kiểm tra lược đồ bằng validator, ví dụ `$jsonSchema`; ngoài ra còn cần kiểm tra tại lớp ứng dụng và chiến lược thay đổi cấu trúc dữ liệu khi phát hành phiên bản mới.

## 3. Nhúng: giữ dữ liệu liên quan trong cùng tài liệu

**Nhúng** (*embedding*) là lưu toàn bộ hoặc một phần thông tin của đối tượng con trong tài liệu cha. Một ví dụ tự nhiên là địa chỉ giao hàng **tại thời điểm đặt hàng** và các dòng sản phẩm của một đơn.

Giả sử hệ thống bán hàng có ba collection: `customers`, `products`, `orders`. Ta tạo hai tài liệu được tham chiếu trước:

```javascript
db.customers.insertOne({
  _id: "C001",
  fullName: "Nguyễn An",
  email: "an@example.com"
});

db.products.insertMany([
  {
    _id: "P101",
    name: "Bình giữ nhiệt",
    currentPriceVnd: 130000
  },
  {
    _id: "P102",
    name: "Sổ tay",
    currentPriceVnd: 45000
  }
]);
```

Sau đó tạo tài liệu đơn hàng:

```javascript
db.orders.insertOne({
  _id: "O5001",
  customerId: "C001",
  createdAt: ISODate("2026-12-01T02:00:00Z"),
  status: "PENDING",
  shippingAddress: {
    recipient: "Nguyễn An",
    city: "Đà Nẵng",
    street: "12 Lê Lợi"
  },
  items: [
    {
      productId: "P101",
      productName: "Bình giữ nhiệt",
      quantity: 2,
      unitPriceVnd: 120000
    },
    {
      productId: "P102",
      productName: "Sổ tay",
      quantity: 1,
      unitPriceVnd: 45000
    }
  ],
  itemsValueVnd: 285000
});
```

**Đọc cấu trúc tài liệu trên:**

- `orders` là collection; `O5001` là `_id` của đơn.
- `shippingAddress` là đối tượng **nhúng**. Nó lưu địa chỉ dùng cho chính đơn này.
- `items` là mảng các **dòng hàng nhúng**. Mỗi phần tử gồm sản phẩm, số lượng và đơn giá chốt.
- `customerId` và `items[].productId` là các **tham chiếu** đến tài liệu trong collection khác.
- `productName` và `unitPriceVnd` là **bản chụp dữ liệu tại thời điểm đặt**. Chúng vẫn có giá trị khi tên hoặc giá hiện tại trong `products` thay đổi.
- `itemsValueVnd` là giá trị **tính sẵn** từ các dòng: `2 × 120000 + 1 × 45000 = 285000` VND. Nếu lưu giá trị này, ứng dụng phải cập nhật nhất quán với `items`.

Sơ đồ sau chỉ rõ nơi dữ liệu được nhúng và nơi chỉ giữ ID tham chiếu:

```mermaid
flowchart LR
    O["orders / O5001"]
    A["shippingAddress<br/>Địa chỉ tại lúc đặt"]
    I["items[]<br/>Dòng hàng và giá chốt"]
    C["customers / C001"]
    P["products / P101, P102"]
    O -->|"nhúng"| A
    O -->|"nhúng"| I
    O -. "customerId: tham chiếu" .-> C
    I -. "productId: tham chiếu" .-> P
```

Điểm then chốt: **một tài liệu có thể kết hợp nhúng và tham chiếu**. Đây thường là cách thiết kế thực tế hơn việc cố nhúng hoặc tham chiếu tất cả.

### 3.1. Lợi ích của nhúng

1. **Đọc theo màn hình nghiệp vụ thuận tiện.** Mở đơn O5001 có ngay địa chỉ và các dòng hàng, không phải ghép từng dòng từ collection khác.
2. **Dữ liệu có tính cục bộ.** Những phần thuộc cùng một đơn nằm sát nhau về mặt mô hình và thường được xử lý chung.
3. **Thao tác cập nhật một tài liệu có tính nguyên tử** trong MongoDB: một lệnh thay đổi nhiều trường của cùng tài liệu được áp dụng trọn vẹn hoặc không áp dụng.
4. **Lưu ngữ cảnh lịch sử.** Thay đổi địa chỉ hiện tại của khách hay giá hiện tại của sản phẩm không tự động làm thay đổi thông tin của đơn cũ.

### 3.2. Chi phí của nhúng

- **Lặp dữ liệu:** tên sản phẩm hay địa chỉ có thể xuất hiện ở nhiều đơn. Đây có thể là bản chụp cần thiết, nhưng cũng có thể là dữ liệu thừa nếu yêu cầu phải luôn đồng bộ.
- **Tài liệu phình to:** mảng tăng liên tục, ví dụ mọi lượt xem, mọi bình luận hoặc mọi đơn trong suốt đời khách hàng, khiến tài liệu ngày càng lớn.
- **Ghi cạnh tranh:** nhiều tiến trình sửa cùng một tài liệu lớn có thể làm tăng xung đột hoặc tranh chấp tài nguyên.
- **Cập nhật lan rộng:** nếu nhúng thông tin dùng chung và muốn mọi bản sao đổi đồng loạt, phải cập nhật nhiều tài liệu.

Ví dụ, nhúng **toàn bộ lịch sử đơn hàng** vào một tài liệu khách hàng có vẻ tiện để xem khách đã mua gì. Nhưng một khách có thể có hàng chục nghìn đơn; mảng sẽ tăng mãi và việc cập nhật, phân trang, lưu trữ trở nên khó quản lý. Trong tình huống này, tạo tài liệu đơn riêng có `customerId` là lựa chọn vững hơn.

## 4. Tham chiếu: liên kết bằng định danh

**Tham chiếu** (*referencing*) là lưu ID của tài liệu khác, thay vì sao chép toàn bộ dữ liệu đó vào tài liệu hiện tại. Trong ví dụ:

```javascript
// Một đơn tham chiếu đến khách hàng:
{ _id: "O5001", customerId: "C001" }

// Một dòng hàng nhúng tham chiếu đến sản phẩm:
{ productId: "P101", quantity: 2, unitPriceVnd: 120000 }
```

`customerId` trỏ tới `customers._id`; `productId` trỏ tới `products._id`. Khi cần thông tin khách hàng mới nhất, ứng dụng có thể đọc `customers` theo ID; khi cần thông tin danh mục mới nhất, đọc `products`.

Trong MongoDB, **lưu một trường ID không tự tạo ràng buộc khóa ngoại như trong cơ sở dữ liệu quan hệ**. Nếu xóa khách C001, một đơn có `customerId: "C001"` có thể vẫn tồn tại. Muốn tránh tham chiếu mồ côi, ứng dụng cần quy tắc xóa/ẩn, kiểm tra nghiệp vụ, hoặc thực hiện các thay đổi liên quan trong giao dịch phù hợp.

### 4.1. Vì sao tham chiếu phù hợp với đối tượng dùng chung?

Sản phẩm P101 có thể xuất hiện trong hàng nghìn đơn. Nếu mọi đơn lưu toàn bộ mô tả, hình ảnh và tồn kho hiện tại của sản phẩm, dữ liệu bị lặp và thông tin hiện tại rất khó đồng bộ. Lưu `productId` giúp đọc thông tin chung từ một chỗ.

Nhưng khi tính số tiền của **đơn cũ**, không nên lấy `products.currentPriceVnd`: danh mục đã tăng lên 130.000 VND, trong khi khách mua P101 với giá chốt 120.000 VND. Vì vậy thiết kế kết hợp:

- **Tham chiếu `productId`** để biết sản phẩm nào được mua và tra cứu thông tin danh mục khi cần.
- **Nhúng `productName`, `unitPriceVnd`** vào dòng hàng để bảo toàn tên/giá theo giao dịch lịch sử.

Dữ liệu nhúng lúc này có ý nghĩa độc lập: **“ảnh chụp giao dịch”**, không phải một bản sao cần theo kịp danh mục mọi lúc.

### 4.2. Lợi ích và chi phí của tham chiếu

| Lợi ích | Chi phí cần tính |
| --- | --- |
| Tài liệu riêng gọn hơn; tránh nhúng mảng tăng vô hạn | Cần thêm truy vấn hoặc thao tác ghép khi muốn đọc nhiều đối tượng cùng lúc. |
| Thông tin dùng chung có nơi quản lý rõ ràng | Có thể phát sinh nhiều lần đọc giữa ứng dụng và DBMS. |
| Đối tượng có vòng đời độc lập, dễ cập nhật | Phải duy trì tính hợp lệ của ID tham chiếu bằng logic hoặc cơ chế riêng. |
| Phù hợp quan hệ nhiều-nhiều hoặc lượng phần tử rất lớn | Nếu nghiệp vụ phải cập nhật nhiều tài liệu đồng thời, cần giải quyết tính nhất quán giữa chúng. |

Không nên đánh đồng tham chiếu với khóa ngoại tự động, cũng không nên kết luận mô hình tài liệu “không có JOIN”. MongoDB có `$lookup` để ghép dữ liệu giữa các collection; điều khác biệt là cách thiết kế và thực thi phụ thuộc nhu cầu truy cập.

## 5. Chọn nhúng hay tham chiếu: bắt đầu từ cách ứng dụng dùng dữ liệu

Không có quy tắc “cứ quan hệ một-nhiều thì nhúng”. Hãy xét **cùng lúc** số lượng bản ghi, tần suất truy cập, vòng đời của dữ liệu, mức thay đổi và yêu cầu giao dịch.

| Câu hỏi thiết kế | Xu hướng **nhúng** | Xu hướng **tham chiếu** |
| --- | --- | --- |
| Quan hệ có bao nhiêu đối tượng con? | Một-đến-một hoặc một-đến-ít, số lượng có giới hạn dự đoán được | Một-đến-rất-nhiều, phát sinh liên tục hoặc có thể tăng không giới hạn |
| Có thường đọc cùng tài liệu cha? | Hầu như luôn đọc chung | Thường chỉ cần phần con riêng lẻ, lọc/phân trang độc lập |
| Đối tượng con có vòng đời độc lập? | Gắn chặt với đối tượng cha | Có thể tồn tại, được quản lý hoặc dùng chung riêng |
| Cần cập nhật cùng nhau? | Thường cập nhật như một đơn vị | Có các luồng cập nhật độc lập, nhiều nguồn ghi |
| Trường dữ liệu có thường đổi ở mọi nơi? | Bản chụp lịch sử được phép giữ nguyên | Cần một nguồn thông tin hiện tại để tránh đồng bộ nhiều bản sao |
| Kích thước/tranh chấp ghi? | Nhỏ, ổn định, ít người sửa đồng thời | Lớn, tăng nhanh hoặc được nhiều tiến trình cập nhật |

Một quy trình ra quyết định thực dụng:

1. **Vẽ các truy vấn quan trọng trước.** Ví dụ màn hình chi tiết đơn luôn cần dòng hàng; màn hình tìm khách cần email; báo cáo sản phẩm cần đơn và sản phẩm.
2. **Xác định ranh giới sở hữu.** Địa chỉ giao của một đơn thuộc về đơn; danh mục sản phẩm là đối tượng dùng chung.
3. **Ước lượng số phần tử tăng theo thời gian.** Một đơn thường có số dòng hữu hạn; lịch sử hoạt động của khách có thể tăng không có điểm dừng.
4. **Xác định điều gì phải nhất quán ngay trong một lần ghi.** Các trường của một đơn cần thay đổi cùng nhau; nhiều tài liệu khác nhau có thể cần giao dịch nhiều tài liệu.
5. **Chấp nhận giải pháp kết hợp.** Nhúng dữ liệu phục vụ đọc và lưu vết; tham chiếu đến thực thể dùng chung.
6. **Đo truy vấn thực tế.** Khi dữ liệu hoặc khối lượng thay đổi, dùng chỉ mục, truy vấn thử và số liệu hiệu năng để xem lại quyết định.

### Các tình huống điển hình

| Tình huống | Lựa chọn thường hợp lý | Lý do |
| --- | --- | --- |
| Hồ sơ người dùng có một cấu hình hiển thị | Nhúng `preferences` | Nhỏ, gắn chặt người dùng, thường đọc cùng hồ sơ. |
| Đơn hàng và địa chỉ nhận ở thời điểm đặt | Nhúng bản chụp `shippingAddress` | Không được đổi lịch sử khi khách sửa địa chỉ mặc định. |
| Đơn hàng và các dòng sản phẩm | Nhúng `items[]` nếu số dòng có giới hạn hợp lý | Được đọc chung và cần cập nhật theo đơn. |
| Đơn hàng và khách hàng | Tham chiếu `customerId` | Một khách có rất nhiều đơn; khách có vòng đời riêng. |
| Sản phẩm và hàng trăm nghìn đánh giá | Đánh giá thành tài liệu riêng tham chiếu `productId` | Số lượng tăng dài hạn, cần phân trang và kiểm duyệt độc lập. |
| Bài viết có rất ít thẻ phân loại | Có thể nhúng mảng tên thẻ | Nhỏ và thường đọc cùng bài; nếu thẻ là đối tượng dùng chung có metadata, cân nhắc tham chiếu. |

**Lưu ý về các giới hạn DBMS:** MongoDB có giới hạn kích thước một tài liệu BSON (thường là 16 MiB); ngay cả trước khi chạm giới hạn, mảng lớn vẫn có thể gây tải ghi và đọc không hợp lý. Vì vậy tránh thiết kế một tài liệu tăng vô hạn chỉ vì ban đầu chưa thấy lớn.

## 6. Truy vấn dữ liệu lồng nhau

Với tài liệu đơn O5001 đã chèn, có thể dùng dấu chấm (*dot notation*) để truy vấn trường bên trong đối tượng hoặc trong các phần tử của mảng.

### 6.1. Đọc theo trường của đối tượng lồng nhau

```javascript
// Tìm các đơn gửi đến Đà Nẵng.
db.orders.find({
  "shippingAddress.city": "Đà Nẵng"
});

// Lấy danh sách đơn của một khách, chọn các trường cần hiển thị.
db.orders.find(
  { customerId: "C001" },
  { _id: 1, createdAt: 1, status: 1, itemsValueVnd: 1 }
).sort({ createdAt: -1 });
```

Giá trị sau dấu chấm cho biết đường dẫn đến trường con; với `"shippingAddress.city"`, MongoDB không cần một collection địa chỉ riêng mới lọc được theo thành phố.

### 6.2. Tìm trong mảng và lưu ý về `$elemMatch`

```javascript
// Đơn có ít nhất một dòng hàng thuộc sản phẩm P101.
db.orders.find({
  "items.productId": "P101"
});

// Đơn có CÙNG MỘT dòng hàng vừa là P101 vừa có số lượng >= 2.
db.orders.find({
  items: {
    $elemMatch: {
      productId: "P101",
      quantity: { $gte: 2 }
    }
  }
});
```

Không nên viết hai điều kiện độc lập dưới dạng:

```javascript
db.orders.find({
  "items.productId": "P101",
  "items.quantity": { $gte: 2 }
});
```

Trong truy vấn cuối, điều kiện sản phẩm có thể đúng ở **phần tử mảng thứ nhất**, còn điều kiện số lượng đúng ở **phần tử khác**. Muốn buộc cả hai thuộc cùng một dòng hàng, dùng `$elemMatch`.

### 6.3. Ghép dữ liệu được tham chiếu

Khi cần tên khách mới nhất, có thể dùng `$lookup`:

```javascript
db.orders.aggregate([
  { $match: { _id: "O5001" } },
  {
    $lookup: {
      from: "customers",
      localField: "customerId",
      foreignField: "_id",
      as: "customer"
    }
  },
  { $unwind: "$customer" },
  {
    $project: {
      _id: 1,
      status: 1,
      "customer.fullName": 1
    }
  }
]);
```

`$lookup` lấy các tài liệu trong `customers` có `_id` khớp với `orders.customerId` rồi đưa kết quả vào mảng `customer`; `$unwind` biến mảng chứa một phần tử thành đối tượng để trình bày. Nếu không tìm thấy khách, `$unwind` theo cú pháp trên sẽ loại tài liệu đơn khỏi kết quả; đó là hành vi cần cân nhắc nếu hệ thống cho phép giữ đơn của khách đã bị xóa.

Tham chiếu cũng có thể được xử lý bằng hai truy vấn ở ứng dụng; dùng `$lookup` hay không phụ thuộc đặc điểm truy vấn và hiệu năng, chứ không phải quy tắc cố định.

## 7. Cập nhật tài liệu, tính nguyên tử và tính nhất quán

MongoDB bảo đảm **mỗi thao tác ghi lên một tài liệu là nguyên tử**, kể cả khi lệnh đó cập nhật nhiều trường trong tài liệu. Với đơn đang `PENDING`, có thể đánh dấu đã thanh toán và ghi thời gian trong cùng một thao tác:

```javascript
db.orders.updateOne(
  { _id: "O5001", status: "PENDING" },
  {
    $set: {
      status: "PAID",
      paidAt: ISODate("2026-12-01T02:15:00Z")
    }
  }
);
```

Bộ lọc `status: "PENDING"` giúp ngăn lệnh cập nhật lần hai khi đơn không còn chờ thanh toán. Ứng dụng phải kiểm tra `matchedCount` và `modifiedCount` để biết thao tác có thực sự được áp dụng hay không; với thanh toán thực tế còn cần xác minh sự kiện từ hệ thống thanh toán và chống xử lý lặp.

**Phạm vi nguyên tử phải hiểu chính xác:**

- Một `updateOne` thay đổi nhiều trường của **một tài liệu**: nguyên tử.
- Hai lệnh `updateOne` liên tiếp trên cùng tài liệu: **không tự động là một giao dịch nguyên tử** chung.
- Cập nhật đồng thời đơn hàng, tồn kho ở tài liệu sản phẩm và số dư ở tài liệu khác: cần giải pháp đảm bảo nhất quán giữa **nhiều tài liệu**; MongoDB có hỗ trợ giao dịch nhiều tài liệu trong môi trường triển khai phù hợp, nhưng giao dịch phải được thiết kế và sử dụng có chủ đích.

Điều này giúp giải thích vì sao đặt các trường phải cùng cập nhật trong một tài liệu có thể giảm độ phức tạp. Tuy nhiên **không nên gom dữ liệu của nhiều thực thể lớn vào một tài liệu chỉ để tránh giao dịch**: độ lớn, vòng đời và mức đồng thời có thể khiến chi phí lớn hơn lợi ích.

### Dữ liệu tính sẵn cần được bảo toàn thế nào?

Trường `itemsValueVnd` trong ví dụ là dữ liệu dư thừa có kiểm soát. Nếu thêm dòng hàng mới mà chỉ dùng `$push` vào `items` rồi quên cập nhật `itemsValueVnd`, báo cáo sẽ sai.

Có hai lựa chọn thiết kế thường gặp:

- **Tính khi đọc:** không lưu `itemsValueVnd`; tính từ `items[].quantity × items[].unitPriceVnd` khi cần. Ít nguy cơ lệch nhưng có chi phí tính toán.
- **Lưu giá trị tính sẵn:** đọc nhanh hơn, nhưng phải bảo đảm đồng bộ với `items` bằng một thao tác cập nhật nguyên tử hoặc quy trình kiểm soát nhất quán thích hợp.

Việc chọn phương án dựa trên tần suất đọc/ghi, độ lớn của mảng và yêu cầu độ chính xác, không đơn thuần là một quy tắc chuẩn hóa cứng nhắc.

## 8. Chỉ mục, lược đồ và vận hành trong mô hình tài liệu

### 8.1. Tạo chỉ mục cho đường truy cập thực tế

Dữ liệu lồng nhau vẫn có thể được đánh chỉ mục. Ví dụ:

```javascript
// Tìm đơn theo khách, mới nhất trước.
db.orders.createIndex({ customerId: 1, createdAt: -1 });

// Tìm đơn có chứa sản phẩm.
db.orders.createIndex({ "items.productId": 1 });

// Lọc theo thành phố giao hàng.
db.orders.createIndex({ "shippingAddress.city": 1 });
```

Chỉ mục trên `items.productId` là ví dụ **multikey index** khi trường chỉ mục chứa mảng; một tài liệu có nhiều giá trị mảng có thể đóng góp nhiều khóa vào chỉ mục. Chỉ mục hỗ trợ một số kiểu truy vấn, nhưng tiêu tốn bộ nhớ/lưu trữ và tăng chi phí ghi. Không nên tạo mọi chỉ mục có thể nghĩ đến; cần đánh giá truy vấn thực tế bằng công cụ phân tích kế hoạch như `explain()`.

Để giảm dữ liệu truyền và đọc không cần thiết, truy vấn có thể dùng **projection** chọn đúng các trường cần trả về. Nhưng projection không thay thế cho thiết kế tài liệu hợp lý nếu tài liệu có mảng lớn không giới hạn.

### 8.2. Kiểm soát cấu trúc dữ liệu

Việc một collection có thể chứa nhiều cấu trúc không có nghĩa ứng dụng nên chấp nhận bất kỳ dữ liệu nào. Ví dụ một schema validator đơn giản khi **tạo mới collection** `orders`:

```javascript
// Chỉ dùng khi collection "orders" chưa tồn tại.
db.createCollection("orders", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["customerId", "status", "items"],
      properties: {
        customerId: { bsonType: "string" },
        status: { enum: ["PENDING", "PAID", "CANCELLED"] },
        items: { bsonType: "array", minItems: 1 }
      }
    }
  }
});
```

Đoạn này minh họa việc yêu cầu một số trường bắt buộc và không cho đơn có mảng `items` rỗng. Nó **chưa** kiểm tra số lượng từng dòng, tổng tiền, khách có tồn tại hay không, hoặc trạng thái thanh toán có đủ chứng từ. Mô hình thực tế cần validator đầy đủ hơn và các quy tắc nghiệp vụ ở tầng phù hợp. Với collection đã tồn tại, việc thay đổi validator cần dùng cơ chế chỉnh sửa cấu hình collection thích hợp (chẳng hạn `collMod` trong MongoDB), không chạy lại `createCollection`.

### 8.3. Thay đổi lược đồ theo phiên bản

Giả sử phiên bản đầu chỉ có `shippingAddress.city` và `street`; sau này bổ sung `postalCode`. Một số tài liệu lịch sử có thể thiếu trường mới. Ứng dụng cần:

1. Quy định trường mới là tùy chọn hay bắt buộc cho **dữ liệu mới**.
2. Xử lý tài liệu cũ khi đọc (mặc định hợp lý hoặc hiển thị “chưa có”).
3. Khi cần, chạy quá trình chuyển đổi dữ liệu có kiểm soát, đánh giá tác động trước khi siết validator.
4. Cân nhắc `schemaVersion` trong tài liệu nếu có nhiều thay đổi phức tạp, để biết cách diễn giải từng phiên bản.

Không nên giả định tài liệu nào cũng có tất cả trường chỉ vì dữ liệu mẫu hôm nay có đủ. Một lược đồ linh hoạt đòi hỏi **kỷ luật về phiên bản và hợp đồng dữ liệu**.

### 8.4. Giới hạn quyền truy cập, sao lưu và quan sát dữ liệu

Đặt dữ liệu trong một tài liệu không làm mất yêu cầu phân quyền. Một truy vấn đọc đơn có thể trả cả địa chỉ, số điện thoại và thông tin mua sắm; ứng dụng cần kiểm tra chủ sở hữu đơn và chỉ trả những trường phù hợp với quyền người gọi. Các hệ thống còn cần sao lưu, phục hồi, theo dõi lỗi, và tránh đưa dữ liệu cá nhân không cần thiết vào log.

## 9. Đối chiếu với mô hình quan hệ

| Khía cạnh | Mô hình quan hệ | Mô hình tài liệu |
| --- | --- | --- |
| Đơn vị tổ chức cơ bản | Bảng, hàng, cột | Collection, tài liệu, trường |
| Dữ liệu nhiều cấp | Thường biểu diễn qua nhiều bảng và khóa ngoại | Có thể biểu diễn trực tiếp bằng đối tượng/mảng lồng nhau |
| Kết hợp dữ liệu | `JOIN` theo khóa | Nhúng để đọc cùng, tham chiếu và có thể `$lookup`/nhiều truy vấn |
| Toàn vẹn tham chiếu | Có cơ chế FK khai báo trong DBMS quan hệ phổ biến | ID tham chiếu thông thường không có FK tự động trong MongoDB |
| Lược đồ | Thường được khai báo chặt ở cấp bảng | Có thể linh hoạt giữa tài liệu, đồng thời hỗ trợ validator |
| Phạm vi giao dịch | Nhiều DBMS quan hệ hỗ trợ giao dịch nhiều hàng/bảng | MongoDB ghi nguyên tử một tài liệu và cũng hỗ trợ giao dịch nhiều tài liệu |
| Thiết kế theo truy vấn | Chuẩn hóa thường là điểm khởi đầu; tối ưu thêm khi cần | Cân nhắc nhúng/tham chiếu sớm theo mẫu đọc/ghi và ranh giới tài liệu |

**Không có sự đối lập tuyệt đối.** Một DBMS quan hệ có thể hỗ trợ cột JSON; một DBMS tài liệu có thể ghép dữ liệu, kiểm tra lược đồ và chạy giao dịch. Quyết định chọn công nghệ phải dựa vào yêu cầu toàn vẹn, mẫu truy cập, quy mô, khả năng vận hành và kỹ năng của đội ngũ. Nhiều hệ thống kết hợp các mô hình dữ liệu khác nhau cho những nhu cầu khác nhau.

## 10. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Nhúng tất cả đơn vào một tài liệu khách | Tài liệu tăng không giới hạn, khó phân trang và cập nhật | Tạo tài liệu đơn riêng và lưu `customerId`. |
| Tham chiếu cho mọi trường, kể cả địa chỉ chốt của đơn | Cần nhiều lần đọc; cập nhật địa chỉ hiện tại có thể làm mất lịch sử nếu không có bản chụp | Nhúng địa chỉ giao tại thời điểm đặt. |
| Sao chép giá hiện tại nhưng dùng để tính đơn cũ | Báo cáo quá khứ thay đổi khi bảng giá đổi | Lưu `unitPriceVnd` chốt khi đặt và phân biệt với giá danh mục hiện tại. |
| Cho rằng ID tham chiếu tương đương FK | Có thể xuất hiện tham chiếu không tìm thấy | Thiết kế chính sách xóa và kiểm tra liên kết. |
| Cho rằng hai lệnh cập nhật tài liệu là một giao dịch | Thất bại giữa hai lệnh để lại dữ liệu chưa đồng bộ | Gộp cập nhật vào một thao tác nguyên tử khi phù hợp, hoặc dùng giao dịch. |
| Lưu tổng tính sẵn nhưng không đồng bộ khi sửa dòng | Tổng tiền và chi tiết mâu thuẫn | Tính lúc đọc hoặc cập nhật có kiểm soát. |
| Bỏ qua giới hạn mảng/tài liệu | Truy vấn chậm, tài liệu phình, khó mở rộng | Giới hạn số phần tử nhúng hoặc tách các phần tử thành tài liệu riêng. |
| Coi “schema linh hoạt” là không cần kiểm tra | Dữ liệu sai kiểu và thiếu trường khó xử lý | Dùng validation, hợp đồng dữ liệu, chiến lược nâng cấp phiên bản. |

## 11. Bài tập vận dụng

**Tình huống A — Ứng dụng học trực tuyến:** Mỗi khóa học có tiêu đề, cấu hình hiển thị, danh sách bài học và hàng trăm nghìn lượt học của người dùng. Bạn sẽ lưu phần nào dưới dạng nhúng, phần nào dưới dạng tham chiếu? Vì sao?

**Tình huống B — Mạng xã hội:** Mỗi bài đăng có thể có một triệu bình luận. Ban đầu người thiết kế lưu `comments: [ ... ]` trong tài liệu bài đăng. Rủi ro lớn nhất là gì? Thiết kế lại thế nào để vẫn lấy được bình luận của một bài theo thứ tự mới nhất?

**Tình huống C — Đơn hàng:** Sau khi đặt, khách đổi địa chỉ mặc định. Hệ thống có nên sửa `orders.shippingAddress` của các đơn cũ không? Nếu người quản lý muốn xem email khách hiện tại thì đọc từ đâu?

**Tình huống D — Truy vấn mảng:** Cần tìm các đơn có cùng một dòng hàng với `productId = "P101"` và `quantity >= 2`. Vì sao không đủ dùng hai điều kiện đường dẫn độc lập trên mảng?

### Gợi ý trả lời

- **A:** Nhúng cấu hình nhỏ vào tài liệu khóa học. Danh sách bài học có thể nhúng nếu số lượng có giới hạn, vòng đời gắn chặt và thường đọc cùng khóa; nếu mỗi bài có nội dung lớn, chỉnh sửa riêng hoặc tái sử dụng, lưu tài liệu bài học riêng tham chiếu `courseId`. Lượt học tăng liên tục, gắn với nhiều người dùng nên thường lưu từng sự kiện/tiến độ riêng kèm `courseId`, `userId`.
- **B:** Mảng không giới hạn làm tài liệu phình lớn và tranh chấp ghi; lưu bình luận thành các tài liệu riêng có `postId`, `createdAt`, đánh chỉ mục thích hợp, truy vấn và phân trang theo bài đăng.
- **C:** Không sửa bản chụp địa chỉ của đơn cũ; địa chỉ đó chứng minh nơi giao tại thời điểm đặt. Email mới nhất thuộc tài liệu khách và được tra cứu qua `customerId` khi cần.
- **D:** Hai điều kiện trên đường dẫn mảng có thể khớp hai phần tử khác nhau; dùng `$elemMatch` để bắt buộc các điều kiện thuộc **cùng một** dòng hàng.

## 12. Ghi nhớ

**Tài liệu là ranh giới thiết kế quan trọng** trong mô hình document: đối tượng con và mảng cho phép biểu diễn dữ liệu nhiều cấp ngay trong một đơn vị; nhúng giúp đọc và thay đổi dữ liệu gắn bó với nhau; tham chiếu giúp quản lý các thực thể lớn, dùng chung hoặc có vòng đời độc lập.

Khi thiết kế, đừng chỉ hỏi “có quan hệ một-nhiều hay không”. Hãy hỏi: **dữ liệu được đọc cùng nhau đến mức nào, thay đổi cùng nhau ra sao, tăng lớn đến đâu, cần giữ lịch sử gì và ràng buộc nhất quán ở phạm vi nào?** Từ các câu trả lời đó, chọn nhúng, tham chiếu hoặc kết hợp cả hai. Đây là nền tảng để học sâu hơn về mô hình quan hệ/phi quan hệ, khóa và ràng buộc, giao dịch, chỉ mục, truy vấn và vận hành cơ sở dữ liệu.
