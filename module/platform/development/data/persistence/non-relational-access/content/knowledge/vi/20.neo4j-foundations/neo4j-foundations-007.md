# Tính tùy chọn của quan hệ và dữ liệu không tồn tại

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java học cách truy cập MongoDB, Redis, Cassandra và Neo4j, đồng thời cân nhắc mô hình dữ liệu, nhất quán, giao dịch, mở rộng và lỗi. Ở chương **Neo4j căn bản**, một khác biệt quan trọng của graph database là **node, quan hệ và thuộc tính không nhất thiết luôn hiện diện**. Việc đọc một node có thể thành công dù node đó không có quan hệ nào thuộc loại ứng dụng quan tâm; một quan hệ có thể tồn tại nhưng node đích lại thiếu thuộc tính hiển thị.

Ví dụ, một `Customer` có thể chưa từng đặt hàng, một `Order` có thể chưa có địa chỉ giao hàng và một hồ sơ có thể không khai báo số điện thoại. Nếu dùng `MATCH` cho toàn bộ chuỗi quan hệ, Cypher có thể **loại bỏ hoàn toàn hàng kết quả** khi một đoạn không tồn tại. Nếu dùng `OPTIONAL MATCH`, Cypher có thể **giữ lại dữ liệu phần bắt buộc và đưa `null` cho phần tùy chọn**. Nhưng nếu đặt `WHERE`, phép tổng hợp hoặc biến đổi danh sách sai chỗ, những hàng được giữ lại vẫn có thể biến mất.

Mục tiêu của bài là phân biệt chính xác:

- **Node gốc không tồn tại** với **node gốc tồn tại nhưng không có quan hệ**.
- **Quan hệ không tồn tại** với **quan hệ có mặt nhưng thuộc tính ở node/relationship thiếu**.
- **Giá trị Cypher `null`** với danh sách rỗng `[]`, giá trị mặc định và chuỗi rỗng.
- **Điều kiện của mẫu OPTIONAL MATCH** với **bộ lọc loại bỏ hàng** sau khi đã match.
- **Kết quả truy vấn không có record** với **record có field `null`** trong Java Neo4j Driver.

Bài sử dụng Cypher phổ biến của Neo4j 5 và Java Driver 5.x làm nền tảng minh họa; một số tính năng được giới thiệu ở các phiên bản mới có thể khác. Ví dụ tạo dữ liệu và constraint chỉ dành cho **database học tập cô lập**, không chạy trên môi trường có dữ liệu thật khi chưa có kế hoạch migration.

## 1. Mô hình đồ thị: không có cạnh không có nghĩa không có node

Một graph cho ứng dụng thương mại:

~~~mermaid
flowchart LR
    A["Customer: Alice"] -->|PLACED| O1["Order: O-101 / PAID"]
    A -->|PLACED| O2["Order: O-102 / NEW"]
    O1 -->|SHIPS_TO| AD["Address: Đà Nẵng"]
    B["Customer: Bob"]
    C["Customer: Chi"] -->|PLACED| O3["Order: O-103 / PAID"]
~~~

Từ sơ đồ này:

- **Alice** tồn tại và có hai quan hệ `PLACED` tới hai đơn.
- Đơn **O-101** có quan hệ `SHIPS_TO` tới một `Address`.
- Đơn **O-102** và **O-103** chưa có quan hệ `SHIPS_TO`.
- **Bob** tồn tại nhưng không có quan hệ `PLACED`.
- Khách hàng ID **missing-999** hoàn toàn không có node tương ứng.

**Bob không có đơn không đồng nghĩa Bob không tồn tại.** API đọc hồ sơ khách phải trả được Bob cùng danh sách đơn rỗng. Ngược lại, khi truy vấn khách `missing-999`, kết quả cần biểu thị node gốc không tồn tại; không nên trả một hồ sơ “tự dựng” có tên rỗng rồi coi là thành công.

### 1.1. Node, relationship, property là ba loại hiện diện độc lập

| Câu hỏi | Đối tượng cần kiểm tra | Ví dụ kết quả |
| --- | --- | --- |
| Khách hàng có tồn tại? | Node `(:Customer)` theo khóa hợp lệ | Có / không |
| Khách hàng có đơn nào không? | Mẫu `(c)-[:PLACED]->(:Order)` | 0, 1 hoặc nhiều |
| Một đơn đã có địa chỉ giao? | Mẫu `(o)-[:SHIPS_TO]->(:Address)` | Có / không |
| Node `Order` có `trackingCode`? | Property `o.trackingCode` | Giá trị hoặc `null` khi không có |
| Quan hệ `PLACED` có `channel`? | Property trên relationship `r.channel` | Giá trị hoặc `null` |
| Đơn có tồn tại nhưng thuộc tenant khác? | Node theo identity kèm authorization | Không được để lộ bằng phản hồi API |

Trong Neo4j, một node có thể mang nhiều label và không cần tất cả node cùng label có cùng tập property, trừ khi có schema constraint tương ứng. Không nên coi quan hệ tùy chọn như một foreign key nullable mà không xác định chiều cạnh, tính duy nhất và chính sách xóa.

### 1.2. Một bộ dữ liệu để tự chạy các truy vấn

Trong database **trống dành riêng cho bài tập**, chạy:

~~~cypher
CREATE
  (alice:Customer {
    tenantId: 'shop-a', customerId: 'cust-1', name: 'Alice'
  }),
  (bob:Customer {
    tenantId: 'shop-a', customerId: 'cust-2', name: 'Bob'
  }),
  (chi:Customer {
    tenantId: 'shop-a', customerId: 'cust-3', name: 'Chi'
  }),
  (o101:Order {
    tenantId: 'shop-a', orderId: 'O-101', status: 'PAID',
    trackingCode: 'TRACK-101'
  }),
  (o102:Order {
    tenantId: 'shop-a', orderId: 'O-102', status: 'NEW'
  }),
  (o103:Order {
    tenantId: 'shop-a', orderId: 'O-103', status: 'PAID'
  }),
  (address:Address {city: 'Đà Nẵng'}),
  (alice)-[:PLACED {channel: 'WEB'}]->(o101),
  (alice)-[:PLACED]->(o102),
  (chi)-[:PLACED]->(o103),
  (o101)-[:SHIPS_TO]->(address);
~~~

Các mã Order và Customer là **ví dụ String**, không phải `elementId` nội bộ của Neo4j. Ứng dụng thực tế nên có khóa nghiệp vụ ổn định, ràng buộc uniqueness và tenant scoping. Tập dữ liệu phía trên cố ý để thiếu `trackingCode` trên O-102/O-103 và thiếu `channel` trên một số quan hệ để học cách phân biệt trường hợp vắng mặt.

## 2. Cypher chạy theo dòng kết quả: `MATCH` bắt buộc

Cypher xử lý truy vấn như **chuỗi các mệnh đề chuyển tiếp tập hàng**. Mỗi hàng gắn biến như `c`, `o`, `r` với node/relationship/value. Khi một mệnh đề `MATCH` không tìm được mẫu phù hợp, hàng đầu vào đó **không đi tiếp**.

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a',
  customerId: 'cust-2'
})
MATCH (c)-[:PLACED]->(o:Order)
RETURN c.customerId AS customerId, o.orderId AS orderId;
~~~

Đối với Bob, `MATCH` đầu tiên tìm thấy node `c`. `MATCH` thứ hai yêu cầu **bắt buộc có quan hệ `PLACED` và node Order ở đầu kia**; vì không có, truy vấn trả **0 record**.

Khi chỉ nhìn kết quả 0 record, Java không thể biết “Bob không tồn tại” hay “Bob có nhưng không có đơn”. **Lỗi không nằm ở Java mapping** mà ở cách truy vấn yêu cầu một mẫu tùy chọn như điều kiện bắt buộc.

### 2.1. MATCH trên toàn bộ chuỗi có thể loại bỏ dữ liệu hợp lệ

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-1'
})-[:PLACED]->(o:Order)-[:SHIPS_TO]->(a:Address)
RETURN c.customerId, o.orderId, a.city;
~~~

Alice có **hai đơn**, nhưng chỉ O-101 có địa chỉ; truy vấn trên chỉ trả **O-101**. O-102 biến mất khỏi result không phải vì đơn không tồn tại, mà vì mẫu bắt buộc còn yêu cầu `SHIPS_TO`.

Tình huống tương tự xảy ra với đồ thị User–Profile–Avatar, Project–Member–Role, Product–Category–Review hoặc Account–Subscription–PaymentMethod: nếu phần cuối là tùy chọn, **không nối tất cả bằng các `MATCH` bắt buộc**.

### 2.2. Bắt buộc và tùy chọn phải theo hợp đồng nghiệp vụ

Một số quan hệ nên **bắt buộc**: ví dụ API “tìm các Order đã có Customer owner” có thể loại những node Order mồ côi nếu thiết kế quy định như vậy. Nhưng nếu API “hiển thị Customer cùng các Order nếu có”, `PLACED` là **tùy chọn** cho mục đích đọc.

Đừng sử dụng `OPTIONAL MATCH` cho mọi thứ chỉ để không bị kết quả rỗng; nó có thể che **dữ liệu hỏng** ở những liên kết đáng ra bắt buộc. Đầu tiên xác định “đối tượng gốc có bắt buộc tồn tại?” và “cạnh nào có thể thiếu theo nghiệp vụ?”.

## 3. `OPTIONAL MATCH`: giữ hàng và điền `null` cho phần không khớp

Thay `MATCH` thứ hai bằng `OPTIONAL MATCH`:

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-2'
})
OPTIONAL MATCH (c)-[r:PLACED]->(o:Order)
RETURN c.customerId AS customerId,
       o.orderId AS orderId,
       type(r) AS relationshipType;
~~~

Kết quả cho Bob có **một hàng**:

| customerId | orderId | relationshipType |
| --- | --- | --- |
| `cust-2` | `null` | `null` |

Ý nghĩa:

1. `MATCH` gốc tìm thấy Bob.
2. `OPTIONAL MATCH` thử tìm mẫu `(c)-[r:PLACED]->(o)`.
3. Vì không có, Cypher **không loại hàng của Bob**; các biến chỉ xuất hiện trong mẫu tùy chọn (`r`, `o`) được điền `null`.
4. `o.orderId` và `type(r)` được tính trên giá trị null nên trả null.

Khi query Alice:

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-1'
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
RETURN c.customerId AS customerId,
       o.orderId AS orderId
ORDER BY orderId;
~~~

Kết quả có **hai hàng**, O-101 và O-102. `OPTIONAL MATCH` không biến quan hệ một-nhiều thành danh sách tự động: **một match tạo một hàng**. Nếu không có match, có **một hàng null-extended** theo từng hàng đầu vào; nếu có nhiều match, có nhiều hàng.

### 3.1. OPTIONAL MATCH tương tự outer join nhưng không hoàn toàn là ORM relation

Tư duy hữu ích:

~~~text
MATCH Customer -> zero or more root rows
OPTIONAL MATCH Order ->
    có N related Orders: N output rows
    không có related Orders: 1 output row, Order = null
~~~

Hãy nhớ Cypher đang xử lý **mẫu đồ thị và dòng kết quả**, không phải tự materialize một `Customer.orders` Java List. Tầng Java cần tự gom hàng hoặc dùng Cypher `collect(...)` để trả danh sách.

### 3.2. Không tìm được node gốc vẫn là 0 record

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'missing-999'
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
RETURN c.customerId, o.orderId;
~~~

Không có node Customer gốc nên `MATCH` đầu vào đã tạo **0 hàng**. `OPTIONAL MATCH` ở sau **không thể “hồi sinh” một hàng chưa từng tồn tại**. Do đó:

| Đối tượng Customer | Quan hệ PLACED | Trạng thái Cypher |
| --- | --- | --- |
| Có Bob | Không | 1 record với `o = null` |
| Có Alice | 2 Order | 2 records với `o` cụ thể |
| Không có khách `missing-999` | Không có đầu vào | **0 records** |

Đây là nền tảng để API trả **404 khi Customer gốc vắng mặt** nhưng **200 và danh sách `orders=[]` khi Customer tồn tại mà chưa có đơn**.

## 4. OPTIONAL MATCH theo từng chặng: tránh mất cả đoạn mẫu

Giả sử API muốn lấy Customer, mỗi Order và Address nếu có. Có hai cách viết **khác ngữ nghĩa**:

~~~cypher
// Không phù hợp nếu muốn giữ Order thiếu địa chỉ:
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-1'
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)-[:SHIPS_TO]->(a:Address)
RETURN o.orderId AS orderId, a.city AS city;
~~~

Toàn bộ mẫu trong một `OPTIONAL MATCH` phải khớp. Nếu O-102 không có `SHIPS_TO`, mẫu dài đó **không thể trả O-102**. Chỉ O-101 xuất hiện vì có cả hai cạnh.

Viết theo từng chặng:

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-1'
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
OPTIONAL MATCH (o)-[:SHIPS_TO]->(a:Address)
RETURN o.orderId AS orderId, a.city AS city
ORDER BY orderId;
~~~

| orderId | city |
| --- | --- |
| `O-101` | `Đà Nẵng` |
| `O-102` | `null` |

Ở truy vấn thứ hai, `OPTIONAL MATCH` thứ nhất ràng buộc `o` cho từng đơn, thứ hai chỉ tìm Address nếu có. Nếu không có Address, `o` **vẫn được giữ**, `a` thành null. Đây là một kỹ thuật quan trọng để hiển thị một aggregate có nhiều liên kết tùy chọn.

### 4.1. Khi chặng đầu không có match

Với Bob, `o = null` ngay sau optional đầu. Mẫu `(o)-[:SHIPS_TO]->(a)` không tìm được Address, nhưng Cypher tiếp tục giữ hàng Bob với `a = null`. Không dùng `MATCH (o)-[:SHIPS_TO]->(a)` bắt buộc ngay sau optional nếu muốn giữ Bob.

### 4.2. Cardinality không bị giới hạn một-một bởi OPTIONAL MATCH

Nếu Order có ba Address hoặc ba relationship `SHIPS_TO` (dữ liệu không hợp lệ theo nghiệp vụ nhưng graph cho phép nếu không ràng buộc), optional thứ hai tạo ba hàng cho Order đó. `OPTIONAL MATCH` **không đảm bảo chỉ một node đích**. Nếu yêu cầu một địa chỉ hiện hành, phải mô hình hóa một quan hệ duy nhất, thời gian hiệu lực, điều kiện và constraint/transaction được thiết kế phù hợp; không trông chờ `single()` ở Java giải quyết dữ liệu duplicate.

## 5. `WHERE` đi với `OPTIONAL MATCH` hay `WITH` tạo kết quả khác nhau

Đây là điểm gây lỗi phổ biến nhất. Trong Cypher, `WHERE` **ngay sau `OPTIONAL MATCH`** là **bộ phận của điều kiện tìm mẫu tùy chọn**, không phải một filter chung dùng sau khi đã tạo hàng null-extended.

Mục tiêu: liệt kê Customer kể cả chưa có Order `PAID`.

~~~cypher
MATCH (c:Customer {tenantId: 'shop-a'})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
WHERE o.status = 'PAID' AND o.tenantId = c.tenantId
RETURN c.customerId AS customerId,
       o.orderId AS paidOrderId
ORDER BY customerId, paidOrderId;
~~~

Với dữ liệu mẫu:

| customerId | paidOrderId |
| --- | --- |
| `cust-1` | `O-101` |
| `cust-2` | `null` |
| `cust-3` | `O-103` |

Điều kiện status/tenant làm hẹp **mẫu Order mà OPTIONAL MATCH cố gắng tìm**; Bob vẫn có hàng null. Một Customer chỉ có đơn `NEW` cũng vẫn xuất hiện với `paidOrderId = null`.

### 5.1. Đưa filter sang WITH sẽ loại mất các hàng null

~~~cypher
MATCH (c:Customer {tenantId: 'shop-a'})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
WITH c, o
WHERE o.status = 'PAID'
RETURN c.customerId AS customerId,
       o.orderId AS paidOrderId;
~~~

`WITH ... WHERE` là **lọc các hàng đã có**. Với Bob, `o=null` nên biểu thức `o.status = 'PAID'` là `null` chứ không phải true; hàng Bob bị loại. Kết quả sẽ **không** chứa Bob. Tùy yêu cầu API, đó là lỗi nghiệp vụ.

Điểm cần thuộc:

~~~text
OPTIONAL MATCH pattern
WHERE predicate              -> predicate thuộc mẫu optional;
                                root row được giữ nếu không khớp

OPTIONAL MATCH pattern
WITH root, optionalValue
WHERE predicate              -> lọc hàng sau optional;
                                có thể xóa root row có optionalValue=null
~~~

### 5.2. Điều kiện thuộc mẫu nào phải đứng cùng MATCH đó

~~~cypher
MATCH (c:Customer {tenantId: 'shop-a'})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
  WHERE o.status = 'PAID'
OPTIONAL MATCH (o)-[:SHIPS_TO]->(a:Address)
  WHERE a.city = 'Đà Nẵng'
RETURN c.customerId, o.orderId, a.city;
~~~

`WHERE o.status='PAID'` thuộc optional thứ nhất; `WHERE a.city='Đà Nẵng'` thuộc optional thứ hai. Nếu muốn tìm **Order thuộc cùng tenant** và Address phù hợp theo quyền truy cập, phải đặt các predicate đó vào đúng mẫu/query scope tương ứng.

Không tùy tiện thêm `WHERE` sau `WITH` mà không nghĩ tới `null`. Cũng không chuyển mọi filter sang optional để giữ record nếu use case thực sự **muốn loại Customers không có đơn phù hợp**.

## 6. Cypher `null`: giá trị không xác định khác với false và danh sách rỗng

Cypher dùng `null` để biểu diễn giá trị vắng mặt/chưa xác định. Khi đọc property không tồn tại hoặc biến node từ `OPTIONAL MATCH` không khớp, truy cập property có thể cho `null`. Nhưng `null` **không phải** một chuỗi rỗng, số không, Boolean false hay một node “trống”.

~~~cypher
RETURN
  null = null            AS equalityResult,
  null IS NULL           AS nullCheck,
  null IS NOT NULL       AS presentCheck,
  coalesce(null, 'N/A')  AS fallback;
~~~

Kết quả khái niệm:

| Biểu thức | Kết quả |
| --- | --- |
| `null = null` | `null` |
| `null IS NULL` | `true` |
| `null IS NOT NULL` | `false` |
| `coalesce(null, 'N/A')` | `'N/A'` |
| `'x' <> null` | `null` |
| `1 + null` | `null` |

Lỗi phổ biến là kiểm tra `WHERE o.trackingCode = null`. Trong Cypher, so sánh với `null` bằng `=`/`<>` không trả Boolean true như người viết kỳ vọng; hãy dùng **`IS NULL` và `IS NOT NULL`**.

### 6.1. Ba giá trị logic

Một số ví dụ:

~~~cypher
RETURN
  (true AND null)   AS a,
  (false AND null)  AS b,
  (true OR null)    AS c,
  (false OR null)   AS d,
  (NOT null)        AS e;
~~~

| Biểu thức | Kết quả |
| --- | --- |
| `true AND null` | `null` |
| `false AND null` | `false` |
| `true OR null` | `true` |
| `false OR null` | `null` |
| `NOT null` | `null` |

Trong `WHERE` dùng để lọc hàng, chỉ predicate đánh giá thành **`true`** mới giữ hàng; `false` và `null` đều không giữ. Đó là lý do `WHERE o.status = 'PAID'` sau `WITH` có thể loại khách không có đơn.

### 6.2. Mẫu lọc đúng với nullable property

~~~cypher
// Chỉ các Order có trackingCode:
MATCH (o:Order {tenantId: 'shop-a'})
WHERE o.trackingCode IS NOT NULL
RETURN o.orderId, o.trackingCode;
~~~

~~~cypher
// Các Order thiếu trackingCode:
MATCH (o:Order {tenantId: 'shop-a'})
WHERE o.trackingCode IS NULL
RETURN o.orderId;
~~~

Với dữ liệu mẫu, O-101 có trackingCode; O-102 và O-103 không có. Khi một property không tồn tại, `o.trackingCode` đọc ra `null`. Nếu schema có **property existence constraint** phù hợp, trường hợp thiếu có thể bị chặn ngay khi ghi; nhưng các tính năng constraint và edition được hỗ trợ khác nhau.

### 6.3. `NOT o.status = 'PAID'` khác với yêu cầu “không có trạng thái PAID”

Nếu `o` hoặc `o.status` là null:

~~~cypher
RETURN NOT (null = 'PAID') AS notPaid;
// null, không phải true
~~~

Muốn chấp nhận cả trạng thái không khai báo, hãy viết hợp đồng rõ:

~~~cypher
MATCH (o:Order {tenantId: 'shop-a'})
WHERE o.status IS NULL OR o.status <> 'PAID'
RETURN o.orderId;
~~~

**Nhưng không mặc định coi trạng thái thiếu là “chưa thanh toán”.** Nếu `status` là field bắt buộc về nghiệp vụ, thiếu field là lỗi dữ liệu cần phát hiện, không phải một trạng thái hợp lệ để cho phép chuyển tiếp.

## 7. Property thiếu, relationship thiếu và node null không giống nhau

Truy vấn sau có thể trả cùng chuỗi `null` cho nhiều nguyên nhân khác nhau:

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-1'
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
RETURN o.orderId AS id,
       o.trackingCode AS trackingCode;
~~~

Với Alice, O-101 có trackingCode và O-102 không có; cả hai Order vẫn tồn tại. Với Bob, `o` không tồn tại trong mẫu nên cả `id` và `trackingCode` đều là null. Để phân biệt:

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: $customerId
})
OPTIONAL MATCH (c)-[r:PLACED]->(o:Order)
RETURN c.customerId AS customerId,
       (o IS NOT NULL) AS hasOrder,
       (r IS NOT NULL) AS hasPlacedRelationship,
       (o.trackingCode IS NOT NULL) AS hasTrackingCode,
       o.orderId AS orderId,
       o.trackingCode AS trackingCode;
~~~

| Khách | hasOrder | hasPlacedRelationship | hasTrackingCode |
| --- | --- | --- | --- |
| Bob | `false` | `false` | `false` |
| Alice/O-101 | `true` | `true` | `true` |
| Alice/O-102 | `true` | `true` | `false` |

Nếu bạn chỉ trả `trackingCode` và bỏ `hasOrder`/`orderId`, client không biết `null` đến từ “chưa có Order” hay “Order chưa được cấp mã vận chuyển”. API cần đủ thông tin để diễn đạt ý nghĩa dữ liệu.

### 7.1. Thuộc tính trên chính quan hệ cũng có thể thiếu

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-1'
})
OPTIONAL MATCH (c)-[r:PLACED]->(o:Order)
RETURN o.orderId AS orderId,
       r.channel AS orderChannel,
       (r IS NOT NULL) AS relationshipExists,
       (r.channel IS NOT NULL) AS channelExists;
~~~

Kết quả O-101 có `channel='WEB'`, O-102 có `r` tồn tại nhưng `r.channel` không có. Đừng biến “channel không được ghi trên edge” thành “edge không tồn tại”.

### 7.2. Neo4j không lưu property có giá trị null như một field thông thường

Nếu property optional chưa có và code thực hiện:

~~~cypher
MATCH (o:Order {
  tenantId: 'shop-a', orderId: 'O-101'
})
SET o.trackingCode = null
RETURN o.trackingCode;
~~~

Neo4j xử lý việc đặt property thành `null` như **loại bỏ property**. Trong graph, điều đó khác một document MongoDB có thể phân biệt field **vắng mặt** và field có BSON `null`. Nếu ứng dụng cần biết ba trạng thái “chưa được cung cấp”, “đã xác nhận không áp dụng” và “đã có giá trị”, không dùng một property nullable để gói cả ba ý nghĩa.

Có thể biểu diễn rõ bằng một **status** riêng, ví dụ:

~~~text
trackingStatus = NOT_REQUESTED | NOT_APPLICABLE | ASSIGNED
trackingCode   = chỉ có khi ASSIGNED
~~~

Một số trường hợp phù hợp mô hình graph hơn nếu dùng **một node/quan hệ mô tả trạng thái** thay vì nhiều property nullable. Nhưng thêm node cho mọi field cũng có chi phí traversal và quản lý; chọn mô hình theo access pattern và invariant.

### 7.3. `properties(n)` và `keys(n)` cho kiểm tra dữ liệu

~~~cypher
MATCH (o:Order {
  tenantId: 'shop-a', orderId: 'O-102'
})
RETURN keys(o) AS presentKeys,
       properties(o) AS presentProperties;
~~~

`keys(o)` cho các property keys thực sự hiện diện; `properties(o)` cho map hiện có. Đây là công cụ hữu ích khi phân tích dữ liệu legacy và migration. Không phát tán `properties(o)` ra API công khai vì nó có thể chứa nhiều field nhạy cảm hơn DTO được phép trả.

## 8. `coalesce` và giá trị mặc định: hiển thị khác với sự thật dữ liệu

`coalesce(a, b, c)` chọn giá trị đầu tiên không null. Ví dụ hiển thị:

~~~cypher
MATCH (o:Order {tenantId: 'shop-a'})
RETURN o.orderId AS orderId,
       coalesce(o.trackingCode, 'Chưa cấp mã') AS trackingDisplay
ORDER BY orderId;
~~~

Kết quả cho O-102/O-103 có chuỗi “Chưa cấp mã”. Đây là **giá trị hiển thị suy ra**, không có nghĩa Neo4j đã lưu chuỗi đó vào property.

### 8.1. Coalesce không làm node tùy chọn xuất hiện

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-2'
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
RETURN coalesce(o.orderId, 'NO_ORDER') AS orderIdView;
~~~

Bob nhận `'NO_ORDER'`. Nhưng nếu `Order` tồn tại mà `orderId` thiếu, biểu thức **cũng** trả `'NO_ORDER'`. Vì vậy **không** dùng string fallback để phân biệt quan hệ thiếu, node không có ID và đơn hàng thật chưa cấp ID.

Tốt hơn:

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-2'
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
RETURN (o IS NOT NULL) AS hasOrder,
       o.orderId AS orderId;
~~~

Java có thể xây DTO với `hasOrder` và nullable `orderId`, hoặc trả một danh sách Order rỗng trong Customer DTO.

### 8.2. Giá trị mặc định trong API phải có kiểu và nghĩa

Không nên trả:

~~~json
{"orderCount": null}
~~~

chỉ vì không có đơn, nếu hợp đồng quy định `orderCount` là số đếm có thể bằng `0`. Ngược lại, nếu trường `paidAt` chưa tồn tại, `0` hoặc epoch time không phải là một thời điểm thanh toán hợp lệ. Hãy quyết định:

- **Số đếm:** thường là `0` khi không có bản ghi liên quan.
- **Danh sách:** thường là `[]` khi node gốc tồn tại nhưng không có phần tử.
- **Trường ngày/giờ hoặc giá trị tùy chọn:** có thể là JSON `null` khi chưa có; không tự bịa.
- **Node gốc không tồn tại:** là kết quả NotFound, không phải DTO mặc định.

## 9. Tìm **có** hoặc **không có** quan hệ bằng `EXISTS` subquery

Nếu chỉ cần biết “khách hàng có ít nhất một đơn PAID không?”, không nhất thiết mở rộng mọi Order thành nhiều hàng rồi đếm:

~~~cypher
MATCH (c:Customer {tenantId: 'shop-a'})
RETURN c.customerId AS customerId,
       EXISTS {
         MATCH (c)-[:PLACED]->(o:Order)
         WHERE o.tenantId = c.tenantId
           AND o.status = 'PAID'
       } AS hasPaidOrder
ORDER BY customerId;
~~~

| customerId | hasPaidOrder |
| --- | --- |
| `cust-1` | `true` |
| `cust-2` | `false` |
| `cust-3` | `true` |

`EXISTS { ... }` là biểu thức Boolean kiểm tra liệu mẫu bên trong có **ít nhất một hàng**; không phải `OPTIONAL MATCH` trả node tùy chọn. Các biến như `c` ở bên ngoài có thể được tham chiếu bên trong để **correlate** theo từng customer. Các biến mới chỉ tồn tại trong phạm vi subquery.

### 9.1. Tìm Customer **không có Order**

~~~cypher
MATCH (c:Customer {tenantId: 'shop-a'})
WHERE NOT EXISTS {
  MATCH (c)-[:PLACED]->(o:Order)
  WHERE o.tenantId = c.tenantId
}
RETURN c.customerId AS customerWithoutOrder;
~~~

Kết quả chỉ có `cust-2` trong dữ liệu mẫu.

So với:

~~~cypher
MATCH (c:Customer {tenantId: 'shop-a'})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
WHERE o.tenantId = c.tenantId
WITH c, o
WHERE o IS NULL
RETURN c.customerId;
~~~

Cả hai có thể cho kết quả tương ứng với tập dữ liệu đơn giản, nhưng `NOT EXISTS` diễn đạt trực tiếp mục tiêu **phủ định sự tồn tại của một pattern**. Khi một node có nhiều quan hệ, mở rộng rồi lọc có thể làm query plan lớn hơn cần thiết. Chọn cách nào tốt hơn dựa trên `PROFILE` và workload.

### 9.2. Tránh nhầm "không có Order PAID" với "có Order chưa PAID"

Đây là hai yêu cầu **khác nhau**:

~~~cypher
// A. Khách KHÔNG có bất kỳ Order PAID nào:
MATCH (c:Customer {tenantId: 'shop-a'})
WHERE NOT EXISTS {
  MATCH (c)-[:PLACED]->(o:Order)
  WHERE o.status = 'PAID' AND o.tenantId = c.tenantId
}
RETURN c.customerId;
~~~

~~~cypher
// B. Khách CÓ ít nhất một Order không phải PAID:
MATCH (c:Customer {tenantId: 'shop-a'})
WHERE EXISTS {
  MATCH (c)-[:PLACED]->(o:Order)
  WHERE o.status <> 'PAID' AND o.tenantId = c.tenantId
}
RETURN c.customerId;
~~~

Với dữ liệu mẫu, **A** trả Bob; **B** trả Alice (vì Alice có O-102 NEW) dù Alice cũng có đơn PAID. Đây là khác biệt giữa **`NOT EXISTS(PAID)`** và **`EXISTS(NOT PAID)`**; không được biến đổi tùy tiện khi viết rule bảo mật/khuyến mãi.

### 9.3. Điều kiện tenant trong EXISTS cũng là ranh giới bảo mật

Khi `EXISTS` nối Customer và Order, truy vấn phải đảm bảo scope của Order, ví dụ `o.tenantId = c.tenantId` nếu schema sử dụng tenant ở cả hai node. **Không giả định chỉ vì Customer thuộc shop-a thì mọi Order nối từ nó cũng thuộc shop-a**: dữ liệu legacy hoặc một lỗi ghi edge có thể tạo cross-tenant relationship. Cần bảo vệ ở read query, write path và kiểm thử dữ liệu bất thường.

## 10. Đếm và gom danh sách: `count(*)` khác `count(o)`

Với Bob:

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-2'
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
RETURN c.customerId AS customerId,
       count(*) AS rowCount,
       count(o) AS orderCount,
       collect(o.orderId) AS orderIds;
~~~

Kết quả:

| customerId | rowCount | orderCount | orderIds |
| --- | ---: | ---: | --- |
| `cust-2` | 1 | 0 | `[]` |

Giải thích:

- `count(*)` đếm **số hàng**, bao gồm hàng `o = null` do `OPTIONAL MATCH` tạo.
- `count(o)` đếm **giá trị `o` không null**, nên bằng 0.
- `collect(o.orderId)` gom những giá trị không null; với Bob tạo **danh sách rỗng**.

Nếu dùng `count(*)` làm số đơn, Bob sẽ bị đếm thành **1 đơn ảo**. Hãy chọn `count(o)` hoặc `count(DISTINCT o)` tùy đường traversal/có duplicate.

### 10.1. Gom Order của mỗi Customer thành một List

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: $customerId
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
WHERE o.tenantId = c.tenantId
WITH c, o
ORDER BY o.orderId
RETURN c.customerId AS customerId,
       collect(o {
         .orderId, .status, .trackingCode
       }) AS orders;
~~~

Kết quả khái niệm:

~~~json
{
  "customerId": "cust-2",
  "orders": []
}
~~~

Với Alice, `orders` là danh sách hai map (O-101 và O-102). `collect(null)` cho ra `[]`, nên khách có 0 đơn vẫn nhận record chứa danh sách rỗng. Nếu Customer gốc không tồn tại, **không có nhóm `c` để trả**, vì thế kết quả là 0 record.

**Cảnh báo:** sử dụng `collect` trên khách có hàng triệu Order có thể xây một list khổng lồ, tiêu tốn memory phía Neo4j và Java. Với API danh sách nhiều phần tử, dùng **phân trang theo order key/time** và giới hạn; không lấy toàn bộ rồi cắt trong Java.

### 10.2. Hai OPTIONAL MATCH độc lập có thể nhân số hàng

Giả sử Customer có 2 Order và 3 địa chỉ liên hệ:

~~~cypher
MATCH (c:Customer {tenantId: 'shop-a'})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
OPTIONAL MATCH (c)-[:HAS_CONTACT]->(contact:Contact)
RETURN c.customerId,
       count(o) AS orderCount,
       count(contact) AS contactCount;
~~~

Đối với customer đó có thể có **2 × 3 = 6 hàng**, làm `count(o)` và `count(contact)` đều thành 6. Đây là **row multiplication** do ghép hai tập quan hệ một-nhiều trong cùng dòng kết quả.

Biện pháp:

~~~cypher
MATCH (c:Customer {tenantId: 'shop-a'})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
WITH c, count(DISTINCT o) AS orderCount
OPTIONAL MATCH (c)-[:HAS_CONTACT]->(contact:Contact)
RETURN c.customerId AS customerId,
       orderCount,
       count(DISTINCT contact) AS contactCount;
~~~

`DISTINCT` giúp tránh đếm lặp theo node khi traversal nhân hàng; `WITH` gom Order trước khi mở rộng tập Contact. Tuy nhiên `DISTINCT` và các phép aggregate cũng có chi phí. Với các collection độc lập rất lớn, có thể thiết kế **subqueries riêng**/projection phù hợp để giữ cardinality có kiểm soát.

### 10.3. Phân biệt empty list và thiếu property trong JSON

`collect(...) = []` thể hiện **có thực hiện truy vấn danh sách và không có phần tử hợp lệ**. `null` trên `shippingCity` thể hiện “không có giá trị được xác định cho field đó”. Không đổi tất cả trường không hiện diện thành `[]` vì một trường scalar như tên khách hoặc ngày thanh toán không phải list.

## 11. Java Neo4j Driver: 0 record khác với record chứa `null`

Trong Java Neo4j Driver, truy vấn trả về `Result` gồm các `Record`. Một `Record` có thể chứa các `Value` là null theo ngữ nghĩa Cypher. Hai tình huống này **không được gộp làm một**:

~~~text
MATCH Customer không tìm thấy
  -> Result không có Record

MATCH Customer tìm thấy
OPTIONAL MATCH Order không tìm thấy
  -> Result có Record, Value của o = NULL
~~~

Ví dụ dùng Java Driver 5.x:

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

public final class Neo4jReadDemo {
    public static void main(String[] args) {
        String uri = System.getenv("NEO4J_URI");
        String user = System.getenv("NEO4J_USER");
        String password = System.getenv("NEO4J_PASSWORD");
        if (uri == null || user == null || password == null) {
            throw new IllegalArgumentException("Neo4j configuration required");
        }

        try (Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic(user, password));
             Session session = driver.session(
                 SessionConfig.forDatabase("neo4j"))) {

            var rows = session.executeRead(tx ->
                tx.run("""
                    MATCH (c:Customer {
                      tenantId: $tenantId,
                      customerId: $customerId
                    })
                    OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
                    RETURN c.customerId AS customerId,
                           o.orderId AS orderId
                    ORDER BY orderId
                    """,
                    Map.of("tenantId", "shop-a", "customerId", "cust-2"))
                  .list()
            );

            // Bob: rows.size() == 1 và orderId là Neo4j NULL.
            // Customer không tồn tại: rows.isEmpty() == true.
            System.out.println("rows: " + rows.size());
        }
    }
}
~~~

`Driver` thường được tạo **một lần theo vòng đời application** và chia sẻ giữa các threads; `Session` là đơn vị công việc ngắn, cần đóng đúng cách và **không dùng đồng thời bởi nhiều threads**. Ví dụ `Driver` được mở và đóng trong `main` cho dễ hiểu, không phải thiết kế mở kết nối mới cho mỗi HTTP request.

### 11.1. Đọc nullable value an toàn

~~~java
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;
import org.neo4j.driver.Value;
import java.util.Map;

Result result = tx.run("""
    MATCH (c:Customer {
      tenantId: $tenantId, customerId: $customerId
    })
    OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
    RETURN c.customerId AS customerId,
           o AS orderNode,
           o.orderId AS orderId
    """, Map.of("tenantId", tenantId, "customerId", customerId));

if (!result.hasNext()) {
    // Không có Customer gốc khớp tenant + ID.
} else {
    Record record = result.next();
    Value orderNode = record.get("orderNode");
    if (orderNode.isNull()) {
        // Có Customer nhưng không có Order cho hàng này.
    } else {
        // Có Order. Đọc property có thể vẫn là null.
        Value orderId = record.get("orderId");
        String id = orderId.isNull() ? null : orderId.asString();
    }
}
~~~

Đoạn trên giả định đang ở **trong callback transaction `tx`** và chỉ minh họa cách phân loại từng Record; nếu Customer có nhiều Order, phải duyệt toàn bộ `Result` hoặc aggregate trong Cypher, không gọi `next()` một lần rồi âm thầm bỏ các đơn còn lại.

**Không gọi `record.get("orderNode").asNode()` khi `isNull() == true`**: chuyển đổi một Neo4j NULL sang Node hoặc String không hợp lệ có thể ném exception. Tương tự, khi query chỉ trả `orderId`, giá trị `null` chưa nói được nguyên nhân, trừ khi đã giữ lại biến/flag thể hiện node có tồn tại hay không.

### 11.2. Map kết quả thành DTO có hợp đồng rõ

API thường muốn trả:

~~~json
{
  "customerId": "cust-2",
  "orders": []
}
~~~

Thay vì trả một list record thô với `orderId=null`, hãy gom danh sách trong Cypher và dùng DTO Java:

~~~java
import java.util.List;

record OrderSummary(String orderId, String status) {}
record CustomerOrders(String customerId, List<OrderSummary> orders) {}
~~~

Ví dụ adapter:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;

final class CustomerGraphReader {
    private final Driver driver;

    CustomerGraphReader(Driver driver) {
        this.driver = driver;
    }

    Optional<CustomerOrders> findCustomerOrders(
            String tenantId, String customerId) {
        String cypher = """
            MATCH (c:Customer {
              tenantId: $tenantId, customerId: $customerId
            })
            OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
            WHERE o.tenantId = c.tenantId
            WITH c, o
            ORDER BY o.orderId
            RETURN c.customerId AS customerId,
                   collect(o{.orderId, .status}) AS orders
            """;

        try (Session session =
                 driver.session(SessionConfig.forDatabase("neo4j"))) {
            return session.executeRead(tx -> {
                Result result = tx.run(cypher,
                    Map.of("tenantId", tenantId,
                           "customerId", customerId));
                if (!result.hasNext()) {
                    return Optional.<CustomerOrders>empty();
                }

                // Với unique business key, query trả đúng một hàng
                // aggregate cho Customer. Duplicate node là lỗi dữ liệu.
                Record record = result.single();
                List<OrderSummary> orders = new ArrayList<>();
                List<Map<String, Object>> rawOrders =
                    record.get("orders").asList(value -> value.asMap());

                for (Map<String, Object> raw : rawOrders) {
                    String id = (String) raw.get("orderId");
                    String status = (String) raw.get("status");
                    if (id == null) {
                        throw new IllegalStateException(
                            "Order missing business ID");
                    }
                    orders.add(new OrderSummary(id, status));
                }
                return Optional.of(new CustomerOrders(
                    record.get("customerId").asString(), orders));
            });
        }
    }
}
~~~

Giải thích:

- `MATCH` phần Customer quyết định **NotFound**. Nếu không có Customer hợp lệ trong tenant, `Optional.empty()`.
- `OPTIONAL MATCH` giữ Customer khi không có Order; `collect(...)` tạo list rỗng.
- `WHERE o.tenantId = c.tenantId` gắn với mẫu tùy chọn để ngăn trả Order khác tenant.
- Nếu có các Order nhưng property `status` vắng mặt, adapter giữ `status = null` (hoặc chủ động báo lỗi nếu domain bắt buộc), **không** tự xem Order như vắng mặt.
- `Result.single()` chỉ hợp lệ khi khóa Customer đảm bảo duy nhất; nếu có dữ liệu trùng, nó có thể ném exception, đúng hơn là âm thầm chọn một bản.
- Kết quả được **materialize và map trong callback**; không trả raw `Result` ra ngoài transaction sau khi session đã đóng.

Đoạn Java dùng `record` của Java 17 và driver syntax phù hợp Java 17/Neo4j Driver 5.x. Trong dự án thật nên dùng type mapper, validation và metrics nhất quán, không copy logic đọc bản ghi thiếu vào mỗi controller.

### 11.3. Không biến mọi lỗi driver thành Optional.empty

~~~java
try {
    return reader.findCustomerOrders(tenantId, customerId);
} catch (Exception ignored) {
    return Optional.empty(); // SAI
}
~~~

Nếu connection bị ngắt, server không có quorum, query sai cú pháp hoặc dữ liệu map sai, `Optional.empty()` sẽ khiến API **trả 404 giả**. Với nguồn dữ liệu có thẩm quyền, đây là lỗi nghiêm trọng. Phải phân loại NotFound, BadInput, AccessDenied, DataIntegrityError, TransientFailure và outcome chưa chắc chắn riêng.

## 12. Giữ dữ liệu tùy chọn khi Java cần nhiều mức quan hệ

Giả sử API cần Order kèm Address nếu có. Cypher nên đặt `MATCH` trên Order vì Order là đối tượng gốc:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[:SHIPS_TO]->(a:Address)
RETURN o.orderId AS orderId,
       o.status AS status,
       a.city AS shippingCity,
       (a IS NOT NULL) AS hasShippingAddress;
~~~

Nếu O-102 tồn tại nhưng chưa có Address, câu query trả:

~~~json
{
  "orderId": "O-102",
  "status": "NEW",
  "shippingCity": null,
  "hasShippingAddress": false
}
~~~

Nếu `Order` không tồn tại theo tenant/key, câu query trả **0 record**. Java:

~~~java
record OrderDetails(
    String orderId,
    String status,
    String shippingCity,
    boolean hasShippingAddress
) {}

Optional<OrderDetails> loadOrder(
        org.neo4j.driver.TransactionContext tx,
        String tenantId, String orderId) {
    var result = tx.run("""
        MATCH (o:Order {
          tenantId: $tenantId, orderId: $orderId
        })
        OPTIONAL MATCH (o)-[:SHIPS_TO]->(a:Address)
        RETURN o.orderId AS orderId,
               o.status AS status,
               a.city AS shippingCity,
               (a IS NOT NULL) AS hasAddress
        """, Map.of("tenantId", tenantId, "orderId", orderId));

    if (!result.hasNext()) return Optional.empty();
    var record = result.single();
    var city = record.get("shippingCity");
    return Optional.of(new OrderDetails(
        record.get("orderId").asString(),
        record.get("status").asString(),
        city.isNull() ? null : city.asString(),
        record.get("hasAddress").asBoolean()
    ));
}
~~~

Ví dụ giả định **tối đa một Address cho Order** và `status` bắt buộc. Nếu có hai `SHIPS_TO` relationships, `Result.single()` có thể ném; đó là dấu hiệu data-integrity/thiết kế graph cần sửa, không nên `LIMIT 1` tùy tiện để che. Muốn chọn địa chỉ có hiệu lực, hãy mô hình hóa `effectiveFrom`/`isCurrent` và query/constraint phù hợp.

### 12.1. Khi không muốn trả boolean thừa

Nếu hợp đồng API quy định `shippingAddress` là một object nullable, có thể trả:

~~~json
{
  "orderId": "O-102",
  "shippingAddress": null
}
~~~

hoặc:

~~~json
{
  "orderId": "O-101",
  "shippingAddress": {
    "city": "Đà Nẵng"
  }
}
~~~

Tuy nhiên chỉ dùng `shippingCity=null` thì không thể phân biệt “có Address nhưng chưa ghi city” với “chưa có Address”. DTO tùy chọn theo **entity Address** thường diễn đạt tốt hơn nếu client cần sự phân biệt ấy.

### 12.2. Đừng mở transaction chỉ để gọi một query rồi giữ Result ra ngoài

Neo4j Driver `Result` xử lý dữ liệu theo cursor/stream; cần tiêu thụ/mapping đúng **trong thời gian session/transaction còn sống**. Không trả raw Result ra controller rồi đóng `Session` ở repository, vì lúc đó lazy result chưa chắc được lấy hết. Nếu tập bản ghi lớn, dùng streaming có giới hạn và lifecycle rõ, hoặc phân trang thay vì `list()` tất cả.

## 13. Kiểm tra quan hệ không có mà không vô tình thêm quan hệ

Một yêu cầu nghiệp vụ:

> Tạo quan hệ `PLACED` giữa Customer và Order khi cả hai node hợp lệ, nhưng đừng tạo Customer hay Order mới chỉ vì quan hệ chưa có.

Đầu tiên **MATCH hai node gốc**:

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId, customerId: $customerId
})
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
MERGE (c)-[r:PLACED]->(o)
RETURN c.customerId AS customerId,
       o.orderId AS orderId,
       type(r) AS relationshipType;
~~~

Nếu Customer hoặc Order không tồn tại, `MATCH` không cho hàng đi tiếp, nên `MERGE` không được thực thi cho cặp ấy. Đây có thể là lựa chọn hợp lý khi một use case yêu cầu **không tạo node ngầm**.

**Không** viết:

~~~cypher
OPTIONAL MATCH (c:Customer {
  tenantId: $tenantId, customerId: $customerId
})
OPTIONAL MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
MERGE (c)-[:PLACED]->(o);
~~~

Nếu `c` hoặc `o` là null, `MERGE` không thể tạo quan hệ giữa hai endpoint null như một “liên kết tùy chọn”; câu query có thể lỗi. **Optional chỉ thuộc logic đọc/matching**, không có nghĩa `CREATE`/`MERGE` chấp nhận endpoint null.

### 13.1. MERGE khác MATCH và OPTIONAL MATCH

| Cypher | Khi không tìm thấy pattern | Có thay đổi dữ liệu? |
| --- | --- | --- |
| `MATCH` | Loại hàng đó | Không |
| `OPTIONAL MATCH` | Giữ hàng, thêm null cho phần chưa khớp | Không |
| `MERGE` | Match pattern hiện có hoặc cố tạo pattern mới theo semantics của MERGE | **Có thể** |

`MERGE` không phải một phép `OPTIONAL MATCH` nâng cao. Nếu dùng `MERGE` với business key không được unique constraint bảo vệ, requests đồng thời có thể tạo dữ liệu không mong muốn. Với source-of-truth về Order, việc tạo node/quan hệ phải tuân thủ event/operation ID và transaction authority của domain.

### 13.2. Xóa quan hệ không đồng nghĩa xóa node

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})-[r:SHIPS_TO]->(a:Address)
DELETE r;
~~~

Lệnh xóa **relationship `SHIPS_TO`** chứ không tự xóa Order hay Address. Sau đó:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[:SHIPS_TO]->(a:Address)
RETURN o.orderId, a.city;
~~~

Vẫn có Order với `a.city = null`. Nếu ứng dụng dùng `DETACH DELETE o`, hậu quả sẽ là xóa node và những relationships của nó; đây là **thao tác hoàn toàn khác**, cần authorization, retention và consistency rules riêng.

## 14. Schema constraints: phân biệt tính tùy chọn hợp lệ và dữ liệu sai

Neo4j là property graph linh hoạt, nhưng không nên để các identity fields quan trọng hoàn toàn tùy chọn. Với ví dụ multi-tenant, có thể dùng **composite uniqueness constraints** trên Customer và Order:

~~~cypher
CREATE CONSTRAINT customer_tenant_identity IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;

CREATE CONSTRAINT order_tenant_identity IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
~~~

Các constraint này bảo vệ **tính duy nhất của cặp property khi có các giá trị thích hợp**, nhưng **không tự bắt buộc mọi node Customer/Order luôn có đủ các property** ở mọi edition/constraint type. Nếu cần vừa uniqueness vừa property existence, nghiên cứu **node key constraints** hoặc các property existence constraints phù hợp với **edition/version**; một số constraint tiên tiến chỉ có ở Neo4j Enterprise.

### 14.1. Không đánh đồng unique với existence

Giả sử có một node `(:Customer {name:'NoId'})` chưa có `customerId`. Một uniqueness constraint đơn thuần không nhất thiết chặn được bản ghi thiếu ID. Nếu adapter Java không kiểm tra định danh bắt buộc, có thể tạo dữ liệu khó đọc lại bằng business key.

Nếu business rule quy định “Customer phải có tenantId và customerId”, cần thực thi nó ở **write validation + schema constraints hỗ trợ**. Với những property thực sự tùy chọn như `phone`, `avatarUrl` hay tracking code, hãy chấp nhận vắng mặt và định nghĩa hiển thị phù hợp.

### 14.2. Không có relationship-existence constraint tổng quát thay mọi business rule

Một uniqueness constraint trên node không có nghĩa:

- Mỗi Customer nhất thiết có Order.
- Mỗi Order nhất thiết có đúng một `SHIPS_TO`.
- Không ai được tạo `PLACED` trỏ sang tenant khác.
- Một Customer không thể có nhiều `PLACED` edges tới cùng Order trong mọi trường hợp.

Graph relationship cardinality và cross-node invariants thường đòi hỏi **write transactions, authorization, kiến trúc command/event và tests**, không thể mặc định suy ra từ một index/constraint đơn lẻ.

## 15. Hiệu năng của OPTIONAL MATCH: index, số hàng và query plan

`OPTIONAL MATCH` làm rõ semantics nhưng không tự rẻ về chi phí. Nếu truy vấn bắt đầu bằng `MATCH (c:Customer)` trên toàn database rồi mở rộng nhiều mối quan hệ, số hàng trung gian có thể tăng rất nhanh. Hãy **xác định node gốc bằng khóa/index**, chọn cạnh đúng chiều, chỉ mở các quan hệ cần thiết và giới hạn số phần tử khi trả API.

### 15.1. Tìm anchor bằng business key

Tốt:

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
WHERE o.tenantId = c.tenantId
RETURN c.customerId, count(o) AS totalOrders;
~~~

Khi có composite index/unique constraint hỗ trợ `(tenantId,customerId)`, Neo4j có thể xác định **một Customer cụ thể**, sau đó traverse những cạnh `PLACED` liên quan. Không cần quét mọi Customer rồi lọc ở Java.

Không phù hợp cho API tìm một khách:

~~~cypher
MATCH (c:Customer)
OPTIONAL MATCH (c)-[r]->(other)
WITH c, r, other
WHERE c.customerId = $customerId
RETURN c, r, other;
~~~

Việc expand tất cả loại relationship trước khi lọc theo ID có thể tăng lượng dữ liệu xử lý. Cypher optimizer có thể sắp xếp một số predicate, nhưng không được giả định nó luôn sửa được mọi query shape tệ. Thực tế cần xem plan.

### 15.2. Dùng EXPLAIN và PROFILE

~~~cypher
EXPLAIN
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
RETURN c.customerId, o.orderId;
~~~

`EXPLAIN` cho plan mà không thực thi nội dung đọc/ghi của câu query tương ứng; `PROFILE` thực thi câu query và hiển thị số hàng/DB hits theo operator. Với **câu query ghi**, cần thận trọng khi dùng `PROFILE` vì truy vấn có thể thật sự sửa dữ liệu; ví dụ phía trên là read-only.

Quan sát:

- Plan có dùng `NodeIndexSeek` hoặc operator tương đương để tìm Customer theo identity hay không.
- Có mở rộng đúng `PLACED` thay vì tất cả relationship types.
- Số hàng **Rows** trước và sau mỗi `OPTIONAL MATCH`; dấu hiệu bùng nổ khi mở nhiều liên kết một-nhiều.
- DB hits, memory, sort/aggregation, độ sâu traversal và query latency.
- Chi phí `DISTINCT`, `collect`, `ORDER BY` và những tập nhiều quan hệ.

### 15.3. Tránh ép full graph vào một API response

Một khách có 100.000 Order, mỗi Order có 5 Addresses/Events; ngay cả khi query đúng, tải toàn bộ có thể gây:

~~~text
1 Customer
 x 100000 Orders
 x 5 optional child records
 = 500000 intermediate rows (trước khi aggregate)
~~~

Một `collect(DISTINCT ...)` cuối query có thể phải giữ khối lượng lớn trong bộ nhớ. Với các use case thực tế, nên:

1. Có endpoint/DTO riêng cho Customer summary.
2. Phân trang Order theo `createdAt/orderId` hoặc cursor ổn định; chọn index/ordering hỗ trợ.
3. Chỉ expand relationship mà UI thực sự cần, không trả toàn bộ graph.
4. Dùng `EXISTS { ... }` cho câu hỏi yes/no thay vì expand mọi path rồi đếm.
5. Với tập lớn, xem xét subquery hoặc read model/aggregation theo khả năng phục hồi, thay vì một Cypher trả tất cả vào Java.

### 15.4. OPTIONAL MATCH và biến chưa ràng buộc

~~~cypher
MATCH (c:Customer {tenantId: $tenantId})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
MATCH (o)-[:SHIPS_TO]->(a:Address)
RETURN c.customerId, o.orderId, a.city;
~~~

`MATCH` cuối là bắt buộc, nên dù trước đó `o=null` thì hàng của Bob lại bị loại. Không dùng cách này nếu mục tiêu là “trả mọi Customer, kèm Order và Address nếu có”. Một phép match thêm có thể đổi semantics toàn bộ pipeline. Phải xem toàn query, không chỉ dòng có `OPTIONAL MATCH`.

## 16. Tenant isolation, graph integrity và nguồn dữ liệu có thẩm quyền

Trong một hệ multi-tenant, chỉ filter Customer theo `tenantId` là chưa đủ nếu một lỗi dữ liệu cho phép nó nối sang Order của tenant khác. Truy vấn đọc phải có điều kiện **scope của cả node đầu và node đích**:

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
WHERE o.tenantId = $tenantId
RETURN c.customerId AS customerId,
       collect(o{.orderId, .status}) AS orders;
~~~

`$tenantId` phải xuất phát từ ngữ cảnh authorization đã được kiểm tra. Một client tự gửi `tenantId` trong query parameter không tự tạo quyền đọc tenant đó.

### 16.1. Không dùng OPTIONAL MATCH để che vi phạm liên kết bắt buộc

Giả sử nghiệp vụ quy định:

> Mỗi Order đã `PAID` phải có đúng một Customer thuộc cùng tenant.

Nếu:

~~~cypher
MATCH (o:Order {status: 'PAID'})
OPTIONAL MATCH (c:Customer)-[:PLACED]->(o)
RETURN o.orderId, c.customerId;
~~~

đầu ra có `c.customerId=null`, đó có thể là **data-integrity incident**, không phải “người dùng chưa khai báo Customer”. Adapter đọc cần biết field nào **được phép tùy chọn** và field nào **bắt buộc theo invariant**, từ đó phát cảnh báo hoặc trả lỗi phù hợp. Một câu query giữ được hàng không tự bảo đảm dữ liệu hợp lệ.

### 16.2. Đọc projection Neo4j có thể trễ so với dữ liệu nguồn

Trong module này, MongoDB có thể là nơi giữ Order gốc, Redis làm cache, Cassandra giữ lịch sử và Neo4j giữ graph Customer–Order. Khi MongoDB xác nhận đơn mới, cập nhật Neo4j có thể diễn ra **bất đồng bộ** qua event/outbox:

~~~text
MongoDB Order committed
          |
          v
     Event / outbox
          |
          +--> Redis cache
          +--> Cassandra read model
          +--> Neo4j Customer-[:PLACED]->Order
                           |
                           v
                    Projection lag
~~~

Nếu một truy vấn Neo4j không tìm thấy Order hoặc relationship ngay sau khi MongoDB commit, chưa chắc Order gốc không tồn tại. Khi API yêu cầu xác nhận trạng thái đơn có độ tin cậy cao, hãy truy vấn **nguồn có thẩm quyền** hoặc trả freshness/lag theo contract; không biến graph projection lag thành HTTP 404 “đơn hàng không tồn tại” nếu đó không phải nguồn quyết định.

### 16.3. Quan hệ tùy chọn không tạo transaction phân tán

Ví dụ application service:

~~~java
// PSEUDOCODE: bốn lời gọi không tự thuộc một transaction.
mongoOrders.create(order);
redisCache.put(orderView);
cassandraHistory.append(orderCreatedEvent);
neo4jGraph.linkCustomerToOrder(customerId, orderId);
~~~

Giả sử MongoDB và Redis thành công nhưng Neo4j timeout: Neo4j có thể đã thực thi `MERGE` rồi mất phản hồi. Nếu retry toàn bộ method, Order có nguy cơ được tạo/đánh dấu lại và những side effects khác bị lặp. Phải có **operation ID, idempotent consumers, unique business keys và reconciliation** theo phạm vi của mỗi kho; `OPTIONAL MATCH` chỉ là kỹ thuật đọc, không phải giao thức bền dữ liệu xuyên kho.

### 16.4. Không phân biệt “không truy cập được” và “không tồn tại” bằng truy vấn thiếu scope

Một truy vấn:

~~~cypher
MATCH (o:Order {orderId: $orderId})
RETURN o.tenantId;
~~~

có thể làm lộ tenant khác nếu ID không globally unique hoặc người dùng không có quyền. Trong API đa tenant, query theo scope:

~~~cypher
MATCH (o:Order {
  tenantId: $authorizedTenantId,
  orderId: $orderId
})
RETURN o.orderId;
~~~

Và lựa chọn phản hồi NotFound/Forbidden phù hợp chính sách tránh lộ sự tồn tại. Việc không có record trong scope người dùng có quyền xem **không** chứng minh không có node tương ứng ở tenant khác — và cũng không nên cố khám phá tenant khác chỉ để cho client biết.

## 17. Transaction Java, retry và kết quả đọc chưa chắc chắn

Java Neo4j Driver hỗ trợ **managed transactions** như `session.executeRead(...)` và `session.executeWrite(...)`. Driver có thể **retry callback** khi gặp lỗi tạm thời được phân loại là retryable. Vì vậy callback nên:

- Làm việc với database trong phạm vi transaction.
- Không gọi email/payment bên ngoài như một side effect khó lặp.
- Không dựa vào state mutable toàn cục bị sửa mỗi lần callback được chạy lại.
- Tiêu thụ/mapping `Result` trước khi rời callback.
- Có transaction timeout/retry deadline được cấu hình theo workload.

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;
import java.util.Optional;

Optional<String> findCustomerName(
        Driver driver, String tenantId, String customerId) {

    try (Session session =
             driver.session(SessionConfig.forDatabase("neo4j"))) {
        return session.executeRead(tx -> {
            var rows = tx.run("""
                MATCH (c:Customer {
                  tenantId: $tenantId, customerId: $customerId
                })
                RETURN c.name AS name
                """, Map.of("tenantId", tenantId,
                           "customerId", customerId));

            if (!rows.hasNext()) return Optional.<String>empty();
            var name = rows.single().get("name");
            if (name.isNull()) {
                throw new IllegalStateException(
                    "Customer exists but name is missing");
            }
            return Optional.of(name.asString());
        });
    }
}
~~~

Nếu Customer không tồn tại, trả Optional.empty. Nếu Customer có nhưng thiếu `name` (đã xác định là required), **báo lỗi data-integrity**. Nếu Neo4j connection/query lỗi, exception được truyền ra để tầng ứng dụng phân loại; không biến thành Optional.empty.

### 17.1. Neo4j read query không thành công khác với MATCH trả 0 record

| Tình huống | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| `MATCH` Customer không tìm thấy | Result không có record | NotFound trong scope đọc được |
| Customer có, optional edge thiếu | Record có; `Value.isNull()==true` | Dữ liệu tùy chọn hợp lệ, theo DTO |
| Customer có, property bắt buộc thiếu | Record có, field null | Data integrity/schema error |
| Query sai Cypher, label/property typing sai | Driver/Neo4j exception | Sửa query/mapper, không retry vô hạn |
| Neo4j không sẵn sàng/timeout | Transient/connection/timeout error | Retry có giới hạn nếu hợp lệ; không trả 404 |
| Transaction bị retry | Callback có thể chạy nhiều lần | Tránh side effect ngoài DB và phụ thuộc state mutable |
| Projection chưa nhận event | Record/link có thể chưa được tạo | Xác định freshness và nguồn quyết định |

Neo4j Graph/Driver error codes và các lớp exception tùy version, nên ứng dụng cần phân loại **theo mã/lớp lỗi có cấu trúc**, không dựa trên một đoạn message tiếng Anh của server để quyết định 404.

### 17.2. Nếu kết quả của MERGE chưa chắc chắn, làm gì?

Khi `MERGE` được gửi từ Java và server đã ghi nhưng response bị mất, callback/transaction có thể gặp lỗi hoặc retry. Dùng **constraint cho business identity, query pattern tường minh và operation ID** để tránh tạo dữ liệu hoặc side effects lặp:

~~~text
Neo4j write committed
   |
   +-- ACK mất -> Java thấy timeout
   |
   +-- retry phải kiểm tra node/relationship
       theo business key/operation ID, không tự
       tạo UUID mới hay phát lại email vô điều kiện
~~~

`MERGE` có thể giúp tránh tạo duplicate relationship theo pattern đã match trong trường hợp phù hợp, nhưng **không phải bảo đảm idempotency xuyên MongoDB, Redis và các side effects**. Cần thiết kế transaction boundary và unique constraints đúng.

### 17.3. Khi query có thể trả nhiều hàng, đừng dùng single tùy tiện

`Result.single()` thích hợp khi truy vấn **được thiết kế để chỉ có đúng một record**. Với query `MATCH Customer OPTIONAL MATCH Order`, Customer có thể có N Orders. Nếu gọi `single()` trong trường hợp N lớn hơn 1, driver có thể ném lỗi; nếu gọi `next()` rồi bỏ phần còn lại, API mất dữ liệu.

Chọn một trong các cách:

- Trả `Result.list()` khi kết quả **đã được giới hạn nhỏ** và mapping trong transaction.
- Duyệt Result/stream có lifecycle rõ với tập lớn có giới hạn.
- `collect(...)` khi muốn một danh sách nhỏ với một record/Customer.
- Phân trang/đọc theo keyset khi số Order lớn.

Đừng `LIMIT 1` chỉ để làm `single()` hết lỗi nếu nghiệp vụ yêu cầu phát hiện duplicate relationship hoặc trả đủ items.

## 18. Kiểm thử dữ liệu thiếu và quan hệ tùy chọn

Kiểm thử ở tầng Java chỉ dùng mock `Result` có thể kiểm tra mapping, nhưng **không chứng minh** cách Neo4j thực thi `OPTIONAL MATCH`, `WHERE`/`WITH`, `EXISTS` và aggregation. Nên có **integration tests với Neo4j server thật**, trong database cô lập, với các fixtures có cả quan hệ, không quan hệ và dữ liệu bất thường.

### 18.1. Ma trận test theo hợp đồng

| Ca kiểm thử | Dữ liệu | Kết quả cần xác nhận |
| --- | --- | --- |
| Customer gốc không tồn tại | `missing-999` | `MATCH` gốc trả **0 record**; API xử lý NotFound |
| Customer tồn tại, không có Order | Bob | `OPTIONAL MATCH` trả **1 record**, `o=null`; DTO `orders=[]` |
| Customer có hai Order | Alice | Hai record nếu không aggregate; list đúng 2 khi `collect` |
| Một Order không có Address | O-102 | Order vẫn xuất hiện, `a=null` khi optional theo từng chặng |
| Full optional pattern dài | Alice có Order có/không Address | Query dài chỉ trả những path khớp đủ; kiểm tra không nhầm với nhiều optional tách riêng |
| Property Order thiếu | O-102 thiếu trackingCode | `o` có nhưng `o.trackingCode=null`, không bị coi là không có Order |
| Relationship property thiếu | `PLACED` của O-102 không có channel | `r` có, `r.channel=null` |
| Query `WHERE` gắn optional | Bob không có Order PAID | Bob vẫn có record null |
| Query `WITH ... WHERE` | Bob và các Customer thiếu Order PAID | Row có `o=null` bị lọc |
| Kiểm tra `IS NULL` | O-102/O-103 | Lấy đúng property thiếu, không dùng `= null` |
| `EXISTS` có quan hệ | Alice/Chi | hasPaidOrder true |
| `NOT EXISTS` không quan hệ | Bob | Chỉ Bob nếu không có Order của tenant |
| `NOT EXISTS(PAID)` so với `EXISTS(NOT PAID)` | Alice có cả PAID và NEW | Hai kết quả khác nhau đúng logic |
| `count(*)` so với `count(o)` | Bob | 1 so với 0 |
| Hai optional mở hai tập | 2 Order × 3 Contact | Phát hiện 6 intermediate rows, tránh double count |
| Relationship liên tenant | Edge từ shop-a tới Order shop-b | Truy vấn tenant không rò dữ liệu |
| Trùng business key | Hai Customer cùng tenant/ID trong fixture hỏng | Constraint hoặc adapter phát hiện, không chọn ngẫu nhiên |
| Hai SHIPS_TO | Một Order có hai Address | Không im lặng lấy `LIMIT 1` nếu invariant quy định duy nhất |
| Neo4j connection timeout | Không truy vấn thành công | Không trả 404 hoặc danh sách rỗng giả |
| Projection lag | Order gốc có trong MongoDB nhưng Neo4j chưa đồng bộ | API phân biệt nguồn có thẩm quyền và read model |

### 18.2. Một integration test về Bob và missing Customer

Giả định fixture ở mục 1 đã được seed **đúng một lần** trong test database cô lập. Ví dụ với JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

class OptionalRelationshipIntegrationTest {
    private final Driver driver; // Test fixture inject Driver đã cấu hình.

    OptionalRelationshipIntegrationTest(Driver driver) {
        this.driver = driver;
    }

    @Test
    void existingCustomerWithoutOrderHasNullOptionalValue() {
        try (Session session =
                 driver.session(SessionConfig.forDatabase("neo4j"))) {
            var values = session.executeRead(tx ->
                tx.run("""
                    MATCH (c:Customer {
                      tenantId: $tenantId,
                      customerId: $customerId
                    })
                    OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
                    RETURN c.customerId AS customerId,
                           o AS orderNode
                    """, Map.of("tenantId", "shop-a",
                                 "customerId", "cust-2"))
                  .list()
            );

            assertEquals(1, values.size());
            assertEquals("cust-2",
                values.get(0).get("customerId").asString());
            assertTrue(values.get(0).get("orderNode").isNull());
        }
    }

    @Test
    void missingCustomerHasNoRecords() {
        try (Session session =
                 driver.session(SessionConfig.forDatabase("neo4j"))) {
            var values = session.executeRead(tx ->
                tx.run("""
                    MATCH (c:Customer {
                      tenantId: $tenantId,
                      customerId: $customerId
                    })
                    OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
                    RETURN c.customerId
                    """, Map.of("tenantId", "shop-a",
                                 "customerId", "missing-999"))
                  .list()
            );
            assertTrue(values.isEmpty());
        }
    }
}
~~~

Đây là **mẫu assertions**, không phải cấu hình JUnit/Testcontainers hoàn chỉnh. Một test framework thực tế sẽ tạo/đóng Driver theo test lifecycle, seed dữ liệu trong database riêng và không có constructor injection tự động nếu chưa đăng ký JUnit extension thích hợp. Nếu bạn dùng Spring Boot hoặc Testcontainers, cấu hình phần khởi tạo tùy dự án nhưng semantics kiểm thử giữ nguyên.

### 18.3. Kiểm thử tính duy nhất của quan hệ

Nếu một Order chỉ được phép có một Address:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[:SHIPS_TO]->(a:Address)
RETURN count(a) AS addressCount;
~~~

Kỳ vọng theo rule: `0` khi chưa có Address, `1` khi đã có. `addressCount > 1` báo vi phạm invariant. Nhưng nếu query bắt đầu từ `Order` gốc không tồn tại mà không có grouping key, aggregate có thể trả một hàng số đếm `0` trên tập hàng rỗng tùy dạng truy vấn. **Đếm 0 không tự chứng minh Order tồn tại.** Khi phải phân biệt, query cần giữ `o.orderId` làm grouping key hoặc kiểm tra `MATCH` gốc trước.

Ví dụ:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[:SHIPS_TO]->(a:Address)
RETURN o.orderId AS orderId,
       count(a) AS addressCount;
~~~

Nếu Order gốc vắng, không có nhóm `o` và query không trả record; nếu Order có nhưng chưa có Address, trả `addressCount=0`. Đây là cách phân biệt rõ NotFound với empty optional relationship.

### 18.4. Những trường hợp cần fault testing

Trong staging:

1. Tạo một query trả nhiều rows, dừng connection khi Java chưa consume hết `Result`; kiểm tra exception và resource cleanup.
2. Thử transient error khiến managed transaction callback có thể chạy lại; bảo đảm callback không gửi email hoặc ghi side effect bên ngoài.
3. Tạo projection lag có kiểm soát giữa MongoDB và Neo4j; xem API có nhầm missing relationship với missing Order nguồn hay không.
4. Tạo cross-tenant edge trong fixture bất thường và xác nhận query không trả node thuộc tenant khác.
5. Thử nhiều clients cùng `MERGE` cùng business key; quan sát constraint behavior, duplicate handling và kiểm tra graph sau cùng.

Không dùng fault tests để xóa/sửa dữ liệu production; chỉ chạy trên môi trường test được cách ly và có quyền phù hợp.

## 19. Bài tập thực hành: API Customer–Order–Address

Thiết kế một Java service dùng Neo4j để cung cấp các endpoint:

~~~text
GET /customers/{customerId}/orders
GET /orders/{orderId}/shipping
GET /customers?hasPaidOrder=false
POST /customers/{customerId}/orders/{orderId}/link
~~~

Mô hình:

~~~text
(Customer)-[:PLACED]->(Order)
(Order)-[:SHIPS_TO]->(Address)
(Customer)-[:HAS_CONTACT]->(Contact)
~~~

**Yêu cầu:**

1. Tạo fixture chứa **Alice có 2 Order**, **Bob không có Order**, **Chi có 1 Order**, O-101 có Address, O-102 không có Address. Thêm một Order thiếu `trackingCode` và một relationship `PLACED` thiếu `channel`.
2. Viết `MATCH` bắt buộc cho Customer, `OPTIONAL MATCH` cho `PLACED`. Ghi rõ số hàng với Alice, Bob và customer không tồn tại.
3. Viết truy vấn lấy mỗi Order kèm Address mà **không làm rơi Order thiếu Address**; so sánh một optional pattern dài với hai optional patterns.
4. Viết hai truy vấn lọc Order `PAID`: một đặt `WHERE` ngay sau `OPTIONAL MATCH`, một đặt sau `WITH`. Giải thích Customer nào biến mất.
5. Dùng `IS NULL` và `IS NOT NULL` để tìm Order thiếu tracking code. Giải thích vì sao `o.trackingCode = null` không đúng.
6. Trả API một DTO `CustomerOrders` với `orders=[]` cho Bob. Khác biệt với 404 khi Customer ID không có.
7. Viết `EXISTS { MATCH ... WHERE ... }` cho `hasPaidOrder` và `NOT EXISTS` cho những Customer chưa từng có Order; kiểm tra khác nhau giữa “không có Order PAID” và “có Order không PAID”.
8. Thử `count(*)`, `count(o)` và `collect(o.orderId)` cho Bob; giải thích `1, 0, []`.
9. Thêm ba `HAS_CONTACT` cho Alice và chạy hai `OPTIONAL MATCH` độc lập; xác định số hàng trung gian và sửa bằng `WITH`/`DISTINCT` hoặc subqueries.
10. Viết Java Driver adapter dùng `session.executeRead`, `Result.hasNext()`, `Record.get()` và `Value.isNull()`; giữ riêng NotFound, empty relations và missing properties.
11. Cố ý tạo hai Address cho một Order để chứng minh `Result.single()` không phải giải pháp duy nhất về cardinality. Đề xuất write invariant thực sự.
12. Thêm composite uniqueness constraints cho `tenantId/customerId`, `tenantId/orderId`; giải thích vì sao unique không đồng nghĩa mọi property bắt buộc hiện diện.
13. Tạo một cross-tenant relationship trong test; viết query có tenant scoping ở cả anchor và node đích; chứng minh không rò Order khác tenant.
14. Sử dụng `EXPLAIN` và `PROFILE` cho một query đọc; quan sát index seek, expand, intermediate rows và aggregate costs trước/sau tối ưu.
15. Mô phỏng MongoDB đã có Order nguồn nhưng Neo4j read model chưa nhận event; thiết kế phản hồi API/freshness không đánh đồng projection lag với Order NotFound.
16. Bổ sung unit tests và integration tests cho zero record, null-extended record, null property, duplicated relationships, transient errors và driver retry.

Một lời giải tốt không chỉ cho ra một danh sách đúng khi dữ liệu đầy đủ, mà còn **giữ đúng node gốc khi thiếu cạnh**, phân biệt **missing node/edge/property**, không làm sai số lượng vì nhân hàng, không rò tenant, và không che lỗi Neo4j thành “không tìm thấy”.

## 20. Nguyên tắc ghi nhớ và tài liệu tham khảo

**`MATCH`** yêu cầu pattern bắt buộc: không khớp thì hàng bị loại. **`OPTIONAL MATCH`** giữ hàng đầu vào và gắn `null` cho phần pattern tùy chọn không khớp. Một đoạn path trong một `OPTIONAL MATCH` thường phải khớp **toàn bộ mẫu**; nếu nhiều chặng đều tùy chọn độc lập, tách chúng ra để giữ phần đã khớp.

**`WHERE` gắn ngay với `OPTIONAL MATCH`** lọc các pattern được phép tìm, vẫn giữ hàng gốc khi không có match; **`WITH ... WHERE`** lọc hàng đã được tạo, có thể xóa hàng null. Trong logic ba giá trị, `null = null` không phải true; dùng `IS NULL`/`IS NOT NULL`, và dùng `EXISTS`/`NOT EXISTS` khi mục tiêu là kiểm tra sự tồn tại của một mẫu.

**`count(*)` đếm cả hàng null-extended, `count(o)` bỏ qua null**, `collect(null)` trở thành danh sách rỗng. Hai `OPTIONAL MATCH` độc lập trên các mối quan hệ một-nhiều có thể nhân hàng; cần cân nhắc `DISTINCT`, `WITH` và query plan.

Trong Java Neo4j Driver, **Result không có Record** khác với **Record có Value null**. Trả `Optional.empty()` khi đối tượng gốc thật sự không tìm thấy trong nguồn/scope cho phép, trả DTO với danh sách rỗng khi chỉ thiếu quan hệ, và báo lỗi khi database/mapper không hoạt động. Một projection Neo4j trễ so với MongoDB hay một transaction retry chưa chắc chắn không được biến thành NotFound.

### Tài liệu chính thức để đối chiếu theo phiên bản

- [Neo4j Cypher Manual — OPTIONAL MATCH](https://neo4j.com/docs/cypher-manual/current/clauses/optional-match/).
- [Neo4j Cypher Manual — WHERE và phạm vi predicate](https://neo4j.com/docs/cypher-manual/current/clauses/where/).
- [Neo4j Cypher Manual — Working with null](https://neo4j.com/docs/cypher-manual/current/values-and-types/working-with-null/).
- [Neo4j Cypher Manual — EXISTS subqueries](https://neo4j.com/docs/cypher-manual/current/subqueries/existential/).
- [Neo4j Cypher Manual — Aggregating functions](https://neo4j.com/docs/cypher-manual/current/functions/aggregating/).
- [Neo4j Cypher Manual — Constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/).
- [Neo4j Java Driver Manual — Managed transactions](https://neo4j.com/docs/java-manual/current/transactions/).
- [Neo4j Cypher Manual — Query tuning](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/query-tuning/).

**Kết luận:** Khi dữ liệu graph không đầy đủ, truy vấn đúng không phải truy vấn “không trả null”, mà là truy vấn trả **đúng ý nghĩa của sự hiện diện và vắng mặt**. Xác định đối tượng bắt buộc, đặt quan hệ tùy chọn và điều kiện lọc ở đúng chặng, rồi ánh xạ chính xác các trường hợp ấy sang kết quả Java và hợp đồng API.
