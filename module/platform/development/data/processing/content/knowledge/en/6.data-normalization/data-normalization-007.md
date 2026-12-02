# Phân biệt sửa dữ liệu với suy đoán giá trị bị thiếu

> **Chương:** Chuẩn hóa dữ liệu  
> **Module:** DATA_PROCESSING — Thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; xử lý cả batch, streaming và phân tán với trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Một bản ghi có `region = " tp.hcm "` và một bản ghi có `region = null` cùng cần được xử lý trước khi tổng hợp doanh thu theo khu vực, nhưng **chúng không phải cùng một bài toán**. Với bản ghi thứ nhất, quy tắc đã được phê duyệt có thể biến mã thô thành `HCM`; bằng chứng về khu vực đã tồn tại trong dữ liệu. Với bản ghi thứ hai, hệ thống không biết khu vực thực tế. Điền `HCM` dựa trên lịch sử khách hàng là **suy đoán** có thể đúng hoặc sai.

Sự phân biệt này quyết định độ tin cậy của kết quả phân tích. Nếu một pipeline âm thầm biến giá trị thiếu thành một giá trị trông như quan sát thật, bước `filter`, `join`, `group` hoặc `aggregate` tiếp theo rất khó nhận ra sai lệch. Quy tắc quan trọng là **giữ riêng giá trị quan sát được, giá trị đã sửa bằng bằng chứng, giá trị được suy đoán và trường còn thiếu**.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt chuẩn hóa định dạng, sửa dữ liệu có căn cứ, bổ sung từ nguồn có thẩm quyền và suy đoán giá trị thiếu (*imputation*).
2. Phát hiện các biểu diễn của dữ liệu thiếu mà không đánh đồng chúng với số `0`, chuỗi rỗng có ý nghĩa hoặc một giá trị sai định dạng.
3. Thiết kế chính sách `repair` / `impute` / `reject` / `quarantine` phù hợp từng trường dữ liệu, có quy tắc và dấu vết nguồn gốc.
4. Xây dựng pipeline Java dùng kiểu dữ liệu rõ ràng, `BigDecimal`, `Instant`, `record`, Collections và Stream API để không che giấu độ tin cậy của dữ liệu.
5. Đánh giá tác động của từng phương án đến join, group, tổng hợp, batch, streaming, cửa sổ thời gian và việc xử lý lại dữ liệu.
6. Kiểm chứng rằng chuẩn hóa có tính xác định và việc suy đoán không vô tình tạo kết quả được coi là dữ liệu thực đo.

## 2. Ba thao tác dễ bị nhầm lẫn

| Thao tác | Dữ liệu ban đầu | Căn cứ để tạo đầu ra | Mức độ chắc chắn và nhãn đề xuất |
| --- | --- | --- | --- |
| **Chuẩn hóa định dạng** (*normalization*) | `" tp.hcm "` | Quy tắc làm sạch khoảng trắng, viết hoa, bảng alias đã duyệt | `REPAIRED`: đã chuyển biểu diễn, vẫn cùng thực thể |
| **Sửa lỗi có bằng chứng** (*evidence-based repair*) | `"HCM1"` bị nhập nhầm, có log/nguồn chuẩn xác nhận `HCM` | Quy tắc/nguồn đối chiếu xác nhận chính bản ghi đó | `REPAIRED`: có bằng chứng sửa, phải lưu quy tắc và nguồn |
| **Khôi phục từ nguồn có thẩm quyền** | Trường thiếu nhưng hệ thống gốc chứa giá trị cho đúng ID và đúng thời điểm | Bản ghi gốc được đối soát, có phiên bản hoặc thời gian hiệu lực | `RECOVERED` hoặc nhãn riêng: nguồn xác thực được |
| **Suy đoán giá trị thiếu** (*imputation*) | `null` hoặc `""` mà không có giá trị xác thực | Giá trị phổ biến, trung vị, quy tắc nghiệp vụ giả định, mô hình, dữ liệu đại diện | `INFERRED`: có bất định, không được đồng nhất với quan sát thật |
| **Từ chối/cô lập** (*reject/quarantine*) | Trường bắt buộc vô hiệu hoặc không thể khẳng định ý nghĩa | Hợp đồng đầu vào và chính sách chất lượng | Không tạo giá trị giả; lưu lý do và tuyến xử lý riêng |

Ví dụ, `" 00123 " → "00123"` là chuẩn hóa khoảng trắng. Nhưng `"00123" → 123` **có thể phá hủy mã định danh** vì số 0 đầu là một phần của khóa nghiệp vụ. Tương tự, `"1,250"` có thể được hiểu là một nghìn hai trăm năm mươi hoặc một phẩy hai năm tùy locale. Nếu thiếu metadata về locale, không thể gọi việc bỏ dấu phẩy là sửa lỗi chắc chắn.

**Điểm nhận diện:** có một giá trị xác thực hoặc quy tắc biến đổi không mơ hồ thì mới nói đến sửa/chuyển đổi; nếu giá trị thiếu và muốn điền bằng một dự đoán, hãy gắn nhãn suy đoán. Lấy dữ liệu từ một nguồn tham chiếu khác có thể là **khôi phục có chứng cứ** khi nguồn đáp ứng đúng thực thể, thời điểm và quyền ưu tiên; nếu chỉ là thông tin có tương quan, đó vẫn là suy đoán.

## 3. Xác định dữ liệu “thiếu” trước khi xử lý

Dữ liệu thiếu không luôn được lưu dưới dạng `null`. Nguồn dữ liệu và hợp đồng schema quyết định cách diễn giải.

| Giá trị đầu vào | Có chắc là thiếu? | Cách xử lý đúng |
| --- | --- | --- |
| `null` | Thường là chưa có giá trị, nhưng phải kiểm tra định nghĩa trường | Ghi `MISSING` nếu hợp đồng cho phép; lỗi schema nếu bắt buộc |
| `""`, `"   "` | Thường thiếu với trường văn bản tự do | Chuẩn hóa khoảng trắng rồi xét chính sách trường |
| `"N/A"`, `"unknown"`, `"-"` | Có thể là sentinel thiếu hoặc là mã hợp lệ | Chỉ map thành thiếu nếu schema/nguồn định nghĩa rõ |
| `0` | **Không thể mặc định là thiếu** | Phân biệt số đo bằng 0 với đo chưa có |
| `"0"` | Có thể là giá trị, mã định danh hoặc sentinel | Xét ngữ nghĩa của từng cột |
| `"1,250"` khi yêu cầu số thập phân dùng dấu chấm | **Không thiếu**, nhưng sai hoặc mơ hồ về định dạng | Đánh dấu `INVALID`; chỉ chuyển đổi nếu biết locale |
| Ngày giờ `"2026-11-29 08:00"` thiếu múi giờ | **Không thiếu**, nhưng thiếu ngữ cảnh để có `Instant` chính xác | Yêu cầu timezone đã quy định hoặc đánh dấu `INVALID` |
| `"2026-11-29T01:00:00Z"` | Giá trị timestamp có offset rõ ràng | Parse được thành `Instant`, giữ dữ liệu quan sát |

Một giá trị sai cấu trúc (`INVALID`) và một giá trị không xuất hiện (`MISSING`) cần hai lý do khác nhau. Nếu gộp chúng thành một `null`, pipeline sẽ đánh mất thông tin dùng để phân tích chất lượng của nguồn.

### Thiếu hoàn toàn, thiếu có điều kiện và thiếu phụ thuộc giá trị

Trong phân tích thống kê có ba khái niệm mô tả *cơ chế* thiếu dữ liệu:

- **MCAR — Missing Completely At Random:** xác suất thiếu không phụ thuộc giá trị quan sát được hoặc chính giá trị bị thiếu.
- **MAR — Missing At Random:** sau khi xét các biến đã quan sát, việc thiếu không còn phụ thuộc giá trị chưa quan sát.
- **MNAR — Missing Not At Random:** khả năng bị thiếu còn phụ thuộc vào chính giá trị chưa biết, ngay cả sau khi xét các biến quan sát.

Ví dụ, cảm biến đo nhiệt độ chỉ mất dữ liệu khi quá nóng có thể mang đặc điểm MNAR; điền trung bình sẽ làm giảm giả tạo các đỉnh nhiệt. Đây là **giả thuyết về cơ chế thiếu**, không thể xác nhận chỉ từ việc thấy một ô `null`. Với quyết định quan trọng, cần kiểm tra dữ liệu, quy trình thu thập và mức độ nhạy của kết quả.

## 4. Thiết kế chính sách cho từng trường

Một chính sách tốt được định nghĩa **trước khi** chạy xử lý dữ liệu, thay vì tự động `fill(null, 0)` cho mọi cột.

| Trường | Chuẩn hóa/sửa được khi | Nếu thiếu | Nếu sai/mơ hồ | Lý do |
| --- | --- | --- | --- | --- |
| `transactionId` | Có thể cắt khoảng trắng nếu schema cho phép | Reject/quarantine | Reject/quarantine | Khóa idempotency và truy vết, không được tự tạo ID giả gắn với giao dịch gốc |
| `customerId` | Theo bộ quy tắc định danh có thẩm quyền | Quarantine cho phép join theo khách | Quarantine | Join nhầm có thể rò rỉ hoặc gán sai dữ liệu khách hàng |
| `region` | Có bảng alias ổn định (`"TP.HCM" → "HCM"`) | Để thiếu; hoặc suy đoán theo chính sách và gắn `INFERRED` | Quarantine/đối soát mã mới | Tránh làm sai phân bố doanh thu theo vùng |
| `amount` | Parse chính xác theo locale/đơn vị được khai báo | Giữ thiếu, loại khỏi phép tổng tiền có yêu cầu giá trị | Reject/quarantine | `0` nghĩa là có giao dịch với số tiền bằng 0, khác chưa biết |
| `eventTime` | Có offset/timezone đã biết để chuyển sang `Instant` | Quarantine/định tuyến sự kiện thiếu event time | Quarantine, không tự gán thời điểm hiện tại | Tránh sai cửa sổ và thứ tự sự kiện |
| `sensorValue` | Đổi đơn vị theo metadata đo | Giữ thiếu hoặc nội suy nếu chính sách chấp thuận | Quarantine nếu ngoài miền không có chứng cứ sửa | Nội suy có thể làm méo phân phối và đỉnh bất thường |

Chính sách cần ghi rõ: kiểu dữ liệu, danh sách sentinel hợp lệ, quy tắc canonicalization, phiên bản bảng tham chiếu, điều kiện được suy đoán, mức độ ưu tiên nguồn, ngưỡng lỗi và hành động khi vượt ngưỡng.

Các hành động không nên bị đánh đồng:

- **Giữ thiếu:** vẫn chuyển bản ghi cho bước phù hợp nhưng cột thiếu có cờ `MISSING`.
- **Quarantine:** lưu bản ghi/lý do vào luồng kiểm tra và giữ liên kết tới nguồn, phục vụ sửa và xử lý lại.
- **Reject:** từ chối theo hợp đồng và báo lỗi hoặc metric; không đếm nhầm như dữ liệu xử lý thành công.
- **Impute có kiểm soát:** điền giá trị đại diện vào **một trường suy đoán riêng hoặc một trường kèm cờ chất lượng**, giữ raw/null và metadata của phép suy đoán.
- **Backfill:** khi có bằng chứng mới từ nguồn gốc, chạy lại bản ghi theo rule version rõ ràng và ghi lịch sử thay đổi.

## 5. Luồng xử lý minh bạch

```mermaid
flowchart TD
    A["Raw event + metadata nguồn"] --> B["Kiểm tra schema và sentinel"]
    B --> C{"Trường có giá trị hợp lệ?"}
    C -->|Có| D["Normalize theo quy tắc xác định"]
    C -->|Có nhưng mơ hồ/sai| E["INVALID + quarantine/đối soát"]
    C -->|Không| F["MISSING + lý do"]
    D --> G["OBSERVED / REPAIRED"]
    F --> H{"Có chứng cứ xác thực cùng ID, cùng thời điểm?"}
    H -->|Có| I["RECOVERED + nguồn, phiên bản"]
    H -->|Không| J{"Chính sách có cho phép suy đoán?"}
    J -->|Có| K["INFERRED + thuật toán và uncertainty"]
    J -->|Không| L["Giữ MISSING"]
    G --> M["Filter / Join / Group / Aggregate"]
    I --> M
    K --> M
    L --> M
    E --> N["Luồng lỗi có theo dõi"]
```

Một pipeline có thể có nhiều nhánh: không phải mọi dữ liệu chưa đạt chuẩn đều phải bị loại bỏ. Chẳng hạn một bản ghi thiếu `region` nhưng có `amount` hợp lệ vẫn có thể góp vào tổng doanh thu toàn hệ thống, nhưng không thể tự động cộng vào doanh thu `HCM` khi chưa có khu vực đáng tin cậy.

**Luôn bảo toàn đường đi của thông tin:** `raw value → normalized value → quality status → rule/source/version`. Sự bảo toàn này giúp replay, so sánh trước/sau sửa và đánh giá tác động của quyết định suy đoán.

## 6. Ví dụ Java 17: phân loại rõ trước khi điền thiếu

Xét nguồn giao dịch có trường `region`, `amount` và `eventTime`. Chương trình dùng một trạng thái rõ ràng cho mỗi giá trị: `OBSERVED` (đã quan sát), `REPAIRED` (đã chuẩn hóa), `INFERRED` (đã suy đoán), `MISSING` (thiếu), `INVALID` (không hợp lệ). Mỗi trường giữ `raw` và `ruleId` để giải thích nguồn gốc.

Có thể lưu đoạn mã này trong `NormalizationVsInference.java` và chạy bằng Java 17+.

```java
import java.math.BigDecimal;
import java.text.Normalizer;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class NormalizationVsInference {
    enum Quality {
        OBSERVED, REPAIRED, INFERRED, MISSING, INVALID
    }

    // value == null chỉ khi MISSING hoặc INVALID.
    record Field<T>(T value, Quality quality, String ruleId, String raw) {
        Field {
            Objects.requireNonNull(quality, "quality");
            Objects.requireNonNull(ruleId, "ruleId");

            boolean mustHaveValue =
                quality == Quality.OBSERVED ||
                quality == Quality.REPAIRED ||
                quality == Quality.INFERRED;

            if ((value != null) != mustHaveValue) {
                throw new IllegalArgumentException("Value/quality mismatch");
            }
        }
    }

    record Raw(
        String eventId,
        String customerId,
        String region,
        String amount,
        String eventTime
    ) {}

    record Normalized(
        String eventId,
        String customerId,
        Field<String> region,
        Field<BigDecimal> amount,
        Field<Instant> eventTime
    ) {}

    private static final Map<String, String> REGION_ALIASES = Map.of(
        "HCM", "HCM",
        "TP.HCM", "HCM",
        "HO CHI MINH", "HCM",
        "HN", "HN",
        "HÀ NỘI", "HN"
    );
    private static final Set<String> VALID_REGIONS = Set.of("HCM", "HN");

    static Field<String> region(String raw) {
        if (raw == null || raw.isBlank()) {
            return new Field<>(null, Quality.MISSING, "region-absent-v1", raw);
        }

        String key = Normalizer.normalize(raw, Normalizer.Form.NFKC)
            .strip()
            .replaceAll("\\s+", " ")
            .toUpperCase(Locale.ROOT);

        String canonical = REGION_ALIASES.get(key);
        if (canonical == null) {
            return new Field<>(null, Quality.INVALID, "region-unknown-v1", raw);
        }

        boolean unchanged = canonical.equals(raw);
        return new Field<>(
            canonical,
            unchanged ? Quality.OBSERVED : Quality.REPAIRED,
            unchanged ? "region-direct-v1" : "region-alias-v1",
            raw
        );
    }

    // Chấp nhận dấu chấm thập phân, tối đa 2 chữ số sau dấu chấm.
    // Không đoán nghĩa của dấu phẩy, dấu tiền tệ hoặc dấu âm.
    static Field<BigDecimal> amount(String raw) {
        if (raw == null || raw.isBlank()) {
            return new Field<>(null, Quality.MISSING, "amount-absent-v1", raw);
        }

        String s = raw.strip();
        if (!s.matches("\\d+(\\.\\d{1,2})?")) {
            return new Field<>(null, Quality.INVALID, "amount-format-v1", raw);
        }

        BigDecimal parsed = new BigDecimal(s);
        boolean unchanged = s.equals(raw);
        return new Field<>(
            parsed,
            unchanged ? Quality.OBSERVED : Quality.REPAIRED,
            "amount-decimal-v1",
            raw
        );
    }

    // Chỉ chấp nhận timestamp ISO-8601 có múi giờ/offset,
    // ví dụ 2026-11-29T01:00:00Z.
    static Field<Instant> eventTime(String raw) {
        if (raw == null || raw.isBlank()) {
            return new Field<>(null, Quality.MISSING, "time-absent-v1", raw);
        }

        try {
            Instant parsed = Instant.parse(raw.strip());
            return new Field<>(
                parsed,
                raw.equals(raw.strip()) ? Quality.OBSERVED : Quality.REPAIRED,
                "time-iso-instant-v1",
                raw
            );
        } catch (DateTimeParseException e) {
            return new Field<>(null, Quality.INVALID, "time-format-v1", raw);
        }
    }

    static Normalized normalize(Raw raw) {
        Objects.requireNonNull(raw, "raw");
        if (raw.eventId() == null || raw.eventId().isBlank()
                || raw.customerId() == null || raw.customerId().isBlank()) {
            throw new IllegalArgumentException("Required IDs are missing");
        }

        return new Normalized(
            raw.eventId().strip(),
            raw.customerId().strip(),
            region(raw.region()),
            amount(raw.amount()),
            eventTime(raw.eventTime())
        );
    }

    // Dùng snapshot tham chiếu đã chọn đúng thời điểm sự kiện.
    // Đây chỉ là giá trị đại diện, KHÔNG xác nhận nơi phát sinh giao dịch.
    static Normalized inferMissingRegion(
        Normalized tx, Map<String, String> customerRegionSnapshot
    ) {
        if (tx.region().quality() != Quality.MISSING) return tx;

        String candidate = customerRegionSnapshot.get(tx.customerId());
        if (candidate == null || !VALID_REGIONS.contains(candidate)) return tx;

        Field<String> inferred = new Field<>(
            candidate, Quality.INFERRED,
            "customer-region-proxy-v1", tx.region().raw()
        );

        return new Normalized(
            tx.eventId(), tx.customerId(),
            inferred, tx.amount(), tx.eventTime()
        );
    }

    public static void main(String[] args) {
        List<Raw> input = List.of(
            new Raw("evt-1", "cus-1", " tp.hcm ", "125.50",
                    "2026-11-29T01:00:00Z"),
            new Raw("evt-2", "cus-2", null, "1,250",
                    "2026-11-29 08:05:00"),
            new Raw("evt-3", "cus-2", null, "0",
                    "2026-11-29T01:10:00Z")
        );

        List<Normalized> normalized = input.stream()
            .map(NormalizationVsInference::normalize)
            .toList();

        // Trong thực tế: chọn snapshot profile hợp lệ theo eventTime.
        Map<String, String> profileSnapshot = Map.of("cus-2", "HN");

        List<Normalized> enriched = normalized.stream()
            .map(tx -> inferMissingRegion(tx, profileSnapshot))
            .toList();

        System.out.println(enriched.get(0).region().quality()); // REPAIRED
        System.out.println(enriched.get(1).region().quality()); // INFERRED
        System.out.println(enriched.get(1).amount().quality()); // INVALID
        System.out.println(enriched.get(1).eventTime().quality()); // INVALID
        System.out.println(enriched.get(2).amount().value());  // 0
    }
}
```

Phân tích ví dụ:

1. `" tp.hcm "` được ánh xạ thành `HCM` theo bảng alias cụ thể. Dù thay đổi hình thức, khu vực vẫn được xác định từ đầu vào nên đánh dấu `REPAIRED`.
2. `region = null` giữ trạng thái `MISSING` sau bước normalize. Hàm `inferMissingRegion` là **bước riêng**, chỉ hoạt động nếu chính sách cho phép dùng khu vực trong hồ sơ khách hàng làm giá trị đại diện. Đầu ra có nhãn `INFERRED`.
3. `amount = "1,250"` giữ `INVALID`. Không thể biến nó thành `1250` hay `1.250` khi thiếu metadata định dạng.
4. `eventTime = "2026-11-29 08:05:00"` giữ `INVALID` vì không có timezone. Thay bằng `Instant.now()` sẽ làm sự kiện chạy vào cửa sổ xử lý không đúng sự thật.
5. `amount = "0"` là giá trị có thật, được parse thành `BigDecimal.ZERO`, **không bị chuyển thành MISSING**.
6. `raw` lưu biểu diễn ban đầu giúp kiểm tra; `ruleId` giải thích phiên bản phép xử lý. Trong hệ thống thực, những trường raw nhạy cảm cần kiểm soát truy cập, thời hạn lưu và cách ghi log thích hợp.

**Giới hạn có chủ ý của ví dụ:** bảng alias và snapshot hồ sơ khách hàng là dữ liệu minh họa. Việc làm sạch `customerId`, miền đơn vị tiền, hóa đơn hoàn tiền, tính hợp lệ theo thời gian của profile và quản lý schema thực tế phải được quy định riêng. Một dữ liệu có `quality = INVALID` không nên được đưa vào phép tính chỉ vì field của Java là `null`.

### Tại sao tách `normalize` khỏi `inferMissingRegion`?

Hàm `normalize` chỉ biến đổi bằng quy tắc đã công bố và dữ liệu ngay trong bản ghi; đầu ra cùng bản ghi và cùng phiên bản quy tắc phải ổn định. Hàm `inferMissingRegion` lại phụ thuộc snapshot bên ngoài và giả định nghiệp vụ. Nếu gộp hai hàm, khó biết thay đổi do cập nhật alias, do thay đổi nguồn profile hay do đổi thuật toán suy đoán.

Bằng cách tách stage, có thể bật/tắt suy đoán theo mục đích: báo cáo yêu cầu độ chính xác cao giữ thiếu; dashboard cần ước lượng có thể sử dụng `INFERRED` và hiển thị tỷ lệ suy đoán.

## 7. Imputation: chọn phương pháp theo ngữ nghĩa, không theo sự tiện lợi

| Phương án | Phù hợp khi | Rủi ro |
| --- | --- | --- |
| Để `MISSING` | Thiếu giá trị nhưng còn có thể dùng trường khác; tính trung thực quan trọng | Giảm độ phủ các phép tính phụ thuộc trường |
| Điền hằng số đã định nghĩa như `UNKNOWN` | Phân nhóm/báo cáo **riêng các bản ghi thiếu**; không dùng hằng số làm khóa thực thể | Nếu dùng như khu vực thật sẽ khiến nhóm `UNKNOWN` thành dữ liệu giả |
| Điền trung vị/trung bình | Chỉ số đo phù hợp với giả định thống kê và đã đánh giá độ lệch | Thu hẹp phương sai, che dấu bất thường; làm sai tương quan |
| Điền mode/giá trị phổ biến | Nhóm danh mục có phân bố ổn định, độ tin cậy phù hợp | Khuếch đại nhóm phổ biến, thiên lệch kết quả |
| Forward fill (giá trị quan sát trước) | Chuỗi thời gian có ngữ nghĩa duy trì trạng thái, cùng key và trong TTL | Gán trạng thái đã hết hạn; thay đổi kết quả khi sự kiện đến trễ |
| Nội suy theo thời gian | Tín hiệu liên tục, có hai điểm đo bao quanh và chính sách cho phép | Che đỉnh/đáy, dùng thông tin tương lai trong xử lý thời gian thực |
| Đối chiếu nguồn có thẩm quyền | Có ID, dữ liệu cùng thời điểm và độ tin cậy đã được xác minh | Mismatch ID, bản ghi tham chiếu cũ hoặc sai phiên bản |
| Mô hình dự đoán | Chấp nhận sai số và có tập kiểm chứng đúng mục tiêu | Bias, drift, mất khả năng giải thích, rò rỉ thông tin train/test |

Điền bằng thống kê đòi hỏi lưu thêm `algorithmVersion`, quần thể dữ liệu dùng để ước lượng, khoảng thời gian và chỉ số bất định. Ví dụ, điền **trung bình toàn bộ** cho sensor thiếu thường làm giảm phương sai và đánh giá sai độ tin cậy. Không nên dùng giá trị suy đoán làm nhãn sự thật khi huấn luyện/đánh giá mô hình hoặc làm cơ sở quyết toán nếu quy trình không cho phép.

Với phân tích có tính thống kê, có thể so sánh kết quả giữa các kịch bản giữ thiếu, điền theo các phương pháp khác nhau và báo cáo độ nhạy. Chỉ dùng một giá trị điền cố định là chưa đủ để biểu diễn bất định khi tỷ lệ thiếu cao.

### Dữ liệu tham chiếu có thời gian hiệu lực

Nếu suy đoán khu vực giao dịch bằng `customer.defaultRegion`, phải làm rõ thời điểm sử dụng:

- **Event time:** profile có hiệu lực tại thời điểm sự kiện, tránh dùng profile cập nhật sau khi giao dịch xảy ra.
- **Processing time:** lúc pipeline thực sự xử lý có thể trễ hàng giờ/ngày; lấy profile “mới nhất bây giờ” dễ gây sai lệch lịch sử.
- **Version:** bảng mapping hoặc mô hình suy đoán thay đổi thì replay có thể trả về kết quả khác. Lưu version hoặc snapshot để tái tạo kết quả.
- **Business meaning:** khu vực nơi khách hàng cư trú không đồng nghĩa khu vực nơi giao dịch diễn ra. Đây vẫn là proxy, ngay cả khi lookup thực hiện chính xác.

Trong xử lý phân tán, phải đảm bảo mỗi partition sử dụng cùng phiên bản quy tắc hoặc ghi phiên bản trên từng kết quả. Khi tham chiếu đổi giữa chừng, cần quy định cách cập nhật, backfill và truy vết dữ liệu từng cửa sổ.

## 8. Ảnh hưởng đến lọc, join, group và aggregate

### 8.1 Lọc: thiếu và sai không được biến mất vô hình

Một phép lọc `amount != null` sẽ bỏ cả bản ghi chưa đo và bản ghi định dạng sai. Thay vào đó, phân nhánh theo trạng thái: bản ghi hợp lệ cho phép tính tổng; bản ghi `MISSING` được thống kê độ phủ; bản ghi `INVALID` được chuyển luồng kiểm tra.

Không tự động loại mọi hàng thiếu một trường không liên quan. Ví dụ, giao dịch có `region` thiếu nhưng `amount` hợp lệ vẫn có thể được dùng trong **doanh thu toàn hệ thống**, miễn không gán ngầm vào vùng nào.

### 8.2 Join: đừng dùng giá trị giả làm khóa thật

Nếu nhiều bản ghi thiếu `customerId` và cùng được gán `"UNKNOWN"`, join theo `customerId` có thể tạo một nhóm bản ghi ghép chéo hoàn toàn giả. Với khóa bắt buộc, nên quarantine; nếu join trái, quy định rõ hàng không match và phân biệt không match do thiếu khóa với không tìm thấy bản ghi tham chiếu.

Khóa đã chuẩn hóa phải giữ nguyên ngữ nghĩa: `"00123"` không được chuyển thành `"123"` nếu chúng là hai ID khác nhau. Không sử dụng giá trị `INFERRED` làm khóa định danh duy nhất.

### 8.3 Group: không gộp inferred với observed mà không có thống kê

Để tổng hợp theo khu vực, nên lưu song song:

- `observedRevenue`: chỉ từ vùng quan sát hoặc sửa chắc chắn.
- `estimatedRevenue`: phần gán khu vực bằng suy đoán.
- `unassignedRevenue`: tiền hợp lệ nhưng chưa biết vùng.
- `missingCount`, `invalidCount`: số bản ghi bị ảnh hưởng.

Bảng dưới đây minh họa cùng một tập dữ liệu tạo ra nhận định khác nhau nếu đánh đồng trạng thái:

| Giao dịch | Khu vực | Doanh thu | Trạng thái vùng |
| --- | --- | ---: | --- |
| A | `HCM` | 100 | `OBSERVED` |
| B | thiếu | 50 | `MISSING` |
| C | suy đoán `HCM` | 20 | `INFERRED` |
| D | `HN` | 0 | `OBSERVED` |

**Tổng tiền hợp lệ:** 170. **Tổng được gán vùng dựa trên quan sát:** 100 cho HCM và 0 cho HN; 50 chưa gán, 20 suy đoán. Nếu báo cáo nói “HCM = 120” mà không ghi 20 là ước lượng, người đọc sẽ cho rằng toàn bộ 120 là quan sát được.

### 8.4 Aggregate: mẫu số và số 0 phải có nghĩa

Giả sử các số đo là `[10, null, 0, 20]`:

- Tổng các giá trị đo được: `10 + 0 + 20 = 30`.
- Trung bình trên **3 phép đo có giá trị**: `30 / 3 = 10`.
- Nếu thay `null` bằng `0`, trung bình trên 4 hàng là `30 / 4 = 7,5`, khác ý nghĩa.
- Nếu bỏ luôn số `0` vì nhầm là thiếu, trung bình bị đẩy lên `30 / 2 = 15`.

Cần định nghĩa rõ mẫu số: “số phép đo hợp lệ”, “tổng số sự kiện” hay “số phép đo đã quan sát, không tính suy đoán”. Cùng một kết quả dạng số có thể khác hoàn toàn ngữ nghĩa.

Một cách giữ bản chất dữ liệu khi cộng tiền bằng Stream API:

```java
// Normalized, Field và Quality từ ví dụ trên.
List<Normalized> rows = ...;

BigDecimal observedTotal = rows.stream()
    .filter(row -> row.amount().quality() == Quality.OBSERVED
                || row.amount().quality() == Quality.REPAIRED)
    .map(row -> row.amount().value())
    .reduce(BigDecimal.ZERO, BigDecimal::add);

long invalidAmountCount = rows.stream()
    .filter(row -> row.amount().quality() == Quality.INVALID)
    .count();

long missingAmountCount = rows.stream()
    .filter(row -> row.amount().quality() == Quality.MISSING)
    .count();
```

Đoạn này chỉ tính giá trị quan sát hoặc sửa định dạng chắc chắn; nếu nghiệp vụ cho phép `INFERRED` trong kết quả ước lượng thì tạo **một metric riêng**. Không thay thiếu bằng `BigDecimal.ZERO` trước khi xác định mục đích của phép tính.

## 9. Batch, streaming, cửa sổ và điều tiết tải

**Batch** có cơ hội kiểm tra toàn bộ bộ dữ liệu trước khi công bố: đếm missing/invalid theo cột, chạy báo cáo độ phủ, khóa phiên bản quy tắc và thực hiện backfill nếu có nguồn xác thực. Khi chạy lại cùng input, cùng rule version, cùng bảng tham chiếu và cùng thứ tự giải quyết xung đột, kết quả chuẩn hóa phải có thể tái tạo.

**Streaming** phải xử lý việc chưa biết dữ liệu tiếp theo, event time và sự kiện đến trễ:

1. Không gán `eventTime = processingTime` khi thiếu timestamp, trừ trường hợp nghiệp vụ định nghĩa rõ sự kiện được tính theo thời gian nhận và ghi nhãn thời gian đó.
2. Nếu dùng `forward fill` cho từng customer/device, giới hạn theo **cùng key**, TTL và quy tắc thứ tự thời gian. Khi nhận out-of-order event, giá trị “gần nhất đã xử lý” có thể khác “gần nhất theo event time”.
3. Dữ liệu suy đoán có thể được điều chỉnh khi sự kiện đến muộn hoặc có backfill. Sink cần hỗ trợ phiên bản, upsert/retraction hoặc phát bản hiệu chỉnh theo hợp đồng; không sửa âm thầm snapshot đã gửi.
4. Khi backlog tăng do backpressure, độ trễ giữa event time và processing time tăng. Lookup dữ liệu theo thời điểm xử lý có nguy cơ làm suy đoán thay đổi; ưu tiên snapshot/as-of đúng ngữ cảnh.
5. Trạng thái cửa sổ và số lượng lỗi cũng cần checkpoint nhất quán. Replay sau sự cố không nên phụ thuộc vào cache/model đang bị thay đổi mà không được version hóa.

Nếu áp dụng nội suy cần cả điểm trước và điểm sau, trong streaming có thể phải **trì hoãn kết luận** đến khi watermark cho phép; nếu không thể đợi, giữ `MISSING` hoặc phát ước lượng kèm khả năng hiệu chỉnh.

Với hệ thống **phân tán**, cân nhắc cách phát tán quy tắc normalization và bản snapshot lookup đồng nhất trên các node; đảm bảo phép tổng hợp mang đủ trạng thái chất lượng để không đánh mất số lượng inferred/missing khi hợp nhất các partition.

## 10. Theo dõi chất lượng và khả năng truy vết

Khi một giá trị được sửa hay suy đoán, metadata tối thiểu nên cho biết:

| Nhóm thông tin | Ví dụ | Vai trò |
| --- | --- | --- |
| Định danh nguồn | `sourceId`, `eventId`, `ingestedAt` | Truy ngược tới bản ghi ban đầu |
| Giá trị gốc và chuẩn hóa | `rawRegion = " tp.hcm "`, `canonicalRegion = "HCM"` | So sánh trước/sau |
| Trạng thái chất lượng | `OBSERVED`, `REPAIRED`, `MISSING`, `INVALID`, `INFERRED`, `RECOVERED` | Phân biệt loại kết luận |
| Quy tắc | `region-alias-v1` | Tái lập kết quả và kiểm tra thay đổi |
| Nguồn bổ sung | Bảng tham chiếu / snapshot hồ sơ, version và thời điểm hiệu lực | Đánh giá căn cứ của phép sửa/suy đoán |
| Độ tin cậy (nếu suy đoán) | `confidence`, khoảng ước lượng hoặc mô tả giới hạn | Hiển thị bất định; tránh quảng bá là chắc chắn |
| Quyết định xử lý | `accepted`, `quarantined`, `rejected` và lý do | Điều tra lỗi và phát lại |

Metric nên có mẫu số rõ ràng, ví dụ:

- `missing_rate(region) = missing_region_rows / all_input_rows`.
- `repair_rate(region) = repaired_region_rows / all_input_rows`.
- `inferred_rate(region) = inferred_region_rows / all_input_rows`.
- `invalid_rate(amount) = invalid_amount_rows / all_input_rows`.
- `aggregate_coverage = usable_amount_rows / eligible_input_rows`.

Theo dõi theo nguồn dữ liệu, phiên bản schema, thời gian và partition. Một lần tăng mạnh `inferred_rate` có thể báo lỗi nguồn mới, không chỉ là thay đổi hành vi khách hàng. Ngưỡng cảnh báo và hành động quarantine phải được thống nhất với tác động nghiệp vụ; tỷ lệ thấp không tự chứng minh giá trị suy đoán là chính xác.

Đối với dữ liệu nhạy cảm, `raw` hoặc dấu vết suy đoán cũng có thể chứa thông tin cá nhân. Chỉ lưu lượng dữ liệu cần thiết, theo chính sách lưu giữ và kiểm soát truy cập; metric tổng hợp có thể giữ lâu hơn bản ghi chi tiết.

## 11. Kiểm thử các hợp đồng quan trọng

| Kiểm thử | Đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| Chuẩn hóa chắc chắn | `" tp.hcm "` | `HCM`, `REPAIRED`, `region-alias-v1` |
| Giá trị canonical | `"HCM"` | `HCM`, `OBSERVED` |
| Thiếu thực sự | `null` hoặc blank `region` | `MISSING`, không tự đoán |
| Mã lạ | `"HCM-X"` | `INVALID`, không tự sửa về `HCM` |
| Số không | `"0"` | `BigDecimal.ZERO`, `OBSERVED` |
| Chuỗi số mơ hồ | `"1,250"` khi không khai báo locale | `INVALID` |
| Thiếu timezone | `"2026-11-29 08:05:00"` | `INVALID`, không gán `Instant.now()` |
| Suy đoán có kiểm soát | `MISSING` + profile proxy hợp lệ | `INFERRED`, giữ rule và snapshot version |
| Không ghi đè giá trị thực | `OBSERVED region = HCM` + profile = HN | Giữ `HCM`, không thay bằng profile |
| Replay | Cùng input + quy tắc + lookup version | Cùng giá trị, trạng thái và lý do |
| Join thiếu khóa | `customerId = null` | Không tạo match giả qua `UNKNOWN` |
| Tổng hợp | `[10, null, 0, 20]` | Trung bình hợp lệ = 10; có metric missing = 1 |
| Streaming đến trễ | Cập nhật cửa sổ sau khi đã xuất | Có bản hiệu chỉnh rõ ràng, không thay đổi ngầm bản đã công bố |

Mã kiểm chứng một số bất biến của ví dụ Java:

```java
// Có thể đưa vào main() hoặc test theo framework dự án.
Field<String> known = region(" tp.hcm ");
if (!"HCM".equals(known.value()) || known.quality() != Quality.REPAIRED) {
    throw new AssertionError("Region normalization failed");
}

Field<String> absent = region(null);
if (absent.quality() != Quality.MISSING || absent.value() != null) {
    throw new AssertionError("Missing value was fabricated");
}

if (amount("0").quality() != Quality.OBSERVED ||
    amount("1,250").quality() != Quality.INVALID) {
    throw new AssertionError("Zero/invalid semantics changed");
}

Normalized observed = normalize(
    new Raw("evt-x", "cus-x", "HCM", "0", "2026-11-29T01:00:00Z")
);
Normalized unchanged = inferMissingRegion(observed, Map.of("cus-x", "HN"));
if (!"HCM".equals(unchanged.region().value())) {
    throw new AssertionError("Inference overwrote observed data");
}
```

Cần thêm kiểm thử property-based và dữ liệu biên theo schema thực tế, đặc biệt chuỗi Unicode, số thập phân, dấu phân tách, vùng giờ, ngày DST và dữ liệu tham chiếu đổi phiên bản. Những kiểm thử này có giá trị khi chúng đánh vào **quyết định nghiệp vụ**, không chỉ so sánh một vài chuỗi.

## 12. Bài tập vận dụng

Một hệ thống nhận sự kiện mua hàng bằng Java, mỗi sự kiện có `eventId`, `customerId`, `region`, `amount` và `eventTime`. Trong một batch 10.000 giao dịch, 1.000 giao dịch thiếu vùng, 200 giao dịch có mã vùng lạ, 50 giao dịch có số tiền biểu diễn bằng dấu phẩy nhưng nguồn không cung cấp locale. Hệ thống còn có bảng `customer.defaultRegion` thay đổi theo thời gian.

Hãy thiết kế pipeline `read → validate → normalize → (optional inference) → filter → group → aggregate → sink` sao cho:

1. Trình bày chính sách sửa và suy đoán riêng cho từng trường, gồm các trường phải quarantine.
2. Thiết kế `record`/DTO có thông tin nguồn gốc và trạng thái chất lượng, không chuyển tất cả lỗi thành `null`.
3. Nêu cách dùng `customer.defaultRegion` theo event time và lý do vì sao không nên gọi nó là vùng giao dịch đã được xác thực.
4. Tính toán và báo cáo riêng doanh thu theo vùng từ bản ghi chắc chắn, phần phân bổ suy đoán và phần chưa phân bổ.
5. Đưa ra cách xử lý sự kiện đến trễ, thay đổi alias và bản tham chiếu, bảo đảm có thể replay.
6. Đề xuất tối thiểu năm ca kiểm thử, gồm một ca phát hiện số `0` bị đánh đồng với thiếu và một ca phát hiện join giả do khóa `UNKNOWN`.

**Gợi ý tự kiểm:** nếu người xem dashboard chỉ thấy một số doanh thu, họ có biết bao nhiêu phần trăm được quan sát và bao nhiêu là suy đoán không? Nếu chạy lại batch sau khi bảng tham chiếu cập nhật, có thể giải thích vì sao kết quả thay đổi không?

## Ghi nhớ

**Sửa dữ liệu** cần quy tắc hoặc chứng cứ đủ rõ để bảo toàn ý nghĩa của dữ liệu đã có. **Suy đoán giá trị bị thiếu** tạo một giá trị có độ bất định dựa trên giả định hoặc thông tin liên quan. Hai thao tác có thể nằm cùng pipeline nhưng cần **hai hợp đồng khác nhau**, nhãn chất lượng khác nhau và dấu vết nguồn gốc riêng. Trong DATA_PROCESSING, sự phân biệt này giúp chuẩn hóa an toàn, join đúng thực thể, tổng hợp có mẫu số chính xác, xử lý batch có thể tái lập và streaming không âm thầm thay đổi kết quả khi dữ liệu đến trễ.

