# Phân biệt loại bỏ bản ghi với ghi nhận lỗi

Khi xử lý dữ liệu, không phải mọi bản ghi **không xuất hiện trong kết quả** đều là dữ liệu sai. Một đơn hàng có trạng thái `CANCELLED` có thể hoàn toàn hợp lệ nhưng không thuộc báo cáo “doanh thu đã thanh toán”. Ngược lại, một đơn `PAID` có số tiền `"-500"` trái hợp đồng dữ liệu cần được ghi nhận là **lỗi**. Nếu pipeline chỉ dùng `filter(...)` để loại cả hai, kết quả có vẻ hợp lý nhưng không còn cách giải thích vì sao dữ liệu biến mất.

Bài thuộc chương **Lọc và định tuyến** của module **DATA_PROCESSING**. Trong các pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API, người thiết kế phải biết **loại bản ghi theo quy tắc** (*exclusion*) khác **từ chối bản ghi vi phạm hợp đồng** (*rejection*) như thế nào. Tư duy này tiếp tục áp dụng cho batch, streaming và xử lý phân tán khi cần quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và chứng minh kết quả đúng.

## 1. “Không được tính” có thể có nhiều lý do

Một bản ghi có thể không đóng góp vào chỉ số cuối cùng vì các nguyên nhân rất khác nhau:

| Tình huống | Ví dụ | Ý nghĩa | Đường đi được đề xuất |
| --- | --- | --- | --- |
| **Loại theo quy tắc nghiệp vụ** (`EXCLUDED_BY_RULE`) | Đơn `CANCELLED` không thuộc doanh thu `PAID` | Dữ liệu **hợp lệ**, phép tính hiện tại không sử dụng | Đếm theo quy tắc; vẫn có thể lưu để phân tích khác |
| **Từ chối dữ liệu không hợp lệ** (`REJECTED`) | `amountVnd = "-500"` trong hợp đồng chỉ cho phép giá trị không âm | Dữ liệu vi phạm schema/điều kiện nghiệp vụ đầu vào | Cách ly, giữ nguồn và mã lỗi để sửa hoặc phát lại |
| **Nhận lại sự kiện đã xử lý** (`DUPLICATE`) | Cùng `eventId` và payload nghiệp vụ được gửi lần hai | Một **lượt nhận** khác của cùng sự kiện logic | Ghi nhận lượt trùng, không cộng lại |
| **Chờ điều kiện chưa thỏa** (`PENDING`) | Đơn hợp lệ nhưng bảng tham chiếu sẽ được đồng bộ sau | Chưa đủ căn cứ nhận hoặc loại vĩnh viễn | Giữ hàng đợi/trạng thái chờ có thời hạn và chính sách xử lý lại |
| **Lỗi kỹ thuật có thể thử lại** (`RETRYING`) | Tra cứu khách gặp HTTP 503 | Không chứng minh bản ghi sai | Retry có giới hạn, backoff, quan sát trạng thái |
| **Không có đầu ra do lỗi hệ thống** | Sink không ghi được hoặc job crash | Kết quả chưa commit/không đầy đủ | Dừng hoặc khôi phục tác vụ và tiến độ theo hợp đồng |

**Loại theo bộ lọc** là một quyết định về *mục đích sử dụng*. **Ghi nhận lỗi** là một quyết định về *chất lượng và tính hợp lệ của dữ liệu*. Bộ lọc có thể thay đổi theo từng truy vấn; việc một bản ghi là hợp lệ hay không phải dựa trên hợp đồng dữ liệu được công bố.

Ví dụ cùng một `CANCELLED`:

- Với báo cáo doanh thu đã thanh toán, bản ghi đó là **hợp lệ nhưng bị loại**.
- Với báo cáo tỷ lệ hủy đơn, bản ghi đó là **đầu vào cần thiết**.
- Nếu trạng thái là `"CANCELD"` nhưng hợp đồng chỉ hỗ trợ `PAID`, `CANCELLED`, `CREATED`, bản ghi bị **từ chối do sai enum** cho đến khi có quy tắc sửa được xác nhận.

**Không nên dùng từ “drop” làm nhãn quyết định duy nhất.** “Drop” chỉ mô tả việc bản ghi không đi tới một đầu ra nào đó, chưa nói rõ là loại đúng quy tắc, dữ liệu lỗi, trùng, hay do hệ thống đánh mất.

## 2. Lọc và định tuyến có hai loại câu hỏi độc lập

Trước khi viết bất kỳ `Predicate` nào, cần tách:

1. **Validation:** bản ghi có đủ điều kiện để hệ thống hiểu và xử lý đáng tin hay không?
2. **Eligibility:** bản ghi đã hợp lệ có thuộc phạm vi phép tính hoặc đích nhận cụ thể hay không?

Với báo cáo doanh thu, logic có thể được mô tả:

```text
validate(record)
  -> INVALID: REJECTED + reasonCode
  -> VALID:
       deduplicate(eventId)
         -> DUPLICATE
         -> UNIQUE:
              isPaid(record)
                -> true:  INCLUDED -> group/aggregate
                -> false: EXCLUDED_BY_RULE -> audit/metric
```

Một hệ thống có thể có nhiều đầu ra nghiệp vụ: đơn `CANCELLED` đến bảng “đơn hủy”; đơn `PAID` đến bảng “doanh thu”. Việc **định tuyến** phù hợp có thể giữ cả hai nhóm để phục vụ hai consumer, thay vì xóa bản ghi khỏi mọi nơi.

```mermaid
flowchart LR
    A["Bản ghi nguồn + sourceRef"] --> B["Kiểm tra schema và giá trị"]
    B -->|"Không hợp lệ"| R["REJECTED: cách ly + mã lỗi"]
    B -->|"Hợp lệ"| C["Kiểm tra định danh trùng"]
    C -->|"Đã xử lý"| D["DUPLICATE: ghi nhận lượt trùng"]
    C -->|"Mới"| E["Phân loại quy tắc nghiệp vụ"]
    E -->|"Được tính"| F["INCLUDED: join / group / sum"]
    E -->|"Không thuộc chỉ số"| G["EXCLUDED_BY_RULE: vẫn hợp lệ"]
    F --> H["Đối soát và công bố kết quả"]
    R -.-> I["Audit / chỉ số vận hành"]
    D -.-> I
    G -.-> I
    H -.-> I
```

Đường đi trên là **một hợp đồng minh họa**, không phải trình tự bắt buộc của mọi hệ thống. Ví dụ, một pipeline có thể phát hiện trùng ngay tầng thu thập, hoặc kiểm tra đủ điều kiện trước bước join để giảm chi phí. Dù tối ưu thứ tự, phải giữ nguyên các điều kiện đã cam kết và có thể giải thích quyết định cuối cùng.

## 3. Thiết kế hợp đồng cho bản ghi được loại và bản ghi lỗi

Xét một sự kiện đơn hàng có:

```text
sourceRef, eventId, customerId, status, amountVnd, eventTime
```

Hợp đồng minh họa:

| Điều kiện | Khi hợp lệ | Khi không hợp lệ |
| --- | --- | --- |
| `eventId` | Không rỗng, ổn định qua retry, duy nhất trong một nguồn | `MISSING_EVENT_ID` hoặc `CONFLICTING_EVENT_ID` |
| `customerId` | Không rỗng và có trong **snapshot tham chiếu đầy đủ** | `MISSING_CUSTOMER_ID` hoặc `UNKNOWN_CUSTOMER` |
| `status` | Sau `trim` và chuẩn hóa chữ hoa là `PAID`, `CANCELLED`, `CREATED` | `INVALID_STATUS` |
| `amountVnd` | Chuỗi số nguyên không âm, đơn vị VND | `INVALID_AMOUNT` |
| `eventTime` | ISO-8601 có offset, xác định được một `Instant` | `INVALID_TIMESTAMP` |
| `sourceRef` | Xác định được file version và dòng hoặc topic/partition/offset | Lỗi ở tầng thu thập, cần dừng hoặc xử lý theo chính sách nguồn |

Sau khi bản ghi **đã qua kiểm tra**:

| `status` chuẩn | Có thuộc doanh thu thanh toán? | Quyết định đúng |
| --- | --- | --- |
| `PAID` | Có | `INCLUDED` |
| `CANCELLED` | Không | `EXCLUDED_BY_RULE: STATUS_CANCELLED` |
| `CREATED` | Không | `EXCLUDED_BY_RULE: STATUS_CREATED` |
| `REFUNDED` | Chưa được định nghĩa trong ví dụ | `REJECTED: INVALID_STATUS` theo version hợp đồng hiện tại; không tự hiểu là “doanh thu âm” |

Một bản ghi `CREATED` **khác với trạng thái kỹ thuật `PENDING`** của pipeline. `CREATED` mô tả trạng thái đơn hàng hợp lệ, còn `PENDING` trong luồng dữ liệu có thể mô tả tình trạng đang chờ tham chiếu hoặc xử lý lại. Nên đặt tên metric theo cả ngữ cảnh để tránh nhầm.

### 3.1. Lỗi xác định được và lỗi chưa đủ căn cứ

Nếu một snapshot khách hàng được đảm bảo đã đầy đủ, `customerId=C99` không có trong snapshot có thể là `UNKNOWN_CUSTOMER` và cách ly bản ghi. Nhưng nếu dữ liệu khách được đồng bộ chậm, sự thiếu vắng có thể chỉ là **chưa đến**. Hợp đồng phải lựa chọn:

- **Cách ly ngay:** khi danh mục tham chiếu phải đầy đủ tại thời điểm xử lý.
- **Chờ có giới hạn:** khi join được phép đợi bảng tham chiếu; xác định TTL, retry, và điều kiện chuyển từ `PENDING_REFERENCE` sang `REJECTED`.
- **Gán nhóm “Chưa rõ”:** chỉ khi nghiệp vụ chấp nhận phân tích thiếu chiều tham chiếu; báo cáo phải công khai định nghĩa này.

Không biến lỗi mạng khi tra cứu thành `UNKNOWN_CUSTOMER`. HTTP 503 nói rằng dịch vụ chưa trả lời đáng tin, không nói khách hàng không tồn tại.

### 3.2. Dữ liệu thô phải có đường truy vết

Mỗi quyết định nên mang `sourceRef`, định danh sự kiện, `ruleVersion`, `decision`, `reasonCode` và thời điểm hoặc `runId` phù hợp. Đối với `REJECTED`, có thể giữ raw tại vùng quarantine và tham chiếu từ audit. Đối với `EXCLUDED`, có thể giữ bản đã chuẩn hóa để consumer khác sử dụng. Quyền truy cập và thời hạn lưu phải phù hợp với dữ liệu nhạy cảm.

## 4. Đối soát số lượng: phải xác định mẫu số và các nhánh

Với một lô hữu hạn, nếu **mỗi lượt nhận** được quyết định đúng một lần là `ACCEPTED_UNIQUE`, `DUPLICATE_DELIVERY` hoặc `REJECTED`, ta có:

```text
received = acceptedUnique + duplicateDeliveries + rejected
acceptedUnique = includedByRule + excludedByRule
```

Đây là **hai phép cân đối ở hai tầng khác nhau**. `acceptedUnique` là số sự kiện logic hợp lệ; `received` là số lượt giao hàng/nhận. `EXCLUDED_BY_RULE` là tập con của accepted, nên **không cộng `excluded` thêm một lần vào phương trình đầu**.

Ví dụ:

```text
received = 11
acceptedUnique = 6
duplicateDeliveries = 1
rejected = 4
includedByRule = 4
excludedByRule = 2

11 = 6 + 1 + 4
 6 = 4 + 2
```

Khi hệ thống có một bản ghi đang chờ tham chiếu hoặc retry, công thức phải đổi theo mô hình quyết định:

```text
received = acceptedUnique + duplicateDeliveries + rejected + pending
```

Nhưng điều này chỉ đúng nếu `pending` là **nhánh cuối ở thời điểm đo** và không đồng thời được tính ở `accepted` hay `rejected`. Nếu trạng thái thay đổi theo thời gian, đo các nhóm ở **cùng checkpoint/offset và mốc trạng thái**; không so `received` mới nhất với `rejected` từ một mốc cũ.

### Bảo toàn giá trị sau lọc và tổng hợp

Giả sử mỗi sự kiện `PAID` hợp lệ, duy nhất được tính **đúng một lần** vào một khóa nhóm `(businessDay, segment)`:

```text
sum(revenue of all groups)
    = sum(amountVnd of all included logical events)

sum(paidEventCount of all groups)
    = includedByRule
```

Các bất biến có điều kiện: nếu dùng **cửa sổ trượt chồng nhau**, một sự kiện có thể đóng góp vào nhiều cửa sổ theo hợp đồng; khi đó không so tổng các cửa sổ với tổng duy nhất mà không điều chỉnh số lần đóng góp. Nếu có hoàn tiền, phí hoặc quy đổi tiền tệ, phải mô tả rõ phép tính và quy tắc làm tròn.

## 5. Java 17: tách lỗi, lượt trùng và loại theo quy tắc

Ví dụ sau xử lý một tập **11 lần nhận** trên một nguồn đã chốt. Các bước gồm: chuẩn hóa, kiểm tra, đối chiếu tham chiếu khách, chống trùng, dùng Java Stream API lọc các đơn `PAID`, tạo khóa nhóm và tổng hợp. Mỗi lượt nhận được ghi một quyết định audit; bản ghi hợp lệ nhưng bị loại được đếm riêng.

Ví dụ giả định:

- `eventId` duy nhất trong nguồn của bài, không tái sử dụng cho sự kiện mới. Nếu có nhiều nguồn/tenant, phải dùng khóa ghép theo phạm vi thực tế.
- `customerId -> segment` là snapshot đầy đủ, mỗi khách có đúng một phân khúc.
- Cùng `eventId`, cùng **nội dung đã chuẩn hóa** là gửi lại. Nếu khác, lần nhận xung đột bị cách ly và giữ bản ghi được chấp nhận đầu tiên theo hợp đồng minh họa.
- `PAID` góp vào doanh thu; `CANCELLED` và `CREATED` hợp lệ nhưng không được tính. Chưa xử lý hoàn tiền hay cập nhật revision của cùng một đơn.
- Ngày báo cáo dựa trên `eventTime` theo `Asia/Ho_Chi_Minh`. Tiền tính bằng `BigDecimal`, đơn vị nguyên VND không âm.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class FilteringVsRejectionDemo {
    record RawEvent(
        String sourceRef, String eventId, String customerId,
        String status, String amountVnd, String eventTime
    ) {}

    record Event(
        String eventId, String customerId, String status,
        BigDecimal amountVnd, Instant eventTime,
        LocalDate businessDay, String segment
    ) {}

    record GroupKey(LocalDate day, String segment)
        implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            return byDay != 0 ? byDay : segment.compareTo(other.segment);
        }
    }

    record Summary(BigDecimal revenueVnd, long paidEventCount) {
        static Summary combine(Summary a, Summary b) {
            return new Summary(
                a.revenueVnd().add(b.revenueVnd()),
                a.paidEventCount() + b.paidEventCount()
            );
        }
    }

    record Decision(
        String sourceRef, String eventId, String kind, String reasonCode
    ) {}

    static final class InvalidData extends RuntimeException {
        final String reasonCode;

        InvalidData(String reasonCode) {
            super(reasonCode);
            this.reasonCode = reasonCode;
        }
    }

    static final ZoneId REPORT_ZONE = ZoneId.of("Asia/Ho_Chi_Minh");

    static String required(String text, String reasonCode) {
        if (text == null || text.isBlank()) {
            throw new InvalidData(reasonCode);
        }
        return text.trim();
    }

    static Event normalize(
        RawEvent raw, Map<String, String> segmentByCustomer
    ) {
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String customer = required(
            raw.customerId(), "MISSING_CUSTOMER_ID");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!List.of("PAID", "CANCELLED", "CREATED").contains(status)) {
            throw new InvalidData("INVALID_STATUS");
        }

        String moneyText = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!moneyText.matches("[0-9]+")) {
            throw new InvalidData("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(moneyText);

        String timeText = required(raw.eventTime(), "MISSING_TIMESTAMP");
        Instant instant;
        try {
            instant = OffsetDateTime.parse(timeText).toInstant();
        } catch (DateTimeParseException ex) {
            throw new InvalidData("INVALID_TIMESTAMP");
        }

        String segment = segmentByCustomer.get(customer);
        if (segment == null) {
            throw new InvalidData("UNKNOWN_CUSTOMER");
        }

        LocalDate day = instant.atZone(REPORT_ZONE).toLocalDate();
        return new Event(id, customer, status, amount,
                         instant, day, segment);
    }

    public static void main(String[] args) {
        Map<String, String> segmentByCustomer = Map.of(
            "C1", "VIP", "C2", "NEW"
        );
        List<RawEvent> received = List.of(
            new RawEvent("orders@v1#1", "E1", "C1", " paid ",
                         "100000", "2026-11-28T17:05:00Z"),
            new RawEvent("orders@v1#2", "E2", "C2", "CANCELLED",
                         "20000", "2026-11-28T15:00:00Z"),
            new RawEvent("orders@v1#3", "E3", "C1", "PAID",
                         "-500", "2026-11-29T08:00:00+07:00"),
            new RawEvent("orders@v1#4", "E4", "C1", "PAID",
                         "80000", "2026-11-29T00:10:00"),
            new RawEvent("orders@v1#5", "E5", "C9", "PAID",
                         "12000", "2026-11-29T00:12:00+07:00"),
            new RawEvent("orders@v1#6", "E6", "C2", "PAID",
                         "75000", "2026-11-28T23:30:00+07:00"),
            new RawEvent("orders@v1#7", "E1", "C1", "PAID",
                         "100000", "2026-11-29T00:05:00+07:00"),
            new RawEvent("orders@v1#8", "E1", "C1", "PAID",
                         "105000", "2026-11-28T17:05:00Z"),
            new RawEvent("orders@v1#9", "E7", "C1", "CREATED",
                         "40000", "2026-11-29T08:00:00+07:00"),
            new RawEvent("orders@v1#10", "E8", "C2", "PAID",
                         "25000", "2026-11-29T09:00:00+07:00"),
            new RawEvent("orders@v1#11", "E9", "C1", "PAID",
                         "15000", "2026-11-29T09:15:00+07:00")
        );

        Map<String, Event> acceptedById = new LinkedHashMap<>();
        List<Decision> audit = new ArrayList<>();

        // Ghi một quyết định cho mỗi lượt nhận.
        for (RawEvent raw : received) {
            Event event;
            try {
                event = normalize(raw, segmentByCustomer);
            } catch (InvalidData ex) {
                audit.add(new Decision(
                    raw.sourceRef(), raw.eventId(),
                    "REJECTED", ex.reasonCode));
                continue;
            }

            Event previous = acceptedById.putIfAbsent(
                event.eventId(), event);
            if (previous == null) {
                audit.add(new Decision(
                    raw.sourceRef(), event.eventId(),
                    "ACCEPTED", "VALID_UNIQUE"));
            } else if (previous.equals(event)) {
                audit.add(new Decision(
                    raw.sourceRef(), event.eventId(),
                    "DUPLICATE", "SAME_NORMALIZED_EVENT"));
            } else {
                audit.add(new Decision(
                    raw.sourceRef(), event.eventId(),
                    "REJECTED", "CONFLICTING_EVENT_ID"));
            }
        }

        // Eligibility: không phải lỗi. Cả ba trạng thái đều đã hợp lệ.
        Map<Boolean, List<Event>> partitions = acceptedById.values()
            .stream()
            .collect(Collectors.partitioningBy(
                event -> event.status().equals("PAID")));
        List<Event> included = partitions.get(true);
        List<Event> excluded = partitions.get(false);

        // Gom nhóm chỉ các sự kiện đủ điều kiện nghiệp vụ.
        Map<GroupKey, Summary> revenueByGroup = included.stream()
            .collect(Collectors.groupingBy(
                event -> new GroupKey(
                    event.businessDay(), event.segment()),
                TreeMap::new,
                Collectors.reducing(
                    new Summary(BigDecimal.ZERO, 0),
                    event -> new Summary(event.amountVnd(), 1),
                    Summary::combine
                )
            ));

        long acceptedCount = audit.stream()
            .filter(d -> d.kind().equals("ACCEPTED")).count();
        long duplicateCount = audit.stream()
            .filter(d -> d.kind().equals("DUPLICATE")).count();
        long rejectedCount = audit.stream()
            .filter(d -> d.kind().equals("REJECTED")).count();

        BigDecimal expectedRevenue = included.stream()
            .map(Event::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal actualRevenue = revenueByGroup.values().stream()
            .map(Summary::revenueVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        long groupedCount = revenueByGroup.values().stream()
            .mapToLong(Summary::paidEventCount).sum();

        if (audit.size() != received.size()
                || acceptedCount != acceptedById.size()
                || received.size()
                    != acceptedCount + duplicateCount + rejectedCount
                || acceptedCount != included.size() + excluded.size()
                || groupedCount != included.size()
                || actualRevenue.compareTo(expectedRevenue) != 0) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        revenueByGroup.forEach((group, summary) ->
            System.out.printf(
                "%s | %s | count=%d | revenue=%s VND%n",
                group.day(), group.segment(),
                summary.paidEventCount(),
                summary.revenueVnd().toPlainString()
            )
        );
        System.out.printf(
            "received=%d accepted=%d duplicate=%d rejected=%d "
                + "included=%d excluded=%d revenue=%s VND%n",
            received.size(), acceptedCount, duplicateCount,
            rejectedCount, included.size(), excluded.size(),
            actualRevenue.toPlainString()
        );
        audit.stream()
            .filter(d -> d.kind().equals("REJECTED"))
            .forEach(d -> System.out.printf(
                "%s | %s | %s%n",
                d.sourceRef(), d.kind(), d.reasonCode()
            ));
    }
}
```

Kết quả dự kiến, các khóa nhóm được sắp bởi `TreeMap`:

```text
2026-11-28 | NEW | count=1 | revenue=75000 VND
2026-11-29 | NEW | count=1 | revenue=25000 VND
2026-11-29 | VIP | count=2 | revenue=115000 VND
received=11 accepted=6 duplicate=1 rejected=4 included=4 excluded=2 revenue=215000 VND
orders@v1#3 | REJECTED | INVALID_AMOUNT
orders@v1#4 | REJECTED | INVALID_TIMESTAMP
orders@v1#5 | REJECTED | UNKNOWN_CUSTOMER
orders@v1#8 | REJECTED | CONFLICTING_EVENT_ID
```

**Giải thích từng nhóm:**

- **6 accepted**: `E1`, `E2`, `E6`, `E7`, `E8`, `E9`. Chúng đều qua kiểm tra schema, kiểu dữ liệu, trạng thái và bảng tham chiếu.
- **2 excluded**: `E2` (`CANCELLED`) và `E7` (`CREATED`). Đây là **dữ liệu hợp lệ** và có thể dùng trong những chỉ số khác.
- **4 included**: `E1` 100.000, `E6` 75.000, `E8` 25.000 và `E9` 15.000 VND. Tổng **215.000 VND**.
- **1 duplicate**: bản ghi `E1` ở dòng 7 có timestamp mang offset khác nhưng quy về cùng `Instant`, cùng nội dung chuẩn hóa nên không tính lần nữa.
- **4 rejected**: tiền âm, timestamp thiếu offset, khách không có trong snapshot và cùng `eventId` nhưng số tiền xung đột. Mỗi lượt bị từ chối có `sourceRef` và lý do riêng.

Hai phép đối soát tách bạch: **11 = 6 + 1 + 4** theo lượt nhận; **6 = 4 + 2** theo sự kiện hợp lệ duy nhất. Tổng nhóm `75000 + 25000 + 115000 = 215000` khớp tổng tiền của tập `included`.

**Giới hạn ví dụ:** danh sách và audit chỉ nằm trong RAM; chương trình chưa có ghi quarantine bền vững, transaction, schema registry, source offset/checkpoint, TTL chống trùng hay cơ chế hồi phục. `eventId` được giả định duy nhất trong một nguồn và bảng phân khúc được giả định đầy đủ. Một hệ sản xuất phải xác thực các giả định này; nếu không, kết luận `UNKNOWN_CUSTOMER` hoặc `DUPLICATE` có thể sai.

## 6. Vì sao chỉ dùng `filter` có thể che mất dữ liệu lỗi?

Trong Java Stream API, `filter(Predicate)` **chỉ giữ các phần tử có predicate bằng `true`**. Nó không tự ghi lý do vì sao phần tử khác bị loại và không tự tách lỗi với dữ liệu hợp lệ.

```java
List<String> amounts = List.of("100", "bad", "200");

// Mất dấu "bad" nếu chỉ kiểm tra chuỗi số rồi bỏ qua.
List<String> numericOnly = amounts.stream()
    .filter(text -> text.matches("[0-9]+"))
    .toList(); // ["100", "200"]
```

Nếu định nghĩa đầu vào bắt buộc là số nguyên, `"bad"` là dữ liệu lỗi và phải được ghi nhận là lỗi. Một cách đơn giản:

```java
record ParseResult(String raw, Integer value, String errorCode) {}

List<ParseResult> classified = amounts.stream()
    .map(raw -> {
        try {
            return new ParseResult(raw, Integer.valueOf(raw), null);
        } catch (NumberFormatException ex) {
            return new ParseResult(raw, null, "INVALID_INTEGER");
        }
    })
    .toList();

int validSum = classified.stream()
    .filter(r -> r.errorCode() == null)
    .mapToInt(ParseResult::value)
    .sum(); // 300

long invalidCount = classified.stream()
    .filter(r -> r.errorCode() != null)
    .count(); // 1
```

Ví dụ này minh họa việc **phân loại trước khi lọc**. Trong dữ liệu nghiệp vụ, cần thêm `sourceRef`, reason code, định danh và phiên bản quy tắc; với tiền nên dùng `BigDecimal`. Không nên bắt `Exception` bao trùm rồi coi mọi lỗi là `INVALID_INTEGER`, vì lỗi lập trình, cấu hình hoặc kết nối hạ tầng không chứng minh đầu vào sai.

### `filter` để bỏ theo nghiệp vụ vẫn hoàn toàn đúng

Sau khi xác định bản ghi **hợp lệ**, điều kiện `event.status().equals("PAID")` là phép lọc hợp lệ để tính doanh thu. Lỗi nằm ở việc sử dụng **cùng một nhãn “đã loại”** cho cả dữ liệu sai và dữ liệu đúng không thuộc chỉ số.

Khi cần tạo nhiều tuyến, có thể dùng `Collectors.partitioningBy` cho predicate nhị phân như ví dụ chính, hoặc `groupingBy` theo reason code/status để có nhiều loại đầu ra. Với đầu vào lớn, nên phân tuyến trong quá trình đọc và ghi vào các sink phù hợp thay vì phải gom mọi bản ghi vào một `List`.

## 7. Chọn thứ tự validation, dedup, lọc và join

Thứ tự các bước vừa ảnh hưởng hiệu năng, vừa có thể thay đổi ý nghĩa kết quả.

| Thứ tự hoặc quyết định | Lợi ích | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Kiểm tra schema trước các phép biến đổi | Không tạo nhóm hoặc tổng từ dữ liệu không hiểu rõ | Chỉ kiểm tra cú pháp mà quên quy tắc nghiệp vụ |
| Dedup theo định danh ổn định trước aggregation | Tránh cộng một sự kiện nhiều lần | ID không có phạm vi rõ; cùng ID nhưng payload khác |
| Lọc `PAID` trước join dimension khi join chỉ phục vụ báo cáo | Giảm chi phí join cho các đơn khác | Có thể không kiểm tra chất lượng tham chiếu của bản ghi bị loại; phải mô tả hợp đồng |
| Join trước lọc khi cần validation đầy đủ mọi bản ghi | Phát hiện thiếu tham chiếu trên toàn bộ tập | Tra cứu tốn tài nguyên; phải phân biệt lỗi nguồn với lỗi API |
| Gom nhóm sau khi chuẩn hóa timezone và khóa | Mọi sự kiện vào đúng ngày/nhóm | Trộn ngày UTC với ngày nghiệp vụ |
| Tổng hợp sau khi loại bản ghi lỗi và trùng | Bảo toàn tổng đã định nghĩa | Không thể khôi phục sai lệch nếu thiếu audit |

Đối với **số đếm lỗi**, thứ tự làm thay đổi mẫu số. Ví dụ nếu lọc `CANCELLED` trước khi kiểm tra tham chiếu, ta sẽ **không biết** có bao nhiêu đơn hủy thiếu mã khách. Điều này có thể chấp nhận nếu hợp đồng chỉ đánh giá chất lượng của các bản ghi cần tính doanh thu; không chấp nhận nếu doanh nghiệp yêu cầu kiểm soát chất lượng **tất cả** dữ liệu đơn hàng.

Với join một–nhiều, có thể có nhiều hàng kết quả cho một sự kiện. Nếu hợp đồng chỉ cho phép mỗi sự kiện góp đúng một lần, phải kiểm tra bội số join trước khi tổng hợp. Không dùng `distinct()` ở cuối để “sửa” một join sai mà không biết nó đã làm thay đổi số tiền hay khóa nhóm thế nào.

## 8. Định tuyến lỗi cần có nơi đến, người xử lý và cơ chế phục hồi

Chỉ tạo một `List<Rejected>` trong RAM chưa đủ cho pipeline thực tế. Mỗi nhánh nên có hợp đồng vận hành:

| Tuyến | Nội dung cần ghi | Tiêu chí xử lý tiếp |
| --- | --- | --- |
| `included` | Bản đã chuẩn hóa, khóa nhóm, phiên bản quy tắc | Ghi đúng một đóng góp theo nghiệp vụ, tổng hợp có thể kiểm chứng |
| `excluded` | Bản hợp lệ, `excludedReason`, sourceRef | Có thể dùng cho chỉ số khác; retention theo chính sách |
| `quarantine/rejected` | Raw reference, `eventId`, `reasonCode`, schema/rule version | Sửa dữ liệu hoặc code rồi replay có kiểm soát |
| `duplicate` | Logical event key, nguồn của lần gửi lại, số lượt | Không cộng lại; theo dõi khi retry tăng bất thường |
| `retry queue` | Khóa, attempt count, next retry time, lỗi kỹ thuật | Backoff, giới hạn số lần, phát hiện lỗi dài hạn |
| `pending` | Tham chiếu cần chờ, deadline/TTL, trạng thái hiện tại | Đến hạn thì giải quyết hoặc chuyển nhánh theo hợp đồng |

**Dead-letter queue (DLQ)** thường là nơi giữ thông điệp không thể xử lý bình thường sau các quy tắc retry. Nó cần owner, retention, giám sát, cách sửa và replay. Nếu một API phụ trợ đang ngừng hoạt động, đưa tất cả sự kiện hợp lệ vào DLQ như thể lỗi dữ liệu có thể làm sai bản chất vấn đề.

Với hệ tài chính, **không được tùy ý bỏ vĩnh viễn dữ liệu lỗi để công bố tổng là hoàn chỉnh**. Có thể công bố số tạm thời kèm mức độ đầy đủ và danh sách lỗi, hoặc dừng công bố cho đến khi các điều kiện đối soát đạt yêu cầu nghiệp vụ.

## 9. Batch, streaming và phân tán: ý nghĩa “đã loại” thay đổi thế nào?

### Batch hữu hạn

Trong batch, có thể xác định snapshot/file và đối soát sau khi đọc hết. Ví dụ `runId=2026-11-29-A` xử lý một file cố định: `received`, `accepted`, `duplicate`, `rejected`, `included`, `excluded` phải cùng phạm vi snapshot.

Khi lô quá lớn, có thể đọc theo chunk, ghi staging của mỗi nhánh rồi commit kết quả theo khóa và phiên bản. Nếu task chạy lại, phải tránh tính trùng những chunk đã commit. Một file bị sai schema toàn bộ có thể phải dừng **cả lô**, dù chương trình đủ khả năng ghi lý do lỗi cho từng dòng.

### Streaming và cửa sổ sự kiện

Trong dòng liên tục, sự kiện được nhận theo thời gian, có thể đến muộn hoặc sai thứ tự. Một bản ghi xảy ra lúc **10:03** nhưng đến lúc **10:12** vẫn thuộc cửa sổ `[10:00, 10:05)` khi báo cáo dựa trên `eventTime`. Nếu cửa sổ đã phát số liệu, chính sách cần nói rõ:

- **Cho cập nhật muộn:** giữ state trong thời hạn cho phép và upsert số liệu theo khóa cửa sổ.
- **Từ chối vì đến quá muộn:** dùng reason code riêng như `LATE_BEYOND_POLICY`, không gán nhầm thành `INVALID_TIMESTAMP`.
- **Tái tính từ raw:** dùng lô lịch sử để chỉnh kết quả, ghi phiên bản mới của chỉ số.

**Watermark** phản ánh tiến độ thời gian sự kiện theo giả định của engine; nó không bảo đảm tuyệt đối không còn dữ liệu cũ. Một sự kiện có thể hợp lệ về schema nhưng vượt chính sách độ trễ. Do đó, “không được tính vào cửa sổ” chưa chắc là lỗi chất lượng dữ liệu; chính sách late event phải được công bố riêng.

### State, checkpoint và phát lại

Trong streaming, `eventId` đã xử lý, trạng thái theo khóa, tổng trong window, offset và checkpoint phải được quản lý nhất quán. Nếu worker ghi tổng rồi crash trước khi commit offset, sự kiện có thể được gửi lại. Việc đếm `DUPLICATE` ở tầng dữ liệu là một phần của giải pháp, nhưng **không tự tạo bảo đảm exactly-once** cho nguồn, state và sink.

TTL chống trùng quá ngắn có thể cho phép sự kiện cũ được tính lần nữa khi replay. Giữ mọi ID mãi mãi làm state tăng vô hạn. Hợp đồng cần quy định thời hạn replay, TTL, cơ chế bù trừ, checkpoint và cách ghi idempotent.

### Backpressure và xử lý phân tán

Nếu tốc độ đến vượt năng lực xử lý, backlog tăng; không được âm thầm chuyển sự kiện chưa xử lý sang “đã loại”. Cần giới hạn hàng đợi, giảm tốc đọc, buffer bền vững, mở rộng worker hoặc áp dụng cơ chế giảm tải **chỉ khi hợp đồng cho phép mất dữ liệu**.

Ở hệ phân tán, số lượng từng nhánh phải đối soát theo **partition và checkpoint**, tránh đếm cả output của task attempt thất bại lẫn attempt đã commit. Các bản ghi cùng khóa nghiệp vụ có thể cần đi về cùng worker để chống trùng hoặc cập nhật state. Join/group có thể cần shuffle; mọi worker phải sử dụng cùng schema, ruleVersion và bảng tham chiếu được chỉ định.

## 10. Giám sát để phát hiện việc loại bản ghi không mong muốn

Số dòng cuối thấp không đủ để biết hệ thống đúng hay sai. Nên có metric và ngưỡng cảnh báo tương ứng:

| Metric | Câu hỏi trả lời | Dấu hiệu cần điều tra |
| --- | --- | --- |
| `received_count` | Có bao nhiêu lượt nhận trong phạm vi đang đo? | Không khớp nguồn/offset dự kiến |
| `accepted_unique_count` | Bao nhiêu logical event hợp lệ, duy nhất? | Giảm bất thường |
| `excluded_count{rule}` | Bản hợp lệ nào không thuộc từng chỉ số? | Tỷ lệ `CANCELLED` tăng đột ngột |
| `rejected_count{reason}` | Dữ liệu nào vi phạm hợp đồng? | `INVALID_TIMESTAMP` tăng sau một thay đổi ở nguồn |
| `duplicate_count` | Có bao nhiêu lần giao lại cùng sự kiện? | Retry/broker reprocessing bất thường |
| `pending_count` và `pending_age` | Bản ghi đang chờ lâu đến mức nào? | Chờ tham chiếu quá SLA |
| `retry_count` và `dlq_count` | Lỗi tạm thời đã phục hồi chưa? | DLQ tăng mãi, retry không tiến triển |
| `lag`/watermark/window status | Kết quả hiện tại có còn thiếu do độ trễ không? | Báo cáo hiển thị `FINAL` quá sớm |
| `input_amount` so với `group_total` | Giá trị tiền có được bảo toàn sau lọc/join/tổng hợp? | Lệch tổng hoặc nhân đôi sau join |

Đặt cảnh báo dựa trên tỷ lệ và phạm vi phù hợp, chẳng hạn `rejected_count / received_count` theo nguồn và schema version, thay vì chỉ xét số lỗi tuyệt đối. Khi đổi quy tắc nghiệp vụ (ví dụ thêm trạng thái `REFUNDED`), phải thay đổi hợp đồng, kiểm thử và phiên bản chỉ số; không để số `excluded` hoặc `rejected` âm thầm thay đổi ý nghĩa.

## 11. Những sai lầm phổ biến

| Cách làm | Hậu quả | Hướng sửa |
| --- | --- | --- |
| `filter` bỏ mọi dữ liệu không parse được | Không còn số lỗi hoặc bản gốc để sửa | Parse thành kết quả hợp lệ/lỗi có reason code |
| Xem `CANCELLED` là lỗi | Làm sai tỷ lệ lỗi dữ liệu, mất đầu vào cho báo cáo hủy | Đếm `EXCLUDED_BY_RULE` riêng |
| Thay số tiền không hợp lệ bằng `0` | Báo cáo thiếu doanh thu mà không báo lỗi | Cách ly theo bản ghi, giữ giá trị gốc |
| Coi API 503 là khách không tồn tại | Hàng loạt bản ghi hợp lệ bị từ chối | Retry/dừng với lỗi kỹ thuật, giữ trạng thái |
| Đếm duplicate trong `accepted` và vẫn cộng tiền | Retry làm tăng doanh thu | Khóa sự kiện ổn định, idempotency và đối soát |
| Thêm `excluded` vào phương trình nhận dù đã nằm trong `accepted` | Đối soát bị đếm hai lần | Tách phương trình theo lượt nhận và theo bản hợp lệ |
| Dùng `COUNT(*)` sau join một–nhiều như số sự kiện | Tăng giả số bản ghi và tổng tiền | Xác định cardinality, khóa và phiên bản dimension |
| Dùng `processingTime` để loại sự kiện “quá muộn” theo nghiệp vụ | Kết quả thay đổi khi backlog hoặc replay | Dùng event time với chính sách lateness rõ ràng |
| Ghi DLQ nhưng commit offset trước khi ghi thành công | Bản ghi lỗi có thể mất dấu vết | Phối hợp ghi cách ly và xác nhận tiến độ |
| Chỉ kiểm tra chương trình không ném exception | Vẫn có thể mất, thiếu hoặc nhân đôi dữ liệu | Kiểm tra các bất biến và audit của từng nhánh |

## 12. Bài tập vận dụng

**Bài 1 — Phân loại.** Đối với báo cáo `PAID`, hãy phân loại năm trường hợp: đơn `CANCELLED`; đơn `PAID` thiếu `amountVnd`; đơn `CREATED`; sự kiện `PAID` được gửi lại với cùng `eventId`; và tra cứu khách không thành công do HTTP 503. Trường hợp nào là `EXCLUDED_BY_RULE`, `REJECTED`, `DUPLICATE` hoặc `RETRYING`?

**Bài 2 — Viết hợp đồng đối soát.** Một batch có 2.000 lượt nhận: 1.700 sự kiện hợp lệ duy nhất, 50 lượt gửi trùng, 180 bản ghi sai schema và 70 bản ghi không tìm được khách trong snapshot đầy đủ. Trong 1.700 sự kiện hợp lệ có 200 đơn hủy và 100 đơn mới tạo. Hãy tính `rejected`, `included`, `excluded` và viết hai phương trình cân đối.

**Bài 3 — Thứ tự lọc và join.** Một nhóm đề xuất lọc chỉ `PAID` trước khi kiểm tra mã khách để tiết kiệm truy vấn, nhóm khác muốn kiểm tra tất cả dữ liệu nguồn. Khi nào mỗi cách phù hợp? Cần định nghĩa phạm vi metric chất lượng dữ liệu thế nào để không đưa ra kết luận sai?

**Bài 4 — Streaming đến muộn.** Báo cáo doanh thu theo cửa sổ 5 phút đã công bố kết quả cho `[10:00, 10:05)`. Sự kiện `PAID` hợp lệ có `eventTime=10:03` đến lúc 10:12. Hãy phân biệt lỗi schema với vi phạm chính sách allowed lateness và thiết kế đường xử lý/cách ly kèm reason code.

**Bài 5 — Truy vết khi tổng lệch.** Pipeline nhận đúng 500 lượt và số lượng các nhánh cộng khớp, nhưng tổng doanh thu vẫn cao hơn nguồn 25%. Hãy nêu các điều cần kiểm tra: khóa chống trùng, cardinality của join, quy tắc chọn phiên bản đơn hàng, khóa nhóm, timezone, đơn vị tiền, và các lần ghi lại ở sink.

**Gợi ý tự đối chiếu:** Bài 1 có hai trường hợp excluded (`CANCELLED`, `CREATED`), một rejected (thiếu tiền), một duplicate và một retry kỹ thuật; Bài 2 `rejected=250`, `included=1400`, `excluded=300`, nên `2000=1700+50+250` và `1700=1400+300`. Bài 3 phụ thuộc vào hợp đồng chỉ kiểm tra chất lượng tập eligible hay toàn bộ nguồn. Bài 4 dùng `LATE_BEYOND_POLICY` nếu vượt thời hạn chấp nhận, không tự gán `INVALID_TIMESTAMP`.

### Ghi nhớ

- **Loại bản ghi hợp lệ theo quy tắc** là quyết định phục vụ một phép tính; **từ chối bản ghi lỗi** là quyết định vì vi phạm hợp đồng dữ liệu. Hai nhánh phải có tên và số đếm riêng.
- **Lượt nhận trùng**, **bản ghi đang chờ**, **lỗi hạ tầng cần retry** và **dữ liệu sai** không thể dùng chung một nhãn “drop”.
- Với Java Collections và Stream API, nên **kiểm tra/phân loại trước khi lọc** để giữ reason code và `sourceRef`; `partitioningBy` và `groupingBy` giúp định tuyến kết quả đã phân loại.
- Đối soát theo đúng tầng: `received = acceptedUnique + duplicate + rejected` và `acceptedUnique = included + excluded`, bổ sung `pending`/các nhánh khác khi hợp đồng có quy định.
- Trong batch, streaming và xử lý phân tán, cần giữ ranh giới kiểm chứng, trạng thái, watermark, checkpoint, backpressure, replay và cách ghi idempotent để bản ghi hợp lệ không bị mất hoặc nhân đôi; audit giúp giải thích quyết định, còn bất biến giúp phát hiện kết quả sai.
