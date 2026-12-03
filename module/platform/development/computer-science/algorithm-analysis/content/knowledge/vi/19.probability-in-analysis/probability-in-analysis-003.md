# Kỳ vọng và tính tuyến tính không đòi hỏi độc lập

Khi phân tích một thuật toán ngẫu nhiên hoặc một thuật toán chạy trên đầu vào ngẫu nhiên, ta thường cần tính **kỳ vọng của tổng chi phí**. Tổng chi phí có thể gồm số phép so sánh, số lần đổi chỗ, số va chạm, số phần tử được truy cập hoặc số bước thực hiện.

Một lỗi phổ biến là cho rằng các biến ngẫu nhiên phải độc lập thì mới được cộng kỳ vọng. Điều đó không đúng. Với một số hữu hạn các biến ngẫu nhiên có kỳ vọng hữu hạn, tính tuyến tính của kỳ vọng luôn đúng:

\[
\boxed{\mathbb{E}\left[\sum_{i=1}^{n}X_i\right]
=\sum_{i=1}^{n}\mathbb{E}[X_i]}
\]

Công thức này đúng ngay cả khi các biến phụ thuộc hoàn toàn, tương quan dương hoặc tương quan âm. Độc lập có thể giúp tính xác suất của một biến hoặc tính phương sai, nhưng không phải điều kiện để tách kỳ vọng của một tổng hữu hạn.

Bài học này xây dựng công thức từ định nghĩa, dùng biến chỉ báo để đếm sự kiện, rồi áp dụng vào nghịch thế của hoán vị ngẫu nhiên, số phép so sánh của Quicksort ngẫu nhiên và số bucket được lấp đầy. Cuối cùng, ta phân biệt kỳ vọng với phương sai và chỉ rõ những trường hợp mà giả định độc lập thực sự có vai trò.

## 1. Kỳ vọng của một biến ngẫu nhiên

Biến ngẫu nhiên \(X\) gán một giá trị số cho mỗi kết quả có thể xảy ra của một phép thử ngẫu nhiên. Nếu \(X\) nhận các giá trị rời rạc \(x\) với xác suất \(P(X=x)\), kỳ vọng là:

\[
\mathbb{E}[X]=\sum_x xP(X=x)
\]

Kỳ vọng là giá trị trung bình theo xác suất khi lặp lại phép thử nhiều lần trong cùng điều kiện. Nó không nhất thiết là một giá trị mà biến ngẫu nhiên có thể nhận được trong một lần chạy.

Ví dụ, tung một đồng xu cân bằng và đặt:

\[
X=
\begin{cases}
1,&\text{nếu xuất hiện mặt ngửa}\\
0,&\text{nếu xuất hiện mặt sấp}
\end{cases}
\]

Khi đó:

\[
\mathbb{E}[X]=1\cdot\frac12+0\cdot\frac12=\frac12
\]

Trong phân tích thuật toán, \(X\) có thể là số phép so sánh của một lần chạy, số lần một phần tử được chọn làm pivot, hoặc chỉ báo cho biết một cặp phần tử có được so sánh hay không.

## 2. Tính tuyến tính của kỳ vọng

Với hai biến ngẫu nhiên \(X,Y\) có kỳ vọng hữu hạn, ta có:

\[
\mathbb{E}[X+Y]=\mathbb{E}[X]+\mathbb{E}[Y]
\]

Với một hằng số \(c\):

\[
\mathbb{E}[cX]=c\mathbb{E}[X]
\]

Kết hợp hai tính chất và mở rộng cho \(n\) biến:

\[
\boxed{
\mathbb{E}\left[\sum_{i=1}^{n}a_iX_i\right]
=\sum_{i=1}^{n}a_i\mathbb{E}[X_i]
}
\]

trong đó \(a_i\) là các hằng số.

Điều kiện cần cho công thức hữu hạn là các biến có kỳ vọng tồn tại hữu hạn (chẳng hạn \(\mathbb{E}[|X_i|]<\infty\)). **Không cần giả định các biến độc lập hoặc độc lập từng đôi một.**

### Chứng minh trực tiếp

Với hai biến rời rạc \(X,Y\), gọi \(p(x,y)=P(X=x,Y=y)\) là phân phối chung. Ta có:

\[
\begin{aligned}
\mathbb{E}[X+Y]
&=\sum_x\sum_y(x+y)p(x,y)\\
&=\sum_x\sum_y xp(x,y)
 +\sum_x\sum_y yp(x,y)\\
&=\sum_x xP(X=x)+\sum_y yP(Y=y)\\
&=\mathbb{E}[X]+\mathbb{E}[Y]
\end{aligned}
\]

Ở bước tách tổng, ta chỉ dùng tính phân phối của phép cộng và định nghĩa phân phối biên. Không có bước nào yêu cầu:

\[
P(X=x,Y=y)=P(X=x)P(Y=y)
\]

Đẳng thức cuối mới là điều kiện độc lập. Vì thế, tính tuyến tính vẫn đúng khi phân phối chung không thể tách thành tích hai phân phối biên.

Với nhiều biến, áp dụng tính chất hai biến lặp lại hoặc dùng cùng cách khai triển.

## 3. Ví dụ phụ thuộc hoàn toàn nhưng kỳ vọng vẫn cộng được

Tung một đồng xu cân bằng và đặt:

\[
X_1=
\begin{cases}
1,&\text{nếu ngửa}\\
0,&\text{nếu sấp}
\end{cases}
\qquad
X_2=X_1
\]

Hai biến giống hệt nhau, nên phụ thuộc hoàn toàn. Nếu \(X_1=1\), \(X_2\) cũng chắc chắn bằng 1; nếu \(X_1=0\), \(X_2\) cũng bằng 0.

Ta có:

\[
\mathbb{E}[X_1]=\mathbb{E}[X_2]=\frac12
\]

Do tính tuyến tính:

\[
\mathbb{E}[X_1+X_2]
=\frac12+\frac12=1
\]

Thực tế, tổng \(X_1+X_2\) chỉ nhận hai giá trị 0 và 2, mỗi giá trị với xác suất \(1/2\), nên kỳ vọng đúng bằng 1.

Một ví dụ phụ thuộc theo hướng ngược lại là đặt \(X_2=1-X_1\). Khi đó \(X_1+X_2=1\) trong mọi kết quả, nhưng:

\[
\mathbb{E}[X_1+X_2]
=\frac12+\frac12=1
\]

Cả tương quan dương hoàn hảo và tương quan âm hoàn hảo đều không làm mất tính tuyến tính của kỳ vọng.

## 4. Biến chỉ báo: công cụ đếm sự kiện

Biến chỉ báo (*indicator random variable*) của một sự kiện \(A\) là:

\[
\mathbf{1}_A=
\begin{cases}
1,&\text{nếu }A\text{ xảy ra}\\
0,&\text{nếu }A\text{ không xảy ra}
\end{cases}
\]

Kỳ vọng của biến chỉ báo rất đơn giản:

\[
\begin{aligned}
\mathbb{E}[\mathbf{1}_A]
&=1\cdot P(A)+0\cdot P(\overline A)\\
&=\boxed{P(A)}
\end{aligned}
\]

Vì vậy, nếu số lượng sự kiện xảy ra là \(X\), ta có thể viết:

\[
X=\sum_{i=1}^{n}\mathbf{1}_{A_i}
\]

và suy ra:

\[
\boxed{\mathbb{E}[X]=\sum_{i=1}^{n}P(A_i)}
\]

Công thức này rất hữu ích trong phân tích thuật toán: thay vì tìm trực tiếp phân phối của tổng số thao tác, ta chia tổng thành các sự kiện đơn giản, tính xác suất của từng sự kiện rồi cộng lại.

Các biến chỉ báo thường phụ thuộc nhau. Tuy nhiên, tính tuyến tính vẫn cho phép cộng xác suất để tìm số sự kiện kỳ vọng.

## 5. Ví dụ: số mặt ngửa khi tung nhiều đồng xu

Tung \(n\) đồng xu cân bằng. Gọi \(A_i\) là sự kiện đồng xu thứ \(i\) xuất hiện mặt ngửa và đặt:

\[
X_i=\mathbf{1}_{A_i}
\]

Tổng số mặt ngửa là:

\[
H=\sum_{i=1}^{n}X_i
\]

Mỗi đồng xu có xác suất ngửa \(1/2\), nên:

\[
\mathbb{E}[X_i]=\frac12
\]

Do tính tuyến tính:

\[
\boxed{\mathbb{E}[H]=\frac n2}
\]

Trong ví dụ này, nếu các đồng xu được tung độc lập thì các biến chỉ báo cũng độc lập. Nhưng giả định đó không cần thiết để tính kỳ vọng tổng. Nếu cơ chế tung tạo ra các kết quả phụ thuộc nhưng mỗi đồng xu vẫn có xác suất ngửa \(1/2\), kỳ vọng số mặt ngửa vẫn là \(n/2\).

Ví dụ, với hai đồng xu luôn cho cùng mặt, số mặt ngửa chỉ là 0 hoặc 2; kỳ vọng vẫn bằng 1. Với hai đồng xu luôn trái mặt nhau, tổng số mặt ngửa luôn bằng 1; kỳ vọng cũng bằng 1.

## 6. Ví dụ thuật toán: kỳ vọng số nghịch thế trong hoán vị ngẫu nhiên

Một nghịch thế (*inversion*) trong dãy \(A[1\ldots n]\) là một cặp chỉ số \(i<j\) nhưng \(A[i]>A[j]\). Số nghịch thế cho biết mức độ đảo thứ tự của dãy.

Giả sử đầu vào là một hoán vị ngẫu nhiên đều của \(n\) khóa phân biệt \(1,2,\ldots,n\). Đặt:

\[
I_{ij}=
\begin{cases}
1,&\text{nếu khóa }j\text{ đứng trước khóa }i\\
0,&\text{nếu không}
\end{cases}
\qquad (i<j)
\]

Mỗi cặp khóa \(i,j\) có hai thứ tự tương đối khả dĩ: \(i\) trước \(j\), hoặc \(j\) trước \(i\). Do hoán vị phân bố đều:

\[
P(I_{ij}=1)=\frac12
\]

nên:

\[
\mathbb{E}[I_{ij}]=\frac12
\]

Tổng số nghịch thế là:

\[
I=\sum_{1\leq i<j\leq n}I_{ij}
\]

Có \(\binom n2\) cặp chỉ số, do đó:

\[
\begin{aligned}
\mathbb{E}[I]
&=\sum_{1\leq i<j\leq n}\mathbb{E}[I_{ij}]\\
&=\binom n2\cdot\frac12\\
&=\boxed{\frac{n(n-1)}4}
\end{aligned}
\]

Các biến chỉ báo nghịch thế không độc lập nói chung. Chẳng hạn, với ba khóa \(1,2,3\), sự kiện \(I_{12}=1\) và \(I_{23}=1\) đồng thời xảy ra khi thứ tự tương đối là \(3,2,1\), có xác suất \(1/6\), trong khi tích hai xác suất biên là \(1/4\). Dù vậy, ta vẫn cộng được kỳ vọng của các biến chỉ báo.

### Liên hệ với Insertion Sort

Insertion Sort dịch một phần tử sang trái qua các phần tử lớn hơn nó. Mỗi lần dịch xử lý đúng một nghịch thế, nên tổng số lần dịch bằng số nghịch thế \(I\).

Với cách cài đặt chuẩn, số phép so sánh và số phép dịch có thể được chặn bởi \(O(n+I)\), và số phép dịch chính xác là \(I\). Trên hoán vị ngẫu nhiên đều:

\[
\mathbb{E}[I]=\Theta(n^2)
\]

Vì thế, số phép dịch kỳ vọng là \(\Theta(n^2)\); thời gian chạy kỳ vọng của Insertion Sort cũng là \(\Theta(n^2)\). Kết quả này được suy ra bằng cách tính xác suất từng cặp tạo nghịch thế rồi cộng, không cần giả định các biến nghịch thế độc lập.

## 7. Ví dụ thuật toán: số phép so sánh kỳ vọng của Quicksort ngẫu nhiên

Xét Quicksort chọn pivot ngẫu nhiên đều trong đoạn đang xử lý, với \(n\) khóa phân biệt. Sắp các khóa theo thứ tự hạng:

\[
z_1<z_2<\cdots<z_n
\]

Đặt biến chỉ báo:

\[
X_{ij}=
\begin{cases}
1,&\text{nếu Quicksort so sánh }z_i\text{ với }z_j\\
0,&\text{nếu không}
\end{cases}
\qquad (i<j)
\]

Tổng số phép so sánh khóa là:

\[
C=\sum_{1\leq i<j\leq n}X_{ij}
\]

### Xác suất một cặp được so sánh

Hai khóa \(z_i,z_j\) chỉ được so sánh nếu một trong hai trở thành pivot trước khi có một pivot nằm giữa chúng theo thứ tự hạng.

Xét tập các khóa:

\[
\{z_i,z_{i+1},\ldots,z_j\}
\]

Khóa đầu tiên trong tập này được chọn làm pivot có xác suất như nhau đối với từng khóa. Nếu khóa đầu tiên là \(z_i\) hoặc \(z_j\), hai khóa ở hai đầu được so sánh với nhau. Nếu khóa đầu tiên là một khóa ở giữa, quá trình phân hoạch tách \(z_i\) và \(z_j\) vào hai bài toán con khác nhau; sau đó chúng không còn được so sánh trực tiếp.

Có \(j-i+1\) khóa trong tập và hai lựa chọn ở hai đầu, do đó:

\[
\boxed{P(X_{ij}=1)=\frac{2}{j-i+1}}
\]

Suy ra:

\[
\mathbb{E}[X_{ij}]=\frac{2}{j-i+1}
\]

### Cộng kỳ vọng của mọi cặp

Theo tính tuyến tính:

\[
\begin{aligned}
\mathbb{E}[C]
&=\sum_{1\leq i<j\leq n}\mathbb{E}[X_{ij}]\\
&=\sum_{1\leq i<j\leq n}\frac{2}{j-i+1}
\end{aligned}
\]

Với khoảng cách \(d=j-i\), có \(n-d\) cặp có khoảng cách đó. Vì vậy:

\[
\begin{aligned}
\mathbb{E}[C]
&=2\sum_{d=1}^{n-1}\frac{n-d}{d+1}\\
&=2\left((n+1)H_n-2n\right)
\end{aligned}
\]

Trong đó:

\[
H_n=\sum_{k=1}^{n}\frac1k
=\Theta(\log n)
\]

Do đó:

\[
\boxed{\mathbb{E}[C]=\Theta(n\log n)}
\]

Các biến chỉ báo so sánh chia sẻ cùng quá trình chọn pivot và không cần độc lập. Ta chỉ cần xác suất biên của từng cặp rồi cộng chúng.

Kết quả này mô tả số phép so sánh kỳ vọng khi pivot được chọn ngẫu nhiên đều. Nó không nói rằng mọi lần chạy đều có \(O(n\log n)\) phép so sánh; trường hợp xấu nhất của Quicksort vẫn có thể là \(\Theta(n^2)\).

## 8. Ví dụ: số bucket được sử dụng khi băm ngẫu nhiên

Có \(n\) khóa được đưa độc lập và đều vào \(m\) bucket. Gọi \(Y_j\) là biến chỉ báo bucket \(j\) có ít nhất một khóa:

\[
Y_j=
\begin{cases}
1,&\text{nếu bucket }j\text{ không rỗng}\\
0,&\text{nếu bucket }j\text{ rỗng}
\end{cases}
\]

Số bucket có dữ liệu là:

\[
B=\sum_{j=1}^{m}Y_j
\]

Một bucket cụ thể rỗng khi cả \(n\) khóa đều rơi vào \(m-1\) bucket còn lại. Vì mỗi khóa chọn độc lập và xác suất tránh bucket \(j\) là \(1-1/m\):

\[
P(Y_j=0)=\left(1-\frac1m\right)^n
\]

Do đó:

\[
\mathbb{E}[Y_j]
=1-\left(1-\frac1m\right)^n
\]

Cộng trên \(m\) bucket:

\[
\boxed{
\mathbb{E}[B]
=m\left(1-\left(1-\frac1m\right)^n\right)
}
\]

Các biến chỉ báo \(Y_j\) không độc lập: nếu một bucket nhận nhiều khóa, các bucket khác có ít cơ hội nhận khóa hơn trong số lần gieo còn lại. Nhưng tính tuyến tính vẫn cho công thức kỳ vọng tổng số bucket có dữ liệu.

### Một số trường hợp đáng chú ý

Nếu \(n=m\) và \(m\) lớn:

\[
\mathbb{E}[B]
=m\left(1-\left(1-\frac1m\right)^m\right)
\approx m(1-e^{-1})
\]

Tức khoảng 63,2% bucket được sử dụng theo kỳ vọng.

Nếu \(n\ll m\), dùng khai triển gần đúng:

\[
\mathbb{E}[B]\approx n
\]

vì phần lớn khóa có xu hướng rơi vào bucket khác nhau. Nếu \(n\gg m\), số bucket có dữ liệu tiến gần \(m\).

## 9. Kỳ vọng có điều kiện và các bước phụ thuộc theo lịch sử

Trong thuật toán ngẫu nhiên, xác suất ở bước sau có thể phụ thuộc trạng thái đã hình thành từ các bước trước. Điều này không làm mất tính tuyến tính của kỳ vọng, nhưng có thể khiến việc tính xác suất biên trực tiếp khó hơn.

Một công cụ hữu ích là kỳ vọng có điều kiện. Với sự kiện \(A\), ta xét:

\[
\mathbb{E}[X\mid A]
\]

Định luật kỳ vọng toàn phần cho biết:

\[
\mathbb{E}[X]
=\mathbb{E}[X\mid A]P(A)
+\mathbb{E}[X\mid\overline A]P(\overline A)
\]

Với một biến trạng thái hoặc lịch sử ngẫu nhiên \(H\), dạng tổng quát là:

\[
\mathbb{E}[X]=\mathbb{E}[\mathbb{E}[X\mid H]]
\]

Công thức này giúp phân tích từng nhánh của thuật toán rồi lấy trung bình theo xác suất nhánh. Không cần các bước của thuật toán độc lập.

### Ví dụ một thuật toán có hai giai đoạn

Giả sử giai đoạn 1 tốn chi phí \(A\). Sau đó, trạng thái \(H\) quyết định giai đoạn 2 tốn \(B_H\). Tổng chi phí là:

\[
T=A+B_H
\]

Ta có:

\[
\mathbb{E}[T]=\mathbb{E}[A]+\mathbb{E}[B_H]
\]

Nếu chi phí giai đoạn 2 phụ thuộc hoàn toàn vào kết quả giai đoạn 1, công thức vẫn đúng. Để tính \(\mathbb{E}[B_H]\), ta có thể phân hoạch theo các trạng thái \(H\) và dùng kỳ vọng có điều kiện.

## 10. Kỳ vọng của thời gian chạy thuật toán

Gọi \(T\) là thời gian chạy của thuật toán. Trước khi viết \(\mathbb{E}[T]\), cần xác định nguồn ngẫu nhiên:

- **Đầu vào ngẫu nhiên:** thuật toán có thể xác định, nhưng đầu vào được lấy theo một phân phối.
- **Thuật toán ngẫu nhiên:** đầu vào được cố định, nhưng thuật toán dùng bit ngẫu nhiên như chọn pivot.
- **Cả hai đều ngẫu nhiên:** kỳ vọng lấy trên phân phối chung của đầu vào và các lựa chọn ngẫu nhiên.

Với một đầu vào cố định \(x\), thời gian kỳ vọng của thuật toán ngẫu nhiên là:

\[
\mathbb{E}_{R}[T(x,R)]
\]

trong đó \(R\) là các bit hoặc lựa chọn ngẫu nhiên của thuật toán.

Nếu đầu vào \(X\) cũng ngẫu nhiên:

\[
\mathbb{E}_{X,R}[T(X,R)]
\]

Cần nêu rõ kỳ vọng đang lấy theo yếu tố nào. Một kết quả expected-case theo đầu vào ngẫu nhiên không tự động là bảo đảm expected-time cho mọi đầu vào cố định của một thuật toán ngẫu nhiên.

### Biểu diễn thời gian chạy bằng biến chỉ báo

Giả sử thuật toán thực hiện một tập thao tác có thể đánh chỉ số \(1,\ldots,N\). Đặt:

\[
Z_i=
\begin{cases}
1,&\text{nếu thao tác }i\text{ được thực hiện}\\
0,&\text{nếu không}
\end{cases}
\]

Nếu mỗi thao tác có chi phí đơn vị, tổng số thao tác là:

\[
T=\sum_{i=1}^{N}Z_i
\]

Do đó:

\[
\mathbb{E}[T]=\sum_{i=1}^{N}P(Z_i=1)
\]

Nếu thao tác \(i\) có chi phí cố định \(c_i\), thì:

\[
T=\sum_{i=1}^{N}c_iZ_i
\quad\Longrightarrow\quad
\mathbb{E}[T]=\sum_{i=1}^{N}c_iP(Z_i=1)
\]

Nếu chi phí mỗi thao tác cũng ngẫu nhiên, ta có thể định nghĩa biến ngẫu nhiên chi phí \(C_i\) và viết \(T=\sum_i C_i\), miễn các kỳ vọng tồn tại.

Trong thuật toán có số bước không cố định hoặc không bị chặn bởi một \(N\) cố định, cần xử lý tổng vô hạn hoặc biến chỉ báo theo thời điểm; khi đó phải kiểm tra điều kiện hội tụ.

## 11. Độc lập có vai trò gì?

Độc lập vẫn là một giả định quan trọng trong xác suất, nhưng nó phục vụ các phép tính khác.

Nếu \(X,Y\) độc lập và các kỳ vọng thích hợp tồn tại, ta có:

\[
\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y]
\]

Nếu không độc lập, công thức này nói chung không đúng.

Ví dụ, tung đồng xu cân bằng và đặt \(X=Y=\mathbf{1}_{\text{ngửa}}\). Khi đó:

\[
\mathbb{E}[XY]=\mathbb{E}[X]=\frac12
\]

nhưng:

\[
\mathbb{E}[X]\mathbb{E}[Y]=\frac14
\]

Hai vế khác nhau vì \(X,Y\) phụ thuộc hoàn toàn.

Độc lập cũng giúp tính phân phối của tổng, phương sai, xác suất đồng thời và các cận tập trung. Nhưng để tính kỳ vọng của tổng, chỉ cần tính kỳ vọng riêng của từng số hạng.

## 12. Phương sai của tổng cần xét hiệp phương sai

Phương sai đo mức độ phân tán quanh kỳ vọng:

\[
\operatorname{Var}(X)
=\mathbb{E}[(X-\mathbb{E}[X])^2]
\]

Với hai biến:

\[
\boxed{
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y)
}
\]

Trong đó:

\[
\operatorname{Cov}(X,Y)
=\mathbb{E}[XY]-\mathbb{E}[X]\mathbb{E}[Y]
\]

Nếu \(X,Y\) độc lập thì hiệp phương sai bằng 0, và phương sai của tổng bằng tổng phương sai. Nếu không độc lập, phải giữ số hạng hiệp phương sai.

Với \(n\) biến:

\[
\operatorname{Var}\left(\sum_{i=1}^{n}X_i\right)
=\sum_{i=1}^{n}\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\]

### Ví dụ so sánh

Nếu \(X_1=X_2=B\), với \(B\) là biến Bernoulli có xác suất 1/2:

\[
\operatorname{Var}(X_1)=\operatorname{Var}(X_2)=\frac14
\]

Nhưng \(X_1+X_2=2B\), nên:

\[
\operatorname{Var}(X_1+X_2)=4\cdot\frac14=1
\]

Nếu hai biến Bernoulli độc lập, mỗi biến vẫn có phương sai \(1/4\), nhưng phương sai tổng là \(1/2\). Kỳ vọng tổng trong cả hai trường hợp đều là 1; phương sai khác nhau do quan hệ phụ thuộc.

Vì vậy, không được lấy quy tắc cộng kỳ vọng rồi áp dụng nhầm cho phương sai.

## 13. Tổng hữu hạn và tổng vô hạn

Trong phân tích thuật toán, số trạng thái hoặc số cặp thường hữu hạn, nên công thức tuyến tính hữu hạn là đủ. Nhưng một số thuật toán có thể chạy trong số bước không bị chặn trước, hoặc ta muốn cộng kỳ vọng trên vô hạn thời điểm.

Với các biến ngẫu nhiên không âm \(X_1,X_2,\ldots\), định lý hội tụ đơn điệu/Tonelli cho phép:

\[
\mathbb{E}\left[\sum_{i=1}^{\infty}X_i\right]
=\sum_{i=1}^{\infty}\mathbb{E}[X_i]
\]

Hai vế có thể bằng \(+\infty\). Điều kiện không âm là quan trọng trong cách dùng trực tiếp này.

Với các biến có thể nhận giá trị âm, cần điều kiện hội tụ phù hợp. Một điều kiện đủ thường dùng là:

\[
\sum_{i=1}^{\infty}\mathbb{E}[|X_i|]<\infty
\]

Khi đó có thể đổi thứ tự tổng và kỳ vọng một cách an toàn.

Không nên áp dụng công thức tổng vô hạn cho chuỗi tùy ý chỉ vì công thức đúng với mọi tổng hữu hạn. Cần kiểm tra tính không âm hoặc điều kiện khả tích tuyệt đối.

## 14. Quy trình dùng tính tuyến tính trong phân tích thuật toán

Khi cần tính kỳ vọng của một đại lượng tổng hợp, có thể làm theo quy trình:

1. Xác định chính xác đại lượng cần tính, chẳng hạn số phép so sánh hoặc số bucket có dữ liệu.
2. Viết đại lượng đó thành tổng các biến thành phần.
3. Nếu thành phần biểu diễn một sự kiện, dùng biến chỉ báo 0/1.
4. Tính xác suất của từng sự kiện; không cần chứng minh các sự kiện độc lập.
5. Dùng tính tuyến tính để cộng kỳ vọng.
6. Rút gọn tổng bằng cách nhóm theo khoảng cách, kích thước hoặc lớp trạng thái.
7. Dùng tổng điều hòa, cấp số nhân hoặc công thức tổng phù hợp để suy ra bậc tiệm cận.
8. Nêu rõ nguồn ngẫu nhiên: đầu vào, thuật toán hay cả hai.
9. Nếu cần phương sai hoặc xác suất tập trung, tính thêm hiệp phương sai hoặc chứng minh độc lập thích hợp.
10. Nếu tổng có vô hạn số hạng, kiểm tra điều kiện hội tụ trước khi đổi thứ tự tổng và kỳ vọng.

Một mẫu trình bày ngắn:

\[
X=\sum_{i=1}^{N}\mathbf{1}_{A_i}
\]

\[
\mathbb{E}[X]
=\sum_{i=1}^{N}\mathbb{E}[\mathbf{1}_{A_i}]
=\sum_{i=1}^{N}P(A_i)
\]

Bước quyết định là xác định đúng các sự kiện \(A_i\) và tính xác suất biên của chúng. Không cần giả định độc lập giữa các \(A_i\).

## 15. Những lỗi thường gặp

**Cho rằng phải độc lập mới cộng được kỳ vọng.** Tính tuyến tính của kỳ vọng cho tổng hữu hạn không cần độc lập.

**Nhầm xác suất đồng thời với tích xác suất.** Chỉ khi có độc lập mới được thay \(P(A\cap B)\) bằng \(P(A)P(B)\).

**Tính kỳ vọng của tổng bằng cách tìm toàn bộ phân phối chung.** Thường không cần thiết; dùng biến chỉ báo và xác suất biên đơn giản hơn.

**Cho rằng các biến chỉ báo luôn độc lập.** Các sự kiện trong hoán vị, phân hoạch, băm hoặc quá trình chọn pivot có thể phụ thuộc.

**Cộng phương sai như cộng kỳ vọng.** Phương sai của tổng có thêm các số hạng hiệp phương sai.

**Không nói rõ nguồn ngẫu nhiên.** Expected-case theo phân phối đầu vào khác với kỳ vọng theo bit ngẫu nhiên của thuật toán trên đầu vào cố định.

**Nhầm kỳ vọng với worst-case.** Kỳ vọng là trung bình theo phân phối đã xác định; nó không loại trừ những lần chạy rất chậm.

**Bỏ qua điều kiện khả tích.** Với biến không bị chặn hoặc tổng vô hạn, cần kiểm tra kỳ vọng có tồn tại và việc đổi thứ tự tổng có hợp lệ không.

**Tính xác suất từng sự kiện sai do bỏ qua lịch sử.** Không cần độc lập, nhưng xác suất biên vẫn phải được tính đúng theo cơ chế ngẫu nhiên thực tế.

## 16. Tự kiểm tra

**Câu 1.** Với các biến ngẫu nhiên có kỳ vọng hữu hạn, công thức nào biểu diễn tính tuyến tính của kỳ vọng?

**Gợi ý:** \(\mathbb{E}[\sum_i X_i]=\sum_i\mathbb{E}[X_i]\), không cần độc lập.

**Câu 2.** Nếu \(X_1=X_2=B\), trong đó \(B\) là Bernoulli với xác suất 1/2, kỳ vọng của \(X_1+X_2\) bằng bao nhiêu?

**Gợi ý:** Mỗi biến có kỳ vọng 1/2, nên tổng có kỳ vọng 1, dù hai biến phụ thuộc hoàn toàn.

**Câu 3.** Biến chỉ báo của sự kiện \(A\) có kỳ vọng bằng gì?

**Gợi ý:** \(\mathbb{E}[\mathbf{1}_A]=P(A)\).

**Câu 4.** Vì sao số nghịch thế kỳ vọng của một hoán vị ngẫu nhiên đều bằng \(n(n-1)/4\)?

**Gợi ý:** Có \(\binom n2\) cặp; mỗi cặp là nghịch thế với xác suất 1/2. Cộng kỳ vọng các biến chỉ báo.

**Câu 5.** Trong Quicksort ngẫu nhiên, xác suất hai khóa hạng \(i<j\) được so sánh là bao nhiêu?

**Gợi ý:** \(2/(j-i+1)\), vì khóa đầu tiên được chọn làm pivot trong đoạn hạng từ \(i\) đến \(j\) phải là một trong hai đầu mút.

**Câu 6.** Vì sao không thể dùng tính tuyến tính của kỳ vọng để bỏ các hiệp phương sai khi tính phương sai tổng?

**Gợi ý:** Phương sai tổng có thêm \(2\sum_{i<j}\operatorname{Cov}(X_i,X_j)\); các số hạng này chỉ mất đi khi hiệp phương sai bằng 0.

**Câu 7.** Khi nào cần cẩn thận với tổng vô hạn các biến ngẫu nhiên?

**Gợi ý:** Với biến không âm có thể dùng Tonelli; với biến có dấu cần điều kiện hội tụ thích hợp, chẳng hạn tổng kỳ vọng trị tuyệt đối hữu hạn.

**Câu 8.** Expected-time của một thuật toán ngẫu nhiên cần nêu rõ điều gì?

**Gợi ý:** Cần nói kỳ vọng lấy theo ngẫu nhiên của thuật toán, phân phối đầu vào hay cả hai; không được đồng nhất với worst-case.

