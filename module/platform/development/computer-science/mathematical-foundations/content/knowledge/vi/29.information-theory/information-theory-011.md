# Mối liên hệ giữa thông tin, xác suất và lựa chọn biểu diễn

Một thông điệp hiếm gặp thường khiến ta bất ngờ hơn một thông điệp xuất hiện thường xuyên. Trong lý thuyết thông tin, trực giác này được mô tả bằng một đại lượng định lượng: xác suất càng nhỏ thì lượng thông tin riêng của kết quả càng lớn. Khi xét cả nguồn dữ liệu, kỳ vọng của lượng thông tin riêng tạo thành entropy. Entropy lại đặt ra giới hạn cơ bản cho số ký hiệu trung bình cần dùng để biểu diễn dữ liệu mà không mất thông tin.

Mối liên hệ giữa xác suất và biểu diễn xuất hiện rõ trong nén dữ liệu. Những ký hiệu xuất hiện thường xuyên có thể được gán mã ngắn; những ký hiệu hiếm hơn thường cần mã dài hơn. Một cách mã hóa tốt tận dụng phân phối xác suất của nguồn để giảm độ dài trung bình, nhưng không thể nén mọi nguồn xuống thấp hơn entropy mà vẫn bảo toàn thông tin theo các giả định của mô hình.

Bài học thuộc chương **Lý thuyết thông tin** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Module xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; người học rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học.

Sau bài học, người học có thể:

- Giải thích vì sao xác suất của một kết quả quyết định lượng thông tin riêng của kết quả đó.
- Tính lượng thông tin riêng bằng logarit và đổi giữa bit, nat và đơn vị Hartley.
- Định nghĩa entropy như lượng thông tin riêng kỳ vọng của một nguồn rời rạc.
- Phân biệt lượng thông tin của một kết quả với độ bất định trung bình của nguồn.
- Tính entropy, entropy có điều kiện và thông tin tương hỗ từ phân phối xác suất.
- Giải thích vì sao biểu diễn một-một giữ nguyên thông tin, còn phép gộp hoặc mất dữ liệu có thể làm giảm thông tin.
- So sánh mã độ dài cố định và mã độ dài biến đổi.
- Dùng bất đẳng thức Kraft và giới hạn entropy để đánh giá một mã.
- Giải thích cách xác suất định hướng lựa chọn độ dài mã, cũng như ảnh hưởng của mô hình xác suất sai.
- Nhận biết các đánh đổi giữa nén, khả năng giải mã, độ trễ và tính đơn giản của biểu diễn.

## 1. Dữ liệu, thông tin và biểu diễn

Ba khái niệm thường xuất hiện cùng nhau nhưng có ý nghĩa khác nhau.

- **Dữ liệu** là các ký hiệu hoặc giá trị được ghi nhận, truyền đi hay lưu trữ.
- **Thông tin** mô tả mức độ một kết quả làm giảm sự không chắc chắn về điều đang xét.
- **Biểu diễn** là cách dùng một bảng chữ cái, chuỗi ký hiệu hoặc cấu trúc để mã hóa dữ liệu.

Ví dụ, một hệ thống ghi trạng thái máy chủ bằng hai giá trị "OK" và "ERROR". Nếu gần như mọi lần ghi nhận đều là "OK", việc nhìn thấy "OK" ít gây bất ngờ hơn việc nhìn thấy "ERROR". Tuy nhiên, khi lưu trữ, ta vẫn phải chọn cách biểu diễn hai trạng thái: dùng một bit, dùng chuỗi ký tự, hay dùng một định dạng có thêm trường thời gian và mã máy chủ.

Lý thuyết thông tin nối ba khái niệm này:

1. Xác suất mô tả mức thường gặp của mỗi kết quả.
2. Lượng thông tin riêng đo độ bất ngờ của một kết quả theo xác suất đó.
3. Entropy lấy trung bình lượng thông tin riêng trên toàn bộ nguồn.
4. Mã hóa tìm cách biểu diễn nguồn với độ dài trung bình gần giới hạn entropy.

Cần phân biệt lượng thông tin theo mô hình xác suất với ý nghĩa ngữ nghĩa của thông điệp. Một chuỗi hiếm có thể có lượng thông tin Shannon cao nhưng không nhất thiết có ý nghĩa thực tế sâu sắc hơn một chuỗi phổ biến.

## 2. Xác suất và lượng thông tin riêng

Giả sử \(X\) là biến ngẫu nhiên rời rạc và \(x\) là một kết quả có xác suất:

\[
P(X=x)=p(x)>0.
\]

**Lượng thông tin riêng** (self-information hoặc surprisal) của kết quả \(x\) được định nghĩa:

\[
\boxed{
I(x)=-\log_b p(x)=\log_b\frac{1}{p(x)}.
}
\]

Cơ số \(b\) của logarit quyết định đơn vị đo:

- \(b=2\): bit.
- \(b=e\): nat.
- \(b=10\): hartley, đôi khi gọi là dit.

Trong khoa học máy tính, bit là đơn vị được dùng phổ biến nhất.

### 2.1. Vì sao xác suất nhỏ tạo ra nhiều thông tin?

Nếu một kết quả có xác suất lớn, ta ít bất ngờ khi nó xảy ra. Nếu một kết quả có xác suất nhỏ, việc quan sát nó làm giảm nhiều sự không chắc chắn.

Ví dụ:

| Xác suất \(p(x)\) | Lượng thông tin \(-\log_2p(x)\) |
|---:|---:|
| \(1\) | \(0\) bit |
| \(1/2\) | \(1\) bit |
| \(1/4\) | \(2\) bit |
| \(1/8\) | \(3\) bit |
| \(1/16\) | \(4\) bit |

Một kết quả chắc chắn có lượng thông tin riêng bằng 0 vì nó không tạo ra bất ngờ. Một kết quả có xác suất \(1/8\) mang 3 bit thông tin riêng.

### 2.2. Tính chất cơ bản

Với \(0<p(x)\leq1\):

\[
I(x)\geq0.
\]

Nếu \(p(x)=1\), thì \(I(x)=0\). Khi xác suất giảm, lượng thông tin tăng.

Nếu hai kết quả độc lập có xác suất \(p(x)\) và \(p(y)\), xác suất đồng thời bằng tích:

\[
p(x,y)=p(x)p(y).
\]

Khi đó:

\[
\begin{aligned}
I(x,y)
&=-\log_b(p(x)p(y))\\
&=-\log_b p(x)-\log_b p(y)\\
&=I(x)+I(y).
\end{aligned}
\]

Vì vậy, lượng thông tin riêng cộng được đối với các kết quả độc lập.

### 2.3. Ví dụ: kết quả của một phép thử

Một cảm biến báo động với xác suất 0.01 trong mỗi khoảng thời gian quan sát. Khi báo động xảy ra, lượng thông tin riêng là:

\[
I(\text{báo động})
=-\log_2(0.01)
\approx6.644\text{ bit}.
\]

Nếu trạng thái bình thường có xác suất 0.99:

\[
I(\text{bình thường})
=-\log_2(0.99)
\approx0.0145\text{ bit}.
\]

Báo động hiếm có lượng thông tin riêng lớn hơn nhiều so với trạng thái bình thường. Điều này nói về độ bất ngờ theo mô hình xác suất, không khẳng định báo động luôn hữu ích hoặc chính xác.

### 2.4. Kết quả có xác suất bằng 0

Nếu \(p(x)=0\), biểu thức \(-\log p(x)\) tiến tới vô hạn. Một kết quả xác suất 0 không xuất hiện trong mô hình; do đó lượng thông tin riêng của nó không cần được dùng để mô tả các kết quả quan sát thông thường.

Khi tính entropy, ta dùng quy ước:

\[
0\log_b0=0,
\]

theo giới hạn \(\lim_{p\to0^+}p\log p=0\).

## 3. Từ lượng thông tin riêng đến entropy

Lượng thông tin riêng mô tả một kết quả cụ thể. Nhưng trước khi quan sát nguồn, ta thường muốn biết trung bình cần bao nhiêu thông tin để mô tả một kết quả được sinh ra.

**Entropy Shannon** của biến ngẫu nhiên rời rạc \(X\) là kỳ vọng của lượng thông tin riêng:

\[
\boxed{
H(X)=E[I(X)]
=-\sum_{x\in\mathcal X}p(x)\log_b p(x).
}
\]

Với cơ số 2, entropy được đo bằng bit.

Entropy mô tả độ bất định trung bình của nguồn theo phân phối xác suất. Nó không phải lượng thông tin riêng của mọi kết quả và cũng không phải độ dài chính xác của từng thông điệp đã mã hóa.

### 3.1. Ví dụ: đồng xu công bằng

Với đồng xu công bằng:

\[
P(H)=P(T)=\frac12.
\]

Mỗi kết quả có 1 bit thông tin riêng. Do đó:

\[
\begin{aligned}
H(X)
&=-\frac12\log_2\frac12
-\frac12\log_2\frac12\\
&=1\text{ bit}.
\end{aligned}
\]

Trung bình mỗi lần tung cung cấp 1 bit thông tin.

### 3.2. Ví dụ: đồng xu lệch

Giả sử:

\[
P(H)=0.9,\qquad P(T)=0.1.
\]

Entropy là:

\[
\begin{aligned}
H(X)
&=-0.9\log_2 0.9-0.1\log_2 0.1\\
&\approx0.469\text{ bit}.
\end{aligned}
\]

Entropy nhỏ hơn 1 bit vì kết quả đã dễ dự đoán hơn. Kết quả hiếm \(T\) mang lượng thông tin riêng lớn:

\[
I(T)=-\log_2 0.1\approx3.322\text{ bit},
\]

nhưng nó chỉ xảy ra 10% số lần. Kết quả phổ biến \(H\) mang ít thông tin riêng:

\[
I(H)=-\log_2 0.9\approx0.152\text{ bit}.
\]

Entropy cân bằng cả độ bất ngờ và xác suất xuất hiện.

### 3.3. Entropy của nguồn xác định

Nếu \(X\) luôn nhận cùng một giá trị \(x_0\), thì:

\[
P(X=x_0)=1.
\]

Do đó:

\[
H(X)=-1\log_2 1=0.
\]

Nguồn không có bất định: trước khi quan sát, ta đã biết kết quả.

## 4. Các tính chất của entropy

### 4.1. Entropy không âm

Vì \(0\leq p(x)\leq1\), nên \(-\log_b p(x)\geq0\) với mọi xác suất dương. Do đó:

\[
\boxed{H(X)\geq0.}
\]

### 4.2. Entropy cực đại khi phân phối đều

Nếu \(X\) có \(n\) kết quả có thể xảy ra, thì:

\[
\boxed{H(X)\leq\log_b n.}
\]

Dấu bằng xảy ra khi tất cả kết quả có xác suất bằng nhau:

\[
p(x)=\frac1n.
\]

Khi nguồn phân phối đều, ta khó dự đoán kết quả nhất và entropy đạt cực đại.

Có thể chứng minh giới hạn này bằng độ phân kỳ KL. Gọi \(U\) là phân phối đều trên \(n\) kết quả, \(U(x)=1/n\). Vì:

\[
D_{\mathrm{KL}}(P\|U)
=\sum_xp(x)\log_b\frac{p(x)}{1/n}
=\log_b n-H(X)\geq0,
\]

nên \(H(X)\leq\log_b n\). Độ phân kỳ bằng 0 khi \(P=U\), tức mọi kết quả có xác suất bằng nhau.

### 4.3. Ví dụ so sánh

Một nguồn có bốn ký hiệu:

- Nếu mỗi ký hiệu có xác suất \(1/4\), entropy bằng \(2\) bit.
- Nếu xác suất lần lượt là \(0.7,0.1,0.1,0.1\), entropy nhỏ hơn \(2\) bit.
- Nếu một ký hiệu có xác suất 1, entropy bằng 0.

Cùng một tập ký hiệu không có nghĩa entropy như nhau. Phân phối xác suất mới quyết định entropy.

### 4.4. Entropy và số trạng thái hiệu dụng

Có thể diễn giải:

\[
2^{H(X)}
\]

là số trạng thái đồng xác suất tương đương về mức độ bất định, trong một cách nhìn trực giác. Ví dụ entropy 2 bit tương ứng với 4 trạng thái đồng xác suất; entropy 1 bit tương ứng với 2 trạng thái đồng xác suất.

Đại lượng này đôi khi được gọi là số trạng thái hiệu dụng. Nó không nhất thiết là số phần tử thực sự trong miền giá trị của \(X\).

## 5. Thông tin chung của nhiều biến

Nếu cần mô tả đồng thời hai biến \(X,Y\), ta dùng phân phối chung:

\[
p(x,y)=P(X=x,Y=y).
\]

Entropy chung là:

\[
\boxed{
H(X,Y)=-\sum_x\sum_y p(x,y)\log_2p(x,y).
}
\]

Entropy chung đo độ bất định của cặp \((X,Y)\).

### 5.1. Quy tắc chuỗi

Entropy chung có thể tách thành:

\[
\boxed{
H(X,Y)=H(X)+H(Y\mid X).
}
\]

Trong đó \(H(Y\mid X)\) là entropy có điều kiện: độ bất định trung bình còn lại của \(Y\) sau khi biết \(X\).

Tương tự:

\[
H(X,Y)=H(Y)+H(X\mid Y).
\]

### 5.2. Entropy có điều kiện

Với \(P(X=x)>0\), entropy của \(Y\) khi biết \(X=x\) là:

\[
H(Y\mid X=x)
=-\sum_yP(y\mid x)\log_2P(y\mid x).
\]

Lấy trung bình theo các giá trị \(x\):

\[
\boxed{
H(Y\mid X)
=\sum_xP(x)H(Y\mid X=x).
}
\]

Biết \(X\) thường không làm tăng độ bất định trung bình của \(Y\):

\[
\boxed{H(Y\mid X)\leq H(Y).}
\]

Đẳng thức xảy ra khi \(X,Y\) độc lập.

### 5.3. Ví dụ: bit được truyền qua kênh có lỗi

Giả sử \(X\) là bit gửi đi, phân bố đều trên 0 và 1. Kênh truyền lật bit với xác suất \(\varepsilon\), độc lập với bit gửi. Gọi \(Y\) là bit nhận.

Khi biết \(X\), độ bất định của \(Y\) chỉ đến từ việc kênh có lật bit hay không:

\[
H(Y\mid X)=h_2(\varepsilon),
\]

với entropy nhị phân:

\[
h_2(\varepsilon)
=-\varepsilon\log_2\varepsilon
-(1-\varepsilon)\log_2(1-\varepsilon).
\]

Nếu \(\varepsilon=0\), kênh không lỗi và \(H(Y\mid X)=0\). Nếu \(\varepsilon=0.5\), bit nhận hoàn toàn không dự đoán được từ bit gửi và entropy có điều kiện bằng 1 bit.

## 6. Thông tin tương hỗ: biết biến này giúp gì về biến kia?

**Thông tin tương hỗ** (mutual information) đo lượng thông tin trung bình mà một biến cung cấp về biến còn lại:

\[
\boxed{
I(X;Y)=H(X)-H(X\mid Y).
}
\]

Theo quy tắc chuỗi:

\[
\boxed{
I(X;Y)=H(X)+H(Y)-H(X,Y).
}
\]

Cũng có thể viết:

\[
I(X;Y)=H(Y)-H(Y\mid X).
\]

Thông tin tương hỗ đối xứng:

\[
I(X;Y)=I(Y;X).
\]

### 6.1. Ý nghĩa

- Nếu biết \(Y\) giúp dự đoán \(X\) tốt hơn, thông tin tương hỗ dương.
- Nếu \(X,Y\) độc lập, biết \(Y\) không làm giảm bất định về \(X\), nên \(I(X;Y)=0\).
- Thông tin tương hỗ đo được cả phụ thuộc phi tuyến, không chỉ quan hệ tuyến tính.

Với biến rời rạc:

\[
\boxed{
I(X;Y)\geq0.
}
\]

Đẳng thức bằng 0 khi và chỉ khi \(X,Y\) độc lập.

Thông tin tương hỗ cũng chính là độ phân kỳ giữa phân phối chung và tích hai phân phối biên:

\[
I(X;Y)
=D_{\mathrm{KL}}\left(P_{XY}\middle\|P_XP_Y\right).
\]

Vì KL divergence không âm, thông tin tương hỗ không âm. Nó bằng 0 chính xác khi phân phối chung phân tích thành tích hai phân phối biên, tức \(X,Y\) độc lập.

### 6.2. Ví dụ XOR

Cho \(X,Y\) là hai bit công bằng và độc lập, đặt:

\[
Z=X\oplus Y,
\]

trong đó \(\oplus\) là phép XOR.

Biết \(X\) riêng lẻ không giúp dự đoán \(Z\), vì \(Y\) vẫn công bằng:

\[
I(X;Z)=0.
\]

Tương tự:

\[
I(Y;Z)=0.
\]

Nhưng khi biết cả \(X,Y\), ta xác định chính xác \(Z\). Vì vậy:

\[
H(Z\mid X,Y)=0.
\]

Ví dụ này cho thấy thông tin tương hỗ giữa từng cặp có thể bằng 0 trong khi một quan hệ phụ thuộc chung vẫn tồn tại giữa ba biến. Không nên chỉ kiểm tra từng cặp khi phân tích một hệ nhiều biến.

## 7. Xác suất định hướng độ dài mã

Một cách biểu diễn dữ liệu là gán cho mỗi ký hiệu một **từ mã** (codeword). Độ dài từ mã được ký hiệu \(\ell(x)\).

Nếu dùng bảng chữ cái mã có \(D\) ký hiệu, mỗi vị trí trong từ mã có \(D\) khả năng. Với mã nhị phân, \(D=2\) và độ dài được đo bằng bit.

Ý tưởng nén dựa trên xác suất:

- Ký hiệu thường gặp có thể được gán từ mã ngắn.
- Ký hiệu hiếm có thể được gán từ mã dài.
- Độ dài trung bình được tính theo xác suất xuất hiện.

Độ dài mã trung bình là:

\[
\boxed{
L=E[\ell(X)]=\sum_xp(x)\ell(x).
}
\]

Đây là đại lượng để so sánh hiệu quả mã hóa trên nhiều lần sinh dữ liệu, không phải độ dài của một thông điệp cụ thể.

### 7.1. Mã độ dài cố định

Nếu nguồn có \(n\) ký hiệu, mã độ dài cố định cần ít nhất:

\[
\boxed{\ell=\lceil\log_D n\rceil}
\]

ký hiệu mã cho mỗi phần tử, với cách mã hóa trực tiếp các ký hiệu.

Ví dụ, bốn ký hiệu có thể được mã hóa bằng hai bit:

| Ký hiệu | Mã |
|---|---|
| A | 00 |
| B | 01 |
| C | 10 |
| D | 11 |

Mỗi ký hiệu luôn dùng 2 bit, bất kể xác suất của nó.

### 7.2. Mã độ dài biến đổi

Mã độ dài biến đổi cho phép mỗi ký hiệu có độ dài khác nhau. Nếu xác suất không đồng đều, ta có thể giảm độ dài trung bình bằng cách gán mã ngắn cho ký hiệu phổ biến.

Tuy nhiên, mã phải giải mã được duy nhất. Một điều kiện thuận tiện là mã **tiền tố** (prefix-free): không có từ mã nào là tiền tố của từ mã khác.

Ví dụ:

| Ký hiệu | Từ mã | Độ dài |
|---|---|---:|
| A | 0 | 1 |
| B | 10 | 2 |
| C | 110 | 3 |
| D | 111 | 3 |

Mã này là tiền tố. Khi đọc chuỗi bit từ trái sang phải, ta có thể xác định từng ký hiệu mà không cần dấu phân cách giữa các từ mã.

## 8. Bất đẳng thức Kraft và giới hạn mã hóa

Với mã tiền tố trên bảng chữ cái có \(D\) ký hiệu, độ dài từ mã \(\ell_1,\ldots,\ell_n\) phải thỏa:

\[
\boxed{
\sum_{i=1}^{n}D^{-\ell_i}\leq1.
}
\]

Đây là **bất đẳng thức Kraft**. Ngược lại, nếu một tập độ dài số nguyên dương thỏa bất đẳng thức này, có thể xây dựng một mã tiền tố với các độ dài đó trên bảng chữ cái \(D\) ký hiệu.

Với mã nhị phân:

\[
\sum_i2^{-\ell_i}\leq1.
\]

Bất đẳng thức này thể hiện rằng các từ mã phải có đủ không gian trong cây mã để không từ mã nào nằm bên trong nhánh của một từ mã khác.

### 8.1. Kiểm tra ví dụ

Với các độ dài \(1,2,3,3\):

\[
2^{-1}+2^{-2}+2^{-3}+2^{-3}
=\frac12+\frac14+\frac18+\frac18=1.
\]

Mã đạt dấu bằng trong bất đẳng thức Kraft, nghĩa là cây mã được lấp đầy theo cách không còn nhánh tiền tố trống có thể dùng thêm mà vẫn giữ các độ dài hiện tại.

### 8.2. Giới hạn entropy cho độ dài mã trung bình

Với mã nhị phân giải mã duy nhất, độ dài trung bình thỏa:

\[
\boxed{L\geq H(X).}
\]

Nói cách khác, không thể nén một nguồn rời rạc xuống số bit trung bình thấp hơn entropy mà vẫn mã hóa không mất mát trong mô hình đã xét.

Ta có thể thấy giới hạn này từ bất đẳng thức Kraft–McMillan. Với các độ dài mã \(\ell_i\), đặt:

\[
K=\sum_i2^{-\ell_i}\leq1,\qquad
r_i=\frac{2^{-\ell_i}}K.
\]

Các \(r_i\) tạo thành một phân phối xác suất. Khi đó:

\[
\begin{aligned}
L-H(X)
&=\sum_ip_i\ell_i+\sum_ip_i\log_2p_i\\
&=D_{\mathrm{KL}}(P\|R)-\log_2K\\
&\geq0.
\end{aligned}
\]

Ở đây \(R\) là phân phối có xác suất \(r_i\). Bất đẳng thức cuối đúng vì KL divergence không âm và \(K\leq1\). Lập luận áp dụng cho mã tiền tố; với mã giải mã duy nhất, bất đẳng thức Kraft–McMillan cũng bảo đảm điều kiện cần tương ứng.

Có thể xây dựng mã Shannon với độ dài:

\[
\ell(x)=\lceil-\log_2p(x)\rceil.
\]

Mã tiền tố tương ứng tồn tại theo bất đẳng thức Kraft, và độ dài trung bình thỏa:

\[
\boxed{H(X)\leq L<H(X)+1.}
\]

Vì vậy entropy là giới hạn dưới, còn các mã thực tế có thể tiến gần giới hạn này.

Thật vậy, từ định nghĩa độ dài Shannon:

\[
\ell_i=\lceil-\log_2p_i\rceil
\]

ta có \(2^{-\ell_i}\leq p_i\), nên:

\[
\sum_i2^{-\ell_i}\leq\sum_ip_i=1.
\]

Do đó tồn tại mã tiền tố có các độ dài này. Mặt khác:

\[
-\log_2p_i\leq\ell_i<-\log_2p_i+1.
\]

Nhân với \(p_i\), cộng theo \(i\), ta thu được \(H(X)\leq L<H(X)+1\).

## 9. Ví dụ đầy đủ: chọn biểu diễn theo xác suất

Xét nguồn có bốn ký hiệu với phân phối:

\[
P(A)=0.5,\quad P(B)=0.25,\quad P(C)=0.125,\quad P(D)=0.125.
\]

### 9.1. Tính lượng thông tin riêng

| Ký hiệu | Xác suất | Lượng thông tin riêng |
|---|---:|---:|
| A | 0.5 | 1 bit |
| B | 0.25 | 2 bit |
| C | 0.125 | 3 bit |
| D | 0.125 | 3 bit |

Ký hiệu A phổ biến nhất nên cần ít thông tin riêng nhất. C và D hiếm hơn nên có lượng thông tin riêng lớn hơn.

### 9.2. Tính entropy

\[
\begin{aligned}
H(X)
&=0.5(1)+0.25(2)+0.125(3)+0.125(3)\\
&=0.5+0.5+0.375+0.375\\
&=1.75\text{ bit}.
\end{aligned}
\]

### 9.3. So sánh hai cách mã hóa

**Cách 1: mã cố định**

Dùng hai bit cho mỗi ký hiệu. Độ dài trung bình:

\[
L_{\text{fixed}}=2\text{ bit}.
\]

**Cách 2: mã tiền tố biến đổi**

Dùng:

| Ký hiệu | Mã | Độ dài |
|---|---|---:|
| A | 0 | 1 |
| B | 10 | 2 |
| C | 110 | 3 |
| D | 111 | 3 |

Độ dài trung bình:

\[
\begin{aligned}
L_{\text{variable}}
&=0.5(1)+0.25(2)+0.125(3)+0.125(3)\\
&=1.75\text{ bit}.
\end{aligned}
\]

Trong ví dụ này, độ dài trung bình bằng entropy. Mã biến đổi tiết kiệm trung bình \(2-1.75=0.25\) bit trên mỗi ký hiệu so với mã cố định.

Ví dụ minh họa cách xác suất định hướng lựa chọn biểu diễn: ký hiệu phổ biến được mã ngắn, ký hiệu hiếm được mã dài. Nó cũng cho thấy entropy không phải độ dài của từng mã riêng lẻ; entropy là độ dài thông tin trung bình theo phân phối.

## 10. Mã Huffman và lựa chọn mã thực tế

**Mã Huffman** xây dựng một mã tiền tố có độ dài trung bình nhỏ nhất trong lớp mã tiền tố nhị phân mã hóa từng ký hiệu một.

Ý tưởng thuật toán:

1. Tạo một nút cho mỗi ký hiệu, gắn trọng số là xác suất của ký hiệu.
2. Chọn hai nút có trọng số nhỏ nhất.
3. Ghép chúng thành một nút cha có trọng số bằng tổng hai trọng số.
4. Lặp lại cho đến khi còn một cây.
5. Gán 0 và 1 cho hai nhánh của mỗi nút; đường từ gốc đến lá là từ mã.

Các ký hiệu xác suất thấp thường nằm sâu hơn trong cây, nên có từ mã dài hơn. Ký hiệu xác suất cao thường nằm gần gốc, nên có từ mã ngắn hơn.

### 10.1. Ví dụ với ba ký hiệu

Cho:

\[
P(A)=0.8,\quad P(B)=0.1,\quad P(C)=0.1.
\]

Một mã Huffman có thể là:

| Ký hiệu | Mã | Độ dài |
|---|---|---:|
| A | 0 | 1 |
| B | 10 | 2 |
| C | 11 | 2 |

Độ dài trung bình:

\[
L=0.8(1)+0.1(2)+0.1(2)=1.2\text{ bit}.
\]

Entropy nguồn:

\[
\begin{aligned}
H(X)
&=-0.8\log_2 0.8-2(0.1\log_2 0.1)\\
&\approx0.922\text{ bit}.
\end{aligned}
\]

Ta có:

\[
0.922\leq1.2<1.922.
\]

Mã Huffman nằm trong giới hạn entropy nhưng không nhất thiết đạt đúng entropy với từng ký hiệu riêng lẻ.

### 10.2. Khi nào dùng Huffman?

Huffman phù hợp khi:

- Nguồn có tập ký hiệu hữu hạn hoặc có thể mô hình hóa thành bảng ký hiệu.
- Xác suất hoặc tần suất tương đối của ký hiệu có thể ước lượng.
- Cần mã tiền tố, giải mã tuần tự và độ dài nguyên theo bit.
- Chi phí xây dựng bảng mã chấp nhận được.

Nếu phân phối thay đổi theo ngữ cảnh, một bảng Huffman tĩnh có thể không hiệu quả. Khi đó có thể dùng mã thích nghi, mã theo khối hoặc mã hóa số học.

## 11. Mô hình xác suất và độ dài mã thực tế

Mã hóa thường dựa trên một mô hình xác suất \(Q\). Nhưng dữ liệu thực tế có thể được sinh theo phân phối \(P\). Nếu mô hình mã hóa không khớp nguồn, độ dài mã trung bình sẽ tăng.

**Entropy chéo** (cross-entropy) của \(P\) theo \(Q\) là:

\[
\boxed{
H(P,Q)
=-\sum_xP(x)\log_2Q(x).
}
\]

Nếu mã gán độ dài gần \(-\log_2Q(x)\), thì độ dài trung bình khi dữ liệu thực sự theo \(P\) gần entropy chéo.

### 11.1. Phân rã bằng KL divergence

**Độ phân kỳ Kullback–Leibler** (KL divergence) là:

\[
\boxed{
D_{\mathrm{KL}}(P\|Q)
=
\sum_xP(x)\log_2\frac{P(x)}{Q(x)}.
}
\]

Ta có:

\[
\boxed{
H(P,Q)=H(P)+D_{\mathrm{KL}}(P\|Q).
}
\]

KL divergence không âm và bằng 0 khi \(P=Q\) trên miền hỗ trợ. Vì vậy, mô hình xác suất càng khác nguồn thật thì chi phí mã trung bình theo mô hình đó càng có thể cao hơn entropy thật.

Nếu tồn tại \(x\) sao cho \(P(x)>0\) nhưng \(Q(x)=0\), entropy chéo và KL divergence là vô hạn. Mô hình đã gán xác suất 0 cho một kết quả thực tế có thể xuất hiện, nên không thể mã hóa nó bằng mô hình ấy.

### 11.2. Ví dụ mô hình không khớp

Giả sử nguồn thực tế là:

\[
P(A)=P(B)=0.5,
\]

nhưng mô hình mã hóa dự đoán:

\[
Q(A)=0.9,\qquad Q(B)=0.1.
\]

Entropy thực tế:

\[
H(P)=1\text{ bit}.
\]

Entropy chéo:

\[
\begin{aligned}
H(P,Q)
&=-0.5\log_2 0.9-0.5\log_2 0.1\\
&\approx1.737\text{ bit}.
\end{aligned}
\]

Phần chi phí tăng do mô hình không khớp là:

\[
D_{\mathrm{KL}}(P\|Q)\approx0.737\text{ bit}.
\]

Điều này giải thích vì sao mô hình xác suất tốt là thành phần quan trọng của bộ nén. Chọn mã tối ưu theo một phân phối sai vẫn có thể cho kết quả kém trên dữ liệu thực.

## 12. Lựa chọn biểu diễn có làm thay đổi thông tin không?

Cần phân biệt nội dung nguồn với cách biểu diễn nội dung đó.

### 12.1. Biến đổi một-một không mất thông tin

Nếu \(Y=g(X)\) là một phép biến đổi một-một trên các giá trị có xác suất dương, ta có thể khôi phục \(X\) từ \(Y\). Khi đó:

\[
\boxed{H(Y)=H(X).}
\]

Ví dụ, đổi tên các trạng thái "A", "B", "C" thành "0", "1", "2" không làm thay đổi entropy nếu phép đổi tên là một-một và phân phối được giữ nguyên.

Một cách mã hóa nhị phân khác có thể làm chuỗi dài hoặc ngắn hơn, nhưng nếu giải mã khôi phục chính xác ký hiệu ban đầu, nội dung thông tin vẫn được bảo toàn.

### 12.2. Phép gộp làm giảm hoặc giữ nguyên entropy

Nếu \(Y=g(X)\) là phép biến đổi xác định nhưng không một-một, một số giá trị của \(X\) bị gộp thành cùng giá trị \(Y\). Khi đó:

\[
\boxed{H(Y)\leq H(X).}
\]

Ví dụ, nguồn có bốn trạng thái A, B, C, D. Nếu biểu diễn chỉ giữ thông tin "A hay không phải A", ba trạng thái B, C, D bị gộp lại. Biểu diễn mới có thể mất khả năng phân biệt chúng và entropy không tăng.

Đây là nén có mất thông tin ở mức biểu diễn; muốn khôi phục dữ liệu ban đầu thì cần thêm thông tin phụ.

### 12.3. Mã hóa không mất dữ liệu và nén có mất dữ liệu

- **Nén không mất dữ liệu** cho phép giải mã khôi phục chính xác đầu vào. Các thuật toán như Huffman, LZ và mã hóa số học thuộc nhóm này khi được dùng theo thiết kế không mất dữ liệu.
- **Nén có mất dữ liệu** loại bỏ hoặc xấp xỉ một phần thông tin để giảm kích thước, chẳng hạn giảm độ phân giải ảnh hoặc lượng tử hóa âm thanh.

Entropy của biến sau lượng tử hóa có thể thấp hơn vì nhiều giá trị gốc được ánh xạ vào cùng một mức. Đổi lại, ta không thể khôi phục chính xác giá trị ban đầu chỉ từ biểu diễn đã nén.

### 12.4. Định lý xử lý dữ liệu

Nếu \(X\to Y\to Z\) tạo thành một chuỗi Markov, nghĩa là \(Z\) chỉ nhận thông tin về \(X\) thông qua \(Y\), thì:

\[
\boxed{I(X;Z)\leq I(X;Y).}
\]

Một phép xử lý dữ liệu xác định hoặc ngẫu nhiên không thể tạo thêm thông tin về nguồn \(X\) mà đầu vào \(Y\) chưa chứa. Nó có thể giữ nguyên, làm giảm hoặc loại bỏ một phần thông tin.

Định lý này giúp phân tích các bước biến đổi trong hệ thống: chuẩn hóa, lượng tử hóa, trích xuất đặc trưng và chuyển đổi định dạng.

## 13. Các lựa chọn biểu diễn trong hệ thống máy tính

Trong thực tế, lựa chọn biểu diễn chịu ảnh hưởng của xác suất, nhưng còn phụ thuộc khả năng giải mã, tốc độ xử lý, bộ nhớ và yêu cầu tương thích.

### 13.1. Mã cố định và mã biến đổi

Mã cố định dễ truy cập trực tiếp vì mỗi phần tử có cùng số bit. Mã biến đổi có thể giảm kích thước trung bình khi phân phối không đều, nhưng cần cơ chế xác định ranh giới giữa các từ mã.

Ví dụ, một bảng trạng thái có 256 giá trị có thể dùng 8 bit cố định. Nếu một trạng thái xuất hiện 99% thời gian và các trạng thái còn lại rất hiếm, mã biến đổi có thể giảm độ dài trung bình, nhưng chi phí giải mã và lưu bảng mã cần được tính đến.

### 13.2. Biểu diễn nhị phân và văn bản

Một số nguyên có thể được lưu bằng dạng nhị phân cố định, dạng văn bản thập phân hoặc dạng văn bản có dấu phân cách. Các cách biểu diễn có độ dài byte khác nhau.

Nếu phép chuyển đổi là một-một và giải mã được, thông tin nội dung không đổi; chỉ chi phí lưu trữ và truyền tải thay đổi.

Ví dụ, Base64 chuyển nhóm byte thành các ký tự thuộc bảng chữ cái văn bản. Nó thuận tiện khi cần truyền dữ liệu nhị phân qua hệ thống chỉ xử lý văn bản, nhưng thường làm kích thước tăng khoảng một phần ba, chưa tính phần đệm. Base64 là mã hóa biểu diễn, không phải nén.

### 13.3. Biểu diễn có ngữ cảnh

Xác suất của một ký hiệu có thể phụ thuộc vào các ký hiệu trước đó. Ví dụ, trong văn bản tiếng Việt, xác suất xuất hiện một chữ cái phụ thuộc vào chữ đứng trước và cấu trúc từ.

Một mô hình không ngữ cảnh dùng:

\[
P(X_i=x)
\]

cho từng ký hiệu. Một mô hình có ngữ cảnh dùng:

\[
P(X_i=x\mid X_1,\ldots,X_{i-1})
\]

hoặc một phần lịch sử gần nhất.

Nếu mô hình nắm bắt được phụ thuộc, entropy có điều kiện có thể thấp hơn entropy biên:

\[
H(X_i\mid X_{i-1})\leq H(X_i).
\]

Nhờ đó bộ mã hóa có thể khai thác cấu trúc để giảm số bit trung bình.

### 13.4. Độ dài khối và chi phí phụ trợ

Mã hóa từng ký hiệu có thể chưa đạt gần entropy nếu từ mã phải có độ dài nguyên và dùng một bảng mã cố định. Mã hóa theo khối nhiều ký hiệu có thể biểu diễn phân phối chung hiệu quả hơn, nhưng cần:

- Bộ nhớ để gom khối.
- Thời gian chờ trước khi mã hóa hoặc giải mã.
- Cơ chế đồng bộ và xử lý khối cuối.
- Thông tin phụ để mô tả mô hình hoặc bảng mã.

Trong nguồn độc lập và đồng phân phối, entropy của khối \(n\) ký hiệu bằng \(nH(X)\). Khi mã hóa khối dài, chi phí làm tròn độ dài mã có thể được phân bổ trên nhiều ký hiệu, giúp độ dài trung bình mỗi ký hiệu tiến gần entropy hơn.

## 14. Entropy của nguồn và độ dài thông điệp

Entropy là giới hạn trung bình theo mô hình nguồn, không phải lời hứa rằng mọi thông điệp đều có độ dài bằng entropy.

Một thông điệp chứa nhiều ký hiệu phổ biến có thể được mã hóa ngắn hơn mức trung bình. Một thông điệp chứa nhiều ký hiệu hiếm có thể dài hơn mức trung bình.

Với nguồn độc lập và đồng phân phối, định lý mã hóa nguồn Shannon cho biết có thể mã hóa các khối dài với số bit trung bình trên mỗi ký hiệu tiến gần \(H(X)\) tùy ý khi kích thước khối tăng, trong giới hạn mã hóa không mất dữ liệu và bỏ qua hoặc xử lý riêng chi phí phụ trợ.

Điều này không có nghĩa mọi chuỗi hữu hạn đều có thể nén. Một chuỗi cụ thể có thể vốn đã khó nén hoặc thậm chí dài hơn sau khi thêm tiêu đề, bảng mã và thông tin đồng bộ.

### 14.1. Nén không làm giảm entropy của nguồn

Nén không mất dữ liệu thay đổi biểu diễn để giảm độ dài trung bình. Nó không làm thay đổi phân phối của thông điệp gốc và không xóa thông tin của thông điệp.

Nếu mã hóa không mất dữ liệu là một phép ánh xạ một-một giữa thông điệp và từ mã, entropy của hai biến tương ứng bằng nhau. Sự tiết kiệm đến từ việc mã có độ dài biến đổi và tận dụng xác suất không đồng đều, chứ không phải loại bỏ thông tin.

## 15. Quy trình chọn cách biểu diễn

Khi thiết kế cách lưu hoặc truyền dữ liệu, có thể dùng quy trình sau:

1. **Xác định nguồn.** Nêu rõ tập ký hiệu, đơn vị dữ liệu và điều kiện vận hành.
2. **Ước lượng phân phối.** Thu thập tần suất hoặc xây dựng mô hình xác suất có cơ sở.
3. **Tính entropy.** Dùng entropy để ước lượng giới hạn dưới cho độ dài trung bình không mất dữ liệu.
4. **Chọn kiểu mã.** So sánh mã cố định, mã tiền tố, Huffman, mã số học hoặc mã theo khối.
5. **Kiểm tra giải mã.** Bảo đảm người nhận có thể khôi phục dữ liệu theo yêu cầu.
6. **Đánh giá mô hình.** So sánh phân phối dự đoán với dữ liệu thực và ước lượng chi phí do sai lệch.
7. **Đo chi phí hệ thống.** Tính cả tiêu đề, bảng mã, bộ nhớ, thời gian xử lý và độ trễ.
8. **Xác định có mất mát hay không.** Nếu dùng lượng tử hóa hoặc gộp trạng thái, nêu rõ thông tin nào không thể khôi phục.
9. **Thử trên dữ liệu đại diện.** Đánh giá độ dài thực tế, không chỉ dựa vào entropy lý thuyết.
10. **Theo dõi khi nguồn thay đổi.** Cập nhật mô hình hoặc chọn mã thích nghi nếu phân phối thay đổi theo thời gian.

## 16. Những lỗi thường gặp

**Nhầm lượng thông tin riêng với entropy.** Lượng thông tin riêng mô tả một kết quả; entropy là kỳ vọng của lượng thông tin riêng trên toàn bộ phân phối.

**Cho rằng kết quả phổ biến mang nhiều thông tin hơn.** Theo định nghĩa Shannon, kết quả càng hiếm thì lượng thông tin riêng càng lớn.

**Coi entropy là độ dài chính xác của mọi thông điệp.** Entropy là giới hạn trung bình theo nguồn; độ dài mã của từng thông điệp có thể khác nhau.

**Quên cơ số logarit.** Log cơ số 2 cho bit, log tự nhiên cho nat. Không nêu cơ số sẽ dễ gây nhầm đơn vị.

**Cho rằng entropy chỉ phụ thuộc số lượng ký hiệu.** Entropy phụ thuộc cả phân phối xác suất. Cùng một tập ký hiệu nhưng phân phối khác nhau sẽ có entropy khác nhau.

**Cho rằng mã ngắn tùy ý có thể gán cho mọi ký hiệu.** Độ dài từ mã phải thỏa điều kiện giải mã, chẳng hạn bất đẳng thức Kraft đối với mã tiền tố.

**Nhầm mã hóa với nén.** Base64 là cách biểu diễn để truyền dữ liệu qua bảng ký tự phù hợp; nó thường làm dữ liệu dài hơn chứ không nén.

**Cho rằng biến đổi một-một làm thay đổi lượng thông tin.** Đổi tên hoặc đổi định dạng có thể thay đổi số byte nhưng vẫn bảo toàn nội dung nếu giải mã chính xác.

**Cho rằng mọi phép gộp đều không mất mát.** Nếu nhiều giá trị nguồn trở thành cùng một giá trị đích, không thể khôi phục giá trị ban đầu nếu không có thông tin phụ.

**Dùng mô hình xác suất không khớp.** Mã tối ưu theo mô hình sai có thể tạo độ dài trung bình cao hơn dự kiến; entropy chéo và KL divergence giúp lượng hóa phần chi phí này.

**Bỏ qua phụ thuộc giữa các ký hiệu.** Mô hình độc lập có thể bỏ lỡ cấu trúc ngữ cảnh và làm entropy ước lượng cao hơn entropy có điều kiện.

**So sánh hai bộ nén chỉ bằng tỷ lệ nén.** Cần xem cả dữ liệu đầu vào, độ dài mẫu, tiêu đề, tốc độ, độ trễ và yêu cầu khôi phục.

## 17. Bài tập tự kiểm tra

**Bài 1 — Lượng thông tin riêng.** Một kết quả có xác suất \(1/16\). Tính lượng thông tin riêng theo bit.

**Bài 2 — So sánh độ bất ngờ.** Hai sự kiện có xác suất lần lượt là 0.8 và 0.05. Sự kiện nào có lượng thông tin riêng lớn hơn? Giải thích.

**Bài 3 — Entropy nhị phân.** Một nguồn có hai ký hiệu với xác suất 0.75 và 0.25. Tính entropy theo bit.

**Bài 4 — Entropy cực đại.** Một nguồn có 8 ký hiệu đồng xác suất. Tính entropy và giải thích vì sao đạt cực đại.

**Bài 5 — Phân phối không đều.** Một nguồn có xác suất \((0.5,0.25,0.125,0.125)\). Tính entropy.

**Bài 6 — Mã độ dài cố định.** Một nguồn có 10 ký hiệu khác nhau. Cần tối thiểu bao nhiêu bit cố định cho mỗi ký hiệu?

**Bài 7 — Độ dài mã trung bình.** Với phân phối ở bài 5 và độ dài mã lần lượt là \(1,2,3,3\), tính độ dài trung bình.

**Bài 8 — Kiểm tra Kraft.** Một mã nhị phân có độ dài \(1,2,3,3\). Tính tổng Kraft và cho biết điều kiện tiền tố có thể thỏa hay không.

**Bài 9 — Thông tin tương hỗ.** Nếu \(X,Y\) độc lập, \(I(X;Y)\) bằng bao nhiêu? Vì sao?

**Bài 10 — Mô hình sai.** Nguồn thực tế có \(P(A)=P(B)=0.5\), mô hình mã hóa dùng \(Q(A)=0.9,Q(B)=0.1\). Tính entropy chéo \(H(P,Q)\) gần đúng.

**Bài 11 — Biến đổi biểu diễn.** Một phép đổi tên mỗi trạng thái bằng một mã duy nhất và có thể đảo ngược. Entropy có thay đổi không? Giải thích.

**Bài 12 — Gộp trạng thái.** Một biểu diễn chỉ ghi "thành công" hoặc "không thành công", trong đó nhiều loại lỗi khác nhau bị gộp vào nhóm thứ hai. Việc này có thể ảnh hưởng thông tin ra sao?

**Đáp án gợi ý:**

1. \(I=-\log_2(1/16)=4\) bit.
2. Sự kiện có xác suất 0.05 hiếm hơn nên có lượng thông tin riêng lớn hơn: \(-\log_2(0.05)\approx4.322\) bit, so với \(-\log_2(0.8)\approx0.322\) bit.
3. \(H=-0.75\log_2 0.75-0.25\log_2 0.25\approx0.8113\) bit.
4. \(H=\log_2 8=3\) bit; phân phối đều đạt cực đại trên 8 ký hiệu.
5. \(H=0.5(1)+0.25(2)+0.125(3)+0.125(3)=1.75\) bit.
6. \(\lceil\log_2 10\rceil=4\) bit.
7. \(L=0.5(1)+0.25(2)+0.125(3)+0.125(3)=1.75\) bit.
8. \(2^{-1}+2^{-2}+2^{-3}+2^{-3}=1\). Điều kiện Kraft được thỏa; tồn tại mã tiền tố với các độ dài đó.
9. Bằng 0, vì biết một biến không làm giảm bất định về biến còn lại khi chúng độc lập.
10. \(H(P,Q)=-0.5\log_2 0.9-0.5\log_2 0.1\approx1.737\) bit.
11. Không. Phép đổi tên một-một có thể đảo ngược nên giữ nguyên phân phối theo một phép đổi nhãn và giữ nguyên entropy.
12. Entropy của biểu diễn gộp không lớn hơn entropy của trạng thái chi tiết. Nó giảm hoặc giữ nguyên vì người nhận không còn phân biệt được các loại lỗi đã bị gộp.

## 18. Kết luận học tập

Xác suất quyết định lượng thông tin riêng của một kết quả:

\[
I(x)=-\log_2P(x).
\]

Entropy là lượng thông tin riêng trung bình của nguồn:

\[
H(X)=-\sum_xP(x)\log_2P(x).
\]

Entropy có điều kiện và thông tin tương hỗ mô tả lượng bất định còn lại và lượng thông tin một biến cung cấp cho biến khác. Các đại lượng này giúp hiểu cấu trúc phụ thuộc của nguồn, kể cả những quan hệ không tuyến tính.

Khi lựa chọn biểu diễn, xác suất gợi ý cách gán độ dài mã: kết quả phổ biến có thể dùng mã ngắn, kết quả hiếm dùng mã dài. Bất đẳng thức Kraft ràng buộc các độ dài mã có thể giải mã, còn entropy đặt giới hạn dưới cho độ dài trung bình của mã không mất dữ liệu. Mô hình xác suất sai làm tăng chi phí mã, được mô tả bằng entropy chéo và KL divergence.

Trong khoa học máy tính, các ý tưởng này hỗ trợ nén dữ liệu, truyền thông, thiết kế định dạng và phân tích chuỗi ký hiệu. Khi so sánh các biểu diễn, cần tách biệt thông tin của nguồn với số byte của định dạng, đồng thời xác định rõ yêu cầu giải mã, mức mất mát cho phép và độ phù hợp của mô hình xác suất.
