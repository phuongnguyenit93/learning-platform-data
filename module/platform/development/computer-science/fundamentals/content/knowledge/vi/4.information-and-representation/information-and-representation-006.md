# Số dấu phẩy động, sai số biểu diễn và giới hạn so sánh số thực

Một phép tính tưởng như hiển nhiên có thể cho kết quả gây ngạc nhiên:

~~~python
print(0.1 + 0.2)          # 0.30000000000000004
print(0.1 + 0.2 == 0.3)   # False
~~~

Máy tính không cộng sai theo nghĩa thực hiện nhầm thuật toán. Vấn đề nằm ở **cách biểu diễn số hữu hạn bằng một lượng bit hữu hạn** và **quy tắc làm tròn** được áp dụng cho những số không biểu diễn chính xác được. Hiểu điều này giúp tránh lỗi trong thuật toán, phân tích dữ liệu, xử lý tín hiệu, mô phỏng, điều khiển và giao tiếp giữa các hệ thống.

Bài thuộc chương **Thông tin và biểu diễn** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung kết nối biểu diễn thông tin với tư duy tính toán, logic so sánh, cấu trúc dữ liệu, độ phức tạp và cách chương trình vận hành trong hệ điều hành, mạng, cơ sở dữ liệu cũng như các bài toán thực tế.

## 1. Mục tiêu học tập

Sau khi học xong, bạn có thể:

- Giải thích tại sao một số thập phân đơn giản như `0.1` thường không có biểu diễn nhị phân hữu hạn.
- Phân biệt số thực toán học, số dấu phẩy động (*floating-point*) và số thập phân chính xác theo một quy tắc nhất định.
- Mô tả cấu trúc cơ bản của IEEE 754 binary32 và binary64, gồm dấu, số mũ, phần định trị và giá trị đặc biệt.
- Phân biệt **sai số biểu diễn**, **sai số làm tròn khi tính** và **sai số do thuật toán**.
- Nhận biết mất mát độ chính xác khi trừ hai số gần nhau, cộng số rất lớn với số rất nhỏ và cộng dồn nhiều giá trị.
- Chọn phương pháp so sánh thích hợp: bằng chính xác, sai số tuyệt đối, sai số tương đối, so sánh theo ULP hoặc chuyển sang kiểu số khác.
- Xử lý đúng `NaN`, vô cực, số âm bằng 0, tràn, thiếu độ lớn và các giới hạn khi lưu/truyền số.

## 2. Số thực trong toán học và số trong bộ nhớ

Trong toán học, tập số thực \(\mathbb{R}\) chứa vô số giá trị, ví dụ \(\frac{1}{10}\), \(\sqrt{2}\), \(\pi\). Một máy tính có bộ nhớ hữu hạn chỉ có thể lưu **một tập hữu hạn** các mẫu bit. Vì vậy, không thể biểu diễn chính xác toàn bộ số thực theo cùng một định dạng hữu hạn.

Phép tính của chương trình thường có dạng:

\[
\text{giá trị toán học}
\longrightarrow
\text{biểu diễn có thể lưu}
\longrightarrow
\text{phép toán và làm tròn}
\longrightarrow
\text{giá trị có thể lưu tiếp theo}.
\]

Số dấu phẩy động lưu giá trị dưới dạng gần tương tự ký pháp khoa học, nhưng dùng cơ số 2:

\[
x \approx (-1)^s\times m\times 2^e,
\]

trong đó \(s\) là bit dấu, \(m\) là phần định trị (*significand*), \(e\) là số mũ. Dấu \(\approx\) nhắc rằng giá trị được lưu có thể chỉ **xấp xỉ** giá trị mà người dùng nhập.

### 2.1. Tại sao 0.1 không lưu chính xác bằng nhị phân hữu hạn?

Trong hệ thập phân:

\[
0.1_{10} = \frac{1}{10}.
\]

Mẫu bit dấu phẩy động nhị phân hữu hạn tương ứng với một phân số có mẫu số là lũy thừa của 2 (sau khi rút gọn). Phân số \(\frac{1}{10}\) có mẫu số \(10=2\times5\), chứa thừa số 5 nên không thể viết thành \(\frac{k}{2^n}\) với \(k,n\) nguyên hữu hạn.

Khai triển nhị phân của nó lặp vô hạn:

\[
0.1_{10} = 0.00011001100110011\ldots_2.
\]

Định dạng có số bit cố định phải cắt hoặc làm tròn chuỗi vô hạn đó. Trong khi đó, các phân số như \(0.5=\frac12\), \(0.25=\frac14\), \(0.125=\frac18\) có biểu diễn nhị phân hữu hạn nên lưu được chính xác nếu nằm trong phạm vi định dạng.

~~~python
print(0.5 + 0.25 == 0.75)       # True: các giá trị này biểu diễn chính xác
print(0.1 + 0.2 == 0.3)         # False
print((0.1).hex())              # '0x1.999999999999ap-4'
~~~

Chuỗi do `float.hex()` trả về biểu thị **chính xác** mẫu giá trị nhị phân đã lưu; ký hiệu `p-4` là nhân với \(2^{-4}\), không phải lũy thừa thập phân.

### 2.2. Sai số nhỏ không đồng nghĩa mọi phép tính đều sai

Các giá trị được lưu là những số nhị phân hoàn toàn xác định. Phép cộng, trừ, nhân và chia theo IEEE 754 thường làm tròn kết quả thực về một giá trị gần nhất có thể biểu diễn. Với các phép toán cơ bản trong chế độ làm tròn thông dụng, kết quả là **phép toán được định nghĩa rõ ràng trên tập số dấu phẩy động**.

Nhiều phép tính vẫn cho kết quả chính xác: `0.5 + 0.25 == 0.75`; nhiều phép tính khác đủ chính xác cho nhu cầu thực tế. Cần đánh giá sai số theo **độ lớn của dữ liệu, chuỗi phép toán và yêu cầu của bài toán**, thay vì mặc định tất cả `float` đều nguy hiểm.

## 3. Cấu trúc biểu diễn IEEE 754

Một số nền tảng và ngôn ngữ hỗ trợ định dạng theo **IEEE 754**, trong đó hai định dạng nhị phân thường gặp là:

| Thành phần | binary32 (thường gọi `float32`) | binary64 (thường gọi `float64` hoặc `double`) |
|---|---:|---:|
| Tổng số bit | 32 | 64 |
| Bit dấu | 1 | 1 |
| Bit trường số mũ | 8 | 11 |
| Bit phần phân số | 23 | 52 |
| Độ chính xác hiệu dụng của phần định trị cho số chuẩn hóa | 24 bit | 53 bit |
| Chữ số thập phân có nghĩa xấp xỉ | 7 | 15–17 |

Bảng nói về **định dạng**, không khẳng định mọi kiểu `float` của mọi ngôn ngữ luôn dùng cùng định dạng. Trên nền tảng Python phổ biến, kiểu `float` dùng binary64; ở C/C++, `float` và `double` thường lần lượt dùng binary32 và binary64 nhưng cần xem môi trường cụ thể.

Với binary64, các bit được chia như sau:

~~~text
┌──────┬────────────────┬────────────────────────────────────────────────────┐
│ 1 bit│ 11 bit         │ 52 bit                                             │
│ Dấu  │ Số mũ lưu      │ Phần phân số của định trị                            │
└──────┴────────────────┴────────────────────────────────────────────────────┘
~~~

Với **số chuẩn hóa** (*normal*) của binary64:

\[
x=(-1)^s\times(1.f)_2\times 2^{E-1023},
\quad 1\le E\le2046.
\]

Ở đây \(E\) là trường số mũ được lưu, 1023 là *bias* (độ lệch số mũ), và \((1.f)_2\) có bit 1 đầu **ngầm định**. Vì vậy 52 bit phần phân số tạo ra **53 bit độ chính xác hiệu dụng**.

### 3.1. Giá trị đặc biệt

| Trường số mũ | Phần phân số | Ý nghĩa |
|---|---|---|
| Khác 0, chưa đến toàn bit 1 | Bất kỳ | Số chuẩn hóa (*normal*) |
| Toàn bit 0 | Khác 0 | Số dưới chuẩn (*subnormal*) |
| Toàn bit 0 | Toàn bit 0 | Dương hoặc âm bằng 0 |
| Toàn bit 1 | Toàn bit 0 | \(+\infty\) hoặc \(-\infty\) |
| Toàn bit 1 | Khác 0 | `NaN` (*Not a Number*) |

Số dưới chuẩn có bit đầu hiệu dụng bằng 0 thay vì 1; với binary64, giá trị của chúng theo dạng:

\[
x=(-1)^s\times(0.f)_2\times 2^{-1022}.
\]

Chúng lấp một phần khoảng gần 0, cho phép giảm dần độ chính xác thay vì chuyển đột ngột từ số dương nhỏ nhất sang 0.

### 3.2. Phạm vi và giới hạn thực tế của binary64

| Đại lượng | Giá trị xấp xỉ |
|---|---:|
| Số hữu hạn dương lớn nhất | \(1.7976931348623157\times10^{308}\) |
| Số dương chuẩn hóa nhỏ nhất | \(2.2250738585072014\times10^{-308}\) |
| Số dương dưới chuẩn nhỏ nhất | \(4.94\times10^{-324}\) |
| Khoảng cách từ 1 đến số binary64 lớn hơn kế tiếp | \(2^{-52}\approx2.22\times10^{-16}\) |

Có thể kiểm tra những giá trị liên quan trong Python:

~~~python
import sys
import math

print(sys.float_info.max)       # Số float hữu hạn lớn nhất
print(sys.float_info.min)       # Số float dương *chuẩn hóa* nhỏ nhất
print(sys.float_info.epsilon)   # 2**-52, khoảng cách từ 1.0 đến float kế tiếp
print(math.ulp(1.0))            # Cùng khoảng cách này tại 1.0
print(math.nextafter(1.0, math.inf))  # Float lớn hơn 1.0 kế tiếp
~~~

**Không nhầm `sys.float_info.min` với số dương có thể biểu diễn nhỏ nhất:** nó chỉ là số dương **chuẩn hóa** nhỏ nhất; số dưới chuẩn còn nhỏ hơn.

## 4. Sai số biểu diễn, sai số phép toán và sai số tích lũy

### 4.1. Sai số biểu diễn

Khi chuyển số thực \(x\) sang giá trị dấu phẩy động \(\widehat{x}\), sai số tuyệt đối là:

\[
E_{\mathrm{abs}}=|x-\widehat{x}|.
\]

Với \(x\ne0\), sai số tương đối có thể viết:

\[
E_{\mathrm{rel}}=\frac{|x-\widehat{x}|}{|x|}.
\]

Sai số tương đối có vấn đề khi \(x=0\) hoặc rất gần 0. Không thể dùng một đại lượng cho mọi hoàn cảnh.

~~~python
from fractions import Fraction

gia_tri_thuc = Fraction(1, 10)
gia_tri_float = Fraction.from_float(0.1)
print(gia_tri_float == gia_tri_thuc)    # False
print(gia_tri_float - gia_tri_thuc)     # Sai lệch phân số chính xác
~~~

Kiểu `Fraction` cho phép so sánh hai phân số hữu tỉ trong ví dụ **mà không làm tròn thêm bằng nhị phân**. Nó không phù hợp thay thế vô điều kiện cho mọi tính toán số lớn vì chi phí lưu trữ và xử lý có thể tăng đáng kể.

### 4.2. Sai số làm tròn sau mỗi phép tính

Ngay cả khi từng toán hạng biểu diễn chính xác, kết quả phép toán có thể cần làm tròn:

~~~python
a = 1e16
print(a + 1.0)        # 1e+16: tăng thêm 1 quá nhỏ để lưu tại độ lớn này
print((a + 1.0) - a)  # 0.0, mặc dù về số học thực kết quả là 1
~~~

Tại độ lớn \(10^{16}\), khoảng cách giữa hai số binary64 kề nhau lớn hơn 1. **Độ phân giải thay đổi theo độ lớn của giá trị**: một định dạng có 53 bit độ chính xác của định trị, không có 53 bit cố định cho phần thập phân.

### 4.3. Tính không kết hợp trong số dấu phẩy động

Trong toán học thực, \((a+b)+c=a+(b+c)\). Khi làm tròn sau từng phép toán, điều này có thể không đúng:

~~~python
a, b, c = 1e16, -1e16, 1.0

print((a + b) + c)   # 1.0
print(a + (b + c))   # 0.0
~~~

Thứ tự phép tính có thể ảnh hưởng kết quả; khi thay đổi thuật toán, thực hiện song song hoặc gộp tổng theo các nhóm khác nhau, sai số làm tròn có thể thay đổi dù biểu thức đại số tương đương trên số thực.

### 4.4. Mất chữ số có nghĩa khi trừ hai số gần nhau

Giả sử cần tính:

\[
f(x)=\sqrt{x+1}-\sqrt{x},\quad x\ge0.
\]

Với \(x\) lớn, hai căn bậc hai gần bằng nhau, phép trừ có thể làm mất các chữ số có nghĩa do sai số trong các toán hạng. Có thể biến đổi đại số:

\[
f(x)=\frac{1}{\sqrt{x+1}+\sqrt{x}},
\]

tránh phép trừ hai số gần nhau:

~~~python
import math

def truc_tiep(x: float) -> float:
    return math.sqrt(x + 1.0) - math.sqrt(x)

def on_dinh_hon(x: float) -> float:
    return 1.0 / (math.sqrt(x + 1.0) + math.sqrt(x))

print(truc_tiep(1e16))     # 0.0 trên binary64 thông dụng
print(on_dinh_hon(1e16))   # Xấp xỉ 5e-9
~~~

Biến đổi này có ích trong miền \(x\ge0\), nhưng khi \(x\) cực lớn cần xét thêm khả năng `x+1.0` không thay đổi giá trị vì làm tròn; điều đó ít ảnh hưởng biểu thức ổn định hơn đối với phép so sánh trên nhưng vẫn cần hiểu ý nghĩa độ chính xác đầu vào. Nếu biểu thức chứa số âm hoặc giá trị không hữu hạn, phải xác định miền hợp lệ riêng.

**Rút ra:** cùng một công thức toán học có thể có nhiều cách hiện thực hóa với tính ổn định số khác nhau. Kiểm tra công thức đại số là cần thiết nhưng chưa đủ để bảo đảm độ chính xác số học.

## 5. Độ chính xác, epsilon, ULP và giới hạn số nguyên

### 5.1. Độ chính xác tương đối khác độ chính xác tuyệt đối

Binary64 có 53 bit định trị, tương ứng khoảng 15–17 chữ số thập phân có nghĩa trong nhiều tình huống. Đây **không** phải lời hứa “chính xác 15 chữ số sau dấu phẩy” cho mọi số.

Ví dụ:

~~~python
print(1.0 + 2**-52 > 1.0)     # True
print(1.0 + 2**-53 == 1.0)    # True trên binary64 với làm tròn gần nhất, hòa chọn chẵn
~~~

Ở gần \(1\), khoảng cách đến số lớn hơn kế tiếp là \(2^{-52}\). Ở gần \(2^{20}\), khoảng cách này lớn hơn theo cấp số mũ; ở gần 0, hệ thống có các khoảng cách khác tùy số chuẩn hóa hay dưới chuẩn.

### 5.2. Machine epsilon và unit roundoff

Hai đại lượng thường bị gọi chung là “epsilon”:

- **Machine epsilon** của binary64 theo cách dùng phổ biến trong C/Python là khoảng cách từ \(1\) đến số dấu phẩy động lớn hơn kế tiếp, bằng \(2^{-52}\).
- **Unit roundoff** trong phân tích sai số cho làm tròn về số gần nhất là \(u=2^{-53}\), tức khoảng một nửa machine epsilon.

Dưới các giả định thích hợp cho phép toán trên số chuẩn hóa và không gặp tràn/thiếu độ lớn, mô hình làm tròn thường được viết:

\[
\operatorname{fl}(a\circ b)=(a\circ b)(1+\delta),\quad |\delta|\le u,
\]

với \(\circ\) là một phép toán cơ bản và \(\operatorname{fl}\) là kết quả được làm tròn. Đây là **mô hình phân tích** có điều kiện, không phải công thức áp dụng vô điều kiện cho `NaN`, vô cực, kết quả dưới chuẩn hoặc mọi cách tính phức tạp.

**Không chọn `sys.float_info.epsilon` làm ngưỡng so sánh cho mọi bài toán.** Số này mô tả định dạng quanh 1.0; sai số chấp nhận được của bài toán còn phụ thuộc đơn vị đo, độ lớn và quá trình tính.

### 5.3. ULP: một bước giữa các số biểu diễn được

**ULP** (*unit in the last place*) thường biểu thị khoảng cách giữa các số dấu phẩy động kề nhau ở một độ lớn nhất định. Với số hữu hạn dương chuẩn hóa trong một khoảng lũy thừa của 2, ULP cho biết một bước thay đổi nhỏ nhất cỡ nào.

~~~python
import math

for x in (1.0, 1e8, 1e16):
    print(x, math.ulp(x))

print(math.nextafter(1.0, math.inf) - 1.0)
# 2.220446049250313e-16 trên binary64 thông dụng
~~~

Trong kiểm thử một phép toán số được định nghĩa chuẩn, đôi khi người ta đặt giới hạn sai khác vài ULP so với giá trị tham chiếu. Tuy nhiên, “lệch 1 ULP” không tự có nghĩa sai số vật lý nhỏ, và khi hai giá trị nằm gần 0 hoặc khác dấu cần định nghĩa phép đo cẩn thận.

### 5.4. Số nguyên lớn cũng mất độ chính xác khi chuyển sang float

Binary64 biểu diễn chính xác mọi số nguyên trong đoạn \([-2^{53}, 2^{53}]\), nhưng **không thể biểu diễn chính xác mọi số nguyên lớn hơn**:

~~~python
moc = 2**53

print(float(moc) == float(moc + 1))  # True: hai số nguyên khác nhau bị ánh xạ về cùng float
print(moc == moc + 1)                # False: kiểu int của Python giữ nguyên độ chính xác
~~~

Điều này quan trọng khi xử lý **ID bản ghi, số thứ tự, bộ đếm, kích thước tệp hoặc giá trị tiền tệ**. Một số nguyên 64 bit truyền qua hệ thống sử dụng số dấu phẩy động binary64 để lưu mọi số JSON có thể bị làm tròn nếu vượt vùng nguyên chính xác. Nếu danh tính số nguyên là bắt buộc, hãy dùng kiểu số nguyên phù hợp hoặc một định dạng trao đổi giữ nguyên chữ số, ví dụ chuỗi với quy tắc kiểm tra rõ ràng.

## 6. Khi nào dùng == và khi nào so sánh gần đúng?

### 6.1. So sánh bằng chính xác có lúc hoàn toàn đúng

Toán tử `==` trên số dấu phẩy động kiểm tra **bằng nhau của hai giá trị được lưu** theo quy tắc của ngôn ngữ và IEEE 754, ngoại trừ các giá trị đặc biệt như `NaN`. Nó phù hợp khi:

- Cần phân biệt chính xác hai mẫu giá trị đã được lưu hoặc so sánh với một hằng số mà chương trình dùng như **giá trị trạng thái**.
- Đang kiểm tra đầu ra xác định phải khớp đúng một số biểu diễn được, ví dụ kết quả gán trực tiếp `0.0`.
- Cần phát hiện thay đổi chính xác của một giá trị trong một quy trình đã quy định.
- Làm việc với những số nguyên nhỏ được biểu diễn chính xác và phép tính bảo toàn tính nguyên trong phạm vi cho phép.

Ngược lại, nếu tính \(0.1+0.2\) rồi mong bằng toán học với \(0.3\), dùng `==` có thể gây sai. **Việc chọn cách so sánh phải bắt đầu từ ngữ nghĩa bài toán.**

### 6.2. Sai số tuyệt đối

Cho hai giá trị hữu hạn \(a,b\), một quy tắc so sánh gần đúng là:

\[
|a-b|\le\varepsilon_{\mathrm{abs}}.
\]

Cách này phù hợp khi **đơn vị đo đã biết**, có mức sai số tuyệt đối chấp nhận được, đặc biệt gần 0. Ví dụ cảm biến đo nhiệt độ với sai số 0,1 °C có thể yêu cầu kiểm tra chênh lệch theo ngưỡng °C.

Nhưng sai số 0,1 có thể nhỏ đối với khoảng cách hàng nghìn kilômét và quá lớn đối với kích thước linh kiện tính bằng micromét. Ngưỡng phải được chọn theo yêu cầu của bài toán, không lấy ngẫu nhiên.

### 6.3. Sai số tương đối

Một quy tắc thường gặp khác là:

\[
|a-b|\le\varepsilon_{\mathrm{rel}}\max(|a|,|b|).
\]

Nó dùng tỷ lệ sai số so với độ lớn của giá trị. Ví dụ cho phép lệch 0,01% là điều kiện tương đối; một lượng lệch tuyệt đối cố định sẽ không diễn tả đúng mọi thang đo.

**Vấn đề gần 0:** với \(a=0\) và \(b\) là một số rất nhỏ khác 0, vế phải cũng rất nhỏ, nên so sánh tương đối thường không thể coi chúng là “gần nhau” theo cách người dùng muốn. Do đó thường cần kết hợp thêm ngưỡng tuyệt đối.

### 6.4. Kết hợp ngưỡng tuyệt đối và tương đối

Cách phổ biến là:

\[
\boxed{|a-b|\le\max\big(\varepsilon_{\mathrm{abs}},
    \varepsilon_{\mathrm{rel}}\max(|a|,|b|)\big).}
\]

Trong Python, `math.isclose` dùng ý tưởng này cho các số hữu hạn:

~~~python
import math

print(0.1 + 0.2 == 0.3)                 # False
print(math.isclose(0.1 + 0.2, 0.3))     # True

# math.isclose mặc định rel_tol=1e-9, abs_tol=0.0
print(math.isclose(0.0, 1e-12))         # False: khác 0, ngưỡng tuyệt đối là 0
print(math.isclose(
    0.0, 1e-12,
    rel_tol=1e-9,
    abs_tol=1e-12,
))                                       # True
~~~

Ví dụ chọn `abs_tol=1e-12` chỉ minh họa cách dùng; trong ứng dụng, cần dựa vào sai số được phép theo đơn vị đo. Đối với kết quả thời gian tính bằng giây, ngưỡng phải căn cứ độ chính xác cảm biến, thời gian lấy mẫu và yêu cầu sản phẩm.

**Điều kiện:** `rel_tol` và `abs_tol` phải không âm; `rel_tol` cần nhỏ hơn 1 để `math.isclose` có ý nghĩa như so sánh tương đối thông dụng. Hai ngưỡng cần được nêu trong đặc tả của chương trình hoặc bộ kiểm thử.

### 6.5. Vì sao không tồn tại một ngưỡng dùng cho tất cả?

Xét ba bài toán:

| Tình huống | Cách cân nhắc so sánh |
|---|---|
| ID người dùng lưu bằng số nguyên | Bằng chính xác, không dùng dung sai |
| Tọa độ cảm biến có sai số đo theo mét | Sai số tuyệt đối theo độ chính xác cảm biến, có thể kèm tỷ lệ |
| Kết quả mô phỏng có giá trị từ \(10^{-12}\) đến \(10^{12}\) | Thường cân nhắc ngưỡng tuyệt đối và tương đối theo từng đại lượng |
| Tiền cần chính xác đến một đơn vị xác định | Số nguyên đơn vị nhỏ nhất hoặc thập phân có quy tắc làm tròn rõ ràng |
| Kiểm thử phép toán số với sai khác mức máy | Có thể dùng giới hạn theo ULP khi phù hợp mục tiêu |

Thứ được gọi là “gần nhau” trong một bài toán có thể không chấp nhận được trong bài toán khác. **Dung sai thuộc về đặc tả nghiệp vụ và sai số số học**, không phải thuộc tính cố định của `float`.

### 6.6. “Gần bằng” không phải quan hệ tương đương

Một quy tắc dung sai có thể đối xứng nhưng **không có tính bắc cầu**:

~~~python
import math

a, b, c = 0.0, 0.09, 0.18

print(math.isclose(a, b, abs_tol=0.1, rel_tol=0.0))  # True
print(math.isclose(b, c, abs_tol=0.1, rel_tol=0.0))  # True
print(math.isclose(a, c, abs_tol=0.1, rel_tol=0.0))  # False
~~~

Vì vậy, không dùng so sánh dung sai tùy tiện để định nghĩa khóa của bảng băm, loại trùng bằng tập hợp, nhóm dữ liệu hoặc thứ tự sắp xếp. Nó có thể tạo kết quả phụ thuộc thứ tự xử lý. Nếu cần gom giá trị đo thành nhóm, phải chọn quy tắc **phân vùng hoặc lượng tử hóa** có ý nghĩa rõ ràng, ví dụ làm tròn đến đơn vị cố định sau khi đã quy định biên nhóm.

## 7. Các giá trị đặc biệt: NaN, vô cực và số âm bằng 0

### 7.1. NaN không bằng chính nó

`NaN` (*Not a Number*) thường xuất hiện khi phép toán không có kết quả số thực thông thường, ví dụ `0.0 / 0.0` theo quy tắc IEEE 754 (lưu ý trong Python, phép chia này phát sinh `ZeroDivisionError`; không phải mọi ngôn ngữ đều trả `NaN` trực tiếp).

~~~python
import math

nan = float("nan")
print(nan == nan)                # False
print(nan != nan)                # True
print(math.isnan(nan))          # True
print(math.isclose(nan, nan))    # False
~~~

Không nên kiểm tra `NaN` bằng `x == float("nan")`: kết quả không phát hiện được `NaN`. Hãy dùng hàm chuyên dụng `math.isnan(x)` hoặc cơ chế tương ứng của ngôn ngữ.

`NaN` cũng làm các phép so sánh thứ tự theo số học trở nên không bình thường: `nan < 5`, `nan > 5` và `nan == 5` đều sai. Nếu một danh sách có thể chứa `NaN`, chương trình cần chính sách lọc, thay thế hoặc sắp xếp được định nghĩa rõ; không mặc định cách sắp xếp số thông thường sẽ có ý nghĩa.

### 7.2. Vô cực

Dấu phẩy động có hai giá trị vô cực có dấu:

~~~python
import math

duong_vo_cuc = float("inf")
am_vo_cuc = float("-inf")

print(math.isinf(duong_vo_cuc))                     # True
print(duong_vo_cuc > 1e300)                         # True
print(math.isclose(duong_vo_cuc, duong_vo_cuc))     # True
print(math.isclose(duong_vo_cuc, am_vo_cuc))        # False
~~~

Trong `math.isclose`, các giá trị vô cực chỉ được coi là gần nhau nếu chúng **giống hệt nhau**; `NaN` không gần với bất kỳ giá trị nào. Khi cần kiểm soát miền đầu vào, dùng `math.isfinite(x)` để từ chối cả `NaN` và vô cực.

### 7.3. Dương 0 và âm 0

IEEE 754 có cả \(+0\) và \(-0\), hai giá trị so sánh bằng nhau nhưng có bit dấu khác nhau:

~~~python
import math

print(0.0 == -0.0)                    # True
print(math.copysign(1.0, -0.0))       # -1.0
~~~

Bit dấu của 0 có thể ảnh hưởng dấu vô cực hoặc một số hàm trong các hệ thống cho phép các phép toán đó. Khi thiết kế giao thức hoặc thuật toán, không nên mặc định hai số 0 luôn đồng nhất ở **mọi** quan sát, dù chúng bằng nhau theo `==`.

### 7.4. Tràn và thiếu độ lớn

- **Tràn (*overflow*)**: kết quả hữu hạn toán học vượt số lớn nhất mà định dạng lưu được. Tùy phép toán và môi trường, có thể nhận vô cực hoặc ngoại lệ.
- **Thiếu độ lớn (*underflow*)**: kết quả khác 0 về toán học nhưng quá nhỏ để biểu diễn bình thường, có thể thành số dưới chuẩn hoặc bị làm tròn về 0.
- **Mất độ chính xác**: kết quả vẫn hữu hạn nhưng các bit thấp không còn thông tin mong muốn.

~~~python
import math

rat_nho = 5e-324
print(rat_nho > 0.0)       # True trên binary64 thông dụng: số dưới chuẩn
print(rat_nho / 2.0)       # 0.0: làm tròn về 0
print(math.isfinite(1e308))  # True
~~~

Khi thiết kế các phép tính phân số hoặc xác suất, một giá trị rất nhỏ thành 0 có thể đổi hẳn ý nghĩa logic của chương trình. Một số bài toán xác suất dùng **logarit xác suất** để tránh tích liên tiếp của nhiều số nhỏ bị thiếu độ lớn.

## 8. Chọn đúng kiểu số và thuật toán

Số dấu phẩy động thường phù hợp với phép đo, mô phỏng, đồ họa và những tính toán cần miền giá trị rộng, chấp nhận sai số được kiểm soát. Nhưng không có một kiểu số tốt nhất cho mọi mục tiêu.

### 8.1. Số nguyên, Decimal và Fraction

| Nhu cầu | Lựa chọn cần cân nhắc | Điểm cần chú ý |
|---|---|---|
| Bộ đếm, chỉ số, ID | Số nguyên `int` hoặc kiểu nguyên đủ rộng | Tránh chuyển sang `float` nếu cần giữ nguyên mọi chữ số |
| Tiền trong đơn vị nhỏ nhất | Số nguyên theo đơn vị đã quy định | Chú ý giới hạn kiểu số và quy tắc quy đổi |
| Tiền hoặc các quy tắc thập phân | Kiểu thập phân như `Decimal` | Chỉ định độ chính xác và cách làm tròn |
| Phân số hữu tỉ cần chính xác | `Fraction` hoặc biểu diễn tử–mẫu | Tử và mẫu có thể tăng rất nhanh |
| Phép đo, mô phỏng số | `float64` / `float32` theo nhu cầu | Phân tích sai số, phạm vi và hiệu năng |
| Giá trị lớn với độ chính xác yêu cầu cao | Thư viện số học nhiều độ chính xác | Chi phí tính toán và lưu trữ cao hơn |

Trong Python, `decimal.Decimal` lưu được giá trị thập phân như `0.1` một cách chính xác khi tạo từ **chuỗi thập phân**:

~~~python
from decimal import Decimal, ROUND_HALF_UP

a = Decimal("0.1")
b = Decimal("0.2")
print(a + b == Decimal("0.3"))        # True

# Tránh tạo Decimal từ một float vốn đã bị làm tròn:
print(Decimal(0.1) == Decimal("0.1")) # False

tien = Decimal("2.675")
print(tien.quantize(
    Decimal("0.01"),
    rounding=ROUND_HALF_UP,
))                                      # 2.68
~~~

`Decimal` không làm mọi phép toán trở nên vô hạn độ chính xác: phép chia thập phân có kết quả lặp vô hạn vẫn cần **ngữ cảnh độ chính xác và làm tròn**. Điều quan trọng là quy tắc thập phân được biểu diễn và kiểm soát rõ ràng.

Ví dụ với các tỷ lệ chính xác theo phân số:

~~~python
from fractions import Fraction

x = Fraction(1, 10)
y = Fraction(2, 10)

print(x + y == Fraction(3, 10))  # True
~~~

Nếu mục tiêu là tính toán tiền theo chính sách doanh nghiệp, người thiết kế còn phải quy định *làm tròn trên từng dòng hay trên tổng*, *kiểu làm tròn* và *thời điểm chuyển đổi đơn vị*. Chọn `Decimal` mà thiếu quy tắc nghiệp vụ chưa bảo đảm kết quả đúng.

### 8.2. Quy tắc làm tròn khi hiển thị

**Giá trị được lưu**, **giá trị hiển thị** và **giá trị được dùng để ra quyết định** có thể khác nhau.

~~~python
x = 0.1 + 0.2

print(x)               # 0.30000000000000004
print(f"{x:.2f}")      # '0.30': chỉ định dạng hiển thị
print(x == 0.3)        # False: giá trị lưu chưa đổi

print(round(2.5))      # 2: hòa chọn số chẵn
print(round(3.5))      # 4
print(round(2.675, 2)) # 2.67 trên binary64 thông dụng
~~~

Hàm `round` của Python dùng quy tắc hòa chọn chẵn trong các trường hợp hòa thực sự; `2.675` không được lưu chính xác ở binary64, nên giá trị mà hàm nhận có thể lệch nhẹ khỏi số thập phân mà người đọc tưởng tượng.

Không dùng thao tác định dạng văn bản như `f"{x:.2f}"` để giả định rằng phép tính sau đó đã chính xác đến hai chữ số. Nếu cần làm tròn cho nghiệp vụ, hãy thực hiện phép làm tròn theo hợp đồng một cách tường minh.

## 9. Giảm sai số trong phép tổng và tính toán số

### 9.1. Cộng dồn bằng float có thể làm thất thoát số nhỏ

~~~python
import math

gia_tri = [1e16, 1.0, -1e16]

print(sum(gia_tri))       # 0.0
print(math.fsum(gia_tri)) # 1.0
~~~

Giá trị toán học của tổng là 1. Nhưng khi cộng theo thứ tự, `1e16 + 1.0` làm tròn về `1e16`, nên thông tin về số 1 bị mất trước khi trừ `1e16`. Hàm `math.fsum` dùng chiến lược cộng chính xác cao hơn cho dãy float hữu hạn, thường cho kết quả đáng tin hơn `sum` khi các số có độ lớn rất khác nhau hoặc có sự triệt tiêu.

### 9.2. Bù sai số bằng thuật toán Kahan

Một kỹ thuật thường được nhắc đến trong phân tích số là **Kahan compensated summation**. Nó giữ thêm một biến bù cho phần sai số bị mất khi cộng:

~~~python
def tong_kahan(values: list[float]) -> float:
    tong = 0.0
    bu = 0.0

    for x in values:
        y = x - bu
        t = tong + y
        bu = (t - tong) - y
        tong = t

    return tong
~~~

Kahan có thể cải thiện độ chính xác trong nhiều tình huống, đặc biệt với việc cộng dồn nhiều giá trị nhỏ. Tuy nhiên, nó không bảo đảm kết quả chính xác cho **mọi thứ tự và mọi dãy**, nhất là khi gặp sự triệt tiêu nghiêm trọng hoặc tràn số. `math.fsum` có thể thuận tiện hơn khi môi trường hỗ trợ.

Thay đổi thứ tự cộng, dùng thuật toán bù sai số, dùng số có độ chính xác cao hơn hoặc tái viết công thức là các **biện pháp khác nhau**. Hiệu quả của từng cách cần đánh giá dựa trên dữ liệu thực tế và mục tiêu sai số.

### 9.3. Tránh thao tác số không ổn định

Một số dấu hiệu cần xem xét lại biểu thức:

- Trừ hai giá trị gần bằng nhau khi cần giữ chính xác phần chênh lệch nhỏ.
- Cộng một số cực nhỏ vào một số cực lớn rồi mong lấy lại số nhỏ.
- Nhân nhiều xác suất rất nhỏ khiến tích bị làm tròn về 0.
- Cộng nhiều số rất lớn khiến tổng tràn trước khi thực hiện bước chia hoặc chuẩn hóa.
- Dùng so sánh bằng chính xác để điều khiển vòng lặp hội tụ.

Ví dụ thay vì chờ `x == target` trong một phương pháp lặp, có thể dùng điều kiện dừng dựa trên **sai số mục tiêu**, **độ thay đổi của nghiệm** hoặc **số vòng lặp tối đa**. Điều kiện dừng còn phải xử lý trường hợp phép tính tạo `NaN`, vô cực hoặc thuật toán không hội tụ.

## 10. Liên hệ với hệ thống, dữ liệu và giao thức

### 10.1. Cơ sở dữ liệu: kiểu cột quyết định độ chính xác

Nhiều hệ quản trị cơ sở dữ liệu phân biệt kiểu **xấp xỉ** như `REAL`/`FLOAT`/`DOUBLE PRECISION` và kiểu **thập phân chính xác** như `DECIMAL`/`NUMERIC`. Chi tiết phụ thuộc từng hệ quản trị.

Ví dụ một thiết kế dữ liệu tiền có thể dùng cột dạng `DECIMAL(18,2)` khi hệ quản trị hỗ trợ và ngữ nghĩa cột phù hợp. Điều này có nghĩa ứng dụng phải quyết định độ chính xác 18 chữ số và 2 chữ số thập phân, đồng thời xác nhận quy tắc làm tròn, quy tắc khi vượt phạm vi và cách driver chuyển đổi giá trị.

Khi cần lọc giá trị `FLOAT` bằng điều kiện `WHERE measured_value = 0.3`, kết quả có thể khác kỳ vọng nếu dữ liệu là kết quả của phép tính xấp xỉ. Nếu bài toán cần so sánh theo dung sai, phải xây dựng tiêu chí theo đơn vị đo và tính đến hiệu năng truy vấn, chỉ mục và trường hợp `NULL`.

### 10.2. Mạng: thống nhất cách biểu diễn khi truyền dữ liệu

JSON có kiểu dữ liệu *number* ở mức cú pháp, nhưng mỗi ngôn ngữ có thể giải mã thành kiểu số khác nhau. Một số bên nhận biểu diễn các số JSON bằng binary64; số nguyên lớn hơn vùng chính xác có thể mất chữ số nếu được chuyển sang `float`.

Đặc tả API cần trả lời:

1. Trường là **số nguyên định danh**, **số đo xấp xỉ** hay **số tiền**?
2. Có giới hạn độ lớn và số chữ số thập phân không?
3. Bên gửi và bên nhận có quy tắc chuyển đổi kiểu đồng nhất không?
4. Có cho phép `NaN` và vô cực không? Trong **JSON chuẩn**, chúng không có literal tương ứng.
5. Nếu làm tròn, bên nào làm tròn, ở bước nào và theo quy tắc nào?

~~~python
import json
import math

# Không cho xuất NaN/Infinity ra dạng JSON không chuẩn:
try:
    json.dumps({"value": math.nan}, allow_nan=False)
except ValueError:
    print("Không thể mã hóa NaN thành số JSON chuẩn")
~~~

Giao thức nhị phân cũng phải quy định số bit, thứ tự byte, quy tắc giải mã và cách xử lý các giá trị đặc biệt. Hai hệ thống cùng sử dụng tên “double” chưa đủ để kết luận toàn bộ cách trao đổi dữ liệu đã được xác định.

### 10.3. Hệ điều hành, CPU và kết quả tái lập

Bộ xử lý có thể có các tối ưu số học khác nhau như thực hiện phép nhân–cộng gộp (*fused multiply-add*, FMA), dùng các lệnh vector hoặc sắp xếp lại thứ tự tính toán trong những chế độ tối ưu nhất định. Phân tán phép tính qua nhiều luồng cũng có thể làm thay đổi thứ tự cộng.

IEEE 754 đưa ra quy tắc nền tảng, nhưng kết quả của **một chương trình phức tạp** không phải lúc nào cũng trùng từng bit giữa các trình biên dịch, cấu hình, thư viện, kiến trúc hoặc mức tối ưu. Nếu cần tái lập kết quả:

- Quy định kiểu số và cách làm tròn.
- Kiểm soát phiên bản thuật toán, thứ tự phép toán và cách gộp tổng.
- Xác định rõ có chấp nhận sai khác nhỏ hay đòi trùng bit.
- Ghi lại dữ liệu đầu vào và cấu hình thực thi khi thử nghiệm.
- Xây dựng kiểm thử phù hợp mức bảo đảm thật sự yêu cầu.

## 11. Quy trình chọn chiến lược số học

Khi một bài toán có phép tính với số thực, có thể đi theo quy trình sau:

1. **Xác định bản chất dữ liệu:** phép đo, tiền tệ, định danh, tỷ lệ hay giá trị toán học?
2. **Chọn miền đầu vào:** cận trên/dưới, có cho phép âm, 0, dữ liệu thiếu, `NaN`, vô cực không?
3. **Xác định sai số cho phép:** sai số tuyệt đối theo đơn vị, sai số tương đối, hay độ chính xác theo đơn vị nhỏ nhất?
4. **Chọn biểu diễn:** số nguyên, thập phân, phân số, binary32/binary64 hoặc số học nhiều độ chính xác.
5. **Kiểm tra thuật toán:** các phép trừ gần nhau, lặp nhiều lần, cộng số chênh lệch lớn, nguy cơ tràn/thiếu độ lớn.
6. **Chọn quy tắc so sánh:** bằng chính xác nếu đó là yêu cầu, hoặc dung sai có cơ sở và xử lý rõ trường hợp gần 0.
7. **Định nghĩa đầu ra:** kiểu, đơn vị, quy tắc làm tròn, số chữ số hiển thị và lỗi khi vượt phạm vi.
8. **Thử ca biên:** số rất lớn, rất nhỏ, số âm, gần 0, các điểm gần ngưỡng quyết định, `NaN` và vô cực.
9. **Đánh giá tính tái lập:** chương trình có cần cùng kết quả trên các hệ thống và thứ tự xử lý khác nhau không?

**Không thể chọn dung sai chỉ vì bài toán sử dụng `float`.** Ví dụ một cảm biến đọc 0,000001 đơn vị có thể chính xác hoặc vô nghĩa tùy đơn vị và thiết bị. Cần kết hợp sai số biểu diễn với sai số phép đo và yêu cầu sử dụng kết quả.

## 12. Bài luyện tập có hướng giải

### Bài 1 — Số biểu diễn chính xác

Trong các số thập phân `0.125`, `0.1`, `0.5` và `0.2`, số nào có biểu diễn nhị phân hữu hạn?

**Hướng giải:** `0.125 = 1/8` và `0.5 = 1/2` có mẫu số là lũy thừa của 2 nên biểu diễn hữu hạn. `0.1 = 1/10` và `0.2 = 1/5` có mẫu sau rút gọn chứa thừa số 5 nên biểu diễn nhị phân vô hạn.

### Bài 2 — Tìm lỗi so sánh

Đoạn mã sau có thể không in ra “đạt ngưỡng” dù phép cộng thập phân mà người đọc mong đợi đúng bằng 0,3:

~~~python
diem = 0.1 + 0.2
if diem == 0.3:
    print("đạt ngưỡng")
~~~

**Yêu cầu:** Đề xuất một phép so sánh gần đúng và giải thích vì sao phải chọn dung sai theo ngữ cảnh.

**Hướng giải:** Có thể dùng `math.isclose(diem, 0.3, rel_tol=..., abs_tol=...)` sau khi xác định yêu cầu độ chính xác. Nếu cần quyết định nghiệp vụ tại một **ngưỡng một chiều** như “phải lớn hơn hoặc bằng”, không tự động thay `>=` bằng `isclose`: cần xác định rõ cách xử lý vùng dung sai quanh ranh giới, vì nó làm thay đổi phân loại.

### Bài 3 — Cộng tổng

Tính theo số học thực:

\[
10^{16}+1-10^{16}=1.
\]

Vì sao `sum([1e16, 1.0, -1e16])` có thể cho `0.0`? Nêu một giải pháp cải thiện.

**Hướng giải:** `1e16+1.0` bị làm tròn về `1e16` vì số 1 nhỏ hơn khoảng cách biểu diễn ở thang đó. Có thể dùng `math.fsum`, thuật toán bù sai số hoặc cấu trúc số chính xác hơn tùy mục tiêu.

### Bài 4 — So sánh gần 0

Vì sao `math.isclose(0.0, 1e-12)` mặc định trả `False`, trong khi `math.isclose(0.0, 1e-12, abs_tol=1e-12)` có thể trả `True`?

**Hướng giải:** `abs_tol` mặc định bằng 0; với một toán hạng bằng 0, ngưỡng sai số tương đối không đủ để coi hai giá trị khác 0 là gần nhau. `abs_tol` bổ sung ngưỡng tuyệt đối quanh 0. Không vì thế mà chọn `1e-12` cho mọi bài toán.

### Bài 5 — Phát hiện NaN

Một bộ lọc kiểm tra:

~~~python
if x == float("nan"):
    print("dữ liệu không hợp lệ")
~~~

Vì sao cách này không hoạt động? Sửa ra sao?

**Hướng giải:** `NaN` không bằng chính nó, nên so sánh `==` không phát hiện `NaN`. Dùng `math.isnan(x)` để phát hiện `NaN`; nếu bài toán chỉ nhận số hữu hạn, dùng `math.isfinite(x)` sau khi xác nhận kiểu dữ liệu phù hợp.

### Bài 6 — Phân biệt số thực với số tiền

Một dịch vụ thanh toán lưu số tiền dưới dạng `float` và so sánh tổng bằng `0.0` sau nhiều phép cộng, trừ.

**Yêu cầu:** Nêu hai rủi ro và một cách đặc tả lại.

**Hướng giải:** Phép tính có thể tích lũy sai số và so sánh bằng chính xác gây quyết định sai; đồng thời làm tròn không đúng thời điểm có thể làm lệch số tiền. Nên quy định đơn vị nhỏ nhất và sử dụng số nguyên hoặc số thập phân với quy tắc làm tròn rõ ràng. Cũng cần xác định miền giá trị và hành vi khi có số tiền âm, tràn kiểu hoặc chuyển đổi tiền tệ.

### Bài 7 — Tính bắc cầu của gần bằng

Cho `a=0`, `b=0.09`, `c=0.18`, và ngưỡng tuyệt đối 0,1. Có phải nếu `a` gần `b` và `b` gần `c` thì `a` gần `c`?

**Hướng giải:** Không. Các chênh lệch lần lượt là `0.09`, `0.09` và `0.18`. Điều này cho thấy không thể tùy tiện dùng so sánh gần đúng làm điều kiện tương đương để nhóm các giá trị trong tập hợp hoặc bảng băm.

## 13. Những lỗi cần tránh

| Lỗi thường gặp | Cách xử lý tốt hơn |
|---|---|
| Nghĩ 0,1 lưu chính xác vì có một chữ số thập phân | Kiểm tra biểu diễn nhị phân, hiểu phân số có mẫu lũy thừa của 2 |
| Dùng `==` để kiểm tra mọi kết quả tính toán | Chọn bằng chính xác hay gần đúng dựa theo hợp đồng |
| Chọn `epsilon=1e-9` cho mọi giá trị | Kết hợp sai số tuyệt đối, tương đối và miền dữ liệu |
| Dùng dung sai cho ID hoặc khóa duy nhất | Dùng biểu diễn nguyên/chính xác cho định danh |
| Dùng `NaN == NaN` để phát hiện dữ liệu lỗi | Dùng `math.isnan`/`math.isfinite` |
| Cho rằng định dạng hiển thị 2 chữ số làm thay đổi số đã lưu | Tách định dạng, tính toán và quy tắc làm tròn |
| Nghĩ `float64` có 15 chữ số sau dấu phẩy | Hiểu 53 bit định trị và số chữ số **có nghĩa** |
| Nghĩ đổi thứ tự cộng luôn giữ nguyên kết quả | Xét làm tròn, triệt tiêu và giải pháp tổng chính xác hơn |
| Chuyển số nguyên ID rất lớn sang `float` | Giữ kiểu số nguyên hoặc truyền dạng chuỗi có ràng buộc |
| Cho rằng `Decimal` tự bảo đảm kết quả đúng tiền tệ | Đặc tả thời điểm và kiểu làm tròn, giới hạn và đơn vị |

## 14. Ghi nhớ cốt lõi

Có bốn câu hỏi nên đặt ra với mọi phép tính số thực:

1. **Biểu diễn:** giá trị toán học có thể được lưu chính xác trong kiểu số đã chọn không?
2. **Tính toán:** những phép toán nào làm tròn, triệt tiêu chữ số hoặc vượt giới hạn?
3. **So sánh:** quyết định cần bằng chính xác, gần theo sai số tuyệt đối hay theo tỷ lệ?
4. **Đặc tả:** độ chính xác cần thiết là gì, tính theo đơn vị nào và hệ thống phải xử lý trường hợp đặc biệt ra sao?

Dấu phẩy động là một công cụ mạnh khi cần biểu diễn miền giá trị rộng và tính toán hiệu quả. Sử dụng đúng công cụ này đòi hỏi hiểu rõ **giới hạn số học hữu hạn** và lựa chọn phép toán, thuật toán, cách so sánh phù hợp với yêu cầu. Đó là nền tảng để viết chương trình có kết quả đáng tin cậy trong thuật toán, hệ điều hành, mạng, cơ sở dữ liệu và các ứng dụng thực tế.
