# Độc lập của các biến ngẫu nhiên

Hai lần chạy có cùng tỷ lệ lỗi chưa chắc độc lập. Nếu chúng cùng phụ thuộc một trạng thái hỏng, việc biết lần đầu lỗi có thể làm thay đổi hoàn toàn đánh giá về lần thứ hai. Ngược lại, hai biến có phân bố khác nhau vẫn có thể độc lập nếu thông tin về biến này không làm thay đổi phân bố của biến kia.

**Độc lập của biến ngẫu nhiên** là một tính chất của phân bố chung, không phải tên gọi, thứ tự thực hiện hay sự giống nhau của các phân bố riêng lẻ.

Trong chương **Biến ngẫu nhiên**, bài học này xây dựng định nghĩa bằng biến cố, chuyển nó sang các tiêu chuẩn tính toán và phân biệt độc lập từng đôi, độc lập tương hỗ, độc lập có điều kiện. Các ví dụ giúp xác định đúng giả thiết khi phân tích phép thử, lấy mẫu và thuật toán ngẫu nhiên.

## 1. Từ độc lập của biến cố đến độc lập của biến

Hai biến cố \(A,B\) độc lập nếu:

\[
P(A\cap B)=P(A)P(B).
\]

Với biến ngẫu nhiên \(X\), mỗi điều kiện về giá trị của nó tạo thành một biến cố, chẳng hạn \(\{X\le2\}\), \(\{X=0\}\) hoặc \(\{X\in C\}\).

Hai biến ngẫu nhiên thực \(X,Y\) độc lập nếu với mọi tập Borel \(C,D\subseteq\mathbb R\):

\[
\boxed{
P(X\in C,\ Y\in D)=P(X\in C)P(Y\in D).
}
\]

Trong các ví dụ cơ sở, các tập này có thể là khoảng hoặc tập các giá trị cụ thể. Dấu phẩy trong xác suất ở vế trái có nghĩa là hai điều kiện cùng đúng, tức phép giao.

Định nghĩa yêu cầu **mọi câu hỏi về \(X\)** độc lập với **mọi câu hỏi về \(Y\)**. Chỉ kiểm tra một cặp biến cố hoặc một vài ngưỡng thuận tiện chưa đủ để chứng minh độc lập nói chung.

## 2. Cách hiểu qua thông tin có điều kiện

Nếu \(P(Y\in D)>0\), định nghĩa cho:

\[
\begin{aligned}
P(X\in C\mid Y\in D)
&=\frac{P(X\in C,Y\in D)}{P(Y\in D)}\\
&=P(X\in C).
\end{aligned}
\]

Biết \(Y\) thuộc một nhóm giá trị không làm thay đổi xác suất của bất kỳ biến cố nào về \(X\).

Tính độc lập đối xứng giữa \(X,Y\). Nó không có nghĩa chỉ một hướng cung cấp thông tin, còn hướng kia không.

### Lưu ý điều kiện xác định

Không dùng tỷ số trên nếu \(P(Y\in D)=0\). Định nghĩa bằng phân tích tích vẫn có nghĩa mà không cần chia.

Đặc biệt, với một biến liên tục, biểu thức điều kiện theo giá trị chính xác \(Y=y\) có thể liên quan biến cố xác suất 0. Muốn xử lý trường hợp đó cần định nghĩa điều kiện mở rộng, chẳng hạn thông qua mật độ. Không lấy công thức cơ bản để chia cho 0.

## 3. Các tiêu chuẩn tương đương để kiểm tra

### 3.1. Qua hàm phân phối chung

Đặt:

\[
F_{X,Y}(x,y)=P(X\le x,Y\le y).
\]

Hai biến thực độc lập khi và chỉ khi:

\[
\boxed{F_{X,Y}(x,y)=F_X(x)F_Y(y)\quad\text{với mọi }x,y\in\mathbb R.}
\]

Tiêu chuẩn này dùng được cho biến rời rạc, biến có mật độ hoặc phân bố hỗn hợp. Nó cần đẳng thức ở mọi cặp ngưỡng, không chỉ ở một điểm.

### 3.2. Với biến rời rạc

Đặt:

\[
p_{X,Y}(x,y)=P(X=x,Y=y),
\]

và các xác suất biên:

\[
p_X(x)=\sum_y p_{X,Y}(x,y),
\qquad
p_Y(y)=\sum_x p_{X,Y}(x,y).
\]

Khi \(X,Y\) rời rạc, chúng độc lập khi và chỉ khi:

\[
\boxed{p_{X,Y}(x,y)=p_X(x)p_Y(y)\quad\text{với mọi cặp giá trị}.}
\]

Chỉ cần tìm **một** cặp vi phạm là đủ kết luận phụ thuộc. Để kết luận độc lập, phải bảo đảm toàn bộ các cặp thỏa điều kiện.

### 3.3. Với mật độ chung

Nếu \(X,Y\) có mật độ chung \(f_{X,Y}\), chúng độc lập khi và chỉ khi:

\[
f_{X,Y}(x,y)=f_X(x)f_Y(y)
\]

với hầu khắp các cặp \((x,y)\), tức có thể bỏ qua một tập có độ đo bằng 0.

Đây là tiêu chuẩn về mật độ, không phải khẳng định xác suất tại từng điểm bằng tích mật độ. Cần phân biệt mật độ với xác suất điểm.

## 4. Ví dụ bảng phân bố độc lập

Xét hai biến nhận giá trị 0 hoặc 1, có bảng phân bố chung:

| \(X\backslash Y\) | \(Y=0\) | \(Y=1\) | Tổng theo hàng |
|---|---:|---:|---:|
| \(X=0\) | \(0{,}42\) | \(0{,}18\) | \(0{,}60\) |
| \(X=1\) | \(0{,}28\) | \(0{,}12\) | \(0{,}40\) |
| Tổng theo cột | \(0{,}70\) | \(0{,}30\) | 1 |

Kiểm tra từng ô:

\[
0{,}42=0{,}60\cdot0{,}70,
\qquad
0{,}18=0{,}60\cdot0{,}30,
\]

\[
0{,}28=0{,}40\cdot0{,}70,
\qquad
0{,}12=0{,}40\cdot0{,}30.
\]

Tất cả đều bằng tích xác suất biên, nên \(X,Y\) độc lập.

Phân bố của chúng khác nhau:

\[
P(X=1)=0{,}40,
\qquad
P(Y=1)=0{,}30.
\]

Độc lập không yêu cầu cùng phân bố.

Ta cũng có:

\[
P(X=1\mid Y=1)=\frac{0{,}12}{0{,}30}=0{,}40=P(X=1),
\]

phù hợp với cách hiểu rằng thông tin về \(Y\) không thay đổi phân bố của \(X\).

## 5. Ví dụ phụ thuộc: lấy không hoàn lại

Có ba thẻ ghi số 1, 2, 3. Rút hai thẻ liên tiếp không hoàn lại, mỗi lần chọn đều trong các thẻ còn lại. Gọi \(X\) là số trên thẻ đầu, \(Y\) là số trên thẻ sau.

Bảng chung là:

| \(X\backslash Y\) | 1 | 2 | 3 |
|---|---:|---:|---:|
| 1 | 0 | \(1/6\) | \(1/6\) |
| 2 | \(1/6\) | 0 | \(1/6\) |
| 3 | \(1/6\) | \(1/6\) | 0 |

Mỗi biến riêng lẻ đều phân bố đều trên \(\{1,2,3\}\). Nhưng:

\[
P(X=1,Y=1)=0
\ne\frac13\cdot\frac13.
\]

Vì vậy \(X,Y\) phụ thuộc. Biết thẻ đầu là 1 làm xác suất thẻ sau là 1 giảm từ \(1/3\) xuống 0.

Nếu lấy có hoàn lại và mỗi lần thực sự chọn đều, độc lập với các lựa chọn trước, bảng chung sẽ có chín ô cùng bằng \(1/9\).

Tuy nhiên, **hoàn lại** chỉ nói về việc đối tượng được đưa lại vào tập chọn. Nó không tự bảo đảm cơ chế chọn ở các bước độc lập. Ví dụ, nếu luôn chọn lại đúng thẻ vừa chọn, mỗi lần có thể vẫn có phân bố biên đều nhưng hai kết quả phụ thuộc hoàn toàn.

## 6. Độc lập từng đôi và độc lập tương hỗ

Với một họ \(X_1,\ldots,X_n\), cần phân biệt hai khái niệm.

### 6.1. Độc lập từng đôi

Họ biến độc lập từng đôi nếu với mọi \(i\ne j\), hai biến \(X_i,X_j\) độc lập.

Khái niệm này chỉ kiểm tra từng cặp.

### 6.2. Độc lập tương hỗ

Họ biến độc lập tương hỗ nếu với mọi lựa chọn tập giá trị phù hợp \(B_1,\ldots,B_n\):

\[
\boxed{
P\left(\bigcap_{i=1}^{n}\{X_i\in B_i\}\right)
=\prod_{i=1}^{n}P(X_i\in B_i).
}
\]

Bằng cách đặt một số \(B_i=\mathbb R\), định nghĩa bao gồm mọi nhóm con của họ biến.

Độc lập tương hỗ suy ra độc lập từng đôi. Chiều ngược lại không đúng khi có từ ba biến trở lên.

### 6.3. Phản ví dụ XOR

Sinh hai bit độc lập cân bằng \(X,Y\), rồi đặt:

\[
Z=X\mathbin{\mathrm{XOR}}Y.
\]

Bảng ba biến:

| \(X\) | \(Y\) | \(Z\) | Xác suất |
|---:|---:|---:|---:|
| 0 | 0 | 0 | \(1/4\) |
| 0 | 1 | 1 | \(1/4\) |
| 1 | 0 | 1 | \(1/4\) |
| 1 | 1 | 0 | \(1/4\) |

Mỗi biến có xác suất nhận 0 hoặc 1 bằng \(1/2\). Với bất kỳ cặp biến nào, bốn cặp giá trị \(00,01,10,11\) đều có xác suất \(1/4\). Vì vậy ba biến độc lập từng đôi.

Nhưng:

\[
P(X=0,Y=0,Z=0)=\frac14
\ne\frac12\cdot\frac12\cdot\frac12=\frac18.
\]

Chúng không độc lập tương hỗ. Biết bất kỳ hai biến là xác định hoàn toàn biến còn lại.

### 6.4. Vì sao khác biệt này có tác dụng thực tế?

Đặt \(S=X+Y+Z\) trong ví dụ XOR. Khi đó:

\[
P(S=0)=\frac14,
\qquad
P(S=2)=\frac34,
\]

và \(S\) không nhận 1 hoặc 3.

Nếu nhầm ba biến là ba phép thử Bernoulli độc lập tương hỗ, ta sẽ gán cho \(S\) một phân bố nhị thức và thu được kết quả sai. Biết tất cả các cặp độc lập chưa đủ để nhân xác suất của ba hoặc nhiều điều kiện.

## 7. Biến đổi hàm bảo toàn độc lập theo cách nào?

Nếu \(X,Y\) độc lập và \(g,h\) là các hàm đo được phù hợp, thì:

\[
g(X),\ h(Y)
\]

cũng độc lập.

Lý do là một biến cố về \(g(X)\) có thể viết thành một biến cố về \(X\):

\[
\{g(X)\in C\}=\{X\in g^{-1}(C)\}.
\]

Áp dụng định nghĩa độc lập cho các ảnh ngược tương ứng sẽ có kết quả.

Ví dụ, nếu hai thời gian xử lý \(T_1,T_2\) độc lập, thì hai biến chỉ báo vượt ngưỡng:

\[
I_1=\mathbf1_{\{T_1>100\}},
\qquad
I_2=\mathbf1_{\{T_2>100\}}
\]

cũng độc lập.

### 7.1. Biến trộn hai đầu vào không tự giữ độc lập với đầu vào

Từ \(X,Y\) độc lập, không được kết luận \(X\) độc lập với \(X+Y\). Tổng chứa chính thông tin từ \(X\).

Ví dụ, nếu \(X,Y\) là hai bit độc lập, biết \(X+Y=0\) buộc \(X=0\). Thông tin này thay đổi phân bố của \(X\).

### 7.2. Cùng không gian mẫu chưa đồng nghĩa phụ thuộc

Hai biến có thể được tính từ cùng một kết quả sơ cấp nhưng vẫn độc lập. Với phép thử sinh hai bit, \(X\) là bit thứ nhất và \(Y\) là bit thứ hai đều là hàm của cùng chuỗi \(\omega\).

Điều quyết định là phân bố chung của hai hàm, không phải việc chúng có cùng tên tệp dữ liệu hay cùng phép thử nền.

### 7.3. Biến hằng là một trường hợp đặc biệt

Một biến hằng \(C=c\) độc lập với mọi biến khác. Mọi điều kiện về \(C\) chỉ có xác suất 0 hoặc 1, nên công thức tích tự thỏa mãn.

Một biến không hằng theo nghĩa xác suất thường phụ thuộc với bản sao của chính nó. Nếu có một biến cố \(\{X\in B\}\) mang xác suất \(p\in(0,1)\), độc lập của \(X\) với chính nó sẽ đòi hỏi \(p=p^2\), vô lý.

## 8. Cùng phân bố, độc lập và i.i.d.

Hai tính chất cần được kiểm tra riêng:

| Tính chất | Câu hỏi |
|---|---|
| Cùng phân bố | Các xác suất riêng lẻ của hai biến có giống nhau không? |
| Độc lập | Phân bố chung có tách thành tích các phân bố riêng lẻ không? |

Một họ được gọi là **độc lập và cùng phân bố**, thường viết i.i.d., khi các biến độc lập tương hỗ và có cùng phân bố.

Các trường hợp:

- Hai bit độc lập cân bằng: độc lập và cùng phân bố.
- Biến \(X\) và bản sao \(Y=X\), với \(X\) không hằng: cùng phân bố nhưng phụ thuộc.
- Bảng ở mục 4: độc lập nhưng không cùng phân bố.

Cụm từ “lặp lại cùng phép thử” cần đi kèm giả thiết rằng mỗi lần dùng nguồn ngẫu nhiên thích hợp và không có sự phụ thuộc chưa được mô hình hóa. Tên phép thử giống nhau chỉ gợi ý cùng cơ chế, chưa chứng minh độc lập.

## 9. Độc lập có điều kiện là một tính chất khác

Với một biến cố \(B\) có \(P(B)>0\), ta nói \(X,Y\) độc lập khi biết \(B\) nếu:

\[
P(X\in C,Y\in D\mid B)
=P(X\in C\mid B)P(Y\in D\mid B)
\]

với mọi tập giá trị phù hợp.

Nếu điều kiện theo một biến rời rạc \(Z\), yêu cầu áp dụng cho mọi giá trị \(z\) có \(P(Z=z)>0\). Thường ký hiệu:

\[
X\perp Y\mid Z.
\]

Không được bỏ điều kiện để suy ra \(X\perp Y\), và cũng không được tự thêm điều kiện vào một quan hệ độc lập đã có.

### 9.1. Thêm điều kiện có thể tạo phụ thuộc

Sinh hai bit độc lập cân bằng \(X,Y\). Xét:

\[
B=\{X=Y\}.
\]

Biến cố \(B\) có xác suất \(1/2\). Sau khi biết \(B\), chỉ còn hai khả năng \(00\), \(11\), mỗi khả năng có xác suất \(1/2\).

Do đó:

\[
P(X=1\mid B)=P(Y=1\mid B)=\frac12,
\]

nhưng:

\[
P(X=1,Y=1\mid B)=\frac12\ne\frac14.
\]

Hai biến độc lập ban đầu trở nên phụ thuộc sau khi chọn nhóm thỏa \(X=Y\).

### 9.2. Một yếu tố chung có thể che giấu độc lập trong từng nhóm

Giả sử hệ thống có hai chế độ tải, mỗi chế độ có xác suất \(1/2\). \(X,Y\) là hai biến chỉ báo yêu cầu bị chậm.

Trong mỗi chế độ, giả sử \(X,Y\) độc lập có điều kiện:

- Tải nhẹ: mỗi yêu cầu chậm với xác suất \(0{,}1\).
- Tải nặng: mỗi yêu cầu chậm với xác suất \(0{,}9\).

Xét toàn bộ hệ thống:

\[
P(X=1)=P(Y=1)=\frac12\cdot0{,}1+\frac12\cdot0{,}9=0{,}5.
\]

Nhưng:

\[
P(X=1,Y=1)
=\frac12\cdot0{,}1^2+\frac12\cdot0{,}9^2
=0{,}41,
\]

khác \(0{,}5\cdot0{,}5=0{,}25\).

Chúng độc lập trong từng chế độ theo giả thiết nhưng phụ thuộc khi gộp các chế độ. Biết một yêu cầu chậm cung cấp thông tin về chế độ tải và từ đó ảnh hưởng đánh giá yêu cầu kia.

## 10. Hệ quả đối với kỳ vọng và phương sai

Để các công thức sau hữu hạn, giả sử \(X,Y\) có moment bậc hai hữu hạn.

Nếu \(X,Y\) độc lập, thì:

\[
\boxed{\mathbb E[XY]=\mathbb E[X]\mathbb E[Y].}
\]

Do đó hiệp phương sai bằng 0:

\[
\operatorname{Cov}(X,Y)
=\mathbb E[XY]-\mathbb E[X]\mathbb E[Y]=0.
\]

Và:

\[
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y).
\]

Tuy nhiên, tính tuyến tính:

\[
\mathbb E[X+Y]=\mathbb E[X]+\mathbb E[Y]
\]

không yêu cầu độc lập, miễn các kỳ vọng liên quan tồn tại hữu hạn. Không nên thêm giả thiết độc lập vào những bước chỉ dùng tính tuyến tính.

### Không tương quan chưa đủ để độc lập

Cho \(X\) nhận \(-1,0,1\) với xác suất bằng nhau, và đặt \(Y=X^2\). Khi đó:

\[
\mathbb E[X]=0,
\qquad
\mathbb E[XY]=\mathbb E[X^3]=0.
\]

Suy ra \(\operatorname{Cov}(X,Y)=0\). Nhưng \(Y\) được xác định từ \(X\):

\[
P(Y=0\mid X=0)=1
\ne P(Y=0)=\frac13.
\]

Vì vậy chúng phụ thuộc. Hiệp phương sai 0 chỉ loại bỏ một dạng liên hệ tuyến tính được đo bởi đại lượng đó, không kiểm tra toàn bộ phân bố chung.

## 11. Ứng dụng: lặp thuật toán để giảm lỗi

Giả sử một lần chạy thuật toán có biến cố thất bại \(F_i\), với:

\[
P(F_i)\le p.
\]

Nếu các lần chạy độc lập tương hỗ, xác suất tất cả \(r\) lần đều thất bại thỏa:

\[
P\left(\bigcap_{i=1}^{r}F_i\right)
=\prod_{i=1}^{r}P(F_i)
\le p^r.
\]

Ví dụ, với \(p=0{,}1\), ba lần chạy độc lập cho cận tất cả cùng thất bại bằng \(0{,}001\).

Nhưng nếu cả ba lần luôn lặp lại cùng một lựa chọn và cùng một kết quả, thì:

\[
F_1=F_2=F_3,
\]

nên xác suất tất cả thất bại vẫn có thể là \(0{,}1\).

Muốn dùng lập luận giảm lỗi nhờ lặp, cần mô hình hóa cách sinh lựa chọn mới và nguồn phụ thuộc chung. Việc chạy cùng mã nhiều lần không tự tạo ra các phép thử độc lập.

Độc lập là một điều kiện đủ thuận tiện cho công thức tích này. Những điều kiện khác, chẳng hạn cận lỗi có điều kiện theo mọi lịch sử, cũng có thể cho một bảo đảm tương tự, nhưng cần một chứng minh riêng.

## 12. Kiểm tra mô hình và dữ liệu

Với một bảng phân bố rời rạc hữu hạn được cho chính xác, quy trình kiểm tra là:

1. Kiểm tra các ô không âm và tổng bằng 1.
2. Tính tổng hàng và tổng cột để có phân bố biên.
3. So sánh từng ô với tích hai biên tương ứng.
4. Nếu có một ô khác, kết luận phụ thuộc; nếu mọi ô bằng, kết luận độc lập trong mô hình đó.

Nếu bảng được tạo từ dữ liệu quan sát, các tần suất chỉ là phân bố thực nghiệm. Sai khác có thể do dao động lấy mẫu, còn việc gần bằng tích chưa chứng minh các biến của hệ thống thật sự độc lập.

Cần phân biệt:

- Độc lập được suy ra từ một cơ chế sinh đã được mô hình hóa.
- Độc lập được kiểm tra chính xác trong một bảng phân bố toán học.
- Sự phù hợp gần đúng với giả thiết độc lập qua dữ liệu hữu hạn.

Thiếu tương quan trong một biểu đồ hoặc việc không phát hiện được phụ thuộc không phải một chứng minh toán học về độc lập.

## 13. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Cùng phân bố thì độc lập | Cùng phân bố không nói cách hai biến cùng xuất hiện. |
| Khác tên hoặc khác lần chạy thì độc lập | Cần xét cơ chế ngẫu nhiên và yếu tố chung. |
| Kiểm tra một cặp giá trị đúng là đủ | Để chứng minh độc lập rời rạc, phải có tích ở mọi cặp. |
| Độc lập từng đôi cho phép nhân xác suất của mọi biến | Từ ba biến trở lên cần phân biệt với độc lập tương hỗ. |
| Không tương quan nghĩa là độc lập | Đây chỉ là hệ quả một chiều khi các moment phù hợp tồn tại. |
| Độc lập vẫn giữ sau mọi điều kiện hóa | Việc chọn nhóm có thể tạo ra phụ thuộc. |
| Độc lập trong từng nhóm suy ra độc lập khi gộp | Yếu tố nhóm chung có thể tạo phụ thuộc trong hỗn hợp. |
| Tính kỳ vọng của tổng cần độc lập | Tính tuyến tính của kỳ vọng không yêu cầu độc lập. |
| Không có tác động nhân quả trực tiếp thì độc lập | Một nguyên nhân chung vẫn có thể làm hai biến liên hệ về thống kê. |

## 14. Bài tập tự kiểm tra

### Bài 1: Một ô đủ bác bỏ

Hai biến bit có \(P(X=1)=0{,}4\), \(P(Y=1)=0{,}5\), \(P(X=1,Y=1)=0{,}3\). Chúng có độc lập không?

**Gợi ý đối chiếu:** Không, vì \(0{,}3\ne0{,}4\cdot0{,}5=0{,}2\).

### Bài 2: Kiểm tra bảng

Bảng chung theo hai hàng và hai cột là:

\[
\begin{pmatrix}
0{,}12&0{,}18\\
0{,}28&0{,}42
\end{pmatrix}.
\]

**Gợi ý đối chiếu:** Tổng hàng là 0,3 và 0,7; tổng cột là 0,4 và 0,6. Mỗi ô bằng tích biên, nên hai biến độc lập.

### Bài 3: Biến đổi riêng từng biến

Cho \(X,Y\) độc lập. Có thể kết luận \(X^2\) và \(\mathbf1_{\{Y>0\}}\) độc lập không?

**Gợi ý đối chiếu:** Có. Đây là hai hàm riêng của hai biến độc lập.

### Bài 4: Cùng phân bố nhưng phụ thuộc

Một bit \(X\) cân bằng và \(Y=1-X\). Chứng minh \(X,Y\) cùng phân bố nhưng không độc lập.

**Gợi ý đối chiếu:** Mỗi biến có xác suất nhận 1 bằng \(1/2\). Nhưng \(P(X=1,Y=1)=0\), khác \(1/4\).

### Bài 5: Độc lập từng đôi chưa đủ

Trong ví dụ XOR, tính xác suất cả ba biến đều bằng 1 và so sánh với tích ba xác suất biên.

**Gợi ý đối chiếu:** Xác suất chung bằng 0 vì không có hàng \(111\). Tích các biên bằng \(1/8\), nên không độc lập tương hỗ.

### Bài 6: Kiểm tra điều kiện trước phép nhân

Ba lần chạy có xác suất lỗi riêng lẻ đều bằng 0,01. Chưa biết quan hệ giữa các lần. Có thể kết luận xác suất cả ba lỗi bằng \(10^{-6}\) không?

**Gợi ý đối chiếu:** Không. Giá trị đó cần một lập luận như độc lập tương hỗ. Nếu ba biến cố lỗi trùng nhau, xác suất chung là 0,01.

## 15. Những điều cần nắm vững

Độc lập của biến ngẫu nhiên yêu cầu phân bố chung tách thành tích các phân bố riêng lẻ cho mọi biến cố giá trị phù hợp. Với biến rời rạc, có thể kiểm tra bằng từng ô xác suất chung; với các biến thực tổng quát, tiêu chuẩn CDF dùng mọi cặp ngưỡng.

Độc lập không đồng nghĩa cùng phân bố, không tương quan hay không có quan hệ nhân quả trực tiếp. Độc lập từng đôi cũng không thay thế được độc lập tương hỗ khi nhân nhiều xác suất. Thêm hoặc bỏ điều kiện có thể làm thay đổi tính độc lập.

Khi dùng giả thiết này để phân tích thuật toán hoặc hệ thống, cần gắn nó với cơ chế sinh cụ thể. Công thức tích có sức mạnh lớn, nhưng chỉ đáng tin khi những biến được nhân thực sự có quan hệ đúng như mô hình yêu cầu.