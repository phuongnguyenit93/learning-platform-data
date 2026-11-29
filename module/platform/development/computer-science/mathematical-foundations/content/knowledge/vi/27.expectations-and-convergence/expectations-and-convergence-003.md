# Kỳ vọng có điều kiện và quy tắc kỳ vọng lặp

Thời gian xử lý trung bình của một yêu cầu có thể khác nhau giữa trường hợp trúng bộ nhớ đệm và trường hợp phải truy vấn dữ liệu. Chi phí của một thuật toán có thể dễ tính khi biết kích thước một nhánh con, dù khó tính trực tiếp khi nhánh đó còn ngẫu nhiên.

**Kỳ vọng có điều kiện** mô tả trung bình sau khi có thêm thông tin. **Quy tắc kỳ vọng lặp** cho phép tính trung bình theo từng trường hợp rồi lấy trung bình một lần nữa theo thông tin đó. Phương pháp này biến một mô hình phức tạp thành những bài toán đơn giản hơn, nhưng cần giữ đúng phạm vi điều kiện và quan hệ giữa các mức thông tin.

## 1. Kỳ vọng khi biết một biến cố đã xảy ra

Cho biến ngẫu nhiên X khả tích, nghĩa là \(\mathbb E[|X|]<\infty\), và biến cố A với \(P(A)>0\). Kỳ vọng của X khi biết A được định nghĩa:

\[
\boxed{
\mathbb E[X\mid A]
=\frac{\mathbb E[X\mathbf 1_A]}{P(A)}.
}
\]

Trong đó \(\mathbf 1_A\) là chỉ báo của A. Tử số chỉ giữ đóng góp của những kết quả thuộc A; mẫu số chuẩn hóa lại xác suất trên phạm vi A.

Nếu X rời rạc:

\[
\boxed{
\mathbb E[X\mid A]=\sum_x xP(X=x\mid A).
}
\]

Đây là một số cố định khi X và A đã được xác định trong mô hình.

### 1.1. Ví dụ với xúc xắc

Gieo xúc xắc cân bằng, X là số chấm. Gọi A là biến cố ra mặt chẵn. Khi biết A:

\[
P(X=2\mid A)=P(X=4\mid A)=P(X=6\mid A)=\frac13.
\]

Do đó:

\[
\mathbb E[X\mid A]=\frac{2+4+6}{3}=4.
\]

Kỳ vọng vô điều kiện là 3.5. Hai con số trả lời hai câu hỏi khác nhau: trung bình trên mọi lần gieo và trung bình trong nhóm kết quả chẵn.

Nếu \(P(A)=0\), công thức tỉ số trên không xác định. Không được tùy ý gán \(\mathbb E[X\mid A]=0\) để tiếp tục tính.

## 2. Quy tắc kỳ vọng toàn phần theo một phân hoạch

Giả sử \(A_1,\ldots,A_m\) đôi một rời nhau, hợp thành \(\Omega\), và mỗi \(P(A_i)>0\). Vì:

\[
\sum_{i=1}^{m}\mathbf 1_{A_i}=1,
\]

ta có:

\[
\begin{aligned}
\mathbb E[X]
&=\sum_{i=1}^{m}\mathbb E[X\mathbf 1_{A_i}]\\
&=\sum_{i=1}^{m}P(A_i)\mathbb E[X\mid A_i].
\end{aligned}
\]

Vậy:

\[
\boxed{
\mathbb E[X]
=\sum_{i=1}^{m}\mathbb E[X\mid A_i]P(A_i).
}
\]

Đó là trung bình có trọng số của các trung bình theo từng nhóm. Với phân hoạch đếm được, công thức vẫn đúng cho X khả tích; các nhóm có xác suất 0 có thể bỏ khỏi tổng.

### 2.1. Ví dụ chi phí trúng và trượt bộ nhớ đệm

Một mô hình yêu cầu có:

| Trường hợp | Xác suất | Chi phí trung bình trong trường hợp đó |
|---|---:|---:|
| Trúng bộ nhớ đệm | 0.7 | 2 đơn vị |
| Trượt bộ nhớ đệm | 0.3 | 8 đơn vị |

Gọi C là chi phí. Khi đó:

\[
\mathbb E[C]=0.7\cdot2+0.3\cdot8=3.8.
\]

Không lấy \((2+8)/2=5\), vì hai nhóm không có cùng trọng số. Các số 2 và 8 cũng không nhất thiết là chi phí hằng của mỗi yêu cầu; chúng có thể đã là kỳ vọng của những phân bố riêng trong từng nhóm.

Nếu hai điều kiện chồng lấn hoặc chưa bao quát mọi trường hợp, không được dùng nguyên công thức cộng nhóm như một phân hoạch. Cần tách lại thành những trường hợp rời nhau, đầy đủ.

## 3. Điều kiện theo một biến ngẫu nhiên rời rạc

Giả sử Y rời rạc. Với mỗi giá trị y có \(P(Y=y)>0\), đặt:

\[
g(y)=\mathbb E[X\mid Y=y].
\]

Ở đây:

\[
\mathbb E[X\mid Y=y]
=\sum_x xP(X=x\mid Y=y)
\]

nếu X cũng rời rạc.

Khi chưa biết Y sẽ nhận giá trị nào, ta có biến ngẫu nhiên:

\[
\boxed{\mathbb E[X\mid Y]=g(Y).}
\]

Sự khác nhau trong ký hiệu rất quan trọng:

| Biểu thức | Loại đối tượng |
|---|---|
| \(\mathbb E[X]\) | Một số |
| \(\mathbb E[X\mid Y=y]\) | Một số ứng với giá trị y đã cho |
| \(g(y)\) | Hàm của một giá trị y |
| \(\mathbb E[X\mid Y]=g(Y)\) | Một biến ngẫu nhiên, phụ thuộc thông tin Y |

Khi Y thay đổi từ kết quả này sang kết quả khác, trung bình có điều kiện tương ứng cũng có thể thay đổi. Sau khi thực sự quan sát \(Y=y\), biến \(g(Y)\) được đánh giá thành con số \(g(y)\).

### 3.1. Một bảng ví dụ

Xét X là chi phí và Y là chế độ thực hiện:

| Y | 0: chế độ nhanh | 1: chế độ chậm |
|---|---:|---:|
| Xác suất | 0.7 | 0.3 |
| \(g(Y)\) | 2 | 8 |

Biến \(\mathbb E[X\mid Y]\) nhận 2 với xác suất 0.7 và nhận 8 với xác suất 0.3. Nó không phải luôn bằng 3.8. Kỳ vọng của chính biến đó mới bằng 3.8.

Các giá trị của g tại những y có xác suất 0 có thể được đặt tùy ý mà không thay đổi \(g(Y)\) gần như chắc chắn hoặc các kỳ vọng liên quan. Không dùng điều này để khẳng định một xác suất điều kiện bằng tỉ số trên một biến cố xác suất 0.

## 4. Quy tắc kỳ vọng lặp

Nếu X khả tích, ta có:

\[
\boxed{\mathbb E[\mathbb E[X\mid Y]]=\mathbb E[X].}
\]

Trong trường hợp Y rời rạc, viết rõ:

\[
\boxed{
\mathbb E[X]
=\sum_y\mathbb E[X\mid Y=y]P(Y=y),
}
\]

với tổng trên các y có xác suất dương.

### 4.1. Chứng minh qua phân phối chung rời rạc

Giả sử cả X và Y rời rạc. Theo định nghĩa:

\[
\begin{aligned}
\mathbb E[\mathbb E[X\mid Y]]
&=\sum_y\left(\sum_x xP(X=x\mid Y=y)\right)P(Y=y)\\
&=\sum_y\sum_x xP(X=x,Y=y)\\
&=\sum_x x\sum_yP(X=x,Y=y)\\
&=\sum_x xP(X=x)\\
&=\mathbb E[X].
\end{aligned}
\]

Điều kiện khả tích cho phép đổi thứ tự các tổng. Với X không âm, lập luận tương ứng vẫn đúng theo tính cộng của các số hạng không âm, kể cả khi kết quả bằng \(+\infty\).

Quy tắc không yêu cầu X và Y độc lập. Thực tế, ta thường chọn Y vì biết Y làm bài toán về X đơn giản hơn.

### 4.2. Ba bước sử dụng

1. Chọn một thông tin Y sao cho dễ mô tả X khi đã biết Y.
2. Tính hàm \(g(y)=\mathbb E[X\mid Y=y]\).
3. Tính \(\mathbb E[g(Y)]\) theo phân bố Y.

Không được dừng ở bước 2 rồi coi \(g(y)\) là kỳ vọng vô điều kiện nếu Y còn ngẫu nhiên.

## 5. Ví dụ số lỗi với số tác vụ ngẫu nhiên

Gọi N là số tác vụ của một lượt, có phân phối:

\[
P(N=0)=0.2,\qquad P(N=1)=0.5,
\qquad P(N=3)=0.3.
\]

Khi biết \(N=n\), giả sử số tác vụ lỗi L có phân phối nhị thức với n phép thử và xác suất lỗi 0.1:

\[
L\mid N=n\sim\operatorname{Bin}(n,0.1).
\]

Do đó:

\[
\mathbb E[L\mid N=n]=0.1n,
\qquad
\mathbb E[L\mid N]=0.1N.
\]

Quy tắc kỳ vọng lặp cho:

\[
\begin{aligned}
\mathbb E[L]
&=\mathbb E[0.1N]\\
&=0.1\mathbb E[N]\\
&=0.1(0\cdot0.2+1\cdot0.5+3\cdot0.3)\\
&=0.14.
\end{aligned}
\]

Không cần tìm PMF vô điều kiện của L để có kỳ vọng.

Nếu xác suất lỗi trong một lượt có n tác vụ là \(p_n\), thì:

\[
\mathbb E[L\mid N=n]=np_n,
\qquad \mathbb E[L]=\mathbb E[Np_N].
\]

Không được thay thành \(\mathbb E[N]\mathbb E[p_N]\) nếu chưa có căn cứ. Điều kiện theo N giúp nhận ra ảnh hưởng của tải lên xác suất lỗi thay vì bỏ qua nó.

## 6. Điều kiện theo một biến liên tục

Nếu X, Y có mật độ chung \(f_{X,Y}(x,y)\), với mật độ biên \(f_Y(y)>0\), mật độ có điều kiện là:

\[
f_{X\mid Y}(x\mid y)
=\frac{f_{X,Y}(x,y)}{f_Y(y)}.
\]

Khi các tích phân cần thiết tồn tại:

\[
\boxed{
g(y)=\mathbb E[X\mid Y=y]
=\int_{-\infty}^{\infty}x f_{X\mid Y}(x\mid y)\,dx.
}
\]

Quy tắc kỳ vọng lặp trở thành:

\[
\boxed{
\mathbb E[X]=\int_{-\infty}^{\infty}g(y)f_Y(y)\,dy.
}
\]

Ở đây không dùng \(P(X=x,Y=y)/P(Y=y)\), vì với Y liên tục, \(P(Y=y)=0\). Mật độ có điều kiện là một cách xây dựng mô hình điều kiện khác với tỉ số xác suất trên một biến cố có xác suất 0.

Các hàm có điều kiện được xác định theo nghĩa gần như chắc chắn. Thay giá trị trên một tập y có xác suất 0 không làm đổi biến kỳ vọng có điều kiện trong mô hình.

### 6.1. Ví dụ trên miền tam giác

Cho mật độ chung:

\[
f_{X,Y}(x,y)=
\begin{cases}
2,&0<x<y<1,\\
0,&\text{nơi khác}.
\end{cases}
\]

Mật độ biên của Y là:

\[
f_Y(y)=\int_0^y2\,dx=2y,
\qquad0<y<1.
\]

Với y trong khoảng này:

\[
f_{X\mid Y}(x\mid y)=\frac{2}{2y}=\frac1y,
\qquad0<x<y.
\]

Nghĩa là khi biết Y bằng y, X đều trên \((0,y)\). Vì vậy:

\[
\mathbb E[X\mid Y=y]=\frac y2,
\qquad\mathbb E[X\mid Y]=\frac Y2.
\]

Lấy trung bình lần nữa:

\[
\begin{aligned}
\mathbb E[X]
&=\int_0^1\frac y2\cdot2y\,dy\\
&=\int_0^1y^2\,dy=\frac13.
\end{aligned}
\]

Không lấy \(\int_0^1(y/2)\,dy\), vì Y không đều trên \((0,1)\); trọng số đúng là \(f_Y(y)=2y\).

## 7. Kỳ vọng có điều kiện như một hàm của thông tin

Thông tin Y phân chia các kết quả theo những giá trị Y mà ta quan sát được. Kỳ vọng \(\mathbb E[X\mid Y]\) phải được tính chỉ từ thông tin đó, nên là một hàm của Y.

Trong mô hình hữu hạn, mỗi nhóm \(\{Y=y\}\) nhận trung bình riêng. Trong mô hình tổng quát, đặc trưng cốt lõi là: nếu H là một biến cố có thể xác định từ Y, thì:

\[
\boxed{
\mathbb E[\mathbf 1_H\mathbb E[X\mid Y]]
=\mathbb E[\mathbf 1_HX].
}
\]

Nói cách khác, thay X bằng kỳ vọng có điều kiện không làm thay đổi tổng đóng góp trung bình trên bất kỳ nhóm nào mà thông tin Y phân biệt được.

Kỳ vọng có điều kiện được xác định duy nhất theo nghĩa gần như chắc chắn. Cách mô tả bằng thông tin này còn áp dụng khi không có PMF hay mật độ chung thuận tiện, nhưng những công thức bảng và tích phân ở các phần trước đủ cho nhiều bài toán cơ sở.

## 8. Các tính chất cần dùng đúng điều kiện

Cho X, Z khả tích, a, b là các hằng số.

### 8.1. Tuyến tính và đơn điệu

\[
\mathbb E[aX+bZ\mid Y]
=a\mathbb E[X\mid Y]+b\mathbb E[Z\mid Y].
\]

Nếu \(X\le Z\) gần như chắc chắn:

\[
\mathbb E[X\mid Y]\le\mathbb E[Z\mid Y]
\]

gần như chắc chắn. Đặc biệt, X không âm thì kỳ vọng có điều kiện cũng không âm.

### 8.2. Đại lượng đã biết theo Y có thể đưa ra ngoài

Nếu h là một hàm bị chặn của Y, thì:

\[
\boxed{
\mathbb E[h(Y)X\mid Y]
=h(Y)\mathbb E[X\mid Y].
}
\]

Điều kiện bị chặn bảo đảm tính khả tích cần thiết khi X khả tích. Có thể mở rộng dưới những điều kiện khả tích thích hợp, nhưng không được thao tác với các tích không có kỳ vọng xác định.

Khi đã biết Y, giá trị \(h(Y)\) không còn là phần chưa biết của bài toán điều kiện. Đặc biệt, nếu \(h(Y)\) khả tích:

\[
\boxed{\mathbb E[h(Y)\mid Y]=h(Y).}
\]

Điều này không có nghĩa \(\mathbb E[h(Y)]\) luôn bằng \(h(Y)\); vế có điều kiện giữ thông tin Y, còn kỳ vọng vô điều kiện lấy trung bình theo Y.

### 8.3. Độc lập làm kỳ vọng có điều kiện trở thành hằng

Nếu X độc lập với Y và X khả tích:

\[
\boxed{\mathbb E[X\mid Y]=\mathbb E[X]}
\]

gần như chắc chắn. Tuy nhiên, chiều ngược lại không đúng nói chung: trung bình có điều kiện không thay đổi chưa đủ để nói toàn bộ phân bố có điều kiện không thay đổi.

Ví dụ, X nhận \(-1,0,1\) đều nhau và \(Y=X^2\). Khi Y bằng 0, X bằng 0; khi Y bằng 1, X nhận \(-1\) và 1 với xác suất bằng nhau. Vì thế:

\[
\mathbb E[X\mid Y]=0=\mathbb E[X].
\]

Nhưng X, Y không độc lập, vì Y được xác định từ X. Kỳ vọng chỉ tóm tắt trung bình, không chứa toàn bộ thông tin về phân bố.

## 9. Quy tắc tháp với các mức thông tin lồng nhau

Nếu biết cả Y và Z thì ta có ít nhất lượng thông tin của riêng Y. Với X khả tích:

\[
\boxed{
\mathbb E[\mathbb E[X\mid Y,Z]\mid Y]
=\mathbb E[X\mid Y].
}
\]

Đây là một dạng của quy tắc tháp: tính trung bình ở mức thông tin chi tiết rồi gộp lại theo mức thô hơn cho đúng trung bình của mức thô.

Ví dụ:

- Y là loại yêu cầu.
- Z là kích thước yêu cầu.
- X là chi phí xử lý.

Ta có thể tính chi phí trung bình theo từng cặp loại–kích thước, rồi lấy trung bình theo kích thước trong mỗi loại để thu chi phí trung bình theo loại. Sau đó lấy trung bình theo loại để thu chi phí chung.

### 9.1. Không bỏ điều kiện tùy ý

Không phải với mọi Y, Z đều có:

\[
\mathbb E[\mathbb E[X\mid Y]\mid Z]
=\mathbb E[X\mid Z].
\]

Nếu Z chứa thông tin mà Y không có, trung bình theo Y có thể đã làm mất thông tin cần cho vế phải.

Một phản ví dụ: đặt \(X=Z\) là một biến nhị phân cân bằng và Y là hằng số. Khi đó:

\[
\mathbb E[X\mid Y]=\frac12,
\]

nên vế trái bằng \(1/2\). Nhưng:

\[
\mathbb E[X\mid Z]=Z,
\]

không phải hằng \(1/2\). Muốn áp dụng quy tắc tháp có điều kiện, phải kiểm tra quan hệ lồng nhau của thông tin, không chỉ nhìn thấy hai dấu kỳ vọng.

## 10. Tổng chi phí với số hạng ngẫu nhiên

Giả sử một lượt có N tác vụ và tổng chi phí:

\[
S=\sum_{i=1}^{N}C_i.
\]

Một cách phân tích là điều kiện theo N. Nếu khi biết \(N=n\), mỗi tác vụ trong n tác vụ có kỳ vọng chi phí c:

\[
\mathbb E[C_i\mid N=n]=c,
\qquad i=1,\ldots,n,
\]

thì:

\[
\mathbb E[S\mid N=n]=nc.
\]

Với các điều kiện khả tích phù hợp, chẳng hạn chi phí không âm và kỳ vọng hữu hạn cần xét:

\[
\boxed{\mathbb E[S]=c\mathbb E[N].}
\]

Một điều kiện đủ quen thuộc là N độc lập với toàn bộ dãy chi phí, còn mỗi chi phí có cùng kỳ vọng c. Bản thân bước cộng kỳ vọng khi đã biết N không cần các chi phí độc lập với nhau.

Tuy nhiên, công thức không đúng cho mọi N được chọn tùy ý từ các chi phí.

### 10.1. Phản ví dụ khi số tác vụ phụ thuộc chi phí

Cho \(C_1,C_2\) độc lập, mỗi biến nhận 0 và 2 với xác suất bằng nhau. Chọn:

\[
N=
\begin{cases}
1,&C_2=0,\\
2,&C_2=2.
\end{cases}
\]

Khi đó \(\mathbb E[C_i]=1\), \(\mathbb E[N]=1.5\). Nhưng:

\[
S=C_1+C_2\mathbf 1_{\{C_2=2\}},
\]

nên:

\[
\mathbb E[S]=1+2\cdot\frac12=2\ne1.5.
\]

Biết \(N=2\) đồng thời cho biết \(C_2=2\), nên kỳ vọng của chi phí được đưa vào tổng không còn luôn bằng 1 trong từng điều kiện. Cần kiểm tra mô hình trước khi áp dụng công thức tổng ngẫu nhiên; các định lý cho thời điểm dừng có những giả thiết riêng.

## 11. Phân tách phương sai qua kỳ vọng có điều kiện

Nếu \(\mathbb E[X^2]<\infty\), đặt:

\[
\operatorname{Var}(X\mid Y)
=\mathbb E\big[(X-\mathbb E[X\mid Y])^2\mid Y\big].
\]

Đây cũng là một biến ngẫu nhiên theo Y. Ta có quy tắc phương sai toàn phần:

\[
\boxed{
\operatorname{Var}(X)
=\mathbb E[\operatorname{Var}(X\mid Y)]
+\operatorname{Var}(\mathbb E[X\mid Y]).
}
\]

Hai phần lần lượt mô tả:

- Biến động còn lại bên trong các nhóm đã biết Y.
- Biến động giữa các trung bình nhóm.

Có thể chứng minh bằng:

\[
\operatorname{Var}(X\mid Y)
=\mathbb E[X^2\mid Y]-(\mathbb E[X\mid Y])^2,
\]

rồi lấy kỳ vọng và áp dụng quy tắc kỳ vọng lặp cho cả X và \(X^2\).

Trong ví dụ bộ nhớ đệm, chỉ biết chi phí trung bình 2 và 8 chưa đủ tính toàn bộ phương sai C, vì còn thiếu phương sai trong từng nhóm. Kỳ vọng tổng thể dễ tính hơn phân bố hoặc độ biến động đầy đủ; cần phân biệt thông tin mà dữ kiện thực sự cung cấp.

## 12. Cách chọn biến để điều kiện hóa

Nên chọn một Y làm cho mô hình còn lại dễ mô tả. Một số lựa chọn phổ biến:

| Bài toán | Thông tin có thể chọn để điều kiện |
|---|---|
| Chi phí xử lý nhiều chế độ | Nhánh hoặc chế độ được chọn |
| Số lỗi trong một lượt | Tổng số tác vụ |
| Thuật toán chia bài toán thành nhánh | Kích thước nhánh sau lựa chọn ngẫu nhiên |
| Thời gian xử lý hỗn hợp | Loại đầu vào hoặc nhóm tải |
| Mô hình có tham số chưa biết | Giá trị tham số trong mô hình phân cấp |

Không cần chọn Y độc lập với X. Thông thường, Y hữu ích chính vì nó liên hệ với X và làm cấu trúc có điều kiện đơn giản hơn.

Khi lập bảng nhiều tầng, có thể kiểm tra theo trình tự:

1. Mỗi tầng chia thành các trường hợp rời nhau, đầy đủ trong điều kiện hiện tại.
2. Xác suất các nhánh được tính trong đúng phạm vi điều kiện.
3. Chi phí trung bình ở lá được mô tả rõ.
4. Lấy trung bình có trọng số từ trong ra ngoài.

Cách làm này cũng tạo ra một chứng minh cho phép tính: mỗi lần gộp dùng một phân hoạch hợp lệ, thay vì chỉ nhân và cộng các con số theo hình thức của cây.

## 13. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Coi \(\mathbb E[X\mid Y]\) luôn là một số | Y chưa được quan sát nên kết quả vẫn thay đổi theo Y | Viết \(g(Y)\), phân biệt với \(g(y)\) |
| Lấy trung bình đều của các nhóm | Nhóm có thể có xác suất khác nhau | Nhân mỗi trung bình nhóm với xác suất nhóm |
| Cộng theo các nhóm chồng lấn | Đếm trùng hoặc thiếu trường hợp | Tạo phân hoạch rời nhau, bao quát |
| Chia cho \(P(Y=y)=0\) trong mô hình liên tục | Tỉ số xác suất không xác định | Dùng mật độ có điều kiện hoặc định nghĩa tổng quát |
| Tự bỏ một điều kiện trong quy tắc tháp | Có thể mất thông tin cần thiết | Kiểm tra quan hệ lồng nhau của thông tin |
| Coi trung bình có điều kiện hằng là độc lập | Trung bình không mô tả toàn bộ phân bố | Kiểm tra phân phối có điều kiện hoặc định nghĩa độc lập |
| Đưa mọi biến ra ngoài kỳ vọng có điều kiện | Chưa chắc nó được xác định bởi thông tin đã biết | Chỉ đưa ra hàm của thông tin đang điều kiện, với điều kiện khả tích |
| Dùng \(\mathbb E[S]=c\mathbb E[N]\) cho mọi tổng ngẫu nhiên | Số hạng được chọn có thể thay đổi phân bố theo N | Tính \(\mathbb E[S\mid N=n]\) trước |
| Bỏ điều kiện tồn tại khi có các phần vô hạn | Có thể tạo phép trừ không xác định | Kiểm tra khả tích hoặc tính không âm |

## 14. Bài tập tự kiểm tra

### Bài 1: Phân hoạch hai trường hợp

Một yêu cầu có xác suất 0.8 đi qua nhánh A với chi phí trung bình 3; xác suất 0.2 đi qua nhánh B với chi phí trung bình 13. Tính chi phí kỳ vọng.

**Lời giải:**

\[
\mathbb E[C]=0.8\cdot3+0.2\cdot13=5.
\]

### Bài 2: Nhận diện loại đối tượng

Y nhận 0 và 1, còn \(\mathbb E[X\mid Y=0]=2\), \(\mathbb E[X\mid Y=1]=6\). Hãy viết \(\mathbb E[X\mid Y]\) thành một hàm của Y.

**Lời giải:**

\[
\mathbb E[X\mid Y]=2+4Y.
\]

Đây là biến ngẫu nhiên; muốn tính kỳ vọng vô điều kiện cần thêm phân bố Y.

### Bài 3: Số lỗi theo tải

N nhận 2 và 5 với xác suất bằng nhau. Khi biết \(N=n\), số lỗi L có kỳ vọng \(0.2n\). Tính \(\mathbb E[L]\).

**Lời giải:**

\[
\mathbb E[L]=0.2\mathbb E[N]
=0.2\cdot\frac{2+5}{2}=0.7.
\]

### Bài 4: Điều kiện liên tục

Y đều trên \((0,2)\), và \(\mathbb E[X\mid Y=y]=y^2\). Tính \(\mathbb E[X]\), giả sử X khả tích.

**Lời giải:**

\[
\mathbb E[X]=\mathbb E[Y^2]
=\int_0^2 y^2\cdot\frac12\,dy=\frac43.
\]

Không thay \(\mathbb E[Y^2]\) bằng \((\mathbb E[Y])^2=1\).

### Bài 5: Quy tắc tháp

Biết cả Y và Z là thông tin chi tiết hơn chỉ biết Y. Với X khả tích, \(\mathbb E[\mathbb E[X\mid Y,Z]\mid Y]\) bằng gì?

**Lời giải:** Bằng \(\mathbb E[X\mid Y]\). Sau đó lấy kỳ vọng vô điều kiện cho \(\mathbb E[X]\).

### Bài 6: Trung bình hằng có chứng minh độc lập không?

X nhận \(-1,0,1\) đều nhau, Y bằng \(X^2\). Biết \(\mathbb E[X\mid Y]=0\). Có thể kết luận X và Y độc lập không?

**Lời giải:** Không. Biết \(Y=0\) thì X chắc chắn bằng 0, khác phân bố vô điều kiện của X. Trung bình bằng 0 trong cả hai nhóm không làm toàn bộ phân bố giống nhau.

## 15. Các điểm cần ghi nhớ

Kỳ vọng có điều kiện là trung bình trong phạm vi thông tin đã biết. Điều kiện theo một biến cố xác suất dương cho một số; điều kiện theo Y chưa được quan sát cho một biến ngẫu nhiên \(g(Y)\).

Quy tắc kỳ vọng lặp \(\mathbb E[\mathbb E[X\mid Y]]=\mathbb E[X]\) cho phép tính theo từng trường hợp rồi gộp bằng trọng số đúng. Với nhiều mức điều kiện, quy tắc tháp đòi hỏi thông tin được lồng nhau theo đúng chiều.

Trong phân tích thuật toán và hệ thống, chọn thông tin phù hợp có thể giúp tính kỳ vọng mà không cần phân phối đầy đủ của chi phí. Tính đúng đắn của phép tính đến từ việc giữ rõ các điều kiện, quan hệ giữa các biến và yêu cầu khả tích của những đại lượng được sử dụng.