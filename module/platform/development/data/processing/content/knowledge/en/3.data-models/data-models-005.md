# Phân biệt null, thiếu trường, chuỗi rỗng và giá trị mặc định

## 1. Vì sao phải phân biệt ngay từ mô hình dữ liệu?

Trong **DATA_PROCESSING**, một pipeline có thể chuẩn hóa dữ liệu, lọc, biến đổi, join, gom nhóm và tổng hợp qua Java Collections, Stream API hoặc các hệ thống batch, streaming và phân tán. Nếu ngay từ bước đọc dữ liệu, pipeline coi **thiếu trường**, **null**, **chuỗi rỗng** và **giá trị mặc định** là một, các phép toán tiếp theo có thể chạy đúng cú pháp nhưng tạo ra thông tin sai.

Giả sử mỗi đơn hàng có trường `region` (mã khu vực):

| Trường hợp | JSON nhận được | Ý nghĩa ở tầng dữ liệu nguồn |
| --- | --- | --- |
| **Thiếu trường** (missing/absent) | `{"orderId":"DH01"}` | Không tồn tại khóa `region` trong object |
| **Null tường minh** (explicit null) | `{"orderId":"DH01","region":null}` | Khóa `region` có mặt, giá trị là JSON null |
| **Chuỗi rỗng** (empty string) | `{"orderId":"DH01","region":""}` | Khóa có mặt, giá trị kiểu string dài 0 ký tự |
| **Giá trị mặc định** (default) | Không có ký hiệu JSON riêng | Hệ thống chủ động điền giá trị theo quy tắc đã chốt |

Ví dụ, hợp đồng cho phép điền `region = "UNKNOWN"` **chỉ khi trường bị thiếu**. Khi đó JSON ban đầu vẫn là *missing*, còn bản ghi sau biến đổi có `region = "UNKNOWN"` cùng `defaultApplied = true`. Nếu nguồn gửi tường minh `"UNKNOWN"` thì `defaultApplied = false`: hai bản ghi có cùng giá trị cuối nhưng nguồn gốc và chất lượng dữ liệu khác nhau.

Ngoài ra:

- Chuỗi `"   "` chứa ba dấu cách; **chưa phải** chuỗi rỗng. Sau chuẩn hóa `strip()`, chuỗi đó mới trở thành rỗng.
- Số `0`, boolean `false`, mảng `[]` và object `{}` đều là giá trị hiện diện. Không được coi chúng là thiếu trường hoặc null.
- Một số hệ thống dùng từ “rỗng” cho cả null và chuỗi rỗng. Trong **hợp đồng dữ liệu**, phải ghi bằng trạng thái chính xác, tránh dùng từ chung chung.

**Nguyên tắc nền tảng:** xác định trạng thái thô trước, sau đó mới kiểm tra kiểu, chuẩn hóa, áp dụng mặc định và quyết định đưa bản ghi vào bước tổng hợp nào.

## 2. Cùng một trạng thái đầu vào có thể mang ý nghĩa khác nhau theo ngữ cảnh

### 2.1. CREATE và PATCH

Giả sử API quản lý khách hàng nhận trường `addressLine2`:

| Dữ liệu gửi lên | Trong CREATE | Trong PATCH cập nhật từng phần |
| --- | --- | --- |
| Không gửi khóa | Có thể dùng mặc định hoặc giữ trạng thái chưa xác định theo hợp đồng | Thường là **giữ nguyên** giá trị hiện tại |
| Gửi `null` | Có thể cho phép giá trị không xác định hoặc từ chối | Có thể mang nghĩa **xóa** giá trị hiện tại nếu hợp đồng cho phép |
| Gửi `""` | Có thể lưu rỗng hoặc từ chối | Có thể đặt thành rỗng hoặc từ chối; không tự xem là CLEAR |
| Gửi chuỗi bình thường | Kiểm tra rồi lưu | Kiểm tra rồi cập nhật |

Ý nghĩa cụ thể phải được nhóm nghiệp vụ thống nhất. Bảng trên là một **quy ước minh họa**, không phải quy tắc mặc định của mọi REST API.

Nếu decoder chuyển cả “không gửi khóa” và “gửi null” thành một biến Java `String value = null`, dịch vụ PATCH không còn biết người dùng muốn **giữ nguyên** hay **xóa** dữ liệu. Đây là vấn đề thiết kế mô hình dữ liệu, không phải lỗi riêng của JSON.

### 2.2. Dữ liệu phục vụ báo cáo

Một yêu cầu “Tính tỷ lệ đơn hàng đã có khu vực hợp lệ” cần phân biệt:

- **Thiếu trường:** có thể do hệ thống nguồn chưa triển khai trường hoặc thiếu thông tin khi gửi.
- **Null tường minh:** nguồn chủ động gửi trạng thái chưa có giá trị, hoặc vi phạm hợp đồng không-null.
- **Chuỗi rỗng / chỉ có khoảng trắng:** có trường kiểu string nhưng nội dung chưa hợp lệ theo danh mục.
- **Giá trị mặc định:** do pipeline tự bổ sung để vận hành tiếp; không được ghi nhận như thông tin do người dùng xác nhận.

Nếu bỏ hết các dòng “không có khu vực” rồi chỉ chia số mã hợp lệ cho số dòng còn lại, tỷ lệ chất lượng dữ liệu có thể bị thổi phồng. Phải chốt rõ **mẫu số** là toàn bộ đơn tiếp nhận hay chỉ đơn đủ điều kiện theo hợp đồng nghiệp vụ.

## 3. Trạng thái được biểu diễn thế nào ở từng tầng?

### JSON và Java Map

Trong JSON, sự hiện diện của khóa có thể kiểm tra riêng với giá trị. Java `Map` phản ánh được khác biệt này:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Object> sentNull = new HashMap<>();
sentNull.put("region", null);

System.out.println(sentNull.containsKey("region")); // true
System.out.println(sentNull.get("region"));         // null

Map<String, Object> absent = new HashMap<>();
System.out.println(absent.containsKey("region"));   // false
System.out.println(absent.get("region"));           // cũng null
~~~

Chỉ dùng `map.get("region") == null` sẽ **gộp missing và explicit null**. Cần kết hợp `containsKey` với phép kiểm tra giá trị.

Nếu ánh xạ trực tiếp sang:

~~~java
record OrderInput(String region) {}
~~~

thì một thuộc tính kiểu `String` có thể biểu diễn `null` và `""`, nhưng **không tự cho biết khóa có được gửi hay không**. Một số thư viện JSON ánh xạ cả JSON thiếu khóa và JSON null vào cùng giá trị Java null nếu không có cấu hình giữ thông tin hiện diện. `Optional<String>` đơn lẻ cũng thường không đủ nếu cả hai trạng thái đều thành `Optional.empty()`.

### SQL, CSV và dữ liệu có schema

| Nơi lưu / định dạng | Điểm cần nhớ |
| --- | --- |
| JSON object | Missing, null, chuỗi rỗng là các trạng thái khác nhau |
| Java `Map` | `containsKey` giữ được sự hiện diện của khóa |
| Java field `String` | Không tự lưu thông tin khóa ban đầu có hiện diện |
| SQL cột cố định | Có thể phân biệt SQL NULL và chuỗi rỗng tùy hệ quản trị; không tự phục hồi missing của JSON đã bị chuyển thành NULL |
| CSV | Ô trống, cột thiếu và token biểu diễn null phụ thuộc vào schema và cách cấu hình parser |
| Avro, Protobuf và schema có presence | Khả năng theo dõi hiện diện phụ thuộc cách khai báo kiểu/field và phiên bản schema |

Trong SQL, thông thường `COUNT(*)` đếm tất cả các dòng, còn `COUNT(region)` bỏ qua SQL NULL:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(region) AS non_null_regions,
    SUM(CASE WHEN region IS NULL THEN 1 ELSE 0 END) AS null_regions,
    SUM(CASE WHEN region = '' THEN 1 ELSE 0 END) AS empty_regions
FROM orders;
~~~

Truy vấn này **không nhận biết** một JSON ban đầu bị thiếu khóa sau khi trạng thái đó đã bị lưu dưới dạng SQL NULL. Nếu cần phân biệt cho audit, phải lưu thêm metadata như `region_presence`, bản ghi nguồn hoặc một cấu trúc có thể giữ trạng thái hiện diện. Cách xử lý chuỗi rỗng của SQL có khác biệt giữa các hệ quản trị, cần xác nhận trên hệ thống đích.

## 4. Viết hợp đồng cho từng trường dữ liệu

Trước khi lập trình quy tắc mặc định, hãy định nghĩa **hành vi cụ thể**:

| Nội dung | Câu hỏi để chốt | Ví dụ cho `region` |
| --- | --- | --- |
| Bắt buộc hiện diện | CREATE hoặc event snapshot có phải gửi khóa? | Bắt buộc gửi hoặc có chính sách mặc định được duyệt |
| Có cho phép null? | Null tường minh là hợp lệ, lệnh xóa hay lỗi? | CREATE: từ chối; PATCH: CLEAR chỉ khi cho phép |
| Có cho phép chuỗi rỗng? | `""` là giá trị nghiệp vụ hay đầu vào sai? | Không phải mã khu vực hợp lệ |
| Xử lý khoảng trắng | Chuỗi toàn khoảng trắng có được chấp nhận? | Tách riêng lỗi WHITESPACE_ONLY; strip khi chuẩn hóa |
| Điều kiện mặc định | Chỉ khi missing, khi null, hay cả hai? | Ví dụ chỉ cho missing -> UNKNOWN |
| Loại và miền giá trị | Chuỗi nào thuộc danh mục được chấp nhận? | HCM, HN và mã theo bảng danh mục có phiên bản |
| Cách xử lý lỗi | Reject, quarantine, hay chấp nhận có cảnh báo? | Cách ly trường sai kiểu/null/empty theo chính sách |
| Truy vết | Có lưu trạng thái ban đầu và phiên bản luật không? | raw_presence, default_applied, contract_version |

**Mặc định không phải một giá trị “vô hại”.** Nếu mã vùng thiếu được điền thành một khu vực thật, thống kê giao hàng của khu vực đó sẽ tăng sai. Nếu nghiệp vụ cho phép điền `UNKNOWN` để tiếp tục xử lý, phải xác định đây là **nhóm chưa rõ khu vực**, không tự gộp với mã vùng hợp lệ.

Một cách tổ chức là tách các dữ liệu:

~~~json
{
  "orderId": "DH01",
  "rawRegionPresence": "MISSING",
  "normalizedRegion": "UNKNOWN",
  "defaultApplied": true,
  "defaultRuleVersion": "region-default-v1",
  "qualityStatus": "ACCEPTED_WITH_DEFAULT"
}
~~~

Đây là **bản ghi sau biến đổi**, không phải JSON gốc. Nếu chính sách không cho phép mặc định region thì phải từ chối/cách ly thay vì sinh chuỗi UNKNOWN.

## 5. Phân loại trước, mặc định hóa sau: ví dụ Java 17

Ví dụ dùng `Map<String, Object>` đã được tạo từ bộ parse JSON và giữ đúng sự hiện diện khóa. Ta định nghĩa ba trạng thái **missing, explicit null, present string**; chuỗi present được phân loại thêm thành chuỗi rỗng, toàn khoảng trắng hoặc có nội dung.

~~~java
import java.util.*;
import java.util.stream.Collectors;

public final class RegionFieldExample {
    private RegionFieldExample() {}

    public sealed interface StringField
            permits Missing, ExplicitNull, Present {}

    public record Missing() implements StringField {}
    public record ExplicitNull() implements StringField {}
    public record Present(String raw) implements StringField {
        public Present {
            Objects.requireNonNull(raw);
        }
    }

    public enum Classification {
        MISSING, EXPLICIT_NULL, EMPTY, WHITESPACE_ONLY, VALUE
    }

    public record NormalizedRegion(
            String code, boolean defaultApplied, Classification origin) {}

    public static StringField read(Map<String, Object> row, String key) {
        Objects.requireNonNull(row);
        if (!row.containsKey(key)) return new Missing();

        Object raw = row.get(key);
        if (raw == null) return new ExplicitNull();
        if (!(raw instanceof String text)) {
            throw new IllegalArgumentException("Not a string: " + key);
        }
        return new Present(text);
    }

    public static Classification classify(StringField field) {
        if (field instanceof Missing) return Classification.MISSING;
        if (field instanceof ExplicitNull) {
            return Classification.EXPLICIT_NULL;
        }
        String raw = ((Present) field).raw();
        if (raw.isEmpty()) return Classification.EMPTY;
        if (raw.strip().isEmpty()) {
            return Classification.WHITESPACE_ONLY;
        }
        return Classification.VALUE;
    }

    // Chính sách minh họa: CHỈ missing được mặc định thành UNKNOWN.
    public static NormalizedRegion normalizeForCreate(StringField field) {
        Classification source = classify(field);
        if (source == Classification.MISSING) {
            return new NormalizedRegion("UNKNOWN", true, source);
        }
        if (source != Classification.VALUE) {
            throw new IllegalArgumentException("Invalid region: " + source);
        }
        String code = ((Present) field).raw()
                .strip().toUpperCase(Locale.ROOT);
        // Trong thực tế, cần kiểm tra code với danh mục mã vùng.
        return new NormalizedRegion(code, false, source);
    }

    public static Map<Classification, Long> countRawStates(
            List<Map<String, Object>> rows) {
        return rows.stream()
                .map(row -> classify(read(row, "region")))
                .collect(Collectors.groupingBy(
                        state -> state,
                        () -> new EnumMap<>(Classification.class),
                        Collectors.counting()));
    }

    public static void main(String[] args) {
        Map<String, Object> missing = new HashMap<>();
        Map<String, Object> sentNull = new HashMap<>();
        sentNull.put("region", null);
        Map<String, Object> empty = Map.of("region", "");
        Map<String, Object> whitespace = Map.of("region", "   ");
        Map<String, Object> valid = Map.of("region", " hcm ");

        List<Map<String, Object>> rows = List.of(
                missing, sentNull, empty, whitespace, valid);
        System.out.println(countRawStates(rows));
        System.out.println(normalizeForCreate(read(missing, "region")));
        System.out.println(normalizeForCreate(read(valid, "region")));
    }
}
~~~

Trong năm bản ghi mẫu, mỗi loại phân loại có đúng **một bản ghi**. Bản ghi missing thành `UNKNOWN` với `defaultApplied = true` theo chính sách ví dụ; chuỗi `" hcm "` thành `HCM` với `defaultApplied = false`. Nếu giá trị không phải string, mã ném lỗi rõ ràng thay vì tự ép thành chuỗi hoặc đặt default.

Lưu ý `Map.of("region", null)` **không hợp lệ** trong Java: `Map.of` không nhận key/value null, nên đoạn mã cố ý dùng `HashMap`. Cũng không nên dùng `map.getOrDefault("region", "UNKNOWN")` như giải pháp tổng quát: phương thức này trả mặc định khi khóa **không có mapping**, còn khóa hiện diện với giá trị null vẫn cho ra null; nó không lưu thông tin nguồn gốc.

### Hợp đồng UPDATE/PATCH khác với CREATE

Khi PATCH, có thể dùng kiểu lệnh `Keep` / `Clear` / `Set(code)` thay vì chỉ có `Optional<String>`:

| Đầu vào PATCH | Lệnh sau decode | Ý nghĩa |
| --- | --- | --- |
| Thiếu trường | KEEP | Không thay đổi region |
| Null tường minh | CLEAR hoặc ERROR | Chỉ xóa khi nghiệp vụ cho phép |
| Chuỗi rỗng / chỉ khoảng trắng | ERROR | Không chấp nhận mã vùng rỗng |
| Chuỗi `" hcm "` | SET("HCM") | Chuẩn hóa và cập nhật nếu mã hợp lệ |

Nếu sử dụng `Optional.empty()` cho cả KEEP và CLEAR, việc cập nhật streaming hoặc database sẽ mất ý nghĩa. Trạng thái lệnh phải được giải quyết **trước khi** thực hiện thao tác ghi.

## 6. Tác động tới lọc, join, groupBy và tổng hợp

### Lọc

Biểu thức `region != null` chưa loại được `""` hay `"   "`. Ngược lại, gọi `strip()` mà chưa kiểm tra null có thể gây lỗi. Một số API như `Stream.ofNullable()` hoặc `filter(Objects::nonNull)` làm các giá trị null biến mất khỏi luồng xử lý; điều đó có thể phù hợp với một phép tính nhưng **không phù hợp** nếu đang đo tỷ lệ bản ghi null trong dữ liệu nguồn.

### Join

Trước khi join theo region, phải xác định khóa thiếu/rỗng có được phép tham gia không. SQL `NULL = NULL` không trả TRUE, nên inner join bằng `=` thường không khớp các dòng NULL. Trong khi đó, một chuỗi rỗng có thể được so như một giá trị string, dẫn tới nối nhầm nếu bảng danh mục chứa khóa trống. Nếu mặc định hóa tất cả trường không hợp lệ thành UNKNOWN, nhiều nguyên nhân khác nhau sẽ bị gom vào cùng một khóa, gây mất khả năng giải thích.

### GroupBy và thống kê

Cần tách **số liệu trạng thái thô** khỏi **số liệu sau chuẩn hóa**. Giả sử sáu đơn có:

- MISSING: 1; EXPLICIT_NULL: 1; EMPTY: 1.
- WHITESPACE_ONLY: 1; VALUE: 2.

Khi đó tổng số bản ghi nhận được là:

\[
N_{\text{received}}
= N_{\text{missing}} + N_{\text{null}} + N_{\text{empty}}
+ N_{\text{whitespace}} + N_{\text{value}}
= 6
\]

Nếu bản ghi missing được mặc định thành UNKNOWN, số trạng thái thô MISSING vẫn phải bằng 1. Không được “chỉnh” số liệu chất lượng đầu vào sau khi bổ sung giá trị. Tỷ lệ mã vùng hợp lệ phải kiểm tra thêm với danh mục: **VALUE** chỉ có nghĩa string có nội dung, chưa chứng minh có mã vùng đúng nghiệp vụ.

Với số hoặc boolean, tương tự: `quantity = 0` có thể là giá trị hợp lệ; `isConfirmed = false` cũng hợp lệ. Không tự động dùng giá trị mặc định cho `0` và `false` như thể chúng là “không có dữ liệu”.

## 7. Batch, streaming và xử lý phân tán

**Batch:** Đọc cùng snapshot, cùng phiên bản schema và cùng chính sách missing/null/default sẽ giúp chạy lại cho kết quả tương đương. Khi thay quy tắc mặc định từ UNKNOWN sang cách ly lỗi, phải xem đó là thay đổi hợp đồng; lưu `contract_version`, số lượng từng loại lỗi và danh mục mã tham chiếu. Với CSV, cần kiểm tra cấu hình parser trước khi import vì giá trị ô trống và cột thiếu có thể đã bị gộp.

**Streaming:** Phân biệt sự kiện **snapshot đầy đủ** với sự kiện **cập nhật một phần**. Với PATCH event, thiếu khóa có thể là giữ state hiện tại, còn null tường minh có thể là yêu cầu xóa. Cần lưu state theo khóa đơn, phiên bản sự kiện và thứ tự cập nhật có thẩm quyền; retry không được áp dụng lại biến đổi khiến giá trị trở về mặc định sai quy tắc. Sự kiện đính chính đến muộn làm đổi region có thể yêu cầu trừ một đơn khỏi nhóm cũ và cộng vào nhóm mới, tùy cửa sổ thời gian và chính sách cập nhật đã chốt.

**Phân tán:** Mọi partition cần cùng cách phân loại và chuẩn hóa; nếu task A coi chuỗi rỗng là null nhưng task B giữ chuỗi rỗng, tổng hợp theo khu vực có thể lệch. Khi có backpressure, retry hoặc bản ghi lỗi, phải ghi rõ cách quarantine và số lượng accepted/rejected/defaulted, tránh làm thay đổi mẫu số một cách âm thầm. Dedupe theo khóa sự kiện và kiểm tra tổng số đếm trước/sau giúp phát hiện mất hay trùng dữ liệu.

Mỗi mô hình thực thi có cơ chế khác nhau để duy trì trạng thái, xử lý thời gian sự kiện, cửa sổ, lỗi và điều tiết tải; nhưng tất cả phải tôn trọng **cùng ngữ nghĩa trường dữ liệu**.

## 8. Kịch bản kiểm thử và bất biến

| Trường hợp | Kết quả cần kiểm chứng |
| --- | --- |
| JSON không có `region` | MISSING; nếu có default được duyệt thì giữ dấu vết |
| JSON có `"region": null` | EXPLICIT_NULL; không tự coi là missing |
| JSON có `"region": ""` | EMPTY; không tự đổi sang null |
| JSON có `"region": "   "` | WHITESPACE_ONLY ở trạng thái thô |
| JSON có `"region": " hcm "` | VALUE; chuẩn hóa thành HCM nếu được phép |
| JSON có `"region": 123` | Lỗi kiểu dữ liệu, không tự ép hoặc mặc định |
| JSON có `"region": "UNKNOWN"` | Giá trị gửi trực tiếp; `defaultApplied = false` |
| Missing với chính sách default | Đầu ra được gán giá trị với `defaultApplied = true` và rule version |
| PATCH thiếu trường | Giữ nguyên dữ liệu cũ |
| PATCH null | Xóa hoặc báo lỗi theo hợp đồng, không coi như KEEP |
| `quantity = 0` hoặc `isConfirmed = false` | Giữ giá trị hợp lệ, không áp mặc định |
| Chạy lại cùng snapshot và contract | Trạng thái thô, số default/reject và KPI tương đương |
| Xử lý song song hoặc đổi thứ tự đầu vào | Tổng phân loại thô và chỉ số nghiệp vụ không đổi |
| Gửi lại cùng sự kiện trong stream | Không tạo bản ghi hoặc số đếm trùng |

Các **bất biến** đáng đưa vào kiểm chứng:

1. Mỗi bản ghi được phân đúng một trạng thái thô (có thể tách VALUE thành chuỗi whitespace-only và chuỗi có nội dung).
2. Tổng số bản ghi theo các nhóm trạng thái thô bằng số bản ghi đã nhận sau quy tắc khử trùng nguồn.
3. `defaultApplied = true` chỉ khi một quy tắc mặc định thực sự chạy. Giá trị do nguồn gửi trùng với default vẫn là giá trị nguồn.
4. Lỗi kiểu, lỗi miền giá trị, null không hợp lệ và chuỗi rỗng không được âm thầm đổi thành giá trị nghiệp vụ hợp lệ.
5. Không áp dụng quy tắc mặc định của CREATE vào sự kiện PATCH thiếu trường.
6. Cùng dữ liệu nguồn và cùng phiên bản hợp đồng cho kết quả tương đương khi chạy lại, kể cả khi thay thứ tự thực thi.

**Bài tự kiểm tra.** Với CREATE JSON `{"quantity":0,"note":"","region":null}` và trường `language` không được gửi, giả sử hợp đồng: quantity là số không âm; note cho phép chuỗi rỗng; region bắt buộc không-null; language được mặc định thành `"vi"` nếu thiếu. Kết quả: **quantity = 0** và **note = ""** hợp lệ; **language = "vi"** kèm dấu vết mặc định; còn **region** bị từ chối. Không được tự chuyển region thành UNKNOWN khi hợp đồng chỉ định mặc định cho language.

Để thiết kế mô hình dữ liệu chính xác, hãy chốt **trường có mặt hay không, giá trị null hoặc rỗng có được chấp nhận, giá trị mặc định áp dụng khi nào, và dấu vết cần lưu là gì**. Khi các câu hỏi ấy được trả lời trước lúc triển khai, pipeline chuẩn hóa, lọc, biến đổi, join và tổng hợp có thể bảo toàn ý nghĩa dữ liệu và kiểm chứng kết quả nhất quán trên batch, streaming và hệ thống phân tán.
