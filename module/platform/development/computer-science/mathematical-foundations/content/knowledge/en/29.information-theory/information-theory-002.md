# Entropy và mức độ bất định của phân phối

Một nguồn luôn phát cùng một ký hiệu rất dễ dự đoán. Một nguồn chọn đều giữa nhiều ký hiệu khó dự đoán hơn. Giữa hai trường hợp đó, cần một đại lượng phản ánh không chỉ số kết quả có thể xảy ra mà còn cách xác suất được phân bổ giữa chúng.

**Entropy Shannon** đo mức bất định trung bình của một phân phối. Nó được xây dựng từ lượng thông tin của từng kết quả và liên hệ với độ dài mã hóa trung bình. Để dùng đúng khái niệm, cần nói rõ biến ngẫu nhiên, phân phối và thông tin mà người quan sát đang có.

## 1. Lượng tự thông tin của một kết quả

Cho kết quả x có xác suất \(p(x)>0\). Lượng tự thông tin của x được định nghĩa:

\[
\boxed{I(x)=-\log_2p(x)=\log_2\frac1{p(x)}.}
\]

Đơn vị là **bit** khi dùng logarit cơ số 2.

Công thức có những tính chất phù hợp với cách đo mức bất ngờ:

- Kết quả chắc chắn, xác suất 1, có lượng tự thông tin bằng 0.
- Xác suất càng nhỏ thì lượng tự thông tin càng lớn.
- Hai kết quả độc lập có xác suất chung bằng tích, nên lượng tự thông tin của tổ hợp bằng tổng hai lượng riêng.

Ví dụ:

| Xác suất của kết quả | Lượng tự thông tin |
|---|---:|
| 1 | 0 bit |
| \(1/2\) | 1 bit |
| \(1/4\) | 2 bit |
| \(1/8\) | 3 bit |
| \(1/1024\) | 10 bit |

Tính cộng đến từ \(-\log_2(pq)=-\log_2p-\log_2q\). Khi không có độc lập, xác suất chung cần dùng xác suất có điều kiện; không được tự thay bằng tích các xác suất riêng.

Lượng tự thông tin ở đây là khái niệm xác suất. Một kết quả hiếm có thể bất ngờ nhưng không nhất thiết có nội dung quan trọng đối với một ứng dụng cụ thể.

## 2. Entropy là kỳ vọng của lượng tự thông tin

Cho biến ngẫu nhiên rời rạc X có PMF p trên một tập hữu hạn các ký hiệu. Entropy của X là:

\[
\boxed{
H(X)=\mathbb E[I(X)]
=-\sum_x p(x)\log_2p(x).
}
\]

Nó cũng có thể được viết \(H(P)\) khi muốn nhấn mạnh phân phối P hơn là tên biến.

Mỗi số hạng:

\[
p(x)I(x)=-p(x)\log_2p(x)
\]

là đóng góp của x vào mức bất định trung bình. Một kết quả hiếm có tự thông tin lớn nhưng xuất hiện với xác suất nhỏ, nên phải nhân đúng trọng số trước khi cộng.

Entropy là một số đặc trưng của phân phối. Nó khác lượng thông tin \(I(x)\) của một kết quả cụ thể sau khi đã quan sát được kết quả ấy.

### 2.1. Quy ước cho xác suất bằng 0

Dùng quy ước:

\[
\boxed{0\log_2 0=0.}
\]

Quy ước này dựa trên giới hạn:

\[
\lim_{u\to0^+}u\log_2u=0.
\]

Một ký hiệu có xác suất 0 không đóng góp vào entropy. Khi tính bằng chương trình, cần bỏ qua số hạng ấy hoặc xử lý riêng; không nên tính trực tiếp \(\log 0\) rồi nhân với 0 trong số học máy.

Một kết quả xác suất 0 sẽ có lượng tự thông tin vô hạn nếu xét giới hạn của \(-\log p\), nhưng không được suy ra một đóng góp entropy vô hạn bằng phép nhân hình thức \(0\cdot\infty\). Công thức entropy dùng quy ước giới hạn đã nêu.

## 3. Ví dụ tính entropy từng bước

Một nguồn phát bốn ký hiệu:

\[
P(A)=\frac12,\quad P(B)=\frac14,
\quad P(C)=P(D)=\frac18.
\]

Bảng tính:

| Ký hiệu | Xác suất | Tự thông tin | Đóng góp vào entropy |
|---|---:|---:|---:|
| A | \(1/2\) | 1 bit | \(1/2\) bit |
| B | \(1/4\) | 2 bit | \(1/2\) bit |
| C | \(1/8\) | 3 bit | \(3/8\) bit |
| D | \(1/8\) | 3 bit | \(3/8\) bit |

Do đó:

\[
\boxed{H(X)=\frac12+\frac12+\frac38+\frac38=1.75\text{ bit}.}
\]

Nếu bốn ký hiệu đồng khả năng, mỗi ký hiệu có tự thông tin 2 bit và entropy bằng 2 bit. Nguồn lệch về A có entropy thấp hơn nguồn đều, dù cả hai cùng có bốn ký hiệu có xác suất dương.

Số ký hiệu chỉ cho biết quy mô tập khả năng. Cách phân bổ xác suất quyết định mức bất định trong tập đó.

## 4. Những tính chất cơ bản

### 4.1. Entropy rời rạc không âm

Với \(0<p(x)\le1\), ta có \(-\log_2p(x)\ge0\). Mọi đóng góp đều không âm, nên:

\[
\boxed{H(X)\ge0.}
\]

Trong một phân phối hữu hạn, entropy bằng 0 khi và chỉ khi một ký hiệu có xác suất 1. Nếu có ít nhất hai ký hiệu xác suất dương, các xác suất đó đều nhỏ hơn 1 và tạo đóng góp dương.

Nguồn hằng không còn bất định về giá trị cần phát trong mô hình đã biết. Điều này không nói ký hiệu đó không có ý nghĩa đối với con người; nó chỉ nói kết quả không bất ngờ theo phân phối.

### 4.2. Đổi tên ký hiệu không đổi entropy

Một phép đổi tên một-một giữ nguyên các xác suất, nên giữ nguyên entropy. Nếu thay A, B, C, D bằng các tên khác, phân phối chỉ được sắp xếp lại.

Vì vậy entropy không cần các nhãn là số và không đo độ lớn số học của nhãn. Hai biến đều phân bố đều trên hai giá trị có entropy 1 bit, dù một biến nhận \(0,1\) và biến kia nhận \(0,10^6\).

Phương sai của hai biến này rất khác nhau, nhưng entropy bằng nhau. Phương sai đo độ phân tán theo khoảng cách số học; entropy đo bất định theo xác suất các giá trị.

### 4.3. Cơ số logarit xác định đơn vị

Nếu dùng logarit tự nhiên, entropy được đo bằng nat:

\[
H_e(X)=-\sum_xp(x)\ln p(x).
\]

Quan hệ đổi đơn vị:

\[
\boxed{H_2(X)=\frac{H_e(X)}{\ln2}.}
\]

Không trộn logarit cơ số 2 và tự nhiên trong cùng phép tính rồi gọi mọi kết quả là bit. Đổi cơ số nhân toàn bộ entropy với một hằng số, không thay đổi thứ tự so sánh giữa các phân phối khi dùng nhất quán.

## 5. Entropy lớn nhất ở phân phối đều

Giả sử X có đúng m ký hiệu xác suất dương. Khi m bằng 1, entropy bằng 0. Với m lớn hơn 1:

\[
\boxed{0\le H(X)\le\log_2m.}
\]

Cận trên đạt được khi và chỉ khi tất cả m xác suất bằng \(1/m\).

### 5.1. Tính trực tiếp trường hợp đều

Nếu \(p(x)=1/m\):

\[
H(X)=-m\frac1m\log_2\frac1m=\log_2m.
\]

Ví dụ:

| Số ký hiệu đồng khả năng m | Entropy |
|---|---:|
| 2 | 1 bit |
| 4 | 2 bit |
| 8 | 3 bit |
| 256 | 8 bit |

Với ba ký hiệu đồng khả năng, entropy là \(\log_2 3\approx1.585\) bit. Entropy trung bình không bắt buộc là số nguyên, dù một từ mã nhị phân cụ thể có số bit nguyên.

### 5.2. Chứng minh cận trên bằng tính lõm của logarit

Gọi các xác suất dương là \(p_1,\ldots,p_m\). Tính lõm của logarit và bất đẳng thức Jensen cho:

\[
\begin{aligned}
H(X)
&=\sum_{i=1}^{m}p_i\log_2\frac1{p_i}\\
&\le\log_2\left(\sum_{i=1}^{m}p_i\frac1{p_i}\right)\\
&=\log_2m.
\end{aligned}
\]

Dấu bằng của logarit lõm nghiêm ngặt đòi hỏi các \(1/p_i\) bằng nhau, tức các xác suất đều bằng \(1/m\).

Nếu bảng ký hiệu có M nhãn nhưng một số có xác suất 0, vẫn có cận \(H(X)\le\log_2M\). Tuy nhiên, để đạt dấu bằng với cận đó, phải đều trên cả M nhãn; không thể còn một nhãn xác suất 0.

## 6. Entropy nhị phân

Với biến Bernoulli có xác suất nhận 1 là p, entropy là:

\[
\boxed{h_2(p)=-p\log_2p-(1-p)\log_2(1-p),}
\]

với quy ước ở p bằng 0 hoặc 1. Các giá trị minh họa:

| p | \(h_2(p)\), xấp xỉ bit |
|---|---:|
| 0 | 0 |
| 0.01 | 0.0808 |
| 0.1 | 0.4690 |
| 0.5 | 1 |
| 0.9 | 0.4690 |
| 0.99 | 0.0808 |
| 1 | 0 |

Hàm đối xứng: \(h_2(p)=h_2(1-p)\). Đổi tên hai kết quả không đổi mức bất định.

Với \(0<p<1\):

\[
h_2'(p)=\log_2\frac{1-p}{p},
\]

\[
h_2''(p)=-\frac1{\ln2}\left(\frac1p+\frac1{1-p}\right)<0.
\]

Hàm tăng đến p bằng \(1/2\), giảm sau đó và đạt cực đại 1 bit tại \(1/2\). Đây là trường hợp hai ký hiệu của kết quả cực đại ở phân phối đều.

Một cờ lỗi có xác suất lỗi 0.01 có entropy thấp hơn cờ có xác suất lỗi 0.5: biết phần lớn lượt không lỗi làm kết quả dễ đoán hơn. Nhưng entropy thấp không tự nói hệ thống tốt hơn. Cờ luôn báo lỗi cũng có entropy 0, giống cờ luôn báo thành công. Đánh giá chất lượng cần biết ý nghĩa của từng kết quả, không chỉ entropy.

## 7. Gộp kết quả có thể làm mất bất định

Nếu \(Y=g(X)\) là một hàm xác định của X trên tập hữu hạn, thì:

\[
\boxed{H(Y)\le H(X).}
\]

Trực giác là Y chỉ giữ một phần thông tin của X. Nó có thể gộp các giá trị khác nhau, nhưng không tự tạo thêm ngẫu nhiên.

Ví dụ, X là xúc xắc cân bằng sáu mặt:

\[
H(X)=\log_2 6\approx2.585\text{ bit}.
\]

Nếu Y chỉ ghi chẵn hay lẻ, hai giá trị của Y đồng khả năng:

\[
H(Y)=1\text{ bit}.
\]

Biết mặt xúc xắc xác định được chẵn/lẻ; biết chẵn/lẻ chưa xác định được mặt cụ thể. Phần bất định bị bỏ đi tương ứng việc không còn phân biệt ba mặt trong mỗi nhóm.

Nếu g là một-một trên tập giá trị xác suất dương, entropy được giữ nguyên. Nếu chương trình dùng thêm một nguồn ngẫu nhiên mới để tạo Y, nó không còn là phép biến đổi xác định chỉ từ X và phải được mô hình hóa đầy đủ trước khi áp dụng cận này.

## 8. Phân phối chung và thông tin đã biết

Với hai biến rời rạc hữu hạn, entropy chung là:

\[
H(X,Y)=-\sum_{x,y}p(x,y)\log_2p(x,y).
\]

Entropy có điều kiện được định nghĩa:

\[
H(Y\mid X)=\sum_{x:p_X(x)>0}p_X(x)H(Y\mid X=x),
\]

trong đó \(H(Y\mid X=x)\) là entropy của phân phối có điều kiện tương ứng.

Dùng \(p(x,y)=p_X(x)p(y\mid x)\) trong các ô xác suất dương, ta có quy tắc chuỗi:

\[
\boxed{H(X,Y)=H(X)+H(Y\mid X).}
\]

Xác định X trước tạo mức bất định \(H(X)\); phần còn lại trung bình về Y sau khi biết X là \(H(Y\mid X)\).

Với Y là hàm của X, phần có điều kiện bằng 0. Viết quy tắc chuỗi theo cả hai thứ tự:

\[
H(X)=H(X,Y)=H(Y)+H(X\mid Y),
\]

và vì entropy có điều kiện không âm, thu được \(H(Y)\le H(X)\) ở phần trước.

### 8.1. Biết thêm thông tin giảm bất định trung bình

Entropy là hàm lõm của phân phối: lấy hỗn hợp các phân phối không làm entropy nhỏ hơn trung bình entropy của các thành phần. Có thể thấy điều này từ tính lõm của từng hàm \(-u\log_2u\).

Phân phối của Y là hỗn hợp các phân phối của Y khi biết từng x, với trọng số \(p_X(x)\). Vì vậy:

\[
\boxed{H(Y\mid X)\le H(Y).}
\]

Đây là phát biểu về **trung bình** theo X. Một giá trị x cụ thể vẫn có thể làm Y bất định hơn so với lúc chưa biết x; không được kết luận mọi \(H(Y\mid X=x)\) đều nhỏ hơn \(H(Y)\).

Ví dụ, nếu một cờ Z báo nhóm hiếm có xác suất 0.1, và Y là bit cân bằng trong nhóm đó nhưng luôn bằng 0 ở nhóm còn lại, thì \(P(Y=1)=0.05\). Ta có \(H(Y)=h_2(0.05)\approx0.2864\) bit, nhưng trong nhóm hiếm entropy bằng 1 bit. Trung bình có điều kiện vẫn chỉ bằng \(0.1\cdot1+0.9\cdot0=0.1\) bit, không vượt entropy ban đầu.

## 9. Entropy từng ký hiệu không quyết định entropy cả chuỗi

Nếu \(X_1,\ldots,X_n\) độc lập:

\[
\boxed{H(X_1,\ldots,X_n)=\sum_{i=1}^{n}H(X_i).}
\]

Nếu các thành phần còn cùng phân phối với entropy h, entropy của cả bộ bằng nh. Kết quả này dùng độc lập để các phân phối có điều kiện bằng phân phối riêng.

Khi có phụ thuộc, quy tắc tổng quát là:

\[
H(X_1,\ldots,X_n)
=\sum_{i=1}^{n}H(X_i\mid X_1,\ldots,X_{i-1}),
\]

với số hạng đầu là \(H(X_1)\). Vì điều kiện hóa giảm entropy trung bình:

\[
H(X_1,\ldots,X_n)\le\sum_iH(X_i).
\]

### 9.1. Chuỗi có biên đều nhưng chỉ một bit bất định

Chọn một bit U cân bằng. Nếu U bằng 0, phát chuỗi xen kẽ bắt đầu bằng 0; nếu U bằng 1, phát chuỗi xen kẽ bắt đầu bằng 1:

```text
U = 0: 0101010101...
U = 1: 1010101010...
```

Mỗi vị trí riêng lẻ có xác suất 0 và 1 bằng nhau, nên \(H(X_i)=1\) bit. Nhưng một đoạn dài n chỉ có hai khả năng và chúng đồng khả năng:

\[
\boxed{H(X_1,\ldots,X_n)=1\text{ bit}.}
\]

Sau khi biết bit đầu, mọi bit sau đã được xác định. Trong khi đó n bit cân bằng độc lập có entropy chung bằng n bit.

Một bảng tần suất 0/1 không ghi cấu trúc thứ tự và không đủ để kết luận chuỗi có n bit bất định. Khi phân tích dữ liệu hoặc bộ sinh số, cần xét quan hệ giữa các vị trí và thông tin mà người dự đoán có thể biết.

## 10. Liên hệ với mã hóa không mất mát

Xét một nguồn ký hiệu hữu hạn có ít nhất hai ký hiệu xác suất dương và một mã nhị phân tiền tố. Mỗi ký hiệu x có một từ mã dài \(\ell(x)\) bit; không từ mã nào là tiền tố của từ mã khác, nên có thể giải mã chuỗi mà không cần dấu phân cách giữa các từ mã.

Độ dài mã trung bình là:

\[
L=\sum_xp(x)\ell(x).
\]

Một kết quả nền tảng là:

\[
\boxed{H(X)\le L.}
\]

Với một phân phối hữu hạn đã biết, tồn tại mã tiền tố có:

\[
\boxed{H(X)\le L<H(X)+1.}
\]

Một cách dẫn đến cận trên là chọn độ dài lý tưởng làm tròn lên \(\ell(x)=\lceil-\log_2p(x)\rceil\). Các độ dài này thỏa bất đẳng thức Kraft và có thể được hiện thực bằng mã tiền tố. Chi tiết xây mã cần một lập luận riêng, nhưng công thức cho thấy vì sao \(-\log_2p(x)\) đóng vai trò độ dài thông tin lý tưởng.

Các cận nói về **độ dài trung bình**, không khẳng định từng ký hiệu hoặc từng tệp đều nén được đến đúng entropy. Từ mã cụ thể vẫn có số bit nguyên.

### 10.1. Mã cho ví dụ bốn ký hiệu

Với xác suất \(1/2,1/4,1/8,1/8\), chọn:

| Ký hiệu | Xác suất | Từ mã | Độ dài |
|---|---:|---|---:|
| A | \(1/2\) | `0` | 1 |
| B | \(1/4\) | `10` | 2 |
| C | \(1/8\) | `110` | 3 |
| D | \(1/8\) | `111` | 3 |

Không từ mã nào là tiền tố của từ khác. Độ dài trung bình:

\[
L=\frac12\cdot1+\frac14\cdot2
+\frac18\cdot3+\frac18\cdot3=1.75\text{ bit}.
\]

Trong trường hợp này L bằng đúng entropy. So với mã cố định 2 bit mỗi ký hiệu, mã biến độ dài tận dụng việc A xuất hiện thường hơn.

Với các khối n ký hiệu độc lập cùng phân phối, entropy khối bằng \(nH(X)\). Cận mã tiền tố cho khối dẫn đến:

\[
H(X)\le\frac{L_n}{n}<H(X)+\frac1n
\]

cho một mã khối phù hợp. Khoảng làm tròn tính trên mỗi ký hiệu nhỏ dần khi mã hóa khối lớn. Nếu nguồn có phụ thuộc, cần dùng entropy chung của khối thay vì tự nhân entropy biên với n.

## 11. Tính entropy từ dữ liệu và giới hạn của cách diễn giải

Với n quan sát và số lần xuất hiện của ký hiệu x là \(n_x\), phân phối thực nghiệm là:

\[
\widehat p(x)=\frac{n_x}{n}.
\]

Có thể tính entropy thực nghiệm bằng cách thay thế:

\[
\widehat H=-\sum_{x:n_x>0}\widehat p(x)\log_2\widehat p(x).
\]

Đây là entropy của bảng tần suất đã quan sát. Nó chưa bắt buộc bằng entropy thật của cơ chế sinh dữ liệu. Một ký hiệu chưa xuất hiện được gán tần suất 0 trong bảng, nhưng xác suất thật của nó vẫn có thể dương.

Nếu dữ liệu có thứ tự, bảng một ký hiệu còn bỏ qua phụ thuộc giữa các vị trí. Nguồn xen kẽ ở ví dụ trước có thể cho bảng tần suất gần đều, dù cả chuỗi rất dễ dự đoán khi biết pha ban đầu.

### 11.1. Quy trình tính cơ sở

```text
entropy = 0

với mỗi xác suất p trong phân phối:
    kiểm tra p không âm
    nếu p > 0:
        entropy -= p * log2(p)

kiểm tra tổng xác suất bằng 1 trong sai số số học phù hợp
trả về entropy
```

Nếu các số đầu vào là trọng số chưa chuẩn hóa, trước hết phải chia cho tổng trọng số dương, hữu hạn và nói rõ đó là cách tạo phân phối. Không tự sửa một bảng được mô tả là xác suất nhưng có tổng sai mà không xem lại dữ liệu hoặc mô hình.

Khi số lượng ký hiệu nhỏ, nên kiểm tra cận \(0\le H\le\log_2m\) theo số ký hiệu xác suất dương. Một entropy âm trong phép tính rời rạc chính xác là dấu hiệu sai dấu log hoặc dùng sai công thức.

## 12. Entropy đo điều gì và không đo điều gì?

### 12.1. Không đo trực tiếp ý nghĩa nội dung

Một nguồn hằng có thể phát một thông điệp quan trọng nhưng không có bất định theo mô hình. Một nguồn phát ký hiệu ngẫu nhiên có thể có entropy cao mà không có giá trị ngữ nghĩa đối với người nhận.

Entropy gắn với phân phối và thông tin đã có, không phải thước đo phổ quát của sự quan trọng, độ đúng hay giá trị của thông điệp.

### 12.2. Không tự bảo đảm an toàn hoặc không thể dự đoán

Một biến có entropy biên cao có thể được xác định hoàn toàn khi biết một biến khác. Chẳng hạn, nếu Y là bản sao của X thì \(H(X\mid Y)=0\), dù \(H(X)\) có thể lớn.

Do đó, khi nói mức bất định trước một người quan sát, cần tính đến thông tin phụ mà người đó có. Chỉ kiểm tra tần suất ký hiệu hoặc entropy một chiều chưa mô tả toàn bộ tính khó đoán của một quy trình.

### 12.3. Cẩn thận khi chuyển sang biến liên tục

Công thức trong bài chủ yếu là entropy rời rạc. Với biến có mật độ f, đại lượng:

\[
h(X)=-\int f(x)\log_2f(x)\,dx
\]

được gọi là entropy vi phân khi tích phân có nghĩa. Nó có những tính chất khác entropy rời rạc: có thể âm và thay đổi khi đổi thang đo.

Ví dụ, X đều trên \([0,1/2]\), mật độ bằng 2, nên:

\[
h(X)=-\int_0^{1/2}2\log_22\,dx=-1.
\]

Điều này không mâu thuẫn với cận không âm đã chứng minh cho biến rời rạc. Mật độ không phải xác suất tại một điểm, và độ chính xác lượng tử hóa ảnh hưởng số bit cần biểu diễn một đo lường liên tục.

Không được dùng nguyên mọi diễn giải bit mã hóa từng giá trị của biến rời rạc cho entropy vi phân mà bỏ qua miền đo, đơn vị và mức chính xác cần giữ.

## 13. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Quên dấu trừ trong tổng | Log xác suất không dương | Dùng \(-\sum p\log p\) |
| Cộng các tự thông tin không có trọng số | Không phải mức bất định trung bình | Nhân từng \(-\log p\) với p |
| Coi số ký hiệu quyết định entropy chính xác | Phân bố có thể không đều | Dùng đầy đủ các xác suất |
| Tính \(\log0\) trực tiếp trong chương trình | Có thể tạo giá trị không xác định khi nhân 0 | Bỏ qua khối xác suất 0 theo quy ước |
| Trộn cơ số logarit rồi ghi cùng đơn vị | Sai hệ số đổi đơn vị | Chọn bit hoặc nat nhất quán |
| Dùng entropy thay phương sai | Một bên không đo khoảng cách số học | Xác định đúng loại bất định cần mô tả |
| Nhân entropy biên với độ dài chuỗi khi có phụ thuộc | Bỏ cấu trúc điều kiện giữa ký hiệu | Dùng entropy chung hoặc quy tắc chuỗi |
| Coi entropy thấp là kết quả tốt | Cả luôn lỗi và luôn thành công đều có thể entropy 0 | Xét ý nghĩa của kết quả riêng |
| Coi bảng tần suất là phân phối thật đã biết | Mẫu hữu hạn có sai số và có thể bỏ ký hiệu hiếm | Phân biệt entropy thực nghiệm với tham số mô hình |
| Áp cận không âm rời rạc cho entropy vi phân | Hai đại lượng khác tính chất | Xác định mô hình rời rạc hay có mật độ |

## 14. Bài tập tự kiểm tra

### Bài 1: Một phân phối đều

Một nguồn chọn đều giữa 16 ký hiệu. Entropy bằng bao nhiêu? Nếu đổi tên các ký hiệu, kết quả có đổi không?

**Lời giải:** \(H=\log_2 16=4\) bit. Đổi tên một-một không đổi xác suất nên không đổi entropy.

### Bài 2: Tính tổng có trọng số

Cho ba ký hiệu có xác suất \(1/2,1/4,1/4\). Tính entropy.

**Lời giải:**

\[
H=\frac12\cdot1+\frac14\cdot2+\frac14\cdot2=1.5\text{ bit}.
\]

Cận trên với ba ký hiệu là \(\log_2 3\), lớn hơn 1.5 vì phân phối chưa đều.

### Bài 3: Cờ thành công

Hai cờ Bernoulli có tham số 0.1 và 0.9. Cờ nào có entropy lớn hơn? Từ kết quả đó có biết hệ thống nào có chất lượng tốt hơn không?

**Lời giải:** Hai entropy bằng nhau nhờ tính đối xứng \(h_2(p)=h_2(1-p)\). Chất lượng phụ thuộc giá trị 1 mang nghĩa gì và mục tiêu của hệ thống; entropy riêng không trả lời câu hỏi đó.

### Bài 4: Gộp giá trị

X đều trên bốn giá trị \(\{1,2,3,4\}\), Y chỉ ghi X chẵn hay lẻ. Tìm \(H(X)\), \(H(Y)\) và giải thích phần thông tin bị mất.

**Lời giải:** \(H(X)=2\) bit, \(H(Y)=1\) bit. Biết chẵn/lẻ vẫn chưa phân biệt được hai giá trị trong nhóm đó, nên mất một bit bất định về X.

### Bài 5: Chuỗi phụ thuộc

Chọn một bit U cân bằng rồi đặt \(X_1=\cdots=X_{100}=U\). Mỗi vị trí có entropy 1 bit. Entropy của cả bộ là bao nhiêu?

**Lời giải:** Chỉ có hai bộ có thể xảy ra: toàn 0 hoặc toàn 1, mỗi bộ xác suất \(1/2\). Entropy chung bằng 1 bit, không phải 100 bit.

### Bài 6: Kiểm tra kết quả tính

Một chương trình nhận bảng hữu hạn ba ký hiệu rồi báo entropy 2 bit theo cơ số 2. Có thể đúng không?

**Lời giải:** Không, nếu đó là một phân phối trên đúng ba ký hiệu và tính entropy Shannon rời rạc. Cận trên là \(\log_2 3\approx1.585\) bit. Cần kiểm tra chuẩn hóa, cơ số log và công thức.

## 15. Các điểm cần ghi nhớ

Entropy Shannon là kỳ vọng của lượng tự thông tin: \(H(X)=-\sum_xp(x)\log_2p(x)\). Với m ký hiệu xác suất dương, nó nằm từ 0 đến \(\log_2m\), đạt cực đại ở phân phối đều và bằng 0 ở nguồn hằng.

Entropy đo mức bất định theo phân phối, không đo trực tiếp ý nghĩa thông điệp hoặc khoảng cách số học giữa các nhãn. Nó liên hệ với độ dài mã trung bình và cần được tính theo đúng thông tin sẵn có.

Với nhiều ký hiệu, quan hệ phụ thuộc quyết định entropy chung. Một bảng biên gần đều chưa đủ để kết luận cả chuỗi khó đoán. Giữ rõ biến, phân phối, cơ số logarit và phạm vi điều kiện là cơ sở để dùng entropy đúng trong nén dữ liệu và các mô hình thông tin của khoa học máy tính.