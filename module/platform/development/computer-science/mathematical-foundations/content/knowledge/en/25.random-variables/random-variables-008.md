# Biến chỉ báo và cách biểu diễn số lượng sự kiện

Trong một lượt chạy, có bao nhiêu kiểm tra thất bại? Trong một bảng băm, có bao nhiêu cặp khóa va chạm? Một phép tìm kiếm thực hiện bao nhiêu lần so sánh? Những câu hỏi này có thể trông khác nhau, nhưng đều có thể được viết thành tổng các đại lượng chỉ nhận 0 hoặc 1.

**Biến chỉ báo** chuyển một điều kiện đúng/sai thành một số. Khi cộng các biến chỉ báo, ta có một cách biểu diễn chính xác số sự kiện xảy ra. Cách biểu diễn này đặc biệt hữu ích vì có thể tính kỳ vọng của tổng mà không cần các sự kiện độc lập.

## 1. Định nghĩa biến chỉ báo

Cho một biến cố A trong không gian mẫu \(\Omega\). Biến chỉ báo của A, ký hiệu \(\mathbf 1_A\) hoặc \(I_A\), là:

\[
\boxed{
\mathbf 1_A(\omega)=
\begin{cases}
1,&\omega\in A,\\
0,&\omega\notin A.
\end{cases}
}
\]

Với một kết quả sơ cấp \(\omega\), nó trả về 1 nếu A xảy ra và 0 nếu A không xảy ra.

Biến chỉ báo là một hàm của kết quả phép thử. Nó không phải một lần tung đồng xu bổ sung để quyết định A có xảy ra hay không; nó chỉ ghi lại trạng thái của A trong chính kết quả đang xét.

Ví dụ, gieo một xúc xắc và đặt \(A=\{2,4,6\}\). Khi đó:

| Kết quả \(\omega\) | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|
| \(\mathbf 1_A(\omega)\) | 0 | 1 | 0 | 1 | 0 | 1 |

Biến chỉ báo chỉ giữ thông tin “có chẵn hay không”, không giữ nguyên số chấm của xúc xắc.

### 1.1. Phân biệt biến cố, chỉ báo và xác suất

Ba đối tượng sau khác nhau:

- A là một tập kết quả, tức biến cố.
- \(\mathbf 1_A\) là một biến ngẫu nhiên nhận 0 hoặc 1.
- \(P(A)\) là một số cố định mô tả xác suất của A trong mô hình.

Nếu \(P(A)=0.3\), biến chỉ báo không nhận giá trị 0.3. Nó nhận 1 với xác suất 0.3 và nhận 0 với xác suất 0.7.

## 2. Phân phối của một biến chỉ báo

Đặt \(p=P(A)\). Vì \(\{\mathbf 1_A=1\}=A\) và \(\{\mathbf 1_A=0\}=A^c\):

\[
P(\mathbf 1_A=1)=p,
\qquad
P(\mathbf 1_A=0)=1-p.
\]

Đây là phân phối Bernoulli với tham số p. Các trường hợp p bằng 0 hoặc 1 cũng hợp lệ: biến chỉ báo khi đó bằng một hằng số với xác suất 1.

Nếu X là bất kỳ biến ngẫu nhiên chỉ nhận 0 và 1, nó có thể được viết thành chỉ báo của biến cố \(\{X=1\}\):

\[
X=\mathbf 1_{\{X=1\}}.
\]

Các ký hiệu như:

\[
\mathbf 1_{\{X>10\}},\qquad
\mathbf 1_{\{X=Y\}}
\]

cũng là biến chỉ báo. Phần trong ngoặc mô tả điều kiện được kiểm tra trên mỗi kết quả của phép thử.

## 3. Phép toán tập hợp trở thành phép toán số học

Với mọi kết quả \(\omega\), các chỉ báo thỏa những đồng nhất thức sau:

| Biến cố hoặc tính chất | Biểu diễn bằng chỉ báo |
|---|---|
| Phần bù A | \(\mathbf 1_{A^c}=1-\mathbf 1_A\) |
| Cả A và B | \(\mathbf 1_{A\cap B}=\mathbf 1_A\mathbf 1_B\) |
| A nhưng không B | \(\mathbf 1_{A\setminus B}=\mathbf 1_A(1-\mathbf 1_B)\) |
| A hoặc B | \(\mathbf 1_{A\cup B}=\mathbf 1_A+\mathbf 1_B-\mathbf 1_A\mathbf 1_B\) |
| Bình phương chỉ báo | \((\mathbf 1_A)^2=\mathbf 1_A\) |

Ví dụ, tích \(\mathbf 1_A\mathbf 1_B\) bằng 1 đúng khi cả hai thừa số đều bằng 1, tức A và B cùng xảy ra.

Các đẳng thức này đúng theo từng kết quả, không phải chỉ đúng sau khi lấy trung bình. Chúng cũng **không cần giả định độc lập**.

### 3.1. Hợp và giao của nhiều biến cố

\[
\boxed{
\mathbf 1_{\bigcap_{i=1}^{n}A_i}
=\prod_{i=1}^{n}\mathbf 1_{A_i}.
}
\]

Dùng phần bù:

\[
\boxed{
\mathbf 1_{\bigcup_{i=1}^{n}A_i}
=1-\prod_{i=1}^{n}(1-\mathbf 1_{A_i}).
}
\]

Tích bên phải bằng 1 khi không biến cố nào xảy ra, và bằng 0 khi có ít nhất một biến cố xảy ra. Vì thế, lấy 1 trừ tích cho đúng chỉ báo của hợp.

Không được nhầm đẳng thức chỉ báo này với công thức:

\[
P\left(\bigcup_i A_i\right)
=1-\prod_i(1-P(A_i)),
\]

vốn cần điều kiện độc lập thích hợp. Một tích các biến ngẫu nhiên và tích các kỳ vọng của chúng là hai đối tượng khác nhau.

## 4. Số sự kiện xảy ra là tổng các chỉ báo

Cho các biến cố \(A_1,\ldots,A_n\). Đặt:

\[
\boxed{N=\sum_{i=1}^{n}\mathbf 1_{A_i}.}
\]

Với mỗi kết quả \(\omega\), mỗi biến cố xảy ra đóng góp đúng 1, mỗi biến cố không xảy ra đóng góp 0. Do đó, \(N(\omega)\) đếm số biến cố trong danh sách đã xảy ra.

Ví dụ, năm phép kiểm tra có các biến cố lỗi \(A_1,\ldots,A_5\). Nếu một lượt chạy cho chỉ báo:

\[
(1,0,1,0,1),
\]

thì:

\[
N=1+0+1+0+1=3.
\]

Ba kiểm tra đã thất bại. Các biến cố lỗi có thể phụ thuộc nhau hoặc cùng xuất phát từ một nguyên nhân; biểu diễn tổng vẫn đúng.

### 4.1. Đếm số lần xảy ra khác với hỏi có xảy ra hay không

\[
N=\sum_i\mathbf 1_{A_i}
\]

có thể nhận các giá trị từ 0 đến n. Trong khi đó:

\[
\mathbf 1_{\bigcup_i A_i}=\mathbf 1_{\{N\ge1\}}
\]

chỉ nhận 0 hoặc 1.

Nếu có ba biến cố cùng xảy ra, tổng chỉ báo bằng 3, còn chỉ báo của hợp bằng 1. Không được thay hai đại lượng này cho nhau.

Chỉ khi các biến cố đôi một rời nhau, không thể có nhiều hơn một biến cố xảy ra, ta mới có:

\[
\sum_i\mathbf 1_{A_i}=\mathbf 1_{\bigcup_i A_i}.
\]

### 4.2. Biểu diễn các ngưỡng của số đếm

\[
\{N=0\}=\bigcap_{i=1}^{n}A_i^c,
\]

\[
\{N\ge1\}=\bigcup_{i=1}^{n}A_i,
\]

\[
\{N=n\}=\bigcap_{i=1}^{n}A_i.
\]

Biến cố “đúng k sự kiện xảy ra” là \(\{N=k\}\), còn “ít nhất k sự kiện” là \(\{N\ge k\}\). Viết qua N thường đơn giản hơn liệt kê tất cả các giao của những biến cố xảy ra và không xảy ra.

## 5. Chọn đúng đối tượng cần đếm

Tổng chỉ báo đếm các **chỉ số** được chọn. Nếu cùng một đối tượng được biểu diễn nhiều lần, nó có thể được đếm nhiều lần.

Ví dụ, mỗi tệp được chạy qua ba phép kiểm tra. Có hai câu hỏi khác nhau:

- Tổng số lượt kiểm tra thất bại.
- Số tệp có ít nhất một kiểm tra thất bại.

Gọi \(A_{f,j}\) là biến cố kiểm tra j của tệp f thất bại. Tổng lượt kiểm tra thất bại là:

\[
N_{\text{lượt}}=\sum_f\sum_{j=1}^{3}\mathbf 1_{A_{f,j}}.
\]

Số tệp bị ảnh hưởng là:

\[
N_{\text{tệp}}=
\sum_f\mathbf 1_{A_{f,1}\cup A_{f,2}\cup A_{f,3}}.
\]

Một tệp lỗi ở cả ba kiểm tra đóng góp 3 vào đại lượng thứ nhất, nhưng chỉ đóng góp 1 vào đại lượng thứ hai.

Trước khi viết tổng, hãy xác định một đơn vị đếm: một phép kiểm tra, một tệp, một cặp khóa hay một lần so sánh. Lựa chọn chỉ số phải khớp với đơn vị đó.

## 6. Kỳ vọng của một biến chỉ báo

Với biến rời rạc hữu hạn, kỳ vọng là trung bình có trọng số theo xác suất. Do chỉ báo nhận 0 và 1:

\[
\begin{aligned}
\mathbb E[\mathbf 1_A]
&=0\cdot P(A^c)+1\cdot P(A)\\
&=P(A).
\end{aligned}
\]

Vậy:

\[
\boxed{\mathbb E[\mathbf 1_A]=P(A).}
\]

Đây là cầu nối giữa một biến cố và một phép tính kỳ vọng.

Kỳ vọng không phải giá trị mà chỉ báo nhất thiết nhận trong một lần thử. Ví dụ, \(\mathbb E[\mathbf 1_A]=0.3\) mô tả trung bình theo mô hình, dù mỗi kết quả cụ thể chỉ cho 0 hoặc 1.

### 6.1. Tính tuyến tính của kỳ vọng

Với tổng hữu hạn các biến ngẫu nhiên có kỳ vọng hữu hạn:

\[
\mathbb E\left[\sum_{i=1}^{n}X_i\right]
=\sum_{i=1}^{n}\mathbb E[X_i].
\]

Điều này không đòi hỏi các \(X_i\) độc lập. Áp dụng cho tổng chỉ báo:

\[
\boxed{
\mathbb E[N]
=\sum_{i=1}^{n}P(A_i).
}
\]

Ta có thể biết số sự kiện kỳ vọng mà chưa cần tìm toàn bộ phân phối của N hoặc tính tất cả những phần giao giữa các biến cố.

Ví dụ, 20 kiểm tra có cùng xác suất thất bại 0.01 thì số kiểm tra thất bại kỳ vọng là:

\[
\mathbb E[N]=20\cdot0.01=0.2.
\]

Kết luận vẫn đúng khi các kiểm tra có phụ thuộc. Một lượt chạy không có “0.2 kiểm tra thất bại”; đó là một giá trị trung bình của đại lượng đếm.

## 7. Cùng kỳ vọng không có nghĩa là cùng phân phối

Cho hai biến cố A và B đều có xác suất \(1/2\). Đặt:

\[
N=\mathbf 1_A+\mathbf 1_B.
\]

Trong mọi trường hợp:

\[
\mathbb E[N]=\frac12+\frac12=1.
\]

Nhưng phân phối N phụ thuộc vào quan hệ giữa A và B:

| Quan hệ | \(P(N=0)\) | \(P(N=1)\) | \(P(N=2)\) |
|---|---:|---:|---:|
| \(A=B\) | 0.5 | 0 | 0.5 |
| \(B=A^c\) | 0 | 1 | 0 |
| A và B độc lập | 0.25 | 0.5 | 0.25 |

Cả ba hàng có cùng kỳ vọng bằng 1 nhưng hành vi khác nhau. Vì vậy:

- Biết tổng các xác suất riêng đủ để tính số đếm kỳ vọng.
- Muốn biết xác suất đúng k sự kiện xảy ra, thường cần thêm thông tin về phụ thuộc.

Nếu \(A_1,\ldots,A_n\) độc lập đồng thời và cùng có xác suất p, thì N có phân phối nhị thức:

\[
P(N=k)=\binom nk p^k(1-p)^{n-k},
\qquad k=0,1,\ldots,n,
\]

với \(0<p<1\); các trường hợp p bằng 0 hoặc 1 cho số đếm hằng. Đây là một điều kiện đủ để có công thức trên, không phải điều kiện cần để dùng tính tuyến tính của kỳ vọng.

## 8. Tổng có trọng số: từ số lượng sang tổng chi phí

Nếu mỗi sự kiện \(A_i\) tạo chi phí cố định \(w_i\), có thể viết:

\[
T=\sum_{i=1}^{n}w_i\mathbf 1_{A_i}.
\]

Khi các trọng số là những số cố định:

\[
\boxed{\mathbb E[T]=\sum_{i=1}^{n}w_iP(A_i).}
\]

Không cần độc lập giữa các biến cố.

Ví dụ, ba loại thao tác phát sinh thêm chi phí 2, 5, 10 đơn vị, với xác suất xảy ra lần lượt là 0.3, 0.1, 0.02. Nếu tổng chi phí thực sự bằng tổng chi phí các thao tác được kích hoạt:

\[
\mathbb E[T]=2\cdot0.3+5\cdot0.1+10\cdot0.02=1.3.
\]

Điều kiện về cách cộng chi phí là một phần của mô hình. Nếu hai thao tác xảy ra cùng nhau nhưng được giảm chi phí nhờ dùng chung tài nguyên, cần biểu diễn phần điều chỉnh đó thay vì mặc định chi phí cộng độc lập.

Nếu \(w_i\) cũng là biến ngẫu nhiên, không được tự thay \(\mathbb E[w_i\mathbf 1_{A_i}]\) bằng \(\mathbb E[w_i]P(A_i)\) khi chưa có điều kiện phù hợp.

## 9. Cận xác suất từ số đếm

Với N là số biến cố xảy ra:

\[
\mathbf 1_{\{N\ge1\}}\le N
\]

đúng ở mọi kết quả. Lấy kỳ vọng:

\[
P(N\ge1)\le\mathbb E[N].
\]

Thay biểu diễn tổng chỉ báo:

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
\le\sum_{i=1}^{n}P(A_i).
}
\]

Ta thu được bất đẳng thức hợp mà không cần độc lập.

Tổng quát, với số nguyên \(k\ge1\):

\[
k\mathbf 1_{\{N\ge k\}}\le N,
\]

nên:

\[
\boxed{P(N\ge k)\le\frac{\mathbb E[N]}{k}.}
\]

Có thể chặn thêm bởi 1 nếu vế phải lớn hơn 1.

Ví dụ, nếu số lỗi kỳ vọng là 0.2 thì:

\[
P(N\ge1)\le0.2,
\qquad P(N\ge2)\le0.1.
\]

Đây là các cận trên, không phải giá trị xác suất chính xác. Cùng một kỳ vọng có thể tương ứng nhiều phân phối số lỗi khác nhau.

## 10. Ví dụ thuật toán: số cặp khóa va chạm

Có n khóa phân biệt được băm vào m ô. Với mỗi cặp chỉ số \(i<j\), đặt:

\[
I_{ij}=\mathbf 1_{\{h(i)=h(j)\}}.
\]

Số cặp khóa va chạm là:

\[
\boxed{C=\sum_{1\le i<j\le n}I_{ij}.}
\]

Giả sử mô hình băm bảo đảm với mỗi cặp khóa:

\[
P(h(i)=h(j))=\frac1m.
\]

Điều kiện này, chẳng hạn, đúng khi vị trí băm của các khóa được chọn độc lập và đều trên m ô. Khi đó:

\[
\begin{aligned}
\mathbb E[C]
&=\sum_{i<j}\mathbb E[I_{ij}]\\
&=\sum_{i<j}\frac1m\\
&=\boxed{\frac{\binom n2}{m}}.
\end{aligned}
\]

Không cần chứng minh các biến \(I_{ij}\) độc lập với nhau để dùng bước tuyến tính. Ta chỉ cần xác suất va chạm của từng cặp.

Với \(n=20\), \(m=1000\):

\[
\mathbb E[C]=\frac{190}{1000}=0.19.
\]

Suy ra:

\[
P(\text{có ít nhất một cặp va chạm})\le0.19.
\]

Giá trị 0.19 là số cặp va chạm kỳ vọng và đồng thời cho một cận trên của xác suất có va chạm. Nó không tự động bằng xác suất có va chạm.

### 10.1. Đếm cặp khác với đếm khóa hoặc đếm ô

Nếu ba khóa cùng vào một ô, chúng tạo ra:

\[
\binom32=3
\]

cặp va chạm. Nhưng chỉ có một ô chứa va chạm và ba khóa nằm trong ô đó. Ba thống kê này khác nhau, nên cần chọn chỉ báo theo đúng đối tượng đếm.

Điều kiện vị trí băm đều cũng không suy ra chỉ từ việc có m ô. Nó phải là một giả định hoặc tính chất đã được chứng minh của mô hình đang dùng.

## 11. Biểu diễn một số đếm qua các ngưỡng

Nếu N chỉ nhận các giá trị nguyên từ 0 đến n, ta còn có đẳng thức:

\[
\boxed{N=\sum_{k=1}^{n}\mathbf 1_{\{N\ge k\}}.}
\]

Thật vậy, nếu \(N=r\), các điều kiện \(N\ge1,\ldots,N\ge r\) đúng, còn những điều kiện sau đó sai. Tổng có đúng r số hạng bằng 1.

Lấy kỳ vọng:

\[
\boxed{\mathbb E[N]=\sum_{k=1}^{n}P(N\ge k).}
\]

Đây là công thức tổng xác suất đuôi cho một biến đếm bị chặn. Nó hữu ích khi dễ tính xác suất một quy trình còn tiếp tục đến bước k hơn là xác suất nó dừng đúng ở bước k.

Với biến đếm không âm không bị chặn, biểu diễn mở rộng thành:

\[
N=\sum_{k=1}^{\infty}\mathbf 1_{\{N\ge k\}},
\qquad
\mathbb E[N]=\sum_{k=1}^{\infty}P(N\ge k).
\]

Đẳng thức kỳ vọng dùng tính hội tụ đơn điệu cho các tổng không âm và có thể nhận giá trị \(+\infty\). Không được mặc định mọi tổng vô hạn chỉ báo đều có kỳ vọng hữu hạn.

## 12. Ví dụ thuật toán: tìm kiếm tuyến tính

Một danh sách có n phần tử phân biệt và chắc chắn chứa phần tử cần tìm. Giả sử vị trí J của phần tử đó phân bố đều trên \(\{1,2,\ldots,n\}\). Thuật toán tìm kiếm từ đầu danh sách, dừng khi thấy mục tiêu.

Gọi T là số lần so sánh. Trong mô hình này \(T=J\). Đặt:

\[
I_k=\mathbf 1_{\{\text{thuật toán thực hiện phép so sánh thứ }k\}}.
\]

Phép so sánh thứ k được thực hiện khi mục tiêu chưa xuất hiện trước vị trí k, tức:

\[
I_k=\mathbf 1_{\{J\ge k\}}.
\]

Vì thế:

\[
T=\sum_{k=1}^{n}I_k.
\]

Có \(n-k+1\) vị trí khiến thuật toán phải thực hiện lần so sánh thứ k, nên:

\[
P(J\ge k)=\frac{n-k+1}{n}.
\]

Lấy kỳ vọng:

\[
\begin{aligned}
\mathbb E[T]
&=\sum_{k=1}^{n}\frac{n-k+1}{n}\\
&=\frac1n(1+2+\cdots+n)\\
&=\boxed{\frac{n+1}{2}}.
\end{aligned}
\]

Các chỉ báo trong bài này phụ thuộc mạnh: nếu phép so sánh thứ k+1 được thực hiện, phép so sánh thứ k cũng đã được thực hiện. Điều đó không cản trở phép tính kỳ vọng.

Kết quả dựa trên giả định mục tiêu chắc chắn có mặt và vị trí đều. Nếu có thể không tìm thấy mục tiêu hoặc phân bố vị trí không đều, các xác suất \(P(J\ge k)\) phải được thay bằng mô hình phù hợp. Trường hợp xấu nhất vẫn có n phép so sánh, còn kỳ vọng theo mô hình đã chọn là \((n+1)/2\).

## 13. Đếm các nhóm sự kiện cùng xảy ra

Một mở rộng hữu ích là đếm số cặp trong những sự kiện đã xảy ra. Với:

\[
N=\sum_{i=1}^{n}\mathbf 1_{A_i},
\]

ta có:

\[
\boxed{
\binom N2=
\sum_{1\le i<j\le n}\mathbf 1_{A_i}\mathbf 1_{A_j}.
}
\]

Nếu N bằng r thì đúng r biến cố xảy ra, và có \(\binom r2\) cặp chỉ số mà cả hai biến cố đều xảy ra. Mỗi tích bên phải chỉ báo cho một cặp như vậy.

Lấy kỳ vọng:

\[
\boxed{
\mathbb E\left[\binom N2\right]
=\sum_{i<j}P(A_i\cap A_j).
}
\]

Ở đây các giao đôi xuất hiện vì ta đang đếm những cặp cùng xảy ra. Chỉ khi có độc lập phù hợp mới được thay từng \(P(A_i\cap A_j)\) bằng \(P(A_i)P(A_j)\).

Cách lập luận này cho thấy vai trò của thông tin xác suất phụ thuộc vào đại lượng đang tính: kỳ vọng số sự kiện cần các xác suất riêng, còn kỳ vọng số cặp đồng thời cần các xác suất giao đôi.

## 14. Viết biểu diễn đếm trước khi triển khai

Trong chương trình, có thể chuyển một điều kiện thành đóng góp 1 hoặc 0:

```text
count = 0
với mỗi đối tượng i trong tập cần đếm:
    nếu điều kiện A_i đúng trên kết quả đang quan sát:
        count += 1
```

Biểu diễn toán học tương ứng là:

\[
\text{count}=\sum_i\mathbf 1_{A_i}.
\]

Các bước nên làm trước khi phân tích:

1. Chọn tập chỉ số sao cho mỗi đơn vị cần đếm có một chỉ số.
2. Viết rõ điều kiện khiến đơn vị đó đóng góp 1.
3. Kiểm tra đẳng thức đếm đúng trên một kết quả cụ thể.
4. Tính xác suất của từng điều kiện trong mô hình.
5. Dùng tuyến tính để tính kỳ vọng, rồi chỉ bổ sung giả định độc lập khi một phép tính khác cần đến.

Điều kiện phải được đánh giá trên cùng một kết quả hoặc cùng một lịch sử mà bài toán mô tả. Nếu mỗi lần kiểm tra lại tạo một phép thử ngẫu nhiên mới, ta đã thay đổi mô hình, không còn đơn thuần đọc lại các chỉ báo của một kết quả cố định.

## 15. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Viết \(\mathbf 1_A=P(A)\) | Chỉ báo là biến nhận 0 hoặc 1; xác suất là một số | Dùng \(\mathbb E[\mathbf 1_A]=P(A)\) |
| Đồng nhất tổng chỉ báo với chỉ báo của hợp | Tổng đếm mọi sự kiện xảy ra, hợp chỉ ghi có hay không | Dùng \(\mathbf 1_{\{N\ge1\}}\) khi cần câu hỏi tồn tại |
| Yêu cầu độc lập để cộng kỳ vọng | Tuyến tính không cần độc lập | Tính từng kỳ vọng riêng rồi cộng |
| Nhân xác suất vì chỉ báo giao là tích | Kỳ vọng của tích không luôn bằng tích kỳ vọng | Giữ \(P(A\cap B)\) nếu chưa có độc lập |
| Gọi kỳ vọng số sự kiện là xác suất có sự kiện | Hai đại lượng khác nhau | Dùng phân phối hoặc cận xác suất phù hợp |
| Chọn sai tập chỉ số | Có thể đếm trùng hoặc đếm nhầm đơn vị | Xác định rõ đang đếm lượt, đối tượng, cặp hay nhóm |
| Tự gán phân phối nhị thức cho mọi tổng chỉ báo | Tổng có thể gồm các biến phụ thuộc hoặc khác tham số | Kiểm tra giả định trước khi dùng công thức phân phối |
| Coi kỳ vọng phải là số nguyên | Trung bình của số đếm có thể không nguyên | Phân biệt một giá trị quan sát với trung bình theo mô hình |

## 16. Bài tập tự kiểm tra

### Bài 1: Đọc chỉ báo

Trong một kết quả cụ thể, A xảy ra, B không xảy ra. Tính \(\mathbf 1_A+\mathbf 1_B\), \(\mathbf 1_{A\cap B}\) và \(\mathbf 1_{A\cup B}\).

**Lời giải:** Các giá trị lần lượt là 1, 0, 1. Tổng chỉ báo và chỉ báo hợp bằng nhau trong kết quả này, nhưng không bằng nhau khi cả A và B cùng xảy ra.

### Bài 2: Kỳ vọng không cần độc lập

Có 100 yêu cầu. Với yêu cầu thứ i, biến cố thất bại có xác suất 0.03. Không có thông tin về quan hệ phụ thuộc giữa các yêu cầu. Tính số yêu cầu thất bại kỳ vọng.

**Lời giải:** Đặt \(N=\sum_{i=1}^{100}\mathbf 1_{A_i}\). Khi đó:

\[
\mathbb E[N]=100\cdot0.03=3.
\]

Không cần giả định độc lập, nhưng chưa đủ thông tin để kết luận xác suất đúng ba yêu cầu thất bại.

### Bài 3: Chi phí có trọng số

Hai biến cố A, B kích hoạt các chi phí cộng được là 4 và 7, với \(P(A)=0.2\), \(P(B)=0.1\). Tính chi phí kỳ vọng.

**Lời giải:**

\[
T=4\mathbf 1_A+7\mathbf 1_B,
\qquad\mathbb E[T]=4\cdot0.2+7\cdot0.1=1.5.
\]

Không cần biết \(P(A\cap B)\) vì tổng chi phí được mô tả đúng bằng biểu thức cộng này.

### Bài 4: Cận từ số lỗi kỳ vọng

Số lỗi N có kỳ vọng 0.4. Có thể khẳng định gì về xác suất ít nhất hai lỗi?

**Lời giải:**

\[
P(N\ge2)\le\frac{0.4}{2}=0.2.
\]

Đây là cận trên, không phải đẳng thức.

### Bài 5: Đếm va chạm

Có 10 khóa và 100 ô. Mỗi cặp khóa có xác suất va chạm \(1/100\). Tính số cặp va chạm kỳ vọng. Nếu ba khóa cùng vào một ô, chúng đóng góp bao nhiêu vào số đếm đó?

**Lời giải:**

\[
\mathbb E[C]=\frac{\binom{10}{2}}{100}=0.45.
\]

Ba khóa cùng ô đóng góp \(\binom32=3\) cặp, không phải một cặp.

### Bài 6: Chọn đúng đơn vị đếm

Có hai tệp, mỗi tệp được kiểm tra ba lần. Tệp thứ nhất lỗi ở cả ba lần; tệp thứ hai không lỗi. Tổng lượt kiểm tra lỗi và số tệp bị ảnh hưởng là bao nhiêu?

**Lời giải:** Tổng lượt kiểm tra lỗi là 3; số tệp bị ảnh hưởng là 1. Hai đại lượng cần hai hệ chỉ báo khác nhau như đã xây dựng ở phần chọn đối tượng đếm.

## 17. Các điểm cần ghi nhớ

Biến chỉ báo chuyển một biến cố thành đại lượng 0 hoặc 1. Các phép giao, hợp và phần bù có thể được viết thành những đồng nhất thức số học đúng theo từng kết quả, không cần độc lập.

Số sự kiện xảy ra là tổng các chỉ báo. Nhờ \(\mathbb E[\mathbf 1_A]=P(A)\) và tính tuyến tính, kỳ vọng số sự kiện bằng tổng các xác suất riêng ngay cả khi chúng phụ thuộc nhau. Phân phối đầy đủ của số đếm thường đòi hỏi thêm thông tin.

Hiệu quả của phương pháp đến từ việc chọn đúng đơn vị đếm và viết một chỉ báo cho từng đơn vị. Cách làm đó biến các bài toán về lỗi, chi phí, va chạm và số bước thuật toán thành những tổng có cấu trúc rõ ràng, thuận tiện cho cả chứng minh và phân tích.