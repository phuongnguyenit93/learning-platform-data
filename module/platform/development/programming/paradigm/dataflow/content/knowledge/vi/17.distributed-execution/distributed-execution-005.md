# Giữ dữ liệu gần nơi xử lý và giảm truyền tải

## Mục tiêu bài học

Trong **Dataflow Programming**, một pipeline phân tán chia công việc thành các node chạy trên nhiều process hoặc máy. Dữ liệu thường phải đi qua network giữa các node. Nếu mỗi bước đều kéo toàn bộ dữ liệu về một nơi để xử lý, chi phí truyền tải, serialization và chờ network có thể lớn hơn chính chi phí tính toán.

**Data locality (tính cục bộ dữ liệu)** là nguyên tắc đặt computation gần nơi dữ liệu đang nằm, hoặc đưa dữ liệu tới worker phù hợp khi việc di chuyển dữ liệu có lợi hơn. Mục tiêu là giảm lượng byte phải truyền, số lần shuffle, độ trễ và áp lực lên network, đồng thời vẫn phân phối tải đủ cân bằng.

Sau bài học, người học có thể:

- Giải thích vì sao truyền dữ liệu thường đắt hơn xử lý tại chỗ.
- Phân biệt process-local, node-local, rack-local và remote access.
- Chọn partition key và chiến lược phân vùng phù hợp.
- Nhận diện shuffle và thiết kế co-partitioning cho join.
- Đẩy filter, projection và aggregation về gần source.
- Dùng local combine, map-side join và broadcast join đúng trường hợp.
- Phát hiện data skew và xử lý hot key.
- Đánh giá trade-off giữa locality, cân bằng tải, replication và scheduler delay.
- Đo shuffle bytes, network wait và hiệu quả xử lý cục bộ.

## 1. Vì sao cần giữ dữ liệu gần nơi xử lý?

Giả sử pipeline phân tích giao dịch có các bước:

~~~mermaid
flowchart LR
    S["Source partitions"] --> F["Filter"]
    F --> G["Group / aggregate"]
    G --> J["Join customer"]
    J --> R["Report"]
~~~

Nếu source nằm trên nhiều worker nhưng mọi record đều được gửi về một coordinator để lọc, nhóm và join, coordinator trở thành nút nghẽn. Network phải chuyển cả những record sẽ bị loại bỏ hoặc những cột không được dùng.

Một thiết kế locality-aware thực hiện filter và aggregate tại worker sở hữu partition, rồi chỉ gửi partial result cần thiết:

~~~mermaid
flowchart TD
    subgraph W1["Worker 1"]
      A1["Local data"] --> F1["Filter + local aggregate"]
    end
    subgraph W2["Worker 2"]
      A2["Local data"] --> F2["Filter + local aggregate"]
    end
    subgraph W3["Worker 3"]
      A3["Local data"] --> F3["Filter + local aggregate"]
    end
    F1 --> M["Merge partial results"]
    F2 --> M
    F3 --> M
    M --> O["Final result"]
~~~

### Chi phí của một lần di chuyển dữ liệu

Truyền dữ liệu qua network thường bao gồm:

- Serialize object hoặc encode thành wire format.
- Copy dữ liệu vào buffer của transport.
- Chờ network và xử lý congestion/retry.
- Deserialize ở worker nhận.
- Giữ buffer in-flight và có thể spill ra disk khi thiếu memory.
- Đồng bộ hoặc chờ các partition khác tới cùng một stage.

Chi phí thực tế phụ thuộc kích thước payload, số hop, băng thông, latency, serialization format, compression, network contention và mức độ song song.

Một mô hình chi phí đơn giản:

\[
T_{total} = T_{compute} + T_{serialize} + T_{network}
          + T_{queue} + T_{deserialize}
\]

Không phải lúc nào network cũng là thành phần lớn nhất. Nếu phép tính rất nặng, gửi dữ liệu tới worker CPU mạnh có thể hợp lý. Nếu payload nhỏ nhưng phép tính cần nhiều CPU/GPU, compute locality có thể quan trọng hơn data locality.

### Ví dụ ước lượng

Giả sử 8 worker, mỗi worker đọc 1.000.000 event, mỗi event có payload trung bình 100 byte:

~~~text
Tổng dữ liệu nguồn:
8 × 1.000.000 × 100 byte = 800 MB
~~~

Nếu gửi toàn bộ event tới một coordinator để tính tổng theo 1.000 product key, network phải chuyển xấp xỉ 800 MB payload (chưa tính protocol overhead). Nếu mỗi worker tổng hợp cục bộ và chỉ gửi tối đa 1.000 partial records, mỗi partial record 32 byte:

~~~text
Dữ liệu partial:
8 × 1.000 × 32 byte = 256.000 byte ≈ 250 KiB
~~~

Đây là ví dụ thuận lợi khi số group key nhỏ hơn nhiều so với số event. Nếu mỗi event có một key duy nhất, local aggregation có thể không giảm được nhiều dữ liệu.

## 2. Các mức độ locality

Locality có thể được phân thành nhiều mức. Tên gọi cụ thể phụ thuộc cluster và runtime, nhưng thứ tự chi phí thường như sau:

| Mức | Nơi dữ liệu và task | Đặc điểm |
|---|---|---|
| **Process-local** | Cùng process | Có thể truy cập bộ nhớ trực tiếp, không qua network |
| **Node-local** | Cùng máy, khác process | Có thể dùng shared memory hoặc loopback; vẫn có IPC/copy |
| **Rack-local** | Khác máy nhưng cùng rack/network segment | Có network hop, thường độ trễ và băng thông tốt hơn liên-rack |
| **Remote** | Khác rack, zone hoặc region | Có thể có latency, chi phí truyền và giới hạn network cao hơn |

Không nên giả định node-local luôn miễn phí. Hai process cùng máy vẫn có thể copy payload, cạnh tranh memory bandwidth và chịu chi phí serialization.

### Data locality và compute locality

- **Data locality:** đặt task gần partition, file block hoặc state mà task cần đọc.
- **Compute locality:** đặt task trên worker có CPU, GPU, memory hoặc accelerator phù hợp.
- **Network locality:** đặt các task giao tiếp nhiều gần nhau để giảm số hop và cross-rack traffic.

Scheduler cần cân bằng cả ba. Worker gần dữ liệu nhưng thiếu RAM hoặc đang quá tải có thể chậm hơn worker khác có tài nguyên tốt hơn.

### Locality không có nghĩa là mọi task phải chạy tại nơi lưu dữ liệu

Một số phép tính có thể di chuyển rất rẻ, trong khi dữ liệu rất lớn. Ví dụ, thay vì chuyển 50 GB dữ liệu về coordinator để chạy một filter nhỏ, có thể gửi executable/config nhỏ tới worker và chỉ trả kết quả đã lọc.

Ngược lại, nếu một model nặng hàng chục GB nhưng dữ liệu chỉ vài KB, có thể hợp lý khi chuyển dữ liệu tới node đã có model được cache.

## 3. Partitioning: đặt dữ liệu vào đúng nơi

**Partitioning** chia một relation hoặc stream thành nhiều phần để xử lý song song. Partition key quyết định các record được đưa vào partition nào.

### Hash partitioning

~~~text
partition = hash(key) mod partitionCount
~~~

Các record cùng key thường được gửi tới cùng partition. Cách này phù hợp với:

- Group-by theo key.
- Stateful processing theo user/account/order.
- Equality join nếu hai phía dùng cùng quy tắc partition.

Hash partitioning phân phối tốt khi hash đủ đều và key có tần suất tương đối cân bằng. Nó không tự xử lý hot key: hàng triệu record cùng một customer vẫn vào cùng một partition.

### Range partitioning

~~~text
partition 0: key < 1000
partition 1: 1000 <= key < 2000
partition 2: key >= 2000
~~~

Range partitioning hữu ích khi cần sort, range scan hoặc xử lý dữ liệu theo dải. Nếu ranh giới không cân bằng theo phân phối thực tế, một partition có thể nhận phần lớn dữ liệu.

### Round-robin partitioning

Record được phân phối lần lượt tới các partition:

~~~text
r1 -> P0
r2 -> P1
r3 -> P2
r4 -> P0
~~~

Cách này có thể cân bằng số record khi các record có chi phí xử lý tương tự. Nó không giữ các record cùng key ở cùng partition, vì vậy không phù hợp trực tiếp với stateful aggregation hoặc equality join theo key nếu không có bước repartition sau đó.

### So sánh chiến lược

| Chiến lược | Giữ cùng key | Phân phối tải | Trường hợp phù hợp |
|---|---|---|---|
| Hash | Có | Tốt nếu key và hash cân bằng | Group-by, state, equality join |
| Range | Theo dải key | Phụ thuộc ranh giới và phân phối | Sort, range query, ordered processing |
| Round-robin | Không | Cân bằng số record tương đối | Workload stateless, record cost đồng đều |
| Broadcast | Mọi worker có bản sao | Không phân vùng dữ liệu nhỏ | Join với dimension nhỏ |

### Partition key phải phản ánh phép tính

Nếu cần tổng hợp theo customerId, partition theo customerId giúp mọi event của một customer được xử lý tại cùng logical partition. Nếu partition theo eventId, event của cùng customer bị phân tán và cần một shuffle bổ sung để gom lại.

Chọn key quá thô có thể tạo skew; chọn key quá chi tiết có thể tăng số partition, state và metadata. Một key tốt vừa phản ánh đơn vị state/join, vừa có phân phối đủ cân bằng hoặc có chiến lược riêng cho key nóng.

### Hash partitioning phải ổn định

Các worker và phiên bản runtime cần thống nhất thuật toán hash, cách normalize key, encoding và partition count. Nếu hai phía join dùng quy tắc khác nhau, cùng một key có thể được đưa vào partition khác nhau và join local sẽ bỏ sót match.

Trong hệ phân tán đa ngôn ngữ, không nên mặc định dùng hash mặc định của từng runtime. Hãy định nghĩa stable partitioner và version hóa nếu cần thay đổi.

## 4. Co-partitioning để tránh shuffle khi join

Giả sử có hai stream:

- Orders được partition theo customerId.
- Customers cũng được partition theo customerId.

Nếu cả hai dùng cùng partitioner và partition count, các record có cùng customerId nằm tại cùng logical partition. Join có thể thực hiện tại chỗ:

~~~mermaid
flowchart LR
    O0["Orders P0"] --> J0["Local join P0"]
    C0["Customers P0"] --> J0
    O1["Orders P1"] --> J1["Local join P1"]
    C1["Customers P1"] --> J1
    O2["Orders P2"] --> J2["Local join P2"]
    C2["Customers P2"] --> J2
~~~

Đây là **co-partitioning**. Nó giảm shuffle vì mỗi worker chỉ join dữ liệu thuộc partition của mình.

Điều kiện để local join đúng:

- Join predicate dùng đúng partition key hoặc có ánh xạ tương đương.
- Hai phía dùng cùng partitioner và partition mapping.
- Partition count và partition assignment tương thích.
- Các record được xử lý theo semantics nhất quán, đặc biệt với stream join có state/time bound.
- Khi rebalance, state và hai phía được chuyển tới assignment mới nhất quán.

Nếu Orders partition theo customerId nhưng Customers partition theo customerId với một hash function khác, dữ liệu cùng key có thể ở hai worker khác nhau. Runtime phải repartition/shuffle ít nhất một phía.

### Khi partition count thay đổi

Thay đổi số partition có thể làm key được ánh xạ sang worker khác. Cần chuyển state, cập nhật routing metadata và phối hợp hai phía của join. Không nên chỉ đổi partition count ở một input rồi tiếp tục local join.

Một số hệ thống dùng virtual partitions hoặc consistent hashing để giảm phạm vi di chuyển khi số worker thay đổi. Dù vậy, state migration và checkpoint vẫn cần được xử lý.

## 5. Đưa computation tới dữ liệu: pushdown và local combine

Giảm truyền tải hiệu quả nhất thường là **không gửi dữ liệu không cần thiết**.

### Predicate pushdown

Đẩy điều kiện lọc về source hoặc storage engine:

~~~sql
SELECT customer_id, amount
FROM orders
WHERE status = 'PAID'
  AND event_date >= DATE '2026-12-01';
~~~

Nếu storage hỗ trợ partition pruning và filter pushdown, worker chỉ đọc các partition/ngày và record phù hợp.

### Projection pushdown

Chỉ đọc cột cần thiết. Nếu query chỉ cần customerId và amount, không cần truyền description, address, notes hoặc payload lớn.

~~~sql
SELECT customer_id, amount
FROM orders;
~~~

Với columnar storage, projection pushdown có thể tránh đọc cả column không dùng. Với row-oriented storage, nó vẫn có thể giảm payload được serialize và gửi downstream.

### Local aggregation / combiner

Thay vì gửi từng record qua network, mỗi worker gộp các record cùng key trước:

~~~text
Worker 1:
  (A, 10), (A, 20), (B, 5)
  -> (A, sum=30, count=2), (B, sum=5, count=1)

Worker 2:
  (A, 7), (B, 8), (B, 2)
  -> (A, sum=7, count=1), (B, sum=10, count=2)

Network chỉ chuyển partial aggregates.
Reducer cuối merge partial state theo key.
~~~

Local combine phù hợp với aggregate có thể merge state, ví dụ sum, count, average qua cặp sum/count, min/max khi chỉ insert, hoặc các sketch có phép merge phù hợp.

Với delete/retraction, partial aggregate phải mang signed changes và giữ đủ state để rút đóng góp. Không thể dùng combiner chỉ có sum nếu cần xóa một giá trị mà không có old value.

### Đẩy phép tính nào về source?

| Phép tính | Có thể pushdown? | Điều kiện |
|---|---|---|
| Filter | Thường có | Source hiểu predicate và semantics null/collation tương ứng |
| Projection | Thường có | Chỉ cần các cột được chọn |
| Count/sum | Có thể | Aggregate và kiểu số có semantics tương thích |
| Partial group-by | Có thể | Có thể merge partial state |
| Sort | Có thể một phần | Cần merge sorted runs hoặc global ordering |
| Limit | Có điều kiện | Không làm thay đổi semantics toàn cục |
| User-defined function | Tùy | Runtime/source hỗ trợ cùng logic và version |

Pushdown cần bảo toàn semantics. Ví dụ limit 100 trên từng partition không tương đương limit 100 toàn cục nếu không có bước merge/order phù hợp.

## 6. Join strategies và chi phí di chuyển

Không phải join nào cũng nên repartition cả hai phía. Lựa chọn phụ thuộc kích thước, key distribution, index và tần suất cập nhật.

| Chiến lược | Cách làm | Khi phù hợp | Chi phí chính |
|---|---|---|---|
| Co-partitioned join | Join local trên partition tương ứng | Hai phía đã cùng partition key | Cần duy trì partition alignment |
| Shuffle hash join | Shuffle hai phía theo join key rồi hash join | Cả hai phía lớn và chưa co-partition | Network shuffle của cả hai phía |
| Broadcast join | Gửi bản sao phía nhỏ tới mọi worker giữ phía lớn | Một phía nhỏ vừa memory | Nhân bản dữ liệu nhỏ tới nhiều worker |
| Map-side join | Mỗi worker dùng local index/cache của một phía | Dimension đã replicate/cache | Chi phí đồng bộ và freshness của cache |
| Sort-merge join | Sắp xếp theo key rồi merge | Dữ liệu đã sorted hoặc cần range order | Sort, spill và shuffle nếu chưa partition |

### Broadcast join

Nếu bảng Customers chỉ có 20 MB còn Orders có 200 GB chia trên 20 worker, broadcast Customers có thể rẻ hơn shuffle toàn bộ Orders và Customers:

~~~mermaid
flowchart TD
    C["Small Customers table"] --> B["Broadcast"]
    B --> W1["Worker 1 + Orders P1"]
    B --> W2["Worker 2 + Orders P2"]
    B --> W3["Worker 3 + Orders P3"]
~~~

Chi phí truyền broadcast xấp xỉ kích thước bảng nhỏ nhân số worker nhận, chưa tính replication, retry và protocol overhead. Phải chắc chắn bảng nhỏ vừa memory trên mỗi worker và không thay đổi nhanh tới mức cache stale.

### Map-side join

Nếu dimension table đã được lưu cục bộ trên mỗi worker hoặc có local index, worker có thể join partition lớn với bản sao dimension tại chỗ. Điều này giảm shuffle trong mỗi job, nhưng cần cơ chế cập nhật, version và invalidation cho dimension cache.

### Khi nào shuffle là cần thiết?

Nếu dữ liệu chưa được phân vùng theo join key và cả hai phía đều lớn, shuffle có thể là cách cần thiết để đưa các key khớp về cùng worker. Mục tiêu không phải loại bỏ mọi shuffle, mà là giảm shuffle thừa, giảm số byte và tránh lặp lại cùng một lần repartition ở nhiều stage.

## 7. Data skew và hot keys

Hash partitioning không đảm bảo workload cân bằng nếu phân phối key lệch. Ví dụ:

~~~text
customer-A: 40% tổng event
customer-B:  0,1%
customer-C:  0,1%
...
~~~

Nếu customer-A được hash vào P3, P3 có thể xử lý nhiều hơn các partition khác rất nhiều. Các worker còn lại hoàn tất sớm nhưng toàn stage vẫn phải đợi P3.

### Dấu hiệu skew

- Một số task có input bytes hoặc record count lớn vượt trội.
- Một worker có CPU/network utilization cao trong khi worker khác rảnh.
- Một partition có queue depth hoặc processing time cao kéo dài.
- Shuffle read/write phân bố rất không đều.
- Stage completion bị quyết định bởi một vài task chậm nhất.

### Xử lý hot key bằng salting

Với aggregate có thể kết hợp, có thể chia key nóng thành nhiều subkey:

~~~text
original key = customer-A

salted keys:
  customer-A#0
  customer-A#1
  customer-A#2
  customer-A#3
~~~

Giai đoạn 1 aggregate theo salted key. Giai đoạn 2 bỏ salt và merge partial aggregate về customer-A.

~~~mermaid
flowchart LR
    E["Hot key events"] --> S["Add salt"]
    S --> P["Parallel partial aggregates"]
    P --> R["Remove salt / final merge"]
    R --> O["Result by original key"]
~~~

Salting làm tăng số nhóm trung gian và cần thêm một bước merge. Nó phù hợp với sum/count và aggregate có merge function. Với phép tính phụ thuộc thứ tự hoặc state machine theo key, chia một key ra nhiều worker có thể phá semantics.

### Các cách khác

- **Skew-aware partitioner:** dùng thống kê để phân phối key nóng riêng.
- **Two-stage aggregation:** local combine trước shuffle, rồi final combine.
- **Adaptive repartition:** chia lại partition khi phát hiện skew.
- **Range boundary sampling:** chọn ranh giới theo phân phối thực tế.
- **Dedicated hot-key path:** xử lý key nóng bằng pipeline riêng.

Không dùng salting cho mọi key. Chỉ áp dụng cho key nóng đã đo được; nếu không, hệ thống tăng số partition và chi phí merge không cần thiết.

## 8. Locality-aware scheduling

Khi dữ liệu đã được partition, scheduler cần chọn worker chạy task. Một task có thể có preference:

- Worker đang giữ partition hoặc cached state.
- Node cùng máy với block dữ liệu.
- Node trong cùng rack.
- Worker bất kỳ còn đủ tài nguyên.

Scheduler có thể chờ ngắn để worker gần dữ liệu trở nên rảnh, hoặc chạy ngay ở worker khác để tránh idle time.

### Locality wait và trade-off

~~~mermaid
flowchart TD
    T["Task ready"] --> L{"Local worker available?"}
    L -->|"Có"| R["Run locally"]
    L -->|"Không"| W["Wait within locality budget"]
    W --> A{"Budget expired?"}
    A -->|"Chưa"| L
    A -->|"Rồi"| N["Run on another worker"]
~~~

Chờ locality quá lâu làm giảm utilization và tăng latency. Chạy ngay remote có thể tăng network traffic. Scheduler cần budget dựa trên kích thước dữ liệu, network topology, thời gian chờ dự kiến và mức độ quá tải.

### Một cost model cho placement

\[
Cost(w) =
ComputeCost(w) + DataTransferCost(w)
 + QueueWait(w) + StateMoveCost(w)
\]

Trong đó:

- ComputeCost phản ánh CPU/GPU và memory capacity.
- DataTransferCost phản ánh số byte cần đọc qua network và network path.
- QueueWait phản ánh thời gian chờ worker.
- StateMoveCost phản ánh chi phí chuyển state hoặc cache nếu task không chạy tại nơi state đang nằm.

Placement tốt nhất không nhất thiết là worker gần dữ liệu nhất; nó là lựa chọn có tổng chi phí và rủi ro phù hợp nhất với SLA.

### Locality và fairness

Nếu luôn ưu tiên task có local data, task không có locality tốt có thể bị starvation. Scheduler cần cân bằng locality với fairness, priority, deadline và tenant isolation.

## 9. Giảm số byte trước khi truyền

Ngoài việc giữ task gần dữ liệu, có thể giảm kích thước dữ liệu phải đi qua network.

### Projection và columnar encoding

Chỉ truyền field cần cho downstream. Với dữ liệu dạng bảng, columnar format giúp đọc đúng các cột được yêu cầu và có thể nén hiệu quả theo từng cột.

### Compression

Compression giảm số byte truyền nhưng tiêu tốn CPU để nén/giải nén. Có thể dùng compression khi network là bottleneck và CPU còn dư; nếu CPU đã bão hòa, nén mạnh có thể làm throughput thấp hơn.

### Batching

Gộp nhiều record vào một request để giảm per-message overhead, syscall và protocol framing. Batch quá lớn làm tăng memory, latency và chi phí retry; nên giới hạn cả count và byte.

### Binary serialization

Wire format gọn và schema rõ có thể giảm kích thước và chi phí encode/decode so với gửi object graph hoặc JSON lớn. Cần version schema, compatibility và validation dữ liệu.

### Caching và replication

Cache dimension hoặc reference data tại worker giúp tránh remote lookup lặp lại. Đổi lại cần:

- TTL hoặc invalidation policy.
- Version/epoch để phát hiện dữ liệu stale.
- Giới hạn memory và eviction.
- Cơ chế warm-up khi worker restart.
- Xác định consistency yêu cầu của query.

Replication giảm remote read nhưng tăng storage, write amplification và chi phí đồng bộ. Dữ liệu thay đổi thường xuyên có thể không phù hợp để replicate rộng.

## 10. Data locality cho stateful dataflow

Với stateful operator, state thường được partition theo key. Khi event tới, runtime định tuyến event tới worker đang sở hữu state của key đó.

~~~mermaid
flowchart LR
    E["Event key=customer-A"] --> P["Partitioner"]
    P --> W["Worker owns partition"]
    W --> S["Local keyed state"]
    S --> O["Updated output"]
~~~

Điều này tránh đọc/ghi state từ remote store cho mỗi event. Nhưng state locality cần phối hợp với:

- Ownership của partition và key.
- Checkpoint/changelog.
- Rebalance khi thêm/bớt worker.
- State migration và restore.
- Backpressure khi worker nhận quá nhiều key hoặc state lớn.

### Rebalance và state migration

Khi worker bị lỗi hoặc cluster mở rộng:

1. Scheduler phát hiện partition cần chuyển owner.
2. Runtime xác định checkpoint hoặc changelog gần nhất.
3. State được restore ở worker mới.
4. Routing metadata được cập nhật theo epoch/version.
5. Event mới được gửi tới owner mới sau khi state sẵn sàng.

Trong giai đoạn chuyển tiếp, cần tránh hai worker cùng ghi state của một partition mà không có fencing/version. Nếu không, output có thể bị duplicate hoặc mất update.

### Locality không được phá consistency

Một worker cache state cũ có thể nhanh nhưng sai. Với dữ liệu có yêu cầu nhất quán, cần version, lease, epoch hoặc transactional ownership. Chỉ tối ưu network sau khi semantics đọc/ghi đã rõ.

## 11. Quan sát và đo hiệu quả locality

Không nên đánh giá locality chỉ bằng tỷ lệ task chạy cùng node. Cần đo cả byte, thời gian và phân phối tải.

| Metric | Ý nghĩa |
|---|---|
| local_read_bytes | Byte đọc từ local storage/cache |
| remote_read_bytes | Byte đọc qua network |
| shuffle_write_bytes | Byte stage gửi sang partition khác |
| shuffle_read_bytes | Byte stage nhận từ shuffle |
| network_wait_seconds | Thời gian chờ network |
| serialization_seconds | Thời gian encode/decode |
| locality_level | Process/node/rack/remote placement |
| task_input_records | Số record mỗi task nhận |
| task_duration_seconds | Thời gian chạy mỗi task |
| partition_skew_ratio | Mức lệch input giữa partition |
| cache_hit_ratio | Tỷ lệ truy cập cache thành công |
| state_restore_bytes | Dung lượng state phải chuyển khi rebalance |

Một số phép so sánh hữu ích:

~~~text
remote_read_ratio =
  remote_read_bytes / (local_read_bytes + remote_read_bytes)

shuffle_amplification =
  shuffle_write_bytes / source_input_bytes
~~~

Đây là metric chẩn đoán, không phải mục tiêu luôn phải bằng 0. Một phép repartition có chủ đích có thể tăng shuffle bytes nhưng giảm skew và giảm tổng thời gian xử lý.

### Cách điều tra một stage chậm

1. So sánh input bytes và record count giữa các task.
2. Kiểm tra shuffle read/write và network wait.
3. Kiểm tra serialization/compression time.
4. Xem worker nào bị queue wait hoặc thiếu CPU/memory.
5. Xác định key nóng hoặc partition không cân bằng.
6. Kiểm tra data locality của source, state và cache.
7. Thử pushdown, local combine, co-partitioning hoặc broadcast khi phù hợp.
8. So sánh end-to-end latency và tài nguyên sau thay đổi.

## 12. Java 17: local combine trước khi merge

Ví dụ sau mô phỏng ba worker đọc các shard giao dịch. Mỗi worker tính partial count và sum theo product tại chỗ, sau đó chỉ merge partial records vào kết quả cuối.

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

record Sale(String productId, long amount) {}

record Partial(long count, long sum) {
    Partial plus(Partial other) {
        return new Partial(
            Math.addExact(count, other.count),
            Math.addExact(sum, other.sum)
        );
    }
}

public class LocalCombineDemo {
    private static Map<String, Partial> aggregateLocally(List<Sale> shard) {
        Map<String, Partial> local = new HashMap<>();

        for (Sale sale : shard) {
            Partial contribution = new Partial(1, sale.amount());
            local.merge(sale.productId(), contribution, Partial::plus);
        }
        return local;
    }

    public static void main(String[] args) {
        Map<Integer, List<Sale>> workerShards = Map.of(
            0, List.of(
                new Sale("P1", 10),
                new Sale("P1", 20),
                new Sale("P2", 5)
            ),
            1, List.of(
                new Sale("P1", 7),
                new Sale("P2", 8),
                new Sale("P2", 2)
            ),
            2, List.of(
                new Sale("P1", 3),
                new Sale("P3", 9)
            )
        );

        Map<String, Partial> finalResult = new HashMap<>();

        for (Map.Entry<Integer, List<Sale>> shard : workerShards.entrySet()) {
            Map<String, Partial> local = aggregateLocally(shard.getValue());

            // Trong hệ phân tán, chỉ các partial records này được gửi đi.
            System.out.println(
                "Worker " + shard.getKey() + " sends " + local
            );

            local.forEach((productId, partial) ->
                finalResult.merge(productId, partial, Partial::plus)
            );
        }

        System.out.println("Final result: " + finalResult);
    }
}
~~~

Kết quả cuối:

~~~text
P1: count=4, sum=40
P2: count=3, sum=15
P3: count=1, sum=9
~~~

Ví dụ dùng sum/count nên partial state có thể merge bằng phép cộng. Trong triển khai thực tế, mỗi worker sẽ gửi các partial records qua network tới reducer sở hữu product key tương ứng. Nếu số product key gần bằng số record, local combine sẽ ít giảm byte hơn; khi đó cần đánh giá thêm filter, projection, compression hoặc partition strategy.

### Giới hạn của ví dụ

- Dữ liệu shard được mô phỏng trong cùng process; code không mở socket hay RPC.
- Không có retry, checkpoint hoặc duplicate handling.
- Map iteration order không được bảo đảm, nhưng phép merge sum/count có tính kết hợp và giao hoán trong miền không overflow.
- Với số nguyên có giới hạn, Math.addExact báo overflow; ứng dụng cần định nghĩa kiểu số và lỗi phù hợp.
- Nếu có delete/update, partial aggregate phải truyền signed delta và old value.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Kéo toàn bộ dữ liệu về coordinator | Network bottleneck và coordinator quá tải | Pushdown, local processing và local combine |
| Partition theo key không liên quan phép tính | Phải shuffle lại trước group/join | Chọn partition key theo state và join predicate |
| Hai phía join dùng partitioner khác nhau | Match nằm ở worker khác nhau | Co-partitioning hoặc repartition có chủ đích |
| Broadcast bảng quá lớn | Mỗi worker thiếu memory | Đo kích thước sau serialize và giới hạn broadcast |
| Hash partition nhưng bỏ qua hot key | Một worker thành straggler | Skew-aware partitioning hoặc two-stage aggregation |
| Salting mọi key | Tăng state và merge overhead | Chỉ salt key nóng đã đo được |
| Chờ local worker quá lâu | Task idle và latency tăng | Locality wait budget và fallback |
| Chạy task remote mà không tính state move | Tăng network và restore cost | Cost model gồm data và state locality |
| Cache không có version/invalidation | Kết quả stale | Version, TTL và consistency contract |
| Rebalance không fencing owner cũ | Hai worker ghi cùng state | Epoch/lease và ownership transition |
| Nén quá mạnh khi CPU bão hòa | CPU thành bottleneck mới | Đo CPU/network và chọn codec/level |
| Đánh giá chỉ bằng tỷ lệ task local | Không phản ánh byte và thời gian thực | Đo local/remote bytes, shuffle, wait và skew |

## 14. Bài tập vận dụng

### Bài 1 — Tính lượng truyền tải

Có 12 worker, mỗi worker đọc 500.000 event, mỗi event 120 byte. Nếu gửi toàn bộ event tới một reducer, ước lượng payload cần truyền. Nếu mỗi worker local-combine thành 2.000 partial records, mỗi partial 40 byte, tổng payload partial là bao nhiêu? Tính tỷ lệ giảm.

**Gợi ý:** dữ liệu thô là 720 MB; partial là 12 × 2.000 × 40 = 960.000 byte, khoảng 0,96 MB. Tỷ lệ giảm xấp xỉ 99,87%, chưa tính protocol overhead.

### Bài 2 — Chọn partition key

Pipeline tính tổng doanh thu theo customerId rồi join với Customers theo customerId. Đề xuất partition key và giải thích vì sao round-robin không giữ được local state/join. Nêu điều kiện để hai input co-partition.

### Bài 3 — Broadcast hay shuffle join?

Orders có 500 GB, Customers có 15 MB, cluster có 30 worker. So sánh broadcast Customers với shuffle cả hai phía. Những yếu tố nào có thể làm broadcast không còn phù hợp?

### Bài 4 — Hot key

Một customer chiếm 35% event. Hash partitioning làm một worker chậm hơn nhiều. Đề xuất two-stage aggregation với salting và nêu loại aggregate nào có thể merge an toàn.

### Bài 5 — Locality-aware scheduling

Task cần đọc 8 GB dữ liệu local nhưng worker sở hữu partition đang bận thêm 12 giây. Worker remote rảnh ngay và network có thể truyền dữ liệu trong 4 giây. Chọn placement nào nếu compute time tương đương? Phân tích thêm trường hợp worker local chỉ cần 2 giây nữa là rảnh.

### Bài 6 — Stateful rebalance

Một partition chứa state của nhiều customer được chuyển sang worker mới. Hãy mô tả cách checkpoint, restore, fencing owner cũ và cập nhật routing để không mất hoặc nhân đôi update.

### Bài 7 — Đọc metric

Một stage có shuffle write lớn, network wait cao và một partition nhận gấp 10 lần median input. Hãy đưa ra thứ tự điều tra và tối thiểu hai cách giảm chi phí mà vẫn giữ đúng semantics.

### Checklist trước khi tối ưu data locality

- Task đọc dữ liệu ở process, node, rack hay remote?
- Có thể push filter, projection hoặc partial aggregate về source không?
- Partition key có khớp với group-by, state key và join predicate không?
- Các input join có cùng partitioner và partition assignment không?
- Broadcast side có đủ nhỏ để replicate an toàn không?
- Có hot key hoặc range skew làm một worker thành straggler không?
- Locality wait có làm task chờ quá lâu không?
- Placement có xét CPU, memory, queue wait và state movement không?
- Compression/batching có giảm network mà không làm CPU hoặc latency xấu đi không?
- Cache/replica có version và consistency policy rõ ràng không?
- Rebalance có checkpoint, fencing và routing epoch không?
- Metrics có đo bytes, shuffle, wait, skew và end-to-end latency không?

Giữ dữ liệu gần nơi xử lý bắt đầu bằng việc đặt partition theo đúng đơn vị tính toán, sau đó đẩy filter, projection và aggregate về worker sở hữu dữ liệu. Co-partitioning và local join tránh shuffle khi các input đã căn chỉnh; broadcast phù hợp khi một phía nhỏ; salting và adaptive partitioning xử lý key nóng. Scheduler cần cân bằng locality với tài nguyên, fairness và thời gian chờ. Đo byte truyền, shuffle, queue wait và độ lệch partition để xác định tối ưu nào thực sự cải thiện toàn pipeline.
