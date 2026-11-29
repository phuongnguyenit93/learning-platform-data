# Đổi kiểu với quy tắc định dạng tường minh

> **Chương:** Chuẩn hóa dữ liệu  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, sử dụng Java Collections và Stream API; hiểu batch, streaming, xử lý phân tán, trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **kiểu dữ liệu** (type), **cách biểu diễn** (format) và **ý nghĩa nghiệp vụ** (semantics) của một giá trị.
2. Xây dựng hợp đồng chuyển kiểu trước khi viết `parse`: định dạng đầu vào, locale, timezone, độ chính xác, phạm vi hợp lệ, chính sách thiếu dữ liệu và lỗi.
3. Chuyển chuỗi sang số nguyên, số thập phân, ngày giờ, boolean và enum trong Java bằng quy tắc tường minh.
4. Tránh lỗi âm thầm khi gặp dấu phân cách hàng nghìn, dấu thập phân, năm không hợp lệ, thời gian không có múi giờ hoặc cách viết boolean không được hỗ trợ.
5. Thiết kế công đoạn chuẩn hóa có đầu ra kiểu mạnh và đường xử lý bản ghi lỗi; kiểm chứng bằng tập ca hợp lệ, biên và sai định dạng.
6. Nối bước chuẩn hóa với `filter`, `map`, `groupingBy`, join, tổng hợp và việc chạy batch/streaming/phân tán.

## 2. Vì sao phải khai báo định dạng khi đổi kiểu?

Dữ liệu nhập từ CSV, API, biểu mẫu hoặc message broker thường xuất hiện ở dạng chuỗi. Một giá trị như `"1.234"` có thể mang nhiều ý nghĩa:

- Trong một quy ước, dấu chấm phân cách **phần thập phân**: một phẩy hai ba bốn.
- Trong quy ước khác, dấu chấm phân cách **hàng nghìn**: một nghìn hai trăm ba mươi tư.
- Nếu trường thực ra là mã sản phẩm, `"1.234"` có thể là **định danh văn bản**, hoàn toàn không được đổi thành số.

Ngày `"01/02/2026"` cũng có thể là ngày 1 tháng 2 hoặc ngày 2 tháng 1. Ngay cả khi chuỗi parse thành công, chọn sai quy tắc sẽ làm sai dữ liệu mà không báo lỗi.

**Chuyển kiểu tường minh** là quy trình giải mã một biểu diễn đầu vào theo một hợp đồng đã được xác định, kiểm tra ý nghĩa và tạo giá trị có kiểu phù hợp. Nó khác với việc gọi `Integer.parseInt`, `Double.parseDouble` hoặc `LocalDate.parse` theo cảm tính.

```mermaid
flowchart LR
    S[(CSV / API / sự kiện)] --> D["Giải mã: chuỗi + metadata nguồn"]
    D --> C{"Hợp đồng định dạng"}
    C -->|Đạt| P["Parse đúng kiểu"]
    P --> V{"Kiểm tra phạm vi / nghiệp vụ"}
    V -->|Đạt| T["Bản ghi chuẩn hóa có kiểu"]
    T --> F["Lọc, join, gom nhóm, tổng hợp"]
    V -->|Sai| E[(Quarantine + mã lỗi)]
    C -->|Sai| E
    P -->|Không parse được| E
```

Ví dụ: một cột `amountText` trong dữ liệu đầu vào có thể thành `BigDecimal amount`, còn chuỗi ngày `28/11/2026` thành `LocalDate businessDate`. Các công đoạn tiếp theo chỉ làm việc với kiểu dữ liệu đã được kiểm chứng.

## 3. Tách ba lớp: kiểu, định dạng và ngữ nghĩa

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| **Type** | Dùng cấu trúc dữ liệu nào trong chương trình? | `BigDecimal`, `LocalDate`, `Instant`, `boolean`, `enum` |
| **Format** | Chuỗi được viết và đọc như thế nào? | `1.234,50` theo quy ước dấu tách; `28/11/2026` theo `dd/MM/uuuu` |
| **Semantics** | Giá trị có ý nghĩa gì trong nghiệp vụ? | Số tiền EUR, ngày chốt báo cáo theo Việt Nam, trạng thái thanh toán |

Từ đó, một **hợp đồng chuyển kiểu** tối thiểu cần trả lời:

| Thành phần | Điều phải ghi rõ | Ví dụ minh họa |
|---|---|---|
| Trường và nguồn | Trường nào, từ phiên bản schema nào | `payment.amountText`, schema v1 |
| Kiểu đích | Kiểu Java và kiểu lưu trữ | `BigDecimal`, `DECIMAL(18,2)` |
| Định dạng nguồn | Mẫu ký tự; phân cách thập phân/hàng nghìn | `1.234,50` hoặc `1234,50` |
| Locale | Nếu định dạng phụ thuộc ngôn ngữ/vùng | Quy ước `vi-VN` |
| Timezone | Nếu biến đổi giữa local time và thời điểm tuyệt đối | `Asia/Ho_Chi_Minh` hoặc offset trong chuỗi |
| Làm sạch trước parse | Có `trim`, chuyển hoa, đổi ký tự hay không | Từ chối khoảng trắng đầu/cuối trong ví dụ này |
| Giới hạn | Range, precision, scale, enum được phép | Không âm; tối đa 18 chữ số, 2 chữ số thập phân |
| Giá trị thiếu | `null`, chuỗi rỗng, dấu `-` xử lý thế nào | Trường bắt buộc thiếu → lỗi `REQUIRED` |
| Khi sai | Dừng job, cách ly bản ghi hay dùng default? | Quarantine cùng mã lỗi |
| Kiểm chứng | Ca biên, phản ví dụ, chuẩn xuất | `1.234,50` → `1234.50` |

Hợp đồng nên được xem như một phần **schema giữa các stage**. Khi nguồn thay đổi cách xuất số hoặc ngày, không được âm thầm sửa parser cho “linh hoạt hơn” nếu việc đó khiến cùng một chuỗi có hai cách hiểu.

## 4. Số nguyên: kiểm tra trước khi chuyển

Java cung cấp `Integer.parseInt`, `Long.parseLong`, nhưng thao tác này chỉ giải quyết chuyển từ một chuỗi số ở cơ số đã chọn sang kiểu số nguyên có giới hạn:

```java
int quantity = Integer.parseInt("125");
long orderCount = Long.parseLong("9000000000");

// Không chấp nhận định dạng này nếu không có quy tắc xử lý riêng:
// Integer.parseInt("1.000");   // NumberFormatException
// Integer.parseInt("125.0");   // NumberFormatException
// Integer.parseInt("12 chiếc"); // NumberFormatException
```

Cần quyết định rõ:

- Có cho phép dấu `+`/`-` hay không? Số lượng hàng thường không âm, nhưng số điều chỉnh tồn kho có thể âm.
- Có cho phép số `00125` hay không? Nếu đây là **mã định danh**, giữ thành `String` để không làm mất số 0 đầu.
- Có chấp nhận dấu tách nghìn không? `1.000` theo một locale khác `1,000` theo locale kia.
- Giá trị có vượt miền biểu diễn của `int` hoặc `long` không? `Integer.parseInt("2147483648")` sẽ ném `NumberFormatException`.
- `null` và chuỗi trắng phải được phân loại riêng, thay vì để lỗi parse vô danh.

Ví dụ hợp đồng đơn giản: một trường `quantity` bắt buộc chứa **chữ số ASCII, không dấu, không khoảng trắng, không 0 ở đầu trừ chính số 0**, và phải thuộc `[0, 1_000_000]`:

```java
static int parseQuantity(String raw) {
    if (raw == null || !raw.matches("(?:0|[1-9][0-9]*)")) {
        throw new IllegalArgumentException("QUANTITY_FORMAT");
    }
    try {
        int quantity = Integer.parseInt(raw);
        if (quantity > 1_000_000) {
            throw new IllegalArgumentException("QUANTITY_RANGE");
        }
        return quantity;
    } catch (NumberFormatException e) {
        throw new IllegalArgumentException("QUANTITY_RANGE", e);
    }
}
```

Giới hạn giá trị và cú pháp là hai phép kiểm tra khác nhau. `"1000001"` đúng cú pháp nhưng vượt phạm vi; `"1.000"` sai định dạng theo hợp đồng này.

## 5. Số thập phân: dùng `BigDecimal` với quy ước cụ thể

Tỷ lệ, giá tiền và các giá trị cần độ chính xác thập phân thường phù hợp với `BigDecimal` hơn `double`. Biểu diễn nhị phân của số thực dấu phẩy động không thể biểu diễn chính xác mọi phân số thập phân, chẳng hạn `0.1`; điều này nguy hiểm nếu liên tục cộng và so khớp số tiền.

```java
// Ưu tiên tạo BigDecimal từ chuỗi thập phân đã chuẩn hóa.
BigDecimal amount = new BigDecimal("1234.50");

// Không suy diễn chuỗi có dấu tách:
// new BigDecimal("1.234,50") -> NumberFormatException

// Tránh tạo trực tiếp từ double:
// new BigDecimal(0.1) mang sai số biểu diễn nhị phân.
```

Giả sử nguồn ghi số theo quy ước dấu thường gặp tại Việt Nam: **dấu chấm nhóm hàng nghìn, dấu phẩy phân cách phần thập phân, tối đa hai chữ số thập phân và không âm**. Để minh họa, ta chọn chặt hơn: nếu có phần thập phân thì phải có **đúng hai chữ số**. Vì vậy `1.234,50` và `1234,50` đều hợp lệ; `1,2` không hợp lệ.

Với hợp đồng minh họa:

| Chuỗi nguồn | Kết quả | Giải thích |
|---|---|---|
| `"1.234,50"` | `BigDecimal("1234.50")` | Nhóm nghìn và phần thập phân đúng |
| `"1234,50"` | `BigDecimal("1234.50")` | Cho phép bỏ dấu nhóm |
| `"0,00"` | `BigDecimal("0.00")` | Giá trị 0 hợp lệ |
| `"2000"` | `BigDecimal("2000.00")` | Cho phép không ghi phần thập phân |
| `"1,234.50"` | **Từ chối** | Đảo quy tắc dấu tách |
| `"1.23,45"` | **Từ chối** | Nhóm nghìn sai kích thước |
| `"001,00"` | **Từ chối** | Số 0 đầu không được cho phép |
| `"1,2"` | **Từ chối** | Phần thập phân thiếu một chữ số |
| `"-1,00"` | **Từ chối** | Hợp đồng không cho phép số âm |
| `" 123,00"` | **Từ chối** | Khoảng trắng không nằm trong định dạng |

Cách cài đặt có thể dùng regex **khớp toàn bộ** để kiểm tra hình thức trước khi thay dấu:

```java
private static final Pattern VI_DECIMAL =
    Pattern.compile(
        "(?:0|[1-9][0-9]*|[1-9][0-9]{0,2}(?:\\.[0-9]{3})+)(?:,[0-9]{2})?"
    );

static BigDecimal parseAmount(String raw) {
    if (raw == null || raw.length() > 32
            || !VI_DECIMAL.matcher(raw).matches()) {
        throw new IllegalArgumentException("INVALID_AMOUNT_FORMAT");
    }

    // Đã kiểm tra định dạng, giờ mới bỏ dấu nhóm và đổi dấu thập phân.
    String canonical = raw.replace(".", "").replace(',', '.');
    BigDecimal amount = new BigDecimal(canonical)
        .setScale(2, RoundingMode.UNNECESSARY);

    // Ví dụ đích DECIMAL(18,2): tổng số chữ số hiệu dụng <= 18.
    if (amount.precision() > 18) {
        throw new IllegalArgumentException("AMOUNT_PRECISION");
    }
    return amount;
}
```

Đoạn trên cần `import java.math.BigDecimal;`, `import java.math.RoundingMode;` và `import java.util.regex.Pattern;`. Các giới hạn 32 ký tự và `DECIMAL(18,2)` là **quy tắc ví dụ**, không phải mặc định của mọi dự án.

**Tại sao không chỉ gọi `replace(",", ".")`?** Với `"1.234,50"`, thay duy nhất dấu phẩy tạo `"1.234.50"` không parse được. Xóa tùy tiện mọi dấu `,` hoặc `.` có thể làm `"1,234.50"` bị diễn giải thành `123450` mà không báo lỗi. Luôn **kiểm tra chuỗi theo định dạng gốc trước, rồi mới chuyển sang dạng chuẩn**.

**Tại sao không luôn làm tròn?** `setScale(2, RoundingMode.HALF_UP)` là một quyết định nghiệp vụ có thể làm thay đổi giá trị. Khi đầu vào yêu cầu chính xác hai chữ số, dùng `UNNECESSARY` để lộ việc phải làm tròn; chỉ áp dụng quy tắc làm tròn khi hợp đồng cho phép và nêu rõ chế độ.

Các lớp như `NumberFormat`/`DecimalFormat` hỗ trợ locale, nhưng khi dùng với dữ liệu cần kiểm soát chặt phải kiểm tra rằng parser **đã tiêu thụ toàn bộ chuỗi**, xử lý giới hạn, cấu hình `parseBigDecimal` nếu cần và không chia sẻ đối tượng `DecimalFormat` có thể thay đổi trạng thái giữa nhiều luồng. Locale là một phần của hợp đồng, không phải lý do để parser đoán nhiều định dạng.

## 6. Ngày, giờ và timezone: hai quyết định riêng

**Ngày lịch (`LocalDate`)** và **thời điểm tuyệt đối (`Instant`)** là hai kiểu khác nhau. Ngày `28/11/2026` tự nó không chứa giờ hay timezone; chuỗi `2026-11-28T09:15:00+07:00` lại chứa cả offset, nên có thể xác định một `Instant`.

### Chuyển ngày theo mẫu rõ ràng và kiểm tra lịch

Với nguồn dùng `dd/MM/uuuu`, cấu hình formatter bất biến và `ResolverStyle.STRICT`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;

private static final DateTimeFormatter VI_DATE =
    DateTimeFormatter.ofPattern(
        "dd/MM/uuuu", Locale.forLanguageTag("vi-VN")
    ).withResolverStyle(ResolverStyle.STRICT);

LocalDate date = LocalDate.parse("28/11/2026", VI_DATE);
// 29/02/2024 hợp lệ vì năm nhuận.
// 29/02/2025 sẽ ném DateTimeParseException.
```

Trong `DateTimeFormatter`, `uuuu` là năm lịch theo dạng *proleptic year*. Nó kết hợp tự nhiên với `ResolverStyle.STRICT` khi parse ngày tháng không có kỷ nguyên. Chuỗi `"02/03/2026"` sẽ luôn là ngày 2 tháng 3 theo hợp đồng `dd/MM/uuuu`, không bị diễn giải thành `MM/dd`.

### Chuyển timestamp có offset sang `Instant`

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;

Instant eventTime = OffsetDateTime.parse(
    "2026-11-28T09:15:00+07:00",
    DateTimeFormatter.ISO_OFFSET_DATE_TIME
).toInstant();

System.out.println(eventTime);
// 2026-11-28T02:15:00Z
```

Nếu chuỗi chỉ là `2026-11-28T09:15:00`, không được tự nhận đó là UTC. Cần hợp đồng xác định `ZoneId`, ví dụ `Asia/Ho_Chi_Minh`, và chính sách xử lý giờ trùng/không tồn tại ở các timezone có DST.

```java
import java.time.LocalDateTime;
import java.time.ZoneId;

LocalDateTime local = LocalDateTime.parse("2026-11-28T09:15:00");
Instant instant = local.atZone(
    ZoneId.of("Asia/Ho_Chi_Minh")
).toInstant();
```

`atZone` áp dụng quy tắc giải quyết giờ trùng hoặc không tồn tại của Java. Nếu pipeline yêu cầu **từ chối** giờ mơ hồ do DST, cần kiểm tra `ZoneRules.getValidOffsets(local)` và quyết định rõ khi số offset khác 1.

Cuối cùng, nếu nguồn là epoch `1700000000`, cần khai báo **giây** hay **mili giây**:

```java
Instant seconds = Instant.ofEpochSecond(1_700_000_000L);
Instant millis  = Instant.ofEpochMilli(1_700_000_000L);
// Đây là hai thời điểm rất khác nhau.
```

Khi tổng hợp theo ngày, chọn `ZoneId` **nghiệp vụ**: một `Instant` có thể thuộc hai ngày khác nhau nếu đổi từ UTC sang `Asia/Ho_Chi_Minh`. Tính theo sai timezone làm kết quả `groupingBy(day)` lệch dù parse hợp lệ.

## 7. Boolean, enum và mã định danh: tránh ép kiểu dễ dãi

Một số API cho trạng thái giao hàng dưới dạng `"Y"`/`"N"`, một số cho `"true"`/`"false"`, một số dùng `1`/`0`. **Không** mặc định ba chuẩn này tương đương: cần một bảng ánh xạ được phê duyệt.

```java
static boolean parseActive(String raw) {
    return switch (raw == null ? "" : raw) {
        case "Y" -> true;
        case "N" -> false;
        default -> throw new IllegalArgumentException("ACTIVE_FORMAT");
    };
}
```

`Boolean.parseBoolean("anything")` trả về `false` với hầu hết chuỗi không phải `"true"`, khiến lỗi dữ liệu bị che khuất. Đối với dữ liệu nghiệp vụ, trạng thái không nhận diện được nên tạo lỗi cụ thể.

Enum cũng nên có tập giá trị xác định:

```java
enum PaymentStatus { PAID, PENDING, FAILED }

static PaymentStatus parseStatus(String raw) {
    if (raw == null) {
        throw new IllegalArgumentException("STATUS_MISSING");
    }
    return switch (raw) {
        case "PAID" -> PaymentStatus.PAID;
        case "PENDING" -> PaymentStatus.PENDING;
        case "FAILED" -> PaymentStatus.FAILED;
        default -> throw new IllegalArgumentException("UNKNOWN_STATUS");
    };
}
```

Nếu nghiệp vụ cho phép các dạng viết `" paid "`, `"Paid"` hoặc `"paid"`, có thể thống nhất áp dụng `strip()` và `toUpperCase(Locale.ROOT)` **trước** khi ánh xạ. Nhưng đó là quy tắc làm sạch được ghi trong hợp đồng, không phải hành vi tùy tiện của từng stage.

Đặc biệt, số điện thoại, mã bưu chính, mã đơn hàng, số tài khoản hoặc mã khách hàng có thể **chỉ gồm chữ số** nhưng vẫn nên lưu dạng `String`: chuyển sang `long` có thể làm mất số 0 đầu, gặp tràn số hoặc xóa định dạng có ý nghĩa.

## 8. Ví dụ hoàn chỉnh bằng Java 17: từ chuỗi sang bản ghi có kiểu

Nguồn ví dụ chứa:

| paymentId | amountText (EUR, cách viết `vi-VN`) | businessDateText | statusText |
|---|---|---|---|
| `p-001` | `1.234,50` | `28/11/2026` | `PAID` |
| `p-002` | `75,00` | `28/11/2026` | `PENDING` |
| `p-003` | `2000,00` | `28/11/2026` | `PAID` |
| `p-004` | `1,234.50` | `28/11/2026` | `PAID` |
| `p-005` | `10,00` | `29/02/2025` | `PAID` |

Trường `amountText` ở đây được quy ước là **số tiền EUR viết bằng cách tách số `vi-VN`**. Chuyển biểu diễn số **không phải** chuyển đổi tỷ giá. Dự án thực tế phải gắn `currency` với dữ liệu nếu có nhiều đồng tiền.

Đích là `Payment` có `BigDecimal amount`, `LocalDate businessDate` và `PaymentStatus status`. Hai dòng sai phải vào danh sách lỗi, không đi vào phép tổng hợp. Mã đầy đủ dưới đây có thể đặt trong một tệp `NormalizationExample.java` và chạy với Java 17:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.regex.Pattern;

public class NormalizationExample {
    enum PaymentStatus { PAID, PENDING, FAILED }

    record RawPayment(
        String paymentId,
        String amountText,
        String businessDateText,
        String statusText
    ) {}

    record Payment(
        String paymentId,
        BigDecimal amount,
        LocalDate businessDate,
        PaymentStatus status
    ) {}

    record Rejection(String paymentId, String reasonCode) {}
    // Chính xác một trong hai trường mang giá trị khi chuẩn hóa xong.
    record Outcome(Payment value, Rejection rejection) {}

    static final class RuleViolation extends RuntimeException {
        RuleViolation(String reasonCode) {
            super(reasonCode);
        }
    }

    private static final Pattern AMOUNT_FORMAT = Pattern.compile(
        "(?:0|[1-9][0-9]*|[1-9][0-9]{0,2}(?:\\.[0-9]{3})+)(?:,[0-9]{2})?"
    );

    private static final DateTimeFormatter DATE_FORMAT =
        DateTimeFormatter.ofPattern(
            "dd/MM/uuuu", Locale.forLanguageTag("vi-VN")
        ).withResolverStyle(ResolverStyle.STRICT);

    static BigDecimal parseAmount(String raw) {
        if (raw == null || raw.length() > 32
                || !AMOUNT_FORMAT.matcher(raw).matches()) {
            throw new RuleViolation("INVALID_AMOUNT_FORMAT");
        }
        String canonical = raw.replace(".", "").replace(',', '.');
        BigDecimal amount = new BigDecimal(canonical)
            .setScale(2, RoundingMode.UNNECESSARY);
        if (amount.precision() > 18) {
            throw new RuleViolation("AMOUNT_PRECISION");
        }
        return amount;
    }

    static LocalDate parseBusinessDate(String raw) {
        if (raw == null) {
            throw new RuleViolation("DATE_MISSING");
        }
        try {
            return LocalDate.parse(raw, DATE_FORMAT);
        } catch (DateTimeParseException ex) {
            throw new RuleViolation("INVALID_DATE");
        }
    }

    static PaymentStatus parseStatus(String raw) {
        if (raw == null) {
            throw new RuleViolation("STATUS_MISSING");
        }
        return switch (raw) {
            case "PAID" -> PaymentStatus.PAID;
            case "PENDING" -> PaymentStatus.PENDING;
            case "FAILED" -> PaymentStatus.FAILED;
            default -> throw new RuleViolation("UNKNOWN_STATUS");
        };
    }

    static Outcome normalize(RawPayment raw) {
        try {
            if (raw.paymentId() == null
                    || !raw.paymentId().matches("p-[0-9]{3}")) {
                throw new RuleViolation("INVALID_PAYMENT_ID");
            }
            return new Outcome(
                new Payment(
                    raw.paymentId(),
                    parseAmount(raw.amountText()),
                    parseBusinessDate(raw.businessDateText()),
                    parseStatus(raw.statusText())
                ),
                null
            );
        } catch (RuleViolation ex) {
            return new Outcome(
                null, new Rejection(raw.paymentId(), ex.getMessage())
            );
        }
    }

    public static void main(String[] args) {
        List<RawPayment> source = List.of(
            new RawPayment("p-001", "1.234,50", "28/11/2026", "PAID"),
            new RawPayment("p-002", "75,00", "28/11/2026", "PENDING"),
            new RawPayment("p-003", "2000,00", "28/11/2026", "PAID"),
            new RawPayment("p-004", "1,234.50", "28/11/2026", "PAID"),
            new RawPayment("p-005", "10,00", "29/02/2025", "PAID")
        );

        List<Payment> accepted = new ArrayList<>();
        List<Rejection> rejected = new ArrayList<>();
        for (RawPayment raw : source) {
            Outcome outcome = normalize(raw);
            if (outcome.value() != null) {
                accepted.add(outcome.value());
            } else {
                rejected.add(outcome.rejection());
            }
        }

        BigDecimal totalPaid = accepted.stream()
            .filter(p -> p.status() == PaymentStatus.PAID)
            .map(Payment::amount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.println("Accepted=" + accepted.size());
        System.out.println("Rejected=" + rejected.size());
        System.out.println("Total EUR paid=" + totalPaid.toPlainString());
        rejected.forEach(e -> System.out.println(
            e.paymentId() + " => " + e.reasonCode()
        ));
    }
}
```

Kết quả dự kiến:

```text
Accepted=3
Rejected=2
Total EUR paid=3234.50
p-004 => INVALID_AMOUNT_FORMAT
p-005 => INVALID_DATE
```

Ở đây, parser thực thi một **hợp đồng định dạng duy nhất**. Một chuỗi như `1,234.50` bị từ chối trước khi chuyển số, còn ngày không tồn tại `29/02/2025` không được tự “điều chỉnh” sang một ngày khác.

Ví dụ tạo danh sách `accepted` và `rejected` để quan sát kết quả trên dữ liệu nhỏ. Với file lớn hoặc stream vô hạn, các danh sách này cần được thay bằng xử lý tuần tự/sink có giới hạn, kèm checkpoint và backpressure; không giữ tất cả bản ghi trong RAM.

## 9. Chuẩn hóa là một stage có hợp đồng, không phải một loạt phép ép kiểu

Từ góc nhìn thiết kế pipeline:

```mermaid
flowchart TD
    A["RawPayment (chuỗi)"] --> B["Kiểm tra schema và trường bắt buộc"]
    B --> C["Parse theo format đã khai báo"]
    C --> D["Kiểm tra miền giá trị / quy tắc nghiệp vụ"]
    D --> E["Payment (BigDecimal, LocalDate, enum)"]
    E --> F["filter(PAID) / groupingBy(date) / tổng hợp"]
    B -->|Không hợp lệ| Q[(Quarantine)]
    C -->|Không parse được| Q
    D -->|Vi phạm quy tắc| Q
```

Phân biệt hai nhóm lỗi:

- **Lỗi định dạng/kiểu**: `"1,234.50"` không đúng mẫu, `"abc"` không phải số, `"29/02/2025"` không phải ngày hợp lệ, `"UNKNOWN"` không nằm trong tập enum.
- **Lỗi nghiệp vụ**: một số tiền parse được nhưng âm trong nghiệp vụ chỉ cho phép không âm; ngày thanh toán nằm ngoài khoảng cho phép; mã khách hàng không tồn tại khi join.

Việc *parse* thành công không chứng minh giá trị hợp lệ cho nghiệp vụ. Ngược lại, `"PENDING"` là trạng thái có kiểu và hợp lệ; nếu bài toán chỉ tính doanh thu đã thanh toán, nó được **lọc** sau bước chuẩn hóa, không phải bản ghi lỗi.

### Bảo đảm phép chuyển là có thể dự đoán

Các hàm chuẩn hóa lý tưởng là hàm xác định: cùng chuỗi đầu vào và cùng phiên bản hợp đồng tạo cùng kết quả hoặc cùng mã lỗi. Tránh:

- Suy đoán locale hoặc timezone từ cấu hình máy chạy.
- Tự chọn ngày hiện tại nếu parse thất bại.
- Tự thay `null` bằng 0 nếu 0 có ý nghĩa nghiệp vụ thật.
- Dùng `double` cho tổng tiền cần độ chính xác thập phân.
- Dùng `Boolean.parseBoolean` hoặc enum mặc định làm sai dữ liệu mà không nhận diện được.
- Chấp nhận nhiều cách viết mâu thuẫn mà không ghi nguồn/phiên bản schema.

Khi cần bổ sung định dạng mới, cách an toàn là **version hóa hợp đồng nguồn**, kiểm chứng từng phiên bản hoặc xác định quy tắc nhận dạng không nhập nhằng có căn cứ.

## 10. Lỗi, chất lượng dữ liệu và truy vết

Với batch, có thể chọn fail-fast khi bất kỳ bản ghi nào sai hoặc tiếp tục xử lý các bản ghi hợp lệ trong khi đưa bản ghi lỗi sang quarantine. Với streaming, lỗi lặp lại không nên gây một vòng retry vô hạn chặn cả partition.

Một bản ghi lỗi có cấu trúc có thể gồm:

| Trường lỗi | Mục đích |
|---|---|
| `sourceId`, `fileName` hoặc `partition/offset` | Xác định nguồn để đọc lại |
| `recordId` hoặc vị trí dòng | Liên kết với bản ghi nguồn |
| `fieldName` | Trường nào sai |
| `errorCode` | `INVALID_AMOUNT_FORMAT`, `INVALID_DATE`, `AMOUNT_PRECISION`… |
| `schemaVersion`, `ruleVersion` | Biết parser nào đã áp dụng |
| `observedAt` | Thời điểm phát hiện |
| Payload gốc hoặc tham chiếu an toàn | Phân tích và xử lý lại có kiểm soát |

Không nhất thiết phải ghi nguyên thông tin nhạy cảm vào log. Nên tách mã lỗi ổn định khỏi thông điệp dành cho người vận hành.

Để đối soát một công đoạn chuẩn hóa, trong cùng một phạm vi đọc cần có thể giải thích:

\[
\text{recordsRead}
= \text{recordsAccepted}
+ \text{recordsRejected}
\]

Giả định mỗi bản ghi nguồn được xử lý đúng một lần về mặt đếm tại ranh giới này. Phía sau `filter`, `flatMap`, join một-nhiều hoặc `groupingBy`, số bản ghi có thể thay đổi và cần một phép đối soát khác phù hợp từng stage.

Ví dụ nguồn có 5 dòng như trên: `recordsRead = 5`, `recordsAccepted = 3`, `recordsRejected = 2`; sau khi lọc `PAID` còn 2 giao dịch được tính vào tổng. Có thể mở rộng metric theo mã lỗi, phiên bản schema, source và tỷ lệ lỗi để cảnh báo khi nguồn bất ngờ thay đổi định dạng.

## 11. Batch, streaming và phân tán: giữ quy tắc nhất quán

Quy tắc chuyển kiểu phải **giống nhau** dù hệ thống chạy batch mỗi đêm hay xử lý sự kiện liên tục. Khác biệt nằm ở cách tổ chức đọc, lưu trạng thái và khôi phục:

| Khía cạnh | Batch | Streaming | Phân tán |
|---|---|---|---|
| Đơn vị áp dụng parse | Dòng hoặc lô dữ liệu hữu hạn | Từng event hoặc micro-batch | Từng partition/task |
| Thay đổi schema | Có thể chạy lại một partition | Có thể đồng thời nhận nhiều schema version | Mọi worker cần cùng rule version |
| Dữ liệu lỗi | File quarantine/report lỗi theo job | DLQ hoặc sink lỗi kèm offset | Tập hợp lỗi và metrics từ nhiều worker |
| Khôi phục | Chạy lại file/partition hoặc kỳ báo cáo | Replay offset cùng state/checkpoint | Retry task, tránh xử lý hai lần ở sink |
| Vấn đề thời gian | Chốt ngày theo kỳ | Event time khác ingestion time | Phải cùng timezone và quy tắc window ở các nút |

Nếu nhóm dữ liệu theo ngày sau khi parse timestamp, **đổi timezone có thể đổi khóa nhóm**. Trong streaming, cửa sổ thời gian và watermark còn quyết định mức chấp nhận dữ liệu đến trễ. Cần cố định quy tắc parse và chuyển timezone trước khi tính khóa nhóm, đồng thời ghi nhận phiên bản chuẩn hóa khi replay.

**Backpressure:** parse bản ghi thường khá nhẹ nhưng không miễn phí; định dạng sai hàng loạt có thể làm sink lỗi quá tải. Giới hạn tốc độ đọc, số bản ghi trong batch/queue và tốc độ ghi lỗi; theo dõi CPU, GC, queue length và error rate. Với dữ liệu có khả năng lớn bất thường, nên giới hạn độ dài chuỗi hoặc độ lớn payload trước khi chạy regex/parse.

**Phân tán:** `DateTimeFormatter` và `Pattern` bất biến có thể dùng lại, nhưng quy tắc chuẩn hóa phải nhất quán giữa worker. Không chia sẻ `DecimalFormat` có thể thay đổi trạng thái giữa nhiều luồng mà không có bảo vệ phù hợp. Đừng phụ thuộc default locale/timezone mỗi máy vì chúng có thể khác nhau.

## 12. Chuẩn xuất dữ liệu: tách định dạng bên ngoài và kiểu bên trong

Sau khi parse, dữ liệu nên mang kiểu phù hợp để tính toán. Khi ghi sang sink, cần một **hợp đồng serialize**:

- `BigDecimal("1234.50")` có thể xuất thành `"1234.50"` theo dạng thập phân chuẩn, độc lập locale; giữ precision/scale phù hợp với schema đích.
- `LocalDate` có thể xuất theo ISO `"2026-11-28"` hoặc trường DATE thực của database.
- `Instant` có thể xuất theo ISO 8601 với `Z` hoặc trường timestamp có ngữ nghĩa timezone được công bố.
- Enum được xuất theo mã chuẩn như `"PAID"`, không phụ thuộc tên hiển thị dịch sang ngôn ngữ tự nhiên.
- Mã định danh phải giữ nguyên ý nghĩa và không qua `NumberFormat`.

```java
BigDecimal normalizedAmount = new BigDecimal("1234.50");
String amountForWire = normalizedAmount.toPlainString();
String dayForWire = LocalDate.of(2026, 11, 28).toString();
// amountForWire = "1234.50"
// dayForWire = "2026-11-28"
```

Không nên dùng `String.format("%f", value)` với locale mặc định của máy để phát dữ liệu JSON hoặc khóa phân vùng, vì cách hiển thị có thể đổi theo môi trường. Định dạng **hiển thị cho người dùng** nên được xử lý riêng bằng locale theo giao diện; định dạng **trao đổi giữa hệ thống** cần ổn định theo hợp đồng.

## 13. Bảng kiểm thử theo ranh giới và các lỗi thường gặp

| Trường hợp | Đầu vào | Kết quả mong đợi |
|---|---|---|
| Số đúng có phân nhóm | `1.234,50` | `BigDecimal("1234.50")` |
| Số đúng không phân nhóm | `1234,50` | `BigDecimal("1234.50")` |
| Thiếu số lẻ | `1,2` | `INVALID_AMOUNT_FORMAT` |
| Định dạng số trái quy ước | `1,234.50` | `INVALID_AMOUNT_FORMAT` |
| Giá trị âm | `-1,00` | `INVALID_AMOUNT_FORMAT` theo hợp đồng mẫu |
| Chuỗi quá dài | Hơn 32 ký tự | `INVALID_AMOUNT_FORMAT` |
| Số vượt precision | Quá 18 chữ số có nghĩa ở scale 2 | `AMOUNT_PRECISION` |
| Ngày nhuận đúng | `29/02/2024` | `LocalDate(2024,2,29)` |
| Ngày sai lịch | `29/02/2025` | `INVALID_DATE` |
| Đảo ngày và tháng | `11/28/2026` | `INVALID_DATE` |
| Trạng thái đúng | `PAID` | `PaymentStatus.PAID` |
| Trạng thái chữ thường | `paid` | `UNKNOWN_STATUS` theo hợp đồng mẫu |
| Trường bắt buộc thiếu | `null` | Mã lỗi phù hợp trường |
| Timestamp có offset | `2026-11-28T09:15:00+07:00` | `2026-11-28T02:15:00Z` |

Các phép kiểm chứng tiếp theo của pipeline nên gồm tổng doanh thu sau chuẩn hóa, số bản ghi lọc, xử lý lại cùng dữ liệu, nguồn rỗng, thứ tự bản ghi thay đổi, dữ liệu đến trễ và thay đổi phiên bản schema.

Đối với một quy tắc có thể liên quan đến số tiền, cần kiểm chứng thêm **biên tối đa trong cơ sở dữ liệu đích**, các phép cộng nhiều giá trị và chính sách làm tròn cuối cùng nếu có.

## 14. Bài tập vận dụng

**Bài 1 — Viết hợp đồng.** Một CSV do đối tác gửi có các trường `orderId`, `quantity`, `unitPrice`, `paidAt` và `status`. `unitPrice` có định dạng `1.234,50`; `paidAt` có dạng `28/11/2026 09:15` nhưng không kèm timezone. Hãy lập bảng hợp đồng cho từng trường: kiểu Java, format, locale, timezone, chính sách `null`, giới hạn và mã lỗi. Phân biệt trường nào cần được xác nhận lại với đối tác trước khi parse.

**Bài 2 — Giải thích lỗi ngầm.** Với các chuỗi `"1.234"`, `"00123"`, `"false"`, `"no"` và `"01/02/2026"`, hãy chỉ ra ít nhất hai cách hiểu khả dĩ và thiết kế quy tắc chấp nhận/từ chối nhằm loại bỏ nhập nhằng.

**Bài 3 — Mở rộng code Java.** Mở rộng `NormalizationExample` thêm `currency` chỉ cho phép `EUR` và `VND`, với scale được thiết kế theo từng currency. Không cộng trực tiếp hai currency. Hãy viết kiểm thử chứng minh đầu vào sai format không thể âm thầm tạo giá trị đúng kiểu nhưng sai nghĩa.

**Bài 4 — Dữ liệu đến trễ.** Một hệ thống tạo báo cáo doanh thu theo ngày giờ Việt Nam, nhưng sự kiện chứa `Instant` UTC. Hãy chỉ ra pipeline cần thực hiện chuyển kiểu và chuyển timezone ở công đoạn nào, cách xác định khóa ngày, và điều gì xảy ra nếu một event gần nửa đêm đến sau khi cửa sổ đã chốt.

### Ghi nhớ

**Mỗi phép chuyển kiểu cần một hợp đồng định dạng xác định.** Kiểm tra chuỗi gốc, parse sang kiểu thích hợp, kiểm chứng phạm vi và nghiệp vụ, rồi xuất dữ liệu theo chuẩn ổn định. Làm rõ locale, timezone, precision, scale và chính sách lỗi từ đầu giúp các phép lọc, join, gom nhóm và tổng hợp giữ cùng một ý nghĩa khi chạy trong batch, streaming hoặc hệ phân tán.
