# Kiểm tra nghiệm bằng thay ngược và đối chiếu các giá trị nhỏ

Sau khi giải một hệ thức truy hồi, ta thường thu được một công thức ứng viên cho thời gian chạy hoặc bộ nhớ của thuật toán. Công thức đó có thể đúng chính xác, chỉ đúng đến bậc tiệm cận, hoặc sai vì bỏ sót điều kiện cơ sở, hệ số hay cách chia nguyên. Vì vậy, cần kiểm tra nghiệm trước khi dùng nó để kết luận về độ phức tạp.

Hai công cụ bổ trợ cho nhau là **thay ngược vào hệ thức truy hồi** và **đối chiếu các giá trị nhỏ**. Thay ngược kiểm tra xem công thức có thỏa phương trình hay bất đẳng thức đã cho không. Tính các giá trị nhỏ giúp phát hiện lỗi đại số, sai điều kiện cơ sở và lỗi lệch một đơn vị. Tuy nhiên, một số hữu hạn giá trị khớp nhau chưa đủ để chứng minh công thức đúng với mọi kích thước đầu vào.

## 1. Hệ thức truy hồi và nghiệm ứng viên

Một hệ thức truy hồi mô tả đại lượng ở kích thước \(n\) thông qua các kích thước nhỏ hơn. Ví dụ:

\[
T(n)=T(n-1)+2n-1,\qquad T(0)=0
\]

Hệ thức cho biết để xử lý bài toán kích thước \(n\), thuật toán thực hiện công việc của bài toán kích thước \(n-1\), rồi thêm \(2n-1\) đơn vị công việc. Điều kiện \(T(0)=0\) xác định điểm bắt đầu.

Một ví dụ chia để trị:

\[
T(n)=2T(n/2)+n,\qquad T(1)=1
\]

Ở đây, một bài toán kích thước \(n\) tạo hai bài toán con kích thước \(n/2\), rồi thực hiện thêm \(n\) đơn vị công việc. Để dùng dạng này trực tiếp, ta thường giả sử \(n\) là lũy thừa của 2; nếu kích thước bất kỳ, phải xử lý sàn, trần hoặc quy ước chia cụ thể.

Khi giải truy hồi, ta có thể tìm được một công thức ứng viên \(F(n)\). Việc cần làm là xác định phát biểu muốn chứng minh:

- **Nghiệm chính xác:** \(T(n)=F(n)\) với mọi \(n\) thuộc miền xác định.
- **Cận trên:** \(T(n)\leq F(n)\) từ một ngưỡng trở đi, hoặc \(T(n)=O(F(n))\).
- **Cận dưới:** \(T(n)\geq F(n)\) từ một ngưỡng trở đi, hoặc \(T(n)=\Omega(F(n))\).
- **Cận chặt:** tồn tại hai hằng số dương sao cho \(T(n)=\Theta(F(n))\).

Các phát biểu này khác nhau. Một công thức có thể đúng về bậc tiệm cận nhưng không phải nghiệm chính xác của truy hồi.

## 2. Quy trình kiểm tra một nghiệm ứng viên

Giả sử ta đoán nghiệm là \(T(n)=F(n)\). Hãy kiểm tra theo trình tự sau.

**Bước 1 — Xác định miền và quy ước.** Ghi rõ \(n\) là số nguyên dương hay không âm, có phải lũy thừa của 2 không, và truy hồi dùng \(n/2\), \(\lfloor n/2\rfloor\) hay \(\lceil n/2\rceil\).

**Bước 2 — Kiểm tra điều kiện cơ sở.** Thay từng giá trị cơ sở vào công thức ứng viên. Nếu không khớp, công thức không thể là nghiệm chính xác trên miền đó. Với cận tiệm cận, cần xác định ngưỡng bắt đầu áp dụng và kiểm tra các giá trị cơ sở của phép quy nạp.

**Bước 3 — Thay vào vế phải của truy hồi.** Thay \(T(n_i)\) bằng \(F(n_i)\), giữ nguyên các hạng công việc cục bộ, rồi rút gọn.

**Bước 4 — So sánh với vế trái.** Nếu muốn nghiệm chính xác, kết quả phải bằng \(F(n)\). Nếu muốn chứng minh cận trên hoặc cận dưới, cần thu được bất đẳng thức đúng chiều.

**Bước 5 — Kiểm tra mọi điều kiện phụ.** Chú ý hệ số, số hạng hằng, miền \(n\), sàn/trần, trường hợp lẻ/chẵn và giả định về kích thước bài toán con.

**Bước 6 — Hoàn tất lập luận bằng quy nạp.** Nếu đẳng thức hoặc bất đẳng thức đúng với trường hợp cơ sở và bước thay ngược bảo toàn nó, ta có thể kết luận cho mọi \(n\) trong miền bằng quy nạp.

**Bước 7 — Đối chiếu vài giá trị nhỏ.** Tính trực tiếp từ truy hồi và so sánh với công thức. Đây là bước kiểm tra nhanh giúp tìm lỗi, không thay thế chứng minh quy nạp.

## 3. Ví dụ 1: truy hồi giảm một đơn vị

Xét:

\[
T(n)=T(n-1)+2n-1,\qquad T(0)=0
\]

Ta đoán nghiệm:

\[
F(n)=n^2
\]

### Thay ngược

Thay \(F(n-1)=(n-1)^2\) vào vế phải:

\[
\begin{aligned}
F(n-1)+2n-1
&=(n-1)^2+2n-1\\
&=n^2-2n+1+2n-1\\
&=n^2\\
&=F(n)
\end{aligned}
\]

Công thức ứng viên thỏa truy hồi.

### Kiểm tra điều kiện cơ sở

\[
F(0)=0^2=0=T(0)
\]

Điều kiện cơ sở cũng đúng.

### Đối chiếu các giá trị nhỏ

| \(n\) | Tính trực tiếp từ truy hồi | Công thức \(F(n)=n^2\) |
|---:|---:|---:|
| 0 | 0 | 0 |
| 1 | \(0+1=1\) | 1 |
| 2 | \(1+3=4\) | 4 |
| 3 | \(4+5=9\) | 9 |
| 4 | \(9+7=16\) | 16 |
| 5 | \(16+9=25\) | 25 |

Các giá trị khớp nhau. Kết hợp với bước thay ngược và điều kiện cơ sở, ta chứng minh được bằng quy nạp:

\[
\boxed{T(n)=n^2}
\]

Vì vậy, nếu truy hồi mô tả chính xác số thao tác của thuật toán, thời gian chạy là \(\Theta(n^2)\).

## 4. Ví dụ 2: truy hồi chia đôi với công việc tuyến tính

Xét:

\[
T(n)=2T(n/2)+n,\qquad T(1)=1
\]

Giả sử \(n=2^m\). Ta thử công thức:

\[
F(n)=n\log_2 n+n
\]

### Thay ngược

Ta có:

\[
\begin{aligned}
2F(n/2)+n
&=2\left(\frac n2\log_2\frac n2+\frac n2\right)+n\\
&=n(\log_2 n-1)+n+n\\
&=n\log_2 n+n\\
&=F(n)
\end{aligned}
\]

Bước thay ngược cho thấy công thức thỏa truy hồi khi \(n\geq2\) và \(n\) là lũy thừa của 2.

### Kiểm tra điều kiện cơ sở

\[
F(1)=1\cdot\log_2 1+1=1=T(1)
\]

Điều kiện cơ sở đúng. Do đó, theo quy nạp trên \(m=\log_2 n\):

\[
\boxed{T(n)=n\log_2 n+n}
\]

### Đối chiếu các giá trị nhỏ

| \(n\) | \(T(n)=2T(n/2)+n\) | \(F(n)=n\log_2 n+n\) |
|---:|---:|---:|
| 1 | 1 | 1 |
| 2 | \(2(1)+2=4\) | 4 |
| 4 | \(2(4)+4=12\) | 12 |
| 8 | \(2(12)+8=32\) | 32 |
| 16 | \(2(32)+16=80\) | 80 |

Nghiệm chính xác có thêm số hạng \(n\), nhưng:

\[
n\log_2 n+n=\Theta(n\log n)
\]

nên kết luận tiệm cận là \(T(n)=\Theta(n\log n)\).

### Vì sao chỉ đoán \(n\log n\) chưa đủ cho nghiệm chính xác?

Thử \(G(n)=n\log_2 n\):

\[
\begin{aligned}
2G(n/2)+n
&=2\left(\frac n2\log_2\frac n2\right)+n\\
&=n(\log_2 n-1)+n\\
&=n\log_2 n\\
&=G(n)
\end{aligned}
\]

Biểu thức này cũng thỏa bước truy hồi, nhưng:

\[
G(1)=1\cdot\log_2 1=0\neq T(1)=1
\]

Vì thế \(G(n)\) không phải nghiệm chính xác của truy hồi đã cho. Tuy nhiên, với \(n\geq2\), \(G(n)\) vẫn có cùng bậc tiệm cận với nghiệm thật. Đây là ví dụ cho thấy thay ngược mà quên kiểm tra điều kiện cơ sở có thể dẫn đến một kết luận quá mạnh.

## 5. Ví dụ 3: truy hồi giảm một nửa có phép chia nguyên

Xét truy hồi trên số nguyên:

\[
T(n)=T(\lfloor n/2\rfloor)+1,\quad n>1
\]

với:

\[
T(1)=1
\]

Một nghiệm ứng viên là:

\[
F(n)=\lfloor\log_2 n\rfloor+1
\]

Ta cần giữ dấu sàn trong suốt quá trình kiểm tra, vì kích thước bài toán con là số nguyên.

Với \(n>1\), đặt \(m=\lfloor n/2\rfloor\). Ta có tính chất:

\[
\lfloor\log_2\lfloor n/2\rfloor\rfloor
=
\lfloor\log_2 n\rfloor-1
\]

Để thấy đẳng thức này, đặt \(q=\lfloor\log_2 n\rfloor\). Khi đó \(2^q\leq n<2^{q+1}\). Chia cho 2 và dùng việc \(2^{q-1}\) là số nguyên, ta được \(2^{q-1}\leq\lfloor n/2\rfloor<2^q\). Vì vậy logarit cơ số 2 của \(\lfloor n/2\rfloor\) có phần nguyên là \(q-1\).

Do đó:

\[
\begin{aligned}
F(\lfloor n/2\rfloor)+1
&=\lfloor\log_2\lfloor n/2\rfloor\rfloor+1+1\\
&=\lfloor\log_2 n\rfloor+1\\
&=F(n)
\end{aligned}
\]

Điều kiện cơ sở:

\[
F(1)=\lfloor\log_2 1\rfloor+1=1
\]

nên khớp với \(T(1)=1\).

Một vài giá trị đầu:

| \(n\) | \(\lfloor n/2\rfloor\) | \(T(n)\) | \(\lfloor\log_2 n\rfloor+1\) |
|---:|---:|---:|---:|
| 1 | — | 1 | 1 |
| 2 | 1 | 2 | 2 |
| 3 | 1 | 2 | 2 |
| 4 | 2 | 3 | 3 |
| 5 | 2 | 3 | 3 |
| 6 | 3 | 3 | 3 |
| 7 | 3 | 3 | 3 |
| 8 | 4 | 4 | 4 |

Vì vậy:

\[
T(n)=\lfloor\log_2 n\rfloor+1=\Theta(\log n)
\]

Nếu thay \(\lfloor n/2\rfloor\) bằng \(n/2\) mà không nêu quy ước miền, ta có thể bỏ qua các trường hợp lẻ hoặc tạo ra biểu thức không còn là số nguyên. Với truy hồi trên kích thước nguyên, sàn và trần cần được xử lý rõ.

## 6. Đối chiếu giá trị nhỏ giúp phát hiện những lỗi nào?

Tính vài giá trị đầu thường nhanh hơn việc đọc lại toàn bộ phép biến đổi. Nó đặc biệt hữu ích để phát hiện:

**Sai điều kiện cơ sở.** Công thức có thể thỏa phương trình với \(n\) lớn nhưng không khớp giá trị tại \(n=0\), \(n=1\) hoặc một ngưỡng khác.

**Sai hằng số cộng.** Hai công thức có cùng bậc tiệm cận nhưng khác giá trị chính xác. Ví dụ, \(n\log n\) và \(n\log n+n\) cùng thuộc \(\Theta(n\log n)\), nhưng chỉ một công thức khớp nghiệm chính xác ở ví dụ trên.

**Sai hệ số.** Một lỗi khi nhân số lời gọi con hoặc khi cộng công việc ở mỗi mức có thể làm hệ số của nghiệm sai.

**Lệch một đơn vị.** Truy hồi dùng \(T(n-1)\), \(T(n/2)\), \(\lfloor n/2\rfloor\) hoặc \(\lceil n/2\rceil\) có thể tạo ra các dãy giá trị khác nhau ở đầu miền.

**Quên trường hợp đặc biệt.** Thuật toán có thể có ngưỡng chuyển cách xử lý, trường hợp mảng rỗng, kích thước lẻ hoặc kích thước không phải lũy thừa của 2.

**Nhầm nghiệm chính xác với cận tiệm cận.** Bảng giá trị có thể cho thấy công thức chỉ khớp sau một ngưỡng, hoặc chỉ cùng bậc chứ không bằng nhau.

Nên chọn các giá trị nhỏ có ý nghĩa: mọi trường hợp cơ sở, giá trị ngay trên ngưỡng cơ sở, số chẵn và lẻ, lũy thừa của 2 và giá trị nằm giữa hai lũy thừa liên tiếp.

## 7. Vì sao một số hữu hạn giá trị không phải là chứng minh?

Giả sử một công thức khớp với truy hồi tại \(n=1,2,\ldots,100\). Điều đó chỉ xác nhận 100 trường hợp đã kiểm tra. Có thể tồn tại một hàm khác khớp ở cả 100 giá trị đó nhưng khác từ \(n=101\) trở đi.

Ví dụ, hai biểu thức:

\[
F(n)=n^2
\]

và:

\[
G(n)=n^2+\prod_{j=1}^{100}(n-j)
\]

có cùng giá trị tại mọi số nguyên \(n=1,2,\ldots,100\), vì tích trong \(G(n)\) bằng 0 tại những điểm đó. Nhưng từ \(n=101\), hai biểu thức khác nhau.

Ví dụ này cho thấy khớp nhiều giá trị đầu không tự suy ra đẳng thức cho mọi \(n\). Muốn chứng minh nghiệm, cần dùng cấu trúc truy hồi và lập luận quy nạp hoặc một phương pháp chứng minh tương đương.

Đối chiếu số nhỏ vẫn rất hữu ích: nó là công cụ kiểm tra lỗi và xác nhận cách hiểu truy hồi trước khi chứng minh. Vai trò của nó giống một phép thử chẩn đoán, không phải bằng chứng phổ quát.

## 8. Kiểm tra cận tiệm cận bằng thay ngược và quy nạp

Không phải lúc nào ta cũng cần tìm nghiệm chính xác. Trong phân tích thuật toán, mục tiêu thường là chứng minh \(T(n)=O(F(n))\), \(T(n)=\Omega(F(n))\) hoặc \(T(n)=\Theta(F(n))\).

Xét lại:

\[
T(n)=2T(n/2)+n,\qquad T(1)=1
\]

Ta muốn chứng minh:

\[
T(n)=O(n\log_2 n)
\]

với \(n\) là lũy thừa của 2.

Giả sử với kích thước nhỏ hơn \(n\), ta có:

\[
T(n/2)\leq c\frac n2\log_2(n/2)
\]

Thay vào truy hồi:

\[
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&\leq 2c\frac n2\log_2(n/2)+n\\
&=cn(\log_2 n-1)+n\\
&=cn\log_2 n-(c-1)n
\end{aligned}
\]

Nếu \(c\geq1\), ta suy ra:

\[
T(n)\leq cn\log_2 n
\]

Chọn \(c\) đủ lớn để bất đẳng thức đúng tại trường hợp cơ sở, chẳng hạn \(n=2\). Ta có \(T(2)=4\), nên chọn \(c\geq2\) là đủ cho bước cơ sở đó. Bước quy nạp đã chứng minh cận trên được bảo toàn.

Tương tự, có thể chứng minh cận dưới bằng cách giả sử:

\[
T(n/2)\geq c\frac n2\log_2(n/2)
\]

Khi đó:

\[
\begin{aligned}
T(n)
&\geq cn(\log_2 n-1)+n\\
&=cn\log_2 n+(1-c)n
\end{aligned}
\]

Chọn \(0<c\leq1\). Tại cơ sở \(n=2\), ta có \(T(2)=4\geq2c\log_2 2\), nên cận dưới đúng. Bước quy nạp ở trên bảo toàn bất đẳng thức, ta thu được:

\[
T(n)=\Omega(n\log n)
\]

Kết hợp hai phía:

\[
\boxed{T(n)=\Theta(n\log n)}
\]

Điểm quan trọng là khi chứng minh cận, ta không cần đẳng thức chính xác. Ta cần chọn hằng số và ngưỡng sao cho bất đẳng thức đúng ở cơ sở và được duy trì qua bước quy nạp.

## 9. Khi thay ngược không khớp ngay

Nếu công thức ứng viên không thỏa truy hồi, đừng vội kết luận phép giải ban đầu hoàn toàn sai. Hãy kiểm tra các khả năng sau:

- **Thiếu số hạng phụ:** nghiệm tổng quát có thể cần thêm một hằng số hoặc một số hạng bậc thấp hơn.
- **Sai điều kiện cơ sở:** công thức có thể thỏa truy hồi nhưng được chọn hằng số không đúng với giá trị ban đầu.
- **Sai miền:** công thức chỉ đúng khi \(n\) là lũy thừa của 2, hoặc chỉ đúng từ một ngưỡng.
- **Sai cách chia:** truy hồi dùng sàn hoặc trần nhưng phép biến đổi giả sử \(n/2\) chính xác.
- **Sai hệ số:** số lời gọi con hoặc công việc mỗi lời gọi đã bị đếm thiếu.
- **Nhầm loại kết luận:** một cận \(O(n\log n)\) không nhất thiết phải thỏa đẳng thức của nghiệm chính xác.
- **Điều kiện bất thường:** thuật toán có thể đổi chiến lược khi \(n\) nhỏ hơn một ngưỡng, làm điều kiện cơ sở phức tạp hơn.

Sau khi tìm ra nguyên nhân, hãy sửa công thức ứng viên hoặc điều chỉnh phát biểu cần chứng minh. Không nên thay đổi truy hồi chỉ để làm cho công thức đoán trước khớp.

## 10. Các giá trị nhỏ nên chọn như thế nào?

Một bảng kiểm tra tốt không cần có quá nhiều hàng. Nó cần bao phủ các điểm dễ phát sinh lỗi.

| Loại giá trị | Vì sao cần kiểm tra |
|---|---|
| Mọi trường hợp cơ sở | Xác nhận công thức khớp điều kiện ban đầu |
| Ngay trên ngưỡng cơ sở | Kiểm tra bước chuyển sang đệ quy |
| Số chẵn và số lẻ | Phát hiện lỗi khi dùng sàn hoặc trần |
| Lũy thừa của 2 | Kiểm tra truy hồi chia đôi đơn giản |
| Giữa hai lũy thừa của 2 | Kiểm tra miền không phải lũy thừa của 2 |
| Giá trị nhỏ có kết quả đặc biệt | Phát hiện trường hợp rỗng, một phần tử hoặc nhánh riêng |

Ví dụ, nếu truy hồi chỉ được giải cho \(n=2^m\), bảng \(1,2,4,8,16\) là phù hợp để kiểm tra đại số. Nhưng nếu thuật toán nhận mọi số nguyên dương, cần thêm \(3,5,6,7,9,10,\ldots\) và xử lý rõ sàn/trần.

Khi có chương trình tính truy hồi, có thể dùng một đoạn mã ngắn để sinh bảng giá trị và so sánh với công thức ứng viên. Chương trình này giúp phát hiện lỗi tính toán nhanh, nhưng vẫn chỉ kiểm tra một số hữu hạn đầu vào.

~~~python
def recurrence(n):
    if n == 0:
        return 0
    return recurrence(n - 1) + 2 * n - 1

def candidate(n):
    return n * n

for n in range(6):
    print(n, recurrence(n), candidate(n))
~~~

Với truy hồi chia để trị, nên dùng bộ nhớ đệm hoặc tính từ dưới lên nếu muốn tạo bảng lớn, vì cách đệ quy trực tiếp có thể lặp lại nhiều lời gọi.

## 11. Phân biệt kiểm tra nghiệm chính xác và kiểm tra cận

Trước khi thay ngược, hãy viết rõ mục tiêu:

| Mục tiêu | Điều cần kiểm tra |
|---|---|
| Nghiệm chính xác \(T(n)=F(n)\) | Thay \(F\) vào truy hồi phải có đẳng thức và khớp mọi điều kiện cơ sở |
| Cận trên \(T(n)=O(F(n))\) | Chứng minh \(T(n)\leq cF(n)\) từ một ngưỡng đủ lớn |
| Cận dưới \(T(n)=\Omega(F(n))\) | Chứng minh \(T(n)\geq cF(n)\) từ một ngưỡng đủ lớn |
| Cận chặt \(T(n)=\Theta(F(n))\) | Chứng minh đồng thời cận trên và cận dưới |
| Công thức chỉ trên một miền con | Nêu rõ miền, chẳng hạn \(n=2^m\), rồi kiểm tra ngoài miền nếu muốn mở rộng kết luận |

Một phép thay ngược chính xác có thể chứng minh công thức trên miền đã nêu nếu kết hợp với điều kiện cơ sở và quy nạp. Một phép thay ngược chỉ tạo bất đẳng thức cần thêm hằng số, ngưỡng và bước quy nạp tương ứng.

## 12. Quy trình hoàn chỉnh để xác nhận lời giải truy hồi

Có thể dùng checklist sau khi giải một hệ thức:

1. Ghi lại truy hồi, điều kiện cơ sở và miền \(n\).
2. Nêu rõ đang tìm nghiệm chính xác hay chỉ cần cận tiệm cận.
3. Đưa ra công thức ứng viên và ghi các giả định như \(n=2^m\).
4. Thay công thức vào vế phải, rút gọn từng bước.
5. Kiểm tra kết quả bằng vế trái; nếu là cận, xác định chiều bất đẳng thức.
6. Thay các giá trị cơ sở vào công thức.
7. Tính trực tiếp một số giá trị nhỏ, gồm cả trường hợp lẻ/chẵn nếu cần.
8. Chứng minh bằng quy nạp rằng cơ sở và bước thay ngược đúng cho toàn miền.
9. Với cận tiệm cận, chọn hằng số \(c\), ngưỡng \(n_0\) và chứng minh cả hai phía nếu cần \(\Theta\).
10. Viết kết luận kèm miền và giả định đã sử dụng.

## 13. Những lỗi thường gặp

**Chỉ thay ngược mà quên điều kiện cơ sở.** Một công thức có thể thỏa truy hồi nhưng không khớp giá trị ban đầu, nên không phải nghiệm chính xác.

**Chỉ so sánh một vài giá trị nhỏ.** Một số hữu hạn điểm không chứng minh công thức đúng với mọi \(n\).

**Nhầm nghiệm chính xác với bậc tiệm cận.** Hai công thức có thể khác số hạng bậc thấp nhưng cùng thuộc \(\Theta(g(n))\).

**Bỏ qua sàn và trần.** Với kích thước nguyên, \(\lfloor n/2\rfloor\) và \(\lceil n/2\rceil\) tạo ra các bài toán con khác nhau khi \(n\) lẻ.

**Không nêu miền áp dụng.** Công thức được chứng minh cho lũy thừa của 2 không tự động áp dụng cho mọi số nguyên dương.

**Chọn hằng số cận không phù hợp.** Bước quy nạp có thể đúng đại số nhưng điều kiện cơ sở không thỏa với hằng số đã chọn.

**Đếm sai công việc cục bộ.** Nếu sao chép dữ liệu, phân hoạch hoặc kết hợp kết quả chưa được tính vào truy hồi, nghiệm đúng của truy hồi vẫn có thể không mô tả đúng thuật toán.

**Dùng bảng giá trị để thay cho chứng minh.** Bảng chỉ giúp tìm lỗi và kiểm tra giả thuyết; cần lập luận quy nạp hoặc phương pháp toán học khác để xác nhận tổng quát.

## 14. Tự kiểm tra

**Câu 1.** Với \(T(n)=T(n-1)+2n-1\), \(T(0)=0\), công thức \(T(n)=n^2\) được xác nhận bằng cách nào?

**Gợi ý:** Thay \((n-1)^2\) vào vế phải, rút gọn được \(n^2\), rồi kiểm tra \(T(0)=0\). Quy nạp chứng minh công thức cho mọi \(n\geq0\).

**Câu 2.** Với \(T(n)=2T(n/2)+n\), \(T(1)=1\), tại sao \(n\log_2 n\) không phải nghiệm chính xác?

**Gợi ý:** Công thức thỏa bước truy hồi nhưng tại \(n=1\) cho giá trị 0, không bằng 1. Nghiệm chính xác là \(n\log_2 n+n\) trên miền lũy thừa của 2.

**Câu 3.** Nếu công thức khớp 20 giá trị đầu của truy hồi, có thể kết luận nó đúng với mọi \(n\) không?

**Gợi ý:** Không. Cần thay ngược và chứng minh bằng quy nạp trên toàn miền.

**Câu 4.** Vì sao phải kiểm tra cả số chẵn và số lẻ khi truy hồi dùng \(\lfloor n/2\rfloor\)?

**Gợi ý:** Kích thước bài toán con khác nhau theo tính chẵn lẻ; kiểm tra hai loại giúp phát hiện lỗi bỏ qua phép chia nguyên.

**Câu 5.** Muốn chứng minh \(T(n)=\Theta(F(n))\), cần kiểm tra những gì?

**Gợi ý:** Cần chứng minh cả cận trên \(T(n)=O(F(n))\) và cận dưới \(T(n)=\Omega(F(n))\), mỗi cận có hằng số và ngưỡng phù hợp.

**Câu 6.** Một nghiệm ứng viên thỏa truy hồi nhưng không thỏa điều kiện cơ sở. Có thể sửa kết luận như thế nào?

**Gợi ý:** Không thể gọi nó là nghiệm chính xác. Có thể tìm lại hằng số hoặc số hạng bị thiếu; nếu chỉ quan tâm tiệm cận, kiểm tra xem nó có còn cho cận đúng từ một ngưỡng hay không.

**Câu 7.** Vai trò đúng của bảng giá trị nhỏ trong quá trình giải truy hồi là gì?

**Gợi ý:** Dùng để kiểm tra nhanh công thức, điều kiện cơ sở và lỗi lệch chỉ số; bảng không thay thế chứng minh tổng quát.

