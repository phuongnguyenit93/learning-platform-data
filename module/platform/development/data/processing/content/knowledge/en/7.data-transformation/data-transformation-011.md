# Kiểm soát ngoại lệ và lỗi chuyển đổi theo từng bản ghi

Trong pipeline dữ liệu, một bản ghi có số tiền không hợp lệ, timestamp sai hoặc mã khách hàng không tìm thấy có thể xuất hiện giữa hàng triệu bản ghi đúng. Nếu chỉ cần một lỗi là cả lô dừng, kết quả có thể không được tạo ra; nếu bắt mọi exception rồi bỏ qua, pipeline có vẻ chạy thành công nhưng âm thầm mất dữ liệu. **Kiểm soát lỗi theo từng bản ghi** là thiết kế để mỗi dữ liệu đầu vào nhận một quyết định rõ ràng, đồng thời những lỗi thật sự ảnh hưởng đến hệ thống vẫn được phát hiện và xử lý đúng phạm vi.

Bài thuộc chương **Biến đổi dữ liệu** của module **DATA_PROCESSING**. Người học sẽ áp dụng các thao tác chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections và Stream API; sau đó mở rộng hợp đồng xử lý lỗi sang batch, streaming và môi trường phân tán, nơi còn có trạng thái, cửa sổ thời gian, backpressure, checkpoint, phát lại và kiểm chứng kết quả.

## 1. Vì sao ngoại lệ cần được phân loại trước khi xử lý?

Hãy xét pipeline tính doanh thu theo ngày và phân khúc:

```mermaid
flowchart LR
    A["Đọc bản ghi nguồn"] --> B["Kiểm tra / chuẩn hóa / chuyển kiểu"]
    B -->|Hợp lệ| C["Tra cứu khách hàng, lọc nghiệp vụ"]
    B -->|Lỗi dữ liệu| D["Quarantine + mã lỗi"]
    C -->|Đủ điều kiện| E["Gom nhóm + tính tổng"]
    C -->|Không thuộc chỉ số| F["Excluded + lý do"]
    C -->|Lỗi dữ liệu tham chiếu| D
    E --> G["Ghi kết quả + đối soát"]
```

Trong luồng này, **không phải mọi trường hợp không đi đến doanh thu đều là ngoại lệ**. Đơn `CANCELLED` hợp lệ nhưng bị loại theo quy tắc chỉ số; một số tiền âm có thể là lỗi dữ liệu theo hợp đồng; database không truy cập được là lỗi hạ tầng. Ba trường hợp đòi hỏi ba cách ứng xử khác nhau.

| Nhóm tình huống | Ví dụ | Phạm vi xử lý phù hợp | Kết quả hoặc hành động |
| --- | --- | --- | --- |
| **Dữ liệu không hợp lệ xác định được** | Thiếu `eventId`, `amountVnd=-900`, timestamp thiếu offset | Theo bản ghi | Cách ly bản ghi, ghi mã lý do và nguồn |
| **Dữ liệu hợp lệ nhưng không thuộc chỉ số** | `CANCELLED` trong báo cáo doanh thu thanh toán | Theo quy tắc nghiệp vụ | `EXCLUDED_BY_RULE`, đếm riêng với dữ liệu lỗi |
| **Mâu thuẫn về định danh hoặc phiên bản** | Cùng `eventId` nhưng nội dung nghiệp vụ khác | Theo bản ghi, khóa hoặc cả nhóm liên quan | Cách ly/xem xét xung đột, có thể chặn công bố khóa |
| **Thiếu tham chiếu theo hợp đồng** | `customerId` không nằm trong snapshot khách hàng đã chốt | Theo bản ghi, nếu snapshot tin cậy | Cách ly hoặc chờ bổ sung tham chiếu theo chính sách |
| **Lỗi hạ tầng tạm thời** | Hết kết nối database, broker gián đoạn, HTTP 503 | Tác vụ, partition hoặc job | Retry có giới hạn, backoff, giữ tiến độ; không gán sai dữ liệu |
| **Lỗi lập trình/cấu hình** | `NullPointerException` do code, schema mapping triển khai sai | Tác vụ hoặc job | Báo lỗi, sửa mã/cấu hình, xử lý lại có kiểm soát |
| **Tài nguyên không đủ** | Hết bộ nhớ, hàng đợi tràn | Pipeline | Điều tiết tải, giới hạn buffer, dừng/khôi phục theo thiết kế |

Điểm mấu chốt: **phân loại theo nguyên nhân và khả năng phục hồi**, không phân loại dựa duy nhất vào tên lớp exception. Cùng một lỗi tra cứu khách có thể là `UNKNOWN_CUSTOMER` nếu snapshot đủ dữ liệu, hoặc là lỗi tạm thời nếu dịch vụ tra cứu đang ngừng hoạt động.

## 2. Đầu vào và đầu ra của một bước chuyển đổi có khả năng báo lỗi

Thay vì giả định hàm luôn trả một đối tượng hợp lệ, hãy định nghĩa hợp đồng:

```text
transform(rawRecord, config, referenceSnapshot)
  -> Converted(value, metadata)
   | Rejected(field, reasonCode, sourceRef)
```

Với những lỗi vận hành không thể quy về một bản ghi cụ thể, hàm hoặc tầng gọi có thể **ném exception để cơ chế vận hành xử lý**, thay vì trả `Rejected` giả. Trong ứng dụng thực tế, tầng chuyển đổi nên càng **thuần (pure)** càng tốt: không tự gửi message, commit offset hoặc ghi database trong một nhánh `map`.

Một hợp đồng đầu vào tối thiểu cho ví dụ đơn hàng:

| Trường | Điều kiện | Khi vi phạm |
| --- | --- | --- |
| `sourceRef` | Nhận diện file/version/dòng hoặc topic/partition/offset | Lỗi hợp đồng thu thập; phải có cách định vị bản ghi |
| `eventId` | Không rỗng, ổn định khi phát lại, duy nhất trong phạm vi nguồn | `MISSING_FIELD` hoặc `CONFLICTING_EVENT_ID` |
| `customerId` | Không rỗng, tồn tại trong snapshot tham chiếu đã chọn | `MISSING_FIELD` / `UNKNOWN_CUSTOMER` |
| `status` | Sau `trim` và chuẩn hóa chữ hoa là `PAID` hoặc `CANCELLED` | `INVALID_STATUS` |
| `amountVnd` | Số nguyên không âm tính bằng VND | `INVALID_AMOUNT` |
| `eventTime` | Chuỗi ISO-8601 có offset rõ ràng | `INVALID_TIMESTAMP` |

Kết quả chính phải giữ được `eventId` và khóa tham chiếu để truy vết; kết quả lỗi cần có **mã lỗi máy đọc được**, trường vi phạm và `sourceRef`. Đừng lấy nội dung `Exception.getMessage()` làm API lâu dài: thông điệp có thể thay đổi theo thư viện/JDK, chứa thông tin nhạy cảm hoặc quá dài. Có thể lưu thêm chi tiết kỹ thuật trong log bảo mật, nhưng mã lỗi phải do hợp đồng kiểm soát.

### Ba nhánh quyết định khác nhau

| Quyết định | Ý nghĩa | Tác động đến đối soát |
| --- | --- | --- |
| `ACCEPTED` | Bản ghi hợp lệ, duy nhất, có thể tiếp tục đến bước nghiệp vụ | Tính một logical event |
| `DUPLICATE` | Lượt nhận lặp lại của bản ghi logic đã chấp nhận | Không cộng lần nữa |
| `REJECTED` | Lượt nhận không đạt điều kiện dữ liệu/xung đột | Có reason code, lưu để điều tra hoặc sửa nguồn |
| `EXCLUDED_BY_RULE` | Bản ghi đã chấp nhận nhưng không thuộc phép tính chỉ số | Là tập con của accepted, **không phải** rejected |

Nếu có trạng thái `PENDING_REFERENCE`, `WAITING_RETRY` hoặc `LATE_EVENT`, phải định nghĩa chúng là những nhóm bổ sung để tránh đếm một bản ghi vào hai nhánh đối soát.

## 3. Chọn ranh giới bắt lỗi ở đâu?

Một phương án thực dụng là đặt **ranh giới lỗi theo bản ghi** ngay quanh thao tác parse/validate/normalize và các join tham chiếu đã xác định được tính đầy đủ. Ở lớp đó, có thể biến lỗi dữ liệu đã biết thành kết quả `Rejected` có kiểu rõ ràng.

Không nên dùng:

```java
for (String row : rows) {
    try {
        processAndSave(row);
    } catch (Exception ignored) {
        // Không biết dòng nào mất, lỗi do dữ liệu hay do database.
    }
}
```

Đoạn code này che cả lỗi hạ tầng và lỗi lập trình. Ngay cả khi in exception ra console mà vẫn tiếp tục, job có thể báo thành công dù thiếu dữ liệu.

Nên phân chia trách nhiệm:

1. **Tầng thu thập:** giữ bản gốc, khóa nguồn và tiến độ đọc; kiểm tra tính toàn vẹn của khối dữ liệu nhận.
2. **Tầng chuyển đổi bản ghi:** kiểm tra hợp đồng, trả về `Converted` hoặc `Rejected` đối với lỗi dữ liệu dự kiến.
3. **Tầng quyết định nghiệp vụ:** chọn bản ghi đủ điều kiện, chống trùng, join và xác định trạng thái chờ/cách ly nếu cần.
4. **Tầng tổng hợp:** chỉ nhận dữ liệu đã qua kiểm tra, group/reduce theo khóa được định nghĩa.
5. **Tầng ghi và điều phối:** quản lý retry, transaction, checkpoint/offset và công bố kết quả; một lỗi sink không bị ngụy trang thành lỗi một bản ghi.

### Không phải mọi lỗi parse đều an toàn để bỏ qua

Nếu cả file sử dụng schema phiên bản mới mà chương trình chưa biết, cách ly **mọi dòng** có thể gây mất gần như toàn bộ báo cáo. Hợp đồng nên có ngưỡng/cơ chế phát hiện lỗi hệ thống như tỷ lệ `INVALID_SCHEMA` tăng bất thường, phiên bản schema không hỗ trợ hoặc không đọc được header. Khi đó có thể **dừng cả batch**, cảnh báo và xử lý lại, dù lỗi đầu tiên được phát hiện ở từng bản ghi.

Ngược lại, một giá trị `amountVnd` sai riêng lẻ không nhất thiết phải làm hỏng những bản ghi khác. Quyết định là yêu cầu nghiệp vụ: hệ thống báo cáo có thể cho phép kết quả tạm thiếu với cảnh báo; sổ cái tài chính có thể yêu cầu toàn bộ lô phải đạt kiểm soát trước khi công bố chính thức.

## 4. Java 17: mô hình kết quả tường minh cho mỗi bản ghi

Ví dụ sau dùng `record` và `sealed interface` (Java 17) để biểu diễn kết quả chuyển đổi thành công hoặc bị từ chối. Hàm `convert` chỉ bắt một loại lỗi có chủ đích `DataProblem`; lỗi lập trình hoặc lỗi hệ thống từ tầng khác vẫn phải được phát hiện ở ranh giới vận hành.

Quy tắc ví dụ:

- Bảng `customerId -> segment` là snapshot đã chốt, tra cứu trong RAM. Thiếu khóa là lỗi tham chiếu của bản ghi. Nếu bảng này được lấy từ một dịch vụ đang lỗi, đó là vấn đề hạ tầng và **không nên** áp dụng cùng cách loại bỏ.
- `eventId` duy nhất trong một nguồn của bài toán. Một lần nhận trùng phải có cùng giá trị sau chuẩn hóa; cùng ID nhưng khác nội dung là xung đột.
- `PAID` được tính doanh thu, `CANCELLED` hợp lệ nhưng không tính. Số tiền là nguyên VND không âm; không có luồng hoàn tiền trong ví dụ.
- Ngày báo cáo lấy từ `eventTime` theo `Asia/Ho_Chi_Minh`. Dữ liệu trả về là bất biến theo snapshot tham chiếu và quy tắc hiện hành.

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

public class PerRecordConversionDemo {
    record RawEvent(String sourceRef, String eventId, String customerId,
                    String status, String amountVnd, String eventTime) {}

    record NormalizedEvent(String eventId, String customerId,
                           String status, BigDecimal amountVnd,
                           Instant eventTime, LocalDate businessDay,
                           String segment) {}

    record GroupKey(LocalDate day, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            return byDay != 0 ? byDay : segment.compareTo(other.segment);
        }
    }

    sealed interface ConversionResult permits Converted, Rejected {}
    record Converted(NormalizedEvent event) implements ConversionResult {}
    record Rejected(String field, String code) implements ConversionResult {}

    record Audit(String sourceRef, String eventId,
                 String decision, String field, String reasonCode) {}

    // Chỉ biểu diễn lỗi dữ liệu được dự kiến trong hợp đồng chuyển đổi.
    static final class DataProblem extends RuntimeException {
        final String field;
        final String code;

        DataProblem(String field, String code) {
            super(code);
            this.field = field;
            this.code = code;
        }
    }

    static final ZoneId REPORT_ZONE = ZoneId.of("Asia/Ho_Chi_Minh");

    static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(field, "MISSING_FIELD");
        }
        return value.trim();
    }

    static ConversionResult convert(RawEvent raw,
                                    Map<String, String> segments) {
        try {
            String id = required(raw.eventId(), "eventId");
            String customer = required(raw.customerId(), "customerId");
            String status = required(raw.status(), "status")
                    .toUpperCase(Locale.ROOT);
            if (!status.equals("PAID") && !status.equals("CANCELLED")) {
                throw new DataProblem("status", "INVALID_STATUS");
            }

            String rawAmount = required(raw.amountVnd(), "amountVnd");
            if (!rawAmount.matches("[0-9]+")) {
                throw new DataProblem("amountVnd", "INVALID_AMOUNT");
            }
            BigDecimal amount = new BigDecimal(rawAmount);

            String rawTime = required(raw.eventTime(), "eventTime");
            Instant when;
            try {
                when = OffsetDateTime.parse(rawTime).toInstant();
            } catch (DateTimeParseException ex) {
                throw new DataProblem("eventTime", "INVALID_TIMESTAMP");
            }

            // Đây là tra cứu trên snapshot đủ dữ liệu theo hợp đồng.
            String segment = segments.get(customer);
            if (segment == null) {
                throw new DataProblem("customerId", "UNKNOWN_CUSTOMER");
            }

            LocalDate day = when.atZone(REPORT_ZONE).toLocalDate();
            return new Converted(new NormalizedEvent(
                    id, customer, status, amount, when, day, segment));
        } catch (DataProblem ex) {
            return new Rejected(ex.field, ex.code);
        }
    }

    public static void main(String[] args) {
        Map<String, String> segments = Map.of(
            "C1", "VIP", "C2", "NEW"
        );
        List<RawEvent> received = List.of(
            new RawEvent("orders@v1#1", "E1", "C1", "PAID", "100000",
                         "2026-11-28T17:05:00Z"),
            new RawEvent("orders@v1#2", "E2", "C2", " paid ", " 45000 ",
                         "2026-11-28T16:50:00Z"),
            new RawEvent("orders@v1#3", "E3", "C1", "CANCELLED", "70000",
                         "2026-11-28T17:06:00Z"),
            new RawEvent("orders@v1#4", "E4", "C1", "PAID", "-900",
                         "2026-11-28T17:07:00Z"),
            new RawEvent("orders@v1#5", "E5", "C3", "PAID", "30000",
                         "2026-11-28T17:10:00Z"),
            new RawEvent("orders@v1#6", "E6", "C1", "PAID", "25000",
                         "2026-11-29T00:15:00"),
            new RawEvent("orders@v1#7", "E2", "C2", "PAID", "45000",
                         "2026-11-28T23:50:00+07:00"),
            new RawEvent("orders@v1#8", "E2", "C2", "PAID", "49000",
                         "2026-11-28T16:50:00Z"),
            new RawEvent("orders@v1#9", "E7", "C2", "PAID", "55000",
                         "2026-11-28T17:20:00Z"),
            new RawEvent("orders@v1#10", "E8", "C1", "PAID", "5000",
                         "2026-11-28T17:25:00Z")
        );

        Map<String, NormalizedEvent> acceptedById = new LinkedHashMap<>();
        List<Audit> audit = new ArrayList<>();
        for (RawEvent raw : received) {
            ConversionResult result = convert(raw, segments);
            if (result instanceof Rejected rejection) {
                audit.add(new Audit(raw.sourceRef(), raw.eventId(),
                        "REJECTED", rejection.field(), rejection.code()));
                continue;
            }

            NormalizedEvent event = ((Converted) result).event();
            NormalizedEvent old = acceptedById.putIfAbsent(
                    event.eventId(), event);
            if (old == null) {
                audit.add(new Audit(raw.sourceRef(), event.eventId(),
                        "ACCEPTED", "-", "VALID_UNIQUE"));
            } else if (old.equals(event)) {
                audit.add(new Audit(raw.sourceRef(), event.eventId(),
                        "DUPLICATE", "eventId", "SAME_NORMALIZED_EVENT"));
            } else {
                audit.add(new Audit(raw.sourceRef(), event.eventId(),
                        "REJECTED", "eventId", "CONFLICTING_EVENT_ID"));
            }
        }

        // Chỉ các sự kiện hợp lệ, duy nhất, PAID đi vào phép tính.
        Map<GroupKey, BigDecimal> revenueByGroup =
            acceptedById.values().stream()
                .filter(e -> e.status().equals("PAID"))
                .collect(Collectors.groupingBy(
                    e -> new GroupKey(e.businessDay(), e.segment()),
                    TreeMap::new,
                    Collectors.reducing(
                        BigDecimal.ZERO, NormalizedEvent::amountVnd,
                        BigDecimal::add
                    )
                ));

        long accepted = audit.stream()
            .filter(a -> a.decision().equals("ACCEPTED")).count();
        long duplicates = audit.stream()
            .filter(a -> a.decision().equals("DUPLICATE")).count();
        long rejected = audit.stream()
            .filter(a -> a.decision().equals("REJECTED")).count();
        long excluded = acceptedById.values().stream()
            .filter(e -> !e.status().equals("PAID")).count();
        long included = acceptedById.size() - excluded;

        BigDecimal expected = acceptedById.values().stream()
            .filter(e -> e.status().equals("PAID"))
            .map(NormalizedEvent::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal actual = revenueByGroup.values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        // Kiểm chứng theo cùng snapshot và cùng tập lượt nhận.
        if (audit.size() != received.size()
                || accepted != acceptedById.size()
                || received.size() != accepted + duplicates + rejected
                || accepted != included + excluded
                || actual.compareTo(expected) != 0) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        revenueByGroup.forEach((key, total) ->
            System.out.printf("%s | %s | %s VND%n",
                key.day(), key.segment(), total.toPlainString()));
        System.out.printf("received=%d accepted=%d duplicate=%d "
                + "rejected=%d included=%d excluded=%d total=%s VND%n",
            received.size(), accepted, duplicates, rejected,
            included, excluded, actual.toPlainString());
        audit.stream().filter(a -> a.decision().equals("REJECTED"))
            .forEach(a -> System.out.printf("%s | %s | %s%n",
                a.sourceRef(), a.field(), a.reasonCode()));
    }
}
```

Kết quả dự kiến:

```text
2026-11-28 | NEW | 45000 VND
2026-11-29 | NEW | 55000 VND
2026-11-29 | VIP | 105000 VND
received=10 accepted=5 duplicate=1 rejected=4 included=4 excluded=1 total=205000 VND
orders@v1#4 | amountVnd | INVALID_AMOUNT
orders@v1#5 | customerId | UNKNOWN_CUSTOMER
orders@v1#6 | eventTime | INVALID_TIMESTAMP
orders@v1#8 | eventId | CONFLICTING_EVENT_ID
```

**Giải thích số liệu:** Trong 10 lần nhận có 5 sự kiện hợp lệ duy nhất (`E1`, `E2`, `E3`, `E7`, `E8`), 1 lần nhận trùng `E2` và 4 lần nhận bị từ chối. Một `E3` hợp lệ mang trạng thái `CANCELLED` nên chỉ có 4 sự kiện tham gia doanh thu. Cửa sổ ngày Việt Nam đặt `E2` vào ngày 28/11; `E1`, `E7`, `E8` vào 29/11; tổng `45000 + 55000 + 100000 + 5000 = 205000` VND.

Trong ví dụ, `convert` không làm việc với database; `segments` là snapshot ổn định trong RAM. Nếu chuyển sang gọi API để tra cứu, phải tách trường hợp **khách thật sự không tồn tại** với **API đang lỗi**. Phần `audit` được lưu trong RAM để dễ học; thực tế cần cơ chế lưu bản gốc và audit bền vững, quyền truy cập phù hợp, và phối hợp ghi kết quả với tiến độ đọc để tránh dữ liệu sai khi crash.

## 5. Những sai lầm thường gặp khi dùng Stream API

Java Stream API hỗ trợ các phép `map`, `filter`, `flatMap`, `collect`, nhưng **lỗi chuyển kiểu trong một phần tử thường khiến terminal operation thất bại** nếu không được bắt có chủ đích.

```java
List<String> amounts = List.of("100", "bad", "200");

// Phép tổng thất bại tại "bad"; không trả một tổng đầy đủ.
int total = amounts.stream()
    .mapToInt(Integer::parseInt)
    .sum();
```

Không nên chữa bằng `catch (Exception ignored)` trong `map` rồi trả `0`: số tiền không hợp lệ sẽ được biến thành giao dịch 0 VND mà không có dấu vết lỗi. Với dạng dữ liệu đã phân loại, ta có thể tách hai luồng một cách tường minh:

```java
record ParsedAmount(Integer value, String error) {}

List<ParsedAmount> classified = amounts.stream()
    .map(text -> {
        try {
            return new ParsedAmount(Integer.parseInt(text), null);
        } catch (NumberFormatException ex) {
            return new ParsedAmount(null, "INVALID_INTEGER");
        }
    })
    .toList();

int validSum = classified.stream()
    .filter(r -> r.error() == null)
    .mapToInt(ParsedAmount::value)
    .sum(); // 300

long invalidCount = classified.stream()
    .filter(r -> r.error() != null)
    .count(); // 1
```

Đây chỉ là minh họa ngắn về **kết quả có trạng thái thành công/thất bại**. Khi cần đầy đủ metadata, dùng kiểu kết quả như `Converted`/`Rejected`, giữ `sourceRef` và reason code. Đối với số tiền trong thực tế, nên dùng `BigDecimal` theo hợp đồng đơn vị, độ chính xác và làm tròn.

### Vì sao không nên ghi side effect trong `map` hay `peek`?

Ví dụ `stream().map(... ghi DB ...)` khiến một bản ghi vừa chuyển đổi vừa có tác động bên ngoài; khi terminal operation ném lỗi giữa chừng, có thể một phần hàng đã ghi. Với parallel stream, thứ tự và khả năng lặp lại tác động cũng khó kiểm soát. `peek` chủ yếu dành cho quan sát/debug; không dùng để bảo đảm audit đã được ghi.

Một thiết kế dễ kiểm chứng hơn là **biến đổi dữ liệu thành kết quả bất biến**, phân luồng thành công/lỗi, kiểm tra bất biến rồi chuyển các kết quả đó cho tầng ghi có transaction/idempotency phù hợp. Nếu lô rất lớn, nên xử lý theo các chunk có ranh giới và checkpoint thay vì gom mọi bản ghi vào một `List`.

## 6. Khi nào retry, khi nào cách ly, khi nào dừng?

| Tình huống | Quyết định mặc định hợp lý | Điều kiện để đổi quyết định |
| --- | --- | --- |
| Số tiền không parse được theo schema đã biết | Cách ly theo bản ghi | Nếu toàn bộ schema lệch hoặc tỷ lệ lỗi vượt ngưỡng thì dừng lô |
| Timestamp thiếu zone/offset bắt buộc | Cách ly `INVALID_TIMESTAMP` | Nếu nguồn có chính sách zone đáng tin, dùng quy tắc bổ sung đã công bố |
| Mã khách thiếu trong snapshot đầy đủ | Cách ly hoặc giữ `PENDING_REFERENCE` | Nếu dimension đến chậm được phép bổ sung sau |
| HTTP 503 từ dịch vụ tra cứu | Retry có backoff, timeout và giới hạn | Nếu quá ngân sách retry: tạm dừng/chuyển sang retry queue, không gán `UNKNOWN_CUSTOMER` |
| Sink không ghi được | Retry ở tầng ghi hoặc dừng checkpoint | Nếu sink hỗ trợ transaction/idempotency, khôi phục và phát lại an toàn hơn |
| Cùng `eventId`, nội dung khác | Cách ly xung đột và cảnh báo | Theo chính sách nghiệp vụ có thể cách ly luôn khóa gốc đã nhận |
| Không thể parse schema chung của cả file | Dừng batch, báo cấu hình/schema | Sau khi cập nhật schema, chạy lại từ raw |

**Retry vô hạn không phải một chiến lược phục hồi hoàn chỉnh.** Cần giới hạn số lần hoặc thời gian thử, backoff (có thể thêm jitter), timeout, khả năng dừng, hàng đợi retry có giới hạn và tín hiệu cho người vận hành. Retry một lỗi dữ liệu cố định như số tiền `"-900"` sẽ không tự làm giá trị trở nên hợp lệ.

### Poison message và dead-letter queue

Trong streaming, một sự kiện luôn làm consumer thất bại có thể khiến partition liên tục đọc lại cùng offset: đó là *poison message*. Có thể chuyển bản ghi vào luồng cách ly/dead-letter queue (**DLQ**) kèm lý do, raw reference, schema version, khóa và số lần xử lý, rồi tiến tới bản ghi kế tiếp **khi chính sách cho phép**. Nếu chưa ghi được DLQ mà đã commit offset, bản ghi lỗi có thể bị mất dấu vết. Cần phối hợp tiến độ nguồn với việc ghi vào vùng cách ly theo khả năng của hệ thống.

Không dùng DLQ như “thùng rác” không được theo dõi. Phải có owner, retention, dashboard tỷ lệ lỗi, cách sửa và replay với idempotency. Một số lỗi hạ tầng diện rộng cần tạm ngừng consumer thay vì đẩy hàng triệu bản ghi hợp lệ vào DLQ.

## 7. Bảo toàn đầu vào và chứng minh kết quả

Sau khi phân luồng, hệ thống phải kiểm được *mọi lần nhận đều có quyết định* và *mọi đóng góp vào tổng đều hợp lệ*. Với mô hình ví dụ:

```text
received = acceptedUnique + duplicateDelivery + rejected
acceptedUnique = includedByRule + excludedByRule
sum(groupTotals) = sum(amountVnd của các logical event đủ điều kiện)
count(auditDecisions) = received
```

Các đẳng thức chỉ đúng khi các nhánh được định nghĩa **loại trừ nhau** và được đo ở **cùng ranh giới đầu vào**. Nếu một bản ghi đang `PENDING` hoặc `RETRYING`, phải thêm nhánh đó vào phép cân đối, thay vì tăng `rejected` cho dễ khớp.

Tổng hợp cần thêm một số bất biến:

- **Không làm mất danh tính:** bản ghi được chấp nhận phải có event/business key và nguồn truy vết.
- **Đúng đơn vị và kiểu dữ liệu:** tiền ở VND nguyên, tính bằng `BigDecimal`, không mặc định dùng `double`.
- **Không nhân đôi do join:** snapshot tham chiếu phải có tối đa một kết quả cho mỗi khóa được kỳ vọng là nhiều–một.
- **Đúng ngày và cửa sổ:** `eventTime` chuyển về `Asia/Ho_Chi_Minh` rồi mới tạo `businessDay` theo hợp đồng.
- **Chống nhận trùng:** một logical event hợp lệ đóng góp đúng số lần theo nghiệp vụ, bất kể số lượt gửi lại.
- **Chống ghi trùng:** chạy lại cùng input/ruleVersion không tạo thêm hàng doanh thu cho cùng khóa kết quả.

Một bảng theo dõi hữu ích:

| Metric | Ý nghĩa | Cảnh báo đáng chú ý |
| --- | --- | --- |
| `received_count` | Số lượt đầu vào trong phạm vi đã chốt | Khác số sự kiện nguồn dự kiến |
| `accepted_unique_count` | Bản ghi hợp lệ duy nhất | Giảm bất thường so với nguồn |
| `rejected_count{reason}` | Số lượt bị từ chối theo nguyên nhân | `INVALID_TIMESTAMP` tăng đột biến |
| `duplicate_count` | Số lần nhận lặp lại | Retry hoặc phát lại tăng bất thường |
| `excluded_count{rule}` | Bản ghi hợp lệ không thuộc chỉ số | Tỷ lệ loại trừ thay đổi ngoài dự kiến |
| `source_to_sink_lag` | Độ trễ từ nguồn đến kết quả | Tăng khi backlog cao |
| `retry_count`, `dlq_count` | Hiệu quả phục hồi và tồn đọng lỗi | DLQ hoặc retry queue tăng mãi |

Số lượng và tổng doanh thu **không thay thế việc soát chất lượng nghiệp vụ**. Một pipeline vẫn có thể cân đối số dòng nhưng dùng sai múi giờ hoặc nhầm khóa join. Nên kết hợp kiểm thử có đáp án biết trước, giám sát tỷ lệ lỗi và đối soát với nguồn độc lập.

## 8. Batch, streaming và xử lý phân tán: lỗi bản ghi lan rộng như thế nào?

### Batch: quyết định công bố theo cả lô

Trong một lô hữu hạn, có thể tạo ba tập `accepted`, `excluded`, `rejected` rồi đối soát trước khi ghi. Nếu hợp đồng cho phép kết quả không đầy đủ, công bố cùng số lỗi và trạng thái `PARTIAL`. Nếu yêu cầu chính xác tuyệt đối, **lỗi một bản ghi có thể khiến cả lô không được công bố**, dù pipeline vẫn đã phân loại và lưu được nguyên nhân.

Khi file có hàng triệu dòng, không nên giữ tất cả trong RAM như ví dụ. Có thể đọc theo chunk, ghi staging cho kết quả và lỗi, tổng hợp qua nhiều phần rồi **commit một snapshot có ranh giới** sau khi qua các bất biến. Chạy lại cùng snapshot cần ghi theo khóa hoặc ghi thay thế để không nhân đôi.

### Streaming: lỗi theo sự kiện, trạng thái theo khóa và cửa sổ

Dòng liên tục không có điểm kết thúc chung. Cần tính lỗi theo partition/offset hoặc checkpoint, còn phép tổng hợp theo `eventTime` có thể dùng cửa sổ tumbling như `[10:00, 10:05)`. Sự kiện đến muộn vẫn thuộc cửa sổ theo **thời điểm xảy ra**, không tự chuyển sang cửa sổ của thời điểm xử lý.

Các cơ chế thiết yếu:

1. **State và checkpoint:** tổng theo khóa/window, ID đã xử lý và offset cần được lưu đủ để khôi phục sau lỗi.
2. **Watermark và allowed lateness:** xác định khi nào cửa sổ được xem là đủ dữ liệu, có cho sửa kết quả sau công bố hay không.
3. **Tách lỗi dữ liệu khỏi lỗi hạ tầng:** bản ghi malformed có thể vào DLQ, trong khi mất kết nối sink phải retry/dừng tiêu thụ đúng cơ chế.
4. **Backpressure:** nếu nguồn nhanh hơn xử lý, giới hạn buffer, giảm tốc độ đọc hoặc mở rộng năng lực; không âm thầm drop sự kiện quan trọng.
5. **Idempotency:** nếu worker crash sau ghi sink nhưng trước khi commit offset, sự kiện có thể được gửi lại; cần chống hiệu ứng nhân đôi.

**Watermark không bảo đảm tuyệt đối sẽ không còn sự kiện cũ.** Ví dụ một sự kiện thanh toán lúc 10:03 nhưng đến lúc 10:12, sau khi báo cáo cửa sổ 10:00–10:05 đã được phát. Nếu chính sách cho phép late event, cần cập nhật state và ghi thay thế kết quả theo `windowKey`, đồng thời lưu dấu vết phiên bản kết quả.

### Phân tán: không được biến một lỗi thành nhiều lần đóng góp

Ở hệ nhiều worker, bản ghi có thể đi qua các bước shuffle hoặc join. Khi một task thất bại rồi được chạy lại, không được cộng output của **cả attempt thất bại và attempt chính thức**. Cần có `runId`, task attempt, partition/offset, checkpoint và quy tắc commit của engine. Với `groupBy`, các sự kiện cùng khóa phải được gom về đúng nơi hoặc hợp nhất các tổng cục bộ theo khóa; với `join`, phải kiểm tra cardinality để không nhân đôi doanh thu.

Nếu dữ liệu lỗi tập trung vào một nguồn hoặc khóa nóng, một worker có thể chậm hơn phần còn lại. Theo dõi lỗi **theo partition, source, schemaVersion và reason code** để xác định vấn đề; đồng thời quan sát state size, retry lag và tốc độ ghi DLQ. Việc bổ sung worker chỉ giúp khi nút nghẽn và phân vùng cho phép mở rộng.

## 9. Bộ kiểm thử tối thiểu cho xử lý lỗi theo bản ghi

| Đầu vào/tình huống | Kết quả mong đợi |
| --- | --- |
| `status=" paid "` và timestamp có offset | Chuẩn hóa thành `PAID`, parse `Instant` |
| `amountVnd="-900"`, `"12.5"` hoặc rỗng | `INVALID_AMOUNT` hoặc `MISSING_FIELD`; không thay bằng `0` |
| `eventTime="2026-11-29T00:15:00"` thiếu offset | `INVALID_TIMESTAMP`, có `sourceRef` |
| `customerId` không tìm thấy trong snapshot đủ dữ liệu | `UNKNOWN_CUSTOMER` theo hợp đồng |
| API tham chiếu trả HTTP 503 | Lỗi hạ tầng, retry có giới hạn; không giả thành `UNKNOWN_CUSTOMER` |
| Hai lượt nhận cùng `eventId`, sau chuẩn hóa giống nhau | Một accepted, một duplicate; chỉ tính một lần |
| Cùng `eventId`, dữ liệu sau chuẩn hóa khác | Bản ghi xung đột bị cách ly/cảnh báo theo chính sách |
| Bản ghi `CANCELLED` hợp lệ | Accepted và excluded, không rejected |
| Nhiều bản ghi lỗi xen giữa bản ghi đúng | Bản ghi đúng vẫn được chuyển đổi; số liệu lỗi được đối soát |
| Tất cả bản ghi lỗi schema sau lần triển khai mới | Phát hiện tỷ lệ lỗi bất thường; dừng công bố nếu vượt ngưỡng |
| Retry sink và restart worker | Kết quả cuối không nhân đôi; offset/checkpoint nhất quán |
| Sự kiện đến đúng biên hoặc muộn so với cửa sổ | Nhóm theo event time; theo chính sách late event, có cập nhật/cách ly rõ |

Các kiểm thử nên xác nhận **kết quả phân loại và bất biến số liệu**, không chỉ kiểm tra rằng exception có được bắt. Với Java Stream, đừng phụ thuộc thứ tự xử lý khi chạy song song nếu logic thực tế không quy định; những phép như “giữ bản ghi đến trước” cần nguồn và thứ tự ổn định hoặc chính sách phân xử khác.

## 10. Bài tập vận dụng

**Bài 1 — Thiết kế kết quả chuyển đổi.** Đầu vào gồm `orderId`, `amountVnd`, `eventTime`, `status`. Hãy đề xuất hai kiểu kết quả cho bản ghi thành công và bản ghi lỗi, gồm những trường nào để có thể truy lại nguồn? Khi nào cần giữ payload gốc thay vì chỉ giữ message của exception?

**Bài 2 — Phân loại lỗi.** Pipeline join khách qua API. Một bản ghi có `customerId=C99` nhưng API trả HTTP 503; một bản ghi khác có `customerId=C98` và API xác nhận khách không tồn tại. Cách xử lý hai tình huống có giống nhau không? Nếu retry thất bại nhiều lần, cần lưu gì để không mất tiến độ?

**Bài 3 — Đối soát bản ghi.** Trong một batch có 1.000 lượt nhận, 850 bản ghi hợp lệ duy nhất, 25 lượt trùng, 75 bản ghi lỗi chuyển kiểu, 30 bản ghi thiếu tham chiếu và 20 bản ghi xung đột ID. Trong 850 bản ghi hợp lệ có 100 đơn `CANCELLED`. Tính tổng `rejected`, `included`, `excluded` và viết hai bất biến số lượng theo các nhóm đã định nghĩa.

**Bài 4 — Xử lý lỗi và checkpoint.** Consumer xử lý một giao dịch thành công, ghi tổng doanh thu rồi crash trước khi xác nhận offset. Khi khởi động lại, bản ghi xuất hiện lần nữa. Hãy mô tả vì sao `try/catch` quanh `map` không giải quyết được vấn đề này và cách kết hợp khóa idempotency, state và tiến độ nguồn.

**Gợi ý đối chiếu:** Bài 2 HTTP 503 là lỗi tạm thời, còn khách không tồn tại trong nguồn đáng tin là lỗi dữ liệu hoặc trạng thái chờ; Bài 3 `rejected=75+30+20=125`, `included=850-100=750`, `excluded=100`, nên `1000=850+25+125` và `850=750+100`; Bài 4 phải kiểm soát hiệu ứng ghi ở sink và phát lại, không chỉ exception tại hàm parse.

### Ghi nhớ

- **Lỗi dữ liệu theo bản ghi** cần mã nguyên nhân, định danh nguồn và đường đi cách ly có thể xử lý lại; **bản ghi hợp lệ bị loại theo nghiệp vụ** phải được đếm riêng.
- **Lỗi hạ tầng, lỗi lập trình hoặc lỗi cấu hình diện rộng** cần được xử lý ở ranh giới tác vụ/job với retry, dừng, backpressure và cảnh báo thích hợp; không chuyển tất cả thành `REJECTED`.
- Với Java Collections và Stream API, **kiểu kết quả thành công/thất bại tường minh** giúp phân luồng và kiểm chứng tốt hơn việc `catch(Exception)` rồi bỏ qua hoặc trả giá trị giả.
- Kiểm soát lỗi phải giữ được các bất biến **số lượt nhận, tính duy nhất, số bản ghi được tính và tổng sau lọc/join/group/aggregate**; mỗi lần quyết định phải có dấu vết.
- Trong batch, streaming và phân tán, cần xét **tính đầy đủ trước công bố, trạng thái, cửa sổ thời gian, watermark, checkpoint, retry, DLQ, idempotency và khả năng phát lại**. Việc một bản ghi không ném exception chưa đủ chứng minh kết quả pipeline đúng.
