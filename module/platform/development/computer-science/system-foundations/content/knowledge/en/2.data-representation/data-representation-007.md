# Giá trị đặc biệt: số dưới chuẩn, vô cực, NaN và số không có dấu

Số dấu phẩy động không chỉ biểu diễn các giá trị hữu hạn như 1,25 hoặc -42. IEEE 754 còn định nghĩa những giá trị đặc biệt để mô tả vùng rất gần 0, kết quả vượt miền hữu hạn, phép toán không có kết quả số hợp lệ và dấu của số 0. Các giá trị này gồm **số dưới chuẩn (subnormal)**, **vô cực (infinity)**, **NaN (Not a Number)** và **signed zero (+0, -0)**.

Những giá trị đặc biệt không phải dữ liệu hỏng. Chúng là một phần của mô hình số học floating-point. Một số dưới chuẩn giúp biểu diễn các giá trị nhỏ hơn số chuẩn hóa nhỏ nhất; infinity biểu diễn kết quả vượt miền hữu hạn hoặc một số phép chia cho zero; NaN đánh dấu kết quả không xác định theo số học thực; signed zero giữ lại thông tin dấu có thể ảnh hưởng một số phép toán.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này đi sâu vào ý nghĩa bit pattern, hành vi số học và cách xử lý các giá trị đặc biệt trong chương trình. Ta sẽ phân biệt underflow với zero, hiểu NaN trong so sánh và truyền lan, xử lý infinity an toàn, quan sát signed zero và thiết kế API/serialization không làm mất thông tin.

## 1. Các mẫu bit đặc biệt trong IEEE 754

Một số IEEE 754 binary32 có 32 bit: 1 bit dấu, 8 bit exponent và 23 bit fraction. Binary64 có 64 bit: 1 bit dấu, 11 bit exponent và 52 bit fraction. Exponent field không chỉ mã hóa số mũ của số chuẩn hóa; các giá trị biên của nó còn dành cho zero, subnormal, infinity và NaN.

Với binary32:

| Exponent field | Fraction field | Ý nghĩa |
|---|---|---|
| Toàn bit 0 | Toàn bit 0 | +0 hoặc -0 tùy sign bit |
| Toàn bit 0 | Khác 0 | Số subnormal |
| Từ 1 đến 254 | Bất kỳ | Số normal |
| Toàn bit 1 | Toàn bit 0 | +infinity hoặc -infinity |
| Toàn bit 1 | Khác 0 | NaN |

Với binary64, cách phân loại giống hệt nhưng exponent field toàn bit 1 là 2047; các exponent từ 1 đến 2046 dành cho số normal.

~~~text
Binary32
+---+----------+-----------------------+
| s | exponent | fraction              |
+---+----------+-----------------------+
 1 bit   8 bit        23 bit

Special encodings:
E = 0, F = 0       -> signed zero
E = 0, F != 0      -> subnormal
0 < E < 255        -> normal
E = 255, F = 0     -> signed infinity
E = 255, F != 0    -> NaN
~~~

Bit pattern được giải mã theo quy tắc của định dạng. Byte order trong RAM là vấn đề endian riêng: cùng một giá trị IEEE 754 có thể nằm trong bộ nhớ theo thứ tự byte khác nhau trên các nền tảng khác nhau.

## 2. Số dưới chuẩn (subnormal) giải quyết vấn đề gì?

Với số normal, significand có bit 1 ngầm định ở trước dấu phẩy nhị phân. Điều này tạo độ chính xác tương đối gần như cố định trong một khoảng exponent. Nhưng khi kết quả tiến đến 0, exponent không thể giảm vô hạn. Nếu chỉ có normal numbers, giá trị sẽ nhảy từ số normal nhỏ nhất xuống thẳng zero, tạo một khoảng trống lớn gần 0.

IEEE 754 dùng **subnormal numbers** để lấp dần khoảng trống đó. Với subnormal, exponent field bằng 0 và bit 1 ngầm định không còn tồn tại; significand bắt đầu bằng 0. Nhờ vậy có thể biểu diễn các giá trị nhỏ hơn số normal dương nhỏ nhất.

Subnormal còn được gọi là denormal trong một số tài liệu cũ. Thuật ngữ hiện đại của IEEE 754 là subnormal.

## 3. Công thức và miền giá trị subnormal

Với định dạng binary có \(p\) bit precision và exponent bias \(b\), khi exponent field bằng 0 và fraction khác 0, giá trị là:

\[
x=(-1)^s \times (0.F)_2 \times 2^{1-b}
\]

Trong đó \(F\) là fraction field được xem như một phân số nhị phân. Với binary32, có 23 bit fraction và bias 127:

\[
x=(-1)^s \times F \times 2^{-149}
\]

Với binary64, có 52 bit fraction và bias 1023:

\[
x=(-1)^s \times F \times 2^{-1074}
\]

Ở hai công thức rút gọn trên, F được hiểu là giá trị nguyên không dấu của trường fraction.

| Đại lượng dương | Binary32 | Binary64 |
|---|---:|---:|
| Số normal nhỏ nhất | \(2^{-126}\) | \(2^{-1022}\) |
| Số subnormal lớn nhất | \((1-2^{-23})2^{-126}\) | \((1-2^{-52})2^{-1022}\) |
| Số subnormal nhỏ nhất | \(2^{-149}\) | \(2^{-1074}\) |
| Khoảng cách giữa các subnormal kề nhau | \(2^{-149}\) | \(2^{-1074}\) |

Subnormal dương lớn nhất nằm ngay dưới số normal dương nhỏ nhất. Hiệu giữa hai giá trị đó đúng bằng một bước subnormal. Vì thế, vùng gần 0 có các bước cách đều nhau về trị tuyệt đối.

### Ví dụ bit pattern binary32

Với binary32:

- Số normal dương nhỏ nhất có exponent field bằng 1 và fraction bằng 0.
- Số subnormal dương lớn nhất có exponent field bằng 0 và fraction toàn bit 1.
- Số subnormal dương nhỏ nhất có exponent field bằng 0 và fraction chỉ có bit thấp nhất bằng 1.
- Zero có cả exponent và fraction bằng 0.

Điều này cho thấy subnormal tạo một dải giá trị giữa zero và số normal nhỏ nhất, thay vì buộc mọi giá trị nhỏ hơn ngưỡng normal phải trở thành zero ngay lập tức.

## 4. Gradual underflow: giảm dần độ lớn trước khi về zero

**Gradual underflow** là cơ chế cho phép kết quả nhỏ dần từ vùng normal sang vùng subnormal rồi mới về zero. Nó giúp một số thuật toán giữ được thông tin về các giá trị rất nhỏ, đặc biệt khi thực hiện phép trừ hoặc xử lý tín hiệu gần 0.

Hình dung các giá trị dương gần 0 theo thứ tự:

~~~text
0
 |
 +-- min subnormal
 |
 +-- ...
 |
 +-- max subnormal
 |
 +-- min normal
 |
 +-- normal values tăng dần
~~~

Khoảng cách giữa các subnormal là hằng số rất nhỏ. Khi chuyển từ subnormal lớn nhất sang normal nhỏ nhất, bước nhảy vẫn bằng một ULP ở vùng subnormal, nên dãy giá trị biểu diễn được liên tục theo khoảng cách.

### Underflow không đồng nghĩa với zero

Một phép toán có thể tạo:

- Một kết quả subnormal khác 0.
- Zero vì kết quả chính xác quá nhỏ và bị làm tròn về 0.
- Một kết quả subnormal chính xác.

Theo IEEE 754, underflow exception gắn với kết quả quá nhỏ và không chính xác theo quy tắc chuẩn; một kết quả subnormal chính xác không nhất thiết đặt cờ underflow. Cờ underflow có thể được xác định theo cách phát hiện tininess trước hoặc sau rounding, tùy quy tắc triển khai được chuẩn cho phép.

Do đó, chỉ nhìn thấy một số rất nhỏ hoặc subnormal không đủ để kết luận phép toán đã phát sinh underflow exception.

## 5. Vì sao subnormal có thể ảnh hưởng hiệu năng?

Subnormal làm tăng khả năng biểu diễn gần 0, nhưng việc xử lý chúng có thể phức tạp hơn so với số normal. Trên một số vi kiến trúc cũ hoặc một số đường xử lý, phép toán với subnormal có thể chậm hơn. CPU hiện đại có thể xử lý phần lớn trường hợp bằng phần cứng, nhưng chi phí vẫn phụ thuộc loại phép toán, vector unit và cấu hình.

Một số nền tảng có chế độ:

- **FTZ (Flush To Zero):** kết quả subnormal được chuyển thành signed zero trong một số phép toán.
- **DAZ (Denormals Are Zero):** đầu vào subnormal được xem như zero trong một số phép toán.

FTZ và DAZ có thể tăng tốc một số workload số học, nhưng thay đổi kết quả và tính liên tục gần 0. Chúng không phải hành vi mặc định đồng nhất của mọi chương trình hoặc CPU. Không nên bật chúng nếu thuật toán phụ thuộc vào gradual underflow mà chưa đánh giá sai số.

### Khi nào cần quan tâm?

- Mô phỏng vật lý, thuật toán số và xử lý tín hiệu có thể tạo giá trị cực nhỏ.
- Hệ thống audio có thể gặp subnormal trong các mẫu tín hiệu suy giảm dần về 0.
- Workload SIMD/vector có thể có chế độ xử lý subnormal riêng.
- Benchmark có thể thay đổi đáng kể nếu dữ liệu thường xuyên nằm trong vùng subnormal.

Nếu hiệu năng bất thường ở vùng gần 0, hãy đo với dữ liệu đại diện, kiểm tra rounding/flush mode và so sánh độ chính xác trước khi thay đổi chế độ phần cứng.

## 6. Số không có dấu (signed zero)

IEEE 754 có hai mẫu zero:

- **+0:** sign bit bằng 0, exponent và fraction bằng 0.
- **-0:** sign bit bằng 1, exponent và fraction bằng 0.

Hai zero có cùng giá trị số học trong các phép so sánh thông thường:

\[
+0 = -0
\]

Vì vậy, biểu thức so sánh +0.0 với -0.0 trả về true trong các ngôn ngữ có semantics IEEE thông dụng. Tuy nhiên, bit pattern của chúng khác nhau và dấu có thể ảnh hưởng một số phép toán.

### Dấu zero được tạo ra như thế nào?

Signed zero có thể xuất hiện từ:

- Literal âm zero, ví dụ -0.0.
- Underflow khi kết quả âm rất nhỏ được làm tròn về zero.
- Phép nhân hoặc chia có kết quả bằng zero với dấu được xác định theo dấu các toán hạng.
- Các phép toán làm tròn hướng có thể chọn signed zero tương ứng.
- Hàm toán học giữ dấu của đầu vào hoặc giới hạn một phía.

Giữ lại dấu giúp biểu diễn thông tin về hướng tiếp cận zero từ phía dương hay phía âm trong một số bài toán.

## 7. Signed zero và phép chia

Một khác biệt dễ quan sát nhất là phép lấy nghịch đảo:

\[
\frac{1}{+0}=+\infty
\]

\[
\frac{1}{-0}=-\infty
\]

Trong chế độ IEEE mặc định không trap, phép chia này tạo infinity có dấu và đặt cờ divide-by-zero. Hai zero so sánh bằng nhau, nhưng kết quả nghịch đảo của chúng khác nhau.

Điều này có ý nghĩa với các hàm toán học và thuật toán sử dụng giới hạn một phía. Ví dụ, hàm lượng giác hoặc hàm phức có thể dùng dấu zero để xác định phía mà một điểm trên nhánh cắt được tiếp cận.

### Signed zero trong phép nhân và chia

Với phép nhân hoặc chia có toán hạng hữu hạn, dấu kết quả thường được xác định theo XOR dấu của các toán hạng. Ví dụ:

| Phép toán | Kết quả |
|---|---|
| \((-0)\times 2\) | \(-0\) |
| \((-0)\times(-2)\) | \(+0\) |
| \((-0)/2\) | \(-0\) |
| \((-0)/(-2)\) | \(+0\) |
| \(0/(-2)\) | \(-0\) |

Các quy tắc này hữu ích khi cần giữ dấu của một kết quả suy giảm về 0. Khi có infinity, NaN hoặc ngoại lệ, cần áp dụng quy tắc IEEE cho đúng phép toán thay vì chỉ suy luận từ dấu đơn giản.

## 8. Khi nào dấu của zero quan trọng?

Trong nhiều ứng dụng, +0 và -0 có thể được xem như nhau. Nhưng xóa dấu một cách tùy tiện có thể làm thay đổi hành vi:

- Nghịch đảo zero tạo infinity có dấu khác nhau.
- atan2() có thể dùng dấu của zero để phân biệt góc ở hai phía trục.
- Hàm toán học phức có thể dùng signed zero để chọn nhánh của kết quả.
- Phép làm tròn và underflow có thể giữ hướng của kết quả.
- Debug hoặc serialization ở mức bit cần phân biệt hai mẫu zero.

Không nên dùng phép so sánh với 0.0 để kiểm tra dấu. Trong C/C++, có thể dùng signbit(x); trong các ngôn ngữ khác có API tương đương.

### So sánh và thứ tự

Các phép so sánh số thông thường xem +0 và -0 là bằng nhau. Nếu cần thứ tự phân biệt chúng, phải dùng API so sánh theo total order hoặc so sánh bit pattern theo một quy tắc được định nghĩa rõ. Không nên tự giả định thứ tự bit là thứ tự số học.

## 9. Vô cực dương và vô cực âm

IEEE 754 biểu diễn hai giá trị infinity:

- \(+\infty\): sign bit 0, exponent toàn bit 1, fraction bằng 0.
- \(-\infty\): sign bit 1, exponent toàn bit 1, fraction bằng 0.

Infinity không phải một số hữu hạn cực lớn. Nó là giá trị đặc biệt nằm ngoài miền finite values và tuân theo các quy tắc số học riêng.

Infinity thường xuất hiện khi:

- Một phép toán hữu hạn overflow theo rounding mode.
- Một số hữu hạn khác 0 chia cho signed zero trong chế độ mặc định.
- Chương trình nhận infinity từ input, thư viện hoặc dữ liệu tính toán trước đó.

Không phải mọi kết quả rất lớn đều là infinity. Nếu kết quả vẫn nằm trong miền hữu hạn, nó được biểu diễn bằng một số normal hoặc có thể đã bị làm tròn.

## 10. Các phép toán thường gặp với infinity

Bảng dưới đây mô tả một số quy tắc số học IEEE 754 thường gặp trong chế độ mặc định:

| Phép toán | Kết quả |
|---|---|
| \(+\infty +\) số hữu hạn | \(+\infty\) |
| \(-\infty +\) số hữu hạn | \(-\infty\) |
| \(+\infty + -\infty\) | NaN, invalid operation |
| \(+\infty \times\) số hữu hạn dương khác 0 | \(+\infty\) |
| \(+\infty \times\) số hữu hạn âm | \(-\infty\) |
| \(\infty \times 0\) | NaN, invalid operation |
| \(\infty / \infty\) | NaN, invalid operation |
| Số hữu hạn khác 0 chia cho infinity | Signed zero |
| Infinity chia cho số hữu hạn khác 0 | Infinity có dấu phù hợp |
| \(+\infty - +\infty\) | NaN, invalid operation |

Các biểu thức có dấu âm cần xét dấu của từng toán hạng. Ví dụ, \(-\infty \times -2 = +\infty\), còn \(-\infty \times 0\) vẫn là invalid và tạo NaN.

### Infinity trong so sánh

Với các số không phải NaN:

- \(+\infty\) lớn hơn mọi số hữu hạn.
- \(-\infty\) nhỏ hơn mọi số hữu hạn.
- \(+\infty = +\infty\) và \(-\infty = -\infty\).
- \(+\infty > -\infty\).

Infinity hữu ích để biểu diễn giới hạn hoặc trạng thái chưa bị chặn, nhưng nó có thể lan truyền qua nhiều phép tính và làm kết quả cuối cùng mất ý nghĩa nếu không được kiểm tra.

## 11. Overflow và infinity không phải cùng một khái niệm

**Overflow** là ngoại lệ xảy ra khi kết quả chính xác có độ lớn vượt miền finite của định dạng. **Infinity** là một giá trị có thể được trả về khi xử lý overflow theo rounding mode phù hợp.

Trong round-to-nearest, overflow thường tạo infinity có dấu và đặt cờ overflow cùng inexact. Với rounding hướng về 0, kết quả có thể là số hữu hạn lớn nhất cùng dấu thay vì infinity. Với rounding hướng dương hoặc âm, kết quả phụ thuộc dấu và hướng làm tròn.

Vì vậy, không nên kết luận chỉ thấy infinity là chắc chắn có overflow. Infinity cũng có thể được tạo bởi phép chia cho zero hoặc được đọc từ input. Muốn biết overflow có xảy ra trong đoạn tính toán, cần kiểm tra cờ ngoại lệ hoặc kiểm tra các bước trung gian.

## 12. NaN là gì?

**NaN (Not a Number)** là giá trị đặc biệt biểu diễn kết quả không phải một số thực hợp lệ theo phép toán đang thực hiện. NaN có thể xuất hiện từ:

- \(0/0\).
- \(\infty-\infty\).
- \(0\times\infty\).
- \(\infty/\infty\).
- Căn bậc hai của số âm trong miền số thực.
- Một số phép toán toán học không xác định khác.
- Input hoặc dữ liệu đã chứa NaN.

NaN không phải zero, infinity hay một số hữu hạn lớn. Nó có semantics riêng cho phép toán và so sánh.

## 13. Quiet NaN và signaling NaN

IEEE 754 phân biệt hai nhóm NaN chính:

- **Quiet NaN (qNaN):** NaN yên lặng; thường lan truyền qua phép toán mà không tạo invalid exception chỉ vì nó là toán hạng.
- **Signaling NaN (sNaN):** NaN báo hiệu; khi được dùng trong phép toán số học, nó thường gây invalid operation và được chuyển thành qNaN trong kết quả.

Trong các binary interchange formats phổ biến, fraction field khác 0 để biểu diễn NaN. Một bit trong fraction được dùng để phân biệt quiet và signaling theo quy ước của định dạng; quy ước bit cụ thể có thể gắn với kiến trúc/format và cần được kiểm tra khi thao tác trực tiếp với bit pattern.

### NaN payload

Các bit fraction còn lại có thể mang **payload** để lưu thông tin chẩn đoán hoặc nguồn tạo NaN. Payload không phải chuỗi thông điệp chuẩn hóa dùng chung giữa mọi ngôn ngữ và thư viện.

Không nên dựa vào việc payload luôn được giữ nguyên qua phép toán:

- Phép toán có thể chọn một trong nhiều NaN đầu vào.
- Một số phép toán có thể tạo NaN mới với payload do implementation quyết định.
- Chuyển đổi giữa binary32 và binary64 có thể thay đổi cách lưu payload.
- Serialization thập phân thông thường thường không bảo toàn payload.

Nếu payload quan trọng với hệ thống chẩn đoán, cần quy định format và API riêng, kiểm thử trên từng nền tảng và không giả định mọi phép toán đều truyền payload theo cùng cách.

## 14. Quy tắc so sánh với NaN

NaN có tính chất đặc biệt: nó không bằng chính nó theo các phép so sánh floating-point thông thường.

\[
NaN = NaN \quad \text{là false}
\]

\[
NaN \ne NaN \quad \text{là true}
\]

Các phép so sánh thứ tự thông thường với NaN đều unordered:

- NaN < x là false.
- NaN > x là false.
- NaN <= x là false.
- NaN >= x là false.
- NaN == x là false, kể cả khi x cũng là NaN.

Với qNaN, các phép so sánh thông thường cho kết quả unordered như trên. Nếu toán hạng là sNaN, phép so sánh có thể đồng thời phát invalid exception theo phép so sánh và implementation đang dùng.

Đây là lý do kiểm tra x == x đôi khi được dùng để phát hiện NaN trong các ngữ cảnh cũ, nhưng cách rõ ràng và an toàn hơn là dùng isnan(x) hoặc API tương đương.

### NaN làm thay đổi điều kiện chương trình

Xét điều kiện:

~~~c
if (measurement > threshold) {
    trigger_alarm();
}
~~~

Nếu measurement là NaN, phép so sánh trả false. Chương trình có thể bỏ qua cảnh báo dù dữ liệu đo đã không hợp lệ. Vì vậy, trước khi dùng giá trị trong logic điều khiển, cần kiểm tra NaN và finite range theo hợp đồng dữ liệu.

## 15. Total ordering và sắp xếp dữ liệu có NaN

Các phép so sánh <, > và == không tạo thứ tự toàn phần khi có NaN. Điều này ảnh hưởng đến sort, min/max, cây tìm kiếm và cấu trúc dữ liệu yêu cầu comparator có quan hệ thứ tự nhất quán.

IEEE 754 định nghĩa phép totalOrder để sắp thứ tự các giá trị floating-point, bao gồm signed zero và NaN. Đây là thứ tự được quy định cho mục đích cần so sánh toàn phần; nó không giống hoàn toàn phép so sánh số học thông thường.

Khi thiết kế API sort:

1. Quy định NaN đứng trước hay sau các số hữu hạn.
2. Quy định các NaN có được xem là tương đương hay phân biệt theo sign/payload.
3. Quy định +0 và -0 có cùng khóa hay có thứ tự riêng.
4. Đảm bảo comparator nhất quán và có tính bắc cầu theo hợp đồng của thư viện.
5. Không dùng trực tiếp toán tử < làm comparator nếu dữ liệu có thể chứa NaN mà chưa xác định chính sách.

Một số ngôn ngữ cung cấp hàm compare riêng cho floating-point để tạo thứ tự phù hợp với API. Cần đọc đúng semantics của ngôn ngữ và thư viện đang dùng.

## 16. NaN propagation: NaN lan truyền qua phép toán

Trong nhiều phép toán số học, nếu một toán hạng là qNaN thì kết quả thường là NaN. Cơ chế này giúp lỗi hoặc trạng thái không xác định không âm thầm biến thành một số hữu hạn có vẻ hợp lệ.

Ví dụ:

\[
NaN + 1 = NaN
\]

\[
NaN \times 2 = NaN
\]

\[
\sqrt{NaN}=NaN
\]

Nếu một phép toán nhận sNaN, nó thường phát invalid exception và tạo qNaN. Tuy nhiên, khi có nhiều NaN đầu vào, việc chọn payload nào để truyền ra có thể phụ thuộc implementation.

### Không phải mọi hàm min/max đều xử lý NaN giống nhau

API min/max có thể có semantics khác nhau:

- Một số hàm lan truyền NaN nếu bất kỳ toán hạng nào là NaN.
- C fmin() và fmax() được định nghĩa để trả về toán hạng số nếu chỉ một đối số là NaN; nếu cả hai là NaN thì kết quả là NaN.
- Các API khác có thể bỏ qua NaN, chọn NaN đầu tiên hoặc dùng total ordering.

Do đó, không nên thay thế một hàm min/max bằng hàm khác chỉ dựa trên tên gọi. Cần kiểm tra hành vi NaN trong tài liệu API.

## 17. Các ngoại lệ và cờ trạng thái liên quan

IEEE 754 định nghĩa năm nhóm ngoại lệ số học:

| Ngoại lệ | Ví dụ | Kết quả thường gặp trong chế độ mặc định |
|---|---|---|
| Invalid operation | \(0/0\), \(\infty-\infty\), \(0\times\infty\) | NaN và cờ invalid |
| Division by zero | Số hữu hạn khác 0 chia cho signed zero | Infinity có dấu và cờ divide-by-zero |
| Overflow | Kết quả vượt miền finite | Infinity hoặc giá trị cực đại tùy rounding mode; cờ overflow và thường cả inexact |
| Underflow | Kết quả rất nhỏ và không chính xác | Subnormal hoặc zero; cờ underflow theo quy tắc chuẩn |
| Inexact | Kết quả chính xác không biểu diễn được | Kết quả làm tròn và cờ inexact |

Trong chế độ mặc định, ngoại lệ thường không dừng chương trình. CPU/runtime trả về giá trị đặc biệt hoặc giá trị đã làm tròn và đặt cờ trạng thái. Một số môi trường cho phép bật trap để chuyển điều khiển khi ngoại lệ xảy ra.

### Sticky flags

Các cờ ngoại lệ thường là sticky: một khi được đặt, chúng giữ trạng thái cho đến khi được xóa tường minh hoặc trạng thái floating-point được khôi phục. Vì vậy, khi đo một đoạn mã:

1. Lưu trạng thái floating-point nếu cần khôi phục.
2. Xóa các cờ muốn theo dõi.
3. Chạy đoạn mã.
4. Đọc cờ.
5. Khôi phục trạng thái nếu hợp đồng chương trình yêu cầu.

Nếu không xóa cờ trước khi đo, một ngoại lệ xảy ra trước đó có thể làm kết quả kiểm tra bị hiểu nhầm là do đoạn mã mới.

## 18. Kiểm tra giá trị đặc biệt trong C

C cung cấp các macro trong math.h để phân loại giá trị:

- isfinite(x): true nếu x là số hữu hạn.
- isinf(x): true nếu x là infinity.
- isnan(x): true nếu x là NaN.
- isnormal(x): true nếu x là số normal.
- fpclassify(x): phân loại thành FP_NAN, FP_INFINITE, FP_ZERO, FP_SUBNORMAL hoặc FP_NORMAL.
- signbit(x): kiểm tra bit dấu, kể cả với zero và NaN.

Ví dụ:

~~~c
#include <math.h>
#include <stddef.h>
#include <stdio.h>

static const char *class_name(int kind) {
    switch (kind) {
        case FP_NAN:       return "NaN";
        case FP_INFINITE:  return "infinity";
        case FP_ZERO:      return "zero";
        case FP_SUBNORMAL: return "subnormal";
        case FP_NORMAL:    return "normal";
        default:           return "unknown";
    }
}

int main(void) {
    double values[] = {
        0.0,
        -0.0,
        1.0,
        INFINITY,
        -INFINITY,
        NAN
    };

    size_t count = sizeof values / sizeof values[0];
    for (size_t i = 0; i < count; ++i) {
        double x = values[i];
        printf("value=%g class=%s signbit=%d finite=%d\n",
               x, class_name(fpclassify(x)),
               signbit(x) != 0, isfinite(x) != 0);
    }
    return 0;
}
~~~

Các macro INFINITY và NAN được cung cấp bởi math.h trong môi trường C hỗ trợ. Để tạo một subnormal dương nhỏ nhất theo cách không hard-code bit pattern, có thể dùng nextafter(0.0, 1.0) với kiểu double; kết quả phụ thuộc định dạng floating-point của implementation.

## 19. Quan sát signed zero và subnormal trong C

Ví dụ sau minh họa cách phân biệt hai zero và tạo giá trị dương kế tiếp sau zero:

~~~c
#include <math.h>
#include <stdio.h>

int main(void) {
    volatile double positive_zero = 0.0;
    volatile double negative_zero = -0.0;
    double smallest_positive = nextafter(0.0, 1.0);

    printf("+0 == -0: %d\n", positive_zero == negative_zero);
    printf("signbit(+0): %d\n", signbit(positive_zero) != 0);
    printf("signbit(-0): %d\n", signbit(negative_zero) != 0);
    printf("1 / +0: %g\n", 1.0 / positive_zero);
    printf("1 / -0: %g\n", 1.0 / negative_zero);
    printf("smallest positive: %.17g\n", smallest_positive);
    printf("class: %d\n", fpclassify(smallest_positive));
    return 0;
}
~~~

Trên implementation binary64 thông dụng, smallest_positive là số subnormal dương nhỏ nhất. Compiler flags như fast-math có thể cho phép giả định không có NaN, infinity hoặc signed zero; khi cần kiểm tra các semantics này, hãy biên dịch với tùy chọn tuân thủ floating-point phù hợp và tránh tối ưu hóa làm mất giả định IEEE.

## 20. Đọc cờ ngoại lệ bằng fenv

C cung cấp fenv.h để thao tác với floating-point environment. Ví dụ:

~~~c
#include <fenv.h>
#include <math.h>
#include <stdio.h>

#pragma STDC FENV_ACCESS ON

int main(void) {
    feclearexcept(FE_ALL_EXCEPT);

    volatile double zero = 0.0;
    volatile double result = 1.0 / zero;
    (void)result;

    int flags = fetestexcept(FE_ALL_EXCEPT);
    printf("divide-by-zero flag: %d\n",
           (flags & FE_DIVBYZERO) != 0);
    return 0;
}
~~~

Đây là ví dụ minh họa; việc compiler tôn trọng floating-point environment phụ thuộc ngôn ngữ, compiler flags và implementation. Từ khóa volatile trong ví dụ giúp hạn chế việc loại bỏ phép tính trong một số trường hợp, nhưng không thay thế cấu hình compiler để hỗ trợ dynamic rounding/exception semantics.

Không nên bật trap cho mọi ngoại lệ trong ứng dụng lớn mà chưa thiết kế đường xử lý. Trap có thể làm chương trình dừng ở những phép toán hợp lệ theo chế độ mặc định, ví dụ phép chia hữu hạn cho zero được dự kiến tạo infinity.

## 21. Hành vi trong các ngôn ngữ lập trình

Các ngôn ngữ thường dùng cùng ý tưởng IEEE 754 nhưng API và semantics ở lớp ngôn ngữ có thể khác nhau.

| Ngôn ngữ | Biểu diễn thường gặp | API kiểm tra |
|---|---|---|
| C | float/double thường là binary32/binary64 trên nền tảng phổ biến; cần xác minh implementation | isfinite, isinf, isnan, signbit, fpclassify |
| C++ | float/double thường theo định dạng IEEE binary; hỗ trợ các hàm phân loại từ cmath | std::isfinite, std::isinf, std::isnan, std::signbit, std::fpclassify |
| Java | float và double theo binary32/binary64 | Float.isNaN, Double.isNaN, isInfinite, isFinite |
| JavaScript | Number dùng binary64 cho số thông thường | Number.isNaN, Number.isFinite, Object.is |
| Python | float thường là C double/binary64 trên nền tảng phổ biến | math.isnan, math.isinf, math.isfinite, math.copysign |

### JavaScript: NaN và signed zero

~~~javascript
Number.isNaN(NaN);          // true
NaN === NaN;                // false
Object.is(NaN, NaN);        // true
0 === -0;                   // true
Object.is(0, -0);           // false
1 / 0;                      // Infinity
1 / -0;                     // -Infinity
~~~

Number.isNaN() không ép kiểu trước khi kiểm tra, trong khi hàm toàn cục isNaN() có thể chuyển đổi đối số. Object.is() phân biệt +0 và -0, đồng thời xem hai NaN là cùng giá trị theo semantics của API này.

### Python: kiểm tra và serialization

~~~python
import math
import json

x = float("nan")
y = float("-inf")

print(math.isnan(x))
print(math.isfinite(y))
print(math.copysign(1.0, -0.0))

json.dumps({"value": float("nan")}, allow_nan=False)
~~~

allow_nan=False yêu cầu thư viện JSON chuẩn của Python từ chối NaN và infinity thay vì ghi ra token mở rộng. Đây là cách hữu ích khi cần tạo JSON tuân thủ chuẩn.

## 22. Serialization: NaN và infinity trong JSON

Chuẩn JSON định nghĩa number bằng cú pháp số thập phân và **không cho phép** các token NaN, Infinity hoặc -Infinity. Tuy nhiên, một số thư viện có chế độ mở rộng cho phép ghi hoặc đọc các token này.

Điều đó tạo rủi ro tương thích:

- Một hệ thống có thể ghi NaN nhưng parser JSON nghiêm ngặt ở hệ thống khác từ chối tài liệu.
- Một serializer có thể chuyển NaN hoặc infinity thành null, làm mất phân biệt giữa giá trị không hợp lệ và trường không có dữ liệu.
- Một API có thể trả string "Infinity" trong khi client kỳ vọng JSON number.
- Signed zero có thể được in thành -0 hoặc 0 tùy serializer và parser; không phải mọi pipeline đều giữ bit pattern.

### Thiết kế hợp đồng dữ liệu

Nếu API cần truyền giá trị đặc biệt, hãy chọn một quy tắc rõ ràng:

1. **Từ chối:** chỉ chấp nhận finite numbers; trả lỗi validation nếu gặp NaN/infinity.
2. **Biểu diễn bằng tag:** dùng object có trường loại và giá trị, ví dụ {"kind":"nan"} hoặc {"kind":"infinity","sign":-1}.
3. **Dùng chuỗi có schema:** quy định chính xác các chuỗi cho NaN/infinity và cách parse.
4. **Dùng binary format:** chọn định dạng có semantics floating-point rõ ràng và quy định byte order/độ rộng.

Nếu cần bảo toàn signed zero hoặc NaN payload, không nên dựa vào JSON number. Hãy dùng định dạng nhị phân hoặc biểu diễn bit pattern được quy định rõ.

## 23. Xử lý giá trị đặc biệt ở ranh giới hệ thống

Giá trị đặc biệt thường xuất hiện khi dữ liệu đi qua nhiều thành phần: cảm biến, thư viện tính toán, hàng đợi, API, cơ sở dữ liệu và dashboard. Mỗi thành phần có thể có quy tắc riêng.

Một quy trình kiểm soát tốt:

- Xác định miền đầu vào hợp lệ của từng API.
- Kiểm tra isfinite() khi nghiệp vụ chỉ cho phép số hữu hạn.
- Phân biệt NaN với trường thiếu, timeout hoặc dữ liệu không có.
- Phân biệt infinity với overflow và với giá trị giới hạn do nghiệp vụ quy định.
- Quy định có giữ signed zero hay chuẩn hóa mọi zero thành +0.
- Ghi rõ rounding mode và cách xử lý underflow nếu độ chính xác gần 0 quan trọng.
- Xác định hành vi min/max, sort, equality và serialization với NaN.
- Ghi log trạng thái đặc biệt cùng nguồn phát sinh, nhưng tránh làm mất thông tin cần thiết để điều tra.

Không nên âm thầm đổi mọi NaN thành 0. Cách làm này có thể biến dữ liệu lỗi thành một giá trị hợp lệ về mặt cú pháp và gây sai lệch kết quả tổng hợp.

## 24. Ví dụ: kiểm tra dữ liệu trước khi tính trung bình

Giả sử một dịch vụ nhận mảng số đo. Nếu mảng có NaN hoặc infinity, phép tính trung bình có thể trả NaN hoặc infinity và làm hỏng kết quả downstream. Có thể kiểm tra đầu vào trước khi tính:

~~~c
#include <math.h>
#include <stddef.h>
#include <stdbool.h>

bool finite_mean(const double *values, size_t count, double *out) {
    if (values == NULL || out == NULL || count == 0) {
        return false;
    }

    double sum = 0.0;
    for (size_t i = 0; i < count; ++i) {
        if (!isfinite(values[i])) {
            return false;
        }
        sum += values[i];
        if (!isfinite(sum)) {
            return false;
        }
    }

    *out = sum / (double)count;
    return isfinite(*out);
}
~~~

Ví dụ này chọn chính sách từ chối mọi giá trị không hữu hạn. Với dữ liệu có miền giá trị rất lớn hoặc số phần tử rất nhiều, tổng tuần tự vẫn có thể overflow hoặc tích lũy sai số; cần dùng thuật toán scaling/compensated summation phù hợp. Chính sách kiểm tra đầu vào không thay thế phân tích độ ổn định số học.

## 25. Những lỗi thường gặp khi làm việc với giá trị đặc biệt

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Subnormal là zero | Subnormal là số khác 0, nhỏ hơn normal dương nhỏ nhất |
| Mọi subnormal đều có nghĩa phép toán đã phát sinh underflow exception | Underflow còn phụ thuộc tính không chính xác và quy tắc phát hiện tininess |
| Underflow luôn tạo zero | Kết quả có thể là subnormal khác 0 |
| FTZ/DAZ không ảnh hưởng kết quả | Chúng có thể thay subnormal bằng zero và làm đổi hành vi gần 0 |
| +0 và -0 luôn giống hệt nhau | Chúng so sánh bằng nhau nhưng có bit dấu và hành vi nghịch đảo khác nhau |
| Infinity chỉ xuất hiện do overflow | Phép chia hữu hạn khác 0 cho signed zero cũng có thể tạo infinity |
| Infinity là số hữu hạn cực lớn | Infinity là giá trị đặc biệt ngoài miền finite |
| NaN bằng chính nó | So sánh NaN == NaN trả false |
| So sánh < luôn đủ để sort float | NaN làm quan hệ thứ tự thông thường không còn toàn phần |
| Mọi hàm min/max xử lý NaN giống nhau | Semantics phụ thuộc API; C fmin/fmax bỏ qua một NaN nếu đối số kia là số |
| JSON luôn hỗ trợ NaN và Infinity | JSON chuẩn không cho phép các token này |
| Có thể đổi NaN thành 0 mà không ảnh hưởng nghiệp vụ | Việc đó làm mất trạng thái lỗi/không xác định và có thể tạo kết quả sai |

## 26. Checklist xử lý subnormal, infinity, NaN và signed zero

- [ ] Dữ liệu đầu vào có thể chứa NaN, infinity hoặc subnormal không?
- [ ] API chỉ cho phép finite numbers hay cho phép giá trị đặc biệt?
- [ ] Có cần phân biệt +0 và -0 không?
- [ ] Underflow có thể ảnh hưởng kết quả hoặc tính ổn định của thuật toán không?
- [ ] CPU/runtime có chế độ FTZ hoặc DAZ không?
- [ ] Có cần giữ NaN payload cho mục đích chẩn đoán không?
- [ ] Phép so sánh và sort đã định nghĩa vị trí của NaN chưa?
- [ ] Hàm min/max đang dùng lan truyền hay bỏ qua NaN?
- [ ] Cờ ngoại lệ đã được xóa trước khi đo và kiểm tra sau đoạn tính chưa?
- [ ] Serialization có tuân thủ chuẩn đích và giữ đủ thông tin cần thiết không?
- [ ] Dashboard/log có phân biệt dữ liệu thiếu, NaN, infinity và zero không?
- [ ] Kiểm thử có bao gồm biên normal/subnormal, signed zero và các phép toán tạo NaN/infinity không?

## 27. Kết nối với CPU, MMU và độ tin cậy dữ liệu

Các giá trị đặc biệt được mã hóa ngay trong bit pattern của binary floating-point. FPU/SIMD unit của CPU thực hiện phép toán và áp dụng rounding/exception rules; trạng thái floating-point lưu các cờ ngoại lệ; compiler có thể tối ưu biểu thức dựa trên giả định về NaN, infinity và signed zero. Runtime và thư viện cung cấp API để phân loại, so sánh, chuyển đổi và serialization.

Subnormal mở rộng miền biểu diễn gần 0 bằng gradual underflow. Signed zero giữ lại dấu ở giới hạn 0. Infinity biểu diễn một số kết quả vượt miền finite hoặc phép chia đặc biệt. NaN truyền trạng thái không phải số qua các phép toán và làm thay đổi semantics của so sánh. Khi dữ liệu đi qua API hoặc hệ thống phân tán, các quy tắc này cần được quy định rõ để không biến lỗi số học thành dữ liệu có vẻ hợp lệ.

Thiết kế đáng tin cậy cần xem các giá trị đặc biệt là trạng thái có ý nghĩa: **phân loại đúng, kiểm tra tại ranh giới, chọn chính sách xử lý, giữ thông tin cần thiết và kiểm thử các trường hợp biên**. Nhờ đó, chương trình có thể xử lý các kết quả số học bất thường một cách dự đoán được thay vì để chúng âm thầm lan truyền vào quyết định nghiệp vụ.
