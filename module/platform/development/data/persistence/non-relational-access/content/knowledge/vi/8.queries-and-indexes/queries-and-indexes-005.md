# Phân trang theo độ lệch hoặc theo con trỏ tùy khả năng của kho

## 1. Vì sao phân trang là quyết định về truy vấn và mô hình dữ liệu?

Một API Java trả danh sách có thể bắt đầu bằng ý tưởng đơn giản: lấy tất cả kết quả rồi cắt thành từng nhóm 20 bản ghi. Khi tập dữ liệu tăng lên hàng triệu đối tượng, cách làm này gây tốn bộ nhớ, truyền tải không cần thiết, độ trễ cao và có thể bỏ qua cơ chế chỉ mục của cơ sở dữ liệu. Ngay cả khi đã đẩy `LIMIT` xuống kho, lựa chọn cách đi tới trang tiếp theo cũng có ảnh hưởng lớn.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, chúng ta khảo sát truy cập NoSQL từ Java tới **MongoDB** (document), **Redis** (key-value), **Cassandra** (wide-column) và **Neo4j** (graph). Các kho này có mô hình sắp xếp, phân vùng, chỉ mục và API phân trang khác nhau. Vì thế, câu hỏi đúng là:

> Ứng dụng cần duyệt dữ liệu theo thứ tự và độ nhất quán nào, ở quy mô nào, và kho hiện tại hỗ trợ cơ chế lấy trang nào hiệu quả?

Bài học thuộc chương **Truy vấn và chỉ mục**, tập trung vào hai nhóm kỹ thuật:

- **Phân trang theo độ lệch** (*offset pagination*): chọn trang qua số bản ghi cần bỏ qua.
- **Phân trang theo con trỏ** (*cursor pagination*): chọn trang tiếp theo từ vị trí đã xác định; có thể dùng khóa sắp xếp (*keyset*) hoặc trạng thái phân trang do driver/kho cung cấp.

Hai từ **cursor** và **keyset** có liên quan nhưng không đồng nghĩa. Keyset dùng giá trị khóa của bản ghi cuối làm ranh giới; **opaque paging state** do Cassandra driver cung cấp là một loại con trỏ khác. Cách triển khai phải phụ thuộc mô hình kho và cam kết của ứng dụng.

Sau bài này, bạn có thể thiết kế hợp đồng phân trang Java, viết truy vấn phù hợp với từng kho, xử lý bản ghi được thêm/xóa/sửa giữa các trang, bảo vệ token con trỏ và kiểm thử tính đúng đắn cùng hiệu năng.

## 2. Chốt hợp đồng nghiệp vụ trước khi chọn kiểu phân trang

Giả sử khách hàng muốn xem lịch sử đơn hàng. Một hợp đồng chưa đầy đủ là “trả danh sách đơn theo trang”. Hợp đồng có thể viết chính xác hơn:

> Với `customerId` đã được xác thực, trả tối đa 20 đơn mới nhất theo `createdAt` giảm dần; nếu bằng thời gian, phân xử bằng `orderId` duy nhất. Mỗi phần tử gồm mã đơn, thời điểm và trạng thái. API cung cấp khả năng đi tới trang tiếp theo. Không được hiển thị đơn của khách khác.

Trước khi thiết kế, cần làm rõ thêm:

| Câu hỏi | Ví dụ quyết định |
| --- | --- |
| Người dùng muốn làm gì? | Cuộn tiếp lịch sử; hoặc nhảy thẳng đến trang 25 |
| Có cần tổng số trang không? | Không với infinite scroll; có thể cần với báo cáo cố định |
| Khóa sắp xếp có ổn định không? | `createdAt` không thay đổi sau khi tạo; `orderId` là duy nhất |
| Có bộ lọc nào? | `customerId`, trạng thái, khoảng ngày; phải giữ nguyên giữa các trang |
| Dữ liệu có thay đổi khi đang xem không? | Có thể có đơn mới; cần chính sách rõ khi thay đổi |
| Phạm vi dữ liệu | Một khách hàng, một tenant, một phân vùng hay nhiều phân vùng |
| Độ mới/nhất quán | Danh sách mới theo thời gian thực hay ảnh chụp nhất quán một thời điểm |
| Kích thước trang tối đa | Ví dụ 100 mục; giá trị minh họa, cần đo tải thực |
| Quyền hạn | Cursor không được cho phép xem dữ liệu tenant/người khác |

**Một kết quả phân trang đúng phải thỏa cả lọc, thứ tự, quyền truy cập và giới hạn**, không chỉ có đúng số phần tử.

## 3. Offset pagination: tính dễ dùng và chi phí

Ý tưởng:

```text
pageSize = 20
pageNumber = 1  -> offset = 0
pageNumber = 2  -> offset = 20
pageNumber = 3  -> offset = 40

offset = (pageNumber - 1) * pageSize
```

Với kho hỗ trợ cú pháp tương ứng, ta có thể viết `OFFSET 40 LIMIT 20`, `SKIP 40 LIMIT 20` hoặc phương thức `skip(40).limit(20)`.

### 3.1. Khi nào offset phù hợp?

Offset thường tiện khi:

- Người dùng cần nhảy tới số trang cụ thể.
- Kết quả tương đối nhỏ, gần như tĩnh, hoặc đã được materialize để duyệt.
- Số trang được giới hạn; độ sâu tối đa chấp nhận được đã được đo.
- Kho thực sự hỗ trợ offset và có kế hoạch truy vấn đủ hiệu quả.

Truy vấn theo độ lệch dễ mô tả: trang 4 có 20 mục sẽ bắt đầu từ vị trí 60 trong danh sách đã sắp xếp. Nhưng **độ lệch không phải địa chỉ vật lý của bản ghi**. Để tìm mục ở vị trí 60.000, kho thường phải đi qua hoặc xác định một lượng lớn mục đứng trước nó, kể cả khi có index hỗ trợ sort.

### 3.2. Độ trễ trang sâu có thể tăng

Giả sử có danh sách theo thời gian:

```text
ORDER BY createdAt DESC, orderId DESC
LIMIT 20 OFFSET 100000
```

Trong nhiều kế hoạch thực thi, kho phải duyệt một phần lớn dữ liệu hợp lệ trước khi trả 20 phần tử cần thiết. Chỉ mục giúp tránh sort/quét không cần thiết, nhưng **không làm offset lớn trở thành miễn phí**. Chi phí thực tế phụ thuộc query planner, filter, số bản ghi, storage engine, cache và hệ thống.

Không nên kết luận `OFFSET` có độ phức tạp cố định cho mọi sản phẩm. Điều cần đo là **số phần tử/khóa phải duyệt, độ trễ và tài nguyên khi độ sâu tăng**.

### 3.3. Dữ liệu thay đổi khiến vị trí bị dịch

Giả sử dữ liệu sắp giảm dần theo thời gian:

```text
Trang 1 (offset 0, limit 3): A, B, C
Trang 2 dự kiến:             D, E, F
```

Ngay sau khi trang 1 được trả, có bản ghi mới `X` xuất hiện trước `A`:

```text
Danh sách mới: X, A, B, C, D, E, F
Trang 2 (offset 3, limit 3): C, D, E
```

`C` bị lặp và `F` bị đẩy sang trang sau. Nếu bản ghi phía trước bị xóa, một bản ghi chưa đọc có thể bị bỏ sót.

Offset không tạo ảnh chụp dữ liệu nhất quán giữa các HTTP request. Muốn các trang phản ánh một snapshot thực sự, cần thiết kế cơ chế snapshot/phiên đọc và đánh đổi tài nguyên phù hợp; không thể suy ra tính chất đó từ `OFFSET`.

## 4. Keyset pagination: đi tiếp từ khóa của phần tử cuối

Keyset sử dụng vị trí trong **thứ tự xác định**, thay vì đếm số phần tử phải bỏ qua. Với thứ tự:

```text
ORDER BY createdAt DESC, orderId DESC
```

Trang đầu lấy 3 mục:

| createdAt | orderId |
| --- | --- |
| 10:03 | O-103 |
| 10:02 | O-102 |
| 10:01 | O-101 |

Cursor trang tiếp có thể mang ranh giới `(10:01, O-101)`. Với thứ tự **giảm dần cả hai khóa**, điều kiện lấy các mục phía sau là:

```text
createdAt < lastCreatedAt
OR (
    createdAt = lastCreatedAt
    AND orderId < lastOrderId
)
```

Kết hợp điều kiện này với **cùng bộ lọc và cùng thứ tự**, cộng `LIMIT` để lấy trang tiếp theo. Mô hình đó gọi là **keyset/seek pagination**.

### 4.1. Tại sao cần khóa phụ duy nhất?

Nếu chỉ `ORDER BY createdAt DESC` thì hai đơn có cùng timestamp không có thứ tự xác định trong phạm vi timestamp đó. Một lần query có thể trả A trước B, lần khác B trước A; cursor dựa vào riêng `createdAt` có thể bỏ sót các phần tử cùng thời điểm.

Khi thêm `orderId` là khóa phụ duy nhất:

```text
ORDER BY createdAt DESC, orderId DESC
```

ta có thứ tự toàn phần, miễn là các giá trị có cách so sánh ổn định. **Cursor phải mang đủ các thành phần khóa sắp xếp**. Khi chọn thứ tự khác nhau giữa các trường (ví dụ thời gian giảm dần, ID tăng dần), các phép so sánh cũng phải điều chỉnh tương ứng.

Chọn trường thời gian có độ phân giải nhất quán với cách lưu của kho, ví dụ BSON Date thường có độ phân giải mili giây; dữ liệu từ Java `Instant` có thể có nanosecond. Token phải dùng đúng giá trị đã được lưu/đọc ra, tránh so sánh bằng giá trị đã bị làm tròn khác nhau.

### 4.2. Keyset giải quyết được gì, và chưa giải quyết gì?

Keyset thường hiệu quả khi có chỉ mục hoặc trật tự lưu trữ hỗ trợ điều kiện ranh giới. Thêm mục mới **phía trước ranh giới** sẽ ít ảnh hưởng đến việc tiếp tục đi xuống danh sách: truy vấn trang sau vẫn bắt đầu ở khóa cuối đã thấy.

Tuy nhiên:

- Bản ghi bị **xóa** có thể biến mất khỏi kết quả; keyset không khôi phục dữ liệu đã xóa.
- Bản ghi bị **thay đổi trường sắp xếp** có thể chuyển qua ranh giới, gây lặp/bỏ sót.
- Bản ghi mới được chèn **phía sau ranh giới** có thể xuất hiện trong trang sau nếu nó thỏa điều kiện.
- Keyset không mặc nhiên cung cấp snapshot của toàn bộ tập kết quả.
- Đi **ngẫu nhiên tới trang 57** khó hơn offset nếu không có chuỗi cursor hoặc cấu trúc điều hướng bổ sung.

Vì vậy, nên ưu tiên khóa sắp xếp **bất biến** như thời điểm tạo, kết hợp một ID duy nhất, khi nghiệp vụ cho phép. Nếu bắt buộc sắp theo `updatedAt` hoặc điểm xếp hạng thay đổi liên tục, cần giải thích rõ mức nhất quán mà người dùng nhận được, hoặc thiết kế snapshot/materialized result.

### 4.3. Keyset và opaque paging state là hai thứ khác nhau

Một cursor ứng dụng kiểu keyset có thể biểu diễn:

```json
{
  "v": 1,
  "lastCreatedAt": "2026-11-29T09:15:00.000Z",
  "lastOrderId": "O-101"
}
```

Đây là cấu trúc logic **trước khi ký và mã hóa token**, không nên công khai thẳng nếu có thông tin nhạy cảm hoặc dễ bị chỉnh sửa.

Một cursor khác có thể là **paging state nhị phân do driver trả về**, chứa vị trí đọc nội bộ cho query. Ứng dụng có thể gửi lại trạng thái đó theo các giới hạn driver. Không thể coi paging state của một sản phẩm là `lastOrderId` rồi dùng trên sản phẩm khác.

## 5. Thiết kế hợp đồng phân trang cho API Java

Một endpoint dùng cursor có thể nhận:

```text
GET /customers/{customerId}/orders?limit=20
GET /customers/{customerId}/orders?limit=20&cursor=<opaque-token>
```

Phản hồi:

```json
{
  "items": [
    {"orderId": "O-103", "createdAt": "2026-11-29T09:17:00Z"},
    {"orderId": "O-102", "createdAt": "2026-11-29T09:16:00Z"}
  ],
  "nextCursor": "opaque-signed-token",
  "hasNext": true
}
```

Một contract Java có thể như sau:

```java
import java.time.Instant;
import java.util.List;

record OrderSummary(String orderId, Instant createdAt, String status) {}

record PageRequest(int size, String nextCursor) {
    PageRequest {
        if (size < 1 || size > 100) {
            throw new IllegalArgumentException("size must be 1..100");
        }
    }
}

record Page<T>(List<T> items, String nextCursor, boolean hasNext) {
    Page {
        items = List.copyOf(items);
        if (hasNext != (nextCursor != null)) {
            throw new IllegalArgumentException("inconsistent next cursor");
        }
    }
}

interface CustomerOrderHistory {
    Page<OrderSummary> listLatest(
        String authenticatedCustomerId,
        PageRequest request
    );
}
```

Hợp đồng trên minh họa một API có `hasNext` và `nextCursor` đi cùng nhau. Một số hệ thống có thể không xác định chính xác `hasNext` khi chưa chạy thêm truy vấn; khi đó cần chọn mô hình phản hồi khác, không tạo giá trị đoán.

Trường `authenticatedCustomerId` phải được xác định từ ngữ cảnh quyền truy cập đáng tin cậy hoặc đối chiếu với user đang đăng nhập. **Không lấy tenant/customerId từ cursor làm nguồn xác thực**.

### 5.1. Nội dung cursor ứng dụng và cách bảo vệ

Một token keyset thực tế nên ràng buộc:

| Thành phần | Mục đích |
| --- | --- |
| Phiên bản token | Cho phép nâng cấp định dạng/thuật toán |
| Khóa ranh giới | `lastCreatedAt`, `lastOrderId` |
| Phạm vi truy cập | Tenant/customer được xác thực, không cho chuyển token giữa người dùng |
| Bộ lọc và thứ tự | Tránh dùng cursor tạo với `status=paid` cho `status=cancelled` |
| Page size hoặc quy tắc thay đổi size | Xác định cách dùng token với giới hạn mới |
| Thời điểm phát hành/hết hạn | Hạn chế token cũ khi schema/index hoặc chính sách thay đổi |
| ID phiên snapshot nếu có | Chỉ dùng khi hệ thống thực sự duy trì snapshot tương ứng |

Nên dùng dạng opaque được **ký bằng HMAC hoặc cơ chế xác thực toàn vẹn tương đương**, lưu bí mật ở phía server. Base64 chỉ là phép mã hóa biểu diễn, không ngăn người dùng sửa nội dung. Nếu token chứa thông tin nhạy cảm mà việc đọc được là vấn đề, cần mã hóa bảo mật hoặc thay token thành ID tham chiếu tới trạng thái server.

Khi nhận token, phải xác minh chữ ký, phiên bản, hạn dùng, bộ lọc, quyền truy cập và giới hạn kích thước **trước khi** sử dụng ranh giới trong truy vấn. Lỗi cursor nên là lỗi đầu vào rõ ràng (thường 400), còn token hết hạn có thể dùng mã lỗi phù hợp với hợp đồng API đã công bố. Không đưa chuỗi query hoặc CQL/Cypher thô do client cung cấp vào driver.

### 5.2. Chiến lược xác định có trang sau

Ở những kho và truy vấn cho phép lấy `limit + 1` kết quả với chi phí phù hợp:

1. Query tối đa `limit + 1` phần tử.
2. Nếu nhận nhiều hơn `limit` thì đặt `hasNext=true`.
3. Trả đúng `limit` phần tử đầu; token mới lấy từ **phần tử cuối đã trả**, không phải phần tử dư.
4. Nếu số phần tử trả được ít hơn hoặc bằng `limit`, không phát token trang sau.

Riêng **Cassandra driver paging**, số hàng của một page do driver trả về và sự tồn tại của paging state có quy tắc riêng; không mặc định áp dụng y nguyên phương thức `limit + 1` rồi suy `hasNext` giống MongoDB. Cần dựa vào `hasMorePages` và cơ chế paging state của driver.

## 6. MongoDB: skip/limit so với điều kiện seek

MongoDB cung cấp `skip()` và `limit()` cho offset, đồng thời có thể dùng bộ lọc range trên các khóa có chỉ mục để thực hiện keyset.

Giả sử mỗi document đơn hàng có `customerId`, `createdAt` (BSON Date), `orderId` (chuỗi duy nhất trong phạm vi phù hợp). Mẫu truy vấn thường dùng:

```javascript
db.orders.createIndex({
  customerId: 1,
  createdAt: -1,
  orderId: -1
});
```

### 6.1. Offset cho trang đầu và trang sâu

```javascript
db.orders.find(
  { customerId: "C-100" },
  { _id: 0, orderId: 1, createdAt: 1, status: 1 }
).sort({ createdAt: -1, orderId: -1 })
 .skip(10000)
 .limit(20);
```

Để phục vụ yêu cầu này, MongoDB có thể phải đi qua nhiều entry của index/kết quả phù hợp trước khi trả 20 document cuối cùng. Khi offset lớn, hãy đo bằng `explain("executionStats")` cùng dữ liệu đại diện. Không kết luận chi phí từ số `limit` nhỏ.

### 6.2. Keyset với khóa thứ tự có tính phân biệt

Trang đầu:

```javascript
db.orders.find(
  { customerId: "C-100" },
  { _id: 0, orderId: 1, createdAt: 1, status: 1 }
).sort({ createdAt: -1, orderId: -1 })
 .limit(21); // pageSize 20 + 1 để biết còn trang sau
```

Giả sử phần tử cuối **được trả cho người dùng** có:

```text
lastCreatedAt = 2026-11-29T09:15:00.000Z
lastOrderId   = O-0101
```

Truy vấn trang sau dùng cùng bộ lọc và thêm điều kiện so sánh theo cặp:

```javascript
const lastTime = ISODate("2026-11-29T09:15:00.000Z");
const lastId = "O-0101";

db.orders.find({
  customerId: "C-100",
  $or: [
    { createdAt: { $lt: lastTime } },
    { createdAt: lastTime, orderId: { $lt: lastId } }
  ]
}).sort({ createdAt: -1, orderId: -1 })
  .limit(21);
```

**Lưu ý:** truy vấn cho ví dụ này dựa trên thứ tự giảm dần của cả hai trường. Cần đánh giá query plan thực tế để biết bộ lọc `$or` có sử dụng index hiệu quả không, đặc biệt ở khối lượng và độ chọn lọc khác nhau. Khóa sắp xếp phải có kiểu thống nhất; nếu `createdAt` có giá trị thiếu/null/mixed type, thứ tự có thể không giống kỳ vọng của ứng dụng.

Nếu sắp theo `_id` kiểu `ObjectId`, token và code phải dùng chính kiểu đó khi tạo filter, tránh coi ObjectId và chuỗi có cùng thứ tự so sánh. Ngoài ra, ObjectId không nên được xem là đồng hồ chính xác hay bằng chứng có thứ tự tạo toàn cục trong mọi trường hợp.

### 6.3. Bảo vệ scope và độ mới

Query trang hai **phải** lặp lại mọi bộ lọc của trang đầu, nhất là tenant/customer và quyền truy cập. Cursor không phải bằng chứng sở hữu.

Mỗi request có thể đọc một trạng thái dữ liệu khác thời điểm. Keyset giảm việc lặp do có bản ghi mới phía trước nhưng **không cung cấp snapshot tuyệt đối**. Nếu yêu cầu một báo cáo đúng tại cùng thời điểm, hãy đánh giá cơ chế snapshot/phiên đọc hoặc kết quả xuất cố định theo nhu cầu, thời gian giữ và chi phí tương ứng.

## 7. Redis: phân trang theo vị trí trong cấu trúc dữ liệu

Redis là kho key-value, không có `SELECT ... OFFSET` tổng quát trên tất cả key như một cơ sở dữ liệu quan hệ. Phân trang phụ thuộc cấu trúc dữ liệu và yêu cầu nghiệp vụ.

| Cấu trúc | Cách có thể duyệt | Giới hạn |
| --- | --- | --- |
| List | `LRANGE key start stop` | Theo vị trí; truy cập offset sâu có thể tốn chi phí, thay đổi list gây dịch vị trí |
| Sorted set | `ZRANGE` theo index hoặc `BYSCORE`/`BYLEX` | Có thứ tự nhưng phải xử lý score trùng, cursor và việc chèn/xóa |
| Stream | `XRANGE` / `XREVRANGE` theo stream ID | Phù hợp lịch sử có thứ tự ID; cần xử lý retention và ranh giới trang |
| Keyspace | `SCAN` với cursor | Duyệt từng phần keyspace; **không bảo đảm ảnh chụp ổn định hoặc trang kết quả cố định** |

### 7.1. Không dùng SCAN như API trang 1, 2, 3

`SCAN` dùng cursor nội bộ để lặp trên keyspace, thường phục vụ tác vụ quản trị hoặc quét tăng dần. Nó có thể trả 0 phần tử trong một bước, có thể thấy phần tử lặp và hành vi khi bộ khóa thay đổi trong quá trình quét có những giới hạn nhất định.

Tham số `COUNT` là gợi ý lượng công việc, **không cam kết đúng N bản ghi**. Vì vậy, không nên xây dựng màn hình “20 sản phẩm mới nhất theo trang” bằng cách quét `SCAN` rồi mong có thứ tự thời gian và không trùng. Nếu nghiệp vụ cần thứ tự, phải chọn **cấu trúc dữ liệu/chỉ mục** thực sự lưu hoặc hỗ trợ thứ tự đó.

### 7.2. Sorted set: theo rank hay theo khóa sắp xếp?

Giả sử dùng `ZSET` lưu sự kiện mới nhất theo timestamp. Cách theo vị trí:

```redis
ZRANGE feed:customer-100 0 19 REV
ZRANGE feed:customer-100 20 39 REV
```

Khi thêm thành viên mới có score lớn nhất, vị trí các thành viên còn lại đổi giống offset pagination. Ở trang sâu, hiệu năng phụ thuộc lệnh và cách Redis duyệt cấu trúc; hãy đo thay vì coi độ lệch là không tốn kém.

Có thể dùng truy vấn `BYSCORE` cho sự kiện trước một mốc:

```redis
ZRANGE feed:customer-100 +inf -inf BYSCORE REV LIMIT 0 20
```

Nhưng nếu nhiều thành viên có **cùng score**, con trỏ chỉ mang score rồi đặt điều kiện `score < lastScore` sẽ **bỏ qua các thành viên chưa đọc có cùng score**. Cần một cơ chế phân xử ổn định: score có thứ tự duy nhất theo dữ liệu, member có khóa tie-break và cách đọc đầy đủ nhóm cùng score, hoặc mô hình lưu khác.

Một cách khác là lưu các member dưới dạng khóa lexicographic gồm timestamp fixed-width và ID duy nhất, **mọi member có cùng score**, rồi dùng phạm vi `BYLEX`. Chẳng hạn, member `1732871700000:event-42`; `ZRANGE` với `BYLEX REV` có thể tiếp tục bằng bound loại trừ theo chính member cuối. Cách này đòi quy ước encoding và so sánh byte chính xác, và cần đo chi phí cập nhật index.

### 7.3. Redis Streams: phân trang theo ID

Nếu lịch sử được lưu dạng stream, có thể lấy sự kiện mới trước:

```redis
XREVRANGE shipment:events:100 + - COUNT 20
```

Stream ID cung cấp điểm tiếp tục cho thao tác đọc theo ID; lần đọc sau cần dùng ranh giới loại trừ hoặc xử lý không trả lại ID cuối, theo cú pháp phiên bản Redis đang dùng. Stream có thể bị `XTRIM` hoặc xóa entry, vì vậy cursor cũ không bảo đảm bản ghi còn tồn tại. Cần quy định thời hạn lưu, cách xử lý cửa sổ trống và trách nhiệm của API khi lịch sử đã bị cắt.

**Đừng nhầm stream ID với thời gian nghiệp vụ xảy ra sự kiện.** Sự kiện đến muộn có thể có stream ID mới nhưng `occurredAt` cũ. Nếu yêu cầu sắp theo thời gian xảy ra thực tế, cần thiết kế index hoặc quy tắc riêng.

### 7.4. Cache không thay thế nguồn phân trang có thẩm quyền

Một danh sách lấy từ Redis cache có thể hết hạn hoặc bị evict giữa hai lần tải trang. Khi cursor được phát từ dữ liệu cache, phải biết điều gì xảy ra nếu key biến mất: truy vấn lại nguồn chính, khởi tạo từ đầu hay trả thông báo cursor hết hiệu lực. Không được tự tiếp tục tại vị trí ngẫu nhiên rồi tuyên bố không trùng/bỏ sót.


## 8. Cassandra: phân trang bằng paging state gắn với truy vấn

Cassandra không có cơ chế `OFFSET N` tổng quát tương đương SQL. Cách phổ biến khi đọc nhiều hàng là dùng **phân trang do CQL protocol và Java driver hỗ trợ**. Driver nhận một trang dữ liệu kèm trạng thái cho phép tiếp tục truy vấn.

Điểm quan trọng: paging state chỉ giúp tiếp tục một truy vấn đã hợp lệ. Nó không biến thao tác đọc thiếu partition key thành truy vấn hiệu quả và không tạo ra thứ tự toàn cục trên mọi partition.

### 8.1. Thiết kế bảng theo mẫu đọc

Giả sử màn hình hiển thị lịch sử sự kiện của một thiết bị **trong một ngày**, theo thời gian giảm dần:

```sql
CREATE TABLE device_events_by_day (
    device_id text,
    day_bucket date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((device_id, day_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

`(device_id, day_bucket)` là partition key; `occurred_at` và `event_id` là clustering columns. `event_id` cần duy nhất trong phạm vi làm tie-breaker. Truy vấn:

```sql
SELECT occurred_at, event_id, event_type
FROM device_events_by_day
WHERE device_id = ?
  AND day_bucket = ?;
```

Thứ tự giảm dần theo clustering đã được xác định trong bảng. Nếu cần xem dữ liệu qua nhiều ngày, ứng dụng phải thiết kế cách đi qua các bucket và thứ tự tổng hợp. Không thể chỉ đưa paging state của một partition vào truy vấn ngày khác để tạo “trang kế tiếp toàn cục”.

### 8.2. Luồng phân trang qua Java driver

```mermaid
sequenceDiagram
    participant API as Java API
    participant Driver as Cassandra driver
    participant Cluster as Cassandra cluster
    API->>Driver: Prepared query + page size
    Driver->>Cluster: Execute
    Cluster-->>Driver: Rows + paging state nếu có
    Driver-->>API: Current page
    API->>Driver: Same query + next paging state
    Driver->>Cluster: Continue
    Cluster-->>Driver: Next page
    Driver-->>API: Next rows
```

Ở Java driver, những API như `AsyncResultSet.currentPage()`, `hasMorePages()`, `fetchNextPage()` và `ExecutionInfo.getPagingState()` có thể được dùng tùy phiên bản và cách tổ chức truy vấn. Cần đối chiếu chữ ký cụ thể với phiên bản driver đang sử dụng.

Một adapter có thể thực hiện:

```text
1. Xác thực caller và giới hạn pageSize.
2. Bind cùng câu truy vấn, cùng deviceId, dayBucket và điều kiện lọc.
3. Nếu có cursor, xác minh tính toàn vẹn, scope và query fingerprint.
4. Đưa paging state đã xác minh vào statement tương ứng.
5. Fetch một trang, ánh xạ dữ liệu và xử lý lỗi.
6. Nếu driver báo còn trang, ký/đóng gói paging state mới.
7. Trả items, nextCursor hoặc null.
```

**Paging state không tương đương số trang.** Không thể nhảy thẳng tới trang 50 từ con số 50 nếu không có cấu trúc tra cứu hoặc các trạng thái tiếp tục trung gian. Đừng xây offset giả bằng cách đọc bỏ 49 trang ở phía server ứng dụng.

Driver page size không nhất thiết đảm bảo API nhận chính xác N phần tử trong mọi điều kiện; logic ứng dụng phải tuân theo hợp đồng response, giới hạn bộ nhớ và cách driver phân trang thực tế.

### 8.3. Các giới hạn của paging state

- Không dùng lại token với query, partition key hoặc bộ lọc đã thay đổi.
- Token gắn với ngữ nghĩa phân trang của driver/protocol; định dạng có thể không phù hợp để ứng dụng tự phân tích hoặc sửa đổi.
- Không công khai paging state như token tin cậy nếu chưa có ràng buộc quyền truy cập, thời hạn, query fingerprint và kiểm tra toàn vẹn.
- Thay đổi schema/cấu hình/phiên bản có thể khiến token cũ không dùng được. API cần thông báo rõ trường hợp phải bắt đầu lại.
- Paging không mặc nhiên tạo snapshot. Bản ghi mới, TTL hoặc xóa dữ liệu giữa các lần đọc vẫn có thể ảnh hưởng tập kết quả.

Cassandra phù hợp khi truy vấn bám partition và clustering order. Nếu nghiệp vụ cần “trang 200 của toàn bộ sự kiện có trạng thái ERROR”, hãy đánh giá mô hình đọc khác hoặc công cụ tìm kiếm/phân tích phù hợp trước khi dùng paging để che chi phí quét.

## 9. Neo4j: SKIP/LIMIT, keyset và giới hạn duyệt đồ thị

Với danh sách node có thuộc tính được sắp xếp, Neo4j hỗ trợ `SKIP` và `LIMIT`:

```cypher
MATCH (p:Post)
WHERE p.tenantId = $tenantId
RETURN p.postId AS postId, p.createdAt AS createdAt, p.title AS title
ORDER BY createdAt DESC, postId DESC
SKIP $offset
LIMIT $limit
```

`ORDER BY` cần thể hiện thứ tự xác định. `SKIP` sâu có thể làm tăng lượng kết quả trung gian; kiểm tra plan với dữ liệu lớn.

### 9.1. Keyset cho danh sách node

```cypher
MATCH (p:Post)
WHERE p.tenantId = $tenantId
  AND (
    p.createdAt < $lastCreatedAt
    OR (
      p.createdAt = $lastCreatedAt
      AND p.postId < $lastPostId
    )
  )
RETURN p.postId AS postId, p.createdAt AS createdAt, p.title AS title
ORDER BY createdAt DESC, postId DESC
LIMIT $limit
```

Giả sử `postId` là khóa nghiệp vụ duy nhất, không đổi, và `createdAt` có kiểu thời gian nhất quán. Khi query được gọi nhiều, có thể đánh giá composite range index:

```cypher
CREATE RANGE INDEX post_tenant_time_id IF NOT EXISTS
FOR (p:Post) ON (p.tenantId, p.createdAt, p.postId);
```

Không suy rằng chỉ mục luôn được dùng chỉ vì đã tạo. Dùng `EXPLAIN` và `PROFILE` để kiểm tra plan, số db hits, dữ liệu trung gian, sort và chi phí thực tế.

### 9.2. Path pagination không giống node pagination

Ví dụ:

```cypher
MATCH path =
  (start:Account {id: $accountId})-[:SHARED_DEVICE*1..3]-(other:Account)
RETURN path
LIMIT $limit
```

Không có `ORDER BY`, thứ tự kết quả không có cam kết ổn định. Quan trọng hơn, một node đích có thể được tìm bằng nhiều đường đi, số path có thể tăng rất nhanh theo độ sâu và độ phân nhánh.

Muốn phân trang đường đi phải xác định:

- **Đơn vị kết quả** là node đích hay đường đi?
- Có cho phép các đường đi khác nhau cùng dẫn đến một node không?
- Thứ tự kết quả dựa vào số bước, chi phí, thời gian hay tập ID cạnh?
- Có giới hạn độ sâu, số cạnh được duyệt, thời gian và tổng số kết quả không?
- Nếu graph thay đổi giữa các request, có cần snapshot/materialized result không?

Keyset theo riêng `other.id` không đủ nếu nhiều path có cùng node đích. Khi tập kết quả đòi hỏi thứ tự ổn định nhưng chi phí duyệt lớn, một phương án là tính trước kết quả có giới hạn và cấp token tham chiếu tới tập đó trong thời gian nhất định. Phương án này tăng chi phí lưu trạng thái và cần chính sách hết hạn.

## 10. Chọn cơ chế theo kho và kiểu truy vấn

| Mẫu truy cập | Offset / theo vị trí | Con trỏ phù hợp | Lưu ý |
| --- | --- | --- | --- |
| MongoDB danh sách document theo thời gian | `skip().limit()` | Keyset theo khóa sort | Index ghép, tie-breaker, chi phí trang sâu |
| Redis List/Sorted Set | `LRANGE` / `ZRANGE` theo rank | Sorted Set theo score/lex; Stream theo ID | Trùng score, cập nhật thứ tự, TTL |
| Redis quét keyspace | Không có trang số có thứ tự | `SCAN` chỉ là cursor quét | Không có snapshot, có thể trùng và số mục mỗi bước thay đổi |
| Cassandra đọc một partition | Không có offset tổng quát | Paging state của driver | Query, partition key, phiên bản và token phải tương thích |
| Neo4j danh sách node | `SKIP` / `LIMIT` | Keyset theo property | Sort xác định, index và query plan |
| Neo4j duyệt đường đi | `SKIP` có thể đắt và thiếu ổn định | Continuation riêng hoặc materialized result | Path uniqueness, độ sâu và độ phân nhánh |

Mỗi lựa chọn cần chứng minh bằng **đường truy vấn thật**, không phải tên lệnh. Một kho hỗ trợ lệnh `LIMIT` không có nghĩa nó cung cấp API phân trang tùy ý với độ trễ thấp.

## 11. Java: giữ chi tiết phân trang trong adapter

Thay vì để controller tạo BSON/CQL/Cypher, tầng ứng dụng có thể mô tả nhu cầu “lấy tiếp lịch sử đơn của khách”:

```java
import java.time.Instant;

record OrderSeek(Instant createdAt, String orderId) {}

interface OrderCursorCodec {
    // Xác minh chữ ký, thời hạn, phạm vi và filter.
    OrderSeek decodeAndVerify(
        String opaqueToken,
        String authenticatedCustomerId,
        String filterFingerprint
    );

    String signAndEncode(
        OrderSeek lastReturned,
        String authenticatedCustomerId,
        String filterFingerprint
    );
}
```

`OrderCursorCodec` chỉ là hợp đồng; lớp triển khai phải dùng HMAC hoặc cơ chế bảo vệ toàn vẹn đáng tin cậy, khóa bí mật do server quản lý và chính sách xử lý token sai/hết hạn. Không coi việc gọi `Base64` là xác minh bảo mật.

### 11.1. Ví dụ lõi keyset bằng MongoDB Java driver

```java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.bson.conversions.Bson;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Sorts.*;

final class MongoOrderPageReader {
    private final MongoCollection<Document> orders;

    MongoOrderPageReader(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    List<Document> fetchWithOneExtra(
        String customerId, OrderSeek seek, int pageSize
    ) {
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("page size");
        }

        Bson filter = eq("customerId", customerId);

        if (seek != null) {
            Date time = Date.from(seek.createdAt());
            filter = and(filter,
                or(
                    lt("createdAt", time),
                    and(
                        eq("createdAt", time),
                        lt("orderId", seek.orderId())
                    )
                )
            );
        }

        return orders.find(filter)
            .sort(orderBy(
                descending("createdAt"),
                descending("orderId")
            ))
            .limit(pageSize + 1)
            .into(new ArrayList<>());
    }
}
```

Đoạn code minh họa **truy vấn**, chưa phải repository hoàn chỉnh. Tầng bao ngoài phải xác thực khách hàng; giải mã và xác minh cursor; ràng buộc bộ lọc; ánh xạ Document; cắt phần tử thứ `pageSize + 1`; lấy cursor mới từ **bản ghi cuối thực sự trả cho người dùng**; và xử lý timeout/metrics.

Cần bảo đảm kiểu thời gian mà Java đưa vào BSON đúng độ phân giải của giá trị đã lưu. Nếu dùng `_id` dạng ObjectId làm tie-breaker, phải sử dụng đúng kiểu khi so sánh, không coi chuỗi biểu diễn của ObjectId là một khóa có thứ tự tương đương trong mọi trường hợp.

### 11.2. Không ép mọi kho vào findAll(offset, limit)

Một abstraction `findAll(offset, limit)` chung nghe tiện nhưng có thể ép:

- Cassandra đọc bỏ hàng loạt trang trước.
- Redis dùng `SCAN` như danh sách có thứ tự dù không có thứ tự.
- Neo4j mở rộng rất nhiều đường đi rồi mới bỏ kết quả.
- MongoDB đi qua nhiều index entries chỉ để phục vụ một trang sâu.

Port nên thể hiện **khả năng nghiệp vụ**. Một hệ thống cần nhảy trang số trên dữ liệu nhỏ có thể dùng offset; một hệ thống cuộn vô hạn trên tập lớn có thể dùng cursor; một truy vấn Cassandra nên dùng driver paging. Thống nhất kiểu response khi hợp lý nhưng không giấu những bảo đảm và chi phí khác nhau.

## 12. Dữ liệu thay đổi giữa các trang: bảo đảm nào thực sự có?

Các request lấy trang thường diễn ra ở các thời điểm khác nhau, đôi khi từ những replica khác nhau.

### 12.1. Thêm hoặc xóa bản ghi

Với offset, thêm bản ghi phía trước ranh giới làm các vị trí dịch và có thể lặp kết quả. Keyset theo khóa bất biến thường ít gặp lỗi này hơn khi bản ghi mới nằm **phía trước** ranh giới.

Nếu bản ghi neo đã bị xóa, cursor keyset lưu đủ giá trị khóa vẫn có thể tiếp tục từ khóa cũ. Nếu token chỉ lưu ID rồi truy vấn lại bản ghi neo để tìm thời gian, nó có thể thất bại khi ID không còn.

### 12.2. Thay đổi trường dùng để sort

Một bản ghi đã trả ở trang đầu có `score=100`, sau đó giảm xuống 60. Nếu thứ tự trang sau theo `score`, nó có thể xuất hiện lần nữa. Bản ghi chưa trả ở trang sau nhưng tăng score vượt ranh giới có thể bị bỏ sót. Keyset không tự giải quyết vì dữ liệu đã đổi vị trí.

Các phương án tùy nghiệp vụ:

- Dùng khóa sắp xếp không đổi, như `createdAt` và ID.
- Chấp nhận danh sách sống, thông báo có dữ liệu mới và cho tải lại.
- Giữ snapshot hoặc tập kết quả materialized có TTL khi cần lặp lại chính xác.
- Dùng quy trình xuất/đối soát có snapshot hoặc checkpoint rõ ràng khi bắt buộc duyệt toàn bộ không trùng, không sót.

### 12.3. Replication lag và mức nhất quán

Đọc từ replica/cache có thể thấy dữ liệu cũ hơn lần đọc trước:

- MongoDB: xem xét `readPreference`, `readConcern` và session.
- Cassandra: consistency level và query theo partition; paging state không tự cung cấp snapshot.
- Redis: cache/replica có thể chậm hơn nguồn có thẩm quyền.
- Neo4j: routing, giao dịch và bookmark cần phù hợp với yêu cầu đọc sau ghi.

Không tuyên bố “cursor bảo đảm không trùng và không sót” nếu chưa nêu điều kiện: tập dữ liệu tĩnh hoặc snapshot phù hợp, sort key bất biến, tie-breaker duy nhất, bộ lọc không đổi và không có lỗi/di chuyển dữ liệu ảnh hưởng kết quả.

## 13. Tổng số bản ghi, nhảy trang và điều hướng ngược

Một giao diện infinite scroll thường chỉ cần `items`, `hasNext` và `nextCursor`. Không bắt buộc phải có `totalElements` và `totalPages`.

- **MongoDB:** `countDocuments()` theo bộ lọc là thao tác riêng, có thể đáng kể về chi phí.
- **Redis:** `ZCARD` đếm thành viên của một sorted set, nhưng không thay thế việc đếm theo filter tùy ý trên nhiều key.
- **Cassandra:** đếm dữ liệu qua nhiều partition có thể rất đắt; không thực hiện `COUNT(*)` toàn kho cho mỗi page.
- **Neo4j:** `count(*)` phụ thuộc query/graph và có thể phải xử lý nhiều kết quả trung gian.

Nếu UI cần “trang 5/40”, có thể chấp nhận count gần đúng, cập nhật theo đợt hoặc tập kết quả đã materialize; phải nói rõ nếu count không chính xác theo thời điểm.

Keyset vẫn có thể hỗ trợ quay lại trang trước. Với thứ tự giảm dần, muốn lấy các phần tử **trước khóa đầu trang** thường dùng điều kiện so sánh ngược và truy vấn theo thứ tự đảo, rồi đảo lại thứ tự hiển thị. Cần định nghĩa `nextCursor`/`previousCursor` riêng và kiểm thử trường hợp dữ liệu đổi; không nên dùng cùng dấu so sánh cho hai hướng mà không kiểm tra.

## 14. Kiểm thử phân trang theo hợp đồng

Một test chỉ xem “trả 20 phần tử” chưa đủ. Cần kiểm tra tính đúng đắn, quyền truy cập, dữ liệu biến đổi và hiệu năng:

| Kịch bản | Điều cần xác nhận |
| --- | --- |
| Dữ liệu tĩnh qua nhiều trang | Không lặp, không sót, đúng thứ tự |
| Nhiều bản ghi cùng timestamp | Tie-breaker giữ đầy đủ kết quả |
| Trang cuối | Không phát cursor tiếp khi hết dữ liệu |
| Đổi filter | Cursor cũ không dùng cho bộ lọc khác |
| Đổi tenant/user | Cursor không mở quyền đọc chéo |
| Sửa token/hết hạn | Lỗi rõ ràng và không chạy query trái scope |
| Chèn/xóa trước ranh giới | Hành vi đúng theo chính sách danh sách sống |
| Sửa sort key | Xác nhận hạn chế hoặc snapshot đã công bố |
| Timeout khi lấy trang | Không biến lỗi thành trang rỗng |
| Offset 0, 1.000, 100.000 | Đo độ trễ và lượng dữ liệu/entry phải duyệt |
| Cassandra token | State gắn đúng partition và query |
| Redis TTL/SCAN | Không giả định thứ tự, snapshot hoặc kết quả cố định |
| Neo4j path | Giới hạn độ sâu, số cạnh và thời gian duyệt |

### 14.1. Ví dụ tập dữ liệu nhỏ chứng minh tie-breaker

```text
Dữ liệu (createdAt DESC, orderId DESC):
(10:03, O-005)
(10:02, O-004)
(10:02, O-003)
(10:01, O-002)
(10:00, O-001)

limit = 2:
Trang 1: O-005, O-004
Trang 2: O-003, O-002
Trang 3: O-001
```

Nếu token trang 2 chỉ lưu `lastCreatedAt=10:02` và truy vấn `createdAt < 10:02`, `O-003` sẽ bị bỏ qua. Cursor phải lưu cặp `(10:02, O-004)` và dùng điều kiện so sánh tương ứng.

### 14.2. Đo bằng tải đại diện

Đo thời gian đầu cuối `p50/p95/p99`, tỷ lệ lỗi/timeout/retry, số bản ghi hoặc entry được đọc, I/O, CPU/RAM, số round-trip, kích thước dữ liệu truyền về và tác động khi dữ liệu đang được ghi. Thử cả trang đầu và trang sâu, tập dữ liệu lệch, khóa nóng, timestamp trùng và token cũ.

Với MongoDB quan sát `explain`; Neo4j dùng `PROFILE`; Cassandra xem partition, paging và consistency; Redis cần kiểm tra chính xác ngữ nghĩa `SCAN`, Sorted Set hoặc Stream. Ghi phiên bản driver, schema/index, kích thước dataset và cấu hình để người khác có thể tái hiện.

## 15. Bài thực hành và tiêu chí lựa chọn

Một ứng dụng giao vận cần:

1. **MongoDB:** hiển thị 20 đơn mới nhất của khách, có filter trạng thái.
2. **Redis:** hiển thị 30 sự kiện gần đây trong feed có TTL, nhiều sự kiện có thể cùng millisecond.
3. **Cassandra:** liệt kê sự kiện quét theo `deviceId` và ngày, với hàng triệu sự kiện/ngày.
4. **Neo4j:** xem danh sách kho hoạt động theo tên và khám phá tối đa 50 đường nối hai kho qua không quá 4 bước.

Hãy xác định cho mỗi màn hình: đơn vị kết quả, khóa lọc, khóa sort, tie-breaker, phạm vi quyền truy cập, offset hay cursor phù hợp, cách biết có trang sau, dữ liệu đổi giữa các request và cách trả lỗi.

**Gợi ý kiểm chứng:** mô tả truy vấn trang đầu/trang sau ở MongoDB, chọn mô hình Redis Sorted Set hoặc Stream thay cho SCAN, thiết kế partition/paging state của Cassandra và tách node pagination khỏi graph-path pagination trong Neo4j. Tạo test dữ liệu tĩnh, đồng timestamp, token sai quyền, token hết hạn, timeout và trang sâu.

Một checklist triển khai tối thiểu:

1. Sort có thứ tự xác định và tie-breaker duy nhất.
2. Filter, quyền và tenant được xác minh lại tại mỗi lần gọi.
3. Page size, độ sâu offset, traversal depth và thời hạn được giới hạn.
4. Cursor được ký/xác minh, có phiên bản, expiry và ràng buộc query.
5. Cơ chế phân trang đúng với khả năng kho, không giả lập offset bằng full scan.
6. Quy tắc dữ liệu thêm/xóa/sửa và mức nhất quán được công bố.
7. Hành vi khi cursor sai/hết hạn hoặc kho timeout được xác định.
8. Có integration tests và benchmark với dữ liệu đại diện, gồm trang sâu.

**Nguyên tắc trung tâm:** offset thuận tiện khi dữ liệu nhỏ hoặc cần số trang và chi phí được kiểm soát; keyset phù hợp khi duyệt theo thứ tự ổn định có index; paging state của Cassandra là cơ chế tiếp tục gắn với query. Chọn cách phân trang từ yêu cầu nghiệp vụ và đường truy cập của kho, không từ cú pháp quen thuộc.
