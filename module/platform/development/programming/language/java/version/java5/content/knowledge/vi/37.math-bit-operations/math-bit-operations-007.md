# Literal số thực hệ mười sáu và biểu diễn nhị phân chính xác

## 1. Vì sao Java có literal số thực hệ mười sáu?

Các literal số thực thông thường trong Java thường được viết ở hệ mười, chẳng hạn `0.5`, `3.25` hoặc `0.1`. Tuy nhiên, `float` và `double` được lưu theo chuẩn dấu phẩy động nhị phân IEEE 754. Một số giá trị thập phân không thể biểu diễn chính xác bằng hữu hạn bit nhị phân, dù chúng trông ngắn gọn trong mã nguồn.

Java 5 bổ sung literal số thực hệ mười sáu (hexadecimal floating-point literal). Cú pháp này viết trực tiếp phần significand theo hệ 16 và số mũ theo lũy thừa cơ số 2. Nó hữu ích khi cần thể hiện một giá trị nhị phân cụ thể, đọc kết quả do `Float.toHexString()` hoặc `Double.toHexString()` tạo ra, và kiểm tra ranh giới biểu diễn.

Bài học tập trung vào cú pháp literal, cách tính giá trị, mối liên hệ với IEEE 754 và cách kiểm tra giá trị thực sự được lưu. Đây là kiến thức vẫn áp dụng trong Java hiện đại; các ví dụ giữ cú pháp tương thích Java 5 và không dùng cú pháp số được bổ sung ở phiên bản sau.

Sau bài học, bạn có thể:

- Đọc cú pháp literal dạng `0x...p...`.
- Phân biệt cơ số 16 của significand với cơ số 2 của exponent.
- Tính giá trị từ các chữ số hex và số mũ.
- Phân biệt literal mặc định là double với literal có hậu tố float.
- Hiểu vì sao một literal hex có giá trị nhị phân chính xác nhưng vẫn có thể là xấp xỉ của một phân số thập phân.
- Dùng `toHexString()` để kiểm tra giá trị float/double.
- Phân biệt ký pháp giá trị với mẫu bit IEEE 754.
- Nhận biết precision, subnormal, signed zero, infinity và NaN.
- Chọn BigDecimal khi nghiệp vụ yêu cầu số thập phân chính xác.

## 2. Cấu trúc literal số thực hệ mười sáu

Một literal số thực hệ mười sáu có dạng tổng quát:

~~~text
0x significand p exponent [f | F | d | D]
~~~

Trong đó:

- `0x` hoặc `0X` báo hiệu phần significand được viết theo hệ 16.
- Significand gồm các chữ số hex, có thể có dấu chấm phân cách phần nguyên và phần lẻ.
- `p` hoặc `P` bắt đầu exponent.
- Exponent là số nguyên viết ở hệ mười, biểu diễn lũy thừa của 2.
- Hậu tố `f` hoặc `F` chọn kiểu float; `d` hoặc `D` chọn kiểu double.
- Nếu không có hậu tố, literal có kiểu double.

Ví dụ:

~~~java
double a = 0x1.8p1;
double b = 0x1.0p-1;
float c = 0x1.8p1f;
double d = 0xAp-1;
~~~

Các giá trị lần lượt là 3.0, 0.5, 3.0f và 5.0. Chữ `p` là bắt buộc trong literal số thực hệ mười sáu; `0x1.8` đứng riêng không phải literal số thực hợp lệ.

Không nhầm `p` với `e` trong literal thập phân. Với literal hex, exponent luôn là lũy thừa cơ số 2, không phải cơ số 16.

## 3. Cách tính giá trị của literal hex

Significand hệ 16 được chuyển thành giá trị số rồi nhân với 2 mũ exponent.

Ví dụ `0x1.8p1`:

- Phần significand `0x1.8` = 1 + 8/16 = 1.5.
- Exponent `p1` nghĩa là nhân với 2^1 = 2.
- Giá trị cuối cùng là 1.5 × 2 = 3.0.

Ví dụ `0x1.Ap2`:

- Significand `0x1.A` = 1 + 10/16 = 1.625.
- Exponent `p2` nghĩa là nhân với 4.
- Giá trị cuối cùng là 6.5.

~~~java
double x = 0x1.8p1;
double y = 0x1.Ap2;
double z = 0xAp-1;

System.out.println(x); // 3.0
System.out.println(y); // 6.5
System.out.println(z); // 5.0
~~~

Mỗi chữ số hex sau dấu chấm đóng góp bốn bit nhị phân. Ví dụ chữ số hex 8 tương ứng nhị phân 1000, vì vậy phần lẻ .8 trong hệ 16 chính là .1000 trong hệ 2, bằng 1/2.

## 4. Exponent p là lũy thừa cơ số 2

Trong literal hệ 16, exponent theo sau `p` được viết bằng chữ số thập phân nhưng biểu diễn lũy thừa của 2.

| Literal | Ý nghĩa | Giá trị |
| --- | --- | --- |
| `0x1p0` | 1 × 2^0 | 1.0 |
| `0x1p1` | 1 × 2^1 | 2.0 |
| `0x1p4` | 1 × 2^4 | 16.0 |
| `0x1p-1` | 1 × 2^-1 | 0.5 |
| `0x1p-4` | 1 × 2^-4 | 0.0625 |
| `0x1.8p1` | 1.5 × 2^1 | 3.0 |

Chữ số sau p không phải exponent hệ 16. Ví dụ `0x1p10` bằng 1024, vì 2^10 = 1024; không phải 16^10.

Dùng exponent âm để biểu diễn phần lẻ rất tự nhiên. Ví dụ `0x1p-10` bằng 1/1024. Các lũy thừa của 2 có biểu diễn nhị phân hữu hạn, vì vậy đây là dạng chính xác nếu giá trị nằm trong phạm vi kiểu đích.

## 5. Vì sao phải có p trong literal hex?

Java yêu cầu exponent bắt đầu bằng `p` hoặc `P` để phân biệt literal số thực hệ 16 với literal số nguyên hệ 16.

~~~java
int integerValue = 0x18;
double floatingValue = 0x1.8p1;

// Literal hex floating-point cần p exponent:
double half = 0x1p-1;
~~~

`0x18` là số nguyên hệ 16, bằng 24. `0x1.8p1` là số thực hệ 16, bằng 3.0. Hậu tố `f` hoặc `d` không thay thế được exponent p.

Cũng không dùng `e` thay cho `p`. Trong hệ 16, chữ e là một chữ số hex hợp lệ có giá trị 14; nó không mở đầu exponent. Viết exponent bằng p giúp cú pháp rõ ràng và tránh nhầm lẫn với literal thập phân.

## 6. Hậu tố float và double

Literal số thực hệ 16 không có hậu tố có kiểu `double`. Hậu tố `f` hoặc `F` làm literal có kiểu `float`; hậu tố `d` hoặc `D` biểu thị `double`.

~~~java
double doubleValue = 0x1.8p1;
float floatValue = 0x1.8p1f;

// Không thể gán literal double cho float nếu không ép kiểu:
// float invalid = 0x1.8p1;

float explicitCast = (float) 0x1.8p1;
~~~

Dùng hậu tố float khi muốn compiler chuyển literal trực tiếp sang binary32. Nếu viết literal double rồi ép kiểu float, giá trị sẽ được chuyển từ double sang float; với một số giá trị, kết quả cuối cùng có thể giống nhau, nhưng literal có hậu tố f diễn tả rõ kiểu đích ngay từ đầu.

Trong ví dụ đơn giản 3.0, cả float và double đều biểu diễn chính xác. Với significand có nhiều bit hơn precision của float, việc chọn kiểu đích ảnh hưởng kết quả làm tròn.

## 7. Các giá trị nhị phân hữu hạn có thể viết chính xác bằng hex

Một số thập phân có biểu diễn nhị phân hữu hạn khi rút gọn phân số, mẫu số chỉ còn lũy thừa của 2. Ví dụ 1/2, 1/4, 3/8 và 5/16 có biểu diễn nhị phân hữu hạn.

| Giá trị | Literal hex | Lý do |
| --- | --- | --- |
| 0.5 | `0x1p-1` | 2^-1 |
| 0.25 | `0x1p-2` | 2^-2 |
| 0.375 | `0x1.8p-2` | 1.5 × 2^-2 |
| 0.3125 | `0x1.4p-2` | 1.25 × 2^-2 |
| 3.125 | `0x1.9p1` | 1.5625 × 2 |

~~~java
double half = 0x1p-1;
double quarter = 0x1p-2;
double threeEighths = 0x1.8p-2;

System.out.println(half);           // 0.5
System.out.println(quarter);        // 0.25
System.out.println(threeEighths);   // 0.375
~~~

Literal hex thể hiện trực tiếp một giá trị nhị phân hữu hạn. Tuy nhiên, điều đó không có nghĩa mọi phân số thập phân đều có thể biểu diễn chính xác. Ví dụ 1/10 có mẫu số chứa thừa số 5 nên khai triển nhị phân lặp vô hạn.
## 8. Phân số thập phân 0.1 không có biểu diễn nhị phân hữu hạn

0.1 thập phân bằng 1/10. Mẫu số 10 có thừa số 5, vì vậy khai triển nhị phân của nó lặp vô hạn. Khi gán literal `0.1` cho double, Java lưu giá trị binary64 gần nhất có thể biểu diễn, chứ không lưu chính xác phân số 1/10.

~~~java
double decimalLiteral = 0.1;
double hexadecimalLiteral = 0x1.999999999999ap-4;

System.out.println(decimalLiteral == hexadecimalLiteral); // true
System.out.println(Double.toHexString(decimalLiteral));
// 0x1.999999999999ap-4
~~~

Literal hex ở ví dụ biểu diễn chính xác giá trị double đã được chọn để xấp xỉ 0.1. Nó không biến giá trị đó thành đúng phân số thập phân 1/10.

Nếu cần lưu chính xác số thập phân 0.1, dùng `new BigDecimal("0.1")`. Không dùng hex float hay double thay thế BigDecimal trong tính toán tiền tệ hoặc dữ liệu mà hợp đồng yêu cầu decimal exact.

## 9. Literal hex cũng có thể cần làm tròn khi chuyển sang float hoặc double

Giá trị toán học mà significand và exponent mô tả có thể chứa nhiều bit có nghĩa hơn kiểu đích lưu được. Khi đó Java chuyển giá trị literal về giá trị float/double gần nhất theo quy tắc IEEE 754 round-to-nearest, ties-to-even.

- float binary32 có 24 bit precision (gồm bit 1 đứng đầu của số chuẩn hóa).
- double binary64 có 53 bit precision.
- Các bit vượt quá precision của kiểu đích có thể làm tròn hoặc bị loại bỏ theo quy tắc chuẩn.

Ví dụ sau tạo đúng điểm giữa hai giá trị float kề nhau quanh 1.0:

~~~java
float midpoint = 0x1.000001p0f;
float one = 1.0f;

System.out.println(Float.toHexString(midpoint)); // 0x1.0p0
System.out.println(midpoint == one);             // true
~~~

Giá trị toán học của literal nằm giữa 1.0f và float kế tiếp. Quy tắc ties-to-even chọn 1.0f trong trường hợp này. Vì vậy, cú pháp hex làm rõ giá trị nguồn nhưng không loại bỏ quy tắc chuyển đổi sang precision của kiểu đích.

## 10. Độ chính xác của float và double

| Kiểu | Chuẩn | Tổng bit | Bit precision cho significand | Exponent |
| --- | --- | ---: | ---: | ---: |
| `float` | IEEE 754 binary32 | 32 | 24 | 8 bit |
| `double` | IEEE 754 binary64 | 64 | 53 | 11 bit |

Với số chuẩn hóa, bit 1 đứng đầu significand được ngầm định nên không nằm trong trường fraction lưu trữ. Vì vậy float có 23 bit fraction nhưng precision là 24 bit; double có 52 bit fraction nhưng precision là 53 bit.

Mỗi chữ số hex tương ứng bốn bit. Đây là lý do ký pháp hex rất tiện để đọc significand nhị phân: một nhóm bốn bit được thể hiện bằng một chữ số 0–9 hoặc A–F.

Đừng hiểu "hex literal chính xác" thành "mọi giá trị viết trong literal đều được giữ nguyên bất kể kiểu đích". Kiểu float có ít bit precision hơn double; nếu literal chứa nhiều bit hơn, kết quả float có thể khác kết quả double.

## 11. Dạng chuẩn hóa và số mũ

Một số nhị phân chuẩn hóa hữu hạn thường có dạng:

~~~text
1.xxxxx(binary) × 2^exponent
~~~

Trong ký pháp hex, phần significand có dạng `0x1.xxxxxpE`. Ví dụ `0x1.8p1` tương ứng `1.1(binary) × 2^1`, tức 3.0.

Đối với số chuẩn hóa, significand được điều chỉnh để bit đầu tiên khác 0. Exponent được thay đổi tương ứng để giá trị không đổi. Cách chuẩn hóa giúp tận dụng precision có sẵn trong định dạng float/double.

Số rất nhỏ có thể rơi vào vùng subnormal, nơi không còn bit 1 đứng đầu ngầm định. Khi đó độ chính xác tương đối giảm dần khi tiến gần zero, nhưng định dạng vẫn biểu diễn được các bước nhỏ hơn zero.

## 12. Subnormal và giới hạn dưới

IEEE 754 hỗ trợ các số subnormal để lấp khoảng cách giữa zero và số chuẩn hóa dương nhỏ nhất. Với subnormal, exponent field bằng zero và significand không có bit 1 đứng đầu ngầm định.

Các giá trị biên quan trọng:

| Kiểu | Số chuẩn hóa dương nhỏ nhất | Subnormal dương nhỏ nhất |
| --- | --- | --- |
| float | `0x1.0p-126f` | `0x1.0p-149f` |
| double | `0x1.0p-1022` | `0x1.0p-1074` |

~~~java
float minFloatSubnormal = 0x1.0p-149f;
float minFloatNormal = 0x1.0p-126f;

double minDoubleSubnormal = 0x1.0p-1074;
double minDoubleNormal = 0x1.0p-1022;

System.out.println(minFloatSubnormal == Float.MIN_VALUE); // true
System.out.println(minDoubleSubnormal == Double.MIN_VALUE); // true
~~~

`Float.MIN_VALUE` và `Double.MIN_VALUE` là giá trị dương khác zero nhỏ nhất, tức subnormal nhỏ nhất; chúng không phải số chuẩn hóa dương nhỏ nhất. Cần phân biệt điều này khi phân tích underflow và độ chính xác gần zero.

## 13. Giới hạn trên và giá trị hữu hạn lớn nhất

Giá trị hữu hạn lớn nhất của mỗi kiểu cũng có thể viết bằng literal hex:

~~~java
float largestFloat = 0x1.fffffep127f;
double largestDouble = 0x1.fffffffffffffp1023;

System.out.println(largestFloat == Float.MAX_VALUE);   // true
System.out.println(largestDouble == Double.MAX_VALUE); // true
~~~

Các chữ số f ở cuối significand cho biết các bit fraction đều bằng 1. Exponent lớn nhất dành cho số hữu hạn là exponent ngay dưới mã exponent dành cho infinity/NaN.

Không nên dùng literal ngoài miền biểu diễn để mô phỏng giá trị biên trong code nghiệp vụ. Dùng các hằng số `Float.MAX_VALUE`, `Double.MAX_VALUE`, `Float.MIN_VALUE` và `Double.MIN_VALUE` giúp ý định rõ ràng và tránh lỗi literal không thể biểu diễn.

## 14. Zero, signed zero, infinity và NaN

IEEE 754 có các giá trị đặc biệt:

- Positive zero và negative zero có cùng kết quả khi so sánh bằng toán tử ==, nhưng khác bit dấu.
- Positive infinity và negative infinity biểu diễn kết quả vượt miền hữu hạn hoặc phép toán đặc biệt.
- NaN biểu diễn kết quả không phải số, chẳng hạn 0.0/0.0.

Không viết NaN hay Infinity như literal hex. Dùng các hằng số như `Double.NaN`, `Double.POSITIVE_INFINITY`, `Double.NEGATIVE_INFINITY` hoặc các hằng tương ứng của Float.

~~~java
double positiveZero = 0x0.0p0;
double negativeZero = -0x0.0p0;

System.out.println(positiveZero == negativeZero); // true
System.out.println(
        Double.doubleToRawLongBits(positiveZero)
        == Double.doubleToRawLongBits(negativeZero)); // false
~~~

Nếu cần kiểm tra NaN, dùng `Double.isNaN(value)` hoặc `Float.isNaN(value)`. Không kiểm tra NaN bằng `value == Double.NaN` vì NaN không bằng chính nó theo quy tắc IEEE 754.

## 15. Đọc giá trị bằng Float.toHexString và Double.toHexString

`Float.toHexString(value)` và `Double.toHexString(value)` tạo chuỗi biểu diễn giá trị float/double theo ký pháp hex floating-point. Đây là cách thuận tiện để quan sát chính xác giá trị nhị phân đã được lưu.

~~~java
double d = 0.1;
float f = 0.1f;

System.out.println(Double.toHexString(d));
// 0x1.999999999999ap-4

System.out.println(Float.toHexString(f));
// 0x1.99999ap-4
~~~

Float và double cho kết quả khác nhau vì precision của binary32 thấp hơn binary64. Hai chuỗi hex mô tả giá trị đã được làm tròn vào từng kiểu.

Các method này rất hữu ích khi viết test cho hằng số số thực, điều tra sai khác giữa hai nền tảng hoặc ghi lại giá trị chính xác trong báo cáo kỹ thuật. Chúng không phải công cụ định dạng số thập phân cho người dùng cuối.
## 16. Parse chuỗi hex floating-point

`Double.parseDouble()` và `Float.parseFloat()` chấp nhận chuỗi số thực hệ mười sáu theo cú pháp Java. Điều này hữu ích khi đọc giá trị được ghi bằng `toHexString()` hoặc nhận cấu hình kỹ thuật có chủ đích biểu diễn nhị phân.

~~~java
String encoded = "0x1.8p1";

double parsedDouble = Double.parseDouble(encoded);
float parsedFloat = Float.parseFloat(encoded);

System.out.println(parsedDouble); // 3.0
System.out.println(parsedFloat);  // 3.0
~~~

Khi parse thành float, giá trị được chuyển về precision binary32; parse thành double dùng binary64. Nếu chuỗi có nhiều bit có nghĩa hơn kiểu đích, kết quả được làm tròn theo quy tắc chuyển đổi tương ứng.

Không dùng parser số thực để thay thế validation nghiệp vụ. Nếu đầu vào cần là số thập phân theo locale, cần xử lý dấu thập phân và quy tắc locale riêng; cú pháp hex floating-point là cú pháp kỹ thuật, không phải cách nhập số thân thiện cho người dùng.

## 17. Round-trip: ghi hex rồi đọc lại cùng giá trị

Với giá trị float/double hữu hạn, có thể dùng `toHexString()` để tạo biểu diễn hex rồi dùng `parseDouble()` hoặc `parseFloat()` để đọc lại. Kết quả đọc lại giữ cùng giá trị dấu phẩy động.

~~~java
double original = 0.1;
String encoded = Double.toHexString(original);
double restored = Double.parseDouble(encoded);

System.out.println(encoded);
System.out.println(
        Double.doubleToLongBits(original)
        == Double.doubleToLongBits(restored)); // true
~~~

Round-trip này hữu ích cho kiểm thử và chẩn đoán vì chuỗi hex mô tả chính xác giá trị binary đã lưu. Với dữ liệu cần lưu trữ lâu dài hoặc trao đổi qua giao thức, vẫn cần xác định encoding, phiên bản định dạng và cách xử lý NaN/infinity.

Không nhầm round-trip float/double với khôi phục một phân số thập phân lý tưởng. Nếu giá trị ban đầu là double gần nhất với 0.1, round-trip trả lại chính double đó, không biến nó thành phân số chính xác 1/10.

## 18. Ký pháp hex của giá trị khác với mẫu bit IEEE 754

Có hai cách biểu diễn thường cùng xuất hiện khi debug:

1. Ký pháp số thực hex, ví dụ `0x1.999999999999ap-4`, mô tả giá trị số.
2. Mẫu bit hex, ví dụ `3fb999999999999a`, mô tả 64 bit lưu trữ của một double.

Chúng liên quan nhưng không cùng cú pháp hoặc ý nghĩa. Ký pháp số thực có significand và exponent; mẫu bit là chuỗi bit sign, exponent field và fraction field.

~~~java
double value = 0.1;

String hexadecimalValue = Double.toHexString(value);
long bits = Double.doubleToLongBits(value);
String bitPattern = Long.toHexString(bits);

System.out.println(hexadecimalValue);
// 0x1.999999999999ap-4

System.out.println(bitPattern);
// 3fb999999999999a
~~~

Dùng toHexString khi muốn đọc giá trị số theo hệ 16. Dùng doubleToLongBits hoặc doubleToRawLongBits khi cần phân tích bit IEEE 754. Không diễn giải chuỗi bit pattern như một literal số thực hex.

## 19. Các API chuyển đổi giữa giá trị và bit pattern

Java cung cấp các method tương ứng cho float và double:

| Kiểu | Giá trị sang bit pattern | Bit pattern sang giá trị |
| --- | --- | --- |
| float | `Float.floatToIntBits(value)` | `Float.intBitsToFloat(bits)` |
| float giữ NaN payload | `Float.floatToRawIntBits(value)` | `Float.intBitsToFloat(bits)` |
| double | `Double.doubleToLongBits(value)` | `Double.longBitsToDouble(bits)` |
| double giữ NaN payload | `Double.doubleToRawLongBits(value)` | `Double.longBitsToDouble(bits)` |

`floatToIntBits()` và `doubleToLongBits()` chuẩn hóa các NaN về một mẫu NaN canonical. Các method có chữ Raw giữ nguyên mẫu bit NaN đang có, bao gồm payload nếu runtime cung cấp.

~~~java
double value = 0.1;

long bits = Double.doubleToLongBits(value);
double restored = Double.longBitsToDouble(bits);

System.out.println(
        Double.doubleToLongBits(value)
        == Double.doubleToLongBits(restored)); // true
~~~

Với số hữu hạn và infinity, các method Bits và RawBits cho cùng mẫu bit. Khác biệt đáng chú ý là NaN, vì IEEE 754 cho phép nhiều mẫu bit NaN khác nhau.

## 20. Đọc sign, exponent và fraction ở mức khái niệm

Mẫu bit IEEE 754 được chia thành ba trường:

| Trường | Vai trò |
| --- | --- |
| Sign | Dấu dương hoặc âm |
| Exponent | Số mũ đã mã hóa với bias |
| Fraction | Các bit phần trị; số chuẩn hóa có bit 1 đầu được ngầm định |

Với binary32, các trường có độ rộng lần lượt 1, 8 và 23 bit. Với binary64, chúng có độ rộng 1, 11 và 52 bit.

Giá trị số được tái tạo từ ba trường theo quy tắc IEEE 754. Với số chuẩn hóa, significand có bit 1 ngầm định. Với subnormal, exponent field bằng zero và không có bit 1 ngầm định. Các exponent field toàn bit 1 biểu diễn infinity hoặc NaN tùy fraction.

Khi cần phân tích sâu mẫu bit, nên dùng các phép mask và dịch bit trên kết quả floatToIntBits/doubleToLongBits. Hãy viết rõ kiểu unsigned/bitwise cần thiết và kiểm tra sign extension khi mở rộng int sang long. Với mục tiêu đọc giá trị số, toHexString thường dễ hiểu hơn tự giải mã trường bit.

## 21. Signed zero và mẫu bit

Positive zero và negative zero so sánh bằng nhau bằng toán tử == nhưng có bit sign khác nhau. Điều này có thể ảnh hưởng phép chia và một số hàm toán học.

~~~java
double positiveZero = 0.0;
double negativeZero = -0.0;

long positiveBits = Double.doubleToRawLongBits(positiveZero);
long negativeBits = Double.doubleToRawLongBits(negativeZero);

System.out.println(positiveZero == negativeZero); // true
System.out.println(Long.toHexString(positiveBits)); // 0
System.out.println(Long.toHexString(negativeBits)); // 8000000000000000
~~~

Ví dụ cho thấy so sánh số học không đủ để xác định mẫu bit. Nếu dấu của zero có ý nghĩa với thuật toán, cần kiểm tra raw bits hoặc dùng phép toán/hàm phù hợp.

Không tự ý chuẩn hóa mọi -0.0 thành +0.0 nếu đang triển khai thuật toán số học cần tuân theo IEEE 754. Ngược lại, trong nghiệp vụ hiển thị, có thể cần một chính sách định dạng thống nhất để tránh người dùng thấy "-0.00" khi domain muốn hiển thị "0.00".

## 22. NaN và raw bit pattern

NaN có thể có nhiều mẫu bit khác nhau. `doubleToLongBits()` ánh xạ NaN về một mẫu canonical; `doubleToRawLongBits()` giữ lại mẫu bit gốc nếu runtime còn bảo toàn nó.

~~~java
double notANumber = Double.NaN;

long canonical = Double.doubleToLongBits(notANumber);
long raw = Double.doubleToRawLongBits(notANumber);

System.out.println(Long.toHexString(canonical));
System.out.println(Long.toHexString(raw));
~~~

Không dựa vào payload NaN để lưu dữ liệu ứng dụng nếu không có hợp đồng rõ ràng giữa runtime, compiler và hệ thống trao đổi. Nhiều phép toán có thể tạo ra hoặc biến đổi NaN theo cách không giữ payload như mong đợi.

Đối với logic nghiệp vụ, thường chỉ cần kiểm tra `Double.isNaN()` hoặc `Float.isNaN()`. Raw bit inspection dành cho chẩn đoán, kiểm thử tầng thấp hoặc xử lý định dạng nhị phân có đặc tả rõ ràng.
## 23. Đọc mẫu bit từ literal số nguyên hệ 16

Một mẫu bit thường được viết trong mã nguồn dưới dạng literal số nguyên hệ 16, sau đó chuyển sang float/double bằng method tương ứng. Đây là thao tác khác với việc viết literal số thực hệ 16.

~~~java
long doubleBits = 0x3fb999999999999aL;
double value = Double.longBitsToDouble(doubleBits);

int floatBits = 0x3dcccccd;
float floatValue = Float.intBitsToFloat(floatBits);

System.out.println(Double.toHexString(value));
// 0x1.999999999999ap-4

System.out.println(Float.toHexString(floatValue));
// 0x1.99999ap-4
~~~

`0x3fb999999999999aL` là literal số nguyên long chứa bit pattern. `0x1.999999999999ap-4` là literal số thực hex mô tả giá trị double. Chúng có quan hệ qua cách giải mã IEEE 754 nhưng không thể thay thế nhau.

Khi dùng bit pattern trong code, cần đúng độ rộng kiểu: int cho binary32, long cho binary64. Hậu tố L giúp literal số nguyên có kiểu long và giữ đủ 64 bit.

## 24. Math.PI và hằng số kỹ thuật có thể kiểm tra bằng hex

Một hằng số toán học như pi không có biểu diễn nhị phân hữu hạn chính xác. Math.PI là giá trị double gần nhất theo binary64. Có thể quan sát biểu diễn hex của nó:

~~~java
double piLiteral = 0x1.921fb54442d18p1;

System.out.println(piLiteral == Math.PI); // true
System.out.println(Double.toHexString(Math.PI));
// 0x1.921fb54442d18p1
~~~

Literal hex ở đây không làm pi trở thành giá trị chính xác vô hạn. Nó ghi chính xác giá trị double được chọn để xấp xỉ pi. Cách viết này có ích khi cần đối chiếu một hằng số kỹ thuật hoặc tái tạo đúng một giá trị binary64 đã biết.

Với hằng số nghiệp vụ hoặc công thức khoa học, ghi chú nguồn gốc và sai số chấp nhận được vẫn quan trọng. Một literal hex dễ kiểm tra bit hơn nhưng có thể khó đọc hơn nhiều đối với người bảo trì không quen ký pháp này.

## 25. Khi nào nên dùng literal hex?

Literal hex hữu ích khi:

- Cần thể hiện một giá trị float/double nhị phân cụ thể trong test.
- Muốn ghi lại giá trị do `Float.toHexString()` hoặc `Double.toHexString()` tạo ra.
- Kiểm tra ranh giới precision, rounding hoặc subnormal.
- Xây dựng test hồi quy cho thuật toán số học dấu phẩy động.
- Đọc ví dụ IEEE 754 hoặc so sánh mẫu số giữa các runtime.

Không cần dùng literal hex khi:

- Giá trị là một hằng số đơn giản, dễ hiểu ở dạng thập phân.
- Người đọc cần hiểu ý nghĩa nghiệp vụ hơn là bit pattern.
- Dữ liệu là tiền tệ hoặc decimal cần chính xác theo cơ số 10.
- Mục tiêu là hiển thị số theo locale.

Dùng ký pháp rõ nhất cho mục tiêu. Với hầu hết công thức ứng dụng, literal thập phân dễ đọc; với test biểu diễn binary cụ thể, literal hex có thể chính xác và minh bạch hơn.

## 26. Hex float không thay thế BigDecimal

Hex floating-point literal vẫn tạo ra float hoặc double, tức số dấu phẩy động nhị phân. Nó không phải cách lưu decimal exact.

~~~java
double binaryValue = 0.1;
double sameBinaryValue = 0x1.999999999999ap-4;

BigDecimal decimalValue = new BigDecimal("0.1");

System.out.println(binaryValue == sameBinaryValue); // true
System.out.println(decimalValue);                   // 0.1
~~~

Hai biến double có cùng giá trị binary64 gần nhất với 1/10. BigDecimal từ chuỗi biểu diễn chính xác số thập phân 0.1.

Khi làm việc với tiền, thuế, số lượng thập phân có quy tắc scale, hãy dùng BigDecimal và chính sách làm tròn rõ ràng. Literal hex chỉ giúp biểu diễn chính xác một giá trị nhị phân; nó không loại bỏ sai số vốn có khi biểu diễn 1/10 bằng binary floating point.

## 27. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| Nghĩ exponent p là lũy thừa cơ số 16 | Đọc sai giá trị literal | p luôn chỉ lũy thừa cơ số 2 |
| Bỏ p khỏi literal hex | Literal không đúng cú pháp số thực | Hex float cần p/P exponent |
| Quên hậu tố f khi gán literal cho float | Literal mặc định có kiểu double | Dùng f/F hoặc cast có chủ đích |
| Nghĩ hex literal luôn giữ mọi bit của significand | Kiểu đích có precision hữu hạn | Giá trị có thể được làm tròn khi chuyển sang float/double |
| Nghĩ 0x1.999...p-4 là đúng phân số 0.1 | Đây là giá trị binary64 gần nhất của 0.1 | Dùng BigDecimal từ String nếu cần decimal exact |
| Nhầm toHexString với bit pattern | Một cái mô tả giá trị, một cái mô tả các bit | Dùng đúng API theo mục đích |
| Nghĩ Float.MIN_VALUE là normal nhỏ nhất | MIN_VALUE là subnormal dương nhỏ nhất | Phân biệt normal và subnormal |
| So sánh NaN bằng == | NaN không bằng chính nó | Dùng isNaN |
| Bỏ qua signed zero | +0.0 và -0.0 có bit dấu khác nhau | Dùng raw bits nếu dấu zero quan trọng |
| Dùng doubleToLongBits để giữ NaN payload | Method chuẩn hóa NaN | Dùng doubleToRawLongBits khi thật sự cần raw pattern |
| Dùng literal số thực để khôi phục raw bits | Hai cú pháp có ý nghĩa khác nhau | Dùng longBitsToDouble/intBitsToFloat |
| Dùng hex float làm định dạng người dùng | Khó đọc và không theo locale | Dùng formatter thập phân phù hợp |

## 28. Bài tập thực hành

Một thư viện tính toán cần kiểm thử các hằng số binary64 và binary32, đồng thời cần phân biệt giá trị lưu với cách viết trong mã nguồn.

**Câu hỏi:**

1. Tính giá trị của `0x1.8p1`.
2. Literal `0x1p-4` biểu diễn giá trị nào?
3. Vì sao `0x1.8` không phải literal số thực hex hoàn chỉnh?
4. Kiểu của `0x1.8p1` là float hay double?
5. Viết literal float tương ứng với giá trị 3.0.
6. Vì sao `0.1` không có biểu diễn nhị phân hữu hạn?
7. Giá trị `0x1.999999999999ap-4` có phải đúng phân số 1/10 không?
8. Float có bao nhiêu bit precision và double có bao nhiêu?
9. Vì sao `0x1.000001p0f` được làm tròn thành 1.0f?
10. `Float.MIN_VALUE` và `Double.MIN_VALUE` có ý nghĩa gì?
11. `Double.toHexString(0.1)` và `Double.doubleToLongBits(0.1)` biểu diễn hai điều gì khác nhau?
12. Khi nào dùng doubleToRawLongBits thay cho doubleToLongBits?
13. Vì sao +0.0 và -0.0 bằng nhau theo == nhưng khác raw bit?
14. Vì sao không dùng hex float thay BigDecimal cho tiền tệ?

### Đáp án định hướng

1. Significand 1.5 nhân 2, bằng 3.0.
2. 2^-4, bằng 0.0625.
3. Thiếu exponent bắt đầu bằng p/P.
4. Double vì không có hậu tố float.
5. Dùng `0x1.8p1f`.
6. 1/10 có thừa số 5 trong mẫu số, nên khai triển nhị phân lặp.
7. Không. Nó là giá trị double gần nhất với 1/10.
8. Float 24 bit precision; double 53 bit precision.
9. Literal nằm đúng giữa hai float kề nhau và ties-to-even chọn 1.0f.
10. Giá trị dương khác zero nhỏ nhất, thuộc vùng subnormal.
11. toHexString mô tả giá trị số bằng ký pháp hex; doubleToLongBits trả mẫu bit binary64.
12. Khi cần giữ raw NaN payload nếu runtime còn bảo toàn mẫu đó.
13. Toán tử == so sánh giá trị số; raw bit còn có trường sign.
14. Hex float vẫn là float/double nhị phân; BigDecimal từ String biểu diễn decimal chính xác.

## 29. Checklist dùng literal số thực hệ mười sáu

Trước khi đưa literal hex vào code, kiểm tra:

1. **Syntax:** literal có tiền tố 0x và exponent p/P không?
2. **Exponent:** đã hiểu p là lũy thừa cơ số 2 chưa?
3. **Type:** literal cần float hay double?
4. **Suffix:** có hậu tố f/F khi cần float không?
5. **Significand:** số bit có nghĩa có vượt precision của kiểu đích không?
6. **Rounding:** kết quả có được làm tròn khi chuyển kiểu không?
7. **Range:** giá trị có nằm trong miền hữu hạn và có thể rơi vào subnormal không?
8. **Representation:** đang cần ký pháp giá trị hay raw bit pattern?
9. **Round-trip:** có kiểm tra bằng toHexString và parse method không?
10. **Special values:** đã xử lý NaN, infinity và signed zero chưa?
11. **Decimal semantics:** nghiệp vụ có yêu cầu decimal exact hay không?
12. **Readability:** literal hex có giúp người đọc hiểu hơn literal thập phân không?
13. **Tests:** có test giá trị biên, tie rounding và kiểu float/double không?
14. **Compatibility:** ví dụ có dùng cú pháp Java 5, tránh numeric underscore hoặc binary integer literal bổ sung ở Java 7 không?

Literal số thực hệ mười sáu dùng significand cơ số 16 và exponent cơ số 2 để thể hiện giá trị dấu phẩy động. Nó giúp đọc và tái tạo chính xác các giá trị nhị phân đã biết, nhưng kết quả vẫn chịu precision và quy tắc làm tròn của float/double. Dùng toHexString để kiểm tra giá trị, các method Bits để xem mẫu bit, và BigDecimal khi yêu cầu nghiệp vụ cần số thập phân chính xác. Đây là kỹ thuật vẫn hữu ích khi kiểm thử, debug và làm việc với IEEE 754 trong Java hiện đại.
