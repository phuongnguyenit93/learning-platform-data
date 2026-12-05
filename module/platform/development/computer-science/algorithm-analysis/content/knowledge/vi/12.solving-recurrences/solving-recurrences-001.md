# Khai triển liên tiếp và xác định số mức

Khi phân tích một thuật toán đệ quy, ta thường gặp một hệ thức truy hồi mô tả thời gian chạy theo kích thước đầu vào. Khai triển liên tiếp là cách thay thế lời gọi đệ quy bằng chính hệ thức của nó nhiều lần, cho đến khi mọi bài toán con đạt trường hợp cơ sở. Cách làm này cho biết thuật toán thực hiện bao nhiêu mức đệ quy, mỗi mức xử lý bao nhiêu công việc và tổng chi phí hình thành như thế nào.

Trong phân tích thuật toán, kết quả cần giải thích được sự tăng trưởng của thời gian theo kích thước đầu vào. Vì vậy, ta phải phân biệt độ sâu đệ quy, số lời gọi ở một mức và tổng chi phí tại mức đó. Ba đại lượng này có liên quan nhưng không đồng nhất.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Chuyển một hệ thức truy hồi thành các bước khai triển liên tiếp.
- Xác định điều kiện dừng và số lần khai triển cần thiết.
- Phân biệt số mức, độ sâu đệ quy, số bài toán con và số lời gọi đệ quy.
- Viết tổng chi phí theo từng mức và chi phí ở các trường hợp cơ sở.
- Dùng phép khai triển để phân tích các hệ thức chia nhỏ đầu vào, giảm đầu vào theo một lượng cố định và giảm theo một tỉ lệ thay đổi.
- Kiểm tra kết quả bằng cách xét các trường hợp đầu vào nhỏ và đối chiếu với cấu trúc của thuật toán.

## 2. Hệ thức truy hồi và ý tưởng khai triển

Một thuật toán có thể giải một bài toán kích thước \(n\) bằng cách:

1. Thực hiện một lượng công việc trực tiếp.
2. Gọi đệ quy để giải một hoặc nhiều bài toán con nhỏ hơn.
3. Kết hợp kết quả và trả về.

Với thuật toán tạo ra \(a\) bài toán con, mỗi bài toán có kích thước xấp xỉ \(n/b\), một mô hình thường gặp là:

\[
T(n)=aT(n/b)+f(n), \qquad n>n_0.
\]

Trong đó:

- \(T(n)\) là thời gian chạy trên đầu vào kích thước \(n\).
- \(a\) là số bài toán con ở mỗi lời gọi, thường là một hằng số nguyên dương.
- \(b>1\) là hệ số thu nhỏ kích thước.
- \(f(n)\) là chi phí trực tiếp của một lời gọi ở kích thước \(n\), chưa tính thời gian của các lời gọi con.
- \(n_0\) là ngưỡng trường hợp cơ sở. Khi \(n\le n_0\), thuật toán dừng đệ quy và có chi phí cơ sở \(T(n)\).

Để khai triển, ta thay \(T(n/b)\) bằng hệ thức truy hồi tương ứng:

\[
\begin{aligned}
T(n)
&=aT(n/b)+f(n)\\
&=a\left(aT(n/b^2)+f(n/b)\right)+f(n)\\
&=a^2T(n/b^2)+a f(n/b)+f(n).
\end{aligned}
\]

Tiếp tục thay thế, sau ba lần khai triển ta có:

\[
T(n)=a^3T(n/b^3)+a^2f(n/b^2)+af(n/b)+f(n).
\]

Mỗi lần khai triển đưa lời gọi đệ quy xuống một mức nhỏ hơn. Sau \(k\) lần, công thức tổng quát là:

\[
\boxed{
T(n)=a^kT(n/b^k)+
\sum_{i=0}^{k-1}a^i f(n/b^i)
}
\]

Công thức có hai phần:

- \(a^kT(n/b^k)\): chi phí của các bài toán con còn lại sau \(k\) mức khai triển.
- Tổng \(\sum_{i=0}^{k-1}a^i f(n/b^i)\): toàn bộ công việc trực tiếp đã thực hiện ở các mức từ \(0\) đến \(k-1\).

Chỉ được dừng khai triển khi kích thước bài toán con đã đạt điều kiện cơ sở. Do đó, bước tiếp theo là tìm \(k\).

## 3. Xác định số mức bằng điều kiện dừng

Ở mô hình chia cho \(b\), kích thước một bài toán con sau \(k\) lần thu nhỏ là:

\[
n_k=\frac{n}{b^k}.
\]

Ta dừng khi:

\[
\frac{n}{b^k}\le n_0.
\]

Biến đổi bất đẳng thức:

\[
b^k\ge\frac{n}{n_0}
\]

và vì \(b>1\):

\[
k\ge\log_b\left(\frac{n}{n_0}\right).
\]

Số lần khai triển nguyên nhỏ nhất thỏa mãn điều kiện là:

\[
\boxed{
L=\left\lceil\log_b\left(\frac{n}{n_0}\right)\right\rceil
}
\]

Ở đây, \(L\) là số lần đi từ mức gốc xuống mức trường hợp cơ sở, hay số cạnh trên một đường đi từ gốc đến lá trong cây đệ quy cân bằng. Nếu đánh số mức bắt đầu từ \(0\), mức gốc là mức \(0\), còn mức lá là mức \(L\). Vì thế, cây có \(L+1\) mức nếu tính cả mức gốc và mức lá.

Khi \(n_0\) là hằng số, ta thường viết gọn:

\[
L=\Theta(\log_b n)=\Theta(\log n).
\]

Cơ số của logarit chỉ làm thay đổi một hệ số hằng số, nên không làm thay đổi lớp tăng trưởng tiệm cận.

### Ví dụ: chia đôi đầu vào

Giả sử mỗi lần gọi đệ quy, kích thước giảm từ \(n\) xuống \(n/2\), và trường hợp cơ sở có kích thước \(1\). Chọn \(n=1024=2^{10}\). Ta có:

\[
\frac{1024}{2^k}\le 1
\iff 2^k\ge 1024
\iff k\ge 10.
\]

Vậy cần \(L=10\) lần thu nhỏ. Các kích thước lần lượt là:

\[
1024,\ 512,\ 256,\ 128,\ 64,\ 32,\ 16,\ 8,\ 4,\ 2,\ 1.
\]

Có 10 lần chuyển từ một mức sang mức tiếp theo và 11 mức nếu tính cả mức đầu tiên có kích thước \(1024\) lẫn mức cuối có kích thước \(1\).

Với kích thước nguyên không phải lũy thừa chính xác của \(b\), thuật toán thường dùng phép chia lấy phần nguyên hoặc làm tròn lên. Khi đó, số mức chính xác phụ thuộc quy tắc làm tròn và điều kiện cơ sở. Tuy nhiên, các quy tắc này thường chỉ làm thay đổi số mức một lượng nhỏ; bậc tăng trưởng vẫn là \(\Theta(\log n)\). Nếu cần số mức chính xác cho một đầu vào cụ thể, hãy lần theo đúng quy tắc cập nhật kích thước của thuật toán thay vì áp dụng máy móc công thức cho mô hình liên tục.

## 4. Công việc tại từng mức

Xác định được số mức vẫn chưa đủ để kết luận thời gian chạy. Ta cần tính công việc của tất cả lời gọi ở mỗi mức.

Với hệ thức:

\[
T(n)=aT(n/b)+f(n),
\]

ở mức \(i\), bắt đầu từ mức \(0\):

- Có \(a^i\) bài toán con.
- Mỗi bài toán con có kích thước \(n/b^i\).
- Mỗi lời gọi thực hiện công việc trực tiếp \(f(n/b^i)\).
- Tổng công việc trực tiếp của cả mức là \(a^i f(n/b^i)\).

Bảng sau tóm tắt cấu trúc đó:

| Mức \(i\) | Số bài toán con | Kích thước mỗi bài toán | Công việc trực tiếp của mức |
|---:|---:|---:|---:|
| \(0\) | \(1\) | \(n\) | \(f(n)\) |
| \(1\) | \(a\) | \(n/b\) | \(a f(n/b)\) |
| \(2\) | \(a^2\) | \(n/b^2\) | \(a^2 f(n/b^2)\) |
| \(i\) | \(a^i\) | \(n/b^i\) | \(a^i f(n/b^i)\) |
| \(L\) | \(a^L\) | \(n/b^L\le n_0\) | Chi phí trường hợp cơ sở |

Do đó, tổng thời gian có dạng:

\[
T(n)=
\sum_{i=0}^{L-1}a^i f(n/b^i)
+
a^L T(n/b^L).
\]

Số hạng cuối gộp chi phí của tất cả lời gọi ở mức cơ sở. Nếu mỗi trường hợp cơ sở có chi phí \(\Theta(1)\), chi phí của mức lá là \(\Theta(a^L)\). Với \(n_0\) cố định và \(L=\lceil\log_b(n/n_0)\rceil\), ta có:

\[
a^L=\Theta\left(n^{\log_b a}\right).
\]

Đây là lý do số lượng lời gọi ở mức cuối có thể tăng đáng kể dù độ sâu đệ quy chỉ tăng theo logarit.

**Cần phân biệt ba đại lượng:**

- **Độ sâu đệ quy** đo số lần thu nhỏ trên đường đi dài nhất từ lời gọi gốc đến trường hợp cơ sở.
- **Số lời gọi ở một mức** đo số bài toán con tồn tại tại mức đó.
- **Tổng thời gian** cộng công việc trực tiếp của mọi lời gọi ở mọi mức, kể cả các trường hợp cơ sở.

Một cây đệ quy có thể chỉ sâu \(\Theta(\log n)\) nhưng chứa \(\Theta(n)\) lời gọi. Độ sâu nhỏ không tự động có nghĩa tổng thời gian nhỏ.

## 5. Ví dụ khai triển hoàn chỉnh

### Ví dụ 1: \(T(n)=2T(n/2)+n\)

Giả sử \(n=2^m\), \(T(1)=\Theta(1)\). Mỗi lời gọi tạo hai bài toán con, mỗi bài toán có kích thước bằng một nửa. Số mức khai triển là:

\[
L=\log_2 n.
\]

Khai triển liên tiếp:

\[
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&=2\left(2T(n/4)+n/2\right)+n\\
&=4T(n/4)+2n\\
&=8T(n/8)+3n\\
&=\cdots\\
&=2^kT(n/2^k)+kn.
\end{aligned}
\]

Đặt \(k=L=\log_2 n\). Khi đó \(n/2^L=1\) và \(2^L=n\):

\[
T(n)=nT(1)+n\log_2 n.
\]

Vì \(T(1)=\Theta(1)\):

\[
\boxed{T(n)=\Theta(n\log n)}
\]

Có thể kiểm tra kết quả bằng chi phí từng mức. Ở mức \(i\), có \(2^i\) lời gọi, mỗi lời gọi xử lý trực tiếp một lượng công việc tỷ lệ với \(n/2^i\). Tổng chi phí mức đó là:

\[
2^i\cdot\frac{n}{2^i}=n.
\]

Mỗi mức tốn \(\Theta(n)\), và có \(\Theta(\log n)\) mức có công việc trực tiếp. Vì vậy, tổng chi phí là \(\Theta(n\log n)\). Chi phí các lá là \(\Theta(n)\), không làm thay đổi kết quả.

### Ví dụ 2: \(T(n)=T(n/2)+1\)

Giả sử \(n=2^m\) và \(T(1)=\Theta(1)\). Mỗi lời gọi chỉ tạo một bài toán con, nên ở mỗi mức chỉ có một lời gọi. Sau \(L=\log_2 n\) lần thu nhỏ:

\[
\begin{aligned}
T(n)
&=T(n/2)+1\\
&=T(n/4)+2\\
&=T(n/8)+3\\
&=\cdots\\
&=T(n/2^k)+k.
\end{aligned}
\]

Cho \(k=\log_2 n\):

\[
T(n)=T(1)+\log_2 n.
\]

Suy ra:

\[
\boxed{T(n)=\Theta(\log n)}
\]

Ví dụ này có cùng độ sâu với ví dụ 1, nhưng tổng thời gian nhỏ hơn vì mỗi mức chỉ có một lời gọi và mỗi lời gọi thực hiện công việc hằng số.

### Ví dụ 3: \(T(n)=3T(n/2)+n\)

Giả sử \(n=2^m\) và chi phí trường hợp cơ sở là hằng số. Ở mức \(i\), có \(3^i\) bài toán con, mỗi bài toán có kích thước \(n/2^i\). Công việc trực tiếp của mức là:

\[
3^i\cdot\frac{n}{2^i}
=n\left(\frac{3}{2}\right)^i.
\]

Chi phí mỗi mức tăng theo cấp số nhân. Mức cuối có \(L=\log_2 n\) và số lời gọi:

\[
3^L=3^{\log_2 n}=n^{\log_2 3}.
\]

Tổng chi phí các mức là một cấp số nhân tăng, nên có cùng bậc với số hạng cuối:

\[
T(n)=\Theta\left(n\left(\frac{3}{2}\right)^L\right)
=\boxed{\Theta\left(n^{\log_2 3}\right)}.
\]

Ví dụ này cho thấy số mức vẫn là \(\Theta(\log n)\), nhưng công việc mỗi mức tăng dần vì số bài toán con tăng nhanh hơn mức giảm kích thước của từng bài toán.

### Ví dụ 4: \(T(n)=T(n-1)+n\)

Không phải mọi hệ thức truy hồi đều chia kích thước cho một hằng số. Ở đây, mỗi lần gọi đệ quy làm kích thước giảm một đơn vị. Với trường hợp cơ sở \(T(1)=\Theta(1)\):

\[
\begin{aligned}
T(n)
&=T(n-1)+n\\
&=T(n-2)+(n-1)+n\\
&=\cdots\\
&=T(1)+2+3+\cdots+n.
\end{aligned}
\]

Có \(n-1\) lần khai triển. Tổng các số nguyên từ \(2\) đến \(n\) là:

\[
\frac{n(n+1)}{2}-1.
\]

Do đó:

\[
\boxed{T(n)=\Theta(n^2)}
\]

Trong hệ thức này, độ sâu đệ quy là \(\Theta(n)\), khác với hệ thức chia đôi có độ sâu \(\Theta(\log n)\).

## 6. Các kiểu thu nhỏ khác và cách tìm số mức

Cách xác định số mức luôn bắt đầu bằng việc viết kích thước sau \(k\) lần gọi rồi giải bất đẳng thức dừng.

### Giảm theo một lượng cố định

Xét:

\[
T(n)=T(n-d)+g(n),
\]

trong đó \(d>0\) là hằng số. Sau \(k\) lần thu nhỏ, kích thước còn \(n-kd\). Điều kiện dừng là:

\[
n-kd\le n_0.
\]

Suy ra số lần khai triển nhỏ nhất là:

\[
L=\left\lceil\frac{n-n_0}{d}\right\rceil.
\]

Vì \(d\) và \(n_0\) là hằng số, \(L=\Theta(n)\). Khi tính thời gian, cần cộng \(g(n)\), \(g(n-d)\), \(g(n-2d)\) và các số hạng tiếp theo; không được chỉ lấy số mức làm kết quả cuối cùng.

### Giảm theo một tỉ lệ tổng quát

Nếu kích thước ở mỗi mức được nhân với một hệ số \(q\), với \(0<q<1\), thì:

\[
n_k=nq^k.
\]

Điều kiện dừng \(nq^k\le n_0\) dẫn đến:

\[
L=
\left\lceil
\frac{\ln(n/n_0)}{\ln(1/q)}
\right\rceil.
\]

Vì \(q\) cố định, số mức vẫn là \(\Theta(\log n)\). Trường hợp chia cho \(b\) chính là \(q=1/b\).

### Giảm theo căn bậc hai

Xét hệ thức có kích thước bài toán con là \(\sqrt n\), chẳng hạn:

\[
T(n)=T(\sqrt n)+1.
\]

Sau một lần gọi, kích thước là \(n^{1/2}\); sau hai lần là \(n^{1/4}\); sau \(k\) lần là:

\[
n_k=n^{1/2^k}.
\]

Giả sử dừng khi \(n_k\le 2\). Ta giải:

\[
n^{1/2^k}\le 2
\iff
\frac{\log_2 n}{2^k}\le 1
\iff
2^k\ge\log_2 n.
\]

Do đó:

\[
L=\left\lceil\log_2\log_2 n\right\rceil
\]

và số mức là \(\Theta(\log\log n)\). Trường hợp này cho thấy không phải mọi thuật toán đệ quy đều có độ sâu tuyến tính hoặc logarit.

### Nhiều nhánh có kích thước không bằng nhau

Một hệ thức như:

\[
T(n)=T(n/3)+T(2n/3)+f(n)
\]

tạo ra các bài toán con có kích thước khác nhau. Các nhánh không nhất thiết chạm trường hợp cơ sở ở cùng một mức. Khi đó, cần xem đường đi sâu nhất để xác định độ sâu đệ quy tối đa. Nếu kích thước lớn nhất sau mỗi bước không vượt quá \(2n/3\), độ sâu tối đa có bậc \(O(\log n)\).

Để tính tổng thời gian, không thể mặc định mọi nút ở cùng một mức có cùng kích thước. Cần cộng chi phí của các nút thực sự xuất hiện, hoặc dùng một cận phù hợp cho tổng chi phí của mức. Công thức \(a^i f(n/b^i)\) ở phần trước áp dụng trực tiếp cho cây có cùng số nhánh và cùng hệ số thu nhỏ ở mỗi mức.

## 7. Quy trình giải một hệ thức bằng khai triển liên tiếp

Khi gặp một hệ thức truy hồi, có thể thực hiện theo trình tự sau:

1. **Xác định trường hợp cơ sở.** Ghi rõ thuật toán dừng khi kích thước nhỏ hơn hoặc bằng ngưỡng nào, và chi phí ở đó là bao nhiêu.
2. **Viết vài lần khai triển đầu tiên.** Thay lời gọi đệ quy bằng hệ thức của nó. Giữ lại các hệ số để nhận ra quy luật.
3. **Tổng quát hóa sau \(k\) lần.** Viết kích thước bài toán con, số lời gọi và tổng chi phí trực tiếp đã phát sinh.
4. **Giải điều kiện dừng.** Tìm giá trị nguyên nhỏ nhất của \(k\) để mọi nhánh cần xét đạt trường hợp cơ sở.
5. **Thay số mức vào biểu thức.** Tính chi phí ở các mức và chi phí trường hợp cơ sở.
6. **Rút gọn tổng.** Dùng tổng cấp số cộng, cấp số nhân hoặc một cận tiệm cận phù hợp.
7. **Kiểm tra ý nghĩa.** Đối chiếu độ sâu, số lời gọi và tổng công việc với cấu trúc thuật toán.

Một phép khai triển đúng phải thỏa cả hai điều kiện: khi thay \(k=1\), công thức tổng quát phải trở lại hệ thức ban đầu; khi chọn \(k=L\), kích thước bài toán con phải thỏa điều kiện cơ sở.

## 8. Những lỗi thường gặp

- **Nhầm số lần khai triển với số mức.** Nếu gốc được đánh số \(0\) và lá được đánh số \(L\), có \(L\) lần chuyển mức nhưng có \(L+1\) mức khi tính cả gốc và lá.
- **Chỉ đếm một nhánh.** Với \(a\) nhánh ở mỗi lời gọi, mức \(i\) có \(a^i\) bài toán con trong mô hình cây cân bằng.
- **Cộng chi phí của một lời gọi thay vì cả mức.** Phải nhân chi phí trực tiếp của một nút với số nút ở mức đó.
- **Bỏ qua trường hợp cơ sở.** Sau khi khai triển, số hạng còn lại chứa tất cả lời gọi ở mức lá. Cần tính chi phí của chúng.
- **Dừng khi kích thước “gần nhỏ”.** Điều kiện dừng phải xuất phát từ ngưỡng trường hợp cơ sở thực tế của hệ thức.
- **Áp dụng công thức logarit cho mọi kiểu thu nhỏ.** Giảm một lượng cố định thường tạo độ sâu tuyến tính; giảm theo căn bậc hai có thể tạo độ sâu \(\Theta(\log\log n)\).
- **Coi số mức là thời gian chạy.** Số mức chỉ cho biết độ sâu. Muốn có thời gian chạy, phải cộng công việc của tất cả lời gọi.
- **Bỏ qua quy tắc làm tròn.** Với kích thước nguyên, phép chia lấy phần nguyên và phép làm tròn lên có thể làm thay đổi số mức chính xác. Cần nêu rõ mô hình đang dùng.

## 9. Độ sâu đệ quy và bộ nhớ ngăn xếp

Trong một thuật toán đệ quy chạy tuần tự, mỗi lời gọi thường cần một khung ngăn xếp chứa tham số, biến cục bộ và thông tin để tiếp tục sau khi lời gọi con kết thúc. Nếu mỗi khung dùng \(\Theta(1)\) bộ nhớ và các lời gọi được xử lý theo cách đệ quy thông thường, bộ nhớ ngăn xếp thường tỷ lệ với độ sâu lớn nhất.

Ví dụ, với \(T(n)=2T(n/2)+n\), cây đệ quy có \(\Theta(\log n)\) mức. Tổng số nút có thể là \(\Theta(n)\), nhưng một đường đi từ gốc đến lá chỉ có \(\Theta(\log n)\) nút. Vì vậy, ngăn xếp của một quá trình thực thi tuần tự thường cần \(\Theta(\log n)\) khung, nếu mỗi khung có kích thước hằng số. Tổng bộ nhớ của toàn bộ thuật toán còn có thể bao gồm mảng phụ, vùng dữ liệu và bộ nhớ cấp phát bởi các lời gọi.

Với thuật toán có nhiều nhánh, không nên lấy tổng số lời gọi làm độ sâu ngăn xếp. Các nhánh có thể được xử lý lần lượt; khi đó, độ sâu phụ thuộc đường đi đang hoạt động. Nếu các nhánh chạy song song, nhu cầu bộ nhớ và cách lập lịch có thể khác, nên phải phân tích theo mô hình thực thi cụ thể.

## 10. Bài tập tự kiểm tra

### Bài 1

Cho:

\[
T(n)=T(n/3)+2,\qquad T(1)=\Theta(1),
\]

với \(n=3^m\). Hãy xác định số lần khai triển và bậc tăng trưởng của \(T(n)\).

**Lời giải.** Sau \(k\) lần, kích thước còn \(n/3^k\). Dừng khi \(n/3^k=1\), nên \(k=\log_3 n\). Mỗi mức có một lời gọi và chi phí trực tiếp bằng hằng số:

\[
T(n)=T(1)+2\log_3 n=\Theta(\log n).
\]

### Bài 2

Cho:

\[
T(n)=4T(n/2)+n^2,\qquad T(1)=\Theta(1),
\]

với \(n=2^m\). Chi phí trực tiếp ở mỗi mức là bao nhiêu?

**Lời giải.** Mức \(i\) có \(4^i\) bài toán, mỗi bài toán kích thước \(n/2^i\). Vì chi phí trực tiếp của một bài toán là bình phương kích thước, tổng chi phí mức \(i\) là:

\[
4^i\left(\frac{n}{2^i}\right)^2=n^2.
\]

Có \(\log_2 n\) mức khai triển trước khi đến lá. Chi phí các mức là \(\Theta(n^2\log n)\); chi phí lá là \(\Theta(4^{\log_2 n})=\Theta(n^2)\). Vì vậy:

\[
T(n)=\Theta(n^2\log n).
\]

### Bài 3

Cho:

\[
T(n)=T(n-3)+n,\qquad T(n)=\Theta(1)\text{ khi }n\le 1.
\]

Độ sâu đệ quy có bậc nào?

**Lời giải.** Mỗi lần gọi giảm kích thước ba đơn vị. Số lần cần thiết xấp xỉ \(n/3\), nên độ sâu là \(\Theta(n)\). Tổng thời gian là tổng các số hạng cách nhau ba đơn vị, từ cỡ \(n\) xuống cỡ hằng số; đây là tổng cấp số cộng có \(\Theta(n)\) số hạng và mỗi số hạng có giá trị tối đa \(O(n)\). Do đó, \(T(n)=\Theta(n^2)\).

### Bài 4

Một hệ thức có \(a\) bài toán con ở mỗi lời gọi, mỗi bài toán có kích thước \(n/b\). Nếu độ sâu là \(\Theta(\log n)\), có thể kết luận tổng thời gian là \(\Theta(\log n)\) không?

**Lời giải.** Không. Độ sâu chỉ cho biết số mức. Tổng thời gian còn phụ thuộc số bài toán ở từng mức và chi phí trực tiếp của mỗi bài toán. Chẳng hạn \(T(n)=2T(n/2)+n\) có độ sâu \(\Theta(\log n)\), nhưng mỗi mức tốn \(\Theta(n)\), nên tổng thời gian là \(\Theta(n\log n)\).

## 11. Kết luận về phương pháp

Khai triển liên tiếp biến một hệ thức truy hồi thành biểu thức thể hiện rõ các bài toán con còn lại và công việc đã phát sinh. Điểm quyết định là xác định đúng kích thước sau \(k\) lần thu nhỏ, giải điều kiện dừng để tìm số mức, rồi cộng chi phí của toàn bộ lời gọi ở mỗi mức và trường hợp cơ sở.

Khi phân tích một thuật toán, hãy luôn ghi riêng độ sâu đệ quy, số lời gọi ở mỗi mức và chi phí của mức. Cách ghi này giúp tránh nhầm lẫn giữa chiều cao của cây đệ quy và tổng lượng công việc mà thuật toán thực hiện.

