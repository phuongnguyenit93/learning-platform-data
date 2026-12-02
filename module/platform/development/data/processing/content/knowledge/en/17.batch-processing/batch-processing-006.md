# Lưu tiến độ sau khi kết quả tương ứng được xác nhận

Một chương trình xử lý theo lô (*batch processing*) thường đọc dữ liệu theo từng trang hoặc chunk, kiểm tra, chuẩn hóa, lọc, biến đổi, gom nhóm, join rồi ghi kết quả. Để tránh đọc lại từ đầu sau khi bị gián đoạn, chương trình lưu **tiến độ** (*progress/checkpoint*). Tuy nhiên, nếu đánh dấu “đã xử lý đến dòng 2.000” **trước khi kết quả của các dòng ấy được ghi nhận bền vững**, lần chạy lại có thể bỏ qua dữ liệu chưa từng xuất hiện ở đầu ra. Nếu chỉ ghi đầu ra rồi mới lưu tiến độ, một lần crash giữa hai bước lại khiến dữ liệu được xử lý lại và có nguy cơ **ghi trùng tác động**.

Trong chương **Xử lý theo lô** của module **DATA_PROCESSING**, bài này tập trung vào nguyên tắc **chỉ tiến checkpoint qua phần dữ liệu mà đầu ra tương ứng đã được xác nhận đúng hợp đồng**. Người học sẽ phân biệt xác nhận tạm thời và xác nhận bền vững, thiết kế nguồn có snapshot ổn định, chunk có khóa idempotency, thứ tự commit, xử lý lỗi và phục hồi; kết nối Java Collections/Stream API với batch, streaming, xử lý phân tán, trạng thái, điều tiết tải và đối soát kết quả.

> **Bất biến quan trọng:** không được lưu tiến độ vượt qua một khoảng đầu vào nếu hệ chưa có căn cứ bền vững rằng kết quả (hoặc quyết định từ chối đã ghi nhận) của **toàn bộ khoảng ấy** đã được xử lý theo hợp đồng. Ghi kết quả trước checkpoint là **điều kiện cần**, nhưng để tránh ghi trùng khi replay còn cần idempotency, giao dịch hoặc một cơ chế kết hợp tương đương.

## 1. “Tiến độ” và “kết quả được xác nhận” là gì?

Trước hết cần phân biệt những mốc khác nhau:

| Khái niệm | Ý nghĩa | Có đủ để lưu checkpoint chưa? |
|---|---|---|
| **Read position** | Đã đọc đến vị trí nào của nguồn | **Chưa**; còn có thể đang xử lý hoặc chưa ghi |
| **Processed in memory** | Đã map/filter/group trong RAM | **Chưa**; crash có thể làm mất dữ liệu |
| **Enqueued** | Đã cho đầu ra vào queue RAM hoặc buffer SDK | Thường **chưa**; queue có thể chưa được lưu bền |
| **Submitted write** | Đã gọi API ghi nhưng chưa có kết quả cuối | **Chưa**; chưa biết ghi thành công hay thất bại |
| **Durably acknowledged output** | Kho đích xác nhận đã commit kết quả theo mức bền được cam kết | Có thể là điều kiện để nâng checkpoint |
| **Durably saved progress** | Mốc đầu vào an toàn đã được ghi và có thể đọc lại khi restart | Cho phép tiếp tục từ mốc mới |

Chẳng hạn một batch đọc các chỉ mục `[100,200)`, tức là các bản ghi có chỉ số 100 đến 199; số `200` là **vị trí đầu tiên chưa được xử lý an toàn** nếu cả chunk đã hoàn tất. Chương trình có thể dùng cursor này:

```text
nextOffset = 100
read [100, 200)
  -> validate/transform
  -> commit output của [100, 200)
  -> nhận durable acknowledgment
  -> persist nextOffset = 200
  -> bắt đầu [200, 300)
```

**Điểm phân biệt:** `nextOffset=200` không phải “đã đọc đến 200”, mà theo hợp đồng là “mọi chỉ mục nhỏ hơn 200 trong snapshot đã được giải quyết an toàn”. Các bản ghi bị lọc hoặc bị từ chối cũng phải được **tính vào quyết định hoàn tất**: chúng có thể không tạo hàng output, nhưng chính sách lọc hoặc nhánh rejected cần được kiểm chứng, lưu/đối soát theo yêu cầu trước khi cho checkpoint tiến qua.

## 2. Thứ tự ghi sai và thứ tự ghi đúng

### 2.1. Sai: lưu tiến độ trước khi đầu ra được commit

```text
Đọc chunk C
    |
    v
Lưu checkpoint C là đã xong
    |
    +--- CRASH ---
    |
    v
Ghi kết quả C (chưa kịp thực hiện)

Restart -> đọc checkpoint -> bỏ qua C -> MẤT KẾT QUẢ.
```

Nếu đầu ra và checkpoint thuộc hai hệ thống độc lập, việc ghi checkpoint thành công **không kéo theo** kết quả đã tồn tại ở sink. Không dùng `lastReadRow`, `lastFetchedPage`, hoặc “future đã được tạo” làm checkpoint an toàn.

### 2.2. Đúng về thứ tự, nhưng vẫn cần chống trùng

```text
Đọc chunk C
    |
    v
Ghi kết quả C tới sink
    |
    v
Sink xác nhận durable commit
    |
    +--- CRASH trước checkpoint ---
    |
    v
Lưu checkpoint đã hoàn tất C

Restart sau crash -> C được đọc/ghi lại.
Sink phải nhận ra cùng C hoặc cùng event để tránh tác động lần hai.
```

Thứ tự này bảo vệ chống **mất kết quả do checkpoint đi trước**. Tuy nhiên, khi sink đã commit còn checkpoint chưa lưu, restart đọc lại C và gửi đầu ra lần nữa. Nếu sink thực hiện `balance += amount` hoặc `INSERT` không có khóa idempotency, tổng bị nhân. Vì vậy thiết kế phải nói rõ **ít nhất một lần xử lý (*at-least-once*)** và điều kiện nào biến replay thành **một lần tác động về mặt nghiệp vụ**.

### Mô hình trạng thái của một chunk

```text
NEW -> READING -> TRANSFORMED -> OUTPUT_COMMITTING
                                    |
                             commit thành công
                                    v
                             OUTPUT_CONFIRMED
                                    |
                             checkpoint durable
                                    v
                             PROGRESS_CONFIRMED

Lỗi ở bất kỳ điểm nào -> retry/reconcile theo khóa ổn định.
```

`OUTPUT_CONFIRMED` và `PROGRESS_CONFIRMED` là **hai mốc khác nhau**, không được suy diễn một mốc đã xảy ra chỉ vì mốc còn lại có tên “done” trong code.

## 3. Xác định ranh giới chunk và checkpoint

### 3.1. Một checkpoint phải gắn với một phiên bản nguồn

Giả sử đọc file CSV theo số dòng. Hôm nay dòng thứ 201 là giao dịch P201; ngày mai nguồn chèn thêm 10 dòng ở đầu file. Nếu chỉ lưu `offset=200` rồi chạy trên file đã đổi, 200 không còn chỉ cùng một ranh giới. Một checkpoint có ý nghĩa phải gắn với **snapshot bất biến** hoặc một cursor mà nguồn cam kết ổn định.

| Nguồn batch | Cursor thường dùng | Cần chốt thêm |
|---|---|---|
| File bất biến | Đường dẫn/ID phiên bản + byte offset hoặc chỉ mục dòng | Hash/ETag, encoding, record boundary và manifest |
| Danh sách file | Manifest version + file index + offset trong file | Thứ tự file, danh sách file cố định, checksum |
| DB snapshot | Snapshot/transaction token + khóa phân trang | Thứ tự truy vấn, primary key, chính sách snapshot |
| CDC/change log | Partition + log position/offset | Phạm vi partition, retention, commit transaction |
| Object storage | Version ID/ETag + vị trí hoặc tập object đã chốt | Không dựa vào danh sách đang thay đổi không có manifest |
| Tập theo `updated_at` | Cặp `(timestamp, stableId)` và cutoff/cơ chế overlap | Timestamp trùng, sửa hồi tố, DELETE và consistency |

Trong ví dụ Java của bài, dữ liệu nguồn là một `List` **đã chốt**, và cursor là **chỉ mục đầu tiên chưa giải quyết**. Với nguồn thật, đổi file/snapshot phải tạo **run khác hoặc quá trình reconcile**; không tiếp tục mốc cũ một cách mù quáng.

### 3.2. Dùng khoảng nửa mở để tránh sai biên

Khai báo chunk `[fromInclusive, toExclusive)`:

```text
Chunk A: [0, 100)    -> 0..99
Chunk B: [100, 200)  -> 100..199
Chunk C: [200, 250)  -> 200..249
```

Các chunk liên tiếp phải **không trùng, không hở**. Với nguồn cố định và xử lý tuần tự, checkpoint `next=100` nghĩa là chunk A đã được giải quyết; chunk B bắt đầu từ 100, không phải 101. Nếu cùng input được đọc bằng chunk size khác sau khi restart, khóa idempotency tính theo `(from,to)` có thể đổi; phải cố định **chính sách phân chunk trong run** hoặc dùng ID ổn định ở từng event/sink.

### 3.3. Metadata checkpoint tối thiểu

Ví dụ tài liệu checkpoint:

```json
{
  "runId": "orders-snapshot-2026-11-29-v1",
  "sourceSnapshotId": "orders-file-sha256-...",
  "pipelineVersion": "canonical-orders-v3",
  "chunkSize": 100,
  "nextOffset": 200,
  "lastConfirmedChunk": "[100,200)",
  "outputCommitRef": "sink-commit-84",
  "checkpointVersion": 7
}
```

Trường `outputCommitRef` phải tham chiếu một **xác nhận thật có thể đối soát**, không phải chuỗi tự phát trước khi ghi. Metadata có thể gồm checksum, số dòng hợp lệ, số rejected và version schema để kiểm replay. Khi cần nhiều partition, cursor là **vector** theo từng partition hoặc ranh giới tương ứng, không phải một số toàn cục do tự chọn.

## 4. Thế nào là “kết quả được xác nhận” ở từng loại sink?

Một hàm `send()` trả về không luôn có cùng mức bảo đảm. Hợp đồng phải nêu **bền vững**, **phạm vi nguyên tử** và **khả năng kiểm lại**.

| Loại sink | Điều nên coi là xác nhận | Không nên nhầm |
|---|---|---|
| Database có transaction | Transaction đã **commit thành công** theo bảo đảm durability đã cấu hình | Gọi `executeBatch` nhưng transaction chưa commit |
| Object storage | Upload đã được hoàn tất thành công; object/manifest thuộc phiên bản đích đã commit theo API | Đã ghi từng part hoặc buffer upload |
| File trên filesystem | File hoàn chỉnh được ghi/publish theo giao thức atomic và durability cần thiết | Đã ghi vào buffer của `BufferedWriter` hoặc mới `flush` |
| Message broker | Broker xác nhận theo mức durability/acks/transaction phù hợp | Producer chỉ đưa message vào queue nội bộ |
| HTTP API | Phản hồi thành công theo **hợp đồng idempotency và durability của API** | Mọi HTTP 200 đều có nghĩa tác động được lưu bền |
| Kho phân tán/warehouse | Job/transaction load được commit, có ID và phạm vi xác nhận | Job đã được submit/đang chạy |

**Tùy nền tảng, “durable” có độ mạnh khác nhau.** Phản hồi từ DB có thể phụ thuộc chế độ commit log và replica; ack broker có thể phụ thuộc cấu hình số bản sao; một dịch vụ API có thể trả thành công trước khi xử lý bất đồng bộ. Không tự gắn nhãn durable nếu tài liệu/giao thức sink không cam kết.

Đối với file publish bằng đường dẫn tạm rồi rename, atomic rename chỉ có ý nghĩa trong điều kiện filesystem hỗ trợ và thường có ràng buộc cùng filesystem; nó **không tự đảm bảo durability sau mất điện** nếu chưa đồng bộ dữ liệu và metadata theo môi trường. Với object storage, cách dùng **manifest/commit marker** và quy tắc độc giả chỉ đọc phiên bản đã publish thường rõ ràng hơn việc dựa vào sự tồn tại của vài file part.

### Xác nhận cả đầu ra chính và nhánh rejected

Một chunk có thể có 100 đầu vào, 90 hợp lệ, 10 sai schema. Nếu yêu cầu “không mất dấu dữ liệu sai”, chunk chỉ an toàn để checkpoint khi:

- 90 kết quả hợp lệ đã được commit theo hợp đồng.
- 10 bản ghi rejected/quarantine đã được lưu bền hoặc đã được xử lý bằng chính sách được công bố.
- Các số đếm đầu vào, accepted, rejected đã đối soát; không có bản ghi chưa được phân loại.

Nếu rejected sink thất bại mà output chính thành công, **không** coi chunk đã hoàn tất nếu hợp đồng yêu cầu lưu cả hai. Việc phối hợp hai sink cần giao dịch chung, outbox, một manifest hoàn tất hoặc khả năng retry **idempotent** cho cả hai nhánh.

## 5. Phân tích lỗi ở từng ranh giới

Giả định một source snapshot không đổi, một chunk C và một sink có khả năng idempotent:

| Thời điểm dừng/lỗi | Sink C đã bền chưa? | Checkpoint đã qua C chưa? | Cách phục hồi đúng |
|---|---|---|---|
| Trước đọc hoặc giữa decode | Chưa | Chưa | Đọc lại C |
| Sau transform trong RAM | Chưa | Chưa | Tính lại C với cùng version |
| Đang ghi, chưa biết kết quả | **Không chắc** | Chưa | Query trạng thái commit hoặc retry theo khóa idempotency |
| Sink báo lỗi trước commit nguyên tử | Chưa | Chưa | Retry/backoff hoặc fail; không tiến checkpoint |
| Sink đã commit, crash trước checkpoint | Có | Chưa | Replay C; sink xác nhận đã commit và không áp dụng lại |
| Checkpoint đang ghi, kết quả không rõ | Có | **Không chắc** | Đọc checkpoint bền; nếu chưa qua C thì replay idempotent |
| Checkpoint đã commit | Có | Có | Bắt đầu từ chunk tiếp theo |
| Chỉ một phần output C đã ghi | **Một phần** | Chưa | Hoàn tất/rollback/reconcile từng phần; không checkpoint sớm |

“Không chắc” là trạng thái rất quan trọng của mạng và hệ phân tán. Timeout hoặc connection reset **không chứng minh** server chưa commit. Nếu gửi lại một thao tác không idempotent sau timeout, có thể ghi trùng. Vì vậy sink cần **khóa yêu cầu ổn định**, câu truy vấn kiểm commit hoặc cơ chế transaction để retry mà không gây tác động lần hai.

### At-least-once và exactly-once có nghĩa gì ở đây?

- **At-least-once processing:** sau crash, một chunk hoặc event có thể chạy lại; nếu nguồn được giữ và checkpoint không đi trước output, dữ liệu không bị bỏ qua vì lý do checkpoint.
- **Idempotent effect:** gửi lại cùng thao tác với cùng khóa không thay đổi trạng thái sink lần thứ hai.
- **Exactly-once effect trong một phạm vi đã công bố:** mỗi sự kiện nghiệp vụ hợp lệ tạo một tác động cuối cùng, thường đạt nhờ transaction/conditional write/idempotency + replay, không phải do lệnh `checkpoint.save` đơn lẻ.
- **Exactly-once end-to-end:** cần xét **toàn chuỗi** nguồn, nhiều stage, state, sink và ranh giới transaction. Không suy luận từ mỗi bước đã được xử lý một lần trong RAM.

Nếu input có **hai sự kiện khác nhau nhưng cùng nội dung**, chúng vẫn có thể cần hai tác động. Khóa idempotency phải dựa trên **danh tính sự kiện hoặc danh tính chunk đầu ra ổn định**, không tự lấy `amount` hay payload hash làm ID nghiệp vụ.

## 6. Java 17: pipeline tuần tự chỉ nâng checkpoint sau khi sink commit

Ví dụ này dùng một **snapshot đầu vào bất biến**, chia thành chunk liên tiếp, chuẩn hóa bằng Stream API và yêu cầu một sink có giao thức **commit nguyên tử, idempotent theo khóa chunk**. API checkpoint phải lưu bền cursor và dùng kiểm tra `expectedNextOffset` để tránh ghi đè tiến độ giữa những worker cạnh tranh.

**Quan trọng:** các interface trong ví dụ mô tả **hợp đồng cho adapter production**. Việc đặt tên `DurableSink` hoặc trả một receipt trong Java **không tự biến triển khai thành bền vững**. Lớp minh họa trong bộ nhớ ở mục tiếp theo chỉ kiểm tra logic retry, không bảo vệ sau khi tắt tiến trình.

### 6.1. Mô hình nguồn, chunk, đầu ra và xác nhận

```java
import java.util.List;

record RunId(
    String sourceSnapshotId,
    String pipelineVersion,
    int chunkSize
) {}

record RawOrder(String eventId, String customerId, long amountCents) {}
record CanonicalOrder(String eventId, String customerId, long amountCents) {}

record ChunkKey(RunId run, int fromInclusive, int toExclusive) {}
record CommitReceipt(ChunkKey chunk, long committedRows) {}

interface DurableChunkSink {
    // Chỉ trả khi kết quả của cả chunk đã commit bền vững
    // hoặc chunk này đã commit trước đó với đúng cùng nội dung.
    // Phải từ chối cùng ChunkKey nhưng nội dung khác.
    CommitReceipt commitOnce(ChunkKey key, List<CanonicalOrder> rows);
}

interface DurableProgressStore {
    // Trả chỉ mục đầu tiên chưa được xác nhận an toàn.
    int loadNextOffset(RunId run);

    // Ghi bền vững, compare-and-set theo expectedOffset.
    // Chỉ được gọi với receipt đã xác minh từ sink tương ứng.
    void advance(
        RunId run,
        int expectedOffset,
        int newOffset,
        CommitReceipt receipt
    );
}
```

`RunId` gắn cursor với snapshot, version biến đổi và kích thước chunk. Nếu nguồn, quy tắc map hoặc chunking thay đổi, không reuse checkpoint như thể đó là cùng một run. Trong môi trường có nhiều tenant và sink chung, cần thêm namespace/tenant hoặc ID run thực sự duy nhất vào khóa.

### 6.2. Coordinator: thứ tự commit và checkpoint

```java
import java.util.List;
import java.util.Objects;

final class SequentialBatch {
    private SequentialBatch() {}

    static CanonicalOrder transform(RawOrder input) {
        Objects.requireNonNull(input, "input");
        if (input.eventId() == null || input.eventId().isBlank()
                || input.customerId() == null
                || input.customerId().isBlank()
                || input.amountCents() < 0) {
            throw new IllegalArgumentException("Invalid source order");
        }
        return new CanonicalOrder(
            input.eventId().strip(),
            input.customerId().strip(),
            input.amountCents()
        );
    }

    static void process(
        RunId run,
        List<RawOrder> fixedSnapshot,
        DurableChunkSink sink,
        DurableProgressStore progress
    ) {
        Objects.requireNonNull(run, "run");
        Objects.requireNonNull(fixedSnapshot, "fixedSnapshot");
        Objects.requireNonNull(sink, "sink");
        Objects.requireNonNull(progress, "progress");
        if (run.chunkSize() <= 0
                || run.sourceSnapshotId() == null
                || run.sourceSnapshotId().isBlank()
                || run.pipelineVersion() == null
                || run.pipelineVersion().isBlank()) {
            throw new IllegalArgumentException("Invalid run identity");
        }

        int from = progress.loadNextOffset(run);
        if (from < 0 || from > fixedSnapshot.size()) {
            throw new IllegalStateException("Checkpoint outside snapshot");
        }

        while (from < fixedSnapshot.size()) {
            // Không cộng int quá giới hạn; from + min(remaining, chunkSize).
            int to = from + Math.min(
                run.chunkSize(), fixedSnapshot.size() - from
            );
            ChunkKey key = new ChunkKey(run, from, to);

            // Biến đổi một chunk theo thứ tự input.
            List<CanonicalOrder> mapped = fixedSnapshot
                .subList(from, to)
                .stream()
                .map(SequentialBatch::transform)
                .toList();

            // BƯỚC 1: commit đầu ra, đợi xác nhận bền vững.
            CommitReceipt receipt = sink.commitOnce(key, mapped);
            if (receipt == null
                    || !key.equals(receipt.chunk())
                    || receipt.committedRows() != mapped.size()) {
                throw new IllegalStateException("Invalid sink receipt");
            }

            // BƯỚC 2: chỉ khi BƯỚC 1 thành công mới nâng progress.
            progress.advance(run, from, to, receipt);
            from = to;
        }
    }
}
```

Điều kiện `receipt.committedRows() == mapped.size()` chỉ là một kiểm tra **đếm**; nó **không xác minh đầy đủ tính đúng của payload**. Adapter sink phải bảo đảm commit đúng `ChunkKey`, chống viết cùng khóa với nội dung khác, và nên cung cấp checksum/commit version hoặc khả năng truy vấn để đối soát. Một receipt không đáng tin hoặc không có ý nghĩa durability không thể bảo vệ checkpoint, dù Java đã kiểm đếm.

Chương trình cố ý **không bắt rồi bỏ qua ngoại lệ** khi `transform`, `commitOnce` hoặc `advance` thất bại. Nếu một chunk chưa hoàn tất, vòng chạy dừng để kiểm tra, retry hoặc chuyển nhánh lỗi theo hợp đồng; không tăng `from` và báo như đã xử lý đầy đủ.

### Vì sao chunk cần có khóa idempotency?

Khi output commit thành công nhưng checkpoint thất bại, `process` có thể chạy lại **cùng `ChunkKey`**. Nếu sink hỗ trợ `commitOnce` đúng nghĩa, lần thứ hai được trả về receipt của commit cũ, không ghi lại một tổng mới. Nhưng khóa **theo chunk** không tự chống trùng giữa các **run khác nhau** hoặc khi cùng sự kiện xuất hiện trong **hai chunk khác nhau**. Nếu cần đúng một tác động cho từng sự kiện trên nhiều run/backfill, sink phải có thêm khóa **event/operation** ổn định và quy tắc update/replace theo phạm vi nghiệp vụ.

## 7. Minh họa retry với adapter trong bộ nhớ

Để nhìn thấy cửa sổ lỗi giữa output và checkpoint, có thể cài đặt **mô phỏng trong RAM**. Nó không phải sink bền vững: khi tiến trình tắt, cả map output và checkpoint đều biến mất. Mục đích chỉ là kiểm thứ tự các lời gọi và retry idempotent khi một lời gọi save thất bại.

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

final class MemorySink implements DurableChunkSink {
    private final Map<ChunkKey, List<CanonicalOrder>> committed =
        new HashMap<>();

    @Override
    public CommitReceipt commitOnce(
            ChunkKey key, List<CanonicalOrder> rows) {
        List<CanonicalOrder> immutable = List.copyOf(rows);
        List<CanonicalOrder> previous = committed.putIfAbsent(
            key, immutable
        );
        if (previous != null && !previous.equals(immutable)) {
            throw new IllegalStateException(
                "Same chunk key with different output"
            );
        }
        return new CommitReceipt(key, immutable.size());
    }

    int committedChunks() {
        return committed.size();
    }
}

final class MemoryProgress implements DurableProgressStore {
    private final Map<RunId, Integer> next = new HashMap<>();
    private boolean failFirstAdvance;

    MemoryProgress(boolean failFirstAdvance) {
        this.failFirstAdvance = failFirstAdvance;
    }

    @Override
    public int loadNextOffset(RunId run) {
        return next.getOrDefault(run, 0);
    }

    @Override
    public void advance(
            RunId run, int expected, int to, CommitReceipt receipt) {
        if (failFirstAdvance) {
            failFirstAdvance = false;
            throw new IllegalStateException(
                "SIMULATED_FAILURE_AFTER_OUTPUT_COMMIT"
            );
        }
        if (loadNextOffset(run) != expected
                || receipt == null
                || !run.equals(receipt.chunk().run())
                || receipt.chunk().fromInclusive() != expected
                || receipt.chunk().toExclusive() != to) {
            throw new IllegalStateException("Checkpoint CAS mismatch");
        }
        next.put(run, to);
    }
}
```

Chạy minh họa với hai chunk, mỗi chunk hai đơn:

```java
import java.util.List;

RunId run = new RunId("snapshot-orders-v1", "transform-v1", 2);
List<RawOrder> source = List.of(
    new RawOrder("e01", "KH01", 1000),
    new RawOrder("e02", "KH02", 2000),
    new RawOrder("e03", "KH01", 3000),
    new RawOrder("e04", "KH03", 4000)
);

MemorySink sink = new MemorySink();
MemoryProgress progress = new MemoryProgress(true);

try {
    SequentialBatch.process(run, source, sink, progress);
} catch (IllegalStateException simulated) {
    // Chunk [0,2) đã commit vào MemorySink.
    // Checkpoint vẫn bằng 0 vì lần save đầu tiên đã bị mô phỏng lỗi.
}

if (sink.committedChunks() != 1
        || progress.loadNextOffset(run) != 0) {
    throw new AssertionError("Failure window was not reproduced");
}

SequentialBatch.process(run, source, sink, progress);
// Chunk [0,2) được retry nhưng không thêm lần thứ hai.
// Chunk [2,4) được xử lý tiếp.

if (sink.committedChunks() != 2
        || progress.loadNextOffset(run) != 4) {
    throw new AssertionError("Retry/checkpoint handling is wrong");
}
```

Hai interface mang tên `Durable...` nhằm mô tả yêu cầu production, còn `MemorySink`/`MemoryProgress` **không thỏa yêu cầu bền vững**; không được dùng chúng để kết luận đã có crash recovery thật. Muốn kiểm reboot, thay chúng bằng backend lưu bền, kill/restart giữa các thao tác, rồi đối soát sink và checkpoint thực tế.

## 8. Ghi chunk phải nguyên tử hoặc có cơ chế phục hồi phần ghi dở

Nếu một chunk có 100 kết quả và sink chỉ ghi thành công 73 kết quả rồi timeout, không thể lưu `nextOffset=end`. Có vài chiến lược:

| Cách ghi | Cách bảo vệ | Điều phải kiểm |
|---|---|---|
| Transaction cả chunk trên cùng DB | Ghi 100 kết quả trong transaction, commit hoặc rollback cả chunk | Transaction thật sự bao trùm dữ liệu, receipt sau commit |
| `UPSERT` từng event theo unique key | Retry từng event không tạo thêm tác động | Bản thiếu được ghi bù; xử lý conflict cùng ID |
| File tạm + manifest commit | Reader chỉ thấy chunk sau khi manifest công bố đầy đủ | Kiểm checksum, version, cleanup file dở |
| Message broker có transaction | Commit toàn bộ message theo transaction nếu broker hỗ trợ | Phạm vi transaction, ack và consumer visibility |
| Outbox trên DB | Ghi dữ liệu + event outbox trong cùng transaction | Worker phát outbox retry idempotent, consumer chịu replay |

Khi không có transaction chung, cần **tách trạng thái “một phần đã ghi” khỏi “chunk hoàn tất”**. Ví dụ mỗi đầu ra có khóa `(runId,eventId)`, sink lưu idempotent, và chỉ ghi chunk commit marker sau khi mọi event được xác nhận. Nếu marker đã tồn tại, restart có thể kiểm đối chiếu số lượng/checksum rồi tiếp tục. Một marker chưa có **không chứng minh** chưa có output nào được ghi; retry vẫn phải an toàn.

### Quy tắc cho phép làm lại

Để retry cho kết quả giống nhau, cần cố định:

- **Snapshot nguồn và thứ tự record**.
- **Version chuẩn hóa/biến đổi**, timezone, locale, đơn vị và bảng tham chiếu.
- **Khóa event và chunk** (không cấp UUID mới trong mỗi lần retry).
- **Quy tắc làm tròn và tổng hợp**, nhất là dữ liệu tiền.
- **Đích ghi và namespace run**: một run cũ không được vô tình append lại vào báo cáo đã publish của run mới.

Một phép `map` dựa trên `Instant.now()`, random không seed hoặc tỷ giá hiện tại sẽ tạo output khác khi replay; sink phải báo conflict nếu cùng chunk key nhưng payload khác, thay vì chọn bản mới nhất tùy ý.

## 9. Cùng database: kết hợp output và checkpoint trong một transaction

Nếu cả kết quả và tiến độ đều nằm trong **một database hỗ trợ transaction**, thiết kế mạnh hơn là **cập nhật cả hai trong một giao dịch**:

```text
BEGIN TRANSACTION
  kiểm tra version/checkpoint hiện hành
  ghi/upsert output của chunk C
  ghi marker đã hoàn tất C (nếu cần)
  nâng nextOffset từ from lên to có kiểm tra điều kiện
COMMIT

COMMIT thành công -> cả output và checkpoint bền cùng nhau
ROLLBACK/FAILED   -> không có checkpoint tiến trước output
```

Đây là **trường hợp đặc biệt** mà output và progress được xác nhận **cùng lúc tại commit**, thay vì phải có hai commit tách rời. Về mặt bất biến, checkpoint vẫn chỉ trở thành bền khi output tương ứng cũng bền. Nó tránh cửa sổ lỗi giữa hai hệ **trong phạm vi transaction được DB bảo đảm**, nhưng không bao trùm một HTTP API hoặc broker ở ngoài giao dịch đó.

Ví dụ lược đồ SQL cho một run:

```sql
CREATE TABLE batch_progress (
    run_id        VARCHAR(160) PRIMARY KEY,
    next_offset   BIGINT NOT NULL,
    version_no    BIGINT NOT NULL
);

CREATE TABLE canonical_orders (
    run_id        VARCHAR(160) NOT NULL,
    event_id      VARCHAR(160) NOT NULL,
    customer_id   VARCHAR(160) NOT NULL,
    amount_cents  BIGINT NOT NULL,
    PRIMARY KEY (run_id, event_id)
);
```

Trong transaction, có thể sử dụng optimistic concurrency:

```sql
UPDATE batch_progress
SET next_offset = :to_offset,
    version_no = version_no + 1
WHERE run_id = :run_id
  AND next_offset = :from_offset
  AND version_no = :expected_version;
```

Phải kiểm **số hàng được update đúng bằng 1**, nếu không transaction cần rollback/reconcile. SQL trên chỉ thể hiện phần tiến độ: thao tác ghi `canonical_orders` phải ở **cùng transaction**, với kiểm tra uniqueness và chính sách UPSERT/conflict cụ thể. Nếu một `eventId` có thể xuất hiện trong nhiều record hợp lệ, grain/primary key phải đổi cho phù hợp; không tự gộp các nghiệp vụ khác nhau theo ID quá hẹp.

Nếu tiến độ được tạo mới, thao tác insert ban đầu cũng phải tránh race giữa hai worker. Với database không cung cấp transaction/conditional update phù hợp, hoặc sink khác DB, cần một giao thức khác thay vì tuyên bố hai lệnh ghi riêng lẻ là nguyên tử.

## 10. Output và checkpoint ở hai hệ: outbox, idempotency và reconciliation

Khi output vào warehouse/object store còn checkpoint ở database khác, thường **không có commit nguyên tử chung**. Thực tế cần chọn một trong những mẫu sau:

1. **Output idempotent + checkpoint sau ack:** khi restart, replay phần chưa checkpoint; sink không ghi trùng cùng khóa. Có thể đạt một lần tác động trong phạm vi khóa và phiên bản đã công bố.
2. **Transactional outbox:** lưu trạng thái nghiệp vụ/ý định phát kết quả và outbox trong một transaction DB; worker sau đó chuyển sang hệ khác với khóa idempotency, đánh dấu outbox đã gửi khi có ack phù hợp.
3. **Staging + manifest publish:** ghi các part có định danh cố định, kiểm đếm/checksum, rồi công bố manifest nguyên tử theo khả năng nền tảng; chỉ khi công bố thành công mới nâng tiến độ tương ứng.
4. **Reconciliation có thể chạy lại:** lưu metadata đủ để so input snapshot, output commit marker và checkpoint, sau đó tái ghi phần thiếu mà không nhân phần đã có.

Một ACK từ hệ thống đích chỉ xác nhận **những gì API ấy cam kết**. Nếu API trả “accepted for processing” rồi xử lý bất đồng bộ, checkpoint có thể cần chờ trạng thái job hoàn tất (hoặc phải chuyển trách nhiệm xử lý sang một hàng đợi bền với cam kết rõ) thay vì coi `202 Accepted` là kết quả cuối.

### Điều kiện để upsert thực sự idempotent

Ví dụ kết quả cuối theo `(sourceId,eventId)` là một hàng canonical đã được chuẩn hóa. `UPSERT` cùng nội dung vào cùng khóa có thể idempotent. Nhưng:

- `UPDATE total = total + amount` **không** idempotent nếu chạy lại.
- `INSERT` với khóa tự sinh mới mỗi lần retry **không** idempotent.
- Ghi cùng khóa nhưng **nội dung khác** phải được giải quyết bằng version guard hoặc báo conflict, không âm thầm lấy lần cuối.
- Một sự kiện được xử lý bởi hai run khác nhau có thể cần **thay thế** output của run cũ thay vì cộng hai kết quả.
- Dedupe theo payload hash có thể xóa nhầm hai sự kiện hợp lệ có cùng tiền/nội dung.

**Idempotency là thuộc tính của một thao tác và khóa nghiệp vụ**, không chỉ là việc gọi lại một phương thức Java.

## 11. Xử lý song song: chỉ tiến checkpoint đến ranh giới liên tục đã xác nhận

Trong batch có nhiều worker, các chunk có thể hoàn tất **không theo thứ tự**:

```text
Chunk A [0,100)     -> confirmed
Chunk B [100,200)   -> đang retry
Chunk C [200,300)   -> confirmed

Không được lưu nextOffset=300:
  vì [100,200) chưa có đầu ra được xác nhận.

Ranh giới liên tục an toàn hiện tại: nextOffset=100.
```

Đây là **contiguous confirmed frontier**: mốc xa nhất mà **mọi chunk phía trước nó đã an toàn**. Nếu checkpoint chỉ lưu một `nextOffset`, không thể nhảy qua “lỗ hổng” chưa commit, dù nhiều chunk phía sau đã xong. Các chunk C đã commit sẽ được replay sau restart nếu frontier chưa tiến qua B; do đó chúng vẫn cần idempotency hoặc một bảng marker hoàn tất chunk bền vững để bỏ qua an toàn.

### Bộ theo dõi frontier tối giản

Ví dụ in-memory dưới đây nhận thông báo **sau durable ack của sink**; nó chưa phải checkpoint store bền:

```java
import java.util.HashMap;
import java.util.Map;

final class ContiguousFrontier {
    private final Map<Integer, Integer> confirmedByStart = new HashMap<>();
    private int next;

    ContiguousFrontier(int initialNext) {
        if (initialNext < 0) {
            throw new IllegalArgumentException("Negative frontier");
        }
        next = initialNext;
    }

    void markConfirmed(int from, int to) {
        if (from < 0 || to <= from) {
            throw new IllegalArgumentException("Invalid chunk range");
        }
        if (to <= next) {
            return; // Đã nằm trước ranh giới an toàn.
        }
        if (from < next) {
            throw new IllegalStateException("Overlapping frontier");
        }
        Integer old = confirmedByStart.putIfAbsent(from, to);
        if (old != null && old != to) {
            throw new IllegalStateException("Conflicting chunk range");
        }
        while (confirmedByStart.containsKey(next)) {
            next = confirmedByStart.remove(next);
        }
    }

    int nextOffset() {
        return next;
    }
}
```

Sử dụng:

```java
ContiguousFrontier frontier = new ContiguousFrontier(0);
frontier.markConfirmed(0, 100);
frontier.markConfirmed(200, 300);
// frontier.nextOffset() == 100, vì còn thiếu [100,200).

frontier.markConfirmed(100, 200);
// frontier.nextOffset() == 300.
```

**Không dùng `frontier.nextOffset()` để ghi checkpoint khi chưa xác minh receipt của mọi chunk.** Với hệ nhiều worker, phải phối hợp version/CAS/fencing token khi cập nhật tiến độ bền vững; hai coordinator cạnh tranh không được ghi mốc thấp hơn đè mốc cao hơn hoặc nâng qua lỗ hổng. Nếu một run được chia thành nhiều file/partition, có thể cần vector frontier theo từng nguồn và metadata của từng chunk, không ép tất cả vào một số.

### Barrier và checkpoint phân tán

Một hệ xử lý phân tán có thể dùng **barrier** để đồng bộ dữ liệu, trạng thái và offset giữa các operator. Nhưng checkpoint “hoàn tất” theo runtime không mặc nhiên chứng minh mọi **side effect bên ngoài** đã commit bền nếu sink không tích hợp giao thức checkpoint/transaction. Cần kiểm điều kiện sink tham gia checkpoint hoặc bảo đảm retry idempotent.

## 12. Snapshot và lịch sử thay đổi: tránh cursor không ổn định

Với batch quét DB theo trang:

```sql
SELECT *
FROM orders
WHERE (updated_at, id) > (:last_updated_at, :last_id)
ORDER BY updated_at, id
LIMIT :page_size;
```

Cặp `(updated_at,id)` giúp phá hòa khi nhiều dòng cùng timestamp, **nhưng chưa tự giải quyết** dữ liệu thay đổi trong lúc quét. Nếu một giao dịch được sửa hồi tố với timestamp không tăng, hoặc một dòng bị xóa trước khi đọc, cursor có thể bỏ sót. Với việc đọc snapshot cố định, cần ràng buộc transaction/cutoff hoặc cơ chế nguồn; với incremental change, cần CDC/log, watermark/overlap và reconciliation theo hợp đồng.

Một bài toán phổ biến là ghép danh sách file ở object storage khi file mới liên tục xuất hiện. Nếu checkpoint theo “chỉ số file thứ 10 trong danh sách hiện tại”, danh sách mới có thể đổi thứ tự và làm mất/bị lặp file. **Chốt manifest đầu vào có version, thứ tự và hash/ETag** sẽ giúp cursor có nghĩa qua restart.

### Snapshot và thay đổi code

Không resume một checkpoint cũ bằng pipeline có quy tắc biến đổi mới mà không quyết định tương thích. Ví dụ hôm qua parse tiền bằng cent, hôm nay đổi sang đồng nhưng sink vẫn ghi chung: replay các chunk chưa checkpoint sẽ trộn đơn vị trong cùng run. Tên run/checkpoint nên chứa hoặc tham chiếu **phiên bản biến đổi** và snapshot bảng tham chiếu; khi thay đổi không tương thích, tạo run mới hoặc thực hiện migration/tái tính có kiểm chứng.

## 13. Phục hồi sau lỗi, retry và điều tiết tải

Một coordinator đáng tin cần phân loại lỗi theo khả năng retry:

| Lỗi | Ví dụ | Cách phản ứng |
|---|---|---|
| **Input invalid** | Thiếu ID, sai tiền, timestamp không parse được | Reject/quarantine và đối soát; không retry vô hạn cùng payload |
| **Transient sink failure** | Mạng timeout, rate limit, sink đang quá tải | Retry có giới hạn và backoff; dùng idempotency key |
| **Unknown commit outcome** | Mất kết nối ngay sau khi server xử lý | Query commit marker hoặc retry idempotent; không đoán thất bại |
| **Permanent output conflict** | Cùng `ChunkKey` nhưng dữ liệu khác | Dừng và điều tra snapshot/version; không overwrite âm thầm |
| **Checkpoint CAS conflict** | Worker khác đã nâng offset | Tải lại state, xác minh ownership và kết quả; không đặt mốc tùy ý |
| **Checkpoint unavailable** | DB lưu tiến độ bị lỗi | Giữ output đã commit, retry save; không tiến sang chunk khác như đã an toàn nếu workflow yêu cầu tuần tự |
| **Partial write** | Chỉ 73/100 kết quả được ghi | Rollback, complete idempotent hoặc reconcile; không nâng mốc |
| **Resource exhaustion** | Queue đầy, buffer lớn, quá nhiều group | Backpressure/spill/fail an toàn; không bỏ input rồi checkpoint |

Khi sink chậm, `producer → transformer → sink` cần buffer có giới hạn và backpressure. Nếu cứ đọc trước hàng triệu chunk rồi chỉ có một sink tiêu thụ, số dữ liệu *in-flight* có thể vượt ngân sách RAM. Giới hạn số chunk đang xử lý song song, số bytes/chunk, số lần retry và tuổi tác vụ; quản lý ack/ownership để không mất dữ liệu.

### Chờ retry không có nghĩa đã tiến độ

Một chunk đang retry vẫn nằm **sau checkpoint an toàn** cho đến khi output được xác nhận. Nếu chương trình có hàng đợi retry bền, có thể chuyển trách nhiệm sang hàng đợi ấy theo giao thức rõ ràng; nhưng việc “đã enqueue vào RAM” không đủ để xóa nó khỏi nguồn. Nếu retry quá hạn SLA, fail hoặc đưa sang nhánh lỗi **được lưu bền** theo chính sách, sau đó mới quyết định checkpoint.

## 14. Đối soát đầu vào–đầu ra khi kết quả không phải luôn một-một

Với pipeline gồm lọc, chuẩn hóa, join và group, số dòng output **không nhất thiết** bằng số dòng input:

- `filter` có thể loại một số bản ghi **đúng hợp đồng**.
- `map` thường giữ số bản ghi hợp lệ nếu biến đổi 1:1.
- `flatMap` hoặc join 1:N có thể **nhân số dòng** có chủ đích.
- `groupingBy`/aggregate có thể gộp hàng nghìn dòng thành một số nhóm.
- Rejected/quarantine có thể tạo **đầu ra thứ hai** cần lưu bền.

Do đó “đã xác nhận kết quả tương ứng” không phải luôn là `outputRows == inputRows`. Nó có nghĩa **mọi bản ghi đầu vào của chunk đã được phân loại và tác động tương ứng đã được ghi theo hợp đồng**.

### Ví dụ hợp đồng chunk

Giả sử 100 input gồm 92 bản ghi hợp lệ và 8 bản ghi sai. Trong 92 hợp lệ, 2 bản là cùng event được gửi lại và đã được loại theo ID:

```text
input_count = 100
invalid_count = 8
valid_delivery_count = 92
redelivery_count = 2
unique_valid_events = 90

100 = 8 + 2 + 90    // các nhánh rời nhau trên lượt nhận
```

Nếu output là **một hàng cho mỗi sự kiện hợp lệ duy nhất**, có thể có 90 output rows; nếu output là **tổng theo khách**, có thể chỉ còn 12 dòng. Cần kiểm các bất biến của phép tổng, ví dụ tổng tiền theo 90 event duy nhất bằng tổng tiền trong 12 nhóm (cùng đơn vị, không overflow, không có join fan-out). Chỉ khi output tương ứng và nhánh lỗi đã commit phù hợp mới nâng checkpoint.

### Metadata đối soát nên lưu

| Metadata | Vai trò |
|---|---|
| `runId` / `snapshotId` | Xác định đúng tập đầu vào |
| `chunkKey` / `from,to` | Truy vết ranh giới đã xác nhận |
| `inputCount` / `acceptedCount` / `rejectedCount` | Kiểm phần dữ liệu đã giải quyết |
| `outputCount` / `groupCount` | Đọc đúng theo grain của đầu ra |
| `amountSumCents` / checksum | Đối soát nội dung khi thích hợp |
| `transformVersion` / referenceSnapshot | Đảm bảo replay cùng ngữ nghĩa |
| `sinkCommitRef` / `commitTime` | Bằng chứng đầu ra đã được commit |
| `checkpointVersion` / `nextOffset` | Điều tra tiến độ và các lần retry |

Không lưu toàn bộ payload hoặc thông tin cá nhân không cần thiết vào log/metric. Metric theo `runId`/nhóm source/version có thể giúp điều tra, nhưng ID riêng lẻ số lượng lớn không thích hợp làm nhãn metric có cardinality cao.

## 15. Batch, streaming và xử lý phân tán: điểm chung và khác

| Khía cạnh | Batch hữu hạn | Streaming liên tục | Distributed batch/stream |
|---|---|---|---|
| Ranh giới | Chunk/file/manifest, biết cutoff | Offset/partition/window và event-time | Nhiều chunk/partition, có thể hoàn tất lệch thứ tự |
| Nguồn | Nên chốt snapshot bất biến | Log/queue có replay và retention | Ranh giới từng source partition |
| Tiến độ | Vị trí chunk/file đã giải quyết | Offset/checkpoint trạng thái + timer/watermark | Frontier liên tục hoặc vector theo partition |
| Tính toán | Có thể gom/lưu tạm rồi publish | Kết quả có thể cập nhật/retract | Có shuffle, checkpoint barrier, rescale |
| Sink | Transaction, manifest, upsert | Idempotent/transactional output, changelog | Commit protocol nhất quán trên nhiều worker |
| Lỗi | Retry chunk đã commit hoặc chưa commit | Replay bản ghi và phục hồi state | Worker crash, duplicate task, speculative execution |

Trong streaming, lưu offset/source progress trước khi output và state cần thiết được checkpoint có thể tạo rủi ro bỏ dữ liệu tương tự batch. Nhưng checkpoint của một runtime streaming có thể bao gồm cả **state, timers và source positions** dưới một barrier; thứ tự chính xác phụ thuộc framework và sink integration. Không được suy diễn rằng Java `stream().map(...).toList()` có các bảo đảm đó.

Với distributed batch, một chunk có thể bị gán lại sau khi worker timeout, dù worker cũ thực tế vẫn đang chạy (*duplicate execution*). **Fencing token**, version/CAS trên checkpoint, sink idempotency và marker commit theo task attempt giúp ngăn hai worker công bố kết quả mâu thuẫn. Một khóa output chỉ theo “ID worker” dễ thay đổi khi retry và không bảo vệ khỏi ghi trùng cùng dữ liệu nghiệp vụ.

### Publish kết quả toàn job

Đôi khi từng chunk đã commit vào vùng staging nhưng báo cáo chỉ được xem là **đã hoàn tất** khi **mọi chunk** được xác nhận và các chỉ số đối soát đạt yêu cầu. Khi đó:

```text
Chunk A confirmed +
Chunk B confirmed +
Chunk C confirmed
      |
      v
Final validation (count/checksum/reference versions)
      |
      v
Publish manifest / switch active version
      |
      v
Report run=COMPLETED
```

Checkpoint từng chunk và **công bố kết quả toàn job** là hai trạng thái khác nhau. Không hiển thị “đã chạy xong” chỉ vì một số chunk đầu đã lưu checkpoint; cũng không để consumer nhìn file staging chưa được publish nếu hợp đồng đòi output nguyên khối.

## 16. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Nguyên tắc thay thế |
|---|---|---|
| Lưu `lastReadOffset` ngay khi đọc | Crash sau checkpoint làm mất output chưa ghi | Chỉ tiến qua kết quả đã xác nhận |
| Coi `send()` trả về là sink đã commit | Buffer/network chưa bền nhưng checkpoint đã tiến | Dựa vào contract durable ack của sink |
| Bắt exception rồi luôn tăng cursor | Bản ghi lỗi chưa được ghi/rejected an toàn bị bỏ | Dừng, retry, quarantine và đối soát |
| Sink append không có khóa idempotency | Crash sau sink trước checkpoint tạo bản ghi/tổng trùng | Unique key/conditional upsert/transaction |
| Sinh UUID mới cho chunk retry | Sink không nhận ra lần ghi lại cùng chunk | Khóa xác định từ snapshot/run/range |
| Đếm đầu ra bằng đầu vào trong mọi bài toán | Join/group/filter bị coi sai hoặc dữ liệu sai lọt qua | Kiểm theo grain và hợp đồng |
| Chỉ lưu một offset cho nhiều worker | Nhảy qua chunk chưa xác nhận | Frontier liên tục/vector checkpoint |
| Resume trên file/table đã thay đổi | Offset trỏ sang bản ghi khác | Snapshot/manifest/version bất biến |
| Coi timeout là write chắc chắn thất bại | Retry một write đã commit gây trùng | Query marker hoặc retry idempotent |
| Ghi checkpoint vào file RAM/cache không bền | Restart quay về tiến độ cũ không dự kiến | Durable progress store và idempotent output |
| Đổi chunk size nhưng reuse chunk ID cũ | Cùng input có khóa retry khác, khó reconcile | Đóng băng chunk policy trong run |
| Ghi cùng khóa nhưng nội dung mới âm thầm overwrite | Che nguồn/transform không xác định | Phát hiện conflict hoặc versioned replacement |
| Finalize job trước khi mọi chunk/rejected branch xong | Báo cáo thiếu dữ liệu | Manifest publish sau đối soát toàn bộ |

## 17. Ma trận kiểm thử phục hồi và thứ tự commit

Một chương trình chạy đúng một lần trên dữ liệu bình thường chưa chứng minh xử lý restart an toàn. Cần thử lỗi **tại từng ranh giới** và so output với bản tính lại từ snapshot đã chốt.

| Ca kiểm thử | Tiêm lỗi/điều kiện | Kỳ vọng |
|---|---|---|
| Bình thường | 250 input, chunk 100 | Tiến độ 0→100→200→250; output đủ, không thừa |
| Lỗi decode | Một input giữa chunk sai schema | Chưa checkpoint qua lỗi nếu nhánh rejected chưa bền |
| Crash trước output | Dừng sau transform | Replay chunk, không mất kết quả |
| Sink timeout chưa biết commit | Mất kết nối sau gửi | Query/retry theo chunk key, không nhân tác động |
| Sink commit rồi checkpoint fail | Crash đúng giữa hai bước | Replay an toàn, receipt cũ, không ghi trùng |
| Partial sink write | Chỉ 73/100 output được ghi | Không checkpoint tới cuối; hoàn tất/reconcile |
| Checkpoint đang commit | Save trả timeout | Đọc durable progress rồi retry idempotent nếu cần |
| Checkpoint CAS conflict | Hai worker cạnh tranh | Không ghi đè tiến độ hoặc skip chunk |
| Chunk cuối không đủ kích thước | 250 input, size 100 | Cuối là `[200,250)`, không đọc quá nguồn |
| Snapshot thay đổi | Chèn/xóa dòng trong file | Chặn resume hoặc dùng snapshot/version mới |
| Đổi transformation | Cùng chunk key nhưng nội dung khác | Báo conflict, không overwrite im lặng |
| Chunk size đổi | Chạy lại run với size khác | Từ chối hoặc có migration hợp đồng |
| Sự kiện trùng qua hai chunk | Một eventId xuất hiện hai lần | Chính sách event dedup riêng, không chỉ dedup chunk |
| Nhiều output sink | Main commit, rejected sink fail | Không checkpoint trước khi cả hai nhánh được giải quyết |
| Hoàn tất lệch thứ tự | A, C confirmed; B pending | Frontier chỉ vượt A, chưa vượt C |
| Retry sau checkpoint | Chunk cũ được gửi lại do task duplicate | Sink/marker không tạo tác động trùng |
| Trạng thái nguồn không ổn định | Pagination timestamp trùng / CDC delete | Không bỏ sót khi dùng cursor theo hợp đồng |
| Output dạng aggregate | Group/join thay số dòng | Kiểm sum/count theo grain, không ép bằng input rows |
| Restore nhiều worker | Rescale/chunk reassignment | Ownership/CAS/fencing giữ progress nhất quán |

### Kiểm tra nhanh thứ tự với Java 17

Với các lớp ở mục 6–7:

```java
MemorySink sink = new MemorySink();
MemoryProgress progress = new MemoryProgress(true);
RunId run = new RunId("snapshot-v1", "transform-v1", 2);
List<RawOrder> input = List.of(
    new RawOrder("e1", "KH1", 1000),
    new RawOrder("e2", "KH2", 2000),
    new RawOrder("e3", "KH3", 3000)
);

boolean failedAfterOutput = false;
try {
    SequentialBatch.process(run, input, sink, progress);
} catch (IllegalStateException expected) {
    failedAfterOutput = true;
}
if (!failedAfterOutput || sink.committedChunks() != 1
        || progress.loadNextOffset(run) != 0) {
    throw new AssertionError("Wrong failure boundary");
}

SequentialBatch.process(run, input, sink, progress);
if (sink.committedChunks() != 2
        || progress.loadNextOffset(run) != 3) {
    throw new AssertionError("Retry did not finish consistently");
}
```

Test này kiểm **logic mô phỏng trong RAM**. Kiểm định production cần khởi động lại tiến trình thật, dùng backend thật, ngắt kết nối đúng cửa sổ commit, đối soát checksum/IDs, và kiểm cả việc dữ liệu đã được ack có còn sau restart hay mất điện theo mức durability đã công bố.

## 18. Checklist trước khi công bố batch có thể tiếp tục

1. **Nguồn có snapshot hoặc cursor ổn định không?** Có `runId`, manifest/snapshot version và policy đổi dữ liệu không?
2. **Ý nghĩa của checkpoint là gì?** `nextOffset` có thực sự là “đầu vào đầu tiên chưa được xử lý an toàn”?
3. **Ranh giới chunk** có dùng `[from,to)`, không hở/trùng và cố định chunking trong run không?
4. **Kết quả cần xác nhận gồm những nhánh nào?** Output chính, rejected, metrics/manifest hoặc side output bắt buộc?
5. **Ack của sink** có thực sự biểu thị commit bền của toàn chunk theo hợp đồng, không chỉ enqueue/submit?
6. **Khi timeout không rõ kết quả**, có commit marker, idempotency key hoặc khả năng reconcile không?
7. **Checkpoint có được lưu sau output ack**, hoặc được commit nguyên tử cùng output trong một DB, không đi trước?
8. **Nếu crash sau output trước checkpoint**, replay có bị nhân tác động không? Khóa event/chunk có ổn định không?
9. **Partial write** có rollback/commit marker hoặc retry từng output an toàn không?
10. **Checkpoint store có durable CAS/version/fencing**, tránh worker cũ ghi đè mốc mới hoặc nhảy qua lỗ hổng không?
11. **Khi xử lý song song**, đã đo ranh giới confirmed liên tục, không lấy offset lớn nhất đã hoàn thành làm frontier chưa?
12. **Khi normalize, group, join**, đã đối soát số liệu theo grain/đơn vị thay vì giả định số output bằng input chưa?
13. **Khi đổi schema/transform/snapshot**, quy trình tạo run mới, migration hoặc backfill có rõ không?
14. **Lỗi và tải cao** có được retry có giới hạn, backpressure/spill, cảnh báo và bảo toàn quyền sở hữu dữ liệu không?
15. **Publish toàn job** có chờ đủ chunk, đủ nhánh lỗi và các kiểm tra cuối không?
16. **Đã tiêm lỗi ở mọi ranh giới** và so kết quả sau restart với bản tính lại trên cùng snapshot chưa?

**Kết luận:** checkpoint của batch là **cam kết về mức độ hoàn tất dữ liệu**, không phải chỉ là dấu vị trí đã đọc. Với mỗi chunk, cần chốt nguồn và khóa idempotency, xử lý toàn bộ đầu vào theo hợp đồng, đợi đầu ra tương ứng được xác nhận bền vững, rồi mới lưu tiến độ; khi có thể, hãy commit output và checkpoint cùng một transaction. Vì crash có thể xảy ra sau output nhưng trước checkpoint, replay phải được xử lý an toàn bằng khóa ổn định, idempotent sink và đối soát. Đặt đúng ranh giới đó giúp pipeline DATA_PROCESSING tiếp tục từ sự cố mà không âm thầm bỏ qua dữ liệu hoặc nhân đôi kết quả.
