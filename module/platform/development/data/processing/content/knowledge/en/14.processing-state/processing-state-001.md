# Phân biệt công đoạn không trạng thái với công đoạn có trạng thái

> **Chương:** Trạng thái xử lý  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **công đoạn không trạng thái (stateless)** và **công đoạn có trạng thái (stateful)** dựa trên việc xử lý một bản ghi có phải phụ thuộc dữ liệu được ghi nhớ từ những bản ghi khác hay không.
2. Nhận diện trạng thái trong các phép **filter, map, normalize, deduplication, group-by, rolling aggregation, sort, Top-K, window và join**; tránh kết luận chỉ từ tên API.
3. Xác định **đơn vị trạng thái**, **khóa trạng thái**, **phạm vi thời gian**, **cách cập nhật** và **điều kiện xóa trạng thái** trước khi thiết kế pipeline.
4. Dùng **Java 17, Collections và Stream API** minh họa chuỗi bước chuẩn hóa không trạng thái rồi loại trùng và tính tổng có trạng thái.
5. Giải thích tại sao **checkpoint, replay, offset, idempotency và sink** phải phối hợp để bảo đảm kết quả đúng qua lỗi và khởi động lại.
6. Phân tích giới hạn **bộ nhớ, số khóa, cửa sổ đang mở, backpressure và phân vùng** trong batch, micro-batch, streaming và xử lý phân tán.
7. Thiết kế phép kiểm thử cho **dữ liệu trùng, không theo thứ tự, đến muộn, cập nhật, lỗi giữa chừng** và khôi phục trạng thái.

## 2. Tình huống: cùng một pipeline nhưng không phải mọi bước đều như nhau

Giả sử pipeline nhận sự kiện thanh toán có các trường:

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `eventId` | Định danh ổn định cho sự kiện, có thể dùng để phát hiện gửi lại | EVT-01 |
| `eventType` | Loại sự kiện nghiệp vụ | CAPTURED, FAILED |
| `accountId` | Tài khoản liên quan | A |
| `occurredAt` | Thời điểm nghiệp vụ xảy ra, có offset | 2026-11-29T10:00:05Z |
| `amountVnd` | Số tiền nguyên VND theo hợp đồng | 100000 |
| `currency` | Đơn vị tiền của bản ghi | VND |

Yêu cầu là lọc các khoản đã **thu thành công (CAPTURED)**, chống cộng trùng khi một `eventId` được phát lại và tính tổng số tiền theo **(tài khoản, phút phát sinh theo UTC)**.

Một pipeline khái niệm:

~~~mermaid
flowchart LR
    S["Sự kiện nguồn"] --> P["Parse + validate"]
    P --> N["Normalize kiểu/giờ/đơn vị"]
    N --> F["Filter CAPTURED"]
    F --> D["Dedup theo eventId"]
    D --> G["Group-by accountId + phút"]
    G --> A["Update count và sum"]
    A --> O["Sink có khóa và phiên bản"]
    P --> Q["Nhánh lỗi dữ liệu"]
    D -. "Trạng thái ID đã xử lý" .- K["Dedup state"]
    G -. "Trạng thái từng nhóm" .- T["Keyed aggregate state"]
~~~

Các bước **parse, validate, normalize, filter** có thể được thiết kế không trạng thái: khi nhận một bản ghi, chúng chỉ cần trường của bản ghi đó cùng một hợp đồng cố định.

Ngược lại:

- Để biết `EVT-01` đã được thấy hay chưa, bước **dedup** cần nhớ ID hoặc truy vấn nguồn trạng thái ngoài.
- Để cộng khoản thu mới vào tổng tài khoản A trong phút 10:00, bước **aggregate** cần tổng trước đó của đúng khóa nhóm.
- Để chốt một cửa sổ 1 phút, bộ xử lý cần biết cửa sổ nào đang mở, tiến triển **event time** và chính sách sự kiện đến muộn.

Như vậy cùng một pipeline có thể chứa **cả stateless và stateful stages**. Không nên gọi toàn bộ pipeline “không trạng thái” chỉ vì phần lớn phép `map` và `filter` chạy từng bản ghi.

## 3. Định nghĩa cốt lõi

### 3.1. Công đoạn không trạng thái

Một công đoạn **không trạng thái** có thể xử lý bản ghi `r` mà **không cần nhớ kết quả xử lý các bản ghi khác**. Với cấu hình/hợp đồng đã cố định, phép biến đổi có thể biểu diễn:

\[
y=f(r,c),
\]

trong đó `c` là cấu hình cố định của lần xử lý, không phải một bộ tích lũy đang thay đổi theo sự kiện.

Ví dụ:

- `trim` một tên được hợp đồng cho phép chuẩn hóa.
- Chuyển timestamp có offset sang `Instant`.
- Kiểm tra `amountVnd >= 0` và `currency == "VND"`.
- Chọn một số trường theo allowlist và đổi tên.
- Lọc các sự kiện có `eventType == CAPTURED`.
- Tính `lineTotal = unitPrice * quantity` cho **một** dòng, với kiểm tra overflow và cùng đơn vị.

Một đặc điểm thực tế: **nếu thay đổi thứ tự các bản ghi, đầu ra tương ứng của từng bản ghi không đổi**, miễn là cấu hình cố định và bản ghi có đủ dữ liệu. Tuy nhiên, thứ tự **xuất** các kết quả có thể vẫn phản ánh thứ tự đầu vào; đây không phải là trạng thái nghiệp vụ được duy trì qua các bản ghi.

**Không trạng thái không có nghĩa không dùng bộ nhớ.** Parser có biến cục bộ và buffer; hàm `map` cấp phát object; sink có output buffer. Điều cốt lõi là **không lưu thông tin nghiệp vụ tích lũy từ bản ghi trước để quyết định bản ghi sau**.

### 3.2. Công đoạn có trạng thái

Một công đoạn **có trạng thái** giữ hoặc truy vấn một tập thông tin thay đổi qua các bản ghi. Có thể mô tả:

\[
(s_{t+1},o_t)=g(s_t,r_t),
\]

trong đó:

- \(s_t\): trạng thái ngay trước bản ghi thứ \(t\).
- \(r_t\): bản ghi đang xử lý.
- \(s_{t+1}\): trạng thái mới sau khi áp dụng bản ghi.
- \(o_t\): đầu ra, có thể là bản cập nhật, kết quả cuối hoặc **không có đầu ra ngay**.

Ví dụ tính tổng:

~~~text
state[(A, 10:00)] = (count=2, sum=150000)
Nhận EVT-05: A, 10:00, amount=30000
state[(A, 10:00)] = (count=3, sum=180000)
~~~

Không thể tính ra **180000** chỉ từ `EVT-05` mà không biết tổng của nhóm trước đó. Trạng thái có thể nằm trong **`HashMap`, heap, bộ đệm của thuật toán, database, key-value state store hoặc hệ thống lưu trữ từ xa**.

**Có trạng thái không đồng nghĩa bắt buộc lưu toàn bộ dữ liệu gốc.** Để tính count/sum, mỗi nhóm có thể chỉ giữ hai số. Để loại trùng chính xác toàn lịch sử, lại cần nhớ các ID đã thấy hoặc sử dụng kho trạng thái bền vững thích hợp.

### 3.3. “Có trạng thái” không đồng nghĩa “có tác dụng phụ”

Một hàm ghi log, gọi HTTP API hoặc cập nhật metric là **có tác dụng phụ (side effect)**, nhưng không vì thế mà tự động là **tổng hợp có trạng thái theo khóa**. Ngược lại, `sorted()` trong Stream API có thể là phép **trung gian có trạng thái** dù không tác động tới dịch vụ ngoài.

Cần phân biệt ba góc nhìn:

| Góc nhìn | Câu hỏi |
| --- | --- |
| **Logic nghiệp vụ** | Kết quả của bản ghi hiện tại có cần thông tin từ các bản ghi trước không? |
| **Cài đặt thuật toán** | Phép xử lý có giữ buffer, tập khóa, heap/queue hoặc trạng thái sắp xếp không? |
| **Tác dụng phụ/hệ thống ngoài** | Có đọc hoặc cập nhật database, cache, log, sink hoặc cấu hình động không? |

Ví dụ một bước `map(order -> lookupCustomer(order.customerId()))` trông giống phép theo từng bản ghi, nhưng nếu `lookupCustomer` truy vấn bảng **thay đổi theo thời gian**, kết quả phụ thuộc **trạng thái bên ngoài**. Muốn lặp lại chính xác, phải chốt **snapshot/phiên bản dữ liệu tham chiếu** hoặc chấp nhận chính sách lookup latest đã công bố.

## 4. Nhận diện công đoạn qua các phép xử lý quen thuộc

| Phép xử lý | Thường là | Phần cần giữ/tra cứu | Điều kiện cần lưu ý |
| --- | --- | --- | --- |
| Parse một bản ghi | Không trạng thái | Chỉ bản ghi và parser buffer | Giới hạn kích thước record; decoder có thể có cấu hình |
| `map`, projection, đổi tên | Không trạng thái | Đầu vào hiện tại | Không tự đọc cache thay đổi hoặc lưu lịch sử |
| `filter` theo trường của bản ghi | Không trạng thái | Một predicate cố định | Nếu predicate phụ thuộc quota/rule cập nhật thì cần xét trạng thái |
| `flatMap` cho mảng con của một bản ghi | Thường không trạng thái theo nghiệp vụ | Dữ liệu con của bản ghi | Có thể nhân số hàng; không mặc nhiên giữ cả luồng |
| `distinct` chính xác | Có trạng thái | Tập giá trị đã thấy | Cardinality lớn làm state lớn |
| Dedup theo `eventId` | Có trạng thái | ID/payload/phiên bản đã xử lý | Định nghĩa horizon và xử lý ID xung đột |
| `sorted` toàn tập | Có trạng thái | Buffer/run sắp xếp | Có thể cần external sort khi vượt RAM |
| `groupingBy(key, toList())` | Có trạng thái | Map khóa → danh sách bản ghi | Có thể giữ toàn bộ các hàng |
| `groupingBy(key, counting())` | Có trạng thái | Map khóa → bộ đếm | Bộ nhớ vẫn tăng theo số khóa |
| `reduce` tính tổng toàn tập | Có một accumulator | Một giá trị tổng | Dù nhỏ, tổng vẫn phụ thuộc các hàng trước |
| Top-K exact | Có trạng thái | Heap/cấu trúc ứng viên | Chính sách giữ toàn bộ người đồng điểm cần thêm state |
| Join với dimension pin cố định | Cần tra cứu bảng tham chiếu | Snapshot/cache/index | Cần khóa, cardinality, version |
| Join hai stream | Có trạng thái | Sự kiện chờ ở một hoặc hai phía | Window, watermark và TTL |
| Window aggregation | Có trạng thái | Key × cửa sổ × aggregate | Sự kiện muộn và lúc evict |
| Ghi vào sink | Có tác dụng phụ, thường có trạng thái vận hành | Buffer, transaction, offset | Idempotency/commit không đến từ phép `map` |

**Chú ý về thuật ngữ API:** theo phân loại trong **Java Stream API**, các phép trung gian như `filter`, `map`, `flatMap` thường **stateless**, còn `distinct` và `sorted` là **stateful intermediate operations**. `limit` và `skip` cũng có ngữ nghĩa trung gian cần theo dõi số phần tử; chúng không giống một `map` độc lập trên từng phần tử. `reduce` và `collect` là phép kết thúc, có accumulator/trạng thái để tạo kết quả. Đây là phân loại **của Stream API**, không phải mô hình checkpoint/distributed state của một streaming engine.

### 4.1. Tránh xem tên API là bảo đảm về trạng thái

Ví dụ hàm có chữ `map` vẫn có thể dùng trạng thái chia sẻ:

~~~java
Map<String, Long> runningTotals = new HashMap<>();

// Không nên làm như một phép map thuần:
events.stream().map(event -> {
    long old = runningTotals.getOrDefault(
        event.accountId(), 0L
    );
    long updated = Math.addExact(old, event.amountVnd());
    runningTotals.put(event.accountId(), updated);
    return updated;
});
~~~

Đây là đoạn minh họa **trong phạm vi đã có `events` và kiểu event**, không phải chương trình độc lập. Hàm `map` sửa `runningTotals` và kết quả phụ thuộc **thứ tự duyệt**; đặc biệt dễ lỗi khi `parallelStream`, retry hoặc chạy lại đoạn stream.

Trong Java Stream API, side effect trên trạng thái chia sẻ có thể gây **race condition**, kết quả không xác định hoặc vi phạm kỳ vọng về hàm không can thiệp vào nguồn. Với nghiệp vụ có trạng thái, nên dùng một stage/state machine có giao diện **update** rõ ràng, hoặc framework streaming hỗ trợ **keyed state và checkpoint**.

### 4.2. “Đã tạo nhóm” không phải luôn “đã tổng hợp”

Hai cách cài đặt khác nhau:

~~~java
// Lưu mọi record trong nhóm:
Map<String, List<Payment>> all = payments.stream()
    .collect(Collectors.groupingBy(Payment::accountId));

// Chỉ giữ tổng theo từng khóa:
Map<String, Long> totals = payments.stream()
    .collect(Collectors.toMap(
        Payment::accountId,
        Payment::amountVnd,
        Math::addExact
    ));
~~~

Đây là ví dụ sử dụng kiểu `Payment` trong một phạm vi giả định. Cả hai có **trạng thái theo khóa**, nhưng cách thứ nhất giữ danh sách hàng (có thể \(O(N)\)), cách thứ hai giữ một số theo khóa (thường \(O(K)\) với \(K\) là số khóa phân biệt). `Math.addExact` được chọn để báo lỗi tràn số thay vì cộng sai im lặng.

## 5. Thiết kế trạng thái: lưu cái gì, theo khóa nào, trong bao lâu?

### 5.1. Trước hết phải chốt grain và khóa

Trong ví dụ, mỗi input record là **một sự kiện khoản thu** và group key là:

~~~text
GroupKey = (accountId, minuteStartUtc)
minuteStartUtc = eventTime truncated to UTC minute
~~~

Tài khoản A ở 10:00 và A ở 10:01 là **hai khóa khác nhau**. A ở 10:00 và B ở 10:00 cũng là hai khóa. Nếu chỉ group theo account, kết quả sẽ trộn thời gian; nếu chỉ group theo phút, kết quả trộn tài khoản.

Có thể có nhiều **namespace trạng thái** trong một pipeline:

| State | Khóa | Giá trị | Mục đích |
| --- | --- | --- | --- |
| Dedup state | `eventId` | Fingerprint/payload, source position, retention metadata | Biết sự kiện đã áp dụng chưa |
| Aggregate state | `(accountId, minuteStartUtc)` | `count` và `sumVnd` | Cộng dồn theo tài khoản–phút |
| Join state | `orderId` | Order/payment đang chờ | Ghép khi hai phía đến lệch nhau |
| Window metadata | Partition/window | Watermark, deadline, completion status | Phát/chốt/evict |
| Output state | `(groupKey, version)` | Revision đã công bố/commit | Hỗ trợ upsert, replay, correction |

**Dedup state không đồng nghĩa aggregate state.** Một phép gộp theo tài khoản không tự phát hiện một `eventId` đã được cộng trước đó. Ngược lại, chỉ có `eventId` đã thấy cũng không cho biết tổng tiền của từng nhóm.

### 5.2. Trạng thái cục bộ, theo khóa và toàn cục

- **Local task state:** buffer, biến đếm trong một task; có thể bị mất khi worker chết.
- **Keyed state:** mỗi khóa nghiệp vụ có trạng thái riêng, thường được partition để xử lý song song.
- **Operator state:** trạng thái gắn với instance của operator (ví dụ danh sách partition/offset được giao); cơ chế phân phối lại khi scale khác với keyed state.
- **Global/shared state:** cấu hình, bảng tham chiếu hoặc cache dùng chung; phải có version và consistency rõ ràng.
- **External state:** database, durable key-value store, remote service; bộ nhớ trong JVM nhỏ hơn nhưng không làm phép xử lý trở nên vô trạng thái về mặt ngữ nghĩa.

Nếu chuyển một worker sang worker khác, **trạng thái theo khóa** cần được di chuyển/khôi phục nhất quán với dữ liệu chưa xử lý. Chỉ đổi hàm hash để phân vùng mà không chuyển state có thể làm mất tổng đang giữ.

### 5.3. Thời gian sống của trạng thái

| Loại state | Khi nào có thể dọn? | Rủi ro dọn sai |
| --- | --- | --- |
| Buffer của parser | Sau khi xử lý xong bản ghi | Ảnh hưởng I/O nếu còn dùng |
| Sort buffer/run | Khi đã merge và publish đúng | Mất dữ liệu trung gian |
| Aggregate theo cửa sổ | Sau khi có chính sách chốt/late events | Sự kiện đến muộn bị mất đóng góp |
| Dedup ID | Khi hết dedup horizon theo hợp đồng | Replay cũ bị tính lại |
| Join chờ | Sau deadline hoặc chính sách unmatched | Bỏ mất cặp ghép hợp lệ |
| Cache tham chiếu | Khi version hết được phép dùng | Replay có thể chọn bản khác |
| State commit/output | Theo retention/audit và chính sách sink | Mất khả năng xác minh đã công bố |

**TTL không phải phép chứng minh đúng dữ liệu.** Nếu dedup chỉ lưu ID trong 24 giờ, một `eventId` được phát lại sau 25 giờ có thể được xem như mới, trừ khi sink hoặc kho lịch sử còn một cơ chế khác ngăn trùng. Chính sách giữ state phải dựa trên **thời hạn replay, độ trễ tối đa được chấp nhận và yêu cầu nghiệp vụ**.

## 6. Ví dụ Java 17: các bước stateless đi trước stateful

Đoạn chương trình dưới đây mô phỏng một **batch nhỏ, tuần tự**. Nó đọc các sự kiện theo thứ tự nhận, dùng `map` để normalize, `filter` để chỉ giữ `CAPTURED`, rồi cập nhật **dedup state** và **aggregate state**.

Giả định của ví dụ:

- `amountVnd` là **số nguyên VND**, `CAPTURED` có số tiền dương.
- `occurredAt` là chuỗi ISO-8601 có offset và được parse thành `Instant`.
- Mỗi `eventId` luôn đại diện cho **một payload nghiệp vụ ổn định**. Một payload khác mang cùng ID được coi là xung đột.
- Không có hoàn tiền, chargeback, bản sửa revision hay chuyển tài khoản. Những trường hợp đó cần xử lý delta/retraction riêng.
- Không cần chốt cửa sổ trong tập dữ liệu mẫu; mọi khóa vẫn còn state đến cuối lần chạy.

### 6.1. Code đầy đủ

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class StatelessAndStatefulExample {

    enum EventType {
        CAPTURED, FAILED
    }

    record RawEvent(
        String eventId,
        String eventType,
        String accountId,
        String occurredAt,
        String amountText,
        String currency
    ) {}

    record Payment(
        String eventId,
        EventType eventType,
        String accountId,
        Instant eventTime,
        long amountVnd
    ) {}

    record GroupKey(String accountId, Instant minuteStartUtc) {}

    record Aggregate(long count, long totalVnd) {}

    static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "Missing required field: " + field
            );
        }
        return value;
    }

    // STATELESS: chỉ phụ thuộc raw và hợp đồng cố định.
    static Payment normalize(RawEvent raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Null raw event");
        }

        String id = required(raw.eventId(), "eventId");
        String account = required(raw.accountId(), "accountId");

        EventType type = EventType.valueOf(
            required(raw.eventType(), "eventType")
        );
        if (!"VND".equals(required(raw.currency(), "currency"))) {
            throw new IllegalArgumentException("Unsupported currency");
        }

        Instant time = Instant.parse(
            required(raw.occurredAt(), "occurredAt")
        );
        long amount = Long.parseLong(
            required(raw.amountText(), "amountText")
        );
        if (amount < 0
                || (type == EventType.CAPTURED && amount == 0)) {
            throw new IllegalArgumentException("Invalid amount");
        }

        return new Payment(id, type, account, time, amount);
    }

    // STATELESS: không đọc state của bản ghi khác.
    static boolean isCaptured(Payment payment) {
        return payment.eventType() == EventType.CAPTURED;
    }

    // STATEFUL: lưu ID đã xử lý và tổng từng nhóm.
    static final class StatefulAggregator {
        private final Map<String, Payment> acceptedByEventId =
            new HashMap<>();

        private final Map<GroupKey, Aggregate> totals =
            new HashMap<>();

        private long duplicateDeliveries = 0L;

        void accept(Payment payment) {
            // Trường hợp đã áp dụng eventId trước đó:
            Payment previous =
                acceptedByEventId.get(payment.eventId());

            if (previous != null) {
                if (!previous.equals(payment)) {
                    throw new IllegalStateException(
                        "Conflicting eventId: " + payment.eventId()
                    );
                }
                duplicateDeliveries =
                    Math.addExact(duplicateDeliveries, 1L);
                return;
            }

            GroupKey key = new GroupKey(
                payment.accountId(),
                payment.eventTime().truncatedTo(ChronoUnit.MINUTES)
            );

            Aggregate before = totals.getOrDefault(
                key, new Aggregate(0L, 0L)
            );

            Aggregate after = new Aggregate(
                Math.addExact(before.count(), 1L),
                Math.addExact(
                    before.totalVnd(), payment.amountVnd()
                )
            );

            // Các phép kiểm tra/tính toán đã hoàn tất trước
            // khi cập nhật hai map trong ví dụ một thread.
            acceptedByEventId.put(payment.eventId(), payment);
            totals.put(key, after);
        }

        long uniqueCapturedEvents() {
            return acceptedByEventId.size();
        }

        long duplicates() {
            return duplicateDeliveries;
        }

        void printResults() {
            totals.entrySet().stream()
                .sorted(
                    Comparator.comparing(
                        (Map.Entry<GroupKey, Aggregate> e) ->
                            e.getKey().accountId()
                    ).thenComparing(
                        e -> e.getKey().minuteStartUtc()
                    )
                )
                .forEach(entry -> System.out.printf(
                    "%s | %s | count=%d | total=%d%n",
                    entry.getKey().accountId(),
                    entry.getKey().minuteStartUtc(),
                    entry.getValue().count(),
                    entry.getValue().totalVnd()
                ));

            long grandTotal = totals.values().stream()
                .mapToLong(Aggregate::totalVnd)
                .reduce(0L, Math::addExact);
            System.out.println("Grand total=" + grandTotal);
        }
    }

    public static void main(String[] args) {
        List<RawEvent> input = List.of(
            new RawEvent(
                "EVT-01", "CAPTURED", "A",
                "2026-11-29T10:00:05Z", "100000", "VND"
            ),
            new RawEvent(
                "EVT-02", "CAPTURED", "A",
                "2026-11-29T10:00:40Z", "50000", "VND"
            ),
            new RawEvent(
                "EVT-03", "CAPTURED", "B",
                "2026-11-29T10:00:20Z", "70000", "VND"
            ),
            // Cùng eventId và cùng payload: delivery lặp.
            new RawEvent(
                "EVT-02", "CAPTURED", "A",
                "2026-11-29T10:00:40Z", "50000", "VND"
            ),
            new RawEvent(
                "EVT-04", "CAPTURED", "A",
                "2026-11-29T10:01:05Z", "20000", "VND"
            ),
            // Xảy ra phút 10:00 nhưng được nhận sau 10:01.
            new RawEvent(
                "EVT-05", "CAPTURED", "A",
                "2026-11-29T10:00:50Z", "30000", "VND"
            ),
            // Sự kiện FAILED hợp lệ, không thuộc KPI tiền thu.
            new RawEvent(
                "EVT-06", "FAILED", "A",
                "2026-11-29T10:02:00Z", "99999", "VND"
            )
        );

        StatefulAggregator state = new StatefulAggregator();

        input.stream()
            .map(StatelessAndStatefulExample::normalize)
            .filter(StatelessAndStatefulExample::isCaptured)
            // Phải duyệt tuần tự vì state dùng HashMap thường.
            .forEachOrdered(state::accept);

        System.out.println("Input records=" + input.size());
        System.out.println(
            "Unique captures=" + state.uniqueCapturedEvents()
        );
        System.out.println(
            "Duplicate deliveries=" + state.duplicates()
        );
        state.printResults();
    }
}
~~~

Kết quả dự kiến:

~~~text
Input records=7
Unique captures=5
Duplicate deliveries=1
A | 2026-11-29T10:00:00Z | count=3 | total=180000
A | 2026-11-29T10:01:00Z | count=1 | total=20000
B | 2026-11-29T10:00:00Z | count=1 | total=70000
Grand total=270000
~~~

### 6.2. Bước nào không trạng thái, bước nào có trạng thái?

**`normalize`** nhận một `RawEvent` rồi parse/validate/đổi kiểu thành `Payment`. Không cần nhớ sự kiện khác; cùng raw và cùng hợp đồng cho cùng canonical payment.

**`isCaptured`** chỉ kiểm tra `eventType` trong từng `Payment`. Nó không cần dữ liệu trước đó; các bản `FAILED` không được cộng vào KPI tiền thu.

**`StatefulAggregator.accept`** cần nhớ hai thứ:

1. `acceptedByEventId` để biết sự kiện đã được cộng chưa và phát hiện một ID xuất hiện với payload mâu thuẫn.
2. `totals` để cập nhật `(count, sum)` theo khóa `(accountId, minuteStartUtc)`.

`EVT-02` xuất hiện hai lần nhưng chỉ đóng góp **50000 VND một lần**. `EVT-05` xuất hiện sau sự kiện thuộc phút 10:01 nhưng có event time phút 10:00, nên cộng vào **(A, 10:00)**; bản thân thứ tự nhận không được phép đổi grain nghiệp vụ.

**Đặc điểm có giới hạn của ví dụ:** `acceptedByEventId` giữ mọi bản đã nhận và `totals` giữ mọi khóa không bị xóa. Bộ nhớ tăng theo **số eventId khác nhau** và **số khóa nhóm**, không phù hợp làm bộ xử lý streaming chạy mãi mà không bổ sung state store, retention/TTL và checkpoint.

### 6.3. Code mẫu không tự bảo đảm exactly-once

Hai `HashMap` được cập nhật tuần tự **trong một JVM, một thread**; chúng không được lưu bền vững. Nếu tiến trình bị kill, toàn bộ trạng thái mất. Đoạn mã không gọi hệ thống ngoài, không có transactional sink và chưa lưu offset.

Khi viết hệ thống thật:

- Xác định cách **persist** và **khôi phục** đồng thời dedup state, aggregate state và vị trí đọc.
- Đảm bảo ID được đánh dấu đã xử lý **không bị commit trước** phần tổng tương ứng.
- Không dùng chung một `HashMap` không đồng bộ giữa các worker rồi giả định `parallelStream()` an toàn.
- Lựa chọn cách xử lý record lỗi: ví dụ hiện tại **fail-fast** khi normalize sai; production có thể cần quarantine/metric thay vì dừng toàn bộ, nhưng không được âm thầm sửa thành tiền 0 hoặc thời gian hiện tại.
- Với revision/update, cần **rút đóng góp cũ và áp dụng đóng góp mới** theo contract; việc cùng `eventId` nhưng khác payload trong ví dụ bị báo xung đột, không tự hiểu là update hợp lệ.

## 7. Các phép stateful thường gặp trong pipeline dữ liệu

### 7.1. Deduplication — đã xử lý ID này chưa?

Để xử lý delivery **at-least-once**, cùng sự kiện có thể được gửi lại. Cần nhớ một ID hoặc một **idempotency key** ổn định:

~~~text
if eventId chưa có trong state:
    kiểm tra phiên bản và payload
    áp dụng đóng góp
    lưu trạng thái đã xử lý
else:
    nếu payload giống và là replay: bỏ qua lần gửi lại
    nếu payload mâu thuẫn: báo lỗi/đối soát
~~~

Không nên dùng `distinct()` trên toàn bộ object như một cách thay thế mù quáng: hai bản ghi có cùng `eventId` nhưng khác metadata có thể không bằng nhau theo `equals`, còn hai bản ghi khác ID nhưng cùng số tiền lại có thể vẫn là hai sự kiện hợp lệ.

**Dedup horizon** cần được định nghĩa. Nếu yêu cầu chính xác toàn lịch sử, phải có kho ID/state bền vững hoặc khả năng tính lại/dedup trên dữ liệu lưu trữ. Nếu chỉ chống trùng trong một cửa sổ 48 giờ, phải chấp nhận và mô tả hành vi khi bản gửi lại xảy ra sau thời hạn đó.

### 7.2. Group-by và tổng hợp tăng dần

Ví dụ `(accountId, minute) → (count, sum)`. Mỗi bản ghi hợp lệ làm thay đổi **một trạng thái nhóm**. Nếu có rất nhiều tài khoản/cửa sổ, số entry trong map tăng lên.

**Partial aggregation** có thể giảm lượng shuffle trong hệ phân tán: worker tính tổng cục bộ rồi merge theo khóa. Nhưng phép combine phải đúng và dữ liệu không bị đếm hai lần. `SUM/COUNT` với số nguyên chính xác có tính kết hợp (khi không overflow); **average** phải merge `(sum,count)` chứ không lấy trung bình không trọng số của các average cục bộ.

### 7.3. Stateful join

Một phép **stream–stream join** theo `orderId` có thể cần giữ `OrderCreated` đến khi `PaymentCaptured` đến, hoặc ngược lại. Nếu không định nghĩa khoảng thời gian chờ, state có thể tăng vô hạn. Cần xác định **event time, watermark, timeout, xử lý unmatched, late events và correction**.

Một phép lookup tới **bảng khách hàng hiện tại** cũng phụ thuộc dữ liệu tham chiếu. Nếu cần kết quả tái lập cho một run, nên **pin snapshot/version** của dimension thay vì đọc latest không nhất quán.

### 7.4. Sort và Top-K

`sorted()` thường phải nhìn một tập lớn trước khi xuất thứ tự toàn cục, nên có **bộ đệm/trạng thái**. Top-K đúng K phần tử với comparator toàn phần có thể giữ một min-heap kích thước K, nhưng **Top-K bao gồm mọi người đồng điểm ranh giới** có thể cần trả hơn K phần tử.

Dữ liệu có update/delete khiến Top-K khó hơn append-only: một phần tử trong Top-K bị xóa có thể khiến hệ thống cần tra phần tử tốt nhất nằm **ngoài K**; chỉ giữ K phần tử là chưa đủ nếu không thể đọc lại dữ liệu hoặc truy vấn trạng thái ngoài.

### 7.5. Tính trạng thái từ bên ngoài không làm stage tự động stateless

Một bước:

~~~text
enrich(order):
    segment = customerService.lookup(order.customerId)
    return order + segment
~~~

Có thể xử lý từng order độc lập về mặt điều khiển luồng, nhưng kết quả có thể khác nhau khi `customerService` đổi dữ liệu. Đây là **phụ thuộc trạng thái tham chiếu bên ngoài** và cần quyết định consistency: pinned snapshot, as-of tại event time hay lookup latest.

Không nhầm **stateless processing** với **stateless application server**: server có thể không giữ session trong bộ nhớ của mình nhưng vẫn đọc/ghi trạng thái trong database cho từng request.

## 8. Event time, cửa sổ và vòng đời state

### 8.1. Tại sao window tạo ra trạng thái?

Giả sử cần tổng khoản thu theo `(accountId, minuteWindow)`. Trạng thái sẽ giữ các nhóm phút **chưa thể chốt**. Khi watermark và allowed lateness tiến triển, engine có thể phát kết quả, giữ thêm một thời gian để cập nhật rồi evict.

Một chuỗi sự kiện ví dụ:

~~~text
Nhận EVT-01: A / 10:00:05 / 100000
  state[(A, 10:00)] = 100000

Nhận EVT-04: A / 10:01:05 / 20000
  state[(A, 10:01)] = 20000

Nhận EVT-05: A / 10:00:50 / 30000
  state[(A, 10:00)] = 130000 (chưa kể EVT-02)

Nếu cửa sổ 10:00 đã bị evict trước khi nhận EVT-05,
  cần late-event/correction policy rõ ràng.
~~~

Không có một cấu hình “đúng cho mọi hệ thống” về số phút chờ. Quyết định phụ thuộc độ trễ nguồn, chi phí state, yêu cầu tính đúng và khả năng xuất bản hiệu chỉnh.

### 8.2. Event time khác processing time

- **Event time:** thời điểm sự kiện thực sự xảy ra theo dữ liệu nguồn đã xác thực.
- **Ingestion time:** thời điểm hệ thống nhận vào.
- **Processing time:** thời điểm công đoạn thực hiện tính toán.

Sự kiện phát sinh lúc 10:00:50 nhưng xử lý lúc 10:03:10 phải vào **phút 10:00** khi yêu cầu là tổng tiền theo thời gian giao dịch. Nếu dùng giờ xử lý, KPI có thể đổi theo network lag hoặc thời gian restart.

### 8.3. Watermark không phải cam kết hết dữ liệu muộn

**Watermark** thường mô tả mức tiến triển event time theo chiến lược của engine và nguồn; dựa vào đó engine quản lý timer/window. Nó **không chứng minh tuyệt đối** rằng mọi sự kiện trước mốc đó đã đến.

Cần chốt:

1. Cửa sổ thuộc loại **tumbling, sliding hay session**?
2. Event time được parse/chuẩn hóa theo timezone và đơn vị nào?
3. Khi nào phát **kết quả tạm** và khi nào chốt?
4. Sự kiện đến sau mốc chốt có được cập nhật/retract/backfill không?
5. State được dọn theo **mốc nào** và có giữ ID dedup lâu hơn state tổng không?
6. Consumer biết **revision** của một kết quả đã công bố bằng cách nào?

**Một lỗi khó phát hiện:** aggregate state được giữ 2 giờ nhưng dedup ID chỉ giữ 30 phút. Sự kiện được phát lại sau 1 giờ có thể cộng **thêm một lần** vào aggregate dù aggregate vẫn còn. Hai cơ chế retention phải tương thích với hợp đồng replay.

### 8.4. Đóng trạng thái không đồng nghĩa xóa mọi dấu vết

Khi một window đã chốt, có thể evict state trong bộ nhớ để giảm tài nguyên, nhưng vẫn cần:

- Bản tổng đã công bố trong sink.
- Version của kết quả và trạng thái commit/checkpoint.
- Nguồn hoặc manifest đủ để backfill/đối soát nếu có correction.
- Chính sách retention phù hợp yêu cầu nghiệp vụ và bảo mật.

Bộ nhớ thấp là điều kiện vận hành, không phải lý do xóa trạng thái sớm đến mức dữ liệu hợp lệ bị tính sai.

## 9. Batch, micro-batch, streaming và phân tán

### 9.1. Batch hữu hạn

Với batch có snapshot đã chốt, một pipeline có thể:

~~~text
Đọc snapshot nguồn
 -> chuẩn hóa/lọc (stateless)
 -> dedup và chọn revision (stateful hoặc external sort)
 -> group-by/join (stateful)
 -> ghi kết quả (sink)
~~~

Dù tập nguồn hữu hạn, `sorted` và `groupingBy` vẫn có trạng thái thuật toán; không nên gọi chúng là stateless chỉ vì job chạy một lần.

Nếu job thất bại, có thể **chạy lại từ đầu** với cùng snapshot/rule version và xuất kết quả theo `overwrite/upsert`. Điều này có thể giản lược yêu cầu checkpoint giữa chừng, nhưng **không có nghĩa bỏ qua tính idempotent khi rerun**.

### 9.2. Micro-batch

Dữ liệu của cùng một nhóm có thể trải qua nhiều lô:

~~~text
batch-001: EVT-01 -> A/10:00 += 100000
batch-002: EVT-02 -> A/10:00 += 50000
batch-003: replay EVT-02 -> không được cộng lại
~~~

Nếu chỉ group từng batch rồi **append** kết quả như tổng cuối, sẽ có nhiều tổng bộ phận cho cùng khóa. Cần **merge state xuyên lô**, cập nhật sink theo khóa/version hoặc hợp nhất đầu ra đã lưu.

Một micro-batch có batch size nhỏ vẫn có thể làm bộ nhớ tăng nếu giữ **mọi khóa/ID xuyên lịch sử** mà không có cơ chế eviction hoặc state backend.

### 9.3. Streaming liên tục

Bộ xử lý streaming cần tính toán khi **chưa biết điểm kết thúc của luồng**. Các bước stateless như normalize/filter thường có thể xử lý từng bản ghi ngay và theo nhiều partition, miễn không vi phạm hợp đồng về side effect/ordering.

Các bước stateful cần:

- **Key partitioning:** cùng khóa đến vị trí có cùng state.
- **State backend:** lưu keyed state đủ bền vững, có giới hạn, có thể spill khi cần.
- **Timers/windows:** trigger kết quả theo event time hoặc processing time.
- **Watermark/late data:** quy tắc chốt và cập nhật dữ liệu muộn.
- **Checkpoint/recovery:** khôi phục state và tiến trình đọc.
- **Output semantics:** upsert, changelog, retract hoặc append-only với điều kiện chốt thích hợp.

Không được suy ra `java.util.stream.Stream` trên `List` tự cung cấp checkpoint, watermark hay phân tán. Đây là những năng lực cần **kiến trúc streaming** riêng.

### 9.4. Xử lý phân tán và state theo khóa

Một tập dữ liệu có thể được chia cho nhiều worker. Với `GroupKey=(accountId,minuteStartUtc)`, tất cả đóng góp của **cùng khóa** phải được hợp nhất chính xác. Có thể:

1. Normalize/filter ở mỗi worker.
2. Tính khóa nhóm.
3. Shuffle/partition theo khóa hoặc kết hợp cục bộ rồi shuffle.
4. Cập nhật state của khóa tại worker sở hữu khóa đó.
5. Checkpoint state, phát kết quả có version đến sink.

**Skew/hot key:** một tài khoản rất lớn có thể đẩy phần lớn sự kiện vào một worker. Tăng số worker **không tự xử lý** nếu mọi bản ghi nóng vẫn chung một khóa. Có thể dùng local combine, hai giai đoạn aggregate hoặc chia khóa phụ theo quy tắc rồi merge, nhưng phải giữ tính đúng và dedup của nhóm cuối.

**Rescaling:** khi số worker/partition thay đổi, cần **redistribute keyed state** và tiến trình đọc, không chỉ gửi bản ghi mới sang worker khác. Nếu không, hai worker có thể giữ hai phần tổng và xuất kết quả khác nhau cho cùng khóa.

## 10. Bộ nhớ, backpressure và khả năng mở rộng

### 10.1. Ước lượng state theo cardinality

Gọi:

- \(N\): tổng số sự kiện đã đến.
- \(K\): số khóa aggregate còn mở.
- \(D\): số `eventId` phải giữ để dedup trong retention horizon.
- \(W\): số cửa sổ đang mở.
- \(Q\): số phần tử đang đợi trong queue/buffer.

Một ước lượng khái niệm:

\[
M \approx M_{\text{runtime}}+
K\times M_{\text{aggregate/key}}+
D\times M_{\text{dedup entry}}+
M_{\text{window/timer}}(W)+M_{\text{queue}}(Q).
\]

Không dùng công thức này để dự báo chính xác byte của JVM; object header, chuỗi, `HashMap` bucket, metadata, GC và off-heap khác nhau theo runtime và dữ liệu. Mục đích là chỉ ra **những đại lượng có thể tăng**.

Nếu 10 triệu event đến cùng 10 khóa, `count/sum` có thể rất nhỏ, nhưng tập dedup toàn lịch sử có thể cần nhớ **10 triệu ID**. Nếu 10 triệu event thuộc 10 triệu khóa, map aggregate cũng rất lớn dù chỉ lưu một số cho mỗi khóa.

### 10.2. Đọc tuần tự không cứu được downstream state không giới hạn

~~~java
try (var lines = java.nio.file.Files.lines(path)) {
    var all = lines.toList();
}
~~~

`Files.lines` đọc lười, nhưng `toList()` giữ toàn bộ dữ liệu kết quả. `sorted()` có thể cần giữ tập để sắp; `distinct()` có thể giữ tập giá trị đã thấy; `groupingBy(...,toList())` giữ mọi phần tử nhóm.

Một pipeline có thể đọc từng dòng rồi **đầy heap tại bộ tổng hợp** nếu số khóa không giới hạn. Các lựa chọn:

- Aggregate chỉ giữ **state tối thiểu** thay vì mọi bản ghi.
- Dùng **external sort + group scan** khi input hữu hạn, lớn hơn RAM.
- Dùng **partitioned aggregation**, spill hoặc keyed state backend.
- Đặt **state TTL và window retention có ngữ nghĩa**.
- Đo cardinality và **tỷ lệ tăng trạng thái** thay vì chỉ đếm số event.

### 10.3. Backpressure

Giả sử producer tạo 12.000 event/giây và consumer chỉ xử lý 9.000 event/giây. Nếu tốc độ duy trì, hàng đợi tăng khoảng **3.000 event/giây**. Sau một phút sẽ thêm **180.000 event** đang chờ, chưa kể state.

Một queue có giới hạn:

~~~java
java.util.concurrent.BlockingQueue<Payment> queue =
    new java.util.concurrent.ArrayBlockingQueue<>(2000);

// Producer: chờ khi queue đầy.
queue.put(payment);

// Consumer: chờ khi queue rỗng.
Payment next = queue.take();
~~~

Đây là mã minh họa trong phạm vi có kiểu `Payment`; chưa có xử lý vòng đời worker, interruption hoặc exception. Queue `2000` **giới hạn số phần tử**, không đảm bảo tổng byte nếu một phần tử quá lớn. Cần **record size limit, giới hạn số queue/worker và cách nguồn giảm tốc**.

Không được âm thầm bỏ một sự kiện tài chính hợp lệ chỉ để giải quyết thiếu bộ nhớ. Với nguồn không thể tạm dừng, cần broker/buffer bền vững, chính sách retry, hạn mức và điều khiển tải theo hợp đồng.

## 11. Checkpoint, replay và tính đúng qua lỗi

### 11.1. Tại sao checkpoint quan trọng với stateful stage?

Một bước stateless thường có thể áp dụng lại phép `f(r)` lên bản ghi nguồn khi retry, **nếu hàm xác định, nguồn và cấu hình không đổi**. Một bước stateful phải khôi phục **cả trạng thái trước đó lẫn vị trí dữ liệu đã xử lý**, nếu không sẽ:

- **Mất đóng góp:** offset đã commit nhưng tổng chưa được ghi.
- **Cộng trùng:** tổng đã ghi nhưng offset/checkpoint chưa commit, cùng sự kiện được xử lý lại.
- **Mất khả năng dedup:** aggregate được khôi phục nhưng tập ID đã xử lý thì không.
- **Rơi vào state sai version:** reference snapshot/rule/kiểu state thay đổi giữa checkpoint và replay.

### 11.2. Ví dụ cửa sổ lỗi giữa hai bước

~~~text
1. Nhận EVT-01, chưa thấy trong dedup state
2. Cập nhật tổng (A, 10:00) += 100000
3. Ghi kết quả ra sink
4. Crash trước khi checkpoint offset và state
5. Nguồn phát lại EVT-01
~~~

Nếu sink chỉ nhận lệnh “cộng thêm 100000” mà không có idempotency, tổng có thể lên **200000**. Nếu dedup map chỉ tồn tại trong heap, crash cũng làm mất thông tin EVT-01 đã áp dụng.

Các hướng thiết kế:

1. **Checkpoint nhất quán:** state và source progress được chụp theo ranh giới rõ ràng.
2. **Idempotent output:** sink dùng khóa như `(groupKey, outputRevision)` hoặc cơ chế upsert/transaction được thiết kế phù hợp; không append các “delta” đã được replay như sự kiện mới.
3. **Transactional publish/outbox** khi cần ràng buộc việc cập nhật nguồn/state và xuất bản.
4. **Replay deterministic:** pin schema/reference/rule version; cùng snapshot/offset và cùng trạng thái đầu cho cùng kết quả logic.
5. **Recovery test:** cố tình crash giữa nhận, cập nhật state, ghi sink và commit, rồi đối soát.

**Exactly-once end-to-end** không tự xuất hiện chỉ vì pipeline gọi `distinct()` hoặc framework hỗ trợ checkpoint state nội bộ. Cần xác minh tính nhất quán trên **nguồn, state, đường phát và từng sink**.

### 11.3. Trạng thái khi cập nhật/chỉnh sửa dữ liệu

Nếu EVT-01 ban đầu là 100000 VND nhưng nguồn sau đó phát một **revision mới thay thế** giá trị thành 80000 VND:

~~~text
Tổng cũ: 100000
Tổng mới đúng: 80000
Sai nếu cộng thêm revision: 100000 + 80000 = 180000
~~~

Pipeline phải biết đây là **snapshot update**, **delta event** hay **một sự kiện nghiệp vụ riêng**. Với snapshot replacement, cần rút đóng góp cũ `-100000` rồi áp dụng `+80000` cho nhóm phù hợp, hoặc tái tính từ trạng thái hiện hành.

Nếu cập nhật cũng thay đổi `accountId` hoặc event time, đóng góp phải được rút khỏi **khóa cũ** rồi thêm vào **khóa mới**. Chỉ giữ tổng cuối theo khóa mà không có thông tin liên kết mỗi business key với đóng góp cũ có thể khiến correction trở nên khó hoặc không thực hiện được.

### 11.4. State schema evolution

Checkpoint/state lưu các kiểu có cấu trúc. Nếu code cũ lưu `Aggregate(count, sumVnd)` nhưng code mới thêm `refundVnd` hoặc thay kiểu `long` thành `BigDecimal`, không thể luôn đọc checkpoint cũ trực tiếp.

Cần quản lý **state serializer/version, migration, khả năng rollback, snapshot backup và quy tắc xử lý lại lịch sử**. Việc deploy code thành công không đảm bảo state cũ còn tương thích.

## 12. Kiểm chứng công đoạn stateless và stateful

### 12.1. Ma trận kiểm thử

| Tình huống | Kỳ vọng | Lỗi cần bắt |
| --- | --- | --- |
| Cùng một RawEvent, cùng hợp đồng | Normalize cho cùng canonical record | Hàm phụ thuộc giờ xử lý hoặc cache thay đổi |
| Đảo thứ tự hai event độc lập | Giá trị chuẩn hóa của từng event không đổi | Normalize đọc trạng thái trước đó |
| Hai CAPTURED cùng tài khoản/phút | Sum và count tăng đúng | Không dùng đúng GroupKey |
| Hai CAPTURED khác phút | Hai nhóm riêng | Chỉ group theo accountId |
| Cùng eventId và payload được phát lại | Chỉ một đóng góp, duplicate count tăng | Cộng đôi |
| Cùng eventId nhưng payload mâu thuẫn | Reject/conflict theo hợp đồng | Bỏ qua xung đột âm thầm |
| Sự kiện FAILED hợp lệ | Không cộng vào KPI CAPTURED | Lọc sai điều kiện |
| Event time 10:00 được nhận sau 10:01 | Vẫn thuộc nhóm phút 10:00 khi state còn | Dùng processing time |
| Sự kiện sau khi window bị evict | Theo late/correction policy | Tự cộng vào nhóm mới sai |
| Dedup TTL ngắn hơn replay horizon | Không cộng trùng theo hợp đồng | ID bị quên và tính lại |
| Tăng hàng triệu khóa nhóm | State có giới hạn phù hợp/spill | Heap tăng vô hạn |
| Consumer chậm hơn producer | Bounded queue và backpressure | Backlog RAM không giới hạn |
| Worker crash giữa ghi sink và checkpoint | Khôi phục không mất/cộng trùng | Không nhất quán offset/state/sink |
| Scale từ 2 lên 8 workers | State được redistribute đúng | Một khóa có hai tổng độc lập |
| Revision sửa amount/tài khoản | Rút giá trị cũ và cập nhật nhóm mới | Cộng delta sai |
| State schema thay đổi | Có migration hoặc kế hoạch backfill | Không đọc được checkpoint |

### 12.2. Các bất biến của ví dụ

**Bất biến 1 — Tách đúng công đoạn.** `normalize` và `isCaptured` không giữ trạng thái liên sự kiện; dedup/aggregate có trạng thái rõ ràng. Việc di chuyển state vào một lambda `map` không khiến nó stateless.

**Bất biến 2 — Dedup.** Mỗi `eventId` CAPTURED hợp lệ đóng góp **tối đa một lần** vào tổng trong phạm vi chính sách của demo. Payload khác cùng ID phải báo conflict.

**Bất biến 3 — Khóa nhóm.** Mỗi CAPTURED hợp lệ sau dedup thuộc đúng **một `GroupKey=(accountId, minuteStartUtc)`**.

**Bất biến 4 — Bảo toàn tổng.** Tổng tiền của **năm** CAPTURED phân biệt bằng tổng các nhóm:

\[
100000+50000+70000+20000+30000=270000.
\]

**Bất biến 5 — Bảo toàn count.** Tổng count nhóm bằng **5**, không phải **6** CAPTURED raw gồm một bản gửi lại, cũng không phải **7** input gồm một `FAILED`.

**Bất biến 6 — Nhóm theo event time.** Dòng EVT-05 thuộc phút 10:00 dù được đọc sau EVT-04 thuộc phút 10:01. Khi window đã đóng, phải áp dụng late policy chứ không đổi ý nghĩa thời gian.

**Bất biến 7 — Replay đúng.** Với checkpoint/manifest đầy đủ và sink idempotent, chạy lại cùng input không làm đổi kết quả logic của snapshot đã công bố.

### 12.3. Đối soát kết quả của tập dữ liệu mẫu

~~~text
Input vật lý:                          7 bản ghi
CAPTURED trước dedup:                  6 bản ghi
FAILED được lọc khỏi KPI thu tiền:    1 bản ghi
Replay trùng EVT-02:                  1 bản ghi
CAPTURED phân biệt đã áp dụng:         5 bản ghi

Aggregate:
  A / 10:00: count=3, sum=180000
  A / 10:01: count=1, sum=20000
  B / 10:00: count=1, sum=70000

Tổng số đóng góp:                     3 + 1 + 1 = 5
Tổng tiền đã thu:                     180000+20000+70000
                                    = 270000 VND
~~~

Nếu bỏ bước dedup, tổng có thể tăng thêm **50000 VND** do EVT-02 lặp. Nếu dùng `processingTime` cho EVT-05, nhóm A/10:00 và A/10:01 có thể sai dù tổng toàn tập vẫn bằng 270000; vì vậy kiểm tra **chỉ tổng toàn bộ là chưa đủ**.

### 12.4. Metric vận hành nên theo dõi

| Metric | Ý nghĩa |
| --- | --- |
| `inputRecords`, `validRecords`, `filteredRecords` | Mức dữ liệu đi qua stateless stages |
| `duplicateEventIds`, `conflictingEventIds` | Chất lượng dedup và bản gửi lại |
| `activeKeys`, `activeWindows` | Cardinality của state |
| `stateBytes`, `checkpointBytes` | Dung lượng trạng thái |
| `lateEvents`, `expiredStateHits` | Độ phù hợp của retention |
| `inputRate`, `processRate`, `queueDepth`, `lag` | Backpressure và nghẽn tải |
| `checkpointDuration`, `restoredOffsets` | Khả năng phục hồi |
| `sinkUpserts`, `sinkRetries`, `outputRevisions` | Tính idempotent và phát hiệu chỉnh |
| `heap/RSS`, `GC pause`, `spillBytes` | Áp lực tài nguyên |

Đừng ghi payload nhạy cảm vào log để debug state. Có thể ghi run ID, khóa đã bảo vệ, state version, mã lỗi và vị trí nguồn theo chính sách bảo mật.

## 13. Checklist thiết kế trước khi triển khai

Với **mỗi công đoạn** của pipeline, trả lời lần lượt:

1. **Nó nhận một bản ghi hay cần nhiều bản ghi?** Nếu cần dữ liệu đã thấy trước, đang hoặc sẽ có state ở đâu?
2. **Phép tính có xác định không?** Cùng input, contract/version và reference snapshot có cho cùng kết quả không?
3. **State key là gì?** Khóa đơn/ghép, tenant, event time, partition có nhất quán không?
4. **Cần giữ giá trị gì?** Record đầy đủ, count/sum, heap Top-K, ID dedup, bản ghi chờ join hay timer?
5. **Kích thước tối đa ước lượng ra sao?** Bao nhiêu khóa, cửa sổ, ID, request/queue và bao nhiêu worker?
6. **Khi nào evict state?** Time-to-live, watermark, allowed lateness, replay/dedup horizon có phù hợp nhau không?
7. **Lỗi giữa chừng xử lý thế nào?** State, offset và output commit có checkpoint/transaction/idempotent đồng bộ không?
8. **Đầu ra cập nhật hay append-only?** Consumer xử lý upsert, retract, correction và version ra sao?
9. **Khi scale/rebalance?** State và khóa phân vùng được di chuyển thế nào, hot key có làm lệch tải không?
10. **Kiểm chứng bằng gì?** Dữ liệu trùng, đến muộn, cập nhật, crash/replay, tăng input và đo bộ nhớ.

Một mô tả thiết kế tốt không chỉ ghi “`groupBy accountId`”, mà phải nói rõ:

> “Chỉ nhận `CAPTURED` đã validate, dedup theo `eventId` trong phạm vi được phê duyệt; keyed state là `(accountId, minuteStartUtc) → (count, sumVnd)`, event time lấy từ `occurredAt`. Window có chính sách watermark/late event và output version. Source progress, state và sink được khôi phục/idempotent khi replay; đo active keys, state size, duplicate rate và đối soát tổng trước–sau.”

Đó là đặc tả cho phép phân biệt **công đoạn stateless** với **công đoạn stateful** trên cả phương diện nghiệp vụ và vận hành.

## 14. Bài tập vận dụng

**Bài 1 — Nhận diện state.** Cho các bước: `map(x -> x.trim())`, `filter(amount > 0)`, `distinct()`, `sorted()` và `groupingBy(accountId, counting())`. Bước nào thường cần trạng thái liên phần tử?

**Đáp án:** `map` và `filter` với điều kiện cố định thường stateless; `distinct` và `sorted` là stateful intermediate operations; `groupingBy` tích lũy state theo khóa. `filter` có thể trở nên phụ thuộc state nếu predicate dùng một biến đếm/quota thay đổi ngoài bản ghi.

**Bài 2 — Stateful hay side effect?** Một `map` gọi API lấy phân khúc khách hàng hiện tại. Có thể đảm bảo chạy lại cho cùng kết quả không?

**Đáp án:** Không mặc nhiên. Dù mỗi bản ghi được xử lý riêng, kết quả phụ thuộc **trạng thái bên ngoài** và có thể thay đổi khi reference đổi. Cần pin snapshot/valid-time policy hoặc chấp nhận lookup latest theo hợp đồng.

**Bài 3 — Dữ liệu trùng.** `EVT-02` được gửi hai lần với cùng payload, mỗi lần 50000 VND. Nếu chỉ `groupingBy` và cộng, tổng có thể sai thế nào?

**Đáp án:** Bị cộng thêm 50000 VND. Cần dedup theo sự kiện hoặc sink/idempotency phù hợp **trước** khi tính tổng, và định nghĩa hành vi khi cùng ID nhưng payload khác.

**Bài 4 — TTL.** Aggregate window giữ 3 giờ nhưng dedup ID chỉ giữ 20 phút; nguồn có thể replay sau 2 giờ. Rủi ro gì?

**Đáp án:** ID cũ đã bị quên, trong khi aggregate state vẫn còn, nên replay có thể làm cộng trùng. Retention phải phù hợp replay horizon hoặc cần một lớp dedup bền vững khác.

**Bài 5 — Nhóm sự kiện muộn.** EVT-05 xảy ra 10:00:50 nhưng đến sau bản ghi phút 10:01. Nếu KPI theo phút sự kiện, đưa vào nhóm nào?

**Đáp án:** `(A, 10:00)`, không phải 10:01. Nếu cửa sổ 10:00 đã chốt/evict, phải theo late-event/correction policy.

**Bài 6 — Crash.** Job ghi tổng lên sink thành công nhưng chết trước checkpoint. Sau restart bản ghi bị phát lại. Chỉ khôi phục một `HashMap` mới có đủ không?

**Đáp án:** Không. Phải phối hợp source offset, dedup/aggregate state, checkpoint và sink idempotent/transactional, nếu không có nguy cơ cộng đôi hoặc mất đóng góp.

**Bài 7 — Bộ nhớ.** Tập 100 triệu sự kiện chỉ có 10 account nhưng mỗi sự kiện có ID khác nhau. `groupBy(accountId, sum)` và dedup chính xác toàn lịch sử có cùng mức state không?

**Đáp án:** Không. Tổng theo account có thể chỉ giữ 10 accumulator; dedup có thể phải giữ thông tin của 100 triệu ID hoặc dùng kho/thuật toán ngoài bộ nhớ. Bộ nhớ phụ thuộc **loại state**, không chỉ số nhóm.

**Bài 8 — Phân tán.** Chuyển từ 2 worker lên 8 worker, bản ghi của tài khoản A chuyển sang worker mới nhưng tổng đã lưu ở worker cũ. Cần làm gì?

**Đáp án:** Redistribute/restore **keyed state** nhất quán với partition mapping và source progress. Không được để hai worker xuất hai tổng độc lập cho cùng khóa.

**Bài 9 — Correction.** Khoản PAY-1 rev1 là 100000 VND, rev2 thay thành 80000 VND. Vì sao không thể chỉ coi rev2 là một khoản thu mới?

**Đáp án:** Nếu revision là snapshot thay thế, cộng rev1 và rev2 sẽ thành 180000 sai. Phải rút đóng góp cũ và áp dụng đóng góp mới hoặc tái tính state, theo định nghĩa delta/snapshot trong hợp đồng.

---

**Ghi nhớ:** **Không trạng thái** nghĩa là có thể xử lý từng bản ghi bằng một phép biến đổi dựa vào chính bản ghi và hợp đồng đã chốt; **có trạng thái** nghĩa là kết quả phụ thuộc thông tin được ghi nhớ hoặc tra cứu từ những bản ghi/trạng thái khác. Với DATA_PROCESSING, phần khó không chỉ là dùng `map`, `filter`, `groupingBy` hay `join`, mà còn là thiết kế **khóa, vòng đời state, bộ nhớ, event time, checkpoint, tính idempotent và đối soát** để xử lý đúng khi dữ liệu lớn, không theo thứ tự hoặc bị phát lại.
