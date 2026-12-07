# Phân vùng theo khóa, chia đều và phát đến mọi phân vùng

## 1. Vì sao dataflow phân tán cần chiến lược định tuyến?

Trong **Dataflow Programming**, một operator có thể được chạy trên nhiều worker để xử lý dữ liệu song song. Khi dữ liệu đi từ operator này sang operator khác, runtime phải quyết định mỗi record được gửi tới worker hoặc partition nào. Quyết định đó ảnh hưởng trực tiếp tới tính đúng đắn của state, thứ tự xử lý, mức cân bằng tải và lượng dữ liệu phải truyền qua mạng.

Ví dụ, một pipeline xử lý đơn hàng có thể:

- Nhận các sự kiện đơn hàng từ nhiều tenant.
- Tính tổng doanh thu theo khách hàng.
- Ghi kết quả tới các partition lưu trữ.

Nếu mọi event của cùng một khách hàng phải cập nhật cùng một state, chúng cần được định tuyến về cùng partition. Nếu mỗi record là một tác vụ độc lập, ta có thể phân phối luân phiên để chia đều số lượng. Nếu một worker cần bản sao của bảng cấu hình nhỏ để xử lý cục bộ, ta có thể phát bản ghi cấu hình tới mọi partition.

Ba chiến lược phổ biến là:

1. **Partition theo khóa (key partitioning):** các record có cùng key được đưa tới cùng partition.
2. **Chia đều (round-robin/rebalance):** lần lượt phân phối record sang các partition để cân bằng số lượng.
3. **Phát tới mọi partition (broadcast):** mỗi record được nhân bản tới tất cả partition đích.

```mermaid
flowchart TB
    S["Source records"] --> R{"Routing strategy"}
    R -->|"Key partitioning"| K["Hash by key"]
    R -->|"Round-robin"| RR["Next partition"]
    R -->|"Broadcast"| BC["Copy to all partitions"]
    K --> P0["Partition 0"]
    K --> P1["Partition 1"]
    K --> P2["Partition 2"]
    RR --> P0
    RR --> P1
    RR --> P2
    BC --> P0
    BC --> P1
    BC --> P2
```

Không có chiến lược nào tốt nhất trong mọi trường hợp. Key partitioning ưu tiên affinity và state locality; round-robin ưu tiên phân phối đều số record; broadcast ưu tiên để mọi worker nhìn thấy cùng dữ liệu. Chọn sai chiến lược có thể gây sai kết quả, mất thứ tự hoặc làm lưu lượng mạng tăng theo số partition.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Record/event** | Một phần tử dữ liệu đi qua graph. |
| **Key** | Giá trị định danh nhóm logic mà record thuộc về, ví dụ tenant hoặc account. |
| **Partition** | Đơn vị dữ liệu logic được định tuyến, lưu trữ hoặc xử lý độc lập. |
| **Subtask/worker** | Tiến trình hoặc task thực thi một phần operator. |
| **Partitioner/router** | Thành phần quyết định record đi tới partition nào. |
| **Exchange/shuffle** | Ranh giới truyền dữ liệu giữa các task, có thể qua mạng. |
| **Parallelism** | Số task có thể thực thi đồng thời cho một operator. |
| **Fan-out** | Một record được gửi tới nhiều đích. |
| **Skew** | Tải hoặc số record phân bố không đều giữa partition. |

Partition và worker không nhất thiết là một. Một worker có thể sở hữu nhiều partition; partition có thể được chuyển sang worker khác khi rescale. Partition là đơn vị logic để phân phối dữ liệu và state, còn worker là đơn vị tài nguyên đang thực thi.

### 2.1. Định tuyến là một phần của hợp đồng dữ liệu

Một router không chỉ quyết định vị trí xử lý. Nó còn ảnh hưởng:

- Những record nào có thể truy cập cùng state.
- Record cùng key có thể được xử lý tuần tự hay không.
- Một record tạo một hay nhiều bản sao.
- Downstream có cần merge hoặc deduplicate không.
- Khi thêm worker, dữ liệu và state được chuyển đi thế nào.

Vì vậy, thay đổi partitioner hoặc số partition có thể là thay đổi semantics của pipeline, không đơn thuần là thay đổi cấu hình hiệu năng.

## 3. Partition theo khóa (key partitioning)

Key partitioning đưa tất cả record có cùng key tới cùng một partition trong một mapping cụ thể. Một cách triển khai phổ biến là lấy hash của key rồi ánh xạ vào số partition:

\[
partition(k)=\operatorname{floorMod}(hash(k),P)
\]

Trong đó:

- **k** là partition key.
- **hash(k)** là hàm hash đã được thống nhất.
- **P** là tổng số partition.
- **floorMod** cho kết quả nằm trong khoảng **0..P-1** kể cả khi hash âm.

Ví dụ:

```text
partition = floorMod(hash(tenantId + ":" + customerId), 8)

customer-A -> partition 3
customer-B -> partition 6
customer-A -> partition 3
customer-C -> partition 1
```

Hai record của **customer-A** luôn tới partition 3 trong cùng một mapping, nhờ đó chúng có thể cập nhật cùng keyed state. Các key khác có thể được xử lý song song trên partition khác.

### 3.1. Khi nào dùng key partitioning?

- Tính tổng, đếm hoặc cập nhật state theo customer/account/device.
- Xử lý chuỗi sự kiện cần giữ thứ tự theo một entity.
- Join hai stream theo cùng business key.
- Phân phối dữ liệu tới shard database theo khóa.
- Duy trì cache hoặc state cục bộ theo key.

### 3.2. Chọn partition key đúng

Partition key phải phản ánh phạm vi state và invariant nghiệp vụ. Nếu một hệ thống đa tenant chỉ dùng **customerId** trong khi ID có thể trùng giữa tenant, dữ liệu có thể bị trộn. Khóa ghép **(tenantId, customerId)** khi đó an toàn hơn.

Không nên chọn một trường có giá trị giống nhau cho hầu hết record. Nếu mọi event đều dùng key **GLOBAL**, tất cả record sẽ dồn vào một partition và không tận dụng được parallelism.

Một key tốt thường:

- Ổn định trong vòng đời state.
- Có phân bố đủ đa dạng.
- Được chuẩn hóa giống nhau ở mọi producer.
- Có semantics rõ ràng với tenant và phạm vi nghiệp vụ.
- Không chứa dữ liệu nhạy cảm không cần thiết trong routing/log.

### 3.3. Hash partitioning không giữ thứ tự toàn cục

Key partitioning có thể giữ affinity cho cùng key. Nếu source phát tuần tự, partition queue FIFO và một owner xử lý tuần tự, thứ tự nhận của các event cùng key có thể được giữ. Nhưng nó không tự bảo đảm:

- Thứ tự event time khi event đến sai thứ tự.
- Thứ tự giữa nhiều producer đồng thời.
- Thứ tự giữa các key khác nhau.
- Global order trên toàn graph.

Nếu nghiệp vụ cần thứ tự theo sequence number hoặc event time, phải có sequence/reorder logic riêng. Hashing chỉ quyết định nơi xử lý.

## 4. Chia đều bằng round-robin (rebalance)

Round-robin phân phối record lần lượt theo vòng:

```text
Partition count = 3

Record 1 -> P0
Record 2 -> P1
Record 3 -> P2
Record 4 -> P0
Record 5 -> P1
Record 6 -> P2
...
```

Nếu một router duy nhất phát tuần tự và các partition luôn sẵn sàng nhận, số record giữa các partition chênh nhau tối đa một record tại mọi prefix của chuỗi phân phối. Với nhiều producer đồng thời, một bộ đếm atomic có thể cấp lượt duy nhất, nhưng thứ tự hoàn tất xử lý ở downstream vẫn có thể khác thứ tự cấp lượt.

### 4.1. Khi nào dùng round-robin?

- Record có thể xử lý độc lập, không cần state cục bộ theo key.
- Muốn chia đều số record giữa các worker.
- Muốn tránh một partition nhận liên tục dữ liệu từ một source đơn.
- Muốn phân phối công việc stateless trước bước xử lý tốn CPU.
- Muốn rebalance dữ liệu sau khi một upstream operator có phân bố lệch.

### 4.2. Chia đều số record không có nghĩa chia đều chi phí

Giả sử 3 partition nhận lần lượt 100 record mỗi partition. Nếu record của P0 cần 1 ms, P1 cần 10 ms và P2 cần 100 ms, số lượng bằng nhau nhưng thời gian xử lý rất khác nhau.

Round-robin cân bằng **số lần phân phối**, không đo:

- Kích thước byte của record.
- Thời gian CPU của từng record.
- Số lần truy cập I/O.
- Số lượng output mà record tạo ra.
- Trạng thái hoặc tài nguyên mà record cần.

Nếu chi phí xử lý biến thiên lớn, có thể cân nhắc weighted round-robin, least-loaded scheduling hoặc work stealing. Các cách này cần quan sát tải và có thể làm mất tính xác định của vị trí record.

### 4.3. Round-robin làm mất key affinity

Hai event cùng **customerId** có thể được gửi tới hai partition khác nhau. Vì vậy, round-robin không phù hợp để cập nhật keyed state trực tiếp nếu không có bước đồng bộ hoặc regroup theo key.

Một pipeline có thể round-robin ở giai đoạn stateless, sau đó shuffle theo key trước khi aggregate:

```mermaid
flowchart LR
    S["Source"] --> RR["Round-robin"]
    RR --> W["Stateless parse / validate"]
    W --> H["Shuffle by customerId"]
    H --> A["Keyed aggregate"]
```

## 5. Broadcast: phát bản ghi tới mọi partition

Broadcast tạo một bản sao logic của record cho từng partition đích. Nếu có **P** partition, một record đầu vào tạo **P** bản giao nhận:

\[
fanout(record)=P
\]

```mermaid
flowchart TB
    E["One config/event"] --> B["Broadcast"]
    B --> P0["Partition 0"]
    B --> P1["Partition 1"]
    B --> P2["Partition 2"]
    B --> P3["Partition 3"]
```

Broadcast hữu ích khi mọi worker cần cùng một dữ liệu để xử lý cục bộ:

- Bảng tham chiếu nhỏ hoặc danh mục mã.
- Cấu hình mới cần áp dụng cho mọi partition.
- Danh sách luật hoặc feature flags.
- Control event như bắt đầu/kết thúc epoch.
- Dữ liệu dimension nhỏ dùng trong broadcast join.

### 5.1. Broadcast join

Giả sử stream giao dịch rất lớn được partition theo **productId**, còn bảng sản phẩm tương đối nhỏ. Ta có thể broadcast bản cập nhật bảng sản phẩm tới mọi worker. Mỗi worker giữ bản tra cứu cục bộ rồi join các giao dịch thuộc partition của mình mà không phải shuffle toàn bộ giao dịch qua mạng.

```mermaid
flowchart LR
    F["Large fact stream"] --> K["Partition by productId"]
    K --> P0["Worker 0"]
    K --> P1["Worker 1"]
    D["Small dimension table"] --> B["Broadcast updates"]
    B --> P0
    B --> P1
    P0 --> J0["Local join"]
    P1 --> J1["Local join"]
```

Lợi ích là tránh shuffle dữ liệu lớn. Đổi lại, mỗi worker phải giữ bản sao dimension state; cập nhật dimension phải có version và thứ tự áp dụng nhất quán.

### 5.2. Broadcast không phải multicast miễn phí

Broadcast tạo thêm traffic và state:

- Mỗi input record có thể tạo P lần gửi.
- Một payload lớn được nhân bản tới mọi worker.
- Worker chậm có thể giữ backlog riêng.
- Nếu mỗi worker phát output cho mỗi bản copy, downstream có thể nhận P kết quả giống nhau.
- Bản sao cấu hình cũ và mới có thể cùng tồn tại nếu không quản lý version.

Vì vậy, broadcast thường phù hợp với dữ liệu nhỏ, ít thay đổi hoặc có cơ chế versioning rõ. Không nên broadcast một stream dữ liệu lớn chỉ để tránh thiết kế partition key.

### 5.3. Broadcast state cần quản lý version

Một worker có thể nhận event giao dịch trước khi nhận bản cập nhật dimension mới, trong khi worker khác đã nhận bản cập nhật đó. Nếu kết quả cần nhất quán theo cùng một phiên bản tham chiếu, event cần mang version hoặc runtime phải có barrier/epoch để đồng bộ cập nhật.

Ví dụ:

```text
dimension version 12 -> broadcast
transaction T1 requires dimension version >= 12
worker 0 has version 12 -> can process T1
worker 1 has version 11 -> must wait or route by policy
```

Broadcast bảo đảm phát tới mọi đích theo topology, nhưng không tự bảo đảm mọi đích đã áp dụng bản cập nhật trước khi xử lý event tiếp theo.

## 6. So sánh ba chiến lược

| Tiêu chí | Key partitioning | Round-robin | Broadcast |
| --- | --- | --- | --- |
| Mục tiêu | Giữ record cùng key ở cùng partition. | Chia lượt phân phối tương đối đều. | Mọi partition đều nhận mỗi record. |
| Số bản giao nhận | Thường 1. | 1. | P. |
| Key affinity | Có. | Không. | Mọi partition đều thấy record. |
| Per-key state | Phù hợp với single-owner. | Cần regroup/đồng bộ bổ sung. | Mỗi partition có bản state riêng. |
| Cân bằng số record | Phụ thuộc phân bố key. | Tốt theo lượt phân phối. | Mọi partition nhận cùng số record. |
| Hot key | Có thể tạo skew. | Có thể chia đều nhưng phá key affinity. | Mọi partition cùng chịu tải record đó. |
| Network cost | Một lần exchange tới owner. | Một lần exchange tới partition được chọn. | Tăng theo số partition. |
| Ordering | Có thể giữ theo key nếu runtime hỗ trợ. | Không giữ per-key affinity. | Mỗi đích cần giữ thứ tự riêng. |
| Use case | Aggregate, keyed state, keyed join. | Stateless work, rebalance. | Config/reference nhỏ, broadcast join. |

### 6.1. Câu hỏi để chọn router

- Các record cùng key có cần đọc/ghi cùng state không? Chọn key partitioning.
- Record có độc lập và cần chia đều số lượng không? Chọn round-robin.
- Mỗi worker có cần nhận toàn bộ record để cập nhật bản sao cục bộ không? Chọn broadcast.

Nếu cần đồng thời nhiều thuộc tính, có thể ghép các bước: broadcast cấu hình, round-robin công việc stateless, rồi key partition trước bước aggregate.

## 7. Repartition, shuffle và các kiểu exchange trong graph

Trong một DAG, router thường nằm tại cạnh nối hai operator. Có thể phân biệt một số kiểu exchange:

| Exchange | Hành vi | Mục đích |
| --- | --- | --- |
| **Forward/local** | Giữ record trên đường nối tương ứng nếu topology cho phép. | Tránh network shuffle. |
| **Keyed/hash partition** | Định tuyến theo hash key. | Gom cùng key vào một owner. |
| **Rebalance/round-robin** | Phân phối luân phiên. | Cân bằng số record. |
| **Broadcast** | Gửi bản sao tới mọi downstream partition. | Nhân bản dữ liệu dùng chung. |
| **Global/gather** | Gửi tất cả record về một task. | Tổng hợp toàn cục hoặc sink đơn. |

```mermaid
flowchart TB
    S["Upstream operator"] --> F["Forward"]
    S --> H["Hash exchange"]
    S --> R["Rebalance"]
    S --> B["Broadcast"]
    S --> G["Global gather"]
    F --> D1["Corresponding downstream task"]
    H --> D2["Partition by key"]
    R --> D3["Round-robin tasks"]
    B --> D4["All downstream tasks"]
    G --> D5["Single downstream task"]
```

Mỗi exchange có chi phí và semantics riêng. Global gather có thể tạo bottleneck vì mọi record đi về một task. Broadcast có thể tạo fan-out lớn. Hash exchange có thể tạo skew nếu key không đều. Forward tiết kiệm mạng nhưng không tái cân bằng tải.

## 8. Hash function, modulo và tính ổn định của key

Một partitioner phân tán phải tạo ra cùng kết quả cho cùng key trong phạm vi mapping đã cam kết. Có một số lỗi thường gặp:

### 8.1. Hash âm

Trong Java, toán tử remainder có thể trả về số âm nếu toán hạng trái âm. Nếu dùng trực tiếp:

```java
int partition = key.hashCode() % partitionCount;
```

kết quả có thể âm và không phải partition ID hợp lệ. Dùng:

```java
int partition = Math.floorMod(key.hashCode(), partitionCount);
```

### 8.2. Hash của object không ổn định

Một object tùy chỉnh có thể dùng identity hash hoặc hash dựa trên trường mutable. Nếu cùng key được deserialize thành hai object khác nhau mà equality/hash không được định nghĩa đúng, routing có thể không nhất quán.

Nên dùng immutable key với equals/hashCode nhất quán hoặc serialize key theo một định dạng canonical rồi hash bytes đó.

### 8.3. Cross-language routing

Java, Python, JavaScript và các runtime khác có thể không dùng cùng thuật toán hash hoặc cùng cách serialize chuỗi. Nếu nhiều ngôn ngữ cùng định tuyến vào một partition space, cần quy định:

- Encoding (ví dụ UTF-8).
- Chuẩn hóa Unicode và chữ hoa/thường.
- Cấu trúc serialize key ghép.
- Hash algorithm và version.
- Quy tắc chuyển hash thành partition ID.

Không dùng hash mặc định của runtime nếu mapping phải ổn định giữa nhiều ngôn ngữ hoặc qua restart/version.

## 9. Skew và hot key

Hash partitioning chỉ phân phối tốt khi key có phân bố tương đối phù hợp và hash không bị lệch. Nếu một key chiếm phần lớn traffic, mọi record của key đó dồn vào một partition:

```mermaid
flowchart LR
    S["Events"] --> H["Hash by customerId"]
    H --> P0["P0: 80% traffic"]
    H --> P1["P1: 7%"]
    H --> P2["P2: 7%"]
    H --> P3["P3: 6%"]
```

Tăng worker không nhất thiết giải quyết được hot key vì key đó vẫn thuộc một owner. Các hướng xử lý:

- Tối ưu phép xử lý của key nóng.
- Tách công việc phụ thuộc key khỏi công việc độc lập.
- Local pre-aggregation rồi merge partial result.
- Salting key thành nhiều subkey nếu phép tính có thể kết hợp.
- Dùng shared atomic primitive nếu storage có semantics phù hợp.

### 9.1. Salting cho aggregate có thể merge

Ví dụ tổng số lượt xem có thể chia một key nóng thành nhiều shard:

```text
original key: video-7

video-7#0 -> partial count 120
video-7#1 -> partial count 150
video-7#2 -> partial count 110

final reduce: video-7 -> count 380
```

Cách này tăng parallelism cho bước partial aggregate nhưng cần một bước merge. Nó không phù hợp nếu mọi cập nhật phải kiểm tra invariant tuần tự như số dư tài khoản hoặc chuyển trạng thái đơn hàng.

### 9.2. Round-robin không phải cách chữa hot key phổ quát

Đưa record của key nóng sang các partition khác nhau có thể làm mất state locality và per-key ordering. Nếu downstream cần aggregate theo key, ta vẫn phải shuffle lại theo key hoặc dùng shared state đồng bộ. Khi đó có thể chỉ chuyển chi phí sang bước sau.

## 10. Thay đổi số partition và rescaling

Với hash modulo, mapping phụ thuộc vào P:

\[
partition(k)=floorMod(hash(k),P)
\]

Khi P thay đổi, nhiều key có thể chuyển partition. Ví dụ từ 4 lên 5 partition, phần lớn key có thể được ánh xạ sang ID khác. Nếu state vẫn nằm ở partition cũ nhưng event mới đi tới partition mới, state có thể bị chia đôi hoặc bắt đầu lại từ rỗng.

Các giải pháp:

- **Virtual partitions:** giữ số shard logic ổn định rồi thay đổi mapping shard sang worker.
- **Consistent hashing:** giảm số key phải di chuyển khi thêm/bớt node, nhưng vẫn cần migration cho các key đổi owner.
- **Rendezvous hashing:** chọn owner theo điểm số hash của key với các node; thường hạn chế remapping khi membership thay đổi.
- **State migration/checkpoint:** chuyển state và source position trước khi đổi routing.

Không có thuật toán hash nào tự di chuyển state. Hashing chỉ tính mapping; runtime vẫn phải chuyển ownership và đồng bộ offset/checkpoint.

### 10.1. Round-robin khi số partition thay đổi

Round-robin không cần tính hash key, nhưng khi thêm/bớt partition, chuỗi phân phối mới có chu kỳ khác. Điều này không gây vấn đề nếu record độc lập và không cần affinity. Nếu partition có state gắn với record/key, thay đổi vòng phân phối có thể làm thay đổi nơi xử lý và cần migration hoặc regroup.

### 10.2. Broadcast khi số partition thay đổi

Khi parallelism tăng, mỗi broadcast record phải được gửi tới nhiều đích hơn. Nếu dimension state cần khởi tạo cho worker mới, worker mới phải nhận snapshot/version hiện hành trước khi xử lý các fact event phụ thuộc vào nó.

## 11. Ordering, duplicate và delivery semantics

### 11.1. Ordering

Key partitioning có thể giữ thứ tự theo key nếu:

- Cùng key luôn tới cùng partition.
- Producer phát theo thứ tự cần bảo toàn.
- Exchange/queue giữ thứ tự trên đường truyền.
- Một owner xử lý tuần tự hoặc có sequencing rõ.

Round-robin có thể chia hai event cùng key sang hai partition nên không giữ per-key order. Broadcast gửi từng record tới mọi partition, nhưng cần bảo đảm mỗi đích nhận đúng thứ tự nếu các bản sao được dùng để cập nhật state.

### 11.2. Duplicate và retry

Khi network retry hoặc worker phục hồi, record có thể được giao lại. Broadcast làm số lần giao nhận vốn đã nhân theo P; retry có thể tạo thêm bản sao. Consumer cần event ID, sequence hoặc idempotent update nếu duplicate ảnh hưởng kết quả.

### 11.3. Exactly-once không đến từ router

Partitioner quyết định nơi gửi. Nó không tự bảo đảm record chỉ được xử lý đúng một lần. Exactly-once cần phối hợp source offset, state, checkpoint và sink transaction/idempotency trong phạm vi runtime hỗ trợ.

### 11.4. Broadcast và kết quả trùng

Nếu mọi partition nhận một event và mỗi partition phát kết quả về một sink chung, sink có thể nhận P kết quả tương tự. Đây có thể là hành vi đúng khi cần một bản xử lý trên mỗi partition; nếu chỉ cần một kết quả toàn cục, cần gather/deduplicate hoặc thiết kế broadcast state chỉ dùng để tra cứu chứ không phát output trùng.

## 12. Backpressure và queue ở ranh giới exchange

Mỗi exchange có thể có queue hoặc network buffer. Nếu downstream chậm:

- Key partitioning có thể làm queue của một partition nóng đầy trong khi partition khác rảnh.
- Round-robin có thể phân phối record mới sang partition còn chỗ nếu router có thông tin capacity; round-robin thuần không tự biết worker nào chậm.
- Broadcast có thể bị giới hạn bởi worker chậm nhất nếu nguồn phải chờ mọi đích xác nhận; hoặc các queue riêng có thể đầy độc lập và cần chính sách partial delivery.

Các giới hạn nên được xác định:

- Queue capacity theo record và byte.
- Số request/network buffer in-flight.
- Timeout gửi và timeout acknowledgement.
- Retry policy và dead-letter path.
- Chính sách khi một partition không sẵn sàng.

Với broadcast, phải quyết định một record chỉ được coi là đã phát thành công khi mọi partition nhận, khi quorum nhận hay khi mỗi partition có offset độc lập. Quyết định đó ảnh hưởng khả năng phục hồi và semantics dữ liệu.

## 13. Ví dụ Java 17: ba router cơ bản

Ví dụ sau cài đặt ba cách chọn partition:

- **byKey:** cùng key được ánh xạ ổn định tới một partition.
- **roundRobin:** mỗi lần gọi chọn partition tiếp theo.
- **broadcast:** trả về danh sách tất cả partition.

Mã **Java 17+**, lưu thành **PartitionRoutingDemo.java**:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

public final class PartitionRoutingDemo {
    record Event(
            String tenantId,
            String customerId,
            long sequence,
            String payload) {}

    static final class Router {
        private final int partitionCount;
        private final AtomicInteger cursor = new AtomicInteger();

        Router(int partitionCount) {
            if (partitionCount <= 0) {
                throw new IllegalArgumentException(
                        "partitionCount must be positive");
            }
            this.partitionCount = partitionCount;
        }

        int byKey(String key) {
            Objects.requireNonNull(key, "key");
            if (key.isBlank()) {
                throw new IllegalArgumentException("Blank key");
            }
            return Math.floorMod(key.hashCode(), partitionCount);
        }

        int roundRobin() {
            return Math.floorMod(
                    cursor.getAndIncrement(), partitionCount);
        }

        List<Integer> broadcast() {
            return IntStream.range(0, partitionCount)
                    .boxed()
                    .toList();
        }

        int partitionCount() {
            return partitionCount;
        }
    }

    public static void main(String[] args) {
        Router router = new Router(4);

        Event first = new Event(
                "tenant-1", "customer-A", 1, "order-created");
        Event second = new Event(
                "tenant-1", "customer-A", 2, "order-paid");

        String stateKey = first.tenantId() + ":" + first.customerId();
        int firstPartition = router.byKey(stateKey);
        int secondPartition = router.byKey(
                second.tenantId() + ":" + second.customerId());

        System.out.println("same key partitions = "
                + firstPartition + ", " + secondPartition);

        Map<Integer, Integer> counts = new HashMap<>();
        for (int i = 0; i < 10; i++) {
            int partition = router.roundRobin();
            counts.merge(partition, 1, Integer::sum);
        }
        System.out.println("round-robin counts = " + new TreeMap<>(counts));
        System.out.println("broadcast targets = " + router.broadcast());
        System.out.println("partition count = " + router.partitionCount());
    }
}
```

Một kết quả minh họa:

```text
same key partitions = 2, 2
round-robin counts = {0=3, 1=3, 2=2, 3=2}
broadcast targets = [0, 1, 2, 3]
partition count = 4
```

Partition ID của key phụ thuộc hash thực tế; ví dụ hai event cùng state key luôn cho cùng ID. Round-robin phân phối 10 record thành 3, 3, 2, 2; chênh lệch tối đa một record. Broadcast trả về cả bốn partition.

### 13.1. Những điều ví dụ chưa triển khai

- **String.hashCode()** phù hợp cho demo trong Java; hệ thống đa ngôn ngữ hoặc cần mapping lâu dài phải quy định canonical serialization và stable hash.
- Round-robin atomic cấp lượt trong một process; nhiều router độc lập sẽ có các cursor riêng và không tự tạo phân phối toàn cụm chính xác.
- Round-robin cân bằng số record, không cân bằng byte hoặc thời gian xử lý.
- Broadcast chỉ liệt kê đích; runtime thật phải gửi bản sao, quản lý retry, acknowledgement và backpressure.
- Ví dụ không chuyển state khi partition count thay đổi.

## 14. Ví dụ chọn chiến lược trong pipeline bán hàng

Một pipeline có thể kết hợp cả ba chiến lược:

```mermaid
flowchart TB
    S["Order events"] --> RR["Round-robin"]
    RR --> V["Parse / validate<br/>stateless"]
    V --> H["Partition by tenantId + customerId"]
    H --> A["Revenue aggregate<br/>keyed state"]
    C["Small tax/config updates"] --> B["Broadcast"]
    B --> A
    A --> O["Partitioned output"]
```

Giải thích:

1. Round-robin chia công việc parse/validate độc lập để tận dụng worker.
2. Trước khi cập nhật doanh thu, event được shuffle theo **(tenantId, customerId)** để mọi event cùng state key về một owner.
3. Bản cập nhật cấu hình thuế nhỏ được broadcast để mọi worker có thể tra cứu cục bộ.
4. Aggregate phát kết quả theo key tới output partition tương ứng.

Điểm cần chú ý là nếu tax/config update có version, aggregate phải biết event đơn hàng cần dùng version nào. Nếu mọi partition áp dụng config không cùng thời điểm, kết quả có thể khác nhau giữa worker.

## 15. Monitoring và đánh giá chất lượng phân phối

Để biết router có hoạt động đúng, cần quan sát phân bố record và chi phí trên từng partition:

| Metric | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Records per partition | Số record nhận được. | Một partition nhận quá nhiều hoặc quá ít. |
| Bytes per partition | Dung lượng dữ liệu. | Số record đều nhưng byte lệch lớn. |
| Processing time per partition | Thời gian xử lý. | Partition có latency cao kéo dài. |
| Queue depth/age | Backlog tại exchange/worker. | Queue tăng liên tục. |
| Key cardinality | Số key khác nhau trên partition. | Phân bố key lệch. |
| Top key event rate | Lưu lượng của key nóng. | Một key chiếm phần lớn traffic. |
| Broadcast fan-out | Số bản gửi trên mỗi record. | Traffic tăng theo parallelism. |
| Broadcast lag/version | Mức cập nhật replica state. | Worker dùng version khác nhau. |
| Repartition/migration bytes | Dữ liệu phải chuyển khi rescale. | Rescale kéo dài hoặc gây spike mạng. |
| Retry/duplicate count | Số lần giao lại. | Delivery không ổn định hoặc sink lỗi. |

Một chỉ số cân bằng đơn giản là tỷ lệ:

\[
skew=\frac{\max(load_i)}{\operatorname{avg}(load_i)}
\]

Trong đó **load_i** có thể là số record, byte hoặc CPU time của partition i. Chọn đúng đại lượng cần cân bằng; skew theo record thấp không có nghĩa skew theo CPU thấp.

## 16. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng round-robin cho keyed state | Cùng key nằm ở nhiều worker, state bị chia hoặc race. | Shuffle theo key trước stateful operator. |
| Chọn key có cardinality thấp | Một vài partition nhận phần lớn traffic. | Chọn composite key hoặc xử lý hot key phù hợp semantics. |
| Dùng remainder trực tiếp với hash âm | Partition ID có thể âm. | Dùng Math.floorMod. |
| Dùng hash mặc định khác nhau giữa runtime | Cùng key tới partition khác nhau. | Canonical serialization và stable hash có version. |
| Nghĩ round-robin cân bằng CPU | Record nặng vẫn làm worker chậm. | Cân bằng theo cost/byte hoặc least-loaded policy. |
| Broadcast dữ liệu lớn, liên tục | Network và state tăng theo số partition. | Partition theo key hoặc broadcast snapshot nhỏ/versioned. |
| Không version broadcast state | Worker xử lý bằng cấu hình khác nhau. | Version, barrier hoặc event-time effective version. |
| Thay partition count nhưng không migrate state | Event mới tới partition chưa có state. | Checkpoint, state migration và routing cutover. |
| Giả định router bảo đảm exactly-once | Retry có thể tạo duplicate. | Event ID, idempotency và transaction/checkpoint. |
| Không giới hạn queue exchange | Backlog và memory tăng không giới hạn. | Bounded queue, backpressure và overflow policy. |
| Broadcast output về sink mà không deduplicate | Một event tạo nhiều kết quả trùng. | Xác định fan-out semantics và khóa output. |

## 17. Quy trình chọn và triển khai partition strategy

### Bước 1 — Xác định semantics của operator đích

Operator cần state theo key, xử lý độc lập từng record hay cần mọi worker thấy cùng dữ liệu? Đây là câu hỏi quyết định router.

### Bước 2 — Xác định key và invariant

Nếu stateful theo key, định nghĩa key đầy đủ, chuẩn hóa và phạm vi tenant. Nêu rõ thứ tự cần giữ và liệu có hot key.

### Bước 3 — Chọn chiến lược định tuyến

- Keyed/hash cho state locality và keyed join.
- Round-robin/rebalance cho công việc stateless cần chia lượt.
- Broadcast cho dữ liệu nhỏ cần có trên mọi worker.
- Có thể kết hợp nhiều exchange trong một graph.

### Bước 4 — Chọn số partition và hash contract

Xác định partition count, thuật toán hash, key serialization và version. Nếu cần rescale, cân nhắc virtual partition hoặc consistent/rendezvous hashing cùng state migration.

### Bước 5 — Xác định ordering và delivery

Quy định per-key order, duplicate, retry, broadcast acknowledgement và output semantics. Không dựa vào thứ tự scheduler nếu nghiệp vụ cần sequence rõ ràng.

### Bước 6 — Giới hạn tài nguyên

Đặt network buffer, queue capacity, broadcast fan-out, state size và concurrency. Xác định backpressure/reject/spill khi một partition chậm.

### Bước 7 — Kiểm thử phân bố

Thử key uniform, key skew, một hot key, payload size không đều, broadcast update và thay đổi số worker. Đo record, byte, CPU, queue age và migration time.

### Bước 8 — Kiểm thử rescale và recovery

Khởi động lại worker giữa lúc chuyển partition, replay record và kiểm tra state không mất/nhân đôi. Với broadcast state, xác minh worker mới nhận đúng version trước khi xử lý event phụ thuộc.

## 18. Bài tập tự đánh giá

**Bài A — Chọn router.** Một pipeline tính số dư theo accountId. Các giao dịch của cùng tài khoản phải được áp dụng theo thứ tự. Nên dùng chiến lược nào?

**Gợi ý:** Key partitioning theo account key, kèm quy tắc ordering/sequence và single-writer cho mỗi key hoặc partition.

**Bài B — Chia đều.** Có 10.000 record độc lập và 4 partition. Round-robin phân phối số lượng như thế nào nếu không có lỗi gửi?

**Gợi ý:** Mỗi partition nhận 2.500 record. Với tổng số không chia hết cho 4, số record giữa các partition chênh tối đa một.

**Bài C — Broadcast.** Một record cấu hình được broadcast tới 12 partition. Có bao nhiêu lần giao nhận logic? Điều gì xảy ra nếu mỗi partition phát cùng một output về sink chung?

**Gợi ý:** 12 lần giao nhận logic. Sink có thể nhận 12 bản output tương tự; cần định nghĩa semantics hoặc deduplicate/gather.

**Bài D — Hot key.** 60% event có cùng key. Vì sao tăng worker không làm partition của key đó nhanh hơn? Có thể dùng salting trong trường hợp nào?

**Gợi ý:** Key partitioning vẫn định tuyến key đó tới một owner. Salting phù hợp với partial aggregate có phép merge hợp lệ, như sum/count; không phù hợp với state cần invariant tuần tự.

**Bài E — Hash âm.** Vì sao key.hashCode() % 8 có thể trả partition âm? Sửa thế nào trong Java?

**Gợi ý:** Java remainder giữ dấu của toán hạng trái. Dùng Math.floorMod(key.hashCode(), 8).

**Bài F — Rescale.** Mapping hash modulo 4 đổi thành modulo 5. Có thể chỉ cập nhật cấu hình rồi tiếp tục không?

**Gợi ý:** Không nếu partition có state. Nhiều key đổi partition; cần migration/checkpoint và routing cutover.

**Bài G — Broadcast dimension.** Bảng sản phẩm nhỏ được broadcast nhưng worker cập nhật ở thời điểm khác nhau. Vì sao kết quả join có thể khác? Nêu cách kiểm soát.

**Gợi ý:** Worker có thể dùng dimension version khác nhau. Dùng version/effective time và barrier hoặc yêu cầu event đợi phiên bản phù hợp.

## 19. Ghi nhớ

**Key partitioning** đưa cùng key tới cùng partition để giữ state locality và hỗ trợ ordering theo key khi runtime bảo đảm. **Round-robin** chia lượt record để cân bằng số lượng nhưng không bảo đảm cân bằng chi phí và không giữ key affinity. **Broadcast** nhân bản record tới mọi partition, hữu ích cho dữ liệu dùng chung nhỏ nhưng làm traffic và state tăng theo số đích.

Trong một dataflow phân tán, có thể kết hợp ba chiến lược: round-robin cho bước stateless, key partitioning trước stateful operator và broadcast cho reference/configuration. Cần thiết kế cùng với hash contract, ordering, duplicate, backpressure, hot key và state migration khi rescale.
