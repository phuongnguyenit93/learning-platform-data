# Ngăn tràn số trong tổng hợp và chuyển kiểu

> **Chương:** Số và thời gian  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Chọn kiểu số và đơn vị đúng, phát hiện tràn số ở ranh giới chuyển kiểu và phép tổng hợp, bảo toàn ý nghĩa dữ liệu khi xử lý batch, streaming hoặc phân tán.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện **tràn số nguyên (integer overflow)**, **ép kiểu thu hẹp (narrowing conversion)**, **mất độ chính xác dấu phẩy động** và **nhầm đơn vị số/thời gian**.
2. Giải thích cách Java xử lý phép toán `int`/`long`, numeric promotion, cast, `Stream.sum()` và các phép tổng hợp không kiểm tra overflow.
3. Sử dụng `Math.addExact`, `subtractExact`, `multiplyExact`, `negateExact`, `toIntExact` và kiểm tra miền trước khi chuyển kiểu.
4. Quyết định khi nào dùng `long` với đơn vị nhỏ nhất, `BigInteger`, `BigDecimal`, hoặc một chính sách làm tròn được công bố.
5. Tách **lỗi từng bản ghi** khỏi **lỗi tổng hợp toàn nhóm**, không biến dữ liệu hỏng thành số 0 và không công bố kết quả đã overflow.
6. Xây dựng chương trình **Java 17 với Collections và Stream API** có kiểm tra, loại trùng, tổng hợp an toàn và đối soát.
7. Mở rộng các nguyên tắc này cho epoch timestamp, `Duration`, cửa sổ thời gian, batch, streaming và xử lý phân tán.

## 1. Vì sao một pipeline “chạy được” vẫn có thể cộng sai?

Hãy xem một pipeline tính doanh thu:

~~~text
Đọc giao dịch
  → Giải mã và chuyển kiểu
  → Chuẩn hóa, kiểm tra số lượng/giá
  → Lọc và khử trùng lặp
  → amount = quantity × unitPrice
  → Gom theo SKU
  → Cộng doanh thu
  → Xuất báo cáo
~~~

Giả sử một bản ghi có `quantity=50_000` và `unitPrice=50_000` VND. Tích đúng là:

\[
50000 \times 50000 = 2500000000\ \text{VND}
\]

Giá trị này **vượt `Integer.MAX_VALUE`**, dù cả hai toán hạng đều nằm trong phạm vi `int`. Nếu Java nhân bằng phép toán `int`, kết quả có thể quay vòng thành số âm **mà không ném ngoại lệ**.

Một tình huống khác: từng giao dịch đều có số tiền nằm trong `long`, nhưng **tổng của nhiều giao dịch** có thể vượt `Long.MAX_VALUE`. Chỉ kiểm tra phép nhân từng bản ghi là **chưa đủ** để bảo vệ bước `groupingBy`, `reduce` hoặc ghi kết quả.

Tràn số không chỉ khiến con số “hơi lệch”: nó có thể làm sai doanh thu, tồn kho, số lượng, bộ đếm, độ trễ, phân vị, hoặc mốc thời gian, và dữ liệu sai có thể lan qua nhiều sink.

**Nguyên tắc:** Mỗi ranh giới tính toán phải có **kiểu số, đơn vị, miền giá trị, quy tắc làm tròn và hành vi khi vượt miền** được xác nhận. Với dữ liệu tài chính hoặc bất biến nghiệp vụ, phát hiện lỗi và dừng công bố thường an toàn hơn âm thầm giữ một giá trị đã quay vòng.

## 2. Miền của kiểu nguyên Java và numeric promotion

| Kiểu | Số bit | Miền giá trị | Lưu ý |
| --- | ---: | --- | --- |
| `byte` | 8 | −128 … 127 | Ít dùng làm đơn vị tổng hợp |
| `short` | 16 | −32.768 … 32.767 | Phép tính số học thường được nâng lên `int` |
| `int` | 32 | −2.147.483.648 … 2.147.483.647 | Dễ overflow khi đếm hoặc nhân |
| `long` | 64 | −9.223.372.036.854.775.808 … 9.223.372.036.854.775.807 | Rộng hơn `int` nhưng **không vô hạn** |
| `BigInteger` | Độ lớn tùy tài nguyên | Không có miền cố định theo 32/64 bit | Số nguyên chính xác, tốn bộ nhớ/CPU hơn |

### 2.1. Vì sao `long result = intA * intB` vẫn sai?

Trong Java, **kiểu của phép nhân được xác định trước khi gán** vào biến kết quả:

~~~java
int quantity = 50_000;
int unitPrice = 50_000;

long wrong = quantity * unitPrice; // Phep nhan int da overflow.
long right = Math.multiplyExact((long) quantity, unitPrice);

System.out.println(wrong); // -1794967296
System.out.println(right); // 2500000000
~~~

Vế phải `quantity * unitPrice` có hai toán hạng `int`, nên thực hiện nhân `int` và **quay vòng theo 32 bit**. Việc gán kết quả đã sai vào `long` không thể sửa lại giá trị.

Để tính bằng `long`, cần **nâng kiểu trước khi nhân**, ví dụ `(long) quantity * unitPrice`. Dùng `Math.multiplyExact((long) quantity, unitPrice)` còn giúp báo lỗi nếu tích vượt `long`.

### 2.2. Overflow số nguyên mặc định không ném lỗi

~~~java
int wrappedInt = Integer.MAX_VALUE + 1;  // Integer.MIN_VALUE
long wrappedLong = Long.MAX_VALUE + 1L;  // Long.MIN_VALUE
~~~

Với phép cộng, trừ, nhân số nguyên nguyên thủy, Java thường cho kết quả theo biểu diễn bit với wraparound; **không có tự động phát hiện overflow**. Không nên dựa vào hành vi đó trong tính toán nghiệp vụ, trừ khi thuật toán cố ý sử dụng số học modulo và được tài liệu hóa.

Đặc biệt:

- `-Long.MIN_VALUE` không biểu diễn được dưới dạng số dương `long`; phép đổi dấu thông thường cũng có thể quay vòng.
- `Long.MIN_VALUE / -1L` không biểu diễn được kết quả toán học trong `long`; phép chia số nguyên có quy tắc riêng, **không tự ném lỗi overflow**.
- Chia cho **0** với số nguyên ném `ArithmeticException`, nhưng điều đó **không có nghĩa** mọi phép toán sai phạm vi đều tự ném lỗi.

Muốn chặn đổi dấu sai, dùng `Math.negateExact`; muốn kiểm tra các phép toán khác, dùng API `Math.*Exact` hoặc kiểu số phù hợp.

### 2.3. Ép kiểu thu hẹp có thể làm mất dữ liệu

~~~java
long count = 3_000_000_000L;
int wrong = (int) count; // Gia tri bi cat bot bit.

int safe = Math.toIntExact(count); // Nem ArithmeticException.
~~~

`Math.toIntExact(long)` chỉ trả `int` nếu giá trị nằm trong miền `int`; ngoài miền sẽ ném `ArithmeticException`. Dùng cast thông thường có thể làm thay đổi ý nghĩa số lượng hoặc timestamp.

**Không dùng `Math.toIntExact` như cách chuyển giá trị bất kỳ về int**; đây là phép chuyển **có kiểm tra miền**. Nếu nghiệp vụ cần số lượng lớn hơn, giữ kiểu `long` hoặc dùng mô hình rộng hơn thay vì ép xuống `int`.

## 3. Chuyển chuỗi thành số: tách lỗi cú pháp khỏi vượt miền

Đầu vào thực tế thường là JSON, CSV, API hoặc message với giá trị số đang ở dạng text. Hai chuỗi dưới đây có lỗi khác nhau:

~~~text
quantity = "hai"                 # Sai cu phap so.
quantity = "9223372036854775808" # La so nguyen hop le ve cu phap,
                                 # nhung vuot Long.MAX_VALUE.
~~~

`Long.parseLong()` ném `NumberFormatException` cho cả trường hợp sai cú pháp và vượt miền. Nếu muốn mã lỗi chính xác, có thể kiểm tra grammar trước, sau đó bắt overflow do parse:

~~~java
static long parseSignedLong(
    String raw, String missingCode,
    String syntaxCode, String rangeCode
) {
    if (raw == null || raw.isBlank()) {
        throw new IllegalArgumentException(missingCode);
    }
    String text = raw.trim();
    if (!text.matches("-?[0-9]+")) {
        throw new IllegalArgumentException(syntaxCode);
    }
    try {
        return Long.parseLong(text);
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException(rangeCode, ex);
    }
}
~~~

Đây là **grammar minh họa**: cho phép một dấu trừ tùy chọn, sau đó là một hoặc nhiều chữ số ASCII. Nó không nhận dấu `+`, dấu phẩy hàng nghìn, ký hiệu thập phân hay chữ số không phải ASCII. Hợp đồng thật cần xác định các biểu diễn được phép. Ví dụ `"-1"` parse thành công nhưng có thể bị **từ chối ở bước kiểm tra miền nghiệp vụ** nếu `quantity` phải dương.

**Không dùng `catch (Exception) { return 0; }`.** Cách này biến một bản ghi sai hoặc số vượt miền thành giá trị 0 có vẻ hợp lệ, có thể làm lệch tổng và đánh mất thông tin truy vết.

### 3.1. Các nhóm lỗi chuyển kiểu cần tách

| Mã lỗi | Ví dụ | Hành vi gợi ý |
| --- | --- | --- |
| `MISSING_QUANTITY` | `null`, chuỗi rỗng | Cách ly bản ghi hoặc từ chối tại nguồn |
| `INVALID_QUANTITY_FORMAT` | `"hai"`, `"1.5"` nếu chỉ nhận số nguyên | Báo lỗi cú pháp theo hợp đồng |
| `QUANTITY_OUT_OF_RANGE` | Chuỗi số vượt miền `long` | Cách ly hoặc đổi mô hình dữ liệu nếu nghiệp vụ cho phép |
| `INVALID_QUANTITY` | `0` hoặc số âm trong một giao dịch SALE | Báo lỗi miền nghiệp vụ |
| `AMOUNT_OVERFLOW` | `quantity × unitPrice` vượt `long` | Cách ly/dừng theo chính sách, không ghi số âm giả |
| `AGGREGATE_OVERFLOW` | Tổng nhóm vượt `long` dù từng bản ghi hợp lệ | Không công bố kết quả thiếu/sai; dùng kiểu rộng hơn |

Lỗi ở **từng bản ghi** và lỗi ở **tổng hợp của nhiều bản ghi** khác nhau: lỗi tổng hợp không nhất thiết quy trách nhiệm cho một bản ghi cụ thể nếu mọi bản ghi riêng lẻ đều hợp lệ.

## 4. Phép toán có kiểm tra: `Math.*Exact`

Java cung cấp các phép toán ném `ArithmeticException` khi kết quả không biểu diễn được trong kiểu nguyên đích.

| Phép toán | API | Dùng để |
| --- | --- | --- |
| Cộng | `Math.addExact(a, b)` | Tổng số lượng, doanh thu, bộ đếm |
| Trừ | `Math.subtractExact(a, b)` | Chênh lệch tồn kho, điều chỉnh |
| Nhân | `Math.multiplyExact(a, b)` | Số lượng × đơn giá, chuyển đơn vị |
| Đổi dấu | `Math.negateExact(value)` | Phát hiện `-Long.MIN_VALUE` |
| Chuyển `long` sang `int` | `Math.toIntExact(value)` | Kiểm tra range khi gọi API nhận `int` |

~~~java
long amount = Math.multiplyExact(quantity, unitPriceVnd);
long nextTotal = Math.addExact(currentTotal, amount);
long remaining = Math.subtractExact(available, requested);
~~~

`Math.addExact()` bảo vệ **phép cộng đang thực hiện**, không tự chứng minh dữ liệu hợp lệ hay đúng đơn vị. Ví dụ tổng VND với USD có thể không overflow nhưng vẫn **sai nghiệp vụ**.

### 4.1. Kiểm tra cả các bước trung gian

Giả sử chuyển `seconds` sang `milliseconds`:

~~~java
long millis = Math.multiplyExact(seconds, 1_000L);
~~~

Nếu `seconds` quá lớn, `Math.multiplyExact()` sẽ báo lỗi thay vì âm thầm tạo giá trị sai. Tương tự, các phép biến đổi tiền từ đơn vị lớn sang đơn vị nhỏ phải có quy tắc làm tròn và kiểm tra miền ở từng ranh giới.

**Cẩn trọng với biểu thức trung gian:** viết `Math.addExact(a * b, c)` vẫn để `a * b` có thể overflow **trước** khi `addExact()` nhận toán hạng. Hãy viết:

~~~java
long lineAmount = Math.multiplyExact(a, b);
long total = Math.addExact(lineAmount, c);
~~~

### 4.2. Phép cộng có kiểm tra và phép cộng nguyên thủy khác nhau

~~~java
long unchecked = java.util.stream.LongStream
    .of(Long.MAX_VALUE, 1L)
    .sum(); // Co the quay vong thanh Long.MIN_VALUE.

long checked = java.util.stream.LongStream
    .of(Long.MAX_VALUE, 1L)
    .reduce(0L, Math::addExact); // Nem ArithmeticException.
~~~

`LongStream.sum()`, `IntStream.sum()`, các phép cộng `long` trong một collector và `Collectors.summingLong(...)` **không mặc nhiên cung cấp bảo đảm kiểm tra overflow**. Nếu miền có thể vượt giới hạn, dùng phép gộp có kiểm tra hoặc kiểu số rộng hơn.

## 5. Tổng hợp theo nhóm: overflow có thể xuất hiện sau bước lọc

Trong Java Collections và Stream API, một pipeline phổ biến:

~~~java
Map<String, Long> amountBySku = acceptedSales.stream()
    .collect(Collectors.toMap(
        Sale::sku,
        sale -> Math.multiplyExact(
            sale.quantity(), sale.unitPriceVnd()
        ),
        Math::addExact,
        TreeMap::new
    ));

long grandTotal = amountBySku.values().stream()
    .reduce(0L, Math::addExact);
~~~

Đây là **đoạn minh họa**, với `Sale` đã được kiểm tra hợp đồng và khai báo `sku`, `quantity`, `unitPriceVnd`. Nó bảo vệ cả:

1. **Phép nhân** tiền của từng bản ghi.
2. **Phép cộng** khi nhiều bản ghi thuộc cùng SKU.
3. **Phép cộng** các tổng SKU thành tổng toàn batch.

Nếu bất kỳ phép toán nào overflow, phép tính phải báo lỗi; không được công bố kết quả trung gian như tổng chính thức. Trong hệ thống thực cần **ghi sink sau khi tính và đối soát xong**, hoặc dùng transaction/staging có rollback phù hợp.

### 5.1. Từng bản ghi hợp lệ không có nghĩa tổng sẽ vừa `long`

Hai giá trị đều hợp lệ riêng lẻ:

~~~text
record A: 9223372036854775807
record B:                   1
--------------------------------
total:    9223372036854775808
~~~

Tổng toán học vượt `Long.MAX_VALUE`. `Math.addExact(Long.MAX_VALUE, 1L)` ném `ArithmeticException`. **Đây là lỗi biểu diễn của phép tổng**, không phải bằng chứng rằng bản ghi B có giá trị sai.

### 5.2. Quy tắc gộp khi chạy song song

Với `parallelStream()` hoặc fan-in từ nhiều worker, phép gộp cần **kết hợp được** và có một định nghĩa số học thống nhất.

Về mặt toán học, phép cộng số nguyên chính xác có tính kết hợp:

\[
(a+b)+c=a+(b+c)
\]

Nhưng với kiểu `long` có miền hữu hạn, **một tổng trung gian có thể overflow** ngay cả khi tổng cuối cùng vừa miền, đặc biệt nếu cho phép số âm/dương bù trừ. Vì vậy:

- Nếu tất cả đóng góp **không âm**, bất kỳ tổng từng phần nào cũng không lớn hơn tổng cuối cùng; kiểm tra overflow là cách hợp lý để bảo vệ toàn bộ phép cộng.
- Nếu đóng góp có thể **âm hoặc dương**, một thứ tự cộng có thể overflow dù tổng sau cùng vừa `long`. Muốn kết quả độc lập thứ tự, cân nhắc **`BigInteger`** cho toàn bộ bước gộp, rồi chỉ thu hẹp ở đầu ra khi đã kiểm tra.
- Không nên ghi tác động phụ ngay trong accumulator của `Stream` song song. Một phép gộp ném lỗi có thể xảy ra sau khi công đoạn khác đã tạo dữ liệu tạm; sink cần bảo đảm **không công bố một phần**.

Ví dụ khi có hoàn tiền hoặc điều chỉnh âm, không nên chỉ “tắt exact” cho tiện chạy. Cần định nghĩa rõ dấu của từng event và quyết định kiểu số cho toàn bộ phép tổng.

## 6. Khi nào dùng `BigInteger` hoặc `BigDecimal`?

### 6.1. `BigInteger` cho tổng số nguyên vượt `long`

~~~java
BigInteger bigTotal = List.of(Long.MAX_VALUE, 1L).stream()
    .map(BigInteger::valueOf)
    .reduce(BigInteger.ZERO, BigInteger::add);

System.out.println(bigTotal); // 9223372036854775808
~~~

`BigInteger` biểu diễn số nguyên chính xác với độ lớn bị giới hạn chủ yếu bởi tài nguyên. Đổi lại, chi phí đối tượng, CPU, bộ nhớ và truyền dữ liệu thường lớn hơn `long`.

Nếu downstream chỉ nhận `long`, đừng viết `bigTotal.longValue()` vì phép này **có thể mất thông tin**. Dùng:

~~~java
long checked = bigTotal.longValueExact();
// Nem ArithmeticException neu ngoai mien long.
~~~

Các ranh giới với DB/schema/JSON/sink cũng phải đồng thuận về kiểu đủ rộng; nếu DB vẫn dùng `BIGINT` 64 bit, chỉ đổi aggregator thành BigInteger **chưa giải quyết được việc ghi kết quả**.

### 6.2. `BigDecimal` cho số thập phân và tiền

`double` sử dụng dấu phẩy động nhị phân và **không biểu diễn chính xác mọi số thập phân**, chẳng hạn 0,1. Ví dụ:

~~~java
double x = 0.1 + 0.2;
System.out.println(x); // Thong thuong: 0.30000000000000004
~~~

Để biểu diễn số tiền thập phân, có thể dùng `BigDecimal` từ **chuỗi thập phân**:

~~~java
BigDecimal price = new BigDecimal("12.34");
BigDecimal qty = new BigDecimal("3");
BigDecimal total = price.multiply(qty); // 37.02
~~~

Tránh `new BigDecimal(0.1)` nếu muốn chính xác giá trị thập phân **0,1**, vì nó lấy chính xác giá trị nhị phân của `double` vốn không bằng 0,1. Với một `double` đã tồn tại, `BigDecimal.valueOf(double)` dùng biểu diễn thập phân chuẩn của giá trị đó, nhưng **không thể khôi phục dữ liệu đã bị làm tròn ở nguồn**.

### 6.3. Chuyển tiền về đơn vị nhỏ nhất, không làm tròn ngầm

Nếu đơn vị tiền có **2 chữ số thập phân** và ta muốn lưu bằng số nguyên đơn vị nhỏ nhất:

~~~java
static long toMinorUnitsExact(String majorUnitsText, int scale) {
    BigDecimal value = new BigDecimal(majorUnitsText);
    return value.movePointRight(scale)
        .toBigIntegerExact()
        .longValueExact();
}

long cents = toMinorUnitsExact("12.34", 2); // 1234
~~~

Đầu vào `"12.345"` với `scale=2` không thể chuyển **chính xác** sang cents: `toBigIntegerExact()` sẽ ném `ArithmeticException`. Nếu nghiệp vụ cho phép làm tròn, phải xác nhận chính sách rõ ràng:

~~~java
BigDecimal rounded =
    new BigDecimal("12.345").setScale(2, RoundingMode.HALF_EVEN);
// rounded = 12.34
~~~

`HALF_EVEN`, `HALF_UP`, `DOWN` hoặc `UNNECESSARY` cho kết quả khác trong một số trường hợp. Không được tự chọn chính sách làm tròn khi báo cáo tiền hoặc tỷ lệ có quy định nghiệp vụ.

Đối với VND trong ví dụ chính, ta dùng **`long` đơn vị VND nguyên**, không dùng số thực. Nếu một nguồn cung cấp giá có phần lẻ hoặc currency khác, phải mở rộng hợp đồng thay vì tự bỏ phần thập phân.

### 6.4. `double`: vừa có mất chính xác, vừa có vô cực/NaN

Không phải mọi vấn đề số đều là **integer overflow**. Với dấu phẩy động:

~~~java
double tooLarge = Double.MAX_VALUE * 2.0; // Infinity
double notANumber = 0.0 / 0.0;            // NaN

boolean finite = Double.isFinite(tooLarge); // false
~~~

`double` có thể sinh `Infinity` hoặc `NaN` mà không ném `ArithmeticException` như phép `Math.addExact` cho số nguyên. Ngoài ra, cast từ `double` sang `long` **không phải chuyển đổi chính xác có kiểm tra**: phần lẻ bị bỏ và giá trị không hữu hạn/ngoài miền có quy tắc chuyển riêng.

Với dữ liệu cần chính xác số nguyên, hãy **kiểm tra hữu hạn, tính nguyên vẹn và miền giá trị** hoặc parse trực tiếp thành kiểu nguyên/decimal từ nguồn. Không dùng `Math.round()` để âm thầm biến một giá trị tiền không hợp đồng thành số nguyên.

## 7. Số và thời gian: sai đơn vị còn nguy hiểm hơn overflow

Thời gian trong pipeline thường được biểu diễn bằng:

- `Instant`: một thời điểm trên trục thời gian.
- `Duration`: khoảng thời gian giữa hai thời điểm.
- Epoch **seconds**, **milliseconds** hoặc **microseconds** dạng số nguyên.
- `LocalDateTime`, `ZonedDateTime`: biểu diễn thời gian địa phương có hoặc không có timezone.

### 7.1. Epoch seconds không phải epoch milliseconds

~~~java
long epochSeconds = 1_762_000_000L;

Instant correct = Instant.ofEpochSecond(epochSeconds);
Instant wrong = Instant.ofEpochMilli(epochSeconds);
~~~

Cùng số `1_762_000_000` nhưng hai phương thức hiểu khác **đơn vị theo hệ số 1.000**, dẫn đến hai thời điểm rất khác. Số không overflow nhưng **ý nghĩa thời gian đã sai**.

Nếu bắt buộc chuyển số:

~~~java
long epochMillis = Math.multiplyExact(epochSeconds, 1_000L);
Instant sameInstant = Instant.ofEpochMilli(epochMillis);
if (!correct.equals(sameInstant)) {
    throw new IllegalStateException("TIME_UNIT_MISMATCH");
}
~~~

Trong code production, ưu tiên đặt tên `epochSeconds`, `epochMillis`, `durationNanos` thay vì `time` hoặc `timestamp` chung chung. Nếu có thể, truyền `Instant`/`Duration` qua các công đoạn thay vì nhiều số `long` không ghi đơn vị.

### 7.2. Chuyển `Duration` sang millis có thể vượt miền

~~~java
Duration elapsed = Duration.between(start, end);
long elapsedMillis = elapsed.toMillis();
~~~

`Duration.toMillis()` có thể ném `ArithmeticException` khi độ lớn vượt phạm vi `long` mili giây. `Instant.toEpochMilli()` cũng có thể không biểu diễn được một `Instant` ở giới hạn xa dưới dạng epoch milliseconds.

Vì vậy, **không ép một `Duration` lớn thành `int` milliseconds** trước khi đo đạc hoặc cộng tổng:

~~~java
long ms = elapsed.toMillis();
int msForLegacyApi = Math.toIntExact(ms);
~~~

Khi cần tổng thời gian xử lý trên hàng triệu sự kiện, tổng các `durationMs` có thể vượt `long` dù mỗi duration là hợp lệ. Hãy xem xét `BigInteger` cho **tổng thời lượng rất lớn**, hoặc giữ đại lượng đủ chính xác và giới hạn phạm vi window.

### 7.3. Thời gian cần hợp đồng timezone và cửa sổ

Nếu dữ liệu có `occurredAt = "2026-11-01T10:00:00Z"`, parse thành `Instant` là một cách giữ thời điểm tuyệt đối. Với chuỗi có offset khác `Z`, có thể dùng `OffsetDateTime.parse(text).toInstant()` theo định dạng được hỗ trợ.

Không tự suy một chuỗi **không có timezone** là UTC nếu producer chưa xác nhận. Với báo cáo ngày theo Việt Nam, xác định biên theo `Asia/Ho_Chi_Minh` rồi chuyển sang `Instant` để so sánh; không gộp nhầm ngày địa phương với ngày UTC.

Một cửa sổ event time thường được biểu diễn là **`[startInclusive, endExclusive)`**, tránh tính một sự kiện ở đúng mốc kết thúc vào cả hai cửa sổ liền kề.

### 7.4. Timestamp lỗi, duration âm và dữ liệu đến muộn

Không đánh đồng:

| Tình huống | Loại vấn đề | Hướng xử lý |
| --- | --- | --- |
| Timestamp sai cú pháp | Lỗi parse/contract | Quarantine có mã lý do |
| Timestamp thiếu múi giờ | Không rõ ngữ nghĩa thời điểm | Yêu cầu hợp đồng, không tự đoán |
| `end` sớm hơn `start` | Có thể lỗi clock hoặc nguồn | Xác minh hợp đồng; không tự `abs()` |
| Event đến muộn nhưng timestamp hợp lệ | Tình huống vận hành streaming | Watermark và allowed lateness |
| `Duration`/epoch conversion overflow | Lỗi miền biểu diễn | Báo lỗi hoặc dùng kiểu biểu diễn khác |

Đặc biệt, không dùng giá trị âm của `Duration` làm **giá trị tuyệt đối** theo thói quen: như vậy có thể che giấu lỗi thứ tự thời gian hoặc đồng hồ nguồn.

## 8. Thiết kế đường lỗi cho phép tính có kiểm tra

~~~mermaid
flowchart LR
    A["Nguồn / decode"] --> B["Parse và kiểm tra miền số"]
    B -->|Sai kiểu / vượt miền| Q["Quarantine + reason"]
    B -->|Hợp lệ| C["Chuẩn hóa + dedup"]
    C -->|Replay nguyên vẹn| D["DUPLICATE, không cộng lại"]
    C -->|Xung đột| Q
    C -->|Sự kiện mới| E["Math.multiplyExact"]
    E -->|Overflow bản ghi| Q
    E -->|Hợp lệ| F["Group / Math.addExact"]
    F -->|Overflow tổng| X["Fail aggregate / không publish"]
    F -->|Tổng hợp hợp lệ| G["Đối soát"]
    G -->|Đạt| H["Ghi sink có version"]
~~~

### 8.1. Phân biệt hai loại lỗi

**Lỗi bản ghi:** giá trị vượt miền trong lúc parse hoặc `quantity × unitPrice` overflow. Hợp đồng có thể cho phép **cách ly bản ghi** và tiếp tục tổng hợp các sự kiện hợp lệ còn lại, nhưng phải công bố rằng kết quả **chỉ phản ánh tập accepted**.

**Lỗi tổng hợp:** mọi bản ghi riêng lẻ có thể hợp lệ nhưng `sum` của một nhóm vượt kiểu đích. Khi ấy không thể tiếp tục và âm thầm bỏ một bản ghi để vừa miền. Cần **fail aggregate**, chuyển sang kiểu rộng hơn hoặc cơ chế chia nhỏ hợp lệ theo nghiệp vụ rồi mới công bố.

### 8.2. Retry không sửa được overflow dữ liệu

Retry cùng một bản ghi `"9223372036854775808"` vào `Long.parseLong` không làm giá trị trở nên vừa `long`. Hãy sửa **schema/kiểu đích hoặc dữ liệu nguồn theo thẩm quyền**, không retry vô hạn.

Trong batch, một lỗi tổng có thể làm lô thất bại. Trong streaming, lỗi tổng có thể làm một window/partition thất bại; hệ thống cần chính sách xử lý trạng thái, cảnh báo, backpressure và replay. **Không đánh dấu đã xử lý thành công ở sink khi còn lỗi số học chưa giải quyết.**

## 9. Ví dụ Java 17 hoàn chỉnh: từ chuỗi đến doanh thu đúng

### 9.1. Dữ liệu và quy tắc

Giả sử batch `SALE_V1` gồm 10 lần nhận bản ghi. Các trường số ở dạng chuỗi thập phân; tiền dùng **VND nguyên**; `eventId` định danh duy nhất sự kiện SALE đã hoàn tất.

| Row | Event ID | SKU | Số lượng | Đơn giá VND | Kết quả |
| --- | --- | --- | --- | --- | --- |
| R-01 | E-01 | ` pen ` | `2` | `5000` | Accepted → 10.000 VND |
| R-02 | E-02 | BOOK | `1` | `20000` | Accepted → 20.000 VND |
| R-03 | E-03 | PEN | `3` | `5000` | Accepted → 15.000 VND |
| R-04 | E-04 | PEN | `9223372036854775808` | `5000` | `QUANTITY_OUT_OF_RANGE` |
| R-05 | E-05 | PEN | `2` | `9223372036854775807` | `AMOUNT_OVERFLOW` |
| R-06 | E-06 | BOOK | `-1` | `20000` | `INVALID_QUANTITY` |
| R-07 | E-07 | PEN | `1` | `abc` | `INVALID_PRICE_FORMAT` |
| R-08 | E-02 | BOOK | `1` | `20000` | Duplicate R-02 |
| R-09 | E-01 | PEN | `4` | `5000` | `EVENT_ID_CONFLICT` |
| R-10 | E-08 | BOOK | `1` | `5000` | `INVALID_EVENT_TIME` |

R-01 tới R-09 có timestamp hợp lệ, R-10 có timestamp `"bad-time"`. `eventId` được giữ **phân biệt hoa/thường**; `sku` được cắt khoảng trắng và viết hoa bằng `Locale.ROOT`. Cùng ID và cùng nội dung nghiệp vụ chuẩn hóa là duplicate; cùng ID nhưng nội dung khác là xung đột.

| Chỉ số sau xử lý | Giá trị |
| --- | ---: |
| Bản ghi đầu vào | **10** |
| Sự kiện hợp lệ duy nhất | **3** |
| Duplicate | **1** |
| Quarantine | **6** |
| Doanh thu PEN | **25.000 VND** |
| Doanh thu BOOK | **20.000 VND** |
| **Tổng doanh thu** | **45.000 VND** |

Bất biến:

\[
10 = 3_{\mathrm{accepted}}+1_{\mathrm{duplicate}}+6_{\mathrm{quarantined}}
\]

\[
45000 = 10000+20000+15000 = 25000_{\mathrm{PEN}}+20000_{\mathrm{BOOK}}
\]

Chương trình còn thử một phép cộng `Long.MAX_VALUE + 1` để chứng minh overflow bị phát hiện và `BigInteger` vẫn giữ tổng toán học chính xác.

### 9.2. Mã Java 17 có thể chạy độc lập

Lưu thành **OverflowSafeAggregationDemo.java**:

~~~java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class OverflowSafeAggregationDemo {
    record RawRow(
        String rowId, String eventId, String sku,
        String quantityText, String priceText, String occurredAtText
    ) {}

    record Sale(
        String eventId, String sku, long quantity,
        long unitPriceVnd, long amountVnd, Instant occurredAt
    ) {}

    record Payload(
        String sku, long quantity, long unitPriceVnd,
        Instant occurredAt
    ) {}

    record Problem(String rowId, String reasonCode) {}

    static String required(String text, String missingCode) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException(missingCode);
        }
        return text.trim();
    }

    static long parseWholeNumber(
        String raw, String missing, String badFormat, String outOfRange
    ) {
        String text = required(raw, missing);
        if (!text.matches("-?[0-9]+")) {
            throw new IllegalArgumentException(badFormat);
        }
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(outOfRange);
        }
    }

    // Chi tra ve Sale da co kieu va duoc kiem tra hop dong.
    static Sale validateAndNormalize(RawRow raw) {
        if (raw == null) {
            throw new IllegalArgumentException("NULL_RECORD");
        }
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String sku = required(raw.sku(), "MISSING_SKU")
            .toUpperCase(Locale.ROOT);
        if (!Set.of("PEN", "BOOK").contains(sku)) {
            throw new IllegalArgumentException("UNKNOWN_SKU");
        }

        long qty = parseWholeNumber(
            raw.quantityText(),
            "MISSING_QUANTITY",
            "INVALID_QUANTITY_FORMAT",
            "QUANTITY_OUT_OF_RANGE"
        );
        if (qty <= 0) {
            throw new IllegalArgumentException("INVALID_QUANTITY");
        }

        long price = parseWholeNumber(
            raw.priceText(),
            "MISSING_PRICE",
            "INVALID_PRICE_FORMAT",
            "PRICE_OUT_OF_RANGE"
        );
        if (price < 0) {
            throw new IllegalArgumentException("INVALID_PRICE");
        }

        Instant occurredAt;
        try {
            occurredAt = Instant.parse(
                required(raw.occurredAtText(), "MISSING_EVENT_TIME"));
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException("INVALID_EVENT_TIME");
        }

        long amount;
        try {
            amount = Math.multiplyExact(qty, price);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException("AMOUNT_OVERFLOW");
        }
        return new Sale(id, sku, qty, price, amount, occurredAt);
    }

    static Payload payload(Sale sale) {
        return new Payload(
            sale.sku(), sale.quantity(), sale.unitPriceVnd(),
            sale.occurredAt()
        );
    }

    // Chuyen tu don vi lon sang don vi nho nhat KHONG lam tron ngam.
    static long toMinorUnitsExact(String decimalText, int scale) {
        return new BigDecimal(decimalText)
            .movePointRight(scale)
            .toBigIntegerExact()
            .longValueExact();
    }

    public static void main(String[] args) {
        String t1 = "2026-11-01T09:01:00Z";
        String t2 = "2026-11-01T09:02:00Z";
        String t3 = "2026-11-01T09:03:00Z";

        List<RawRow> input = List.of(
            new RawRow("R-01", "E-01", " pen ", "2", "5000", t1),
            new RawRow("R-02", "E-02", "BOOK", "1", "20000", t2),
            new RawRow("R-03", "E-03", "PEN", "3", "5000", t3),
            new RawRow("R-04", "E-04", "PEN",
                "9223372036854775808", "5000", t3),
            new RawRow("R-05", "E-05", "PEN",
                "2", "9223372036854775807", t3),
            new RawRow("R-06", "E-06", "BOOK", "-1", "20000", t3),
            new RawRow("R-07", "E-07", "PEN", "1", "abc", t3),
            new RawRow("R-08", "E-02", "BOOK", "1", "20000", t2),
            new RawRow("R-09", "E-01", "PEN", "4", "5000", t1),
            new RawRow("R-10", "E-08", "BOOK", "1", "5000",
                "bad-time")
        );

        Map<String, Payload> seen = new LinkedHashMap<>();
        List<Sale> accepted = new ArrayList<>();
        List<Problem> quarantine = new ArrayList<>();
        int duplicate = 0;

        for (RawRow raw : input) {
            Sale sale;
            try {
                sale = validateAndNormalize(raw);
            } catch (IllegalArgumentException ex) {
                quarantine.add(new Problem(
                    raw == null ? "<null>" : raw.rowId(),
                    ex.getMessage()));
                continue;
            }

            Payload previous = seen.putIfAbsent(
                sale.eventId(), payload(sale));
            if (previous == null) {
                accepted.add(sale);
            } else if (previous.equals(payload(sale))) {
                duplicate++;
            } else {
                quarantine.add(new Problem(
                    raw.rowId(), "EVENT_ID_CONFLICT"));
            }
        }

        // Tong hop CHI sau khi validate va dedup.
        // Overflow o cap nhom se nem ArithmeticException.
        Map<String, Long> bySku = accepted.stream()
            .collect(Collectors.toMap(
                Sale::sku,
                Sale::amountVnd,
                Math::addExact,
                TreeMap::new
            ));

        long grandTotal = bySku.values().stream()
            .reduce(0L, Math::addExact);

        if (input.size() != accepted.size() + duplicate + quarantine.size()
            || accepted.size() != 3 || duplicate != 1
            || quarantine.size() != 6 || grandTotal != 45_000L) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        bySku.forEach((sku, amount) ->
            System.out.printf("%s=%d VND%n", sku, amount));
        System.out.printf(
            "input=%d accepted=%d duplicate=%d quarantined=%d%n",
            input.size(), accepted.size(), duplicate, quarantine.size());
        System.out.println("total=" + grandTotal + " VND");

        Map<String, Long> reasonCounts = quarantine.stream()
            .collect(Collectors.groupingBy(
                Problem::reasonCode,
                TreeMap::new,
                Collectors.counting()
            ));
        reasonCounts.forEach((code, count) ->
            System.out.printf("quarantine.%s=%d%n", code, count));

        // Hai so long hop le rieng le; tong vuot Long.MAX_VALUE.
        boolean checkedOverflow = false;
        try {
            Math.addExact(Long.MAX_VALUE, 1L);
        } catch (ArithmeticException ex) {
            checkedOverflow = true;
        }
        if (!checkedOverflow) {
            throw new IllegalStateException("EXPECTED_OVERFLOW_NOT_FOUND");
        }

        BigInteger wideSum = Stream.of(Long.MAX_VALUE, 1L)
            .map(BigInteger::valueOf)
            .reduce(BigInteger.ZERO, BigInteger::add);
        if (!wideSum.equals(
                new BigInteger("9223372036854775808"))) {
            throw new IllegalStateException("WIDE_SUM_MISMATCH");
        }

        long usdCents = toMinorUnitsExact("12.34", 2);
        if (usdCents != 1234L) {
            throw new IllegalStateException("MINOR_UNIT_MISMATCH");
        }

        System.out.println("wideSum=" + wideSum);
        System.out.println("usdCents=" + usdCents);
        System.out.println("checkedOverflow=" + checkedOverflow);
    }
}
~~~

Chạy:

~~~bash
javac OverflowSafeAggregationDemo.java
java OverflowSafeAggregationDemo
~~~

Đầu ra dự kiến:

~~~text
BOOK=20000 VND
PEN=25000 VND
input=10 accepted=3 duplicate=1 quarantined=6
total=45000 VND
quarantine.AMOUNT_OVERFLOW=1
quarantine.EVENT_ID_CONFLICT=1
quarantine.INVALID_EVENT_TIME=1
quarantine.INVALID_PRICE_FORMAT=1
quarantine.INVALID_QUANTITY=1
quarantine.QUANTITY_OUT_OF_RANGE=1
wideSum=9223372036854775808
usdCents=1234
checkedOverflow=true
~~~

### 9.3. Vì sao phân chia như vậy?

| Bước | Việc thực hiện | Điều được bảo vệ |
| --- | --- | --- |
| `RawRow` | Giữ chuỗi đầu vào và `rowId` | Truy được bản ghi gây lỗi |
| `parseWholeNumber` | Phân biệt lỗi grammar và vượt miền `long` | Không đánh đồng sai kiểu với overflow |
| `validateAndNormalize` | Kiểm tra giá, lượng, SKU, thời gian; nhân có kiểm tra | Không đưa amount overflow vào bước tổng |
| `seen` | So cùng ID và payload nghiệp vụ | Replay không làm tăng doanh thu |
| `bySku` | Gộp theo SKU bằng `Math.addExact` | Ngăn overflow tổng từng nhóm |
| `grandTotal` | Tổng các nhóm bằng `Math.addExact` | Ngăn overflow tổng toàn batch |
| `reasonCounts` | Đếm bản ghi bị cách ly theo nguyên nhân | Không làm biến mất dòng lỗi |
| `wideSum` | Dùng `BigInteger` cho kết quả quá `long` | Không thu hẹp mất dữ liệu |
| `toMinorUnitsExact` | Chuyển tiền decimal sang đơn vị nhỏ nhất | Không làm tròn hoặc ép kiểu âm thầm |

**Giới hạn ví dụ:** Đây là batch trong bộ nhớ, **không có transaction/sink thực tế**, chưa ghi quarantine bền vững, chưa xử lý cập nhật/hoàn tiền và chưa cung cấp state dedup xuyên restart. Chương trình minh họa nguyên tắc phát hiện overflow và kiểm tra kết quả; hệ thống thật cần test thêm schema, phép gộp lớn, concurrent writes, dữ liệu tham chiếu, bảo mật và chính sách công bố báo cáo.

Trong ví dụ, cùng `eventId` với số lượng khác được coi là **xung đột**, không phải chỉnh sửa hợp lệ. Nếu nghiệp vụ cho phép correction, phải thiết kế `revision` hoặc `correctionOf` và quy tắc điều chỉnh tổng, thay vì dùng dedup giữ bản đầu một cách tùy tiện.

## 10. Batch, streaming và xử lý phân tán

### 10.1. Batch

Batch hữu hạn thuận lợi cho việc **biết trước tập bản ghi và đối soát**:

1. Khóa phiên bản schema, đơn vị và snapshot nguồn.
2. Parse/validate; đếm bản ghi hỏng theo nguyên nhân.
3. Dedup theo khóa và trạng thái hợp đồng.
4. Cộng bằng phép toán exact, hoặc dùng `BigInteger`/`BigDecimal` theo miền giá trị dự kiến.
5. Đối soát `accepted + duplicate + invalid` với đầu vào, và tổng theo nhóm với tổng chung.
6. Chỉ sau khi thành công mới ghi kết quả có `batchId`/`version`, theo cơ chế thay thế/upsert hoặc transaction phù hợp.

Đừng dựa vào việc “lần trước chạy không overflow” để bỏ kiểm tra. Dữ liệu mới, khối lượng cao hơn hoặc thay đổi phạm vi lọc có thể làm tổng vượt miền trong batch tiếp theo.

### 10.2. Streaming

Trong streaming, kết quả được cập nhật liên tục theo thời gian và khóa:

| Yếu tố | Thiết kế cần làm rõ |
| --- | --- |
| **Số học** | Số tiền và count dùng kiểu nào? Overflow giữa cửa sổ xử lý thế nào? |
| **Thời gian** | Epoch đơn vị nào, event time hay processing time? |
| **Window** | Tumbling/sliding/session; biên và timezone |
| **State** | Tổng nhóm hiện tại, state dedup và thời gian giữ |
| **Late events** | Kết quả cửa sổ đã công bố có được điều chỉnh không? |
| **Checkpoint** | Khôi phục state và offset, không nhân đôi phép cộng |
| **Backpressure** | Nếu một window lỗi hoặc sink chậm, source và buffer ra sao? |
| **Retry** | Không retry vô hạn lỗi dữ liệu/overflow; tránh ghi trùng sau crash |

Ví dụ một cửa sổ doanh thu `[10:00,10:05)` dùng event time. Sự kiện xảy ra 10:04 nhưng đến 10:08 có thể vẫn thuộc cửa sổ đó theo chính sách lateness. Nếu thêm nó khiến tổng vượt `long`, không được ghi đè báo cáo cũ bằng số đã quay vòng. Cần **báo lỗi tổng hợp hoặc chuyển sang kiểu rộng** và phát bản sửa đổi có version theo hợp đồng.

### 10.3. Phân tán

Khi dữ liệu được chia cho nhiều worker:

- Mỗi worker phải dùng cùng kiểu số, currency/đơn vị, thời gian và contract version.
- Tổng từng partition có thể **vừa `long`**, nhưng fan-in của các partition **vẫn overflow**.
- Nếu có dòng điều chỉnh âm/dương, thứ tự gộp khác nhau có thể khiến một tổng trung gian overflow; muốn độc lập thứ tự có thể gộp bằng `BigInteger` trước.
- Không được dùng `Collectors.summingLong()` vì ngắn gọn rồi bỏ qua nhu cầu phát hiện tràn số.
- Sink phải ghi theo khóa idempotency và version/transaction phù hợp để retry không nhân đôi tác động.
- Tính toán có kiểm tra có thể tốn CPU và làm giảm throughput so với phép toán nguyên thủy; hãy đo, nhưng không đánh đổi tính đúng đắn một cách ngầm định.

### 10.4. Khác biệt giữa overflow và quá tải tài nguyên

**Numeric overflow** là kết quả không biểu diễn được trong kiểu số đã chọn. **Backpressure/quá tải** là hệ thống không xử lý kịp dữ liệu với tài nguyên hiện có. Chúng có thể xảy ra cùng lúc nhưng cần cách xử lý riêng:

- Tăng RAM hoặc số worker **không làm `long` rộng hơn**.
- Chuyển sang `BigInteger` có thể khắc phục giới hạn biểu diễn nhưng **tăng chi phí CPU, heap, serialization và checkpoint**.
- Thu hẹp window hoặc chia nhóm có thể giảm tổng từng phần, nhưng chỉ hợp lệ nếu không làm mất khả năng tổng hợp toàn bộ kết quả yêu cầu.

## 11. Kiểm thử và giám sát

### 11.1. Bộ kiểm thử biên

| Tình huống | Kết quả mong đợi |
| --- | --- |
| `int × int` vượt 32 bit nhưng vừa `long` | Nâng kiểu trước khi nhân; kết quả đúng |
| `Long.MAX_VALUE + 1` | `Math.addExact` ném `ArithmeticException` |
| `Long.MIN_VALUE - 1` | `Math.subtractExact` phát hiện overflow |
| `-Long.MIN_VALUE` | `Math.negateExact` phát hiện overflow |
| `Math.toIntExact(3_000_000_000L)` | Ném `ArithmeticException` |
| Chuỗi số vượt miền `long` | `QUANTITY_OUT_OF_RANGE`/`PRICE_OUT_OF_RANGE` |
| Chuỗi `"abc"` | `INVALID_*_FORMAT` |
| `quantity=0` hoặc âm trong SALE | `INVALID_QUANTITY` |
| `quantity × unitPrice` vượt `long` | `AMOUNT_OVERFLOW`, không cộng vào doanh thu |
| Từng line amount vừa `long`, nhưng tổng nhóm vượt | `AGGREGATE_OVERFLOW` hoặc dùng `BigInteger` |
| Chuyển `"12.34"` thành cents | Trả 1234 đơn vị nhỏ nhất |
| Chuyển `"12.345"` thành cents không làm tròn | Ném `ArithmeticException` |
| `Double.NaN`, `Infinity` | Từ chối khi hợp đồng yêu cầu giá trị hữu hạn |
| Epoch seconds bị hiểu thành millis | Kiểm thử phát hiện sai đơn vị và ngày |
| `Duration` quá miền `long millis` | Không cast âm thầm; báo lỗi khi chuyển |
| Replay nguyên vẹn | Không cộng tiền lần thứ hai |
| Hai worker cùng cộng một sự kiện | Sink/idempotency ngăn tính trùng |
| Kết quả tổng overflow ở một partition | Không công bố bản tổng thiếu/không hợp lệ |

### 11.2. Các bất biến đối soát

Với batch minh họa:

\[
10 = 3_{\mathrm{accepted}}+1_{\mathrm{duplicate}}+6_{\mathrm{quarantined}}
\]

Nếu có lớp lọc theo phạm vi hoặc pending, phải thêm các nhóm đó để vẫn **đầy đủ và không chồng lấn**. Đồng thời:

\[
\sum_{\mathrm{accepted}}(\mathrm{quantity}\times\mathrm{unitPrice})
=\sum_{\mathrm{SKU}}\mathrm{amountBySku}
=\mathrm{grandTotal}
\]

Đây là đối soát **trên tập accepted**; nó không chứng minh tất cả sự kiện của nguồn đã được xử lý nếu dữ liệu còn trong quarantine hoặc chưa đến.

### 11.3. Chỉ số vận hành

| Chỉ số | Ý nghĩa |
| --- | --- |
| `parse_error_count_by_field` | Tần suất sai định dạng hoặc giá trị thiếu |
| `out_of_range_count` | Dữ liệu vượt miền của kiểu đã chọn |
| `line_amount_overflow_count` | Bản ghi có phép nhân vượt miền |
| `aggregate_overflow_count` | Số nhóm/batch/window không thể tổng hợp bằng kiểu hiện tại |
| `checked_arithmetic_failure_count` | Tổng số lần kiểm tra exact thất bại |
| `quarantine_count`, `quarantine_oldest_age` | Dữ liệu lỗi còn chờ xử lý |
| `duplicate_count`, `reconciliation_mismatch_count` | Tác động replay và tính đầy đủ |
| `window_lag`, `event_to_publish_latency` | Độ mới của báo cáo theo thời gian |
| `cpu`, `heap`, `state_bytes`, `checkpoint_duration` | Chi phí khi dùng kiểu số và state rộng hơn |
| `schema_version`, `currency`, `numeric_unit` | Truy vết nguyên nhân thay đổi miền số liệu |

Không đưa số tiền hoặc ID nhạy cảm vào nhãn metric có cardinality cao. Lưu lý do và tham chiếu lỗi tại nơi có kiểm soát truy cập.

## 12. Những hiểu nhầm thường gặp

| Nhầm lẫn | Điều đúng |
| --- | --- |
| “Gán kết quả vào `long` là đủ tránh tràn số.” | Phép `int * int` có thể overflow trước phép gán. |
| “Java tự ném lỗi khi cộng `int` hoặc `long` vượt miền.” | Phép toán nguyên thủy thường wraparound; dùng `Math.*Exact`. |
| “`LongStream.sum()` chắc chắn kiểm tra overflow.” | Không; cần reduce exact hoặc kiểu rộng. |
| “Từng record hợp lệ thì tổng group không bao giờ overflow.” | Tổng nhiều giá trị có thể vượt `long`. |
| “`Math.addExact(a * b,c)` kiểm tra cả phép nhân.” | Không; `a*b` được tính trước, cần `multiplyExact`. |
| “`BigInteger.longValue()` luôn trả kết quả đúng.” | Có thể thu hẹp mất dữ liệu; dùng `longValueExact()`. |
| “Dùng `double` sẽ tự đủ chính xác cho tiền.” | Dấu phẩy động nhị phân có thể làm tròn; dùng decimal hoặc minor units. |
| “`new BigDecimal(0.1)` biểu diễn đúng thập phân 0,1.” | Lấy giá trị nhị phân của double; dùng chuỗi `"0.1"` khi có thể. |
| “Chuyển sang `BigDecimal` luôn khỏi cần rounding policy.” | Phép chia/chuyển scale vẫn cần quy tắc làm tròn khi không biểu diễn được chính xác. |
| “Timestamp là `long` nên không thể nhầm đơn vị.” | Epoch seconds/millis/micros là các đơn vị khác nhau. |
| “`Duration.toMillis()` không thể overflow.” | Có thể ném `ArithmeticException` với duration quá lớn. |
| “Retry sẽ sửa `Long.parseLong` bị out-of-range.” | Không; phải sửa kiểu/giá trị theo hợp đồng. |
| “Một worker tính tổng đúng thì fan-in toàn hệ thống cũng đúng.” | Tổng các partition có thể overflow hoặc bị đếm trùng. |
| “Tăng RAM giúp tổng `long` chứa được số lớn hơn.” | Giới hạn bit của kiểu không thay đổi. |

## 13. Tự kiểm tra

### Câu hỏi

1. Vì sao `long total = quantity * price;` có thể sai nếu `quantity` và `price` đều là `int`?
2. Với `quantity=50_000`, `price=50_000`, kết quả đúng là bao nhiêu VND? Sử dụng API Java nào để vừa tính đúng vừa phát hiện overflow ở mức `long`?
3. `Long.parseLong("9223372036854775808")` và `Long.parseLong("abc")` cùng ném `NumberFormatException`. Làm sao phân biệt mã lỗi nghiệp vụ?
4. Khi nào nên dùng `Math.addExact`, khi nào nên dùng `BigInteger`?
5. Hai line amount đều vừa `long`, nhưng tổng vượt `Long.MAX_VALUE`. Có nên cách ly bản ghi thứ hai như dữ liệu sai không?
6. Một pipeline có hoàn tiền âm và doanh thu dương. Vì sao kết quả phép cộng checked có thể phụ thuộc thứ tự trong khi tổng toán học cuối vẫn vừa `long`?
7. Tại sao không nên dùng `BigInteger.longValue()` để đưa tổng vào API downstream nhận `long`?
8. Chuyển số tiền `"12.345"` đơn vị lớn thành đơn vị nhỏ nhất với hai chữ số thập phân và **không cho làm tròn** sẽ xảy ra điều gì?
9. Một timestamp số `1_762_000_000` được producer mô tả là epoch seconds. Nên dùng `Instant.ofEpochSecond` hay `ofEpochMilli`? Nếu đổi thành milliseconds cần thao tác nào?
10. Event time 10:04 được nhận lúc 10:08. Nó có mặc nhiên sai hoặc trùng không? Cần quy định gì khi tính cửa sổ 10:00–10:05?
11. Pipeline có 10 bản ghi: 3 accepted, 1 duplicate, 5 quarantined. Phép đối soát có đạt không?
12. Vì sao phải kiểm tra tràn số cả ở giai đoạn **fan-in các tổng từ nhiều worker**?
13. Khi bảng thống kê có `count` vượt `int` nhưng vẫn vừa `long`, nên xử lý ranh giới chuyển kiểu như thế nào?

### Gợi ý trả lời

1. Hai toán hạng `int` được nhân bằng `int` trước khi gán; phép nhân đã overflow thì gán vào `long` không sửa được.
2. **2.500.000.000 VND**; dùng `Math.multiplyExact((long) quantity, price)`.
3. Định nghĩa grammar rõ để kiểm tra **sai cú pháp**, sau đó parse và bắt lỗi **vượt miền**, phát mã riêng.
4. Dùng `Math.addExact` khi hợp đồng cho phép miền `long` và overflow phải dừng; dùng `BigInteger` khi tổng hợp lệ có thể vượt `long` hoặc cần kết quả độc lập thứ tự cộng của các số âm/dương lớn.
5. **Không tự quy trách nhiệm cho bản ghi thứ hai.** Đó là lỗi **miền của bộ tổng hợp**; cần dùng kiểu rộng hơn hoặc dừng công bố theo hợp đồng.
6. Vì tổng trung gian theo một thứ tự có thể vượt giới hạn `long` trước khi được bù trừ; dùng `BigInteger` cho bước gộp nếu muốn tránh phụ thuộc thứ tự.
7. Vì có thể cắt mất bit; `longValueExact()` kiểm tra miền và báo lỗi nếu không thể biểu diễn.
8. Phép chuyển chính xác như `toBigIntegerExact()` **ném `ArithmeticException`**; làm tròn chỉ khi chính sách đã xác nhận.
9. Dùng `Instant.ofEpochSecond`. Nếu cần đổi sang millis dùng `Math.multiplyExact(seconds,1000L)` và kiểm tra tính đúng đơn vị.
10. **Không.** Có thể là sự kiện hợp lệ đến muộn; cần quy định event time, watermark, allowed lateness, cập nhật kết quả và dedup.
11. **Không đạt:** 3 + 1 + 5 = 9, còn một bản ghi chưa có trạng thái.
12. Vì tổng cộng nhiều partition có thể vượt `long` dù từng partition nhỏ; còn cần bảo đảm không gộp trùng do retry.
13. Giữ `long` qua các công đoạn nếu downstream hỗ trợ; nếu buộc phải chuyển về `int`, dùng `Math.toIntExact` và xử lý lỗi miền thay vì cast.

## Ghi nhớ

- **Tràn số có thể xảy ra trước phép gán**, ở ranh giới parse/cast, trong phép nhân từng dòng hoặc phép cộng tổng nhóm.
- **`Math.*Exact` phát hiện overflow**, nhưng **không tự bảo đảm** đúng đơn vị, kiểu nghiệp vụ, khóa trùng hay tính đầy đủ dữ liệu.
- **`BigInteger` và `BigDecimal`** giúp biểu diễn số lớn/thập phân chính xác hơn theo hợp đồng, đổi lại chi phí tài nguyên và yêu cầu schema downstream.
- **`double` không phù hợp để tự coi là biểu diễn tiền chính xác**; số học dấu phẩy động còn có Infinity/NaN và sai số làm tròn.
- **Epoch seconds, milliseconds và thời gian địa phương** cần đơn vị/múi giờ rõ ràng; `Duration` cũng có giới hạn khi chuyển sang kiểu nguyên.
- **Chỉ tổng hợp sự kiện đã validate và dedup**; đối soát tất cả nhánh, dừng công bố khi tổng overflow, và có version/idempotency khi ghi kết quả.
- Trong **batch, streaming và xử lý phân tán**, phải kiểm soát overflow cả ở partial aggregate, fan-in, state, cửa sổ, retry, checkpoint và sink.

Trong **DATA_PROCESSING**, một pipeline chỉ thật sự đúng khi các công đoạn **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp** giữ nguyên **ý nghĩa số và thời gian** từ nguồn đến kết quả. Hãy kiểm tra **kiểu, miền giá trị, đơn vị, phép toán trung gian và tổng hợp cuối** trước khi tối ưu thông lượng hoặc công bố số liệu.
