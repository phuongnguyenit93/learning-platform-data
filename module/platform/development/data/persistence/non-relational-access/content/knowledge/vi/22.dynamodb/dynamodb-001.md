# Bảng, item, partition key và sort key

## 1. Bài toán mở đầu: từ truy vấn đến thiết kế khóa

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java học cách truy cập các mô hình NoSQL: MongoDB (document), Redis (key-value), Cassandra (wide-column), Neo4j (graph) và các hệ có đặc điểm riêng. Chương **DynamoDB** bắt đầu bằng bốn khái niệm quyết định đường đọc/ghi: **table, item, partition key và sort key**.

Giả sử hệ thống bán hàng cần:

1. Lấy một đơn cụ thể theo tenant và orderId.
2. Trả 30 đơn mới nhất của một khách hàng trong một tenant.
3. Đọc lịch sử đơn theo khoảng thời gian.
4. Lọc đơn PAID để làm dashboard.
5. Chịu được nhiều request đồng thời, retry khi timeout, không lộ dữ liệu tenant khác.

Một bảng có thể phục vụ use case thứ nhất rất tốt nhưng không tự phục vụ use case thứ hai. Với DynamoDB, điều kiện khóa quyết định tập items có thể truy vấn hiệu quả; **thiết kế dữ liệu phải bắt đầu từ access patterns**, không bắt đầu từ danh sách Java entities.

### Mục tiêu

Sau bài, người học có thể:

- Phân biệt table, item, attribute và khóa chính của DynamoDB.
- Viết được simple primary key và composite primary key.
- Giải thích uniqueness theo partition key hoặc theo cặp partition + sort key.
- Dự đoán sort order và dùng key prefix/range.
- Phân biệt GetItem, Query và Scan, bao gồm FilterExpression.
- Chọn partition key tránh tập trung tải vào một logical key.
- Thiết kế GSI/LSI hoặc bảng bổ sung khi query không phù hợp khóa gốc.
- Tích hợp AWS SDK for Java 2.x với DynamoDbClient và Enhanced Client.
- Hiểu pagination, consistency, conditional writes, TTL, retry và chi phí.
- Tạo bài kiểm thử cô lập để xác nhận key semantics và query hiệu năng.

## 2. Table và item của DynamoDB

Amazon DynamoDB là dịch vụ cơ sở dữ liệu NoSQL được quản lý bởi AWS, hỗ trợ mô hình key-value và document. Ứng dụng khai báo **table**, primary key và secondary indexes; DynamoDB quản lý hạ tầng phân vùng, capacity và các cơ chế lưu trữ bên dưới.

~~~mermaid
flowchart LR
    A["Java service"] --> B["AWS SDK v2"]
    B --> C["DynamoDB API"]
    C --> D["Table"]
    D --> E["Key routing"]
    E --> F["Items trong storage partitions"]
~~~

Một **item** là tập hợp những cặp tên attribute và giá trị:

~~~json
{
  "PK": "TENANT#tenant-a#CUSTOMER#cust-01",
  "SK": "ORDER#2026-11-29T08:30:00.000Z#ord-102",
  "tenantId": "tenant-a",
  "customerId": "cust-01",
  "orderId": "ord-102",
  "status": "PAID",
  "totalCents": 259000,
  "createdAt": "2026-11-29T08:30:00.000Z",
  "lines": [
    {"sku": "P-101", "quantity": 2},
    {"sku": "P-102", "quantity": 1}
  ]
}
~~~

Đây là **JSON mô tả logic**. Trong wire-format DynamoDB, mỗi attribute có type như S, N, M, L; SDK low-level biểu diễn các kiểu này bằng AttributeValue. Không nhầm JSON minh họa với đầu vào trực tiếp của tất cả lệnh SDK.

### 2.1. Table không định nghĩa mọi cột như SQL

Table buộc mỗi item có **primary-key attributes** đúng tên và kiểu. Các non-key attributes có thể khác nhau giữa items:

~~~json
{"PK":"CUSTOMER#cust-01","SK":"PROFILE","name":"An"}
{"PK":"CUSTOMER#cust-01","SK":"ORDER#ord-101","totalCents":259000}
{"PK":"CUSTOMER#cust-01","SK":"SETTINGS","notificationsEnabled":true}
~~~

Điều đó không có nghĩa ứng dụng nên chấp nhận mọi payload tùy ý. Schema linh hoạt ở storage vẫn cần validation, schema version, quyền truy cập và migration ở tầng Java.

### 2.2. Các kiểu attribute

| Type DynamoDB | Ý nghĩa | Ví dụ |
|---|---|---|
| S | Chuỗi | Tên, mã |
| N | Số | Giá tiền theo cents |
| B | Binary | Dữ liệu bytes thích hợp |
| BOOL | Boolean | Cờ trạng thái |
| NULL | Giá trị null marker | Field tùy chọn |
| M | Map | Địa chỉ, metadata |
| L | List | Danh sách dòng hàng |
| SS, NS, BS | Set string/number/binary | Tags, tập định danh |

Ở **low-level Java SDK**, một số được đưa vào như <code>AttributeValue.builder().n("259000").build()</code>: chuỗi chữ số là cách biểu diễn số trong giao thức, không phải kiểu String của DynamoDB.

Key attribute của table/index phải là scalar kiểu **String, Number hoặc Binary**. Không dùng map/list làm primary key. Key value cũng phải tuân các ràng buộc độ dài, kiểu và không được null/rỗng trong những vị trí DynamoDB cấm. Item có giới hạn kích thước, thông thường 400 KiB, nên không dùng một item làm kho chứa lịch sử vô hạn.

### 2.3. Attribute xuất hiện không đồng nghĩa có index

Thêm <code>status = "PAID"</code> vào item không tạo index theo status. Muốn lọc đơn PAID trong một tenant với truy vấn trực tuyến ổn định, phải đánh giá access pattern và lựa chọn khóa/index phù hợp. Không thể kết luận từ việc field có mặt trong JSON rằng có thể query field đó với chi phí thấp.

## 3. Simple primary key: chỉ có partition key

Một table đơn giản:

~~~text
Table: ProductById
Partition key: productId (String)
Sort key: Không có
~~~

Các items:

~~~json
{"productId":"P-101","name":"Keyboard"}
{"productId":"P-102","name":"Monitor"}
{"productId":"P-103","name":"Mouse"}
~~~

Với **simple primary key**, mỗi giá trị partition key xác định **nhiều nhất một item** trong table. Hai lệnh PutItem có cùng <code>productId="P-101"</code> sẽ không tạo hai items riêng; một PutItem không condition có thể thay toàn bộ item trước đó.

Khi cần “lấy Product theo ID”, simple key rất phù hợp. Khi cần “lấy lịch sử thay đổi của Product theo timestamp”, key chỉ có productId không lưu được nhiều row lịch sử cùng ID: phải đổi mô hình, dùng sort key hoặc table khác.

### 3.1. Khóa và ranh giới tenant

Nếu <code>productId</code> chỉ duy nhất **trong mỗi tenant**, dùng productId trần làm khóa có thể gây va chạm giữa tenants. Một lựa chọn là mã hóa composite business identity vào key string:

~~~text
PK = TENANT#tenant-a#PRODUCT#P-101
PK = TENANT#tenant-b#PRODUCT#P-101
~~~

Đây vẫn là **simple key ở DynamoDB** nếu table chỉ có attribute PK; bản thân string chứa nhiều thành phần không tự biến nó thành composite DynamoDB primary key. Cần phân biệt “mã hóa nhiều business fields vào một key” với “table có PK và SK”.

### 3.2. Condition để ngăn ghi đè không chủ ý

Một PutItem không có condition là thao tác thay item theo key. Nếu API yêu cầu insert-only, sử dụng condition expression thích hợp để lệnh thất bại khi item đã tồn tại. Không kiểm tra bằng GetItem rồi PutItem không điều kiện vì hai writer có thể cùng thấy chưa tồn tại và ghi đè nhau.

## 4. Composite primary key: partition key và sort key

Table với khóa ghép:

~~~text
Table: CustomerOrders
Partition key (HASH): PK, String
Sort key (RANGE):     SK, String

Identity của item: (PK, SK)
~~~

Ví dụ:

~~~text
PK = TENANT#tenant-a#CUSTOMER#cust-01
SK = ORDER#2026-11-29T08:00:00.000Z#ord-101

PK = TENANT#tenant-a#CUSTOMER#cust-01
SK = ORDER#2026-11-29T08:30:00.000Z#ord-102

PK = TENANT#tenant-a#CUSTOMER#cust-02
SK = ORDER#2026-11-29T08:15:00.000Z#ord-201
~~~

Trong composite primary key:

- Nhiều items **cùng PK** được phép tồn tại nếu **SK khác nhau**.
- Cặp <code>(PK,SK)</code> xác định nhiều nhất một item.
- SK có thể giống nhau ở **những PK khác nhau**.
- SK giúp Query lấy các items của một PK theo thứ tự và khoảng giá trị.

| PK | SK | Có thể cùng tồn tại với A/001? |
|---|---|---|
| A | 001 | Chính là một item A/001 |
| A | 002 | Có, SK khác |
| B | 001 | Có, PK khác |
| A | 001 lần nữa | Không sinh một item thứ hai |

**Cẩn thận:** Composite primary key DynamoDB là một thuộc tính HASH và một thuộc tính RANGE. Nó không đồng nghĩa <code>PRIMARY KEY ((a,b),c)</code> của Cassandra dù ứng dụng có thể mã hóa nhiều thành phần business vào PK.

### 4.1. Sort key là định danh bổ sung, không chỉ để ORDER BY

Nếu cùng một khách tạo hai đơn trong cùng mili giây, SK chỉ chứa thời gian sẽ **trùng** và có nguy cơ ghi đè. Nên thêm stable orderId:

~~~text
SK = ORDER#2026-11-29T08:30:00.000Z#ord-102
~~~

Khi retry sự kiện, giữ nguyên occurredAt/orderId để tính lại đúng SK. Không lấy thời điểm **consumer xử lý** làm SK nếu cùng một sự kiện có thể replay vào ngày khác.

### 4.2. Không thể sửa key như property thông thường

Khi muốn “đổi PK” hoặc “đổi SK” của item, không thể cập nhật trực tiếp primary-key attribute bằng UpdateItem như field regular. Thường phải ghi item mới dưới key mới, xóa item cũ theo quy trình có kiểm soát, hoặc thiết kế key từ các trường bất biến. Nếu hai bước cần cùng atomicity trong DynamoDB, cân nhắc transaction của DynamoDB theo giới hạn dịch vụ và item ownership.

## 5. Partition key: định tuyến logic và nguy cơ hot key

DynamoDB dùng giá trị partition key làm đầu vào của cơ chế hashing và tổ chức dữ liệu nội bộ. Một Query với <code>PK = một giá trị cụ thể</code> truy cập **item collection** có logical key đó. Sort key quyết định các items nào trong collection được lấy và thứ tự trả.

~~~mermaid
flowchart TD
    A["PK cụ thể"] --> B["Hash và routing"]
    B --> C["DynamoDB physical partitions"]
    C --> D["Item collection cùng PK"]
    D --> E["Lọc/đọc theo SK"]
~~~

Sơ đồ chỉ mô tả đường truy cập logic. DynamoDB có thể tự chia/tái tổ chức physical partitions và áp dụng adaptive capacity trong những điều kiện thích hợp. Không tuyên bố cứng rằng một logical PK luôn tương ứng **đúng một physical partition** hoặc không bao giờ được split.

### 5.1. Vì sao PK = tenantId đơn lẻ thường thiếu?

Nếu table lưu mọi Order của một tenant dưới:

~~~text
PK = TENANT#tenant-a
SK = ORDER#timestamp#id
~~~

thì một tenant lớn có thể chứa hàng triệu items và phát rất nhiều traffic vào cùng logical key. Hơn nữa, query “đơn của customer cust-01” thiếu key customer, phải filter sau khi đọc nhiều Orders hoặc xây index khác.

Một thiết kế có thể phù hợp hơn:

~~~text
PK = TENANT#tenant-a#CUSTOMER#cust-01
SK = ORDER#timestamp#id
~~~

Mỗi customer có collection riêng; Query lịch sử khách sử dụng PK từ context rồi sort/range trên SK.

### 5.2. Phân bố hash không xóa được hotspot

Nếu một customer cực nóng gửi hàng chục nghìn writes mỗi giây, những requests vẫn tập trung vào logical PK của customer đó. DynamoDB có cơ chế quản lý capacity/adaptive nhưng vẫn có giới hạn và throttling theo key/index/partition, đặc biệt khi truy cập không đều hoặc sort keys tạo tập nóng liên tục.

Cần theo dõi hot key, throttling, p95/p99, ConsumedCapacity và workload thực. Không chỉ đổi billing sang on-demand rồi coi mọi hot-key bottleneck đã hết.

### 5.3. Write sharding là trade-off

Ví dụ thêm shard vào PK:

~~~text
TENANT#tenant-a#CUSTOMER#cust-01#SHARD#00
TENANT#tenant-a#CUSTOMER#cust-01#SHARD#01
TENANT#tenant-a#CUSTOMER#cust-01#SHARD#02
TENANT#tenant-a#CUSTOMER#cust-01#SHARD#03
~~~

Có thể tính shard từ hash stable eventId modulo số shards. Với retry, cùng event phải giữ cùng shard. **Đổi lại:** đọc 30 sự kiện mới nhất phải Query nhiều shard và merge-sort; API cursor cần chứa vị trí các shards. Không shard khi chưa đo vì có thể biến một read đơn giản thành fan-out tốn kém.

### 5.4. Partition key không tự là authorization

Tenant nằm trong PK giúp tránh collision logic giữa các tenant, nhưng **không tự ngăn một IAM principal hoặc API code đọc PK của tenant khác**. Server Java phải lấy tenant từ identity đã xác thực, kiểm soát quyền và có IAM/resource policies phù hợp. Không tin <code>tenantId</code> do caller tự chọn là dữ liệu phân quyền hợp lệ.

## 6. Sort key: thứ tự, prefix và phạm vi

Với item collection một customer:

~~~text
PK = TENANT#tenant-a#CUSTOMER#cust-01

SK = ORDER#2026-11-01T09:00:00.000Z#ord-100
SK = ORDER#2026-11-15T12:30:00.000Z#ord-101
SK = ORDER#2026-11-29T08:30:00.000Z#ord-102
~~~

DynamoDB sắp Query results theo SK; <code>ScanIndexForward=true</code> theo chiều tăng, <code>false</code> theo chiều giảm. Nếu sort key dạng string có timestamp UTC chuẩn hóa, đảo chiều giúp lấy newest-first.

### 6.1. String và Number không có thứ tự giống nhau

| Loại SK | Thứ tự | Cần lưu ý |
|---|---|---|
| String | Lexicographic theo biểu diễn UTF-8/bytes | Chuỗi 10 có thể đứng trước chuỗi 2 |
| Number | Theo giá trị số | Không stringify tùy tiện |
| Binary | Theo byte order | Không dùng locale collation |
| ISO timestamp string chuẩn UTC | Tương ứng thời gian khi format đồng nhất | Timezone, padding và precision phải chuẩn |

Ví dụ các chuỗi <code>2026-11-29T08:30:00Z</code> và <code>2026-11-29T08:30:00.000Z</code> có thể chỉ cùng thời điểm nhưng **khác lexicographic key**. Chọn định dạng cố định, có milliseconds và UTC, rồi test round-trip. Không trộn format giữa nhiều Java services.

### 6.2. Điều kiện trên sort key

Sau khi cung cấp PK equality, Query có thể thêm điều kiện SK được hỗ trợ:

- Bằng một giá trị cụ thể.
- So sánh lớn/nhỏ hơn hoặc bằng.
- <code>BETWEEN</code> hai giá trị.
- <code>begins_with</code> cho kiểu SK thích hợp.

Với SK <code>ORDER#yyyy-MM-dd...#orderId</code>, prefix <code>ORDER#2026-11</code> có thể chọn đơn trong tháng 11 **nếu tất cả writers tuân theo cùng encoding**.

Một điều kiện <code>begins_with(SK, 'ORDER#')</code> không phải phép tìm substring ở bất kỳ vị trí nào, và không tạo index cho regular field.

### 6.3. Prefix nhiều entity types trong một table

~~~text
PK = TENANT#tenant-a#CUSTOMER#cust-01
SK = PROFILE
SK = SETTINGS#NOTIFICATIONS
SK = ORDER#2026-11-01T09:00:00.000Z#ord-100
SK = ORDER#2026-11-29T08:30:00.000Z#ord-102
~~~

Cùng PK có thể lưu profile và related orders bằng nhiều prefixes. Đây là một building block của **single-table design**; không bắt buộc mọi DynamoDB table phải như vậy. Phải có quy ước namespace, delimiter, escaped IDs, schema version và migration để không gây collision.

### 6.4. Không có global sort theo SK

Query **một PK** có SK order; không thể dùng trực tiếp một Query trên mọi customer để trả “top 20 đơn mới nhất toàn tenant” chỉ vì mọi item có SK chứa timestamp. Phải xây đường đọc riêng (chẳng hạn GSI tenant+time với sharding nếu cần, summary table hoặc pipeline analytics), đồng thời tính đến hotspot.

## 7. Thiết kế table từ access patterns

Trước khi tạo bảng, lập ma trận:

| Use case | Input | Kết quả |
|---|---|---|
| UC1: Order theo ID | tenantId, orderId | Một Order |
| UC2: Orders mới nhất của Customer | tenantId, customerId | Top 30 theo createdAt |
| UC3: Orders theo ngày/tháng | tenantId, customerId, time window | Dải items |
| UC4: Đơn PAID của tenant | tenantId, status, date | Danh sách/dashboard |
| UC5: Lịch sử sự kiện của Order | tenantId, orderId | Danh sách theo thời gian |

### 7.1. Thiết kế A: CustomerOrders

~~~text
Table CustomerOrders
PK = TENANT#t#CUSTOMER#c
SK = ORDER#createdAt#orderId
~~~

UC2 và UC3 có đường Query một PK rõ ràng, order theo SK. UC1 **không đủ thông tin khóa** nếu chỉ biết orderId; cần lookup index/table hoặc input bổ sung như customerId và createdAt. Không dùng Scan toàn bảng để tìm orderId ở production quy mô lớn.

### 7.2. Thiết kế B: Orders có GSI theo Customer

~~~text
Base table Orders
PK = TENANT#t#ORDER#orderId
Không có SK

GSI CustomerCreatedAt
GSI_PK = TENANT#t#CUSTOMER#customerId
GSI_SK = CREATED#createdAt#ORDER#orderId
~~~

UC1 GetItem trên base key. UC2/UC3 Query trên GSI. **Trade-off:** GSI có chi phí write/storage, và GSI reads là eventual consistency; ngay sau PutItem base table, GSI có thể chưa phản ánh item. Nếu UI đòi read-your-write ngay cho lịch sử, phải chọn contract hoặc thiết kế khác.

### 7.3. Thiết kế C: ghi hai access-path items

~~~text
PK = TENANT#t#ORDER#id
SK = META

PK = TENANT#t#CUSTOMER#customerId
SK = ORDER#createdAt#id
~~~

Một item chứa chi tiết theo order ID, một item là projection để liệt kê theo customer. Cùng nằm trong một table **không làm một item tự xuất hiện ở hai PK**; Java phải ghi đúng hai items và có chiến lược giao dịch/replay khi lỗi giữa chừng.

DynamoDB có transaction APIs trong phạm vi được hỗ trợ, nhưng chúng không biến mọi dual-write sang MongoDB/Redis/Cassandra/Neo4j thành atomic. Nếu chỉ dùng read model có thể dựng lại, cần event IDs, reconciliation và metrics lag.

### 7.4. Chọn thiết kế nào?

- UC1 chiếm phần lớn traffic; UC2 chấp nhận eventual → cân nhắc B.
- UC2/UC3 chủ đạo; caller có customer/time → A có thể đơn giản.
- Cần cả lookup trực tiếp và timeline mạnh với ownership rõ → C hoặc các bảng chuyên biệt, đánh đổi write amplification.
- UC4 là query chiến lược khác → thiết kế thêm index/summarization, không tự thêm FilterExpression lên query UC2 rồi cho rằng chi phí thấp.

Quyết định key dựa trên **hình dạng truy vấn, phân bố tải, consistency yêu cầu, chi phí và khả năng xử lý lỗi**, không dựa trên việc schema nào giống class Java nhất.

## 8. Tạo bảng có partition key và sort key

Ví dụ dùng AWS CLI để tạo table <code>CustomerOrders</code> với cả PK và SK, chế độ capacity on-demand:

~~~bash
aws dynamodb create-table \
  --table-name CustomerOrders \
  --attribute-definitions \
    AttributeName=PK,AttributeType=S \
    AttributeName=SK,AttributeType=S \
  --key-schema \
    AttributeName=PK,KeyType=HASH \
    AttributeName=SK,KeyType=RANGE \
  --billing-mode PAY_PER_REQUEST
~~~

Trong DynamoDB API/CLI:

- <code>HASH</code> chỉ **partition key**.
- <code>RANGE</code> chỉ **sort key**.
- <code>AttributeDefinitions</code> trong create-table tập trung vào các attributes dùng làm key của table/index; không phải khai báo tất cả non-key properties như CREATE TABLE trong SQL.
- <code>PAY_PER_REQUEST</code> là chế độ on-demand, khác provisioned capacity. Nó giúp quản lý capacity theo mô hình dịch vụ nhưng không bảo đảm bất kỳ hot key nào có throughput vô hạn.

Đây là ví dụ chạy trên AWS account/test environment đã chọn. Không chạy tự động trong HTTP handler; quản lý schema bằng infrastructure-as-code/migration có quyền hạn rõ, region/account và cleanup policy.

### 8.1. Thêm item theo key

~~~bash
aws dynamodb put-item \
  --table-name CustomerOrders \
  --item '{
    "PK":{"S":"TENANT#tenant-a#CUSTOMER#cust-01"},
    "SK":{"S":"ORDER#2026-11-29T08:30:00.000Z#ord-102"},
    "orderId":{"S":"ord-102"},
    "status":{"S":"PAID"},
    "totalCents":{"N":"259000"}
  }'
~~~

Nếu key chưa có, item được tạo. Nếu cùng key đã có, PutItem không condition có thể thay thế toàn bộ item. Không nhầm lệnh PutItem với <code>UpdateItem</code>, vốn sửa các attributes được chỉ định trên item theo semantics riêng.

### 8.2. Schema tối thiểu không thay schema nghiệp vụ

Dù table chỉ cần AttributeDefinitions của PK/SK, code Java vẫn phải validate:

- tenantId, customerId, orderId không null/không trống.
- Timestamp cùng timezone/precision/format.
- totalCents là số nguyên không overflow; status thuộc tập giá trị hợp lệ.
- Key lengths và payload sizes đáp ứng giới hạn DynamoDB.
- Dữ liệu nhạy cảm được phân quyền, mã hóa và không xuất hiện tùy tiện trong key/log.

### 8.3. Không đổi khóa chính tại chỗ

Table đã tạo với simple key không thể được “thêm SK” bằng một ALTER TABLE tương đương quan hệ để mọi item cũ tự chuyển sang composite key. Thay primary-key design thường cần table mới, migration/backfill, dual-read/write hoặc replay event và kế hoạch cutover. Đó là lý do quyết định access pattern trước khi tạo table rất quan trọng.

## 9. GetItem: đọc khi biết đầy đủ primary key

Với composite-key table, muốn lấy đúng một item thì phải cung cấp **cả PK và SK**.

~~~json
{
  "TableName": "CustomerOrders",
  "Key": {
    "PK": {"S": "TENANT#tenant-a#CUSTOMER#cust-01"},
    "SK": {"S": "ORDER#2026-11-29T08:30:00.000Z#ord-102"}
  }
}
~~~

Đây là ví dụ cấu trúc request GetItem, không phải cú pháp lệnh Java. Nếu chỉ biết <code>orderId="ord-102"</code> mà không thể xác định PK/SK, không nên tự tạo GetItem thiếu khóa và mong DynamoDB tìm trên toàn table.

### 9.1. Read result: không thấy khác lỗi network

- Item tồn tại, request thành công → nhận các attributes trả về.
- Không có item ứng với key, request thành công → item vắng mặt.
- Access denied, request timeout, throttling hoặc lỗi dịch vụ → phải xử lý exception đúng loại.

Không biến mọi exception thành “order không tồn tại”. Với nhiều người dùng, cũng không tiết lộ rằng order ID thuộc tenant khác nếu quyền không cho phép.

### 9.2. ProjectionExpression

Nếu endpoint chỉ cần status và total:

~~~text
ProjectionExpression = orderId, #status, totalCents
ExpressionAttributeNames = {"#status": "status"}
~~~

Projection giới hạn attributes trả về, giảm payload và chi phí deserialize. Với GetItem, dung lượng đọc được tính theo quy tắc capacity của DynamoDB cho item, **không mặc định projection nhỏ làm giảm read capacity charge** như một dạng index covering SQL. Đo payload và capacity riêng.

### 9.3. Strongly consistent GetItem

GetItem trên base table có thể chọn <code>ConsistentRead=true</code> khi use case cần strong read trong các điều kiện được DynamoDB hỗ trợ. Eventual read có chi phí/độ trễ khác. Chọn consistency theo contract, không bật strong read cho mọi GET chỉ vì nghe “an toàn hơn”.

## 10. Query: equality của partition key và điều kiện sort key

DynamoDB <code>Query</code> không diễn đạt một WHERE SQL tùy ý. Đường đọc chủ đạo cần một điều kiện **equality trên partition key của table hoặc index đang query**. Có thể thêm điều kiện cho sort key nếu có.

Ví dụ lấy 30 đơn mới nhất của cust-01:

~~~json
{
  "TableName": "CustomerOrders",
  "KeyConditionExpression": "#pk = :pk AND begins_with(#sk, :prefix)",
  "ExpressionAttributeNames": {
    "#pk": "PK",
    "#sk": "SK"
  },
  "ExpressionAttributeValues": {
    ":pk": {"S": "TENANT#tenant-a#CUSTOMER#cust-01"},
    ":prefix": {"S": "ORDER#"}
  },
  "ScanIndexForward": false,
  "Limit": 30
}
~~~

Ví dụ này minh họa shape của Query API. Điều kiện:

1. <code>PK = :pk</code> chọn một item collection.
2. <code>begins_with(SK,"ORDER#")</code> chỉ lấy item types Orders.
3. <code>ScanIndexForward=false</code> duyệt thứ tự SK giảm dần.
4. <code>Limit=30</code> giới hạn **số items được DynamoDB đánh giá trong trang**, không phải cam kết luôn có 30 orders trả ra dưới mọi filter/pagination.

### 10.1. KeyConditionExpression hỗ trợ gì?

| Phần | Điều kiện | Mục tiêu |
|---|---|---|
| Partition key | Bằng một giá trị cụ thể | Chọn một logical item collection |
| Sort key | Equality | Một SK cụ thể trong PK |
| Sort key | So sánh lớn/nhỏ | Dải khóa |
| Sort key | BETWEEN | Khoảng đóng theo thứ tự SK |
| Sort key | begins_with | Nhóm prefix String/Binary thích hợp |

Không đặt OR qua nhiều partition keys trong một Query rồi mong nó hành xử như một truy vấn duy nhất trên toàn table. Nếu có danh sách các keys chính xác, có thể dùng BatchGetItem hoặc nhiều Query có kiểm soát tùy dữ liệu và API contract. Mỗi cách có pagination/throughput/unprocessed keys riêng.

### 10.2. Query tháng theo prefix

Nếu SK luôn theo:

~~~text
ORDER#2026-11-29T08:30:00.000Z#ord-102
~~~

thì:

~~~text
PK = TENANT#tenant-a#CUSTOMER#cust-01
begins_with(SK, "ORDER#2026-11")
~~~

có thể đọc các Orders của tháng 11. Đây là **prefix trên sort key đã thiết kế**; không phải filtering theo cột createdAt tùy ý. Nếu lỡ dùng hai dạng timestamp timezone khác nhau hoặc thay prefix khi migration, query sẽ bỏ sót items.

### 10.3. BETWEEN theo timestamp

Nếu muốn từ đầu ngày 2026-11-20 đến cuối 2026-11-29, có thể lựa chọn hai SK bounds dựa vào encoding đã kiểm tra. Phải xét suffix orderId, ranh giới inclusive và timezone; không tự ghép chuỗi <code>23:59:59</code> rồi bỏ sót sự kiện có milliseconds. Một pattern là khoảng nửa mở theo ngày kế tiếp, chuyển thành điều kiện so sánh thích hợp nếu CQL-like BETWEEN đóng không phản ánh đúng ranh giới.

### 10.4. Query không tự nối dữ liệu giữa PK khác nhau

Muốn tất cả Orders của tenant, partition key theo Customer có thể đòi query rất nhiều customers hoặc thiết kế GSI khác. Một Query không tự “đi khắp table rồi trả 30 mới nhất” khi không có equality PK.

## 11. KeyConditionExpression khác FilterExpression

Hai khái niệm thường bị nhầm:

- **KeyConditionExpression** dùng để xác định tập item thuộc PK và có thể giới hạn theo SK trong truy cập DynamoDB.
- **FilterExpression** loại các items sau khi DynamoDB đã đọc/đánh giá chúng theo query path; nó **không thay đổi tập key được truy cập** và thường không giảm capacity tiêu thụ chỉ bằng việc lọc bớt kết quả trả.

Giả sử hỏi “30 Orders PAID của khách” với table CustomerOrders và SK theo timestamp. Một cách:

~~~text
KeyConditionExpression:
  PK = customerKey AND begins_with(SK, "ORDER#")

FilterExpression:
  status = "PAID"
~~~

Đây có thể đọc nhiều Orders CREATED/CANCELLED rồi mới loại chúng. Nếu ít đơn PAID, 30 items được đánh giá có thể chỉ trả về 2 Orders PAID.

### 11.1. Filter không bảo đảm 30 kết quả

Với <code>Limit=30</code> và chỉ 10% Orders là PAID:

~~~text
Items được đánh giá trong trang: 30
Items còn sau filter:           3
LastEvaluatedKey:               có thể còn
~~~

Không trả “hết dữ liệu” chỉ vì số items sau filter nhỏ hơn limit. Cần tiếp tục trang cho tới khi đủ số kết quả hoặc LastEvaluatedKey rỗng, đồng thời có giới hạn số trang/capacity/deadline. Nếu filtered query quá đắt, thiết kế GSI hoặc precomputed view phù hợp.

### 11.2. FilterExpression không là nơi lọc khóa chính

Trong Query, điều kiện trên key của table/index thuộc <code>KeyConditionExpression</code>; không chuyển partition/sort key condition sang FilterExpression để cứu một Query không hợp khóa. Các restrictions cụ thể phải được đối chiếu với API; nguyên tắc quan trọng là **key predicates chọn đường truy cập, filters không thay thế key predicates**.

### 11.3. Đọc bớt attributes và chi phí

ProjectionExpression thường giảm dữ liệu trả về qua mạng. FilterExpression có thể giảm items trả về. Nhưng read capacity thường tính theo dữ liệu được đọc theo key path **trước khi filter**, với quy tắc làm tròn kích thước và consistency; vì vậy response nhỏ không đồng nghĩa operation rẻ.

## 12. Query so với Scan và BatchGetItem

| API | Input | Công việc/giới hạn |
|---|---|---|
| GetItem | Đầy đủ primary key của một item | Lookup một item |
| BatchGetItem | Danh sách keys đầy đủ | Batch lookup; cần xử lý unprocessed keys |
| Query | Equality PK, tùy chọn SK condition | Đọc items trong một key collection/index |
| Scan | Không đòi biết PK | Duyệt table/index, chi phí tăng theo dữ liệu đọc |
| TransactGetItems | Danh sách keys trong phạm vi transaction hỗ trợ | Đọc transactionally theo semantics/giới hạn dịch vụ |

### 12.1. Vì sao Scan thường nguy hiểm cho API online?

Ví dụ:

~~~text
Scan toàn CustomerOrders
Filter: orderId = "ord-102"
~~~

Nếu table có hàng triệu items, DynamoDB vẫn có thể phải đọc nhiều trang cho tới khi gặp order đó; Filter không biến nó thành key lookup. Một khách muốn xem một order không nên khiến ứng dụng quét toàn table.

Scan có use case hợp lý: export/admin bounded, migration, backfill, kiểm tra dữ liệu, analytics pipeline, hoặc tập dữ liệu nhỏ mà chi phí đã được tính. Nhưng nó cần rate limiting, parallel scan policy nếu phù hợp, pagination và khả năng tiếp tục sau lỗi. Không dùng Scan chỉ để tránh thiết kế GSI.

### 12.2. BatchGetItem không phải Query với nhiều PK

BatchGetItem yêu cầu danh sách **đầy đủ khóa**, không dùng BETWEEN/prefix trong mỗi key. Nó có thể trả unprocessed keys khi gặp giới hạn/tải; Java phải retry với bounded backoff và không mặc định thứ tự response là thứ tự keys đầu vào.

### 12.3. Không tự thêm index cho mọi query hiếm

Mỗi GSI làm tăng write amplification, storage và vận hành. Nếu một truy vấn quản trị hàng tháng chấp nhận batch scan có giới hạn, nó có thể không cần index riêng. Chọn theo tần suất, SLA, chi phí, consistency và khả năng khôi phục.

## 13. Pagination: LastEvaluatedKey, Limit và giới hạn trang

Một Query có thể trả kết quả theo **nhiều trang**. DynamoDB giới hạn khối lượng dữ liệu đọc trong một page theo giới hạn dịch vụ (thường tối đa khoảng 1 MiB dữ liệu trước khi filter) hoặc theo Limit. Nếu còn dữ liệu, response có <code>LastEvaluatedKey</code> để gọi tiếp với <code>ExclusiveStartKey</code>.

~~~mermaid
sequenceDiagram
    participant Java as Java client
    participant DB as DynamoDB
    Java->>DB: Query PK, limit, startKey trống
    DB-->>Java: Items page 1 + LastEvaluatedKey
    Java->>DB: Query cùng điều kiện + ExclusiveStartKey
    DB-->>Java: Items page 2 + LastEvaluatedKey
    Java->>DB: Query tiếp
    DB-->>Java: Items page cuối, không còn LastEvaluatedKey
~~~

### 13.1. Trang rỗng vẫn có thể chưa hết

Khi FilterExpression loại toàn bộ items trong một page, response <code>Items</code> có thể rỗng **nhưng LastEvaluatedKey vẫn tồn tại**. Không dùng điều kiện <code>items.isEmpty()</code> để kết luận “không còn dữ liệu”. Kiểm tra continuation key đúng.

### 13.2. Limit không giống pageSize của UI

Nếu UI cần 30 Orders PAID và chỉ một phần nhỏ items match filter, Java có thể phải duyệt nhiều pages để gom đủ 30. API phải có **work budget**: tối đa số pages, số items đánh giá, deadline, capacity và retry budget. Nếu không, query tưởng đơn giản có thể đốt throughput khi tenant có rất nhiều orders.

### 13.3. Cursor phải gắn với query shape

Khi expose cursor qua HTTP, nên bảo vệ integrity (ví dụ ký hoặc mã hóa token theo policy) và gắn nó với:

- table/index đang query;
- tenant và principal scope;
- PK, sort key condition/prefix;
- ScanIndexForward, filter và projection nếu cần;
- thời hạn token và schema version.

Không nhận tùy ý ExclusiveStartKey từ user rồi áp vào query của tenant khác. Không giả định cursor trả một snapshot bất biến; items có thể được thêm/xóa/sửa giữa hai pages.

### 13.4. Không dùng LastEvaluatedKey như ID nghiệp vụ

Nó là continuation token cho một query, không phải một permanent business key hay checkpoint toàn hệ có thể dùng bất kể table/index migration. Nếu ứng dụng cần xuất dữ liệu chính xác trong thời gian dài, cần một workflow chuyên biệt có checkpoint, watermark, export semantics và reconciliation.

## 14. Global Secondary Index (GSI): đường truy cập khác

Giả sử base table <code>Orders</code> định danh theo:

~~~text
Base PK = TENANT#t#ORDER#orderId
~~~

Muốn query danh sách đơn mới nhất của Customer, tạo GSI:

~~~text
GSI tên CustomerCreatedAt

GSI_PK = TENANT#tenant-a#CUSTOMER#cust-01
GSI_SK = CREATED#2026-11-29T08:30:00.000Z#ORDER#ord-102
~~~

GSI là một cấu trúc index được DynamoDB duy trì, có **partition key riêng** và sort key tùy chọn. Query GSI phải cung cấp equality của **GSI_PK**, không phải base table PK.

### 14.1. GSI không lưu mọi attribute trừ khi được project

GSI có cấu hình projection như keys-only, include selected attributes hoặc all attributes. Nếu API trả name/status/total mà GSI chưa project fields đó, cần lựa chọn: thay projection index hoặc dùng kết quả GSI để lấy chi tiết từ base table; DynamoDB không tự fetch mọi non-projected attribute từ base table trong GSI Query giống một số SQL index plans.

Thêm ALL projection tăng index storage/write cost. Keys-only có thể giảm index size nhưng tăng số lookups base table. Quyết định dựa vào query cần bao nhiêu fields và chi phí workload.

### 14.2. GSI có eventual consistency

**GSI Query không hỗ trợ strongly consistent reads.** Sau khi base table write thành công, GSI có thể chưa phản ánh item ngay. Đừng bật ConsistentRead=true trên GSI và mong DynamoDB cung cấp strong read; đây không phải tùy chọn hợp lệ.

Với API cần Order ngay sau create, GetItem trên base table với consistency phù hợp có thể là đường chính. Với danh sách Order của khách chấp nhận lag nhỏ, GSI rất hữu ích. Nếu business yêu cầu ngay lập tức hiện trong list, thiết kế data flow/consistency contract khác hoặc cân nhắc transactional projection item trên base table.

### 14.3. Sparse index

Một item chỉ có thể được đưa vào GSI nếu đủ các index key attributes với kiểu hợp lệ. Có thể tận dụng điều này để tạo **sparse GSI**: ví dụ chỉ ghi <code>PAID_GSI_PK</code> và <code>PAID_GSI_SK</code> cho các Order đã PAID. Khi trạng thái đổi khỏi PAID, xóa index-key attributes phù hợp để item không còn xuất hiện trên index sau propagation.

Sparse GSI giúp Query một tập con có ý nghĩa, nhưng thêm complexity ở write/update path và vẫn eventual. Đừng dùng status trong một String key mà mỗi lần đổi status lại quên làm sạch keys cũ.

### 14.4. Hot key cũng tồn tại trong GSI

GSI có partitioning/capacity riêng. Một GSI với <code>GSI_PK=TENANT#t#STATUS#PAID</code> cho tenant cực lớn có thể trở thành hot key. Thêm index không tự loại hotspot; có thể cần thời gian bucket/shard hoặc read model thống kê.

## 15. Local Secondary Index (LSI): cùng PK, sort key khác

LSI có cùng partition key với base table, nhưng cho phép sắp xếp/truy vấn theo **sort key khác**. Nó hữu ích khi muốn nhiều thứ tự trên cùng một item collection.

Ví dụ base table có:

~~~text
PK = TENANT#t#CUSTOMER#c
SK = ORDER#createdAt#id
~~~

Một LSI có thể có:

~~~text
PK = TENANT#t#CUSTOMER#c   (giống base)
LSI sort key = totalCents  (Number)
~~~

Khi cần query các Orders của một customer theo totalCents, LSI có thể giúp thay vì quét nhiều Orders rồi Java sort. Nhưng LSI có các ràng buộc thiết kế: thường **phải tạo cùng lúc với table**, không bổ sung tự do sau khi table đã tồn tại, và có giới hạn item collection storage khi table có LSI. Kiểm tra quotas và use case trước khi lựa chọn.

### 15.1. LSI khác GSI ở điều gì?

| Đặc điểm | GSI | LSI |
|---|---|---|
| Partition key | Có thể khác base table | Giống base table |
| Sort key | Tùy chọn riêng | Khác sort key của base table |
| Tạo sau khi table tồn tại | Có thể theo API/quy trình hỗ trợ | Thường phải có lúc tạo table |
| Strong-consistent read | Không hỗ trợ | Có thể hỗ trợ theo phạm vi DynamoDB |
| Cân nhắc chi phí | Storage/write index, capacity | Storage/read/write và item collection constraints |
| Use case | Thêm access pattern theo khóa phân vùng khác | Sort/truy vấn khác bên trong cùng PK |

LSI không giải quyết use case “tìm Order theo orderId khi không biết customerId” nếu base PK là Customer. Vì LSI **cùng PK**, query LSI vẫn cần customer PK. Với lookup bằng orderId có thể cần GSI, table bổ sung hoặc thiết kế lại base primary key.

### 15.2. LSI và item collection lớn

Khi table có LSI, DynamoDB áp dụng giới hạn kích thước item collection cho cùng partition-key value. Một PK kiểu tenant-only hoặc một customer siêu nhiều history có thể tăng vượt giới hạn. Không chọn LSI để né trách nhiệm partition key cardinality và retention.

### 15.3. Index không phải một bảng nghiệp vụ độc lập

GSI/LSI do DynamoDB duy trì từ base items, không phải nơi Java nên ghi độc lập bằng PutItem. Nếu cần workflow với uniqueness riêng của alternate business key, GSI không tự cung cấp unique constraint trên GSI_PK; phải thiết kế conditional write/lock item hoặc transaction ở base table.

## 16. AWS SDK for Java 2.x: tạo DynamoDbClient đúng vòng đời

Với Java, một đường truy cập phổ biến là **AWS SDK for Java v2**, đặc biệt module <code>software.amazon.awssdk:dynamodb</code>. Dependency Maven có thể khai báo sau khi dự án đã chọn BOM/phiên bản SDK phù hợp:

~~~xml
<dependency>
  <groupId>software.amazon.awssdk</groupId>
  <artifactId>dynamodb</artifactId>
</dependency>
~~~

Gradle:

~~~groovy
dependencies {
    implementation("software.amazon.awssdk:dynamodb")
}
~~~

Version cụ thể của AWS SDK phải được quản lý bởi BOM hoặc dependency management trong dự án; không copy một version cố định từ bài học rồi coi đó là phiên bản mới nhất. Cần kiểm tra JDK, HTTP client, retry behavior, AWS region, IAM và endpoint trong deployment thật.

### 16.1. Client dùng chung, không tạo mỗi HTTP request

~~~java
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

public class DynamoDbHello {
    public static void main(String[] args) {
        try (DynamoDbClient client = DynamoDbClient.builder()
                .region(Region.AP_SOUTHEAST_1)
                .build()) {

            client.listTables().tableNames().forEach(
                    System.out::println);
        }
    }
}
~~~

Đây chỉ là ví dụ client kết nối AWS Region được chọn. SDK sử dụng credentials provider chain phù hợp với môi trường (profile, IAM role hoặc những nguồn credentials được cấu hình); không hard-code access key/secret key vào code. <code>DynamoDbClient</code> đồng bộ có thể được chia sẻ theo lifecycle ứng dụng; mỗi call tạo request object độc lập.

**Không** mở và đóng một DynamoDbClient trong từng HTTP request. Làm vậy tăng chi phí HTTP connections, discovery/credentials, resource ownership và tail latency. Trong Spring, thường inject singleton bean và để container đóng client lúc shutdown.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

@Configuration
public class DynamoDbConfiguration {

    @Bean(destroyMethod = "close")
    DynamoDbClient dynamoDbClient() {
        return DynamoDbClient.builder()
                .region(Region.AP_SOUTHEAST_1)
                .build();
    }
}
~~~

Nếu Spring/AWS integration của dự án đã tạo client bean, tránh tạo thêm bean trùng không chủ đích. Production nên externalize Region, credential policy, timeouts, endpoint, retry settings và logging.

### 16.2. DynamoDbClient và DynamoDbAsyncClient

<code>DynamoDbClient</code> có API đồng bộ phù hợp Spring MVC/worker blocking. <code>DynamoDbAsyncClient</code> trả future/asynchronous results và có lifetime/resources riêng; không tự biến một handler thành non-blocking nếu handler vẫn gọi <code>join()</code> trên event loop. Chọn API theo request model và giới hạn in-flight operations, không chỉ theo lời quảng cáo hiệu năng.

## 17. Java PutItem: tạo item với PK và SK

Ví dụ helper tạo String/Number AttributeValue:

~~~java
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;

static AttributeValue s(String value) {
    return AttributeValue.builder().s(value).build();
}

static AttributeValue n(long value) {
    return AttributeValue.builder()
            .n(Long.toString(value))
            .build();
}
~~~

Dùng client đã được inject và item key ổn định:

~~~java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;
import java.util.Map;

String pk = "TENANT#tenant-a#CUSTOMER#cust-01";
String sk = "ORDER#2026-11-29T08:30:00.000Z#ord-102";

PutItemRequest request = PutItemRequest.builder()
        .tableName("CustomerOrders")
        .item(Map.of(
                "PK", s(pk),
                "SK", s(sk),
                "orderId", s("ord-102"),
                "status", s("PAID"),
                "totalCents", n(259000L)))
        .returnConsumedCapacity(
                ReturnConsumedCapacity.TOTAL)
        .build();

client.putItem(request);
~~~

Tính PK/SK phải do một hàm có hợp đồng ổn định: nhận tenant/customer từ ngữ cảnh đáng tin, createdAt/event ID từ nguồn; không randomize lại sort key trong retry. Không sử dụng <code>Map.of</code> với null values hoặc dựa vào object <code>Optional</code> chưa chuyển thành AttributeValue thích hợp.

### 17.1. PutItem không condition có thể thay thế item hiện tại

Lần đầu PutItem tạo item. Lần hai cùng PK/SK có thể **thay item** với attributes do request mới cung cấp, làm mất những properties cũ không nằm trong request.

Nếu muốn **chèn chỉ khi chưa tồn tại**, dùng condition expression:

~~~java
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;

PutItemRequest insertOnly = PutItemRequest.builder()
        .tableName("CustomerOrders")
        .item(itemAttributes)
        .conditionExpression("attribute_not_exists(PK)")
        .build();
~~~

Với table composite-key, condition được đánh giá trên item **có cùng full key (PK,SK)**, không phải mọi item có cùng PK. Vì vậy <code>attribute_not_exists(PK)</code> ở conditional PutItem ngăn ghi đè exact-key item, **không** ngăn chèn một Order thứ hai có cùng orderId nhưng khác SK hoặc PK.

### 17.2. ConditionalCheckFailedException không phải network timeout

Nếu key đã tồn tại, conditional insert có thể trả <code>ConditionalCheckFailedException</code>. Đây là kết quả điều kiện không thỏa, không phải transient failure nên retry cùng command vô hạn chỉ tăng tải. Khi xử lý event replay, đọc/đối chiếu item hiện có theo stable key để quyết định đây là duplicate hợp lệ hay payload conflict.

Nếu network timeout sau write, client không thể suy ra item chưa được tạo; cần readback hoặc operation ID/idempotent scheme.

## 18. Java GetItem: tra đúng một item

~~~java
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;
import java.util.Map;

GetItemRequest req = GetItemRequest.builder()
        .tableName("CustomerOrders")
        .key(Map.of(
                "PK", s(pk),
                "SK", s(sk)))
        .consistentRead(true)
        .build();

GetItemResponse result = client.getItem(req);

if (result.item() == null || result.item().isEmpty()) {
    // Không có item ứng với full key.
} else {
    String status = result.item().get("status").s();
    long totalCents = Long.parseLong(
            result.item().get("totalCents").n());
}
~~~

Đoạn code giả định item có các fields theo schema ứng dụng. Trong code thật cần kiểm tra <code>containsKey</code>, kiểu AttributeValue và validation để tránh NullPointerException nếu field optional/legacy.

### 18.1. DTO mapping và version

Không mang <code>Map&lt;String,AttributeValue&gt;</code> ra mọi lớp nghiệp vụ nếu service có hợp đồng rõ; chuyển sang DTO. Kiểm tra item <code>schemaVersion</code> (nếu có) và field missing/null, không biến thiếu totalCents thành 0 tùy tiện. DynamoDB non-key attributes không bắt buộc có trên mọi item.

### 18.2. GetItem thất bại không có nghĩa missing

Nếu permission denied, throttling, service unavailable hoặc timeout, SDK ném exception; không chuyển mọi exception thành Optional.empty. Phân biệt:
- không tìm thấy sau response thành công;
- retryable lỗi hạ tầng;
- permanent validation/auth errors;
- unknown outcome đối với **writes**.

## 19. Java Query: key conditions, sort order và paging

Query lấy Orders của một Customer:

~~~java
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

import java.util.Map;

String customerKey = "TENANT#tenant-a#CUSTOMER#cust-01";

QueryRequest query = QueryRequest.builder()
        .tableName("CustomerOrders")
        .keyConditionExpression(
                "#pk = :pk AND begins_with(#sk, :prefix)")
        .expressionAttributeNames(Map.of(
                "#pk", "PK",
                "#sk", "SK"))
        .expressionAttributeValues(Map.of(
                ":pk", s(customerKey),
                ":prefix", s("ORDER#")))
        .scanIndexForward(false)
        .limit(30)
        .build();

QueryResponse page = client.query(query);
for (Map<String, AttributeValue> item : page.items()) {
    System.out.println(
            item.get("orderId").s());
}
~~~

Các alias <code>#pk</code>/<code>#sk</code> là names, <code>:pk</code>/<code>:prefix</code> là values. Đừng ghép trực tiếp customerId hoặc prefix do người dùng nhập vào expression text. Với dynamic query pattern, dùng whitelist operator và tên attribute.

### 19.1. Một vòng lặp qua toàn bộ pages

~~~java
Map<String, AttributeValue> lastKey = Map.of();
int pages = 0;
int maxPages = 10;

do {
    QueryRequest next = lastKey.isEmpty()
            ? query
            : query.toBuilder()
                    .exclusiveStartKey(lastKey)
                    .build();

    QueryResponse response = client.query(next);

    for (Map<String, AttributeValue> item : response.items()) {
        // Map item sang DTO hoặc stream ra consumer.
    }

    lastKey = response.lastEvaluatedKey();
    pages++;

} while (lastKey != null
        && !lastKey.isEmpty()
        && pages < maxPages);
~~~

Đây là minh họa bounded pagination: nếu còn LastEvaluatedKey khi hết maxPages, kết quả **chưa đầy đủ**, ứng dụng phải trả cursor hoặc trạng thái incomplete theo hợp đồng. Không âm thầm coi 10 pages là toàn bộ data.

### 19.2. Kết quả rỗng không tự kết thúc query

Khi FilterExpression có mặt, một page không có items nhưng vẫn có LastEvaluatedKey. Điều kiện kết thúc phải dựa vào continuation key, deadline/capacity budget, không chỉ <code>response.items().isEmpty()</code>.

### 19.3. Query trên GSI

Muốn query index:

~~~java
QueryRequest onIndex = QueryRequest.builder()
        .tableName("Orders")
        .indexName("CustomerCreatedAt")
        .keyConditionExpression(
                "#gpk = :gpk AND begins_with(#gsk, :prefix)")
        .expressionAttributeNames(Map.of(
                "#gpk", "GSI_PK",
                "#gsk", "GSI_SK"))
        .expressionAttributeValues(Map.of(
                ":gpk", s(customerKey),
                ":prefix", s("CREATED#")))
        .scanIndexForward(false)
        .limit(30)
        .build();
~~~

Không đặt <code>consistentRead(true)</code> trên GSI vì GSI không hỗ trợ strongly consistent reads. Projection của GSI phải chứa những attributes API thực sự cần hoặc cần thêm base table lookups.

## 20. Enhanced Client: mapping POJO vào keys

AWS SDK for Java v2 có **DynamoDB Enhanced Client**, giúp map Java bean sang item mà không viết mọi AttributeValue bằng tay. Cần module riêng:

~~~xml
<dependency>
  <groupId>software.amazon.awssdk</groupId>
  <artifactId>dynamodb-enhanced</artifactId>
</dependency>
~~~

Ví dụ bean đơn giản (mỗi public class thuộc file Java riêng):

~~~java
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbBean;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbPartitionKey;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbSortKey;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbAttribute;

@DynamoDbBean
public class CustomerOrderItem {
    private String pk;
    private String sk;
    private String orderId;
    private String status;
    private Long totalCents;

    @DynamoDbPartitionKey
    @DynamoDbAttribute("PK")
    public String getPk() { return pk; }
    public void setPk(String value) { pk = value; }

    @DynamoDbSortKey
    @DynamoDbAttribute("SK")
    public String getSk() { return sk; }
    public void setSk(String value) { sk = value; }

    public String getOrderId() { return orderId; }
    public void setOrderId(String value) { orderId = value; }

    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }

    public Long getTotalCents() { return totalCents; }
    public void setTotalCents(Long value) { totalCents = value; }
}
~~~

Tạo Enhanced Client và table reference:

~~~java
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbEnhancedClient;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.TableSchema;

DynamoDbEnhancedClient enhanced =
        DynamoDbEnhancedClient.builder()
                .dynamoDbClient(client)
                .build();

DynamoDbTable<CustomerOrderItem> table =
        enhanced.table(
                "CustomerOrders",
                TableSchema.fromBean(CustomerOrderItem.class));
~~~

Đọc item có full key:

~~~java
import software.amazon.awssdk.enhanced.dynamodb.Key;

CustomerOrderItem order = table.getItem(
        Key.builder()
                .partitionValue(pk)
                .sortValue(sk)
                .build());
~~~

Để query:

~~~java
import software.amazon.awssdk.enhanced.dynamodb.model.QueryConditional;
import software.amazon.awssdk.enhanced.dynamodb.model.QueryEnhancedRequest;

QueryEnhancedRequest request =
        QueryEnhancedRequest.builder()
                .queryConditional(QueryConditional.sortBeginsWith(
                        Key.builder()
                                .partitionValue(customerKey)
                                .sortValue("ORDER#")
                                .build()))
                .scanIndexForward(false)
                .limit(30)
                .build();

for (CustomerOrderItem row : table.query(request).items()) {
    System.out.println(row.getOrderId());
}
~~~

Enhanced Client đơn giản hóa mapping nhưng **không đổi ngữ nghĩa DynamoDB**: GetItem vẫn cần full key, Query cần PK equality, GSI vẫn eventual, paging/RCU/hot key vẫn cần thiết kế đúng. Không nên đưa mọi business invariant vào annotations rồi bỏ validation/authorization.

### 20.1. POJO và attribute names không đồng nhất

Trong ví dụ Java, field <code>pk</code> ánh xạ tới DynamoDB attribute <code>PK</code>. Thiếu <code>@DynamoDbAttribute("PK")</code> có thể khiến table schema dùng tên khác với table thật. Phải test mapped item có chính xác key names và types, không chỉ assert một object Java tồn tại.

### 20.2. Enhanced Client cũng có conditional writes

Các APIs enhanced có cách cung cấp condition expressions và version extensions theo phiên bản. Nhưng một phương thức putItem đơn giản vẫn có thể thay item hiện tại. Đừng suy “Enhanced” nghĩa automatically insert-only hoặc optimistic-locking; phải cấu hình/test contract rõ.

## 21. Khóa bất biến, conditional update và optimistic locking

### 21.1. UpdateItem sửa field không phải primary key

Nếu Order đã tồn tại và chỉ đổi status, dùng <code>UpdateItem</code> để sửa những fields cần thiết thay vì PutItem full replacement.

~~~java
import software.amazon.awssdk.services.dynamodb.model.UpdateItemRequest;
import software.amazon.awssdk.services.dynamodb.model.ReturnValue;

UpdateItemRequest update = UpdateItemRequest.builder()
        .tableName("CustomerOrders")
        .key(Map.of(
                "PK", s(pk),
                "SK", s(sk)))
        .updateExpression(
                "SET #st = :newStatus, #ver = :nextVersion")
        .conditionExpression(
                "attribute_exists(PK) AND #ver = :expectedVersion")
        .expressionAttributeNames(Map.of(
                "#st", "status",
                "#ver", "version"))
        .expressionAttributeValues(Map.of(
                ":newStatus", s("PAID"),
                ":expectedVersion", n(7L),
                ":nextVersion", n(8L)))
        .returnValues(ReturnValue.ALL_NEW)
        .build();

client.updateItem(update);
~~~

Nếu current version khác 7, condition không thỏa và operation không áp dụng. Nếu current item không có version, cần migration/contract cho initial value. Cập nhật version có điều kiện trên **một item** giúp tránh một dạng lost update mà không cần GetItem rồi PutItem vô điều kiện.

### 21.2. ConditionalCheckFailed không phân biệt mọi nguyên nhân

Nếu condition gồm <code>attribute_exists(PK)</code>, version và status, lỗi điều kiện không thỏa có thể do item không tồn tại, version stale hoặc status khác. Không suy từ cùng một exception rằng “order không tồn tại” rồi tiết lộ thông tin ngoài tenant; API phải map lỗi phù hợp và đối soát khi cần.

### 21.3. Idempotency khác optimistic version

Version check ngăn nhiều writer áp dụng những state transitions dựa trên cùng snapshot. Idempotency key ngăn cùng một command logic bị áp dụng lại sau timeout. Một lệnh <code>ADD viewCount :one</code> hay increment trên item có thể atomic nhưng **không idempotent** nếu retry hai lần.

Nếu event consumer xử lý lại <code>OrderPaid(eventId=e1)</code>, cần stable eventId, event version/condition, hoặc dedupe record riêng để không lặp những effect cần một lần, thay vì chỉ tin vào SDK retry.

## 22. Transaction trong DynamoDB không phải transaction đa kho

DynamoDB có các APIs như <code>TransactWriteItems</code> và <code>TransactGetItems</code> cho những thao tác hỗ trợ trong phạm vi dịch vụ và các giới hạn transaction. Chúng hữu ích nếu cần cập nhật atomically nhiều items DynamoDB, ví dụ:

~~~text
Put Order metadata item
Put Customer Order timeline item
ConditionCheck business key chưa tồn tại
~~~

Tuy nhiên:

- Không thể cho MongoDB, Redis, Cassandra và Neo4j tự tham gia cùng một DynamoDB transaction chỉ vì Java gọi chúng cùng method.
- DynamoDB transaction có item count/size/scope restrictions; phải kiểm tra tài liệu của dịch vụ theo thời điểm triển khai.
- Một transaction thất bại có thể do condition conflict, throttling, validation hoặc trạng thái chưa xác định sau network failure.
- Với transactional write API, cân nhắc idempotency token khi được API hỗ trợ và payload retry không thay đổi; token có thời hạn/scope theo semantics API, không phải bảo đảm exactly-once vĩnh viễn.
- Nếu DynamoDB chỉ giữ read model từ MongoDB outbox, eventual projection với replay/idempotency và reconciliation có thể phù hợp hơn một transaction chéo vốn không tồn tại.

### 22.1. PutItem rồi UpdateItem không tự là transaction

Nếu một request Put item A, request sau Update item B, giữa hai command có thể có crash hoặc timeout. Không coi chúng atomic chỉ vì dùng cùng DynamoDbClient. Nếu cần cùng commit trong DynamoDB, xem TransactWriteItems; nếu chấp nhận eventual, thiết kế retry/repair và monitor.

### 22.2. Cross-store source of truth

Nếu Order authoritative ở MongoDB và DynamoDB lưu CustomerOrders read view, xác nhận order thành công **không nên phụ thuộc** vào một dual-write “MongoDB rồi DynamoDB” không có recovery. Transactional outbox từ MongoDB và consumer DynamoDB dùng stable key/condition có thể khôi phục projection, nhưng phải giám sát lag/dead letters và thời hạn event retention.

## 23. Consistency, capacity và giới hạn chi phí

### 23.1. Eventual và strong read

| Đường đọc | Eventual | Strong |
|---|---|---|
| Base table GetItem | Có | Có theo điều kiện dịch vụ |
| Base table Query | Có | Có theo điều kiện dịch vụ |
| LSI Query | Có | Có thể có |
| GSI Query | Có | **Không hỗ trợ** |
| Global Tables cross-region | Các replica vùng khác có thể trễ | Không đồng nghĩa strong cross-region bằng một tùy chọn đọc địa phương |

Đừng tự khẳng định “mọi DynamoDB read là strong” hoặc “DynamoDB chỉ eventual”. Consistency là thuộc tính của **đường đọc, index và topology**. Nếu base table đã trả item mới nhưng GSI chưa có, đó có thể là GSI propagation lag đúng với contract.

### 23.2. On-demand vs provisioned

DynamoDB có chế độ capacity on-demand và provisioned (có thể kết hợp auto scaling theo cấu hình). Chi phí và throttling chịu ảnh hưởng của kích thước item, tần suất requests, consistency, indexes, transactions và workload. On-demand giảm nhu cầu quản lý công suất được cấp trước nhưng không xóa mọi giới hạn service/quota/hot key.

### 23.3. Write amplification do indexes

Một PutItem có thể dẫn tới updates trên GSI tương ứng và tiêu thụ storage/write capacity ở index. Nếu một GSI có partition key rất nóng, writes vào base table cũng có thể gặp vấn đề liên quan index capacity/throttling. Không thêm index mà không tính chi phí và SLA ghi.

### 23.4. Đo ConsumedCapacity

Low-level SDK có <code>ReturnConsumedCapacity.TOTAL</code> hoặc mức phù hợp khi request. Theo dõi:

- Consumed read/write capacity theo operation/index.
- Throttled requests và lý do throttle.
- Latency p50/p95/p99.
- Item size/payload bytes.
- Query Count vs ScannedCount.
- LastEvaluatedKey/pagination depth.
- GSI write lag và tính kịp thời projection ở mức nghiệp vụ.

Metric <code>ScannedCount</code> trong Query biểu thị items được đánh giá trước filter trong response, không đồng nghĩa một table Scan đã chạy. Cần phân biệt cost của key query với cost của post-filter.

### 23.5. Quotas và giới hạn

Bên cạnh item size, DynamoDB có giới hạn cho key lengths, index count, requests, batch/transaction sizes và các quotas vận hành. Không hard-code một bảng số quota làm “vĩnh viễn đúng”; khi thiết kế production, kiểm tra quotas hiện hành của AWS và giới hạn áp cho account/Region/table. Trong bài thực hành, hãy đo/cấu hình mục tiêu dựa trên workload đại diện.

## 24. TTL, DynamoDB Streams và vòng đời item

### 24.1. TTL là thuộc tính hết hạn có cơ chế xóa bất đồng bộ

DynamoDB hỗ trợ TTL trên một **attribute** được chỉ định, thông thường là số Unix epoch seconds:

~~~json
{
  "PK": "TENANT#tenant-a#SESSION#sess-123",
  "SK": "META",
  "expiresAt": 1795968000
}
~~~

Đây là JSON mô tả logic. Khi bật TTL trên <code>expiresAt</code>, DynamoDB có thể tự xóa items hết hạn theo quy trình bất đồng bộ; **không bảo đảm item biến mất đúng giây hết hạn**. Một item hết hạn có thể còn được đọc trong khoảng thời gian trước khi TTL deletion thực sự hoàn tất.

Nếu <code>expiresAt</code> dùng để quyết định phiên truy cập còn hợp lệ hay không, Java vẫn phải so sánh thời gian hiện tại và từ chối expired session theo chính sách bảo mật. Không chỉ gọi GetItem rồi tin rằng “item vẫn tồn tại = chưa hết hạn”.

### 24.2. TTL và primary key không cùng vai trò

TTL không làm thay đổi PK/SK, và TTL expiration không là một truy vấn range trên sort key. Nếu cần truy vấn “mọi items sắp hết hạn của tenant”, phải thiết kế index/read model phù hợp; không dùng Scan thường xuyên trên toàn table rồi filter expiresAt.

### 24.3. TTL deletion khác business delete

Khi xóa Order vì nghiệp vụ hủy hoặc vì yêu cầu bảo mật, ứng dụng cần quy trình riêng về retention, audit, backup và propagation tới MongoDB/Redis/Cassandra/Neo4j. DynamoDB TTL không tự xóa dữ liệu ở các kho đó, không tạo transaction đa kho và không thay xác nhận xóa theo SLA hoặc nghĩa vụ pháp lý.

### 24.4. DynamoDB Streams

DynamoDB Streams có thể phát thông tin thay đổi items theo cấu hình (keys only/new image/old image...). Streams hữu ích để cập nhật read models hoặc xử lý event sau khi DynamoDB item thay đổi; tuy nhiên consumer có thể phải xử lý retry/duplicate/ordering boundaries và checkpoint.

Nếu DynamoDB là source of truth, Streams có thể là một thành phần event pipeline. Nếu MongoDB là source và DynamoDB là projection, việc có Streams không tự biến cả hai thành atomic. Cần xác định **nguồn sự thật** để tránh vòng phát sự kiện vô hạn giữa nhiều stores.

## 25. Xử lý lỗi và retry của Java DynamoDB client

### 25.1. Các nhóm lỗi phải phân biệt

| Nhóm | Ví dụ | Quyết định nên xét |
|---|---|---|
| Input/schema | Key null/sai kiểu, expression sai, item vượt giới hạn | Sửa request, không retry mù |
| Permission | IAM không cho phép PutItem/Query | Báo lỗi cấu hình/quyền |
| Condition conflict | ConditionalCheckFailedException | Readback/409 hoặc idempotent duplicate handling |
| Throttling/capacity | Request vượt capacity hoặc hot key/index | Backoff/jitter, giới hạn concurrency, phân tích key |
| Transient service/network | Mất kết nối, lỗi server tạm thời | Retry có budget khi an toàn |
| Unknown write outcome | Server có thể đã ghi nhưng ACK mất | Dedupe, stable key, readback/reconciliation |
| Index lag | Base table thấy item, GSI chưa thấy | Eventual consistency contract/monitor |
| Invalid cursor | ExclusiveStartKey không hợp query scope | Validate/bảo vệ token |

SDK có cơ chế retry theo policy/version, nhưng không có nghĩa mọi operation đều có thể được chạy lại vô hạn. Application cũng phải quyết định **idempotency ở mức nghiệp vụ** và request total deadline.

### 25.2. Minh họa unknown outcome

~~~mermaid
sequenceDiagram
    participant Java as Event consumer
    participant DB as DynamoDB
    Java->>DB: PutItem với PK/SK của event e1
    DB->>DB: Commit item
    DB--xJava: Response bị mất
    Note over Java: Timeout - chưa biết kết quả
    Java->>DB: GetItem theo cùng PK/SK
    DB-->>Java: Item có thể đã có
    Java->>Java: Kiểm tra event ID, payload, version
~~~

Với PutItem không condition, retry có thể thay toàn bộ item hiện tại. Với PutItem insert-only có condition, retry sau commit có thể trả ConditionalCheckFailedException. Đó **không nhất thiết là nghiệp vụ thất bại** nếu item hiện có chính là kết quả của command trước; phải so stable key/payload/version trước khi trả idempotent success.

### 25.3. Tăng counter không tự idempotent

~~~text
T0 Client gửi ADD viewCount 1
T1 DynamoDB áp dụng
T2 Phản hồi mất, client thấy timeout
T3 Client gửi ADD viewCount 1 lần nữa
T4 Counter tăng hai lần
~~~

Atomic update trên một item giúp tránh lost increment giữa concurrent writers, nhưng **không** bảo đảm exactly-once khi retry sau timeout. Nếu counter phục vụ báo cáo chính xác, cân nhắc event IDs, dedupe table, aggregation theo log và reconciliation.

### 25.4. Retry strategy

- Sử dụng timeout/attempt policy nhất quán với HTTP request deadline.
- Bounded exponential backoff có jitter; không nhân nhiều tầng retry vô hạn.
- Theo dõi retry attempts và throttle reason.
- Phân biệt transient exception với condition failure/permanent authorization error.
- Dùng stable PK/SK, eventId và version khi xử lý lại.
- Giới hạn fan-out Query khi dùng write sharding; tăng concurrency không giải quyết hot key.
- Với giao dịch nhiều items, cân nhắc API idempotency token và phạm vi hiệu lực theo tài liệu dịch vụ.

## 26. Java, IAM và multi-tenant security

### 26.1. Credentials không được lưu trong source

Ở AWS, ưu tiên credentials provider chain phù hợp môi trường (ví dụ IAM role của workload). Không nhúng access key/secret vào repository hoặc cấu hình public. Với môi trường local emulator, credentials giả lập chỉ tồn tại trong test configuration.

### 26.2. Region/account/table là một phần identity vận hành

Một table cùng tên <code>CustomerOrders</code> có thể tồn tại ở nhiều AWS accounts/Regions. Java phải biết đang nói tới endpoint nào, không dùng Region mặc định không kiểm soát rồi ghi sai môi trường. Tách dev/staging/prod bằng account/resource policies và kiểm tra deployment.

### 26.3. Tenant key không tự mang quyền

~~~text
PK = TENANT#tenant-b#CUSTOMER#cust-01
~~~

vẫn là một giá trị String có thể được gửi trong API. Nếu application user của tenant-a được phép tự truyền tenant-b, DynamoDB sẽ không tự biết business authorization của ứng dụng. Java phải lấy tenant từ authenticated principal, validate IDs, đồng thời áp IAM least privilege/resource policies phù hợp; những cơ chế điều kiện theo leading keys có thể hữu ích nếu được thiết kế đúng.

### 26.4. Không log key nếu chứa dữ liệu nhạy cảm

DynamoDB key names/values có thể xuất hiện trong metrics, traces hoặc error logs. Không đưa email, token, số thẻ, session secret vào PK/SK. Dùng opaque IDs và key namespaces; không dùng từng customerId làm metric label có cardinality lớn. Những payload chứa PII cần encryption/access-control/log-redaction tương xứng.

### 26.5. Giới hạn API để giảm khả năng abuse

Một public endpoint không được cho client tùy chọn tên table, index, key expression hoặc Scan toàn bảng. Định nghĩa các query templates cụ thể, giới hạn page size/time window/number of shards và quyền đọc fields theo role. A valid AWS SDK request không đồng nghĩa một truy vấn an toàn cho business SLA.

## 27. Test tích hợp với DynamoDB Local và Testcontainers

**Mục tiêu:** không chỉ mock DynamoDbClient. Mock không chứng minh uniqueness theo PK/SK, sort order, KeyConditionExpression, pagination, invalid key types hoặc conditional writes được DynamoDB xử lý đúng.

Có thể dùng DynamoDB Local trong container cô lập để kiểm tra logic. Test local **không mô phỏng đầy đủ capacity throttling, GSI propagation lag hay replication consistency của AWS production**; những phần đó cần thử nghiệm trong môi trường AWS sandbox/staging phù hợp.

### 27.1. DynamoDB Local container + AWS SDK

Ví dụ setup JUnit 5/Testcontainers (artifact version image nên được pin và xác minh trong CI):

~~~java
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;

import java.net.URI;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class DynamoKeyIntegrationTest {

    @Container
    static final GenericContainer<?> DYNAMO_LOCAL =
            new GenericContainer<>(
                DockerImageName.parse("amazon/dynamodb-local:latest"))
                .withExposedPorts(8000);

    private static DynamoDbClient client;

    @BeforeAll
    static void setUp() {
        String endpoint = "http://" + DYNAMO_LOCAL.getHost()
                + ":" + DYNAMO_LOCAL.getMappedPort(8000);

        client = DynamoDbClient.builder()
                .endpointOverride(URI.create(endpoint))
                .region(Region.US_EAST_1)
                .credentialsProvider(StaticCredentialsProvider.create(
                        AwsBasicCredentials.create("test", "test")))
                .build();

        client.createTable(CreateTableRequest.builder()
                .tableName("CustomerOrders")
                .attributeDefinitions(
                        AttributeDefinition.builder()
                                .attributeName("PK")
                                .attributeType(ScalarAttributeType.S)
                                .build(),
                        AttributeDefinition.builder()
                                .attributeName("SK")
                                .attributeType(ScalarAttributeType.S)
                                .build())
                .keySchema(
                        KeySchemaElement.builder()
                                .attributeName("PK")
                                .keyType(KeyType.HASH)
                                .build(),
                        KeySchemaElement.builder()
                                .attributeName("SK")
                                .keyType(KeyType.RANGE)
                                .build())
                .billingMode(BillingMode.PAY_PER_REQUEST)
                .build());
    }

    @AfterAll
    static void tearDown() {
        if (client != null) {
            client.close();
        }
    }

    private static AttributeValue s(String value) {
        return AttributeValue.builder().s(value).build();
    }

    @Test
    void samePartitionDifferentSortKeysAreDistinct() {
        String pk = "TENANT#test#CUSTOMER#cust-01";

        client.putItem(PutItemRequest.builder()
                .tableName("CustomerOrders")
                .item(Map.of(
                        "PK", s(pk), "SK", s("ORDER#001"),
                        "orderId", s("ord-1")))
                .build());

        client.putItem(PutItemRequest.builder()
                .tableName("CustomerOrders")
                .item(Map.of(
                        "PK", s(pk), "SK", s("ORDER#002"),
                        "orderId", s("ord-2")))
                .build());

        QueryResponse response = client.query(
                QueryRequest.builder()
                        .tableName("CustomerOrders")
                        .keyConditionExpression("#pk = :pk")
                        .expressionAttributeNames(
                                Map.of("#pk", "PK"))
                        .expressionAttributeValues(
                                Map.of(":pk", s(pk)))
                        .scanIndexForward(false)
                        .build());

        assertEquals(2, response.items().size());
        assertEquals("ORDER#002",
                response.items().get(0).get("SK").s());
        assertEquals("ORDER#001",
                response.items().get(1).get("SK").s());
    }
}
~~~

Mẫu test trên có thể cần waiter/readiness nếu DynamoDB Local/driver phiên bản dùng có table creation bất đồng bộ trong test setup; khi triển khai thật, bổ sung <code>waitUntilTableExists</code> hoặc retry readiness giới hạn và pin image tag phù hợp. Không dùng credentials test trên AWS endpoint thật; endpointOverride phải luôn trỏ tới container.

### 27.2. Ma trận kiểm thử về khóa

| Trường hợp | Dữ liệu | Kỳ vọng |
|---|---|---|
| Simple PK duy nhất | Put Product P-101 hai lần | Chỉ một item có key P-101 |
| Composite uniqueness | Một PK, hai SK khác | Hai items |
| Exact-key duplicate | Cùng PK/SK lần hai | PutItem overwrite hoặc condition conflict |
| Tenant isolation | tenant-a và tenant-b cùng customerId | Hai logical keys khác |
| Sort order | ORDER#001, ORDER#002 | Query asc/desc đúng |
| Prefix | ORDER# và SETTINGS# | Query begins_with chỉ Orders |
| Range | Timestamp boundaries | Không sót item ở ranh giới |
| Missing key | Put thiếu SK | Lỗi validation, không tạo item |
| Wrong key type | AttributeValue N cho PK kiểu S | Lỗi validation/type |
| Condition insert-only | Hai writer cùng full key | Không ghi đè im lặng |
| Status filter | 30 evaluated, chỉ 3 PAID | Hiểu Count/ScannedCount |
| Pagination | Query nhiều pages | Không dừng chỉ vì page Items rỗng |
| GSI alternate query | Order ID vs Customer timeline | Kết quả đúng, hiểu eventual |
| Index sparse | Chỉ items có GSI keys | Chỉ subset được index |

### 27.3. Test concurrent writers

1. Tạo table với PK/SK, không có item target.
2. Hai threads cố PutItem cùng full key với condition insert-only.
3. Xác nhận không có hai items trùng khóa; một writer có thể nhận conditional failure.
4. Xác nhận payload cuối tương ứng hợp đồng được chọn.
5. Test optimistic version transition: hai writers cùng expectedVersion, không được cùng update thắng.
6. Test same event ID nhưng sort key tính bằng processing time khác nhau: minh họa duplicate logical event và cách sửa.

DynamoDB Local giúp test API semantics cơ bản; cần AWS test environment nếu muốn đánh giá hiệu năng, throttling, GSI propagation và tính nhất quán trong Region/Global Tables thật.

### 27.4. Test DynamoDB không tự kiểm chứng multi-store sync

Nếu MongoDB authoritative và DynamoDB chỉ projection, kiểm tra thêm outbox event, consumer checkpoint, retry sau commit và reconciliation; DynamoDB Local test một bảng không chứng minh event stream không mất, cũng không chứng minh Neo4j/Cassandra/Redis đã đồng bộ.

## 28. Quan sát và kiểm soát hiệu năng

### 28.1. Các số liệu đáng đo

| Thành phần | Metric |
|---|---|
| Java API | p50/p95/p99 latency, timeout, retry attempts |
| DynamoDB table | Consumed capacity, throttling, item size |
| Query | Count, ScannedCount, page count, LastEvaluatedKey |
| Partition keys | Phân bố workload, hot keys, bị throttle |
| GSI | Read/write usage, write lag ở mức nghiệp vụ, hot index keys |
| IAM/auth | AccessDenied, sai Region/account/endpoint |
| Projection | Event lag, duplicate/replayed events, reconciliation mismatches |
| Cost | Capacity, storage, number of indexes, streams, backup/export |

### 28.2. Benchmark cần có dữ liệu lệch, không chỉ dữ liệu đều

Tạo hai kịch bản:

~~~text
A. 10.000 customers, mỗi khách 20 Orders/ngày
B. 1 customer cực nóng, 100.000 Orders/giờ
~~~

Với kịch bản A, PK per customer có thể phân bố tốt. Với B, một PK có thể nóng dù table có hàng triệu PK khác. So sánh before/after sharding bằng số request throttled, p95/p99, capacity và chi phí fan-out Query.

### 28.3. Không dựa vào Scan để xem index có “tồn tại”

Một test với 10 items có thể cho Scan + filter rất nhanh, nhưng trên hàng triệu items chi phí tăng mạnh. Khi đo, chạy Query theo key conditions và ghi Count/ScannedCount. Với GSI, đo consistency lag và index capacity thay vì chỉ query latency.

### 28.4. Schema change và migration

Đổi encoding của PK/SK hoặc chuyển từ simple sang composite key thường đòi table mới và data migration. Trước cutover, tạo bảng/index phù hợp, backfill từ source, xử lý concurrent updates theo version, đối soát count/IDs và có rollback. Đừng thay prefix key tại một Java service mà để những consumers khác vẫn ghi prefix cũ.

## 29. Các sai lầm thường gặp khi chọn PK/SK

| Sai lầm | Vì sao sai | Thiết kế lại |
|---|---|---|
| Chọn PK theo tên Java entity mà không liệt kê queries | Không biết đường đọc nào cần index/scan | Lập access-pattern matrix trước |
| PK chỉ là tenantId cho mọi orders | Một tenant lớn tạo logical key nóng, khó lọc customer | Tenant+customer hoặc Order ID tùy use case |
| Đặt tất cả items dưới PK chung “GLOBAL” | Dồn throughput và không scale access patterns | Nhiều PK có phân bố và fan-out giới hạn |
| Nghĩ một PK luôn là một physical partition mãi mãi | Sai mô hình DynamoDB tự quản lý storage/splits | Phân biệt logical PK, item collection và physical partition |
| Dùng SK timestamp không có tie-breaker | Hai events cùng thời gian có thể trùng full key | Thêm stable event/order ID |
| Tính SK từ thời gian xử lý mỗi retry | Cùng event có thể ghi thành hai items | Dùng immutable event time/ID |
| Trộn local timezone và UTC ISO formats | Thứ tự string không còn là thứ tự thời gian | Chuẩn hóa UTC/padding/precision |
| Dùng SK Number nhưng lưu như String | Sắp theo lexical thay vì numeric | Chọn đúng DynamoDB key type |
| Không biết full PK/SK rồi cố GetItem | API không thể định vị item | GSI/lookup table hoặc thay input |
| Dùng Query không có equality PK | Không phải Query key access hợp lệ | Chọn index/bảng đúng access path |
| Dùng FilterExpression thay KeyConditionExpression | Đọc nhiều rồi mới lọc, tốn capacity | Thiết kế PK/SK/index theo filter chính |
| Scan để tìm Order ID trên table lớn | Toàn bảng scan, latency/cost không ổn định | GetItem theo Order ID hoặc GSI |
| Cho rằng Limit=30 luôn trả 30 items | Filter có thể loại nhiều items | Pagination và work budget |
| Dừng khi Items rỗng nhưng LastEvaluatedKey có | Bỏ sót các items ở trang sau | Tiếp tục theo continuation key |
| Dùng LastEvaluatedKey của tenant A cho tenant B | Lỗi scope/security/cursor | Ràng buộc cursor vào query/tenant |
| Cho rằng GSI có strong reads | GSI eventual only | Base table/LSI hoặc contract eventual |
| Cho rằng GSI key luôn duy nhất | GSI không tự tạo unique constraint như base key | Conditional item/transaction |
| Thêm nhiều GSIs cho mọi dashboard filter | Write/storage/capacity tăng | Đo workload, precompute khi hợp lý |
| Quên GSI projection fields | Query index thiếu dữ liệu API cần | Thiết kế projection hoặc base lookup |
| Dùng LSI cho alternate PK | LSI dùng cùng PK base | GSI hoặc table riêng |
| Muốn thêm LSI sau khi table đã tạo | LSI có ràng buộc tạo lúc table | Thiết kế trước/migrate table |
| Dùng PutItem cập nhật một field | Có thể thay toàn bộ item và làm mất fields | UpdateItem với expression đúng |
| Dùng GetItem rồi PutItem không condition | Race/lost update | Conditional writes/version |
| Retry increment không có dedupe | Double increment | Event IDs/idempotency scheme |
| Bắt mọi exception thành not found | Che lỗi auth/throttling/timeout | Error taxonomy |
| Tạo DynamoDbClient mỗi request | Tốn resources, khó quản lý lifecycle | Client singleton |
| Dùng access keys hard-coded | Lộ credentials | IAM role/credential chain |
| Bật TTL và mặc định xóa đúng giây | Expired item có thể vẫn đọc thấy | Kiểm tra expiresAt ở application |
| Mặc định On-demand loại mọi throttling | Hot key/quota vẫn có thể giới hạn | Đo/phân bố/shard khi cần |
| Tin transaction DynamoDB bao trùm MongoDB/Redis | Sai phạm vi atomicity | Outbox/saga/reconciliation |
| Chỉ mock SDK khi kiểm thử | Không kiểm tra key/query semantics thực | DynamoDB Local + AWS staging tests |

### 29.1. Câu hỏi chẩn đoán hot key

Khi Query/PutItem bị throttle hoặc p99 tăng, hỏi:

1. Có một vài PK nhận đa số traffic không?
2. PK có tenant-only hoặc constant namespace không?
3. SK có tăng tuần tự vào một vùng nóng của cùng item collection không?
4. GSI có hot partition key mặc dù base table đã phân bố tốt không?
5. Thêm sharding có làm fan-out Query vượt SLA không?
6. Có thể giảm workload bằng aggregation/cache/read model không?
7. Chế độ capacity và quota nào đang giới hạn, kết quả metrics nói gì?

Không nhảy ngay tới tăng retries hay parallelism; đó có thể làm tải và giá tăng.

### 29.2. Câu hỏi chẩn đoán Query chậm

1. Đúng table/index được chọn chưa?
2. Có PK equality và SK condition phù hợp không?
3. Có FilterExpression lọc phần lớn kết quả không?
4. <code>Count</code> và <code>ScannedCount</code> chênh nhau thế nào?
5. Một request đang phải đọc bao nhiêu pages và shards?
6. Payload/attributes có quá lớn không?
7. App đã dùng cursor và deadline đúng chưa?
8. Có GSI eventual lag làm caller retry Query quá nhiều không?

## 30. Case study: chọn khóa cho Order Service multi-tenant

Một tổ chức có:

~~~text
50.000 tenants
Mỗi tenant trung bình 20.000 customers
Mỗi customer từ 1 đến vài nghìn orders
Một số customer doanh nghiệp phát sinh 100.000 events/ngày
API chính:
  getOrder(tenantId, orderId)
  listOrders(tenantId, customerId, from, to, pageSize)
  listPaidOrdersForTenant(tenantId, date)
  recordOrderEvent(event)
~~~

### 30.1. Phương án 1: base key theo Order ID

~~~text
Table Orders
PK = TENANT#t#ORDER#id
Non-key fields:
  customerId, createdAt, status, totalCents
GSI CustomerOrders:
  GSI_PK = TENANT#t#CUSTOMER#c
  GSI_SK = CREATED#timestamp#ORDER#id
~~~

Ưu điểm: <code>getOrder</code> là GetItem theo key đơn. Nhược: <code>listOrders</code> dùng GSI eventual; GSI cần capacity/projection phù hợp. Nếu tenant-status query quan trọng, có thể cần read model/index chuyên biệt cho status+date, tránh một GSI PK constant PAID quá nóng.

### 30.2. Phương án 2: base key theo Customer

~~~text
Table CustomerOrders
PK = TENANT#t#CUSTOMER#c
SK = ORDER#timestamp#id
~~~

Ưu điểm: listOrders theo thời gian là Query một PK. Nhược: <code>getOrder</code> chỉ có orderId không thể GetItem nếu thiếu customer/time. Cần lookup item hoặc GSI và quản lý đồng bộ.

### 30.3. Phương án 3: immutable Order snapshot và timeline projection items

~~~text
Table Application
PK = TENANT#t#ORDER#id
SK = META
  attrs: customerId, status, totalCents, createdAt, version

PK = TENANT#t#CUSTOMER#c
SK = ORDER#timestamp#id
  attrs: orderId, summary, version
~~~

Ưu điểm: base table có cả hai access paths theo khóa. Nhược: một business event cập nhật nhiều items. Nếu cần atomic cùng DynamoDB, có thể dùng TransactWriteItems trong các giới hạn. Nếu đây là projection của MongoDB source-of-truth, có thể chấp nhận eventual với retry/repair miễn API nói rõ độ trễ.

### 30.4. Giải pháp cho customer siêu nóng

Nếu đa số customers có ít Orders nhưng một số khách cực nóng, đánh giá:

- Không shard nhóm khách bình thường, giữ đường Query đơn giản.
- Với khách cực nóng, chọn shard có số lượng bounded, hash stable eventId/orderId hoặc time buckets.
- Ghi mapping version của sharding strategy để events cũ/new được đọc đúng.
- Khi listOrders, fan-out có giới hạn và merge theo timestamp/ID.
- Monitor hot keys và p99 trước/sau thay đổi.
- Có kế hoạch xử lý cursor khi số shards hoặc key encoding thay đổi.

Không nên chọn random shard bằng mỗi lần retry; nó làm replay cùng event đi sang shard khác và nhân items.

### 30.5. Quyết định consistency theo use case

| API | Nhu cầu | Lựa chọn có thể phù hợp |
|---|---|---|
| getOrder sau update | Cần biết version mới | GetItem strong trên base table khi phù hợp |
| listOrders | Chấp nhận danh sách trễ trong thời gian ngắn | GSI Query eventual |
| Payment confirmation | Cần invariant giao dịch | Xử lý tại authoritative source và conditional updates |
| Analytics tổng PAID | Có thể trễ theo phút | Aggregation/projection thay vì Scan toàn table |
| Replay event | Không tạo duplicate logical order | Stable PK/SK, condition/version/dedupe |

Cần ghi các quyết định này vào ADR và hợp đồng API. Không thể đơn giản nói “DynamoDB strong” hoặc “DynamoDB eventual” cho mọi request.

## 31. Bài tập thực hành: thiết kế và truy cập CustomerOrders

**Bối cảnh:** Java service xử lý OrderPlaced/OrderPaid và cung cấp API lịch sử đơn. Chọn DynamoDB làm nơi giữ read model, còn MongoDB là nguồn đơn hàng chính theo bài toán. Redis có thể cache kết quả, Cassandra chứa timeline sự kiện và Neo4j lưu quan hệ graph.

### Phần A — Thiết kế bảng

Đầu vào:

~~~text
tenantId = tenant-a
customerId = cust-01
orderId = ord-102
createdAt = 2026-11-29T08:30:00Z
status = CREATED
totalCents = 259000
~~~

Yêu cầu:

1. Định nghĩa table <code>CustomerOrders</code> có PK và SK kiểu String.
2. Định nghĩa functions tạo key với prefix rõ và timestamp UTC chuẩn hóa.
3. Mô tả uniqueness của (PK, SK) và hai sự kiện cùng milliseconds.
4. Tạo ít nhất 10 items gồm hai customers trong tenant-a và một customer có cùng ID ở tenant-b.
5. Chạy các thao tác GetItem, Query key-prefix, Query range và reverse order.
6. Đề xuất cách GetItem theo <code>tenantId+orderId</code> mà không biết customerId.
7. Nêu vì sao FilterExpression theo status không là index.
8. Đề xuất khi nào cần GSI, LSI, sparse index hoặc một bảng khác.

### Phần B — Java repository contract

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Optional;

interface OrderTimelinePort {
    void insertOnce(OrderView item);

    Optional<OrderView> getByKey(
            String tenantId,
            String customerId,
            Instant createdAt,
            String orderId);

    List<OrderView> recent(
            String tenantId,
            String customerId,
            int pageSize);

    List<OrderView> between(
            String tenantId,
            String customerId,
            Instant fromInclusive,
            Instant toExclusive,
            int maxItems);
}
~~~

Yêu cầu triển khai:

- Một <code>DynamoDbClient</code> singleton hoặc Enhanced Client bọc client đó.
- PutItem có condition insert-only và xử lý duplicate business event.
- GetItem dùng cả PK/SK; nếu item thiếu trả Optional.empty, không nuốt lỗi hạ tầng.
- Query có PK equality và SK condition đúng, sort descending khi lấy mới nhất.
- Page size/work budget và LastEvaluatedKey đúng.
- Tenant scope từ authenticated context, không từ input tự do.
- Không làm <code>Scan</code> mỗi lần tìm Order.
- DTO phân biệt attribute missing, NULL và kiểu dữ liệu hợp lệ.
- Dùng operation ID, version hoặc stable key để tránh retry gây duplicate.

### Phần C — Tình huống có chủ đích gây lỗi

| Tình huống | Người học phải chứng minh |
|---|---|
| Hai items cùng PK khác SK | Cả hai tồn tại |
| Hai PutItem cùng full PK/SK | Overwrite nếu không condition; conflict nếu insert-only |
| Hai orders trùng timestamp | Key có suffix ID không collision |
| Timezone khác nhau | Chuẩn hóa SK để sort đúng |
| Query thiếu PK | Không phải Query key-path hợp lệ |
| Filter status khi 95% items không match | Capacity/trang đọc lớn hơn output |
| Page rỗng nhưng LastEvaluatedKey còn | Chưa hết dữ liệu |
| GSI đọc ngay sau PutItem | Có thể chưa thấy item |
| Một hot customer | Throttling/p99 có thể tăng dù table nhiều keys |
| Retry ADD/increment sau timeout | Có thể double count |
| TTL tới hạn | Item chưa chắc bị xóa ngay giây đó |
| Caller sửa tenantId | Authorization phải chặn |
| DynamoDB Local vs AWS | Local test không chứng minh capacity/failover/lag thật |

### Phần D — Fault injection và đo lường

Thử trong **test environment cô lập**:

1. Tăng số readers/writers đồng thời và đo p95/p99.
2. Đo Count, ScannedCount, pages và consumed capacity của Query có/không filter.
3. Tạo một customer có tải cực cao, so sánh với nhiều customers có tải đều.
4. Giả lập network timeout sau PutItem và đối soát key/payload.
5. Giới hạn retry budget và đo số retry/timeout.
6. Kiểm thử missing attribute và sai AttributeValue type.
7. Tính chi phí ghi khi thêm GSI hoặc projection.
8. Trường hợp backend là DynamoDB projection, làm mất một event rồi replay từ nguồn, đối soát danh sách Orders.

### Phần E — Báo cáo

| Tiêu chí | Bằng chứng |
|---|---|
| Access-pattern matrix | Truy vấn, input, latency/consistency |
| Primary key | PK/SK definitions và ví dụ uniqueness |
| Sort key | Prefix, UTC timestamp, tie-breaker |
| Hot key | Phân bố traffic và giải pháp shard/bucket |
| Query | GetItem vs Query vs Scan, FilterExpression |
| Pagination | LastEvaluatedKey/ExclusiveStartKey |
| Secondary index | GSI/LSI/sparse projection và eventual lag |
| Java | SDK v2 client lifecycle, typed AttributeValue/Enhanced |
| Consistency | Base/GSI, strong/eventual theo use case |
| Concurrency | Conditional writes, version conflict/idempotency |
| Security | Tenant scope và IAM least privilege |
| Testing | DynamoDB Local + AWS sandbox nếu cần capacity |
| Recovery | Retry/timeout và projection reconciliation |

**Tiêu chí đạt:** ứng dụng không phải Scan để phục vụ truy vấn chính, khóa định danh items đúng và ổn định khi retry, Query có PK equality, sort/range đúng, pagination đầy đủ, và có bằng chứng kiểm thử/đo lường về hot key, GSI lag, conditional writes.

## 32. Câu hỏi tự đánh giá

1. DynamoDB table khác item và attribute như thế nào?
2. Một DynamoDB item có phải luôn có mọi non-key attribute được khai báo ở app không?
3. Những kiểu attribute nào có thể dùng làm primary-key value?
4. Simple primary key xác định uniqueness theo thành phần nào?
5. Composite primary key xác định uniqueness theo cặp gì?
6. Cùng PK nhưng SK khác nhau có tạo hai items hợp lệ không?
7. Cùng SK nhưng PK khác nhau có va chạm uniqueness không?
8. Vì sao SK timestamp cần stable orderId suffix?
9. Một PK chứa nhiều phần business fields trong String có tự thành DynamoDB composite key không?
10. Partition key có vai trò gì trong routing và item collection?
11. Tại sao không nên nói “một PK luôn tương ứng đúng một physical partition”?
12. Hash phân bố đều nhiều keys có tự loại hot logical key không?
13. PK chỉ là tenantId có vấn đề gì với tenant lớn?
14. Khi sharding PK, API đọc newest-first phải bổ sung logic gì?
15. Vì sao retry cùng event phải giữ stable shard ID?
16. Sort key String khác Number ở thứ tự như thế nào?
17. Trộn timestamp có timezone hoặc milliseconds format khác nhau nguy hiểm thế nào?
18. ScanIndexForward=false có ý nghĩa gì?
19. begins_with trên SK dùng để chọn prefix nào?
20. Query có thể đọc tất cả PK rồi global sort theo SK không?
21. Tại sao phải thiết kế từ access-pattern matrix?
22. GetItem trên composite-key table cần những fields gì?
23. Nếu chỉ biết orderId nhưng PK theo Customer, nên làm gì?
24. KeyConditionExpression khác FilterExpression ở đường đọc/cost như thế nào?
25. Vì sao Limit=30 vẫn có thể trả 3 items?
26. Query trả Items rỗng và LastEvaluatedKey còn có nghĩa gì?
27. LastEvaluatedKey nên được bảo vệ như thế nào khi đưa ra HTTP API?
28. ProjectionExpression có luôn giảm read capacity charge không?
29. Scan khi nào hữu ích, và khi nào là anti-pattern?
30. BatchGetItem có nhận begins_with cho từng key không?
31. GSI có thể dùng partition key khác base table không?
32. GSI Query hỗ trợ strongly consistent reads không?
33. GSI projection ALL khác KEYS_ONLY ở chi phí gì?
34. Sparse GSI được hình thành nhờ cơ chế nào?
35. Vì sao GSI không tự bảo đảm uniqueness theo GSI_PK?
36. LSI giữ partition key nào?
37. LSI có thể thêm tùy ý sau khi table đã tồn tại không?
38. Vì sao một item collection rất lớn cần đặc biệt cân nhắc khi dùng LSI?
39. PutItem không condition có thể làm mất attributes cũ ra sao?
40. Khi nào dùng conditional PutItem thay vì GetItem rồi PutItem?
41. UpdateItem có thay đổi primary key trực tiếp được không?
42. Optimistic version và idempotency key khác nhau ở đâu?
43. Một atomic increment có idempotent nếu retry sau timeout không?
44. TTL hết hạn có nghĩa item phải biến mất đúng giây không?
45. Base table strong read và GSI eventual read khác nhau ở đâu?
46. Chế độ on-demand có bảo đảm không bị throttle bởi hot key không?
47. Vì sao Enhanced Client không thay đổi access-path semantics?
48. Tại sao DynamoDbClient thường nên sống theo lifecycle Spring application?
49. DynamoDB Local không kiểm chứng được những phần production nào?
50. DynamoDB transaction có tạo atomicity với MongoDB, Redis, Cassandra và Neo4j không?

**Kết luận:** Trong DynamoDB, **table** là tập hợp các **items** có schema linh hoạt cho non-key attributes, nhưng **primary key** quyết định identity và khả năng truy cập hiệu quả. **Partition key** xác định logical item collection và là đầu vào routing; **sort key** cho phép nhiều items trong collection, phân biệt chúng bằng (PK,SK) và hỗ trợ thứ tự/prefix/range. Một thiết kế tốt chọn PK/SK từ access patterns, phân biệt GetItem–Query–Scan, tránh hot keys, sử dụng secondary indexes với hiểu biết rõ về consistency và chi phí. Với Java, AWS SDK v2 chỉ là công cụ gửi đúng request; tính đúng đắn còn phụ thuộc validation, conditional writes, pagination, tenant authorization, timeout/idempotency và khả năng đối soát khi DynamoDB phối hợp các kho NoSQL khác.
