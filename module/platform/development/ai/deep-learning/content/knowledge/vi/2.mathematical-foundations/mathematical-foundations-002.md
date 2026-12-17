# Tích vô hướng, phép chiếu, chuẩn và khoảng cách trong không gian đặc trưng

Trong học sâu, một ảnh, đoạn âm thanh, câu văn, cửa sổ chuỗi thời gian hay nút đồ thị thường được biến đổi thành **vector đặc trưng** (feature vector, embedding). Mạng nơ-ron học cách tạo ra các vector mà hình học của chúng phục vụ nhiệm vụ: nhận dạng, phân loại, tìm kiếm tương tự, dự báo hoặc phát hiện bất thường. Để hiểu hình học ấy, cần nắm chắc bốn công cụ: **tích vô hướng**, **phép chiếu**, **chuẩn** và **khoảng cách**.

Ví dụ, hai embedding văn bản có thể gần nhau về hướng dù khác độ dài; một vector đặc trưng có thể được tách thành thành phần nằm trên một hướng quan trọng và phần dư vuông góc; một bộ tìm kiếm ảnh có thể xếp hạng láng giềng bằng khoảng cách Euclid hoặc độ tương đồng cosine. Mỗi lựa chọn mang một giả định khác nhau về ý nghĩa của biểu diễn.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Tính và giải thích tích vô hướng, góc giữa hai vector cùng không gian đặc trưng.
2. Tính phép chiếu lên một vector hoặc không gian con, nhận biết phần dư trực giao.
3. Phân biệt các chuẩn phổ biến, khoảng cách sinh từ chuẩn và độ khác biệt cosine.
4. Chọn phép đo phù hợp với dữ liệu, tránh lỗi về tỷ lệ đặc trưng, vector không và chuẩn hóa.
5. Thực hiện các phép tính bằng PyTorch và liên hệ chúng với attention, hàm mất mát, metric learning.

## 1. Không gian đặc trưng là gì?

Giả sử một mẫu dữ liệu đầu vào là \(s\). Bộ trích xuất đặc trưng hoặc mạng nơ-ron \(f_\theta\) ánh xạ nó thành

\[
\mathbf{x}=f_\theta(s)=(x_1,x_2,\ldots,x_d)^\top\in\mathbb{R}^d.
\]

Mỗi tọa độ \(x_i\) là một thành phần đặc trưng. Các phép tính dưới đây trước hết xét vector thực trong không gian Euclid \(\mathbb{R}^d\). Muốn so sánh trực tiếp hai vector, chúng phải cùng số chiều và các tọa độ phải được diễn giải trong **cùng hệ biểu diễn**.

| Loại dữ liệu | Ví dụ về vector đặc trưng | Điều cần lưu ý khi đo khoảng cách |
|---|---|---|
| Ảnh | Pixel đã chuẩn hóa hoặc embedding của bộ mã hóa ảnh | Thay đổi độ sáng có thể làm đổi chuẩn vector dù nội dung vẫn tương tự. |
| Âm thanh | Đặc trưng phổ hoặc embedding âm thanh | Biên độ, nhiễu và độ lệch thời gian có thể chi phối khoảng cách. |
| Văn bản | Embedding câu hoặc token | Hướng của embedding thường hữu ích cho tìm kiếm ngữ nghĩa, nhưng còn phụ thuộc mô hình. |
| Chuỗi thời gian | Một cửa sổ \((x_t,\ldots,x_{t+d-1})\) hoặc vector ẩn | Hai mẫu bị lệch pha có thể xa nhau theo Euclid dù có dạng sóng giống nhau. |
| Đồ thị | Embedding nút hoặc toàn đồ thị | Khoảng cách trong embedding phản ánh điều mà mô hình đã học, không tự động bằng khoảng cách đường đi trên đồ thị. |

Điểm cốt lõi: **hình học không gian đặc trưng phụ thuộc cách tạo và chuẩn hóa biểu diễn**. Hai đối tượng “gần nhau” chỉ có ý nghĩa sau khi xác định phép biểu diễn và phép đo.

## 2. Tích vô hướng: mức độ thẳng hàng và độ lớn

Với \(\mathbf{x},\mathbf{y}\in\mathbb{R}^d\), tích vô hướng Euclid được định nghĩa là

\[
\boxed{\mathbf{x}^\top\mathbf{y}=\langle\mathbf{x},\mathbf{y}\rangle=\sum_{i=1}^{d}x_i y_i.}
\]

Nó trả về **một số thực**, không phải vector. Ba tính chất quan trọng là:

- **Đối xứng:** \(\mathbf{x}^\top\mathbf{y}=\mathbf{y}^\top\mathbf{x}\).
- **Tuyến tính theo mỗi đối số:** \((a\mathbf{x}+b\mathbf{z})^\top\mathbf{y}=a\mathbf{x}^\top\mathbf{y}+b\mathbf{z}^\top\mathbf{y}\).
- **Không âm trên chính nó:** \(\mathbf{x}^\top\mathbf{x}=\sum_i x_i^2\geq 0\), bằng \(0\) khi và chỉ khi \(\mathbf{x}=\mathbf{0}\).

### 2.1. Liên hệ với góc

Với hai vector khác không, gọi \(\varphi\in[0,\pi]\) là góc giữa chúng. Khi đó

\[
\mathbf{x}^\top\mathbf{y}=\|\mathbf{x}\|_2\,\|\mathbf{y}\|_2\cos\varphi,
\qquad
\cos\varphi=\frac{\mathbf{x}^\top\mathbf{y}}{\|\mathbf{x}\|_2\|\mathbf{y}\|_2}.
\]

Định nghĩa \(\|\cdot\|_2\) nằm ở mục 4; trước mắt có thể hiểu đó là độ dài Euclid. Dấu của tích vô hướng cho biết quan hệ hướng:

| Giá trị | Diễn giải hình học (khi cả hai vector khác không) |
|---|---|
| \(\mathbf{x}^\top\mathbf{y}>0\) | Góc nhọn, hai vector có thành phần cùng hướng. |
| \(\mathbf{x}^\top\mathbf{y}=0\) | Hai vector vuông góc (trực giao). |
| \(\mathbf{x}^\top\mathbf{y}<0\) | Góc tù, hai vector có thành phần ngược hướng. |

**Ví dụ.** Với \(\mathbf{x}=(3,4)\), \(\mathbf{y}=(4,0)\):

\[
\mathbf{x}^\top\mathbf{y}=3\cdot4+4\cdot0=12,
\quad \|\mathbf{x}\|_2=5,
\quad \|\mathbf{y}\|_2=4,
\]

\[
\cos\varphi=\frac{12}{5\cdot4}=0.6
\quad\Rightarrow\quad \varphi\approx53.13^\circ.
\]

Tích vô hướng **không thuần túy đo độ giống nhau về hướng**: nếu nhân \(\mathbf{x}\) với \(10\), tích vô hướng tăng gấp \(10\) dù hướng của vector giữ nguyên. Đó là lý do cần phân biệt tích vô hướng thô với cosine similarity.

### 2.2. Bất đẳng thức Cauchy–Schwarz

\[
|\mathbf{x}^\top\mathbf{y}|\leq\|\mathbf{x}\|_2\|\mathbf{y}\|_2.
\]

Bất đẳng thức này bảo đảm cosine nằm trong \([-1,1]\) trong toán học chính xác. Dấu bằng xảy ra khi hai vector phụ thuộc tuyến tính (hoặc có vector không). Trong tính toán số, sai số dấu phẩy động có thể làm giá trị cosine rất sát biên hơi vượt \(1\) hoặc \(-1\); có thể chặn về \([-1,1]\) trước khi lấy \(\arccos\).

## 3. Phép chiếu: giữ phần theo một hướng, tách phần dư

Cho \(\mathbf{u}\neq\mathbf{0}\). Ta muốn tìm vector nằm trên đường thẳng sinh bởi \(\mathbf{u}\) gần \(\mathbf{x}\) nhất. Mọi vector trên đường đó có dạng \(a\mathbf{u}\). Bài toán là

\[
a^*=\arg\min_{a\in\mathbb{R}}\|\mathbf{x}-a\mathbf{u}\|_2^2.
\]

Khai triển và lấy đạo hàm theo \(a\):

\[
g(a)=\mathbf{x}^\top\mathbf{x}-2a\mathbf{u}^\top\mathbf{x}+a^2\mathbf{u}^\top\mathbf{u},
\]

\[
g'(a)=-2\mathbf{u}^\top\mathbf{x}+2a\mathbf{u}^\top\mathbf{u}=0
\quad\Rightarrow\quad
a^*=\frac{\mathbf{x}^\top\mathbf{u}}{\mathbf{u}^\top\mathbf{u}}.
\]

Vì vậy, **phép chiếu trực giao** của \(\mathbf{x}\) lên hướng \(\mathbf{u}\) là

\[
\boxed{\operatorname{proj}_{\mathbf{u}}(\mathbf{x})
=\frac{\mathbf{x}^\top\mathbf{u}}{\mathbf{u}^\top\mathbf{u}}\mathbf{u}.}
\]

Nếu \(\mathbf{u}\) là vector đơn vị, tức \(\|\mathbf{u}\|_2=1\), công thức rút gọn thành \((\mathbf{x}^\top\mathbf{u})\mathbf{u}\). **Hệ số chiếu vô hướng** là \(a^*\); còn **thành phần vector được chiếu** là \(a^*\mathbf{u}\). Không nên nhầm hai đại lượng này.

Đặt \(\mathbf{p}=\operatorname{proj}_{\mathbf{u}}(\mathbf{x})\) và phần dư \(\mathbf{r}=\mathbf{x}-\mathbf{p}\). Khi đó

\[
\mathbf{x}=\mathbf{p}+\mathbf{r},
\qquad\mathbf{u}^\top\mathbf{r}=0,
\qquad\|\mathbf{x}\|_2^2=\|\mathbf{p}\|_2^2+\|\mathbf{r}\|_2^2.
\]

Đẳng thức cuối là định lý Pythagoras cho hai thành phần trực giao.

### 3.1. Ví dụ tính tay

Chọn \(\mathbf{x}=(3,4)\), \(\mathbf{u}=(1,1)\). Vì \(\mathbf{x}^\top\mathbf{u}=7\) và \(\mathbf{u}^\top\mathbf{u}=2\), ta có

\[
\mathbf{p}=\frac72(1,1)=(3.5,3.5),
\qquad
\mathbf{r}=(3,4)-(3.5,3.5)=(-0.5,0.5).
\]

Kiểm tra: \(\mathbf{u}^\top\mathbf{r}=-0.5+0.5=0\). Hơn nữa,

\[
\|\mathbf{p}\|_2^2=24.5,
\quad\|\mathbf{r}\|_2^2=0.5,
\quad\|\mathbf{x}\|_2^2=25.
\]

Phần dư \(\mathbf{r}\) thể hiện thông tin không nằm trên hướng \((1,1)\); độ dài \(\|\mathbf{r}\|_2=\sqrt{0.5}\) cũng chính là khoảng cách ngắn nhất từ \(\mathbf{x}\) đến đường thẳng này.

### 3.2. Chiếu lên một không gian con

Trong học máy, đôi khi ta cần giữ nhiều hướng cùng lúc. Nếu \(U\in\mathbb{R}^{d\times k}\) có các cột **trực chuẩn**, tức \(U^\top U=I_k\), phép chiếu lên không gian con sinh bởi các cột của \(U\) là

\[
\operatorname{proj}_{\operatorname{col}(U)}(\mathbf{x})=UU^\top\mathbf{x}.
\]

Nếu các cột của \(A\in\mathbb{R}^{d\times k}\) độc lập tuyến tính nhưng chưa trực chuẩn, biểu thức là

\[
\operatorname{proj}_{\operatorname{col}(A)}(\mathbf{x})
=A(A^\top A)^{-1}A^\top\mathbf{x}.
\]

Đây là công thức toán học khi \(A^\top A\) khả nghịch. Khi lập trình, nên dùng phân tích QR hoặc bộ giải bình phương tối thiểu thay cho việc tính ma trận nghịch đảo tường minh để tăng độ ổn định số. Ý tưởng giữ lại những phương quan trọng của dữ liệu là nền tảng của các phương pháp giảm chiều như PCA (sau khi đã chọn các hướng thành phần chính).

## 4. Chuẩn: đo độ lớn của vector

**Chuẩn** (norm) là hàm gán độ dài không âm cho vector. Nó thỏa ba điều kiện: \(\|\mathbf{x}\|=0\) chỉ khi \(\mathbf{x}=\mathbf{0}\); \(\|a\mathbf{x}\|=|a|\|\mathbf{x}\|\); và bất đẳng thức tam giác \(\|\mathbf{x}+\mathbf{y}\|\leq\|\mathbf{x}\|+\|\mathbf{y}\|\).

Với \(p\geq1\), họ chuẩn \(L_p\) trong không gian hữu hạn chiều là

\[
\|\mathbf{x}\|_p=\left(\sum_{i=1}^{d}|x_i|^p\right)^{1/p}.
\]

| Chuẩn | Công thức | Góc nhìn thực hành |
|---|---|---|
| \(L_1\) | \(\|\mathbf{x}\|_1=\sum_i|x_i|\) | Tổng độ lớn tuyệt đối các tọa độ; dùng trong regularization \(L_1\), sai số tuyệt đối. |
| \(L_2\) | \(\|\mathbf{x}\|_2=\sqrt{\sum_i x_i^2}=\sqrt{\mathbf{x}^\top\mathbf{x}}\) | Độ dài Euclid; phổ biến trong embedding, khoảng cách, gradient clipping. |
| \(L_\infty\) | \(\|\mathbf{x}\|_\infty=\max_i|x_i|\) | Độ lệch lớn nhất ở một tọa độ; hữu ích khi cần giới hạn sai khác tệ nhất. |

**Ví dụ.** Nếu \(\mathbf{v}=(3,-4)\) thì

\[
\|\mathbf{v}\|_1=7,\qquad
\|\mathbf{v}\|_2=5,\qquad
\|\mathbf{v}\|_\infty=4.
\]

Biểu thức \(\|\mathbf{x}\|_2^2=\sum_i x_i^2\) là **bình phương chuẩn L2**, rất hữu ích trong tối ưu hóa vì không chứa căn bậc hai. Nhưng nó không phải một chuẩn: \(\|a\mathbf{x}\|_2^2=a^2\|\mathbf{x}\|_2^2\), không thỏa tính thuần nhất bậc một của chuẩn.

### 4.1. Vector đơn vị và chuẩn hóa L2

Với \(\mathbf{x}\neq\mathbf{0}\), vector chuẩn hóa độ dài là

\[
\widehat{\mathbf{x}}=\frac{\mathbf{x}}{\|\mathbf{x}\|_2},
\qquad\|\widehat{\mathbf{x}}\|_2=1.
\]

Phép biến đổi này giữ **hướng** nhưng bỏ **độ lớn**. Ví dụ, \((3,4)\) thành \((0.6,0.8)\). Không được chia cho chuẩn của vector không; khi dùng tham số nhỏ \(\varepsilon\) để tránh chia cho 0 trong mã nguồn, cần hiểu rằng kết quả cho vector không chỉ là một quy ước tính toán, không mang hướng hình học hợp lệ.

Chuẩn hóa L2 của **mỗi mẫu** khác với chuẩn hóa thống kê của **mỗi đặc trưng** (trình bày ở mục 6). Hai phép biến đổi giải quyết hai vấn đề khác nhau.

## 5. Khoảng cách và độ tương đồng

Một chuẩn sinh ra khoảng cách bằng cách đo chuẩn của hiệu hai vector:

\[
\boxed{d_p(\mathbf{x},\mathbf{y})=\|\mathbf{x}-\mathbf{y}\|_p.}
\]

Khoảng cách theo chuẩn thỏa bốn tính chất: không âm; bằng 0 khi và chỉ khi hai vector bằng nhau; đối xứng; và bất đẳng thức tam giác. Hai ví dụ thường gặp:

\[
d_1(\mathbf{x},\mathbf{y})=\sum_i|x_i-y_i|
\quad\text{(Manhattan)},
\]

\[
d_2(\mathbf{x},\mathbf{y})=\sqrt{\sum_i(x_i-y_i)^2}
\quad\text{(Euclid)}.
\]

Khai triển bình phương khoảng cách Euclid:

\[
\boxed{\|\mathbf{x}-\mathbf{y}\|_2^2
=\|\mathbf{x}\|_2^2+\|\mathbf{y}\|_2^2-2\mathbf{x}^\top\mathbf{y}.}
\]

Đẳng thức này nối trực tiếp **chuẩn**, **tích vô hướng** và **khoảng cách**; nó thường được dùng để triển khai tính khoảng cách theo lô bằng phép nhân ma trận.

### 5.1. Cosine similarity

Với hai vector khác không, **độ tương đồng cosine** được định nghĩa là

\[
\operatorname{sim}_{\cos}(\mathbf{x},\mathbf{y})
=\frac{\mathbf{x}^\top\mathbf{y}}{\|\mathbf{x}\|_2\|\mathbf{y}\|_2}
=\widehat{\mathbf{x}}^\top\widehat{\mathbf{y}}.
\]

Giá trị thuộc \([-1,1]\): \(1\) nghĩa là cùng hướng, \(0\) nghĩa là vuông góc, \(-1\) nghĩa là ngược hướng. Một đại lượng thường được gọi là **cosine distance** là

\[
d_{\cos}(\mathbf{x},\mathbf{y})=1-\operatorname{sim}_{\cos}(\mathbf{x},\mathbf{y}).
\]

Tên gọi này dễ gây nhầm: \(1-\cos\varphi\) là **độ khác biệt dựa trên cosine**, nói chung **không phải metric** vì có thể vi phạm bất đẳng thức tam giác. Nếu cần metric trên các vector đơn vị, có thể dùng khoảng cách dây cung:

\[
\|\widehat{\mathbf{x}}-\widehat{\mathbf{y}}\|_2
=\sqrt{2\left(1-\operatorname{sim}_{\cos}(\mathbf{x},\mathbf{y})\right)}.
\]

Với các vector đã chuẩn hóa L2, tối đa cosine similarity tương đương tối thiểu khoảng cách Euclid; hai cách tạo **cùng thứ hạng** khi so sánh với một truy vấn cố định (trừ sai số số học hoặc quy tắc xử lý hòa).

**Ví dụ quan trọng.** Đặt \(\mathbf{a}=(1,0)\), \(\mathbf{b}=(2,0)\), \(\mathbf{c}=(0,1)\):

| Cặp vector | Khoảng cách Euclid | Cosine similarity |
|---|---:|---:|
| \(\mathbf{a},\mathbf{b}\) | \(1\) | \(1\) |
| \(\mathbf{a},\mathbf{c}\) | \(\sqrt{2}\) | \(0\) |
| \(\mathbf{b},\mathbf{c}\) | \(\sqrt{5}\) | \(0\) |

Hai vector \(\mathbf{a}\) và \(\mathbf{b}\) có độ lớn khác nhau nhưng hướng giống hệt. Nếu độ lớn mang thông tin, chẳng hạn mức năng lượng tín hiệu, khoảng cách Euclid có thể hữu ích. Nếu chỉ hướng biểu diễn ngữ nghĩa quan trọng, cosine có thể phù hợp hơn.

### 5.2. Chọn phép đo theo mục đích

| Nhu cầu | Điểm khởi đầu hợp lý | Lý do / giới hạn |
|---|---|---|
| So sánh vector đã cùng đơn vị và quy mô | Euclid \(L_2\) | Giữ được thông tin về độ lớn lẫn hướng. |
| Tìm kiếm embedding theo hướng | Cosine hoặc Euclid trên vector đơn vị | Giảm ảnh hưởng của độ dài vector; cần xác minh embedding được huấn luyện cho cách so sánh này. |
| Muốn đo tổng sai lệch tuyệt đối | Manhattan \(L_1\) | Cộng độ lệch theo từng tọa độ, không bình phương sai số lớn. |
| Quan tâm sai lệch lớn nhất ở bất kỳ chiều nào | \(L_\infty\) | Chi phối bởi tọa độ lệch nhiều nhất. |
| Các chiều có độ biến thiên/tương quan khác nhau | Khoảng cách có trọng số hoặc Mahalanobis | Cần ước lượng trọng số/hiệp phương sai tin cậy. |

Không có phép đo tốt nhất cho mọi mô hình. Cần kiểm tra trên tập đánh giá thực tế: độ chính xác phân loại, recall@k của truy xuất, hiệu quả clustering hoặc nhiệm vụ đang tối ưu.

## 6. Tỷ lệ đặc trưng, khoảng cách có trọng số và dữ liệu nhiều chiều

Hãy tưởng tượng vector \((\text{chiều cao tính bằng mét},\ \text{thu nhập tính bằng đồng})\). Nếu tính Euclid trực tiếp, tọa độ thu nhập có thể lấn át hoàn toàn tọa độ chiều cao chỉ vì thang đo. Tương tự, trên embedding, một số chiều có phân phối hoặc độ lớn khác biệt có thể chi phối kết quả nếu mô hình chưa xử lý chúng.

### 6.1. Chuẩn hóa thống kê theo chiều

Với đặc trưng thứ \(j\) có trung bình \(\mu_j\) và độ lệch chuẩn \(\sigma_j>0\) trên tập huấn luyện, có thể dùng

\[
z_j=\frac{x_j-\mu_j}{\sigma_j}.
\]

Cần dùng **cùng** \(\mu_j,\sigma_j\) của tập huấn luyện để biến đổi dữ liệu validation/test hoặc dữ liệu suy luận, tránh rò rỉ dữ liệu. Với chiều không biến thiên (\(\sigma_j=0\)), cần quy tắc xử lý riêng: bỏ chiều đó hoặc đặt thang đo an toàn có chủ đích. Chuẩn hóa theo từng chiều không tương đương chuẩn hóa L2 từng vector.

### 6.2. Khoảng cách có trọng số và Mahalanobis

Nếu các chiều quan trọng khác nhau, sử dụng ma trận \(M\) đối xứng xác định dương:

\[
\boxed{d_M(\mathbf{x},\mathbf{y})
=\sqrt{(\mathbf{x}-\mathbf{y})^\top M(\mathbf{x}-\mathbf{y})}.}
\]

Khi \(M=I\), công thức trở về Euclid. Khi \(M=\Sigma^{-1}\) với ma trận hiệp phương sai \(\Sigma\) khả nghịch, ta có khoảng cách Mahalanobis, tính đến độ phân tán và sự tương quan giữa các chiều. Nếu \(M\) chỉ bán xác định dương, hai vector khác nhau có thể có khoảng cách bằng \(0\), nên kết quả là **giả metric** trên toàn không gian.

Trong metric learning, ta có thể học ánh xạ tuyến tính \(W\) sao cho \(M=W^\top W\), bởi vì

\[
(\mathbf{x}-\mathbf{y})^\top W^\top W(\mathbf{x}-\mathbf{y})
=\|W\mathbf{x}-W\mathbf{y}\|_2^2.
\]

Với nhiều chiều, ước lượng \(\Sigma^{-1}\) có thể không ổn định hoặc không khả nghịch; khi ấy cần điều chuẩn, giảm chiều hoặc ước lượng hiệp phương sai phù hợp.

### 6.3. Hiệu ứng số chiều cao

Khi số chiều lớn, khoảng cách giữa các điểm có thể tập trung trong một dải hẹp tùy phân phối dữ liệu (một biểu hiện của *curse of dimensionality*). Việc “gần nhất” chưa chắc mang ý nghĩa ngữ nghĩa. Những bước nên kiểm tra gồm: phân phối chuẩn vector, phân phối khoảng cách giữa cặp cùng/khác nhãn, khả năng phân biệt láng giềng và chất lượng trên dữ liệu chưa thấy. Giảm chiều hoặc học embedding tốt hơn đôi khi quan trọng hơn đổi công thức khoảng cách.

## 7. Liên hệ trực tiếp với huấn luyện mạng nơ-ron

### 7.1. Gradient của tích vô hướng và bình phương khoảng cách

Các phép đo hình học trở thành hàm mất mát có thể vi phân. Với \(\mathbf{a}\) cố định:

\[
f(\mathbf{x})=\mathbf{a}^\top\mathbf{x}
\quad\Rightarrow\quad
\nabla_{\mathbf{x}}f=\mathbf{a}.
\]

Với mục tiêu \(\mathbf{t}\) cố định:

\[
L(\mathbf{x})=\frac12\|\mathbf{x}-\mathbf{t}\|_2^2
\quad\Rightarrow\quad
\nabla_{\mathbf{x}}L=\mathbf{x}-\mathbf{t}.
\]

Nếu bỏ hệ số \(1/2\), gradient trở thành \(2(\mathbf{x}-\mathbf{t})\). Đây là lý do bình phương khoảng cách Euclid được dùng rộng rãi trong lỗi tái tạo và hồi quy: gradient có dạng đơn giản. Cần lưu ý rằng **bình phương** sai số làm tăng ảnh hưởng của phần dư lớn hơn so với sai số tuyệt đối; lựa chọn loss nên phù hợp với nhiễu và mục tiêu.

Chuẩn của gradient cũng có thể được dùng trong *gradient clipping*: nếu \(\|\mathbf{g}\|_2>c\), ta thay \(\mathbf{g}\) bằng \(c\mathbf{g}/\|\mathbf{g}\|_2\). Cách này giới hạn độ lớn gradient ở \(c\), tránh bước cập nhật quá lớn trong một số quá trình huấn luyện.

### 7.2. Attention sử dụng tích vô hướng

Trong scaled dot-product attention, các vector truy vấn \(\mathbf{q}\) và khóa \(\mathbf{k}\) được chấm điểm bằng

\[
\operatorname{score}(\mathbf{q},\mathbf{k})
=\frac{\mathbf{q}^\top\mathbf{k}}{\sqrt{d_k}}.
\]

Với các ma trận \(Q,K,V\), cơ chế attention tiêu chuẩn là

\[
\operatorname{Attention}(Q,K,V)
=\operatorname{softmax}\left(\frac{QK^\top}{\sqrt{d_k}}\right)V.
\]

Ở đây \(d_k\) là số chiều của khóa/truy vấn. Hệ số \(1/\sqrt{d_k}\) giúp kiểm soát thang điểm số trong những giả định phổ biến về độ phân tán của các phần tử, hỗ trợ độ ổn định của softmax. Attention này dùng **tích vô hướng đã chia tỷ lệ**, không mặc nhiên là cosine similarity vì \(Q\) và \(K\) không bắt buộc là vector đơn vị.

### 7.3. Metric learning và embedding

Một cách huấn luyện embedding là yêu cầu mẫu neo \(\mathbf{a}\) gần mẫu cùng lớp \(\mathbf{p}\) hơn mẫu khác lớp \(\mathbf{n}\) với biên \(m>0\):

\[
L_{\mathrm{triplet}}=
\max\left(0,\ d(\mathbf{a},\mathbf{p})-d(\mathbf{a},\mathbf{n})+m\right).
\]

Khoảng cách \(d\) có thể là Euclid hoặc một phép đo được thiết kế cho embedding. Sự hữu ích của vector học được phụ thuộc cách lấy cặp/triplet, chuẩn hóa, hàm mất mát và đánh giá trên bài toán cuối, chứ không chỉ phụ thuộc công thức khoảng cách.

## 8. Thực hành PyTorch

Đoạn mã sau hiện thực trực tiếp ví dụ phép chiếu ở mục 3. Có thể chạy trong môi trường đã cài `torch`:

```python
import torch
import torch.nn.functional as F

x = torch.tensor([3.0, 4.0])
u = torch.tensor([1.0, 1.0])

dot = torch.dot(x, u)                       # 7.0
projection = (dot / torch.dot(u, u)) * u    # [3.5, 3.5]
residual = x - projection                  # [-0.5, 0.5]

norm_l1 = torch.linalg.vector_norm(x, ord=1)  # 7.0
norm_l2 = torch.linalg.vector_norm(x, ord=2)  # 5.0
cosine = F.cosine_similarity(x, u, dim=0)     # ~0.989949

assert torch.allclose(projection, torch.tensor([3.5, 3.5]))
assert torch.allclose(torch.dot(residual, u), torch.tensor(0.0))
assert torch.allclose(norm_l2, torch.tensor(5.0))
```

Khi so sánh một truy vấn với nhiều vector, hãy tính theo lô thay vì dùng vòng lặp Python cho từng dòng:

```python
import torch
import torch.nn.functional as F

# Mỗi dòng là một embedding có 2 chiều.
database = torch.tensor([[1.0, 0.0],
                         [0.0, 1.0],
                         [1.0, 1.0]])
query = torch.tensor([2.0, 0.0])

euclidean = torch.linalg.vector_norm(database - query, ord=2, dim=1)
cosine = F.cosine_similarity(database, query.unsqueeze(0), dim=1)

# euclidean = [1, sqrt(5), sqrt(2)]
# cosine    = [1, 0, 1/sqrt(2)]
nearest_by_euclidean = torch.argmin(euclidean).item()  # 0
nearest_by_cosine = torch.argmax(cosine).item()        # 0
```

Trong ứng dụng thực tế, hãy kiểm tra `shape`, `dtype`, `device` và chiều `dim` trước khi tính. Với cosine, thư viện thường có tham số `eps` tránh chia cho 0, nhưng vector không vẫn không có hướng hình học xác định. Với tập vector lớn, nếu tất cả đã được chuẩn hóa L2, phép nhân ma trận \(X\widehat{\mathbf{q}}\) (khi từng hàng của \(X\) là vector đơn vị) tạo các điểm cosine cho truy vấn một cách hiệu quả.

## 9. Những lỗi thường gặp

| Nhầm lẫn | Cách kiểm tra và sửa |
|---|---|
| Dùng tích vô hướng lớn để kết luận hai đối tượng giống nhau | Kiểm tra độ dài vector; dùng cosine nếu muốn so sánh hướng. |
| Dùng công thức chiếu \((\mathbf{x}^\top\mathbf{u})\mathbf{u}\) với \(\mathbf{u}\) chưa chuẩn hóa | Chia cho \(\mathbf{u}^\top\mathbf{u}\), hoặc chuẩn hóa \(\mathbf{u}\) trước. |
| Gọi \(\|\mathbf{x}\|_2^2\) là chuẩn L2 | Phân biệt chuẩn \(\sqrt{\sum x_i^2}\) và bình phương chuẩn \(\sum x_i^2\). |
| Coi \(1-\)cosine là metric Euclid | Chỉ coi đó là độ khác biệt cosine; không giả định bất đẳng thức tam giác. |
| Tính cosine với vector không | Phát hiện và xử lý vector không theo quy tắc bài toán. |
| So sánh trực tiếp các chiều khác đơn vị hoặc khác thang | Chuẩn hóa đúng theo dữ liệu huấn luyện hoặc chọn metric phù hợp. |
| So sánh embedding đến từ hai mô hình/hệ tọa độ khác nhau | Cần căn chỉnh hoặc dùng chung bộ mã hóa trước khi tính khoảng cách. |
| Dùng khoảng cách Euclid trên chuỗi thời gian lệch pha | Xem xét căn chỉnh theo thời gian hoặc phương pháp như dynamic time warping khi phù hợp. |

## 10. Tự luyện tập và đối chiếu

**Bài 1 — Tích vô hướng và trực giao.** Cho \(\mathbf{a}=(2,-1,2)\), \(\mathbf{b}=(1,2,0)\). Tính \(\mathbf{a}^\top\mathbf{b}\), \(\|\mathbf{a}\|_2\), \(\|\mathbf{b}\|_2\); xác định góc giữa chúng.

**Bài 2 — Phép chiếu.** Cho \(\mathbf{x}=(4,2)\), \(\mathbf{u}=(1,1)\). Tính hệ số chiếu \(a^*\), vector chiếu, phần dư và khoảng cách từ \(\mathbf{x}\) tới đường thẳng sinh bởi \(\mathbf{u}\).

**Bài 3 — Độ dài hay hướng?** Hai embedding \(\mathbf{x}=(1,0)\), \(\mathbf{y}=(5,0)\) có khoảng cách Euclid và cosine similarity là bao nhiêu? Nếu biên độ của tín hiệu là đặc trưng quan trọng, có nên chỉ dùng cosine để so sánh không?

**Bài 4 — Chọn metric.** Một mô hình tạo embedding câu để truy xuất văn bản và một mô hình đo mức chênh lệch công suất tín hiệu âm thanh. Với mỗi trường hợp, đề xuất một phép đo ban đầu, cho biết phải kiểm thử giả định nào trước khi quyết định.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. \(\mathbf{a}^\top\mathbf{b}=2-2+0=0\); \(\|\mathbf{a}\|_2=3\), \(\|\mathbf{b}\|_2=\sqrt5\). Hai vector khác không và trực giao, góc \(90^\circ\).
2. \(a^*=(4+2)/(1+1)=3\); vector chiếu \((3,3)\); phần dư \((1,-1)\); khoảng cách \(\sqrt2\).
3. \(d_2(\mathbf{x},\mathbf{y})=4\), cosine similarity \(=1\). Cosine không thể hiện độ chênh biên độ, nên chỉ dùng cosine sẽ bỏ mất thông tin cần thiết.
4. Với embedding câu, thử cosine hoặc Euclid sau chuẩn hóa L2 và đo recall@k trên truy vấn thực; với công suất tín hiệu, thử khoảng cách Euclid trên đặc trưng cùng thang đo và kiểm tra khả năng giữ thông tin biên độ, nhiễu cùng tính ổn định của đặc trưng.

</details>

## Ghi nhớ khi áp dụng

- **Tích vô hướng** kết hợp hướng và độ lớn: \(\mathbf{x}^\top\mathbf{y}=\|\mathbf{x}\|_2\|\mathbf{y}\|_2\cos\varphi\).
- **Phép chiếu** tìm thành phần gần nhất trên một hướng hoặc không gian con; phần dư vuông góc với không gian chiếu.
- **Chuẩn** đo độ lớn một vector; **khoảng cách** đo độ lớn của hiệu hai vector.
- **Cosine similarity** đo hướng tương đối và chỉ xác định theo công thức hình học khi cả hai vector khác không.
- **Chất lượng không gian đặc trưng** và mục tiêu huấn luyện quyết định một phép đo có ý nghĩa hay không; kiểm chứng bằng dữ liệu và metric đánh giá của chính bài toán.
