# Quy nạp thường, quy nạp mạnh và chọn giả thuyết đủ mạnh

Quy nạp toán học là một phương pháp chứng minh các mệnh đề đúng với mọi số nguyên trong một miền xác định. Trong phân tích thuật toán, phương pháp này xuất hiện khi chứng minh công thức tổng, bất đẳng thức, tính chất của dãy truy hồi, độ đúng của thuật toán đệ quy và các cận thời gian hoặc bộ nhớ. Một chứng minh quy nạp tốt phải xác định rõ mệnh đề cần chứng minh, điểm bắt đầu, giả thuyết quy nạp và cách dùng giả thuyết đó để đi đến trường hợp tiếp theo.

Có hai hình thức thường gặp. **Quy nạp thường** giả sử mệnh đề đúng tại một chỉ số rồi chứng minh nó đúng ở chỉ số kế tiếp. **Quy nạp mạnh** cho phép giả sử mệnh đề đúng ở tất cả các chỉ số trước đó trong miền đang xét. Hai hình thức có sức mạnh logic tương đương, nhưng quy nạp mạnh thuận tiện hơn khi một bước chứng minh phụ thuộc vào nhiều trường hợp nhỏ hơn hoặc vào một kích thước con không cố định.

Một lựa chọn quan trọng khác là phát biểu giả thuyết quy nạp đủ mạnh. Đôi khi mệnh đề cuối cùng đúng nhưng quá yếu để suy ra chính nó ở bước tiếp theo. Khi đó, ta có thể bổ sung điều kiện phụ, chứng minh đồng thời nhiều tính chất hoặc dùng quy nạp mạnh. Bài học này trình bày cách chọn giữa các cách đó và cách tránh những lỗi thường gặp.

Sau bài học, người học có thể:

- Phát biểu và áp dụng nguyên lý quy nạp thường, quy nạp mạnh.
- Xác định miền chỉ số và các trường hợp cơ sở cần chứng minh.
- Chọn giả thuyết quy nạp đủ mạnh để hỗ trợ bước quy nạp.
- Dùng quy nạp mạnh cho bài toán phân rã thành các trường hợp nhỏ hơn.
- Chứng minh một cận của dãy truy hồi và tính đúng đắn của thuật toán đệ quy.
- Kiểm tra một chứng minh để phát hiện giả định thiếu, bước suy luận vòng tròn hoặc trường hợp cơ sở chưa đủ.

## 1. Cấu trúc của một chứng minh quy nạp

Giả sử cần chứng minh mệnh đề \(P(n)\) đúng với mọi số nguyên \(n\ge n_0\). Một chứng minh quy nạp thường gồm hai phần.

**Bước cơ sở (base case).** Chứng minh \(P(n_0)\) đúng. Nếu bước quy nạp cần nhiều giá trị trước đó, phải chứng minh đủ các trường hợp cơ sở tương ứng.

**Bước quy nạp (inductive step).** Chọn một số nguyên \(k\ge n_0\), giả sử \(P(k)\) đúng và từ giả thiết đó suy ra \(P(k+1)\) đúng:

\[
P(k)\Longrightarrow P(k+1).
\]

Giả thiết \(P(k)\) được gọi là **giả thuyết quy nạp**. Sau khi đã chứng minh bước cơ sở và bước quy nạp, ta kết luận \(P(n)\) đúng với mọi \(n\ge n_0\).

Có thể hình dung chuỗi suy luận như sau:

\[
P(n_0)\Rightarrow P(n_0+1)\Rightarrow
P(n_0+2)\Rightarrow\cdots
\]

Bước cơ sở xác nhận mắt xích đầu tiên. Bước quy nạp bảo đảm mỗi mắt xích kéo theo mắt xích kế tiếp. Vì thế không có khoảng trống trong miền chỉ số.

### Mẫu trình bày

Khi viết chứng minh, hãy nêu rõ:

1. Mệnh đề \(P(n)\) và miền giá trị của \(n\).
2. Bước cơ sở: thay giá trị bắt đầu vào mệnh đề và kiểm tra.
3. Giả thuyết quy nạp: giả sử \(P(k)\) đúng với một \(k\) tùy ý trong miền.
4. Bước suy ra: biến đổi biểu thức hoặc dùng định nghĩa để chứng minh \(P(k+1)\).
5. Kết luận: viện dẫn nguyên lý quy nạp để khẳng định mệnh đề đúng trên toàn miền.

Không được giả sử \(P(k+1)\) trong bước quy nạp. Mục tiêu của bước đó chính là chứng minh \(P(k+1)\) từ các giả thiết đã được phép sử dụng.

## 2. Ví dụ quy nạp thường: tổng các số lẻ đầu tiên

Ta chứng minh với mọi \(n\ge1\):

\[
1+3+5+\cdots+(2n-1)=n^2.
\]

Đặt \(P(n)\) là mệnh đề trên.

**Bước cơ sở.** Với \(n=1\), vế trái bằng 1 và vế phải bằng \(1^2=1\). Do đó \(P(1)\) đúng.

**Bước quy nạp.** Giả sử \(P(k)\) đúng với một \(k\ge1\), tức là:

\[
1+3+\cdots+(2k-1)=k^2.
\]

Ta cần chứng minh:

\[
1+3+\cdots+(2k-1)+(2(k+1)-1)=(k+1)^2.
\]

Dùng giả thuyết quy nạp, vế trái bằng:

\[
\begin{aligned}
k^2+2(k+1)-1
&=k^2+2k+1\\
&=(k+1)^2.
\end{aligned}
\]

Vậy \(P(k+1)\) đúng. Kết hợp với bước cơ sở, đẳng thức đúng với mọi \(n\ge1\).

Ví dụ này cho thấy cách chọn mệnh đề phù hợp: tổng ở trường hợp \(k+1\) gồm tổng ở trường hợp \(k\) cộng thêm số lẻ kế tiếp. Giả thuyết quy nạp cung cấp chính xác phần tổng cần thay thế.

## 3. Quy nạp mạnh

Trong quy nạp mạnh, khi chứng minh \(P(k+1)\), ta được phép giả sử:

\[
P(n_0),P(n_0+1),\ldots,P(k)
\]

đều đúng. Đây là giả thuyết quy nạp mạnh. Nguyên lý có dạng:

- Chứng minh các trường hợp cơ sở cần thiết.
- Với mọi \(k\ge n_0\), giả sử \(P(j)\) đúng với mọi \(j\) thỏa \(n_0\le j\le k\), rồi chứng minh \(P(k+1)\).

Quy nạp mạnh phù hợp khi trường hợp kích thước \(k+1\) được phân rã thành các trường hợp có kích thước nhỏ hơn \(k+1\), nhưng không nhất thiết là đúng \(k\). Ví dụ, một bài toán có thể tách thành hai bài toán con kích thước \(a\) và \(b\), với \(a,b<k+1\), hoặc một số nguyên có thể được phân tích thành các thừa số nhỏ hơn nó.

### Ví dụ: mọi số nguyên lớn hơn 1 đều có thể phân tích thành tích các số nguyên tố

Ta chứng minh mọi số nguyên \(n\ge2\) có thể viết thành tích của một hoặc nhiều số nguyên tố.

Đặt \(P(n)\) là mệnh đề: “\(n\) là số nguyên tố hoặc \(n\) có thể viết thành tích các số nguyên tố”.

**Bước cơ sở.** Với \(n=2\), số 2 là số nguyên tố, nên \(P(2)\) đúng.

**Bước quy nạp mạnh.** Giả sử \(P(j)\) đúng với mọi số nguyên \(j\) thỏa \(2\le j\le k\). Xét \(k+1\):

- Nếu \(k+1\) là số nguyên tố, mệnh đề đúng ngay.
- Nếu \(k+1\) là hợp số, tồn tại hai số nguyên \(a,b\) sao cho
  \[
  k+1=ab,\qquad 2\le a,b<k+1.
  \]
  Vì \(a,b\le k\), giả thuyết quy nạp mạnh cho biết mỗi số trong hai số đó là số nguyên tố hoặc là tích của các số nguyên tố. Thay hai biểu diễn vào \(k+1=ab\), ta thu được biểu diễn \(k+1\) thành tích các số nguyên tố.

Vậy \(P(k+1)\) đúng. Theo quy nạp mạnh, mọi số nguyên \(n\ge2\) đều có biểu diễn như vậy.

Chứng minh này chỉ khẳng định sự tồn tại của cách phân tích. Tính duy nhất của phân tích thừa số nguyên tố là một mệnh đề khác và cần chứng minh riêng.

## 4. Quy nạp thường và quy nạp mạnh tương đương về sức mạnh

Quy nạp mạnh có giả thuyết phong phú hơn ở mỗi bước, nhưng không chứng minh được nhiều mệnh đề hơn quy nạp thường. Hai nguyên lý tương đương về mặt logic.

**Từ quy nạp mạnh về quy nạp thường.** Nếu giả thuyết mạnh cho phép dùng mọi \(P(j)\) với \(n_0\le j\le k\), ta chỉ cần dùng riêng \(P(k)\) để chứng minh \(P(k+1)\). Vì vậy quy nạp thường là một trường hợp đặc biệt của quy nạp mạnh.

**Từ quy nạp thường về quy nạp mạnh.** Giả sử ta muốn chứng minh \(P(n)\) bằng quy nạp mạnh. Hãy định nghĩa một mệnh đề mới:

\[
Q(n): P(n_0)\land P(n_0+1)\land\cdots\land P(n).
\]

Chứng minh \(Q(n)\) bằng quy nạp thường:

- Cơ sở: \(Q(n_0)\) chính là \(P(n_0)\), đã được chứng minh.
- Bước quy nạp: giả sử \(Q(k)\) đúng. Khi đó mọi \(P(j)\) từ \(n_0\) đến \(k\) đều đúng. Theo bước quy nạp mạnh đã cho, suy ra \(P(k+1)\). Kết hợp với các mệnh đề đã có trong \(Q(k)\), ta được \(Q(k+1)\).

Vậy \(Q(n)\) đúng với mọi \(n\ge n_0\), và do \(Q(n)\) chứa \(P(n)\), mệnh đề \(P(n)\) cũng đúng.

Sự tương đương này có ý nghĩa thực hành: hãy chọn hình thức giúp chứng minh ngắn và tự nhiên hơn. Quy nạp mạnh không phải một nguyên lý “mạnh hơn” về kết quả; nó chỉ cung cấp giả thiết tiện dùng hơn khi cấu trúc bài toán cần nhiều trường hợp trước đó.

## 5. Chọn giả thuyết đủ mạnh: ví dụ với dãy Fibonacci

Dãy Fibonacci được xác định bởi:

\[
F_1=1,\qquad F_2=1,\qquad
F_n=F_{n-1}+F_{n-2}\quad(n\ge3).
\]

Ta muốn chứng minh cận:

\[
F_n\le 2^{n-1}\qquad\text{với mọi }n\ge1.
\]

Ở bước \(n\), công thức truy hồi dùng cả \(F_{n-1}\) và \(F_{n-2}\). Vì thế, khi chứng minh trường hợp \(n\) bằng quy nạp mạnh, ta có thể sử dụng trực tiếp cả hai trường hợp nhỏ hơn.

**Bước cơ sở.**

\[
F_1=1\le1=2^0,\qquad
F_2=1\le2=2^1.
\]

**Bước quy nạp mạnh.** Giả sử với một \(k\ge2\), ta có:

\[
F_j\le2^{j-1}
\qquad\text{với mọi }1\le j\le k.
\]

Áp dụng cho \(j=k\) và \(j=k-1\):

\[
\begin{aligned}
F_{k+1}
&=F_k+F_{k-1}\\
&\le2^{k-1}+2^{k-2}\\
&=3\cdot2^{k-2}\\
&\le4\cdot2^{k-2}=2^k.
\end{aligned}
\]

Do đó \(F_{k+1}\le2^k\), đúng với mệnh đề cần chứng minh ở chỉ số \(k+1\). Suy ra cận đã cho đúng với mọi \(n\ge1\).

### Có thể dùng quy nạp thường bằng cách phát biểu mạnh hơn

Nếu chỉ đặt \(P(n):F_n\le2^{n-1}\), bước quy nạp từ \(P(k)\) sang \(P(k+1)\) không cung cấp trực tiếp cận cho \(F_{k-1}\). Ta có thể bổ sung điều kiện về hai số hạng liên tiếp:

\[
Q(n):
\begin{cases}
F_n\le2^{n-1},\\
F_{n+1}\le2^n.
\end{cases}
\]

**Cơ sở.** Với \(n=1\), \(F_1=1\le1\) và \(F_2=1\le2\), nên \(Q(1)\) đúng.

**Bước quy nạp thường.** Giả sử \(Q(k)\) đúng. Khi đó:

\[
F_k\le2^{k-1},\qquad F_{k+1}\le2^k.
\]

Theo truy hồi:

\[
\begin{aligned}
F_{k+2}
&=F_{k+1}+F_k\\
&\le2^k+2^{k-1}\\
&=3\cdot2^{k-1}\\
&\le2^{k+1}.
\end{aligned}
\]

Ta đã có \(F_{k+1}\le2^k\) từ giả thuyết, nên cả hai phần của \(Q(k+1)\) đều đúng. Quy nạp thường trên \(Q(n)\) hoàn tất chứng minh.

Đây là kỹ thuật **tăng cường giả thuyết quy nạp**: thay vì cố chứng minh một kết luận đơn lẻ, ta phát biểu thêm một tính chất có ích để bước quy nạp có đủ thông tin. Cách này đặc biệt hữu ích khi muốn dùng quy nạp thường cho một truy hồi cần nhiều số hạng trước đó.

## 6. Chọn giả thuyết đủ mạnh trong phân tích thuật toán

Khi chứng minh cận thời gian hoặc bộ nhớ, giả thuyết quy nạp cần khớp với công thức truy hồi. Xét một thuật toán đệ quy có thời gian:

\[
T(n)=2T(n/2)+n
\]

với \(n\) là lũy thừa của 2 và \(T(1)=1\). Ta muốn chứng minh một cận:

\[
T(n)\le c n\log_2 n+d n
\]

với các hằng số phù hợp. Việc thêm số hạng \(dn\) là một cách nới giả thuyết khi cận ban đầu chưa đủ để xử lý điều kiện cơ sở hoặc các phần chi phí tuyến tính. Trong ví dụ này, ta có thể chứng minh trực tiếp cận gọn hơn \(T(n)\le c n\log_2 n\) trên miền \(n\ge2\), với \(c\) đủ lớn.

Đặt \(P(n):T(n)\le c n\log_2 n\), với \(n\ge2\) là lũy thừa của 2. **Cơ sở.** Từ truy hồi, \(T(2)=2T(1)+2=4\), nên \(P(2)\) đúng nếu chọn \(c\ge2\). **Bước quy nạp.** Với \(n\ge4\), ta có \(n/2\ge2\), nên giả thuyết cho \(T(n/2)\le c(n/2)\log_2(n/2)\). Thay vào truy hồi:

\[
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&\le c n\log_2(n/2)+n\\
&=c n(\log_2 n-1)+n\\
&=c n\log_2 n-(c-1)n\\
&\le c n\log_2 n
\end{aligned}
\]

nếu \(c\ge1\). Kết hợp với cơ sở \(P(2)\) (đã được bảo đảm bởi \(c\ge2\)), quy nạp trên các lũy thừa của 2 chứng minh cận cho mọi \(n\ge2\) trong miền này.

Điều cần học từ ví dụ không phải chỉ là một công thức cụ thể. Khi chứng minh một cận, hãy thử thay giả thuyết vào truy hồi và xem các số hạng có đủ để đóng bất đẳng thức hay không. Nếu không đủ, có thể cần:

- Tăng hằng số trong cận.
- Thêm số hạng phụ, chẳng hạn \(+dn\) hoặc \(+d\).
- Chứng minh đồng thời một số bất đẳng thức phụ.
- Chuyển sang quy nạp mạnh nếu bước hiện tại cần nhiều kích thước con.
- Điều chỉnh miền bắt đầu và chứng minh thêm các trường hợp cơ sở.

Không nên chọn một cận chỉ vì nó có vẻ đúng ở vài giá trị đầu. Bước quy nạp phải được kiểm tra bằng đại số và các điều kiện trên \(n\).

## 7. Quy nạp trong chứng minh tính đúng đắn của thuật toán

Quy nạp thường xuất hiện tự nhiên khi chứng minh vòng lặp. Ta thường dùng **bất biến vòng lặp**: một mệnh đề phải đúng trước và sau mỗi lần lặp.

Một bất biến vòng lặp được chứng minh qua ba bước:

1. **Khởi tạo**: bất biến đúng trước lần lặp đầu tiên.
2. **Duy trì**: nếu bất biến đúng trước một lần lặp và vòng lặp thực hiện đúng theo thiết kế, nó vẫn đúng sau lần lặp đó.
3. **Kết thúc**: khi vòng lặp dừng, kết hợp bất biến với điều kiện dừng để suy ra kết quả thuật toán đúng.

Hai bước đầu chính là quy nạp trên số lần lặp. Bước kết thúc nối mệnh đề bất biến với mục tiêu của chương trình.

Ví dụ, xét thuật toán tìm giá trị lớn nhất trong một mảng không rỗng:

    max_value = A[0]
    for i = 1 .. n - 1:
        if A[i] > max_value:
            max_value = A[i]
    return max_value

Có thể chọn bất biến: sau khi đã xử lý các phần tử từ \(A[0]\) đến \(A[i]\), biến max_value bằng giá trị lớn nhất trong đoạn đã xử lý.

- Khởi tạo: trước vòng lặp, đoạn đã xử lý chỉ có \(A[0]\), nên max_value = A[0] là giá trị lớn nhất.
- Duy trì: khi xử lý \(A[i]\), nếu nó lớn hơn giá trị lớn nhất hiện tại thì cập nhật; nếu không, giá trị hiện tại vẫn là lớn nhất. Bất biến tiếp tục đúng cho đoạn mở rộng thêm một phần tử.
- Kết thúc: khi đã xử lý đến \(A[n-1]\), bất biến nói max_value là phần tử lớn nhất của toàn mảng. Thuật toán trả về đúng kết quả.

Với thuật toán đệ quy, quy nạp thường hoặc mạnh được áp dụng trên kích thước bài toán. Ví dụ, để chứng minh MergeSort sắp xếp đúng mảng có \(n\) phần tử, ta xét mảng có kích thước nhỏ hơn sau khi chia đôi, dùng giả thuyết quy nạp cho hai lời gọi đệ quy, rồi chứng minh thao tác trộn tạo ra mảng đã sắp xếp chứa đúng các phần tử ban đầu. Vì kích thước hai nửa nhỏ hơn \(n\), quy nạp mạnh là cách trình bày tự nhiên.

## 8. Khi nào chọn quy nạp thường, quy nạp mạnh hoặc tăng cường giả thuyết?

| Dấu hiệu trong bài toán | Cách thường thuận tiện | Lý do |
|---|---|---|
| Trường hợp \(k+1\) chỉ cần tính chất ở \(k\) | Quy nạp thường | Một trường hợp trước là đủ |
| Truy hồi dùng \(n-1\), \(n-2\) hoặc nhiều số hạng trước | Quy nạp mạnh hoặc giả thuyết ghép | Bước mới cần nhiều kết quả trước đó |
| Bài toán con có kích thước bất kỳ nhỏ hơn \(n\) | Quy nạp mạnh | Giả thuyết bao phủ mọi kích thước nhỏ hơn |
| Bất đẳng thức cần thêm một cận phụ để biến đổi | Tăng cường giả thuyết | Mệnh đề ban đầu không cung cấp đủ thông tin |
| Muốn chứng minh nhiều tính chất liên quan cùng lúc | Quy nạp trên mệnh đề kết hợp | Các tính chất hỗ trợ lẫn nhau |
| Vòng lặp tiến từng bước và có bất biến | Quy nạp thường trên số vòng lặp | Mỗi bước duy trì trạng thái đúng |

Đây là hướng dẫn chọn cách chứng minh, không phải quy tắc cứng. Có thể biến một chứng minh quy nạp mạnh thành quy nạp thường bằng cách định nghĩa một mệnh đề kết hợp. Ngược lại, nếu quy nạp thường trở nên rườm rà vì phải mang theo nhiều điều kiện, quy nạp mạnh thường làm lập luận dễ đọc hơn.

## 9. Các lỗi thường gặp

**Bỏ sót trường hợp cơ sở.** Nếu truy hồi cần \(P(n-1)\) và \(P(n-2)\), chỉ chứng minh một trường hợp đầu có thể không đủ. Hãy xác định chính xác những chỉ số được dùng khi bắt đầu bước quy nạp.

**Dùng sai miền chỉ số.** Nếu mệnh đề chỉ được phát biểu cho \(n\ge1\), không thể tự ý dùng \(P(0)\). Nếu thuật toán có trường hợp rỗng, có thể cần mở rộng miền để bao gồm \(n=0\) và định nghĩa rõ trường hợp đó.

**Giả sử điều cần chứng minh.** Trong bước quy nạp, được giả sử \(P(k)\) hoặc các mệnh đề trước đó theo nguyên lý đang dùng. Không được dùng \(P(k+1)\) như một giả thiết ẩn.

**Giả thuyết quá yếu.** Với truy hồi Fibonacci, giả sử chỉ biết cận của \(F_k\) không cung cấp cận cho \(F_{k-1}\). Hãy dùng quy nạp mạnh hoặc bổ sung điều kiện về các số hạng liên tiếp.

**Bước quy nạp không bao phủ mọi trường hợp.** Nếu một số \(n\) có thể được tách thành nhiều kích thước con khác nhau, cần chứng minh giả thuyết áp dụng được cho từng kích thước con đó.

**Nhầm chứng minh tồn tại với chứng minh duy nhất.** Quy nạp có thể chứng minh mỗi đối tượng có ít nhất một cách biểu diễn. Muốn kết luận cách biểu diễn duy nhất, cần thêm lập luận về tính duy nhất.

**Không kiểm tra hằng số và ngưỡng.** Khi chứng minh \(T(n)\le cn\log n\), phải chọn \(c\) đủ lớn để xử lý các trường hợp cơ sở và kiểm tra bất đẳng thức ở bước quy nạp. Một phép biến đổi chỉ đúng khi \(n\) thỏa điều kiện nhất định không thể áp dụng cho mọi \(n\).

## 10. Quy trình viết một chứng minh quy nạp

Khi gặp yêu cầu chứng minh một công thức, cận hoặc tính chất thuật toán, hãy làm theo quy trình:

1. **Viết rõ mệnh đề.** Đặt tên \(P(n)\) và xác định chính xác miền chỉ số.
2. **Tìm quan hệ giữa các trường hợp.** Công thức ở \(n+1\) phụ thuộc vào \(n\), nhiều chỉ số trước đó hay các bài toán con có kích thước bất kỳ nhỏ hơn?
3. **Chọn kiểu quy nạp.** Dùng quy nạp thường nếu một trường hợp trước là đủ; dùng quy nạp mạnh nếu cần nhiều trường hợp.
4. **Kiểm tra giả thuyết có đủ mạnh không.** Thử thay các giả thiết vào công thức cần chứng minh. Nếu thiếu thông tin, bổ sung điều kiện hoặc chứng minh một mệnh đề kết hợp.
5. **Xác định đủ trường hợp cơ sở.** Bao phủ mọi chỉ số mà bước quy nạp cần dùng trực tiếp.
6. **Viết bước suy luận tường minh.** Nêu rõ dòng nào dùng giả thuyết quy nạp, dòng nào dùng định nghĩa hoặc bất đẳng thức đã biết.
7. **Kết luận đúng phạm vi.** Nêu rõ mệnh đề được chứng minh cho mọi chỉ số trong miền nào và điều kiện nào đã được sử dụng.

Với chứng minh thuật toán, hãy xác định biến quy nạp là kích thước đầu vào, số bước lặp, chiều cao cây đệ quy hay một tham số khác. Chọn biến phù hợp giúp mỗi lời gọi con hoặc mỗi trạng thái tiếp theo tiến gần đến trường hợp cơ sở.

## 11. Tự kiểm tra cách hiểu

**Tình huống 1.** Muốn chứng minh \(P(n)\) cho mọi \(n\ge5\), ta cần bắt đầu từ \(P(0)\) không? Không. Trường hợp cơ sở cần là \(P(5)\), trừ khi bài toán còn yêu cầu một miền khác.

**Tình huống 2.** Một truy hồi có \(T(n)=T(n-1)+T(n-2)+1\). Nếu dùng quy nạp mạnh để chứng minh cận cho \(T(n)\), cần chuẩn bị những trường hợp cơ sở nào? Ít nhất cần hai trường hợp đầu phù hợp với miền truy hồi, thường là \(T(0)\) và \(T(1)\), hoặc \(T(1)\) và \(T(2)\) tùy định nghĩa.

**Tình huống 3.** Trong bước quy nạp mạnh, muốn chứng minh \(P(k+1)\), có được dùng \(P(k-3)\) không? Có, nếu \(k-3\) nằm trong miền đã được giả sử, tức \(k-3\ge n_0\). Nếu chỉ số đó nằm ngoài miền, cần một trường hợp cơ sở riêng.

**Tình huống 4.** Quy nạp mạnh có chứng minh được mệnh đề mà quy nạp thường không chứng minh được không? Không. Hai nguyên lý tương đương về sức mạnh logic; quy nạp mạnh chỉ cung cấp giả thuyết thuận tiện hơn.

**Tình huống 5.** Một chứng minh cận truy hồi bị kẹt vì giả thuyết hiện tại chỉ cho cận của \(T(k)\), trong khi bước mới cần cả \(T(k)\) và \(T(k-1)\). Có thể làm gì? Dùng quy nạp mạnh hoặc phát biểu một mệnh đề kết hợp chứa cả hai cận để giả thuyết cung cấp đủ thông tin.

## Kết luận

Quy nạp thường chứng minh một mệnh đề bằng cách nối trường hợp cơ sở với trường hợp kế tiếp. Quy nạp mạnh cho phép dùng tất cả trường hợp trước đó và đặc biệt tự nhiên với truy hồi nhiều nhánh hoặc bài toán con có kích thước nhỏ hơn tùy ý. Hai phương pháp tương đương về sức mạnh logic. Chất lượng của chứng minh phụ thuộc nhiều vào việc chọn đúng mệnh đề: giả thuyết phải đủ mạnh để bước suy luận thực hiện được, nhưng vẫn phải được chứng minh từ các trường hợp cơ sở và quy tắc quy nạp hợp lệ.
