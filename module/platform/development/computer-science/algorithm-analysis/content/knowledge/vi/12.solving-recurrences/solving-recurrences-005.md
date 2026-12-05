+# Tổng chi phí khi các mức bằng nhau, tăng dần hoặc giảm dần

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Dựng cây đệ quy cho một hệ thức truy hồi chia nhỏ bài toán.
- Tính số nút và chi phí tại từng mức của cây.
- Phân biệt chi phí mỗi nút với tổng chi phí của cả mức.
- Nhận biết khi tổng chi phí các mức bằng nhau, tăng dần hoặc giảm dần khi đi từ gốc xuống lá.
- Dùng tổng cấp số nhân để xác định mức nào chi phối tổng thời gian.
- Tính riêng chi phí tại lá và kết hợp nó với chi phí các mức bên trong.
- Giải các truy hồi quen thuộc bằng cách cộng chi phí theo mức.
- Nhận ra những trường hợp cây không đều hoặc chi phí có thêm thừa số logarit cần phân tích trực tiếp.

## 1. Ý tưởng: chia bài toán thành các mức

Nhiều thuật toán giải một bài toán bằng cách chia nó thành các bài toán con, giải từng bài toán con rồi kết hợp kết quả. Hệ thức truy hồi mô tả thời gian chạy theo kích thước đầu vào. Một dạng thường gặp là:

\[
T(n)=aT(n/b)+f(n),
\]

trong đó:

- \(n\) là kích thước bài toán hiện tại.
- \(a\) là số bài toán con được tạo ra.
- Mỗi bài toán con có kích thước xấp xỉ \(n/b\), với \(b>1\).
- \(f(n)\) là chi phí thực hiện tại nút hiện tại, ngoài thời gian giải các bài toán con.
- \(T(1)=\Theta(1)\) là điều kiện cơ sở minh họa cho trường hợp bài toán đủ nhỏ.

Cây đệ quy biểu diễn cách bài toán được chia nhỏ. Gốc là bài toán ban đầu. Mỗi nút trong tạo ra \(a\) nút con. Các nút ở cùng độ sâu tạo thành một mức.

Để tính tổng thời gian, ta không chỉ xem một nút tốn bao nhiêu. Ta cần nhân chi phí của một nút với số nút ở mức đó, sau đó cộng chi phí của tất cả các mức và các lá.

Ba tình huống quan trọng là:

1. Tổng chi phí của mỗi mức gần như bằng nhau.
2. Tổng chi phí tăng dần khi đi từ gốc xuống lá.
3. Tổng chi phí giảm dần khi đi từ gốc xuống lá.

Mức chi phối tổng thời gian sẽ khác nhau trong ba tình huống này.

## 2. Số nút và chi phí của một mức

Xét truy hồi:

\[
T(n)=aT(n/b)+f(n)
\]

với giả định \(n\) là lũy thừa của \(b\) để việc tính toán dễ theo dõi.

Ở mức 0, cây có một nút là bài toán gốc, kích thước \(n\).

Ở mức 1, có \(a\) nút, mỗi nút có kích thước \(n/b\).

Ở mức 2, có \(a^2\) nút, mỗi nút có kích thước \(n/b^2\).

Tổng quát, tại mức \(i\):

- Số nút là \(a^i\).
- Kích thước mỗi bài toán con là \(n/b^i\).
- Chi phí tại mỗi nút là \(f(n/b^i)\).
- Tổng chi phí của mức là:

\[
C_i=a^i f\left(\frac{n}{b^i}\right).
\]

Đây là công thức quan trọng nhất của phương pháp cây đệ quy. Cần phân biệt \(f(n/b^i)\), là chi phí của một nút, với \(C_i\), là chi phí của toàn bộ mức.

### Ví dụ nhỏ

Xét:

\[
T(n)=2T(n/2)+n.
\]

Tại mức \(i\):

- Có \(2^i\) nút.
- Mỗi nút xử lý bài toán kích thước \(n/2^i\).
- Mỗi nút làm công việc tuyến tính \(n/2^i\).

Vì thế:

\[
C_i
=2^i\cdot\frac{n}{2^i}
=n.
\]

Mỗi mức tốn tổng cộng \(n\), dù số nút tăng gấp đôi sau mỗi mức. Số nút tăng nhưng công việc của mỗi nút giảm tương ứng.

## 3. Chiều cao của cây và chi phí tại lá

Cây tiếp tục chia cho đến khi kích thước bài toán con bằng hằng số. Nếu kích thước tại mức \(L\) là:

\[
\frac{n}{b^L}=1,
\]

thì:

\[
L=\log_b n.
\]

Do đó, cây có \(\Theta(\log n)\) mức theo chiều sâu khi \(b\) là hằng số lớn hơn 1.

Tại mức lá, số nút là:

\[
a^L
=a^{\log_b n}
=n^{\log_b a}.
\]

Nếu mỗi lá giải một bài toán cơ sở với chi phí \(\Theta(1)\), tổng chi phí lá là:

\[
C_{\mathrm{leaf}}=\Theta(n^{\log_b a}).
\]

Tổng thời gian có thể viết:

\[
T(n)
=
\sum_{i=0}^{L-1}
a^i f\left(\frac{n}{b^i}\right)
+\Theta(a^L).
\]

Ta cộng các mức bên trong từ 0 đến \(L-1\), sau đó cộng riêng các lá. Một số cách trình bày tính lá như mức cuối cùng; cách nào cũng được nếu không đếm lá hai lần.

Nếu \(n\) không phải lũy thừa của \(b\), kích thước bài toán con thường được làm tròn bằng floor hoặc ceiling. Chiều cao khi đó vẫn là \(\Theta(\log n)\), và các cận tiệm cận thường không thay đổi nếu việc làm tròn không làm thay đổi cấu trúc phân rã đáng kể.

## 4. Dùng chi phí mức để tìm tổng thời gian

Giả sử chi phí của các mức lần lượt là:

\[
C_0,C_1,C_2,\ldots,C_{L-1}.
\]

Tổng chi phí phần bên trong cây là:

\[
C_{\mathrm{internal}}
=\sum_{i=0}^{L-1}C_i.
\]

Sau đó cộng chi phí lá.

Nếu các mức có chi phí gần bằng nhau, ta nhân chi phí một mức với số mức. Nếu chi phí tăng hoặc giảm theo một tỉ lệ ổn định, ta dùng tổng cấp số nhân.

Điểm quan trọng là **cộng tổng chi phí của các mức**, không lấy chi phí của một nút đại diện cho cả mức và cũng không chỉ đếm số mức.

## 5. Trường hợp các mức có chi phí bằng nhau

Nếu mọi mức bên trong đều có chi phí cùng bậc:

\[
C_i=\Theta(g(n)),
\]

và có \(\Theta(\log n)\) mức, thì:

\[
C_{\mathrm{internal}}
=
\Theta(g(n)\log n).
\]

Cần so sánh thêm với chi phí lá. Trong trường hợp các mức bằng nhau điển hình của truy hồi \(aT(n/b)+f(n)\), chi phí lá thường không lớn hơn tổng chi phí bên trong đã tính.

### Ví dụ 1: truy hồi của Merge Sort

Merge Sort chia mảng thành hai nửa, sắp xếp đệ quy từng nửa rồi trộn hai nửa trong thời gian tuyến tính:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Tại mức \(i\):

- Có \(2^i\) bài toán con.
- Mỗi bài toán con có kích thước \(n/2^i\).
- Chi phí trộn tại mỗi nút là \(\Theta(n/2^i)\).

Tổng chi phí mức:

\[
C_i
=
2^i\cdot\Theta(n/2^i)
=
\Theta(n).
\]

Cây có \(\log_2 n\) mức bên trong. Vì mỗi mức tốn \(\Theta(n)\):

\[
C_{\mathrm{internal}}=\Theta(n\log n).
\]

Số lá là \(n\), mỗi lá tốn \(\Theta(1)\), nên chi phí lá là \(\Theta(n)\). Tổng cộng:

\[
T(n)=\Theta(n\log n+n)
=\boxed{\Theta(n\log n)}.
\]

### Sơ đồ chi phí theo mức

| Mức | Số bài toán con | Kích thước mỗi bài toán | Tổng chi phí mức |
|---:|---:|---:|---:|
| 0 | \(1\) | \(n\) | \(n\) |
| 1 | \(2\) | \(n/2\) | \(n\) |
| 2 | \(4\) | \(n/4\) | \(n\) |
| 3 | \(8\) | \(n/8\) | \(n\) |
| \(i\) | \(2^i\) | \(n/2^i\) | \(n\) |
| \(\log_2 n\) | \(n\) lá | \(1\) | \(n\) |

Mỗi mức có tổng chi phí bằng nhau. Do đó, số mức tạo ra thừa số \(\log n\).

### Ví dụ 2: bốn bài toán con, mỗi bài toán bằng một nửa

Xét:

\[
T(n)=4T(n/2)+\Theta(n^2).
\]

Tại mức \(i\):

\[
C_i
=
4^i\cdot\Theta\left((n/2^i)^2\right)
=
4^i\cdot\Theta(n^2/4^i)
=
\Theta(n^2).
\]

Có \(\log_2 n\) mức bên trong, nên tổng chi phí bên trong là \(\Theta(n^2\log n)\). Số lá là \(4^{\log_2 n}=n^2\), mỗi lá tốn hằng số, nên chi phí lá là \(\Theta(n^2)\).

Vì vậy:

\[
T(n)=\Theta(n^2\log n).
\]

## 6. Trường hợp chi phí mức tăng dần

Nếu tổng chi phí mức sau lớn hơn mức trước theo một tỉ lệ lớn hơn 1, các mức gần lá tốn nhiều thời gian hơn.

Giả sử:

\[
C_i=\Theta(g(n)r^i),\qquad r>1.
\]

Tổng các mức bên trong là:

\[
C_{\mathrm{internal}}
=
\Theta\left(g(n)\sum_{i=0}^{L-1}r^i\right).
\]

Với cấp số nhân có công bội \(r>1\):

\[
\sum_{i=0}^{L-1}r^i
=
\frac{r^L-1}{r-1}
=
\Theta(r^L).
\]

Do đó:

\[
C_{\mathrm{internal}}=\Theta(g(n)r^L).
\]

Tổng bị chi phối bởi các mức cuối. Phải cộng chi phí lá và kiểm tra rằng nó cùng bậc hoặc nhỏ hơn mức cuối; với truy hồi chia đều và chi phí cơ sở hằng số trong ví dụ chuẩn, chi phí lá thường cùng bậc với mức trong cùng.

### Ví dụ: ba bài toán con, mỗi bài toán bằng một nửa

Xét:

\[
T(n)=3T(n/2)+\Theta(n).
\]

Tại mức \(i\):

- Có \(3^i\) nút.
- Mỗi nút có kích thước \(n/2^i\).
- Mỗi nút làm công việc \(\Theta(n/2^i)\).

Vậy:

\[
C_i
=
3^i\cdot\Theta(n/2^i)
=
\Theta\left(n(3/2)^i\right).
\]

Công bội \(3/2>1\), nên chi phí tăng dần khi đi xuống cây. Mức gần lá chi phối tổng.

Với \(L=\log_2 n\):

\[
C_{\mathrm{internal}}
=
\Theta\left(n(3/2)^L\right).
\]

Thay \(L=\log_2 n\):

\[
n(3/2)^{\log_2 n}
=
n\cdot n^{\log_2(3/2)}
=
n^{1+\log_2(3/2)}
=
n^{\log_2 3}.
\]

Số lá cũng là:

\[
3^L=3^{\log_2 n}=n^{\log_2 3}.
\]

Mỗi lá có chi phí hằng số, do đó:

\[
T(n)=\boxed{\Theta(n^{\log_2 3})}.
\]

### Cách hiểu trực quan

Ở mức gốc, có một nút làm việc tuyến tính \(n\). Xuống một mức, số nút tăng gấp ba nhưng kích thước mỗi bài toán chỉ giảm một nửa. Tổng công việc vì thế tăng theo hệ số \(3/2\).

Ở gần lá có rất nhiều bài toán nhỏ. Dù mỗi bài toán nhỏ chỉ tốn ít công việc, số lượng lớn làm tổng chi phí của các mức cuối trở thành phần chi phối.

## 7. Trường hợp chi phí mức giảm dần

Nếu tổng chi phí mỗi mức giảm theo một tỉ lệ nhỏ hơn 1, phần lớn công việc nằm ở gốc và các mức trên.

Giả sử:

\[
C_i=\Theta(g(n)r^i),\qquad 0<r<1.
\]

Tổng các mức bên trong là:

\[
C_{\mathrm{internal}}
=
\Theta\left(g(n)\sum_{i=0}^{L-1}r^i\right).
\]

Tổng cấp số nhân bị chặn bởi:

\[
\sum_{i=0}^{L-1}r^i
\leq \frac{1}{1-r}
=O(1).
\]

Mặt khác, tổng có chứa mức gốc với chi phí \(\Theta(g(n))\). Vì thế:

\[
C_{\mathrm{internal}}=\Theta(g(n)).
\]

Nếu chi phí lá không lớn hơn bậc này, toàn bộ truy hồi được chi phối bởi gốc và một số mức đầu.

### Ví dụ: chi phí bậc hai tại mỗi nút

Xét:

\[
T(n)=2T(n/2)+\Theta(n^2).
\]

Tại mức \(i\):

\[
C_i
=
2^i\cdot\Theta\left((n/2^i)^2\right)
=
\Theta(n^2/2^i).
\]

Công bội là \(1/2<1\). Tổng chi phí bên trong:

\[
C_{\mathrm{internal}}
=
\Theta\left(
n^2\sum_{i=0}^{L-1}(1/2)^i
\right)
=
\Theta(n^2).
\]

Số lá là \(n\), nên chi phí lá là \(\Theta(n)\), nhỏ hơn \(\Theta(n^2)\). Kết quả:

\[
T(n)=\boxed{\Theta(n^2)}.
\]

Mức gốc đã làm \(\Theta(n^2)\) công việc. Các mức sau có tổng cộng không vượt quá một hằng số nhân với chi phí đó.

### Cách hiểu trực quan

Ở mỗi mức, số nút tăng gấp đôi, nhưng chi phí tại một nút giảm theo bình phương kích thước bài toán. Vì kích thước giảm một nửa, chi phí mỗi nút giảm bốn lần. Tổng mức vì vậy giảm còn một nửa so với mức trước.

## 8. Quy tắc tổng quát với chi phí nút là lũy thừa

Xét trường hợp:

\[
T(n)=aT(n/b)+\Theta(n^d),
\]

với \(a\geq1\), \(b>1\), \(d\geq0\).

Tại mức \(i\):

\[
C_i
=
a^i\Theta\left((n/b^i)^d\right)
=
\Theta\left(n^d(a/b^d)^i\right).
\]

Đặt:

\[
r=\frac{a}{b^d}.
\]

Giá trị \(r\) cho biết tổng chi phí mỗi mức biến đổi như thế nào khi đi xuống cây.

| Điều kiện | Chi phí mức | Phần chi phối | Tổng thời gian |
|---|---|---|---|
| \(a=b^d\), \(r=1\) | Bằng nhau | Tất cả các mức | \(\Theta(n^d\log n)\) |
| \(a>b^d\), \(r>1\) | Tăng dần | Các mức cuối và lá | \(\Theta(n^{\log_b a})\) |
| \(a<b^d\), \(0<r<1\) | Giảm dần | Gốc và các mức đầu | \(\Theta(n^d)\) |

Bảng này giả định chi phí cơ sở ở lá là \(\Theta(1)\), số bài toán con và kích thước con có dạng đều như truy hồi đã nêu, và \(f(n)=\Theta(n^d)\).

### Liên hệ với số mũ tới hạn

Số mũ:

\[
d_*=\log_b a
\]

là số mũ xác định số lá:

\[
a^{\log_b n}=n^{d_*}.
\]

So sánh \(d\) với \(d_*\):

- Nếu \(d=d_*\), chi phí mức bằng nhau.
- Nếu \(d<d_*\), số nút tăng nhanh hơn mức giảm chi phí của từng nút; chi phí mức tăng.
- Nếu \(d>d_*\), chi phí mỗi nút giảm đủ nhanh để tổng chi phí mức giảm.

Đây là cách nhìn trực quan về ba trường hợp cơ bản trong định lý Master.

## 9. Tính tổng bằng công thức cấp số nhân

Khi chi phí mức có dạng:

\[
C_i=K r^i,
\]

với \(K\) không phụ thuộc \(i\), ta dùng:

\[
\sum_{i=0}^{L-1}Kr^i
=
K\frac{1-r^L}{1-r},
\qquad r\neq1.
\]

Có ba trường hợp:

- Nếu \(r=1\), tổng bằng \(KL\).
- Nếu \(r>1\), tổng có bậc bằng số hạng cuối \(Kr^{L-1}\).
- Nếu \(0<r<1\), tổng có bậc bằng số hạng đầu \(K\).

Vì \(L=\Theta(\log n)\), trường hợp \(r=1\) tạo ra thừa số logarit. Hai trường hợp còn lại không nhân thêm \(\log n\) khi tổng được chi phối bởi một đầu của cấp số nhân.

### Minh họa số học

Giả sử chi phí các mức lần lượt là:

- Bằng nhau: \(100,100,100,100,100\). Tổng là \(500\), bằng chi phí một mức nhân số mức.
- Tăng dần: \(1,2,4,8,16\). Tổng là \(31\), gần với số hạng cuối \(16\) theo một hằng số.
- Giảm dần: \(16,8,4,2,1\). Tổng cũng là \(31\), gần với số hạng đầu \(16\).

Khi số mức tăng lên, tỷ lệ giữa tổng và đầu mút của cấp số nhân vẫn bị chặn bởi một hằng số nếu công bội khác 1. Riêng trường hợp bằng nhau, tổng tăng tuyến tính theo số mức.

## 10. Không nhầm chi phí mỗi nút với chi phí cả mức

Một lỗi phổ biến là nhìn thấy số nút tăng và kết luận chi phí mức tăng. Điều đó chưa đủ. Cần nhân số nút với chi phí tại một nút.

Ví dụ, với:

\[
T(n)=2T(n/2)+n,
\]

số nút tăng gấp đôi sau mỗi mức. Tuy nhiên, kích thước mỗi nút giảm một nửa và chi phí nút là tuyến tính theo kích thước. Tổng chi phí mức vẫn bằng \(n\).

Ngược lại, với:

\[
T(n)=2T(n/2)+n^2,
\]

số nút vẫn tăng gấp đôi, nhưng chi phí một nút giảm còn một phần tư. Tổng chi phí mức giảm còn một nửa.

Do đó, số nút là một phần của phép tính, không phải kết luận cuối cùng.

## 11. Khi chi phí có thêm thừa số logarit

Không phải mọi hàm \(f(n)\) đều là một lũy thừa thuần túy \(n^d\). Nếu có thừa số logarit, chi phí mức có thể không còn là cấp số nhân với công bội cố định.

Ví dụ:

\[
T(n)=2T(n/2)+\Theta(n\log n).
\]

Tại mức \(i\), có \(2^i\) nút, mỗi nút có kích thước \(n/2^i\). Chi phí một nút là:

\[
\Theta\left(\frac{n}{2^i}\log\frac{n}{2^i}\right).
\]

Tổng chi phí mức:

\[
C_i
=
\Theta\left(
n\left(\log n-i\right)
\right)
\]

nếu dùng log cơ số 2 và \(n\) là lũy thừa của 2.

Chi phí mức giảm dần theo dạng tuyến tính theo số mức còn lại, chứ không giảm theo một công bội cố định. Cộng các mức:

\[
C_{\mathrm{internal}}
=
\Theta\left(
n\sum_{i=0}^{L-1}(L-i)
\right)
=
\Theta(nL^2)
=
\Theta(n\log^2 n).
\]

Chi phí lá là \(\Theta(n)\), nên:

\[
T(n)=\Theta(n\log^2 n).
\]

Ví dụ này nhắc rằng phải tính \(C_i=a^i f(n/b^i)\) trực tiếp. Không thể chỉ nhìn \(a/b^d=1\) rồi kết luận mọi mức bằng nhau khi \(f(n)\) còn có thừa số logarit.

## 12. Cây không đều và bài toán con có kích thước khác nhau

Một số thuật toán không tạo ra \(a\) bài toán con có cùng kích thước. Ví dụ:

\[
T(n)=T(n/3)+T(2n/3)+\Theta(n).
\]

Tại mỗi nút, hai bài toán con có kích thước khác nhau. Khi đó, công thức \(a^i f(n/b^i)\) không áp dụng trực tiếp vì các nút cùng mức không nhất thiết có cùng kích thước.

Ta vẫn có thể dùng cây đệ quy, nhưng cần cộng chi phí của từng nút:

\[
C_i=\sum_{v\in\text{mức }i} f(n_v),
\]

trong đó \(n_v\) là kích thước bài toán tại nút \(v\).

Với ví dụ trên, hai bài toán con có tổng kích thước:

\[
n/3+2n/3=n.
\]

Nếu chi phí tại một nút là tỷ lệ với kích thước, tổng chi phí của một mức đầy đủ có thể là \(\Theta(n)\). Chiều cao cây vẫn là \(\Theta(\log n)\), vì mỗi nhánh giảm kích thước theo một tỷ lệ hằng số. Khi đó tổng thời gian là \(\Theta(n\log n)\), với điều kiện cấu trúc cây và các lá phù hợp với lập luận này.

Có thể thấy cận này trong ví dụ cụ thể: ở mọi mức nguyên \(i<\log_3 n\), ngay cả nhánh giảm nhanh nhất cũng có kích thước lớn hơn 1, nên mọi nút ở các mức đó vẫn là nút trong. Tổng kích thước các nút ở một mức bằng \(n\), vì mỗi lần chia, kích thước hai con cộng lại bằng kích thước nút cha. Do đó có \(\Theta(\log n)\) mức đầu, mỗi mức đóng góp \(\Theta(n)\). Mặt khác, ở bất kỳ mức nào, tổng kích thước các nút đang hoạt động không vượt quá \(n\), và chiều cao cây là \(O(\log n)\). Hai phía cho tổng thời gian \(\Theta(n\log n)\), bỏ qua sai số làm tròn không ảnh hưởng bậc.

Khi kích thước con không đều, hãy cộng theo kích thước thật của các nút hoặc tìm một đại lượng bất biến cho tổng chi phí mức. Không nên ép cây không đều vào công thức dành cho cây đều.

## 13. Các bước giải truy hồi bằng tổng chi phí mức

Có thể dùng quy trình sau cho một truy hồi chia để trị:

1. **Viết dạng truy hồi:** xác định số bài toán con, kích thước mỗi bài toán con, chi phí kết hợp và điều kiện cơ sở.
2. **Xác định mức \(i\):** tính số nút tại mức đó.
3. **Xác định kích thước nút:** tính kích thước mỗi bài toán con sau \(i\) lần chia.
4. **Tính chi phí một nút:** thay kích thước mức \(i\) vào hàm chi phí ngoài truy hồi.
5. **Tính chi phí cả mức:** nhân số nút với chi phí mỗi nút, hoặc cộng trực tiếp nếu cây không đều.
6. **Tính chiều cao:** giải điều kiện kích thước bài toán con đạt ngưỡng cơ sở.
7. **Tính chi phí lá:** số lá nhân chi phí cơ sở.
8. **Cộng các mức:** nhận diện tổng hằng, cấp số nhân tăng hoặc cấp số nhân giảm; nếu không có dạng đơn giản, tính tổng trực tiếp.
9. **So sánh các thành phần:** xác định phần chi phối giữa các mức bên trong và các lá.
10. **Rút gọn tiệm cận:** bỏ hằng số và số hạng bậc thấp sau khi đã có tổng đúng.

## 14. Những lỗi thường gặp

- **Chỉ đếm số nút của một mức.** Cần nhân với chi phí tại mỗi nút.
- **Chỉ tính chi phí nút gốc.** Các bài toán con có thể tạo ra tổng công việc lớn hơn gốc.
- **Quên số mức.** Các mức bằng nhau tạo ra thừa số \(\log n\) khi chiều cao là \(\Theta(\log n)\).
- **Quên chi phí lá.** Số lá có thể là \(n^{\log_b a}\), không phải lúc nào cũng nhỏ.
- **Nhầm hướng tăng và giảm.** Khi đi từ gốc xuống lá, phải quan sát tổng chi phí cả mức.
- **Dùng tổng cấp số nhân sai trường hợp.** Công bội bằng 1, lớn hơn 1 và nhỏ hơn 1 có kết quả khác nhau.
- **Coi \(f(n)\) luôn là \(n^d\).** Thừa số logarit hoặc dạng hàm khác có thể làm chi phí mức biến đổi không theo công bội cố định.
- **Áp dụng công thức cây đều cho cây không đều.** Khi kích thước bài toán con khác nhau, phải cộng chi phí từng nút hoặc tìm bất biến thích hợp.
- **Đếm lá hai lần.** Hãy thống nhất các mức bên trong kết thúc ở đâu và phần lá được tính ở đâu.
- **Rút gọn quá sớm.** Giữ biểu thức tổng cho đến khi xác định được mức chi phối.

## 15. Tự kiểm tra

### Câu 1

Với truy hồi \(T(n)=2T(n/2)+n\), tổng chi phí mỗi mức bên trong là bao nhiêu?

**Đáp án:** \(\Theta(n)\). Mức \(i\) có \(2^i\) nút, mỗi nút tốn \(\Theta(n/2^i)\), nên tích bằng \(\Theta(n)\).

### Câu 2

Nếu có \(\Theta(\log n)\) mức và mỗi mức tốn \(\Theta(n^2)\), tổng chi phí các mức là bao nhiêu?

**Đáp án:** \(\Theta(n^2\log n)\), vì các mức có cùng bậc chi phí và số mức là \(\Theta(\log n)\). Cần kiểm tra thêm chi phí lá để hoàn tất truy hồi.

### Câu 3

Với truy hồi \(T(n)=3T(n/2)+n\), chi phí mức tăng hay giảm khi đi xuống cây?

**Đáp án:** Tăng theo công bội \(3/2\), vì mức \(i\) tốn \(\Theta(n(3/2)^i)\). Các mức cuối và lá chi phối tổng.

### Câu 4

Với truy hồi \(T(n)=2T(n/2)+n^2\), vì sao tổng thời gian là \(\Theta(n^2)\)?

**Đáp án:** Chi phí mức \(i\) là \(\Theta(n^2/2^i)\), giảm theo công bội \(1/2\). Tổng các mức bị chặn bởi một hằng số nhân với chi phí mức gốc; chi phí lá \(\Theta(n)\) nhỏ hơn.

### Câu 5

Vì sao không thể kết luận các mức bằng nhau chỉ từ điều kiện \(a=b^d\) nếu \(f(n)=n^d\log n\)?

**Đáp án:** Thừa số \(\log(n/b^i)\) thay đổi theo mức. Tổng chi phí mức có dạng \(\Theta(n^d(\log n-i))\), nên các mức không bằng nhau. Cần cộng trực tiếp để thu được tổng phù hợp.

## Kết luận

Cây đệ quy biến một hệ thức truy hồi thành tổng chi phí của các mức. Với truy hồi đều \(T(n)=aT(n/b)+f(n)\), mức \(i\) có \(a^i\) nút và tổng chi phí \(a^i f(n/b^i)\). Nếu chi phí mức bằng nhau, tổng thường có thêm thừa số \(\log n\); nếu tăng theo cấp số nhân, các mức cuối và lá chi phối; nếu giảm theo cấp số nhân, gốc và các mức đầu chi phối. Luôn tính riêng chi phí lá, kiểm tra dạng thật của \(f(n)\), rồi mới rút gọn tổng. Khi cây không đều hoặc có thừa số logarit, hãy cộng chi phí theo kích thước thực tế của từng mức thay vì áp dụng máy móc một công thức đơn giản.
