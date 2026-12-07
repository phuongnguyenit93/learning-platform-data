# Chia toán tử thành nhiều bản thực thi song song

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt toán tử logic, bản thực thi song song (subtask), task, worker và tiến trình chạy.
- Giải thích operator parallelism và cách một toán tử được chia thành nhiều bản thực thi cùng xử lý dữ liệu.
- Chọn chiến lược phân phối dữ liệu như forward, round-robin/rebalance, broadcast và key-based partitioning.
- Thiết kế source parallelism, downstream parallelism và các điểm trao đổi dữ liệu giữa toán tử.
- Bảo đảm các record cùng key đi đến đúng partition khi xử lý keyed state.
- Phân tích thứ tự xử lý, data skew, hot key, bottleneck và giới hạn tăng tốc.
- Hiểu việc thay đổi parallelism ảnh hưởng đến partition, state, checkpoint và quá trình rescaling như thế nào.
- Hiện thực một ví dụ Java 17 chia record theo key cho nhiều worker và tổng hợp kết quả.

Trong **Dataflow Programming**, một pipeline được biểu diễn bằng các toán tử nối với nhau qua luồng dữ liệu. Khi dữ liệu tăng, một toán tử đơn lẻ có thể không xử lý kịp tốc độ đầu vào. Một cách mở rộng là tạo nhiều bản thực thi của cùng toán tử để chúng xử lý các phần dữ liệu khác nhau đồng thời. Cách tổ chức này gọi là **operator parallelism**.

Ví dụ, pipeline nhận giao dịch, chuẩn hóa, tính tổng theo tài khoản và ghi kết quả. Nếu chỉ có một bản chuẩn hóa, mọi giao dịch phải đi qua cùng một worker. Nếu có bốn bản chuẩn hóa, dữ liệu có thể được phân phối cho bốn subtask. Tuy nhiên, việc tăng số bản thực thi chỉ hữu ích khi dữ liệu được chia đúng, tài nguyên đủ và trạng thái của mỗi subtask được quản lý nhất quán.

## 1. Từ toán tử logic đến nhiều bản thực thi

Một toán tử trong sơ đồ logic mô tả phép biến đổi, chẳng hạn map, filter, aggregate hoặc join. Khi triển khai, runtime có thể tạo một hoặc nhiều subtask để thực hiện cùng logic đó.

```mermaid
flowchart LR
    SRC["Source"] --> MAP["Normalize"]
    MAP --> AGG["Aggregate"]
    AGG --> SINK["Sink"]
```

Nếu Normalize có parallelism bằng 4, đồ thị thực thi có thể được triển khai như sau:

```mermaid
flowchart LR
    SRC["Source partitions"] --> M1["Normalize 0"]
    SRC --> M2["Normalize 1"]
    SRC --> M3["Normalize 2"]
    SRC --> M4["Normalize 3"]
    M1 --> AGG["Downstream exchange"]
    M2 --> AGG
    M3 --> AGG
    M4 --> AGG
    AGG --> SINK["Sink"]
```

Bốn bản Normalize thực hiện cùng một phép biến đổi nhưng xử lý các record khác nhau. Chúng không nhất thiết chạy trên bốn máy khác nhau: runtime có thể đặt nhiều subtask trên cùng một tiến trình hoặc phân bố chúng trên nhiều worker host.

### 1.1. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Logical operator** | Phép xử lý trong dataflow, ví dụ Normalize hoặc Aggregate |
| **Parallelism** | Số bản thực thi logic của toán tử |
| **Subtask** | Một bản thực thi cụ thể của toán tử, xử lý một phần dữ liệu |
| **Task** | Đơn vị thực thi do runtime lập lịch; cách gom operator vào task phụ thuộc engine |
| **Worker / task slot** | Năng lực thực thi được cấp cho task hoặc subtask |
| **Process / container** | Tiến trình hoặc môi trường chạy một hay nhiều worker |
| **Operator chain** | Nhóm toán tử có thể được runtime nối/chạy cùng nhau để giảm trao đổi dữ liệu |

Tên gọi và cách đóng gói cụ thể khác nhau giữa các framework. Không nên mặc định một subtask luôn tương ứng một process, một container hoặc một máy.

### 1.2. Parallelism degree

Gọi P là parallelism degree của toán tử. Khi P = 1, toán tử có một bản thực thi. Khi P = 4, runtime tạo bốn subtask có thể xử lý đồng thời nếu có đủ worker và dữ liệu.

Parallelism là cấu hình số bản thực thi, không phải cam kết rằng hệ thống sẽ nhanh gấp P lần. Hiệu quả còn phụ thuộc:

- Khả năng chia dữ liệu thành các phần độc lập.
- Chi phí trao đổi dữ liệu giữa các subtask.
- Mức độ cân bằng giữa các partition.
- Năng lực CPU, memory, network, disk hoặc GPU.
- Phần công việc tuần tự và bottleneck ở source/sink.

## 2. Phân phối dữ liệu giữa các subtask

Khi một toán tử upstream có P bản thực thi và toán tử downstream có Q bản thực thi, runtime cần một quy tắc xác định record từ upstream nào sẽ đến downstream nào. Quy tắc này gọi là **partitioning** hoặc **data exchange strategy**.

```mermaid
flowchart TD
    UP["Upstream subtasks"] --> EX["Partitioning / exchange"]
    EX --> D0["Downstream 0"]
    EX --> D1["Downstream 1"]
    EX --> D2["Downstream 2"]
```

### 2.1. Forward / point-to-point

Forward chuyển dữ liệu từ một upstream subtask đến downstream subtask tương ứng theo topology đã xác định. Nó thường phù hợp khi hai toán tử có parallelism tương thích và mỗi partition có thể tiếp tục trên cùng nhánh.

Ưu điểm:

- Ít chi phí routing và network.
- Có thể giữ locality và giảm serialization.
- Phù hợp với các bước liên tiếp xử lý cùng partition.

Giới hạn:

- Không tự cân bằng tải giữa các downstream.
- Có thể không phù hợp khi parallelism hai đầu khác nhau hoặc cần phân phối lại key.
- Một upstream subtask chậm có thể làm nhánh tương ứng chậm theo.

### 2.2. Rebalance / round-robin

Rebalance phân phối record luân phiên hoặc theo cơ chế cân bằng tương tự đến các downstream subtask:

```text
record 1 -> downstream 0
record 2 -> downstream 1
record 3 -> downstream 2
record 4 -> downstream 0
record 5 -> downstream 1
```

Phù hợp khi các record độc lập, không cần giữ cùng key ở một subtask và mục tiêu là chia đều số record. Rebalance có thể làm tăng network traffic và không bảo đảm cân bằng thời gian xử lý nếu record có cost rất khác nhau.

### 2.3. Key-based partitioning

Key-based partitioning định tuyến record theo key, thường bằng hash:

\[
partition(key)=floorMod(hash(key),P)
\]

Mọi record có cùng key sẽ đi đến cùng partition nếu hash function, serialization và parallelism mapping nhất quán.

```mermaid
flowchart LR
    EVENTS["Events"] --> HASH["Hash by accountId"]
    HASH --> P0["Partition 0"]
    HASH --> P1["Partition 1"]
    HASH --> P2["Partition 2"]
    P0 --> A0["State for assigned keys"]
    P1 --> A1["State for assigned keys"]
    P2 --> A2["State for assigned keys"]
```

Ví dụ, các giao dịch có accountId là account-17 đều được gửi đến cùng subtask. Subtask đó có thể giữ state tổng tiền của account-17 mà không cần khóa phân tán giữa các worker.

Key-based partitioning phù hợp với:

- Aggregate theo customerId/accountId.
- Join hai stream theo cùng key.
- Stateful processing theo thiết bị hoặc người dùng.
- Giữ thứ tự tương đối của các event cùng key nếu exchange và operator bảo đảm điều đó.

### 2.4. Broadcast

Broadcast gửi mỗi record đến tất cả downstream subtasks. Nó phù hợp khi mỗi subtask cần cùng một cấu hình hoặc dữ liệu tham chiếu nhỏ để xử lý partition cục bộ.

Ví dụ một policy update cần đến mọi worker đang xử lý giao dịch. Broadcast làm tăng tổng lưu lượng theo số downstream subtask:

\[
traffic_{broadcast}\approx P_{downstream}\times inputTraffic
\]

Không nên broadcast một luồng dữ liệu lớn tùy tiện vì nó nhân bản network traffic và có thể làm mỗi worker giữ state trùng lặp.

### 2.5. Global / single destination

Global partitioning đưa toàn bộ record đến một downstream subtask duy nhất. Nó hữu ích cho một số bước cần xử lý tuần tự hoặc gom kết quả toàn cục, nhưng tạo điểm nghẽn và giới hạn throughput của stage đó.

### 2.6. So sánh chiến lược

| Chiến lược | Cách phân phối | Giữ cùng key ở một subtask? | Trường hợp phù hợp |
| --- | --- | --- | --- |
| Forward | Nhánh tương ứng | Không tự bảo đảm nếu topology thay đổi | Pipeline point-to-point |
| Rebalance | Luân phiên/cân bằng record | Không | Record độc lập, cân bằng tải |
| Key-based | Hash/partition theo key | Có, trong cùng mapping | Keyed state, aggregate, join |
| Broadcast | Mỗi record đến mọi subtask | Mỗi subtask nhận bản sao | Cấu hình hoặc reference data nhỏ |
| Global | Tất cả record đến một subtask | Tất cả key về cùng nơi | Bước tuần tự/toàn cục, dùng có kiểm soát |

Tên chiến lược ở đây mô tả semantics phổ biến. Một framework có thể đặt tên API hoặc giới hạn khác; cần kiểm tra hợp đồng của engine đang dùng.

## 3. Source và sink cũng có parallelism

Không chỉ toán tử ở giữa pipeline mới được chia nhỏ. Source và sink cũng có thể có nhiều bản thực thi.

### 3.1. Parallel source

Source parallelism phụ thuộc vào khả năng chia nguồn:

- File có thể chia thành nhiều split hoặc byte range.
- Message broker có thể chia theo partition.
- Database scan có thể chia theo range/key nếu truy vấn và snapshot hỗ trợ.
- API có thể chia theo shard, tenant hoặc cursor nếu dịch vụ cho phép.

Nếu nguồn chỉ có một partition hoặc chỉ cho phép một consumer active, tăng source parallelism lên 16 không tạo thêm 16 luồng đọc độc lập. Các subtask có thể rảnh hoặc tranh cùng một nguồn.

### 3.2. Parallel sink

Sink có thể ghi đồng thời vào nhiều partition, shard hoặc file output. Nhưng phải kiểm tra:

- Sink có hỗ trợ concurrent writes không?
- Có giới hạn connection hoặc quota không?
- Thứ tự ghi có quan trọng không?
- Nhiều subtask có thể ghi trùng key hoặc cùng file không?
- Commit/checkpoint có thể phối hợp nhiều writer không?

Một sink đơn luồng có thể trở thành bottleneck dù các operator trước đó được scale rất lớn.

### 3.3. Parallelism không đồng nghĩa với partition count

Số partition của nguồn và số subtask của operator có thể khác nhau. Ví dụ broker có 12 partition, operator có 6 subtask thì mỗi subtask có thể đọc nhiều partition; nếu operator có 24 subtask, một số subtask có thể không nhận partition hoặc engine phải dùng cơ chế split khác.

Khi thiết kế, cần phân biệt:

- Source partition/split: đơn vị dữ liệu mà nguồn có thể giao độc lập.
- Operator subtask: bản thực thi của phép xử lý.
- Key group/state partition: đơn vị phân phối state theo key.
- Sink partition: đơn vị đích để ghi kết quả.

## 4. Keyed state và tính nhất quán khi phân phối

Khi một operator lưu state theo key, mọi event cùng key cần được định tuyến nhất quán để state không bị chia thành nhiều bản độc lập ngoài ý muốn.

Ví dụ:

```text
account-17 -> subtask 2 -> balance state
account-42 -> subtask 0 -> balance state
account-17 -> subtask 2 -> balance state
```

Nếu record thứ ba của account-17 bị định tuyến sang subtask khác, state có thể bị tách và aggregate sai.

### 4.1. Yêu cầu của key partitioning

- Cùng một key phải tạo ra cùng partition trong cùng mapping.
- Hash function và serialization của key phải ổn định giữa worker.
- Các phiên bản ứng dụng phải hiểu cùng semantics key.
- Null key, key thiếu hoặc key không hợp lệ cần được xử lý rõ.
- Nếu key được chuẩn hóa, chuẩn hóa phải giống nhau trước khi partition.

Không nên dựa vào hash code mặc định của object tùy biến nếu nó phụ thuộc identity hoặc không ổn định qua process. Nên định nghĩa key bất biến và serialization/hash contract rõ ràng.

### 4.2. Key group và rescaling

Một số runtime không gán trực tiếp từng key vào subtask theo phép chia modulo đơn giản. Thay vào đó, runtime chia miền key thành các **key group** ổn định, rồi phân phối key group cho subtask. Khi parallelism thay đổi, key group có thể được chuyển sang subtask khác cùng với state tương ứng.

```mermaid
flowchart TD
    KEYS["Keys"] --> GROUPS["Stable key groups"]
    GROUPS --> OLD["Parallelism 2"]
    OLD --> A["Subtask 0: groups 0,1,2"]
    OLD --> B["Subtask 1: groups 3,4,5"]
    GROUPS --> NEW["Parallelism 3 after rescale"]
    NEW --> C["Subtask 0: groups 0,1"]
    NEW --> D["Subtask 1: groups 2,3"]
    NEW --> E["Subtask 2: groups 4,5"]
```

Đây là minh họa khái niệm. Mapping thực tế phụ thuộc engine và cách nó xác định key group. Lợi ích của key group là tách identity của state partition khỏi số worker hiện tại, giúp rescale mà không cần đổi key semantics.

### 4.3. Operator state và keyed state

- **Keyed state:** state được truy cập theo key, ví dụ tổng giao dịch của từng account.
- **Operator state:** state thuộc về một subtask, không nhất thiết được truy cập bằng key nghiệp vụ; ví dụ offset, danh sách file split đang xử lý hoặc metadata của writer.

Khi parallelism thay đổi, keyed state thường được phân phối lại theo key/key group. Operator state cần một chính sách như split, union hoặc redistribute; không thể mặc định cách chuyển giao giống keyed state.

## 5. Thứ tự xử lý và tính xác định

Chia một operator thành nhiều subtask làm thay đổi thứ tự hoàn tất toàn cục.

### 5.1. Thứ tự theo key và thứ tự toàn stream

Nếu các record cùng key được đưa vào cùng một subtask và subtask xử lý tuần tự, thứ tự của chúng có thể được giữ theo thứ tự nhận từ exchange. Tuy nhiên:

- Record của các key khác nhau có thể được xử lý đồng thời.
- Output từ nhiều subtask có thể xen kẽ theo thời điểm hoàn tất.
- Network, retry và scheduling có thể làm thay đổi thứ tự quan sát toàn cục.
- Key-based partitioning chỉ bảo đảm định tuyến theo key; không tự bảo đảm ordering nếu operator chạy nhiều callback đồng thời hoặc source phát sai thứ tự.

Nếu nghiệp vụ yêu cầu thứ tự toàn cục, cần một cơ chế sequencing/serialization rõ ràng. Đưa mọi record về một subtask có thể giữ thứ tự nhưng làm mất khả năng scale.

### 5.2. Deterministic và nondeterministic execution

Một phép tính thuần, độc lập giữa các partition thường cho kết quả logic giống nhau dù subtask hoàn tất theo thứ tự khác nhau. Nhưng các thao tác như cộng floating-point, cập nhật shared mutable state, lấy timestamp hiện tại hoặc gọi dịch vụ ngoài có thể làm kết quả phụ thuộc lịch thực thi.

Để tăng tính xác định:

- Tránh shared mutable state không được đồng bộ.
- Dùng key partitioning cho state theo key.
- Định nghĩa thứ tự merge nếu phép toán không giao hoán/kết hợp.
- Dùng decimal/fixed-point cho phép tính tiền cần độ chính xác thập phân.
- Gắn event ID/version và xử lý duplicate.

### 5.3. Parallel aggregate

Với phép tổng hợp có tính kết hợp và giao hoán như sum trên số nguyên không tràn, có thể tính partial aggregate ở từng subtask rồi merge:

\[
Total=\sum_{i=0}^{P-1}Partial_i
\]

Với floating-point, phép cộng không hoàn toàn kết hợp do làm tròn; thay đổi thứ tự merge có thể tạo sai khác nhỏ. Với phép toán không thể chia/merge an toàn, không thể chỉ tăng parallelism mà vẫn giữ nguyên semantics.

## 6. Data skew và hot key

Key partitioning giữ cùng key ở cùng subtask, nhưng có thể làm tải mất cân bằng. Nếu một key chiếm phần lớn lưu lượng, subtask sở hữu key đó trở thành bottleneck dù các subtask khác còn rảnh.

```mermaid
flowchart LR
    INPUT["Events"] --> PART["Hash partition by key"]
    PART --> P0["Subtask 0: 10%"]
    PART --> P1["Subtask 1: 12%"]
    PART --> P2["Subtask 2: 68% hot key"]
    PART --> P3["Subtask 3: 10%"]
```

### 6.1. Dấu hiệu skew

- Một subtask có records-in hoặc busy time cao hơn hẳn.
- Backpressure xuất hiện ở nhánh có hot key.
- Queue của một partition tăng trong khi các partition khác rỗng.
- Checkpoint bị kéo dài do một subtask chậm.
- CPU hoặc memory phân bố không đều giữa worker.

### 6.2. Biện pháp xử lý

**Salting key:** thêm một suffix phân tán cho hot key để chia công việc thành nhiều nhóm con, sau đó merge kết quả. Cách này phù hợp với aggregate có thể kết hợp.

**Two-stage aggregation:** tính partial aggregate theo (key, salt), rồi gom các partial result theo key gốc:

```text
Stage 1: (account-17, salt-0) -> partial sum
         (account-17, salt-1) -> partial sum
         (account-17, salt-2) -> partial sum

Stage 2: account-17 -> sum(all partial sums)
```

**Tách hot key:** định tuyến key nóng vào nhánh xử lý riêng với parallelism/capacity riêng.

**Giới hạn nguồn:** điều tiết producer hoặc quota cho key/tenant gây tải đột biến.

Không phải phép toán nào cũng có thể salting. Với state cần thứ tự tuyệt đối cho một key, chia key thành nhiều salt có thể phá semantics. Cần một bước merge hoặc sequencer bảo đảm đúng nghiệp vụ.

## 7. Tăng parallelism và giới hạn tăng tốc

Thêm subtask có thể tăng throughput đến khi một tài nguyên hoặc một phần tuần tự trở thành bottleneck.

### 7.1. Amdahl's Law

Nếu tỷ lệ công việc có thể song song là p và số worker là N, speedup lý tưởng bị giới hạn bởi:

\[
Speedup(N)=\frac{1}{(1-p)+\frac{p}{N}}
\]

Ví dụ 90% công việc có thể song song (p=0.9), còn 10% tuần tự:

- Với 4 worker, speedup lý tưởng khoảng 3,08 lần.
- Với 8 worker, speedup lý tưởng khoảng 4,71 lần.
- Khi worker tiến tới vô hạn, speedup vẫn không vượt 10 lần trong mô hình này.

Thực tế còn có serialization, network exchange, lock contention, GC và scheduling overhead nên speedup thường thấp hơn.

### 7.2. Throughput và latency

Tăng parallelism thường nhắm đến throughput. Latency của một record có thể giảm nếu queue được chia đều và worker có đủ tài nguyên, nhưng cũng có thể tăng vì:

- Record phải qua network exchange.
- Queue và buffer giữa nhiều subtask lớn hơn.
- Một partition bị skew.
- Checkpoint hoặc barrier phải đợi subtask chậm nhất.
- Worker tranh CPU, memory bandwidth hoặc connection pool.

Không nên dùng số worker làm đại diện duy nhất cho hiệu năng. Cần đo throughput, p95/p99 latency, busy time, queue depth, network bytes và checkpoint duration.

### 7.3. Resource budget

Nếu một operator có parallelism 32 nhưng cluster chỉ có 8 slot khả dụng, runtime có thể phải xếp nhiều subtask trên cùng worker, hoặc một số subtask chờ tài nguyên tùy framework. Việc đặt parallelism quá cao có thể tăng overhead mà không tạo thêm CPU thực tế.

Nên xét:

- Số CPU core và worker slot thực tế.
- Memory/state mỗi subtask.
- Network bandwidth và số channel kết nối.
- Connection pool/API quota ở downstream.
- GPU/accelerator availability nếu có.
- Parallelism tối đa mà source/sink có thể hỗ trợ.

## 8. Rescaling và phân phối lại công việc

Rescaling thay đổi số bản thực thi của operator trong khi hệ thống đang chạy hoặc giữa các lần triển khai.

### 8.1. Scale out

Tăng parallelism có thể:

- Tạo thêm subtask.
- Chia lại partition hoặc key groups.
- Chuyển state sang subtask mới.
- Tạo thêm network channel và buffer.
- Tăng tải lên sink hoặc dịch vụ ngoài.

Scale out không chỉ là khởi chạy thêm worker. Runtime phải xác định dữ liệu mới sẽ được định tuyến thế nào và state cũ thuộc về ai.

### 8.2. Scale in

Giảm parallelism yêu cầu gộp partition/state. Cần xác định:

- State của subtask bị loại được chuyển đi đâu?
- Các split nguồn chưa xử lý được giao lại thế nào?
- Có record đang in-flight hay không?
- Sink commit và checkpoint có an toàn khi topology thay đổi không?

### 8.3. Rescaling với state

Với keyed state, key group hoặc cơ chế tương đương giúp runtime phân phối lại state. Với operator state, cần semantics split/union/redistribute. Nếu state không thể chia hoặc gộp an toàn, có thể cần stop-and-restore, migration job hoặc rebuild từ nguồn chuẩn.

### 8.4. Rebalance không thay thế rescaling

Rebalance là cách phân phối record trong topology hiện tại. Rescaling là thay đổi số subtask và mapping thực thi. Rebalance có thể giúp cân bằng dữ liệu khi số worker không đổi; nó không tự tạo thêm năng lực CPU hoặc chuyển state sang topology mới.

## 9. Checkpoint, failure và semantics xử lý

Khi nhiều subtask cùng xử lý dữ liệu, checkpoint cần ghi nhận một trạng thái nhất quán của graph, gồm state và vị trí dữ liệu đã xử lý.

### 9.1. Consistent checkpoint

Một checkpoint có thể cần lưu:

- State của từng subtask.
- Source offsets/splits đã tiêu thụ.
- Metadata của network channel hoặc in-flight records nếu cơ chế snapshot yêu cầu.
- State của sink/writer hoặc thông tin transaction đang mở.
- Mapping giữa operator, subtask và state partition.

Nếu chỉ snapshot state mà không phối hợp vị trí input/output, khi restore có thể mất hoặc xử lý trùng record.

### 9.2. At-least-once và exactly-once

- **At-least-once:** record có thể được xử lý lại sau retry/recovery; sink hoặc computation cần chịu được duplicate.
- **Exactly-once processing semantics:** hệ thống phối hợp checkpoint, replay và commit để mỗi kết quả logic được phản ánh đúng một lần trong phạm vi hợp đồng.

Exactly-once không có nghĩa code của operator chỉ chạy đúng một lần. Sau failure, task có thể chạy lại; điều cần bảo đảm là trạng thái/kết quả quan sát được không bị nhân đôi theo semantics đã cam kết. Với external side effect, cần transaction sink, idempotency key hoặc giao thức commit phù hợp.

### 9.3. Một subtask lỗi

Khi subtask lỗi, runtime có thể khôi phục từ checkpoint và khởi chạy lại một phần hoặc toàn bộ task graph. Khi đó cần:

- Khôi phục state đúng partition.
- Replay input từ offset/checkpoint tương ứng.
- Ngăn stale worker tiếp tục commit kết quả.
- Đảm bảo sink không ghi trùng ngoài semantics.
- Theo dõi retry loop và backpressure sau recovery.

## 10. Java 17: chia record theo key cho nhiều worker

Ví dụ sau mô phỏng một operator aggregate theo account. Dữ liệu được chia thành bốn partition bằng hash của accountId. Mỗi partition được xử lý tuần tự trong một task riêng; bốn task chạy đồng thời trên executor. Vì cùng accountId luôn được gán cùng partition, state tổng theo account không bị chia giữa các worker trong lần chạy này.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ParallelOperatorDemo {
    record Event(String accountId, long amountCents) {}

    static int partitionFor(String key, int parallelism) {
        return Math.floorMod(key.hashCode(), parallelism);
    }

    static Map<String, Long> processPartition(
        int partitionId,
        List<Event> events
    ) {
        Map<String, Long> totals = new HashMap<>();
        for (Event event : events) {
            totals.merge(event.accountId(), event.amountCents(), Long::sum);
        }
        System.out.printf(
            "subtask-%d processed %d events%n",
            partitionId, events.size()
        );
        return totals;
    }

    public static void main(String[] args) throws Exception {
        int parallelism = 4;
        List<Event> input = List.of(
            new Event("account-17", 1_000),
            new Event("account-42", 2_500),
            new Event("account-17", 700),
            new Event("account-99", 1_200),
            new Event("account-42", 500),
            new Event("account-17", 300),
            new Event("account-08", 900),
            new Event("account-99", 800)
        );

        List<List<Event>> partitions = new ArrayList<>();
        for (int i = 0; i < parallelism; i++) {
            partitions.add(new ArrayList<>());
        }

        for (Event event : input) {
            int partition = partitionFor(event.accountId(), parallelism);
            partitions.get(partition).add(event);
        }

        ExecutorService workers = Executors.newFixedThreadPool(parallelism);
        try {
            List<Callable<Map<String, Long>>> tasks = new ArrayList<>();
            for (int i = 0; i < parallelism; i++) {
                final int partitionId = i;
                final List<Event> partitionEvents = partitions.get(i);
                tasks.add(() -> processPartition(partitionId, partitionEvents));
            }

            List<Future<Map<String, Long>>> futures = workers.invokeAll(tasks);
            Map<String, Long> finalTotals = new TreeMap<>();

            for (Future<Map<String, Long>> future : futures) {
                future.get().forEach(
                    (account, amount) ->
                        finalTotals.merge(account, amount, Long::sum)
                );
            }

            System.out.println("Final totals (cents): " + finalTotals);
        } finally {
            workers.shutdown();
        }
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac ParallelOperatorDemo.java
java ParallelOperatorDemo
```

Kết quả tổng hợp:

```text
{account-08=900, account-17=2000, account-42=3000, account-99=2000}
```

Thứ tự log subtask có thể khác nhau vì các worker chạy đồng thời. Kết quả tổng theo account vẫn ổn định vì mỗi account được đưa vào cùng một partition và phép cộng số nguyên trong ví dụ không tràn.

### 10.1. Những điều ví dụ chưa mô phỏng

- Đây là một lần chạy trong một JVM, không phải cluster nhiều máy.
- Partition được giữ trong RAM; chưa có broker, network shuffle hoặc source split.
- Parallelism cố định là 4; chưa có rescaling hoặc state migration.
- Hash của String dùng trong một lần chạy Java; hệ thống phân tán thực tế cần key serialization/hash contract ổn định giữa các tiến trình và phiên bản.
- Nếu một account có rất nhiều event, partition chứa account đó có thể thành hot partition.
- Ví dụ không triển khai checkpoint, retry, deduplication hoặc transactional sink.

## 11. Quy trình thiết kế parallelism cho một operator

1. **Xác định phép xử lý:** operator có stateless hay giữ state? Có thể chia dữ liệu độc lập không?
2. **Chọn partition key:** nếu state theo key, chọn key phản ánh đúng đơn vị nhất quán nghiệp vụ.
3. **Đánh giá nguồn:** số source partitions/splits có đủ để cấp dữ liệu cho các subtask không?
4. **Chọn parallelism ban đầu:** dựa trên CPU, worker slot, state size, network và throughput mục tiêu.
5. **Chọn exchange strategy:** forward, rebalance, key-based, broadcast hay global.
6. **Xác định ordering:** cần thứ tự toàn cục, theo key hay không cần thứ tự?
7. **Kiểm tra skew:** phân phối key và cost mỗi record có cân bằng không?
8. **Kiểm tra downstream:** sink, database, API và connection pool có chịu được concurrency mới không?
9. **Thiết kế state/recovery:** checkpoint, key group, operator state và rescaling cần semantics nào?
10. **Benchmark và điều chỉnh:** đo throughput, latency, busy time, backpressure, queue, network và checkpoint duration.

## 12. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Tăng parallelism nhưng source không chia được | Subtask rảnh hoặc tranh cùng nguồn | Kiểm tra source split/partition trước |
| Round-robin cho state theo key | Cùng key đến nhiều subtask, state bị phân mảnh | Dùng key-based partitioning |
| Hash key không ổn định giữa worker | Cùng key đi đến partition khác nhau | Chuẩn hóa key serialization/hash |
| Broadcast luồng lớn | Nhân network và memory theo số subtask | Chỉ broadcast dữ liệu nhỏ, ít đổi |
| Global partitioning quá sớm | Một subtask thành bottleneck | Chỉ gom toàn cục ở bước thật sự cần |
| Bỏ qua hot key | Một worker nghẽn trong khi worker khác rảnh | Salting/two-stage aggregate hoặc xử lý riêng |
| Giả định parallelism P tạo speedup P lần | Bỏ qua phần tuần tự và overhead | Đo speedup, efficiency và bottleneck |
| Không xét sink quota | Downstream bị quá tải, timeout và retry | Giới hạn concurrency, batch hoặc scale sink phù hợp |
| Thay parallelism mà không chuyển state | Mất state hoặc kết quả sai sau rescale | Dùng checkpoint và state redistribution |
| Coi thứ tự output là thứ tự input toàn cục | Kết quả nghiệp vụ sai khi merge nhiều subtask | Định nghĩa ordering contract rõ ràng |

## 13. Quan sát và kiểm thử

Các metric hữu ích cho từng operator/subtask:

| Metric | Câu hỏi cần trả lời |
| --- | --- |
| `operator_parallelism` | Toán tử đang có bao nhiêu subtask? |
| `records_in_total` / `records_out_total` | Mỗi subtask nhận và phát bao nhiêu record? |
| `busy_time_ratio` | Subtask bận xử lý bao nhiêu phần thời gian? |
| `idle_time_ratio` | Subtask có thường xuyên thiếu dữ liệu không? |
| `backpressured_time_ratio` | Subtask bị downstream chặn bao lâu? |
| `queue_depth` | Backlog ở exchange/channel tăng hay giảm? |
| `partition_lag` | Partition nào đang tụt lại? |
| `bytes_in` / `bytes_out` | Network và serialization cost ra sao? |
| `state_size` | State của mỗi subtask lớn đến mức nào? |
| `checkpoint_duration` | Checkpoint có bị subtask chậm kéo dài không? |
| `records_per_key` hoặc key histogram | Có hot key/data skew không? |

Đây là tên metric gợi ý; tên thực tế tùy engine. Tránh dùng key duy nhất làm label có cardinality không giới hạn. Dùng log/trace để điều tra key cụ thể.

### 13.1. Kịch bản kiểm thử

- Parallelism bằng 1 làm baseline.
- Tăng dần P và đo throughput/latency.
- Source có ít partition hơn operator parallelism.
- Một key nhận phần lớn traffic.
- Một record có processing cost cao hơn nhiều record khác.
- Worker chậm hoặc bị restart giữa checkpoint.
- Scale out/scale in khi state đã có dữ liệu.
- Sink đạt giới hạn connection hoặc quota.
- Duplicate/replay sau recovery.
- Xác minh cùng key luôn đi đến cùng partition trong một mapping.

## 14. Bài tập thực hành

### Bài 1: tính số bản thực thi

Pipeline có Source parallelism 8, Normalize parallelism 4, Aggregate parallelism 2 và Sink parallelism 1.

1. Có bao nhiêu subtask cho mỗi operator?
2. Vì sao không thể kết luận toàn pipeline có 15 worker vật lý?
3. Operator nào có nguy cơ thành bottleneck nếu tất cả record phải qua một bản thực thi?

### Bài 2: chọn partitioning

Chọn chiến lược phù hợp cho từng trường hợp:

1. Chuẩn hóa từng record độc lập và muốn chia đều record.
2. Tính tổng giao dịch theo accountId với keyed state.
3. Gửi policy nhỏ đến tất cả worker.
4. Gom kết quả toàn cục vào một bước cuối.

### Bài 3: key-based routing

Có parallelism 4 và partition function:

```text
partition(key) = floorMod(hash(key), 4)
```

1. Vì sao hai record cùng key được đưa đến cùng partition?
2. Điều gì có thể xảy ra nếu worker dùng cách serialize/hash key khác nhau?
3. Vì sao tăng parallelism từ 4 lên 8 có thể làm mapping thay đổi?

### Bài 4: hot key

Một operator có 4 subtask. Một account tạo 70% tổng số event, ba nhóm key còn lại chia 30%.

1. Vì sao rebalance record không nhất thiết giải quyết được skew nếu cần keyed state?
2. Mô tả two-stage aggregation với salting.
3. Nêu trường hợp không nên salting key.

### Bài 5: giới hạn tăng tốc

90% công việc song song được, 10% phải tuần tự.

1. Tính speedup lý tưởng với 4 worker theo Amdahl's Law.
2. Tính speedup lý tưởng với 8 worker.
3. Vì sao tăng từ 8 lên 16 worker không thể làm tốc độ tăng gấp đôi?

### Bài 6: rescaling có state

Một operator keyed aggregate đang có parallelism 4, sau đó tăng lên 8.

1. Vì sao không thể chỉ khởi chạy thêm bốn process rồi chia record ngẫu nhiên?
2. Runtime cần chuyển giao những gì?
3. Key group giúp ích như thế nào?

### Bài 7: ordering

Hai subtask xử lý hai partition. Record A đến trước record B ở source, nhưng subtask của B xử lý nhanh hơn và phát output trước.

1. Điều này có vi phạm thứ tự toàn cục không?
2. Có thể giữ thứ tự theo key mà vẫn chạy song song không?
3. Nếu nghiệp vụ yêu cầu thứ tự toàn cục, cần đánh đổi điều gì?

### Đáp án tham khảo

- **Bài 1:** Source có 8, Normalize có 4, Aggregate có 2 và Sink có 1 subtask. Tổng số subtask logic là 15 nhưng runtime có thể gom nhiều task trên một process/host hoặc phân phối trên nhiều worker; subtask không đồng nghĩa worker vật lý. Sink global đơn lẻ có thể là bottleneck.
- **Bài 2:** (1) Rebalance; (2) Key-based theo accountId; (3) Broadcast; (4) Global/single destination nếu thật sự cần gom toàn cục.
- **Bài 3:** Hash và modulo giống nhau tạo cùng partition cho cùng key. Nếu serialization/hash khác nhau, cùng key có thể bị chia state. Tăng P thay đổi phép modulo/mapping nên nhiều key có thể chuyển partition; runtime cần state redistribution.
- **Bài 4:** Rebalance có thể tách cùng account ra nhiều subtask, làm sai semantics keyed state. Salting chia account nóng thành các partial key rồi merge partial aggregate theo account gốc. Không nên salting khi cần thứ tự tuyệt đối hoặc state không có phép merge đúng.
- **Bài 5:** Với P=4, speedup = `1/(0,1+0,9/4) ≈ 3,08`. Với P=8, speedup = `1/(0,1+0,9/8) ≈ 4,71`. Phần tuần tự và overhead giới hạn tốc độ; thêm worker cho phần đã song song hóa không xóa được phần tuần tự.
- **Bài 6:** Cần giữ mapping key-state nhất quán và không làm mất state. Runtime cần checkpoint, source offsets/splits, keyed state/key groups, operator state và thông tin in-flight/commit phù hợp. Key group là đơn vị state ổn định hơn subtask, giúp phân phối lại khi P thay đổi.
- **Bài 7:** Output B trước A không nhất thiết vi phạm hợp đồng nếu chỉ bảo đảm xử lý song song không thứ tự toàn cục. Có thể giữ thứ tự theo key bằng partitioning cùng key và xử lý tuần tự trong partition. Thứ tự toàn cục thường cần sequencer hoặc một điểm xử lý tuần tự, làm giảm throughput và tăng latency.

## Tổng kết

Chia một toán tử thành nhiều subtask cho phép xử lý các partition dữ liệu đồng thời. Hiệu quả phụ thuộc vào cách phân phối record, khả năng chia source/sink, state theo key, mức độ skew và tài nguyên thực tế. Rebalance phù hợp với record độc lập; key-based partitioning giữ state theo key; broadcast nhân bản dữ liệu; global gom về một điểm và có thể tạo bottleneck. Khi tăng hoặc giảm parallelism, runtime phải phân phối lại dữ liệu và state qua checkpoint/rescaling, đồng thời giữ đúng ordering và semantics xử lý. Hãy chọn parallelism bằng benchmark và theo dõi từng subtask thay vì giả định nhiều bản thực thi luôn đem lại tốc độ tăng tương ứng.
