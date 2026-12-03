# Cơ số logarit là hằng số nhưng cơ số hàm mũ có thể quyết định khác biệt lớn

Trong phân tích thuật toán, cơ số của logarit và cơ số của hàm mũ có vai trò rất khác nhau. Với các cơ số logarit cố định lớn hơn `1`, đổi cơ số chỉ nhân hàm với một hằng số, nên không làm thay đổi lớp tiệm cận. Ngược lại, với hàm mũ `a^n`, thay đổi cơ số cố định `a` có thể làm tốc độ tăng trưởng thay đổi theo cấp số nhân. Vì vậy, `log₂ n` và `log₁₀ n` cùng thuộc `Θ(log n)`, còn `2^n` và `3^n` không cùng thuộc một lớp `Θ`.

Trong module `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, ta dùng ký pháp tiệm cận để so sánh thời gian và bộ nhớ theo kích thước đầu vào. Phân biệt đúng vai trò của cơ số giúp đọc các biểu thức như `O(log n)`, `O(2^n)` và các hệ thức truy hồi có nhiều nhánh. Bài học này giải thích bằng công thức, giới hạn và ví dụ thuật toán vì sao đổi cơ số logarit thường không quan trọng về bậc tăng trưởng, còn đổi cơ số hàm mũ có thể làm thay đổi mạnh chi phí.

## 1. Đổi cơ số logarit chỉ tạo ra hệ số hằng

Với `a>0`, `a≠1` và `n>0`, logarit cơ số `a` được ký hiệu `logₐ n`. Công thức đổi cơ số cho biết:

\[
\log_a n=\frac{\log_b n}{\log_b a}
=\frac{\ln n}{\ln a},
\]

với `b>0`, `b≠1` và các biểu thức được xác định. Nếu `a` và `b` là những cơ số cố định lớn hơn `1`, thì `1/log_b a` là một hằng số dương không phụ thuộc vào `n`.

Do đó, tồn tại hằng số `c>0` sao cho:

\[
\log_a n=c\log_b n.
\]

Hai hàm chỉ khác nhau một hệ số nhân dương cố định, nên:

\[
\boxed{\log_a n=\Theta(\log_b n)}.
\]

Đặc biệt:

\[
\log_2 n=\Theta(\log_{10}n)=\Theta(\ln n).
\]

Vì vậy, trong phân tích tiệm cận thường viết `Θ(log n)` mà không cần ghi cơ số, miễn là cơ số được hiểu là một hằng số cố định lớn hơn `1`.

### 1.1. Ví dụ đổi cơ số

Ta có:

\[
\log_2 n=\frac{\ln n}{\ln 2},\qquad
\log_{10}n=\frac{\ln n}{\ln 10}.
\]

Suy ra:

\[
\log_2 n=\frac{\ln 10}{\ln 2}\log_{10}n
\approx3.322\log_{10}n.
\]

Hệ số khoảng `3.322` có thể ảnh hưởng đến thời gian thực tế và số vòng lặp cụ thể, nhưng là hằng số khi `n` tăng. Nó không làm thay đổi bậc tiệm cận.

### 1.2. Vì sao điều kiện cơ số phải cố định?

Kết luận trên dựa vào việc `a` và `b` không thay đổi theo `n`. Nếu cơ số là một hàm của kích thước đầu vào, hệ số `1/ln a(n)` cũng có thể thay đổi theo `n`, nên không thể tự động xem nó là hằng số.

Ví dụ, `log_n n = 1` với `n>1`, trong khi `log_2 n` tăng không bị chặn. Hai biểu thức này không cùng lớp `Θ`. Vì vậy, phát biểu “cơ số logarit không quan trọng” chỉ áp dụng cho các cơ số cố định hợp lệ.

## 2. Cơ số hàm mũ ảnh hưởng trực tiếp đến tốc độ tăng trưởng

Xét hàm mũ `f(n)=a^n`, trong đó `a>1` là hằng số. Khi thay cơ số `a` bằng một hằng số khác `b>1`, ta nhận được hàm `b^n`.

Tỷ số của hai hàm là:

\[
\frac{b^n}{a^n}=\left(\frac ba\right)^n.
\]

Có ba trường hợp:

- Nếu `b>a`, thì `b/a>1`, do đó `(b/a)^n` tăng không bị chặn. Hàm `b^n` tăng nhanh hơn `a^n`.
- Nếu `b<a`, thì `0<b/a<1`, do đó `(b/a)^n→0`. Hàm `b^n` tăng chậm hơn `a^n`.
- Nếu `b=a`, hai hàm bằng nhau.

Với `1<a<b` là hai cơ số cố định:

\[
a^n=o(b^n),\qquad a^n\notin\Theta(b^n).
\]

Do đó, khác với logarit, thay đổi cơ số của hàm mũ không chỉ tạo ra một hệ số nhân cố định.

### 2.1. Ví dụ: `2^n` và `3^n`

Tỷ số là:

\[
\frac{3^n}{2^n}=\left(\frac32\right)^n.
\]

Một vài giá trị minh họa:

| `n` | `2^n` | `3^n` | Tỷ số `3^n/2^n` |
|---:|---:|---:|---:|
| 5 | 32 | 243 | 7,59 |
| 10 | 1.024 | 59.049 | 57,67 |
| 20 | 1.048.576 | 3.486.784.401 | 3.325,26 |
| 30 | 1.073.741.824 | 205.891.132.094.649 | khoảng 191.751,06 |

Tỷ số tăng theo `n`, nên không thể tìm một hằng số `c` cố định để chặn `3^n` bởi `c·2^n` cho mọi `n` đủ lớn. Hai hàm không cùng lớp `Θ`.

### 2.2. Tăng cơ số một lượng nhỏ vẫn có thể tạo khác biệt lớn

Với bất kỳ `a>1` và hằng số `d>0`:

\[
(a+d)^n=a^n\left(1+\frac da\right)^n.
\]

Thừa số thứ hai tăng theo hàm mũ. Vì vậy, dù hai cơ số gần nhau, tỷ số giữa hai hàm vẫn tăng không giới hạn khi `n` tăng.

Ví dụ, `2^n` và `2.1^n` có cơ số chỉ chênh nhau `0.1`, nhưng:

\[
\frac{2.1^n}{2^n}=1.05^n\to\infty.
\]

Khoảng cách giữa chúng có thể nhỏ ở kích thước đầu vào thấp, nhưng ngày càng lớn khi quy mô tăng.

## 3. So sánh bằng giới hạn tỷ số

Một cách thuận tiện để so sánh hai hàm dương là xét giới hạn tỷ số:

\[
L=\lim_{n\to\infty}\frac{f(n)}{g(n)}.
\]

Trong những trường hợp giới hạn tồn tại:

| Kết quả | Kết luận |
|---|---|
| `0<L<∞` | `f(n)=Θ(g(n))` |
| `L=0` | `f(n)=o(g(n))`; `f` tăng chậm hơn `g` |
| `L=∞` | `g(n)=o(f(n))`; `f` tăng nhanh hơn `g` |

Áp dụng cho logarit cơ số cố định `a,b>1`:

\[
\lim_{n\to\infty}\frac{\log_a n}{\log_b n}
=\frac{\ln b}{\ln a},
\]

là một hằng số dương hữu hạn. Do đó hai hàm cùng thuộc `Θ(log n)`.

Áp dụng cho hàm mũ với `1<a<b`:

\[
\lim_{n\to\infty}\frac{a^n}{b^n}
=\lim_{n\to\infty}\left(\frac ab\right)^n=0.
\]

Do đó `a^n=o(b^n)`. Phép so sánh tỷ số cho thấy rõ khác biệt giữa đổi cơ số logarit và đổi cơ số hàm mũ.

## 4. Hàm mũ với cơ số cố định lớn hơn mọi đa thức

Một kết quả quan trọng trong phân tích thuật toán là với mọi hằng số `a>1` và mọi `k>0`:

\[
n^k=o(a^n).
\]

Điều này có nghĩa hàm mũ cơ số cố định lớn hơn `1` cuối cùng tăng nhanh hơn mọi đa thức có bậc cố định.

### 4.1. Chứng minh bằng logarit của tỷ số

Xét tỷ số:

\[
\frac{n^k}{a^n}.
\]

Lấy logarit tự nhiên:

\[
\ln\left(\frac{n^k}{a^n}\right)
=k\ln n-n\ln a.
\]

Vì `a>1`, nên `ln a>0`. Khi `n` tăng, số hạng `n ln a` tăng tuyến tính theo `n`, còn `ln n` tăng chậm hơn nhiều. Do đó:

\[
k\ln n-n\ln a\to-\infty.
\]

Suy ra tỷ số ban đầu tiến về `0`, tức `n^k=o(a^n)`.

### 4.2. Hệ quả trong phân tích thuật toán

Với `n` đủ lớn, thứ tự tăng trưởng thường gặp là:

\[
1\prec\log n\prec n^k\prec a^n\prec n!,
\]

với `k>0`, `a>1` là các hằng số và `\prec` biểu thị hàm bên trái là `o` của hàm bên phải. Thứ tự này giải thích vì sao thuật toán có thời gian đa thức thường có khả năng xử lý quy mô lớn hơn thuật toán vét cạn có thời gian mũ, dù hằng số và kích thước thực tế vẫn cần được xem xét.

## 5. Liên hệ giữa cơ số hàm mũ và kích thước bài toán

Một điểm dễ nhầm là cùng một cơ số nhưng thay đổi hệ số của số mũ cũng có thể tạo ra cơ số hiệu dụng khác.

Với `a>1` và hằng số `c>0`:

\[
a^{cn}=(a^c)^n.
\]

Ví dụ:

\[
2^{2n}=4^n,\qquad 2^{n/2}=(\sqrt2)^n.
\]

Do đó, `2^{2n}` tăng nhanh hơn `2^n` theo một tỷ số `2^n`, còn `2^{n/2}` tăng chậm hơn `2^n` theo tỷ số `(1/√2)^n`.

Khi so sánh `a^{cn}` và `b^{dn}`, hãy đưa về cơ số hiệu dụng:

\[
a^{cn}=(a^c)^n,\qquad b^{dn}=(b^d)^n.
\]

Tốc độ tăng trưởng được quyết định bởi hai cơ số hiệu dụng `a^c` và `b^d`.

## 6. Khi số mũ là logarit: hàm mũ có thể trở thành đa thức

Không phải mọi biểu thức có dạng lũy thừa đều là hàm mũ theo `n`. Nếu số mũ là `log n`, ta có thể nhận được một hàm đa thức.

Với `a>1` và cơ số logarit `b>1`:

\[
a^{\log_b n}=n^{\log_b a}.
\]

Đẳng thức này được suy ra bằng cách đặt `x=log_b n`, nên `n=b^x`; khi đó `a^x=(b^x)^{log_b a}`.

Ví dụ:

\[
2^{\log_2 n}=n,
\]

nhưng:

\[
3^{\log_2 n}=n^{\log_2 3}\approx n^{1.585}.
\]

Thay cơ số `2` thành `3` trong biểu thức có số mũ `log₂ n` làm thay đổi bậc đa thức. Đây là một ví dụ khác cho thấy cơ số của hàm mũ có thể ảnh hưởng đáng kể, ngay cả khi biểu thức sau biến đổi không còn là hàm mũ theo `n`.

## 7. Ứng dụng: số nhánh trong cây tìm kiếm và vét cạn

Nhiều thuật toán vét cạn có thể được mô hình hóa bằng cây tìm kiếm. Nếu mỗi trạng thái tạo ra `b` nhánh và độ sâu là `n`, số nút ở mức `i` có thể là `b^i`. Tổng số nút trong cây đầy đủ là:

\[
1+b+b^2+\cdots+b^n
=\frac{b^{n+1}-1}{b-1},\qquad b>1.
\]

Tổng này thuộc `Θ(b^n)`. Vì vậy, số lựa chọn ở mỗi bước có thể quyết định rất lớn đến chi phí vét cạn.

### 7.1. Liệt kê chuỗi nhị phân và chuỗi tam phân

Một chuỗi độ dài `n`:

- Nếu mỗi vị trí có hai lựa chọn, số chuỗi là `2^n`.
- Nếu mỗi vị trí có ba lựa chọn, số chuỗi là `3^n`.

Tỷ số số chuỗi là:

\[
\frac{3^n}{2^n}=\left(\frac32\right)^n.
\]

Nếu một thuật toán phải duyệt tất cả chuỗi để kiểm tra từng ứng viên với chi phí `Θ(1)` mỗi ứng viên, thời gian tương ứng là `Θ(2^n)` hoặc `Θ(3^n)`. Sự thay đổi từ hai lựa chọn sang ba lựa chọn ở mỗi vị trí làm số ứng viên tăng theo cấp số nhân.

### 7.2. Bài toán có `b` lựa chọn tại mỗi bước

Trong một thuật toán quay lui, nếu mỗi bước có tối đa `b≥2` lựa chọn và độ sâu tìm kiếm là `d`, cận thô cho số nút có thể là `O(b^d)`. Nếu mọi nút ở các mức đều được mở rộng và có đúng `b` nhánh cho đến độ sâu `d`, số nút là `Θ(b^d)`.

Giảm số nhánh từ `b` xuống `b-1` có thể cải thiện rất mạnh khi `d` lớn. Những kỹ thuật như cắt tỉa, ràng buộc miền giá trị, chọn nhánh tốt và phát hiện trạng thái lặp có thể giảm số nhánh thực sự được duyệt. Phân tích phải dựa trên cây tìm kiếm thực tế hoặc một cận được chứng minh, không chỉ dựa trên số nhánh tối đa trên giấy.

## 8. Khi cơ số không còn là hằng số

Các kết luận về `a^n` ở trên giả sử `a>1` là hằng số. Nếu cơ số thay đổi theo `n`, cần phân tích lại biểu thức.

Một cách viết tổng quát là:

\[
a(n)^n=\exp\big(n\ln a(n)\big),
\]

khi `a(n)>0`. Tốc độ tăng trưởng phụ thuộc vào `n ln a(n)`, không chỉ vào ký hiệu `a^n`.

Ví dụ:

\[
\left(1+\frac1n\right)^n\to e.
\]

Biểu thức này hội tụ đến một hằng số, nên thuộc `Θ(1)`, dù có dạng lũy thừa với số mũ `n`. Cơ số của nó tiến về `1`, vì thế không thể áp dụng kết luận dành cho cơ số cố định lớn hơn `1`.

Ngược lại, `n^n` có cơ số phụ thuộc vào `n` và tăng nhanh hơn mọi hàm `a^n` với `a>1` cố định, vì với `n>a` ta có `n^n>a^n`. Đây là một tốc độ tăng trưởng mạnh hơn hàm mũ cơ số hằng.

Khi gặp cơ số biến thiên, hãy viết lại bằng hàm mũ tự nhiên `exp(n ln a(n))`, rồi phân tích biểu thức trong số mũ.

## 9. Bảng so sánh và cách đọc nhanh

| Hai biểu thức | Quan hệ tiệm cận | Lý do |
|---|---|---|
| `log₂ n` và `log₁₀ n` | Cùng `Θ(log n)` | Khác nhau bởi hệ số hằng `ln 10/ln 2` |
| `2^n` và `3^n` | `2^n=o(3^n)` | Tỷ số `(2/3)^n→0` |
| `2^n` và `4^n` | `2^n=o(4^n)` | Tỷ số `(1/2)^n→0` |
| `2^n` và `2^{2n}` | `2^n=o(2^{2n})` | `2^{2n}=4^n` |
| `n^5` và `2^n` | `n^5=o(2^n)` | Hàm mũ cơ số cố định lớn hơn đa thức |
| `2^{log₂ n}` và `3^{log₂ n}` | `n=o(n^{log₂3})` | Cơ số mũ trở thành số mũ của đa thức |
| `(1+1/n)^n` và `1` | Cùng `Θ(1)` | Cơ số tiến về `1`, biểu thức hội tụ đến `e` |

## 10. Quy trình so sánh cơ số trong biểu thức thuật toán

Khi gặp hai biểu thức có logarit hoặc hàm mũ, có thể thực hiện các bước sau:

1. **Xác định cơ số có cố định không:** Ghi rõ cơ số là hằng số hay phụ thuộc vào `n`.
2. **Với logarit:** Dùng công thức đổi cơ số; nếu các cơ số là hằng số lớn hơn `1`, hấp thụ hệ số đổi cơ số vào hằng số tiệm cận.
3. **Với hàm mũ:** Xét tỷ số `b^n/a^n=(b/a)^n` để xác định cơ số nào lớn hơn.
4. **Nếu số mũ có hệ số:** Đưa về cơ số hiệu dụng, chẳng hạn `a^{cn}=(a^c)^n`.
5. **Nếu số mũ là logarit:** Dùng `a^{log_b n}=n^{log_b a}` để đưa về dạng đa thức.
6. **Nếu cơ số phụ thuộc vào kích thước:** Viết lại thành `exp(n ln a(n))` và phân tích riêng.
7. **Gắn kết quả với thuật toán:** Xác định biểu thức đếm số ứng viên, số nhánh, số trạng thái hoặc số thao tác nào.

## 11. Những nhầm lẫn thường gặp

- **Cho rằng cơ số logarit và cơ số hàm mũ đều có thể bỏ qua:** Chỉ cơ số logarit cố định mới tạo ra khác biệt là một hệ số nhân hằng.
- **Kết luận `2^n=Θ(3^n)`:** Tỷ số giữa chúng không bị chặn bởi hằng số.
- **Quên điều kiện `a>1`:** Với `a=1`, `a^n=1`; với `0<a<1`, hàm giảm về `0`.
- **Coi cơ số gần nhau là cùng bậc:** Bất kỳ hai cơ số hằng khác nhau lớn hơn `1` đều tạo ra tỷ số tăng hoặc giảm theo hàm mũ.
- **Bỏ qua hệ số trong số mũ:** `2^{2n}` tương đương `4^n`, không phải cùng `Θ` với `2^n`.
- **Nhầm `a^{log n}` với `a^n`:** Số mũ logarit có thể biến biểu thức thành đa thức.
- **Áp dụng quy tắc cơ số hằng cho cơ số biến thiên:** Cần phân tích riêng nếu cơ số phụ thuộc vào `n`.
- **Dùng cận cây tìm kiếm mà không kiểm tra số nhánh thực tế:** Cắt tỉa và ràng buộc có thể làm giảm số nút được duyệt.

## 12. Kết luận

Với cơ số logarit cố định lớn hơn `1`, công thức đổi cơ số chỉ tạo ra một hệ số nhân hằng số, nên các logarit thuộc cùng lớp `Θ(log n)`. Với hàm mũ `a^n`, cơ số cố định quyết định tốc độ tăng trưởng: nếu `1<a<b` thì `a^n=o(b^n)`, vì tỷ số `(a/b)^n` tiến về `0`. Do đó, thay đổi cơ số hàm mũ có thể làm số ứng viên hoặc số nhánh của thuật toán tăng rất nhanh.

Khi phân tích thuật toán, hãy kiểm tra cơ số có cố định hay không, đưa các biểu thức về dạng thuận tiện và so sánh tỷ số trước khi kết luận. Phân biệt này giúp đánh giá đúng chi phí của thuật toán logarit, đa thức, vét cạn và các thuật toán có cây tìm kiếm với nhiều lựa chọn ở mỗi bước.
