# Quản lý vòng đời và thời hạn của trạng thái

Một bước `map` thuần có thể biến đổi từng bản ghi mà không nhớ những gì đã xử lý. Nhưng khi cần **đếm sự kiện theo khách hàng**, **khử gửi lại**, **ghép hai luồng**, **tính tổng theo cửa sổ** hay **phát hiện bất thường liên tiếp**, pipeline phải giữ thông tin từ các bản ghi trước: đó là **trạng thái xử lý** (*processing state*). Trạng thái giúp xử lý đúng, nhưng nếu giữ vô hạn sẽ tiêu tốn bộ nhớ, đĩa, thời gian checkpoint và chi phí vận hành. Nếu xóa quá sớm, một sự kiện đến muộn hoặc bản gửi lại có thể làm thiếu số liệu, cộng trùng hoặc ghép sai.

Trong chương **Trạng thái xử lý** của module **DATA_PROCESSING**, bài này làm rõ **vòng đời** của trạng thái từ lúc được tạo, cập nhật, lưu bền, khôi phục cho đến lúc hết hạn/xóa; cách xác định **thời hạn lưu (retention/TTL)**; và mối quan hệ với Java Collections, Stream API, batch, streaming, xử lý phân tán, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

> Nguyên tắc nền tảng: **trạng thái được xóa khi hợp đồng xử lý cho phép, không đơn thuần vì muốn giải phóng bộ nhớ**. Việc một giá trị biến mất khỏi state có thể làm thay đổi kết quả nghiệp vụ của những bản ghi đến sau.

## 1. Trạng thái xử lý là gì và nằm ở đâu?

**Trạng thái** là thông tin công đoạn phải giữ giữa các lần xử lý để quyết định kết quả tiếp theo. Ví dụ:

| Bài toán | State cần giữ | Khóa thường gặp | Tại sao không chỉ dùng `map`? |
|---|---|---|---|
| Đếm hoạt động theo phiên | Số sự kiện, tổng bytes, thời điểm cập nhật | `(tenantId, sessionId)` | Kết quả phụ thuộc lịch sử phiên |
| Khử giao lại | Các `eventId` đã thấy, checksum hoặc kết quả xử lý | `(sourceId, eventId)` | Cần biết sự kiện đã được áp dụng chưa |
| Tổng theo cửa sổ | Tổng tiền, số dòng của mỗi cửa sổ | `(customerId, windowStart, windowEnd)` | Nhiều bản ghi đóng góp vào một tổng |
| Join hai luồng | Các bản ghi đang chờ match ở hai phía | `joinKey` và thông tin thời gian | Match có thể đến sau |
| Tính trung bình trượt | Tổng và số lượng, hoặc buffer phần tử còn hiệu lực | `(sensorId, window)` | Phải loại đóng góp cũ khi cửa sổ trượt |
| Đọc bảng tham chiếu | Bản ghi tra cứu, phiên bản và hiệu lực | `productId`/`customerId` | Phải chọn đúng snapshot/phiên bản |

Các phạm vi trạng thái cần phân biệt:

- **State cục bộ của một hàm gọi:** biến `long sum`, `HashMap` tạm trong một batch; mất khi hàm kết thúc.
- **State của operator/task:** lưu giữa nhiều bản ghi trong cùng tiến trình; có thể mất khi tiến trình dừng nếu không được checkpoint.
- **Keyed state:** mỗi khóa có phần state riêng, thuận lợi để phân vùng cho nhiều worker nhưng cần phân phối và khôi phục theo khóa.
- **Window state:** state của một cửa sổ thời gian và khóa, có quy tắc nhận dữ liệu muộn và đóng cửa sổ.
- **State nghiệp vụ bền vững:** ví dụ số dư tài khoản hoặc lịch sử giao dịch; **không được coi** là cache có thể xóa bằng một TTL ngắn chỉ vì ít truy cập.

`java.util.stream.Stream` xử lý tập dữ liệu hữu hạn rất tiện nhưng **không tự cung cấp** checkpoint, timers, watermark, kho state phân tán hay backpressure cho luồng vô hạn. Khi cần các khả năng đó, pipeline phải có runtime/lớp state tương ứng; Java Collections chỉ là công cụ cài đặt một phần logic.

## 2. Vòng đời trạng thái: tạo, cập nhật, hết hạn, xóa và khôi phục

Một vòng đời tham khảo:

```text
           sự kiện hợp lệ
ABSENT ------------------------> ACTIVE
                                   |
                              thêm/cập nhật
                                   |
                                   v
                                ACTIVE
                                   |
                        không có hoạt động/đến hạn
                                   v
                                EXPIRED
                                   |
                        cleanup/timer/compaction
                                   v
                                EVICTED

ACTIVE -- checkpoint/snapshot --> DURABLE STATE IMAGE
                                      |
                              crash / reschedule
                                      v
                             RESTORED -> ACTIVE

ACTIVE -- business close/finalize --> FINALIZED -> RETAIN/ARCHIVE/DELETE
```

Các trạng thái trong sơ đồ là **khái niệm**, không phải mọi framework dùng đúng tên:

1. **ABSENT:** chưa có key; cần quy tắc khởi tạo nếu bản ghi đến.
2. **ACTIVE:** state đang tồn tại và có thể nhận thêm bản ghi hợp lệ.
3. **EXPIRED:** đã vượt chính sách thời hạn; logic đọc hoặc ghi **không được giả định** giá trị còn hiệu lực.
4. **EVICTED:** state đã bị loại khỏi bộ nhớ/kho; thời điểm evict vật lý có thể muộn hơn thời điểm hết hạn logic.
5. **FINALIZED:** nghiệp vụ đã chốt kết quả của một phiên/cửa sổ. Việc chốt và việc xóa là **hai quyết định khác nhau**.
6. **CHECKPOINTED/RESTORED:** bản chụp để khôi phục là một chiều riêng của vòng đời. Có snapshot **không có nghĩa** kết quả đã được công bố hoặc side effect đã được commit chính xác một lần.

**Hết hạn logic khác xóa vật lý.** Một hệ có thể xem một key là hết hạn ngay từ deadline nhưng chỉ quét và xóa bytes vào lần cleanup sau. Hệ khác có thể xóa khi truy cập lần tiếp theo (*lazy expiration*) hoặc dùng timer chạy định kỳ. Do đó metric `expired_entries` và `physical_state_bytes` không nhất thiết giảm đúng cùng thời điểm.

## 3. TTL: hạn sử dụng bắt đầu và được làm mới khi nào?

**TTL (time to live)** là thời gian state còn hiệu lực theo một chính sách xác định. Với TTL theo **thời gian xử lý**:

\[
expiresAt = lastRelevantTime + TTL.
\]

Nhưng `lastRelevantTime` là thời điểm nào? Đây phải là một phần của hợp đồng:

| Chính sách | TTL được tính từ | Tác động |
|---|---|---|
| **Từ lúc tạo** (*expire-after-create*) | Lần tạo key đầu tiên | Update không kéo dài hạn; phù hợp với trạng thái sống tối đa một khoảng cố định |
| **Từ lần ghi gần nhất** (*expire-after-write*) | Lần cập nhật thành công gần nhất | State “nóng” tiếp tục tồn tại; dùng cho phiên hoạt động không xác định ngày kết thúc |
| **Từ lần truy cập gần nhất** (*expire-after-access*) | Đọc/ghi hợp lệ gần nhất | Cả đọc có thể giữ state sống; dễ giữ nhiều key vì chỉ hoạt động đọc |
| **Theo deadline nghiệp vụ** | `sessionEnd`, `windowEnd` hoặc ngày đáo hạn | Không thể tùy ý kéo dài khi có traffic |
| **Theo event time/watermark** | Mốc thời gian của sự kiện và tiến độ của stream | Có thể xử lý out-of-order và late events theo quy tắc cửa sổ |

Ví dụ TTL 10 phút tính từ **lần ghi**:

```text
10:00 tạo session S -> hết hạn dự kiến 10:10
10:07 ghi thêm      -> hết hạn mới 10:17
10:12 đọc           -> vẫn hạn 10:17 (nếu đọc KHÔNG refresh)
10:17               -> hết hạn logic, kể cả cleanup chưa chạy
```

**Không dùng chung một TTL chỉ vì các state đều là `Map`.** TTL của phiên tương tác, dedup sự kiện, lịch sử thay đổi và state join có ý nghĩa khác nhau; thiết kế cần dựa vào cửa sổ chấp nhận và bảo đảm đầu ra.

### Biên thời hạn

Một quy tắc tường minh thường là state còn hiệu lực khi `now < expiresAt` và đã hết hạn khi `now >= expiresAt`. Với mốc bằng đúng deadline, đây là cách chọn **khoảng nửa mở** `[createdOrUpdatedAt, expiresAt)`. Hãy dùng một quy tắc thống nhất trong xử lý, kiểm thử, serialization và cleanup để tránh xử lý một key khác nhau tại đúng ranh giới.

## 4. Processing time, event time và ingestion time

Ba loại thời gian không thể tráo đổi:

- **Event time:** thời điểm sự kiện thực sự xảy ra theo payload đã được chuẩn hóa.
- **Processing time:** thời điểm operator xử lý bản ghi, thường là thời gian đồng hồ của hệ xử lý.
- **Ingestion/receive time:** thời điểm nguồn/đầu nhận ghi nhận event; có thể khác processing time của từng công đoạn.

Giả sử sự kiện phát lúc 10:00 nhưng do tắc mạng, operator nhận lúc 10:20:

| Chính sách giữ state | Cách nhìn | Rủi ro |
|---|---|---|
| TTL processing-time 5 phút sau nhận | State còn đến khoảng 10:25 | Dễ cài đặt nhưng phụ thuộc lịch xử lý và tải |
| Deadline dựa trên event-time 10:05 | Event có thể đến **sau** hạn đã dự kiến | Phải tính đến watermark và chính sách late data |
| Cửa sổ event-time với allowed lateness | Có thể giữ state đến khi runtime coi cửa sổ không còn nhận cập nhật | Cần state/timer/checkpoint theo cửa sổ |

Đặc biệt, **đừng dùng `Instant.now() - eventTime > TTL` để tự xóa một sự kiện đến muộn** khi hợp đồng là xử lý theo event-time. Đồng hồ xử lý ở một node không chứng minh cửa sổ đã được chốt tại tất cả partition. Đồng thời không dùng timestamp do client tùy ý gửi để kéo dài TTL cache bảo vệ chống replay mà không có giới hạn và chính sách xác minh.

## 5. Java 17: quản lý state theo TTL từ lần ghi gần nhất

Ví dụ dưới đây là **kho state trong bộ nhớ, đơn luồng**, ghi nhận số hoạt động và tổng bytes theo `(tenantId,sessionId)`. TTL 10 phút được tính từ **lần cập nhật thành công gần nhất**. Nó mô tả **một phiên hoạt động chưa được chốt**, không phải bảng tổng doanh thu hay bản ghi nghiệp vụ bền vững.

Để dễ kiểm thử, caller truyền `Instant processingNow` vào mỗi thao tác thay vì hàm ẩn đọc đồng hồ. Trong runtime thật, nguồn thời gian phải có chính sách nhất quán, timer và cơ chế bảo vệ trước thay đổi đồng hồ; ví dụ không tự có các khả năng ấy.

### 5.1. Kiểu trạng thái và hợp đồng

```java
import java.time.Duration;
import java.time.Instant;

record SessionKey(String tenantId, String sessionId) {}

record SessionStats(long eventCount, long totalBytes) {}

record StateCell(SessionStats stats, Instant expiresAt) {}
```

Hợp đồng của mẫu:

1. `tenantId` và `sessionId` không `null`/rỗng; `bytes >= 0`.
2. Một event hợp lệ tăng `eventCount` một và tăng `totalBytes` bằng số bytes truyền vào.
3. Mỗi lần ghi thành công làm mới `expiresAt = processingNow + TTL`.
4. Tại thời điểm `processingNow >= expiresAt`, state cũ được coi hết hiệu lực.
5. Không chấp nhận replay hoặc ghi trùng như “sự kiện mới” nếu nghiệp vụ yêu cầu đếm unique: cần **dedup trước** hoặc state identity bổ sung.
6. State không được dùng cho tác vụ có yêu cầu lưu tổng xuyên suốt vòng đời người dùng; TTL của phiên chủ động cho phép “bắt đầu lại”.

### 5.2. Cài đặt state tối giản, có kiểm tra biên

```java
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

final class InMemorySessionState {
    private final Map<SessionKey, StateCell> cells = new HashMap<>();
    private final Duration ttl;

    InMemorySessionState(Duration ttl) {
        Objects.requireNonNull(ttl, "ttl");
        if (ttl.isNegative() || ttl.isZero()) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        this.ttl = ttl;
    }

    private static void validateKey(SessionKey key) {
        if (key == null
                || key.tenantId() == null || key.tenantId().isBlank()
                || key.sessionId() == null || key.sessionId().isBlank()) {
            throw new IllegalArgumentException("Invalid session key");
        }
    }

    private static boolean expired(StateCell cell, Instant now) {
        // State có hiệu lực trong [lastWrite, expiresAt).
        return !now.isBefore(cell.expiresAt());
    }

    SessionStats add(SessionKey key, long bytes, Instant now) {
        validateKey(key);
        Objects.requireNonNull(now, "now");
        if (bytes < 0) {
            throw new IllegalArgumentException("bytes must be non-negative");
        }

        StateCell previous = cells.get(key);
        if (previous != null && expired(previous, now)) {
            previous = null; // state cũ đã hết hạn về logic
        }

        SessionStats next = previous == null
            ? new SessionStats(1L, bytes)
            : new SessionStats(
                Math.addExact(previous.stats().eventCount(), 1L),
                Math.addExact(previous.stats().totalBytes(), bytes)
            );

        // Chỉ ghi state sau khi mọi phép kiểm/tính đã thành công.
        Instant expiresAt = now.plus(ttl);
        cells.put(key, new StateCell(next, expiresAt));
        return next;
    }

    Optional<SessionStats> get(SessionKey key, Instant now) {
        validateKey(key);
        Objects.requireNonNull(now, "now");
        StateCell cell = cells.get(key);
        if (cell == null) {
            return Optional.empty();
        }
        if (expired(cell, now)) {
            cells.remove(key); // lazy eviction
            return Optional.empty();
        }
        return Optional.of(cell.stats());
    }

    int evictExpired(Instant now) {
        Objects.requireNonNull(now, "now");
        int removed = 0;
        Iterator<StateCell> values = cells.values().iterator();
        while (values.hasNext()) {
            if (expired(values.next(), now)) {
                values.remove();
                removed++;
            }
        }
        return removed;
    }
}
```

`Math.addExact` làm lỗi tràn `long` hiện rõ. `Instant.plus(ttl)` cũng có thể ném ngoại lệ nếu thời điểm vượt miền `Instant`; caller cần xử lý theo chính sách. Ví dụ bảo đảm phép tính xong rồi mới `put`, nên lỗi tính toán không tạo một ô state mới chưa hoàn chỉnh. Nếu state cũ đã hết hạn nhưng lỗi xảy ra, ô cũ có thể còn nằm vật lý trong map; logic `get` vẫn coi nó hết hạn.

**Giới hạn cố ý của ví dụ:**

- `HashMap` và các phương thức trên **không thread-safe**. Một operator đơn luồng có thể dùng trực tiếp; nhiều luồng cần đồng bộ/ownership hoặc kho có thao tác nguyên tử.
- Caller phải truyền mốc `now` tiến tới hợp lý; ví dụ không áp cơ chế chặn đồng hồ lùi. Runtime thực tế cần nguồn thời gian/timer phù hợp.
- Không có checkpoint, transaction, persistent state, deadline nghiệp vụ, retry hay state migration.
- Bất biến “một lượt gọi `add` là một sự kiện mới” chỉ đúng **sau khi đã khử replay** theo hợp đồng.
- `evictExpired` quét toàn bộ map: `O(S)` theo số session đang giữ. Với state lớn, dùng timer/index/TTL của state backend thay vì quét toàn bộ mỗi bản ghi.

### 5.3. Ví dụ kiểm deadline và khởi tạo lại

```java
import java.time.Duration;
import java.time.Instant;

InMemorySessionState state =
    new InMemorySessionState(Duration.ofMinutes(10));
SessionKey key = new SessionKey("tenant-A", "session-01");
Instant t0 = Instant.parse("2026-11-29T10:00:00Z");

SessionStats s1 = state.add(key, 100L, t0);
// s1 = SessionStats(eventCount=1, totalBytes=100)
// expiresAt = 10:10

SessionStats s2 = state.add(key, 50L, t0.plusSeconds(120));
// s2 = SessionStats(eventCount=2, totalBytes=150)
// expiresAt mới = 10:12

boolean stillActive = state.get(
    key, t0.plusSeconds(11 * 60)
).isPresent(); // true

boolean expiredAtBoundary = state.get(
    key, t0.plusSeconds(12 * 60)
).isEmpty(); // true, đúng tại expiresAt

SessionStats newSession = state.add(
    key, 25L, t0.plusSeconds(13 * 60)
);
// eventCount = 1, totalBytes = 25: state cũ đã hết hạn
```

Hệ quả quan trọng: **xóa state rồi nhận dữ liệu mới có thể làm lại bộ đếm từ đầu**. Điều đó đúng với định nghĩa “phiên hoạt động kết thúc sau 10 phút không ghi”, nhưng **sai** nếu yêu cầu là “tổng bytes cả đời tài khoản”. TTL phải gắn với grain và vòng đời nghiệp vụ phù hợp.

## 6. TTL không thay cho quy tắc đóng cửa sổ event-time

Một cửa sổ tumbling năm phút, chẳng hạn `[10:00, 10:05)`, chứa các sự kiện có `eventTime >= 10:00` và `eventTime < 10:05`. Nếu cho phép cập nhật muộn thêm hai phút, trạng thái cửa sổ có thể cần tiếp tục tồn tại sau khi một kết quả ban đầu được phát.

```text
Event-time window:  [10:00 ---------------- 10:05)
                                         |
                                  window end
                                         |
                   + allowed lateness 2 phút
                                         v
                                   mốc 10:07
                                         |
                        watermark vượt mốc theo policy
                                         v
                         kết thúc nhận cập nhật / cleanup
```

Mốc cleanup cụ thể, điều kiện `>` hay `>=`, và cách xử lý bản ghi late phụ thuộc runtime/hợp đồng. **Không tự suy ra** rằng khi đồng hồ trên máy đạt 10:07 thì tất cả sự kiện của cửa sổ đã đến: watermark phản ánh tiến độ event time, không phải thời gian tường. Một số engine phát kết quả tạm, cập nhật/retraction khi event đến muộn, rồi cleanup khi hết allowed lateness.

### Vòng đời một cửa sổ

1. **Open:** nhận sự kiện thuộc cửa sổ; duy trì accumulator.
2. **Accumulate:** tăng/tính lại tổng theo khóa; khử replay nếu các nguồn có thể phát lại.
3. **Trigger/emit:** công bố kết quả tạm hoặc kết quả ở mốc watermark.
4. **Late update:** nhận dữ liệu đến muộn nhưng còn trong phạm vi cho phép; cập nhật giá trị đã công bố theo cơ chế `UPDATE`/retraction/upsert.
5. **Finalize:** quá hạn nhận cập nhật theo policy; kết quả được xem là chốt trong phạm vi cam kết.
6. **Cleanup:** xóa accumulator, timers, buffer hỗ trợ; giữ lại metadata/chỉ số cần thiết để đối soát.

**Phát kết quả không có nghĩa được xóa state ngay.** Nếu xóa accumulator sau lần phát đầu, một event đến muộn sẽ không còn cơ sở để cập nhật kết quả chính xác. Cũng cần phân biệt retention state của cửa sổ với thời gian lưu kết quả đã chốt ở sink: kết quả lâu dài có thể cần lưu nhiều năm dù state tính toán có thể được thu hồi sau khi chốt.

### Cửa sổ trượt và session window

- **Sliding window:** một event có thể thuộc **nhiều cửa sổ chồng lấn**; giữ accumulator theo từng `(key, window)` hoặc thuật toán tối ưu có cùng ngữ nghĩa. Xóa một phần state không được làm mất đóng góp ở cửa sổ khác.
- **Session window:** ranh giới phụ thuộc khoảng cách hoạt động (*session gap*). Sự kiện đến muộn có thể **nối hai session trước đó**; chỉ dựa vào “10 phút sau lần ghi processing-time” chưa đủ mô phỏng session theo event-time.
- **Global window/không có điểm kết thúc:** nếu không có trigger/retention, state có nguy cơ tăng vô hạn. Phải định nghĩa chính sách sản xuất kết quả, bù trừ và dọn dẹp rõ ràng.

## 7. State khử trùng: TTL phải bao phủ rủi ro replay

Khử trùng sự kiện thường giữ khóa `(sourceId,eventId)` và thông tin để biết một event đã áp dụng hay chưa. Nếu state hết hạn, bản gửi lại sau đó có thể bị coi là **mới**:

```text
10:00   evt-81 được xử lý, sink cộng 1000 cent
10:00   state seen(evt-81) lưu với TTL 24 giờ
Ngày +1  state bị xóa khi quá TTL
Ngày +3  nguồn replay evt-81
        -> deduplicator không thấy key
        -> nguy cơ cộng thêm 1000 cent lần nữa
```

Không có một TTL “đúng cho mọi pipeline”. Hãy tính đến **thời hạn producer retry**, **retention log**, **thời gian ngừng hoạt động có thể xảy ra**, **kịch bản khôi phục/backfill**, và **yêu cầu audit nghiệp vụ**. Nếu replay lịch sử sau nhiều tháng là một khả năng cần bảo vệ, một cache dedup TTL 24 giờ **không đủ**, trừ khi sink có idempotency key bền vững hoặc quy trình replay dùng cơ chế chống trùng khác.

Những thông tin nên đi với seen-key:

| Thuộc tính | Mục đích |
|---|---|
| `eventKey` | Danh tính duy nhất trong namespace đã công bố |
| `payloadFingerprint` hoặc bản tóm tắt xác minh | Phân biệt gửi lại y nguyên và **cùng ID nhưng nội dung xung đột** |
| `firstSeenAt` / `lastSeenAt` | Theo dõi tuổi replay và chính sách TTL |
| `processingVersion` | Phục vụ giải thích và migration |
| `resultReference` | Biết tác động đã ghi vào đâu để tránh ghi lại |

Hash payload có thể va chạm và không thay thế hoàn toàn khả năng đối chiếu nội dung nghiệp vụ khi cần độ tin cậy cao. Cũng phải quyết định TTL refresh khi **gửi lại**: nếu cứ mỗi replay đều gia hạn, một key bị replay liên tục có thể giữ state vô hạn; nếu không gia hạn, những replay đến sát deadline có thể rơi ra khỏi cửa sổ bảo vệ. Chọn một chính sách có căn cứ và kiểm thử biên.

## 8. Join state: giữ bao lâu để không mất match?

Một temporal/window join giữ các bản ghi của hai phía cho đến khi chúng có thể khớp với dữ liệu đến sau. Ví dụ:

```text
Left:  order O7 tại eventTime=10:02
Right: product price P tại eventTime=10:01 (đến hệ thống lúc 10:06)

Nếu xóa left state ở 10:05 vì “quá 3 phút processing time”,
right event đến sau không còn cơ hội ghép đúng.
```

Thời hạn join phụ thuộc:

- Hợp đồng ghép: equality, interval, window hay as-of join; phạm vi thời gian nào có thể match.
- Bên nào có thể đến muộn, độ trễ tối đa được hỗ trợ và watermark của từng phía.
- Có cho phép sửa kết quả cũ khi tham chiếu lịch sử cập nhật hay không.
- Join là inner, left, anti hay outer; **thời điểm kết luận “không có match”** thường đến sau khi đủ cơ sở đóng khoảng tìm kiếm.
- Việc xử lý bản tham chiếu bị update/delete, và chính sách retraction.

Ví dụ **left outer join streaming** không thể kết luận ngay “không có match” chỉ vì phía phải chưa đến tại thời điểm left được nhận. Nếu phát bản ghi với phần phải `null` tạm thời, có thể cần **cập nhật/thu hồi** khi match đến sau. Nếu muốn chỉ phát kết quả cuối, phải chờ đủ điều kiện hoàn tất theo watermark và allowed lateness, đồng thời bảo vệ state cần thiết.

**TTL trạng thái join không nên được chọn chỉ dựa vào dung lượng RAM**. Việc giảm TTL có thể làm tăng số unmatched giả hoặc làm mất bản ghép hợp lệ, dẫn đến sai lệch KPI sau join.

## 9. Checkpoint, snapshot và khôi phục trạng thái

Trạng thái chỉ ở RAM bị mất khi worker crash. Để pipeline có thể phục hồi, runtime có thể tạo **checkpoint** hoặc **snapshot** gồm:

1. Giá trị state và khóa tương ứng.
2. Tiến độ nguồn/offset theo partition.
3. Metadata của cửa sổ, watermark/timers theo khả năng của engine.
4. Schema/version của state để giải mã lúc restore.
5. Thông tin cần thiết để phối hợp ghi kết quả khi retry.

Một mô hình lỗi:

```text
Source event E
  -> update keyed state
  -> publish output
  -> checkpoint source progress
                        |
                crash ở giữa các bước
                        v
                  restore + replay
```

**Checkpoint không tự bảo đảm exactly-once end-to-end.** Nếu sink đã nhận output nhưng trạng thái/offset chưa được commit nhất quán, replay có thể ghi lại output. Cần cơ chế checkpoint/transaction, sink idempotent/upsert theo khóa bền vững hoặc giao thức tương đương phù hợp với mức cam kết.

### Lưu ý về thời hạn khi restore

Một ô state có `expiresAt=10:10` được checkpoint lúc 10:05, job ngừng đến 10:30 rồi restore. Với TTL dựa vào processing-time, theo hợp đồng deadline cũ đã qua: state có thể được coi là hết hạn khi truy cập/cleanup trở lại. Tuy nhiên mỗi runtime có thể lưu metadata TTL, làm sạch lazy hoặc điều chỉnh theo semantics riêng.

Phải kiểm thử tình huống:

- Restore sau khi deadline đã qua;
- Restore sát deadline;
- Đồng hồ hoặc timezone trên node khác nhau;
- Timer đã đăng ký nhưng chưa kích hoạt khi crash;
- State migration giữa hai phiên bản schema/TTL.

Không tự kéo dài toàn bộ hạn của state thêm thời gian downtime trừ khi **đó là chủ đích nghiệp vụ**. Ngược lại, nếu quy tắc lưu state theo event-time/watermark, tiến độ watermark đã checkpoint mới là yếu tố quan trọng, không thể chỉ so với đồng hồ máy ở lúc restore.

## 10. Keyed state và phân tán: ownership, rebalance, hot key

Trong xử lý phân tán, cùng một key cần gặp đúng state của nó. Giả sử tổng theo khách hàng:

```text
event KH01 -> hash(KH01) -> worker A -> state[KH01]
event KH02 -> hash(KH02) -> worker B -> state[KH02]
event KH01 -> hash(KH01) -> worker A -> state[KH01]
```

Nếu hai event KH01 đi tới hai worker **không chia sẻ/không hợp nhất state**, cả hai có thể tính tổng riêng và báo thiếu/nhân sai khi xuất kết quả. Cần đảm bảo một cơ chế ownership theo key hoặc kho trạng thái có cập nhật nguyên tử và quy tắc merge phù hợp.

Các vấn đề vận hành:

| Tình huống | Rủi ro | Cách quản lý |
|---|---|---|
| Rescale từ 2 lên 4 worker | State không được chuyển đúng key | Restore/repartition theo mapping mới |
| Một key quá nóng | Tốn CPU/RAM và backlog ở một worker | Quan sát key skew; thiết kế phân rã state nếu phép gộp cho phép |
| TTL ở mỗi node khác nhau | Cùng key có deadline khác | Cấu hình/version thống nhất; timer theo engine |
| Worker crash và replay | State cũ không tương thích offset | Checkpoint và sink idempotency |
| Thay đổi cách chuẩn hóa ID | `kh01` và `KH01` có thể đổi owner | Migration khóa cùng state, không chỉ deploy code mới |
| State backend đầy | Checkpoint chậm, out-of-memory | Giới hạn retention, dung lượng, cảnh báo, phương án recover |

State theo keyed aggregation có thể phân rã nếu phép gộp có tính kết hợp và cung cấp chiến lược đúng, nhưng **không phải mọi state đều tách tùy tiện được**. Ví dụ dedup cần một nguồn sự thật đáng tin cho từng eventKey; chia cùng một key sang nhiều worker rồi mỗi nơi giữ `HashSet` riêng sẽ tạo race và mất tính duy nhất.

### State và backpressure

Khi downstream chậm, hàng đợi và state có thể tăng song song. Tăng TTL để “khỏi mất dữ liệu” không tự xử lý nghẽn tải; giảm TTL để “bớt RAM” có thể làm sai ngữ nghĩa. Cần quản lý throughput, checkpoint duration, queue, buffer, giới hạn concurrency, chính sách overflow và cơ chế backpressure. Đặt cảnh báo trước khi state backend hoặc storage chạm trần, thay vì đợi đến khi task bị kill.

## 11. Dung lượng state, cleanup và tính toán ngân sách lưu giữ

Số lượng ô state đang hoạt động phụ thuộc tốc độ xuất hiện khóa, thời gian giữ và độ dài giá trị. Ước lượng bậc một:

\[
\text{activeKeys} \approx \text{newDistinctKeysPerSecond} \times \text{retentionSeconds}
\]

với điều kiện các khóa có vòng đời tương tự, ít được refresh và tốc độ tương đối ổn định. Đây **không phải công thức chính xác** nếu nhiều key lặp lại, TTL được refresh hoặc lưu theo event-time.

Ví dụ minh họa: 500 session mới mỗi giây, trạng thái của mỗi session tồn tại 20 phút và ít được kéo dài; số session hoạt động gần `500 × 1200 = 600\,000`. Nếu mỗi entry mang 200 byte nội dung và metadata, phần dữ liệu thuần khoảng 120 MB; **bộ nhớ thực** có thể cao hơn đáng kể do object headers, `HashMap` buckets, serialization, timers, cache, GC và checkpoint. Không dùng con số 120 MB làm dự báo RAM tuyệt đối.

### Chiến lược cleanup

| Cơ chế | Ưu điểm | Nhược điểm/điều phải xác minh |
|---|---|---|
| **Lazy eviction khi truy cập** | Đơn giản; không quét liên tục | Key không được truy cập lại vẫn chiếm bộ nhớ vật lý |
| **Periodic sweep** | Dọn key hết hạn định kỳ | Quét lớn có thể gây giật latency và dùng CPU |
| **Timer theo key/deadline** | Chủ động cleanup gần hạn | Số timer lớn; cần xử lý thay đổi deadline và restore |
| **TTL của state backend** | Có cơ chế quản lý tích hợp | Semantics cleanup có thể lazy; dung lượng vật lý không giảm tức thì |
| **External state store TTL** | Có thể mở rộng ngoài RAM | Truy cập chậm hơn; giới hạn consistency/TTL theo backend |
| **Compaction/cleanup batch** | Phù hợp dữ liệu đĩa/LSM | Compaction có độ trễ và chi phí I/O |

**TTL không đảm bảo xóa ngay bytes trên đĩa hoặc bản backup/checkpoint**. Nếu có yêu cầu xóa dữ liệu cá nhân theo chính sách pháp lý/nội bộ, phải xem cả snapshot, backup, sink, log và kho tham chiếu; thời hạn logic của operator **không thay thế** quy trình xóa dữ liệu bền vững.

## 12. Trạng thái, lỗi và tính nhất quán của kết quả

Một pipeline stateful cần xác định hành vi khi có lỗi:

| Thời điểm lỗi | Điều có thể xảy ra | Điều phải bảo đảm |
|---|---|---|
| Parse/validate trước cập nhật | Bản ghi sai schema/đơn vị | Không tạo state sai; phân loại rejected rõ ràng |
| Tính tổng bị overflow | Một accumulator `long` vượt miền | Không ghi một nửa trạng thái, báo lỗi hoặc dùng kiểu lớn hơn |
| Đã cập nhật state, chưa ghi sink | Replay có thể cập nhật lại | Checkpoint/transaction hoặc dedup/idempotency |
| Đã ghi sink, chưa checkpoint | Replay có thể phát output lần nữa | Sink chịu replay và có khóa kết quả ổn định |
| Cleanup đúng lúc event muộn đến | Trạng thái cần cập nhật đã mất | Chính sách late event, watermark và retention hợp lệ |
| State schema thay đổi | Không restore được trạng thái cũ | Migration/versioning có kiểm thử |
| Backend state đầy hoặc không sẵn sàng | Stall/timeout, có thể retry | Backpressure, retry có giới hạn, báo sự cố không âm thầm bỏ dữ liệu |

**Không che lỗi bằng cách tạo state mặc định rồi tiếp tục** khi dữ liệu nguồn có thể bị nhân đôi, thiếu khóa hoặc sai thứ tự phiên bản. Ví dụ sự kiện `DELETE`/retraction không thể được xử lý đúng nếu state cần trừ đóng góp cũ đã bị xóa quá sớm.

### Trạng thái phải có phiên bản

Một entry cũ lưu `sumCents: long`; phiên bản mới thêm `currency` và `lastEventTime`. Việc thay kiểu dữ liệu trong code không tự chuyển các entry đã checkpoint. Cần quy tắc migration/schema compatibility; có thể giữ version trong metadata state, tạo công cụ chuyển đổi, hoặc tái dựng state từ nguồn sự kiện đáng tin nếu khả thi.

Khi đổi TTL, cần quyết định:

- Deadline cũ có giữ nguyên không?
- Key đang hoạt động sẽ dùng TTL mới ngay ở lần cập nhật tiếp theo hay migration hàng loạt?
- State cũ hết hạn theo version nào và cần ghi lại lịch sử quyết định này?
- Có ảnh hưởng tới khả năng replay, tính toán lại window và đối soát kỳ trước không?

Thay `ttl=24h` thành `ttl=1h` là **thay đổi ngữ nghĩa** nếu nó làm mất khả năng chống replay 24h đã cam kết, không chỉ là tối ưu bộ nhớ.

## 13. Giám sát vòng đời trạng thái

Nên công bố metric tại **ranh giới operator và theo phiên bản hợp đồng**, tránh dùng ID cá nhân làm label có cardinality cao:

| Metric | Câu hỏi giúp trả lời |
|---|---|
| `state_entries_active` | Có bao nhiêu key đang hiệu lực? |
| `state_entries_expired` | Bao nhiêu key hết hạn logic? |
| `state_entries_evicted` | Bao nhiêu key đã được cleanup vật lý? |
| `state_bytes_estimate` | Dung lượng state và tốc độ tăng là bao nhiêu? |
| `ttl_expiry_age` | Key bị xóa trễ bao lâu so với deadline? |
| `late_events_after_cleanup` | Có sự kiện còn cần state nhưng state đã biến mất không? |
| `dedup_replays_after_ttl` | Có replay vượt thời hạn bảo vệ không? |
| `window_open_count` / `window_finalized_count` | Bao nhiêu cửa sổ đang mở/chốt? |
| `checkpoint_duration` / `checkpoint_size` | State làm checkpoint tốn tài nguyên đến đâu? |
| `restore_duration` / `restore_failures` | Có khôi phục được khi sự cố không? |
| `state_schema_version` / `ttl_policy_version` | Các worker có dùng cùng hợp đồng không? |
| `processing_lag` / `backpressure_time` | Nghẽn tải có làm tăng lượng state và độ trễ không? |

Đếm `expired` và `evicted` cần định nghĩa rõ: giá trị này là **số lần chuyển trạng thái**, **số key hiện tại** hay **số sự kiện cleanup**. Không cộng các bộ đếm không cùng phạm vi rồi suy ra số key còn sống. Khi có restore, metric có thể reset; ghi rõ phạm vi theo run/worker và cách gộp.

## 14. Kiểm thử hợp đồng TTL và vòng đời

| Trường hợp | Thao tác | Kết quả mong đợi |
|---|---|---|
| Key chưa tồn tại | `get` trước `add` | Trả empty, không tạo state |
| Tạo mới | `add` event hợp lệ | Đếm và bytes đúng; có deadline |
| Ghi trước hạn | `add` ở phút thứ 7 với TTL 10 phút | Theo chính sách write TTL, deadline kéo đến phút 17 |
| Đọc trước hạn | `get` ở phút thứ 12 | Có giá trị nếu deadline vẫn phút 17; không gia hạn khi chỉ đọc |
| Đúng tại deadline | `get` khi `now == expiresAt` | Hết hạn theo `[start,end)` |
| Cleanup trễ | Không truy cập key đến phút 20 | Logically expired; vật lý có thể còn đến khi sweep |
| Ghi sau khi hết hạn | `add` một event mới | Tạo state mới của phiên, không nối vào tổng phiên cũ |
| TTL sai | TTL bằng 0 hoặc âm | Bị từ chối |
| Dữ liệu sai | Khóa trống, bytes âm | Bị từ chối; state không bị cập nhật |
| Overflow | Tổng bytes/số event vượt `long` | Phát hiện, không ghi trạng thái nửa chừng |
| Replay | Gửi cùng `eventId` hai lần | Đếm một lần nếu dedup đã được áp dụng, không chỉ nhờ TTL |
| Late event | Event-time cũ đến sau processing-time deadline | Xử lý theo hợp đồng late data, không mặc định áp như event mới |
| Watermark boundary | Event đến sát ngưỡng cuối cửa sổ | Được chấp nhận/từ chối theo ngưỡng đã xác nhận |
| Restore sau TTL | Checkpoint trước hạn, restore sau hạn | Kết quả tuân TTL semantics của runtime |
| Rescale | Chuyển worker và repartition | Key và giá trị được restore đúng owner |
| Schema migration | State cũ thiếu trường mới | Restore/migrate có định nghĩa hoặc fail rõ |
| State chạm trần | Nhiều session mới, sink chậm | Có backpressure/cảnh báo, không âm thầm drop |
| Retention chính sách | Giảm TTL qua version mới | Không vi phạm thời hạn replay/hoàn tất đã cam kết |

Một vài kiểm tra trực tiếp trên mẫu `InMemorySessionState`:

```java
import java.time.Duration;
import java.time.Instant;

InMemorySessionState store =
    new InMemorySessionState(Duration.ofMinutes(10));
SessionKey key = new SessionKey("tenant-A", "session-01");
Instant start = Instant.parse("2026-11-29T10:00:00Z");

if (store.get(key, start).isPresent()) {
    throw new AssertionError("Unknown key must be absent");
}

store.add(key, 100L, start);
store.add(key, 50L, start.plusSeconds(7 * 60));

SessionStats beforeExpiry =
    store.get(key, start.plusSeconds(16 * 60)).orElseThrow();
if (beforeExpiry.eventCount() != 2
        || beforeExpiry.totalBytes() != 150L) {
    throw new AssertionError("Incorrect active state");
}

if (store.get(key, start.plusSeconds(17 * 60)).isPresent()) {
    throw new AssertionError("State must expire at deadline");
}

SessionStats next = store.add(
    key, 25L, start.plusSeconds(18 * 60)
);
if (next.eventCount() != 1 || next.totalBytes() != 25L) {
    throw new AssertionError("Expired session must restart");
}
```

Test trên kiểm hợp đồng **write TTL**, không kiểm production checkpoint. Để kiểm end-to-end, hãy tạo các kịch bản crash sau khi sink commit nhưng trước khi ack, restart sau deadline, rescale nhiều partition, ref data đến muộn và replay vượt TTL. So kết quả với run batch trên cùng tập dữ liệu đã chốt, **có giải thích chính sách late/eviction** nếu hai môi trường có cam kết khác nhau.

## 15. Checklist thiết kế state trước khi triển khai

1. **State giữ thông tin gì?** Nó là state tạm của phiên, state theo cửa sổ, dedup marker, join buffer hay dữ liệu nghiệp vụ bền vững?
2. **Khóa là gì?** Có bao gồm `tenantId`, `sourceId`, version hoặc window để phân biệt đúng namespace?
3. **Tạo và cập nhật khi nào?** Event sai/đến trùng/đến muộn có được phép cập nhật state không?
4. **Hết hạn theo đồng hồ nào?** Processing time, event time, last write, last access hay deadline nghiệp vụ?
5. **Biên TTL chính xác là gì?** Tại `now == expiresAt` key được coi đã hết hạn chưa?
6. **Ai dọn state?** Timer, cleanup lazy, compaction hay engine backend? Phải xử lý lag vật lý thế nào?
7. **Có thể replay sau bao lâu?** TTL của dedup có thật sự bao phủ retry, outage và backfill đã cam kết không?
8. **Khi nào cửa sổ được chốt?** Watermark, allowed lateness, output tạm/update/retraction và state cleanup được định nghĩa ra sao?
9. **Checkpoint gồm gì?** State, source progress, timers, schema version và sink idempotency có phối hợp không?
10. **Phân tán ra sao?** Keyed ownership, rescale, hot key, migration và nhất quán cấu hình đã được kiểm chứng chưa?
11. **Nếu mất state thì sao?** Có dựng lại từ event log/snapshot không? Side effect có bị tính lần hai?
12. **Giới hạn tài nguyên là gì?** Dung lượng, số key, thời gian checkpoint, cleanup, backlog và mức cảnh báo?
13. **Đối soát điều gì?** Count input/accepted/rejected, state entries, late data, replay và tổng kết quả theo cùng phạm vi?
14. **Xóa dữ liệu đã đủ chưa?** TTL logic, state vật lý, checkpoint, backup và sink có chính sách riêng không?

**Kết luận:** quản lý trạng thái không chỉ là đặt một thời gian TTL cho `Map`. Cần xác định **grain, khóa, chủ sở hữu, thời gian hiệu lực, ranh giới đóng kết quả và cơ chế khôi phục** của từng loại state. Một state có thể hết hạn logic trước khi bytes được dọn, một cửa sổ có thể đã phát kết quả nhưng vẫn phải nhận cập nhật muộn, và một dedup marker bị xóa có thể khiến replay tạo tác động lần hai. Khi gắn vòng đời state với hợp đồng dữ liệu, event time, checkpoint, sink idempotency và kiểm thử các ranh giới, pipeline DATA_PROCESSING sẽ vừa kiểm soát được tài nguyên vừa bảo vệ tính đúng đắn khi chạy batch, streaming và phân tán.
