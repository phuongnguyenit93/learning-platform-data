# Nối chuỗi bằng joining với định dạng rõ ràng

> **Chương:** Collector  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ba overload `Collectors.joining()`, `joining(delimiter)` và `joining(delimiter, prefix, suffix)`, bao gồm kết quả khi nguồn rỗng, có một phần tử hoặc nhiều phần tử.
2. Phân biệt **chuyển đối tượng sang chuỗi**, **nối các chuỗi** và **mã hóa/escape theo định dạng đầu ra**; không coi `joining(",")` là bộ ghi CSV/JSON/SQL hoàn chỉnh.
3. Chọn đúng delimiter, prefix, suffix, newline, charset, locale, timezone, định dạng tiền và thứ tự phần tử theo một **hợp đồng đầu ra** có thể kiểm thử.
4. Kết hợp `map`, `Collectors.mapping`, `groupingBy` và `Collectors.joining` để xuất danh sách ID hoặc tóm tắt theo nhóm mà không làm mất danh tính bản ghi.
5. Dùng `String.join` và `StringJoiner` khi nhu cầu đơn giản hoặc cần xây chuỗi theo thủ tục, và nêu khác biệt với terminal collector.
6. Viết ví dụ Java 17 xuất báo cáo thanh toán theo `customerId` và CSV đúng quy tắc quote cơ bản; kiểm chứng danh sách, thứ tự, `SUM/COUNT` với đáp án độc lập.
7. Phân tích giới hạn của việc ghép chuỗi khi dữ liệu lớn, chạy `parallelStream`, xử lý batch/streaming/phân tán, retry và công bố kết quả.
8. Thiết kế kiểm thử các trường hợp rỗng, `null`, ký tự delimiter, dấu nháy kép, CR/LF, Unicode, dữ liệu trùng, thứ tự không xác định và output bị cắt giữa chừng.

## 2. Bối cảnh: một pipeline có nhiều cách biểu diễn cùng dữ liệu

Giả sử hệ thống nhận các sự kiện thanh toán, chỉ tính `PAID` rồi nhóm theo khách hàng:

```text
Source events
  → parse/validate
  → filter(status == PAID)
  → sort theo khóa công bố
  → groupBy(customerId)
  → SUM(amountUsd), COUNT(eventId)
  → xuất báo cáo đọc được + file CSV cho downstream
```

Các dạng đầu ra có mục tiêu khác nhau:

- **Thông báo tóm tắt:** `PAID: e-01, e-02, e-03`.
- **Nhãn trong dashboard:** `[e-01 | e-02]`.
- **Bản ghi tổng hợp cho từng khách:** `c-01(sum=120.50,count=2,ids=[e-01, e-02])`.
- **CSV chuẩn hóa:** một hàng gồm `event_id,customer_id,amount_usd,event_time`, mỗi giá trị cần escape đúng quy tắc.
- **Manifest phiên bản báo cáo:** một chuỗi hoặc tài liệu có thể kiểm chứng checksum và truy nguyên source/rule version.

Tất cả có thể cần nối chuỗi, nhưng **không có một delimiter mặc định phù hợp cho mọi trường hợp**. Đặt dấu phẩy để hiển thị ID là chuyện khác với tạo CSV có dấu phẩy, dấu nháy kép, CR/LF trong trường dữ liệu.

### Tách ba lớp trách nhiệm

```mermaid
flowchart LR
    A["Dữ liệu có kiểu: Payment / Stats"] --> B["Chuẩn hóa & chọn thứ tự"]
    B --> C["Định dạng từng field theo schema"]
    C --> D["Escape/quote theo định dạng đích"]
    D --> E["Collectors.joining(...)"]
    E --> F["Chuỗi đầu ra"]
    F --> G["Kiểm chứng & công bố đúng version"]
```

`joining` là công cụ **ghép các phần tử `CharSequence` thành một `String`**, không thay thế bước chuẩn hóa, định danh, escaping, validation hay commit của pipeline.

## 3. Ba overload của Collectors.joining

Trong `java.util.stream.Collectors` có ba phiên bản thông dụng:

```java
// Chữ ký giản lược theo mục đích sư phạm:
Collector<CharSequence, ?, String> joining()

Collector<CharSequence, ?, String> joining(
    CharSequence delimiter)

Collector<CharSequence, ?, String> joining(
    CharSequence delimiter,
    CharSequence prefix,
    CharSequence suffix)
```

Chúng dùng như **terminal collection**:

```java
List<String> ids = List.of("e-01", "e-02", "e-03");

String compact = ids.stream()
    .collect(Collectors.joining());
// "e-01e-02e-03"

String delimited = ids.stream()
    .collect(Collectors.joining(", "));
// "e-01, e-02, e-03"

String wrapped = ids.stream()
    .collect(Collectors.joining(", ", "[", "]"));
// "[e-01, e-02, e-03]"
```

Cần import `java.util.List` và `java.util.stream.Collectors`. `CharSequence` gồm `String` và các kiểu tương ứng, nhưng trong code báo cáo nên cố định giá trị đầu vào thành chuỗi có định dạng nhất quán.

### Từng thành phần có nghĩa gì?

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| `delimiter` | Chèn **giữa** hai phần tử liên tiếp | `", "`, `" | "`, `"\r\n"` |
| `prefix` | Đặt đúng **một lần ở đầu toàn kết quả** | `"["`, `"PAID{"` |
| `suffix` | Đặt đúng **một lần ở cuối toàn kết quả** | `"]"`, `"}"` |
| Mỗi phần tử | Đã là `CharSequence` hoặc được `map` sang chuỗi | `"e-01"`, `"100.00"` |

Delimiter **không** được tự chèn vào trước phần tử đầu hoặc sau phần tử cuối. Prefix/suffix là bao ngoài **toàn bộ kết quả**, không phải bao mỗi phần tử.

### Một ví dụ tránh nhầm

```java
String result = Stream.of("a", "b")
    .collect(Collectors.joining("|", "BEGIN:", ":END"));
// "BEGIN:a|b:END", không phải "BEGIN:a:END|BEGIN:b:END".
```

Nếu cần bao từng phần tử trước khi nối:

```java
String result = Stream.of("a", "b")
    .map(x -> "[" + x + "]")
    .collect(Collectors.joining(", "));
// "[a], [b]"
```

## 4. Nguồn rỗng, một phần tử và kết quả có prefix/suffix

Một điểm bắt buộc biết để không sinh file/báo cáo sai hình dạng là **collector vẫn tạo prefix + suffix khi không có phần tử**, với overload ba tham số.

| Các phần tử | `joining()` | `joining(", ")` | `joining(", ", "[", "]")` |
|---|---|---|---|
| Rỗng | `""` | `""` | `"[]"` |
| Một `"a"` | `"a"` | `"a"` | `"[a]"` |
| `"a","b"` | `"ab"` | `"a, b"` | `"[a, b]"` |

Ví dụ Java 17:

```java
String emptyPlain = Stream.<String>empty()
    .collect(Collectors.joining());
String emptyWrapped = Stream.<String>empty()
    .collect(Collectors.joining(", ", "[", "]"));

System.out.println(emptyPlain.equals(""));   // true
System.out.println(emptyWrapped.equals("[]")); // true
```

**Quan trọng:** `"[]"` có thể là kết quả hợp lệ cho danh sách rỗng, nhưng không nên được hiểu như “đã xử lý đủ mọi bản ghi” nếu pipeline lỗi trước đó. Rỗng do **không có dữ liệu hợp lệ** khác với rỗng do **đọc nguồn thất bại**.

### Delimiter có xuống dòng

```java
String lines = Stream.of("header", "row-1", "row-2")
    .collect(Collectors.joining("\n", "", "\n"));
```

Chuỗi tạo ra có **newline cuối cùng** theo quyết định ở suffix. Nếu không muốn newline cuối, dùng `joining("\n")`. Nếu hợp đồng CSV yêu cầu CRLF, dùng `"\r\n"` rõ ràng; không mặc định `System.lineSeparator()` phù hợp với mọi consumer hoặc checksum.

### Không nhầm output rỗng với lỗi format

Với `joining("\n", "START\n", "\nEND")` trên Stream rỗng, kết quả là `"START\n\nEND"` (có hai newline liền nhau do prefix và suffix). Đây là phép nối đúng hợp đồng; nếu muốn khác, phải chọn prefix/suffix hoặc xử lý trường hợp rỗng có chủ đích.

## 5. Dữ liệu đầu vào phải là CharSequence: dùng map/mapping

`Collectors.joining` không tự biết cách định dạng một `Payment`, `BigDecimal` hoặc `Instant`. Với Stream các đối tượng nghiệp vụ, trước tiên phải map sang chuỗi có schema rõ:

```java
record Item(String id, int quantity) {}

String ids = Stream.of(
    new Item("l-01", 2),
    new Item("l-02", 5)
)
    .map(Item::id)
    .collect(Collectors.joining(", ", "[", "]"));
// "[l-01, l-02]"
```

Nếu viết:

```java
// Sai mục đích: nối toString() tùy implementation,
// có thể không đúng schema đầu ra.
items.stream()
    .map(Object::toString)
    .collect(Collectors.joining(","));
```

thì định dạng bị phụ thuộc vào `toString()` của object: có thể thay đổi khi refactor class, thêm field hoặc nâng phiên bản Java. Đối với export có consumer, cần **hàm format tường minh** theo hợp đồng.

### Map và joining là hai lớp

```java
List<BigDecimal> amounts = List.of(
    new BigDecimal("100.00"),
    new BigDecimal("20.50")
);

String amountText = amounts.stream()
    .map(BigDecimal::toPlainString)
    .collect(Collectors.joining(", "));
// "100.00, 20.50"
```

`BigDecimal::toPlainString` cho cách biểu diễn thập phân không dùng ký pháp mũ; nó không tự chốt currency, scale, rounding hay chính sách xuất `null`. Các điều kiện đó phải được kiểm tra/chuẩn hóa ở stage trước.

### Tránh ghép từ nhiều kiểu mà không có schema

```text
"[Payment[eventId=e-01, amount=100.00], Payment[...]]"
```

Đây là dạng `toString()` dành cho debug của record hoặc List, **không phải schema ổn định để đọc lại**. Nếu downstream cần parse, dùng CSV với escaping đúng, JSON serializer, Protocol Buffers, Avro hoặc hợp đồng định dạng phù hợp.

## 6. String.join, StringJoiner và Collectors.joining: chọn đúng công cụ

| Công cụ | Dữ liệu đầu vào | Phù hợp | Chú ý |
|---|---|---|---|
| `String.join(delimiter, elements...)` | Mảng varargs `CharSequence` hoặc `Iterable<? extends CharSequence>` | Ghép một tập chuỗi có sẵn | Không có overload prefix/suffix; null handling cần kiểm soát |
| `new StringJoiner(delimiter,prefix,suffix)` | Thêm từng giá trị bằng `add` | Tạo chuỗi theo thủ tục, xử lý rỗng/ghép từng phần | `merge` có hợp đồng riêng; không phải stream collector |
| `Collectors.joining(...)` | Stream `CharSequence` | Terminal collector, kết hợp `map/filter/sorted/groupingBy` | Giữ output trong RAM đến khi hoàn tất |
| `StringBuilder` | Ghép từng phần có điều kiện rất linh hoạt | Tối ưu quy trình thủ tục, điều khiển output | Tự quản lý delimiter, escape, và trạng thái rỗng |

Ví dụ:

```java
List<String> ids = List.of("e-01", "e-02");

String a = String.join(" | ", ids);
String b = ids.stream().collect(Collectors.joining(" | "));

StringJoiner joiner = new StringJoiner(" | ", "[", "]");
for (String id : ids) {
    joiner.add(id);
}
String c = joiner.toString();

// a == b == "e-01 | e-02"
// c == "[e-01 | e-02]"
```

`StringJoiner` thuộc `java.util`. Nếu dùng thủ tục, vẫn phải tự format/escape từng phần tử trước khi gọi `add`.

### StringJoiner.setEmptyValue

```java
StringJoiner j = new StringJoiner(", ", "[", "]");
System.out.println(j); // []
j.setEmptyValue("(không có)");
System.out.println(j); // (không có)
j.add("e-01");
System.out.println(j); // [e-01]
```

`setEmptyValue` chỉ ảnh hưởng **trạng thái chưa có phần tử**. Khi đã `add` phần tử, StringJoiner dùng delimiter/prefix/suffix như thông thường. `Collectors.joining` không có tham số `emptyValue`; nếu cần một chuỗi đặc biệt khi rỗng, hãy xử lý sau terminal hoặc dùng collector/formatter riêng có kiểm thử.

### Null có thể thành văn bản "null"

`StringJoiner.add(null)` thêm biểu diễn chuỗi `"null"` theo contract. Với `String.join`, phần tử `null` cũng có thể trở thành chữ `"null"`; `Collectors.joining` dùng cơ chế ghép `CharSequence` tương ứng. **Không dùng hành vi đó làm chính sách chuyển lỗi sang dữ liệu hợp lệ**. Cần quyết định trước: reject, hiển thị `"(missing)"` có chủ đích hoặc output typed null ở serializer phù hợp.

## 7. Đặt hợp đồng định dạng trước khi viết code

Một file report có thể là giao diện giữa nhiều hệ thống. Hợp đồng đầu ra phải trả lời:

| Quyết định | Ví dụ rõ ràng | Hậu quả nếu bỏ qua |
|---|---|---|
| Tập bản ghi | Chỉ `status=PAID`, sau validation | Lẫn PENDING, lọt dữ liệu lỗi |
| Khóa sort | `customerId ASC, eventId ASC` | Output/checksum thay đổi giữa lần chạy |
| Field order | `event_id,customer_id,amount_usd,event_time` | Consumer đọc sai cột |
| Dấu phân cách | CSV dùng dấu phẩy, report ID dùng `", "` | Ambiguity khi nội dung có dấu phân cách |
| Escape/quote | CSV quote theo dấu phẩy/quote/CR/LF | Không parse lại được |
| Charset | UTF-8 | Lỗi đọc Unicode |
| Newline | CRLF `"\r\n"` cho CSV | Checksum khác giữa OS |
| Số tiền | Decimal USD scale 2, `toPlainString()` | Sai cent/locale/dấu thập phân |
| Thời gian | UTC ISO-8601 `Instant.toString()` | Dịch giờ, format không ổn định |
| Null/missing | Reject hoặc sentinel có quy ước | Nhầm thiếu dữ liệu với chữ `"null"` |
| Dữ liệu trùng | Theo `eventId`/revision và policy | SUM/COUNT sai sau replay |
| Phiên bản | `sourceSnapshotId`, `ruleVersion`, `reportVersion` | Không tái hiện được report |
| Ranh giới công bố | Ghi staging rồi atomic manifest | Reader thấy file dở dang |

**Không dùng `Locale.getDefault()` khi xuất định dạng máy đọc ổn định** trừ khi locale là một phần hợp đồng. Ví dụ Java `String.format("%,.2f", value)` có thể cho dấu ngăn cách số khác theo locale, không nên dùng thay `BigDecimal.toPlainString` nếu CSV yêu cầu dấu chấm thập phân.

## 8. Dữ liệu mẫu: nguồn không theo thứ tự công bố

Một job đọc bảy payment, trong đó sáu PAID và một PENDING. Thứ tự đọc cố ý **không** trùng thứ tự cần xuất:

| Thứ tự nguồn | eventId | customerId | status | amountUsd | eventTime (UTC) |
|---:|---|---|---|---:|---|
| 1 | e-04 | c-02 | PAID | 5.00 | 2026-11-29T10:04:00Z |
| 2 | e-01 | c-01 | PAID | 100.00 | 2026-11-29T10:01:00Z |
| 3 | e-05 | c-03 | PENDING | 999.00 | 2026-11-29T10:05:00Z |
| 4 | e-03 | c-02 | PAID | 40.00 | 2026-11-29T10:03:00Z |
| 5 | e-07 | c-03 | PAID | 7.50 | 2026-11-29T10:07:00Z |
| 6 | e-02 | c-01 | PAID | 20.50 | 2026-11-29T10:02:00Z |
| 7 | e-06 | c-03 | PAID | 12.50 | 2026-11-29T10:06:00Z |

Sau validate, filter và sort `(customerId,eventId)`, sáu PAID theo thứ tự:

```text
e-01, e-02, e-03, e-04, e-06, e-07
```

Tổng hợp đúng:

| customerId | eventIds theo thứ tự | SUM(amountUsd) | COUNT |
|---|---|---:|---:|
| c-01 | e-01, e-02 | 120.50 | 2 |
| c-02 | e-03, e-04 | 45.00 | 2 |
| c-03 | e-06, e-07 | 20.00 | 2 |
| **Tổng** | **6 PAID** | **185.50** | **6** |

**Lưu ý:** payment `PENDING` có amount 999.00 hợp lệ về schema nhưng **không đóng góp** doanh thu. Việc nó bị lọc không phải lỗi parse, không phải bản ghi mất và không làm tăng `COUNT(PAID)`.

## 9. Java 17 hoàn chỉnh: joining báo cáo và CSV với format kiểm chứng

Chương trình chỉ dùng thư viện Java 17 tiêu chuẩn. Nó:

1. Validate bảy payment, kiểm tra event ID không trùng trong source snapshot.
2. Filter PAID và sort theo `(customerId,eventId)`.
3. Dùng `groupingBy(..., mapping(..., joining(...)))` để ghép danh sách ID theo khách.
4. Dùng `Map.merge` với `BigDecimal` để tính `SUM/COUNT` độc lập việc nối chuỗi.
5. Dùng `Collectors.joining(" | ", "REPORT{", "}")` để tạo thông báo cố định.
6. Tạo CSV với header, cột cố định, quote dấu phẩy/dấu nháy kép/CR/LF và newline CRLF.
7. So với oracle tính tay, expected report string và expected CSV string trước khi in thành công.

Lưu thành `JoiningReportExample.java`:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class JoiningReportExample {
    enum Status { PAID, PENDING }

    record Payment(
        String eventId,
        String customerId,
        Status status,
        BigDecimal amountUsd,
        Instant eventTime
    ) {}

    record Stats(BigDecimal sumUsd, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sumUsd.add(other.sumUsd()),
                Math.addExact(count, other.count())
            );
        }
    }

    static final String CSV_HEADER =
        "event_id,customer_id,amount_usd,event_time";

    static Payment payment(
            String eventId, String customerId, Status status,
            String amount, String instantUtc) {
        return new Payment(
            eventId, customerId, status,
            new BigDecimal(amount), Instant.parse(instantUtc));
    }

    static Payment validate(Payment p) {
        if (p == null
                || p.eventId() == null || p.eventId().isBlank()
                || p.customerId() == null || p.customerId().isBlank()
                || p.status() == null
                || p.amountUsd() == null
                || p.amountUsd().signum() < 0
                || p.amountUsd().scale() != 2
                || p.eventTime() == null) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
        return p;
    }

    // Escaping CSV cú pháp cơ bản: dấu nháy kép bên trong được
    // nhân đôi; các trường có comma, quote, CR/LF được bao quote.
    // Đây KHÔNG phải chính sách ngăn formula injection khi mở Excel.
    static String csvCell(String text) {
        Objects.requireNonNull(text, "CSV_NULL_FIELD");
        boolean quote = text.indexOf(',') >= 0
            || text.indexOf('"') >= 0
            || text.indexOf('\r') >= 0
            || text.indexOf('\n') >= 0;
        String escaped = text.replace("\"", "\"\"");
        return quote ? "\"" + escaped + "\"" : escaped;
    }

    static String csvRow(Payment p) {
        return String.join(",",
            csvCell(p.eventId()),
            csvCell(p.customerId()),
            csvCell(p.amountUsd().toPlainString()),
            csvCell(p.eventTime().toString())
        );
    }

    public static void main(String[] args) {
        List<Payment> source = List.of(
            payment("e-04", "c-02", Status.PAID,
                "5.00", "2026-11-29T10:04:00Z"),
            payment("e-01", "c-01", Status.PAID,
                "100.00", "2026-11-29T10:01:00Z"),
            payment("e-05", "c-03", Status.PENDING,
                "999.00", "2026-11-29T10:05:00Z"),
            payment("e-03", "c-02", Status.PAID,
                "40.00", "2026-11-29T10:03:00Z"),
            payment("e-07", "c-03", Status.PAID,
                "7.50", "2026-11-29T10:07:00Z"),
            payment("e-02", "c-01", Status.PAID,
                "20.50", "2026-11-29T10:02:00Z"),
            payment("e-06", "c-03", Status.PAID,
                "12.50", "2026-11-29T10:06:00Z")
        );

        // Không làm mất provenance vì lỗi validation hoặc duplicate.
        Set<String> seenEventIds = new HashSet<>();
        for (Payment p : source) {
            validate(p);
            if (!seenEventIds.add(p.eventId())) {
                throw new IllegalArgumentException(
                    "DUPLICATE_EVENT_ID_IN_SNAPSHOT");
            }
        }

        Comparator<Payment> order = Comparator
            .comparing(Payment::customerId)
            .thenComparing(Payment::eventId);

        List<Payment> paid = source.stream()
            .filter(p -> p.status() == Status.PAID)
            .sorted(order)
            .toList();

        Map<String, String> eventIdsByCustomer = paid.stream()
            .collect(Collectors.groupingBy(
                Payment::customerId,
                TreeMap::new,
                Collectors.mapping(
                    Payment::eventId,
                    Collectors.joining(", ", "[", "]")
                )
            ));

        Map<String, Stats> totals = new TreeMap<>();
        for (Payment p : paid) {
            totals.merge(
                p.customerId(),
                new Stats(p.amountUsd(), 1),
                Stats::plus
            );
        }

        String report = totals.entrySet().stream()
            .map(entry -> entry.getKey()
                + "(sum=" + entry.getValue().sumUsd().toPlainString()
                + ",count=" + entry.getValue().count()
                + ",ids=" + eventIdsByCustomer.get(entry.getKey()) + ")")
            .collect(Collectors.joining(" | ", "REPORT{", "}"));

        String csv = Stream.concat(
                Stream.of(CSV_HEADER),
                paid.stream().map(JoiningReportExample::csvRow)
            )
            .collect(Collectors.joining("\r\n", "", "\r\n"));

        // Đáp án độc lập theo hợp đồng đã chốt.
        Map<String, Stats> expectedStats = Map.of(
            "c-01", new Stats(new BigDecimal("120.50"), 2),
            "c-02", new Stats(new BigDecimal("45.00"), 2),
            "c-03", new Stats(new BigDecimal("20.00"), 2)
        );

        String expectedReport =
            "REPORT{"
            + "c-01(sum=120.50,count=2,ids=[e-01, e-02])"
            + " | c-02(sum=45.00,count=2,ids=[e-03, e-04])"
            + " | c-03(sum=20.00,count=2,ids=[e-06, e-07])"
            + "}";

        String expectedCsv = String.join("\r\n",
            CSV_HEADER,
            "e-01,c-01,100.00,2026-11-29T10:01:00Z",
            "e-02,c-01,20.50,2026-11-29T10:02:00Z",
            "e-03,c-02,40.00,2026-11-29T10:03:00Z",
            "e-04,c-02,5.00,2026-11-29T10:04:00Z",
            "e-06,c-03,12.50,2026-11-29T10:06:00Z",
            "e-07,c-03,7.50,2026-11-29T10:07:00Z"
        ) + "\r\n";

        BigDecimal overallAmount = totals.values().stream()
            .map(Stats::sumUsd)
            .reduce(new BigDecimal("0.00"), BigDecimal::add);
        long overallCount = totals.values().stream()
            .mapToLong(Stats::count)
            .sum();

        if (source.size() != 7 || paid.size() != 6
                || overallCount != 6
                || overallAmount.compareTo(
                    new BigDecimal("185.50")) != 0
                || !totals.equals(expectedStats)
                || !report.equals(expectedReport)
                || !csv.equals(expectedCsv)
                || !"\"a,b\"".equals(csvCell("a,b"))
                || !"\"a\"\"b\"".equals(csvCell("a\"b"))
                || !"\"a\nb\"".equals(csvCell("a\nb"))
                || !"[]".equals(Stream.<String>empty()
                    .collect(Collectors.joining(", ", "[", "]")))) {
            throw new AssertionError("REPORT_RECONCILIATION_FAILED");
        }

        System.out.println("Read=7 Paid=6 Filtered=1");
        System.out.println(report);
        System.out.println(
            "CSV header=4 columns, data rows=6, trailingCRLF=true");
        System.out.println("Total amount=185.50 count=6");
        System.out.println("Reconciled=true");
    }
}
```

### Đầu ra dự kiến

```text
Read=7 Paid=6 Filtered=1
REPORT{c-01(sum=120.50,count=2,ids=[e-01, e-02]) | c-02(sum=45.00,count=2,ids=[e-03, e-04]) | c-03(sum=20.00,count=2,ids=[e-06, e-07])}
CSV header=4 columns, data rows=6, trailingCRLF=true
Total amount=185.50 count=6
Reconciled=true
```

Chương trình **kiểm tra chính xác cả CSV dự kiến** nhưng không in toàn bộ CSV, giúp output terminal gọn và tránh nhầm newline `CRLF` với newline do terminal tự thêm.

Ví dụ chỉ xử lý snapshot nhỏ bất biến trong một JVM. Nó không ghi ra disk, không thực hiện transaction, checkpoint hoặc Content QA, và không chứng minh CSV an toàn trước formula injection trong phần mềm bảng tính.
## 10. Phân tích ví dụ Java: nguyên nhân từng lựa chọn

### Vì sao validate trước khi filter?

Chương trình duyệt `source` và gọi `validate` trước khi tạo Stream PAID. Nếu một payment PENDING có `amountUsd=null` hoặc thời gian không xác định, nó vẫn vi phạm schema của bộ dữ liệu, dù không được tính doanh thu. Đưa `filter(status==PAID)` lên trước validation có thể khiến lỗi dữ liệu không được phát hiện; chỉ làm vậy nếu **hợp đồng nghiệp vụ** cho phép bỏ qua hoàn toàn payload PENDING.

### Vì sao sort trước joining?

Nguồn được cố tình sắp lộn xộn. `sorted(comparing(customerId).thenComparing(eventId))` chốt thứ tự công bố. `Collectors.joining` ghép theo thứ tự các phần tử **được stream cung cấp**, không tự sort. Nếu bỏ `sorted`, ID trong report theo khách sẽ phụ thuộc thứ tự đọc; cùng tập payment có thể cho chuỗi khác nhau.

### Vì sao dùng TreeMap ở hai chỗ?

- `groupingBy(Payment::customerId, TreeMap::new, ...)` giữ danh sách chuỗi ID theo khóa khách hàng đã sắp.
- `Map<String,Stats> totals = new TreeMap<>()` giữ các dòng summary theo thứ tự khóa cho `entrySet().stream()`.

Dùng `HashMap` thay vì `TreeMap` không làm sai phép SUM/COUNT nếu xử lý đúng, nhưng **không thể cam kết** thứ tự trong chuỗi báo cáo.

### Vì sao ghép ID trong downstream Collector?

`Collectors.mapping(Payment::eventId, Collectors.joining(", ", "[", "]"))` cho phép nhóm payment theo khách và xuất danh sách ID trong cùng một bước collect. Đây là việc **định dạng nhãn cho nhóm**, không phải thay thế map `Stats` hay một ledger chống trùng theo `eventId`.

### Vì sao CSV cần hai lớp join?

- `String.join(",", encodedFields...)` ghép **các cột trong một hàng** sau khi mỗi cột đã `csvCell` escape.
- `Collectors.joining("\r\n", "", "\r\n")` ghép **các hàng**, có header và dấu CRLF cuối.

Nếu dùng một dấu phẩy xuyên cả hai cấp, output sẽ mất ranh giới hàng/cột và không parse lại được.

### Vì sao có expected report string và expected CSV string?

Hai cách xây chuỗi dùng quy tắc giống nhau có thể **cùng mắc một lỗi**. Đáp án chữ cố định với source snapshot nhỏ cho phép phát hiện thay đổi separator, thứ tự, field order, precision hoặc newline. Chương trình còn kiểm tra `SUM/COUNT` bằng `BigDecimal`, vì output chuỗi đẹp chưa chắc có số liệu đúng.

## 11. Kết hợp groupingBy, mapping và joining

Với `Stream<Payment>` đã được validate và sort phù hợp, ta có thể lấy **chuỗi event IDs theo khách**:

```java
Map<String, String> idsByCustomer = paid.stream()
    .collect(Collectors.groupingBy(
        Payment::customerId,
        TreeMap::new,
        Collectors.mapping(
            Payment::eventId,
            Collectors.joining("; ", "{", "}")
        )
    ));
```

Ví dụ:

```text
c-01 → {e-01; e-02}
c-02 → {e-03; e-04}
c-03 → {e-06; e-07}
```

`groupingBy` chỉ chọn nhóm, `mapping` đổi `Payment` sang `String eventId`, `joining` ghép chuỗi cho từng nhóm. Một nhóm có nhiều payment tạo một chuỗi, nhưng **không có nghĩa nó có một business event**.

### Filtering trước và sau grouping khác nhau

Hai pipeline có thể tạo tập **khóa nhóm** khác nhau:

```java
// A: chỉ nhóm những khách có payment PAID.
Map<String, String> paidOnly = source.stream()
    .filter(p -> p.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        Payment::customerId,
        TreeMap::new,
        Collectors.mapping(Payment::eventId,
            Collectors.joining(", ", "[", "]"))
    ));

// B: tạo nhóm cho mọi khách, kể cả khách chỉ có PENDING.
Map<String, String> allCustomers = source.stream()
    .collect(Collectors.groupingBy(
        Payment::customerId,
        TreeMap::new,
        Collectors.filtering(
            p -> p.status() == Status.PAID,
            Collectors.mapping(Payment::eventId,
                Collectors.joining(", ", "[", "]"))
        )
    ));
```

Ở B, một khách chỉ có PENDING vẫn có thể xuất hiện với `"[]"`; ở A, khách đó **không có key**. Đây là khác biệt nghiệp vụ quan trọng nếu dashboard cần phân biệt “không có doanh thu” và “không có khách trong báo cáo”. `Collectors.filtering` có từ Java 9 và dùng được trong Java 17.

### Khi dữ liệu con là List: flatMapping + joining

Nếu một `Order` chứa nhiều mã dòng hàng:

```java
// Mẫu minh họa: Order có customerId() và lines(),
// Line có id(); các kiểu không thuộc demo Payment ở mục 9.
Map<String, String> lineIds = orders.stream()
    .collect(Collectors.groupingBy(
        Order::customerId,
        TreeMap::new,
        Collectors.flatMapping(
            order -> order.lines().stream().map(Line::id),
            Collectors.joining(", ", "[", "]")
        )
    ));
```

`flatMapping` là downstream collector (Java 9+), làm phẳng danh sách con bên trong nhóm. Phép này vẫn cần kiểm soát null, danh tính line và thứ tự. Một đơn rỗng không tạo ID, nhưng vẫn có thể làm xuất hiện nhóm với `"[]"` nếu upstream grouping giữ khách.

## 12. CSV: delimiter không thể thay thế escaping

CSV dùng dấu phẩy làm dấu phân cách trường, nhưng một field hợp lệ cũng có thể chứa **dấu phẩy, dấu nháy kép hoặc xuống dòng**.

Ví dụ:

```text
customerName = Nguyen, An
note         = He said "OK"
description  = Dong 1\nDong 2
```

Nếu nối trực tiếp:

```java
String row = String.join(",",
    customerName, note, description);
```

thì CSV parser có thể hiểu `Nguyen` và `An` thành hai cột khác nhau, dấu nháy phá cấu trúc hoặc newline cắt một record thành hai.

### Quy tắc quote CSV thông dụng

Với CSV theo cú pháp RFC 4180 cơ bản:

1. Các trường chứa dấu phẩy, dấu nháy kép, CR hoặc LF phải được **bao quanh bằng dấu nháy kép**.
2. Dấu nháy kép bên trong field được **lặp đôi**.
3. Nếu không có các ký tự đặc biệt đó, có thể giữ unquoted field theo hợp đồng.
4. Dấu phân cách các hàng thường là `CRLF`; cần chốt với consumer cụ thể.
5. Header và thứ tự cột phải được xác định rõ.

Hàm `csvCell` ở mục 9 thực hiện các quy tắc cần thiết cho ví dụ.

| Giá trị nguồn | Sau `csvCell` |
|---|---|
| `abc` | `abc` |
| `a,b` | `"a,b"` |
| `a"b` | `"a""b"` |
| `a` + newline + `b` | `"a` + newline + `b"` |
| Rỗng `""` | Field rỗng, không phải literal `null` |

### Tại sao split(",") không thể đọc lại CSV tổng quát?

```csv
event_id,customer_name,description
e-01,"Nguyen, An","He said ""OK"""
```

`String.split(",")` sẽ tách cả dấu phẩy **trong** quoted field. Nếu CSV có newline trong quoted field, `BufferedReader.readLine()` đơn thuần cũng không trả đúng một CSV record. Để đọc file thật, dùng CSV parser được kiểm chứng và giữ source locator/record ordinal.

### Quoting tất cả field cũng là lựa chọn

Một số hệ quy định **mọi field đều được bao quote**, kể cả không có ký tự đặc biệt. Điều đó hợp lệ nếu consumer hỗ trợ; hãy chọn quy tắc nhất quán và kiểm thử. Hàm `csvCell` trong ví dụ chỉ quote khi cần, nên output ngắn hơn nhưng vẫn đúng cú pháp cơ bản.

### Không trộn CSV với dấu phẩy thập phân theo locale

Nếu `amount=1.234,50` được format theo một locale dùng dấu phẩy thập phân, dữ liệu không còn khớp schema `amount_usd` dùng `"."` làm dấu thập phân. Có thể quote chuỗi, nhưng consumer còn phải biết nó là tiền hay văn bản theo locale. Với schema đã chốt USD decimal, `BigDecimal.toPlainString()` sau validation scale 2 là cách rõ hơn.

## 13. CSV hợp lệ vẫn có thể không an toàn khi mở bằng phần mềm bảng tính

**CSV quoting chống lỗi cấu trúc, không tự ngăn formula injection.** Một giá trị do người dùng nhập có thể bắt đầu bằng các ký tự mà Excel hoặc phần mềm bảng tính diễn giải là công thức, ví dụ:

```text
=1+1
+SUM(1,2)
-1+2
@SUM(1,2)
```

Việc bao giá trị trong dấu nháy kép CSV **không đủ** đảm bảo các phần mềm bảng tính luôn hiển thị nó như plain text sau khi import. Các ký tự điều khiển/whitespace đầu chuỗi cũng có thể ảnh hưởng cơ chế nhận diện.

### Hướng xử lý tùy consumer

- Nếu xuất file để **máy đọc** và cần bảo toàn nguyên giá trị: dùng CSV quoting đúng, schema rõ, không tự thêm dấu nháy đơn nếu điều đó làm thay đổi dữ liệu; yêu cầu consumer kiểm soát việc interpret value.
- Nếu xuất để **người dùng mở bằng phần mềm bảng tính**: áp chính sách trung hòa công thức phù hợp với phần mềm đích, có kiểm thử cho ký tự `=,+,-,@` và trường bắt đầu bằng whitespace/tab/control; cân nhắc tạo XLSX với loại cell **text** được chỉ định.
- Nếu dữ liệu chứa email, token, tên khách hoặc thông tin thanh toán: kiểm soát truy cập, retention, escape và log redaction; không phải mọi field đều nên xuất.

Đặc biệt, một cách trung hòa bằng prefix ký tự có thể thay đổi dữ liệu được round-trip. Vì vậy **không có một cách escaping “cho mọi định dạng”**: phải chọn chính sách riêng cho CSV máy đọc, CSV dùng trong spreadsheet và snapshot canonical.

### CSV injection khác SQL injection

Không xây câu SQL bằng:

```java
// KHÔNG AN TOÀN: joining không tạo query parameter.
String query = "SELECT * FROM payments WHERE id IN ("
    + ids.stream().collect(Collectors.joining("','", "'", "'"))
    + ")";
```

Đây là xây SQL từ text không đáng tin. Dùng **prepared statements/bound parameters** hoặc cơ chế bulk/array parameter của database. `Collectors.joining` không có chức năng escape SQL, và quote kiểu CSV không thể thay thế prepared statements.

## 14. Với JSON, XML, URL: phải dùng serializer/encoder phù hợp

Một sai lầm thường gặp là tạo JSON bằng:

```java
// KHÔNG NÊN: dấu nháy, backslash, newline chưa escape.
String json = ids.stream()
    .collect(Collectors.joining("\",\"", "[\"", "\"]"));
```

Với `ids=["a","b"]`, kết quả có vẻ đúng: `["a","b"]`. Nhưng nếu một ID chứa `"`, backslash hoặc ký tự điều khiển, JSON không còn hợp lệ hoặc bị hiểu khác.

**Giải pháp:** dùng JSON serializer chuẩn để xử lý escaping, Unicode, schema và numeric types. Nếu payload là XML, dùng XML serializer; nếu là URL query parameter, dùng URL encoder cho từng thành phần; nếu là shell command, dùng API tiến trình với **danh sách argument** thay vì ghép command string.

### Nối danh sách ID cho log không phải serialization API

`Collectors.joining(", ")` phù hợp để tạo đoạn log ngắn **sau khi đã khử dữ liệu nhạy cảm**, nhưng không phải một định dạng truyền dữ liệu giữa service khi ID có thể chứa ký tự phân cách. Nếu log phải đọc lại tự động, ưu tiên structured logging (JSON serializer), không tạo parser mới dựa trên dấu phẩy.

### Delimiter tự thân gây nhập nhằng

Hai danh sách:

```text
["a,b", "c"]
["a", "b,c"]
```

đều trở thành `"a,b,c"` nếu nối bằng `joining(",")` mà không escaping/length framing. Khi cần **khôi phục từng phần tử**, phải dùng định dạng có cơ chế phân định rõ (CSV/JSON/binary serializer) hoặc length-prefix encoding được thiết kế và kiểm thử.

## 15. Thứ tự: joining không sắp xếp thay cho người lập trình

`Collectors.joining` nối theo encounter order mà Stream cung cấp. Điều này dẫn đến hai trường hợp:

- Với `ArrayList/List.stream()` có thứ tự, `joining` giữ thứ tự đó.
- Với `HashSet.stream()` hoặc `HashMap.entrySet().stream()`, không có cam kết thứ tự business ổn định.

Ví dụ:

```java
List<String> fromList = List.of("e-03", "e-01", "e-02");

String asRead = fromList.stream()
    .collect(Collectors.joining(", "));
// "e-03, e-01, e-02"

String sorted = fromList.stream()
    .sorted()
    .collect(Collectors.joining(", "));
// "e-01, e-02, e-03"
```

Khi thứ tự là một phần của hợp đồng, hãy chọn comparator ổn định:

```java
Comparator<Payment> byBusinessKey =
    Comparator.comparing(Payment::customerId)
        .thenComparing(Payment::eventId);
```

**Không tùy tiện dùng sort khi source order là ngữ nghĩa nghiệp vụ.** Ví dụ latest revision, event sequence hoặc event time có thể cần giữ nguyên ordering xác định theo source log hoặc sort bằng `(eventTime,eventId)`. Sort theo `eventId` có thể ổn định nhưng không đại diện cho chronology.

### Cần phân biệt ba loại thứ tự

1. **Source order:** file ordinal, broker partition/offset, sequence.
2. **Business order:** eventTime + tie-break, payment revision, priority.
3. **Output order:** thứ tự canonical cho đọc, kiểm thử hoặc checksum.

Ba loại này có thể trùng trong một dataset nhỏ nhưng không được mặc định giống nhau.

## 16. Unicode, chuẩn hóa và encoding của chuỗi đã ghép

Java `String` dùng các đơn vị UTF-16; ký tự tiếng Việt, emoji hoặc chữ có dấu có thể biểu diễn theo nhiều cách trong Unicode. Hai chuỗi nhìn giống nhau **có thể có chuỗi code point khác nhau** nếu dùng các dạng kết hợp dấu khác nhau.

Nếu nghiệp vụ định nghĩa uniqueness/canonical label cần normalization, hãy chốt quy tắc, ví dụ `Normalizer.Form.NFC`:

```java
import java.text.Normalizer;

String normalized = Normalizer.normalize(
    rawValue, Normalizer.Form.NFC);
```

Đây là **một quyết định schema**, không phải bước luôn nên tự áp: ID kỹ thuật có thể yêu cầu giữ byte gốc, chữ ký số và checksum có thể phụ thuộc biểu diễn chính xác. Không normalization rồi bỏ mất source value nếu cần audit.

### UTF-8 và số byte

`String.length()` đếm UTF-16 code units, **không phải số byte UTF-8**. Nếu output phải giới hạn theo byte, tính kích thước khi encode:

```java
byte[] utf8 = report.getBytes(
    java.nio.charset.StandardCharsets.UTF_8);
int bytes = utf8.length;
```

Giới hạn theo số ký tự hoặc `String.length()` không tương đương giới hạn theo byte. Nếu cắt chuỗi theo chỉ số bất kỳ, còn có nguy cơ cắt giữa cặp surrogate của một Unicode character; dùng phương pháp truncate được kiểm thử theo code point/grapheme khi cần hiển thị.

### Charset và newline là một phần của checksum

Hai máy có thể xuất cùng field nhưng khác:
- UTF-8 với/không BOM.
- LF và CRLF.
- Unicode normalization.
- Thứ tự duyệt.
- Whitespace và số chữ số thập phân.

Do đó `SHA-256` của file khác nhau. Khi cần deterministic artifact, phiên bản định dạng phải chốt **charset, newline, order, escaping, normalization và schema**.

## 17. Định dạng số tiền và thời gian: tránh kết quả “đọc được nhưng sai”

Trong ví dụ, tiền tệ được biểu diễn bằng `BigDecimal` với scale 2 và `toPlainString()`:

```java
new BigDecimal("120.50").toPlainString(); // "120.50"
```

Điều này tránh ký pháp mũ và lệ thuộc locale. Nhưng chỉ `toPlainString` không tự kiểm tra `currency`: cộng `100.00 USD` với `100.00 VND` thành `200.00` vẫn là lỗi nghiệp vụ. Cần chuẩn hóa currency và rounding trước aggregate/format.

### Format tiền hiển thị khác format máy đọc

Ví dụ một UI tiếng Việt có thể hiển thị `"120,50 USD"` theo locale. Nhưng trường CSV machine-readable có schema decimal dot có thể yêu cầu `"120.50"`. Đừng dùng cùng một hàm định dạng số cho cả UI và data export nếu hợp đồng khác nhau.

### Instant, OffsetDateTime và timezone

`Instant.toString()` xuất thời điểm UTC dạng ISO-8601, giúp đối chiếu trong ví dụ. Khi dữ liệu nguồn là local business date, phải chốt:
- Timezone nghiệp vụ (`Asia/Ho_Chi_Minh` hoặc vùng phù hợp).
- Cách chuyển từ `LocalDateTime` qua zone và xử lý ambiguity khi đổi DST.
- Quy tắc cắt ngày/week/window.
- Mẫu ISO-8601 và precision cần xuất.

Không dùng `LocalDateTime.now()` để thay thế event time trong khi retry hoặc backfill; cùng sự kiện sẽ được ghi sang ngày/cửa sổ khác nhau tùy thời điểm chạy.

### Dấu phân cách trong thời gian

Một chuỗi ISO timestamp có dấu `:`, `-` và có thể `+` trong offset. Nếu tạo định dạng tùy biến phân cách bằng một ký tự cũng nằm trong value, phải escape hoặc chọn serializer phù hợp. CSV có dấu phẩy làm delimiter thì timestamp ISO thông thường không cần quote theo cú pháp, nhưng vẫn cần schema rõ.

## 18. Dữ liệu trùng, null và quyết định lọc trước joining

`joining` không thực hiện `distinct` hoặc dedup. Nếu source có `e-01` hai lần, kết quả vẫn ghi `e-01, e-01` trừ khi upstream xử lý.

```java
String allIds = Stream.of("e-01", "e-02", "e-01")
    .collect(Collectors.joining(", "));
// "e-01, e-02, e-01"

String distinctIds = Stream.of("e-01", "e-02", "e-01")
    .distinct()
    .collect(Collectors.joining(", "));
// "e-01, e-02" với Stream ordered.
```

Nhưng `distinct()` dựa trên `equals/hashCode` của phần tử. Với một `Payment` có nhiều trường, duplicate theo `eventId` có thể cần Map/ledger kiểm tra conflict và phiên bản trước khi map thành ID.

### Null và missing

Giả sử `customerId=null`. Đặt `.map(Payment::customerId).collect(joining(...))` có thể tạo văn bản `"null"` thay vì báo lỗi schema; về sau người đọc hiểu `"null"` như tên khách thực. Cần phân loại:

- Null vi phạm schema → reject/quarantine với source locator, rule version.
- Null hợp lệ → sentinel rõ hoặc typed null theo serializer/schema.
- Lookup missing → `Optional.empty()` hoặc outcome có mã `REFERENCE_NOT_FOUND`, không mặc định chuỗi rỗng.
- Filter hợp lệ → ghi nhận số bản ghi bị lọc để đối soát.

**Không dùng `Objects.toString(value, "")` trên mọi field** nếu doanh nghiệp phân biệt “rỗng thực” với “không có giá trị”.

### Duplicate payment vs correction

Hai event cùng `paymentId` nhưng revision khác có thể là cập nhật hợp lệ. Nếu mục tiêu là báo cáo trạng thái hiện hành, phải xử lý CDC **retract/add** theo revision và key, sau đó mới định dạng kết quả. Nối các ID đẹp mắt không chứng minh aggregate đã xử lý correction đúng.

## 19. Hiệu năng và bộ nhớ: joining tạo một chuỗi kết quả trong RAM

Giả sử có `N` phần tử đã format, tổng chiều dài các phần tử là `L` (đơn vị ký tự theo cách biểu diễn nội bộ), độ dài delimiter là `D`, prefix là `P` và suffix là `S`. Độ dài kết quả xấp xỉ:

\[
L_{\mathrm{out}}=L+\max(N-1,0)\times D+P+S.
\]

Với một thuật toán ghép bằng cấu trúc builder, chi phí xử lý thường tăng theo **kích thước output**, không chỉ theo số phần tử. `Collectors.joining` tạo **một String kết quả**; nếu output có hàng trăm MB hoặc GB, việc collect vào RAM có thể gây áp lực heap/GC hay `OutOfMemoryError`.

### Tình huống dễ hiểu sai

Một triệu payment, mỗi dòng CSV dài trung bình 150 byte:

\[
1.000.000 \times 150 \approx 150\ \mathrm{MB}
\]

chưa kể header, newline, object trung gian, bộ đệm, encode thành UTF-8 và overhead trong JVM. Để kiểm toán byte chính xác, phải đo sau encoding; 150 byte chỉ là giả định minh họa.

### Tạo file lớn: viết theo luồng thay vì giữ cả String

Với batch lớn, có thể ghi header và từng hàng qua `BufferedWriter`:

```java
// Pseudocode Java 17: path và rows đã xác định,
// dữ liệu đã validate/sort hoặc có thứ tự output rõ.
try (var writer = java.nio.file.Files.newBufferedWriter(
        path, java.nio.charset.StandardCharsets.UTF_8)) {
    writer.write(CSV_HEADER);
    writer.write("\r\n");
    for (Payment p : rows) {
        writer.write(csvRow(p));
        writer.write("\r\n");
    }
}
```

Code này giả định `CSV_HEADER` và `csvRow` của ví dụ đã có trong cùng class, `rows` chỉ chứa payment được phép xuất, và phương thức bao quanh xử lý `IOException`. Nó giúp tránh **một String chứa toàn bộ file**, nhưng **không tự** bảo đảm file hoàn chỉnh, atomic visibility hay fsync/durability trên mọi filesystem.

Trong production:
1. Ghi ra **staging path** theo job/report version.
2. Flush/close và xác minh byte count/checksum, row count.
3. Khi đủ partial và đối soát PASS, công bố qua một **manifest/con trỏ phiên bản** theo giao thức lưu trữ.
4. Không để reader đọc file staging dở dang.
5. Khi worker crash, dọn hoặc retry staging theo attempt ID; không append vào file đã published vô điều kiện.

### Không dùng joining trên Stream vô hạn

`Stream.generate(...)` hoặc một nguồn không kết thúc sẽ khiến terminal `collect(joining(...))` chờ vô hạn hoặc tăng memory không giới hạn. Chỉ join khi tập output **hữu hạn/bounded**, ví dụ một trang, một window hoàn chỉnh, một micro-batch hoặc một snapshot.

## 20. Parallel Stream, encounter order và bộ ghép StringJoiner

`Collectors.joining` không bắt buộc người lập trình tự tạo `StringBuilder` shared. Trên parallel stream, cơ chế Collector có thể tích lũy từng phần trong container riêng rồi **merge** theo giao thức để tạo kết quả. Điều này khác với việc nhiều thread cùng `append` vào một builder mutable không đồng bộ.

### Với nguồn ordered, thứ tự kết quả vẫn là một phần contract

```java
List<String> ids = List.of("e-03", "e-01", "e-02");

String parallelResult = ids.parallelStream()
    .collect(Collectors.joining(", "));
// Theo encounter order: "e-03, e-01, e-02".
```

Không suy ra callback `map` hoặc side effect được chạy theo thứ tự e-03, e-01, e-02 trong parallel pipeline. Việc kết quả cuối giữ encounter order không đồng nghĩa thứ tự **thực thi** của từng task được bảo đảm.

### Với unordered source, không có thứ tự cần bảo vệ

```java
String result = Set.of("e-03", "e-01", "e-02")
    .parallelStream()
    .collect(Collectors.joining(", "));
```

Không assert một thứ tự cố định. Nếu cần canonical output, đưa dữ liệu về sequence với sort comparator đã chốt trước khi join.

### StringJoiner.merge và tiền tố/hậu tố

`StringJoiner` hỗ trợ `merge`; nó hợp nhất nội dung của joiner khác **mà không lặp prefix/suffix của joiner kia**. Ví dụ:

```java
StringJoiner left = new StringJoiner(", ", "[", "]");
left.add("a");

StringJoiner right = new StringJoiner(", ", "[", "]");
right.add("b").add("c");

left.merge(right);
System.out.println(left); // [a, b, c]
```

Đây là minh họa về **ghép hai phần đầu ra có thứ tự đã biết**. Trong xử lý phân tán, việc join phần A rồi phần B chỉ tạo đúng chuỗi toàn cục nếu coordinator biết **A đứng trước B** và không có gap/overlap. Cú pháp `merge` không giải quyết tính đúng của phân vùng.

### Không dùng parallel chỉ để nối vài chục ID

Song song hóa có overhead phân đoạn, scheduler, merge và memory. Với vài chục ID và format đơn giản, pipeline tuần tự thường dễ lý giải và đủ nhanh. Benchmark có giá trị phải dùng đúng JDK, dữ liệu, số phần tử, chiều dài chuỗi, heap/GC và mức parallelism; không tuyên bố `parallelStream` luôn nhanh hơn.

## 21. Batch publication: chuỗi định dạng là artifact có phiên bản

Trong batch, cùng dữ liệu nguồn có thể được xử lý lại sau thay đổi rule, schema hoặc phiên bản reference. Hai file report giống hình thức chưa chắc có cùng ý nghĩa nghiệp vụ.

```mermaid
flowchart LR
    S[(Source snapshot)] --> V["Parse + validate + filter"]
    V --> O["Sort/aggregate theo rule version"]
    O --> F["Format row/cell + escape"]
    F --> P["Write staging parts"]
    P --> R["Reconcile COUNT/SUM + checksum"]
    R --> M["Immutable report manifest"]
    M --> PUB["Publish CURRENT version"]
```

Manifest có thể ghi:

```text
reportVersion
sourceSnapshotId / sourceObjectVersions
schemaVersion / ruleVersion / configDigest
referenceSnapshotId (nếu có enrichment)
sortKey/locale/timezone/newline/charset/escapingPolicyVersion
recordsRead/valid/rejected/filtered
recordsPaid / outputRows
groupCounts / totalAmount
fileNames / fileChecksums / fileBytes
publicationStatus / publishedAt
```

### Không trộn partial report từ hai phiên bản

Nếu worker A dùng rule `3.1` và worker B dùng `3.2`, việc nối file theo `joining` có thể tạo output cú pháp hoàn chỉnh nhưng chứa ngữ nghĩa pha trộn. Coordinator phải xác nhận các partial cùng bộ version hoặc có hợp đồng migration rõ.

### Đối soát trước khi công bố

Ví dụ nguồn mục 8:

\[
\mathrm{recordsRead}=7,\quad
\mathrm{recordsPaid}=6,\quad
\mathrm{recordsFiltered}=1.
\]

\[
\sum_{\mathrm{customers}}\mathrm{groupCount}=6.
\]

\[
\sum_{\mathrm{customers}}\mathrm{groupAmount}
=120.50+45.00+20.00=185.50.
\]

Phần CSV phải có `6` hàng dữ liệu cộng `1` hàng header. Nhưng chỉ đếm newline **không an toàn** nếu field CSV có quoted newline; phải đếm **CSV records** theo parser/giao thức hoặc số row thực tế trong lúc ghi, không đếm CRLF thô trong byte file.

### Chuỗi giống nhau chưa chứng minh effect một lần

Nếu một chunk được retry và tạo hai file nội dung giống hệt, nối cả hai sẽ nhân đôi doanh thu. Cần `chunkId`, `attemptId`, chọn một winner và manifest đầy đủ; không dùng việc hai chuỗi `equals` hoặc hash giống nhau làm dấu hiệu “đây là cùng chunk” khi hai chunk khác nhau có thể có nội dung tình cờ giống nhau.

## 22. Streaming: joining nên nằm trong window hoặc micro-batch hữu hạn

Một pipeline streaming có thể dùng Java Stream để format **một nhóm nhỏ đã hoàn tất**, nhưng API `Collectors.joining` không tự có watermark, checkpoint, retention hoặc sink commit.

Ví dụ: mỗi cửa sổ năm phút cần chuỗi danh sách sự kiện PAID cho một khách:

```text
Window [10:00,10:05), customer=c-01:
  events e-01, e-02
  display = "[e-01, e-02]"
```

Nếu một event đến muộn làm cập nhật cửa sổ thành `[e-01, e-02, e-08]`, hệ cần quyết định:
- Chỉ xuất bản kết quả **cuối cùng** sau allowed lateness?
- Hay xuất **nhiều version** của cùng window và dùng upsert?
- Nếu dùng changelog, mỗi lần phát là **absolute snapshot** hay **delta**?
- Khi source replay e-02, có idempotency key để không đưa e-02 vào danh sách lần nữa không?
- Khi state window hết TTL, event cũ có thể được phát lại trong replay horizon không?

### Chuỗi report không phải khóa effect

```text
key = (customerId, windowStart, reportVersion)
value = "[e-01, e-02, e-08]"
```

Ghi `value` theo key/version có thể là một **absolute upsert**. Nếu sink chỉ nối thêm text bằng `append` trong mỗi retry, danh sách có thể thành `[e-01, e-02][e-01, e-02]` hoặc chứa ID trùng. Phải chốt giao thức effect.

### Checkpoint khác việc gọi collect

Java Stream terminal operation hoàn thành không có nghĩa broker đã ACK hoặc sink đã commit. Khi worker crash sau sink commit nhưng trước ACK, source có thể phát lại. Collector sẽ tính lại đúng một String trong RAM, nhưng để tránh nhân đôi ở sink cần idempotent write/transaction theo business key.

### Window/event time khác execution time

Một event có `eventTime=10:04` hoàn tất enrichment lúc 10:08 vẫn thuộc cửa sổ `[10:00,10:05)` theo event-time tumbling 5 phút. Đừng đưa nó vào cửa sổ 10:05–10:10 chỉ vì thời điểm format `Instant.now()` là 10:08.

## 23. Phân tán: nối partial theo thứ tự toàn cục

Khi dữ liệu được partition trên nhiều worker, kết quả được ghép đúng cần biết **thứ tự toàn cục** hoặc chấp nhận rằng thứ tự không quan trọng.

Ví dụ output định sắp theo `eventId`:

```text
Worker A: e-01, e-04
Worker B: e-02, e-03

Nối "A rồi B" → e-01,e-04,e-02,e-03 (SAI thứ tự sort).
Sort toàn cục → e-01,e-02,e-03,e-04 (ĐÚNG).
```

**Không** chỉ đưa mỗi partition qua `Collectors.joining(",")` rồi nối các string theo thứ tự worker hoàn tất. Completion order không phải key order.

### Có ba chiến lược cơ bản

1. **Global sort + single writer** cho output nhỏ/vừa, muốn canonical order tuyệt đối.
2. **Range partition theo key + local sort**, rồi nối các partition theo range metadata và xác nhận không overlap/gap.
3. **Partitioned output files + manifest** giữ nhiều file theo thứ tự key/range, để reader đọc nhất quán mà không cần tạo một String khổng lồ.

Phương án phù hợp phụ thuộc volume, latency và consumer. Với output lớn, chọn manifest/chunks có checksum thường an toàn hơn collect một chuỗi duy nhất.

### Cùng sự kiện ở hai partition

Nếu một eventId xuất hiện ở hai partition do rerouting/replay, cả hai String ID có thể chứa `e-01`. `joining` không loại trùng. Thậm chí `distinct()` chạy **riêng trên từng partition** cũng không giải quyết duplicate xuyên partition. Cần dedup theo global business key hoặc sink idempotency.

### Ordering theo business revision

Với CDC, một payment có revision 1, 2 và 3. Nếu report là lịch sử thay đổi, string có thể cần thứ tự revision; nếu report là trạng thái hiện hành, cần chọn revision hợp lệ cuối và áp retract/add. Không được lấy thứ tự các task hoàn thành để suy revision mới nhất.

## 24. Bảo mật, observability và giới hạn độ dài log

Một chuỗi ghép ID có thể hữu ích trong log:

```java
String sampleIds = source.stream()
    .map(Payment::eventId)
    .sorted()
    .limit(10)
    .collect(Collectors.joining(", ", "ids=[", "]"));
```

Nhưng các vấn đề cần xử lý:

- **PII/secrets:** không nối email, phone, access token, thẻ thanh toán hoặc raw HTTP body vào log thường. Chỉ dùng ID đã được phép xuất và có phân quyền.
- **Độ dài:** `joining` có thể tạo log hàng MB làm nghẽn pipeline hoặc tăng chi phí lưu trữ. Giới hạn số mục, số byte và tần suất.
- **Dấu phân cách trong dữ liệu:** nếu ID do người dùng kiểm soát có newline/quote, cần escape theo structured logging; không cho một ID chèn thêm dòng log giả.
- **Thứ tự:** `sorted().limit(10)` có nghĩa “10 ID nhỏ nhất theo comparator”, không phải “10 payment mới nhất”. Dùng sort đúng mục đích.
- **Cắt ngắn:** nếu chỉ hiển thị 10 trong 10.000 bản ghi, ghi rõ `sampled=10,total=10000,truncated=true`; không giả làm danh sách đầy đủ.
- **Metric labels:** không gắn toàn bộ chuỗi joined IDs làm label time-series; cardinality bùng nổ. Metric nên dùng stage, error code, version và trạng thái có số biến thể thấp.

### Log hiện thị không thay audit trail

Chuỗi `"e-01, e-02, e-03"` hữu ích để quan sát nhưng không thay thế provenance gồm `sourceVersion`, `partition/offset`, `ruleVersion`, `jobId` và bản ghi lỗi có thể truy vết. Khi cần tái hiện chính xác, lưu metadata cấu trúc và dữ liệu nguồn bất biến.

## 25. Lỗi và các ranh giới cần khôi phục

Một chuỗi output có thể hỏng do:
- Thất bại parse/validation trước khi nối.
- Mapper ném exception khi format tiền/thời gian.
- Source Iterator/File Stream ném I/O giữa lượt duyệt.
- Thứ tự không cố định hoặc thay đổi reference data.
- Ghi file chỉ được một phần thì worker chết.
- Sink nhận file xong nhưng response timeout nên client không biết commit thành công.
- Một attempt khác đã publish cùng reportVersion.

### Chọn phản ứng theo loại lỗi

| Tình huống | Hướng xử lý |
|---|---|
| Amount không parse được | Error record + quarantine/fail theo quality policy |
| CustomerId rỗng | Reject; không ghi literal `"null"` như một customer |
| Field chứa dấu phẩy/quote | Escape theo định dạng; **không** xem là lỗi dữ liệu |
| CSV chứa newline hợp lệ | Quote đúng, parser phải hỗ trợ record nhiều dòng vật lý |
| JSON chứa quote/backslash | Dùng JSON serializer chuẩn |
| API lookup timeout | Retry có budget/backoff; không âm thầm tạo field rỗng |
| OutOfMemory khi joining khổng lồ | Đổi sang streaming writer/chunks/bounded state, điều tra size |
| File staging ghi dở | Đánh dấu attempt thất bại, không publish |
| Sink commit response mất | Kiểm tra trạng thái hoặc retry cùng idempotency key |
| Quy tắc format version đổi | Tạo report version mới, giữ lịch sử đối chiếu |
| Duplicate input event | Dedup/conflict policy theo business ID trước tính toán |

### Đừng bắt Exception rồi coi như chuỗi rỗng

```java
// KHÔNG ĐÚNG trong báo cáo cần đầy đủ:
try {
    return rows.stream().map(this::format).collect(
        Collectors.joining(","));
} catch (Exception ignored) {
    return "";
}
```

Đây là pseudocode: `rows`, `format` cần khai báo trong class tương ứng. Nếu một payment lỗi làm toàn Stream thất bại, trả `""` khiến downstream tưởng “không có payment”, che sự cố chất lượng dữ liệu. Hãy phân loại lỗi và công bố status `FAILED/PARTIAL` minh bạch, không trộn empty data với processing failure.

## 26. Ma trận kiểm thử Collectors.joining và định dạng

| Ca | Input/điều kiện | Kỳ vọng |
|---|---|---|
| Rỗng không wrapper | `Stream.empty()` | `joining()` và `joining(",")` trả `""` |
| Rỗng có wrapper | `joining(", ","[","]")` | `"[]"` |
| Một phần tử | `["a"]` | `"[a]"`, không thêm delimiter thừa |
| Hai phần tử | `["a","b"]` | `"[a,b]"` khi delimiter là `","` |
| Prefix/suffix phức tạp | `(" | ","BEGIN:"," END")` | Chỉ bao toàn bộ chuỗi một lần |
| String.join tương đương | `["e-01","e-02"]` | Giống `joining(delimiter)` với cùng input |
| StringJoiner.setEmptyValue | Không add rồi add một item | Empty sentinel chỉ dùng khi rỗng |
| Null element | Stream có `null` | Áp null policy trước; không coi literal `"null"` là ID |
| Ký tự delimiter trong value | `"a,b"` | Nếu dùng CSV phải quote, không tách giả |
| Dấu nháy kép | `a"b` | CSV thành `"a""b"` |
| CR/LF trong field | Multiline value | CSV quote đúng, parser nhận một record |
| Header cố định | Thứ tự 4 cột | Đúng `event_id,customer_id,amount_usd,event_time` |
| Newline cuối | CSV with `"\r\n"` suffix | Có đúng một CRLF cuối |
| Locale | JVM locale khác nhau | Machine export vẫn dùng decimal dot/UTC |
| Unicode NFC/NFD | Hai biểu diễn cùng chữ | Chính sách normalization rõ, checksum theo byte canonical |
| HashMap unordered | Nhiều keys | Không assert thứ tự ngẫu nhiên |
| TreeMap ordered | Các customer c-01,c-02,c-03 | Output thứ tự tăng theo comparator |
| Input đảo thứ tự | Cùng payment snapshot | Sort canonical cho cùng report string |
| Duplicate e-01 | Same eventId delivered twice | Không coi `joining` là dedup; xử lý trước |
| Same eventId khác payload | Conflict | Fail/kiểm chứng revision, không lấy bừa |
| PENDING | Amount lớn 999.00 | Không góp vào `SUM/COUNT` PAID |
| Java mẫu | 7 input, 6 PAID | Tổng 185.50, per-key 120.50/45/20 |
| CSV formula-like value | `=1+1` | Consumer-specific policy; quoting không đủ |
| JSON special characters | Backslash/quote | Dùng serializer, không nối literal bằng tay |
| SQL values | ID chứa quote | Prepared statement, không nối SQL |
| Stream có I/O | Lỗi file giữa terminal | Không publish staging dở dang |
| Toàn output lớn | Hàng triệu rows | Có giới hạn bộ nhớ hoặc writer theo stream |
| Parallel ordered source | List có encounter order | Kết quả final theo order, không suy callback order |
| Distributed ranges | Local sorted nhưng overlap | Không publish nếu coverage/range sai |
| Crash sau sink commit trước ACK | Source replay | Idempotent effect; không nhân đôi file/report |
| Report chưa đủ chunk | Một worker fail | Không chuyển `CURRENT` sang version thiếu |
| Truncated log | Chỉ 10/10000 IDs | Có flag truncated và total count |
| Event-time window late | Window đã published | Versioned correction hoặc policy late event |

### Ba lớp kiểm thử

**Unit test:** kiểm đúng ký tự delimiter/prefix/suffix, empty, null, escaping, encoding, CRLF, thứ tự, định dạng tiền và thời gian.

**Property/metamorphic test:** sinh các chuỗi bất kỳ có comma/quote/CRLF rồi encode thành CSV cell, parse lại bằng parser tuân thủ hợp đồng và chứng minh round-trip; đổi thứ tự input trước sort phải cho cùng output canonical nếu ID unique.

**Integration test:** ghi staging, crash/fail/retry, verify checksum/manifest/source coverage, chỉ publish bản đầy đủ; đối chiếu `SUM/COUNT` theo group với ledger/source oracle.

## 27. Quy trình lựa chọn định dạng và joining

1. **Xác định người đọc:** con người, CSV parser, dashboard, JSON API hay file báo cáo.
2. **Chốt schema field:** tên và thứ tự cột, kiểu, null/empty, version.
3. **Chốt miền dữ liệu:** một danh sách ID, một record, một group, một batch hay một cửa sổ thời gian.
4. **Validate nguồn:** parse, normalize, uniqueness/version, rule quality trước format.
5. **Chọn thứ tự:** source order, eventTime order hay canonical key order.
6. **Format từng field:** `BigDecimal`, UTC timestamp, enum, Unicode theo contract.
7. **Escape theo đích:** CSV/JSON/XML/URL/SQL đều có quy tắc khác; SQL dùng bound parameters.
8. **Nối đúng tầng:** `joining(delimiter)` cho một danh sách, `joining(delimiter,prefix,suffix)` khi có wrapper; group dùng `mapping(...,joining)`.
9. **Xử lý rỗng/minh bạch:** empty output không tự chứng minh toàn bộ input đã đọc.
10. **Kiểm soát memory:** giới hạn size output; dùng writer/chunk nếu quá lớn.
11. **Đối soát:** số bản ghi PAID, group count, SUM, số hàng output, checksum và source coverage.
12. **Công bố an toàn:** staging/manifest/checkpoint/idempotent commit; không append trùng khi retry.
13. **Bảo vệ dữ liệu:** không log PII/secret, chống CSV formula injection theo consumer, hạn chế length.
14. **Kiểm thử thực tế:** Unicode, CRLF, quote, null, order, retry, partial write, parallel và distributed skew.

### Checklist trước khi gọi `collect(joining)`

| Câu hỏi | Câu trả lời phải rõ |
|---|---|
| Tập dữ liệu đã hữu hạn chưa? | Có ranh giới batch/window hoặc giới hạn output |
| Thứ tự có xác định không? | Comparator hoặc encounter order đã được cam kết |
| Giá trị đã là text có schema chưa? | Có formatter riêng, không lệ thuộc `toString()` tùy tiện |
| Delimiter có thể xuất hiện trong value không? | Có escaping/serializer đúng |
| Null có hợp lệ không? | Chính sách reject/sentinel rõ |
| Prefix/suffix có đúng khi rỗng không? | Có kiểm thử `Stream.empty()` |
| CSV có công thức hoặc dữ liệu nhạy cảm không? | Có chính sách import spreadsheet và bảo mật |
| Có cần giữ mọi duplicate không? | Có business identity/revision policy |
| Có cần output lớn trong RAM không? | Nếu không, dùng writer/chunk |
| Có thể retry sau crash không? | Sink idempotent hoặc report version/manifest |
| Có bằng chứng completeness không? | Source coverage, `SUM/COUNT` và checksum |
## 28. Bài tập vận dụng

**Bài 1 — Ba overload.** Cho `List.of("a", "b", "c")`. Viết `joining()`, `joining(" | ")` và `joining(" | ", "(", ")")`, xác định chính xác từng chuỗi. Lặp lại với danh sách rỗng và danh sách một phần tử. Giải thích vì sao delimiter không xuất hiện khi chỉ có một phần tử.

**Bài 2 — Prefix/suffix chứa newline.** Với `Stream.empty()`, thử `joining("\n", "BEGIN\n", "\nEND")`. Đếm số ký tự newline và giải thích vì sao kết quả rỗng vẫn chứa wrapper. Thiết kế một policy để output rỗng chỉ có dòng `NO_DATA`, nhưng báo lỗi nếu nguồn thất bại thay vì coi đó là empty data.

**Bài 3 — Định dạng kiểu dữ liệu trước joining.** Cho `List<BigDecimal>` gồm `100.00`, `20.50` và `0.00`. Viết formatter kiểm scale 2, `toPlainString()`, nối bằng `"; "` rồi thử `String.format` với hai locale khác nhau. Đâu là format ổn định cho máy đọc và vì sao?

**Bài 4 — groupingBy với downstream joining.** Chạy `JoiningReportExample`, thêm khách c-04 chỉ có event PENDING. So sánh hai collector: upstream `filter(PAID) → groupingBy(mapping(joining))` và `groupingBy(filtering(PAID,mapping(joining)))`. Kết quả nào chứa c-04 với `"[]"` và kết quả nào không có key c-04?

**Bài 5 — Thay đổi thứ tự nguồn.** Đảo thứ tự bảy Payment ở mục 9 mà không đổi giá trị. Giải thích vì sao chuỗi `REPORT{...}` vẫn giữ nguyên nhờ comparator, nhưng nếu bỏ `sorted` thì danh sách ID của từng khách có thể đổi. Đừng chỉ so tổng tiền; so toàn chuỗi và `SUM/COUNT` theo key.

**Bài 6 — CSV escape.** Xây bảng gồm ba field `"Nguyen, An"`, `"He said \"OK\""` và một mô tả có newline. Dùng `csvCell` rồi `String.join(",", ...)`. Ghi chính xác output và kiểm bằng CSV parser chuẩn có thể parse lại giá trị nguồn. Tại sao `split(",")` không đủ?

**Bài 7 — Formula injection.** Một trường có giá trị `"=1+1"`. CSV quoting cơ bản có thể cho output syntactically valid; tại sao điều đó chưa đảm bảo an toàn khi mở bằng Excel/Sheets? Đề xuất chính sách riêng cho “CSV máy đọc” và “file phục vụ người dùng bảng tính”, nêu rủi ro thay đổi dữ liệu khi thêm prefix trung hòa.

**Bài 8 — JSON/SQL không phải joining.** Giả sử ID có quote, backslash và dấu phẩy. Hãy chỉ ra lỗi khi tạo JSON array bằng `joining("\",\"", "[\"", "\"]")` hoặc tạo `WHERE IN (...)` bằng nối chuỗi. Chọn serializer và prepared statements phù hợp thay thế.

**Bài 9 — Null và source quality.** Thêm Payment có `customerId=null`. So trường hợp validate fail với trường hợp `Objects.toString(null, "")` rồi join. Tại sao việc tạo customer name rỗng có thể làm mất bằng chứng lỗi schema? Viết mã lỗi và source locator cần ghi vào quarantine.

**Bài 10 — Dữ liệu trùng và correction.** Một nguồn phát hai lần `e-01` với cùng payload; một bản khác giữ `eventId=e-01` nhưng amount đổi 100.00 thành 900.00. Dùng `distinct` trên full record, `Map<eventId,Payment>` có conflict check và ledger idempotent; phân tích cách nào nhận ra xung đột và vì sao `joining` tự nó không dedup.

**Bài 11 — Batch lớn.** Một báo cáo có 2 triệu CSV rows. So `collect(joining("\r\n"))` tạo một String lớn với cách ghi từng dòng qua `BufferedWriter` tới staging. Thiết kế checksum, row count, manifest, quyền publish và cách khôi phục nếu worker chết sau 1,5 triệu hàng.

**Bài 12 — Ghép partial phân tán.** Worker A trả `e-01,e-04`, worker B trả `e-02,e-03`; cả hai đã sort cục bộ. Tại sao nối `A+","+B` không bảo đảm global sort? Thiết kế range partition hoặc merge theo key; xác minh coverage/gap/overlap và duplicate khi attempt retry.

**Bài 13 — Streaming window.** Một tumbling window theo event time đã xuất `[e-01, e-02]`; sau đó event muộn e-08 tới hợp lệ theo allowed lateness. Thiết kế output tuyệt đối version 2 `[e-01, e-02, e-08]` và idempotent sink theo `(customerId,windowStart,reportVersion)`. Phân biệt thay thế cả chuỗi với append một delta text và tác động của replay.

**Bài 14 — Kiểm chứng xuyên suốt.** Mở rộng demo Java 17 thành pipeline:
`read → validate → dedup → filter → groupBy → format → CSV writer → publish`. Định nghĩa source snapshot/version, ruleVersion, schema CSV, comparator, ký tự escape, null policy, số liệu `SUM/COUNT`, checksum và kết quả khi lỗi xảy ra ở: trước write, giữa write staging, sau sink commit trước ACK. Dựng ma trận test để không bao giờ phát hành bản báo cáo nửa vời.

### Ghi nhớ

**`Collectors.joining` là công cụ nối các giá trị `CharSequence` theo một định dạng có delimiter, prefix và suffix rõ ràng; nó không tự format kiểu dữ liệu, escape CSV/JSON, sort, dedup hoặc bảo đảm output đã được commit an toàn.** Trước khi join, hãy chốt nguồn/khóa/thứ tự/kiểu tiền-thời gian, kiểm tra null và business identity; nếu dữ liệu xuất là CSV, encode từng field trước khi nối cột và hàng. Với `DATA_PROCESSING`, một chuỗi đẹp chỉ là **biểu diễn** của dữ liệu đã xử lý: tính đúng còn phải được chứng minh bằng coverage, `SUM/COUNT` theo khóa, version/manifest, kiểm soát bộ nhớ và giao thức replay/ACK/publish để không mất hoặc nhân đôi hiệu lực khi batch, streaming hay xử lý phân tán.
