# Chuẩn, khoảng cách, độ tương tự và ảnh hưởng đến thuật toán

## Mục tiêu học tập

Sau bài học trong chương **Toán học nền tảng**, bạn có thể:

1. Biểu diễn một đối tượng thành vectơ đặc trưng và giải thích sự khác nhau giữa **chuẩn**, **khoảng cách** và **độ tương tự**.
2. Tính và diễn giải chuẩn $L1$, $L2$, $L∞$, khoảng cách Euclid, Manhattan, cosine similarity và một số phép đo dành cho dữ liệu rời rạc.
3. Giải thích vì sao lựa chọn thước đo, đơn vị, cách chuẩn hóa và trọng số đặc trưng có thể thay đổi kết quả của các thuật toán học máy.
4. Nhận diện các giả định và giới hạn khi dùng những phép đo này cho tìm kiếm láng giềng, phân cụm, phân loại, phát hiện bất thường và hệ gợi ý.
5. Thiết kế một phép so sánh có căn cứ giữa các lựa chọn, đánh giá bằng dữ liệu độc lập và tránh rò rỉ trong tiền xử lý.

Trong module **AI_MACHINE_LEARNING**, mục tiêu là chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, sau đó chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh các mô hình học máy cổ điển. Chuẩn và khoảng cách là những công cụ toán học xuất hiện ở gần như toàn bộ chuỗi hoạt động này: xác định hai đối tượng có «gần nhau» không, đo sai lệch dự báo, tìm điểm bất thường, hoặc hạn chế độ lớn của hệ số mô hình.

**Ý chính:** Thuật toán chỉ nhìn thấy các con số và phép đo ta cung cấp. Nếu phép đo không phản ánh đúng ý nghĩa của bài toán, một mô hình được cài đặt chính xác vẫn có thể đưa ra kết quả không hữu ích.

## 1. Từ đối tượng thực tế đến không gian đặc trưng

Giả sử cần gợi ý khách hàng có hồ sơ tương tự nhau. Hai đặc trưng số có thể là:

- Tuổi (năm).
- Thu nhập hàng tháng (triệu đồng).

Mỗi khách hàng được biểu diễn thành một vectơ:

\[
\mathbf{x}=(x_1,x_2)\in\mathbb{R}^2.
\]

Chẳng hạn $A=(32,30)$ biểu thị người 32 tuổi, thu nhập 30 triệu đồng/tháng. Khi có $d$ đặc trưng số, vectơ nằm trong $\mathbb{R}^d$:

\[
\mathbf{x}=(x_1,x_2,\ldots,x_d).
\]

Một đặc trưng không nhất thiết phải là số đo liên tục. Dữ liệu còn có thể chứa loại sản phẩm, tập kỹ năng, câu văn, nhãn danh mục hoặc chuỗi sự kiện. Trước khi chọn khoảng cách, phải trả lời:

- **Đối tượng được so sánh là gì?** Hai khách hàng, hai văn bản, hai hình ảnh hay hai bản ghi thời gian?
- **Những chiều nào có ý nghĩa?** Có chiều nào chỉ là mã định danh nhưng lại bị coi là con số không?
- **Đơn vị và quy mô của các chiều có so sánh trực tiếp được không?** Một chênh lệch 1 tuổi không có cùng ý nghĩa với 1 đồng thu nhập.
- **«Giống nhau» phục vụ quyết định gì?** Giống về hướng sở thích, quy mô tiêu thụ, thời điểm xuất hiện hay mức độ rủi ro?

Không có định nghĩa «gần» đúng cho mọi mục đích. Ví dụ hai khách hàng có tỷ lệ chi tiêu giữa các nhóm sản phẩm giống nhau nhưng tổng tiền chi rất khác sẽ gần nhau theo **hướng vectơ**, song có thể cách xa nhau theo **khoảng cách Euclid**.

## 2. Chuẩn (norm): đo độ lớn của một vectơ

Một **chuẩn** là hàm $\lVert\mathbf{x}\rVert$ gán độ lớn không âm cho vectơ và thỏa ba tính chất:

1. **Xác định dương:** $\lVert\mathbf{x}\rVert\ge 0$, và bằng 0 khi và chỉ khi $\mathbf{x}=\mathbf{0}$.
2. **Đồng nhất theo phép nhân vô hướng:** $\lVert a\mathbf{x}\rVert=|a|\lVert\mathbf{x}\rVert$ với mọi số thực $a$.
3. **Bất đẳng thức tam giác:** $\lVert\mathbf{x}+\mathbf{y}\rVert\le\lVert\mathbf{x}\rVert+\lVert\mathbf{y}\rVert$.

Với $\mathbf{x}=(x_1,\ldots,x_d)$, họ chuẩn $L_p$ được định nghĩa cho $p\ge1$:

\[
\lVert\mathbf{x}\rVert_p=
\left(\sum_{j=1}^{d}|x_j|^p\right)^{1/p}.
\]

Ba chuẩn thường gặp:

| Chuẩn | Công thức | Cách hiểu trực quan |
| --- | --- | --- |
| **$L_1$** | $\lVert\mathbf{x}\rVert_1=\sum_j|x_j|$ | Tổng các độ lớn theo từng chiều. |
| **$L_2$** (Euclid) | $\lVert\mathbf{x}\rVert_2=\sqrt{\sum_jx_j^2}$ | Độ dài vectơ trong hình học Euclid. |
| **$L_\infty$** | $\lVert\mathbf{x}\rVert_\infty=\max_j|x_j|$ | Thành phần có trị tuyệt đối lớn nhất. |

Ví dụ $\mathbf{x}=(3,-4)$:

\[
\lVert\mathbf{x}\rVert_1=|3|+|-4|=7,\quad
\lVert\mathbf{x}\rVert_2=\sqrt{3^2+(-4)^2}=5,\quad
\lVert\mathbf{x}\rVert_\infty=4.
\]

Các chuẩn phản ánh những quan niệm khác nhau về «độ lớn». Chuẩn $L_2$ bình phương từng thành phần trước khi cộng nên nhạy hơn với thành phần lớn so với $L_1$. Chuẩn $L_\infty$ chỉ nhìn vào độ lệch lớn nhất.

**Lưu ý toán học:** Biểu thức $(\sum_j|x_j|^p)^{1/p}$ khi $0<p<1$ không phải là chuẩn: bất đẳng thức tam giác nói chung không còn đúng. Việc một thư viện cho phép tính giá trị $p<1$ không khiến nó tự động trở thành khoảng cách hợp lệ cho mọi thuật toán đòi hỏi metric.

### Chuẩn và chính quy hóa mô hình

Chuẩn không chỉ dùng để so sánh dữ liệu. Trong huấn luyện, ta có thể phạt độ lớn hệ số mô hình $\boldsymbol{\theta}$:

\[
J(\boldsymbol{\theta})
=\text{Loss}(\boldsymbol{\theta})
+\lambda\lVert\boldsymbol{\theta}\rVert_1
\quad\text{(phạt L1)},
\]

hoặc

\[
J(\boldsymbol{\theta})
=\text{Loss}(\boldsymbol{\theta})
+\lambda\lVert\boldsymbol{\theta}\rVert_2^2
\quad\text{(phạt bình phương L2)}.
\]

Trong nhiều bài toán tối ưu, phạt $L_1$ khuyến khích một số hệ số bằng 0, giúp tạo mô hình thưa; phạt bình phương $L_2$ thường làm các hệ số co nhỏ một cách trơn hơn. Đây là xu hướng, không phải bảo đảm trong mọi dữ liệu và mọi giá trị $\lambda$.

**Phân biệt:** «Chính quy hóa L2» trong nhiều tài liệu chỉ biểu thức **bình phương** chuẩn $\lVert\boldsymbol{\theta}\rVert_2^2$, không phải bản thân chuẩn $\lVert\boldsymbol{\theta}\rVert_2$. Hai biểu thức có hình dạng và đạo hàm khác nhau.

## 3. Khoảng cách (distance): đo độ xa giữa hai đối tượng

Với hai vectơ cùng số chiều, một khoảng cách thường được xây dựng từ chuẩn:

\[
d_p(\mathbf{x},\mathbf{y})
=\lVert\mathbf{x}-\mathbf{y}\rVert_p.
\]

Một **metric** đúng nghĩa cần thỏa:

- **Không âm và nhận diện:** $d(\mathbf{x},\mathbf{y})\ge0$; bằng 0 khi và chỉ khi $\mathbf{x}=\mathbf{y}$.
- **Đối xứng:** $d(\mathbf{x},\mathbf{y})=d(\mathbf{y},\mathbf{x})$.
- **Bất đẳng thức tam giác:** $d(\mathbf{x},\mathbf{z})\le d(\mathbf{x},\mathbf{y})+d(\mathbf{y},\mathbf{z})$.

Tính chất tam giác giúp giới hạn độ xa và hỗ trợ một số cấu trúc tìm kiếm láng giềng. Tuy nhiên không phải hàm «điểm khác biệt» nào cũng là metric.

### 3.1. Euclid, Manhattan và Chebyshev

| Khoảng cách | Công thức | Khi nào đáng cân nhắc? |
| --- | --- | --- |
| **Euclid ($L_2$)** | $d_2(\mathbf{x},\mathbf{y})=\sqrt{\sum_j(x_j-y_j)^2}$ | Đặc trưng số có quy mô thích hợp, hình học theo khoảng cách thẳng. |
| **Manhattan ($L_1$)** | $d_1(\mathbf{x},\mathbf{y})=\sum_j|x_j-y_j|$ | Muốn cộng các sai lệch theo từng chiều, hoặc cần ít nhấn mạnh sai lệch cực lớn hơn $L_2$. |
| **Chebyshev ($L_\infty$)** | $d_\infty(\mathbf{x},\mathbf{y})=\max_j|x_j-y_j|$ | Độ lệch lớn nhất ở bất kỳ chiều nào là điều đáng quan tâm. |

Ví dụ truy vấn $Q=(0,0)$, hai ứng viên $A=(3,0)$ và $B=(2,2)$:

| Thước đo từ $Q$ | Đến $A$ | Đến $B$ | Gần hơn |
| --- | ---: | ---: | --- |
| Manhattan | $3$ | $4$ | $A$ |
| Euclid | $3$ | $\sqrt8\approx2{,}828$ | $B$ |
| Chebyshev | $3$ | $2$ | $B$ |

**Cùng dữ liệu, đổi khoảng cách thì láng giềng gần nhất có thể đổi.** Kết quả này không phải lỗi của thuật toán: đó là hệ quả của việc định nghĩa lại sự gần nhau.

### 3.2. Khoảng cách Euclid bình phương

Một số thuật toán dùng:

\[
d^2(\mathbf{x},\mathbf{y})=\sum_j(x_j-y_j)^2.
\]

Vì phép bình phương tăng theo $d_2\ge0$, **xếp hạng** các ứng viên theo $d_2$ và $d_2^2$ là như nhau. Nhưng giá trị và ngưỡng không giống nhau; khi dùng hàm mất mát, bình phương làm sai lệch lớn bị phạt mạnh hơn.

Khoảng cách Euclid **bình phương không phải metric** nói chung: trên đường thẳng, với các điểm $0,1,2$ ta có $d^2(0,2)=4>1+1=d^2(0,1)+d^2(1,2)$, vi phạm bất đẳng thức tam giác. Dù vậy nó vẫn là thước đo mục tiêu hợp lý cho các phương pháp như K-means.

### 3.3. Khoảng cách có trọng số

Không phải đặc trưng nào cũng quan trọng như nhau. Có thể dùng:

\[
d_w(\mathbf{x},\mathbf{y})
=\sqrt{\sum_{j=1}^{d}w_j(x_j-y_j)^2},\qquad w_j>0.
\]

Trọng số có thể xuất phát từ kiến thức nghiệp vụ hoặc được lựa chọn qua tập validation. Trọng số lớn làm chênh lệch ở chiều đó ảnh hưởng mạnh hơn. Nếu cho phép $w_j=0$, hai điểm khác nhau chỉ ở chiều bị bỏ qua có thể nhận khoảng cách 0; khi ấy hàm chỉ còn là **giả metric** trên không gian đặc trưng gốc.

Đừng chọn trọng số dựa trên kết quả của tập test cuối cùng. Việc điều chỉnh trọng số cũng là một bước lựa chọn mô hình.

### 3.4. Khoảng cách Mahalanobis và tương quan đặc trưng

Khi các đặc trưng tương quan hoặc có thang đo khác nhau, khoảng cách Mahalanobis có thể hữu ích:

\[
d_M(\mathbf{x},\mathbf{y})
=\sqrt{(\mathbf{x}-\mathbf{y})^\top
\Sigma^{-1}(\mathbf{x}-\mathbf{y})},
\]

trong đó $\Sigma$ là ma trận hiệp phương sai **xác định dương** được ước lượng phù hợp, nên khả nghịch. Khác với Euclid, thước đo này xét cả phương sai và tương quan giữa các chiều.

Ví dụ chiều cao và cân nặng thường có liên hệ. Một sự kết hợp bất thường của hai giá trị có thể quan trọng hơn tổng chênh lệch thô ở từng chiều.

Đổi lại, ước lượng $\Sigma$ cần đủ mẫu. Khi nhiều chiều hoặc các đặc trưng phụ thuộc tuyến tính, ma trận có thể suy biến hoặc kém ổn định; cần cân nhắc giảm chiều, ước lượng hiệp phương sai có điều chuẩn hoặc cách đo đơn giản hơn. Ma trận phải được học từ **dữ liệu huấn luyện**, không sử dụng thông tin test.

## 4. Độ tương tự (similarity): đo mức giống nhau

Khoảng cách thường **càng nhỏ càng gần**; độ tương tự thường **càng lớn càng giống**. Hai khái niệm liên quan nhưng không luôn biến đổi qua lại bằng một công thức duy nhất.

### 4.1. Tích vô hướng và cosine similarity

Tích vô hướng:

\[
\mathbf{x}^{\top}\mathbf{y}=\sum_j x_jy_j.
\]

Giá trị này phụ thuộc đồng thời vào **hướng** và **độ dài** vectơ. Khi hai vectơ được chuẩn hóa để mỗi vectơ có chuẩn $L_2$ bằng 1, tích vô hướng của chúng bằng cosine similarity.

Với hai vectơ **khác vectơ không**:

\[
\operatorname{cosim}(\mathbf{x},\mathbf{y})
=\frac{\mathbf{x}^{\top}\mathbf{y}}
{\lVert\mathbf{x}\rVert_2\lVert\mathbf{y}\rVert_2}.
\]

Khi các thành phần là số thực, giá trị cosine similarity thuộc $[-1,1]$:

- Gần **1**: cùng hướng.
- Gần **0**: vuông góc, theo cách biểu diễn hiện tại.
- Gần **-1**: ngược hướng.

**Cosine similarity không xác định nếu một vectơ có chuẩn bằng 0.** Hệ thống cần có quy tắc xử lý, chẳng hạn loại bỏ biểu diễn vô nghĩa hoặc dùng cách dự phòng thích hợp; không mặc nhiên phép chia cho 0 có kết quả hợp lệ.

Ví dụ:

\[
Q=(1,2),\quad A=(2,4),\quad B=(2,1).
\]

Ta có:

\[
\operatorname{cosim}(Q,A)=1,\qquad
\operatorname{cosim}(Q,B)=\frac4{5}=0{,}8.
\]

Theo cosine, $A$ tương tự $Q$ hơn vì cùng hướng. Nhưng theo Euclid:

\[
d_2(Q,A)=\sqrt5\approx2{,}236,\qquad
d_2(Q,B)=\sqrt2\approx1{,}414.
\]

Theo Euclid, **$B$ gần hơn $Q$**. Nếu hướng đại diện cho tỷ lệ sở thích, cosine có thể phù hợp; nếu độ lớn tuyệt đối của các hành vi quan trọng, Euclid hoặc một phép đo kết hợp có thể đúng hơn.

#### Cosine distance có phải metric?

Người ta hay định nghĩa độ khác biệt cosine là:

\[
\delta_{\cos}(\mathbf{x},\mathbf{y})
=1-\operatorname{cosim}(\mathbf{x},\mathbf{y}).
\]

Giá trị này hữu ích để **xếp hạng**, nhưng nhìn chung **không phải metric**: nó có thể vi phạm bất đẳng thức tam giác; ngoài ra hai vectơ khác nhau cùng hướng cũng cho giá trị 0.

Nếu cần metric trên **các hướng** của vectơ khác 0, có thể dùng **khoảng cách góc** $\arccos(\operatorname{cosim}(\mathbf{x},\mathbf{y}))$, với mỗi hướng được xem là một điểm trên mặt cầu đơn vị. Khi đã chuẩn hóa $L_2$, ta cũng có:

\[
\lVert\hat{\mathbf{x}}-\hat{\mathbf{y}}\rVert_2^2
=2(1-\operatorname{cosim}(\mathbf{x},\mathbf{y})),
\]

với $\hat{\mathbf{x}}=\mathbf{x}/\lVert\mathbf{x}\rVert_2$ và tương tự cho $\hat{\mathbf{y}}$. Vì vậy **xếp hạng** theo cosine và khoảng cách Euclid giữa các vectơ đã chuẩn hóa $L_2$ là tương đương, ngoại trừ khác biệt về cách xử lý hòa điểm và sai số tính toán.

### 4.2. Tương quan khác cosine trên dữ liệu gốc

Hệ số tương quan Pearson giữa hai dãy số có thể hiểu là cosine giữa **hai vectơ đã trừ trung bình của chính mỗi vectơ**. Vì có bước trừ trung bình, tương quan không giống cosine tính trực tiếp trên các giá trị gốc. Nó đo sự biến thiên cùng nhau, không đo mức độ gần của hai số liệu theo đơn vị gốc.

Với vectơ hằng, độ lệch chuẩn bằng 0 nên tương quan Pearson không xác định. Cần biết liệu trung bình và phương sai đang được tính theo chiều nào, cho từng đối tượng hay cho từng đặc trưng; hai cách có ý nghĩa hoàn toàn khác nhau.

### 4.3. Tập hợp, nhị phân và danh mục

Không phải mọi dữ liệu đều phù hợp với khoảng cách Euclid.

| Kiểu dữ liệu | Phép đo thường gặp | Ý nghĩa và giới hạn |
| --- | --- | --- |
| **Hai tập hợp** (từ khóa, sở thích) | $J(A,B)=\frac{|A\cap B|}{|A\cup B|}$ (Jaccard similarity) | Tỷ lệ phần giao trên phần hợp; không xét thứ tự và số lần lặp. |
| **Hai tập hợp** | $d_J(A,B)=1-J(A,B)$ (Jaccard distance) | Là metric trên các tập hợp, nếu định nghĩa trường hợp hai tập rỗng một cách nhất quán. |
| **Hai chuỗi/vectơ cùng độ dài thuộc tập ký hiệu rời rạc** | Hamming distance: số vị trí khác nhau | Có ý nghĩa khi mỗi vị trí tương ứng đúng cùng một thuộc tính. |
| **Các chuỗi có thể khác độ dài** | Edit/Levenshtein distance: số phép chèn, xóa, thay thế tối thiểu | Phù hợp so chuỗi ký tự, nhưng chi phí thao tác và ý nghĩa thứ tự phải phù hợp bài toán. |
| **Dữ liệu số và danh mục hỗn hợp** | Đo theo từng nhóm thuộc tính và kết hợp có trọng số; ví dụ Gower dissimilarity | Cần quyết định cách xử lý giá trị trống, thuộc tính liên tục và mức độ quan trọng của từng trường. |

Ví dụ tập kỹ năng:

\[
A=\{\text{Python, SQL, ML}\},\qquad
B=\{\text{Python, SQL, Cloud}\}.
\]

$|A\cap B|=2$, $|A\cup B|=4$, nên $J(A,B)=2/4=0{,}5$ và $d_J(A,B)=0{,}5$.

Với hai tập rỗng, công thức có mẫu số 0. Một quy ước phổ biến là coi hai tập rỗng hoàn toàn giống nhau ($J(\varnothing,\varnothing)=1$, $d_J=0$); phải xác định quy ước này trong hệ thống trước khi so sánh.

**Sai lầm cần tránh:** Mã hóa «miền Bắc = 1, miền Trung = 2, miền Nam = 3», rồi dùng Euclid sẽ gán «Bắc gần Trung hơn Nam» chỉ vì mã số. Nếu mã là nhãn danh mục không có thứ bậc có ý nghĩa, cần sử dụng biểu diễn và phép đo phù hợp, chẳng hạn one-hot với cân nhắc trọng số.

## 5. Đơn vị, chuẩn hóa và tỷ lệ có thể đảo ngược kết quả

Xét bài toán tìm khách hàng tương tự. Một khách hàng truy vấn và hai ứng viên có hồ sơ:

| Đối tượng | Tuổi (năm) | Thu nhập (triệu đồng/tháng) |
| --- | ---: | ---: |
| $Q$ (truy vấn) | 30 | 20 |
| $A$ | 32 | 30 |
| $B$ | 40 | 21 |

Nếu ghép trực tiếp tuổi và thu nhập tính bằng **triệu đồng**:

\[
d_2(Q,A)=\sqrt{(32-30)^2+(30-20)^2}
=\sqrt{104}\approx10{,}198,
\]

\[
d_2(Q,B)=\sqrt{(40-30)^2+(21-20)^2}
=\sqrt{101}\approx10{,}050.
\]

**$B$ được chọn**, dù lớn hơn 10 tuổi, vì cách cộng hai trục khi chưa xác định mức quan trọng đã khiến chênh lệch thu nhập tác động mạnh đến kết quả.

Giả sử trên **tập train** có thống kê:

- Tuổi: trung bình 30 năm, độ lệch chuẩn 10 năm.
- Thu nhập: trung bình 20 triệu đồng/tháng, độ lệch chuẩn 20 triệu đồng/tháng.

Chuẩn hóa z-score từng đặc trưng:

\[
z_j=\frac{x_j-\mu_j}{\sigma_j}
\]

cho ta:

\[
Q'=(0,0),\qquad A'=(0{,}2,0{,}5),\qquad
B'=(1,0{,}05).
\]

Khoảng cách mới:

\[
d_2(Q',A')=\sqrt{0{,}2^2+0{,}5^2}
=\sqrt{0{,}29}\approx0{,}539,
\]

\[
d_2(Q',B')=\sqrt{1^2+0{,}05^2}
=\sqrt{1{,}0025}\approx1{,}001.
\]

Bây giờ **$A$ gần hơn**. Kết quả không chứng minh chuẩn hóa z-score «đúng» tuyệt đối: nó chỉ cho thấy ta đã thay đổi ý nghĩa khoảng cách thành **chênh lệch tính theo độ lệch chuẩn của từng đặc trưng trong tập train**. Cách lựa chọn phải dựa trên mục đích gợi ý, không chỉ dựa vào việc một phép đo tạo ra kết quả nhìn có vẻ hợp lý.

Nếu thu nhập được ghi bằng **đồng** thay vì triệu đồng, số khoảng cách thô còn bị chi phối mạnh hơn bởi thu nhập. Không nên dùng các cột đơn vị khác nhau mà không kiểm tra.

### Các cách chuẩn hóa thường gặp

| Phương pháp | Công thức/ý tưởng | Lưu ý |
| --- | --- | --- |
| **Standardization (z-score)** | $(x-\mu)/\sigma$ theo từng đặc trưng | Nhạy với ngoại lệ; nếu $\sigma=0$ cần xử lý đặc trưng hằng. |
| **Min-max scaling** | $(x-\min)/(\max-\min)$ theo từng đặc trưng | Ngoại lệ có thể nén phần lớn dữ liệu; giá trị test có thể vượt $[0,1]$. |
| **Robust scaling** | Trừ trung vị, chia khoảng tứ phân vị (IQR) | Giảm ảnh hưởng của ngoại lệ; IQR bằng 0 cần xử lý. |
| **Chuẩn hóa từng vectơ bằng $L_2$** | $\hat{\mathbf{x}}=\mathbf{x}/\lVert\mathbf{x}\rVert_2$ | Giữ hướng, bỏ độ lớn; không xác định với vectơ không. |
| **Gán trọng số đặc trưng** | Nhân từng chiều với hệ số có chủ đích | Thể hiện ưu tiên nghiệp vụ hoặc siêu tham số cần hiệu chỉnh. |

**Hai thao tác dễ bị nhầm:** Chuẩn hóa **theo cột** giúp so thang đo giữa các đặc trưng của nhiều mẫu; chuẩn hóa $L_2$ **theo hàng** giúp so hướng giữa các đối tượng. Chúng không tương đương và có thể được dùng phối hợp tùy thuật toán.

### Tiền xử lý đúng cách để tránh rò rỉ

Với mô hình dự báo, quy trình nhất quán là:

1. Chia dữ liệu thành train, validation và test theo thời gian, nhóm đối tượng hoặc cách triển khai thực tế.
2. **Chỉ fit** các tham số tiền xử lý (trung bình, độ lệch chuẩn, giá trị điền thiếu, danh mục mã hóa, trọng số học được, phép giảm chiều) trên train.
3. Dùng đúng tham số đã học để **transform** validation và test.
4. Chọn loại chuẩn hóa và siêu tham số bằng validation hoặc cross-validation phù hợp.
5. Đánh giá cuối cùng trên test sau khi chốt cấu hình; khi sử dụng thật, áp dụng cùng quy trình transform.

Nếu cross-validation được dùng để chọn mô hình, các bước học từ dữ liệu phải chạy **bên trong mỗi fold huấn luyện**. Tính trung bình hoặc giảm chiều trên toàn bộ tập trước khi chia là một dạng rò rỉ thông tin.

## 6. Ảnh hưởng của phép đo đến từng nhóm thuật toán

### 6.1. K-nearest neighbors (k-NN)

k-NN tìm $k$ đối tượng gần truy vấn nhất, rồi bỏ phiếu phân loại hoặc tổng hợp giá trị để hồi quy. Khoảng cách quyết định trực tiếp ai được coi là láng giềng.

Vì thế:

- Đổi Euclid thành Manhattan có thể thay đổi tập láng giềng.
- Không chuẩn hóa có thể làm một cột có đơn vị lớn chi phối toàn bộ dự đoán.
- Giá trị $k$ nhỏ dễ nhạy với nhiễu; $k$ lớn hơn có thể làm mờ ranh giới giữa các lớp.
- Dữ liệu nhiều chiều, rất thưa hoặc chứa biến danh mục đòi hỏi thiết kế đặc trưng và phép đo riêng.

Phải đánh giá đồng thời **phép đo, tiền xử lý và $k$**; không thể coi khoảng cách là chi tiết kỹ thuật bên ngoài mô hình.

### 6.2. K-means và các thuật toán phân cụm

Mục tiêu thường dùng của K-means chuẩn là:

\[
\min_{C_1,\ldots,C_K;\,\boldsymbol{\mu}_1,\ldots,\boldsymbol{\mu}_K}
\sum_{k=1}^{K}\sum_{\mathbf{x}_i\in C_k}
\lVert\mathbf{x}_i-\boldsymbol{\mu}_k\rVert_2^2,
\]

với $\boldsymbol{\mu}_k$ là trung bình của các điểm trong cụm $C_k$.

Do đó, K-means chuẩn gắn với **Euclid bình phương** và tâm cụm dạng trung bình. Nếu chuyển sang tối ưu khoảng cách Manhattan, tâm tối ưu theo từng chiều thường là **trung vị**, dẫn đến bài toán khác (thường gọi là K-medians), không phải chỉ thay tham số khoảng cách mà giữ nguyên mọi bước của K-means.

Các phương pháp khác có sự linh hoạt khác nhau:

- **K-medoids:** tâm là đối tượng thực trong dữ liệu; có thể dùng nhiều loại khoảng cách/độ khác biệt.
- **Phân cụm phân cấp:** kết quả tùy phép đo điểm và cách nối cụm (single, complete, average, v.v.).
- **DBSCAN:** dựa vào số láng giềng trong bán kính $\varepsilon$, nên sự khác biệt về đơn vị và phép đo thay đổi trực tiếp cụm và điểm nhiễu.
- **Phân cụm theo hướng (spherical K-means):** thường áp dụng với vectơ được chuẩn hóa và mục tiêu dựa trên cosine, phù hợp hơn khi hướng quan trọng.

Nếu không xác định thước đo và tỷ lệ hợp lý, thuật toán có thể phân cụm chủ yếu theo mức thu nhập, độ dài văn bản hoặc số lần hoạt động, mặc dù nghiệp vụ muốn phân nhóm theo kiểu hành vi.

### 6.3. Phát hiện bất thường và mật độ

Những cách phát hiện bất thường dựa trên láng giềng, độ xa tới tâm hoặc mật độ lân cận đều phụ thuộc phép đo.

Ví dụ một điểm có chênh lệch rất lớn ở một đặc trưng có thể bất thường theo Chebyshev; một điểm có chênh lệch vừa phải ở nhiều đặc trưng có thể nổi bật theo Euclid; khoảng cách Mahalanobis có thể làm nổi bật tổ hợp đặc trưng hiếm so với tương quan thông thường.

**Điểm xa không tự động đồng nghĩa với sự kiện bất thường có giá trị nghiệp vụ.** Cần xác nhận bằng nhãn, chuyên gia và chi phí cảnh báo nhầm.

### 6.4. Mô hình dùng hàm kernel

Trong SVM với kernel RBF và một số thuật toán liên quan:

\[
K(\mathbf{x},\mathbf{y})
=\exp(-\gamma\lVert\mathbf{x}-\mathbf{y}\rVert_2^2),
\qquad\gamma>0.
\]

Khoảng cách nhỏ làm mức tương tự theo kernel lớn; $\gamma$ quyết định tốc độ giảm. Khi thang đo đặc trưng thay đổi, **cùng $\gamma$ không còn mang cùng ý nghĩa**. Vì vậy chọn $\gamma$, chính quy hóa và tiền xử lý phải được đánh giá kết hợp.

Không phải mọi phép thay thế khoảng cách tùy ý trong hàm mũ đều tạo thành kernel hợp lệ; tính chất toán học của kernel còn quan trọng với các thuật toán yêu cầu ma trận kernel nửa xác định dương.

### 6.5. Tìm kiếm, gợi ý và văn bản

Trong truy xuất văn bản, vectơ TF-IDF hoặc biểu diễn văn bản có thể rất thưa. Cosine thường hữu ích khi muốn so **hướng biểu diễn** thay vì độ dài văn bản.

Trong hệ gợi ý, nếu số lần tương tác hay quy mô sử dụng là tín hiệu quan trọng, chuẩn hóa bỏ độ lớn có thể loại mất thông tin hữu ích. Khi cần xếp hạng gần đúng trên nhiều triệu vectơ, thước đo còn ảnh hưởng đến cấu trúc chỉ mục và kỹ thuật tìm kiếm lân cận gần đúng; phải bảo đảm chỉ mục tối ưu đúng phép đo mà hệ thống thực sự dùng.

Cùng dữ liệu embedding, tìm theo **tích vô hướng** và **cosine** có thể khác nhau khi độ dài các embedding không đồng đều. Sau khi mọi vectơ được chuẩn hóa $L_2$, tích vô hướng mới tương đương cosine.

### 6.6. Các mô hình tuyến tính và mạng học máy không dựa trực tiếp vào láng giềng

Hồi quy tuyến tính, logistic regression và các mô hình tối ưu bằng gradient không nhất thiết dùng «khoảng cách giữa hai hàng» để dự báo. Dù vậy, **quy mô đặc trưng** vẫn ảnh hưởng đến điều kiện tối ưu, tốc độ học và mức phạt hiệu dụng khi có regularization.

Ví dụ hai hệ số ứng với hai đặc trưng khác đơn vị; một mức phạt $L_2$ áp lên giá trị hệ số thô có thể tác động không đồng đều. Chuẩn hóa giúp phép so sánh giữa các hệ số và việc tối ưu có ý nghĩa hơn trong nhiều trường hợp, nhưng không bảo đảm cải thiện mọi mô hình. Cây quyết định thường ít nhạy với phép biến đổi đơn điệu của từng cột số hơn k-NN hay K-means.

### Bảng tóm tắt tác động

| Thuật toán / tác vụ | Phép đo tham gia ở đâu? | Rủi ro khi chọn sai |
| --- | --- | --- |
| k-NN, tìm kiếm láng giềng | Chọn và xếp hạng hàng xóm | Chọn sai đối tượng tham chiếu |
| K-means | Gán cụm, tối thiểu hóa Euclid bình phương | Tâm cụm và cấu trúc nhóm sai mục tiêu |
| DBSCAN | Bán kính $\varepsilon$ và đếm láng giềng | Đổi số cụm, điểm nhiễu khi đổi đơn vị |
| SVM-RBF | Mức tương tự trong kernel | Phạm vi ảnh hưởng không phù hợp |
| Phát hiện bất thường dựa trên khoảng cách | Độ xa so với tập tham chiếu | Cảnh báo nhầm hoặc bỏ sót |
| Tìm kiếm văn bản / gợi ý vectơ | Xếp hạng độ tương tự | Ưu tiên độ dài khi chỉ muốn so hướng |
| Mô hình có phạt L1/L2 | Điều kiện lên hệ số khi tối ưu | Mức phạt không hợp lý giữa các cột |

## 7. Khi số chiều tăng: «lời nguyền chiều cao»

Trong không gian rất nhiều chiều, trực giác hình học 2D có thể không còn phù hợp:

- **Dữ liệu trở nên thưa:** để phủ đều không gian có thể cần số mẫu tăng rất nhanh khi tăng số chiều.
- **Khoảng cách dễ kém phân biệt:** với nhiều phân phối dữ liệu, khoảng cách tới điểm gần nhất và xa nhất có thể gần nhau theo tỷ lệ, làm láng giềng ít mang ý nghĩa. Đây là xu hướng phụ thuộc phân phối, không phải định lý áp dụng vô điều kiện cho mọi dữ liệu nhiều chiều.
- **Đặc trưng nhiễu tích lũy:** nhiều chiều không liên quan có thể lấn át tín hiệu hữu ích.
- **Tìm kiếm tốn kém:** cấu trúc chỉ mục hiệu quả ở số chiều thấp có thể giảm lợi thế khi số chiều tăng.

Các biện pháp cần cân nhắc:

1. Loại những chiều không có ý nghĩa hoặc trùng lặp không cần thiết; kiểm tra dữ liệu đầu vào.
2. Chọn phép đo phù hợp với cấu trúc dữ liệu: cosine cho biểu diễn hướng, các phương pháp dành cho dữ liệu thưa hoặc tập hợp nếu hợp lý.
3. Thử chọn đặc trưng, giảm chiều (ví dụ PCA trên dữ liệu số), hoặc học biểu diễn/metric từ dữ liệu **chỉ trong phạm vi train**.
4. Đánh giá chất lượng trên nhóm đối tượng, thời gian và số chiều khác nhau; không chỉ xem tốc độ.
5. Cân nhắc chi phí lưu trữ, tìm kiếm và giải thích trước khi tăng số chiều.

Một phép đo có điểm số đẹp trên vài ví dụ đơn lẻ không bảo đảm hiệu quả trên quần thể thực tế.

## 8. Ví dụ thực hành có thể chạy

Đoạn Python sau minh họa cùng ba khách hàng ở phần 5. Các đơn vị và thông số $\mu,\sigma$ được giả định rõ ràng để quan sát hiệu ứng; trong dự án thật, những thông số này phải được học trên tập train.

```python
from math import dist

# (tuoi_nam, thu_nhap_trieu_dong_moi_thang)
q = (30.0, 20.0)
a = (32.0, 30.0)
b = (40.0, 21.0)

print("Raw Euclid Q-A:", round(dist(q, a), 3))
print("Raw Euclid Q-B:", round(dist(q, b), 3))

# Gia su duoc uoc luong CHI TU TAP TRAIN
train_mean = (30.0, 20.0)
train_std = (10.0, 20.0)

def standardize(x, mean, std):
    if any(s <= 0 for s in std):
        raise ValueError("Each standard deviation must be positive")
    return tuple((value - m) / s
                 for value, m, s in zip(x, mean, std))

q_z = standardize(q, train_mean, train_std)
a_z = standardize(a, train_mean, train_std)
b_z = standardize(b, train_mean, train_std)

print("Scaled Euclid Q-A:", round(dist(q_z, a_z), 3))
print("Scaled Euclid Q-B:", round(dist(q_z, b_z), 3))
```

Kết quả kỳ vọng:

```text
Raw Euclid Q-A: 10.198
Raw Euclid Q-B: 10.05
Scaled Euclid Q-A: 0.539
Scaled Euclid Q-B: 1.001
```

Điểm cần rút ra là **thứ tự ứng viên đảo ngược sau khi chuẩn hóa**. Chương trình không huấn luyện mô hình dự báo và không chứng minh khách hàng $A$ giống $Q$ hơn về mặt nghiệp vụ.

Trong hệ thống thực tế, khi dùng thư viện ML, hãy gom chuẩn hóa và mô hình vào cùng một **pipeline**. Ví dụ dưới đây minh họa phần huấn luyện k-NN đã có sẵn `X_train, y_train, X_valid, y_valid` từ phép chia dữ liệu phù hợp:

```python
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.neighbors import KNeighborsClassifier
from sklearn.metrics import balanced_accuracy_score

model = make_pipeline(
    StandardScaler(),
    KNeighborsClassifier(n_neighbors=5, metric="euclidean")
)
model.fit(X_train, y_train)  # Scaler chi fit tren X_train
pred = model.predict(X_valid)
print(balanced_accuracy_score(y_valid, pred))
```

Khi thử `metric="manhattan"` hoặc giá trị `n_neighbors` khác, cần so sánh trên validation theo cùng quy trình và giữ tập test độc lập để kiểm tra cuối cùng. Mã minh họa giả định các cột đã là đặc trưng số hợp lệ, không thiếu giá trị và số mẫu train đủ cho $k=5$.

## 9. Chọn phép đo: quy trình thực tế

Để chuyển một bài toán thành giải pháp tìm kiếm hoặc học máy, có thể đi theo thứ tự sau:

1. **Phát biểu điều cần so sánh:** «giống về tỷ lệ sở thích», «giống về mức chi tiêu tuyệt đối» hay «giống tập kỹ năng»?
2. **Xác định kiểu dữ liệu:** số liên tục, danh mục, tập hợp, chuỗi hay vector embedding? Có giá trị thiếu, ngoại lệ hoặc chiều không có ý nghĩa không?
3. **Chọn ứng viên hợp lý:** Euclid/Manhattan cho dữ liệu số có thang đo phù hợp; cosine cho hướng; Jaccard cho tập hợp; Hamming hoặc edit distance cho cấu trúc rời rạc tương ứng.
4. **Định nghĩa tiền xử lý:** quy tắc điền thiếu, đơn vị, chuẩn hóa, trọng số đặc trưng; tất cả tham số học từ train.
5. **Thiết lập baseline:** quy tắc nghiệp vụ đơn giản hoặc phép đo mặc định dễ giải thích.
6. **Đánh giá độc lập:** dùng nhãn liên quan hoặc đánh giá chuyên gia; đối với dự báo dùng thước đo phù hợp như precision, recall, MAE, v.v.; đối với tìm kiếm dùng độ liên quan của các kết quả ở vị trí đầu; đối với phân cụm kiểm tra tính ổn định và giá trị diễn giải.
7. **Đối chiếu theo nhóm và theo thời gian:** kiểm tra liệu phép đo có hoạt động ổn định với nhóm ít dữ liệu, dữ liệu mới hoặc các tình huống khác biệt hay không.
8. **Chốt điều kiện sử dụng:** cách xử lý vectơ không, ngoại lệ, đặc trưng chưa có, ngưỡng khoảng cách, chi phí tính toán và cơ chế cập nhật khi dữ liệu thay đổi.

**Không chọn metric chỉ vì thuật toán hỗ trợ sẵn hoặc vì một bộ dữ liệu thử cho điểm cao.** Cần kết nối phép đo với yêu cầu thực tế, cách biểu diễn dữ liệu và chất lượng trên dữ liệu chưa dùng để lựa chọn.

## 10. Bài tập tự kiểm tra

### Bài tập 1: Ba chuẩn khác nhau

Cho $Q=(0,0)$, $A=(3,0)$, $B=(2,2)$.

1. Tính $d_1(Q,A)$ và $d_1(Q,B)$.
2. Tính $d_2(Q,A)$ và $d_2(Q,B)$.
3. Giải thích vì sao kết luận «đối tượng nào gần hơn» thay đổi.

**Tự đối chiếu:** Manhattan cho $3<4$ nên $A$ gần hơn; Euclid cho $3>\sqrt8$ nên $B$ gần hơn. Hai phép đo cộng độ lệch theo cách khác nhau, tương ứng giả định khác nhau về ý nghĩa độ xa.

### Bài tập 2: Phân biệt hướng và độ lớn

Cho $Q=(1,2)$, $A=(2,4)$, $B=(2,1)$. Hãy tìm đối tượng giống $Q$ nhất theo cosine và đối tượng gần nhất theo Euclid.

**Tự đối chiếu:** Cosine chọn $A$ ($1>0{,}8$); Euclid chọn $B$ ($\sqrt2<\sqrt5$). Cosine bỏ qua chênh lệch độ dài của hai vectơ cùng hướng.

### Bài tập 3: Chọn phép đo

Bạn có ba nhiệm vụ:

- **a.** So độ trùng nhau của tập chứng chỉ chuyên môn của hai ứng viên.
- **b.** Tìm các văn bản có tỷ lệ chủ đề tương tự nhau dù văn bản dài ngắn khác nhau.
- **c.** Phân nhóm hai cảm biến theo bộ giá trị đo nhiệt độ, áp suất và độ ẩm.

Hãy đề xuất phép đo và nêu bước tiền xử lý tối thiểu.

**Tự đối chiếu:** (a) Có thể dùng Jaccard trên tập chứng chỉ; (b) thử cosine trên biểu diễn vectơ phù hợp, xác định cách xử lý vectơ không; (c) Euclid hoặc Manhattan sau khi thống nhất đơn vị, xử lý thiếu và chuẩn hóa các cột; nếu cảm biến có tương quan mạnh, có thể thử phép đo xét tương quan. Đánh giá trên mục đích cụ thể trước khi chọn.

### Bài tập 4: Phát hiện sai sót trong đánh giá

Một nhóm dùng toàn bộ dữ liệu để tính z-score và chọn 30 đặc trưng có liên hệ mạnh nhất với nhãn. Sau đó họ chia dữ liệu train/test và báo cáo độ chính xác rất cao. Có thể tin rằng mô hình sẽ tốt tương đương khi triển khai không?

**Tự đối chiếu:** Chưa. Trung bình và độ lệch chuẩn được học từ test, đặc biệt việc chọn đặc trưng bằng nhãn toàn bộ dữ liệu đã đưa thông tin của test vào thiết kế mô hình. Cần chia tập trước, fit mọi bước chọn đặc trưng/chuẩn hóa trong train (và từng fold nếu cross-validation), điều chỉnh trên validation và đánh giá trên test chưa được sử dụng.

### Bài tập 5: Hiểu điều kiện toán học

Vì sao $1-\cos(\theta)$ không mặc nhiên là metric, và khi nào cosine có thể liên hệ với Euclid?

**Tự đối chiếu:** Độ khác biệt $1-\cos$ có thể vi phạm bất đẳng thức tam giác; hai vectơ khác độ dài cùng hướng còn cho giá trị 0. Khi cả hai vectơ được chuẩn hóa $L_2$ về 1, ta có $\lVert\hat{x}-\hat{y}\rVert_2^2=2(1-\cos)$; xếp hạng theo cosine và Euclid trên các vectơ đơn vị tương ứng với nhau.

## 11. Bảng ghi nhớ và lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể gặp | Cách xử lý |
| --- | --- | --- |
| Một đặc trưng quyết định gần như toàn bộ khoảng cách | Đơn vị lớn hoặc thang đo lệch | Rà soát đơn vị, chuẩn hóa và trọng số theo mục tiêu |
| Thay $L_1$ bằng $L_2$ làm đổi láng giềng | Khác cách tổng hợp độ lệch | Kiểm tra ví dụ đại diện và điểm đánh giá thực tế |
| Cosine không tính được | Vectơ không hoặc dữ liệu không hợp lệ | Kiểm tra chuẩn, đặt quy tắc cho trường hợp đặc biệt |
| K-means tạo cụm theo tổng quy mô khi muốn so cơ cấu | Euclid nhạy với độ lớn | Xem chuẩn hóa theo hàng hoặc thuật toán/phép đo khác |
| Điểm validation cao nhưng test giảm mạnh | Có thể do chọn sai metric, quá khớp hoặc rò rỉ | Kiểm tra pipeline, cách chia và phân bố dữ liệu |
| Đặc trưng mã danh mục sinh ra «khoảng cách» giả | Dùng mã số như đại lượng liên tục | Mã hóa và phép đo phù hợp với bản chất danh mục |
| Nhiều chiều nhưng hàng xóm không còn ý nghĩa | Nhiễu, tính thưa và hiệu ứng số chiều | Chọn đặc trưng, giảm chiều, thử metric và đánh giá lại |
| Giảm $\varepsilon$ trong DBSCAN nhưng cụm thay đổi bất thường | Ngưỡng nằm trong đơn vị khoảng cách đang dùng | Chọn ngưỡng sau khi cố định phép đo và tiền xử lý |

## Kết luận

- **Chuẩn** đo độ lớn của vectơ; **khoảng cách** đo mức khác biệt giữa hai đối tượng; **độ tương tự** đo mức giống nhau theo một tiêu chí đã chọn.
- $L_1$, $L_2$, $L_\infty$, cosine, Jaccard và các phép đo khác phản ánh **những định nghĩa khác nhau** về «gần»; chúng có thể đưa ra thứ hạng khác nhau trên cùng dữ liệu.
- Đơn vị, chuẩn hóa, trọng số, số chiều và chất lượng đặc trưng ảnh hưởng trực tiếp đến k-NN, K-means, DBSCAN, tìm kiếm vectơ, kernel và quá trình tối ưu mô hình.
- Một phép đo hữu ích cần được chọn theo **ý nghĩa nghiệp vụ**, kiểm tra các giả định toán học, áp dụng tiền xử lý đúng quy trình và đánh giá trên dữ liệu độc lập.

Hiểu rõ những lựa chọn này tạo nền tảng để xây dựng đặc trưng, so sánh mô hình học máy cổ điển, phân tích sai số và đánh giá khả năng khái quát hóa trong các bài toán thực tế.

