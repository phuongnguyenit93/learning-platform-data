# Xử lý sự kiện lặp, đến trễ hoặc sai thứ tự

Trong pipeline **luồng sự kiện** (*event stream*), dữ liệu thường không được nhận đúng một lần và đúng thứ tự nghiệp vụ. Producer có thể gửi lại sau timeout, broker phát lại khi consumer khởi động từ checkpoint cũ, đường truyền khiến sự kiện xảy ra trước đến sau, và một bản cập nhật lịch sử có thể tới khi báo cáo cửa sổ đã được phát. Nếu xử lý mọi lượt nhận như sự kiện mới, `COUNT` hoặc `SUM` sẽ bị nhân đôi; nếu lấy “bản đến cuối là bản mới nhất”, trạng thái có thể bị ghi lùi; nếu đóng cửa sổ ngay khi đồng hồ máy đến mốc kết thúc, một sự kiện đến muộn hợp lệ có thể bị bỏ sót.

Trong chương **Luồng sự kiện** của module **DATA_PROCESSING**, bài này xây dựng cách nhận biết, phân loại và xử lý **sự kiện lặp, đến trễ và sai thứ tự** bằng hợp đồng dữ liệu rõ ràng, Java Collections/Stream API và các nguyên tắc xử lý streaming. Mục tiêu là giữ đúng phép chuẩn hóa, lọc, biến đổi, nhóm, join và tổng hợp; đồng thời thiết kế state, cửa sổ event-time, watermark, điều tiết tải, checkpoint, ghi kết quả và kiểm chứng đủ an toàn khi chạy batch, streaming hoặc phân tán.

> **Ba câu hỏi độc lập:** (1) Đây có phải **cùng một sự kiện** đã nhận trước đó không? (2) Sự kiện này **xảy ra vào lúc nào**, còn được cửa sổ chấp nhận không? (3) Nếu nó là **thay đổi trạng thái**, nó đứng ở phiên bản nào trong thứ tự cập nhật của thực thể? Không dùng một timestamp hoặc một bộ `distinct()` để thay thế cả ba câu trả lời.

## 1. Phân biệt ba hiện tượng trước khi sửa dữ liệu

| Hiện tượng | Định nghĩa | Ví dụ | Sai lầm thường gặp |
|---|---|---|---|
| **Sự kiện lặp / giao lại** (*duplicate delivery, redelivery*) | Nhiều lượt nhận đại diện cho **một event identity** | `evt-71` được gửi lại sau timeout | Cộng doanh thu hai lần |
| **Đến trễ** (*late arrival*) | Sự kiện có `eventTime` cũ hơn tiến độ xử lý event-time đã ghi nhận | Event lúc 10:03 đến sau khi đã phát tổng 10:00–10:05 | Bỏ mất event hợp lệ hoặc sửa báo cáo sai |
| **Sai thứ tự** (*out-of-order*) | Trình tự nhận không trùng trình tự sự kiện/thay đổi cần thiết | Nhận thay đổi revision 3 trước revision 2 | Ghi đè state mới bằng state cũ |

Ba hiện tượng **có thể cùng xuất hiện**. Một bản giao lại có event-time cũ và đến sau watermark; một bản sửa revision cũ có thể đến trước hoặc sau các sự kiện khác; hai sự kiện xảy ra cùng mili-giây **không mặc nhiên là cùng event**.

Phải phân biệt:

- **Lượt nhận (*delivery attempt*)**: một lần transport đưa thông điệp cho consumer.
- **Sự kiện nghiệp vụ (*business event*)**: một sự việc được nguồn phát hành với danh tính ổn định.
- **Thay đổi trạng thái (*state change*)**: một event mang `UPSERT`, `DELETE`, patch hoặc delta, có thể tác động đến trạng thái hiện hành.
- **Đóng góp vào cửa sổ (*window contribution*)**: giá trị mà một sự kiện hợp lệ tạo ra cho một khóa/cửa sổ.

Một lượt nhận có thể là bản sao của event cũ; một entity có thể phát nhiều event hợp lệ; một event có thể đóng góp vào nhiều cửa sổ trượt. **Grain của phép đếm** phải được công bố trước khi dùng `COUNT(*)`, `distinct()` hoặc `groupingBy`.

## 2. Hợp đồng event tối thiểu để phân loại chính xác

Không có đủ metadata, consumer không thể phân biệt chắc chắn giữa “hai sự kiện độc lập cùng nội dung” và “một sự kiện được gửi lại”.

| Trường | Vai trò | Quy tắc nên cam kết |
|---|---|---|
| `sourceId` / `tenantId` | Namespace của ID | Không gộp ID trùng giữa các nguồn/tenant nếu ID chỉ duy nhất trong phạm vi ấy |
| `eventId` | Danh tính một sự kiện | Producer giữ nguyên qua retry/replay; không tái sử dụng |
| `entityId` | Đối tượng bị tác động | Có thể có nhiều event cho cùng một entity |
| `eventType` | Loại sự kiện | Phân biệt `CREATED`, `UPDATED`, `DELETED`, `PAYMENT_CAPTURED`... |
| `eventTime` | Thời điểm sự kiện thực sự xảy ra | Parse/chuẩn hóa về `Instant`; định nghĩa độ tin cậy và cách sửa hồi tố |
| `revision` / `sequence` | Thứ tự cập nhật của một entity | Có phạm vi, tính đơn điệu và chính sách gap rõ ràng |
| `payload` | Nội dung nghiệp vụ | Có schema version, đơn vị, currency và quy tắc bất biến |
| `receivedAt` / `attemptId` | Metadata truyền nhận | Có thể đổi khi retry, không dùng làm event identity |
| `partition` / `offset` | Vị trí trong log | Dùng để checkpoint/replay trong phạm vi partition, không tự coi là event ID nghiệp vụ |

Ví dụ hai lượt nhận cùng sự kiện:

```text
source=GW, eventId=e1, amountCents=1000,
eventTime=2026-11-29T10:01:00Z, deliveryAttempt=1

source=GW, eventId=e1, amountCents=1000,
eventTime=2026-11-29T10:01:00Z, deliveryAttempt=2
```

`deliveryAttempt` khác nhưng **identity và payload nghiệp vụ giống** nên lượt thứ hai là bản giao lại. Nếu producer phát một giao dịch mới với `eventId=e2` và cùng số tiền, ngày giờ, khách hàng, đó vẫn có thể là **giao dịch độc lập**. Không xóa nó chỉ vì fingerprint payload bằng `e1`.

Nếu nguồn tạo ID mới trong mỗi lần retry của cùng một thao tác, consumer cần một **idempotency key/business operation ID** đáng tin từ nguồn. Tự ghép `(customerId,amount,eventTime)` thường không đủ: hai lần mua thật có thể cùng giá và cùng thời điểm.

## 3. Bảo đảm vận chuyển không phải bảo đảm nghiệp vụ

Thông điệp có thể được giao lại vì nhiều lý do: producer không biết request trước đã được broker nhận hay chưa, consumer xử lý xong nhưng chưa commit offset, worker bị rebalance, sink timeout hoặc operator restore từ checkpoint. Một số cơ chế transport giảm trùng lặp trong **phạm vi giao thức riêng**, nhưng không thể thay thế việc định nghĩa khóa nghiệp vụ và ghi sink an toàn.

| Mô hình giao nhận | Điều có thể xảy ra | Hệ quả cho pipeline |
|---|---|---|
| **At-most-once** | Không retry một số thất bại; có thể mất thông điệp | Hạn chế duplicate nhưng không đủ cho nghiệp vụ cần không mất dữ liệu |
| **At-least-once** | Retry/replay để hạn chế mất, có thể nhận nhiều lần | Cần dedup/idempotent effect |
| **Exactly-once trong phạm vi runtime** | State/source/sink được phối hợp theo giao thức cụ thể | Phải xác định **phạm vi** bảo đảm, nhất là side effect bên ngoài |

Trong các log phân vùng như Kafka, thứ tự offset có ý nghĩa **trong từng partition**. Không tự suy ra một thứ tự toàn cục trên nhiều partition. Nếu mọi event của cùng `entityId` được route vào cùng partition, consumer có thể nhận thứ tự log ổn định trong phạm vi ấy; nhưng event-time vẫn có thể không tăng đều, producer có thể phát cập nhật trễ, và backfill có thể đưa dữ liệu cũ trở lại.

**Checkpoint offset** chỉ mô tả tiến độ tiêu thụ log, không chứng minh side effect đã thành công. Nếu commit offset trước khi ghi kết quả bền vững, crash có thể làm mất output; nếu sink commit trước offset, replay có thể ghi trùng. Cần idempotency/transaction tương ứng và quy tắc khi timeout không rõ kết quả commit.

## 4. Bốn tình huống trên cùng một cửa sổ 5 phút

Giả sử pipeline tổng số tiền thanh toán theo `customerId`, cửa sổ event-time `[10:00,10:05)`, **allowed lateness = 2 phút**. Toàn bộ mốc thời gian dưới đây thuộc **29/11/2026 UTC**. Mỗi `eventId` là một thanh toán append-only với `amountCents > 0`; không xét hoàn tiền hay update ở ví dụ đầu.

| Lượt nhận theo thứ tự xử lý | eventId | eventTime | Khách | Số cent | Diễn giải |
|---|---|---|---|---:|---|
| 1 | e01 | 10:01 | KH01 | 1000 | Sự kiện mới |
| 2 | e02 | 10:04 | KH01 | 2000 | Sự kiện mới |
| 3 | e02 | 10:04 | KH01 | 2000 | **Giao lại cùng e02** |
| 4 | e03 | 10:04 | KH01 | 2000 | **Khác eventId**, vẫn là thanh toán mới |
| — | — | — | — | — | Watermark tiến tới **10:05**, phát tổng tạm |
| 5 | e04 | **10:03** | KH01 | 3000 | **Đến trễ nhưng còn hạn**, cập nhật tổng |
| — | — | — | — | — | Watermark tiến tới **10:07**, chốt cửa sổ |
| 6 | e05 | **10:02** | KH01 | 4000 | **Quá hạn** theo chính sách minh họa |

Diễn giải đúng:

- Trước watermark 10:05, có **3 sự kiện hợp lệ** e01, e02, e03; tổng là **5.000 cent**. Lần giao lại e02 không cộng thêm.
- Sau khi đã phát kết quả tạm, e04 có `eventTime=10:03` vẫn thuộc cửa sổ và còn trong allowed lateness; tổng được cập nhật thành **8.000 cent** với **4 sự kiện**.
- Khi watermark đạt mốc đóng cuối **10:07** theo quy tắc ví dụ, cửa sổ được chốt. e05 đến sau đó không được cộng vào kết quả thông thường; cần nhánh **too-late/reconciliation** thay vì im lặng bỏ dữ liệu.

Đây là một **chính sách cụ thể dùng để học**, không phải quy tắc mặc định của mọi engine. Framework có thể khác ở điều kiện `>=`/`>` tại ranh giới, trigger, allowed lateness hoặc cách phát kết quả cuối. Khi dùng runtime thật, phải đối chiếu chính xác các điều kiện ấy.

## 5. Nhận diện giao lại: dùng danh tính, không dùng nội dung

Một bộ phân loại sự kiện thường giữ dấu các khóa `EventKey(sourceId,eventId)`:

```text
key chưa thấy
    -> FIRST: validate, ghi state, phát đóng góp một lần

key đã thấy + payload nghiệp vụ giống
    -> REDELIVERY: không cộng lại

key đã thấy + payload nghiệp vụ khác
    -> IDENTITY_CONFLICT: không âm thầm lấy bản đầu/cuối
```

Chính sách **so payload** không nên bao gồm `receivedAt`, `deliveryAttempt` hoặc trace ID chỉ thuộc lần giao nhận. Ngược lại, các trường nghiệp vụ như amount, currency, event-time, event-type và schema version **có thể cần so** nếu hợp đồng cam kết chúng bất biến trong một event.

### Vì sao `Stream.distinct()` chưa đủ?

```java
record RawDelivery(
    String eventId,
    long amountCents,
    String deliveryAttempt
) {}

// Hai record khác nhau vì deliveryAttempt khác.
var deliveries = java.util.List.of(
    new RawDelivery("e02", 2000L, "try-1"),
    new RawDelivery("e02", 2000L, "try-2")
);

long distinctFullRecords = deliveries.stream()
    .distinct()
    .count(); // 2, không phải số event nghiệp vụ duy nhất
```

`distinct()` trên đối tượng dùng `equals/hashCode` của đối tượng; với Java `record`, những trường record tham gia so bằng. Để đếm event unique, chọn đúng bộ khóa và namespace; để phát hiện **cùng ID nhưng payload khác**, còn phải giữ thông tin đối chiếu, không chỉ một `Set<String>`.

### Hash/fingerprint chỉ là công cụ phụ

Hash payload đã chuẩn hóa có thể giúp kiểm nhanh dữ liệu lặp, nhưng hash có khả năng va chạm và **không tạo ra event identity**. Hai giao dịch độc lập cùng payload phải được giữ khi chúng có ID khác. Với dữ liệu quan trọng, cần khả năng đối chiếu payload chuẩn, version và nguồn gốc khi cùng ID nhưng dấu vân tay thay đổi.

### Dedup có phạm vi lưu giữ

Một `HashSet<EventKey>` trong JVM chỉ biết những event đã thấy **trong vòng đời map đó**. Khi restart, thay worker hoặc hết TTL, dấu vết có thể mất. Nếu producer có thể replay sau 30 ngày nhưng dedup state chỉ lưu 24 giờ, pipeline không được công bố “chống trùng vô hạn”. Có thể cần kho idempotency bền vững ở sink, checkpoint state hoặc lịch sử event theo thời hạn nghiệp vụ.

## 6. Event time và watermark: phân biệt “đến muộn” với “quá muộn”

**Event time** do dữ liệu gắn với thời điểm nghiệp vụ xảy ra; **processing time** do operator đang chạy ghi nhận; **ingestion time** là lúc hệ nhận hoặc broker ghi thông điệp. Các mốc này có thể cách nhau nhiều phút, nhiều giờ hoặc nhiều ngày.

Với cửa sổ tumbling 5 phút:

\[
W(t)=[\operatorname{floorWindow}(t), \operatorname{floorWindow}(t)+5\text{ phút}).
\]

Sự kiện có event-time đúng 10:05:00 thuộc **cửa sổ tiếp theo**, không thuộc `[10:00,10:05)`. Quy ước khoảng **nửa mở `[start,end)`** tránh một sự kiện nằm ở hai cửa sổ tumbling liền nhau.

**Watermark** là tín hiệu tiến độ event-time mà runtime dùng để quyết định khi nào có thể trigger kết quả hoặc dọn state. Watermark **không phải thời điểm hiện tại trên đồng hồ** và **không bảo đảm tuyệt đối** không còn event cũ. Hệ thống thường cân bằng giữa thời gian đợi và mức độ chấp nhận dữ liệu đến muộn.

| Trạng thái cửa sổ | Điều kiện minh họa | Hành vi |
|---|---|---|
| **Đang mở** | Watermark chưa đạt `windowEnd` | Tích lũy sự kiện hợp lệ |
| **Đã phát tạm** | Watermark đạt `windowEnd` nhưng chưa đạt `windowEnd+lateness` | Có thể phát bản đầu, giữ state để cập nhật khi event đến trễ |
| **Đã đóng** | Watermark đạt `windowEnd+lateness` | Phát kết quả cuối, dọn window state theo chính sách |
| **Event quá hạn** | Event mới thuộc cửa sổ đã đóng | Side output, quarantine, backfill hoặc loại có ghi nhận |

Ví dụ này dùng điều kiện **watermark `>=` deadline là đóng**, do ta tự đặt trong code. Framework có thể sử dụng ngưỡng khác; cần kiểm thử đúng tại biên nếu chuyển sang engine cụ thể.

### Watermark ở nhiều partition

Trong xử lý phân tán, một operator join/window cần xem xét **tiến độ các đầu vào liên quan**; nếu một partition còn dữ liệu cũ nhưng partition khác rất nhanh, lấy watermark lớn nhất có thể đóng cửa sổ quá sớm. Nhiều runtime chọn tiến độ bảo thủ dựa trên watermark của các partition đang hoạt động, có chính sách riêng cho partition **idle** để không chặn vô hạn. Không tự lấy `max(eventTimeSeen)` trên một worker làm “watermark toàn hệ thống” rồi loại mọi event cũ hơn nó.

### Event rất muộn không nhất thiết sai nghiệp vụ

Một event đến sau allowed lateness vẫn có thể là giao dịch thật. **TOO_LATE** nghĩa là “không còn được xử lý theo đường cập nhật cửa sổ thông thường” theo hợp đồng hiện hành, **không có nghĩa event sai hoặc được phép xóa dữ liệu khỏi sổ nghiệp vụ**. Hệ thống kế toán có thể cần bút toán điều chỉnh, báo cáo chạy lại hoặc kho raw-event để đối soát riêng.

## 7. Java 17: mô phỏng cửa sổ event-time có dedup và late update

Ví dụ sau là **bộ mô phỏng hữu hạn, đơn luồng**, cho phép caller đưa event và tiến watermark một cách tường minh. Nó dùng:

- `EventKey` để nhận diện cùng event và `BusinessPayload` để kiểm nội dung nghiệp vụ.
- `WindowKey` để nhóm theo **khách + mốc đầu cửa sổ**.
- `Math.addExact` để phát hiện overflow khi cộng tiền hoặc đếm.
- `WindowEmission` để công bố kết quả **INITIAL, UPDATE, FINAL** với phiên bản đầu ra tăng dần.
- `TOO_LATE` khi watermark đã đạt deadline dọn cửa sổ.

Code này **không triển khai broker, checkpoint, distributed keyed state hay watermark thực**; nó cho thấy thuật toán và các ranh giới mà một runtime streaming phải cung cấp.

### 7.1. Kiểu dữ liệu và trạng thái

```java
import java.time.Instant;

record PaymentEvent(
    String sourceId,
    String eventId,
    String customerId,
    long amountCents,
    Instant eventTime,
    String deliveryAttempt
) {}

record EventKey(String sourceId, String eventId) {}
record BusinessPayload(
    String customerId, long amountCents, Instant eventTime
) {}
record WindowKey(String customerId, Instant start) {}

enum EventDecision { ACCEPTED, REDELIVERY, IDENTITY_CONFLICT, TOO_LATE }
enum EmissionKind { INITIAL, UPDATE, FINAL }

record WindowEmission(
    WindowKey key,
    Instant end,
    long uniqueEvents,
    long totalCents,
    long outputVersion,
    EmissionKind kind
) {}
```

Ở ví dụ này, mỗi event là một khoản thanh toán **bất biến, append-only, bằng USD cent**. Mọi khoản tiền đều dương; một event không được đổi `eventTime` hay amount qua retry. Dữ liệu sửa đổi hoặc hoàn tiền phải được mô hình hóa thành event khác với cách tính bù trừ phù hợp, không ghi đè payload của cùng `eventId`.

### 7.2. Bộ tích lũy và quản lý watermark

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Objects;

final class EventTimePaymentWindows {
    private static final long WINDOW_SECONDS = 5L * 60L;

    private static final class Accumulator {
        long count;
        long totalCents;
        long outputVersion;
        boolean initialEmitted;
    }

    private final Duration allowedLateness;
    private Instant watermark = Instant.MIN;
    private final Map<EventKey, BusinessPayload> seen = new HashMap<>();
    private final Map<WindowKey, Accumulator> windows = new HashMap<>();
    private final List<WindowEmission> output = new ArrayList<>();

    EventTimePaymentWindows(Duration allowedLateness) {
        Objects.requireNonNull(allowedLateness, "allowedLateness");
        if (allowedLateness.isNegative()) {
            throw new IllegalArgumentException("Negative allowed lateness");
        }
        this.allowedLateness = allowedLateness;
    }

    private static void validate(PaymentEvent event) {
        if (event == null
                || event.sourceId() == null || event.sourceId().isBlank()
                || event.eventId() == null || event.eventId().isBlank()
                || event.customerId() == null || event.customerId().isBlank()
                || event.eventTime() == null
                || event.amountCents() <= 0) {
            throw new IllegalArgumentException("Invalid payment event");
        }
    }

    private static WindowKey windowFor(PaymentEvent event) {
        // floorDiv đúng cho cả timestamp trước Unix epoch.
        long epochSeconds = event.eventTime().getEpochSecond();
        long startSeconds = Math.floorDiv(
            epochSeconds, WINDOW_SECONDS
        ) * WINDOW_SECONDS;
        return new WindowKey(
            event.customerId(), Instant.ofEpochSecond(startSeconds)
        );
    }

    private static Instant endOf(WindowKey key) {
        return key.start().plusSeconds(WINDOW_SECONDS);
    }

    private void emit(
            WindowKey key, Accumulator a, EmissionKind kind) {
        long nextVersion = Math.addExact(a.outputVersion, 1L);
        output.add(new WindowEmission(
            key, endOf(key), a.count, a.totalCents,
            nextVersion, kind
        ));
        a.outputVersion = nextVersion;
    }

    EventDecision accept(PaymentEvent event) {
        validate(event);
        EventKey eventKey = new EventKey(
            event.sourceId(), event.eventId()
        );
        BusinessPayload payload = new BusinessPayload(
            event.customerId(), event.amountCents(), event.eventTime()
        );
        BusinessPayload previous = seen.get(eventKey);

        // Identity kiểm trước để cùng event được gửi lại không cộng lần nữa.
        if (previous != null) {
            return previous.equals(payload)
                ? EventDecision.REDELIVERY
                : EventDecision.IDENTITY_CONFLICT;
        }

        WindowKey key = windowFor(event);
        Instant deadline = endOf(key).plus(allowedLateness);
        if (!watermark.isBefore(deadline)) {
            // Không nhận vào window state đã đóng.
            return EventDecision.TOO_LATE;
        }

        Accumulator a = windows.get(key);
        if (a == null) {
            a = new Accumulator();
        }

        // Tính trước, chỉ đổi state khi các kiểm tra đều thành công.
        long nextCount = Math.addExact(a.count, 1L);
        long nextTotal = Math.addExact(
            a.totalCents, event.amountCents()
        );
        a.count = nextCount;
        a.totalCents = nextTotal;
        windows.put(key, a);
        seen.put(eventKey, payload);

        // Đã emit bản tạm? Sự kiện muộn hợp lệ tạo UPDATE.
        if (a.initialEmitted) {
            emit(key, a, EmissionKind.UPDATE);
        } else if (!watermark.isBefore(endOf(key))) {
            // Khóa/cửa sổ mới xuất hiện SAU trigger ban đầu,
            // nhưng còn trong allowed lateness: phát INITIAL ngay.
            emit(key, a, EmissionKind.INITIAL);
            a.initialEmitted = true;
        }
        return EventDecision.ACCEPTED;
    }

    void advanceWatermark(Instant nextWatermark) {
        Objects.requireNonNull(nextWatermark, "nextWatermark");
        if (nextWatermark.isBefore(watermark)) {
            throw new IllegalArgumentException("Watermark moved backwards");
        }
        watermark = nextWatermark;

        Iterator<Map.Entry<WindowKey, Accumulator>> it =
            windows.entrySet().iterator();
        while (it.hasNext()) {
            Map.Entry<WindowKey, Accumulator> entry = it.next();
            WindowKey key = entry.getKey();
            Accumulator a = entry.getValue();
            Instant end = endOf(key);
            Instant close = end.plus(allowedLateness);

            if (!watermark.isBefore(close)) {
                // Nếu nhảy watermark quá nhanh, chỉ phát FINAL.
                emit(key, a, EmissionKind.FINAL);
                it.remove();
            } else if (!watermark.isBefore(end) && !a.initialEmitted) {
                emit(key, a, EmissionKind.INITIAL);
                a.initialEmitted = true;
            }
        }
    }

    List<WindowEmission> emissions() {
        return List.copyOf(output);
    }
}
```

**Giải thích ranh giới quan trọng:**

1. `seen` được khóa bằng `(sourceId,eventId)`, không phải bằng amount hoặc customer. Bản gửi lại giống payload có quyết định `REDELIVERY`; cùng ID đổi nội dung là `IDENTITY_CONFLICT`.
2. `windowFor` đặt một event vào cửa sổ 5 phút dựa trên **eventTime**, không theo thời điểm gọi `accept`. `Math.floorDiv` tránh lỗi với các timestamp trước Unix epoch.
3. `watermark >= windowEnd + allowedLateness` được ví dụ coi là quá hạn. Bản mới đến sau đó không được tạo lại window vừa đóng.
4. Một event hợp lệ đến sau `INITIAL` tạo một bản `UPDATE`, **không** có nghĩa sinh thêm doanh thu. Nếu **một khóa mới** chỉ xuất hiện sau watermark đã qua `windowEnd` nhưng vẫn trước deadline đóng, ví dụ phát `INITIAL` ngay cho khóa đó; nó không chờ watermark phải tăng thêm một lần nữa. Sink cần thay thế giá trị của cùng `WindowKey` bằng phiên bản đầu ra mới hơn.
5. `FINAL` phát tổng chốt rồi xóa accumulator. `seen` **vẫn được giữ** trong mô phỏng để phân biệt replay sau khi cửa sổ đóng; production phải định nghĩa retention riêng.
6. Nếu watermark nhảy từ trước `windowEnd` đến sau `close`, ví dụ chỉ phát `FINAL`, không tạo bản `INITIAL` vô ích.

### 7.3. Chạy đúng bộ dữ liệu ở mục 4

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;

Instant t0 = Instant.parse("2026-11-29T10:00:00Z");
EventTimePaymentWindows processor =
    new EventTimePaymentWindows(Duration.ofMinutes(2));

PaymentEvent e01 = new PaymentEvent(
    "GW", "e01", "KH01", 1000L,
    t0.plusSeconds(60), "try-1"
);
PaymentEvent e02 = new PaymentEvent(
    "GW", "e02", "KH01", 2000L,
    t0.plusSeconds(240), "try-1"
);
PaymentEvent e02Retry = new PaymentEvent(
    "GW", "e02", "KH01", 2000L,
    t0.plusSeconds(240), "try-2"
);
PaymentEvent e03 = new PaymentEvent(
    "GW", "e03", "KH01", 2000L,
    t0.plusSeconds(240), "try-1"
);
PaymentEvent e04 = new PaymentEvent(
    "GW", "e04", "KH01", 3000L,
    t0.plusSeconds(180), "try-1"
);
PaymentEvent e05 = new PaymentEvent(
    "GW", "e05", "KH01", 4000L,
    t0.plusSeconds(120), "try-1"
);

EventDecision d1 = processor.accept(e01);      // ACCEPTED
EventDecision d2 = processor.accept(e02);      // ACCEPTED
EventDecision d3 = processor.accept(e02Retry); // REDELIVERY
EventDecision d4 = processor.accept(e03);      // ACCEPTED

processor.advanceWatermark(t0.plusSeconds(300)); // 10:05 UTC
// INITIAL: KH01, 3 events, 5000 cent, outputVersion=1

EventDecision d5 = processor.accept(e04);      // ACCEPTED
// UPDATE: KH01, 4 events, 8000 cent, outputVersion=2

processor.advanceWatermark(t0.plusSeconds(420)); // 10:07 UTC
// FINAL: KH01, 4 events, 8000 cent, outputVersion=3

EventDecision d6 = processor.accept(e05);      // TOO_LATE
List<WindowEmission> published = processor.emissions();
```

Danh sách kết quả:

| outputVersion | Loại | Window | uniqueEvents | totalCents |
|---:|---|---|---:|---:|
| 1 | INITIAL | KH01, 10:00–10:05 | 3 | 5000 |
| 2 | UPDATE | KH01, 10:00–10:05 | 4 | 8000 |
| 3 | FINAL | KH01, 10:00–10:05 | 4 | 8000 |

**Không cộng 5000 + 8000 + 8000 để tính doanh thu.** Ba hàng là **ba phiên bản công bố của cùng một kết quả cửa sổ**; trạng thái chốt là 8000 cent. Nếu sink append cả ba mà consumer tính `SUM(totalCents)`, báo cáo sẽ bị nhân sai.

### 7.4. Giới hạn của ví dụ

Ví dụ cố ý đơn giản để quan sát chính sách:

- `HashMap` và `ArrayList` chạy **một luồng, trong một JVM**, không durable; crash sẽ mất `seen`, window state và output chưa commit.
- `seen` và `output` **tăng không giới hạn** theo số event/cửa sổ. Production cần state TTL, backend có checkpoint, quota và sink bền; không sao chép nguyên mẫu này cho luồng vô hạn.
- Caller tự gọi `advanceWatermark`. Runtime thật phải xây watermark từ nhiều partition, xử lý partition idle, restore watermark/timer và chính sách lateness.
- Không có chống trùng **giữa hai producer cấp ID khác nhau cho cùng một thao tác nghiệp vụ**.
- Không có xử lý sai schema/amount ngoài việc từ chối input hoặc phát enum conflict; production cần kênh lỗi có lưu bền, metrics và quyền truy vết.
- Không có versioned update/delete hay retraction tiền cũ; đây là nguồn **append-only payment capture**.
- Không có giao dịch nguyên tử giữa state, offset và sink. Danh sách `emissions()` là output **trong RAM**; chưa chứng minh exactly-once end-to-end.
- `emit`/`advanceWatermark` chưa cung cấp cơ chế rollback nếu ghi output thật thất bại; production cần commit protocol và replay/idempotency.

## 8. Sai thứ tự về thời gian khác sai thứ tự về phiên bản

Đối với các event **append-only độc lập**, nếu phép cộng tiền dùng số nguyên chính xác và đã khử trùng, thứ tự nhận của những event hợp lệ **không đổi tổng cuối cùng** trong cùng một cửa sổ:

\[
1000+2000+3000=3000+1000+2000.
\]

Đây là tính giao hoán và kết hợp của phép cộng **trong miền không overflow**. Nhưng thứ tự vẫn ảnh hưởng **lúc nào phát output tạm**, **sự kiện có vượt allowed lateness không** và **khả năng sửa số liệu đã công bố**.

Đối với event **cập nhật trạng thái**, chỉ cộng mọi phiên bản lại thường sai. Ví dụ một đơn hàng:

```text
revision 1: UPSERT amount=1000
revision 2: UPSERT amount=1800
revision 3: UPSERT amount=2500
revision 4: DELETE
```

Nếu revision 3 đến trước revision 2, consumer phải biết payload có phải **full after-image** hay chỉ là delta:

| Kiểu change | Hướng xử lý sai thứ tự | Không được làm |
|---|---|---|
| **Full after-image** | Giữ phiên bản cao nhất theo `entityKey` và source revision; có thể bỏ stale update | Ghi đè revision 3 bằng revision 2 đến sau |
| **Delta/patch theo chuỗi** | Buffer/replay phần thiếu; chỉ áp dụng khi bảo đảm đúng predecessor hoặc toán tử đã chứng minh an toàn | Bỏ revision giữa rồi vẫn cộng/trừ như đủ dữ liệu |
| **DELETE có revision** | Giữ tombstone/fence để chặn UPSERT cũ hồi sinh | Xóa hết revision rồi nhận lại bản cũ như mới |
| **Cùng revision khác payload** | Gắn `CONFLICT`, so nguồn/transaction metadata | Tùy ý lấy bản đến cuối theo `receivedAt` |

**Tính chất đặc biệt:** phép cộng delta có tính giao hoán không làm nó **idempotent**. Nếu áp cùng `+100` hai lần vì replay, tổng vẫn tăng 200. Một chuỗi patch chứa `SET`, `MULTIPLY`, `DELETE` hoặc phép chuyển trạng thái khác thậm chí còn không giao hoán; phải có thứ tự source đáng tin.

### Version guard cho full after-image

Ý tưởng logic:

```text
key = (sourceId, entityId)
previous = state[key]  // gồm lastRevision và after-image/tombstone

if revision > previous.revision:
    apply new after-image/tombstone atomically
else if revision < previous.revision:
    mark STALE; không ghi lùi state
else if same changeId and same immutable payload:
    mark REDELIVERY
else:
    mark CONFLICT; không ghi đè im lặng
```

Trên nhiều worker, đoạn **đọc revision rồi ghi state** phải có ownership theo khóa hoặc thao tác so-sánh-và-ghi nguyên tử (CAS/conditional update). Hai worker đọc revision cũ rồi ghi `v3` và `v2` không đồng bộ có thể gây ghi lùi dù code có câu `if`.

### Đến trễ so với một báo cáo đã chốt

Một revision mới của đơn hàng có thể **sửa amount hoặc eventTime của tuần trước**. Nó không phải “stale revision” chỉ vì thuộc cửa sổ cũ: có thể là **correction hồi tố hợp lệ**. Nếu cửa sổ đã đóng, cần luồng historical correction/backfill hoặc bút toán bù trừ theo hợp đồng báo cáo. Watermark **không thay thế** kiểm revision; revision **không thay thế** chính sách chốt cửa sổ.

## 9. Sửa tổng theo nhóm/cửa sổ khi nhận update hoặc delete

Với dữ liệu biến đổi theo thực thể, một event `UPSERT` mới có thể thay thế contribution cũ. Nếu chỉ cộng after-image mới, tổng tăng sai.

Giả sử một order hiện có `amount=1000` cent trong cửa sổ A, phiên bản mới đổi `amount=1500` và `eventTime` chuyển sang cửa sổ B. Cần:

```text
Before: (order=O1, window=A, amount=1000)
After:  (order=O1, window=B, amount=1500)

aggregate[A] -= 1000
aggregate[B] += 1500
entityState[O1] = latest after-image + revision
```

Nếu cả before và after đều ở cùng nhóm, delta là `+500`. Với DELETE, chỉ rút đóng góp cũ và lưu tombstone/version. Nếu một bản update đến trễ nhưng vẫn là revision mới, có thể phải cập nhật một cửa sổ đã phát; nếu vượt thời hạn sửa tự động, chuyển sang correction path theo policy.

Điều kiện để tính bù trừ đúng:

1. Có **before-image** hoặc state đủ để suy ra giá trị, nhóm và cửa sổ cũ.
2. Chỉ thực thi revision mới **một lần**, có kiểm conflict/replay.
3. Cập nhật entity state và nhiều aggregate liên quan **nguyên tử**, hoặc dùng changelog/transaction/outbox cùng khả năng khôi phục.
4. Sink có thể **UPSERT/retract** output theo `(groupKey,windowStart,windowEnd)` và version, không append các bản tổng thay thế nhau như giao dịch độc lập.
5. Có đường tái tính/đối soát nếu state cũ bị evict hoặc phiên bản tham chiếu làm thay đổi cách phân nhóm.

Không dùng `SUM(DISTINCT amount)` để chữa replay hoặc join fan-out: hai sự kiện độc lập có thể cùng amount. Cần phân biệt **event identity**, **entity version** và **grain của kết quả**.

## 10. State retention: dedup và window cần thời hạn riêng

State là chi phí lớn của hệ streaming. Tuy nhiên, một TTL không đủ cho mọi công đoạn:

| Loại state | Giữ để làm gì? | Cơ sở quyết định thời hạn |
|---|---|---|
| **Seen-event IDs** | Không tính lại bản gửi lại | Retention log, retry producer, outage, replay/backfill, sink idempotency |
| **Window accumulator** | Tổng hợp và cập nhật late event | `windowEnd`, allowed lateness và chính sách watermark |
| **Join pending** | Đợi match từ phía còn lại | Interval/window join, watermark cả hai phía, retention |
| **Latest entity version/tombstone** | Ngăn cập nhật cũ ghi đè hoặc hồi sinh entity | Vòng đời entity, replay horizon, backfill và version fence |
| **Sink output version** | Chặn append hoặc overwrite bằng kết quả cũ | Thời gian cần replay/correction và mức bền của sink |

**Logical expiration** có thể xảy ra trước **physical cleanup**. Một entry đã hết hạn không còn được dùng cho logic dù bytes còn trong backend đến kỳ compaction/sweep. Ngược lại, xóa marker dedup quá sớm có thể biến bản gửi lại thành sự kiện mới.

### Sai lầm với TTL tính theo thời gian xử lý

Giữ `seen IDs` trong 10 phút từ lần đầu nhận không đồng nghĩa bảo vệ được cửa sổ event-time có allowed lateness 10 phút nếu nguồn có thể retry hoặc replay sau vài giờ. Một event lúc 10:01 đến lúc 10:20 có thể được giao lại lúc 11:00. Tùy nghiệp vụ, window đã đóng nhưng sink vẫn cần idempotency để bảo vệ tác động bền vững.

Đối với session window, sự kiện đến muộn có thể **nối hai session** trước đó, đòi cập nhật/retraction; với sliding window một event có thể thuộc **nhiều cửa sổ**; với interval join cần giữ cả hai phía đến khi chắc không còn match hợp lệ. Không lấy thời hạn session/cache đơn giản áp chung cho mọi state.

### Checkpoint và restore

Khi restore, state window/dedup, source offsets, watermark/timers và output tiến độ phải tương thích trong phạm vi checkpoint. Nếu đã ghi sink nhưng chưa checkpoint, replay có thể phát lại INITIAL/UPDATE/FINAL; sink phải idempotent theo khóa window và output version hoặc giao thức transaction tương ứng. Nếu restore làm mất seen-key, một event cũ có thể được đếm lại.

**Checkpoint không tự tạo exactly-once end-to-end.** Phạm vi bảo đảm còn phụ thuộc sink, các side effect bên ngoài và cách xử lý commit outcome không rõ.

## 11. Join luồng đến sai thứ tự và sự kiện không có đối tác

Một phép **stream–stream join** có thể giữ dữ liệu ở cả hai phía vì event bên phải đến trước event bên trái hoặc ngược lại.

```text
Payment event: orderId=O7, eventTime=10:03, đến lúc 10:04
Order event:   orderId=O7, eventTime=10:02, đến lúc 10:07
```

Nếu cần join payment–order trong khoảng event-time cho phép, việc order tới lúc 10:07 **không có nghĩa** nó không thể ghép: quyết định phải dựa trên **event-time interval**, watermark, allowed lateness và state retention. Không dùng quy tắc “phía nào đến trước thì không match” trừ khi đó là hợp đồng nghiệp vụ.

Đối với **outer join**, một kết quả left với phần right `null` có thể là **kết quả tạm**, nếu phía right vẫn còn được phép đến. Khi match xuất hiện sau, downstream có thể cần **UPDATE/retraction** hoặc chỉ phát kết quả cuối khi hết hạn chờ. Việc công bố “unmatched” quá sớm có thể làm sai KPI.

### Rủi ro fan-out

Nếu một key có `L(k)` bản ghi trái và `R(k)` bản ghi phải, equality join không có giới hạn bổ sung có thể tạo `L(k)×R(k)` cặp. Replay ở một phía hoặc giữ nhiều phiên bản tham chiếu trong state có thể **nhân số dòng kết quả**. Cần:

- Dedup theo identity trước join khi hợp đồng yêu cầu.
- Định nghĩa join 1:1, N:1 hay N:M; không mặc định mỗi key chỉ có một match.
- Nếu là temporal/as-of join, chọn **phiên bản có hiệu lực tại eventTime**, tránh join với mọi revision.
- Giới hạn pending join, bytes và output in-flight; backpressure khi fan-out tăng.
- Đối soát `matchedEvents`, `unmatchedEvents`, `multiMatchedEvents` và số output theo grain.

**Watermark không bảo đảm uniqueness của bảng tham chiếu**; đó là một ràng buộc dữ liệu khác phải kiểm riêng.

## 12. Tổ chức pipeline streaming để xử lý lỗi rõ ràng

Một sơ đồ logic:

```text
SOURCE / BROKER
   |
   v
[parse + validate schema, ID, units, eventTime]
   | invalid
   +------------------------------> QUARANTINE / METRICS
   |
   v
[normalize keys, currency, timestamps]
   |
   v
[dedup by sourceId + eventId]
   | duplicate                | same ID, different payload
   +-> replay metrics         +-> IDENTITY_CONFLICT / quarantine
   |
   v
[event-time window / keyed state / join]
   | too-late                   | state/capacity error
   +-> reconciliation path     +-> bounded retry/fail
   |
   v
[aggregate / revisions / output updates]
   |
   v
[idempotent / transactional sink]
   |
   v
[checkpoint state + source progress theo runtime]
```

Sơ đồ là **thứ tự khái niệm**: runtime cụ thể có thể phối hợp snapshot, checkpoint và sink commit khác nhau. Không mặc định mọi event đều phải được dedup bằng một state global ở trước mọi stage; phạm vi identity có thể là theo partition, tenant hoặc loại event, và changelog có thể cần **version guard** thay vì loại mọi bản sau cùng `entityId`.

### Kênh lỗi không phải nơi để âm thầm mất dữ liệu

| Nhánh | Thông tin tối thiểu nên ghi | Hành động |
|---|---|---|
| `INVALID_SCHEMA` | Source, vị trí, loại lỗi, schema version | Quarantine, kiểm producer; không retry vô hạn dữ liệu chắc chắn sai |
| `REDELIVERY` | Event key và lần nhận (metric không lộ PII) | Không áp tác động lần nữa |
| `IDENTITY_CONFLICT` | Event key, tham chiếu payload gốc/mới, checksum/version | Báo lỗi contract; không tự lấy bản cuối |
| `TOO_LATE` | Event-time, window, watermark, lateness policy | Reconcile/backfill hoặc loại có ghi nhận theo hợp đồng |
| `STALE_REVISION` | Entity key và revision cũ/mới | Không ghi đè state; audit nếu cần |
| `MISSING_REVISION` | Gap được xác nhận theo contract | Buffer/replay/truy xuất snapshot phù hợp |
| `CAPACITY_EXCEEDED` | Operator, quota, pending age/bytes | Backpressure, spill hoặc fail an toàn |
| `SINK_UNKNOWN_COMMIT` | Stable output key, request/commit reference | Query trạng thái hoặc retry idempotent |

Quarantine/dedup metrics phải được xử lý theo chính sách bảo mật; không đưa từng `eventId` hay `customerId` vào metric label có cardinality rất lớn, và không log toàn bộ payload nhạy cảm không cần thiết.

## 13. Output thay đổi theo thời gian: dùng khóa và phiên bản để UPSERT

Trong ví dụ cửa sổ, ba bản công bố INITIAL, UPDATE, FINAL đều thuộc **một** `WindowKey`. Sink cần hiểu chúng là **các phiên bản của cùng giá trị**, không phải ba sự kiện thanh toán:

```text
sink key = (customerId, windowStart, windowEnd)
v1 INITIAL: count=3, total=5000
v2 UPDATE:  count=4, total=8000
v3 FINAL:   count=4, total=8000

Consumer nên thấy trạng thái cuối: count=4, total=8000.
```

Với một kho có conditional upsert, nguyên tắc:

```text
if incoming.outputVersion > stored.outputVersion:
    replace stored value
else if same version and exactly same payload:
    recognize retry
else if same version but different payload:
    conflict
else:
    ignore stale output
```

**Version đầu ra phải ổn định qua replay/restore hoặc được cấp theo giao thức có thứ tự bền.** Trong bộ mô phỏng RAM, `outputVersion` tăng theo số lần emit; nếu crash rồi chạy lại từ state khác, dãy version có thể không đồng nhất. Production cần checkpoint emission sequence cùng state, hoặc dùng một ID/version phát kết quả ổn định từ runtime/sink. Không dùng `System.currentTimeMillis()` hay UUID ngẫu nhiên ở mỗi lần retry làm cách duy nhất để quyết định bản nào mới.

Đối với sink chỉ hỗ trợ **append**, có thể phát changelog với các thao tác `INSERT/UPDATE_BEFORE/UPDATE_AFTER/DELETE` hoặc correction events theo hợp đồng; consumer phải áp dụng chúng đúng cách. Nếu chỉ append giá trị tổng tạm mà không có dấu version/retraction, downstream `SUM` có nguy cơ nhân kết quả.

### Khi nào được phát FINAL?

FINAL ở đây chỉ có nghĩa **đóng theo allowed-lateness policy của luồng thông thường**. Một correction được xác nhận sau hạn có thể vẫn đòi cập nhật báo cáo lịch sử hoặc phát một bút toán điều chỉnh riêng. Đừng gán “không bao giờ thay đổi nữa” nếu hợp đồng nguồn cho phép backfill hoặc sửa hồi tố.

## 14. Backpressure, state quota và xử lý phân tán

Một giải pháp đúng trên vài sự kiện thử nghiệm vẫn có thể thất bại khi:

- Sự kiện đến trễ dồn dập khiến nhiều cửa sổ phải giữ state lâu.
- Một `customerId` nóng nhận hàng chục nghìn event/giây.
- Một partition chậm làm tiến độ watermark toàn operator bị giữ lại.
- Sink nhận không kịp các bản `UPDATE`/retraction.
- Pending join hoặc buffer gap revision tăng vô hạn.

Nên đặt quota theo **số khóa, số bản ghi, bytes, tuổi pending và số output đang bay**, đồng thời có backpressure. Không chọn xóa ngẫu nhiên seen-key hoặc window accumulator để giảm RAM nếu hành động đó làm sai tổng/dedup.

### Các chiến lược theo mô hình xử lý

| Mô hình | Chiến lược phù hợp | Điều phải bảo vệ |
|---|---|---|
| **Batch hữu hạn** | Sort theo event-time/revision, hash partition, external sort, group/merge | Snapshot cố định, dedup đúng identity, replay nhất quán |
| **Streaming liên tục** | Keyed state, timers, watermark, allowed lateness, checkpoint | Late updates, source replay, TTL và sink idempotent |
| **Phân tán** | Partition theo event/entity key, state ownership và rescale | Cùng key đến đúng owner, consistent version và không có race |

Sắp xếp toàn bộ dữ liệu bằng `stream.sorted(...)` trong một batch hữu hạn có thể giúp kiểm logic; nhưng **không phải giải pháp tổng quát cho luồng vô hạn** vì không có điểm kết thúc để biết đã đủ event. Trong streaming, phải xác định thứ tự **trong phạm vi khóa/cửa sổ** và mức trễ được hỗ trợ.

### Phân tán và thứ tự per-key

Một nguyên tắc tốt là partition các change cùng `entityId` vào cùng keyed state owner, hoặc ghi qua kho có version compare-and-set nguyên tử. Tuy nhiên, nếu các event của cùng key đã nằm trên nhiều nguồn/partition độc lập, routing lại chỉ đảm bảo chúng **gặp cùng state**, không tự phục hồi thứ tự nghiệp vụ; vẫn cần `revision` hoặc log position đáng tin.

Khi rescale 4 lên 8 worker, state `seen`, window accumulators, timers và positions phải chuyển theo mapping mới. Nếu chỉ khởi tạo map rỗng rồi xử lý tiếp, bản gửi lại có thể bị coi là sự kiện mới, và các cửa sổ đang mở có thể mất đóng góp. Checkpoint/restore cần gắn state, nguồn và phiên bản schema phù hợp.

### Tài nguyên và tính đúng

Giảm TTL để tiết kiệm bộ nhớ có thể dẫn tới duplicate hoặc late-event bị xử lý sai; kéo dài TTL quá mức có thể làm backend đầy và checkpoint chậm. Cần dự báo state theo cardinality/key/window và retention, đo thực tế memory/state bytes và có hành vi rõ ràng khi đạt quota: backpressure, spill, chuyển xử lý bền vững hoặc fail an toàn.

## 15. Kiểm thử lỗi ở từng ranh giới

Kiểm thử ba hiện tượng phải **kết hợp**, không chỉ kiểm từng trường hợp đơn lẻ.

| Ca kiểm thử | Đầu vào/điều kiện | Kết quả phải đúng |
|---|---|---|
| Gửi lại cùng event | Cùng `sourceId,eventId` và payload, khác attempt | Đóng góp một lần; lần sau `REDELIVERY` |
| Nội dung giống, ID khác | Hai event cùng tiền và thời điểm, ID riêng | Cả hai được giữ |
| Cùng ID, payload khác | Thay amount/eventTime nhưng giữ eventId | `IDENTITY_CONFLICT`, không âm thầm cộng/ghi đè |
| Timestamp sai thứ tự | Event 10:04 đến trước event 10:01, còn hạn | Cùng tổng cuối cho phép cộng append-only |
| Sát ranh giới cửa sổ | Event đúng 10:05:00 | Vào cửa sổ kế tiếp theo `[start,end)` |
| Watermark chạm window end | Watermark = 10:05 | Phát INITIAL theo quy tắc ví dụ |
| Late nhưng còn hạn | Event 10:03 sau watermark 10:05, trước 10:07 | Nhận và phát UPDATE |
| Quá hạn | Event 10:02 sau watermark 10:07 | `TOO_LATE`; không tạo lại cửa sổ cũ |
| Watermark nhảy xa | Từ trước end đến sau close | FINAL trực tiếp, không nhân output |
| Watermark lùi | Gửi watermark nhỏ hơn watermark cũ | Bị từ chối |
| Cùng source event ở partition khác | Replay sau repartition/rescale | Dedup state vẫn phân biệt theo identity |
| UPSERT sai thứ tự | v3 tới trước v2 | Full after-image không bị v2 ghi lùi |
| Delta thiếu phiên bản | Nhận v1 rồi v3 thiếu v2 | Buffer/reconcile, không áp patch tùy ý |
| DELETE đến muộn | DELETE revision 4 sau UPSERT revision 5 | Không xóa nhầm entity mới hơn |
| Sửa khóa nhóm/cửa sổ | Update amount/time/customer | Trừ đóng góp cũ, cộng mới; báo cáo được sửa |
| Sink commit rồi crash | Output đã ghi, checkpoint chưa cập nhật | Replay không nhân tác động |
| State TTL hết trước replay | Event cũ được gửi lại sau expiration | Hành vi theo phạm vi retention; sink vẫn có bảo vệ nếu cam kết |
| Join nhiều bản tham chiếu | Một event ghép nhiều dòng | Kiểm fan-out, cardinality và grain |
| Dữ liệu rất lớn | Nhiều key, watermark chậm, sink nghẽn | Backpressure/quota, không drop âm thầm |

### Kiểm tra trực tiếp bộ mô phỏng Java

Sử dụng các biến ở mục 7.3:

```java
if (d1 != EventDecision.ACCEPTED
        || d2 != EventDecision.ACCEPTED
        || d3 != EventDecision.REDELIVERY
        || d4 != EventDecision.ACCEPTED
        || d5 != EventDecision.ACCEPTED
        || d6 != EventDecision.TOO_LATE) {
    throw new AssertionError("Wrong event classification");
}

List<WindowEmission> result = processor.emissions();
if (result.size() != 3
        || result.get(0).kind() != EmissionKind.INITIAL
        || result.get(0).totalCents() != 5000L
        || result.get(0).uniqueEvents() != 3L
        || result.get(1).kind() != EmissionKind.UPDATE
        || result.get(1).totalCents() != 8000L
        || result.get(2).kind() != EmissionKind.FINAL
        || result.get(2).totalCents() != 8000L
        || result.get(2).outputVersion() != 3L) {
    throw new AssertionError("Incorrect event-time window results");
}

PaymentEvent conflictingE02 = new PaymentEvent(
    "GW", "e02", "KH01", 2500L,
    t0.plusSeconds(240), "try-conflict"
);
if (processor.accept(conflictingE02)
        != EventDecision.IDENTITY_CONFLICT) {
    throw new AssertionError("Same ID with changed payload must conflict");
}

// Một khách mới xuất hiện muộn sau trigger window end:
// vẫn cần INITIAL ngay nếu chưa quá allowed lateness.
EventTimePaymentWindows lateFirst =
    new EventTimePaymentWindows(Duration.ofMinutes(2));
lateFirst.advanceWatermark(t0.plusSeconds(300));
EventDecision firstArrival = lateFirst.accept(new PaymentEvent(
    "GW", "e99", "KH02", 900L,
    t0.plusSeconds(180), "try-1"
));
if (firstArrival != EventDecision.ACCEPTED
        || lateFirst.emissions().size() != 1
        || lateFirst.emissions().get(0).kind() != EmissionKind.INITIAL) {
    throw new AssertionError("Late first event did not emit");
}
```

**Test này chỉ kiểm thuật toán trong một JVM.** Để kiểm production, cần thử stop/restart giữa sink commit và checkpoint, chuyển state khi rescale, partition chậm, thay đổi watermark tại biên, giới hạn TTL, kết quả quá muộn sang side output bền, và so snapshot cuối với một bản tính lại từ event log đã chốt.

### Kiểm thử thay đổi thứ tự arrival

Với tập append-only hữu hạn không có late cutoff và không trùng identity, hoán vị thứ tự nhận phải cho **cùng kết quả cuối** sau khi chốt. Nhưng nếu chủ động thay **vị trí advanceWatermark** giữa các lần nhận, một event có thể chuyển từ ACCEPTED thành TOO_LATE theo hợp đồng runtime. Do đó:

- Kiểm thử tính giao hoán của aggregate trên **cùng tập event hợp lệ**.
- Kiểm thử riêng **chính sách lateness** trên tiến trình watermark/cửa sổ đã công bố.
- Không đòi “mọi cách đảo arrival đều có cùng kết quả” khi cách đảo làm thay đổi thời điểm đóng nhận dữ liệu.

## 16. Metrics và đối soát để biết kết quả có đáng tin

Nên ghi metric theo stage, source và loại lỗi:

| Metric | Cách diễn giải |
|---|---|
| `delivery_attempts` | Số lượt nhận, bao gồm retry/replay |
| `first_seen_events` | Số event identity lần đầu được chấp nhận trong phạm vi state |
| `redelivery_attempts` | Lượt nhận trùng ID/payload |
| `identity_conflicts` | Cùng ID nhưng payload nghiệp vụ khác |
| `too_late_events` | Event đến sau hạn cập nhật cửa sổ theo policy |
| `invalid_events` | Lỗi schema, khóa, đơn vị, thời gian |
| `watermark_lag` / `idle_partitions` | Tiến độ event-time và partition chặn tiến độ |
| `window_open_count` / `window_finalized_count` | Vòng đời window state |
| `late_update_emissions` | Số bản cập nhật output do dữ liệu muộn |
| `dedup_state_entries` / `state_evictions` | Áp lực bộ nhớ và phạm vi bảo vệ replay |
| `stale_revisions` / `revision_conflicts` | Sai thứ tự và xung đột changelog |
| `sink_retries` / `unknown_commit_outcomes` | Rủi ro output trùng hoặc thiếu |
| `checkpoint_duration` / `restore_failures` | Khả năng phục hồi pipeline |
| `backpressure_time` / `pending_bytes` | Tài nguyên, nghẽn tải và nguy cơ overflow |

Trong một tập đầu vào hữu hạn mà mọi lượt nhận được phân loại vào **đúng một nhánh**, có thể đối soát:

\[
\text{deliveryAttempts}=
\text{acceptedAttempts}+
\text{redeliveryAttempts}+
\text{conflictAttempts}+
\text{tooLateAttempts}+
\text{invalidAttempts}.
\]

Phương trình chỉ đúng khi các nhánh **rời nhau theo chính sách phân loại** và cùng phạm vi/cutoff. Trong code mẫu, identity được kiểm **trước** lateness nên một bản gửi lại đến sau deadline được ghi là `REDELIVERY`; nó không đồng thời được tính vào `TOO_LATE`. Nếu muốn đo số “bản gửi lại cũng đến quá hạn”, đó là **metric chồng lấn**, không cộng nó như một nhánh độc lập vào phương trình.

### Cần phân biệt kết quả đã phát và giá trị cuối

Nếu một cửa sổ phát INITIAL, UPDATE và FINAL, `output_messages=3` nhưng **số cửa sổ logic chỉ là 1**. Tính KPI dựa trên trạng thái mới nhất có version hoặc changelog đúng quy tắc; không cộng số thông điệp output thành số lần giao dịch. Có thể lưu `snapshotId`, watermark/cutoff, schema version và chính sách lateness để tái lập và đối soát.

## 17. Checklist thiết kế trước khi triển khai

1. **Danh tính event** là gì? Khóa có bao gồm namespace/source/tenant không? Producer có giữ nguyên ID khi retry không?
2. **Payload bất biến hay event cập nhật trạng thái?** Nếu có revision/DELETE, thứ tự nguồn và chính sách conflict đã rõ chưa?
3. **Event time** được lấy từ đâu, timezone/độ phân giải thế nào, có thể sửa hồi tố không?
4. **Watermark** được xác định theo partition nào? Có idle partition và điều kiện tiến độ đúng với nguồn không?
5. **Window** dùng loại tumbling/sliding/session nào, khoảng `[start,end)` và allowed lateness cụ thể ra sao?
6. **TOO_LATE** là không nhận vào cửa sổ thường hay không bao giờ được sửa báo cáo? Có side output/backfill/correction path không?
7. **Dedup TTL** có đủ cho retry, restore, log retention và backfill không? Sink có idempotency bền nếu marker hết hạn không?
8. **Mọi update/retraction** có khóa output và version ổn định để consumer không cộng nhiều lần các bản tổng không?
9. **Change out-of-order** có full after-image hay delta/patch? Có thể bỏ gap hay phải buffer/reconcile?
10. **Join** có yêu cầu state hai phía, temporal version, fan-out và thời hạn match rõ ràng không?
11. **Checkpoint** có lưu state, offsets, timers/watermark và phối hợp sink theo mức bảo đảm đã công bố không?
12. **Phân tán** có ownership theo key, rescale, conditional write/fencing và cùng schema/normalization trên mọi worker không?
13. **Tài nguyên** có quota theo key/bytes/age/in-flight và cơ chế backpressure/retry có giới hạn không?
14. **Đối soát** có cùng cutoff, event identity, đơn vị và các nhánh lỗi được ghi nhận không?
15. **Kiểm thử** đã có replay, out-of-order, đúng biên window, late sau finalize, crash, rescale và xung đột payload/version chưa?

**Kết luận:** để xử lý sự kiện lặp, đến trễ hoặc sai thứ tự, pipeline cần **ba lớp quy tắc đồng thời**: khóa định danh và idempotency để không áp cùng sự kiện hai lần; event-time, watermark và allowed lateness để quyết định khi nào một đóng góp còn được nhận vào cửa sổ; revision và state transition để không ghi lùi các thay đổi nghiệp vụ. Khi kết hợp chúng với output versioned upsert, checkpoint, state retention, backpressure và kiểm thử tại các ranh giới, hệ thống DATA_PROCESSING có thể tổng hợp và làm giàu dữ liệu streaming mà vẫn truy vết, đối soát và phục hồi được sau lỗi.
