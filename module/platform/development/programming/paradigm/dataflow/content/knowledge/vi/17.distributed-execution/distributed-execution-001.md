# Ánh xạ đồ thị logic lên các tiến trình và máy thực thi

> **Ý chính:** Đồ thị logic mô tả dữ liệu đi qua những phép xử lý nào và phụ thuộc giữa chúng. Khi chạy phân tán, runtime phải biến đồ thị đó thành đồ thị thực thi vật lý: chia operator thành các task/subtask, quyết định cách dữ liệu đi qua từng cạnh, gán task vào process và máy, cấp tài nguyên, rồi phối hợp truyền dữ liệu và phục hồi khi lỗi. Một đồ thị logic giống nhau có thể tạo ra nhiều kế hoạch vật lý khác nhau tùy workload, parallelism, locality, trạng thái và giới hạn hạ tầng.

Bài học thuộc chương **Thực thi phân tán** của module **DATAFLOW_PROGRAMMING**. Nội dung liên hệ ánh xạ đồ thị với pipeline, lập lịch, ghép luồng, backpressure, xử lý phân tán và cách hiện thực bằng Java CompletableFuture hoặc Reactive Streams. Trọng tâm là hiểu ranh giới giữa mô hình logic và cách triển khai, biết chọn chiến lược phân vùng/trao đổi dữ liệu, và đánh giá tác động của việc đặt task lên các process và máy khác nhau.

## 1. Từ đồ thị logic đến đồ thị thực thi

Một dataflow graph thường có hai thành phần:

- **Vertex/operator:** phép xử lý như đọc nguồn, lọc, biến đổi, join, aggregate hoặc ghi sink.
- **Edge:** quan hệ phụ thuộc và đường truyền dữ liệu giữa các operator.

Đồ thị logic tập trung vào ý nghĩa xử lý. Ví dụ pipeline tính số đơn hàng theo cửa hàng:

~~~mermaid
flowchart LR
    S["Order source"] --> V["Validate"]
    V --> F["Filter valid orders"]
    F --> E["Enrich store data"]
    E --> G["Group by store"]
    G --> K["Write summary"]
~~~

Đồ thị này chưa nói rõ có bao nhiêu worker, task nào chạy trên máy nào, dữ liệu được gửi qua mạng ra sao hoặc state được lưu ở đâu.

Khi triển khai, runtime tạo **đồ thị thực thi vật lý**. Một operator có thể được nhân thành nhiều subtask chạy song song; edge logic có thể trở thành một hoặc nhiều channel truyền dữ liệu; scheduler gán các task vào process và máy có tài nguyên phù hợp.

~~~mermaid
flowchart TB
    subgraph M1["Máy A"]
      A1["Process 1<br/>Source subtask"]
      A2["Process 1<br/>Validate subtask"]
    end
    subgraph M2["Máy B"]
      B1["Process 2<br/>Filter subtask 0"]
      B2["Process 2<br/>Filter subtask 1"]
    end
    subgraph M3["Máy C"]
      C1["Process 3<br/>Aggregate subtask 0"]
      C2["Process 3<br/>Aggregate subtask 1"]
    end
    A1 --> A2
    A2 --> B1
    A2 --> B2
    B1 --> C1
    B2 --> C2
~~~

Sơ đồ vật lý chỉ là một cách đặt task minh họa. Runtime có thể đặt nhiều subtask trên cùng process, tách chúng ra nhiều process hoặc phân bố trên nhiều máy.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt logical graph và physical execution graph.
2. Giải thích operator, task, subtask, process, worker và machine.
3. Chọn parallelism và chiến lược trao đổi dữ liệu trên edge.
4. Phân vùng theo key, round-robin, range hoặc broadcast đúng với ngữ nghĩa.
5. Đánh giá locality, network cost, resource placement và data skew.
6. Hiểu state ownership, rescaling, checkpoint và phục hồi trong hệ thống phân tán.

## 2. Các lớp khái niệm khi triển khai

Tên gọi thay đổi giữa các framework, nhưng có thể hình dung theo các lớp sau:

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Logical operator** | Một bước xử lý theo ý nghĩa nghiệp vụ | Filter orders |
| **Logical edge** | Quan hệ dữ liệu giữa hai operator | Filter gửi kết quả sang Enrich |
| **Physical task/subtask** | Một bản thực thi cụ thể của operator | Enrich subtask 0 |
| **Execution slot/resource** | Phần tài nguyên được cấp cho task | CPU quota, memory, slot |
| **Process/worker** | Không gian chạy một hoặc nhiều task | JVM worker process |
| **Machine/node** | Máy vật lý hoặc máy ảo/container host | Worker node A |
| **Cluster/runtime** | Thành phần lập lịch, điều phối và giám sát | Job manager + workers |

Một operator có thể được thực thi bởi nhiều subtask. Ví dụ operator Filter có parallelism 4 tạo bốn subtask. Mỗi subtask xử lý một phần input stream.

Process là ranh giới thực thi và lỗi ở mức hệ điều hành/container. Một process có thể chứa nhiều task nếu framework hỗ trợ chia sẻ runtime. Một machine có thể chạy nhiều process; nhiều machine hợp thành cluster.

Không nên đồng nhất số operator, số task, số process và số máy. Chúng là các cấp độ khác nhau.

## 3. Parallelism: chia công việc thành nhiều subtask

Có ba dạng song song thường gặp:

- **Data parallelism:** nhiều subtask thực hiện cùng phép xử lý trên các partition dữ liệu khác nhau.
- **Pipeline parallelism:** các stage khác nhau chạy đồng thời; dữ liệu của stage trước có thể đi sang stage sau khi sẵn sàng.
- **Task parallelism:** các nhánh độc lập của graph chạy đồng thời.

~~~mermaid
flowchart LR
    I["Input"] --> A0["Filter 0"]
    I --> A1["Filter 1"]
    I --> A2["Filter 2"]
    A0 --> B0["Aggregate 0"]
    A1 --> B0
    A2 --> B0
~~~

Trong ví dụ, ba Filter subtask xử lý các phần dữ liệu khác nhau. Aggregate nhận kết quả từ cả ba nhánh.

Nếu nguồn có tốc độ \(\lambda\) record/s và chia đều cho \(p\) subtask, tải trung bình mỗi subtask gần:

\[
\lambda_{\text{subtask}} \approx \frac{\lambda}{p}.
\]

Đây chỉ là ước lượng khi partition phân bố đều và chi phí xử lý mỗi record tương đương. Nếu một key nóng hoặc một partition chứa record đắt hơn, tải thực tế có thể lệch nhiều.

### 3.1. Parallelism không tự động làm hệ thống nhanh hơn

Tăng parallelism có thể tăng khả năng xử lý, nhưng cũng làm tăng:

- Số task, thread và scheduler overhead.
- Kết nối mạng và số channel.
- Chi phí shuffle, serialization và coordination.
- Bộ nhớ dành cho buffer và state.
- Áp lực lên database hoặc API dùng chung.

Nếu bottleneck nằm ở database chỉ cho phép 200 query/s, tăng 8 worker thành 64 worker có thể chỉ làm connection pool và database quá tải.

Hãy đo từng stage và xác định giới hạn tài nguyên trước khi tăng parallelism.

## 4. Edge trong graph vật lý: dữ liệu đi theo cách nào?

Edge logic không nhất thiết tương ứng với một kết nối vật lý đơn lẻ. Runtime cần chọn cách trao đổi dữ liệu giữa producer subtasks và consumer subtasks.

Các pattern phổ biến:

| Pattern | Cách truyền | Dùng khi |
| --- | --- | --- |
| **Forward / point-to-point** | Subtask upstream gửi tới subtask downstream tương ứng | Giữ partition mapping, không cần repartition |
| **Round-robin / rebalance** | Phân phối lần lượt record sang các consumer | Cân bằng tải khi không cần giữ key |
| **Rescale** | Một subtask upstream gửi tới một nhóm consumer downstream | Điều chỉnh mức song song theo topology |
| **Keyed shuffle** | Hash hoặc partition theo key để cùng key đến cùng owner | Aggregate, join hoặc state theo key |
| **Broadcast** | Mỗi consumer nhận bản sao dữ liệu | Bảng tham chiếu nhỏ hoặc control event |
| **Gather / global** | Nhiều producer gửi về một consumer hoặc một nhóm nhỏ | Global ordering, final aggregation |
| **All-to-all shuffle** | Mỗi producer có thể gửi dữ liệu tới nhiều consumer | Sort, join, repartition phức tạp |

### 4.1. Forward

Forward giữ ánh xạ một-một giữa các subtask. Nó thường giảm chi phí repartition, nhưng không có nghĩa dữ liệu chắc chắn ở cùng thread hoặc cùng process; điều đó tùy runtime và kế hoạch placement.

### 4.2. Rebalance

Rebalance phân phối record lần lượt hoặc theo cơ chế cân bằng giữa các consumer. Cách này hữu ích khi record độc lập và không cần giữ cùng key ở cùng subtask.

Nếu downstream cần cập nhật state theo customerId, round-robin có thể đưa hai record cùng customer tới hai worker khác nhau và làm state bị phân tán sai ngữ nghĩa.

### 4.3. Keyed shuffle

Keyed shuffle xác định owner của record từ khóa:

\[
partition = hash(key) \bmod P
\]

Trong đó \(P\) là số partition/subtask đích. Mọi record có cùng key phải được đưa đến cùng partition theo cùng quy tắc mapping.

~~~mermaid
flowchart LR
    A["Orders"] --> H["Partition by customerId"]
    H --> P0["Partition 0"]
    H --> P1["Partition 1"]
    H --> P2["Partition 2"]
    P0 --> W0["Worker 0"]
    P1 --> W1["Worker 1"]
    P2 --> W2["Worker 2"]
~~~

Keyed shuffle hỗ trợ stateful operator, nhưng tạo network traffic nếu producer và owner nằm ở máy khác nhau. Một key có lượng dữ liệu quá lớn cũng có thể trở thành hot key.

### 4.4. Broadcast và gather

Broadcast gửi một bản sao của record tới mọi consumer. Nó phù hợp với cấu hình hoặc bảng tham chiếu nhỏ. Nếu broadcast một luồng lớn, network traffic tăng theo số consumer.

Gather gom dữ liệu về một điểm. Nó hữu ích cho kết quả cuối hoặc thao tác cần một nơi tổng hợp, nhưng có thể tạo bottleneck vì một subtask phải nhận toàn bộ tải.

## 5. Ví dụ ánh xạ một pipeline lên ba máy

Giả sử hệ thống nhận 12.000 order/s, cần validate, enrich theo storeId rồi tổng hợp doanh thu theo cửa hàng.

Đồ thị logic:

~~~mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> E["Enrich"]
    E --> A["Aggregate by storeId"]
    A --> K["Sink"]
~~~

Một kế hoạch vật lý giả định:

| Operator | Parallelism | Placement | Exchange |
| --- | ---: | --- | --- |
| Source | 2 | Máy A, process P1 | Forward |
| Validate | 4 | Máy A và B | Rebalance |
| Enrich | 4 | Máy B và C | Keyed lookup/cache |
| Aggregate | 4 | Máy A, B, C | Keyed shuffle theo storeId |
| Sink | 2 | Máy C | Gather theo sink partition |

Bảng chỉ là ví dụ thiết kế. Trong thực tế, Enrich có thể dùng broadcast reference data nếu bảng store nhỏ; nếu gọi service ngoài thì cần giới hạn concurrency và cache. Sink có thể chia partition thay vì gather toàn bộ về một task.

~~~mermaid
flowchart TB
    subgraph A["Máy A"]
      S0["Source 0"]
      V0["Validate 0"]
      G0["Aggregate 0"]
    end
    subgraph B["Máy B"]
      S1["Source 1"]
      V1["Validate 1"]
      V2["Validate 2"]
      E0["Enrich 0"]
      G1["Aggregate 1"]
    end
    subgraph C["Máy C"]
      V3["Validate 3"]
      E1["Enrich 1"]
      E2["Enrich 2"]
      E3["Enrich 3"]
      G2["Aggregate 2"]
      G3["Aggregate 3"]
      K["Sink partitions"]
    end
    S0 --> V0
    S1 --> V1
    S1 --> V2
    V0 --> E0
    V1 --> E1
    V2 --> E2
    V3 --> E3
    E0 --> G0
    E1 --> G1
    E2 --> G2
    E3 --> G3
    G0 --> K
    G1 --> K
    G2 --> K
    G3 --> K
~~~

Sơ đồ cho thấy logical operator được nhân thành nhiều subtask và được đặt ở nhiều machine. Edge có thể là local channel nếu hai đầu cùng process, IPC nếu khác process cùng host, hoặc network channel nếu khác host.

## 6. Placement: chọn process và machine cho task

Scheduler cần quyết định task chạy ở đâu. Mục tiêu không chỉ là tìm máy còn CPU, mà còn phải cân bằng nhiều yếu tố:

- CPU, memory, disk và network capacity.
- Data locality: dữ liệu hoặc state đã nằm ở đâu.
- Network bandwidth và latency giữa các máy.
- GPU hoặc phần cứng chuyên dụng nếu operator cần.
- Affinity: task nên đặt gần một task/dataset khác.
- Anti-affinity: các replica quan trọng nên nằm ở failure domain khác nhau.
- Giới hạn bảo mật, tenant hoặc vùng triển khai.
- Tài nguyên dự phòng cho checkpoint, recovery và burst.

Một scheduler có thể ưu tiên đặt operator liên tiếp cùng process để giảm network hop. Nhưng nếu ghép tất cả vào một process, một lỗi process có thể làm nhiều stage dừng cùng lúc và resource contention tăng.

### 6.1. Locality và chi phí di chuyển dữ liệu

Giả sử operator A tạo 100 MB/s và operator B tiêu thụ luồng đó:

- Cùng process: có thể truyền qua queue nội bộ, tránh network serialization.
- Khác process cùng máy: cần IPC hoặc transport nội bộ, vẫn có chi phí copy/serialization.
- Khác máy: cần serialize, gửi qua network và deserialize.

Locality tốt giảm network traffic và latency. Tuy nhiên, placement chỉ vì locality có thể làm một máy quá tải hoặc đặt nhiều replica vào cùng failure domain. Cần cân bằng locality với capacity và resilience.

### 6.2. Affinity và anti-affinity

- **Affinity** giúp task có giao tiếp nhiều được đặt gần nhau.
- **Anti-affinity** giúp các replica quan trọng tách khỏi cùng host/rack/zone để giảm nguy cơ cùng lỗi.

Ví dụ hai replica của một stateful service không nên cùng phụ thuộc vào một máy duy nhất nếu yêu cầu availability cần chịu được lỗi máy.

## 7. Network exchange, serialization và backpressure

Khi edge đi qua network, record cần được mã hóa thành bytes, truyền qua transport rồi giải mã ở consumer. Chi phí bao gồm:

- Serialization/deserialization.
- Network latency và bandwidth.
- Buffering và batching.
- Copy bộ nhớ, compression và encryption.
- Retry khi kết nối lỗi.
- Queue chờ khi downstream chậm.

Nếu record nhỏ và số lượng lớn, overhead theo từng message có thể đáng kể. Batch nhiều record trong một network frame giúp giảm chi phí cố định, nhưng batch quá lớn có thể làm tăng latency và memory.

### 7.1. Backpressure qua ranh giới máy

Nếu consumer xử lý chậm hơn producer, queue giữa hai task sẽ tăng. Một runtime có thể truyền demand ngược, tạm dừng đọc hoặc giới hạn số buffer đang mở.

~~~mermaid
flowchart LR
    P["Producer task"] --> Q["Bounded network queue"]
    Q --> C["Consumer task"]
    C -. "demand / credits" .-> Q
    Q -. "giảm tốc hoặc dừng gửi" .-> P
~~~

Nếu nguồn không thể pause, hệ thống cần chọn chính sách overflow như durable queue, reject, drop theo nghiệp vụ hoặc spill-to-disk. Buffer vô hạn chỉ chuyển vấn đề sang memory exhaustion.

## 8. Phân vùng dữ liệu và cân bằng tải

Partitioning quyết định record nào được xử lý bởi subtask nào. Chọn partition key cần cân nhắc:

- Key có phân phối đều không?
- Có giữ thứ tự theo key không?
- Có key nào tạo lượng dữ liệu vượt trội không?
- Có cần join nhiều stream theo cùng key không?
- Khi tăng parallelism, mapping key sang worker thay đổi ra sao?

### 8.1. Hash partitioning

Hash partitioning phân phối key dựa trên hàm hash. Cách này đơn giản và hỗ trợ đồng vị trí các record cùng key. Tuy nhiên, thay đổi số partition thường khiến nhiều key đổi owner.

### 8.2. Range partitioning

Range partitioning chia miền key thành các khoảng. Nó hữu ích khi truy vấn theo range hoặc cần sắp xếp, nhưng phân phối lệch có thể làm một khoảng nhận nhiều dữ liệu hơn.

### 8.3. Hot key và skew

Nếu 40% order thuộc một cửa hàng lớn, partition của cửa hàng đó có thể trở thành bottleneck trong khi các partition khác còn rảnh.

Một số cách xử lý:

- Tách key nóng thành các shard phụ rồi merge kết quả.
- Dùng local pre-aggregation trước keyed shuffle.
- Chọn partition key kết hợp nếu nghiệp vụ cho phép.
- Giới hạn tải theo tenant/key.
- Tăng parallelism chỉ khi có thể chia nhỏ state và semantics.

Tách key nóng có thể làm mất tính chất “cùng key ở một owner”, vì vậy cần bước merge cuối và phải xác định cách bảo toàn đúng kết quả.

## 9. Mapping stateful operator và quyền sở hữu state

Với operator có state, mapping không chỉ là nơi chạy code. Nó còn xác định subtask nào sở hữu state của key hoặc partition.

Ví dụ aggregate doanh thu theo storeId cần giữ tổng cho từng cửa hàng. Nếu mọi event của một store được gửi tới cùng keyed partition, state có thể được quản lý tại subtask đó.

Khi parallelism thay đổi, key có thể chuyển sang subtask khác. Runtime cần chuyển state hoặc khôi phục state từ checkpoint theo mapping mới.

Một số framework chia state thành key-group hoặc partition nhỏ hơn số worker để hỗ trợ rescaling. Key-group là đơn vị state có thể được phân phối lại khi số subtask thay đổi.

### 9.1. Vì sao không thể chỉ đổi số worker?

Giả sử có 128 key-group và hiện tại 4 subtask, mỗi subtask sở hữu 32 key-group. Khi scale lên 8 subtask, runtime có thể phân phối lại các key-group theo mapping mới.

Nếu chỉ tăng worker mà không di chuyển state, worker mới có thể không có dữ liệu lịch sử cho key được chuyển đến. Kết quả aggregate sẽ bắt đầu từ state rỗng và sai.

Vì vậy rescaling stateful graph cần phối hợp:

1. Tạm dừng hoặc tạo điểm nhất quán.
2. Lưu state cùng vị trí nguồn.
3. Tính mapping key-group mới.
4. Phân phối state tới subtask mới.
5. Tiếp tục đọc từ offset/sequence phù hợp.
6. Kiểm tra không mất hoặc xử lý trùng dữ liệu ngoài chính sách.

## 10. Checkpoint và phục hồi khi task hoặc machine lỗi

Một graph phân tán phải dự kiến task, process hoặc machine có thể dừng đột ngột.

Checkpoint nhất quán thường lưu:
- State của operator/subtask.
- Offset hoặc sequence của source.
- Metadata cần thiết để khôi phục window, timer và channel.
- Thông tin transaction hoặc commit của sink nếu runtime hỗ trợ.

Khi lỗi xảy ra, runtime khởi tạo lại task ở process/machine còn tài nguyên, nạp checkpoint và tiếp tục đọc dữ liệu từ vị trí phù hợp.

~~~mermaid
flowchart TD
    R["Running graph"] --> C["Create consistent checkpoint"]
    C --> S["Persist state + source offsets"]
    S --> F{"Task or machine fails?"}
    F -->|No| R
    F -->|Yes| P["Schedule replacement tasks"]
    P --> L["Load checkpoint"]
    L --> O["Restore source positions"]
    O --> R
~~~

Checkpoint không tự bảo đảm mọi side effect bên ngoài chỉ xảy ra một lần. Sink cần transaction, idempotency hoặc cơ chế commit phối hợp với runtime. Nếu một task gọi HTTP rồi crash trước khi ghi nhận kết quả, retry có thể gọi lại HTTP.

### 10.1. Failure domain

Không chỉ đếm số máy. Cần xem các máy có dùng chung:

- Rack hoặc switch.
- Availability zone.
- Storage backend.
- Power supply.
- Control plane hoặc network path.

Anti-affinity và replication chỉ hữu ích nếu replica thật sự tách khỏi failure domain có thể lỗi cùng lúc.

## 11. Lập lịch task và vòng đời deployment

Một runtime phân tán thường thực hiện các bước:

1. Nhận logical graph và cấu hình parallelism.
2. Tối ưu graph và tạo physical execution graph.
3. Chọn exchange strategy cho mỗi edge.
4. Chia operator thành task/subtask.
5. Tính resource requirement cho task.
6. Chọn process/machine theo capacity, locality và constraint.
7. Khởi tạo task, kết nối channel và nạp state cần thiết.
8. Bắt đầu source, điều phối backpressure và giám sát tiến độ.
9. Khi scale hoặc lỗi, lập lịch lại và phục hồi state.

Các runtime có thể triển khai các bước này khác nhau: có nơi dùng job manager và worker, có nơi dùng actor, container scheduler hoặc task executor. Điều quan trọng là tách quyết định logical plan khỏi placement/execution plan.

### 11.1. Static và dynamic placement

- **Static placement:** vị trí hoặc parallelism được cấu hình trước. Dễ dự đoán, nhưng ít thích ứng khi tải thay đổi.
- **Dynamic scheduling:** runtime có thể cấp lại task, scale hoặc di chuyển workload theo tài nguyên và tải. Linh hoạt hơn, nhưng cần kiểm soát state migration, warm-up và network churn.

Không phải mọi framework đều hỗ trợ di chuyển task đang chạy. Một số chỉ có thể restart job với parallelism mới.

## 12. Ví dụ cấu hình physical plan

Đoạn dưới đây là pseudo-configuration để mô tả ý định triển khai, không phải file cấu hình của một framework cụ thể:

~~~yaml
job: order-revenue
operators:
  source:
    parallelism: 2
    state: stateless
  validate:
    parallelism: 4
    state: stateless
  enrich:
    parallelism: 4
    state: reference-cache
  aggregate:
    parallelism: 8
    partition_by: storeId
    state: keyed
  sink:
    parallelism: 2
    delivery: idempotent-upsert

edges:
  source-validate:
    exchange: forward
  validate-enrich:
    exchange: rebalance
  enrich-aggregate:
    exchange: keyed-shuffle
    key: storeId
  aggregate-sink:
    exchange: partitioned-output

placement:
  aggregate:
    spread_across_hosts: true
  sink:
    network_zone: internal
~~~

Cấu hình nêu parallelism, state type, exchange và placement constraint. Runtime vẫn cần kiểm tra resource thực tế, giới hạn máy, số slot và tính khả thi của topology.

Không nên sao chép cấu hình pseudo này vào production. Cú pháp, semantics và tùy chọn chính xác phụ thuộc engine đang sử dụng.

## 13. Java: phân vùng key một cách tường minh

Một ví dụ nhỏ cho thấy cách tính partition đích từ key:

~~~java
public final class KeyPartitioner {
    private KeyPartitioner() {}

    public static int partition(String key, int partitionCount) {
        if (key == null || partitionCount <= 0) {
            throw new IllegalArgumentException();
        }

        return Math.floorMod(key.hashCode(), partitionCount);
    }

    public static void main(String[] args) {
        int count = 4;
        System.out.println(partition("store-17", count));
    }
}
~~~

Hàm này minh họa hash partitioning trong một chương trình Java. Trong hệ thống phân tán thực tế:

- Tất cả producer và consumer phải dùng cùng quy tắc hash/partition mapping.
- Không được thay đổi partition count tùy tiện nếu state gắn với partition.
- Cần có chiến lược migration/rescaling khi mapping đổi.
- Với nhiều ngôn ngữ, không mặc định hash của từng runtime giống nhau.
- Nếu cần mapping ổn định khi tăng node, cân nhắc consistent hashing hoặc key-group mapping do runtime quản lý.

Java hash của String có quy tắc xác định, nhưng việc dùng trực tiếp modulo partition count vẫn khiến nhiều key đổi partition khi count thay đổi.

## 14. CompletableFuture và ranh giới thực thi phân tán

CompletableFuture hỗ trợ ghép các bước bất đồng bộ trong một JVM. Nó không tự biến một Executor cục bộ thành distributed scheduler.

Ví dụ:

~~~java
CompletableFuture<Result> result =
    CompletableFuture.supplyAsync(
        () -> localTransform(input),
        localExecutor
    );
~~~

Đoạn này chỉ chạy tác vụ trên Executor được cung cấp. Để thực thi trên máy khác, ứng dụng cần thêm cơ chế gửi task qua RPC/message broker hoặc dùng distributed runtime quản lý graph.

Một abstraction phía ứng dụng có thể biểu diễn việc submit task từ xa:

~~~java
import java.util.concurrent.CompletionStage;

interface RemoteTaskClient {
    CompletionStage<PartitionResult> submit(
        String workerId,
        PartitionTask task
    );
}

record PartitionTask(String partitionId, String inputLocation) {}
record PartitionResult(String partitionId, long processedCount) {}
~~~

Interface chỉ mô tả hợp đồng bất đồng bộ. Implementation cần serialization, transport, timeout, authentication, retry, idempotency và theo dõi task ID. Không nên coi CompletionStage là bảo đảm task đã chạy ở một process khác.

## 15. Đánh giá một physical plan

Một physical plan tốt phải cân bằng throughput, latency, resource cost và khả năng phục hồi.

| Tiêu chí | Câu hỏi đánh giá |
| --- | --- |
| Throughput | Mỗi subtask xử lý được bao nhiêu record/s? |
| Latency | Edge queue và network hop làm tăng bao nhiêu thời gian? |
| CPU | Có task nào bão hòa CPU trong khi task khác rảnh? |
| Memory | Buffer, cache và state có vượt giới hạn? |
| Network | Shuffle có tạo traffic lớn hoặc hotspot? |
| Skew | Partition nào nhận nhiều record/byte hơn? |
| Locality | Có thể đặt task gần data/state để giảm truyền tải? |
| Availability | Replica có tách failure domain? |
| Recovery | Thời gian restore checkpoint và replay là bao lâu? |
| Rescaling | State có thể chuyển sang parallelism mới an toàn? |

Các metric hữu ích:

- Records/s và bytes/s theo operator/subtask.
- Queue depth, backpressure time và busy/idle time.
- Network bytes, retransmission và serialization time.
- CPU/memory theo process và host.
- State size, checkpoint duration/size.
- Restart count, recovery duration và failed task.
- Per-key/per-partition traffic để phát hiện skew.

Đừng chỉ xem throughput toàn job. Một subtask bị nghẽn có thể bị che bởi số trung bình của cả operator.

## 16. Các lỗi thiết kế thường gặp

### 16.1. Gather quá sớm

Gom toàn bộ dữ liệu về một subtask trước một bước aggregate lớn sẽ tạo bottleneck. Hãy aggregate cục bộ trước, sau đó chỉ gửi partial result qua bước global merge nếu semantics cho phép.

### 16.2. Broadcast dữ liệu lớn

Broadcast bảng dữ liệu lớn đến mọi worker làm tăng network và memory theo số consumer. Hãy cân nhắc partitioned join, cache có refresh hoặc distributed lookup service.

### 16.3. Partition theo key lệch

Một key chiếm phần lớn tải khiến một subtask quá tải. Có thể tách key nóng thành shard phụ rồi merge, nhưng cần giữ đúng ngữ nghĩa kết quả.

### 16.4. Scale mà quên state

Tăng parallelism nhưng không migration keyed state có thể làm mất lịch sử hoặc tạo kết quả không nhất quán. Cần checkpoint và mapping state tương thích.

### 16.5. Đặt replica cùng failure domain

Nhiều replica trên cùng host không bảo vệ được lỗi host. Placement cần xét host, rack và zone theo yêu cầu availability.

### 16.6. Bỏ qua network serialization

Một operator CPU nhẹ có thể bị giới hạn bởi serialization và network khi đặt ở xa producer. Hãy đo bytes/s, record size và số network hop trước khi kết luận thiếu CPU.

## 17. Bài thực hành: ánh xạ graph tổng hợp đơn hàng

Một pipeline nhận 20.000 order/s với graph logic:

~~~mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> F["Filter"]
    F --> E["Enrich by store"]
    E --> A["Aggregate by store"]
    A --> K["Sink"]
~~~

Hạ tầng có ba máy worker. Mỗi máy có 8 CPU core và 16 GB RAM. Operator Validate có thể xử lý 6.000 order/s mỗi subtask; Enrich có thể xử lý 4.000 order/s mỗi subtask; Aggregate cần giữ state theo storeId. Một store lớn tạo 35% tổng số order.

Hãy thiết kế:

1. Parallelism cho Source, Validate, Enrich và Aggregate.
2. Exchange strategy trên từng edge.
3. Operator nào nên được đặt gần nhau để giảm network traffic?
4. Làm thế nào phát hiện và giảm hot key của store lớn?
5. Khi scale Aggregate từ 6 lên 9 subtask, state cần được xử lý ra sao?
6. Nếu một worker machine lỗi, task nào cần restart và checkpoint nào cần restore?
7. Metric nào giúp xác định bottleneck nằm ở CPU, network, state hay skew?

<details>
<summary>Gợi ý lời giải</summary>

Tổng tải là 20.000 order/s. Validate cần ít nhất 4 subtask theo năng lực 6.000/s mỗi subtask, trước khi tính overhead và dự phòng. Enrich cần ít nhất 5 subtask theo năng lực 4.000/s. Có thể chọn parallelism cao hơn để dự phòng, nhưng phải kiểm tra CPU, network và dịch vụ lookup.

Source có thể chia partition; Validate và Filter dùng forward hoặc rebalance tùy mapping và tải. Enrich có thể dùng cache/broadcast nếu store reference nhỏ. Trước Aggregate, dùng keyed shuffle theo storeId để cùng key đi về cùng state owner. Store lớn tạo hot key; có thể local pre-aggregation hoặc shard key rồi merge kết quả cho store đó.

Khi scale Aggregate, cần checkpoint state và source offsets, rồi phân phối key-group/state theo mapping mới. Khi worker lỗi, runtime khởi tạo lại các subtask bị ảnh hưởng và restore checkpoint phù hợp. Theo dõi records/s từng subtask, queue/backpressure, CPU, network bytes, state size và checkpoint/recovery time.

Đây là một phương án khung; parallelism và placement cuối cùng cần được xác nhận bằng benchmark trên workload đại diện.

</details>

### Câu hỏi tự kiểm tra

1. **Logical graph khác physical graph ở đâu?** Logical graph mô tả phép xử lý và phụ thuộc; physical graph mô tả task/subtask, exchange và placement thực tế.
2. **Một operator có thể tạo nhiều subtask không?** Có; đó là cách triển khai data parallelism.
3. **Khi nào dùng keyed shuffle?** Khi record cùng key cần đến cùng owner để join hoặc cập nhật keyed state.
4. **Broadcast có nhược điểm gì?** Network traffic và memory tăng theo số consumer.
5. **Vì sao locality không phải tiêu chí duy nhất?** Có thể gây quá tải một host hoặc đặt replica chung failure domain.
6. **Scale stateful operator cần làm gì?** Checkpoint và phân phối lại state theo mapping mới.
7. **CompletableFuture có tự thực thi trên máy khác không?** Không; cần remote transport hoặc distributed runtime.

## 18. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Logical graph** | Đồ thị operator và dependency theo ý nghĩa xử lý |
| **Physical execution graph** | Đồ thị task/subtask, channel và placement thực tế |
| **Operator** | Một phép xử lý trong dataflow |
| **Task/subtask** | Một instance thực thi operator trên một phần dữ liệu |
| **Parallelism** | Số subtask xử lý đồng thời cho operator |
| **Exchange** | Cơ chế truyền/phân phối dữ liệu giữa các operator |
| **Keyed shuffle** | Phân vùng record theo key |
| **Broadcast** | Gửi bản sao record tới mọi consumer |
| **Gather** | Gom nhiều luồng về một điểm hoặc nhóm nhỏ |
| **Placement** | Quyết định task chạy ở process/machine nào |
| **Data locality** | Mức độ task chạy gần dữ liệu/state cần dùng |
| **Data skew** | Phân phối tải không đều giữa các partition |
| **Key-group** | Đơn vị state được phân phối lại khi rescale |
| **Checkpoint** | Snapshot state và tiến độ để phục hồi |
| **Failure domain** | Phạm vi tài nguyên có thể cùng bị ảnh hưởng bởi một lỗi |
| **Rescaling** | Thay đổi parallelism và phân phối lại task/state |

## 19. Kết luận

Ánh xạ đồ thị logic lên các tiến trình và máy thực thi là bước biến mô hình dataflow thành hệ thống có thể chạy trong cluster. Runtime chia operator thành subtask, chọn exchange cho từng edge, phân vùng dữ liệu, gán task vào process/machine và phối hợp tài nguyên, network, state cùng checkpoint.

Một physical plan hiệu quả cần phù hợp với workload và ngữ nghĩa dữ liệu. Keyed shuffle giữ state theo key; rebalance giúp phân phối tải; broadcast hỗ trợ dữ liệu tham chiếu nhỏ; locality giảm network cost nhưng phải cân bằng với capacity và failure domain. Khi rescale hoặc phục hồi, state và source position phải được phối hợp để kết quả không bị mất hoặc lặp ngoài chính sách. Đo metric theo từng subtask, partition và edge giúp tìm đúng bottleneck và điều chỉnh graph có căn cứ.
