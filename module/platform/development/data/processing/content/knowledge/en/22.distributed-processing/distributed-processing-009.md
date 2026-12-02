# Quan hệ giữa mức song song và số phân vùng

Trong một pipeline **DATA_PROCESSING**, có thêm CPU hoặc thêm worker không đồng nghĩa dữ liệu sẽ được xử lý nhanh hơn tương ứng. Khả năng tận dụng nhiều máy phụ thuộc vào **cách dữ liệu được chia thành phân vùng** (*partition*), **số đơn vị công việc có thể chạy độc lập** và **tài nguyên thực thi còn sẵn**. Một nguồn chỉ có hai phân vùng có thể khiến mười worker ở trạng thái rảnh; ngược lại, một nguồn có 100 phân vùng nhưng chỉ có bốn slot xử lý sẽ phải thực hiện công việc qua nhiều đợt.

Bài học trong chương **Xử lý phân tán** này giải thích quan hệ giữa **số phân vùng (P)**, **mức song song thực thi (parallelism)** và **số task/worker/slot**, cũng như lúc nào tăng P có lợi hoặc có thể gây hại. Nội dung áp dụng cho quá trình chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng **Java Collections, Stream API**, cho cả batch, micro-batch và streaming; đồng thời xem xét state, thứ tự theo khóa, watermark, checkpoint, điều tiết tải, lỗi và kiểm chứng kết quả.

**Nguyên tắc trung tâm:** số phân vùng là một trong các yếu tố quyết định **mức song song có thể khai thác**, nhưng **không phải** chính mức song song thực tế, cũng không phải số CPU hoặc số worker. Cần xét **từng stage, từng nguồn và từng ràng buộc nghiệp vụ** trước khi quyết định tăng hoặc giảm phân vùng.

## 1. Phân biệt partition, task, worker, slot và parallelism

| Khái niệm | Vai trò | Ví dụ | Không nên hiểu thành |
|---|---|---|---|
| **Partition/phân vùng** | Một phạm vi dữ liệu được chia theo file, range, hash, khóa hoặc log partition | `orders/P0`, `hash(customerId) mod 8` | Một thread Java luôn gắn cố định với một partition |
| **Task** | Một đơn vị được scheduler giao để thực hiện phép xử lý | Đọc P0, validate và ghi partial result | Một task luôn bằng một partition |
| **Worker/process** | Tiến trình hoặc node chạy task | JVM A, JVM B | Mỗi worker chỉ chạy một task |
| **Execution slot** | Năng lực chạy một đơn vị công việc tại một thời điểm theo scheduler | Worker A có 4 slot | Slot bằng một core CPU hoặc một kết nối DB |
| **Configured parallelism** | Mức độ đồng thời mà stage được cấu hình/được phép dùng | Stage aggregate parallelism=8 | Luôn có 8 task thực sự bận |
| **Effective parallelism** | Số công việc hữu ích thực sự chạy cùng lúc | Có 5 partition còn dữ liệu và 8 slot → tối đa 5 task partition-exclusive | Tốc độ tăng tuyến tính theo số này |
| **Key cardinality** | Số khóa nghiệp vụ phân biệt | 100.000 customer IDs | Có 100.000 tác vụ có thể chạy độc lập không ràng buộc |
| **Partition key** | Quy tắc quyết định một record thuộc nhóm/phân vùng nào | `(tenantId,accountId)` | Event ID hoặc offset trong mọi bài toán |

Một worker có thể xử lý **nhiều partition**; một partition có thể được xử lý bởi **các task khác nhau theo thời gian** sau khi rebalance. Tùy engine, một task có thể đọc nhiều partition, hoặc một partition dữ liệu batch có thể được chia nhỏ hơn để chạy nhiều task. Vì vậy phải nêu rõ **đơn vị công việc** và **ngữ nghĩa sở hữu** trước khi áp dụng công thức về P.

### Ví dụ điển hình trong broker phân vùng

Với một log partition và một consumer group theo mô hình một owner tại một thời điểm, một partition thường được gán cho tối đa một consumer đang sở hữu trong group. Nếu topic có 4 partition và group có 10 consumer, **tối đa 4 consumer** có thể được gán partition để đọc hữu ích; các consumer còn lại không có partition của topic đó để đọc. Nhận xét này **không** có nghĩa toàn bộ downstream pipeline chỉ được dùng 4 CPU: sau khi đọc, dữ liệu có thể được repartition hoặc xử lý bằng các task khác nếu ordering/state/ack được bảo vệ.

## 2. Tại sao số phân vùng có thể giới hạn mức song song?

Xét stage mà **mỗi partition cần một task sở hữu độc quyền khi xử lý**:

~~~text
Source: 4 partition
  P0 --> task T0
  P1 --> task T1
  P2 --> task T2
  P3 --> task T3

Có thể có 2, 4 hay 16 worker slot.
Nhưng chỉ có 4 partition độc lập tại stage này.
~~~

Khi cả bốn partition đang có dữ liệu, số task partition-exclusive hoạt động đồng thời tối đa là:

\[
C_{\text{stage}} \le \min(P_{\text{active}},\, S,\, L)
\]

Trong đó:

- `P_active` là số phân vùng **thực sự có việc hợp lệ** tại thời điểm đo, không nhất thiết bằng tổng P cấu hình.
- `S` là số slot thực thi khả dụng cho stage.
- `L` là các giới hạn khác được biểu diễn như một mức đồng thời tương đương, ví dụ số connection được phép hoặc mức concurrency do scheduler áp đặt.
- `C_stage` là **mức đồng thời tối đa**, không phải throughput.

Nếu không có một giới hạn đơn nhất `L`, có thể viết đơn giản:

\[
C_{\text{stage}} \le \min(P_{\text{active}},\,S).
\]

**Điều kiện của công thức:** stage có **một owner/task tại một thời điểm cho mỗi partition**, không chia thêm partition thành nhiều subtask chạy độc lập. Nếu triển khai xử lý nhiều phần công việc trong cùng partition với concurrency nội bộ, giới hạn theo P này không còn mô tả **toàn bộ** số operation in-flight, nhưng vẫn cần bảo vệ thứ tự, trạng thái và checkpoint của nguồn.

### Ba cấu hình và ý nghĩa

| Tổng partition | Slot khả dụng | Partition có việc | Mức đồng thời partition-exclusive tối đa |
|---:|---:|---:|---:|
| 4 | 2 | 4 | 2 |
| 4 | 8 | 4 | 4 |
| 12 | 8 | 5 | 5 |
| 12 | 20 | 12 | 12 |
| 100 | 4 | 100 | 4 |

Không suy rằng cấu hình cuối **chỉ** xử lý được bốn phân vùng toàn run. Nó có thể xử lý **bốn phân vùng cùng lúc**, rồi các partition/task khác được scheduler chạy sau; với stream liên tục, một worker có thể sở hữu nhiều phân vùng và luân phiên poll.

## 3. Một pipeline có thể có các mức song song khác nhau ở từng stage

Ví dụ một DAG xử lý đơn hàng:

~~~mermaid
flowchart TD
    S[Source: 4 log partitions] --> V[Parse / validate: 4 source tasks]
    V --> K[Repartition by customerId]
    K --> A[Aggregate: 12 keyed partitions / 8 slots]
    A --> J[Join with dimension state]
    R[Reference state partitions] --> J
    J --> W[Write sink: 4 writer slots]
    W --> C[Coordinated commit and checkpoint]
~~~

Các con số **minh họa**; một engine có thể chọn layout task khác. Điểm quan trọng là:

1. **Source stage:** số log partition có thể giới hạn song song của các owner đọc.
2. **Map/validate stage:** có thể giữ cách phân bố nguồn, gộp partition vào task hoặc chia thêm phần tính toán nếu dữ liệu cho phép.
3. **Repartition/shuffle:** phân phối lại theo khóa cần cho aggregate/join, tạo phạm vi phân vùng mới.
4. **Aggregate stage:** được song song theo số nhóm/shuffle partitions và slot, nhưng **hot key** vẫn có thể tạo một task rất chậm.
5. **Join stage:** cần dữ liệu tương quan và state cùng nơi hoặc một chiến lược broadcast/external lookup.
6. **Sink stage:** có thể chỉ cho phép bốn transaction/connection hoạt động đồng thời, trở thành nút thắt cho toàn pipeline.
7. **Checkpoint stage:** phải phối hợp vị trí nguồn, state và output, không chỉ đếm task đã trả về.

**Không có một con số “parallelism của toàn hệ” luôn mô tả mọi stage.** Cần xét từng cạnh của DAG và những chỗ phải shuffle, barrier hoặc commit.

## 4. Ví dụ tính toán: thêm worker có khi không giúp gì

Giả sử nguồn có **8 partition**, mỗi partition chứa công việc tương đối đồng đều; một task chỉ sở hữu một partition tại một thời điểm.

| Worker slots | Task hữu ích tối đa ở source | Điều quan sát |
|---:|---:|---|
| 2 | 2 | Phải luân phiên phục vụ 8 partition |
| 4 | 4 | Có thể đọc nhiều partition đồng thời hơn |
| 8 | 8 | Đủ slot cho mọi partition đang hoạt động |
| 12 | 8 | Có ít nhất 4 slot không tăng thêm song song **ở source** |
| 32 | 8 | Không giải quyết nút thắt source partition-exclusive |

Nhưng bảng này **không** bảo đảm tăng từ 4 lên 8 slot sẽ tăng throughput gấp đôi. Một nguồn chỉ cho phép 5.000 records/s, một phép join phải truy cập một DB chỉ có 10 connections, hoặc một sink chỉ ghi được 1.000 records/s sẽ **không** tăng tốc theo số slot.

### Mô hình throughput theo các nút thắt

Với một pipeline xử lý và ghi kết quả bền vững, throughput end-to-end không vượt năng lực của các bước bắt buộc:

\[
T_{\text{end-to-end}}\le
\min(T_{\text{source}}, T_{\text{transform}}, T_{\text{shuffle}},
T_{\text{join}}, T_{\text{sink}}).
\]

Các `T` là throughput đạt được dưới cùng điều kiện và cùng đơn vị logic; chúng không phải hằng số độc lập khi tăng concurrency vì tranh chấp CPU, network, lock và state có thể làm chúng biến đổi.

**Chạy nhiều task hơn** tăng nhu cầu dùng CPU/RAM/I/O, có thể cải thiện `T_transform` nhưng không tạo thêm băng thông của sink. Đầu tư tăng P hay thêm worker phải bắt đầu bằng **metric xác định bottleneck**, không đoán bằng tổng CPU của cluster.

## 5. Mỗi partition hoạt động không đều: P lớn không có nghĩa cân bằng

Giả sử tám phân vùng có số event cần xử lý trong một batch:

| Partition | Event |
|---|---:|
| P0 | 1.000 |
| P1 | 900 |
| P2 | 1.100 |
| P3 | 1.000 |
| P4 | 950 |
| P5 | 1.050 |
| P6 | 900 |
| P7 | **92.000** |
| **Tổng** | **98.900** |

Có 8 slot, toàn bộ 8 partition có thể chạy đồng thời, nhưng **P7 chiếm hơn 93% công việc**. Khi bảy task nhẹ kết thúc, task P7 vẫn chạy một mình rất lâu.

~~~text
Thời gian tương đối khi đơn giá xử lý như nhau:

P0  [##]
P1  [##]
P2  [##]
P3  [##]
P4  [##]
P5  [##]
P6  [##]
P7  [###############################################...]
                                                    ^ tail latency
~~~

Đây là **partition skew**. Với dữ liệu theo khóa, một `customerId` hoặc `productId` rất nóng có thể khiến một partition nhận phần lớn traffic, ngay cả khi hàm hash phân phối tốt phần lớn các khóa còn lại.

### Vì sao tăng số partition chưa chắc chữa hot key?

Nếu tất cả sự kiện của một khách hàng phải được route theo cùng `customerId` để giữ state/order, thay từ 8 sang 32 partition vẫn đặt **mọi event của khách hàng nóng** vào **một** partition theo partitioner. Partition đó có thể đổi số hiệu, nhưng hot key không được chia.

Hướng xử lý tùy phép toán:

- **Keyed serial state:** tăng hiệu suất của owner, tối ưu lookup/state store, tránh I/O chặn và xử lý theo version.
- **Phép tổng hợp kết hợp được** như count/sum: chia tạm thành `(key,salt)`, local aggregate rồi merge về key thật; chỉ khi ngữ nghĩa cho phép.
- **Phân nhóm theo chiều nhỏ hơn:** nếu nghiệp vụ thật sự độc lập theo `(customerId,subAccountId)`, có thể dùng khóa đầy đủ hơn.
- **External state/transaction:** dùng giải pháp có thể tăng concurrency nội bộ, nhưng phải chứng minh không phá invariant.
- **Skew-aware scheduling:** chia dữ liệu batch thành các phần phù hợp hoặc xử lý special-key riêng.
- **Đo latency của partition chậm nhất**, không chỉ trung bình các task.

Đừng tự băm **eventId ngẫu nhiên** để rải event của cùng một entity nếu cần bảo toàn thứ tự các delta của entity.

## 6. Phân vùng theo vị trí, range, hash và khóa nghiệp vụ

| Chiến lược | Ví dụ | Lợi ích | Hạn chế |
|---|---|---|---|
| Theo file/byte range | Chia file lớn thành nhiều block | Đọc song song một nguồn bất biến | Không cắt giữa CSV quoted multiline/record |
| Theo số bản ghi | 10.000 record/chunk | Dễ tạo nhiều task batch | Không giữ key liên quan ở cùng partition |
| Theo range khóa | `id∈[A,M)`, `[M,Z)` | Có thể prune/seek theo index | Skew nếu phân bố giá trị lệch |
| Theo hash | `hash(key) mod P` | Phân phối nhiều khóa, dễ tìm owner | Đổi P thường đổi partition của key |
| Theo thời gian | `[00:00,01:00)` | Thuận lợi time-partitioning | Peak theo giờ, late data, timezone |
| Theo nguồn broker | `topic/partition/offset` | Gắn với log/read position và consumer group | Source partition count giới hạn owner đọc |
| Theo composite business key | `(tenantId,accountId)` | Co-location state theo entity | Hot key và yêu cầu encoding ổn định |

**Partition để quản lý tài nguyên** và **key để bảo đảm đúng logic** có thể khác nhau. Một chunk theo 10.000 dòng không tự giữ mọi bản sao của cùng `eventId`, và một partition theo `orderId` không tự đặt mọi fact có cùng `region` về một chỗ để tổng hợp vùng.

### Composite key phải không mơ hồ

Đơn giản nối `tenantId + "|" + orderId` có thể tạo va chạm nếu thành phần tự chứa ký tự `|`. Cần serializer/encoding canonical có namespace và version. Trong Java, `record OrderKey(String tenantId,String orderId)` giữ hai thành phần riêng cho logic; bytes đưa tới broker vẫn cần một định dạng ổn định, được mọi producer thống nhất.

## 7. Java 17: mô phỏng giới hạn song song của một stage

Đoạn mã dưới đây chỉ mô hình hóa **giới hạn slot của stage partition-exclusive**, **không phải** scheduler hoặc thuật toán partition của Kafka/Flink/Spark. Đặt trong `PartitionCapacityDemo.java`:

~~~java
import java.util.List;
import java.util.Objects;

public final class PartitionCapacityDemo {

    record OrderKey(String tenantId, String orderId) {
        OrderKey {
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(orderId, "orderId");
            if (tenantId.isBlank() || orderId.isBlank()) {
                throw new IllegalArgumentException("Missing key field");
            }
        }
    }

    // Min của số partition CÓ DỮ LIỆU và số slot được cấp.
    static int maxConcurrentPartitionTasks(
            int activePartitions, int availableSlots) {
        if (activePartitions < 0 || availableSlots < 0) {
            throw new IllegalArgumentException("Negative capacity");
        }
        return Math.min(activePartitions, availableSlots);
    }

    // Chỉ minh họa hash mapping bên trong một JVM Java;
    // KHÔNG phải partitioner wire format của broker cụ thể.
    static int choosePartition(OrderKey key, int partitions) {
        Objects.requireNonNull(key);
        if (partitions <= 0) {
            throw new IllegalArgumentException(
                    "partitions must be positive");
        }
        return Math.floorMod(key.hashCode(), partitions);
    }

    public static void main(String[] args) {
        System.out.println(maxConcurrentPartitionTasks(8, 4));  // 4
        System.out.println(maxConcurrentPartitionTasks(8, 12)); // 8
        System.out.println(maxConcurrentPartitionTasks(5, 12)); // 5

        List<OrderKey> keys = List.of(
                new OrderKey("tenant-a", "O-10"),
                new OrderKey("tenant-a", "O-10"),
                new OrderKey("tenant-b", "O-10"),
                new OrderKey("tenant-a", "O-11"));

        for (OrderKey key : keys) {
            System.out.printf("%s -> P%d%n",
                    key, choosePartition(key, 8));
        }

        boolean samePartition =
                choosePartition(keys.get(0), 8)
                == choosePartition(keys.get(1), 8);
        System.out.println("sameKeySamePartition=" + samePartition);
    }
}
~~~

Các dòng kết quả chắc chắn của phần capacity:

~~~text
4
8
5
...
sameKeySamePartition=true
~~~

Số partition hiển thị cho từng key phụ thuộc `hashCode` của dữ liệu và implementation, nên **không cố định một dãy số partition** để làm hợp đồng giữa ngôn ngữ/hệ thống. Mã sử dụng `Math.floorMod` để tránh hash âm tạo index âm.

**Bài học từ ví dụ:** cùng key có thể được ánh xạ cùng partition trong **một cấu hình xác định**, nhưng việc đổi P, serializer, partitioner hoặc namespace có thể làm mapping thay đổi. Cần kiểm thử routing trên **producer thực tế** chứ không dùng `Object.hashCode()` làm chuẩn cross-language.

## 8. Tăng số phân vùng không nhất thiết tạo lại lịch sử đã ghi

Với một log đã có dữ liệu:

~~~text
Trước thay đổi:
  key K -> P1 (offset 100, 101, 102)

Sau khi tăng partition count:
  key K -> có thể sang P5 với partitioner mới
  event mới -> P5 (offset 0, 1, ...)
  event cũ vẫn ở P1 trừ khi có migration/replay
~~~

Nếu processor dựng state bằng cách giả định cùng key **luôn** có mặt trên một partition từ đầu đến cuối vòng đời, việc thay đổi P có thể phá giả định đó. Không có phép tính `hash(key) mod newP` nào **tự di chuyển những record đã nằm trong log cũ**.

### Trước khi tăng P cần quyết định

1. **Routing:** những producer nào dùng hash/serializer/partitioner và có đồng loạt cập nhật không?
2. **State:** state theo key hiện thuộc owner nào và di chuyển ra sao?
3. **Ordering:** event cũ ở partition P1 và event mới ở P5 có thể xử lý theo thứ tự nghiệp vụ nào?
4. **Checkpoint:** consumer đang ở vị trí nào trong từng partition cũ/mới?
5. **Historical replay:** backfill/reprocess cần định tuyến như thế nào để không tạo hai owner state?
6. **Sink:** kết quả có khóa/version idempotent để tránh ghi trùng khi replay không?
7. **Versioned contracts:** có cần một mốc chuyển đổi, dual-read/dual-write hoặc cutover barrier được kiểm soát không?
8. **Rollback:** nếu tăng P không cải thiện throughput thì có chiến lược phục hồi nào, nhất là khi broker không hỗ trợ giảm P trực tiếp?

Một số engine có thể **rescale state** với protocol checkpoint/savepoint; không nên suy tất cả broker, stream engine hay custom Java consumer đều tự làm đúng điều đó.

### Không nhầm tăng partition với tăng capacity sink

Nếu một transaction DB đang giữ lock trên cùng tài khoản, chia event account đó sang nhiều partition có thể **làm tăng xung đột** chứ không làm xử lý nhanh hơn. Một bài toán cần invariant per key có thể chỉ nên tăng throughput nhờ **nhiều key độc lập**, không bằng cách cố chia một key nóng thành nhiều writer đồng thời.

## 9. Quan hệ giữa số task, số partition và số đợt thực thi trong batch

Một batch có thể được chia thành 24 partition task; stage có 6 execution slots. Nếu các task có thời gian tương tự, scheduler có thể thực thi gần **bốn đợt**:

~~~text
24 tasks / 6 slots ≈ 4 waves

Wave 1: T0..T5
Wave 2: T6..T11
Wave 3: T12..T17
Wave 4: T18..T23
~~~

Đây là mô hình trực giác; trong thực tế các task có thời gian khác nhau nên không nhất thiết có những wave tách rời. Task ngắn kết thúc sẽ nhường slot cho task khác, còn một task skewed có thể làm thời gian hoàn thành toàn stage dài hơn dự đoán.

Với workload độc lập và `S>0`, số đợt tối thiểu chỉ theo **số lượng task** là:

\[
\left\lceil \frac{N_{\text{tasks}}}{S} \right\rceil
\]

Công thức này **không đủ** để ước lượng duration vì task có kích thước khác nhau, resource I/O, shuffle/sort, startup overhead và deadline.

### “Tạo thật nhiều partition” cũng có chi phí

- Mỗi partition có task metadata, file/offset/range, commit và đôi khi state riêng.
- Nhiều partition nhỏ gây **small-file problem**, nhiều request và overhead scheduler.
- Shuffle với nhiều partition có thể tăng số block/connection metadata, spill và file.
- Checkpoint của hàng nghìn partition có thể tốn nhiều thời gian và metadata hơn.
- Rebalance nhiều partition có thể phải di chuyển nhiều state owners.
- Partition quá nhỏ khiến chi phí khởi động task lớn hơn thời gian xử lý thực.

**Mục tiêu là đủ đơn vị công việc để sử dụng slot hiệu quả**, không phải tạo số partition lớn nhất có thể.

## 10. Kích thước phân vùng cần tính theo byte, CPU, state và latency

Hai partition chứa cùng **100.000 record** nhưng không nhất thiết có cùng chi phí:

- Partition A chứa record JSON 100 byte và chỉ filter nhẹ.
- Partition B chứa record JSON 50 KiB, cần parse nhiều field, enrich, join 1–N, và lưu state lớn.
- Partition C có số record ít nhưng toàn bộ cùng hot key, cần xử lý tuần tự và truy vấn DB chậm.
- Partition D có dữ liệu đến muộn yêu cầu cập nhật lại nhiều cửa sổ event time.

Do đó có thể đo mỗi partition theo:

| Đại lượng | Điều cần quan sát |
|---|---|
| Records/partition | Phân bố số bản ghi |
| Bytes/partition | Dung lượng thật sau decode/serialization |
| Processing CPU time | Chi phí chuẩn hóa, lọc, transform |
| State bytes/key cardinality | Bộ nhớ/disk giữ trạng thái |
| Shuffle bytes | Truyền mạng, spill/sort |
| Sink writes/partition | Tác động I/O và transaction |
| Task duration p50/p95/p99 | Skew và tail latency |
| Backlog age và lag | Trễ xử lý, khả năng bắt kịp nguồn |
| Checkpoint state/position size | Chi phí recovery |
| Recovery time | Một partition lỗi cần bao lâu để chạy lại |

Không chọn phân vùng chỉ theo **số record trung bình** nếu payload hoặc join fanout biến thiên mạnh. Phải xét cả **tải và thời gian phục hồi ở phần chậm nhất**.

## 11. Khóa phân vùng quyết định tính đúng của phép toán có trạng thái

Xử lý phân tán thường cần những phép:

- **Dedup:** cùng event ID phải được kiểm tra với cùng phạm vi state, hoặc qua một store duy nhất có unique constraint.
- **Group by:** mọi đóng góp cùng group key phải được merge đúng trước công bố.
- **Join:** hai phía theo khóa join phải gặp nhau hoặc được phục vụ bằng bảng broadcast/external lookup.
- **Session/window:** sự kiện cùng key/time liên quan phải dùng state phù hợp; event muộn được xử lý đúng.
- **Latest-state:** bản có version mới hơn không bị ghi đè bởi bản cũ ở worker khác.
- **Checkpoint:** vị trí đã đọc và state/sink commit phải đồng bộ.

Nếu dùng partition key là `eventId` ngẫu nhiên nhưng cần tính trạng thái `customerId`, sự kiện cùng khách có thể phân tán tới nhiều worker và tạo các bản state cục bộ không đầy đủ.

### Local aggregation và global merge

Một phép tổng hợp doanh thu theo `region` có thể xử lý **mọi chunk nguồn độc lập** để tạo partial:

~~~text
Source chunk A: VN=100, SG=25
Source chunk B: VN=50,  SG=75
Source chunk C: SG=20

Global merge:
  VN = 100+50 = 150
  SG = 25+75+20 = 120
~~~

Phép `BigDecimal::add` phù hợp để cộng partial cùng loại tiền và theo chính sách scale; phải đảm bảo mỗi event/partial được tính **một lần về logic** dù có retry. Với average phải giữ `sum+count`, không cộng trung bình cục bộ. Với exact distinct không cộng distinct count của từng partition nếu cùng khóa xuất hiện nhiều nơi.

Một **repartition theo `region`** trước stage global reduce có thể đưa các partial cùng vùng về cùng owner, nhưng sẽ có chi phí shuffle; nếu số vùng rất ít, một reducer nóng có thể thành bottleneck. Nên cân bằng giữa local combine, shuffle partitions và phân bố thực tế.

## 12. Java 17: thực thi các partition độc lập và gộp partial result

Ví dụ này minh họa **một batch hữu hạn đã chia thành bốn partition input**; mỗi task xử lý một partition bằng **Java Stream API** rồi trả partial aggregate. Dùng một pool **hai slot** để thấy số partition lớn hơn số task có thể chạy cùng lúc. Đặt trong `PartitionAggregateDemo.java`:

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.stream.Collectors;

public final class PartitionAggregateDemo {

    record Sale(String eventId, String region, BigDecimal amount) {}

    record Partial(
            int partitionId,
            int inputCount,
            Map<String, BigDecimal> amountByRegion) {}

    static Partial processPartition(
            int partitionId, List<Sale> events) {

        for (Sale event : events) {
            if (event == null
                    || event.eventId() == null
                    || event.eventId().isBlank()
                    || event.region() == null
                    || event.region().isBlank()
                    || event.amount() == null
                    || event.amount().signum() < 0) {
                throw new IllegalArgumentException(
                        "Invalid sale in P" + partitionId);
            }
        }

        Map<String, BigDecimal> local = events.stream()
                .collect(Collectors.groupingBy(
                        Sale::region,
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                Sale::amount,
                                BigDecimal::add)));

        return new Partial(
                partitionId, events.size(), Map.copyOf(local));
    }

    static Sale sale(String id, String region, String amount) {
        return new Sale(id, region, new BigDecimal(amount));
    }

    public static void main(String[] args) throws Exception {
        Map<Integer, List<Sale>> partitions = Map.of(
                0, List.of(
                        sale("E1", "VN", "100.00"),
                        sale("E2", "SG", "25.00")),
                1, List.of(
                        sale("E3", "VN", "50.00")),
                2, List.of(
                        sale("E4", "SG", "75.00"),
                        sale("E5", "SG", "20.00")),
                3, List.of()
        );

        // Hai worker slots xử lý lần lượt bốn partition tasks.
        ExecutorService pool = Executors.newFixedThreadPool(2);
        List<Future<Partial>> futures = new ArrayList<>();

        try {
            for (int partitionId : new TreeMap<>(partitions).keySet()) {
                List<Sale> snapshot = partitions.get(partitionId);
                futures.add(pool.submit(
                        () -> processPartition(partitionId, snapshot)));
            }

            Map<String, BigDecimal> totals = new TreeMap<>();
            int inputCount = 0;

            // Chờ mỗi task trả kết quả thành công; Future.get()
            // truyền exception của task về coordinator.
            for (Future<Partial> task : futures) {
                Partial partial = task.get();
                inputCount += partial.inputCount();
                partial.amountByRegion().forEach(
                        (region, amount) ->
                                totals.merge(
                                        region, amount, BigDecimal::add));
            }

            if (inputCount != 5) {
                throw new IllegalStateException(
                        "Unexpected input count: " + inputCount);
            }

            System.out.println("INPUT_COUNT=" + inputCount);
            System.out.println("TOTALS=" + totals);
        } finally {
            pool.shutdown();
        }
    }
}
~~~

Kết quả:

~~~text
INPUT_COUNT=5
TOTALS={SG=120.00, VN=150.00}
~~~

### Điều gì ví dụ chứng minh và chưa chứng minh?

- `partitions.size() == 4`, nhưng pool chỉ có **hai worker threads** nên tối đa hai task được chạy cùng lúc.
- Partition 3 rỗng vẫn tạo một task ngắn trong ví dụ; engine thực tế có thể tối ưu bỏ qua task rỗng nếu biết chắc phạm vi nguồn đã chốt.
- Mỗi task tạo một `Map` partial cục bộ; không ghi vào shared `HashMap` mutable từ nhiều thread.
- `Future.get()` khiến coordinator chờ kết quả và quan sát lỗi, không âm thầm merge partial chưa hoàn tất.
- Global merge dùng khóa region, không giả định input partition đã được partition theo region.
- Nếu một partition lỗi, coordinator **không** có kết quả hoàn chỉnh. Production cần xác định retry/idempotency và không publish output từ subset.
- Mã giả định `eventId` là duy nhất trong năm fact và snapshot input không đổi; **chưa** triển khai dedup xuyên partition.
- `newFixedThreadPool(2)` giới hạn worker nhưng dùng queue executor có capacity rất lớn mặc định; demo chỉ submit bốn task. Với hàng triệu partition tasks phải dùng scheduler có bounded admission/in-flight.
- Không có broker, checkpoint hay sink bền vững. Đây là minh họa **quan hệ partition/task/slot và phép merge**, không phải exactly-once production implementation.

### Nếu tăng pool lên 8 thread?

Bốn partition tasks không biến thành tám công việc độc lập. Mức song song hữu ích của stage này vẫn tối đa bốn task, thậm chí chỉ ba task có input không rỗng. Tuy nhiên, nếu mỗi partition chứa một workload độc lập có thể chia nhỏ thành nhiều subtask (ví dụ các dải byte của file bất biến), có thể thiết kế stage khác để tận dụng thêm slot — **phải thay đổi cách chia công việc**, không chỉ đổi số thread.

## 13. Repartition và shuffle thay đổi khả năng song song của stage sau

Một luồng fact ban đầu được partition theo `orderId` nhưng cần tổng hợp theo `region`:

~~~text
INPUT partition theo orderId        SHUFFLE partition theo region

P0: VN, SG, VN    ---\
P1: SG, VN, US    ---->   Q0: VN, VN, VN, ...
P2: VN, US, SG    ---->   Q1: SG, SG, SG, ...
P3: SG, VN, US    ---/    Q2: US, US, US, ...
~~~

**Map stage** xử lý theo source partition. **Shuffle** chuyển dữ liệu hoặc partial đến owner theo `region`. **Reduce** phải gộp mọi đóng góp cùng vùng trước khi công bố kết quả cuối.

Nếu source có 32 partition nhưng sau shuffle chỉ có **ba group keys** VN, SG, US, dù target cấu hình 16 partition và có 32 slots, **tối đa ba destination partitions** có key được ánh xạ vào; thậm chí ít hơn nếu các key hash cùng một partition. Một region nóng vẫn có thể chiếm phần lớn CPU.

### Local combine giảm chi phí shuffle

~~~text
Source P0: VN=2, SG=1
Source P1: VN=3, SG=4
Source P2: VN=1, US=2

Local partials -> shuffle by region -> global merge:
VN=6, SG=5, US=2
~~~

Local combine chỉ đúng khi phép merge có ngữ nghĩa phù hợp. `count` và `sum` có thể cộng partials; `average` phải ghép `sum + count`; exact distinct không được cộng số distinct cục bộ. Một partial đã ghi bởi attempt lỗi không được cộng lại cùng partial của attempt retry.

## 14. Join phân tán: co-partition, repartition và broadcast

Hai nguồn có thể được partition bằng các key khác nhau:

~~~text
Orders:    partition key=(tenantId,orderId)
Customers: partition key=(tenantId,customerId)
~~~

Nếu join theo customer, record liên quan không tự ở cùng worker.

| Chiến lược | Ý tưởng | Điều kiện/đánh đổi |
|---|---|---|
| **Repartition** | Chia lại một hoặc hai phía theo `(tenantId,customerId)` | Network/shuffle và state migration |
| **Co-partition** | Dùng cùng join key, serializer, partitioner, partition mapping và co-location | Phải kiểm tra cấu hình và version |
| **Broadcast reference** | Gửi bảng nhỏ đến mọi worker | RAM nhân theo worker, nhất quán snapshot |
| **External lookup** | Tra DB/indexed state store theo key | QPS, timeout, cache freshness |
| **Sort-merge** | Sort hai phía rồi merge | Sort/spill và bộ nhớ |
| **Temporal join** | Tra tham chiếu có hiệu lực theo event time | History, window, late data và correction |

**Cùng số partition chưa đủ để co-partition.** Hai nguồn có P=8 nhưng một nguồn hash Java object còn nguồn kia hash UTF-8 bytes hoặc bỏ tenant khỏi key vẫn có thể route khác nhau.

Join 1–N có thể làm output tăng mạnh so với input. Cần kiểm tra grain, cardinality, fanout, null key và chính sách unmatched trước khi tổng hợp doanh thu.

## 15. Quan hệ giữa source partitions và consumer group

Trong mô hình một owner của mỗi broker partition tại một thời điểm:

~~~text
Topic X: 6 partitions
Group G: 3 consumers

A -> P0, P3
B -> P1, P4
C -> P2, P5

Tăng group lên 8 members:
  tối đa 6 members có partition của topic X;
  các member còn lại có thể idle với topic này.
~~~

Một worker sở hữu hai partition **không nhất thiết** chạy hai threads; nó có thể multiplex poll hoặc dùng subtask nội bộ. Nếu consumer group subscribe **nhiều topic**, tổng partition có thể lớn hơn riêng P của topic X.

Tăng consumer count khi đã đủ một member/partition thường không làm tăng số owner đọc hữu ích của topic đó. Nếu CPU transform ở downstream bị nghẽn, có thể tách stage xử lý hoặc repartition, nhưng phải giữ hợp đồng về thứ tự, state, ACK và checkpoint.

## 16. Một partition vẫn có thể phát sinh nhiều phép xử lý async

Một owner P0 có thể đọc E10, E11, E12 rồi gọi lookup API bất đồng bộ:

~~~text
P0 owner:
  E10 -> lookup A --------\
  E11 -> lookup B --\      \
  E12 -> lookup C ----\     \
                       completion order có thể: E11, E12, E10
~~~

Dù chỉ có **một partition owner**, vẫn có nhiều I/O in-flight. Nhưng:

- Nếu các event cập nhật cùng account bằng delta, áp dụng kết quả sai version sẽ phá trạng thái.
- Nếu E12 ghi sink trước E11, checkpoint không được vượt E11 khi E11 chưa an toàn.
- Cần giới hạn in-flight và retry queues để không tạo bộ nhớ vô hạn.
- Nếu khác business keys độc lập, có thể xử lý song song mà không cần global lock.

Phải phân biệt **số owner đọc**, **số operation in-flight**, **mức song song CPU** và **mức đồng thời commit sink**. Công thức `min(P_active,S)` áp dụng cho **task partition-exclusive**, không phải mọi operation I/O nội bộ.

## 17. Checkpoint theo partition và committed frontier

Một checkpoint có thể ghi:

~~~json
{
  "consumerGroup": "sales-aggregator",
  "positions": [
    {"topic": "orders", "partition": 0, "nextOffset": 103},
    {"topic": "orders", "partition": 1, "nextOffset": 211},
    {"topic": "orders", "partition": 2, "nextOffset": 75}
  ]
}
~~~

Mỗi offset thuộc **topic/partition**; không lấy `max=211` áp cho P0/P2 và không so offset của các partition để suy ra event nào xảy ra trước.

Với P0, giả sử các vị trí trước offset 10 đã xử lý an toàn:

~~~text
offset 10: sink COMMITTED
offset 11: vẫn đang xử lý
offset 12: sink COMMITTED

Checkpoint kiểu nextOffset an toàn: 11, không phải 13.
~~~

Chỉ khi 11 an toàn mới được tiến qua 12. Log có thể có offset gaps do compaction/isolation; frontier phải tuân thủ semantics nguồn, không giả định offset quan sát luôn liền kề.

| Mốc | Ý nghĩa |
|---|---|
| Fetched | Broker đã gửi dữ liệu |
| Admitted | Đã đưa vào queue/worker |
| Processed | Chạy logic trong runtime |
| Sink committed | Output bắt buộc ghi an toàn |
| Source checkpointed | Vị trí nguồn được lưu để khôi phục |
| Watermark | Tiến độ **event time**, không phải offset |

Một checkpoint không được vượt output/state còn thiếu. Nếu source và sink ở hai storage khác nhau, cần transaction/coordinated checkpoint hoặc một chiến lược idempotent bảo đảm recovery, không chỉ gọi hai API theo thứ tự trong code.

## 18. Rescale và tái phân phối keyed state

Một số state không thể tạo mới bằng cách tăng số worker:

| State | Phạm vi | Rủi ro |
|---|---|---|
| Event dedup | Namespace + event ID | Owner mới thiếu lịch sử, đếm trùng |
| Entity state | `(tenantId,entityId)` | Áp bản cũ ghi đè bản mới |
| Window aggregate | `(groupKey,windowId)` | Mất partial hoặc late correction |
| Session state | Key + thời gian phiên | Tách phiên sai |
| Temporal reference | Reference key + valid-time history | Lookup quá khứ sai |
| Source positions | Topic/partition/group | Reset offset sai |
| Result revision | Stable output key | Writer mới ghi lùi version |

Một quy trình thay đổi mức song song:

1. Ghi routing/partitioning version và source snapshot/log positions.
2. Chốt checkpoint/savepoint/barrier tương thích với state và sink.
3. Di chuyển keyed state tới owner mới; không chỉ khởi tạo Map rỗng.
4. Fence owner cũ bằng epoch/lease/conditional commit.
5. Khôi phục owner mới từ checkpoint và tiếp tục source positions.
6. Xử lý replay với ID/version/idempotency.
7. Đối soát số key, count, aggregate, state bytes và lag.

Một số engine dùng **virtual partitions/key groups** độc lập với task count: ví dụ 128 key groups chia cho 8 tasks, rồi phân lại cho 16 tasks mà không cần đổi key→group hash. Đây là một kiến trúc hỗ trợ rescaling, **không** mặc định mọi ứng dụng Java/broker đều có.

### Zombie worker

Worker A có thể bị coi là chết nhưng vẫn ghi DB, trong lúc worker B nhận partition. Chỉ tăng số worker/partition không cấm A ghi. Cần fencing hoặc conditional update để không có hai owner cùng commit sai state.

## 19. Event-time windows và source partitions là hai chiều khác nhau

Một event:

~~~text
customerId = C7
eventTime  = 10:04:59
region     = VN
sourcePosition = topic/P3/offset=180
~~~

Nó có source partition P3, key state C7, tumbling window `[10:00,10:05)` và group VN. **Đổi P không đổi window membership**. Một window có thể nhận event từ nhiều source partitions; một partition chứa nhiều windows.

Một windowed aggregate phân tán thường:

1. Parse/validate/dedup nguồn per partition.
2. Gán window theo event time và timezone.
3. Repartition theo `(groupKey,windowId)` hoặc local combine.
4. Merge partials và kiểm tra tính đầy đủ.
5. Công bố theo watermark/allowed lateness, hỗ trợ correction nếu cần.
6. Checkpoint window state và source positions nhất quán.

Một partition chậm/idle có thể giữ watermark chung theo chính sách engine. Không được tự đánh dấu idle rồi loại event chưa đọc. **Watermark không phải checkpoint**, cũng không phải cách làm backlog biến mất.

## 20. Backpressure và ngân sách bộ nhớ khi tăng P

~~~text
Source partitions -> fetch buffers -> task queues
                  -> keyed/window state -> shuffle buffers
                  -> sink queues -> retry/DLQ queues
~~~

Nếu mỗi partition/task được cấp buffer riêng, tăng P từ 16 lên 256 có thể tăng metadata/RAM ngay cả khi tổng event không đổi.

\[
M_{\text{total}}\approx
M_{\text{input}}+M_{\text{in-flight}}+M_{\text{keyed state}}+
M_{\text{shuffle}}+M_{\text{sink queues}}+M_{\text{runtime}}.
\]

`ArrayBlockingQueue<>(1000)` chỉ giới hạn **số item chờ**, không tự giới hạn byte mỗi item, output fanout của `flatMap` hay số future ngoài queue.

Nếu source đọc 100.000 records/s còn sink chỉ commit 30.000 records/s, tăng P/consumer thường khiến backlog tăng nhanh hơn. Cần bounded queues/in-flight, backpressure về nguồn, retry có giới hạn và giám sát retention.

Một hot partition cũng có thể chiếm hết global queue, làm partition nhẹ bị đói. Có thể dùng quota/per-partition scheduling, nhưng cần **giới hạn tổng**: 500 partitions × 10.000 slots mỗi partition = 5 triệu slots lý thuyết.

## 21. Chọn P theo throughput mục tiêu và phép đo

Một cách **ước lượng sơ bộ** là đo throughput bền vững của **một partition task thực tế**, dưới cùng pipeline và cùng chi phí sink:

- Throughput mục tiêu `T_target = 4.000 events/s`.
- Một task partition-exclusive xử lý và **commit** bền vững khoảng `250 events/s` khi đủ dữ liệu và ít skew.
- Source, sink, network và database có thể đáp ứng hơn 4.000 events/s.
- Có đủ slots cho các task cùng chạy.

Mô hình lý tưởng:

\[
P_{\min,\mathrm{ideal}}
=\left\lceil\frac{T_{\mathrm{target}}}
{T_{\mathrm{per-partition}}}\right\rceil
=\left\lceil\frac{4000}{250}\right\rceil=16.
\]

**Không được gọi P=16 là chắc chắn đạt 4.000 events/s.** Khi nhiều task cùng dùng chung DB, throughput mỗi task có thể giảm; khi key skew mạnh chỉ một phần P có data; khi sink quá tải, `T_sink` vẫn không đổi.

### Quy trình chọn P và số slots

1. **Xác định SLA:** throughput, p95/p99 latency, recovery time, yêu cầu batch completion và độ trễ stream.
2. **Chốt correctness contract:** per-key ordering, version, dedup scope, window/event time, join cardinality và exactly-once effect tại sink nào.
3. **Đo baseline:** input rate, sink committed rate, CPU, heap, queue wait, partition lag, shuffle bytes, checkpoint duration.
4. **Tìm bottleneck:** source partitions, CPU transform, network shuffle, keyed state, global reducer hay sink.
5. **Xác định tác vụ có thể chia nhỏ:** file range, chunk, key-group, partition hoặc local partial.
6. **Ước tính P/slots với headroom** và theo phân bố load thật, không chỉ trung bình.
7. **Đánh giá chi phí tăng P:** task metadata, number of buffers, files, network connections, state migration và recovery.
8. **Benchmark nhiều cấu hình** cùng input snapshot và workload peak; đo throughput **đã commit** và đúng dữ liệu, không chỉ số event đã đọc.
9. **Thử lỗi và scale:** worker chết, rebalance, replay, sink pause, hot key và expired source retention.
10. **Quản lý version rollout:** thay partitioner/serializer/source partitions theo quy trình có rollback và đối soát.

### Chọn quá ít và quá nhiều P

| Quá ít partition | Quá nhiều partition |
|---|---|
| Không đủ task để dùng slots | Overhead task scheduling và metadata tăng |
| Một partition lớn retry lâu | Nhiều small files, shuffle blocks |
| Một hot partition có thể giữ tail latency | Buffer và state handles nhiều |
| Thêm worker không tận dụng được source | Rebalance/checkpoint phức tạp |
| Ít cơ hội chia tải nếu source cho phép | Chi phí vận hành lớn so với dữ liệu |

**Mục tiêu là đủ độ hạt để chia tải và phục hồi**, không phải cấu hình P lớn nhất.

## 22. Amdahl's Law: có đủ phân vùng vẫn chưa tăng tốc tuyến tính

Một công việc cố định có phần không thể song song hóa `s`, ngay cả khi tăng số đơn vị xử lý `N`, speedup lý tưởng vẫn bị chặn:

\[
\operatorname{Speedup}(N)
\le\frac{1}{s+(1-s)/N}.
\]

Nếu `s=0,2`, khi N rất lớn, speedup lý tưởng tiến tới `1/0,2=5`. Đây là **mô hình cho fixed-size workload**, không phải cam kết throughput streaming. Mô hình chưa tính chi phí serialization, shuffle, network, GC, coordination, lock contention và state.

Thực tế:

- Thêm P có thể tăng số tác vụ đọc/map hữu ích.
- Shuffle có thể chuyển bottleneck sang network hoặc disk spill.
- Reduce theo vài hot keys có thể vẫn gần như tuần tự.
- Sink thường có số kết nối/transaction giới hạn.
- Tăng concurrency có thể làm contention nặng hơn và **giảm** throughput.

Cần đo **critical path, tail task duration và end-to-end commit throughput**, không chỉ thời gian task map.

## 23. Ba kịch bản quyết định cách mở rộng

### A. Đang thiếu execution slots

~~~text
P_active = 24
S = 4
Các task có tải tương đối đồng đều
CPU worker gần 100%
Sink còn dư năng lực
~~~

Có thể tăng slots từ 4→8→12 và đo throughput/latency; đã có nhiều partition độc lập nên **không cần tăng P trước**. Nếu CPU vẫn không đầy nhưng task đợi network, phải kiểm tra I/O concurrency thay vì chỉ tăng CPU cores.

### B. Thiếu partition độc lập

~~~text
P_active = 4
S = 16
Bốn task đều CPU-bound
Source/sink/network còn dư năng lực
~~~

Tăng slots lên 32 không tự tạo thêm bốn nguồn đọc. Có thể xem xét tăng source partitions hoặc **tách transform thành stage có các subtask độc lập**. Nếu cùng entity key có các delta bắt buộc tuần tự, không được chia tùy tiện rồi áp sai version. Cần đánh giá migration và checkpoint trước khi thay P của nguồn đang hoạt động.

### C. Nhiều partition nhưng hot key và sink nghẽn

~~~text
P_active = 64
S = 32
P7 nhận 70% traffic
DB sink gần tối đa write capacity
~~~

Tăng P từ 64 lên 128 có thể không giúp hot key hay sink. Ưu tiên profile P7, tối ưu per-key state, local combine khi phép toán cho phép, giảm số lần ghi, mở rộng sink hoặc backpressure từ downstream.

**Năm câu hỏi quyết định:** có đủ active partitions? Có đủ slots? Có skew/hot key? Sink còn headroom? Thay đổi P có giữ state/order/checkpoint đúng không?

## 24. Retry, commit và tính đúng không phụ thuộc trực tiếp vào P

Ví dụ một partition task gặp lỗi:

~~~text
Đọc event E100
  -> tính aggregate
  -> sink ghi +100 thành công
  -> CRASH trước checkpoint

Restart từ checkpoint cũ
  -> đọc E100 lại
  -> nếu sink lại +100, tổng bị nhân đôi
~~~

Ngược lại, nếu checkpoint được lưu trước sink commit, crash có thể làm event **bị bỏ qua** mà chưa có output.

Cần một giải pháp phù hợp với ranh giới hệ thống: transaction phối hợp, idempotent upsert theo event/result ID và revision, durable staging + atomic publish hoặc giao thức checkpoint/state/sink được engine hỗ trợ.

Với batch, retry task P3 attempt 1/2 là **hai attempt cùng phạm vi partition/chunk**, không phải hai partition mới. Partial aggregate có thể mang khóa ổn định `(runId,stageId,partitionId,chunkRange,policyVersion)`; coordinator chọn một attempt hợp lệ theo protocol để merge một lần về logic.

Với streaming nhiều nguồn, cần snapshot/commit positions theo **từng source partition**, cộng state dedup/window/reference và sink. Tăng P hoặc tăng workers **không tự tạo exactly-once** tại một hệ thống ngoài.

## 25. Metric để chẩn đoán giới hạn song song

| Metric | Câu hỏi |
|---|---|
| `partition_count_configured` | Được cấu hình bao nhiêu partition? |
| `partition_count_active` | Bao nhiêu partition đang có việc? |
| `task_slots_available` / `task_slots_busy` | Có bao nhiêu slot, bao nhiêu đang bận? |
| `partition_assignment_count` | Worker sở hữu bao nhiêu P? |
| `task_queue_wait_seconds` | Task chờ slot bao lâu? |
| `partition_records_per_second` | Partition nào nóng? |
| `partition_bytes_per_second` | Byte load có đồng đều không? |
| `partition_lag_records` | Partition nào còn backlog? |
| `partition_oldest_unprocessed_age_seconds` | Backlog đã chờ bao lâu? |
| `task_duration_seconds` | p50/p95/p99 task runtime |
| `partition_skew_ratio` | Tỷ lệ max/median hoặc p99/p50 tải |
| `shuffle_bytes_total` / `shuffle_spill_bytes_total` | Chi phí repartition |
| `keyed_state_bytes` | State có lớn ở hot owners không? |
| `state_restore_seconds` | Rescale/rebalance tốn bao lâu? |
| `checkpoint_duration_seconds` / `checkpoint_failures_total` | Chi phí và lỗi checkpoint |
| `consumer_group_rebalances_total` | Assignment có thay đổi nhiều? |
| `sink_committed_records_per_second` | Throughput đã ghi bền vững |
| `worker_cpu_utilization` / `worker_heap_used_bytes` | Giới hạn CPU/RAM |
| `backpressure_seconds_total` | Upstream bị giảm tốc bao lâu? |
| `result_reconciliation_failures_total` | Merge/retry có sai kết quả? |

Không đưa `customerId`, `orderId`, `eventId` có cardinality cao vào metric labels. Khi điều tra hot key, dùng log/trace/audit có quyền truy cập phù hợp.

### Diễn giải kết hợp

- **Slot busy thấp, lag cao:** có thể ít active partitions, skew, blocked I/O hoặc scheduling.
- **Slot busy cao, lag cao:** có thể thiếu CPU hoặc sink/downstream bottleneck.
- **P cấu hình cao, P active thấp:** khóa ít, phân bố lệch hoặc source idle.
- **CPU thấp, sink write latency cao:** tăng worker chưa chắc có ích.
- **Checkpoint tăng lâu sau khi tăng P:** có thể overhead state/metadata đang chiếm SLA.
- **Rebalance liên tục:** scale out thiếu ổn định, cần xử lý ownership/state.

Không kết luận chỉ từ “cluster có 20 workers”. Cần quan sát **active tasks, partition skew và throughput commit**.

## 26. Ma trận kiểm thử số phân vùng và parallelism

| Ca kiểm thử | Tình huống | Kỳ vọng |
|---|---|---|
| P lớn hơn slot | P=8, S=4 | Tối đa 4 partition-exclusive tasks đồng thời |
| Slot lớn hơn P | P=4, S=12 | Không tự có 12 source tasks |
| Partition rỗng | P=12, active=5 | Effective concurrency bị chặn bởi active work |
| Consumer count vượt P | P=4, group=10 | Có members idle với topic này |
| Một worker nhiều P | P=8, consumers=2 | Một worker xử lý nhiều partitions |
| Một partition lỗi | P3 FAILED | Không publish FULL khi P3 bắt buộc |
| Retry attempt | P3 attempt 1/2 | Một partial logic được merge |
| Cùng key cùng config | Account A có nhiều events | Route ổn định theo version phân vùng |
| Tăng P | 8→16 | Phát hiện remap và migration state/order |
| Đổi serializer | Key bytes khác | Routing phải được kiểm tra lại |
| Multi-tenant | T1/O7, T2/O7 | Không nhập nhầm state |
| Hot key | Một customer 90% traffic | Skew rõ; P tăng không tự chia hot key |
| Hash collision | Hai keys vào cùng P | Đúng nghiệp vụ dù throughput giảm |
| Key cardinality thấp | 3 regions, reduce P=16 | Không suy 16 reduce tasks đều bận |
| Local sum/global merge | Partial nhiều P | Tổng bằng reference tuần tự |
| Average partial | Kích cỡ chunk khác nhau | Ghép sum/count, không average(averages) |
| Exact distinct | Cùng event ID qua P0/P1 | Không cộng local distinct counts |
| Join khác key | Order by orderId, customer by customerId | Repartition/broadcast đúng |
| Co-partition mismatch | Cùng P nhưng hash khác | Không giả định co-location |
| Async offset xử lý lệch | P0: 10/12 done, 11 pending | Next checkpoint không vượt 11 |
| Cross-partition offsets | P0/50 và P1/20 | Không có thứ tự toàn cục |
| Window boundary | Event đúng 10:05 | Thuộc `[10:05,10:10)` |
| Watermark partition idle | Một P tạm không có event | Finality/late data theo engine policy |
| Rebalance | A → B | Restore state/offset và fence A |
| Zombie worker | A ghi sau mất quyền | Conditional write ngăn lỗi |
| Retention hết | Checkpoint ngoài log còn lưu | Fail/resnapshot/backfill |
| Sink nghẽn | Source nhanh hơn sink | Backpressure, bounded queues |
| P quá lớn | 10.000 partitions, data ít | Đo task/metadata/small-file overhead |
| State rescale | 4→8 task owners | Không mất keyed/window state |
| Empty snapshot | Source finalized không record | Run hoàn tất rỗng đúng policy |
| Java demo | 5 sales / 4 partitions | `SG=120.00`, `VN=150.00` |
| Completion order thay đổi | Different scheduler interleavings | Same business result |
| Crash sau sink commit | Event replay | Không double count |
| Checkpoint trước sink | Crash tại ranh giới | Test phát hiện mất output |

### Property-based test và đối soát

Với một snapshot hữu hạn phân vùng **không chồng lấn**:

~~~text
union(partitionRecords) = originalSnapshot (theo multiset)
sum(partitionInputCounts) = originalInputCount
everySourcePosition belongs to exactly one manifest range
repartition does not alter business values
merge(exactlyOneCommittedPartialPerPartition)
    = singleThreadReferenceResult
~~~

Nếu hai source rows có cùng event ID trước dedup, kiểm tra tính đầy đủ vật lý bằng **source position/multiset**, không chỉ dùng Set event IDs vì có thể che việc đọc thiếu hoặc trùng.

## 27. Những sai lầm thường gặp

1. **Số partition bằng số thread.** Task, owner và slot là khái niệm khác.
2. **Tăng workers luôn tăng throughput.** Có thể thiếu active partitions hoặc sink bottleneck.
3. **Tăng P tự chia hot key.** Cùng entity key vẫn có thể chỉ thuộc một owner.
4. **P cấu hình luôn bằng P có dữ liệu.** Nhiều partition có thể rỗng.
5. **So offset giữa partition.** Không có global order từ số offset.
6. **Nhầm số phân vùng với distinct key count.** Key có thể cùng P và số key ít.
7. **Dùng Java `hashCode` làm broker wire partitioner chuẩn.** Khác encoding/algorithm.
8. **Nối composite key thiếu escaping/namespace.** Có thể ghép nhầm entities.
9. **Đổi P không xét state/ordering.** Record cũ không tự chuyển partition.
10. **Backfill không lưu partitioner version.** Phân phối replay có thể khác.
11. **Tạo quá nhiều partition nhỏ.** Tốn task metadata, checkpoint và small files.
12. **Dùng chunk theo số dòng rồi suy dedup đúng.** Duplicate có thể xuyên chunk.
13. **Coi local aggregate là final.** Quên merge toàn cục.
14. **Cộng local average/distinct counts.** Sai theo toán học.
15. **Join hai nguồn chỉ vì cùng P.** Key/serializer có thể khác.
16. **Async xử lý rồi checkpoint fetched offset.** Bỏ event chưa commit.
17. **Không fence zombie worker.** Owner cũ và mới cùng sửa state.
18. **Dùng queue không bounded.** Tăng P khiến heap quá tải.
19. **Tăng P khi sink đã đầy.** Chỉ tăng backlog/retention risk.
20. **Gán event-time window theo processing time sau repartition.** Sai window.
21. **Bỏ qua log retention khi lag tăng.** Mất khả năng replay.
22. **Giữ state theo hostname JVM.** State không tự theo partition khi rebalance.
23. **Không tính join/flatMap fanout.** Output lớn hơn input rất nhiều.
24. **Đếm retry attempt như partition mới.** Double count.
25. **Chỉ đo CPU cluster trung bình.** Không thấy skew/tail latency.
26. **Dùng mô hình lý tưởng như bảo đảm hiệu năng.** Bỏ qua contention/I/O.
27. **Gọi exactly-once chỉ vì có checkpoint.** Cần protocol state/sink thực.
28. **Dùng parallelism và P như một biến duy nhất.** Chúng có thể độc lập theo stage.

## 28. Checklist chọn P và mức song song

- [ ] Đã xác định stage, đơn vị task, partition ownership và khả năng chia việc.
- [ ] Đã đo `P_configured`, `P_active`, slots và số task thực sự chạy.
- [ ] Đã tìm bottleneck nguồn, transform, shuffle, join, state và sink.
- [ ] Đã kiểm tra per-key ordering, version, dedup và tính kết hợp của phép merge.
- [ ] Partition key bao gồm tenant/namespace, có encoding canonical.
- [ ] Đã tính cardinality, skew, hot key và tail latency.
- [ ] Phân biệt một owner/partition với nhiều async in-flight operations.
- [ ] Đã xét mức song song riêng của source/map/shuffle/join/reduce/sink.
- [ ] Với join, đã chọn repartition, co-partition, broadcast hoặc external lookup.
- [ ] Với aggregate, đã xác định global merge đúng cho sum/count/average/distinct/window.
- [ ] Đã đo overhead của P lớn: metadata, buffers, small files và checkpoint.
- [ ] Batch có manifest, stable IDs và partial commit idempotent.
- [ ] Streaming checkpoint theo từng partition, không vượt safe frontier.
- [ ] Window dùng event time, watermark, allowed lateness và state retention đúng.
- [ ] Có kế hoạch migration khi đổi P: partitioner version, state, cutover và rollback.
- [ ] Rebalance có state restore và fencing zombie owners.
- [ ] Có bounded queues, backpressure và theo dõi retention khi sink chậm.
- [ ] Có metric active partitions, busy slots, skew, lag và throughput commit.
- [ ] Đã test retry, crash, duplicate, hot key, state conflict và input rỗng.
- [ ] Đã so kết quả phân tán với reference tuần tự trên cùng snapshot.
- [ ] Không tuyên bố tăng P tốt hơn khi chưa benchmark bottleneck và tính đúng.

**Ghi nhớ:** Số phân vùng tạo ra **các phạm vi dữ liệu có thể chia việc**, còn mức song song thực tế phụ thuộc số task có dữ liệu, execution slots, cách lập lịch, skew, state và bottleneck của từng stage. Với stage có **một owner/task mỗi partition**, mức đồng thời thường bị giới hạn bởi `min(active partitions, available slots)`, nhưng không suy throughput trực tiếp từ công thức đó. Trong **DATA_PROCESSING**, scale đúng phải cân bằng **độ hạt partition, thứ tự theo khóa, shuffle/join/aggregation, backpressure và checkpoint/sink commit** để giữ kết quả đúng qua batch, streaming, rebalance và thay đổi số worker.

