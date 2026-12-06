# Viết hàm chi phí trước khi rút gọn bằng ký hiệu tiệm cận

*Chương: Thực hành tổng hợp*

Khi phân tích thời gian chạy, ta thường muốn kết luận một thuật toán có độ phức tạp \(O(n)\), \(O(n\log n)\) hay \(O(n^2)\). Nhưng để đi đến kết luận đó một cách có căn cứ, trước hết cần lập **hàm chi phí** từ các thao tác mà chương trình thực hiện. Hàm này mô tả số thao tác theo kích thước đầu vào, giữ lại các thành phần cần thiết để kiểm tra cách đếm, rồi mới rút gọn bằng ký hiệu tiệm cận.

Quy trình đúng có hai giai đoạn:

1. **Mô hình hóa và đếm:** xác định kích thước đầu vào, đơn vị chi phí, số lần thực hiện từng thao tác và các giả định.
2. **Rút gọn tiệm cận:** cộng các thành phần, dùng tổng hữu hạn hoặc hệ thức truy hồi để có biểu thức \(T(n)\), sau đó mới bỏ hằng số và các số hạng bậc thấp.

Ví dụ, với vòng lặp chạy \(n\) lần, không nên chỉ nhìn thấy một vòng lặp rồi ghi ngay \(O(n)\). Hãy đếm số lần khởi tạo, kiểm tra điều kiện, thực hiện thân vòng lặp, cập nhật biến và thoát. Nếu thân vòng lặp có chi phí phụ thuộc \(i\), cần tính tổng chi phí của từng lần lặp thay vì nhân \(n\) với một hằng số.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Việc lập hàm chi phí tường minh là bước nối giữa mã giả, mô hình tính toán và kết luận tiệm cận.

## 1. Hàm chi phí là gì?

Hàm chi phí \(T(n)\) mô tả lượng tài nguyên mà thuật toán sử dụng khi kích thước đầu vào là \(n\). Trong bài học này, ta chủ yếu xét số thao tác cơ bản làm đại diện cho thời gian chạy.

Một hàm chi phí có thể chứa:

- Số lần gán biến.
- Số lần so sánh.
- Số lần tăng hoặc giảm bộ đếm.
- Số phép toán số học.
- Số lần truy cập phần tử hoặc trường dữ liệu.
- Chi phí gọi hàm và trả về.
- Chi phí của các lời gọi đệ quy.

Không phải lúc nào cũng cần đếm mọi thao tác máy ở mức chi tiết nhất. Điều quan trọng là chọn một mô hình nhất quán, nêu rõ thao tác nào được xem là đơn vị hoặc có chi phí riêng, rồi áp dụng cùng mô hình cho toàn bộ phân tích.

Ví dụ, nếu coi phép cộng, phép so sánh và phép gán đều có chi phí hằng số, ta có thể gom chúng vào các hằng số \(c_1,c_2,\ldots\). Nếu phép toán trên số nguyên lớn có độ dài bit thay đổi, cần dùng chi phí phụ thuộc kích thước toán hạng thay vì xem mọi phép cộng là hằng số.

## 2. Xác định kích thước đầu vào trước khi đếm

Biến \(n\) phải đại diện cho kích thước đầu vào, không nhất thiết là giá trị số học của một biến.

Ví dụ:

- Với mảng, \(n\) thường là số phần tử.
- Với chuỗi, \(n\) thường là số ký tự hoặc byte.
- Với đồ thị, cần ít nhất số đỉnh \(V\) và số cạnh \(E\).
- Với ma trận, có thể cần hai kích thước \(m,n\).
- Với số nguyên rất lớn, kích thước tự nhiên là số bit \(b=\lfloor\log_2|x|\rfloor+1\), không phải giá trị \(|x|\).
- Với cây, kích thước có thể là số nút, chiều cao hoặc cả hai nếu thuật toán phụ thuộc cấu trúc.

Nếu đầu vào có nhiều tham số, hàm chi phí nên giữ chúng:

\[
T(n,m),\qquad T(V,E),\qquad T(m,n).
\]

Chỉ khi có quan hệ giữa các tham số hoặc muốn xét một họ đầu vào cụ thể mới thay chúng bằng một biến. Chẳng hạn, đồ thị đơn có \(E=O(V^2)\), nhưng đồ thị thưa có thể có \(E=O(V)\). Ghi \(T(V,E)\) trước sẽ giữ được thông tin này.

## 3. Chọn mô hình chi phí

Trước khi đếm, hãy quyết định điều gì được tính là một thao tác.

**Mô hình phép toán cơ bản:** mỗi phép gán, so sánh, cộng, truy cập mảng hoặc phép toán khác được gán chi phí hằng số. Ta có thể đặt:

\[
\operatorname{cost}(\text{assignment})=c_a,
\quad
\operatorname{cost}(\text{comparison})=c_c,
\]

\[
\operatorname{cost}(\text{addition})=c_+,
\quad
\operatorname{cost}(\text{array access})=c_m.
\]

**Mô hình RAM:** một số thao tác trên từ máy có độ dài cố định được xem là \(O(1)\). Mô hình này phù hợp khi dữ liệu và toán hạng nằm trong phạm vi từ máy.

**Mô hình bit:** chi phí phụ thuộc số bit của toán hạng. Ví dụ, cộng hai số nguyên \(b\) bit cần \(O(b)\) thao tác bit theo thuật toán thông thường.

**Mô hình I/O:** khi dữ liệu lớn hơn bộ nhớ chính, cần đếm số khối dữ liệu truyền giữa các tầng lưu trữ.

Một phân tích chỉ có ý nghĩa khi kết luận phù hợp với mô hình đã chọn. Không nên đếm phép cộng số nguyên lớn như hằng số trong mô hình bit nếu độ dài số tăng theo \(n\).

## 4. Viết hàm chi phí từ mã giả

Với mỗi đoạn mã, có thể dùng bảng:

| Thành phần | Số lần thực hiện | Chi phí mỗi lần | Tổng chi phí |
|---|---:|---:|---:|
| Khởi tạo | \(N_0(n)\) | \(c_0\) | \(c_0N_0(n)\) |
| Kiểm tra điều kiện | \(N_1(n)\) | \(c_1\) | \(c_1N_1(n)\) |
| Thân vòng lặp | \(N_2(n)\) | \(c_2\) | \(c_2N_2(n)\) |
| Cập nhật | \(N_3(n)\) | \(c_3\) | \(c_3N_3(n)\) |
| Kết thúc/trả về | \(N_4(n)\) | \(c_4\) | \(c_4N_4(n)\) |

Khi đó:

\[
T(n)=\sum_{j=0}^{4}c_jN_j(n).
\]

Các \(c_j\) là hằng số dương theo mô hình. Các \(N_j(n)\) là số lần thực hiện thao tác, được suy ra từ cấu trúc chương trình.

Không cần phải có một hằng số riêng cho mọi lệnh nếu nhiều thao tác có thể gom nhóm. Bảng giúp tránh bỏ sót và làm rõ vì sao mỗi số hạng xuất hiện.

## 5. Ví dụ 1: một vòng lặp tuyến tính

Xét mã giả:

~~~text
sum = 0
for i = 1 to n:
    sum = sum + A[i]
return sum
~~~

Giả sử:

- Gán khởi tạo tổng tốn \(c_0\).
- Khởi tạo \(i=1\) tốn \(c_1\).
- Mỗi lần kiểm tra điều kiện tốn \(c_2\).
- Thân vòng lặp gồm truy cập, cộng và gán, tổng chi phí \(c_3\).
- Mỗi lần tăng \(i\) tốn \(c_4\).
- Trả về tốn \(c_5\).

Với quy ước vòng lặp kiểm tra điều kiện thêm một lần khi kết thúc:

| Thao tác | Số lần |
|---|---:|
| Gán tổng ban đầu | 1 |
| Khởi tạo \(i=1\) | 1 |
| Kiểm tra điều kiện | \(n+1\) |
| Thân vòng lặp | \(n\) |
| Tăng \(i\) | \(n\) |
| Trả về | 1 |

Hàm chi phí:

\[
T(n)=c_0+c_1+c_2(n+1)+c_3n+c_4n+c_5.
\]

Thu gọn đại số:

\[
T(n)=(c_2+c_3+c_4)n
+(c_0+c_1+c_2+c_5).
\]

Vì các chi phí là hằng số dương:

\[
T(n)=\Theta(n).
\]

Điểm quan trọng là ta chỉ kết luận \(\Theta(n)\) sau khi đã xác định thân vòng lặp có chi phí hằng số.

## 6. Vòng lặp có thân phụ thuộc chỉ số

Xét:

~~~text
for i = 1 to n:
    process(i)
~~~

Giả sử thao tác xử lý ở lượt \(i\) tốn \(i\) đơn vị công việc, chẳng hạn xử lý lần lượt \(i\) phần tử đầu tiên. Tổng chi phí thân vòng lặp không phải \(cn\), mà là:

\[
T_{\mathrm{body}}(n)
=c\sum_{i=1}^{n}i.
\]

Dùng công thức:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}2,
\]

ta được:

\[
T_{\mathrm{body}}(n)
=c\frac{n(n+1)}2
=\Theta(n^2).
\]

Nếu chỉ nhìn thấy một vòng lặp rồi kết luận tuyến tính, ta đã bỏ qua chi phí tăng dần của thân vòng lặp.

## 7. Ví dụ 2: hai vòng lặp lồng nhau độc lập

Xét:

~~~text
for i = 1 to n:
    for j = 1 to m:
        work()
~~~

Thân được gọi \(m\) lần với mỗi giá trị \(i\), và có \(n\) giá trị \(i\). Tổng số lần gọi:

\[
N_{\mathrm{work}}(n,m)
=\sum_{i=1}^{n}\sum_{j=1}^{m}1
=nm.
\]

Nếu chi phí thân là \(c_w\):

\[
T_{\mathrm{body}}(n,m)=c_wnm.
\]

Các chi phí kiểm tra và cập nhật vòng lặp có bậc không vượt quá \(nm+n+m\), nên:

\[
T(n,m)=\Theta(nm)
\]

khi cả hai tham số có thể tăng.

Nếu \(m=n\), ta có \(\Theta(n^2)\). Nếu \(m\) là hằng số độc lập với \(n\), chi phí theo \(n\) là \(\Theta(n)\). Vì vậy, giữ hai tham số đến khi hiểu quan hệ giữa chúng là rất quan trọng.

## 8. Ví dụ 3: vòng lặp tam giác

Xét:

~~~text
for i = 1 to n:
    for j = 1 to i:
        work()
~~~

Với mỗi \(i\), vòng trong chạy \(i\) lần. Tổng số lần gọi thân:

\[
N_{\mathrm{work}}(n)
=\sum_{i=1}^{n}i
=\frac{n(n+1)}2.
\]

Nếu mỗi lần gọi có chi phí \(c_w\):

\[
T_{\mathrm{body}}(n)
=c_w\frac{n(n+1)}2.
\]

Các thao tác điều khiển vòng lặp cũng có tổng số lần cùng bậc \(n^2\). Vì thế:

\[
\boxed{T(n)=\Theta(n^2).}
\]

Không được tính vòng trong là chạy \(n\) lần ở mọi vòng ngoài; giới hạn trên của \(j\) thay đổi theo \(i\).

## 9. Ví dụ 4: vòng lặp phụ thuộc theo cấp số nhân

Xét:

~~~text
i = 1
while i <= n:
    work()
    i = 2 * i
~~~

Sau \(k\) lần cập nhật:

\[
i=2^k.
\]

Vòng lặp dừng khi \(2^k>n\). Số lần thân thực hiện là:

\[
k=\lfloor\log_2 n\rfloor+1.
\]

Nếu mỗi vòng có chi phí hằng số \(c\), hàm chi phí có dạng:

\[
T(n)=c_0+c_1(\lfloor\log_2n\rfloor+1)+c_2(\lfloor\log_2n\rfloor+1)+c_3,
\]

với các hằng số biểu diễn khởi tạo, kiểm tra, thân, cập nhật và kết thúc. Do đó:

\[
\boxed{T(n)=\Theta(\log n).}
\]

Đây là ví dụ mà số vòng lặp được suy ra bằng cách giải bất đẳng thức trên giá trị biến, không phải bằng cách đếm từ 1 đến \(n\).

## 10. Ví dụ 5: vòng lặp lồng nhau nhưng tổng chỉ tuyến tính

Xét:

~~~text
i = 1
while i <= n:
    for j = 1 to i:
        work()
    i = 2 * i
~~~

Các giá trị của \(i\) là:

\[
1,2,4,8,\ldots,2^k\le n.
\]

Tổng số lần gọi thân:

\[
1+2+4+\cdots+2^k
=2^{k+1}-1.
\]

Vì \(2^k\le n<2^{k+1}\):

\[
2^{k+1}-1<2n+1.
\]

Tổng cũng ít nhất là \(n\) theo bậc, nên:

\[
\boxed{T(n)=\Theta(n).}
\]

Hai vòng lặp lồng nhau không tự động tạo ra \(O(n^2)\). Phải tính tổng số lần thân thực sự được thực hiện.

## 11. Ví dụ 6: vòng ngoài tuyến tính, vòng trong logarithmic

Xét:

~~~text
for i = 1 to n:
    j = 1
    while j <= n:
        work()
        j = 2 * j
~~~

Vòng trong chạy \(\lfloor\log_2n\rfloor+1\) lần cho mỗi \(i\). Có \(n\) vòng ngoài:

\[
N_{\mathrm{work}}(n)
=n(\lfloor\log_2n\rfloor+1).
\]

Vì thế:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

Ở đây vòng lặp trong được khởi tạo lại cho mỗi vòng ngoài, nên chi phí logarithmic được nhân với \(n\).

## 12. Vòng lặp giảm dần

Xét:

~~~text
i = n
while i > 0:
    work()
    i = floor(i / 2)
~~~

Giá trị của \(i\) xấp xỉ:

\[
n,\frac n2,\frac n4,\ldots,1.
\]

Sau \(k\) lần chia đôi, giá trị không vượt \(n/2^k\). Vòng dừng sau \(\Theta(\log n)\) bước:

\[
T(n)=\Theta(\log n).
\]

Nếu cập nhật bằng phép trừ 1 thay vì chia đôi, số vòng là \(n\), dẫn đến \(\Theta(n)\). Cần phân tích đúng phép cập nhật.

## 13. Lệnh điều kiện và các trường hợp đầu vào

Xét:

~~~text
if condition(A):
    branch_one()
else:
    branch_two()
~~~

Gọi:

- \(C(n)\): chi phí kiểm tra điều kiện.
- \(T_1(n)\): chi phí nhánh một.
- \(T_2(n)\): chi phí nhánh hai.

Với một đầu vào cụ thể:

\[
T(n)=C(n)+
\begin{cases}
T_1(n),&\text{nếu điều kiện đúng},\\
T_2(n),&\text{nếu điều kiện sai}.
\end{cases}
\]

Worst-case:

\[
T_{\mathrm{worst}}(n)
=C(n)+\max\{T_1(n),T_2(n)\}.
\]

Best-case:

\[
T_{\mathrm{best}}(n)
=C(n)+\min\{T_1(n),T_2(n)\}
\]

trong trường hợp cả hai nhánh đều có thể xảy ra với kích thước \(n\) đang xét.

Average-case cần xác suất hoặc phân phối đầu vào:

\[
\mathbb E[T(n)]
=C(n)+p(n)T_1(n)
+(1-p(n))T_2(n),
\]

nếu \(p(n)\) là xác suất nhánh một được chọn và các chi phí được xác định theo mô hình tương ứng.

Không được tự lấy trung bình cộng hai nhánh nếu không có giả định xác suất.

## 14. Vòng lặp có break hoặc return sớm

Xét tìm kiếm tuyến tính:

~~~text
for i = 1 to n:
    if A[i] == target:
        return i
return NOT_FOUND
~~~

Nếu phần tử cần tìm nằm ở vị trí đầu tiên, chỉ cần một lần kiểm tra phần tử. Nếu không có phần tử nào khớp, thuật toán kiểm tra cả \(n\) phần tử.

Vì vậy:

\[
T_{\mathrm{best}}(n)=\Theta(1),
\qquad
T_{\mathrm{worst}}(n)=\Theta(n).
\]

Nếu mục tiêu là average-case, cần biết xác suất vị trí xuất hiện hoặc xác suất không xuất hiện. Chẳng hạn, nếu target chắc chắn xuất hiện và mỗi vị trí có xác suất như nhau, số phép kiểm tra kỳ vọng là:

\[
\mathbb E[K]=\frac{1+2+\cdots+n}{n}
=\frac{n+1}{2}
=\Theta(n).
\]

## 15. Vòng lặp với chi phí thân thay đổi

Xét:

~~~text
for i = 1 to n:
    process_prefix(A, i)
~~~

Giả sử thao tác xử lý ở lượt \(i\) tốn \(ai+b\) thao tác. Khi đó:

\[
T(n)=c_0+\sum_{i=1}^{n}(ai+b)+c_1n+c_2,
\]

trong đó \(c_0,c_1,c_2\) gom các chi phí điều khiển và kết thúc.

Khai triển:

\[
T(n)=c_0
+a\sum_{i=1}^{n}i
+bn+c_1n+c_2.
\]

Thay tổng:

\[
T(n)=\frac a2n(n+1)+(b+c_1)n+(c_0+c_2).
\]

Nếu \(a>0\):

\[
T(n)=\Theta(n^2).
\]

Viết tổng trước giúp xác định đúng nguồn gốc của số hạng bậc hai.

## 16. Tổng hữu hạn thường gặp

Một số công thức thường dùng khi lập hàm chi phí:

| Dãy | Tổng | Bậc tiệm cận |
|---|---|---|
| \(1+1+\cdots+1\) (\(n\) số hạng) | \(n\) | \(\Theta(n)\) |
| \(1+2+\cdots+n\) | \(\frac{n(n+1)}2\) | \(\Theta(n^2)\) |
| \(1^2+2^2+\cdots+n^2\) | \(\frac{n(n+1)(2n+1)}6\) | \(\Theta(n^3)\) |
| \(1+2+4+\cdots+2^k\) | \(2^{k+1}-1\) | \(\Theta(2^k)\) |
| \(1+\frac12+\cdots+\frac1n\) | \(H_n\) | \(\Theta(\log n)\) |
| \(\sum_{i=1}^{n}i\log i\) | Không cần dạng đóng để lấy bậc | \(\Theta(n^2\log n)\) |

Khi tổng khó tính chính xác, có thể dùng so sánh, tích phân hoặc cận trên/cận dưới để xác định bậc. Nhưng cần giữ tổng ở dạng rõ ràng trước khi áp dụng phương pháp rút gọn.

## 17. Vòng lặp lồng nhau với giới hạn phụ thuộc

Xét:

~~~text
for i = 1 to n:
    for j = 1 to i:
        for k = 1 to j:
            work()
~~~

Số lần gọi thân:

\[
N(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}\sum_{k=1}^{j}1.
\]

Tính tổng trong cùng:

\[
\sum_{k=1}^{j}1=j.
\]

Do đó:

\[
N(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}j
=\sum_{i=1}^{n}\frac{i(i+1)}2.
\]

Khai triển:

\[
N(n)=\frac12\left(\sum_{i=1}^{n}i^2+\sum_{i=1}^{n}i\right).
\]

Vì tổng bình phương có bậc \(\Theta(n^3)\):

\[
\boxed{N(n)=\Theta(n^3).}
\]

Đây là cách phân tích có hệ thống cho ba vòng lặp có giới hạn phụ thuộc, thay vì đếm số vòng ngoài rồi nhân máy móc.

## 18. Đệ quy: viết recurrence trước khi giải

Với thuật toán đệ quy, hàm chi phí thường được mô tả bằng hệ thức truy hồi.

Ví dụ đếm từ \(n\) về 1:

~~~text
countdown(n):
    if n <= 0:
        return
    work()
    countdown(n - 1)
~~~

Với \(n>0\):

\[
T(n)=T(n-1)+c,
\qquad T(0)=c_0.
\]

Khai triển:

\[
T(n)=T(0)+cn.
\]

Vì vậy:

\[
T(n)=\Theta(n).
\]

Điều quan trọng là lập recurrence từ số lời gọi con và chi phí ngoài lời gọi. Không được giải recurrence trước khi xác định đúng cấu trúc đệ quy.

## 19. Chia để trị và recurrence

Xét thuật toán chia bài toán thành hai phần bằng nhau, giải cả hai rồi kết hợp trong thời gian tuyến tính:

~~~text
divide_solve(n):
    if n <= 1:
        return
    divide_solve(n / 2)
    divide_solve(n / 2)
    combine(n)
~~~

Hàm chi phí:

\[
T(n)=2T(n/2)+cn,
\qquad T(1)=d.
\]

Có thể dùng cây đệ quy:

- Mức 0 có chi phí \(cn\).
- Mức 1 có hai nút, mỗi nút chi phí \(cn/2\), tổng vẫn \(cn\).
- Mỗi mức có tổng chi phí \(cn\).
- Có \(\log_2 n\) mức trước khi đạt lá.

Tổng:

\[
T(n)=cn\log_2n+O(n)
=\Theta(n\log n).
\]

Đây là một ví dụ cho thấy hàm chi phí cần được lập đầy đủ từ số bài toán con và chi phí kết hợp.

## 20. Chi phí đệ quy không chỉ là thân hàm

Khi phân tích hàm đệ quy, cần tính:

- Số lời gọi con.
- Kích thước mỗi bài toán con.
- Chi phí chia đầu vào.
- Chi phí kết hợp kết quả.
- Chi phí kiểm tra điều kiện dừng.
- Chi phí tạo stack frame và lưu trạng thái nếu mô hình có tính đến.

Ví dụ, nếu một hàm tạo hai lời gọi con nhưng chỉ một nhánh được thực hiện theo điều kiện, recurrence worst-case và best-case có thể khác nhau.

Nếu hai lời gọi con chạy song song, work cộng chi phí của cả hai; depth đi theo nhánh dài nhất cộng phần kết hợp phụ thuộc. Không dùng cùng một recurrence cho work và depth nếu mô hình là song song.

## 21. Chi phí truy cập cấu trúc dữ liệu

Một dòng lệnh có thể không có chi phí hằng số trong mọi cấu trúc dữ liệu.

Ví dụ:

- Truy cập phần tử mảng theo chỉ số thường là \(O(1)\) trong mô hình RAM.
- Tìm một phần tử trong danh sách liên kết là \(O(n)\).
- Tìm kiếm trong cây tìm kiếm cân bằng là \(O(\log n)\).
- Thêm vào hash table thường \(O(1)\) kỳ vọng, nhưng worst-case có thể \(O(n)\) theo cách triển khai và giả định băm.

Xét:

~~~text
for i = 1 to n:
    search_in_linked_list(L, key[i])
~~~

Nếu mỗi lần tìm kiếm phải duyệt tối đa \(n\) nút, tổng worst-case:

\[
T(n)=n\cdot O(n)=O(n^2).
\]

Nếu nhầm thao tác tìm kiếm là \(O(1)\), hàm chi phí sẽ sai ngay từ bước đếm thân vòng lặp.

## 22. Phân tích bộ nhớ song song với thời gian

Hàm chi phí thời gian \(T(n)\) không mô tả đầy đủ tài nguyên. Cần có hàm không gian \(S(n)\) hoặc \(M(n)\) riêng.

Không gian có thể gồm:

- Bộ nhớ lưu đầu vào.
- Bộ nhớ lưu đầu ra.
- Biến và cấu trúc dữ liệu phụ.
- Stack đệ quy.
- Bộ đệm hoặc hàng đợi.
- Bản sao dữ liệu được tạo trong các bước trung gian.

Ví dụ, thuật toán merge sort có thời gian \(\Theta(n\log n)\) theo mô hình phép toán so sánh và thường cần \(\Theta(n)\) bộ nhớ phụ cho mảng trộn, cùng stack đệ quy \(O(\log n)\).

Nếu chỉ báo \(T(n)\), ta chưa thể kết luận thuật toán phù hợp với giới hạn bộ nhớ.

## 23. Best-case, worst-case và average-case trong hàm chi phí

Với một kích thước \(n\), có thể có nhiều đầu vào khác nhau. Gọi \(T(I)\) là chi phí trên instance \(I\).

Worst-case:

\[
T_{\mathrm{worst}}(n)
=\max_{|I|=n}T(I).
\]

Best-case:

\[
T_{\mathrm{best}}(n)
=\min_{|I|=n}T(I).
\]

Average-case theo phân phối \(D_n\):

\[
T_{\mathrm{avg}}(n)
=\mathbb E_{I\sim D_n}[T(I)].
\]

Average-case không được xác định chỉ từ mã giả; cần nêu phân phối đầu vào. Một thuật toán có worst-case \(\Theta(n^2)\) vẫn có thể có average-case \(\Theta(n\log n)\) dưới một phân phối phù hợp, nhưng phải chứng minh hoặc phân tích theo mô hình đó.

## 24. Rút gọn hàm chi phí bằng ký hiệu tiệm cận

Sau khi lập được hàm chi phí, ta mới rút gọn.

Ví dụ:

\[
T(n)=7n^2+4n\log n+12n+9.
\]

Khi \(n\) đủ lớn, số hạng \(n^2\) tăng nhanh hơn \(n\log n\), \(n\) và hằng số. Vì thế:

\[
T(n)=\Theta(n^2).
\]

Nếu:

\[
T(n)=3n\log n+100n+500,
\]

thì:

\[
T(n)=\Theta(n\log n).
\]

Việc bỏ hằng số và số hạng bậc thấp chỉ phục vụ mô tả tốc độ tăng khi \(n\) lớn. Các thành phần đó vẫn có thể quan trọng với đầu vào nhỏ hoặc khi so sánh hiệu năng thực tế.

## 25. Quy tắc rút gọn cần nhớ

Với các hàm không âm và \(n\) đủ lớn:

- \(an+b=\Theta(n)\) nếu \(a>0\).
- \(an^2+bn+c=\Theta(n^2)\) nếu \(a>0\).
- \(n^2+n\log n=\Theta(n^2)\).
- \(n\log n+n=\Theta(n\log n)\).
- \(\log_a n=\Theta(\log_b n)\) với \(a,b>1\) cố định.
- \(n^k=o(n^{k+1})\) với \(k\) cố định.
- \(a^n\) tăng nhanh hơn mọi đa thức \(n^k\) khi \(a>1\) cố định.

Khi rút gọn, cần kiểm tra hệ số của số hạng đầu có thực sự dương và không triệt tiêu. Với hàm chi phí số thao tác, các số hạng thường không âm nên số hạng bậc cao nhất chi phối.

## 26. Vì sao không rút gọn quá sớm?

Nếu nhìn đoạn mã:

~~~text
for i = 1 to n:
    for j = 1 to i:
        work()
~~~

và rút gọn ngay thành \(O(n^2)\), kết luận có thể đúng, nhưng ta chưa chứng minh được:

- Tổng số lần thân thực hiện.
- Chi phí kiểm tra vòng trong.
- Có thao tác nào phụ thuộc chỉ số không.
- Cận là worst-case hay mọi đầu vào.
- Có nhiều tham số hay không.

Viết:

\[
T(n)=c_0+\sum_{i=1}^{n}(c_1+c_2i+c_3)
\]

giúp thấy rõ mỗi vòng ngoài có chi phí \(c_2i\) và tổng là bậc hai. Hàm tường minh cũng dễ sửa khi thân vòng lặp được thay đổi.

## 27. Sai lầm thường gặp khi lập hàm chi phí

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ đếm số vòng ngoài | Bỏ qua số lần chạy của vòng trong | Viết tổng lồng nhau |
| Xem thân vòng lặp luôn có chi phí hằng số | Bỏ qua thao tác phụ thuộc chỉ số hoặc cấu trúc dữ liệu | Phân tích riêng chi phí thân |
| Bỏ qua lần kiểm tra cuối | Sai hàm chính xác, đôi khi sai phân tích nhỏ | Đếm \(n+1\) lần kiểm tra cho vòng chuẩn |
| Nhầm giới hạn phụ thuộc với giới hạn cố định | Tính sai số lần thực hiện | Viết cận của mỗi vòng theo biến ngoài |
| Nhân số lần gọi với chi phí trung bình không có căn cứ | Sai average-case | Nêu phân phối hoặc dùng worst-case |
| Rút gọn trước khi cộng các số hạng | Khó kiểm tra hoặc bỏ sót thành phần | Lập hàm đầy đủ rồi mới rút gọn |
| Xem tìm kiếm trong cấu trúc dữ liệu là \(O(1)\) | Có thể đánh giá thấp thời gian | Dùng chi phí đúng của thao tác |
| Dùng \(n\) làm kích thước cho mọi loại đầu vào | Bỏ qua tham số quan trọng | Giữ \(n,m,V,E,b\) khi cần |
| Dùng mô hình RAM cho số nguyên tùy ý | Bỏ qua bit growth | Dùng bit complexity |
| Đồng nhất thời gian và bộ nhớ | Bỏ sót tài nguyên | Lập \(T(n)\) và \(S(n)\) riêng |
| Coi mọi vòng lặp lồng nhau là bình phương | Sai với tổng hình học hoặc giới hạn phụ thuộc | Tính tổng thực tế |
| Nhầm worst-case với average-case | Kết luận không đúng phạm vi | Ghi rõ loại phân tích và giả định |

## 28. Quy trình thực hành từ mã giả đến ký hiệu tiệm cận

Với mỗi thuật toán, thực hiện theo thứ tự:

1. **Mô tả đầu vào.** Xác định \(n\), \(m\), \(V\), \(E\), độ dài bit hoặc các tham số cần thiết.
2. **Chọn mô hình.** RAM, bit, I/O hay mô hình chi phí khác.
3. **Chọn thao tác cơ bản.** Gán, so sánh, cộng, truy cập, gọi hàm hoặc phép toán có trọng số.
4. **Đánh dấu cấu trúc.** Tuần tự, vòng lặp, nhánh, đệ quy, vòng lặp lồng nhau.
5. **Đếm số lần.** Viết số lần khởi tạo, kiểm tra, thân, cập nhật và kết thúc.
6. **Phân tích thân.** Xác định chi phí thân có hằng số hay phụ thuộc chỉ số/đầu vào.
7. **Viết tổng hoặc recurrence.** Không bỏ qua các giới hạn thay đổi.
8. **Xác định trường hợp.** Best, worst hoặc average; nêu phân phối nếu dùng kỳ vọng.
9. **Cộng chi phí.** Có thể giữ các hằng số ký hiệu để dễ kiểm tra.
10. **Rút gọn.** Dùng tổng hữu hạn, cây đệ quy hoặc định lý thích hợp.
11. **Tính bộ nhớ riêng.** Lập hàm \(S(n)\) nếu cần.
12. **Kiểm tra bằng ví dụ nhỏ.** Thử \(n=1,2,3\) để xác nhận số lần đếm.
13. **Đối chiếu thực nghiệm.** Đo thời gian để kiểm tra mô hình, không dùng benchmark thay cho chứng minh.

## 29. Ví dụ tổng hợp: đếm số cặp có tổng bằng K

Cho mảng \(A\) có \(n\) phần tử. Cần đếm số cặp chỉ số \(i<j\) sao cho:

\[
A[i]+A[j]=K.
\]

### Cách 1: hai vòng lặp

~~~text
count_pairs(A, K):
    count = 0
    for i = 1 to n:
        for j = i + 1 to n:
            if A[i] + A[j] == K:
                count = count + 1
    return count
~~~

Số lần kiểm tra cặp:

\[
\sum_{i=1}^{n}(n-i)
=\sum_{r=0}^{n-1}r
=\frac{n(n-1)}2.
\]

Mỗi cặp có số phép toán hằng số theo mô hình RAM:

\[
T_1(n)=c_0+c_1n+c_2\frac{n(n-1)}2+c_3.
\]

Do đó:

\[
T_1(n)=\Theta(n^2).
\]

Bộ nhớ phụ là \(O(1)\), nếu không tính mảng đầu vào.

### Cách 2: bảng băm

Quét mảng một lần, với mỗi \(x=A[i]\), kiểm tra xem \(K-x\) đã xuất hiện chưa rồi thêm \(x\) vào bảng băm.

~~~text
count_pairs_hash(A, K):
    seen = empty hash table
    count = 0
    for x in A:
        if K - x is in seen:
            count = count + frequency(seen, K - x)
        add_one(seen, x)
    return count
~~~

Nếu tra cứu và cập nhật hash table có chi phí \(O(1)\) kỳ vọng, ta có:

\[
T_2(n)=\Theta(n)
\]

trong mô hình kỳ vọng tương ứng và bộ nhớ phụ \(O(n)\). Worst-case của hash table có thể khác tùy giả định băm và triển khai.

Hai cách giải cùng bài toán nhưng có trade-off thời gian/bộ nhớ. Việc lập hàm chi phí trước khi rút gọn làm rõ số cặp và giả định kỳ vọng của bảng băm.

## 30. Bài tập tự kiểm tra

### Bài 1

Vòng lặp từ 1 đến \(n\) có thân thực hiện 5 phép toán cơ bản. Bỏ qua chi phí điều khiển, thân đóng góp bao nhiêu vào hàm chi phí?

**Đáp án:**

\[
5n.
\]

### Bài 2

Với hai vòng lặp:

~~~text
for i = 1 to n:
    for j = 1 to i:
        work()
~~~

Số lần gọi thân là bao nhiêu?

**Đáp án:**

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}2.
\]

### Bài 3

Vòng while bắt đầu từ \(i=1\) và mỗi lần nhân đôi \(i\) cho đến khi vượt \(n\). Có bao nhiêu vòng lặp theo bậc tiệm cận?

**Đáp án:** \(\Theta(\log n)\).

### Bài 4

Vì sao hai vòng lặp lồng nhau có thể chỉ tốn \(\Theta(n)\)?

**Đáp án:** Nếu tổng số lần thân thực hiện là một cấp số nhân \(1+2+\cdots+2^k\) với \(2^k\le n\), tổng nhỏ hơn \(2n+1\), nên là \(\Theta(n)\).

### Bài 5

Một vòng lặp gọi tìm kiếm tuyến tính trong danh sách liên kết dài \(n\) đúng \(n\) lần. Worst-case là bao nhiêu?

**Đáp án:** Mỗi tìm kiếm \(O(n)\), lặp \(n\) lần nên tổng \(O(n^2)\); nếu mỗi lần phải duyệt tuyến tính đầy đủ, cận là \(\Theta(n^2)\).

### Bài 6

Với recurrence \(T(n)=2T(n/2)+cn\), nghiệm có bậc nào?

**Đáp án:** \(\Theta(n\log n)\), vì mỗi mức của cây đệ quy có tổng work \(\Theta(n)\) và có \(\Theta(\log n)\) mức.

### Bài 7

Vì sao cần giữ \(T(n,m)\) thay vì viết ngay \(T(n)\) cho vòng lặp có \(n\) lần ngoài và \(m\) lần trong?

**Đáp án:** Vì \(m\) có thể cố định, bằng \(n\), hoặc tăng theo quy luật khác. Giữ hai tham số thể hiện đúng sự phụ thuộc trước khi áp dụng quan hệ giữa chúng.

## 31. Kết luận

Muốn phân tích độ phức tạp có thể kiểm tra, hãy bắt đầu từ hàm chi phí chứ không bắt đầu từ nhãn \(O(\cdot)\). Xác định kích thước đầu vào và mô hình tính toán; chọn thao tác cơ bản; đếm khởi tạo, kiểm tra, thân vòng lặp, cập nhật và kết thúc; viết tổng hoặc recurrence cho các cấu trúc lặp và đệ quy; phân biệt best-case, worst-case và average-case. Khi thân vòng lặp có chi phí phụ thuộc chỉ số hoặc cấu trúc dữ liệu, phải cộng chi phí thực tế của từng lần thực hiện.

Sau khi có biểu thức \(T(n)\), mới rút gọn bằng cách giữ số hạng tăng nhanh nhất và bỏ hằng số theo ký hiệu tiệm cận. Cần giữ nhiều tham số nếu đầu vào có nhiều kích thước, dùng mô hình bit khi độ dài toán hạng thay đổi và lập hàm bộ nhớ riêng. Một hàm chi phí tường minh giúp giải thích nguồn gốc của kết luận, kiểm tra bằng ví dụ nhỏ và đối chiếu với thực nghiệm mà không nhầm số đo với chứng minh.
