# Vì sao Master không áp dụng trực tiếp cho T(n−1) hoặc các nhánh không đều

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Ta cũng xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Master và mở rộng**. Định lý Master là công cụ mạnh để giải nhiều truy hồi chia để trị, nhưng nó có một dạng cấu trúc cụ thể: mỗi lời gọi tạo ra một số cố định các bài toán con có kích thước gần bằng nhau, thường là n/b với b lớn hơn 1. Khi kích thước con là n−1, hoặc các nhánh có kích thước khác nhau, ta không thể thay chúng vào công thức Master một cách máy móc.

Điều quan trọng là nhận diện cách kích thước giảm qua mỗi lời gọi. Nếu kích thước giảm theo một tỷ lệ cố định, có thể dùng định lý tổng quát như Akra–Bazzi trong các điều kiện thích hợp. Nếu kích thước giảm từng đơn vị hoặc phụ thuộc mạnh vào dữ liệu, cây đệ quy, khai triển truy hồi, phép thế và các cận trên/dưới thường là lựa chọn phù hợp hơn.

## 1. Dạng chuẩn và giả định của định lý Master

Dạng truy hồi chuẩn thường được viết:

\[
T(n)=aT(n/b)+f(n)
\]

với:

- a là số lời gọi con, một hằng số nguyên dương.
- b là hệ số thu nhỏ, một hằng số lớn hơn 1.
- Mỗi bài toán con có kích thước xấp xỉ n/b.
- f(n) là chi phí tại lời gọi hiện tại, không bao gồm chi phí của các lời gọi con.
- Có một điều kiện cơ sở tại kích thước đủ nhỏ.

Định lý Master so sánh f(n) với:

\[
n^{\log_b a}
\]

Đại lượng này biểu diễn tổng công việc ở lá của cây đệ quy trong trường hợp chia đều.

Ba trường hợp quen thuộc:

1. Nếu \(f(n)=O(n^{\log_b a-\varepsilon})\) với \(\varepsilon>0\), thì:
   \[
   T(n)=\Theta(n^{\log_b a})
   \]

2. Nếu \(f(n)=\Theta(n^{\log_b a}\log^k n)\) với \(k\geq 0\), thì:
   \[
   T(n)=\Theta(n^{\log_b a}\log^{k+1}n)
   \]

3. Nếu \(f(n)=\Omega(n^{\log_b a+\varepsilon})\) với \(\varepsilon>0\), đồng thời thỏa điều kiện đều đặn thích hợp, chẳng hạn \(a f(n/b)\leq c f(n)\) với một hằng số \(c<1\) khi n đủ lớn, thì:
   \[
   T(n)=\Theta(f(n))
   \]

Các phiên bản chuẩn có thể cho phép floor hoặc ceiling trong kích thước con, với những điều kiện kỹ thuật thích hợp. Nhưng chúng không bao quát mọi truy hồi có lời gọi đệ quy.

### 1.1. Ý nghĩa của việc chia theo tỷ lệ

Khi một bài toán kích thước n tạo ra a bài toán con kích thước n/b, sau một mức, mỗi bài toán con lại giảm theo cùng một tỷ lệ. Sau j mức, kích thước mỗi nút xấp xỉ:

\[
\frac{n}{b^j}
\]

Độ sâu cây là khoảng:

\[
\log_b n
\]

Đây là cấu trúc hình học giúp định lý Master hoạt động. Nếu mỗi bước chỉ giảm kích thước từ n xuống n−1, độ sâu không còn là logarit mà có thể tuyến tính theo n.

### 1.2. Vì sao phải tách chi phí cục bộ khỏi chi phí đệ quy?

Trong truy hồi, f(n) phải bao gồm mọi công việc ở lời gọi hiện tại ngoài các lời gọi con: phân hoạch, sao chép, cấp phát và kết hợp dữ liệu. Nếu bỏ sót việc sao chép dữ liệu con, ta có thể viết sai truy hồi rồi áp dụng đúng định lý cho một mô hình không phản ánh chương trình.

Định lý Master không tự xác định truy hồi cho ta. Ta phải mô hình hóa đúng thuật toán trước.

## 2. Vì sao T(n−1) không có dạng n/b?

Xét truy hồi:

\[
T(n)=T(n-1)+1,\qquad T(1)=\Theta(1)
\]

Mỗi lời gọi chỉ tạo một lời gọi con có kích thước n−1. Muốn viết thành dạng chuẩn \(T(n)=aT(n/b)+f(n)\), ta phải có:

\[
\frac{n}{b}=n-1
\]

suy ra:

\[
b=\frac{n}{n-1}
\]

Giá trị này phụ thuộc n và tiến đến 1 khi n tăng. Nó không phải một hằng số b lớn hơn 1. Vì vậy, truy hồi không thỏa dạng chuẩn của định lý Master.

Cũng không thể đặt b = 1, vì định lý yêu cầu b > 1 để kích thước bài toán giảm theo một tỷ lệ thực sự ở mỗi mức.

### 2.1. Giải bằng khai triển trực tiếp

Ta mở rộng truy hồi:

\[
\begin{aligned}
T(n)&=T(n-1)+1\\
&=T(n-2)+2\\
&=T(n-3)+3\\
&\ \vdots\\
&=T(1)+(n-1)
\end{aligned}
\]

Do \(T(1)=\Theta(1)\), ta có:

\[
T(n)=\Theta(n)
\]

Cây đệ quy ở đây chỉ là một đường dài n−1 cạnh. Mỗi nút có một lời gọi con, và mỗi mức đóng góp một đơn vị chi phí. Tổng có n mức nên thời gian tuyến tính.

### 2.2. Nếu chi phí mỗi lời gọi là n

Xét:

\[
T(n)=T(n-1)+n,\qquad T(1)=\Theta(1)
\]

Khai triển:

\[
T(n)=T(1)+2+3+\cdots+n
\]

Dùng công thức tổng:

\[
2+3+\cdots+n
=\frac{n(n+1)}2-1
\]

suy ra:

\[
T(n)=\Theta(n^2)
\]

Hai truy hồi chỉ khác chi phí cục bộ nhưng đều không thuộc dạng Master chuẩn. Chi phí hằng số ở mỗi mức tạo tổng tuyến tính; chi phí tỷ lệ với kích thước hiện tại tạo tổng bậc hai.

### 2.3. Nhìn qua độ sâu đệ quy

Với T(n−1), kích thước giảm một đơn vị sau mỗi lời gọi. Từ n về 1 cần n−1 bước. Vì vậy độ sâu đệ quy là \(\Theta(n)\).

Ngược lại, với T(n/2), kích thước giảm một nửa sau mỗi lời gọi và cần khoảng \(\log_2 n\) bước để về 1.

Đây là dấu hiệu thực tế dễ nhận biết:

- Giảm theo tỷ lệ cố định: độ sâu thường là logarithm.
- Giảm theo một lượng cố định: độ sâu thường là tuyến tính.
- Giảm theo quy tắc phụ thuộc dữ liệu: phải phân tích giới hạn giảm ở từng bước.

## 3. Truy hồi giảm một đơn vị với chi phí tổng quát

Xét dạng:

\[
T(n)=T(n-1)+f(n)
\]

với điều kiện cơ sở T(1). Khai triển lặp cho ta:

\[
T(n)=T(1)+\sum_{i=2}^{n}f(i)
\]

Vì thế, bài toán trở thành phân tích tổng của f(i), không phải so sánh với \(n^{\log_b a}\).

Một vài ví dụ:

| Truy hồi | Tổng sau khai triển | Bậc thời gian |
|---|---|---|
| \(T(n)=T(n-1)+1\) | \(\Theta(n)\) | \(\Theta(n)\) |
| \(T(n)=T(n-1)+\log n\) | \(\sum_{i=2}^n\log i\) | \(\Theta(n\log n)\) |
| \(T(n)=T(n-1)+n\) | \(\sum_{i=2}^n i\) | \(\Theta(n^2)\) |
| \(T(n)=T(n-1)+n^2\) | \(\sum_{i=2}^n i^2\) | \(\Theta(n^3)\) |

Ví dụ thứ hai có:

\[
\sum_{i=2}^{n}\log i=\log(n!)
\]

Theo xấp xỉ Stirling, \(\log(n!)=\Theta(n\log n)\).

Ví dụ cuối dùng công thức tổng bình phương:

\[
\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}6
=\Theta(n^3)
\]

### 3.1. Ứng dụng: xử lý lần lượt một phần tử

Một thuật toán có thể loại bỏ một phần tử sau mỗi lần gọi đệ quy:

~~~text
PROCESS-ONE-AT-A-TIME(data, n):
    if n == 0:
        return

    process(data[n - 1])
    PROCESS-ONE-AT-A-TIME(data, n - 1)
~~~

Nếu process tốn O(1), thời gian là \(\Theta(n)\), nhưng độ sâu ngăn xếp cũng là \(\Theta(n)\). Nếu mỗi lần xử lý tốn \(\Theta(n)\) theo kích thước hiện tại, tổng thời gian có thể là \(\Theta(n^2)\).

Đây là ví dụ cho thấy thời gian và bộ nhớ ngăn xếp cần được phân tích riêng. Cùng một số lời gọi, độ sâu có thể tuyến tính và mỗi khung có thể giữ thêm dữ liệu.

## 4. Vì sao các nhánh không đều không khớp trực tiếp Master?

Xét truy hồi:

\[
T(n)=T(n/3)+T(2n/3)+n
\]

Lời gọi hiện tại tạo hai bài toán con, nhưng kích thước của chúng không bằng nhau. Ta không thể chọn một cặp hằng số a, b để biểu diễn đồng thời cả n/3 và 2n/3 dưới dạng a lời gọi cùng kích thước n/b.

Định lý Master chuẩn giả định các bài toán con có cùng kích thước, hoặc những sai khác floor/ceiling nhỏ quanh cùng một tỷ lệ. Hai nhánh n/3 và 2n/3 có tỷ lệ khác nhau cố định nên cần một công cụ tổng quát hơn.

### 4.1. Phân tích cây đệ quy

Ở mỗi nút kích thước m, hai con có kích thước m/3 và 2m/3. Tổng kích thước hai con bằng m:

\[
\frac m3+\frac{2m}3=m
\]

Chi phí tại một nút kích thước m là m. Vì vậy, tổng chi phí của một mức mà tất cả các nút còn được mở rộng có thể được chặn bởi tổng kích thước các nút ở mức đó, không vượt quá n.

Ta cũng cần chặn số mức:

- Nhánh lớn nhất có kích thước không quá 2m/3, nên mọi đường đi kết thúc sau nhiều nhất \(O(\log n)\) mức.
- Trước khoảng \(\log_3 n\) mức, ngay cả nhánh nhỏ nhất cũng chưa giảm xuống kích thước cơ sở (bỏ qua sai số làm tròn hằng số), nên có \(\Omega(\log n)\) mức còn đóng góp tổng chi phí tỷ lệ với n.

Do đó mỗi mức đóng góp \(O(n)\), và có \(O(\log n)\) mức. Cũng có \(\Omega(\log n)\) mức đóng góp \(\Omega(n)\). Suy ra:

\[
T(n)=\Theta(n\log n)
\]

### 4.2. Giải bằng định lý Akra–Bazzi

Một công cụ tổng quát cho nhiều truy hồi chia để trị với kích thước con khác nhau là định lý Akra–Bazzi.

Dạng điển hình:

\[
T(x)=\sum_{i=1}^{k}a_iT(b_ix+h_i(x))+g(x)
\]

trong đó các hệ số \(a_i>0\), các tỷ lệ \(0<b_i<1\) là hằng số, các hàm nhiễu h_i bị chặn phù hợp và g thỏa các điều kiện chính quy của định lý.

Ta tìm số p thỏa:

\[
\sum_{i=1}^{k}a_i b_i^p=1
\]

Khi các giả định của định lý được đáp ứng, nghiệm có dạng:

\[
T(x)=\Theta\left(
x^p\left(1+\int_1^x\frac{g(u)}{u^{p+1}}\,du\right)
\right)
\]

Đối với truy hồi:

\[
T(n)=T(n/3)+T(2n/3)+n
\]

ta có \(a_1=a_2=1\), \(b_1=1/3\), \(b_2=2/3\). Phương trình xác định p là:

\[
(1/3)^p+(2/3)^p=1
\]

Chọn p = 1 thỏa mãn:

\[
\frac13+\frac23=1
\]

Với \(g(u)=u\), tích phân là:

\[
\int_1^n\frac{u}{u^2}\,du
=\int_1^n\frac1u\,du
=\ln n
\]

Do đó:

\[
T(n)=\Theta(n(1+\ln n))
=\Theta(n\log n)
\]

Kết quả khớp với phân tích cây đệ quy.

### 4.3. Akra–Bazzi không phải giấy phép cho mọi truy hồi

Định lý tổng quát vẫn có điều kiện. Các tỷ lệ b_i phải là hằng số nằm nghiêm ngặt giữa 0 và 1; số nhánh phải hữu hạn; hàm nhiễu và chi phí cục bộ phải đáp ứng các giả định chính quy.

Không thể đưa trực tiếp nhánh n−1 vào dạng trên bằng cách chọn \(b_i=1\), vì điều kiện yêu cầu \(b_i<1\). Cũng không thể tự động áp dụng khi tỷ lệ phân hoạch thay đổi tùy ý theo dữ liệu hoặc có thể tiến sát 0 hay 1 mà không có cận thống nhất.

Nếu truy hồi không thỏa điều kiện của Akra–Bazzi, hãy quay lại cây đệ quy, khai triển, phép thế hoặc chứng minh cận bằng cách chặn kích thước các nhánh.

## 5. Nhánh không đều nhưng tỷ lệ cố định

Không phải mọi truy hồi có nhánh không đều đều khó giải. Nếu các nhánh có tỷ lệ cố định và giảm theo một hệ số nhỏ hơn 1, ta có thể phân tích chúng khá hệ thống.

Ví dụ:

\[
T(n)=T(n/4)+T(3n/4)+1
\]

Ở đây p vẫn thỏa:

\[
(1/4)^p+(3/4)^p=1
\]

p = 1 là nghiệm vì \(1/4+3/4=1\). Với chi phí cục bộ hằng số \(g(n)=1\), công thức Akra–Bazzi cho:

\[
T(n)=\Theta(n)
\]

Điều này phù hợp với trực giác: cây có tổng số lá tỷ lệ với n trong trường hợp chia các phần theo tỷ lệ cố định và mỗi nút chỉ tốn hằng số.

Nếu thay chi phí cục bộ bằng n:

\[
T(n)=T(n/4)+T(3n/4)+n
\]

thì p vẫn bằng 1, nhưng tích phân trở thành \(\ln n\), nên:

\[
T(n)=\Theta(n\log n)
\]

Cùng cấu trúc nhánh, thay đổi chi phí tại mỗi nút có thể làm bậc thời gian thay đổi.

## 6. Phân hoạch phụ thuộc dữ liệu: cùng truy hồi khái quát, kết quả khác nhau

Một tình huống thường gặp trong thuật toán là chia dãy quanh một pivot. Gọi k là số phần tử rơi vào nhánh trái. Truy hồi có thể viết:

\[
T(n)=T(k)+T(n-k-1)+\Theta(n)
\]

Kích thước k phụ thuộc dữ liệu và cách chọn pivot. Nếu không có bảo đảm về k, không thể giả định hai nhánh có tỷ lệ cố định.

### 6.1. Phân hoạch cân bằng

Nếu mỗi lần phân hoạch tạo hai nhánh có kích thước gần n/2:

\[
T(n)=2T(n/2)+\Theta(n)
\]

Định lý Master áp dụng và cho:

\[
T(n)=\Theta(n\log n)
\]

### 6.2. Phân hoạch lệch

Nếu một nhánh chỉ có một phần tử còn nhánh kia có gần n phần tử:

\[
T(n)=T(n-1)+\Theta(n)
\]

Khai triển tổng chi phí:

\[
n+(n-1)+\cdots+1=\Theta(n^2)
\]

Do đó:

\[
T(n)=\Theta(n^2)
\]

### 6.3. Cần nêu loại bảo đảm

Với quicksort, kết quả có thể được phân tích theo:

- Trường hợp xấu nhất: các phân hoạch liên tục lệch, thời gian \(\Theta(n^2)\).
- Trường hợp tốt nhất: các phân hoạch cân bằng, thời gian \(\Theta(n\log n)\).
- Kỳ vọng: phụ thuộc quy tắc chọn pivot và mô hình đầu vào hoặc ngẫu nhiên nội bộ.

Không nên áp dụng Master cho một truy hồi có k phụ thuộc dữ liệu rồi mặc định k = n/2. Cần chứng minh giả định cân bằng, hoặc phân tích cận xấu nhất và kỳ vọng riêng.

## 7. Khi nào có thể chặn nhánh không đều bằng truy hồi cân bằng?

Đôi khi ta không cần giải chính xác từng nhánh. Nếu có thể chứng minh mỗi bài toán con nhỏ hơn một tỷ lệ cố định của bài toán cha, ta có thể dùng cận.

Giả sử một nút tạo tối đa a bài toán con, mỗi bài toán con có kích thước không vượt \(\rho n\), với \(0<\rho<1\). Độ sâu cây không vượt:

\[
O(\log_{1/\rho}n)
\]

Nếu tổng chi phí cục bộ ở mỗi mức không vượt O(n), tổng thời gian có cận:

\[
O(n\log n)
\]

Đây là một lập luận cận trên dựa trên độ sâu và tổng chi phí từng mức. Nó không tự động cho cận dưới \(\Omega(n\log n)\). Muốn kết luận Θ, cần chứng minh đủ mức thực sự đóng góp chi phí tương ứng.

### 7.1. Tổng kích thước các nhánh có thể lớn hơn n

Không phải lúc nào tổng kích thước bài toán con cũng bằng n. Ví dụ, một thuật toán có thể tạo các bài toán con chồng lấn hoặc sao chép cùng dữ liệu vào nhiều nhánh.

Nếu tổng kích thước các con là \(cn\) với c > 1, tổng chi phí mỗi mức có thể tăng theo hệ số c, thay vì được bảo toàn. Cần tính tổng kích thước hoặc tổng chi phí con theo đúng truy hồi.

Với các thuật toán có bài toán con chồng lấn như quy hoạch động dạng đệ quy thuần, cùng một trạng thái có thể được giải nhiều lần. Khi đó, cây lời gọi có thể tăng rất nhanh dù số trạng thái khác nhau nhỏ hơn nhiều. Memoization hoặc quy hoạch động có thể loại bỏ việc tính lặp.

### 7.2. Chặn dưới cho độ sâu

Nếu mọi nhánh con có kích thước ít nhất \(\lambda n\) với một hằng số \(\lambda>0\) khi còn lớn hơn cơ sở, ta có thể suy ra cây có ít nhất một số mức logarithm trước khi tất cả nhánh kết thúc. Nhưng để suy ra tổng thời gian, còn cần biết số nút và chi phí ở các mức đó.

Chỉ nói “độ sâu là logarithm” chưa đủ để kết luận thời gian là \(n\log n\). Một cây có độ sâu log n nhưng chỉ có một nhánh mỗi mức có thể có tổng chi phí khác hoàn toàn cây có nhiều nút ở mỗi mức.

## 8. Một ví dụ tổng hợp: ba cách chia cùng một bài toán

Giả sử ở mỗi lời gọi, ta cần xử lý dữ liệu với chi phí cục bộ tỷ lệ n.

| Cách chia | Truy hồi | Cây đệ quy | Thời gian |
|---|---|---|---|
| Chia đều thành hai nửa | \(2T(n/2)+n\) | Hai nhánh cân bằng, log n mức | \(\Theta(n\log n)\) |
| Chia lệch theo tỷ lệ 1/3 và 2/3 | \(T(n/3)+T(2n/3)+n\) | Hai nhánh có độ sâu khác nhau nhưng logarithm | \(\Theta(n\log n)\) |
| Mỗi lần giảm một phần tử | \(T(n-1)+n\) | Một đường dài n mức | \(\Theta(n^2)\) |

Hai cách chia đầu có số mức logarithm và tổng chi phí tuyến tính ở nhiều mức. Cách thứ ba có n mức, với chi phí giảm dần từ n về 1, nên tổng là bậc hai.

Đây là lý do hình dạng cây đệ quy quan trọng hơn việc chỉ đếm số lời gọi ở cấp đầu tiên.

## 9. Các công cụ thay thế Master

Khi truy hồi không thuộc dạng chuẩn, chọn công cụ theo cấu trúc thực tế.

### 9.1. Khai triển truy hồi

Phù hợp với truy hồi giảm một đơn vị hoặc một số hạng đơn giản:

\[
T(n)=T(n-1)+f(n)
\]

Khai triển thành tổng:

\[
T(n)=T(1)+\sum_{i=2}^{n}f(i)
\]

Sau đó dùng công thức tổng, so sánh tích phân hoặc cận tiệm cận.

### 9.2. Cây đệ quy

Phù hợp khi có nhiều nhánh với kích thước khác nhau. Tính chi phí tại mỗi nút, tổng chi phí mỗi mức và số mức. Phải xét cả nhánh sâu nhất, nhánh nông nhất và phần cây thực sự được mở rộng.

### 9.3. Phương pháp thế

Đoán một cận rồi chứng minh bằng quy nạp. Với truy hồi không đều, giả thuyết cần bao quát các kích thước con khác nhau. Có thể cần thêm số hạng hiệu chỉnh để bất đẳng thức khép kín.

### 9.4. Akra–Bazzi

Dùng cho nhiều truy hồi chia để trị có số nhánh hữu hạn và các tỷ lệ thu nhỏ cố định khác nhau, với những điều kiện chính quy của định lý. Tìm p từ phương trình tổng trọng số các tỷ lệ lũy thừa bằng 1, sau đó tính tích phân tương ứng.

### 9.5. Chặn bằng truy hồi đơn giản hơn

Nếu không giải được truy hồi chính xác, hãy tìm một truy hồi trên và dưới dễ giải hơn. Ví dụ, nếu mọi nhánh đều không lớn hơn \(\rho n\), có thể xây dựng cận trên theo cây có a nhánh cỡ \(\rho n\). Nếu có một nhánh luôn ít nhất \(\lambda n\), có thể dùng nhánh đó để xây dựng cận dưới khi chi phí cục bộ đủ lớn.

Cần chứng minh quan hệ chặn cho mọi kích thước trong miền xét; không chỉ dựa vào vài trường hợp thử nghiệm.

## 10. Những lỗi thường gặp

**Đặt b = 1 cho truy hồi T(n−1).** Master yêu cầu b > 1 và b là hằng số. Giảm một đơn vị không phải giảm theo tỷ lệ cố định.

**Xem n−1 là xấp xỉ n/b với một b cố định.** Tỷ lệ n/(n−1) phụ thuộc n và tiến về 1, không thỏa giả định chuẩn.

**Gộp hai nhánh khác kích thước thành hai nhánh n/2.** Làm vậy thay đổi cây đệ quy và có thể thay đổi kết quả, nhất là khi phân hoạch phụ thuộc dữ liệu.

**Cho rằng mọi truy hồi có nhánh không đều đều không giải được.** Nếu các tỷ lệ con cố định và thỏa điều kiện, Akra–Bazzi có thể áp dụng.

**Áp dụng Akra–Bazzi cho nhánh có tỷ lệ bằng 1.** Điều kiện \(0<b_i<1\) bị vi phạm với nhánh n−1.

**Chỉ xét độ sâu cây.** Thời gian còn phụ thuộc số nút và chi phí cục bộ ở mỗi mức.

**Chỉ xét tổng kích thước các con.** Cần kiểm tra các nhánh có chồng lấn, có tạo bản sao hay không và tổng chi phí thực sự ở mỗi nút.

**Bỏ qua điều kiện cơ sở và làm tròn.** Floor, ceiling và các kích thước nhỏ cần được xử lý trong chứng minh hoặc được chặn bằng hằng số phù hợp.

**Kết luận Θ từ một cận trên.** Cây đệ quy cho cận trên chưa chắc đã cho cận dưới; cần chứng minh cả hai phía.

**Áp dụng kết quả trung bình cho mọi đầu vào.** Nếu phân hoạch phụ thuộc pivot hoặc dữ liệu, phải phân biệt trường hợp xấu nhất, tốt nhất và kỳ vọng theo mô hình xác suất.

## 11. Quy trình chọn phương pháp giải truy hồi

Khi gặp một truy hồi mới, hãy làm theo thứ tự:

1. **Viết chính xác kích thước từng lời gọi con.** Không rút gọn n−1 thành n/2 hoặc các nhánh khác nhau thành một kích thước chung.
2. **Xác định số nhánh.** Số lời gọi có cố định không, hay phụ thuộc n và dữ liệu?
3. **Kiểm tra tỷ lệ giảm.** Mỗi nhánh có dạng \(b_i n\) với \(0<b_i<1\) cố định không?
4. **Tách chi phí cục bộ.** Tính phân hoạch, sao chép, cấp phát, kết hợp và các thao tác khác.
5. **Nếu giảm một lượng cố định:** khai triển thành tổng hoặc dùng phép thế.
6. **Nếu có tỷ lệ cố định không đều:** cân nhắc Akra–Bazzi hoặc cây đệ quy.
7. **Nếu kích thước phụ thuộc dữ liệu:** xác định cận cho cách chia ở từng trường hợp, rồi phân tích tốt nhất, xấu nhất hoặc kỳ vọng.
8. **Tính độ sâu và tổng chi phí các mức.** Không suy ra thời gian chỉ từ độ sâu.
9. **Chứng minh cả cận trên và cận dưới** nếu muốn kết luận Θ.
10. **Kiểm tra điều kiện cơ sở và làm tròn.** Nêu rõ miền n và quy ước kích thước bài toán con.

Một bảng quyết định nhanh:

| Dạng truy hồi | Công cụ nên thử trước |
|---|---|
| \(aT(n/b)+f(n)\), b > 1 cố định | Master |
| \(T(n-1)+f(n)\) | Khai triển thành tổng |
| \(\sum_i T(b_i n)+f(n)\), các b_i cố định trong (0,1) | Akra–Bazzi hoặc cây đệ quy |
| \(T(k(n))+T(n-k(n))+f(n)\) với k phụ thuộc dữ liệu | Cận phân hoạch, cây đệ quy, phép thế |
| Nhiều nhánh chồng lấn trạng thái | Truy hồi, cây lời gọi và phân tích memoization |
| Kích thước con không có cận giảm rõ ràng | Xây dựng hàm đo tiến triển hoặc cận trên/dưới mới |

## 12. Bài tập tự kiểm tra

**Bài 1.** Vì sao truy hồi \(T(n)=T(n-1)+1\) không thuộc dạng chuẩn của định lý Master?

**Bài 2.** Khai triển truy hồi \(T(n)=T(n-1)+n\), với \(T(1)=1\), và xác định bậc tăng trưởng.

**Bài 3.** Với \(T(n)=T(n/3)+T(2n/3)+n\), hãy tìm p trong phương trình Akra–Bazzi và xác định nghiệm tiệm cận.

**Bài 4.** Một thuật toán phân hoạch dãy thành hai phần có kích thước k và n−k−1. Vì sao không thể kết luận ngay thời gian là \(\Theta(n\log n)\)?

**Bài 5.** Nếu mọi nhánh con có kích thước không vượt quá \(2n/3\), ta có thể kết luận điều gì về độ sâu cây đệ quy?

**Bài 6.** Một cây đệ quy có độ sâu \(\Theta(\log n)\). Vì sao điều đó chưa đủ để kết luận thời gian \(\Theta(n\log n)\)?

**Bài 7.** Khi nào có thể dùng Akra–Bazzi cho truy hồi có các nhánh không đều? Nêu một điều kiện quan trọng khiến truy hồi T(n−1) không phù hợp.

**Bài 8.** So sánh truy hồi \(2T(n/2)+n\) và \(T(n/3)+T(2n/3)+n\). Vì sao cả hai có thể có nghiệm \(\Theta(n\log n)\) dù chỉ truy hồi thứ nhất thuộc dạng Master chuẩn?

### Gợi ý đáp án

1. Chỉ có một nhánh kích thước n−1. Không tồn tại hằng số b > 1 sao cho n−1 = n/b với mọi n; tỷ lệ n/(n−1) phụ thuộc n và tiến về 1.
2. \(T(n)=T(1)+\sum_{i=2}^{n}i\), nên \(T(n)=\Theta(n^2)\).
3. p = 1 vì \(1/3+2/3=1\). Với g(n)=n, tích phân là \(\ln n\), nên \(T(n)=\Theta(n\log n)\).
4. k có thể thay đổi theo dữ liệu. Nếu k gần n/2 thì cây cân bằng; nếu k gần 1 thì truy hồi gần \(T(n-1)+\Theta(n)\), có thể là \(\Theta(n^2)\).
5. Độ sâu không vượt \(O(\log_{3/2}n)=O(\log n)\), vì kích thước lớn nhất trên mỗi đường giảm ít nhất theo tỷ lệ 2/3.
6. Tổng thời gian còn phụ thuộc số nút và chi phí tại mỗi nút. Một cây chỉ có một nhánh ở mỗi mức vẫn có thể sâu log n nhưng tổng công việc chỉ là O(log n) nếu mỗi nút tốn hằng số.
7. Các tỷ lệ con phải là hằng số trong khoảng (0,1), số nhánh hữu hạn và các điều kiện chính quy khác phải được thỏa. T(n−1) tương ứng với tỷ lệ tiến đến 1, không phải một hệ số thu nhỏ cố định nhỏ hơn 1.
8. Cả hai đều có chi phí tuyến tính mỗi mức và số mức logarithm. Truy hồi thứ nhất chia đều nên dùng Master; truy hồi thứ hai có hai tỷ lệ cố định không đều, có thể giải bằng Akra–Bazzi hoặc cây đệ quy.

## Kết luận

Định lý Master áp dụng trực tiếp cho truy hồi chia để trị có số nhánh cố định và các bài toán con cùng giảm theo một tỷ lệ cố định lớn hơn 1. Truy hồi T(n−1) có độ sâu tuyến tính, còn các nhánh không đều có thể cần cây đệ quy, khai triển, phép thế hoặc định lý Akra–Bazzi.

Hãy giữ nguyên kích thước thật của từng bài toán con, xác định cách chúng giảm qua các mức và tính chi phí cục bộ đầy đủ. Nếu các tỷ lệ con cố định nhưng khác nhau, công cụ tổng quát có thể cho kết quả gọn. Nếu phân hoạch phụ thuộc dữ liệu, cần chứng minh giới hạn của phân hoạch trước khi kết luận thời gian tốt nhất, xấu nhất hoặc trung bình.
