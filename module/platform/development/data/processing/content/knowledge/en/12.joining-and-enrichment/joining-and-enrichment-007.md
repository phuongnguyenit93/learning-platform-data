# Làm giàu bằng bảng tham chiếu đã được chuẩn bị

> **Chương:** Ghép và làm giàu  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; xem xét batch, streaming và xử lý phân tán, bao gồm trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Một dòng giao dịch chỉ có `sku = "A-01"`, số lượng và đơn giá. Để báo cáo doanh thu theo danh mục sản phẩm, pipeline cần biết `A-01` thuộc danh mục nào. Thông tin ấy thường nằm trong **bảng tham chiếu** (*reference table*): bảng mã sản phẩm, khu vực, loại giao dịch, hệ số thuế minh họa hoặc phân hạng khách hàng.

Cách đơn giản nhưng nhiều rủi ro là tra cứu từ hệ thống ngoài mỗi khi có một giao dịch. Khi tải tăng, thời gian phản hồi biến động, dữ liệu tham chiếu thay đổi giữa hai lượt xử lý và một lỗi mạng có thể làm gián đoạn toàn bộ pipeline. Một lựa chọn khác là **chuẩn bị bảng tham chiếu trước**, kiểm tra chất lượng, xây chỉ mục tra cứu và cung cấp cho các công đoạn một phiên bản ổn định trong phạm vi được quy định.

Tuy nhiên, nạp dữ liệu vào `Map` chưa đủ để bảo đảm join đúng. Nếu khóa trùng, bản ghi không khớp, bảng tham chiếu thiếu hiệu lực theo thời gian hoặc nguồn có nhiều phiên bản, việc làm giàu vẫn có thể âm thầm thay đổi doanh thu. Bài này tập trung vào **hợp đồng chuẩn bị, tra cứu và sử dụng bảng tham chiếu** để đầu ra vừa đúng vừa giải thích và chạy lại được.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa tra cứu động từng dòng và tra cứu từ bảng tham chiếu đã chuẩn bị (*prepared lookup/reference snapshot*).
2. Thiết kế bảng tham chiếu có schema, khóa duy nhất, chính sách `null`, phiên bản, nguồn gốc và khoảng thời gian hiệu lực.
3. Tạo chỉ mục `Map<Key, Value>` trong Java, phát hiện khóa trùng sau chuẩn hóa và công bố snapshot bất biến.
4. Phân biệt `inner join`, `left join` và xử lý bản ghi không khớp; nhận ra nguy cơ nhân dòng khi một khóa có nhiều hàng tham chiếu.
5. Kết hợp làm giàu với `map`, `filter`, `groupingBy` và `reducing` trong Java Stream API mà không đánh mất dữ liệu lỗi.
6. Chọn đúng phiên bản tham chiếu theo batch, event time hoặc thời điểm có hiệu lực; không áp dữ liệu hiện tại lên lịch sử một cách tùy tiện.
7. Thiết kế kiểm chứng, metric, cache và cơ chế xử lý lỗi/backpressure cho batch, streaming, phân tán.

## 2. Bảng tham chiếu là gì và “đã được chuẩn bị” nghĩa là gì?

Một bảng tham chiếu cung cấp giá trị cần thiết để diễn giải dữ liệu đầu vào. Ví dụ:

| SKU trong sự kiện | Danh mục từ bảng tham chiếu | Thuế suất minh họa |
| --- | --- | ---: |
| A-01 | BOOK | 0.10 |
| B-02 | FOOD | 0.05 |

Nếu một giao dịch `A-01` có đơn giá 20.00 và số lượng 2, sau khi tra cứu, pipeline có thể gắn thêm danh mục `BOOK` và thuế suất minh họa `0.10`. Từ đó có thể tính tổng và nhóm theo danh mục. Các tỷ lệ ở đây **chỉ phục vụ ví dụ kỹ thuật**, không đại diện quy định thuế hiện hành.

“Chuẩn bị” nên bao gồm nhiều hơn việc đọc bảng:

| Hoạt động | Việc cần làm | Lỗi được ngăn |
| --- | --- | --- |
| **Xác định nguồn** | Chọn nguồn có thẩm quyền, ghi thời điểm trích xuất/snapshot và phiên bản | Không biết bản nào đúng khi có nhiều nguồn |
| **Kiểm tra schema** | Đủ khóa, thuộc tính cần dùng, đúng kiểu và đơn vị | Đọc sai cột hoặc âm thầm thay đổi kiểu |
| **Chuẩn hóa khóa** | Áp dụng quy tắc rõ cho cả nguồn giao dịch và bảng tham chiếu | `" a-01 "` không match `"A-01"` |
| **Kiểm tra duy nhất** | Mỗi khóa được phép có bao nhiêu dòng tại một thời điểm hiệu lực? | Join một-nhiều ngoài ý muốn, nhân doanh thu |
| **Kiểm tra giá trị** | Phạm vi hợp lệ, `null`, mã lạ, giá trị bị thu hồi, khoảng hiệu lực | Làm giàu bằng dữ liệu sai |
| **Chọn phiên bản** | Khóa snapshot hoặc chuẩn bị lịch sử hiệu lực theo event time | Replay ra kết quả khác, ghép quá khứ với dữ liệu mới |
| **Xây index** | Dùng `Map`, sorted index hoặc cấu trúc phù hợp | Quét tuyến tính bảng tham chiếu ở mỗi dòng |
| **Công bố snapshot** | Đầu ra không bị thay đổi giữa lúc consumer đọc | Lỗi cạnh tranh khi cập nhật reference giữa chừng |
| **Đo độ phủ** | Thống kê số lookup trúng, trượt, trùng khóa và bảng lỗi | Dữ liệu không khớp biến mất khỏi tổng hợp |

Một bảng tham chiếu có thể nhỏ và ít thay đổi (mã trạng thái, danh mục), hoặc lớn và thay đổi thường xuyên (hồ sơ khách hàng, tỷ giá, giá sản phẩm). Khi kích thước và tần suất cập nhật khác nhau, kiến trúc tra cứu cần khác; nhưng **quy tắc khóa, thời điểm và cách xử lý không khớp vẫn bắt buộc**.

## 3. Xác định khóa join và lực lượng kết quả

Giả sử dữ liệu giao dịch có `sku`, bảng tham chiếu có `sku` và `category`. Hợp đồng đơn giản nhất là:

> Mỗi `sku` hợp lệ tại phiên bản bảng tham chiếu được dùng chỉ khớp **đúng một** dòng tham chiếu.

Khi đó, join thành công là **nhiều giao dịch → một sản phẩm** (*many-to-one*). Một SKU xuất hiện trong nhiều giao dịch, nhưng mỗi giao dịch chỉ nhận một bản thông tin sản phẩm.

### 3.1. Tại sao khóa phải chuẩn hóa ở hai phía?

```text
Giao dịch: " a-01 "
Tham chiếu: "A-01"

Normalize hợp lệ: trim + UPPERCASE(Locale.ROOT)
Giao dịch -> "A-01"
Tham chiếu -> "A-01"
Kết quả: match
```

Nếu bảng tham chiếu chuẩn hóa nhưng giao dịch không chuẩn hóa, lookup bằng `Map.get(" a-01 ")` sẽ trả `null`. Nếu ngược lại, vẫn có thể trượt.

Quy tắc chuẩn hóa phải **phù hợp ngữ nghĩa**. Không tự đổi `"0012"` thành `"12"` nếu số 0 đầu là một phần của SKU/ID. Không bỏ dấu, thay ký tự Unicode hoặc gộp mã vùng tương đương khi không có bảng alias đã được duyệt.

### 3.2. Khóa tổng hợp và namespace

Khi SKU chỉ duy nhất trong một nhà cung cấp, khóa đơn `sku` là chưa đủ. Ví dụ:

```java
record ProductKey(String supplierId, String sku) {}
```

Hai nhà cung cấp có `sku = "A-01"` vẫn là hai sản phẩm khác nhau. Với dữ liệu nhiều tenant, có thể cần `(tenantId, supplierId, sku)`. Phạm vi duy nhất phải được xác định theo nguồn nghiệp vụ, không dựa vào việc thấy chuỗi ID hiện đang ít trùng.

### 3.3. Khóa trùng trong bảng tham chiếu

Nếu reference có hai hàng:

| SKU | Category | Rate |
| --- | --- | ---: |
| A-01 | BOOK | 0.10 |
| A-01 | OFFICE | 0.20 |

một `left join` thông thường có thể tạo **hai dòng kết quả** cho một giao dịch `A-01`. Nếu tính tổng sau đó, tiền có thể bị nhân đôi.

Với hợp đồng many-to-one, phải **chặn khóa trùng tại lúc chuẩn bị**, kể cả khi hai hàng có payload hoàn toàn giống nhau. Nếu nguồn cho phép nhiều bản ghi theo thời gian hoặc đa ngôn ngữ, khóa join cần mở rộng hoặc chọn đúng bản có hiệu lực; không được lấy `Map.put` để bản cuối được đọc tự thắng.

## 4. Chọn kiểu join theo ý nghĩa nghiệp vụ

| Kiểu xử lý | Bản ghi giao dịch có khóa khớp | Bản ghi không khớp | Khi nên dùng |
| --- | --- | --- | --- |
| **Inner join** | Giữ lại và bổ sung thuộc tính | Không xuất hiện trong kết quả join | Chỉ tính dữ liệu có tham chiếu hợp lệ, nhưng cần metric cho phần bị loại |
| **Left join** | Giữ lại và bổ sung thuộc tính | Vẫn giữ giao dịch, phần tham chiếu để thiếu/đánh dấu unmatched | Cần bảo toàn tập giao dịch hoặc điều tra độ phủ |
| **Lookup + quarantine** | Cho đi tiếp | Chuyển luồng lỗi cùng reason và raw key | Tham chiếu là điều kiện bắt buộc trước tính tiền/thuế |
| **Fallback có kiểm soát** | Dùng giá trị tham chiếu | Gắn giá trị thay thế **kèm trạng thái inferred/unknown** | Nghiệp vụ chấp nhận ước lượng hoặc nhóm chưa phân loại |
| **As-of/temporal join** | Chọn bản có hiệu lực tại event time | Không khớp đúng thời điểm phải có cách xử lý riêng | Tham chiếu có phiên bản và hiệu lực theo thời gian |

**Không đồng nhất unmatched với dữ liệu bằng 0.** SKU không tìm thấy không thể bị gán thuế suất `0` trừ khi hợp đồng nghiệp vụ thực sự cho phép. Hệ thống phải phân biệt: lookup không khớp, SKU không hợp lệ, reference không sẵn sàng, tham chiếu có nhiều bản xung đột và giá trị hợp lệ bằng 0.

Với doanh thu toàn hệ thống, một giao dịch thiếu category có thể vẫn có số tiền bán hợp lệ. Nhưng với số tiền gồm thuế mà thuế suất bắt buộc lấy từ catalog, giao dịch đó không thể được đưa vào tổng đã tính thuế bằng cách tự giả định thuế suất.

## 5. Luồng chuẩn bị và làm giàu

```mermaid
flowchart TD
    A["Nguồn reference có version"] --> B["Validate schema, key, value"]
    B --> C{"Khóa bị trùng hoặc dữ liệu sai?"}
    C -->|Có| Q["Reject snapshot / đối soát nguồn"]
    C -->|Không| D["Normalize và build index"]
    D --> E["Công bố snapshot bất biến + version"]
    F["Sự kiện đầu vào"] --> G["Parse, validate, normalize join key"]
    E --> H["Lookup theo khóa + quy tắc thời điểm"]
    G --> H
    H --> I{"Có đúng một match hợp lệ?"}
    I -->|Có| J["Enriched event + referenceVersion"]
    I -->|Không có| K["Unmatched + reason"]
    I -->|Nhiều / xung đột| L["Conflict + quarantine"]
    J --> M["Filter / group / aggregate"]
    K --> N["Unmatched metric / xử lý riêng"]
    L --> N
    M --> O["Sink + đối soát số lượng"]
```

Hai đường đi chính tách nhau:

1. **Đường chuẩn bị reference** chạy theo thời điểm cập nhật đã chọn, đánh giá chất lượng và tạo index sử dụng chung cho nhiều sự kiện.
2. **Đường xử lý sự kiện** tra cứu vào phiên bản đã chuẩn bị; không tự thay đổi nội dung reference khi đi qua một sự kiện.

Việc chuẩn bị và công bố snapshot là một **ranh giới sở hữu**. Trong Java, một `Map` có thể được tạo khả biến trong builder, rồi chuyển thành `Map.copyOf` trước khi dùng chung. Điều đó làm cho cấu trúc map bất biến; các object giá trị bên trong cũng phải bất biến hoặc được sao chép phù hợp.

## 6. Java 17: chuẩn bị bảng tra cứu một lần và làm giàu dữ liệu

Ví dụ nhận dòng bán hàng với SKU, số lượng, đơn giá và `eventTime`. Bảng catalog có danh mục và tỷ lệ phụ thu minh họa. Quy tắc:

- SKU dùng các ký tự ASCII `A-Z`, chữ số và dấu `-`; bỏ khoảng trắng biên, chuyển chữ hoa. Không suy đoán alias.
- Sau chuẩn hóa, mỗi SKU trong catalog phải duy nhất; dữ liệu trùng khóa khiến việc chuẩn bị thất bại.
- `rate` là số trong khoảng `[0, 1]`, tối đa 4 chữ số thập phân; không tự chuyển `"5%"` thành `0.05`.
- Sự kiện không khớp catalog được giữ ở nhánh `Unmatched`, có mã lý do. **Không được cộng vào tổng tiền đã tính phụ thu** khi thiếu tỷ lệ.
- Ví dụ dùng một snapshot có `version` cố định và giả định có hiệu lực cho toàn bộ tập sự kiện. Trường hợp lịch sử có hiệu lực theo thời gian sẽ được xử lý riêng ở phần sau.
- Số tiền `grossAmount` là `quantity × unitPrice × (1 + rate)`, làm tròn hai chữ số bằng `HALF_UP` theo chính sách minh họa, không phải quy tắc thuế pháp lý.

Có thể lưu mã sau trong `PreparedReferenceEnrichmentDemo.java` và chạy với Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class PreparedReferenceEnrichmentDemo {
    record RawCatalog(
        String skuRaw, String categoryRaw, String rateRaw
    ) {}

    record CatalogItem(
        String canonicalSku, String category, BigDecimal rate
    ) {}

    record PreparedCatalog(
        String version, Map<String, CatalogItem> bySku
    ) {
        PreparedCatalog {
            Objects.requireNonNull(version, "version");
            if (version.isBlank()) {
                throw new IllegalArgumentException("Blank version");
            }
            bySku = Map.copyOf(
                Objects.requireNonNull(bySku, "bySku")
            );
        }
    }

    record Sale(
        String id, String skuRaw, int quantity,
        BigDecimal unitPrice, Instant eventTime
    ) {
        Sale {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(skuRaw, "skuRaw");
            Objects.requireNonNull(unitPrice, "unitPrice");
            Objects.requireNonNull(eventTime, "eventTime");
            if (id.isBlank() || skuRaw.isBlank()
                    || quantity <= 0 || unitPrice.signum() < 0) {
                throw new IllegalArgumentException("Invalid sale");
            }
        }
    }

    record EnrichedSale(
        Sale original,
        String canonicalSku,
        String category,
        BigDecimal rate,
        BigDecimal grossAmount,
        String catalogVersion
    ) {}

    sealed interface Outcome permits Matched, Unmatched {}

    record Matched(EnrichedSale value) implements Outcome {}

    record Unmatched(
        Sale original, String canonicalSku, String reason
    ) implements Outcome {}

    static String canonicalSku(String raw) {
        Objects.requireNonNull(raw, "SKU");
        String sku = raw.strip().toUpperCase(Locale.ROOT);
        if (!sku.matches("[A-Z0-9][A-Z0-9-]{0,31}")) {
            throw new IllegalArgumentException(
                "Invalid SKU format: " + raw
            );
        }
        return sku;
    }

    static String canonicalCategory(String raw) {
        Objects.requireNonNull(raw, "category");
        String category = raw.strip().toUpperCase(Locale.ROOT);
        if (category.isBlank()) {
            throw new IllegalArgumentException("Blank category");
        }
        return category;
    }

    static BigDecimal parseRate(String raw) {
        Objects.requireNonNull(raw, "rate");
        String rate = raw.strip();
        if (!rate.matches("0(\\.\\d{1,4})?|1(\\.0{1,4})?")) {
            throw new IllegalArgumentException(
                "Rate must be in [0,1]: " + raw
            );
        }
        return new BigDecimal(rate);
    }

    // Chỉ gọi khi chuẩn bị snapshot, không gọi lại cho mỗi sale.
    static PreparedCatalog prepare(
        List<RawCatalog> rows, String version
    ) {
        Objects.requireNonNull(rows, "rows");
        Map<String, CatalogItem> mutable = new HashMap<>();

        for (RawCatalog row : rows) {
            Objects.requireNonNull(row, "catalog row");

            String sku = canonicalSku(row.skuRaw());
            CatalogItem item = new CatalogItem(
                sku,
                canonicalCategory(row.categoryRaw()),
                parseRate(row.rateRaw())
            );

            // Kể cả payload giống nhau, khóa trùng phải được
            // điều tra trước khi công bố bảng many-to-one.
            if (mutable.putIfAbsent(sku, item) != null) {
                throw new IllegalArgumentException(
                    "Duplicate canonical SKU: " + sku
                );
            }
        }
        return new PreparedCatalog(version, mutable);
    }

    // Một đầu vào tạo chính xác một Outcome.
    static Outcome enrich(Sale sale, PreparedCatalog catalog) {
        Objects.requireNonNull(sale, "sale");
        Objects.requireNonNull(catalog, "catalog");

        String sku = canonicalSku(sale.skuRaw());
        CatalogItem item = catalog.bySku().get(sku);

        if (item == null) {
            return new Unmatched(sale, sku, "NO_REFERENCE");
        }

        BigDecimal subtotal = sale.unitPrice()
            .multiply(BigDecimal.valueOf(sale.quantity()));
        BigDecimal gross = subtotal
            .multiply(BigDecimal.ONE.add(item.rate()))
            .setScale(2, RoundingMode.HALF_UP);

        return new Matched(new EnrichedSale(
            sale,
            sku,
            item.category(),
            item.rate(),
            gross,
            catalog.version()
        ));
    }

    public static void main(String[] args) {
        PreparedCatalog catalog = prepare(
            List.of(
                new RawCatalog(" a-01 ", "BOOK", "0.10"),
                new RawCatalog("B-02", "FOOD", "0.05")
            ),
            "catalog-snapshot-v1"
        );

        List<Sale> sales = List.of(
            new Sale("s1", "A-01", 2,
                new BigDecimal("20.00"),
                Instant.parse("2026-11-29T01:01:00Z")),
            new Sale("s2", " b-02 ", 1,
                new BigDecimal("100.00"),
                Instant.parse("2026-11-29T01:02:00Z")),
            new Sale("s3", "C-03", 1,
                new BigDecimal("50.00"),
                Instant.parse("2026-11-29T01:03:00Z")),
            new Sale("s4", " a-01 ", 1,
                new BigDecimal("10.00"),
                Instant.parse("2026-11-29T01:04:00Z"))
        );

        List<Outcome> outcomes = sales.stream()
            .map(sale -> enrich(sale, catalog))
            .toList();

        List<EnrichedSale> matched = outcomes.stream()
            .filter(Matched.class::isInstance)
            .map(Matched.class::cast)
            .map(Matched::value)
            .toList();

        List<Unmatched> unmatched = outcomes.stream()
            .filter(Unmatched.class::isInstance)
            .map(Unmatched.class::cast)
            .toList();

        Map<String, BigDecimal> grossByCategory = Map.copyOf(
            matched.stream()
                .collect(Collectors.toMap(
                    EnrichedSale::category,
                    EnrichedSale::grossAmount,
                    BigDecimal::add
                ))
        );

        if (outcomes.size() != sales.size()
                || matched.size() != 3
                || unmatched.size() != 1
                || !unmatched.get(0).canonicalSku().equals("C-03")
                || !catalog.version().equals(
                    matched.get(0).catalogVersion())
                || grossByCategory.get("BOOK").compareTo(
                    new BigDecimal("55.00")) != 0
                || grossByCategory.get("FOOD").compareTo(
                    new BigDecimal("105.00")) != 0) {
            throw new AssertionError("Wrong enrichment result");
        }

        System.out.println(
            "BOOK gross: " + grossByCategory.get("BOOK")
        );
        System.out.println(
            "FOOD gross: " + grossByCategory.get("FOOD")
        );
        System.out.println(
            "Unmatched: " + unmatched.size()
        );
        System.out.println(
            "Reference version: " + catalog.version()
        );
    }
}
```

Kết quả dự kiến:

```text
BOOK gross: 55.00
FOOD gross: 105.00
Unmatched: 1
Reference version: catalog-snapshot-v1
```

### Cách dòng dữ liệu đi qua ví dụ

| Sale | SKU thô → khóa chuẩn | Kết quả lookup | Giá trị minh họa |
| --- | --- | --- | --- |
| s1 | `A-01 → A-01` | BOOK, rate 0.10 | `2 × 20.00 × 1.10 = 44.00` |
| s2 | `" b-02 " → B-02` | FOOD, rate 0.05 | `1 × 100.00 × 1.05 = 105.00` |
| s3 | `C-03 → C-03` | Không có khóa trong catalog | `Unmatched("NO_REFERENCE")`; chưa tính gross |
| s4 | `" a-01 " → A-01` | BOOK, rate 0.10 | `1 × 10.00 × 1.10 = 11.00` |

Như vậy BOOK có `44.00 + 11.00 = 55.00`, FOOD có `105.00`. Giao dịch s3 vẫn xuất hiện trong `outcomes` để theo dõi độ phủ, không bị che giấu bởi một `filter`. Trong ví dụ, giá trị doanh thu chưa gồm phụ thu của s3 vẫn có thể được báo cáo riêng theo quy tắc nghiệp vụ, nhưng không thể tự cộng vào doanh thu **đã tính phụ thu**.

### Điều quan trọng trong thiết kế Java

1. `prepare` chạy **một lần trên tập reference**: validate, canonicalize, phát hiện khóa trùng rồi trả `PreparedCatalog`.
2. `PreparedCatalog` dùng `Map.copyOf`. `CatalogItem` là `record` chỉ chứa giá trị bất biến; producer không thể sửa dữ liệu đã công bố qua tham chiếu map.
3. `enrich` là phép biến đổi theo lookup. Nó không gọi mạng, không sửa `Sale` hay `CatalogItem`; cùng đầu vào và cùng snapshot cho cùng `Outcome`.
4. `Matched` và `Unmatched` là hai nhánh được phân biệt ở mức kiểu, giúp downstream không ngẫu nhiên lấy thuế suất từ `null`.
5. `EnrichedSale` giữ `original` và `catalogVersion` để truy vết. Nếu dùng dữ liệu cá nhân, chỉ giữ raw/source metadata theo chính sách bảo vệ và thời hạn lưu thực tế.
6. `grossByCategory` chỉ tổng hợp `Matched`. Với `toMap`, `BigDecimal::add` nêu rõ cách gộp nhiều dòng chung category; bản sao `Map.copyOf` tránh công bố map còn sửa được.
7. Kiểm chứng số dòng qua `outcomes.size() == sales.size()` dựa trên hợp đồng **một sự kiện tạo đúng một outcome**. Đây không phải cam kết tự động của mọi loại join: join một-nhiều có thể tăng dòng, filter có thể giảm dòng.

**Lưu ý về số học:** ví dụ làm tròn theo **từng dòng sau nhân lượng và tỷ lệ**. Nếu nghiệp vụ yêu cầu làm tròn trên tổng hóa đơn, cộng tiền trước rồi làm tròn có thể cho kết quả khác. Hợp đồng phải định nghĩa rõ thời điểm làm tròn và đơn vị tiền.

## 7. Khi một bản ghi không tìm thấy tham chiếu

Không khớp không phải luôn là lỗi của chính bản ghi: có thể do khóa sai, catalog chưa đồng bộ, phiên bản chưa bao phủ event time hoặc bản ghi tham chiếu đã bị vô hiệu hóa.

Một chính sách chuẩn nên phân loại nguyên nhân:

| Mã lý do | Tình huống | Hướng xử lý |
| --- | --- | --- |
| `INVALID_KEY` | SKU trống hoặc không đáp ứng schema | Quarantine dữ liệu nguồn; không tra cứu |
| `NO_REFERENCE` | Khóa hợp lệ nhưng không có trong snapshot | Theo dõi, retry/backfill khi có bản tham chiếu đúng, hoặc giữ unmatched |
| `NOT_EFFECTIVE_AT_EVENT_TIME` | Có sản phẩm nhưng không có bản hiệu lực tại thời điểm sự kiện | Tra bảng lịch sử đúng phiên bản; không lấy bản hiện tại thay |
| `AMBIGUOUS_REFERENCE` | Cùng khóa/cùng hiệu lực có nhiều kết quả trái nhau | Từ chối snapshot hoặc quarantine xung đột |
| `REFERENCE_UNAVAILABLE` | Không tải được snapshot hoặc cache hỏng | Fail-fast/pause với job yêu cầu dữ liệu chuẩn; chỉ fallback nếu có hợp đồng |
| `DISABLED_REFERENCE` | Khóa có tồn tại nhưng bị vô hiệu hóa theo chính sách | Reject/quarantine hoặc ghi nhận trạng thái bị vô hiệu hóa |

Trong `enrich` mẫu, `canonicalSku` ném lỗi khi khóa không hợp lệ và `Unmatched` chỉ đại diện `NO_REFERENCE`. Trong hệ thống thực, bọc lỗi parse/schema thành kiểu kết quả hoặc side output riêng để không khiến một bản ghi lỗi luôn dừng toàn job trừ khi chủ ý dùng fail-fast.

Đặc biệt, **không tự dùng** một mục catalog “UNKNOWN” với `rate=0` để duy trì số bản ghi trong tổng. Nếu business cần một nhóm `UNCLASSIFIED` cho doanh thu chưa phân loại, hãy công bố riêng số lượng và giá trị chưa có đủ thông tin, cùng tỷ lệ dữ liệu không khớp.

### Đối soát lực lượng khi left join

Với join many-to-one và mỗi bản ghi đầu vào được phân loại đúng một lần:

\[
N_{\mathrm{input}} = N_{\mathrm{matched}} + N_{\mathrm{unmatched}}.
\]

Nếu còn nhánh `INVALID` hoặc `QUARANTINED`, mở rộng công thức cho đúng ranh giới:

\[
N_{\mathrm{received}} =
N_{\mathrm{matched}} + N_{\mathrm{unmatched}}
+ N_{\mathrm{invalid}} + N_{\mathrm{other\_explicit}}.
\]

Các tập phải không chồng lấp. Công thức đếm là theo **lượt bản ghi đầu vào** hoặc theo **eventId sau dedup** đã được định nghĩa; không được trộn hai đơn vị đo khác nhau.

## 8. Bảng tham chiếu có thời gian hiệu lực: as-of join

Một bảng sản phẩm có thể đổi category hoặc tỷ lệ theo ngày. Giả sử:

| SKU | Có hiệu lực từ | Có hiệu lực đến (không gồm) | Category |
| --- | --- | --- | --- |
| A-01 | 2026-01-01T00:00:00Z | 2026-07-01T00:00:00Z | OFFICE |
| A-01 | 2026-07-01T00:00:00Z | chưa kết thúc | BOOK |

Giao dịch `A-01` xảy ra ngày 2026-05-15 phải được gán **OFFICE** nếu chính sách là “dùng category có hiệu lực tại event time”, dù batch được chạy lại sau tháng 7. Tra `Map<String, CatalogItem>` chỉ chứa bản hiện tại sẽ gán sai lịch sử.

Trong *as-of join*, ta cần chọn giá trị tại đúng mốc thời gian:

\[
\mathrm{match}(key,t)=r
\quad \text{khi} \quad r.key=key
\ \land\ r.validFrom \le t < r.validTo.
\]

Với `validTo` không có (hiệu lực mở), chỉ kiểm tra `validFrom <= t`. **Trong cùng một key, các khoảng hiệu lực không được chồng lấp** trừ khi chính sách đã định rõ cách giải quyết.

### Index đã chuẩn bị theo key và mốc hiệu lực

Một cách triển khai với Java là `Map<String, NavigableMap<Instant, VersionedRef>>`. Mỗi SKU trỏ đến một `NavigableMap` theo thời điểm bắt đầu. Ví dụ logic lookup (đặt trong class có import `java.time.Instant`, `java.util.Map`, `java.util.NavigableMap` và `java.util.Optional`):

```java
record VersionedRef(
    String sku,
    Instant validFrom,
    Instant validTo, // null nếu hiệu lực không có mốc kết thúc
    String category
) {}

static Optional<VersionedRef> lookupAt(
    Map<String, NavigableMap<Instant, VersionedRef>> index,
    String canonicalSku,
    Instant eventTime
) {
    NavigableMap<Instant, VersionedRef> versions =
        index.get(canonicalSku);

    if (versions == null) {
        return Optional.empty();
    }

    var floor = versions.floorEntry(eventTime);
    if (floor == null) {
        return Optional.empty();
    }

    VersionedRef candidate = floor.getValue();
    if (candidate.validTo() != null
            && !eventTime.isBefore(candidate.validTo())) {
        return Optional.empty();
    }

    return Optional.of(candidate);
}
```

Hàm trên có ý nghĩa **chỉ khi bước chuẩn bị đã bảo đảm** khóa canonical, mốc `validFrom` duy nhất, `validFrom < validTo` và không có khoảng hiệu lực chồng lấp. Nếu có lỗ hổng thời gian, `floorEntry` tìm bản bắt đầu gần nhất nhưng kiểm tra `validTo` sẽ trả không khớp trong khoảng hở. Không được tự kéo dài khoảng hiệu lực để lấp lỗ hổng nếu nguồn không cho phép.

Trong triển khai nhiều luồng, phải xây xong index, sao chép/bao bất biến cả các `NavigableMap` bên trong và **công bố nguyên snapshot**. Chỉ `Map.copyOf(index)` ở lớp ngoài không ngăn một luồng khác sửa `TreeMap` nằm bên trong. Có thể dùng `Collections.unmodifiableNavigableMap` trên các bản sao rồi đóng gói map ngoài, hoặc chọn cấu trúc bất biến phù hợp.

### Event time, processing time và system time

- **Event time:** thời điểm giao dịch phát sinh, dùng để xác định bản tham chiếu “có hiệu lực khi giao dịch diễn ra”.
- **Processing time:** thời điểm pipeline hiện xử lý; retry/backpressure có thể làm thay đổi.
- **System/recorded time:** thời điểm hệ thống biết về một phiên bản tham chiếu, cần thiết nếu câu hỏi là “vào ngày X, hệ thống **đang biết** điều gì?”. Khi phải tái tạo tri thức lịch sử, một chiều `validFrom/validTo` có thể chưa đủ; cần lịch sử thay đổi và thời điểm ghi nhận (*bitemporal*).

Nếu reference được sửa hồi tố, chạy lại với dữ liệu hiện tại có thể tạo kết quả khác dù cùng event time. Vì thế cần xác định có yêu cầu **tái tạo kết quả cũ** hay **tính lại theo nguồn đã hiệu chỉnh**; hai kết quả đều có thể hợp lệ nhưng phải có phiên bản và lý do riêng.

## 9. Làm giàu ở đâu trong pipeline?

Một thứ tự tham khảo:

```mermaid
flowchart LR
    A["Read / Decode"] --> B["Validate + Parse"]
    B --> C["Normalize key"]
    C --> D["Deduplicate / resolve revision"]
    D --> E["Lookup reference phù hợp"]
    E --> F["Derived fields / convert units"]
    F --> G["Filter / Group / Aggregate"]
    G --> H["Sink + coverage metrics"]
    E --> I["Unmatched / invalid / late reference"]
```

Thứ tự có thể thay đổi theo yêu cầu, nhưng có những ràng buộc thường xuyên:

1. **Parse và chuẩn hóa khóa trước lookup:** tránh mismatch do cách biểu diễn.
2. **Giải quyết duplicate/revision trước tổng hợp:** nếu sự kiện được phát lại, không cộng doanh thu hai lần. Dedup có thể đặt trước lookup khi khóa dedup không phụ thuộc dữ liệu bổ sung.
3. **Enrich trước phép tính dùng thuộc tính tham chiếu:** không thể tính tiền gồm tỷ lệ tham chiếu khi chưa biết tỷ lệ.
4. **Enrich trước filter trên trường phái sinh:** một filter như `category == BOOK` cần category do lookup cung cấp.
5. **Group theo category sau join:** nếu group theo SKU trước rồi mới join, chỉ tương đương trong điều kiện aggregation và mapping đáp ứng hợp đồng, không có xung đột và không làm mất thông tin cần thiết.
6. **Theo dõi unmatched tại điểm lookup:** nếu `filter` loại bản ghi trước khi đếm lỗi, dashboard có thể có doanh thu đúng trên tập matched nhưng không thấy dữ liệu chưa được phân loại.

### Một thay đổi thứ tự làm sai kết quả

Một giao dịch có `sku=A-01`, `unitPrice=20.00` và `quantity=2`, category từ reference là BOOK. Nếu lọc `category == BOOK` trước lookup, trường category chưa tồn tại; nếu lọc bằng category suy đoán từ SKU, có thể sai khi catalog đổi.

Tương tự, nếu join một SKU với hai hàng reference và sau đó cộng tiền, một giao dịch có thể xuất hiện hai lần. Vậy **bảo đảm cardinality** phải được thực hiện trước hoặc trong phép lookup, không đợi aggregate phát hiện tổng tiền tăng bất thường.

## 10. Batch: snapshot nhất quán và khả năng tái lập

Trong một batch hữu hạn, chuẩn bị bảng tham chiếu **một lần** thường dễ nhất:

1. Chốt phạm vi batch và snapshot reference hoặc version hợp lệ.
2. Kiểm tra schema, dữ liệu null, khóa duy nhất, khoảng hiệu lực.
3. Xây index bất biến.
4. Chạy toàn bộ batch theo cùng snapshot (hoặc as-of history đã chốt).
5. Lưu kết quả cùng `batchId`, `referenceVersion`, `ruleVersion`, số matched/unmatched/conflict và các quyết định lỗi.

Một lookup từ `HashMap` có thời gian dự kiến gần `O(1)` trung bình, nên với `N` giao dịch và `M` dòng reference, quá trình chuẩn bị điển hình `O(M)` và tra cứu `O(N)` trung bình; bộ nhớ index khoảng `O(M)`. Đây là đặc tính thông thường của hash lookup, không cam kết thời gian tệ nhất. Nếu reference quá lớn để nằm trong RAM, có thể sử dụng join ở database, sort-merge join hoặc engine phân tán.

### Cùng batch nhưng hai phiên bản reference

Nếu job chạy nửa đầu với catalog v1, sau đó một tác vụ thay catalog v2 và phần còn lại dùng v2, cùng SKU có thể được gán hai category trong **cùng batch**, gây số liệu khó đối soát. Một snapshot bất biến được “ghim” cho toàn batch sẽ tránh được điều đó. Khi cần cập nhật, hãy tạo job/version mới hoặc công bố nguyên tắc chuyển phiên bản theo ranh giới nhất quán.

### Khác biệt giữa join trong RAM và join trên DB

Một `Map` phù hợp khi bảng tham chiếu đủ nhỏ, phân phối ổn định và cần độ trễ thấp. Join bằng SQL/warehouse phù hợp khi bảng lớn và dữ liệu đã ở cùng kho; cần kiểm soát index, giao dịch/snapshot isolation và tính duy nhất của khóa. Cả hai cách đều phải có chính sách join, null, version và cardinality giống nhau.

## 11. Streaming: cập nhật bảng tham chiếu và xử lý sự kiện đến trễ

Với luồng dữ liệu không giới hạn, có hai cách nhìn phổ biến:

- **Lookup theo snapshot hiện tại:** sự kiện dùng bảng tham chiếu mà operator đang sở hữu tại thời điểm xử lý. Thích hợp khi nghiệp vụ chủ ý dùng chính sách hiện hành và chấp nhận kết quả phụ thuộc thời điểm xử lý.
- **Temporal/as-of lookup:** sự kiện dùng bảng có hiệu lực theo event time. Thích hợp cho số liệu lịch sử, bảng giá, phân hạng theo thời điểm phát sinh, hoặc các kết quả phải replay đúng ngữ nghĩa.

Không được tự đổi hai cách này chỉ để tăng throughput.

### 11.1. Công bố phiên bản mới nguyên tử

Thay vì sửa cùng một `HashMap` mà consumer đang đọc, hãy:

```text
Reference v1 -> validate -> index immutable v1 -> publish
                                  |
                        operator lookup v1
                                  |
Reference v2 -> validate -> index immutable v2 -> switch theo ranh giới
                                  |
                        operator lookup v2
```

Mốc switch phải được ghi nhận. Khi có nhiều partition, có thể cần checkpoint barrier, broadcast state hoặc cơ chế đồng bộ version do framework hỗ trợ. Nếu mỗi partition chuyển thời điểm khác nhau, các sự kiện cùng điều kiện có thể nhận giá trị reference khác nhau mà không thể giải thích nếu thiếu version trên kết quả.

### 11.2. Sự kiện đến trễ và sửa hồi tố

Một sự kiện có `eventTime=01:03` nhưng đến lúc `01:10` có thể cần tra reference hiệu lực tại `01:03`. Dùng bản “mới nhất lúc 01:10” có thể sai, đặc biệt nếu category/tỷ lệ vừa thay đổi lúc 01:05.

Nếu reference cho phép sửa hiệu lực từ quá khứ, bản ghi đã được enrich và tổng hợp có thể cần cập nhật. Hãy xác định rõ:

- Có chạy lại/backfill theo reference version mới hay không;
- Một kết quả cũ sẽ được giữ để audit hay thay bằng bản hiệu chỉnh;
- Sink nhận `upsert` hay `retraction/delta`;
- Khi category thay đổi, cần trừ đóng góp khỏi nhóm cũ rồi cộng sang nhóm mới;
- Khi version cùng key có xung đột, có cô lập reference và dừng công bố hay không.

### 11.3. Trạng thái, cache, TTL và backpressure

Cache có thể giảm số lookup ở nguồn ngoài, nhưng một cache không gắn version/hiệu lực có thể trả giá trị cũ. TTL là giới hạn sống trong cache, **không phải** bằng chứng dữ liệu mới đúng; đồng thời mất cache có thể tăng tải đến nguồn dữ liệu.

Backpressure khiến thời gian từ event time đến processing time kéo dài. Nếu lookup “current” trong khi sự kiện bị trì hoãn, cùng một sự kiện retry có thể nhận category khác. Khi mục tiêu là tính toán theo lịch sử, cần pin reference theo event time hoặc lưu version được dùng ở lần xử lý đầu; cách nào đúng tùy hợp đồng.

Với streaming keyed/windowed aggregation, làm giàu nên tạo đầu ra có trạng thái ổn định trước khi đưa vào `groupBy`. Một thay đổi reference làm đổi khóa group hoặc giá trị tiền cần cách **hiệu chỉnh đóng góp**, không được phát lại toàn bộ rồi cộng thêm.

## 12. Phân tán: phân phối bảng tham chiếu mà không gây lệch phiên bản

Trong xử lý phân tán, bảng reference có thể được sử dụng theo các chiến lược:

| Phương án | Đặc điểm | Khi phù hợp / lưu ý |
| --- | --- | --- |
| **Broadcast nhỏ** | Gửi toàn snapshot đến từng worker | Lookup local nhanh; chi phí bộ nhớ nhân theo số worker |
| **Partitioned reference** | Chia reference theo join key | Reference lớn; phải co-partition hoặc shuffle events |
| **Remote lookup/cache** | Query reference từ service/DB khi cần | Không cần nạp toàn bộ, nhưng có network latency và failure mode |
| **Sort-merge hoặc batch join** | Hai nguồn được sắp/partition theo khóa | Tập dữ liệu lớn; yêu cầu xử lý khóa trùng và độ đúng của version |
| **Temporal/stateful join** | Lưu các phiên bản theo key và khoảng hiệu lực | Dữ liệu biến đổi theo thời gian; tăng state và độ phức tạp |

**Broadcast không có nghĩa** mọi worker tự nhiên dùng cùng phiên bản tức thời. Phải quản lý thời điểm phát v1/v2, tính toàn vẹn snapshot và version trên kết quả. Một bản reference khác version ở hai node có thể cho kết quả aggregate sai mặc dù code lookup là như nhau.

### Join nhiều-nhiều làm tăng tải và sai số

Nếu một sale có 3 dòng thuộc reference cùng key, inner join có thể tạo 3 output. Với `N` sale và số lượng match theo từng sale là `mᵢ`, số dòng kết quả join là:

\[
N_{\mathrm{join}}=\sum_{i=1}^{N}m_i.
\]

Với left join theo kiểu SQL, sale không match vẫn xuất một dòng (tham chiếu rỗng), nên số dòng là:

\[
N_{\mathrm{left}}=\sum_{i=1}^{N}\max(1,m_i).
\]

Muốn mỗi sale chỉ tạo một bản ghi enrich, cần bảo đảm `mᵢ ∈ \{0,1\}` theo hợp đồng. Nếu bảng reference vốn một-nhiều (ví dụ một SKU thuộc nhiều nhãn marketing), phải xác định đó là multi-label enrichment, không dùng công thức đếm many-to-one.

### Chi phí và key skew

Một SKU phổ biến có thể xuất hiện rất nhiều trong một partition; nếu làm lookup từ xa cho từng dòng sẽ tạo hot key và độ trễ. Snapshot/broadcast, batch lookup, cache versioned, pre-aggregation hợp lệ hoặc phân vùng tải có thể giúp giảm chi phí. Nhưng đẩy aggregate lên trước join chỉ an toàn khi các phép tính và khóa tương đương về ngữ nghĩa, và không làm mất các bản ghi cần phát lỗi/quarantine.

## 13. Sai sót thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| `Map.get` trả `null` với SKU có trong catalog | Hai phía dùng cách viết khóa khác nhau | Canonicalize cả hai theo cùng rule version |
| Doanh thu tăng bất thường sau join | Reference có nhiều dòng cho cùng khóa | Kiểm tra uniqueness/cardinality trước công bố |
| Batch cũ chạy lại cho category khác | Lookup reference mới nhất thay vì version/as-of | Pin snapshot hoặc temporal lookup theo hợp đồng |
| Số unmatched luôn bằng 0 vì các dòng đã bị loại | Dùng inner join/filter trước khi đếm lỗi | Giữ side output và metric matched/unmatched |
| Đột ngột rất nhiều SKU “UNKNOWN” | Snapshot thiếu khóa hoặc xử lý fallback mù | Ghi reason, cảnh báo coverage, đối soát nguồn |
| Lỗi concurrency khi reload | Sửa map đang được dùng chung | Build snapshot bất biến mới rồi switch nguyên tử |
| `Map.copyOf` nhưng dữ liệu con vẫn bị đổi | Value object/collection còn mutable | Bất biến sâu hoặc sao chép phòng vệ |
| Dùng `eventTime` nhưng reference chỉ có bản hiện tại | Không có lịch sử hiệu lực | Chuẩn bị reference history hoặc công bố giới hạn |
| `null` được thay bằng rate 0 | Đồng nhất thiếu với giá trị thật | Tách unmatched và chỉ tính nếu có rate hợp lệ |
| Tỷ lệ sai sau sửa reference | Không version hoặc không hiệu chỉnh aggregate | Ghi catalog version, dùng correction/upsert/replay |
| Hệ thống chậm vì lookup từng giao dịch | Truy cập DB/network quá thường xuyên | Pre-index hoặc batch/cache theo version, đo throughput |
| `parallelStream` cập nhật chung một `HashMap` | Shared mutable state không có đồng bộ | Dùng collector/Map bất biến và gộp đúng hợp đồng |

## 14. Kiểm chứng và đo lường

Bản ghi đã enrich cần mang đủ thông tin để hiểu: được ghép theo khóa nào, từ bảng reference/version nào, giá trị phát sinh như thế nào và có gặp lỗi hay không.

Metric nên theo dõi:

| Metric | Ý nghĩa và mẫu số |
| --- | --- |
| `input_count` | Số sự kiện đi vào lookup tại một ranh giới rõ ràng |
| `matched_count` | Số sự kiện khớp đúng một reference |
| `unmatched_count` | Số khóa hợp lệ nhưng không có reference |
| `invalid_key_count` | Số khóa không đạt schema/parse |
| `reference_conflict_count` | Số khóa/version có nhiều candidate không thể phân xử |
| `enrichment_coverage` | `matched_count / eligible_input_count`, định nghĩa rõ eligible |
| `reference_version_distribution` | Số kết quả dùng từng snapshot/version |
| `lookup_latency` | Độ trễ p50/p95/p99 của lookup, phân theo local/remote nếu có |
| `reference_age` | Tuổi snapshot hoặc độ trễ đồng bộ so với nguồn |
| `reference_reload_failure` | Số lần chuẩn bị/switch version thất bại |
| `corrected_result_count` | Số kết quả phải hiệu chỉnh do cập nhật reference |

**Không chỉ đo tỷ lệ khớp.** Tỷ lệ 99% vẫn có thể là vấn đề nghiêm trọng nếu 1% không khớp tập trung vào các giao dịch giá trị cao. Theo dõi thêm tổng giá trị hoặc số bản ghi theo khu vực/nguồn/version của nhánh unmatched, nhưng không gán những giá trị không xác thực thành kết quả đã enrich.

### Ma trận kiểm thử tối thiểu

| Trường hợp | Đầu vào / hành động | Kết quả cần có |
| --- | --- | --- |
| SKU đã canonical | `A-01` | Match đúng một `CatalogItem` |
| Khác chữ hoa/khoảng trắng | `" a-01 "` | Match `A-01` sau chuẩn hóa |
| SKU không có trong bảng | `C-03` | `Unmatched(NO_REFERENCE)`, không bị nuốt |
| SKU sai schema | Chuỗi trống hoặc ký tự bị cấm | `INVALID_KEY`/exception theo policy |
| Hai reference cùng canonical SKU | `" a-01 "` và `"A-01"` | Lỗi chuẩn bị; không phát snapshot |
| Giá trị tham chiếu ngoài miền | Rate âm, hơn 1 hoặc sai định dạng | Lỗi chuẩn bị, không dùng fallback |
| Rate = 0 hợp lệ | `rate=0` | Match bình thường; khác unmatched |
| Nhiều sale chung SKU | 3 sale `A-01` | 3 outcome matched, không nhân dòng |
| Thay đổi map nguồn sau prepare | Producer sửa nguồn dữ liệu mutable ban đầu | Snapshot đã công bố không đổi |
| V1/V2 khác nhau | Chạy cùng sale dưới hai version | Mỗi kết quả mang đúng version, có thể so sánh |
| As-of boundary | Event đúng `validFrom` và đúng `validTo` | Thuộc bản mới ở `validFrom`; không thuộc bản cũ ở `validTo` |
| Khoảng hiệu lực chồng lấp | Hai bản cùng key cùng hiệu lực | Phát hiện invalid snapshot |
| Replay | Cùng source + snapshot/version + rule | Kết quả match, số tiền và reason giống nhau |
| Stream đến trễ | Event 01:03 đến sau switch reference 01:05 | Sử dụng version đúng event time nếu hợp đồng as-of |
| Join một-nhiều ngoài dự kiến | Hai hàng reference cho một key | Không âm thầm nhân đôi doanh thu |

### Bất biến cần kiểm tra

Với `Outcome` many-to-one và các nhánh loại trừ nhau:

\[
N_{\mathrm{input}}=N_{\mathrm{matched}}+N_{\mathrm{unmatched}}
\]

trong **phạm vi ví dụ Java** (vì sale không hợp lệ gây exception và không có nhánh lỗi thứ ba). Khi chuyển sang production, thêm rõ các nhánh lỗi để kiểm tra conservation đầy đủ.

Nếu tính `grossByCategory` từ matched:

\[
\sum_{\mathrm{category}} \mathrm{gross}
=
\sum_{\mathrm{matched\ sale}} \mathrm{grossAmount},
\]

với cùng quy tắc làm tròn. Tính tổng sau join mà lớn hơn tổng matched theo chính sách thường báo hiệu bị nhân dòng hoặc duplicate event.

Với reference version đã ghim, lookup phải không phụ thuộc thứ tự lặp input, thứ tự duyệt `HashMap` hoặc lịch chạy worker. Khi mã tham chiếu thay đổi, cần kiểm chứng **từng version** thay vì tuyên bố mọi version cho cùng kết quả.

## 15. Bài tập vận dụng

Một hệ thống xử lý dữ liệu giao hàng nhận các `DeliveryEvent` gồm `eventId`, `orderId`, `regionCode`, `carrierId`, `weightKg`, `eventTime` và `revision`. Có hai bảng tham chiếu đã chuẩn bị:

- `RegionRef`: `regionCode → regionName, serviceZone`.
- `CarrierRate`: `(carrierId, serviceZone, validFrom, validTo) → feePerKg`.

Các sự kiện có thể bị retry, đến muộn hoặc sửa `regionCode`. Bảng `CarrierRate` thay đổi theo thời gian và đôi khi chứa khoảng hiệu lực trùng do lỗi nhập liệu.

Yêu cầu:

1. Vẽ pipeline từ validate/parse → normalize key → dedup/resolve revision → join RegionRef → as-of join CarrierRate → tính phí → group/aggregate → sink. Nêu hợp đồng của từng stage.
2. Xác định khóa duy nhất và miền hiệu lực cho cả hai bảng. Giải thích tại sao `carrierId` một mình không đủ để tra phí và vì sao khoảng hiệu lực chồng lấp phải được phát hiện lúc chuẩn bị.
3. Thiết kế Java `record` và chỉ mục tra cứu bất biến cho `RegionRef`; với `CarrierRate`, đề xuất cấu trúc theo khóa tổng hợp và `NavigableMap`.
4. Xử lý ba trường hợp: không có region, region hợp lệ nhưng không có rate, có hai rate cùng hiệu lực. Mỗi trường hợp phải có reason, metric và chính sách xử lý riêng.
5. Giả sử phí cũ 10.00/kg, phí mới 12.00/kg có hiệu lực từ 01:05Z. Một event có event time 01:04Z nhưng đến 01:10Z phải dùng phí nào? Giải thích theo chính sách as-of.
6. Một revision mới sửa `regionCode` khiến nhóm `serviceZone` thay đổi. Mô tả cách trừ đóng góp ở nhóm cũ và cộng ở nhóm mới để không double count.
7. Ước lượng bộ nhớ cho index khi có 1 triệu khóa region/carrier và đề xuất giải pháp thay thế nếu reference không vừa RAM; nêu trade-off về độ trễ và tính nhất quán.
8. Viết các test kiểm chứng: canonical key, duplicate reference, unmodifiable snapshot, as-of boundary, late event, replay, error/quarantine và bảo toàn số lượng khi lookup many-to-one.

**Tiêu chí hoàn thành:** mọi bản ghi làm giàu phải giải thích được **khớp bằng khóa nào, dùng phiên bản nào, hiệu lực vào thời điểm nào, số tiền được tính từ quy tắc nào**; mọi bản ghi không khớp phải có đường xử lý và phép đối soát không bỏ sót.

## Ghi nhớ

**Bảng tham chiếu đã được chuẩn bị** là một thành phần dữ liệu có hợp đồng, không chỉ là một `Map` được nạp sẵn. Trong DATA_PROCESSING, cần xác định khóa và phạm vi duy nhất, chuẩn hóa hai phía, kiểm tra giá trị và hiệu lực, chuẩn bị index bất biến, ghi version và xử lý unmatched/xung đột công khai. Khi nhiều sự kiện cùng một khóa, reference phải có lực lượng khớp phù hợp để không nhân số lượng sau join.

Với batch, ghim snapshot để có kết quả tái lập; với streaming và xử lý phân tán, quản lý thời điểm thay reference, event-time lookup, bản ghi đến trễ, backpressure và phép hiệu chỉnh khi thuộc tính được làm giàu thay đổi. Khi đó, các bước lọc, nhóm và tổng hợp phía sau mới có thể dựa vào dữ liệu có nguồn gốc rõ ràng và kiểm chứng được.

