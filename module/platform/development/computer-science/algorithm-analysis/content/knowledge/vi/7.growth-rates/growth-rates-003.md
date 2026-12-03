# So sánh lũy thừa logarit với lũy thừa của n

Khi phân tích thuật toán, ta thường gặp các hàm như \((\log n)^3\), \(n^{0.1}\), \(n\log n\) hoặc \(n^{1.5}\). Những biểu thức này có thể trông gần nhau ở kích thước đầu vào nhỏ, nhưng tốc độ tăng trưởng của chúng khác nhau khi \(n\) tiến đến vô hạn.

Một kết quả quan trọng là: **với mọi hằng số cố định \(a>0\) và \(b>0\), lũy thừa của logarit \((\log n)^a\) tăng chậm hơn lũy thừa dương của \(n\), tức là \(n^b\)**. Kết quả này giúp so sánh nhiều độ phức tạp thuật toán và giải thích vì sao một số số hạng logarit có thể được xem là nhỏ hơn mọi lũy thừa dương cố định của kích thước đầu vào.

Trong toàn bài, \(\log n\) dùng một cơ số cố định lớn hơn 1. Đổi giữa các cơ số cố định chỉ tạo ra một hệ số hằng số dương.

Điều kiện “hằng số cố định” rất quan trọng. Nếu số mũ cũng thay đổi theo \(n\), kết luận có thể khác hoàn toàn.

## 1. Phân biệt các cách viết dễ nhầm

Trước khi so sánh tốc độ tăng trưởng, cần phân biệt ba biểu thức:

\[
(\log n)^a,\qquad \log(n^a),\qquad n^a
\]

Chúng không có cùng ý nghĩa.

- \((\log n)^a\) là **lũy thừa của logarit**: tính logarit của \(n\), sau đó nâng kết quả lên lũy thừa \(a\).
- \(\log(n^a)\) là **logarit của lũy thừa**: nâng \(n\) lên \(a\), sau đó lấy logarit.
- \(n^a\) là **lũy thừa của kích thước đầu vào**.

Với \(a\) là hằng số và \(n>0\):

\[
\log(n^a)=a\log n
\]

Vì vậy, \(\log(n^a)\) chỉ khác \(\log n\) một hệ số hằng số và có cùng bậc \(\Theta(\log n)\).

Trong khi đó, \((\log n)^a\) có thể lớn hơn hoặc nhỏ hơn \(\log n\), tùy \(a\). Nếu \(a>1\), nó lớn hơn \(\log n\) khi \(n\) đủ lớn; nếu \(0<a<1\), nó nhỏ hơn \(\log n\). Dù vậy, với mọi \(a>0\) cố định, nó vẫn nhỏ hơn \(n^b\) với mọi \(b>0\) cố định khi \(n\) đủ lớn.

Một quy ước ký hiệu thường gặp là:

\[
\log^a n \equiv (\log n)^a
\]

Còn \(\log_a n\) thường dùng chỉ logarit cơ số \(a\). Số mũ viết phía trên và cơ số viết phía dưới có ý nghĩa khác nhau.

## 2. Kết quả chính: mọi lũy thừa logarit đều nhỏ hơn mọi lũy thừa dương của n

Cho \(a>0\), \(b>0\) là các hằng số không phụ thuộc vào \(n\). Khi \(n\to\infty\):

\[
\boxed{(\log n)^a=o(n^b)}
\]

Tương đương:

\[
\boxed{\lim_{n\to\infty}\frac{(\log n)^a}{n^b}=0}
\]

Nghĩa là với mọi hệ số dương \(c\), khi \(n\) đủ lớn thì:

\[
(\log n)^a<c\,n^b
\]

Đây là một kết quả mạnh: dù số mũ của logarit lớn đến đâu, nếu nó là hằng số cố định, vẫn có thể tìm được một lũy thừa \(n^b\) với \(b>0\) cố định tăng nhanh hơn.

Ví dụ:

\[
(\log n)^{100}=o(n^{0.01})
\]

và:

\[
(\log n)^{3}=o(\sqrt n)
\]

Các kết quả này đúng về mặt tiệm cận dù điểm mà bất đẳng thức trở nên rõ ràng có thể rất lớn.

## 3. Chứng minh bằng phép đổi biến

Ta có thể chứng minh kết quả bằng cách đổi biến từ \(n\) sang logarit của \(n\).

Chọn logarit tự nhiên để thuận tiện. Đặt:

\[
t=\ln n
\]

Khi \(n\to\infty\), ta có \(t\to\infty\), đồng thời \(n=e^t\). Khi đó:

\[
\frac{(\ln n)^a}{n^b}
=
\frac{t^a}{e^{bt}}
\]

Ta cần chứng minh:

\[
\lim_{t\to\infty}\frac{t^a}{e^{bt}}=0
\]

Chọn một số nguyên \(m>a\). Từ khai triển chuỗi của hàm mũ, với \(t>0\):

\[
e^{bt}
=1+bt+\frac{(bt)^2}{2!}+\cdots
\geq\frac{(bt)^m}{m!}
\]

Do đó:

\[
0\leq\frac{t^a}{e^{bt}}
\leq
\frac{t^a m!}{b^m t^m}
=
\frac{m!}{b^m t^{m-a}}
\]

Vì \(m-a>0\), vế phải tiến về 0 khi \(t\to\infty\). Theo định lý kẹp:

\[
\lim_{t\to\infty}\frac{t^a}{e^{bt}}=0
\]

Suy ra:

\[
\boxed{(\ln n)^a=o(n^b)}
\]

Nếu dùng logarit cơ số \(c>1\), ta có:

\[
\log_c n=\frac{\ln n}{\ln c}
\]

Do \(\ln c\) là hằng số dương, thay đổi cơ số chỉ nhân lũy thừa logarit với một hệ số hằng số. Kết quả vẫn đúng:

\[
(\log_c n)^a=o(n^b)
\]

## 4. So sánh hai lũy thừa của n

Với \(a,b>0\) cố định, ta có thể so sánh trực tiếp:

\[
\frac{n^a}{n^b}=n^{a-b}
\]

Có ba trường hợp:

| Quan hệ giữa số mũ | Kết luận |
|---|---|
| \(a<b\) | \(n^a=o(n^b)\) |
| \(a=b\) | \(n^a=\Theta(n^b)\), thực tế hai hàm bằng nhau |
| \(a>b\) | \(n^a=\omega(n^b)\) |

Ví dụ:

\[
n^{0.5}=o(n^{0.8})
\]

\[
n^{1.2}=\omega(n)
\]

Đây là quy tắc so sánh các hàm đa thức với số mũ thực dương cố định. Một số mũ nhỏ như \(0.01\) vẫn tạo ra tăng trưởng nhanh hơn mọi lũy thừa logarit cố định khi \(n\) đủ lớn.

## 5. So sánh hai lũy thừa logarit

Ta cũng có thể so sánh \((\log n)^a\) và \((\log n)^b\) bằng cách lấy tỷ số:

\[
\frac{(\log n)^a}{(\log n)^b}
=(\log n)^{a-b}
\]

Với \(a,b\) cố định và \(n\) đủ lớn để \(\log n>1\):

- Nếu \(a<b\), tỷ số tiến về 0, nên \((\log n)^a=o((\log n)^b)\).
- Nếu \(a=b\), hai hàm bằng nhau.
- Nếu \(a>b\), tỷ số tiến về vô hạn, nên \((\log n)^a=\omega((\log n)^b)\).

Ví dụ:

\[
\log n=o((\log n)^2)
\]

nhưng:

\[
(\log n)^2=o(n^{0.01})
\]

Kết hợp hai quan hệ bằng tính bắc cầu:

\[
\log n=o((\log n)^2)
\quad\text{và}\quad
(\log n)^2=o(n^{0.01})
\]

nên \(\log n=o(n^{0.01})\).

## 6. Thứ tự tăng trưởng tổng quát

Với các hằng số \(a,b,c>0\) và \(c>1\), ta có thứ tự điển hình:

\[
1
\prec
(\log n)^a
\prec
n^b
\prec
c^n
\]

Trong đó \(\prec\) biểu thị hàm bên trái là little-o của hàm bên phải.

Có thể mở rộng thành một số lớp thường gặp:

\[
\log n
\prec
(\log n)^2
\prec
(\log n)^k
\prec
n^\varepsilon
\prec
n
\prec
n\log n
\prec
n^2
\]

với \(k>2\) và \(\varepsilon>0\) cố định. Thứ tự giữa \((\log n)^k\) và \(n^\varepsilon\) vẫn đúng dù \(k\) rất lớn hoặc \(\varepsilon\) rất nhỏ, miễn là cả hai là hằng số không đổi theo \(n\).

Không nên diễn giải thứ tự này như một bảng thời gian thực tế cho mọi \(n\). Ký pháp tiệm cận mô tả hành vi khi đầu vào đủ lớn; hằng số và ngưỡng bắt đầu áp dụng có thể khiến thứ tự thời gian thực tế khác ở kích thước nhỏ.

## 7. Kết hợp với các số hạng khác trong hàm chi phí

Kết quả về lũy thừa logarit rất hữu ích khi hàm chi phí có nhiều thừa số.

Với \(a,b>0\) cố định:

\[
n^r(\log n)^a=o(n^{r+b})
\]

vì chia hai vế cho \(n^{r+b}\) cho ta:

\[
\frac{n^r(\log n)^a}{n^{r+b}}
=
\frac{(\log n)^a}{n^b}
\to0
\]

Ví dụ:

\[
n(\log n)^3=o(n^{1.1})
\]

vì \((\log n)^3=o(n^{0.1})\).

Tương tự:

\[
n^2(\log n)^5=o(n^{2.01})
\]

và:

\[
n^{0.5}(\log n)^{20}=o(n^{0.6})
\]

Quy tắc này cho phép so sánh các thuật toán có độ phức tạp gần nhau về số mũ đa thức. Một chênh lệch dương cố định ở số mũ của \(n\) cuối cùng sẽ lấn át mọi lũy thừa logarit cố định.

Nếu hàm chi phí có nhiều số hạng, ta vẫn phải xét số hạng chi phối. Ví dụ:

\[
T(n)=n(\log n)^2+n^{1.2}+100n
\]

Do \(n(\log n)^2=o(n^{1.2})\) và \(n=o(n^{1.2})\), ta có:

\[
T(n)=\Theta(n^{1.2})
\]

## 8. Ví dụ trong phân tích thuật toán

### So sánh hai thuật toán sắp xếp

Giả sử hai thuật toán có thời gian:

\[
T_A(n)=5n(\log n)^2+20n
\]

\[
T_B(n)=3n^{1.1}
\]

Ta có:

\[
T_A(n)=\Theta(n(\log n)^2)
\]

và:

\[
T_B(n)=\Theta(n^{1.1})
\]

Vì:

\[
(\log n)^2=o(n^{0.1})
\]

nên:

\[
n(\log n)^2=o(n^{1.1})
\]

Suy ra \(T_A(n)=o(T_B(n))\). Theo mô hình này, thuật toán A có tốc độ tăng trưởng tốt hơn khi \(n\) đủ lớn.

### Chi phí tiền xử lý và truy vấn

Giả sử một cấu trúc dữ liệu cần \(O(n(\log n)^4)\) thời gian để xây dựng, sau đó mỗi truy vấn mất \(O(\log n)\). Với \(k\) truy vấn, tổng chi phí là:

\[
T(n,k)=O(n(\log n)^4+k\log n)
\]

Nếu số truy vấn tăng theo \(k=n\), ta được:

\[
T(n,n)=O(n(\log n)^4+n\log n)
=O(n(\log n)^4)
\]

Nếu \(k=n^2\), thành phần truy vấn có thể chi phối:

\[
T(n,n^2)=O(n(\log n)^4+n^2\log n)
=O(n^2\log n)
\]

Việc so sánh các số hạng phải tính cả quan hệ giữa các tham số. Không thể chỉ nhìn vào chi phí của một truy vấn rồi bỏ qua số lượng truy vấn.

### Một thuật toán gần tuyến tính và một thuật toán đa thức cao hơn

Giả sử:

\[
T_A(n)=n(\log n)^{10}
\]

và:

\[
T_B(n)=n^{1.01}
\]

Vì \((\log n)^{10}=o(n^{0.01})\), nên:

\[
T_A(n)=o(T_B(n))
\]

Dù số mũ \(1.01\) chỉ lớn hơn 1 một chút, thuật toán B có tốc độ tăng trưởng cao hơn về tiệm cận. Tuy nhiên, số mũ logarit 10 và hệ số thực tế có thể khiến điểm giao giữa hai đường chi phí nằm ở kích thước rất lớn.

## 9. Khi số mũ phụ thuộc vào n

Định lý \((\log n)^a=o(n^b)\) yêu cầu \(a\) và \(b\) là các hằng số cố định. Nếu số mũ thay đổi theo \(n\), không thể áp dụng kết luận một cách tự động.

Ví dụ:

\[
(\log n)^{\log n}
\]

không còn là lũy thừa logarit với số mũ cố định. Nếu dùng cùng cơ số logarit \(c>1\), ta có:

\[
(\log_c n)^{\log_c n}
=
n^{\log_c(\log_c n)}
\]

Số mũ \(\log_c(\log_c n)\) tăng không giới hạn. Vì vậy, biểu thức này lớn hơn \(n^d\) với mọi hằng số \(d>0\) khi \(n\) đủ lớn.

Một ví dụ khác:

\[
n^{1/\log_c n}=c
\]

với \(c>1\) và \(n>1\). Khi số mũ giảm theo \(1/\log_c n\), lũy thừa của \(n\) trở thành một hằng số.

Hai ví dụ cho thấy chỉ nhìn cơ số \(n\) hay cơ số \(\log n\) là chưa đủ. Cần xác định số mũ có cố định hay phụ thuộc đầu vào.

## 10. Cơ số logarit và hệ số hằng số

Với hai cơ số cố định \(c,d>1\):

\[
\log_c n=\frac{\ln n}{\ln c}
\]

và:

\[
\log_d n=\frac{\ln n}{\ln d}
\]

Suy ra:

\[
\log_c n=
\frac{\ln d}{\ln c}\log_d n
\]

Hệ số \(\frac{\ln d}{\ln c}\) là hằng số dương. Vì vậy, với \(a>0\) cố định:

\[
(\log_c n)^a=\Theta((\log_d n)^a)
\]

Cơ số logarit cố định không làm thay đổi bậc tăng trưởng tiệm cận.

Tuy nhiên, nếu cơ số cũng phụ thuộc vào \(n\), nó không còn là một thay đổi cơ số hằng số. Khi đó phải phân tích lại biểu thức theo định nghĩa.

## 11. Tốc độ tăng trưởng tiệm cận và điểm giao thực tế

Kết luận \(f(n)=o(g(n))\) chỉ nói rằng tỷ số \(f(n)/g(n)\) tiến về 0. Nó không nói tại một kích thước cụ thể nào thì \(g(n)\) bắt đầu lớn hơn \(f(n)\), cũng không bảo đảm thuật toán có tốc độ tăng trưởng tốt hơn sẽ chạy nhanh hơn trên mọi đầu vào thực tế.

Ví dụ, xét:

\[
f(n)=1000(\log n)^{20}
\]

và:

\[
g(n)=n^{0.01}
\]

Ta vẫn có \(f(n)=o(g(n))\), vì số mũ 20 và 0.01 đều là hằng số dương. Nhưng hệ số 1000 và chênh lệch số mũ có thể làm điểm giao nằm rất xa. Ở các kích thước đầu vào thường gặp, \(f(n)\) vẫn có thể lớn hơn \(g(n)\).

Khi lựa chọn thuật toán thực tế, cần kết hợp:

- Phân tích tiệm cận để hiểu xu hướng khi quy mô tăng.
- Hệ số hằng số và chi phí khởi tạo của cài đặt.
- Bộ nhớ, cache, I/O và lượng dữ liệu truyền.
- Kích thước đầu vào thực tế và phân bố workload.
- Đo thực nghiệm trên môi trường đại diện.

Độ phức tạp cho biết xu hướng tăng trưởng; benchmark giúp xác định hiệu năng ở vùng đầu vào cần phục vụ.

## 12. Quy trình so sánh hai hàm

Khi gặp hai biểu thức chứa logarit và lũy thừa của \(n\), có thể làm theo các bước:

1. Xác định \(n\) là kích thước đầu vào và miền \(n\) đủ lớn.
2. Kiểm tra các số mũ là hằng số hay phụ thuộc vào \(n\).
3. Viết rõ biểu thức: \((\log n)^a\), \(\log(n^a)\) hay \(n^a\).
4. Nếu so sánh \((\log n)^a\) với \(n^b\), dùng tỷ số \((\log n)^a/n^b\).
5. Nếu cần chứng minh giới hạn bằng 0, đổi biến \(t=\ln n\) hoặc dùng bất đẳng thức tăng trưởng của hàm mũ.
6. Kết hợp với các thừa số chung như \(n^r\) bằng cách chia hai hàm cho nhau.
7. Khi có nhiều số hạng, xác định số hạng chi phối bằng các quan hệ little-o hoặc \(\Theta\).
8. Tách kết luận tiệm cận khỏi kết luận về thời gian chạy tại kích thước cụ thể.

## 13. Những lỗi thường gặp

**Nhầm \((\log n)^a\) với \(\log(n^a)\).** Biểu thức thứ nhất là lũy thừa của logarit; biểu thức thứ hai bằng \(a\log n\).

**Cho rằng logarit luôn nhỏ hơn mọi hàm khác.** Logarit chỉ nhỏ hơn các lũy thừa dương cố định của \(n\) trong kết quả đang xét. Nó vẫn tăng và có thể lớn hơn hằng số hoặc một số hàm tăng rất chậm khác.

**Quên điều kiện số mũ cố định.** Kết quả không tự áp dụng nếu \(a=a(n)\) hoặc \(b=b(n)\).

**Cho rằng số mũ nhỏ hơn 1 không làm thay đổi bản chất đa thức.** \(n^{0.01}\) vẫn là lũy thừa dương của \(n\) và cuối cùng tăng nhanh hơn \((\log n)^a\) với mọi \(a\) cố định.

**Kết luận thuật toán nhanh hơn ở mọi kích thước.** Quan hệ little-o mô tả xu hướng tiệm cận, không xác định điểm giao hay hằng số thực tế.

**Bỏ qua cơ số logarit thay đổi theo đầu vào.** Chỉ có thể bỏ qua khác biệt cơ số khi các cơ số là hằng số lớn hơn 1.

**Chỉ so sánh một thành phần của hàm chi phí.** Nếu thuật toán còn tiền xử lý, nhiều truy vấn, cập nhật hoặc truyền dữ liệu, phải tính toàn bộ workload.

## 14. Tự kiểm tra

**Câu 1.** Với \(a,b>0\) cố định, quan hệ giữa \((\log n)^a\) và \(n^b\) là gì?

**Gợi ý:** \((\log n)^a=o(n^b)\). Có thể chứng minh bằng cách đặt \(t=\ln n\), rồi so sánh \(t^a\) với \(e^{bt}\).

**Câu 2.** Biểu thức \(\log(n^3)\) có cùng bậc với \((\log n)^3\) không?

**Gợi ý:** Không. \(\log(n^3)=3\log n=\Theta(\log n)\), còn \((\log n)^3\) lớn hơn \(\log n\) nhưng vẫn nhỏ hơn mọi \(n^b\) với \(b>0\) cố định.

**Câu 3.** So sánh \(n^{0.4}\) và \(n^{0.7}\).

**Gợi ý:** \(n^{0.4}=o(n^{0.7})\), vì tỷ số là \(n^{-0.3}\to0\).

**Câu 4.** So sánh \((\log n)^{50}\) và \(n^{0.001}\).

**Gợi ý:** Lũy thừa logarit vẫn là little-o của lũy thừa \(n\), vì cả hai số mũ đều cố định và dương.

**Câu 5.** Có thể áp dụng kết quả \((\log n)^a=o(n^b)\) khi \(a=\log n\) không?

**Gợi ý:** Không trực tiếp. Khi đó số mũ không còn là hằng số; cần phân tích lại biểu thức.

**Câu 6.** Vì sao thuật toán \(O(n(\log n)^{10})\) có thể có tốc độ tăng trưởng thấp hơn thuật toán \(O(n^{1.01})\)?

**Gợi ý:** Vì \((\log n)^{10}=o(n^{0.01})\), nên \(n(\log n)^{10}=o(n^{1.01})\).

**Câu 7.** Nếu hai hàm có quan hệ \(f(n)=o(g(n))\), có thể kết luận \(f(n)\) nhỏ hơn \(g(n)\) ở mọi kích thước đầu vào không?

**Gợi ý:** Không. Quan hệ chỉ bảo đảm điều đó từ một ngưỡng đủ lớn; hệ số và các giá trị nhỏ có thể làm thứ tự khác trước ngưỡng đó.

