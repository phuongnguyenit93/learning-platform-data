# Tối ưu phân vùng, giảm shuffle và xử lý khóa lệch tải

Trong một dataflow phân tán, dữ liệu thường được chia thành nhiều partition để các worker xử lý song song. Việc chia partition quyết định dữ liệu được đặt ở đâu, phép tính nào có thể chạy độc lập và khi nào các worker phải trao đổi dữ liệu qua mạng. Nếu phân vùng không phù hợp, pipeline có thể tạo ra quá nhiều shuffle, một số worker phải xử lý khối lượng lớn hơn hẳn phần còn lại hoặc phần lớn worker rảnh trong khi một partition vẫn chưa hoàn tất.

Ba vấn đề này liên quan chặt chẽ: **partitioning** quyết định cách phân phối dữ liệu; **shuffle** là chi phí tái phân phối dữ liệu giữa các stage; **data skew** khiến một số partition hoặc key nhận tải lớn bất thường. Tối ưu đúng cần xem đồng thời tính đúng đắn của phép biến đổi, phân phối dữ liệu, chi phí network/disk và khả năng song song của runtime.

Bài thuộc chương **Hiệu năng** của module DATAFLOW_PROGRAMMING. Nội dung trình bày chiến lược phân vùng, số partition, narrow/wide dependency, cách giảm shuffle, nhận diện hot key, salting, two-stage aggregation, join skew, giới hạn với stateful processing và ví dụ Java/Apache Beam.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích partition, partition key, partitioner và parallelism.
2. Phân biệt hash, range, round-robin và custom partitioning.
3. Chọn số partition dựa trên throughput, worker capacity, kích thước dữ liệu và overhead.
4. Nhận diện narrow dependency và wide dependency.
5. Giải thích các thành phần chi phí của shuffle.
6. Giảm shuffle bằng filter/projection sớm, local combine và co-partitioning.
7. Phân biệt Combine/aggregate với việc gom toàn bộ value bằng GroupByKey.
8. Phát hiện data skew bằng số record, byte, task duration, spill và key distribution.
9. Xử lý hot key bằng salting và two-stage aggregation.
10. Xử lý join skew bằng cách phân phối lại hot key và replicate phía dữ liệu nhỏ.
11. Nhận biết khi nào salting làm sai semantics của state, ordering hoặc window.
12. Đo hiệu quả tối ưu bằng per-partition metrics và benchmark có kiểm soát.

## 2. Partition và partitioning là gì?

Partition là một phần dữ liệu được xử lý như một đơn vị song song. Một pipeline có thể chia input thành nhiều partition, đưa mỗi partition tới một task hoặc một nhóm worker, rồi hợp nhất kết quả ở stage sau.

Partitioning là quy tắc quyết định record thuộc partition nào. Quy tắc này ảnh hưởng:
- Những record nào được xử lý cùng nhau.
- Khả năng chạy song song.
- Dữ liệu có cần chuyển qua mạng hay không.
- Mức độ cân bằng tải.
- Khả năng giữ dữ liệu cùng key ở một nơi cho aggregation hoặc join.

~~~mermaid
flowchart TD
    I["Input records"] --> P["Partitioning function"]
    P --> A["Partition 0"]
    P --> B["Partition 1"]
    P --> C["Partition 2"]
    P --> D["Partition N"]
    A --> W1["Worker"]
    B --> W2["Worker"]
    C --> W3["Worker"]
    D --> WN["Worker"]
~~~

### 2.1. Logical partition và physical execution

Logical partition mô tả cách dữ liệu được chia theo semantics của framework. Physical execution mô tả task, thread, process, container hoặc worker thực tế chạy các phần dữ liệu đó.

Hai khái niệm không nhất thiết ánh xạ một-một:
- Một worker có thể xử lý nhiều partition theo thời gian.
- Một partition có thể được chia nhỏ hơn bởi runtime hoặc connector.
- Một stage có thể chạy trên nhiều worker.
- Runner có thể fusion nhiều transform trước khi tạo execution boundary.

Với Apache Beam, PCollection biểu diễn dữ liệu logic; runner quyết định cách chia bundle và thực thi vật lý. Developer không nên giả định số worker bằng số PCollection hoặc số transform.

### 2.2. Partition key

Partition key là giá trị dùng để quyết định nơi đặt record. Ví dụ:
- customerId cho xử lý theo khách hàng.
- storeId cho tổng hợp theo cửa hàng.
- deviceId cho state của thiết bị.
- accountId cho luồng giao dịch của tài khoản.

Nếu mọi record cùng key phải được xử lý cùng nhau, partitioner thường phải bảo đảm cùng key đi tới cùng partition trong phạm vi phép toán đó. Điều này giúp aggregation/join đúng semantics nhưng có thể tạo hot key khi một key xuất hiện quá nhiều.

## 3. Các chiến lược phân vùng

| Chiến lược | Cách hoạt động | Phù hợp khi | Rủi ro |
| --- | --- | --- | --- |
| Hash partitioning | Hash key rồi ánh xạ vào partition | Group/join theo key | Hot key vẫn tập trung một partition |
| Range partitioning | Chia theo khoảng giá trị | Sort, range scan, truy vấn theo khoảng | Range boundary có thể lệch tải |
| Round-robin | Phân phối lần lượt giữa các partition | Cân bằng record khi không cần co-locate theo key | Record cùng key có thể nằm ở nhiều nơi |
| Random partitioning | Chọn partition ngẫu nhiên | Phân phối tải không cần thứ tự/key affinity | Khó tái lập và không giữ locality |
| Custom partitioning | Dùng quy tắc nghiệp vụ | Có hiểu biết về key, locality hoặc hot key | Quy tắc phức tạp, dễ tạo skew mới |

### 3.1. Hash partitioning

Với K partition, một quy tắc đơn giản là:

\[
partition = floorMod(hash(key), K)
\]

Hash partitioning thường phân phối tốt nếu hash đủ đều và key có cardinality phù hợp. Nó bảo đảm cùng key được ánh xạ nhất quán trong cùng cấu hình partitioner.

Hash partitioning không thể chia một key nóng thành nhiều partition mà vẫn giữ tất cả record của key đó cùng một nơi. Đây chính là giới hạn cần giải quyết bằng pre-aggregation, salting hoặc một chiến lược khác.

Ví dụ Java minh họa cách ánh xạ một key đã được chuẩn hóa vào partition:

~~~java
import java.util.Objects;

static int partitionFor(String canonicalKey, int partitionCount) {
    if (partitionCount < 1) {
        throw new IllegalArgumentException(
            "partitionCount must be positive"
        );
    }

    Objects.requireNonNull(canonicalKey, "canonicalKey");
    return Math.floorMod(canonicalKey.hashCode(), partitionCount);
}
~~~

String.hashCode() có kết quả xác định theo contract Java, nhưng mọi producer phải dùng cùng canonicalization và partition count. Nếu partition ID được lưu lâu dài hoặc nhiều ngôn ngữ cùng tính, hãy chỉ định một thuật toán hash ổn định dùng chung thay vì dựa vào hash mặc định của object.

### 3.2. Range partitioning

Range partitioning chia key theo các khoảng. Ví dụ customer ID từ A–F vào partition 0, G–M vào partition 1, N–S vào partition 2 và T–Z vào partition 3.

Nó hữu ích khi dữ liệu được truy vấn hoặc sắp xếp theo khoảng. Nhưng nếu phần lớn record nằm trong một khoảng, partition đó sẽ nóng. Cần chọn boundary dựa trên phân phối dữ liệu thực tế, thường bằng sampling hoặc thống kê định kỳ.

### 3.3. Round-robin và random

Hai cách này có thể phân phối record khá đều nhưng không giữ record cùng key ở cùng partition. Nếu downstream cần group/join theo key, nó có thể phải shuffle lại. Cân bằng đầu vào không có nghĩa giảm tổng chi phí pipeline.

## 4. Chọn số partition

Số partition ảnh hưởng cả parallelism lẫn overhead.

Quá ít partition:
- Worker không được sử dụng hết.
- Mỗi task xử lý lượng dữ liệu lớn.
- Một partition chậm có thể kéo dài toàn stage.
- Memory pressure và spill tăng nếu task giữ state lớn.

Quá nhiều partition:
- Task quá nhỏ, overhead scheduling tăng.
- Nhiều metadata và task transition.
- Tạo nhiều file nhỏ ở sink.
- Shuffle có thể phát sinh nhiều block nhỏ.
- Chi phí khởi tạo task lớn hơn công việc thực tế.

Không có một con số partition đúng cho mọi workload. Cần xem kích thước input, độ phức tạp transform, số worker, CPU/memory, tốc độ source/sink và mục tiêu latency.

### 4.1. Chọn theo throughput và kích thước task

Một cách tiếp cận:
1. Đo tổng byte và số record đầu vào.
2. Đo thời gian xử lý trung bình của một lượng dữ liệu mẫu.
3. Xác định parallelism khả dụng từ worker/slot.
4. Chọn partition count đủ để worker có việc liên tục và runtime có thể phân phối lại task.
5. Đo p50/p95/max task duration, spill và queue wait.
6. Điều chỉnh theo workload thực tế.

Nếu task duration quá ngắn, tăng partition có thể làm overhead chiếm tỷ lệ lớn. Nếu task duration quá dài hoặc worker bị thiếu việc, cần tăng parallelism hoặc chia dữ liệu nhỏ hơn, miễn là không tạo thêm shuffle đắt đỏ.

### 4.2. Số partition không phải số worker

Một worker thường xử lý nhiều task tuần tự hoặc đồng thời tùy engine. Có nhiều partition hơn worker có thể giúp cân bằng tải vì task hoàn tất nhanh sẽ nhận task khác. Tuy nhiên, partition quá nhỏ vẫn làm tăng scheduling và metadata overhead.

### 4.3. Adaptive partitioning

Một số runtime có khả năng điều chỉnh partition count hoặc chia partition skew sau khi quan sát kích thước dữ liệu thực tế. Đây là tính năng phụ thuộc framework và phiên bản. Không nên giả định mọi runner đều tự xử lý skew hoặc có cùng adaptive behavior.

## 5. Narrow dependency và wide dependency

Dependency giữa các stage ảnh hưởng việc có cần shuffle hay không.

- Narrow dependency: mỗi partition downstream chỉ cần dữ liệu từ một số partition upstream có quan hệ cục bộ. Ví dụ map, filter hoặc một số phép biến đổi theo partition.
- Wide dependency: một partition downstream cần dữ liệu từ nhiều partition upstream. Ví dụ group by key, repartition, distinct, global sort và nhiều dạng join.

~~~mermaid
flowchart TD
    subgraph Narrow["Narrow dependency"]
      A0["Input P0"] --> B0["Map P0"]
      A1["Input P1"] --> B1["Map P1"]
      A2["Input P2"] --> B2["Map P2"]
    end
    subgraph Wide["Wide dependency / shuffle"]
      C0["Input P0"] --> X["Redistribute by key"]
      C1["Input P1"] --> X
      C2["Input P2"] --> X
      X --> D0["Output P0"]
      X --> D1["Output P1"]
    end
~~~

Narrow transform thường có thể chạy pipeline theo partition mà không cần trao đổi dữ liệu toàn cục. Wide transform thường cần một ranh giới trao đổi dữ liệu, có thể bao gồm ghi map output, network transfer và đọc/merge ở stage sau.

### 5.1. Không phải mọi transform có tên map đều rẻ

Một transform map có thể gọi remote API, đọc database hoặc phát sinh side effect. Nó có thể không shuffle nhưng vẫn rất chậm. Shuffle là một loại chi phí; execution time, blocking I/O và contention là các chi phí khác.

### 5.2. Nhận diện ranh giới shuffle

Các thao tác thường có khả năng yêu cầu shuffle:
- GroupByKey.
- Aggregate theo key khi cần gom dữ liệu từ nhiều partition.
- Join hai tập dữ liệu theo key.
- Distinct.
- Repartition.
- Global sort hoặc range sort.

Chi tiết phụ thuộc engine. Hãy kiểm tra execution graph/job plan và metrics của runner thay vì suy luận chỉ từ tên API.

## 6. Shuffle diễn ra như thế nào?

Shuffle là quá trình tái phân phối dữ liệu giữa các partition hoặc worker để đáp ứng dependency của stage tiếp theo.

Một shuffle điển hình:
1. Worker đọc partition đầu vào.
2. Transform tạo các record trung gian và xác định partition đích.
3. Runtime serialize và buffer dữ liệu theo partition đích.
4. Dữ liệu được ghi ra memory hoặc disk.
5. Dữ liệu được chuyển qua network tới worker đích.
6. Worker đích đọc, merge, sort hoặc aggregate dữ liệu.

~~~mermaid
sequenceDiagram
    participant M as Map workers
    participant B as Shuffle buffers
    participant N as Network / storage
    participant R as Reduce workers
    M->>B: Partition output by key
    B->>N: Spill and transfer blocks
    N->>R: Fetch blocks
    R->>R: Merge / aggregate
    R-->>M: Stage completion
~~~

### 6.1. Thành phần chi phí shuffle

- Serialization/deserialization.
- Network bytes và network contention.
- Disk spill khi buffer hoặc memory không đủ.
- Sort/merge và hash aggregation.
- Memory pressure và garbage collection.
- Fetch wait và retry khi block thất bại.
- Metadata và scheduling overhead.

Shuffle lớn có thể làm CPU của worker không cao nhưng stage vẫn chậm vì chờ network hoặc disk. Vì vậy, cần đo shuffle read/write bytes, spill bytes, fetch wait và task duration.

### 6.2. Shuffle có thể cần thiết

Không phải shuffle nào cũng là lỗi. Nếu cần tổng hợp theo key, join dữ liệu hoặc sắp xếp toàn cục, hệ thống phải đưa dữ liệu liên quan tới cùng nơi hoặc thực hiện một cơ chế tương đương.

Mục tiêu là tránh shuffle không cần thiết, giảm lượng byte phải di chuyển và phân phối công việc sau shuffle cân bằng hơn.

## 7. Giảm shuffle trước khi tối ưu worker

Các biện pháp thường hiệu quả:

1. Filter record sớm khi predicate không phụ thuộc dữ liệu chỉ có ở stage sau.
2. Chỉ giữ các field cần thiết trước shuffle.
3. Dùng local/partial aggregation trước khi chuyển dữ liệu qua mạng.
4. Dùng Combine thay vì gom toàn bộ values nếu chỉ cần một kết quả tổng hợp.
5. Tái sử dụng partitioning tương thích giữa các phép join/group liên tiếp.
6. Broadcast phía dữ liệu nhỏ nếu engine và kích thước dữ liệu cho phép.
7. Tránh distinct hoặc global sort khi nghiệp vụ không yêu cầu.
8. Dùng coder/serializer hiệu quả và tránh payload lớn không cần thiết.
9. Giảm số lần repartition liên tiếp.
10. Đo lại graph sau khi thay đổi vì runner có thể fusion hoặc tối ưu khác dự kiến.

### 7.1. Filter và projection sớm

Nếu chỉ cần customerId và amount, không nên chuyển toàn bộ object có nhiều field lớn qua shuffle. Loại bỏ field không cần và lọc record không hợp lệ trước ranh giới wide dependency.

Phải bảo đảm filter không thay đổi semantics. Ví dụ lọc đơn hàng chưa thanh toán trước aggregation doanh thu có thể đúng; lọc theo trạng thái chỉ được biết sau join có thể làm mất record cần thiết nếu đặt sai vị trí.

### 7.2. Local combine trước shuffle

Thay vì gửi mọi record cùng key qua mạng, worker có thể tính partial aggregate tại chỗ rồi gửi kết quả gọn hơn.

Ví dụ một worker có 10.000 record của key store-01; nếu chỉ cần sum, nó có thể gửi một partial sum thay vì 10.000 giá trị. Runtime có thể thực hiện combiner lifting nếu phép combine đáp ứng contract.

### 7.3. Combine thay cho GroupByKey khi có thể

Nếu mục tiêu là sum, count, min, max hoặc một aggregate có accumulator merge được, hãy dùng Combine/aggregate API tương ứng thay vì lấy toàn bộ values của key rồi tự duyệt.

GroupByKey phù hợp khi logic thực sự cần collection values của key. Nó có thể làm tăng memory và shuffle vì toàn bộ value phải được chuyển tới nơi xử lý key.

## 8. Co-partitioning và reuse partitioning

Nếu hai tập dữ liệu được partition theo cùng key, cùng partitioning scheme và số partition tương thích, một số engine có thể join mà không cần repartition cả hai phía.

Ví dụ:
- Customer được hash partition theo customerId.
- Order cũng được hash partition theo customerId.
- Join theo customerId.

Khi partitioner và metadata được runtime nhận diện là tương thích, join có thể tận dụng locality.

### 8.1. Cùng số partition chưa chắc đã co-partition

Cần cùng quy tắc partitioning, không chỉ cùng partition count. Hai hash function khác nhau hoặc khác key normalization có thể đặt cùng key ở partition khác nhau.

### 8.2. Repartition một lần có chủ đích

Nếu nhiều phép toán liên tiếp dùng cùng key, có thể repartition trước rồi tái sử dụng layout đó. Nhưng nếu sau mỗi transform lại đổi key hoặc partition count, runtime có thể phải shuffle lại.

Không giữ partitioning chỉ vì muốn tránh shuffle nếu workload sau đó cần một key khác. Hãy cân bằng chi phí repartition hiện tại với các phép toán tiếp theo.

## 9. Broadcast join và dữ liệu nhỏ

Nếu một phía join nhỏ hơn nhiều so với phía còn lại, một số engine có thể broadcast dữ liệu nhỏ tới các worker để phía lớn được join cục bộ mà không phải shuffle cả hai phía.

~~~mermaid
flowchart LR
    S["Small lookup table"] --> B["Broadcast to workers"]
    L["Large partitioned dataset"] --> W1["Worker 1"]
    L --> W2["Worker 2"]
    L --> W3["Worker 3"]
    B --> W1
    B --> W2
    B --> W3
    W1 --> O["Joined output"]
    W2 --> O
    W3 --> O
~~~

Broadcast phù hợp khi:
- Dữ liệu nhỏ đủ để nhân bản trong memory của worker.
- Lookup table không quá lớn sau serialization.
- Không cần shuffle phía lớn.
- Bản sao có thể được cache/reuse hiệu quả.

Rủi ro:
- Bản sao chiếm memory ở mọi worker.
- Lookup table tăng kích thước có thể gây OOM.
- Broadcast lặp lại nhiều lần có thể tốn network.
- Dữ liệu thay đổi thường xuyên cần cơ chế refresh đúng.

Broadcast không phải giải pháp cho mọi join; phải đo kích thước thực tế và memory budget.

## 10. Data skew và hot key

Data skew xảy ra khi dữ liệu hoặc chi phí xử lý phân bố không đều giữa các partition. Một hoặc vài partition nhận nhiều record, nhiều byte hoặc công việc đắt hơn phần còn lại.

Hot key là một key xuất hiện với tần suất rất cao hoặc gây ra lượng công việc lớn. Ví dụ:
- Một cửa hàng chiếm 60% đơn hàng.
- Một customerId mặc định được dùng cho nhiều record thiếu dữ liệu.
- Một tenant lớn hơn hàng nghìn tenant khác.
- Key null hoặc unknown gom nhiều record không phân loại.

~~~mermaid
flowchart TD
    I["Records by key"] --> P["Hash partition"]
    P --> A["Partition 0: 8%"]
    P --> B["Partition 1: 9%"]
    P --> C["Partition 2: 11%"]
    P --> H["Partition 3: 72% hot key"]
    H --> S["Straggler task"]
~~~

### 10.1. Dấu hiệu của skew

- Max task duration cao hơn p50 nhiều lần.
- Một worker còn chạy lâu sau khi phần lớn worker đã hoàn tất.
- Một partition có shuffle read bytes hoặc record count vượt trội.
- Spill bytes và GC tập trung ở một số task.
- CPU hoặc memory của worker nóng không đồng đều.
- Throughput toàn stage bị giới hạn bởi partition cuối cùng.

### 10.2. Đếm record chưa đủ

Hai partition có cùng số record nhưng chi phí có thể khác:
- Payload một bên lớn hơn.
- Một key kích hoạt join với hàng triệu match.
- Một transform gọi API chậm cho một loại record.
- Một số record có state hoặc parse phức tạp.

Cần quan sát record count, byte size, processing time, spill, output fan-out và downstream cost.

### 10.3. Phân biệt skew với thiếu capacity

Nếu mọi partition đều chậm tương tự, có thể thiếu worker hoặc downstream capacity. Nếu chỉ một vài partition chậm bất thường, nghiêng về skew, hot key hoặc dữ liệu đặc biệt.

Tăng worker thường không giải quyết một key vẫn bị giữ nguyên ở một partition.

## 11. Xác định hot key trước khi sửa

Trước khi salting:
1. Đếm số record theo key hoặc lấy top-K heavy hitters.
2. Đo byte theo key nếu payload có kích thước khác nhau.
3. So sánh max/median/p95 partition size.
4. Kiểm tra key null, empty, default và key normalization.
5. Đối chiếu task duration với shuffle read và spill.
6. Kiểm tra key có thay đổi theo thời gian hay chỉ nóng trong một window.

Không nhất thiết phải materialize toàn bộ dữ liệu chỉ để tìm skew. Có thể dùng sampling, approximate top-K hoặc metric phân phối nếu yêu cầu chính xác cho phép.

### 11.1. Hot key có thể xuất hiện theo thời gian

Một key có thể chỉ nóng vào một số khung giờ, window hoặc chiến dịch. Một thống kê toàn ngày có thể che giấu skew trong một window ngắn. Theo dõi theo key/window hoặc partition interval khi có thể.

## 12. Salting key để chia hot key

Salting thêm một thành phần phụ vào key để một key nóng được chia thành nhiều key nhỏ hơn.

Thay vì key customerId, dùng saltedKey = (customerId, shard). Shard được chọn từ một trường phân phối record, ví dụ eventId, để record cùng customer có thể đi vào nhiều shard.

~~~mermaid
flowchart TD
    H["Hot key: customer-7"] --> S["Assign salt 0..N-1"]
    S --> A["customer-7, shard 0"]
    S --> B["customer-7, shard 1"]
    S --> C["customer-7, shard 2"]
    A --> P["Partial aggregate"]
    B --> P
    C --> P
    P --> M["Remove salt and merge"]
    M --> O["Final customer-7 total"]
~~~

Salting thường cần hai stage:
1. Aggregate theo (key, salt).
2. Bỏ salt và aggregate partial result theo key gốc.

### 12.1. Chọn salt từ record, không phải từ key

Nếu salt được tính chỉ từ customerId, mọi record cùng customer sẽ nhận cùng salt và hot key không được chia.

Hãy dùng eventId hoặc một trường phân tán tốt trong phạm vi key. Nếu cần retry/replay tái lập, salt nên deterministic theo logical event ID.

### 12.2. Chọn fanout

Fanout là số shard dùng để chia một hot key. Fanout quá thấp không giảm đủ skew; quá cao làm tăng partial key, state, merge work và metadata.

Chọn fanout dựa trên:
- Tần suất hot key.
- Số worker/partition khả dụng.
- Kích thước dữ liệu.
- Chi phí merge cuối.
- Số hot key đồng thời.
- Memory và parallelism của stage.

Có thể dùng fanout riêng cho từng hot key thay vì áp dụng cùng một số cho toàn bộ key.

## 13. Java/Beam: two-stage aggregation với salted key

Ví dụ dùng Apache Beam Java SDK để tổng hợp amount theo customer. Các event của customer nóng được chia thành nhiều salt, tổng hợp từng salt, sau đó bỏ salt và merge lại.

~~~java
import org.apache.beam.sdk.transforms.Combine;
import org.apache.beam.sdk.transforms.DoFn;
import org.apache.beam.sdk.transforms.ParDo;
import org.apache.beam.sdk.transforms.Sum;
import org.apache.beam.sdk.values.KV;
import org.apache.beam.sdk.values.PCollection;
import java.util.Set;

record Event(String eventId, String customerId, long amountCents) {}

class AddSalt extends DoFn<Event, KV<KV<String, Integer>, Long>> {
    private final int fanout;
    private final Set<String> hotCustomerIds;

    AddSalt(int fanout, Set<String> hotCustomerIds) {
        if (fanout < 1) {
            throw new IllegalArgumentException("fanout must be positive");
        }
        this.fanout = fanout;
        this.hotCustomerIds = Set.copyOf(hotCustomerIds);
    }

    @ProcessElement
    public void process(
            @Element Event event,
            OutputReceiver<KV<KV<String, Integer>, Long>> output) {

        int salt = hotCustomerIds.contains(event.customerId())
            ? Math.floorMod(event.eventId().hashCode(), fanout)
            : 0;
        KV<String, Integer> saltedKey =
            KV.of(event.customerId(), salt);

        output.output(KV.of(saltedKey, event.amountCents()));
    }
}

class RemoveSalt extends DoFn<
        KV<KV<String, Integer>, Long>,
        KV<String, Long>> {

    @ProcessElement
    public void process(
            @Element KV<KV<String, Integer>, Long> partial,
            OutputReceiver<KV<String, Long>> output) {

        output.output(
            KV.of(partial.getKey().getKey(), partial.getValue())
        );
    }
}

// events is a PCollection<Event> created by the source transform.
PCollection<KV<KV<String, Integer>, Long>> salted = events.apply(
    "Salt customer keys",
    ParDo.of(new AddSalt(16, hotCustomerIds))
);

PCollection<KV<KV<String, Integer>, Long>> partialTotals = salted.apply(
    "Aggregate each salted key",
    Combine.perKey(Sum.ofLongs())
);

PCollection<KV<String, Long>> customerTotals = partialTotals
    .apply("Remove salt", ParDo.of(new RemoveSalt()))
    .apply(
        "Merge customer totals",
        Combine.perKey(Sum.ofLongs())
    );
~~~

Đây là fragment transform; source events, pipeline options, hotCustomerIds và sink được khai báo ở ứng dụng. Ví dụ chỉ salt những customer đã được xác định là hot key; key bình thường dùng shard 0 để tránh tạo fanout không cần thiết. Giá trị 16 chỉ minh họa, cần chọn fanout từ metrics. Cần bảo đảm coder cho Event và nested KV được suy ra hoặc đăng ký phù hợp với runner. Event ID phải không null, ổn định và phân phối đủ đều trong từng hot key; kiểm tra phân phối salt bằng dữ liệu thực tế trước khi chọn fanout.

Beam runner có thể thực hiện partial combining cho Combine transform. Salting giải quyết một key vẫn quá nóng bằng cách tạo nhiều logical key trước combine đầu tiên; combine cuối gom các partial result lại.

### 13.1. Vì sao kết quả vẫn đúng?

Phép sum có identity và associativity trong miền số không overflow. Mỗi event được đưa vào đúng một salted key; tổng partial theo salt rồi cộng lại bằng tổng theo customer gốc.

Nếu amount có thể overflow long, cần xác định policy: Math.addExact, kiểu số rộng hơn hoặc xử lý lỗi. Nếu event có thể bị duplicate do retry, salting không tự deduplicate; cần event identity và cơ chế chống duplicate riêng.

## 14. Salting trong join skew

Join skew phức tạp hơn aggregate vì mỗi record phía trái có thể cần match với nhiều record phía phải.

Giả sử:
- Bảng giao dịch rất lớn.
- Bảng cấu hình customer nhỏ hơn.
- Một customer có lượng giao dịch cực lớn.

Một chiến lược thường dùng:
1. Chia giao dịch của hot customer thành N salt theo event ID.
2. Nhân bản record cấu hình của customer đó sang đủ N salt.
3. Join theo (customerId, salt).
4. Bỏ salt khỏi output.

~~~mermaid
flowchart LR
    L["Large side: hot customer events"] --> S["Add salt"]
    S --> L0["customer-7, 0"]
    S --> L1["customer-7, 1"]
    S --> L2["customer-7, 2"]
    R["Small side: customer row"] --> B["Replicate hot row"]
    B --> R0["customer-7, 0"]
    B --> R1["customer-7, 1"]
    B --> R2["customer-7, 2"]
    L0 --> J["Join on customer + salt"]
    L1 --> J
    L2 --> J
    R0 --> J
    R1 --> J
    R2 --> J
~~~

### 14.1. Khi cả hai phía đều lớn

Không được tự ý gán salt độc lập cho hai phía rồi join theo (key, salt); các record cần match có thể nhận salt khác nhau và bị mất match.

Khi cả hai phía đều lớn, cần một chiến lược skew join chuyên biệt: chia hot-key range có kiểm soát, replicate một phía nếu khả thi, dùng join algorithm hỗ trợ skew hoặc thiết kế hai chiều sao cho mọi cặp cần match vẫn được đưa tới cùng partition.

Nếu join tạo quan hệ many-to-many, việc replicate dữ liệu có thể làm output tăng rất lớn. Cần tính cardinality và semantics trước khi áp dụng.

## 15. Adaptive skew handling

Một số engine có thể quan sát kích thước partition sau shuffle và chia partition quá lớn thành các task nhỏ hơn hoặc áp dụng skew join optimization.

Lợi ích:
- Giảm thời gian straggler.
- Ít phải tự xây logic salting cho workload phổ biến.
- Có thể phản ứng với phân phối dữ liệu thay đổi.

Giới hạn:
- Tính năng phụ thuộc engine, phiên bản và cấu hình.
- Không phải loại stateful operation nào cũng chia được.
- Một key có state/order semantics đặc biệt có thể không thể split tùy ý.
- Replication hoặc split có thể làm tăng dữ liệu được đọc.
- Adaptive optimization không thay thế việc đo hot key và kiểm tra correctness.

Hãy kiểm tra execution graph sau khi bật adaptive feature. Không kết luận tối ưu đã có hiệu lực chỉ từ việc cấu hình được chấp nhận.

## 16. Stateful processing, window và ordering

Salting có thể thay đổi semantics nếu state được định nghĩa theo key gốc.

Ví dụ:
- Một tài khoản có state balance và mỗi giao dịch phải áp dụng theo thứ tự.
- Một thiết bị có state machine chuyển trạng thái theo event time.
- Một cửa sổ có timer và trigger theo key.
- Một aggregate phụ thuộc thứ tự hoặc không thể merge partial state.

Nếu chia cùng key thành nhiều salt, state bị tách thành nhiều bản độc lập. Kết quả có thể sai nếu không có bước merge và quy tắc thứ tự phù hợp.

### 16.1. Khi salting an toàn

Thường phù hợp khi:
- Phép aggregate có accumulator merge được.
- Kết quả partial có thể hợp nhất chính xác.
- Không cần một thứ tự toàn cục giữa mọi event của key.
- Event được phân phối vào salt đúng một lần theo logical input.

### 16.2. Khi cần giữ thứ tự

Nếu mỗi key yêu cầu sequential state transition, hãy cân nhắc:
- Giữ một owner cho key.
- Dùng sequence number và reorder buffer.
- Tách phần tính toán độc lập khỏi state transition.
- Aggregate song song phần có thể merge, rồi áp dụng phần stateful theo thứ tự.
- Dùng partitioning theo key và tăng năng lực xử lý của partition nóng.

Không hy sinh semantics chỉ để làm biểu đồ worker trông cân bằng hơn.

### 16.3. Windowed aggregation

Với window, salted key nên bao gồm window theo semantics của framework. Partial result chỉ merge trong cùng key và cùng window. Cần giữ trigger, pane, allowed lateness và update semantics. Nếu sink nhận nhiều pane, bước merge cuối phải xử lý đúng update/retraction thay vì cộng snapshot lặp lại.

## 17. Null key, default key và cardinality

Một nguyên nhân skew thường bị bỏ qua là dữ liệu thiếu key:
- null.
- Chuỗi rỗng.
- unknown.
- Giá trị mặc định dùng cho mọi record lỗi.

Nếu tất cả record này được ánh xạ vào cùng key, partition đó có thể trở thành hot key lớn nhất.

Cách xử lý:
- Validate key sớm.
- Tách record thiếu key sang dead-letter hoặc quarantine stream.
- Dùng key thay thế có semantics rõ.
- Đếm tỷ lệ missing/default key.
- Không tự tạo random key nếu downstream cần group các record lỗi với nhau.

Cardinality cao cũng có chi phí: quá nhiều key làm tăng state, metadata và số group. Cần chọn key phản ánh đúng phạm vi aggregate.

## 18. Đo hiệu quả tối ưu partition và shuffle

Theo dõi trước và sau thay đổi:

| Metric | Dùng để đánh giá |
| --- | --- |
| Partition record count | Phân phối số record |
| Partition bytes | Phân phối kích thước thực |
| Max/median partition size | Mức độ skew |
| Task duration p50/p95/max | Straggler |
| Shuffle read/write bytes | Lượng dữ liệu di chuyển |
| Shuffle spill bytes | Áp lực memory và disk |
| Fetch wait time | Chờ dữ liệu từ worker khác |
| CPU/memory per task | Chi phí thực thi |
| GC time | Áp lực object/memory |
| Output rows/bytes | Fan-out sau join/aggregate |
| Retry/failure count | Tính ổn định của stage |

### 18.1. So sánh max với median

Một chỉ số đơn giản:

\[
SkewRatio = \frac{MaxPartitionBytes}{MedianPartitionBytes}
\]

Nếu max lớn hơn median rất nhiều, cần tìm partition hoặc key nóng. Chỉ số này là dấu hiệu chẩn đoán, không phải ngưỡng đúng cho mọi workload.

### 18.2. Đo cả byte và compute

Record count có thể cân bằng nhưng byte size hoặc CPU cost không cân bằng. Một partition có nhiều payload lớn hoặc transform đắt tiền có thể là straggler dù số record không vượt trội.

### 18.3. Benchmark có kiểm soát

Giữ nguyên:
- Input snapshot.
- Worker type/count.
- Parallelism.
- Source/sink configuration.
- Cache state nếu có thể.
- Retry policy.
- Measurement window.

Chỉ thay một nhóm tham số mỗi lần. Đo nhiều lần và so sánh throughput, p95/max task duration, shuffle bytes, spill và chi phí tài nguyên.

## 19. Quy trình tối ưu thực tế

Một quy trình có thể áp dụng:

1. Lập baseline: throughput, latency, shuffle, spill, worker utilization.
2. Xác định stage có thời gian lớn hoặc straggler.
3. Kiểm tra execution graph để tìm wide dependency.
4. Đo phân phối key và partition bytes.
5. Xác định shuffle cần thiết và shuffle có thể loại bỏ.
6. Thử filter/projection sớm và partial combine.
7. Kiểm tra co-partitioning hoặc broadcast join.
8. Nếu hot key vẫn gây skew, thử salting hoặc adaptive skew handling.
9. Kiểm tra lại correctness, ordering, window/state và duplicate semantics.
10. Benchmark với cùng input và tài nguyên.
11. Triển khai theo từng bước, theo dõi metric sau thay đổi.

~~~mermaid
flowchart TD
    A["Measure baseline"] --> B["Find slow stage"]
    B --> C["Inspect shuffle and partitions"]
    C --> D{"Skewed key?"}
    D -->|No| E["Reduce unnecessary shuffle"]
    D -->|Yes| F["Choose salting / split / adaptive"]
    E --> G["Validate semantics"]
    F --> G
    G --> H["Benchmark same workload"]
    H --> I{"Improved without regressions?"}
    I -->|Yes| J["Roll out gradually"]
    I -->|No| C
~~~

## 20. Lỗi tối ưu thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chỉ tăng partition count | Tăng scheduling và shuffle overhead | Đo task size và worker capacity |
| Dùng round-robin trước keyed aggregation | Cùng key bị phân tán, cần shuffle lại | Partition theo key tại ranh giới cần group |
| Hash partitioning nhưng vẫn có hot key | Key nóng vẫn vào một partition | Partial combine, salting hoặc skew join |
| GroupByKey để tính sum | Gom nhiều value, tăng memory/shuffle | Combine/aggregate có merge |
| Repartition nhiều lần | Tạo nhiều shuffle không cần thiết | Tái sử dụng partitioning tương thích |
| Broadcast bảng quá lớn | Worker OOM hoặc network cost cao | Đo kích thước sau serialization |
| Salt theo key | Mọi record cùng key vẫn chung salt | Salt theo event ID hoặc trường phân phối |
| Salt cả hai phía join độc lập | Mất các cặp cần match | Replicate hoặc dùng skew join algorithm đúng |
| Salting stateful key | Chia state và phá thứ tự | Giữ ownership hoặc merge state có semantics |
| Chỉ xem record count | Bỏ qua payload/compute skew | Đo byte, duration, spill và CPU |
| Tối ưu trước khi có baseline | Không biết thay đổi có hiệu quả không | Đo trước/sau cùng workload |
| Tin adaptive optimization tự giải quyết hết | Skew hoặc state semantics vẫn tồn tại | Kiểm tra execution plan và metric |

## 21. Bài tập thực hành

Một nền tảng thương mại điện tử xử lý 500 triệu OrderEvent mỗi ngày. 5% cửa hàng lớn tạo ra 70% event. Pipeline:
1. Parse và validate event.
2. Join với bảng thông tin cửa hàng.
3. Tính tổng amount theo storeId và cửa sổ một phút.
4. Ghi kết quả vào sink.

Hiện tại một số task cuối stage join và aggregate chạy lâu gấp nhiều lần p50; shuffle spill tăng cao.

Yêu cầu:

1. Xác định key nào có thể gây skew ở join và aggregate.
2. Đề xuất metric để tìm top-K hot key và partition lệch tải.
3. Giải thích vì sao tăng worker count chưa chắc giải quyết hot key.
4. Chọn hash/range partitioning cho từng bước và giải thích.
5. Xác định transform nào có wide dependency và có khả năng shuffle.
6. Đề xuất filter/projection nào có thể đẩy lên trước join.
7. Xác định có thể dùng broadcast join cho bảng cửa hàng hay không; cần đo gì?
8. Thiết kế partial aggregation trước shuffle nếu nghiệp vụ cho phép.
9. Áp dụng salting cho storeId nóng và chọn eventId làm salt source.
10. Chọn fanout theo metric nào và đánh giá chi phí merge cuối.
11. Nếu join có hai phía đều lớn, giải thích vì sao không salt độc lập cả hai phía.
12. Kiểm tra window, late event, trigger và ordering sau khi salting.
13. So sánh baseline với phiên bản tối ưu bằng shuffle bytes, spill, p95/max task duration.
14. Đề xuất rollout và rollback nếu sink hoặc memory có regression.

### Gợi ý đối chiếu

- Store lớn có thể là hot key ở cả join và aggregate; bảng dimension nhỏ có thể broadcast nếu kích thước sau serialization phù hợp memory.
- Đếm record, byte và duration theo partition/key; xem max/median và shuffle spill.
- Tăng worker không chia được một key vẫn bị giữ trong một partition.
- Filter/projection sớm giúp giảm byte shuffle nhưng phải giữ semantics của join.
- Combine/partial aggregation phù hợp với sum nếu accumulator merge đúng.
- Salt theo eventId để chia event cùng store thành nhiều shard; merge partial theo storeId và window.
- Với join, nếu chỉ salt phía lớn thì replicate row phía nhỏ cho các salt; hai phía lớn cần skew-aware strategy bảo toàn mọi match.
- Kiểm tra allowed lateness và pane/update semantics khi aggregate theo window.
- Benchmark cùng input snapshot và worker configuration; theo dõi cả output correctness và resource cost.

## 22. Ghi nhớ

- Partitioning quyết định dữ liệu được phân phối ra sao; số partition không đồng nghĩa số worker.
- Hash partitioning phù hợp với keyed aggregation/join nhưng không tự chia một hot key.
- Range partitioning hỗ trợ range operation nhưng boundary có thể tạo skew.
- Narrow dependency thường giữ locality; wide dependency thường cần trao đổi dữ liệu.
- Shuffle tốn serialization, network, disk spill, memory, merge và scheduling.
- Filter/projection sớm, partial combine, co-partitioning và broadcast có thể giảm shuffle.
- Dùng Combine khi aggregate có thể merge; GroupByKey khi thật sự cần toàn bộ values.
- Data skew phải được đo bằng record, byte, task duration, spill và key distribution.
- Salting chia hot key thành các shard rồi merge partial result về key gốc.
- Join salting phải bảo toàn mọi cặp match; không salt độc lập hai phía.
- Stateful processing, ordering, window và timer có thể khiến salting không an toàn.
- Adaptive skew handling phụ thuộc runner; luôn kiểm tra execution plan và metrics.
- Đo baseline và benchmark cùng workload trước khi kết luận tối ưu thành công.

Khi tối ưu một dataflow pipeline, hãy xác định **dữ liệu cần được đặt cùng nhau ở đâu, ranh giới nào thực sự cần shuffle và key nào khiến một partition phải làm quá nhiều việc**. Chọn partitioning theo semantics, giảm lượng dữ liệu di chuyển và chỉ chia hot key khi phép toán có thể merge đúng sẽ cải thiện throughput mà vẫn giữ tính đúng đắn của pipeline.
