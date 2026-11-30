# Phân bố tải, throttling, TTL và chi phí đọc ghi

## 1. Từ một truy vấn chạy được đến một mô hình tải vận hành được

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, người học Java khảo sát document store với MongoDB, key-value với Redis, wide-column với Cassandra và graph với Neo4j. **Amazon DynamoDB** là một dịch vụ cơ sở dữ liệu NoSQL được quản lý, có mô hình truy cập theo khóa, bảng và chỉ mục. Khi ứng dụng mở rộng, ba câu hỏi liên quan chặt chẽ:

1. **Tải được phân bố tới đâu?** Partition key quyết định cách các item và request được phân phối trên các physical partitions; một khóa quá nóng có thể nghẽn dù tổng dung lượng bảng còn dư.
2. **Tại sao request bị throttling?** Tốc độ đọc/ghi, kích thước item, loại đọc, provisioned/on-demand settings, giới hạn table/index và skew của traffic đều tác động.
3. **Dữ liệu hết hạn và tiền dịch vụ được tính thế nào?** TTL là cơ chế dọn dẹp bất đồng bộ, còn phí read/write dựa trên lượng thao tác tính theo capacity units, kích thước và những thành phần phụ như index/stream/replication.

Hãy hình dung hệ thống Java ghi lượt xem bài viết:

```text
TABLE: ArticleEvents
PK = ARTICLE#42
SK = EVENT#<timeuuid>
```

Một bài “viral” nhận hàng chục nghìn event/s, trong khi mọi bài khác chỉ có vài event/s. **Tổng WCU của bảng có thể lớn**, nhưng một logical partition key `ARTICLE#42` vẫn quá nóng. Nếu ta cố “chữa” bằng cách tăng TTL hoặc tăng số HTTP threads, có thể làm tình hình tệ hơn.

### 1.1. Kết quả mong đợi

Sau bài này, người học có thể:

1. Phân biệt **logical partition key**, **sort key**, **physical partition** và chỉ mục GSI/LSI.
2. Nhận biết **hot key/hot partition**, chọn time bucket hoặc write sharding với trade-off truy vấn.
3. Giải thích **provisioned capacity**, **on-demand**, auto scaling và adaptive capacity mà không nhầm chúng với bảo đảm vô hạn.
4. Tính đơn vị đọc/ghi từ kích thước item, mức nhất quán và transaction semantics.
5. Phân biệt **throttling**, conditional conflict, timeout không chắc kết quả và lỗi cấu hình.
6. Viết Java bằng **AWS SDK for Java 2.x** để query có phân trang, ghi có điều kiện, lưu TTL và phân loại lỗi.
7. Dự trù chi phí bảng, GSI, read/write amplification, backup, streams và cross-region replication.
8. Thiết kế benchmark, metric/alert và quy trình xử lý sự cố dựa trên capacity + traffic distribution.

### 1.2. Phạm vi và điều kiện thay đổi

Ví dụ dùng khái niệm DynamoDB ổn định và SDK Java 2.x. Hạn mức dịch vụ, cơ chế on-demand scaling, warm throughput, bảng giá theo Region, quota của account, tính năng managed service và API có thể thay đổi. Những mức capacity trong bài là **quy tắc tính toán và ví dụ minh họa**, không phải báo giá hay cam kết throughput của tài khoản hiện tại. Trước khi triển khai, đối chiếu chính sách AWS/DynamoDB áp dụng với Region và mode thực tế.

## 2. Bảng, khóa, logical partition và physical partition

### 2.1. Primary key có hai dạng

DynamoDB hỗ trợ hai hình thức:

- **Partition key only**: khóa chính chỉ có thuộc tính `PK`; mỗi item có giá trị PK khác nhau trong bảng.
- **Composite primary key**: `PK + SK`, trong đó `PK` là partition key, `SK` là sort key; cùng `PK` có thể có nhiều item với `SK` khác nhau.

Ví dụ một bảng tổng hợp nhiều loại entity:

```text
PK                     SK                       Data
USER#u-42              PROFILE                  displayName = "An"
USER#u-42              ORDER#o-91               state = "CREATED"
USER#u-42              ORDER#o-92               state = "PAID"
USER#u-51              PROFILE                  displayName = "Bình"
ARTICLE#a-42           VIEW#2026-11-29#00001   viewedAt = ...
```

Với composite key, hai item có cùng `PK` nhưng khác `SK` là hai records khác nhau. Trong `Query`, một equality predicate trên partition key là trọng tâm và có thể thêm điều kiện trên sort key. Không thể mong query tùy ý tất cả attribute phi khóa với chi phí thấp như một công cụ tìm kiếm tổng quát.

### 2.2. Một logical key khác với physical partition

```mermaid
flowchart LR
    A["Java application"] --> B["DynamoDB table"]
    B --> C["Physical partition A"]
    B --> D["Physical partition B"]
    B --> E["Physical partition C"]
    C --> F["Many item collections"]
    D --> G["Many item collections"]
    E --> H["Many item collections"]
```

**Logical partition key** là giá trị khóa được application chọn, ví dụ `ARTICLE#a-42`. **Physical partition** là đơn vị hạ tầng của DynamoDB được dịch vụ quản lý để lưu/định tuyến dữ liệu và xử lý request. Nhiều logical partition keys có thể cùng thuộc một physical partition, và DynamoDB có thể tách/bố trí physical partitions khi dữ liệu và tải thay đổi.

Ứng dụng **không được** tự gán “PK bắt đầu bằng `A` chắc chắn ở physical partition 1” hoặc coi số partition vật lý là thông số cố định. DynamoDB quản lý placement; điều ứng dụng có thể thiết kế chủ yếu là **phân bố logical PK values và request rate trên chúng**.

### 2.3. Sort key không phải khóa để tự chia tải ghi

Ví dụ:

```text
PK = ARTICLE#a-42
SK = VIEW#2026-11-29T10:00:00Z#0001
SK = VIEW#2026-11-29T10:00:00Z#0002
SK = VIEW#2026-11-29T10:00:00Z#0003
...
```

SK khác nhau giúp sắp xếp và query một dải item, **nhưng không làm application tạo nhiều logical partition keys**. Trong một số điều kiện DynamoDB có khả năng split for heat bên trong một item collection, tuy nhiên có ngoại lệ như LSI, tính liên tục của sort key và các điều kiện dịch vụ. **Không nên thiết kế bằng giả định DynamoDB sẽ tự chia một hot PK/monotonic write stream theo ý muốn**.

Nếu traffic vẫn tập trung vào một logical PK, cần xem xét sharding/bucketing ngay ở thiết kế truy cập, không chỉ tạo nhiều SK.

### 2.4. Hot key và hot physical partition

Hai tình huống:

| Tình huống | Biểu hiện | Hướng phân tích |
|---|---|---|
| Một PK nhận phần lớn request | `ARTICLE#a-42` chứa mọi event của bài viral | Phân mảnh PK theo time bucket hoặc shard |
| Nhiều PK cùng rơi vào một physical partition/nhóm capacity | Tổng throughput không đều dù từng PK vừa phải | Theo dõi key range throttling, adaptive behavior, phân bố traffic |
| Một GSI partition key quá ít giá trị | `status='PENDING'` gắn cho phần lớn orders | Đổi GSI key, thêm bucket/shard hoặc index theo query khác |
| Một item bị UpdateItem liên tục | Global counter hoặc singleton settings | Cân nhắc distributed counter, conditional control và giới hạn update rate |

**Hot key** là mô tả workload; **throttling** là hiện tượng request bị giới hạn. Không phải mọi hot key đều gây throttling, và không phải mọi throttling do hot key: table-level quota, GSI overload hoặc thiếu provisioned capacity cũng có thể là nguyên nhân.

## 3. Access pattern quyết định hình dạng khóa

Trước khi chọn `PK` và `SK`, hãy liệt kê **query thật**:

| Access pattern | Khóa/biểu diễn minh họa | Rủi ro nếu chọn sai |
|---|---|---|
| Lấy profile một User | `PK=USER#u-42, SK=PROFILE` | Ít rủi ro nếu phân tán user IDs |
| Lấy orders mới của User | `PK=USER#u-42, SK=ORDER#<time>#<id>` | User “siêu lớn” có item collection/hot key |
| Lấy sự kiện một bài trong ngày | `PK=ARTICLE#a-42#DAY#2026-11-29` | Bài viral vẫn hot nếu chỉ có một bucket/ngày |
| Đếm view toàn hệ | Một counter toàn cục | Singleton hot item; tranh chấp update |
| Query đơn theo status | GSI có `status` làm partition key | Status phổ biến và writes dồn vào ít key |
| TTL cleanup theo từng event | Thuộc tính `expiresAt` dạng epoch seconds | TTL xóa bất đồng bộ; chưa hết tải query ngay |

Hệ NoSQL **không bắt buộc phải một bảng cho mỗi class Java**, nhưng cũng không bắt buộc single-table design cho mọi ứng dụng. Hãy xem tần suất query, distribution của access keys, kích thước item, retention, tính nhất quán và khả năng vận hành.

### 3.1. Hãy đo phân bố, không chỉ cardinality

Có một triệu User IDs không có nghĩa tải phân bố đều nếu chỉ 1.000 Users chiếm 90% request. Với một bài viết hot, mọi event của bài có cùng `articleId` tạo phân bố lệch, dù trong hệ có hàng triệu article IDs.

Một biểu đồ/metric hữu ích:

```text
Top logical PKs by writes/sec
PK family = ARTICLE#...       p50 2 req/s
Hot article key               30,000 req/s
Others                        < 20 req/s
```

Đây là ví dụ giả định, không phải quota DynamoDB. Trên production cần đo key distributions qua application metrics/sampling an toàn và quan sát cơ chế Contributor Insights hoặc công cụ tương đương. Không đưa PII hay raw customer IDs thành label metrics có cardinality vô hạn.

## 4. Capacity modes: provisioned và on-demand

### 4.1. Provisioned throughput

Trong **provisioned capacity mode**, bảng và các GSI provisioned có cấu hình năng lực đọc/ghi, thường diễn đạt bằng **RCU (Read Capacity Unit)** và **WCU (Write Capacity Unit)**. Với workload dự đoán được, bạn chủ động cấu hình mức capacity và có thể dùng auto scaling.

Ví dụ:

```text
Table:
  ProvisionedReadCapacityUnits  = 500
  ProvisionedWriteCapacityUnits = 200
GSI_A:
  ProvisionedReadCapacityUnits  = 200
  ProvisionedWriteCapacityUnits = 100
```

Các giá trị chỉ để minh họa. WCU của GSI được dự trù riêng vì write vào base table có thể tạo hoặc thay đổi entry ở GSI. Nếu GSI bị thiếu write capacity, base table writes có liên quan có thể bị ảnh hưởng/throttled dù table WCU còn dư.

**Auto scaling không phải điều chỉnh capacity tức thời theo từng request.** Nó dùng metric/target và có độ trễ phát hiện, cooldown và giới hạn min/max. Với spike rất đột ngột, cần thiết kế headroom, phân phối khóa tốt và kiểm soát producer.

### 4.2. On-demand capacity

Trong **on-demand mode**, DynamoDB tính phí request theo lượng read/write request units tiêu thụ, không yêu cầu provisioned RCU/WCU cố định theo cùng cách. Tuy nhiên:

- **Không có nghĩa throughput vô hạn** hay mọi burst được chấp nhận ngay.
- Thực tế chịu ràng buộc bởi table/index maximum throughput settings nếu cấu hình, quota, tốc độ scale dựa trên lịch sử/warm throughput và hot key/partition behavior.
- Một workload tăng đột ngột vượt khả năng scale hoặc max setting vẫn có thể bị throttling.
- Với lưu lượng cực kỳ ổn định, provisioned có thể kinh tế hơn; với tải biến động, on-demand có thể giảm việc điều hành capacity.

AWS có các khái niệm **warm throughput** và cách xử lý tăng lưu lượng on-demand ở những phiên bản/tính năng dịch vụ tương ứng. Đừng biến một quy tắc số cố định về “tăng tối đa N lần trong M phút” thành cam kết cho mọi tài khoản: kiểm tra hướng dẫn/quota hiện hành và metrics của bảng thật.

### 4.3. Chọn mode theo workload, không chỉ theo tiện lợi

| Yếu tố | Provisioned | On-demand |
|---|---|---|
| Workload ổn định, đo được | Có thể tối ưu bằng provisioned/autoscaling | Có thể đơn giản hơn nhưng cần so chi phí |
| Workload bất thường theo giờ/ngày | Cần headroom và cơ chế scale | Thường thuận tiện hơn |
| Chi phí khi rảnh | Capacity cấu hình có thể vẫn phát sinh phí | Tính theo request units thực tế, ngoài storage/các phí khác |
| Kiểm soát throughput | Provisioned RCU/WCU và scaling policy | On-demand max throughput/quota và service scaling behavior |
| Hot key/partition | Vẫn là vấn đề | **Vẫn là vấn đề** |
| GSI thiếu capacity | GSI có capacity riêng | GSI vẫn có throughput constraints và write amplification |
| Khả năng giải thích bill | Capacity-hours và phí phụ | Request units và phí phụ |

Một quyết định hợp lý cần so sánh **dữ liệu trong nhiều tuần**, phân bố peak/off-peak, chi phí GSI/backup/streams và headroom. “On-demand không cần tính capacity” là cách hiểu nguy hiểm: bạn vẫn phải hiểu mỗi API tiêu thụ bao nhiêu units và giới hạn ở đâu.

## 5. DynamoDB phân chia và thích ứng với tải: adaptive capacity

DynamoDB tự quản lý physical partitions và có cơ chế **adaptive capacity** để phục vụ những truy cập không đều. Trong các điều kiện phù hợp, hệ thống có thể cấp nhiều khả năng phục vụ hơn cho key ranges nóng hoặc thực hiện split for heat.

Nhưng adaptive capacity **không** đồng nghĩa:

- Một logical PK bất kỳ có thể nhận lưu lượng vô hạn.
- Một item singleton update liên tục sẽ được tự chia thành nhiều item độc lập.
- Một GSI nóng luôn tự được “chữa” mà không cần đổi key design.
- Đọc mạnh nhất quán từ mọi index, hoặc tất cả partition có chi phí như nhau.

### 5.1. Giới hạn per-physical-partition là ràng buộc thiết kế

Trong các tài liệu DynamoDB capacity thông dụng, một physical partition được mô tả với mức phục vụ tham chiếu cỡ **3.000 strongly consistent read units/s** hoặc **1.000 write units/s** (và giới hạn tổng khi trộn đọc/ghi). Các con số này phải được hiểu cùng với item size, nhất quán, mode, service behavior và quyền hạn tại thời điểm sử dụng; **không dùng làm phép tính chứng minh throughput được bảo đảm cho một hot PK**.

Ví dụ một bài viết nhận 8.000 writes/s, mỗi event 800 byte. Nếu tất cả writes nhắm vào **một PK/monotonic key range** mà service chưa thể hoặc không thể tách hiệu quả, việc cấp table WCU lên 20.000 **không tự đảm bảo** mọi request được xử lý. Cần phân phối key hoặc thay access pattern.

### 5.2. Adaptive capacity không sửa logical contention

Giả sử mọi request thực hiện:

```text
UpdateItem
Key: PK="GLOBAL#COUNTER", SK="TODAY"
ADD viewCount :one
```

Một item đang chịu cạnh tranh và tốc độ update rất cao. Service không thể tự tách **một item với một giá trị viewCount có tính nguyên tử** sang 16 physical partitions như 16 counters riêng mà vẫn giữ nguyên semantics. Nếu cần phân tán, application phải tạo các **counter shards** và chấp nhận chi phí tổng hợp.

### 5.3. LSI có thể giới hạn khả năng chia một item collection

**Local Secondary Index (LSI)** có cùng partition key với base table và sort key khác; LSI được tạo khi tạo table và có hạn chế đặc thù về item collection. Khi thiết kế một logical PK phát triển lớn, cần chú ý **giới hạn kích thước item collection liên quan LSI**, thường được tài liệu mô tả ở mức 10 GB per partition-key item collection, cũng như khả năng chia để cân bằng heat.

Không dùng LSI như GSI có partition key hoàn toàn độc lập. Nếu dự kiến một user/tenant/item collection có thể rất lớn, phải đánh giá LSI constraints ngay từ đầu; không thể thêm LSI tùy ý vào bảng đã tạo như GSI.

### 5.4. Đọc và ghi nóng có hình dạng khác nhau

Một logical PK có thể có một triệu items nhưng request luôn GET vài SK khác nhau; một PK khác có 20 items nhưng chỉ một item được UPDATE hàng nghìn lần mỗi giây. **Số items không quyết định toàn bộ heat**. Cần xem:

- Cardinality của partition keys được truy cập.
- Phân bố read/write ops theo key và sort-key range.
- Kích thước bytes và loại thao tác.
- Xu hướng append vào SK tăng đơn điệu.
- Mức nhất quán của reads và số GSIs được cập nhật.
- Thời điểm TTL/stream consumer tạo lại load sau khi xóa.

## 6. Throttling: lỗi “quá tải” có nhiều nguyên nhân

Throttling xảy ra khi một thao tác không được phục vụ vì vượt khả năng hoặc giới hạn hiện hành. Mã lỗi cụ thể và chi tiết như **ThrottlingReason** có thể chỉ ra table/index, read/write và nguyên nhân quota/provisioned/key-range theo API/phiên bản.

### 6.1. Bốn nhóm nguyên nhân cần phân biệt

| Nhóm | Ví dụ | Điều cần làm |
|---|---|---|
| **Table-level capacity** | Provisioned WCU không đủ trước spike | Tối ưu workload, tăng capacity/autoscaling hoặc chuyển mode nếu phù hợp |
| **GSI-level capacity** | GSI write capacity thấp hơn tốc độ index update | Điều chỉnh GSI, giảm index fanout/projection, tối ưu key |
| **Hot key/key range** | Một `ARTICLE#viral` nhận phần lớn writes | Time bucket/write sharding, đổi access pattern |
| **Service/account/table quotas** | On-demand max throughput hoặc account quota | Xác minh quota/settings, request tăng hạn mức nếu phù hợp |

Không trả lời mọi throttling bằng “tăng table WCU”: nếu vấn đề nằm tại GSI hoặc một hot key, tăng bảng chính có thể tăng phí mà ít cải thiện.

### 6.2. Lỗi SDK không phải lúc nào cũng giống nhau

Trong Java SDK v2, cần phân biệt:

- `ProvisionedThroughputExceededException`: một kiểu lỗi cho tình huống capacity không đủ.
- `ThrottlingException` hoặc lỗi dịch vụ liên quan throttling theo API/version: tín hiệu request bị hạn chế.
- `RequestLimitExceededException`: có thể liên quan limit/quota ở phạm vi account/service.
- `ConditionalCheckFailedException`: điều kiện cập nhật **không thỏa**, thường là domain conflict, không phải thiếu WCU.
- `ValidationException`/lỗi input/schema: payload/key/query không hợp lệ.
- `SdkClientException` hoặc timeout network: có thể chưa xác định write đã thành công hay chưa.

Một số SDK service exception trả thêm `awsErrorDetails().errorCode()`, `statusCode()`, request ID và thông tin throttling. Không nên hardcode logic chỉ dựa vào chữ “throttle” trong message; dùng class/code có cấu trúc khi có, còn metrics và reason cần kiểm chứng theo API thực tế.

### 6.3. Throttling reason là chỉ dấu điều tra

Mô hình reason có thể chứa các thành phần chỉ ra **Table/Index**, **Read/Write** và **ProvisionedThroughputExceeded/KeyRangeThroughputExceeded/AccountLimitExceeded/MaxOnDemandThroughputExceeded** hay nhóm nguyên nhân được hỗ trợ. Tên reason thay đổi theo API và tính năng; nên parse có cấu trúc, giữ fallback và không coi chuỗi reason là hợp đồng do ứng dụng tự phát minh.

Ví dụ logic:

```text
Throttling + TableWriteProvisionedThroughputExceeded
  -> xem provisioned table WCU/autoscaling, key heat.

Throttling + IndexWriteKeyRangeThroughputExceeded
  -> xem phân bố GSI key và write pattern.

Throttling + TableReadMaxOnDemandThroughputExceeded
  -> xem max on-demand setting + read rate.

Throttling + AccountLimitExceeded
  -> kiểm tra account/Region quota.
```

Không phải mọi mã reason trong ví dụ được mọi API gửi ở mọi version. Bắt đầu từ **thao tác thất bại**, resource ARN, reason, mode, metrics, rồi mới đề xuất remediation.

### 6.4. Tăng retries có thể tạo retry storm

Ví dụ:

```text
1.000 requests/s bình thường.
10% bị throttled.
Service retry ngay 5 lần không backoff.
Lưu lượng thứ cấp có thể tăng đột ngột,
gây thêm throttling và kéo dài sự cố.
```

Để tránh:

1. Dùng **exponential backoff có jitter**, giới hạn attempts và deadline.
2. Giới hạn in-flight requests, áp **backpressure** upstream.
3. Tách lỗi có thể thử lại khỏi lỗi nghiệp vụ/validation.
4. Giữ **operation ID, business key và payload** ổn định khi retry.
5. Theo dõi retry rate, queue age, errors và p95/p99.
6. Khi tắc nghẽn kéo dài, **giảm tải producer** hoặc tạm ngừng các tác vụ ít ưu tiên.

SDK v2 có retry strategies/modes tích hợp. Không chồng một vòng `while(true)` không giới hạn ở application lên SDK retries rồi mong hệ thống hồi phục nhanh.

### 6.5. Retry idempotent và outcome chưa xác định

Một request `PutItem` với key ổn định và cùng nội dung có thể hội tụ về cùng trạng thái cuối (dù TTL, streams, updatedAt hoặc side effects vẫn phải xét). Ngược lại:

```text
UpdateItem
ADD viewCount :one
```

đã chạy rồi timeout, nếu gửi lại sẽ có nguy cơ **cộng thêm lần thứ hai**. Hãy dùng event ledger/idempotency receipt hoặc thiết kế shard-based counter với ID ổn định và dedup nếu yêu cầu đúng một lần.

Trong DynamoDB, `ConditionExpression` trên một item có thể hỗ trợ CAS; `TransactWriteItems` có **client request token** cho tính idempotency trong phạm vi/điều kiện/cửa sổ của API, nhưng không nên mặc định token giữ hiệu lực vĩnh viễn. Với workflows lâu dài, cần operation ledger/nguồn có thẩm quyền bền vững.

## 7. Tách hot partition key bằng time bucket và write sharding

### 7.1. Time bucket theo ngày/giờ

Thiết kế ban đầu:

```text
PK = ARTICLE#a-42
SK = VIEW#2026-11-29T10:00:00Z#req-1
```

Một thiết kế có bucket:

```text
PK = ARTICLE#a-42#DAY#2026-11-29
SK = VIEW#2026-11-29T10:00:00Z#req-1

PK = ARTICLE#a-42#DAY#2026-11-30
SK = VIEW#2026-11-30T08:00:00Z#req-2
```

Lợi ích: item collection được giới hạn theo thời gian, truy vấn một ngày rõ và retention có thể được quản lý. Tuy nhiên, **trong chính ngày đang hot, mọi writes vẫn dồn vào một PK**, nên time bucket đơn lẻ chưa đủ cho bài viral cần rất nhiều writes/s.

### 7.2. Write sharding thêm shard ID

Phân chia theo ngày và shard:

```text
PK = ARTICLE#a-42#DAY#2026-11-29#SHARD#00
PK = ARTICLE#a-42#DAY#2026-11-29#SHARD#01
...
PK = ARTICLE#a-42#DAY#2026-11-29#SHARD#15
```

Khi ghi, application chọn shard ổn định hoặc phân bố đều:

```text
shard = stableHash(eventId) mod 16
PK = article + day + shard
SK = timestamp + eventId
```

**Không dùng một nguồn random không ổn định giữa các attempts** nếu cần kiểm tra/retry cùng event. Hash của event ID đã được cấp trước lần đầu giúp cùng logical event vào đúng cùng shard sau retry.

### 7.3. Cái giá của write sharding là fan-out read

Query 100 events gần nhất trong ngày với 16 shards:

1. Phải query nhiều PKs, có thể chạy song song với **bounded concurrency**.
2. Mỗi query trả kết quả theo sort key của shard đó.
3. Java thực hiện merge/top-K trên kết quả.
4. Cần giải quyết paging/cursor cho **từng shard**, không dùng một `LastEvaluatedKey` đơn nhất như thể mọi shard là một partition.
5. Phải xét độ trễ/partial errors nếu một shard query thất bại.

Write sharding tăng khả năng phân bố write nhưng khiến read/aggregation phức tạp và có thể tiêu thụ thêm RCUs. Không chọn 1.024 shards chỉ vì con số lớn: mỗi shard phải được query/maintain, item nhỏ và sparse có thể gây phí overhead.

### 7.4. Counter sharding

Để đếm lượt xem:

```text
PK = ARTICLE#a-42
SK = COUNT#SHARD#00
SK = COUNT#SHARD#01
...
```

Đây vẫn là **một logical PK**. Nếu mục tiêu là phân tải across physical partitions, nên cân nhắc shard **ở partition key**:

```text
PK = ARTICLE#a-42#COUNT#SHARD#00 ; SK = STATE
PK = ARTICLE#a-42#COUNT#SHARD#01 ; SK = STATE
...
```

Mỗi request chỉ update một shard. Tổng count cần đọc/sum nhiều items hoặc dựng summary định kỳ. Giới hạn: nhiều shard counters không tự cung cấp snapshot tổng nguyên tử, retry `ADD` có thể tăng lặp, và chuyển số shards cần quy tắc versioning.

### 7.5. Chọn số shard có căn cứ

Một cách ước lượng để **đặt giả thuyết benchmark**:

```text
peakWriteUnitsPerSecondForHotEntity = 8_000
targetWriteUnitsPerShardPerSecond   =   500
candidateShardCount = ceil(8_000 / 500) = 16
```

Đây là **mô hình sizing sơ bộ**, không phải throughput guarantee per shard. Giá trị 500 là ngân sách thử nghiệm có headroom do đội vận hành chọn. Phải xét actual item size, burst, GSI, retry, hot physical partition, quota, distribution quality và p99.

**Thử tải có phân bố lệch**: nhiều shard key không đảm bảo đều nếu hàm hash hoặc event IDs gây skew, và số request cao có thể làm một vài physical partitions nóng.

## 8. DynamoDB TTL: thời hạn logic khác thời điểm xóa vật lý

**Time to Live (TTL)** cho phép DynamoDB đánh dấu item đủ điều kiện được hệ thống tự xóa sau một thời điểm. Mỗi item có một attribute TTL do table cấu hình, ví dụ `expiresAt`, với giá trị **Number biểu diễn Unix epoch time tính bằng giây**.

Ví dụ item:

```json
{
  "PK": "SESSION#s-42",
  "SK": "STATE",
  "userId": "u-42",
  "expiresAt": 1795946400
}
```

Con số chỉ minh họa một epoch-second hợp lệ; application nên sinh thời điểm bằng thư viện time, không tự tính bằng chuỗi hoặc nhầm milliseconds.

### 8.1. TTL không có nghĩa item biến mất đúng giây hết hạn

Vòng đời có thể diễn ra:

```mermaid
flowchart LR
    A[PutItem with expiresAt] --> B[Item usable before expiry]
    B --> C[Clock passes expiresAt]
    C --> D[Item logically expired but may still be stored]
    D --> E[DynamoDB TTL background deletion]
    E --> F[Optional stream record / downstream consumers]
```

Điểm bắt buộc:

- TTL deletion là **asynchronous/best-effort**; item có thể tồn tại sau thời điểm hết hạn, thường thêm nhiều thời gian, không có SLA xóa đúng giờ.
- Item hết hạn **có thể vẫn được GetItem/Query/Scan trả về** trước khi bị xóa vật lý.
- Application không được dùng “không thấy item sau TTL” như một bất biến bảo mật hoặc điều kiện session/OTP hết hạn.
- Các item chưa bị xóa vẫn có thể góp phần vào **storage và read cost** tùy request.
- Item hết hạn vẫn có thể được một writer cập nhật trước khi TTL deletion xử lý; cần bảo vệ logic version/expiry theo domain.

Ví dụ xác thực session phải kiểm tra:

```text
1. Đọc Session theo key.
2. Nếu item không tồn tại -> từ chối.
3. Nếu expiresAt <= applicationNowEpochSeconds -> từ chối.
4. Nếu đã revoked -> từ chối.
5. Nếu cần chống race/thu hồi quyền, kiểm tra state ở nguồn tin cậy
   và consistency contract phù hợp.
```

**TTL là cơ chế dọn dẹp dữ liệu, không phải một security authorization check**.

### 8.2. Giá trị TTL là epoch seconds, không phải milliseconds

Trong Java:

```java
import java.time.Duration;
import java.time.Instant;

long expiresAt = Instant.now()
    .plus(Duration.ofMinutes(30))
    .getEpochSecond();
```

Sai:

```java
long expiresAtWrong = System.currentTimeMillis();
// Epoch milliseconds, lớn hơn epoch seconds ~1000 lần.
```

Giá trị sai kiểu hoặc sai đơn vị có thể khiến TTL không hoạt động như mong đợi. Attribute TTL phải được cấu hình/enabled cho table, và giá trị trên item phải có kiểu DynamoDB **Number** với epoch-second thích hợp.

### 8.3. TTL attribute không phải partition key

Ví dụ:

```text
PK = SESSION#s-42
SK = STATE
expiresAt = 1795946400
```

`expiresAt` là attribute dùng cho lifecycle, không tự tạo một index để có thể “lấy tất cả session hết hạn theo thời gian” bằng Query. Nếu nghiệp vụ cần dashboard dọn theo ngày hoặc tìm item gần hết hạn, thiết kế index/read model riêng (và chi phí) thay vì giả định TTL giúp query nhanh theo `expiresAt`.

### 8.4. Query chỉ item chưa hết hạn: vì sao FilterExpression chưa đủ?

```text
PK = USER#u-42
SK = SESSION#s-1, expiresAt = past
SK = SESSION#s-2, expiresAt = future
```

Để API chỉ trả session chưa hết hạn, có thể thêm:

```text
FilterExpression: expiresAt > :now
```

Nhưng DynamoDB **đọc các item matching KeyConditionExpression trước**, rồi áp filter; capacity đọc có thể đã tiêu thụ cho item bị loại. Do đó:

- FilterExpression bảo vệ kết quả logic ở thời điểm query, **không giúp giảm read units tỷ lệ tương ứng với số item bị lọc**.
- Nếu 99% sessions đã hết hạn nhưng chưa bị TTL dọn, query còn có thể rất tốn.
- Với use case thường xuyên query theo thời gian, hãy xem sort key/time bucket, archival hoặc GSI phù hợp.
- Nếu expiry thay đổi giữa lúc query và lúc API sử dụng kết quả, cần định nghĩa điều kiện thời gian/validation thêm tại business layer.

### 8.5. TTL với Streams và xử lý sự kiện

Khi DynamoDB Streams được bật phù hợp, xóa tự động do TTL có thể được nhận diện qua thông tin record liên quan đến service deletion trong những điều kiện/Region được hỗ trợ. Nhưng:

- **DynamoDB Streams không tự bật chỉ vì TTL được bật**; phải cấu hình stream view type khi có consumer.
- TTL deletion stream record đến **bất đồng bộ**; consumer không nên coi thời điểm event là thời điểm session hết hiệu lực.
- Trong Global Tables, cách nhận diện/lan truyền stream record TTL ở replica Regions có khác biệt; cần kiểm tra quy tắc service.
- Consumer có thể bị retry/deliver lại, phải idempotent.
- Không thiết kế cron scheduling chính xác dựa vào “khi TTL event đến”.

Nếu cần thực hiện một hành động đúng thời điểm (ví dụ “gửi email khi hợp đồng hết hạn”), dùng scheduler/workflow có xác nhận và state check riêng. TTL chỉ hỗ trợ housekeeping của item.

### 8.6. Global Tables và TTL replicated deletes

Với DynamoDB Global Tables:

- TTL delete phát sinh ở **Region nguồn** có thể không tiêu thụ WCU thông thường của TTL delete tại Region đó theo pricing semantics dịch vụ.
- **Replicated writes/deletes ở các replica Regions** có thể tiêu thụ capacity/bị tính phí theo cơ chế replicated write của Global Tables.
- Latency replication và conflict handling cần được xem xét; các Regions không tự có một snapshot đồng bộ tức thời.
- TTL hết hạn tại một Region không có nghĩa mọi API ở Region khác đã thấy item biến mất cùng lúc.

Không kết luận “TTL luôn miễn phí trên tất cả Regions” hoặc “khi TTL xóa item mọi secondary index/stream/backup hoàn toàn không có phí liên quan”. Cần phân loại **base TTL deletion** với replication, storage, stream, backup và downstream processing.

### 8.7. TTL có thể làm dữ liệu sống lâu hơn API mong đợi

Nếu một user yêu cầu xóa dữ liệu theo chính sách privacy, không nên chỉ đặt `expiresAt = now` rồi chờ TTL background deletion nếu cần chứng minh xóa/thu hồi đúng hạn. Cần quy trình explicit delete, kiểm tra trạng thái, xử lý các bản sao/index/cache/backups theo chính sách giữ/xóa được áp dụng.

Một số dữ liệu còn phải được giữ lại vì audit/legal hold; không áp TTL tùy tiện chỉ vì chi phí. **Retention là chính sách nghiệp vụ và tuân thủ**, TTL chỉ là một cơ chế thực hiện một phần chính sách đó.

## 9. Quy tắc tính read units: RCU và RRU

### 9.1. Provisioned RCU cơ bản

Với một item được đọc bằng một **GetItem** trong chế độ provisioned:

- Một **strongly consistent read** tiêu thụ 1 RCU cho tối đa **4 KB** dữ liệu, làm tròn theo block 4 KB.
- Một **eventually consistent read** tiêu thụ 0,5 RCU cho tối đa **4 KB** dữ liệu, tức cùng provisioned RCU/s có thể phục vụ gấp đôi số reads nhỏ so với strong, trong điều kiện khác như nhau.
- Một **transactional read** được tính theo mức cao hơn, thường **2 RCUs cho tối đa 4 KB**.

Mô hình tính cho một GetItem:

\[
\text{blocks4KB} = \left\lceil\frac{\text{itemBytes}}{4096}\right\rceil
\]

\[
\text{strong RCU}=1\times\text{blocks4KB},\qquad
\text{eventual RCU}=0.5\times\text{blocks4KB}
\]

\[
\text{transactional read RCU}=2\times\text{blocks4KB}
\]

Đây là **ước tính theo item size của GetItem**. Với Query/Scan/BatchGet, DynamoDB có cách tính capacity trên tập item/bytes được xử lý theo semantics API, bao gồm rounding và minimum charge; không cộng máy móc từng item nếu operation gom nhiều item rồi cho rằng luôn khớp bill chính xác. Dùng `ReturnConsumedCapacity` để kiểm chứng.

### 9.2. Bảng minh họa GetItem

| Kích thước item | Strongly consistent | Eventually consistent | Transactional read |
|---|---:|---:|---:|
| 1 KB | 1 RCU | 0,5 RCU | 2 RCUs |
| 4 KB | 1 RCU | 0,5 RCU | 2 RCUs |
| 4,1 KB | 2 RCUs | 1 RCU | 4 RCUs |
| 10 KB | 3 RCUs | 1,5 RCUs | 6 RCUs |
| 16 KB | 4 RCUs | 2 RCUs | 8 RCUs |

Kích thước item để tính phí **không chỉ bằng payload JSON hiển thị**; tên attributes, types, encoding và cấu trúc storage tham gia tính item size theo DynamoDB rules. Với null/empty/complex attributes, phải kiểm tra giới hạn dữ liệu và encoding thực tế.

### 9.3. On-demand RRU

Trong on-demand, **Read Request Unit (RRU)** mô tả lượng read work được tính phí với quy tắc tương ứng: strongly consistent tối đa 4 KB khoảng 1 RRU, eventually consistent tối đa 4 KB khoảng 0,5 RRU và transactional read cao hơn. Khác biệt chính là **cách mua và tính phí theo units thực sự tiêu thụ**, không phải nguyên lý “eventual/strong có cùng giá”.

Tên RCU/RRU xuất hiện ở context billing/mode khác nhau; khi quan sát `ConsumedCapacity.capacityUnits` phải biết request mode và read consistency, không dùng một con số rời rạc để suy hóa đơn.

### 9.4. Strong consistency không áp dụng mọi chỉ mục

| Đường đọc | Mức nhất quán cần biết |
|---|---|
| Base table GetItem/Query/Scan | Hỗ trợ strong hoặc eventual theo API/setting |
| LSI Query | Có thể hỗ trợ strong consistency theo semantics DynamoDB |
| GSI Query | **Eventually consistent**; không yêu cầu strong `ConsistentRead=true` |
| DynamoDB Streams | Bất đồng bộ từ writes, không phải read-after-write point lookup |
| Global Tables giữa Regions | Replication bất đồng bộ; không suy strong consistency xuyên Regions theo mặc định |

Nếu một payment workflow cần read-after-write chính xác, không thiết kế để query GSI ngay sau PutItem rồi coi “không thấy” là chưa ghi. Cân nhắc đọc base table bằng key và consistency phù hợp, hoặc một workflow dựa trên state/condition.

### 9.5. ProjectionExpression không tự tiết kiệm RCU

Ví dụ:

```text
GetItem PK = ARTICLE#a-42, SK = SUMMARY
ProjectionExpression = title, authorId
```

Trả ít fields có thể giảm **network bytes, deserialize cost và payload trả về**, nhưng read capacity của base table thường dựa trên **kích thước item được đọc**, không phải chỉ kích thước fields được projection trả về. **Đừng mặc định cắt 90% JSON fields sẽ giảm 90% RCU**.

Trên **GSI**, index item có projection được lưu vật lý riêng, vì vậy lựa chọn projection **có thể ảnh hưởng kích thước index entry và chi phí đọc/ghi GSI**. Đó là tradeoff khác, không nên nhầm với ProjectionExpression của một GetItem trên base table.

## 10. Quy tắc tính write units: WCU và WRU

### 10.1. WCU cơ bản

Trong provisioned mode, một write thông thường như PutItem/UpdateItem có mức tính **1 WCU cho mỗi block tới 1 KB** của item, làm tròn lên. Transactional writes có mức tính cao hơn, thường **2 WCUs cho mỗi block 1 KB**.

\[
\text{blocks1KB}=\left\lceil\frac{\text{itemBytes}}{1024}\right\rceil
\]

\[
\text{ordinary WCU}=1\times\text{blocks1KB},\qquad
\text{transactional WCU}=2\times\text{blocks1KB}
\]

Ví dụ:

| Kích thước item | PutItem thông thường | Transactional write |
|---|---:|---:|
| 800 bytes | 1 WCU | 2 WCUs |
| 1 KB | 1 WCU | 2 WCUs |
| 1,1 KB | 2 WCUs | 4 WCUs |
| 2,9 KB | 3 WCUs | 6 WCUs |
| 10 KB | 10 WCUs | 20 WCUs |

Các con số mô tả write trên **một item** và không bao gồm index updates, Global Tables replicated writes, Streams processing hoặc các phí phụ khác.

### 10.2. UpdateItem không mặc nhiên chỉ trả phí field thay đổi

Nếu item từ 900 bytes tăng thành 2,1 KB do cập nhật một field, **capacity của UpdateItem được xác định dựa trên kích thước item trước hoặc sau (phía lớn hơn) theo quy tắc service**, không chỉ vài byte của field vừa đổi. Ví dụ một list attribute tăng dần có thể làm WCU tăng theo các ngưỡng 1 KB.

Khi item có payload lớn được cập nhật với tần suất cao, cân nhắc tách:

```text
PK=USER#u-42, SK=PROFILE     -> dữ liệu ít thay đổi, 12 KB
PK=USER#u-42, SK=PRESENCE    -> trạng thái tạm, <1 KB
```

Hai items cùng logical PK chưa chắc giúp phân tán heat, nhưng việc tách item nhỏ có thể giảm **write units** cho các thay đổi presence. Nếu presence cực nóng, còn phải xét sharding/TTL và contention riêng.

### 10.3. Một item có giới hạn kích thước

DynamoDB giới hạn kích thước mỗi item, thường **400 KB**. Không coi DynamoDB item là một document blob vô hạn hoặc chèn thêm hàng triệu events vào một List attribute. Ngoài failure vì item too large, sửa một item lớn liên tục còn khiến WCU tăng và làm rủi ro hot item lớn hơn.

Một mẫu tốt hơn cho event history là nhiều items theo partition+sort key với bucket/shard phù hợp, có retention và access pattern rõ. Với dữ liệu object rất lớn, có thể lưu payload ở object storage và giữ metadata/locator trong DynamoDB, nhưng phải thiết kế lifecycle và transaction boundary của hai dịch vụ.

### 10.4. Conditional write cũng có chi phí

```text
UpdateItem with ConditionExpression:
    attribute_exists(PK) AND quantity >= :required
```

Khi condition thành công, DynamoDB thực hiện write và tính write units tương ứng. Khi condition **không thỏa**, request có thể tiêu thụ **read capacity để kiểm tra điều kiện**; nó không “miễn phí chỉ vì không ghi”, và còn có network/latency. Không dùng conditional conflicts như một vòng polling quá nhanh.

Với một use case inventory có nhiều concurrent writers trên cùng item, bản thân contention có thể tạo latency/throttling và domain conflicts. Cần phân biệt `ConditionalCheckFailedException` với capacity throttling để tránh retry tất cả lỗi.

### 10.5. On-demand WRU

**Write Request Units (WRU)** trong on-demand dùng nguyên lý lượng write work theo block 1 KB và chi phí transactional writes tương ứng; tiền thường tính trên tổng units. Một PutItem 2,1 KB sẽ không được tính như 1 write unit chỉ vì đó là “một API call”.

Các Region, loại bảng, pricing tiers, reserved/promo conditions và replicated writes có thể tạo mức giá khác nhau. **Không đưa một giá USD cố định cho WCU/WRU như thể áp dụng toàn cầu**.

## 11. Bài toán tính capacity từ một workload cụ thể

### 11.1. Workload giả định

Một service Product Catalog có:

```text
60.000 GetItem/s, mỗi item 2 KB, eventual consistency.
5.000 PutItem/s, mỗi item 1,5 KB.
2.000 UpdateItem/s, mỗi item lớn hơn (trước/sau) 3 KB.
Một GSI nhận một số writes từ hai nhóm trên.
```

Chỉ xét **base table**, ước lượng:

1. GetItem 2 KB eventual → 0,5 RCU mỗi read → **30.000 RCU/s**.
2. PutItem 1,5 KB → 2 WCU mỗi write → **10.000 WCU/s**.
3. UpdateItem 3 KB → 3 WCU mỗi update → **6.000 WCU/s**.
4. Tổng base table **16.000 WCU/s**, **30.000 RCU/s** lý thuyết, chưa kể index, burst, retry và capacity headroom.

**Không dùng tổng số này để khẳng định workload chạy được** nếu 60.000 reads/s đều dồn một key hoặc GSI bị hot. Capacity cần đúng **cả tổng lượng và phân bố theo partitions**.

### 11.2. Hai thay đổi làm hóa đơn khác hẳn

Nếu 60.000 reads chuyển sang **strongly consistent**, base read needs xấp xỉ **60.000 RCU/s** thay vì 30.000, trước các chi tiết khác. Nếu một GSI được thêm để đọc theo category:

- GSI có storage của index entries.
- Những base writes làm thay đổi index entries tạo thêm index write units.
- Query GSI tiêu thụ read units ở **GSI**, không miễn phí vì “đã trả WCU cho table”.
- Index key skew có thể gây throttling và kéo chậm các writes ở base table.

Một chiến lược tối ưu phải xét **chi phí và tính đúng**: đổi strong sang eventual tiết kiệm capacity nhưng có thể làm sai nghiệp vụ cần read-after-write.

### 11.3. Provisioned billing khác on-demand billing

Nếu throughput provisioned cố định theo giờ, chi phí capacity thường liên quan **capacity-hours** của bảng/GSI, không chỉ số request thực sự chạy. Trong on-demand, chi phí request là **tổng read/write request units thực tế**. Công thức tổng quát:

\[
\text{Estimated monthly cost} =
\text{Read/Write component}
+ \text{Storage}
+ \text{Indexes}
+ \text{Streams/replication/backup/other applicable features}.
\]

Không nhân “số lệnh HTTP” với “giá 1 request” nếu item sizes, consistency, transaction hoặc index writes khác nhau. Dùng billing/cost allocation tags, AWS pricing calculator và metrics của Region đang dùng để lập dự toán thực tế.

## 12. Query, Scan, FilterExpression và phân trang tác động tới read cost

### 12.1. Query dùng khóa và sort key, không tự tìm theo mọi thuộc tính

Giả sử bảng:

```text
Table UserEvents
PK = USER#u-42
SK = EVENT#2026-11-29T10:00:00Z#event-42
```

Một query truy cập tập key có cấu trúc:

```text
KeyConditionExpression:
    PK = :pk AND begins_with(SK, :prefix)
```

DynamoDB có thể định vị item collection theo PK và điều kiện SK được hỗ trợ. **KeyConditionExpression** không phải nơi đặt điều kiện tùy ý trên field không phải key. Điều kiện theo property khác thường nằm trong FilterExpression hoặc cần một index/access pattern khác.

### 12.2. Scan đọc cả vùng dữ liệu phù hợp phạm vi quét

Một `Scan` trên bảng lớn đọc qua items của bảng/index theo cơ chế Scan, không phải “Query không cần PK nhưng vẫn hiệu quả như nhau”. `Scan` có thể hữu ích cho maintenance, backfill hoặc phân tích nhỏ, nhưng nếu nằm trong request HTTP cần p99 thấp thì thường là dấu hiệu access pattern chưa được thiết kế.

| API | Thường dùng khi | Chi phí/rủi ro |
|---|---|---|
| `GetItem` | Biết đầy đủ primary key | Đọc một item; size/consistency quyết định units |
| `Query` | Biết PK; lọc SK bằng điều kiện được hỗ trợ | Đọc items trong key range; FilterExpression không giảm work đã đọc |
| `Scan` | Duyệt table/index, job admin/ETL nhỏ có giới hạn | Có thể đọc rất nhiều items trước khi lọc |
| `BatchGetItem` | Biết nhiều primary keys | Nhiều key reads; yêu cầu xử lý UnprocessedKeys |
| `TransactGetItems` | Cần transactional read theo phạm vi service hỗ trợ | Chi phí reads cao hơn, giới hạn số items/request |

### 12.3. FilterExpression áp dụng sau đọc

Ví dụ Query tất cả orders của User rồi lọc `status='PENDING'`:

```text
PK = USER#u-42
FilterExpression = #s = :pending
ExpressionAttributeNames: {"#s":"status"}
```

Giả sử user có 1.000 orders, chỉ 10 orders PENDING. Query có thể vẫn phải đọc một lượng lớn items trong PK rồi filter, nên trả về 10 items **không có nghĩa chỉ bị tính read capacity cho 10 items**.

Nếu query pending orders là core access pattern, cân nhắc:

- Sort key prefix cho trạng thái nếu việc cập nhật state/ordering cho phép.
- GSI có key tương ứng query, nhưng phải đánh giá cardinality và hot key.
- Materialized read model theo User+Status hoặc bucket, có cơ chế cập nhật/idempotency.

### 12.4. Giới hạn 1 MB mỗi trang Query/Scan

Một lần Query/Scan thông thường xử lý tối đa khoảng **1 MB dữ liệu trước FilterExpression** (hoặc điều kiện limit/response tương ứng). Có thể trả ít hoặc **không có item nào** sau filter nhưng vẫn có `LastEvaluatedKey` vì còn dữ liệu trong query range.

**Không dừng phân trang chỉ vì `items().isEmpty()`**. Tiếp tục khi `LastEvaluatedKey` còn ý nghĩa, cho đến khi hết dữ liệu hoặc đã đạt ngân sách request.

```text
page 1: scanned 1 MB, filter trả 0 items, LastEvaluatedKey != null
page 2: scanned 1 MB, filter trả 3 items, LastEvaluatedKey != null
page 3: scanned 0.2 MB, filter trả 1 item, LastEvaluatedKey empty
```

Mỗi page vẫn tiêu thụ capacity/latency. Nếu API cần kết quả nhanh, phải giới hạn số pages/bytes và chuẩn bị cursor cho trang sau.

### 12.5. Limit không phải giới hạn tổng cost toàn request

`Limit=20` trên Query giới hạn số items được **đánh giá trong một page** theo semantics API, không phải câu lệnh “đọc đúng 20 items có status=PENDING miễn phí mọi item khác”. Nếu FilterExpression loại 19/20 items, một page có thể chỉ trả một item; nếu Java tiếp tục fetch cho đủ 20 items, tổng work có thể lớn.

Với `Scan` song song theo segments, tốc độ có thể tăng nhưng cũng có thể gây **capacity contention/throttling** và ảnh hưởng traffic production. Dùng rate limiting cho backfill, không dùng Parallel Scan như một shortcut cho OLTP query cần index.

### 12.6. Consistency và ordering

`Query` theo một PK với SK có thứ tự hữu ích trong range đó; thứ tự sort key phụ thuộc kiểu dữ liệu/representation (String theo thứ tự byte/lexicographic, Number theo giá trị số). Nếu muốn event mới nhất, thiết kế SK encoding phù hợp và có thể dùng `ScanIndexForward=false` trong Query.

Không dựa vào ordering giữa **nhiều PK shards** hay giữa nhiều GSIs như một thứ tự toàn cục. Java phải merge theo timestamp/ID và định nghĩa tie-breaker. Khi có writes concurrent, pagination giữa nhiều requests không tự giữ snapshot bất biến.

## 13. GSI, LSI và chi phí khuếch đại ghi

### 13.1. GSI có key và capacity riêng

Một Global Secondary Index (GSI) cho phép truy cập theo partition/sort key khác base table:

```text
Base table:
  PK = ORDER#o-42
  SK = META
  customerId = c-7
  state = PAID
  updatedAt = ...

GSI OrdersByCustomer:
  GSI1PK = CUSTOMER#c-7
  GSI1SK = ORDER#<createdAt>#o-42
```

Khi ghi hoặc thay đổi item ở base table:

- Nếu item thuộc GSI, DynamoDB duy trì **index entry**.
- Index item được tính **storage và read/write units** riêng theo capacity mode của index.
- Đổi GSI partition/sort key có thể tạo công việc xóa index entry cũ và thêm entry mới.
- GSI được cập nhật bất đồng bộ, nên Query GSI có thể **chưa thấy write mới** ngay sau PutItem.
- **Throttled GSI writes** có thể ảnh hưởng writes của base table do backpressure.

### 13.2. Chọn projection có tác dụng lên giá

Các lựa chọn projection của secondary index gồm key-only, include một số properties hoặc all properties theo khả năng DynamoDB. Một GSI có projection quá rộng:

```text
GSI per entry:
  customerId, orderId, status, createdAt,
  shippingAddress, largeDescription, metadata ...
```

có thể chiếm nhiều storage, cần write units cao hơn và tăng bytes đọc. Nhưng projection quá hẹp khiến ứng dụng **phải GetItem base table cho từng kết quả** để lấy field còn thiếu, phát sinh round trips/RCUs.

Đánh đổi phải đo trên truy vấn thật:

| Thiết kế | Ưu điểm | Nhược điểm |
|---|---|---|
| GSI KEYS_ONLY | Index nhỏ, giảm index write/storage work | Cần GetItem base cho phần lớn field |
| GSI INCLUDE những field hiển thị | Cân bằng cho list API có projection ổn định | Thay đổi field UI có thể cần đổi projection |
| GSI ALL | Query có thể trả nhiều fields ngay | Index storage/write overhead cao |
| Không có GSI | Giảm write amplification | Có thể không hỗ trợ access pattern hoặc buộc Scan |

### 13.3. GSI có thể nóng dù base table phân tán

Ví dụ:

```text
Base PK = ORDER#<orderId>  -- nhiều IDs, tương đối đều
GSI PK  = status          -- chỉ "PENDING"/"PAID"/"FAILED"
```

Hàng nghìn writes đồng thời vào `GSI PK='PENDING'` có thể tạo **hot GSI key/range**. Base key distribution tốt **không tự bảo đảm** GSI distribution tốt.

Các cách cải thiện tùy query:

- GSI key theo `tenantId + state + timeBucket`.
- Thêm shard khi hot write rate thực sự quá lớn, chấp nhận query fan-out.
- Index **sparse** chỉ chứa items cần query thường xuyên (đặt GSI key attributes trên tập phù hợp).
- Dùng state transition event/read model riêng khi GSI updates quá thường xuyên.

Không thiết kế GSI chỉ theo “thuộc tính mà UI filter” mà bỏ qua **cardinality, access skew, item size và write frequency**.

### 13.4. Sparse GSI không tự giải quyết mọi chi phí

Nếu chỉ Pending orders có `GSI_PENDING_PK`, items không có attribute GSI key sẽ không xuất hiện trong index. Điều này giảm số index entries nhưng khi state chuyển Pending→Paid, ứng dụng phải xóa/đổi thuộc tính GSI key ở base item đúng semantics. Nếu quên, GSI có thể giữ một entry không còn phản ánh business status.

Sự kiện cập nhật GSI là bất đồng bộ, nên API vẫn phải xử lý khoảng thời gian **index stale**. Sparse index giúp chi phí và query selectivity, không tự tạo strong consistency.

### 13.5. LSI không phải GSI

LSI dùng **cùng partition key base table** nhưng sort key khác, được định nghĩa từ lúc tạo table và có giới hạn item collection. Nó có thể hỗ trợ strong consistency, trong khi GSI có partition key khác và đọc eventual.

Không chọn LSI chỉ vì muốn “index miễn phí khi đọc”; LSI cũng có storage/capacity implications theo đường base table và hạn chế schema. Hãy đánh giá query access patterns, hot key và giới hạn item collection trước khi chọn.

## 14. Batch và transaction trong DynamoDB không phải bulk write vô hạn

### 14.1. BatchWriteItem

`BatchWriteItem` thường cho phép gửi tối đa **25 PutRequest/DeleteRequest** trong một request, giới hạn request size khoảng **16 MB**, và mỗi item vẫn chịu giới hạn **400 KB**. Đây là API hữu ích cho import các thao tác độc lập, nhưng:

- Không hỗ trợ `UpdateItem` hoặc condition expressions theo cách PutItem riêng.
- **Không phải atomic all-or-nothing transaction** cho cả batch.
- Có thể trả về **UnprocessedItems** dù API trả HTTP thành công.
- Application phải retry **chính UnprocessedItems** với backoff/jitter, không tự gửi lại toàn bộ batch vì một phần chưa xử lý.
- Mỗi write vẫn tính theo write units của item và GSI updates tương ứng.

Đừng hiểu “đóng gói 25 writes” là “được tính tiền như một WCU”.

### 14.2. BatchGetItem

`BatchGetItem` thường giới hạn **100 keys** và tổng response tới khoảng **16 MB**; có thể có **UnprocessedKeys** vì capacity, kích thước hoặc xử lý chưa hoàn tất. Response items **không bảo đảm theo thứ tự key đầu vào**, và item không tồn tại có thể không xuất hiện.

Ứng dụng nên:

1. Giữ map business key ↔ request key.
2. Tách reads theo số keys và ngân sách throughput.
3. Retry UnprocessedKeys có backoff, không retry những keys đã đọc thành công.
4. Phân biệt “không có item” với “item chưa được xử lý”.
5. Không dùng BatchGet như cách tạo snapshot transaction xuyên nhiều keys.

### 14.3. TransactWriteItems và TransactGetItems

DynamoDB hỗ trợ transactional APIs cho một tập item/operations có giới hạn, phù hợp khi cần tính nguyên tử/điều kiện giữa nhiều items thuộc phạm vi một tài khoản/Region theo semantics API:

- `TransactWriteItems` hỗ trợ tối đa **100 actions** và tổng dữ liệu lên tới khoảng **4 MB**, với các giới hạn khác như không có nhiều actions nhắm cùng item trong cùng transaction.
- `TransactGetItems` hỗ trợ tập item có hạn mức tương ứng và reads transactional.
- Transaction có **chi phí units cao hơn** standard reads/writes.
- Transaction có thể bị hủy do conditional conflict, contention hoặc validation; không phải mọi lỗi là throttling.
- `ClientRequestToken` hỗ trợ idempotency cho TransactWriteItems trong cửa sổ được API quy định; token không thay thế ledger nghiệp vụ vô hạn.

Nếu một payment workflow cần cập nhật tồn kho và ghi receipt tại cùng table/account/Region trong một transaction phù hợp, transaction có thể có giá trị. Nhưng nó **không tự commit MongoDB, Redis, Cassandra hoặc Neo4j** cùng với DynamoDB. Cần source of truth và workflow phân tán riêng.

### 14.4. Kết quả partial và double charge

Khi `BatchWriteItem` trả UnprocessedItems, các writes đã xử lý **có thể đã tiêu thụ capacity**. Gửi lại mọi request như mới có thể tăng chi phí, ghi đè items, tạo stream events hoặc nhân side effects downstream. Đối với counter/increment hoặc giao dịch có điều kiện, dùng API/phương pháp khác phù hợp để bảo vệ idempotency.

Trong một import, phải đo **logical items thực sự đã ghi thành công**, không chỉ số batch method calls. Batch APIs giảm round-trip ứng dụng nhưng không bãi bỏ giới hạn partition throughput hoặc unit billing.

## 15. Java AWS SDK 2.x: cấu hình client và đọc có kiểm soát

Ví dụ dưới đây dùng **AWS SDK for Java 2.x** theo package `software.amazon.awssdk.*` và Java 17+. Tên bảng/Region là thông số cấu hình, không hardcode access key trong source.

### 15.1. Tạo DynamoDbClient một lần

```java
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

public final class DynamoClientFactory {
    public static DynamoDbClient create(String regionName) {
        return DynamoDbClient.builder()
            .region(Region.of(regionName))
            .build();
    }
}
```

SDK dùng **default credentials provider chain** nếu không cấu hình provider khác. Trên production, nên dùng IAM role/identity được cấp quyền tối thiểu, TLS, endpoint đúng Region, và secret/role management của môi trường. Không commit AWS access key/secret key trong `application.yml` hoặc code.

`DynamoDbClient` dùng lại cho nhiều requests; quản lý vòng đời để `close()` khi ứng dụng dừng. Không tạo client mới cho từng item trong vòng lặp 100.000 writes.

### 15.2. Query nhiều trang, chỉ khi còn LastEvaluatedKey

Giả sử table `UserEvents` có primary key `PK` (String) và `SK` (String). Java:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;

final class UserEventReader {
    private final DynamoDbClient dynamo;
    private final String tableName;

    UserEventReader(DynamoDbClient dynamo, String tableName) {
        this.dynamo = dynamo;
        this.tableName = tableName;
    }

    List<Map<String, AttributeValue>> readAtMost(
            String userId, String day, int maxPages) {
        if (maxPages < 1 || maxPages > 20) {
            throw new IllegalArgumentException("Invalid page budget");
        }
        String pk = "USER#" + userId;
        String skPrefix = "EVENT#" + day + "#";

        List<Map<String, AttributeValue>> result =
            new ArrayList<>();
        Map<String, AttributeValue> cursor = Map.of();

        for (int page = 0; page < maxPages; page++) {
            QueryRequest.Builder builder = QueryRequest.builder()
                .tableName(tableName)
                .keyConditionExpression(
                    "#pk = :pk AND begins_with(#sk, :prefix)")
                .expressionAttributeNames(Map.of(
                    "#pk", "PK",
                    "#sk", "SK"))
                .expressionAttributeValues(Map.of(
                    ":pk", AttributeValue.fromS(pk),
                    ":prefix", AttributeValue.fromS(skPrefix)))
                .consistentRead(false)
                .limit(100)
                .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL);

            if (!cursor.isEmpty()) {
                builder.exclusiveStartKey(cursor);
            }

            QueryResponse response = dynamo.query(builder.build());
            result.addAll(response.items());

            if (response.consumedCapacity() != null) {
                double units =
                    response.consumedCapacity().capacityUnits();
                // Gửi units tới metrics có cardinality thấp.
                recordReadUnits(units);
            }

            cursor = response.lastEvaluatedKey();
            if (cursor == null || cursor.isEmpty()) {
                break;
            }
        }
        return result;
    }

    private void recordReadUnits(double units) {
        // Minh họa điểm chèn metrics; triển khai theo hệ thống thật.
    }
}
```

Những điều quan trọng:

- Query có **equality PK** và điều kiện `begins_with(SK, prefix)`; không Scan toàn bảng.
- `limit(100)` là giới hạn items evaluated per page, **không phải đảm bảo trả đúng 100 kết quả cuối**.
- Trả về hết `maxPages` có thể là **kết quả chưa đầy đủ**; một API thật nên trả cả cursor/trạng thái `hasMore` thay vì giả định danh sách đã đủ.
- Tên `PK`/`SK` được alias bằng `ExpressionAttributeNames`; values truyền bằng `AttributeValue` thay vì nối raw input vào expression.
- `ReturnConsumedCapacity.TOTAL` giúp kiểm chứng capacity trên response; không nên log raw event payload hoặc high-cardinality PK.
- `consistentRead(false)` phù hợp read eventual theo yêu cầu minh họa; không đổi sang strong mà không xem access pattern, cost và trường hợp dùng GSI.
- Code gom tất cả items vào list **chỉ phù hợp khi page budget/response có giới hạn nhỏ**. Với exports lớn, streaming/paginator/iterator có backpressure và checkpoint sẽ an toàn hơn.

### 15.3. GetItem strong consistency khi cần

Một item theo đúng key:

```java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;

GetItemResponse read = dynamo.getItem(
    GetItemRequest.builder()
        .tableName(tableName)
        .key(Map.of(
            "PK", AttributeValue.fromS("USER#u-42"),
            "SK", AttributeValue.fromS("PROFILE")))
        .consistentRead(true)
        .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL)
        .build());

if (!read.item().isEmpty()) {
    // Có item. Kiểm tra authorization và schema trước khi dùng.
}
```

`consistentRead(true)` dùng trên **base table** có semantics strong read của DynamoDB trong phạm vi được hỗ trợ; không sử dụng tùy tiện với GSI. Strong read không tự tạo transaction giữa DynamoDB và Redis/MongoDB.

### 15.4. Không gọi Scan trong vòng lặp request HTTP

Phản mẫu:

```java
// KHÔNG làm trong endpoint nóng:
// dynamo.scan(ScanRequest.builder()
//     .tableName("Orders")
//     .filterExpression("#s = :pending")
//     .build());
```

Nếu traffic cao, mỗi request có thể làm nhiều reads cho các items không được trả về, tăng read cost và gây throttling tới cả workload khác. Thay vì Scan, cần xây GSI/read model phục vụ chính access pattern, đồng thời đo index write amplification.

## 16. Java: PutItem với TTL và cập nhật có điều kiện

### 16.1. Put item có expiresAt là Number epoch seconds

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;

final class SessionWriter {
    private final DynamoDbClient dynamo;
    private final String tableName;

    SessionWriter(DynamoDbClient dynamo, String tableName) {
        this.dynamo = dynamo;
        this.tableName = tableName;
    }

    void create(String sessionId, String userId) {
        if (sessionId == null || sessionId.isBlank()
                || userId == null || userId.isBlank()) {
            throw new IllegalArgumentException("Invalid identity");
        }

        long expiresAt = Instant.now()
            .plus(Duration.ofMinutes(30))
            .getEpochSecond();

        PutItemRequest request = PutItemRequest.builder()
            .tableName(tableName)
            .item(Map.of(
                "PK", AttributeValue.fromS("SESSION#" + sessionId),
                "SK", AttributeValue.fromS("STATE"),
                "userId", AttributeValue.fromS(userId),
                "expiresAt", AttributeValue.fromN(
                    Long.toString(expiresAt))))
            .conditionExpression(
                "attribute_not_exists(#pk) AND attribute_not_exists(#sk)")
            .expressionAttributeNames(Map.of(
                "#pk", "PK", "#sk", "SK"))
            .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL)
            .build();

        dynamo.putItem(request);
    }
}
```

Ở đây:

- `expiresAt` có type DynamoDB Number, không phải String.
- TTL table **phải đã bật** cho attribute `expiresAt` qua infrastructure/configuration; viết một field có tên đó **không tự kích hoạt TTL**.
- Conditional Put bảo vệ tình huống key đã tồn tại; `ConditionalCheckFailedException` là outcome nghiệp vụ, không phải lỗi capacity.
- Nếu TTL đã hết hạn nhưng item chưa được dọn, condition vẫn có thể từ chối tạo mới **vì item vẫn còn**. Cần định nghĩa chính sách reuse session ID, không xóa item cũ mù quáng.
- `Instant.now()` được gọi trong method, nên lần retry có thể tạo `expiresAt` khác. Với yêu cầu **idempotent create**, nên tính `expiresAt` một lần ở command gốc và reuse cùng ID/payload/TTL qua retries.
- Trong production, không log session ID/token raw và không coi DynamoDB TTL là cơ chế xác thực hết hạn đúng giờ.

### 16.2. Đọc Session và kiểm tra hạn dùng ở application

```java
import java.time.Instant;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;

boolean sessionUsable(
        DynamoDbClient dynamo, String tableName, String sessionId) {
    GetItemResponse response = dynamo.getItem(
        GetItemRequest.builder()
            .tableName(tableName)
            .key(Map.of(
                "PK", AttributeValue.fromS("SESSION#" + sessionId),
                "SK", AttributeValue.fromS("STATE")))
            .consistentRead(true)
            .build());

    Map<String, AttributeValue> item = response.item();
    if (item.isEmpty() || !item.containsKey("expiresAt")) {
        return false;
    }

    long expiry;
    try {
        expiry = Long.parseLong(item.get("expiresAt").n());
    } catch (RuntimeException invalidSchema) {
        return false; // Cần metric/cảnh báo dữ liệu sai schema.
    }
    return expiry > Instant.now().getEpochSecond()
        && !"REVOKED".equals(
            item.containsKey("state")
                ? item.get("state").s()
                : "");
}
```

Đoạn code minh họa **expiry logic**, không phải một hệ thống session authentication hoàn chỉnh. Trong production cần kiểm tra principal, token hash, revocation, quyền, clock source/skew và yêu cầu bảo mật. Khi có lỗi network, không mặc định `catch(Exception) { return true; }` vì đó là fail-open nghiêm trọng.

### 16.3. Atomic conditional update trên một item

Một thao tác giảm tồn kho:

```java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.ReturnValue;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemRequest;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemResponse;

final class InventoryWriter {
    private final DynamoDbClient dynamo;
    private final String table;

    InventoryWriter(DynamoDbClient dynamo, String table) {
        this.dynamo = dynamo;
        this.table = table;
    }

    long reserve(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity < 1) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        UpdateItemRequest request = UpdateItemRequest.builder()
            .tableName(table)
            .key(Map.of(
                "PK", AttributeValue.fromS("STOCK#" + sku),
                "SK", AttributeValue.fromS("STATE")))
            .updateExpression("SET #q = #q - :amount")
            .conditionExpression(
                "attribute_exists(#pk) AND #q >= :amount")
            .expressionAttributeNames(Map.of(
                "#pk", "PK",
                "#q", "quantity"))
            .expressionAttributeValues(Map.of(
                ":amount", AttributeValue.fromN(
                    Integer.toString(quantity))))
            .returnValues(ReturnValue.UPDATED_NEW)
            .build();

        UpdateItemResponse response = dynamo.updateItem(request);
        return Long.parseLong(
            response.attributes().get("quantity").n());
    }
}
```

Đây là **atomic conditional update cho một item**, không cho phép quantity xuống dưới số cần trừ khi dữ liệu type/validation đúng. Tuy nhiên **không idempotent khi retry không rõ outcome**: nếu giảm 2 đã thành công nhưng client timeout, gọi lại `reserve(sku, 2)` có thể giảm thêm 2 khi vẫn còn stock.

Với nghiệp vụ đặt hàng quan trọng, cần operation ID và receipt hoặc transaction cập nhật stock+receipt trong phạm vi được DynamoDB hỗ trợ, xác minh semantics khi concurrent reservations và xử lý release/compensation. Không dùng một câu `UpdateItem` để tuyên bố có exactly-once của toàn order/payment workflow.

### 16.4. Lỗi condition khác lỗi throttling

```java
import software.amazon.awssdk.services.dynamodb.model
    .ConditionalCheckFailedException;

try {
    long remaining = inventoryWriter.reserve("p-42", 2);
    // Tiếp tục workflow theo remaining.
} catch (ConditionalCheckFailedException conflict) {
    // Hết hàng, item không có hoặc condition không đạt.
    // Không retry bằng exponential backoff như lỗi hạ tầng.
}
```

Để phân biệt **item thiếu** và **stock không đủ**, có thể đọc lại tại thời điểm phù hợp hoặc thiết kế domain status riêng. Đừng rò rỉ chi tiết tồn kho/người dùng nếu caller không được phép.

## 17. Java: xử lý throttling, kết quả không chắc chắn và BatchWriteItem

### 17.1. Phân loại lỗi trước khi retry

Một bộ phân loại minh họa (không thay toàn bộ SDK retry strategy):

```java
import software.amazon.awssdk.core.exception.SdkClientException;
import software.amazon.awssdk.services.dynamodb.model.ConditionalCheckFailedException;
import software.amazon.awssdk.services.dynamodb.model.DynamoDbException;

enum WriteOutcome {
    APPLIED, CONDITION_FAILED, THROTTLED, UNKNOWN, PERMANENT_FAILURE
}

final class DynamoWriteClassifier {
    static WriteOutcome classify(DynamoDbException error) {
        if (error instanceof ConditionalCheckFailedException) {
            return WriteOutcome.CONDITION_FAILED;
        }

        String code = error.awsErrorDetails() == null
            ? ""
            : error.awsErrorDetails().errorCode();

        if (error.statusCode() == 429
                || "ProvisionedThroughputExceededException".equals(code)
                || "ThrottlingException".equals(code)
                || "RequestLimitExceeded".equals(code)) {
            return WriteOutcome.THROTTLED;
        }

        if (error.statusCode() >= 500) {
            return WriteOutcome.UNKNOWN;
        }
        return WriteOutcome.PERMANENT_FAILURE;
    }

    static WriteOutcome classifyClientFailure(
            SdkClientException failure) {
        // Network timeout / connection reset:
        // server có thể đã áp dụng write.
        return WriteOutcome.UNKNOWN;
    }
}
```

Một service thật sẽ dùng exception types, error code, status và **throttling reasons** đã có trong phiên bản SDK/server, cũng như metrics/request IDs. Ví dụ trên không phân loại tất cả trường hợp (transaction cancellation, resource not found, schema mismatch, credential, item collection limits). Đặc biệt:

- `UNKNOWN` **không có nghĩa thất bại chắc chắn**.
- `THROTTLED` có thể retry **khi command idempotent hoặc có receipt**, với backoff/jitter, deadline và budget.
- `CONDITION_FAILED` thường yêu cầu quyết định nghiệp vụ, không retry tự động.
- `PERMANENT_FAILURE` cần logging/alert phù hợp; không “cứ 5xx là retry không giới hạn” hoặc bỏ qua lỗi.

### 17.2. AWS SDK đã có retry mechanism

AWS SDK v2 hỗ trợ các retry strategies/modes (như standard/adaptive tùy version và configuration). Không tự viết một retry loop không giới hạn **bên trên SDK retries** cho mọi method. Nếu ứng dụng thêm retry ngoài SDK:

1. Xác định tổng số attempts thực tế và overall request deadline.
2. Có backoff, jitter, concurrency/bulkhead control.
3. Phân loại **idempotent vs non-idempotent operations**.
4. Không tạo business ID mới khi thử lại.
5. Có circuit breaker/bounded queue khi DynamoDB đang quá tải.
6. Cập nhật metric mỗi lần retry và mỗi outcome chưa xác định.

SDK giúp xử lý tạm thời ở tầng request nhưng **không biết business side effects** của một workflow. Retry một `ADD count :one` có thể nhân tác dụng nếu ACK thất lạc; không có cấu hình SDK nào biến nó thành phép đúng một lần theo nghĩa nghiệp vụ.

### 17.3. BatchWriteItem và UnprocessedItems: ví dụ Java

Một batch có tối đa 25 write requests. Ở đây danh sách đầu vào đã được giới hạn <=25 items, mỗi item có business key ổn định và không có condition:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemResponse;
import software.amazon.awssdk.services.dynamodb.model.PutRequest;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

final class SmallBatchWriter {
    private final DynamoDbClient dynamo;

    SmallBatchWriter(DynamoDbClient dynamo) {
        this.dynamo = dynamo;
    }

    Map<String, List<WriteRequest>> writeWithLimitedRetries(
            String table, List<Map<String, AttributeValue>> items)
            throws InterruptedException {

        if (items.isEmpty() || items.size() > 25) {
            throw new IllegalArgumentException("Require 1..25 items");
        }

        List<WriteRequest> writes = new ArrayList<>();
        for (Map<String, AttributeValue> item : items) {
            writes.add(WriteRequest.builder()
                .putRequest(PutRequest.builder().item(item).build())
                .build());
        }

        Map<String, List<WriteRequest>> pending =
            Map.of(table, writes);

        final int maxRetries = 5;
        for (int attempt = 0; attempt <= maxRetries; attempt++) {
            BatchWriteItemRequest request =
                BatchWriteItemRequest.builder()
                    .requestItems(pending)
                    .build();
            BatchWriteItemResponse response =
                dynamo.batchWriteItem(request);

            pending = response.unprocessedItems();
            if (pending == null || pending.isEmpty()) {
                return Map.of(); // Tất cả đã được xử lý.
            }

            if (attempt == maxRetries) {
                break;
            }
            long capMillis = Math.min(2000L, 100L << attempt);
            long delay = ThreadLocalRandom.current()
                .nextLong(capMillis + 1);
            Thread.sleep(delay); // Demo synchronous job; không block event loop.
        }
        return pending; // Caller phải persist/requeue, không bỏ qua.
    }
}
```

**Ràng buộc quan trọng:**

- Bài tập chỉ minh họa **UnprocessedItems** khi DynamoDB trả về response bình thường. Nếu SDK ném exception toàn request, phải xử lý **unknown outcome** của writes có thể đã được áp dụng, không tự kết luận tất cả chưa ghi.
- Các items trong một BatchWriteItem phải tuân thủ giới hạn request/item và các giới hạn khác (ví dụ không ghi trùng khóa theo các điều kiện API). Input validation phải có trước.
- Bảng có thể bị throttling bởi GSI dù base WCU còn dư.
- Lệnh PutItem là write có thể overwrite item; nếu business cần “create if not exists”, BatchWriteItem **không hỗ trợ condition** như PutItem riêng.
- Phải dùng IDs ổn định/đảm bảo side effects phù hợp trước retry; response `UnprocessedItems` xác định những requests chưa xử lý trong phản hồi đó.
- Một importer async/production nên có **queue/ledger bền vững**, rate limit và scheduler; phương thức sleep blocking là minh họa đơn giản cho một batch job, không phải mẫu hiệu năng tối ưu.

### 17.4. Một SDK call thất bại khác với một item thất bại

Với BatchWriteItem:

```text
Case A: SDK trả response, UnprocessedItems chứa 4 writes.
  -> 21 writes còn lại có thể đã được xử lý.
  -> Retry đúng 4 requests còn lại với backoff.

Case B: Client timeout trước khi nhận response.
  -> Không biết server đã xử lý 0, vài hay tất cả writes.
  -> Phải đối chiếu business keys/idempotency trước khi retry có side effect.

Case C: ValidationException vì request vượt giới hạn.
  -> Sửa request/chia batch; không tăng retries.
```

Không dùng số thành công “response API returned” làm số logical records thành công khi chưa kiểm tra `UnprocessedItems`.

### 17.5. Async client và backpressure

Trong hệ high throughput, có thể dùng `DynamoDbAsyncClient` hoặc AWS SDK enhanced async client, kết hợp bounded in-flight operations thay vì tạo vô hạn futures:

```text
Kafka / source of events
    -> bounded buffer
    -> max N DynamoDB requests in flight
    -> collect response + consumed capacity
    -> classify processed / throttled / unknown
    -> checkpoint source when recoverable
```

Nếu `N` quá lớn, có thể gây network saturation, tăng SDK retries, chi phí cao hơn và throttle liên tục. Một adaptive concurrency controller có thể giảm N khi error rate/latency tăng; tăng lại từ từ sau khi quan sát ổn định.

Đừng checkpoint nguồn như “đã ghi” ngay lúc gửi `CompletableFuture`; phải đợi confirmed success hoặc bảo đảm có durable retry/compensation path.

## 18. Chi phí thực tế: unit billing chỉ là một phần

Một báo cáo phí DynamoDB thường cần ít nhất các thành phần sau:

| Nhóm phí | Nguồn chi phí | Cách giảm khi phù hợp |
|---|---|---|
| Base table reads | GetItem/Query/Scan, strong/eventual/transaction | Chọn key đúng, cache có kiểm soát, tránh Scan/filter cost |
| Base table writes | Put/Update/Delete, item size, transactional writes | Giảm item size, tách field nóng, tránh update không cần |
| GSI reads/writes/storage | Query index, maintaining projected index entries | Index chọn lọc, projection gọn, tránh GSI nóng |
| Base table storage | Bytes được lưu theo thời gian | Retention policy, TTL và archival; nhớ TTL xóa bất đồng bộ |
| Backups/PITR/on-demand restore | Chính sách backup/khôi phục | Định nghĩa RPO/RTO phù hợp, không tắt bảo vệ chỉ để giảm bill |
| DynamoDB Streams/change data capture | Kích hoạt stream, đọc/consumer, tích hợp | Chỉ bật tính năng cần thiết, consumer batch/idempotent |
| Global Tables | Replicated write, storage ở nhiều Regions, cross-region behavior | Chỉ replicate theo SLA, xét TTL replicated deletes |
| Export/import/ETL | Export, backups, data movement và dịch vụ liên quan | Chọn cơ chế dữ liệu khối lượng lớn, tránh Scan production |
| Network và services ngoài DynamoDB | Cross-region transfers, Lambda, queues, logs | Đặt workload gần dữ liệu, giảm retries/log payload |

Các dòng có thể phát sinh hay không phụ thuộc tính năng/Region/pricing. **Không giả định mọi loại phí luôn có mặt**, cũng không bỏ qua phí chỉ vì công thức RCU/WCU đã được tính.

### 18.1. Một index “tiện” có thể đắt hơn dữ liệu gốc

Ví dụ:

```text
Base table mỗi write = 1 KB -> khoảng 1 WCU.
Hai GSI projected entries, mỗi entry >1 KB và <=2 KB.
Nếu cùng write làm cập nhật cả hai index:
    GSI1: có thể khoảng 2 WCUs
    GSI2: có thể khoảng 2 WCUs
Tổng work: table 1 + GSI 2 + GSI 2 = khoảng 5 WCUs.
```

Đây chỉ là **một ví dụ write amplification**, chưa xét thay key index, deletes, transactions hoặc version cụ thể. Nó minh họa vì sao một product item nhỏ nhưng duy trì nhiều GSIs có thể có chi phí ghi lớn hơn một bảng không index phụ.

Nếu GSI entries nhỏ hơn khi projection chọn lọc, mức phí có thể giảm. Nhưng bỏ field cần thiết có thể tăng base table lookups khi đọc; phải tính **toàn bộ workload**, không chỉ riêng writes.

### 18.2. TTL tiết kiệm storage trễ, không làm Query miễn phí

Giả sử 10 triệu sessions đã hết hạn trong ngày:

- TTL có thể dọn dần; storage của items chưa bị xóa vẫn tồn tại trong giai đoạn chờ.
- Query/Scan trên dữ liệu đang chờ dọn vẫn có thể tiêu thụ RCUs.
- TTL delete tại source Region có pricing đặc thù, nhưng GSI/Streams/Global Tables/downstream workload vẫn phải được xét.
- Nếu business cần cleanup tức thì, explicit deletes có thể phát sinh WCU và vận hành chi phí khác.

Không dự toán “expiresAt = 00:00” nghĩa là “storage giảm chính xác lúc 00:00”. Hãy đo `TimeToLiveDeletedItemCount`/item count/storage metrics và retention behavior thật.

### 18.3. Chọn cache Redis có kinh tế hơn không?

Với một Product item được đọc rất nhiều lần nhưng ít đổi, Redis có thể giảm số DynamoDB reads:

```text
Client -> API -> Redis cache
                  | cache miss
                  v
               DynamoDB
```

Tuy nhiên, cache không miễn phí:

- Redis memory, network, persistence/replication và vận hành.
- Cache miss/stampede sau restart.
- Invalidation race làm stale data.
- TTL cache không thay consistency khi order/payment đòi giá trị hiện tại.
- Nếu tỉ lệ cache hit thấp hoặc data nhỏ, thêm cache có thể tăng tổng chi phí/hệ thống.

Quyết định dùng Redis phải so sánh **DynamoDB read units tiết kiệm được** với **chi phí cache và độ phức tạp nhất quán**. Với dữ liệu mang tính quyết định như tồn kho đặt hàng, vẫn cần conditional write hoặc source-of-truth check ở DynamoDB.

### 18.4. So sánh DynamoDB với MongoDB, Cassandra và Neo4j

| Access pattern | DynamoDB phù hợp khi | Kho khác có thể phù hợp hơn khi |
|---|---|---|
| Lookup/key-range theo PK/SK | Key pattern và distribution rõ, managed scaling mong muốn | MongoDB khi cần filter/ad-hoc queries đa thuộc tính |
| Event timeline khối lượng lớn | Item collection được bucket/shard, retention và query theo key | Cassandra khi yêu cầu partition/clustering/throughput tùy hạ tầng |
| Cache key-value latency thấp | Có thể dùng DynamoDB làm store bền vững | Redis khi workload chủ yếu là cache/tạm thời, data structure/TTL cụ thể |
| Relationship 2–5 hop, shortest path | Chỉ với read model rất cụ thể và quy mô được tính trước | Neo4j phù hợp cho traversal/graph query |
| Multi-record transactions | Trong phạm vi TransactWriteItems được hỗ trợ | MongoDB/JPA SQL hoặc thiết kế khác khi transactional joins/ràng buộc phức tạp |

DynamoDB không phải “Cassandra có API khác” hay “Redis bền vững hơn”. Nó có **mô hình capacity, indexing, consistency, managed scaling và pricing** riêng. Chọn theo yêu cầu truy cập thực tế, không theo việc SDK Java có sẵn.

## 19. Observability: đo đúng resource, units và nguyên nhân

Muốn xác định “tại sao DynamoDB tốn tiền” hoặc “vì sao Java bị throttling”, cần nhìn **hai lớp dữ liệu đồng thời**:

- **Client/application:** operation, table/index, estimated/consumed capacity, latency, retry count, status/error code, in-flight operations, queue backlog, distribution của logical PKs.
- **DynamoDB/CloudWatch:** table/GSI read/write consumed capacity, provisioned capacity (nếu có), throttled requests/events, successful request latency, service/system errors, item count/storage, TTL deletions và các metrics theo tính năng.

### 19.1. Bộ dashboard tối thiểu

| Dashboard panel | Metrics/câu hỏi |
|---|---|
| Throughput theo table và GSI | ConsumedReadCapacityUnits, ConsumedWriteCapacityUnits, requests/s |
| Throttling | Read/Write throttling theo resource, reason; có tăng cùng retry rate? |
| Provisioned vs consumed | Có saturate WCU/RCU của table/GSI không? Auto scaling có đủ nhanh? |
| On-demand max/warm settings | Có gặp configured max, account limit hay spike lớn không? |
| Latency | DynamoDB service latency, Java end-to-end p50/p95/p99 và SDK attempts |
| Hot keys | Top key families/keys theo throughput qua sampling/Contributor Insights khi phù hợp |
| GSI replication/write pressure | GSI có key skew, throttling hoặc write amplification? |
| TTL | Item hết hạn/TTL deletions, tồn đọng retention, storage trend |
| Cost | Read/write request units hoặc provisioned capacity-hours, storage, index, global tables |
| Backlog | Queue age, retry queue, pending UnprocessedItems và checkpoint lag |

Tên metric/đơn vị/dimension cần được kiểm tra theo CloudWatch/service của deployment đang dùng. Ví dụ `ConsumedReadCapacityUnits` có thể được xuất theo **tổng units trên interval**; khi vẽ “units per second”, phải chia cho chiều dài interval hoặc dùng statistic/rate phù hợp, không so trực tiếp tổng một phút với RCU/s.

### 19.2. ReturnConsumedCapacity giúp đo từng access pattern

Trong các ví dụ Java, tùy API có thể đặt:

```java
.returnConsumedCapacity(ReturnConsumedCapacity.TOTAL)
```

hoặc chọn mức báo cáo chi tiết hơn khi API hỗ trợ (ví dụ phân chia table và indexes). Điều này giúp đo Query theo key, consistency, item size và so với estimate. **Không bật logging raw payload/keys cho mọi request production** chỉ để gắn units với PII. Dùng operation name, table/index alias, kích thước item bin và metrics sampled phù hợp.

### 19.3. Contributor Insights và quyền riêng tư

Cơ chế phân tích các key/access patterns nóng có thể giúp nhận diện hot PK/KeyRange trong DynamoDB. Tuy nhiên, **giá trị key đôi khi chứa thông tin có thể định danh người dùng**. Khi cấu hình log/Contributor Insights/metric labels, cần đánh giá chính sách dữ liệu:

- Tránh raw email, access token, session ID, số điện thoại trong key.
- Không xuất mọi PK làm một label metrics dài hạn: cardinality cao và rủi ro riêng tư.
- Nếu cần biết key nóng, dùng sampling, hash/alias có kiểm soát và phân quyền truy cập dashboard.
- Đừng log full AWS credentials hoặc response item payload khi gặp throttling.

### 19.4. Runbook: request bị throttled dù còn WCU

Một quy trình:

1. **Xác nhận lỗi:** SDK exception/code, ThrottlingReason, operation, resource ARN, Region và thời điểm.
2. **Xác định mode:** provisioned, on-demand, GSI riêng, configured max throughput/account quota.
3. **Đối chiếu bảng/GSI:** consumed vs provisioned; có một GSI nóng không?
4. **Kiểm tra phân bố PK:** một article/customer/status key có áp đảo write/read rate không?
5. **Xem item size và GSI write amplification:** request count không đủ để ước lượng WCU.
6. **Quan sát retries:** SDK/application có đang nhân tải do retry storm không?
7. **Mitigate phù hợp:** giảm producer, queue/backpressure, tăng capacity/quota nếu đúng nguyên nhân, hoặc phân shard key.
8. **Đánh giá nhất quán sau lỗi:** timeout/partial batches có thể đã áp dụng một phần; không retry side effect với ID mới.
9. **Theo dõi phục hồi:** retry rate, queue lag, p99, consumed units, throttling events, correctness.
10. **Post-incident:** cập nhật benchmark, alert threshold, key distribution test và runbook.

Không tăng table WCU trước khi xem GSI hoặc hot key; cũng không chuyển tất cả read sang eventual consistency nếu nghiệp vụ đòi strong read.

### 19.5. Runbook: TTL không xóa item đúng giờ

Khi item có `expiresAt` trong quá khứ nhưng GetItem vẫn trả về:

1. Xác minh TTL **đã enabled** trên đúng table/attribute.
2. Xác minh attribute là **Number epoch seconds**, không phải String hoặc milliseconds.
3. Kiểm tra thời điểm expiration và clock consistency.
4. Xác nhận application vẫn **lọc theo expiresAt** khi dùng dữ liệu.
5. Theo dõi TTL deletion trend/latency và storage usage.
6. Nếu cần revocation/hard delete, thực hiện quy trình xóa chủ động có quyền và xác nhận, không phụ thuộc TTL background.
7. Nếu dùng Global Tables, xem replicated delete status/cost và nguồn read ở Region khác.

**Không bật một cron Scan toàn bộ bảng mỗi giây** để “chữa” TTL trễ; việc đó có thể gây thêm read cost/throttling. Nếu cần dọn nhanh, thiết kế bounded cleanup/read model dựa trên time key hoặc workflow khác.

## 20. Kiểm thử và benchmark: đúng dữ liệu trước khi tối ưu chi phí

### 20.1. Ma trận kiểm thử tính đúng

| Kịch bản | Kết quả cần xác minh |
|---|---|
| PutItem với một PK/SK hợp lệ | Đọc lại được item bằng đúng key |
| Two writes dùng cùng logical event ID | Không tạo hai events nếu API quy định một event duy nhất |
| Conditional Put trùng key | `ConditionalCheckFailedException` được phân loại thành conflict |
| UpdateItem trừ stock không đủ | Không đưa quantity xuống âm |
| UpdateItem đã thành công nhưng response timeout | Retry không trừ lần hai nếu business yêu cầu idempotency |
| TTL expiresAt epoch seconds | Item được ứng dụng coi hết hạn đúng giờ |
| TTL item còn lưu sau hạn | GetItem có thể thấy item; application vẫn từ chối session |
| TTL attribute là String/milliseconds | Test phát hiện cấu hình/schema sai |
| Query có FilterExpression loại hết items | Không cho rằng read cost bằng 0 |
| Query trả 0 items nhưng có LastEvaluatedKey | Client tiếp tục/đưa cursor theo policy |
| Query GSI ngay sau write | Không dựa vào strong read-after-write trên GSI |
| BatchWriteItem trả UnprocessedItems | Retry đúng phần chưa xử lý, có giới hạn attempts |
| BatchGetItem trả UnprocessedKeys | Không coi key đó là dữ liệu không tồn tại |
| Global Tables TTL delete | Xác minh replicated deletion behavior và chi phí |
| Table throughput đủ, GSI hot | Test nhận diện GSI throttling thay vì tăng table WCU mù |
| Một PK hot và nhiều PK cold | Đo skew, hotspot và keyrange throttling |

### 20.2. Ma trận benchmark throughput/cost

| Thử nghiệm | Thiết kế A | Thiết kế B | Chỉ số |
|---|---|---|---|
| Event write nóng | Một PK cho bài viral | 16 PK shards theo event ID | Successful writes/s, throttling, p99, fan-out read cost |
| Đọc profile | Strong GetItem | Eventual GetItem | Read units, latency, độ mới dữ liệu |
| Cập nhật presence | Một item profile 12 KB | Item presence <1 KB | WCU per update, p99, TTL |
| Query orders pending | Query tất cả rồi FilterExpression | Sparse GSI theo trạng thái | Read units, index write units, stale reads |
| Import data | Scan rồi PutItem từng request | Backpressure + BatchWriteItem phù hợp | Units, success, unprocessed/retry rate |
| Cache | DynamoDB trực tiếp | Redis read-through | Total cost, hit rate, miss storm, độ mới |

Đừng benchmark chỉ với phân bố key đều. Chạy cả **uniform distribution** và **Zipf/skewed distribution** (1–5% keys chiếm phần lớn reads/writes); hot key chính là vấn đề cần đánh giá.

### 20.3. Tạo workload có dữ liệu lệch

Ví dụ test:

```text
100,000 user keys
1,000 article keys
10 article keys chiếm 80% events
  5-minute burst x5 write rate
  writes 0.8 KB, 1.5 KB, 3 KB
  reads eventual / strong
  GSI projection KEYS_ONLY / INCLUDE
  one-day TTL / seven-day TTL
```

Thử từng mode (provisioned với autoscaling, on-demand), cố định topology/Region/size assumptions và chạy đủ thời gian để nhận thấy scaling/retention behavior.

Đo:

- Logical writes/s và reads/s được xác nhận.
- Requested/consumed capacity units theo table và GSI.
- Throttled requests/errors, SDK retry count, end-to-end latency.
- Memory/network/thread pressure của Java producer.
- Hot key distribution, số shards và số Query fan-out khi đọc.
- TTL item tồn tại sau expiry, deletion lag và storage trend.
- Chi phí dự toán theo request units/capacity-hours và phí index/storage/phụ trợ.

### 20.4. Kiểm thử lỗi có kiểm soát

Trong staging/test environment:

1. Giới hạn capacity hoặc tạo hot key có kiểm soát để quan sát throttling và SDK retry/backoff.
2. Cố tình có một GSI nóng để thấy base table writes bị ảnh hưởng.
3. Tạo BatchWriteItem vượt throughput để kiểm tra UnprocessedItems; không bỏ sót records.
4. Dùng proxy/fault injection mô phỏng response lost sau UpdateItem; xác minh idempotency/receipt.
5. Ghi item TTL đã hết hạn, kiểm tra ứng dụng không tin vào TTL deletion synchronous.
6. Query nhiều pages kèm FilterExpression; xác minh empty page vẫn giữ cursor.
7. Benchmark strong vs eventual và giới hạn consistency đúng index type.
8. Test global table replication nếu hệ thống thật sử dụng multi-Region; không mô phỏng bằng cách giả định hai bảng độc lập có cùng semantics.

Không gây tải/giới hạn capacity và không thực hiện fault injection trực tiếp trên production khi chưa có kế hoạch, quyền vận hành và mức an toàn được phê duyệt.

### 20.5. DynamoDB Local và mock không chứng minh mọi đặc tính dịch vụ

DynamoDB Local hoặc mock SDK có thể hữu ích để kiểm tra key schema, expression, serialization và logic đọc/ghi. Nhưng chúng **không mô phỏng đầy đủ**:

- Physical partition placement, adaptive capacity và service throttling thực tế.
- On-demand warm throughput/quotas và autoscaling CloudWatch.
- TTL background deletion latency và Global Tables replication.
- Bảng giá/charge theo Region và feature.

Vì vậy test cục bộ chỉ là một phần; những giả định về performance/cost cần được kiểm chứng trên **môi trường DynamoDB AWS được quản lý, an toàn và có chi phí kiểm soát**. Đừng phát biểu “DynamoDB không bao giờ throttles” chỉ vì DynamoDB Local xử lý được 10.000 writes ở laptop.

## 21. Những nhầm lẫn thường gặp và cách sửa

| Nhầm lẫn/anti-pattern | Hệ quả | Cách sửa |
|---|---|---|
| “Table có 20.000 WCU thì một PK có thể ghi 20.000 item/s” | Hot key/range vẫn throttled | Xem distribution, physical partition limits, shard/bucket PK |
| “Sort key khác nhau nghĩa là mỗi write vào shard khác” | Cùng logical PK, vẫn có nguy cơ hot | Đưa shard vào PK, tính read fan-out |
| “Adaptive capacity loại bỏ mọi hot key” | Singleton item vẫn có bottleneck | Thiết kế counter shards hoặc nguồn điều phối khác |
| “On-demand throughput là vô hạn” | Spike, quota, configured maximum vẫn throttled | Hiểu scaling/warm throughput/quota và test burst |
| “Provisioned auto scaling phản hồi tức thời” | Spike trước khi scale vẫn lỗi | Headroom, queue/backpressure, dự báo load |
| “Throttling luôn do table WCU thấp” | Có thể do GSI, hot key, account quota | Đọc ThrottlingReason và metrics theo resource |
| “GSI dùng capacity miễn phí của bảng” | Underestimate write/read/storage cost | Tính riêng GSI entry units và projection |
| “GSI PK=status tốt vì query theo status” | Ít giá trị, hot index | Thêm tenant/time bucket/shard, sparse GSI có mục đích |
| “ProjectionExpression chỉ lấy 2 fields nên đọc 2 bytes” | RCU vẫn dựa vào item/bytes được đọc | Dùng projection để giảm payload; tối ưu item/index structure |
| “FilterExpression làm giảm read cost tuyến tính” | Query/Scan vẫn đọc dữ liệu rồi lọc | Thiết kế key/index theo access pattern |
| “LIMIT 10 nghĩa là đã có 10 matches” | Item bị filter, page rỗng, cursor còn | Xử lý LastEvaluatedKey và page budget |
| “Scan nhỏ vì API chỉ trả 20 items” | Scan vẫn đọc nhiều items | Query/Index, rate-limit backfill |
| “Strong read áp dụng được cho GSI” | GSI là eventual consistency | Đọc base table bằng key/strong khi cần |
| “TTL xóa đúng giây expiresAt” | Item còn tồn tại, có thể được query | Application kiểm tra expiresAt, không dựa TTL cho auth |
| “TTL là String ISO hoặc epoch milliseconds” | DynamoDB TTL không xử lý đúng | Number epoch seconds, cấu hình attribute |
| “TTL là hard-delete tức thì theo privacy request” | Deletion lag/replicas/backups | Explicit delete/workflow tuân thủ, validation |
| “TTL miễn phí mọi nơi” | Replicated TTL deletes và dịch vụ phụ có phí | Xem Global Tables/Streams/storage/backup |
| “Một 5 KB update chỉ đổi 10 bytes nên tính vài bytes WCU” | Giá write dựa item size, không chỉ diff | Tách hot field item hoặc read model |
| “BatchWriteItem chỉ tốn 1 WCU cho cả batch” | Mỗi write vẫn tiêu thụ capacity | Tính units/item, GSI updates và retry |
| “BatchWriteItem response OK nghĩa là mọi item đã được ghi” | UnprocessedItems bị bỏ qua | Retry đúng phần chưa xử lý, durable queue |
| “BatchGetItem trả items theo thứ tự keys” | Mapping IDs sai | Ghép kết quả bằng primary key |
| “Request timeout nghĩa là chưa ghi” | Non-idempotent ADD có thể bị lặp | Operation ID, receipt, đối chiếu trạng thái |
| “ConditionalCheckFailed là lỗi throttling” | Retry loop làm tăng tải mà không giải quyết | Phân loại domain conflict và thông báo phù hợp |
| “Mỗi retry tạo một eventId mới là bình thường” | Duplicate events, số liệu sai, tăng phí | Stable ID/fingerprint theo logical event |
| “DynamoDB Local test được partition behavior AWS thật” | Bỏ sót hot key/scaling/TTL lag | Benchmark/test an toàn trên AWS |

## 22. Bài tập thực hành

### Bài tập 1 — Tính RCU, WCU và lựa chọn consistency

Một service đọc Product theo đầy đủ key:

```text
15.000 GetItem/s, mỗi item 3 KB.
2.000 PutItem/s, mỗi item 1,5 KB.
500 UpdateItem/s, item size lớn hơn trước/sau = 3,1 KB.
```

Yêu cầu:

1. Tính provisioned capacity units trên **base table** nếu GetItem dùng strong consistency.
2. Tính lại khi GetItem dùng eventual consistency.
3. Tính WCU/s cho PutItem và UpdateItem; chú ý làm tròn 1 KB.
4. Nếu thêm một GSI projected entry 1,2 KB cho mỗi write, hãy ước tính index write units của một trường hợp index update đơn giản, nêu điều kiện giới hạn của ước lượng.
5. Giải thích tại sao tổng capacity tính được **không bảo đảm** chạy được nếu tất cả writes dồn một PK.

**Gợi ý kiểm tra:** GetItem 3 KB → 1 RCU strong hoặc 0,5 RCU eventual; PutItem 1,5 KB → 2 WCU; UpdateItem 3,1 KB → 4 WCU. Kiểm tra item size, mode và GSI behavior nếu so với metric thật.

### Bài tập 2 — Một bài viết viral

Bài `a-42` nhận 12.000 events/s, mỗi event 900 bytes. Ban đầu:

```text
PK = ARTICLE#a-42
SK = VIEW#<timestamp>#<eventId>
```

Hãy:

1. Giải thích vì sao khác SK chưa bảo đảm phân tải ghi.
2. Đề xuất key với day bucket và 16 shards.
3. Viết hàm Java chọn shard ổn định theo eventId; bảo đảm retry cùng event không đổi shard.
4. Thiết kế query trả 100 events mới nhất bằng fan-out + merge across shards.
5. Đo thêm RCU, latency, số Query calls và cursor complexity.
6. Xác định trường hợp 16 shards còn thiếu hoặc quá nhiều.

### Bài tập 3 — Điều tra throttling

Giả định:

```text
Table Provisioned WCU: 8,000
Table Consumed WCU: 3,000 (trung bình trên 1 phút)
GSI Provisioned WCU: 1,000
GSI key status=PENDING có lượng update rất cao.
Java logs: throttling errors tăng, retry attempts tăng.
```

1. Tại sao không nên kết luận “table chưa đầy nên DynamoDB lỗi”?
2. Những bảng/index/keyrange metrics và ThrottlingReasons nào cần kiểm tra?
3. Nêu cách giảm hot GSI key mà vẫn hỗ trợ query Pending orders.
4. Thiết kế backpressure và capped retries ở producer.
5. Chọn ba alerts để biết đã hồi phục.
6. Thử A/B với index khác key và so write/read cost.

### Bài tập 4 — Session TTL và quyền truy cập

Một Session có TTL 30 phút:

1. Viết Java dùng `Instant.now().plus(Duration.ofMinutes(30)).getEpochSecond()`.
2. Lưu `expiresAt` là DynamoDB Number.
3. Bật TTL attribute trong cấu hình table (theo môi trường thực hành).
4. Sau thời điểm hết hạn, giả lập DynamoDB vẫn trả về item; application phải làm gì?
5. So sánh FilterExpression với kiểm tra expiry ở application về độ đúng và cost.
6. Nếu User revoke session ngay lập tức, vì sao không thể chỉ chờ background TTL delete?
7. Nếu hệ dùng Global Tables, giải thích replica consistency và replicated TTL delete cost.

### Bài tập 5 — Query với nhiều trang và FilterExpression

Bảng Orders có:

```text
PK = USER#u-42
SK = ORDER#<time>#<orderId>
state = PENDING / PAID / CANCELLED
```

Yêu cầu lấy 50 PENDING orders:

1. Viết Query theo PK, có FilterExpression trên state.
2. Chứng minh một page có thể trả 0 items nhưng LastEvaluatedKey vẫn còn.
3. Viết Java loop phân trang với maxPages, deadline và cursor trả về client.
4. Đo ConsumedCapacity; tại sao 50 returned items không thể dùng để suy 50 read units?
5. Đề xuất GSI/sparse index cho Pending orders theo User+time; xét GSI eventual consistency.
6. Kiểm tra index key không nóng khi có một tenant chứa phần lớn orders.

### Bài tập 6 — BatchWriteItem, retry và idempotency

Nhập 2.000 audit events độc lập với event ID ổn định:

1. Chia thành nhiều BatchWriteItem requests không quá 25 writes/request.
2. Nếu một response có 7 UnprocessedItems, chỉ retry 7 items đó.
3. Thiết kế exponential backoff + jitter, max attempts và retry queue bền vững.
4. Nếu client timeout khi response chưa đến, giải thích unknown outcome và cách chống duplicate.
5. Đối chiếu trạng thái cuối bằng event ID, không chỉ đếm number of batch calls.
6. Đo WCU, GSI amplification và error rate dưới tải skewed.

### Bài tập 7 — Inventory có điều kiện

Một SKU có quantity 10; hai HTTP requests đồng thời muốn trừ 8:

1. Viết `UpdateItem` với `ConditionExpression quantity >= :amount`.
2. Giải thích vì sao không thể cả hai cùng thành công nếu dùng một item/condition đúng.
3. Khi điều kiện thất bại, trả domain conflict thay vì throttle retry.
4. Khi request đầu timeout sau khi update thành công, tại sao retry trừ tiếp 8 có thể sai nếu số lượng sau update vẫn đủ?
5. Thiết kế operation ID và `TransactWriteItems` cập nhật inventory + receipt trong phạm vi AWS hỗ trợ, cân nhắc client token.
6. Nếu order chính được lưu MongoDB, xác định transaction boundary và outbox/saga cần thiết.

### Bài tập 8 — Dự toán chi phí tổng thể

Một ứng dụng Java có ba loại dữ liệu:

```text
Profiles: 1,000,000 items, 2 KB/item, cập nhật ít.
Sessions: 5,000,000 items, 0.8 KB/item, TTL 24 giờ.
Events: 10,000,000 items/ngày, 1.1 KB/item, giữ 7 ngày.
GSI_1: dự kiến một entry 0.9 KB cho mỗi Event.
```

1. Ước lượng WCU/WRU cần khi nhập Events theo số events/s thực tế.
2. Ước lượng GSI write units và storage riêng.
3. Tính approximate steady-state storage từ retention **sau khi** TTL cleanup hoạt động, lưu ý overhead và deletion lag.
4. So sánh provisioned với on-demand cho tải phẳng và tải chỉ tập trung 2 giờ/ngày.
5. Cộng yếu tố backup/PITR, Streams, Global Tables nếu được bật.
6. Nếu mục tiêu giảm phí 30%, chọn thay đổi theo dữ liệu đo được, không chỉ giảm TTL bừa bãi.

### Bài tập 9 — So sánh với kho khác trong module

Giả sử nền tảng cần:

```text
User document đa thuộc tính          -> ?
Product cache với TTL vài phút      -> ?
Audit events theo user và ngày      -> ?
Social graph 3 hop                  -> ?
Order state lookup theo key         -> ?
```

Với mỗi trường hợp:

1. Đề xuất DynamoDB, MongoDB, Redis, Cassandra hoặc Neo4j dựa trên access patterns.
2. Nêu điểm mạnh và chi phí/độ phức tạp của lựa chọn.
3. Nếu dùng DynamoDB, thiết kế PK/SK, GSI cần thiết và TTL policy.
4. Giải thích consistency và idempotency requirements.
5. Nếu có projection qua nhiều kho, xác định source of truth, outbox và cách rebuild.

### Câu hỏi tự kiểm tra

1. DynamoDB logical partition key và physical partition khác nhau như thế nào?
2. Sort key khác nhau có tự phân tải ghi sang nhiều physical partitions không?
3. Một bài viral có thể bị throttled dù table còn dư capacity không? Vì sao?
4. Adaptive capacity giải quyết được điều gì và không thể đảm bảo điều gì?
5. Provisioned mode và on-demand mode khác nhau trong cách mua/tính phí?
6. Vì sao on-demand vẫn có thể throttling?
7. Throttling từ GSI ảnh hưởng base table writes thế nào?
8. ThrottlingReason giúp xác định điều gì?
9. Tại sao jitter và backpressure cần đi cùng retry?
10. Một GetItem 5 KB strong/eventual tiêu thụ đơn vị đọc nào theo quy tắc?
11. Một PutItem 1,5 KB dùng bao nhiêu WCU?
12. UpdateItem chỉ thay 10 bytes có được tính tiền theo 10 bytes không?
13. ProjectionExpression có giảm RCU của GetItem theo số fields trả về không?
14. FilterExpression có làm DynamoDB đọc ít items trước filter không?
15. Vì sao Query/Scan trả 0 items vẫn có thể có LastEvaluatedKey?
16. DynamoDB GSI có hỗ trợ strongly consistent reads không?
17. TTL attribute cần là String ISO, Number milliseconds hay Number epoch seconds?
18. Vì sao TTL không được dùng như kiểm tra session expiration duy nhất?
19. TTL deletes và replicated TTL deletes có cùng billing behavior không?
20. BatchWriteItem hỗ trợ condition và transaction all-or-nothing không?
21. UnprocessedItems khác với client timeout trước response ở chỗ nào?
22. Một conditional update thành công rồi timeout có thể bị xử lý lặp ra sao?
23. Tại sao một index trên status có thể là hot index?
24. Write sharding giúp ghi và làm khó đọc như thế nào?
25. DynamoDB Local có kiểm thử được warm throughput, adaptive capacity và TTL deletion timing của AWS thật không?

## 23. Checklist thiết kế trước khi triển khai và kết luận

### 23.1. Từ access pattern đến phân bố tải

```mermaid
flowchart TD
    A[Liệt kê truy vấn và business invariants] --> B[Chọn PK/SK và kích thước item]
    B --> C[Ước lượng traffic/key distribution]
    C --> D{Hot key hoặc range?}
    D -->|Có| E[Time bucket / write sharding / thay access pattern]
    D -->|Không| F[Đánh giá table và GSI capacity]
    E --> F
    F --> G[Chọn provisioned/on-demand + quota/headroom]
    G --> H[Thiết kế retry, idempotency, backpressure]
    H --> I[Retention/TTL và consistency contract]
    I --> J[Ước lượng read/write/index/storage cost]
    J --> K[Benchmark skew/burst, TTL, throttling]
    K --> L[Dashboard, alert, runbook và production rollout]
```

### 23.2. Checklist giao bài cho đội Java và vận hành

| Câu hỏi | Bằng chứng cần có |
|---|---|
| API query bằng những key nào? | Danh sách access patterns, PK/SK/GSI query examples |
| Partition key có phân bố đều ở peak không? | Key distribution histogram, hot key tests |
| Một hot item có thể bị update quá thường xuyên không? | Per-entity write rates, contention tests |
| Nếu dùng sharding, read path ra sao? | Fan-out/merge/pagination strategy và chi phí |
| Chọn provisioned hay on-demand vì sao? | Thống kê peak/off-peak, cost + capacity model |
| GSI có key skew hoặc write amplification không? | GSI consumed units, size/projection, bottleneck test |
| Throttling được phân loại đúng resource không? | Error reasons, operation metrics và runbook |
| SDK retry có idempotent không? | Stable event ID/token/receipt và timeout fault test |
| Có backpressure khi quá tải không? | Bounded queue/in-flight requests và queue age metrics |
| TTL có đúng type và đã enabled chưa? | Number epoch seconds, table configuration, test expiry logic |
| Security session có phụ thuộc xóa TTL tức thì không? | Business expiry check, revocation semantics |
| Query/Scan có page/cost budget không? | LastEvaluatedKey handling, ReturnConsumedCapacity metrics |
| Chi phí đã gồm indexes/replication/storage chưa? | Estimate theo Region, mode, resources và feature |
| Có test trên môi trường gần AWS thật không? | Throttling, burst, GSI, retention và skewed workload |
| Có thể khôi phục sau lỗi multi-store không? | Source of truth, outbox, idempotent projection consumers |

### 23.3. Những nguyên tắc không thể bỏ qua

**Thứ nhất, tối ưu phân bố tải trước khi chỉ tăng capacity.** Một bảng nhiều WCU nhưng có một hot PK/GSI key vẫn có thể throttling. Dùng time bucket, shard và thiết kế access patterns khi cần; ghi rõ chi phí query fan-out đổi lại.

**Thứ hai, phân biệt write/read work với số API calls.** Một GetItem 8 KB không có cùng units như GetItem 1 KB; một UpdateItem lớn không được tính theo số bytes field đổi; BatchWriteItem gồm 25 items vẫn tiêu thụ capacity theo từng write.

**Thứ ba, TTL là công cụ retention bất đồng bộ, không phải cơ chế xóa tức thì hoặc bảo mật.** Application phải kiểm tra `expiresAt`, policy revocation và độ trễ khi Global Tables hoặc downstream consumers liên quan.

**Thứ tư, throttling cần chẩn đoán theo table, GSI, keyrange và quota.** Hãy đo units, retries, hot keys, p99 và error reasons. Exponential backoff có jitter phải đi cùng **bounded concurrency**; retry không được tạo business ID mới hoặc nhân tác dụng của counter/stock decrement.

**Thứ năm, chi phí tổng thể không chỉ gồm RCU/WCU của base table.** Index projection, GSI writes, on-demand vs provisioned, storage, TTL lag, backup/restore, Streams, replicated writes và các service tích hợp đều có thể ảnh hưởng hóa đơn.

**Kết luận:** Thiết kế DynamoDB đúng trong ứng dụng Java không dừng ở việc PutItem/GetItem chạy thành công. Phải lựa chọn khóa theo truy vấn, đo phân bố traffic, nhận biết giới hạn service và tính consistency phù hợp. Khi ứng dụng còn dùng MongoDB, Redis, Cassandra và Neo4j, hãy giữ nguồn dữ liệu có thẩm quyền và business IDs ổn định, chọn công cụ theo workload và thiết kế idempotent recovery giữa các kho. **Một thiết kế tốt vừa không bị nghẽn ở hot key, vừa giới hạn chi phí đọc/ghi, vừa đúng khi TTL trễ hoặc request bị throttled/timeout.**
