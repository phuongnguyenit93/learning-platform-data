# Tính tuyến tính của kỳ vọng

Một thuật toán có thể tạo ra nhiều loại chi phí phụ thuộc nhau: số phép so sánh, số lần truy cập dữ liệu hoặc số phần tử được xử lý. Tìm toàn bộ phân phối của tổng chi phí thường khó hơn nhiều so với tìm chi phí kỳ vọng.

**Tính tuyến tính của kỳ vọng** cho phép cộng các kỳ vọng thành phần mà không cần biết các thành phần có độc lập hay không. Đây là một trong những công cụ hữu ích nhất để nối mô hình xác suất với phép đếm và phân tích thuật toán.

Điều cốt lõi là phân tích đúng biến ngẫu nhiên cần hỏi thành một tổng, rồi tính kỳ vọng từng phần dưới giả thiết phù hợp. Việc cộng không cần độc lập, nhưng công thức dùng để tính một phần riêng vẫn có thể cần giả thiết đó.

## 1. Kỳ vọng là trung bình theo phân phối

Với biến ngẫu nhiên rời rạc \(X\), kỳ vọng được tính bằng:

\[
\mathbb E[X]=\sum_x xP(X=x),
\]

khi tổng được xác định phù hợp. Để mọi phép biến đổi hữu hạn trong phần đầu đều an toàn, ta giả sử các biến có kỳ vọng tuyệt đối hữu hạn:

\[
\mathbb E[|X|]<\infty.
\]

Điều này luôn đúng với biến chỉ nhận hữu hạn giá trị thực hữu hạn.

Ví dụ, nếu \(X\) nhận 0 với xác suất \(0{,}8\) và 10 với xác suất \(0{,}2\), thì:

\[
\mathbb E[X]=0\times0{,}8+10\times0{,}2=2.
\]

Kỳ vọng bằng 2 dù một lần quan sát không thể cho giá trị 2. Nó là một đại lượng trung bình của phân phối, không bắt buộc là kết quả khả dĩ hoặc kết quả thường gặp nhất.

Trong phân tích thuật toán, cần ghi rõ kỳ vọng được lấy theo nguồn ngẫu nhiên nào: đầu vào được lấy mẫu, các lựa chọn ngẫu nhiên của thuật toán, hay cả hai.

## 2. Phát biểu tính tuyến tính

Cho \(X_1,\ldots,X_n\) là các biến ngẫu nhiên trên cùng không gian xác suất, mỗi biến có kỳ vọng tuyệt đối hữu hạn. Với các hằng số thực \(a_1,\ldots,a_n,b\):

\[
\boxed{
\mathbb E\left[b+\sum_{i=1}^{n}a_iX_i\right]
=b+\sum_{i=1}^{n}a_i\mathbb E[X_i].
}
\]

Các trường hợp cơ bản:

\[
\mathbb E[X+Y]=\mathbb E[X]+\mathbb E[Y],
\]

\[
\mathbb E[aX]=a\mathbb E[X],
\]

\[
\mathbb E[X-Y]=\mathbb E[X]-\mathbb E[Y],
\]

\[
\mathbb E[b]=b.
\]

Không có giả thiết độc lập trong định lý này.

### 2.1. Hệ số phải là hằng số

Trong công thức trên, \(a_i\) là số cố định. Nếu hệ số là một biến ngẫu nhiên \(A\), không được tự viết:

\[
\mathbb E[AX]=\mathbb E[A]\mathbb E[X].
\]

Đó là kỳ vọng của một tích, không phải phép kéo một hằng số ra ngoài kỳ vọng. Công thức tích đòi hỏi điều kiện khác, chẳng hạn độc lập cùng khả tích phù hợp.

## 3. Chứng minh trên không gian mẫu hữu hạn

Giả sử \(\Omega\) hữu hạn, kết quả \(\omega\) có xác suất \(p(\omega)\). Khi đó:

\[
\begin{aligned}
\mathbb E[X+Y]
&=\sum_{\omega\in\Omega}(X(\omega)+Y(\omega))p(\omega)\\
&=\sum_{\omega\in\Omega}X(\omega)p(\omega)
+\sum_{\omega\in\Omega}Y(\omega)p(\omega)\\
&=\mathbb E[X]+\mathbb E[Y].
\end{aligned}
\]

Tương tự:

\[
\mathbb E[aX]=\sum_{\omega}aX(\omega)p(\omega)
=a\mathbb E[X].
\]

Với hằng số \(b\):

\[
\mathbb E[b]=b\sum_{\omega}p(\omega)=b.
\]

Áp dụng lặp lại cho tổng hữu hạn cho công thức tổng quát.

Chứng minh không nhân các xác suất của \(X\) và \(Y\). Nó dùng cùng một trọng số \(p(\omega)\) cho tổng các giá trị tại mỗi kết quả, nên không cần tách phân phối chung thành tích.

### Chứng minh qua phân phối chung

Với các biến rời rạc, một cách khác là:

\[
\begin{aligned}
\mathbb E[X+Y]
&=\sum_x\sum_y(x+y)P(X=x,Y=y)\\
&=\sum_xx\sum_yP(X=x,Y=y)
+\sum_yy\sum_xP(X=x,Y=y)\\
&=\sum_xxP(X=x)+\sum_yyP(Y=y).
\end{aligned}
\]

Phép lấy tổng qua biến còn lại tạo ra phân phối biên. Không có bước nào cần \(P(X=x,Y=y)=P(X=x)P(Y=y)\).

## 4. Ví dụ phụ thuộc hoàn toàn nhưng vẫn cộng kỳ vọng được

Một biến \(X\) nhận \(-1\) và \(1\) với xác suất \(1/2\) mỗi giá trị. Đặt:

\[
Y=-X.
\]

Biết \(X\) là biết chính xác \(Y\), nên hai biến phụ thuộc hoàn toàn. Tuy nhiên:

\[
X+Y=0
\]

trong mọi kết quả, và:

\[
\mathbb E[X+Y]=0.
\]

Từng kỳ vọng cũng bằng 0, nên:

\[
\mathbb E[X]+\mathbb E[Y]=0+0=0.
\]

Đây không phải một ngoại lệ. Tính tuyến tính đúng cho mọi cách phụ thuộc khi các kỳ vọng đáp ứng điều kiện của định lý.

Một ví dụ khác: nếu \(X\sim\operatorname{Bernoulli}(p)\), đặt \(Y=1-X\). Khi đó \(\mathbb E[X]=p\), \(\mathbb E[Y]=1-p\), và kỳ vọng tổng luôn bằng 1, dù hai chỉ báo không độc lập khi \(0<p<1\).

## 5. Biến chỉ báo biến phép đếm thành phép cộng

Với biến cố \(A\), định nghĩa:

\[
\mathbf1_A=
\begin{cases}
1,&A\text{ xảy ra},\\
0,&A\text{ không xảy ra}.
\end{cases}
\]

Ta có:

\[
\boxed{\mathbb E[\mathbf1_A]=P(A).}
\]

Nếu cần đếm bao nhiêu điều kiện trong \(A_1,\ldots,A_n\) được thỏa mãn, đặt:

\[
C=\sum_{i=1}^{n}\mathbf1_{A_i}.
\]

Khi đó:

\[
\boxed{\mathbb E[C]=\sum_{i=1}^{n}P(A_i).}
\]

Các biến cố không cần rời nhau và các chỉ báo không cần độc lập. Khi nhiều biến cố cùng xảy ra, tổng đơn giản đếm nhiều lần tương ứng với số điều kiện được thỏa mãn.

### 5.1. Đếm số lần khác với hỏi có ít nhất một lần

Nếu \(C\) là số lỗi, thì \(\mathbb E[C]\) không phải \(P(C\ge1)\) nói chung.

Ví dụ, nếu có xác suất \(0{,}1\) xảy ra đồng thời 10 lỗi và xác suất \(0{,}9\) không có lỗi:

\[
\mathbb E[C]=10\times0{,}1=1,
\]

nhưng:

\[
P(C\ge1)=0{,}1.
\]

Một bên đo số lượng trung bình, một bên đo khả năng có ít nhất một sự kiện. Phải chọn biến chỉ báo hoặc biến đếm đúng với câu hỏi.

## 6. Ví dụ lấy mẫu không hoàn lại

Một quần thể có \(N\) phần tử, trong đó đúng \(K\) phần tử mang nhãn. Chọn đều \(n\) phần tử khác nhau, không hoàn lại, với \(0\le n\le N\), \(N\ge1\).

Gọi \(X\) là số phần tử mang nhãn trong mẫu. Đặt \(I_j=1\) nếu phần tử ở vị trí thứ \(j\) mang nhãn, và bằng 0 nếu không. Khi đó:

\[
X=\sum_{j=1}^{n}I_j.
\]

Nhờ tính đối xứng của cơ chế chọn đều, mỗi vị trí có xác suất mang nhãn bằng \(K/N\). Vì thế:

\[
\mathbb E[X]
=\sum_{j=1}^{n}\mathbb E[I_j]
=n\frac KN.
\]

Các vị trí không độc lập nói chung. Nếu trước đó đã lấy một phần tử mang nhãn, tỷ lệ mang nhãn trong phần còn lại giảm. Điều này ảnh hưởng phương sai và phân phối tổng, nhưng không cản trở phép cộng kỳ vọng.

Ví dụ, chọn 20 bản ghi không hoàn lại từ 100 bản ghi, trong đó 15 bản ghi có thuộc tính cần kiểm tra:

\[
\mathbb E[X]=20\times\frac{15}{100}=3.
\]

Không cần lập toàn bộ bảng siêu bội mới tính được kết quả này.

## 7. Ví dụ điểm cố định trong một hoán vị ngẫu nhiên

Có \(n\ge1\) phần tử được hoán vị đều: mọi hoán vị trong \(n!\) hoán vị có cùng xác suất. Gọi \(F\) là số phần tử nằm đúng vị trí ban đầu.

Đặt:

\[
I_i=\mathbf1_{\{\text{phần tử }i\text{ vẫn ở vị trí }i\}}.
\]

Ta có:

\[
F=\sum_{i=1}^{n}I_i.
\]

Với mỗi \(i\), số hoán vị giữ phần tử đó cố định là \((n-1)!\), nên:

\[
P(I_i=1)=\frac{(n-1)!}{n!}=\frac1n.
\]

Do đó:

\[
\boxed{\mathbb E[F]=n\times\frac1n=1.}
\]

Số điểm cố định kỳ vọng luôn bằng 1, dù kích thước hoán vị tăng.

### Vì sao đây là ví dụ đáng chú ý?

Các chỉ báo không độc lập nói chung. Với \(n=2\), chỉ có hai hoán vị:

- Giữ cả hai vị trí: có 2 điểm cố định.
- Đổi chỗ hai phần tử: có 0 điểm cố định.

Không thể có đúng một điểm cố định. Tuy vậy kỳ vọng vẫn bằng \((2+0)/2=1\).

Tìm xác suất của mọi số điểm cố định là một bài toán tổ hợp khó hơn; tuyến tính cho phép giải câu hỏi kỳ vọng mà không cần giải bài toán phân phối đầy đủ.

## 8. Ví dụ số cặp va chạm khi phân vào các nhóm

Cho \(n\) phần tử được gán nhãn nhóm trong \(\{1,\ldots,m\}\), với \(m\ge1\). Giả sử với mỗi cặp phần tử khác nhau, hai nhãn của cặp được chọn độc lập và đồng đều.

Gọi \(C\) là số cặp không thứ tự nằm cùng nhóm. Với \(1\le i<j\le n\), đặt:

\[
I_{ij}=\mathbf1_{\{\text{phần tử }i,j\text{ cùng nhóm}\}}.
\]

Khi đó:

\[
C=\sum_{i<j}I_{ij}.
\]

Với một cặp cố định:

\[
P(I_{ij}=1)=\sum_{r=1}^{m}\frac1m\frac1m=\frac1m.
\]

Có \(\binom n2\) cặp, nên:

\[
\boxed{\mathbb E[C]=\frac{\binom n2}{m}.}
\]

Tính tuyến tính không yêu cầu các chỉ báo \(I_{ij}\) độc lập. Giả thiết độc lập đồng đều của nhãn từng cặp được dùng để tính xác suất va chạm của một cặp, không phải để cộng các kỳ vọng.

### 8.1. Phải xác định đúng thứ đang đếm

Nếu một nhóm chứa 3 phần tử, nó tạo ra:

\[
\binom32=3
\]

cặp va chạm. Nó không chỉ đóng góp 1 và cũng không đóng góp đúng số phần tử vượt phần tử đầu tiên là 2.

Vì vậy công thức trên tính số cặp cùng nhóm, không phải số nhóm bị va chạm hoặc số phần tử cần chuyển sang nhóm khác.

Xác suất có ít nhất một va chạm cũng không bằng kỳ vọng số cặp nói chung. Tuy nhiên, vì chỉ báo có va chạm không vượt số cặp va chạm:

\[
\mathbf1_{\{C\ge1\}}\le C,
\]

nên lấy kỳ vọng cho cận:

\[
P(C\ge1)\le\mathbb E[C]=\frac{\binom n2}{m}.
\]

Có thể kết hợp với cận xác suất không vượt 1. Đây là một cách chuyển phép đếm kỳ vọng thành một đánh giá xác suất.

## 9. Ví dụ số nhóm được sử dụng

Giả sử \(n\) phần tử được gán độc lập và đồng đều vào \(m\ge1\) nhóm. Gọi \(B\) là số nhóm có ít nhất một phần tử.

Đặt \(J_r=1\) nếu nhóm \(r\) được sử dụng. Ta có:

\[
B=\sum_{r=1}^{m}J_r.
\]

Một phần tử không vào nhóm \(r\) với xác suất \(1-1/m\). Theo độc lập giữa các phần tử:

\[
P(J_r=0)=\left(1-\frac1m\right)^n.
\]

Do đó:

\[
\mathbb E[J_r]
=1-\left(1-\frac1m\right)^n,
\]

và:

\[
\boxed{
\mathbb E[B]
=m\left(1-\left(1-\frac1m\right)^n\right).
}
\]

Công thức được dùng với \(n\ge1\); nếu \(n=0\), số nhóm được sử dụng bằng 0 trực tiếp, tránh phải diễn giải trường hợp \(0^0\) khi \(m=1\).

Ở ví dụ này, độc lập giữa các lần gán được dùng để tính xác suất một nhóm rỗng. Các chỉ báo nhóm được sử dụng không cần độc lập khi cộng kỳ vọng.

Đây là cách phân tích hữu ích cho việc phân bố khóa vào các ô băm hoặc phân công tác vụ ngẫu nhiên vào các nút, trong phạm vi giả thiết phân nhóm của mô hình.

## 10. Phân tích chi phí theo các phần thay vì theo toàn bộ đường chạy

Giả sử tổng chi phí của một lần chạy có dạng:

\[
T=c+\sum_{i=1}^{n}a_iI_i,
\]

trong đó \(c\) là chi phí cố định, \(I_i\) chỉ báo thao tác hoặc sự kiện thứ \(i\) xảy ra, và \(a_i\) là chi phí cố định của phần đó.

Khi đó:

\[
\boxed{\mathbb E[T]=c+\sum_{i=1}^{n}a_iP(I_i=1).}
\]

Không cần liệt kê mọi đường thực thi. Chỉ cần một phân tích chi phí đúng trên từng kết quả và xác suất mỗi phần được kích hoạt.

### Ví dụ các tác vụ có thể cần xử lý bổ sung

Có 100 tác vụ. Tác vụ \(i\) cần xử lý bổ sung với xác suất \(p_i\), mỗi lần xử lý bổ sung tốn 4 đơn vị công việc. Chi phí cố định toàn lô là 20.

\[
T=20+4\sum_{i=1}^{100}I_i.
\]

Do đó:

\[
\mathbb E[T]=20+4\sum_{i=1}^{100}p_i.
\]

Nếu mọi \(p_i=0{,}1\), kỳ vọng bằng 60, kể cả khi nhiều tác vụ cùng bị ảnh hưởng bởi một sự cố chung.

Sự phụ thuộc vẫn quan trọng cho xác suất lô có chi phí rất lớn. Kỳ vọng tổng bằng 60 không bảo đảm chi phí mỗi lô gần 60, không cho một phân vị và cũng không tự tạo ra cận chắc chắn cho trường hợp xấu nhất.

## 11. Đếm chi phí bằng các cặp chỉ số

Một số thuật toán thực hiện thao tác cho những cặp phần tử thỏa một điều kiện. Có thể dùng chỉ báo trên cặp để tránh tính phân phối số thao tác.

Giả sử với mỗi cặp \(i<j\), một phép kiểm tra sâu được thực hiện khi biến cố \(A_{ij}\) xảy ra. Tổng số kiểm tra là:

\[
Q=\sum_{i<j}\mathbf1_{A_{ij}}.
\]

Khi đó:

\[
\mathbb E[Q]=\sum_{i<j}P(A_{ij}).
\]

Nếu mọi xác suất bằng \(q\):

\[
\mathbb E[Q]=q\binom n2.
\]

Nếu \(q\) là hằng số dương không phụ thuộc \(n\), kỳ vọng tăng bậc \(n^2\). Nếu \(q=1/n\), kỳ vọng chỉ bằng \((n-1)/2\), tăng bậc \(n\).

Cùng một số cặp tiềm năng có thể tạo chi phí kỳ vọng khác nhau theo xác suất kích hoạt. Khi phân tích tăng trưởng, phải ghi rõ tham số nào thay đổi cùng kích thước đầu vào.

Một triển khai vẫn có thể tốn \(\Theta(n^2)\) chỉ để xét mọi cặp dù số kiểm tra sâu kỳ vọng là tuyến tính. Cần phân biệt chi phí của phần đang đếm với tổng chi phí thuật toán.

## 12. Những phép toán không có tính tuyến tính tương tự

### 12.1. Kỳ vọng của tích

Không có công thức chung:

\[
\mathbb E[XY]=\mathbb E[X]\mathbb E[Y].
\]

Ví dụ, \(X\) nhận \(-1,1\) đều và \(Y=X\). Khi đó:

\[
\mathbb E[X]=\mathbb E[Y]=0,
\]

nhưng:

\[
\mathbb E[XY]=\mathbb E[X^2]=1.
\]

Với các biến độc lập và điều kiện khả tích phù hợp, công thức tích đúng. Tính độc lập không cần cho tổng nhưng có thể cần cho bước phân tích một tích.

### 12.2. Hàm phi tuyến của một biến

Nói chung:

\[
\mathbb E[g(X)]\ne g(\mathbb E[X]).
\]

Trong ví dụ trên:

\[
\mathbb E[X^2]=1\ne0=(\mathbb E[X])^2.
\]

Tương tự, không tự chuyển kỳ vọng qua phép lấy nghịch đảo, căn bậc hai, giá trị lớn nhất hoặc hàm mũ.

### 12.3. Phương sai của tổng

Với các biến có mômen bậc hai hữu hạn:

\[
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y).
\]

Không được bỏ hiệp phương sai nếu chưa có lý do nó bằng 0. Độc lập là một điều kiện đủ để hiệp phương sai bằng 0, nhưng không phải điều kiện cần duy nhất.

Kỳ vọng cộng được trong mọi cấu trúc phụ thuộc phù hợp; phương sai nói chung còn nhìn thấy cấu trúc phụ thuộc đó.

## 13. Số lượng số hạng ngẫu nhiên cần thận trọng

Với tổng hữu hạn có số hạng cố định, tuyến tính dùng trực tiếp. Nếu số hạng được cộng phụ thuộc vào một biến ngẫu nhiên \(N\), không được tự viết:

\[
\mathbb E\left[\sum_{i=1}^{N}X_i\right]
=\mathbb E[N]\mathbb E[X_1]
\]

mà không kiểm tra điều kiện bổ sung.

### Một phản ví dụ nhỏ

Cho \(X_1,X_2\) độc lập, mỗi biến nhận 0 hoặc 1 cùng xác suất. Đặt:

\[
N=1+X_2.
\]

Nếu \(X_2=0\), chỉ cộng \(X_1\). Nếu \(X_2=1\), cộng cả \(X_1+X_2\). Vì vậy trong mọi kết quả:

\[
\sum_{i=1}^{N}X_i=X_1+X_2.
\]

Kỳ vọng tổng bằng 1. Nhưng:

\[
\mathbb E[N]\mathbb E[X_1]
=\frac32\times\frac12=\frac34.
\]

Hai kết quả khác nhau vì quy tắc quyết định có cộng số hạng thứ hai hay không phụ thuộc chính giá trị số hạng đó.

Cách luôn đúng trong ví dụ hữu hạn là viết:

\[
\sum_{i=1}^{N}X_i
=X_1+X_2\mathbf1_{\{N\ge2\}},
\]

rồi tính kỳ vọng từng phần mà không tự tách kỳ vọng của tích. Các công thức cho tổng dừng như định lý Wald có điều kiện riêng, không phải một hệ quả vô điều kiện của tuyến tính.

## 14. Tổng vô hạn và điều kiện đổi tổng với kỳ vọng

Không nên mở rộng một quy tắc hữu hạn sang tổng vô hạn mà không xét hội tụ.

### 14.1. Các số hạng không âm

Nếu \(X_i\ge0\), thì:

\[
\boxed{
\mathbb E\left[\sum_{i=1}^{\infty}X_i\right]
=\sum_{i=1}^{\infty}\mathbb E[X_i],
}
\]

với khả năng hai vế cùng bằng \(+\infty\). Kết quả dựa trên việc các tổng riêng tăng dần, không cần độc lập.

### 14.2. Các số hạng có dấu

Một điều kiện đủ hữu ích là:

\[
\sum_{i=1}^{\infty}\mathbb E[|X_i|]<\infty.
\]

Khi đó có thể đổi thứ tự tổng và kỳ vọng, và tổng có kỳ vọng tuyệt đối hữu hạn.

Nếu không có điều kiện kiểm soát thích hợp, những thao tác triệt tiêu hoặc đổi giới hạn có thể sai. Đặc biệt, không sử dụng các biểu thức dạng \(+\infty-\infty\) như một giá trị kỳ vọng đã xác định.

### 14.3. Công thức tổng đuôi cho biến đếm

Nếu \(N\) nhận giá trị nguyên không âm, ta có trên từng kết quả:

\[
N=\sum_{k=1}^{\infty}\mathbf1_{\{N\ge k\}}.
\]

Nếu \(N=3\), đúng ba chỉ báo đầu bằng 1, những chỉ báo sau bằng 0. Do các số hạng không âm:

\[
\boxed{\mathbb E[N]=\sum_{k=1}^{\infty}P(N\ge k).}
\]

Công thức đúng cả khi kỳ vọng vô hạn.

Ví dụ, nếu \(N\) là số lượt tới thành công đầu tiên trong các lượt độc lập cùng xác suất \(p\in(0,1]\), thì:

\[
P(N\ge k)=(1-p)^{k-1}.
\]

Suy ra:

\[
\mathbb E[N]=\sum_{k=1}^{\infty}(1-p)^{k-1}=\frac1p.
\]

Giả thiết độc lập được dùng để tính xác suất đuôi; phép đổi tổng và kỳ vọng dùng tính không âm.

## 15. Cách chọn một phân tích bằng tuyến tính

### Bước 1: định nghĩa biến tổng cần tính

Đang đếm số cặp, số nhóm, số lỗi hay tổng chi phí? Các cách đếm gần nhau có thể cho biến ngẫu nhiên khác nhau.

### Bước 2: tìm một đẳng thức đúng trên từng kết quả

Viết:

\[
T=c+\sum_i a_iX_i.
\]

Nếu đẳng thức chỉ đúng trung bình theo một trực giác chưa chứng minh, chưa thể dùng nó làm cơ sở.

### Bước 3: chọn chỉ số phù hợp

Có thể chỉ số theo vị trí, phần tử, cặp phần tử, nhóm, thời điểm hoặc loại thao tác. Một lựa chọn tốt làm từng kỳ vọng dễ tính.

### Bước 4: tính từng kỳ vọng và ghi giả thiết cục bộ

Dùng \(\mathbb E[\mathbf1_A]=P(A)\) nếu là chỉ báo. Nếu tính xác suất bằng phép nhân, kiểm tra độc lập hoặc xác suất có điều kiện tại chính bước đó.

### Bước 5: cộng bằng tuyến tính

Không thêm giả thiết độc lập chỉ để được cộng kỳ vọng. Giữ hệ số cố định và xử lý riêng khi số hạng có tính ngẫu nhiên hoặc tổng vô hạn.

### Bước 6: diễn giải đúng giới hạn kết luận

Kỳ vọng không tự cho phân phối, phương sai, xác suất vượt ngưỡng hoặc trường hợp xấu nhất. Nếu cần những đại lượng đó, phải làm thêm phân tích tương ứng.

## 16. Bài tập tự kiểm tra

### Bài 1: tổng có trọng số

Biết \(\mathbb E[X]=3\), \(\mathbb E[Y]=5\), các biến có kỳ vọng tuyệt đối hữu hạn. Tính \(\mathbb E[2X-4Y+7]\). Có cần độc lập không?

**Gợi ý lời giải:** \(2\times3-4\times5+7=-7\). Không cần độc lập.

### Bài 2: chỉ báo phụ thuộc

Có 50 yêu cầu, mỗi yêu cầu có xác suất lỗi \(0{,}02\). Tất cả có thể cùng bị ảnh hưởng bởi một sự cố chung. Kỳ vọng số lỗi bằng bao nhiêu?

**Gợi ý lời giải:** Bằng \(50\times0{,}02=1\), không cần độc lập. Chưa đủ thông tin để biết xác suất có ít nhất một lỗi.

### Bài 3: hoán vị ngẫu nhiên

Một hoán vị đều của 100 phần tử có số điểm cố định kỳ vọng là bao nhiêu? Có thể suy ra số điểm cố định luôn bằng giá trị đó không?

**Gợi ý lời giải:** Kỳ vọng bằng 1. Không thể kết luận từng hoán vị đều có đúng một điểm cố định.

### Bài 4: các cặp cùng nhóm

Có 20 phần tử được gán độc lập đều vào 10 nhóm. Tính kỳ vọng số cặp phần tử cùng nhóm.

**Gợi ý lời giải:** \(\binom{20}{2}/10=190/10=19\). Đây là số cặp, không phải số nhóm chứa nhiều phần tử.

### Bài 5: phân biệt tổng và tích

Cho \(X\) nhận 0 và 1 cùng xác suất, đặt \(Y=X\). So sánh \(\mathbb E[X+Y]\) với \(\mathbb E[X]+\mathbb E[Y]\), và \(\mathbb E[XY]\) với \(\mathbb E[X]\mathbb E[Y]\).

**Gợi ý lời giải:** Kỳ vọng tổng bằng 1, đúng bằng tổng kỳ vọng. Kỳ vọng tích bằng \(1/2\), khác tích kỳ vọng \(1/4\).

### Bài 6: công thức tổng đuôi

Một biến \(N\) nhận \(0,1,2\) với xác suất tương ứng \(0{,}2,0{,}5,0{,}3\). Tính kỳ vọng bằng công thức thông thường và công thức đuôi.

**Gợi ý lời giải:** Tính trực tiếp được \(0{,}5+2\times0{,}3=1{,}1\). Công thức đuôi cho \(P(N\ge1)+P(N\ge2)=0{,}8+0{,}3=1{,}1\); các đuôi sau bằng 0.

## 17. Những điều cần nắm vững

Tuyến tính cho phép lấy kỳ vọng của một tổng hữu hạn bằng tổng các kỳ vọng, kể cả khi các biến phụ thuộc. Biến chỉ báo giúp biến nhiều bài toán đếm khó thành các xác suất riêng dễ tính.

Điều quan trọng là phân tích đúng đại lượng, giữ rõ giả thiết dùng để tính từng phần và không mở rộng phép cộng sang tích, hàm phi tuyến hoặc tổng ngẫu nhiên một cách tùy ý. Với tổng vô hạn, tính không âm hoặc điều kiện hội tụ phù hợp phải được kiểm tra trước khi đổi tổng và kỳ vọng.
