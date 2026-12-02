# Phân biệt phân vùng dữ liệu với tăng số luồng xử lý

Một pipeline Java xử lý một triệu sự kiện thanh toán. Nhóm phát triển muốn chạy nhanh hơn và đang cân nhắc hai thay đổi:

- **Tăng số luồng xử lý (threads)** từ 2 lên 8 trong cùng một tiến trình JVM.
- **Tăng số phân vùng dữ liệu (partitions/shards)** từ 2 lên 8 để phân phối các đơn hàng theo khóa sang nhiều đơn vị sở hữu.

Hai thay đổi này đều có thể ảnh hưởng throughput, nhưng **không giải quyết cùng một vấn đề**. Thread là **tài nguyên thực thi**; partition là **cách chia và định tuyến dữ liệu/trạng thái**. Tăng thread không tự tạo thêm partition, cũng không làm một khóa đang bị giữ bởi một owner có thể tự động được cập nhật bởi nhiều worker an toàn. Ngược lại, tăng partition không tự tạo CPU, luồng Java, băng thông mạng hoặc khả năng ghi database.

Chủ đề nằm trong chương **Xử lý phân tán** của module **DATA_PROCESSING**. Ta sẽ đặt quyết định partitioning vào pipeline **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp** bằng **Java Collections và Stream API**; từ đó phân tích các mô hình **batch, streaming, phân tán**, cùng trạng thái theo khóa, cửa sổ thời gian, điều tiết tải, checkpoint, lỗi và đối soát.

## 1. Câu hỏi nền tảng: chia dữ liệu hay chia năng lực chạy?

Hãy tách hai câu hỏi:

1. **Bản ghi này nằm ở đâu và ai được quyền thay đổi trạng thái liên quan?** Đây là vấn đề **phân vùng dữ liệu, khóa định tuyến và quyền sở hữu logic**.
2. **Một thời điểm có bao nhiêu tác vụ có thể chạy?** Đây là vấn đề **threads, executors, processes, CPU cores và workers**.

| Khía cạnh | Partition dữ liệu | Thread/luồng xử lý |
| --- | --- | --- |
| Bản chất | Đơn vị chia/định tuyến dữ liệu hoặc trạng thái | Đơn vị thực thi lệnh trong JVM |
| Tiêu chí chia | Khóa băm, dải khóa, thời gian, nguồn, số partition | Pool size, scheduler, CPU, I/O |
| Quyết định | Một bản ghi thuộc partition nào | Task nào đang được chạy vào lúc nào |
| Có thể tồn tại khi không chạy? | Có; dữ liệu vẫn được lưu theo partition | Không thực hiện công việc nếu không có thread/worker |
| Đổi cấu hình tác động gì? | Có thể đổi routing, locality, ordering, state ownership | Đổi concurrency, contention, scheduling và latency |
| Thứ tự trong một khóa | Có thể giữ được khi thiết kế partition/queue/owner phù hợp | Nhiều thread cùng xử lý không mặc nhiên giữ thứ tự |
| Khả năng tăng throughput | Tạo đơn vị song song độc lập, giới hạn bởi tải thực và số owner | Sử dụng năng lực tính toán có sẵn, giới hạn bởi phần việc và bottleneck |
| Rủi ro | Skew/hot keys, shuffle, reshard, state migration | Race, lock contention, queue tăng, CPU/GC quá tải |
| Mối quan hệ | Một partition có thể được xử lý lần lượt qua nhiều thread theo thời gian | Một thread có thể xử lý **nhiều partition** nối tiếp |

Trong thực tế, từ **partition** có thể chỉ **Kafka topic partition**, **shard của database**, **file partition**, **partition trong một distributed dataset**, hoặc **keyed state partition** của engine. Các loại này **không mặc nhiên cùng một đơn vị**: cần ghi rõ đang nói partition ở ranh giới nào và nó bảo đảm điều gì.

### 1.1. Sơ đồ hai trục độc lập

```mermaid
flowchart LR
    A["Nguồn sự kiện"] --> B{"Định tuyến theo khóa"}
    B --> P0["Partition 0"]
    B --> P1["Partition 1"]
    B --> P2["Partition 2"]
    B --> P3["Partition 3"]
    P0 --> W0["Worker task"]
    P1 --> W1["Worker task"]
    P2 --> W2["Worker task"]
    P3 --> W3["Worker task"]
    W0 --> E["Executor với T threads"]
    W1 --> E
    W2 --> E
    W3 --> E
    E --> F["Merge kết quả / sink"]
```

Trong minh họa có **4 partition**, nhưng số thread của executor `T` có thể bằng **1, 2 hoặc 4**. Khi `T=1`, executor chạy các task partition lần lượt. Khi `T=2`, tối đa hai task partition cùng chạy ở một thời điểm. Khi `T=8` nhưng chỉ có bốn task partition độc lập, phần capacity còn lại không tự sinh thêm bốn partition-task.

Lưu ý: một engine streaming hoặc broker có thể tách **logical partition** khỏi **task slot**, còn cơ chế xử lý có thể là event loop bất đồng bộ hoặc coroutine, không nhất thiết một partition = một Java thread. Sơ đồ chỉ dùng để làm rõ hai trục thiết kế.

## 2. Phân vùng dữ liệu: chia theo định danh, không phải theo thread

Phân vùng là ánh xạ bản ghi vào một nhóm con dựa trên một quy tắc xác định:

```text
partitionId = partitioner(recordKey, partitionCount, partitionerVersion)
```

Ví dụ với đơn hàng:

```text
businessKey = (tenantId, orderId)

T1/O1, revision 1 --> partition 2
T1/O1, revision 2 --> partition 2
T1/O1, CANCELLED  --> partition 2

T1/O2             --> partition 0
T2/O1             --> partition 3
```

Các ID partition chỉ là minh họa; kết quả thực tế phụ thuộc thuật toán hash và serialization của key. Hai đơn có cùng `orderId` nhưng thuộc tenant khác nhau **không phải cùng một business key** nếu hệ hỗ trợ multi-tenant.

### 2.1. Phân vùng theo hash key

Một cách thường gặp:

```text
partition = floorMod(stableHash(canonicalBusinessKey), P)
```

Ưu điểm:

- Các thay đổi có cùng business key được đưa về **cùng partition logic** khi dùng cùng partitioner và `P`.
- Phân tán tương đối đều nếu khóa và hàm hash có phân bố phù hợp.
- Hỗ trợ keyed state: latest revision, dedup, phiên/cửa sổ của một thực thể.

Điều kiện:

- Chuẩn hóa **kiểu dữ liệu và khóa** trước khi tính hash: `(tenantId,orderId)` phải khác `orderId` đơn lẻ.
- Sử dụng hash/serialization ổn định giữa các ngôn ngữ, tiến trình và phiên bản engine.
- Một **hot key** vẫn về một partition; hash đều trên **số khóa** không bảo đảm đều trên **số sự kiện**.
- Đổi `P` thường làm thay đổi ánh xạ của nhiều khóa; phải có kế hoạch reshard và chuyển state.

**Không lấy `Object.hashCode()` của một ứng dụng đơn lẻ làm hợp đồng phân vùng lâu dài** cho cluster khác ngôn ngữ hoặc lần rescale: phải có định nghĩa partitioner chuẩn, version và cơ chế quản lý ownership rõ ràng.

### 2.2. Phân vùng theo range

Ví dụ chia dải thời gian hoặc khóa:

```text
Event day < 2026-11-01        -> partition A
2026-11-01 <= day < 2026-12-01 -> partition B
day >= 2026-12-01              -> partition C
```

Range partition thuận tiện khi truy vấn theo khoảng, thực hiện sort/merge, scan dữ liệu có thứ tự hoặc khoanh vùng một phần lịch sử. Nhưng nếu gần như mọi event mới đều thuộc tháng hiện tại, partition B có thể thành **điểm nóng**. Cần theo dõi skew và cách chia dải nhỏ hơn hoặc phối hợp hash trong range.

Với event time, một event đến muộn của tháng cũ vẫn cần được định tuyến vào partition tương ứng nếu hợp đồng lưu trữ theo **event time**, không chuyển nó sang partition tháng nhận dữ liệu chỉ vì processing time mới hơn.

### 2.3. Round-robin, nguồn partition và custom partitioner

Round-robin phân các bản ghi lần lượt vào các partition bất kể khóa. Nó có thể phân tải **stateless transform** đều hơn trong một số trường hợp, nhưng **không giữ toàn bộ revision của cùng đơn trong một partition**. Do đó phải **repartition theo business key** trước bước giữ keyed state.

Nếu nguồn đã partition theo một khóa, bước sau có thể **tái sử dụng** partitioning chỉ khi khóa, comparator, snapshot và bảo đảm định tuyến đúng với bước đó. Đừng nghĩ “đã có partition từ broker” thì mọi phép join/group đều đúng mà không cần shuffle.

| Cách phân vùng | Phù hợp | Cần cảnh giác |
| --- | --- | --- |
| Hash theo `(tenant,order)` | Latest revision, dedup/state theo đơn | Hot order, thay `P` làm di chuyển state |
| Hash theo `(day,tenant,segment)` | Aggregate nhóm/cửa sổ | Không đủ để quyết định revision cùng đơn nếu group đổi |
| Range theo event time | Truy vấn khoảng, external sort, retention | Tải dồn vào dải thời gian mới |
| Round-robin | Stateless CPU tasks hoặc balance sơ bộ | Mất locality và thứ tự theo key |
| Source partition cố định | Đọc log và tiến độ offset | Offset chỉ có nghĩa trong partition nguồn |
| Custom/skew-aware | Hot-key partial, phân chia dựa workload | Tăng độ phức tạp merge và phục hồi |

## 3. Tăng thread: tăng khả năng chạy tác vụ, không đổi routing

Trong Java 17:

```java
ExecutorService pool = Executors.newFixedThreadPool(4);
```

Lệnh trên tạo executor có tối đa **4 worker threads** thực thi task ở một thời điểm. Nó **không**:

- Tạo bốn source partition mới;
- Tự định tuyến revision theo khóa;
- Tự bảo vệ `HashMap` khỏi concurrent mutation;
- Bảo đảm thứ tự xử lý theo event time hoặc order revision;
- Tăng throughput vượt khả năng sink/database;
- Giới hạn số task chờ trong queue nội bộ của executor.

Đối với `Executors.newFixedThreadPool`, số worker là hữu hạn nhưng **task queue có thể tăng rất lớn** nếu producer liên tục `submit()` mà không đặt giới hạn in-flight. **Không dùng số thread làm đại diện cho bộ nhớ chờ được giới hạn.**

### 3.1. Thread so với worker, task và process

| Khái niệm | Ví dụ | Bản chất |
| --- | --- | --- |
| **Thread** | `pool-1-thread-2` | Luồng thực thi trong JVM |
| **Task** | Xử lý partition 3 từ offset 100 đến 200 | Đơn vị công việc được scheduling |
| **Worker process/instance** | Một JVM chạy trên máy/pod | Có thể có nhiều thread và task |
| **Task slot** | Engine cho phép chạy một task | Giới hạn lịch chạy theo framework |
| **Partition** | `orders-topic/p2` hoặc keyed shard `p2` | Đơn vị dữ liệu và đôi khi state/offset |
| **Executor pool** | `newFixedThreadPool(4)` | Nơi thực thi task |

“Tăng 4 worker” có thể nghĩa khác hẳn “tăng 4 thread trong một worker”. Một worker JVM mới có heap/connection/GC riêng và cần được engine gán partition; nó không tự có dữ liệu nếu không có task/ownership.

### 3.2. Khi tăng thread hữu ích?

Tăng thread có thể giúp khi:

- Có **nhiều task độc lập** đang chờ chạy và CPU/IO chưa bị bão hòa;
- Công việc I/O-bound có khả năng chồng lấn thời gian chờ;
- Có nhiều partition/task đủ nhỏ để phân tải;
- Per-record stateless parsing thực sự đủ dữ liệu và không gây contention quá mức.

Tăng thread ít hoặc không hữu ích khi:

- Chỉ có một keyed task phải xử lý tuần tự, dù máy có 32 core;
- Một hot key dồn phần lớn công việc về một owner;
- Database sink đã chạm giới hạn throughput;
- Hệ tiêu tốn thời gian ở global lock, synchronized block hoặc GC;
- Các task chạy thêm chỉ làm queue đầu ra đầy nhanh hơn;
- Bộ nhớ state không còn đủ để cho phép tăng concurrency.

### 3.3. Quan hệ giữa partition task và threads

Với mô hình mỗi partition có một task được xử lý tuần tự, số task chạy đồng thời tối đa trong một JVM là:

```text
concurrentPartitionTasks <= min(
    numberOfRunnablePartitions,
    availableWorkerThreads
)
```

Giới hạn này **chỉ đúng cho mô hình một task tuần tự trên mỗi partition**. Một engine có operator pipelining, async I/O hoặc chia nhỏ subtask có thể tổ chức khác. Dù vậy, thông điệp vẫn giữ nguyên: **tài nguyên thực thi và độ song song hợp lệ của dữ liệu phải cùng tồn tại**.

## 4. Chọn khóa theo phép toán: một pipeline cần nhiều cách phân vùng

Pipeline DATA_PROCESSING có thể chuyển giữa nhiều khóa:

```mermaid
flowchart TD
    A["Raw events từ nhiều source partitions"] --> B["Parse/validate/normalize stateless"]
    B --> C["Repartition theo (tenantId,orderId)"]
    C --> D["Latest order state, revision, dedup"]
    D --> E["Tạo đóng góp/delta đúng một lần"]
    E --> F["Join/enrichment theo customerId hoặc snapshot"]
    F --> G["Repartition theo (businessDay,tenantId,segment)"]
    G --> H["Group sum/count, window state"]
    H --> I["Sink upsert, checkpoint, đối soát"]
```

Đây là **cấu trúc khái niệm**, không phải một quy định bắt buộc rằng mọi hệ phải shuffle hai lần. Có thể tận dụng broadcast dimension hoặc kết hợp operator, nhưng chỉ khi **ngữ nghĩa khóa và state ownership** vẫn chính xác.

### 4.1. Khóa của dedup khác khóa của group

Ví dụ:

```text
eventKey    = (tenantId, eventId)
orderKey    = (tenantId, orderId)
customerKey = (tenantId, customerId)
groupKey    = (businessDay, tenantId, segment)
windowKey   = (windowStart, tenantId, segment)
```

Định tuyến mọi event theo `eventId` giúp gom các delivery của cùng event, nhưng các **revision khác eventId** của cùng order có thể vào các partition khác nhau. Vì vậy phải **chuyển về `orderKey`** khi giữ latest order state.

Sau khi xác định đóng góp cuối của đơn, các order của cùng `groupKey` có thể nằm ở nhiều partition order khác nhau. Muốn tổng doanh thu đúng, phải **merge partial** hoặc **shuffle theo groupKey**; không thể coi mỗi partition order đã chứa đầy đủ một nhóm doanh thu.

### 4.2. Join và enrichment

Với join lớn giữa fact và dimension, cần chọn:

- **Partitioned join** theo join key: hai phía được phân phối nhất quán để các cặp có thể gặp nhau.
- **Broadcast hash join** nếu dimension nhỏ đủ để đặt trong bộ nhớ mỗi worker và snapshot giống nhau.
- **Sort-merge join** nếu dữ liệu có thứ tự phù hợp hoặc có thể sort với chi phí chấp nhận được.
- **Temporal/as-of join** khi dimension thay đổi theo thời gian: chọn bản tham chiếu có hiệu lực đúng tại event time.

Nếu dimension có **3 dòng cùng customer key** nhưng phép đo định nghĩa một khách chỉ có một segment, cần giải quyết uniqueness/as-of trước khi kết luận “số tiền tăng ba lần là do partition sai”. Fanout join là một vấn đề ngữ nghĩa và hiệu năng riêng.

### 4.3. Event time và cửa sổ chồng lấn

Một sự kiện lúc 10:07 có thể thuộc hai cửa sổ 10 phút trượt mỗi 5 phút:

```text
[10:00,10:10) và [10:05,10:15)
```

Nếu partition theo `(tenantId,eventId)`, mỗi event nằm một partition nguồn, nhưng bước tạo membership có thể tạo **hai `windowKey`** và gửi tới hai owner khác nhau. Đó là **hai đóng góp hợp lệ**, không phải gửi trùng.

Khi event đến muộn do backlog hoặc worker lỗi, membership phải dựa trên **event time**, không đổi theo lúc thread được scheduler chạy. Watermark và allowed lateness quyết định khi nào state cửa sổ được chốt/dọn, không phải việc tăng số thread.

## 5. Cân nhắc thứ tự, quyền sở hữu và key skew

### 5.1. Thứ tự trong một partition là bảo đảm có điều kiện

Một broker log có thể cung cấp thứ tự offset **trong cùng partition**, nhưng:

- Không bảo đảm thứ tự toàn cục giữa các partition;
- Không tự đảm bảo `eventTime` tăng dần theo offset;
- Không đảm bảo các worker xử lý bất đồng bộ sẽ **commit** theo cùng thứ tự;
- Không cứu được khi producer chuyển partition key hoặc partitioner không ổn định;
- Không sửa thứ tự revision 2 đến trước revision 1 nếu nguồn phát như vậy.

Nếu latest state của một order phụ thuộc revision, hãy dùng **revision/sequence** làm quy tắc nghiệp vụ, ngay cả khi đã route cùng partition. Với phép cộng các sự kiện độc lập, việc thay đổi thứ tự có thể không ảnh hưởng kết quả nếu số học và reducer có tính kết hợp/giao hoán phù hợp.

### 5.2. Key ownership cần có giao thức thay chủ

Một owner có thể xử lý tuần tự các sự kiện của khóa. Khi chuyển một partition từ worker A sang B, cần đảm bảo:

1. A ngừng ghi hoặc bị **fence** không còn quyền commit;
2. State và checkpoint phù hợp được chuyển hoặc khôi phục tại B;
3. B tiếp tục từ đúng source position hoặc replay idempotent;
4. Sink không nhận các output mâu thuẫn từ A và B;
5. Không có khoảng dữ liệu bị bỏ hoặc áp hai lần.

Đổi `hash(key) mod P` từ `P=4` sang `P=8` có thể đổi owner của nhiều khóa. **Đừng áp dụng việc thay số partition trong code demo trực tiếp lên production khi đang có keyed state bền vững** nếu chưa có reshard/migration plan.

### 5.3. Hash đều theo khóa không giải quyết hot key

Giả sử có 1.000 khóa nhưng `T1/VIP` chiếm 75% số giao dịch. Hàm hash vẫn có thể phân **số khóa** đều qua 8 partition, trong khi partition chứa `T1/VIP` nhận quá nhiều công việc.

| Vấn đề | Triệu chứng | Cách tiếp cận |
| --- | --- | --- |
| Hot key | Một partition lag lớn, các partition khác rảnh | Partial aggregation/salting hợp lệ với count/sum |
| High cardinality | Mỗi partition có quá nhiều state key | Spill, state backend, partitioning, retention |
| Hot range | Gần mọi event rơi vào dải thời gian hiện tại | Chia range nhỏ hơn hoặc hash trong range |
| Skew từ join | Một key tạo rất nhiều cặp `L(k)×R(k)` | Phân phối join phù hợp, kiểm tra fanout |
| Sink hot row | Nhiều partial tranh chấp cùng một output key | Chia partial có version rồi merge, giảm contention |

Với **sum/count** của các event độc lập, có thể tạo `(groupKey,salt)` rồi merge về `groupKey`. Nhưng với latest revision của một order, salting delivery ngẫu nhiên có thể tách state của cùng order và làm kết quả sai. Cần đặt đúng ranh giới trước/sau khi giải quyết revision và chống trùng.

## 6. Ví dụ dữ liệu: phân vùng theo order, tổng hợp theo group

Giả sử nguồn gồm **20 lượt nhận**, mỗi lần mang `(tenantId,orderId,revision,status,segment,amountVnd,eventTime)`. Hợp đồng:

- `orderKey=(tenantId,orderId)` định danh duy nhất một đơn theo tenant;
- Revision lớn hơn thay trạng thái trước, revision thấp hơn là **STALE**;
- Cùng revision và payload chuẩn hóa giống hệt là **DUPLICATE**;
- Cùng revision nhưng payload khác là **CONFLICT** và phải cách ly;
- Bản có revision không hợp lệ hoặc tiền âm là **REJECTED**, không ghi đè state đúng trước đó;
- Chỉ trạng thái **PAID cuối cùng** đóng góp doanh thu; `CANCELLED` không đóng góp;
- `businessDay` được xác định theo event time trong `Asia/Ho_Chi_Minh`;
- Các partial trên nhiều partition order cuối cùng phải được merge theo `GroupKey=(businessDay,tenantId,segment)`.

| Lượt | Order | Rev | Trạng thái | Tiền VND | Ý nghĩa |
| ---: | --- | ---: | --- | ---: | --- |
| 1 | T1/O1 | 1 | PAID | 100 | Nhóm T1/VIP ngày 29 |
| 2 | T1/O2 | 1 | PAID | 200 | Nhóm T1/NEW ngày 28 |
| 3 | T2/O3 | 1 | PAID | 300 | Nhóm T2/TRIAL ngày 29 |
| 4 | T1/O1 | 2 | PAID | 150 | Sửa tiền O1 |
| 5 | T1/O4 | 1 | PAID | 80 | Nhóm T1/VIP ngày 29 |
| 6 | T1/O2 | 2 | PAID | 220 | O2 đổi sang ngày 29 |
| 7 | T2/O5 | 1 | PAID | 50 | Nhóm T2/TRIAL ngày 28 |
| 8 | T1/O4 | 2 | CANCELLED | 80 | Rút O4 khỏi doanh thu |
| 9 | T1/O1 | 2 | PAID | 150 | Gửi lại cùng Instant |
| 10 | T1/O2 | 1 | PAID | 200 | Revision cũ đến sau |
| 11 | T2/O6 | 1 | PAID | 120 | Nhóm T2/TRIAL ngày 29 |
| 12 | T1/O7 | 1 | PAID | 75 | Nhóm T1/VIP ngày 29 |
| 13 | T2/O5 | 2 | PAID | 70 | Sửa tiền O5 |
| 14 | T1/O8 | 1 | PAID | -10 | Sai hợp đồng số tiền |
| 15 | T1/O1 | 2 | PAID | 999 | Xung đột cùng revision |
| 16 | T2/O9 | 1 | CANCELLED | 500 | Hợp lệ, không đóng góp |
| 17 | T1/O10 | 1 | PAID | 30 | Nhóm T1/NEW ngày 28 |
| 18 | T2/O11 | 1 | PAID | 90 | Nhóm T2/TRIAL ngày 29 |
| 19 | T1/O7 | 1 | PAID | 75 | Gửi lại cùng Instant |
| 20 | T2/O3 | 0 | PAID | 300 | Revision không hợp lệ |

Sau khi chốt 20 lượt:

```text
received = 20
appliedChange = 14
duplicate = 2
stale = 1
rejected = 3

20 = 14 + 2 + 1 + 3
currentEntities = 10
paidEntities = 8
cancelledEntities = 2
```

**`appliedChange` là số lần thay đổi hợp lệ được áp vào state**, không phải số đơn đang PAID: một đơn có thể nhận nhiều revision rồi cuối cùng CANCELLED.

Kết quả doanh thu cuối:

| Ngày | Tenant | Segment | Count | Sum (VND) |
| --- | --- | --- | ---: | ---: |
| 2026-11-28 | T1 | NEW | 1 | 30 |
| 2026-11-28 | T2 | TRIAL | 1 | 70 |
| 2026-11-29 | T1 | NEW | 1 | 220 |
| 2026-11-29 | T1 | VIP | 2 | 225 |
| 2026-11-29 | T2 | TRIAL | 3 | 510 |
| **Tổng** | | | **8** | **1.055** |

**Cùng một tập nguồn** sẽ được dùng để so: `P=4,T=1`; `P=4,T=3`; và `P=7,T=2`. Trong demo, thay số partition chỉ làm **chia lại dữ liệu từ đầu trên snapshot bất biến**, không mô phỏng rescale state đang hoạt động. Tất cả cấu hình phải cho **5 nhóm, 8 đơn PAID, tổng 1.055 VND**.

## 7. Java 17: bốn hoặc bảy partition, một hoặc nhiều threads

Ví dụ đầy đủ có hai tầng tính:

1. **Phân vùng raw theo `OrderKey` trước khi lập task**; giữ nguyên thứ tự xuất hiện trong snapshot nguồn bên trong từng partition. Mỗi task tự quản lý `latestOrderState` của partition đó, phân loại revision và loại bản lỗi.
2. **Tổng hợp partial** từ những order state cuối của từng partition theo `GroupKey`; một nhóm doanh thu có thể xuất hiện ở nhiều partial và phải được merge.

Số thread chỉ ảnh hưởng **số partition-task được thực thi đồng thời**. Chương trình so kết quả của các cấu hình `(4 partitions,1 thread)`, `(4,3)` và `(7,2)` với một **full rebuild tuần tự** từ cùng snapshot, sau đó kiểm tra golden count/sum của từng nhóm.

### 7.1. Các bất biến của mã mẫu

```text
receivedDeliveries
  = appliedChanges + duplicateDeliveries + staleRevisions + rejected

currentEntities = paidEntities + cancelledEntities
sum(group.count) = paidEntities
sum(group.sum) = sum(amount của latest PAID orders)

for each groupKey in union(distributedKeys, referenceKeys):
    distributed.count = reference.count
    distributed.sum   = reference.sum
```

**Đếm appliedChanges khác đếm đơn hiện hành**: `O1` được áp revision 1 và 2 nên tính hai thay đổi, nhưng chỉ giữ một trạng thái cuối. `O4` từng PAID rồi CANCELLED, nên được áp hai lần nhưng đóng góp hiện tại bằng 0.

### 7.2. Chương trình độc lập

Lưu thành `PartitionVsThreadsDemo.java` và thực hành với Java 17:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.stream.Collectors;

public class PartitionVsThreadsDemo {
    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    record OrderKey(String tenantId, String orderId) {}
    record Raw(String sourceRef, String tenantId, String orderId,
               long revision, String segment, String status,
               String amountVnd, String eventTime) {}

    record OrderState(OrderKey key, long revision, String segment,
                      String status, BigDecimal amountVnd,
                      Instant eventTime) {}

    record GroupKey(LocalDate day, String tenantId, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            if (byDay != 0) return byDay;
            int byTenant = tenantId.compareTo(other.tenantId);
            return byTenant != 0
                ? byTenant : segment.compareTo(other.segment);
        }
    }

    // Partial sum/count bất biến, không chia sẻ mutable accumulator.
    record Stats(long count, BigDecimal sum) {
        static Stats zero() {
            return new Stats(0, BigDecimal.ZERO);
        }
        Stats plus(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                sum.add(other.sum)
            );
        }
    }

    record PartitionResult(
        Map<OrderKey, OrderState> latest,
        long received, long applied, long duplicate,
        long stale, long rejected
    ) {}

    record RunResult(
        int partitions, int threads,
        Map<OrderKey, OrderState> latest,
        Map<GroupKey, Stats> groups,
        long received, long applied, long duplicate,
        long stale, long rejected
    ) {}

    record Reference(
        Map<OrderKey, OrderState> latest,
        Map<GroupKey, Stats> groups
    ) {}

    static final class DataProblem extends RuntimeException {
        DataProblem(String reason) { super(reason); }
    }

    static String required(String text, String reason) {
        if (text == null || text.isBlank()) {
            throw new DataProblem(reason);
        }
        return text.trim();
    }

    static OrderState normalize(Raw raw) {
        String tenant = required(raw.tenantId(), "MISSING_TENANT");
        String orderId = required(raw.orderId(), "MISSING_ORDER");
        if (raw.revision() <= 0) {
            throw new DataProblem("INVALID_REVISION");
        }
        String segment = required(raw.segment(), "MISSING_SEGMENT")
            .toUpperCase(Locale.ROOT);
        if (!Set.of("NEW", "VIP", "TRIAL").contains(segment)) {
            throw new DataProblem("INVALID_SEGMENT");
        }
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        String money = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);
        Instant eventTime;
        try {
            eventTime = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }

        return new OrderState(
            new OrderKey(tenant, orderId), raw.revision(),
            segment, status, amount, eventTime
        );
    }

    static GroupKey groupOf(OrderState state) {
        return new GroupKey(
            state.eventTime().atZone(BUSINESS_ZONE).toLocalDate(),
            state.key().tenantId(), state.segment()
        );
    }

    // Chỉ dùng trong demo đơn JVM, không là partitioner bền vững
    // cho nhiều ứng dụng hoặc hệ có reshard đang hoạt động.
    static int partitionOf(Raw raw, int partitionCount) {
        OrderKey key = new OrderKey(
            required(raw.tenantId(), "ROUTING_TENANT_REQUIRED"),
            required(raw.orderId(), "ROUTING_ORDER_REQUIRED")
        );
        return Math.floorMod(key.hashCode(), partitionCount);
    }

    // Một partition-task có một owner của Map latest, duyệt tuần tự.
    static PartitionResult processPartition(List<Raw> records) {
        Map<OrderKey, OrderState> latest = new HashMap<>();
        long received = 0;
        long applied = 0;
        long duplicate = 0;
        long stale = 0;
        long rejected = 0;

        for (Raw raw : records) {
            received++;
            OrderState next;
            try {
                next = normalize(raw);
            } catch (DataProblem ex) {
                // Production phải ghi sourceRef + reason vào quarantine.
                rejected++;
                continue;
            }

            OrderState old = latest.get(next.key());
            if (old == null) {
                latest.put(next.key(), next);
                applied++;
            } else if (next.revision() < old.revision()) {
                stale++;
            } else if (next.revision() == old.revision()) {
                if (next.equals(old)) {
                    duplicate++;
                } else {
                    // Không chọn một bản cùng revision theo arrival.
                    rejected++; // CONFLICTING_REVISION
                }
            } else {
                latest.put(next.key(), next);
                applied++;
            }
        }
        return new PartitionResult(
            latest, received, applied, duplicate, stale, rejected
        );
    }

    // Tính partial cho một partition, rồi merge ở phía coordinator.
    static Map<GroupKey, Stats> partialGroups(
            Map<OrderKey, OrderState> latest) {
        return latest.values().stream()
            .filter(s -> s.status().equals("PAID"))
            .collect(Collectors.groupingBy(
                PartitionVsThreadsDemo::groupOf,
                TreeMap::new,
                Collectors.reducing(
                    Stats.zero(),
                    s -> new Stats(1, s.amountVnd()),
                    Stats::plus
                )
            ));
    }

    static RunResult execute(
            List<Raw> source, int partitionCount, int threadCount)
            throws Exception {
        if (partitionCount < 1 || threadCount < 1) {
            throw new IllegalArgumentException("INVALID_PARALLELISM");
        }

        List<List<Raw>> buckets = new ArrayList<>();
        for (int i = 0; i < partitionCount; i++) {
            buckets.add(new ArrayList<>());
        }
        // Partitioning trước scheduling; thứ tự record theo key được giữ.
        for (Raw raw : source) {
            buckets.get(partitionOf(raw, partitionCount)).add(raw);
        }

        ExecutorService pool = Executors.newFixedThreadPool(threadCount);
        List<Future<PartitionResult>> tasks = new ArrayList<>();
        Map<OrderKey, OrderState> mergedLatest = new HashMap<>();
        Map<GroupKey, Stats> mergedGroups = new TreeMap<>();
        long received = 0;
        long applied = 0;
        long duplicate = 0;
        long stale = 0;
        long rejected = 0;

        try {
            // Số tasks là số partition, KHÔNG phải số Java threads.
            for (List<Raw> bucket : buckets) {
                Callable<PartitionResult> work =
                    () -> processPartition(bucket);
                tasks.add(pool.submit(work));
            }
            for (Future<PartitionResult> task : tasks) {
                PartitionResult part = task.get();
                received += part.received();
                applied += part.applied();
                duplicate += part.duplicate();
                stale += part.stale();
                rejected += part.rejected();

                part.latest().forEach((key, state) -> {
                    if (mergedLatest.putIfAbsent(key, state) != null) {
                        throw new IllegalStateException(
                            "ORDER_OWNED_BY_MULTIPLE_PARTITIONS");
                    }
                });
                partialGroups(part.latest()).forEach((key, stats) ->
                    mergedGroups.merge(key, stats, Stats::plus));
            }
        } finally {
            // Demo hữu hạn, không phải worker lifecycle của engine thật.
            pool.shutdownNow();
        }
        return new RunResult(
            partitionCount, threadCount, mergedLatest, mergedGroups,
            received, applied, duplicate, stale, rejected
        );
    }

    // Oracle đơn giản: dựng latest order từ đầu rồi tính nhóm
    // bằng vòng lặp riêng, không đọc partition-local maps.
    static Reference fullRebuild(List<Raw> source) {
        Map<OrderKey, OrderState> latest = new HashMap<>();
        for (Raw raw : source) {
            OrderState next;
            try {
                next = normalize(raw);
            } catch (DataProblem ex) {
                continue;
            }
            OrderState old = latest.get(next.key());
            if (old == null || next.revision() > old.revision()) {
                latest.put(next.key(), next);
            } else if (next.revision() == old.revision()
                       && !next.equals(old)) {
                // Demo giữ trạng thái hợp lệ cũ và cách ly conflict.
                // Production cần record conflict có sourceRef/reason.
            }
        }
        Map<GroupKey, Stats> groups = new TreeMap<>();
        for (OrderState state : latest.values()) {
            if (state.status().equals("PAID")) {
                groups.merge(
                    groupOf(state),
                    new Stats(1, state.amountVnd()),
                    Stats::plus
                );
            }
        }
        return new Reference(latest, groups);
    }

    static long paidCount(Map<GroupKey, Stats> groups) {
        return groups.values().stream().mapToLong(Stats::count).sum();
    }

    static BigDecimal amountSum(Map<GroupKey, Stats> groups) {
        return groups.values().stream().map(Stats::sum)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    static void assertEquivalent(RunResult run, Reference reference) {
        if (!run.latest().equals(reference.latest())) {
            throw new IllegalStateException(
                "LATEST_ORDER_STATE_MISMATCH");
        }
        Set<GroupKey> allKeys = new TreeSet<>();
        allKeys.addAll(run.groups().keySet());
        allKeys.addAll(reference.groups().keySet());
        for (GroupKey key : allKeys) {
            Stats actual = run.groups().get(key);
            Stats expected = reference.groups().get(key);
            if (actual == null || expected == null
                    || actual.count() != expected.count()
                    || actual.sum().compareTo(expected.sum()) != 0) {
                throw new IllegalStateException(
                    "GROUP_MISMATCH: " + key);
            }
        }
        if (run.received() != run.applied() + run.duplicate()
                    + run.stale() + run.rejected()
                || run.received() != 20 || run.applied() != 14
                || run.duplicate() != 2 || run.stale() != 1
                || run.rejected() != 3
                || run.latest().size() != 10
                || run.groups().size() != 5
                || paidCount(run.groups()) != 8
                || amountSum(run.groups()).compareTo(
                       new BigDecimal("1055")) != 0) {
            throw new IllegalStateException(
                "GOLDEN_INVARIANTS_FAILED");
        }
    }

    static Raw raw(int number, String tenant, String orderId,
                   long revision, String segment, String status,
                   String amount, String time) {
        return new Raw(
            "events#" + number, tenant, orderId,
            revision, segment, status, amount, time
        );
    }

    public static void main(String[] args) throws Exception {
        List<Raw> source = List.of(
            raw(1, "T1", "O1", 1, "VIP", "PAID", "100",
                "2026-11-28T17:05:00Z"),
            raw(2, "T1", "O2", 1, "NEW", "PAID", "200",
                "2026-11-28T16:30:00Z"),
            raw(3, "T2", "O3", 1, "TRIAL", "PAID", "300",
                "2026-11-28T18:00:00Z"),
            raw(4, "T1", "O1", 2, "VIP", "PAID", "150",
                "2026-11-28T17:05:00Z"),
            raw(5, "T1", "O4", 1, "VIP", "PAID", "80",
                "2026-11-28T17:20:00Z"),
            raw(6, "T1", "O2", 2, "NEW", "PAID", "220",
                "2026-11-28T17:35:00Z"),
            raw(7, "T2", "O5", 1, "TRIAL", "PAID", "50",
                "2026-11-28T16:50:00Z"),
            raw(8, "T1", "O4", 2, "VIP", "CANCELLED", "80",
                "2026-11-28T17:20:00Z"),
            // Cùng Instant như O1 rev2, khác biểu diễn offset/status.
            raw(9, "T1", "O1", 2, "vip", " paid ", "150",
                "2026-11-29T00:05:00+07:00"),
            raw(10, "T1", "O2", 1, "NEW", "PAID", "200",
                "2026-11-28T16:30:00Z"),
            raw(11, "T2", "O6", 1, "TRIAL", "PAID", "120",
                "2026-11-28T18:10:00Z"),
            raw(12, "T1", "O7", 1, "VIP", "PAID", "75",
                "2026-11-28T18:30:00Z"),
            raw(13, "T2", "O5", 2, "TRIAL", "PAID", "70",
                "2026-11-28T16:50:00Z"),
            raw(14, "T1", "O8", 1, "VIP", "PAID", "-10",
                "2026-11-28T18:20:00Z"),
            raw(15, "T1", "O1", 2, "VIP", "PAID", "999",
                "2026-11-28T17:05:00Z"),
            raw(16, "T2", "O9", 1, "TRIAL", "CANCELLED", "500",
                "2026-11-28T18:25:00Z"),
            raw(17, "T1", "O10", 1, "NEW", "PAID", "30",
                "2026-11-28T16:00:00Z"),
            raw(18, "T2", "O11", 1, "TRIAL", "PAID", "90",
                "2026-11-28T18:45:00Z"),
            // Duplicate của O7 rev1, cùng Instant ở +07:00.
            raw(19, "T1", "O7", 1, "VIP", "PAID", "75",
                "2026-11-29T01:30:00+07:00"),
            raw(20, "T2", "O3", 0, "TRIAL", "PAID", "300",
                "2026-11-28T18:00:00Z")
        );

        Reference expected = fullRebuild(source);
        int[][] plans = { {4, 1}, {4, 3}, {7, 2} };
        for (int[] plan : plans) {
            RunResult run = execute(source, plan[0], plan[1]);
            assertEquivalent(run, expected);
            System.out.printf(
                "partitions=%d threads=%d received=%d applied=%d "
                + "duplicate=%d stale=%d rejected=%d entities=%d "
                + "groups=%d paid=%d sum=%s%n",
                run.partitions(), run.threads(), run.received(),
                run.applied(), run.duplicate(), run.stale(),
                run.rejected(), run.latest().size(),
                run.groups().size(), paidCount(run.groups()),
                amountSum(run.groups()).toPlainString()
            );
        }

        expected.groups().forEach((key, stats) ->
            System.out.printf(
                "%s | %s | %s | count=%d sum=%s VND%n",
                key.day(), key.tenantId(), key.segment(),
                stats.count(), stats.sum().toPlainString()
            )
        );
        System.out.println("RECONCILIATION=PASS");
    }
}
```

### 7.3. Biên dịch và kết quả dự kiến

Khi thực hành trên máy có Java 17:

```text
javac PartitionVsThreadsDemo.java
java PartitionVsThreadsDemo
```

```text
partitions=4 threads=1 received=20 applied=14 duplicate=2 stale=1 rejected=3 entities=10 groups=5 paid=8 sum=1055
partitions=4 threads=3 received=20 applied=14 duplicate=2 stale=1 rejected=3 entities=10 groups=5 paid=8 sum=1055
partitions=7 threads=2 received=20 applied=14 duplicate=2 stale=1 rejected=3 entities=10 groups=5 paid=8 sum=1055
2026-11-28 | T1 | NEW | count=1 sum=30 VND
2026-11-28 | T2 | TRIAL | count=1 sum=70 VND
2026-11-29 | T1 | NEW | count=1 sum=220 VND
2026-11-29 | T1 | VIP | count=2 sum=225 VND
2026-11-29 | T2 | TRIAL | count=3 sum=510 VND
RECONCILIATION=PASS
```

**Giải thích ba lần chạy:**

- `P=4,T=1`: bốn partition bucket tồn tại nhưng chỉ một thread thực thi các task partition tại một thời điểm. Vẫn phải có bước merge partial vì cùng `GroupKey` có thể xuất hiện ở nhiều partition order.
- `P=4,T=3`: partitioning **không đổi** so với lần đầu; ba thread cho phép nhiều task được xử lý đồng thời. Mọi thay đổi của O1 vẫn ở cùng bucket nên thứ tự bản ghi nguồn tương ứng được giữ trong bucket.
- `P=7,T=2`: snapshot được chia lại thành bảy bucket với hai thread; owner mới **có thể khác**, nhưng full rebuild tại cùng source version vẫn phải cho kết quả nghiệp vụ y hệt.

Chương trình **không in ID partition của mỗi order** vì đó là một giá trị triển khai phụ thuộc `OrderKey.hashCode()`; không nên coi nó là hợp đồng giữa các hệ thống. Mỗi task partition xử lý danh sách cục bộ, không chia sẻ map mutable; kết quả được merge trên thread điều phối sau khi `Future.get()` hoàn tất.

### 7.4. Những giới hạn chủ ý

1. **Không phải cluster hay broker thật:** `ExecutorService` trong một JVM chỉ mô phỏng scheduling. Dữ liệu `List` và partition buckets đều trong RAM.
2. **Partitioner không dành cho sản xuất:** `OrderKey.hashCode()` là lựa chọn minh họa. Hệ phân tán phải dùng hash/serialization/version và cơ chế routing được chuẩn hóa, ổn định.
3. **Đổi `P` bằng cách rebuild từ đầu:** không hề di chuyển live state hay tái cân bằng partition đang ghi; production cần reshard/migration/checkpoint/fencing.
4. **State chưa bền vững:** `HashMap` chứa latest orders, counters và kết quả cuối chỉ sống trong lần chạy. Có crash/retry cần state store, source positions, sink idempotency hoặc transaction.
5. **Không giới hạn in-flight bằng số byte:** `newFixedThreadPool` giới hạn thread nhưng không bảo đảm queue task bounded. Ví dụ chỉ submit một task cho mỗi partition trên snapshot nhỏ; production phải bound queue, batch, bytes và state.
6. **Thiếu trường hợp malformed routing key:** mọi raw mẫu đều có `tenantId` và `orderId` để xác định partition. Trước routing trong production phải kiểm tra envelope; record không có khóa phải vào audit/quarantine an toàn theo hợp đồng, không để `partitionOf` dừng cả consumer.
7. **Chưa có join dimension:** segment đã nằm sẵn trong raw để tập trung vào partition/thread. Pipeline thật phải chốt snapshot dimension và kiểm tra join cardinality; không để reference thay đổi giữa hai nhánh đối soát.
8. **Full rebuild chưa độc lập hoàn toàn về business rules:** hai nhánh cùng gọi `normalize` và `groupOf` nên có thể cùng sai khi quy tắc timezone/segment sai. Cần golden tests và truy vấn tham chiếu độc lập khi kiểm chứng hệ quan trọng.

## 8. Chọn số partition và số thread theo tài nguyên thực

Không có công thức “`partitions = CPU × 2`” đúng cho mọi pipeline. Quyết định phụ thuộc loại công việc, phân bố khóa, thứ tự theo key, tốc độ nguồn, state size, sink capacity, network shuffle và chi phí checkpoint.

### 8.1. Mô hình công suất đơn giản

Với một task xử lý tuần tự cho mỗi partition:

```text
P = số partition có thể chạy
T = tổng số worker threads/task slots khả dụng
parallelTasks <= min(P, T)

longTermThroughput <= min(
    sourceSustainableRate,
    processorSustainableRate,
    downstreamSinkEquivalentRate
)
```

Giả sử mỗi partition-task có thể xử lý **2.000 event/s** với phân bố đồng đều và không tranh chấp, nhưng sink chỉ ghi được hiệu ứng tương đương **7.000 event/s**. Với `P=4,T=2`, giới hạn xử lý ước tính theo CPU là khoảng 4.000/s. Tăng `T` lên 4 có thể đưa năng lực xử lý lên khoảng 8.000/s trong điều kiện lý tưởng, nhưng throughput end-to-end vẫn không vượt được **7.000/s** nếu sink không đổi.

Các phép nhân này **chỉ để dự toán**, không phải số đo thực tế. Một partition nóng có thể chỉ chạy được 500/s; nhiều thread có thể làm tăng tranh chấp và GC; một phép join tạo nhiều row output có thể khiến cách quy đổi events/s sai.

### 8.2. Ma trận hai trục

| Partitions `P` | Threads `T` | Task partition chạy cùng lúc tối đa | Nhận xét |
| ---: | ---: | ---: | --- |
| 2 | 1 | 1 | Dữ liệu chia đôi, thực thi tuần tự |
| 2 | 8 | 2 | Sáu thread dư không tạo thêm keyed task |
| 8 | 2 | 2 | Có nhiều partition để chia giữa các task, nhưng chỉ hai task chạy đồng thời |
| 8 | 8 | 8 | Có thể song song đến tám task nếu tài nguyên cho phép |
| 32 | 8 | 8 | Nhiều partition chờ, hữu ích khi cần rebalance hoặc giảm state mỗi shard |
| 32 | 64 | 32 | Không có quá 32 partition-task cùng chạy theo mô hình này |

**Bảng chỉ mô tả mô hình một task tuần tự trên một partition.** Một hệ có phép biến đổi stateless nội bộ, async I/O hoặc chia subtask có thể dùng nhiều thread khác. Khi đó cần bảo vệ locality và single-owner state ở ranh giới phù hợp.

### 8.3. Chọn partition không chỉ để đạt CPU utilization

Tăng `P` có thể:

- Cho scheduler nhiều đơn vị độc lập để giao cho các worker;
- Giảm lượng state bình quân trong một partition khi khóa phân bố đều;
- Cho phép chia nhiệm vụ theo nơi lưu và vị trí của dữ liệu;
- Tăng cơ hội xử lý song song khi có đủ threads/hosts;
- Tăng metadata, file handles, checkpoint overhead, network/coordination và độ phức tạp reshard;
- Không giúp nếu toàn bộ event tập trung ở **một business key** và vẫn phải giữ single-owner state.

Nên đo **số partition có tải thực**, số khóa/partition, top-key frequency, p99 task latency, state bytes và shard skew. Không chọn chỉ dựa vào `N` tổng.

### 8.4. Chọn thread không chỉ để dùng hết CPU

Tăng `T` có thể:

- Tận dụng nhiều lõi cho parsing, transform, sort và partial aggregation CPU-bound;
- Chồng lấn I/O khi nguồn/sink và runtime cho phép;
- Tăng số request đồng thời tới database hoặc service lookup;
- Tăng allocation, context switch, lock contention và GC;
- Làm queue đầu ra đầy nhanh hơn nếu sink chậm.

Nếu bottleneck là **một khóa nóng**, cần thay đổi kế hoạch phân phối **phép toán có thể merge** hoặc tối ưu state, không chỉ tăng threads. Nếu bottleneck là database, tăng threads xử lý thường không cải thiện throughput cuối.

## 9. Phân vùng và các bước Java Collections/Stream API

### 9.1. `parallelStream()` không tạo phân vùng bền vững

Ví dụ trên một `List` hữu hạn:

```java
var normalized = finiteRawEvents.parallelStream()
    .map(raw -> normalize(raw))
    .toList();
```

Đây là **song song hóa phép biến đổi** trên các phần dữ liệu do Java Stream runtime chia cho các task. Nó **không** tạo Kafka partitions, không lưu `sourceOffset`, không xác định state owner dài hạn và không tự chống trùng.

`parallelStream()` có thể phù hợp cho **stateless map/filter** nếu hàm không gây side effect shared-state, workload đủ lớn và overhead thấp hơn lợi ích. Nếu `normalize` ghi `HashMap` dùng chung hoặc cần thứ tự revision, dùng `parallelStream().forEach` tùy ý là nguy hiểm.

### 9.2. Hash/group collector có thể giữ toàn bộ cardinality trong RAM

```java
var grouped = finiteEvents.stream().collect(
    java.util.stream.Collectors.groupingBy(
        Event::group,
        java.util.stream.Collectors.counting()
    )
);
```

`groupingBy` trên một JVM là phép **gom nhóm trong bộ nhớ** theo collection và collector, không phải mặc nhiên **shuffle dữ liệu sang nhiều máy**. Nếu có một triệu group keys, `Map` có thể cần rất nhiều heap. Nếu dữ liệu vượt RAM, cần external aggregation, spill hoặc distributed keyed state phù hợp.

`Collectors.groupingByConcurrent` thay đổi cách collector xử lý concurrent aggregation khi ngữ nghĩa cho phép, nhưng **không tự bảo đảm** giao dịch theo thứ tự revision, durability, checkpoint hay khắc phục hot key. Cần xem các tính chất của reducer và concurrency semantics.

### 9.3. Partial aggregation trước shuffle

Giả sử mỗi worker có một triệu event nhưng chỉ 10 nhóm. Thay vì shuffle mọi event để aggregate:

```text
Worker A: 1.000.000 events -> 10 partial (count,sum)
Worker B: 1.000.000 events -> 10 partial (count,sum)

Shuffle 20 partial thay vì 2.000.000 event,
rồi merge theo GroupKey.
```

Điều này hiệu quả khi phép gộp **kết hợp được** và partial đại diện đúng một phạm vi nguồn. Nhưng nếu **mỗi event có group key duy nhất**, partial có thể gần như không giảm số hàng; còn tạo map làm tăng chi phí.

Với `sum/count` chính xác có thể gộp `(sum,count)`. Với average, gộp `(sum,count)` rồi chia ở cuối. Với distinct chính xác, **không cộng** `distinctCount` từ các shard: một khách có thể có mặt ở nhiều shard. Với min/max có correction rút cực trị, phải giữ state đủ để xác định cực trị mới.

### 9.4. Không dùng thread scheduling thay cho event ordering

`CompletableFuture.supplyAsync(...)` cho phép các task chạy đồng thời. Khi task có state cần thứ tự:

```java
// Ý tưởng an toàn: xử lý tuần tự trong mỗi partition-task.
for (RawChange change : partitionRecords) {
    updateLatestState(change);
}
```

Không nên đổi thành:

```java
// Nguy hiểm nếu updateLatestState sửa cùng keyed state không đồng bộ.
partitionRecords.parallelStream().forEach(
    this::updateLatestState
);
```

Ngay cả khi dùng concurrent map, việc cập nhật revision, rút đóng góp cũ và cộng nhóm mới có thể đòi hỏi **nhiều thao tác nguyên tử**. Đặt mọi thay đổi liên quan ở cùng owner hoặc sử dụng transaction/changelog bền vững với policy idempotency.

## 10. Phân vùng trong batch, streaming và hệ phân tán

### 10.1. Batch hữu hạn: phân tập đầu vào rồi hợp nhất

Một job batch có thể chia:

```text
Input snapshot S
    -> partition A: records subset A
    -> partition B: records subset B
    -> partition C: records subset C
    -> ...
    -> partial result mỗi partition
    -> deterministic merge trên cùng snapshot S
```

Điều kiện tính đúng:

1. Mọi bản ghi trong phạm vi được phân đúng **một lần** vào partition đầu vào, trừ khi phép toán cố ý nhân đóng góp.
2. Mỗi partial mang `sourceSnapshot/partitionId/runId/attemptId` và được **commit đúng một lần**.
3. Các phép tổng hợp có thể merge đúng như hợp đồng (ví dụ sum/count, không phải chọn first tùy ý).
4. Nếu cần join, phải có mọi hàng có cùng join key ở nơi có thể gặp nhau hoặc dimension được broadcast nhất quán.
5. Nếu dữ liệu phải sorted toàn cục, sort từng partition **chưa đủ**; cần range partition và merge theo comparator/độ bao phủ đúng.
6. Nếu dữ liệu lớn hơn RAM, dùng file runs, external merge hoặc state backend thay vì giữ tất cả partition trong một `List`.

Chia file theo byte chunk mà không giữ nguyên ranh giới record có thể cắt ngang UTF-8 hoặc dòng JSON. Cần parser có giao thức đọc đoạn/ranh giới và kiểm tra record count, không chỉ cắt file bằng `fileLength/P`.

### 10.2. Streaming: keyed state cần partition ownership liên tục

Trong streaming liên tục:

- Bản ghi được nhận theo log partition/offset/cursor, không có điểm cuối tự nhiên.
- Các update của cùng order cần cùng **logical owner/state**, có quy tắc revision để xử lý thứ tự lệch.
- Consumer có thể **giảm poll** khi queue đầy; broker giữ backlog trong phạm vi retention.
- Khi worker rebalance, phải khôi phục state và source progress trước khi nhận trách nhiệm khóa.
- Event time và watermark quyết định window membership/closure; không chuyển event sang cửa sổ processing time vì nó đến trễ.
- Sink có thể phát upsert/correction/retraction; cần output key/version và checkpoint tương ứng.
- Quarantine cho record lỗi và đường retry hạ tầng cần hoạt động cả khi một partition nóng hoặc chậm.

Một partition source có thể chứa event của nhiều khóa. Nếu keyed processing partition lại theo `orderKey`, **partition ID của source và partition ID của state không nhất thiết trùng nhau**. Theo dõi cả hai trong lineage.

### 10.3. Hệ phân tán: nhiều máy không chỉ là nhiều thread

Trong một cluster, dữ liệu và state có thể nằm trên nhiều host:

```mermaid
flowchart LR
    S["Source partitions"] --> W1["Worker JVM A"]
    S --> W2["Worker JVM B"]
    S --> W3["Worker JVM C"]
    W1 --> SH["Shuffle/partial merge"]
    W2 --> SH
    W3 --> SH
    SH --> O["Durable sink"]
    W1 <--> C["Checkpoint / metadata"]
    W2 <--> C
    W3 <--> C
```

Phân tán bổ sung những chi phí không có trong một `parallelStream()` cục bộ:

- Serialize/deserialize, truyền mạng, shuffle và disk spill;
- Đồng bộ partition ownership và rescaling;
- Network timeout và lỗi một phần: worker A thành công khi worker B thất bại;
- Data locality, replication và khả năng mất node;
- Distributed checkpoint và công bố kết quả nhất quán;
- Bảo mật kết nối, quota/cost và tương thích schema/partitioner version.

Một cluster có 10 máy mỗi máy 8 threads có **80 threads lý thuyết**, nhưng nếu chỉ có 4 keyed partition-tasks phải xử lý tuần tự, không thể tự chia thành 80 owner có state đúng. Ngược lại, có 100 partitions nhưng chỉ 2 task slots thì chỉ một phần nhỏ được chạy đồng thời, số còn lại phải chờ lịch chạy.

## 11. Backpressure: nhiều partition không làm nơi ghi nhanh hơn

Xét:

```text
Nguồn: 15.000 event/s
Processor (khi T=4): 12.000 event/s
Sink: ghi hiệu ứng tương đương 8.000 event/s
```

Tăng số partition từ 4 lên 16 có thể giúp cân tải processor, nhưng **sink vẫn chỉ nhận 8.000/s**. Nếu nguồn tiếp tục gửi 15.000/s và không có cơ chế điều tiết, backlog tăng khoảng:

```text
15.000 - 8.000 = 7.000 event/s
sau 60 giây ≈ 420.000 event chưa hoàn tất
```

Đây là backlog end-to-end **đã quy đổi cùng đơn vị**, không phải khẳng định tất cả 420.000 event nằm trong queue một JVM.

### 11.1. Điều tiết ở từng tầng

| Tầng | Biện pháp | Cần giữ bất biến nào? |
| --- | --- | --- |
| Source poll | Giảm `maxRecords`, prefetch, tạm dừng partition | Offset chỉ commit khi đã xử lý an toàn |
| Ingress push | Quota/flow control, durable inbox, retry contract | Không trả thành công trước khi nhận bền vững theo hợp đồng |
| Executor/threads | Bounded task queue và max in-flight | Không submit vô hạn task khi downstream chậm |
| Keyed state | State backend, TTL/version, partitioning | Không xóa state còn cần để dedup/correction |
| Shuffle/partial | Buffer/spill có giới hạn, transfer control | Không nhân bản partial hoặc bỏ task attempt |
| Sink | Batch upsert/transaction, giới hạn write concurrency | Không ghi đôi khi retry timeout sau commit |

**Tăng `P` có thể tăng số hàng đợi, số connection, số file và checkpoint metadata**, nên cần budget. Khi sink chậm, việc tăng `T` quá mức có thể làm outbound buffer đầy nhanh hơn, tăng latency và tỷ lệ lỗi.

### 11.2. Số khóa hoạt động mới là một kích thước memory khác

Mỗi keyed partition có thể giữ:

```text
latestStateBytes
dedupVersionBytes
windowStateBytes
pendingJoinBytes
retryQueueBytes
shuffleBufferBytes
```

Nếu có nhiều khóa gần như duy nhất, tổng RAM state có thể rất lớn dù số event/giây không cao. Nếu chỉ có một khóa nóng, RAM state có thể nhỏ nhưng CPU task/partition bị quá tải. **Không dùng một metric `queueDepth` để kết luận cả hai bài toán đã được giải quyết.**

### 11.3. Hot-key mitigation phải dựa trên phép toán

Với `sum/count` sau khi đã chuẩn hóa/dedup và giải quyết revision:

```text
groupKey=(day,T1,VIP)
  -> (groupKey,salt0): partial sum/count
  -> (groupKey,salt1): partial sum/count
  -> (groupKey,salt2): partial sum/count
  -> merge về groupKey một lần mỗi partial
```

Với latest order state, việc rải revision vào các salt khác nhau không an toàn nếu thiếu cơ chế tái hợp nhất state theo order, vì hai owner có thể đều nghĩ mình đang xử lý revision cuối. Chọn điểm phân tán **sau khi** đã giải quyết trách nhiệm theo order hoặc sử dụng giao thức nhất quán phù hợp.

## 12. Rebalance, checkpoint và lỗi một phần

Một ứng dụng chỉ tăng số threads trong cùng JVM nhưng giữ nguyên `P` có thể giữ routing không đổi. Một ứng dụng **tăng `P`, thay partitioner hoặc thêm worker sở hữu partition** có thể phải xử lý lại toàn bộ câu hỏi về state ownership.

### 12.1. Khi worker bị lỗi giữa chừng

Giả sử:

```text
Partition p2:
  input offsets [100,150)
  state trước: checkpoint C10

Worker A:
  đọc [100,150)
  cập nhật latest orders và tính partial P2_100_150
  ghi partial vào sink
  crash trước khi commit offset 150

Worker B:
  được giao p2, phục hồi checkpoint C10
  đọc lại [100,150)
```

Nếu sink chỉ thực hiện `UPDATE revenue= revenue + amount` cho partial mỗi lần chạy, P2 có thể được cộng **hai lần**. Một partition có owner duy nhất tại mỗi thời điểm **không tự ngăn** double count qua các attempt.

Để bảo toàn kết quả:

1. Gắn `sourcePartitionId`, khoảng `[startOffset,endOffset)`, `ruleVersion` và `partialId` **logic ổn định** cho mỗi partial.
2. Tách `attemptId` (lần chạy lại) khỏi `partialId` (đóng góp logic cần tính một lần).
3. Dùng **state checkpoint** và source progress có thể phục hồi cùng phạm vi.
4. Chỉ công bố output đã được **commit**; loại bỏ hoặc ghi đè staging của attempt thất bại.
5. Sink dùng **transactional commit** hoặc idempotent upsert/merge theo khóa và version.
6. Nếu có rescale, sử dụng **fencing token/epoch** để owner cũ không thể commit sau khi quyền sở hữu đã chuyển.

### 12.2. Bảng trạng thái và nguồn dữ liệu

| Thành phần | Cần chốt gì? | Nếu thiếu? |
| --- | --- | --- |
| Source | Topic/file snapshot, partition và offset/LSN | Không biết phạm vi đã đọc hay phải replay |
| State | Keyed state snapshot/checkpoint, revision/dedup | Không biết trạng thái nào đã được áp |
| Routing | Partitioner version, số partition, owner epoch | Hai worker có thể tranh cùng khóa |
| Partial aggregate | Logical partial ID, attempt và commit status | Retry có thể nhân đôi đóng góp |
| Sink | Output key, version, transaction hoặc idempotency | Ghi lại sau timeout có thể cộng trùng |
| Rule/reference | Schema, normalization, dimension snapshot | Rebuild có thể chọn nhóm khác |
| Audit | SourceRef, reason, quarantine status | Bản lỗi có thể bị mất dấu vết |

Một **offset** thường chỉ có nghĩa bên trong **một source partition**. Không được dùng `maxOffset=500` của p0 để kết luận p1 cũng đã xử lý đến 500. Với nhiều partition, cần **vector offset/checkpoint** xác định phạm vi đã chốt.

### 12.3. Những gì xảy ra khi thay số partition

Ví dụ `P=4` đổi thành `P=7`:

```text
Trước: owner = hash(orderKey) mod 4
Sau:   owner = hash(orderKey) mod 7
```

Nhiều khóa có thể đổi owner. Nếu chuyển khi đang có dữ liệu mới, một thay đổi revision có thể đến owner mới trước khi state từ owner cũ được khôi phục. Khi đó:

- Revision cũ có thể bị coi nhầm là event mới;
- Dedup state có thể bị thiếu, làm một delivery được áp lại;
- Cùng order có thể có hai latest-state khác nhau trong một khoảng giao thời;
- Partial của một group có thể bị ghi cả trước và sau migration.

Do đó cần **protocol reshard/rebalance**, thường gồm: chốt một mốc nguồn, snapshot state với version, ngừng/fence owner cũ, chuyển/khôi phục state, chuyển routing, phát lại phần sau mốc theo idempotency và đối soát. Cơ chế cụ thể tùy broker/streaming engine/database, không thể thay bằng một dòng `partitionCount++`.

### 12.4. Một partition không có dữ liệu chưa chắc lỗi

Trong ví dụ Java, `partitionCount` có thể lớn hơn số business keys và một số bucket rỗng. Đây là điều bình thường. **Không được báo thiếu dữ liệu chỉ vì một partition trống**; phải đối soát với quy tắc routing và snapshot nguồn.

Tương tự, trong event-time streaming, một partition không có event lâu có thể làm watermark chung bị chậm nếu engine không có cơ chế nhận biết idle. Đánh dấu idle quá sớm lại có nguy cơ chốt cửa sổ trước khi một event đến muộn hợp lệ xuất hiện. Cần hiểu **source idle**, **consumer lag**, **watermark** và **partition ownership** là những khái niệm riêng.

## 13. Đối soát: bảo đảm chia khác nhau nhưng kết quả không đổi

**Điều cần giữ bất biến không phải ID partition của mỗi bản ghi**, vì partitioner có thể thay đổi theo phiên bản thiết kế. Điều cần giữ là **trạng thái nghiệp vụ và kết quả cuối** cho cùng nguồn/cutoff/rule/reference.

### 13.1. So ở nhiều tầng

| Tầng | Bất biến |
| --- | --- |
| Nguồn | Một snapshot/offset vector được xử lý đầy đủ, có checksum/manifest |
| Định tuyến | Mọi bản ghi có routing key hợp lệ có đúng một owner logic tại mỗi mốc |
| Decision | `received = applied + duplicate + stale + rejected` theo policy mẫu |
| Keyed state | Cùng `OrderKey` có đúng latest revision và payload chuẩn hóa |
| Partial | Không mất hoặc merge hai lần cùng logical partial ID |
| Group | So hợp `GroupKey`, `count` và `sum`, không chỉ tổng toàn cục |
| Output | Cùng output version, cùng trạng thái đã commit |
| Audit | Bản lỗi và retry đều có sourceRef/reason theo chính sách |

Hai nhóm có thể lệch **+100** và **-100**, làm tổng toàn cục vẫn bằng nhau. Do đó khi đổi `P`/`T`, phải so **từng khóa nhóm** với bản tính lại từ nguồn đáng tin, không chỉ kiểm tra một con số tổng.

### 13.2. Không nhầm output do nhân đóng góp hợp lệ

Nếu pipeline có:

- **Revision:** bản mới thay bản cũ; chỉ current state đủ điều kiện đóng góp vào snapshot hiện hành.
- **Join một–nhiều:** một fact có thể tạo nhiều cặp nếu hợp đồng cho phép; count output khác count input.
- **Sliding window chồng lấn:** một event có thể thuộc hai hay nhiều cửa sổ, nên `sum(window.count)` bằng **số membership hợp lệ**.
- **Retract/correction:** một logical event có thể sinh một cặp delta `-old/+new`, không tương đương hai giao dịch mới.

Vì thế, đặt công thức kiểm chứng theo **metric và pipeline stage**. Không dùng `sum(group.count)=received` cho mọi trường hợp, cũng không coi mọi số lượng output cao hơn input là duplicate.

### 13.3. Đối soát theo cùng cutoff

```text
sourceSnapshot / sourcePartitionOffsetVector
partitionerVersion / stateCheckpointId
schemaVersion / ruleVersion / joinReferenceVersion
businessZone / windowConfig
outputVersion / commitStatus
```

Nếu baseline đã xử lý tới `p0=100,p1=200` còn candidate tới `p0=100,p1=190`, chưa thể kết luận sự khác biệt là lỗi partitioning. Hãy đưa hai nhánh về **cùng nguồn và mốc cam kết**, hoặc đánh dấu `NOT_COMPARABLE` thay vì `MISMATCH`.

## 14. Quan sát hệ phân tán đúng hai trục

Không nên chỉ đo `threads=16` hoặc `partitions=32` rồi suy ra hệ đang hoạt động hiệu quả. Một bảng giám sát hữu ích:

| Metric | Đo điều gì? | Câu hỏi giải thích |
| --- | --- | --- |
| `configured_partitions` | Số shard logic được cấu hình | Có đủ đơn vị công việc độc lập không? |
| `active_partitions` | Partition có event/state cần xử lý | Có nhiều partition rỗng hoặc thiếu owner không? |
| `assigned_partitions_per_worker` | Phân bố ownership | Có worker nhận quá nhiều partition không? |
| `runnable_tasks / active_threads` | Mức sử dụng tài nguyên thực thi | Threads rảnh hay chờ CPU/sink? |
| `processor_records_per_second` | Throughput theo worker/partition | Partition nào chạy chậm nhất? |
| `source_lag_per_partition` | Backlog theo partition | Một khóa nóng có làm một partition tụt lại không? |
| `top_key_frequency_share` | Tỷ lệ event tập trung vào hot key | Hash theo số khóa có che skew theo số event không? |
| `state_keys / state_bytes_per_partition` | Kích thước keyed state | OOM có xảy ra ở một shard không? |
| `shuffle_records / shuffle_bytes` | Chi phí chuyển dữ liệu | Repartition có đắt hơn lợi ích song song? |
| `partial_aggregation_ratio` | Tỷ lệ giảm dữ liệu trước merge | Có giảm được số row shuffle không? |
| `sink_latency_p95/p99` | Độ trễ ghi cuối | Có phải sink mới là bottleneck? |
| `inflight_records/bytes` | Task/queue đang chờ | Executor queue có tăng vô hạn không? |
| `checkpoint_duration/failures` | Khả năng lưu state bền vững | Tăng partition có làm checkpoint chậm? |
| `rebalance_time / state_migration_bytes` | Chi phí thay owner | Rescale có gây dừng dài hoặc duplication không? |
| `watermark_lag / late_event_count` | Tiến độ event time | Partition chậm có ảnh hưởng cửa sổ không? |
| `reconciliation_mismatch_groups` | Các group không khớp | Có mất/thừa đóng góp sau thay đổi cấu hình? |

### 14.1. Một cách chẩn đoán nhanh

| Hiện tượng | Nên kiểm tra trước |
| --- | --- |
| Threads nhàn nhưng throughput thấp | Có đủ partition-task? Có chờ sink, lock hay I/O không? |
| Tăng threads nhưng không nhanh hơn | `P` thấp, CPU/sink bão hòa, contention/GC |
| Tăng partitions nhưng không nhanh hơn | `T`/task slots không đổi, hot key, shuffle/sink bottleneck |
| Một partition lag còn các partition khác rảnh | Hot key, payload lớn, poison event, state restore |
| Count/sum thay đổi khi chỉ tăng threads | Race, shared mutable state, reducer phụ thuộc thứ tự |
| Count/sum thay đổi khi đổi `P` | Sai routing, thiếu merge partial, migration/replay sai |
| Một nhóm bị nhân đôi sau rebalance | Hai owner/attempt cùng commit hoặc source progress lệch |
| Window đóng chậm sau scale | Watermark/idle partition/late policy và state backlog |

## 15. Các sai lầm thường gặp

| Sai lầm | Vì sao sai | Hướng khắc phục |
| --- | --- | --- |
| “Tăng threads là đã phân vùng dữ liệu” | Threads không quyết định routing/state owner | Xác định partition/key/owner riêng |
| “Tăng partitions là tăng số CPU” | Partition không tạo thêm tài nguyên thực thi | Đo task slots, worker/host và CPU |
| “32 threads chắc xử lý nhanh 32 lần” | Bottleneck, contention, scheduling, sink | Benchmark throughput và latency end-to-end |
| “4 partitions nghĩa là tối đa 4 threads toàn pipeline” | Stateless stages có thể song song theo cách khác | Phân tích riêng từng operator |
| “Hash đều số khóa là cân bằng tải” | Một hot key có thể chiếm phần lớn event | Đo per-key frequency và partition lag |
| Hash theo `eventId` rồi xử lý latest `orderId` | Các revision cùng order có thể ở khác shard | Repartition theo order key |
| Dùng `GroupKey` làm owner latest order | Đơn đổi ngày/segment có thể chuyển owner | Giữ entity state trước, phát delta sang group |
| Sort từng partition rồi coi toàn bộ đã sorted | Chưa có thứ tự giữa partitions | Range partition và merge theo comparator |
| Local dedup ở từng worker rồi cộng mọi partial | Duplicate xuyên partition có thể còn | Dedup theo logical key với state nhất quán |
| Tăng `P` trong lúc live mà không migrate state | Ownership đổi, mất/nhân state | Reshard checkpoint, restore, fencing |
| `parallelStream().forEach` sửa `HashMap` chung | Race và mất cập nhật | Immutable partial, collector hoặc keyed owner |
| Chỉ dùng `ConcurrentHashMap` cho revision | Multi-key transaction/order chưa bảo đảm | Chọn state owner và giao thức atomic |
| Cộng distinct count từ các shard | Một khách có thể có ở nhiều shard | Merge set/sketch đúng hợp đồng |
| Để executor queue vô hạn | RAM tăng khi nguồn nhanh hơn sink | Bounded in-flight, backpressure |
| Commit offset ngay sau poll | Crash trước sink có thể mất hiệu ứng | Chốt source–state–sink an toàn |
| Retry partial không có ID | Một batch được merge hai lần | Partial ID/version và attempt commit |
| Chỉ so tổng tiền sau repartition | Nhóm sai có thể triệt tiêu nhau | So union keys, count/sum và entity state |

## 16. Bài tập vận dụng

**Bài 1 — Hai trục.** Một hệ có 2 Kafka partitions nhưng một JVM với 8 threads. Nếu mỗi partition được xử lý tuần tự bởi đúng một task, tối đa có bao nhiêu partition-task cùng chạy? Điều gì thay đổi nếu tăng threads lên 16 nhưng giữ 2 partitions?

**Bài 2 — Thêm partition.** Giữ 2 threads, tăng dữ liệu từ 2 lên 8 partitions. Trong mô hình một task trên mỗi partition, số partition-task cùng chạy tối đa thay đổi không? Những lợi ích khác của 8 partitions có thể là gì?

**Bài 3 — Khóa định tuyến.** Một nguồn có `(T1,O5,rev1)` và `(T1,O5,rev2)` nhưng `eventId` khác nhau. Nên partition theo `eventId` hay `orderId` khi chọn latest order state? Vì sao bước tổng hợp theo `(day,tenant,segment)` cần merge/repartition khác?

**Bài 4 — Revision và nhóm.** O2 từ `PAID 200` ngày 28 được sửa thành `PAID 220` ngày 29. Hãy mô tả thay đổi ở group ngày 28/ngày 29 nếu dùng incremental retraction; vì sao chỉ cộng thêm 20 vào một nhóm là sai?

**Bài 5 — Hash skew.** Hệ có 1.000 order keys và 8 partitions, nhưng một key chiếm 70% sự kiện. Tại sao số khóa mỗi partition tương đối đều vẫn có thể gây lag một partition? Có thể salt một chuỗi revision của cùng order mà không cần state coordination không?

**Bài 6 — Join.** Hai nguồn fact/dimension ở những partition khác nhau. Fact có 100 row cho customer C1, dimension có 3 row C1. Nếu inner join theo C1, có bao nhiêu cặp? Vì sao tăng threads không tự làm fanout về 100 cặp?

**Bài 7 — Java demo.** Trong 20 lượt nhận, có bao nhiêu applied change, duplicate, stale và rejected? Sau chọn revision cuối, bao nhiêu order còn PAID và tổng doanh thu là bao nhiêu? Vì sao cả `(P=4,T=1)` và `(P=7,T=2)` phải khớp?

**Bài 8 — Kiểm tra partial merge.** Partition A có `count=2,sum=300` cho nhóm G, partition B có `count=3,sum=275`. Nhóm G cuối là gì? Nếu partial B bị cộng lại sau một timeout, lỗi nào xuất hiện và cần khóa/idempotency gì?

**Bài 9 — Backpressure.** Nguồn 15.000 event/s, sink chỉ hoàn tất tương đương 8.000/s. Sau một phút, backlog tăng bao nhiêu nếu không điều tiết? Tăng threads từ 4 lên 16 có giải quyết được phần thiếu 7.000/s nếu sink không thay đổi không?

**Bài 10 — Reshard.** Hệ đang lưu latest-order state theo `hash(orderKey) mod 4`, muốn đổi sang 7 partitions. Hãy liệt kê các bước state snapshot, chốt offset, chuyển ownership, fencing và replay để tránh mất/nhân bản.

**Bài 11 — Event time/window.** Một event 10:07 được xử lý lúc 10:20 do partition lag, window `W=10 phút/S=5 phút`. Event thuộc những cửa sổ nào theo event time? Tăng threads có cho phép tự chuyển nó sang cửa sổ 10:20 hay không?

**Bài 12 — Batch vs streaming.** Trong batch, chương trình chạy lại với `P=7` từ cùng snapshot nguồn. Tại sao điều đó **không tương đương** một streaming job tăng partitions trực tiếp khi state còn live? Điều gì cần kiểm tra trước khi công bố kết quả?

**Bài 13 — Đối soát.** Candidate sau tăng partitions có tổng tiền toàn cục 1.055 VND, giống baseline, nhưng nhóm T1/VIP tăng thừa 100 còn T2/TRIAL thiếu 100. Phép kiểm tra nào phát hiện, và cần ghi metadata gì để so sánh công bằng?

**Gợi ý tự đối chiếu:** Bài 1 tối đa **2 task**, tăng threads không tăng số keyed task có thể chạy. Bài 2 tối đa vẫn **2** nhưng nhiều partition giúp scheduling/cân state khi có thêm tài nguyên. Bài 3 route theo `(tenantId,orderId)` cho latest state, sau đó merge theo `GroupKey`. Bài 4 rút `(count=1,sum=200)` khỏi ngày 28 và thêm `(1,220)` vào ngày 29. Bài 5 hot key vẫn tập trung vào một owner; không salt revision tùy tiện. Bài 6 `100×3=300` cặp; vấn đề là cardinality join. Bài 7 `20=14+2+1+3`, **8 PAID, tổng 1.055 VND**. Bài 8 `count=5,sum=575`; partial phải có logical ID và commit status. Bài 9 backlog **420.000 event**, tăng thread không nâng sink capacity. Bài 10 cần state/checkpoint version, source offset vector, owner epoch/fencing và replay idempotent. Bài 11 event nằm trong `[10:00,10:10)` và `[10:05,10:15)` theo event time; processing time không đổi định nghĩa. Bài 12 rebuild từ snapshot mới chỉ thay cách tính hữu hạn; streaming phải quản lý migration state đang sống. Bài 13 so **hợp mọi GroupKey, count/sum**, latest state và cùng cutoff/rule/reference/output version.

### Ghi nhớ

- **Partition là phân chia dữ liệu và quyền sở hữu state; thread là tài nguyên thực thi.** Hai trục liên quan nhưng không thay thế nhau. Một thread có thể xử lý nhiều partition, một cluster có thể có nhiều threads nhưng rất ít keyed tasks độc lập.
- **Chọn partition key theo phép toán:** event key cho dedup, order key cho revision, join key cho join và group/window key cho aggregate. Một pipeline có thể cần nhiều lần repartition/partial merge.
- **Tăng số thread chỉ giúp khi có công việc độc lập và tài nguyên còn dư**; tăng số partition chỉ giúp khi partitioning thực sự tạo thêm khả năng song song hoặc cân state. Hot keys, shuffle và sink có thể vẫn là nút nghẽn.
- **Khi đổi partitioner hoặc partition count của live state**, cần checkpoint, chuyển ownership, fencing, replay/idempotency và kiểm chứng. Không dùng một phép `hash(key) mod P` mới để thay chủ giữa chừng mà bỏ qua trạng thái cũ.
- Trong **batch, streaming và phân tán**, tối ưu `P/T` phải giữ cùng logical latest state và kết quả `count/sum` theo **mọi khóa nhóm** trên cùng source snapshot/cutoff, kể cả correction, late events và retry sau lỗi.
