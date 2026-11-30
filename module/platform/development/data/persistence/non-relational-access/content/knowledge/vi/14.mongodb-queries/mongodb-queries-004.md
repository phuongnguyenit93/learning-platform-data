# Chỉ mục đơn, ghép, duy nhất, đa khóa và TTL

## 1. Vì sao thiết kế chỉ mục là một phần của thiết kế truy vấn MongoDB?

Một ứng dụng Java có màn hình “20 đơn đã thanh toán mới nhất của khách hàng”, chức năng đăng ký tài khoản phải ngăn email trùng, bộ lọc sản phẩm theo thẻ và một tập phiên đăng nhập tự hết hạn. Nếu chỉ viết <code>find()</code> đúng cú pháp mà không thiết kế chỉ mục, hệ thống có thể chạy tốt khi có vài trăm document nhưng rất chậm hoặc trả lỗi nghiệp vụ khi dữ liệu phát triển.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, MongoDB là công nghệ đại diện cho mô hình lưu trữ **document**, bên cạnh Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Bài thuộc chương **Truy vấn MongoDB**, với chủ đề **Chỉ mục đơn, ghép, duy nhất, đa khóa và TTL**, tập trung vào cách thiết kế index cho truy cập MongoDB từ Java, kiểm chứng hiệu quả và nêu rõ chi phí cũng như giới hạn của từng loại.

Một **index** là cấu trúc dữ liệu phụ giúp hệ quản trị tìm hoặc sắp xếp bản ghi nhanh hơn trong các điều kiện phù hợp. Các chỉ mục B-tree/B-tree-like thông thường của MongoDB lưu các khóa chỉ mục và thông tin trỏ tới document; cách triển khai nội bộ còn phụ thuộc phiên bản và storage engine. Việc giảm số document phải quét thường giúp giảm CPU, I/O và độ trễ, nhưng đổi lại cần dung lượng lưu trữ và công việc cập nhật index khi ghi.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **single-field**, **compound**, **unique**, **multikey** và **TTL index**; hiểu một index có thể mang nhiều đặc tính.
2. Chuyển access pattern thành tập trường, thứ tự khóa, hướng sort và điều kiện index thích hợp.
3. Hiểu quy tắc tiền tố (index prefix), nguyên tắc **Equality–Sort–Range (ESR)** và những tình huống cần đo thực tế.
4. Xử lý đúng uniqueness với <code>null</code>, missing field, multi-tenant, partial index và ghi đồng thời.
5. Biết cách MongoDB tạo multikey index cho field dạng array; dùng <code>$elemMatch</code> khi các điều kiện phải thuộc cùng một phần tử.
6. Dùng TTL index đúng với BSON Date và hiểu quá trình dọn dữ liệu là **bất đồng bộ**.
7. Tạo index, viết filter/sort/projection và xem execution plan bằng MongoDB Java Sync Driver.
8. Kiểm thử ranh giới dữ liệu, migration, lỗi index build và chi phí tăng khi thêm index.
9. Phân biệt việc **giảm dữ liệu trả về**, **giảm document quét** và **bảo đảm nghiệp vụ**: không có loại index nào thay thế mọi yếu tố khác.

## 2. Tư duy từ access pattern trước khi viết createIndex

Giả sử MongoDB database <code>shop</code> có bốn collection:

~~~javascript
// shop.orders
{
  _id: "ord-1001",
  customerId: "cust-01",
  status: "PAID",
  createdAt: ISODate("2026-11-29T08:12:00Z"),
  totalCents: NumberLong(259000),
  lines: [
    { sku: "P-101", qty: 2 },
    { sku: "P-102", qty: 1 }
  ]
}

// shop.users
{
  _id: "usr-101",
  tenantId: "tenant-a",
  emailNormalized: "a@example.com",
  active: true
}

// shop.products
{
  _id: "P-101",
  category: "book",
  tags: ["java", "database", "nosql"],
  priceCents: NumberLong(159000)
}

// shop.sessions
{
  _id: "sess-101",
  userId: "usr-101",
  expiresAt: ISODate("2026-11-29T10:00:00Z")
}
~~~

Thay vì đánh index lên tất cả field, hãy liệt kê truy vấn và bất biến:

| Access pattern / bất biến | Collection | Điều kiện | Sort / output | Hướng index cần đánh giá |
|---|---|---|---|---|
| Đọc một đơn theo ID | orders | <code>_id = ?</code> | Một document | Index <code>_id</code> có sẵn |
| 20 đơn PAID mới nhất của khách | orders | Equality trên customerId/status | <code>createdAt DESC, _id DESC</code> | Compound index bám filter + sort |
| Đơn mới hơn một mốc thời gian | orders | customerId/status và range createdAt | Trả tối đa 20 | Dùng compound index; kiểm tra plan |
| Đăng ký email theo tenant | users | tenantId/emailNormalized phải duy nhất | Không cần sort | Compound **unique** index |
| Tìm sản phẩm theo một tag | products | <code>tags</code> chứa giá trị | Có thể theo category | Multikey index trên array |
| Đơn chứa một dòng SKU và qty | orders | Điều kiện cùng phần tử <code>lines</code> | Các đơn phù hợp | Multikey và <code>$elemMatch</code> |
| Xóa phiên quá hạn | sessions | expiresAt thuộc quá khứ | Không phục vụ truy vấn thường | Single-field TTL index |

Một index được chọn dựa trên **tập truy vấn quan trọng** và phân bố dữ liệu, không phải chỉ dựa vào tên field có vẻ hữu ích. Nếu chỉ 1% lệnh tìm theo <code>status</code> nhưng mọi lệnh theo <code>customerId</code>, thứ tự trường và độ chọn lọc cần được xem trong workload thực.

## 3. MongoDB lưu và dùng index như thế nào?

### 3.1. Collection scan và index scan

Không có index phù hợp, MongoDB có thể dùng <code>COLLSCAN</code> để xét nhiều document rồi lọc. Khi có index, engine có thể dùng <code>IXSCAN</code> để đi qua các khóa index ứng với điều kiện, sau đó có thể <code>FETCH</code> document để đọc trường không có trong index.

~~~mermaid
flowchart LR
  A["Java find(filter)"] --> B{"Đường truy cập"}
  B -->|Không index phù hợp| C["COLLSCAN: xét nhiều document"]
  B -->|Index có ích| D["IXSCAN: duyệt khóa phù hợp"]
  D --> E{"Có cần field ngoài index?"}
  E -->|Có| F["FETCH document"]
  E -->|Không| G["Có thể covered query"]
  C --> H["Filter / sort / limit"]
  F --> H
  G --> H
  H --> I["BSON qua mạng đến Java"]
~~~

Sơ đồ mang tính khái niệm; optimizer có thể kết hợp, sắp xếp lại các stage và dùng dạng execution plan khác nhau. Index tốt có thể cải thiện lựa chọn truy cập, nhưng index **không tự đảm bảo** mọi truy vấn chỉ đọc đúng số document được trả về.

### 3.2. Một index không nhất thiết phục vụ mọi kiểu truy vấn

Index trên <code>customerId</code> có thể hữu ích cho equality theo customerId. Nó không nhất thiết tối ưu truy vấn sắp xếp toàn bộ collection theo <code>createdAt</code> hoặc tìm text theo một quy tắc khác. Thứ tự, hướng khóa, độ chọn lọc, collation, kiểu dữ liệu, array, sort và projection đều ảnh hưởng đường truy cập.

### 3.3. Index mặc định trên _id

MongoDB tạo index duy nhất trên <code>_id</code> khi tạo collection thông thường. Không cần tự tạo một index <code>{_id: 1}</code> cho việc tìm theo ID. Index này hỗ trợ lookup và duy nhất của ID, nhưng không bảo đảm những field nghiệp vụ khác là duy nhất.

Ví dụ:

~~~javascript
db.orders.findOne({ _id: "ord-1001" });
~~~

Nếu một đơn có <code>_id</code> trùng, việc insert thường nhận duplicate-key error. Nhưng hai đơn có <code>orderNumber</code> trùng vẫn có thể tồn tại nếu không có invariant/index riêng cho field đó.

## 4. Chỉ mục đơn (single-field index)

### 4.1. Tạo index trên một field

~~~javascript
db.orders.createIndex({ customerId: 1 });
~~~

Trong specification, <code>1</code> là hướng tăng và <code>-1</code> là hướng giảm đối với index thông thường. Equality lookup có thể sử dụng index bất kể hướng sắp xếp. Với sort một field, engine có thể duyệt index theo chiều thuận hoặc ngược khi phù hợp.

Ví dụ truy vấn:

~~~javascript
db.orders.find({ customerId: "cust-01" });
~~~

Index <code>{customerId:1}</code> có thể giúp thu hẹp tập ứng viên so với quét toàn bộ orders. Nhưng nếu một khách có hàng trăm nghìn đơn, kết quả vẫn rất lớn: cần phân trang/limit và projection, không đổ mọi document vào một <code>List</code> trong Java.

### 4.2. Đặt index trên thời gian

~~~javascript
db.orders.createIndex({ createdAt: -1 });
~~~

Index này hữu ích cho một số truy vấn lấy đơn mới nhất **trên toàn collection** hoặc lọc/range theo thời gian. Nó chưa chắc tốt nhất cho câu hỏi “đơn mới nhất của **một khách** đã PAID”, vì các đơn của khách và trạng thái khác vẫn xen kẽ.

### 4.3. Không tạo index chỉ vì field xuất hiện trong schema

Mỗi insert, update, delete ảnh hưởng đến khóa index cần được bảo trì. Nếu thêm index lên mọi field, hệ thống chịu thêm ghi, dung lượng, memory pressure và thời gian build. Với field ít được truy vấn hoặc tập dữ liệu nhỏ, lợi ích có thể không tương xứng.

**Câu hỏi nên hỏi:** truy vấn nào sẽ sử dụng index, số lần chạy, độ chọn lọc, SLA và ảnh hưởng tới ghi?

### 4.4. Java Sync Driver: tạo index đơn

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Indexes;
import org.bson.Document;

MongoCollection<Document> orders =
        database.getCollection("orders");

// Khai báo hạ tầng/migration, không gọi trong từng HTTP request.
String indexName =
        orders.createIndex(Indexes.ascending("customerId"));

System.out.println(indexName);
~~~

<code>createIndex()</code> là thao tác quản trị schema có trao đổi với server. Hãy chạy nó theo deployment/migration plan, không lặp lại trong đường nóng của request.

## 5. Chỉ mục ghép (compound index): thứ tự khóa là thiết kế

Một compound index có nhiều field theo thứ tự:

~~~javascript
db.orders.createIndex({
  customerId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
~~~

Thứ tự này có ý nghĩa: index sắp khóa đầu theo <code>customerId</code>, tiếp theo <code>status</code>, rồi <code>createdAt</code> và <code>_id</code> theo hướng đã chỉ định trong nhóm tiền tố.

### 5.1. Truy vấn chính

~~~javascript
db.orders.find({
  customerId: "cust-01",
  status: "PAID"
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20);
~~~

Với equality trên hai trường đầu và sort trên hai trường tiếp theo, index có cơ hội phục vụ vừa filter vừa sort hiệu quả. Phải xem execution plan để xác minh; hiệu quả phụ thuộc dữ liệu và optimizer, không thể chỉ nhìn hình dạng index rồi cam kết latency.

### 5.2. Prefix rule: index phục vụ tiền tố liên tiếp

Với index:

~~~text
{ customerId: 1, status: 1, createdAt: -1, _id: -1 }
~~~

Một số pattern:

| Điều kiện / sort | Nhận xét |
|---|---|
| <code>customerId = ?</code> | Có thể dùng tiền tố đầu |
| <code>customerId = ? AND status = ?</code> | Có thể dùng hai khóa đầu để thu hẹp |
| Hai equality trên, sort createdAt DESC, _id DESC | Phù hợp hướng sort của phần còn lại |
| Chỉ <code>status = ?</code> | Không có <code>customerId</code> đầu; không mặc định được lookup hiệu quả như index bắt đầu bằng status |
| Chỉ <code>createdAt &gt;= ?</code> | Không có hai prefix đầu; cần xem kế hoạch hoặc index riêng |
| Equality customerId, sort createdAt DESC nhưng không lọc status | Các nhóm status nằm giữa; không tự có thứ tự thời gian toàn khách |
| Sort createdAt DESC, _id ASC | Hướng sort không khớp cặp khóa đã lưu; phải đo khả năng dùng index |

Nguyên tắc tiền tố là một **heuristic quan trọng**, không phải thuật toán cứng duy nhất của planner. MongoDB có nhiều chiến lược truy vấn/index; không nên tuyên bố “chỉ có một plan khả thi”. Điều cần chứng minh là **plan được chọn có chi phí chấp nhận được**.

### 5.3. Không ghép mọi field vào một index khổng lồ

Một compound index dài không phải luôn thay thế tốt cho nhiều index nhỏ. Nó:

- Lớn hơn, tốn cache/storage và chi phí ghi.
- Ít hữu ích cho query bỏ qua field tiền tố.
- Có thể không hợp sort theo chiều khác.
- Có giới hạn và ràng buộc ở môi trường sharded hoặc array fields.
- Làm schema/index migrations chậm hơn khi dữ liệu lớn.

Quyết định index nên xuất phát từ **nhóm access pattern có mức ưu tiên cao**, có số đo và kế hoạch bảo trì.

## 6. Nguyên tắc ESR: Equality, Sort, Range

Một quy tắc thiết kế compound index thường dùng là **Equality – Sort – Range (ESR)**:

- **Equality (E):** field được lọc bằng điều kiện bằng/thuộc tập có tính chất phù hợp.
- **Sort (S):** field cần sắp xếp.
- **Range (R):** field bị ràng buộc bởi khoảng giá trị như <code>$gte</code>/<code>$lt</code>.

Ví dụ:

~~~javascript
db.orders.find({
  customerId: "cust-01",
  status: "PAID",
  createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
}).sort({ createdAt: -1, _id: -1 }).limit(20);
~~~

Ở đây <code>customerId</code> và <code>status</code> là equality; <code>createdAt</code> vừa tham gia range vừa là trường sort. Một index theo equality trước, sau đó thời gian và tie-breaker có thể hợp lý.

### 6.1. ESR là điểm bắt đầu, không là chân lý bất biến

Nếu range predicate cực kỳ chọn lọc, có trường hợp ưu tiên range trước một phần sort (đôi khi gọi là ERS) có lợi hơn khi giảm số bản ghi phải xử lý; đổi lại server có thể phải sort in-memory hoặc dùng kế hoạch khác.

Ví dụ truy vấn:

~~~javascript
db.orders.find({
  customerId: "cust-01",
  totalCents: { $gte: NumberLong(10000000) }
}).sort({ createdAt: -1 }).limit(20);
~~~

Có hai hướng cần so sánh:

~~~javascript
// Ưu tiên sort sau customerId.
db.orders.createIndex({
  customerId: 1, createdAt: -1, totalCents: 1
});

// Ưu tiên range totalCents sau customerId.
db.orders.createIndex({
  customerId: 1, totalCents: 1, createdAt: -1
});
~~~

Không kết luận index thứ nhất hay thứ hai thắng trong mọi tình huống. Nếu rất ít đơn có tổng tiền cao, cách giảm ứng viên theo <code>totalCents</code> có thể bù được chi phí sort. Nếu phần lớn đơn thỏa và trang chỉ cần 20 đơn mới nhất, scan theo thứ tự thời gian có thể tốt hơn. Dùng <code>explain("executionStats")</code> và benchmark trên dữ liệu đại diện.

### 6.2. Hướng sort trong compound index

Với phần sort <code>{createdAt:-1, _id:-1}</code>, MongoDB có thể duyệt index đúng chiều hoặc chiều đảo đồng loạt khi tiền tố equality đã cố định. Nhưng nếu sort yêu cầu <code>{createdAt:-1, _id:1}</code>, đó là mẫu hướng **trộn** khác, không tương đương với chỉ đảo chiều toàn bộ index đã tạo.

Nếu nhiều document trùng <code>createdAt</code>, dùng <code>_id</code> hoặc một khóa phụ duy nhất giúp thứ tự ổn định. Nếu điều kiện query dùng datatype Date (BSON Date), đảm bảo ghi/đọc cùng mức chính xác; không dùng chuỗi ngày tùy ý và kỳ vọng thứ tự index Date tự áp dụng.

## 7. Covered query: khi index đủ để trả kết quả

Một truy vấn có thể là **covered query** nếu các điều kiện lọc và các trường cần trả có thể được đáp ứng từ index, với những giới hạn và điều kiện thích hợp của MongoDB. Khi đó engine có thể tránh đọc document đầy đủ.

Ví dụ có index:

~~~javascript
db.orders.createIndex({
  customerId: 1,
  status: 1,
  createdAt: -1
});
~~~

Và truy vấn:

~~~javascript
db.orders.find(
  {
    customerId: "cust-01",
    status: "PAID"
  },
  {
    _id: 0,
    customerId: 1,
    status: 1,
    createdAt: 1
  }
).sort({ createdAt: -1 }).limit(20);
~~~

Truy vấn này có **cơ hội** được phục vụ chỉ từ index vì các field filter, sort, output đều có trong index và <code>_id</code> bị loại khỏi projection. Cần xác minh bằng explain; multikey, collation, filter đặc biệt hoặc plan thực thi có thể thay đổi kết quả.

### 7.1. Vì sao cần _id: 0?

MongoDB mặc định trả <code>_id</code> nếu không loại. Nếu index không chứa <code>_id</code>, việc trả field đó có thể buộc fetch document. Cũng vậy, nếu thêm <code>totalCents</code> vào projection nhưng index trên không chứa field ấy, không được gọi query là covered chỉ vì nó đã dùng IXSCAN.

### 7.2. Tối ưu payload và tối ưu scan là hai mục tiêu khác

- **Projection** giảm số field trả qua mạng và lượng giải mã ở Java.
- **Index lookup** có thể giảm số key/document phải xét.
- **Limit** giảm số kết quả trả nếu thực thi đúng ngữ nghĩa.
- **Covered query** có thể tránh đọc full document khi tất cả điều kiện thỏa.

Một query gửi về 20 document nhưng scan 500.000 key vẫn có thể tốn chi phí server. Ngược lại, một query scan hiệu quả nhưng trả 100 MB do thiếu projection vẫn có thể chậm trên network.

## 8. Chỉ mục duy nhất (unique index): bảo vệ bất biến dữ liệu

### 8.1. Unique index trên một field

~~~javascript
db.users.createIndex(
  { emailNormalized: 1 },
  { unique: true }
);
~~~

Khi unique index hợp lệ và có hiệu lực, hai document khác nhau không thể cùng có khóa index <code>emailNormalized</code> giống nhau theo quy tắc so sánh của index. Đây là một lớp bảo vệ quan trọng trước race condition: hai instance Java cùng kiểm tra email chưa tồn tại rồi insert đồng thời không thể cùng tạo hai khóa unique giống nhau chỉ bằng “check trước rồi ghi”.

Tuy nhiên, index đơn như trên **không phù hợp** nếu email có thể trùng giữa tenant A và tenant B. Khi đó khóa cần gồm cả tenant.

### 8.2. Compound unique index cho multi-tenant

~~~javascript
db.users.createIndex(
  { tenantId: 1, emailNormalized: 1 },
  {
    unique: true,
    name: "uq_users_tenant_email"
  }
);
~~~

Ý nghĩa: cặp <code>(tenantId, emailNormalized)</code> phải duy nhất. Một email có thể xuất hiện ở hai tenant khác nhau nếu yêu cầu nghiệp vụ cho phép.

Một mô hình request:

~~~text
Tenant A, a@example.com  -> OK
Tenant B, a@example.com  -> OK
Tenant A, a@example.com  -> DUPLICATE KEY
~~~

Với sharded collection, việc tạo unique index có những giới hạn liên quan shard key và cấu hình cụm; nhiều trường hợp unique index phải có shard key làm tiền tố theo quy tắc hỗ trợ của MongoDB. Không mặc định compound unique index bất kỳ sẽ có cùng bảo đảm trên mọi chiến lược sharding.

### 8.3. Null và missing field: bẫy phổ biến

MongoDB single-field unique index ghi nhận giá trị thiếu field dưới dạng khóa <code>null</code> theo semantics của index. Vì vậy, một **unique single-field index** thông thường không cho phép vô số document đều thiếu field được index hoặc chứa null: có thể phát sinh duplicate-key error.

Ví dụ:

~~~javascript
db.users.insertOne({
  _id: "u1", name: "Anonymous 1"
});

db.users.insertOne({
  _id: "u2", name: "Anonymous 2"
});

// Nếu có unique index thông thường trên emailNormalized
// thì hai document thiếu emailNormalized có thể xung đột.
~~~

Với compound unique index, xét **tổ hợp khóa**: các document có missing/null ở một thành phần có thể tồn tại nếu tổ hợp còn lại khác nhau; không suy logic của single-field index nguyên xi cho mọi compound index.

**Bài học:** nếu email là tùy chọn, phải quyết định xem unique chỉ áp dụng cho user có email hay áp dụng cả null/missing. Không trông cậy vào hành vi ngầm của dữ liệu thiếu field.

### 8.4. Partial unique index

Nếu chỉ muốn unique cho những document có emailNormalized là string:

~~~javascript
db.users.createIndex(
  { tenantId: 1, emailNormalized: 1 },
  {
    unique: true,
    name: "uq_users_tenant_email_present",
    partialFilterExpression: {
      emailNormalized: { $type: "string" }
    }
  }
);
~~~

Khi đó chỉ những document **đáp ứng partial filter** mới được đưa vào index và chịu giới hạn uniqueness từ index này. Document không có emailNormalized hoặc kiểu khác sẽ không tham gia, nhưng vẫn cần schema validation để loại dữ liệu sai kiểu nếu nghiệp vụ không cho phép.

Không thể dùng một partial index làm bảo vệ toàn bộ collection khi filter chỉ phủ một nhóm document. Ngoài ra, query planner chỉ dùng partial index trong những trường hợp query thỏa điều kiện thích hợp, vì dùng index thiếu một phần dữ liệu có thể cho kết quả không đầy đủ.

### 8.5. Unique không tự xử lý normalization

<code>"Alice@Example.com"</code> và <code>"alice@example.com"</code> có phải cùng một tài khoản? Điều này do **quy tắc nghiệp vụ và collation/normalization** xác định, không chỉ do unique index.

Hai hướng:

1. Lưu <code>emailNormalized</code> theo quy tắc normalization được thống nhất, đặt unique index trên field đó.
2. Dùng collation phù hợp cho so sánh không phân biệt chữ hoa/thường theo yêu cầu, và tạo/query index với collation tương ứng.

Ví dụ collation:

~~~javascript
db.users.createIndex(
  { email: 1 },
  {
    unique: true,
    collation: { locale: "en", strength: 2 }
  }
);
~~~

Một query muốn tận dụng index có collation riêng thường phải dùng collation tương thích, trừ trường hợp collection default collation đã phù hợp. Collation chỉ giải quyết quy tắc so sánh theo locale/cấp độ; không thay thế quy tắc chuẩn hóa email mà doanh nghiệp đã chọn. Đặc biệt, không nên mặc định mọi email address phải xử lý case-insensitive giống nhau trong mọi bối cảnh giao thức.

### 8.6. Unique index build thất bại nếu dữ liệu đã trùng

Nếu collection đã có hai user trùng khóa, tạo unique index có thể lỗi. Không tự động xóa “bản trùng” ngẫu nhiên trong production; cần:

1. Xác định business owner, trường khóa và quy tắc canonical value.
2. Phát hiện duplicate và trường thiếu/null.
3. Quyết định merge/reject/fix data với audit.
4. Dừng hoặc kiểm soát write phát sinh duplicate trong giai đoạn migration.
5. Tạo index và xác minh, rồi mới triển khai code trông cậy vào invariant đó.

### 8.7. Java: unique index và xử lý duplicate key

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import com.mongodb.MongoWriteException;
import org.bson.Document;

MongoCollection<Document> users =
        database.getCollection("users");

users.createIndex(
        Indexes.ascending("tenantId", "emailNormalized"),
        new IndexOptions()
                .name("uq_users_tenant_email")
                .unique(true));

try {
    users.insertOne(new Document("_id", "usr-201")
            .append("tenantId", "tenant-a")
            .append("emailNormalized", "a@example.com"));
} catch (MongoWriteException failure) {
    // Trong production: phân loại error code trước khi quyết định
    // đây là xung đột unique hay lỗi ghi khác.
    throw failure;
}
~~~

Chỉ bắt <code>MongoWriteException</code> rồi trả “email đã tồn tại” cho **mọi** lỗi là sai: cần kiểm tra duplicate key error code (thường là 11000) và index liên quan, đồng thời lưu ý các loại exception khác (bulk write, write concern, timeout).

Unique index bảo vệ tập khóa nhưng không tự cung cấp tính **idempotent** cho mọi command. Với retry sau timeout, cần ID/operation key ổn định và xác minh document đã tồn tại có cùng payload/ý định nghiệp vụ hay không.

## 9. Chỉ mục đa khóa (multikey index): field array

### 9.1. Một field là array, index có thể là multikey

~~~javascript
db.products.createIndex({ tags: 1 });
~~~

Nếu <code>tags</code> chứa array, MongoDB tạo multikey index trên các giá trị phần tử phù hợp. Ví dụ document:

~~~javascript
{
  _id: "P-101",
  tags: ["java", "nosql", "database"]
}
~~~

Một query:

~~~javascript
db.products.find({ tags: "nosql" });
~~~

có thể sử dụng index để tìm product có phần tử <code>"nosql"</code>. MongoDB xử lý index entries của array và kết quả document theo semantics phù hợp, không tự trả một document nhiều lần chỉ vì index có nhiều phần tử trùng.

### 9.2. Compound multikey index

Nếu thường lọc sản phẩm theo category và tag:

~~~javascript
db.products.createIndex({
  category: 1,
  tags: 1
});
~~~

Query:

~~~javascript
db.products.find({
  category: "book",
  tags: "database"
});
~~~

Đây là compound index có field <code>tags</code> là array, nên trở thành multikey khi dữ liệu có array. Một index có thể đồng thời là **compound** và **multikey**; các loại index trong đề bài không phải năm nhóm loại trừ nhau.

### 9.3. Giới hạn “parallel arrays”

MongoDB có ràng buộc quan trọng đối với compound multikey index: một document không thể có **nhiều field index độc lập là array** gây index trên parallel arrays không được hỗ trợ.

Ví dụ nguy hiểm:

~~~javascript
{
  _id: "P-201",
  tags: ["java", "nosql"],
  colors: ["red", "blue"]
}
~~~

Một compound index <code>{tags:1, colors:1}</code> có thể không tạo được khi có document chứa cả hai field dạng array; nếu index được tạo trước trong dữ liệu chưa vi phạm, những document sau có cấu trúc không phù hợp có thể bị từ chối khi ghi.

Không suy mọi field array đều có thể ghép tự do. Cần mô hình hóa dữ liệu theo truy vấn và xác minh giới hạn multikey của server đang dùng.

### 9.4. Array of embedded documents và $elemMatch

Giả sử đơn có các dòng sản phẩm:

~~~javascript
{
  _id: "ord-3001",
  lines: [
    { sku: "P-101", qty: 1 },
    { sku: "P-102", qty: 8 }
  ]
}
~~~

Yêu cầu: đơn có **cùng một dòng hàng** chứa <code>sku="P-101"</code> và <code>qty &gt;= 5</code>.

Truy vấn sau có thể **sai ngữ nghĩa**:

~~~javascript
db.orders.find({
  "lines.sku": "P-101",
  "lines.qty": { $gte: 5 }
});
~~~

Vì điều kiện SKU có thể đúng ở phần tử đầu và qty có thể đúng ở phần tử thứ hai, document vẫn phù hợp theo semantics truy vấn nhiều dot-path độc lập.

Dùng <code>$elemMatch</code> để buộc điều kiện thuộc cùng một array element:

~~~javascript
db.orders.find({
  lines: {
    $elemMatch: {
      sku: "P-101",
      qty: { $gte: 5 }
    }
  }
});
~~~

Có thể cân nhắc index theo hai đường dẫn trong cùng array of embedded documents:

~~~javascript
db.orders.createIndex({
  "lines.sku": 1,
  "lines.qty": 1
});
~~~

Trường hợp các key index cùng đi qua **một array path chung** khác với hai parallel arrays độc lập. Tuy nhiên việc index có thể sử dụng compound bounds tốt đến đâu phụ thuộc <code>$elemMatch</code>, index shape và query plan. Dùng <code>explain</code> để đo số keys/docs examined.

### 9.5. Multikey không tự đảm bảo mọi thứ tự sort

Array có nhiều phần tử và MongoDB index có thể tạo nhiều khóa index từ cùng document. Sort trên field array hoặc kết hợp filter/range có các quy tắc riêng. Không suy rằng compound multikey index sẽ luôn loại bỏ bước sort và luôn có covered query. Cần xem plan, đặc biệt nếu projection trả field array.

### 9.6. Unique multikey index có ngữ nghĩa dễ gây nhầm

Nếu đặt <code>unique:true</code> trên field array, uniqueness liên quan **khóa index giữa các document khác nhau**. Các giá trị lặp tạo từ **cùng một document** có thể không làm nó vi phạm unique multikey index theo cách mà ta kỳ vọng khi đọc “mọi phần tử của array phải duy nhất”.

Ví dụ một user có <code>aliases:["a","a"]</code> không được unique multikey index tự biến thành validator cấm phần tử trùng trong cùng document. Nếu nghiệp vụ cần mỗi alias trong array chỉ xuất hiện một lần trong document, cần quy tắc cập nhật/validation riêng. Nếu cần uniqueness giữa user, phải xác định ranh giới và schema rõ ràng.

## 10. TTL index: tự động xóa document hết hạn

TTL (**Time To Live**) index là chỉ mục đặc biệt giúp MongoDB dọn document cũ theo thời gian. Nó hữu ích cho session, temporary tokens, dữ liệu trung gian hoặc những loại event có chính sách retention rõ ràng.

### 10.1. Hai mô hình thời hạn

**Mô hình A — Hết hạn sau thời gian tính từ mốc gốc**

~~~javascript
db.sessions.createIndex(
  { createdAt: 1 },
  { expireAfterSeconds: 3600 }
);
~~~

Document đủ điều kiện hết hạn khi <code>createdAt + 3600 giây</code> đã qua. Cần <code>createdAt</code> lưu dưới dạng BSON Date hợp lệ.

**Mô hình B — Hết hạn tại mốc expiresAt đã tính trước**

~~~javascript
db.sessions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);
~~~

Với <code>expireAfterSeconds:0</code>, MongoDB dùng <code>expiresAt</code> như thời điểm hết hạn. Mô hình này phù hợp khi mỗi session/token có hạn khác nhau.

### 10.2. Trường phải có BSON Date

~~~javascript
db.sessions.insertOne({
  _id: "sess-101",
  userId: "usr-101",
  expiresAt: ISODate("2026-11-29T10:00:00Z")
});
~~~

Một string như <code>"2026-11-29T10:00:00Z"</code> không đồng nghĩa BSON Date. Nếu document không có field TTL hoặc field có kiểu không phù hợp, không được kỳ vọng nó sẽ hết hạn đúng như thiết kế. Với array chứa giá trị Date, MongoDB còn có semantics riêng theo phần tử date sớm nhất; vì vậy nên dùng một field Date đơn trị để tránh vô tình xóa sớm.

### 10.3. TTL monitor xóa bất đồng bộ

**TTL index không phải bộ hẹn giờ xóa document chính xác từng mili giây.** MongoDB có cơ chế nền kiểm tra và xóa document đủ điều kiện, chịu ảnh hưởng tải, số lượng document hết hạn và tiến độ xóa. Document có thể vẫn tồn tại một khoảng sau <code>expiresAt</code>.

Với token truy cập hoặc phiên có yêu cầu an ninh, API cần kiểm tra hạn sử dụng khi đọc/xác thực:

~~~javascript
db.sessions.findOne({
  _id: "sess-101",
  expiresAt: { $gt: new Date() }
});
~~~

Điều kiện <code>$gt</code> ở đây chủ động loại session đã quá hạn ngay cả khi TTL monitor chưa xóa vật lý. Dùng **mốc thời gian đáng tin cậy**, cân nhắc clock skew và timezone; MongoDB BSON Date biểu diễn thời điểm UTC đến mili giây, không giữ zone ID.

### 10.4. TTL index chủ yếu dùng một field ngày

TTL index thông thường của MongoDB yêu cầu specification phù hợp với **một field**. Không thiết kế compound TTL kiểu <code>{tenantId:1, expiresAt:1}</code> rồi kỳ vọng MongoDB sẽ tự xóa theo tenant và expiresAt như compound query index. Có các trường hợp TTL đặc biệt/partial TTL phụ thuộc tính năng time-series và phiên bản, nhưng phải kiểm tra phạm vi hỗ trợ riêng.

Nếu query thường lọc <code>userId</code> và <code>expiresAt</code>, có thể cần **một index truy vấn khác** ngoài single-field TTL index:

~~~javascript
db.sessions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);

// Index riêng cho truy vấn phiên hợp lệ theo user.
db.sessions.createIndex({
  userId: 1, expiresAt: 1
});
~~~

Càng nhiều index càng có chi phí ghi và bộ nhớ; chỉ thêm index truy vấn khi access pattern thực tế cần.

### 10.5. Java: tạo TTL index và lưu Date đúng kiểu

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import org.bson.Document;

import java.time.Instant;
import java.util.Date;
import java.util.concurrent.TimeUnit;

MongoCollection<Document> sessions =
        database.getCollection("sessions");

sessions.createIndex(
        Indexes.ascending("expiresAt"),
        new IndexOptions()
                .name("ttl_sessions_expiresAt")
                .expireAfter(0L, TimeUnit.SECONDS));

Instant expiry = Instant.now().plusSeconds(3600);

sessions.insertOne(
        new Document("_id", "sess-101")
                .append("userId", "usr-101")
                .append("expiresAt", Date.from(expiry)));
~~~

Ví dụ sử dụng **MongoDB Java Sync Driver** và <code>java.util.Date</code> để driver lưu BSON Date. Nếu application sử dụng <code>java.time.Instant</code> qua POJO, cần kiểm tra codec/mapping tương ứng. Không biến <code>Instant</code> thành String rồi trông cậy TTL hiểu nó như ngày.

### 10.6. TTL và retention không đồng nghĩa pháp lý xóa dữ liệu

Dữ liệu đã hết TTL có thể còn trong backup, bản replica, log hoặc nguồn event khác theo retention policy. Nếu nghiệp vụ yêu cầu xóa dữ liệu cá nhân trên toàn hệ thống, phải thiết kế lifecycle, backup retention và chính sách xóa có kiểm chứng. TTL chỉ xử lý những document đủ điều kiện **trong collection theo phạm vi của nó**.

### 10.7. TTL index trên collection chứa nhiều dữ liệu quá hạn

Khi mới bật TTL trên collection có số lượng lớn document đã hết hạn, MongoDB có thể bắt đầu xóa nhiều bản ghi, tạo tải write/I/O và ảnh hưởng các query khác. Trước khi rollout, ước tính số document hết hạn, kiểm tra bản sao lưu và thực hiện migration/dọn dẹp có giới hạn theo kế hoạch.

## 11. Năm nhóm chỉ mục: bảng phân biệt nhanh

| Loại/đặc tính | Ví dụ | Mục tiêu | Giới hạn trọng tâm |
|---|---|---|---|
| **Single-field** | <code>{customerId:1}</code> | Filter/sort theo một trường | Không đủ cho mọi filter + sort khác |
| **Compound** | <code>{customerId:1,status:1,createdAt:-1}</code> | Kết hợp điều kiện và sort; tận dụng prefix | Thứ tự khóa và hướng sort quyết định lợi ích |
| **Unique** | <code>{tenantId:1,emailNormalized:1}</code>, unique | Bảo vệ khóa nghiệp vụ không trùng | Null/missing, collation, partial, sharded constraints |
| **Multikey** | <code>{tags:1}</code> khi tags là array | Query theo phần tử array | Parallel arrays, bounds, sort và uniqueness đặc thù |
| **TTL** | <code>{expiresAt:1}</code>, expireAfterSeconds=0 | Dọn dữ liệu theo thời gian | Xóa không tức thời, yêu cầu BSON Date, không thay validation |

Một chỉ mục có thể thuộc nhiều đặc tính: <code>{tenantId:1, aliases:1}</code> có thể vừa compound, multikey và unique nếu cấu hình/dữ liệu cho phép. TTL có ràng buộc đặc biệt, không tùy ý gắn vào một compound index thông thường.

## 12. Một lớp Java quản lý index theo collection

Đoạn sau minh họa MongoDB Java Sync Driver dòng 5.x với <code>MongoDatabase</code> đã được tạo từ **MongoClient dùng chung**. Việc tạo index là thao tác quản trị cần chạy trong migration/startup phase phù hợp, không thực thi trên mỗi request.

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import org.bson.Document;

import java.util.concurrent.TimeUnit;

final class ShopIndexBootstrap {
    private final MongoDatabase database;

    ShopIndexBootstrap(MongoDatabase database) {
        this.database = database;
    }

    void ensureIndexes() {
        MongoCollection<Document> orders =
                database.getCollection("orders");

        MongoCollection<Document> users =
                database.getCollection("users");

        MongoCollection<Document> products =
                database.getCollection("products");

        MongoCollection<Document> sessions =
                database.getCollection("sessions");

        // Query: latest PAID orders of a customer.
        orders.createIndex(
                Indexes.compoundIndex(
                        Indexes.ascending("customerId", "status"),
                        Indexes.descending("createdAt", "_id")),
                new IndexOptions()
                        .name("idx_orders_customer_status_recent"));

        // Uniqueness within a tenant.
        users.createIndex(
                Indexes.ascending("tenantId", "emailNormalized"),
                new IndexOptions()
                        .name("uq_users_tenant_email")
                        .unique(true));

        // MongoDB tự nhận biết multikey khi tags là array.
        products.createIndex(
                Indexes.compoundIndex(
                        Indexes.ascending("category"),
                        Indexes.ascending("tags")),
                new IndexOptions()
                        .name("idx_products_category_tags"));

        // Document expires at its expiresAt timestamp.
        sessions.createIndex(
                Indexes.ascending("expiresAt"),
                new IndexOptions()
                        .name("ttl_sessions_expiry")
                        .expireAfter(0L, TimeUnit.SECONDS));
    }
}
~~~

### 12.1. Điểm cần chú ý khi dùng bootstrap

- Nếu <code>users.emailNormalized</code> là tùy chọn, **unique index thông thường trong ví dụ không phù hợp** cho mọi bộ dữ liệu. Cần schema bắt buộc field hoặc thay bằng partial unique index đã thảo luận.
- Một index đã tồn tại với cùng tên nhưng specification/options khác có thể gây lỗi; <code>createIndex</code> không phải công cụ tự động “sửa mọi index khác biệt”.
- Khi chạy nhiều instance service, không nên để tất cả đồng thời triển khai index phức tạp mà không có kế hoạch migration/schema ownership.
- Build index trên collection lớn có thể tiêu tốn tài nguyên. Cần kiểm tra quyền <code>createIndex</code>, tải production và kế hoạch rollback.
- Java driver chỉ đưa lệnh tạo index; phải đọc lại metadata và execution plan để xác nhận index thật sự được tạo và được dùng.

### 12.2. Biến thể partial unique bằng Java

~~~java
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import org.bson.Document;

users.createIndex(
        Indexes.ascending("tenantId", "emailNormalized"),
        new IndexOptions()
                .name("uq_users_tenant_email_present")
                .unique(true)
                .partialFilterExpression(
                        new Document("emailNormalized",
                                new Document("$type", "string"))));
~~~

Chỉ dùng **một chiến lược uniqueness chủ đạo** cho cùng yêu cầu: nếu đã có unique index thường, việc thêm partial unique không làm unique index thường biến mất. Phải migration index cũ có kiểm soát sau khi đã xác minh hệ quả thay đổi invariant.

## 13. Java: dùng filter, sort, projection và limit khớp index

Sau khi tạo compound index cho orders, viết query gửi đầy đủ điều kiện xuống MongoDB:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import com.mongodb.client.model.Sorts;
import org.bson.Document;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;

final class MongoRecentPaidOrders {
    private final MongoCollection<Document> orders;

    MongoRecentPaidOrders(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    List<Document> findRecent(
            String customerId,
            Instant fromInclusive,
            int pageSize) {

        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException(
                    "pageSize must be between 1 and 100");
        }

        return orders.find(Filters.and(
                    Filters.eq("customerId", customerId),
                    Filters.eq("status", "PAID"),
                    Filters.gte("createdAt",
                            Date.from(fromInclusive))))
                .projection(Projections.include(
                        "_id", "createdAt", "totalCents"))
                .sort(Sorts.orderBy(
                        Sorts.descending("createdAt"),
                        Sorts.descending("_id")))
                .limit(pageSize)
                .into(new ArrayList<>());
    }
}
~~~

Giải thích:

1. <code>Filters</code> tạo BSON predicate; không ghép trực tiếp đầu vào người dùng thành chuỗi JSON.
2. <code>sort</code> bám hướng khóa của compound index.
3. <code>limit</code> giới hạn số document trả, không dùng Java <code>stream().limit()</code> sau khi đã tải toàn bộ dữ liệu.
4. <code>projection</code> chỉ trả những field cần; ở ví dụ này <code>totalCents</code> **không có trong index** được tạo ở phần trước nên query không mặc nhiên là covered.
5. <code>createdAt</code> là BSON Date: truyền <code>Date.from(Instant)</code> để giữ so sánh thời gian đúng kiểu, có độ chính xác mili giây.

### 13.1. Vì sao index có thể vẫn FETCH?

Tập field đã select là <code>_id</code>, <code>createdAt</code> và <code>totalCents</code>. Index hiện chứa <code>customerId</code>, <code>status</code>, <code>createdAt</code>, <code>_id</code>, nhưng **thiếu totalCents**. MongoDB có thể dùng index để lọc và sắp xếp, rồi FETCH các document phù hợp để lấy tổng tiền.

Nếu query thực sự là hot path và index cover đem lại lợi ích, có thể cân nhắc thêm <code>totalCents</code> vào một index khác. Nhưng mỗi field thêm lại làm tăng kích thước index và chi phí ghi. Đừng đổi index khi chưa có số liệu.

### 13.2. Java: truy vấn array cùng phần tử

~~~java
import com.mongodb.client.model.Filters;
import org.bson.Document;

var matchingLines = orders.find(
        Filters.elemMatch(
                "lines",
                Filters.and(
                        Filters.eq("sku", "P-101"),
                        Filters.gte("qty", 5))));

for (Document order : matchingLines.limit(100)) {
    System.out.println(order.getString("_id"));
}
~~~

Với <code>$elemMatch</code>, hai điều kiện áp dụng cho **cùng embedded document** trong array <code>lines</code>. Việc có multikey index phù hợp có thể giảm scan, nhưng phải xem plan thay vì tin rằng index luôn được sử dụng tối ưu.

## 14. Đọc explain: bằng chứng thay vì đoán

### 14.1. Chạy explain("executionStats") trong mongosh

~~~javascript
db.orders.find({
  customerId: "cust-01",
  status: "PAID"
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20).explain("executionStats");
~~~

Những chỉ số thường đáng quan tâm:

| Thông tin | Ý nghĩa thực dụng |
|---|---|
| <code>winningPlan</code> | Kế hoạch optimizer chọn; xem stage và index dùng |
| <code>IXSCAN</code> | Có bước quét index |
| <code>COLLSCAN</code> | Có bước quét collection |
| <code>FETCH</code> | Có bước truy cập document ngoài index |
| <code>SORT</code> | Có bước sắp xếp; kiểm tra chi phí và điều kiện có bị blocking không |
| <code>totalKeysExamined</code> | Số khóa index được duyệt |
| <code>totalDocsExamined</code> | Số document được xét |
| <code>nReturned</code> | Số kết quả được trả |
| <code>executionTimeMillis</code> | Thời gian theo môi trường/plan, không đồng nhất với latency HTTP |

Dạng stage/plan có thể khác theo MongoDB version và query execution engine. Không được yêu cầu mọi phiên bản phải có cùng cấu trúc JSON.

### 14.2. Ví dụ suy luận từ số liệu

Giả định hai phương án truy vấn cùng trả 20 document:

| Metric | Không index phù hợp | Compound index phù hợp |
|---|---:|---:|
| <code>nReturned</code> | 20 | 20 |
| <code>totalDocsExamined</code> | 400.000 | 20 |
| <code>totalKeysExamined</code> | 0 | 20 |
| Bước sort | Có thể cần sort lớn | Có thể đáp ứng từ index |
| Payload trả về | Tương tự nếu projection/limit giống nhau | Tương tự |

Các số trong bảng là **minh họa**, không phải benchmark đo thực tế hay bảo đảm MongoDB luôn đạt các giá trị này. Nó cho thấy dù network payload của hai query tương tự, CPU/I/O server có thể rất khác vì index.

### 14.3. Tránh chỉ nhìn một chỉ số

<code>nReturned</code> nhỏ chưa đủ: query có thể quét rất nhiều khóa. <code>IXSCAN</code> xuất hiện cũng chưa đủ: nếu quét toàn bộ index hoặc FETCH hàng loạt document rồi filter, chi phí vẫn có thể lớn.

Xem cả:

- Tỷ lệ keys/docs examined trên nReturned.
- Có blocking sort hay không.
- Số document phải FETCH.
- Độ trễ p95/p99 khi tải tăng.
- Kích thước index, cache pressure, lượng write.
- Selectivity khác nhau giữa các tenant/status.
- Sự khác nhau giữa query điển hình và outlier/large customer.

## 15. Java: kiểm kê index và quan sát metadata

MongoDB Sync Driver cho phép liệt kê index:

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;

MongoCollection<Document> orders =
        database.getCollection("orders");

for (Document index : orders.listIndexes()) {
    System.out.println(index.toJson());
}
~~~

Các document metadata có thể chứa tên, specification, options như <code>unique</code>, <code>expireAfterSeconds</code>, <code>partialFilterExpression</code> và nhiều trường khác tùy index. Dùng dữ liệu này để kiểm tra schema drift giữa dev/staging/production.

### 15.1. Không bắt đầu bằng hint()

Có thể dùng hint trong một số bài đo/điều tra khi cần ép planner thử index cụ thể, nhưng không nên hard-code hint vào mọi query từ đầu. Nếu index bị đổi tên hoặc bị xóa, query có thể thất bại; ép index kém có thể làm plan tệ hơn. Để optimizer chọn mặc định, dùng đo lường có kiểm soát trước khi chỉ định hint.

### 15.2. Index stats và unused index

MongoDB cung cấp công cụ quan sát như <code>$indexStats</code> và hệ thống profiler/monitoring để hiểu việc sử dụng index. Một index “không được dùng” trong vài giờ chưa chắc vô ích: nó có thể phục vụ job tháng/quý hoặc bảo vệ uniqueness. Unique index có giá trị **bảo vệ dữ liệu** ngay cả khi rất ít query dùng nó.

Đừng xóa index chỉ dựa trên bộ đếm access thấp mà không đối chiếu yêu cầu integrity và mọi workload.

## 16. Chi phí tạo và duy trì index trong production

### 16.1. Index tăng đọc nhưng thường làm ghi đắt hơn

Mỗi insert vào <code>orders</code> phải cập nhật những index áp dụng. Khi field được index bị thay đổi, các khóa index tương ứng có thể cần cập nhật. Delete cũng tác động đến index. Chỉ mục lớn dùng thêm storage và memory cache, có thể tăng write amplification và thời gian backup/restore.

Với mười index trên một collection write-heavy, chi phí có thể khác nhiều so với hai index thiết yếu. Không có ngưỡng “tối đa N index cho mọi collection”; hãy đo throughput và latency theo dữ liệu thực.

### 16.2. Index build trên collection lớn

Tạo index khi collection có hàng chục triệu document có thể:

- Tốn CPU, memory, disk và I/O.
- Tạo thêm tải cho replication và storage.
- Tiêu tốn thời gian build, đặc biệt với unique validation hoặc multikey array lớn.
- Thất bại nếu có duplicate, thiếu dung lượng hoặc specification không hợp lệ.
- Có thay đổi về mức độ ảnh hưởng concurrent reads/writes tùy phiên bản và topology.

Quy trình rollout nên có staging rehearsal, quan sát tài nguyên, thời điểm phù hợp, rollback plan và migration owner rõ ràng. Không nên tự động build index mới trong mọi pod service lúc autoscale.

### 16.3. Thay đổi index không phải chỉ sửa Java code

Giả sử index cũ:

~~~javascript
db.orders.createIndex({ customerId: 1 });
~~~

Và cần thay bằng:

~~~javascript
db.orders.createIndex({
  customerId: 1, status: 1, createdAt: -1
});
~~~

Đừng xóa index cũ ngay khi deploy code mới. Trước tiên build index mới, xác minh query plan và metric, đánh giá workload dùng index cũ; sau đó mới quyết định bỏ index cũ nếu không còn cần. Với quy mô lớn, quá trình chuyển đổi phải xét áp lực tài nguyên và ảnh hưởng lên những tác vụ khác.

### 16.4. Unique migration cần vệ sinh dữ liệu

Nếu emailNormalized đang có duplicate, việc bật unique không tự sửa dữ liệu. Nên có bước thống kê duplicate và quy tắc xử lý rõ ràng, nhất là trường hợp null/missing và khác cách normalize. Index migration phục vụ cả **tính đúng đắn dữ liệu** chứ không chỉ tốc độ đọc.

### 16.5. TTL rollout có thể tạo tải xóa lớn

Trước khi thêm TTL cho <code>expiresAt</code> trên collection có nhiều năm dữ liệu, cần đếm/sampling bản ghi đã hết hạn, chuẩn bị backup, ước lượng I/O và tác động thay đổi retention. Một TTL index có thể kích hoạt việc xóa backlog rất lớn theo tiến trình nền.

## 17. Quy tắc dữ liệu làm thay đổi hiệu quả index

### 17.1. Data type phải nhất quán

Nếu <code>createdAt</code> ở một số document là BSON Date, số khác là String, query range bằng Date sẽ không có cùng nghĩa trên mọi document. Index không tự biến String thành Date. Nên chuẩn hóa schema và migration dữ liệu.

### 17.2. Collation phải khớp mục tiêu so sánh

Index với collation case-insensitive có thể không được dùng tối ưu cho query không chỉ định collation tương ứng. Chọn quy tắc so sánh theo sản phẩm, sau đó dùng nhất quán khi tạo index, ghi và truy vấn. Không dùng <code>toLowerCase()</code> không kiểm soát cho toàn bộ Unicode nếu nghiệp vụ đòi normalization đặc biệt.

### 17.3. Null và missing có thể khác trong business rule

MongoDB có semantics truy vấn và index cho null/missing, nhưng business code có thể phân biệt “không đăng ký email” với “email đã bị xóa” hoặc “email null bị lỗi mapping”. Unique index thông thường không thay thế schema validator.

### 17.4. Array càng lớn, multikey index càng nặng

Một document có array hàng nghìn phần tử có thể sinh nhiều index entries và tác động thời gian cập nhật, lưu trữ. Nếu array thường tăng không giới hạn hoặc cần truy vấn độc lập từng phần tử, có thể cân nhắc tách thành collection theo access pattern.

### 17.5. Truy vấn không sargable hoặc regex

Một số biểu thức xử lý field qua phép biến đổi, regex không có tiền tố phù hợp hoặc các filter tính toán phức tạp có thể không tận dụng B-tree index như equality/range thông thường. Không thêm B-tree index rồi kỳ vọng mọi truy vấn tìm kiếm tự được tối ưu; nếu search là use case chính, đánh giá cơ chế indexing/search thích hợp và quy mô triển khai.

## 18. Phân trang và index: tránh sort không ổn định

Offset pagination:

~~~javascript
db.orders.find({
  customerId: "cust-01",
  status: "PAID"
}).sort({
  createdAt: -1,
  _id: -1
}).skip(10000).limit(20);
~~~

Cách này vẫn phải xử lý/đi qua nhiều kết quả trước offset. Với trang sâu, chi phí có thể tăng và dữ liệu thay đổi giữa các request có thể tạo trùng/bỏ sót.

### 18.1. Keyset pagination

Sau khi trang trước kết thúc ở <code>(lastCreatedAt, lastId)</code>, trang tiếp theo theo thứ tự giảm dần cần điều kiện lexicographic:

~~~javascript
db.orders.find({
  customerId: "cust-01",
  status: "PAID",
  $or: [
    { createdAt: { $lt: ISODate("2026-11-20T10:00:00Z") } },
    {
      createdAt: ISODate("2026-11-20T10:00:00Z"),
      _id: { $lt: "ord-0900" }
    }
  ]
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20);
~~~

Các kiểu dữ liệu <code>createdAt</code> và <code>_id</code> phải phù hợp với sort và cursor. Nếu ID là <code>ObjectId</code>, cursor phải giữ ObjectId, không tự chuyển thành string rồi so khác kiểu. Compound index theo customer/status/createdAt/_id có thể hỗ trợ các nhánh filter, nhưng cần kiểm tra plan thực tế vì <code>$or</code> có thể được tối ưu theo cách khác nhau.

Keyset pagination thường tốt hơn offset lớn nhưng **không tự tạo snapshot nhất quán** khi dữ liệu tiếp tục được ghi/cập nhật. Cần hợp đồng về thay đổi trong lúc phân trang.

## 19. Test correctness: chỉ mục không thay thế kiểm thử kết quả

### 19.1. Các case test cần có

| Nhóm index | Test cơ bản | Test ranh giới |
|---|---|---|
| Single-field | Filter customerId trả đúng kết quả | Không có match, field missing, dữ liệu rất lệch phân phối |
| Compound | Filter equality, sort và limit đúng | Cùng createdAt, đảo hướng sort, query bỏ prefix |
| Unique | Hai document trùng khóa bị chặn | Null/missing, tenant khác nhau, concurrent inserts, partial filter |
| Multikey | Query tag có phần tử phù hợp | Array rỗng, tag trùng, hai điều kiện ở khác phần tử |
| TTL | Document có expiresAt là Date đủ điều kiện xóa | expiresAt là String/missing, thời điểm ngay biên, TTL chưa xóa |
| Covered query | Explain cho thấy giảm FETCH khi phù hợp | Thêm một field ngoài index khiến plan thay đổi |
| Migration | Index mới được tạo và query dùng được | Dữ liệu cũ duplicate, thiếu quyền, index specification conflict |

**Quan trọng:** test duy nhất bằng việc “MongoDB trả đúng dữ liệu” chưa đủ chứng minh index đã dùng hiệu quả. Cần test correctness **và** đo query plan/performance riêng.

### 19.2. Unit test và integration test phục vụ mục tiêu khác nhau

Unit test có thể kiểm tra hàm xây predicate hoặc validator. Integration test với MongoDB thật mới kiểm tra được unique index, multikey semantics, TTL monitor, collation, BSON type, query plan và hành vi cạnh tranh.

Ví dụ kiến trúc test:

~~~text
JUnit 5
  |
  +-- MongoDB Testcontainers / test deployment cô lập
       |
       +-- Chuẩn bị dữ liệu test, index, version
       +-- Insert/query và assert kết quả
       +-- Kiểm tra DuplicateKeyException / write error code
       +-- Kiểm tra listIndexes và explain
       +-- Dọn test database cô lập
~~~

Khi chạy Testcontainers, version MongoDB/driver/JDK cần được pin và tương thích. Không dùng database production làm môi trường chạy test có lệnh xóa hoặc tạo TTL.

### 19.3. Test TTL phải chấp nhận tính bất đồng bộ

Không viết một test yếu như:

~~~text
Insert expiresAt = now - 1 second
sleep(100)
assert document == null
~~~

TTL monitor chạy nền, có thể chưa thực hiện xóa. Với test TTL thực sự, nên poll trong một **deadline đủ lớn** và thất bại nếu vượt deadline; không dùng một lần sleep cố định làm bằng chứng về ngữ nghĩa TTL. Với logic bảo mật hết hạn, hãy test riêng rằng query/API **không trả session đã hết hạn**, kể cả khi document vẫn còn vật lý.

### 19.4. Test tính duy nhất khi concurrent writes

Hai thread cùng insert user với <code>(tenant-a, emailNormalized=a@example.com)</code>. Kỳ vọng không thể cả hai commit thành công thành **hai document khác nhau cùng khóa unique**. Tuy nhiên một lỗi timeout có thể có unknown outcome; cần xác minh document/operation ID ở trạng thái cuối, không đơn giản kết luận mọi exception là duplicate.

### 19.5. Đo trên dữ liệu đại diện

Thử với:

- Ít document và hàng triệu document.
- Một tenant có 50% dữ liệu; các tenant khác rất nhỏ.
- Status PAID chiếm 1%, 50%, 99%.
- Array tags có 2 phần tử so với 200 phần tử.
- Một lượng lớn sessions đã hết hạn khi bật TTL.
- Nhiều writer đồng thời và query trong thời gian build index.

Tỷ lệ dữ liệu và concurrency có thể quyết định một index hữu ích ở dev nhưng kém ở production.

## 20. Troubleshooting qua biểu hiện

### 20.1. “Đã tạo index mà truy vấn vẫn chậm”

Đọc <code>explain("executionStats")</code>, kiểm tra index key order, prefix, filter, sort, collation và lượng document/keys examined. Một index không phù hợp với query shape sẽ không tự tạo phép tối ưu mong muốn. Cần xem cả tải server, memory/cache và network.

### 20.2. “Unique index không tạo được”

Kiểm tra duplicate data, missing/null, kiểu field và collation. Với compound unique index, kiểm tra **tổ hợp** khóa. Nếu dữ liệu nằm trên sharded collection, kiểm tra shard key restrictions. Đừng xóa dữ liệu tùy ý chỉ để index build pass.

### 20.3. “Hai user thiếu email gây duplicate key”

Unique single-field index thông thường có semantics null/missing. Cân nhắc schema yêu cầu email hoặc partial unique index chỉ áp dụng khi có email hợp lệ. Phải kiểm tra cả index cũ đã tồn tại và dữ liệu legacy.

### 20.4. “Một document không được index do field là array”

Thông thường array tạo multikey; nhưng compound index trên **parallel arrays** có ràng buộc. Kiểm tra schema field, loại array và index key paths. Đừng sửa bằng cách bỏ unique hoặc nuốt write error nếu invariant vẫn cần.

### 20.5. “Query lines.sku và lines.qty trả đơn sai”

Có thể hai điều kiện đang match hai phần tử khác nhau trong cùng array. Dùng <code>$elemMatch</code> nếu cùng một phần tử phải thỏa toàn bộ điều kiện.

### 20.6. “Session vẫn còn sau expiresAt”

TTL dọn bất đồng bộ; kiểm tra xem TTL index thực sự tồn tại, specification có expireAfterSeconds đúng không, <code>expiresAt</code> có kiểu BSON Date không, TTL monitor có đang hoạt động và có backlog xóa không. Với quyền truy cập, lọc hết hạn tại query/API, không chờ xóa vật lý.

### 20.7. “Sau khi thêm index, ghi chậm hoặc disk đầy”

Kiểm tra tổng số index, kích thước, multikey entries, tần suất cập nhật field, disk I/O, cache pressure và index build/backfill. Đánh giá loại bỏ index dư thừa theo workload, **không** xóa index unique vì số lượt dùng query thấp.

### 20.8. “Index dùng trên local nhưng không dùng ở production”

Phân bố dữ liệu, statistics, workload, phiên bản engine, collation, query parameters hoặc plan cache có thể khác. Dùng explain và số liệu production an toàn, kiểm tra schema drift; không ép hint từ một lần benchmark local.

## 21. Thiết kế một bộ index tối thiểu cho cửa hàng

Dựa trên bốn use case chính, một cấu hình minh họa:

| Collection | Index | Lý do | Chi phí / điều kiện |
|---|---|---|---|
| orders | <code>{_id:1}</code> có sẵn | Lookup đơn theo ID | Unique bắt buộc cho _id |
| orders | <code>{customerId:1,status:1,createdAt:-1,_id:-1}</code> | Lọc và sort đơn của khách | Write amplification; query bỏ prefix có thể không tối ưu |
| users | <code>{tenantId:1,emailNormalized:1}</code>, unique | Không trùng email trong một tenant | Phải xác định null/missing và collation |
| products | <code>{category:1,tags:1}</code> | Tìm sản phẩm theo category/tag | Multikey entries; tránh parallel arrays |
| sessions | <code>{expiresAt:1}</code>, TTL 0 giây | Dọn session quá hạn | Xóa không tức thời; bảo mật phải check expiry |
| sessions | <code>{userId:1,expiresAt:1}</code> nếu cần | Liệt kê session còn hiệu lực của user | Index bổ sung; chỉ thêm khi workload chứng minh |

Đây là một **điểm khởi đầu kiểm thử**, không phải bộ index tối ưu bất biến. Tùy workload, có thể cần index khác cho query analytics, admin console, archive và jobs. Quan trọng là **mỗi index có truy vấn hoặc invariant cụ thể làm lý do tồn tại**.

## 22. Bài tập thực hành: từ yêu cầu đến index, Java query và explain

**Bối cảnh:** một ứng dụng Java quản lý đơn hàng, người dùng, sản phẩm và session. MongoDB là kho document. Yêu cầu đọc/ghi được mô tả như sau:

- Hiển thị 20 đơn PAID mới nhất theo khách.
- Không cho tạo trùng email đã chuẩn hóa trong cùng tenant; email có thể là tùy chọn ở giai đoạn khách chưa hoàn tất đăng ký.
- Tìm sản phẩm có tag <code>nosql</code> thuộc category <code>book</code>.
- Tìm đơn có dòng hàng SKU P-101 và số lượng ít nhất 5 **trong cùng dòng**.
- Không cho dùng session sau <code>expiresAt</code>; dữ liệu hết hạn cần tự dọn nhưng dọn trễ được chấp nhận trong giới hạn vận hành.

### Phần A — Thiết kế schema/index

1. Viết query MongoDB và chỉ rõ equality, range, sort, limit, projection.
2. Thiết kế compound index cho orders; giải thích vì sao thứ tự <code>customerId</code>, <code>status</code>, <code>createdAt</code>, <code>_id</code> phù hợp.
3. Thiết kế **partial unique index** cho email tùy chọn; test null/missing và hai tenant khác nhau.
4. Tạo multikey index cho products; chứng minh query tag chỉ cần một phần tử trong array.
5. Viết query <code>$elemMatch</code> cho dòng hàng; tạo multikey index phù hợp nếu hiệu quả sau đo.
6. Tạo TTL index trên BSON Date <code>expiresAt</code>; giải thích vì sao API vẫn cần điều kiện chưa hết hạn.

### Phần B — Java Sync Driver

Viết một lớp <code>IndexBootstrap</code> và các repository:

~~~text
MongoClient singleton
  -> MongoDatabase("shop")
     -> orders: recentPaid(customerId, from, pageSize)
     -> users: createUniqueUser(tenantId, emailNormalized)
     -> products: findByCategoryAndTag(category, tag)
     -> orders: findWithMatchingLine(sku, minQty)
     -> sessions: findActiveSession(sessionId, now)
~~~

Chỉ dùng các API và kiểu dữ liệu driver phù hợp; lưu BSON Date cho thời gian, kiểm tra duplicate key code, không tạo client/index trong mỗi request.

### Phần C — Bằng chứng hiệu năng

1. Sinh tập dữ liệu có hàng trăm nghìn orders và nhiều phân bố status/customer.
2. Đo query không index chuyên biệt (trên collection test, không xóa index production).
3. Tạo compound index, chạy <code>explain("executionStats")</code>.
4. Ghi lại keys/docs examined, nReturned, blocking sort và latency.
5. Thử projection ít field và giải thích vì sao có thể giúp payload nhưng chưa chắc loại FETCH.
6. Thử trang đầu và trang sâu; so sánh skip với keyset khi phù hợp.

### Phần D — Bằng chứng tính đúng đắn

| Bài kiểm tra | Kết quả mong đợi |
|---|---|
| Hai user cùng email/tenant | Không thể có hai document vi phạm unique index |
| Hai user cùng email khác tenant | Được phép nếu business rule cho phép |
| Nhiều user thiếu email | Không gây duplicate nếu partial index và schema được thiết kế đúng |
| Array lines có SKU ở phần tử 1, qty ở phần tử 2 | Query <code>$elemMatch</code> không match sai |
| Session expiresAt đã qua nhưng document chưa xóa | API coi session hết hiệu lực |
| TTL monitor chạy trễ | Không coi đó là lỗi security vì API đã kiểm tra expiry |
| Truy vấn sort với cùng createdAt | Dùng _id làm tie-breaker, thứ tự ổn định |
| Unique index build với dữ liệu trùng | Migration phát hiện, xử lý trước khi áp đặt invariant |
| Mỗi lần insert/update | Đánh giá overhead của toàn bộ index |
| Bỏ index cũ trong test | Xác minh plan/truy vấn liên quan không bị suy giảm bất ngờ |

### Phần E — Báo cáo

Nộp bảng gồm: query pattern, index specification, type/unique/TTL/multikey options, tài liệu giải thích trường hợp index được dùng, kết quả <code>explain</code>, số byte trả, benchmark p95 và ảnh hưởng lên throughput ghi. Với index build/migration cần ghi cả rủi ro data cleanup, rollback và backward compatibility.

**Tiêu chí đạt:** chọn được index dựa trên truy vấn và bất biến thay vì “field nào cũng index”; biết diễn giải index prefix/ESR; xử lý đúng unique/null/missing, array/<code>$elemMatch</code> và TTL bất đồng bộ; chứng minh bằng query plan và integration test, không chỉ bằng suy đoán.

## 23. Câu hỏi tự đánh giá

1. Vì sao chỉ nhìn một truy vấn trả 20 document chưa đủ kết luận nó hiệu quả?
2. Chỉ mục <code>{customerId:1}</code> khác <code>{customerId:1,status:1,createdAt:-1}</code> ở những access pattern nào?
3. Vì sao thứ tự trường trong compound index quan trọng?
4. Prefix rule nói gì nếu query chỉ lọc field thứ hai của một compound index?
5. Quy tắc ESR là gì và khi nào cần so sánh biến thể đặt range trước sort?
6. Vì sao hướng sort <code>{createdAt:-1,_id:1}</code> không đồng nhất với đảo chiều một index có hướng <code>{createdAt:-1,_id:-1}</code>?
7. Khi nào một query có thể covered và vì sao <code>_id</code> mặc định có thể phá điều kiện?
8. Index unique trên emailNormalized có bảo vệ chống hai HTTP request đồng thời insert cùng email không?
9. Tại sao index unique trên một field tùy chọn có thể gây lỗi khi nhiều document thiếu field ấy?
10. Partial unique index làm thay đổi phạm vi enforcement như thế nào?
11. Tại sao multi-tenant nên xem xét compound unique thay vì index unique email đơn?
12. Collation và email normalization có phải cùng một cơ chế không?
13. Một array <code>tags</code> làm single-field index trở thành multikey ra sao?
14. Vì sao không thể tự do tạo compound multikey index trên hai parallel arrays?
15. Nếu cần hai điều kiện đúng trong cùng một phần tử array, phải dùng toán tử nào?
16. Unique multikey index có tự bảo đảm mọi phần tử bên trong một array của một document đều khác nhau không?
17. TTL index với <code>expireAfterSeconds:0</code> yêu cầu field thời gian được biểu diễn ra sao?
18. Tại sao document đã hết TTL nhưng còn tồn tại không đồng nghĩa database lỗi hoặc session còn hợp lệ?
19. Vì sao thêm một compound index trên <code>userId</code> và <code>expiresAt</code> không thay cho TTL index một field?
20. <code>IXSCAN</code>, <code>COLLSCAN</code>, <code>FETCH</code> và <code>SORT</code> cung cấp bằng chứng gì?
21. Vì sao một index mới có thể khiến ghi chậm và disk tăng mạnh?
22. Những bước nào nên làm trước khi bật unique index cho collection cũ có dữ liệu legacy?
23. Vì sao không nên chạy <code>createIndex</code> từ mọi HTTP request?
24. Vì sao một index ít được query sử dụng vẫn có thể rất quan trọng?
25. Trong sharded collection, việc tạo unique index cần đối chiếu với shard key như thế nào?

**Kết luận:** Chỉ mục MongoDB là phần thiết kế của **truy vấn, bất biến dữ liệu và vòng đời**, không chỉ là lệnh tăng tốc. **Single-field** hỗ trợ truy cập theo một trường; **compound** tận dụng tiền tố và sort theo access pattern; **unique** bảo vệ khóa nghiệp vụ trong ranh giới đã định; **multikey** phục vụ array với ngữ nghĩa <code>$elemMatch</code> và giới hạn đặc thù; **TTL** dọn document theo thời gian nhưng không xóa tức thời và không thay điều kiện hết hạn của API. Khi ứng dụng Java dùng MongoDB, cần gắn mỗi index với lý do đo được, triển khai bằng migration có kiểm soát, xác minh bằng <code>explain</code> và integration test, đồng thời tính cả chi phí ghi, lưu trữ, bảo mật và khôi phục.
