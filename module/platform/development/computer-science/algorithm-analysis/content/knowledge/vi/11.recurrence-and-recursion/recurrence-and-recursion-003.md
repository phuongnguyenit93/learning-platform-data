# Điều kiện cơ sở và ảnh hưởng đến nghiệm truy hồi

Một thuật toán đệ quy giải bài toán lớn bằng cách gọi lại chính nó trên những bài toán nhỏ hơn. Để quá trình đó dừng, phải có trường hợp mà thuật toán trả lời trực tiếp thay vì tiếp tục gọi đệ quy. Trường hợp này được gọi là **điều kiện cơ sở**. Trong phân tích thời gian, điều kiện cơ sở cung cấp giá trị ban đầu cho hệ thức truy hồi; trong chứng minh tính đúng đắn, nó là điểm bắt đầu của quy nạp; trong phân tích bộ nhớ, nó xác định khi nào ngăn xếp lời gọi ngừng tăng.

Một hệ thức truy hồi không chỉ là công thức mô tả chi phí của bước đệ quy. Nó cần miền áp dụng, các điều kiện cơ sở và mô hình chi phí cho từng bước. Thiếu điều kiện cơ sở, ta thường chưa xác định được một nghiệm duy nhất; chọn điều kiện sai có thể khiến thuật toán không dừng hoặc trả kết quả sai. Bài học này trình bày cách thiết kế điều kiện cơ sở, cách nó đi vào nghiệm truy hồi, và cách đánh giá ảnh hưởng của nó đến thời gian, bộ nhớ cùng tính đúng đắn của thuật toán.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, các hệ thức truy hồi được dùng cùng phân tích vòng lặp, ký pháp tiệm cận, phân tích khấu hao và xác suất để đánh giá thuật toán theo quy mô đầu vào. Vì vậy, ta sẽ phân biệt giá trị cơ sở với chi phí cơ sở, xét số lượng lời gọi cơ sở trong cây đệ quy, xử lý ngưỡng dừng và các kích thước không phải lũy thừa của hai, rồi kết nối kết quả với độ sâu ngăn xếp và thực nghiệm.

## 1. Điều kiện cơ sở trong thuật toán đệ quy

Điều kiện cơ sở là trường hợp nhỏ nhất mà thuật toán có thể giải trực tiếp. Ví dụ, với giai thừa:

~~~text
factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)
~~~

Điều kiện cơ sở là \(n=0\), với kết quả \(0!=1\). Mỗi lời gọi khác chuyển bài toán từ \(n\) sang \(n-1\). Khi \(n\) là số nguyên không âm, sau đúng \(n\) lần giảm, thuật toán đạt trường hợp cơ sở.

Một điều kiện cơ sở cần đáp ứng ba yêu cầu:

1. **Bao phủ miền đầu vào nhỏ nhất hợp lệ.** Thuật toán phải có câu trả lời cho mọi trường hợp nhỏ được phép.
2. **Đảm bảo tiến triển đến điểm dừng.** Mỗi lời gọi đệ quy phải làm giảm một thước đo thích hợp hoặc tiến gần hơn đến một trường hợp cơ sở.
3. **Trả kết quả đúng cho trường hợp cơ sở.** Đây là điểm xuất phát để chứng minh các lời gọi lớn hơn cũng đúng.

Điều kiện cơ sở không phải chi tiết phụ để tránh lỗi tràn ngăn xếp. Nó là một phần của định nghĩa thuật toán và của bài toán toán học mà hệ thức truy hồi mô tả.

## 2. Hệ thức truy hồi cần điều kiện cơ sở

Một hệ thức truy hồi mô tả giá trị của hàm thông qua các giá trị ở đối số nhỏ hơn. Ví dụ:

\[
T(n)=T(n-1)+c,\qquad n>0.
\]

Chỉ riêng công thức này chưa xác định một hàm \(T\) duy nhất. Ta còn cần một giá trị ban đầu, chẳng hạn:

\[
T(0)=d.
\]

Khi đó:

\[
\begin{aligned}
T(1)&=d+c,\\
T(2)&=d+2c,\\
T(3)&=d+3c.
\end{aligned}
\]

Suy ra:

\[
T(n)=d+cn.
\]

Nếu \(c>0\) và \(d\) là hằng số, thì \(T(n)=\Theta(n)\). Thay đổi giá trị cơ sở \(d\) làm thay đổi phần hằng số của nghiệm, nhưng không làm thay đổi bậc tăng trưởng trong ví dụ này.

### 2.1. Vì sao một truy hồi có thể có nhiều nghiệm?

Nếu chỉ biết:

\[
T(n)=T(n-1)+1,
\]

thì các hàm \(T(n)=n\), \(T(n)=n+5\) và \(T(n)=n-20\) đều thỏa công thức trên ở miền thích hợp. Giá trị cơ sở phân biệt các nghiệm này.

Tổng quát, để xác định nghiệm, cần:

- Miền chỉ số \(n\) và các giá trị đầu vào hợp lệ.
- Công thức truy hồi áp dụng từ ngưỡng nào.
- Một hoặc nhiều giá trị cơ sở tương ứng.
- Quy ước làm tròn nếu kích thước bài toán bị chia thành các phần không nguyên.

Với truy hồi bậc \(k\), thường cần đủ \(k\) điều kiện ban đầu độc lập để xác định nghiệm, tùy dạng truy hồi và miền xét.

## 3. Phân biệt giá trị cơ sở và chi phí cơ sở

Khi phân tích thuật toán, ký hiệu \(T(n)\) thường là thời gian chạy. Nếu thuật toán xử lý trực tiếp trường hợp cơ sở, thời gian của trường hợp đó cũng phải được mô tả.

Ta có thể viết một truy hồi dạng từng đoạn:

\[
T(n)=
\begin{cases}
g(n),&0\le n\le n_0,\\
F(T(n_1),\ldots,T(n_k))+h(n),&n>n_0.
\end{cases}
\]

Trong đó:

- \(n_0\) là ngưỡng dừng.
- \(g(n)\) là chi phí xử lý trực tiếp ở trường hợp cơ sở.
- \(n_1,\ldots,n_k\) là kích thước các bài toán con.
- \(F\) mô tả cách kết hợp chi phí đệ quy.
- \(h(n)\) là chi phí ngoài các lời gọi đệ quy, như chia dữ liệu hoặc ghép kết quả.

**Giá trị cơ sở** là dữ liệu ban đầu cần để xác định nghiệm, ví dụ \(T(1)=3\). **Chi phí cơ sở** là lượng công việc thật sự được thực hiện khi thuật toán chạm trường hợp dừng, ví dụ một phép so sánh hoặc việc xử lý trực tiếp tối đa \(n_0\) phần tử.

Trong một số bài toán, các giá trị này đều là hằng số. Nhưng không nên đồng nhất chúng: một trường hợp cơ sở có thể xử lý một mảng nhỏ bằng thuật toán bậc hai; nếu ngưỡng \(n_0\) cố định, chi phí đó vẫn là hằng số đối với \(n\), còn nếu ngưỡng thay đổi theo \(n\), nó có thể ảnh hưởng đến bậc tiệm cận.

## 4. Ví dụ 1: Đệ quy giảm một đơn vị

Xét hàm đếm số lần gọi:

~~~text
countDown(n):
    if n <= 0:
        return
    countDown(n - 1)
~~~

Giả sử mỗi lời gọi có chi phí hằng số \(c\), kể cả lời gọi cơ sở. Ta có:

\[
T(n)=
\begin{cases}
d,&n\le0,\\
T(n-1)+c,&n>0.
\end{cases}
\]

Khai triển:

\[
\begin{aligned}
T(n)
&=T(n-1)+c\\
&=T(n-2)+2c\\
&=\cdots\\
&=T(0)+nc\\
&=d+nc.
\end{aligned}
\]

Do đó:

\[
T(n)=\Theta(n).
\]

Độ sâu đệ quy cũng là \(\Theta(n)\), vì có một chuỗi khoảng \(n+1\) lời gọi đang chờ nhau. Nếu mỗi khung ngăn xếp dùng \(O(1)\) bộ nhớ, bộ nhớ ngăn xếp là \(\Theta(n)\).

Giá trị \(d\) ảnh hưởng thời gian cố định ở điểm dừng. Với \(c>0\), thay đổi \(d\) không làm đổi bậc \(\Theta(n)\).

## 5. Ví dụ 2: Đệ quy chia đôi

Xét một hàm giảm kích thước bài toán một nửa:

~~~text
halve(n):
    if n <= 1:
        return
    halve(floor(n / 2))
~~~

Nếu mỗi lời gọi có chi phí hằng số:

\[
T(n)=
\begin{cases}
d,&n\le1,\\
T(\lfloor n/2\rfloor)+c,&n>1.
\end{cases}
\]

Sau \(k\) lần chia đôi, kích thước không vượt quá \(n/2^k\). Để đạt kích thước không lớn hơn 1, cần:

\[
\frac{n}{2^k}\le1
\quad\Longleftrightarrow\quad
k\ge\log_2 n.
\]

Số mức đệ quy là \(\Theta(\log n)\), vì vậy:

\[
T(n)=\Theta(\log n).
\]

Độ sâu ngăn xếp cũng là \(\Theta(\log n)\). Nếu mỗi khung dùng bộ nhớ hằng số, bộ nhớ ngăn xếp là \(\Theta(\log n)\).

Điều kiện cơ sở \(n\le1\) bảo đảm dừng cho cả \(n=0\) và \(n=1\). Nếu chỉ kiểm tra \(n=1\), đầu vào \(n=0\) có thể tiếp tục tạo lời gọi với giá trị không tiến đến 1; vì thế miền đầu vào và điều kiện dừng phải khớp nhau.

## 6. Điều kiện cơ sở có thể làm thay đổi hằng số hoặc bậc tiệm cận

Trong nhiều truy hồi, thay đổi một giá trị cơ sở hữu hạn chỉ làm thay đổi hằng số trong nghiệm. Tuy nhiên, chi phí của các trường hợp cơ sở được lặp lại ở nhiều lá của cây đệ quy. Tổng chi phí tại mức lá có thể phụ thuộc số lượng bài toán con, và do đó có thể có bậc tăng trưởng đáng kể.

### 6.1. Một nhánh đệ quy, số lá bằng một

Với:

\[
T(n)=T(n/2)+1,\qquad T(1)=d,
\]

chỉ có một bài toán con ở mỗi mức. Có \(\Theta(\log n)\) mức và một lá:

\[
T(n)=d+\Theta(\log n)=\Theta(\log n).
\]

Chi phí cơ sở \(d\) chỉ được trả một lần.

### 6.2. Hai nhánh đệ quy, số lá tăng theo \(n\)

Xét:

\[
T(n)=2T(n/2),\qquad T(1)=d,
\]

với \(n\) là lũy thừa của 2. Ở mỗi mức, số bài toán con tăng gấp đôi. Cây có \(n\) lá, mỗi lá tốn \(d\), nên:

\[
T(n)=dn=\Theta(n)
\]

nếu \(d>0\). Ở đây không có chi phí kết hợp tại các nút trong, nên toàn bộ công việc đến từ việc xử lý các trường hợp cơ sở. Giá trị cơ sở tuy là hằng số cho mỗi lá, nhưng có \(\Theta(n)\) lá.

Điều này cho thấy câu “chi phí cơ sở là hằng số nên không ảnh hưởng đến độ phức tạp” là sai nếu số lần gặp trường hợp cơ sở tăng theo \(n\). Cần nhân chi phí mỗi lá với số lá, hoặc tính tổng ở mức lá trong cây đệ quy.

### 6.3. Có chi phí kết hợp ở mỗi mức

Xét:

\[
T(n)=2T(n/2)+n,\qquad T(1)=d.
\]

Với \(n=2^k\), ở độ sâu \(i\):

- Có \(2^i\) bài toán con.
- Mỗi bài toán có kích thước \(n/2^i\).
- Chi phí ngoài đệ quy ở mỗi nút là tỷ lệ với kích thước bài toán con.

Tổng chi phí của một mức là:

\[
2^i\cdot\frac{n}{2^i}=n.
\]

Có \(\log_2 n\) mức trong, nên chi phí kết hợp là \(\Theta(n\log n)\). Mức lá có \(n\) trường hợp cơ sở, tổng chi phí lá là \(\Theta(n)\). Do đó:

\[
T(n)=\Theta(n\log n)+\Theta(n)=\Theta(n\log n).
\]

Trong ví dụ này, chi phí cơ sở vẫn có đóng góp tuyến tính, nhưng chi phí kết hợp qua các mức lớn hơn và chi phối tổng.

## 7. Ngưỡng dừng lớn hơn một

Một thuật toán không nhất thiết phải đệ quy đến kích thước 1. Nó có thể chuyển sang xử lý trực tiếp khi \(n\le n_0\), với \(n_0\) là một ngưỡng cố định.

Ví dụ, một thuật toán chia để trị có thể dùng sắp xếp chèn cho mảng nhỏ:

~~~text
hybridSort(A):
    n = length(A)
    if n <= threshold:
        insertionSort(A)
        return
    split A into two parts
    hybridSort(left)
    hybridSort(right)
    merge(left, right)
~~~

Với ngưỡng \(n_0\) cố định, chi phí sắp xếp chèn ở mỗi lá bị chặn bởi một hằng số theo \(n\), cụ thể tối đa tỷ lệ với \(n_0^2\). Vì \(n_0\) không tăng cùng đầu vào, chi phí ở mỗi lá là \(O(1)\) trong phân tích tiệm cận theo \(n\).

Tuy nhiên, số lá có thể tăng theo \(n\). Nếu cây chia đôi cho đến khi các đoạn có kích thước xấp xỉ \(n_0\), số lá là \(\Theta(n/n_0)=\Theta(n)\) khi \(n_0\) cố định. Tổng chi phí cơ sở khi đó có thể là \(\Theta(n)\), dù mỗi lá chỉ xử lý một đoạn nhỏ.

Nếu ngưỡng được chọn là một hàm \(n_0(n)\) tăng theo kích thước đầu vào, chi phí xử lý trực tiếp ở lá không còn là hằng số. Khi đó phải đưa ngưỡng và chi phí xử lý lá vào truy hồi.

## 8. Ngưỡng cơ sở và số mức đệ quy

Với truy hồi chia đôi:

\[
T(n)=aT(n/b)+f(n),
\]

giả sử dừng khi kích thước không vượt ngưỡng cố định \(n_0\). Độ sâu \(L\) xấp xỉ nghiệm của:

\[
\frac{n}{b^L}\le n_0.
\]

Suy ra:

\[
L\ge\log_b\left(\frac{n}{n_0}\right).
\]

Với \(b>1\) và \(n_0\) cố định:

\[
L=\Theta(\log n).
\]

Thay đổi ngưỡng từ 1 lên 16 hoặc 32 làm giảm một số mức đệ quy và thay đổi hằng số, nhưng không đổi bậc \(\Theta(\log n)\). Trong cài đặt thực tế, ngưỡng có thể ảnh hưởng đáng kể đến thời gian do chi phí gọi hàm, cache và hiệu quả của thuật toán xử lý đoạn nhỏ.

Nếu \(n_0\) tăng theo \(n\), kết luận có thể khác. Ví dụ \(n_0=n/2\) khiến số mức chỉ là hằng số; nhưng khi đó mỗi trường hợp cơ sở xử lý một bài toán có kích thước tăng theo \(n\), nên chi phí cơ sở không thể xem là hằng số.

## 9. Điều kiện cơ sở và chứng minh tính đúng đắn bằng quy nạp

Đệ quy thường được chứng minh đúng bằng quy nạp trên kích thước đầu vào hoặc một thước đo giảm.

Một chứng minh có hai phần:

1. **Cơ sở quy nạp:** thuật toán trả kết quả đúng cho mọi đầu vào ở trường hợp cơ sở.
2. **Bước quy nạp:** giả sử lời gọi trên các bài toán nhỏ hơn trả kết quả đúng; chứng minh cách kết hợp kết quả tạo ra đáp án đúng cho bài toán hiện tại.

Ví dụ với giai thừa:

\[
0!=1,\qquad n!=n\cdot(n-1)!\quad(n>0).
\]

Ở cơ sở \(n=0\), hàm trả về 1, đúng theo định nghĩa. Giả sử hàm trả đúng \((n-1)!\) cho đầu vào \(n-1\). Khi đó hàm trả:

\[
n\cdot(n-1)!=n!,
\]

đúng theo định nghĩa giai thừa.

Nếu điều kiện cơ sở trả sai, bước quy nạp dù đúng cũng chỉ chứng minh thuật toán duy trì một kết quả sai. Vì vậy, điều kiện cơ sở là nền móng của chứng minh tính đúng đắn, không chỉ là cơ chế kết thúc.

## 10. Điều kiện cơ sở và tính kết thúc

Muốn chứng minh thuật toán đệ quy dừng, ta thường xây dựng một hàm đo (variant) nhận giá trị trong tập có thứ tự tốt, chẳng hạn số nguyên không âm. Mỗi lời gọi phải làm giảm giá trị đo và cuối cùng đạt miền cơ sở.

Ví dụ:

~~~text
gcd(a, b):
    if b == 0:
        return a
    return gcd(b, a mod b)
~~~

Với \(a,b\) là số nguyên không âm và \(b>0\), lời gọi tiếp theo có đối số thứ hai là \(a\bmod b\), thỏa:

\[
0\le a\bmod b<b.
\]

Do đó đối số thứ hai giảm nghiêm ngặt. Khi nó bằng 0, thuật toán đạt điều kiện cơ sở và dừng.

Nếu điều kiện cơ sở chỉ là \(b=1\), đầu vào \((a,0)\) không được xử lý trực tiếp. Lời gọi có thể không tiến triển theo cách dự kiến hoặc trả kết quả không đúng. Cần chọn miền đầu vào và điều kiện cơ sở tương thích với phép chuyển trạng thái.

## 11. Nhiều điều kiện cơ sở

Một thuật toán có thể cần nhiều trường hợp cơ sở. Ví dụ, đệ quy Fibonacci:

~~~text
fib(n):
    if n == 0:
        return 0
    if n == 1:
        return 1
    return fib(n - 1) + fib(n - 2)
~~~

Hai giá trị ban đầu:

\[
F(0)=0,\qquad F(1)=1
\]

được dùng để xác định dãy Fibonacci:

\[
F(n)=F(n-1)+F(n-2),\qquad n\ge2.
\]

Với phân tích số lời gọi của cách cài đặt đệ quy trực tiếp, ta có:

\[
C(n)=
\begin{cases}
1,&n\le1,\\
C(n-1)+C(n-2)+1,&n\ge2.
\end{cases}
\]

Số lời gọi tăng theo hàm mũ, có bậc \(\Theta(\varphi^n)\), với \(\varphi=(1+\sqrt5)/2\). Điều kiện cơ sở làm cây đệ quy kết thúc, nhưng không khiến thuật toán tự động hiệu quả. Cách cài đặt có ghi nhớ kết quả hoặc dùng vòng lặp có thể giảm thời gian xuống \(\Theta(n)\).

Ví dụ này cho thấy phải phân biệt:

- Truy hồi xác định **giá trị kết quả** \(F(n)\).
- Truy hồi xác định **chi phí thực thi** \(C(n)\).

Hai truy hồi liên quan nhưng không giống nhau. Giá trị Fibonacci tăng theo hàm mũ theo \(n\), còn thuật toán tính nó bằng quy hoạch động có thể chạy tuyến tính.

## 12. Trường hợp cơ sở có chi phí không hằng số

Không phải mọi thuật toán đều giải trường hợp cơ sở bằng một vài phép toán. Nếu khi \(n\le n_0\), thuật toán sắp xếp trực tiếp một đoạn, giải hệ nhỏ hoặc duyệt toàn bộ dữ liệu còn lại, chi phí cơ sở là \(g(n)\).

Với ngưỡng \(n_0\) cố định, \(g(n)\) chỉ được đánh giá trên miền hữu hạn \(0\le n\le n_0\). Nếu chi phí hữu hạn trên miền này, ta có thể chặn nó bởi một hằng số theo \(n\). Nhưng tổng chi phí cơ sở vẫn phải nhân với số lá.

Nếu ngưỡng thay đổi theo kích thước bài toán, chẳng hạn:

\[
n_0(n)=\sqrt n,
\]

thì xử lý trực tiếp một bài toán cơ sở có thể tốn \(\Theta(n)\) nếu thuật toán cơ sở là bậc hai trên \(\sqrt n\) phần tử. Khi đó, không thể thay chi phí cơ sở bằng \(O(1)\).

Hãy viết truy hồi đầy đủ:

\[
T(n)=
\begin{cases}
\Theta(g(n)),&n\le n_0(n),\\
\text{chi phí đệ quy và kết hợp},&n>n_0(n).
\end{cases}
\]

Sau đó tính số bài toán đạt ngưỡng và tổng chi phí ở mức cơ sở.

## 13. Kích thước không phải lũy thừa của cơ số chia

Nhiều công thức giải truy hồi được trình bày trước tiên với \(n\) là lũy thừa của 2. Chương trình thực tế có thể nhận mọi kích thước nguyên dương. Điều kiện cơ sở phải xử lý được các kích thước lẻ và phép chia có làm tròn.

Ví dụ:

\[
T(n)=T(\lfloor n/2\rfloor)+c,\qquad T(n)=d\text{ khi }n\le1.
\]

Sau \(k\) lần chia đôi lấy phần nguyên, kích thước giảm xuống 0 hoặc 1. Số lần chia vẫn có bậc \(\Theta(\log n)\), nên:

\[
T(n)=\Theta(\log n).
\]

Với truy hồi chia thành hai phần:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+n,
\]

điều kiện cơ sở \(T(n)=\Theta(1)\) khi \(n\le1\) bảo đảm hai kích thước con luôn nhỏ hơn \(n\) khi \(n>1\). Dùng floor và ceiling giúp hai phần bao phủ đủ \(n\) phần tử:

\[
\lfloor n/2\rfloor+\lceil n/2\rceil=n.
\]

Nếu bỏ qua làm tròn mà không nêu giả định \(n\) là lũy thừa của 2, lời giải có thể thiếu chính xác ở các kích thước lẻ. Thường ta có thể chứng minh cận tiệm cận bằng cách so sánh với các kích thước lũy thừa gần nhất, nhưng điều kiện cơ sở vẫn phải đúng cho mọi kích thước hợp lệ.

## 14. Điều kiện cơ sở và bộ nhớ ngăn xếp

Mỗi lời gọi đệ quy đang hoạt động có thể cần một khung ngăn xếp chứa tham số, biến cục bộ, địa chỉ quay về và thông tin quản lý. Nếu mỗi khung dùng \(O(1)\) bộ nhớ, bộ nhớ ngăn xếp tỷ lệ với độ sâu đệ quy lớn nhất.

- Đệ quy \(T(n)=T(n-1)+O(1)\) thường có độ sâu \(\Theta(n)\), nên ngăn xếp cần \(\Theta(n)\) bộ nhớ.
- Đệ quy \(T(n)=T(n/2)+O(1)\) có độ sâu \(\Theta(\log n)\), nên ngăn xếp cần \(\Theta(\log n)\) bộ nhớ.
- Đệ quy chia thành hai nhánh có thể có tổng số lời gọi lớn nhưng độ sâu chỉ \(\Theta(\log n)\), nếu kích thước giảm một nửa ở mỗi mức. Số lời gọi và độ sâu ngăn xếp là hai đại lượng khác nhau.

Ngưỡng cơ sở lớn hơn có thể làm giảm độ sâu một lượng hằng số nếu ngưỡng cố định. Nếu mỗi lời gọi giữ thêm một mảng hoặc buffer phụ thuộc kích thước, bộ nhớ ngăn xếp không còn đơn giản là độ sâu nhân một hằng số; phải tính tổng các vùng nhớ còn sống trên đường đệ quy.

## 15. Điều kiện cơ sở trong cây đệ quy

Với thuật toán chia để trị, có thể biểu diễn các lời gọi thành cây:

- Nút trong là một lời gọi tiếp tục chia bài toán.
- Nút lá là lời gọi đạt điều kiện cơ sở.
- Chi phí ở nút gồm chi phí kiểm tra, chia bài toán và kết hợp kết quả.

Tổng thời gian là tổng chi phí của tất cả nút:

\[
T(n)=\sum_{\text{nút }v}c(v).
\]

Nếu mỗi lá có chi phí \(d\), và cây có \(L(n)\) lá, tổng chi phí cơ sở là:

\[
T_{\mathrm{base}}(n)=d\,L(n).
\]

Nếu chi phí mỗi lá khác nhau theo kích thước còn lại, phải dùng:

\[
T_{\mathrm{base}}(n)=\sum_{\text{lá }v}g(n_v).
\]

Đây là cách nhìn rõ ràng nhất để thấy điều kiện cơ sở ảnh hưởng đến nghiệm: chi phí tại mỗi lá có thể nhỏ, nhưng số lá có thể lớn.

## 16. So sánh một số dạng truy hồi

| Truy hồi và điều kiện cơ sở | Cách hiểu | Nghiệm tiệm cận |
|---|---|---|
| \(T(n)=T(n-1)+c,\ T(0)=d\) | Một nhánh giảm một đơn vị | \(\Theta(n)\) |
| \(T(n)=T(n/2)+c,\ T(1)=d\) | Một nhánh chia đôi | \(\Theta(\log n)\) |
| \(T(n)=2T(n/2),\ T(1)=d>0\) | Hai nhánh, không có chi phí kết hợp | \(\Theta(n)\) |
| \(T(n)=2T(n/2)+n,\ T(1)=d\) | Hai nhánh và chi phí tuyến tính mỗi mức | \(\Theta(n\log n)\) |
| \(T(n)=2T(n/2)+1,\ T(1)=d\) | Hai nhánh và chi phí hằng số mỗi nút | \(\Theta(n)\) |

Bảng giả sử kích thước chia đôi thuận tiện, các hằng số chi phí dương và điều kiện cơ sở có chi phí hằng số cho mỗi lá. Với kích thước tổng quát, dùng floor/ceiling và chứng minh cận tương ứng.

## 17. Cách giải một bài toán truy hồi có điều kiện cơ sở

Một quy trình thực hành:

1. **Định nghĩa hàm cần phân tích.** Phân biệt hàm giá trị kết quả với hàm thời gian hoặc bộ nhớ.
2. **Xác định miền đầu vào.** Ví dụ \(n\in\mathbb N\), \(n\ge0\), hoặc kích thước của một cấu trúc dữ liệu.
3. **Ghi điều kiện cơ sở đầy đủ.** Nêu mọi giá trị hoặc ngưỡng mà thuật toán xử lý trực tiếp.
4. **Viết công thức đệ quy.** Xác định kích thước từng bài toán con và chi phí ngoài lời gọi.
5. **Kiểm tra tiến triển.** Chứng minh kích thước hoặc thước đo giảm và cuối cùng đạt miền cơ sở.
6. **Khai triển hoặc dựng cây đệ quy.** Đếm số mức, số nút và số lá.
7. **Tính chi phí cơ sở.** Nhân chi phí mỗi lá với số lá hoặc cộng theo kích thước từng lá.
8. **Cộng chi phí ở các mức.** Xác định mức nào chi phối tổng.
9. **Phân tích bộ nhớ riêng.** Tính độ sâu ngăn xếp và các vùng nhớ đồng thời còn sống.
10. **Kiểm tra trường hợp kích thước lẻ và ngưỡng dừng.** Đảm bảo truy hồi áp dụng cho mọi đầu vào hợp lệ.

## 18. Những lỗi thường gặp

- **Viết truy hồi mà thiếu điều kiện cơ sở.** Công thức đệ quy có thể có nhiều nghiệm và chưa xác định chi phí cụ thể.
- **Nhầm giá trị cơ sở với chi phí cơ sở.** Một giá trị ban đầu dùng để giải phương trình; chi phí cơ sở là công việc thực thi tại điểm dừng.
- **Cho rằng chi phí cơ sở hằng số luôn không đáng kể.** Số lượng lá có thể tăng theo \(n\), làm tổng chi phí cơ sở trở thành tuyến tính hoặc lớn hơn.
- **Đặt điều kiện cơ sở không bao phủ miền đầu vào.** Các giá trị như 0, 1 hoặc kích thước lẻ có thể không được xử lý.
- **Không chứng minh lời gọi tiến gần điểm dừng.** Đệ quy có thể không kết thúc nếu kích thước không giảm.
- **Bỏ qua chi phí xử lý trực tiếp ở ngưỡng.** Thuật toán lai có thể chạy một thuật toán khác trên các bài toán nhỏ.
- **Xem số lời gọi là độ sâu ngăn xếp.** Cây có nhiều nhánh có thể có rất nhiều nút nhưng độ sâu nhỏ.
- **Chỉ giải truy hồi thời gian mà quên bộ nhớ.** Độ sâu đệ quy và dữ liệu giữ trong từng khung có thể tạo chi phí bộ nhớ đáng kể.
- **Giả sử \(n\) luôn chia hết cho cơ số.** Cần xử lý floor, ceiling hoặc so sánh với kích thước lũy thừa gần nhất.
- **Dùng nghiệm của truy hồi giá trị cho truy hồi chi phí.** Cần lập đúng hàm cần phân tích trước khi giải.

## 19. Tự kiểm tra

**Câu 1.** Vì sao hệ thức \(T(n)=T(n-1)+c\) chưa xác định duy nhất một hàm?

**Đáp án:** Vì cần ít nhất một giá trị ban đầu, chẳng hạn \(T(0)=d\), để chọn nghiệm cụ thể trong nhiều hàm cùng thỏa công thức truy hồi.

**Câu 2.** Với \(T(n)=T(n-1)+c\), \(T(0)=d\), nghiệm là gì?

**Đáp án:** \(T(n)=d+cn\). Nếu \(c>0\) và \(d\) là hằng số thì \(T(n)=\Theta(n)\).

**Câu 3.** Vì sao \(T(n)=2T(n/2)\), \(T(1)=d>0\), có nghiệm \(\Theta(n)\)?

**Đáp án:** Cây có \(n\) lá khi \(n\) là lũy thừa của 2. Mỗi lá tốn \(d\), nên tổng chi phí lá là \(dn=\Theta(n)\).

**Câu 4.** Điều kiện cơ sở \(n\le1\) có vai trò gì trong truy hồi chia đôi?

**Đáp án:** Nó bao phủ các kích thước nhỏ nhất hợp lệ và bảo đảm quá trình chia đôi cuối cùng dừng, kể cả với kích thước không phải lũy thừa của 2.

**Câu 5.** Một cây đệ quy có \(n\) lá, mỗi lá tốn \(O(1)\). Tổng chi phí ở các lá có thể là bao nhiêu?

**Đáp án:** Có thể là \(O(n)\); nếu mỗi lá có chi phí bị chặn dưới bởi hằng số dương thì là \(\Theta(n)\).

**Câu 6.** Đệ quy có \(2^h\) lời gọi ở mức cuối nhưng chỉ có độ sâu \(h\). Bộ nhớ ngăn xếp có nhất thiết là \(O(2^h)\) không?

**Đáp án:** Không. Với thực thi đệ quy tuần tự thông thường, số khung đồng thời thường tỷ lệ với độ sâu \(h\), dù tổng số lời gọi trong toàn cây là \(2^h\).

---

Điều kiện cơ sở xác định nơi đệ quy dừng, cung cấp dữ liệu ban đầu cho nghiệm truy hồi và làm nền cho chứng minh tính đúng đắn. Khi giải một truy hồi, đừng chỉ nhìn vào chi phí của một lần xử lý cơ sở: hãy đếm số lá và tổng chi phí ở mức lá. Đồng thời kiểm tra miền đầu vào, tiến triển đến điểm dừng, độ sâu ngăn xếp và chi phí xử lý trực tiếp ở ngưỡng. Như vậy, nghiệm truy hồi sẽ phản ánh đầy đủ thời gian và bộ nhớ của thuật toán.
