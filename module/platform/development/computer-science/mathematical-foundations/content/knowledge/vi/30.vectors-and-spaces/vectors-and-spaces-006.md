# Độc lập tuyến tính và phụ thuộc tuyến tính

Ba cột dữ liệu không nhất thiết cung cấp ba hướng thông tin mới. Nếu cột thứ ba luôn bằng tổng hai cột đầu, mọi tổ hợp sử dụng cả ba có thể được viết lại bằng hai cột đầu. Ngược lại, một nhóm vectơ không có quan hệ dư thừa tuyến tính cho phép biểu diễn mỗi vectơ trong không gian do chúng sinh theo một cách duy nhất.

**Độc lập tuyến tính** làm chính xác ý tưởng không dư thừa đó. **Phụ thuộc tuyến tính** được xác nhận bằng một tổ hợp bằng vectơ không nhưng có ít nhất một hệ số khác 0.

Trong chương **Vectơ và không gian**, bài học này xây dựng định nghĩa, các cách chứng minh và quy trình kiểm tra bằng hệ phương trình thuần nhất. Các ví dụ nối lập luận đại số với hình học, biểu diễn dữ liệu và tính ổn định của phép tính trên máy.

## 1. Phạm vi và đối tượng đang xét

Cho một không gian vectơ \(V\) trên \(\mathbb R\), cùng một họ hữu hạn:

\[
\mathbf v_1,\ldots,\mathbf v_k\in V.
\]

Các vectơ có thể là bộ tọa độ, đa thức, hàm hoặc ma trận, miễn chúng thuộc cùng một không gian với phép cộng và nhân vô hướng đã xác định.

Ta dùng từ **họ** hoặc danh sách để giữ rõ rằng một vectơ có thể được ghi lặp ở hai vị trí. Nếu hai cột của ma trận giống nhau, chúng vẫn là hai cột riêng cần được kiểm tra về sự dư thừa.

Một tổ hợp tuyến tính là:

\[
a_1\mathbf v_1+\cdots+a_k\mathbf v_k,
\qquad a_i\in\mathbb R.
\]

Các hệ số được phép âm, bằng 0 hoặc dương. Không giới hạn tổng hệ số bằng 1 và cũng không chỉ xét các hệ số nguyên.

## 2. Định nghĩa bằng tổ hợp tạo vectơ không

Họ \(\mathbf v_1,\ldots,\mathbf v_k\) **độc lập tuyến tính** nếu:

\[
\boxed{
a_1\mathbf v_1+\cdots+a_k\mathbf v_k=\mathbf0
\implies a_1=\cdots=a_k=0.
}
\]

Nói cách khác, chỉ tổ hợp có mọi hệ số bằng 0 mới tạo được vectơ không.

Tổ hợp có mọi hệ số bằng 0 gọi là **tổ hợp tầm thường**. Nó luôn tồn tại, dù họ vectơ độc lập hay phụ thuộc.

Họ **phụ thuộc tuyến tính** nếu tồn tại các hệ số không đồng thời bằng 0 sao cho:

\[
\boxed{a_1\mathbf v_1+\cdots+a_k\mathbf v_k=\mathbf0.}
\]

“Không đồng thời bằng 0” nghĩa là có **ít nhất một** hệ số khác 0. Không yêu cầu mọi hệ số đều khác 0.

### 2.1. Ví dụ độc lập

Trong \(\mathbb R^2\), xét:

\[
\mathbf e_1=(1,0),\qquad\mathbf e_2=(0,1).
\]

Nếu:

\[
a\mathbf e_1+b\mathbf e_2=(a,b)=(0,0),
\]

thì \(a=b=0\). Vì vậy hai vectơ độc lập tuyến tính.

### 2.2. Ví dụ phụ thuộc

Xét:

\[
\mathbf u=(1,2),\qquad\mathbf v=(2,4).
\]

Ta có:

\[
2\mathbf u-\mathbf v=\mathbf0.
\]

Các hệ số \(2,-1\) không đồng thời bằng 0, nên đây là một chứng cứ phụ thuộc.

Không cần tìm tất cả những quan hệ có thể có để bác bỏ độc lập. Một quan hệ không tầm thường là đủ.

## 3. Phụ thuộc nghĩa là có ít nhất một vectơ dư thừa

Một họ hữu hạn phụ thuộc tuyến tính khi và chỉ khi có một vectơ trong họ viết được thành tổ hợp tuyến tính của những vectơ còn lại.

### 3.1. Từ quan hệ bằng 0 đến biểu diễn một vectơ

Giả sử:

\[
\sum_{i=1}^{k}a_i\mathbf v_i=\mathbf0
\]

với một hệ số \(a_j\ne0\). Chuyển các hạng còn lại và chia cho \(a_j\):

\[
\boxed{
\mathbf v_j=-\sum_{i\ne j}\frac{a_i}{a_j}\mathbf v_i.
}
\]

Vậy \(\mathbf v_j\) không bổ sung hướng sinh mới so với các vectơ còn lại.

### 3.2. Chiều ngược lại

Nếu:

\[
\mathbf v_j=\sum_{i\ne j}b_i\mathbf v_i,
\]

thì:

\[
\mathbf v_j-\sum_{i\ne j}b_i\mathbf v_i=\mathbf0
\]

là một quan hệ không tầm thường vì hệ số của \(\mathbf v_j\) bằng 1.

### 3.3. Không phải mọi vectơ trong một họ phụ thuộc đều bỏ được

Xét:

\[
\mathbf v_1=(1,0),\quad\mathbf v_2=(0,1),\quad\mathbf v_3=(0,2).
\]

Họ phụ thuộc vì \(\mathbf v_3=2\mathbf v_2\). Có thể bỏ \(\mathbf v_3\) mà không đổi không gian sinh.

Nhưng không thể bỏ \(\mathbf v_1\) mà vẫn sinh được cùng mặt phẳng: hai vectơ còn lại chỉ nằm trên trục dọc.

Kết luận đúng là **tồn tại ít nhất một vectơ dư thừa**, không phải mọi thành viên đều dư thừa theo cùng một cách.

## 4. Các trường hợp nhận biết nhanh

### 4.1. Có vectơ không thì phụ thuộc

Nếu \(\mathbf v_j=\mathbf0\), chọn hệ số của nó bằng 1 và mọi hệ số khác bằng 0. Ta có quan hệ không tầm thường:

\[
1\mathbf v_j=\mathbf0.
\]

Vì vậy, bất kỳ họ nào chứa vectơ không đều phụ thuộc.

### 4.2. Một vectơ duy nhất

Họ chỉ có \(\mathbf v\) độc lập khi và chỉ khi \(\mathbf v\ne\mathbf0\). Với vectơ khác 0, \(a\mathbf v=0\) buộc \(a=0\).

Theo quy ước đại số, họ rỗng độc lập tuyến tính: không có một quan hệ không tầm thường nào để vi phạm định nghĩa. Span của họ rỗng là \(\{\mathbf0\}\).

### 4.3. Hai vectơ

Hai vectơ khác 0 phụ thuộc khi và chỉ khi một vectơ là bội vô hướng của vectơ kia. Trong hình học, chúng cùng nằm trên một đường thẳng qua gốc, có thể cùng hoặc ngược chiều.

Khi có vectơ không, phải xử lý riêng hoặc dùng định nghĩa tổng quát, tránh chia theo một thành phần có thể bằng 0.

### 4.4. Có vectơ lặp thì phụ thuộc

Nếu \(\mathbf v_i=\mathbf v_j\) với \(i\ne j\), quan hệ:

\[
\mathbf v_i-\mathbf v_j=\mathbf0
\]

cho hai hệ số khác 0. Việc đặt tên khác nhau hoặc lưu ở hai cột khác nhau không tạo ra hướng tuyến tính mới.

## 5. Độc lập từng cặp chưa đủ cho cả họ

Xét ba vectơ trong \(\mathbb R^2\):

\[
\mathbf v_1=(1,0),\quad
\mathbf v_2=(0,1),\quad
\mathbf v_3=(1,1).
\]

Không vectơ nào là bội của một vectơ khác, nên mọi cặp đều độc lập. Nhưng:

\[
\mathbf v_1+\mathbf v_2-\mathbf v_3=\mathbf0.
\]

Cả họ phụ thuộc.

Với hai vectơ, kiểm tra tỷ lệ có thể đủ. Từ ba vectơ trở lên, một vectơ có thể được tạo bằng **nhiều vectơ khác cùng lúc** dù không phải bội của từng vectơ riêng lẻ.

### Hình học tương ứng

- Hai vectơ độc lập trong mặt phẳng tạo hai hướng đủ sinh mặt phẳng.
- Bất kỳ vectơ thứ ba trong cùng mặt phẳng đều là tổ hợp của hai hướng đó.
- Trong \(\mathbb R^3\), ba vectơ có thể độc lập nếu chúng không cùng nằm trong một mặt phẳng qua gốc.

Hình học cần xét các vectơ đặt chung gốc. Không nhầm quan hệ tuyến tính của vectơ với quan hệ thẳng hàng hoặc đồng phẳng của những điểm khi chưa nêu gốc tham chiếu.

## 6. Kiểm tra bằng hệ phương trình thuần nhất

Với \(k\) vectơ trong \(\mathbb R^m\), ghép chúng làm các cột:

\[
A=\begin{pmatrix}|&|&&|\\
\mathbf v_1&\mathbf v_2&\cdots&\mathbf v_k\\
|&|&&|
\end{pmatrix}.
\]

Vectơ hệ số là:

\[
\mathbf a=(a_1,\ldots,a_k)^T.
\]

Khi đó:

\[
A\mathbf a=a_1\mathbf v_1+\cdots+a_k\mathbf v_k.
\]

Định nghĩa trở thành:

\[
\boxed{
\text{Các cột độc lập}\iff A\mathbf a=\mathbf0
\text{ chỉ có nghiệm }\mathbf a=\mathbf0.
}
\]

Nếu hệ có nghiệm khác 0, các tọa độ của nghiệm chính là hệ số của một quan hệ phụ thuộc.

### 6.1. Các phép biến đổi hàng giữ tập nghiệm của hệ

Đổi chỗ hai phương trình, nhân một phương trình với số khác 0 hoặc cộng bội của một phương trình vào phương trình khác đều có thể đảo ngược. Vì vậy, chúng không thay tập nghiệm của hệ.

Đó là lý do phép khử Gauss có thể được dùng để kiểm tra độc lập của các cột: ta không cần giữ nguyên hình ảnh từng cột, chỉ cần giữ đúng những hệ số tạo thành tổng bằng 0.

### 6.2. Cột trụ và biến tự do

Sau khi đưa hệ về dạng bậc thang:

- Nếu mỗi biến hệ số có một vị trí trụ, hệ thuần nhất chỉ có nghiệm 0.
- Nếu có biến tự do, có thể tạo nghiệm không tầm thường, nên các cột phụ thuộc.

Số cột trụ là hạng của ma trận. Vì vậy:

\[
\boxed{\text{Các cột của }A\text{ độc lập}\iff\operatorname{rank}(A)=k.}
\]

Cận số chiều và các tiêu chuẩn ma trận ở đây chỉ là những cách viết lại cùng câu hỏi về nghiệm của hệ thuần nhất.

## 7. Ví dụ có tham số: thay một tọa độ đổi kết luận

Trong \(\mathbb R^3\), xét:

\[
\mathbf u=(1,0,1),\qquad
\mathbf v=(0,1,1),\qquad
\mathbf w_t=(1,1,t).
\]

Đặt:

\[
a\mathbf u+b\mathbf v+c\mathbf w_t=\mathbf0.
\]

So từng tọa độ:

\[
\begin{cases}
a+c=0,\\
b+c=0,\\
a+b+tc=0.
\end{cases}
\]

Hai phương trình đầu cho \(a=b=-c\). Thay vào phương trình cuối:

\[
(t-2)c=0.
\]

### 7.1. Nếu \(t\ne2\)

Ta có \(c=0\), rồi \(a=b=0\). Vì thế ba vectơ độc lập tuyến tính.

### 7.2. Nếu \(t=2\)

Có thể chọn \(c=1,a=b=-1\), cho:

\[
-\mathbf u-\mathbf v+\mathbf w_2=\mathbf0.
\]

Tức:

\[
\mathbf w_2=\mathbf u+\mathbf v.
\]

Họ phụ thuộc. Một quan hệ cụ thể đã xác nhận kết luận.

### 7.3. Cùng lập luận bằng phép khử

Ma trận cột là:

\[
A_t=\begin{pmatrix}
1&0&1\\
0&1&1\\
1&1&t
\end{pmatrix}.
\]

Thực hiện \(R_3\leftarrow R_3-R_1-R_2\):

\[
\begin{pmatrix}
1&0&1\\
0&1&1\\
0&0&t-2
\end{pmatrix}.
\]

- \(t\ne2\): có ba trụ, không có biến tự do.
- \(t=2\): chỉ có hai trụ, hệ số \(c\) tự do.

Ví dụ thể hiện rõ liên hệ giữa phép tính tọa độ, cấu trúc bậc thang và định nghĩa ban đầu.

## 8. Số lượng vectơ và số chiều

Trong không gian có số chiều \(d\), không thể có quá \(d\) vectơ độc lập tuyến tính.

Đặc biệt:

\[
\boxed{k>m\implies\text{mọi họ }k\text{ vectơ trong }\mathbb R^m\text{ phụ thuộc}.}
\]

Theo hệ phương trình, ma trận \(m\times k\) có nhiều nhất \(m\) trụ. Khi \(k>m\), ít nhất một biến hệ số tự do trong hệ thuần nhất.

Chiều ngược lại sai: \(k\le m\) không bảo đảm độc lập. Hai vectơ \((1,0,0)\) và \((2,0,0)\) trong \(\mathbb R^3\) vẫn phụ thuộc.

### 8.1. Trường hợp ma trận vuông

Nếu \(A\) là ma trận \(n\times n\), các cột độc lập khi và chỉ khi:

\[
\det A\ne0.
\]

Tiêu chuẩn định thức chỉ áp trực tiếp cho ma trận vuông. Một ma trận \(5\times3\) vẫn có thể có ba cột độc lập dù không có định thức của toàn ma trận để tính.

Không cần dùng định thức cho mọi bài nhỏ; giải hệ thuần nhất hoặc tìm quan hệ thường giải thích bản chất rõ hơn.

### 8.2. Có đúng \(d\) vectơ độc lập trong không gian \(d\) chiều

Một họ có \(d\) vectơ độc lập trong không gian \(d\) chiều sẽ sinh toàn bộ không gian và tạo thành một cơ sở.

Nhưng số lượng \(d\) riêng lẻ chưa đủ để gọi một họ là cơ sở. Vẫn phải kiểm tra độc lập hoặc điều kiện sinh tương đương trong bối cảnh hữu hạn chiều.

## 9. Tính duy nhất của biểu diễn tuyến tính

Giả sử \(\mathbf v_1,\ldots,\mathbf v_k\) độc lập. Một vectơ \(\mathbf x\) trong span của họ có một biểu diễn:

\[
\mathbf x=\sum_i a_i\mathbf v_i.
\]

Nếu có biểu diễn khác:

\[
\mathbf x=\sum_i b_i\mathbf v_i,
\]

lấy hiệu:

\[
\sum_i(a_i-b_i)\mathbf v_i=\mathbf0.
\]

Độc lập buộc \(a_i-b_i=0\) với mọi \(i\). Vậy:

\[
\boxed{a_i=b_i\text{ cho mọi }i.}
\]

Độc lập bảo đảm **không quá một** bộ hệ số. Để có đúng một biểu diễn, vectơ còn phải nằm trong span của họ.

### 9.1. Họ độc lập không nhất thiết biểu diễn được mọi vectơ của không gian nền

Chỉ có \((1,0,0)\) trong \(\mathbb R^3\) là một họ độc lập, nhưng không thể biểu diễn \((0,1,0)\) bằng một bội của nó.

Độc lập nói không dư thừa. Tính sinh nói đủ bao phủ. Cơ sở cần cả hai.

### 9.2. Phụ thuộc làm các hệ số không duy nhất

Nếu có một quan hệ khác 0:

\[
\sum_i c_i\mathbf v_i=\mathbf0,
\]

thì từ bất kỳ biểu diễn \(\mathbf x=\sum_i a_i\mathbf v_i\), ta có thêm:

\[
\mathbf x=\sum_i(a_i+tc_i)\mathbf v_i
\]

với mọi \(t\in\mathbb R\). Vì ít nhất một \(c_i\ne0\), các bộ hệ số thay đổi khi \(t\) thay đổi.

Trong mô hình thực, một vectơ đã biểu diễn được bằng một họ phụ thuộc có vô số bộ hệ số theo cách này. Nếu ứng dụng có ràng buộc thêm như không âm, cần xét riêng miền hệ số hợp lệ; kết luận đại số đang dùng mọi hệ số thực.

## 10. Thêm, bỏ và biến đổi vectơ

Một số quy tắc giúp tránh giải lại toàn bộ bài toán:

### 10.1. Lấy họ con và mở rộng họ

- Mọi họ con của một họ độc lập đều độc lập.
- Mọi họ chứa một họ phụ thuộc đều phụ thuộc.

Quan hệ phụ thuộc cũ vẫn còn dùng được sau khi thêm vectơ, chỉ cần đặt các hệ số mới bằng 0.

### 10.2. Thêm một vectơ mới vào họ độc lập

Nếu \(\mathbf v_1,\ldots,\mathbf v_k\) độc lập, thì:

\[
\boxed{
\mathbf v_1,\ldots,\mathbf v_k,\mathbf w\text{ độc lập}
\iff\mathbf w\notin\operatorname{span}\{\mathbf v_1,\ldots,\mathbf v_k\}.
}
\]

Nếu \(\mathbf w\) đã trong span, nó tạo một quan hệ phụ thuộc. Nếu \(\mathbf w\) ở ngoài span, một quan hệ có hệ số của \(\mathbf w\) khác 0 sẽ buộc \(\mathbf w\) nằm trong span, mâu thuẫn. Hệ số đó phải bằng 0, rồi các hệ số còn lại bằng 0 do họ cũ độc lập.

### 10.3. Nhân một vectơ với số khác 0

Đổi \(\mathbf v_j\) thành \(a\mathbf v_j\), với \(a\ne0\), không thay tính độc lập của cả họ. Có thể chuyển hệ số qua lại bằng nhân hoặc chia cho \(a\).

Nhân với 0 là trường hợp khác: nó tạo vectơ không và làm mọi họ không rỗng chứa nó phụ thuộc.

### 10.4. Đổi tọa độ khả nghịch

Một phép biến đổi tuyến tính khả nghịch \(T\) bảo toàn độc lập. Nếu:

\[
\sum_i a_iT(\mathbf v_i)=\mathbf0,
\]

thì:

\[
T\left(\sum_i a_i\mathbf v_i\right)=\mathbf0.
\]

Áp dụng nghịch đảo cho quan hệ gốc. Vì vậy, viết cùng các vectơ trong một cơ sở khác không tự làm họ độc lập thành phụ thuộc.

Một phép chiếu mất chiều có thể làm mất độc lập, vì nó không khả nghịch trên toàn không gian đang xét.

## 11. Độc lập trong không gian đa thức và ma trận

### 11.1. Các hàm \(1,t,t^2\)

Xét chúng như phần tử của không gian đa thức thực bậc không quá 2. Nếu:

\[
a+bt+ct^2=0\quad\text{với mọi }t\in\mathbb R,
\]

thì đặt \(t=0\) cho \(a=0\). Đặt \(t=1\) và \(t=-1\):

\[
b+c=0,
\qquad -b+c=0.
\]

Suy ra \(b=c=0\). Vậy \(1,t,t^2\) độc lập.

Trong khi đó, các đa thức \(1,t,1+t\) phụ thuộc vì:

\[
1+t-(1+t)=0
\]

là quan hệ với hệ số \((1,1,-1)\) theo ba phần tử đó.

Khi xét hàm, quan hệ tuyến tính phải đúng tại **mọi đầu vào** trong miền đã chọn, không chỉ một số điểm quan sát tùy ý.

### 11.2. Hai ma trận đơn giản

Trong không gian ma trận thực \(2\times2\), đặt:

\[
E_1=\begin{pmatrix}1&0\\0&0\end{pmatrix},
\qquad
E_2=\begin{pmatrix}0&0\\0&1\end{pmatrix}.
\]

Nếu \(aE_1+bE_2=0\), nhìn hai vị trí đường chéo cho \(a=b=0\), nên độc lập.

Thêm \(I=E_1+E_2\) làm họ phụ thuộc. Ví dụ cho thấy định nghĩa không cần vectơ phải được vẽ thành mũi tên; chỉ cần phép toán của không gian đã được xác định.

### 11.3. Trường vô hướng có thể đổi kết luận

Trong số phức, hai phần tử \(1,i\) độc lập khi coi \(\mathbb C\) là một không gian trên \(\mathbb R\):

\[
a+bi=0,\quad a,b\in\mathbb R\implies a=b=0.
\]

Nhưng trên trường vô hướng \(\mathbb C\), chúng phụ thuộc vì:

\[
i\cdot1-1\cdot i=0.
\]

Bài này dùng vô hướng thực. Trong một phát biểu tổng quát, cần nêu trường vô hướng trước khi kết luận độc lập.

## 12. Ứng dụng: cột đặc trưng và hệ số không nhận dạng duy nhất

Giả sử các cột dữ liệu \(\mathbf f_1,\mathbf f_2,\mathbf f_3\) có quan hệ:

\[
\mathbf f_3=\mathbf f_1+\mathbf f_2.
\]

Một mô hình tổ hợp tuyến tính dự đoán:

\[
\mathbf y_{\mathrm{pred}}
=\beta_1\mathbf f_1+\beta_2\mathbf f_2+\beta_3\mathbf f_3.
\]

Thay quan hệ vào:

\[
\mathbf y_{\mathrm{pred}}
=(\beta_1+\beta_3)\mathbf f_1
+(\beta_2+\beta_3)\mathbf f_2.
\]

Với mọi số thực \(c\), các hệ số:

\[
(\beta_1-c,\beta_2-c,\beta_3+c)
\]

cho cùng vectơ dự đoán trên dữ liệu đó.

Đây là sự không duy nhất của hệ số do phụ thuộc tuyến tính. Một phương pháp tối ưu có thể chọn một nghiệm bằng một quy tắc bổ sung hoặc phần phạt, nhưng dữ liệu và biểu thức gốc chưa tự phân biệt được từng hệ số.

### 12.1. Quan hệ trên mẫu khác quan hệ của hàm đặc trưng

Một số cột có thể phụ thuộc trên một mẫu nhỏ, nhưng những hàm tạo chúng không phụ thuộc trên toàn miền đầu vào. Thêm những quan sát khác có thể làm tăng hạng của ma trận dữ liệu.

Ngược lại, nếu có một đẳng thức giữa các hàm đặc trưng đúng với mọi đầu vào, thu thêm dữ liệu theo cùng biểu diễn không loại bỏ được sự dư thừa đó.

Cần nói rõ đang kết luận về các cột của một ma trận quan sát hay về toàn bộ những hàm tạo đặc trưng.

### 12.2. Độc lập không có nghĩa mọi cột đều hữu ích cho mục tiêu

Một cột mới có thể độc lập tuyến tính với các cột cũ nhưng không cải thiện dự đoán hoặc ý nghĩa nghiệp vụ. Độc lập chỉ nói nó không là tổ hợp tuyến tính chính xác của những cột kia.

Các câu hỏi về nhiễu, khả năng tổng quát hóa, chi phí thu thập và quan hệ nhân quả cần thông tin khác.

## 13. Độc lập chính xác khác với ổn định khi tính số

Xét:

\[
\mathbf v_1=(1,0),
\qquad
\mathbf v_2=(1,\varepsilon).
\]

Với mọi \(\varepsilon\ne0\), hai vectơ độc lập. Nhưng khi \(|\varepsilon|\) rất nhỏ, chúng gần cùng hướng.

Để biểu diễn \((0,1)\):

\[
(0,1)=-\frac1\varepsilon\mathbf v_1
+\frac1\varepsilon\mathbf v_2.
\]

Hai hệ số lớn trái dấu phải triệt tiêu mạnh ở thành phần đầu. Sai số nhỏ trong dữ liệu hoặc phép tính có thể bị khuếch đại.

Vì vậy, kết luận “độc lập” theo toán học chính xác không tự bảo đảm bài toán số ổn định. Trong máy tính, cần phân biệt:

- Phụ thuộc chính xác trên dữ liệu được cho.
- Gần phụ thuộc theo một thang đo và mức nhiễu.
- Hạng số được quyết định bằng một ngưỡng cụ thể.

Một kiểm tra `pivot == 0.0` không đủ đáng tin cho mọi dữ liệu dấu phẩy động. Nhưng thay nó bằng một dung sai cố định tùy ý cũng không giải quyết mọi trường hợp: đổi đơn vị hoặc thang cột có thể làm thay đổi ý nghĩa của ngưỡng.

Các phương pháp phân tích số có thể dùng những đại lượng như giá trị kỳ dị và tiêu chí theo thang bài toán. Mục tiêu là kiểm soát ảnh hưởng của nhiễu, không phải thay định nghĩa độc lập tuyến tính bằng một quy tắc so sánh số không có bối cảnh.

## 14. Độc lập tuyến tính khác độc lập xác suất

Hai khái niệm trả lời những câu hỏi khác nhau:

| Khái niệm | Đối tượng và câu hỏi |
|---|---|
| Độc lập tuyến tính | Có tổ hợp hệ số không tầm thường tạo vectơ không không? |
| Độc lập của biến ngẫu nhiên | Phân bố chung có tách thành tích các phân bố riêng không? |

Có thể xem các biến ngẫu nhiên thực như những hàm trên không gian mẫu và nghiên cứu quan hệ tuyến tính của chúng. Nhưng điều đó không biến hai loại độc lập thành một.

Ví dụ, \(X\) nhận -1, 0, 1 với xác suất bằng nhau, và \(Y=X^2\). Chúng phụ thuộc về xác suất vì biết \(X\) là xác định \(Y\).

Tuy nhiên, nếu:

\[
aX+bY=0
\]

với mọi kết quả trong mô hình, xét \(X=1\) và \(X=-1\) cho:

\[
a+b=0,
\qquad -a+b=0,
\]

nên \(a=b=0\). Hai hàm \(X,Y\) độc lập tuyến tính trong không gian hàm đang xét.

Không dùng từ “độc lập” không có bổ nghĩa khi bối cảnh có thể gồm cả đại số tuyến tính lẫn xác suất.

## 15. Quy trình kiểm tra và cách viết kết luận

Một quy trình có thể kiểm tra được là:

1. Nêu không gian nền và trường vô hướng.
2. Kiểm tra các trường hợp nhanh: vectơ không, vectơ lặp, bội vô hướng, số lượng vượt chiều.
3. Nếu cần, đặt tổ hợp bằng 0 với các hệ số chưa biết.
4. Chuyển thành hệ phương trình theo tọa độ hoặc theo các thành phần của đối tượng.
5. Giải hệ hoặc đưa về dạng bậc thang bằng phép toán hợp lệ.
6. Nếu chỉ có nghiệm 0, kết luận độc lập.
7. Nếu có nghiệm khác 0, đưa ra một bộ hệ số cụ thể và kiểm tra lại tổ hợp bằng 0.

Với dữ liệu tọa độ, kết luận nên nêu rõ “các cột” hay “các hàng” đang được xét. Ma trận có thể có ba cột độc lập nhưng năm hàng phụ thuộc, tùy kích thước; không thể bỏ hướng rồi chỉ nói “ma trận độc lập” như thể đó là một mệnh đề duy nhất.

Nếu khử hàng để chọn một họ cột không dư thừa của ma trận ban đầu, cần giữ chỉ số cột trụ và lấy các cột tương ứng trong **ma trận ban đầu**. Những cột đã biến đổi có thể không còn là những vectơ gốc của ứng dụng.

Một thuật toán khử Gauss cơ bản trên ma trận đặc \(m\times k\) có chi phí số học cỡ \(O(mk\min(m,k))\). Đây là một cách giải bài kiểm tra tổng quát; ở nhiều ví dụ nhỏ, một quan hệ nhìn trực tiếp có thể cho chứng minh ngắn và rõ hơn.

## 16. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Có tổ hợp bằng 0 thì phụ thuộc | Tổ hợp tầm thường luôn tồn tại; cần hệ số không đồng thời bằng 0. |
| Quan hệ phụ thuộc cần mọi hệ số khác 0 | Chỉ cần ít nhất một hệ số khác 0. |
| Không cặp nào là bội thì cả họ độc lập | Từ ba vectơ, có thể phụ thuộc qua tổ hợp nhiều vectơ. |
| Có ít vectơ hơn số chiều thì chắc độc lập | Đây chỉ là điều kiện số lượng cần, không đủ. |
| Vectơ nào trong họ phụ thuộc cũng bỏ được | Chỉ bảo đảm tồn tại một thành viên dư thừa. |
| Độc lập nghĩa sinh được toàn bộ không gian | Độc lập bảo đảm không dư thừa; tính sinh là điều kiện khác. |
| Có thể dùng định thức cho mọi ma trận | Định thức toàn ma trận chỉ được định nghĩa cho ma trận vuông. |
| Thay cơ sở làm đổi tính độc lập | Một phép đổi tọa độ khả nghịch giữ tính độc lập. |
| Độc lập chính xác nghĩa phép tính luôn ổn định | Gần phụ thuộc có thể gây khuếch đại sai số rất lớn. |
| Độc lập tuyến tính là độc lập xác suất | Một quan hệ nói về tổ hợp, quan hệ kia nói về phân bố chung. |

## 17. Bài tập tự kiểm tra

### Bài 1: Một quan hệ trực tiếp

Xét \((1,2,3)\) và \((2,4,6)\). Chỉ ra một quan hệ phụ thuộc không tầm thường.

**Gợi ý đối chiếu:** Hai lần vectơ đầu trừ vectơ sau bằng 0, với hệ số \((2,-1)\).

### Bài 2: Độc lập bằng tọa độ

Hai vectơ \((1,1)\), \((1,-1)\) có độc lập không?

**Gợi ý đối chiếu:** Nếu \(a(1,1)+b(1,-1)=0\), ta có \(a+b=0,a-b=0\), nên \(a=b=0\). Chúng độc lập.

### Bài 3: Từng cặp và cả họ

Xét \((1,0),(0,1),(2,3)\). Vì sao không có cặp bội vẫn chưa đủ?

**Gợi ý đối chiếu:** Vectơ thứ ba bằng hai lần vectơ đầu cộng ba lần vectơ thứ hai. Quan hệ hệ số \((2,3,-1)\) chứng minh phụ thuộc.

### Bài 4: Có hệ số bằng 0

Họ \((1,0,0),(0,1,0),(0,2,0)\) có quan hệ \(0\mathbf v_1+2\mathbf v_2-\mathbf v_3=0\). Hệ số đầu bằng 0 có làm quan hệ mất giá trị chứng minh không?

**Gợi ý đối chiếu:** Không. Hai hệ số còn lại khác 0, nên bộ hệ số không tầm thường và đủ chứng minh phụ thuộc.

### Bài 5: Thêm một hướng

Hai vectơ \((1,0,0),(0,1,0)\) độc lập. Thêm \((1,1,0)\) hoặc \((1,1,1)\) tạo kết quả khác nhau thế nào?

**Gợi ý đối chiếu:** Vectơ đầu nằm trong span cũ, làm họ phụ thuộc. Vectơ sau có thành phần thứ ba khác 0, nằm ngoài span cũ, nên họ mở rộng độc lập.

### Bài 6: Hệ số không duy nhất

Nếu \(\mathbf v_3=\mathbf v_1+\mathbf v_2\), hãy viết hai bộ hệ số khác nhau cùng biểu diễn \(\mathbf v_1+\mathbf v_2\).

**Gợi ý đối chiếu:** \((1,1,0)\) và \((0,0,1)\) theo họ ba vectơ đó.

### Bài 7: Giới hạn số chiều

Có thể có bốn vectơ độc lập trong \(\mathbb R^3\) không? Có thể có hai vectơ phụ thuộc trong \(\mathbb R^{100}\) không?

**Gợi ý đối chiếu:** Không thể có bốn vectơ độc lập trong không gian ba chiều. Hai vectơ trong \(\mathbb R^{100}\) vẫn có thể phụ thuộc, chẳng hạn khi một vectơ là bội của vectơ kia.

### Bài 8: Gần phụ thuộc

Hai vectơ \((1,0)\), \((1,10^{-12})\) có phụ thuộc chính xác trên số thực không? Kết luận đó có bảo đảm mọi phép tìm hệ số đều ổn định không?

**Gợi ý đối chiếu:** Chúng độc lập vì tọa độ thứ hai khác 0. Nhưng biểu diễn một hướng gần trục dọc có thể cần các hệ số rất lớn trái dấu, nên cần xét ổn định số riêng.

## 18. Những điều cần nắm vững

Độc lập tuyến tính nghĩa chỉ tổ hợp tầm thường tạo vectơ không. Phụ thuộc được chứng minh bằng một quan hệ có hệ số không đồng thời bằng 0, và tương đương có ít nhất một vectơ là tổ hợp của những vectơ còn lại.

Kiểm tra bằng ma trận đưa câu hỏi về nghiệm của hệ thuần nhất: các cột độc lập khi hệ chỉ có nghiệm 0. Cột trụ, hạng, giới hạn số chiều và tính duy nhất của hệ số đều là những cách nhìn liên hệ trực tiếp với định nghĩa này.

Cần phân biệt không dư thừa với đủ khả năng sinh, độc lập từng cặp với độc lập cả họ, và độc lập chính xác với ổn định khi có nhiễu. Giữ đúng không gian, trường vô hướng và cách biểu diễn giúp vận dụng khái niệm cho hình học, hàm, ma trận và dữ liệu một cách nhất quán.