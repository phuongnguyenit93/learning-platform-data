# Vì sao Master không áp dụng trực tiếp cho T(n−1) hoặc các nhánh không đều?

Định lý Master là công cụ mạnh để giải một nhóm hệ thức truy hồi chia để trị. Tuy nhiên, nó chỉ áp dụng trực tiếp khi cấu trúc lời gọi con có dạng phù hợp: mỗi bài toán kích thước \(n\) tạo ra một số cố định các bài toán con có cùng kích thước xấp xỉ \(n/b\), với \(b>1\) là hằng số.

Nhiều thuật toán không có cấu trúc đó. Một thuật toán có thể giảm kích thước đi một đơn vị, như \(T(n-1)\), hoặc chia thành các nhánh có kích thước khác nhau, như \(T(n/3)+T(2n/3)\). Nếu cố gắng ép những truy hồi này vào dạng Master chuẩn, ta có thể chọn sai tham số và suy ra độ phức tạp không đúng.

Bài học này giúp nhận diện điều kiện áp dụng, hiểu vì sao các cấu trúc trên nằm ngoài dạng chuẩn, và chọn phương pháp thay thế như khai triển truy hồi, tính tổng, cây đệ quy, chứng minh thay thế hoặc định lý Akra–Bazzi.

## 1. Định lý Master giải dạng truy hồi nào?

Dạng cơ bản của định lý Master là:

\[
T(n)=aT(n/b)+f(n)
\]

với các điều kiện chính:

- \(a\geq1\) là số nguyên lời gọi con cố định.
- \(b>1\) là hệ số thu nhỏ cố định.
- Mỗi lời gọi con xử lý một bài toán có kích thước xấp xỉ \(n/b\).
- \(f(n)\) là công việc ngoài các lời gọi con tại một nút, chẳng hạn chia dữ liệu, kết hợp kết quả hoặc xử lý cục bộ.
- Điều kiện cơ sở có chi phí bị chặn bởi hằng số.

Đặt:

\[
d=\log_b a
\]

Với cây chia đều đến kích thước cơ sở, số lá có bậc \(\Theta(n^d)\). Đại lượng này là mốc để so sánh công việc cục bộ \(f(n)\) trong ba trường hợp của định lý; tổng công việc ở mức \(i\) thực tế có dạng \(a^i f(n/b^i)\).

Một phiên bản thường dùng của định lý có ba trường hợp:

| Trường hợp | Điều kiện điển hình | Kết quả |
|---|---|---|
| 1. Công việc cục bộ nhỏ hơn | \(f(n)=O(n^{d-\varepsilon})\), với \(\varepsilon>0\) | \(T(n)=\Theta(n^d)\) |
| 2. Công việc cục bộ cân bằng | \(f(n)=\Theta(n^d\log^k n)\), với \(k\geq0\) cố định | \(T(n)=\Theta(n^d\log^{k+1}n)\) |
| 3. Công việc cục bộ lớn hơn | \(f(n)=\Omega(n^{d+\varepsilon})\), cùng điều kiện đều đặn | \(T(n)=\Theta(f(n))\) |

Ở trường hợp 3, điều kiện đều đặn thường yêu cầu tồn tại \(c<1\) sao cho:

\[
a f(n/b)\leq c f(n)
\]

khi \(n\) đủ lớn. Điều kiện này bảo đảm tổng công việc ở các mức sâu không vượt quá một bội hằng số của công việc ở gốc.

Ba trường hợp trên mô tả các dạng phổ biến, không phải mọi truy hồi đều được phân loại trực tiếp bằng Master. Khi kích thước nhánh không đều hoặc giảm theo cách khác, ta cần mô hình phù hợp hơn.

## 2. Kiểm tra điều kiện trước khi dùng Master

Trước khi thay \(a\), \(b\) và \(f(n)\) vào định lý, hãy trả lời các câu hỏi:

1. Mỗi lời gọi có tạo đúng một số cố định các lời gọi con không?
2. Các lời gọi con có cùng kích thước, hoặc cùng xấp xỉ một tỷ lệ cố định \(n/b\), không?
3. Hệ số thu nhỏ \(b\) có phải hằng số lớn hơn 1 không?
4. Kích thước bài toán con có giảm theo tỷ lệ nhân, thay vì chỉ giảm một lượng cộng cố định, không?
5. Công việc còn lại tại mỗi nút có thể mô tả bằng một hàm \(f(n)\) không?
6. Các điều kiện về dấu, miền xác định, làm tròn và điều kiện đều đặn có được thỏa mãn không?

Nếu một điều kiện cấu trúc quan trọng không đúng, không nên áp dụng định lý Master trực tiếp.

Cần phân biệt sai khác do làm tròn với sai khác thực sự về tỷ lệ. Các truy hồi như:

\[
T(n)=2T(\lfloor n/2\rfloor)+n
\]

hoặc:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+n
\]

vẫn có hai nhánh gần bằng nhau, mỗi nhánh có kích thước xấp xỉ \(n/2\). Nhiều phiên bản Master cho phép sàn và trần kiểu này. Sai khác một phần tử do làm tròn không giống việc một nhánh có kích thước \(n/3\), còn nhánh kia có kích thước \(2n/3\).

## 3. Vì sao T(n−1) không thuộc dạng Master chuẩn?

Xét truy hồi:

\[
T(n)=T(n-1)+f(n)
\]

Lời gọi con xử lý bài toán có kích thước \(n-1\). Kích thước này giảm đi một đơn vị, không giảm theo một tỷ lệ cố định nhỏ hơn 1.

Nếu cố viết \(n-1=n/b\), ta phải chọn:

\[
b=\frac{n}{n-1}
\]

Nhưng \(b\) phụ thuộc vào \(n\), không phải hằng số. Hơn nữa:

\[
\lim_{n\to\infty}\frac{n}{n-1}=1
\]

trong khi Master yêu cầu \(b>1\) cố định. Vì vậy, không thể lấy \(b=n/(n-1)\) rồi áp dụng công thức \(d=\log_b a\).

Một dấu hiệu khác là độ sâu đệ quy. Với \(T(n-1)\), cần khoảng \(n\) bước để giảm từ \(n\) về trường hợp cơ sở. Với truy hồi chia đôi \(T(n/2)\), số bước chỉ khoảng \(\log_2 n\). Hai cấu trúc cây đệ quy khác nhau căn bản.

### Ví dụ 1: T(n)=T(n−1)+1

Xét:

\[
T(n)=T(n-1)+1,\qquad T(0)=1
\]

Khai triển liên tiếp:

\[
\begin{aligned}
T(n)
&=T(n-1)+1\\
&=T(n-2)+2\\
&=T(n-3)+3\\
&\ \vdots\\
&=T(0)+n
\end{aligned}
\]

Do \(T(0)=1\):

\[
T(n)=n+1=\Theta(n)
\]

Có \(n\) bước đệ quy, mỗi bước làm công việc hằng số.

### Ví dụ 2: T(n)=T(n−1)+n

Xét:

\[
T(n)=T(n-1)+n,\qquad T(0)=0
\]

Khai triển:

\[
T(n)=T(0)+1+2+\cdots+n
\]

Dùng công thức tổng:

\[
T(n)=\frac{n(n+1)}2=\Theta(n^2)
\]

Nếu nhầm truy hồi này với dạng chia để trị và cố áp dụng Master, ta sẽ bỏ qua việc thuật toán thực hiện một chuỗi \(n\) bước với công việc tăng dần.

### Ví dụ 3: T(n)=T(n−1)+n²

Tương tự:

\[
T(n)=T(0)+\sum_{i=1}^{n}i^2
\]

Vì:

\[
\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}6
\]

nên:

\[
T(n)=\Theta(n^3)
\]

Những ví dụ này cho thấy truy hồi giảm một đơn vị thường được giải bằng khai triển thành tổng, sau đó dùng công thức tổng hoặc ước lượng tích phân.

## 4. Phương pháp phù hợp cho truy hồi giảm một đơn vị

Với:

\[
T(n)=T(n-1)+f(n)
\]

và điều kiện cơ sở \(T(0)=c\), khai triển cho ta:

\[
\boxed{T(n)=c+\sum_{i=1}^{n}f(i)}
\]

Bài toán trở thành ước lượng tổng.

Một số kết quả thường dùng:

| Công việc mỗi bước \(f(i)\) | Tổng tích lũy | Bậc thời gian |
|---|---|---|
| \(1\) | \(n\) | \(\Theta(n)\) |
| \(i\) | \(\frac{n(n+1)}2\) | \(\Theta(n^2)\) |
| \(i^2\) | \(\frac{n(n+1)(2n+1)}6\) | \(\Theta(n^3)\) |
| \(\log i\) | \(\log(n!)\) | \(\Theta(n\log n)\) |
| \(1/i\) | Số điều hòa \(H_n\) | \(\Theta(\log n)\) |

Với \(f(i)=\log i\), có thể dùng công thức Stirling hoặc so sánh tổng với tích phân để thấy:

\[
\sum_{i=1}^{n}\log i
=\log(n!)
=\Theta(n\log n)
\]

Với \(f(i)=1/i\):

\[
\sum_{i=1}^{n}\frac1i=\Theta(\log n)
\]

Nếu truy hồi giảm theo một số nguyên cố định \(c\), như \(T(n)=T(n-c)+f(n)\), ta cộng các giá trị theo cấp số cách \(c\). Bậc tăng trưởng thường có thể ước lượng bằng tổng tương ứng, nhưng cần xử lý riêng các lớp dư modulo \(c\) và điều kiện cơ sở.

## 5. Truy hồi có nhiều bước giảm khác nhau

Không phải mọi truy hồi giảm kích thước đều là chia để trị. Ví dụ:

\[
T(n)=T(n-1)+T(n-2)+1
\]

có hai lời gọi con, nhưng kích thước giảm theo lượng cộng 1 và 2, không theo cùng một tỷ lệ \(n/b\). Đặt \(U(n)=T(n)+1\), ta có \(U(n)=U(n-1)+U(n-2)\). Vì vậy, phần đồng nhất có phương trình đặc trưng:

\[
r^2-r-1=0
\]

Hai nghiệm là:

\[
r_1=\frac{1+\sqrt5}{2}=\varphi,
\qquad
r_2=\frac{1-\sqrt5}{2}
\]

Với các điều kiện cơ sở dương cố định, nghiệm có độ lớn lớn nhất là \(\varphi\), nên truy hồi tăng theo cấp số mũ:

\[
T(n)=\Theta(\varphi^n)
\]

Đây là kiểu truy hồi tuyến tính với các bước lùi cố định, thường được giải bằng phương trình đặc trưng, khai triển hoặc các kỹ thuật dành cho dãy truy hồi tuyến tính. Master không mô tả trực tiếp cấu trúc này.

## 6. Vì sao các nhánh không đều không thuộc dạng Master chuẩn?

Xét:

\[
T(n)=T(n/3)+T(2n/3)+f(n)
\]

Có hai lời gọi con, nhưng một lời gọi xử lý khoảng \(n/3\), lời gọi kia xử lý khoảng \(2n/3\). Không tồn tại một hệ số \(b\) duy nhất sao cho cả hai nhánh đều có kích thước \(n/b\).

Nếu đặt \(a=2\), ta cũng không thể tùy ý chọn \(b=2\), \(b=3\) hoặc một giá trị trung bình. Công thức \(\log_b a\) trong Master dựa trên cây có cùng tỷ lệ chia ở mọi nhánh. Dùng một tỷ lệ giả định sẽ làm sai mô hình tổng công việc.

Một số truy hồi có nhánh gần bằng nhau do làm tròn vẫn thuộc các biến thể Master. Nhưng nếu tỷ lệ nhánh khác nhau thật sự, như \(1/3\) và \(2/3\), ta cần phương pháp khác.

## 7. Ví dụ: T(n)=T(n/3)+T(2n/3)+n

Xét truy hồi:

\[
T(n)=T(\lfloor n/3\rfloor)
+T(\lceil 2n/3\rceil)+n
\]

với truy hồi áp dụng khi \(n\) đủ lớn (chẳng hạn \(n\geq3\)) và điều kiện cơ sở có chi phí hằng số cho các kích thước nhỏ hơn. Hai kích thước con có thể khác nhau, nhưng tổng kích thước của chúng bằng \(n\) theo cách làm tròn này.

Ta dùng cây đệ quy để phân tích.

### Chi phí tại một mức

Ở mỗi nút có kích thước \(m\), công việc cục bộ là \(\Theta(m)\). Hai bài toán con có kích thước xấp xỉ \(m/3\) và \(2m/3\), nên tổng kích thước của chúng bằng khoảng \(m\).

Vì vậy, ở một mức mà các nút chưa dừng, tổng kích thước các bài toán con được bảo toàn xấp xỉ tổng kích thước của mức trước. Tổng công việc ở mức đó là \(O(n)\).

### Chiều cao cây

Nhánh lớn nhất có kích thước khoảng \(2m/3\). Sau \(h\) bước, kích thước lớn nhất không vượt quá:

\[
n(2/3)^h
\]

Để kích thước giảm xuống hằng số, cần:

\[
n(2/3)^h=O(1)
\]

suy ra:

\[
h=O(\log n)
\]

### Cận trên

Mỗi mức có tổng công việc không vượt quá \(O(n)\), và có \(O(\log n)\) mức. Do đó:

\[
T(n)=O(n\log n)
\]

Các lá tương ứng với những đoạn dữ liệu không rỗng, rời nhau và có tổng kích thước không vượt quá \(n\), nên số lá là \(O(n)\). Chi phí cơ sở ở các lá vì thế là \(O(n)\), đã được hấp thụ trong cận \(O(n\log n)\).

### Cận dưới

Trong một số \(\Theta(\log n)\) mức đầu, ngay cả nhánh nhỏ nhất cũng còn kích thước lớn hơn ngưỡng cơ sở. Chẳng hạn, chọn \(h=\frac12\log_3 n\). Sau \(h\) lần chọn nhánh nhỏ nhất, kích thước xấp xỉ \(n/3^h=\sqrt n\), vẫn tăng không giới hạn khi \(n\) tăng. Vì vậy, ở các mức đầu này, mọi nút vẫn còn hoạt động.

Ở mỗi mức đầy đủ như vậy, tổng kích thước các nút là \(\Theta(n)\), nên công việc của mức là \(\Theta(n)\). Có \(\Theta(\log n)\) mức, do đó:

\[
T(n)=\Omega(n\log n)
\]

Kết hợp hai phía:

\[
\boxed{T(n)=\Theta(n\log n)}
\]

Đây là kết quả có thể chứng minh bằng cây đệ quy dù Master chuẩn không áp dụng trực tiếp.

## 8. Dùng định lý Akra–Bazzi cho các nhánh có tỷ lệ cố định khác nhau

Với một số truy hồi chia để trị có kích thước nhánh không đều nhưng tỷ lệ thu nhỏ là hằng số, định lý Akra–Bazzi là một công cụ tổng quát hơn.

Một dạng thường gặp là:

\[
T(x)=\sum_{i=1}^{k}a_iT(b_i x+h_i(x))+g(x)
\]

Trong đó:

- \(a_i>0\) là các hệ số cố định.
- \(0<b_i<1\) là các tỷ lệ thu nhỏ cố định.
- \(h_i(x)\) là sai số làm tròn hoặc nhiễu có độ lớn đủ nhỏ theo điều kiện của định lý; một điều kiện thường dùng là \(h_i(x)=O(x/\log^2 x)\). Sai số sàn/trần bị chặn bởi hằng số thỏa điều kiện này.
- \(g(x)\) là công việc cục bộ không âm và đáp ứng các điều kiện tăng trưởng, đều đặn của phiên bản định lý đang sử dụng.

Ta tìm số \(p\) thỏa:

\[
\boxed{\sum_{i=1}^{k}a_i b_i^p=1}
\]

Sau đó, trong phiên bản chuẩn với các giả định phù hợp:

\[
T(x)=\Theta\left(
x^p\left(
1+\int_1^x\frac{g(u)}{u^{p+1}}\,du
\right)
\right)
\]

Điểm khác biệt là các nhánh có thể có những tỷ lệ \(b_i\) khác nhau. Không cần ép chúng về một \(b\) duy nhất.

Akra–Bazzi vẫn có điều kiện áp dụng. Nó không tự động giải được mọi truy hồi có nhánh bất kỳ, đặc biệt khi kích thước nhánh phụ thuộc dữ liệu hoặc thay đổi không đều theo \(n\). Cần kiểm tra đúng phiên bản định lý và các giả định về \(h_i\), \(g\), miền xác định trước khi dùng.

### Áp dụng cho ví dụ chia 1/3 và 2/3

Xét:

\[
T(n)=T(n/3)+T(2n/3)+n
\]

Ta có \(a_1=a_2=1\), \(b_1=1/3\), \(b_2=2/3\), \(g(n)=n\).

Phương trình xác định \(p\) là:

\[
(1/3)^p+(2/3)^p=1
\]

Chọn \(p=1\), ta thấy:

\[
1/3+2/3=1
\]

nên \(p=1\).

Thay \(g(u)=u\) và \(p=1\) vào tích phân:

\[
\int_1^n\frac{u}{u^2}\,du
=
\int_1^n\frac1u\,du
=
\ln n
\]

Vì vậy:

\[
T(n)=\Theta(n(1+\ln n))
=\boxed{\Theta(n\log n)}
\]

Kết quả trùng với phân tích cây đệ quy ở phần trước.

## 9. Ví dụ nhánh không đều với công việc hằng số

Xét:

\[
T(n)=T(n/2)+T(n/4)+1
\]

Đây cũng không phải dạng Master chuẩn vì hai nhánh có tỷ lệ thu nhỏ khác nhau.

Theo Akra–Bazzi, \(p\) thỏa:

\[
(1/2)^p+(1/4)^p=1
\]

Đặt \(x=(1/2)^p\), ta có \(x+x^2=1\). Nghiệm dương là:

\[
x=\frac{\sqrt5-1}{2}
\]

Do đó:

\[
p=-\log_2\left(\frac{\sqrt5-1}{2}\right)
\]

Với \(g(n)=1\), tích phân:

\[
\int_1^n\frac{1}{u^{p+1}}\,du
\]

bị chặn trên bởi một hằng số vì \(p>0\). Suy ra:

\[
\boxed{T(n)=\Theta(n^p)}
\]

Ví dụ này cho thấy số mũ tăng trưởng không nhất thiết là \(\log_b a\) với một \(b\) duy nhất. Nó được xác định bởi phương trình tổng các tỷ lệ nhánh.

## 10. Khi kích thước nhánh phụ thuộc dữ liệu

Một số thuật toán không chia đầu vào theo tỷ lệ cố định. Kích thước các nhánh phụ thuộc giá trị dữ liệu, pivot, cấu trúc cây hoặc kết quả của một phép phân hoạch.

Ví dụ, Quicksort có dạng:

\[
T(n)=T(k)+T(n-k-1)+\Theta(n)
\]

Trong đó \(k\) là số phần tử nhỏ hơn pivot. Giá trị \(k\) phụ thuộc pivot và dữ liệu đầu vào.

- Nếu pivot chia gần giữa, hai nhánh có kích thước gần \(n/2\), thời gian theo nhánh đó là \(\Theta(n\log n)\).
- Nếu pivot luôn là phần tử nhỏ nhất hoặc lớn nhất, một nhánh có kích thước gần \(n-1\), nhánh kia rỗng; thời gian là \(\Theta(n^2)\).
- Nếu pivot được chọn đều ngẫu nhiên trong Quicksort chuẩn, cần lập truy hồi cho kỳ vọng và phân tích phân bố của \(k\), thường thu được thời gian kỳ vọng \(\Theta(n\log n)\).

Không thể chọn một \(b\) cố định cho mọi lần chạy mà không nêu giả định về phân bố dữ liệu hoặc cách chọn pivot. Với trường hợp phụ thuộc dữ liệu, cần xác định đang phân tích trường hợp tốt nhất, xấu nhất hay trung bình/kỳ vọng.

## 11. Các phương pháp thay thế nên chọn khi nào?

| Cấu trúc truy hồi | Phương pháp phù hợp |
|---|---|
| \(T(n)=T(n-1)+f(n)\) | Khai triển thành tổng, công thức tổng, so sánh tích phân |
| \(T(n)=T(n-c)+f(n)\), \(c\) cố định | Cộng theo cấp số cách \(c\), xét lớp dư và điều kiện cơ sở |
| Truy hồi tuyến tính như \(T(n)=T(n-1)+T(n-2)+f(n)\) | Phương trình đặc trưng, khai triển hoặc hàm sinh |
| \(T(n)=T(n/b)+f(n)\) với \(b>1\) cố định | Cây đệ quy, khai triển hoặc Master nếu đúng điều kiện |
| \(T(n)=T(n/3)+T(2n/3)+f(n)\) | Cây đệ quy hoặc Akra–Bazzi khi đủ điều kiện |
| \(T(n)=\sum_i a_iT(b_i n)+g(n)\) với \(b_i\) cố định khác nhau | Akra–Bazzi hoặc cây đệ quy |
| Nhánh phụ thuộc dữ liệu | Cận trên/dưới, cây đệ quy, phân tích worst-case hoặc kỳ vọng |
| Không đoán được nghiệm | Thử nghiệm công thức, chứng minh thay thế và so sánh với các truy hồi chặn |

### Khai triển truy hồi

Khai triển phù hợp khi truy hồi giảm một lượng cộng cố định hoặc có thể lần theo chuỗi trạng thái. Ta thay liên tiếp \(T(n-1)\), \(T(n-2)\), rồi gom thành tổng.

### Cây đệ quy

Cây đệ quy phù hợp khi có nhiều nhánh. Ta tính công việc ở từng mức, chiều cao cây, số lá và tổng công việc của toàn cây. Với nhánh không đều, cần theo dõi kích thước thực tế của các nút thay vì giả sử mọi nút ở một mức bằng nhau.

### Chứng minh thay thế

Phương pháp thay thế bắt đầu bằng một dự đoán như \(T(n)=O(n\log n)\). Sau đó, dùng quy nạp để chứng minh cận trên hoặc cận dưới từ truy hồi. Cần chọn hằng số và ngưỡng đủ phù hợp với trường hợp cơ sở.

### Akra–Bazzi

Dùng khi số lượng nhánh và các tỷ lệ thu nhỏ là hằng số nhưng kích thước nhánh khác nhau, đồng thời các điều kiện kỹ thuật của định lý được đáp ứng.

### Phân tích xác suất

Nếu kích thước nhánh phụ thuộc vào lựa chọn ngẫu nhiên, ta có thể lập truy hồi cho kỳ vọng:

\[
\mathbb{E}[T(n)]
\]

và phân tích theo phân bố các kích thước nhánh. Cần phân biệt kỳ vọng với cận xấu nhất; một thời gian kỳ vọng tốt không bảo đảm mọi đầu vào đều có cùng thời gian.

## 12. Cách nhận diện lỗi khi áp dụng Master sai

Một số dấu hiệu cảnh báo:

**Chọn \(b\) phụ thuộc vào \(n\).** Nếu để biến \(n-1\) thành \(n/b\), ta nhận được \(b=n/(n-1)\), không phải hằng số.

**Dùng một \(b\) cho các nhánh có tỷ lệ khác nhau.** Với \(n/3\) và \(2n/3\), không có một hệ số thu nhỏ duy nhất cho cả hai nhánh.

**Lấy trung bình kích thước nhánh mà không chứng minh.** Trung bình của \(n/3\) và \(2n/3\) là \(n/2\), nhưng cây đệ quy không có hai nhánh đều cỡ \(n/2\). Thay bằng kích thước trung bình có thể làm sai số nút và chiều cao cây.

**Bỏ qua độ sâu cây.** Truy hồi giảm một đơn vị có độ sâu \(\Theta(n)\), không phải \(\Theta(\log n)\).

**Không phân biệt worst-case và expected-case.** Nhánh Quicksort có thể cân bằng hoặc lệch tùy pivot; cần nêu rõ loại phân tích.

**Dùng Akra–Bazzi mà không kiểm tra giả định.** Các tỷ lệ nhánh phải cố định và các hàm nhiễu/công việc cục bộ phải đáp ứng điều kiện của phiên bản định lý đang dùng.

**Nhầm số nhánh với kích thước nhánh.** Biết có hai lời gọi con chưa đủ để suy ra \(a=2,b=2\). Cần biết kích thước từng lời gọi.

## 13. Quy trình chọn phương pháp giải truy hồi

Khi gặp một hệ thức mới, hãy thực hiện:

1. Xác định kích thước đầu vào \(n\) và điều kiện cơ sở.
2. Đếm số lời gọi con ở mỗi bước.
3. Viết kích thước từng bài toán con, không gộp chúng quá sớm.
4. Kiểm tra các kích thước có cùng tỷ lệ \(n/b\) với \(b>1\) cố định hay không.
5. Nếu đúng dạng Master, xác định \(a\), \(b\), \(f(n)\), rồi kiểm tra điều kiện của trường hợp định lý.
6. Nếu giảm một lượng cộng cố định, khai triển truy hồi thành tổng.
7. Nếu có các tỷ lệ nhánh khác nhau nhưng cố định, cân nhắc cây đệ quy hoặc Akra–Bazzi.
8. Nếu nhánh phụ thuộc dữ liệu, nêu rõ worst-case, best-case hoặc kỳ vọng rồi lập mô hình tương ứng.
9. Dự đoán nghiệm, thay ngược và chứng minh bằng quy nạp hoặc cận.
10. Kiểm tra các giá trị nhỏ, sàn/trần và trường hợp đặc biệt để phát hiện sai sót.

## 14. Tự kiểm tra

**Câu 1.** Vì sao không thể áp dụng trực tiếp Master cho \(T(n)=T(n-1)+1\)?

**Gợi ý:** Kích thước con giảm một đơn vị, không phải \(n/b\) với \(b>1\) cố định. Độ sâu là \(\Theta(n)\).

**Câu 2.** Giải \(T(n)=T(n-1)+n\), với \(T(0)=0\).

**Gợi ý:** Khai triển thành \(T(n)=\sum_{i=1}^{n}i=n(n+1)/2=\Theta(n^2)\).

**Câu 3.** Vì sao không thể đặt \(a=2,b=2\) cho \(T(n)=T(n/3)+T(2n/3)+n\)?

**Gợi ý:** Hai nhánh không cùng kích thước \(n/2\). Master chuẩn yêu cầu cùng một tỷ lệ thu nhỏ.

**Câu 4.** Dùng cây đệ quy, giải thích vì sao \(T(n)=T(n/3)+T(2n/3)+n\) có bậc \(\Theta(n\log n)\).

**Gợi ý:** Tổng kích thước các nút ở mỗi mức là bậc \(n\), và cây có chiều cao bậc \(\log n\).

**Câu 5.** Phương trình nào xác định số mũ \(p\) trong Akra–Bazzi?

**Gợi ý:** \(\sum_i a_i b_i^p=1\), với \(a_i\) và \(b_i\) là các hệ số cố định của các nhánh.

**Câu 6.** Vì sao Quicksort không có một truy hồi Master duy nhất cho mọi đầu vào?

**Gợi ý:** Kích thước hai nhánh phụ thuộc vị trí pivot và dữ liệu. Cần phân tích worst-case hoặc kỳ vọng theo cách chọn pivot.

**Câu 7.** Hai nhánh có kích thước \(\lfloor n/2\rfloor\) và \(\lceil n/2\rceil\) có nhất thiết loại Master không?

**Gợi ý:** Không. Đây là sai khác do làm tròn quanh cùng tỷ lệ \(n/2\), thường được xử lý bằng biến thể Master thích hợp.

**Câu 8.** Nếu truy hồi không khớp dạng Master, có thể chọn phương pháp nào?

**Gợi ý:** Khai triển thành tổng, cây đệ quy, chứng minh thay thế, phương trình đặc trưng, Akra–Bazzi hoặc phân tích kỳ vọng tùy cấu trúc.

