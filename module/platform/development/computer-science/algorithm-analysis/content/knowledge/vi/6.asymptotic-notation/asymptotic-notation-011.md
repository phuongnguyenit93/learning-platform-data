# Ý nghĩa của các biểu thức có O trong số mũ

Trong phân tích thuật toán, ta thường gặp các biểu thức như \(2^{O(n)}\), \(2^{O(\log n)}\), \(2^{O(n\log n)}\) hoặc \(n^{O(1)}\). Chữ \(O\) ở đây nằm trong số mũ, nên ý nghĩa của biểu thức khác với cách viết \(O(2^n)\). Hiểu đúng vị trí của ký hiệu tiệm cận giúp phân loại thuật toán, so sánh tốc độ tăng và tránh kết luận sai về việc một thuật toán là đa thức hay hàm mũ.

Bài học này giải thích cách đọc và diễn giải các biểu thức có \(O\) trong số mũ, quan hệ giữa chúng với các lớp tăng trưởng quen thuộc, cách đổi cơ số và cách xử lý chúng khi cộng hoặc nhân chi phí. Các ví dụ gắn với số trạng thái, vét cạn tập con, hoán vị và thời gian chạy theo kích thước đầu vào.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, nơi người học phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Phạm vi học tập còn kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

## 1. Đọc ký hiệu có O trong số mũ

Xét biểu thức:

\[
T(n)=2^{O(f(n))}.
\]

Cách đọc là “\(T(n)\) được chặn trên bởi một hàm mũ có số mũ thuộc \(O(f(n))\)”. Nói cách khác, phần tăng trưởng nằm trong số mũ được giới hạn theo \(f(n)\).

Với các hàm chi phí không âm và \(f(n)\) không âm khi \(n\) đủ lớn, cách diễn giải thực dụng là: tồn tại các hằng số \(c>0\), \(C>0\) và \(n_0\) sao cho:

\[
T(n)\le C\,2^{c f(n)}
\qquad\text{với mọi }n\ge n_0.
\]

Khi \(f(n)\) tăng không giới hạn, hệ số nhân cố định \(C\) ở ngoài thường có thể được hấp thụ bằng cách điều chỉnh hằng số trong số mũ. Ký hiệu này là một **cận trên tiệm cận**. Nó không khẳng định \(T(n)\) phải bằng đúng \(2^{c f(n)}\), cũng không cung cấp cận dưới.

Ví dụ, nếu:

\[
T(n)\le 2^{5n+3},
\]

thì có thể viết \(T(n)=2^{O(n)}\), vì \(5n+3=O(n)\).

Tương tự, nếu \(T(n)\le 7\cdot 2^{2n}\), ta vẫn có \(T(n)=2^{O(n)}\). Hệ số 7 ở ngoài và hệ số 2 trong số mũ đều là hằng số, nên không làm thay đổi dạng \(2^{O(n)}\).

### 1.1. Ý nghĩa của O ở đúng vị trí

Vị trí của \(O\) quyết định phần nào được chặn:

- \(O(2^n)\): toàn bộ hàm chi phí được chặn trên bởi một hằng số nhân với \(2^n\).
- \(2^{O(n)}\): số mũ được chặn trên bởi một hàm tuyến tính theo \(n\).
- \(O(n^2)\): toàn bộ hàm chi phí được chặn trên bởi một đa thức bậc hai.
- \(n^{O(1)}\): số mũ của cơ số \(n\) là một hằng số nào đó, nên có cận đa thức.

Không được bỏ qua dấu ngoặc hoặc chuyển \(O\) qua dấu mũ mà không giải thích. Hai cách viết \(O(2^n)\) và \(2^{O(n)}\) có liên quan nhưng không tương đương.

### 1.2. O trong số mũ không phải một số cụ thể

Biểu thức \(2^{O(n)}\) không có nghĩa là \(2^{O}\), cũng không có nghĩa \(O\) là một hằng số được thay trực tiếp vào số mũ. \(O(n)\) biểu thị một lớp các hàm có cận trên tuyến tính. Vì vậy, \(2^{O(n)}\) mô tả một lớp tăng trưởng.

Nếu cần phát biểu một cận cụ thể, hãy viết rõ hằng số, chẳng hạn:

\[
T(n)\le 2^{3n+2}
\]

hoặc:

\[
T(n)=O(2^{3n}).
\]

Nếu chỉ cần phân loại theo bậc tăng trưởng, \(2^{O(n)}\) thường ngắn gọn và đủ dùng.

## 2. Phân biệt \(2^{O(n)}\) và \(O(2^n)\)

Đây là cặp ký hiệu dễ nhầm nhất.

### 2.1. \(O(2^n)\): cận trên cho toàn bộ hàm

Nếu:

\[
T(n)=O(2^n),
\]

thì tồn tại hằng số \(C>0\) và \(n_0\) sao cho:

\[
T(n)\le C\,2^n,\qquad n\ge n_0.
\]

Số mũ được cố định là \(n\); hằng số chỉ nhân bên ngoài.

### 2.2. \(2^{O(n)}\): cận trên cho số mũ

Nếu:

\[
T(n)=2^{O(n)},
\]

thì số mũ có thể là \(cn\), \(5n+2\), \(n/10\) hoặc một hàm khác được chặn trên bởi bội hằng số của \(n\). Chẳng hạn:

\[
2^{2n},\quad 2^{5n+2},\quad 3^n
\]

đều thuộc dạng \(2^{O(n)}\).

Đặc biệt, \(3^n=2^{n\log_2 3}\), mà \(\log_2 3\) là hằng số, nên \(3^n=2^{O(n)}\).

### 2.3. Quan hệ giữa hai ký hiệu

Với các hàm chi phí không âm, \(O(2^n)\) là một cận cụ thể hơn và nằm trong lớp \(2^{O(n)}\):

\[
O(2^n)\ \subseteq\ 2^{O(n)}.
\]

Chiều ngược lại không đúng. Ví dụ:

\[
T(n)=2^{2n}=4^n
\]

thuộc \(2^{O(n)}\), nhưng không thuộc \(O(2^n)\), vì tỷ số:

\[
\frac{2^{2n}}{2^n}=2^n
\]

không bị chặn bởi một hằng số.

Có thể nhớ rằng \(O(2^n)\) giữ nguyên tốc độ mũ \(2^n\) và chỉ cho phép nhân một hằng số ở ngoài; \(2^{O(n)}\) cho phép thay đổi hệ số của \(n\) trong số mũ.

## 3. Biểu thức \(2^{O(\log n)}\) và thời gian đa thức

Một trong những phép đổi quan trọng nhất là:

\[
\boxed{2^{O(\log n)}=n^{O(1)}}.
\]

Để hiểu điều này, giả sử logarit có cơ số 2. Nếu số mũ được chặn bởi \(c\log_2 n\), thì:

\[
2^{c\log_2 n}
=(2^{\log_2 n})^c
=n^c.
\]

Vì \(c\) là hằng số, \(n^c\) là một đa thức theo \(n\). Do đó, một hàm có cận \(2^{O(\log n)}\) có cận đa thức.

Ví dụ:

\[
2^{3\log_2 n}=n^3,
\]

và:

\[
2^{O(\log n)}
\]

có thể được diễn giải là \(n^{O(1)}\).

Nếu dùng logarit tự nhiên, ta vẫn có kết quả tương tự vì:

\[
2^{c\ln n}=n^{c\ln 2},
\]

mà \(c\ln2\) vẫn là một hằng số.

### 3.1. Đa thức không nhất thiết là bậc cố định đã biết

Ký hiệu \(n^{O(1)}\) có nghĩa tồn tại một hằng số \(d\) sao cho hàm được chặn bởi \(n^d\) (có thể kèm hệ số hằng số) khi \(n\) đủ lớn. Nó không nói bậc đa thức là 1, 2 hay 3 cụ thể.

Ví dụ, \(n^2\), \(n^{10}\), \(n^{100}\) đều thuộc \(n^{O(1)}\). Tuy nhiên, trong một phân tích cụ thể, việc biết bậc là 2 hay 100 có thể rất quan trọng đối với hiệu năng thực tế.

### 3.2. Một số biến đổi tương đương

Với quy ước cơ số logarit cố định lớn hơn 1:

\[
n^{O(1)}=2^{O(\log n)},
\]

\[
n^{O(\log n)}=2^{O((\log n)^2)},
\]

\[
(\log n)^{O(1)}=2^{O(\log\log n)}.
\]

Các quan hệ này giúp chuyển đổi giữa cách viết lũy thừa và cách viết số mũ. Khi so sánh thuật toán, chọn dạng dễ nhìn thấy lớp tăng trưởng nhất.

## 4. Các lớp tăng trưởng thường gặp

Các biểu thức có \(O\) trong số mũ thường được dùng để phân biệt thời gian đa thức, quasi-polynomial, dưới hàm mũ và hàm mũ.

| Biểu thức | Dạng tương đương hoặc diễn giải | Lớp tăng trưởng |
|---|---|---|
| \(2^{O(\log n)}\) | \(n^{O(1)}\) | Đa thức |
| \(2^{O(\log\log n)}\) | \((\log n)^{O(1)}\) | Đa thức theo logarit |
| \(2^{O((\log n)^2)}\) | \(n^{O(\log n)}\) | Quasi-polynomial |
| \(2^{O(\sqrt n)}\) | Số mũ dưới tuyến tính | Dưới hàm mũ |
| \(2^{O(n)}\) | Số mũ tuyến tính | Hàm mũ theo \(n\) |
| \(2^{O(n\log n)}\) | \(n^{O(n)}\) | Lớn hơn dạng mũ tuyến tính |
| \(2^{O(n^k)}\), \(k\) cố định | Hàm mũ của một đa thức | Hàm mũ theo đa thức |

### 4.1. Đa thức theo logarit

\[
2^{O(\log\log n)}=(\log n)^{O(1)}.
\]

Ví dụ, nếu một thuật toán thực hiện số thao tác bị chặn bởi \(2^{4\log_2\log_2 n}\), thì:

\[
2^{4\log_2\log_2 n}=(\log_2 n)^4.
\]

Đây là một hàm đa thức theo \(\log n\), thường gọi là polylogarithmic.

### 4.2. Quasi-polynomial

Một dạng thường gặp là:

\[
2^{O((\log n)^2)}
=n^{O(\log n)}.
\]

Số mũ của \(n\) tăng theo \(\log n\), nên cận này không phải cận đa thức với bậc cố định. Hàm đại diện \(2^{(\log n)^2}=n^{\log n}\) tăng nhanh hơn mọi \(n^c\) với \(c\) cố định khi \(n\) đủ lớn, nhưng chậm hơn \(2^{n^\varepsilon}\) với mọi hằng số \(\varepsilon>0\). Lớp cận này thường được gọi là quasi-polynomial; vì đây là ký hiệu cận trên, một thuật toán thỏa cận vẫn có thể chạy nhanh hơn hàm đại diện.

Ví dụ:

\[
2^{(\log_2 n)^2}
=n^{\log_2 n}.
\]

Khi \(n\) tăng, số mũ \(\log_2 n\) cũng tăng, vì vậy không thể gọi biểu thức này là thời gian đa thức.

### 4.3. Dưới hàm mũ

Nếu số mũ tăng chậm hơn tuyến tính, chẳng hạn:

\[
T(n)=2^{O(\sqrt n)},
\]

thì:

\[
\sqrt n=o(n).
\]

Do đó, \(T(n)\) có thể được chặn trên bởi một hàm dạng \(2^{o(n)}\), được gọi là cận thời gian dưới hàm mũ theo \(n\) (subexponential in \(n\)).

Các dạng như \(2^{O(n/\log n)}\) cũng là dưới hàm mũ theo \(n\), vì \(n/\log n=o(n)\).

Cần lưu ý rằng “dưới hàm mũ” vẫn có thể tăng rất nhanh. \(2^{\sqrt n}\) không phải đa thức; nó chỉ tăng chậm hơn \(2^{cn}\) với mọi hằng số \(c>0\) khi \(n\) đủ lớn.

### 4.4. Hàm mũ theo kích thước đầu vào

\[
2^{O(n)}
\]

là cận trên hàm mũ với số mũ tăng tuyến tính theo \(n\). Đây là dạng thường gặp khi thuật toán xét mọi tập con, mọi cấu hình nhị phân hoặc mọi lựa chọn trong một tập có số trạng thái tăng theo hàm mũ.

Nếu muốn khẳng định tốc độ tăng thực sự có bậc mũ tuyến tính, cần cận cả hai phía:

\[
T(n)=2^{\Theta(n)}.
\]

Ký hiệu \(2^{O(n)}\) riêng lẻ chỉ là cận trên; nó cũng bao gồm các hàm đa thức hoặc dưới hàm mũ.

## 5. Đổi cơ số và cơ số phụ thuộc vào n

Với một cơ số cố định \(a>1\):

\[
a^{O(f(n))}=2^{O(f(n))}.
\]

Lý do là:

\[
a^{c f(n)}
=2^{c f(n)\log_2 a},
\]

trong đó \(\log_2 a\) là hằng số. Vì vậy, thay đổi giữa các cơ số cố định chỉ làm thay đổi hệ số trong số mũ.

Ví dụ:

\[
3^{O(n)}=2^{O(n)},\qquad
10^{O(\log n)}=2^{O(\log n)}=n^{O(1)}.
\]

Nhưng nếu cơ số phụ thuộc vào \(n\), phải giữ lại sự phụ thuộc đó. Ta có công thức:

\[
a(n)^{g(n)}
=2^{g(n)\log_2 a(n)}.
\]

Ví dụ:

\[
n^{O(n)}
=2^{O(n\log n)},
\]

chứ không phải \(2^{O(n)}\). Cơ số \(n\) tạo ra thêm hệ số \(\log n\) trong số mũ sau khi đổi cơ số.

Một lỗi phổ biến là cho rằng mọi cơ số đều có thể thay bằng 2 mà không đổi biểu thức. Điều này chỉ an toàn khi cơ số là hằng số dương lớn hơn 1.

## 6. Phân biệt \(2^{O(n)}\), \(2^{\Theta(n)}\) và \(2^{\Omega(n)}\)

Ba ký hiệu biểu thị những mức thông tin khác nhau.

- \(2^{O(n)}\): có cận trên hàm mũ với số mũ không quá tuyến tính.
- \(2^{\Omega(n)}\): có cận dưới hàm mũ với số mũ ít nhất tuyến tính.
- \(2^{\Theta(n)}\): có cả cận trên và cận dưới với số mũ tuyến tính.

Cụ thể, với \(2^{\Theta(n)}\), tồn tại các hằng số \(c_1,c_2>0\) sao cho:

\[
2^{c_1n}\le T(n)\le2^{c_2n}
\]

khi \(n\) đủ lớn.

Ví dụ:

- \(T(n)=2^{3n}\) thuộc \(2^{\Theta(n)}\).
- \(T(n)=3^n\) cũng thuộc \(2^{\Theta(n)}\).
- \(T(n)=n^5\) thuộc \(2^{O(n)}\), nhưng không thuộc \(2^{\Omega(n)}\).
- \(T(n)=2^{\sqrt n}\) thuộc \(2^{O(n)}\), nhưng không thuộc \(2^{\Omega(n)}\).

Vì vậy, khi một tài liệu nói thuật toán có thời gian \(2^{O(n)}\), chỉ nên kết luận đã có một cận trên hàm mũ. Không thể suy ra thuật toán chắc chắn cần thời gian hàm mũ trong mọi trường hợp.

## 7. Cách biến đổi các biểu thức thường gặp

### 7.1. Đưa đa thức vào số mũ

Với hằng số \(d>0\):

\[
n^d=2^{d\log_2 n}.
\]

Do đó:

\[
n^{O(1)}=2^{O(\log n)}.
\]

Ví dụ, \(n^4+3n^2\) có cận \(O(n^4)\), và có thể biểu diễn dưới dạng \(2^{O(\log n)}\).

### 7.2. Đưa cơ số n vào dạng lũy thừa 2

Với \(n>1\):

\[
n^n=2^{n\log_2 n}.
\]

Suy ra:

\[
n^n=2^{\Theta(n\log n)}.
\]

Tương tự, \(n^{cn}=2^{cn\log_2 n}\) với \(c>0\) cố định, nên thuộc \(2^{\Theta(n\log n)}\).

### 7.3. Gộp tích các hàm mũ

Với \(f(n),g(n)\) không âm:

\[
2^{O(f(n))}\cdot2^{O(g(n))}
=2^{O(f(n)+g(n))}.
\]

Vì phép nhân hai lũy thừa cùng cơ số tương ứng với cộng số mũ.

Ví dụ:

\[
2^{O(n)}\cdot2^{O(n\log n)}
=2^{O(n+n\log n)}
=2^{O(n\log n)}.
\]

### 7.4. Gộp tổng các hàm mũ

Với các hàm không âm:

\[
2^{O(f(n))}+2^{O(g(n))}
=2^{O(\max\{f(n),g(n)\})}.
\]

Tổng của hai số hạng dương được chi phối bởi số hạng có số mũ lớn hơn về bậc tăng trưởng, với các điều kiện tiệm cận thông thường.

Ví dụ:

\[
2^{O(n)}+2^{O(n^2)}
=2^{O(n^2)}.
\]

### 7.5. Hấp thụ nhân tử đa thức

Vì:

\[
n^d=2^{d\log_2 n},
\]

nên:

\[
n^d\cdot2^{O(f(n))}
=2^{O(\log n+f(n))}.
\]

Nếu \(f(n)=\Omega(\log n)\), ta có \(\log n=O(f(n))\), vì vậy:

\[
n^d\cdot2^{O(f(n))}=2^{O(f(n))}.
\]

Một trường hợp quan trọng là:

\[
n^d2^{O(n)}=2^{O(n)}.
\]

Đây là lý do trong nhiều phân tích, một nhân tử đa thức có thể được hấp thụ vào cận hàm mũ tuyến tính.

## 8. Ví dụ trong phân tích thuật toán

### 8.1. Duyệt mọi tập con

Một tập có \(n\) phần tử có:

\[
2^n
\]

tập con. Nếu thuật toán kiểm tra từng tập con và mỗi lần cần \(O(n)\) thao tác, tổng thời gian là:

\[
O(n2^n).
\]

Vì \(n=2^{O(\log n)}\) và \(\log n=O(n)\), ta có:

\[
O(n2^n)=2^{O(n)}.
\]

Thuật toán có cận thời gian hàm mũ theo số phần tử.

### 8.2. Thử mọi cấu hình gồm n lựa chọn nhị phân

Nếu mỗi trong \(n\) vị trí có hai lựa chọn, tổng số cấu hình là \(2^n\). Nếu mỗi cấu hình được đánh giá trong thời gian đa thức \(n^d\), tổng thời gian là:

\[
O(2^n n^d)=2^{O(n)}.
\]

Nhân tử đa thức không thay đổi lớp cận hàm mũ tuyến tính.

### 8.3. Thử mọi hoán vị

Có \(n!\) hoán vị của \(n\) phần tử. Theo công thức Stirling:

\[
n!\sim\sqrt{2\pi n}\left(\frac ne\right)^n.
\]

Lấy logarit cơ số 2:

\[
\log_2(n!)=\Theta(n\log n).
\]

Vì vậy:

\[
n!=2^{\Theta(n\log n)}.
\]

Đây là tốc độ tăng nhanh hơn \(2^{O(n)}\). Nếu mỗi hoán vị còn được kiểm tra trong thời gian đa thức, tổng chi phí vẫn có dạng \(2^{\Theta(n\log n)}\) khi số lần kiểm tra là nhân tử chi phối và cận dưới tương ứng được giữ nguyên.

### 8.4. Thuật toán có số trạng thái quasi-polynomial

Giả sử thuật toán tạo tối đa:

\[
2^{O((\log n)^2)}
\]

trạng thái và xử lý mỗi trạng thái trong thời gian đa thức. Tổng thời gian vẫn có dạng quasi-polynomial:

\[
2^{O((\log n)^2)}
=n^{O(\log n)}.
\]

Không nên gọi đây là thời gian đa thức vì số mũ của \(n\) không cố định.

### 8.5. Thuật toán dưới hàm mũ

Nếu một thuật toán có thời gian:

\[
T(n)=2^{O(\sqrt n)}\cdot n^3,
\]

thì nhân tử \(n^3\) có thể được hấp thụ vào cận \(2^{O(\sqrt n)}\), vì \(\log n=O(\sqrt n)\). Do đó:

\[
T(n)=2^{O(\sqrt n)}.
\]

Đây là thời gian dưới hàm mũ theo \(n\), dù nó vẫn lớn hơn mọi đa thức cố định khi \(n\) đủ lớn.

## 9. Đọc O trong số mũ theo kích thước đầu vào

Một biểu thức như \(2^{O(n)}\) chỉ có ý nghĩa rõ ràng khi ta biết \(n\) đo điều gì.

Trong một bài toán đồ thị, \(n\) có thể là số đỉnh \(V\), số cạnh \(E\), hoặc tổng độ dài mã hóa của đồ thị. Trong bài toán số học, \(n\) có thể là giá trị số học hoặc số bit biểu diễn của số nguyên. Những lựa chọn khác nhau có thể dẫn đến kết luận khác nhau.

Ví dụ, một thuật toán thực hiện \(N\) lượt lặp là \(O(N)\) theo giá trị \(N\). Nếu \(N\) được nhập dưới dạng nhị phân với \(b\) bit, thì \(N\) có thể gần \(2^b\), nên thời gian theo độ dài mã hóa có thể là \(O(2^b)\). Việc đổi tham số đầu vào có thể làm một thuật toán trông tuyến tính trở thành hàm mũ.

Khi đọc hoặc viết một cận có \(O\) trong số mũ, hãy luôn nêu:

- Biến kích thước đầu vào.
- Đơn vị đo kích thước.
- Cơ số của hàm mũ có cố định hay phụ thuộc vào đầu vào.
- Biểu thức là cận trên, cận dưới hay cận chặt.
- Các giả định về trường hợp tốt, xấu hoặc trung bình nếu chúng ảnh hưởng đến hàm chi phí.

## 10. Những lỗi thường gặp

- **Nhầm \(2^{O(n)}\) với \(O(2^n)\).** Ký hiệu thứ nhất cho phép hệ số trong số mũ thay đổi; ký hiệu thứ hai chỉ cho phép hệ số nhân bên ngoài.
- **Cho rằng \(2^{O(n)}\) luôn có nghĩa thời gian hàm mũ chính xác.** Nó chỉ cho cận trên; hàm đa thức cũng thuộc lớp cận này.
- **Gọi \(2^{O(\log n)}\) là hàm mũ.** Biểu thức này tương đương \(n^{O(1)}\), tức có cận đa thức.
- **Gọi \(2^{O((\log n)^2)}\) là đa thức.** Nó tương đương \(n^{O(\log n)}\), là quasi-polynomial.
- **Đổi cơ số khi cơ số phụ thuộc vào \(n\) mà không đổi số mũ.** \(n^{O(n)}\) tương đương \(2^{O(n\log n)}\), không phải \(2^{O(n)}\).
- **Bỏ qua nhân tử đa thức mà không nêu điều kiện.** Có thể hấp thụ \(n^{O(1)}\) vào \(2^{O(f(n))}\) khi \(f(n)=\Omega(\log n)\); không nên áp dụng máy móc nếu điều kiện không thỏa.
- **Suy ra cận chặt từ cận trên.** \(2^{O(n)}\) không đồng nghĩa \(2^{\Theta(n)}\).
- **Không xác định kích thước đầu vào.** Cùng một thuật toán có thể có độ phức tạp khác nhau khi đo theo giá trị số học và độ dài mã hóa.

## 11. Quy trình đọc và rút gọn biểu thức

Khi gặp một biểu thức có \(O\) trong số mũ, có thể làm theo các bước sau:

1. **Tìm phần nằm trong số mũ.** Xác định rõ \(O(f(n))\) đang bao quanh hàm nào.
2. **Kiểm tra cơ số.** Nếu cơ số là hằng số lớn hơn 1, có thể đổi về cơ số 2 mà chỉ thay đổi hệ số trong số mũ.
3. **Đưa về dạng quen thuộc.** Dùng \(2^{c\log n}=n^c\), \(n^{g(n)}=2^{g(n)\log n}\) và các công thức tương tự.
4. **Xác định lớp tăng trưởng.** Đa thức, polylogarithmic, quasi-polynomial, dưới hàm mũ hay hàm mũ.
5. **Kiểm tra vị trí của O.** Phân biệt \(O(2^n)\) với \(2^{O(n)}\), và phân biệt cận trên với cận chặt.
6. **Cộng chi phí các giai đoạn.** Với tổng, số hạng tăng nhanh nhất thường chi phối; với tích, cộng các số mũ.
7. **Gắn kết quả với kích thước đầu vào.** Xác nhận biến \(n\) thực sự là kích thước mã hóa mà bài toán yêu cầu.

## 12. Bài tập tự kiểm tra

1. Diễn giải bằng lời biểu thức \(2^{O(n)}\).
2. Vì sao \(2^{O(\log n)}\) tương đương với \(n^{O(1)}\)?
3. Phân biệt \(O(2^n)\) và \(2^{O(n)}\) bằng một ví dụ.
4. Biểu thức \(n^{O(n)}\) tương đương với dạng nào có cơ số 2?
5. Vì sao \(2^{O((\log n)^2)}\) không phải là cận đa thức?
6. Nếu \(T(n)=2^{O(\sqrt n)}n^5\), có thể hấp thụ nhân tử \(n^5\) vào số mũ không? Kết quả thuộc lớp nào?
7. Có thể kết luận \(T(n)=2^{\Theta(n)}\) từ \(T(n)=2^{O(n)}\) không?
8. Số hoán vị của \(n\) phần tử có dạng tăng trưởng nào theo ký hiệu có O trong số mũ?

**Đáp án gợi ý**

1. Hàm được chặn trên bởi một hàm mũ có số mũ không quá bội hằng số của \(n\).
2. Vì \(2^{c\log_2 n}=n^c\), với \(c\) là hằng số.
3. \(2^{2n}\) thuộc \(2^{O(n)}\), nhưng không thuộc \(O(2^n)\).
4. \(n^{O(n)}=2^{O(n\log n)}\).
5. Vì \(2^{O((\log n)^2)}=n^{O(\log n)}\), số mũ của \(n\) tăng theo \(\log n\), không cố định.
6. Có, vì \(n^5=2^{5\log_2 n}\) và \(\log n=O(\sqrt n)\). Tổng thời gian vẫn là \(2^{O(\sqrt n)}\), thuộc lớp dưới hàm mũ.
7. Không. \(2^{O(n)}\) chỉ là cận trên; cần thêm cận dưới \(2^{\Omega(n)}\).
8. \(n!=2^{\Theta(n\log n)}\), theo công thức Stirling.

## 13. Ghi nhớ

Khi \(O\) nằm trong số mũ, nó mô tả tốc độ tăng của chính số mũ. Vì thế \(2^{O(n)}\) là một lớp cận trên rộng hơn \(O(2^n)\), còn \(2^{O(\log n)}\) tương đương với cận đa thức \(n^{O(1)}\). Các dạng \(2^{O((\log n)^2)}\), \(2^{O(\sqrt n)}\) và \(2^{O(n)}\) lần lượt biểu diễn các mức quasi-polynomial, dưới hàm mũ và hàm mũ theo kích thước \(n\).

Hãy luôn kiểm tra cơ số, vị trí của ký hiệu \(O\), biến đo kích thước đầu vào và việc biểu thức chỉ cho cận trên hay cả cận dưới. Những kiểm tra này giúp chuyển đổi ký hiệu đúng và phân loại thuật toán chính xác hơn.
