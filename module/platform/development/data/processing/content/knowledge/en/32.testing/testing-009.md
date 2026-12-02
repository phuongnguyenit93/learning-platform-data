# Kiểm thử lỗi giữa ghi kết quả và xác nhận tiến độ

Trong một pipeline xử lý dữ liệu, hoàn thành phép biến đổi **chưa có nghĩa là dữ liệu đã được xử lý an toàn**. Sau khi chuẩn hóa, lọc, join hoặc tổng hợp, chương trình còn phải **ghi kết quả xuống nơi lưu trữ** và **xác nhận đã xử lý đến đâu** để lần chạy tiếp theo biết điểm bắt đầu. Nếu tiến trình dừng giữa hai thao tác đó, hệ thống có thể ghi trùng kết quả hoặc bỏ mất dữ liệu.

Bài học thuộc chương **Kiểm thử** của module **DATA_PROCESSING**. Ta sẽ kiểm thử cửa sổ lỗi này trong cả batch và streaming, từ vòng lặp Java Collections/Stream API đến consumer có offset, checkpoint hoặc hệ thống xử lý phân tán. Mục tiêu là chứng minh dữ liệu cuối cùng đúng sau khi lỗi và phục hồi, chứ không chỉ chứng minh một lần chạy không phát sinh exception.

## 1. Nhận diện hai thao tác độc lập

Xét consumer đọc các sự kiện đơn hàng và cập nhật tổng doanh thu:

1. Đọc sự kiện `order-42` ở offset `42`, số tiền `100`.
2. Kiểm tra, chuẩn hóa và tính toán.
3. **Ghi kết quả**: cập nhật tổng doanh thu trong database.
4. **Xác nhận tiến độ**: ghi checkpoint hoặc commit offset để lần sau không đọc lại sự kiện.

Trong ví dụ này, giả sử checkpoint riêng lưu **offset cuối cùng đã xử lý thành công**, ban đầu là `41`. Với một consumer Kafka, cần phân biệt: offset commit lên Kafka thường biểu thị **offset kế tiếp sẽ đọc**; sau khi xử lý offset `42`, giá trị commit tương ứng thường là `43`. Hai cách biểu diễn không được hoán đổi trong chương trình.

```mermaid
sequenceDiagram
    participant S as Nguồn sự kiện
    participant W as Worker
    participant D as Kho kết quả
    participant P as Kho tiến độ
    S->>W: Sự kiện offset 42
    W->>W: validate / transform / aggregate
    W->>D: Ghi kết quả
    D-->>W: Xác nhận ghi bền vững
    Note over W,P: Điểm lỗi cần kiểm thử
    W->>P: Xác nhận đã xử lý offset 42
    P-->>W: Xác nhận tiến độ
```

Nếu worker chết **sau khi database đã commit kết quả nhưng trước khi checkpoint được commit**, lần khởi động lại vẫn thấy checkpoint `41` và đọc lại offset `42`. Nếu phép ghi cộng dồn được thực hiện lần nữa, tổng doanh thu tăng `200` thay vì `100`.

Đảo thứ tự cũng không tự giải quyết vấn đề: nếu **xác nhận offset trước khi ghi kết quả** rồi tiến trình chết, nguồn có thể coi sự kiện đã xử lý trong khi database chưa nhận được gì. Đây là lỗi **mất dữ liệu**.

Điều quan trọng là xác định **ranh giới bền vững (durability boundary)**: một lệnh `write()` trả về, một bản tin được đưa vào hàng đợi, một file được đóng, và một giao dịch database thật sự `COMMIT` thành công có thể mang các mức bảo đảm rất khác nhau. Kiểm thử phải đặt điểm lỗi ở ranh giới **kết quả đã thật sự bền vững** và **tiến độ chưa bền vững**.

## 2. Xác định hợp đồng xử lý trước khi kiểm thử

Không phải mọi pipeline đều có cùng cam kết. Cần ghi rõ ít nhất bốn yếu tố:

| Yếu tố | Câu hỏi thiết kế | Ví dụ |
|---|---|---|
| Nguồn có phát lại được không? | Sau khi restart, có thể đọc lại bản ghi chưa xác nhận không? | Kafka partition, file input bất biến, batch có run ID |
| Kết quả ghi như thế nào? | Là `INSERT`, `UPSERT` theo khóa, cộng dồn, ghi object hay gọi API? | Cộng doanh thu khác với ghi đè theo `eventId` |
| Tiến độ được giữ ở đâu? | Offset, checkpoint, trạng thái batch, watermark hay số phiên? | Bảng `processing_progress`, Kafka offset commit |
| Phạm vi tính đúng là gì? | Cần không mất, không trùng hiệu ứng, đúng thứ tự, hay atomic nhiều sink? | Mỗi đơn hàng chỉ cộng doanh thu một lần |

Các thuật ngữ cần phân biệt:

- **At-most-once:** có thể bỏ mất sự kiện nếu đã xác nhận trước khi hiệu ứng ghi thành công.
- **At-least-once:** sự kiện chưa xác nhận sẽ được phát lại; **có thể xử lý và ghi nhiều lần**.
- **Exactly-once effect:** dù một sự kiện được đọc/xử lý lại, **tác động nghiệp vụ quan sát được ở sink chỉ xuất hiện một lần** trong phạm vi đã xác định. Có thể đạt được bằng giao dịch chung hoặc idempotency/deduplication bền vững; không đồng nghĩa code chỉ chạy một lần.

Với pipeline có phép `filter`, một sự kiện bị loại có thể không sinh ra dòng kết quả nhưng **vẫn phải được ghi nhận là đã xử lý** theo chính sách checkpoint. Với `join` và tổng hợp theo cửa sổ, dữ liệu đang giữ trong state cũng tham gia vào hợp đồng: khôi phục offset mà không khôi phục state tương ứng có thể tạo kết quả sai.

### Các bất biến (invariant) phải chứng minh

1. **Không mất kết quả:** mọi sự kiện hợp lệ đã được nguồn chấp nhận và thuộc phạm vi xử lý cuối cùng đều có hiệu ứng mong đợi, trừ khi được loại theo quy tắc đã công bố.
2. **Không nhân đôi hiệu ứng:** phát lại cùng một sự kiện không làm tăng số bản ghi, số tiền hoặc số lần gọi tác vụ không idempotent.
3. **Tiến độ không đi trước kết quả:** hệ thống không xác nhận một sự kiện khi hiệu ứng bắt buộc của nó chưa được lưu bền vững, trừ khi có giao thức giao dịch bảo đảm cả hai cùng commit.
4. **Có khả năng phục hồi:** sau lỗi, worker có thể khởi động lại, đọc lại đúng phạm vi cần thiết và tiếp tục tiến lên.
5. **State nhất quán:** checkpoint, trạng thái phép tổng hợp, watermark và kết quả đã phát tương ứng với cùng một điểm xử lý theo bảo đảm mà hệ thống công bố.

## 3. Ma trận tiêm lỗi vào các thời điểm quyết định

Hãy dùng một sự kiện có định danh ổn định `eventId=order-42`, offset `42`, giá trị `100`, checkpoint ban đầu `41` và tổng kết quả ban đầu `0`.

| Thời điểm worker gặp lỗi | Trạng thái bền vững khi lỗi | Hành vi khi chạy lại | Điều cần xác nhận |
|---|---|---|---|
| **Trước khi ghi** | Chưa có kết quả, tiến độ vẫn `41` | Đọc lại `42` và ghi kết quả | Tổng cuối `100`, tiến độ `42` |
| **Đang ghi, chưa rõ commit** | Có thể đã commit hoặc rollback | Phải chấp nhận cả hai tình huống | Tổng cuối vẫn `100` |
| **Sau commit kết quả, trước checkpoint** | Kết quả `100`, tiến độ `41` | Phát lại sự kiện `42` | Không cộng thành `200` |
| **Đang checkpoint, mất phản hồi xác nhận** | Checkpoint có thể là `41` hoặc `42` | Tiếp tục hoặc phát lại | Không mất, không trùng hiệu ứng |
| **Sau checkpoint bền vững** | Kết quả `100`, tiến độ `42` | Tiếp tục từ sự kiện sau | Không ghi lại `42` |
| **Checkpoint trước khi ghi (thiết kế sai)** | Tiến độ `42`, kết quả `0` | Nguồn bỏ qua `42` | Bài kiểm thử phải phát hiện mất `100` |

Ma trận này kiểm tra **kết quả bền vững** và **tiến độ bền vững**, không dựa vào số lần hàm Java được gọi. Riêng tình huống mất phản hồi từ sink hoặc checkpoint là trạng thái **không xác định từ góc nhìn worker**: không thể chỉ dùng biến boolean `writeSucceeded` của tiến trình để suy ra điều gì thật sự đã được commit.

## 4. Mô hình sửa lỗi: idempotency hoặc giao dịch

### 4.1. Ghi idempotent theo định danh ổn định

Nếu cùng một sự kiện được phát lại, sink cần nhận diện được đó là **cùng một tác động**. Một khóa như `(pipeline, partition, eventId)` hoặc khóa nghiệp vụ đã được xác định ổn định có thể dùng để chống ghi trùng. Khóa này phải **giữ nguyên sau retry, restart và rebalancing**, không được tạo UUID mới mỗi lần xử lý lại.

Ví dụ:

- Với output là một bản ghi trạng thái hiện tại, có thể `UPSERT` theo khóa bất biến và phiên bản, kèm quy tắc tránh ghi lùi phiên bản.
- Với output là **cộng doanh thu**, `UPSERT total = total + amount` tự thân **không idempotent**. Cần bảng đánh dấu sự kiện đã áp dụng, và thao tác đánh dấu + cộng tổng phải nằm trong **cùng một giao dịch**.
- Với ghi file/object, cần chiến lược tên output xác định, ghi tạm rồi công bố nguyên tử theo khả năng của storage, cùng manifest hoặc commit marker chống công bố trùng.
- Với API bên ngoài, ưu tiên idempotency key được hệ thống nhận hỗ trợ; nếu API không hỗ trợ, phải xử lý riêng nguy cơ tác động hai lần.

**Không chỉ ghi bảng `processed_events` rồi cập nhật tổng ở giao dịch khác**: tiến trình có thể chết giữa hai lệnh và để lại trạng thái “đã xử lý” nhưng doanh thu chưa tăng.

### 4.2. Ghi kết quả và checkpoint trong cùng giao dịch

Nếu cả kết quả và tiến độ đều nằm trong **một database hỗ trợ giao dịch**, có thể commit chung chúng. Ví dụ minh họa bằng SQL kiểu PostgreSQL:

```sql
BEGIN;

-- Khóa hàng tiến độ của đúng job + partition trong giao dịch.
SELECT last_offset
FROM processing_progress
WHERE job = :job AND partition_id = :partition
FOR UPDATE;

-- Ứng dụng kiểm tra sự kiện chưa được xử lý và thứ tự hợp lệ.
-- Bảng applied_events có UNIQUE(job, event_id).
WITH accepted AS (
    INSERT INTO applied_events (job, event_id)
    VALUES (:job, :event_id)
    ON CONFLICT (job, event_id) DO NOTHING
    RETURNING event_id
)
INSERT INTO daily_totals (day_bucket, total_amount)
SELECT :day_bucket, :amount
FROM accepted
ON CONFLICT (day_bucket)
DO UPDATE SET total_amount =
    daily_totals.total_amount + EXCLUDED.total_amount;

UPDATE processing_progress
SET last_offset = :current_offset
WHERE job = :job
  AND partition_id = :partition
  AND last_offset = :previous_offset;

-- Kiểm tra UPDATE ảnh hưởng đúng 1 hàng; nếu không thì ROLLBACK.
COMMIT;
```

Giả định: hàng tiến độ đã được khởi tạo; ứng dụng xử lý **có thứ tự trong mỗi partition**, giữ khóa giao dịch đến khi commit và kiểm tra điều kiện `:previous_offset`. Khi bản ghi đã được ghi nhận trong checkpoint, ứng dụng bỏ qua hoặc đối soát trước khi chạy SQL tương ứng. Không giả định offset của một hệ thống nguồn luôn liên tiếp nhau: có thể có khoảng trống giữa các bản ghi được phát cho consumer, vì vậy dùng checkpoint quan sát được thay cho phép trừ offset cứng.

Nếu tiến trình chết **trước COMMIT**, cả thay đổi doanh thu lẫn checkpoint rollback. Nếu chết **sau COMMIT**, cả hai bền vững. Nếu broker bên ngoài chưa nhận được xác nhận offset, consumer có thể đọc lại nhưng bảng `applied_events` ngăn cộng trùng và tiến độ trong database cho biết sự kiện đã được áp dụng.

Giao dịch database **không tự làm cho commit offset ở broker bên ngoài trở thành một phần cùng giao dịch**. Việc đạt hiệu ứng đúng một lần phụ thuộc vào quy tắc phát lại, dedup bền vững và ranh giới sink. Khi có nhiều sink độc lập, có thể cần transactional outbox, idempotent downstream consumer hoặc giao thức điều phối phù hợp; một lệnh `COMMIT` của database không bao phủ mọi side effect bên ngoài.

## 5. Kiểm thử Java: mô phỏng crash và replay

Ví dụ sau dùng **Java 17+ và JUnit 5**. Ta mô phỏng hai thành phần lưu bền vững riêng biệt: `FakeSink` chứa tổng doanh thu và tập ID đã áp dụng, `FakeProgress` chứa offset cuối cùng xác nhận. “Khởi động lại” được mô phỏng bằng cách chạy lại hàm xử lý với **cùng hai kho trạng thái**. Đây là unit test của hợp đồng replay; nó **không** chứng minh transaction hoặc độ bền của database thật.

```java
import org.junit.jupiter.api.Test;
import java.util.HashSet;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

class WriteThenConfirmTest {
    record Event(long offset, String eventId, long amount) {}

    static final class FakeSink {
        final Set<String> appliedEventIds = new HashSet<>();
        long totalAmount = 0;

        // Trong fake này, thao tác kiểm tra ID + cộng tổng là nguyên tử.
        // Production phải dùng transaction/conditional write bền vững.
        void applyOnce(Event event) {
            if (appliedEventIds.add(event.eventId())) {
                totalAmount += event.amount();
            }
        }
    }

    static final class FakeProgress {
        long lastConfirmedOffset = 41;
    }

    enum CrashAt {
        NONE,
        BEFORE_WRITE,
        AFTER_WRITE_BEFORE_CONFIRM,
        AFTER_CONFIRM
    }

    static final class SimulatedCrash extends RuntimeException {}

    static void process(
            Event event,
            FakeSink sink,
            FakeProgress progress,
            CrashAt crashAt) {
        // Replay của một sự kiện đã xác nhận thì bỏ qua.
        if (event.offset() <= progress.lastConfirmedOffset) {
            return;
        }

        if (crashAt == CrashAt.BEFORE_WRITE) {
            throw new SimulatedCrash();
        }

        sink.applyOnce(event); // Mô phỏng kết quả đã commit.

        if (crashAt == CrashAt.AFTER_WRITE_BEFORE_CONFIRM) {
            throw new SimulatedCrash();
        }

        progress.lastConfirmedOffset = event.offset();

        if (crashAt == CrashAt.AFTER_CONFIRM) {
            throw new SimulatedCrash();
        }
    }

    @Test
    void replayAfterEachCrashKeepsExactlyOneBusinessEffect() {
        Event event = new Event(42, "order-42", 100);

        for (CrashAt fault : new CrashAt[] {
                CrashAt.BEFORE_WRITE,
                CrashAt.AFTER_WRITE_BEFORE_CONFIRM,
                CrashAt.AFTER_CONFIRM
        }) {
            FakeSink sink = new FakeSink();
            FakeProgress progress = new FakeProgress();

            assertThrows(SimulatedCrash.class,
                    () -> process(event, sink, progress, fault));

            // Mô phỏng worker mới đọc lại sự kiện từ nguồn.
            process(event, sink, progress, CrashAt.NONE);

            assertEquals(100, sink.totalAmount,
                    "Doanh thu không được mất hoặc cộng trùng: " + fault);
            assertEquals(Set.of("order-42"), sink.appliedEventIds);
            assertEquals(42, progress.lastConfirmedOffset);
        }
    }

    @Test
    void redeliveryWithoutCrashAlsoDoesNotDoubleCount() {
        Event event = new Event(42, "order-42", 100);
        FakeSink sink = new FakeSink();
        FakeProgress progress = new FakeProgress();

        process(event, sink, progress, CrashAt.NONE);
        process(event, sink, progress, CrashAt.NONE);

        assertEquals(100, sink.totalAmount);
        assertEquals(42, progress.lastConfirmedOffset);
    }
}
```

Các assertion quan trọng là **giá trị tổng** `100`, **tập ID đã áp dụng** chỉ chứa một ID và **offset đã xác nhận** là `42`. Nếu sửa `applyOnce` thành phép cộng vô điều kiện, test với điểm lỗi `AFTER_WRITE_BEFORE_CONFIRM` sẽ thất bại: sau replay tổng thành `200`. Nếu sửa logic thành xác nhận trước rồi mới ghi, điểm lỗi trước write sẽ làm test phát hiện mất kết quả khi chạy lại.

Để dùng được mô hình trên ngoài đơn luồng, phải xác định thứ tự xử lý theo partition, tính nguyên tử của phép kiểm tra ID và cập nhật tổng, cách chống hai worker tranh nhau cùng ID, và cách xử lý offset đã xử lý nhưng chưa được ghi vào checkpoint. `HashSet`, `long` và biến trong bộ nhớ **không phải cơ chế bảo đảm bền vững trong production**.

## 6. Nâng cấp từ unit test lên integration test với lỗi thật

Một unit test bằng exception chỉ mô phỏng quyết định logic. Nó không tái hiện được việc tiến trình bị giết khi database đang commit, bộ đệm chưa flush, transaction timeout, network partition hoặc consumer group rebalancing. Integration test cần một **nguồn phát lại được**, **sink bền vững thật**, **kho checkpoint** và khả năng **khởi động tiến trình mới** sau khi gây lỗi.

### Quy trình có thể lặp lại

1. **Chuẩn bị dữ liệu:** phát một tập nhỏ có khóa cố định, chẳng hạn sự kiện `A=100`, `B=50`, `C=20`; lưu trước tổng mong đợi `170` và các `eventId` duy nhất.
2. **Đặt điểm lỗi có điều khiển:** dùng fault hook chạy ngay sau khi sink xác nhận đã commit và ngay trước thao tác checkpoint. Dừng worker đúng một lần tại ranh giới đó; không dùng `Thread.sleep()` để đoán thời điểm.
3. **Quan sát trạng thái trung gian:** xác nhận sink có kết quả `A` nhưng checkpoint chưa vượt sự kiện `A`. Nếu sink đang trong transaction, kiểm tra trạng thái commit thực tế.
4. **Khởi động worker mới:** tạo process/consumer mới với bộ nhớ sạch, cùng thông tin nguồn, sink và checkpoint. Cho phép nguồn phát lại `A`.
5. **Đợi đến điều kiện kết thúc xác định:** toàn bộ tập dữ liệu cần kiểm thử được xử lý và tiến độ đạt mốc kỳ vọng. Dùng polling có thời hạn và điều kiện rõ ràng; không dựa trên một khoảng ngủ tùy ý.
6. **Đối soát cuối cùng:** kết quả chứa đúng các khóa hoặc tổng mong đợi; không có bản ghi nhân đôi, không có tác động phụ dư thừa, checkpoint hợp lệ; không có lỗi bị nuốt trong log.
7. **Lặp ở các ranh giới khác:** trước write, sau write, lúc commit, sau checkpoint, khi mất phản hồi, trong retry và khi hai worker cùng thử xử lý.

Sơ đồ kiểm thử:

```mermaid
flowchart TD
    A[Seed dữ liệu có eventId cố định] --> B[Chạy worker]
    B --> C[Sink commit thành công]
    C --> D[Tiêm lỗi trước checkpoint]
    D --> E[Khởi động worker mới]
    E --> F[Đọc lại từ offset cũ]
    F --> G[Sink dedup hoặc giao dịch an toàn]
    G --> H[Checkpoint tiến lên]
    H --> I{Đối soát kết quả và tiến độ}
    I -->|Đúng| J[Test pass]
    I -->|Mất hoặc trùng| K[Test fail]
```

Đối với broker có consumer group, cần kiểm tra thực sự rằng partition được gán lại và offset được đọc lại, thay vì test tình cờ dùng cache hoặc trạng thái trong bộ nhớ của worker cũ. Với database, query từ một kết nối khác sau commit để xác minh dữ liệu thật sự đã bền vững và hiển thị.

### Kiểm thử trạng thái “commit thành công nhưng mất phản hồi”

Khi ứng dụng gửi lệnh ghi và kết nối đứt trước khi nhận response, tồn tại **hai kết quả hợp lệ ở phía server**: giao dịch đã commit hoặc chưa commit. Test phải tạo/đối chiếu cả hai trường hợp, rồi cho retry cùng `eventId`.

- Nếu commit **chưa** diễn ra, retry phải tạo hiệu ứng một lần.
- Nếu commit **đã** diễn ra, retry phải nhận diện hiệu ứng cũ và không thực hiện lại.

Chỉ khẳng định “không retry nếu thấy timeout” sẽ làm mất dữ liệu ở nhánh chưa commit. Chỉ “retry rồi cộng tiếp” sẽ làm trùng ở nhánh đã commit.

## 7. Các tình huống nâng cao theo kiểu pipeline

| Kiểu pipeline | Lỗi cần tiêm | Kết quả kiểm thử phải bảo đảm |
|---|---|---|
| **Batch đọc file** | Ghi xong bảng đích nhưng chưa đánh dấu batch hoàn tất | Chạy lại cùng `batchId` không sinh bản xuất trùng; có thể đối soát số dòng |
| **Stream với offset** | Sink commit xong nhưng broker chưa nhận offset commit | Redelivery không tăng tổng hoặc chèn lại bản ghi |
| **Stream xử lý theo cửa sổ** | Phát tổng cửa sổ rồi crash trước checkpoint state | Phục hồi không phát tổng hai lần vào sink hoặc dùng khóa kết quả idempotent |
| **Join hai luồng** | Crash khi một phía state đã cập nhật, output chưa xác nhận | Khôi phục state/offset nhất quán; không bỏ hoặc nhân đôi kết quả join |
| **Distributed partition** | Worker chết và partition được gán cho worker khác | Chỉ một trạng thái được công bố; tránh ghi cạnh tranh bằng quyền sở hữu/fencing |
| **Nhiều sink** | Sink A commit, sink B lỗi | Recovery đưa hệ thống về trạng thái nhất quán theo hợp đồng hoặc ghi nhận tác vụ cần bù |
| **Dead-letter queue** | Ghi bản ghi lỗi vào DLQ rồi chưa checkpoint | Không nhân đôi bản ghi lỗi ngoài chính sách; có ID để khử trùng lặp |
| **Backpressure** | Sink chậm, bộ đệm đầy, worker restart | Không xác nhận dữ liệu còn nằm trong bộ đệm dễ mất; bộ nhớ không tăng vô hạn |

### Đặc biệt với aggregate, groupBy và join

Kiểm thử “số hàng đầu ra không tăng” thường chưa đủ. Với `Collectors.groupingBy(...)` hoặc phép tổng hợp theo key, một sự kiện phát lại có thể **không tạo thêm hàng nào** nhưng vẫn làm giá trị bên trong hàng tăng sai. Vì vậy, phải assert **giá trị từng nhóm**, tổng số tiền, số phần tử đã tính và các bất biến chéo giữa nguồn và sink.

Trong streaming có state và window, cần thêm các ca:

- Crash sau khi lưu state trong bộ nhớ nhưng trước snapshot/checkpoint bền vững.
- Crash sau khi xuất kết quả cửa sổ nhưng trước khi offset/state tương ứng được checkpoint.
- Sự kiện đến trễ làm sửa kết quả cửa sổ đã phát; output có version hoặc khóa để cập nhật thay vì cộng trùng.
- Phân vùng xử lý lại sau rebalance; worker cũ tiếp tục ghi muộn cần bị từ chối qua fencing token hoặc cơ chế sở hữu an toàn.

Nếu công cụ stream tuyên bố bảo đảm exactly-once ở state nội bộ, vẫn cần kiểm chứng **sink bên ngoài** có tham gia đúng giao thức commit hay có xử lý retry idempotent. Cam kết nội bộ không tự động bao phủ một HTTP API hoặc database khác.

## 8. Thiết kế phép đo và tiêu chí pass/fail

Không dựa vào `log.info("processed")` để kết luận xử lý thành công. Log có thể được ghi trước khi commit, thiếu sau crash hoặc bị lặp sau retry. Nên kiểm tra trực tiếp trạng thái bền vững.

| Phép đo/khẳng định | Ví dụ đối với `A=100, B=50, C=20` | Lỗi phát hiện |
|---|---|---|
| Số `eventId` có hiệu ứng độc nhất | `3` | Thiếu sự kiện hoặc ghi nhiều bản theo key |
| Tổng giá trị nghiệp vụ | `170` | Double count dù số hàng không đổi |
| Tập khóa kết quả | `{A,B,C}` | Bỏ mất hoặc gán nhầm sự kiện |
| Tiến độ cuối cùng | Đã xác nhận hết tập đầu vào | Kẹt replay hoặc checkpoint đi trước |
| Khả năng restart | Worker mới hoàn tất trong thời hạn định trước | Không hồi phục hoặc retry vô hạn |
| Side effect bên ngoài | Mỗi tác vụ có cùng idempotency key chỉ tác động một lần | Gửi email/thanh toán/webhook trùng |
| Tính nhất quán cửa sổ | Tổng từng window khớp dữ liệu và late-event policy | State/output không khớp checkpoint |

Khi kiểm thử ngẫu nhiên các điểm crash, nên lưu seed, ID, vị trí lỗi, loại checkpoint và trạng thái cuối để tái hiện được. Tách ba nhóm kết quả: **bài test pass**, **bài test fail do sai bất biến**, và **bài test không kết luận được** vì fault injection chưa đạt đúng ranh giới.

Một bài kiểm thử tốt sẽ **fail** khi ta cố tình thay sink idempotent bằng phép cộng không có dedup, hoặc đổi thứ tự thành xác nhận trước khi ghi. Đây là cách đánh giá rằng test thật sự phát hiện lỗi cần phòng tránh.

## 9. Các lỗi thiết kế kiểm thử thường gặp

**Chỉ assert hàm được gọi một lần.** Sau restart, việc xử lý lại là hoàn toàn có thể và đôi khi là hành vi mong đợi. Cần assert **hiệu ứng tại sink**, không phải số lần thực thi.

**Chỉ dùng exception trong cùng JVM.** Exception giả lập hữu ích ở mức unit test, nhưng chưa xác minh dữ liệu bền vững khi process chết đột ngột. Phải bổ sung integration test có restart thật và trạng thái external được giữ nguyên.

**Nhầm ghi vào buffer với commit.** Kafka producer, database driver hoặc object storage có thể nhận request bất đồng bộ. Điểm lỗi “sau write” chỉ có nghĩa khi đã biết điều kiện nào xác nhận dữ liệu bền vững.

**Tạo lại ID khi replay.** Nếu `eventId` do worker sinh ngẫu nhiên cho từng lần thử, dedup sẽ coi retry là sự kiện mới. Cần ID từ nguồn hoặc khóa xác định ổn định theo bản ghi.

**Kiểm tra mỗi row count.** Aggregate có thể nhân đôi giá trị mà vẫn chỉ có một hàng theo key. Phải kiểm tra cả số lượng, giá trị và các ràng buộc dữ liệu.

**Nhầm offset đã đọc với offset đã xử lý.** Consumer có thể đọc trước nhiều bản ghi, xử lý song song và nhận kết quả không đúng thứ tự. Không được xác nhận quá một khoảng có bản ghi chưa hoàn tất.

**Test bỏ qua sink phụ.** Nếu output chính và DLQ/audit/outbox cùng mang ý nghĩa nghiệp vụ, phải xác định side effect nào cần tính đúng một lần, side effect nào được phép phát lại, và cách truy hồi khi commit một phần.

**Xem crash thành công là test thành công.** Điều kiện cần là **khôi phục sau crash** với kết quả đúng. Một test chỉ kiểm tra worker bị giết đúng lúc mới kiểm thử được cơ chế tiêm lỗi, chưa kiểm thử được data correctness.

## 10. Bài tập áp dụng

Thiết kế pipeline nhận các sự kiện `(eventId, productId, quantity)`, lọc `quantity > 0`, nhóm theo `productId` rồi cập nhật bảng tổng số lượng. Source có thể phát lại bản ghi chưa xác nhận; sink và checkpoint nằm ở hai hệ thống khác nhau.

1. Tạo dữ liệu `E1=(A, X, 3)`, `E2=(B, X, 2)`, `E3=(C, Y, 4)`. Kết quả mong đợi là `X=5`, `Y=4`.
2. Tiêm crash sau khi cộng `E2` vào kết quả nhưng trước khi xác nhận tiến độ. Cho chạy lại với cùng ID. Nếu tổng `X=7` thì tìm nguyên nhân và bổ sung dedup bền vững.
3. Tiêm lỗi trước ghi và sau checkpoint; kiểm tra không mất bản ghi và worker tiếp tục từ đúng offset.
4. Kiểm tra trường hợp sink commit nhưng phản hồi bị mất: retry có tạo thêm tác động không?
5. Mở rộng thành cửa sổ 5 phút và hai partition: xác định checkpoint/state nào cần đồng bộ để không phát lại sai tổng.

**Tiêu chí hoàn thành:** sau mọi điểm lỗi đã liệt kê, kết quả cuối vẫn là `X=5`, `Y=4`; không mất sự kiện hợp lệ, không cộng trùng và tiến độ được xác nhận chỉ sau khi hiệu ứng cần thiết đã bền vững. Hãy mô tả rõ cơ chế đáp ứng điều đó (transaction chung, dedup idempotent, outbox hoặc sink có bảo đảm tương đương) và bổ sung ít nhất một kiểm thử cố tình làm sai để chứng minh bộ test có khả năng phát hiện lỗi.
