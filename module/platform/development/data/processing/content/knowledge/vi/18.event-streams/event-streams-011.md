# Dừng có kiểm soát và tiếp tục từ vị trí đã xác nhận

> **Chương:** Luồng sự kiện  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming, xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Một dịch vụ liên tục đọc sự kiện thanh toán, chuẩn hóa đơn vị tiền, khử trùng lặp theo `eventId` rồi tổng hợp doanh thu theo khu vực và cửa sổ 5 phút. Khi cần triển khai phiên bản mới, đội vận hành yêu cầu dịch vụ **dừng có kiểm soát** (*graceful shutdown*). Nếu tiến trình dừng ngay sau khi đọc một sự kiện nhưng trước khi ghi kết quả, dữ liệu có thể bị mất. Nếu ghi xong kết quả nhưng chưa xác nhận vị trí đọc, khởi động lại có thể nhận sự kiện ấy lần nữa và cộng doanh thu hai lần.

Vì vậy, một pipeline không thể chỉ dừng bằng `break` hay ghi lại “dòng cuối đã nhìn thấy”. Phải phân biệt **đọc**, **xử lý xong**, **ghi kết quả bền vững** và **xác nhận tiến độ** (*commit/acknowledge checkpoint*). Khi chạy lại, consumer tiếp tục từ **vị trí đã được xác nhận theo đúng hợp đồng**, và chuẩn bị xử lý lại những bản ghi có kết quả chưa chắc đã được cam kết.

**Nguyên tắc cốt lõi:** khi dừng, ngừng nhận công việc mới, hoàn tất hoặc xử lý dở dang một cách tường minh, bảo đảm trạng thái và đầu ra theo chính sách, rồi mới xác nhận tiến độ an toàn. Khi tiếp tục, sử dụng checkpoint đã cam kết — **không suy ra từ con trỏ đọc xa nhất, thời gian hiện tại hay log cuối cùng vừa in**.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt `read cursor`, `in-flight`, `processed`, `sink committed` và `checkpoint/acknowledged position`.
2. Thiết kế trình tự dừng: yêu cầu dừng → ngừng nạp → đợi/giải quyết tác vụ đang chạy → flush/commit → checkpoint → bàn giao/đóng tài nguyên.
3. Hiểu ngữ nghĩa lưu **offset kế tiếp** theo partition và vì sao không được xác nhận qua một “khoảng trống” chưa xử lý.
4. Phân biệt các bảo đảm *at-most-once*, *at-least-once* và *exactly-once* theo **toàn đường source–state–sink**, không chỉ tại consumer.
5. Viết mô phỏng Java 17 đọc sự kiện theo thứ tự, dừng có kiểm soát, tạo lỗi giữa ghi sink và checkpoint rồi phục hồi bằng sink idempotent.
6. Xử lý sự kiện lỗi (*poison event*), retry, dead-letter/quarantine, cancellation, timeout, backpressure và state theo cửa sổ.
7. Thiết kế đối soát offset, lag, checkpoint, đầu ra đã commit và các ca kiểm thử restart/rebalance trong streaming và phân tán.

## 2. Từ vựng về tiến độ: đọc không phải đã xác nhận

Xét một partition có các bản ghi mang offset tăng dần:

```text
Partition p0:
  offset 100 -> event A
  offset 101 -> event B
  offset 102 -> event C
  offset 103 -> event D
```

Các mức tiến độ khác nhau:

| Khái niệm | Nghĩa | Có thể dùng làm điểm tiếp tục an toàn không? |
| --- | --- | --- |
| **Read/fetched position** | Broker/client đã trả về bản ghi tới vị trí nào | Không, vì còn bản ghi chưa xử lý |
| **Scheduled position** | Bản ghi đã được đưa vào queue/task | Không, task có thể chưa chạy hoặc bị hủy |
| **Processed** | Logic parse, normalize, filter, join, aggregate đã chạy | Chưa đủ nếu trạng thái/đầu ra chưa bền vững |
| **Sink committed** | Tác động cần thiết ở sink được xác nhận theo hợp đồng | Quan trọng, nhưng checkpoint có thể chưa theo kịp |
| **Acknowledged/committed position** | Vị trí nguồn được xác nhận để không cần đọc lại phần trước | Chỉ an toàn nếu mọi tác động tương ứng đã được cam kết hoặc có cơ chế phục hồi đúng |
| **Checkpointed state** | Snapshot keyed/window/dedup state được lưu nhất quán với nguồn | Bắt buộc với xử lý có trạng thái khi yêu cầu khôi phục tương ứng |

Một `poll` có thể lấy sẵn 500 message vào bộ đệm, trong khi thực tế chỉ 200 message đã được ghi bền vững. Nếu commit offset cuối của 500 message, việc restart có thể **bỏ qua 300 message chưa hoàn tất**.

### Offset kế tiếp và offset cuối đã xử lý

Một số hệ thống ghi checkpoint theo **offset kế tiếp sẽ đọc**; đây là quy ước thường gặp với consumer offset theo partition. Nếu offset 100, 101 và 102 đã an toàn, checkpoint theo quy ước này là `nextOffset = 103`. Khi chạy lại, consumer bắt đầu từ offset 103.

```text
Đã commit kết quả: 100, 101, 102
Chưa commit:       103, 104, ...

Checkpoint: nextOffset = 103
Resume:     đọc từ 103 (bao gồm)
```

Một hệ thống khác có thể lưu **offset cuối đã xác nhận** là 102. Hai cách đều có thể dùng, nhưng **không được lẫn** hai quy ước vì rất dễ bỏ sót hoặc xử lý lại một dòng do lỗi ±1.

Offset thường có phạm vi **riêng cho từng partition**; không giả định offset 103 của partition 0 có quan hệ thứ tự toàn cục với offset 103 của partition 1. Khi nguồn là file, token tiếp tục có thể là byte offset, logical record index hoặc cursor opaque, tùy hợp đồng nguồn; không thể mặc nhiên dùng số dòng CSV nếu record có xuống dòng bên trong.

## 3. Bất biến an toàn trước khi xác nhận tiến độ

Giả sử partition xử lý tuần tự và checkpoint lưu `nextOffset = c`. Hợp đồng an toàn tối thiểu:

> Mọi bản ghi thuộc phạm vi nguồn cần xử lý có offset **nhỏ hơn c** đã có quyết định hoàn tất và tác động cần thiết được ghi bền vững hoặc được thay bằng một quyết định bỏ/quarantine cũng đã được lưu bền vững theo chính sách.

Nếu consumer đã nhận các offset `[100, 105)` nhưng chỉ 100–102 được hoàn tất, ta chỉ được xác nhận `nextOffset = 103`. Các bản 103–104 có thể đang xử lý hoặc chưa được xử lý.

Với partition xử lý song song, **không thể** commit bằng `max(completedOffset)+1`. Phải tìm một **tiền tố liên tục** (*contiguous completed prefix*) của các bản đã được xác nhận, không bỏ qua lỗ hổng.

Ví dụ:

| Offset | Trạng thái |
| ---: | --- |
| 100 | Đã commit tác động |
| 101 | Đang chờ retry |
| 102 | Đã commit tác động |
| 103 | Đã commit tác động |

Dù 103 đã xong, checkpoint vẫn là `nextOffset = 101`, không phải 104. Khi 101 được hoàn tất và các tác động của 102–103 còn hợp lệ, checkpoint mới có thể tiến tới 104.

Điều kiện này tính theo offset **có mặt trong log đã được nguồn xác nhận** và thứ tự nguồn: nếu log cho phép offset không liên tục, ứng dụng phải dùng cơ chế xác định vị trí hợp lệ kế tiếp của nguồn, không tự giả định mọi số nguyên đều hiện diện. Một số broker quản lý offset và ack bằng API riêng; hãy tuân theo hợp đồng của broker và framework.

### Quy tắc lỗi và bản ghi bị bỏ

“Hoàn tất” không đồng nghĩa “tính vào doanh thu”. Một message có thể:

- **SUCCESS:** ghi kết quả chính hoặc cập nhật state thành công.
- **REJECTED:** bị bỏ theo quy tắc đã công bố, ví dụ trạng thái không phải PAID; quyết định đã được ghi nhận nếu hợp đồng yêu cầu.
- **FAILED_QUARANTINED:** dữ liệu sai đã được đưa vào dead-letter/quarantine một cách bền vững.
- **PENDING/RETRYING:** chưa hoàn tất; **không** được vượt checkpoint qua record ấy.
- **ABORTED/CANCELLED:** attempt dừng khi chưa hoàn tất; phải replay hoặc phục hồi từ một checkpoint nhất quán.

Với các nhóm loại trừ được lưu đầy đủ, một micro-batch có thể đối chiếu `input = success + rejected + failedQuarantined`. Nhưng một source không giới hạn vẫn cần chọn phạm vi **offset/checkpoint cụ thể**; không thể lấy tổng “đã nhận từ đầu lịch sử” lúc này trừ tổng “đã commit” lúc khác rồi kết luận mất dữ liệu.

## 4. Quy trình dừng có kiểm soát: quiesce, drain, commit, close

```mermaid
flowchart TD
    A["RUNNING: nhận và xử lý sự kiện"] --> B["Nhận yêu cầu dừng / deploy"]
    B --> C["QUIESCE: ngừng poll / ngừng nhận việc mới"]
    C --> D["DRAIN: xử lý hoặc quyết định số phận in-flight"]
    D --> E{"Mọi tác động đã bền vững theo hợp đồng?"}
    E -->|Có| F["Flush / commit sink và state cần thiết"]
    F --> G["Checkpoint / ack tiền tố an toàn"]
    G --> H["CLOSE: giải phóng resource, bàn giao partition"]
    H --> I["STOPPED, có thể resume từ checkpoint"]
    E -->|Chưa| J["Giữ checkpoint trước đó; đánh dấu incomplete"]
    J --> H
```

Trình tự cụ thể phụ thuộc cơ chế của engine. Một framework có checkpoint barrier có thể phối hợp snapshot state, source offset và sink commit khác với một vòng `poll` thủ công. Sơ đồ dùng để giải thích **ràng buộc**, không thay thế giao thức checkpoint riêng của framework.

### 4.1. Quiesce — ngừng tạo công việc mới

Khi nhận `SIGTERM`, yêu cầu shutdown từ orchestrator hoặc lệnh của vận hành:

- Đặt tín hiệu `stopping` một cách thread-safe.
- Ngừng poll/subscribe/dispatch thêm task, hoặc pause source theo API.
- Ghi lại danh sách partition và vị trí nguồn đang sở hữu.
- Không dùng thời điểm nhận tín hiệu làm offset; công việc đang in-flight có thể ở nhiều offset khác nhau.

Nếu source đã prefetch, cần giữ rõ đâu là bản đã xử lý và đâu là bản chỉ nằm trong queue. Prefetch **không cấp quyền** commit offset.

### 4.2. Drain — giải quyết in-flight

Đợi các task đang chạy hoàn tất trong một ngân sách thời gian có giới hạn; các task không hoàn tất phải được để **chưa xác nhận** để restart xử lý lại. Nếu có record lỗi, áp chính sách retry/backoff/quarantine; đừng tự động “ack để unblock” mà chưa có kết quả bền vững.

Với xử lý song song, phải xác định **contiguous ack prefix** sau khi các task kết thúc. Với actor/keyed operator, state cũng phải được flush/snapshot nhất quán.

### 4.3. Commit — chốt tác động

Trước khi tiến offset, bảo đảm tác động cần thiết đã được commit vào sink hoặc vào cơ chế trạng thái bền vững có giao thức rõ. Một lệnh ghi file vào buffer, một `Future` trả “scheduled” hay một HTTP request chưa nhận xác nhận **không phải commit**.

Nếu sink dùng transaction, hãy cam kết theo giao thức. Nếu sink dùng output file, có thể staging → validate → atomic publish/manifest. Nếu hệ thống ghi trực tiếp vào DB, dùng idempotent upsert/unique key hoặc transaction phù hợp.

### 4.4. Checkpoint — xác nhận phần công việc an toàn

Sau khi các tác động cần thiết thành công, cập nhật checkpoint cho từng partition tới **offset kế tiếp chưa được xác nhận**. Checkpoint phải được lưu bền theo yêu cầu khôi phục. Với stateful operator, snapshot state/dedup/window phải tương ứng với checkpoint nguồn; không lưu offset mới nhưng để state cũ thiếu sự kiện.

### 4.5. Close — giải phóng tài nguyên, không xóa trạng thái phục hồi

Đóng consumer/reader, connection, file handle, pool do mình sở hữu và dọn scratch tạm theo policy. **Không xóa** checkpoint, changelog, idempotency key hoặc output vừa commit chỉ vì tiến trình dừng.

Với shared executor hoặc source client do framework sở hữu, không tự shutdown thay cho owner. Với shutdown hook, cũng không nên phụ thuộc vào một lệnh cleanup cuối cùng để “tự sửa” dữ liệu đã commit sai.

## 5. So sánh các ngữ nghĩa giao nhận

Giữa thao tác ghi sink và xác nhận offset luôn có một “khoảng nguy hiểm” nếu hai hành động không được phối hợp nguyên tử.

| Chiến lược | Thứ tự phổ biến | Rủi ro khi crash | Khi nào phù hợp |
| --- | --- | --- | --- |
| **At-most-once** | Ack/commit offset trước khi xử lý/ghi bền vững | Crash sau ack có thể **mất kết quả** | Chấp nhận mất dữ liệu, dữ liệu không quan trọng hoặc có thể tái tạo theo contract |
| **At-least-once** | Xử lý và commit sink trước, sau đó ack | Crash sau commit sink nhưng trước ack gây **replay** | Thường dùng khi ưu tiên không bỏ sót, kết hợp sink idempotent |
| **Exactly-once end-to-end** | Source offset, state và tác động sink được phối hợp bằng giao thức transaction/checkpoint tương ứng | Hạn chế hiệu ứng trùng theo phạm vi được bảo đảm, cần kiểm tra tất cả thành phần | Khi framework và source/sink thật sự hỗ trợ và đã cấu hình đúng |

**Không gọi “đã ack” là exactly-once.** Một consumer có thể xử lý một message đúng một lần trong lần chạy bình thường nhưng bị replay sau crash. Một sink `INSERT` cộng thêm dòng có thể nhân doanh thu nếu nhận lại cùng event. Ngược lại, một sink dùng idempotent upsert có thể cho **kết quả quan sát không nhân đôi** trên retry, dù message đã được xử lý nhiều lần.

### Ví dụ thứ tự lỗi

```text
offset 42: đọc sự kiện thanh toán +100
  -> ghi và commit +100 vào sink
  -> crash trước khi commit nextOffset = 43
  -> restart từ checkpoint 42
  -> đọc lại offset 42
```

Nếu sink thực hiện `UPDATE total = total + 100` một lần nữa, doanh thu thành 200 — sai. Nếu sink lưu kết quả theo khóa định danh bền vững `(tenantId,eventId,version)` và duplicate được xử lý theo chính sách, replay có thể không tạo thêm đóng góp. Điều này cần cả kiểm tra payload xung đột và chính sách revision; không chỉ là một `HashSet` sống trong RAM của consumer.

## 6. Java 17: mô phỏng dừng, crash và resume theo checkpoint

Ví dụ độc lập này sử dụng **một partition** để làm rõ tiến độ tuần tự. Mỗi event mang offset 0-based, event ID, region và số tiền. Một lần chạy:

1. Đọc từ `checkpoint.nextOffset`.
2. Chỉ xử lý sự kiện tại offset đang được kỳ vọng — không bỏ qua lỗ hổng.
3. Ghi vào sink **idempotent** theo event ID; bản lặp cùng payload không thay đổi số tiền.
4. Chỉ sau khi sink xác nhận ghi mới commit `nextOffset = currentOffset + 1`.
5. Nếu nhận yêu cầu stop, dừng **trước khi bắt đầu record tiếp theo**.
6. Mô phỏng crash sau khi ghi event offset 3 nhưng trước khi checkpoint: khi resume, event 3 được đọc lại và sink vẫn không đếm gấp đôi.

**Quan trọng:** `InMemorySink` và `Checkpoint` của ví dụ đều nằm trong RAM. Chúng được **giữ nguyên qua ba lần gọi trong cùng tiến trình** để mô phỏng recovery; đây **không phải bằng chứng** chống crash hệ điều hành hoặc durability thực. Trong production, phải thay bằng sink và checkpoint lưu bền nhất quán, gắn với source partition/consumer ownership.

Lưu thành `GracefulResumeDemo.java` và chạy bằng Java 17+:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.stream.Collectors;

public class GracefulResumeDemo {
    record Event(
        long offset,
        String eventId,
        String region,
        BigDecimal amount,
        Instant eventTime
    ) {
        Event {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(amount, "amount");
            Objects.requireNonNull(eventTime, "eventTime");
            if (offset < 0 || eventId.isBlank()
                    || region.isBlank() || amount.signum() < 0) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    record StoredSale(String region, BigDecimal amount) {}

    // Mô hình sink có tác động idempotent theo eventId.
    static final class InMemorySink {
        private final Map<String, StoredSale> rows =
            new HashMap<>();

        void upsert(Event event) {
            StoredSale value = new StoredSale(
                event.region(), event.amount());

            StoredSale previous = rows.putIfAbsent(
                event.eventId(), value);

            // Cùng eventId nhưng khác dữ liệu là xung đột,
            // không thể tự bỏ qua như một duplicate.
            if (previous != null && !previous.equals(value)) {
                throw new IllegalStateException(
                    "Conflicting eventId: " + event.eventId()
                );
            }
        }

        int uniqueCount() {
            return rows.size();
        }

        Map<String, BigDecimal> totals() {
            return Map.copyOf(
                rows.values().stream()
                    .collect(Collectors.toMap(
                        StoredSale::region,
                        StoredSale::amount,
                        BigDecimal::add
                    ))
            );
        }
    }

    // Demo chỉ có một partition. nextOffset=0 lúc đầu.
    static final class Checkpoint {
        private long nextOffset;

        long nextOffset() {
            return nextOffset;
        }

        void commit(long expectedOld, long desiredNext) {
            if (nextOffset != expectedOld
                    || desiredNext != expectedOld + 1L) {
                throw new IllegalStateException(
                    "Checkpoint gap or concurrent update");
            }
            nextOffset = desiredNext;
        }
    }

    static final class StopSignal {
        private final AtomicBoolean requested =
            new AtomicBoolean();

        void requestStop() {
            requested.set(true);
        }

        boolean isStopRequested() {
            return requested.get();
        }
    }

    // stopAfter xác định mốc yêu cầu dừng để test tái lập.
    static int consume(
        List<Event> source,
        InMemorySink sink,
        Checkpoint checkpoint,
        StopSignal stop,
        int stopAfter,
        Long crashAfterSinkAtOffset
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(sink, "sink");
        Objects.requireNonNull(checkpoint, "checkpoint");
        Objects.requireNonNull(stop, "stop");

        if (stopAfter <= 0) {
            throw new IllegalArgumentException("stopAfter > 0");
        }

        long next = checkpoint.nextOffset();
        int processed = 0;

        for (Event event : source) {
            if (event.offset() < next) {
                continue; // Phần trước checkpoint đã xác nhận.
            }

            // Dừng ở ranh giới record, không bỏ công việc dở.
            if (stop.isStopRequested()) {
                break;
            }

            if (event.offset() != next) {
                throw new IllegalStateException(
                    "Missing/unexpected offset " + next);
            }

            // Ghi kết quả trước khi tiến checkpoint.
            sink.upsert(event);

            // Một lỗi có thể xảy ra SAU ghi nhưng TRƯỚC ack.
            if (crashAfterSinkAtOffset != null
                    && event.offset() ==
                        crashAfterSinkAtOffset.longValue()) {
                throw new IllegalStateException(
                    "Simulated crash after sink write");
            }

            checkpoint.commit(next, next + 1L);
            next++;
            processed++;

            if (processed >= stopAfter) {
                stop.requestStop();
            }
        }
        return processed;
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<Event> source = List.of(
            new Event(0, "e1", "HCM",
                new BigDecimal("100.00"),
                Instant.parse("2026-11-29T01:00:00Z")),
            new Event(1, "e2", "HN",
                new BigDecimal("20.00"),
                Instant.parse("2026-11-29T01:01:00Z")),
            new Event(2, "e3", "HCM",
                new BigDecimal("30.00"),
                Instant.parse("2026-11-29T01:02:00Z")),
            new Event(3, "e4", "HN",
                new BigDecimal("5.00"),
                Instant.parse("2026-11-29T01:03:00Z")),
            new Event(4, "e5", "HCM",
                new BigDecimal("40.00"),
                Instant.parse("2026-11-29T01:04:00Z"))
        );

        InMemorySink sink = new InMemorySink();
        Checkpoint checkpoint = new Checkpoint();

        // Lần 1: yêu cầu dừng sau đúng 2 record đã ack.
        StopSignal stop = new StopSignal();
        int firstProcessed = consume(
            source, sink, checkpoint, stop, 2, null);

        check(firstProcessed == 2, "Graceful stop count");
        check(stop.isStopRequested(), "Stop not requested");
        check(checkpoint.nextOffset() == 2,
            "Wrong checkpoint after graceful stop");
        check(sink.uniqueCount() == 2, "Wrong sink row count");

        // Lần 2: tiếp tục từ 2; crash sau sink của offset 3.
        boolean simulatedCrash = false;
        try {
            consume(source, sink, checkpoint,
                new StopSignal(), Integer.MAX_VALUE, 3L);
        } catch (IllegalStateException error) {
            if (!"Simulated crash after sink write".equals(
                    error.getMessage())) {
                throw error;
            }
            simulatedCrash = true;
        }

        check(simulatedCrash, "Failure injection did not run");
        check(checkpoint.nextOffset() == 3,
            "Offset 3 was not acknowledged yet");
        check(sink.uniqueCount() == 4,
            "Sink should already contain event at offset 3");

        // Lần 3: resume từ 3. e4 được giao lại và upsert
        // không nhân tổng; xử lý tiếp e5 ở offset 4.
        int resumed = consume(
            source, sink, checkpoint,
            new StopSignal(), Integer.MAX_VALUE, null);

        check(resumed == 2, "Resume processed count");
        check(checkpoint.nextOffset() == 5,
            "Final nextOffset must be 5");
        check(sink.uniqueCount() == 5,
            "No event should be lost or duplicated");

        Map<String, BigDecimal> totals = sink.totals();
        check(totals.get("HCM").compareTo(
                new BigDecimal("170.00")) == 0,
            "Wrong HCM total");
        check(totals.get("HN").compareTo(
                new BigDecimal("25.00")) == 0,
            "Wrong HN total");

        System.out.println("After graceful stop: next=2");
        System.out.println("After crash: next=3");
        System.out.println("After resume: next=" +
            checkpoint.nextOffset());
        System.out.println("HCM=" + totals.get("HCM"));
        System.out.println("HN=" + totals.get("HN"));
        System.out.println("Unique events=" + sink.uniqueCount());
    }
}
```

Kết quả dự kiến:

```text
After graceful stop: next=2
After crash: next=3
After resume: next=5
HCM=170.00
HN=25.00
Unique events=5
```

### Diễn tiến chính xác của ba lần chạy

| Bước | Hành động | Checkpoint `nextOffset` | Số event ID trong sink |
| --- | --- | ---: | ---: |
| Khởi tạo | Chưa xử lý | 0 | 0 |
| Lần 1 | Xử lý offset 0, 1 rồi dừng có kiểm soát | 2 | 2 |
| Lần 2 | Xử lý offset 2 và commit | 3 | 3 |
| Lần 2 | Ghi event ở offset 3, **crash trước checkpoint** | 3 | 4 |
| Lần 3 | Đọc lại offset 3, sink nhận duplicate cùng payload | 4 | 4 |
| Lần 3 | Xử lý offset 4 | 5 | 5 |

Ví dụ làm rõ rằng **tiến độ đã đọc/ghi sink có thể đi trước checkpoint**. Việc đọc lại offset 3 sau restart là điều bình thường của ngữ nghĩa *at-least-once*. Điều cần bảo đảm là **không tạo tác động nghiệp vụ trùng**.

### Các giới hạn của mã mô phỏng

- `source` là một `List` hữu hạn, đã sắp theo offset. Trong thực tế, offset là thuộc tính do nguồn cấp, có thể có nhiều partition hoặc API cursor riêng; không được giả định cứ cộng một là có bản ghi tiếp theo trong mọi nguồn.
- `InMemorySink` dùng `HashMap`, không an toàn cho nhiều thread nếu chia sẻ trực tiếp. Bài tập một partition chạy tuần tự nên không phát sinh tranh chấp. Trong production, dùng một sink hỗ trợ concurrency, transaction hoặc phân vùng đúng khóa.
- `Checkpoint` chỉ là biến RAM, sẽ mất khi process chết. Ví dụ cố ý **mô phỏng lỗi bằng exception mà không hủy JVM**, để chứng minh logic restart; muốn phục hồi thật phải lưu checkpoint bền vững.
- `StoredSale` không mang revision nên xung đột cùng event ID bị từ chối. Với correction hợp lệ cần version, chính sách winner và cập nhật delta/upsert đúng, không chỉ `putIfAbsent`.
- `StopSignal` minh họa cơ chế tín hiệu, còn `stopAfter` chỉ là phương pháp tạo tình huống dừng lặp lại được trong ví dụ. Dịch vụ thực sẽ nhận stop từ control plane/shutdown hook và phải drain task async.
- `sink.upsert` trong demo là một hành động cục bộ tức thời. Với sink qua mạng, phải đợi **xác nhận commit bền vững**, không chỉ `sendAsync` hay đặt vào buffer, trước khi checkpoint.

## 7. Xử lý bất đồng bộ: ack theo tiền tố liên tục

Một pipeline muốn tăng throughput có thể dispatch nhiều record trên nhiều thread. Khi đó thứ tự hoàn tất khác thứ tự đọc.

Ví dụ partition p1 có offset 10–13:

```text
Đã đọc:      10  11  12  13
Hoàn tất:    OK  ??  OK  OK
Ack an toàn: nextOffset = 11
```

Dù 12 và 13 hoàn tất, không được “nhảy” tới 14 vì offset 11 vẫn chưa bền vững.

### Duy trì bộ chỉ báo hoàn tất theo partition

Giả sử `nextUnacknowledged` là offset đầu chưa xác nhận và `completed` là tập các offset có tác động đã commit. Về mặt thuật toán:

```java
// Pseudocode Java cho một partition có offset nguyên liên tiếp.
Set<Long> completed = new HashSet<>();
long nextUnacknowledged = checkpoint.nextOffset();

void markDone(long offset) {
    completed.add(offset);
    while (completed.remove(nextUnacknowledged)) {
        nextUnacknowledged++;
    }
    // Chỉ commit checkpoint <= nextUnacknowledged
    // sau khi mọi tác động liên quan đã bền vững.
}
```

Đây là **pseudocode về tiền tố liên tục**, chưa phải class Java độc lập. Với callback đồng thời, bản thân `completed` và `nextUnacknowledged` phải được bảo vệ bằng synchronization/actor ownership hoặc cấu trúc/thuật toán thread-safe. Không chỉ đổi `HashSet` thành concurrent set rồi đọc/sửa `nextUnacknowledged` không đồng bộ.

Nếu nguồn không có offset nguyên liên tục, thay logic `++` bằng cách di chuyển qua **thứ tự vị trí hợp lệ mà source đã cấp**, hoặc dùng giao thức ack tương ứng. Không tự suy ra có message tại mọi số nguyên.

### Một checkpoint cho từng partition

```text
Checkpoint:
  partition-0 -> nextOffset 120
  partition-1 -> nextOffset 47
  partition-2 -> nextOffset 301
```

Không chọn một `maxOffset = 301` rồi áp cho mọi partition. Partition 1 còn cần đọc từ 47; nếu bị seek tới 301, dữ liệu ở khoảng giữa có thể mất.

Trong distributed consumer group, owner của partition có thể thay đổi khi rebalance. Khi bàn giao, cần phối hợp offset/state đã xác nhận theo **partition và generation/epoch** để worker cũ không commit một checkpoint cũ lên tiến độ của worker mới.

## 8. Đối chiếu trạng thái khi dừng giữa chừng

Một shutdown report nên trả lời: có bao nhiêu message đã đọc, bao nhiêu đã phân loại, bao nhiêu task còn in-flight, bao nhiêu kết quả đã được sink xác nhận và checkpoint cuối cùng ở đâu?

| Chỉ số | Điều đo | Không được nhầm với |
| --- | --- | --- |
| `fetchedCount` | Số message trả về từ source trong attempt | Số message đã xử lý |
| `dispatchedCount` | Số message đưa vào task queue | Số đã ghi thành công |
| `processedCount` | Số record có quyết định của logic xử lý | Số đã commit ở sink |
| `sinkCommittedCount` | Số tác động được sink xác nhận theo định nghĩa | Số event ID duy nhất toàn lịch sử |
| `acknowledgedCount` | Số vị trí nguồn đã commit trong phạm vi xác định | Tổng số lần gọi ack |
| `inFlightCount` | Công việc chưa có trạng thái terminal/durable | Tự động là FAILED |
| `rejectedCount` | Bản ghi chủ động loại đúng policy | Record lỗi cần retry |
| `quarantinedCount` | Record lỗi đã ghi bền vững vào side output | Record chỉ log exception rồi mất |
| `replayedCount` | Sự kiện giao lại sau restart/rebalance | Bản ghi nghiệp vụ mới |
| `checkpointNextOffset` | Vị trí tiếp tục trên từng partition | Vị trí đọc cao nhất |

Nếu cùng một message được nhận lại ba lần, `fetchedCount` của các attempt có thể tăng thêm ba, nhưng **logical committed unique events** chỉ được tăng theo nghiệp vụ. Vì vậy metric cần scope như `runId`, `partition`, `attemptId`, `checkpointEpoch` và rule version; không dùng `eventId` làm nhãn metric không giới hạn vì cardinality tăng lớn.

### Bất biến khi một partition xử lý tuần tự

Với tập offset nguồn đang xét, cần kiểm tra:

- Không có offset được xác nhận trước khi quyết định tương ứng bền vững.
- `checkpointNextOffset` không vượt qua khoảng trống in-flight chưa xử lý.
- Mỗi event đã commit có thể truy ra `eventId`/source position và version đầu ra.
- Replay cùng source và chính sách cho kết quả nghiệp vụ tương đương, kể cả nếu số lượt xử lý thực tế lớn hơn.

Trong ví dụ Java 17, sau lần 2 checkpoint là 3 nhưng sink đã chứa bốn event: **đó không phải thất thoát**; nó minh họa một output đi trước ack. Sau lần 3, sink vẫn chỉ có năm event duy nhất.

## 9. Lỗi từng bản ghi: retry hay dead-letter trước khi ack?

Một message không parse được có thể khiến partition dừng mãi nếu consumer luôn đọc lại nó. Nhưng tự động ack message lỗi cũng có thể gây **mất bằng chứng**.

### 9.1. Lỗi tạm thời

Ví dụ database timeout, network chưa sẵn sàng, API tham chiếu trả lỗi. Quy trình phổ biến:

1. Không xác nhận qua offset đang lỗi.
2. Retry có giới hạn và backoff, tránh vòng lặp nóng làm nghẽn broker.
3. Giữ thứ tự per-key/partition khi thứ tự là hợp đồng.
4. Nếu vượt ngưỡng, áp chính sách dừng partition, retry queue hoặc cách ly riêng có lưu bền vững.

Nếu message ở offset 101 lỗi tạm thời, việc xử lý xong offset 102 trên thread khác **không** cho phép ack qua 101.

### 9.2. Lỗi dữ liệu không thể tự chữa

Ví dụ JSON sai schema, amount không parse được, thiếu khóa định danh. Nếu chính sách cho phép **quarantine**:

1. Lưu bản gốc hoặc con trỏ an toàn tới nguồn, vị trí, reason code, schema/rule version và thời điểm.
2. Đợi xác nhận side output được ghi bền vững theo giao thức.
3. Chỉ sau đó mới coi record có một quyết định terminal đủ điều kiện cho checkpoint.
4. Có công cụ tái xử lý từ quarantine khi dữ liệu được sửa, không tự cộng chồng vào kết quả cũ.

Một log `logger.error(...)` không tự tương đương một dead-letter queue durable. Nếu nguồn không thể replay, checkpoint qua message lỗi trước khi lưu bằng chứng có thể khiến không còn cách khôi phục.

### 9.3. Sai khác với bản ghi bị filter

Nếu `status != PAID` và hợp đồng nghiệp vụ chủ động bỏ bản ấy, có thể coi nó là `REJECTED` rồi tiến checkpoint — với điều kiện các metric/decision mà hệ thống hứa sẽ giữ đã được ghi nhận theo chính sách.

**Không gọi mọi skip là thành công nghiệp vụ.** Dấu vết phải cho biết event nào đã được xử lý thành công, bị loại đúng chính sách, thất bại cần điều tra hay chưa xử lý.

## 10. Graceful shutdown khi có in-flight task và timeout

Trên một dịch vụ thực, stop không phải lúc nào cũng hoàn thành tức thì. Có thể có task đang chờ DB, đang batch write, hoặc checkpoint lớn chưa kết thúc.

Một mô hình điều khiển:

```text
RUNNING
  -> STOP_REQUESTED
  -> PAUSE_FETCH / QUIESCE
  -> DRAIN_IN_FLIGHT (có deadline)
  -> COMMIT_DURABLE_EFFECTS
  -> COMMIT_SAFE_CHECKPOINT
  -> CLOSE_OWNED_RESOURCES
  -> STOPPED
```

Nếu deadline hết mà một task vẫn chưa dừng, an toàn hơn là **không xác nhận offset của task ấy**, giữ checkpoint trước đó và cho attempt sau replay. Với ghi ngoài hệ thống, task cũ vẫn có thể còn tiếp tục trong nền, vì vậy cần **fencing/cancel hợp tác** hoặc cơ chế idempotent/transaction chống việc old attempt ghi muộn.

### Interruption trong Java

`Thread.interrupt()` là tín hiệu hợp tác; không bảo đảm tự hủy mọi I/O đang thực hiện. Nếu một API blocking ném `InterruptedException`, tầng điều phối thường cần khôi phục interrupt flag khi thích hợp và không tiếp tục nhận việc mới:

```java
try {
    inFlightFuture.get();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    // Báo yêu cầu hủy; cleanup/rollback theo owner.
    throw interrupted;
}
```

Đây là snippet theo ngữ cảnh, không phải chương trình riêng. Nếu task chạy trên executor, việc gọi `shutdownNow()` chỉ **yêu cầu** interrupt các task; không chứng minh task đã dừng hay sink write đã rollback. Đừng xóa scratch hoặc đóng resource dùng chung khi task vẫn có quyền truy cập.

Với Java 17, `ExecutorService` được quản lý bằng `shutdown`, `awaitTermination`, `shutdownNow` và các `Future` tương ứng. Nếu pool thuộc service dùng chung, một request không được tự tắt toàn pool khi stop một stream.

### Stop hook không thay thế giao thức commit

Một JVM shutdown hook có thể giúp đặt tín hiệu stop, nhưng không có bảo đảm chạy đầy đủ khi process bị kill cưỡng bức hoặc máy mất điện. Những mốc quan trọng phải được checkpoint thường xuyên **trong vận hành bình thường**; không chỉ làm ở giây cuối trước khi thoát.

## 11. Khôi phục có trạng thái: offset, accumulator và dedup phải nhất quán

Với `map`/`filter` stateless, replay message thường chỉ cần bảo đảm side effect idempotent. Nhưng với pipeline chứa:

- `seenEventIds` để khử trùng lặp;
- tổng theo `(region, windowStart)`;
- trạng thái phiên/session;
- bảng tham chiếu đã version hóa;
- watermark và trigger progress;

thì checkpoint không thể chỉ lưu offset và bỏ qua state.

Giả sử đã xử lý event 42 và tăng state doanh thu `HCM = 100`, sau đó checkpoint offset được lưu là 43 nhưng snapshot state còn `HCM = 0`. Restart từ 43 sẽ **không đọc lại** event 42, khiến tổng state bị thiếu 100.

Ngược lại, nếu snapshot state đã chứa 100 nhưng nguồn restart lại từ 42 mà không có cơ chế dedup/transaction, event 42 có thể bị cộng thêm lần nữa. Do đó cần checkpoint **nhất quán giữa source offset, keyed state và sink**.

### Checkpoint barrier và snapshot

Một số streaming engine triển khai barrier/snapshot để ghi lại vị trí nguồn và state ở một mốc nhất quán. Tại recovery, chúng khôi phục các phần tương ứng rồi replay những message sau checkpoint. Với sink transactional, kết quả chỉ được công bố theo checkpoint hoàn tất; với sink idempotent, event lặp được upsert/dedup theo khóa.

Chi tiết phụ thuộc engine và connector. **Không suy ra exactly-once end-to-end chỉ vì bật checkpoint**: sink, source, external API và dữ liệu tham chiếu đều phải đáp ứng ngữ nghĩa tương ứng.

### Cửa sổ thời gian và late event sau restart

Một event có `eventTime=01:03` nhưng được giao lại lúc 01:15 vẫn thuộc cửa sổ `[01:00,01:05)` nếu quy tắc dựa trên event time. Không nhóm theo thời điểm consumer restart, không tự chuyển sang cửa sổ mới.

Watermark và chính sách allowed lateness quyết định có chấp nhận/sửa cửa sổ cũ hay cách ly event muộn. Sau recovery, state/window expiry phải nhất quán với checkpoint; nếu TTL xóa dedup key quá sớm, duplicate được replay có thể tăng doanh thu.

### Điều chỉnh revision sau khi khôi phục

Sự kiện mới sửa giao dịch cũ từ HCM 100 thành HN 120 đòi hỏi:

```text
Đóng góp cũ: HCM / window cũ  -> trừ 100
Đóng góp mới: HN  / window mới -> cộng 120
```

Không chỉ dùng `eventId` như “đã thấy rồi nên bỏ” nếu nguồn cho phép revision hợp lệ. Cần lưu bản đóng góp cũ, revision/sequence và chính sách winner, rồi commit hiệu chỉnh cùng checkpoint theo hợp đồng.

## 12. Rebalance và bàn giao partition giữa các worker

Trong một consumer group, partition có thể chuyển từ worker A sang B khi A dừng, mất heartbeat hoặc hệ thống tăng/giảm số worker.

Quy trình mong muốn:

1. Worker A nhận tín hiệu dừng/bàn giao partition.
2. A ngừng cấp việc mới cho partition, giải quyết phần in-flight trong giới hạn cho phép.
3. A cố gắng commit tiến độ và state an toàn **nếu còn quyền sở hữu hợp lệ**.
4. Coordinator xác nhận A không còn quyền xử lý/commit partition.
5. Worker B nhận partition, lấy checkpoint/state được chọn, rồi tiếp tục từ vị trí đã xác nhận.
6. Nếu A vẫn hoàn thành tác động cũ muộn, sink/idempotency/fencing phải ngăn nó ghi đè hoặc cộng trùng một cách không hợp lệ.

Một số hệ thống dùng **generation/epoch** hoặc **fencing token** để phân biệt owner hiện tại với attempt cũ. Điều đó đặc biệt quan trọng nếu A bị timeout chứ không thực sự dừng: cả A và B có thể cùng cố ghi.

### Offset không tự động là “quyền sở hữu”

Một worker biết `checkpoint.nextOffset = 200` không có nghĩa nó được commit 201 sau khi đã mất partition. Phải phối hợp với quyền sở hữu/generation của consumer group và giao thức nguồn.

Trong xử lý phân tán, giữ đúng checkpoint per partition là cần thiết nhưng chưa đủ. Cần kết hợp:

- Định danh partition/tenant, tránh nhầm namespace.
- Checkpoint/version nhất quán với keyed state.
- Lựa chọn attempt có quyền commit.
- Idempotent hoặc transactional sink.
- Truy vết source offset và event ID để đối soát.
- Quy tắc xác nhận output durable trước khi tiến checkpoint.

## 13. Batch so với streaming: cùng nguyên tắc, khác điểm tiếp tục

Trong batch hữu hạn, vị trí tiếp tục có thể là:

- File/manifest đã hoàn tất.
- Chunk/partition index được commit.
- Offset bản ghi hoặc byte position có thể seek một cách chính xác.
- Transaction ID/batch ID và output staging manifest.

Trong streaming không giới hạn, vị trí tiếp tục thường là checkpoint per partition, offset/cursor của nguồn hoặc savepoint của engine.

| Khía cạnh | Batch hữu hạn | Streaming liên tục |
| --- | --- | --- |
| Phạm vi đầu vào | File snapshot, manifest, tập offset hữu hạn | Nguồn thay đổi liên tục |
| Điểm dừng tự nhiên | Cuối batch/chunk | Cần tín hiệu stop, savepoint/checkpoint |
| Tác động tạm | Spill file, staging report | Buffer, keyed/window state, checkpoint |
| Vị trí tiếp tục | File/chunk/cursor đã commit | Offset/checkpoint per partition |
| Lỗi cuối job | Retry chunk hoặc toàn batch | Replay từ checkpoint |
| Commit output | Staging → validate → publish | Sink upsert/transaction/checkpoint-aware |
| Chênh lệch số lượng | Input manifest vs accepted/rejected/failed | Đối chiếu theo offset range hoặc checkpoint epoch |
| Rủi ro khi dừng | File output nửa chừng, dữ liệu tạm bỏ lại | In-flight mất ack, duplicate và state chưa nhất quán |

**Không lưu vị trí tiếp tục bằng “số dòng đã đọc” nếu parser không giữ quan hệ một-một với dữ liệu nguồn.** Ví dụ CSV có trường chứa newline, file bị nén hoặc API phân trang dùng opaque cursor có thể khiến số dòng không đủ để seek chính xác. Nếu không có cursor ổn định, checkpoint theo **chunk/file có checksum/manifest** đôi khi đáng tin hơn một offset tự dựng.

## 14. Backpressure, lưu lượng và giới hạn shutdown

Khi tốc độ vào cao hơn tốc độ xử lý, consumer có thể có nhiều bản đã fetch nhưng chưa hoàn tất. Một lúc dừng, số lượng in-flight/queued có thể lớn. Nếu cố drain vô hạn, deploy/scale-down sẽ kéo dài; nếu kill ngay, nhiều bản phải replay.

Cần có chính sách giới hạn:

| Thông số | Ý nghĩa |
| --- | --- |
| `maxInFlight` | Số message cho phép đồng thời chưa có tác động bền vững |
| `pollBatchSize` | Số message một lần lấy từ nguồn |
| `drainDeadline` | Thời gian dành cho tác vụ đang chạy sau stop |
| `checkpointInterval` | Khoảng giữa những lần checkpoint bình thường |
| `retryBudget` | Giới hạn retry/backoff trước khi quarantine hoặc dừng |
| `maxUncommittedDistance` | Khoảng cách giữa read cursor và checkpoint đã xác nhận |
| `allowedLateness` | Khoảng sự kiện muộn còn được xử lý cho window |
| `stateRetention` | TTL theo yêu cầu replay, dedup, correction và windows |
| `rebalanceTimeout` | Khoảng bàn giao partition phù hợp giao thức nhóm consumer |

Không chọn con số cứng mà không có căn cứ. Với một workload, drain 30 giây có thể đủ; workload khác có transaction hoặc checkpoint dài hơn. Quan trọng là **khi không đủ thời gian vẫn giữ checkpoint an toàn**, không xác nhận các record dở dang chỉ để tắt nhanh.

### Hạn chế nạp sẵn

Nếu `readCursor - committedCursor` tăng nhanh, đây là tín hiệu backlog chưa hoàn tất. Có thể tạm pause source, giới hạn in-flight, điều chỉnh số worker, xử lý hot key hoặc giảm downstream latency. Nhưng việc tăng tốc không được thay đổi thứ tự ack an toàn hoặc nhân đầu ra.

### Không giải phóng state quá sớm

Nếu vừa dừng consumer vừa xóa toàn bộ `seenEventIds` và window state, một retry sau restart có thể đếm duplicate dù offset hợp lệ. Trạng thái cần sống qua restart phải được checkpoint hoặc duy trì ở sink/store đúng retention; dọn dữ liệu tạm là thao tác khác.

## 15. Metric và dấu vết giúp kiểm chứng resume

Một báo cáo vận hành tối thiểu nên bao gồm:

| Metric / trường | Mục đích |
| --- | --- |
| `source_partition` và `owner_epoch` | Xác định partition/attempt có quyền xử lý |
| `fetched_position` | Biết nguồn đã trả tới đâu |
| `checkpoint_next_offset` | Vị trí sẽ đọc lại khi restart |
| `last_checkpoint_time` / `duration` | Phát hiện checkpoint chậm hoặc thất bại |
| `in_flight_count`, `queued_count` | Dự báo thời gian drain và lượng replay có thể có |
| `sink_committed_events` | Số tác động nguồn đã cam kết theo đơn vị thích hợp |
| `replay_count`, `dedup_hit_count` | Theo dõi tác động của restart/rebalance |
| `gap_blocked_offset` | Offset đầu tiên cản checkpoint tiến tới |
| `quarantine_committed_count` | Số bản lỗi đã được lưu bền trước ack |
| `state_bytes`, `active_windows` | Chi phí stateful recovery và TTL |
| `event_time_lag`, `processing_lag` | Phân biệt sự kiện đến muộn với backlog xử lý |
| `stop_requested_at`, `drain_duration` | Giám sát việc dừng có kiểm soát |
| `shutdown_timeout_count` | Số lần không drain xong theo deadline |
| `commit_unknown_count` | Lỗi không rõ sink commit thành công hay chưa |

**Đừng dùng giá trị tuyệt đối của offset như số event duy nhất đã hoàn tất.** Offset có thể có khoảng trống, phân vùng độc lập, retention khác nhau hoặc được reset theo nguồn. Nếu cần lượng bản ghi, phải đếm theo phạm vi nguồn/record xác nhận, không lấy một phép trừ offset mà không hiểu semantics.

### Mẫu nhật ký có cấu trúc

```text
run=stream-20261129-A partition=p0 ownerEpoch=17
action=STOP_REQUESTED readCursor=105 checkpointNext=101
inFlightOffsets=[101,102,103,104]

run=stream-20261129-A partition=p0 ownerEpoch=17
action=DRAIN_RESULT durablePrefixNext=103
uncommittedOffsets=[103,104]

run=stream-20261129-A partition=p0 ownerEpoch=17
action=STOPPED checkpointNext=103 status=PARTIAL_DRAIN
```

Các giá trị minh họa; nếu không thể commit sau drain, checkpoint có thể giữ ở 101. Điều quan trọng là log **phân biệt trạng thái** và không gọi `PARTIAL_DRAIN` là “đã xử lý hết”.

Khi log chứa event ID, nguồn lỗi hoặc thông tin nhạy cảm, cần tuân thủ chính sách bảo vệ và thời hạn lưu; không đưa payload thanh toán thô vào metric label/cardinality cao.

## 16. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Commit `lastFetchedOffset + 1` | Bỏ qua message còn trong queue | Commit tiền tố đã xử lý/ghi bền |
| Ack trước khi ghi sink | Crash gây mất kết quả | Chọn ngữ nghĩa rõ; thường commit kết quả trước rồi ack |
| Ghi sink nhưng không idempotent | Replay có thể tăng doanh thu | Key/transaction/upsert hoặc correction có version |
| Lấy offset lớn nhất của mọi partition | Bỏ qua dữ liệu ở partition có tiến độ thấp | Checkpoint riêng từng partition |
| Commit `maxCompletedOffset` khi xử lý song song | Bỏ qua lỗ hổng offset chưa hoàn tất | Dùng contiguous completion prefix |
| Chỉ lưu offset mà không snapshot state | Sau restart mất tổng/dedup state | Checkpoint source position và state nhất quán |
| Hủy task bằng interrupt rồi cho là đã rollback | Task cũ có thể còn ghi | Dừng hợp tác, fencing, idempotent/transactional sink |
| Gặp poison event thì ack và log | Mất khả năng tái xử lý có kiểm chứng | Durable quarantine/DLQ trước ack |
| Retry không backoff, không giới hạn | Hot loop, nghẽn partition | Retry budget, backoff, cảnh báo |
| Xóa state dedup khi stop | Replay sau restart đếm duplicate | Retention và checkpoint phù hợp |
| Dùng processing time thay event time khi replay | Sự kiện rơi vào sai window | Giữ `Instant` và window theo event time |
| Báo “exactly-once” vì không thấy duplicate trong test | Hứa sai khi crash giữa commit–ack | Kiểm thử failure windows và toàn source–state–sink |
| Coi commit response timeout là chắc chắn thất bại | Retry có thể tạo tác động trùng | Trạng thái commit unknown, truy vấn/idempotency key |
| Quên quyền sở hữu partition khi rebalance | Worker cũ commit sau worker mới | Generation/epoch và fencing |
| Xóa checkpoint cùng scratch | Không thể tiếp tục an toàn | Phân biệt dữ liệu tạm với trạng thái phục hồi |
| Chỉ kiểm tra happy path | Lỗi chỉ xuất hiện khi deploy/restart | Fault injection giữa mọi bước |

## 17. Kiểm thử stop–resume và bất biến end-to-end

Các test nên cố tình tạo lỗi ở **mọi khoảng giữa những hành động quan trọng**, không chỉ lúc toàn pipeline kết thúc.

| Ca kiểm thử | Thao tác | Kết quả kỳ vọng |
| --- | --- | --- |
| Dừng lúc không có việc | Gửi stop khi in-flight rỗng | Checkpoint không đổi, đóng resource đúng |
| Dừng sau một event | Sink commit rồi checkpoint thành công | Resume từ offset kế tiếp |
| Dừng khi batch đã fetch xa | Fetch tới 100 nhưng mới commit tới 70 | Restart từ checkpoint 70, không từ cursor 100 |
| Crash trước sink | Đọc event nhưng chưa ghi | Offset không tiến, event được đọc lại |
| Crash sau sink trước ack | Sink đã ghi, checkpoint chưa tiến | Replay và idempotent sink không nhân tổng |
| Crash sau checkpoint | Cả sink/state đã commit tương ứng | Resume ở offset kế tiếp, không mất dữ liệu |
| Out-of-order completion | 10,12,13 xong; 11 pending | Không commit vượt 11 |
| Một partition chậm | p0 đã đến 100, p1 mới 20 | Checkpoint độc lập cho p0/p1 |
| Poison event | Sai schema không thể sửa tại chỗ | Durable quarantine rồi mới ack theo policy |
| Transient sink outage | Ghi DB lỗi tạm | Retry/backoff, không ack trước commit |
| Sink commit response timeout | Không biết ghi đã xảy ra chưa | Tra idempotency/commit marker, không cộng mù |
| Graceful stop timeout | Task chưa dừng khi deadline hết | Giữ offset chưa ack, không xóa resource task còn dùng |
| Rebalance song song | A chưa dừng khi B nhận partition | Owner fencing; không ghi sai/commit chồng |
| Replay sau TTL | Dedup state đã xóa | Hành vi đúng giới hạn retention công bố |
| Late event | Event thuộc window cũ đến sau trigger | Đúng policy watermark/allowed lateness |
| Correction thay region | Bản mới đổi HCM sang HN | Trừ nhóm cũ, cộng nhóm mới, output version đúng |
| Recovery checkpoint/state | Restore cùng offset và keyed state | Không mất/nhân đóng góp |
| Đổi rule/reference version | Restart với cấu hình mới | Pin version hoặc ghi nhận backfill có chủ ý |
| Nhiều attempt | Attempt A crash, B commit | Final metrics không cộng hai attempt chồng |
| Source retention hết | Checkpoint trỏ vị trí không còn | Không silently seek latest; có quy trình restore/backfill hoặc báo BLOCKER |

### Bất biến kiểm chứng

**Bất biến 1 — Ack không vượt kết quả bền vững:**

Với checkpoint theo tiền tố của một partition, tất cả vị trí trước `checkpointNext` trong phạm vi cần xử lý đều đã có quyết định cuối và những tác động được yêu cầu đã commit theo chính sách.

**Bất biến 2 — Bảo toàn đầu ra nghiệp vụ:**

Nếu mỗi logical payment chỉ đóng góp một amount sau dedup/revision, tổng tiền trong sink phải bằng tổng đóng góp cuối cùng, không phụ thuộc số lần retry hay số attempt.

**Bất biến 3 — Phục hồi tại checkpoint:**

Khi khôi phục từ `checkpointNext`, phần tử chưa được xác nhận phải được đọc lại hoặc phục hồi bằng một cơ chế tương đương được chứng minh đúng. Không tự coi “đã fetch” là “đã hoàn tất”.

**Bất biến 4 — Phân vùng độc lập:**

Mỗi partition có checkpoint và owner rõ. Không được commit vị trí của partition B bằng progress quan sát từ partition A.

**Bất biến 5 — Trạng thái nhất quán:**

Nếu keyed/window state đã phản ánh event trước checkpoint, source offset và sink phải tương ứng. Nếu replay, phải có chống trùng/correction theo đúng ngữ nghĩa.

**Bất biến 6 — Ngữ nghĩa lỗi rõ ràng:**

Một bản ghi bị loại/quarantine chỉ đủ điều kiện ack nếu quyết định cuối mà hệ thống hứa bảo toàn đã được ghi bền vững; pending retry không được bị coi là success.

### Fault injection theo thứ tự

Một cách thiết kế test là chèn lỗi ngay sau từng thao tác:

```text
poll -> decode -> validate -> transform -> sink write
     -> sink commit -> state snapshot -> checkpoint commit
     -> release ownership
```

Ở mỗi điểm, khởi tạo lại cùng input/checkpoint/sink theo mô hình lưu bền. So sánh tập `(eventId, revision, committedContribution)` và tổng theo key. **Đừng chỉ so số message đã đọc**, vì replay theo at-least-once có thể khiến số lượt đọc cao hơn nhưng kết quả cuối vẫn đúng.

## 18. Bài tập vận dụng

Một hệ thống DATA_PROCESSING có ba partition sự kiện đơn hàng. Mỗi event có `tenantId`, `eventId`, `revision`, `region`, `status`, `amount`, `eventTime`, `partitionId` và `offset`. Pipeline:

```text
poll source
  -> parse / normalize
  -> resolve duplicate + revision
  -> join reference version theo event time
  -> filter status PAID
  -> groupBy(region, tumbling 5-minute window)
  -> update state
  -> sink upsert / correction
  -> checkpoint source position + state
```

Các điều kiện:

- Partition p0 đã fetch tới offset 149 nhưng chỉ các offset 100–119 có tác động durable; 120 đang retry, 121–130 đã có tác động sink.
- Partition p1 đã commit `nextOffset=57` và không có in-flight.
- Partition p2 đang rebalance, worker cũ A có một HTTP write chưa có xác nhận; worker mới B chuẩn bị nhận partition.
- Một sự kiện có cùng `eventId` được replay sau restart; một sự kiện khác mang revision mới sửa khu vực và số tiền.
- Consumer cần hỗ trợ cả dừng để deploy lẫn dừng do mất kết nối sink.

Yêu cầu:

1. Định nghĩa rõ `readCursor`, `processed`, `sinkCommitted`, `checkpointNext` và `inFlight`. Với p0, checkpoint cao nhất có thể xác nhận là bao nhiêu nếu offset 120 vẫn chưa hoàn tất?
2. Vẽ state machine `RUNNING → STOP_REQUESTED → QUIESCING → DRAINING → CHECKPOINTING → STOPPED`, thêm nhánh `STOPPED_INCOMPLETE` khi quá deadline.
3. Thiết kế cấu trúc checkpoint theo `(tenantId, partitionId, ownerEpoch)` và lưu vị trí kế tiếp, rule/reference version cùng state liên quan.
4. Thiết kế hàng đợi task bất đồng bộ và thuật toán **contiguous ack prefix** không commit qua offset đang retry. Giải thích vì sao `max(completedOffset)` sai.
5. Chọn chính sách cho `BAD_AMOUNT`, `UNKNOWN_REGION`, sink timeout và DLQ unavailable. Trường hợp nào được ack, trường hợp nào phải giữ offset?
6. Giả lập crash sau khi sink commit nhưng trước ack. Đề xuất khóa idempotency bền vững và cách kiểm tra duplicate cùng ID nhưng payload khác.
7. Mô tả cách A nhường p2 cho B, sử dụng owner epoch/fencing để ngăn callback đến muộn của A tạo đầu ra sai.
8. Thiết kế checkpoint state cho `seenEventIds` và tổng theo `(region, windowStart)`, có watermark, TTL, allowed lateness và correction.
9. Nêu chính sách khi source checkpoint chỉ tới offset đã bị retention xóa. Khi nào cần báo lỗi, restore từ snapshot khác hoặc backfill thay vì âm thầm bắt đầu từ “latest”?
10. Đề xuất ít nhất tám metric, bao gồm gap offset, checkpoint lag, drain duration, replay count, dedup hit, commit-unknown, late event và active state bytes.
11. Viết ít nhất mười test/fault injection, gồm crash trước/sau sink, dừng khi in-flight rỗng, dừng timeout, out-of-order completion, rebalance, poison event, recovery state và correction.
12. Đề xuất cách đối chiếu số logical event/đóng góp cuối trong sink sau hai lần deploy/restart khác nhau mà không cộng trùng attempt counters.

**Tiêu chí hoàn thành:** một reviewer có thể chỉ ra **vị trí tiếp tục an toàn cho từng partition**, lý do offset ấy đã được phép xác nhận, tác động nào còn có thể bị replay, state/sink nào cần khôi phục và cách chứng minh không mất hoặc nhân dữ liệu nghiệp vụ.

## Ghi nhớ

**Dừng có kiểm soát là một giao thức giữ nhất quán, không phải chỉ gọi `stop()`.** Phải ngừng nhận công việc mới, giải quyết in-flight theo deadline, chốt kết quả và trạng thái bền vững rồi xác nhận **tiền tố offset an toàn**; khi restart chỉ tiếp tục theo checkpoint đã commit và chính sách replay, không theo vị trí poll xa nhất.

Trong DATA_PROCESSING, offset thuộc từng partition và không thay cho event ID; state theo khóa/cửa sổ, dedup, watermark, TTL và sink phải khớp tiến độ nguồn. Ghi sink trước ack giúp tránh bỏ sót theo hướng at-least-once nhưng đòi hỏi idempotency/transaction để xử lý phát lại. **Một pipeline đáng tin có thể giải thích chính xác bản ghi nào đã bền vững, bản ghi nào phải chạy lại, ai còn quyền commit và kết quả nào được công bố sau mọi lần dừng, lỗi hoặc rebalance.**

