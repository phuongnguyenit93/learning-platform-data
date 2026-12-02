# Giả thuyết không, giả thuyết đối và thống kê kiểm định

Một bộ sinh bit cho 9 giá trị 1 trong 10 lần chạy. Đây là bằng chứng cho thấy nó thiên về 1, hay vẫn là một kết quả có thể xuất hiện khi xác suất mỗi bit bằng 1/2? Một thuật toán mới có thời gian trung bình thấp hơn trong dữ liệu thử nghiệm. Chênh lệch đó đủ để kết luận về mô hình thời gian chạy hay có thể là dao động lấy mẫu?

**Kiểm định giả thuyết** biến những câu hỏi này thành một quy tắc suy luận được xác định trước: nêu những phát biểu về mô hình, chọn một thống kê tóm tắt dữ liệu, rồi so sánh thống kê với những giá trị có thể xuất hiện theo giả thuyết tham chiếu.

Ba thành phần trọng tâm là **giả thuyết không**, **giả thuyết đối** và **thống kê kiểm định**. Chúng phải được xây dựng cùng với cơ chế lấy mẫu; cùng một công thức tính có thể cho kết luận sai nếu phân phối tham chiếu không phù hợp.

## 1. Giả thuyết thống kê nói về mô hình

Cho dữ liệu ngẫu nhiên \(X_1,\ldots,X_n\) có phân phối phụ thuộc tham số \(\theta\). Một giả thuyết thống kê là phát biểu giới hạn các mô hình hoặc giá trị tham số được coi là có thể đúng.

Có thể viết:

\[
H_0:\theta\in\Theta_0,
\qquad
H_1:\theta\in\Theta_1,
\]

trong đó \(\Theta_0\) và \(\Theta_1\) không giao nhau.

- \(H_0\) là **giả thuyết không**, còn gọi là giả thuyết gốc: tập mô hình tham chiếu mà thủ tục kiểm định kiểm soát nguy cơ bác bỏ sai.
- \(H_1\) là **giả thuyết đối**: những khả năng thay thế mà kiểm định được thiết kế để tìm bằng chứng ủng hộ.

Chúng thường chia toàn bộ không gian tham số thành hai phần, nhưng trong một thiết kế cụ thể có thể có vùng chưa được đưa vào hai phát biểu. Cần ghi rõ phạm vi thay vì mặc định hai giả thuyết luôn là mọi khả năng có thể nghĩ tới.

### 1.1. Giả thuyết nói về tham số, không phải thống kê đã quan sát

Nếu p là xác suất lỗi của một cơ chế, phát biểu:

\[
H_0:p=0.01
\]

là một giả thuyết về mô hình. Tỉ lệ lỗi quan sát \(\widehat p\) thay đổi giữa các mẫu; sự kiện \(\widehat p=0.02\) chỉ mô tả dữ liệu hiện có, không phải cách viết lại giả thuyết đó.

Trong cách tiếp cận kiểm định đang xét, tham số được giữ cố định dù chưa biết. Các mẫu và quyết định từ mẫu là ngẫu nhiên. Không được từ một kết quả kiểm định tự gán xác suất cho việc \(H_0\) đúng nếu chưa xây dựng một mô hình khác cho xác suất của các giả thuyết.

## 2. Cách đặt hai giả thuyết

Giả thuyết nên phản ánh câu hỏi có thể kiểm tra bằng dữ liệu, với dấu và đơn vị rõ ràng.

| Câu hỏi | Giả thuyết không | Giả thuyết đối |
|---|---|---|
| Bộ sinh bit có xác suất ra 1 khác 1/2 không? | \(p=1/2\) | \(p\ne1/2\) |
| Bộ sinh bit có thiên về 1 không? | \(p\le1/2\) | \(p>1/2\) |
| Thời gian xử lý trung bình có vượt mốc m không? | \(\mu\le m\) | \(\mu>m\) |
| Thuật toán mới có giảm thời gian trung bình không? | \(\Delta\ge0\) | \(\Delta<0\) |

Ở hàng cuối, cần định nghĩa trước:

\[
\Delta=\mu_{\text{mới}}-\mu_{\text{cũ}}.
\]

Đổi thứ tự hiệu sẽ đổi dấu của các giả thuyết. Tên gọi “cải thiện” không thể thay cho định nghĩa tham số.

Giả thuyết không không bắt buộc có nghĩa “không có gì xảy ra” trong mọi ngữ cảnh. Vai trò toán học của nó là phía được dùng để kiểm soát bác bỏ sai. Tùy câu hỏi, nó có thể biểu diễn không khác biệt, không vượt mốc, hoặc một mức độ cải thiện chưa đủ.

### 2.1. Giả thuyết đơn và giả thuyết hợp

Một giả thuyết **đơn** xác định đầy đủ một phân phối của dữ liệu. Một giả thuyết **hợp** cho phép nhiều phân phối.

Ví dụ, nếu dữ liệu i.i.d. Bernoulli:

\[
H_0:p=1/2
\]

là giả thuyết đơn vì tham số p cùng các giả định lấy mẫu xác định phân phối chung.

Nhưng nếu dữ liệu i.i.d. chuẩn với cả trung bình và phương sai chưa biết, phát biểu \(H_0:\mu=100\) vẫn là giả thuyết hợp: phương sai có thể nhận nhiều giá trị. Tham số phương sai chưa phải mục tiêu chính nhưng vẫn ảnh hưởng phân phối dữ liệu, nên là một **tham số phụ** của bài toán kiểm định.

Giả thuyết đơn không chỉ có nghĩa “viết một dấu bằng”. Điều quyết định là nó đã xác định toàn bộ phân phối cần dùng hay chưa.

## 3. Kiểm định một phía và hai phía

Nếu \(H_1:\theta>\theta_0\), những dữ liệu gợi ý tham số lớn hơn có ý nghĩa theo hướng đối thuyết. Nếu \(H_1:\theta<\theta_0\), hướng quan tâm ngược lại. Đây là các bài toán một phía.

Nếu \(H_1:\theta\ne\theta_0\), cả độ lệch dương và âm có thể là bằng chứng chống \(H_0\). Đây là bài toán hai phía.

| Giả thuyết đối | Dạng bằng chứng thường quan tâm |
|---|---|
| Lớn hơn | Thống kê đủ lớn |
| Nhỏ hơn | Thống kê đủ nhỏ |
| Khác | Độ lệch theo cả hai chiều đủ lớn |

Hướng cụ thể còn phụ thuộc cách định nghĩa thống kê. Nếu đổi dấu thống kê, hai đuôi trái và phải cũng đổi vai.

Hướng kiểm định cần được chọn từ câu hỏi trước khi dùng dữ liệu để quyết định kết luận. Nếu quan sát xong mới chọn phía có vẻ thuận lợi, xác suất bác bỏ sai của thủ tục đã thay đổi so với một kiểm định một phía được đặt trước.

Đối với phát biểu “gần như tương đương”, chỉ không bác bỏ \(\Delta=0\) chưa đủ. Muốn kiểm tra khác biệt nằm trong một dung sai có ý nghĩa, cần mô hình giả thuyết và thủ tục tương đương riêng với dung sai được xác định rõ.

## 4. Thống kê kiểm định là hàm của mẫu

Một **thống kê kiểm định** là đại lượng:

\[
\boxed{T=t(X_1,\ldots,X_n),}
\]

được chọn để tóm tắt phần thông tin liên quan đến sự khác biệt giữa \(H_0\) và \(H_1\). Quy tắc t phải được tính từ dữ liệu và các giá trị đã chỉ định trong bài toán, không cần biết tham số chưa được cung cấp.

Trước khi quan sát, T là biến ngẫu nhiên. Sau khi nhận dữ liệu \(x_1,\ldots,x_n\), ta tính:

\[
t_{\text{obs}}=t(x_1,\ldots,x_n).
\]

Đó là **giá trị quan sát của thống kê**. Một con số như 2.1 không có ý nghĩa bằng chứng cố định nếu chưa biết T được định nghĩa ra sao và có phân phối tham chiếu nào.

Ví dụ các lựa chọn:

- Số bit 1 trong mẫu, để kiểm tra xác suất ra 1.
- Trung bình mẫu trừ một mốc, để kiểm tra trung bình.
- Trung bình chênh lệch ghép cặp, để so sánh hai thuật toán trên cùng đầu vào.
- Bình phương hoặc trị tuyệt đối của một sai lệch đã chuẩn hóa, khi quan tâm cả hai hướng.

Một thống kê tốt cần phản ứng theo hướng phù hợp với những khả năng trong \(H_1\). Nó không nhất thiết giữ toàn bộ thông tin của dữ liệu; lựa chọn thống kê là một phần của thiết kế kiểm định.

## 5. Phân phối tham chiếu dưới giả thuyết không

Để đánh giá \(t_{\text{obs}}\), ta cần biết T thay đổi như thế nào khi dữ liệu được tạo theo mô hình trong \(H_0\). Đó là phân phối lấy mẫu của thống kê dưới giả thuyết không.

Nếu \(H_0\) đơn, có thể có một phân phối tham chiếu duy nhất. Nếu \(H_0\) hợp, có thể là cả một họ:

\[
\{\mathcal L_\theta(T):\theta\in\Theta_0\}.
\]

Ký hiệu \(\mathcal L_\theta(T)\) chỉ phân phối của T tại tham số \(\theta\).

Có nhiều cách xây dựng phân phối tham chiếu:

- Suy ra chính xác từ mô hình, như số thành công nhị thức.
- Dùng một phép chuẩn hóa làm phân phối không còn phụ thuộc tham số phụ.
- Dùng một định lý xấp xỉ khi điều kiện phù hợp.
- Mô phỏng một quy trình đúng dưới mô hình tham chiếu đã chỉ định.

Không được lấy phân phối của một quan sát riêng thay cho phân phối của trung bình mẫu. Cũng không được coi mọi thống kê đã chuẩn hóa đều có phân phối chuẩn chính xác.

## 6. Miền bác bỏ và mức ý nghĩa

Một kiểm định không ngẫu nhiên có thể được mô tả bằng miền bác bỏ R trong không gian giá trị của T:

\[
\text{Bác bỏ }H_0\quad\text{khi }T\in R.
\]

Ngược lại, nếu \(T\notin R\), ta không bác bỏ \(H_0\) theo thủ tục đã chọn.

Với mức ý nghĩa \(\alpha\in(0,1)\), yêu cầu kiểm soát sai lầm loại I là:

\[
\boxed{\sup_{\theta\in\Theta_0}P_\theta(T\in R)\le\alpha.}
\]

Nếu \(H_0\) đơn, chỉ cần kiểm tra xác suất bác bỏ ở mô hình duy nhất đó. Với giả thuyết hợp, phải kiểm soát toàn bộ phía \(H_0\), không chỉ một giá trị thuận tiện chưa được chứng minh là trường hợp xấu nhất.

Bác bỏ khi \(H_0\) đúng là **sai lầm loại I**. Không bác bỏ khi một mô hình thuộc \(H_1\) đúng là **sai lầm loại II**. Với một tham số đối cụ thể \(\theta\), xác suất bác bỏ:

\[
P_\theta(T\in R)
\]

được gọi là công suất của kiểm định tại \(\theta\).

Mức \(\alpha\) không phải xác suất \(H_0\) đúng sau khi đã đọc dữ liệu. Nó là cận về tần suất bác bỏ sai của quy tắc trong những lần lấy mẫu theo phía \(H_0\).

## 7. Ví dụ đầy đủ: kiểm tra bộ sinh bit thiên về 1

Giả sử \(X_1,\ldots,X_{10}\) độc lập, cùng phân phối Bernoulli với tham số p. Mỗi \(X_i=1\) nếu lần i sinh bit 1. Ta quan tâm:

\[
H_0:p\le\frac12,
\qquad H_1:p>\frac12.
\]

Chọn thống kê số bit 1:

\[
K=\sum_{i=1}^{10}X_i.
\]

Giá trị K lớn là bằng chứng theo hướng \(H_1\). Với p cố định:

\[
K\sim\operatorname{Bin}(10,p).
\]

Khi p tăng, xác suất của biến cố \(K\ge c\) không giảm. Có thể thấy điều này bằng cách dùng cùng mười số đều \(U_i\) rồi đặt \(X_i(p)=\mathbf 1_{\{U_i\le p\}}\): tăng p không làm tổng giảm trên bất kỳ kết quả nào. Vì vậy, xác suất bác bỏ với miền đuôi phải lớn nhất ở biên \(p=1/2\) trong \(H_0\).

### 7.1. Chọn miền bác bỏ ở mức không quá 0.05

Xét quy tắc bác bỏ khi \(K\ge9\). Tại biên \(p=1/2\):

\[
\begin{aligned}
P_{1/2}(K\ge9)
&=\binom{10}{9}\left(\frac12\right)^{10}
+\binom{10}{10}\left(\frac12\right)^{10}\\
&=\frac{10+1}{1024}\\
&=\frac{11}{1024}\approx0.01074.
\end{aligned}
\]

Do tính đơn điệu vừa chứng minh, mọi p thuộc \(H_0\) đều có xác suất bác bỏ không vượt mức này. Kiểm định vì vậy có mức không quá 0.05.

Nếu mở miền thành \(K\ge8\):

\[
P_{1/2}(K\ge8)
=\frac{45+10+1}{1024}
=\frac{56}{1024}\approx0.05469,
\]

vượt 0.05. Do thống kê rời rạc, không nhất thiết có một ngưỡng nguyên cho xác suất bác bỏ đúng bằng 0.05. Quy tắc \(K\ge9\) bảo thủ hơn mức tối đa được phép, nhưng vẫn hợp lệ.

### 7.2. Áp dụng cho dữ liệu

Nếu quan sát 9 bit 1, ta có \(k_{\text{obs}}=9\), nằm trong miền bác bỏ. Kết luận theo thủ tục là bác bỏ \(H_0\), với bằng chứng theo hướng p lớn hơn \(1/2\), trong mô hình đã giả định.

Nếu quan sát 8 bit 1, quy tắc không bác bỏ \(H_0\). Điều đó không chứng minh p không vượt \(1/2\). Mẫu có thể chưa đủ mạnh để phân biệt những giá trị đối với phía không.

Một xác suất đuôi liên quan trong ví dụ là:

\[
\sup_{p\le1/2}P_p(K\ge k_{\text{obs}}).
\]

Nó đo mức độ hiếm của các giá trị ít nhất cũng nghiêng về \(H_1\) như đã quan sát theo phía \(H_0\). Trong bài toán này nó bằng xác suất đuôi tại p bằng \(1/2\); đó là một p-value một phía. Nó không phải xác suất p thực sự nhỏ hơn hoặc bằng \(1/2\).

Các kết luận còn phụ thuộc giả định độc lập và cùng p. Mười bit có cùng tỉ lệ riêng nhưng phụ thuộc hoàn toàn không tạo phân phối nhị thức đã dùng để hiệu chỉnh kiểm định.

## 8. Thống kê chuẩn hóa cho một trung bình

Giả sử \(X_1,\ldots,X_n\) i.i.d. chuẩn với trung bình \(\mu\) và độ lệch chuẩn đã biết \(\sigma>0\). Muốn kiểm tra:

\[
H_0:\mu=\mu_0.
\]

Trung bình mẫu có phân phối:

\[
\bar X_n\sim\mathcal N\left(\mu,\frac{\sigma^2}{n}\right).
\]

Chọn:

\[
\boxed{Z=\frac{\bar X_n-\mu_0}{\sigma/\sqrt n}.}
\]

Dưới \(H_0\), Z có phân phối chuẩn tắc chính xác. Tử số đo sai lệch so với mốc; mẫu số đo mức biến động lấy mẫu của trung bình.

Nếu \(H_1:\mu>\mu_0\), bác bỏ ở đuôi phải, chẳng hạn \(Z>z_{1-\alpha}\). Nếu \(H_1:\mu\ne\mu_0\), một kiểm định hai phía quen thuộc bác bỏ khi:

\[
|Z|>z_{1-\alpha/2}.
\]

Ở đây \(z_q\) là phân vị bậc q của chuẩn tắc. Khi \(\alpha=0.05\), ngưỡng một phía xấp xỉ 1.645; ngưỡng trị tuyệt đối hai phía xấp xỉ 1.96.

Không dùng một ngưỡng cố định cho mọi hướng kiểm định. Sự khác nhau đến từ cách phân bố xác suất bác bỏ giữa hai đuôi.

### 8.1. Ví dụ giá trị quan sát

Cho \(n=25\), \(\sigma=10\), \(\mu_0=100\), và quan sát \(\bar x=104\):

\[
z_{\text{obs}}=\frac{104-100}{10/\sqrt{25}}=2.
\]

Tử số bằng 4 nhưng sai số chuẩn bằng 2, nên chênh lệch tương ứng hai sai số chuẩn. Trong mô hình đã nêu, nó nằm trong miền bác bỏ hai phía mức 0.05 theo ngưỡng 1.96.

Nếu tăng \(\sigma\) hoặc giảm n trong khi giữ cùng chênh lệch 4, thống kê chuẩn hóa có thể nhỏ hơn. Mức bằng chứng không chỉ phụ thuộc độ lớn chênh lệch thô mà còn phụ thuộc độ biến động và thiết kế lấy mẫu.

### 8.2. Khi phương sai chưa biết

Nếu các quan sát vẫn i.i.d. chuẩn nhưng \(\sigma\) chưa biết, một lựa chọn là:

\[
T=\frac{\bar X_n-\mu_0}{S/\sqrt n},
\qquad
S^2=\frac1{n-1}\sum_i(X_i-\bar X_n)^2.
\]

Với \(n\ge2\), dưới \(H_0\), thống kê này có phân phối t với n-1 bậc tự do. Nó xử lý tham số phương sai phụ bằng một phân phối tham chiếu không phụ thuộc giá trị \(\sigma\) chưa biết.

Đối với dữ liệu không chuẩn, có thể có những xấp xỉ theo cỡ mẫu dưới các điều kiện thích hợp, nhưng phân phối t chính xác không tự đi theo việc thay \(\sigma\) bằng S trong mọi mô hình. Công thức thống kê và phân phối tham chiếu là hai phần phải được biện minh riêng.

## 9. So sánh thuật toán trên cùng đầu vào

Giả sử mỗi đầu vào i được chạy bằng cả hai thuật toán. Gọi A_i, B_i là thời gian của thuật toán mới và cũ. Đặt:

\[
D_i=A_i-B_i.
\]

Tham số mục tiêu là \(\Delta=\mathbb E[D_i]\). Câu hỏi thuật toán mới nhanh hơn dẫn đến:

\[
H_0:\Delta\ge0,
\qquad H_1:\Delta<0.
\]

Nếu các cặp độc lập, cùng phân phối và những điều kiện cho kiểm định trung bình của D phù hợp, có thể dùng:

\[
T=\frac{\bar D}{S_D/\sqrt n}.
\]

Các giá trị âm đủ lớn về độ lớn là bằng chứng theo hướng thuật toán mới nhanh hơn.

Làm việc với D giữ được quan hệ ghép cặp trên cùng đầu vào. Nếu bỏ ghép cặp rồi dùng công thức hai mẫu độc lập, phân phối tham chiếu có thể không đúng với thiết kế, vì A_i và B_i cùng chịu độ khó của đầu vào i.

Không cần mọi thời gian riêng của hai thuật toán độc lập trong một cặp. Điều cần kiểm tra là giả định của mô hình cho các hiệu D_i và sự độc lập giữa các cặp, cùng những nguồn biến động khác mà thí nghiệm đang coi là ngẫu nhiên.

## 10. Kết luận của kiểm định có giới hạn gì?

### 10.1. Không bác bỏ không có nghĩa chấp nhận là đúng

Một kiểm định có thể không bác bỏ vì giả thuyết không phù hợp với dữ liệu, hoặc vì số liệu quá ít hay quá biến động để phân biệt các khả năng. Cách diễn đạt phù hợp là chưa đủ bằng chứng bác bỏ theo thủ tục và mức đã chọn.

Muốn đưa ra một kết luận xác nhận khác biệt nhỏ hơn dung sai thực tế, cần một câu hỏi và thủ tục riêng, không chỉ đổi tên “không bác bỏ” thành “tương đương”.

### 10.2. Bác bỏ không chỉ ra một độ lớn tác động cố định

Một kiểm định khác biệt có thể bác bỏ vì một chênh lệch nhỏ nhưng được đo rất chính xác. Nó không tự chứng minh chênh lệch đủ lớn để có giá trị ứng dụng.

Nên phân biệt:

- Tham số tác động và giá trị ước lượng của nó.
- Mức biến động lấy mẫu.
- Quy tắc bác bỏ theo mô hình.
- Ngưỡng tác động có ý nghĩa đối với bài toán.

### 10.3. Kiểm định không tự chứng minh nhân quả

Chênh lệch thời gian có thể liên quan việc các nhóm dùng đầu vào khác nhau, chạy ở tải khác nhau hoặc được chọn theo những quy tắc khác nhau. Một kết quả bác bỏ về tham số không tự xử lý các vấn đề thiết kế đó.

Cũng không được coi bác bỏ mô hình tham chiếu là xác nhận mọi chi tiết của một mô hình thay thế cụ thể. Có thể có nhiều cách mô hình bị sai ngoài điều đã được tóm tắt trong \(H_1\).

## 11. Giữ nguyên quy tắc khi đánh giá mức sai lầm

Mức ý nghĩa được tính cho một thủ tục hoàn chỉnh, gồm cách thu mẫu, thống kê, hướng, ngưỡng và quy tắc dừng.

Nếu liên tục xem dữ liệu rồi dừng ngay khi một kiểm định cỡ mẫu cố định bác bỏ, xác suất từng có bác bỏ sai có thể khác mức của một lần kiểm định đã chỉ định trước. Muốn thu dữ liệu tuần tự, cần một thủ tục được hiệu chỉnh cho cách dừng đó.

Nếu thử nhiều thống kê hoặc nhiều nhóm rồi chỉ báo cáo kết quả thuận lợi, cũng cần tính đến toàn bộ quy trình lựa chọn. Mức cho một kiểm định đơn lẻ không tự kiểm soát xác suất ít nhất một bác bỏ sai trong nhiều kiểm định.

Điểm học thuật ở đây là phạm vi của bảo đảm: một xác suất sai lầm chỉ có nghĩa khi mô tả đầy đủ quy tắc tạo ra quyết định. Những thay đổi phụ thuộc dữ liệu là một phần của quy tắc ấy.

## 12. Quy trình xây dựng một kiểm định

1. **Định nghĩa tham số mục tiêu:** xác suất, trung bình hay chênh lệch nào; đơn vị và hướng hiệu là gì?
2. **Mô tả cơ chế quan sát:** độc lập, cùng phân phối, ghép cặp hay lấy mẫu khác?
3. **Đặt \(H_0,H_1\):** hai tập tham số không giao nhau, hướng một phía hoặc hai phía phù hợp câu hỏi.
4. **Chọn thống kê T:** hàm tính được từ mẫu, phản ánh hướng đối thuyết.
5. **Biện minh phân phối dưới \(H_0\):** chính xác, xấp xỉ hoặc mô phỏng; xử lý tham số phụ nếu có.
6. **Chọn miền bác bỏ:** kiểm soát xác suất bác bỏ sai trên toàn bộ phía \(H_0\).
7. **Tính giá trị quan sát:** áp dụng đúng quy tắc đã nêu.
8. **Diễn giải kết quả:** báo tham số và tác động liên quan, cùng giả định và phạm vi kết luận.

Mỗi bước phục vụ một phần của lập luận. Công thức máy tính cho ra một thống kê hoặc p-value chưa thay thế các bước xác định mô hình và giả thuyết.

## 13. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Viết giả thuyết về tỉ lệ mẫu thay vì p | Trộn dữ liệu với tham số mục tiêu | Đặt giả thuyết trên đặc trưng mô hình |
| Cho rằng có dấu bằng thì \(H_0\) luôn đơn | Có thể còn tham số phụ chưa biết | Kiểm tra đã xác định đầy đủ phân phối chưa |
| Chọn hướng sau khi xem dữ liệu | Thay đổi quy trình kiểm soát sai lầm | Nêu hướng từ câu hỏi hoặc hiệu chỉnh thủ tục |
| Dùng phân phối quan sát riêng cho thống kê trung bình | Sai phân phối lấy mẫu | Xét đúng thống kê và cỡ mẫu |
| Dùng chuẩn tắc cho mọi công thức đã chuẩn hóa | Chuẩn hóa không tự tạo phân phối chuẩn | Biện minh phân phối tham chiếu |
| Chỉ kiểm tra mức sai lầm ở một điểm của \(H_0\) hợp | Chưa kiểm soát những điểm khác | Chứng minh điểm xấu nhất hoặc xử lý toàn họ |
| Gọi không bác bỏ là chứng minh \(H_0\) | Thiếu bằng chứng không bằng xác nhận | Giữ đúng ý nghĩa quyết định |
| Đọc mức ý nghĩa như xác suất \(H_0\) đúng sau dữ liệu | Đảo điều kiện xác suất | Hiểu mức là tính chất lấy mẫu của quy tắc |
| Bỏ ghép cặp trong so sánh thuật toán | Làm sai cấu trúc phụ thuộc | Kiểm định trên hiệu hoặc mô hình đúng thiết kế |
| Dừng tùy ý khi vừa có kết quả thuận lợi | Không còn thủ tục cỡ mẫu cố định đã hiệu chỉnh | Xác định đúng quy tắc dừng và phân tích nó |

## 14. Bài tập tự kiểm tra

### Bài 1: Viết hai giả thuyết

Gọi \(\Delta\) là thời gian trung bình của thuật toán mới trừ thời gian trung bình của thuật toán cũ. Muốn tìm bằng chứng thuật toán mới chậm hơn, hãy đặt giả thuyết.

**Lời giải:** Một cách đặt là \(H_0:\Delta\le0\), \(H_1:\Delta>0\). Nếu đổi định nghĩa hiệu thì các dấu phải đổi theo.

### Bài 2: Giả thuyết đơn hay hợp?

Dữ liệu i.i.d. chuẩn với trung bình và phương sai đều chưa biết. \(H_0:\mu=0\) có xác định một phân phối duy nhất không?

**Lời giải:** Không. Phương sai vẫn có thể khác nhau, nên \(H_0\) là giả thuyết hợp dù trung bình được ấn định.

### Bài 3: Thống kê và giá trị quan sát

Một kiểm định dùng \(K=\sum_{i=1}^{10}X_i\). Dữ liệu có 8 giá trị 1. Đâu là biến ngẫu nhiên và đâu là giá trị đã tính?

**Lời giải:** K là thống kê ngẫu nhiên trước khi lấy mẫu; \(k_{\text{obs}}=8\) là giá trị từ mẫu đã quan sát.

### Bài 4: Kiểm định nhị thức rời rạc

Trong ví dụ bộ sinh bit, tại \(p=1/2\), xác suất \(K\ge8\) bằng \(56/1024\). Có thể gọi quy tắc bác bỏ khi \(K\ge8\) là kiểm định mức không quá 0.05 không?

**Lời giải:** Không. \(56/1024\approx0.05469>0.05\). Chọn ngưỡng 9 cho quy tắc bảo thủ với xác suất bác bỏ tại biên bằng \(11/1024\).

### Bài 5: Chuẩn hóa trung bình

Cho n bằng 36, độ lệch chuẩn đã biết bằng 12, mốc \(\mu_0=50\), trung bình quan sát bằng 54. Tính thống kê Z theo mô hình chuẩn độc lập.

**Lời giải:**

\[
z_{\text{obs}}=\frac{54-50}{12/\sqrt{36}}=2.
\]

Muốn ra quyết định còn cần hướng kiểm định và mức ý nghĩa đã chọn.

### Bài 6: Đọc đúng kết luận

Một kiểm định không bác bỏ \(H_0\) ở mức 0.05. Có thể kết luận xác suất \(H_0\) đúng bằng 0.95 không?

**Lời giải:** Không. Mức 0.05 kiểm soát bác bỏ sai theo cơ chế lấy mẫu, không phải xác suất hậu nghiệm của giả thuyết. Không bác bỏ chỉ là quyết định của thủ tục với dữ liệu hiện có.

## 15. Các điểm cần ghi nhớ

Giả thuyết không và giả thuyết đối là những phát biểu về mô hình hoặc tham số. Thống kê kiểm định là hàm của mẫu, còn giá trị quan sát là con số được tính sau khi có dữ liệu. Muốn đánh giá con số đó phải biết phân phối tham chiếu theo \(H_0\).

Miền bác bỏ được chọn để kiểm soát xác suất bác bỏ sai trên toàn bộ phía giả thuyết không. Hướng một phía, hai phía, tính rời rạc và tham số phụ đều ảnh hưởng cách chọn thống kê và ngưỡng.

Một kiểm định cho quyết định có giới hạn trong mô hình và thiết kế đã nêu. Không bác bỏ không chứng minh giả thuyết đúng; bác bỏ cũng không tự xác nhận độ lớn tác động hoặc quan hệ nhân quả. Lập luận đầy đủ phải giữ rõ tham số mục tiêu, cách thu dữ liệu và quy tắc tạo ra kết luận.