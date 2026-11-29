# Các tiên đề xác suất và hệ quả cơ bản

Khi gán một con số cho khả năng xảy ra của một biến cố, ta không thể gán tùy ý. Nếu một biến cố chứa biến cố khác nhưng lại được gán xác suất nhỏ hơn, mô hình sẽ mâu thuẫn. Nếu hai trường hợp không thể cùng xảy ra, xác suất của “một trong hai xảy ra” phải bằng tổng xác suất của chúng.

Các tiên đề xác suất đặt ra những quy tắc nhất quán cho việc gán số đó. Từ một số ít tiên đề, ta suy ra công thức phần bù, tính đơn điệu, công thức cộng, cận hợp và các tính chất giới hạn. Những kết quả này cho phép lập luận về hệ thống máy tính có yếu tố ngẫu nhiên mà không phải giả sử mọi biến cố độc lập hoặc mọi kết quả đồng khả năng.

## 1. Những đối tượng của một mô hình xác suất

Một mô hình xác suất thường được viết dưới dạng:

\[
(\Omega,\mathcal F,P).
\]

Trong đó:

- \(\Omega\) là không gian mẫu, chứa các kết quả sơ cấp.
- \(\mathcal F\) là họ các biến cố được xét.
- \(P\) là hàm gán xác suất cho các biến cố thuộc \(\mathcal F\).

Với không gian mẫu hữu hạn, ta thường chọn:

\[
\mathcal F=2^\Omega,
\]

nghĩa là mọi tập con của \(\Omega\) đều là biến cố.

Trong mô hình tổng quát, \(\mathcal F\) là một **sigma đại số**: nó chứa \(\Omega\), đóng với phép lấy phần bù và đóng với hợp đếm được. Cụ thể, nếu \(A\in\mathcal F\) thì \(A^c\in\mathcal F\); nếu \(A_1,A_2,\ldots\in\mathcal F\) thì \(\bigcup_{i=1}^{\infty}A_i\in\mathcal F\). Các tính chất này cũng bảo đảm giao đếm được là biến cố, nhờ định luật De Morgan.

Mục đích của cấu trúc này là bảo đảm các phép toán dùng trong lập luận vẫn tạo ra những biến cố được phép gán xác suất. Với các ví dụ hữu hạn dưới đây, chỉ cần hiểu biến cố là tập con của \(\Omega\).

Ký hiệu \(A^c=\Omega\setminus A\) luôn được hiểu theo không gian mẫu đang dùng. Hai biến cố rời nhau, hay xung khắc, nếu \(A\cap B=\varnothing\).

## 2. Ba tiên đề xác suất

Xét hàm số thực \(P\) xác định trên các biến cố. Các tiên đề cơ bản là:

### 2.1. Không âm

Với mọi biến cố A:

\[
\boxed{P(A)\ge0.}
\]

Xác suất không thể âm.

### 2.2. Chuẩn hóa

\[
\boxed{P(\Omega)=1.}
\]

Không gian mẫu bao quát toàn bộ kết quả của phép thử, nên được gán xác suất 1.

### 2.3. Cộng đếm được cho các biến cố đôi một rời nhau

Nếu \(A_1,A_2,\ldots\) là một dãy biến cố thỏa mãn:

\[
A_i\cap A_j=\varnothing\qquad\text{khi }i\ne j,
\]

thì:

\[
\boxed{
P\left(\bigcup_{i=1}^{\infty}A_i\right)
=\sum_{i=1}^{\infty}P(A_i).
}
\]

“Đôi một rời nhau” nghĩa là không có hai biến cố khác nhau trong dãy cùng xảy ra. Đây là điều kiện để cộng trực tiếp mà không đếm trùng kết quả.

“Đếm được” bao gồm các dãy vô hạn có thể đánh số bằng \(1,2,3,\ldots\). Tiên đề này mạnh hơn việc chỉ yêu cầu cộng được cho hữu hạn biến cố. Những hệ quả về giới hạn ở phần sau dựa vào sức mạnh đó.

Các công thức quen thuộc như \(P(A)\le1\) hay \(P(A^c)=1-P(A)\) chưa cần đặt thành tiên đề riêng: chúng có thể được chứng minh từ ba tiên đề trên.

## 3. Biến cố rỗng và quy tắc cộng hữu hạn

### 3.1. Xác suất của biến cố bất khả

Xét dãy biến cố:

\[
\Omega,\varnothing,\varnothing,\ldots
\]

Chúng đôi một rời nhau và hợp của chúng bằng \(\Omega\). Áp dụng tiên đề cộng đếm được:

\[
1=P(\Omega)=P(\Omega)+P(\varnothing)+P(\varnothing)+\cdots.
\]

Mọi số hạng đều không âm. Vì vế trái đã bằng số hạng đầu tiên, các số hạng còn lại phải bằng 0. Suy ra:

\[
\boxed{P(\varnothing)=0.}
\]

### 3.2. Quy tắc cộng hữu hạn

Cho \(A_1,\ldots,A_n\) đôi một rời nhau. Bổ sung các tập rỗng sau phần tử thứ n và dùng \(P(\varnothing)=0\), ta có:

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
=\sum_{i=1}^{n}P(A_i).
}
\]

Đặc biệt, nếu \(A\cap B=\varnothing\):

\[
P(A\cup B)=P(A)+P(B).
\]

Ví dụ, trong phép gieo xúc xắc, hai biến cố “ra mặt 1” và “ra mặt 6” rời nhau. Xác suất ra một trong hai mặt bằng tổng hai xác suất, dù xúc xắc có cân bằng hay không.

## 4. Phần bù, giới hạn từ 0 đến 1 và tính đơn điệu

### 4.1. Công thức phần bù

Ta có phân hoạch:

\[
\Omega=A\cup A^c,\qquad A\cap A^c=\varnothing.
\]

Theo quy tắc cộng hữu hạn:

\[
1=P(\Omega)=P(A)+P(A^c).
\]

Vậy:

\[
\boxed{P(A^c)=1-P(A).}
\]

Đây là cách tính hiệu quả khi biến cố đối lập dễ mô tả hơn. Chẳng hạn, để tính xác suất “ít nhất một kiểm tra thất bại”, có thể tính 1 trừ xác suất “tất cả kiểm tra thành công”. Tuy nhiên, việc tính xác suất tất cả thành công vẫn cần thông tin về mô hình; không được tự động nhân các xác suất thành công.

### 4.2. Mọi xác suất nằm trong đoạn \([0,1]\)

Tiên đề không âm cho \(P(A)\ge0\). Đồng thời:

\[
P(A)=1-P(A^c)\le1,
\]

vì \(P(A^c)\ge0\). Do đó:

\[
\boxed{0\le P(A)\le1.}
\]

Nếu một phép tính cho xác suất bằng \(-0.1\) hoặc \(1.2\), đó là dấu hiệu giả định, dữ liệu hoặc thao tác tính toán không nhất quán với mô hình xác suất.

### 4.3. Tính đơn điệu

Nếu \(A\subseteq B\), viết B thành hợp rời nhau:

\[
B=A\cup(B\setminus A).
\]

Suy ra:

\[
P(B)=P(A)+P(B\setminus A)\ge P(A).
\]

Vậy:

\[
\boxed{A\subseteq B\Longrightarrow P(A)\le P(B).}
\]

Ý nghĩa: điều kiện rộng hơn không thể có xác suất nhỏ hơn điều kiện hẹp hơn. Ví dụ, “yêu cầu hết thời gian chờ” là một trường hợp của “yêu cầu thất bại”, nên xác suất hết thời gian chờ không vượt xác suất thất bại.

Nếu \(A\subseteq B\), lập luận trên còn cho:

\[
\boxed{P(B\setminus A)=P(B)-P(A).}
\]

Điều kiện bao hàm là cần thiết cho công thức hiệu này. Với hai biến cố bất kỳ, công thức đúng là:

\[
P(A\setminus B)=P(A)-P(A\cap B).
\]

## 5. Công thức cộng cho hai biến cố bất kỳ

Nếu A và B chồng lấn, cộng \(P(A)+P(B)\) sẽ đếm phần giao hai lần. Công thức chính xác là:

\[
\boxed{
P(A\cup B)=P(A)+P(B)-P(A\cap B).
}
\]

### 5.1. Chứng minh bằng phân hoạch

Viết:

\[
A\cup B=A\cup(B\setminus A),
\]

trong đó hai tập ở vế phải rời nhau. Mặt khác:

\[
B=(A\cap B)\cup(B\setminus A)
\]

cũng là một hợp rời nhau. Vì thế:

\[
P(A\cup B)=P(A)+P(B\setminus A)
\]

và:

\[
P(B\setminus A)=P(B)-P(A\cap B).
\]

Thay biểu thức thứ hai vào thứ nhất thu được công thức.

### 5.2. Ví dụ chọn một bản ghi yêu cầu

Một tập gồm 100 bản ghi được phân loại theo hai điều kiện:

- A: yêu cầu đã hết thời gian chờ.
- B: yêu cầu đã được thử lại.

Chọn đều một bản ghi trong tập này. Các nhóm kết quả là:

| | B: có thử lại | \(B^c\): không thử lại | Tổng |
|---|---:|---:|---:|
| A: hết thời gian chờ | 5 | 7 | 12 |
| \(A^c\): không hết thời gian chờ | 13 | 75 | 88 |
| Tổng | 18 | 82 | 100 |

Vì phép thử chọn đều một trong 100 bản ghi:

\[
P(A)=0.12,\qquad P(B)=0.18,\qquad P(A\cap B)=0.05.
\]

Do đó:

\[
P(A\cup B)=0.12+0.18-0.05=0.25.
\]

Ngoài ra:

\[
P(A\setminus B)=0.12-0.05=0.07,
\]

\[
P((A\cup B)^c)=1-0.25=0.75.
\]

Đây là xác suất của phép chọn ngẫu nhiên trong tập bản ghi đã cho. Để dùng các tỉ lệ này dự đoán yêu cầu tương lai, còn cần giả định về việc dữ liệu đại diện cho hệ thống tương lai như thế nào.

## 6. Bao hàm–loại trừ cho ba biến cố

Với ba biến cố bất kỳ:

\[
\begin{aligned}
P(A\cup B\cup C)
={}&P(A)+P(B)+P(C)\\
&-P(A\cap B)-P(A\cap C)-P(B\cap C)\\
&+P(A\cap B\cap C).
\end{aligned}
\]

Ta cộng xác suất từng biến cố, trừ các phần giao đôi vì chúng đã bị đếm trùng, rồi cộng lại phần giao ba.

Để hiểu số hạng cuối, xét một kết quả thuộc cả A, B, C:

- Nó được cộng 3 lần trong ba xác suất riêng.
- Nó bị trừ 3 lần trong ba giao đôi.
- Nếu dừng ở đó, đóng góp của nó bằng 0, dù nó phải được tính một lần trong hợp.
- Cộng giao ba thêm một lần khắc phục điều này.

Ví dụ:

\[
P(A)=0.4,\quad P(B)=0.3,\quad P(C)=0.2,
\]

\[
P(A\cap B)=0.1,\quad P(A\cap C)=0.05,
\quad P(B\cap C)=0.04,
\]

\[
P(A\cap B\cap C)=0.02.
\]

Khi đó:

\[
P(A\cup B\cup C)
=0.4+0.3+0.2-0.1-0.05-0.04+0.02
=0.73.
\]

Công thức vẫn đúng khi có biến cố bao hàm nhau hoặc khi một số phần giao bằng rỗng. Không cần giả định độc lập.

## 7. Các cận cơ bản khi chưa biết phần giao

Biết \(P(A)\) và \(P(B)\) thường chưa đủ để xác định chính xác \(P(A\cup B)\), vì chưa biết mức chồng lấn. Tuy nhiên, có thể đưa ra những cận luôn đúng.

### 7.1. Cận cho hợp

Vì \(A\subseteq A\cup B\) và \(B\subseteq A\cup B\):

\[
\max\{P(A),P(B)\}\le P(A\cup B).
\]

Từ công thức cộng và \(P(A\cap B)\ge0\):

\[
P(A\cup B)\le P(A)+P(B).
\]

Kết hợp với cận 1:

\[
\boxed{
\max\{P(A),P(B)\}
\le P(A\cup B)
\le\min\{1,P(A)+P(B)\}.
}
\]

### 7.2. Cận cho giao

Từ quan hệ bao hàm:

\[
P(A\cap B)\le\min\{P(A),P(B)\}.
\]

Mặt khác, vì \(P(A\cup B)\le1\), công thức cộng cho:

\[
P(A\cap B)\ge P(A)+P(B)-1.
\]

Do đó:

\[
\boxed{
\max\{0,P(A)+P(B)-1\}
\le P(A\cap B)
\le\min\{P(A),P(B)\}.
}
\]

Chẳng hạn, nếu \(P(A)=0.8\) và \(P(B)=0.6\), phần giao phải có xác suất ít nhất 0.4. Không thể đặt chúng rời nhau, vì như vậy xác suất hợp sẽ thành 1.4.

Các cận này là công cụ phát hiện dữ liệu hoặc giả định không thể đồng thời đúng.

## 8. Bất đẳng thức hợp: kiểm soát “ít nhất một lỗi”

Với các biến cố \(A_1,\ldots,A_n\) bất kỳ:

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
\le\sum_{i=1}^{n}P(A_i).
}
\]

Đây là **bất đẳng thức hợp**, thường gọi là *union bound*. Nếu tổng bên phải lớn hơn 1, có thể thay nó bằng 1 để có cận chặt hơn.

### 8.1. Vì sao không cần độc lập?

Đặt:

\[
B_1=A_1,
\qquad
B_i=A_i\setminus\bigcup_{j=1}^{i-1}A_j
\quad(i\ge2).
\]

Mỗi \(B_i\) giữ lại phần của \(A_i\) chưa xuất hiện ở các biến cố trước đó. Các \(B_i\) đôi một rời nhau, thỏa \(B_i\subseteq A_i\), và:

\[
\bigcup_{i=1}^{n}B_i=\bigcup_{i=1}^{n}A_i.
\]

Vì vậy:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)
=\sum_{i=1}^{n}P(B_i)
\le\sum_{i=1}^{n}P(A_i).
\]

Lập luận chỉ dùng phép toán tập hợp, tính cộng trên các tập rời nhau và tính đơn điệu. Dùng cùng cách tách tập cho một dãy vô hạn, ta còn có:

\[
P\left(\bigcup_{i=1}^{\infty}A_i\right)
\le\sum_{i=1}^{\infty}P(A_i).
\]

### 8.2. Ứng dụng trong kiểm tra hệ thống

Trong một lượt chạy có năm kiểm tra. Gọi \(E_i\) là biến cố kiểm tra thứ i báo động sai. Giả sử đã biết:

\[
P(E_i)\le0.002\qquad(i=1,\ldots,5).
\]

Khi đó:

\[
P(\text{có ít nhất một báo động sai})
=P\left(\bigcup_{i=1}^{5}E_i\right)
\le5\cdot0.002=0.01.
\]

Các kiểm tra có thể dùng chung dữ liệu hoặc có tương quan; cận trên vẫn đúng. Ta chỉ khẳng định xác suất không vượt quá 1%, chưa khẳng định nó bằng đúng 1%.

Tổng quát, nếu muốn giới hạn xác suất có bất kỳ lỗi nào bởi \(\delta\), một điều kiện đủ là giới hạn từng lỗi trong n trường hợp bởi \(\delta/n\). Điều kiện đủ này có thể bảo thủ khi các biến cố chồng lấn nhiều.

## 9. Tính liên tục của xác suất

Các phép hợp và giao vô hạn thường xuất hiện khi tăng dần thời gian theo dõi, kích thước dữ liệu hoặc số bước của một quy trình. Tiên đề cộng đếm được cho phép xử lý giới hạn của những dãy biến cố lồng nhau.

### 9.1. Liên tục từ dưới

Nếu:

\[
A_1\subseteq A_2\subseteq A_3\subseteq\cdots,
\]

thì:

\[
\boxed{
P\left(\bigcup_{n=1}^{\infty}A_n\right)
=\lim_{n\to\infty}P(A_n).
}
\]

Để chứng minh, tách thành các phần rời nhau:

\[
D_1=A_1,\qquad D_n=A_n\setminus A_{n-1}\quad(n\ge2).
\]

Ta có:

\[
A_n=\bigcup_{k=1}^{n}D_k,
\qquad
\bigcup_{n=1}^{\infty}A_n=
\bigcup_{k=1}^{\infty}D_k.
\]

Áp dụng cộng hữu hạn và cộng đếm được:

\[
P(A_n)=\sum_{k=1}^{n}P(D_k),
\]

\[
P\left(\bigcup_{n=1}^{\infty}A_n\right)
=\sum_{k=1}^{\infty}P(D_k)
=\lim_{n\to\infty}P(A_n).
\]

### 9.2. Liên tục từ trên

Nếu:

\[
B_1\supseteq B_2\supseteq B_3\supseteq\cdots,
\]

thì:

\[
\boxed{
P\left(\bigcap_{n=1}^{\infty}B_n\right)
=\lim_{n\to\infty}P(B_n).
}
\]

Chứng minh bằng cách lấy phần bù: các \(B_n^c\) tăng dần, rồi dùng liên tục từ dưới và:

\[
\left(\bigcap_n B_n\right)^c=\bigcup_n B_n^c.
\]

### 9.3. Ví dụ trên không gian đếm được

Cho:

\[
\Omega=\{1,2,3,\ldots\},
\qquad P(\{k\})=2^{-k}.
\]

Tổng các xác suất bằng 1. Đặt \(A_n=\{1,2,\ldots,n\}\), ta có:

\[
P(A_n)=\sum_{k=1}^{n}2^{-k}=1-2^{-n}.
\]

Vì \(A_n\) tăng dần đến \(\Omega\):

\[
P(\Omega)=\lim_{n\to\infty}(1-2^{-n})=1.
\]

Còn với \(B_n=\{n,n+1,n+2,\ldots\}\), các tập giảm dần và giao của chúng rỗng. Khi đó:

\[
P(B_n)=2^{1-n}\longrightarrow0=P(\varnothing).
\]

Mỗi \(B_n\) vẫn khác rỗng, nhưng giới hạn giao của toàn bộ dãy lại rỗng.

## 10. Mô hình hữu hạn và giả định đồng khả năng

Với \(\Omega=\{\omega_1,\ldots,\omega_m\}\), gán các trọng số:

\[
p_i\ge0,\qquad\sum_{i=1}^{m}p_i=1.
\]

Định nghĩa:

\[
P(A)=\sum_{\omega_i\in A}p_i.
\]

Cách gán này thỏa các tiên đề: các tổng không âm, tổng trên \(\Omega\) bằng 1, và các biến cố rời nhau không đếm chung kết quả nào.

Nếu bổ sung giả định mọi kết quả sơ cấp đồng khả năng, các \(p_i\) cùng bằng một số p. Do:

\[
mp=1,
\]

nên \(p=1/m\). Suy ra công thức cổ điển:

\[
\boxed{P(A)=\frac{|A|}{|\Omega|}.}
\]

Công thức này là hệ quả của tiên đề **cộng với giả định đồng khả năng trên không gian hữu hạn**. Nó không phải định nghĩa dùng được cho mọi mô hình xác suất.

Đặc biệt, không thể có phân bố đều trên \(\{1,2,3,\ldots\}\) với mọi điểm có cùng xác suất p:

- Nếu \(p=0\), cộng đếm được cho xác suất toàn không gian bằng 0, trái với chuẩn hóa.
- Nếu \(p>0\), lấy đủ nhiều điểm sẽ cho tổng xác suất lớn hơn 1, cũng mâu thuẫn.

Muốn mô hình hóa lựa chọn một số nguyên dương ngẫu nhiên, cần một phân bố không đều thích hợp, chẳng hạn phân bố trọng số \(2^{-k}\) ở ví dụ trước.

## 11. Những điều các tiên đề không tự động cho phép

### 11.1. Xác suất bằng 0 chưa chắc là tập rỗng

Ta đã chứng minh \(P(\varnothing)=0\), nhưng không được đảo chiều suy luận thành:

\[
P(A)=0\Longrightarrow A=\varnothing.
\]

Trong mô hình liên tục đều trên \([0,1]\), biến cố \(\{0.5\}\) khác rỗng nhưng có xác suất 0. Ngay cả mô hình hữu hạn cũng có thể chứa một kết quả được gán trọng số 0.

Tương tự, \(P(A)=1\) không bắt buộc \(A=\Omega\). Trên \([0,1]\) với phân bố đều, tập \((0,1]\) có xác suất 1 nhưng không chứa điểm 0. Xác suất 1 còn được diễn đạt là “gần như chắc chắn”; cần phân biệt với việc bao gồm mọi kết quả của mô hình.

### 11.2. Không cộng trực tiếp một họ không đếm được

Trong mô hình đều trên \([0,1]\), mỗi điểm riêng lẻ có xác suất 0 nhưng toàn khoảng có xác suất 1. Không có mâu thuẫn với tiên đề cộng đếm được, vì tập các điểm trong khoảng là không đếm được.

Không được thay một dãy đánh số bởi số nguyên bằng một họ không đếm được rồi áp dụng nguyên công thức cộng đếm được.

### 11.3. Không tự ý nhân xác suất của giao

Từ các tiên đề không thể suy ra:

\[
P(A\cap B)=P(A)P(B)
\]

cho mọi A, B. Đẳng thức này là điều kiện của tính độc lập đối với hai biến cố, cần được chứng minh hoặc đặt thành giả định mô hình.

Xung khắc cũng khác độc lập. Nếu hai biến cố xung khắc đều có xác suất dương thì \(P(A\cap B)=0\), trong khi \(P(A)P(B)>0\); do đó chúng không độc lập.

## 12. Bài tập tự kiểm tra

### Bài 1: Hợp, hiệu và phần bù

Cho \(P(A)=0.55\), \(P(B)=0.4\), \(P(A\cap B)=0.2\). Tính xác suất A hoặc B, A nhưng không B, và không biến cố nào xảy ra.

**Lời giải:**

\[
P(A\cup B)=0.55+0.4-0.2=0.75,
\]

\[
P(A\setminus B)=0.55-0.2=0.35,
\]

\[
P((A\cup B)^c)=1-0.75=0.25.
\]

### Bài 2: Kiểm tra tính nhất quán

Có thể đồng thời có \(P(A)=0.7\), \(P(B)=0.6\), \(P(A\cap B)=0.1\) không?

**Lời giải:** Không. Công thức cộng cho xác suất hợp bằng \(0.7+0.6-0.1=1.2\), vượt quá 1. Tương đương, phần giao phải ít nhất bằng \(0.7+0.6-1=0.3\).

### Bài 3: Bao hàm

Biết \(A\subseteq B\), \(P(A)=0.25\), \(P(B)=0.65\). Tính xác suất B xảy ra nhưng A không xảy ra.

**Lời giải:**

\[
P(B\setminus A)=P(B)-P(A)=0.4.
\]

### Bài 4: Cận cho nhiều lỗi

Một lượt thực hiện có 20 biến cố lỗi \(E_1,\ldots,E_{20}\), mỗi biến cố có xác suất không vượt quá 0.001. Không có thông tin về độc lập. Có thể khẳng định gì về xác suất có ít nhất một lỗi?

**Lời giải:**

\[
P\left(\bigcup_{i=1}^{20}E_i\right)
\le20\cdot0.001=0.02.
\]

Chỉ có cận trên 2%, chưa biết xác suất chính xác.

### Bài 5: Một phát biểu đảo chiều sai

Một người lập luận: “Biến cố rỗng có xác suất 0, nên nếu xác suất một biến cố bằng 0 thì biến cố đó phải rỗng.” Chỉ ra lỗi suy luận và một phản ví dụ.

**Lời giải:** Người đó đảo chiều một mệnh đề kéo theo mà chưa có căn cứ. Trong mô hình đều trên \([0,1]\), biến cố \(\{0.5\}\) không rỗng nhưng có xác suất 0.

### Bài 6: Tính liên tục từ dưới

Trong mô hình \(P(\{k\})=2^{-k}\) trên các số nguyên dương, đặt \(C_n=\{2,3,\ldots,n\}\) với \(n\ge2\). Tìm xác suất hợp của toàn bộ dãy.

**Lời giải:** Các \(C_n\) tăng dần đến \(\{2,3,\ldots\}\). Ta có:

\[
P(C_n)=\sum_{k=2}^{n}2^{-k}=\frac12-2^{-n}.
\]

Bởi liên tục từ dưới:

\[
P\left(\bigcup_{n=2}^{\infty}C_n\right)=\frac12.
\]

Kết quả cũng bằng \(1-P(\{1\})=1-1/2\), phù hợp với công thức phần bù.

## 13. Các điểm cần ghi nhớ

Ba tiên đề là không âm, chuẩn hóa và cộng đếm được trên các biến cố đôi một rời nhau. Từ đó suy ra xác suất biến cố rỗng bằng 0, mọi xác suất nằm trong \([0,1]\), xác suất tôn trọng quan hệ bao hàm và phần bù có xác suất bằng 1 trừ xác suất ban đầu.

Khi hợp các biến cố chồng lấn, phải xử lý phần giao. Khi không biết các phần giao, có thể dùng các cận như bất đẳng thức hợp để đưa ra bảo đảm vẫn đúng mà không cần giả định độc lập.

Cộng đếm được còn cho tính liên tục trên các dãy biến cố lồng nhau. Việc theo sát điều kiện của từng định lý — rời nhau, bao hàm, hữu hạn đồng khả năng hoặc lồng nhau — giúp biến phép tính xác suất thành một lập luận có thể kiểm tra, thay vì chỉ chọn công thức theo hình thức của đề bài.