# Đánh giá độ phù hợp của mô hình và kiểm tra giả định phân phối

Một mô hình xác suất không chỉ đưa ra một con số dự đoán. Nó mô tả **những giá trị nào có thể xảy ra và mức độ khả dĩ của từng giá trị**. Nếu mô hình giả định số yêu cầu hỗ trợ trong một giờ tuân theo phân phối Poisson, nhưng dữ liệu có nhiều giờ không phát sinh yêu cầu xen kẽ những giờ tăng đột biến, kết quả ước lượng công suất có thể sai ngay cả khi giá trị trung bình được dự đoán đúng.

Đánh giá độ phù hợp (**goodness of fit**) là quá trình đối chiếu những hệ quả mà mô hình xác suất dự kiến với dữ liệu và với mục đích sử dụng. **Kiểm tra giả định phân phối** là một phần của quá trình đó: kiểm tra miền giá trị, hình dạng phân phối, tính độc lập, tính ổn định, mối quan hệ giữa trung bình và phương sai, cấu trúc phần dư và các giả định tạo ra quan sát.

Đây là bài học thuộc chương **Mô hình xác suất** của module **AI_MACHINE_LEARNING**. Trong phạm vi module, người học chuyển vấn đề thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài này tập trung vào cách **kiểm chứng mô hình xác suất sau khi mô hình hóa và ước lượng**, không đồng nhất một kiểm định thống kê với chứng cứ mô hình tốt trong mọi trường hợp.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **độ phù hợp với dữ liệu đã quan sát**, **tính hợp lý của giả định** và **chất lượng dự báo ngoài mẫu**.
2. Xác định giả định quan trọng của phân phối Normal, Bernoulli/Binomial, Poisson, Exponential, Gamma và Negative Binomial theo dữ liệu thực tế.
3. Sử dụng thống kê mô tả và các đồ thị như histogram, ECDF, Q–Q plot, phần dư và độ lệch theo thời gian để phát hiện dấu hiệu sai mô hình.
4. Hiểu phạm vi của kiểm định \(\chi^2\), Kolmogorov–Smirnov, Anderson–Darling, Shapiro–Wilk và chẩn đoán phân tán; diễn giải p-value đúng mức.
5. So sánh phân phối bằng log-likelihood, AIC/BIC **khi đủ điều kiện** và bằng log score/negative log-likelihood trên tập dữ liệu chưa thấy.
6. Tính tay một ví dụ Poisson có phương sai lớn hơn trung bình, đề xuất phương án Negative Binomial và nêu điều chưa thể kết luận.
7. Xây dựng quy trình đánh giá có kiểm soát dữ liệu, chống rò rỉ, báo cáo độ bất định và quyết định cải tiến mô hình.

## 2. “Phù hợp” có nhiều ý nghĩa khác nhau

Giả sử ta quan sát \(Y_1,\ldots,Y_n\) và dùng một họ phân phối \(p(y\mid\theta)\), trong đó \(\theta\) là tham số cần ước lượng. Nếu còn các đặc trưng đầu vào \(X_i\), mô hình có thể là phân phối có điều kiện:

\[
Y_i\mid X_i=x_i\ \sim\ p(y\mid x_i,\theta).
\]

Ba câu hỏi sau liên quan nhưng **không đồng nghĩa**:

| Câu hỏi | Bằng chứng có ích | Điều chưa được bảo đảm |
| --- | --- | --- |
| **Mô hình mô tả tốt mẫu đã có không?** | Histogram, đồ thị phân phối, thống kê thực tế so với lý thuyết, likelihood. | Tự động dự báo tốt ở dữ liệu tương lai. |
| **Giả định tạo dữ liệu hợp lý không?** | Kiểm tra miền giá trị, tính độc lập, độ ổn định, phương sai có điều kiện, phần dư. | Không thể kết luận mô hình “đúng tuyệt đối” chỉ vì không phát hiện vi phạm. |
| **Mô hình hữu ích cho mục đích dùng không?** | Log score hoặc proper scoring rule trên dữ liệu mới, hiệu chuẩn, độ bao phủ khoảng dự đoán, sai số nhóm quan trọng. | Một điểm tổng hợp tốt không loại bỏ lỗi nặng ở phân nhóm hoặc phần đuôi. |

Ví dụ một phân phối Normal có thể khớp khá tốt phần giữa của thời gian xử lý yêu cầu nhưng đặt xác suất quá thấp cho các ca kéo dài. Nếu mục tiêu nghiệp vụ là ước lượng số nhân viên cần thiết vào thời điểm tải cao, **đuôi phân phối** có thể quan trọng hơn sai lệch nhỏ gần trung vị.

### 2.1. Phân biệt độ phù hợp biên và độ phù hợp có điều kiện

Ký hiệu \(p(y)\) mô tả phân phối **biên** của một đại lượng; \(p(y\mid x)\) mô tả phân phối khi biết ngữ cảnh \(x\). Một mô hình có thể khớp histogram chung của \(Y\) nhưng sai nghiêm trọng theo từng nhóm \(X\).

Ví dụ, gộp số yêu cầu của ca sáng và ca tối có thể tạo phân phối nhiều đỉnh. Việc buộc tất cả ca dùng cùng một tham số Poisson có thể sai ngay cả khi **mỗi ca riêng biệt** có số yêu cầu xấp xỉ Poisson với cường độ khác nhau. Khi đó, mô hình hóa \(\lambda(x)\) theo ca/ngày có thể hợp lý hơn đổi phân phối đơn thuần.

### 2.2. Không có mô hình nào “phù hợp tuyệt đối” trong mọi bối cảnh

Mọi phân phối tham số đều là một cách đơn giản hóa. Đánh giá nhằm tìm sai khác **có ý nghĩa đối với quyết định**:

- Nếu dự báo trung bình, cần chú ý sai lệch trung bình và tác động của các ngoại lệ.
- Nếu dự báo khoảng 90%, cần xem tỷ lệ bao phủ thực tế có gần 90% trên dữ liệu tương ứng không.
- Nếu dùng để phát hiện sự kiện hiếm, cần xem xác suất gán cho đuôi và độ ổn định ở vùng hiếm.
- Nếu mô hình phục vụ chính sách rủi ro, cần kiểm tra hiệu chuẩn và lỗi trên các nhóm bị tác động.

Kết luận tốt nên ghi: **mô hình nào, trên tập nào, theo metric nào, có giới hạn gì**; không chỉ ghi “mô hình phù hợp”.

## 3. Bước đầu tiên: nhận diện loại dữ liệu và chọn phân phối ứng viên

Chọn phân phối sai miền giá trị là lỗi có thể phát hiện **trước khi** chạy bất kỳ kiểm định nào.

| Loại dữ liệu và ví dụ | Phân phối có thể cân nhắc | Những giả định hoặc dấu hiệu cần xem |
| --- | --- | --- |
| Nhị phân, hoàn thành/không hoàn thành | **Bernoulli**; logistic regression để mô hình hóa xác suất có điều kiện. | Mỗi quan sát thuộc hai trạng thái được định nghĩa; xác suất có thể phụ thuộc đặc trưng; tương quan trong cùng học viên. |
| Số thành công trong \(m\) lần thử | **Binomial** | Số lần thử \(m\) được xác định; điều kiện độc lập và cùng xác suất thành công trong mô hình Binomial cơ bản. |
| Số lượt truy cập/yêu cầu trong một khoảng | **Poisson** | Số đếm không âm; với Poisson thuần, \(E[Y]=\operatorname{Var}(Y)=\lambda\); kiểm tra cường độ và tính phụ thuộc. |
| Số đếm biến thiên mạnh hơn Poisson | **Negative Binomial** | Có thể mô tả **overdispersion**; cần xác định tham số hóa và nguyên nhân quá phân tán. |
| Thời gian chờ tới một sự kiện | **Exponential** | Miền \(y\ge0\), giả định tốc độ/hazard không đổi trong mô hình Exponential chuẩn; tính không nhớ. |
| Thời gian hoặc chi phí liên tục dương và lệch phải | **Gamma**, **Lognormal**, đôi khi Weibull | Miền dương, độ lệch, đuôi, quan hệ trung bình–phương sai và sự phù hợp với cơ chế dữ liệu. |
| Đại lượng liên tục có dao động gần đối xứng | **Normal** hoặc phân phối có đuôi nặng hơn như Student-t | Hình dạng đối xứng, đuôi, ngoại lệ, biến âm có hợp lệ không; độc lập không tự được bảo đảm. |
| Xác suất hoặc tỷ lệ thực nằm trong \((0,1)\) | **Beta** | Giá trị nằm trong khoảng mở; các điểm đúng 0/1 cần mô hình khác hoặc thành phần riêng. |

Đây là **các phân phối ứng viên**, không phải quy tắc “cứ số đếm thì chắc chắn Poisson” hoặc “cứ thời gian dương thì chắc chắn Exponential”. Trong dữ liệu thực, nhiều phân phối khác nhau có thể khớp tương tự ở phần giữa nhưng cho xác suất đuôi rất khác.

### 3.1. Hỗ trợ (support) và đơn vị quan sát

Một checklist ban đầu:

- \(Y\) là **số đếm nguyên**, biến liên tục hay nhãn rời rạc?
- Có giá trị âm, bằng 0, bị chặn trên hoặc chỉ tồn tại trên một khoảng?
- Một quan sát là **một học viên, một đơn hàng, một ngày hay một giờ**? Khoảng thời gian mỗi dòng có bằng nhau không?
- Có những quan sát **bị kiểm duyệt (censored)**, bị cắt cụt (truncated), thiếu dữ liệu hoặc chỉ xuất hiện khi thỏa điều kiện tuyển chọn?
- Dữ liệu có nhiều giá trị đúng 0, giới hạn đo hoặc bị làm tròn?
- Đối tượng có lặp lại qua các thời điểm, tạo tương quan giữa các dòng?

Ví dụ: “số yêu cầu trong 1 giờ” và “số yêu cầu trong 8 giờ” không thể dùng chung cường độ Poisson \(\lambda\) mà không tính **độ dài thời gian phơi nhiễm (exposure)**. Với cường độ theo giờ \(r\), số đếm trong khoảng dài \(t\) giờ có kỳ vọng \(rt\) trong mô hình Poisson đồng nhất.

## 4. Những giả định cần kiểm tra riêng

### 4.1. Đúng họ phân phối không đồng nghĩa các quan sát độc lập

Mệnh đề:

\[
Y_i\overset{\text{i.i.d.}}{\sim}p(y\mid\theta)
\]

gồm **hai** giả định: mỗi \(Y_i\) có cùng phân phối (identically distributed), và các quan sát **độc lập** (independent). Histogram phù hợp với \(p(y\mid\theta)\) **không chứng minh** độc lập theo thời gian hoặc giữa các học viên.

Ví dụ, số yêu cầu hỗ trợ hôm nay và ngày mai có thể có tương quan do một sự cố kéo dài. Bảng tần suất chung vẫn có thể khá giống Poisson, nhưng khoảng tin cậy ước lượng bằng công thức i.i.d. có thể quá hẹp.

**Cách kiểm tra:** vẽ chuỗi thời gian, xem autocorrelation (ACF), so sánh theo ngày/ca và kiểm định phụ thuộc như Ljung–Box cho phần dư khi điều kiện phù hợp. Không chỉ dựa vào p-value; kiểm tra cả độ lớn tương quan và sự hợp lý của cách lấy mẫu. Nếu có quan sát lặp theo người hoặc cơ sở, có thể cần mô hình phân cấp, hiệu ứng ngẫu nhiên hoặc cách ước lượng sai số chuẩn theo cụm.

### 4.2. Tính ổn định theo thời gian

Nếu điều kiện hoạt động thay đổi theo mùa, ngày trong tuần hoặc bản phát hành mới của hệ thống, phân phối có thể bị **drift**. Một mô hình ước lượng từ giai đoạn cũ có thể không phù hợp ở giai đoạn tương lai dù từng vượt qua kiểm định trên dữ liệu huấn luyện.

**Cách kiểm tra:** chia theo thời gian, so sánh thống kê giữa những cửa sổ, đánh giá trên đợt mới và theo dõi hiệu chuẩn sau triển khai. Không dùng dữ liệu tương lai khi thiết kế đặc trưng cho quá khứ.

### 4.3. Giả định về trung bình, phương sai và phần dư

- Với **Poisson thuần**: \(\mathbb E[Y]=\operatorname{Var}(Y)=\lambda\). Nếu phương sai quan sát vượt xa trung bình có thể có overdispersion, nhưng cũng có thể do trộn nhiều nhóm với các \(\lambda\) khác nhau hoặc do phụ thuộc thời gian.
- Với **Binomial**: nếu \(Y\sim\operatorname{Binomial}(m,p)\), thì \(\mathbb E[Y]=mp\) và \(\operatorname{Var}(Y)=mp(1-p)\) dưới các giả định cơ bản.
- Với **Normal**: \(Y\sim\mathcal N(\mu,\sigma^2)\) có miền trên toàn trục số, hình dạng đối xứng; việc quan sát giá trị dương không tự loại Normal nếu vùng âm có xác suất thực sự rất nhỏ, nhưng cần kiểm tra tính hợp lý của dự báo âm.
- Với **Exponential** có rate \(\lambda>0\): \(\mathbb E[Y]=1/\lambda\) và độ lệch chuẩn cũng bằng \(1/\lambda\). Nếu tốc độ xảy ra sự kiện thay đổi mạnh theo thời gian, giả định hazard hằng có thể không đúng.

Trong mô hình hồi quy, cần kiểm tra **phân phối của \(Y\mid X\)** hoặc phần dư đã được chuẩn hóa phù hợp, không chỉ histogram của \(Y\). Ví dụ mô hình tuyến tính có sai số Normal có thể hợp lý dù phân phối biên của biến mục tiêu không Normal; ngược lại, biến mục tiêu gần Normal chưa bảo đảm phần dư độc lập, đồng phương sai hay có trung bình điều kiện bằng 0.

### 4.4. Sai giả định Normal có ảnh hưởng gì?

Đối với hồi quy tuyến tính OLS, **không phải mọi phương pháp ước lượng hệ số đều đòi hỏi sai số Normal**. Tính không chệch dưới những giả định thích hợp, độ tin cậy của khoảng tin cậy và chất lượng dự báo là các vấn đề khác nhau. Phân phối Normal của sai số có thể hỗ trợ suy luận chính xác trong mẫu nhỏ ở mô hình cổ điển, nhưng **việc kiểm tra Normality của phần dư không thay thế kiểm tra tuyến tính, ngoại sinh, phụ thuộc hay phương sai thay đổi**.

Vì vậy không có quy tắc chung “Shapiro–Wilk có p-value nhỏ nên phải bỏ toàn bộ mô hình hồi quy”. Cần xem mục tiêu là ước lượng tham số, suy luận khoảng hay dự báo, sau đó chọn chẩn đoán phù hợp.

## 5. Đồ thị chẩn đoán trước khi kiểm định

Đồ thị thường giúp phát hiện **hình dạng sai lệch và nguyên nhân có thể có**, còn một p-value đơn lẻ chỉ cho biết mức độ không tương thích với giả thuyết không theo thống kê kiểm định.

### 5.1. Histogram, tần suất và đường phân phối khớp

Với dữ liệu liên tục, vẽ histogram **theo mật độ** rồi chồng hàm mật độ \(f(y\mid\hat\theta)\). Với số đếm rời rạc, nên dùng **bảng/tần suất theo số đếm** và so với khối lượng xác suất \(P(Y=k\mid\hat\theta)\), không dùng đường mật độ liên tục theo cách gây hiểu lầm.

Quan sát các dấu hiệu:

- Nhiều đỉnh hoặc hai chế độ hoạt động.
- Đuôi dày hơn phân phối giả định.
- Quá nhiều hoặc quá ít giá trị bằng 0.
- Giá trị bị chặn bởi giới hạn nghiệp vụ nhưng phân phối dự báo ngoài giới hạn.
- Các nhóm hoặc khoảng thời gian khác nhau có hình dạng riêng.

Tuy vậy, cách chọn độ rộng histogram có thể làm ẩn hoặc phóng đại cấu trúc. Nên kết hợp thêm **hàm phân phối thực nghiệm (ECDF)** và các đồ thị khác.

### 5.2. ECDF và P–P plot

Với dữ liệu \(y_1,\dots,y_n\), ECDF là:

\[
\widehat F_n(t)=\frac{1}{n}\sum_{i=1}^{n}\mathbf 1(y_i\le t).
\]

Nó cho biết tỷ lệ quan sát có giá trị không vượt quá \(t\). So sánh \(\widehat F_n(t)\) với CDF mô hình \(F(t\mid\hat\theta)\) giúp nhìn ra sai lệch ở toàn khoảng giá trị. **P–P plot** so xác suất tích lũy thực nghiệm với xác suất tích lũy của mô hình; đường tham chiếu thường là đường chéo \(y=x\).

Với dữ liệu rời rạc, các bước nhảy của ECDF là tự nhiên; không nên coi mọi đoạn bậc thang là lỗi mô hình.

### 5.3. Q–Q plot (quantile–quantile)

Q–Q plot so các phân vị quan sát với phân vị dự kiến của mô hình. Nếu mô hình phù hợp, điểm thường nằm gần một đường tham chiếu; các kiểu lệch cho thấy:

| Dấu hiệu | Cách diễn giải sơ bộ |
| --- | --- |
| Điểm gần đường thẳng | Phân vị dữ liệu gần phân vị dự kiến trong vùng đã quan sát. |
| Hai đầu cong ra xa | Đuôi có thể dày/mỏng hơn hoặc có ngoại lệ. |
| Độ dốc thay đổi rõ | Thang đo, phương sai hoặc tham số phân phối có thể sai. |
| Đứt quãng/thành nhiều cụm | Có thể do trộn nhóm, làm tròn, rời rạc hoặc cơ chế tạo dữ liệu khác. |

Q–Q plot thông thường đặc biệt hữu ích với phân phối **liên tục** như Normal. Với số đếm rời rạc, nhiều quan sát trùng nhau có thể tạo bậc thang và dải điểm; nên dùng kiểm tra tần suất hoặc **randomized probability integral transform** khi phù hợp.

### 5.4. Phần dư và chuỗi thời gian

Với dữ liệu hồi quy, vẽ phần dư so với giá trị dự báo, biến đầu vào và thời gian. Các dấu hiệu đáng chú ý:

- Đường cong rõ: hàm trung bình điều kiện chưa phù hợp.
- Hình phễu: phương sai thay đổi theo mức dự báo.
- Những chuỗi phần dư cùng dấu kéo dài: có thể tồn tại phụ thuộc theo thời gian.
- Tập trung sai số vào nhóm cụ thể: mô hình chung không khớp phân nhóm.

Với Poisson regression, một dạng phần dư Pearson là:

\[
r_i=\frac{y_i-\hat\mu_i}{\sqrt{\hat\mu_i}},
\quad\hat\mu_i>0.
\]

Đây chỉ là **một** loại phần dư; phân phối phần dư Pearson không nhất thiết Normal chuẩn với dữ liệu đếm, nhất là số đếm nhỏ. Khi kiểm tra một mô hình GLM, có thể bổ sung deviance residuals, phân tích trung bình–phương sai và các chẩn đoán phân tán thích hợp.

## 6. Kiểm định độ phù hợp: dùng đúng giả thuyết và điều kiện

Một kiểm định thống kê thường đặt:

- **Giả thuyết không \(H_0\):** dữ liệu phù hợp với họ phân phối/mô hình đã nêu **theo điều kiện được chỉ định**.
- **Giả thuyết đối \(H_1\):** có sự khác biệt mà thống kê kiểm định có khả năng phát hiện.
- **Mức ý nghĩa \(\alpha\):** ngưỡng quyết định đặt trước, ví dụ 0,05; không phải xác suất mô hình đúng.

**p-value** là xác suất, **giả sử \(H_0\) và các điều kiện kiểm định đúng**, thu được thống kê kiểm định ít nhất cực đoan như kết quả quan sát theo hướng định nghĩa của kiểm định. Nó **không** phải \(P(H_0\mid\text{dữ liệu})\), và \(p>0,05\) **không chứng minh** mô hình đúng. Nếu mẫu quá lớn, sai lệch rất nhỏ có thể được phát hiện; nếu mẫu quá nhỏ, sai lệch nghiêm trọng có thể chưa được phát hiện.

### 6.1. Kiểm định chi-bình phương về độ phù hợp

Với biến rời rạc hoặc dữ liệu được chia thành \(k\) nhóm, thống kê thường dùng là:

\[
\chi^2=\sum_{j=1}^{k}\frac{(O_j-E_j)^2}{E_j},
\]

trong đó \(O_j\) là tần số quan sát và \(E_j\) là tần số kỳ vọng theo mô hình. Nếu kích thước mẫu là \(n\) và mỗi nhóm có xác suất mô hình \(p_j\), thì \(E_j=np_j\).

**Cách thực hiện đúng:**

1. Định nghĩa các nhóm **không chồng nhau và bao phủ mọi kết quả** có thể, kể cả nhóm đuôi.
2. Tính xác suất \(p_j\) từ mô hình và kiểm tra \(\sum p_j=1\).
3. Tính các tần số kỳ vọng \(E_j=np_j\).
4. Khi tần số kỳ vọng quá nhỏ, cân nhắc gộp các nhóm **có ý nghĩa và được chỉ định hợp lệ**. Quy tắc kinh nghiệm \(E_j\ge5\) cho mỗi nhóm thường được dùng nhưng không phải định luật áp dụng máy móc trong mọi thiết kế.
5. Chọn phân phối tham chiếu và bậc tự do phù hợp với cách mô hình được chỉ định và ước lượng.

Trong trường hợp chuẩn với \(k\) nhóm và \(r\) tham số độc lập được ước lượng từ dữ liệu theo những điều kiện tiệm cận thích hợp, bậc tự do thường là:

\[
\mathrm{df}\approx k-1-r.
\]

Đó **không** phải công thức tự động đúng trong mọi cách ghép nhóm hay mọi phương pháp ước lượng. Nếu \(k-1-r\le0\), cần thiết kế lại phép kiểm định; với nhóm quá ít dữ liệu hoặc tham số ở biên, có thể cần mô phỏng phân phối thống kê thay cho xấp xỉ \(\chi^2\).

### 6.2. Kolmogorov–Smirnov (K–S)

Thống kê K–S một mẫu cho phân phối liên tục có dạng:

\[
D_n=\sup_x\left|\widehat F_n(x)-F_0(x)\right|.
\]

Nó đo sai khác lớn nhất giữa ECDF và CDF theo giả thuyết không \(F_0\).

**Các điều kiện dễ bị quên:**

- Kiểm định K–S một mẫu cổ điển với phân phối tham chiếu chuẩn thường giả định mẫu độc lập, \(F_0\) **liên tục và đã được chỉ định đầy đủ trước khi xem dữ liệu**.
- Nếu **ước lượng \(\mu,\sigma\)** của Normal từ chính mẫu rồi dùng p-value K–S như thể tham số đã biết, mức ý nghĩa có thể không còn đúng. Cần phép hiệu chỉnh phù hợp, ví dụ cách tiếp cận Lilliefors cho một số họ phân phối hoặc **parametric bootstrap** có lặp lại bước ước lượng tham số.
- Với dữ liệu **rời rạc**, phân phối tham chiếu chuẩn không còn tính chất distribution-free như trường hợp liên tục; cần dùng kiểm định hoặc hiệu chuẩn bằng mô phỏng thích hợp.

Không nên dùng K–S như một câu trả lời duy nhất cho mọi bài toán vì nó không nhất thiết nhạy nhất ở vùng **đuôi** mà nghiệp vụ quan tâm.

### 6.3. Anderson–Darling và Shapiro–Wilk

| Kiểm định | Thường dùng để kiểm tra | Điều cần chú ý |
| --- | --- | --- |
| **Anderson–Darling (A–D)** | Độ phù hợp với một phân phối liên tục; trong nhiều phiên bản đặt trọng số cao hơn ở phần đuôi so với K–S. | Phân phối tham chiếu, tham số ước lượng và bảng ngưỡng phụ thuộc họ phân phối/phiên bản kiểm định. |
| **Shapiro–Wilk** | Giả thuyết dữ liệu hoặc phần dư thích hợp đến từ phân phối Normal. | Nhạy với cỡ mẫu, ngoại lệ, phụ thuộc; không thay thế kiểm tra cấu trúc hồi quy. |
| **Jarque–Bera** | Sai lệch của độ lệch/skewness và kurtosis so với giả định Normal theo xấp xỉ tiệm cận. | Có thể bỏ sót sai khác không thể hiện rõ qua hai moment; kết quả nhạy cỡ mẫu. |
| **Chi-bình phương** | Sai khác tần suất giữa các nhóm kết quả. | Nhóm, tần suất kỳ vọng và bậc tự do ảnh hưởng kết luận. |

Không nên chọn kiểm định sau khi xem công cụ nào cho p-value “đẹp” rồi công bố như phép kiểm định đã định trước. Nếu thử nhiều kiểm định hoặc nhiều biến, cần ghi số phép thử và mục tiêu đánh giá, tránh việc lựa chọn kết luận theo kết quả thuận lợi.

### 6.4. Chẩn đoán quá phân tán cho Poisson

Nếu \(Y_i\) độc lập và cùng phân phối Poisson với cùng tham số \(\lambda\), về lý thuyết:

\[
\mathbb E[Y_i]=\operatorname{Var}(Y_i)=\lambda.
\]

Một kiểm tra mô tả đơn giản là:

\[
\widehat D=\frac{s^2}{\overline y},
\]

với \(s^2\) là **phương sai mẫu** và \(\overline y>0\) là trung bình mẫu.

- \(\widehat D\) gần 1 có thể phù hợp với quan hệ trung bình–phương sai của Poisson.
- \(\widehat D\) lớn hơn 1 gợi ý **overdispersion**.
- \(\widehat D\) nhỏ hơn 1 gợi ý **underdispersion**.

Đây là **chỉ báo khám phá**, không tự có một ngưỡng p-value phổ quát. Trong Poisson regression, có thể dùng tổng bình phương Pearson residuals chia bậc tự do còn lại làm chỉ số phân tán, kết hợp kiểm tra điều kiện của thiết kế và mô hình.

Overdispersion có thể do **dị biệt không được mô hình hóa**, số đếm phụ thuộc, sự kiện xảy ra theo cụm, nhiều giá trị zero, dữ liệu bị trộn nhóm hoặc phân phối thực không phải Poisson. Chuyển ngay sang Negative Binomial có thể tăng độ phù hợp nhưng **không tự xử lý phụ thuộc thời gian hoặc sai mô hình hóa đặc trưng**.

## 7. Đánh giá bằng likelihood và khả năng dự báo

Kiểm định một phân phối có bị dữ liệu bác bỏ không khác với câu hỏi **trong các mô hình ứng viên, mô hình nào dự báo tốt hơn**.

### 7.1. Likelihood và log-likelihood

Nếu các quan sát \(y_1,\ldots,y_n\) được giả định độc lập có điều kiện theo tham số \(\theta\):

\[
L(\theta\mid y_{1:n})=\prod_{i=1}^n p(y_i\mid\theta),
\]

\[
\ell(\theta)=\log L(\theta\mid y_{1:n})
=\sum_{i=1}^n\log p(y_i\mid\theta).
\]

Với biến liên tục, \(p\) trong công thức này là **mật độ (density)** tại điểm quan sát; nó không phải xác suất cho đúng một giá trị liên tục. Với biến rời rạc, \(p(y_i\mid\theta)\) là xác suất khối lượng (PMF).

Ước lượng hợp lý cực đại (**MLE**) chọn \(\hat\theta\) làm lớn nhất log-likelihood trên **tập huấn luyện**. Vì log biến tích thành tổng, việc tính toán ổn định hơn dùng các tích số xác suất rất nhỏ.

**Nhưng:** mô hình phức tạp hơn có thể tăng likelihood trên train chỉ bằng cách thích nghi với dao động ngẫu nhiên. Không nên dùng likelihood huấn luyện cao nhất làm bằng chứng mô hình có khả năng khái quát hóa tốt nhất.

### 7.2. AIC và BIC: so sánh có phạt độ phức tạp

Với mô hình được ước lượng bằng MLE, đặt \(k\) là số tham số tự do và \(n\) là số đơn vị quan sát thích hợp. Hai tiêu chí thường dùng:

\[
\operatorname{AIC}=2k-2\ell(\hat\theta),
\]

\[
\operatorname{BIC}=k\log n-2\ell(\hat\theta).
\]

Trong các mô hình được so sánh **trên cùng dữ liệu, cùng đại lượng được mô hình hóa và cùng quy ước likelihood tương thích**, giá trị nhỏ hơn thường được ưu tiên theo tiêu chí tương ứng. AIC và BIC **không phải** xác suất mô hình đúng; AIC và BIC còn dựa vào các mục tiêu lý thuyết khác nhau.

Cần chú ý:

- Không so AIC/BIC khi mô hình dùng **khác tập quan sát** hoặc khác định nghĩa biến mục tiêu mà không có điều chỉnh phù hợp.
- Không so trực tiếp likelihood của density trên dữ liệu đã biến đổi với likelihood trên đơn vị gốc nếu bỏ qua **Jacobian** cần thiết.
- AIC có xu hướng không phù hợp khi mẫu nhỏ so với số tham số; có thể cần AICc hoặc phương pháp đánh giá khác theo điều kiện.
- Mô hình có thành phần hỗn hợp, tham số ở biên hoặc cấu trúc không chính quy có thể khiến các xấp xỉ thông thường cần thận trọng.
- Nếu dùng Bayesian, có thể xem xét **posterior predictive checking** hoặc tiêu chí dự báo như LOO/WAIC phù hợp; không dùng cùng một công thức không kiểm tra điều kiện.

### 7.3. Log score trên dữ liệu chưa thấy

Với tập kiểm tra \(n_{\text{test}}\) quan sát độc lập theo đơn vị đánh giá, **negative log-likelihood trung bình** là:

\[
\operatorname{NLL}_{\text{test}}
=-\frac{1}{n_{\text{test}}}
\sum_{i=1}^{n_{\text{test}}}
\log p_{\text{fit}}(y_i\mid x_i).
\]

NLL **càng nhỏ càng tốt**, miễn việc so sánh dùng **cùng biến, cùng dữ liệu kiểm tra và cùng quy ước mật độ/xác suất**. Log score phạt mạnh một mô hình đặt xác suất cực nhỏ vào sự kiện thật sự xảy ra. Với phân phối có dự báo điểm, chỉ nhìn MAE/RMSE của trung bình không phát hiện được nhiều sai lệch của độ bất định.

Ví dụ hai mô hình dự đoán cùng trung bình \(\mu=2\) cho một giờ, nhưng một mô hình rất tự tin rằng số yêu cầu chỉ quanh 2, trong khi mô hình kia cho xác suất đáng kể với 0 và 8 yêu cầu. Nếu dữ liệu kiểm tra có nhiều điểm 0 và 8, **phân phối dự đoán** và log score có thể phân biệt chúng dù sai số của dự báo trung bình giống nhau.

### 7.4. Proper scoring rule, hiệu chuẩn và độ sắc nét

Một **proper scoring rule** được thiết kế sao cho, về kỳ vọng theo phân phối thật, báo cáo phân phối dự đoán đúng là lựa chọn tối ưu của người dự báo. Ví dụ:

| Loại dự báo | Chỉ số hữu ích | Ý nghĩa và lưu ý |
| --- | --- | --- |
| Phân phối dự đoán đầy đủ | **Log score/NLL** | Kiểm tra lượng xác suất dành cho kết quả thực; có thể nhạy với phần đuôi. |
| Phân phối liên tục | **CRPS** (continuous ranked probability score) | So toàn bộ CDF dự báo với quan sát; cùng đơn vị với biến mục tiêu. |
| Xác suất nhị phân \(p_i\) | **Brier score**: \(\frac1n\sum_i(p_i-y_i)^2\) | Nhỏ hơn tốt hơn; đo sai lệch xác suất cho nhãn 0/1. |
| Xác suất nhị phân hoặc đa lớp | **Log loss/cross-entropy** | Trừng phạt dự báo quá tự tin nhưng sai, cần xử lý giá trị 0 theo thực tiễn số. |
| Khoảng dự đoán ở mức \(1-\alpha\) | **Tỷ lệ bao phủ** và độ rộng | Khoảng không nên chỉ “rộng cho chắc”; phải so cả độ rộng và độ bao phủ. |

**Hiệu chuẩn (calibration)** hỏi dự đoán xác suất có khớp tần suất thực tế không: ví dụ trong các ca được dự báo xác suất sự kiện khoảng 0,7, tần suất xảy ra sự kiện có gần 70% không? **Độ sắc nét (sharpness)** mô tả mức độ tập trung của phân phối dự đoán. Phân phối càng sắc nét nhưng sai hiệu chuẩn có thể gây thiệt hại.

Đối với sự kiện hiếm, cần đánh giá **cỡ mẫu trong từng nhóm xác suất** và khoảng bất định; đồ thị calibration có thể rất nhiễu nếu chỉ có vài trường hợp dương.

### 7.5. Posterior predictive check và parametric bootstrap

Thay vì chỉ tính một thống kê trên mẫu, ta có thể so dữ liệu quan sát với các **bản dữ liệu được mô phỏng từ mô hình đã khớp**:

1. Chọn đại lượng kiểm tra \(T(y)\): số lượng zero, cực đại, phương sai, độ lệch, tỷ lệ vượt ngưỡng hoặc tương quan theo thời gian.
2. Sinh các bộ dữ liệu tái lập có cùng số quan sát và cấu trúc quan trọng như dữ liệu ban đầu.
3. Tính \(T(y^{\mathrm{rep}})\) ở từng bộ và so với \(T(y^{\mathrm{obs}})\).
4. Xem sai lệch có hệ thống, không chỉ hỏi “p-value có dưới 0,05 không”.

Trong mô hình Bayesian, **posterior predictive** tính cả bất định tham số bằng cách lấy \(\theta\) từ phân phối hậu nghiệm rồi sinh \(y^{\mathrm{rep}}\mid\theta\). Trong cách **parametric bootstrap** thường dùng, ta mô phỏng theo tham số đã ước lượng và có thể **khớp lại tham số trên mỗi mẫu mô phỏng** tùy mục tiêu kiểm định. Hai quy trình này không hoàn toàn giống nhau; posterior predictive p-value cũng không mặc nhiên có phân phối đều như p-value của một phép kiểm định cổ điển chuẩn.

Để đánh giá ngoài mẫu, phải sinh dự báo cho **dữ liệu chưa dùng fit mô hình**. Posterior predictive check trên train rất có ích để phát hiện sai lệch mô hình, nhưng không thay thế phép kiểm tra khái quát hóa.

## 8. Ví dụ tính tay: số yêu cầu hỗ trợ mỗi giờ

Giả sử trong **12 giờ liên tiếp** ta ghi được số yêu cầu hỗ trợ:

~~~text
Giờ:       1  2  3  4  5  6  7  8  9 10 11 12
Số yêu cầu 0  1  0  2  0  5  1  0  6  0  1  8
~~~

Đây là **dữ liệu giả định cho học tập**, không phải quan sát của một hệ thống thực. Ta đặt câu hỏi: **một phân phối Poisson có cùng tham số \(\lambda\) cho mọi giờ có phải mô tả hợp lý không?**

### 8.1. Tính trung bình và phương sai

Số quan sát \(n=12\), tổng số yêu cầu:

\[
\sum_i y_i=24,\qquad \overline y=24/12=2.
\]

Tổng bình phương:

\[
\sum_i y_i^2
=0+1+0+4+0+25+1+0+36+0+1+64
=132.
\]

Phương sai mẫu (mẫu số \(n-1\)):

\[
s^2=\frac{\sum_i y_i^2-n\overline y^2}{n-1}
=\frac{132-12\cdot 2^2}{11}
=\frac{84}{11}\approx 7{,}636.
\]

Tỷ số phân tán:

\[
\widehat D=\frac{s^2}{\overline y}
=\frac{84/11}{2}
=\frac{42}{11}
\approx 3{,}818.
\]

Nếu Poisson thuần đúng, giá trị lý thuyết phải có \(\operatorname{Var}(Y)=E[Y]=\lambda\). Tỷ số mẫu **cao hơn 1 rõ rệt** gợi ý phân tán lớn hơn dự kiến, nhưng chỉ có 12 quan sát nên chưa đủ để khẳng định nguyên nhân.

### 8.2. So sánh tần suất zero

Số giờ không có yêu cầu là **5 trên 12**, tức:

\[
\widehat P(Y=0)=\frac5{12}\approx 41{,}7\%.
\]

Với Poisson có \(\hat\lambda=\overline y=2\), xác suất zero lý thuyết:

\[
P(Y=0\mid\lambda=2)=e^{-2}\approx 0{,}1353.
\]

Nếu coi các giờ là những lần thử cùng phân phối, số giờ zero kỳ vọng ở 12 giờ là:

\[
12e^{-2}\approx 1{,}62.
\]

Đối chiếu mô tả:

| Đại lượng | Quan sát | Poisson với \(\hat\lambda=2\) |
| --- | ---: | ---: |
| Trung bình số yêu cầu/giờ | 2 | 2 |
| Phương sai (mẫu so với lý thuyết) | \(\approx7{,}636\) | 2 |
| Tỷ lệ zero | \(5/12\approx41{,}7\%\) | \(e^{-2}\approx13{,}5\%\) |
| Số giờ zero trong 12 giờ | 5 | Kỳ vọng khoảng 1,62 |
| Số yêu cầu lớn nhất | 8 | Cần kiểm tra xác suất đuôi theo mô hình |

Phần **trung bình khớp hoàn hảo** là hệ quả tự nhiên của ước lượng \(\lambda\) bằng trung bình mẫu. Điều đó không đủ để xác nhận phân phối phù hợp. Đồng thời, 12 giờ liên tiếp có thể phụ thuộc nhau: nhiều giờ zero và vài giờ tải rất cao có thể phản ánh **sự cố theo cụm hoặc khác biệt giữa giờ**.

### 8.3. Có nên đổi sang Negative Binomial?

Một tham số hóa phổ biến của Negative Binomial cho dữ liệu đếm là:

\[
\mathbb E[Y]=\mu,\qquad
\operatorname{Var}(Y)=\mu+\frac{\mu^2}{k},
\quad k>0.
\]

Ở đây \(k\) là tham số phân tán hay **size/shape** theo quy ước; \(k\) càng lớn, quan hệ trung bình–phương sai càng gần Poisson khi \(\mu\) giữ cố định.

Một ước lượng **phương pháp moment** minh họa, khi \(s^2>\overline y>0\):

\[
\hat k=\frac{\overline y^2}{s^2-\overline y}
=\frac4{84/11-2}
=\frac{22}{31}\approx 0{,}710.
\]

Với cách tham số hóa trong nhiều thư viện thống kê, nếu đặt:

\[
p=\frac{k}{k+\mu},
\]

thì có \(E[Y]=k(1-p)/p=\mu\) và \(P(Y=0)=p^k\). Thế số:

\[
\hat p=\frac{22/31}{22/31+2}
=\frac{11}{42}\approx0{,}262,
\]

\[
P_{\mathrm{NB}}(Y=0)
=\hat p^{\hat k}
\approx0{,}387.
\]

Theo phép khớp moment trên **cùng mẫu**, Negative Binomial gán xác suất zero khoảng **38,7%**, gần mức quan sát **41,7%** hơn Poisson 13,5%. Nhưng kết quả đó **không chứng minh** NB là cơ chế tạo dữ liệu thật: tham số được ước lượng từ cùng 12 điểm, cỡ mẫu rất nhỏ, và mô hình có thêm độ linh hoạt.

### 8.4. Có thể giải thích bằng mô hình khác không?

Cần kiểm tra các giả thuyết thay thế:

1. **Cường độ thay đổi theo giờ:** các giờ cao điểm có \(\lambda\) khác giờ thường; dùng Poisson regression với giờ/ngày hoặc mô hình cường độ thay đổi.
2. **Phụ thuộc theo thời gian:** yêu cầu đến thành cụm; cân nhắc cấu trúc phụ thuộc/chuỗi thời gian.
3. **Cơ chế zero riêng:** hệ thống đôi khi đóng hoặc không ghi nhận; cân nhắc mô hình hurdle/zero-inflated **nếu có căn cứ**, không suy ra chỉ từ việc có nhiều số 0.
4. **Negative Binomial:** thể hiện dị biệt ẩn hoặc quá phân tán của số đếm.
5. **Lỗi đo lường hoặc thay đổi đơn vị:** một số giờ có cửa sổ quan sát ngắn hơn, dữ liệu thiếu hoặc ghi trùng.

**Kết luận đúng mức:** mẫu có dấu hiệu **không phù hợp với Poisson đồng nhất đơn giản** theo phương sai và số zero. Chưa thể tuyên bố một phân phối thay thế thắng tuyệt đối; cần thêm dữ liệu, kiểm tra chuỗi thời gian và so sánh dự báo trên thời kỳ chưa dùng fit.

## 9. Thiết kế đánh giá: đừng biến tập kiểm thử thành tập huấn luyện

Chất lượng mô hình trong dữ liệu huấn luyện chịu ảnh hưởng của việc đã dùng chính dữ liệu đó để **chọn phân phối và ước lượng tham số**. Để xem mô hình có khái quát hóa, cần đánh giá trên các quan sát chưa từng quyết định cách fit.

### 9.1. Vai trò của ba tập

| Tập | Mục đích hợp lệ | Điều không nên làm |
| --- | --- | --- |
| **Train** | Khám phá cấu trúc, ước lượng tham số và khớp các phép biến đổi. | Xem điểm train như một phép đánh giá dự báo độc lập. |
| **Validation** | Lựa chọn họ phân phối, đặc trưng, phương pháp fit hoặc ngưỡng theo quy trình đã định trước. | Dùng làm số đánh giá cuối mà không nêu quá trình lựa chọn mô hình trên tập này. |
| **Test** | Kiểm tra cuối cùng sau khi đã chốt ứng viên và cách đánh giá. | Xem kết quả test rồi liên tục đổi mô hình cho tới khi đạt điểm mong muốn. |

Nếu dữ liệu là chuỗi thời gian, phải cân nhắc **chia theo thời gian**: giai đoạn cũ để fit, giai đoạn giữa để chọn mô hình và giai đoạn mới nhất để kiểm tra. Nếu nhiều quan sát thuộc cùng khách hàng, thiết bị hoặc lớp học, cần xét **chia theo nhóm** để tránh mức phụ thuộc vượt từ train sang test.

Trong một dự án thời gian thực, chỉ nên dùng những biến sẵn có **tại thời điểm dự báo**. Dự báo số yêu cầu giờ 10 không thể dùng tổng yêu cầu cuối ngày hoặc thống kê tính cả các giờ sau 10; đó là **rò rỉ dữ liệu từ tương lai (data leakage)**.

### 9.2. Chọn thiết kế kiểm tra theo mục đích

- **Dữ liệu độc lập, phân phối không thay đổi:** chia ngẫu nhiên có thể phù hợp nếu thực sự có căn cứ về tính độc lập.
- **Dữ liệu theo thời gian:** đánh giá thời điểm đến sau; có thể dùng rolling-origin evaluation khi cần nhiều đợt.
- **Nhiều bản ghi theo nhóm:** chia theo khách hàng, học viên hoặc thiết bị phù hợp với kiểu đối tượng sẽ gặp khi vận hành.
- **Dữ liệu có kết quả quan sát trễ:** chừa một khoảng thời gian hợp lý để tránh nhãn chưa tồn tại tại thời điểm mô phỏng huấn luyện.
- **Nghiên cứu độ phù hợp của một phân phối trên cùng mẫu:** kiểm định có tham số fit từ mẫu phải dùng cách hiệu chuẩn p-value thích hợp; không nên chỉ gắn nhãn “test” cho thống kê tính trên chính train.

Không có một kiểu split tối ưu cho mọi bài toán. Một mẫu kiểm thử theo thời gian không bảo đảm độc lập nếu vẫn cùng người hoặc cùng sự cố; chia theo nhóm cũng chưa bảo đảm không có drift.

### 9.3. Kết quả nên báo kèm độ bất định

Một chênh lệch NLL nhỏ giữa hai mô hình có thể chỉ là dao động của dữ liệu kiểm tra. Nên báo:

1. Số quan sát và cách tạo train/validation/test.
2. Metric trung bình và, khi phù hợp, độ bất định bằng bootstrap hoặc phương pháp theo thiết kế.
3. Chênh lệch metric trên **cùng các quan sát**, thay vì hai trung bình từ hai mẫu khác nhau.
4. Độ phù hợp tại vùng quan trọng như zero, cực trị, nhóm người dùng và thời điểm cao tải.
5. Giới hạn: cỡ mẫu, các giả định không kiểm tra trực tiếp được và thay đổi môi trường vận hành.

Với dữ liệu phụ thuộc theo thời gian, bootstrap lấy từng dòng độc lập có thể đánh giá sai bất định; cân nhắc block bootstrap hoặc phương pháp ước lượng phù hợp. Không nên dùng một kết quả p-value “không có ý nghĩa” làm bằng chứng hai mô hình tương đương.

## 10. Python minh họa: so Poisson và Negative Binomial ngoài mẫu

Ví dụ sau dùng **dữ liệu tổng hợp giả lập** để người học có thể thực hành mà không cần truy cập dữ liệu cá nhân. Các bước là:

1. Sinh một chuỗi số đếm thử nghiệm từ Negative Binomial; chỉ dùng để có dữ liệu ví dụ.
2. Tách riêng train, validation và test.
3. Ước lượng Poisson bằng trung bình train.
4. Nếu phương sai train lớn hơn trung bình, ước lượng Negative Binomial bằng phương pháp moment.
5. Chọn ứng viên có NLL thấp hơn **trên validation**.
6. Tính một lần NLL, tỷ lệ zero và randomized PIT trên test cho ứng viên đã chọn.

Khi áp dụng cho dữ liệu thật, **không cần biết trước phân phối tạo dữ liệu**; chính việc giả định dạng phân phối và đánh giá là công việc phải làm. Dữ liệu tổng hợp trong code **không** có nghĩa mọi trường hợp thực tế đều tuân theo Negative Binomial.

~~~python
import numpy as np
from scipy import stats


SEED = 2026
rng = np.random.default_rng(SEED)

# Dữ liệu giả lập: Negative Binomial với size=2, p=0.5
# Trung bình lý thuyết = 2, phương sai lý thuyết = 4.
counts = rng.negative_binomial(n=2, p=0.5, size=240)
train = counts[:160]
validation = counts[160:200]
test = counts[200:]

# Chỉ khớp tham số từ train.
mean_train = float(np.mean(train))
variance_train = float(np.var(train, ddof=1))
if mean_train <= 0:
    raise ValueError("Trung bình train cần dương trong ví dụ này")

candidates = {
    "poisson": stats.poisson(mu=mean_train),
}

if variance_train > mean_train:
    # Tham số hóa NB: Var(Y) = mu + mu^2 / size.
    size_nb = mean_train**2 / (variance_train - mean_train)
    prob_nb = size_nb / (size_nb + mean_train)
    candidates["negative_binomial"] = stats.nbinom(
        n=size_nb, p=prob_nb
    )
else:
    print("Train chưa thể khớp NB bằng phương pháp moment overdispersed")

# Negative log score: nhỏ hơn là tốt hơn trên cùng tập validation.
validation_nll = {
    name: float(-np.mean(distribution.logpmf(validation)))
    for name, distribution in candidates.items()
}
selected_name = min(validation_nll, key=validation_nll.get)
selected_distribution = candidates[selected_name]

# Chỉ xem test sau khi chọn dựa trên validation.
test_nll = float(-np.mean(selected_distribution.logpmf(test)))
observed_zero_rate = float(np.mean(test == 0))
predicted_zero_rate = float(selected_distribution.pmf(0))

# Randomized probability integral transform cho biến rời rạc:
# U = F(Y - 1) + V * P(Y), với V ~ Uniform(0, 1) độc lập.
uniform_draws = rng.uniform(size=len(test))
pit = (
    selected_distribution.cdf(test - 1)
    + uniform_draws * selected_distribution.pmf(test)
)
pit_bin_counts, _ = np.histogram(pit, bins=np.linspace(0, 1, 11))

print("Train mean:", mean_train, "variance:", variance_train)
print("Validation NLL:", validation_nll)
print("Selected on validation:", selected_name)
print("Test NLL:", test_nll)
print("Zero rate observed:", observed_zero_rate)
print("Zero probability predicted:", predicted_zero_rate)
print("Randomized PIT counts in 10 equal-width bins:", pit_bin_counts)
~~~

**Phụ thuộc môi trường:** mã dùng NumPy và SciPy, cần cài đặt phiên bản tương thích và lưu lại phiên bản khi muốn tái lập. **Trong bài học này mã chỉ là ví dụ để chạy thử; không có kết quả thực thi được công bố.** Những con số in ra phụ thuộc dữ liệu giả lập và môi trường chạy thực tế.

### 10.1. Đọc kết quả code như thế nào?

- **Mean/variance của train:** nếu phương sai lớn hơn trung bình, NB theo phương pháp moment có tham số hợp lệ; nếu không, code chỉ so Poisson trong danh sách ứng viên của ví dụ, không chứng minh Poisson đúng.
- **Validation NLL:** chọn theo tiêu chí đã định; không dựa vào test để quyết định phân phối.
- **Test NLL:** kết quả đánh giá ứng viên đã chốt; một lần chạy không đủ đại diện cho mọi mẫu tương lai.
- **Tỷ lệ zero:** kiểm tra một đặc tính trực quan mà nghiệp vụ có thể quan tâm; không thay thế NLL hoặc phân tích điều kiện khác.
- **Randomized PIT:** với một phân phối dự báo đúng cho quan sát rời rạc và các điều kiện liên quan, giá trị randomized PIT có xu hướng đồng đều trên \([0,1]\). Histogram 10 nhóm lý tưởng có tần suất gần nhau, nhưng 40 điểm test sẽ có dao động lớn.

Không được suy luận rằng “PIT không phẳng nên mô hình chắc chắn sai” từ một tập nhỏ. Vì tham số được ước lượng, phân phối PIT hữu hạn mẫu có thể có sai lệch; thêm vào đó, PIT đồng đều **theo phân phối gộp** chưa chứng minh dự báo đúng ở từng nhóm hoặc từng thời điểm. Nếu các quan sát phụ thuộc, kiểm tra cả **phụ thuộc giữa các PIT theo thời gian**.

### 10.2. Vì sao dùng randomized PIT với số đếm?

Với phân phối liên tục có CDF \(F\) đúng và \(Y\sim F\), biến \(U=F(Y)\) có phân phối Uniform(0,1) theo những điều kiện thích hợp. Nhưng với **phân phối rời rạc**, \(F(Y)\) nằm trên các bậc rời rạc, nên thường **không phân phối đều** ngay cả khi mô hình đúng.

Với số đếm nguyên:

\[
U=F(Y-1)+V\left[F(Y)-F(Y-1)\right],
\qquad V\sim\operatorname{Uniform}(0,1),
\]

và \(V\) độc lập với \(Y\). Vì \(F(Y)-F(Y-1)=P(Y)\), công thức chính là thứ đã lập trình. Bước ngẫu nhiên hóa giúp giá trị trải trên từng đoạn CDF của biến rời rạc. Cần lưu seed nếu muốn so lại kết quả biểu đồ.

### 10.3. Một giới hạn quan trọng của phương pháp moment

Phương pháp moment trong code **không phải MLE**; nó giải hệ phương trình trung bình–phương sai để lấy tham số. Không được dùng công thức AIC/BIC dựa trên log-likelihood tại MLE rồi tự gọi kết quả phương pháp moment là AIC/BIC chuẩn của mô hình mà không kiểm tra điều kiện. Trong ứng dụng nghiêm túc, có thể so với cách fit Negative Binomial bằng MLE và cân nhắc độ ổn định khi tham số phân tán gần biên Poisson.

### 10.4. Làm gì nếu dữ liệu không phải i.i.d.?

Ví dụ giả lập ở trên độc lập theo thiết kế; dữ liệu thực có thể cần:

- **Poisson hoặc Negative Binomial regression:** tham số trung bình thay đổi theo biến ca, ngày, khối lượng công việc hoặc thời lượng quan sát.
- **Offset theo exposure:** nếu mỗi dòng đại diện cho thời lượng khác nhau, khi dùng liên kết log cho tốc độ đếm, đưa \(\log(\text{exposure})\) vào offset theo cấu hình mô hình thích hợp.
- **Mô hình có hiệu ứng nhóm:** thiết bị, lớp học hoặc khách hàng có mức cơ bản khác nhau.
- **Mô hình chuỗi thời gian:** khi có sự phụ thuộc đáng kể giữa các khoảng liên tiếp.
- **Mô hình zero-inflated hoặc hurdle:** nếu có lý do nghiệp vụ cho cơ chế nhiều zero riêng, không chỉ vì quan sát được một histogram lạ.

Sau khi bổ sung biến điều kiện, cần đánh giá **phần dư có điều kiện và dự báo có điều kiện**, thay vì quay lại chỉ xem một histogram gộp.

## 11. Quy trình đánh giá mô hình có thể dùng lại

~~~mermaid
flowchart TD
    A["Định nghĩa mục tiêu dự báo, đơn vị và support"] --> B["Chọn họ phân phối ứng viên và giả định"]
    B --> C["Kiểm tra dữ liệu, mốc thời gian, missingness"]
    C --> D["Thiết lập train / validation / test"]
    D --> E["Fit tham số và chẩn đoán trên train"]
    E --> F["Histogram, ECDF, Q-Q, phần dư, kiểm định phù hợp"]
    F --> G["So trên validation bằng score phù hợp"]
    G --> H["Chốt mô hình và kiểm tra test cuối"]
    H --> I["Phân tích hiệu chuẩn, đuôi, nhóm và drift"]
    I --> J{"Đủ điều kiện sử dụng?"}
    J -->|Có| K["Ghi phạm vi, phiên bản, kế hoạch theo dõi"]
    J -->|Không| L["Sửa giả định, dữ liệu, họ phân phối hoặc mục tiêu"]
    L --> B
~~~

Vòng lặp thiết kế giúp sửa mô hình khi có bằng chứng mới. Tuy nhiên, nếu dùng **test** để quyết định trở lại bước chọn họ phân phối rồi đánh giá tiếp trên chính test đó, dữ liệu test không còn độc lập về mặt lựa chọn mô hình. Khi phải phát triển thêm sau phát hiện lỗi trên test, cần dùng một **tập kiểm thử mới hoặc quy trình đánh giá lại phù hợp**, đồng thời ghi rõ phát hiện và thay đổi.

### 11.1. Mẫu bảng báo cáo chẩn đoán

| Hạng mục | Cần ghi gì? | Trạng thái ví dụ |
| --- | --- | --- |
| Bài toán và đơn vị | Dự báo gì, cho ai, trong khoảng thời gian nào? | Số yêu cầu hỗ trợ mỗi giờ; ví dụ giả định. |
| Nguồn dữ liệu | Thời kỳ, cỡ mẫu, quyền dùng, độ đầy đủ, cách xử lý thiếu. | Cần xác minh khi có dữ liệu thực. |
| Ứng viên | Poisson đồng nhất, NB, mô hình có điều kiện theo giờ. | Chưa chạy so sánh ngoài mẫu. |
| Giả định | Support, exposure, độc lập, tính ổn định, trung bình–phương sai. | Mẫu 12 giờ có dấu hiệu overdispersion. |
| Đồ thị | Histogram/ECDF/đồ thị theo thời gian, residual/PIT. | Chưa có biểu đồ dữ liệu thực. |
| Kiểm định | Tên, \(H_0\), cách fit tham số, hiệu chỉnh p-value nếu cần. | Không tự tạo p-value từ ví dụ. |
| Điểm dự báo | NLL/CRPS/Brier hoặc metric phù hợp trên validation/test. | Chờ chạy thí nghiệm. |
| Độ bất định | Khoảng tin cậy hoặc biến động theo đợt, nhóm, thời gian. | Chờ đủ mẫu. |
| Quyết định | Giữ, thay mô hình, thu thập thêm dữ liệu hay chưa triển khai. | Cần thêm dữ liệu và kiểm tra phụ thuộc. |

Không nên ghi “PASS” chỉ vì \(p>0,05\) hoặc vì một mô hình có AIC nhỏ nhất. Quyết định phải kết hợp **mục tiêu, mức sai khác, chi phí của dự báo sai, khả năng vận hành và bằng chứng ngoài mẫu**.

## 12. Những nhầm lẫn phổ biến

| Nhận định sai hoặc chưa đủ | Vì sao có vấn đề? | Cách xử lý |
| --- | --- | --- |
| “p-value lớn hơn 0,05 chứng minh dữ liệu tuân theo Normal.” | Không bác bỏ \(H_0\) không phải chứng minh \(H_0\) đúng; kiểm định có thể thiếu sức mạnh. | Xem Q–Q plot, ý nghĩa sai lệch, cỡ mẫu, mục đích sử dụng. |
| “p-value dưới 0,05 nghĩa là mô hình vô dụng.” | Sai lệch nhỏ có thể được phát hiện với dữ liệu lớn mà không ảnh hưởng quyết định. | Đo kích thước sai lệch và metric dự báo ngoài mẫu. |
| “Trung bình dự báo đúng nên phân phối dự báo đúng.” | Mô hình có thể sai phương sai, số zero, đuôi hoặc phụ thuộc. | Kiểm tra phân phối đầy đủ và những đặc tính quan trọng. |
| “Dữ liệu là số đếm nên chắc chắn Poisson.” | Poisson đơn giản có quan hệ trung bình–phương sai cụ thể và giả định khác. | Xem exposure, overdispersion, phụ thuộc, nhiều nhóm, zero. |
| “Phương sai mẫu lớn hơn trung bình là bằng chứng chắc chắn zero inflation.” | Quá phân tán có nhiều nguyên nhân; mẫu nhỏ gây dao động. | Kiểm tra cơ chế thực tế, nhóm, thời gian và mô hình cạnh tranh. |
| “Histogram đẹp nghĩa là các quan sát độc lập.” | Histogram không thể hiện thứ tự hay tương quan giữa các dòng. | Xem chuỗi thời gian, ACF và cấu trúc nhóm. |
| “Dữ liệu mục tiêu không Normal nên mọi hồi quy tuyến tính sai.” | Giả định về phần dư có điều kiện khác với phân phối biên của mục tiêu. | Kiểm tra mô hình, phần dư và mục tiêu suy luận thực tế. |
| “Khớp tham số Normal từ mẫu rồi dùng p-value K–S chuẩn như đã biết tham số.” | Phân phối tham chiếu kiểm định có thể bị thay đổi vì tham số được ước lượng. | Dùng cách hiệu chỉnh phù hợp hoặc parametric bootstrap. |
| “AIC nhỏ nhất chứng minh mô hình thật.” | AIC là tiêu chí so sánh tương đối trong tập ứng viên và điều kiện nhất định. | Báo khác biệt AIC, điều kiện so sánh, đánh giá ngoài mẫu. |
| “NLL train thấp là bảo đảm tổng quát hóa tốt.” | Mô hình linh hoạt có thể overfit train. | Chọn trên validation, kiểm tra test giữ riêng. |
| “Kết quả ước lượng ở mỗi nhóm đều tốt vì NLL chung tốt.” | Điểm tổng có thể che sai khác ở nhóm hiếm hoặc lúc tải cao. | Báo calibration, lỗi đuôi và phân nhóm đủ mẫu. |
| “Một p-value tính sau khi xem nhiều giả thuyết vẫn giống phép thử định trước.” | Chọn giả thuyết theo dữ liệu gây sai lệch lựa chọn và tăng rủi ro phát hiện giả. | Ghi rõ kiểm tra khám phá, số phép thử, dữ liệu xác nhận riêng. |
| “Tất cả điểm nằm trong khoảng dự đoán 90% càng tốt.” | Khoảng quá rộng có thể bao phủ 100% nhưng không hữu ích. | Đánh giá cả độ bao phủ, độ rộng và proper scoring rule. |
| “Bảng kết quả có nhiều chữ số thập phân nghĩa là chính xác.” | Độ chính xác số học không phải độ tin cậy thống kê. | Báo độ bất định, số quan sát, độ ổn định và giới hạn ngoại suy. |

## 13. Checklist trước khi chấp nhận một mô hình xác suất

**Xác nhận bài toán**

- [ ] Biến mục tiêu, đơn vị, khoảng thời gian, support và sự kiện cần đánh giá được định nghĩa rõ.
- [ ] Biết mô hình dự báo phân phối biên \(p(y)\) hay phân phối có điều kiện \(p(y\mid x)\).
- [ ] Có mô hình cơ sở hoặc phương án đơn giản để so sánh, không chỉ một họ phân phối duy nhất.

**Xác nhận dữ liệu và giả định**

- [ ] Đã kiểm tra dữ liệu thiếu, loại trừ, dữ liệu bị kiểm duyệt, ghi trùng và sai đơn vị.
- [ ] Đã xác định các giả định về độc lập, tính ổn định, exposure và nhóm đối tượng.
- [ ] Đã so trung bình, phương sai, zero, đuôi và các phân nhóm quan trọng với dự kiến mô hình.
- [ ] Đã kiểm tra phần dư và mẫu theo thời gian nếu mục đích đòi hỏi.

**Xác nhận cách kiểm định**

- [ ] Mọi kiểm định có \(H_0\), điều kiện áp dụng, thống kê và cách suy luận rõ ràng.
- [ ] Nếu tham số ước lượng từ mẫu, phân phối tham chiếu của kiểm định đã được hiệu chỉnh khi cần.
- [ ] Không diễn giải “không bác bỏ” là “đã chứng minh đúng”.
- [ ] Kết quả được hiểu cùng quy mô ảnh hưởng và hệ quả nghiệp vụ, không chỉ ngưỡng 0,05.

**Xác nhận đánh giá ngoài mẫu**

- [ ] Train/validation/test được chia phù hợp với thời gian, nhóm và độ trễ nhãn.
- [ ] Phân phối, đặc trưng, biến đổi và tham số không được chọn bằng cách nhìn test lặp lại.
- [ ] Đã dùng metric phản ánh phân phối dự báo như NLL/CRPS/Brier trong đúng phạm vi.
- [ ] Đã kiểm tra hiệu chuẩn, phần đuôi, nhóm quan trọng, độ bất định và rủi ro drift.
- [ ] Có mô tả những kết quả chưa đủ bằng chứng, phương án cải tiến và điều kiện triển khai.

Một bảng checklist là công cụ kiểm tra quy trình, **không thay thế** thẩm định mô hình cho những quyết định rủi ro cao.

## 14. Bài tập tự kiểm tra

### Bài A — Nhận diện giả định

Chọn phân phối ứng viên phù hợp và nêu ít nhất hai giả định cần kiểm tra trong từng trường hợp:

1. Số lần nhấp của mỗi người trong một phiên.
2. Một học viên hoàn thành (1) hoặc không hoàn thành (0) khóa học.
3. Thời gian dương để xử lý một yêu cầu.
4. Tỷ lệ đạt chuẩn liên tục nằm trong khoảng \((0,1)\).

**Câu hỏi mở:** Nếu một người có nhiều phiên, giả định độc lập giữa mọi dòng có đáng tin không?

### Bài B — Tính tay Poisson

Với mẫu số yêu cầu theo giờ:

~~~text
0, 1, 0, 2, 0, 5, 1, 0, 6, 0, 1, 8
~~~

Hãy tính \(n\), tổng, trung bình, phương sai mẫu, tỷ số \(s^2/\overline y\), tỷ lệ quan sát bằng 0 và xác suất zero theo Poisson \(\hat\lambda=\overline y\). Nêu **hai lời giải thích khác** cho độ phân tán cao ngoài việc chọn một phân phối số đếm khác.

### Bài C — Chi-bình phương với xác suất đã biết

Giả sử một mô hình phân loại kết quả thành **ba nhóm**, có xác suất đã biết trước khi quan sát:

\[
(p_1,p_2,p_3)=(0{,}25,\ 0{,}25,\ 0{,}50).
\]

Trong 100 quan sát độc lập, thấy các tần số \((O_1,O_2,O_3)=(32,18,50)\). Tính \(E_j\), thống kê \(\chi^2\), bậc tự do nếu không ước lượng tham số nào từ mẫu, rồi so với ngưỡng tham chiếu khoảng **5,991** ở mức 5% cho hai bậc tự do. Có thể kết luận mô hình chắc chắn đúng không?

### Bài D — AIC và BIC

Hai mô hình A, B được fit bằng MLE trên **cùng 100 quan sát và cùng định nghĩa likelihood**:

| Mô hình | Số tham số \(k\) | Log-likelihood train tại MLE |
| --- | ---: | ---: |
| A | 2 | −120 |
| B | 4 | −117 |

Tính AIC và BIC (dùng \(\ln100\approx4{,}6052\)). Mô hình nào được ưu tiên theo từng tiêu chí? Vì sao hai tiêu chí có thể bất đồng?

### Bài E — Đọc kết quả kiểm định

Nhóm 1 kiểm tra sai số mô hình với Shapiro–Wilk và nhận \(p=0{,}18\). Nhóm 2 có dữ liệu lớn hơn, nhận \(p=0{,}001\) nhưng đồ thị Q–Q chỉ lệch nhẹ ở phần giữa. Có thể kết luận nhóm 1 có sai số Normal “đúng tuyệt đối” và nhóm 2 “không thể dùng mô hình” không? Những yếu tố nào cần xem tiếp?

### Bài F — Sai khi kiểm định K–S

Một người lấy cùng 500 điểm dữ liệu để (i) ước lượng \(\hat\mu,\hat\sigma\) cho Normal và (ii) gọi kiểm định K–S chuẩn với CDF Normal vừa fit, rồi dùng p-value như thể \(\mu,\sigma\) được biết trước. Hãy nêu lỗi phương pháp và cách hiệu chỉnh phù hợp.

### Bài G — So xác suất nhị phân

Kết quả thực là \(y=0\). Mô hình A báo \(P(Y=1)=0{,}9\), mô hình B báo \(P(Y=1)=0{,}3\).

1. Tính Brier score \((p-y)^2\) của từng mô hình trên quan sát này.
2. Tính negative log score \(-\log P(Y=y)\) theo log tự nhiên, làm tròn 3 chữ số.
3. Mô hình nào được đánh giá tốt hơn trên quan sát này? Có thể kết luận nó tốt hơn trên mọi dữ liệu không?

### Bài H — Phân phối biên và điều kiện

Một trung tâm có hai loại ca: ban ngày trung bình 7 yêu cầu/giờ, ban đêm trung bình 1 yêu cầu/giờ. Mô hình dùng **một tham số Poisson chung** cho cả hai ca. Histogram gộp có dấu hiệu overdispersion. Hãy nêu:

1. Một nguyên nhân hợp lý cho sai lệch.
2. Một mô hình có điều kiện cần thử.
3. Chỉ số và cách chia dữ liệu nên dùng để so sánh.

### Bài I — Tính độc lập và PIT

Một mô hình số đếm có histogram và tỷ lệ zero gần đúng trên toàn mẫu, nhưng giá trị dự báo sai liên tiếp trong nhiều ngày. Điều gì có thể bị bỏ sót? Tại sao không thể yêu cầu CDF thường \(F(Y)\) của số đếm rời rạc phải luôn có phân phối Uniform(0,1)?

## 15. Gợi ý đáp án và giải thích

**Bài A.** (1) Poisson hoặc NB có điều kiện; kiểm tra khoảng quan sát, trung bình–phương sai và dị biệt theo người. (2) Bernoulli, hoặc mô hình xác suất có điều kiện như logistic; kiểm tra định nghĩa nhãn và phụ thuộc nếu cùng người xuất hiện nhiều lần. (3) Exponential, Gamma hoặc Lognormal; kiểm tra support, độ lệch, đuôi và kiểm duyệt thời gian. (4) Beta nếu thực sự nằm trong khoảng mở; kiểm tra khối lượng ở đúng 0 hoặc 1 và cơ chế đo. Nhiều phiên cùng người có thể **phụ thuộc**, cần chia theo người hoặc mô hình hóa hiệu ứng người khi phù hợp.

**Bài B.** \(n=12\), tổng \(24\), trung bình \(2\), \(\sum y_i^2=132\), phương sai mẫu \(84/11\approx7{,}636\), tỷ số \(42/11\approx3{,}818\), có 5 giờ zero nên tỷ lệ \(5/12\approx41{,}7\%\). Với \(\lambda=2\), \(P(Y=0)=e^{-2}\approx13{,}53\%\). Hai lời giải thích ngoài thay họ phân phối: **cường độ khác nhau theo giờ** và **các giờ có tương quan do sự kiện diễn ra theo cụm**. Cũng cần kiểm tra lỗi ghi nhận hoặc thời lượng quan sát khác nhau.

**Bài C.** \(E=(25,25,50)\).

\[
\chi^2=\frac{(32-25)^2}{25}
+\frac{(18-25)^2}{25}
+\frac{(50-50)^2}{50}
=\frac{49}{25}+\frac{49}{25}=3{,}92.
\]

Nếu các giả định kiểm định thích hợp và xác suất đã biết trước, bậc tự do bằng \(3-1=2\). Vì \(3{,}92<5{,}991\), **không bác bỏ** mô hình ở mức 5%. Không được kết luận mô hình chắc chắn đúng; chỉ là mẫu hiện tại chưa cho thấy sai lệch đủ lớn theo phép kiểm định này.

**Bài D.** Với mô hình A:

\[
\operatorname{AIC}_A=2\cdot2-2(-120)=244,
\]

\[
\operatorname{BIC}_A=2\ln100-2(-120)
\approx249{,}21.
\]

Với mô hình B:

\[
\operatorname{AIC}_B=2\cdot4-2(-117)=242,
\]

\[
\operatorname{BIC}_B=4\ln100-2(-117)
\approx252{,}42.
\]

**AIC ưu tiên B**, **BIC ưu tiên A** theo các giá trị đã cho. BIC phạt số tham số mạnh hơn trong ví dụ \(n=100\); hai tiêu chí nhằm vào mục tiêu đánh giá khác nhau. Cần xem độ phù hợp với câu hỏi nghiên cứu và điểm dự báo ngoài mẫu.

**Bài E.** Không thể khẳng định như vậy. \(p=0{,}18\) chỉ nghĩa là chưa có bằng chứng đủ mạnh để bác bỏ giả định Normal theo kiểm định đã dùng; \(p=0{,}001\) cho thấy không tương thích với giả định theo phép kiểm định, nhưng mức sai lệch thực tiễn còn phụ thuộc mẫu, phần đuôi, mô hình và mục tiêu. Cần xem Q–Q plot, cỡ mẫu, phụ thuộc, ngoại lệ, điều kiện hồi quy, độ ổn định của ước lượng và chất lượng dự báo.

**Bài F.** Đã **ước lượng tham số từ cùng mẫu**, làm thay đổi phân phối tham chiếu của thống kê K–S so với giả thuyết liên tục và CDF đã biết trước. Có thể dùng hiệu chỉnh Lilliefors trong trường hợp thích hợp hoặc parametric bootstrap: sinh mẫu dưới mô hình Normal đã fit, **ước lượng lại** tham số trên từng mẫu mô phỏng và tính lại thống kê để xác định phân phối tham chiếu. Đồng thời kiểm tra phụ thuộc và khác biệt thực tiễn.

**Bài G.** Vì \(y=0\), Brier A = \(0{,}9^2=0{,}81\); Brier B = \(0{,}3^2=0{,}09\). Xác suất của kết quả thực theo A là \(0{,}1\), theo B là \(0{,}7\). Do đó NLL A = \(-\ln0{,}1\approx2{,}303\), NLL B = \(-\ln0{,}7\approx0{,}357\). **B tốt hơn trên quan sát này**, không chứng minh B tốt hơn trên toàn bộ phân phối hoặc mọi thời kỳ.

**Bài H.** Trộn hai ca có \(\lambda\) khác nhau có thể tạo quá phân tán ở dữ liệu gộp ngay cả khi từng ca gần Poisson. Nên thử **Poisson regression có biến loại ca** hoặc tham số riêng cho từng ca; nếu vẫn quá phân tán có thể thử NB. So sánh NLL và dự báo số zero/đuôi **theo từng ca** trên dữ liệu tương lai, với cách chia phản ánh thời gian và những nhóm phụ thuộc.

**Bài I.** Có thể tồn tại **phụ thuộc thời gian hoặc drift**, vốn không thể phát hiện đầy đủ từ histogram gộp. Cần xem phần dư và ACF/PIT theo thứ tự thời gian, cùng chẩn đoán phù hợp. Với số đếm, \(F(Y)\) chỉ nhận các giá trị bậc thang, không liên tục đều; randomized PIT cần thêm biến ngẫu nhiên trong khoảng bước nhảy CDF để tạo phép kiểm tra Uniform thích hợp cho phân phối rời rạc.

## 16. Ghi nhớ

- **Độ phù hợp không phải một con số duy nhất:** cần xem giả định, hình dạng phân phối, độ phù hợp có điều kiện và chất lượng dự báo ngoài mẫu.
- **Kiểm tra support, đơn vị quan sát, exposure, độc lập và tính ổn định** trước khi chọn kiểm định phức tạp.
- **Histogram, ECDF, Q–Q plot, phần dư và kiểm tra theo thời gian** bổ sung cho nhau; không có một đồ thị hay kiểm định nào đủ trả lời mọi câu hỏi.
- **p-value nhỏ** là bằng chứng không tương thích với giả thuyết dưới điều kiện kiểm định; **p-value lớn không chứng minh giả thuyết đúng**.
- **Poisson có trung bình bằng phương sai**, còn Negative Binomial có thể biểu diễn overdispersion; cần điều tra dị biệt theo nhóm, phụ thuộc và cơ chế tạo zero trước khi chọn họ phân phối.
- **Likelihood trên train, AIC/BIC và NLL trên test có vai trò khác nhau.** Không lựa chọn mô hình bằng cách nhìn tập kiểm thử lặp lại.
- **Hiệu chuẩn, điểm dự báo và độ bất định phải gắn với quyết định thực tế.** Nếu sai số ở phần đuôi gây hậu quả lớn, cần đánh giá riêng phần đuôi.
- Trong module **AI_MACHINE_LEARNING**, đánh giá giả định phân phối giúp phân biệt một mô hình “khớp dữ liệu cũ” với một mô hình **đáng tin cậy khi ra quyết định trên dữ liệu mới**, và cho biết khi nào cần quay lại bài toán, dữ liệu, đặc trưng hoặc họ mô hình.
