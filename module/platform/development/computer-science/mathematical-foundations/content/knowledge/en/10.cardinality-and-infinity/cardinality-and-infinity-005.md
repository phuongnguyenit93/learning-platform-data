# Hợp đếm được, tích hữu hạn và điều kiện bảo toàn tính đếm được

Từ những tập đếm được, ta có thể tạo ra tập mới bằng phép hợp, tích hoặc lấy các cấu trúc hữu hạn. Nhưng không phải mọi cách kết hợp đều giữ tính đếm được.

Hai kết quả cơ bản là:

- Hợp của một họ đếm được các tập đếm được vẫn đếm được trong khuôn khổ giả thiết thông thường được nêu trong bài.
- Tích của một số hữu hạn các tập đếm được vẫn đếm được.

Điểm khác biệt quan trọng là **hữu hạn** và **đếm được vô hạn** không thể tự thay thế cho nhau trong mọi phép toán. Tập mọi chuỗi nhị phân hữu hạn đếm được, còn tập mọi chuỗi nhị phân vô hạn thì không.

## 1. Quy ước về đếm được

Trong bài, “đếm được” nghĩa là **hữu hạn hoặc vô hạn đếm được**, còn gọi là nhiều nhất đếm được.

Một tập $A$ đếm được nếu có một đơn ánh:

$$
e:A\to\mathbb N,
$$

với:

$$
\mathbb N=\{0,1,2,\ldots\}.
$$

Nếu $A$ vô hạn và có song ánh với $\mathbb N$, ta gọi rõ là vô hạn đếm được.

Các trường hợp cần giữ riêng:

- Tập rỗng đếm được.
- Một tập hữu hạn không nhất thiết có song ánh với $\mathbb N$.
- Một tập đếm được không nhất thiết vô hạn.

Với tập đếm được không rỗng, có thể biểu diễn mọi phần tử qua một dãy đánh chỉ số bởi số tự nhiên, cho phép lặp nếu tập hữu hạn. Một dãy có lặp vẫn đủ chứng minh khả năng liệt kê, nếu mọi phần tử đều xuất hiện.

## 2. Công cụ nền: các cặp số tự nhiên đếm được

Xét các cặp:

$$
\mathbb N\times\mathbb N.
$$

Nếu liệt kê hết hàng đầu rồi mới sang hàng tiếp theo, ta sẽ mắc mãi ở hàng đầu vì mỗi hàng có vô hạn phần tử.

Thay vào đó, liệt kê theo tổng hai tọa độ:

| Tổng $i+j$ | Các cặp trong một thứ tự liệt kê |
|---:|---|
| 0 | $(0,0)$ |
| 1 | $(1,0),(0,1)$ |
| 2 | $(2,0),(1,1),(0,2)$ |
| 3 | $(3,0),(2,1),(1,2),(0,3)$ |
| $s$ | $(s,0),(s-1,1),\ldots,(0,s)$ |

Mỗi đường chéo có hữu hạn $s+1$ cặp. Cặp $(i,j)$ nằm trên đường chéo $s=i+j$, nên được tới sau hữu hạn bước.

### 2.1. Một công thức mã hóa cụ thể

Đặt:

$$
\pi(i,j)=\frac{(i+j)(i+j+1)}2+j.
$$

Với $s=i+j$, các cặp trên đường chéo được đưa tới những số liên tiếp:

$$
\frac{s(s+1)}2,
\frac{s(s+1)}2+1,
\ldots,
\frac{s(s+1)}2+s.
$$

Đường chéo tiếp theo bắt đầu ngay tại số kế tiếp vì:

$$
\frac{(s+1)(s+2)}2
=\frac{s(s+1)}2+s+1.
$$

Các khối này không chồng nhau và phủ hết số tự nhiên. Vì vậy $\pi$ là song ánh từ $\mathbb N^2$ lên $\mathbb N$.

Đây là cách biến hai chỉ số tự nhiên thành một chỉ số mà không gộp hai cặp khác nhau.

## 3. Hợp đếm được của các tập đếm được

Cho họ tập:

$$
A_0,A_1,A_2,\ldots
$$

và xét:

$$
A=\bigcup_{n\in\mathbb N}A_n.
$$

Giả sử với mỗi $n$, đã có một mã hóa đơn ánh:

$$
e_n:A_n\to\mathbb N.
$$

Các tập $A_n$ có thể hữu hạn, vô hạn đếm được, rỗng hoặc chồng lấn nhau.

### 3.1. Mã hóa một phần tử bằng hai chỉ số

Với $x\in A$, tồn tại ít nhất một $n$ sao cho $x\in A_n$. Chọn chỉ số xuất hiện đầu tiên:

$$
n(x)=\min\{n\in\mathbb N\mid x\in A_n\}.
$$

Định nghĩa:

$$
E(x)=\bigl(n(x),e_{n(x)}(x)\bigr).
$$

Tọa độ thứ nhất cho biết tập thành viên được chọn. Tọa độ thứ hai cho biết mã của $x$ trong tập đó.

### 3.2. Chứng minh mã hóa đơn ánh

Giả sử $E(x)=E(y)$. Hai tọa độ thứ nhất bằng nhau, nên $n(x)=n(y)=n$.

Hai tọa độ thứ hai cho:

$$
e_n(x)=e_n(y).
$$

Vì $e_n$ đơn ánh, suy ra $x=y$.

Vậy $E:A\to\mathbb N^2$ đơn ánh. Hợp thành với $\pi:\mathbb N^2\to\mathbb N$ tạo một đơn ánh từ $A$ vào $\mathbb N$.

Do đó $A$ đếm được.

### 3.3. Vì sao cần xử lý việc chồng lấn?

Một phần tử có thể thuộc nhiều $A_n$. Chọn chỉ số nhỏ nhất làm mã của nó được xác định duy nhất.

Không cần các tập thành viên rời nhau. Sự lặp trong những danh sách thành viên cũng không làm phát sinh thêm phần tử của phép hợp, vì hợp là một tập.

### 3.4. Hợp không nhất thiết vô hạn

Nếu mọi $A_n=\{0\}$, thì:

$$
\bigcup_n A_n=\{0\}.
$$

Kết luận đúng là nhiều nhất đếm được, không phải luôn vô hạn đếm được.

Nếu mọi $A_n=\varnothing$, phép hợp là tập rỗng.

## 4. Nhìn phép hợp qua một bảng hai chiều

Nếu mỗi tập có một cách liệt kê, có thể hình dung các phần tử trong bảng:

```text
A0:  a00  a01  a02  a03  ...
A1:  a10  a11  a12  a13  ...
A2:  a20  a21  a22  a23  ...
...
```

Ta đi qua các vị trí theo đường chéo, thay vì hoàn thành từng hàng.

Một phần tử ở hàng $n$, vị trí $k$ được xét khi tới đường chéo $n+k$. Vì vậy không hàng nào bị bỏ lại mãi.

Nếu một hàng hữu hạn, có thể bỏ qua những vị trí ngoài danh sách của hàng đó. Nếu một phần tử đã xuất hiện, có thể bỏ lần lặp khi muốn tạo danh sách không trùng.

Hình dung này giải thích ý tưởng. Chứng minh bằng cặp chỉ số ở phần trước làm rõ tại sao mọi phần tử đều được mã hóa mà không cần các tập phải có cùng độ lớn.

## 5. Điều kiện về việc chọn các mã hóa

Chứng minh hợp đếm được sử dụng **một họ mã hóa $e_n$ đã được chọn đồng thời** cho mọi $n$.

Trong lý thuyết tập hợp thông thường có tiên đề chọn, định lý “hợp đếm được của các tập đếm được là đếm được” được sử dụng với sự bảo đảm này. Tiên đề chọn đếm được là một giả thiết đủ để chọn đồng thời các mã hóa cần thiết.

Nếu không dùng những nguyên lý chọn như vậy, cần phân biệt:

- Biết riêng lẻ rằng mỗi $A_n$ có một mã hóa.
- Đã có một họ mã hóa $n\mapsto e_n$ dùng được cho toàn bộ chứng minh.

Trong các ứng dụng có công thức hoặc danh sách thành viên được cung cấp rõ ràng, họ mã hóa thường đã nằm trong dữ liệu bài toán.

Điều này còn khác với yêu cầu thuật toán: có một họ mã hóa về mặt toán học chưa tự bảo đảm có một chương trình thống nhất tính $e_n(x)$ hoặc sinh phần tử thứ $k$ của mọi hàng.

## 6. Tích của hai tập đếm được

Cho $A,B$ đếm được, với các đơn ánh:

$$
e_A:A\to\mathbb N,
\qquad e_B:B\to\mathbb N.
$$

Định nghĩa:

$$
F:A\times B\to\mathbb N^2,
\qquad
F(a,b)=(e_A(a),e_B(b)).
$$

Nếu $F(a,b)=F(a',b')$, tính đơn ánh của từng mã hóa cho:

$$
a=a',\qquad b=b'.
$$

Vậy $F$ đơn ánh. Ghép với hàm mã hóa cặp $\pi$ tạo đơn ánh:

$$
A\times B\to\mathbb N.
$$

Do đó $A\times B$ đếm được.

Nếu một trong hai tập rỗng, tích rỗng và vẫn đếm được. Chứng minh không yêu cầu các tập phải vô hạn hoặc không rỗng.

## 7. Tích của một số hữu hạn tập đếm được

Cho một số hữu hạn $k$ tập đếm được:

$$
A_1,A_2,\ldots,A_k.
$$

Ta chứng minh tích:

$$
A_1\times\cdots\times A_k
$$

đếm được bằng quy nạp theo số thừa số:

- Với một thừa số, kết luận chính là giả thiết tập đó đếm được.
- Nếu tích $k$ thừa số đếm được, lấy tích với $A_{k+1}$ và áp dụng kết quả cho hai tập.

Vậy mọi tích hữu hạn như trên đều đếm được.

Có thể mã hóa bộ nhiều thành phần bằng cách lặp phép ghép cặp:

$$
(a_1,a_2,a_3)
\mapsto
\pi(\pi(e_1(a_1),e_2(a_2)),e_3(a_3)).
$$

Các dấu ngoặc xác định cách ghép, và tính đơn ánh được giữ qua mỗi lần hợp thành.

### 7.1. Những trường hợp biên

- Nếu có một thừa số rỗng, toàn bộ tích rỗng.
- Nếu mọi thừa số hữu hạn, tích hữu hạn.
- Nếu một thừa số vô hạn đếm được và các thừa số còn lại không rỗng, tích hữu hạn đó vô hạn đếm được.
- Theo quy ước, tích không có thừa số chứa đúng một bộ rỗng $()$, nên hữu hạn.

### 7.2. Thừa số không đếm được cần được xét cẩn thận

Nếu $A$ không đếm được và $B\ne\varnothing$, chọn $b_0\in B$. Hàm:

$$
a\mapsto(a,b_0)
$$

nhúng $A$ vào $A\times B$, nên tích không thể đếm được.

Nhưng nếu $B=\varnothing$, tích lại rỗng. Vì vậy câu “có một thừa số không đếm được thì tích không đếm được” cần điều kiện những thừa số khác không rỗng.

## 8. Tích đếm được vô hạn có thể không đếm được

Xét:

$$
X=\{0,1\}^{\mathbb N},
$$

tập mọi dãy nhị phân vô hạn:

$$
(x_0,x_1,x_2,\ldots),\qquad x_i\in\{0,1\}.
$$

Mỗi thừa số $\{0,1\}$ chỉ có hai phần tử. Nhưng tích của đếm được vô hạn thừa số này không đếm được.

### 8.1. Chứng minh bằng đường chéo

Giả sử có thể liệt kê mọi dãy:

$$
s_0,s_1,s_2,\ldots
$$

với $s_n(k)$ là bit ở vị trí $k$ của dãy thứ $n$.

Tạo dãy $t$ bằng:

$$
t(n)=1-s_n(n).
$$

Dãy $t$ vẫn là dãy nhị phân vô hạn. Nhưng với mọi $n$, nó khác $s_n$ tại vị trí $n$.

Vì vậy $t$ không bằng bất kỳ dãy nào trong danh sách, trái với giả sử đã liệt kê mọi dãy. Do đó $X$ không đếm được.

### 8.2. Vì sao kết quả tích hữu hạn không áp dụng?

Với mỗi $k$ cố định, tập các dãy nhị phân dài $k$ có $2^k$ phần tử và hữu hạn.

Một dãy vô hạn không phải một bộ dài $k$ nào đó với $k$ rất lớn. Nó có vô hạn tọa độ. Chuyển từ mọi độ dài hữu hạn sang một đối tượng vô hạn làm thay đổi phép xây dựng.

### 8.3. Không phải mọi tích vô hạn đều không đếm được

Nếu mỗi thừa số là một tập một phần tử, toàn bộ tích chỉ có một dãy. Nếu có thừa số rỗng, tích rỗng.

Kết luận đúng là không có quy tắc bảo toàn tính đếm được chung cho tích đếm được vô hạn các tập đếm được. Tập dãy nhị phân cung cấp một phản ví dụ.

## 9. Số lượng tập trong phép hợp cũng là điều kiện thiết yếu

Không thể bỏ điều kiện họ chỉ số đếm được rồi kết luận mọi hợp của các tập đếm được đều đếm được.

Dùng tập không đếm được $X=\{0,1\}^{\mathbb N}$ vừa chứng minh. Với mỗi $s\in X$, tập $\{s\}$ chỉ có một phần tử, nên hữu hạn.

Nhưng:

$$
\bigcup_{s\in X}\{s\}=X,
$$

không đếm được.

Mỗi tập thành viên nhỏ chưa đủ. Còn phải kiểm tra có bao nhiêu tập đang được hợp lại.

Tóm lại, hai điều kiện của định lý hợp là:

1. Họ chỉ số nhiều nhất đếm được.
2. Mỗi tập thành viên nhiều nhất đếm được, với các mã hóa đồng thời theo giả thiết của định lý.

## 10. Ảnh và tập con của tập đếm được

Hai kết quả phụ thường giúp áp dụng các định lý trên.

### 10.1. Tập con

Nếu $B\subseteq A$ và $A$ đếm được, hạn chế một đơn ánh $A\to\mathbb N$ về $B$ cho một đơn ánh $B\to\mathbb N$.

Vậy mọi tập con của tập đếm được đều đếm được.

### 10.2. Ảnh qua một hàm

Nếu $A$ đếm được và $f:A\to B$ là hàm, ảnh $f(A)$ đếm được.

Có thể nhìn qua một cách liệt kê của $A$: áp dụng $f$ lên các phần tử được liệt kê tạo danh sách phủ hết ảnh. Các giá trị có thể lặp; sự lặp không làm ảnh lớn hơn.

Nếu cần một mã hóa không trùng, gán mỗi giá trị trong ảnh chỉ số nhỏ nhất của một đầu vào liệt kê tạo ra nó. Chỉ số nhỏ nhất tồn tại vì nằm trong số tự nhiên.

Đây là lý do một cách biểu diễn có nhiều bản sao cho cùng đối tượng vẫn có thể chứng minh tập các đối tượng đó đếm được.

## 11. Ứng dụng: số hữu tỉ

Mỗi số hữu tỉ có dạng:

$$
\frac ab,
\qquad a\in\mathbb Z,
\quad b\in\mathbb N_{>0}.
$$

Hai miền $\mathbb Z$ và $\mathbb N_{>0}$ đều vô hạn đếm được. Vì vậy tích:

$$
\mathbb Z\times\mathbb N_{>0}
$$

đếm được.

Hàm:

$$
f(a,b)=\frac ab
$$

có ảnh là toàn bộ $\mathbb Q$. Theo tính đếm được của ảnh, $\mathbb Q$ đếm được.

Các cặp $(1,2)$ và $(2,4)$ tạo cùng số hữu tỉ. Điều này không phá chứng minh: ta cần một danh sách phủ hết $\mathbb Q$, chưa cần mỗi biểu diễn phân số là duy nhất.

Vì $\mathbb Q$ chứa bản sao của $\mathbb N$, nó không hữu hạn. Do đó $\mathbb Q$ vô hạn đếm được.

## 12. Ứng dụng: chuỗi hữu hạn và cấu trúc hữu hạn

### 12.1. Mọi chuỗi hữu hạn trên bảng chữ cái đếm được

Cho bảng chữ cái $\Sigma$ hữu hạn hoặc đếm được. Tập chuỗi dài đúng $k$ là:

$$
\Sigma^k.
$$

Với mỗi $k$ hữu hạn, đây là một tích hữu hạn các tập đếm được, nên đếm được.

Tập mọi chuỗi hữu hạn là:

$$
\Sigma^*=\bigcup_{k\ge0}\Sigma^k.
$$

Đây là hợp đếm được của các tập đếm được. Vì vậy $\Sigma^*$ đếm được.

Với $k=0$, có đúng một chuỗi rỗng $\varepsilon$. Nếu $\Sigma$ không rỗng, chọn một ký tự $a$: các chuỗi $\varepsilon,a,aa,aaa,\ldots$ cho thấy $\Sigma^*$ vô hạn.

Nếu $\Sigma=\varnothing$, chỉ có chuỗi rỗng và $\Sigma^*$ hữu hạn.

Mã chương trình hữu hạn trên một bảng ký hiệu như vậy là một tập con của $\Sigma^*$, nên có nhiều nhất đếm được các mã. Đây là một kết luận về khả năng đánh chỉ số các chuỗi, chưa nói mọi tính chất của chương trình đều quyết định được.

### 12.2. Các tập con hữu hạn của số tự nhiên

Với mỗi $k$, các bộ $k$ số tự nhiên tạo thành tập đếm được $\mathbb N^k$.

Ánh xạ:

$$
(n_1,\ldots,n_k)\mapsto\{n_1,\ldots,n_k\}
$$

cho thấy họ các tập con có thể biểu diễn bằng $k$ phần tử là đếm được. Hợp theo mọi $k\ge0$ cho họ mọi tập con hữu hạn của $\mathbb N$, nên họ này đếm được.

Ngược lại, tập mọi tập con của $\mathbb N$ tương ứng với các dãy nhị phân vô hạn qua hàm chỉ thị:

$$
s_A(n)=
\begin{cases}
1,&n\in A,\\
0,&n\notin A.
\end{cases}
$$

Vì tập các dãy như vậy không đếm được, $\mathcal P(\mathbb N)$ không đếm được.

Mọi tập con hữu hạn và mọi tập con nói chung là hai họ khác nhau. Đếm được mọi kích thước hữu hạn không bao phủ các lựa chọn vô hạn.

## 13. Tính đếm được khác với khả năng sinh bằng chương trình

Định nghĩa đếm được yêu cầu có một mã hóa hoặc cách ghép về mặt toán học. Nó không tự yêu cầu mã hóa đó tính được bằng một chương trình.

Trong một ứng dụng muốn liệt kê hợp bằng đường chéo, cần thêm những dữ liệu thực thi như:

- Có cách thống nhất sinh phần tử theo hai chỉ số hàng và vị trí.
- Có cách xử lý hàng hữu hạn hoặc rỗng.
- Nếu muốn loại lặp, có cách so sánh các đối tượng theo mô hình đã chọn.

Ngay cả khi có thuật toán sinh, số bước cần để đến một đối tượng cụ thể và dung lượng lưu cũng là vấn đề riêng.

Kết luận lực lượng cho biết không gian đối tượng có thể được đánh chỉ số bởi số tự nhiên. Nó không tự cung cấp một cách tìm kiếm nhanh hoặc quyết định mọi tính chất trên không gian đó.

## 14. Bảng điều kiện bảo toàn

| Phép xây dựng | Có bảo toàn tính đếm được không? | Điều kiện hoặc điểm cần nhớ |
|---|:---:|---|
| Tập con | Có | Tập ban đầu đếm được |
| Ảnh qua một hàm | Có | Miền của hàm đếm được |
| Hợp hữu hạn | Có | Mọi tập thành viên đếm được |
| Hợp đếm được | Có trong giả thiết đã nêu | Họ chỉ số đếm được và có các mã hóa đồng thời phù hợp |
| Tích hữu hạn | Có | Mọi thừa số đếm được |
| Hợp với họ chỉ số bất kỳ | Không nói chung | Hợp các tập một phần tử vẫn có thể không đếm được |
| Tích đếm được vô hạn | Không nói chung | Các dãy nhị phân vô hạn là phản ví dụ |
| Tập lũy thừa của một tập đếm được | Không nói chung | $\mathcal P(\mathbb N)$ không đếm được |

Các từ chỉ số lượng và kiểu phép xây dựng là một phần của định lý. Bỏ một điều kiện có thể làm kết luận sai.

## 15. Bài tập tự kiểm tra

### Bài 1: Hợp các tập hữu hạn

Cho $A_n=\{-n,n\}$ với $n\in\mathbb N$. Phép hợp của chúng là tập nào và có đếm được không?

**Gợi ý đáp án:** hợp là $\mathbb Z$. Mỗi $A_n$ hữu hạn và họ chỉ số đếm được, nên hợp đếm được. Tại $n=0$, tập thành viên chỉ có một phần tử 0.

### Bài 2: Tích với hai màu

Chứng minh $\mathbb N\times\{red,blue\}$ vô hạn đếm được.

**Gợi ý đáp án:** mã hóa $(n,red)\mapsto2n$, $(n,blue)\mapsto2n+1$. Đây là song ánh lên $\mathbb N$.

### Bài 3: Chuỗi hữu hạn và vô hạn

Vì sao việc mỗi tập chuỗi nhị phân dài $k$ hữu hạn không chứng minh tập chuỗi nhị phân vô hạn đếm được?

**Gợi ý đáp án:** hợp theo $k$ tạo mọi chuỗi có độ dài hữu hạn. Một chuỗi vô hạn không thuộc bất kỳ tập độ dài hữu hạn nào. Nó thuộc một tích vô hạn khác, bị lập luận đường chéo chứng minh không đếm được.

### Bài 4: Tập con hữu hạn

Tập mọi tập con hữu hạn của $\mathbb N$ có đếm được không? Có bằng $\mathcal P(\mathbb N)$ không?

**Gợi ý đáp án:** có đếm được, bằng cách phân nhóm theo kích thước hữu hạn và dùng các bộ hữu hạn. Nó không bằng $\mathcal P(\mathbb N)$ vì thiếu những tập con vô hạn.

### Bài 5: Số lượng tập thành viên

Một người nói “mỗi tập một phần tử đều hữu hạn, nên hợp của mọi tập một phần tử phải đếm được”. Còn thiếu điều kiện nào?

**Gợi ý đáp án:** cần kiểm soát họ chỉ số có đếm được hay không. Với một tập không đếm được $X$, hợp $\bigcup_{x\in X}\{x\}=X$ vẫn không đếm được.

### Bài 6: Thừa số rỗng

Nếu $A$ không đếm được, tích $A\times\varnothing$ có không đếm được không?

**Gợi ý đáp án:** không. Tích đó rỗng, nên hữu hạn. Kết luận tích chứa một bản sao của $A$ cần thừa số còn lại không rỗng.

## 16. Quy trình kiểm tra một phép xây dựng

Khi xét tập mới, có thể hỏi:

1. Đây là hợp, tích, ảnh hay một họ các tập con?
2. Họ chỉ số là hữu hạn, đếm được hay chưa được giới hạn?
3. Mỗi thành phần có đếm được không và các mã hóa được cung cấp thế nào?
4. Mỗi đối tượng kết quả có hữu hạn hay vô hạn thành phần?
5. Có phần tử rỗng hoặc thừa số rỗng làm thay đổi trường hợp không?
6. Kết luận là nhiều nhất đếm được hay đã chứng minh thêm tính vô hạn?
7. Nếu cần thuật toán, những mã hóa và phép liệt kê có thực hiện được theo cách thống nhất không?

Hợp đếm được và tích hữu hạn cho phép xây dựng nhiều không gian dữ liệu đếm được từ những thành phần đơn giản. Sự khác biệt giữa một họ có đếm được chỉ số, một bộ hữu hạn và một dãy vô hạn quyết định khi nào lập luận ấy tiếp tục hợp lệ.