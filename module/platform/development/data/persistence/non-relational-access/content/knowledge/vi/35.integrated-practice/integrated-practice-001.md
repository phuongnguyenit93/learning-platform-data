# Phân tích mẫu truy cập của danh mục sản phẩm, đơn hàng và quan hệ khách hàng

Chọn cơ sở dữ liệu NoSQL bắt đầu từ câu hỏi ứng dụng phải trả lời, cách dữ liệu thay đổi và điều gì không được phép sai. Một danh mục sản phẩm có thể hợp với document, một thẻ sản phẩm được đọc liên tục có thể hưởng lợi từ cache key-value, lịch sử đơn hàng có thể cần một bảng wide-column theo khách hàng, còn truy vấn nhiều bước quan hệ có thể phù hợp với graph. Tuy nhiên, tên của thực thể không đủ để quyết định công nghệ.

Bài thực hành này phân tích một cửa hàng trực tuyến có ứng dụng Java. Mục tiêu là chuyển yêu cầu sản phẩm thành hợp đồng truy cập dữ liệu, từ đó quyết định khi nào dùng MongoDB, Redis, Cassandra và Neo4j. Thiết kế tham chiếu dùng MongoDB giữ dữ liệu nghiệp vụ gốc; các kho còn lại phục vụ những nhu cầu đọc cụ thể. Đây là một phương án để so sánh và thực hành, không phải yêu cầu mọi hệ thống thương mại đều phải vận hành bốn cơ sở dữ liệu.

Sau bài học, bạn cần có khả năng:

- Mô tả mỗi thao tác bằng khóa, bộ lọc, thứ tự, kích thước kết quả và yêu cầu mới nhất của dữ liệu.
- Phân biệt dữ liệu gốc với bản sao dành cho truy vấn; xác định nơi thực thi bất biến nghiệp vụ.
- Thiết kế chỉ mục MongoDB, khóa Redis, partition Cassandra và quan hệ Neo4j từ cùng một bộ yêu cầu.
- Giải thích hành vi khi timeout, ghi trùng, sự kiện đến muộn hoặc một kho đọc ngừng hoạt động.
- Chọn driver Java và ranh giới giao dịch phù hợp với từng mô hình.

## 1. Tình huống và giới hạn nghiệp vụ

Cửa hàng phục vụ nhiều đơn vị kinh doanh, được phân biệt bằng `tenantId`. Khách hàng xem sản phẩm trong một danh mục, mở trang chi tiết, đặt hàng, xem đơn cũ và theo dõi những khách hàng có hồ sơ công khai. Hệ thống có thể gợi ý khách hàng ở khoảng cách hai bước trong mạng theo dõi.

Phạm vi bài thực hành gồm:

| Nhóm dữ liệu | Dữ kiện cần quản lý | Đặc điểm quan trọng |
|---|---|---|
| Danh mục sản phẩm | Tên, danh mục chính, trạng thái bán, thuộc tính, giá và phiên bản chào bán | Đọc nhiều; thuộc tính có thể khác nhau giữa loại sản phẩm |
| Tồn kho | Số lượng có thể bán và số lượng đã giữ | Ghi cạnh tranh; không được giữ vượt số lượng có thể bán |
| Đơn hàng | Khách hàng, các dòng hàng, giá đã chấp nhận, trạng thái và thời điểm tạo | Cần chống tạo trùng; lịch sử giá phải ổn định |
| Khách hàng | Định danh, hồ sơ công khai và trạng thái tài khoản | Có yêu cầu kiểm soát quyền truy cập |
| Quan hệ | Khách hàng A theo dõi B; quan hệ chặn được quản lý riêng | Có hướng; có thể tạo, hủy và duyệt qua nhiều bước |

Thanh toán là quy trình bất đồng bộ bên ngoài giao dịch tạo đơn. Đơn mới ở trạng thái `PENDING_PAYMENT` và giữ tồn kho trong một khoảng thời gian nghiệp vụ quy định. Thanh toán thất bại hoặc hết hạn cần một bước chuyển trạng thái hoàn lại phần tồn kho đã giữ. Một giao dịch MongoDB không thể bao gồm lời gọi nhà cung cấp thanh toán.

Mỗi tenant dùng một loại tiền cho một chào bán tại một thời điểm. Giá được biểu diễn bằng số nguyên theo đơn vị tiền nhỏ nhất, ví dụ `priceMinor`, kèm `currency`. Không so sánh hoặc sắp xếp trực tiếp giá của các đồng tiền khác nhau. Phép nhân số lượng với đơn giá và phép cộng tổng cần kiểm tra tràn số.

## 2. Từ màn hình thành hợp đồng truy cập

Yêu cầu “cần quản lý sản phẩm” quá rộng để thiết kế. Hãy viết lại thành các thao tác có thể đo và kiểm thử.

Một mẫu truy cập tối thiểu có dạng:

```text
Tên thao tác:
Người gọi và phạm vi tenant:
Khóa hoặc điểm bắt đầu:
Bộ lọc:
Thứ tự:
Số bản ghi tối đa:
Tần suất và mức đồng thời:
Yêu cầu mới nhất của dữ liệu:
Bất biến khi ghi:
Hành vi khi không tìm thấy, timeout hoặc thử lại:
```

Ví dụ, “xem danh mục” trở thành:

```text
Tên: listActiveProductsByCategory
Phạm vi: một tenant, một danh mục chính, một currency
Bộ lọc: status = ACTIVE
Thứ tự: priceMinor tăng dần, _id tăng dần để phá hòa
Kết quả: tối đa 24 thẻ sản phẩm mỗi lần
Phân trang: cursor chứa giá và _id cuối trang
Nhất quán: chấp nhận danh sách thay đổi trong khi người dùng duyệt
Ghi chú: trang thanh toán phải xác minh lại giá và tình trạng bán
```

Con số 24 là quyết định giao diện trong bài thực hành, không phải giới hạn của MongoDB. Tương tự, mục tiêu độ trễ, tải và độ trễ đồng bộ phải được nhóm sản phẩm cùng nhóm vận hành xác định, thay vì được suy ra từ tên công nghệ.

### Ma trận truy cập ban đầu

| Mã | Thao tác | Điểm bắt đầu và thứ tự | Yêu cầu đúng đắn | Ứng viên |
|---|---|---|---|---|
| C1 | Lấy chi tiết một sản phẩm | `tenantId + productId` | Có thể cache thông tin hiển thị; thanh toán phải đọc lại dữ liệu gốc | MongoDB; Redis làm cache |
| C2 | Liệt kê sản phẩm đang bán | Tenant, danh mục chính, tiền tệ; giá và ID tăng dần | Phân trang ổn định khi giá bằng nhau; không yêu cầu ảnh chụp toàn bộ phiên duyệt | MongoDB với chỉ mục phù hợp |
| C3 | Thay đổi một chào bán | Product ID và phiên bản kỳ vọng | Phát hiện cập nhật cạnh tranh | MongoDB với điều kiện phiên bản |
| O1 | Tạo đơn và giữ tồn kho | Khách hàng, khóa yêu cầu, các dòng hàng | Chống tạo trùng; không giữ quá tồn kho; tất cả dòng thành công hoặc cùng thất bại | Giao dịch MongoDB |
| O2 | Xem một đơn cụ thể | Tenant, order ID, người được phép xem | Trạng thái nghiệp vụ chính xác tại thời điểm đọc | MongoDB |
| O3 | Xem lịch sử đơn của khách | Tenant, customer ID; mới trước | Có thể chấp nhận bản chiếu cập nhật chậm theo ngưỡng đã thống nhất | MongoDB ban đầu; Cassandra khi có căn cứ |
| O4 | Đổi trạng thái đơn | Order ID, trạng thái và phiên bản kỳ vọng | Chỉ cho phép chuyển trạng thái hợp lệ; chống xử lý lặp | MongoDB |
| R1 | Theo dõi hoặc hủy theo dõi | Tenant, người theo dõi, người được theo dõi | Một quan hệ có hướng hợp lệ cho một cặp; kiểm tra quyền tại nguồn | MongoDB giữ dữ liệu gốc |
| R2 | Liệt kê người đang theo dõi | Tenant và customer ID | Có giới hạn kết quả; có thể đọc bản chiếu | MongoDB hoặc Neo4j |
| R3 | Gợi ý khách hàng hai bước | Tenant và customer ID; đường đi tối đa hai cạnh | Loại chính mình, người đã theo dõi; kiểm tra quy tắc hiển thị | Neo4j nếu việc duyệt graph mang lại lợi ích |

Ma trận này cho thấy một thực thể có thể xuất hiện trong nhiều mô hình. Đơn hàng là document khi cần lưu trọn ảnh chụp đặt hàng, đồng thời là một hàng trong bảng phục vụ lịch sử theo khách. Hai biểu diễn phục vụ hai câu hỏi khác nhau.

## 3. Đặt bất biến trước khi chọn kho dữ liệu

Bất biến là điều phải đúng kể cả khi nhiều yêu cầu chạy đồng thời hoặc một kết nối bị ngắt.

### 3.1. Bất biến của đơn hàng

1. Mỗi cặp `(tenantId, customerId, requestId)` chỉ tạo một đơn.
2. Dùng lại cùng `requestId` với nội dung khác phải bị từ chối, không trả một kết quả thành công gây hiểu nhầm.
3. Giá trên đơn là ảnh chụp giá được khách chấp nhận tại thời điểm đặt, không được tra ngược từ sản phẩm hiện tại để hiển thị lịch sử.
4. Một yêu cầu giữ hàng phải kiểm tra và cập nhật tồn kho bằng thao tác có điều kiện, không tách thành “đọc còn hàng” rồi “trừ sau”.
5. Tạo đơn và tạo sự kiện cho đơn phải cùng thành công trong nguồn dữ liệu gốc.
6. Hoàn tồn kho do hủy hoặc hết hạn chỉ được thực hiện một lần cho lần giữ hàng tương ứng.

Khóa `requestId` cần tồn tại đủ lâu để đáp ứng thời hạn thử lại của nghiệp vụ. Xóa bản ghi chống trùng quá sớm có thể biến một yêu cầu đến muộn thành đơn mới.

### 3.2. Bất biến của quan hệ khách hàng

- Cặp theo dõi có hướng: A theo dõi B không suy ra B theo dõi A.
- Không cho tạo quan hệ xuyên tenant hoặc theo dõi chính mình nếu nghiệp vụ cấm.
- Một cặp không có nhiều quan hệ đang hoạt động.
- Thao tác chặn hoặc thay đổi quyền riêng tư phải được kiểm tra ở nguồn có thẩm quyền khi thực hiện hành động nhạy cảm.

Một graph phục vụ gợi ý có thể chậm hơn nguồn dữ liệu. Vì vậy, kết quả gợi ý không tự trở thành bằng chứng rằng người dùng có quyền xem hồ sơ riêng tư hay thực hiện một thao tác.

## 4. Xác định dữ liệu gốc và các bản chiếu

Thiết kế tham chiếu phân vai như sau:

| Kho | Vai trò trong bài thực hành | Có thể dựng lại từ nguồn? |
|---|---|---|
| MongoDB | Nguồn cho sản phẩm, tồn kho, đơn, tài khoản và quan hệ nghiệp vụ; lưu outbox | Cần chính sách sao lưu và phục hồi riêng |
| Redis | Cache thẻ hoặc chi tiết sản phẩm | Có, từ MongoDB |
| Cassandra | Bản chiếu lịch sử đơn theo khách và khoảng thời gian | Có, nếu còn đủ dữ liệu nguồn và cơ chế phát lại |
| Neo4j | Bản chiếu graph theo dõi để duyệt quan hệ | Có, từ trạng thái hoặc sự kiện quan hệ ở MongoDB |

“Có thể dựng lại” chỉ đúng nếu nhóm đã giữ đủ dữ liệu nguồn, xử lý được việc xóa dữ liệu và đã thử quy trình dựng lại. Không nên xem đây là một đặc tính tự có của cache hoặc bản chiếu.

```mermaid
flowchart LR
    J[Ứng dụng Java] --> M[(MongoDB: dữ liệu gốc)]
    M --> O[Outbox relay]
    O --> B[Luồng sự kiện]
    B --> RC[Cache invalidator]
    B --> CP[Order projector]
    B --> GP[Relationship projector]
    RC --> R[(Redis)]
    CP --> C[(Cassandra)]
    GP --> N[(Neo4j)]
    J --> R
    J --> C
    J --> N
```

Sơ đồ không có nghĩa rằng request tạo đơn phải chờ cả bốn kho trả lời. Kết quả nghiệp vụ được quyết định bởi giao dịch tại nguồn. Các bản chiếu cập nhật sau đó, với trạng thái và độ trễ có thể quan sát được.

Trong một hệ thống nhỏ, phương án khởi đầu hợp lý có thể chỉ dùng MongoDB cho cả ba nhóm dữ liệu. Redis, Cassandra hoặc Neo4j được thêm khi mẫu truy cập, độ trễ hoặc khả năng biểu diễn truy vấn tạo ra lợi ích đo được so với chi phí vận hành.

## 5. Danh mục sản phẩm: document và key-value

### 5.1. Document theo ranh giới đọc và cập nhật

Một sản phẩm có thể được biểu diễn như sau; đây là JSON minh họa, không phải quy ước bắt buộc cho kiểu ID trong driver:

```json
{
  "_id": "p-101",
  "tenantId": "shop-a",
  "primaryCategoryId": "keyboard",
  "name": "Bàn phím K1",
  "status": "ACTIVE",
  "offerVersion": 7,
  "currency": "VND",
  "priceMinor": 1250000,
  "attributes": {
    "layout": "75%",
    "connection": ["usb", "bluetooth"]
  }
}
```

Nhúng các thuộc tính thường được đọc cùng sản phẩm giúp thao tác C1 lấy đủ thông tin bằng một lần đọc. Không nhúng toàn bộ đơn hàng hoặc mọi khách từng mua vào document sản phẩm: những danh sách đó tăng không giới hạn và có nhịp cập nhật khác nhau.

Tồn kho được tách thành document riêng theo SKU và địa điểm tồn kho nếu nghiệp vụ có nhiều kho. Trong bài thực hành đơn giản, một sản phẩm có một bản ghi tồn kho. Khi mở rộng sang biến thể hoặc nhiều kho, khóa giữ hàng phải theo đúng đơn vị tồn kho, không chỉ theo product ID.

### 5.2. Chỉ mục phải khớp bộ lọc và thứ tự

Với C2, giả sử `primaryCategoryId` là trường đơn trị, một chỉ mục ứng viên là:

```javascript
db.products.createIndex({
  tenantId: 1,
  primaryCategoryId: 1,
  status: 1,
  currency: 1,
  priceMinor: 1,
  _id: 1
})
```

Truy vấn trang tiếp theo dùng cùng các điều kiện bằng nhau và cùng thứ tự:

```javascript
db.products.find({
  tenantId: "shop-a",
  primaryCategoryId: "keyboard",
  status: "ACTIVE",
  currency: "VND",
  $or: [
    { priceMinor: { $gt: 1250000 } },
    { priceMinor: 1250000, _id: { $gt: "p-101" } }
  ]
})
.sort({ priceMinor: 1, _id: 1 })
.limit(24)
```

Trang đầu bỏ điều kiện cursor. Cursor nên gắn với tenant, danh mục, tiền tệ và thứ tự đã dùng; máy chủ kiểm tra hoặc ký cursor để tránh dùng lại với một truy vấn khác. Kiểu `_id` và quy tắc so sánh phải nhất quán giữa dữ liệu lưu, cursor và driver.

Keyset pagination tránh phải bỏ qua một lượng lớn bản ghi như phân trang theo offset sâu. Nó không tạo ảnh chụp cố định cho toàn bộ phiên duyệt: khi giá sản phẩm thay đổi, sản phẩm có thể dịch chuyển qua ranh giới trang. Hợp đồng C2 đã chấp nhận đặc điểm này. Nếu cần xuất báo cáo trên một tập cố định, phải thiết kế quy trình xuất với ngữ nghĩa ảnh chụp riêng.

Không tạo chỉ mục cho mọi thuộc tính trong `attributes` chỉ vì chúng tồn tại. Mỗi lựa chọn lọc hoặc sắp xếp mới cần được đối chiếu với tải ghi, dung lượng chỉ mục và kế hoạch thực thi. Truy vấn cùng danh mục nhưng sắp xếp theo thời điểm cập nhật có thể cần một chỉ mục khác.

### 5.3. Redis dùng cho một giá trị đã biết khóa

Redis phù hợp với câu hỏi “lấy thẻ sản phẩm này”, khi ứng dụng biết khóa và muốn tránh lặp lại phép dựng thẻ tốn kém.

```text
Key: catalog:card:v1:{shop-a:p-101}
Value: JSON chứa name, priceMinor, currency, offerVersion, imageUrl
Expiry: do hợp đồng độ cũ và khả năng chịu tải nguồn quyết định
```

`v1` trong tên khóa là phiên bản cấu trúc cache; `offerVersion` trong giá trị là phiên bản nghiệp vụ. Hai trường này không thay thế nhau. Phần trong dấu ngoặc nhọn có ý nghĩa hash tag khi dùng Redis Cluster; chỉ nên dùng khi đã chủ động thiết kế cách phân phối khóa.

Luồng cache-aside:

1. Đọc khóa Redis.
2. Nếu có, trả thẻ hiển thị theo hợp đồng chấp nhận dữ liệu cũ.
3. Nếu không có, đọc MongoDB, tạo thẻ và ghi cache với thời hạn.
4. Khi sản phẩm thay đổi, sự kiện outbox khiến consumer xóa hoặc làm mới khóa.

Xóa cache sau cập nhật không loại bỏ mọi cuộc đua. Một request có thể đọc dữ liệu cũ trước khi giao dịch cập nhật hoàn tất, rồi ghi lại cache sau lần xóa. TTL giúp giới hạn tác động trong điều kiện vận hành bình thường; luồng làm mới và vô hiệu hóa cần được thiết kế nếu có yêu cầu mạnh hơn. Luôn kiểm tra lại giá và khả năng bán khi đặt đơn.

Với khóa nóng vừa hết hạn, cần hạn chế nhiều request cùng truy cập nguồn bằng cơ chế gộp các lần nạp trong ứng dụng, thời hạn có độ lệch ngẫu nhiên và giới hạn đồng thời. Nếu có nhiều instance, một cơ chế đồng bộ chỉ trong tiến trình không bảo đảm gộp trên toàn cụm. Khi Redis lỗi, phải cân nhắc ngân sách tải MongoDB; bỏ qua cache không có nghĩa nguồn chịu được vô hạn request.

Redis không thay thế chỉ mục MongoDB cho mọi bộ lọc danh mục. Cũng không dùng giá trị tồn kho trong cache để quyết định giữ hàng.

## 6. Đơn hàng: ảnh chụp nghiệp vụ và giao dịch tại nguồn

### 6.1. Nhúng dữ liệu cần giữ nguyên theo thời gian

```json
{
  "_id": "o-9001",
  "tenantId": "shop-a",
  "customerId": "c-12",
  "requestId": "checkout-83",
  "requestFingerprint": "hash-of-normalized-request",
  "createdAt": "2026-11-29T03:00:00Z",
  "status": "PENDING_PAYMENT",
  "version": 1,
  "currency": "VND",
  "totalMinor": 2500000,
  "lines": [
    {
      "productId": "p-101",
      "nameAtPurchase": "Bàn phím K1",
      "acceptedOfferVersion": 7,
      "unitPriceMinor": 1250000,
      "quantity": 2
    }
  ]
}
```

Tên, giá và phiên bản chào bán trên dòng đơn là ảnh chụp nghiệp vụ. Product ID vẫn được giữ để truy vết, nhưng thay đổi tên hoặc giá của sản phẩm sau này không sửa lịch sử đơn.

Giới hạn số dòng mỗi đơn là một phần hợp đồng đầu vào. Không để document hoặc giao dịch phát triển không giới hạn. Thông tin vận chuyển, thanh toán và dữ liệu cá nhân cần có chính sách truy cập, lưu giữ và xóa riêng.

Khóa chống trùng được bảo vệ ở cơ sở dữ liệu:

```javascript
db.orders.createIndex(
  { tenantId: 1, customerId: 1, requestId: 1 },
  { unique: true }
)
```

Thiết kế chỉ mục này phải được xem xét lại cùng shard key nếu collection được sharding, vì ràng buộc unique trên collection sharded có các điều kiện liên quan đến shard key. Không nên chờ đến lúc chuyển cụm mới phát hiện cách đặt khóa không giữ được bất biến cần thiết.

### 6.2. Trình tự tạo đơn

Ứng dụng chuẩn hóa các dòng trùng sản phẩm, kiểm tra số lượng dương, giới hạn kích thước request và tính dấu vân tay nội dung theo cách ổn định. Không dùng trực tiếp chuỗi JSON tùy ý có thể đổi thứ tự trường để làm hợp đồng chống trùng.

Trong một giao dịch MongoDB được cấu hình phù hợp với yêu cầu độ bền và nhất quán:

1. Tìm đơn theo khóa chống trùng. Nếu có và dấu vân tay khớp, trả lại đơn đó; nếu không khớp, trả lỗi xung đột.
2. Đọc các chào bán có thẩm quyền và kiểm tra trạng thái, tiền tệ, phiên bản giá mà khách đã chấp nhận.
3. Với từng đơn vị tồn kho, cập nhật có điều kiện `available >= quantity`, giảm `available` và tăng `reserved`. Nếu không cập nhật được, hủy toàn bộ giao dịch.
4. Tạo đơn với ảnh chụp các dòng hàng, tổng tiền và trạng thái ban đầu.
5. Tạo một sự kiện outbox có `eventId`, `orderId` và `aggregateVersion`.
6. Commit giao dịch, sau đó mới trả thành công.

Một cập nhật tồn kho đơn lẻ có thể có hình dạng:

```javascript
db.inventory.updateOne(
  {
    tenantId: "shop-a",
    productId: "p-101",
    available: { $gte: 2 }
  },
  { $inc: { available: -2, reserved: 2 } },
  { session: checkoutSession }
)
```

Ứng dụng kiểm tra số bản ghi khớp/cập nhật và xử lý thất bại trong cùng ranh giới giao dịch. Đoạn lệnh này chỉ minh họa một bước; nó chưa phải một quy trình đặt đơn hoàn chỉnh.

Hợp đồng giá trong bài là giá tại ảnh chụp giao dịch đã được xác minh khớp phiên bản khách gửi. Nếu nghiệp vụ yêu cầu giá không được đổi đồng thời với việc đặt đơn, cần cơ chế mạnh hơn, chẳng hạn chào giá bất biến có thời hạn hoặc phối hợp ghi có điều kiện trên phiên bản chào bán. Một lần đọc giá không tự khóa mọi lần sửa giá sau đó.

Khi hai request cùng khóa chống trùng chạy cạnh tranh, chỉ mục unique là lớp bảo vệ cuối cùng. Nhánh gặp xung đột phải tra lại kết quả đã commit hoặc thử lại theo ngữ nghĩa lỗi, không được tạo một request ID mới để lách xung đột.

### 6.3. Không đưa tác dụng phụ bên ngoài vào callback có thể chạy lại

Driver có thể hỗ trợ chạy lại giao dịch hoặc commit theo nhãn lỗi. Callback giao dịch cần chịu được việc thực thi lại: không gửi email, gọi thanh toán hay phát sự kiện trực tiếp ra hệ thống bên ngoài trong callback.

Outbox giải quyết việc lưu thay đổi nghiệp vụ và ý định phát sự kiện trong cùng một nguồn giao dịch. Relay vẫn có thể phát trùng nếu đã gửi sự kiện rồi bị ngắt trước khi đánh dấu hoàn tất. Vì vậy, consumer phải xử lý lặp an toàn; outbox không biến toàn bộ đường đi thành xử lý đúng một lần.

## 7. Lịch sử đơn hàng: khi nào cần wide-column

Trước tiên, O3 có thể được phục vụ bằng chỉ mục MongoDB:

```javascript
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  createdAt: -1,
  _id: -1
})
```

Nếu dữ liệu và tải lịch sử tăng lớn, truy vấn luôn bắt đầu từ một khách hàng, còn nhóm vận hành đã sẵn sàng cho một kho khác, có thể đánh giá Cassandra như một bản chiếu dành riêng cho O3.

### 7.1. Thiết kế bảng theo câu hỏi

```sql
CREATE TABLE orders_by_customer_month (
    tenant_id text,
    customer_id text,
    month_bucket text,
    created_at timestamp,
    order_id text,
    status text,
    total_minor bigint,
    currency text,
    source_version bigint,
    PRIMARY KEY (
        (tenant_id, customer_id, month_bucket),
        created_at, order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
```

Partition key là tenant, khách hàng và tháng UTC của thời điểm tạo đơn. Trong một partition, clustering key hỗ trợ đọc đơn mới trước và có khóa phá hòa. `created_at` cùng `order_id` của một đơn phải bất biến để các sự kiện cập nhật luôn tìm lại đúng hàng.

```sql
SELECT created_at, order_id, status, total_minor, currency
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
LIMIT ?;
```

Ứng dụng đọc các bucket từ mới đến cũ cho đến khi đủ trang hoặc hết dữ liệu. Cursor cần giữ trạng thái bucket và tiến độ đọc bên trong bucket. Nếu dùng paging state của driver, phải xem nó là dữ liệu riêng của máy chủ, gắn với truy vấn và được bảo vệ khi truyền qua API.

Bucket tháng là điểm khởi đầu để thực nghiệm. Khách hàng có số đơn rất lớn trong một tháng vẫn có thể tạo partition quá lớn hoặc quá nóng. Chia thêm bucket giúp giảm tải từng partition nhưng làm tăng số truy vấn và công việc hợp nhất kết quả. Cần đo phân bố khách hàng, không chỉ số đơn trung bình.

Không dùng `ALLOW FILTERING` để biến bảng này thành công cụ tìm đơn theo mọi trạng thái trên toàn hệ thống. Nhu cầu “tất cả đơn chưa thanh toán của tenant” là một mẫu truy cập khác, đòi hỏi thiết kế khác hoặc một dịch vụ xử lý riêng.

### 7.2. Đúng partition chưa đủ để đúng dữ liệu

Consumer ghi trạng thái đơn có thể nhận sự kiện trùng hoặc sai thứ tự. Ví dụ phiên bản 5, `PAID`, đã được chiếu; sự kiện phiên bản 4, `PENDING_PAYMENT`, đến sau không được ghi đè trạng thái.

Một lựa chọn thực hành là:

- Tạo hàng đầu tiên bằng `INSERT ... IF NOT EXISTS`.
- Với cập nhật, chỉ chấp nhận `aggregateVersion` mới hơn phiên bản đang lưu.
- Dùng vòng compare-and-set với lightweight transaction, so sánh phiên bản đã đọc; nếu cạnh tranh thì đọc lại và quyết định lại.
- Bỏ qua sự kiện có phiên bản bằng hoặc nhỏ hơn phiên bản đã áp dụng.

Đọc phiên bản rồi ghi bình thường là chưa đủ nếu có nhiều consumer cạnh tranh. Lightweight transaction có chi phí, nên cần so sánh với phương án bảo đảm xử lý tuần tự theo aggregate, có quy tắc phục hồi và phát lại rõ ràng. Không tự chuyển số phiên bản nghiệp vụ thành write timestamp nếu chưa chứng minh được quy tắc ánh xạ và hành vi ghi/xóa trên toàn bộ vòng đời dữ liệu.

Consistency level trong Cassandra quyết định mức tham gia của replica cho từng thao tác. Nó không làm bản chiếu mới hơn sự kiện mà consumer đã nhận. Ngay cả khi cấu hình đọc/ghi mạnh hơn trong Cassandra, một sự kiện chưa tới vẫn chưa thể xuất hiện trong lịch sử.

Màn hình sau khi tạo đơn có thể đọc đơn mới trực tiếp từ MongoDB hoặc hiển thị kết quả tạo đơn rồi chờ lịch sử bắt kịp. Phải công bố hành vi này trong hợp đồng O3.

## 8. Quan hệ khách hàng: xác định điểm bắt đầu và số bước duyệt

Một danh sách người theo dõi một bước thường có thể phục vụ bằng bảng cạnh hoặc collection có chỉ mục. Graph đáng xem xét khi sản phẩm cần kết hợp nhiều bước quan hệ, nhiều loại cạnh hoặc thường xuyên thay đổi câu hỏi duyệt.

Trong bản chiếu Neo4j:

```text
(:Customer {tenantId, customerId})
(:Customer)-[:FOLLOWS]->(:Customer)
```

Định danh node được ràng buộc để tránh nhân đôi khi phát lại:

```cypher
CREATE CONSTRAINT customer_identity IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;
```

Tạo hai node có cùng customer ID trong hai tenant khác nhau là hợp lệ; cùng tenant và customer ID phải trỏ tới một node. Consumer cần dùng giao dịch phù hợp để cập nhật graph và dấu vết phiên bản của cặp quan hệ.

### 8.1. Truy vấn hai bước phải có giới hạn nghiệp vụ

Ví dụ dưới đây gợi ý khách hàng mà những người đang theo dõi của `me` cũng theo dõi. Tham số do Java driver bind; truy vấn không nối chuỗi từ đầu vào người dùng.

```cypher
MATCH (me:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
MATCH (me)-[:FOLLOWS]->(middle:Customer)
      -[:FOLLOWS]->(candidate:Customer)
WHERE middle.tenantId = $tenantId
  AND candidate.tenantId = $tenantId
  AND candidate <> me
  AND NOT EXISTS {
    MATCH (me)-[:FOLLOWS]->(candidate)
  }
RETURN candidate.customerId AS customerId,
       count(DISTINCT middle) AS sharedConnections
ORDER BY sharedConnections DESC, customerId ASC
LIMIT $limit;
```

Truy vấn cố định hai bước, loại chính mình và người đã theo dõi trực tiếp. `count(DISTINCT middle)` đếm số khách trung gian khác nhau; nó không mặc nhiên đo độ thân thiết hay mức độ đáng tin cậy.

`LIMIT` giới hạn kết quả trả về, không bảo đảm số cạnh đã duyệt nhỏ. Một tài khoản theo dõi quá nhiều người hoặc một node trung gian có bậc rất cao vẫn có thể làm việc duyệt đắt. Cần xem kế hoạch thực thi, phân bố bậc node, giới hạn thời gian và chính sách dành cho tài khoản bậc cao. Khi cần lấy mẫu hoặc cắt bớt tập trung gian, phải ghi rõ kết quả gợi ý trở thành xấp xỉ.

### 8.2. Xóa cạnh cũng cần phiên bản

Nếu sự kiện hủy theo dõi phiên bản 8 đến trước sự kiện tạo phiên bản 7, chỉ xóa cạnh rồi quên mọi dấu vết sẽ khiến phiên bản 7 có thể tạo lại cạnh cũ. Consumer cần lưu phiên bản đã áp dụng cho cặp quan hệ, kể cả trạng thái không còn cạnh hoạt động, theo chính sách lưu giữ phù hợp với thời hạn phát lại.

Nguồn MongoDB nên quản lý vòng đời của cặp quan hệ với phiên bản tăng liên tục qua các lần theo dõi và hủy. Tạo lại một document rồi đưa phiên bản về 1 sẽ làm hỏng so sánh nếu consumer vẫn giữ phiên bản cũ.

Nếu graph chậm cập nhật quan hệ chặn hoặc hồ sơ riêng tư, dịch vụ cần kiểm tra quyền hiển thị tại nguồn có thẩm quyền trước khi trả dữ liệu nhạy cảm. Có thể phải lấy dư một nhóm ứng viên có giới hạn để lọc, nhưng vẫn cần chặn tổng lượng công việc. Graph là công cụ tìm ứng viên, không phải một cơ chế phân quyền tự động.

## 9. Ranh giới tích hợp trong ứng dụng Java

Thiết kế nên làm rõ thao tác nào dùng nguồn và thao tác nào được phép dùng bản chiếu. Ví dụ sau là khung giao diện Java, chưa phải triển khai driver hoàn chỉnh:

```java
interface CatalogQueries {
    ProductCard findCard(TenantId tenant, ProductId product);
    ProductPage listActive(CategoryQuery query);
}

interface CheckoutCommands {
    OrderReceipt placeOrder(PlaceOrderCommand command);
}

interface OrderQueries {
    OrderDetails findAuthoritative(OrderLookup lookup);
    OrderPage listHistory(CustomerHistoryQuery query);
}

interface CustomerConnections {
    void follow(FollowCommand command);
    void unfollow(UnfollowCommand command);
    RecommendationPage recommend(RecommendationQuery query);
}
```

`OrderDetails` lấy từ MongoDB trong thiết kế này; `OrderPage` có thể lấy từ Cassandra. Tên phương thức và tài liệu hợp đồng phải giúp người gọi hiểu sự khác biệt về độ mới. Không giấu tất cả sau một phương thức `findAll()` rồi để mỗi adapter tự chọn ngữ nghĩa.

### Chọn driver theo mô hình thực thi

| Kho | Lựa chọn thường gặp trong Java | Điều cần quyết định |
|---|---|---|
| MongoDB | MongoDB Java Driver đồng bộ hoặc Reactive Streams | Mô hình luồng, session và transaction; read/write concern; timeout |
| Redis | Lettuce hoặc Jedis | Đồng bộ/bất đồng bộ, pool, topology cluster hoặc sentinel, serializer |
| Cassandra | Cassandra Java driver phù hợp cụm đang vận hành | Prepared statement, consistency level, paging, timeout, speculative execution và tính idempotent |
| Neo4j | Neo4j Java Driver | Vòng đời driver/session, transaction function, routing và transaction timeout |

Chốt phiên bản driver theo máy chủ, JDK và tài liệu tương thích của dự án khi triển khai. Không chọn reactive chỉ vì có nhiều cơ sở dữ liệu. Nếu tầng HTTP xử lý đồng bộ và các thư viện khác đều blocking, driver đồng bộ có thể giúp mô hình dễ kiểm soát hơn. Nếu dùng reactive, phải bảo toàn cơ chế điều tiết tải và tránh chặn luồng xử lý sự kiện bằng driver blocking.

Client/driver có tài nguyên kết nối thường được dùng lại trong vòng đời ứng dụng và đóng khi ứng dụng dừng. Session, transaction và tài nguyên kết quả cần đúng phạm vi mà từng driver quy định; không mặc định chia sẻ chúng giữa các request đồng thời.

Đặt ngân sách timeout từ ngoài vào trong: request tổng, thời gian chờ pool, kết nối, từng thao tác và số lần thử lại. Retry nhiều tầng có thể nhân số lần gọi và làm quá tải nguồn. Với mỗi thao tác ghi, phải trả lời được câu hỏi: “Nếu máy chủ đã ghi nhưng Java chưa nhận kết quả, lần thử tiếp theo có làm thêm một tác dụng phụ không?”

## 10. Sự kiện và tính nhất quán giữa các kho

Một envelope sự kiện có thể gồm:

```json
{
  "eventId": "evt-9001-1",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "tenantId": "shop-a",
  "aggregateId": "o-9001",
  "aggregateVersion": 1,
  "occurredAt": "2026-11-29T03:00:00Z",
  "payload": {
    "customerId": "c-12",
    "createdAt": "2026-11-29T03:00:00Z",
    "totalMinor": 2500000,
    "currency": "VND",
    "status": "PENDING_PAYMENT"
  }
}
```

`eventId` phục vụ nhận diện lần phát sự kiện; `aggregateVersion` phục vụ thứ tự thay đổi của một aggregate. Hai trường có chức năng khác nhau. `occurredAt` không phải khóa thứ tự đáng tin cậy thay thế phiên bản, vì đồng hồ và độ trễ truyền có thể khác nhau.

Phiên bản đơn hàng không so sánh được với phiên bản sản phẩm hoặc phiên bản cặp quan hệ. Chỉ kiểm tra thứ tự trong đúng phạm vi aggregate. `schemaVersion` giúp consumer phân biệt cấu trúc thông điệp khi hợp đồng sự kiện thay đổi.

| Người đọc | Nguồn đọc | Cam kết cần ghi rõ |
|---|---|---|
| Khách vừa đặt đơn | Kết quả ghi hoặc MongoDB | Có thể xem đơn vừa tạo sau khi commit theo cấu hình đọc đã chọn |
| Người duyệt danh mục | MongoDB và/hoặc Redis | Có thể thấy giá hiển thị cũ; checkout xác minh lại |
| Người xem lịch sử đơn | Cassandra trong phương án có bản chiếu | Có thể thiếu đơn mới hoặc chậm trạng thái trong khoảng trễ đã thống nhất |
| Người nhận gợi ý | Neo4j | Kết quả phản ánh phiên bản graph hiện có; quyền nhạy cảm kiểm tra riêng |

Cụm MongoDB cần topology hỗ trợ transaction cho luồng thực hành nhiều document. Chọn read concern, write concern và read preference theo yêu cầu cụ thể; dùng session và cấu hình phù hợp khi cần đọc thấy lần ghi trước. Không suy ra mọi lần đọc trên replica đều trả trạng thái mới nhất chỉ vì lần ghi trước đã thành công.

## 11. Phân tích các tình huống lỗi

| Tình huống | Hành vi mong muốn | Dấu hiệu cần quan sát |
|---|---|---|
| Timeout sau khi giao dịch tạo đơn có thể đã commit | Gửi lại cùng request ID; xác định kết quả đã lưu; không giữ hàng lần hai | Số request trùng, thời gian giải quyết kết quả chưa rõ |
| Đơn lưu thành công, relay dừng | Đơn vẫn tồn tại; sự kiện nằm trong outbox để phát tiếp | Tuổi sự kiện chưa phát, độ dài hàng chờ |
| Consumer nhận lại sự kiện | Không nhân đôi hàng lịch sử hay cạnh graph | Tỉ lệ sự kiện trùng, số lần bỏ qua an toàn |
| Sự kiện trạng thái đến sai thứ tự | Không làm lùi phiên bản bản chiếu | Khoảng cách phiên bản, xung đột compare-and-set |
| Redis ngừng hoạt động | Giảm tải có kiểm soát hoặc đọc nguồn trong ngân sách cho phép | Cache error, tải nguồn, số request bị giới hạn |
| Cassandra chậm hoặc ngừng | Chức năng tạo đơn vẫn theo nguồn; lịch sử báo tạm thời hoặc dùng phương án dự phòng đã giới hạn | Độ trễ bản chiếu và lỗi theo endpoint |
| Neo4j quá thời gian truy vấn | Có thể bỏ gợi ý trong phản hồi hoặc trả trạng thái tạm thời | Thời gian duyệt, số node/cạnh xử lý, tài khoản bậc cao |
| Sự kiện hủy theo dõi bị trễ | Không sử dụng graph cũ để cho phép thao tác nhạy cảm | Độ trễ quan hệ và kết quả kiểm tra quyền tại nguồn |
| Hủy đơn bị xử lý lại | Không hoàn tồn kho thêm lần nữa | Xung đột chuyển trạng thái và số lần xử lý trùng |

Không tự động chuyển toàn bộ truy vấn Cassandra về MongoDB khi Cassandra lỗi nếu nguồn chưa được dự trù tải và chỉ mục. Phương án dự phòng cần giới hạn tần suất, kích thước trang và ngân sách đồng thời, hoặc chấp nhận tạm ngừng một chức năng đọc.

## 12. Bài thực hành từng bước

### Bước 1: Viết hợp đồng trước khi triển khai

Chọn ít nhất C2, O1, O3 và R3. Với mỗi thao tác, ghi rõ đầu vào, quyền truy cập, thứ tự, giới hạn kết quả, độ cũ chấp nhận và kết quả khi timeout. Đặt một mục tiêu độ trễ và tải giả định cho phòng thực hành, đồng thời ghi rõ đó là mục tiêu thử nghiệm.

Chuẩn bị dữ liệu có các trường hợp gây khó:

- Nhiều sản phẩm có cùng giá và một sản phẩm thay đổi giá giữa hai trang.
- Một đơn có nhiều dòng nhưng chỉ một sản phẩm thiếu tồn kho.
- Hai request cùng request ID gửi đồng thời; thêm một request cùng ID nhưng khác số lượng.
- Hai đơn có cùng `createdAt` để kiểm tra khóa phá hòa.
- Khách hàng không có đơn, khách mua đều nhiều tháng và khách có số đơn tập trung rất lớn.
- Graph có chu trình, khách tự theo dõi, cặp quan hệ lặp và node bậc cao.
- Hai tenant dùng cùng customer ID để kiểm tra cách ly dữ liệu.

### Bước 2: Thực hiện phương án nguồn tối thiểu

Triển khai sản phẩm, đơn và quan hệ nghiệp vụ trong MongoDB. Tạo đúng các chỉ mục xuất phát từ mẫu truy cập. Tạo đơn bằng giao dịch với thao tác giữ hàng có điều kiện và outbox. Xác minh hoàn tồn kho qua chuyển trạng thái có điều kiện.

Với C2, xem kế hoạch thực thi và lượng bản ghi phải duyệt so với kết quả. Với O3, đo truy vấn MongoDB trước khi kết luận cần Cassandra. Không chỉ đo thời gian ở một lần chạy có bộ nhớ đệm thuận lợi.

### Bước 3: Thêm cache cho một thao tác rõ ràng

Chỉ cache C1 ở lần đầu. Ghi lại tỉ lệ cache hit, độ trễ khi hit/miss, lượng truy vấn nguồn và hành vi khi hết hạn đồng loạt. Thay đổi giá rồi kiểm tra màn hình danh mục có thể cũ trong khi checkout vẫn áp dụng hợp đồng giá đã định.

### Bước 4: Tạo bản chiếu lịch sử

Đọc outbox hoặc luồng sự kiện, tạo bảng Cassandra và chiếu đơn theo khách/tháng. Đo việc đọc một tháng, nhiều tháng và khách có tải cực lớn. Phát lại cùng sự kiện nhiều lần và đảo thứ tự sự kiện trạng thái.

Khi dựng lại bản chiếu từ trạng thái nguồn, phải tránh bỏ sót thay đổi xảy ra trong lúc quét. Cần một mốc tiếp tục sự kiện hoặc cơ chế phối hợp ảnh chụp với luồng thay đổi, và dùng phiên bản để hợp nhất an toàn. Chỉ quét rồi bắt đầu nghe sự kiện sau khi quét xong có thể tạo khoảng trống dữ liệu.

### Bước 5: Tạo graph và truy vấn gợi ý

Chiếu quan hệ vào Neo4j; xác minh định danh node và phiên bản cặp quan hệ. So sánh truy vấn một bước với hai bước. Dùng cùng tập dữ liệu có node bậc cao để đánh giá, thay vì chỉ thử một graph đều và nhỏ.

Thử chuỗi: theo dõi phiên bản 7, hủy phiên bản 8, nhận lại phiên bản 7. Kết quả cuối phải không còn cạnh hoạt động. Kiểm tra tenant và quyền riêng tư ở đường trả kết quả.

### Bước 6: Gây lỗi và lập biên bản kết quả

Tạm dừng relay, consumer và từng kho đọc trong môi trường thực hành. Gửi lại yêu cầu khi kết quả chưa rõ; quan sát cả dữ liệu nguồn, tồn kho, outbox và bản chiếu. Ghi rõ hệ thống có tự phục hồi hay cần can thiệp và mất bao lâu để bắt kịp.

Đây là các bước thực hành để người học triển khai và thu bằng chứng. Các đoạn mã trong bài không đại diện cho một hệ thống đã được chạy hoặc đo sẵn.

## 13. Đo điều gì để ra quyết định

| Câu hỏi thiết kế | Phép đo hoặc bằng chứng |
|---|---|
| Chỉ mục danh mục có hiệu quả? | Kế hoạch thực thi, số khóa/document duyệt, thời gian theo phân vị, chi phí ghi sau khi thêm chỉ mục |
| Redis có đem lại lợi ích? | Hit ratio, độ trễ miss, mức giảm tải nguồn, độ cũ quan sát được, hành vi khi cache lỗi |
| Cassandra có cần thiết? | Tải và độ trễ O3 trên nguồn, kích thước/phân bố partition, số bucket đọc, dung lượng bản chiếu và chi phí vận hành |
| Graph có phù hợp? | Khả năng diễn đạt truy vấn, số cạnh duyệt, phân bố bậc node, thời gian truy vấn và chi phí cập nhật bản chiếu |
| Tạo đơn giữ được bất biến? | Số đơn theo request ID, tổng tồn kho đã giữ, kết quả khi cạnh tranh và khi retry |
| Sự kiện có phục hồi được? | Độ trễ outbox đến từng kho, tốc độ bắt kịp sau lỗi, xử lý trùng/sai thứ tự, kết quả dựng lại |

Đo phân vị như p50, p95, p99 cùng mức tải, số kết nối, kích thước dữ liệu và tỷ lệ lỗi. Một giá trị độ trễ không kèm điều kiện đo không đủ để so sánh hai mô hình. Tách thời gian chờ pool, thời gian mạng và thời gian xử lý nếu công cụ quan sát cho phép.

Theo dõi cả phân bố lệch: một sản phẩm rất nóng, một khách có nhiều đơn hoặc một node có hàng triệu quan hệ có thể chi phối hệ thống dù số trung bình trông nhỏ. Khóa partition, shard key và cache key phải được đánh giá với những trường hợp này.

## 14. Kết quả cần bàn giao

Bài thực hành hoàn thành khi nhóm có các tài liệu và bằng chứng sau:

1. Ma trận mẫu truy cập với hợp đồng mới nhất dữ liệu, quyền, phân trang và thử lại.
2. Sơ đồ dữ liệu gốc, bản chiếu và luồng sự kiện; mỗi loại dữ kiện có nơi chịu trách nhiệm rõ ràng.
3. Thiết kế document/chỉ mục, khóa cache, partition/clustering key và node/cạnh đúng với thao tác đã chọn.
4. Luồng tạo đơn có chống trùng, giữ hàng có điều kiện, ảnh chụp giá và outbox trong cùng giao dịch.
5. Quy tắc áp dụng phiên bản, xử lý sự kiện trùng, hủy quan hệ và dựng lại bản chiếu.
6. Kết quả đo cùng tải thử nghiệm; giải thích giữ lại hoặc loại từng công nghệ khỏi phương án triển khai.

Không cần giữ cả bốn kho nếu bằng chứng cho thấy một phương án đơn giản đã đáp ứng yêu cầu. Điều cần bảo vệ là hợp đồng truy cập: người dùng đọc được điều gì, tại thời điểm nào, ghi được điều gì và điều gì vẫn đúng khi hệ thống gặp lỗi.
