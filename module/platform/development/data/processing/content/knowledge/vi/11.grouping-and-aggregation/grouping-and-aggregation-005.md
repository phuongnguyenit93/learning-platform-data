# Phân biệt số lượng bản ghi với số giá trị khác nhau

Trong một pipeline dữ liệu, câu hỏi “có bao nhiêu?” có thể chỉ **số hàng đã đọc**, **số giá trị khác nhau của một trường**, **số thực thể**, hoặc **số sự kiện nghiệp vụ thực sự**. Bốn kết quả ấy không nhất thiết bằng nhau. Chẳng hạn, một khách hàng mua nhiều lần tạo nhiều giao dịch; một sự kiện gửi lại tạo thêm lượt nhận; hai giao dịch độc lập vẫn có thể có cùng số tiền. Nếu dùng sai cách đếm, báo cáo lượng khách, doanh thu, tỷ lệ chuyển đổi và cảnh báo vận hành đều có thể sai.

Trong chương **Nhóm và tổng hợp** của module **DATA_PROCESSING**, bài học này hướng dẫn xác định chính xác đơn vị được đếm, phân biệt `COUNT(*)` với `COUNT(DISTINCT ...)`, triển khai bằng Java Collections/Stream API, kiểm soát `null` và quy tắc so sánh, sau đó mở rộng sang batch, streaming, cửa sổ thời gian và xử lý phân tán.

## 1. Một từ “đếm” có thể chỉ nhiều đại lượng

Trước khi viết `count()`, cần xác định **đối tượng thống kê** và **miền dữ liệu**.

| Câu hỏi nghiệp vụ | Đơn vị được đếm | Cách nghĩ đúng |
|---|---|---|
| Hôm nay pipeline nhận bao nhiêu dòng? | Lượt đọc hoặc dòng đầu vào | Đếm bản ghi vật lý, kể cả bản gửi lại nếu chưa khử trùng |
| Có bao nhiêu sự kiện thanh toán duy nhất? | Khóa định danh sự kiện | Đếm cặp `(sourceId,eventId)` theo hợp đồng nguồn |
| Có bao nhiêu khách hàng phát sinh giao dịch? | Khóa khách hàng đã chuẩn hóa | Đếm các `customerId` khác nhau trong phạm vi phân tích |
| Có bao nhiêu kênh bán hàng được sử dụng? | Giá trị `channel` hợp lệ khác nhau | Đếm tập giá trị kênh, không đếm số dòng |
| Một khách hàng tạo bao nhiêu đơn? | Sự kiện đơn hợp lệ thuộc khách | Nhóm theo khách, đếm ID đơn/sự kiện theo đúng phạm vi |
| Có bao nhiêu cặp khách hàng–ngày giao dịch? | Cặp `(customerId,businessDate)` | Distinct theo **bộ khóa**, không theo từng trường độc lập |

Hai khái niệm nền tảng:

- **Số lượng bản ghi (*row count*)**: kích thước của tập hoặc dãy bản ghi ở một ranh giới được chỉ rõ. Nếu bản ghi bị đọc lại hai lần, có thể có hai phần tử trong dãy.
- **Số giá trị khác nhau (*distinct cardinality*)**: số phần tử của **tập giá trị duy nhất** theo một phép so sánh đã định nghĩa. Chỉ những trường được chọn làm khóa distinct mới quyết định hai giá trị có trùng hay không.

Với dãy bản ghi `R` và hàm tạo khóa `k(r)`, nếu bỏ các khóa không hợp lệ/thiếu theo chính sách:

\[
\text{rowCount}(R) = |R|,\qquad
\text{distinctCount}_k(R)=\left|\{k(r)\mid r\in R,\;k(r)\text{ hợp lệ}\}\right|.
\]

Nếu mỗi bản ghi cung cấp không quá một khóa, `distinctCount` không lớn hơn số bản ghi hợp lệ; dấu bằng chỉ xảy ra khi mọi khóa hợp lệ đều khác nhau. Tuy nhiên **“khác nhau” là một quan hệ có hợp đồng**, không đơn thuần là việc hai chuỗi ký tự nhìn khác.

## 2. Bộ dữ liệu ví dụ: 7 lượt nhận nhưng chỉ 6 sự kiện

Giả sử một nguồn thanh toán gửi các dòng sau. `amountCents` là số cent của đồng USD đã chuẩn hóa. `receivedRow` chỉ là ID của **lượt nhận**; `eventId` là ID của sự kiện mà producer cam kết giữ nguyên khi gửi lại. `channel` có thể không được cung cấp, được biểu diễn bằng `null`.

| receivedRow | sourceId | eventId | customerId | channel | amountCents | Giải thích |
|---|---|---|---|---|---:|---|
| r1 | GW | e01 | KH01 | WEB | 1000 | Sự kiện thứ nhất |
| r2 | GW | e02 | KH01 | WEB | 1200 | Sự kiện thứ hai |
| r3 | GW | e02 | KH01 | WEB | 1200 | **Gửi lại e02**, không phải thanh toán mới |
| r4 | GW | e03 | KH02 | APP | 2000 | Sự kiện khác |
| r5 | GW | e04 | KH02 | *null* | 2500 | Kênh chưa xác định |
| r6 | GW | e05 | KH03 | WEB | 700 | Sự kiện khác |
| r7 | GW | e06 | KH03 | WEB | 600 | Sự kiện khác |

Từ bảng này:

| Đại lượng | Kết quả | Lý do |
|---|---:|---|
| Tổng số dòng đã nhận | **7** | Có r1 đến r7 |
| Số dòng có `channel` khác `null` | **6** | Chỉ r5 thiếu kênh |
| Số giá trị `channel` khác nhau, không tính `null` | **2** | `WEB` và `APP` |
| Số khách hàng khác nhau | **3** | `KH01`, `KH02`, `KH03` |
| Số sự kiện khác nhau theo `(sourceId,eventId)` | **6** | e02 xuất hiện hai lần nhưng cùng sự kiện |
| Tổng tiền cộng thẳng trên bảy lượt nhận | **9200 cent** | Bao gồm 1200 cent của r3 lần thứ hai |
| Tổng tiền sau khử trùng sự kiện e02 | **8000 cent** | Không cộng lại bản gửi lại r3 |

**Cảnh báo:** `COUNT(DISTINCT customerId) = 3` không cho biết có bao nhiêu giao dịch thanh toán. Ngược lại, `COUNT(*) = 7` trong dữ liệu nhận chưa phản ánh số giao dịch thật vì có một sự kiện gửi lại. Một người có thể có nhiều sự kiện khác nhau, còn một sự kiện có thể được giao nhiều lần.

## 3. SQL: ba biểu thức COUNT có ba ý nghĩa khác nhau

Giả sử bảng `payment_deliveries` có cột tương ứng dữ liệu mẫu:

```sql
SELECT
    COUNT(*)                    AS received_rows,
    COUNT(channel)              AS rows_with_channel,
    COUNT(DISTINCT channel)     AS distinct_channels,
    COUNT(DISTINCT customer_id) AS distinct_customers,
    COUNT(DISTINCT event_id)    AS distinct_event_ids
FROM payment_deliveries;
```

Với bảng mẫu, kết quả lần lượt là `7, 6, 2, 3, 6`.

Sự khác biệt cần nhớ:

- `COUNT(*)` đếm **mọi hàng** trong kết quả của `FROM / WHERE`, kể cả khi một hay nhiều cột là `NULL`.
- `COUNT(channel)` chỉ đếm hàng có giá trị `channel` **không phải `NULL`**; các giá trị chuỗi rỗng vẫn được đếm nếu DB lưu chúng dưới dạng chuỗi rỗng và hợp đồng cho phép.
- `COUNT(DISTINCT channel)` đếm **số giá trị không NULL khác nhau** của `channel` theo quy tắc so sánh/collation của cơ sở dữ liệu.

Trong mẫu, toàn bộ `eventId` được giả định duy nhất **trong source GW**. Nếu bảng gộp nhiều nguồn mà `eventId` chỉ duy nhất trong từng nguồn, `COUNT(DISTINCT event_id)` có thể **đếm thiếu** khi hai nguồn tình cờ dùng cùng ID. Cần đếm theo cặp khóa:

```sql
SELECT COUNT(*) AS unique_source_events
FROM (
    SELECT DISTINCT source_id, event_id
    FROM payment_deliveries
    WHERE source_id IS NOT NULL AND event_id IS NOT NULL
) AS event_keys;
```

Đây là cú pháp SQL chung cho việc đếm số bộ khóa sau `DISTINCT`. Một số hệ quản trị hỗ trợ cú pháp đặc thù như `COUNT(DISTINCT a, b)`, nhưng ý nghĩa khi có `NULL` và khả năng hỗ trợ khác nhau giữa các hệ; không nên tự suy luận rằng cú pháp đa cột luôn tương đương trên mọi DB. Ở đây khóa thiếu được **loại khỏi thống kê hợp lệ** bằng `WHERE` và nên báo sang nhóm dữ liệu lỗi.

### DISTINCT không tự khử trùng sự kiện nghiệp vụ

```sql
SELECT COUNT(DISTINCT amount_cents)
FROM payment_deliveries;
```

Biểu thức này trả **6** vì các giá trị `1000, 1200, 2000, 2500, 700, 600` khác nhau, nhưng đó là số **mức tiền khác nhau**, không phải số giao dịch. Nếu có hai giao dịch độc lập cùng `1200 cent`, kết quả distinct theo tiền vẫn chỉ đếm giá trị `1200` một lần. Tương tự, `SELECT DISTINCT *` có thể không loại được lần giao lại khi metadata như `received_at` hay `delivery_attempt` khác nhau.

## 4. Java 17: tách row count khỏi distinct count

Trong Java Collections/Stream API, một bản ghi có cấu trúc rõ giúp người đọc biết trường nào đang được đếm. Ví dụ này dùng `record` với dữ liệu **đã qua decode/normalize**, còn `channel = null` là trường hợp thiếu được phép để minh họa sự khác nhau giữa các cách đếm.

```java
import java.util.List;

record PaymentRow(
    String receivedRow,
    String sourceId,
    String eventId,
    String customerId,
    String channel,
    long amountCents
) {}

record EventKey(String sourceId, String eventId) {}

class SampleRows {
    static List<PaymentRow> rows() {
        return List.of(
            new PaymentRow("r1", "GW", "e01", "KH01", "WEB", 1000),
            new PaymentRow("r2", "GW", "e02", "KH01", "WEB", 1200),
            new PaymentRow("r3", "GW", "e02", "KH01", "WEB", 1200),
            new PaymentRow("r4", "GW", "e03", "KH02", "APP", 2000),
            new PaymentRow("r5", "GW", "e04", "KH02", null, 2500),
            new PaymentRow("r6", "GW", "e05", "KH03", "WEB", 700),
            new PaymentRow("r7", "GW", "e06", "KH03", "WEB", 600)
        );
    }
}
```

Đếm số bản ghi:

```java
List<PaymentRow> rows = SampleRows.rows();

long receivedRows = rows.stream().count(); // 7
// Với List có sẵn, rows.size() cũng trả 7 (kiểu int).
```

Đếm giá trị **không null** hoặc **khác nhau**:

```java
import java.util.Objects;

long rowsWithChannel = rows.stream()
    .map(PaymentRow::channel)
    .filter(Objects::nonNull)
    .count();                       // 6

long distinctChannels = rows.stream()
    .map(PaymentRow::channel)
    .filter(Objects::nonNull)
    .distinct()
    .count();                       // 2

long distinctCustomers = rows.stream()
    .map(PaymentRow::customerId)
    .filter(Objects::nonNull)
    .distinct()
    .count();                       // 3

long distinctEventKeys = rows.stream()
    .map(r -> new EventKey(r.sourceId(), r.eventId()))
    .distinct()
    .count();                       // 6
```

**Đọc kỹ thứ tự các phép toán:** `map(PaymentRow::channel)` chiếu từng bản ghi thành một giá trị kênh; `filter(Objects::nonNull)` bỏ giá trị không xác định; `distinct()` chỉ giữ một lần mỗi giá trị khác nhau; `count()` đếm các giá trị còn lại.

`Stream.distinct()` dùng `equals/hashCode` (đối với stream đối tượng) để xác định giá trị khác nhau. Java `distinct()` **có thể giữ một `null`** như một giá trị riêng; vì vậy khi muốn mô phỏng `COUNT(DISTINCT channel)` trong SQL, phải lọc `null` trước `distinct()`, như ví dụ. Dòng `rows.stream().map(PaymentRow::channel).distinct().count()` sẽ cho **3** trên mẫu vì đếm `WEB`, `APP` và một `null`.

**Đếm khách hàng không đồng nghĩa đếm sự kiện.** `distinctCustomers` bằng 3, còn `distinctEventKeys` bằng 6. Các kết quả đều đúng đối với **đơn vị mà mỗi phép chọn làm khóa**.

## 5. “Khác nhau” phụ thuộc hợp đồng về so sánh và chuẩn hóa

Hai giá trị nhìn tương đương với người đọc có thể khác nhau đối với `equals` của Java, hoặc được DB so sánh theo collation khác.

| Giá trị A | Giá trị B | Có thể cùng nghĩa? | Quy tắc cần khai báo |
|---|---|---|---|
| `"KH01"` | `" kh01 "` | Có, **nếu** ID không phân biệt hoa/thường và cho phép bỏ khoảng trắng | Chuẩn hóa ID trước distinct |
| `"Web"` | `"WEB"` | Có, nếu kênh là enum không phân biệt chữ hoa | Mapping về enum/giá trị chuẩn |
| `"1.0"` | `"1.00"` | Cùng số lượng theo quy tắc số học | Parse về số/đơn vị chuẩn |
| `1000 ms` | `1 s` | Cùng khoảng thời gian | Quy đổi đơn vị |
| `"2026-11-29T09:00+07:00"` | `"2026-11-29T02:00Z"` | Cùng thời điểm | Parse thành `Instant` |
| `null` | `""` | **Không mặc định** cùng nghĩa | Tách thiếu dữ liệu và chuỗi rỗng |

Ví dụ chuẩn hóa mã khách hàng **chỉ khi hợp đồng nguồn cho phép**:

```java
import java.util.Locale;
import java.util.Objects;

long normalizedDistinctCustomers = rows.stream()
    .map(PaymentRow::customerId)
    .filter(Objects::nonNull)
    .map(String::strip)
    .filter(id -> !id.isEmpty())
    .map(id -> id.toUpperCase(Locale.ROOT))
    .distinct()
    .count();
```

Không được tự viết hoa hoặc bỏ dấu đối với mọi tên người hay mọi mã kỹ thuật: `"ab"` và `"AB"` có thể định danh hai thực thể khác nhau trong hệ thống phân biệt chữ hoa. Chính sách phải xuất phát từ **hợp đồng định danh**. Nếu một hệ thống có namespace theo tenant, khóa đếm thường phải gồm `(tenantId, customerId)`, tránh gộp nhầm ID giữa các tenant.

### Bẫy số thập phân với `BigDecimal`

Java có sự khác nhau giữa so bằng `equals` và so giá trị bằng `compareTo`:

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

boolean sameByEquals = a.equals(b);            // false
boolean sameNumericValue = a.compareTo(b) == 0; // true
```

`HashSet` và `Stream.distinct()` dựa vào `equals/hashCode`, nên nếu trực tiếp distinct `BigDecimal` thì `1.0` và `1.00` có thể được đếm là **hai giá trị** vì khác `scale`. Nếu yêu cầu đếm các **giá trị số** khác nhau, hãy thống nhất dạng số học (chẳng hạn quy đổi sang **cent nguyên** trong nghiệp vụ tiền USD hai chữ số) trước khi đưa vào `Set`. Không tùy tiện dùng `stripTrailingZeros()` trên mọi dữ liệu nếu độ chính xác/thang đo của nguồn là một phần ý nghĩa nghiệp vụ.

## 6. Nhóm và đếm: hai chỉ số cho mỗi nhóm

Giả sử muốn xem mỗi kênh nhận bao nhiêu dòng và phục vụ bao nhiêu khách hàng khác nhau. Với dữ liệu có `null`, ta quyết định đưa những dòng đó vào **nhóm MISSING** để vẫn đối soát được tổng đầu vào.

`Collectors.groupingBy` không cho phép classifier trả khóa `null`. Vì vậy không đưa trực tiếp `PaymentRow::channel` vào `groupingBy` nếu channel có thể null; hãy chuẩn hóa thành một nhóm **không null** đã khai báo.

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

enum ChannelGroup { WEB, APP, MISSING }

class ChannelCounts {
    static ChannelGroup groupOf(PaymentRow row) {
        if (row.channel() == null) {
            return ChannelGroup.MISSING;
        }
        return switch (row.channel()) {
            case "WEB" -> ChannelGroup.WEB;
            case "APP" -> ChannelGroup.APP;
            default -> throw new IllegalArgumentException(
                "Unsupported channel: " + row.channel());
        };
    }

    static Map<ChannelGroup, Long> rowsByChannel(
            List<PaymentRow> rows) {
        return rows.stream().collect(Collectors.groupingBy(
            ChannelCounts::groupOf,
            Collectors.counting()
        ));
    }

    static Map<ChannelGroup, Long> customersByChannel(
            List<PaymentRow> rows) {
        return rows.stream().collect(Collectors.groupingBy(
            ChannelCounts::groupOf,
            Collectors.mapping(
                PaymentRow::customerId,
                Collectors.collectingAndThen(
                    Collectors.toSet(),
                    set -> (long) set.size()
                )
            )
        ));
    }
}
```

Kết quả:

| Nhóm kênh | Số dòng nhận | Số `customerId` khác nhau |
|---|---:|---:|
| WEB | 5 | 2 (`KH01`, `KH03`) |
| APP | 1 | 1 (`KH02`) |
| MISSING | 1 | 1 (`KH02`) |
| **Tổng theo nhóm** | **7** | **4 nếu cộng cơ học** |

**Điểm đặc biệt:** tổng số khách khác nhau trong toàn bộ bảng là **3**, không phải 4. Khách `KH02` xuất hiện ở cả nhóm APP và MISSING nên được đếm trong **hai nhóm**, nhưng chỉ là **một khách** ở cấp toàn cục.

\[
|A \cup B| = |A| + |B| - |A \cap B|.
\]

Không cộng số `distinct customers` theo vùng, sản phẩm, kênh hoặc cửa sổ để suy ra distinct toàn cục nếu một khách có thể thuộc nhiều nhóm. Muốn đếm chính xác ở cấp toàn cục, cần hợp nhất **tập khóa khách hàng** hoặc dùng một thuật toán ước lượng distinct có khả năng gộp phù hợp.

**Tiền điều kiện của `customersByChannel`:** `customerId` đã được kiểm tra không null và chuẩn hóa. Nếu không, `Collectors.toSet()` có thể chứa một `null` như một giá trị, làm sai hợp đồng “đếm khách hàng hợp lệ”; cần lọc/truyền kênh lỗi trước bước nhóm. Với dữ liệu lớn, `toSet()` giữ tất cả ID khác nhau trong bộ nhớ; sẽ có các phương án bên dưới.

## 7. Đếm sự kiện thật khác đếm lượt nhận: phải xử lý replay trước tổng hợp

Trong bảng mẫu có **7 lượt nhận nhưng 6 ID sự kiện**. Tuy nhiên, phép `distinct` theo ID mới chỉ cho biết “có 6 khóa”. Nó chưa chứng minh rằng payload của hai dòng có cùng ID **thật sự là cùng sự kiện**. Nếu một producer vô tình tái sử dụng `eventId` cho hai khoản tiền khác nhau, bỏ phần tử thứ hai sẽ che giấu lỗi.

Một bước khử trùng có thể giữ payload của lần xuất hiện đầu tiên, kiểm tra các lần có cùng khóa và báo xung đột. Với bộ dữ liệu minh họa, trường `receivedRow` thuộc metadata của **lượt nhận** nên **không** được dùng làm điều kiện so payload nghiệp vụ:

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

class UniquePayments {
    static List<PaymentRow> onePerEvent(List<PaymentRow> rows) {
        Map<EventKey, PaymentRow> first = new LinkedHashMap<>();
        for (PaymentRow row : rows) {
            if (row.sourceId() == null || row.sourceId().isBlank()
                    || row.eventId() == null || row.eventId().isBlank()
                    || row.customerId() == null || row.customerId().isBlank()
                    || row.amountCents() <= 0) {
                throw new IllegalArgumentException("Invalid payment identity");
            }

            EventKey key = new EventKey(row.sourceId(), row.eventId());
            PaymentRow old = first.putIfAbsent(key, row);
            if (old != null) {
                boolean sameBusinessPayload =
                    Objects.equals(old.customerId(), row.customerId())
                    && Objects.equals(old.channel(), row.channel())
                    && old.amountCents() == row.amountCents();

                if (!sameBusinessPayload) {
                    throw new IllegalStateException(
                        "Same event key, conflicting payload: " + key);
                }
            }
        }
        return List.copyOf(first.values());
    }
}
```

Sử dụng:

```java
List<PaymentRow> received = SampleRows.rows();
List<PaymentRow> uniqueEvents = UniquePayments.onePerEvent(received);

long receivedCount = received.size();     // 7
long eventCount = uniqueEvents.size();    // 6

long rawTotalCents = received.stream()
    .mapToLong(PaymentRow::amountCents)
    .reduce(0L, Math::addExact);          // 9200

long uniqueTotalCents = uniqueEvents.stream()
    .mapToLong(PaymentRow::amountCents)
    .reduce(0L, Math::addExact);          // 8000
```

Hàm trên phục vụ **dữ liệu hữu hạn, đã chuẩn hóa**, chưa bao gồm timestamp của sự kiện hoặc trạng thái nghiệp vụ; trong hệ thống thật, mọi trường xác định ý nghĩa bất biến của event phải được đối chiếu, ví dụ `eventTime`, `currency`, `type` và schema version. Nếu sự kiện hỗ trợ cập nhật phiên bản, cần mô hình `revision`/`sequence` đúng hợp đồng thay vì coi mọi nội dung thay đổi là lỗi.

**Quan trọng:** một sự kiện được gửi lại không đồng nghĩa hai giao dịch có **cùng payload**. Hai dòng có `eventId` khác nhau và `amountCents` bằng nhau vẫn phải được tính là hai sự kiện hợp lệ khi ID bảo đảm độc lập. Mặt khác, `distinct().count()` trên toàn bộ `PaymentRow` sẽ coi r2/r3 là **hai bản ghi khác nhau** vì `receivedRow` khác nhau.

## 8. Phân biệt các cấp COUNT khi join và lọc

Đếm ở **ranh giới nào** quyết định ý nghĩa số liệu:

```text
Source: 7 lượt nhận
  |
  +-- validate --> 7 hợp lệ
  |
  +-- deduplicate by event identity --> 6 sự kiện hợp lệ
  |
  +-- filter theo trạng thái nghiệp vụ --> X sự kiện đạt điều kiện
  |
  +-- join với danh mục/khách hàng --> có thể tạo 0, 1 hoặc N dòng mỗi event
  |
  +-- group/aggregate --> các chỉ số theo khóa
```

Nếu sau join `COUNT(*)` tăng, không nhất thiết có thêm sự kiện: một sự kiện có thể khớp **nhiều dòng tham chiếu**. Chẳng hạn:

| Bên trái | Bên phải | Hệ quả |
|---|---|---|
| 3 payment duy nhất | Mỗi payment khớp đúng 1 khách | Join ra 3 dòng |
| 3 payment duy nhất | Mỗi payment khớp 2 nhãn khách (1:N) | Join ra **6 dòng** |

`COUNT(*) = 6` sau join thứ hai là **số dòng kết quả join**, không phải sáu payment. `COUNT(DISTINCT eventKey) = 3` có thể phản ánh số payment khác nhau, nhưng không chữa được tổng tiền bị nhân đôi nếu phép `SUM(amount)` đang chạy trên sáu dòng. Cần sửa **cardinality join**, chọn bản ghi tham chiếu đúng thời điểm hoặc tổng hợp ở ranh giới phù hợp.

Tương tự, `filter` thay đổi số bản ghi trong phạm vi thống kê. Chỉ số “khách phát sinh đơn thành công” nên đếm distinct `customerId` **sau khi xác định đơn thành công**, không phải distinct khách của toàn bộ sự kiện kể cả giao dịch thất bại.

Khi báo cáo tỷ lệ, tử số và mẫu số phải thuộc **cùng phạm vi**:

```text
unique_customers_with_success / unique_customers_with_attempt
```

Không trộn `rows_with_success` ở tử số với `distinct_customers` ở mẫu số mà vẫn gọi đó là “tỷ lệ khách hàng thành công”. Một khách có thể tạo nhiều lần thử nên tỷ lệ như vậy có thể lớn hơn 100% hoặc khó diễn giải.

## 9. Đếm distinct trong batch lớn: bộ nhớ, thứ tự và dữ liệu thiếu

Với `List` nhỏ, `map(...).distinct().count()` hoặc `HashSet` đủ tiện. Nhưng **đếm distinct chính xác** thường cần lưu ít nhất các khóa đã thấy hoặc một cơ chế tương đương. Khi có hàng triệu hoặc hàng tỷ khóa, cần chủ động lựa chọn:

| Phương án | Đặc tính | Đánh đổi |
|---|---|---|
| `HashSet<Key>` trong RAM | Chính xác, đơn giản, tra cứu trung bình nhanh | Bộ nhớ tăng theo số khóa khác nhau |
| Sort theo khóa rồi đếm lần đổi khóa | Chính xác nếu sort toàn bộ và so đúng hợp đồng | Cần sort `O(n log n)`; dữ liệu lớn có thể phải external sort |
| Cơ sở dữ liệu `COUNT(DISTINCT key)` | Tận dụng engine/index/optimizer | Phụ thuộc khả năng DB và tài nguyên query |
| Phân vùng theo hash của khóa | Chia tập thành nhiều bucket, mỗi khóa vào một bucket | Phải giữ hàm hash/namespace và xử lý skew |
| HyperLogLog/ước lượng cardinality | Bộ nhớ nhỏ hơn so với tập khóa chính xác | **Kết quả xấp xỉ**, không xác định chính xác từng ID |

**Không dùng Bloom filter như bộ đếm distinct chính xác:** một Bloom filter có false positive và không tự cung cấp số khóa duy nhất chính xác; nếu loại bản ghi dựa trên “có thể đã thấy”, có thể mất sự kiện thật.

Phân vùng theo khóa `k` rồi tính distinct chính xác trong từng bucket có thể cho phép **cộng số distinct từng bucket** khi **mỗi khóa chỉ đi vào đúng một bucket**. Điều kiện này khác với việc chia theo nguồn dữ liệu hoặc thời gian, nơi cùng một khách có thể nằm ở nhiều partition và sẽ bị đếm lặp.

### Giá trị thiếu

Ba cách xử lý được dùng tùy yêu cầu:

1. **Không đếm giá trị thiếu:** mô phỏng `COUNT(DISTINCT col)` và thống kê `missing_count` riêng.
2. **Đếm nhóm “chưa xác định” như một loại giá trị:** đưa dữ liệu thiếu vào `MISSING` để phân tích chất lượng, nhưng báo rõ đây không phải khách hàng/đối tượng hợp lệ.
3. **Từ chối bản ghi thiếu khóa:** nếu `customerId` là bắt buộc cho báo cáo, đưa nó vào quarantine thay vì làm sai đếm.

Không im lặng đổi `null` thành chuỗi rỗng hoặc một ID thật. Nếu dùng sentinel `"UNKNOWN"`, phải chắc chắn đó là giá trị **được dành riêng** hoặc dùng enum/kiểu riêng để không va chạm với ID nguồn.

## 10. Xử lý phân tán: COUNT cộng được, DISTINCT không cộng tùy tiện

Số dòng có tính cộng gộp khi partition **rời nhau theo lượt nhận**:

\[
\text{rowsGlobal}=\sum_p \text{rowsInPartition}_p.
\]

Đếm distinct khác hẳn. Giả sử:

```text
Partition A: {KH01, KH02}  -> distinct = 2
Partition B: {KH02, KH03}  -> distinct = 2

Cộng 2 + 2 = 4 (sai distinct toàn cục)
Hợp nhất tập khóa: {KH01, KH02, KH03} -> distinct = 3
```

Để có kết quả **chính xác**, cần:

- Hợp nhất các tập khóa rồi đếm, hoặc
- Repartition theo **khóa distinct** để mỗi giá trị chỉ thuộc một owner/bucket và cộng số khóa duy nhất từ các bucket đó.

Nếu dùng phác thảo xấp xỉ như **HyperLogLog**, các worker có thể gộp sketch tương thích rồi ước lượng distinct toàn cục. Các sketch phải dùng cùng cách chuẩn hóa giá trị, hàm hash/seed và cấu hình/độ chính xác tương thích; không cộng số ước lượng của từng partition một cách đơn giản.

Một phép tổng `COUNT(*)` dễ phân phối vì mỗi partition giữ một bộ đếm số nguyên. **DISTINCT cần trạng thái theo khóa**, thường nhạy cảm hơn với phân phối không đều, key skew, cập nhật trễ và thời hạn lưu trữ.

### Tính xác định giữa các worker

Nếu worker A chuẩn hóa `"kh01"` thành `"KH01"` còn worker B giữ nguyên `"kh01"`, kết quả distinct khác nhau tùy chỗ dữ liệu đi qua. Cần thống nhất version của schema, quy tắc locale/Unicode, định danh nguồn, đơn vị, timezone và khóa phân vùng **trước khi group và distinct**.

Các cấu trúc mutable thông thường như `HashSet` không thread-safe nếu nhiều luồng cùng sửa. `parallelStream().distinct()` có thể hữu ích cho tập hữu hạn nhưng không tạo bộ trạng thái chia sẻ xuyên worker, không tự bảo đảm checkpoint và không thay thế một runtime phân tán.

## 11. Streaming: đếm distinct theo cửa sổ, trạng thái và thời gian

Trong nguồn liên tục, câu hỏi “đã có bao nhiêu khách hàng khác nhau?” phải gắn với **phạm vi thời gian hoặc tập dữ liệu**:

| Đại lượng | Ý nghĩa | State cần giữ |
|---|---|---|
| Distinct “từ đầu đến nay” | Số khóa duy nhất trên toàn lịch sử quan sát | Có thể tăng vô hạn theo số khóa; cần chính sách retention/approximation |
| Distinct trong 5 phút event-time | Số khóa xuất hiện ở một cửa sổ cụ thể | Tập khóa hoặc sketch **theo cửa sổ** |
| Distinct trong 24 giờ trượt | Số khóa xuất hiện ít nhất một lần trong khoảng trượt | Theo dõi cửa sổ/đóng góp, xử lý khóa rời khỏi khoảng |
| Distinct đang hoạt động | Số entity ở trạng thái active hiện tại | State entity, cập nhật và xóa; không chỉ tập ID từng xuất hiện |

Một người xuất hiện trong hai cửa sổ năm phút sẽ được đếm một lần **trong mỗi cửa sổ**, nhưng vẫn chỉ là một khách ở cấp ngày. Nếu cửa sổ trượt chồng lấn, một sự kiện còn có thể thuộc **nhiều cửa sổ**. Vì vậy cộng số distinct của từng cửa sổ không mặc nhiên ra số distinct của ngày.

### Watermark và sự kiện đến muộn

Với event-time window `[10:00, 10:05)`, thời gian dùng để phân cửa sổ phải đến từ trường sự kiện đã được chuẩn hóa, không mặc nhiên dùng giờ nhận. **Watermark** giúp runtime xác định khi nào có thể phát hoặc chốt kết quả theo chính sách; nó không chứng minh tuyệt đối rằng sẽ không còn sự kiện muộn.

Nếu một khách mới của cửa sổ cũ đến muộn, hệ thống có thể:

- Cho phép **cập nhật lại distinct count** và upsert kết quả theo khóa cửa sổ cùng revision.
- Đưa bản ghi muộn sang nhánh đối soát.
- Từ chối sau hạn trễ đã công bố, kèm số lượng và lý do.

Chọn phương án nào là một phần của hợp đồng báo cáo. Nếu sink chỉ append một tổng mới mỗi lần cửa sổ cập nhật, consumer có thể cộng nhầm các bản tổng thay thế nhau; cần định nghĩa **update/retraction/upsert** phù hợp.

### Replay và TTL

Một sự kiện phát lại có thể khiến `COUNT(*)` của lượt xử lý tăng nếu counter đếm mọi lần nhận. Nhưng distinct theo ID sự kiện chỉ nên tăng ở lần đầu **trong phạm vi state còn hiệu lực**. Nếu state khử trùng có TTL 24 giờ, replay sau một tuần có thể bị coi là mới; không thể công bố “chống trùng vĩnh viễn”.

Khi đếm distinct trong cửa sổ, cần phối hợp:

1. ID sự kiện và chính sách dedup theo nguồn;
2. Khóa distinct cần thống kê, ví dụ `customerId`;
3. Event-time window, watermark và allowed lateness;
4. State/checkpoint, thời hạn giữ khóa và logic xóa trạng thái;
5. Đầu ra cập nhật có khóa cố định và cơ chế ghi idempotent.

**Java `Stream` không tự cung cấp** checkpoint, watermark, backpressure, window state hay exactly-once end-to-end. Các phép `distinct()`/`count()` ở đây dành cho tập hữu hạn; áp dụng trên luồng vô hạn mà không có ranh giới hoàn tất sẽ không tạo được kết quả cuối hữu hạn theo cách mô tả.

## 12. Đếm xấp xỉ khi cardinality quá lớn

Khi cần thống kê số khách truy cập khác nhau trên quy mô rất lớn nhưng chấp nhận sai số, **HyperLogLog (HLL)** là một họ thuật toán ước lượng cardinality thông dụng. HLL không giữ từng ID như `HashSet` mà sử dụng một trạng thái tóm tắt dựa trên hash, cho phép gộp các trạng thái tương thích.

| Tiêu chí | Đếm chính xác với Set | Ước lượng với HLL |
|---|---|---|
| Kết quả | Chính xác theo tập khóa đầu vào và phép so sánh | Xấp xỉ; có sai số thống kê |
| Bộ nhớ | Tăng theo số khóa khác nhau | Phụ thuộc độ chính xác/cấu hình sketch |
| Có tìm lại từng ID? | Có thể, khi còn giữ set | Không |
| Phân tán | Merge tập khóa hoặc repartition theo khóa | Merge sketch tương thích |
| Phù hợp | Đối soát tiền, số sự kiện chống trùng, danh sách người cần hành động | Dashboard lượng truy cập, theo dõi xu hướng có dung sai |

HLL **không thay thế cơ chế khử trùng sự kiện**: biết “xấp xỉ 1 triệu ID khác nhau” không giúp xác định ID nào cần bị loại khỏi sink. Không dùng số ước lượng làm điều kiện duy nhất cho thanh toán, giao dịch kho hoặc quyết định đòi hỏi đếm chính xác. Nếu hiển thị số gần đúng, ghi rõ nó là **ước lượng**, kèm cấu hình và mức sai số đã được kiểm chứng cho hệ thống cụ thể.

## 13. Kiểm thử những điều rất dễ đếm nhầm

| Ca kiểm thử | Dữ liệu/tình huống | Kết quả phải đúng |
|---|---|---|
| Nhiều dòng, một khách | 3 dòng đều `KH01` | Row count = 3; distinct customer = 1 |
| Cùng event gửi lại | Hai lượt nhận cùng `(sourceId,eventId)` | 2 lượt nhận; 1 event hợp lệ nếu payload không xung đột |
| Khác event, cùng tiền | Hai ID khác nhưng cùng `amountCents` | 2 sự kiện; 1 giá trị tiền khác nhau |
| NULL | `WEB`, `APP`, `null`, `WEB` | `COUNT(*)=4`, `COUNT(channel)=3`, `COUNT(DISTINCT channel)=2` |
| Chuỗi rỗng | `""` khác `null` trong nguồn | Chỉ loại/đổi nghĩa nếu hợp đồng quy định |
| Chuẩn hóa ID | `"KH01"` và `" kh01 "` | Một hay hai khách tùy quy tắc định danh đã khai báo |
| Nhiều nguồn | Hai source dùng cùng eventId | Không gộp nếu ID scoped theo source |
| BigDecimal | `1.0` và `1.00` | Biết khác biệt giữa `equals` và `compareTo` trước distinct |
| Nhóm chồng lấn | `KH02` xuất hiện hai channel | Tổng distinct từng channel có thể lớn hơn distinct toàn cục |
| Join 1:N | Một payment khớp hai dòng tham chiếu | Row count sau join tăng; không nhân đôi số event/tổng tiền |
| Chia partition | Một khách có mặt ở hai partition | Distinct toàn cục dựa trên hợp tập, không cộng đếm cục bộ |
| Window và late event | Event đến muộn có customer mới | Cập nhật/từ chối đúng chính sách event-time |
| Replay sau TTL | Event gửi lại khi seen-state hết hạn | Không tuyên bố bảo đảm vượt thời hạn đã định |
| Nguồn cực lớn | Hàng triệu ID | Phương án state/bộ nhớ phù hợp và tính toán có thể kiểm chứng |

Có thể kiểm các con số cốt lõi trên dữ liệu mẫu bằng Java (cùng các kiểu ở trên):

```java
List<PaymentRow> rows = SampleRows.rows();
List<PaymentRow> unique = UniquePayments.onePerEvent(rows);

long customers = rows.stream()
    .map(PaymentRow::customerId)
    .distinct()
    .count();

long channels = rows.stream()
    .map(PaymentRow::channel)
    .filter(java.util.Objects::nonNull)
    .distinct()
    .count();

if (rows.size() != 7 || unique.size() != 6
        || customers != 3 || channels != 2) {
    throw new AssertionError("Wrong row/distinct count");
}

Map<ChannelGroup, Long> groupRows =
    ChannelCounts.rowsByChannel(rows);
if (groupRows.get(ChannelGroup.WEB) != 5L
        || groupRows.get(ChannelGroup.APP) != 1L
        || groupRows.get(ChannelGroup.MISSING) != 1L) {
    throw new AssertionError("Wrong group counts");
}
```

Ngoài các fixture tĩnh, hãy chạy thử với **thứ tự đầu vào bị đảo**, các cách chia lô/partition khác nhau, khóa trống, xung đột cùng event ID, dữ liệu lịch sử được replay và bản ghi muộn. Nếu kết quả distinct toàn cục phụ thuộc việc khách đi vào partition nào, quy tắc nhóm hoặc hợp nhất trạng thái đang sai.

## 14. Các chỉ số nên ghi cùng một báo cáo

Một báo cáo có thể công bố nhiều số đếm; mỗi số phải nói rõ **tên đơn vị, ranh giới và phương pháp**:

| Chỉ số | Định nghĩa gợi ý |
|---|---|
| `received_rows` | Số lượt đọc ở đầu vào, có thể gồm replay |
| `accepted_rows` | Số lượt nhận qua validation |
| `rejected_rows` | Số lượt nhận không qua validation; phân loại theo lý do |
| `unique_event_keys` | Số ID sự kiện hợp lệ sau xác minh namespace và conflict |
| `redelivery_count` | Số lượt nhận lặp của cùng sự kiện trong phạm vi dedup |
| `distinct_customers` | Số khách hàng đã chuẩn hóa khác nhau sau lọc nghiệp vụ |
| `missing_customer_count` | Số dòng thiếu khóa khách hàng, không ngầm coi là một khách |
| `distinct_channels` | Số kênh hợp lệ khác nhau, chính sách null rõ ràng |
| `distinct_customer_window` | Số khách khác nhau trong cửa sổ event-time đã khai báo |
| `approx_distinct_customers` | Ước lượng distinct bằng thuật toán/sketch phiên bản cụ thể |

Khi số đếm được dùng để tính KPI, lưu thêm **snapshot/runId**, phiên bản schema, quy tắc chuẩn hóa, nguồn, timezone/cửa sổ, bộ lọc, chính sách replay và thời hạn hoàn tất. Để theo dõi drift, có thể so `received_rows` với `unique_event_keys` hoặc `distinct_customers` theo thời gian, nhưng phải lưu ý các tỷ lệ phụ thuộc đặc tính nghiệp vụ và không tự suy ra nguồn đang lỗi.

### Câu hỏi tự kiểm tra

1. Với bảy dòng của bảng mẫu, vì sao `COUNT(*)` là 7, `COUNT(DISTINCT customerId)` là 3 còn số event là 6?
2. `COUNT(channel)` khác `COUNT(DISTINCT channel)` ra sao nếu một dòng có `NULL`?
3. Vì sao không thể dùng `COUNT(DISTINCT amountCents)` để tính số giao dịch?
4. Nếu `eventId` chỉ duy nhất trong một `sourceId`, khóa distinct sự kiện phải gồm những trường nào?
5. Tại sao tổng distinct khách theo kênh có thể bằng 4 trong khi distinct toàn cục bằng 3?
6. Vì sao một join 1:N có thể nhân đôi `COUNT(*)` và `SUM(amount)` dù số sự kiện thật không đổi?
7. `Stream.distinct()` khác `COUNT(DISTINCT col)` của SQL thế nào khi gặp `null`?
8. Vì sao `BigDecimal("1.0")` và `BigDecimal("1.00")` có thể được `HashSet` đếm thành hai giá trị?
9. Khi nhiều worker tính distinct riêng, cần làm gì thay vì cộng các kết quả cục bộ?
10. Một số đếm distinct theo cửa sổ 5 phút có thể cộng lại thành distinct một ngày không? Khi nào?
11. Khi nào có thể dùng ước lượng HyperLogLog và khi nào bắt buộc phải giữ khóa để đếm chính xác?

**Kết luận:** trước mỗi phép `count`, hãy trả lời **“đếm lượt nhận, đếm sự kiện, đếm thực thể hay đếm giá trị của trường nào?”**. `COUNT(*)` đo số hàng, `COUNT(col)` loại các giá trị `NULL` ở cột đó, còn `COUNT(DISTINCT col)` đếm số giá trị khác nhau theo quy tắc so sánh và chính sách thiếu dữ liệu. Hãy khử trùng theo **danh tính sự kiện** khi cần, chuẩn hóa khóa trước khi distinct, kiểm tra cardinality của join và hợp nhất tập khóa đúng cách giữa các partition/cửa sổ. Khi đó số liệu nhóm và tổng hợp mới có thể giải thích, đối soát và tái lập.
