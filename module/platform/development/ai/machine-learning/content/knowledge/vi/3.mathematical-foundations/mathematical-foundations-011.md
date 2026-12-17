# Độ ổn định số học và các nguồn sai số khi tính toán

Trong **AI_MACHINE_LEARNING**, việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy đòi hỏi tính toán với dữ liệu, vectơ, ma trận, xác suất, hàm mất mát và đạo hàm. Máy tính thực hiện những phép toán ấy bằng các biểu diễn hữu hạn. Vì thế, hai biểu thức **tương đương về mặt toán học** có thể cho kết quả rất khác nhau khi chạy trên máy.

Bài thuộc chương **Toán học nền tảng**, giúp giải thích vì sao sai số xuất hiện, khi nào một bài toán nhạy với sai số, cách viết phép tính ổn định hơn và cách kiểm tra độ tin cậy của kết quả trong các mô hình học máy cổ điển. Các phép tính số minh họa dùng dữ liệu giả định, không đòi hỏi chạy mô hình thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt sai số của dữ liệu, sai số do mô hình xấp xỉ, sai số làm tròn và sai số do thuật toán.
2. Giải thích độ chính xác số chấm động, sai số tuyệt đối/tương đối, hiện tượng triệt tiêu, tràn số và tràn xuống.
3. Phân biệt **độ nhạy của bài toán** (*conditioning*) với **độ ổn định của thuật toán** (*numerical stability*).
4. Nhận diện và sửa các phép tính thiếu ổn định thường gặp: tính tổng, phương sai, sigmoid, softmax, log loss và giải hệ tuyến tính.
5. Thiết kế phép kiểm tra số học cho quy trình tiền xử lý, huấn luyện, suy luận và đánh giá mô hình.

## 2. Sai số có thể đến từ đâu?

Một kết quả thiếu chính xác có thể xuất hiện **trước** khi máy tính bắt đầu thực hiện phép nhân hoặc phép cộng.

| Nguồn sai số | Bản chất | Ví dụ trong học máy | Cách tiếp cận |
|---|---|---|---|
| **Sai số đo lường/dữ liệu** | Giá trị thu thập không đúng giá trị cần đo | Cảm biến nhiệt độ lệch 0,5 °C; nhãn bị gán sai | Kiểm tra dữ liệu, hiệu chuẩn, xem xét chất lượng nhãn |
| **Sai số mô hình hóa** | Công thức hoặc giả định chưa phản ánh thực tế | Dùng đường thẳng để xấp xỉ quan hệ phi tuyến | Chọn giả định và mô hình phù hợp; phân tích sai số khái quát hóa |
| **Sai số xấp xỉ toán học** | Thay phép tính lý tưởng bằng phép xấp xỉ | Cắt ngắn chuỗi, sai phân hữu hạn, giải số gần đúng | Phân tích bậc sai số, chọn mức xấp xỉ |
| **Sai số biểu diễn và làm tròn** | Số thực không biểu diễn chính xác bằng số bit hữu hạn | Lưu 0,1 dưới dạng `float32` hoặc `float64` | Chọn kiểu số, thay công thức, theo dõi sai số |
| **Sai số do thuật toán** | Các bước biến đổi làm khuếch đại hoặc tích lũy sai số | Giải bình phương tối thiểu bằng phương trình chuẩn khi cột dữ liệu gần phụ thuộc tuyến tính | Chọn thuật toán số ổn định hơn |
| **Sai số do dừng lặp** | Dừng tối ưu hóa hoặc giải phương trình trước khi đạt độ chính xác cần thiết | Bộ giải dừng vì vượt số vòng lặp | Theo dõi độ hội tụ, phần dư và tiêu chí dừng |

**Phân biệt:** một mô hình dự báo sai vì dữ liệu không đủ hoặc vì giả định mô hình sai là vấn đề học máy/mô hình hóa. Kết quả bị `NaN` vì chia cho 0 hoặc logarit của 0 là vấn đề số học. Hai nhóm lỗi có thể đồng thời xảy ra, nên việc sửa lỗi số học **không tự động** làm mô hình khái quát hóa tốt hơn.

### Sai số tuyệt đối và tương đối

Gọi \(x\) là giá trị tham chiếu và \(\hat x\) là giá trị tính được:

\[
E_{\mathrm{abs}}=|\hat x-x|,
\qquad
E_{\mathrm{rel}}=\frac{|\hat x-x|}{|x|},\quad x\ne0.
\]

Ví dụ, giá trị đúng là \(1000\), kết quả tính được \(999{,}9\). Khi ấy sai số tuyệt đối bằng \(0{,}1\), sai số tương đối bằng \(0{,}01\%\).

Sai số tương đối **không xác định khi giá trị đúng bằng 0**; gần 0, nó có thể rất lớn dù sai số tuyệt đối nhỏ. Trong kiểm thử, cần xem xét **cả dung sai tuyệt đối lẫn tương đối** và đơn vị đo, thay vì chỉ dùng một tỷ lệ phần trăm.

## 3. Vì sao số chấm động khác số thực?

### 3.1. Biểu diễn hữu hạn

Phần lớn hệ thống học máy sử dụng các kiểu số chấm động theo chuẩn IEEE 754:

- **`float32`**: thường có 24 bit độ chính xác phần định trị (kể cả bit ẩn), tương đương khoảng 7 chữ số thập phân có nghĩa.
- **`float64`**: thường có 53 bit độ chính xác phần định trị, tương đương khoảng 15–16 chữ số thập phân có nghĩa.

Số \(0{,}1\) không có biểu diễn nhị phân hữu hạn, nên phép cộng:

\[
0{,}1+0{,}2
\]

có thể lưu ra một số gần \(0{,}3\) nhưng **không bằng chính xác** biểu diễn của \(0{,}3\). Vì vậy, khi so sánh kết quả phép tính số chấm động, thường cần dung sai phù hợp thay vì so sánh bằng tuyệt đối.

Đại lượng `machine epsilon` của `float64` bằng \(2^{-52}\approx2{,}22\cdot10^{-16}\): đây là khoảng cách từ \(1\) đến số `float64` kế tiếp lớn hơn \(1\). Trong mô hình làm tròn đến số gần nhất, **unit roundoff** thường ký hiệu \(u=2^{-53}\approx1{,}11\cdot10^{-16}\). Hai định nghĩa này liên quan nhưng **không đồng nhất**.

Sai số làm tròn của từng phép toán cơ bản thường nhỏ nếu kết quả nằm trong phạm vi số chuẩn và phép toán được làm tròn đúng; tuy nhiên, nhiều phép cộng, nhân và chia liên tiếp có thể khiến sai số tăng đáng kể.

### 3.2. Tính không kết hợp

Trong số thực, phép cộng có tính kết hợp. Trên máy tính, cách nhóm các phép cộng có thể thay đổi kết quả:

\[
(10^{16}-10^{16})+1
\quad\text{so với}\quad
10^{16}+(-10^{16}+1).
\]

Về số học thực, hai kết quả đều bằng \(1\). Với `float64`, biểu thức thứ nhất cho \(1\), còn ở biểu thức thứ hai, \(-10^{16}+1\) bị làm tròn thành \(-10^{16}\), nên tổng có thể cho \(0\). Thứ tự cộng, cách phân lô và phương pháp tính tổng có ảnh hưởng thực tế.

Hiện tượng tương tự có thể xuất hiện khi tính tổng gradient trên nhiều mẫu, tính điểm tích vô hướng trong hồi quy tuyến tính hoặc cộng xác suất rất nhỏ.

### 3.3. Triệt tiêu chữ số có nghĩa (*catastrophic cancellation*)

Khi trừ hai số gần bằng nhau, phần kết quả còn lại có thể chủ yếu chứa sai số làm tròn trước đó.

Xét:

\[
f(x)=\sqrt{x^2+1}-x,\quad x>0.
\]

Với \(x=10^8\), giá trị đúng xấp xỉ \(5\cdot10^{-9}\). Tuy nhiên, ở `float64`, phép tính \(x^2+1\) có thể làm mất số \(1\) khi làm tròn; sau khi căn rồi trừ \(x\), kết quả trực tiếp có thể là **0**.

Nhân cả tử và mẫu với biểu thức liên hợp:

\[
\sqrt{x^2+1}-x
=\frac{1}{\sqrt{x^2+1}+x}.
\]

Biểu thức thứ hai tránh phép trừ hai số gần nhau và cho kết quả xấp xỉ \(5\cdot10^{-9}\) khi \(x=10^8\). Đây là ví dụ cho thấy **biến đổi đại số có thể cải thiện tính ổn định số**.

Lưu ý: nếu \(x\) rất lớn đến mức \(x^2\) tràn số, cần thêm một công thức tránh bình phương trực tiếp, chẳng hạn với \(x>0\):

\[
f(x)=\frac{1/x}{\sqrt{1+(1/x)^2}+1}.
\]

Không có công thức nào bảo đảm an toàn trên mọi miền đầu vào mà không kiểm tra giới hạn kiểu số.

### 3.4. Tràn số, tràn xuống, mất độ chính xác

- **Overflow (tràn số):** kết quả vượt giới hạn biểu diễn, thường thành `inf`. Ví dụ `exp(1000)` đối với `float64`.
- **Underflow (tràn xuống):** kết quả dương khác 0 nhưng nhỏ đến mức bị làm tròn về 0 hoặc thành số dưới chuẩn với độ chính xác tương đối giảm. Ví dụ tích `1e-300 * 1e-300` trong `float64`.
- **Loss of significance:** cộng số nhỏ vào số rất lớn có thể không làm giá trị lớn thay đổi.
- **`NaN`:** kết quả không phải một số hợp lệ, ví dụ một số phép biến đổi không xác định.

Không nên chỉ thêm một hằng số rất nhỏ vào mọi mẫu số hoặc cắt mọi giá trị thành khoảng cố định. Những cách đó có thể che lỗi, thay đổi hàm mục tiêu và tạo ra sai lệch có hệ thống.

## 4. Độ nhạy của bài toán và độ ổn định của thuật toán

Hai khái niệm này giải quyết hai câu hỏi khác nhau:

- **Conditioning – độ nhạy của bài toán:** Nếu đầu vào chỉ thay đổi rất ít, kết quả toán học chính xác thay đổi nhiều hay ít?
- **Numerical stability – độ ổn định của thuật toán:** Với một bài toán đã cho, phương pháp tính có làm tăng sai số làm tròn vượt mức cần thiết hay không?

Một bài toán có thể **kém điều kiện** ngay cả khi thuật toán rất tốt: dữ liệu đầu vào thay đổi chút ít cũng làm đáp án khác nhiều. Ngược lại, một bài toán có điều kiện tốt vẫn có thể cho kết quả sai nặng nếu dùng công thức hoặc thuật toán không ổn định.

### 4.1. Số điều kiện của một hàm vô hướng

Với hàm khả vi \(y=f(x)\), và \(x,f(x)\ne0\), số điều kiện tương đối cục bộ là:

\[
\kappa_f(x)=\left|\frac{x f'(x)}{f(x)}\right|.
\]

Khi biến đổi đầu vào nhỏ \(\Delta x\), một xấp xỉ bậc nhất là:

\[
\frac{|\Delta y|}{|y|}
\approx \kappa_f(x)\frac{|\Delta x|}{|x|}.
\]

Chẳng hạn \(f(x)=1-x\) có:

\[
\kappa_f(x)=\left|\frac{x}{1-x}\right|.
\]

Khi \(x\) gần \(1\), số điều kiện rất lớn; một nhiễu nhỏ của đầu vào có thể làm tỷ lệ thay đổi của đầu ra tăng mạnh. Bài toán tìm hiệu hai số gần nhau vốn nhạy với sai số tương đối của **dữ liệu đầu vào**. Viết lại thuật toán có thể giảm lỗi làm tròn, nhưng không xóa được độ nhạy có sẵn của bài toán.

### 4.2. Sai số tiến và sai số lùi

- **Sai số tiến (forward error):** kết quả tính được \(\hat y\) lệch bao nhiêu so với kết quả đúng \(y=f(x)\).
- **Sai số lùi (backward error):** có thể coi \(\hat y\) là đáp án chính xác cho một đầu vào \(\hat x=x+\Delta x\) gần đầu vào ban đầu đến mức nào?

Thuật toán **ổn định theo sai số lùi** (backward stable) trả về nghiệm chính xác của một bài toán bị nhiễu rất nhỏ theo tiêu chí thích hợp. Đây là tính chất mạnh và hữu ích, nhưng **không đảm bảo sai số tiến nhỏ** nếu bản thân bài toán kém điều kiện.

Với đầu vào, kiểu số và cấu trúc bài toán tương ứng, có thể hiểu sơ lược:

\[
\text{sai số tiến tương đối}
\;\lesssim\;
\text{số điều kiện}\times
\text{sai số lùi tương đối},
\]

với điều kiện đang ở vùng sai số nhỏ và các giả định xấp xỉ bậc nhất hợp lệ.

### 4.3. Tính tổng có triệt tiêu

Với tổng \(S=\sum_i x_i\ne0\), một chỉ số điều kiện theo nhiễu tương đối của các số hạng là:

\[
\kappa_{\mathrm{sum}}
=\frac{\sum_i|x_i|}{|\sum_i x_i|}.
\]

Nếu các số hạng khác dấu gần như triệt tiêu, mẫu số nhỏ và \(\kappa_{\mathrm{sum}}\) lớn. Trong số học chấm động với unit roundoff \(u\), một cận sai số tuyệt đối thường dùng cho cách cộng tuần tự là:

\[
|\hat S-S|
\;\lesssim\;
\gamma_{n-1}\sum_i|x_i|,
\qquad
\gamma_k=\frac{ku}{1-ku},\quad ku<1,
\]

khi bỏ qua các ngoại lệ như overflow và underflow. Đây không phải bảo đảm rằng sai số **tương đối** của tổng sẽ nhỏ nếu \(S\) gần 0.

Các kỹ thuật giúp giảm sai số tích lũy gồm tính tổng theo cặp (*pairwise summation*), tổng có bù (*Kahan summation*) hoặc hàm tính tổng có độ chính xác cao như `math.fsum` trong Python. Kết quả có thể khác nhau tùy cách hiện thực và nền tảng phần cứng.

## 5. Các phép tính ổn định thường gặp trong học máy

### 5.1. Sigmoid

Trong hồi quy logistic, phép biến đổi logit \(z\) thành xác suất lớp dương là:

\[
\sigma(z)=\frac{1}{1+e^{-z}}.
\]

Nếu lập trình nguyên công thức này với \(z=-1000\), biểu thức \(e^{1000}\) có thể tràn số. Dùng công thức chia nhánh:

\[
\sigma(z)=
\begin{cases}
\dfrac{1}{1+e^{-z}},&z\ge 0,\\[5pt]
\dfrac{e^z}{1+e^z},&z<0.
\end{cases}
\]

Với \(z\) âm rất lớn, \(e^z\) có thể làm tròn về 0, phù hợp với việc xác suất thật cực nhỏ; điều quan trọng là tránh overflow và giá trị không xác định trong bước tính.

### 5.2. Softmax và log-sum-exp

Với logit \(z_1,\dots,z_K\), softmax là:

\[
p_i=\frac{e^{z_i}}{\sum_{j=1}^{K}e^{z_j}}.
\]

Nếu tất cả logit rất lớn, phép tính trực tiếp có thể tạo dạng `inf / inf`. Đặt \(m=\max_j z_j\), rồi biến đổi:

\[
p_i=\frac{e^{z_i-m}}{\sum_j e^{z_j-m}}.
\]

Mọi số mũ \(z_i-m\le0\), nên tránh được overflow cho tập logit hữu hạn.

Phép tính:

\[
\operatorname{LSE}(z)=\log\left(\sum_j e^{z_j}\right)
=m+\log\left(\sum_j e^{z_j-m}\right)
\]

được gọi là **log-sum-exp**. Nó xuất hiện trong chuẩn hóa phân phối, tính xác suất, mô hình phân loại và suy luận xác suất. Cần quy ước riêng cho trường hợp toàn bộ logit bằng \(-\infty\) hoặc có đầu vào `NaN`.

### 5.3. Cross-entropy từ logit

Một cách tính binary cross-entropy thiếu ổn định là:

\[
L=-y\log p-(1-y)\log(1-p),\quad p=\sigma(z),\quad y\in\{0,1\}.
\]

Khi \(|z|\) lớn, \(p\) có thể làm tròn thành đúng \(0\) hoặc \(1\), dẫn đến logarit của 0 hoặc biểu thức \(0\cdot\infty\) không xác định.

Có thể tính **trực tiếp từ logit**:

\[
L(z,y)=\log(1+e^z)-yz
=\max(z,0)-yz+\log(1+e^{-|z|}).
\]

Biểu thức cuối tránh phép lấy log của xác suất đã bão hòa. Khi sử dụng thư viện học máy, nên ưu tiên các hàm loss **nhận logit trực tiếp**, chẳng hạn dạng `BCEWithLogits`, thay vì tự ghép sigmoid rồi logarit.

### 5.4. Hàm đặc biệt cho số nhỏ

Một số thư viện cung cấp các hàm giảm mất chữ số có nghĩa:

- `log1p(x)` tính \(\log(1+x)\) chính xác hơn khi \(x\) gần 0.
- `expm1(x)` tính \(e^x-1\) chính xác hơn khi \(x\) gần 0.
- `hypot(a,b)` tính \(\sqrt{a^2+b^2}\) với kỹ thuật tránh overflow/underflow trung gian.
- `logaddexp(a,b)` tính \(\log(e^a+e^b)\) mà không cần tính trực tiếp hai số mũ lớn.

Ví dụ, dùng `log1p(x)` thay cho `log(1+x)` với \(x\) rất nhỏ sẽ tránh tình trạng \(1+x\) bị làm tròn thành \(1\), khiến logarit bằng \(0\) dù giá trị đúng khác 0.

### 5.5. Phương sai và chuẩn hóa đặc trưng

Một đồng nhất thức toán học thường dùng là:

\[
\operatorname{Var}(X)=E[X^2]-(E[X])^2.
\]

Công thức này có thể kém ổn định nếu các giá trị đều rất lớn nhưng phương sai nhỏ. Ví dụ: \(10^9+1,\;10^9+2,\;10^9+3\) có phương sai tổng thể chính xác bằng \(2/3\), nhưng hai số hạng \(E[X^2]\) và \((E[X])^2\) đều cỡ \(10^{18}\). Phép trừ chúng dễ mất phần chênh lệch nhỏ.

Để tính phương sai gia tăng, có thể dùng thuật toán **Welford**:

\[
\begin{aligned}
\delta_n &= x_n-\mu_{n-1},\\
\mu_n &= \mu_{n-1}+\frac{\delta_n}{n},\\
M_{2,n} &= M_{2,n-1}+\delta_n(x_n-\mu_n).
\end{aligned}
\]

Khi kết thúc với \(n>1\), phương sai mẫu là \(s^2=M_{2,n}/(n-1)\); phương sai tổng thể của chính tập dữ liệu đó là \(M_{2,n}/n\).

Welford thường ổn định hơn công thức “trung bình bình phương trừ bình phương trung bình”, nhưng không khắc phục được việc **đầu vào đã mất thông tin** do làm tròn trước khi vào thuật toán.

Khi chuẩn hóa một đặc trưng:

\[
x'=\frac{x-\mu}{s},
\]

cần xử lý trường hợp \(s=0\) hoặc quá nhỏ theo chính sách rõ ràng (ví dụ loại bỏ đặc trưng hằng hoặc giữ giá trị chuẩn hóa 0). Không nên chia cho một số tùy ý nhỏ rồi coi đó là xử lý hoàn chỉnh. Thống kê \(\mu,s\) phải được ước lượng từ dữ liệu train theo đúng quy trình để tránh rò rỉ dữ liệu; đây là yêu cầu của đánh giá mô hình, bên cạnh yêu cầu số học.

## 6. Đại số tuyến tính: đặc trưng gần phụ thuộc và giải hệ

Một bài toán cơ bản của học máy cổ điển là bình phương tối thiểu:

\[
\min_\beta\|X\beta-y\|_2^2.
\]

Nếu \(X\) có đủ hạng cột, nghiệm có thể viết trên giấy:

\[
\hat\beta=(X^\top X)^{-1}X^\top y.
\]

**Không nên dùng phép tính nghịch đảo tường minh này làm cách giải mặc định.** Nó có thể kém ổn định, đặc biệt khi các cột đặc trưng gần tuyến tính phụ thuộc hoặc có thang đo rất khác nhau.

### 6.1. Số điều kiện của ma trận

Với ma trận khả nghịch \(A\), số điều kiện chuẩn 2 là:

\[
\kappa_2(A)=\|A\|_2\|A^{-1}\|_2
=\frac{\sigma_{\max}(A)}{\sigma_{\min}(A)},
\]

trong đó \(\sigma_{\max},\sigma_{\min}\) là trị kỳ dị lớn nhất/nhỏ nhất.

- \(\kappa_2(A)\) gần \(1\) biểu thị điều kiện tương đối tốt.
- \(\kappa_2(A)\) lớn biểu thị độ nhạy cao với nhiễu đầu vào.
- Khi \(A\) suy biến, \(\sigma_{\min}=0\), số điều kiện là vô hạn theo định nghĩa này.

Với \(X\) đủ hạng cột trong số học chính xác:

\[
\kappa_2(X^\top X)=\kappa_2(X)^2.
\]

Vì vậy, tạo \(X^\top X\) có thể **bình phương mức kém điều kiện** và còn phát sinh sai số khi tính tích ma trận. Nếu hai cột gần trùng nhau, nghiệm hệ số hồi quy có thể biến động rất mạnh dù sai số dự báo trên dữ liệu quan sát không tăng tương ứng.

### 6.2. Chọn phương pháp ổn định hơn

| Công việc | Cách làm dễ gặp | Lựa chọn thường đáng tin cậy hơn |
|---|---|---|
| Giải hệ \(A x=b\) | Tính \(A^{-1}b\) | Dùng bộ giải hệ tuyến tính trực tiếp, có pivoting khi phù hợp |
| Bình phương tối thiểu | Lập \(X^\top X\) và nghịch đảo | Giải bằng **QR** hoặc **SVD**, ví dụ hàm `lstsq` |
| Gặp đặc trưng gần tuyến tính phụ thuộc | Giữ nguyên rồi diễn giải hệ số như chắc chắn | Kiểm tra trị kỳ dị, độ điều kiện, loại/gộp biến hoặc **regularization** |
| Đặc trưng chênh lệch thang đo | Dùng thẳng trong tối ưu hóa | Chuẩn hóa/chia tỉ lệ dựa trên thống kê train |
| Phải tính vector norm | Cộng các bình phương rất lớn rồi lấy căn | Dùng thuật toán chuẩn hóa theo thang đo, ví dụ `hypot` trong hai chiều |

**Regularization** (ví dụ ridge) thay bài toán thành:

\[
\min_\beta \|X\beta-y\|_2^2+\lambda\|\beta\|_2^2,\qquad \lambda>0.
\]

Nó có thể giảm độ nhạy và giúp điều hòa nghiệm khi đặc trưng tương quan cao, nhưng **thay đổi mục tiêu thống kê**, có thể làm tăng độ chệch. Chọn \(\lambda\) bằng dữ liệu validation; khi giải số vẫn nên dùng bộ giải thích hợp thay vì tự tính nghịch đảo tường minh.

**Một cảnh báo khác:** phần dư \(\|A\hat x-b\|\) nhỏ không đủ chứng minh nghiệm \(\hat x\) gần nghiệm đúng nếu \(A\) kém điều kiện. Cần xem phần dư được chuẩn hóa, số điều kiện và tính nhạy với nhiễu khi diễn giải kết quả.

## 7. Độ ổn định trong huấn luyện và tối ưu hóa

Nhiều mô hình học máy cổ điển tối thiểu hóa một hàm mất mát:

\[
\theta_{k+1}=\theta_k-\eta\nabla L(\theta_k).
\]

Ở đây \(\eta\) là learning rate. Kết quả phụ thuộc vào **cả tính chất toán học của hàm mất mát** và **cách tính số**.

### 7.1. Thang đo dữ liệu và gradient

Khi một đặc trưng có thang giá trị \(10^9\) và đặc trưng khác chỉ cỡ \(10^{-2}\), độ cong theo các hướng tham số có thể khác nhau rất lớn, dẫn đến bước tối ưu không phù hợp. Chuẩn hóa dữ liệu giúp cải thiện điều kiện của nhiều bài toán tối ưu, nhưng không phải lúc nào cũng chữa được đa cộng tuyến hay tính kém xác định.

Dấu hiệu cần kiểm tra: loss dao động mạnh hoặc thành `inf/NaN`, gradient có độ lớn cực đoan, tham số nhạy bất thường với nhiễu nhỏ. Đây là **triệu chứng**, không phải bằng chứng duy nhất của vấn đề số học: learning rate sai, dữ liệu lỗi hoặc mô hình không phù hợp cũng có thể gây hiện tượng tương tự.

### 7.2. Kiểm tra gradient bằng sai phân hữu hạn

Với hàm một chiều trơn \(f\), hai xấp xỉ đạo hàm thường dùng là:

\[
f'(x)\approx\frac{f(x+h)-f(x)}{h}
\quad\text{(sai phân tiến)},
\]

\[
f'(x)\approx\frac{f(x+h)-f(x-h)}{2h}
\quad\text{(sai phân trung tâm)}.
\]

- \(h\) **quá lớn**: sai số cắt cụt xấp xỉ lớn.
- \(h\) **quá nhỏ**: phép trừ hai giá trị gần nhau gây mất chữ số có nghĩa và sai số làm tròn bị chia cho \(h\).
- Với hàm đủ trơn và biến đã chia tỉ lệ phù hợp, lựa chọn \(h\) thường liên quan tới \(\sqrt{u}\) cho sai phân tiến, và \(u^{1/3}\) cho sai phân trung tâm. Đây là quy tắc khởi đầu theo giả định đơn giản, không phải một giá trị cố định phù hợp mọi hàm.

Khi so sánh gradient số với gradient giải tích hoặc tự động vi phân, dùng nhiều \(h\), kiểm tra điều kiện xác định của hàm và áp dụng dung sai cả tuyệt đối lẫn tương đối.

### 7.3. Độ chính xác và tính tái lập

`float32` thường tiết kiệm bộ nhớ và nhanh hơn trên nhiều thiết bị; `float64` có nhiều chữ số có nghĩa hơn nhưng không tự giải quyết tất cả vấn đề ổn định. Kết quả có thể thay đổi theo thứ tự cộng, mức song song, backend và phần cứng, ngay cả khi giữ cùng seed.

Khi sự khác biệt kết quả rất nhỏ, cần xác định liệu nó đến từ sai số số học hay hiệu quả mô hình thật. Báo cáo độ biến thiên giữa các lần chạy/seed và dữ liệu đánh giá độc lập khi so sánh các mô hình.

## 8. Ví dụ Python: phép tính ổn định với thư viện chuẩn

Đoạn mã sau minh họa cách viết số học an toàn hơn trong một số phạm vi đầu vào. Không cần thư viện bên ngoài. Nó **không thay thế** các hàm triển khai đã được kiểm chứng trong thư viện tính toán chuyên dụng.

```python
import math


def sigmoid_stable(z):
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    ez = math.exp(z)
    return ez / (1.0 + ez)


def softmax_stable(logits):
    if not logits or not all(math.isfinite(z) for z in logits):
        raise ValueError("Logits phai la day so thuc huu han, khong rong")
    m = max(logits)
    weights = [math.exp(z - m) for z in logits]
    total = math.fsum(weights)
    return [v / total for v in weights]


def logloss_binary_from_logit(z, y):
    if not math.isfinite(z) or y not in (0, 1):
        raise ValueError("z phai huu han, y phai bang 0 hoac 1")
    return max(z, 0.0) - y * z + math.log1p(math.exp(-abs(z)))


def sample_variance_welford(values):
    count = 0
    mean = 0.0
    m2 = 0.0
    for x in values:
        count += 1
        delta = x - mean
        mean += delta / count
        m2 += delta * (x - mean)
    if count < 2:
        raise ValueError("Can it nhat 2 gia tri")
    return mean, m2 / (count - 1)


# Mat thong tin khi cong tong theo thu tu khong phu hop:
numbers = [1e16, 1.0, -1e16]
print(sum(numbers))        # Thuong la 0.0 trong float64
print(math.fsum(numbers))  # 1.0

# Tranh overflow trong sigmoid, softmax, cross-entropy:
print(sigmoid_stable(-1000.0))        # 0.0 do underflow hop ly
print(softmax_stable([1000, 1001, 1002]))
print(logloss_binary_from_logit(-1000.0, 1))  # Xap xi 1000.0

# Phuong sai mau cua ba gia tri la 1.0:
print(sample_variance_welford([1e9 + 1, 1e9 + 2, 1e9 + 3]))
```

Kết quả softmax minh họa cho logits \([1000,1001,1002]\) xấp xỉ:

\[
(0{,}09003;\ 0{,}24473;\ 0{,}66524).
\]

Các hàm trên chủ động kiểm tra dữ liệu hợp lệ với softmax và loss. Trong pipeline thực tế, cần quy định thêm cách xử lý dữ liệu thiếu, giá trị vô hạn và kiểu dữ liệu đầu vào; không tự động xem `NaN` là một xác suất hợp lệ.

## 9. Quy trình kiểm tra ổn định số trong một dự án học máy

Dưới đây là trình tự có thể áp dụng cho hồi quy tuyến tính, logistic regression, SVM, cây quyết định hoặc một bước suy luận dùng xác suất:

1. **Định nghĩa miền giá trị hợp lệ.** Xác định đơn vị và phạm vi đặc trưng, nhãn, điểm dự đoán, loss và gradient. Kiểm tra tỷ lệ giá trị thiếu, giá trị vô hạn và khác biệt thang đo.
2. **Xác định kiểu số.** Ghi nhận `float32`, `float64` hoặc độ chính xác hỗn hợp ở những phép tính quan trọng. Nếu độ chênh lệch rất nhỏ quyết định nhãn hoặc ngưỡng hành động, đánh giá xem kiểu số hiện tại đủ chính xác không.
3. **Rà soát phép tính nhạy cảm.** Tìm trừ hai số gần nhau, bình phương rồi lấy hiệu, `exp` với đối số lớn, `log(0)`, phép chia mẫu số gần 0, tích nhiều xác suất nhỏ và nghịch đảo ma trận tường minh.
4. **Chọn thuật toán số phù hợp.** Dùng log-sum-exp, loss từ logit, tính tổng có bù, Welford, QR/SVD và các bộ giải thư viện cho trường hợp thích hợp.
5. **Tạo phép thử có tham chiếu.** So sánh với công thức biến đổi ổn định hoặc phép tính độ chính xác cao hơn nếu khả thi; thử đầu vào rất nhỏ, rất lớn, gần bằng nhau, dữ liệu hằng, ma trận gần suy biến và lớp dữ liệu hiếm.
6. **So sánh bằng dung sai có ý nghĩa.** Dùng dung sai tuyệt đối cho giá trị gần 0, dung sai tương đối cho giá trị khác 0; chọn dựa trên đơn vị và tác động nghiệp vụ. Kiểm tra bất biến: softmax không âm và tổng xác suất gần 1; phương sai lý tưởng không âm; loss hữu hạn trên miền hợp lệ.
7. **Đánh giá độ nhạy.** Thay đổi đầu vào/seed/kiểu số trong phạm vi nhỏ để xem hệ số, quyết định dự đoán và metric biến động ra sao. Ghi lại liệu biến động có ý nghĩa với bài toán thực tế không.
8. **Đặt kiểm tra khi vận hành.** Theo dõi số lượng `NaN/inf`, loss và gradient cực đoan, phân phối điểm, thay đổi thang đo dữ liệu và cảnh báo khi kết quả vi phạm miền hợp lệ.

Không nên “sửa” mọi kết quả bất thường bằng cắt giá trị cứng hoặc loại bỏ điểm khác biệt mà chưa điều tra nguyên nhân. Giới hạn số học, trường hợp dữ liệu hiếm và hiện tượng thật của hệ thống có thể tạo triệu chứng giống nhau.

## 10. Bài tập thực hành

### Bài 1 – Sai số biểu diễn và thứ tự cộng

Cho ba số chấm động `float64` theo thứ tự:

\[
a=10^{16},\quad b=1,\quad c=-10^{16}.
\]

1. Tổng trong số học thực là bao nhiêu?
2. Vì sao cộng tuần tự `(a+b)+c` có thể cho kết quả khác phép tính thực?
3. Với bài toán tính tổng hàng triệu giá trị có cả số dương và âm, nên dùng kỹ thuật hoặc phép kiểm tra nào?

### Bài 2 – Chọn công thức tránh triệt tiêu

Cho \(x=10^8\) và:

\[
g(x)=\sqrt{x^2+1}-x.
\]

1. Chứng minh \(g(x)=1/(\sqrt{x^2+1}+x)\) khi \(x>0\).
2. Ước lượng kết quả thực của \(g(10^8)\).
3. Giải thích vì sao công thức trực tiếp có thể cho giá trị \(0\) trong `float64`.

### Bài 3 – Phương sai và chuẩn hóa

Cho ba giá trị \(10^9+1\), \(10^9+2\), \(10^9+3\).

1. Tính trung bình, phương sai tổng thể và phương sai mẫu trong số học chính xác.
2. Giải thích tại sao công thức \(E[X^2]-(E[X])^2\) dễ bị sai khi dùng số chấm động.
3. Nêu một cách tính phương sai đáng tin cậy hơn; giải thích cần làm gì nếu một đặc trưng có phương sai đúng bằng 0.

### Bài 4 – Hồi quy tuyến tính và điều kiện ma trận

Ma trận thiết kế có hai cột: \(x_1\) là chiều dài đo bằng mét và \(x_2\) gần bằng \(100x_1\) với nhiễu rất nhỏ. Nhóm định dùng \((X^\top X)^{-1}X^\top y\) để tìm hệ số.

1. Những dấu hiệu nào cho thấy kết quả có thể nhạy với nhiễu?
2. Vì sao việc tạo \(X^\top X\) có thể khiến vấn đề xấu hơn?
3. Đề xuất ít nhất hai biện pháp và giải thích giới hạn của chúng.

### Bài 5 – Softmax và tổn thất

Cho logits \([1000,1001,1002]\).

1. Vì sao softmax trực tiếp với `exp(1000)` có thể thất bại?
2. Chọn cách biến đổi ổn định và tính gần đúng ba xác suất.
3. Với mô hình nhị phân có logit \(z=-1000\), nhãn đúng \(y=1\), dự đoán loss nên được tính như thế nào để tránh `log(0)`?

<details>
<summary>Gợi ý và đáp án tự đối chiếu</summary>

**Bài 1:** Tổng thực bằng \(1\). Khi cộng \(10^{16}+1\), số \(1\) có thể bị làm tròn mất trong `float64`; cộng với \(-10^{16}\) sau đó cho \(0\). Cân nhắc `math.fsum`, tính tổng có bù/tính theo cặp, đối chiếu nhiều thứ tự cộng và phân tích độ nhạy.

**Bài 2:** Nhân tử/mẫu với liên hợp và dùng \((\sqrt{x^2+1}-x)(\sqrt{x^2+1}+x)=1\). Khi \(x=10^8\), mẫu số gần \(2\cdot10^8\), nên \(g(x)\approx5\cdot10^{-9}\). Phép tính trực tiếp có thể mất số \(1\) trong \(x^2+1\), dẫn đến trừ hai giá trị bằng nhau sau khi làm tròn.

**Bài 3:** Trung bình bằng \(10^9+2\); các độ lệch là \(-1,0,1\). Phương sai tổng thể là \((1+0+1)/3=2/3\); phương sai mẫu là \((1+0+1)/(3-1)=1\). Phép trừ hai đại lượng gần \(10^{18}\) có thể mất kết quả nhỏ; dùng Welford hoặc thuật toán hai lượt thích hợp. Nếu phương sai bằng 0, không chia cho độ lệch chuẩn 0; cần chính sách xử lý đặc trưng hằng.

**Bài 4:** Hai cột gần phụ thuộc tuyến tính làm trị kỳ dị nhỏ, tăng số điều kiện của \(X\); khi lập \(X^\top X\) số điều kiện bị bình phương trong số học chính xác. Có thể chuẩn hóa thang đo, dùng QR/SVD thay nghịch đảo và cân nhắc loại bớt cột gần trùng hay ridge. Chuẩn hóa **không tự chữa** sự phụ thuộc tuyến tính; ridge thay đổi bài toán và cần chọn tham số phù hợp.

**Bài 5:** `exp(1000)` vượt khoảng biểu diễn của `float64`. Trừ logit lớn nhất \(1002\) ta được \([-2,-1,0]\), nên xác suất xấp xỉ \((0{,}09003;\ 0{,}24473;\ 0{,}66524)\). Với \(z=-1000,y=1\), dùng biểu thức ổn định \(\max(z,0)-yz+\log(1+e^{-|z|})\); loss xấp xỉ \(1000\), hữu hạn và có ý nghĩa, không cần lấy logarit của xác suất đã làm tròn về 0.

</details>

## 11. Tóm tắt kiến thức

- **Sai số dữ liệu, sai số mô hình và sai số số học khác nhau.** Mỗi nguồn cần công cụ kiểm tra phù hợp.
- **Không thể coi số chấm động là số thực vô hạn độ chính xác.** Phép toán có thể không kết hợp; overflow, underflow và triệt tiêu làm ảnh hưởng mạnh đến kết quả.
- **Độ nhạy là tính chất của bài toán; ổn định là tính chất của cách tính.** Thuật toán ổn định vẫn có thể cho sai số tiến lớn nếu đầu vào kém điều kiện.
- **Ưu tiên công thức ổn định và bộ giải số đáng tin cậy:** log-sum-exp, loss tính từ logit, `log1p`, `expm1`, Welford, tính tổng có bù, QR/SVD thay vì nghịch đảo ma trận tường minh.
- **Kiểm tra điều kiện vận hành:** kiểu số, miền đầu vào, dung sai, độ nhạy, phép thử cực trị và ý nghĩa thực tế của sai lệch.

Nền tảng số học đáng tin cậy giúp so sánh mô hình học máy cổ điển đúng hơn, kiểm tra kết quả huấn luyện và suy luận có cơ sở hơn, đồng thời giảm nguy cơ kết luận sai từ các chênh lệch chỉ do cách máy tính làm tròn.
