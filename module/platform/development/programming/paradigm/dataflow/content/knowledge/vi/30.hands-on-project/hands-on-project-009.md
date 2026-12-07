
# Bổ sung lưu trạng thái, checkpoint và phát lại sau lỗi

## 1. Bối cảnh dự án

Bạn được giao mở rộng một pipeline dataflow xử lý sự kiện đơn hàng. Pipeline đọc event từ source có partition và offset, cập nhật trạng thái tổng hợp theo khách hàng, sau đó gửi kết quả sang sink.

Phiên bản ban đầu chỉ giữ state trong memory. Khi worker hoặc JVM dừng đột ngột, state mất và pipeline không biết nên đọc lại source từ vị trí nào. Nếu khởi động lại từ đầu, hệ thống có thể tính trùng; nếu tiếp tục từ offset mới nhất mà state chưa được lưu, dữ liệu có thể bị bỏ sót.

Dự án này bổ sung ba khả năng phối hợp với nhau:

- **State persistence:** lưu trạng thái xử lý ra storage bền vững.
- **Checkpoint:** chụp nhất quán state, vị trí source và output đang chờ.
- **Replay/recovery:** khôi phục checkpoint hợp lệ, phát lại output chưa được xác nhận và đọc tiếp source từ offset đã lưu.

Bạn sẽ xây dựng một phiên bản nhỏ có thể chạy và kiểm thử trong một JVM trước, sau đó mở rộng sang nhiều worker hoặc nhiều stage. Thiết kế cần làm rõ ranh giới giữa state đã xử lý, output đã commit và record cần replay sau lỗi.

## 2. Mục tiêu và kết quả cần bàn giao

Sau dự án, pipeline phải đáp ứng các mục tiêu sau:

1. Xử lý event có thứ tự trong từng source partition.
2. Duy trì state tổng hợp theo customer ID.
3. Lưu `nextOffset` cho từng partition cùng snapshot state.
4. Tạo checkpoint có generation, schema version và checksum.
5. Chỉ công nhận checkpoint sau khi dữ liệu snapshot đã được ghi bền vững.
6. Giữ output chưa xác nhận trong checkpoint để có thể phát lại.
7. Phát lại output bằng ID xác định để sink loại bỏ lần ghi trùng.
8. Khôi phục state và offset từ checkpoint mới nhất còn hợp lệ.
9. Phát hiện checkpoint hỏng và fallback về checkpoint trước đó.
10. Kiểm thử crash ở các điểm quan trọng trong quy trình commit.
11. Theo dõi tuổi checkpoint, thời gian recovery, replay count và số output pending.
12. Giải thích rõ guarantee của hệ thống: at-least-once, effectively-once hay exactly-once.

### 2.1. Phạm vi phiên bản đầu

Phiên bản đầu sử dụng:
- Java 17 trở lên để dùng record và collection factory methods trong ví dụ.
- Một job xử lý event đơn hàng.
- Source logic có hai partition.
- Một stateful operator cập nhật tổng hợp theo khách hàng.
- Checkpoint snapshot toàn bộ state để dễ kiểm tra.
- File checkpoint trên filesystem local hoặc một `CheckpointStore` giả lập có thể kiểm soát lỗi.
- Sink idempotent lưu output theo deterministic ID.
- Một coordinator tuần tự hóa thao tác checkpoint.

Phiên bản đầu chưa cần triển khai distributed consensus hoặc transaction xuyên nhiều hệ thống. Các phần mở rộng cuối bài sẽ chỉ ra cách chuyển từ một worker sang nhiều subtask.

## 3. Mô hình dữ liệu và quy tắc xử lý

Mỗi event là một đơn hàng đã được source xác nhận và có vị trí duy nhất trong partition.

```java
record OrderEvent(
    int partition,
    long offset,
    String eventId,
    String customerId,
    long amountCents
) {}

record CustomerState(
    long orderCount,
    long totalAmountCents
) {}

record CustomerSummary(
    String outputId,
    String eventId,
    String customerId,
    long orderCount,
    long totalAmountCents
) {}

record PendingOutput(
    String outputId,
    CustomerSummary value
) {}
```

Dùng số nguyên cents để tránh sai số dấu phẩy động khi cộng tiền. `eventId` hỗ trợ truy vết nghiệp vụ; `partition` và `offset` xác định vị trí bền vững trong source.

### 3.1. Quy tắc state

Với mỗi `customerId`, state gồm:
- `orderCount`: số đơn hàng đã xử lý.
- `totalAmountCents`: tổng giá trị đơn hàng.

Khi nhận một event hợp lệ:
1. Đọc state hiện tại của customer.
2. Tăng `orderCount` thêm một.
3. Cộng `amountCents` vào `totalAmountCents`.
4. Tạo `CustomerSummary`.
5. Thêm summary vào danh sách output đang chờ.
6. Cập nhật `nextOffset` của partition thành `offset + 1`.

### 3.2. Quy tắc offset

`nextOffset` là offset kế tiếp cần đọc, không phải offset cuối cùng đã xử lý.

Ví dụ, nếu partition 0 đã xử lý offset 0, 1 và 2 thì checkpoint lưu `nextOffset[0] = 3`. Khi recovery, source bắt đầu đọc từ offset 3.

| Partition | Offset đã xử lý cuối | nextOffset lưu trong checkpoint |
|---:|---:|---:|
| 0 | 2 | 3 |
| 1 | 8 | 9 |

Không được cập nhật `nextOffset` trước khi state tương ứng đã được đưa vào cùng checkpoint nhất quán. Nếu offset được lưu trước state, recovery có thể bỏ qua event mà state chưa phản ánh.

### 3.3. Quy tắc thứ tự và duplicate

Trong mỗi partition, baseline yêu cầu offset liên tục:
- `offset == expected`: xử lý event.
- `offset < expected`: event đã được xử lý trong tiến trình hiện tại hoặc đã replay; bỏ qua có kiểm soát.
- `offset > expected`: phát hiện gap và dừng partition hoặc đưa vào lỗi vận hành.

Không suy ra thứ tự toàn cục giữa các partition. Hai partition có thể tiến triển độc lập; checkpoint cần lưu offset của từng partition.

Để output tổng hợp theo customer có thứ tự xác định trong baseline, source phải partition theo customer ID: mọi event của cùng customer đi vào cùng partition. Nếu một customer có thể xuất hiện đồng thời ở nhiều partition, cần keyed-state operator có cơ chế merge và ordering riêng; không thể dùng offset riêng từng partition để suy ra thứ tự toàn cục.

## 4. Kiến trúc mục tiêu

```mermaid
flowchart LR
    S["Partitioned source"] --> R["Source reader"]
    R --> P["Stateful processor"]
    P --> ST["Working state"]
    P --> PO["Pending outputs"]
    ST --> C["Checkpoint coordinator"]
    PO --> C
    C --> CS["Checkpoint store"]
    C --> D["Idempotent sink"]
    CS --> M["Committed manifest"]
    M --> REC["Recovery loader"]
    REC --> ST
    REC --> R
    REC --> D
```

Các thành phần:

| Thành phần | Trách nhiệm |
|---|---|
| Source reader | Đọc event từ từng partition theo offset |
| Stateful processor | Cập nhật state và tạo output xác định |
| Working state | Giữ state mới nhất trong memory |
| Pending outputs | Giữ output chưa được sink xác nhận |
| Checkpoint coordinator | Tạo consistent cut và điều phối commit |
| Checkpoint store | Ghi snapshot, manifest, checksum và generation |
| Idempotent sink | Ghi output theo ID ổn định, loại lần ghi lặp |
| Recovery loader | Chọn checkpoint hợp lệ và phục hồi state/offset |

Coordinator là nơi xác định checkpoint nào đã được commit. Source reader không tự lưu offset riêng, và processor không tự ghi checkpoint một cách độc lập. Điều này giúp state và source position luôn thuộc cùng một generation.

## 5. Thiết kế checkpoint snapshot

Một checkpoint cần lưu đủ thông tin để tiếp tục xử lý mà không phải đoán trạng thái trước crash.

```java
import java.util.List;
import java.util.Map;

record CheckpointSnapshot(
    int formatVersion,
    long generation,
    Map<Integer, Long> nextOffsets,
    Map<String, CustomerState> customerStates,
    List<PendingOutput> pendingOutputs
) {}
```

Ý nghĩa:
- `formatVersion`: version của định dạng snapshot.
- `generation`: số thứ tự checkpoint tăng đơn điệu.
- `nextOffsets`: vị trí kế tiếp của mỗi source partition.
- `customerStates`: state của các customer tại consistent cut.
- `pendingOutputs`: output đã được tính nhưng chưa được xác nhận hoàn tất ở sink.

Checkpoint phải lưu `pendingOutputs`. Nếu chỉ lưu state và offset, crash sau khi state/offset đã được ghi nhưng trước khi sink nhận output sẽ khiến output biến mất vĩnh viễn.

### 5.1. Checkpoint là một consistent cut

Một snapshot nhất quán cần thể hiện cùng một ranh giới xử lý:
- Tất cả event trước offset đã lưu đã được áp dụng vào state.
- Không có event sau offset đó bị tính vào state của snapshot.
- Output được tạo từ các event đã xử lý nhưng chưa xác nhận được đưa vào pending list.
- Các thao tác async trước barrier đã hoàn tất hoặc có trạng thái in-flight được lưu đầy đủ.

Trong baseline tuần tự, coordinator tạm ngừng cấp event mới, chờ event đang xử lý hoàn tất rồi chụp snapshot. Khi mở rộng sang graph nhiều stage, dùng checkpoint barrier và alignment để tạo consistent cut trên toàn graph.

### 5.2. Tạo generation mới

Không ghi đè trực tiếp checkpoint đang dùng. Tạo generation mới, ví dụ `checkpoint-000042`, để checkpoint trước vẫn còn khả năng recovery nếu lần ghi mới bị lỗi.

Mỗi manifest cần chỉ ra:
- Generation.
- Snapshot file hoặc object key.
- Format version.
- Checksum.
- Source offsets.
- Trạng thái committed.
- Thời điểm tạo và job identity.

## 6. Thiết kế stateful processor

Processor phải cập nhật state, offset và pending output trong cùng một thao tác logic. Ví dụ sau dùng synchronized để làm rõ tính tuần tự trong baseline một JVM.

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

final class OrderProcessor {
    private static final int FORMAT_VERSION = 1;

    private final String jobId;
    private final Map<Integer, Long> nextOffsets = new HashMap<>();
    private final Map<String, CustomerState> customerStates = new HashMap<>();
    private final List<PendingOutput> pendingOutputs = new ArrayList<>();

    OrderProcessor(String jobId) {
        this.jobId = jobId;
    }

    synchronized Optional<CustomerSummary> accept(OrderEvent event) {
        if (event == null || event.partition() < 0 || event.offset() < 0 ||
                event.customerId() == null ||
                event.customerId().isBlank() || event.eventId() == null ||
                event.eventId().isBlank() || event.amountCents() < 0) {
            throw new IllegalArgumentException("Invalid order event");
        }

        long expected = nextOffsets.getOrDefault(event.partition(), 0L);

        if (event.offset() < expected) {
            return Optional.empty();
        }
        if (event.offset() > expected) {
            throw new IllegalStateException(
                "Offset gap: expected " + expected + ", got " + event.offset()
            );
        }

        CustomerState oldState = customerStates.getOrDefault(
            event.customerId(), new CustomerState(0, 0)
        );

        CustomerState newState = new CustomerState(
            Math.addExact(oldState.orderCount(), 1),
            Math.addExact(oldState.totalAmountCents(), event.amountCents())
        );

        String outputId = jobId + ":" + event.partition() + ":" + event.offset();
        CustomerSummary output = new CustomerSummary(
            outputId,
            event.eventId(),
            event.customerId(),
            newState.orderCount(),
            newState.totalAmountCents()
        );

        customerStates.put(event.customerId(), newState);
        pendingOutputs.add(new PendingOutput(outputId, output));
        nextOffsets.put(event.partition(), Math.addExact(event.offset(), 1));

        return Optional.of(output);
    }

    synchronized CheckpointSnapshot snapshot(long generation) {
        return new CheckpointSnapshot(
            FORMAT_VERSION,
            generation,
            Map.copyOf(nextOffsets),
            Map.copyOf(customerStates),
            List.copyOf(pendingOutputs)
        );
    }

    synchronized void restore(CheckpointSnapshot snapshot) {
        if (snapshot == null || snapshot.nextOffsets() == null ||
                snapshot.customerStates() == null || snapshot.pendingOutputs() == null ||
                snapshot.formatVersion() != FORMAT_VERSION) {
            throw new IllegalArgumentException("Unsupported checkpoint format");
        }

        nextOffsets.clear();
        nextOffsets.putAll(snapshot.nextOffsets());

        customerStates.clear();
        customerStates.putAll(snapshot.customerStates());

        pendingOutputs.clear();
        pendingOutputs.addAll(snapshot.pendingOutputs());
    }

    synchronized void acknowledgeOutputs(Collection<String> outputIds) {
        Set<String> delivered = new HashSet<>(outputIds);
        pendingOutputs.removeIf(item -> delivered.contains(item.outputId()));
    }

    synchronized long nextOffset(int partition) {
        return nextOffsets.getOrDefault(partition, 0L);
    }

    synchronized List<PendingOutput> pendingOutputs() {
        return List.copyOf(pendingOutputs);
    }
}
```

Các điểm cần chú ý:
- Offset gap làm processor dừng thay vì âm thầm bỏ qua record.
- Duplicate offset thấp hơn expected không cập nhật state lần nữa.
- `outputId` được tạo từ job, partition và offset nên ổn định qua replay.
- `Math.addExact` phát hiện overflow thay vì để số đếm hoặc tổng tiền wrap.
- Snapshot tạo bản copy bất biến của map và list.
- Chỉ xóa pending output sau khi sink xác nhận đã ghi thành công.

Trong hệ thống thật, `jobId` cần bao gồm identity ổn định của job và source. Nếu source offset có thể reset hoặc tái sử dụng, cần thêm epoch/source incarnation vào output ID.

Giá trị Optional trả về từ accept chỉ giúp caller biết event đã được nhận và tạo summary. Không gửi giá trị này thẳng tới sink; output chỉ được giao qua coordinator sau khi snapshot chứa pending output đã commit.

## 7. Thiết kế CheckpointStore bền vững

Định nghĩa contract tách processor khỏi cách lưu trữ cụ thể:

```java
import java.util.Optional;

interface CheckpointStore {
    void writeCommitted(CheckpointSnapshot snapshot) throws Exception;

    Optional<CheckpointSnapshot> loadLatestValid() throws Exception;
}

interface IdempotentSink {
    void putIfAbsent(String outputId, CustomerSummary value) throws Exception;
}
```

`writeCommitted` chỉ trả về thành công sau khi generation mới đã bền vững và có thể được recovery loader tìm thấy. `loadLatestValid` phải kiểm tra manifest, checksum và format version; không chọn checkpoint chỉ vì file có tên generation lớn nhất.

### 7.1. Quy trình ghi an toàn trên filesystem

Một cách triển khai local đơn giản:

1. Serialize snapshot theo format có version.
2. Ghi bytes vào file tạm trong cùng filesystem với checkpoint đích.
3. Flush và fsync file dữ liệu.
4. Tính checksum trên chính bytes đã serialize.
5. Rename file dữ liệu sang tên immutable có generation.
   Fsync thư mục chứa file nếu filesystem yêu cầu để bảo đảm directory entry bền vững.
6. Tạo manifest tạm chứa generation, file name, checksum, format version và source offsets.
7. Flush và fsync manifest.
8. Atomic rename manifest sang tên committed.
   Fsync thư mục chứa manifest nếu backend/filesystem yêu cầu.
9. Chỉ sau khi manifest committed được công bố mới báo checkpoint thành công.

Recovery chỉ đọc manifest committed. File tạm hoặc generation không có manifest hợp lệ được xem là chưa commit và có thể dọn sau.

Atomic rename và fsync có semantics khác nhau giữa filesystem, OS và storage backend. Với object storage, dùng immutable object key, checksum và thao tác conditional/commit marker thay cho giả định rằng rename là atomic.

### 7.2. Checksum và corruption

Checksum giúp phát hiện snapshot bị truncate hoặc thay đổi ngoài ý muốn. Khi recovery:
- Đọc manifest.
- Kiểm tra job identity và format version.
- Đọc snapshot bytes.
- Tính lại checksum và so sánh.
- Deserialize bằng schema đã hỗ trợ.
- Chỉ restore sau khi mọi bước kiểm tra thành công.

Nếu generation mới nhất hỏng, thử generation committed trước đó. Không sửa nội dung snapshot hỏng tại chỗ hoặc bỏ qua checksum để tiếp tục.

### 7.3. Retention

Giữ ít nhất checkpoint hiện tại và một số generation trước theo recovery policy. Chỉ xóa generation cũ khi:
- Có generation mới đã commit và xác minh được.
- Không còn recovery operation tham chiếu tới generation đó.
- Pending output và source retention vẫn đủ để phục hồi theo guarantee đã cam kết.

Checkpoint retention không thể dài hơn source retention nếu recovery cần replay từ source. Cần phối hợp chính sách lưu checkpoint, log source và dead-letter.

## 8. Commit protocol giữa checkpoint và sink

Checkpoint store và sink thường là hai hệ thống riêng. Nếu không có distributed transaction, không thể giả định một lệnh ghi đồng thời commit cả hai.

Dự án dùng một giao thức đơn giản dựa trên pending output và sink idempotent.

### 8.1. Trình tự checkpoint

1. Coordinator phát barrier hoặc tạm dừng source reader tại một consistent cut.
2. Chờ mọi event trước barrier và các thao tác async liên quan hoàn tất.
3. Tạo snapshot gồm state, next offsets và pending outputs.
4. Ghi snapshot và manifest theo generation mới vào checkpoint store.
5. Chỉ khi manifest đã committed mới bắt đầu giao pending output cho sink.
6. Với mỗi pending output, gọi sink bằng output ID xác định.
7. Sau khi sink xác nhận thành công, xóa output tương ứng khỏi pending list trong working state.
8. Mở lại source reader và tiếp tục xử lý.

Trong baseline tuần tự, coordinator có thể giữ source reader ở trạng thái pause cho tới khi pending output được gửi xong. Ở hệ thống có throughput cao, việc flush sink có thể chạy bất đồng bộ sau checkpoint; khi đó phải quản lý rõ số generation đang có output chưa xác nhận và không để pending buffer tăng vô hạn.

### 8.2. Vì sao snapshot phải chứa pending output?

Giả sử event offset 12 đã cập nhật state và tạo output. Checkpoint generation 7 lưu:
- State đã bao gồm event offset 12.
- nextOffset là 13.
- Pending output có ID `job-A:0:12`.

Nếu worker crash ngay sau khi generation 7 committed nhưng trước khi sink ghi output, recovery restore state và nextOffset 13, sau đó gửi lại pending output `job-A:0:12`. Event 12 không cần đọc lại để tái tạo output.

Nếu sink đã ghi output nhưng worker crash trước khi nhận ACK, recovery vẫn gửi lại cùng ID. Sink idempotent trả về kết quả đã có và không tạo bản ghi thứ hai.

### 8.3. Không xóa pending trước khi có ACK

Thứ tự đúng là:

```text
Checkpoint committed
        |
        v
Send output with stable ID
        |
        v
Sink confirms durable write
        |
        v
Remove output from in-memory pending set
        |
        v
Next checkpoint persists the cleared pending set
```

Nếu xóa pending trước khi sink xác nhận, crash có thể làm output biến mất. Nếu crash sau ACK nhưng trước checkpoint tiếp theo, checkpoint cũ vẫn còn pending; recovery gửi lại, và sink loại trùng theo ID.

### 8.4. Coordinator pseudocode

```java
import java.util.ArrayList;
import java.util.List;

void checkpointAndFlush(
    long generation,
    OrderProcessor processor,
    CheckpointStore store,
    IdempotentSink sink
) throws Exception {
    // Source reader is paused at a consistent cut.
    CheckpointSnapshot snapshot = processor.snapshot(generation);

    // Durable commit of state, offsets and pending outputs.
    store.writeCommitted(snapshot);

    List<String> deliveredIds = new ArrayList<>();
    for (PendingOutput pending : snapshot.pendingOutputs()) {
        sink.putIfAbsent(pending.outputId(), pending.value());
        deliveredIds.add(pending.outputId());
    }

    // Only acknowledged outputs are removed from working memory.
    processor.acknowledgeOutputs(deliveredIds);

    // The source reader may resume after this method returns.
}
```

Nếu `writeCommitted` thất bại, không gửi pending output từ snapshot đó và không báo checkpoint thành công. Nếu sink lỗi giữa vòng lặp, dừng flush, giữ những output chưa được xác nhận trong working state và không mở rộng tải vô hạn. Recovery từ committed checkpoint sẽ gửi lại toàn bộ pending list; sink xử lý các ID đã ghi như duplicate an toàn.

Coordinator thật cần bảo đảm source pause/resume trong `try/finally`, ghi trạng thái checkpoint failure và phân biệt lỗi retryable với lỗi cấu hình. Không nuốt exception rồi tiếp tục source như thể checkpoint đã thành công.

## 9. Recovery và replay sau crash

Recovery loader phải khôi phục cả state lẫn source offsets từ cùng một generation. Không tải state từ generation mới nhưng lấy offset từ generation cũ.

### 9.1. Trình tự recovery

1. Đưa job vào trạng thái recovering và ngừng dispatch event mới.
2. Liệt kê manifest committed theo generation giảm dần.
3. Kiểm tra job identity, schema version, checksum và snapshot integrity.
4. Chọn generation mới nhất hợp lệ; nếu hỏng, thử generation trước.
5. Restore customer state và next offsets.
6. Gửi lại mọi pending output bằng output ID gốc.
7. Chỉ sau khi pending output được sink xác nhận, khởi động source từ nextOffset của từng partition.
8. Tiếp tục checkpoint theo chu kỳ bình thường.
9. Ghi metric recovery duration, replayed output count và fallback count.

Nếu không có checkpoint hợp lệ, chỉ khởi tạo state rỗng khi source còn đủ dữ liệu từ offset ban đầu và policy cho phép rebuild. Nếu source retention đã xóa dữ liệu cần thiết, dừng job và báo lỗi recovery; không tự khởi động với state rỗng.

### 9.2. Replay là đọc lại từ vị trí đã commit

Replay không có nghĩa là phát lại toàn bộ source tùy ý. Source reader bắt đầu ở `nextOffset` của checkpoint cho từng partition.

Ví dụ checkpoint lưu:
- Partition 0: nextOffset 100.
- Partition 1: nextOffset 240.

Sau recovery, partition 0 đọc từ offset 100, partition 1 đọc từ offset 240. Những event trước các vị trí đó đã được phản ánh trong state checkpoint.

### 9.3. Replay record và replay output là hai việc khác nhau

- **Replay record:** đọc lại event từ source khi event chưa được bao gồm trong checkpoint.
- **Replay output:** gửi lại output đã nằm trong pending list của checkpoint.

Hai luồng replay có mục tiêu khác nhau. Không đọc lại record đã được checkpoint phản ánh chỉ để khôi phục output pending; output đã được snapshot lưu lại.

## 10. Guarantee: at-least-once, effectively-once và exactly-once

Các guarantee cần được phát biểu ở boundary cụ thể. "Exactly-once" không có nghĩa là code không bao giờ chạy lại; sau crash, một event hoặc output vẫn có thể được thực thi lại. Điều quan trọng là trạng thái và kết quả quan sát được không bị nhân đôi.

| Guarantee | Ý nghĩa | Điều kiện điển hình |
|---|---|---|
| At-most-once | Có thể mất kết quả nhưng không phát lại | Đánh dấu offset trước khi side effect hoàn tất |
| At-least-once | Không bỏ sót trong phạm vi retention, nhưng có thể ghi trùng | Replay từ checkpoint và retry output |
| Effectively-once | Có retry nhưng kết quả quan sát được được khử trùng lặp | Deterministic ID và sink idempotent |
| Exactly-once | State, source position và sink effect cùng thuộc một commit nguyên tử | Transaction phối hợp hoặc transaction sink tích hợp checkpoint |

Thiết kế trong dự án hướng tới effectively-once cho sink hỗ trợ `putIfAbsent` nguyên tử theo output ID. Checkpoint lưu state, offsets và pending outputs cùng generation; replay có thể gửi lại output, nhưng sink chỉ giữ một kết quả cho ID đó.

### 10.1. Điều kiện của sink idempotent

Sink cần bảo đảm:
- Thao tác insert-if-absent theo output ID là atomic.
- Gọi lại cùng ID và cùng payload không tạo bản ghi mới.
- Cùng ID nhưng payload khác phải báo conflict, không âm thầm ghi đè.
- ACK chỉ được trả sau khi dữ liệu đã bền vững theo contract của sink.

Nếu sink chỉ ghi append không có unique key hoặc deduplication, pipeline chỉ có at-least-once. Không được tuyên bố effectively-once chỉ vì request có retry.

### 10.2. Khi nào có thể gọi là exactly-once?

Exactly-once end-to-end đòi hỏi source position, state update và sink effect được commit nguyên tử hoặc được phối hợp bằng protocol có khả năng khôi phục transaction. Ví dụ: sink tham gia transaction cùng checkpoint, hoặc hệ thống dùng transactional log/outbox với consumer dedup được quản lý trong cùng transaction.

Nếu checkpoint store và sink là hai hệ thống độc lập, `putIfAbsent` thường cho effectively-once về kết quả quan sát được, không phải một transaction phân tán exactly-once tổng quát.

### 10.3. Output ID phải ổn định

Không tạo output ID bằng UUID ngẫu nhiên mỗi lần replay. ID cần được suy ra từ identity ổn định của event hoặc từ job/source/partition/offset. Nếu code thay đổi và cùng input tạo payload khác, sink nên báo conflict để phát hiện non-determinism hoặc version mismatch.

## 11. Checkpoint barrier trong graph nhiều stage

Baseline chỉ có một stateful operator nên có thể pause source, đợi event đang chạy kết thúc rồi snapshot. Graph thực tế có nhiều operator, queue và nhánh song song; coordinator cần tạo một consistent cut xuyên toàn graph.

### 11.1. Barrier propagation

Coordinator phát barrier có checkpoint ID. Source chèn barrier sau một vị trí xác định trong mỗi partition. Mỗi operator:
1. Xử lý hết record đứng trước barrier.
2. Chuyển barrier sang output edge.
3. Snapshot state cục bộ.
4. Báo ACK cho coordinator.
5. Tiếp tục xử lý record sau barrier theo chế độ phù hợp.

Với operator có nhiều input, cần alignment: chờ barrier đến trên tất cả input trước khi snapshot state kết hợp. Record từ input đã nhận barrier có thể phải được buffer cho đến khi các input còn lại đến cùng checkpoint.

### 11.2. Fork và join

Ở graph fork, barrier phải đi qua mọi nhánh. Coordinator chỉ công nhận checkpoint toàn graph khi tất cả operator/subtask bắt buộc đã ACK snapshot của cùng checkpoint ID.

Ở join, barrier alignment bảo đảm state được chụp ở một consistent cut; nếu một nhánh snapshot sớm và nhánh kia còn xử lý record trước barrier, state join có thể phản ánh hai thời điểm khác nhau.

### 11.3. Async operator và in-flight request

Với CompletableFuture hoặc Reactive Streams, một operator có thể có request đang chờ I/O khi barrier đến. Có hai lựa chọn:
- Chờ tất cả request trước barrier hoàn tất rồi snapshot.
- Lưu đủ thông tin in-flight, request ID và trạng thái để có thể khôi phục chúng.

Baseline chọn cách thứ nhất để giảm độ phức tạp. Không được snapshot offset đã vượt qua một request async chưa hoàn tất nếu state/output của request đó chưa được phản ánh.

## 12. Kiểm thử phục hồi bằng fault injection

Recovery chỉ đáng tin khi đã thử crash tại từng ranh giới commit. Đừng chỉ test restart bình thường.

### 12.1. Fault point cần mô phỏng

| Fault point | Trạng thái có thể còn lại | Kết quả recovery mong đợi |
|---|---|---|
| Trước khi ghi snapshot | Chỉ checkpoint cũ committed | Dùng checkpoint cũ và replay record mới |
| Trong lúc ghi snapshot tạm | File tạm hoặc file chưa đủ bytes | Bỏ qua generation chưa committed |
| Sau khi ghi snapshot, trước manifest | Snapshot data có nhưng manifest chưa committed | Bỏ qua generation đó |
| Sau khi manifest committed, trước sink write | Pending output còn trong checkpoint | Restore rồi gửi lại pending output |
| Sau sink write, trước ACK tới worker | Sink đã có output nhưng worker chưa biết | Gửi lại cùng ID; sink loại trùng |
| Sau ACK, trước checkpoint kế tiếp | Checkpoint cũ vẫn chứa pending output | Replay output; sink loại trùng |
| Trong lúc source đang xử lý record sau checkpoint | State/offset mới chưa committed | Restore checkpoint cũ và replay các record đó |
| Checkpoint mới hỏng checksum | Generation mới không hợp lệ | Fallback generation committed trước |

### 12.2. Kịch bản kiểm thử chính

**Scenario A — Crash trước khi checkpoint commit**

1. Xử lý một nhóm event.
2. Inject lỗi trước khi manifest committed.
3. Khởi động lại job.
4. Xác minh loader chọn generation trước.
5. Xác minh source replay các event chưa thuộc checkpoint.
6. Xác minh state cuối cùng bằng kết quả tính độc lập từ toàn bộ input.

**Scenario B — Crash sau checkpoint, trước sink**

1. Xử lý event và tạo pending output.
2. Commit checkpoint có state, offset và pending output.
3. Dừng worker trước khi gọi sink.
4. Khởi động lại.
5. Xác minh pending output được gửi.
6. Xác minh source bắt đầu ở nextOffset, không xử lý lại event đã nằm trong state snapshot.

**Scenario C — Sink đã ghi nhưng ACK bị mất**

1. Sink lưu output theo output ID.
2. Giả lập mất kết nối trước khi worker nhận ACK.
3. Restart và phát lại pending output.
4. Xác minh sink chỉ có một output cho ID đó.
5. Xác minh payload hash của output trùng với lần đầu.

**Scenario D — Corrupt checkpoint mới nhất**

1. Tạo ít nhất hai generation committed.
2. Thay đổi một byte trong snapshot của generation mới nhất hoặc dùng test store trả checksum sai.
3. Khởi động recovery.
4. Xác minh generation mới bị loại.
5. Xác minh generation trước được nạp và source replay phần dữ liệu còn thiếu.

### 12.3. Test invariants

Sau mọi scenario, kiểm tra:
- `orderCount` bằng số event hợp lệ đã xử lý cho từng customer.
- `totalAmountCents` bằng tổng cents của các event tương ứng.
- nextOffset không vượt qua event chưa được phản ánh vào state.
- Mỗi output ID chỉ có một kết quả quan sát được trong sink.
- Không có output pending bị xóa trước khi sink xác nhận.
- Không có record bị bỏ qua âm thầm do offset gap.
- Recovery không chọn snapshot chưa committed hoặc checksum sai.

Dùng dữ liệu test cố định, offset xác định và fault hook tại từng điểm. Không dùng sleep ngẫu nhiên để tạo race; dùng latch hoặc callback có thể điều khiển để làm lỗi xảy ra đúng vị trí.

### 12.4. Ví dụ test sink idempotent

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

final class InMemoryIdempotentSink implements IdempotentSink {
    private final Map<String, CustomerSummary> rows = new HashMap<>();

    @Override
    public synchronized void putIfAbsent(
        String outputId,
        CustomerSummary value
    ) {
        CustomerSummary existing = rows.putIfAbsent(outputId, value);
        if (existing != null && !existing.equals(value)) {
            throw new IllegalStateException("Output ID payload conflict");
        }
    }

    synchronized int size() {
        return rows.size();
    }
}

class IdempotentSinkTest {
    @Test
    void repeatedDeliveryCreatesOneVisibleOutput() throws Exception {
        InMemoryIdempotentSink sink = new InMemoryIdempotentSink();
        CustomerSummary output = new CustomerSummary(
            "job-A:0:12", "event-12", "customer-7", 3, 12500
        );

        sink.putIfAbsent(output.outputId(), output);
        sink.putIfAbsent(output.outputId(), output);

        assertEquals(1, sink.size());
    }
}
```

Đây là sink trong memory để kiểm tra contract. Sink production cần unique constraint hoặc thao tác atomic tương đương trên storage bền vững. Test cần bổ sung trường hợp cùng output ID nhưng payload khác và xác minh sink báo conflict.

## 13. Tích hợp với CompletableFuture và Reactive Streams

Khi transformation có I/O bất đồng bộ, checkpoint cần hiểu rõ công việc nào đã bắt đầu, công việc nào đã hoàn tất và công việc nào đã tạo output.

### 13.1. CompletableFuture

Nếu một record tạo ra future gọi dịch vụ bên ngoài, không tăng nextOffset qua record đó rồi snapshot state như thể future đã hoàn tất. Có thể:
- Dừng phát record mới khi barrier đến.
- Chờ tất cả future trước barrier hoàn tất.
- Áp dụng kết quả vào state và pending output.
- Sau đó mới snapshot offset.

Nếu cần throughput cao hơn, thiết kế in-flight registry có request ID, input reference và trạng thái có thể khôi phục. Khi restart, hệ thống phải biết request nào cần gọi lại và sink cần idempotency cho side effect.

`orTimeout` hoặc cancel future chỉ thay đổi trạng thái future ở JVM; nó không bảo đảm hệ thống bên ngoài đã dừng request. Dùng deadline và idempotency ở boundary dịch vụ.

### 13.2. Reactive Streams

Với Reactive Streams, barrier là một control signal phải đi theo luồng và được xử lý theo semantics của operator. Khi barrier đến:
- Ngừng request thêm upstream data nếu cần.
- Hoàn tất hoặc ghi nhận state của các element đã được demand.
- Đảm bảo buffer/prefetch có trạng thái nhất quán.
- Snapshot operator state và offset tương ứng.
- Propagate barrier tới downstream.

Không bỏ barrier trong operator custom. Không snapshot upstream offset đã phát nhiều element hơn số element mà downstream đã xử lý, trừ khi trạng thái in-flight/buffer được lưu để phục hồi.

### 13.3. Backpressure trong lúc checkpoint

Checkpoint có thể tạo pause ngắn ở source. Nếu source tiếp tục gửi vào queue không giới hạn, checkpoint pause lại gây memory growth. Dùng bounded queue, backpressure hoặc durable source log để hấp thụ khoảng dừng.

Theo dõi checkpoint duration và alignment time. Barrier bị một nhánh chậm giữ lại quá lâu có thể làm tăng in-flight state và queue occupancy.

## 14. State schema evolution và compatibility

State sống lâu hơn một lần deploy. Khi cấu trúc state thay đổi, checkpoint cũ vẫn có thể được dùng để recovery.

Ví dụ version 1 chỉ lưu `orderCount` và `totalAmountCents`; version 2 bổ sung `lastOrderAt` hoặc đổi cách lưu currency. Không được giả định snapshot cũ có thể deserialize trực tiếp vào class mới.

### 14.1. Version format

Mỗi checkpoint có format version và job/operator version. Recovery phải:
- Nhận diện version được hỗ trợ.
- Chạy migration rõ ràng nếu có.
- Xác minh invariant sau migration.
- Ghi checkpoint mới theo version hiện hành.
- Giữ checkpoint cũ cho tới khi migration được xác nhận.

### 14.2. Migration có thể kiểm tra

Migration nên là hàm xác định từ version cũ sang version mới, có test với fixture checkpoint được tạo từ version cũ. Nếu migration thất bại, dừng recovery và giữ file gốc để điều tra.

Không deserialize dữ liệu không tin cậy bằng Java native serialization. Dùng schema format có version và validation; giới hạn payload trước khi parse.

### 14.3. Thay đổi partitioning hoặc key

Đổi partitioner có thể chuyển customer sang partition khác. Offset checkpoint cũ không tự chuyển đổi được sang topology mới nếu không có quy trình repartition/rebuild state.

Khi thay đổi số partition hoặc keying strategy:
- Chốt một migration boundary.
- Drain hoặc checkpoint graph cũ.
- Rebuild/repartition state từ durable source hoặc state export.
- Tạo checkpoint mới gắn topology version.
- Chỉ resume topology mới sau khi kiểm tra count và aggregate.

## 15. Metrics và vận hành checkpoint

Đo checkpoint như một stage quan trọng của pipeline.

| Metric | Ý nghĩa |
|---|---|
| `checkpoint_generation` | Generation committed gần nhất |
| `checkpoint_duration_seconds` | Thời gian tạo và commit checkpoint |
| `checkpoint_bytes` | Kích thước snapshot |
| `checkpoint_age_seconds` | Tuổi của checkpoint committed gần nhất |
| `checkpoint_failures_total` | Số lần checkpoint thất bại |
| `checkpoint_fallback_total` | Số lần recovery phải dùng generation cũ |
| `recovery_duration_seconds` | Thời gian từ bắt đầu recovery đến resume |
| `replay_records_total` | Số source record được replay |
| `replay_outputs_total` | Số pending output được gửi lại |
| `pending_outputs` | Số output đang chờ ACK |
| `source_lag_records` | Khoảng cách giữa source head và nextOffset |
| `sink_deduplicated_total` | Số lần sink nhận lại output ID đã tồn tại |

Các metric cần có label hữu hạn như job, operator, partition hoặc outcome. Không dùng event ID hay customer ID làm metric label.

Alert có thể phát khi:
- Checkpoint age vượt ngưỡng.
- Checkpoint liên tục thất bại.
- Pending outputs tăng kéo dài.
- Recovery fallback tăng bất thường.
- Source lag tăng trong khi sink throughput giảm.
- Recovery duration vượt mục tiêu RTO.

### 15.1. Recovery objective

Đặt:
- **RPO:** lượng dữ liệu có thể phải replay hoặc mất theo guarantee đã định.
- **RTO:** thời gian tối đa để khôi phục và tiếp tục xử lý.
- **Checkpoint interval:** tần suất tạo checkpoint.
- **Replay window:** lượng source data cần đọc lại sau crash.

Checkpoint interval ngắn thường giảm replay window nhưng tăng chi phí snapshot và I/O. Interval dài giảm overhead nhưng tăng thời gian recovery và lượng record phải replay. Chọn theo RPO/RTO và đo bằng workload thực tế.

## 16. Dữ liệu mẫu và kết quả mong đợi

Giả sử source phân partition theo customer ID. Mọi event của cùng customer đi vào một partition.

| Partition | Offset | Event ID | Customer | Amount (cents) |
|---:|---:|---|---|---:|
| 0 | 0 | evt-a-1 | customer-A | 1200 |
| 0 | 1 | evt-a-2 | customer-A | 500 |
| 1 | 0 | evt-b-1 | customer-B | 800 |
| 1 | 1 | evt-b-2 | customer-B | 250 |

Sau khi xử lý cả bốn event, state phải là:

| Customer | orderCount | totalAmountCents |
|---|---:|---:|
| customer-A | 2 | 1700 |
| customer-B | 2 | 1050 |

Checkpoint tương ứng phải có:
- nextOffset partition 0 = 2.
- nextOffset partition 1 = 2.
- State của hai customer như bảng trên.
- Pending outputs gồm những output chưa được sink xác nhận tại thời điểm snapshot.

Nếu checkpoint được tạo sau khi cả bốn event xử lý nhưng trước khi sink ghi, pending output có bốn phần tử. Nếu sink đã xác nhận cả bốn output và checkpoint generation tiếp theo được tạo, pending list của generation mới sẽ rỗng.

### 16.1. Mô phỏng crash

Tạo các test mode để dừng tiến trình tại:
- Sau khi xử lý offset 1 của partition 0 nhưng trước checkpoint.
- Sau khi checkpoint generation 1 committed nhưng trước khi gửi pending output.
- Sau khi sink ghi output thứ nhất nhưng trước ACK.
- Sau khi tất cả output được sink xác nhận nhưng trước checkpoint generation tiếp theo.

Sau mỗi lần restart, so sánh state cuối cùng và sink output với lần chạy không có crash.

## 17. Các milestone triển khai

### Milestone 1 — Data model và processor

- Tạo `OrderEvent`, `CustomerState`, `CustomerSummary`, `PendingOutput` và `CheckpointSnapshot`.
- Viết `OrderProcessor.accept`.
- Kiểm tra offset liên tục, duplicate và gap.
- Kiểm tra tổng tiền dùng integer cents và overflow được phát hiện.
- Viết test cho state của nhiều customer và nhiều partition.

### Milestone 2 — Checkpoint store

- Tạo `CheckpointStore` interface.
- Viết in-memory test store để mô phỏng commit thành công/thất bại.
- Viết file store dùng snapshot bytes, checksum, manifest và generation immutable.
- Recovery loader bỏ qua file tạm, manifest thiếu hoặc checksum sai.
- Giữ generation trước để fallback.

### Milestone 3 — Idempotent sink

- Tạo `IdempotentSink`.
- Dùng output ID ổn định từ job/partition/offset.
- Đảm bảo insert-if-absent atomic.
- Cùng ID/cùng payload là duplicate an toàn.
- Cùng ID/khác payload là conflict cần báo lỗi.

### Milestone 4 — Checkpoint coordinator

- Pause source tại barrier.
- Chờ event đang xử lý hoàn tất.
- Snapshot state, next offsets và pending outputs.
- Commit snapshot và manifest.
- Flush pending output tới sink.
- Chỉ xóa pending trong working state sau ACK.
- Resume source khi protocol hoàn tất.

### Milestone 5 — Recovery

- Chọn generation committed mới nhất có checksum hợp lệ.
- Restore state và offset cùng snapshot.
- Gửi lại pending output.
- Resume từng source partition từ nextOffset.
- Không tiếp tục nếu không còn source retention để replay.

### Milestone 6 — Fault injection

- Thêm hook trước/sau từng điểm commit.
- Chạy scenario crash và corruption.
- Xác minh state, offsets và sink output.
- Kiểm tra retry không nhân đôi side effect.
- Ghi lại thời gian recovery và replay volume.

### Milestone 7 — Mở rộng bất đồng bộ

- Tích hợp CompletableFuture hoặc Reactive Streams.
- Đưa barrier qua operator.
- Chờ hoặc lưu trạng thái in-flight.
- Giới hạn queue/prefetch.
- Đo checkpoint alignment và pause duration.

### Milestone 8 — Mở rộng distributed

- Snapshot theo subtask/partition.
- Mỗi subtask ghi manifest con và báo ACK theo checkpoint ID.
- Coordinator commit global manifest khi mọi subtask bắt buộc đã ACK.
- Recovery chỉ restore một global generation hoàn chỉnh.
- Thử worker mất kết nối trong lúc barrier đang alignment.

## 18. Tiêu chí nghiệm thu

| Hạng mục | Điều kiện đạt |
|---|---|
| State correctness | Count và total amount khớp phép tính độc lập |
| Offset correctness | nextOffset luôn là vị trí kế tiếp sau event đã snapshot |
| Consistent checkpoint | State, offsets và pending outputs cùng generation |
| Durable commit | Chưa có committed manifest thì checkpoint không được chọn |
| Corruption handling | Checksum sai dẫn tới fallback hoặc fail rõ ràng |
| Replay | Record chưa thuộc checkpoint được đọc lại từ source |
| Pending output | Output pending được phát lại sau recovery |
| Sink deduplication | Một output ID chỉ có một kết quả quan sát được |
| Retry safety | Cùng ID/cùng payload retry an toàn; khác payload báo conflict |
| Crash recovery | Các fault point đều cho kết quả đúng như mong đợi |
| Schema evolution | Version không hỗ trợ bị từ chối; migration có test |
| Resource control | Checkpoint pause không tạo queue vô hạn |
| Observability | Có generation, duration, age, pending, replay và fallback metrics |
| Operations | Có retention, RPO/RTO, alert và quy trình fallback |

### 18.1. Deliverables

Bàn giao:
- Source code processor và data model.
- `CheckpointStore` cùng manifest format.
- `IdempotentSink` hoặc adapter tới sink có unique key.
- Checkpoint coordinator và recovery loader.
- Unit test cho processor, snapshot và sink.
- Fault-injection test cho các điểm commit.
- Dữ liệu mẫu cùng expected state.
- Sơ đồ graph và sequence commit/recovery.
- README ngắn ghi cách chạy test, cấu hình checkpoint interval và cách mô phỏng crash.
- Báo cáo guarantee: at-least-once/effectively-once/exactly-once cùng điều kiện cụ thể.

## 19. Runbook khi job cần phục hồi

Khi worker crash hoặc checkpoint thất bại, vận hành theo trình tự cố định:

1. Đánh dấu job là recovering và ngừng nhận thêm work mới.
2. Kiểm tra source còn giữ dữ liệu từ nextOffset của checkpoint dự kiến hay không.
3. Chọn manifest committed mới nhất và xác minh checksum/schema.
4. Nếu checkpoint lỗi, fallback generation trước và ghi audit event.
5. Restore state và offset cùng một snapshot.
6. Flush pending outputs qua sink idempotent; theo dõi conflict.
7. Khởi động source reader ở nextOffset của từng partition.
8. Theo dõi source lag, replay rate, pending output và checkpoint age.
9. Chỉ chuyển job sang healthy khi state/sink invariants đạt và checkpoint mới commit thành công.

Nếu không có checkpoint hợp lệ hoặc source đã hết retention, không tự khởi động từ offset 0 trong khi sink vẫn chứa output cũ. Dừng job và yêu cầu rebuild có kiểm soát hoặc khôi phục từ backup tương thích.

### 19.1. Phân loại lỗi

| Lỗi | Hành động |
|---|---|
| Checkpoint write timeout | Giữ generation cũ; retry theo budget |
| Snapshot checksum mismatch | Loại generation lỗi, fallback |
| Unsupported format version | Dừng recovery, chạy migration đã kiểm thử |
| Sink unavailable | Giữ pending output, backoff và circuit breaker |
| Output ID conflict | Dừng plugin/job version liên quan và điều tra non-determinism |
| Source offset expired | Dừng job, rebuild hoặc restore từ archive |
| Repeated worker crash | Quarantine poison record/plugin version |

### 19.2. Kiểm tra sau recovery

So sánh:
- State aggregate với phép tính đối soát độc lập.
- Sink output ID count với số event cần phát.
- Pending output count sau flush.
- Source nextOffset và source head.
- Checkpoint generation mới sau khi job chạy ổn định.
- Duplicate/conflict/error counters.

## 20. Mở rộng từ snapshot toàn phần sang production state backend

Snapshot toàn bộ map phù hợp cho dự án nhỏ nhưng chi phí tăng theo tổng state. Với state lớn, cần giảm thời gian checkpoint và lượng dữ liệu ghi.

### 20.1. Incremental checkpoint và changelog

Thay vì ghi lại toàn bộ state mỗi lần:
- Lưu snapshot nền theo generation.
- Ghi changelog của các key thay đổi kể từ snapshot.
- Manifest tham chiếu snapshot nền và các segment changelog cần thiết.
- Recovery nạp snapshot rồi áp changelog theo thứ tự.
- Định kỳ compact thành snapshot mới để giới hạn replay.

Mỗi segment cần checksum, sequence range và generation. Không xóa segment còn được manifest committed tham chiếu.

### 20.2. State backend dạng embedded database

Một state backend như embedded key-value store có thể hỗ trợ state lớn hơn memory map và snapshot theo file/segment. Cần quản lý:
- Write-ahead log hoặc mechanism durability của backend.
- Snapshot consistency với source offsets.
- Compaction và disk space.
- Backup/restore.
- Schema migration.
- Locking để tránh hai worker cùng mở state của một job.

Dù backend tự có durability, state và source offsets vẫn phải được gắn với cùng checkpoint protocol.

### 20.3. Remote checkpoint storage

Với object storage hoặc distributed filesystem:
- Dùng object key bất biến theo job/generation.
- Kiểm tra checksum sau upload.
- Ghi manifest committed bằng conditional write hoặc commit marker.
- Chỉ publish manifest sau khi mọi object cần thiết đã hoàn tất.
- Xử lý upload multipart dở dang và object chưa được tham chiếu.
- Kiểm soát quyền đọc/ghi và mã hóa dữ liệu checkpoint.

Không giả định object listing có thứ tự hoặc rename atomic. Manifest là nguồn xác định generation nào đã commit.

### 20.4. Bảo vệ checkpoint data

Checkpoint có thể chứa dữ liệu nghiệp vụ nhạy cảm. Áp dụng:
- Encryption at rest và TLS khi truyền.
- Access control theo job/tenant.
- Key rotation và audit truy cập.
- Retention/deletion policy.
- Không ghi secret không cần thiết vào state.
- Checksum để phát hiện corruption; chữ ký/MAC nếu cần xác thực nguồn gốc và chống sửa đổi có chủ đích.

Checksum không phải cơ chế xác thực chống attacker có quyền thay cả snapshot lẫn manifest. Nếu threat model cần chống sửa đổi có chủ đích, dùng MAC/chữ ký với key được bảo vệ riêng.
