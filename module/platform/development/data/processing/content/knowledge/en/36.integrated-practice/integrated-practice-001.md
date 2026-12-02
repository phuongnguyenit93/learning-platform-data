# Chuẩn hóa danh sách giao dịch với quy tắc dữ liệu thiếu rõ ràng

## Mục tiêu thực hành

Trong bài thực hành tổng hợp này, người học sẽ xây dựng một pipeline xử lý danh sách giao dịch từ dữ liệu thô tới báo cáo tổng hợp. Trọng tâm là **định nghĩa và thực thi rõ ràng cách xử lý dữ liệu thiếu**, tránh việc gán mặc định tùy tiện rồi làm sai kết quả.

Sau khi hoàn thành, người học có thể:

1. Phân biệt **trường vắng mặt**, **giá trị `null`**, **chuỗi rỗng**, **giá trị đại diện cho thiếu** và **giá trị có mặt nhưng sai quy tắc**.
2. Viết hợp đồng cho từng trường: bắt buộc hay tùy chọn, cách chuẩn hóa, giá trị thay thế được phép, giới hạn và mã lỗi.
3. Thiết kế pipeline gồm đọc → chuẩn hóa/kiểm tra → lọc nghiệp vụ → nhóm/tổng hợp → đối soát, có đầu ra cho bản ghi không hợp lệ.
4. Cài đặt một chương trình **Java 17** với Java Collections và Stream API, dùng `BigDecimal`, `Instant`, `Map`, `record`, `Optional` hoặc kiểu kết quả rõ nghĩa khi phù hợp.
5. Đối soát số bản ghi đầu vào, được nhận, bị lọc, bị từ chối; kiểm tra tổng tiền mà không cộng lẫn đơn vị tiền tệ.
6. Xây dựng ma trận kiểm thử giá trị thiếu, giá trị biên, lỗi, dữ liệu trùng, dữ liệu đến muộn và xử lý lại.
7. Giải thích những thay đổi cần thiết khi chuyển từ một danh sách nằm trong bộ nhớ sang **batch, streaming hoặc xử lý phân tán**.

Đây là một bài thực hành của module **DATA_PROCESSING**. Các quy tắc được chọn trong bài là **hợp đồng minh họa**, cần được thay bằng hợp đồng của dữ liệu và nghiệp vụ thật khi triển khai.

## 1. Bối cảnh: chuẩn hóa dữ liệu giao dịch trước khi tính toán

Một hệ thống nhận giao dịch từ nhiều nguồn: tệp CSV xuất cuối ngày, sự kiện phát qua broker và API của hệ thống bán hàng. Mỗi nguồn có thể biểu diễn dữ liệu khác nhau.

| Tình huống dữ liệu thô | Tác động nếu không xử lý rõ ràng |
| --- | --- |
| Mã khách hàng `" c-01 "` có khoảng trắng/khác hoa thường | Một khách hàng có thể bị chia thành nhiều nhóm. |
| `amount = "25.50"` là chuỗi | Phải kiểm tra định dạng và miền trước khi cộng. |
| Không có khóa `amount` | Không thể suy ra số tiền; cần ghi lỗi có nguồn gốc. |
| Có khóa `amount` nhưng giá trị `null` | Trường tồn tại nhưng dữ liệu bị thiếu tại nguồn. |
| `amount = "  "` | Chuỗi chỉ có khoảng trắng; khác việc khóa không tồn tại. |
| `amount = "N/A"` | Giá trị thay thế theo quy ước nguồn; không phải số 0. |
| Không có `channel` | Hợp đồng có thể cho phép dùng nhóm `"UNKNOWN"` và ghi nguồn gốc giá trị. |
| Không có `customerId` | Không được tự tạo khách hàng giả nếu giao dịch phải quy về khách hàng thật. |
| `occurredAt` không có offset múi giờ | Không thể xác định `Instant` duy nhất nếu thiếu quy tắc múi giờ. |
| `status = "CANCELLED"` | Có thể là giao dịch hợp lệ cần loại khỏi doanh thu, không phải bản ghi lỗi. |

Ví dụ, nếu coi `"N/A"` là `0` rồi tổng hợp, báo cáo vẫn hiển thị số tiền nhưng không ai biết đã mất dữ liệu. Nếu mọi giao dịch thiếu `channel` bị loại, thống kê doanh thu có thể thiên lệch theo nguồn gửi. Vì vậy phải tách **quyết định dữ liệu** khỏi **quyết định nghiệp vụ**.

### 1.1. Kết quả đầu ra mong muốn

Bài thực hành tạo ba nhánh có ý nghĩa độc lập:

```text
Raw transactions (Map<String,String>)
                  |
                  v
       [Nhận diện loại thiếu]
                  |
                  v
       [Chuẩn hóa + kiểm tra]
              /         \
             /           \
   không hợp lệ        hợp lệ
         |                 |
         v                 v
  REJECTED + Issues   [Lọc status]
                         /     \
                   CANCELLED   PAID
                       |         |
                       v         v
                    FILTERED  ACCEPTED
                                  |
                                  v
                       [Group by currency, channel]
                                  |
                                  v
                         [BigDecimal sum]
                                  |
                                  v
                          [Đối soát + báo cáo]
```

Trong ví dụ, mỗi hàng đầu vào được phân loại đúng một trong ba nhánh: `REJECTED`, `FILTERED`, `ACCEPTED`. Không có thao tác tự động xóa bản ghi lỗi bằng `.filter(Objects::nonNull)` rồi quên thống kê.

## 2. Phân loại dữ liệu thiếu trước khi viết code

### 2.1. Các trạng thái cần phân biệt

Giả sử đầu vào biểu diễn một bản ghi bằng `Map<String, String>`:

```java
Map<String, String> absent = Map.of("transactionId", "T-01");
// Không có key "amount".

Map<String, String> presentNull = new java.util.LinkedHashMap<>();
presentNull.put("transactionId", "T-02");
presentNull.put("amount", null);
// Có key "amount", nhưng value == null.

Map<String, String> blank = Map.of("amount", "   ");
// Có key với chuỗi chỉ chứa khoảng trắng.

Map<String, String> placeholder = Map.of("amount", "N/A");
// Có chuỗi đại diện cho dữ liệu thiếu theo hợp đồng.
```

Trong Java, `map.get("amount") == null` **không phân biệt** một khóa không tồn tại với khóa tồn tại nhưng giá trị `null`. Phải dùng thêm `map.containsKey("amount")` khi sự khác nhau đó có ý nghĩa đối soát.

| Trạng thái | Dấu hiệu sau bước kiểm tra | Ví dụ | Quy tắc trong bài |
| --- | --- | --- | --- |
| `ABSENT` | Không có key | Không có `amount` | Trường bắt buộc: từ chối; `channel`: dùng `UNKNOWN`. |
| `NULL_VALUE` | Có key, value là `null` | `amount = null` | Từ chối nếu bắt buộc; `channel`: dùng `UNKNOWN`. |
| `BLANK` | Chuỗi rỗng sau `strip()` | `customerId = "  "` | Từ chối nếu bắt buộc; `channel`: dùng `UNKNOWN`. |
| `PLACEHOLDER` | Một token thiếu đã công bố | `"N/A"`, `"NULL"`, `"?"`, `"-"` | Từ chối nếu bắt buộc; `channel`: dùng `UNKNOWN`. |
| `PRESENT` | Có giá trị không thuộc bốn loại trên | `"25.50"` | Tiếp tục kiểm tra định dạng và ngữ nghĩa. |

**Lưu ý:** token `"NULL"` hoặc `"-"` có thể là dữ liệu hợp lệ trong một miền khác. Chúng chỉ được xem là ký hiệu thiếu **vì hợp đồng của bài thực hành đã chọn như vậy cho các trường đang xử lý**. Không tái sử dụng quy tắc này cho mọi dự án nếu không xác nhận nguồn.

### 2.2. Dữ liệu thiếu không đồng nghĩa dữ liệu sai định dạng

`amount = "abc"` có giá trị hiện diện nhưng không phân tích được thành số. Trường hợp này phải mang mã lỗi **`INVALID_AMOUNT_FORMAT`**, khác với **`REQUIRED_MISSING`**. Tương tự, `amount = "0.00"` đúng định dạng nhưng nằm ngoài miền tiền dương; đó là **`AMOUNT_OUT_OF_RANGE`**.

Việc phân biệt mã lỗi giúp biết cần sửa parser, hệ thống nguồn, hợp đồng hay dữ liệu nghiệp vụ. Nó cũng giúp đánh giá liệu một cập nhật quy tắc chuẩn hóa có làm tỷ lệ từ chối thay đổi hay không.

### 2.3. Không đồng nhất nullability với giá trị mặc định

Ba ý nghĩa khác nhau:

- **Không cho thiếu:** `amount`, `transactionId`, `customerId`, `currency`, `status`, `occurredAt` phải hiện diện và hợp lệ.
- **Cho thiếu và có mặc định rõ:** `channel` được chuyển thành `"UNKNOWN"` nếu thuộc một trong bốn trạng thái thiếu nêu trên.
- **Cho thiếu nhưng không có mặc định:** với trường như `note` hay `couponCode` trong hệ thống mở rộng, có thể dùng `Optional.empty()` hoặc trạng thái vắng mặt; không tự chọn `"UNKNOWN"` hay `0`.

Một mặc định phải được phép bởi **ý nghĩa nghiệp vụ**, không chỉ vì giá trị mặc định giúp code không ném ngoại lệ.

## 3. Chốt hợp đồng giao dịch minh họa

### 3.1. Schema đầu vào

| Trường | Kiểu đầu vào | Bắt buộc? | Chuẩn hóa | Kiểm tra và xử lý |
| --- | --- | --- | --- | --- |
| `transactionId` | Chuỗi | Có | `strip()`, viết hoa `Locale.ROOT` | Phải khớp `T-[0-9]{2}`; thiếu hoặc sai → reject. |
| `customerId` | Chuỗi | Có | `strip()`, viết hoa `Locale.ROOT` | Phải khớp `C-[0-9]{2}`; thiếu hoặc sai → reject. |
| `amount` | Chuỗi | Có | `strip()` | Số thập phân không âm về cú pháp, tối đa hai chữ số thập phân; giá trị thực phải `> 0` và `<= 1_000_000.00`. |
| `currency` | Chuỗi | Có | `strip()`, viết hoa | Chỉ `VND` hoặc `USD`; thiếu → reject, **không suy ra theo nguồn**. |
| `status` | Chuỗi | Có | `strip()`, viết hoa | `PAID` hoặc `CANCELLED`; status sai → reject. |
| `occurredAt` | Chuỗi | Có | `strip()`, parse offset date-time | Phải chuyển được thành `Instant` với offset múi giờ rõ ràng; thiếu hoặc sai → reject. |
| `channel` | Chuỗi | Không | `strip()`, viết hoa | `WEB`, `STORE`, `PARTNER`; nếu thiếu → `UNKNOWN` kèm dấu vết mặc định; nếu có nhưng khác tập cho phép → reject. |

Đây là **bài tập dùng mã giả lập**, nên mẫu mã ID hai chữ số, giới hạn tiền và hai đơn vị tiền tệ chỉ có tác dụng tạo tình huống minh họa. Ứng dụng thật phải có schema, định nghĩa đơn vị, điều kiện làm tròn và tính tương thích đã được các bên ký kết.

### 3.2. Hợp đồng của `amount`

Chấp nhận cú pháp thập phân:

```text
(0|[1-9][0-9]*)(\.[0-9]{1,2})?
```

Trong Java string literal, dấu gạch chéo trước dấu chấm phải được escape thành `\\.`. Ví dụ:

| Raw amount | Kiểm tra định dạng | Kiểm tra miền | Kết quả |
| --- | --- | --- | --- |
| `"0.01"` | Hợp lệ | Hợp lệ | Chấp nhận. |
| `"1000000.00"` | Hợp lệ | Cận trên được tính | Chấp nhận. |
| `"0"` hoặc `"0.00"` | Hợp lệ | `<= 0` | Từ chối `AMOUNT_OUT_OF_RANGE`. |
| `"1000000.01"` | Hợp lệ | Vượt cận trên | Từ chối `AMOUNT_OUT_OF_RANGE`. |
| `"-1.00"` | Không hợp lệ | Không kiểm tra miền | Từ chối `INVALID_AMOUNT_FORMAT`. |
| `"1.234"` | Không hợp lệ | Không kiểm tra miền | Từ chối `INVALID_AMOUNT_FORMAT`. |
| `"001.00"` | Không hợp lệ | Không kiểm tra miền | Từ chối `INVALID_AMOUNT_FORMAT`. |
| `"1e3"`, `"1,000.00"` | Không hợp lệ | Không kiểm tra miền | Từ chối `INVALID_AMOUNT_FORMAT`. |
| `"N/A"` | `PLACEHOLDER` | Không kiểm tra miền | Từ chối `REQUIRED_MISSING`. |
| `null` | `NULL_VALUE` | Không kiểm tra miền | Từ chối `REQUIRED_MISSING`. |

Không dùng `double` để cộng tiền. `BigDecimal` tạo từ chuỗi giúp giữ giá trị thập phân chính xác; `compareTo` so sánh giá trị không yêu cầu scale giống nhau. Quy tắc làm tròn và chuyển đổi tiền tệ **không nằm trong pipeline minh họa**.

### 3.3. Hợp đồng cho trường thời gian

`occurredAt` dùng cú pháp offset date-time, ví dụ:

```text
2026-01-01T08:00:00Z
2026-01-01T15:00:00+07:00
```

Hai chuỗi trên cùng biểu diễn một mốc `Instant`. Giá trị `"2026-01-01T08:00:00"` không mang offset nên bị từ chối trong hợp đồng này. Không gắn múi giờ máy chủ để “sửa” thiếu sót mà không có quy tắc.

### 3.4. Hợp đồng phân tuyến

Sau chuẩn hóa và kiểm tra **toàn bộ bản ghi**:

1. Nếu có vi phạm bắt buộc, format, miền giá trị hoặc tập cho phép → `REJECTED`.
2. Nếu hợp lệ và `status == CANCELLED` → `FILTERED`; giao dịch không góp tiền vào doanh thu.
3. Nếu hợp lệ và `status == PAID` → `ACCEPTED`; tham gia tổng hợp.
4. `channel` thiếu được chuẩn hóa thành `UNKNOWN`, đồng thời `channelOrigin = DEFAULT_MISSING`.
5. `channel = "UNKNOWN"` do nguồn gửi **không được chấp nhận** như một giá trị bình thường: hợp đồng chỉ cho phép `UNKNOWN` được tạo bởi bước mặc định, nhằm giữ rõ nguồn gốc dữ liệu.

Điều kiện (5) là lựa chọn chủ đích của bài. Với hệ thống thật, đội dữ liệu có thể thống nhất chấp nhận `"UNKNOWN"` từ nguồn và gắn một `origin` khác.

## 4. Ranh giới pipeline và bất biến cần đối soát

Các bước trong bài:

```text
[RawTxn]
   |
   +-- readField: ABSENT / NULL_VALUE / BLANK / PLACEHOLDER / PRESENT
   |
   +-- validate required / parse amount / parse time / validate enum
   |
   +-- outcome: Transaction hoặc danh sách Issue
   |
   +-- status filter: CANCELLED -> filtered; PAID -> accepted
   |
   +-- group accepted by (currency, channel)
   |
   +-- sum amount with BigDecimal
   |
   +-- report: accepted, filtered, rejected, totals, imputation count
```

Vì mỗi raw transaction đi đúng một nhánh, ta cần:

\[
N_{\text{input}}
=
N_{\text{accepted}}+
N_{\text{filtered}}+
N_{\text{rejected}}
\]

Khi tổng hợp, chỉ cộng các bản ghi `PAID` đã qua kiểm tra. **Không cộng USD và VND vào một con số duy nhất.** Với một đơn vị tiền tệ \(c\), bất biến là:

\[
\sum_{\substack{t\in accepted\\t.currency=c}} t.amount
=
\sum_{\substack{g\in groups\\g.currency=c}} total(g)
\]

Đối với giá trị mặc định, còn cần:

\[
N_{\text{defaulted-channel}}
=
\left|\{t\in accepted\cup filtered : t.channelOrigin=DEFAULT\_MISSING\}\right|
\]

Bộ đếm ở ví dụ sẽ tính trên **bản ghi hợp lệ**, gồm accepted và filtered; bản ghi rejected có thể cũng thiếu channel nhưng không được tính vào số giao dịch chuẩn hóa thành công.

## 5. Mô hình lỗi có cấu trúc, không làm mất bằng chứng

Kết quả chuẩn hóa nên diễn đạt được:

- Bản ghi nào được nhận, các trường đã chuẩn hóa là gì.
- Bản ghi nào sai, sai ở trường nào, do thiếu hay giá trị không hợp lệ.
- Nếu một trường tùy chọn được gán mặc định, **vì sao** và **ở bước nào**.
- Vị trí hoặc tham chiếu bản ghi nguồn để tái xử lý.

Trong ví dụ, `Issue(field, code, detail)` không lưu raw payload. `detail` chứa tên trạng thái thiếu hoặc một nhãn ngắn, tránh vô tình ghi giá trị nhạy cảm ra log. Một bản ghi có nhiều lỗi sẽ trả **danh sách lỗi**, không chỉ lỗi gặp đầu tiên. Như vậy có thể phát hiện đồng thời `amount` thiếu và `customerId` sai.

Đầu vào `null` ở mức danh sách khác `null` ở mức phần tử: lời gọi `process(null)` sẽ bị từ chối như lỗi hợp đồng API, còn một phần tử null trong danh sách được ghi nhận là bản ghi `REJECTED` để không làm hỏng toàn bộ lô.

## 6. Java 17: chương trình tích hợp chạy độc lập

Chương trình sau sử dụng Java 17 tiêu chuẩn; không cần thư viện ngoài. Để thực hành, lưu thành tệp tên `NormalizeTransactionPractice.java`, sau đó biên dịch/chạy trong môi trường Java 17 phù hợp với máy học tập.

Ví dụ cố ý giữ dữ liệu đầu vào ở dạng `Map<String,String>` vì cần phân biệt **khóa không có** và **khóa có nhưng giá trị null**. Trong hệ thống thật, lớp đọc CSV/JSON có thể chuyển thành mô hình khác; lớp chuẩn hóa phải nhận được metadata tương đương để không đánh mất khác biệt này.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

public class NormalizeTransactionPractice {

    enum MissingKind {
        ABSENT, NULL_VALUE, BLANK, PLACEHOLDER, PRESENT
    }

    enum ChannelOrigin {
        SUPPLIED, DEFAULT_MISSING
    }

    enum TxStatus {
        PAID, CANCELLED
    }

    record FieldValue(String text, MissingKind kind) {}

    // Map giữ nguyên khả năng phân biệt absent với present-null.
    record RawTxn(Map<String, String> fields) {}

    record Txn(
            String transactionId,
            String customerId,
            BigDecimal amount,
            String currency,
            TxStatus status,
            Instant occurredAt,
            String channel,
            ChannelOrigin channelOrigin
    ) {}

    record Issue(String field, String code, String detail) {}

    record Validation(Txn value, List<Issue> issues) {
        Validation {
            issues = List.copyOf(issues);
        }
        boolean isValid() {
            return value != null && issues.isEmpty();
        }
    }

    record Rejected(int inputIndex, List<Issue> issues) {
        Rejected {
            issues = List.copyOf(issues);
            if (issues.isEmpty()) {
                throw new IllegalArgumentException("rejection needs an issue");
            }
        }
    }

    record GroupKey(String currency, String channel)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byCurrency = currency.compareTo(other.currency);
            return byCurrency != 0
                    ? byCurrency : channel.compareTo(other.channel);
        }
    }

    record Report(
            List<Txn> accepted,
            List<Txn> filtered,
            List<Rejected> rejected,
            Map<GroupKey, BigDecimal> totals
    ) {
        Report {
            accepted = List.copyOf(accepted);
            filtered = List.copyOf(filtered);
            rejected = List.copyOf(rejected);
            totals = Collections.unmodifiableMap(new TreeMap<>(totals));
        }
    }

    private static final Pattern MONEY = Pattern.compile(
            "(?:0|[1-9][0-9]*)(?:\\.[0-9]{1,2})?"
    );
    private static final Pattern TX_ID = Pattern.compile("T-[0-9]{2}");
    private static final Pattern CUSTOMER_ID = Pattern.compile("C-[0-9]{2}");
    private static final BigDecimal MAX_AMOUNT =
            new BigDecimal("1000000.00");

    private static final Set<String> PLACEHOLDERS =
            Set.of("N/A", "NULL", "?", "-");
    private static final Set<String> CURRENCIES =
            Set.of("VND", "USD");
    private static final Set<String> CHANNELS =
            Set.of("WEB", "STORE", "PARTNER");

    static FieldValue readField(Map<String, String> fields, String key) {
        if (!fields.containsKey(key)) {
            return new FieldValue(null, MissingKind.ABSENT);
        }
        String raw = fields.get(key);
        if (raw == null) {
            return new FieldValue(null, MissingKind.NULL_VALUE);
        }
        String normalized = raw.strip();
        if (normalized.isEmpty()) {
            return new FieldValue(null, MissingKind.BLANK);
        }
        if (PLACEHOLDERS.contains(normalized.toUpperCase(Locale.ROOT))) {
            return new FieldValue(null, MissingKind.PLACEHOLDER);
        }
        return new FieldValue(normalized, MissingKind.PRESENT);
    }

    static String required(
            Map<String, String> fields,
            String key,
            List<Issue> issues
    ) {
        FieldValue field = readField(fields, key);
        if (field.kind() != MissingKind.PRESENT) {
            issues.add(new Issue(
                    key, "REQUIRED_MISSING", field.kind().name()
            ));
            return null;
        }
        return field.text();
    }

    static Validation normalize(RawTxn raw) {
        if (raw == null) {
            return new Validation(null, List.of(
                    new Issue("record", "NULL_ROW", "NULL_VALUE")
            ));
        }
        if (raw.fields() == null) {
            return new Validation(null, List.of(
                    new Issue("record", "MISSING_FIELDS_OBJECT", "NULL_VALUE")
            ));
        }

        List<Issue> issues = new ArrayList<>();
        Map<String, String> f = raw.fields();

        String id = required(f, "transactionId", issues);
        if (id != null) {
            id = id.toUpperCase(Locale.ROOT);
            if (!TX_ID.matcher(id).matches()) {
                issues.add(new Issue(
                        "transactionId", "INVALID_ID", "PATTERN"
                ));
            }
        }

        String customerId = required(f, "customerId", issues);
        if (customerId != null) {
            customerId = customerId.toUpperCase(Locale.ROOT);
            if (!CUSTOMER_ID.matcher(customerId).matches()) {
                issues.add(new Issue(
                        "customerId", "INVALID_CUSTOMER_ID", "PATTERN"
                ));
            }
        }

        String moneyText = required(f, "amount", issues);
        BigDecimal amount = null;
        if (moneyText != null) {
            if (!MONEY.matcher(moneyText).matches()) {
                issues.add(new Issue(
                        "amount", "INVALID_AMOUNT_FORMAT", "GRAMMAR"
                ));
            } else {
                amount = new BigDecimal(moneyText);
                if (amount.signum() <= 0
                        || amount.compareTo(MAX_AMOUNT) > 0) {
                    issues.add(new Issue(
                            "amount", "AMOUNT_OUT_OF_RANGE", "DOMAIN"
                    ));
                }
            }
        }

        String currency = required(f, "currency", issues);
        if (currency != null) {
            currency = currency.toUpperCase(Locale.ROOT);
            if (!CURRENCIES.contains(currency)) {
                issues.add(new Issue(
                        "currency", "INVALID_CURRENCY", "ALLOWED_VALUES"
                ));
            }
        }

        String statusText = required(f, "status", issues);
        TxStatus status = null;
        if (statusText != null) {
            try {
                status = TxStatus.valueOf(
                        statusText.toUpperCase(Locale.ROOT)
                );
            } catch (IllegalArgumentException invalid) {
                issues.add(new Issue(
                        "status", "INVALID_STATUS", "ALLOWED_VALUES"
                ));
            }
        }

        String occurredAtText = required(f, "occurredAt", issues);
        Instant occurredAt = null;
        if (occurredAtText != null) {
            try {
                occurredAt = OffsetDateTime.parse(
                        occurredAtText,
                        DateTimeFormatter.ISO_OFFSET_DATE_TIME
                ).toInstant();
            } catch (DateTimeParseException invalid) {
                issues.add(new Issue(
                        "occurredAt", "INVALID_TIMESTAMP", "FORMAT"
                ));
            }
        }

        FieldValue channelField = readField(f, "channel");
        String channel;
        ChannelOrigin origin;
        if (channelField.kind() == MissingKind.PRESENT) {
            channel = channelField.text().toUpperCase(Locale.ROOT);
            origin = ChannelOrigin.SUPPLIED;
            if (!CHANNELS.contains(channel)) {
                issues.add(new Issue(
                        "channel", "INVALID_CHANNEL", "ALLOWED_VALUES"
                ));
            }
        } else {
            // Mặc định này là quy tắc rõ ràng cho trường tùy chọn.
            channel = "UNKNOWN";
            origin = ChannelOrigin.DEFAULT_MISSING;
        }

        if (!issues.isEmpty()) {
            return new Validation(null, issues);
        }
        return new Validation(new Txn(
                id, customerId, amount, currency,
                status, occurredAt, channel, origin
        ), List.of());
    }

    static Report process(List<RawTxn> source) {
        if (source == null) {
            throw new IllegalArgumentException("source must not be null");
        }

        List<Txn> accepted = new ArrayList<>();
        List<Txn> filtered = new ArrayList<>();
        List<Rejected> rejected = new ArrayList<>();

        for (int i = 0; i < source.size(); i++) {
            Validation result = normalize(source.get(i));
            if (!result.isValid()) {
                rejected.add(new Rejected(i, result.issues()));
            } else if (result.value().status() == TxStatus.CANCELLED) {
                filtered.add(result.value());
            } else {
                accepted.add(result.value());
            }
        }

        Map<GroupKey, BigDecimal> totals = accepted.stream()
                .collect(Collectors.groupingBy(
                        tx -> new GroupKey(tx.currency(), tx.channel()),
                        TreeMap::new,
                        Collectors.mapping(
                                Txn::amount,
                                Collectors.reducing(
                                        BigDecimal.ZERO, BigDecimal::add
                                )
                        )
                ));

        return new Report(accepted, filtered, rejected, totals);
    }

    static RawTxn raw(
            String id, String customer, String amount,
            String currency, String status, String time, String channel
    ) {
        Map<String, String> fields = new LinkedHashMap<>();
        fields.put("transactionId", id);
        fields.put("customerId", customer);
        fields.put("amount", amount);
        fields.put("currency", currency);
        fields.put("status", status);
        fields.put("occurredAt", time);
        fields.put("channel", channel);
        return new RawTxn(fields);
    }

    // Tạo bản sao chỉ thiếu một key, giữ dữ liệu ban đầu cho fixture.
    static RawTxn without(RawTxn row, String key) {
        Map<String, String> copy = new LinkedHashMap<>(row.fields());
        copy.remove(key);
        return new RawTxn(copy);
    }

    static boolean hasIssue(
            Report report, int index, String field,
            String code, String detail
    ) {
        return report.rejected().stream()
                .filter(r -> r.inputIndex() == index)
                .flatMap(r -> r.issues().stream())
                .anyMatch(i -> i.field().equals(field)
                        && i.code().equals(code)
                        && i.detail().equals(detail));
    }

    static void check(boolean actual, String label) {
        if (!actual) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        String utc = "2026-01-01T08:00:00Z";
        List<RawTxn> rows = new ArrayList<>();

        // 0..5: 5 giao dịch PAID hợp lệ và 1 CANCELLED hợp lệ.
        rows.add(raw(" t-01 ", "c-01", "100.00", "vnd",
                "paid", utc, " web "));
        rows.add(without(raw("T-02", "C-02", "25.50", "VND",
                "PAID", "2026-01-01T15:05:00+07:00", "WEB"), "channel"));
        rows.add(raw("T-03", "C-01", "20.00", "USD",
                "PAID", utc, "STORE"));
        rows.add(raw("T-04", "C-01", "9.00", "VND",
                "CANCELLED", utc, "WEB"));
        rows.add(raw("T-05", "C-03", "1.50", "VND",
                "PAID", utc, null));
        rows.add(raw("T-06", "C-03", "3.50", "VND",
                "PAID", utc, "  "));

        // 6..17: các dạng thiếu hoặc sai hợp đồng.
        rows.add(without(raw("T-07", "C-01", "7.00", "VND",
                "PAID", utc, "WEB"), "amount"));
        rows.add(raw("T-08", "C-02", null, "VND",
                "PAID", utc, "WEB"));
        rows.add(raw("T-09", "C-02", "   ", "VND",
                "PAID", utc, "WEB"));
        rows.add(raw("T-10", "C-02", "N/A", "VND",
                "PAID", utc, "WEB"));
        rows.add(raw("T-11", "  ", "10.00", "VND",
                "PAID", utc, "WEB"));
        rows.add(raw("T-12", "C-01", "0.00", "VND",
                "PAID", utc, "WEB"));
        rows.add(raw("T-13", "C-01", "8.00", "VND",
                "PAID", "bad-time", "WEB"));
        rows.add(null); // ArrayList có thể chứa null.
        rows.add(raw("T-14", "C-03", "8.00", null,
                "PAID", utc, "WEB"));
        rows.add(raw("T-15", "C-03", "8.00", "USD",
                "UNKNOWN", utc, "WEB"));
        rows.add(raw("T-16", "C-03", "8.00", "VND",
                "PAID", utc, "MOBILE"));
        rows.add(raw("T-17", "C-03", "1.234", "VND",
                "PAID", utc, "WEB"));

        Report report = process(rows);

        check(rows.size() == 18, "input count");
        check(report.accepted().size() == 5, "accepted count");
        check(report.filtered().size() == 1, "filtered count");
        check(report.rejected().size() == 12, "rejected count");
        check(rows.size() == report.accepted().size()
                + report.filtered().size()
                + report.rejected().size(), "count reconciliation");

        check(hasIssue(report, 6, "amount", "REQUIRED_MISSING",
                "ABSENT"), "absent amount");
        check(hasIssue(report, 7, "amount", "REQUIRED_MISSING",
                "NULL_VALUE"), "null amount");
        check(hasIssue(report, 8, "amount", "REQUIRED_MISSING",
                "BLANK"), "blank amount");
        check(hasIssue(report, 9, "amount", "REQUIRED_MISSING",
                "PLACEHOLDER"), "placeholder amount");
        check(hasIssue(report, 10, "customerId", "REQUIRED_MISSING",
                "BLANK"), "blank customer");
        check(hasIssue(report, 11, "amount", "AMOUNT_OUT_OF_RANGE",
                "DOMAIN"), "zero amount");
        check(hasIssue(report, 12, "occurredAt", "INVALID_TIMESTAMP",
                "FORMAT"), "bad time");
        check(hasIssue(report, 13, "record", "NULL_ROW",
                "NULL_VALUE"), "null row");
        check(hasIssue(report, 14, "currency", "REQUIRED_MISSING",
                "NULL_VALUE"), "null currency");
        check(hasIssue(report, 15, "status", "INVALID_STATUS",
                "ALLOWED_VALUES"), "bad status");
        check(hasIssue(report, 16, "channel", "INVALID_CHANNEL",
                "ALLOWED_VALUES"), "bad channel");
        check(hasIssue(report, 17, "amount", "INVALID_AMOUNT_FORMAT",
                "GRAMMAR"), "bad amount precision");

        long defaulted = java.util.stream.Stream.concat(
                report.accepted().stream(), report.filtered().stream()
        ).filter(t -> t.channelOrigin() == ChannelOrigin.DEFAULT_MISSING)
                .count();
        check(defaulted == 3, "defaulted channel count");

        check(report.totals().size() == 3, "group count");
        check(report.totals()
                .get(new GroupKey("USD", "STORE"))
                .compareTo(new BigDecimal("20.00")) == 0, "USD total");
        check(report.totals()
                .get(new GroupKey("VND", "UNKNOWN"))
                .compareTo(new BigDecimal("30.50")) == 0,
                "VND unknown channel total");
        check(report.totals()
                .get(new GroupKey("VND", "WEB"))
                .compareTo(new BigDecimal("100.00")) == 0,
                "VND web total");

        // Đối soát tổng trong cùng một currency; không cộng VND với USD.
        for (String currency : CURRENCIES) {
            BigDecimal fromRows = report.accepted().stream()
                    .filter(t -> t.currency().equals(currency))
                    .map(Txn::amount)
                    .reduce(BigDecimal.ZERO, BigDecimal::add);
            BigDecimal fromGroups = report.totals().entrySet().stream()
                    .filter(e -> e.getKey().currency().equals(currency))
                    .map(Map.Entry::getValue)
                    .reduce(BigDecimal.ZERO, BigDecimal::add);
            check(fromRows.compareTo(fromGroups) == 0,
                    "currency reconciliation: " + currency);
        }

        String summary = report.totals().entrySet().stream()
                .map(e -> e.getKey().currency()
                        + "/" + e.getKey().channel()
                        + "=" + e.getValue().toPlainString())
                .collect(Collectors.joining(", "));

        System.out.println("input=" + rows.size()
                + " accepted=" + report.accepted().size()
                + " filtered=" + report.filtered().size()
                + " rejected=" + report.rejected().size());
        System.out.println("defaultedChannel=" + defaulted);
        System.out.println("totals={" + summary + "}");
        System.out.println("CHECKS=PASS");
    }
}
```

Kết quả dự kiến:

```text
input=18 accepted=5 filtered=1 rejected=12
defaultedChannel=3
totals={USD/STORE=20.00, VND/UNKNOWN=30.50, VND/WEB=100.00}
CHECKS=PASS
```

Ví dụ này **không đọc trực tiếp file, không gọi mạng và không ghi sink thật**. Dữ liệu ở fixture tượng trưng cho kết quả sau khi parser đã lấy được tên trường và giá trị chuỗi. Khi nối với nguồn thực, phải kiểm tra encoding, schema và metadata nguồn trước khi dựng `RawTxn`.

### 6.1. Tại sao `readField` kiểm tra `containsKey` trước?

`Map.get` trả `null` cả khi key vắng mặt lẫn khi key có value `null`. Với hợp đồng cần thống kê riêng `ABSENT` và `NULL_VALUE`, kiểm tra `containsKey` trước giúp giữ được nguyên nhân.

Việc dùng `LinkedHashMap` cho fixture có thêm lợi ích giữ thứ tự chèn phục vụ theo dõi khi học. Trong hệ thống lớn, không nên dựa vào thứ tự của một `HashMap` để định nghĩa kết quả. Các bản ghi đầu vào cần được snapshot bất biến hoặc bảo đảm không bị thay đổi đồng thời trong suốt quá trình xử lý.

### 6.2. Tại sao kiểm tra rồi mới phân nhánh trạng thái?

Một bản ghi `CANCELLED` vẫn có thể chứa số tiền không hợp lệ hoặc thiếu `customerId`. Trong hợp đồng đã chọn, nó phải được báo là `REJECTED`, thay vì cứ thấy status `CANCELLED` thì bỏ qua mọi lỗi. Nhờ vậy, `FILTERED` chỉ chứa dữ liệu **đã đúng hợp đồng** nhưng bị loại theo predicate nghiệp vụ.

Nếu nghiệp vụ chọn chính sách khác, ví dụ không cần `amount` trên bản ghi `CANCELLED`, phải định nghĩa **schema phụ thuộc vào status** và test riêng. Không lặng lẽ miễn kiểm tra mà không cập nhật hợp đồng.

### 6.3. Tại sao `channelOrigin` có ý nghĩa?

Hai giao dịch có `channel = "UNKNOWN"` do dữ liệu thiếu có thể được xử lý giống nhau khi thống kê, nhưng phải giữ được bằng chứng đây là **giá trị gán mặc định**.

Các quy tắc tùy chọn khác cũng cần dấu vết tương tự: `createdAt` dự phòng từ ingest time, country suy ra từ mã nguồn, hoặc reference value lấy từ cache. Nếu không giữ provenance, số liệu sau cùng có thể khiến người dùng hiểu rằng `"UNKNOWN"` là giá trị nguyên gốc đã được nguồn gửi.

### 6.4. Giới hạn của cách cài đặt minh họa

- Chưa có **dedup theo transactionId** hay chống xử lý lại từ nguồn.
- Chưa join với danh mục khách hàng; chỉ kiểm tra định dạng ID, không xác nhận ID tồn tại trong hệ thống tham chiếu.
- Chưa phân tích một giao dịch có nhiều phiên bản, điều chỉnh/hoàn tiền, số tiền âm hợp lệ hoặc conversion giữa currency.
- Chưa có watermark, cửa sổ, checkpoint và sink commit.
- Chưa có ràng buộc tổng số chữ số, kích thước byte hay quota bộ nhớ cho payload cực lớn; production cần giới hạn để tránh phân bổ tài nguyên ngoài ý muốn.
- `RawTxn` chứa `Map` có thể sửa, phù hợp để dựng fixture. Ở ranh giới thực tế nên lấy bản sao kiểm soát và ngăn sửa đồng thời.
- `Rejected` giữ index trong danh sách; trong batch/file/stream thực cần ghi thêm file+line hoặc topic+partition+offset, run ID và version.

Những giới hạn này **không bị che giấu bằng tên hàm**. Hợp đồng của bài chỉ bảo đảm phân loại/chuẩn hóa/tổng hợp dữ liệu đã được đưa vào bộ nhớ theo các quy tắc ở mục 3.

## 7. Đọc kết quả từng dòng và lý do bị từ chối

Dựa vào fixture của ví dụ:

| Index | Đặc điểm | Kết quả | Giải thích |
| --- | --- | --- | --- |
| 0 | `" t-01 "`, `"c-01"`, `"vnd"`, `"paid"`, `" web "` | ACCEPTED | ID/status/channel được chuẩn hóa; `VND/WEB += 100.00`. |
| 1 | Không có key `channel`, thời gian `+07:00` | ACCEPTED | Gán `UNKNOWN`, ghi `DEFAULT_MISSING`; `VND/UNKNOWN += 25.50`. |
| 2 | `USD`, `STORE`, `20.00` | ACCEPTED | Tổng riêng `USD/STORE += 20.00`. |
| 3 | `CANCELLED` hợp lệ | FILTERED | Không đóng góp doanh thu. |
| 4 | Có `channel = null` | ACCEPTED | Gán `UNKNOWN`; `VND/UNKNOWN += 1.50`. |
| 5 | Có `channel = "  "` | ACCEPTED | Gán `UNKNOWN`; `VND/UNKNOWN += 3.50`. |
| 6 | Thiếu key `amount` | REJECTED | `REQUIRED_MISSING` + `ABSENT`. |
| 7 | `amount = null` | REJECTED | `REQUIRED_MISSING` + `NULL_VALUE`. |
| 8 | `amount = "   "` | REJECTED | `REQUIRED_MISSING` + `BLANK`. |
| 9 | `amount = "N/A"` | REJECTED | `REQUIRED_MISSING` + `PLACEHOLDER`. |
| 10 | `customerId = "  "` | REJECTED | `REQUIRED_MISSING` + `BLANK`. |
| 11 | `amount = "0.00"` | REJECTED | `AMOUNT_OUT_OF_RANGE`. |
| 12 | `occurredAt = "bad-time"` | REJECTED | `INVALID_TIMESTAMP`. |
| 13 | Phần tử `null` | REJECTED | `NULL_ROW`. |
| 14 | `currency = null` | REJECTED | `REQUIRED_MISSING` + `NULL_VALUE`. |
| 15 | `status = "UNKNOWN"` | REJECTED | `INVALID_STATUS`. |
| 16 | `channel = "MOBILE"` | REJECTED | `INVALID_CHANNEL`. |
| 17 | `amount = "1.234"` | REJECTED | `INVALID_AMOUNT_FORMAT`. |

Sáu giao dịch hợp lệ gồm 5 `PAID` và 1 `CANCELLED`. Tổng tiền `VND` từ các giao dịch được chấp nhận là `100.00 + 25.50 + 1.50 + 3.50 = 130.50`; phần `USD` là `20.00`. Bản ghi `CANCELLED` không cộng vào doanh thu.

**Đừng lập một tổng `150.50` rồi gọi đó là doanh thu chung**: hai đơn vị tiền tệ khác nhau. Nếu nghiệp vụ cần tổng quy đổi, phải bổ sung tỷ giá có nguồn, thời điểm hiệu lực, độ chính xác, quy tắc làm tròn và kiểm thử khả năng tái lập.

## 8. Kiểm thử các tình huống dữ liệu thiếu và giá trị biên

### 8.1. Ma trận kiểm thử bắt buộc

| Test | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| T01 | `process(List.of())` | Ba nhánh và bản đồ tổng đều rỗng. |
| T02 | `process(null)` | `IllegalArgumentException` ở ranh giới API. |
| T03 | `ArrayList` chứa một phần tử `null` | Một rejected với `NULL_ROW`. |
| T04 | `RawTxn(null)` | Một rejected với `MISSING_FIELDS_OBJECT`. |
| T05 | Không có key `amount` | `REQUIRED_MISSING/ABSENT`. |
| T06 | Có `amount = null` | `REQUIRED_MISSING/NULL_VALUE`. |
| T07 | `amount = "   "` | `REQUIRED_MISSING/BLANK`. |
| T08 | `amount = "N/A"` | `REQUIRED_MISSING/PLACEHOLDER`. |
| T09 | `amount = "abc"` | `INVALID_AMOUNT_FORMAT`. |
| T10 | `amount = "0.00"` | `AMOUNT_OUT_OF_RANGE`. |
| T11 | `amount = "0.01"` | Chấp nhận nếu các trường khác hợp lệ. |
| T12 | `amount = "1000000.00"` | Chấp nhận ngay tại cận trên. |
| T13 | `amount = "1000000.01"` | `AMOUNT_OUT_OF_RANGE`. |
| T14 | `amount = "1.234"` | `INVALID_AMOUNT_FORMAT`. |
| T15 | `amount = "001.00"` hoặc `"1e3"` | `INVALID_AMOUNT_FORMAT` theo grammar đã chọn. |
| T16 | `transactionId = " t-01 "` | Chuẩn hóa thành `"T-01"`. |
| T17 | `customerId = null` | `REQUIRED_MISSING/NULL_VALUE`. |
| T18 | `customerId = "c_01"` | `INVALID_CUSTOMER_ID`. |
| T19 | `currency = " usd "` | Chuẩn hóa thành `"USD"`. |
| T20 | `currency` không có key | `REQUIRED_MISSING/ABSENT`. |
| T21 | `currency = "EUR"` | `INVALID_CURRENCY`. |
| T22 | `status = " cancelled "` | Dữ liệu hợp lệ, đi nhánh FILTERED. |
| T23 | `status = "UNKNOWN"` | `INVALID_STATUS`. |
| T24 | Không có key `channel` | Gán `UNKNOWN` + `DEFAULT_MISSING`. |
| T25 | `channel = null` | Gán `UNKNOWN` + `DEFAULT_MISSING`. |
| T26 | `channel = "?"` | Gán `UNKNOWN` + `DEFAULT_MISSING`. |
| T27 | `channel = " mobile "` | `INVALID_CHANNEL`. |
| T28 | Timestamp có offset `+07:00` và `Z` cùng instant | Hai kết quả `Instant` bằng nhau. |
| T29 | Timestamp thiếu offset | `INVALID_TIMESTAMP`. |
| T30 | Một bản ghi có hai lỗi bắt buộc | Danh sách `Issue` chứa cả hai, không chỉ lỗi đầu tiên. |

Các test T01–T30 là ma trận mở rộng. Chương trình `main` phía trên đã kiểm tra các trường hợp cốt lõi, **chưa phải một bộ test thực thi đủ cả T01–T30**. Khi chuyển sang JUnit, nên dùng `@ParameterizedTest`/`@MethodSource` để quản lý các trường hợp nhỏ và tách integration test cho parser, database và sink.

### 8.2. Không tạo fixture lỗi trước khi gọi hàm

`List.of(null)` ném `NullPointerException` ngay khi tạo danh sách; lỗi này không kiểm tra được hàm xử lý phần tử `null`. Dùng:

```java
List<NormalizeTransactionPractice.RawTxn> withNull =
        new java.util.ArrayList<>();
withNull.add(null);
NormalizeTransactionPractice.Report result =
        NormalizeTransactionPractice.process(withNull);
```

Tương tự, `Map.of("amount", null)` ném lỗi do `Map.of` không cho null value. Dùng `LinkedHashMap` hoặc một Map cho phép null để mô phỏng dữ liệu nguồn.

### 8.3. Kiểm thử các loại thời gian

Ngoài kiểm tra parse, cần ca kiểm thử với:

- `2026-01-01T08:00:00Z` và `2026-01-01T15:00:00+07:00` phải tạo `Instant` như nhau.
- Timestamp không có offset phải bị từ chối theo hợp đồng này.
- Với cửa sổ `[08:00Z,09:00Z)`, bản ghi đúng `08:00Z` thuộc cửa sổ và đúng `09:00Z` thuộc cửa sổ tiếp theo.
- Nếu xử lý theo giờ địa phương, test những thời điểm DST chuyển giờ tại vùng thực sự có DST và không mặc định múi giờ máy.

## 9. Đối soát kết quả và tính chất bất biến

### 9.1. Phân hoạch một bản ghi một nhánh

Bất biến số đếm `input = accepted + filtered + rejected` có ý nghĩa khi một input row được xử lý đúng một lần và chỉ được gán một kết quả. Nếu một stage sau đó nhân bản bản ghi do join 1–n hoặc fan-out, không áp dụng trực tiếp công thức lên số dòng đầu ra của stage đó.

Các phép thử biến hình (*metamorphic tests*) hữu ích:

- **Thêm một bản ghi invalid:** `rejected` tăng một, tổng các nhóm không đổi.
- **Thêm một `CANCELLED` hợp lệ:** `filtered` tăng một, tổng các nhóm không đổi.
- **Thêm một `PAID` hợp lệ:** số accepted tăng một; nhóm tương ứng tăng đúng amount của bản ghi mới.
- **Đổi thứ tự đầu vào:** tổng theo `(currency,channel)` giữ nguyên trong bài này vì phép cộng `BigDecimal` kết hợp, không phụ thuộc thứ tự.
- **Chuẩn hóa cách viết hoa/khoảng trắng theo quy tắc:** các bản ghi tương đương cho cùng đầu ra chuẩn hóa.
- **Thay một trường tùy chọn từ absent sang null:** giá trị channel chuẩn hóa vẫn `UNKNOWN`; loại thiếu ban đầu thay đổi và phải giữ được nếu hệ thống cần thống kê từng nguyên nhân.

**Lưu ý:** ở chương trình mẫu, `Txn` chỉ lưu `ChannelOrigin.DEFAULT_MISSING` nên không phân biệt được *loại thiếu cụ thể* của channel sau chuẩn hóa. Nếu cần dashboard tách `ABSENT`, `NULL_VALUE`, `BLANK`, `PLACEHOLDER`, hãy bổ sung `channelMissingKind` hoặc phát metric tại ranh giới `readField` trước khi gán mặc định. Không khẳng định có thể truy ngược loại thiếu nếu đã vứt thông tin đó.

### 9.2. Kiểm tra tổng với cùng đơn vị

Trước khi công bố báo cáo, đối soát từng đơn vị tiền tệ:

```text
Currency VND:
  accepted rows = 4
  WEB            = 100.00
  UNKNOWN        = 30.50
  total VND      = 130.50

Currency USD:
  accepted rows = 1
  STORE          = 20.00
  total USD      = 20.00
```

Để so sánh `BigDecimal` theo giá trị, dùng `compareTo(...) == 0`. `equals` còn xét `scale`, vì vậy `"1.0"` và `"1.00"` có thể so sánh khác khi dùng `equals` dù cùng giá trị số.

### 9.3. Đối soát dữ liệu bị từ chối

Không chỉ so `rejected.size()`. Nên kiểm tra:

1. Mỗi rejected record có ít nhất một `Issue`.
2. Mã lỗi thuộc danh mục công bố và chỉ rõ trường chịu trách nhiệm.
3. Có vị trí nguồn, version hợp đồng, thời điểm phát hiện và đường xử lý/quarantine khi đưa vào hệ thống thật.
4. Không có bản ghi rejected xuất hiện trong danh sách accepted hoặc trong tổng.
5. Khi retry, không nhân số lượng logical rejected case nếu chỉ là cùng một payload được phát lại.

## 10. Quy tắc thiếu dữ liệu và công bằng của báo cáo

Một quy tắc gán mặc định ảnh hưởng cả ý nghĩa thống kê.

Giả sử nhóm `UNKNOWN` tăng từ 1% lên 40% tổng số giao dịch sau khi thay đổi parser. Doanh thu tổng vẫn có thể đúng, nhưng báo cáo theo kênh đã mất khả năng giải thích. Vì vậy cần xem cả:

- `missingChannelRate`: tỷ lệ bản ghi hợp lệ bị gán kênh mặc định.
- Tỷ lệ missing theo từng nguồn, schema version, ngày, vùng, hệ thống tạo giao dịch.
- Số bản ghi bị từ chối do `amount` thiếu và tỷ lệ trên tổng bản ghi.
- Cấu trúc nguyên nhân: `ABSENT`, `NULL_VALUE`, `BLANK`, `PLACEHOLDER`.
- Mối tương quan giữa missingness và trạng thái giao dịch/nguồn nhập.

Không mặc định rằng bản ghi thiếu xảy ra ngẫu nhiên. Ví dụ một đối tác chỉ bỏ `channel` trên giao dịch giá trị cao có thể làm báo cáo phân bổ doanh thu theo kênh thiên lệch. Khi báo cáo ra quyết định, người đọc cần biết tỷ lệ `UNKNOWN` và độ phủ dữ liệu.

### 10.1. Trường thiếu bắt buộc không được thay bằng thống kê trung bình

Gán `amount` bằng trung bình các giao dịch hợp lệ là **imputation thống kê**, không còn là chuẩn hóa cú pháp đơn thuần. Cách làm này có thể hữu ích trong một số bài toán phân tích nhưng phải có phương pháp, cờ imputed, độ bất định và kiểm soát thiên lệch; nó không phù hợp nếu pipeline đang tạo số liệu doanh thu giao dịch chính thức.

Tương tự, thay `customerId` thiếu bằng `"C-00"` có thể khiến một khách hàng giả nhận doanh thu của nhiều người. Không tạo khóa nghiệp vụ giả khi contract không cho phép.

### 10.2. Null, zero và unknown là ba giá trị khác nhau

- **`null`/missing:** chưa có giá trị sử dụng được.
- **`0`:** giá trị số bằng không, nếu nghiệp vụ cho phép.
- **`UNKNOWN`:** nhóm biểu diễn thiếu thông tin đã được gán bởi quy tắc có chủ đích.

Các biểu diễn này khác nhau cả về phép cộng, điều kiện lọc, mẫu số thống kê và ngữ nghĩa khi xuất bản.

## 11. Lọc, khử trùng và chuẩn hóa phải có thứ tự rõ

Pipeline đã chọn **chuẩn hóa/validate trước, lọc theo status sau**. Quyết định này bảo đảm bản ghi bị lọc là bản ghi hợp lệ. Khi thêm khử trùng, cần chọn vị trí phù hợp với hợp đồng dữ liệu.

Ví dụ:

```text
Raw input
  -> validate/normalize (lỗi -> reject)
  -> detect duplicate/conflict (cần state)
  -> filter status (valid CANCELLED -> filtered)
  -> aggregate paid
```

Không nên khử trùng chỉ bằng `stream().distinct()` nếu `equals()` của `Txn` bao gồm amount/time/channel và nghiệp vụ định nghĩa trùng theo `transactionId`. Cùng ID có nội dung khác nhau có thể là **bản cập nhật**, **xung đột** hoặc **hai lần gửi nhầm**; phải có chính sách.

### 11.1. Ma trận khử trùng cần làm rõ

| Trường hợp | Quyết định phải quy định |
| --- | --- |
| Cùng `transactionId` và toàn bộ payload chuẩn hóa giống nhau | Có thể là replay chính xác, chỉ xử lý một lần theo state/offset. |
| Cùng ID và phiên bản mới hơn | Có thể là cập nhật hợp lệ; cần thứ tự phiên bản, correction hoặc retraction. |
| Cùng ID + cùng version nhưng payload khác | Xung đột: cần giữ bằng chứng và ngăn chọn “last wins” tùy thứ tự nếu không có quy tắc. |
| Hai giao dịch khác ID nhưng cùng số tiền/khách hàng | Không tự xem là trùng; nhiều giao dịch có thể giống nhau hợp lệ. |
| Trùng ID qua hai batch hoặc partition | Cần phạm vi state xuyên batch/partition và thời hạn giữ đủ theo cam kết. |

Ví dụ Java ở mục 6 **chưa cài dedup**. Nếu đưa đầu vào chứa hai giao dịch hợp lệ cùng `transactionId`, cả hai sẽ được cộng. Điều này hợp với phạm vi minh họa nhưng không phù hợp để tuyên bố doanh thu không trùng khi nguồn giao dịch có thể phát lại.

## 12. Join dữ liệu tham chiếu sau khi chuẩn hóa

Khi danh sách giao dịch cần join với bảng khách hàng hoặc bảng sản phẩm, chuẩn hóa khóa trước khi join giúp tránh `" c-01 "` và `"C-01"` bị coi là hai khóa khác nhau.

### 12.1. Hợp đồng join

Trước khi nối, cần xác nhận:

- Kiểu khóa và quy tắc chuẩn hóa của **cả hai bên** tương thích.
- Mỗi customer ID trong bảng tham chiếu có bao nhiêu bản ghi (cardinality 1–1, 1–n...).
- Trường hợp không khớp phải loại, cách ly, gán `"UNKNOWN"` hay giữ null theo chính sách.
- Nếu bảng tham chiếu có hiệu lực theo thời gian, phải join đúng phiên bản tại `occurredAt`.
- Không có bản ghi thiếu `customerId` bị âm thầm join vào một nhóm khách hàng mặc định.

Một phép inner join 1–n có thể nhân đôi amount, tạo tổng sai dù các bản ghi sau join trông hợp lệ. Nếu kỳ vọng mỗi giao dịch khớp đúng một khách hàng, hãy kiểm tra unique key của danh mục và đối soát tổng/số dòng sau join.

### 12.2. Hash join trong bộ nhớ

Với tham chiếu nhỏ, xây index bằng `Map<CustomerId,Customer>` rồi tra cứu từ các giao dịch đã chuẩn hóa thường hiệu quả hơn lặp qua toàn bộ catalog cho từng giao dịch. Tuy nhiên, `Collectors.toMap` sẽ ném lỗi nếu key trùng mà không định nghĩa merge; tránh merge bừa bằng `(a,b) -> a` khi trùng là vi phạm dữ liệu.

Khi catalog lớn hơn RAM, phải dùng database index, partitioned join hoặc hệ thống xử lý phân tán; cần tính thêm timeout, backpressure, dữ liệu tham chiếu thiếu và chính sách retry.

## 13. Áp dụng cho batch processing

Với batch, nguồn thường là tệp hoặc lô trong database. Một quy trình thực tế:

1. Xác nhận file format, encoding, kích thước, version schema và checksum nếu có.
2. Đọc từng record và giữ `sourceFile`, `lineNumber` hoặc offset trong metadata.
3. Phân biệt trường bị thiếu do lỗi parser với trường được nguồn thực sự cung cấp là null.
4. Chuẩn hóa theo contract version, tách `accepted`, `filtered`, `rejected`; ghi lý do.
5. Khử trùng theo phạm vi batch hoặc nhiều batch nếu nguồn có thể giao dịch trùng.
6. Join tham chiếu và tổng hợp theo khóa đã định nghĩa.
7. Đối soát số dòng, tổng từng currency, số bản ghi cách ly và tài nguyên.
8. Ghi staging, kiểm tra rồi công bố theo giao thức commit của hệ thống.
9. Đánh dấu batch ID/phiên bản đã được xử lý để chạy lại không nhân dữ liệu.

### 13.1. Batch rỗng có thể hợp lệ

Nếu file chỉ chứa header, tổng số transaction là 0, `accepted=filtered=rejected=0`, không có nhóm tổng. Đây có thể là một lô hợp lệ. Nhưng **nguồn không gửi file** và **file rỗng hợp lệ** là hai tình trạng khác nhau; cần định nghĩa theo SLA và cơ chế kiểm soát file đến.

Khi một lô có 100% dữ liệu thiếu bắt buộc, không nên công bố báo cáo 0 như thể không có giao dịch; giữ số dòng rejected và có ngưỡng dừng/quarantine phù hợp.

### 13.2. Xử lý theo chunk

Nếu một tệp có hàng chục triệu bản ghi, không thể luôn dùng `Files.readAllLines` hoặc giữ toàn bộ `List<RawTxn>`. Có thể xử lý theo chunk rồi cộng dồn `Map<GroupKey, BigDecimal>`. Vì phép cộng `BigDecimal` kết hợp theo giá trị, việc gộp partial totals trong cùng currency/channel có thể cho đúng tổng, **nếu** không làm tròn sai ở từng chunk và không mất/nhân bản bản ghi.

Nhưng state dedup hoặc quy tắc cập nhật theo transactionId có thể cần giữ xuyên chunk. Không xem chia chunk là phép biến đổi vô hại nếu các quy tắc nghiệp vụ phụ thuộc thứ tự hay có key lặp giữa các chunk.

## 14. Áp dụng cho streaming và cửa sổ thời gian

Đối với event stream, chuỗi bản ghi đến theo thời gian và có thể trễ hoặc đảo thứ tự.

- **Event time** lấy từ `occurredAt`; thiếu/sai timestamp phải đi vào nhánh lỗi theo hợp đồng, không tự thay bằng `Instant.now()`.
- **Processing time** là lúc worker xử lý; khác event time khi có độ trễ mạng, retry hoặc backlog.
- **Watermark** dùng để ước lượng mức tiến triển event time, điều khiển việc đóng cửa sổ theo framework.
- **Window** có thể dùng dạng nửa mở `[start,end)`: sự kiện đúng `end` thuộc cửa sổ kế.
- **Late event** cần chính sách: cập nhật kết quả đã công bố, đưa vào nhánh trễ, hoặc giữ chờ trong khoảng cho phép.
- **State** giữ dedup key, tổng cửa sổ, tham chiếu join; cần TTL và checkpoint tương ứng.

Một sự kiện `PAID` hợp lệ nhưng đến sau thời điểm đóng cửa sổ có thể được xử lý theo nhánh **late-data** riêng; nó không nhất thiết là bản ghi sai schema. Do đó số liệu của pipeline streaming có thể có thêm `late` hoặc `retracted` bên cạnh ba nhánh ví dụ.

### 14.1. Quy tắc thiếu thời gian không nên tự sửa

Nếu `occurredAt` mất nhưng broker có `ingestedAt`, có thể có nghiệp vụ cho dùng ingest time thay thế **với cờ provenance**. Tuy nhiên, hành động này làm thay đổi ngữ nghĩa cửa sổ, và một bản ghi thuộc ngày trước có thể bị tính vào ngày hôm sau.

Bài thực hành chọn **reject timestamp thiếu** để không ngầm thay đổi doanh thu theo thời gian. Nếu mở rộng chính sách, phải thêm test cửa sổ, độ trễ, thống kê dữ liệu gán mặc định và khả năng khôi phục.

### 14.2. Backpressure và tài nguyên

Bản ghi bị reject hoặc quarantine cũng tiêu thụ CPU, RAM, network và dung lượng lưu trữ. Trong một đợt nguồn gửi 80% bản ghi lỗi, nhánh quarantine có thể là bottleneck dù nhánh accepted vẫn nhỏ.

Để kiểm soát:

- Giới hạn số bản ghi đang xử lý, kích thước batch, số request đồng thời và dung lượng nhánh lỗi.
- Theo dõi queue depth, retry rate, số unique rejected và thời gian chờ.
- Phân biệt lỗi dữ liệu vĩnh viễn với timeout tạm thời; không retry vô hạn lỗi schema hoặc amount sai.
- Áp dụng checkpoint/ACK theo giao thức của nền tảng để tránh mất bản ghi khi nhánh lỗi nghẽn.

## 15. Khi chuyển sang xử lý phân tán

Trong hệ phân tán, mỗi partition xử lý một phần nguồn. Lựa chọn chuẩn hóa phải nhất quán ở mọi worker:

1. **Contract version:** mọi worker chạy cùng định nghĩa `PLACEHOLDER`, miền amount, allowed channels và luật timezone trong một run có kiểm soát.
2. **Khóa partition:** nếu dedup theo `transactionId`, sự kiện cùng khóa phải gặp cùng state owner hoặc phải có cơ chế state phân tán nhất quán.
3. **Partial aggregation:** cộng theo `(currency,channel)` rồi gộp đúng, không trộn currency.
4. **Commit/offset:** checkpoint phải gắn với state, nguồn và sink; mất ACK có thể gây replay.
5. **Hot keys:** nếu phần lớn giao dịch thiếu channel đều vào `UNKNOWN`, partition theo channel có thể tạo một key rất nóng.
6. **Versioned reference:** join dữ liệu tham chiếu đúng thời điểm, tránh mỗi worker đọc một version khác nhau.
7. **Repartition/shuffle:** đo số byte và độ trễ mạng; giới hạn memory/state và xử lý lỗi.
8. **Fencing:** worker cũ đã mất lease không được tiếp tục ghi kết quả/offset như chủ sở hữu hiện tại.

`parallelStream()` trên một JVM không thay thế các vấn đề này. Nó cũng có thể thay đổi thứ tự thực hiện, và accumulator có trạng thái dùng chung nếu viết sai sẽ làm báo cáo sai. Trước khi song song hóa, cần kiểm thử phép gộp có tính kết hợp và tính đúng của bản đồ đầu ra trên nhiều thứ tự đầu vào.

## 16. Xử lý lỗi, quarantine và dữ liệu không tin cậy

### 16.1. Quyết định theo loại lỗi

| Loại | Ví dụ | Hành động tham khảo |
| --- | --- | --- |
| Lỗi cố định của bản ghi | `amount = "N/A"`, `currency = null` | Từ chối/cách ly kèm mã lỗi; không retry mù quáng. |
| Lỗi tạm thời | Hết timeout tra dữ liệu tham chiếu | Retry có giới hạn, backoff và idempotency. |
| Lỗi hợp đồng hàng loạt | Nguồn nâng phiên bản schema đột ngột | Cảnh báo, tạm dừng hoặc cách ly lô theo chính sách. |
| Lỗi có thể bù bằng quy tắc | `channel` vắng mặt, hợp đồng cho mặc định | Gán `UNKNOWN` và ghi `DEFAULT_MISSING`. |
| Lỗi xung đột khóa | Cùng ID + version nhưng payload khác | Chặn hoặc cách ly xung đột, không tự chọn giá trị tùy tiện. |
| Lỗi hạ tầng | Storage đầy hoặc broker không nhận | Điều tiết nguồn, bảo đảm lưu trạng thái/ACK phù hợp. |

Khu vực cách ly có thể chứa payload thô, bao gồm thông tin cá nhân và chuỗi không tin cậy. Cần phân quyền, mã hóa khi lưu/truyền, retention và audit; không log nguyên `Map.toString()` của bản ghi lỗi. Metadata chứa index, mã lỗi và contract version thường đủ cho dashboard.

### 16.2. Tái xử lý sau khi sửa dữ liệu

Khi nguồn cung cấp lại `amount` đúng cho một bản ghi từng bị reject:

1. Gắn kết bản sửa với ID/offset hoặc case lỗi cũ theo quy tắc nguồn.
2. Kiểm tra bằng contract version được xác định trước.
3. Áp dụng chính sách dedup/correction để không nhân doanh thu của bản ghi đã commit.
4. Đối soát trước/sau: số rejected giảm, accepted tăng, nhóm tương ứng thay đổi đúng.
5. Giữ audit cần thiết về phiên bản và lý do sửa.

Nếu lỗi schema xuất phát từ code parser, việc phát lại nhiều dữ liệu cùng version cần được kiểm thử với bộ nguồn đại diện trước khi chạy hàng loạt.

## 17. Quan sát chất lượng dữ liệu trong vận hành

### 17.1. Những chỉ số nên có

| Metric | Ý nghĩa | Ranh giới lưu ý |
| --- | --- | --- |
| `input_records_total` | Số bản ghi đọc được theo nguồn/run. | Retry có thể làm đếm attempt khác logical records. |
| `accepted_records_total` | Bản ghi hợp lệ đi vào tổng hợp. | Không bao gồm filtered. |
| `filtered_records_total` | Bản ghi hợp lệ nhưng bị loại do status. | Không coi filtered là lỗi schema. |
| `rejected_records_total` | Bản ghi không qua validation. | Gắn stage, version, reason. |
| `missing_fields_total{field,kind}` | Loại thiếu theo trường. | Đếm tại `readField`, tránh mất chi tiết sau khi gán mặc định. |
| `defaulted_fields_total{field}` | Số trường đã được điền theo policy. | Không coi defaulted là giá trị nguyên gốc. |
| `invalid_field_total{field,code}` | Sai format/miền/tập cho phép. | Không đưa raw value làm nhãn. |
| `quarantine_backlog` | Số case chưa xử lý. | Có quota, tuổi dữ liệu và retention. |
| `duplicate_events_total` | Trùng theo khóa/phạm vi đã chọn. | Phân biệt replay với correction. |
| `publish_committed_total` | Kết quả đã công bố sau commit. | Không đếm attempt như commit. |

Khi tạo tỷ lệ thiếu:

\[
missingRate(field)=
\frac{\text{số bản ghi có field thiếu}}{\text{số bản ghi được quan sát}}
\]

Nếu mẫu số bằng 0, tỷ lệ **không xác định**, không tự mặc định 0% rồi kết luận chất lượng tốt. Mẫu số cũng phải dùng cùng nguồn, khoảng thời gian và phạm vi đã thống nhất.

### 17.2. Theo dõi đặc điểm nguồn

Phân nhóm thống kê theo `sourceSystem`, `schemaVersion`, `stage` và `contractVersion` giúp biết nguồn nào thay đổi hành vi. Tránh dùng `customerId` hoặc `transactionId` làm nhãn metric vì cardinality cao và có thể lộ dữ liệu; ID nguồn nên ở trace/quarantine có kiểm soát.

Trong báo cáo nghiệp vụ, nên hiển thị riêng phần doanh thu `UNKNOWN` và số giao dịch bị từ chối. Nếu tỉ lệ rejected tăng, cần cân nhắc gắn trạng thái chất lượng cho báo cáo; không chỉ đưa ra một con số tổng mà không nói độ phủ dữ liệu.

## 18. Hiệu năng và lựa chọn Java Collections/Stream API

Chương trình mẫu giữ danh sách đầu vào trong RAM để người học dễ xác minh. Trên dữ liệu lớn, chi phí đáng chú ý gồm:

- **Parsing:** tạo `String`, `BigDecimal`, `OffsetDateTime`; cần đo CPU và cấp phát.
- **Map + record:** linh hoạt khi nguồn có trường vắng mặt, nhưng `Map<String,String>` có overhead; sau validation nên chuyển sang kiểu `Txn` có schema cố định.
- **Danh sách kết quả:** `accepted/filtered/rejected` đều được giữ; trong batch lớn cần tách luồng xử lý, ghi chunk hoặc chỉ giữ kết quả tổng hợp theo hợp đồng.
- **Grouping:** `TreeMap` giữ thứ tự khóa để output dễ dự đoán, nhưng có chi phí `O(log K)` cho cập nhật theo số nhóm `K`. `HashMap` có thể rẻ hơn nếu không cần thứ tự, sau đó sort lúc xuất bản.
- **High cardinality:** nhóm theo nhiều trường hoặc key động có thể làm state tăng mạnh.
- **Parallelism:** trước khi dùng `parallelStream`, cần kiểm tra accumulator, tính kết hợp, shared mutable state và tính đúng khi đổi thứ tự.
- **Network I/O:** nếu join với DB/API, dùng pool và concurrency có giới hạn; không tạo request song song vô hạn.

### 18.1. Quy tắc tối ưu phải giữ nguyên nghĩa dữ liệu

Ví dụ thay `BigDecimal` bằng `double` có thể tăng tốc một phép tính nhưng làm mất độ chính xác thập phân. Bỏ nhánh rejected có thể làm throughput trông cao hơn, song thực chất làm mất dữ liệu lỗi.

Chỉ tuyên bố cải thiện khi so sánh **cùng đầu vào, contract version, số accepted/filtered/rejected, tổng theo currency**, đồng thời đo throughput/latency/heap/GC trong điều kiện có thể lặp lại.

## 19. Lộ trình mở rộng bài tập

### Bài tập 1. Tách thêm trạng thái dữ liệu thiếu

Bổ sung `MissingKind` vào metadata của `channel` trong `Txn`. Khi báo cáo, thống kê riêng `ABSENT`, `NULL_VALUE`, `BLANK`, `PLACEHOLDER` trên các giao dịch hợp lệ. Chứng minh số lượng tất cả loại thiếu bằng `defaultedChannel` sau khi gộp.

### Bài tập 2. Trường tùy chọn không có giá trị mặc định

Thêm `note` vào `RawTxn` và `Txn` (có thể dùng `Optional<String>`). Giữ nguyên sự khác nhau giữa “không có ghi chú” và “ghi chú rỗng” nếu hợp đồng yêu cầu. Không đưa ghi chú vào khóa tổng hợp; kiểm tra dữ liệu nhạy cảm khi log.

### Bài tập 3. Schema phụ thuộc status

Thay hợp đồng: giao dịch `CANCELLED` không bắt buộc `amount` nhưng phải có lý do hủy. Thiết kế lại validation theo status, đồng thời giữ nguyên yêu cầu bắt buộc amount với `PAID`. Viết ca test có nhiều lỗi và đối soát các nhánh.

### Bài tập 4. Khử trùng theo ID/phiên bản

Thêm `version` và `eventId`. Phân biệt replay y hệt, bản cập nhật version mới và xung đột cùng version. Từ chối công bố khi có xung đột chưa xử lý; chạy lại với thứ tự input đảo để chứng minh lựa chọn bản ghi mới nhất không phụ thuộc may rủi.

### Bài tập 5. Join tham chiếu

Tạo catalog khách hàng bằng Map. Viết ca không tìm được ID, catalog có khóa trùng và khách hàng đổi vùng có hiệu lực theo thời gian. Đối soát số bản ghi trước/sau và tổng từng currency.

### Bài tập 6. Batch lớn và chunk

Thay một danh sách duy nhất bằng nhiều chunk. Cập nhật `totals` tăng dần, ghi kết quả lỗi qua side output và giải phóng chunk cũ. So sánh kết quả với chương trình gốc, đo memory và CPU; bổ sung state dedup xuyên chunk.

### Bài tập 7. Cửa sổ streaming

Nhóm theo `currency`, `channel`, `hourWindow`. Cho sự kiện ở đúng đầu/cuối cửa sổ, đến muộn và phát lại sau checkpoint. Ghi quy tắc watermark, allowed lateness, correction và idempotency của sink.

### Bài tập 8. Kiểm thử tính chất

Sinh ngẫu nhiên danh sách raw (dùng seed cố định) có cả missing/invalid. Kiểm chứng số đếm phân hoạch, không có rejected trong tổng, và hoán vị đầu vào không làm đổi tổng theo nhóm. Đặt một bảng tham chiếu nhỏ được tính thủ công để tránh tự kiểm thử bằng chính thuật toán của chương trình.

### Bài tập 9. Dashboard dữ liệu thiếu

Thiết kế dashboard theo nguồn và version: tỷ lệ `amount` thiếu, số bản ghi bị từ chối, số transaction có channel mặc định, doanh thu thuộc `UNKNOWN`, độ trễ và backlog quarantine. Giải thích ngưỡng cảnh báo, cách xử lý mẫu số 0 và giới hạn nhãn để tránh cardinality cao.

## 20. Checklist hoàn thành bài thực hành

- [ ] Đã định nghĩa rõ `ABSENT`, `NULL_VALUE`, `BLANK`, `PLACEHOLDER`, `PRESENT`.
- [ ] Biết trường nào bắt buộc, trường nào tùy chọn, và mặc định nào được nghiệp vụ cho phép.
- [ ] Giá trị `null` tại mức danh sách, phần tử và trường có hành vi cụ thể.
- [ ] Không dùng `Map.get()` để phân biệt absent với present-null nếu hợp đồng cần phân biệt.
- [ ] Không biến `amount` thiếu hoặc sai thành `0`.
- [ ] Dùng `BigDecimal` cho tiền; grammar, miền, scale và currency rõ ràng.
- [ ] Timestamp có offset được quy về `Instant`, không tự suy diễn timezone.
- [ ] Chuẩn hóa mã định danh và nhãn theo quy tắc nhất quán, có kiểm thử.
- [ ] `ACCEPTED`, `FILTERED`, `REJECTED` là ba nhánh riêng; mỗi input đi đúng một nhánh trong phạm vi ví dụ.
- [ ] Mỗi rejected record giữ index/metadata và ít nhất một mã lỗi.
- [ ] Defaulted field có provenance; số liệu missing được đo tại điểm chưa mất nguyên nhân.
- [ ] Tổng theo `(currency,channel)` được đối soát với bản ghi accepted.
- [ ] Không cộng trực tiếp các đơn vị tiền tệ khác nhau.
- [ ] Đã thử input rỗng, null, blank, placeholder, số âm, cận dưới/cận trên, thời gian sai và status sai.
- [ ] Biết giới hạn của ví dụ khi chưa có dedup, join, checkpoint hay sink thật.
- [ ] Khi mở rộng batch/chunk, state và số liệu vẫn khớp với phép xử lý trên toàn tập.
- [ ] Khi mở rộng streaming, event time, watermark, late event và retry có quy tắc.
- [ ] Khi mở rộng phân tán, key/state owner, generation, partition và phép gộp là nhất quán.
- [ ] Quarantine/log/audit không tiết lộ payload nhạy cảm.
- [ ] Khi thay chính sách missing, có contract version và test tương thích trước/sau.
- [ ] Cải thiện hiệu năng không làm mất dữ liệu lỗi, sai tổng hoặc mất truy vết.

## Kết luận

**Chuẩn hóa danh sách giao dịch với quy tắc dữ liệu thiếu rõ ràng** là một bài thực hành cốt lõi của **DATA_PROCESSING**. Giá trị của pipeline không nằm ở việc biến tất cả đầu vào thành đối tượng Java có thể xử lý, mà ở việc **chỉ rõ dữ liệu nào được tin cậy, dữ liệu nào được gán mặc định theo hợp đồng, dữ liệu nào bị loại theo nghiệp vụ và dữ liệu nào phải bị từ chối kèm nguyên nhân**. Khi kết hợp Java Collections, Stream API, `BigDecimal` và các kiểu kết quả có cấu trúc, người học có thể xây dựng báo cáo tổng hợp có thể kiểm tra lại. Các nguyên tắc đó tiếp tục áp dụng khi mở rộng sang batch, streaming, xử lý phân tán, quản lý state, cửa sổ thời gian, điều tiết tải, lỗi và công bố kết quả.
