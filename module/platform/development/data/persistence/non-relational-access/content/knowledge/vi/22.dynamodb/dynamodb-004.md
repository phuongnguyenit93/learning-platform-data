# Chỉ mục phụ toàn cục, chỉ mục phụ cục bộ và dữ liệu được chiếu

## 1. Vì sao DynamoDB cần chỉ mục phụ?

Một ứng dụng Java quản lý đơn hàng. Đường đọc phổ biến nhất là **liệt kê đơn của một khách theo thời gian**, nhưng màn hình vận hành còn cần **lọc đơn đang chờ xử lý của một tenant**, và trang khách hàng có chức năng **xem đơn có giá trị cao trong cùng khách**.

Nếu bảng DynamoDB có khóa chính theo khách hàng:

~~~text
PK = TENANT#t1#CUSTOMER#c19
SK = ORDER#2026-11-29T09:10:00Z#o108
~~~

thì `Query` theo `PK` và một điều kiện trên `SK` phục vụ đường đọc đầu tiên hiệu quả. Tuy nhiên, `status = PENDING` không phải khóa chính: dùng `Scan` toàn bảng rồi `FilterExpression` để tìm đơn theo trạng thái thường dẫn đến chi phí và độ trễ rất lớn. Tương tự, muốn sắp xếp đơn trong **cùng khách** theo số tiền mà không quét/sắp xếp ở Java, ta cần một khóa sắp xếp thay thế.

**Secondary index** là cách DynamoDB cung cấp những *access pattern* bổ sung trên một bảng. Nhưng GSI và LSI không hoán đổi được: chúng khác ở partition key, thời điểm tạo, nhất quán khi đọc, giới hạn dung lượng và chi phí.

Trong chương **DynamoDB** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, bài học này liên hệ với mục tiêu chung của module: tìm hiểu ứng dụng Java truy cập các mô hình NoSQL document, key–value, wide-column, graph qua MongoDB, Redis, Cassandra và Neo4j; chọn driver, thiết kế đọc/ghi, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. DynamoDB được dùng làm một ví dụ managed key–value/document store để đào sâu thiết kế **chỉ mục theo truy vấn**, không xem chỉ mục là bản sao luôn đồng bộ tức thời.

Sau bài, bạn sẽ:

1. Phân biệt **global secondary index (GSI)** và **local secondary index (LSI)** theo khóa, consistency và vận hành.
2. Thiết kế khóa chính, khóa chỉ mục và *sparse index* dựa trên câu hỏi nghiệp vụ.
3. Chọn projection `KEYS_ONLY`, `INCLUDE` hoặc `ALL` để cân bằng dữ liệu được trả, dung lượng và write amplification.
4. Hiểu vì sao `ProjectionExpression`, `FilterExpression` và `Limit` **không** thay thế một index key đúng.
5. Viết Java với **AWS SDK for Java 2.x**: tạo schema có GSI/LSI, `Query` theo index, phân trang và xử lý read-after-write.
6. Đánh giá RCU/WCU hoặc request units, hot partition, GSI back-pressure, giới hạn 10 GB của item collection khi có LSI và việc backfill khi thêm GSI.
7. Kiểm thử index lag, kiểu dữ liệu sai, index không còn đồng bộ tức thời và migration schema.

> **Nguyên tắc:** Chọn **khóa theo câu truy vấn trước**, sau đó mới chọn GSI/LSI và projection. Một chỉ mục không phải công cụ làm cho mọi bộ lọc đều rẻ; dữ liệu được chiếu vào chỉ mục cũng không phải một bản sao được cam kết đồng bộ cho mọi nhu cầu đọc.

## 2. Bảng gốc, khóa và sơ đồ hai loại chỉ mục

### 2.1. Một item nguồn là gì?

DynamoDB lưu item gồm các thuộc tính. Khóa chính có thể chỉ là partition key hoặc gồm **partition key + sort key**. Ví dụ dùng bảng `Orders` có khóa chính tổng hợp:

~~~json
{
  "PK": "TENANT#t1#CUSTOMER#c19",
  "SK": "ORDER#2026-11-29T09:10:00Z#o108",
  "orderId": "o108",
  "tenantId": "t1",
  "customerId": "c19",
  "status": "PAID",
  "amountMinor": 255000,
  "gsiStatusPk": "TENANT#t1#STATUS#PAID",
  "gsiStatusSk": "2026-11-29T09:10:00Z#o108",
  "deliveryNote": "Giao sau 18:00",
  "version": 8
}
~~~

JSON này là **biểu diễn logic dễ đọc**, không phải payload JSON trực tiếp của DynamoDB low-level API: SDK low-level biểu diễn mỗi giá trị bằng `AttributeValue` và kiểu `S`/`N`/`B`/`M`,...; ví dụ `amountMinor` sử dụng DynamoDB Number với giá trị văn bản `"255000"` trên wire.

Các trường sử dụng ở bài:

| Thuộc tính | Kiểu DynamoDB | Vai trò |
|---|---|---|
| `PK` | String | Partition key của bảng, gộp tenant và customer |
| `SK` | String | Sort key của bảng, sắp theo thời gian trong khách |
| `gsiStatusPk` | String | **Partition key của GSI**, có thể khác `PK` |
| `gsiStatusSk` | String | **Sort key của GSI**, hỗ trợ truy vấn theo thời gian trong trạng thái |
| `amountMinor` | Number | **Sort key của LSI**, theo giá trị đơn trong cùng `PK` |
| `orderId`, `status`, `version` | Các kiểu phù hợp | Thông tin có thể đưa vào projection hoặc chỉ giữ ở bảng |
| `deliveryNote` | String | Dữ liệu ít được đọc, ví dụ không đưa vào projection |

**Ghi chú thiết kế:** `SK` chứa timestamp theo UTC và `orderId` để bảo đảm không trùng khóa nếu hai đơn cùng timestamp. `gsiStatusSk` có thêm orderId để việc phân trang/sắp theo thời gian ổn định hơn về mặt định danh. Nếu cần sắp giảm dần, dùng `ScanIndexForward=false`, không tự đảo timestamp trừ khi đã có contract riêng.

### 2.2. GSI và LSI nhìn cùng item khác nhau

~~~mermaid
flowchart LR
    B["Bảng Orders\nPK + SK\nitem đầy đủ"]
    G["GSI_ByStatus\nGSI PK=gsiStatusPk\nGSI SK=gsiStatusSk\nkeys + orderId + amountMinor"]
    L["LSI_ByAmount\nPK giống bảng\nLSI SK=amountMinor\nKEYS_ONLY"]
    Q1["Hỏi: đơn PAID trong tenant?\nQuery GSI"]
    Q2["Hỏi: đơn giá trị cao\ncủa đúng khách?\nQuery LSI"]
    B -->|"Cập nhật index dẫn xuất\nbất đồng bộ"| G
    B -->|"Cấu trúc index cục bộ\ncùng partition key"| L
    G --> Q1
    L --> Q2
~~~

Trong sơ đồ:

- **Bảng gốc** lưu item đầy đủ và là đối tượng nhận `PutItem`/`UpdateItem`/`DeleteItem`.
- **GSI** có thể nhóm các item theo partition key khác hoàn toàn khóa chính của bảng. DynamoDB duy trì GSI **bất đồng bộ**; kết quả đọc GSI chỉ eventual consistent.
- **LSI** giữ **cùng partition key với bảng** nhưng dùng một sort key thay thế. Query LSI có thể chọn eventually consistent hoặc strongly consistent.
- Ứng dụng không gọi `PutItem` trực tiếp vào GSI/LSI. Nó **ghi bảng**, DynamoDB cập nhật các index tương ứng.

## 3. GSI: truy vấn theo partition key khác bảng

### 3.1. Định nghĩa và tính chất

**Global secondary index** có partition key và sort key tùy chọn; partition key của GSI **có thể khác** partition key bảng gốc, nên Query GSI có thể tìm dữ liệu trên nhiều partition gốc.

Với bảng `Orders`:

~~~text
Base table:
  PK = TENANT#t1#CUSTOMER#c19
  SK = ORDER#2026-11-29T09:10:00Z#o108

GSI_ByStatus:
  gsiStatusPk = TENANT#t1#STATUS#PAID
  gsiStatusSk = 2026-11-29T09:10:00Z#o108
~~~

Truy vấn:

~~~text
Tìm tất cả đơn PAID của tenant t1 trong khoảng ngày,
không cần biết customerId trước.
~~~

Đây là lý do cần GSI: khóa `PK` của bảng không thể phục vụ trực tiếp truy vấn theo `tenant + status` trên toàn khách.

### 3.2. `gsiStatusPk` có thể tạo hot key

Nếu dùng `status` đơn lẻ (`PENDING`, `PAID`, `CANCELLED`) làm partition key GSI, toàn bộ đơn đang `PAID` có thể tập trung thành một khóa rất nóng. Việc có nhiều tenant không tự giúp phân tán nếu index key bỏ qua tenant.

Một thiết kế có phạm vi tenant:

~~~text
gsiStatusPk = TENANT#t1#STATUS#PAID
~~~

giúp phân chia phần nào giữa tenant, nhưng một tenant lớn vẫn có thể có key rất nóng. Khi thực sự cần throughput cao, có thể **write shard** theo một số bucket:

~~~text
TENANT#t1#STATUS#PAID#SHARD#00
TENANT#t1#STATUS#PAID#SHARD#01
...
TENANT#t1#STATUS#PAID#SHARD#07
~~~

Hệ quả: phải `Query` nhiều shard song song có giới hạn, hợp nhất theo `gsiStatusSk` và duy trì cursor riêng cho từng shard. Sharding tăng độ phức tạp và chi phí đọc; chỉ dùng khi có số liệu hotspot, không mặc định thêm tám shard cho mọi tenant.

### 3.3. GSI có thể được thêm vào bảng đang tồn tại

Khác LSI, **GSI có thể tạo sau khi bảng đã hoạt động**, cũng có thể xóa theo quy trình AWS. Khi thêm GSI vào bảng có dữ liệu, DynamoDB thực hiện **backfill** để xây các index entries từ item hiện hữu. Index có trạng thái tạo/indexing; không triển khai reader production như thể index đã có đầy đủ ngay sau request tạo thành công.

Trong quá trình tạo GSI, cần theo dõi tiến độ, capacity và errors. Các item đang ghi mới/cập nhật cũng tạo chi phí duy trì index; hot key hoặc thiếu capacity có thể gây throttling ngay cả khi bảng gốc có capacity dư.

### 3.4. Chỉ đọc eventual consistency

GSI không hỗ trợ `ConsistentRead=true`. Sau khi ghi bảng thành công:

~~~mermaid
sequenceDiagram
    participant A as Java API
    participant T as Orders table
    participant I as GSI_ByStatus
    A->>T: Update status PENDING -> PAID
    T-->>A: Write success
    Note over T,I: GSI cập nhật bất đồng bộ
    A->>I: Query PAID ngay
    I-->>A: Có thể chưa thấy đơn mới
    Note over T,I: GSI bắt kịp sau đó
    A->>I: Query lại
    I-->>A: Quan sát projection mới
~~~

Một GSI query thành công trả tập rỗng **không phải** bằng chứng bảng gốc chưa có item. Nếu endpoint yêu cầu đọc thấy lần ghi vừa commit, dùng `GetItem`/`Query` trên bảng với strong consistency khi có đủ primary key, hoặc một cơ chế đọc/đối soát theo mốc trạng thái thích hợp. Không cố bật `ConsistentRead=true` cho GSI: yêu cầu đó không được hỗ trợ.

## 4. LSI: giữ cùng partition key, thay sort key

### 4.1. Điều kiện bắt buộc

**Local secondary index** phải có:

- Partition key **giống hệt** partition key của bảng.
- Một sort key **khác** sort key bảng, lấy từ một thuộc tính scalar String/Number/Binary phù hợp.
- LSI được khai báo **khi tạo bảng**; không thêm LSI vào bảng đã tồn tại theo thao tác cập nhật index thông thường.

Ví dụ:

~~~text
Base:
  PK = TENANT#t1#CUSTOMER#c19
  SK = ORDER#2026-11-29T09:10:00Z#o108

LSI_ByAmount:
  PK = TENANT#t1#CUSTOMER#c19   (giữ nguyên)
  amountMinor = 255000          (sort key thay thế)
~~~

Query theo LSI giúp tìm đơn giá trị từ 200.000 đến 500.000 **trong một khách đã biết**. Không thể dùng LSI để tìm tất cả đơn theo status của mọi khách/tenant nếu không biết `PK` bảng: muốn thay đổi ranh giới partition cần GSI hoặc thiết kế bảng khác.

### 4.2. LSI hỗ trợ strongly consistent read

Khi Query LSI, có thể chọn `ConsistentRead=true` hoặc `false`. Điều này hữu ích cho những query theo một partition cần dữ liệu mới nhất đã được ghi thành công, với các điều kiện consistency thông thường của DynamoDB trong phạm vi Region/table.

LSI **không đồng nghĩa** snapshot/giao dịch ACID bao trùm nhiều lần Query hoặc một giao dịch nhiều item. Nếu cập nhật nhiều items độc lập rồi đọc qua LSI, yêu cầu atomicity của toàn nhóm cần một thiết kế giao dịch riêng.

### 4.3. Giới hạn item collection 10 GB

Nếu một bảng có **bất kỳ LSI nào**, một *item collection* gồm các item của bảng và các index entries của LSI có cùng giá trị **base partition key**, với giới hạn **10 GB cho mỗi giá trị partition key**.

~~~text
PK = TENANT#t1#CUSTOMER#c19
  Base table items:        7.5 GB
  LSI_ByAmount entries:   1.2 GB
  LSI khác:               0.7 GB
  Tổng item collection:   9.4 GB
~~~

Những con số trên chỉ minh họa. Khi vượt giới hạn, DynamoDB có thể trả `ItemCollectionSizeLimitExceededException` khiến thao tác tăng collection không hoàn tất. Dữ liệu của các partition key khác vẫn có thể được ghi nếu không vướng giới hạn của chúng.

**Không áp giới hạn item collection 10 GB của LSI cho GSI hoặc mọi bảng DynamoDB.** Nó là ràng buộc thiết kế **của bảng có LSI**. Nếu một partition key có thể lớn vô hạn, hãy xét lại key/bucket, phân vùng dữ liệu theo thời gian hoặc chọn GSI thay vì LSI.

### 4.4. Chọn LSI hay GSI khi đã có bảng production?

LSI phải được khai báo lúc `CreateTable`. Nếu bảng đang tồn tại chưa có LSI, bạn **không thể chỉ gọi `UpdateTable` để thêm LSI**. Cần cân nhắc:

- Thiết kế GSI có partition key phù hợp, nếu các bảo đảm eventual consistency được chấp nhận.
- Tạo bảng mới và migration/backfill sang schema có LSI, rồi chuyển traffic có kiểm soát.
- Đổi access pattern hoặc tổ chức lại khóa chính nếu yêu cầu strong consistency quá quan trọng.

Quyết định này phải được tính **trước khi triển khai bảng mới**, không chỉ khi ứng dụng đã có dữ liệu lớn.

## 5. So sánh GSI và LSI theo tiêu chí vận hành

| Tiêu chí | GSI | LSI |
|---|---|---|
| Partition key | Có thể khác bảng gốc | **Phải giống** bảng gốc |
| Sort key | Tùy chọn, có thể khác bảng | **Bắt buộc khác** sort key bảng |
| Phạm vi truy vấn | Trên các partition của bảng, theo GSI key | Bên trong một base partition key |
| Thời điểm tạo | Khi tạo bảng hoặc thêm sau | **Chỉ lúc tạo bảng** |
| Có thể xóa riêng index? | Có, theo quy trình quản lý GSI | Không thể xóa riêng khỏi bảng đã có |
| Nhất quán đọc | **Eventual only** | Eventual hoặc strong |
| Thuộc tính chưa projected | **Không được DynamoDB tự fetch từ bảng** | Có thể tự fetch từ bảng, phát sinh RCU/latency |
| Capacity provisioned | GSI có năng lực đọc/ghi riêng | Hoạt động index tính vào capacity của bảng |
| Chế độ on-demand | Theo capacity mode của bảng và đơn vị yêu cầu phù hợp | Theo mode của bảng |
| Hotspot | Theo GSI partition key, có thể khác base | Cùng base partition key, vẫn có giới hạn item collection |
| 10 GB item collection | Không áp giới hạn này cho GSI | **Áp cho từng base PK của bảng có LSI** |
| Số lượng phổ biến | Mặc định tối đa 20 GSI/table, có thể thay đổi theo quota | Tối đa 5 LSI/table |
| Ghi vào index | Không trực tiếp; cập nhật từ bảng | Không trực tiếp; cập nhật từ bảng |

Các quota, billing và khả năng cụ thể nên kiểm tra theo Region/account/phiên bản dịch vụ tại thời điểm triển khai. Không trộn **local secondary index** với “index nằm trong cùng application process”: local nói về **cùng partition key của bảng**, không có nghĩa không tốn storage/throughput.

## 6. Projection: dữ liệu nào thực sự có trong index?

### 6.1. Projection là bản sao thuộc tính, không phải Query projection expression

Khi tạo GSI/LSI, bạn chọn **projection type** để xác định thuộc tính được lưu trong index entry.

**Luôn được chiếu tự động:** partition key và sort key của bảng gốc (nếu bảng có sort key), cùng với các thuộc tính làm index key. Những thuộc tính khác tùy cấu hình.

| `ProjectionType` | Dữ liệu được chứa trong index | Đánh đổi |
|---|---|---|
| `KEYS_ONLY` | Base primary keys và index key attributes | Index nhỏ, cập nhật non-key nhẹ hơn, không có dữ liệu hiển thị khác |
| `INCLUDE` | `KEYS_ONLY` + các `NonKeyAttributes` chỉ định | Trả được vài field hay dùng mà không cần đọc bảng; phải quản lý danh sách |
| `ALL` | Tất cả thuộc tính từ item bảng | Query index linh hoạt nhưng storage/write cost có thể tăng mạnh |

Với `GSI_ByStatus`:

~~~text
ProjectionType = INCLUDE
NonKeyAttributes = ["orderId", "amountMinor"]
~~~

Một entry GSI cho item minh họa có:

~~~json
{
  "PK": "TENANT#t1#CUSTOMER#c19",
  "SK": "ORDER#2026-11-29T09:10:00Z#o108",
  "gsiStatusPk": "TENANT#t1#STATUS#PAID",
  "gsiStatusSk": "2026-11-29T09:10:00Z#o108",
  "orderId": "o108",
  "amountMinor": 255000
}
~~~

Trong index này **không có** `deliveryNote`, `version` hoặc `status` trừ khi chúng cũng được đưa vào projection. Dù `status` đã được mã hóa trong `gsiStatusPk`, service không được suy rằng có một attribute độc lập tên `status` trong GSI entry.

### 6.2. Giới hạn projection với INCLUDE

DynamoDB giới hạn số `NonKeyAttributes` trong cấu hình `INCLUDE` (cần chú ý **tổng qua các secondary indexes**; theo tài liệu API, tổng các tên được liệt kê không vượt 100 và một tên được INCLUDE ở hai index được tính hai lần). Với một index, danh sách `NonKeyAttributes` có giới hạn riêng; kiểm tra quota hiện hành khi tạo.

Giới hạn này **không áp cho** `ALL` hoặc `KEYS_ONLY` theo cùng cách. Đừng dùng `ALL` chỉ để “né” giới hạn INCLUDE mà không ước tính kích thước index, chi phí ghi và mức lộ dữ liệu.

### 6.3. Projection có phải là lựa chọn tiết kiệm tuyệt đối không?

Không. Mọi index entry chiếm lưu trữ, mỗi update liên quan index có thể tiêu thụ write capacity. Nếu chọn `ALL` cho item có payload lớn, những thay đổi của các thuộc tính được chiếu có thể làm index phải cập nhật thường xuyên.

Nhưng cũng không nên máy móc chọn `KEYS_ONLY` nếu mỗi lần hiển thị danh sách đều phải truy vấn thêm 50 item từ bảng để lấy các field nhỏ. Cần đo:

~~~text
Chi phí tổng =
  đọc index
  + đọc bảng bổ sung (nếu cần)
  + ghi/duy trì index
  + lưu trữ
  + chi phí latency/network và vận hành
~~~

Đây là công thức khái niệm, không phải biểu phí chính thức. Giá thực tế phụ thuộc Region, billing mode, số byte/item, consistency và lượng truy cập.

### 6.4. `ProjectionExpression` trong Query không sửa projection của index

Ví dụ:

~~~text
Query GSI với ProjectionExpression="orderId, amountMinor"
~~~

chỉ chọn một phần của **các field đã có thể được trả từ index**. Nó **không yêu cầu DynamoDB tự lấy `deliveryNote` từ bảng** khi query GSI, và không làm index nhỏ đi trên đĩa. Với bảng/LSI, projection expression cũng không phải công cụ giảm RCU một cách tương ứng với số trường trả về; chi phí đọc thường dựa trên kích thước item được đọc, không phải số byte response sau khi lọc thuộc tính.

Nhầm lẫn quan trọng cần tránh:

- **Index projection:** thuộc tính được lưu/cập nhật trong GSI/LSI từ lúc cấu hình.
- **ProjectionExpression:** thuộc tính client yêu cầu trả trong một lần `GetItem`/`Query`/`Scan`.
- **FilterExpression:** điều kiện lọc **sau khi DynamoDB đã đọc** tập item phù hợp với key condition.

Ba khái niệm khác nhau về mục đích, thời điểm và chi phí.

## 7. Quy tắc Query: KeyCondition khác FilterExpression

### 7.1. Một index chỉ hiệu quả khi Query dùng index key

Với GSI `GSI_ByStatus`:

~~~text
GSI partition key = gsiStatusPk
GSI sort key      = gsiStatusSk
~~~

Một `Query` hiệu quả có điều kiện:

~~~text
gsiStatusPk = "TENANT#t1#STATUS#PAID"
AND begins_with(gsiStatusSk, "2026-11")
~~~

Điều kiện khóa cần có **phép bằng trên partition key** của index; sort key có thể dùng phép so sánh/range hoặc `begins_with` phù hợp kiểu dữ liệu. Query không thể thay key condition bằng “WHERE status = PAID” trên mọi item mà vẫn tự trở thành một lookup theo index.

### 7.2. FilterExpression không giảm tập item được đọc trước

Giả sử query theo:

~~~text
gsiStatusPk = "TENANT#t1#STATUS#PAID"
FilterExpression: amountMinor > 1000000
~~~

DynamoDB đọc các index entries theo điều kiện khóa rồi **mới lọc**. Những entry bị filter loại vẫn có thể tiêu thụ read capacity. Vì thế:

- `FilterExpression` hữu ích để loại các kết quả ít phù hợp khi tập dữ liệu theo key đã nhỏ.
- Nó không phải index mới cho `amountMinor`; nếu lọc giá trị đơn liên tục trên tập lớn, cần thiết kế index key khác, bucket hoặc mô hình truy vấn riêng.
- Một trang Query có thể trả **0 items nhưng vẫn có `LastEvaluatedKey`** khi filter loại hết item trong trang đã đọc.

### 7.3. `Limit` và giới hạn trang 1 MB

DynamoDB `Query` trả tối đa khoảng **1 MB dữ liệu được đánh giá trong một phản hồi**. `Limit=50` giới hạn **số item được đánh giá trước khi lọc**, không cam kết “50 items sau FilterExpression”, cũng không cam kết tải toàn bộ 50 khi đạt giới hạn byte.

Để phân trang đúng:

1. Gọi `Query` với cùng `tableName/indexName/keyConditionExpression`.
2. Đọc `response.items()`; không suy ra đã hết chỉ vì trang trả ít item.
3. Lấy `response.lastEvaluatedKey()`.
4. Nếu map này còn phần tử, gọi Query tiếp với `exclusiveStartKey` đúng map đó.
5. Chỉ kết thúc khi không còn `LastEvaluatedKey`.

Một `LastEvaluatedKey` không rỗng có nghĩa **đã dừng tại ranh giới trang**, không bảo đảm chắc chắn còn một item match ở trang sau. Mỗi trang cần xử lý deadline, cursor và giới hạn số request.

### 7.4. Secondary index không phải `GetItem`

`GetItem` yêu cầu **khóa chính của bảng**. Để đọc theo GSI/LSI, dùng `Query` (hoặc `Scan` khi thật cần và có ngân sách), đặt `indexName`. Không gọi `GetItem` với `gsiStatusPk` và hy vọng DynamoDB tự đoán index.

Nếu GSI projection có base PK và SK, ứng dụng có thể lấy chúng để `GetItem` bảng gốc. Cách này hợp lý cho một số luồng “GSI làm locator”, nhưng đọc bảng bổ sung tạo network round-trips và chi phí, đồng thời **không khắc phục item thiếu hoàn toàn khỏi GSI vì replication lag**.

## 8. AWS SDK for Java 2.x: lifecycle của client và schema

### 8.1. Client dùng chung, đóng lúc shutdown

Ví dụ dùng low-level SDK v2 để thao tác tường minh với `AttributeValue`:

~~~java
import software.amazon.awssdk.auth.credentials.DefaultCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

public final class DynamoDbProvider implements AutoCloseable {
    private final DynamoDbClient client;

    public DynamoDbProvider() {
        this.client = DynamoDbClient.builder()
                .region(Region.AP_SOUTHEAST_1)
                .credentialsProvider(DefaultCredentialsProvider.create())
                .build();
    }

    public DynamoDbClient client() {
        return client;
    }

    @Override
    public void close() {
        client.close();
    }
}
~~~

`AP_SOUTHEAST_1` là Region minh họa, không mặc định phù hợp mọi dự án. Sử dụng credentials chain/IAM role của deployment, tránh hardcode access key/secret hoặc log toàn bộ request. `DynamoDbClient` là đối tượng dùng chung cho nhiều request theo lifecycle ứng dụng; không tạo một client HTTP/AWS SDK mới cho mỗi lệnh Query.

Nếu ứng dụng dùng `DynamoDbEnhancedClient`, hãy hiểu việc mapping entity/index schema của enhanced client vẫn phải phù hợp đúng key attributes; Enhanced Client **không tự tạo** một GSI theo bất kỳ thuộc tính nào được đánh dấu bằng annotation khi bảng đã tồn tại.

### 8.2. Tạo bảng có một GSI và một LSI

Đoạn sau minh họa **tạo bảng mới trên môi trường thử** bằng AWS SDK for Java 2.x. Không chạy trực tiếp trên AWS account production nếu chưa có quyền và kế hoạch hạ tầng.

~~~java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;

public final class OrdersSchema {
    private static KeySchemaElement key(String name, KeyType type) {
        return KeySchemaElement.builder()
                .attributeName(name)
                .keyType(type)
                .build();
    }

    private static AttributeDefinition attribute(
            String name, ScalarAttributeType type
    ) {
        return AttributeDefinition.builder()
                .attributeName(name)
                .attributeType(type)
                .build();
    }

    public static void create(DynamoDbClient client) {
        var localByAmount = LocalSecondaryIndex.builder()
                .indexName("LSI_ByAmount")
                .keySchema(
                        key("PK", KeyType.HASH),
                        key("amountMinor", KeyType.RANGE))
                .projection(Projection.builder()
                        .projectionType(ProjectionType.KEYS_ONLY)
                        .build())
                .build();

        var globalByStatus = GlobalSecondaryIndex.builder()
                .indexName("GSI_ByStatus")
                .keySchema(
                        key("gsiStatusPk", KeyType.HASH),
                        key("gsiStatusSk", KeyType.RANGE))
                .projection(Projection.builder()
                        .projectionType(ProjectionType.INCLUDE)
                        .nonKeyAttributes("orderId", "amountMinor")
                        .build())
                .build();

        CreateTableRequest request = CreateTableRequest.builder()
                .tableName("Orders")
                .attributeDefinitions(
                        attribute("PK", ScalarAttributeType.S),
                        attribute("SK", ScalarAttributeType.S),
                        attribute("amountMinor", ScalarAttributeType.N),
                        attribute("gsiStatusPk", ScalarAttributeType.S),
                        attribute("gsiStatusSk", ScalarAttributeType.S))
                .keySchema(
                        key("PK", KeyType.HASH),
                        key("SK", KeyType.RANGE))
                .localSecondaryIndexes(localByAmount)
                .globalSecondaryIndexes(globalByStatus)
                .billingMode(BillingMode.PAY_PER_REQUEST)
                .build();

        client.createTable(request);
        // Đợi table và các index tới trạng thái thích hợp
        // trước khi triển khai Query; không dùng sleep cố định.
    }
}
~~~

Giải thích:

- `attributeDefinitions(...)` chỉ liệt kê những thuộc tính **tham gia key schema của bảng/index**, không phải mọi thuộc tính của item. DynamoDB không cần bạn khai báo schema cố định cho `deliveryNote`.
- Bảng có `PK+SK`. LSI **bắt buộc** cùng `PK` và dùng `amountMinor` làm sort key khác.
- GSI có `gsiStatusPk` và `gsiStatusSk` tách biệt.
- Với mode `PAY_PER_REQUEST`, không truyền `ProvisionedThroughput` riêng. Với mode provisioned, cần thiết lập capacity phù hợp cho bảng và GSI.
- `ProjectionType.KEYS_ONLY` cho LSI nghĩa là key bảng/index tự được chiếu, không có `deliveryNote`.
- `ProjectionType.INCLUDE` cho GSI copy thêm `orderId` và `amountMinor`. Base keys và GSI keys **đã tự động có**.
- GSI/LSI phải có tên duy nhất trong bảng; index key attributes phải dùng loại String, Number hoặc Binary đúng khai báo.
- Lệnh tạo bảng là thao tác hạ tầng có độ trễ; nên quản lý qua IaC/deployment process và chờ trạng thái **ACTIVE** phù hợp trước khi đưa traffic vào.

**Không áp logic này để “thêm LSI” trên bảng đã tồn tại:** yêu cầu đó cần thiết kế bảng/migration mới. Cũng không được tạo các index chỉ vì có tên thuộc tính: mọi index phải phục vụ query thật và có capacity budget.

### 8.3. Tài nguyên, retry và timeouts của SDK

`DynamoDbClient` mặc định sử dụng cơ chế retry của AWS SDK cho lỗi phù hợp. Với throughput throttling, dùng retry có exponential backoff/jitter theo cấu hình và ngân sách end-to-end. Một request write có thể đã đến DynamoDB nhưng response bị mất; **retry không tự biến mọi thao tác thành idempotent**, nhất là cập nhật bộ đếm, tạo ID mới hoặc gọi dịch vụ ngoài.

Trong production:

- Tạo client theo application scope, đóng khi shutdown.
- Dùng IAM least privilege cho đúng bảng/index, tách quyền mô tả schema khỏi quyền đọc/ghi.
- Đặt API call timeout và attempt timeout phù hợp SLA, đồng thời giám sát SDK retries.
- Không dùng `Scan` thường xuyên rồi chỉ tăng retry khi bị throttling; sửa access pattern hoặc capacity.
- Với DynamoDB Local/test endpoint, có thể dùng endpoint override **chỉ trong cấu hình test**, không ghi cấu hình giả đó vào production.

## 9. Java Query GSI: chỉ đọc các thuộc tính được chiếu

### 9.1. DTO của danh sách đơn hàng

GSI projection `INCLUDE(orderId, amountMinor)` đủ cho một giao diện danh sách:

~~~java
import java.math.BigInteger;

public record OrderCard(
        String orderId,
        BigInteger amountMinor,
        String basePartitionKey,
        String baseSortKey
) {}
~~~

`BigInteger` trong DTO biểu diễn đơn vị tiền nhỏ nhất (integer) mà không có mất chính xác do `double`. Nếu hợp đồng tiền tệ giới hạn ở Java `long`, có thể parse long với validation và xử lý overflow. Tên field `amountMinor` chỉ hợp lệ nếu thống nhất currency/unit với API; không suy ra currency từ một số nguyên.

### 9.2. Repository Java Query theo status và tháng

~~~java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;

import java.math.BigInteger;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class OrderStatusIndexReader {
    public record Page(
            List<OrderCard> items,
            Map<String, AttributeValue> nextKey
    ) {}

    private final DynamoDbClient client;

    public OrderStatusIndexReader(DynamoDbClient client) {
        this.client = Objects.requireNonNull(client);
    }

    private static AttributeValue s(String value) {
        return AttributeValue.builder().s(value).build();
    }

    public Page listStatusByMonth(
            String authenticatedTenantId,
            String status,
            String yearMonthPrefix,
            Map<String, AttributeValue> startKey
    ) {
        Objects.requireNonNull(authenticatedTenantId);
        if (!List.of("PENDING", "PAID", "CANCELLED")
                .contains(status)) {
            throw new IllegalArgumentException("invalid status");
        }
        if (yearMonthPrefix == null
                || !yearMonthPrefix.matches("[0-9]{4}-[0-9]{2}")) {
            throw new IllegalArgumentException("invalid YYYY-MM");
        }

        String indexPk = "TENANT#" + authenticatedTenantId
                + "#STATUS#" + status;

        QueryRequest.Builder request = QueryRequest.builder()
                .tableName("Orders")
                .indexName("GSI_ByStatus")
                .keyConditionExpression(
                        "#gpk = :pk AND begins_with(#gsk, :month)")
                .expressionAttributeNames(Map.of(
                        "#gpk", "gsiStatusPk",
                        "#gsk", "gsiStatusSk"))
                .expressionAttributeValues(Map.of(
                        ":pk", s(indexPk),
                        ":month", s(yearMonthPrefix)))
                .consistentRead(false)
                .scanIndexForward(false)
                .limit(50)
                .returnConsumedCapacity(
                        ReturnConsumedCapacity.TOTAL);

        if (startKey != null && !startKey.isEmpty()) {
            request.exclusiveStartKey(startKey);
        }

        QueryResponse response = client.query(request.build());
        List<OrderCard> cards = response.items().stream()
                .map(item -> new OrderCard(
                        item.get("orderId").s(),
                        new BigInteger(item.get("amountMinor").n()),
                        item.get("PK").s(),
                        item.get("SK").s()))
                .toList();

        return new Page(cards, response.lastEvaluatedKey());
    }
}
~~~

Giả định:

1. `authenticatedTenantId` đã được xác minh ở tầng HTTP/service. Nên validate/encode định dạng ID trước khi ghép key.
2. `yearMonthPrefix` khớp dạng đầu của `gsiStatusSk` theo UTC và dữ liệu đã được writer chuẩn hóa. Reader yêu cầu tháng YYYY-MM nhưng không kiểm tra tháng hợp lệ 01–12; production cần validation đầy đủ.
3. Chỉ các item có **đủ GSI key attributes đúng kiểu** mới hiện trong chỉ mục này. Nếu writer quên `gsiStatusPk` hoặc `gsiStatusSk`, Query có thể thiếu đơn.
4. `orderId` và `amountMinor` được cấu hình projected; `PK` và `SK` luôn được tự động chiếu. Vì vậy code có thể map đủ `OrderCard` mà không gọi bảng.
5. `consistentRead(false)` thể hiện rõ GSI chỉ eventual; **không** thay bằng `true`.
6. `lastEvaluatedKey()` được giữ nguyên khi gọi trang kế tiếp. Đừng tạo cursor chỉ từ `gsiStatusSk` vì GSI có thể có nhiều items trùng sort key và cursor DynamoDB còn chứa thông tin key gốc.
7. `Query` là hoạt động có tính phí/throughput; `limit(50)` và 1 MB cap buộc caller xử lý tiếp nếu muốn tải hết trang nghiệp vụ.

Đây là mẫu low-level SDK: Java compiler cần dependency `software.amazon.awssdk:dynamodb` và Java phiên bản hỗ trợ `record`/`Stream.toList()`. Các snippets được coi là các file Java cùng package hoặc cần import kiểu record tương ứng.

### 9.3. Không gửi raw `LastEvaluatedKey` từ trình duyệt mà không kiểm soát

`LastEvaluatedKey` chứa thông tin key/cursor của truy vấn. API nên đóng gói nó thành **opaque token** có kiểm tra tính toàn vẹn và ràng buộc:

~~~text
Token payload:
  indexName
  tenantId từ auth context
  status + YYYY-MM
  scanIndexForward
  LastEvaluatedKey
  schema/token version
  expiry

Token = encode(payload) + integrity protection (HMAC/signature)
~~~

Trước khi dùng cursor, kiểm tra signature, TTL, scope tenant và query parameters để chống việc client sửa key/cursor hoặc dùng token của tenant khác. Nếu token có thông tin nhạy cảm, cần mã hóa theo policy thay vì chỉ Base64.

Đối với Query nhiều shard, một token duy nhất phải chứa **trạng thái cursor của mỗi shard** cùng quy tắc merge/sort. Token không nên chứa AWS credentials.

## 10. Java Query LSI: có thể đọc mạnh và fetch từ bảng

### 10.1. Query theo `PK` và khoảng số tiền

Với `LSI_ByAmount`, index sort key là `amountMinor` (Number). Ví dụ muốn xem các đơn từ 200.000 đến 500.000 đơn vị tiền nhỏ nhất trong **đúng khách**:

~~~java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;
import java.util.Map;

public final class CustomerAmountIndexReader {
    private final DynamoDbClient client;

    public CustomerAmountIndexReader(DynamoDbClient client) {
        this.client = client;
    }

    private static AttributeValue text(String value) {
        return AttributeValue.builder().s(value).build();
    }

    private static AttributeValue number(long value) {
        return AttributeValue.builder()
                .n(Long.toString(value)).build();
    }

    public QueryResponse queryAmountRange(
            String authenticatedTenantId,
            String customerId,
            long minAmount,
            long maxAmount
    ) {
        if (minAmount < 0 || minAmount > maxAmount) {
            throw new IllegalArgumentException("invalid amount range");
        }
        String basePk = "TENANT#" + authenticatedTenantId
                + "#CUSTOMER#" + customerId;

        QueryRequest request = QueryRequest.builder()
                .tableName("Orders")
                .indexName("LSI_ByAmount")
                .keyConditionExpression(
                        "#pk = :pk AND #amount BETWEEN :lo AND :hi")
                .expressionAttributeNames(Map.of(
                        "#pk", "PK",
                        "#amount", "amountMinor"))
                .expressionAttributeValues(Map.of(
                        ":pk", text(basePk),
                        ":lo", number(minAmount),
                        ":hi", number(maxAmount)))
                .consistentRead(true)
                .scanIndexForward(false)
                .limit(25)
                .returnConsumedCapacity(
                        ReturnConsumedCapacity.TOTAL)
                .build();

        return client.query(request);
    }
}
~~~

**Lưu ý:** Kết quả ở đây chỉ bao gồm những attributes được project vào LSI (với `KEYS_ONLY` gồm base PK, base SK và `amountMinor`), vì Query chưa yêu cầu bổ sung khác. Nếu muốn `deliveryNote`, LSI có thể đọc từ bảng gốc, nhưng phát sinh latency/read cost.

### 10.2. LSI có thể yêu cầu field chưa projected

Ví dụ ở một màn hình hiếm khi dùng `deliveryNote`:

~~~java
QueryRequest request = QueryRequest.builder()
        .tableName("Orders")
        .indexName("LSI_ByAmount")
        .keyConditionExpression(
                "#pk = :pk AND #amount >= :min")
        .projectionExpression(
                "#pk, #sk, #amount, #note")
        .expressionAttributeNames(Map.of(
                "#pk", "PK",
                "#sk", "SK",
                "#amount", "amountMinor",
                "#note", "deliveryNote"))
        .expressionAttributeValues(Map.of(
                ":pk", text(basePk),
                ":min", number(200000)))
        .consistentRead(true)
        .build();
~~~

Vì `deliveryNote` không được chiếu vào LSI, DynamoDB có thể tự **fetch item từ bảng** để trả field này. Do vậy:

- Truy vấn không chỉ tính đến bytes của LSI entry.
- Chi phí đọc và độ trễ có thể tăng; việc fetch item gốc tốn read capacity.
- Nếu màn hình cần field này trong mọi request, cân nhắc projection `INCLUDE` khi **tạo bảng** (không đổi projection LSI đã tồn tại bằng UpdateTable).
- Nếu chỉ cần field thỉnh thoảng, projection `KEYS_ONLY` + fetch có thể hợp lý.

**Đối lập quan trọng:** Nếu thêm `#note` vào `ProjectionExpression` của **GSI_ByStatus** mà field không nằm trong projection của GSI, DynamoDB không tự fetch từ bảng; truy vấn không thể lấy field chưa được chiếu theo cách đó. Muốn đọc thông tin này, `GetItem` theo base PK/SK hoặc thay chiến lược GSI/projection.

### 10.3. Khi nào strong consistency ở LSI không giải quyết bài toán?

Nếu một item được ghi vào bảng và LSI trong cùng Region, `ConsistentRead=true` là một lựa chọn đúng cho query LSI. Nhưng:

- Nó không tạo một transaction nhiều lần đọc độc lập.
- Nó không giúp truy vấn **cross-partition** nếu bạn chưa biết base `PK`.
- Nó không sửa lỗi application tính sai `amountMinor` hoặc ghép sai tenant key.
- Nó không bảo đảm replica của **global tables xuyên Region** đều quan sát ngay một write theo mọi chế độ replication; cần xem consistency mode của global tables riêng.
- Nó không làm cho `GSI_ByStatus` trở thành strongly consistent.

Chọn LSI vì đúng access pattern và consistency contract, không phải vì “local = rẻ hơn GSI” trong mọi trường hợp.

## 11. Sparse index: chỉ đưa những item đủ điều kiện vào GSI

### 11.1. Một item không bắt buộc xuất hiện trong mọi GSI

GSI chỉ chứa entry của item khi các thuộc tính index key bắt buộc hiện diện và có kiểu dữ liệu hợp lệ. Nếu GSI gồm partition key và sort key, item thiếu một trong hai sẽ không có entry.

Giả sử màn hình vận hành chỉ cần danh sách **đơn đang mở**. Ta có thể xây chỉ mục:

~~~text
GSI_OpenOrders:
  openPk = TENANT#t1#OPEN
  openSk = 2026-11-29T09:10:00Z#o108

Chỉ item PENDING/PROCESSING có openPk và openSk.
Item PAID/CANCELLED không có hai thuộc tính ấy.
~~~

Khi đơn chuyển sang `PAID`, writer **REMOVE** hai thuộc tính `openPk` và `openSk` trên item bảng; DynamoDB cập nhật GSI dẫn xuất để loại entry cũ. Đây là **sparse GSI**, giúp chỉ mục nhỏ hơn nếu tập item cần truy vấn chiếm một tỷ lệ thấp.

Ví dụ 2% trong 100 triệu đơn đang mở:

| Phương án | Tập index logic | Đánh đổi |
|---|---|---|
| GSI cho mọi trạng thái | Gần 100 triệu item có index key | Hỗ trợ mọi trạng thái nhưng storage/write amplification cao |
| GSI chỉ đơn mở | Khoảng 2 triệu item theo giả định | Nhỏ hơn, thích hợp dashboard vận hành |
| `Scan` và filter | Đọc nhiều item rồi loại phần lớn | Thường đắt/chậm khi gọi thường xuyên |

Con số là ví dụ, chi phí thực phụ thuộc item size, số lần đổi trạng thái và throughput. **Sparse không tạo strong consistency**: đơn vừa mở có thể chưa xuất hiện, đơn vừa đóng có thể còn tạm trong index do độ trễ cập nhật. Với quyết định trừ tồn kho/cấp quyền, kiểm tra/ghi điều kiện ở bảng nguồn.

### 11.2. Key attributes phải ổn định và hợp kiểu

GSI/LSI key attributes phải dùng scalar key type String, Number hoặc Binary. Không đặt List/Map/Set trực tiếp làm partition/sort key. Nếu writer ghi `gsiStatusSk` dạng Number trong khi key schema yêu cầu String, có thể gặp lỗi schema/validation.

Nên dùng key codec/mapper đã kiểm thử:

~~~text
statusPk(tenantId, status) -> "TENANT#t1#STATUS#PAID"
statusSk(instant, orderId) -> "2026-11-29T09:10:00Z#o108"
amountMinor(number) -> DynamoDB Number "255000"
~~~

Nếu cần lập chỉ mục từng phần tử của một List hoặc Set, thiết kế item/key scalar dẫn xuất theo access pattern; DynamoDB secondary index không phải search index tự động trên mọi phần tử collection.

## 12. Cập nhật trạng thái và khóa GSI trong cùng một item mutation

### 12.1. Lỗi denormalization khi ghi tách rời

Sai:

~~~text
UpdateItem #1: SET status = "PAID"
UpdateItem #2: SET gsiStatusPk = "TENANT#t1#STATUS#PAID"
~~~

Nếu Java service chết giữa hai request, bảng có `status=PAID` nhưng vẫn mang `gsiStatusPk` của `PENDING`. Đây là **lỗi ứng dụng**, không chỉ là propagation lag của GSI.

Nếu hai thuộc tính nằm trong **cùng item**, cập nhật `status`, GSI keys và `version` trong **một `UpdateItem` có điều kiện** để tránh trạng thái trung gian trong item nguồn.

### 12.2. Java `UpdateItem` với optimistic concurrency

~~~java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;
import java.util.Map;

public final class OrderStatusWriter {
    private final DynamoDbClient client;

    public OrderStatusWriter(DynamoDbClient client) {
        this.client = client;
    }

    private static AttributeValue s(String value) {
        return AttributeValue.builder().s(value).build();
    }

    private static AttributeValue n(long value) {
        return AttributeValue.builder().n(Long.toString(value)).build();
    }

    public UpdateItemResponse markPaid(
            String basePk,
            String baseSk,
            String newStatusPk,
            String newStatusSk,
            long expectedVersion
    ) {
        if (expectedVersion < 1) {
            throw new IllegalArgumentException("invalid version");
        }
        long nextVersion = Math.addExact(expectedVersion, 1);

        UpdateItemRequest request = UpdateItemRequest.builder()
                .tableName("Orders")
                .key(Map.of(
                        "PK", s(basePk),
                        "SK", s(baseSk)))
                .updateExpression(
                        "SET #status = :paid, " +
                        "#gpk = :newPk, #gsk = :newSk, " +
                        "#version = :next")
                .conditionExpression(
                        "#status = :pending AND #version = :expected")
                .expressionAttributeNames(Map.of(
                        "#status", "status",
                        "#gpk", "gsiStatusPk",
                        "#gsk", "gsiStatusSk",
                        "#version", "version"))
                .expressionAttributeValues(Map.of(
                        ":paid", s("PAID"),
                        ":pending", s("PENDING"),
                        ":newPk", s(newStatusPk),
                        ":newSk", s(newStatusSk),
                        ":expected", n(expectedVersion),
                        ":next", n(nextVersion)))
                .returnValues(ReturnValue.ALL_NEW)
                .returnConsumedCapacity(
                        ReturnConsumedCapacity.TOTAL)
                .build();

        return client.updateItem(request);
    }
}
~~~

Các giới hạn cần nhớ:

- `newStatusPk` và `newStatusSk` phải được xây từ **identity đã xác thực, status và timestamp thống nhất**, không nhận raw key tùy ý từ HTTP.
- `ConditionExpression` chạy trên bảng nguồn; nếu version/status đã đổi, `ConditionalCheckFailedException` thể hiện precondition conflict, không tự là lỗi hạ tầng.
- `UpdateItem` sửa nhiều thuộc tính **trong cùng item** theo ranh giới atomicity DynamoDB; GSI được duy trì **bất đồng bộ** sau đó nên Query vẫn có thể thấy trạng thái trước.
- Khi GSI key đổi, index có thể phải xóa entry cũ và thêm entry mới; có thêm write cost.
- Lệnh chưa quản lý idempotency của thanh toán/việc gửi sự kiện ngoài DynamoDB.

### 12.3. Phân biệt conflict và timeout

~~~java
try {
    writer.markPaid(pk, sk, paidPk, paidSk, expectedVersion);
    // Base UpdateItem đã được chấp nhận.
} catch (ConditionalCheckFailedException conflict) {
    // Reload theo PK/SK để phân loại stale version,
    // state transition sai, hoặc retry đã áp dụng trước đó.
}
~~~

Nếu SDK gặp network timeout **sau khi gửi request**, outcome có thể chưa rõ: đọc item theo base key, so version/request ID và đối soát. Không sinh ID mới hoặc tự nâng expectedVersion cho tới khi update thành công.

### 12.4. Xóa key của sparse index khi đóng đơn

Một `UpdateExpression` có thể dùng cả `SET` và `REMOVE`:

~~~text
SET status = "PAID", version = version + 1
REMOVE openPk, openSk
~~~

Đoạn trên là **pseudocode diễn giải**, không phải update expression chạy được nguyên văn nếu tên trường cần alias và version cần điều kiện. Việc bỏ `openPk/openSk` ngăn entry mới trong sparse index sau khi GSI đồng bộ. Khi đơn mở lại, thêm cả hai key. Nếu chỉ xóa một key, index có thể không lập entry nhưng item có metadata thừa; hãy định nghĩa invariant nhất quán.

## 13. Chi phí: index storage, read capacity và write amplification

### 13.1. Kích thước index

GSI/LSI lưu bản sao key và các thuộc tính được chiếu, cộng overhead. `ALL` có thể làm index to gần bằng bảng hoặc hơn tùy dataset; `KEYS_ONLY` nhỏ nhất; `INCLUDE` nằm giữa theo số field và kích thước.

~~~text
storageIndex ≈ số index entries ×
  (bytes của base keys + index keys
   + projected attributes + overhead)
~~~

Đây là phép ước lượng khái niệm, không phải công thức hóa đơn AWS. Không dùng `sizeof(Java object)` để thay số byte thực lưu trong DynamoDB.

### 13.2. Mỗi base write có thể gây nhiều index writes

~~~text
Update base item
  -> base table write
  -> GSI_ByStatus update nếu key/projected attrs đổi
  -> LSI_ByAmount update nếu key/projected attrs đổi
  -> sparse GSI_OpenOrders insert/delete nếu membership đổi
~~~

Đổi GSI key từ `PENDING` sang `PAID` có thể cần xóa entry cũ và thêm entry mới. Thay một field không được chiếu và không tham gia index key có thể không làm thay đổi GSI entry, dù base table vẫn có write cost.

WCU/write request units được làm tròn theo kích thước item/index entry phù hợp (thường theo bước 1 KB cho standard writes). Nếu projected fields mới chỉ thêm ít byte mà entry vẫn nằm dưới cùng ngưỡng capacity, chi phí ghi của một entry có thể không thay đổi; nhưng storage, network và số lần index update vẫn cần đo.

### 13.3. GSI read capacity khác LSI

Query GSI tính read capacity từ **GSI**; với provisioned mode GSI có read/write throughput riêng. Query LSI và việc fetch nonprojected attributes từ bảng được tính trên capacity **của bảng** theo cơ chế tương ứng.

AWS SDK có thể yêu cầu thông tin consumption:

~~~java
QueryRequest request = QueryRequest.builder()
        .tableName("Orders")
        .indexName("GSI_ByStatus")
        .keyConditionExpression("#gpk = :pk")
        .expressionAttributeNames(
                Map.of("#gpk", "gsiStatusPk"))
        .expressionAttributeValues(
                Map.of(":pk", AttributeValue.builder()
                        .s("TENANT#t1#STATUS#PAID").build()))
        .returnConsumedCapacity(ReturnConsumedCapacity.INDEXES)
        .build();

QueryResponse response = client.query(request);
ConsumedCapacity consumed = response.consumedCapacity();
// Đối chiếu capacity bảng/index với AWS metrics và billing.
~~~

Không lấy một test với 10 items rồi ngoại suy thẳng cho hàng trăm triệu items; cần đo theo phân bố kích thước, read consistency, filter, item collection và số lần cập nhật index.

### 13.4. GSI back-pressure có thể throttle bảng gốc

**GSI thiếu capacity hoặc có hot partition có thể làm write lên bảng gốc bị throttling** ngay cả khi base table còn dư throughput.

~~~mermaid
flowchart LR
    API["Java UpdateItem Orders"]
    T["Base table\nPK phân bố đều"]
    G["GSI_ByStatus\nstatusPk nóng"]
    X["Write bị throttle\nGSI back-pressure"]
    API --> T --> G --> X
~~~

Nếu index key chỉ là `PAID`, tất cả đơn PAID có thể tập trung rất lớn; partition distribution của GSI **độc lập** với distribution của bảng. Theo dõi throttling reason (index write provisioned, on-demand max, key-range/hot partition, account limit) và index metrics chứ không chỉ nhìn tổng WCU bảng.

### 13.5. Bảng chọn projection bằng workload

| Workload | Projection nên thử | Cần đo |
|---|---|---|
| Dashboard cần orderId + amountMinor | `INCLUDE` hai trường | Extra write/storage vs số lượt GET bảng tiết kiệm |
| Chỉ cần base PK/SK làm locator | `KEYS_ONLY` | Chi phí GET bổ sung nếu phải hiển thị nhiều field |
| Gần như mọi query cần toàn item nhỏ | `ALL` có thể hợp lý | Storage/write amplification, consistency |
| Item có payload lớn, API cần 2 field | `INCLUDE`/`KEYS_ONLY` | Bytes index/network, latency |
| LSI chỉ thỉnh thoảng cần deliveryNote | `KEYS_ONLY` và fetch lúc cần | Read cost/latency của table fetch |

Không có loại projection luôn tối ưu. Với GSI, nếu không project field thì **không thể fetch tự động**; với LSI, có thể fetch nhưng có chi phí. Đây là một đánh đổi kiến trúc, không chỉ là tùy chọn hiển thị.

## 14. Thêm GSI vào bảng đang chạy: backfill và migration

### 14.1. Một quá trình online nhưng không phải tức thời

~~~mermaid
flowchart TD
    A["Xác định access pattern và projection"]
    B["Chuẩn bị writer/key schema/metrics"]
    C["UpdateTable tạo GSI"]
    D["Index CREATING\nDynamoDB backfill"]
    E{"Index ACTIVE\nvà dữ liệu đạt kiểm tra?"}
    F["Reader tiếp tục đường cũ\nhoặc fallback có kiểm soát"]
    G["Canary Query theo GSI"]
    H["Chuyển traffic từng phần"]
    I["Theo dõi throttle/lag/cost"]
    A --> B --> C --> D --> E
    E -->|"Chưa"| F --> E
    E -->|"Rồi"| G --> H --> I
~~~

Trong giai đoạn backfill cần theo dõi `IndexStatus`, index throughput và trạng thái dữ liệu. Không đưa query production vào GSI ngay khi request tạo index được chấp nhận. Việc ACTIVE là điều kiện cần nhưng migration còn phải kiểm tra writer đã có key đúng và dữ liệu cũ đã backfill như mong đợi.

### 14.2. Dữ liệu cũ có thể vi phạm index key schema

Các nguyên nhân phổ biến:

- Item cũ có `gsiStatusSk` là Number trong khi GSI key khai báo String.
- Một số item cũ chưa có `gsiStatusPk` nên **không có entry** (sparse theo dữ liệu).
- Writer cũ dùng timezone cục bộ, writer mới dùng UTC, khiến sort order khác.
- Thuộc tính `amountMinor` có chỗ là String, chỗ là Number, làm decoder thất bại.
- Item key attribute vượt giới hạn loại/kích thước, khiến backfill có trường hợp vi phạm.

Cần rà soát/sửa dữ liệu, đồng bộ writer version và sử dụng công cụ kiểm tra index key violation nếu phù hợp. Index không tự sinh `gsiStatusPk` từ `status` cho tất cả dữ liệu lịch sử.

### 14.3. Đổi projection hoặc LSI

Không xem `ProjectionType`/`NonKeyAttributes` của GSI đã tồn tại như một setting có thể đổi ngay tại chỗ. Nếu cần thêm `deliveryNote`:

1. Tạo GSI mới `GSI_ByStatus_v2` với projection đã kiểm thử.
2. Chờ backfill/ACTIVE, đo read/write cost và chạy canary.
3. Chuyển reader sang v2 theo từng phần, giữ fallback phù hợp.
4. Khi không còn phụ thuộc, xóa GSI cũ theo kế hoạch.

LSI thì **không thêm/xóa riêng trên bảng hiện hữu**: thường cần thiết kế bảng mới và migration. Nếu dùng DynamoDB Streams để copy các cập nhật trong khi migrate, consumer phải idempotent, có checkpoint, xử lý retry/ordering và đối soát cuối cùng.

## 15. Điều chỉ mục không bảo đảm: uniqueness, transaction và RYW

### 15.1. GSI không phải unique constraint

Hai base items khác nhau có thể có cùng giá trị GSI key. Vì vậy:

~~~text
GSI_ByEmail:
  emailNormalized = "user@example.test"

Hai base items khác nhau vẫn có thể cùng emailNormalized.
~~~

Không thực hiện `Query GSI nếu rỗng thì PutItem` để bảo vệ unique email/username: GSI eventual, đồng thời có race giữa lần kiểm tra và ghi.

Với business key phải duy nhất, có thể dùng một **claim/sentinel item** theo canonical email với `ConditionExpression=attribute_not_exists(PK)` ở bảng có key phù hợp, hoặc `TransactWriteItems` tạo claim cùng entity trong ranh giới transaction DynamoDB được hỗ trợ. Cần xử lý retry, quyền sở hữu, đổi email và thu hồi claim.

### 15.2. Read-after-write phải biết đang đọc nguồn nào

~~~text
PUT /orders/O-108/status
   -> UpdateItem trên bảng theo PK/SK và version

GET /orders/O-108
   -> GetItem ConsistentRead=true theo PK/SK

GET /operations/orders?status=PAID
   -> Query GSI eventual, có thể trễ
~~~

Hai API có consistency contract khác nhau dù cùng sử dụng DynamoDB. Một Query GSI rỗng không chứng minh `UpdateItem` trước đã thất bại.

### 15.3. Java `GetItem` với strong read trên bảng

~~~java
import software.amazon.awssdk.services.dynamodb.model.*;

GetItemRequest request = GetItemRequest.builder()
        .tableName("Orders")
        .key(Map.of(
                "PK", AttributeValue.builder().s(basePk).build(),
                "SK", AttributeValue.builder().s(baseSk).build()))
        .consistentRead(true)
        .build();

GetItemResponse response = client.getItem(request);
if (response.hasItem()) {
    // Đọc status/version và kiểm tra tenant/authorization.
} else {
    // Key không tồn tại theo lần đọc thành công, khác lỗi network.
}
~~~

Strong consistency ở đây áp dụng cho **bảng gốc** trong phạm vi tính năng DynamoDB hỗ trợ, không phải GSI. Nếu caller biết base PK/SK, đây là đường đọc thích hợp khi cần xác nhận phiên bản mới nhất sau write.

### 15.4. Transaction trên bảng không biến GSI thành strongly consistent

`TransactWriteItems` có thể thực hiện một tập thao tác trên **các item của bảng** một cách atomic trong những giới hạn dịch vụ. GSI là cấu trúc được DynamoDB duy trì dẫn xuất; transaction lên base table **không** làm cho `Query` GSI trở thành strong read.

Khi MongoDB là nguồn và DynamoDB chỉ giữ projection, transaction DynamoDB cũng không tự commit nguyên tử với MongoDB, Redis, Cassandra hoặc Neo4j. Cần outbox, consumer idempotent, checkpoint và reconciliation cho kiến trúc nhiều kho.

## 16. Lỗi thường gặp: phân biệt lỗi index và thiếu dữ liệu

### 16.1. Bảng phân loại khi dùng Java SDK

| Triệu chứng / nhóm lỗi | Ý nghĩa có thể có | Hành động đúng |
|---|---|---|
| `Query GSI` trả không có item ngay sau `UpdateItem` | GSI chưa bắt kịp hoặc item thiếu index key | Xem consistency contract, kiểm tra bảng nguồn và index keys |
| `ValidationException` khi `ConsistentRead=true` trên GSI | GSI không hỗ trợ strong read | Dùng eventual GSI hoặc base table/LSI khi phù hợp |
| `ValidationException` vì sort key/index key type | Writer dùng sai String/Number/Binary | Sửa mapper và dữ liệu, không retry y nguyên |
| GSI Query yêu cầu field không projected | Không được fetch nonprojected attribute từ GSI | Project từ đầu, dùng `GetItem` hoặc GSI mới |
| `ItemCollectionSizeLimitExceededException` | Item collection của bảng có LSI có thể vượt 10 GB | Phân bucket/archiving, đánh giá migration schema |
| `ProvisionedThroughputExceededException`/`ThrottlingException` | Bảng hoặc GSI bị giới hạn capacity/hot partition | Đọc throttling reasons/ARN, backoff/jitter, sửa key/capacity |
| `ConditionalCheckFailedException` | ConditionExpression không còn thỏa | Xử lý conflict/replay, không coi là timeout |
| `ResourceNotFoundException` | Table/index chưa tồn tại, chưa khả dụng hoặc sai tên/Region | Kiểm tra deployment, status, config và quyền |
| `AccessDeniedException`/lỗi IAM tương đương | Role không đủ quyền để Query index/bảng | Sửa least-privilege policy, không retry mù |
| `DynamoDbException` sau timeout/network | Chưa chắc biết write đã áp dụng chưa | Truy vấn base item/ledger theo stable ID để reconcile |
| `Query` trả 0 sau filter nhưng có cursor | Filter loại hết trong trang đã đọc | Tiếp tục theo `LastEvaluatedKey` hoặc thay access pattern |
| Query LSI rất chậm khi trả `deliveryNote` | LSI fetch nonprojected data từ bảng | Đo consumed capacity, cân nhắc projection/schema |
| Index mới `CREATING` | Backfill chưa hoàn tất | Chờ index `ACTIVE` và kiểm tra dữ liệu trước khi chuyển reader |

Tên exception/response cụ thể có thể khác theo AWS SDK/phiên bản và nguyên nhân. Mấu chốt là **không gom “index chưa trả item” với “item nguồn không tồn tại”**, cũng không biến hết mọi lỗi thành `404`.

### 16.2. Một runbook ngắn để debug GSI query miss

Giả sử API vừa ghi đơn `o108` thành công nhưng `GSI_ByStatus` không hiển thị nó:

1. Xác nhận app đang truy vấn **đúng Region, account, table và indexName**.
2. Kiểm tra base item bằng `GetItem` theo `PK/SK` thật; xác nhận tenant và quyền.
3. Kiểm tra `gsiStatusPk`, `gsiStatusSk` **có đủ, đúng type và đúng codec** hay không.
4. So điều kiện `begins_with` và timezone/case của `gsiStatusSk` với chuỗi lưu thực tế.
5. Kiểm tra index trạng thái `ACTIVE`; nếu mới tạo, xem tiến độ backfill và key violations.
6. Xem GSI replication lag / trạng thái throttling qua metric có sẵn; đọc eventual có thể chậm.
7. Kiểm tra projection: nếu item được tìm thấy nhưng field thiếu, đó có thể là `INCLUDE` không chứa field cần thiết.
8. Kiểm tra logic phân trang: client đã dùng tiếp `LastEvaluatedKey` chưa, có FilterExpression lọc hết một trang không?
9. Nếu tìm bằng tenant/status từ UI, không sử dụng base GetItem để suy ra **tính đầy đủ của toàn danh sách GSI**.
10. Ghi lại trace với query pattern và index name, tránh log toàn bộ PK/PII/token nhạy cảm.

### 16.3. Không xử lý throttling bằng retry vô hạn

Throttling là tín hiệu cần backoff/jitter và nhìn lại capacity/hot partition. Một retry storm của hàng nghìn Java instances có thể làm tình huống xấu hơn.

Các biện pháp:

- Giới hạn concurrency và tổng số attempts theo deadline.
- Dùng cơ chế retry chuẩn của AWS SDK v2 với backoff phù hợp.
- Điều tra **bảng hay GSI** là nguồn throttling bằng metadata lý do; nâng capacity đúng đối tượng nếu cần.
- Với hot GSI key, cân nhắc sharding, giảm write frequency, bucket lại key theo access pattern.
- Đo p95/p99 và tỷ lệ lỗi sau khi thay đổi; không mặc định tăng WCU giải quyết hot key cục bộ.

### 16.4. Giới hạn index projection có thể thành lỗi nghiệp vụ

Nếu màn hình “Chi tiết đơn” dùng Query GSI `INCLUDE(orderId, amountMinor)` rồi cố hiển thị `deliveryNote`, không được xem absence của field trong projection là “khách không có ghi chú giao hàng”. Nó chỉ nghĩa **dữ liệu chưa được đưa vào index**.

Phải phân biệt:

~~~text
Không tồn tại trong bảng nguồn
   !=
Không xuất hiện trong GSI do lag/sparse key
   !=
Không được chiếu vào GSI
   !=
Thuộc tính thật sự không được đặt trên item nguồn
~~~

Mỗi trường hợp có hành động và cách trả lỗi khác nhau; khi liên quan đến quyền, chi phí hoặc thanh toán, sai phân loại có thể gây hậu quả thực tế.

## 17. Kiểm thử GSI, LSI và projection

### 17.1. Ma trận test bắt buộc

| Kịch bản | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Query base table | Có nhiều đơn cùng `PK` | Sắp theo base `SK`, hỗ trợ range trên SK |
| GSI theo status | Các khách khác nhau cùng tenant/status | Query được bằng GSI `gsiStatusPk` không cần biết customer |
| LSI theo amount | Một khách có nhiều mức `amountMinor` | Query theo same `PK` + range/ordering amount |
| GSI read ngay sau ghi | Update status rồi query lập tức | Chấp nhận index có thể trễ; không hứa strong |
| LSI strong read | Update source rồi Query LSI `ConsistentRead=true` | Quan sát theo strong consistency contract trong phạm vi hỗ trợ |
| GSI `ConsistentRead=true` | Cố bật trên Query GSI | Request bị từ chối đúng, không silently đổi mode |
| Projection `KEYS_ONLY` | Query LSI/GSI chỉ yêu cầu keys | Base keys và index key có mặt |
| GSI `INCLUDE` | Query `orderId, amountMinor` | Các field projected trả đúng, không tự fetch `deliveryNote` |
| LSI nonprojected field | Yêu cầu `deliveryNote` từ LSI `KEYS_ONLY` | Có table fetch và chi phí/latency có thể tăng |
| Sparse GSI membership | Item thiếu `openPk` hoặc `openSk` | Không được index; khi bổ sung thì xuất hiện sau propagation |
| Thay GSI key | PENDING → PAID | Entry cũ dần bị xóa, entry mới xuất hiện, không định nghĩa strong handover |
| GSI key type sai | `gsiStatusPk` Number thay vì String | Write validation/violation được phát hiện, không phá reader |
| Trang Query 1 MB | Nhiều items và payload size lớn | Có cursor, đọc tiếp đúng tới hết |
| Filter loại toàn bộ trang | `FilterExpression` không có item match | Có thể items rỗng và cursor vẫn tồn tại |
| Hot GSI partition | Rất nhiều writes chung `gsiStatusPk` | Đo throttling/latency, đánh giá sharding |
| GSI back-pressure | GSI thiếu capacity trong thử nghiệm | Base writes có thể bị throttle, log được nguồn lỗi |
| GSI online backfill | Tạo GSI khi bảng đã có data | Chờ ACTIVE, kiểm tra dữ liệu/violation trước switch |
| LSI gần 10 GB | Mô phỏng/ước lượng item collection lớn | Có cảnh báo trước ngưỡng, kế hoạch archiving/bucket |
| Conditional update | Hai writer cùng expected version | Một writer thắng, writer khác conflict |
| Timeout sau base write | Response bị mất dù write được server áp dụng | Reconcile theo base PK/SK/version, không nhân đôi side effect |
| IAM hạn chế | Role chỉ được Query index được chọn | Phân quyền đúng; không dùng credentials admin trong API |
| Tenant boundary | Client cố dùng cursor/PK của tenant khác | Reject cursor và tenant scope, không rò dữ liệu |

### 17.2. Unit test key codec trước khi viết vào DynamoDB

Để tránh sai format GSI, tách key builder thành hàm thuần:

~~~java
import java.time.Instant;
import java.time.format.DateTimeFormatter;
import java.util.Objects;

public final class OrderIndexKeys {
    private OrderIndexKeys() {}

    public static String statusPk(String tenantId, String status) {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(status);
        // Trước khi gọi, application phải validate charset/length
        // và lấy tenantId từ authenticated context.
        return "TENANT#" + tenantId + "#STATUS#" + status;
    }

    public static String statusSk(
            Instant createdAt,
            String orderId
    ) {
        Objects.requireNonNull(createdAt);
        Objects.requireNonNull(orderId);
        // Contract ví dụ chỉ hỗ trợ timestamp nguyên giây,
        // để chuỗi ISO UTC luôn có cùng độ phân giải/kích thước.
        if (createdAt.getNano() != 0) {
            throw new IllegalArgumentException(
                    "createdAt must have whole-second precision");
        }
        return DateTimeFormatter.ISO_INSTANT.format(createdAt)
                + "#" + orderId;
    }
}
~~~

**Điểm cần kiểm thử:** Hàm trên cố ý **từ chối thời gian có phần dưới giây** để mọi writer cùng dùng một độ phân giải, nhất quán với các key minh họa trong bài. Nếu hệ cần thứ tự mili-giây/micro-giây, phải thay **cả writer lẫn reader** bằng một contract fixed-width UTC tương ứng (ví dụ ISO với đúng ba chữ số mili-giây, hoặc epoch milliseconds đã chuẩn hóa độ rộng). Không dùng `ISO_INSTANT` với số chữ số phần thập phân biến đổi rồi mặc định thứ tự từ điển của key chính xác ở mọi cặp timestamp.

Ví dụ JUnit 5:

~~~java
import org.junit.jupiter.api.Test;
import java.time.Instant;
import static org.junit.jupiter.api.Assertions.*;

public class OrderIndexKeysTest {
    @Test
    void scopedPartitionKey() {
        assertEquals(
                "TENANT#t1#STATUS#PAID",
                OrderIndexKeys.statusPk("t1", "PAID"));
    }

    @Test
    void stableSortKeyForSameInstantAndId() {
        var time = Instant.parse("2026-11-29T09:10:00Z");
        assertEquals(
                OrderIndexKeys.statusSk(time, "o108"),
                OrderIndexKeys.statusSk(time, "o108"));
    }

    @Test
    void wholeSecondsPreserveChronologicalOrder() {
        String earlier = OrderIndexKeys.statusSk(
                Instant.parse("2026-11-29T09:10:00Z"), "o108");
        String later = OrderIndexKeys.statusSk(
                Instant.parse("2026-11-29T09:10:01Z"), "o109");
        assertTrue(earlier.compareTo(later) < 0);
    }

    @Test
    void rejectsFractionalSecondsInsteadOfSilentlyReordering() {
        assertThrows(IllegalArgumentException.class,
                () -> OrderIndexKeys.statusSk(
                        Instant.parse("2026-11-29T09:10:00.100Z"),
                        "o109"));
    }
}
~~~

Hai test cuối xác nhận thứ tự ở độ phân giải **giây** và từ chối dữ liệu không khớp contract. Nếu sản phẩm cần sub-second ordering, triển khai codec fixed-width mới và thêm test cho các mốc `09:10:00.000Z`, `09:10:00.100Z`, `09:10:00.100500Z` trước khi rollout; không tự truncate rồi mất độ chính xác nghiệp vụ.

### 17.3. Integration test với DynamoDB Local

Trong môi trường test cô lập, có thể dùng DynamoDB Local hoặc môi trường AWS thử nghiệm (để kiểm tra đặc tính phân tán/latency thật):

1. Khởi tạo bảng `Orders` với base keys, `GSI_ByStatus` và `LSI_ByAmount` đúng schema.
2. Đợi table/index sẵn sàng; ghi nhiều items cùng base PK, khác sort key.
3. Query base, GSI và LSI với đúng `indexName` và kiểm tra thuộc tính projected.
4. Đọc GSI chỉ những field projected, thử yêu cầu nonprojected và phân loại lỗi.
5. Query LSI với `consistentRead(true)` và field chưa projected; xác nhận response/capacity trong môi trường có hỗ trợ.
6. Thử item thiếu GSI sort key (sparse), sau đó thêm key và kiểm tra trạng thái index.
7. Cập nhật status/gsiStatusPk trong một `UpdateItem`; so base item và GSI sau propagation.
8. Phân trang bằng `lastEvaluatedKey` đến cuối; test cả trường hợp FilterExpression trả 0 items.
9. Test hai writer cùng version bằng conditional update và kiểm tra chỉ một winner hợp lệ.
10. Test key codec trên timestamp/Unicode/tenant scope và bảo vệ cursor API.

**Giới hạn môi trường:** DynamoDB Local hữu ích cho logic/API, nhưng không mô phỏng đầy đủ production partitioning, GSI replication lag, autoscaling, throttling, hot keys, latency cross-Region hoặc chi phí. Những tính chất này phải được đánh giá trên môi trường AWS thử có quyền phù hợp, giới hạn ngân sách và kế hoạch hủy tài nguyên sau test.

### 17.4. Fault injection có ý nghĩa gì?

Một số lỗi cần tự tạo trong test:

- Giảm capacity GSI trong môi trường provisioned thử để nhận diện back-pressure.
- Cho writer ghi thiếu `gsiStatusSk`, hoặc dùng kiểu key sai rồi sửa.
- Dùng một index đang `CREATING` trong deployment staging để xác minh code không chuyển traffic sớm.
- Làm mất response sau `UpdateItem` đã commit, để kiểm tra unknown outcome/retry.
- Tạo page 1 MB hoặc FilterExpression loại nhiều items để test cursor.
- Cho một tenant có lượng status writes cao bất thường để quan sát hot key.

Không làm các bài kiểm thử phá tải trên production hoặc gọi `Scan` toàn bảng lớn chỉ để thí nghiệm.

## 18. Ra quyết định GSI hay LSI theo access pattern

### 18.1. Ma trận lựa chọn

| Nhu cầu | Cơ chế thường phù hợp để đánh giá | Lý do |
|---|---|---|
| Đọc một đơn theo PK/SK đã biết, cần thấy ghi mới | `GetItem` bảng với strong consistency | Không cần secondary index |
| Liệt kê đơn của một khách theo ngày | `Query` bảng theo `PK` và range/prefix trên `SK` | Access pattern đã khớp khóa gốc |
| Sắp đơn trong cùng khách theo số tiền, cần strong read | **LSI** với cùng PK + sort amount | Chỉ khi bảng được tạo với LSI và chấp nhận 10 GB item collection |
| Liệt kê mọi đơn PENDING của một tenant | **GSI** theo tenant/status + sort timestamp | Cần thay partition key so với base table |
| Danh sách chỉ các đơn “mở” (tỷ lệ rất nhỏ) | **Sparse GSI** | Giảm số index entries cho workload chuyên biệt |
| Tra cứu tên người dùng/email duy nhất | Claim item + conditional write/transaction trên bảng | GSI không là unique constraint |
| Truy vấn full-text theo ghi chú giao hàng | Search solution phù hợp, không dựa vào GSI key đơn giản | GSI không phải full-text inverted index |
| Tìm đơn theo nhiều điều kiện tự do | Thiết kế query/index chiến lược hoặc search analytics | Mỗi access pattern cần đánh đổi; không dùng scan vô hạn |
| Truy vấn GSI nhưng phải thấy write ngay | Đường base-key strong read, barrier hoặc thiết kế khác | GSI eventual only |
| Bảng đã tồn tại và cần sort key thứ hai | Thường xét GSI hoặc table migration | Không thêm LSI trực tiếp vào bảng cũ |

### 18.2. Case: một tenant có hàng triệu đơn PAID

Đội vận hành dự định tạo:

~~~text
gsiStatusPk = status        (PAID)
gsiStatusSk = createdAt
~~~

Vấn đề:

- `PAID` là partition key cardinality rất thấp.
- Update status của mọi tenant về `PAID` có thể tạo hotspot trên GSI.
- Query “đơn PAID của tenant t1” phải lọc tenant sau khi đọc nhiều item nếu tenant không nằm trong GSI key.

Một hướng tốt hơn:

~~~text
gsiStatusPk = TENANT#t1#STATUS#PAID
gsiStatusSk = fixed-width UTC timestamp#orderId
~~~

Nếu một tenant vẫn nóng, xem xét shard/bucket theo thời gian và routing đa shard. Nhưng phải tính lại pagination, chi phí hợp nhất và yêu cầu tính đầy đủ của danh sách.

### 18.3. Case: LSI làm partition key không thể tăng vô hạn

Một bảng nhóm **mọi sự kiện của khách hàng trong toàn bộ lịch sử** vào `PK=CUSTOMER#c19` và có LSI theo `eventScore`. Nếu một khách có hàng chục triệu sự kiện, item collection có thể tiếp cận 10 GB.

Cách thiết kế lại:

~~~text
PK = TENANT#t1#CUSTOMER#c19#MONTH#2026-11
SK = EVENT#timestamp#eventId
~~~

Với bucket tháng, cần truy vấn nhiều bucket cho một lịch sử dài; bù lại từng partition key có cơ hội giữ bounded size. Chọn bucket kích thước đủ hợp lý bằng số liệu thực, không coi monthly bucket bảo đảm dưới 10 GB cho mọi tenant/customer.

### 18.4. Case: projection rẻ về write nhưng đắt về read

Một `GSI_ByStatus` dùng `KEYS_ONLY`, dashboard hiển thị 50 đơn và cần tên khách, tổng tiền, thời gian giao. Ứng dụng Query GSI rồi gọi 50 `GetItem` từ bảng.

Giải pháp có thể là `INCLUDE` một số field nhỏ, giảm số round-trips. Tuy nhiên, những field này đổi thường xuyên có thể tăng index writes. Nên benchmark:

~~~text
Cost A = Query KEYS_ONLY + N GetItem + network round-trips
Cost B = Query INCLUDE + storage + write amplification
~~~

Nếu dữ liệu thay đổi ít nhưng đọc rất nhiều, `INCLUDE` thường đáng xem. Nếu dữ liệu ghi liên tục nhưng dashboard ít dùng, `KEYS_ONLY` + fetch khi cần có thể tốt hơn. Cả hai vẫn cần hiểu GSI eventual read.

## 19. Bài tập và đáp án định hướng

### Bài tập 1 — Khác partition key thì chọn gì?

Bảng `Orders` có `PK=CustomerId`. Bạn cần Query mọi đơn `PENDING` của một tenant mà không biết CustomerId trước. Nên chọn LSI hay GSI?

**Đáp án:** GSI, vì cần partition key thay thế theo tenant/status. LSI bắt buộc giữ base PK và không phục vụ cross-customer query trực tiếp.

### Bài tập 2 — Thứ tự theo số tiền của một khách

Bạn biết CustomerId, muốn các đơn từ 200.000 đến 500.000 và phải có strong read. LSI có phù hợp không?

**Đáp án:** Có thể phù hợp nếu bảng được tạo ngay từ đầu có LSI theo amount và item collection không vượt 10 GB. Query LSI với base PK, range amount và `ConsistentRead=true`. Nếu bảng hiện hữu chưa có LSI, cần thiết kế khác/migration.

### Bài tập 3 — Vì sao GSI không có ghi mới?

`UpdateItem` trên bảng trả success, `Query` GSI theo trạng thái mới trả rỗng. Có phải ghi chắc chắn thất bại?

**Đáp án:** Không. GSI được cập nhật bất đồng bộ, chỉ eventual reads. Đọc base item bằng PK/SK và strong consistency nếu cần xác nhận. Kiểm tra thêm GSI key có được writer đặt đúng chưa.

### Bài tập 4 — GSI projection thiếu field

GSI `INCLUDE(orderId, amountMinor)`, query muốn `deliveryNote`. Có thể thêm `ProjectionExpression=deliveryNote` để DynamoDB tự fetch base item không?

**Đáp án:** Không. GSI không fetch nonprojected attributes. Dùng `GetItem` theo PK/SK hoặc tạo projection/GSI mới theo kế hoạch.

### Bài tập 5 — LSI không projected có khác không?

LSI `KEYS_ONLY`, Query yêu cầu `deliveryNote`. DynamoDB có thể trả không?

**Đáp án:** Có, LSI có thể fetch từ base table, nhưng tăng read capacity/latency. Nếu field rất hay cần, cân nhắc projection lúc tạo schema.

### Bài tập 6 — `Limit=50` nhưng chỉ nhận 3 items

Query GSI có FilterExpression và Limit 50, response trả 3 items và một `LastEvaluatedKey`. Có được xem trang cuối không?

**Đáp án:** Không. Limit áp trước filter và còn giới hạn 1 MB. Phải dùng cursor tới khi empty; một trang có thể trả 0 items mà vẫn còn cursor.

### Bài tập 7 — GSI key chỉ có ba trạng thái

GSI partition key là `status` với tập `PENDING,PAID,CANCELLED`. Nêu hai rủi ro.

**Đáp án:** Cardinality thấp gây hot partition/throttling; query theo tenant cần lọc các item nhiều tenant sau khi đọc. Nên xem xét composite tenant/status và sharding khi có bằng chứng tải.

### Bài tập 8 — LSI đã chạm 10 GB

Một customer partition của bảng có LSI đã chạm item collection 10 GB. Thêm WCU có giải quyết không?

**Đáp án:** Không. Đây là giới hạn kích thước trên một base partition key của bảng có LSI. Cần giảm/archiving dữ liệu, phân bucket/thiết kế lại schema hoặc migration; tăng WCU không làm item collection lớn hơn được.

### Bài tập 9 — GSI có enforce uniqueness không?

Ứng dụng Query GSI email, nếu không thấy thì tạo user. Hai request đồng thời có thể tạo hai email giống nhau không?

**Đáp án:** Có. GSI không phải unique constraint và query eventual còn tạo race. Dùng claim item có conditional put/transaction phù hợp theo canonical email.

### Bài tập 10 — Backfill GSI production

Bạn vừa tạo GSI trên bảng 50 triệu items. API có thể chuyển 100% sang Query GSI ngay sau `UpdateTable` trả success không?

**Đáp án:** Không. Theo dõi CREATING/ACTIVE, kiểm tra dữ liệu cũ/violation, capacity, canary và chuyển traffic theo từng giai đoạn. Cần fallback hoặc degrade mode theo hợp đồng.

### Bài tập 11 — Sparse GSI và bảo đảm nghiệp vụ

Một đơn đã PAID nhưng vẫn còn trong GSI_OpenOrders trong một khoảng ngắn. Có được giao hàng hai lần chỉ vì index còn entry không?

**Đáp án:** Không. Sparse GSI cũng eventual. Worker cần check/claim trạng thái bằng base-key conditional update hoặc transaction/ledger có thẩm quyền.

### Bài tập 12 — Chọn projection bằng chi phí tổng

Một item có 20 KB ghi chú, dashboard chỉ cần 100 byte. `ALL` có luôn tốt hơn `INCLUDE` vì giảm GET không?

**Đáp án:** Không. Chiếu toàn item làm tăng index storage/write costs và có thể lộ dữ liệu không cần. `INCLUDE` các field nhỏ thường là lựa chọn để đánh giá, cần đo theo tần suất đọc/ghi, size và latency.

## 20. Checklist thiết kế secondary indexes trong Java/DynamoDB

1. **Access pattern:** Có truy vấn cụ thể nào cần secondary index hay base `Query/GetItem` đã đủ?
2. **Base key:** PK/SK có ổn định, đủ độ phân tán, có tenant scope và codec nhất quán?
3. **GSI vs LSI:** Có cần đổi partition key hay chỉ thay sort key trong cùng PK?
4. **LSI lifecycle:** Có khai báo LSI ngay khi `CreateTable` và kế hoạch tránh item collection 10 GB?
5. **GSI consistency:** API chấp nhận eventual read hay cần base strongly consistent read/read barrier?
6. **Index key types:** String/Number/Binary và timestamp/canonicalization có đúng schema không?
7. **Hot key:** GSI partition key có cardinality/thông lượng đủ tốt, có cần shard/bucket không?
8. **Sparse index:** Chỉ item đúng điều kiện được đặt index key; writer có xóa key khi item rời tập?
9. **Projection type:** `KEYS_ONLY`/`INCLUDE`/`ALL` được chọn theo field thật sự đọc và tổng chi phí?
10. **GSI nonprojected:** Code không yêu cầu field chưa projected hoặc coi thiếu field là “không tồn tại”?
11. **LSI table fetch:** Có đo chi phí đọc bảng khi lấy thuộc tính chưa projected?
12. **Query semantics:** Có đúng indexName, key condition, range, 1 MB page, Limit trước FilterExpression và cursor?
13. **Read capacity:** Có đo consumed capacity trên bảng/index với consistency và workload đúng?
14. **Write amplification:** Mỗi mutation có thể cập nhật bao nhiêu GSI/LSI, bao gồm chuyển index key cũ→mới?
15. **Back-pressure:** Có theo dõi GSI throttling reasons, partition hotspots và capacity riêng?
16. **Atomic update:** Status, business version và GSI keys được cập nhật trong cùng mutation item khi cần?
17. **Uniqueness:** Không dùng eventual GSI lookup làm unique constraint; có conditional claim/transaction?
18. **Online changes:** Có quy trình backfill GSI, kiểm tra ACTIVE/violations, canary, dual-read và rollback?
19. **SDK lifecycle:** `DynamoDbClient` dùng chung, IAM least privilege, retry/backoff/deadline rõ ràng?
20. **Test:** Có test sparse keys, eventual lag, LSI strong read, missing projection, pagination, hot key, 10 GB collection và unknown write?
21. **Data authority:** DynamoDB là source hay projection từ MongoDB/Redis/Cassandra/Neo4j? Có outbox/checkpoint/reconciliation?

## 21. Tài liệu tham khảo chính thức để đối chiếu khi triển khai

Các quy định/quota và API AWS có thể thay đổi. Khi triển khai, kiểm tra tài liệu chính thức và thiết lập của AWS account/Region đang dùng:

- [Secondary indexes trong DynamoDB](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/SecondaryIndexes.html): đối chiếu GSI/LSI về khóa, read consistency và capacity.
- [Global Secondary Indexes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GSI.html): projection, update behavior, sparse index và read constraints.
- [Local Secondary Indexes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/LSI.html): same partition key, strong read, fetching nonprojected, 10 GB item collection.
- [General guidelines for secondary indexes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-indexes-general.html): hạn chế projection và lựa chọn index theo workload.
- [Secondary index projection API](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_Projection.html): `KEYS_ONLY`/`INCLUDE`/`ALL` và giới hạn `NonKeyAttributes`.
- [Query pagination](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Query.Pagination.html): 1 MB, `LastEvaluatedKey`, `ExclusiveStartKey` và filter.
- [DynamoDB read consistency](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html): GSI eventual, LSI/table strong và các giới hạn liên quan.
- [GSI write throttling/back-pressure](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/gsi-throttling.html): nguyên nhân index throttle có thể ảnh hưởng base writes.
- [Managing global secondary indexes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GSI.OnlineOps.html): thêm GSI online, backfill, progress và capacity.

**Kết luận:** **GSI** là chỉ mục cho truy vấn với partition key có thể khác bảng, cập nhật bất đồng bộ, hỗ trợ eventual reads, có capacity/throughput riêng trong provisioned mode và có thể được thêm sau khi bảng hoạt động. **LSI** giữ cùng partition key nhưng đổi sort key, có thể strongly consistent, được tạo cùng bảng và áp giới hạn item collection 10 GB theo base PK. **Projection `KEYS_ONLY`, `INCLUDE`, `ALL`** quyết định những byte thực sự được sao vào index, không phải chỉ là chọn trường trong response. Một thiết kế tốt bắt đầu từ access pattern, phân biệt field projected với nonprojected, tính cả write amplification/read cost, giữ key codec và version nhất quán, kiểm thử pagination, throttling và eventual lag — thay vì kỳ vọng index tự biến mọi query thành rẻ, tức thời và đầy đủ.
