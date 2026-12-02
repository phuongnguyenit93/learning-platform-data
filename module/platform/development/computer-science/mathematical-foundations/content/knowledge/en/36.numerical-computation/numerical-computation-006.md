# Độ nhạy của bài toán và số điều kiện

Hai chương trình cùng dùng kiểu `double` có thể cho chất lượng kết quả rất khác nhau. Một nguyên nhân nằm ở thuật toán; nguyên nhân khác nằm ngay trong bài toán: một thay đổi nhỏ của đầu vào có thể tạo ra thay đổi lớn của đầu ra.

**Độ nhạy** mô tả phản ứng của kết quả trước nhiễu đầu vào. **Số điều kiện** lượng hóa mức khuếch đại đó theo một cách đo đã chọn. Đây là công cụ để phân biệt một phép tính được thực hiện kém với một bài toán vốn đòi hỏi dữ liệu rất chính xác.

Trong chương **Tính toán số**, hiểu điều kiện bài toán giúp chọn thuật toán, đặt dung sai, quyết định độ chính xác số học và diễn giải số chữ số có thể tin cậy.

## 1. Mô hình đầu vào–đầu ra và ba loại sai số

Viết bài toán dưới dạng:

\[
y=f(x).
\]

`x` có thể là một số, vector, ma trận hoặc một tập tham số. Máy tính thường nhận dữ liệu gần đúng \(\widetilde x=x+\Delta x\), rồi thuật toán tạo ra đầu ra \(\widehat y\).

Cần phân biệt:

- **Sai số đầu vào:** \(\Delta x\), do đo đạc, ước lượng hoặc biểu diễn dữ liệu.
- **Sai số tiến:** \(\widehat y-f(x)\), đo đầu ra lệch khỏi kết quả mục tiêu.
- **Sai số ngược:** mức thay đổi đầu vào cần thiết để giải thích \(\widehat y\) như một kết quả chính xác của bài toán gần đó.

Ví dụ, nếu tồn tại nhiễu nhỏ `δx` sao cho:

\[
\widehat y=f(\widetilde x+\delta x),
\]

thì đầu ra có thể có sai số ngược nhỏ đối với dữ liệu được cung cấp. Tuy nhiên, sai số tiến còn phụ thuộc việc hàm `f` khuếch đại nhiễu như thế nào.

Một quan hệ định hướng thường dùng là:

\[
\text{sai số tiến}
\;\text{có quy mô}\;
\text{độ nhạy bài toán}\times\text{sai số đầu vào hoặc sai số ngược},
\]

khi nhiễu đủ nhỏ và các đại lượng được đo nhất quán. Để biến quan hệ này thành cận cụ thể, cần giả thiết và công thức của từng bài toán.

## 2. Số điều kiện tuyệt đối của hàm một biến

Nếu `f` khả vi tại `x`, với nhiễu nhỏ:

\[
f(x+\Delta x)-f(x)
=f'(x)\Delta x+o(|\Delta x|).
\]

Do đó, số điều kiện tuyệt đối cục bộ là:

\[
\boxed{\kappa_{\mathrm{abs}}(x)=|f'(x)|}.
\]

Nó mô tả tỷ lệ thay đổi đầu ra theo thay đổi tuyệt đối đầu vào trong giới hạn nhiễu tiến về 0.

Ví dụ, với \(f(x)=x^2\):

\[
\kappa_{\mathrm{abs}}(x)=2|x|.
\]

Ở `x = 1000`, nhiễu đầu vào khoảng `0.001` tạo thay đổi đầu ra xấp xỉ `2`. Thay đổi đầu ra có vẻ lớn nếu chỉ nhìn trị tuyệt đối, nhưng còn phải xét đầu ra gốc bằng một triệu.

Số điều kiện tuyệt đối mang đơn vị “đơn vị đầu ra trên đơn vị đầu vào”. Đổi đơn vị đo có thể đổi giá trị số của nó.

## 3. Số điều kiện tương đối

Khi \(x\ne0\), \(f(x)\ne0\), ta so sai số theo tỷ lệ:

\[
\frac{|\Delta x|}{|x|},
\qquad
\frac{|\Delta y|}{|f(x)|}.
\]

Từ xấp xỉ vi phân:

\[
\frac{|\Delta y|}{|f(x)|}
\approx
\left|\frac{x f'(x)}{f(x)}\right|
\frac{|\Delta x|}{|x|}.
\]

Số điều kiện tương đối cục bộ là:

\[
\boxed{
\kappa_{\mathrm{rel}}(x)
=\left|\frac{x f'(x)}{f(x)}\right|
}.
\]

Nếu `κrel` lớn, một nhiễu tương đối nhỏ có thể gây nhiễu tương đối lớn hơn nhiều ở đầu ra. Nếu `κrel` nhỏ hoặc vừa phải, bài toán ít nhạy hơn theo cách đo đó.

### Một số ví dụ

| Hàm và miền xét | \(\kappa_{\mathrm{abs}}\) | \(\kappa_{\mathrm{rel}}\) |
| --- | --- | --- |
| \(x^2\), `x ≠ 0` | \(2|x|\) | `2` |
| \(1/x\), `x ≠ 0` | \(1/|x|^2\) | `1` |
| \(\sqrt x\), `x > 0` | \(1/(2\sqrt x)\) | `1/2` |
| \(e^x\), `x ≠ 0` | \(e^x\) | \(|x|\) |
| \(\log x\), `x > 0`, `x ≠ 1` | \(1/x\) | \(1/|\log x|\) |

Một hàm có thể nhạy theo sai số tuyệt đối nhưng ít nhạy theo sai số tương đối. Chẳng hạn, `1/x` có đạo hàm rất lớn khi `x` gần 0, nhưng số điều kiện tương đối vẫn bằng 1 tại mọi `x ≠ 0`.

Điều đó không có nghĩa việc tính `1/x` luôn thuận lợi trên máy: đầu ra có thể vượt miền biểu diễn. Độ nhạy của bài toán và giới hạn biểu diễn là hai vấn đề khác nhau.

### Khi đầu vào hoặc đầu ra bằng 0

Sai số tương đối thông thường không xác định khi mẫu số bằng 0. Gần một đầu ra bằng 0, một sai số tuyệt đối nhỏ cũng có thể là sai số tương đối lớn.

Không nên sửa bằng cách tùy tiện cộng một hằng số vào mẫu số rồi gọi kết quả là số điều kiện chuẩn. Có thể dùng sai số tuyệt đối, một thang đặc trưng có ý nghĩa vật lý hoặc một thước đo hỗn hợp được định nghĩa rõ.

## 4. Nhiều đầu vào: phải nêu loại nhiễu được phép

Xét:

\[
s=f(a,b)=a+b.
\]

Nếu từng đầu vào chịu nhiễu tương đối không quá `ε`:

\[
|\Delta a|\le\varepsilon|a|,
\qquad
|\Delta b|\le\varepsilon|b|,
\]

thì:

\[
|\Delta s|\le\varepsilon(|a|+|b|).
\]

Với `a + b ≠ 0`, số điều kiện tương đối theo mô hình nhiễu từng thành phần này là:

\[
\boxed{
\kappa=\frac{|a|+|b|}{|a+b|}
}.
\]

Nếu `a`, `b` cùng dấu và khác 0, số điều kiện bằng 1. Nếu chúng gần đối nhau, mẫu số nhỏ và số điều kiện có thể rất lớn.

### Ví dụ phép trừ hai số lớn gần nhau

Cho:

\[
a=100000001,
\qquad b=-100000000,
\qquad s=1.
\]

Ta có:

\[
\kappa=200000001.
\]

Nhiễu tương đối cỡ \(10^{-8}\) ở từng đầu vào có thể tạo thay đổi tuyệt đối cùng cỡ hoặc lớn hơn kết quả `1`. Việc giữ nhiều chữ số sau dấu phẩy ở đầu ra không khôi phục được độ chính xác đã thiếu trong dữ liệu đầu vào.

Tuy nhiên, điều kiện xấu không có nghĩa mọi phép tính cụ thể đều sai. Hai số nguyên trên có thể được biểu diễn chính xác trong binary64 và phép trừ này có thể cho đúng `1`. Số điều kiện nói về **mức nhạy trước nhiễu được phép**, không khẳng định nhiễu nhất định xảy ra ở hướng xấu nhất.

### Dạng tổng quát cho nhiều thành phần

Với hàm vô hướng khả vi `f(x1, ..., xd)` và các nhiễu tương đối từng thành phần bị chặn bởi `ε`, một số điều kiện cục bộ phù hợp là:

\[
\kappa_{\mathrm{comp}}(x)
=\frac{\sum_{i=1}^{d}|x_i\,\partial f/\partial x_i|}{|f(x)|},
\]

khi mẫu số khác 0. Nếu một thành phần `xi = 0` nhưng vẫn có thể chịu nhiễu tuyệt đối, mô hình chỉ dùng sai số tương đối từng thành phần cần được điều chỉnh; nó đang buộc nhiễu ở thành phần đó bằng 0.

Không có một số điều kiện duy nhất tách khỏi cách mô tả nhiễu đầu vào.

## 5. Vector, chuẩn và ma trận Jacobi

Với hàm khả vi:

\[
f:\mathbb R^m\to\mathbb R^n,
\]

ma trận Jacobi \(J_f(x)\) mô tả xấp xỉ tuyến tính:

\[
\Delta y\approx J_f(x)\Delta x.
\]

Sau khi chọn chuẩn cho miền vào và miền ra, số điều kiện tuyệt đối cục bộ theo chuẩn cảm sinh là:

\[
\kappa_{\mathrm{abs}}(x)=\|J_f(x)\|.
\]

Nếu \(x\ne0\), \(f(x)\ne0\), số điều kiện tương đối tương ứng là:

\[
\kappa_{\mathrm{rel}}(x)
=\frac{\|J_f(x)\|\|x\|}{\|f(x)\|}.
\]

Các chuẩn khác nhau thể hiện câu hỏi khác nhau:

- Chuẩn vô cực chú ý thành phần có trị tuyệt đối lớn nhất.
- Chuẩn Euclid đo độ lớn tổng hợp theo hình học.
- Chuẩn có trọng số có thể phản ánh thang đơn vị hoặc độ quan trọng của các thành phần.

Một sai số nhỏ theo chuẩn tổng hợp chưa chắc nhỏ theo tỷ lệ ở mọi thành phần. Ví dụ, vector có một phần tử cỡ một triệu và một phần tử cỡ một phần triệu có thể cần đánh giá theo thành phần để không che mất sai số ở phần tử nhỏ.

## 6. Số điều kiện của hệ tuyến tính

Với hệ khả nghịch:

\[
Ax=b,
\]

số điều kiện ma trận theo chuẩn cảm sinh là:

\[
\boxed{\kappa(A)=\|A\|\|A^{-1}\|}.
\]

Ta luôn có \(\kappa(A)\ge1\). Nếu `A` suy biến, thường quy ước số điều kiện bằng vô cực.

Khi chỉ `b` bị nhiễu:

\[
A(x+\Delta x)=b+\Delta b,
\qquad\Delta x=A^{-1}\Delta b.
\]

Do đó, với các đại lượng tương đối xác định:

\[
\frac{\|\Delta x\|}{\|x\|}
\le\kappa(A)\frac{\|\Delta b\|}{\|b\|}.
\]

Đây là một cận theo trường hợp xấu nhất; vế phải cụ thể và hướng nhiễu có thể tạo sai số nhỏ hơn nhiều.

### Ví dụ khuếch đại nhiễu

Cho:

\[
A=\begin{bmatrix}1&0\\0&10^{-8}\end{bmatrix},
\qquad b=\begin{bmatrix}1\\0\end{bmatrix}.
\]

Nghiệm là \(x=(1,0)^\top\), và \(\kappa_\infty(A)=10^8\). Thay đổi vế phải thành:

\[
b+\Delta b=
\begin{bmatrix}1\\10^{-10}\end{bmatrix}
\]

cho nghiệm:

\[
x+\Delta x=\begin{bmatrix}1\\10^{-2}\end{bmatrix}.
\]

Sai số tương đối đầu vào theo chuẩn vô cực bằng `10^-10`, trong khi sai số nghiệm tương đối bằng `10^-2`. Mức khuếch đại đạt `10^8` trong trường hợp này.

Việc co giãn phương trình có thể làm ma trận nhìn cân đối hơn, nhưng cũng làm thay đổi cách đo nhiễu. Nếu thành phần thứ hai của `b` có nhiễu tuyệt đối thực sự cỡ `10^-10`, đổi đơn vị không làm thông tin đó biến mất.

### Khi cả `A` và `b` bị nhiễu

Đặt:

\[
\varepsilon_A=\frac{\|\Delta A\|}{\|A\|},
\qquad
\varepsilon_b=\frac{\|\Delta b\|}{\|b\|}.
\]

Nếu \(\kappa(A)\varepsilon_A<1\), một cận quen thuộc là:

\[
\frac{\|\Delta x\|}{\|x\|}
\le
\frac{\kappa(A)}{1-\kappa(A)\varepsilon_A}
(\varepsilon_A+\varepsilon_b).
\]

Mẫu số cho thấy xấp xỉ tuyến tính không thể dùng tùy tiện khi nhiễu đủ lớn để đưa hệ đến gần hoặc qua vùng suy biến.

## 7. Cách nhìn hình học và giá trị kỳ dị

Trong chuẩn Euclid:

\[
\kappa_2(A)=\frac{\sigma_{\max}(A)}{\sigma_{\min}(A)},
\]

với `σmax`, `σmin` là giá trị kỳ dị lớn nhất và nhỏ nhất của ma trận khả nghịch.

Một phép biến đổi tuyến tính có thể kéo giãn các hướng khác nhau với tỷ lệ khác nhau. Nếu một hướng bị nén rất mạnh, phép giải ngược phải khuếch đại nhiễu theo hướng đó.

Với ma trận đối xứng xác định dương, có thể dùng tỷ số trị riêng lớn nhất và nhỏ nhất vì chúng cũng là các giá trị kỳ dị. Với ma trận tổng quát, chỉ nhìn tỷ số trị tuyệt đối các trị riêng có thể không phản ánh đúng số điều kiện 2; giá trị kỳ dị mới mô tả mức kéo giãn theo chuẩn Euclid.

Ma trận gần thiếu hạng có giá trị kỳ dị nhỏ. Khi đó, cần cân nhắc liệu dữ liệu có đủ chính xác để phân biệt hướng nhỏ đó hay không, thay vì chỉ yêu cầu bộ giải in thêm chữ số.

## 8. Độ nhạy của nghiệm phương trình

Xét phương trình:

\[
f(x)=0
\]

với nghiệm đơn `x*`, nghĩa là \(f(x^*)=0\), \(f'(x^*)\ne0\). Nếu thay hàm bằng \(f(x)+\delta\), với `δ` nhỏ, nghiệm mới thỏa gần đúng:

\[
f'(x^*)\Delta x+\delta\approx0,
\]

nên:

\[
\Delta x\approx-\frac{\delta}{f'(x^*)}.
\]

Một đồ thị rất phẳng tại nghiệm làm vị trí nghiệm nhạy với nhiễu theo phương thẳng đứng.

Nếu phương trình phụ thuộc tham số `p`:

\[
F(x,p)=0,
\]

và \(F_x\ne0\), đạo hàm hàm ẩn cho:

\[
\frac{dx}{dp}=-\frac{F_p}{F_x}.
\]

Công thức chỉ ra cả biến được nhiễu và loại nhiễu. Không nên lấy `1/|f'(x*)|` làm số điều kiện tương đối chung cho mọi cách nhiễu hệ số hoặc tham số.

### Nghiệm bội có thể nhạy hơn bậc tuyến tính

Với:

\[
x^2=p,
\qquad p\ge0,
\]

nghiệm không âm là \(x=\sqrt p\). Ở `p = 0`, thay `p` bằng `δ > 0` làm nghiệm thay đổi `√δ`, không phải một hằng số hữu hạn nhân `δ` trong giới hạn `δ → 0`.

Khi đạo hàm theo nghiệm bằng 0, mô hình nhạy bậc nhất có thể không dùng được. Một thuật toán tìm nghiệm rất tốt vẫn không loại bỏ được tính nhạy của nghiệm bội đối với nhiễu bài toán.

## 9. Số điều kiện là cục bộ và theo trường hợp xấu nhất

### Cục bộ

Công thức dùng đạo hàm mô tả nhiễu rất nhỏ quanh một điểm. Nếu nhiễu vượt qua điểm kỳ dị, ra khỏi miền hoặc đi đến vùng có đạo hàm thay đổi mạnh, cần đánh giá trên cả lân cận thay vì chỉ tại điểm ban đầu.

Chẳng hạn, tại một `x` gần 0 nhưng khác 0, hàm `1/x` có số điều kiện tương đối bằng 1. Tuy nhiên, một khoảng sai số tuyệt đối của `x` chứa 0 tạo nguy cơ hàm không xác định. Con số cục bộ không thay cho kiểm tra toàn bộ miền bất định.

### Theo trường hợp xấu nhất

Số điều kiện theo chuẩn thường xét hướng nhiễu gây khuếch đại lớn nhất. Nhiễu thực tế có thể bị giới hạn bởi cấu trúc:

- Ma trận phải đối xứng.
- Một số hệ số biết chính xác và không được phép nhiễu.
- Các tham số cùng thay đổi theo một nguồn chung.
- Nhiễu chỉ nằm trong một không gian con.

Nếu cấu trúc này được biết và có cơ sở, có thể dùng phân tích điều kiện có cấu trúc để đánh giá sát hơn. Không được tự bỏ các hướng nhiễu chỉ vì chúng làm kết quả xấu.

### Không phải phân phối xác suất

Số điều kiện không phải khoảng tin cậy. Nó mô tả khuếch đại nhiễu được phép, không cho biết mỗi hướng nhiễu có xác suất bao nhiêu.

Nếu đầu vào có ma trận hiệp phương sai `Σ` đã được mô hình hóa, xấp xỉ truyền phương sai có dạng:

\[
\Sigma_{\mathrm{out}}\approx J_f\Sigma J_f^\top.
\]

Đây là phân tích khác với cận theo trường hợp xấu nhất, và cũng phụ thuộc chất lượng của mô hình nhiễu cùng độ chính xác của xấp xỉ tuyến tính.

## 10. Điều kiện tốt không thay cho thuật toán ổn định

Hai câu hỏi cần được kiểm tra riêng:

1. Bài toán có khuếch đại nhiễu nhỏ thành thay đổi lớn không?
2. Thuật toán có tạo nhiễu tương đương nhỏ hay không?

Một ví dụ về cách tính thiếu ổn định là tính \(e^x-1\) bằng cách lấy `exp(x)` rồi trừ 1 khi `x` rất nhỏ. Kết quả `exp(x)` gần 1 có thể bị làm tròn khiến phép trừ mất thông tin. Hàm chuyên dụng `expm1(x)` được thiết kế để đánh giá biểu thức đó tốt hơn gần 0.

Với `x` nhỏ nhưng khác 0, số điều kiện tương đối của bài toán:

\[
f(x)=e^x-1
\]

là:

\[
\kappa_{\mathrm{rel}}(x)
=\left|\frac{x e^x}{e^x-1}\right|\to1
\quad\text{khi }x\to0.
\]

Bài toán có điều kiện tương đối tốt gần 0, trong khi cách tính trực tiếp có thể kém. Biến đổi thuật toán giải quyết nguồn sai số này; không cần gán mọi mất chữ số cho tính nhạy của bài toán.

Ngược lại, với phép cộng hai đại lượng gần đối nhau đã có sai số đầu vào, thay một thuật toán cộng bằng thuật toán khác không tự khôi phục thông tin bị thiếu.

## 11. Đánh giá kết quả bằng phần dư và sai số ngược

Với hệ tuyến tính, phần dư:

\[
r=b-A\widehat x
\]

cho biết mức không thỏa hệ. Khi `A` khả nghịch, `b ≠ 0`:

\[
\frac{\|\widehat x-x\|}{\|x\|}
\le\kappa(A)\frac{\|r\|}{\|b\|}.
\]

Phần dư nhỏ chỉ chuyển thành bảo đảm sai số nghiệm nhỏ khi số điều kiện không làm cận quá lớn. Với bài toán có ràng buộc hoặc thang đo phức tạp, còn cần chọn cách chuẩn hóa phù hợp.

Trong thực hành, không nhất thiết tạo toàn bộ nghịch đảo để tính `κ(A)`. Có các cách ước lượng số điều kiện từ phân rã và các phép giải hệ. Nếu chỉ cần phát hiện hệ rất nhạy, một ước lượng tốt thường hữu ích hơn tính nghịch đảo đầy đủ.

Với hàm tổng quát, có thể dùng đạo hàm giải tích, vi phân tự động hoặc đánh giá nhiễu có thiết kế. Kiểm tra bằng một vài nhiễu ngẫu nhiên chỉ quan sát vài hướng, chưa bảo đảm đã tìm được hướng xấu nhất.

## 12. Thang đo, độ chính xác và số chữ số đáng tin

Với một thuật toán ổn định, sai số ngược thường có quy mô liên quan đơn vị làm tròn `u`, cùng các hệ số phụ thuộc thuật toán và kích thước bài toán. Vì vậy, tích:

\[
\kappa u
\]

là một chỉ báo hữu ích về khả năng khuếch đại sai số số học.

Nếu `u` cỡ `10^-16` và `κ` cỡ `10^8`, quy mô sai số tương đối có thể đến khoảng `10^-8` theo đánh giá bậc nhất, trước khi xét các hệ số khác. Cách nói “có thể mất khoảng log10(κ) chữ số” là quy tắc kinh nghiệm, không phải định luật chính xác cho mọi dữ liệu và mọi thuật toán.

Nếu `κu` không nhỏ, khó kỳ vọng bảo đảm tốt chỉ từ một phép giải ổn định ở độ chính xác đó. Có thể cần:

- Dữ liệu đầu vào chính xác hơn.
- Độ chính xác tính toán cao hơn.
- Co giãn biến và phương trình có ý nghĩa.
- Một cách đặt bài toán khác hoặc một tiêu chí đầu ra phù hợp hơn.
- Chính quy hóa khi có lý do mô hình để hạn chế các hướng không đáng tin.

Chính quy hóa thay đổi bài toán nhằm đánh đổi giữa độ khớp và độ ổn định; không phải một phép biến đổi tương đương giữ nguyên mọi nghiệm.

Nhân toàn bộ ma trận bởi một hằng số khác 0 không đổi số điều kiện theo chuẩn cảm sinh:

\[
\kappa(\alpha A)=\kappa(A).
\]

Co giãn riêng hàng hoặc cột có thể đổi số điều kiện theo chuẩn, nhưng kết quả cần được diễn giải lại trong đơn vị và mô hình sai số ban đầu.

## 13. Quy trình phân tích độ nhạy cho một bài toán

1. **Xác định dữ liệu và đầu ra:** cái gì được xem là đầu vào, cái gì cần đánh giá chính xác?
2. **Mô tả nhiễu:** tuyệt đối, tương đối, theo chuẩn, theo thành phần hay có cấu trúc?
3. **Kiểm tra miền:** nhiễu có thể đi qua điểm không xác định hoặc làm mất nghiệm duy nhất không?
4. **Tính hoặc ước lượng độ nhạy:** đạo hàm, Jacobi, số điều kiện ma trận hoặc phân tích tham số.
5. **Phân biệt điều kiện và ổn định:** thuật toán có tạo sai số ngược nhỏ hay không?
6. **Kết hợp các đánh giá:** đưa ra cận hoặc quy mô sai số có căn cứ, đồng thời nêu giới hạn cục bộ.
7. **Đối chiếu với nhu cầu sử dụng:** kết quả có đủ chính xác cho quyết định cuối cùng không?

Không nhất thiết cần toàn bộ vector nghiệm chính xác như nhau. Một số bài toán chỉ cần một tổng, dấu, thứ tự hoặc đại lượng dẫn xuất. Đại lượng đầu ra cụ thể có thể có độ nhạy khác độ nhạy của toàn bộ nghiệm, nên cần phân tích đúng thứ thực sự được dùng.

## 14. Bài tập tự kiểm tra

1. Tính số điều kiện tuyệt đối và tương đối của \(f(x)=x^3\) tại `x ≠ 0`. Vì sao kết luận tuyệt đối và tương đối trông khác nhau khi `|x|` lớn?
2. Với \(f(x)=\log x\), giải thích vì sao điều kiện tương đối xấu gần `x = 1`, dù đạo hàm gần bằng 1.
3. Hai số đo `a = 1000.01`, `b = 1000.00` đều có sai số tuyệt đối tối đa `0.02`. Có thể tin dấu của `a - b` không? Hãy lập khoảng giá trị thay vì chỉ nhìn số chữ số hiển thị.
4. Trong ví dụ ma trận đường chéo, thay nhiễu vế phải bằng `(10^-10, 0)`. Mức khuếch đại có còn đạt số điều kiện không? Điều này nói gì về cận trường hợp xấu nhất?
5. Một bộ giải có sai số ngược nhỏ nhưng nghiệm thay đổi mạnh khi sửa dữ liệu đầu vào rất ít. Đâu là dấu hiệu của thuật toán, đâu là dấu hiệu của bài toán?
6. Tại sao đổi đơn vị từ mét sang milimét không tự tạo thêm thông tin chính xác cho dữ liệu đo?
7. Một ước lượng độ nhạy bằng nhiễu nhỏ hoạt động tốt tại một điểm. Vì sao không nên dùng ngay để dự đoán ảnh hưởng của nhiễu lớn đi qua điểm kỳ dị?

Số điều kiện giúp đọc kết quả tính toán trong đúng bối cảnh. Nó trả lời dữ liệu cần chính xác đến mức nào và sai số nhỏ có thể bị khuếch đại ra sao. Kết hợp phân tích điều kiện với thuật toán ổn định mới tạo cơ sở để đánh giá những chữ số đầu ra có thể tin cậy.