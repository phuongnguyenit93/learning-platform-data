# Đo số lượng và lý do dữ liệu bị loại ở mỗi nhánh

> **Chương:** Lọc và định tuyến  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Thiết kế cách ghi nhận số bản ghi được chấp nhận, bị lọc, lỗi, trùng, quá muộn và được chuyển tới từng nhánh; giữ được lý do loại bỏ, đối soát không thất thoát; vận dụng với Java Collections, Stream API, batch, streaming và hệ xử lý phân tán có trạng thái, cửa sổ thời gian, backpressure và phục hồi.

Một pipeline xử lý sự kiện thanh toán có thể hiển thị dòng nhật ký “đã xử lý 1 triệu bản ghi”, trong khi bảng doanh thu chỉ có 740 nghìn bản ghi hợp lệ. Khoảng chênh 260 nghìn có thể là dữ liệu chưa thanh toán, bản gửi lại, giao dịch quá muộn, lỗi định dạng hoặc thông điệp bị mất trước khi ghi xuống nơi nhận. Nếu không đo từng **nhánh** và **lý do**, ta không biết dữ liệu bị loại đúng theo hợp đồng hay bị thất thoát ngoài ý muốn.

Bài học này xây dựng một bộ phân loại có **đường ra minh bạch** cho mỗi bản ghi, tạo số liệu kiểm chứng được và liên hệ các chỉ số ấy với hoạt động của pipeline DATA_PROCESSING: chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp trong Java Collections/Stream API, sau đó mở rộng sang batch, streaming và phân tán.

## 1. Bài toán nghiệp vụ: Vì sao có 15 dòng nhưng chỉ 4 dòng được tính?

Giả sử một nguồn gửi sự kiện thanh toán. Pipeline cần:

- Chỉ tính những sự kiện thanh toán trạng thái **PAID**, sản phẩm được nhận diện, số tiền hợp lệ, có eventId và eventTime.
- Với sự kiện hợp lệ đã thanh toán, chuyển số tiền **từ 100.00 USD trở lên** tới nhánh HIGH_VALUE; các khoản nhỏ hơn tới nhánh STANDARD.
- Loại khỏi doanh thu các trạng thái PENDING, CANCELLED và FAILED theo hợp đồng minh họa.
- Không xử lý hai lần một sự kiện bị nguồn gửi lại; nếu cùng eventId mà nội dung khác nhau, ghi nhận xung đột.
- Đưa sự kiện trước một cutoff minh họa tới nhánh TOO_LATE để xem xét; không âm thầm cộng vào cửa sổ đã chốt.
- Báo cáo được cả **số lượng từng nhánh** lẫn **lý do cụ thể**.

Tập dữ liệu kiểm chứng:

| # | eventId | productId | amountText | status | Event time (UTC) | Kết quả kỳ vọng |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | E01 | SP1 | 150.00 | PAID | 09:11 | HIGH_VALUE |
| 2 | E02 | SP2 | 80.00 | PAID | 09:12 | STANDARD |
| 3 | E03 | SP1 | 20.00 | PENDING | 09:13 | FILTER_PENDING |
| 4 | E04 | SP2 | 30.00 | CANCELLED | 09:14 | FILTER_CANCELLED |
| 5 | E05 | SP1 | abc | PAID | 09:15 | INVALID_AMOUNT_FORMAT |
| 6 | E06 | *(rỗng)* | 11.00 | PAID | 09:16 | INVALID_MISSING_FIELD |
| 7 | E02 | SP2 | 80.00 | PAID | 09:12 | DUPLICATE_REPLAY |
| 8 | E02 | SP2 | 90.00 | PAID | 09:12 | CONFLICT_EVENT_ID |
| 9 | E07 | SP1 | 50.00 | PAID | 08:59 | TOO_LATE |
| 10 | E08 | SP3 | 60.00 | PAID | 09:17 | INVALID_PRODUCT |
| 11 | E09 | SP2 | 100.00 | PAID | 09:18 | HIGH_VALUE |
| 12 | E10 | SP1 | 99.99 | PAID | 09:19 | STANDARD |
| 13 | E11 | SP1 | 0 | PAID | 09:20 | INVALID_AMOUNT_RANGE |
| 14 | E12 | SP2 | 17.00 | FAILED | 09:20 | FILTER_FAILED |
| 15 | E13 | SP2 | 17.00 | ARCHIVED | 09:20 | INVALID_STATUS |

Trong ví dụ, cutoff cố định là **09:00 UTC ngày 29/11/2026**; đơn vị tiền là USD; chỉ SP1 và SP2 có trong danh mục hợp lệ. Cutoff là **quy tắc minh họa để kiểm tra**, không phải mô hình watermark động của mọi hệ streaming.

Tổng hợp kỳ vọng:

| Nhánh kết thúc | Số dòng | Ý nghĩa |
| --- | ---: | --- |
| HIGH_VALUE | 2 | PAID hợp lệ, amount ≥ 100.00 |
| STANDARD | 2 | PAID hợp lệ, amount nhỏ hơn 100.00 |
| FILTERED | 3 | Trạng thái hợp lệ nhưng bị loại theo quy tắc nghiệp vụ |
| INVALID | 6 | Sai schema/giá trị hoặc mâu thuẫn eventId |
| DUPLICATE | 1 | Sự kiện hợp lệ được gửi lại với payload giống |
| TOO_LATE | 1 | Event time trước cutoff |
| **Tổng** | **15** | Mỗi dòng nằm đúng một nhánh kết thúc |

Hai nhánh được chấp nhận có 4 dòng, tổng số tiền là **429.99 USD**, gồm SP1 = **249.99 USD** và SP2 = **180.00 USD**. Số tiền của dữ liệu bị lọc, lỗi hoặc quá muộn **không được cộng vào tổng** của bản báo cáo này.

## 2. Phân biệt đếm tại một công đoạn và đếm tại một nhánh kết thúc

Không phải mọi bộ đếm đều có cùng ý nghĩa.

**Bộ đếm tại công đoạn (stage counter)** cho biết bao nhiêu dòng đi qua một bước: received, parsed, normalized, deduplicated, routed, written. Cùng một bản ghi có thể được tính vào **nhiều stage**, vì nó đi qua một đường xử lý.

**Bộ đếm nhánh kết thúc (terminal branch counter)** cho biết kết quả phân loại cuối cùng của mỗi dòng đầu vào ở phạm vi đang xét: HIGH_VALUE, STANDARD, FILTERED, INVALID, DUPLICATE hoặc TOO_LATE. Nếu thiết kế **mỗi dòng đi đúng một nhánh**, các bộ đếm terminal có thể cộng thành số dòng đầu vào.

**Bộ đếm lần thử (attempt counter)** ghi nhận mỗi lần chương trình nhận/xử lý hoặc ghi một bản ghi, bao gồm retry. Nó có thể lớn hơn số sự kiện logic hoặc số dòng nguồn duy nhất. Không được cộng attempt vào terminal mà không giải thích mẫu số.

Ví dụ:

~~~text
received_attempts = 16
raw_rows_in_snapshot = 15
terminal_classifications = 15
accepted_unique_paid = 4
~~~

Nếu một worker nhận lại một dòng sau crash, số lần nhận có thể là 16, dù snapshot nguồn chỉ chứa 15 dòng. Bộ đếm được chọn để đối soát phải nêu rõ **đang đếm bản ghi logic, bản ghi nguồn, hay lần xử lý**.

### Minh họa công đoạn và các đường rẽ

~~~mermaid
flowchart TD
    A["15 dòng đầu vào"] --> B["Parse + validate"]
    B -->|"Sai schema/giá trị"| I["INVALID"]
    B -->|"Hợp lệ"| C["Dedup theo eventId"]
    C -->|"Replay"| D["DUPLICATE"]
    C -->|"Cùng ID, khác payload"| I
    C -->|"Sự kiện mới"| E["Kiểm tra cutoff"]
    E -->|"Quá muộn"| L["TOO_LATE"]
    E -->|"Trong phạm vi"| F["Kiểm tra status"]
    F -->|"PENDING/CANCELLED/FAILED"| X["FILTERED"]
    F -->|"PAID"| G{"amount ≥ 100?"}
    G -->|"Có"| H["HIGH_VALUE"]
    G -->|"Không"| S["STANDARD"]
~~~

Đây là luồng phân loại **một nhánh kết thúc trên mỗi dòng**. Những nơi nhận như audit log hoặc monitoring có thể nhận **bản sao** sự kiện, nhưng không nên tính bản sao ấy như một dòng nguồn mới trong bất biến phân loại.

## 3. Xây bộ từ vựng lý do có ý nghĩa

Đếm “rejected = 11” không đủ để điều tra nguyên nhân. Mỗi dòng bị loại cần một **reason code** ổn định và có định nghĩa.

| Nhóm kết quả | Reason code ví dụ | Ý nghĩa | Hành động thường gặp |
| --- | --- | --- | --- |
| Chấp nhận | ACCEPT_PAID_HIGH | PAID hợp lệ, amount ≥ ngưỡng | Gửi nhánh HIGH_VALUE |
| Chấp nhận | ACCEPT_PAID_STANDARD | PAID hợp lệ, amount dưới ngưỡng | Gửi nhánh STANDARD |
| Lọc nghiệp vụ | FILTER_PENDING | Giao dịch chưa thanh toán | Bỏ khỏi báo cáo PAID; có thể theo dõi trạng thái |
| Lọc nghiệp vụ | FILTER_CANCELLED | Giao dịch đã hủy | Bỏ theo hợp đồng báo cáo |
| Lọc nghiệp vụ | FILTER_FAILED | Giao dịch thất bại | Bỏ theo hợp đồng báo cáo |
| Dữ liệu sai | INVALID_MISSING_FIELD | Thiếu khóa hoặc trường bắt buộc | Quarantine, kiểm tra nguồn |
| Dữ liệu sai | INVALID_AMOUNT_FORMAT | Số tiền không parse được/vi phạm scale | Quarantine |
| Dữ liệu sai | INVALID_AMOUNT_RANGE | Số tiền không thuộc miền cho phép | Quarantine |
| Dữ liệu sai | INVALID_PRODUCT | Mã sản phẩm không có trong danh mục được phép | Quarantine hoặc chờ tham chiếu theo hợp đồng |
| Dữ liệu sai | INVALID_STATUS | Giá trị status ngoài bộ mã đã công bố | Quarantine, kiểm tra phiên bản schema |
| Dữ liệu sai | INVALID_TIMESTAMP | Event time không parse được | Quarantine |
| Dữ liệu xung đột | CONFLICT_EVENT_ID | Cùng eventId nhưng nội dung chuẩn hóa khác | Cần điều tra/upstream correction |
| Gửi lại | DUPLICATE_REPLAY | Cùng eventId và nội dung chuẩn hóa | Bỏ tác động lần lặp |
| Đến muộn | TOO_LATE_FOR_REPORT | Sự kiện nằm ngoài phạm vi đã chốt | Luồng correction/reprocess hoặc cách ly theo policy |

**Tách “lọc đúng nghiệp vụ” khỏi “dữ liệu sai”.** PENDING có thể hoàn toàn hợp lệ nhưng không thuộc metric doanh thu PAID. Một giá trị “abc” không parse được là lỗi chất lượng dữ liệu. Gộp cả hai vào ERROR tạo cảnh báo giả và làm mờ tỷ lệ nguồn thực sự có lỗi.

**Tách “gửi lại” khỏi “xung đột”.** Hai thông điệp có cùng eventId và cùng nội dung có thể là replay bình thường của hệ thống at-least-once. Hai nội dung khác nhau cùng eventId thường vi phạm hợp đồng hoặc đòi logic version riêng. Coi cả hai là duplicate rồi loại bỏ sẽ che sai sót.

## 4. Chọn một lý do chính, giữ thêm lý do phụ khi cần

Một dòng có thể cùng lúc không có productId, amount bị lỗi và thời điểm quá muộn. Nếu tăng **cả ba bộ đếm terminal reasons** cho cùng một dòng, tổng lý do vượt số dòng lỗi. Cần quyết định cách đo:

**Cách A — Một lý do chính (primary reason):** Xây thứ tự ưu tiên kiểm tra. Mỗi dòng có một route và một reason chính. Đây là lựa chọn dễ đối soát trên một tập dữ liệu, nhất là khi mỗi bản ghi chỉ được xử lý tới bước đầu tiên thất bại.

**Cách B — Nhiều lỗi quan sát được (all findings):** Thu thập một danh sách lỗi cho mỗi dòng, ví dụ MISSING_PRODUCT và INVALID_AMOUNT. Một dòng vẫn vào đúng **một terminal route**, nhưng có nhiều finding. Khi đó số findings có thể lớn hơn số dòng INVALID; không dùng tổng findings làm tổng số dòng.

| Loại bộ đếm | Có thể nhiều lần trên một dòng? | Dùng cho |
| --- | --- | --- |
| Primary terminal reason | Không | Đối soát số dòng theo kết quả |
| Secondary validation finding | Có | Phân tích chất lượng dữ liệu nhiều chiều |
| Stage passed/failed | Có, ở các bước khác nhau | Giám sát mức chuyển đổi của pipeline |
| Delivery attempt | Có | Kiểm tra retry, lỗi hạ tầng |
| Event delivery success | Tùy semantics; phải xác định khóa và lần commit | Theo dõi kết quả ghi thực tế |

Thứ tự ưu tiên ví dụ của bài này: **validate → dedup/conflict → kiểm tra quá muộn → lọc status → định tuyến PAID theo ngưỡng**.

Vì vậy, một bản ghi không parse được timestamp nhưng trùng eventId với bản hợp lệ có thể được ghi nhận là INVALID_TIMESTAMP thay vì DUPLICATE. Nếu muốn “mọi bản ghi lặp đều được ghi nhận trước cả parse”, phải thay thứ tự hoặc định nghĩa dedup trên envelope/raw ID; đó là **một hợp đồng đếm khác**, không tự động đúng hay sai.

## 5. Những trường dữ liệu cần đi cùng kết quả định tuyến

Một sự kiện được phân loại nên có metadata đủ để truy vết:

| Trường | Mục đích |
| --- | --- |
| eventId | Xác định sự kiện logic và replay |
| source, partition, offset hoặc file/row | Biết nơi bản ghi được đọc |
| ingestionAt và eventTime | Đo độ trễ nguồn, so với cutoff/window |
| schemaVersion và ruleVersion | Giải thích bộ quy tắc nào đã phân loại |
| route | Nhánh kết thúc được chọn |
| reasonCode | Lý do chính có giá trị ổn định |
| reasonDetails | Thông tin chẩn đoán có kiểm soát |
| originalReference | Tham chiếu tới payload gốc hoặc dữ liệu quarantined |
| decisionAt | Thời điểm quyết định phân loại |
| batchId/windowId | Phạm vi dùng để đối soát |

Không dùng eventId, email khách hàng, payload hay thông báo exception chứa dữ liệu người dùng làm **nhãn metric**. Các nhãn có số lượng giá trị không giới hạn dễ khiến hệ thống giám sát tăng cardinality và tốn bộ nhớ. Reason code nên nằm trong **tập hữu hạn có phiên bản**, còn thông tin chi tiết theo từng sự kiện nên nằm trong nhật ký có kiểm soát/quarantine.

## 6. Java 17: phân loại một nhánh cho từng bản ghi

Ví dụ sau có thể chạy với Java 17+. Nó gồm:

- Record cho raw event, event đã chuẩn hóa và quyết định cuối cùng.
- Validate từng trường, sản phẩm và đơn vị tiền theo hợp đồng minh họa.
- Dedup theo eventId sau chuẩn hóa, phát hiện payload xung đột.
- Kiểm tra cutoff event time và định tuyến HIGH_VALUE/STANDARD.
- Dùng Java Collections để giữ trạng thái trong một batch và Stream API để đếm từng nhánh, từng lý do, tổng tiền theo sản phẩm.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class FilteringRoutingMetricsDemo {
    enum Route {
        HIGH_VALUE, STANDARD, FILTERED,
        INVALID, DUPLICATE, TOO_LATE
    }

    enum Status {
        PAID, PENDING, CANCELLED, FAILED
    }

    record RawEvent(
        String eventId,
        String productId,
        String amountText,
        String statusText,
        String eventTimeText
    ) {}

    record Event(
        String eventId,
        String productId,
        BigDecimal amount,
        Status status,
        Instant eventTime
    ) {}

    record Decision(
        RawEvent raw,
        Route route,
        String reason,
        Event canonical
    ) {}

    static class BadData extends RuntimeException {
        BadData(String reason) {
            super(reason);
        }
    }

    static final Set<String> PRODUCTS =
        Set.of("SP1", "SP2");

    static final BigDecimal HIGH_THRESHOLD =
        new BigDecimal("100.00");

    // Cutoff cố định chỉ dùng cho ví dụ batch.
    static final Instant CUTOFF =
        Instant.parse("2026-11-29T09:00:00Z");

    static String required(String text, String field) {
        if (text == null || text.isBlank()) {
            throw new BadData("INVALID_MISSING_FIELD");
        }
        return text.trim();
    }

    static Event parse(RawEvent raw) {
        if (raw == null) {
            throw new BadData("INVALID_NULL_RECORD");
        }

        String eventId = required(raw.eventId(), "eventId");
        String productId = required(raw.productId(), "productId");

        if (!PRODUCTS.contains(productId)) {
            throw new BadData("INVALID_PRODUCT");
        }

        BigDecimal amount;
        try {
            amount = new BigDecimal(
                required(raw.amountText(), "amountText")
            ).setScale(2, RoundingMode.UNNECESSARY);
        } catch (NumberFormatException | ArithmeticException e) {
            throw new BadData("INVALID_AMOUNT_FORMAT");
        }

        if (amount.signum() <= 0) {
            throw new BadData("INVALID_AMOUNT_RANGE");
        }

        Status status;
        try {
            status = Status.valueOf(
                required(raw.statusText(), "statusText")
                    .toUpperCase(Locale.ROOT)
            );
        } catch (IllegalArgumentException e) {
            throw new BadData("INVALID_STATUS");
        }

        Instant eventTime;
        try {
            eventTime = Instant.parse(
                required(raw.eventTimeText(), "eventTimeText")
            );
        } catch (DateTimeParseException e) {
            throw new BadData("INVALID_TIMESTAMP");
        }

        return new Event(
            eventId, productId, amount, status, eventTime
        );
    }

    static Decision decide(
            RawEvent raw, Map<String, Event> seen) {
        Event event;

        try {
            event = parse(raw);
        } catch (BadData e) {
            return new Decision(raw, Route.INVALID,
                                e.getMessage(), null);
        }

        // Đếm replay trên dữ liệu đã chuẩn hóa.
        Event first = seen.putIfAbsent(event.eventId(), event);
        if (first != null) {
            if (first.equals(event)) {
                return new Decision(
                    raw, Route.DUPLICATE,
                    "DUPLICATE_REPLAY", event
                );
            }
            return new Decision(
                raw, Route.INVALID,
                "CONFLICT_EVENT_ID", event
            );
        }

        if (event.eventTime().isBefore(CUTOFF)) {
            return new Decision(
                raw, Route.TOO_LATE,
                "TOO_LATE_FOR_REPORT", event
            );
        }

        return switch (event.status()) {
            case PAID -> {
                if (event.amount().compareTo(HIGH_THRESHOLD) >= 0) {
                    yield new Decision(
                        raw, Route.HIGH_VALUE,
                        "ACCEPT_PAID_HIGH", event
                    );
                }
                yield new Decision(
                    raw, Route.STANDARD,
                    "ACCEPT_PAID_STANDARD", event
                );
            }
            case PENDING -> new Decision(
                raw, Route.FILTERED,
                "FILTER_PENDING", event
            );
            case CANCELLED -> new Decision(
                raw, Route.FILTERED,
                "FILTER_CANCELLED", event
            );
            case FAILED -> new Decision(
                raw, Route.FILTERED,
                "FILTER_FAILED", event
            );
        };
    }

    static RawEvent raw(
        String id, String product, String amount,
        String status, String at
    ) {
        return new RawEvent(
            id, product, amount, status,
            "2026-11-29T" + at + ":00Z"
        );
    }

    public static void main(String[] args) {
        List<RawEvent> input = List.of(
            raw("E01", "SP1", "150.00", "PAID", "09:11"),
            raw("E02", "SP2", "80.00", "PAID", "09:12"),
            raw("E03", "SP1", "20.00", "PENDING", "09:13"),
            raw("E04", "SP2", "30.00", "CANCELLED", "09:14"),
            raw("E05", "SP1", "abc", "PAID", "09:15"),
            raw("E06", " ", "11.00", "PAID", "09:16"),
            raw("E02", "SP2", "80.00", "PAID", "09:12"),
            raw("E02", "SP2", "90.00", "PAID", "09:12"),
            raw("E07", "SP1", "50.00", "PAID", "08:59"),
            raw("E08", "SP3", "60.00", "PAID", "09:17"),
            raw("E09", "SP2", "100.00", "PAID", "09:18"),
            raw("E10", "SP1", "99.99", "PAID", "09:19"),
            raw("E11", "SP1", "0", "PAID", "09:20"),
            raw("E12", "SP2", "17.00", "FAILED", "09:20"),
            raw("E13", "SP2", "17.00", "ARCHIVED", "09:20")
        );

        // Vòng lặp có state dedup rõ ràng theo thứ tự input.
        Map<String, Event> seen = new LinkedHashMap<>();
        List<Decision> decisions = new ArrayList<>();
        for (RawEvent event : input) {
            decisions.add(decide(event, seen));
        }

        // Đếm mỗi dòng đúng một terminal route.
        Map<Route, Long> perRoute = decisions.stream()
            .collect(Collectors.groupingBy(
                Decision::route,
                () -> new EnumMap<Route, Long>(Route.class),
                Collectors.counting()
            ));

        // Đếm reason code hữu hạn, phục vụ phân tích chất lượng.
        Map<String, Long> perReason = decisions.stream()
            .collect(Collectors.groupingBy(
                Decision::reason,
                TreeMap::new,
                Collectors.counting()
            ));

        // Chỉ tính các nhánh thực sự được chấp nhận.
        Map<String, BigDecimal> totals = decisions.stream()
            .filter(d -> d.route() == Route.HIGH_VALUE
                      || d.route() == Route.STANDARD)
            .map(Decision::canonical)
            .collect(Collectors.groupingBy(
                Event::productId,
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO,
                    Event::amount,
                    BigDecimal::add
                )
            ));

        long terminalCount = perRoute.values().stream()
            .mapToLong(Long::longValue).sum();

        long reasonCount = perReason.values().stream()
            .mapToLong(Long::longValue).sum();

        if (terminalCount != input.size()
                || reasonCount != input.size()) {
            throw new IllegalStateException(
                "Routing accounting mismatch"
            );
        }

        System.out.println("raw=" + input.size());
        System.out.println("routes=" + perRoute);
        System.out.println("byProduct=" + totals);
        System.out.println("reasons=" + perReason);
    }
}
~~~

Các dòng kết quả chính:

~~~text
raw=15
routes={HIGH_VALUE=2, STANDARD=2, FILTERED=3, INVALID=6, DUPLICATE=1, TOO_LATE=1}
byProduct={SP1=249.99, SP2=180.00}
~~~

Bản đồ reasons gồm 15 quyết định. Các lý do FILTER_PENDING, FILTER_CANCELLED, FILTER_FAILED có một dòng mỗi loại. INVALID có sáu dòng: hai lỗi số tiền, một thiếu trường, một mã sản phẩm không hợp lệ, một status không được hỗ trợ và một xung đột eventId. Hai nhánh ACCEPT_PAID có bốn dòng.

### Vì sao code dùng vòng lặp rồi mới dùng Stream API?

Phân loại cần giữ trạng thái **seen theo eventId**. Vòng lặp tuần tự làm thứ tự đánh giá dedup rõ ràng. Sau khi mọi dòng đã được gắn Route và Reason, Stream API phù hợp để thực hiện **groupingBy, counting, map, filter và reducing** trên kết quả bất biến.

Không nên tăng các bộ đếm có tác dụng phụ ngay trong một pipeline parallelStream rồi giả định mọi thứ sẽ chỉ chạy đúng một lần. Với hệ thống phân tán, việc đếm và lưu quyết định cần đồng bộ cùng checkpoint/commit hoặc có cơ chế tính lại từ quyết định đã ghi bền vững.

### Giới hạn của ví dụ

- CUTOFF là mốc tĩnh của bộ dữ liệu minh họa; trong hệ streaming, quá muộn thường được xác định bằng watermark, cấu hình allowed lateness và trạng thái cửa sổ tương ứng.
- Set PRODUCTS là bảng tham chiếu nhỏ trong bộ nhớ; dữ liệu thực cần phiên bản danh mục và chính sách cho khóa chưa có/khóa xuất hiện muộn.
- seen chỉ tồn tại trong một lần chạy Java; không có state bền vững giữa các lần restart và không có TTL. Nếu chạy lại toàn bộ batch, kết quả có thể tái tạo giống nhau, nhưng nếu đang streaming thì phải khôi phục trạng thái dedup phù hợp.
- Quá trình parse fail-fast cho từng dòng được biến thành quyết định INVALID; code chưa lưu thực tế vào dead-letter storage hay ghi transactionally tới sink.
- Bản ghi INVALID không được thêm vào seen vì quy tắc đặt **validate trước dedup**. Nếu gửi lại cùng payload invalid, mỗi lần sẽ được đếm INVALID, không thành DUPLICATE. Đây là một chính sách đo cụ thể cần ghi rõ cho người vận hành.
- ReasonCode là chuỗi trong ví dụ để dễ đọc; hệ production nên quản lý bằng enum/bảng cấu hình có version và không cho phát sinh giá trị tự do.
- Việc bắt lỗi chỉ áp dụng lỗi dữ liệu được dự kiến. Không bắt mọi RuntimeException rồi tự ghi INVALID; lỗi lập trình hoặc hạ tầng cần được xử lý ở đường lỗi hệ thống riêng.

## 7. Bất biến đối soát số lượng và số tiền

Với một **đầu vào cố định** và một pipeline phân loại **đúng một nhánh kết thúc mỗi bản ghi**, ta có:

\[
N_{\mathrm{input}} = \sum_{r \in Routes}N_r
\]

Đối với ví dụ:

\[
15 = 2 + 2 + 3 + 6 + 1 + 1
\]

Đồng thời:

\[
N_{\mathrm{input}} = \sum_{reason \in PrimaryReasons} N_{reason}
\]

Nếu mỗi dòng có đúng một primary reason. Nếu cho phép nhiều lý do phụ, **không** áp dụng đẳng thức này cho số lượng secondary findings.

### Bất biến theo công đoạn

Giả sử bước validate nhận 15 dòng và xác định 5 dòng invalid do schema/giá trị trước khi dedup. Ta có:

~~~text
validated_input = 15
invalid_at_parse_or_schema = 5
valid_for_dedup = 10
~~~

Trong 10 dòng parse thành công, có 1 replay và 1 conflict, còn 8 dòng mới để tiếp tục. Trong 8 dòng mới có 1 quá muộn, 3 filtered và 4 accepted.

~~~text
15 = 5 invalid at validation + 10 valid for dedup
10 = 1 duplicate + 1 conflict + 8 new events
8  = 1 too late + 3 business filtered + 4 accepted
4  = 2 high value + 2 standard
~~~

Lưu ý tổng terminal INVALID là **6** vì bao gồm 5 invalid ban đầu và 1 conflict từ bước dedup. Sơ đồ stage cho thấy **mỗi giai đoạn** vừa có đầu vào vừa có nhánh loại, tránh nhầm giữa tổng invalid của toàn pipeline và invalid tại riêng bước validate.

### Bất biến tổng hợp

Chỉ lấy các bản ghi được chấp nhận:

\[
\sum_{product}\mathrm{paidAmount}(product)
=
\sum_{e:\,route(e)\in\{HIGH,STANDARD\}}\mathrm{amount}(e)
\]

Trong ví dụ:

\[
249{,}99 + 180{,}00 = 429{,}99\ \mathrm{USD}
\]

Nếu có nhiều currency, phải đối soát theo currency hoặc có hợp đồng tỷ giá rõ ràng. Một hệ thống có tiền hoàn lại, bản ghi chỉnh sửa hay nghiệp vụ thanh toán nhiều trạng thái sẽ cần công thức khác; không tự cộng mọi giá trị của các event mang trường amount.

## 8. Định tuyến có fan-out: Một sự kiện được gửi tới nhiều nơi

Không phải luồng nào cũng có **một nơi nhận duy nhất**. Một sự kiện PAID có thể đi vào nhánh doanh thu, nhánh kiểm toán và nhánh phát cảnh báo. Khi đó:

~~~mermaid
flowchart LR
    A["PAID hợp lệ"] --> B["Revenue sink"]
    A --> C["Audit sink"]
    A --> D["Notification sink"]
~~~

Nếu một sự kiện được gửi ba nơi, **delivery attempts = 3** nhưng **source records = 1**. Có ít nhất hai bộ đếm khác nhau:

- **Terminal decision:** Sự kiện được chấp nhận hay bị loại khỏi nghiệp vụ, thường một kết quả logic.
- **Destination delivery:** Sự kiện được gửi tới sink nào, bao nhiêu lần thử, số thành công và số thất bại.

Khi fan-out, công thức **số dòng nguồn = tổng số bản ghi từng sink** không còn đúng vì một dòng có thể được gửi nhiều nơi. Thay vào đó, đối soát một terminal decision per source row và theo dõi **từng cặp (eventId, destination)** để biết có nơi nhận nào thiếu dữ liệu.

Ví dụ, quyết định ACCEPT_PAID_HIGH có thể tạo hai lệnh ghi revenue và audit. Nếu ghi revenue thành công còn audit thất bại, metric **accepted** vẫn có thể là 1; metric **delivered_audit** phải phản ánh thất bại hoặc retry theo đúng ranh giới commit đã định. Không ghi “đã giao tới tất cả nơi nhận” chỉ vì đã phân loại thành công.

## 9. Lý do bị loại: Phải chọn cách lưu và chính sách xử lý

Không phải mọi bản ghi bị loại đều cần lưu nguyên payload mãi mãi. Nhưng nếu chỉ có counter, việc tái hiện một lỗi hiếm sẽ khó khăn.

Một kiến trúc thường chia thành:

| Nhánh | Đầu ra | Thời gian lưu / hành động |
| --- | --- | --- |
| ACCEPTED | Bảng giao dịch sạch, aggregate, topic tiếp theo | Theo hợp đồng nghiệp vụ |
| FILTERED | Count + reason; log mẫu hoặc vùng lưu nếu cần audit | Theo yêu cầu truy vết |
| INVALID | Quarantine hoặc dead-letter có cấu trúc | Cho phép kiểm tra và sửa nguồn |
| DUPLICATE | Count + idempotency record/state | Theo cửa sổ dedup/replay |
| TOO_LATE | Side output/correction queue | Theo chính sách late data/backfill |
| CONFLICT | Luồng điều tra dữ liệu, cảnh báo | Không âm thầm chọn giá trị |

**Quarantine** nên giữ enough metadata để sửa lỗi, ví dụ nguồn, offset, reason, schemaVersion và tham chiếu payload. Phải hạn chế truy cập và tránh lưu trái phép thông tin nhạy cảm. Dead-letter là **cơ chế xử lý dữ liệu lỗi có quản lý**, không đơn giản là nơi đổ toàn bộ ngoại lệ của code.

Dữ liệu bị lọc đúng nghiệp vụ như PENDING thường không cần retry. Dữ liệu sai schema thường cần sửa dữ liệu hoặc đổi schema rồi **reprocess có kiểm soát**. Lỗi tạm thời của sink cần **retry/backoff** chứ không nên đổi reason thành INVALID_AMOUNT.

## 10. Chọn metric để quan sát chất lượng và luồng dữ liệu

Một hệ thống giám sát nên có bộ nhãn **nhỏ, hữu hạn** như service, stage, route, reason, ruleVersion hoặc sourceType nếu cardinality được kiểm soát.

Ví dụ tên metric trung lập:

| Metric | Loại | Diễn giải |
| --- | --- | --- |
| records_received_total | Counter | Số lần/đơn vị đầu vào nhận theo contract metric |
| records_classified_total{route,reason} | Counter | Số quyết định phân loại theo route/reason |
| records_delivered_total{destination,result} | Counter | Số lần ghi thành công/thất bại hoặc logic delivery đã định nghĩa |
| records_retry_total{destination} | Counter | Số lần thử lại |
| records_inflight | Gauge | Số dòng đang xử lý/chờ |
| quarantine_size | Gauge | Số bản ghi tồn trong vùng lỗi |
| routing_latency_seconds | Histogram | Độ trễ từ nhận tới quyết định |
| delivery_latency_seconds | Histogram | Độ trễ từ quyết định tới ghi thành công |
| event_time_lag_seconds | Histogram/Gauge tùy cách đo | Mức trễ event time so với xử lý |
| watermark_lag_seconds | Gauge | Độ trễ watermark theo luồng/phân vùng |
| checkpoint_failure_total | Counter | Số checkpoint thất bại |

**Counter** thường chỉ tăng trong tiến trình. Nếu worker restart, counter trong bộ nhớ có thể bắt đầu lại; hệ giám sát cần xử lý reset khi tính tốc độ. Đừng coi counter trong một tiến trình riêng lẻ là sổ cái dữ liệu đã commit.

Ví dụ một truy vấn minh họa kiểu Prometheus cho **tỷ lệ dòng terminal INVALID** trong 5 phút:

~~~promql
sum(rate(records_classified_total{route="INVALID"}[5m]))
/
sum(rate(records_classified_total[5m]))
~~~

Mẫu số ở đây là **tất cả terminal decisions** của cùng phạm vi, nơi mỗi dòng tạo đúng một lần ghi counter logic. Nếu metric bị tăng lại do replay hoặc có nhiều phiên bản quyết định cho cùng bản ghi, tỷ lệ là tỷ lệ **lần phân loại**, không phải tỷ lệ **sự kiện nguồn duy nhất**. Khi mẫu số không có sự kiện, cần xử lý việc không có tỷ lệ có nghĩa, tránh báo 0% như thể đã đo đủ dữ liệu.

Một truy vấn nhóm theo reason có thể giúp thấy lỗi nào tăng:

~~~promql
sum by (reason) (
  rate(records_classified_total{route="INVALID"}[5m])
)
~~~

**Tuyệt đối tránh nhãn eventId, orderId, exceptionMessage tự do hoặc payload**, vì số lượng nhãn có thể tăng theo từng bản ghi. Nếu cần chi tiết theo sự kiện, dùng lưu trữ bản ghi có chính sách retention riêng.

## 11. Cảnh báo theo tỷ lệ, khối lượng và biến động

Một tỷ lệ lỗi cao chưa đủ nếu lượng dữ liệu quá nhỏ. Ví dụ 1 lỗi trong 1 dòng nhận là 100%, nhưng chưa đủ bằng chứng hệ thống hỏng trên diện rộng. Tùy nghiệp vụ, cảnh báo có thể kết hợp:

1. **Tỷ lệ lỗi:** invalid / total terminal decisions trong một cửa sổ giám sát đủ dài.
2. **Số tuyệt đối:** Có ít nhất một số lượng lỗi đáng kể trong cùng khoảng.
3. **Xu hướng:** So với baseline theo nguồn, phiên bản schema và giờ trong ngày.
4. **Phân nhóm nguyên nhân:** Tỷ lệ INVALID_AMOUNT tăng sau bản cập nhật nguồn hay FILTER_PENDING tăng do hành vi người dùng?
5. **Độ trễ và backlog:** Invalid thấp nhưng số sự kiện pending xử lý rất lớn có thể là dữ liệu **chưa được phân loại**, không phải dữ liệu sạch.
6. **Delivery health:** 100% accepted nhưng nhiều bản ghi không vào sink là lỗi vận chuyển, không phải lỗi lọc.

Khi giá trị thay đổi bất thường, điều tra theo thứ tự: nhận nguồn → parse → phân loại → xuất nhánh → ghi sink → publish. Một chỉ số rơi đột ngột có thể do **pipeline không nhận dữ liệu**, không phải do mọi dòng đều hợp lệ.

### Gợi ý một SLO có thể kiểm chứng

Ví dụ yêu cầu vận hành: “Với những lô đã chốt, ít nhất 99,9% dòng đầu vào có một terminal decision bền vững trong 5 phút; 100% dòng INVALID có reason hợp lệ; các dòng accepted phải được phản ánh trong sink hoặc có trạng thái delivery đang retry.”

Đây chỉ là ví dụ cách diễn đạt SLO. Ngưỡng 99,9% và 5 phút **không mặc định phù hợp** với mọi pipeline; phải được thống nhất theo yêu cầu kinh doanh và chi phí vận hành.

## 12. Batch: Đối soát từng lô và xử lý chạy lại

Trong batch, một snapshot dữ liệu hữu hạn là cơ sở đối soát tốt. Thiết kế nên có:

- **batchId và input fingerprint:** Số dòng, checksum/phiên bản file, ranh giới thời gian và dữ liệu tham chiếu.
- **ruleVersion:** Các quy tắc validate/filter/route có thể thay đổi. Cùng input nhưng ruleVersion khác thì kết quả phân loại có thể khác.
- **Bảng quyết định:** Một dòng cho mỗi bản ghi nguồn đã được phân loại, gồm source row key, route, reason, policy version.
- **Bảng tổng hợp:** Count theo batchId/route/reason; có thể tính lại bằng SQL/Stream API từ bảng quyết định.
- **Publish gate:** Chỉ đánh dấu batch hoàn tất khi đối soát số dòng và đầu ra sink đạt yêu cầu.
- **Idempotent rerun:** Dùng replace/upsert theo batchId + source row key hoặc ghi phiên bản mới rồi chuyển con trỏ publish atomically.

Một cách lưu kết quả:

~~~text
batch_id | source_row_key | event_id | route       | reason
B-001    | row-0001       | E01      | HIGH_VALUE  | ACCEPT_PAID_HIGH
B-001    | row-0005       | E05      | INVALID     | INVALID_AMOUNT_FORMAT
B-001    | row-0007       | E02      | DUPLICATE   | DUPLICATE_REPLAY
...
~~~

**source_row_key** khác eventId: bản phát lại eventId vẫn là một **dòng vật lý riêng** của lô, có thể được ghi nhận là DUPLICATE. Nếu chỉ dùng eventId làm khóa của bảng quyết định, dòng replay có thể ghi đè dòng accepted và làm mất khả năng đối soát số dòng nguồn.

Trường hợp cùng batch bị chạy lại, không được **append thêm 15 quyết định** mỗi lần mà vẫn công bố raw=15. Hãy phân biệt lần thực thi của job với dataset version đã publish, và không nhân đôi tổng đếm logic.

### Một truy vấn SQL đối soát

~~~sql
SELECT batch_id, route, reason, COUNT(*) AS decision_count
FROM classified_records
WHERE batch_id = :batch_id
GROUP BY batch_id, route, reason
ORDER BY route, reason;
~~~

Đối soát tổng số dòng đã phân loại với metadata nguồn ở cùng batchId:

~~~sql
SELECT COUNT(*) AS terminal_decisions
FROM classified_records
WHERE batch_id = :batch_id;
~~~

Chỉ so số đếm này với **số dòng đầu vào thuộc cùng phạm vi**, sau khi đảm bảo bảng quyết định chứa đúng một dòng cho mỗi source row key trong phiên bản đã công bố.

## 13. Streaming: Watermark, sự kiện đến muộn và đếm theo cửa sổ

Trong streaming, dữ liệu không có điểm kết thúc tự nhiên. Một sự kiện có thể được xử lý tại thời điểm khác với event time. Các loại cửa sổ phải được phân biệt:

| Cửa sổ | Dùng thời gian nào? | Mục tiêu |
| --- | --- | --- |
| Cửa sổ metric vận hành | Thường processing/observation time | Biết lỗi đang xảy ra ngay lúc này |
| Cửa sổ nghiệp vụ | Event time | Đếm/tổng theo thời điểm sự kiện phát sinh |
| Cửa sổ publish/cutoff | Theo watermark và policy | Xác định provisional/final |
| Cửa sổ dedup/state TTL | Theo bảo đảm của hệ xử lý | Chống replay trong phạm vi cần thiết |

Ví dụ E07 có event time **08:59**, tới khi báo cáo đã chốt dữ liệu trước 09:00. Nếu hợp đồng không cho nhận thêm dữ liệu trước cutoff, E07 đi TOO_LATE. Nhưng trong engine streaming thực tế, watermark là tín hiệu tiến độ event time theo phân vùng và cấu hình, **không tự đồng nghĩa** với cutoff cố định ở ví dụ Java. Cần xác định allowed lateness, việc chốt cửa sổ và chính sách correction.

### Điều gì xảy ra khi kết quả bị cập nhật?

Giả sử lúc 09:05 báo cáo cửa sổ 09:00–09:05 đã phát ACCEPTED=120. Tới 09:07 nhận một sự kiện thuộc cửa sổ ấy. Nếu hệ thống cho phép cập nhật:

- Có thể phát kết quả mới ACCEPTED=121 cùng windowId và revision.
- Có thể phát một **delta +1** và consumer áp dụng đúng một lần.
- Có thể gửi sự kiện muộn vào một correction queue rồi chạy lại batch.

Không tăng lại counter terminal của cùng một nguồn khi chỉ đang **tái xuất bản revision** của aggregate; nếu cần đếm lượt publish, dùng metric publish_attempt riêng. Nếu late event được xử lý lần đầu, phải rõ việc nó được phân loại vào ACCEPTED của một window được mở lại hay vào TOO_LATE của báo cáo đã chốt.

### State và độ bền của bộ đếm

Một streaming processor có thể cần state:

~~~text
Key: (source, eventId)
Value: canonical payload hash, firstSeenAt, previousDecision

Key: (windowId, route, reason)
Value: committedCount, lastUpdatedVersion
~~~

Cần thiết kế TTL theo khoảng replay và allowed lateness. Nếu dedup state hết hạn trước khi sự kiện cũ được gửi lại, bản replay có thể bị coi là mới. Với delta count, điều này làm số lượng sai; với kết quả materialized dạng upsert, version/key có thể giúp hạn chế tác động nhưng cần chứng minh end-to-end.

## 14. Phân tán và lỗi: Số đếm có thể bị nhân đôi như thế nào?

Khi chạy nhiều worker, một bản ghi có thể:

1. Được đọc ở worker A.
2. Được phân loại và worker A tăng một counter trong bộ nhớ.
3. Được ghi ra sink hoặc chưa ghi xong.
4. Worker A crash trước khi xác nhận offset.
5. Worker B nhận lại bản ghi sau rebalance.

Nếu worker B tăng lại counter, tổng metric theo **attempt** là 2. Nếu ta báo đây là **số sự kiện duy nhất đã commit** thì sai. Phải quyết định các counters thuộc nhóm nào:

- **Diagnostic processing counters**: cho phép phản ánh cả retry; hữu ích theo dõi vận hành và không nhất thiết đối soát được với dữ liệu nguồn.
- **Logical committed counts**: phải có cách duy trì đúng một quyết định bền vững theo source row/event key và version; có thể tính lại từ bảng quyết định, state transactional hoặc sink upsert.
- **Sink delivery counters**: phản ánh thành công theo ranh giới commit của sink, tách khỏi việc phân loại.

Bật checkpoint **không tự bảo đảm** exactly-once end-to-end khi sink bên ngoài không phối hợp giao dịch/idempotency. Với dữ liệu phân tán, cần cùng bộ ruleVersion, schema, danh mục tham chiếu và ranh giới thời gian để các worker quyết định nhất quán.

### Phân vùng, backpressure và chậm nhánh phụ

- Dedup theo eventId có thể cần partition theo eventId hoặc state store chia sẻ phù hợp.
- Aggregate theo productId có thể cần shuffle sau bước dedup; số đếm theo route/reason có thể gộp partial counts theo khóa.
- Nếu nhánh quarantine chậm hơn nhánh accepted, không được chỉ nhìn throughput accepted rồi tuyên bố toàn pipeline khỏe.
- Buffer vô hạn cho invalid messages có thể làm đầy RAM khi nguồn lỗi hàng loạt; dùng backpressure, queue hữu hạn và chính sách lỗi rõ ràng.
- Nếu một nhánh sink ngừng hoạt động, cần quyết định **chặn toàn pipeline, retry độc lập hay ghi vào vùng tạm bền vững**. Quyết định này ảnh hưởng đến khả năng chứng minh không mất dữ liệu.
- Nếu count của từng worker được cộng, cần phân biệt số đo trong một khoảng có retry với trạng thái đã commit; metric tổng từ nhiều worker không thay thế đối soát theo source keys.

## 15. Kiểm thử tính đúng của thống kê định tuyến

Một bộ kiểm thử cần kiểm tra **số lượng, lý do, dữ liệu đầu ra và phục hồi**.

| Kiểm thử | Kết quả cần có |
| --- | --- |
| Fixture 15 dòng | Tổng terminal = 15 |
| HIGH_VALUE/ STANDARD | 2 / 2, ngưỡng 100.00 thuộc HIGH_VALUE |
| FILTERED | 3, mỗi trạng thái PENDING/CANCELLED/FAILED có một reason |
| INVALID | 6, có cả lỗi schema/giá trị và CONFLICT_EVENT_ID |
| DUPLICATE | 1, E02 replay không vào doanh thu |
| TOO_LATE | 1, E07 trước cutoff |
| Lọc trạng thái | PENDING hợp lệ không bị gắn nhãn invalid |
| Không có productId | INVALID_MISSING_FIELD |
| Số tiền “abc” hoặc 0 | INVALID_AMOUNT_FORMAT hoặc INVALID_AMOUNT_RANGE |
| Mã sản phẩm lạ | INVALID_PRODUCT |
| Giá trị status ngoài tập cho phép | INVALID_STATUS |
| Xung đột eventId | Không âm thầm giữ bản 90.00 làm doanh thu |
| Đối soát tổng tiền | SP1=249.99, SP2=180.00; tổng=429.99 USD |
| Đảo thứ tự hai khoản thuộc các product khác nhau | Phân nhóm không đổi |
| Đảo thứ tự bản cùng eventId nhưng payload khác | Có thể thay đổi bản được giữ; phải phát hiện xung đột |
| Gửi replay sau restart | Kết quả logic không cộng lặp khi khôi phục state đúng |
| Vi phạm quota/backpressure | Không mất bản ghi âm thầm; ghi nhận backlog/failure |
| Nhánh quarantine bị lỗi | Có trạng thái retry/delivery failure, không báo đã giao |
| Fan-out accepted + audit | Đếm một source decision, nhiều delivery riêng |
| Reprocess bằng ruleVersion mới | Báo cáo mới có version, không trộn vào số đếm cũ |

**Lưu ý về tính xác định:** Với cùng eventId nhưng hai payload khác nhau, ví dụ code giữ nội dung gặp đầu tiên rồi đánh dấu bản tiếp theo là conflict. Nếu đảo thứ tự hai payload, bộ dữ liệu có thể được phân loại accepted khác nhau trước khi phát hiện conflict. Khi xung đột có ảnh hưởng nghiệp vụ, hệ production nên **cách ly toàn bộ khóa mâu thuẫn hoặc dùng phiên bản nghiệp vụ có quy tắc ưu tiên đáng tin cậy**, thay vì dựa vào thứ tự đến. Bộ đếm conflict vẫn phải được giữ đầy đủ để điều tra.

### Kiểm chứng bằng hai tầng

**Tầng quyết định:** Cứ mỗi source row key thuộc một batch/snapshot có đúng một route và primary reason. Tổng route = số dòng; reason hợp lệ và có thể tra cứu bản ghi nguồn.

**Tầng giao hàng:** Mỗi quyết định được gửi tới những sink nào theo policy; mỗi sink có kết quả thành công/chưa thành công theo khóa có thể idempotent. Không công bố dữ liệu chốt nếu đường ghi bắt buộc vẫn thiếu dữ liệu.

Hai tầng này giúp phân biệt **lỗi quy tắc lọc** với **lỗi vận chuyển hoặc ghi dữ liệu**.

## 16. Bài thực hành tăng dần

### Bài 1 — Phân loại bằng tay

Lấy bảng 15 dòng, tự ghi route và reasonCode. Tính số dòng theo route, số dòng theo từng reason và tổng tiền hai nhánh chấp nhận.

**Đạt khi:** Tổng terminal = 15, tổng tiền 429.99 USD; có thể giải thích vì sao E02 xuất hiện ba lần nhưng chỉ một bản đóng góp tiền.

### Bài 2 — Xây Java router có kiểm chứng

Cài mã phần 6, mở rộng để in mọi reason và xuất danh sách quarantine. Thêm một dòng thiếu timestamp và một dòng PAID đúng ngưỡng 100.00. Đổi thứ tự validation nếu muốn quan sát sự khác biệt của primary reason.

**Đạt khi:** Mỗi dòng có đúng một quyết định; bảng tổng route/reason và từng dòng cùng nhất quán.

### Bài 3 — Tách primary reason và secondary findings

Cho một bản ghi đồng thời thiếu productId và amount sai. Thu thập danh sách secondary findings nhưng vẫn chọn một primary reason. Báo cáo riêng hai số đo.

**Đạt khi:** Số primary decisions vẫn bằng số nguồn; tổng findings có thể lớn hơn và được ghi nhãn đúng.

### Bài 4 — Định tuyến fan-out

Cho mỗi khoản HIGH_VALUE đi tới revenue sink và audit sink, khoản STANDARD chỉ tới revenue sink. Mô phỏng audit thất bại một lần rồi retry. Ghi rõ số quyết định logical và số lần delivery attempt.

**Đạt khi:** Không tăng source count khi phát tới nhiều sink; có thể đối soát từng destination và nhận biết audit đang thiếu.

### Bài 5 — Streaming, sự kiện đến muộn và state

Chia các sự kiện theo event time vào cửa sổ 5 phút. Thêm watermark, allowed lateness và một sự kiện tới sau khi đã phát bản provisional. Thử gửi lại E02 sau restart và cho dedup state tồn tại qua checkpoint.

**Đạt khi:** Biết sự kiện nào được thêm vào một window, sự kiện nào vào TOO_LATE, số đếm nào đo attempt và số đếm nào phản ánh quyết định đã commit.

### Bài 6 — Benchmark và lỗi phân tán

Chia nguồn thành nhiều partition, tăng tốc độ nhận để sink chậm, gây crash sau khi ghi quyết định trước khi xác nhận offset. Thiết kế idempotent keys, checkpoint/replay và backpressure; đối chiếu với bản batch chuẩn.

**Đạt khi:** Tổng committed decisions theo snapshot vẫn đúng, lỗi sink có số đo riêng, không mất hoặc đếm lặp dữ liệu nghiệp vụ.

## 17. Checklist đưa vào vận hành

- [ ] Phân biệt stage counter, terminal decision, attempt và delivery metric.
- [ ] Mỗi terminal route có ý nghĩa rõ; mọi dòng vào một route hoặc fan-out có hợp đồng riêng.
- [ ] Có tập reasonCode hữu hạn, có phiên bản và quy tắc ưu tiên lý do chính.
- [ ] Lọc nghiệp vụ khác invalid data; duplicate khác conflict; quá muộn khác lỗi timestamp.
- [ ] Ghi đủ metadata nguồn, ruleVersion, batchId/cutoff và khả năng truy vết.
- [ ] Quarantine/dead-letter có giới hạn truy cập, retention và cách reprocess.
- [ ] Số terminal theo route, reason đối soát được với snapshot đầu vào.
- [ ] Bộ đếm accepted không thay thế số bản ghi đã ghi thành công vào sink.
- [ ] Tỷ lệ lỗi có mẫu số, khoảng thời gian và ngưỡng khối lượng rõ ràng.
- [ ] Metrics không dùng eventId hoặc payload làm nhãn có cardinality cao.
- [ ] Batch retry/upsert không tạo thêm logical decisions.
- [ ] Streaming định nghĩa event time, watermark, allowed lateness, window và TTL.
- [ ] State dedup, checkpoint, offset và sink bảo toàn tính nhất quán sau restart.
- [ ] Từng nhánh chậm có backpressure, hàng đợi hữu hạn và số đo delivery lag.
- [ ] Phân tán theo khóa phù hợp; bộ đếm từng worker được gộp theo đúng semantics.
- [ ] Có kiểm thử replay, xung đột, dữ liệu sai, quá muộn, fan-out và sink thất bại.

**Điểm cốt lõi:** Đo số lượng và lý do dữ liệu bị loại ở mỗi nhánh là một phần của **hợp đồng xử lý**, không chỉ là bổ sung log cho đẹp. Khi mọi bản ghi có quyết định rõ ràng, reasonCode ổn định, số đếm có mẫu số xác định và đầu ra được đối soát, pipeline DATA_PROCESSING có thể chứng minh bước lọc, định tuyến, chuẩn hóa, join và tổng hợp hoạt động đúng. Những nguyên tắc ấy phải được giữ nguyên khi chuyển từ Java Collections/Stream API sang batch, streaming hoặc xử lý phân tán có trạng thái và phục hồi.
