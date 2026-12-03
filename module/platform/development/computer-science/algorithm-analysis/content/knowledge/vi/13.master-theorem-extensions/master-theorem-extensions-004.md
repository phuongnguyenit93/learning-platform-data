# Trường hợp cân bằng giữa các mức của cây đệ quy

Khi dùng cây đệ quy để giải một hệ thức truy hồi, ta không chỉ đếm số nhánh mà còn phải cộng lượng công việc ở từng mức. Có những thuật toán mà mỗi mức của cây thực hiện tổng lượng công việc gần như nhau. Khi đó, không có một mức riêng lẻ nào chi phối toàn bộ thời gian; tổng chi phí hình thành bằng cách cộng đóng góp của nhiều mức.

Đây là trường hợp cân bằng quan trọng trong định lý Master. Với truy hồi chuẩn \(T(n)=aT(n/b)+f(n)\), khi chi phí ngoài đệ quy \(f(n)\) có cùng bậc với \(n^{\log_b a}\), tổng công việc ở mỗi mức là \(\Theta(n^{\log_b a})\). Cây có \(\Theta(\log n)\) mức, vì vậy tổng thời gian có thêm một thừa số \(\log n\).

## 1. Cây đệ quy và tổng công việc ở một mức

Xét truy hồi:

\[
T(n)=aT(n/b)+f(n)
\]

với các giả định cơ bản:

- \(a\geq1\) là số bài toán con ở mỗi lời gọi.
- \(b>1\) là hệ số giảm kích thước.
- Mỗi bài toán con có kích thước \(n/b\).
- \(f(n)\) là chi phí trực tiếp tại một lời gọi, không tính các lời gọi con.
- Các bài toán có kích thước hằng số là trường hợp cơ sở và tốn \(\Theta(1)\).

Để dễ tính, trước hết giả sử \(n=b^L\), trong đó \(L=\log_b n\) là số nguyên. Ở mức \(i\):

- Có \(a^i\) nút.
- Mỗi nút xử lý bài toán kích thước \(n/b^i\).
- Mỗi nút tốn \(f(n/b^i)\) cho phần việc trực tiếp.

Vì vậy, tổng chi phí trực tiếp ở mức \(i\) là:

\[
W_i=a^i f\left(\frac{n}{b^i}\right)
\]

Tổng thời gian bằng tổng chi phí các mức cộng chi phí ở lá:

\[
T(n)=\sum_{i=0}^{L-1}W_i+\Theta(a^L)
\]

Số hạng \(\Theta(a^L)\) là chi phí của các lời gọi cơ sở ở mức lá. Biểu thức \(W_i\) là công cụ chính để xác định mức nào chi phối tổng thời gian.

## 2. Ngưỡng cân bằng \(n^{\log_b a}\)

Đặt:

\[
p=\log_b a
\]

Theo định nghĩa logarit:

\[
b^p=a
\]

Ta có:

\[
a^i=\left(b^p\right)^i=b^{pi}
\]

Do đó, nếu chi phí tại một nút có dạng \(f(m)=\Theta(m^p)\), tổng chi phí ở mức \(i\) là:

\[
\begin{aligned}
W_i
&=a^i\Theta\left(\left(\frac{n}{b^i}\right)^p\right)\\
&=\Theta\left(a^i\frac{n^p}{b^{pi}}\right)\\
&=\Theta\left(n^p\frac{a^i}{(b^p)^i}\right)\\
&=\Theta(n^p)
\end{aligned}
\]

Vì \(a=b^p\), hai thừa số phụ thuộc \(i\) triệt tiêu nhau. Tổng công việc ở mỗi mức có cùng bậc \(\Theta(n^p)\), bất kể mức đó gần gốc hay gần lá.

Đại lượng:

\[
n^p=n^{\log_b a}
\]

được gọi là ngưỡng cân bằng của truy hồi. Nó phản ánh sự cân bằng giữa số lượng nút tăng theo \(a^i\) và kích thước mỗi bài toán giảm theo \(b^i\).

## 3. Vì sao tổng thời gian có thêm logarit?

Cây có \(L=\log_b n\) mức phân rã trước khi đạt bài toán cơ sở. Nếu mỗi mức đóng góp \(\Theta(n^p)\), tổng chi phí ở các mức trong là:

\[
\sum_{i=0}^{L-1}\Theta(n^p)
=\Theta(n^p L)
\]

Thay \(L=\log_b n\):

\[
T_{\mathrm{internal}}(n)
=\Theta(n^p\log n)
\]

Số lá là:

\[
a^L=a^{\log_b n}=n^{\log_b a}=n^p
\]

Mỗi lá có chi phí hằng số, nên tổng chi phí lá là \(\Theta(n^p)\). Chi phí này nhỏ hơn bậc \(\Theta(n^p\log n)\) của các mức trong khi \(n\) tăng lớn.

Vì vậy:

\[
\boxed{T(n)=\Theta(n^{\log_b a}\log n)}
\]

Kết luận xuất phát từ việc cộng các mức có chi phí cân bằng, không phải từ việc chỉ nhìn số lá hoặc độ sâu cây.

## 4. Ví dụ: mergesort

Mergesort chia mảng thành hai nửa, sắp xếp đệ quy từng nửa rồi trộn hai kết quả trong thời gian tuyến tính. Hệ thức truy hồi là:

\[
T(n)=2T(n/2)+\Theta(n)
\]

Ở đây \(a=2\), \(b=2\), và:

\[
p=\log_2 2=1
\]

Chi phí tại mỗi nút có kích thước \(m\) là \(\Theta(m)\). Ở mức \(i\):

- Có \(2^i\) đoạn.
- Mỗi đoạn có kích thước \(n/2^i\).
- Chi phí trộn mỗi đoạn là \(\Theta(n/2^i)\).

Tổng chi phí ở mức đó:

\[
W_i=2^i\cdot\Theta(n/2^i)=\Theta(n)
\]

Mỗi mức tốn tuyến tính. Cây có \(\log_2 n\) mức phân rã, nên:

\[
T(n)=\Theta(n\log n)
\]

| Mức \(i\) | Số đoạn | Kích thước mỗi đoạn | Tổng chi phí mức |
|---:|---:|---:|---:|
| 0 | 1 | \(n\) | \(\Theta(n)\) |
| 1 | 2 | \(n/2\) | \(\Theta(n)\) |
| 2 | 4 | \(n/4\) | \(\Theta(n)\) |
| \(i\) | \(2^i\) | \(n/2^i\) | \(\Theta(n)\) |
| \(\log_2 n\) | \(n\) lá | 1 | \(\Theta(n)\) tổng chi phí cơ sở |

Bảng cho thấy tổng kích thước ở mỗi mức vẫn là \(n\). Việc có nhiều đoạn nhỏ hơn không làm tổng công việc của mức giảm, vì số đoạn tăng đúng theo tỷ lệ kích thước mỗi đoạn giảm.

## 5. Ví dụ: truy hồi có bốn nhánh và chi phí bậc hai

Xét:

\[
T(n)=4T(n/2)+\Theta(n^2)
\]

Ta có \(a=4\), \(b=2\), do đó:

\[
p=\log_2 4=2
\]

Chi phí trực tiếp tại mỗi nút là \(\Theta(m^2)\). Ở mức \(i\), có \(4^i\) nút, mỗi nút có kích thước \(n/2^i\):

\[
\begin{aligned}
W_i
&=4^i\Theta\left((n/2^i)^2\right)\\
&=4^i\Theta(n^2/4^i)\\
&=\Theta(n^2)
\end{aligned}
\]

Tổng chi phí mỗi mức đều là \(\Theta(n^2)\). Số mức là \(\Theta(\log n)\), nên:

\[
T(n)=\Theta(n^2\log n)
\]

Số lá là \(4^{\log_2 n}=n^2\), có tổng chi phí \(\Theta(n^2)\), vẫn nhỏ hơn chi phí tích lũy ở các mức trong.

## 6. Mở rộng khi mỗi mức có thêm thừa số logarit

Trường hợp cân bằng còn có dạng mở rộng. Giả sử:

\[
f(n)=\Theta(n^p\log^k n)
\]

với \(p=\log_b a\) và \(k\geq0\) là hằng số. Chi phí ở mức \(i\):

\[
\begin{aligned}
W_i
&=a^i\Theta\left(
\left(\frac{n}{b^i}\right)^p
\log^k\left(\frac{n}{b^i}\right)
\right)\\
&=\Theta\left(
n^p\log^k\left(\frac{n}{b^i}\right)
\right)
\end{aligned}
\]

Do \(n=b^L\), ta có:

\[
\log_b\left(\frac{n}{b^i}\right)=L-i
\]

Cơ số logarit chỉ làm thay đổi hằng số, vì vậy:

\[
W_i=\Theta(n^p(L-i)^k)
\]

Cộng các mức:

\[
T(n)=\Theta\left(n^p\sum_{j=1}^{L}j^k\right)
\]

Với \(k\geq0\):

\[
\sum_{j=1}^{L}j^k=\Theta(L^{k+1})
\]

Suy ra:

\[
\boxed{T(n)=\Theta(n^p\log^{k+1}n)}
\]

### 6.1. Ví dụ: \(T(n)=2T(n/2)+\Theta(n\log n)\)

Ở đây \(p=1\), \(f(n)=\Theta(n\log n)\), tức \(k=1\). Chi phí ở mức \(i\):

\[
W_i=2^i\Theta\left(
\frac{n}{2^i}\log\frac{n}{2^i}
\right)
=\Theta(n(\log n-i))
\]

Các mức gần gốc có chi phí lớn hơn; các mức gần lá có chi phí nhỏ hơn. Tổng là:

\[
\begin{aligned}
T(n)
&=\Theta\left(n\sum_{j=1}^{\log_2 n}j\right)\\
&=\Theta(n\log^2 n)
\end{aligned}
\]

Đây không còn là trường hợp mỗi mức có chi phí bằng nhau tuyệt đối. Tuy nhiên, đóng góp của các mức biến thiên theo một dãy có tổng cùng bậc với số mức mũ \(k\), tạo ra thêm một thừa số logarit.

## 7. Nhận biết ba trường hợp trong định lý Master

Đặt \(p=\log_b a\). Định lý Master so sánh \(f(n)\) với ngưỡng \(n^p\).

| Trường hợp | So sánh \(f(n)\) với \(n^p\) | Kết quả |
|---|---|---|
| 1: lá chi phối | \(f(n)=O(n^{p-\varepsilon})\), với \(\varepsilon>0\) | \(T(n)=\Theta(n^p)\) |
| 2: các mức cân bằng | \(f(n)=\Theta(n^p\log^k n)\), với \(k\geq0\) | \(T(n)=\Theta(n^p\log^{k+1}n)\) |
| 3: gốc chi phối | \(f(n)=\Omega(n^{p+\varepsilon})\), kèm điều kiện đều đặn | \(T(n)=\Theta(f(n))\) |

Trong trường hợp 1, công việc ở các mức trong giảm theo cấp số nhân khi đi từ gốc xuống lá. Tổng bị chi phối bởi các lá.

Trong trường hợp 2, tổng công việc mỗi mức có cùng bậc hoặc biến thiên theo một lũy thừa logarit có thể cộng được. Không có một mức riêng lẻ nào làm tổng chi phí áp đảo; nhiều mức cùng đóng góp.

Trong trường hợp 3, công việc ở gần gốc lớn hơn đáng kể. Với điều kiện đều đặn thường dùng:

\[
a f(n/b)\leq c f(n)
\]

cho một hằng số \(c<1\) và mọi \(n\) đủ lớn, tổng công việc các mức bị chi phối bởi chi phí ở gốc.

Không thể chỉ thấy \(f(n)\) lớn hơn \(n^p\) rồi kết luận trường hợp 3 nếu chưa kiểm tra điều kiện đều đặn. Điều kiện này ngăn \(f(n)\) dao động quá mạnh giữa các kích thước.

## 8. Điều kiện và giới hạn khi áp dụng trường hợp cân bằng

Trước khi dùng kết quả \(\Theta(n^p\log n)\), cần kiểm tra các giả định:

- Số nhánh \(a\) và hệ số chia \(b\) là hằng số, với \(a\geq1,b>1\).
- Các bài toán con có kích thước bằng \(n/b\), hoặc sai khác do làm tròn không làm thay đổi bậc phân tích.
- Chi phí trực tiếp \(f(n)\) có dạng \(\Theta(n^p)\), hoặc dạng mở rộng \(\Theta(n^p\log^k n)\) với \(k\geq0\).
- Trường hợp cơ sở có chi phí được chặn và kích thước bài toán giảm về trường hợp cơ sở.
- Đang phân tích tổng thời gian tuần tự; thời gian song song cần mô hình khác, chẳng hạn work và span.

Nếu kích thước đầu vào không phải lũy thừa của \(b\), cây có thể có các bài toán con dùng \(\lfloor n/b\rfloor\) và \(\lceil n/b\rceil\). Trong các truy hồi chia đều thông thường, sai khác làm tròn hằng số không đổi bậc tiệm cận, nhưng cần bảo đảm mọi nhánh giảm kích thước và tổng các phần vẫn bao phủ đúng đầu vào.

Định lý Master chuẩn không áp dụng trực tiếp nếu số nhánh thay đổi theo kích thước, các tỷ lệ chia rất khác nhau hoặc truy hồi có dạng tổng quát hơn. Khi đó, có thể cần cây đệ quy với cận riêng, phép thế, hoặc định lý khác như Akra–Bazzi.

## 9. Những lỗi thường gặp khi phân tích các mức cân bằng

**Chỉ đếm số lá.** Số lá cho biết chi phí trường hợp cơ sở, nhưng bỏ qua công việc ở các nút trong có thể làm thiếu thừa số \(\log n\).

**Chỉ nhìn chi phí tại gốc.** Với trường hợp cân bằng, chi phí tại gốc chỉ là một trong \(\Theta(\log n)\) mức có đóng góp cùng bậc.

**Nhầm số nút với tổng chi phí một mức.** Một mức có nhiều nút không nhất thiết tốn nhiều hơn nếu mỗi nút xử lý bài toán nhỏ hơn. Cần nhân số nút với chi phí tại mỗi nút.

**Bỏ qua cơ số logarit trong số mức.** \(\log_b n=\Theta(\log n)\) khi \(b>1\) là hằng số; cơ số chỉ ảnh hưởng hằng số nhân, không làm thay đổi bậc tiệm cận.

**Kết luận \(\Theta\) chỉ từ một cận trên.** Để có \(\Theta(n^p\log n)\), phải chứng minh cả cận trên lẫn cận dưới cho tổng đóng góp các mức.

**Dùng Master khi truy hồi không đúng dạng.** Với bài toán con có kích thước khác nhau đáng kể, cần kiểm tra điều kiện hoặc chọn công cụ tổng quát hơn.

## 10. Quy trình giải một truy hồi có các mức cân bằng

1. **Đưa truy hồi về dạng chuẩn.** Xác định \(a\), \(b\), \(f(n)\) và trường hợp cơ sở.
2. **Tính số mũ tới hạn.** Đặt \(p=\log_b a\), từ đó có ngưỡng \(n^p\).
3. **Tính chi phí một mức.** Dùng \(W_i=a^i f(n/b^i)\).
4. **So sánh với ngưỡng.** Kiểm tra \(f(n)\) nhỏ hơn, cùng bậc hay lớn hơn \(n^p\).
5. **Kiểm tra điều kiện của trường hợp.** Đặc biệt, trường hợp gốc chi phối cần điều kiện đều đặn.
6. **Cộng các mức.** Nếu mỗi mức cùng bậc, nhân chi phí một mức với \(\Theta(\log n)\); nếu có logarit, tính tổng lũy thừa tương ứng.
7. **Tính chi phí lá.** So sánh số lá với tổng chi phí các mức trong.
8. **Kết luận cả hai cận.** Nêu rõ lý do có cận trên và cận dưới.
9. **Kiểm tra giả định chia hết.** Nếu \(n\) không phải lũy thừa của \(b\), xác nhận làm tròn không làm đổi bậc.
10. **Nêu phạm vi.** Phân biệt thời gian tuần tự với work/span nếu thuật toán chạy song song.

## 11. Bài tập tự luyện

1. Giải truy hồi \(T(n)=2T(n/2)+\Theta(n)\) bằng cách tính tổng chi phí ở một mức.
2. Với \(T(n)=4T(n/2)+\Theta(n^2)\), hãy tính \(p\), số nút ở mức \(i\), chi phí mỗi nút và tổng chi phí mức.
3. Với \(T(n)=2T(n/2)+\Theta(n\log n)\), hãy viết \(W_i\) và giải thích vì sao tổng thời gian là \(\Theta(n\log^2 n)\).
4. Một truy hồi có \(a=8,b=2\) và \(f(n)=\Theta(n^3)\). Hãy xác định nó thuộc trường hợp nào và giải thích.
5. Vì sao số lá của mergesort không đủ để suy ra toàn bộ thời gian chạy?
6. Một truy hồi có \(f(n)=\Omega(n^{p+1})\). Những điều kiện nào cần kiểm tra trước khi kết luận \(T(n)=\Theta(f(n))\)?
7. Hãy chọn một truy hồi có kích thước bài toán con bị làm tròn bằng hàm sàn và hàm trần. Viết vài mức đầu của cây và giải thích vì sao kết quả tiệm cận không đổi.

Trường hợp cân bằng giữa các mức xuất hiện khi số lượng bài toán con tăng vừa đủ bù cho kích thước mỗi bài toán giảm. Tổng công việc tại mỗi mức vì thế có cùng bậc, và việc cộng qua \(\Theta(\log n)\) mức tạo ra thừa số logarit. Khi tính đúng chi phí mỗi nút, số nút và số mức, ta có thể nhận ra trường hợp Master tương ứng và tránh bỏ sót phần công việc tích lũy trong cây đệ quy.
