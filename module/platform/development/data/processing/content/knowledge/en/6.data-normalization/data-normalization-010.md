# Thiết kế bước chuẩn hóa có thể thực hiện lặp mà không làm sai dữ liệu

## 1. Bài toán: chuẩn hóa một lần đúng, chạy lần hai lại sai

Trong module **DATA_PROCESSING**, dữ liệu đi qua nhiều bước: đọc nguồn, chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections, Stream API hoặc các hệ thống batch, streaming, xử lý phân tán. Trong vận hành, cùng một bản ghi có thể đi qua bước chuẩn hóa nhiều lần: job chạy lại sau lỗi, consumer nhận lại sự kiện, backfill dữ liệu lịch sử, hoặc một nhánh pipeline dùng dữ liệu đã được chuẩn hóa ở nhánh trước.

Nếu mỗi lần chuẩn hóa lại thay đổi thêm một chút, kết quả nghiệp vụ sẽ **phụ thuộc số lần xử lý**, dù bản ghi gốc không đổi.

Ví dụ hệ thống tiếp nhận mã khu vực `" hcm "` và chuẩn hóa thành `"HCM"`. Lần chạy tiếp theo phải giữ nguyên `"HCM"`. Ngược lại, một hàm “chuẩn hóa” mã đơn hàng bằng cách nối thêm hậu tố `"-CLEAN"` sẽ biến `"DH01"` thành `"DH01-CLEAN"`, rồi `"DH01-CLEAN-CLEAN"` nếu chạy lần hai. Những mã này có thể không còn join được với dữ liệu giao hàng.

Một bước chuẩn hóa đáng tin cậy cần có hai đặc điểm:

1. **Ngữ nghĩa ổn định:** giá trị đầu ra thuộc một dạng chuẩn (*canonical form*) đã được xác định, phù hợp với ý nghĩa nghiệp vụ.
2. **Tính lũy đẳng của phép chuẩn hóa (*idempotence*):** sau khi giá trị đã ở dạng chuẩn, áp dụng lại đúng phiên bản quy tắc không làm thay đổi nó.

Với hàm chuẩn hóa `N` trên miền dữ liệu `D` bao gồm cả đầu vào hợp lệ và đầu ra chuẩn, điều kiện quan trọng là:

\[
\forall x \in D_{\text{valid}},\qquad N(N(x)) = N(x)
\]

Đẳng thức được hiểu theo **các trường mang ý nghĩa nghiệp vụ và quy tắc so sánh đã công bố**. Nếu yêu cầu so sánh byte hay JSON chính xác, cần nêu rõ thứ tự trường, biểu diễn số, encoding và các metadata liên quan.

**Tính lũy đẳng không đồng nghĩa với mọi lần chạy pipeline đều có đầu ra giống nhau.** Pipeline còn chịu tác động của nguồn thay đổi, trạng thái phép join, việc ghi kết quả, dedup, thời gian và các hiệu ứng bên ngoài. Bài này thiết kế bước chuẩn hóa an toàn để các thành phần phía sau có thể dựa vào một dạng dữ liệu ổn định.

## 2. Từ dữ liệu thô đến dạng chuẩn: thiết kế ranh giới

Một pipeline minh họa cho đơn hàng gồm:

~~~mermaid
flowchart LR
    A["Nguồn JSON / CSV / sự kiện"] --> B["Parse và giữ trạng thái gốc"]
    B --> C["Kiểm tra schema và ý nghĩa"]
    C --> D["Chuẩn hóa N theo contract version"]
    D --> E["Dạng chuẩn + provenance"]
    E --> F["Filter / join / groupBy / aggregate"]
    C --> G["Lỗi hợp đồng / quarantine"]
~~~

**Parse** là thao tác đọc cấu trúc; **validate** là kiểm tra dữ liệu hợp lệ; **normalize** là đưa giá trị hợp lệ về một biểu diễn đã thống nhất. Ba thao tác có thể nằm trong một thành phần phần mềm, nhưng phải được phân biệt khi xác định điều kiện và nguyên nhân lỗi.

Ví dụ hợp đồng cho một bản ghi đơn hàng:

| Trường | Dạng dữ liệu nguồn có thể nhận | Dạng chuẩn mong muốn | Ràng buộc về lặp lại |
| --- | --- | --- | --- |
| `orderId` | Chuỗi có thể có khoảng trắng bao quanh | NFC, bỏ khoảng trắng đầu/cuối theo quy tắc nguồn, **giữ nguyên chữ hoa/thường** | Chuẩn hóa lại không đổi ID |
| `region` | `" hcm "`, `"Hcm"`, `"HCM"` | `"HCM"` thuộc danh mục vùng đã chốt | Không tạo mã vùng mới khi chạy lại |
| `amount` | Số thập phân hợp lệ như `120.0` hoặc `120.00` | `BigDecimal("120.00")`, hai chữ số thập phân, không làm tròn ngầm | Giá trị và scale ổn định |
| `occurredAt` | Dấu thời gian có offset rõ ràng | `Instant` UTC đại diện cùng thời điểm thực tế | Không diễn giải lại múi giờ khi gặp dữ liệu đã chuẩn |
| Trạng thái thiếu/null | Thiếu khóa, null tường minh hoặc giá trị có mặt | Phân loại theo hợp đồng, rồi mới quyết định chấp nhận/lỗi/mặc định | Không mất nghĩa do áp mặc định lặp lại |

Bảng này là **một hợp đồng minh họa**. Nếu mã `orderId` phân biệt khoảng trắng, không được tự ý cắt khoảng trắng. Nếu nguồn dùng mã vùng phân biệt chữ hoa/thường, cũng không được tự động uppercase. Mục tiêu của chuẩn hóa là áp dụng **quy tắc đã được chủ sở hữu dữ liệu đồng ý**, không phải sửa cho dữ liệu “trông đẹp hơn”.

### 2.1. Một dạng chuẩn cần có đặc tính gì?

- **Rõ ràng:** mỗi trường có miền giá trị được chấp nhận, kiểu dữ liệu, encoding, múi giờ, đơn vị và quy tắc xử lý null/thiếu trường.
- **Ổn định:** dữ liệu đầu ra luôn thuộc tập các giá trị mà cùng phép chuẩn hóa sẽ giữ nguyên.
- **Có thể kiểm chứng:** các quy tắc được diễn đạt thành ví dụ đầu vào → đầu ra và bất biến.
- **Có phiên bản:** thay đổi cách chuẩn hóa có thể đổi khóa join hoặc nhóm tổng hợp, nên cần `normalizationVersion` để truy vết và quyết định backfill.
- **Giữ dấu vết hợp lý:** nếu có áp dụng mặc định, sửa chữ, loại bỏ khoảng trắng hay mã hóa lại, ghi được lý do và giá trị nguồn khi cần điều tra.

## 3. Ba thuộc tính cần phân biệt

| Thuộc tính | Diễn giải | Kiểm tra ví dụ |
| --- | --- | --- |
| **Determinism – tính xác định** | Cùng dữ liệu, phiên bản quy tắc và tham số thì một lần gọi cho cùng kết quả | Hai lời gọi `N(x)` độc lập cho kết quả bằng nhau |
| **Idempotence – tính lũy đẳng** | Chuẩn hóa đầu ra đã chuẩn không làm đổi kết quả | `N(N(x)) = N(x)` |
| **Replay safety – an toàn khi phát lại** | Chạy lại toàn pipeline không nhân đôi kết quả và tác dụng phụ | Cùng sự kiện gửi lại không tăng doanh thu hai lần |

Một hàm thêm hậu tố cố định `normalize(x) = x + "-OK"` là **xác định** nhưng **không lũy đẳng**. Một hàm tạo timestamp `normalizedAt = Instant.now()` trong dữ liệu chuẩn có thể làm hai lần chạy khác nhau; ngay cả khi mã khu vực giống nhau, toàn bộ record vẫn khác nhau. Một phép chuẩn hóa chuỗi hoàn toàn lũy đẳng cũng **không làm cho** thao tác `INSERT` vô điều kiện vào bảng kết quả trở nên an toàn trước retry.

Ngoài ra, **lũy đẳng không có nghĩa có thể đảo ngược**. Hai biểu diễn `"Hcm"` và `" hcm "` có thể cùng thành `"HCM"`; thông tin cách viết gốc sẽ mất nếu không lưu raw data. Phép chuẩn hóa có thể mang tính nhiều-đến-một một cách có chủ đích, nhưng trước khi áp dụng cho **khóa định danh**, phải chắc chắn việc hợp nhất này không làm trộn hai thực thể khác nhau.

## 4. Chọn phép chuẩn hóa sao cho chạy lại vẫn đúng

### 4.1. Chuỗi, khoảng trắng, Unicode và mã định danh

Ví dụ quy tắc cho **mã khu vực**:

1. Chỉ chấp nhận đầu vào kiểu chuỗi, không tự ép số hoặc boolean thành chuỗi.
2. Đưa chuỗi về dạng Unicode **NFC** nếu hợp đồng cho phép.
3. Loại khoảng trắng đầu/cuối bằng `strip()`.
4. Đổi mã sang chữ hoa bằng `toUpperCase(Locale.ROOT)` để kết quả không phụ thuộc locale mặc định của máy.
5. Kiểm tra mã sau chuẩn hóa có trong **danh mục khu vực được chốt phiên bản**.

Khi kết quả đã là `"HCM"`, việc chạy lại năm bước này không thay đổi nó. Trong thực tế, **NFC và NFKC không tương đương**: NFKC có thể gộp ký tự tương thích và đổi ý nghĩa của một số mã. Không dùng NFKC hoặc quy tắc bỏ dấu chỉ vì muốn hợp nhất nhiều chuỗi; phải xác định nghiệp vụ có cho phép hay không.

Đối với tên hiển thị, đơn vị hay địa chỉ, dấu cách bên trong có thể có ý nghĩa. Quy tắc thay toàn bộ khoảng trắng có thể làm sai nội dung. Ngay cả một quy tắc có vẻ đơn giản như:

~~~java
String once = raw.replace("  ", " ");
~~~

vẫn có thể **không lũy đẳng**: bốn dấu cách liền nhau thành hai dấu cách sau một lượt, rồi thành một dấu cách ở lượt tiếp theo. Nếu hợp đồng thực sự yêu cầu gộp mọi chuỗi khoảng trắng, hãy dùng thuật toán cho ra kết quả chuẩn ngay trong một lượt và kiểm thử cả đầu vào có nhiều khoảng trắng. Không áp một quy tắc cho tất cả các trường.

### 4.2. Số, tiền tệ và đơn vị

Với dữ liệu tiền, số lượng hoặc trọng lượng, cần phân biệt **parse**, **đổi đơn vị**, **làm tròn** và **biểu diễn chuẩn**:

- Chuỗi `"1,234.50"` có thể hiểu là một nghìn hai trăm ba mươi tư phẩy năm mươi trong locale này nhưng có thể sai cách hiểu ở locale khác. Cần chốt locale/format tại bước đọc.
- Nếu đơn vị đầu vào là gram còn đầu ra là kilogram, không được cứ mỗi lượt chạy lại chia cho 1.000. Sau lượt đầu, đơn vị phải được thể hiện bằng kiểu dữ liệu hoặc trường rõ ràng để phép chuyển đổi không lặp vô hạn.
- Với tiền tệ cần chính xác, dùng `BigDecimal` hoặc số nguyên của đơn vị nhỏ nhất theo hợp đồng. Không đổi qua `double` rồi làm tròn ở nhiều bước.
- Nếu hợp đồng đòi hai chữ số thập phân, có thể dùng `setScale(2, RoundingMode.UNNECESSARY)` để **từ chối giá trị đòi hỏi làm tròn**, hoặc quy định rõ phương pháp làm tròn, **vị trí được làm tròn** và phiên bản luật.

Ví dụ `120.0` và `120.00` có cùng giá trị toán học nhưng `BigDecimal.equals()` phân biệt **scale**. Sau khi cùng được đưa về `120.00`, cả giá trị và scale ổn định. Không nên dùng thay đổi scale ngẫu nhiên trong bước tổng hợp nếu đầu ra yêu cầu so sánh bản ghi chính xác.

### 4.3. Thời gian và múi giờ

Đầu vào `2026-11-29T09:15:00+07:00` và `2026-11-29T02:15:00Z` biểu diễn **cùng một thời điểm**; có thể đưa về `Instant.parse("2026-11-29T02:15:00Z")`. Nếu sau đó lại coi một `Instant` là giờ địa phương rồi gắn tiếp offset +07:00, timestamp sẽ lệch bảy giờ.

Cần tách rõ các trường mang nghĩa **thời điểm tuyệt đối** (`Instant`), **ngày/giờ địa phương** (`LocalDateTime`), **ngày nghiệp vụ** (`LocalDate`) và **múi giờ** (`ZoneId`). Các khoảng thời gian theo tuần/ngày cần chính sách xử lý múi giờ và giờ mùa hè phù hợp nguồn; không được dùng múi giờ mặc định của máy.

### 4.4. Null, thiếu trường và giá trị mặc định

Với sự kiện JSON, `{"region":null}` khác với `{}`. Nếu hợp đồng cho phép mặc định `region = "UNKNOWN"` khi **thiếu** nhưng coi null tường minh là lỗi, parser phải giữ được trạng thái hiện diện trước khi tạo record chuẩn. Sau khi mặc định hóa, cần lưu `defaultApplied` hoặc thông tin provenance nếu nghiệp vụ muốn đo tỷ lệ dữ liệu bị thiếu.

**Không được mặc định lần nữa trên giá trị đã chuẩn hóa.** Ví dụ một bước khác thấy `"UNKNOWN"` rồi thay bằng `"HCM"` sẽ biến nhóm không xác định thành dữ liệu khu vực giả. Khi nhận sự kiện cập nhật một phần, thiếu trường có thể mang nghĩa **giữ nguyên** chứ không phải gán mặc định như khi tạo mới.

### 4.5. Dedup, khóa join và phiên bản danh mục

Một phép chuẩn hóa khóa như viết hoa, loại dấu gạch hoặc bỏ tiền tố có thể làm **hai ID khác nhau trở thành một**. Trước khi dùng khóa đã chuẩn hóa để join hoặc dedup, cần xác nhận tính tương đương thực thể. Với bảng tham chiếu vùng hoặc đơn vị, phải cố định phiên bản danh mục hoặc tra cứu theo thời điểm hiệu lực.

Nếu mã cũ `"SG"` được ánh xạ thành `"HCM"` ở phiên bản bảng khu vực v2 nhưng giữ là `"SG"` ở v1, hai lần xử lý theo hai phiên bản là **hai hợp đồng khác nhau**. Không nên dùng bảng tham chiếu “mới nhất” rồi yêu cầu chạy lại dữ liệu lịch sử với kết quả giống hệt.

## 5. Minh họa Java 17: một hàm chuẩn hóa thuần và lũy đẳng

Ví dụ này nhận dữ liệu đã được parse thành kiểu Java, chưa chuẩn hóa chuỗi và biểu diễn `BigDecimal`. Hợp đồng minh họa quy định:

- `orderId` được đưa về NFC và `strip()` nhưng **giữ phân biệt hoa/thường**.
- `region` được đưa về NFC, `strip()`, chữ hoa không phụ thuộc locale và thuộc tập `HCM`, `HN`, `DN`.
- `amount` có giá trị không âm, biểu diễn hai chữ số thập phân. Giá trị có phần thập phân vượt quá mức cho phép sẽ bị từ chối thay vì làm tròn ngầm.
- `occurredAt` đã được parser giải mã thành `Instant`, không chuyển múi giờ lại.
- Hàm không gọi đồng hồ, API, database, không thay đổi record đầu vào và không tạo ID ngẫu nhiên.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.text.Normalizer;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public final class IdempotentNormalization {
    private IdempotentNormalization() {}

    public record Order(
            String orderId,
            String region,
            BigDecimal amount,
            Instant occurredAt) {}

    private static final Set<String> REGIONS = Set.of("HCM", "HN", "DN");

    private static String canonicalId(String value) {
        Objects.requireNonNull(value, "orderId");
        String result = Normalizer.normalize(
                value, Normalizer.Form.NFC).strip();
        if (result.isEmpty()) {
            throw new IllegalArgumentException("Blank orderId");
        }
        return result;
    }

    private static String canonicalRegion(String value) {
        Objects.requireNonNull(value, "region");
        String result = Normalizer.normalize(
                value, Normalizer.Form.NFC)
                .strip().toUpperCase(Locale.ROOT);
        if (!REGIONS.contains(result)) {
            throw new IllegalArgumentException("Unknown region: " + result);
        }
        return result;
    }

    // N nhận và trả cùng kiểu Order để có thể kiểm tra N(N(x)).
    public static Order normalize(Order input) {
        Objects.requireNonNull(input, "input");
        BigDecimal amount = Objects.requireNonNull(
                input.amount(), "amount")
                .setScale(2, RoundingMode.UNNECESSARY);
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Negative amount");
        }

        return new Order(
                canonicalId(input.orderId()),
                canonicalRegion(input.region()),
                amount,
                Objects.requireNonNull(input.occurredAt(), "occurredAt"));
    }

    public static SortedMap<String, BigDecimal> sumByRegion(
            List<Order> input) {
        Map<String, BigDecimal> amounts = input.stream()
                .map(IdempotentNormalization::normalize)
                .collect(Collectors.groupingBy(
                        Order::region,
                        TreeMap::new,
                        Collectors.reducing(
                                BigDecimal.ZERO.setScale(2),
                                Order::amount,
                                BigDecimal::add)));
        return Collections.unmodifiableSortedMap(new TreeMap<>(amounts));
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order(
                        "  DH01  ", " hcm ",
                        new BigDecimal("120.0"),
                        Instant.parse("2026-11-29T02:15:00Z")),
                new Order(
                        "DH02", "HCM",
                        new BigDecimal("5.50"),
                        Instant.parse("2026-11-29T02:20:00Z")));

        Order first = normalize(orders.get(0));
        if (!first.equals(normalize(first))) {
            throw new AssertionError("Normalization is not idempotent");
        }

        System.out.println(first);
        System.out.println(sumByRegion(orders)); // {HCM=125.50}
    }
}
~~~

Kết quả chuẩn của đơn đầu tiên là `orderId = "DH01"`, `region = "HCM"`, `amount = 120.00` và `occurredAt` giữ nguyên. Gọi `normalize(first)` trả về record bằng `first`, kể cả scale của `BigDecimal`. Trong `sumByRegion`, mọi bản ghi đi qua chuẩn hóa trước khi gom nhóm; cộng số tiền bằng `BigDecimal` giúp tránh các sai khác dấu phẩy động thường gặp.

**Giới hạn của ví dụ:** danh mục khu vực đang cố định trong code để làm rõ luật. Hệ thống thực nên gắn nó với một phiên bản danh mục có thể phục hồi. Dữ liệu đầu vào đã được parse sang `Instant` và `BigDecimal` đúng hợp đồng; lỗi thiếu trường, sai kiểu và các dạng ngày không hợp lệ phải được xử lý ở bước parse/validation. Nếu cần phân biệt missing với explicit null, dùng kiểu bao trạng thái hoặc metadata riêng thay vì gộp cả hai vào một field Java null. Hàm từ chối bản ghi lỗi; tầng ingestion có thể bắt lỗi theo từng bản ghi để đưa vào quarantine thay vì làm cả lô thất bại.

## 6. Những cách chuẩn hóa dễ phá vỡ tính lũy đẳng

| Cách làm | Điều xảy ra khi lặp | Cách thiết kế phù hợp |
| --- | --- | --- |
| `id + "-OK"` ở mỗi lượt | Hậu tố bị nối thêm liên tục | Kiểm tra dạng chuẩn, hoặc tách trạng thái xử lý ra khỏi ID |
| Mỗi lượt thay đúng hai dấu cách thành một | Nhiều dấu cách vẫn còn sau lượt đầu | Dùng thuật toán đưa về dạng chuẩn ngay trong một lượt |
| Mỗi lượt chia `amount` cho 100 để đổi đơn vị | Giá trị bị chia nhiều lần | Thể hiện đơn vị trong kiểu dữ liệu, chuyển sang kiểu đích một lần |
| Mỗi lượt lấy thời gian hiện tại | Dữ liệu chuẩn thay đổi theo thời điểm chạy | Giữ timestamp nguồn; để thời gian thực thi trong metadata ngoài dữ liệu chuẩn |
| Tự động đổi `NULL` sang một mã vùng thật | Làm sai miền dữ liệu và tỷ lệ theo vùng | Định nghĩa trạng thái thiếu và quy tắc mặc định riêng, có provenance |
| Làm tròn trong mỗi bước trung gian | Có thể tích lũy sai số khi đổi quy tắc/thứ tự | Dùng độ chính xác phù hợp; làm tròn tại ranh giới được hợp đồng quy định |
| Hash bằng salt ngẫu nhiên mới mỗi lần | Kết quả mã hóa/hash khác nhau | Nếu nghiệp vụ cần dạng ổn định, chốt cách tạo khóa và quản trị phiên bản salt |
| Join với bảng mã “mới nhất” | Cùng đầu vào cũ có thể sinh vùng mới | Cố định phiên bản bảng mã hoặc truy vấn theo thời điểm hiệu lực |
| Xóa dấu vết dữ liệu gốc sau khi sửa | Không giải thích được sai lệch khi chạy lại | Lưu raw input hoặc provenance cần thiết theo chính sách dữ liệu |

Cũng cần phân biệt **bước chỉ chuẩn hóa giá trị** với **bước có hiệu ứng phụ**. Một hàm `normalize(x)` thuần, lũy đẳng có thể được gọi nhiều lần an toàn trên cùng dữ liệu. Nhưng việc ghi một log audit, tăng bộ đếm, phát sự kiện hoặc gọi API mỗi lần gọi vẫn có thể tạo trùng. Hãy để các hành động đó ở ranh giới xử lý riêng, có khóa và chính sách retry rõ ràng.

## 7. Thiết kế thứ tự các bước trong pipeline

Một cách chia ranh giới hữu ích là:

1. **Đọc nguồn và ghi nhận trạng thái thô:** bảo toàn khóa nào thiếu, khóa nào null, encoding, đơn vị và định danh sự kiện.
2. **Parse/validate:** kiểm tra kiểu, giá trị bắt buộc, dữ liệu không hợp lệ, ranh giới thời gian và danh mục được phép.
3. **Normalize:** áp dụng hàm xác định, đưa từng giá trị hợp lệ về dạng chuẩn và kiểm tra `N(N(x)) = N(x)`.
4. **Khử trùng theo khóa sự kiện hoặc phiên bản:** xử lý bản ghi được gửi lại và xung đột theo hợp đồng. Chuẩn hóa khóa không thay thế chính sách nhận diện một sự kiện duy nhất.
5. **Filter/join:** áp dụng điều kiện nghiệp vụ và ghép dữ liệu theo khóa chuẩn đã được chấp nhận; kiểm tra join không vô tình nhân bản bản ghi.
6. **Group/aggregate:** tính số lượng và tổng trên các bản ghi đủ điều kiện; kiểm tra bất biến và mẫu số.
7. **Ghi đầu ra:** upsert, replace hoặc commit theo khóa nghiệp vụ/phiên bản ổn định; công bố kèm phiên bản quy tắc và nguồn dữ liệu.

Thứ tự giữa chuẩn hóa và khử trùng có thể phụ thuộc nguồn. Ví dụ phải kiểm tra event ID ở dạng nguồn **trước khi** thay đổi chuỗi nếu quy tắc chuyển đổi có thể hợp nhất các ID khác nhau. Quy tắc thực tế cần trả lời: *khóa nào định danh sự kiện, khóa nào định danh thực thể, và khóa nào chỉ là thuộc tính phân nhóm?*

### Minh họa lỗi khi join

Bảng đơn hàng ghi `region = " hcm "`, còn danh mục khu vực ghi `region = "HCM"`. Nếu không chuẩn hóa theo cùng hợp đồng, inner join có thể không khớp và bỏ mất đơn hợp lệ. Ngược lại, nếu áp dụng quy tắc “xóa hết ký tự không phải chữ số” lên `orderId`, các mã `A-12` và `B-12` đều có thể thành `12`, khiến join nhầm hai đơn độc lập.

Do đó, **tính lũy đẳng là điều kiện cần cho phép chuẩn hóa ổn định, nhưng chưa đủ cho tính đúng nghiệp vụ**. Cần thêm điều kiện bảo toàn định danh, kiểu, đơn vị và miền giá trị.

## 8. Khi chạy bằng batch, streaming hoặc xử lý phân tán

### 8.1. Batch và backfill

Job batch thường đọc một snapshot dữ liệu rồi chuẩn hóa trước khi tổng hợp. Khi chạy lại cùng snapshot, cùng `normalizationVersion`, cùng bảng tham chiếu và cùng tham số, cần nhận cùng các bản ghi chuẩn. Nếu chuẩn hóa lại từ **bảng đã chuẩn**, điều kiện `N(N(x)) = N(x)` giúp tránh biến dạng.

Tuy nhiên, việc backfill dữ liệu lịch sử theo phiên bản quy tắc mới có thể làm thay đổi kết quả một cách hợp lệ. Ví dụ danh mục mới gộp hai mã vùng. Khi đó cần phát hành `resultVersion` mới hoặc đối soát tác động, không coi đây là retry thuần của phiên bản cũ.

### 8.2. Streaming, sự kiện lặp và trạng thái

Consumer có thể nhận cùng sự kiện nhiều lần do retry và khôi phục từ checkpoint. Chuẩn hóa lũy đẳng giúp giá trị của một sự kiện ổn định, nhưng **không ngăn bộ tổng hợp cộng lặp hai lần**. Để an toàn, cần event ID/version làm khóa dedup, trạng thái tổng hợp có checkpoint nhất quán với offset nguồn và sink hỗ trợ thao tác lũy đẳng hoặc giao dịch phù hợp.

Ví dụ một sự kiện `event_id = E07` có `amount = 120.0`. Sau chuẩn hóa, `amount = 120.00` ở mọi lần nhận. Nếu ứng dụng thực hiện `sum = sum + 120.00` mỗi khi nhận E07, hai lần phát lại vẫn tạo `240.00`. Phải nhận diện E07 đã xử lý, hoặc thay thế kết quả theo khóa ổn định, hoặc có cơ chế ghi exactly-once trong phạm vi hệ thống hỗ trợ.

Khi xử lý theo cửa sổ thời gian, thời điểm sự kiện phải được chuẩn hóa nhất quán trước khi phân cửa sổ. Sự kiện đến muộn có thể thay đổi kết quả của cửa sổ; cần watermark, chính sách late data và phiên bản điều chỉnh, chứ không thể trông cậy vào tính lũy đẳng của chuẩn hóa để giải quyết độ trễ.

### 8.3. Phân tán, song song và điều tiết tải

Các worker hoặc partition phải sử dụng **cùng phiên bản quy tắc, danh mục, locale, múi giờ và chính sách lỗi**. Nếu một worker chuẩn hóa `"hcm"` thành `"HCM"` còn worker khác giữ `"hcm"`, cùng dữ liệu sẽ rơi vào hai nhóm khi tổng hợp.

Thay thứ tự xử lý không được làm thay đổi dạng chuẩn của từng bản ghi. Với phép tổng hợp số thực dấu phẩy động, thứ tự cộng song song có thể ảnh hưởng bit kết quả; cần dùng số học chính xác cho tiền hoặc xác định sai số cho phép. Khi downstream chậm, backpressure giới hạn số bản ghi đang xử lý; retry và tái cân bằng không được tạo thêm thay đổi từ cùng bản ghi.

Các phép chuẩn hóa tốn CPU (Unicode, kiểm tra mã, parse thời gian) có thể được đo lường, tối ưu hoặc cache **theo dữ liệu đầu vào và phiên bản quy tắc**. Cache không được dùng phiên bản bảng mã mới cho một bản ghi cần tái lập theo luật cũ.

## 9. Kiểm thử đúng: một lượt, nhiều lượt và thay đổi môi trường

Chỉ viết vài ví dụ `" hcm " -> "HCM"` chưa đủ. Phải kiểm chứng **điểm cố định** của phép chuẩn hóa, dữ liệu không hợp lệ và các thuộc tính quan trọng của kết quả.

| Nhóm kiểm thử | Đầu vào / thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Khoảng trắng đầu/cuối | `" hcm "` | `"HCM"`; chạy lại không đổi |
| Chữ hoa/thường | `"Hcm"` và `"HCM"` | Cùng `"HCM"` nếu hợp đồng cho phép |
| Nhiều khoảng trắng | `"A    B"` cho trường được phép gộp khoảng trắng | Đưa về dạng chuẩn trong một lượt, lượt hai không đổi |
| ID phân biệt chữ hoa | `"dh01"` và `"DH01"` | Vẫn khác nếu luật ID không cho viết hoa |
| Unicode NFC | Hai chuỗi tương đương chuẩn tắc | Cho cùng dạng NFC nếu hợp đồng cho phép |
| Null/missing/empty | Các trạng thái JSON khác nhau | Không tự gộp sai; lỗi hoặc mặc định đúng điều kiện |
| Tiền có scale khác | `120.0`, `120.00` | Cùng biểu diễn `120.00` nếu nghiệp vụ chốt scale 2 |
| Tiền vượt độ chính xác | `120.005` | Từ chối hoặc làm tròn theo quy tắc được phê duyệt |
| Mốc thời gian có offset khác | Hai chuỗi cùng một instant | Sau parse/normalize biểu diễn cùng thời điểm |
| Mã vùng ngoài danh mục | `"ABC"` | Phân loại lỗi; không tự chọn khu vực khác |
| Chạy N hai lần | `N(N(x))` | Bằng `N(x)` |
| Chạy N nhiều lần | `N^k(x)` với k lớn hơn 1 | Cùng kết quả như một lần đối với đầu vào hợp lệ |
| Thay thứ tự hoặc partition | Cùng bộ bản ghi, khác lịch thực thi | Cùng kết quả chuẩn theo khóa nghiệp vụ |
| Thay locale mặc định | Môi trường hệ điều hành khác | Không thay đổi mã chuẩn nếu dùng Locale.ROOT theo hợp đồng |
| Đổi danh mục/version | Cùng bản ghi, luật mới | Thay đổi có phiên bản và được đánh giá là phép xử lý khác |
| Retry ghi sink | Cùng event ID nhiều lần | Không tạo output trùng hoặc cộng lặp |

### 9.1. Kiểm thử tính chất (property-based / metamorphic)

Với tập dữ liệu hợp lệ, tạo nhiều biến thể cùng nghĩa: khoảng trắng ở hai đầu, cách viết hoa/thường được phép, biểu diễn tiền có scale khác, hoặc timestamp có offset khác nhưng cùng instant. Kiểm tra:

\[
N(x) = N(N(x)) = N(N(N(x)))
\]

Nếu hợp đồng cho phép hai biểu diễn `a` và `b` tương đương ngữ nghĩa, kiểm tra `N(a) = N(b)`. Nhưng **không** tự yêu cầu mọi chuỗi khác nhau cho cùng kết quả: điều đó có thể hợp nhất những ID không được phép hợp nhất.

Với dữ liệu đã chuẩn, kiểm tra **giữ nguyên khóa**, miền giá trị, thứ tự thời gian theo `Instant`, số bản ghi và tổng tiền sau chuẩn hóa theo bất biến nghiệp vụ. Với lỗi, kiểm tra nhiều lần áp dụng cùng luật cho cùng input lỗi luôn đưa ra **cùng phân loại lỗi**, không lúc hợp lệ lúc không.

### 9.2. Ví dụ test ngắn cho hàm Java ở trên

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

var time = Instant.parse("2026-11-29T02:15:00Z");
var raw = new IdempotentNormalization.Order(
        "  DH01  ", " hcm ", new BigDecimal("120.0"), time);
var normalized = IdempotentNormalization.normalize(raw);

assert normalized.equals(IdempotentNormalization.normalize(normalized));
assert normalized.region().equals("HCM");
assert normalized.orderId().equals("DH01");
assert normalized.amount().equals(new BigDecimal("120.00"));

var all = List.of(raw, normalized);
assert all.stream().map(IdempotentNormalization::normalize)
        .allMatch(normalized::equals);
~~~

Đây là đoạn kiểm tra minh họa; để chạy độc lập, đặt các câu lệnh trong một phương thức hoặc môi trường JShell. Trong sản phẩm nên dùng JUnit và không chỉ dựa vào Java `assert`, vì assertion có thể bị tắt khi chạy JVM thông thường.

## 10. Hợp đồng chuẩn hóa cần lưu những gì?

Một mô tả ngắn có thể dùng để trao đổi giữa người sở hữu dữ liệu, lập trình viên và nhóm kiểm chứng:

~~~yaml
normalization:
  name: normalize_order
  version: "2.1"
  input_schema: order-raw-v3
  output_schema: order-canonical-v2
  time_zone_policy: "timestamps-with-offset -> Instant"
  id_policy: "Unicode NFC + strip; preserve case"
  region_policy: "Unicode NFC + strip + upper(Locale.ROOT)"
  region_catalog_version: "regions-v5"
  amount_unit: "agreed currency unit"
  amount_scale: 2
  amount_precision_policy: reject_if_rounding_required
  missing_null_policy: "handled explicitly before canonicalization"
  rejected_record_policy: "quarantine with reason and raw reference"
  guarantees:
    - "N(N(x)) == N(x) for accepted records"
    - "same input + contract version + catalog version => same output"
    - "event id and original data lineage retained outside canonical fields"
~~~

Trong triển khai thật, dữ liệu mô tả phải liên kết tới phiên bản luật/schema/danh mục có thể tra cứu lại, không chỉ là nhãn văn bản. Khi kết quả được dùng để **join và tổng hợp**, nên công bố số lượng input, accepted, rejected, defaulted, số khóa bị xung đột và số bản ghi sau dedup. Bất biến đối soát phải phù hợp với việc một event có thể bị gửi lại hoặc một bản ghi bị quarantine.

## 11. Bài thực hành: phát hiện phép chuẩn hóa không an toàn

Cho một pipeline nhận ba bản ghi với giá trị `region` lần lượt là `" hcm "`, `"HCM"` và `"hn"`. Quy tắc chuẩn hóa được duyệt: bỏ khoảng trắng đầu/cuối, viết hoa theo `Locale.ROOT`, kiểm tra mã thuộc `HCM` hoặc `HN`. Mỗi bản ghi có event ID duy nhất; pipeline tổng hợp số đơn theo vùng.

**Câu hỏi 1:** Sau chuẩn hóa một lần, các vùng là gì? — `HCM, HCM, HN`. Kết quả đếm đúng là **HCM: 2, HN: 1**.

**Câu hỏi 2:** Khi chuẩn hóa lại chính ba bản ghi đã chuẩn, kết quả có được thay đổi không? — **Không**; mọi mã đã thuộc dạng chuẩn. Nếu kết quả thay đổi, phép chuẩn hóa vi phạm `N(N(x)) = N(x)`.

**Câu hỏi 3:** Nếu consumer nhận lại bản ghi `event_id = E01` hai lần, tính lũy đẳng có đảm bảo HCM vẫn là 2 không? — **Không tự động**. Cả hai lần chuẩn hóa vẫn cho HCM nhưng thao tác cộng dồn có thể đưa HCM thành 3; cần dedup hoặc sink/aggregation có chính sách replay an toàn.

**Câu hỏi 4:** Nếu ngày mai danh mục mới đổi `HN` thành `HA_NOI`, liệu chạy lại cùng dữ liệu theo phiên bản mới phải cho kết quả cũ? — **Không bắt buộc**. Đây là **thay đổi luật có phiên bản**; cần đánh giá và công bố ảnh hưởng. Muốn tái lập báo cáo cũ phải dùng phiên bản danh mục/quy tắc cũ.

**Câu hỏi 5:** Nếu ai đó đề xuất bỏ toàn bộ dấu gạch khỏi order ID để “dễ join”, cần hỏi gì? — Hỏi **liệu hai ID khác nhau có thể bị gộp thành một hay không**, hệ nguồn định danh ra sao, và cách đo tỉ lệ xung đột. Chỉ áp dụng nếu chủ sở hữu dữ liệu xác nhận phép biến đổi bảo toàn định danh.

Trước khi đưa một bước chuẩn hóa vào pipeline, hãy trả lời rõ: **đầu vào hợp lệ là gì, dạng chuẩn là gì, quy tắc phiên bản nào áp dụng, N(N(x)) có bằng N(x) không, và khi retry ai chịu trách nhiệm tránh ghi/cộng trùng?** Khi các điều kiện này có thể kiểm thử, việc chuẩn hóa sẽ không làm biến dạng dữ liệu chỉ vì hệ thống phải xử lý lại trên batch, streaming hoặc môi trường phân tán.
