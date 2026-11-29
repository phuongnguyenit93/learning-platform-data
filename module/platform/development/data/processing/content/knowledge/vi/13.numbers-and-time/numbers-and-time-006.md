# Đơn vị tiền tệ và đơn vị đo trong phép tổng hợp

Một pipeline DATA_PROCESSING có thể nhận các đơn hàng từ nhiều quốc gia và nhiều hệ thống kho. Nguồn A ghi doanh thu bằng USD, nguồn B ghi bằng VND; kho thứ nhất ghi khối lượng theo gram (`g`), kho thứ hai theo kilogram (`kg`). Nếu chương trình chỉ nhìn vào kiểu dữ liệu `BigDecimal` hoặc `long` rồi gọi `sum()`, các con số có thể cộng được **về cú pháp** nhưng lại sai **về ngữ nghĩa**. Ví dụ, `12,50 USD + 250.000 VND` không phải một tổng tiền hợp lệ khi chưa có tỷ giá và quy tắc quy đổi; `750 g + 1,25 kg` phải được đưa về một đơn vị thống nhất trước khi cộng.

Bài học thuộc chương **Số và thời gian** của module **DATA_PROCESSING**. Mục tiêu là giữ đúng **đơn vị và thứ nguyên của dữ liệu** xuyên suốt chuẩn hóa, lọc, biến đổi, nhóm, join và tổng hợp bằng Java Collections/Stream API; đồng thời nhận diện các rủi ro về độ chính xác số học, thời điểm áp dụng tỷ giá, cửa sổ thời gian, trạng thái, batch, streaming, phân tán và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **giá trị số**, **đơn vị đo**, **thứ nguyên**, **loại tiền tệ** và **đơn vị của kết quả tổng hợp**.
2. Xác định khi nào được cộng trực tiếp, khi nào phải đổi đơn vị và khi nào cần tách nhóm.
3. Sử dụng `BigDecimal`, `Currency`, `RoundingMode` và các kiểu dữ liệu có đơn vị để giảm lỗi số học.
4. Thiết kế phép đổi đơn vị khối lượng, thể tích hoặc năng lượng theo quy tắc đã xác nhận, tránh làm mất đơn vị nguồn.
5. Tính doanh thu theo từng loại tiền, hoặc quy đổi sang đồng tiền báo cáo bằng tỷ giá **có thời điểm hiệu lực và phiên bản**.
6. Phân biệt tổng, trung bình, tỷ lệ, đơn giá và các phép đo không thể cộng trực tiếp.
7. Xây dựng kiểm chứng cho batch, streaming và xử lý phân tán, kể cả lỗi làm tròn, dữ liệu đến muộn và retry.

## 2. Con số không đủ để xác định ý nghĩa

Xem các giá trị sau:

| Dữ liệu nguồn | Kiểu lưu nếu chỉ nhìn cú pháp | Thông tin ngữ nghĩa còn thiếu |
|---|---|---|
| `12.50` | `BigDecimal` | 12,50 **USD**, **EUR** hay đơn vị khác? |
| `250000` | `long` | 250.000 **VND**, **đồng nhỏ nhất**, hay một số đếm? |
| `750` | `int` | 750 **g**, **kg**, **mL** hay **đơn vị sản phẩm**? |
| `1.25` | `BigDecimal` | 1,25 **kg** hay **lít**? |
| `0.05` | `double` | Tỷ lệ 5%, 0,05 USD/đơn vị hay 0,05 kg? |
| `2026-11-29T10:00:00Z` | `String` | Một mốc thời gian, không phải khoảng thời gian có thể cộng vào tiền |

Một phép tổng hợp tốt không chỉ có biểu thức:

```text
SUM(value)
```

mà phải có một hợp đồng đầy đủ:

```text
SUM(value có cùng thứ nguyên và cùng đơn vị chuẩn)
  theo nhóm và phạm vi thời gian đã định nghĩa
  với chính sách thiếu dữ liệu, làm tròn, overflow và phiên bản rõ ràng.
```

Trong ứng dụng thực tế, **metadata đơn vị phải đi cùng số liệu**. Không nên suy đơn vị từ việc một cột tên `amount`, từ máy chủ triển khai ở Việt Nam, hoặc từ cách hiển thị dấu phẩy/dấu chấm.

### 2.1. Thứ nguyên và đơn vị không giống nhau

**Thứ nguyên** mô tả loại đại lượng: khối lượng, chiều dài, thời gian, năng lượng, tiền, số lượng sự kiện. **Đơn vị** biểu diễn một giá trị thuộc thứ nguyên đó: `g` và `kg` đều đo khối lượng; `Wh` và `kWh` đều đo năng lượng.

| Đại lượng | Đơn vị có thể quy đổi trực tiếp | Có được cộng sau quy đổi? |
|---|---|---|
| Khối lượng | g ↔ kg | Có, nếu cùng nghĩa nghiệp vụ |
| Chiều dài | cm ↔ m | Có |
| Năng lượng | Wh ↔ kWh | Có |
| Thể tích | mL ↔ L | Có |
| Tiền | USD ↔ VND | **Chỉ sau khi** có tỷ giá hợp lệ và hợp đồng quy đổi |
| Khối lượng và thể tích | kg ↔ L | Không thể đổi tổng quát nếu không biết mật độ/chất |
| Số sản phẩm và khối lượng | item ↔ kg | Không thể đổi tổng quát nếu thiếu định mức khối lượng theo sản phẩm |
| Nhiệt độ tuyệt đối | °C ↔ K | Có thể đổi thang đo nhưng **không cộng nhiệt độ** như một đại lượng mở rộng |

Một số phép quy đổi có thể cần **offset** chứ không chỉ nhân hệ số, như `°C ↔ K` cho nhiệt độ tuyệt đối. Khi cộng hoặc lấy trung bình nhiệt độ, phải dùng hợp đồng đo cụ thể; không thể lấy quy tắc chuyển đổi đơn vị khối lượng áp dụng nguyên xi.

## 3. Khi nào phép SUM có ý nghĩa?

Điều kiện tối thiểu để cộng các giá trị:

1. Các đại lượng có **cùng thứ nguyên**.
2. Chúng đã được đưa về **cùng đơn vị chuẩn**, hoặc đang ở cùng đơn vị.
3. Các bản ghi được phép đóng góp theo **cùng quy tắc nghiệp vụ**, ví dụ chỉ đơn đã thanh toán.
4. Không nhân đôi bản ghi vì join một-nhiều hoặc retry; nếu có bút toán hoàn tiền, quy tắc dấu âm/dương đã xác định.
5. Cùng phạm vi nhóm và cửa sổ thời gian phù hợp với câu hỏi cần trả lời.

Ví dụ:

```text
750 g + 1,25 kg
= 0,750 kg + 1,25 kg
= 2,000 kg
```

Nhưng:

```text
12,50 USD + 250.000 VND = ?   (không được phép cộng trực tiếp)
12,50 USD + 7,25 USD = 19,75 USD
```

Một phép `SUM` trên cột `amount` chỉ chính xác nếu tất cả giá trị thực sự cùng loại tiền hoặc đã được quy đổi theo cùng hợp đồng. Với SQL hay Java, việc cú pháp hợp lệ **không chứng minh** tổng tiền có ý nghĩa.

## 4. Hợp đồng tiền tệ: amount, currency và đơn vị nhỏ nhất

Có hai cách biểu diễn tiền phổ biến:

| Biểu diễn | Ví dụ | Ưu điểm | Rủi ro cần kiểm soát |
|---|---|---|---|
| `BigDecimal` theo đơn vị chính | `12.50` với `USD` | Phù hợp số thập phân chính xác, dễ diễn giải | Phải định nghĩa scale/rounding và currency |
| Số nguyên theo đơn vị nhỏ nhất | `1250` cent cho `12.50 USD` | Cộng nhanh, không có lỗi nhị phân của `double` | Hệ số đổi theo tiền tệ; `long` có thể overflow |

**Không có quy tắc “mọi loại tiền đều nhân 100”.** USD thường có hai chữ số thập phân ở đơn vị nhỏ nhất, nhưng VND trong biểu diễn tiêu chuẩn thông dụng có thể có scale 0; các đơn vị tiền khác có scale khác. Đơn vị nhỏ nhất theo metadata tiền tệ cũng chưa nhất thiết phản ánh chính sách thanh toán tiền mặt hoặc làm tròn của doanh nghiệp. Cần lưu **mã tiền tệ**, **scale hoặc đơn vị lưu** theo hợp đồng và **phiên bản quy tắc** nếu thay đổi.

### 4.1. Vì sao tránh `double` trong tiền?

`double` lưu số theo biểu diễn nhị phân dấu phẩy động, nên nhiều số thập phân như 0,1 không biểu diễn chính xác tuyệt đối. Ví dụ:

```java
double floating = 0.1 + 0.2;
System.out.println(floating); // Có thể in 0.30000000000000004.

BigDecimal exact = new BigDecimal("0.1")
        .add(new BigDecimal("0.2"));
System.out.println(exact.toPlainString()); // 0.3
```

Với tiền, ưu tiên `BigDecimal` được tạo từ **chuỗi thập phân đã kiểm tra**, `BigDecimal.valueOf(long)` hoặc kiểu tiền chuyên dụng. Tránh `new BigDecimal(0.1)` vì nó mang theo biểu diễn gần đúng của literal `double`.

### 4.2. Scale, precision và phép so sánh

`new BigDecimal("12.50")` có scale 2, trong khi `new BigDecimal("12.500")` có scale 3. Hai đối tượng có thể **bằng nhau về giá trị số** nhưng khác theo `equals()`. Khi cần so số học, dùng `compareTo()`:

```java
BigDecimal a = new BigDecimal("12.50");
BigDecimal b = new BigDecimal("12.500");

System.out.println(a.equals(b));              // false
System.out.println(a.compareTo(b) == 0);       // true
```

Đừng dùng `stripTrailingZeros()` như giải pháp vô điều kiện cho mọi loại tiền nếu contract hoặc serialization yêu cầu giữ scale cố định. Trong `HashMap`, `BigDecimal` cũng có `equals/hashCode` xét scale; vì thế dùng `BigDecimal` làm khóa nhóm cần có chính sách canonical rõ.

### 4.3. Làm tròn phải được định nghĩa ở đúng ranh giới

`setScale(2, RoundingMode.HALF_EVEN)` là **một lựa chọn chính sách** (làm tròn nửa về chữ số chẵn), không phải quy tắc đúng cho mọi tình huống tài chính.

```java
BigDecimal amount = new BigDecimal("12.345");

BigDecimal rounded =
        amount.setScale(2, RoundingMode.HALF_EVEN);
System.out.println(rounded); // 12.34
```

Với một hệ thống thanh toán, hợp đồng có thể yêu cầu làm tròn từng dòng hóa đơn, từng khoản thuế hoặc chỉ tại tổng cuối. Hai cách có thể cho số khác nhau:

```text
Các giá trị chính xác: 0.005 + 0.005 = 0.010

HALF_UP từng dòng ở 2 chữ số: 0.01 + 0.01 = 0.02
HALF_UP sau khi cộng:          0.010 -> 0.01
```

Vì vậy, **đổi vị trí làm tròn không nhất thiết bảo toàn kết quả**. Đặt rõ nơi làm tròn theo hợp đồng, lưu nguyên bản giá trị cần đối soát và không để mỗi worker tự chọn chính sách khác.

`BigDecimal` không tự giới hạn số chữ số như một cột `DECIMAL(p,s)` của cơ sở dữ liệu. Khi ghi xuống sink, cần kiểm tra độ chính xác, scale và trường hợp vượt phạm vi. Với số nguyên cent lưu trong `long`, dùng `Math.addExact()` hoặc kiểm soát overflow tương đương.

## 5. Hợp đồng đơn vị đo và đổi đơn vị chuẩn

Đối với khối lượng, chọn `kg` làm đơn vị chuẩn:

```text
1 kg = 1.000 g
massKg = massGrams / 1.000
```

Đối với năng lượng, chọn `kWh`:

```text
1 kWh = 1.000 Wh
750 Wh + 1,25 kWh = 0,750 kWh + 1,25 kWh = 2,000 kWh
```

Các hệ số chuyển đổi nói trên là **chính xác theo định nghĩa đơn vị**. Ngược lại, từ `kg` sang `L` cần biết vật liệu và mật độ phù hợp, có thể phụ thuộc nhiệt độ hoặc áp suất; không được hard-code `1 kg = 1 L` cho mọi sản phẩm.

### 5.1. Nên lưu đơn vị nguồn và đơn vị chuẩn

Một bản ghi sau chuẩn hóa có thể chứa:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| `rawQuantity` | `"750"` | Đối soát dữ liệu nguồn |
| `rawUnit` | `"g"` | Truy vết đơn vị gốc |
| `canonicalQuantity` | `0.750` | Đại lượng đã quy đổi |
| `canonicalUnit` | `"kg"` | Đơn vị báo cáo |
| `conversionRuleVersion` | `"mass-v1"` | Tái lập kết quả nếu quy tắc thay đổi |

Khi có nhiều hệ thống, phải kiểm tra **mã đơn vị** và loại đại lượng; `t` có thể là tấn trong một hợp đồng, nhưng một chuỗi ngắn ngoài ngữ cảnh không nên được suy đoán. Khi một nguồn gửi số lượng theo `piece`, chỉ đổi sang kilogram khi có trọng lượng chuẩn theo mã sản phẩm và quy tắc xử lý thực tế.

### 5.2. Số tiền và số lượng tạo ra đơn giá có đơn vị kép

Ví dụ:

```text
19,75 USD / 2,000 kg = 9,875 USD/kg
```

Đại lượng `USD/kg` **không phải USD**. Không thể cộng `9,875 USD/kg` vào `19,75 USD`. Nếu hai nhóm có đơn giá khác nhau, đơn giá tổng phải dựa trên **tổng tiền/tổng lượng** (hoặc một công thức bình quân có trọng số tương đương), không dùng trung bình đơn giản của các đơn giá nhóm.

Điều kiện cũng phải được xác định: tổng lượng dùng làm mẫu số có thể bằng 0 nếu hoàn trả bù trừ hoặc dữ liệu âm; phép chia cần chính sách trường hợp 0. Khi trộn nhiều sản phẩm, tổng khối lượng có ý nghĩa vật lý nhưng **đơn giá/kg của nhiều nhóm sản phẩm** có thể không phải chỉ số kinh doanh hữu ích; phải xét mục tiêu báo cáo.

## 6. Ví dụ Java 17: tổng hợp doanh thu nhiều tiền tệ và khối lượng nhiều đơn vị

Ví dụ sau sử dụng dữ liệu đầu vào:

| `eventId` | `currency` | `amount` | `quantity` | `unit` |
|---|---|---:|---:|---|
| E-01 | USD | 12.50 | 750 | g |
| E-02 | USD | 7.25 | 1.25 | kg |
| E-03 | VND | 250000 | 500 | g |

Hợp đồng minh họa:

- Mỗi dòng đã được kiểm tra ID và loại tiền; mỗi dòng chỉ đóng góp **một lần**.
- Số tiền không âm, biểu diễn theo **đơn vị chính** của tiền tệ; chỉ chấp nhận độ chính xác phù hợp với metadata scale của `Currency` (không tự làm tròn).
- Khối lượng dương, có đơn vị `GRAM` hoặc `KILOGRAM`; kết quả khối lượng chuẩn là `kg`.
- Doanh thu được tổng hợp **theo currency**; không cộng tiền USD và VND trực tiếp.
- Đơn giá/kg chỉ là chỉ số minh họa, làm tròn **2 chữ số** khi hiển thị; chính sách thực tế có thể khác.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class MoneyAndUnitAggregation {
    enum MassUnit { GRAM, KILOGRAM }

    record Sale(
            String eventId,
            Currency currency,
            BigDecimal amount,
            BigDecimal quantity,
            MassUnit unit
    ) {}

    record Summary(
            Currency currency,
            BigDecimal totalMoney,
            BigDecimal totalKilograms,
            long eventCount
    ) {
        Summary plus(Summary other) {
            if (!currency.equals(other.currency())) {
                throw new IllegalArgumentException(
                        "Không cộng hai loại tiền khác nhau");
            }
            return new Summary(
                    currency,
                    totalMoney.add(other.totalMoney()),
                    totalKilograms.add(other.totalKilograms()),
                    Math.addExact(eventCount, other.eventCount())
            );
        }

        BigDecimal pricePerKilogram() {
            if (totalKilograms.signum() <= 0) {
                throw new IllegalStateException(
                        "Khối lượng không đủ để tính đơn giá");
            }
            return totalMoney.divide(
                    totalKilograms, 2, RoundingMode.HALF_EVEN);
        }
    }

    // Ví dụ kiểm tra tiền theo metadata của Currency.
    // Quy tắc tiền mặt / hệ kế toán thật có thể chặt hơn.
    static BigDecimal normalizeMoney(
            BigDecimal amount, Currency currency
    ) {
        if (amount == null || currency == null || amount.signum() < 0) {
            throw new IllegalArgumentException("Tiền không hợp lệ");
        }
        int digits = currency.getDefaultFractionDigits();
        if (digits < 0) {
            throw new IllegalArgumentException(
                    "Loại tiền không có fraction digits cố định");
        }
        // Chỉ cho phép scale hợp lệ; không làm tròn âm thầm.
        return amount.setScale(digits, RoundingMode.UNNECESSARY);
    }

    static BigDecimal toKilograms(
            BigDecimal quantity, MassUnit unit
    ) {
        if (quantity == null || unit == null
                || quantity.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Khối lượng phải dương và có đơn vị");
        }
        return switch (unit) {
            case GRAM -> quantity.movePointLeft(3);
            case KILOGRAM -> quantity;
        };
    }

    static Map<Currency, Summary> aggregate(List<Sale> sales) {
        Map<Currency, Summary> totals = new HashMap<>();
        for (Sale sale : sales) {
            if (sale == null || sale.eventId() == null
                    || sale.eventId().isBlank()) {
                throw new IllegalArgumentException(
                        "Thiếu định danh sự kiện");
            }
            Currency currency = sale.currency();
            BigDecimal amount = normalizeMoney(
                    sale.amount(), currency);
            BigDecimal massKg = toKilograms(
                    sale.quantity(), sale.unit());
            Summary contribution = new Summary(
                    currency, amount, massKg, 1L);
            totals.merge(currency, contribution, Summary::plus);
        }
        return Map.copyOf(totals);
    }

    static void printSummary(Summary total) {
        System.out.println(
                total.currency().getCurrencyCode()
                + " | money=" + total.totalMoney().toPlainString()
                + " | massKg=" + total.totalKilograms().toPlainString()
                + " | events=" + total.eventCount()
                + " | pricePerKg="
                + total.pricePerKilogram().toPlainString());
    }

    public static void main(String[] args) {
        Currency usd = Currency.getInstance("USD");
        Currency vnd = Currency.getInstance("VND");

        List<Sale> sales = List.of(
                new Sale("E-01", usd, new BigDecimal("12.50"),
                        new BigDecimal("750"), MassUnit.GRAM),
                new Sale("E-02", usd, new BigDecimal("7.25"),
                        new BigDecimal("1.25"), MassUnit.KILOGRAM),
                new Sale("E-03", vnd, new BigDecimal("250000"),
                        new BigDecimal("500"), MassUnit.GRAM)
        );

        Map<Currency, Summary> result = aggregate(sales);
        printSummary(result.get(usd));
        printSummary(result.get(vnd));

        // Khối lượng vật lý có thể cộng giữa các nhóm tiền
        // sau khi mọi lượng đều đã về kg.
        BigDecimal totalMass = result.values().stream()
                .map(Summary::totalKilograms)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        System.out.println(
                "totalMassKg=" + totalMass.toPlainString());
    }
}
```

Kết quả kỳ vọng theo dữ liệu ví dụ:

```text
USD | money=19.75 | massKg=2.000 | events=2 | pricePerKg=9.88
VND | money=250000 | massKg=0.500 | events=1 | pricePerKg=500000.00
totalMassKg=2.500
```

**Giải thích:**

1. Hai dòng USD được cộng thành `12.50 + 7.25 = 19.75 USD`.
2. Một dòng VND đứng riêng với `250000 VND`; không tạo “grand total amount” từ hai loại tiền.
3. `750 g = 0.750 kg`, `500 g = 0.500 kg`; ba dòng cho tổng khối lượng `2.500 kg`.
4. Nhóm USD có `2.000 kg` và số tiền `19.75 USD`, nên đơn giá trung bình theo khối lượng là `9.875 USD/kg`, hiển thị thành `9.88 USD/kg` theo `HALF_EVEN`.
5. Nhóm VND có `250000 / 0.500 = 500000 VND/kg`.
6. `Summary.plus()` kiểm tra loại tiền trùng nhau; do đó nếu vô tình dùng chung một accumulator cho USD và VND, phép gộp sẽ báo lỗi thay vì cộng tiền sai.

Ví dụ này chưa thực hiện I/O, retry hay dedup. Khi đưa vào pipeline thật, phải giữ định danh sự kiện, chuẩn hóa dữ liệu đầu vào, xác định trạng thái lỗi và đặt ranh giới commit/checkpoint phù hợp.

### 6.1. Vì sao dùng kiểu dữ liệu có đơn vị?

Một trường `amount` trần không cho biết tiền tệ. Một trường `quantity` trần không cho biết gram hay kilogram. `Sale(currency, amount, quantity, unit)` buộc dữ liệu mang theo thông tin cần để đổi đơn vị và tổng hợp. Với hệ thống lớn, có thể xây dựng kiểu `Money(amount, currency)` và `Quantity(value, unit)` với constructor kiểm tra bất biến, nhưng không cần tạo thư viện đơn vị phức tạp cho mọi chương trình nhỏ.

Trong ví dụ, `BigDecimal` giữ độ chính xác thập phân theo đầu vào. `movePointLeft(3)` giúp đổi gram sang kilogram đúng hệ số 1000 mà không cần dùng `double`. `Map.copyOf()` cố định cấu trúc map kết quả; `record` và `BigDecimal` trong ví dụ không chứa trạng thái mutable cần chia sẻ.

## 7. Tổng hợp bằng Stream API và khóa nhiều thành phần

Nếu cùng pipeline có nhiều vùng và nhiều loại tiền, khóa báo cáo có thể là:

```java
record GroupKey(String region, Currency currency) {}
```

Tuyệt đối tránh:

```java
// Không đúng khi orders có cả USD và VND:
BigDecimal unsafe = sales.stream()
        .map(Sale::amount)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
```

Về số học, `unsafe` có thể trả về một `BigDecimal` mà không ném lỗi. Nhưng kết quả **không có loại tiền hợp lệ**, nên không thể dùng làm doanh thu.

Thay bằng phép nhóm theo currency, rồi chỉ cộng các lượng tiền cùng loại:

```java
Map<Currency, BigDecimal> totals =
        sales.stream().collect(
                java.util.stream.Collectors.groupingBy(
                        Sale::currency,
                        java.util.stream.Collectors.reducing(
                                BigDecimal.ZERO,
                                sale -> normalizeMoney(
                                        sale.amount(), sale.currency()),
                                BigDecimal::add
                        )
                )
        );
```

Khi sử dụng `groupingBy`, khóa `null` không được hỗ trợ bởi collector này; nên xác thực trước. Mỗi nhóm phải chứa cùng đơn vị hoặc đã được chuyển đổi về cùng đơn vị; với những hệ thống có nhiều `unit` cho cùng thứ nguyên, cần **đổi đơn vị trong mapper** hoặc thêm `unit` vào khóa.

**Không sắp xếp được tiền nhiều loại bằng cách so trực tiếp số `amount`.** Để xếp hạng doanh thu vùng trên cùng thước đo, phải chọn đồng tiền báo cáo và hợp đồng tỷ giá, hoặc chỉ xếp hạng **trong từng currency**.

## 8. Quy đổi tiền tệ cho báo cáo: tỷ giá có đơn vị và thời điểm hiệu lực

Nếu báo cáo cần tổng doanh thu bằng VND nhưng có giao dịch USD, phải đưa ra **quy tắc quy đổi**, không chỉ lấy một hệ số tùy ý:

| Thành phần | Câu hỏi bắt buộc |
|---|---|
| Đồng tiền nguồn/đích | Quy đổi `USD → VND` hay chiều ngược lại? |
| Chiều và đơn vị tỷ giá | `1 USD = r VND` hay `1 VND = r USD`? |
| Loại tỷ giá | Tỷ giá tham chiếu, giao dịch, kế toán, mua/bán hay theo hợp đồng? |
| Thời điểm | Theo ngày giao dịch, ngày ghi sổ, cuối kỳ hay thời điểm xử lý? |
| Hiệu lực và phiên bản | Tỷ giá nào có hiệu lực cho event, snapshot/version nào? |
| Làm tròn | Làm tròn mỗi giao dịch, từng dòng thuế hay tổng cuối? |
| Thiếu tỷ giá | Dừng, quarantine hoặc chờ bổ sung; không tự giả định tỷ giá 1 |

### 8.1. Ví dụ minh họa với tỷ giá giả định

**Giả sử**, chỉ để học phương pháp, báo cáo áp dụng một tỷ giá cố định `1 USD = 25.000 VND` cho cả hai giao dịch USD:

```text
Doanh thu USD: 19,75 USD
Tỷ giá giả định: 25.000 VND / USD

19,75 USD × 25.000 VND/USD = 493.750 VND
Doanh thu VND sẵn có:              250.000 VND
Tổng sau quy đổi:                  743.750 VND
```

Đây **không phải tỷ giá thị trường được xác minh**, cũng không phải hướng dẫn chọn tỷ giá kế toán. Nó chỉ chứng minh phép nhân có đơn vị `USD × VND/USD = VND` và phải cho kết quả có mã tiền tệ đích.

Java:

```java
BigDecimal usdAmount = new BigDecimal("19.75");
BigDecimal vndPerUsd = new BigDecimal("25000");
BigDecimal convertedVnd = usdAmount.multiply(vndPerUsd)
        .setScale(0, RoundingMode.HALF_EVEN);
BigDecimal totalVnd = convertedVnd.add(
        new BigDecimal("250000"));

System.out.println(totalVnd); // 743750
```

Trong hệ thống thật, một sự kiện ngày 1 và một sự kiện ngày 2 có thể có **hai tỷ giá khác nhau**. Khi hợp đồng quy định quy đổi tại event time, không được tự cộng toàn bộ USD ở nhiều ngày rồi áp một tỷ giá hôm nay:

```text
Đúng theo hợp đồng event time:
  totalVND = SUM( round(amount_i × rate(eventTime_i), policy) )

Chỉ hợp lệ trong trường hợp riêng khi cùng tỷ giá và chính sách:
  totalVND = round(SUM(amount_i) × rate, policy)
```

Hai biểu thức cũng có thể khác nhau do **ranh giới làm tròn**, ngay cả khi tỷ giá không đổi. Đơn vị tỷ giá phải được lưu chính xác: `VND/USD` không thể hoán đổi với `USD/VND` mà quên nghịch đảo và precision.

### 8.2. Join bảng tỷ giá theo thời gian

Một bảng tỷ giá tham chiếu có thể gồm:

| `fromCurrency` | `toCurrency` | `validFrom` | `validTo` | `rate` | `rateVersion` |
|---|---|---|---|---:|---|
| USD | VND | 2026-11-01 | 2026-12-01 | *giá trị được phê duyệt* | FX-v1 |

Join theo:

```text
event.currency = rate.fromCurrency
AND reportCurrency = rate.toCurrency
AND rate.validFrom <= event.eventTime
AND event.eventTime < rate.validTo
```

Sử dụng khoảng hiệu lực nửa mở để các mốc liên tiếp không chồng lấn, đồng thời xác định múi giờ, độ chính xác timestamp và cách biểu diễn `validTo` không giới hạn. Nếu một sự kiện khớp **nhiều tỷ giá**, phép join có thể nhân đôi tiền; nếu không khớp tỷ giá nào, bản ghi phải mang trạng thái thiếu tỷ giá chứ không tự động loại khỏi báo cáo.

Giữ `rateVersion`, nguồn tỷ giá, mã tiền nguồn/đích, thời điểm áp dụng và chính sách làm tròn để kết quả batch có thể tái lập khi chạy lại.

## 9. Trung bình, đơn giá, tỷ lệ và phép tổng hợp nhiều cấp

Không phải mọi chỉ số có thể gộp bằng cách cộng các con số hiển thị.

| Chỉ số | Có thể cộng trực tiếp giữa các nhóm cùng phạm vi không? | Trạng thái tối thiểu để hợp nhất |
|---|---|---|
| `SUM(amount)` cùng currency | Có | Tổng tiền theo currency |
| `SUM(mass)` cùng đơn vị kg | Có | Tổng khối lượng theo kg |
| `COUNT(*)` | Có nếu các nhóm không chồng lấn và cùng quy tắc | Số bản ghi |
| `AVG(amount)` | Không cộng/trung bình đơn giản các AVG nhóm | `sumAmount` + `count` |
| Đơn giá `currency/kg` | Không cộng đơn giá các nhóm | `sumMoney` + `sumKg` theo currency |
| Tỷ lệ thành công | Không cộng hoặc lấy trung bình không trọng số | `successCount` + `totalCount` |
| `COUNT(DISTINCT customerId)` | Không cộng trực tiếp nếu một khách xuất hiện ở nhiều nhóm | Set ID, dedup hoặc cấu trúc distinct có thể merge |
| Phần trăm thuế hoặc tỷ giá | Không cộng các %/tỷ giá rồi gọi đó là tổng | Cơ sở trọng số và quy tắc tính chỉ số |

**Ví dụ đơn giá bình quân có trọng số:** nếu nhóm A bán `1 kg` với `10 USD/kg`, nhóm B bán `3 kg` với `20 USD/kg`:

```text
Tổng tiền  = 1×10 + 3×20 = 70 USD
Tổng lượng = 1 + 3 = 4 kg
Đơn giá chung = 70 / 4 = 17,5 USD/kg

Sai nếu lấy (10 + 20) / 2 = 15 USD/kg
```

Nếu nhóm A là USD/kg và nhóm B là VND/kg, việc tính bình quân đơn giá phải **đồng nhất đồng tiền trước**, không chỉ cộng khối lượng. Tương tự, không cộng `5%` và `7%` thành `12%` để tính tỷ lệ tổng.

### 9.1. Dữ liệu hoàn trả và số âm

Ví dụ Java ở mục 6 cố ý chỉ nhận số tiền không âm và khối lượng dương. Với nghiệp vụ bán hàng thực, **hoàn trả, giảm giá, điều chỉnh sổ sách** có thể là số âm. Cần đưa ra mô hình rõ ràng:

- Sự kiện hoàn tiền có mã nghiệp vụ, số tiền và đơn vị tiền tệ.
- Có hay không đảo dấu khối lượng theo cùng nghiệp vụ.
- Net revenue là `grossSales - refunds` hay một công thức kế toán khác.
- Đơn giá trên **net quantity** có thể không xác định nếu tổng lượng bằng 0 hoặc âm.

Không áp dụng kiểm tra “phải dương” của ví dụ đơn giản cho mọi bút toán; nhưng cũng không cho phép số âm vô điều kiện khi nguồn chỉ được phép báo khối lượng xuất kho dương.

## 10. SQL: giữ đơn vị trong khóa tổng hợp

Nếu nguồn lưu tiền theo đơn vị chính và có `currency_code`:

```sql
-- Tổng hợp doanh thu tách riêng theo loại tiền.
SELECT
    currency_code,
    COUNT(*) AS event_count,
    SUM(amount_decimal) AS total_amount
FROM sales_event
WHERE status = 'PAID'
GROUP BY currency_code
ORDER BY currency_code;
```

Kết quả `total_amount` có **đơn vị tương ứng với từng `currency_code`**, không phải “doanh thu toàn cầu”. Muốn nhóm thêm theo cửa sổ và vùng thì đưa `window_start`, `region` cùng `currency_code` vào khóa nhóm; không được bỏ currency ở một cấp subtotal mà cộng tất cả các số tiền vào một con số.

Với các đơn vị khối lượng:

```sql
-- Ví dụ minh họa; dùng DECIMAL đủ precision/scale theo hệ DB.
SELECT
    SUM(
        CASE
            WHEN mass_unit = 'kg' THEN mass_value
            WHEN mass_unit = 'g' THEN
                mass_value / CAST(1000 AS DECIMAL(20, 3))
            ELSE NULL
        END
    ) AS total_mass_kg
FROM sales_event
WHERE status = 'PAID';
```

**Lưu ý:** `SUM` bỏ qua `NULL` trong nhiều hệ SQL. Vì thế, đơn vị không hợp lệ rơi vào nhánh `ELSE NULL` có thể làm kết quả **thiếu khối lượng nhưng vẫn có vẻ hợp lệ**. Trước khi công bố tổng, cần kiểm tra số dòng `mass_unit` không được nhận diện và áp chính sách từ chối/quarantine. Phép chia và `CAST` có ngữ nghĩa precision/rounding phụ thuộc hệ quản trị; phải kiểm chứng trên DB thực tế.

Khi có nhiều đại lượng khác nhau trong một cột `quantity_value`, hãy nhóm theo **dimension** hoặc tách cột, thay vì dùng cùng CASE để biến khối lượng và thể tích thành một “tổng lượng” không có đơn vị.

## 11. Batch, streaming và hệ phân tán: đơn vị phải nhất quán

### 11.1. Batch

Trong batch hữu hạn, quy trình đề xuất:

1. Đọc giá trị thô, currency, unit, timestamp và định danh bản ghi.
2. Kiểm tra trường bắt buộc, parse số bằng định dạng thống nhất, loại/chuyển bản ghi lỗi theo chính sách.
3. Chuẩn hóa đơn vị đo về đơn vị chuẩn; không tự ý đổi loại tiền khi chưa có hợp đồng FX.
4. Nếu cần currency báo cáo, chốt **snapshot tỷ giá** và áp tại đúng thời điểm hiệu lực.
5. Khử trùng lặp và kiểm tra cardinality của các join bảng tham chiếu để tránh cộng hai lần.
6. Nhóm theo khóa nghiệp vụ, currency/đơn vị chuẩn và cửa sổ nếu có; tổng hợp bằng các accumulator hợp nhất được.
7. Đối soát với đầu vào, ghi phiên bản chuyển đổi và công bố kết quả.

Nếu kết quả chỉ cần tổng theo currency, không cần đưa toàn bộ bản ghi vào `List` trong bộ nhớ: đọc theo batch và cập nhật `Map<Currency, Summary>`, bộ nhớ tăng chủ yếu theo số nhóm và state cần thiết. Mặc dù tiền có thể cộng theo nhóm, danh sách ID để dedup hoặc tập distinct vẫn có thể tăng mạnh và cần giới hạn riêng.

### 11.2. Streaming và cửa sổ thời gian

Với stream vô hạn, phải xác định phạm vi tổng hợp như cửa sổ `[10:00, 10:05)` theo **event time**, thay vì cố tính một tổng không có điểm kết thúc.

Khóa state có thể là:

```text
(windowStart, region, currencyCode, canonicalUnit) -> Sum/Count
```

Nếu bước chuyển FX dùng tỷ giá tại thời điểm sự kiện, cùng một cửa sổ có thể chứa các sự kiện khớp **nhiều rateVersion**. Tính đúng có thể yêu cầu đổi từng sự kiện trước khi tổng hợp, lưu version đã áp hoặc tách theo version để đối soát. Khi sự kiện đến muộn, pipeline phải áp tỷ giá có hiệu lực cho **event time** (nếu hợp đồng yêu cầu), không âm thầm lấy tỷ giá mới theo processing time.

Watermark và allowed lateness xác định khi nào một cửa sổ có thể chốt/dọn state theo chính sách. Late event được chấp nhận có thể làm thay đổi tổng tiền hoặc tổng khối lượng và cần cập nhật/upsert/retraction ở sink. Việc chuẩn hóa đơn vị không tự bảo đảm exactly-once: nếu sự kiện bị phát lại sau lỗi, phải có dedup/checkpoint và cơ chế sink phù hợp.

### 11.3. Hệ phân tán và partial aggregation

`SUM` cho cùng currency và cùng đơn vị chuẩn có thể được tính cục bộ rồi hợp nhất:

```text
Worker A: USD = 12.50; mass = 0.750 kg
Worker B: USD =  7.25; mass = 1.250 kg
Merge:    USD = 19.75; mass = 2.000 kg
```

```mermaid
flowchart LR
    A[File / event nguồn] --> B[Parse số + xác thực currency/unit]
    B --> C[Chuẩn hóa đơn vị, FX theo hợp đồng]
    C --> D[Filter + dedup + join đúng cardinality]
    D --> E[Phân vùng theo khóa nhóm có currency/unit]
    E --> F[Partial SUM/COUNT tại worker]
    F --> G[Merge theo cùng khóa và phiên bản]
    G --> H[Tính tỷ lệ/đơn giá từ tổng tiền và tổng lượng]
    H --> I[Sink + đối soát]
```

Với `BigDecimal` và các phép cộng **không làm tròn ở giữa**, việc gộp partial theo thứ tự khác nhau giữ đúng tổng thập phân, trong phạm vi năng lực biểu diễn và hợp đồng. Nếu dùng `double` hoặc làm tròn mỗi partial theo cách khác nhau, kết quả có thể phụ thuộc thứ tự gộp/ranh giới partition.

Các worker phải dùng cùng quy tắc đơn vị, cùng dữ liệu tỷ giá tham chiếu và chính sách xử lý lỗi. Nếu một worker dùng `g` còn worker khác dùng `kg` trong cùng khóa state, merge sẽ sai dù `Math.addExact` không phát hiện được. Với tỷ giá thay đổi, cần kiểm soát version và chuyển đổi state/backfill nếu đổi hợp đồng giữa chừng.

Khi một loại tiền hoặc một vùng chứa gần như toàn bộ dữ liệu, nhóm đó có thể là **hot key**. Có thể thêm cấp partial shard rồi hợp nhất cho phép `SUM/COUNT`, nhưng phải giữ nguyên currency và đơn vị trong khóa; không “salt” dữ liệu rồi trộn các đơn vị khác nhau.

## 12. Kiểm chứng bằng bất biến và đối soát đơn vị

### 12.1. Bất biến về số dòng

Nếu mọi bản ghi đi qua một bước kiểm tra có trạng thái cuối duy nhất:

```text
inputCount = validCount + invalidCount
```

Trong đó bản ghi lỗi currency, unit, parse amount, thiếu FX hoặc timestamp không hợp lệ cần phân loại **theo chính sách**, tránh vừa bỏ khỏi tổng vừa biến mất khỏi metrics. Nếu một bản ghi có nhiều lỗi, bất biến phân loại phải chọn một trạng thái chính hoặc quy định cách đếm để không tính trùng.

### 12.2. Bất biến về giá trị

Với các bản ghi hợp lệ theo cùng currency:

```text
SUM(amount của USD hợp lệ)
  = SUM(partialAmountUSD trên mọi partition)
  = totalAmountUSD trong báo cáo
```

Với khối lượng đã đổi:

```text
SUM(toKg(quantity_i, unit_i)) = totalMassKg
```

Với conversion FX đã áp **theo từng dòng**, có thể đối chiếu:

```text
SUM(convertAndRound(event_i, approvedRate_i))
  = reportedAmountInTargetCurrency
```

Không so giá trị sau quy đổi về currency báo cáo với giá trị thô khác currency mà không tính đến tỷ giá và mức làm tròn.

### 12.3. Kịch bản kiểm thử cần có

| Dữ liệu hoặc tình huống | Kết quả kỳ vọng |
|---|---|
| `750 g + 1.25 kg` | `2.000 kg` sau chuẩn hóa |
| `750 Wh + 1.25 kWh` | `2.000 kWh` |
| `1 kg + 1 L` | Từ chối phép cộng trực tiếp nếu không có quy tắc đặc thù |
| `12.50 USD + 7.25 USD` | `19.75 USD` |
| `12.50 USD + 250000 VND` | Giữ hai nhóm hoặc quy đổi bằng FX được phê duyệt |
| `0.1 + 0.2` trong biểu diễn tiền | Dùng decimal chính xác, không dựa vào `double` |
| `12.50` và `12.500` dạng `BigDecimal` | `compareTo == 0`; `equals` có thể khác |
| Số tiền vượt giới hạn cột DB hoặc `long` cents | Phát hiện lỗi, không chấp nhận wrap/truncate |
| Đơn vị trống hoặc ký hiệu không nhận diện | Báo lỗi dữ liệu, không tự xem là kg |
| Không có tỷ giá cho `eventTime` | Không tự quy đổi tỷ giá 1 hoặc 0 |
| Hai khoảng tỷ giá cùng khớp một event | Phát hiện mapping chồng lấn, tránh nhân đôi doanh thu |
| Tỷ giá được cập nhật trong lúc xử lý batch | Dùng snapshot đã chốt, có thể replay |
| Một khoản refund âm | Xử lý theo quy tắc nghiệp vụ riêng, không dùng giả định nonnegative của demo |
| Kết quả tách thành nhiều worker | Gộp partial theo cùng currency, unit, version |
| Retry/replay một event | Không cộng đóng góp lần hai nếu bảo đảm dedup/idempotency |
| Late event thuộc cửa sổ đã công bố | Áp chính sách late data và điều chỉnh tổng nếu được phép |

### 12.4. Chỉ số vận hành

Nên đo số bản ghi theo currency và unit, số lỗi parse/scale, lỗi đơn vị, số giao dịch thiếu FX, số khoảng tỷ giá chồng lấn, số trường hợp phải làm tròn, chênh lệch đối soát do rounding, thời gian tra tỷ giá, state size theo nhóm/cửa sổ, độ lệch partition, consumer lag và số lần replay.

Không dùng `eventId` làm nhãn metric vì số lượng giá trị quá lớn. Khi truy vết lỗi tài chính, cần lưu log/traces phù hợp quy định bảo mật và quyền truy cập.

## 13. Những sai lầm phổ biến

1. **Cộng mọi `amount` vào một tổng** mà bỏ qua `currencyCode`.
2. **Nhân mọi loại tiền với 100** rồi coi đơn vị nhỏ nhất đều giống nhau.
3. **Dùng `double` để tính tiền hoặc tỷ giá**, rồi kết luận sai số rất nhỏ nên không ảnh hưởng tổng.
4. **Làm tròn ở mỗi công đoạn một cách khác nhau**, khiến kết quả thay đổi khi chia batch/partition.
5. **Cộng `750 g` với `1,25 kg` mà không đổi đơn vị**, hoặc cộng khối lượng với thể tích.
6. **Dùng tỷ giá hiện tại cho giao dịch lịch sử** mà không kiểm tra event time và chính sách báo cáo.
7. **Quên rằng tỷ giá cũng có đơn vị chiều**, nhầm `VND/USD` thành `USD/VND`.
8. **Cộng các đơn giá hoặc các tỷ lệ** thay vì gộp tử số và mẫu số thích hợp.
9. **Đưa giá trị `null` vào `SUM` SQL và coi đó là zero hợp lệ**, khiến lỗi đơn vị bị che giấu.
10. **Không lưu đơn vị thô và phiên bản chuyển đổi**, không thể giải thích vì sao báo cáo chạy lại khác.
11. **Đổi FX sau khi nhóm nhiều ngày với nhiều tỷ giá**, làm mất thông tin thời điểm áp dụng.
12. **Gộp partial aggregates khác loại tiền hoặc khác unit**, dù chúng đều dùng kiểu `BigDecimal`.
13. **Chỉ đối soát tổng tiền mà bỏ số dòng**, không phát hiện bản ghi bị lặp do join/đọc lại.
14. **Tính đơn giá khi mẫu số bằng 0**, dẫn tới lỗi chia hoặc số liệu không có nghĩa.

## 14. Bài tập vận dụng

**Bài 1 — Chuẩn hóa khối lượng.** Một batch có `1200 g`, `0.8 kg` và `250 g`. Tính tổng theo kilogram; giải thích vì sao `1200 + 0.8 + 250` không phải phép tổng hợp hợp lệ khi chưa đổi đơn vị.

**Bài 2 — Tiền tệ.** Một báo cáo có `15.20 USD`, `4.80 USD` và `300000 VND`. Hãy trình bày kết quả đúng khi **không có tỷ giá**, và mô tả các thông tin cần có nếu báo cáo bắt buộc dùng VND.

**Bài 3 — Đơn giá có trọng số.** Hai nhóm đều bán một sản phẩm theo kg: nhóm A bán `2 kg` giá `4 USD/kg`, nhóm B bán `3 kg` giá `8 USD/kg`. Tính đơn giá chung, so sánh với trung bình không trọng số và giải thích vì sao hai số khác nhau.

**Bài 4 — Làm tròn.** Với hai dòng `0.005 USD` và `0.005 USD`, hãy tính kết quả nếu dùng `HALF_UP` làm tròn mỗi dòng đến 2 chữ số và nếu cộng chính xác rồi mới làm tròn tổng. Bài học nào về ranh giới rounding áp dụng khi xử lý phân tán?

**Bài 5 — Currency minor unit.** Giả sử hệ thống lưu tất cả tiền dưới dạng `long minorUnits`. Vì sao không thể suy ra giá trị tiền chỉ từ `1250` nếu thiếu currency và scale? Thiết kế một `record` để tránh nhầm lẫn.

**Bài 6 — SQL.** Viết truy vấn tổng hợp doanh thu theo `(region, currency_code)` và khối lượng theo kg, đồng thời tách số bản ghi có đơn vị không được nhận diện. Tại sao chỉ gọi `SUM(CASE ... ELSE NULL END)` chưa đủ để đảm bảo chất lượng?

**Bài 7 — Tỷ giá theo thời gian.** Một hóa đơn USD ngày 1 có tỷ giá tham chiếu A, hóa đơn USD ngày 2 có tỷ giá B. Nếu cần báo cáo doanh thu VND theo ngày phát sinh, nêu bước join tỷ giá, thời điểm làm tròn và thông tin phải lưu để replay.

**Bài 8 — Streaming.** Trong một cửa sổ 5 phút, các sự kiện USD, VND, g và kg đến không đúng thứ tự. Thiết kế khóa state và phép cập nhật cho tổng theo currency và khối lượng theo kg; nêu cách xử lý event đến muộn và bản ghi retry.

**Bài 9 — Kiểm chứng.** Một job nhận 10.000 sự kiện, trong đó 9.800 hợp lệ, 120 thiếu currency, 50 sai unit và 30 lỗi parse (các nhóm lỗi đã được phân loại không chồng nhau). Viết bất biến số dòng và mô tả cách đối chiếu tổng tiền theo currency với partial aggregates.

## 15. Ghi nhớ

**Không có một con số “tự đủ nghĩa” khi tổng hợp dữ liệu.** Trong DATA_PROCESSING, phải đi kèm số liệu với **thứ nguyên, đơn vị, loại tiền, thời điểm và phiên bản quy tắc chuyển đổi**. Chỉ cộng trực tiếp những đại lượng thực sự cùng đơn vị; đổi `g ↔ kg` hoặc `Wh ↔ kWh` theo hệ số được xác nhận, và chỉ đổi `USD ↔ VND` bằng tỷ giá phù hợp với hợp đồng thời gian và làm tròn.

Với Java, `BigDecimal` giúp biểu diễn thập phân chính xác, nhưng **không thay thế** kiểm tra currency/unit, tránh overflow, lựa chọn thời điểm rounding và xử lý dữ liệu lỗi. Trong batch, streaming hay phân tán, hãy chuẩn hóa trước `groupBy`, lưu tiền theo từng currency hoặc chuyển đổi theo phiên bản có thể tái lập, giữ tử số/mẫu số cho đơn giá và tỷ lệ, rồi đối soát **số dòng, tổng theo đơn vị và kết quả sau retry**. Một phép `SUM` chỉ đúng khi cả phép toán **lẫn đơn vị của nó** đều đúng.
