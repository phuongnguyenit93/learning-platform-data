# Xây dựng mô hình xác suất và kiểm tra giả thiết độc lập

Mô hình xác suất mô tả những kết quả có thể xảy ra, khả năng xuất hiện của chúng và mối liên hệ giữa các biến ngẫu nhiên. Khi xây dựng mô hình, một giả thiết thường được dùng để đơn giản hóa phép tính là **độc lập**: biết giá trị của biến này không làm thay đổi phân phối của biến kia. Giả thiết này có thể hợp lý trong một số thiết kế thí nghiệm, nhưng cũng có thể sai vì các biến cùng chịu ảnh hưởng của một nguyên nhân, chia sẻ tài nguyên hoặc có quan hệ theo thời gian.

Xây dựng mô hình tốt đòi hỏi xác định rõ không gian mẫu, biến ngẫu nhiên, phân phối chung, phân phối biên và phân phối có điều kiện. Sau đó, ta nêu rõ biến nào được giả định độc lập, độc lập trong điều kiện nào và giả thiết đó được hỗ trợ bởi thiết kế, kiến thức miền hay dữ liệu. Kiểm định thống kê có thể phát hiện bằng chứng về phụ thuộc, nhưng không thể chứng minh độc lập chỉ vì chưa bác bỏ giả thuyết độc lập.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, chủ đề này kết nối xác suất, biến ngẫu nhiên, thống kê suy luận và mô hình hóa hệ thống. Bài học trình bày cách xây dựng mô hình xác suất, các định nghĩa độc lập, những phản ví dụ dễ nhầm lẫn, phương pháp kiểm tra giả thiết bằng dữ liệu và quy trình đánh giá trước khi dùng mô hình để suy luận.

## 1. Xây dựng không gian xác suất

Một mô hình xác suất cơ bản gồm ba thành phần:

\[
(\Omega,\mathcal F,P)
\]

Trong đó:

- \(\Omega\) là **không gian mẫu**, tập hợp tất cả kết quả có thể xảy ra.
- \(\mathcal F\) là tập các biến cố được phép gán xác suất, thường là một \(\sigma\)-đại số.
- \(P\) là hàm xác suất, thỏa \(P(A)\ge0\), \(P(\Omega)=1\) và tính cộng đếm được trên các biến cố rời nhau.

Với không gian mẫu hữu hạn hoặc đếm được, ta thường mô tả trực tiếp xác suất từng kết quả. Với không gian liên tục, cần dùng phân phối hoặc mật độ xác suất.

### 1.1. Ví dụ: tung hai đồng xu

Tung hai đồng xu cân bằng. Không gian mẫu:

\[
\Omega=\{HH,HT,TH,TT\}
\]

Mỗi kết quả có xác suất \(1/4\).

Đặt:

- \(X=1\) nếu đồng xu thứ nhất ra mặt ngửa, ngược lại \(X=0\).
- \(Y=1\) nếu đồng xu thứ hai ra mặt ngửa, ngược lại \(Y=0\).

Ta có bảng phân phối chung:

| \(X\) | \(Y\) | Xác suất |
|---:|---:|---:|
| 0 | 0 | \(1/4\) |
| 0 | 1 | \(1/4\) |
| 1 | 0 | \(1/4\) |
| 1 | 1 | \(1/4\) |

Mô hình này được xác định rõ vì ta đã nêu thí nghiệm, kết quả có thể và quy tắc gán xác suất.

### 1.2. Chọn đơn vị quan sát và biến

Trước khi gán phân phối, cần trả lời:

- Một quan sát đại diện cho đối tượng nào: người dùng, yêu cầu mạng, phiên giao dịch hay lần chạy thuật toán?
- Biến là rời rạc, liên tục hay phân loại?
- Các giá trị thiếu, ngoại lệ và trường hợp không áp dụng được xử lý thế nào?
- Quan sát được lấy độc lập theo thiết kế hay có nhóm, lặp lại hoặc thứ tự thời gian?

Nếu một người dùng xuất hiện hàng trăm lần trong dữ liệu, các dòng đó thường không phải hàng trăm quan sát độc lập. Đơn vị lấy mẫu ảnh hưởng trực tiếp đến mô hình xác suất và sai số chuẩn.

## 2. Biến ngẫu nhiên và phân phối chung

Một **biến ngẫu nhiên** là hàm đo được từ không gian xác suất vào một tập giá trị, thường là \(\mathbb R\):

\[
X:\Omega\to\mathbb R
\]

Với nhiều biến ngẫu nhiên \(X_1,\ldots,X_n\), ta quan tâm đến vectơ ngẫu nhiên:

\[
\mathbf X=(X_1,\ldots,X_n)
\]

Phân phối của vectơ này được gọi là **phân phối chung** (joint distribution). Nó mô tả đồng thời xác suất các biến nhận những giá trị hoặc rơi vào những miền giá trị nhất định.

### 2.1. Phân phối chung rời rạc

Với hai biến rời rạc \(X,Y\), hàm khối xác suất chung:

\[
p_{X,Y}(x,y)=P(X=x,Y=y)
\]

thỏa:

\[
p_{X,Y}(x,y)\ge0,\qquad
\sum_x\sum_y p_{X,Y}(x,y)=1
\]

Xác suất một biến cố dạng \(X\in A,Y\in B\) là tổng các xác suất chung tương ứng.

### 2.2. Phân phối chung liên tục

Với hai biến liên tục có mật độ chung \(f_{X,Y}(x,y)\):

\[
P((X,Y)\in D)
=
\iint_D f_{X,Y}(x,y)\,dx\,dy
\]

Mật độ không phải xác suất tại một điểm. Với biến liên tục:

\[
P(X=x)=0
\]

với từng giá trị \(x\) trong các trường hợp có mật độ thông thường. Xác suất được tính trên khoảng hoặc miền có diện tích/độ đo dương.

### 2.3. Phân phối biên

Từ phân phối chung, ta lấy được phân phối của từng biến bằng cách cộng hoặc tích phân theo biến còn lại.

Với biến rời rạc:

\[
p_X(x)=\sum_y p_{X,Y}(x,y)
\]

\[
p_Y(y)=\sum_x p_{X,Y}(x,y)
\]

Với biến liên tục:

\[
f_X(x)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dy
\]

\[
f_Y(y)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dx
\]

Phân phối biên mô tả từng biến riêng lẻ. Nó không giữ lại toàn bộ thông tin về cách hai biến liên hệ với nhau.

### 2.4. Ví dụ phân phối biên

Với bảng hai đồng xu ở trên:

\[
P(X=1)=P(X=1,Y=0)+P(X=1,Y=1)=\frac12
\]

Tương tự:

\[
P(Y=1)=\frac12
\]

Ta cũng có:

\[
P(X=1,Y=1)=\frac14
\]

Đây là cơ sở để kiểm tra độc lập giữa \(X\) và \(Y\).

## 3. Xác suất có điều kiện và quy tắc Bayes

Với biến cố \(B\) có \(P(B)>0\), xác suất có điều kiện của \(A\) khi biết \(B\) là:

\[
\boxed{
P(A\mid B)=\frac{P(A\cap B)}{P(B)}
}
\]

Nó đo xác suất của \(A\) trong phạm vi các trường hợp mà \(B\) đã xảy ra.

Từ định nghĩa:

\[
\boxed{
P(A\cap B)=P(A\mid B)P(B)
}
\]

Đây là quy tắc nhân. Đảo vai trò hai biến cố cũng cho:

\[
P(A\cap B)=P(B\mid A)P(A)
\]

Nếu \(P(B)>0\), quy tắc Bayes:

\[
\boxed{
P(A\mid B)=
\frac{P(B\mid A)P(A)}{P(B)}
}
\]

Bayes cập nhật xác suất của một giả thuyết sau khi quan sát bằng chứng. Nó thường xuất hiện trong phân loại, chẩn đoán, phát hiện gian lận và suy luận xác suất.

### 3.1. Phân phối có điều kiện

Với biến rời rạc:

\[
p_{X\mid Y}(x\mid y)
=
\frac{p_{X,Y}(x,y)}{p_Y(y)}
\]

khi \(p_Y(y)>0\).

Với biến liên tục, nếu \(f_Y(y)>0\):

\[
f_{X\mid Y}(x\mid y)
=
\frac{f_{X,Y}(x,y)}{f_Y(y)}
\]

Độc lập có thể được mô tả bằng việc phân phối có điều kiện của một biến không thay đổi khi biết biến kia.

## 4. Độc lập giữa hai biến cố

Hai biến cố \(A,B\) được gọi là **độc lập** nếu:

\[
\boxed{
P(A\cap B)=P(A)P(B)
}
\]

Nếu \(P(B)>0\), điều này tương đương:

\[
P(A\mid B)=P(A)
\]

Biết \(B\) xảy ra không làm thay đổi xác suất của \(A\). Tương tự, nếu \(P(A)>0\), ta có \(P(B\mid A)=P(B)\).

Nếu đẳng thức không đúng, hai biến cố phụ thuộc.

### 4.1. Ví dụ độc lập

Tung một đồng xu cân bằng hai lần:

- \(A\): lần đầu ra ngửa.
- \(B\): lần thứ hai ra ngửa.

Ta có:

\[
P(A)=P(B)=\frac12
\]

và:

\[
P(A\cap B)=\frac14
=\frac12\cdot\frac12
\]

Vì vậy \(A,B\) độc lập.

### 4.2. Ví dụ phụ thuộc

Rút một lá bài từ bộ bài chuẩn, không hoàn lại:

- \(A\): lá đầu tiên được chọn là quân Át.
- \(B\): lá thứ hai được chọn là quân Át.

Nếu đã rút một quân Át ở lượt đầu, số quân Át còn lại giảm. Xác suất ở lượt sau thay đổi:

\[
P(B\mid A)=\frac3{51}
\]

trong khi:

\[
P(B)=\frac4{52}
\]

Hai xác suất không bằng nhau, nên các biến cố phụ thuộc.

## 5. Độc lập giữa các biến ngẫu nhiên

Hai biến ngẫu nhiên \(X,Y\) độc lập nếu với mọi tập đo được \(A,B\):

\[
\boxed{
P(X\in A,Y\in B)
=
P(X\in A)P(Y\in B)
}
\]

Với biến rời rạc, điều này tương đương:

\[
\boxed{
p_{X,Y}(x,y)=p_X(x)p_Y(y)
}
\]

cho mọi cặp giá trị.

Với biến liên tục có mật độ chung, điều kiện tương ứng gần khắp nơi:

\[
\boxed{
f_{X,Y}(x,y)=f_X(x)f_Y(y)
}
\]

Nếu hai biến độc lập, phân phối chung được phân tích thành tích các phân phối biên.

### 5.1. Kiểm tra qua phân phối có điều kiện

Khi các phân phối có điều kiện được xác định, \(X,Y\) độc lập khi phân phối của \(X\) không phụ thuộc giá trị \(Y\):

\[
p_{X\mid Y}(x\mid y)=p_X(x)
\]

hoặc trong trường hợp liên tục:

\[
f_{X\mid Y}(x\mid y)=f_X(x)
\]

với các giá trị điều kiện thích hợp.

### 5.2. Độc lập và hiệp phương sai

Hiệp phương sai:

\[
\operatorname{Cov}(X,Y)
=
E[(X-E[X])(Y-E[Y])]
\]

cũng có thể viết:

\[
\operatorname{Cov}(X,Y)=E[XY]-E[X]E[Y]
\]

Nếu \(X,Y\) độc lập và các kỳ vọng cần thiết tồn tại, thì:

\[
E[XY]=E[X]E[Y]
\]

nên:

\[
\boxed{\operatorname{Cov}(X,Y)=0}
\]

Hai biến có hiệp phương sai bằng 0 được gọi là không tương quan tuyến tính. Chiều ngược lại nói chung không đúng: không tương quan không đồng nghĩa độc lập.

## 6. Phản ví dụ: không tương quan nhưng vẫn phụ thuộc

Cho \(X\) phân phối đều trên \([-1,1]\), và đặt:

\[
Y=X^2
\]

Khi đó \(Y\) được xác định hoàn toàn bởi \(X\), nên hai biến phụ thuộc.

Tuy nhiên:

\[
E[X]=0
\]

và:

\[
E[XY]=E[X^3]=0
\]

Do đó:

\[
\operatorname{Cov}(X,Y)
=E[XY]-E[X]E[Y]=0
\]

Ví dụ này chứng minh hiệp phương sai bằng 0 không đủ để kết luận độc lập.

Nếu \(X,Y\) có phân phối chuẩn hai chiều (jointly Gaussian), hiệp phương sai bằng 0 kéo theo độc lập. Kết quả này dựa trên giả thiết phân phối chuẩn chung; không thể áp dụng cho mọi cặp biến.

## 7. Độc lập đôi và độc lập đồng thời

Với ba biến ngẫu nhiên \(X,Y,Z\), cần phân biệt hai khái niệm.

**Độc lập đôi (pairwise independence):** từng cặp trong ba biến đều độc lập:

\[
X\perp Y,\qquad X\perp Z,\qquad Y\perp Z
\]

**Độc lập đồng thời (mutual independence):** phân phối chung của cả ba biến phân tích thành tích của ba phân phối biên:

\[
p_{X,Y,Z}(x,y,z)
=
p_X(x)p_Y(y)p_Z(z)
\]

trong trường hợp rời rạc; với biến liên tục, dùng mật độ tương ứng.

Độc lập đồng thời kéo theo độc lập đôi, nhưng độc lập đôi không kéo theo độc lập đồng thời.

### 7.1. Ví dụ độc lập đôi nhưng không độc lập đồng thời

Lấy hai bit độc lập \(U,V\), mỗi bit có xác suất 0 và 1 bằng \(1/2\). Đặt:

\[
X=U,\qquad Y=V,\qquad Z=U\oplus V
\]

trong đó \(\oplus\) là phép XOR.

Bốn bộ giá trị có thể xảy ra với xác suất \(1/4\):

\[
(0,0,0),\quad
(0,1,1),\quad
(1,0,1),\quad
(1,1,0)
\]

Mỗi biến riêng lẻ là bit công bằng. Mỗi cặp có đủ bốn tổ hợp với xác suất \(1/4\), nên từng cặp độc lập.

Nhưng bộ ba không thể nhận các giá trị tùy ý: luôn có:

\[
Z=X\oplus Y
\]

Chẳng hạn:

\[
P(X=0,Y=0,Z=0)=\frac14
\]

trong khi:

\[
P(X=0)P(Y=0)P(Z=0)=\frac18
\]

Hai vế khác nhau, nên ba biến không độc lập đồng thời.

Khi mô hình có từ ba biến trở lên, chỉ kiểm tra từng cặp là chưa đủ để xác nhận độc lập chung.

## 8. Độc lập có điều kiện

Hai biến \(X,Y\) độc lập có điều kiện theo \(Z\), ký hiệu:

\[
\boxed{X\perp Y\mid Z}
\]

nếu khi đã biết \(Z\), thông tin về \(Y\) không làm thay đổi phân phối có điều kiện của \(X\), và ngược lại.

Với biến rời rạc:

\[
p_{X,Y\mid Z}(x,y\mid z)
=
p_{X\mid Z}(x\mid z)
p_{Y\mid Z}(y\mid z)
\]

với các giá trị \(z\) có xác suất dương.

Tương đương, theo phân phối chung:

\[
p_{X,Y,Z}(x,y,z)
=
p_{X\mid Z}(x\mid z)
p_{Y\mid Z}(y\mid z)
p_Z(z)
\]

### 8.1. Ví dụ: hai biến độc lập trong từng nhóm

Giả sử \(Z\) là loại thiết bị. Trong mỗi loại thiết bị, thời gian xử lý \(X\) và kích thước yêu cầu \(Y\) có thể độc lập nếu quy trình sinh dữ liệu được thiết kế như vậy.

Tuy nhiên, nếu gộp các loại thiết bị có cấu hình và tải khác nhau, \(X,Y\) có thể trở nên phụ thuộc do cả hai cùng thay đổi theo \(Z\).

Độc lập có điều kiện là khái niệm quan trọng trong mô hình đồ thị xác suất, mạng Bayes, hồi quy và phân tích dữ liệu phân tầng.

### 8.2. Điều kiện hóa có thể tạo hoặc loại bỏ phụ thuộc

Độc lập không nhất thiết được bảo toàn khi điều kiện hóa. Một biến thứ ba có thể giải thích mối liên hệ quan sát được giữa hai biến, hoặc việc điều kiện hóa trên một biến chung có thể tạo ra liên hệ mới.

Vì vậy, khi phát biểu \(X\perp Y\mid Z\), phải nói rõ \(Z\) là gì và lý do điều kiện hóa phù hợp với cơ chế sinh dữ liệu.

## 9. Phân rã phân phối chung để xây dựng mô hình

Với hai biến bất kỳ, quy tắc nhân cho phép viết:

\[
p_{X,Y}(x,y)
=
p_{X\mid Y}(x\mid y)p_Y(y)
\]

hoặc:

\[
p_{X,Y}(x,y)
=
p_{Y\mid X}(y\mid x)p_X(x)
\]

Với ba biến:

\[
p_{X,Y,Z}(x,y,z)
=
p_{X\mid Y,Z}(x\mid y,z)
p_{Y\mid Z}(y\mid z)
p_Z(z)
\]

Đây là quy tắc phân rã tổng quát, không cần giả thiết độc lập.

Nếu thêm giả thiết \(X\perp Y\mid Z\), ta có:

\[
p_{X,Y,Z}(x,y,z)
=
p_{X\mid Z}(x\mid z)
p_{Y\mid Z}(y\mid z)
p_Z(z)
\]

Giả thiết độc lập làm cấu trúc phân phối đơn giản hơn, giảm số tham số cần ước lượng. Nhưng nếu giả thiết sai, mô hình có thể đánh giá sai xác suất và độ bất định.

### 9.1. Mô hình Bernoulli độc lập

Giả sử thực hiện \(n\) phép thử Bernoulli độc lập, mỗi phép thử có xác suất thành công \(p\). Đặt:

\[
X_i=
\begin{cases}
1,&\text{phép thử }i\text{ thành công}\\
0,&\text{ngược lại}
\end{cases}
\]

Khi đó:

\[
P(X_1=x_1,\ldots,X_n=x_n)
=
\prod_{i=1}^{n}p^{x_i}(1-p)^{1-x_i}
\]

Tổng số lần thành công:

\[
S_n=\sum_{i=1}^{n}X_i
\]

có phân phối nhị thức:

\[
S_n\sim\operatorname{Binomial}(n,p)
\]

Nếu các phép thử không độc lập hoặc xác suất thành công thay đổi theo thời gian, phân phối nhị thức có thể không còn phù hợp.

### 9.2. Naive Bayes và độc lập có điều kiện

Trong phân loại Naive Bayes, với lớp \(C\) và các đặc trưng \(X_1,\ldots,X_d\), ta giả định:

\[
X_1,\ldots,X_d
\text{ độc lập đồng thời khi biết }C
\]

Khi đó:

\[
P(X_1,\ldots,X_d\mid C)
=
\prod_{j=1}^{d}P(X_j\mid C)
\]

Dự đoán lớp dựa trên:

\[
P(C\mid X_1,\ldots,X_d)
\propto
P(C)\prod_{j=1}^{d}P(X_j\mid C)
\]

Giả thiết này thường không hoàn toàn đúng trong dữ liệu thực. Naive Bayes vẫn có thể phân loại tốt nếu sai lệch không làm thay đổi thứ tự xác suất lớp quá nhiều, nhưng xác suất dự đoán có thể không được hiệu chuẩn tốt.

## 10. Giả thiết độc lập trong thiết kế và dữ liệu

Một giả thiết độc lập nên được xem xét từ cơ chế sinh dữ liệu trước khi dùng kiểm định thống kê.

### 10.1. Thiết kế có thể hỗ trợ độc lập

Ví dụ, các phép thử được thực hiện riêng biệt, ngẫu nhiên hóa độc lập và không chia sẻ trạng thái có thể hỗ trợ giả thiết độc lập giữa kết quả thử nghiệm.

Tuy nhiên, cùng một thiết bị, người tham gia hoặc lô sản xuất có thể tạo ra hiệu ứng nhóm. Khi đó, các quan sát trong cùng nhóm thường tương quan.

### 10.2. Những nguyên nhân thường tạo phụ thuộc

- **Lặp lại trên cùng đối tượng:** các lần đo của cùng người hoặc thiết bị thường liên quan.
- **Nhóm hoặc cụm:** người trong cùng lớp, bệnh viện, máy chủ hoặc lô sản xuất chia sẻ điều kiện.
- **Chuỗi thời gian:** tải hệ thống, nhiệt độ, giá hoặc lỗi ở thời điểm gần nhau thường có tương quan.
- **Tài nguyên dùng chung:** các yêu cầu cùng cạnh tranh CPU, bộ nhớ hoặc băng thông.
- **Nguyên nhân chung:** hai biến cùng chịu ảnh hưởng của một biến thứ ba.
- **Lấy mẫu không hoàn lại:** kết quả của lần rút trước ảnh hưởng tập kết quả còn lại.
- **Rò rỉ dữ liệu:** các bản ghi gần trùng hoặc cùng thực thể xuất hiện ở cả tập huấn luyện và kiểm tra.

### 10.3. Độc lập không phải quan hệ nhân quả

Nếu \(X,Y\) độc lập, điều đó mô tả phân phối xác suất, không chứng minh rằng không có quan hệ nhân quả giữa chúng. Tương tự, phụ thuộc thống kê không chứng minh \(X\) gây ra \(Y\).

Một biến gây nhiễu có thể tạo tương quan quan sát được giữa hai biến; một thiết kế can thiệp hoặc mô hình nhân quả cần thêm giả thiết để phân tích nguyên nhân.

## 11. Kiểm tra độc lập bằng bảng chéo

Với hai biến phân loại, ta có thể lập bảng tần số chéo. Giả thuyết thường dùng:

\[
H_0:X\perp Y
\]

\[
H_1:X\not\perp Y
\]

Nếu \(X\) có \(r\) mức và \(Y\) có \(c\) mức, gọi \(O_{ij}\) là tần số quan sát ở ô \((i,j)\).

Nếu hai biến độc lập, tần số kỳ vọng:

\[
\boxed{
E_{ij}
=
\frac{(\text{tổng hàng }i)(\text{tổng cột }j)}{N}
}
\]

với \(N\) là tổng số quan sát.

### 11.1. Kiểm định Chi-square độc lập

Thống kê Pearson:

\[
\boxed{
\chi^2=
\sum_{i=1}^{r}\sum_{j=1}^{c}
\frac{(O_{ij}-E_{ij})^2}{E_{ij}}
}
\]

Dưới \(H_0\), khi cỡ mẫu đủ lớn và các điều kiện xấp xỉ phù hợp, thống kê gần phân phối Chi-square với:

\[
df=(r-1)(c-1)
\]

Ta tính p-value từ phân phối tham chiếu. Nếu p-value nhỏ hơn mức ý nghĩa \(\alpha\) đã chọn trước, ta bác bỏ giả thuyết độc lập ở mức ý nghĩa đó.

### 11.2. Ví dụ bảng \(2\times2\)

Giả sử ghi nhận kết quả của 100 yêu cầu theo hai biến:

- \(X\): yêu cầu đến từ nhóm A hay B.
- \(Y\): yêu cầu thành công hay thất bại.

| Nhóm | Thành công | Thất bại | Tổng |
|---|---:|---:|---:|
| A | 40 | 10 | 50 |
| B | 30 | 20 | 50 |
| Tổng | 70 | 30 | 100 |

Nếu độc lập, số thành công kỳ vọng của nhóm A là:

\[
E_{A,S}=\frac{50\cdot70}{100}=35
\]

Số thất bại kỳ vọng của nhóm A:

\[
E_{A,F}=\frac{50\cdot30}{100}=15
\]

Tương tự, nhóm B có kỳ vọng 35 thành công và 15 thất bại.

Thống kê Pearson:

\[
\chi^2
=
\frac{(40-35)^2}{35}
+\frac{(10-15)^2}{15}
+\frac{(30-35)^2}{35}
+\frac{(20-15)^2}{15}
\]

\[
\chi^2\approx4.762
\]

Với \(df=1\), p-value xấp xỉ 0.029. Ở mức ý nghĩa 0.05, ta bác bỏ độc lập trong ví dụ này. Kết luận là dữ liệu cung cấp bằng chứng về mối liên hệ giữa nhóm và kết quả; chưa thể kết luận nhóm A/B là nguyên nhân của khác biệt.

### 11.3. Điều kiện dùng Chi-square

Xấp xỉ Chi-square cần tần số kỳ vọng đủ lớn. Quy tắc thực hành phổ biến là không nên có ô kỳ vọng quá nhỏ; nhiều tài liệu dùng tiêu chí mọi \(E_{ij}\ge5\) như một hướng dẫn thận trọng, nhưng điều kiện chính xác phụ thuộc kích thước bảng và phương pháp.

Nếu bảng thưa hoặc cỡ mẫu nhỏ, p-value xấp xỉ có thể không đáng tin. Khi đó cân nhắc kiểm định chính xác hoặc phương pháp mô phỏng.

## 12. Fisher exact và các kiểm định cho bảng phân loại

### 12.1. Fisher exact test

Với bảng \(2\times2\) có số đếm nhỏ, Fisher exact test tính xác suất chính xác của các bảng có cùng biên theo giả thuyết không liên hệ.

Kiểm định này phù hợp khi tần số kỳ vọng thấp, đặc biệt với mẫu nhỏ. Nó không dựa vào xấp xỉ Chi-square lớn mẫu, nhưng với bảng lớn hơn có thể tốn tính toán hơn và cách định nghĩa kiểm định hai phía cần được nêu rõ theo phần mềm sử dụng.

### 12.2. G-test

G-test dùng thống kê tỷ số hợp lý:

\[
G=2\sum_{i,j:O_{ij}>0}
O_{ij}\ln\frac{O_{ij}}{E_{ij}}
\]

Dưới điều kiện xấp xỉ lớn mẫu, nó cũng tham chiếu phân phối Chi-square với \((r-1)(c-1)\) bậc tự do.

G-test và Pearson Chi-square thường cho kết quả gần nhau khi cỡ mẫu đủ lớn. Cả hai đều cần chú ý đến tần số kỳ vọng và thiết kế lấy mẫu.

### 12.3. Bảng nhiều tầng hoặc có phân nhóm

Nếu có biến phân tầng \(Z\), kiểm tra độc lập tổng thể \(X,Y\) có thể che giấu khác biệt giữa các tầng. Có thể dùng kiểm định Cochran–Mantel–Haenszel cho các bảng \(2\times2\) phân tầng để đánh giá liên hệ có điều kiện, hoặc mô hình log-linear/hồi quy phù hợp.

Không nên gộp các tầng một cách tự động vì hiệu ứng tổng hợp có thể khác với hiệu ứng trong từng tầng (nghịch lý Simpson).

## 13. Kiểm tra liên hệ giữa hai biến số

Với hai biến số, biểu đồ phân tán là bước khám phá quan trọng. Nó có thể cho thấy xu hướng tuyến tính, phi tuyến, cụm, ngoại lệ hoặc cấu trúc phương sai thay đổi.

### 13.1. Hệ số tương quan Pearson

Hệ số tương quan:

\[
\boxed{
\rho_{XY}
=
\frac{\operatorname{Cov}(X,Y)}
{\sigma_X\sigma_Y}
}
\]

khi hai độ lệch chuẩn hữu hạn và khác 0. Hệ số mẫu \(r\) ước lượng tương quan tuyến tính từ dữ liệu.

Kiểm định tương quan Pearson thường kiểm tra:

\[
H_0:\rho_{XY}=0
\]

Đây là kiểm định không tương quan tuyến tính. Ngoài các điều kiện phân phối và lấy mẫu dùng để suy ra p-value, kết quả không tự kiểm tra mọi dạng phụ thuộc.

Nếu hai biến có phân phối chuẩn hai chiều, tương quan bằng 0 tương đương độc lập. Nếu không có giả thiết chuẩn chung, kết luận này không đúng nói chung.

### 13.2. Tương quan Spearman

Spearman tính tương quan trên thứ hạng, hữu ích khi quan hệ có tính đơn điệu nhưng không nhất thiết tuyến tính. Nó kiểm tra một dạng liên hệ thứ hạng; hệ số Spearman bằng 0 cũng không chứng minh độc lập tổng quát.

### 13.3. Kiểm định phụ thuộc tổng quát

Nếu cần phát hiện cả quan hệ phi tuyến, có thể xem xét:

- **Distance correlation:** bằng 0 khi và chỉ khi độc lập trong các điều kiện moment thích hợp.
- **HSIC:** dùng kernel để đo phụ thuộc; cần chọn kernel và tham số phù hợp.
- **Mutual information:** thông tin tương hỗ \(I(X;Y)\) bằng 0 khi và chỉ khi độc lập theo định nghĩa thông tin tương hỗ.
- **Permutation test:** tạo phân phối tham chiếu bằng cách hoán vị nhãn/giá trị theo thiết kế phù hợp để đánh giá thống kê phụ thuộc.

Các phương pháp này không miễn phí giả thiết. Cần xét cỡ mẫu, lựa chọn kernel hoặc cách ước lượng mật độ, tính toán và cách hoán vị để p-value có ý nghĩa.

## 14. Thông tin tương hỗ và độc lập

Thông tin tương hỗ đo lượng thông tin mà một biến cung cấp về biến kia.

Với biến rời rạc:

\[
\boxed{
I(X;Y)
=
\sum_{x,y}
p(x,y)\log
\frac{p(x,y)}{p_X(x)p_Y(y)}
}
\]

Các ô có xác suất chung bằng 0 được hiểu theo giới hạn \(0\log0=0\).

Thông tin tương hỗ không âm:

\[
I(X;Y)\ge0
\]

và:

\[
\boxed{
I(X;Y)=0
\iff X\perp Y
}
\]

Với biến liên tục, thay tổng bằng tích phân theo mật độ chung:

\[
I(X;Y)=
\iint f_{X,Y}(x,y)
\log\frac{f_{X,Y}(x,y)}{f_X(x)f_Y(y)}
\,dx\,dy
\]

nếu đại lượng được xác định.

Thông tin tương hỗ có thể phát hiện phụ thuộc phi tuyến mà tương quan Pearson bỏ sót. Tuy nhiên, ước lượng thông tin tương hỗ từ mẫu hữu hạn có thể khó, đặc biệt với biến liên tục hoặc số chiều cao. Giá trị ước lượng cần được hiệu chỉnh hoặc đánh giá bằng kiểm định thích hợp.

## 15. Kiểm tra độc lập trong dữ liệu có thứ tự thời gian

Trong chuỗi thời gian, quan sát liên tiếp thường không độc lập. Ví dụ tải máy chủ tại thời điểm hiện tại có thể liên quan tải ở các thời điểm trước.

### 15.1. Tự tương quan

Với chuỗi \(X_t\), tự tương quan ở độ trễ \(k\) có dạng:

\[
\rho(k)=
\operatorname{Corr}(X_t,X_{t-k})
\]

Nếu các độ trễ có tự tương quan khác 0, giả thiết độc lập theo thời gian bị nghi ngờ.

### 15.2. Kiểm định Ljung–Box

Ljung–Box kiểm tra đồng thời một nhóm tự tương quan ở các độ trễ đầu. Thống kê thường dùng:

\[
Q=N(N+2)\sum_{k=1}^{h}
\frac{\widehat\rho(k)^2}{N-k}
\]

Trong một số điều kiện, \(Q\) được so sánh với phân phối Chi-square có số bậc tự do được điều chỉnh theo mô hình đã ước lượng.

Bác bỏ giả thuyết không có tự tương quan ở các độ trễ được kiểm tra cho thấy chuỗi còn cấu trúc phụ thuộc tuyến tính. Không bác bỏ không chứng minh chuỗi độc lập hoàn toàn; có thể còn phụ thuộc phi tuyến hoặc ở độ trễ khác.

### 15.3. Thiết kế chia tập dữ liệu

Nếu dữ liệu có thời gian, chia ngẫu nhiên từng dòng vào train/test có thể đưa các quan sát gần nhau hoặc cùng một sự kiện vào cả hai tập. Cách chia theo thời gian hoặc theo nhóm thường phù hợp hơn với mục tiêu đánh giá khả năng dự báo tương lai.

## 16. Kiểm định độc lập có điều kiện

Khi cần đánh giá \(X\perp Y\mid Z\), phải kiểm tra liệu liên hệ giữa \(X,Y\) còn tồn tại sau khi xét \(Z\).

Một số hướng tiếp cận:

- Với biến phân loại và phân tầng rõ, dùng bảng chéo theo từng tầng hoặc kiểm định Cochran–Mantel–Haenszel.
- Với mô hình đồ thị, so sánh phân phối chung có điều kiện với tích các phân phối biên có điều kiện.
- Với biến liên tục, dùng kiểm định độc lập có điều kiện chuyên biệt, mô hình hóa có điều kiện hoặc phương pháp kernel.
- Với dữ liệu quan sát, cần xem xét các biến gây nhiễu đã đo và chưa đo.

Hồi quy tuyến tính đơn giản có thể kiểm tra một dạng liên hệ có điều kiện, nhưng việc hai hệ số hồi quy không có ý nghĩa thống kê không chứng minh độc lập có điều kiện. Mô hình có thể bỏ sót quan hệ phi tuyến hoặc tương tác.

## 17. Đọc kết quả kiểm định đúng cách

Một kiểm định thống kê thường bắt đầu bằng giả thuyết không:

\[
H_0:\text{các biến độc lập}
\]

và giả thuyết đối:

\[
H_1:\text{các biến có phụ thuộc}
\]

p-value là xác suất, dưới \(H_0\) và mô hình lấy mẫu, quan sát được thống kê kiểm định ít nhất cực đoan như kết quả thực tế. Nó không phải xác suất \(H_0\) đúng.

### 17.1. Bác bỏ giả thuyết độc lập

Nếu p-value nhỏ hơn \(\alpha\), ta bác bỏ \(H_0\) theo quy tắc đã chọn. Kết quả cho thấy dữ liệu không phù hợp với mô hình độc lập ở mức ý nghĩa đó.

Cần tiếp tục đánh giá:

- Mức độ liên hệ lớn đến đâu?
- Liên hệ có ý nghĩa thực tế không?
- Có ngoại lệ hoặc sai lệch thiết kế nào không?
- Mối liên hệ có bền vững qua các nhóm hoặc thời gian không?

Với bảng phân loại, có thể báo cáo Cramér's V hoặc odds ratio cùng khoảng tin cậy. Với biến số, có thể báo cáo hệ số tương quan, distance correlation hoặc ước lượng thông tin tương hỗ cùng bất định.

### 17.2. Không bác bỏ giả thuyết độc lập

Nếu p-value lớn hơn hoặc bằng \(\alpha\), ta **không bác bỏ** \(H_0\). Điều này không có nghĩa đã chứng minh hai biến độc lập.

Có thể mẫu quá nhỏ, kiểm định thiếu lực, thống kê kiểm định không nhạy với dạng phụ thuộc đang tồn tại hoặc dữ liệu quá nhiễu.

Muốn đánh giá bằng chứng ủng hộ mức độc lập thực tế, có thể đặt trước một ngưỡng liên hệ có ý nghĩa và dùng khoảng tin cậy, kiểm định tương đương hoặc phân tích lực kiểm định. Kết luận cần nêu giới hạn phát hiện của thiết kế.

### 17.3. Ý nghĩa thống kê và ý nghĩa thực tế

Với mẫu rất lớn, một liên hệ nhỏ có thể cho p-value rất nhỏ. Ngược lại, mẫu nhỏ có thể không phát hiện một liên hệ đáng kể về thực tế.

Vì vậy cần báo cáo cả kích thước hiệu ứng và khoảng tin cậy, không chỉ p-value.

## 18. Nhiều phép kiểm định và lựa chọn sau khi xem dữ liệu

Nếu kiểm tra độc lập giữa rất nhiều cặp biến, xác suất có ít nhất một kết quả dương tính giả sẽ tăng.

Một số cách kiểm soát:

- Bonferroni: dùng mức ý nghĩa \(\alpha/m\) cho \(m\) kiểm định.
- Holm: điều chỉnh tuần tự, thường ít bảo thủ hơn Bonferroni.
- Benjamini–Hochberg: kiểm soát tỷ lệ phát hiện sai (FDR) dưới các điều kiện phù hợp.

Cần xác định trước nhóm giả thuyết chính, cách xử lý dữ liệu thiếu và quy tắc điều chỉnh. Nếu chỉ báo cáo các cặp có p-value nhỏ sau khi thử hàng nghìn cặp, kết luận có nguy cơ bị phóng đại.

## 19. Quy trình xây dựng và kiểm tra mô hình xác suất

Một quy trình có thể áp dụng cho hệ thống phần mềm, thí nghiệm hoặc dữ liệu quan sát:

1. **Nêu câu hỏi:** cần dự đoán, giải thích phân phối, đánh giá rủi ro hay mô phỏng hệ thống?
2. **Xác định đơn vị quan sát:** người, phiên, yêu cầu, thiết bị, thời điểm hay lần thử.
3. **Xác định biến:** miền giá trị, kiểu đo, cách mã hóa và xử lý giá trị thiếu.
4. **Xây không gian xác suất:** mô tả kết quả có thể và cơ chế sinh dữ liệu.
5. **Ước lượng phân phối biên và chung:** dùng bảng tần số, mật độ, biểu đồ và mô hình phù hợp.
6. **Nêu giả thiết độc lập:** ghi rõ biến nào độc lập đôi, độc lập đồng thời hay độc lập có điều kiện.
7. **Kiểm tra cơ chế:** xem thiết kế có hoàn lại hay không, có nhóm, lặp lại, thời gian hoặc tài nguyên chung không.
8. **Khám phá dữ liệu:** dùng bảng chéo, biểu đồ phân tán, tự tương quan và thống kê mô tả.
9. **Chọn kiểm định:** Chi-square/Fisher cho phân loại; tương quan hoặc kiểm định phụ thuộc tổng quát cho số; phương pháp có điều kiện cho phân tầng.
10. **Kiểm tra điều kiện kiểm định:** cỡ mẫu, tần số kỳ vọng, độc lập của đơn vị lấy mẫu, phân phối và số lần thử.
11. **Báo cáo kết quả:** thống kê kiểm định, bậc tự do nếu có, p-value, kích thước hiệu ứng, khoảng tin cậy và giới hạn.
12. **Đánh giá độ nhạy:** thử mô hình thay thế, phân tầng, bootstrap hoặc kiểm định trên tập dữ liệu khác.
13. **Quyết định dùng giả thiết:** giữ, nới lỏng hoặc thay bằng mô hình phụ thuộc; ghi rõ lý do.
14. **Kiểm tra dự báo:** so sánh xác suất dự đoán với dữ liệu mới hoặc dữ liệu được giữ lại.

### 19.1. Bảng chọn kiểm tra

| Dữ liệu và câu hỏi | Công cụ gợi ý | Điều cần lưu ý |
|---|---|---|
| Hai biến phân loại, bảng đủ lớn | Pearson Chi-square | Tần số kỳ vọng và đơn vị lấy mẫu |
| Bảng \(2\times2\), mẫu nhỏ/thưa | Fisher exact | Cách định nghĩa kiểm định hai phía |
| Hai biến số, quan hệ tuyến tính | Pearson correlation | Không kiểm tra mọi dạng phụ thuộc |
| Quan hệ đơn điệu theo thứ hạng | Spearman | Không đồng nghĩa độc lập |
| Phụ thuộc phi tuyến tổng quát | Distance correlation, HSIC, mutual information | Ước lượng và lựa chọn tham số |
| Chuỗi thời gian | ACF, Ljung–Box | Chỉ kiểm tra một số dạng/độ trễ |
| Độc lập có điều kiện theo tầng | CMH hoặc mô hình có điều kiện | Cần xác định đúng biến điều kiện |
| Nhiều cặp biến | Điều chỉnh Holm/FDR | Xác định họ kiểm định |

## 20. Những lỗi thường gặp

1. **Giả định độc lập chỉ vì hai biến có vẻ khác nhau:** tên biến khác nhau không nói lên cơ chế sinh dữ liệu.
2. **Nhầm không tương quan với độc lập:** hiệp phương sai bằng 0 chỉ loại bỏ liên hệ tuyến tính theo moment bậc hai.
3. **Chỉ kiểm tra độc lập đôi:** các biến có thể độc lập từng cặp nhưng không độc lập đồng thời.
4. **Nhầm độc lập với độc lập có điều kiện:** phải nêu rõ biến điều kiện và phân phối đang xét.
5. **Coi không bác bỏ \(H_0\) là chứng minh độc lập:** p-value lớn có thể do lực kiểm định thấp.
6. **Dùng Pearson để phát hiện mọi quan hệ:** tương quan Pearson chủ yếu đo liên hệ tuyến tính.
7. **Bỏ qua nhóm và lặp lại:** các dòng từ cùng đối tượng thường không độc lập.
8. **Xáo trộn dữ liệu chuỗi thời gian:** hoán vị tùy tiện phá cấu trúc phụ thuộc và tạo kiểm định không hợp lệ.
9. **Dùng Chi-square với ô kỳ vọng quá nhỏ:** cân nhắc Fisher exact hoặc phương pháp mô phỏng phù hợp.
10. **Nhầm p-value với xác suất giả thuyết không đúng:** p-value được tính dưới giả thuyết không và mô hình lấy mẫu.
11. **Chỉ báo cáo p-value:** cần thêm kích thước hiệu ứng và khoảng tin cậy.
12. **Bỏ qua kiểm định nhiều lần:** thử nhiều cặp biến làm tăng nguy cơ dương tính giả.
13. **Diễn giải phụ thuộc thành nhân quả:** kiểm định độc lập không tự xác định chiều nguyên nhân.
14. **Xem dữ liệu thiếu là giá trị 0:** thiếu quan sát cần được mô hình hóa riêng.
15. **Dùng giả thiết độc lập để đơn giản hóa mà không kiểm tra:** mô hình có thể đánh giá thấp bất định hoặc xác suất sự kiện đồng thời.

## 21. Bài tập tự kiểm tra

**Bài 1.** Một không gian xác suất gồm những thành phần nào?

**Đáp án:**

\[
(\Omega,\mathcal F,P)
\]

Trong đó \(\Omega\) là không gian mẫu, \(\mathcal F\) là tập biến cố và \(P\) là hàm xác suất.

**Bài 2.** Phân phối biên \(p_X(x)\) được suy ra từ phân phối chung rời rạc như thế nào?

**Đáp án:**

\[
p_X(x)=\sum_y p_{X,Y}(x,y)
\]

**Bài 3.** Phát biểu điều kiện độc lập của hai biến cố \(A,B\).

**Đáp án:**

\[
P(A\cap B)=P(A)P(B)
\]

**Bài 4.** Hai biến ngẫu nhiên rời rạc độc lập khi nào?

**Đáp án:** Khi \(p_{X,Y}(x,y)=p_X(x)p_Y(y)\) với mọi cặp giá trị.

**Bài 5.** Độc lập có kéo theo hiệp phương sai bằng 0 không?

**Đáp án:** Có, nếu các moment cần thiết tồn tại. Chiều ngược lại nói chung không đúng.

**Bài 6.** Ba biến độc lập đôi có nhất thiết độc lập đồng thời không?

**Đáp án:** Không. Ví dụ \(X=U,Y=V,Z=U\oplus V\) với \(U,V\) là hai bit độc lập công bằng.

**Bài 7.** Độc lập có điều kiện \(X\perp Y\mid Z\) có nghĩa gì?

**Đáp án:** Khi đã biết \(Z\), phân phối chung có điều kiện của \(X,Y\) phân tích thành tích hai phân phối biên có điều kiện.

**Bài 8.** Kiểm định Chi-square độc lập dùng tần số kỳ vọng nào?

**Đáp án:**

\[
E_{ij}=
\frac{(\text{tổng hàng }i)(\text{tổng cột }j)}{N}
\]

**Bài 9.** Khi nào cân nhắc Fisher exact thay cho Chi-square xấp xỉ?

**Đáp án:** Khi bảng \(2\times2\) có cỡ mẫu nhỏ hoặc tần số kỳ vọng thấp, khiến xấp xỉ Chi-square không đáng tin.

**Bài 10.** p-value lớn có chứng minh hai biến độc lập không?

**Đáp án:** Không. Nó chỉ cho biết chưa có đủ bằng chứng để bác bỏ giả thuyết độc lập theo kiểm định đã chọn.

**Bài 11.** Pearson correlation bằng 0 có chứng minh độc lập không?

**Đáp án:** Không nói chung. Kết luận tương đương chỉ có trong những lớp phân phối đặc biệt, chẳng hạn phân phối chuẩn hai chiều.

**Bài 12.** Vì sao phải điều chỉnh khi thực hiện nhiều kiểm định độc lập?

**Đáp án:** Vì số kiểm định tăng làm tăng xác suất xuất hiện ít nhất một kết quả dương tính giả; có thể dùng Holm, Bonferroni hoặc FDR tùy mục tiêu.

## Kết luận

Xây dựng mô hình xác suất bắt đầu từ việc xác định không gian mẫu, đơn vị quan sát và các biến ngẫu nhiên. Phân phối chung mô tả quan hệ giữa các biến; phân phối biên và có điều kiện giúp phân rã mô hình và tính xác suất.

Độc lập là một giả thiết toán học có nội dung chính xác: phân phối chung phải bằng tích các phân phối biên. Độc lập đồng thời mạnh hơn độc lập đôi; độc lập khác với không tương quan; độc lập có điều kiện phụ thuộc vào biến được điều kiện hóa. Những phân biệt này quyết định việc mô hình có thể dùng quy tắc nhân, phân phối nhị thức hoặc factorization trong mạng xác suất hay không.

Dữ liệu có thể cung cấp bằng chứng chống lại giả thiết độc lập thông qua bảng chéo, Chi-square, Fisher exact, tương quan, thông tin tương hỗ, kiểm định phụ thuộc tổng quát và phân tích chuỗi thời gian. Tuy nhiên, không bác bỏ giả thuyết độc lập không chứng minh giả thiết đúng. Cần kết hợp thiết kế lấy mẫu, kiến thức miền, kích thước hiệu ứng, khoảng tin cậy, lực kiểm định và kiểm tra trên dữ liệu mới.

Một mô hình đáng tin cậy phải nêu rõ biến nào được giả định độc lập, trong điều kiện nào, vì sao giả thiết hợp lý và kết luận nhạy thế nào nếu giả thiết bị vi phạm.
