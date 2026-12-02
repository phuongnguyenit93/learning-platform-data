# Chia dữ liệu thành các nhóm xử lý theo điều kiện

> **Chương:** Lọc và định tuyến  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **phân nhánh theo điều kiện** (conditional routing) và phân biệt nó với **lọc bản ghi**, **gom nhóm để tổng hợp** và **phân vùng để xử lý song song**.
2. Thiết kế tập quy tắc để bản ghi đi tới **đúng một nhánh** (exclusive routing) hoặc **nhiều nhánh đồng thời** (multicast/fan-out), kèm điều kiện ưu tiên và nhánh mặc định.
3. Xác định điều kiện dựa trên **hợp đồng dữ liệu**: loại sự kiện, trạng thái, giá trị, định danh, đơn vị, thời gian, phiên bản và dữ liệu tham chiếu.
4. Xử lý rõ ràng các bản ghi **không hợp lệ, không khớp quy tắc, khớp nhiều quy tắc, trùng lặp, đến muộn hoặc gặp lỗi ở nhánh đích**.
5. Thực hiện ví dụ phân nhánh bằng **Java 17, Collections và Stream API**; đo số bản ghi vào/ra từng nhánh và kiểm chứng tính đúng đắn.
6. Hiểu khi nào phải dùng **state, checkpoint, backpressure, phân vùng theo khóa và giao dịch/idempotency** trong micro-batch, streaming hoặc xử lý phân tán.

## 2. Bài toán thực tế: một luồng sự kiện, nhiều công việc

Giả sử hệ thống thanh toán cung cấp sự kiện có các trường:

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `eventId` | Định danh ổn định của một sự kiện, dùng nhận diện lần gửi lại | EVT-101 |
| `eventType` | Loại sự kiện nghiệp vụ | CAPTURED, FAILED |
| `accountId` | Tài khoản liên quan | A01 |
| `eventTime` | Thời điểm sự kiện xảy ra, định dạng UTC | 2026-11-29T10:00:05Z |
| `amountVnd` | Số tiền VND của giao dịch/số tiền thử thanh toán theo hợp đồng | 100000 |
| `currency` | Mã đơn vị tiền | VND |

Hệ thống cần thực hiện các nhiệm vụ khác nhau:

- **AGGREGATE:** đưa sự kiện đã thu tiền (`CAPTURED`) vào pipeline tính tổng tiền theo tài khoản/phút.
- **RISK_REVIEW:** gửi thêm sự kiện `CAPTURED` có số tiền **từ 10.000.000 VND trở lên** tới bước rà soát rủi ro.
- **FAILURE_MONITOR:** theo dõi sự kiện thanh toán thất bại (`FAILED`); không cộng tiền thử thanh toán vào doanh số đã thu.
- **AUDIT:** ghi dấu các sự kiện hợp lệ phục vụ truy vết và đối soát, theo quy định quyền truy cập.
- **QUARANTINE:** cách ly sự kiện thiếu trường bắt buộc, sai schema, sai kiểu hoặc ngoài phạm vi đơn vị tiền được hỗ trợ.

Bốn sự kiện minh họa:

| Sự kiện | Loại | Số tiền | Hợp lệ? | Nhánh được nhận |
| --- | --- | ---: | --- | --- |
| EVT-101 | CAPTURED | 100.000 VND | Có | AGGREGATE, AUDIT |
| EVT-102 | CAPTURED | 12.000.000 VND | Có | AGGREGATE, RISK_REVIEW, AUDIT |
| EVT-103 | FAILED | 50.000 VND | Có | FAILURE_MONITOR, AUDIT |
| EVT-104 | CAPTURED | 80.000 **USD** | Không, ngoài phạm vi ví dụ | QUARANTINE |

Ở đây **EVT-102 được chuyển đến ba đích có chủ đích**. Số bản ghi nhận ở các nhánh có thể lớn hơn số sự kiện nguồn, vì đó là **fan-out hợp lệ**, không tự động có nghĩa dữ liệu trùng lặp.

Hình dung đường đi:

~~~mermaid
flowchart LR
    S["Nguồn sự kiện"] --> V["Parse, validate, normalize"]
    V -->|"Hợp lệ"| R["Bộ định tuyến theo quy tắc"]
    V -->|"Không hợp lệ"| Q["QUARANTINE"]
    R -->|"CAPTURED"| A["AGGREGATE"]
    R -->|"CAPTURED và giá trị >= ngưỡng"| H["RISK_REVIEW"]
    R -->|"FAILED"| F["FAILURE_MONITOR"]
    R -->|"Mọi sự kiện hợp lệ"| U["AUDIT"]
~~~

**Ràng buộc nghiệp vụ rất quan trọng:** sự kiện đã thu tiền có giá trị lớn vẫn phải vào nhánh tổng hợp, ngoài nhánh rà soát. Nếu dùng một chuỗi `if/else if` sai thứ tự khiến giao dịch lớn **chỉ** vào RISK_REVIEW, báo cáo tiền đã thu sẽ thiếu giao dịch đó.

## 3. Phân biệt lọc, định tuyến, gom nhóm và phân vùng

Bốn thao tác thường dùng điều kiện hoặc khóa nhưng có **đích đến và ngữ nghĩa khác nhau**.

| Thao tác | Câu hỏi giải quyết | Kết quả đặc trưng |
| --- | --- | --- |
| **Filter** | Bản ghi này có được tiếp tục đi qua pipeline không? | Giữ hoặc loại bản ghi |
| **Conditional routing** | Bản ghi này đi tới nhánh xử lý nào? | Một hoặc nhiều đích xử lý |
| **Group-by / aggregation** | Các bản ghi nào cùng khóa để tính chung? | Các nhóm, bộ cộng dồn hoặc kết quả tổng hợp |
| **Partitioning** | Worker/phân vùng nào nhận khóa này? | Phân phối tải và đồng vị trí trạng thái |
| **Join** | Bản ghi này kết hợp với bản ghi nào ở nguồn khác? | Bản ghi kết hợp; có thể tăng số hàng |

Ví dụ cùng một sự kiện `CAPTURED`:

1. `filter` chọn các sự kiện đã thu tiền.
2. `route` đưa nó tới **AGGREGATE**, có thể đồng thời gửi **RISK_REVIEW**.
3. `groupBy(accountId, minuteWindow)` trong nhánh AGGREGATE tính tổng.
4. `partitionBy(accountId)` đưa các sự kiện của cùng tài khoản vào cùng phân vùng xử lý trạng thái, nếu hạ tầng dùng quy tắc đó.

**Định tuyến** là việc chọn **đường xử lý**. Nó không có nghĩa tự động tổng hợp bản ghi, cũng không nhất thiết tạo một phân vùng vật lý riêng. Một nhánh có thể được xử lý trong cùng JVM, bằng một hàng đợi riêng, một topic, một bảng kết quả hoặc một dịch vụ khác.

## 4. Hai kiểu phân nhánh: độc quyền và đa đích

### 4.1. Định tuyến độc quyền (exclusive routing)

**Mỗi bản ghi thuộc đúng một nhánh** trong một bộ quy tắc. Thường dùng với lựa chọn trạng thái cuối cùng:

~~~text
if record invalid       -> QUARANTINE
else if event CAPTURED  -> CAPTURED_PROCESSING
else if event FAILED    -> FAILURE_MONITOR
else                    -> UNSUPPORTED_EVENT
~~~

Lúc này cần quyết định **thứ tự ưu tiên**. Ví dụ, kiểm tra dữ liệu hợp lệ phải xảy ra trước phép so ngưỡng số tiền. Nếu điều kiện chồng lấn, một bản ghi phải có cách chọn **duy nhất, có thể dự đoán**.

Ví dụ phân chia điểm ưu tiên:

~~~text
score >= 90           -> PRIORITY_HIGH
70 <= score < 90      -> PRIORITY_MEDIUM
score < 70            -> PRIORITY_LOW
score null/invalid    -> QUARANTINE
~~~

Các khoảng **không chồng lấn**. Điểm đúng 90 đi nhánh HIGH, điểm đúng 70 đi nhánh MEDIUM; phải kiểm thử giá trị tại **ranh giới**.

### 4.2. Định tuyến đa đích (fan-out/multicast)

**Một bản ghi có thể đi tới nhiều nhánh** vì các nhiệm vụ độc lập cùng cần sử dụng nó.

Ví dụ các quy tắc:

~~~text
Nếu hợp lệ                            -> AUDIT
Nếu CAPTURED                          -> AGGREGATE
Nếu CAPTURED và amountVnd >= 10000000 -> RISK_REVIEW
Nếu FAILED                            -> FAILURE_MONITOR
Nếu sai dữ liệu                       -> QUARANTINE (chỉ nhánh lỗi)
~~~

Các điều kiện được đánh giá **độc lập**, tạo tập đích. Khi cần gửi cùng một đích theo nhiều quy tắc, nên hợp nhất đích bằng **set** hoặc cơ chế tương đương, để không tự phát ra hai bản sao không mong muốn trong **cùng một lượt quyết định**.

Fan-out không đồng nghĩa phải sao chép payload đầy đủ tới mọi nơi. Có thể gửi **sự kiện tham chiếu với khóa ổn định** hoặc payload rút gọn theo hợp đồng riêng cho từng consumer. Ví dụ hệ thống cảnh báo có thể chỉ cần `eventId`, `accountId`, `amountVnd` và `eventTime`; không tự động được phép nhận mọi trường nhạy cảm của sự kiện gốc.

### 4.3. So sánh nhanh

| Tiêu chí | Exclusive | Fan-out |
| --- | --- | --- |
| Số đích mỗi record hợp lệ | Đúng một trong phạm vi phân loại | Một hoặc nhiều, có thể là zero nếu hợp đồng cho phép |
| Kiểm tra tính đầy đủ | Tổng số record của các nhánh bằng số input đã phân loại | Số bản sao gửi đi có thể vượt input |
| Quy tắc chồng lấn | Cần ưu tiên hoặc làm điều kiện loại trừ nhau | Có thể cố ý chồng lấn |
| Ví dụ | Phân loại trạng thái đơn: hợp lệ / lỗi / không hỗ trợ | Vừa cập nhật báo cáo, vừa audit và cảnh báo |
| Rủi ro | Nhánh trước nuốt mất bản ghi của nhánh sau | Ghi trùng ở cùng đích, chậm một nhánh ảnh hưởng toàn luồng |

Không trộn hai kiểu một cách tùy tiện: trước tiên có thể **exclusive** để chia **hợp lệ / không hợp lệ**, rồi **fan-out** các sự kiện hợp lệ tới những nhánh nghiệp vụ.

## 5. Viết điều kiện từ hợp đồng dữ liệu

### 5.1. Từ yêu cầu nghiệp vụ đến predicate

**Predicate** là hàm trả lời một điều kiện đúng hay sai đối với một bản ghi đã được chuẩn hóa.

Ví dụ:

~~~text
isCaptured(e) = e.eventType == CAPTURED
isFailed(e)   = e.eventType == FAILED
isHighValue(e)= e.eventType == CAPTURED
                AND e.currency == VND
                AND e.amountVnd >= 10000000
~~~

Điều kiện `amountVnd >= 10000000` **chỉ có nghĩa** khi số tiền có đơn vị VND và là **số nguyên hợp lệ**. Nếu nhập từ nguồn có `amountInCents` hoặc `currency=USD`, một phép so sánh số học trực tiếp sẽ dẫn đến phân loại sai.

Quy tắc định tuyến phải quy định:

| Thành phần | Câu hỏi cần xác nhận |
| --- | --- |
| **Nguồn dữ liệu** | Trường do hệ thống nào xác nhận? Đã qua schema validation chưa? |
| **Kiểu và nullability** | Trường có thể null/missing/sai kiểu không? Nếu có, nhánh nào xử lý? |
| **Ngữ nghĩa** | `FAILED` là thanh toán thất bại hay một loại lỗi truyền dữ liệu? |
| **Đơn vị và miền giá trị** | VND hay loại tiền khác? Ngưỡng tính cả giá trị bằng ngưỡng? |
| **Phiên bản hợp đồng** | Producer có thay tên/kiểu/ý nghĩa trường không? |
| **Thứ tự ưu tiên** | Có quy tắc bao phủ nhau? Có nhánh mặc định? |
| **Số đích mong đợi** | Exclusive hay fan-out? Có được phép không có đích? |
| **Phân biệt thời gian** | Điều kiện dùng event time, ingestion time hay processing time? |
| **Tính lặp lại an toàn** | Kết quả có ổn định khi replay cùng sự kiện không? |

### 5.2. Bản ghi sai không được ép thành điều kiện “false” một cách mù quáng

Giả sử sự kiện thiếu `amountVnd`. Nếu code viết:

~~~java
// Dễ làm sai hợp đồng nếu null được hiểu là 0.
long amount = rawAmount == null ? 0L : rawAmount;
boolean highValue = amount >= 10_000_000L;
~~~

Bản ghi thiếu số tiền sẽ bị phân loại là “không giá trị cao” thay vì **không đủ dữ liệu để quyết định**. Với khoản thu, thiếu số tiền còn khiến việc tính tổng sai. Vì vậy:

- **Dữ liệu hợp lệ nhưng không khớp quy tắc**: chuyển nhánh mặc định hoặc bỏ qua có thống kê, theo hợp đồng.
- **Dữ liệu không hợp lệ**: đưa vào quarantine/reject hoặc dừng xử lý, theo chính sách.
- **Hệ thống đích tạm thời lỗi**: retry hoặc điều tiết tải; không nên xem như dữ liệu nguồn sai.

Các nhóm lỗi có cách khắc phục khác nhau. Việc gửi tất cả lỗi vào cùng một “nhánh bỏ qua” khiến khó đối soát và có thể mất dữ liệu.

### 5.3. Nhánh mặc định và khả năng bao phủ

Với exclusive routing, mọi trạng thái hợp lệ phải khớp **một nhánh hoặc một nhánh mặc định đã định nghĩa rõ**. Ví dụ nếu nguồn bất ngờ thêm `REFUNDED`:

- Nếu pipeline **chưa hỗ trợ loại sự kiện đó**, chuyển `UNSUPPORTED_EVENT` hoặc quarantine tùy hợp đồng.
- Nếu pipeline cho phép bỏ qua theo phạm vi KPI, ghi rõ `REFUNDED` là ngoài phạm vi, **đếm số bị lọc**.
- Nếu sự kiện mới làm thay đổi ý nghĩa chỉ tiêu, phải cập nhật quy tắc và phiên bản hợp đồng; không tự gộp vào `FAILED`.

Với fan-out, cần quy định trường hợp **không có nhánh nào nhận**. Trong ví dụ này, mọi bản ghi hợp lệ luôn vào **AUDIT**, nên tập đích của bản ghi hợp lệ không rỗng. Đây là một bất biến dễ kiểm chứng.

## 6. Java 17: bộ định tuyến đa đích có validation

Ví dụ sau là một chương trình **tự chứa** mô phỏng tập sự kiện nhỏ. Nó dùng **record**, **enum**, **EnumSet**, **Stream API** và **Collectors** để minh họa phân nhánh độc lập. Mọi sự kiện được kiểm tra trước; bản lỗi chỉ đi QUARANTINE, bản hợp lệ có thể đi một hoặc nhiều nhánh.

Đối với ví dụ này, giả định `eventId` đại diện cho một sự kiện duy nhất, số tiền là số nguyên VND, sự kiện `CAPTURED` có số tiền dương và `FAILED` có thể mang giá trị thử thanh toán không âm. Chương trình **chưa xử lý dedup** qua các lần chạy hoặc ghi tới hệ thống ngoài.

~~~java
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Collectors;

public class ConditionalRoutingExample {
    enum EventType {
        CAPTURED, FAILED
    }

    enum Destination {
        AGGREGATE,
        RISK_REVIEW,
        FAILURE_MONITOR,
        AUDIT,
        QUARANTINE
    }

    record RawEvent(
        String eventId,
        String eventType,
        String accountId,
        String occurredAt,
        String amountVnd,
        String currency
    ) {}

    record PaymentEvent(
        String eventId,
        EventType eventType,
        String accountId,
        Instant eventTime,
        long amountVnd
    ) {}

    record RoutingDecision(
        String eventId,
        PaymentEvent event,
        Set<Destination> destinations,
        String errorCode
    ) {}

    static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("MISSING_" + field);
        }
        return value;
    }

    static PaymentEvent validate(RawEvent raw) {
        String id = required(raw.eventId(), "EVENT_ID");
        String account = required(raw.accountId(), "ACCOUNT_ID");

        EventType type;
        try {
            type = EventType.valueOf(
                required(raw.eventType(), "EVENT_TYPE")
            );
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException(
                "INVALID_EVENT_TYPE", ex
            );
        }

        if (!"VND".equals(required(raw.currency(), "CURRENCY"))) {
            throw new IllegalArgumentException("UNSUPPORTED_CURRENCY");
        }

        long amount;
        try {
            amount = Long.parseLong(
                required(raw.amountVnd(), "AMOUNT_VND")
            );
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                "INVALID_AMOUNT", ex
            );
        }

        if (amount < 0 || (type == EventType.CAPTURED && amount == 0)) {
            throw new IllegalArgumentException("INVALID_AMOUNT_RANGE");
        }

        Instant time;
        try {
            time = Instant.parse(
                required(raw.occurredAt(), "OCCURRED_AT")
            );
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException(
                "INVALID_EVENT_TIME", ex
            );
        }

        return new PaymentEvent(id, type, account, time, amount);
    }

    static Set<Destination> routesFor(PaymentEvent event) {
        // Áp dụng nhiều điều kiện độc lập (fan-out).
        EnumSet<Destination> routes =
            EnumSet.of(Destination.AUDIT);

        switch (event.eventType()) {
            case CAPTURED -> {
                routes.add(Destination.AGGREGATE);
                if (event.amountVnd() >= 10_000_000L) {
                    routes.add(Destination.RISK_REVIEW);
                }
            }
            case FAILED ->
                routes.add(Destination.FAILURE_MONITOR);
        }
        return Set.copyOf(routes);
    }

    static RoutingDecision decide(RawEvent raw) {
        try {
            PaymentEvent event = validate(raw);
            return new RoutingDecision(
                event.eventId(), event, routesFor(event), null
            );
        } catch (IllegalArgumentException ex) {
            // Chỉ xuất ID và mã lỗi; dữ liệu gốc phải được
            // cách ly theo cơ chế bảo vệ riêng của nguồn.
            return new RoutingDecision(
                raw.eventId(),
                null,
                Set.of(Destination.QUARANTINE),
                ex.getMessage()
            );
        }
    }

    public static void main(String[] args) {
        List<RawEvent> input = List.of(
            new RawEvent(
                "EVT-101", "CAPTURED", "A01",
                "2026-11-29T10:00:05Z", "100000", "VND"
            ),
            new RawEvent(
                "EVT-102", "CAPTURED", "A01",
                "2026-11-29T10:00:40Z", "12000000", "VND"
            ),
            new RawEvent(
                "EVT-103", "FAILED", "B02",
                "2026-11-29T10:01:15Z", "50000", "VND"
            ),
            new RawEvent(
                "EVT-104", "CAPTURED", "A01",
                "2026-11-29T10:02:00Z", "80000", "USD"
            )
        );

        List<RoutingDecision> decisions = input.stream()
            .map(ConditionalRoutingExample::decide)
            .toList();

        decisions.forEach(decision ->
            System.out.println(
                decision.eventId() + " -> "
                    + decision.destinations().stream()
                        .sorted().toList()
            )
        );

        Map<Destination, Long> counts = decisions.stream()
            .flatMap(decision ->
                decision.destinations().stream()
            )
            .collect(Collectors.groupingBy(
                Function.identity(),
                () -> new EnumMap<>(Destination.class),
                Collectors.counting()
            ));

        long capturedAmount = decisions.stream()
            .filter(decision ->
                decision.destinations().contains(Destination.AGGREGATE)
            )
            .mapToLong(decision -> decision.event().amountVnd())
            .reduce(0L, Math::addExact);

        System.out.println("Counts: " + counts);
        System.out.println("Captured total: " + capturedAmount);
    }
}
~~~

Kết quả mong đợi:

~~~text
EVT-101 -> [AGGREGATE, AUDIT]
EVT-102 -> [AGGREGATE, RISK_REVIEW, AUDIT]
EVT-103 -> [FAILURE_MONITOR, AUDIT]
EVT-104 -> [QUARANTINE]
Counts: {AGGREGATE=2, RISK_REVIEW=1, FAILURE_MONITOR=1, AUDIT=3, QUARANTINE=1}
Captured total: 12100000
~~~

### 6.1. Phân tích các quyết định

- **`validate`** kiểm tra ID, account, loại sự kiện, đơn vị, số tiền và event time trước khi định tuyến. `USD` trong ví dụ không thuộc hợp đồng nên đến QUARANTINE.
- **`routesFor`** chỉ nhận một `PaymentEvent` đã hợp lệ, trả **tập đích**; đây là hàm thuần (pure function), có thể kiểm thử độc lập và tái hiện kết quả.
- **`EnumSet`** ngăn trùng tên đích trong cùng một quyết định. `Set.copyOf` cung cấp tập không sửa được cho consumer; thứ tự hiển thị được sắp xếp bằng `sorted()`.
- **AUDIT** được thêm cho mọi sự kiện hợp lệ, kể cả `FAILED`. **QUARANTINE** là nhánh độc quyền cho lỗi validation, không đồng thời đi AGGREGATE.
- **`flatMap`** mở rộng các quyết định đa đích thành các đích riêng để **đếm số thông điệp logic** cần gửi. Số lượt gửi có thể lớn hơn số event.
- **Captured total** chỉ lấy nhánh AGGREGATE. `FAILED` không phải khoản thu đã thành công; `EVT-102` được cộng **một lần** dù xuất hiện ở ba đích khác nhau.
- Ví dụ `toList()` chỉ phù hợp bộ dữ liệu nhỏ; nó **giữ toàn bộ quyết định trong bộ nhớ**. Với nguồn lớn, cần xử lý từng quyết định và ghi vào sink hoặc dùng buffer có giới hạn.

**Giới hạn của ví dụ:** không sử dụng broker, cơ sở dữ liệu hoặc checkpoint; không có schema registry, cơ chế dedup bền vững hay tác vụ gửi đa đích thật. Nếu một `eventId` xuất hiện hai lần trong input, code hiện tại sẽ tạo **hai RoutingDecision** tương ứng. Việc chống trùng khi phát lại là trách nhiệm cần bổ sung vào pipeline thực tế, không thể được giải quyết chỉ bằng `Set<Destination>`.

### 6.2. Nếu muốn chia nhánh độc quyền

Một pipeline khác có thể chỉ cần **một** nhánh theo mức ưu tiên:

~~~java
enum PriorityBucket {
    HIGH, NORMAL, INVALID
}

// Sau validation; ví dụ cho sự kiện CAPTURED:
static PriorityBucket classifyCaptured(Long amountVnd) {
    if (amountVnd == null || amountVnd < 0) {
        return PriorityBucket.INVALID;
    }
    if (amountVnd >= 10_000_000L) {
        return PriorityBucket.HIGH;
    }
    return PriorityBucket.NORMAL;
}
~~~

Đây là đoạn mã minh họa độc lập, không đưa thêm định nghĩa `enum` vào chương trình đầy đủ ở mục 6. Nó làm rõ **thứ tự kiểm tra** và điểm ranh giới. `10.000.000` vào HIGH; `9.999.999` vào NORMAL; null/âm vào INVALID. Với nghiệp vụ thu tiền trong ví dụ trước, còn cần điều kiện `CAPTURED > 0` trước khi áp dụng phân loại này.

## 7. SQL và Java Streams: diễn đạt điều kiện

### 7.1. `CASE WHEN` thường tạo một nhãn độc quyền

Ví dụ bảng đã được validate có các trường `event_type`, `amount_vnd` và `currency`:

~~~sql
SELECT
    event_id,
    CASE
        WHEN event_type = 'CAPTURED'
             AND amount_vnd >= 10000000
            THEN 'HIGH_CAPTURED'
        WHEN event_type = 'CAPTURED'
            THEN 'NORMAL_CAPTURED'
        WHEN event_type = 'FAILED'
            THEN 'FAILURE_MONITOR'
        ELSE 'UNSUPPORTED_EVENT'
    END AS route_name
FROM validated_payment_events
WHERE currency = 'VND';
~~~

`CASE` chọn **nhánh khớp đầu tiên** trong thứ tự điều kiện. Điều kiện giá trị cao phải đặt trước điều kiện tổng quát `CAPTURED`; nếu đảo lại, giao dịch giá trị cao đều có nhãn NORMAL_CAPTURED.

Đoạn SQL trên là ví dụ **gắn một nhãn route** cho bản ghi; nó **chưa thực hiện gửi** bản ghi tới nhiều bảng hay topic, và `WHERE currency='VND'` chỉ lọc dữ liệu. Nếu giá trị tiền sai hoặc thiếu, phải thực hiện validation/quarantine theo hợp đồng thay vì âm thầm để `CASE` rơi vào nhánh ELSE.

### 7.2. Fan-out có thể biểu diễn bằng nhiều nhánh truy vấn

Nếu một giao dịch CAPTURED có giá trị lớn cần được đưa vào **hai đầu ra**, có thể thiết kế hai phép chọn độc lập từ cùng dữ liệu đã validate:

~~~sql
-- Nhánh tổng hợp: tất cả khoản đã thu.
SELECT event_id, account_id, occurred_at, amount_vnd
FROM validated_payment_events
WHERE event_type = 'CAPTURED';

-- Nhánh rà soát: tập con của các khoản đã thu.
SELECT event_id, account_id, occurred_at, amount_vnd
FROM validated_payment_events
WHERE event_type = 'CAPTURED'
  AND amount_vnd >= 10000000;
~~~

Bản ghi xuất hiện ở **cả hai result set** là chủ ý nghiệp vụ. Nếu ghi hai kết quả vào **cùng một bảng mà không có khóa phân biệt loại đích**, sẽ có nguy cơ trùng dữ liệu; cần tách sink hoặc giữ `routeName`/khóa xuất bản thích hợp.

### 7.3. Predicate trong Stream API

Với `List<PaymentEvent>` đã chuẩn hóa, biểu thức sau có thể tạo một tập con:

~~~java
List<PaymentEvent> captured = events.stream()
    .filter(e -> e.eventType() == EventType.CAPTURED)
    .toList();
~~~

Đây chỉ là ví dụ **dùng các kiểu đã định nghĩa ở mục 6 trong cùng lớp/phạm vi**, không phải chương trình độc lập. Nếu cần mọi nhánh, có thể tạo **RoutingDecision** một lần cho mỗi record và mở rộng `destinations` bằng `flatMap` như ở mục 6. Tránh chạy lại validation và gọi API ngoài nhiều lần trong các predicate vì chúng có thể gây chênh lệch giữa các nhánh.

## 8. Ranh giới trách nhiệm và cách xử lý lỗi

Một nhánh định tuyến nên có **hợp đồng đầu vào/đầu ra riêng**. Ví dụ:

| Nhánh | Điều kiện nhận | Output / sink | Lỗi đặc trưng |
| --- | --- | --- | --- |
| AGGREGATE | CAPTURED hợp lệ | Dữ liệu đầu vào cho tổng theo tài khoản/phút | Lỗi state/window, sink không ghi được |
| RISK_REVIEW | CAPTURED hợp lệ, từ ngưỡng rủi ro | Hàng đợi rà soát với ID/metadata vừa đủ | Consumer chậm, gửi cảnh báo lặp |
| FAILURE_MONITOR | FAILED hợp lệ | Hàng đợi thống kê thất bại | Không có độ trễ mong muốn, lỗi phân loại |
| AUDIT | Mọi sự kiện hợp lệ | Sổ truy vết có quyền truy cập | Ghi thiếu, rò rỉ trường không được phép |
| QUARANTINE | Bản ghi không hợp lệ/không hỗ trợ | Kho cách ly và mã lỗi, thời gian, ID nguồn | Dữ liệu độc hại, lưu vô hạn, không xử lý lại |

### 8.1. Ba nhóm lỗi không nên gộp làm một

1. **Lỗi nội dung (data error):** sai schema, thiếu trường bắt buộc, đơn vị tiền không hỗ trợ. Có thể cách ly để điều tra hoặc sửa nguồn.
2. **Lỗi tạm thời của hệ thống (transient error):** mạng lỗi, broker hoặc sink quá tải. Cần retry có giới hạn, backoff, điều tiết hoặc phát lại từ offset.
3. **Lỗi quy tắc nghiệp vụ (rule conflict/drift):** thay đổi định nghĩa trạng thái, thêm loại event mới, hai quy tắc exclusive cùng khớp nhưng chưa công bố ưu tiên. Cần giám sát, cập nhật contract và xác nhận owner.

Nếu gửi lại liên tục một record sai cố định, có thể tạo **poison message** khiến một partition không tiến triển. Nếu bỏ toàn bộ lỗi ghi sink vào QUARANTINE và coi offset đã hoàn thành, có thể làm mất dữ liệu hợp lệ. Đường lỗi phải phản ánh **nguyên nhân và khả năng khôi phục**.

### 8.2. Dữ liệu nhạy cảm và phân quyền

Các nhánh khác nhau có nhu cầu dữ liệu khác nhau. Ví dụ nhánh RISK_REVIEW cần số tiền và một định danh tham chiếu, còn nhánh AGGREGATE chỉ cần trường để tổng hợp. Không nên gửi toàn bộ thông tin khách hàng nhạy cảm tới mọi consumer chỉ vì có fan-out.

Áp dụng **projection theo allowlist** ở ranh giới từng đích, giới hạn quyền truy cập và lưu vết. Log lỗi nên chứa mã lỗi, `eventId`, version và vị trí nguồn thay cho việc in nguyên payload; kho QUARANTINE nếu giữ raw phải có bảo vệ và thời hạn lưu phù hợp.

## 9. Đảm bảo không bỏ sót hoặc cộng trùng khi chạy lại

### 9.1. Duy trì quyết định định tuyến ổn định

Một quyết định định tuyến nên phụ thuộc vào **các thuộc tính đã xác thực và phiên bản quy tắc rõ ràng**. Ví dụ, nếu ngưỡng RISK_REVIEW đổi từ 10 triệu lên 5 triệu VND:

- Sự kiện cũ chạy lại với **ruleVersion cũ** cần cho cùng quyết định như trước, nếu mục tiêu là tái dựng lịch sử.
- Nếu mục tiêu là **tính lại theo quy tắc mới**, phải công bố phạm vi backfill và xử lý idempotency/output version để không gửi cảnh báo sai hoặc nhân bản kết quả.
- Quy tắc dùng **giờ hệ thống hiện tại** có thể làm kết quả khác nhau giữa lần xử lý và replay; cần quy định rõ thời gian nào được dùng.

Có thể biểu diễn khóa quyết định như `(eventId, ruleVersion)`. Điều này giúp kiểm tra phiên bản chính sách, nhưng **không tự giải quyết tính đúng một lần ở nhiều sink**.

### 9.2. At-least-once và fan-out

Giả sử EVT-102 cần gửi tới AGGREGATE, RISK_REVIEW và AUDIT. Hệ thống ghi thành công AGGREGATE và AUDIT nhưng **chết trước khi xác nhận RISK_REVIEW**.

Khi phát lại, có thể xảy ra:

- AGGREGATE nhận EVT-102 lần nữa và **cộng đôi** nếu sink chỉ thực hiện “cộng thêm”.
- AUDIT ghi hai dòng cho cùng event nếu thiếu khóa idempotency.
- RISK_REVIEW nhận bản đầu tiên hoặc bản gửi lại, có thể phát cảnh báo lặp.

Một thiết kế an toàn có thể sử dụng:

1. **Khóa sự kiện ổn định:** `eventId` hoặc khóa nghiệp vụ kèm revision khi dữ liệu có cập nhật.
2. **Khóa bản giao có đích:** ví dụ `(eventId, destination, ruleVersion)` nếu phù hợp với cách quản lý kết quả và replay.
3. **Outbox/transactional publish** trong phạm vi hạ tầng cho phép để không mất quyết định sau khi cập nhật trạng thái nguồn.
4. **Mỗi consumer idempotent:** sink dùng upsert/unique key, trạng thái đã xử lý hoặc cơ chế giao dịch/checkpoint nhất quán.
5. **Quan sát và đối soát từng nhánh:** trạng thái đã nhận, thành công, lỗi retry và DLQ theo đích.

**Exactly-once end-to-end** không tự xuất hiện chỉ vì bộ định tuyến tạo một `RoutingDecision` cho mỗi bản ghi hoặc framework hỗ trợ checkpoint nội bộ. Phải xác nhận tính nhất quán qua **nguồn, trạng thái, đường gửi và từng sink**.

### 9.3. Fan-out không phải dữ liệu bị trùng

Với bốn sự kiện mẫu:

~~~text
Nguồn:                   4 sự kiện
  Hợp lệ:                3 sự kiện
  Không hợp lệ:          1 sự kiện

Số lượt giao tới nhánh:
  AGGREGATE:             2
  RISK_REVIEW:           1
  FAILURE_MONITOR:       1
  AUDIT:                 3
  QUARANTINE:            1
  Tổng lượt giao logic:  8
~~~

**Không có mâu thuẫn giữa 4 sự kiện nguồn và 8 lượt giao logic.** Một sự kiện hợp lệ có thể thuộc nhiều nhánh; khi đối soát cần phân biệt **số sự kiện duy nhất** với **số lần gửi tới từng đích**.

Các bất biến quan trọng:

- Mỗi sự kiện nguồn qua validation được phân loại **hợp lệ hoặc không hợp lệ**, không đồng thời cả hai.
- Mọi sự kiện hợp lệ trong ví dụ có **AUDIT**; mọi sự kiện không hợp lệ chỉ đi **QUARANTINE**.
- Mọi `CAPTURED` hợp lệ có **AGGREGATE**; mọi `FAILED` hợp lệ có **FAILURE_MONITOR** và không có AGGREGATE.
- Mọi `CAPTURED` hợp lệ có `amountVnd >= 10_000_000` có **RISK_REVIEW**; dưới ngưỡng thì không.
- Trong một quyết định, **mỗi đích chỉ xuất hiện một lần**, dù có nhiều điều kiện dẫn đến cùng đích.

## 10. Event time, cửa sổ và điều kiện phụ thuộc trạng thái

Các ví dụ đến đây dùng điều kiện **trên một bản ghi**, có thể tính độc lập. Một số quy tắc cần **trạng thái qua nhiều sự kiện**, ví dụ “tài khoản có từ ba giao dịch thất bại trở lên trong năm phút” hoặc “tổng giao dịch vượt 50 triệu VND trong một cửa sổ”.

### 10.1. Quy tắc theo cửa sổ là một phép tổng hợp trước khi định tuyến

~~~text
Dòng sự kiện FAILED
    -> nhóm theo accountId
    -> cửa sổ event time 5 phút
    -> đếm số thất bại hợp lệ
    -> nếu count >= 3 -> ALERT
       ngược lại     -> chỉ cập nhật state
~~~

Đây không còn là predicate `filter` thuần túy trên một sự kiện. Cần định nghĩa **khóa trạng thái, cửa sổ, sự kiện đến muộn, chính sách đóng cửa sổ và cách xử lý cập nhật kết quả**.

Không nên dùng `List.stream().filter(...)` với biến đếm toàn cục chia sẻ giữa nhiều luồng mà không có thiết kế đồng bộ; kết quả có thể phụ thuộc thứ tự và concurrency. Trong hệ thống phân tán, trạng thái theo `accountId` phải được phân vùng/đồng bộ nhất quán.

### 10.2. Event time khác processing time

Giả sử giao dịch xảy ra lúc 10:00:55 UTC nhưng đến bộ xử lý lúc 10:02:20 UTC. Nếu quy tắc “đếm thất bại trong phút giao dịch”, phải dùng **event time** từ nguồn đã được xác thực. Nhóm theo giờ nhận sẽ đặt sự kiện vào phút 10:02, thay đổi kết quả cảnh báo.

Với streaming, watermark thường hỗ trợ quyết định thời điểm phát/chốt cửa sổ dựa trên tiến triển thời gian sự kiện; **nó không chứng minh tất cả dữ liệu cũ đã đến**. Khi sự kiện đến muộn sau khi đã gửi cảnh báo, phải có chính sách **cập nhật/rút cảnh báo, phát bổ sung, cách ly hoặc backfill**. Ngưỡng và phiên bản quy tắc phải được lưu để giải thích vì sao cảnh báo được phát.

### 10.3. Khi dùng dữ liệu tham chiếu để định tuyến

Ví dụ “khách thuộc nhóm VIP đi nhánh ưu tiên” cần **join** với dữ liệu nhóm khách hàng. Phải xác định nhóm VIP theo:

- **Trạng thái hiện tại** của khách khi xử lý sự kiện.
- **Trạng thái có hiệu lực tại event time** của giao dịch (temporal/as-of join).
- **Snapshot đã chốt** theo ngày/phiên báo cáo.

Ba lựa chọn có thể cho các đích khác nhau khi nhóm khách hàng thay đổi. Nếu không tìm được khóa join hoặc có hai bản ghi tham chiếu cùng hiệu lực, bộ định tuyến cần quy tắc chờ, nhánh lỗi hoặc ưu tiên đã phê duyệt; không tự đoán nhóm.

## 11. Chạy trên batch, micro-batch và hệ thống phân tán

### 11.1. Batch

Với batch, có thể đọc tập dữ liệu trong phạm vi cố định, validate và tách thành các tệp/bảng theo nhánh. Cần quản lý:

- **Manifest nguồn và phiên bản quy tắc** để chạy lại được.
- **Ghi kết quả xác định**: overwrite/upsert theo phạm vi hoặc khóa, tránh append nhân đôi khi rerun.
- **Đối soát** số sự kiện duy nhất và số lượt giao ở từng nhánh.
- **Publish an toàn**: không công bố tệp kết quả đang ghi dở là hoàn tất.

Nếu một job chứa 100 triệu bản ghi, không nên dùng `groupingBy(route, toList())` để giữ mọi bản ghi trong heap. Có thể route từng record, ghi buffer nhỏ ra từng sink hoặc tạo các phân vùng trung gian.

### 11.2. Micro-batch

Micro-batch xử lý các sự kiện theo những lô nhỏ liên tiếp. Nhánh đích có thể nhận nhiều lô có cùng khóa/cửa sổ; các quy tắc phải nhất quán giữa các lô hoặc được gắn phiên bản cụ thể.

**Batch size** chỉ giới hạn kích thước một lượt thực thi, không tự bảo đảm tổng bộ nhớ thấp nếu nhiều lô được giữ chờ ghi. Cần giới hạn số lô chạy đồng thời, số bản ghi đang đợi, khả năng retry và bộ nhớ trạng thái của phép join/window sau định tuyến.

### 11.3. Streaming và phân tán

Khi sự kiện đến liên tục, bộ định tuyến thường làm việc trên mỗi bản ghi và phân phối qua nhiều sink/topic. Các câu hỏi thiết kế chính:

| Câu hỏi | Quyết định cần đưa ra |
| --- | --- |
| **Ordering** | Có cần giữ thứ tự theo `accountId`, `paymentId` hay chỉ theo partition? |
| **Partition key** | Sự kiện của cùng một khóa có được gửi tới cùng worker để dùng state không? |
| **Fan-out** | Các nhánh gửi đồng bộ hay bất đồng bộ? Có nhánh nào bắt buộc thành công trước khi commit? |
| **Retry** | Lỗi tạm thời ở một nhánh có buộc phát lại cả sự kiện cho các nhánh khác không? |
| **Backpressure** | Consumer chậm có làm toàn bộ pipeline đứng lại hay được cách ly bằng buffer bền vững? |
| **Checkpoint** | Trạng thái định tuyến và tiến trình ghi từng nhánh được khôi phục thế nào? |
| **Rule deployment** | Các worker dùng cùng phiên bản quy tắc hay có giai đoạn chồng phiên bản được quản lý? |

Ví dụ nếu AGGREGATE xử lý ổn định 10.000 sự kiện/giây nhưng RISK_REVIEW chỉ xử lý được 200 sự kiện/giây, không thể đơn giản tạo **queue vô hạn trong RAM** cho nhánh rủi ro. Có thể dùng hàng đợi bền vững, giới hạn số thông điệp đang bay, consumer scale-out hoặc tạm dừng nguồn theo chính sách. Nếu sự kiện rủi ro không chiếm toàn bộ đầu vào, cần đo **tốc độ thực của từng nhánh**, không lấy tổng tốc độ nguồn làm tốc độ mọi đích.

Một nhánh chậm có ảnh hưởng tới các nhánh khác hay không phụ thuộc cách triển khai (fan-out đồng bộ, queue chung, broker riêng, checkpoint chung, v.v.). Phải mô tả rõ hành vi khi **một sink thất bại còn các sink khác đã thành công**.

### 11.4. Phân vùng theo khóa khác với nhóm điều kiện

Giả sử RISK_REVIEW được chia thành 8 partition theo `accountId`. Việc **route vào RISK_REVIEW** trả lời “có cần rà soát hay không”; việc **hash accountId ra partition** trả lời “worker nào xử lý trạng thái của tài khoản”.

Nếu đổi hàm hash hoặc số partition, cần cân nhắc thứ tự, phân phối trạng thái và khả năng replay. Đặc biệt, một tài khoản nóng có thể tạo lệch tải; chia luồng ở mức route không tự giải quyết skew bên trong từng nhánh.

## 12. Kiểm thử và quan sát pipeline phân nhánh

### 12.1. Ma trận kiểm thử quy tắc

| Tình huống | Kỳ vọng | Lỗi cần phát hiện |
| --- | --- | --- |
| CAPTURED 100.000 VND | AGGREGATE, AUDIT | Nhầm thành sự kiện giá trị cao |
| CAPTURED 9.999.999 VND | AGGREGATE, AUDIT | Dùng sai phép so sánh `>`/`>=` |
| CAPTURED **10.000.000 VND** | AGGREGATE, RISK_REVIEW, AUDIT | Bỏ sót tại biên ngưỡng |
| CAPTURED 12.000.000 VND | AGGREGATE, RISK_REVIEW, AUDIT | Chỉ đi RISK_REVIEW rồi bỏ AGGREGATE |
| FAILED 50.000 VND | FAILURE_MONITOR, AUDIT | Cộng tiền thất bại vào tổng đã thu |
| Thiếu `eventId` | Chỉ QUARANTINE | Tự sinh ID rồi làm mất khả năng dedup |
| Sai số tiền hoặc sai thời gian | Chỉ QUARANTINE | Mặc định thành 0 hoặc giờ hiện tại |
| `currency=USD` ngoài hợp đồng | Chỉ QUARANTINE | So ngưỡng VND với USD |
| Event type mới chưa hỗ trợ | Nhánh không hỗ trợ/lỗi theo contract | Tự gộp vào FAILED hoặc CAPTURED |
| Cùng `eventId` được gửi lại | Định tuyến cùng đích; sink không gây hiệu ứng trùng | Alert/tổng ghi trùng sau replay |
| Một nhánh sink tạm thời lỗi | Retry/khôi phục theo chính sách từng đích | Mất một nhánh nhưng vẫn commit “thành công” |
| Đổi phiên bản ngưỡng | Replay/backfill có phiên bản và giải thích được | Cùng event sinh đích khác không kiểm soát |
| Cửa sổ nhận sự kiện muộn | Áp dụng correction/late-event policy | Gán sai cửa sổ hoặc bỏ sự kiện hợp lệ |
| Input tăng mạnh, một nhánh chậm | Queue/buffer giới hạn và số liệu lag | Heap tăng vô hạn do hàng đợi |

### 12.2. Đo lường phải phân biệt record với lượt gửi

Nên đo ít nhất:

- **Input count:** số bản ghi vật lý đã nhận, phân biệt số sự kiện duy nhất nếu có khóa ổn định.
- **Validation count:** hợp lệ, không hợp lệ và lý do lỗi.
- **Decision count:** số bản ghi đã được quyết định, số bản ghi khớp mỗi quy tắc.
- **Output count theo đích:** số quyết định gửi, số đã được xác nhận, số đang retry và số bị DLQ.
- **Fan-out factor:** tổng lượt gửi logic chia số bản ghi nguồn, có giải thích theo quy tắc.
- **Lag/backpressure:** độ trễ nguồn đến từng đích, queue depth, số lần pause, lỗi publish, retry age.
- **State/window:** số khóa/cửa sổ đang mở, dữ liệu muộn, kích thước checkpoint, thời gian phục hồi.
- **Rule drift:** các loại event hoặc schema version chưa hỗ trợ và thay đổi tỷ lệ phân nhánh bất thường.

Không kết luận “mất dữ liệu” chỉ vì tổng lượt gửi ở các nhánh lớn hơn input; cũng không kết luận “đầy đủ” chỉ vì một nhánh có số record lớn, trong khi nhánh khác có thể bị thiếu.

### 12.3. Đối soát tập ví dụ

Với bốn sự kiện ở mục 2:

~~~text
Số sự kiện nguồn:                   4
  Hợp lệ:                           3
  Không hợp lệ:                     1

Số lượt nhận theo nhánh:
  AGGREGATE:                        2
  RISK_REVIEW:                      1
  FAILURE_MONITOR:                  1
  AUDIT:                            3
  QUARANTINE:                       1
  Tổng lượt gửi logic:              8

Tổng tiền CAPTURED hợp lệ:
  EVT-101 + EVT-102 = 100000 + 12000000
                    = 12100000 VND
~~~

Nếu một yêu cầu khác cần **tổng số lần thanh toán thất bại**, hãy dùng nhánh FAILURE_MONITOR; số tiền **thử thanh toán** ở nhánh này không được cộng chung với `CAPTURED` trừ khi hợp đồng chỉ tiêu yêu cầu.

Các bất biến cần kiểm tra bằng **dữ liệu thực và hành vi sink**, không chỉ bằng kết quả `routesFor` trên danh sách nhỏ.

## 13. Bài tập vận dụng

**Bài 1 — Nhận diện fan-out.** Một giao dịch `CAPTURED` giá 15 triệu VND cần vừa cập nhật báo cáo, vừa ghi audit và rà soát rủi ro. Dùng `if/else if` theo thứ tự “rủi ro trước, báo cáo sau” có đúng không?

**Gợi ý đáp án:** Không. `else if` sẽ bỏ qua nhánh báo cáo sau khi đã khớp rủi ro. Dùng các điều kiện độc lập để tạo tập đích, hoặc thiết kế fan-out rõ ràng.

**Bài 2 — Phân biệt filter và route.** Một pipeline bỏ tất cả sự kiện `FAILED`, pipeline khác chuyển `FAILED` sang FAILURE_MONITOR. Hai pipeline khác nhau thế nào?

**Gợi ý đáp án:** Pipeline đầu **lọc bỏ** sự kiện khỏi luồng đó; pipeline sau **định tuyến** để một nhánh riêng tiếp tục xử lý. Chọn cách nào phải theo hợp đồng nghiệp vụ và yêu cầu đối soát.

**Bài 3 — Ranh giới điều kiện.** Quy tắc HIGH là `amountVnd >= 10_000_000`. Các giá trị 9.999.999, 10.000.000, 10.000.001 đi đâu?

**Đáp án:** 9.999.999 không vào HIGH; 10.000.000 và 10.000.001 vào HIGH. Nếu là CAPTURED hợp lệ trong fan-out của bài, cả ba vẫn vào AGGREGATE và AUDIT.

**Bài 4 — Dữ liệu bất thường.** Một record có `amountVnd=null` và `eventType=CAPTURED`. Có được mặc định 0 rồi đưa về nhánh NORMAL không?

**Gợi ý đáp án:** Không. Giá trị bắt buộc thiếu khiến record không đủ điều kiện phân loại. Đưa vào quarantine hoặc chính sách lỗi đã phê duyệt, thay vì tự tạo dữ kiện nghiệp vụ.

**Bài 5 — Lặp sau lỗi.** Bộ định tuyến đã gửi EVT-102 tới AGGREGATE rồi mất kết nối trước khi gửi tới AUDIT. Sau restart nguồn phát lại EVT-102. Làm sao tránh cộng đôi hoặc mất audit?

**Gợi ý đáp án:** Duy trì khóa `eventId` và trạng thái/đường gửi có khả năng replay; mỗi sink cần idempotency hoặc giao dịch/checkpoint nhất quán. Có thể dùng outbox và theo dõi xác nhận từng đích; chính xác end-to-end phải kiểm tra toàn chuỗi.

**Bài 6 — Điều kiện dựa trên thời gian.** Một cảnh báo yêu cầu “ít nhất 3 thất bại trong 5 phút theo event time”. Đây có phải predicate thuần túy trên một record không?

**Đáp án:** Không. Cần **group-by account**, **cửa sổ event time**, trạng thái đếm và chính sách dữ liệu muộn trước khi định tuyến quyết định cảnh báo.

**Bài 7 — Phân tán.** Một hệ thống tách bản ghi vào RISK_REVIEW rồi dùng `hash(accountId)` để chia 16 partition. Hai phép chia này có cùng ý nghĩa không?

**Đáp án:** Không. Định tuyến xác định **loại xử lý**; phân vùng xác định **nơi xử lý/đặt trạng thái** trong nhánh đó. Cần chọn khóa và giới hạn tải phù hợp.

---

**Ghi nhớ:** Chia dữ liệu thành nhóm xử lý theo điều kiện bắt đầu từ **hợp đồng dữ liệu và mục đích của từng đích**. Cần quyết định rõ **exclusive hay fan-out**, thứ tự/độ ưu tiên của quy tắc, nhánh mặc định, xử lý lỗi, khóa chống trùng và cách đối soát. Trên Java Collections/Stream API có thể minh họa bằng `filter`, `switch`, `EnumSet` và `flatMap`; khi triển khai batch, streaming hoặc phân tán phải bổ sung **backpressure, trạng thái, checkpoint và ghi đích idempotent** để giữ kết quả chính xác qua lỗi và phát lại.
