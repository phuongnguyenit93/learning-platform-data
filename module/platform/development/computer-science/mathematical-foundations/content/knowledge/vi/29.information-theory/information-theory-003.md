# Entropy chung, entropy có điều kiện và quy tắc chuỗi

Một bit cân bằng có entropy bằng một bit. Hai bit cân bằng có tổng cộng bao nhiêu thông tin bất định? Câu trả lời phụ thuộc chúng liên hệ với nhau thế nào. Nếu hai bit độc lập, cần mô tả cả hai. Nếu bit thứ hai luôn là bản sao của bit thứ nhất, biết bit đầu đã biết luôn bit sau.

**Entropy chung** đo bất định của một cặp hoặc một nhóm biến. **Entropy có điều kiện** đo phần bất định còn lại sau khi biết một biến khác, tính trung bình theo những thông tin có thể quan sát. **Quy tắc chuỗi** nối chúng bằng một đẳng thức: mô tả cả nhóm có thể được tách thành các bước mô tả tuần tự.

Trong chương **Lý thuyết thông tin**, bài học này xây dựng các công thức từ phân bố xác suất rời rạc, chứng minh quy tắc chuỗi và dùng các ví dụ về bit, tín hiệu và quan hệ hàm để hiểu tác động của sự phụ thuộc.

## 1. Phạm vi và ký hiệu

Xét các biến ngẫu nhiên rời rạc \(X,Y\) nhận giá trị trong các tập hữu hạn \(\mathcal X,\mathcal Y\). Giới hạn hữu hạn làm mọi entropy trong bài hữu hạn, tránh các biểu thức không xác định kiểu \(\infty-\infty\).

Ký hiệu phân bố chung:

\[
p(x,y)=P(X=x,Y=y).
\]

Các phân bố biên là:

\[
p_X(x)=\sum_yp(x,y),
\qquad
p_Y(y)=\sum_xp(x,y).
\]

Với \(p_Y(y)>0\), phân bố có điều kiện của \(X\) là:

\[
p(x\mid y)=\frac{p(x,y)}{p_Y(y)}.
\]

Ta dùng logarit cơ số 2, nên entropy có đơn vị **bit**. Quy ước:

\[
0\log_20=0
\]

được hiểu qua giới hạn, hoặc đơn giản là bỏ các hạng có trọng số xác suất bằng 0.

Entropy của một biến là:

\[
H(X)=-\sum_xp_X(x)\log_2p_X(x).
\]

Nó là kỳ vọng lượng tự thông tin \(-\log_2p_X(X)\), không phải xác suất của một biến cố và không bắt buộc nhỏ hơn 1.

## 2. Entropy chung: coi cặp giá trị là một kết quả

Cặp \((X,Y)\) cũng là một biến ngẫu nhiên, nhận giá trị trong \(\mathcal X\times\mathcal Y\). Entropy chung được định nghĩa:

\[
\boxed{H(X,Y)=-\sum_x\sum_yp(x,y)\log_2p(x,y).}
\]

Nó đo mức bất định trung bình khi cần xác định **cả hai giá trị cùng nhau**.

Không thể tính entropy chung chỉ bằng cách nhìn số giá trị của từng biến, cũng không mặc định bằng tổng hai entropy riêng. Phân bố chung quyết định các cặp nào thực sự xảy ra và xác suất của chúng.

### 2.1. Ví dụ hai bit độc lập cân bằng

Nếu \(X,Y\) độc lập và mỗi bit bằng 0 hoặc 1 với xác suất \(1/2\), bảng chung là:

| \(X\backslash Y\) | 0 | 1 |
|---|---:|---:|
| 0 | \(1/4\) | \(1/4\) |
| 1 | \(1/4\) | \(1/4\) |

Mỗi cặp có lượng tự thông tin 2 bit. Do đó:

\[
H(X,Y)=-4\cdot\frac14\log_2\frac14=2.
\]

Ta cũng có \(H(X)=H(Y)=1\), nên entropy chung bằng tổng trong trường hợp độc lập này.

### 2.2. Ví dụ hai bit giống nhau

Cho \(X\) cân bằng và \(Y=X\). Bảng chung:

| \(X\backslash Y\) | 0 | 1 |
|---|---:|---:|
| 0 | \(1/2\) | 0 |
| 1 | 0 | \(1/2\) |

Chỉ hai cặp có thể xảy ra, mỗi cặp xác suất \(1/2\):

\[
H(X,Y)=1.
\]

Hai biến riêng vẫn có entropy bằng 1. Nhưng ghép chúng không tạo 2 bit bất định vì bit sau không cung cấp một lựa chọn độc lập mới.

Việc lưu cặp bằng hai vị trí nhị phân không thay đổi kết quả toán học này. Độ dài biểu diễn đang dùng và entropy nguồn là hai đại lượng khác nhau.

## 3. Entropy ở một điều kiện cụ thể

Với một giá trị \(y\) có \(p_Y(y)>0\), định nghĩa:

\[
\boxed{
H(X\mid Y=y)=-\sum_xp(x\mid y)\log_2p(x\mid y).
}
\]

Đây là entropy của phân bố còn lại khi đã biết chính xác \(Y=y\).

Nếu điều kiện xác định luôn \(X\), phân bố chỉ còn một giá trị có xác suất 1 và entropy bằng 0. Nếu trong điều kiện đó có hai giá trị đồng khả năng, entropy bằng 1 bit.

Với \(p_Y(y)=0\), phân bố có điều kiện dạng tỷ số chưa được xác định. Khi tính entropy có điều kiện trung bình, ta chỉ cộng các \(y\) có xác suất dương, không cần gán một phân bố tùy ý cho nhánh không xuất hiện.

## 4. Entropy có điều kiện là một trung bình có trọng số

Định nghĩa:

\[
\boxed{
H(X\mid Y)=\sum_{y:p_Y(y)>0}p_Y(y)H(X\mid Y=y).
}
\]

Thay công thức bên trong:

\[
\boxed{
H(X\mid Y)
=-\sum_{x,y:p(x,y)>0}p(x,y)\log_2p(x\mid y).
}
\]

Đây là kỳ vọng lượng thông tin còn cần để xác định \(X\) khi \(Y\) đã được cung cấp.

Cần phân biệt:

| Ký hiệu | Ý nghĩa |
|---|---|
| \(H(X)\) | Bất định về \(X\) trước khi biết \(Y\) |
| \(H(X\mid Y=y)\) | Bất định trong một nhánh điều kiện cụ thể |
| \(H(X\mid Y)\) | Trung bình bất định còn lại qua mọi nhánh \(Y\) |

Không lấy trung bình đều các entropy nhánh trừ khi các giá trị \(Y\) thực sự đồng khả năng. Nhánh hiếm có trọng số nhỏ hơn nhánh phổ biến.

### Ví dụ các nhánh có độ bất định khác nhau

Cho bảng phân bố chung:

| \(X\backslash Y\) | \(Y=0\) | \(Y=1\) | Biên của \(X\) |
|---|---:|---:|---:|
| \(X=0\) | \(1/2\) | \(1/4\) | \(3/4\) |
| \(X=1\) | 0 | \(1/4\) | \(1/4\) |
| Biên của \(Y\) | \(1/2\) | \(1/2\) | 1 |

- Nếu \(Y=0\), ta biết \(X=0\), nên \(H(X\mid Y=0)=0\).
- Nếu \(Y=1\), \(X\) cân bằng giữa 0 và 1, nên \(H(X\mid Y=1)=1\).

Vì mỗi nhánh có xác suất \(1/2\):

\[
\boxed{H(X\mid Y)=\frac12\cdot0+\frac12\cdot1=0{,}5\text{ bit}.}
\]

Entropy biên của \(X\) là:

\[
H(X)=-\frac34\log_2\frac34-\frac14\log_2\frac14
\approx0{,}8113\text{ bit}.
\]

## 5. Quy tắc chuỗi cho hai biến

Ta có đẳng thức:

\[
\boxed{H(X,Y)=H(Y)+H(X\mid Y).}
\]

Đổi vai trò hai biến:

\[
\boxed{H(X,Y)=H(X)+H(Y\mid X).}
\]

### 5.1. Chứng minh từ quy tắc nhân xác suất

Với mọi cặp có \(p(x,y)>0\):

\[
p(x,y)=p_Y(y)p(x\mid y).
\]

Lấy logarit:

\[
-\log_2p(x,y)
=-\log_2p_Y(y)-\log_2p(x\mid y).
\]

Nhân với \(p(x,y)\) rồi cộng:

\[
\begin{aligned}
H(X,Y)
&=-\sum_{x,y}p(x,y)\log_2p_Y(y)\\
&\quad-\sum_{x,y}p(x,y)\log_2p(x\mid y).
\end{aligned}
\]

Hạng đầu bằng:

\[
-\sum_yp_Y(y)\log_2p_Y(y)=H(Y),
\]

vì tổng theo \(x\) của \(p(x,y)\) là \(p_Y(y)\). Hạng sau là \(H(X\mid Y)\), cho đẳng thức cần chứng minh.

Các tổng được hiểu trên những hạng có xác suất dương, nên không có phép logarit của 0 cần được tính trực tiếp.

### 5.2. Ý nghĩa mô tả tuần tự

Để xác định cặp \((X,Y)\), có thể:

1. Xác định \(Y\).
2. Với giá trị \(Y\) đã biết, xác định phần còn chưa biết của \(X\).

Entropy chung bằng tổng hai phần bất định trung bình đó. Ta cũng có thể làm theo thứ tự ngược lại; tổng cuối cùng không đổi.

Điều này là một đẳng thức của entropy. Nếu diễn giải qua mã hóa nhị phân cụ thể, độ dài từ mã còn có ràng buộc số nguyên, quy tắc giải mã và cơ chế xử lý khối. Không mặc định entropy luôn bằng đúng số bit vật lý của một bản ghi đơn lẻ.

## 6. Áp dụng quy tắc chuỗi vào bảng ví dụ

Với bảng ở phần trước, \(Y\) là bit cân bằng nên:

\[
H(Y)=1.
\]

Entropy chung tính trực tiếp:

\[
\begin{aligned}
H(X,Y)
&=-\frac12\log_2\frac12
-2\cdot\frac14\log_2\frac14\\
&=\frac12+1\\
&=1{,}5\text{ bit}.
\end{aligned}
\]

Quy tắc chuỗi cho:

\[
H(Y)+H(X\mid Y)=1+0{,}5=1{,}5.
\]

Theo thứ tự khác:

\[
H(Y\mid X)=H(X,Y)-H(X)
\approx1{,}5-0{,}8113=0{,}6887.
\]

Như vậy:

\[
H(X\mid Y)=0{,}5\ne H(Y\mid X)\approx0{,}6887.
\]

Entropy chung đối xứng, nhưng entropy có điều kiện nói chung không đối xứng. Biết một biến giúp xác định biến kia theo một phân bố khác, không có lý do hai phần bất định còn lại phải bằng nhau.

## 7. Các bất đẳng thức quan trọng

Trong phạm vi biến rời rạc hữu hạn:

\[
\boxed{0\le H(X\mid Y)\le H(X).}
\]

Do quy tắc chuỗi:

\[
\boxed{\max(H(X),H(Y))\le H(X,Y)\le H(X)+H(Y).}
\]

### 7.1. Tại sao entropy có điều kiện không âm?

Mỗi phân bố có điều kiện là một phân bố rời rạc. Các xác suất trong \((0,1]\) có \(-\log_2p\ge0\), nên từng entropy nhánh không âm. Trung bình có trọng số không âm cũng không âm.

Vì thế, biết thêm thành phần của một cặp không thể làm entropy chung nhỏ hơn entropy của thành phần riêng lẻ.

### 7.2. Tại sao biết thêm biến làm giảm entropy trung bình?

Phân bố biên là hỗn hợp của các phân bố có điều kiện:

\[
p_X(x)=\sum_yp_Y(y)p(x\mid y).
\]

Entropy là một hàm lõm của phân bố. Do đó entropy của hỗn hợp không nhỏ hơn trung bình entropy của các thành phần:

\[
H(X)\ge\sum_yp_Y(y)H(X\mid Y=y)=H(X\mid Y).
\]

Tính lõm ở đây có thể thấy từ hàm \(g(u)=-u\log_2u\), có đạo hàm bậc hai âm khi \(u>0\), rồi cộng theo từng giá trị \(x\).

Cận trên entropy chung sau đó suy ra từ:

\[
H(X,Y)=H(Y)+H(X\mid Y)\le H(Y)+H(X).
\]

### 7.3. Điều kiện đạt đẳng thức

Ta có:

\[
\boxed{H(X\mid Y)=H(X)\iff X,Y\text{ độc lập}.}
\]

Nếu độc lập, mọi phân bố \(p(x\mid y)\) ở nhánh xác suất dương bằng phân bố biên \(p_X(x)\), nên biết \(Y\) không làm thay đổi bất định về \(X\).

Chiều ngược lại theo tính lõm nghiêm ngặt: để trung bình hỗn hợp đạt đúng entropy biên, các phân bố điều kiện có trọng số dương phải giống nhau và bằng phân bố biên. Đó chính là điều kiện độc lập.

Tương đương:

\[
H(X,Y)=H(X)+H(Y)\iff X,Y\text{ độc lập}.
\]

Không suy độc lập chỉ từ việc hai biến có cùng entropy. Hai bản sao của một bit cân bằng có entropy riêng giống nhau nhưng phụ thuộc hoàn toàn.

## 8. Giảm trung bình không nghĩa giảm trong mọi nhánh

Bất đẳng thức:

\[
H(X\mid Y)\le H(X)
\]

là phát biểu sau khi **lấy trung bình theo \(Y\)**. Nó không nói:

\[
H(X\mid Y=y)\le H(X)
\]

cho mọi \(y\).

Trong bảng ví dụ:

\[
H(X)\approx0{,}8113,
\qquad
H(X\mid Y=1)=1.
\]

Nhánh \(Y=1\) làm \(X\) trở thành cân bằng, bất định hơn phân bố biên vốn thiên về 0. Nhánh \(Y=0\) lại xác định hoàn toàn \(X\). Trung bình hai nhánh là 0,5, thấp hơn 0,8113.

Quan sát cụ thể có thể đưa ta vào một tình huống khó đoán hơn. Điều định lý bảo đảm là thông tin bổ sung không làm tăng bất định **kỳ vọng** trước khi biết sẽ quan sát nhánh nào.

Phân biệt này quan trọng khi đọc entropy theo nhóm: một nhóm có entropy cao hơn toàn bộ dữ liệu không tự mâu thuẫn với tính chất của entropy có điều kiện.

## 9. Entropy bằng 0 và quan hệ hàm

Trong mô hình hữu hạn:

\[
\boxed{H(X\mid Y)=0}
\]

khi và chỉ khi \(X\) được xác định bởi \(Y\) với xác suất 1. Tức tồn tại hàm \(f\) sao cho:

\[
X=f(Y)
\]

trên những kết quả có thể xảy ra, ngoài tập xác suất 0 nếu có.

Lý do: trung bình các entropy nhánh không âm bằng 0 chỉ khi mỗi nhánh có xác suất dương đều có entropy 0. Một phân bố hữu hạn có entropy 0 khi nó tập trung vào một giá trị duy nhất.

### 9.1. Xác định theo một hướng chưa đủ cho hướng ngược

Cho \(Y\) đều trên \(\{0,1,2,3\}\), và đặt:

\[
X=Y\bmod2.
\]

Biết \(Y\) xác định được \(X\), nên:

\[
H(X\mid Y)=0.
\]

Nhưng biết \(X\) chỉ cho biết tính chẵn lẻ của \(Y\), còn hai khả năng đồng xác suất:

\[
H(Y\mid X)=1\text{ bit}.
\]

Ta có:

\[
H(Y)=2,
\qquad H(X)=1,
\qquad H(X,Y)=2.
\]

Phép lấy chẵn lẻ đã mất một bit bất định về giá trị gốc. Quy tắc chuỗi ghi lại chính xác phần bị mất đó.

### 9.2. Hệ quả cho phép biến đổi dữ liệu

Với \(X=f(Y)\):

\[
H(X,Y)=H(Y),
\]

và:

\[
\boxed{H(f(Y))\le H(Y).}
\]

Một hàm xác định trên một biến hữu hạn không tự tạo thêm entropy. Nếu hàm một-một trên các giá trị có xác suất dương, ta có thể khôi phục \(Y\) từ đầu ra, và entropy được giữ nguyên.

Nếu chương trình bổ sung nguồn ngẫu nhiên mới, đầu ra không còn chỉ là hàm của \(Y\) ban đầu; phải đưa nguồn đó vào mô hình trước khi áp dụng kết luận này.

## 10. Ví dụ kênh nhị phân có nhiễu

Cho \(X\) là bit cân bằng. Một bit nhiễu \(N\) độc lập với \(X\), có:

\[
P(N=1)=\varepsilon,
\qquad P(N=0)=1-\varepsilon.
\]

Đầu ra:

\[
Y=X\mathbin{\mathrm{XOR}}N.
\]

\(N=1\) lật bit; \(N=0\) giữ nguyên. Phân bố chung:

| \(X\backslash Y\) | 0 | 1 |
|---|---:|---:|
| 0 | \((1-\varepsilon)/2\) | \(\varepsilon/2\) |
| 1 | \(\varepsilon/2\) | \((1-\varepsilon)/2\) |

Cả \(X,Y\) đều cân bằng, nên:

\[
H(X)=H(Y)=1.
\]

Đặt hàm entropy nhị phân:

\[
h_2(u)=-u\log_2u-(1-u)\log_2(1-u),
\]

với hai hạng biên được hiểu qua quy ước \(0\log0=0\). Khi biết \(X\), sự bất định của \(Y\) tương ứng với bit nhiễu:

\[
H(Y\mid X)=h_2(\varepsilon).
\]

Do bảng đối xứng trong mô hình đầu vào cân bằng:

\[
H(X\mid Y)=h_2(\varepsilon).
\]

Quy tắc chuỗi cho:

\[
\boxed{H(X,Y)=1+h_2(\varepsilon).}
\]

### 10.1. Trường hợp xác suất lật bằng 10%

Với \(\varepsilon=0{,}1\):

\[
h_2(0{,}1)\approx0{,}4690.
\]

Vì vậy:

\[
H(X,Y)\approx1{,}4690\text{ bit}.
\]

Biết đầu ra còn để lại trung bình khoảng 0,4690 bit bất định về đầu vào trong mô hình này.

### 10.2. Ba trường hợp biên có ý nghĩa khác nhau

- \(\varepsilon=0\): \(Y=X\), nên entropy có điều kiện bằng 0.
- \(\varepsilon=1/2\): đầu ra độc lập với đầu vào, nên entropy có điều kiện bằng 1.
- \(\varepsilon=1\): \(Y=1-X\), nên vẫn khôi phục được đầu vào hoàn toàn; entropy có điều kiện lại bằng 0.

Xác suất lật 100% không tạo bất định nếu ta biết cơ chế luôn lật. Điều gây khó đoán là sự không chắc chắn về việc lật, không chỉ số lần đầu ra khác đầu vào.

## 11. Quy tắc chuỗi cho nhiều biến

Với các biến rời rạc hữu hạn \(X_1,\ldots,X_n\):

\[
\boxed{
H(X_1,\ldots,X_n)
=\sum_{i=1}^{n}H(X_i\mid X_1,\ldots,X_{i-1}).
}
\]

Hạng đầu được hiểu là \(H(X_1)\).

Có thể suy ra bằng quy tắc nhân phân bố chung:

\[
p(x_1,\ldots,x_n)
=p(x_1)\prod_{i=2}^{n}p(x_i\mid x_1,\ldots,x_{i-1}),
\]

rồi lấy logarit và kỳ vọng, hoặc áp dụng lặp lại quy tắc chuỗi hai biến.

Ta được phép đổi thứ tự mô tả các biến. Những entropy có điều kiện thành phần có thể đổi, nhưng tổng luôn bằng cùng một entropy chung.

### 11.1. Độc lập tương hỗ và độc lập từng đôi

Nếu các biến độc lập tương hỗ:

\[
H(X_1,\ldots,X_n)=\sum_iH(X_i).
\]

Độc lập từng đôi chưa đủ cho đẳng thức với nhiều biến.

Ví dụ, \(X,Y\) là hai bit độc lập cân bằng, và:

\[
Z=X\mathbin{\mathrm{XOR}}Y.
\]

Mỗi biến có entropy 1; mỗi cặp độc lập. Nhưng biết \(X,Y\) xác định \(Z\), nên:

\[
\begin{aligned}
H(X,Y,Z)
&=H(X)+H(Y\mid X)+H(Z\mid X,Y)\\
&=1+1+0\\
&=2,
\end{aligned}
\]

không phải 3.

Thông tin phụ thuộc có thể nằm trong một quan hệ giữa ba biến mà mọi cặp riêng lẻ không bộc lộ.

### 11.2. Một biến có thể hữu ích chỉ khi đi cùng biến khác

Trong cùng ví dụ:

\[
H(X\mid Z)=1,
\]

vì biết XOR mà chưa biết \(Y\) không giúp đoán \(X\). Nhưng:

\[
H(X\mid Y,Z)=0,
\]

vì \(X=Y\mathbin{\mathrm{XOR}}Z\).

Không đánh giá toàn bộ giá trị thông tin của một nhóm biến chỉ bằng hiệu quả từng biến khi đứng một mình.

## 12. Quy tắc chuỗi có thêm điều kiện

Với biến bổ sung \(Z\), ta có:

\[
\boxed{H(X,Y\mid Z)=H(X\mid Z)+H(Y\mid X,Z).}
\]

Entropy ở mỗi vế lấy trung bình trên những điều kiện có xác suất dương. Có thể chứng minh quy tắc cho từng nhánh \(Z=z\), rồi lấy trung bình theo \(z\).

Một hệ quả khác là:

\[
\boxed{H(X\mid Y,Z)\le H(X\mid Y).}
\]

Biết thêm \(Z\) không làm tăng bất định còn lại trung bình, khi thông tin \(Y\) đã được giữ cố định trong cả hai biểu thức.

Đẳng thức xảy ra khi \(X,Z\) độc lập có điều kiện theo \(Y\): ở mọi nhánh \(Y=y\) có xác suất dương, biết thêm \(Z\) không làm thay đổi phân bố của \(X\).

Như trước, đây là một bất đẳng thức trung bình. Không suy rằng mọi giá trị cụ thể \((y,z)\) đều làm entropy nhánh nhỏ hơn entropy ở nhánh \(y\).

Độc lập không điều kiện và độc lập có điều kiện là hai tính chất khác nhau. Không bỏ hoặc thêm điều kiện vào một giả thiết độc lập mà không có lập luận.

## 13. Ý nghĩa đối với mô hình dự đoán và mô tả dữ liệu

Giả sử \(X\) là loại kết quả cần dự đoán, \(Y\) là thông tin đầu vào được cung cấp.

- \(H(X)\) đo bất định trước khi biết đầu vào.
- \(H(X\mid Y)\) đo bất định còn lại nếu biết chính xác \(Y\) và phân bố thật.
- \(H(X)-H(X\mid Y)\) là mức giảm entropy trung bình nhờ \(Y\), luôn không âm trong mô hình hữu hạn.

Đây là một đặc điểm của phân bố thật hoặc phân bố mô hình đã xác định. Một chương trình dự đoán cụ thể chưa chắc tận dụng được hết thông tin trong \(Y\). Sai số dự đoán thực tế còn phụ thuộc cách huấn luyện, dữ liệu hữu hạn và mục tiêu đánh giá.

Entropy có điều kiện cũng không bằng xác suất phân loại sai. Ví dụ, một bit lỗi hiếm có entropy thấp vì thường đoán được giá trị phổ biến, nhưng quan hệ định lượng giữa entropy và lỗi cần những kết quả riêng.

Với mô tả tuần tự một bản ghi gồm nhiều trường, quy tắc chuỗi cho biết có thể tận dụng sự phụ thuộc bằng cách mô tả một trường dựa trên những trường đã biết. Mô hình giả định các trường độc lập có thể bỏ qua những quan hệ giảm bất định đó.

Nhưng tính toán trên một bảng tần số mẫu chỉ cho entropy của phân bố thực nghiệm. Ước lượng entropy của nguồn tạo dữ liệu, nhất là khi có nhiều loại hiếm, là một bài toán thống kê có độ không chắc chắn riêng.

## 14. Tính từ một bảng phân bố chung

Một quy trình trực tiếp là:

1. Kiểm tra mọi ô không âm và tổng xác suất bằng 1.
2. Cộng hàng và cột để có các phân bố biên.
3. Tính entropy biên và entropy chung từ các ô dương.
4. Tính entropy có điều kiện trực tiếp hoặc qua quy tắc chuỗi.
5. Đối chiếu các đẳng thức và bất đẳng thức cần thỏa.

Giả mã cho hai đại lượng:

```text
Hjoint = 0
Hconditional = 0
py = tổng từng cột của bảng p[x, y]

for each x, y:
    if p[x, y] > 0:
        Hjoint = Hjoint - p[x, y] * log2(p[x, y])
        Hconditional = Hconditional
            - p[x, y] * log2(p[x, y] / py[y])
```

Nếu \(p(x,y)>0\), tự động có \(p_Y(y)>0\), nên phép chia trong nhánh này hợp lệ. Không gọi `log2(0)` rồi mong phép nhân với 0 tự sửa giá trị số không xác định.

Trong số học chính xác, các đẳng thức chuỗi phải khớp. Trong số máy, có thể có sai số làm tròn nhỏ; điều đó cần được phân biệt với một kết quả âm đáng kể hoặc sai khác lớn do lỗi mô hình, chuẩn hóa hay chỉ số.

### Các phép đối chiếu nhanh

\[
H(X,Y)=H(X)+H(Y\mid X)=H(Y)+H(X\mid Y),
\]

\[
0\le H(X\mid Y)\le H(X),
\]

\[
H(X,Y)\le H(X)+H(Y).
\]

Ngoài ra, nếu \(X\) có nhiều nhất \(m\) giá trị có thể nhận:

\[
H(X)\le\log_2m.
\]

Mỗi phân bố điều kiện cũng có cận tương tự theo số giá trị khả thi trong nhánh đó.

## 15. Phạm vi áp dụng và các lỗi thường gặp

Những công thức không âm trong bài dành cho entropy Shannon của biến **rời rạc**. Nếu thay tổng bằng tích phân để định nghĩa entropy vi phân của biến liên tục, nhiều tính chất cần được diễn giải lại: entropy vi phân có thể âm và phụ thuộc đơn vị đo.

Không chuyển nguyên bất đẳng thức \(0\le H(X\mid Y)\) hoặc trực giác độ dài mã cho một điểm liên tục sang entropy vi phân mà bỏ qua sự khác biệt khái niệm.

Với biến rời rạc có vô hạn giá trị, quy tắc chuỗi vẫn có những phát biểu thích hợp, nhưng phải giữ điều kiện hữu hạn nếu muốn viết entropy có điều kiện như hiệu hai entropy. Biểu thức \(\infty-\infty\) không được xác định.

| Lỗi | Cách hiểu chính xác |
|---|---|
| Mặc định entropy chung bằng tổng entropy riêng | Đẳng thức được bảo đảm khi hai biến độc lập. |
| Hai biến cùng entropy thì độc lập | Entropy riêng không xác định phân bố chung. |
| Entropy có điều kiện đối xứng | \(H(X\mid Y)\) và \(H(Y\mid X)\) thường khác nhau. |
| Biết thêm thông tin phải làm giảm entropy trong mọi nhánh | Tính giảm là phát biểu trung bình; một nhánh có thể khó đoán hơn. |
| Lấy trung bình đều entropy của các nhánh | Cần trọng số là xác suất từng nhánh. |
| \(H(X\mid Y)=0\) thì hai biến độc lập | Nó nghĩa \(X\) được xác định từ \(Y\); thường biểu thị phụ thuộc mạnh. |
| Độc lập từng đôi đủ để cộng mọi entropy của một nhóm | Cần độc lập tương hỗ; quan hệ XOR là phản ví dụ. |
| Entropy có điều kiện chính là xác suất dự đoán sai | Hai đại lượng liên hệ nhưng không đồng nhất. |
| Gọi logarit của ô xác suất 0 rồi nhân với 0 | Cần bỏ hạng hoặc dùng giới hạn đúng. |
| Entropy của bảng mẫu là chính xác cho nguồn dữ liệu | Đó là entropy thực nghiệm; suy luận về nguồn cần xét lấy mẫu và ước lượng. |

## 16. Bài tập tự kiểm tra

### Bài 1: Bản sao của một bit

Cho \(X\) cân bằng và \(Y=X\). Tính \(H(X)\), \(H(Y)\), \(H(X,Y)\), \(H(X\mid Y)\).

**Gợi ý đối chiếu:** Các giá trị lần lượt là 1, 1, 1, 0 bit.

### Bài 2: Độc lập

Cho \(X\) đều trên bốn giá trị, \(Y\) là bit cân bằng, và chúng độc lập. Tính entropy chung và entropy có điều kiện \(H(X\mid Y)\).

**Gợi ý đối chiếu:** \(H(X)=2,H(Y)=1\), nên entropy chung bằng 3 và entropy có điều kiện bằng 2 bit.

### Bài 3: Kiểm tra một bộ số

Có thể có \(H(X)=1\), \(H(Y)=1{,}5\), \(H(X,Y)=3\) cho các biến hữu hạn không?

**Gợi ý đối chiếu:** Không, vì entropy chung không vượt tổng 2,5 bit.

### Bài 4: Tính từ quy tắc chuỗi

Cho \(H(X,Y)=2{,}4\), \(H(Y)=1{,}6\). Tính \(H(X\mid Y)\). Nếu biết thêm \(H(X)=1\), hai biến có độc lập không?

**Gợi ý đối chiếu:** Entropy có điều kiện bằng 0,8. Vì nhỏ hơn \(H(X)=1\), chúng không độc lập.

### Bài 5: Mất thông tin qua hàm

Cho \(Y\) đều trên \(\{0,1,2,3\}\), \(X=Y\bmod2\). Vì sao \(H(Y\mid X)\) không bằng 0?

**Gợi ý đối chiếu:** Mỗi giá trị của \(X\) còn để lại hai giá trị \(Y\) đồng khả năng, nên entropy còn lại là 1 bit. Quan hệ xác định chỉ đúng theo hướng từ \(Y\) sang \(X\).

### Bài 6: Ba bit XOR

Hai bit \(X,Y\) độc lập cân bằng, \(Z=X\mathbin{\mathrm{XOR}}Y\). Tính \(H(X,Y,Z)\) và \(H(X\mid Y,Z)\).

**Gợi ý đối chiếu:** Entropy chung bằng 2 bit vì hai bit đầu xác định bit thứ ba. Biết \(Y,Z\) khôi phục được \(X\), nên entropy có điều kiện bằng 0.

### Bài 7: Một nhánh bất định hơn

Trong bảng có ba ô dương \(p(0,0)=1/2\), \(p(0,1)=p(1,1)=1/4\), ta có \(H(X\mid Y=1)=1\) lớn hơn \(H(X)\approx0{,}8113\). Điều đó có bác bỏ tính chất điều kiện hóa giảm entropy không?

**Gợi ý đối chiếu:** Không. Entropy có điều kiện trung bình là 0,5, vẫn nhỏ hơn entropy biên. Tính chất không khẳng định giảm trong mọi nhánh riêng lẻ.

## 17. Những điều cần nắm vững

Entropy chung đo bất định của cặp hoặc nhóm giá trị. Entropy có điều kiện đo phần còn lại sau khi biết thông tin khác, lấy trung bình theo xác suất những nhánh được biết. Hai đại lượng liên hệ bởi quy tắc chuỗi, suy ra trực tiếp từ quy tắc nhân xác suất.

Trong mô hình rời rạc hữu hạn, điều kiện hóa không làm tăng entropy trung bình, và entropy chung không vượt tổng entropy riêng. Đẳng thức cộng entropy của hai biến tương ứng với độc lập; entropy có điều kiện bằng 0 tương ứng với một quan hệ xác định theo hướng đang xét.

Cần giữ khác biệt giữa một nhánh và trung bình các nhánh, giữa độc lập từng đôi và độc lập tương hỗ, giữa entropy rời rạc và entropy vi phân. Những phân biệt này giúp dùng quy tắc chuỗi để phân tích thông tin chung, phần dư và sự phụ thuộc một cách chính xác.