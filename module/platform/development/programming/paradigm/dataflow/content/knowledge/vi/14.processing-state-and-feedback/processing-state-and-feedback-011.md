# Quyền sở hữu trạng thái khi tăng mức độ song song

## 1. Vì sao tăng worker có thể làm sai dữ liệu?

Trong **Dataflow Programming**, một actor có thể xử lý từng sự kiện độc lập hoặc duy trì trạng thái qua nhiều lần kích hoạt. Ví dụ, actor tính tổng doanh thu theo khách hàng cần nhớ tổng hiện tại; actor theo dõi số dư cần áp dụng các giao dịch theo đúng thứ tự; actor phát hiện thiết bị bất thường cần giữ lịch sử gần nhất của từng thiết bị.

Khi hệ thống chỉ có một worker, mọi sự kiện có thể tình cờ được xử lý tuần tự. Khi tăng lên nhiều worker, hai sự kiện cùng cập nhật một state có thể chạy đồng thời:

```text
state[customer-A] = 100

Worker 1 đọc 100, cộng 20 -> dự định ghi 120
Worker 2 đọc 100, cộng 30 -> dự định ghi 130

Nếu cả hai ghi đè:
Kết quả cuối có thể là 120 hoặc 130
Kết quả đúng phải là 150
```

Đây là **lost update**: một cập nhật bị mất vì nhiều tác vụ đọc cùng phiên bản state rồi ghi đè kết quả của nhau. Tăng số worker đã làm tăng throughput ở các nhánh độc lập, nhưng cũng làm lộ ra vấn đề về quyền sở hữu và đồng bộ state.

**Quyền sở hữu trạng thái (state ownership)** xác định thành phần nào có quyền đọc, cập nhật và phát hành phiên bản mới của một phần state tại một thời điểm. Khi tăng mức độ song song, hệ thống phải giữ được các bất biến:

- Mọi cập nhật của cùng một state tuân theo một quy tắc thứ tự hoặc đồng bộ đã định nghĩa.
- Hai worker không cùng ghi một state theo cách có thể làm mất cập nhật.
- Sự kiện được định tuyến tới đúng state owner.
- Khi chuyển owner, state và vị trí đọc nguồn được chuyển nhất quán.
- Retry, replay và kết quả đến muộn không làm state bị áp dụng trùng hoặc bị owner cũ ghi đè.

```mermaid
flowchart LR
    E["Events"] --> R["Route by key"]
    R --> W1["Worker 1<br/>owns keys A, C"]
    R --> W2["Worker 2<br/>owns keys B, D"]
    W1 --> S1["State partition 1"]
    W2 --> S2["State partition 2"]
```

Ý tưởng cốt lõi là **tăng song song giữa những state độc lập**, đồng thời giữ quyền cập nhật nhất quán bên trong từng state. Để làm được điều đó, cần hiểu state thuộc về ai, key được định tuyến thế nào và quá trình rescale chuyển quyền sở hữu ra sao.

## 2. State và ownership: cần xác định chính xác cái gì được sở hữu

State là thông tin được giữ lại giữa các lần xử lý. Nó có thể là:

- **Keyed state:** trạng thái riêng của một khóa như `customerId`, `accountId` hoặc `deviceId`.
- **Operator state:** trạng thái thuộc về một operator/partition, không nhất thiết gắn với một business key.
- **Window state:** dữ liệu tích lũy trong một cửa sổ thời gian.
- **Session state:** trạng thái của một phiên, có thể được gộp khi sự kiện đến muộn.
- **Timer state:** lịch hẹn thời gian gắn với key hoặc window.
- **External state:** dữ liệu lưu trong database, Redis hoặc một dịch vụ lưu trữ khác.

Ownership cần trả lời ba câu hỏi:

1. **Ai là writer?** Một actor, một worker, một partition owner hay nhiều writer có giao thức đồng bộ?
2. **Phạm vi state là gì?** Một key, một partition, một window hay toàn operator?
3. **Vòng đời owner ra sao?** Owner được giữ trong bao lâu, khi lỗi thì ai tiếp quản và state được khôi phục từ đâu?

Một worker có thể sở hữu nhiều key. Một key có thể di chuyển giữa worker khi rescale, nhưng tại một thời điểm logic chỉ nên có một owner có quyền commit nếu hệ thống dùng mô hình single-writer. Một hệ thống shared-state có thể cho nhiều writer, nhưng khi đó database hoặc giao thức đồng bộ phải chịu trách nhiệm giải quyết cạnh tranh.

### 2.1. State ownership khác với quyền truy cập bộ nhớ

Hai worker có thể cùng truy cập một database record, nhưng điều đó chưa nói ai có quyền cập nhật hợp lệ. Ngược lại, một state map trong bộ nhớ có thể chỉ nằm trên một worker và không cần lock nếu runtime bảo đảm mọi cập nhật của partition được xử lý tuần tự.

**Ownership là quy tắc nhất quán ở cấp hệ thống**, không chỉ là vị trí vật lý của object. Nó cần được duy trì qua:

- Nhiều thread trong một process.
- Nhiều process hoặc container.
- Restart và recovery.
- Rebalance/rescale.
- Retry và replay.
- Thay đổi partitioner hoặc schema state.

### 2.2. Business key, partition key và state key

Các khóa này thường có quan hệ nhưng không luôn giống nhau:

| Loại khóa | Vai trò | Ví dụ |
| --- | --- | --- |
| **Business key** | Xác định thực thể nghiệp vụ. | `customerId=C-10`. |
| **State key** | Xác định bản state cần cập nhật. | `(tenantId, customerId)`. |
| **Partition key** | Quyết định event được định tuyến tới partition nào. | `hash(stateKey) mod P`. |
| **Event ID** | Nhận diện một sự kiện để deduplicate/replay. | `eventId=evt-901`. |

Nếu `customerId` có thể trùng giữa tenant, dùng riêng `customerId` làm state key có thể trộn dữ liệu của hai tenant. Khi đó khóa ghép `(tenantId, customerId)` phù hợp hơn.

Event ID không thay thế state key. Nhiều event khác nhau có thể cùng cập nhật một state key; một event ID thường chỉ dùng để nhận diện một lần phát sự kiện.

## 3. Các mô hình quyền sở hữu state

Không có một mô hình duy nhất phù hợp với mọi loại state. Lựa chọn phụ thuộc vào yêu cầu thứ tự, throughput, latency, phạm vi giao dịch và khả năng chịu lỗi.

| Mô hình | Cách hoạt động | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| **Single-writer per key/partition** | Một owner xử lý mọi cập nhật của key hoặc partition. | Dễ giữ thứ tự; thường không cần lock trong state cục bộ. | Một key nóng bị giới hạn bởi năng lực owner. |
| **Actor/mailbox** | Message cho actor được xếp hàng; actor xử lý tuần tự state riêng. | Cô lập state và điều phối rõ. | Mailbox cần giới hạn; actor có thể thành bottleneck. |
| **Shared state + synchronization** | Nhiều worker cập nhật cùng storage bằng transaction, lock hoặc CAS. | Dễ chia sẻ dữ liệu giữa worker. | Tranh chấp, latency và chi phí đồng bộ. |
| **Partitioned state** | State chia thành các shard/partition; mỗi shard có owner. | Mở rộng theo số partition và worker. | Cần routing, rebalance và state migration. |
| **Replicated state / CRDT** | Nhiều replica cập nhật cục bộ rồi merge theo quy tắc hội tụ. | Có thể tăng khả năng sẵn sàng và ghi phân tán. | Chỉ phù hợp với phép cập nhật có semantics merge thích hợp. |
| **Event-sourced state** | Log sự kiện là nguồn sự thật; state là projection được dựng lại. | Có audit và khả năng replay. | Cần quản lý log, projection, version và replay. |

### 3.1. Single-writer per key

Mỗi key được gán cho một owner tại một thời điểm. Mọi event có cùng key được đưa về owner đó. Owner xử lý tuần tự hoặc theo một cơ chế bảo đảm thứ tự cho key.

Ví dụ, tất cả giao dịch của tài khoản `account-42` được định tuyến tới cùng state owner. Owner đọc số dư, áp dụng giao dịch và ghi phiên bản mới. Các tài khoản khác vẫn có thể được xử lý song song trên worker khác.

### 3.2. Actor và mailbox

Actor giữ state riêng và nhận message qua mailbox. Một actor xử lý message tuần tự, nhờ đó state không bị nhiều thread cập nhật đồng thời trong cùng actor.

```mermaid
flowchart LR
    E1["Event A"] --> M["Mailbox<br/>Account 42"]
    E2["Event B"] --> M
    E3["Event C"] --> M
    M --> A["Actor<br/>single state owner"]
    A --> S["Balance state"]
```

Mailbox phải có capacity hoặc chính sách overflow. Nếu message đến nhanh hơn actor xử lý, mailbox vô hạn vẫn có thể làm bộ nhớ tăng không giới hạn. Actor model giúp ownership rõ ràng, nhưng không tự giải quyết backpressure, durability hay exactly-once.

### 3.3. Shared state có đồng bộ

Nhiều worker có thể cùng cập nhật một record nếu storage cung cấp primitive phù hợp:

- Transaction với isolation level đủ cho invariant.
- Compare-and-set (CAS) theo version.
- Atomic increment cho phép cộng đơn giản.
- Distributed lock có lease và fencing token.
- Stored procedure hoặc update có điều kiện.

Ví dụ update có version:

```text
read balance=100, version=7
compute balance=120
UPDATE account
SET balance=120, version=8
WHERE account_id='A-1' AND version=7

Nếu update count = 0:
  state đã thay đổi; đọc lại và thử theo policy
```

CAS ngăn ghi đè một phiên bản đã thay đổi, nhưng caller vẫn cần xử lý conflict, retry có giới hạn và side effect liên quan.

### 3.4. Replicated state và CRDT

Một số state có thể được cập nhật độc lập trên nhiều replica rồi hợp nhất bằng phép merge có tính hội tụ. Ví dụ, một số bộ đếm phân tán có thể dùng cấu trúc CRDT.

Không phải state nào cũng có thể merge an toàn. Số dư tài khoản, trạng thái đơn hàng với chuyển trạng thái có điều kiện hoặc quota toàn cục thường có invariant cần phối hợp chặt chẽ. Không thể đơn giản cộng hai replica của số dư nếu cùng một giao dịch đã được áp dụng ở cả hai.

## 4. Keyed state và định tuyến theo key

Trong dataflow, **keyed state** là state được truy cập bằng một khóa logic. Để single-writer hoạt động, event có cùng state key phải được định tuyến nhất quán đến cùng state owner trong một epoch phân vùng.

Một quy tắc phổ biến:

\[
\operatorname{partition}(k)=\operatorname{floorMod}(hash(k),P)
\]

Trong đó:

- `k` là state key.
- `hash(k)` là hàm hash đã được quy định.
- `P` là số partition logic.

```mermaid
flowchart TB
    E["Incoming events"] --> K["Extract state key"]
    K --> H["Partitioner"]
    H --> P0["Partition 0<br/>keys A, D"]
    H --> P1["Partition 1<br/>keys B, E"]
    H --> P2["Partition 2<br/>keys C, F"]
    P0 --> W0["Owner Worker 0"]
    P1 --> W1["Owner Worker 1"]
    P2 --> W2["Owner Worker 2"]
```

Điều quan trọng không phải là mọi event có cùng key luôn đến cùng một máy trong suốt vòng đời hệ thống. Khi rescale, owner có thể đổi. Điều cần giữ là **routing nhất quán với ownership mapping hiện hành**, và việc đổi mapping phải có giao thức chuyển state an toàn.

### 4.1. Cùng partitioner ở các operator liên quan

Nếu operator A tạo state theo `customerId` và operator B tiếp tục cập nhật state theo cùng key, hai operator cần một quy tắc partition tương thích hoặc một bước exchange rõ ràng. Nếu không, event có thể bị chuyển tới worker khác mà state cần thiết không có ở đó.

Hai stream có cùng trường `customerId` chưa chắc đã co-partitioned. Cần cùng:

- Quy tắc chuẩn hóa key.
- Thuật toán hash hoặc custom partitioner.
- Số partition và mapping version.
- Cách serialize key nếu routing qua nhiều ngôn ngữ/runtime.

### 4.2. Partition không phải key

Một partition thường chứa nhiều key. Worker có thể sở hữu nhiều partition; một key thuộc đúng một partition trong một mapping cụ thể.

Nếu có 256 partition logic và 8 worker, mỗi worker có thể xử lý khoảng 32 partition. Khi thêm worker thứ 9, hệ thống có thể chuyển một số partition sang worker mới mà không cần đổi định danh của từng key.

### 4.3. Giữ ổn định partition ID

Nếu dùng trực tiếp `hash(key) % workerCount`, tăng số worker làm thay đổi mapping của nhiều key. Một cách phổ biến là dùng số lượng **virtual partition/shard** ổn định, rồi ánh xạ shard sang worker vật lý.

Ví dụ:

```text
state key -> virtual shard -> worker

Trước rescale:
shard 0..31   -> Worker A
shard 32..63  -> Worker B
shard 64..95  -> Worker C

Sau rescale:
shard 0..23   -> Worker A
shard 24..47  -> Worker B
shard 48..71  -> Worker C
shard 72..95  -> Worker D
```

Virtual shard không loại bỏ việc di chuyển state; nó làm đơn vị di chuyển rõ ràng hơn và tránh phải thay đổi hash của từng key khi thêm worker.

## 5. Tăng parallelism không giống tăng số partition

Hai thông số này có tác động khác nhau:

- **Parallelism:** số task/worker có thể xử lý đồng thời.
- **Partition count:** số đơn vị dữ liệu/state logic được phân chia.

Nếu giữ nguyên partition count nhưng tăng worker, scheduler có thể phân bổ các partition hiện có cho nhiều worker hơn. Nếu partition count nhỏ hơn số worker, một số worker có thể không có partition để xử lý.

Nếu tăng partition count, cần xem lại mapping và có thể phải di chuyển state. Chỉ tăng worker mà không tăng số partition có thể không cải thiện throughput nếu các partition hiện tại đã bận hoặc một key nóng chi phối tải.

| Thay đổi | Tác động chính | Điều phải kiểm tra |
| --- | --- | --- |
| Tăng worker, giữ partition count | Thay owner của một số partition. | State migration, assignment và routing epoch. |
| Tăng partition count | Thay cách chia key và số state shard. | Repartition, migration, ordering và compatibility. |
| Tăng thread trong một worker | Có thêm task chạy đồng thời trong process. | State map có bị truy cập đồng thời không; executor có giữ per-key ordering không. |
| Tăng replica của shared store | Tăng năng lực hoặc khả năng sẵn sàng storage. | Consistency, replication lag và write conflict. |
| Tách hot key thành subkey | Một key logic được xử lý qua nhiều shard phụ. | Phép tính có thể merge không; bước tổng hợp cuối có giữ invariant không. |

## 6. Vì sao đổi số worker có thể làm mất state?

Giả sử mapping ban đầu:

```text
partition(key) = floorMod(hash(key), 2)

Worker 0 owns partition 0
Worker 1 owns partition 1
```

Khi tăng lên 3 partition và dùng lại công thức:

```text
partition(key) = floorMod(hash(key), 3)
```

Nhiều key có thể chuyển partition. Nếu chỉ đổi routing mà không chuyển state, event mới của key có thể đến worker mới với state rỗng trong khi state cũ vẫn nằm ở worker trước.

Hậu quả:

- Tổng đếm bắt đầu lại từ 0 hoặc bị thiếu một phần.
- Một key có hai bản state và hai owner cùng ghi.
- Event cũ và event mới được xử lý sai thứ tự.
- Checkpoint lưu offset mới nhưng state snapshot chưa chứa các cập nhật tương ứng.
- Retry có thể áp dụng event một lần ở owner cũ và một lần ở owner mới.

**Rescaling là một thay đổi ownership**, không chỉ là thay đổi số thread hoặc container.

## 7. Quy trình rescale và chuyển state an toàn

Một quy trình chuyển owner cần đồng bộ ba thứ: **state**, **vị trí đọc nguồn** và **quyền ghi**. Thứ tự cụ thể phụ thuộc engine, nhưng một quy trình khái niệm thường có các bước:

```mermaid
flowchart TB
    A["Chọn shard cần chuyển"] --> B["Chặn hoặc drain event mới"]
    B --> C["Chờ in-flight update hoàn tất"]
    C --> D["Snapshot state + source position"]
    D --> E["Chuyển snapshot tới owner mới"]
    E --> F["Restore và kiểm tra state"]
    F --> G["Cấp ownership epoch mới"]
    G --> H["Cập nhật routing"]
    H --> I["Tiếp tục consume"]
```

### 7.1. Chọn đơn vị chuyển

Có thể chuyển một partition, virtual shard hoặc nhóm key. Đơn vị nhỏ giúp cân bằng tải linh hoạt nhưng tăng số metadata và chi phí điều phối. Đơn vị lớn dễ quản lý hơn nhưng có thể tạo skew.

### 7.2. Dừng nhận và drain

Trước khi snapshot, hệ thống cần xác định ranh giới event nào đã được xử lý. Có thể pause source partition, chặn admission cho shard, hoặc dùng barrier/checkpoint đồng bộ do runtime quản lý.

Không được snapshot khi một cập nhật state còn đang chạy mà source offset đã được đánh dấu vượt qua event đó. Nếu vậy, sau restore hệ thống có thể bỏ mất cập nhật.

### 7.3. Snapshot state cùng source position

Checkpoint cần liên kết state với vị trí nguồn tương ứng (offset, sequence hoặc cursor). Một checkpoint nhất quán phải đảm bảo:

- Event trước ranh giới đã được phản ánh vào state.
- Event sau ranh giới sẽ được replay hoặc đọc tiếp.
- Không có khoảng trống giữa state snapshot và source position.
- Nếu event được xử lý lại, deduplication hoặc transactional semantics ngăn áp dụng sai.

### 7.4. Restore trước khi chuyển routing

Owner mới phải restore đủ state và xác minh version/schema trước khi nhận event mới. Nếu routing đổi trước khi restore xong, event có thể đến nơi chưa có state.

### 7.5. Fencing owner cũ

Chỉ dùng lease có thể chưa đủ. Nếu worker cũ bị partition mạng và không nhận được thông báo thu hồi lease, nó vẫn có thể tiếp tục chạy và gửi ghi. Worker mới cũng có thể đã được cấp quyền.

Một **fencing token/epoch** tăng đơn điệu giúp storage từ chối ghi từ owner cũ:

```text
partition 17, epoch 41 -> Worker A
partition 17, epoch 42 -> Worker B

Ownership grant atomically sets currentEpoch = 42
Storage accepts a write only when write.epoch == currentEpoch
Storage rejects stale writes with epoch 41
```

Việc cấp epoch mới và kiểm tra epoch trên mỗi lần ghi phải được bảo vệ atomically tại nơi lưu state. Khi epoch 42 đã được kích hoạt, storage từ chối epoch 41; cũng không chấp nhận epoch lớn hơn nếu chưa được coordinator cấp và đăng ký. Nếu chỉ gửi epoch trong message nhưng sink không kiểm tra, stale owner vẫn có thể ghi đè.

### 7.6. Cutover và tiếp tục xử lý

Sau khi owner mới restore và được cấp epoch, cập nhật routing để event mới đến owner mới. Khi xác nhận owner cũ không còn quyền commit, có thể giải phóng snapshot/buffer cũ theo retention policy.

Rescale có thể có downtime ngắn hoặc chạy gần như liên tục với barrier và handoff phức tạp. Không nên tuyên bố zero downtime hay exactly-once nếu runtime và sink không cung cấp các bảo đảm đó.

## 8. Ordering, concurrency và tính nhất quán theo key

Single-writer thường giúp giữ thứ tự cập nhật của một key, nhưng phải xác định **thứ tự nào** cần được bảo toàn:

- Thứ tự producer gửi.
- Thứ tự broker lưu trong một partition.
- Sequence number do nghiệp vụ cấp.
- Event time.
- Thứ tự scheduler nhận task.

Các thứ tự này không luôn giống nhau. Event time có thể đến muộn; hai producer có thể gửi đồng thời; scheduler có thể nhận callback theo thứ tự khác với lúc event xảy ra.

### 8.1. Per-key ordering không phải global ordering

Hệ thống thường chỉ cần giữ thứ tự cho cùng tài khoản hoặc cùng đơn hàng. Không cần buộc mọi key trong toàn hệ thống chạy tuần tự. Partitioning cho phép:

```text
Account A: A1 -> A2 -> A3
Account B: B1 -> B2
Account C: C1 -> C2 -> C3

Các chuỗi A, B, C có thể chạy song song.
```

Nếu nghiệp vụ yêu cầu global order, cần một sequence/coordinator toàn cục; điều đó thường làm giảm khả năng mở rộng và tăng latency.

### 8.2. CompletableFuture không tự bảo đảm thứ tự theo key

Gọi nhiều lần `CompletableFuture.supplyAsync` trên một thread pool nhiều worker không bảo đảm hai task cùng key chạy tuần tự. Nếu hai callback cùng đọc và ghi một map mutable, race condition vẫn có thể xảy ra.

Cần dùng một trong các cơ chế:

- Serial executor/mailbox theo key hoặc partition.
- Chaining future theo key để task sau đợi task trước.
- Lock/transaction/CAS trên shared state.
- Một keyed stream processor bảo đảm ownership và ordering.

Không nên khóa toàn bộ graph nếu chỉ cần đồng bộ theo từng key; lock toàn cục có thể triệt tiêu lợi ích song song.

## 9. Ví dụ Java 17: mỗi partition có một state owner tuần tự

Ví dụ này dùng nhiều executor, mỗi executor có đúng một worker thread và một map state riêng. Event được định tuyến theo key tới partition; các event cùng partition được xử lý lần lượt, còn partition khác có thể chạy song song.

```mermaid
flowchart LR
    A["key=A"] --> P0["partition 0"]
    C["key=C"] --> P0
    B["key=B"] --> P1["partition 1"]
    D["key=D"] --> P1
    P0 --> E0["Single-thread executor 0<br/>State map 0"]
    P1 --> E1["Single-thread executor 1<br/>State map 1"]
```

Mã **Java 17+**, lưu thành `PartitionOwnedStateDemo.java`:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class PartitionOwnedStateDemo implements AutoCloseable {
    private final List<ThreadPoolExecutor> executors = new ArrayList<>();
    private final List<Map<String, Long>> stateByPartition = new ArrayList<>();

    public PartitionOwnedStateDemo(int partitionCount, int queueCapacity) {
        if (partitionCount <= 0 || queueCapacity <= 0) {
            throw new IllegalArgumentException("Invalid capacity");
        }
        for (int i = 0; i < partitionCount; i++) {
            executors.add(new ThreadPoolExecutor(
                    1,
                    1,
                    0L,
                    TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(queueCapacity),
                    new ThreadPoolExecutor.AbortPolicy()));
            stateByPartition.add(new HashMap<>());
        }
    }

    private int partitionFor(String key) {
        return Math.floorMod(key.hashCode(), executors.size());
    }

    public CompletableFuture<Long> add(String key, long delta) {
        Objects.requireNonNull(key, "key");
        if (key.isBlank()) {
            throw new IllegalArgumentException("Blank state key");
        }
        int partition = partitionFor(key);

        // Chỉ executor của partition này truy cập map tương ứng.
        // Single-thread executor tuần tự hóa các cập nhật trong partition.
        return CompletableFuture.supplyAsync(() -> {
            Map<String, Long> state = stateByPartition.get(partition);
            long oldValue = state.getOrDefault(key, 0L);
            long newValue = Math.addExact(oldValue, delta);
            state.put(key, newValue);
            return newValue;
        }, executors.get(partition));
    }

    @Override
    public void close() {
        executors.forEach(ThreadPoolExecutor::shutdown);
        for (ThreadPoolExecutor executor : executors) {
            try {
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    executor.shutdownNow();
                }
            } catch (InterruptedException e) {
                executors.forEach(ThreadPoolExecutor::shutdownNow);
                Thread.currentThread().interrupt();
                return;
            }
        }
    }

    public static void main(String[] args) {
        try (PartitionOwnedStateDemo processor =
                     new PartitionOwnedStateDemo(4, 100)) {
            CompletableFuture<Long> a1 = processor.add("customer-A", 100);
            CompletableFuture<Long> b1 = processor.add("customer-B", 50);
            CompletableFuture<Long> a2 = processor.add("customer-A", 25);

            CompletableFuture.allOf(a1, b1, a2).join();

            System.out.println("A after first event = " + a1.join());
            System.out.println("B after first event = " + b1.join());
            System.out.println("A after second event = " + a2.join());
        }
    }
}
```

Kết quả đối với hai event của `customer-A` được submit theo thứ tự trong `main`:

```text
A after first event = 100
B after first event = 50
A after second event = 125
```

### 9.1. Vì sao state map không cần lock?

- Mỗi partition có một `ThreadPoolExecutor` với một worker thread.
- Mọi event có cùng key được đưa tới cùng partition theo cùng hàm `partitionFor`.
- Chỉ worker của partition đó truy cập map state tương ứng.
- Các update trong partition được thực thi tuần tự; partition khác có thể chạy đồng thời.

Map không được chia sẻ cho nhiều worker. Đây là mô hình **single-writer per partition**; không phải vì `HashMap` thread-safe, mà vì quyền truy cập đã được giới hạn bằng ownership.

### 9.2. Những giới hạn cần hiểu

- Hai key khác nhau nhưng hash về cùng partition vẫn bị tuần tự hóa; tăng partition count có thể tăng song song nhưng cần migration.
- Thứ tự được bảo đảm theo thứ tự task được executor nhận. Nếu nhiều producer submit đồng thời, thứ tự nhận có thể không trùng event time; cần sequence/reorder nếu nghiệp vụ yêu cầu.
- Queue có giới hạn. Khi đầy, `AbortPolicy` từ chối submission bằng `RejectedExecutionException`; caller phải xử lý admission/retry. Không dùng `CallerRunsPolicy` ở đây vì nó có thể chạy task trên thread gọi và phá single-writer.
- Ví dụ chỉ giữ state trong RAM; process restart sẽ mất state. Production cần checkpoint hoặc state backend bền vững.
- Không có giao thức rescale; số partition được cố định trong vòng đời instance này.

## 10. Shared state: khi nào cần lock, transaction hoặc CAS?

Không phải lúc nào cũng có thể định tuyến mọi cập nhật về một owner. Một số state được nhiều service truy cập hoặc cần cập nhật nguyên tử qua nhiều key. Khi đó, shared storage phải cung cấp cơ chế bảo vệ invariant.

### 10.1. Atomic increment

Nếu thao tác chỉ là cộng một giá trị độc lập, storage có thể cung cấp atomic increment. Đây là cách đơn giản hơn đọc-sửa-ghi ở ứng dụng. Tuy nhiên, nếu cần kiểm tra điều kiện như “số dư không được âm”, thao tác phải kết hợp kiểm tra và cập nhật trong cùng transaction/atomic operation.

### 10.2. Optimistic concurrency và CAS

Mỗi record có version. Worker đọc version v, tính state mới rồi cập nhật với điều kiện version vẫn là v. Nếu một worker khác đã ghi trước, CAS thất bại và worker phải đọc lại.

CAS phù hợp khi xung đột không thường xuyên. Nếu cùng một key nóng bị cập nhật liên tục, retry có thể tăng mạnh và throughput giảm.

### 10.3. Pessimistic lock và transaction

Pessimistic lock giữ khóa trong quá trình cập nhật. Nó có thể bảo vệ invariant phức tạp nhưng tăng thời gian chờ, deadlock và giảm khả năng song song. Nếu cập nhật nhiều key, cần quy định thứ tự lấy lock hoặc dùng transaction manager để giảm deadlock.

### 10.4. Distributed lock cần fencing

Lease lock có thể hết hạn trong khi owner cũ vẫn đang thực thi do pause dài hoặc network partition. Nếu owner mới đã được cấp lock, cả hai có thể tưởng mình là owner.

Fencing token tăng đơn điệu và được storage kiểm tra trên mỗi lần ghi giúp từ chối owner cũ. Lock chỉ điều phối ai nên làm; fencing bảo vệ sink khỏi lệnh ghi stale.

## 11. Chuyển state khi tăng parallelism: ví dụ theo partition

Giả sử hệ thống có 4 virtual partition và 2 worker:

```mermaid
flowchart TB
    subgraph old["Trước rescale"]
        P0["P0"] --> A["Worker A"]
        P1["P1"] --> A
        P2["P2"] --> B["Worker B"]
        P3["P3"] --> B
    end
    subgraph new["Sau rescale"]
        Q0["P0"] --> C["Worker C"]
        Q1["P1"] --> A2["Worker A"]
        Q2["P2"] --> B2["Worker B"]
        Q3["P3"] --> C
    end
```

Sau rescale, P0 và P3 chuyển sang Worker C. State của hai partition đó phải được snapshot từ owner cũ và restore ở owner mới. P1/P2 có thể tiếp tục ở worker hiện tại nếu runtime cho phép.

Một lần chuyển partition cần lưu ít nhất:

- State của tất cả key thuộc partition.
- Timer/window metadata nếu có.
- Source offsets hoặc sequence tương ứng.
- Schema/version của state snapshot.
- Ownership epoch và routing metadata.
- Thông tin in-flight nếu runtime cho phép checkpoint khi task đang hoạt động.

Nếu state nằm trong external store và không di chuyển vật lý, vẫn cần cập nhật ownership mapping và fencing để chỉ owner mới được commit.

### 11.1. Stop-the-world handoff

Một cách đơn giản là tạm dừng nguồn/partition, drain công việc đang chạy, snapshot state và offset, chuyển state, cập nhật owner rồi resume. Cách này dễ suy luận nhưng có thể tạo downtime.

### 11.2. Checkpoint/barrier handoff

Một runtime có checkpoint phối hợp có thể tạo ranh giới nhất quán trên nhiều operator. State và source position được snapshot tại cùng một logical point. Sau đó runtime restore state và tiếp tục từ offset tương ứng.

Không tự tạo snapshot state và offset ở hai thời điểm không liên quan rồi xem chúng là một checkpoint nhất quán. Nếu state phản ánh event tới offset 100 nhưng source resume từ 95, một số event có thể bị áp dụng lặp; nếu source resume từ 105, event 101–104 có thể bị bỏ.

## 12. Hot key và giới hạn của single-owner

Partitioning giúp nhiều key chạy song song, nhưng một key nóng vẫn chỉ có một owner trong mô hình single-writer. Ví dụ, nếu 70% sự kiện đều thuộc `global-counter`, partition sở hữu key đó có thể nghẽn dù các worker khác rảnh.

Các giải pháp tùy semantics:

| Cách xử lý | Khi phù hợp | Đánh đổi |
| --- | --- | --- |
| Tăng partition count | Có nhiều key nhưng phân bố chưa đều. | Không chia được một key nóng đơn lẻ. |
| Tối ưu xử lý của owner | Công việc/key có thể xử lý nhanh hơn. | Giới hạn cải thiện bởi CPU/I/O và thứ tự. |
| Local pre-aggregation | Sum/count có thể gộp trước khi gửi owner. | Cần merge partial state và quản lý flush. |
| Salting/sharded key | Phép tính có thể tách thành các phần độc lập. | Cần bước reduce cuối; không phù hợp state cần tuần tự. |
| Tách read/write model | Read có thể dùng replica/cache; write vẫn có owner. | Cần xử lý consistency và read lag. |
| Shared atomic primitive | Storage hỗ trợ thao tác đơn giản, atomic. | Có thể tạo hotspot tại storage. |

### 12.1. Khi nào có thể salting?

Đếm sự kiện hoặc tính tổng doanh thu có thể chia key `A` thành `(A, shard-0)`, `(A, shard-1)` rồi cộng partial aggregate:

```text
shard 0: customer-A -> sum 120
shard 1: customer-A -> sum  80
shard 2: customer-A -> sum 100

final reduce: customer-A -> sum 300
```

Nhưng cập nhật số dư tài khoản, kiểm tra hạn mức tức thời hoặc chuyển trạng thái đơn hàng theo thứ tự không thể tự động chia nhỏ như vậy. Phải giữ invariant nghiệp vụ; nếu cần một quyết định tuần tự cho toàn key, owner vẫn phải điều phối bước đó.

## 13. Multi-key state và giao dịch

Một tác vụ có thể cần cập nhật nhiều key cùng lúc, ví dụ chuyển 100 đơn vị từ tài khoản A sang B. Nếu hai key thuộc hai partition khác nhau, single-writer per key không tự tạo ra một giao dịch nguyên tử xuyên partition.

Các lựa chọn:

- Dùng database transaction nếu state nằm trong cùng transactional store.
- Dùng coordinator/transaction protocol nếu cần commit phân tán.
- Dùng saga với các bước và hành động bù nếu nghiệp vụ chấp nhận eventual consistency.
- Thiết kế aggregate boundary sao cho state cần cập nhật nguyên tử nằm cùng owner, nếu hợp lý.

Ví dụ chuyển tiền không thể chỉ thực hiện hai cập nhật độc lập rồi giả định cả hai luôn thành công:

```text
debit(A, 100) succeeds
process crashes
credit(B, 100) never runs
```

Hệ thống cần transaction hoặc quy trình phục hồi để không mất tiền. Tăng parallelism không làm biến mất yêu cầu atomicity; nó khiến ranh giới transaction cần được xác định rõ hơn.

## 14. Failure, replay và state recovery

Khi worker sở hữu partition bị lỗi, owner mới cần khôi phục state từ checkpoint/snapshot và tiếp tục đọc từ vị trí nguồn phù hợp.

Một chuỗi phục hồi khái niệm:

1. Phát hiện owner cũ không còn được phép commit.
2. Chọn checkpoint nhất quán gần nhất.
3. Restore state partition và metadata.
4. Cấp ownership epoch mới.
5. Định tuyến/replay event từ offset phù hợp.
6. Deduplicate hoặc commit theo semantics của runtime/sink.
7. Tiếp tục phát output.

### 14.1. At-least-once và duplicate update

Nếu event được replay sau checkpoint, hàm `state = state + amount` có thể cộng hai lần. Các biện pháp:

- Deduplicate bằng event ID và state lưu ID đã xử lý trong phạm vi phù hợp.
- Dùng transactional state/offset nếu runtime hỗ trợ.
- Dùng sink idempotent với event/version key.
- Đảm bảo retry của cùng activation không tạo side effect lặp.

### 14.2. Stale owner và split brain

Nếu owner cũ và owner mới cùng nghĩ mình đang sở hữu partition, hệ thống rơi vào trạng thái split brain. Hai state có thể diverge và ghi đè nhau. Cần ownership epoch/fencing được bảo vệ tại nơi commit, không chỉ dựa vào thông báo từ coordinator.

### 14.3. State schema migration

Khi code mới thay đổi cấu trúc state, snapshot cũ cần được đọc bằng schema tương thích hoặc có migration. Version của state snapshot phải được lưu rõ. Rescale và schema migration là hai việc khác nhau nhưng có thể xảy ra cùng lúc; nên kiểm soát thứ tự và khả năng rollback.

## 15. Quan sát quyền sở hữu state

Chỉ nhìn CPU tổng thể không đủ để phát hiện vấn đề ownership. Cần theo dõi theo worker, partition và key group:

| Chỉ số | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Keys/partition | Số key do partition quản lý. | Phân bố rất lệch. |
| State bytes | Dung lượng state theo partition. | Một partition tăng bất thường. |
| Event rate/key | Tần suất cập nhật theo key. | Hot key chiếm phần lớn lưu lượng. |
| Queue depth/age | Backlog chờ owner xử lý. | Queue tăng liên tục hoặc event chờ quá lâu. |
| Processing latency | Thời gian từ nhận đến commit state. | p95/p99 tăng sau rescale. |
| Lock/CAS conflicts | Tranh chấp cập nhật shared state. | Retry/conflict tăng cao. |
| Ownership epoch | Phiên bản owner hiện tại. | Ghi từ epoch cũ hoặc epoch nhảy bất thường. |
| Migration duration | Thời gian chuyển state. | Partition lớn gây downtime. |
| Restore duration | Thời gian nạp snapshot. | Recovery kéo dài. |
| Duplicate/late writes | Ghi lặp hoặc ghi stale. | Có thể mất tính nhất quán. |

Trace/log nên gắn `stateKey` đã bảo vệ dữ liệu nhạy cảm, partition ID, worker ID, epoch, event ID và checkpoint ID. Không đưa mọi key có cardinality rất lớn vào label metric; dùng sampling, top-key report hoặc log có kiểm soát.

## 16. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tăng thread nhưng nhiều thread cùng sửa `HashMap` | Race condition, lost update hoặc lỗi cấu trúc dữ liệu. | Single-writer, concurrent primitive hoặc synchronization đúng. |
| Dùng `hash(key) % workerCount` rồi đổi worker count trực tiếp | Nhiều key đổi owner mà state chưa di chuyển. | Virtual partitions và rescale protocol. |
| Chỉ chuyển state mà không chuyển source offset | Event có thể mất hoặc được áp dụng hai lần. | Snapshot state và source position nhất quán. |
| Chỉ dùng lease, không fencing stale owner | Owner cũ vẫn có thể ghi sau khi lease hết hạn. | Epoch/fencing được sink kiểm tra. |
| Giả định `CompletableFuture` tự giữ thứ tự theo key | Hai update cùng key có thể chạy đồng thời. | Serial executor/mailbox hoặc CAS/transaction. |
| Tăng partition count để xử lý hot key đơn lẻ | Key vẫn dồn vào một owner. | Partial aggregation/salting nếu semantics cho phép. |
| Dùng shared lock toàn cục cho mọi key | Giảm song song và tăng contention. | Khóa theo key/partition hoặc transaction boundary phù hợp. |
| Retry mà không deduplicate | Counter/tổng có thể bị cộng trùng. | Event ID, idempotency và checkpoint nhất quán. |
| Cập nhật nhiều key mà không có transaction | State chỉ cập nhật một phần khi lỗi. | Transaction, coordinator hoặc saga. |
| Không giới hạn queue của owner | Backlog tăng không giới hạn khi owner chậm. | Bounded queue, backpressure và admission control. |

## 17. Quy trình thiết kế state ownership khi tăng parallelism

### Bước 1 — Liệt kê state và invariant

Với từng state, xác định key, giá trị, phép cập nhật, điều kiện hợp lệ, thứ tự cần giữ và phạm vi atomicity. Ví dụ số dư cần invariant không âm; tổng metric có thể chỉ cần phép cộng.

### Bước 2 — Chọn ownership model

Chọn single-writer per key/partition, actor, shared transactional state hoặc replicated merge. Đừng chọn shared state chỉ vì nhiều worker cần truy cập; cân nhắc định tuyến dữ liệu để giữ state cục bộ.

### Bước 3 — Định nghĩa key và partitioner

Chuẩn hóa key, xử lý null, tenant boundary và version. Chọn số partition logic, hàm hash và mapping version. Các operator cần cùng state phải dùng routing tương thích hoặc có exchange rõ ràng.

### Bước 4 — Xác định ordering và duplicate semantics

Quy định thứ tự theo key, sequence/event time, deduplication, retry và idempotency. Không mặc định thứ tự nhận task là thứ tự nghiệp vụ.

### Bước 5 — Thiết kế rescale trước khi cần tăng tải

Định nghĩa đơn vị migration, checkpoint, source position, drain, restore, epoch/fencing, routing cutover và rollback. Kiểm tra state schema compatibility.

### Bước 6 — Giới hạn tài nguyên

Đặt bounded queue, số activation in-flight, state size/TTL và concurrency. Khi owner quá tải, cần backpressure/reject/spill theo chính sách thay vì queue vô hạn.

### Bước 7 — Kiểm thử failure và rescale

Mô phỏng worker chết giữa update, restart sau checkpoint, event replay, stale owner, migration bị gián đoạn, key nóng và thay đổi partition mapping. Kiểm tra invariant state sau từng tình huống.

### Bước 8 — Theo dõi sau khi mở rộng

So sánh throughput, latency, state bytes, queue age và phân bố key trước/sau rescale. Xác minh worker mới thực sự nhận tải và không tạo hotspot mới.

## 18. Bài tập tự đánh giá

**Bài A — Lost update.** State ban đầu là 40. Hai worker cùng đọc 40; worker 1 cộng 10, worker 2 cộng 20 rồi ghi. Vì sao kết quả cuối có thể sai? Nêu hai cách khắc phục.

**Gợi ý:** ghi đè gây lost update, kết quả có thể là 50 hoặc 60 thay vì 70. Dùng single-writer/serial executor hoặc atomic increment/CAS/transaction.

**Bài B — Partition mapping.** Một hệ thống dùng `floorMod(hash(key), 4)` rồi tăng lên 5 partition. Điều gì xảy ra với state owner?

**Gợi ý:** nhiều key có thể đổi partition. Cần migration và routing cutover; không chỉ thay số partition trong hàm hash.

**Bài C — Single-writer.** Hai tài khoản A và B có thể được cập nhật song song không? Một tài khoản có thể nhận hai giao dịch đồng thời không?

**Gợi ý:** A và B có thể chạy song song nếu state độc lập. Hai giao dịch của cùng tài khoản cần thứ tự hoặc atomic synchronization phù hợp.

**Bài D — Rescale.** Vì sao phải snapshot source offset cùng state?

**Gợi ý:** offset cho biết event nào đã được phản ánh vào state. Không nhất quán có thể làm mất hoặc replay trùng event.

**Bài E — Hot key.** Một key chiếm 80% event. Tăng worker từ 8 lên 32 có giải quyết được không?

**Gợi ý:** không nếu key vẫn thuộc một owner tuần tự. Có thể pre-aggregate/salt nếu phép tính merge được; nếu cần invariant tuần tự thì phải tối ưu owner hoặc thay đổi nghiệp vụ.

**Bài F — Stale owner.** Worker A mất kết nối coordinator nhưng vẫn ghi; worker B đã nhận partition. Cần cơ chế gì ở sink?

**Gợi ý:** fencing epoch tăng đơn điệu và sink phải từ chối mọi write từ epoch cũ.

**Bài G — Multi-key transaction.** Chuyển tiền từ A sang B, hai key nằm ở hai partition. Vì sao hai lần ghi độc lập không đủ?

**Gợi ý:** lỗi giữa hai lần ghi có thể debit mà không credit. Cần transaction phân tán, coordinator hoặc saga với compensation phù hợp.

## 19. Ghi nhớ

**Quyền sở hữu state xác định ai được cập nhật một phần trạng thái và theo quy tắc nào.** Khi tăng parallelism, cách mở rộng an toàn thường là chia state theo key/partition để nhiều owner xử lý các phần độc lập, trong khi giữ single-writer hoặc giao thức đồng bộ cho từng state cần nhất quán.

Tăng worker không tự làm state an toàn hơn. Cần thống nhất key và partitioner, giữ ordering theo phạm vi nghiệp vụ, giới hạn queue, xử lý duplicate/retry và thiết kế trước quy trình **checkpoint → migrate → restore → fencing → routing cutover**. Với shared state, transaction/CAS/lock phải bảo vệ invariant; với hot key, chỉ chia nhỏ khi phép tính có thể merge mà không phá ngữ nghĩa.
