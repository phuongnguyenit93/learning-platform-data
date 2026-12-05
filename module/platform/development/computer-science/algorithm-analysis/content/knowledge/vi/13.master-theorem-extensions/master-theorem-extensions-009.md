# Trường hợp biên dẫn đến log log n

Trong các hệ thức truy hồi dạng chia để trị, chi phí của mỗi mức trong cây đệ quy có thể giảm dần, giữ nguyên hoặc tăng dần. Khi chi phí mỗi mức gần bằng nhau, tổng thường có thêm một thừa số \(\log n\). Nhưng có một trường hợp biên tinh tế hơn: chi phí mỗi mức giảm theo nghịch đảo của độ sâu còn lại. Khi cộng các mức, ta nhận được tổng điều hòa và kết quả xuất hiện thừa số \(\log\log n\).

Trường hợp điển hình là:

\[
T(n)=aT(n/b)+\Theta\left(\frac{n^d}{\log n}\right),
\qquad d=\log_b a
\]

với \(a\geq1\), \(b>1\) là các hằng số. Dưới các giả định chuẩn về kích thước bài toán và điều kiện cơ sở, nghiệm có dạng:

\[
\boxed{T(n)=\Theta(n^d\log\log n)}
\]

Đây là điểm biên giữa hai kiểu tổng theo mức: nếu chi phí mỗi mức giảm chậm hơn \(1/j\), tổng tăng nhanh hơn \(\log\log n\); nếu giảm nhanh hơn \(1/j\), tổng các mức bị chặn và chi phí lá có thể chi phối.

Bài học thuộc chương **Master và mở rộng** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Trong bài này, ta dùng cây đệ quy để giải thích chính xác nguồn gốc của \(\log\log n\), so sánh các trường hợp lân cận và nhận biết những giả định cần có trước khi áp dụng kết quả.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định số hạng cân bằng \(n^d\) trong hệ thức chia để trị.
- Giải thích vì sao trường hợp \(f(n)=\Theta(n^d/\log n)\) nằm ở biên của Master mở rộng.
- Dùng cây đệ quy để suy ra tổng điều hòa và thừa số \(\log\log n\).
- Giải các ví dụ như \(2T(n/2)+n/\log n\) và \(4T(n/2)+n^2/\log n\).
- So sánh \(n^d/\log^p n\) khi \(p<1\), \(p=1\) và \(p>1\).
- Phân biệt \(\log\log n\) do tổng chi phí các mức với \(\log\log n\) do độ sâu đệ quy.
- Kiểm tra điều kiện cơ sở, cách làm tròn và mô hình chi phí trước khi kết luận.

## 1. Nhắc lại hệ thức chia để trị và số hạng cân bằng

Xét hệ thức truy hồi:

\[
T(n)=aT(n/b)+f(n)
\]

Trong đó:

- \(a\) là số bài toán con ở mỗi lời gọi.
- Mỗi bài toán con có kích thước xấp xỉ \(n/b\), với \(b>1\).
- \(f(n)\) là chi phí tạo bài toán con, chia dữ liệu, kết hợp kết quả và các công việc ngoài lời gọi đệ quy.

Giả sử \(T(n)=\Theta(1)\) khi \(n\) không vượt một ngưỡng cố định. Độ sâu cây đệ quy xấp xỉ:

\[
L=\log_b n
\]

Số nút ở mức \(i\) là \(a^i\), còn kích thước mỗi bài toán ở mức đó là \(n/b^i\).

Ta định nghĩa số mũ cân bằng:

\[
d=\log_b a
\qquad\Longleftrightarrow\qquad
a=b^d
\]

Nếu chi phí ngoài đệ quy có dạng \(f(n)=\Theta(n^d)\), tổng chi phí tại mức \(i\) là:

\[
a^i\left(\frac{n}{b^i}\right)^d
=n^d\frac{a^i}{b^{id}}
=n^d
\]

Vì \(a=b^d\), chi phí của mỗi mức là cùng bậc \(\Theta(n^d)\). Có \(\Theta(\log n)\) mức, nên tổng chi phí nội bộ là \(\Theta(n^d\log n)\), nếu các điều kiện cơ sở và chi phí lá phù hợp.

Đây là trường hợp cân bằng quen thuộc của định lý Master. Trường hợp bài học này xét có chi phí nhỏ hơn một hệ số \(\log n\):

\[
f(n)=\Theta\left(\frac{n^d}{\log n}\right)
\]

Do đó, chi phí mỗi mức không còn là hằng số theo độ sâu; nó tăng dần khi các bài toán tiến gần lá. Chính tổng của các mức tạo ra \(\log\log n\).

## 2. Dẫn xuất bằng cây đệ quy

Để đơn giản phép tính, giả sử \(n=b^L\), với \(L=\log_b n\) là số nguyên. Ta dừng đệ quy khi kích thước bài toán không vượt một hằng số lớn hơn 1, tránh dùng \(\log 1=0\) trong biểu thức chi phí.

Ở mức \(i\):

- Có \(a^i\) bài toán con.
- Kích thước mỗi bài toán là \(n/b^i\).
- Chi phí ngoài đệ quy của mỗi bài toán là \(\Theta((n/b^i)^d/\log(n/b^i))\).

Tổng chi phí ở mức \(i\) là:

\[
\begin{aligned}
C_i
&=a^i\cdot
\Theta\left(
\frac{(n/b^i)^d}{\log(n/b^i)}
\right)\\
&=\Theta\left(
\frac{a^i n^d/b^{id}}{\log(n/b^i)}
\right)\\
&=\Theta\left(
\frac{n^d}{\log(n/b^i)}
\right)
\end{aligned}
\]

Do \(a=b^d\), phần \(a^i/b^{id}\) triệt tiêu thành 1.

Đặt \(j=L-i\). Khi đó:

\[
\frac{n}{b^i}=b^{L-i}=b^j
\]

và:

\[
\log(n/b^i)=j\log b
\]

Vì \(\log b\) là hằng số, chi phí mức \(i\) có thể viết:

\[
C_i=\Theta\left(\frac{n^d}{j}\right)
\]

Khi \(i\) chạy từ gốc đến gần lá, \(j\) chạy từ \(L\) xuống một hằng số. Tổng chi phí các mức là:

\[
\begin{aligned}
T_{\mathrm{levels}}(n)
&=\Theta\left(
n^d\sum_{j=1}^{L}\frac1j
\right)\\
&=\Theta(n^d H_L)
\end{aligned}
\]

Trong đó \(H_L\) là số điều hòa thứ \(L\):

\[
H_L=1+\frac12+\frac13+\cdots+\frac1L
\]

Ta biết:

\[
H_L=\Theta(\log L)
\]

Mà \(L=\Theta(\log n)\), nên:

\[
\log L=\Theta(\log\log n)
\]

Suy ra:

\[
T_{\mathrm{levels}}(n)=\Theta(n^d\log\log n)
\]

Số lá của cây là:

\[
a^L=a^{\log_b n}=n^{\log_b a}=n^d
\]

Mỗi lá có chi phí cơ sở \(\Theta(1)\), vì vậy tổng chi phí lá là \(\Theta(n^d)\). Thành phần này nhỏ hơn \(\Theta(n^d\log\log n)\) khi \(n\) đủ lớn. Do đó:

\[
\boxed{T(n)=\Theta(n^d\log\log n)}
\]

Điểm mấu chốt là tổng điều hòa. Không phải mỗi mức tự có chi phí \(\log\log n\); thừa số này xuất hiện sau khi cộng chi phí của tất cả các mức.

## 3. Ví dụ cụ thể: \(T(n)=2T(n/2)+n/\log n\)

Xét:

\[
T(n)=2T(n/2)+\Theta\left(\frac{n}{\log n}\right)
\]

Ở đây \(a=2\), \(b=2\), nên:

\[
d=\log_2 2=1
\]

Chi phí ngoài đệ quy là:

\[
f(n)=\Theta(n/\log n)=\Theta(n^d/\log n)
\]

Đây chính là trường hợp biên.

Giả sử \(n=2^L\). Ở mức \(i\):

- Có \(2^i\) nút.
- Mỗi nút xử lý \(n/2^i\) phần tử.
- Chi phí mỗi nút là \(\Theta((n/2^i)/\log(n/2^i))\).

Tổng chi phí mức:

\[
\begin{aligned}
C_i
&=2^i\cdot
\Theta\left(\frac{n/2^i}{\log(n/2^i)}\right)\\
&=\Theta\left(\frac{n}{\log(n/2^i)}\right)
\end{aligned}
\]

Vì \(n=2^L\):

\[
\log_2(n/2^i)=L-i
\]

Do đó:

\[
C_i=\Theta\left(\frac{n}{L-i}\right)
\]

Cộng các mức từ gốc đến trước lá:

\[
T(n)=\Theta\left(
n\left(1+\frac12+\frac13+\cdots+\frac1L\right)
\right)
\]

Vì \(L=\log_2 n\):

\[
T(n)=\Theta(n\log L)
=\boxed{\Theta(n\log\log n)}
\]

Số lá là \(2^L=n\), nên chi phí lá \(\Theta(n)\), không làm thay đổi kết quả cuối.

### Diễn giải trực quan

Ở gốc, chi phí mức có bậc \(n/\log n\), khá nhỏ so với \(n\). Ở những mức sâu hơn, kích thước bài toán giảm nên mẫu số \(\log\) cũng giảm. Tổng chi phí mức lần lượt tỷ lệ với:

\[
\frac nL,\frac n{L-1},\ldots,\frac n2,n
\]

Các số hạng cuối lớn hơn các số hạng đầu. Tổng của dãy nghịch đảo này tăng theo \(\log L\), không tăng theo \(L\). Vì \(L\) đã là \(\log n\), ta thu được \(\log\log n\).

## 4. Dạng mở rộng với lũy thừa của logarit

Để thấy vì sao \(1/\log n\) là điểm biên, xét họ hệ thức:

\[
T(n)=aT(n/b)+
\Theta\left(\frac{n^d}{(\log n)^p}\right),
\qquad d=\log_b a
\]

với \(p\) là hằng số thực và chi phí cơ sở \(\Theta(1)\).

Theo cùng phép phân tích cây đệ quy, chi phí mức có dạng:

\[
C_i=\Theta\left(\frac{n^d}{(L-i)^p}\right)
\]

Do đó:

\[
T_{\mathrm{levels}}(n)
=\Theta\left(n^d\sum_{j=1}^{L}\frac1{j^p}\right)
\]

Tổng lũy thừa nghịch đảo có ba miền:

| Giá trị \(p\) | Tổng \(\sum_{j=1}^{L}1/j^p\) | Nghiệm sau khi tính cả lá |
| --- | --- | --- |
| \(p<1\) | \(\Theta(L^{1-p})\) | \(\Theta(n^d(\log n)^{1-p})\) |
| \(p=1\) | \(\Theta(\log L)\) | \(\Theta(n^d\log\log n)\) |
| \(p>1\) | \(\Theta(1)\) | \(\Theta(n^d)\) |

Khi \(p<1\), tổng các mức tăng nhanh hơn hằng số và chi phối chi phí lá. Khi \(p>1\), tổng các mức bị chặn; số lá có chi phí \(\Theta(n^d)\) trở thành thành phần cùng bậc và cho nghiệm \(\Theta(n^d)\). Tại đúng \(p=1\), tổng tăng chậm theo \(\log L\), tạo ra thừa số \(\log\log n\).

### Liên hệ với trường hợp log dương

Nếu \(p=0\), chi phí ngoài đệ quy là \(\Theta(n^d)\). Tổng mức có \(L=\Theta(\log n)\) số hạng cùng bậc, cho:

\[
T(n)=\Theta(n^d\log n)
\]

Nếu viết \(p=-q\) với \(q>0\), ta có \(f(n)=\Theta(n^d\log^q n)\), và tổng các mức tạo ra:

\[
T(n)=\Theta(n^d\log^{q+1}n)
\]

Vì thế, trường hợp \(1/\log n\) nằm ngay tại ranh giới giữa tổng phân kỳ theo lũy thừa và tổng hội tụ.

## 5. Một số hệ thức truy hồi cùng dạng

### Ví dụ A: một bài toán con ở mỗi mức

Xét:

\[
T(n)=T(n/2)+\Theta(1/\log n)
\]

Ta có \(a=1\), \(b=2\), do đó \(d=\log_2 1=0\) và \(n^d=1\). Chi phí ngoài đệ quy là:

\[
f(n)=\Theta(1/\log n)=\Theta(n^0/\log n)
\]

Đây là trường hợp biên \(p=1\), nên:

\[
T(n)=\Theta(\log\log n)
\]

Ở đây mỗi mức chỉ có một nút. Chi phí nút tăng dần khi kích thước giảm, và tổng các chi phí là tổng điều hòa theo độ sâu còn lại.

### Ví dụ B: bốn bài toán con, mỗi bài toán bằng một nửa

Xét:

\[
T(n)=4T(n/2)+\Theta(n^2/\log n)
\]

Ta có \(d=\log_2 4=2\). Vì \(f(n)=\Theta(n^d/\log n)\), kết quả là:

\[
T(n)=\Theta(n^2\log\log n)
\]

Số lá là \(4^{\log_2 n}=n^2\), còn tổng chi phí các mức phía trên tạo thêm hệ số \(\log\log n\).

### Ví dụ C: ba bài toán con

Xét:

\[
T(n)=3T(n/2)+
\Theta\left(\frac{n^{\log_2 3}}{\log n}\right)
\]

Ở đây \(d=\log_2 3\). Phần ngoài đệ quy đúng bằng dạng \(n^d/\log n\), nên:

\[
T(n)=\Theta(n^{\log_2 3}\log\log n)
\]

Không cần \(a\) phải bằng \(b\). Điều kiện quan trọng là số mũ của \(n\) trong \(f(n)\) trùng với \(d=\log_b a\).

## 6. Vì sao đây là điểm biên của Master mở rộng?

Có thể viết phần chi phí ngoài đệ quy dưới dạng:

\[
f(n)=\Theta(n^d\log^k n)
\]

Trong cây đệ quy, sau khi triệt tiêu phần tăng của số nút với phần giảm kích thước bài toán, chi phí mức thứ \(j\) tính từ gần lá có dạng tỷ lệ với \(j^k\). Vì vậy cần xét tổng:

\[
\sum_{j=1}^{L}j^k,\qquad L=\Theta(\log n)
\]

Ba miền của tổng lũy thừa là:

- Nếu \(k>-1\), tổng có bậc \(\Theta(L^{k+1})\), cho \(T(n)=\Theta(n^d\log^{k+1}n)\).
- Nếu \(k=-1\), tổng trở thành tổng điều hòa \(\Theta(\log L)\), cho \(T(n)=\Theta(n^d\log\log n)\).
- Nếu \(k<-1\), tổng bị chặn bởi hằng số; chi phí lá có cùng bậc \(n^d\), nên \(T(n)=\Theta(n^d)\).

Trường hợp \(k=-1\) là điểm biên đặc biệt. Không thể thay \(k=-1\) vào công thức \(\log^{k+1}n\) vốn được suy ra cho miền \(k>-1\), vì tổng điều hòa không bị chặn bởi hằng số. Nó tăng chậm theo logarit của số mức.

Điều này cũng giải thích tại sao công thức Master cơ bản thường không nêu trực tiếp trường hợp \(f(n)=n^d/\log n\). Ta cần dùng dạng mở rộng hoặc tự phân tích cây đệ quy.

## 7. Phân biệt hai nguồn tạo ra log log n

Ký hiệu \(\log\log n\) có thể xuất hiện từ những cơ chế khác nhau. Cần xem nó đến từ tổng chi phí hay từ số mức đệ quy.

### Nguồn thứ nhất: tổng điều hòa của chi phí các mức

Với:

\[
T(n)=aT(n/b)+\Theta(n^d/\log n),
\qquad d=\log_b a
\]

độ sâu cây vẫn là \(\Theta(\log n)\). Mỗi mức có chi phí phụ thuộc vào độ sâu còn lại \(j\), cụ thể là \(\Theta(n^d/j)\). Cộng các mức tạo:

\[
n^d\sum_{j=1}^{\Theta(\log n)}\frac1j
=\Theta(n^d\log\log n)
\]

Ở đây số mức là \(\Theta(\log n)\), còn \(\log\log n\) là hệ số phát sinh từ tổng điều hòa.

### Nguồn thứ hai: độ sâu đệ quy tự nó là log log n

Xét hệ thức khác:

\[
R(n)=R(\sqrt n)+\Theta(1)
\]

Đặt \(m_0=n\) và \(m_{i+1}=\sqrt{m_i}\). Lấy logarit:

\[
\log m_{i+1}=\frac12\log m_i
\]

Sau \(i\) bước:

\[
\log m_i=\frac{\log n}{2^i}
\]

Quá trình dừng khi \(m_i\) không vượt một hằng số, tương đương \(\log m_i=O(1)\). Do đó:

\[
2^i=\Omega(\log n)
\quad\Longrightarrow\quad
i=\Theta(\log\log n)
\]

Mỗi mức chỉ tốn \(\Theta(1)\), nên:

\[
R(n)=\Theta(\log\log n)
\]

Trong ví dụ này, chính độ sâu cây là \(\Theta(\log\log n)\). Nó khác với hệ thức Master biên ở trên, nơi độ sâu là \(\Theta(\log n)\) nhưng tổng chi phí các mức tạo ra \(\log\log n\).

### Cách phân biệt khi đọc đề

Hãy tự hỏi:

1. Kích thước bài toán giảm theo \(n/b\) hay theo \(\sqrt n\), \(\log n\), hoặc một phép biến đổi khác?
2. Số mức đệ quy là bao nhiêu?
3. Chi phí tổng ở một mức có bằng nhau hay thay đổi theo mức?
4. Thừa số \(\log\log n\) đến từ số mức hay từ phép cộng các chi phí mức?

Chỉ nhìn thấy ký hiệu \(\log\log n\) trong đáp án không đủ để xác định phương pháp giải.

## 8. Điều kiện và giả định khi áp dụng

Kết quả \(\Theta(n^d\log\log n)\) dựa trên các giả định cần được nêu rõ:

- \(a\) và \(b\) là hằng số, \(a\geq1\), \(b>1\).
- Kích thước bài toán con giảm theo hệ số \(b\), có thể dùng floor hoặc ceiling.
- \(d=\log_b a\), tức phần \(n^d\) của chi phí ngoài đệ quy cân bằng với số lượng nút.
- \(f(n)\) không âm và có bậc \(\Theta(n^d/\log n)\) khi \(n\) đủ lớn.
- Điều kiện cơ sở có chi phí bị chặn bởi hằng số và đệ quy dừng ở kích thước cố định.
- Các lời gọi con được tính theo mô hình thời gian tuần tự; nếu chạy song song, cần phân tích thêm span và tài nguyên đồng thời.

### Vì sao phải dừng ở ngưỡng lớn hơn 1?

Biểu thức \(n^d/\log n\) không xác định tại \(n=1\), vì \(\log 1=0\). Hệ thức tiệm cận chỉ cần đúng khi \(n\) đủ lớn. Ta có thể chọn một ngưỡng cố định \(n_0>1\), dùng công thức truy hồi khi \(n>n_0\) và định nghĩa chi phí cơ sở cho \(n\leq n_0\).

Thay đổi ngưỡng cơ sở hoặc dùng logarit cơ số khác chỉ làm thay đổi hằng số, không thay đổi bậc tiệm cận.

### Kích thước không phải lũy thừa chính xác của \(b\)

Khi \(n\) không phải lũy thừa của \(b\), bài toán con thường có kích thước \(\lfloor n/b\rfloor\) hoặc \(\lceil n/b\rceil\). Độ sâu vẫn là \(\Theta(\log n)\). Với chi phí và kích thước đơn điệu, các sai khác làm tròn chuẩn không thay đổi kết quả tiệm cận của phép phân tích cây.

Nếu kích thước bài toán con hoặc chi phí có hành vi bất thường, không đơn điệu hay có các ngưỡng đặc biệt, cần kiểm tra riêng thay vì áp dụng kết quả một cách máy móc.

## 9. Những lỗi thường gặp

- **Nhầm \(n^d/\log n\) với \(n^d\):** mẫu số logarit làm chi phí mỗi mức giảm, và tổng cuối cùng khác trường hợp cân bằng thông thường.
- **Kết luận \(n^d\) vì chi phí gốc nhỏ hơn \(n^d\):** phải cộng tất cả các mức; tổng điều hòa tăng theo \(\log\log n\).
- **Kết luận \(n^d\log n\) vì cây có \(\log n\) mức:** chi phí mỗi mức không bằng nhau, nên không thể nhân chi phí gốc với số mức.
- **Bỏ qua số lá:** khi tổng các mức bị chặn, chi phí lá \(\Theta(n^d)\) vẫn phải được tính.
- **Dùng công thức Master cơ bản ngoài miền điều kiện:** trường hợp log mũ \(-1\) là điểm biên cần tổng điều hòa.
- **Thay \(k=-1\) vào công thức dành cho \(k>-1\):** sẽ bỏ lỡ \(\log\log n\).
- **Nhầm hai nguồn của log log:** một trường hợp đến từ tổng điều hòa, trường hợp khác đến từ độ sâu đệ quy.
- **Quên cơ số logarit:** đổi cơ số chỉ thay hằng số nhân, nhưng cần nhất quán khi đổi từ \(\log_b n\) sang log tự nhiên.
- **Dùng \(\log 1\) ở lá:** phải tách điều kiện cơ sở hoặc đặt ngưỡng dừng cố định lớn hơn 1.
- **Bỏ qua mô hình song song:** độ sâu, tổng công việc và bộ nhớ đồng thời là các đại lượng khác nhau.

## 10. Quy trình giải một hệ thức ở trường hợp biên

Khi gặp hệ thức có vẻ nằm ở ranh giới Master, hãy thực hiện:

1. Đưa hệ thức về dạng \(T(n)=aT(n/b)+f(n)\).
2. Tính \(d=\log_b a\).
3. So sánh \(f(n)\) với \(n^d\).
4. Nếu \(f(n)=\Theta(n^d/\log n)\), đánh dấu đây là trường hợp biên.
5. Giả sử \(n=b^L\) để dựng cây; ghi số nút và kích thước bài toán ở mỗi mức.
6. Tính tổng chi phí của một mức, không chỉ chi phí tại gốc.
7. Đổi chỉ số sang độ sâu còn lại \(j=L-i\).
8. Nhận diện tổng điều hòa \(\sum 1/j\).
9. Dùng \(H_L=\Theta(\log L)\) và \(L=\Theta(\log n)\).
10. Tính riêng chi phí lá, rồi so sánh với tổng chi phí các mức.
11. Nêu giả định về ngưỡng cơ sở, làm tròn và mô hình tính toán.
12. Nếu thấy \(\log\log n\), kiểm tra nó đến từ tổng mức hay từ độ sâu đệ quy.

## Kết luận

Trong hệ thức chia để trị cân bằng \(T(n)=aT(n/b)+f(n)\), đặt \(d=\log_b a\). Khi chi phí ngoài đệ quy ở đúng dạng \(f(n)=\Theta(n^d/\log n)\), chi phí mỗi mức sau khi triệt tiêu số nút với kích thước bài toán có dạng \(n^d/j\), trong đó \(j\) là độ sâu còn lại. Tổng các mức là \(n^d\) nhân số điều hòa \(H_{\Theta(\log n)}\), vì vậy:

\[
T(n)=\Theta(n^d\log\log n)
\]

Đây là trường hợp biên giữa tổng tăng theo lũy thừa của logarit và tổng bị chặn. Muốn áp dụng đúng, cần xác định số mũ cân bằng, cộng chi phí từng mức, tính cả lá và nêu rõ giả định. Đồng thời, hãy phân biệt kết quả này với những hệ thức như \(R(n)=R(\sqrt n)+\Theta(1)\), nơi \(\log\log n\) xuất hiện trực tiếp từ độ sâu đệ quy.
