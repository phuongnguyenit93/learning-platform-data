# Phân biệt GetItem, Query và Scan

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **`GetItem` lấy đúng một item theo toàn bộ primary key**, **`Query` đọc một item collection theo partition key và khoảng sort key**, và **`Scan` duyệt dữ liệu bảng hoặc chỉ mục**.
- Giải thích partition key, sort key, bảng, GSI/LSI và cách một **access pattern** quyết định API đọc.
- Thiết kế `KeyConditionExpression`, `FilterExpression`, `ProjectionExpression`, `Limit`, `ExclusiveStartKey` và `ConsistentRead` mà không nhầm chúng thành công cụ tối ưu chi phí tương đương nhau.
- Đọc `Count`, `ScannedCount`, `ConsumedCapacity`, `LastEvaluatedKey` để phát hiện kết quả ít nhưng đọc quá nhiều.
- Dùng **AWS SDK for Java 2.x** để thực hiện ba loại read, phân trang có giới hạn và xử lý throttling, timeout, key không tồn tại.
- Nhận diện khi phải dùng `BatchGetItem`, `TransactGetItems`, GSI, bảng theo mẫu truy vấn hoặc một dịch vụ search/analytics khác.
- Kiểm thử correctness, phân trang, consistency, authorization tenant, hot key và chi phí trước khi triển khai.

## 1. Đặt vấn đề: cùng yêu cầu “tìm dữ liệu”, ba hành vi rất khác

Module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** tìm hiểu truy cập NoSQL trong Java, gồm MongoDB, Redis, Cassandra và Neo4j; chương **DynamoDB** mở rộng góc nhìn sang một kho key-value/document được quản lý, nơi thiết kế khóa và chỉ mục quyết định hiệu quả đọc.

Giả sử một dịch vụ đơn hàng có ba endpoint:

1. `GET /orders/o-117`: đọc chính xác đơn hàng `o-117` của tenant hiện tại.
2. `GET /orders?status=PAID&limit=20`: liệt kê 20 đơn PAID mới nhất của tenant.
3. Job quản trị định kỳ thống kê mọi item của một bảng để kiểm tra migration.

Mặc dù đều là “đọc dữ liệu”, đường thực thi phù hợp rất khác:

| Nhu cầu | Ưu tiên | Điều kiện cốt lõi |
| --- | --- | --- |
| Biết **đầy đủ primary key** của đúng một item | `GetItem` | Key gồm partition key, và sort key nếu bảng có |
| Biết partition key và muốn một **dãy item có thứ tự** | `Query` | Equality trên partition key; sort key condition nếu cần |
| Phải **duyệt một phần hoặc toàn bộ bảng/index** | `Scan` | Có kế hoạch tiêu thụ read capacity, phân trang, checkpoint |
| Biết nhiều primary keys độc lập | `BatchGetItem` | Không thay thế `Query`, có giới hạn và `UnprocessedKeys` |
| Tìm theo thuộc tính không nằm trong key/index | Thiết kế thêm GSI/read model/search | Không giả định `FilterExpression` là index |

> **Quy tắc chính:** bắt đầu bằng **“các khóa nào đã biết khi đọc?”**, không bắt đầu bằng “trả bao nhiêu bản ghi?”. Một `Scan` trả 5 item vẫn có thể đọc rất nhiều dữ liệu.

### 1.1. Ba hình dung trực quan

~~~mermaid
flowchart TB
    A[Client Java muốn đọc dữ liệu] --> B{Có đủ primary key?}
    B -->|Có, một item| G[GetItem: đọc đúng một item]
    B -->|Không| C{Có equality partition key của bảng hoặc index?}
    C -->|Có| Q[Query: range trong một item collection]
    C -->|Không| D{Có access pattern lặp lại?}
    D -->|Có| I[Thiết kế GSI hoặc bảng theo mẫu đọc]
    D -->|Không, tác vụ batch hữu hạn| S[Scan có giới hạn và checkpoint]
~~~

Sơ đồ là hướng chọn thiết kế, không phải một thuật toán tự chuyển `GetItem` thành `Query`. Nếu request có nhiều khóa chính xác, nhánh `BatchGetItem` cũng phải được cân nhắc.

### 1.2. DynamoDB không phải một bảng SQL có thể WHERE mọi field như nhau

Ở RDBMS, một truy vấn có thể có dạng:

~~~sql
SELECT *
FROM orders
WHERE tenant_id = 'shop-a'
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 20;
~~~

Để chạy tốt, database quan hệ cần index tương ứng. DynamoDB cũng cần **thiết kế đường truy cập**; khác biệt là `Query` yêu cầu equality trên partition key của **bảng hoặc index được chọn**. Không thể chuyển các predicate trên field thường vào `KeyConditionExpression` rồi kỳ vọng hệ tự dựng index.

## 2. Khóa của bảng và mô hình dữ liệu minh họa

### 2.1. Primary key có hai dạng

| Dạng bảng | Khóa | Dùng `GetItem` |
| --- | --- | --- |
| Simple primary key | `PK` (partition key) | Phải biết `PK` |
| Composite primary key | `PK` + `SK` (sort key) | Phải biết **cả `PK` lẫn `SK`** |

Với composite key, nhiều item có thể có cùng `PK`, nhưng mỗi cặp `(PK, SK)` là duy nhất:

~~~text
PK                 SK              status    createdAt
TENANT#shop-a      ORDER#o-117     PAID      2026-11-28T10:20:00Z
TENANT#shop-a      ORDER#o-118     NEW       2026-11-29T09:10:00Z
TENANT#shop-a      ORDER#o-119     PAID      2026-11-29T09:30:00Z
TENANT#shop-b      ORDER#o-117     NEW       2026-11-29T08:00:00Z
~~~

Trong ví dụ, bảng `Orders` có key attributes tên **`PK`** và **`SK`**, kiểu String. Dùng tên in hoa là convention thiết kế, không phải bắt buộc của DynamoDB.

### 2.2. Một khóa đầy đủ xác định một item

~~~json
{
  "PK": {"S": "TENANT#shop-a"},
  "SK": {"S": "ORDER#o-117"}
}
~~~

Cặp trên xác định đúng một item. `"ORDER#o-117"` một mình không đủ vì nó có thể tồn tại ở nhiều tenant. `PK="TENANT#shop-a"` một mình chưa đủ nếu bảng có sort key.

**Vắng item khác với lỗi kết nối.** `GetItem` không tìm thấy key có thể trả response thành công nhưng không có `Item`; network/permission/throttling sẽ có exception tương ứng.

### 2.3. Item collection và thứ tự sort key

Các item có cùng partition key tạo nên một **item collection**. `Query` trên `PK = TENANT#shop-a` đọc item collection đó, với thứ tự theo `SK` của table/index.

Trong ví dụ, `SK` chứa ID, nên:

~~~text
ORDER#o-117
ORDER#o-118
ORDER#o-119
~~~

được sắp theo **chuỗi ID**, **không phải tự động theo `createdAt`**. Muốn “20 đơn mới nhất” phải tạo khóa sort theo thời gian hoặc index khác, chứ không đổi thành `scanIndexForward(false)` rồi tưởng đó là thứ tự thời gian.

### 2.4. Kiểu sort key quyết định cách sắp xếp

`Query` sắp theo sort key:

- Sort key kiểu **Number**: thứ tự số.
- Sort key kiểu **String**: thứ tự byte UTF-8; phân biệt hoa/thường và các ký tự.
- Sort key kiểu **Binary**: thứ tự nhị phân theo semantics tương ứng.

Với timestamp trong String key, nên chuẩn hóa cùng timezone/độ chính xác/format, ví dụ `2026-11-29T09:30:00.000Z`, không trộn `2026-11-29T9:30Z` với `2026-11-29T09:30:00Z` khi muốn thứ tự từ điển trùng thứ tự thời gian.

### 2.5. Primary key không có nghĩa toàn bộ tenant là một physical partition

DynamoDB phân phối và có thể điều chỉnh cách đặt dữ liệu bên dưới. **Logical partition key** là ranh giới query/item collection ở API; nó không phải một cam kết cứng rằng mọi item của tenant mãi nằm trên một physical node.

Tuy vậy, một `PK` nóng với lượng read/write tập trung vẫn cần xem xét **hot key/throughput distribution**, adaptive capacity và cách chia workload. Không thiết kế `PK="ALL"` cho mọi entity chỉ để mọi query có một điều kiện PK.

## 3. `GetItem`: một item, một primary key đầy đủ

### 3.1. API contract

Với bảng `Orders(PK, SK)`, request:

~~~json
{
  "TableName": "Orders",
  "Key": {
    "PK": {"S": "TENANT#shop-a"},
    "SK": {"S": "ORDER#o-117"}
  },
  "ConsistentRead": true,
  "ReturnConsumedCapacity": "TOTAL"
}
~~~

`GetItem` không có `KeyConditionExpression`, `FilterExpression`, `ScanIndexForward` hoặc phân trang. Nó đọc **một item theo key**.

### 3.2. Khi nào dùng?

- Lấy hồ sơ phiên bản hiện tại theo ID đã biết.
- Kiểm tra một item idempotency receipt theo primary key.
- Lấy một cache/config record đã biết namespace và ID.
- Trả chi tiết order theo tenant và order ID.
- Đọc một item mới ghi khi cần strong consistency trên bảng, theo contract.

Ví dụ:

~~~text
API caller -> tenant đã xác thực shop-a, orderId o-117
Adapter -> PK=TENANT#shop-a, SK=ORDER#o-117
DynamoDB GetItem -> item hoặc không có Item
Mapper -> DTO hoặc NotFound
~~~

### 3.3. Trường hợp không dùng `GetItem`

| Bạn biết | Mong muốn | Vì sao không phải GetItem |
| --- | --- | --- |
| Chỉ `PK` của bảng có `SK` | Tất cả order tenant | Thiếu sort key đầy đủ |
| `status=PAID` | Tất cả order PAID | Không biết primary key cụ thể |
| 20 order IDs khác nhau | Tải đồng loạt | Xét `BatchGetItem` hoặc bounded parallel GetItem |
| `createdAt` trong một khoảng | Liệt kê theo thời gian | Cần Query với key schema phù hợp |
| `orderId` nhưng không biết tenant | Tìm trên toàn bảng | Cần unique access path khác; không scan production |

**Không thể dùng `GetItem` trên GSI**. `GetItem` lấy item từ **bảng bằng primary key của bảng**. Để tìm theo key của GSI, dùng `Query` với `IndexName`.

### 3.4. `ProjectionExpression` giới hạn payload, không phải RCU theo field

~~~json
{
  "ProjectionExpression": "#st, #v",
  "ExpressionAttributeNames": {
    "#st": "status",
    "#v": "version"
  }
}
~~~

Projection giúp giảm dữ liệu trả về, chi phí chuyển đổi và mạng. Với `GetItem` trên bảng, **read capacity được tính theo kích thước item đọc**, không giảm tỷ lệ với số thuộc tính được trả về. Đừng nghĩ lấy hai field trong item 400 KB chỉ bị tính phí 10 byte.

### 3.5. `ConsistentRead` của `GetItem`

Mặc định là **eventually consistent**. Đặt `ConsistentRead=true` để yêu cầu **strongly consistent read trên bảng** theo semantics DynamoDB.

Giá thành read capacity của strong read thường cao hơn eventual read cho cùng dữ liệu. Strong read không đồng nghĩa khóa item sau khi đọc hoặc ngăn writer khác sửa ngay sau đó; để cập nhật có điều kiện cần `ConditionExpression` trong write hay transaction phù hợp.

## 4. `Query`: theo partition key, tùy chọn khoảng sort key

### 4.1. Điều kiện bắt buộc

`Query` yêu cầu **equality với giá trị partition key** của bảng hoặc index:

~~~text
#PK = :pk
~~~

Nếu bảng có sort key, có thể thêm một điều kiện:

~~~text
#PK = :pk AND begins_with(#SK, :prefix)
#PK = :pk AND #SK BETWEEN :from AND :to
#PK = :pk AND #SK >= :min
~~~

Các toán tử được hỗ trợ đối với sort key gồm equality, so sánh `=`, `<`, `<=`, `>`, `>=`, `BETWEEN` và `begins_with` theo kiểu dữ liệu phù hợp. `begins_with` không áp dụng cho Number sort key.

### 4.2. Query lấy mọi order trong một tenant

~~~json
{
  "TableName": "Orders",
  "KeyConditionExpression": "#pk = :pk AND begins_with(#sk, :orderPrefix)",
  "ExpressionAttributeNames": {
    "#pk": "PK",
    "#sk": "SK"
  },
  "ExpressionAttributeValues": {
    ":pk": {"S": "TENANT#shop-a"},
    ":orderPrefix": {"S": "ORDER#"}
  },
  "Limit": 25
}
~~~

Đây là đường đọc có giới hạn vào item collection của tenant. **Nó không chắc trả 25 items**, do dữ liệu có thể ít hơn, giới hạn kích thước page và filter nếu có.

Nếu `SK` chỉ chứa `ORDER#<id>`, kết quả được sắp theo ID, không theo thời gian tạo. Muốn thời gian mới nhất, cần thiết kế sort key khác hoặc GSI riêng.

### 4.3. Query range trên sort key

Một bảng đọc telemetry khác:

~~~text
Table: ReadingsByDeviceDay
PK = TENANT#factory-a#DEVICE#pump-07#DAY#2026-11-29
SK = TS#2026-11-29T08:30:00.000Z#EVENT#e-117
SK = TS#2026-11-29T08:31:00.000Z#EVENT#e-118
~~~

Truy vấn:

~~~text
#PK = :deviceDay AND #SK BETWEEN :start AND :end
~~~

Với prefix timestamp định dạng đồng nhất, `BETWEEN` giúp tìm một dãy item theo thời gian **bên trong một logical partition**. Chú ý `BETWEEN` có hai đầu inclusive; nếu nghiệp vụ cần `[from, to)` có thể dùng các toán tử range kết hợp khi CQL? Không: DynamoDB `KeyConditionExpression` chỉ hỗ trợ **một** condition trên sort key; không viết tùy ý `#SK >= :from AND #SK < :to` như SQL. Có thể thiết kế biên key và dùng `BETWEEN` phù hợp hoặc đọc một khoảng rộng hơn rồi loại trừ tại ứng dụng, với giới hạn rõ.

### 4.4. `ScanIndexForward=false` đảo thứ tự sort key

~~~json
{
  "ScanIndexForward": false
}
~~~

Tham số này lấy sort key **giảm dần**; dùng để lấy mới nhất **khi sort key biểu diễn thời gian đúng cách**.

`ScanIndexForward` không có nghĩa “sort theo field `createdAt` không nằm trong key”. Nó không áp dụng cho `Scan`.

### 4.5. `KeyConditionExpression` khác `FilterExpression`

`KeyConditionExpression` xác định tập item có thể được đọc qua **key của bảng/index**. `FilterExpression` chỉ loại các item **sau khi DynamoDB đã đọc các item thuộc phạm vi query**.

~~~text
KeyConditionExpression:
  #PK = :tenant
  AND begins_with(#SK, :order)

FilterExpression:
  #status = :paid
~~~

Giả sử tenant có 50.000 order, chỉ 200 order PAID. FilterExpression **không tạo index theo status**; query có thể phải đọc rất nhiều order trong item collection để tìm vài kết quả hợp lệ.

Một `Query` với filter không được đưa các thuộc tính partition/sort key vào FilterExpression như một cách thay KeyConditionExpression; điều kiện khóa phải ở phần key condition.

### 4.6. Query một bảng khác Query một GSI

`Query` có thể hướng tới:

- **Bảng gốc**: dùng partition/sort key của bảng.
- **Global Secondary Index (GSI)**: dùng partition/sort key của **GSI**, truyền `IndexName`.
- **Local Secondary Index (LSI)**: cùng partition key với bảng, sort key khác.

Nếu chọn GSI `OrdersByTenantStatusCreated`, thì equality bắt buộc là **partition key của GSI**, không phải tùy tiện dùng `PK` của bảng gốc.

### 4.7. Filter sau đọc không bảo vệ điều kiện phân quyền

Nếu `PK="GLOBAL"` và application làm:

~~~text
KeyCondition: PK = GLOBAL
Filter: tenantId = shop-a
~~~

thì request vẫn phải đi qua dữ liệu không thuộc tenant ở phía hệ thống. Đây là thiết kế truy cập tốn kém, và IAM/authorization phải được đánh giá riêng. Dùng **tenant-scoped key/index** và thiết kế IAM phù hợp với ranh giới tenant.

Không chỉ dựa vào `FilterExpression` do client xây để ngăn đọc dữ liệu của tenant khác; mọi input key/index/cursor phải được gắn với tenant đã xác thực.

## 5. `Scan`: duyệt bảng hoặc chỉ mục, không cần partition key

### 5.1. Scan thực sự làm gì?

`Scan` đọc dữ liệu từ **bảng hoặc một secondary index** theo cách duyệt, không yêu cầu equality trên partition key. Nó có thể trả các item và/hoặc các thuộc tính theo filter/projection.

~~~json
{
  "TableName": "Orders",
  "FilterExpression": "#status = :paid",
  "ExpressionAttributeNames": {
    "#status": "status"
  },
  "ExpressionAttributeValues": {
    ":paid": {"S": "PAID"}
  },
  "Limit": 100
}
~~~

Điều quan trọng: `FilterExpression` được áp dụng **sau khi đọc**. Scan 100 item và trả 1 item không có nghĩa DynamoDB chỉ thực hiện chi phí của một item.

### 5.2. Khi nào Scan là lựa chọn có thể chấp nhận?

- Job quản trị hiếm khi chạy để **kiểm tra/migration** toàn bảng.
- Backfill read model/index mới có **checkpoint và throughput budget**.
- Kiểm toán kỹ thuật hoặc đối soát dữ liệu theo lô.
- Dữ liệu rất nhỏ/không thường xuyên khi chi phí đã được đánh giá.
- Một tác vụ analytics/batch được phép chạy chậm hoặc tách hẳn tài nguyên khỏi đường request online.

Scan **không phải tự động sai**, nhưng nó không phù hợp làm implementation mặc định cho API “20 đơn hàng mới nhất của tenant” trên bảng lớn.

### 5.3. Scan không có thứ tự toàn cục để phân trang kiểu trang số

`Scan` không cung cấp thứ tự business ổn định toàn bảng; kết quả không được bảo đảm sắp theo `createdAt`, `orderId` hay partition key. Nó không nhận `ScanIndexForward=false` để lấy những item mới nhất.

Vì thế:

~~~text
Scan + Limit 20 + sort Java sau response
~~~

chỉ sắp **20 item đã scan được**, không tìm top 20 của toàn bảng.

Nếu API hứa “20 đơn PAID mới nhất”, giải pháp là khóa/index có thứ tự theo thời gian và `Query` tương ứng.

### 5.4. `FilterExpression` của Scan có thể nhắc đến key fields

Khác với `Query`, filter của `Scan` có thể dùng cả partition/sort key attributes. Nhưng dùng filter `PK = :pk` trên Scan **không tự biến nó thành Query**. Muốn chọn một item collection, chuyển sang `Query`.

### 5.5. Parallel Scan

`Scan` hỗ trợ:

~~~text
Segment = 0 ... TotalSegments-1
TotalSegments = N
~~~

N worker đọc những phân đoạn dữ liệu logic khác nhau, mỗi worker có `LastEvaluatedKey` và tiến độ riêng. Điều này **tăng concurrency/tốc độ có thể đạt**, nhưng cũng có thể làm đọc capacity tăng đột ngột và gây throttling cho traffic khác.

Phải giới hạn `TotalSegments`, số worker in-flight, read budget và checkpoint; không bật “100 workers” chỉ vì parallel scan có API đó.

### 5.6. Scan strong read không phải snapshot

Trên bảng/LSI hỗ trợ, `ConsistentRead=true` có thể yêu cầu **strongly consistent read của từng item**. Nhưng **không có bảo đảm snapshot isolation cho cả một Scan**. Item có thể thay đổi trong lúc nhiều page/segment đang được đọc.

Nếu cần báo cáo chính xác tại một mốc thời gian, cần xem xét export/snapshot hoặc pipeline sự kiện/checkpoint phù hợp, không dùng Scan nhiều page rồi gọi nó là “snapshot ACID”.

## 6. Bảng so sánh đầy đủ ba API

| Tiêu chí | `GetItem` | `Query` | `Scan` |
| --- | --- | --- | --- |
| Điểm bắt đầu | **Toàn bộ primary key** | **Equality partition key** của bảng/index | Bảng/index, không cần key |
| Số item trả về | 0 hoặc 1 | 0..N, nhiều page | 0..N, nhiều page |
| Sort theo sort key | Không áp dụng | Có, asc/desc | Không có thứ tự toàn cục bảo đảm |
| Sort key range | Không | Có điều kiện được hỗ trợ | Không dùng như key range |
| FilterExpression | Không | Có, áp dụng sau key read | Có, áp dụng sau scan read |
| ProjectionExpression | Có | Có | Có |
| `Limit` | Không | Giới hạn số item **được đánh giá** trong page | Giới hạn số item **được đánh giá** trong page |
| Trang 1 MB/`LastEvaluatedKey` | Không | Có | Có |
| Truy vấn GSI | Không | Có | Có thể scan GSI |
| Strong read | Bảng | Bảng/LSI, **không GSI** | Bảng/LSI, **không GSI** |
| Dùng làm endpoint theo ID | Rất hợp | Thường thừa | Không hợp |
| Dùng liệt kê item collection | Không | Hợp nếu key thiết kế đúng | Thường quá đắt |
| Dùng job duyệt toàn bảng | Không | Chỉ khi biết mọi PK và tổ chức khác | Phù hợp khi kiểm soát tải |
| Nguy cơ tải rộng | Thường nhỏ cho một key | Một item collection vẫn có thể lớn/hot | Rất cao trên bảng/index lớn |

**Đừng đọc bảng trên như cam kết chi phí tuyệt đối**: một `GetItem` với item gần giới hạn kích thước, một `Query` trả nhiều MB qua nhiều page hoặc một `Scan` bảng cực nhỏ đều có profile chi phí khác nhau. Cần đo `ConsumedCapacity` và latency.

## 7. Bẫy quan trọng nhất: `Limit`, 1 MB và filter sau đọc

### 7.1. `Limit=20` không có nghĩa “trả đúng 20 item khớp”

Theo contract API, `Limit` là **số item DynamoDB đánh giá trong một page trước filter**, không phải số item đã qua filter.

Giả sử:

~~~text
Key condition chọn 100 order của tenant.
Filter status = PAID.
Limit = 20.

Page 1:
  đánh giá 20 order
  chỉ có 2 order PAID
  Count = 2
  ScannedCount = 20
  LastEvaluatedKey = có
~~~

API không thể trả “đây là toàn bộ 2 đơn PAID” chỉ vì page 1 có 2 item. Còn nhiều item chưa đánh giá.

### 7.2. Trần 1 MB áp dụng trước filter/projection

Mỗi response `Query`/`Scan` có giới hạn dữ liệu được xử lý theo page tối đa **khoảng 1 MB**, hoặc dừng trước khi đạt nếu `Limit` áp dụng.

Một page có thể:

~~~text
Đọc/đánh giá một lượng dữ liệu tới ngưỡng page.
Filter bỏ tất cả.
Items = []
Count = 0
ScannedCount > 0
LastEvaluatedKey vẫn có.
~~~

**Điều kiện kết thúc đúng là `LastEvaluatedKey` không còn**, không phải `Items.isEmpty()` hay `Count==0`.

### 7.3. `LastEvaluatedKey` không chứng minh trang tiếp theo có kết quả

`LastEvaluatedKey` là **vị trí tiếp tục**, không phải câu khẳng định “còn ít nhất một item thỏa filter”. Trang tiếp theo có thể cũng rỗng hoặc việc quét phạm vi đã đến cuối sau page boundary.

Để tiếp tục:

~~~text
Response.LastEvaluatedKey
        |
        v
NextRequest.ExclusiveStartKey
~~~

Lặp tới khi key tiếp tục rỗng/không có. Với API frontend, còn phải áp **giới hạn số page/capacity/deadline** và quyết định trả cursor thay vì quét tới vô hạn để cố gom đủ 20 kết quả.

### 7.4. `Count` và `ScannedCount`

| Trường | Ý nghĩa trên một response page |
| --- | --- |
| `Count` | Số item trả về **sau filter** |
| `ScannedCount` | Số item đã đánh giá **trước filter** |
| `ConsumedCapacity` | Read capacity được tính, nếu request yêu cầu trả về |
| `LastEvaluatedKey` | Vị trí cần dùng để đọc tiếp |

Tỷ lệ hữu ích:

\[
\text{filter yield} =
\frac{\text{Count}}{\max(1,\text{ScannedCount})}
\]

Ví dụ `Count=3`, `ScannedCount=500` là dấu hiệu read amplification cao. Đó không phải metric duy nhất: kích thước item, các page, GSI projection và latency cũng tác động chi phí.

### 7.5. `ProjectionExpression` không cứu được scan rộng

~~~text
Scan 50.000 items có size lớn
Projection chỉ trả "orderId"
~~~

Đối với bảng, projection giảm payload truyền về nhưng **không giảm lượng capacity tính theo kích thước item được đọc**. Với GSI, chỉ có các thuộc tính được project vào index; đọc index có profile kích thước/capacity riêng. Với LSI, yêu cầu thuộc tính không có trong projection index có thể khiến DynamoDB fetch từ bảng gốc, làm phát sinh thêm chi phí.

**Chiến lược tốt:** thiết kế key/index để ít item bị đọc ngay từ đầu, sau đó dùng projection để giảm bytes trả về.

## 8. Read consistency: lựa chọn nào hỗ trợ `ConsistentRead`?

### 8.1. Table, LSI và GSI khác nhau

| Nơi đọc | Eventually consistent | Strongly consistent |
| --- | --- | --- |
| Bảng gốc | Có | Có |
| Local Secondary Index (LSI) | Có | Có |
| Global Secondary Index (GSI) | Có | **Không** |
| DynamoDB Streams | Theo semantics streams | Không cung cấp strong read kiểu bảng |

`GetItem` chỉ đọc bảng. `Query` và `Scan` có thể đọc bảng/secondary index, nhưng **không đặt `ConsistentRead=true` khi query/scan GSI** vì API không hỗ trợ.

### 8.2. Khi nào yêu cầu strong?

- Read-after-write cần thấy giá trị mới của một item trên bảng ở cùng phạm vi consistency.
- Kiểm tra một version/receipt thuộc bảng trước khi quyết định bước tiếp theo.
- Nghiệp vụ không chấp nhận bản sao tạm trễ cho lần đọc cụ thể.

Tuy nhiên strong read **không giữ khóa tới lúc update**, nên hai request vẫn có thể đọc cùng version rồi cùng ghi nếu không dùng `ConditionExpression` trên `UpdateItem`/transaction.

### 8.3. GSI lag và những hệ quả

Giả sử:

~~~text
T0: Order o-117: status=NEW trong bảng
T1: UpdateItem status=PAID trên bảng thành công
T2: Query GSI status=PAID có thể chưa thấy order
T3: GSI bắt kịp, Query mới thấy order
~~~

GSI được cập nhật bất đồng bộ theo cơ chế của DynamoDB. Nếu API chỉ dùng GSI để phê duyệt giao dịch tài chính tức thời, có nguy cơ ra quyết định từ trạng thái trễ. Dùng **primary key + strong read/conditional write** khi cần xác nhận trạng thái authoritative.

### 8.4. Global tables và multi-Region

Trong hệ đa Region, consistency còn phụ thuộc **chế độ global tables** được triển khai (ví dụ eventual hoặc strong multi-Region theo hỗ trợ hiện tại), không thể suy từ một `ConsistentRead=true` đặt vào mọi request trong bất kỳ topology.

Hãy ghi rõ region, loại global table và cách replication của hệ thực tế. Tránh khẳng định “DynamoDB luôn eventual giữa mọi Region” hoặc “strong read trên một Region tự làm mọi chỉ mục/consumer đồng bộ”.

## 9. Thiết kế GSI/LSI để biến Scan thành Query

### 9.1. Access pattern cần hỗ trợ

Với Orders table:

~~~text
Base table:
  PK = TENANT#shop-a
  SK = ORDER#o-117
  status = PAID
  createdAt = 2026-11-28T10:20:00.000Z
~~~

Nếu muốn “20 đơn PAID mới nhất trong tenant”, query `PK=TENANT#shop-a` + filter `status=PAID` rồi sort trong Java **không phải** giải pháp index tốt.

Thiết kế GSI:

~~~text
GSI name: OrdersByTenantStatusCreated
GSI partition key: GSI1PK
GSI sort key: GSI1SK

GSI1PK = TENANT#shop-a#STATUS#PAID
GSI1SK = CREATED#2026-11-28T10:20:00.000Z#ORDER#o-117
~~~

Query:

~~~text
IndexName = OrdersByTenantStatusCreated
KeyConditionExpression = GSI1PK = :tenantStatus
ScanIndexForward = false
Limit = 20
~~~

Đây là cách biến truy vấn filter thường xuyên thành **Query theo key của GSI**, lấy dữ liệu theo thứ tự thời gian mà không phải quét toàn bộ item collection của tenant.

### 9.2. Một GSI thêm chi phí ghi và lưu trữ

Lợi ích:

- Query theo status/time có key rõ.
- Giới hạn top N bằng sort key.
- Ít item cần đọc nếu phân bố hợp lý.

Chi phí:

- Thuộc tính/index cần được cập nhật khi item gốc được ghi/sửa.
- Tiêu thụ capacity/lưu trữ cho index.
- GSI update có thể trễ so với bảng.
- Có thể gây hot GSI partition nếu một tenant/status nhận traffic rất lớn.
- Chỉ được trả những attributes được **project** vào GSI, không tự fetch mọi field không được project.

### 9.3. Khi status đổi

~~~text
Order o-117: NEW -> PAID
GSI1PK cũ: TENANT#shop-a#STATUS#NEW
GSI1PK mới: TENANT#shop-a#STATUS#PAID
~~~

Khi cập nhật thuộc tính key của GSI trên item gốc, DynamoDB duy trì index theo semantics GSI, nhưng **không hứa GSI phản ánh ngay lập tức mọi write đã được ACK trên bảng**.

Nên có `version`/business state tại item nguồn nếu client phải xác minh trạng thái cuối. Không dùng sự vắng mặt tạm thời trong GSI như bằng chứng rằng order không tồn tại.

### 9.4. LSI khác GSI

| Thuộc tính | LSI | GSI |
| --- | --- | --- |
| Partition key | Giống bảng | Có thể khác bảng |
| Sort key | Khác sort key của bảng | Có thể khác |
| Tạo khi nào | Thường phải khai báo khi tạo bảng | Có thể được thêm vào bảng hiện hữu theo quy trình |
| Strong consistency | Có thể | Không |
| Giới hạn item collection | Có giới hạn đặc biệt khi bảng dùng LSI | Không cùng giới hạn đó theo cách LSI |
| Đọc thuộc tính không projected | Có thể fetch bảng gốc, phát sinh chi phí | Không tự fetch, phải project hoặc đọc bảng bằng key |

Đây là so sánh ở mức thiết kế. Giá trị quota, điều kiện thêm index và cách quản lý capacity tùy dịch vụ/phiên bản; cần đối chiếu documentation tại lúc triển khai.

### 9.5. GSI không cứu một query chưa biết giá trị partition key

GSI với `GSI1PK=TENANT#shop-a#STATUS#PAID` giúp đọc **đúng tenant/status**. Nếu API cần “top 20 order PAID **toàn cầu**”, GSI trên tenant/status không tự đáp ứng.

Có thể cân nhắc bảng/aggregation chuyên dụng theo time bucket/shard cho dashboard toàn cầu, với trade-off write amplification và consistency rõ. Không đặt toàn bộ giao dịch toàn cầu vào một GSI partition key `STATUS#PAID` quá nóng mà không phân tích throughput.

## 10. Read capacity và mô hình chi phí

### 10.1. RCU là capacity, không phải số item được trả về

Đối với các thao tác đọc chuẩn, DynamoDB tính read capacity theo kích thước dữ liệu đọc, tính theo đơn vị 4 KB và consistency mode, có làm tròn theo quy tắc dịch vụ.

Mô hình tư duy thường dùng:

| Read trên item 4 KB hoặc nhỏ hơn | Capacity tham khảo |
| --- | --- |
| Strongly consistent read | 1 RCU |
| Eventually consistent read | 0,5 RCU |
| Transactional read | 2 RCU theo mô hình tương ứng |

Đây là minh họa cho kích thước đơn vị và read mode, **không phải bảng giá tiền AWS**. Billing/capacity on-demand, provisioned, global tables, index, transaction và item size có quy tắc chi tiết hơn; không tính tiền production bằng cách nhân mọi trường hợp đơn giản với 0,5.

### 10.2. Vì sao filter tỷ lệ thấp gây tốn capacity?

Ví dụ 10.000 items, mỗi item khoảng 2 KB, eventual read:

~~~text
Read nhiều items -> tính capacity theo dữ liệu đã đánh giá.
Filter giữ 50 items -> chỉ 50 items được trả.
~~~

Chi phí đọc không được giảm xuống bằng 50 item vì phần lớn items đã được xem xét trước filter. Với `Query`, tối ưu bằng key condition hoặc GSI; với `Scan`, tối ưu bằng kiến trúc tránh scan trong đường nóng.

### 10.3. `ConsumedCapacity` là công cụ đo

Thêm:

~~~json
{
  "ReturnConsumedCapacity": "TOTAL"
}
~~~

hoặc dùng `INDEXES` khi cần tách phần bảng/index tương ứng. Trên response, đối chiếu `ConsumedCapacity`, `Count`, `ScannedCount`, latency và tỷ lệ throttling. Đừng chỉ nhìn response size.

### 10.4. On-demand cũng không có nghĩa vô hạn

Ở on-demand mode, DynamoDB giúp quản lý capacity linh hoạt theo traffic, nhưng vẫn có các ràng buộc như service/account/table/index quotas, hot partition key, burst behavior và throttling. Scan toàn bảng hoặc một GSI key nóng vẫn có thể gây độ trễ/chi phí bất thường.

Ở provisioned mode, cần đặt capacity/autoscaling/metrics phù hợp. **Đổi billing mode không sửa một access pattern đọc quá nhiều item.**

### 10.5. Chi phí trên IndexName

`Query`/`Scan` với `IndexName` đọc index tương ứng; `ConsumedCapacity` theo index và khả năng fetch thêm dữ liệu khác tùy index. GSI chỉ chứa projected attributes; nếu cần chi tiết không projected, thường phải đọc bảng gốc theo primary key của các items trả về, làm thêm request/capacity.

Trước khi chọn `ProjectionType=ALL` cho mọi GSI, cân nhắc write amplification, dung lượng và nhu cầu field thực; trước khi chọn projection ít field, tính chi phí N+1 `GetItem`.

## 11. Java SDK 2.x: khởi tạo client và `GetItem`

### 11.1. Dependency và lifecycle

Ví dụ dùng **AWS SDK for Java 2.x** (`software.amazon.awssdk.services.dynamodb`). Dependency Maven:

~~~xml
<dependency>
    <groupId>software.amazon.awssdk</groupId>
    <artifactId>dynamodb</artifactId>
    <version>${aws.sdk.version}</version>
</dependency>
~~~

Trong dự án thật, quản lý BOM/version ở build file của dự án và khóa phiên bản được kiểm thử. `${aws.sdk.version}` là placeholder cấu hình Maven, không phải một version có thể dùng nguyên nếu chưa khai báo.

AWS SDK sử dụng credential/region provider chain theo cấu hình:

~~~java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

// Khởi tạo một lần trong lifecycle của ứng dụng.
DynamoDbClient dynamo = DynamoDbClient.create();

// Cuối lifecycle: đóng client để giải phóng tài nguyên.
dynamo.close();
~~~

Không tạo `DynamoDbClient` mới trong từng HTTP request. Không hardcode access key/secret key trong source. Với nhiều AWS accounts hoặc regional endpoints, cấu hình rõ region, credential source, timeout và IAM permission.

### 11.2. Utility chuyển String thành `AttributeValue`

~~~java
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;

static AttributeValue s(String text) {
    if (text == null || text.isBlank()) {
        throw new IllegalArgumentException("Key value is blank");
    }
    return AttributeValue.builder().s(text).build();
}
~~~

`AttributeValue.s(...)` dành cho String attribute; với Number phải dùng `.n("123")`, không trộn kiểu của khóa đã khai báo. Một key có đúng bytes nhưng sai DynamoDB attribute type **không phải cùng khóa** trong schema/API.

### 11.3. `GetItemRequest` đọc theo khóa của bảng

~~~java
import java.util.Map;
import java.util.Optional;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;

record OrderSummary(String status, long version) {}

final class DynamoOrderLookup {
    private final DynamoDbClient dynamo;
    private final String tableName;

    DynamoOrderLookup(DynamoDbClient dynamo, String tableName) {
        this.dynamo = dynamo;
        this.tableName = tableName;
    }

    Optional<OrderSummary> get(
            String trustedTenantId, String orderId) {
        String pk = "TENANT#" + trustedTenantId;
        String sk = "ORDER#" + orderId;

        GetItemRequest request = GetItemRequest.builder()
            .tableName(tableName)
            .key(Map.of(
                "PK", AttributeValue.builder().s(pk).build(),
                "SK", AttributeValue.builder().s(sk).build()))
            .consistentRead(true)
            .projectionExpression("#st, #v")
            .expressionAttributeNames(Map.of(
                "#st", "status",
                "#v", "version"))
            .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL)
            .build();

        GetItemResponse response = dynamo.getItem(request);
        Map<String, AttributeValue> item = response.item();
        if (item == null || item.isEmpty()) {
            return Optional.empty();
        }

        AttributeValue status = item.get("status");
        AttributeValue version = item.get("version");
        if (status == null || version == null
                || status.s() == null || version.n() == null) {
            throw new IllegalStateException("Order schema mismatch");
        }

        return Optional.of(new OrderSummary(
            status.s(), Long.parseLong(version.n())));
    }
}
~~~

`Optional.empty()` chỉ có nghĩa **không tìm thấy item theo key ở lần đọc thành công này**. Nếu DynamoDB timeout, throttling, bị từ chối quyền hoặc key sai kiểu, để exception đi qua adapter hoặc map có cấu trúc; không biến nó thành not found.

### 11.4. Phải bảo vệ tenant/key construction

`trustedTenantId` phải lấy từ **authentication/authorization context**, không tin `tenantId` do caller có thể chỉnh. Với key ghép chuỗi, dùng quy tắc escape/validation ổn định để `TENANT#a#b` không bị lẫn với các ID chứa ký tự phân cách.

IAM và resource authorization phải phù hợp: không đưa table name hoặc arbitrary primary key từ HTTP request vào một generic DynamoDB proxy có quyền đọc mọi tenant.

### 11.5. Strong read không biến endpoint thành transaction

Nếu tiếp theo là cập nhật:

~~~text
GetItem(version=7) strong
Java tính nextVersion=8
UpdateItem(version=8)
~~~

hai Java instances vẫn có thể cùng đọc version 7. Để tránh lost update, write phải có **condition expression** như `attribute_exists(PK) AND version = :expected` theo schema/key, chứ không chỉ chọn `ConsistentRead=true` ở bước đầu.

## 12. Java SDK 2.x: `Query` có sort key và phân trang

### 12.1. Một lần gọi Query không tự lấy toàn bộ dữ liệu

Lớp sau đọc một **page** các order của tenant; `PK` và `SK` của bảng giống mục 2. Đây là đường đọc theo ID-order, **không phải theo createdAt**, bởi `SK` vẫn là `ORDER#<id>`.

~~~java
import java.util.List;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;

record RawQueryPage(
        List<Map<String, AttributeValue>> items,
        Map<String, AttributeValue> lastEvaluatedKey,
        int count,
        int scannedCount,
        double consumedUnits) {}

final class DynamoOrderPages {
    private final DynamoDbClient dynamo;
    private final String tableName;

    DynamoOrderPages(DynamoDbClient dynamo, String tableName) {
        this.dynamo = dynamo;
        this.tableName = tableName;
    }

    RawQueryPage queryTenantOrders(
            String trustedTenantId,
            Map<String, AttributeValue> exclusiveStartKey) {

        QueryRequest.Builder builder = QueryRequest.builder()
            .tableName(tableName)
            .keyConditionExpression(
                "#pk = :tenant AND begins_with(#sk, :orderPrefix)")
            .expressionAttributeNames(Map.of(
                "#pk", "PK",
                "#sk", "SK"))
            .expressionAttributeValues(Map.of(
                ":tenant", AttributeValue.builder()
                        .s("TENANT#" + trustedTenantId).build(),
                ":orderPrefix", AttributeValue.builder()
                        .s("ORDER#").build()))
            .scanIndexForward(false)
            .limit(25)
            .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL);

        if (exclusiveStartKey != null
                && !exclusiveStartKey.isEmpty()) {
            builder.exclusiveStartKey(exclusiveStartKey);
        }

        QueryResponse response = dynamo.query(builder.build());
        double units = response.consumedCapacity() == null
                ? 0.0
                : response.consumedCapacity().capacityUnits();

        return new RawQueryPage(
            List.copyOf(response.items()),
            response.lastEvaluatedKey(),
            response.count(),
            response.scannedCount(),
            units);
    }
}
~~~

Đoạn code cố ý chỉ trả **một page**; caller quyết định có tiếp tục bằng `lastEvaluatedKey` không. Trong ứng dụng thật, **không** nhận `exclusiveStartKey` trực tiếp từ HTTP JSON tùy ý. Nó phải đến từ cursor đã được xác minh và gắn với `trustedTenantId`, tên index, điều kiện query, chiều sort và deadline/expiry.

`List.copyOf(...)` chỉ chứa items được trả trong page này; nếu muốn map DTO, làm sau khi kiểm tra `AttributeValue` có đúng type và schema mong đợi. `consumedUnits=0` trong ví dụ có thể nghĩa response không có thông tin capacity; đừng coi nó là đo được chi phí bằng 0 nếu production thật không bật ReturnConsumedCapacity.

### 12.2. Đọc tiếp khi page rỗng nhưng có cursor

Khi có filter:

~~~java
QueryResponse response = dynamo.query(request);

if (response.items().isEmpty()
        && response.lastEvaluatedKey() != null
        && !response.lastEvaluatedKey().isEmpty()) {
    // Đây có thể là một page toàn bộ item bị filter bỏ.
    // Không suy ra query đã hết dữ liệu.
}
~~~

Nếu API yêu cầu tối đa 20 item phù hợp, một cách làm là tiếp tục **một số page có cận** cho tới khi đạt 20 hoặc hết phạm vi; nếu chưa đạt vì đã chạm ngân sách page/capacity, trả cursor và semantics `hasMore` rõ.

Không để một request liên tục quét hàng nghìn page chỉ để tìm 20 item sau một filter có selectivity thấp. Hướng bền vững là **GSI có điều kiện key tương ứng**.

### 12.3. Query GSI theo status và thời gian

Với GSI từ mục 9:

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;

QueryRequest paidLatest = QueryRequest.builder()
    .tableName("Orders")
    .indexName("OrdersByTenantStatusCreated")
    .keyConditionExpression("#gpk = :v")
    .expressionAttributeNames(Map.of(
            "#gpk", "GSI1PK"))
    .expressionAttributeValues(Map.of(
            ":v", AttributeValue.builder()
                .s("TENANT#shop-a#STATUS#PAID").build()))
    .scanIndexForward(false)
    .limit(20)
    .build();
~~~

Ví dụ này không đặt `ConsistentRead=true` vì **GSI chỉ hỗ trợ eventual consistency**. `GSI1SK` đã được thiết kế chứa timestamp chuẩn hóa nên đảo thứ tự sort key tương ứng với đọc mới nhất. Cần xử lý cursor, projection và trường hợp GSI trễ sau write.

### 12.4. Query phải giữ equality trên partition key

Không được đưa:

~~~text
KeyConditionExpression: #status = :paid
~~~

khi `status` chỉ là **regular attribute** của bảng `Orders`. Nếu chưa có index với `status` hoặc composite tenant/status làm partition key, đó không phải `Query` hợp lệ.

Đừng biến lỗi `ValidationException` thành cơ hội tự động chạy `Scan` trong production: nó che vấn đề schema và có thể gây hóa đơn lớn.

### 12.5. Kết quả từ một GSI không thay nguồn có thẩm quyền

Giả sử user vừa thanh toán và cần xác nhận trạng thái đơn hàng:

~~~text
UpdateItem(table Orders, PK+SK) thành công.
Query(GSI status=PAID) chưa thấy o-117.
~~~

Không có nghĩa đơn hàng chưa được thanh toán. Hãy đọc item nguồn theo key bằng `GetItem` strong hoặc dựa trên kết quả write/condition theo contract, chứ không dựa vào list index eventual để xác nhận một hành động nhạy cảm.

## 13. Java SDK 2.x: Scan có hạn mức và checkpoint

### 13.1. Một page của Scan

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;
import software.amazon.awssdk.services.dynamodb.model.ScanRequest;
import software.amazon.awssdk.services.dynamodb.model.ScanResponse;

final class DynamoScanWorker {
    private final DynamoDbClient dynamo;
    private final String tableName;

    DynamoScanWorker(DynamoDbClient dynamo, String tableName) {
        this.dynamo = dynamo;
        this.tableName = tableName;
    }

    ScanResponse scanOnePage(
            Map<String, AttributeValue> checkpoint) {

        ScanRequest.Builder builder = ScanRequest.builder()
            .tableName(tableName)
            .projectionExpression("#pk, #sk, #st")
            .expressionAttributeNames(Map.of(
                "#pk", "PK",
                "#sk", "SK",
                "#st", "status"))
            .limit(100)
            .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL);

        if (checkpoint != null && !checkpoint.isEmpty()) {
            builder.exclusiveStartKey(checkpoint);
        }

        return dynamo.scan(builder.build());
    }
}
~~~

**Cảnh báo:** `.limit(100)` giới hạn số item **được đánh giá trong page**, không phải cam kết tổng job chỉ đọc 100 item. `ProjectionExpression` giảm payload trả, không biến Scan thành index lookup.

### 13.2. Một worker đọc theo batch hữu hạn

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.ScanResponse;

void processUpToFivePages(
        DynamoScanWorker worker,
        Map<String, AttributeValue> initialCheckpoint) {

    Map<String, AttributeValue> checkpoint = initialCheckpoint;
    for (int i = 0; i < 5; i++) {
        ScanResponse page = worker.scanOnePage(checkpoint);

        for (var item : page.items()) {
            // Xử lý mỗi item qua operation ID/idempotent sink.
            // Hàm xử lý thực tế được cung cấp bởi worker application.
            inspectAndReconcile(item);
        }

        checkpoint = page.lastEvaluatedKey();
        persistCheckpointAfterSuccessfulPage(checkpoint);

        if (checkpoint == null || checkpoint.isEmpty()) {
            break;
        }
    }
}
~~~

`inspectAndReconcile` và `persistCheckpointAfterSuccessfulPage` là **helper minh họa**, phải được hiện thực bởi ứng dụng; đoạn trên không tự compile nếu chưa định nghĩa hai hàm. Kỹ thuật được thể hiện là **page budget cố định**, checkpoint chỉ sau khi xử lý thành công và có đường tiếp tục của job.

Nếu worker crash giữa thao tác sink và persist checkpoint, page có thể được đọc/xử lý lại. Vì vậy sink phải **idempotent theo item key/version/operation ID**, hoặc có dedup/reconciliation tương đương. Không tuyên bố Scan “exactly once”.

### 13.3. Parallel Scan bằng Segment

~~~java
ScanRequest request = ScanRequest.builder()
    .tableName("Orders")
    .segment(2)
    .totalSegments(8)
    .limit(100)
    .build();
~~~

Worker đoạn 2 trong tổng 8 segment sẽ đọc phần tương ứng theo thuật toán phân chia của DynamoDB. Mỗi segment phải lưu **checkpoint riêng** và dùng lại cùng `TotalSegments` cho kế hoạch job đó.

Tám worker không đồng nghĩa phải mở tám HTTP API requests của người dùng. Đây nên là workload batch, có:

- Concurrency cap và read-capacity budget.
- Backoff/jitter cho throttling.
- Checkpoint cho từng segment.
- Stop/resume theo deadline hoặc lịch vận hành.
- Tránh quét cùng data khi nhiều job vô tình chạy trùng.
- Cơ chế xử lý khi dữ liệu thay đổi trong lúc scan.

### 13.4. SDK paginator có thể rất tiện và rất nguy hiểm

AWS SDK 2.x có paginator cho Query và Scan. Ví dụ:

~~~java
var pages = dynamo.scanPaginator(
    ScanRequest.builder()
        .tableName("Orders")
        .limit(100)
        .build());
~~~

Đây là **lazy pagination abstraction** nhưng khi code iterate hết paginator, nó có thể tiếp tục đọc rất nhiều page. Không đưa một paginator toàn bảng vào controller rồi gọi `.items()`/collect thành list vô hạn, tưởng rằng `.limit(100)` là 100 item toàn job.

Đối với API online, ưu tiên `Query` theo key/index và cursor page. Đối với job, paginator có thể dùng khi có quota, budget, checkpoint/interrupt và flow control thích hợp.

## 14. Chọn `BatchGetItem` hay `TransactGetItems` khi có nhiều keys?

### 14.1. Nhiều primary keys độc lập không phải một Query theo partition

Giả sử giỏ hàng chứa:

~~~text
Order shop-a/o-101
Order shop-b/o-202
Order shop-c/o-303
~~~

Ba item thuộc ba partition keys khác nhau. Một `Query` bình thường chỉ chọn **một partition key equality** cho một table/index trong một request; nó không thay `BatchGetItem`.

### 14.2. `BatchGetItem`

Phù hợp để lấy nhiều item theo **đầy đủ primary key**:

- Có giới hạn số item/dung lượng trả trong một batch theo service quota.
- Response không nhất thiết cùng thứ tự keys trong request.
- Một phần keys có thể xuất hiện trong `UnprocessedKeys` khi bị throttling hoặc vượt giới hạn.
- Phải retry **chỉ các `UnprocessedKeys`** với backoff, không liên tục gửi lại cả batch và gây tăng tải.
- Có thể chọn strong read theo cấu hình phù hợp cho các bảng được đọc.

Nếu yêu cầu “tìm mọi đơn PAID” nhưng không biết keys cụ thể, `BatchGetItem` **không tự tạo khả năng filter theo status**.

### 14.3. `TransactGetItems`

Khi cần đọc nhiều item như một transaction với semantics nhất quán của DynamoDB, xem `TransactGetItems` và giới hạn/chi phí của nó. Đây không phải lựa chọn mặc định cho list API lớn; nó chỉ dành cho số item hữu hạn theo primary keys đã biết và trong phạm vi dịch vụ hỗ trợ.

Transaction read của DynamoDB **không bao gồm** một phép đọc thêm ở Redis/MongoDB/Cassandra/Neo4j trong cùng ACID boundary.

### 14.4. So sánh nhanh

| Nhu cầu | Chọn |
| --- | --- |
| Một key đầy đủ | `GetItem` |
| 30 keys đầy đủ, có thể độc lập | `BatchGetItem` |
| Nhiều key đọc cùng snapshot transaction theo contract | `TransactGetItems` |
| Danh sách trong một partition theo SK | `Query` |
| Tìm tất cả status=PAID qua index có PK=status/tenant | `Query` GSI |
| Backfill mọi item | Bounded `Scan` hoặc export pipeline |

## 15. Cursor API: đảm bảo vừa đúng vừa an toàn

### 15.1. Không trả `LastEvaluatedKey` raw vô điều kiện

Một response DynamoDB có thể chứa:

~~~json
{
  "LastEvaluatedKey": {
    "PK": {"S": "TENANT#shop-a"},
    "SK": {"S": "ORDER#o-118"}
  }
}
~~~

Không nên đưa Map tùy ý ra public API rồi nhận lại không validate. Cần:

- Gắn cursor với **tenant đã xác thực**.
- Gắn cursor với **tên bảng/index và query signature**.
- Ghi/kiểm tra **sort order, page size, filter, version schema**.
- Hạn sử dụng và bảo vệ tính toàn vẹn (ký HMAC có quản lý key hoặc state server-side).
- Không công khai thông tin nhạy cảm trong token; mã hóa nếu payload cần bảo mật.
- Có chính sách khi cursor không hợp lệ, không trùng query hoặc hết hạn.

### 15.2. Envelope minh họa

~~~json
{
  "v": 1,
  "query": "ordersByTenantStatusCreated",
  "tenant": "shop-a",
  "status": "PAID",
  "limit": 20,
  "descending": true,
  "expiresAt": "2026-11-29T11:00:00Z",
  "lastEvaluatedKey": {
    "PK": {"S": "TENANT#shop-a"},
    "SK": {"S": "ORDER#o-117"},
    "GSI1PK": {"S": "TENANT#shop-a#STATUS#PAID"},
    "GSI1SK": {"S": "CREATED#2026-11-28T10:20:00.000Z#ORDER#o-117"}
  }
}
~~~

Đây là **minh họa payload nội bộ**, không phải khuyến nghị trả nguyên JSON cho client. Khi đọc GSI, continuation key có thể chứa cả các thuộc tính khóa của index và bảng cần thiết để tiếp tục, theo response thực tế. **Dùng chính `LastEvaluatedKey` trả về**, không tự tạo hoặc rút bớt key vì nghĩ chỉ cần `PK/SK`.

### 15.3. Cursor không tạo snapshot cố định

Giữa page 1 và page 2:

~~~text
Page 1: 20 orders PAID
Một order đổi PAID -> REFUNDED
Một order mới PAID được tạo
Page 2: query tiếp từ LastEvaluatedKey
~~~

Các item có thể bị thêm/xóa/đổi thuộc tính index trong khi phân trang. Cursor **không đảm bảo snapshot bất biến của toàn bộ tập**. Nếu business cần một báo cáo đúng tại thời điểm T, cân nhắc export, event log, snapshot hoặc dữ liệu được đóng băng theo watermark.

### 15.4. `hasMore` không bằng `items.size()==limit`

Không dùng:

~~~java
boolean hasMore = response.items().size() == requestedLimit;
~~~

để khẳng định đã/ chưa hết. Với FilterExpression, item count có thể nhỏ hơn limit nhưng còn cursor. Dùng `LastEvaluatedKey` để xác định cần tiếp tục tìm, đồng thời nhớ cursor không đảm bảo page kế tiếp chắc chắn có item phù hợp.

### 15.5. Query với filter và API pagination

Nếu `Count=0`, `ScannedCount=100`, `LastEvaluatedKey` còn, API có các lựa chọn:

1. Trả `items=[]` cùng `nextCursor`, mô tả rõ cần gọi tiếp.
2. Đọc thêm **một vài page trong ngân sách có cận**, sau đó trả cursor.
3. Ưu tiên thay access path bằng GSI/table phù hợp nếu pattern dùng thường xuyên.

**Không được âm thầm kết luận data not found** chỉ vì một page rỗng.

## 16. Security: tenant isolation, IAM và cursor

### 16.1. Tenant phải nằm trong key access pattern

Với Orders:

~~~text
Trusted tenant = shop-a
PK = TENANT#shop-a
SK = ORDER#o-117
~~~

`tenantId` lấy từ security context/server policy, không tin HTTP parameter tùy ý. Input `orderId` phải validate độ dài, định dạng và escaping để không làm thay đổi cấu trúc key.

### 16.2. Không cho public API chọn tùy ý TableName/IndexName

Phản ví dụ:

~~~json
{
  "table": "AnyTable",
  "index": "AnyIndex",
  "filter": "any expression"
}
~~~

Một generic DynamoDB proxy có quyền rộng sẽ dễ bị lạm dụng để scan dữ liệu ngoài phạm vi tenant. Hãy expose **intent-specific repository API** và cố định table/index qua cấu hình tin cậy, thay vì nhận raw DynamoDB request.

### 16.3. IAM không được thay bằng filter ở ứng dụng

IAM policy có thể giới hạn action và resource, cũng như dùng điều kiện thích hợp cho partition-key access trong một số thiết kế (ví dụ `dynamodb:LeadingKeys` khi tương thích). Nhưng một GSI, scan hoặc access path khác có thể cần xem lại enforcement.

Do đó, tenant isolation cần nhiều lớp:

- Authentication/authorization ở Java.
- Key design và cursor validation.
- IAM least privilege theo table/index và pattern.
- Audit/monitoring bất thường.
- Tests kiểm tra không thể truy cập dữ liệu tenant khác.

### 16.4. Không để thông tin nhạy cảm vào metrics

Tránh dùng `PK`, `SK`, customer email, session token hoặc raw cursor làm metric label vì cardinality và privacy. Metric nên dùng `operation=GetItem/Query/Scan`, `tableAlias`, `indexAlias`, `outcome`, latency bucket và throttling category phù hợp.

## 17. Xử lý lỗi, retry và nguy cơ retry storm

### 17.1. Phân loại lỗi

| Trường hợp | Kết quả/ngoại lệ | Ý nghĩa |
| --- | --- | --- |
| GetItem không có key | Response không có Item | Not found trong phạm vi lần đọc |
| Query không có item | `Items=[]` | Không có item page hoặc phạm vi; kiểm tra cursor |
| Scan page rỗng | `Items=[]` | Có thể đã filter hết page; kiểm tra cursor |
| Sai KeyCondition | Validation error | Lỗi schema/logic; không chuyển tự động sang Scan |
| Bảng/index không tồn tại | `ResourceNotFoundException` | Cấu hình/migration/quyền kiểm tra |
| Quyền AWS bị từ chối | Access denied | Không biến thành not found |
| Quá capacity/hot key | Throttling exception/reason | Backoff + giảm tải + xem hot key/index |
| Network/SDK timeout | Không có response chắc chắn | Read có thể thử lại có giới hạn; write cần xử lý unknown |
| Kết quả từ GSI trễ | Response hợp lệ nhưng dữ liệu chưa cập nhật | Eventual consistency, không phải service error |
| Cursor không hợp lệ | Validation/exclusive start issue | Trả lỗi cursor, không scan từ đầu âm thầm |

### 17.2. SDK có retry policy; ứng dụng phải có ngân sách chung

AWS SDK có thể retry lỗi transient/throttling theo cấu hình. Nếu Java còn bọc:

~~~java
for (int attempt = 0; attempt < 10; attempt++) {
    try {
        return dynamo.query(request);
    } catch (RuntimeException e) {
        // Sai: mọi lỗi đều được retry, kể cả lỗi schema.
    }
}
~~~

thì số request thực tế có thể nhân với retry của SDK, làm **retry storm** lúc bảng bị throttle. Cần:

- Biết SDK retry mode/max attempts đang cấu hình.
- Backoff có jitter và retry chỉ lỗi phù hợp.
- Deadline toàn API/job; không chạy vô hạn sau khi caller bỏ cuộc.
- Per-operation/per-tenant concurrency cap.
- Circuit breaker và rate limiting khi backend suy giảm.
- Không retry ValidationException, quyền bị từ chối hoặc query sai schema.

### 17.3. Read retry khác write retry

`GetItem`, `Query`, `Scan` là read operations, thường có thể retry khi lỗi tạm thời nếu còn deadline, nhưng kết quả có thể **khác giữa hai lần đọc** vì item được cập nhật đồng thời. Không nhầm read retry với snapshot.

Nếu worker thực hiện `UpdateItem` rồi timeout, **write outcome có thể chưa rõ**. Retry non-idempotent update như cộng counter hoặc ghi event với ID mới có nguy cơ áp lặp. Dùng operation ID, condition/version và reconciliation khi cần.

### 17.4. Throttling có thể xuất hiện dù capacity tổng còn

Một partition key/hot index key nhận phần lớn traffic có thể tạo bottleneck khi phân phối không đều. Trong một số topology, tăng RCU tổng chưa chắc giải quyết triệt để một hot key.

Phải xem:

- Partition-key access skew và hot partitions.
- Size/cost của Query item collection.
- Scan/parallel Scan chạy cạnh traffic online.
- GSI write/read hot key.
- Metrics về throttling reasons và consumed capacity.

## 18. Thiết kế lại endpoint đang dùng Scan

### 18.1. Thiết kế ban đầu

Một Java service từng viết:

~~~text
GET /tenants/shop-a/orders?status=PAID&limit=20
    -> Scan Orders
    -> Filter tenantId=shop-a AND status=PAID
    -> lấy 20 đầu tiên
    -> sort createdAt DESC trong Java
~~~

Vấn đề:

- Scan duyệt trên phạm vi rộng hơn tenant.
- Filter không giảm capacity của dữ liệu đã đọc.
- Lấy 20 item đầu trước sort **không thể xác định top 20 toàn bộ**.
- `Limit=20` có thể trả ít hơn 20 sau filter, dù còn hàng chục nghìn item phù hợp ở page sau.
- Khi bảng lớn, chi phí tăng theo dữ liệu và có thể làm throttling các endpoint khác.

### 18.2. Chuyển sang GSI theo truy vấn

Schema:

~~~text
Orders base:
  PK = TENANT#<tenant>
  SK = ORDER#<orderId>
  status, createdAt, version ...

GSI OrdersByTenantStatusCreated:
  GSI1PK = TENANT#<tenant>#STATUS#<status>
  GSI1SK = CREATED#<UTC timestamp>#ORDER#<orderId>
~~~

Khi tạo/sửa order, application/mapper phải đặt `GSI1PK`, `GSI1SK` theo status/createdAt. GSI chứa/project các thuộc tính mà list endpoint cần, ví dụ order ID, status, createdAt và totalAmountMinor.

API mới:

~~~text
GET /tenants/me/orders?status=PAID&limit=20
    -> Trusted tenant từ principal
    -> Query IndexName=OrdersByTenantStatusCreated
       GSI1PK=TENANT#shop-a#STATUS#PAID
       ScanIndexForward=false
       Limit=20
    -> Return projected DTOs + signed nextCursor
~~~

GSI eventual consistency phải được công bố trong list API. Nếu user cần trạng thái tức thời sau thanh toán, endpoint theo ID `GetItem` đọc bảng có thể là đường xác minh.

### 18.3. Migration có thể làm lộ dữ liệu thiếu trong giai đoạn build index

Thay đổi access pattern cần:

1. Xác định query shape, selectivity, SLO, chi phí Scan hiện tại.
2. Chốt schema key của GSI, tránh một hot tenant/status key quá nóng.
3. Tạo GSI theo quy trình vận hành; theo dõi tiến độ/backfill, capacity/throttling.
4. Ghi đủ attributes index cho item hiện hữu và item mới; bảo đảm index entry xuất hiện theo quy tắc key/sparse index.
5. So sánh output mới/cũ trong dataset đại diện, đặc biệt thứ tự, pagination và status đổi.
6. Shadow-read có sampling/giới hạn để không nhân đôi tải production.
7. Chuyển dần traffic; theo dõi `Count/ScannedCount`, consumed units, p95/p99.
8. Có fallback **có kiểm soát** khi index chưa sẵn sàng; đừng fallback sang Scan toàn bảng vô điều kiện.
9. Dọn code Scan cũ khi đã xác minh đủ dữ liệu và query contract.

### 18.4. Tránh một GSI partition quá nóng

Nếu `shop-a` có hàng triệu đơn PAID và rất nhiều truy vấn top N/ghi status:

~~~text
GSI1PK = TENANT#shop-a#STATUS#PAID
~~~

có thể trở thành hot key. Có thể cần **time bucket** hoặc shard:

~~~text
GSI1PK = TENANT#shop-a#STATUS#PAID#MONTH#2026-11
~~~

Nhưng Query “20 PAID mới nhất trong nhiều tháng” sẽ cần duyệt bucket mới trước, rồi bucket cũ theo nhu cầu; nhiều shard đồng thời đòi merge top-N. Đây là trade-off **write distribution vs read fan-out**. Không chọn bucket/shard theo cảm tính mà phải đo workload.

## 19. Observability: chứng minh Query mới tốt hơn Scan

### 19.1. Bộ chỉ số tối thiểu

| Chỉ số | Ý nghĩa |
| --- | --- |
| `operation` GetItem/Query/Scan | Tỉ trọng đường truy cập |
| Latency p50/p95/p99 | Độ trễ người dùng và tail |
| `ConsumedCapacity` per request | Chi phí đọc thực tế |
| `Count`, `ScannedCount` | Selectivity và read amplification |
| `pagesPerRequest` | Một request cần bao nhiêu page |
| `itemsReturned`/`itemsEvaluated` | Có đọc rộng hơn kết quả hay không |
| Throttling count/reason | Tải hoặc hot key |
| Retry attempts | Tải gia tăng khi lỗi |
| GSI read/update lag quan sát được | Độ mới của list/index |
| API deadline exceeded | SLO có bị phá do đọc nhiều page không |
| Bytes in/out | Chi phí mạng/serialization |
| Partition-key skew theo aggregate bucket | Nhận diện hot tenant/key mà không lộ PII |

Đừng chỉ báo “API trung bình 20 ms”. Một endpoint có p99 2 giây mỗi khi Scan chạm page rỗng vẫn có thể phá trải nghiệm. Cần nhìn latency theo data size/tenant group và scan selectivity.

### 19.2. Thử nghiệm có so sánh

~~~text
Dataset:
  1.000.000 orders
  1.000 tenants, skew rõ giữa tenant lớn và nhỏ
  2% đơn PAID trong nhóm tìm kiếm khó

Run A: Scan + FilterExpression
Run B: Query GSI theo tenant/status/time

Đo:
  p95/p99 latency
  Count, ScannedCount
  consumed read capacity
  số page và timeouts
  item ordering/correctness
~~~

Đánh giá với dataset phát triển theo thời gian, không chỉ 100 item test. Lưu ý query GSI có thể trả trạng thái tạm thời khác scan/table do consistency mode; benchmark phải phân biệt **correctness/lag** và **chi phí đọc**.

### 19.3. Chi phí write amplification của GSI

GSI giúp đọc nhanh hơn nhưng có thêm storage/update cost. Nếu endpoint dùng một lần/tháng, scan batch có kiểm soát có thể rẻ về mặt vận hành hơn một GSI luôn cập nhật; nếu endpoint dùng 1.000 lần/giây, query-first index thường đáng giá.

Không tạo 20 GSIs chỉ vì có 20 bộ filter API; phải nhóm access patterns và đo mức độ dùng, phân bố khóa, item size và chi phí cập nhật.

## 20. Kiểm thử với DynamoDB Local và môi trường tích hợp

### 20.1. Unit test những gì?

Không cần gọi AWS thật để kiểm tra:

- Từ principal `shop-a` tạo đúng `PK=TENANT#shop-a`.
- `GetItem` có cả `PK`, `SK`, không bỏ sort key.
- `Query` dùng key condition và `IndexName` đúng pattern.
- GSI request không đặt `ConsistentRead=true`.
- Không tự động chạy Scan khi Query validation error.
- Cursor token bị sửa hoặc thuộc tenant khác bị từ chối.
- Page rỗng có `LastEvaluatedKey` không kết thúc vòng đọc.
- Max page/limit/deadline được áp dụng trước khi mở thêm request.

Mock không chứng minh service thực đọc đúng 1 MB page boundary, RCU hay GSI lag; đó là mục tiêu kiểm thử khác.

### 20.2. Integration test trên DynamoDB Local

DynamoDB Local có thể giúp kiểm tra một số hành vi key/query/filter/pagination và AWS SDK mapping. Tuy nhiên **không đồng nhất hoàn toàn** với DynamoDB managed service về capacity/throttling, IAM, scale và vận hành GSI; cần test ở AWS environment thích hợp để xác nhận SLO và quyền.

Một ma trận test:

| Kịch bản | Kỳ vọng |
| --- | --- |
| GetItem với đủ PK+SK | Lấy đúng item |
| GetItem thiếu SK của composite key | Validation error, không trả item khác |
| GetItem key không tồn tại | Response item rỗng |
| Query cùng PK có 3 SK | Đúng thứ tự SK |
| Query đảo `ScanIndexForward` | Thứ tự đảo |
| Query thiếu PK equality | Validation error |
| Query sort range theo timestamp chuẩn | Kết quả đúng range |
| Query `status=PAID` bằng filter | `ScannedCount` có thể lớn hơn `Count` |
| Query page rỗng do filter nhưng LEK có | Không dừng phân trang |
| GSI query PAID theo time | Kết quả đúng index keys |
| Query GSI với ConsistentRead=true | Không được hỗ trợ |
| Scan với filter | Không mặc định ít đọc như GetItem |
| Parallel scan có checkpoint từng segment | Không chia sẻ cursor giữa segments |
| Token cursor của tenant khác | Bị ứng dụng từ chối |
| Item thay đổi giữa hai page | Contract không hứa snapshot |
| Timeout/throttling | Không map thành not found |
| Bảng/index migration và backfill | Không thiếu item cần thiết trước cutover |

### 20.3. Test cursor đặc biệt quan trọng

Một case giả lập:

~~~text
Page 1:
  Count = 0
  ScannedCount = 5
  LastEvaluatedKey = { PK=TENANT#shop-a, SK=ORDER#o-105 }

Page 2:
  Count = 2
  ScannedCount = 5
  LastEvaluatedKey = empty
~~~

Ứng dụng phải tiếp tục sau page 1 hoặc trả cursor hợp lệ để caller tiếp tục; không được trả `404 Not Found` và vứt mất vị trí, vì page 2 có item phù hợp.

### 20.4. Test load trên AWS environment cô lập

Môi trường integration/load test cần:

- Account/Region/table riêng theo quyền được cấp.
- Data distribution lệch rõ (tenants lớn, status hiếm, hot IDs).
- Query/Scan read capacity budget để không gây bill hay throttling ngoài dự kiến.
- Observability về capacity, latency, throttling và GSI lag.
- Không Scan toàn bộ bảng production chỉ để benchmark.
- Không xóa (`DeleteTable`) hoặc reset dữ liệu dùng chung để dọn test.

## 21. Bài tập tình huống: màn hình đơn hàng đa tenant

Hệ thống Java phục vụ 500 shop, 15 triệu orders:

~~~text
Orders table:
  PK = TENANT#<shopId>
  SK = ORDER#<orderId>
  status
  createdAt
  version
  totalAmountMinor
~~~

Yêu cầu:

1. Xem chi tiết order `o-117` của shop hiện tại.
2. Liệt kê 20 order của shop hiện tại theo `orderId`, không cần lọc status.
3. Liệt kê 20 order `PAID` mới nhất theo `createdAt`.
4. Lấy chi tiết 30 order IDs đã có sẵn từ một danh sách.
5. Kiểm toán tất cả item cũ trong một lần migration.
6. Sau thanh toán, người dùng cần thấy **trạng thái authoritative** ngay.
7. Một Query có `FilterExpression` trả `Items=[]`, `ScannedCount=20`, `LastEvaluatedKey` vẫn có.
8. Một job Scan 8 segments bị crash khi 3 segments đã hoàn tất một phần.
9. Tenant lớn gây hot GSI partition key.
10. Một người dùng sửa cursor để đổi tenant.

### 21.1. Tự chọn API

| Yêu cầu | API/thiết kế |
| --- | --- |
| (1) Theo order ID và tenant | `GetItem` với cả `PK` + `SK` |
| (2) Danh sách item collection theo orderId | `Query` theo `PK`, có `begins_with(SK, ORDER#)` và cursor |
| (3) Status + createdAt | `Query` trên GSI với partition key tenant/status, sort key time |
| (4) 30 exact keys | `BatchGetItem`, xử lý `UnprocessedKeys` |
| (5) Duyệt toàn bảng | `Scan` job batch có checkpoint, rate limit |
| (6) Xác nhận order mới ghi | `GetItem` strong trên bảng hoặc kết quả conditional write; không dựa GSI trễ |
| (7) Page rỗng có LEK | Tiếp tục/giữ cursor, không coi là hết |
| (8) Job crash | Lưu cursor **theo từng segment**, sink idempotent, resume |
| (9) GSI hot key | Đo tải, xem time bucket/shard/read model khác |
| (10) Cursor bị sửa | Reject bằng token validation, tenant binding, integrity protection |

### 21.2. Câu hỏi giải thích

1. Vì sao `GetItem` không chấp nhận chỉ `PK` khi bảng có `SK`?
2. `Query` có thể tìm mọi item `status=PAID` nếu status chỉ là regular attribute không?
3. `FilterExpression` có giảm RCU theo tỷ lệ items sau filter không?
4. Vì sao `LIMIT 20` + Scan + Java sort không tương đương top 20 toàn bảng?
5. Vì sao `Query` trên `Orders(PK, SK=ORDER#id)` không tự lấy mới nhất theo createdAt?
6. Trang có `Count=0`, `ScannedCount=50`, `LastEvaluatedKey` còn nói điều gì?
7. Vì sao Query trên GSI không dùng `ConsistentRead=true`?
8. `ProjectionExpression` có làm GetItem trên bảng tính RCU như item chỉ gồm 2 field không?
9. Tại sao thêm GSI vừa giúp read vừa tăng chi phí write?
10. Khi nào cần `BatchGetItem` thay vì một `Query`?
11. Scan `ConsistentRead=true` có tạo snapshot nhất quán toàn bảng qua nhiều pages không?
12. Vì sao parallel Scan có thể làm request GetItem của users bị throttle?
13. Vì sao một cursor phải gắn với tenant và query signature?
14. Dùng `dynamo.queryPaginator(...)` có đồng nghĩa request HTTP sẽ chỉ đọc 20 items không?
15. Tăng read capacity có chữa được việc thiết kế sai partition key không?

### 21.3. Đáp án gợi ý

- **Câu 1:** composite primary key cần cả partition và sort key mới xác định đúng một item.
- **Câu 2:** không dùng status làm key condition nếu nó không nằm trong key/index; filter chỉ loại sau đọc. Muốn hiệu quả cần GSI/table phù hợp.
- **Câu 3:** không. Capacity tính theo dữ liệu được đọc/đánh giá trước filter.
- **Câu 4:** Scan không có global sort theo createdAt; Java chỉ sort những items đã fetch, không phải toàn bảng.
- **Câu 5:** sort key đang là order ID; `ScanIndexForward=false` chỉ đảo thứ tự ID.
- **Câu 6:** page có thể bị filter hết, query vẫn chưa hết phạm vi; cần tiếp tục bằng `ExclusiveStartKey`.
- **Câu 7:** GSI chỉ hỗ trợ eventual consistency.
- **Câu 8:** không; projection giảm payload, không làm read capacity trên table dựa vào số field được trả.
- **Câu 9:** index có storage, write/update maintenance và capacity, còn cập nhật index có thể trễ.
- **Câu 10:** khi có nhiều exact primary keys khác nhau, kể cả khác partition keys, và muốn batch fetch.
- **Câu 11:** không. Strong read là bảo đảm cấp item tại lúc đọc phù hợp, không snapshot toàn Scan.
- **Câu 12:** dùng chung capacity/throughput budget hoặc gây hot partition/read surge, ảnh hưởng traffic online.
- **Câu 13:** tránh dùng cursor của tenant/filter khác và tránh tamper/đọc sai phạm vi.
- **Câu 14:** không. Paginator có thể tiếp tục lấy hàng loạt pages nếu caller iterate hết, dù mỗi page đặt Limit.
- **Câu 15:** không. Capacity cao hơn không biến scan thành key lookup; hot key, cost và SLO vẫn có vấn đề.

### 21.4. Bài tập cải tiến code

Đoạn code ban đầu:

~~~java
ScanRequest request = ScanRequest.builder()
    .tableName("Orders")
    .filterExpression("#st = :paid")
    .expressionAttributeNames(Map.of("#st", "status"))
    .expressionAttributeValues(Map.of(
        ":paid", AttributeValue.builder().s("PAID").build()))
    .limit(20)
    .build();

var result = dynamo.scan(request);
// Phản ví dụ: chỉ sort theo createdAt trên những item đã đọc.
return result.items().stream()
    .sorted(java.util.Comparator.comparing(
        item -> item.get("createdAt").s()))
    .toList();
~~~

Hãy thay bằng:

1. Một GSI với key gồm `tenant/status` và time sort, project đủ list DTO.
2. `QueryRequest` trên `IndexName`, equality GSI partition key và `ScanIndexForward=false`.
3. Một response chứa `items`, `nextCursor` và metadata về eventual consistency.
4. Test GSI query, pagination, duplicate/out-of-order changes và unauthorized tenant cursor.
5. `GetItem` strong làm đường xác minh item cụ thể sau thay đổi nhạy cảm.

Mấu chốt: **đổi data access path**, không chỉ tối ưu đoạn Java `stream().sorted()`.

## 22. Checklist chọn API trước khi review code

1. **Đã biết toàn bộ primary key của đúng một item?** Dùng `GetItem`.
2. **Biết nhiều primary keys đầy đủ?** Xem `BatchGetItem`/`TransactGetItems`.
3. **Muốn list/range theo một partition key?** Dùng `Query` với key condition hợp lệ.
4. **Có nhu cầu sort theo createdAt?** Đảm bảo sort key của bảng/GSI thật sự chứa timestamp.
5. **Filter dùng thường xuyên nhưng không nằm trong key?** Xem GSI/table theo query pattern.
6. **Không dùng Scan để thay cho thiếu index** trong hot path.
7. **Đọc GSI?** Không bật `ConsistentRead=true`.
8. **Cần read-after-write của item nguồn?** Dùng strong read trên table hoặc kết quả write phù hợp.
9. **Đọc các trang?** Phải xử lý `LastEvaluatedKey`/`ExclusiveStartKey`.
10. **Page rỗng mà còn cursor?** Không dừng hoặc khẳng định not found.
11. **`Limit` chỉ giới hạn evaluated items/page**, không phải total matching items.
12. **`ProjectionExpression` giảm payload**, không giảm capacity theo lượng field của table item.
13. **Đo `Count`, `ScannedCount`, `ConsumedCapacity`** và độ trễ.
14. **Nếu Scan là cần thiết**, giới hạn số page, segment, concurrency và capacity.
15. **Scan nhiều page không phải snapshot**, kể cả strong item read.
16. **Cursor được bảo vệ** theo tenant/query/index/sort/expiry.
17. **IAM và tenant key scoping** không phụ thuộc FilterExpression do caller gửi.
18. **Không auto-fallback Query lỗi sang Scan** để che schema mismatch.
19. **Hiểu SDK retry**, có deadline/backoff và tránh retry storm.
20. **Đo hot partition/GSI key**, không chỉ tổng capacity.
21. **Kiểm tra GSI projection** trước khi dùng N+1 `GetItem`.
22. **Test trên DynamoDB Local và môi trường AWS thích hợp**, không coi một nơi thay nơi kia về hiệu năng/quota.
23. **Migrate read model/index có kiểm soát**, có backfill, cutover và validation.
24. **Nếu cần nhiều hệ NoSQL**, nêu rõ nguồn có thẩm quyền và lag của các projection, không giả transaction xuyên kho.

## Kết luận

Trong DynamoDB, **`GetItem`**, **`Query`** và **`Scan`** không phải ba tên gọi cho cùng một lệnh tìm kiếm. **`GetItem`** đọc một item bằng **toàn bộ primary key**; **`Query`** đọc một dãy item có thứ tự trong một **partition key của bảng hoặc chỉ mục**, tùy chọn điều kiện sort key; còn **`Scan`** duyệt dữ liệu bảng/index và thường nên dành cho workload có giới hạn, batch hoặc migration. `FilterExpression`, `Limit` và `ProjectionExpression` hỗ trợ định hình response nhưng **không tự biến truy vấn rộng thành truy vấn rẻ**. Với Java, cần dùng đúng AWS SDK 2.x API, phân trang theo `LastEvaluatedKey`, hiểu `Count/ScannedCount/ConsumedCapacity`, đọc strong đúng nơi hỗ trợ, bảo vệ tenant/cursor, và thiết kế GSI/table từ **access pattern** trước khi tăng timeout hoặc tăng read capacity. Một endpoint bền vững không chỉ trả đúng dữ liệu khi bảng nhỏ mà còn **đọc đúng phạm vi, giới hạn được chi phí và xử lý nhất quán khi dữ liệu, traffic và topology tăng lên**.

## Tài liệu đối chiếu chính thức

- [DynamoDB GetItem API Reference](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_GetItem.html): primary key, `ConsistentRead`, projection và response.
- [DynamoDB Query API Reference](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_Query.html): key condition, filter, `Limit`, `LastEvaluatedKey` và chỉ số kết quả.
- [DynamoDB Scan API Reference](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_Scan.html): duyệt, filter, pagination và parallel Scan.
- [DynamoDB read consistency](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html): table/LSI/GSI, consistency và multi-Region.
- [AWS SDK for Java 2.x DynamoDB examples](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/java_dynamodb_code_examples.html): mẫu Java chính thức cho từng API.
- [DynamoDB Query pagination](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Query.Pagination.html): page rỗng vẫn có continuation key.
