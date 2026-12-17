# Filter method theo tương quan, kiểm định và mutual information

Giả sử bạn có dữ liệu khách hàng với hàng trăm cột: tuổi, số lần đăng nhập, tổng chi tiêu, vùng địa lý, loại thiết bị, số lần khiếu nại và nhiều biến được tạo từ nhật ký. Mục tiêu là dự đoán khách hàng có rời bỏ dịch vụ hay không. Trước khi thử mọi mô hình, ta muốn biết **đặc trưng nào có tín hiệu liên hệ với biến mục tiêu**, đặc trưng nào gần như không cung cấp thông tin, và những cột nào đang đo gần như cùng một điều.

**Filter method** là nhóm phương pháp chọn đặc trưng bằng cách chấm điểm từng đặc trưng dựa trên một tiêu chí thống kê hoặc thông tin, rồi giữ lại những đặc trưng phù hợp. Các tiêu chí thường gặp gồm **tương quan**, **kiểm định giả thuyết** và **mutual information (MI — thông tin tương hỗ)**.

Điểm mạnh của filter method là nhanh, có thể đánh giá đặc trưng trước khi chọn một mô hình cụ thể, và hữu ích để sàng lọc tập dữ liệu nhiều chiều. Nhưng điểm số cao **không chứng minh quan hệ nhân quả**, không bảo đảm đặc trưng hữu ích khi kết hợp với các đặc trưng khác, và có thể đánh lừa nếu bỏ qua rò rỉ dữ liệu hoặc kiểm định nhiều lần.

Bài học thuộc chương **Chọn đặc trưng** của module **AI_MACHINE_LEARNING**. Module hướng đến việc chuyển vấn đề thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Filter method giúp giảm số chiều và hiểu tín hiệu ban đầu trước khi xây dựng, đánh giá mô hình.

Sau bài học, bạn có thể:

- Giải thích mục tiêu và giới hạn của filter method.
- Chọn phép đo tương quan hoặc kiểm định phù hợp với loại biến và bài toán.
- Phân biệt **độ lớn hiệu ứng**, **p-value** và **mutual information**.
- Dùng Pearson, Spearman, chi-square, ANOVA F và MI đúng điều kiện.
- Xếp hạng, loại bớt đặc trưng dư thừa và kiểm tra độ ổn định của lựa chọn.
- Đặt bước chọn đặc trưng trong pipeline/cross-validation để tránh data leakage.
- Đọc kết quả filter một cách thận trọng và xác minh bằng mô hình trên dữ liệu chưa thấy.

## 1. Filter method giải quyết vấn đề nào?

**Feature selection (chọn đặc trưng)** là chọn một tập con các biến đầu vào từ tập đặc trưng ban đầu. Mục tiêu có thể là:

- Giảm số chiều, bộ nhớ và thời gian huấn luyện.
- Hạn chế nhiễu hoặc biến ít liên quan đến mục tiêu.
- Giảm nguy cơ overfitting khi số đặc trưng lớn so với số mẫu.
- Giúp mô hình dễ diễn giải và dễ kiểm tra dữ liệu hơn.
- Giảm chi phí thu thập hoặc vận hành nếu có thể bỏ các biến tốn kém.

Filter method chấm điểm đặc trưng **không phụ thuộc trực tiếp vào một mô hình dự đoán cụ thể**. Ta có thể tính điểm trước, sau đó đưa những đặc trưng được chọn vào Logistic Regression, SVM, cây quyết định hoặc mô hình khác.

### 1.1. Ba nhóm phương pháp chọn đặc trưng

| Nhóm | Cách chọn | Ví dụ | Chi phí thường gặp |
| --- | --- | --- | --- |
| **Filter** | Chấm điểm đặc trưng bằng thống kê/độ phụ thuộc với mục tiêu | Pearson, chi-square, ANOVA F, mutual information | Thường thấp; không cần huấn luyện nhiều mô hình |
| **Wrapper** | Thử các tập đặc trưng bằng cách huấn luyện và đánh giá mô hình | Forward selection, backward elimination, recursive feature elimination | Cao hơn vì phải fit mô hình nhiều lần |
| **Embedded** | Chọn đặc trưng trong quá trình huấn luyện mô hình | L1/Lasso, một số mô hình cây có cơ chế chọn biến | Phụ thuộc mô hình và quá trình fit |

Filter phù hợp để **sàng lọc nhanh**, nhưng không trực tiếp đánh giá mọi tương tác giữa các biến. Wrapper có thể phản ánh chất lượng của một mô hình cụ thể hơn, nhưng tốn thời gian và có nguy cơ overfit quy trình lựa chọn nếu validation không được tổ chức đúng. Embedded kết hợp chọn biến với việc học mô hình, nhưng lựa chọn phụ thuộc thuật toán và cách regularization.

### 1.2. Bộ lọc đơn biến và giới hạn tương tác

Phần lớn filter cơ bản trong bài là **univariate filter**: mỗi đặc trưng được đánh giá riêng so với biến mục tiêu. Ví dụ:

$$
score_j = S(X_j,Y),
$$

trong đó X_j là đặc trưng thứ j, Y là biến mục tiêu và S là điểm số thống kê hoặc thông tin.

Điều này có nghĩa:

- Một biến có điểm riêng thấp vẫn có thể hữu ích khi kết hợp với biến khác.
- Hai biến có điểm riêng cao có thể gần như trùng lặp thông tin.
- Tương tác như XOR có thể không được Pearson hoặc một số kiểm định tuyến tính đơn biến phát hiện.

Vì vậy, filter thường là bước sàng lọc đầu tiên, không phải lời giải cuối cùng cho bài toán chọn đặc trưng.

## 2. Xác định loại biến trước khi chọn phép đo

Không có một phép đo duy nhất phù hợp cho mọi cặp đặc trưng–mục tiêu. Trước khi tính điểm, cần xác định:

1. **Mục tiêu là hồi quy hay phân loại?**
2. Đặc trưng là số liên tục, số đếm, nhị phân, thứ bậc hay danh mục?
3. Quan hệ cần phát hiện là tuyến tính, đơn điệu hay bất kỳ phụ thuộc nào?
4. Dữ liệu có giá trị thiếu, số âm, lớp hiếm hoặc danh mục nhiều mức không?
5. Đơn vị quan sát có độc lập không, hay có lặp theo khách hàng, bệnh nhân, thiết bị hoặc thời gian?

### 2.1. Ma trận lựa chọn nhanh

| Loại đặc trưng | Mục tiêu số (regression) | Mục tiêu phân loại |
| --- | --- | --- |
| Số liên tục | Pearson, Spearman, f_regression, mutual_info_regression | ANOVA F (f_classif), MI (mutual_info_classif) |
| Nhị phân | Point-biserial/Pearson với mã 0–1, Spearman hoặc MI | Chi-square cho bảng tần suất; MI; kiểm định phù hợp với thiết kế |
| Danh mục | Mã hóa có ý nghĩa rồi dùng phép đo thích hợp; hoặc kiểm định/MI có xử lý biến rời rạc | Chi-square độc lập, MI; không lấy tương quan trên mã số danh mục tùy ý |
| Thứ bậc | Spearman hoặc phương pháp thứ bậc | Spearman nếu mục tiêu thứ bậc; MI/kiểm định phù hợp khác |
| Ngày giờ | Trích xuất đặc trưng có ý nghĩa rồi đánh giá | Tương tự, tránh dùng timestamp thô như một lượng tuyến tính nếu không hợp lý |

Đây là hướng dẫn chọn phương pháp ban đầu. Điều kiện của phép kiểm định, cỡ mẫu, phân phối, cấu trúc lấy mẫu và cách mã hóa vẫn cần được xem xét.

## 3. Tương quan: đo mức liên hệ giữa hai biến

Tương quan là một cách định lượng mức liên hệ. Cần phân biệt **tương quan tuyến tính**, **tương quan thứ hạng** và **quan hệ phụ thuộc tổng quát**.

### 3.1. Pearson correlation

Hệ số tương quan Pearson giữa hai biến số X và Y:

$$
r_{XY}=
\frac{\sum_{i=1}^{n}(x_i-\bar x)(y_i-\bar y)}
{\sqrt{\sum_{i=1}^{n}(x_i-\bar x)^2
\sum_{i=1}^{n}(y_i-\bar y)^2}}.
$$

Giá trị r nằm trong [-1,1]:

- r gần +1: liên hệ tuyến tính dương mạnh.
- r gần -1: liên hệ tuyến tính âm mạnh.
- r gần 0: liên hệ tuyến tính yếu; **không đồng nghĩa không có quan hệ**.

Pearson đo mức liên hệ **tuyến tính**, nhạy với ngoại lệ và có thể bị ảnh hưởng bởi nhóm con hoặc quan hệ phi tuyến. Một đường cong chữ U có thể có Pearson gần 0 dù X và Y phụ thuộc rõ rệt.

**Ví dụ:** nếu số lần truy cập tăng cùng số lần mua hàng theo xu hướng tuyến tính, Pearson có thể là phép đo hợp lý. Nếu mối quan hệ tăng rồi giảm, chỉ nhìn Pearson có thể bỏ sót cấu trúc.

### 3.2. Spearman rank correlation

Spearman tính Pearson trên **thứ hạng** thay vì giá trị gốc:

$$
\rho_s = \operatorname{corr}(\operatorname{rank}(X),
\operatorname{rank}(Y)).
$$

Nó đo quan hệ **đơn điệu**: khi X tăng, Y có xu hướng tăng hoặc giảm theo một hướng, dù không nhất thiết theo đường thẳng. Spearman thường phù hợp hơn Pearson khi:

- Biến là thứ bậc.
- Quan hệ đơn điệu nhưng phi tuyến.
- Dữ liệu có phân phối lệch hoặc ngoại lệ khiến tương quan tuyến tính nhạy cảm.

Spearman không miễn nhiễm với mọi ngoại lệ và không phát hiện tốt mọi dạng phụ thuộc. Nếu quan hệ hình chữ U, thứ hạng vẫn có thể triệt tiêu xu hướng tăng/giảm.

### 3.3. Point-biserial correlation

Khi một biến liên tục và biến còn lại nhị phân (0/1), Pearson trên biến nhị phân tương đương với **point-biserial correlation**. Phép đo cho biết hai nhóm có xu hướng khác nhau về trung bình hay không, kèm chiều liên hệ.

Ví dụ:

- Y=1: khách hàng rời bỏ.
- Y=0: khách hàng tiếp tục.
- X: số lần đăng nhập trong tháng.

Hệ số âm có thể biểu thị nhóm rời bỏ có số lần đăng nhập thấp hơn, tùy quy ước mã hóa. Nếu đảo 0/1, dấu hệ số đảo chiều. Vì vậy phải ghi rõ lớp dương.

### 3.4. Tương quan không phải quan hệ nhân quả

Nếu r(X,Y)=0,8, điều đó **không chứng minh** thay đổi X sẽ làm Y thay đổi. Có thể có biến thứ ba, sai lệch chọn mẫu, quan hệ ngược chiều hoặc rò rỉ thông tin. Tương quan cũng có thể cao vì hai biến cùng chứa mã thời gian hoặc cùng được tạo từ một nguồn.

Khi dùng tương quan để chọn đặc trưng, mục tiêu là tìm tín hiệu dự đoán trên dữ liệu phù hợp, không phải khẳng định tác động nhân quả.

## 4. Kiểm định giả thuyết: p-value và độ lớn hiệu ứng

Kiểm định thống kê đặt ra hai giả thuyết:

- H0: không có mối liên hệ theo mô hình/đại lượng đang kiểm định.
- H1: có mối liên hệ hoặc khác biệt theo giả thuyết đối.

Kết quả thường gồm **thống kê kiểm định**, **p-value** và có thể cả **khoảng tin cậy/độ lớn hiệu ứng**.

### 4.1. p-value không phải xác suất giả thuyết đúng

p-value là xác suất, **giả sử H0 đúng**, quan sát được thống kê kiểm định ít nhất cực đoan như giá trị đã thấy theo phân phối tham chiếu của phép kiểm định.

Nếu p=0,01, không có nghĩa:

- Xác suất H0 đúng là 1%.
- Xác suất đặc trưng hữu ích cho dự đoán là 99%.
- Hiệu ứng chắc chắn lớn hoặc có ý nghĩa nghiệp vụ.

Khi cỡ mẫu rất lớn, một hiệu ứng rất nhỏ có thể có p-value rất thấp. Khi cỡ mẫu nhỏ, một hiệu ứng đáng kể về nghiệp vụ có thể chưa đạt mức ý nghĩa thống kê.

### 4.2. Tương quan Pearson và kiểm định tương quan

Trong kiểm định tương quan Pearson cổ điển:

$$
H_0:\rho=0,\qquad H_1:\rho\ne0.
$$

Với giả định phù hợp (quan sát độc lập và điều kiện phân phối cần thiết cho suy luận chính xác), thống kê:

$$
t=r\sqrt{\frac{n-2}{1-r^2}},
\qquad df=n-2.
$$

Đây là kiểm định xem tương quan tuyến tính tổng thể có khác 0 hay không. Cần phân biệt kiểm định hai phía và một phía, cũng như các điều kiện lấy mẫu.

### 4.3. ANOVA F cho đặc trưng số và mục tiêu phân loại

**One-way ANOVA** kiểm tra liệu trung bình của một biến số có khác nhau giữa từ hai nhóm trở lên hay không:

$$
H_0:\mu_1=\mu_2=\cdots=\mu_k.
$$

Thống kê F là tỷ số giữa biến thiên giữa nhóm và biến thiên trong nhóm (có điều chỉnh bậc tự do). Trong scikit-learn, f_classif tính thống kê ANOVA F và p-value cho từng đặc trưng số khi mục tiêu là nhãn phân loại.

Điều kiện quan trọng của ANOVA cổ điển gồm quan sát độc lập, phần dư trong từng nhóm gần chuẩn và phương sai các nhóm tương đối đồng nhất cho suy luận chuẩn. Với mẫu lớn, một số sai lệch có thể ít nghiêm trọng hơn, nhưng nhóm rất nhỏ hoặc phương sai rất khác nhau cần thận trọng. Kiểm định F không mô tả mọi dạng quan hệ phi tuyến.

### 4.4. Chi-square test of independence

Với hai biến phân loại, kiểm định chi-square độc lập so sánh tần suất quan sát với tần suất kỳ vọng nếu hai biến độc lập:

$$
\chi^2=\sum_{i,j}\frac{(O_{ij}-E_{ij})^2}{E_{ij}},
$$

trong đó O_ij là tần suất quan sát, E_ij là tần suất kỳ vọng ở ô hàng i, cột j.

Ví dụ kiểm tra liên hệ giữa payment_method và churn_label. Kiểm định chi-square yêu cầu dữ liệu dạng đếm trong bảng chéo; quan sát phải độc lập và tần suất kỳ vọng không nên quá nhỏ. Nếu nhiều ô có expected count thấp, cân nhắc Fisher exact test cho bảng 2×2 hoặc phương pháp phù hợp khác.

**Chi-square trong kiểm định độc lập** và **chi-square feature score trong scikit-learn** có liên hệ nhưng không phải lúc nào cũng dùng cùng giả định/đầu vào. Hàm sklearn.feature_selection.chi2 dành cho đặc trưng không âm (thường là tần suất/đếm) và nhãn phân loại; nó không phải cách kiểm định danh mục tùy ý sau khi gán mã số.

### 4.5. Hiệu chỉnh khi kiểm định nhiều đặc trưng

Nếu kiểm định 1.000 đặc trưng ở mức alpha=0,05, ngay cả khi tất cả giả thuyết không đúng, số kết quả dương tính giả kỳ vọng có thể khoảng 1000 × 0,05 = 50 trong điều kiện các kiểm định đều được thực hiện theo thiết kế đã nêu.

Hai cách xử lý thường gặp:

- **Bonferroni:** dùng ngưỡng alpha/m để kiểm soát xác suất có ít nhất một lỗi loại I trong m kiểm định; thường bảo thủ.
- **Benjamini–Hochberg (BH):** kiểm soát *false discovery rate* (FDR), tức tỷ lệ kỳ vọng các phát hiện sai trong số phát hiện được chọn, dưới các điều kiện áp dụng phù hợp.

Hiệu chỉnh p-value không thay thế việc báo **độ lớn hiệu ứng**, chất lượng dữ liệu và đánh giá dự đoán. Đặc biệt, nếu đã thử nhiều pipeline/ngưỡng/biến đổi rồi chỉ báo cấu hình tốt nhất, còn có thêm selection bias.

## 5. Mutual information: đo lượng thông tin chung

Mutual information (MI) đo mức giảm bất định về một biến khi biết biến còn lại. Với biến rời rạc:

$$
I(X;Y)=\sum_{x,y}p(x,y)
\log\frac{p(x,y)}{p(x)p(y)}.
$$

Tương đương:

$$
I(X;Y)=H(Y)-H(Y\mid X),
$$

trong đó H(Y) là entropy của Y và H(Y|X) là entropy còn lại khi đã biết X.

Các tính chất:

- I(X;Y) ≥ 0.
- I(X;Y) = 0 khi X và Y độc lập (theo phân phối được xét).
- MI có thể phát hiện **phụ thuộc phi tuyến** mà Pearson không phát hiện.
- MI không có dấu dương/âm như hệ số tương quan.
- Giá trị MI phụ thuộc đơn vị/log cơ số và cách ước lượng; trong scikit-learn, điểm MI được báo theo đơn vị nats.

### 5.1. Ví dụ XOR: Pearson có thể bằng 0 nhưng MI dương

Xét hai biến nhị phân X1, X2 độc lập và phân bố đều. Đặt:

$$
Y=X_1\oplus X_2,
$$

trong đó XOR bằng 1 khi hai đầu vào khác nhau.

| X1 | X2 | Y |
| ---: | ---: | ---: |
| 0 | 0 | 0 |
| 0 | 1 | 1 |
| 1 | 0 | 1 |
| 1 | 1 | 0 |

Biết riêng X1 không giúp dự đoán Y vì P(Y=1|X1=0)=P(Y=1|X1=1)=0,5. Tương tự với X2. Vì vậy MI giữa mỗi đặc trưng riêng và Y bằng 0 trong phân phối này; Pearson cũng bằng 0. Nhưng khi biết **cả X1 và X2**, Y được xác định hoàn toàn.

Ví dụ cho thấy một filter đơn biến có thể loại bỏ đặc trưng cần thiết cho **tương tác**. MI đơn biến tổng quát hơn Pearson về dạng phụ thuộc, nhưng vẫn không tự phát hiện mọi tương tác chỉ xuất hiện khi kết hợp nhiều biến.

### 5.2. Ước lượng MI trên dữ liệu thực

Với biến liên tục, phân phối xác suất không biết trước nên MI cần được **ước lượng**. Scikit-learn dùng các phương pháp dựa trên láng giềng gần nhất cho một số trường hợp. Ước lượng có thể nhạy với:

- Cỡ mẫu và số chiều.
- Nhiễu đo lường và giá trị lặp.
- Cách xác định biến rời rạc/liên tục.
- Tham số n_neighbors.

MI ước lượng là **điểm xếp hạng**, không phải p-value và không có một ngưỡng phổ quát để nói đặc trưng “đủ thông tin”. Không nên so sánh máy móc các MI được ước lượng từ những thiết lập khác nhau.

## 6. Tương quan giữa các đặc trưng: phát hiện biến dư thừa

Filter method không chỉ xét liên hệ đặc trưng–mục tiêu. Ta còn cần kiểm tra **liên hệ đặc trưng–đặc trưng**.

Ví dụ total_spend_30d và average_order_value × order_count_30d có thể gần như mã hóa cùng thông tin. Nếu cả hai có tương quan rất cao, đưa cả hai vào mô hình tuyến tính có thể làm hệ số khó ổn định và tăng đa cộng tuyến.

### 6.1. Ma trận tương quan

Với các biến số, có thể tính ma trận Pearson hoặc Spearman:

```python
corr_pearson = X_numeric.corr(method="pearson")
corr_spearman = X_numeric.corr(method="spearman")
```

Nếu hai đặc trưng có |r| gần 1, có thể xem xét giữ một biến. Nhưng không có ngưỡng 0,8 hay 0,9 đúng cho mọi bài toán; ngưỡng chỉ là quy tắc sàng lọc cần được kiểm chứng.

### 6.2. Chọn biến nào trong một cặp tương quan cao?

Có thể ưu tiên biến:

- Ít thiếu hơn và đáng tin cậy hơn.
- Có ý nghĩa nghiệp vụ rõ và ít tốn chi phí thu thập.
- Có sẵn tại thời điểm dự đoán.
- Ổn định hơn giữa các thời kỳ và nhóm dữ liệu.
- Có quan hệ với mục tiêu tốt hơn theo phép đo phù hợp.

Không nên chỉ giữ biến có tương quan với mục tiêu cao nhất mà bỏ qua khả năng rò rỉ. Một cột cập nhật sau khi khách hàng rời bỏ có thể có điểm rất cao nhưng không thể dùng để dự đoán trước sự kiện.

### 6.3. Tương quan cao không luôn đồng nghĩa dư thừa hoàn toàn

Hai biến có tương quan cao có thể vẫn mang phần thông tin khác nhau. Một biến có thể đo tổng chi tiêu, biến còn lại đo số đơn; khi có tương tác hoặc nhóm khách khác nhau, cả hai có thể hữu ích. Ngược lại, tương quan thấp giữa hai biến không đảm bảo chúng độc lập.

Với mô hình tuyến tính, kiểm tra thêm VIF, điều kiện ma trận và độ ổn định hệ số có thể hữu ích. VIF là công cụ chẩn đoán đa cộng tuyến, **không phải** phép đo liên hệ với biến mục tiêu và không phải một filter score thay thế.

## 7. Chọn đặc trưng theo loại bài toán

### 7.1. Regression: mục tiêu số

Các phép đo đơn biến phổ biến:

| Phép đo | Phù hợp khi | Điều cần lưu ý |
| --- | --- | --- |
| Pearson | Quan hệ tuyến tính giữa hai biến số | Nhạy với ngoại lệ; gần 0 không có nghĩa độc lập |
| Spearman | Quan hệ đơn điệu hoặc dữ liệu thứ bậc | Có thể bỏ sót quan hệ không đơn điệu |
| f_regression | Tín hiệu tuyến tính đơn biến | Dựa trên kiểm định F; p-value cần giả định phù hợp |
| mutual_info_regression | Muốn phát hiện phụ thuộc rộng hơn | MI ước lượng, không có chiều dấu |

### 7.2. Classification: mục tiêu phân loại

| Phép đo | Đặc trưng phù hợp | Mục tiêu |
| --- | --- | --- |
| ANOVA F (f_classif) | Số liên tục | Nhãn phân loại |
| Chi-square (chi2) | Đặc trưng không âm, thường là số đếm/tần suất | Nhãn phân loại |
| mutual_info_classif | Số liên tục hoặc rời rạc được khai báo đúng | Nhãn phân loại |
| Point-biserial/Pearson | Số liên tục và nhãn nhị phân 0/1 | Nhãn nhị phân |

Với mục tiêu nhiều lớp, ANOVA F có thể phát hiện khác biệt trung bình giữa các lớp; chi-square so sánh phân phối tần suất; MI đo mức phụ thuộc chung. Không có phép nào bảo đảm xếp hạng tối ưu cho mọi mô hình.

### 7.3. Danh mục nhiều mức

Với một biến phân loại như region, có thể:

- Dùng bảng chéo và kiểm định chi-square với biến phân loại mục tiêu.
- Mã hóa one-hot trong pipeline rồi đánh giá các cột đã mã hóa.
- Dùng MI với khai báo discrete_features chính xác.

Không nên mã hóa tùy tiện north=1, south=2, west=3 rồi tính Pearson/ANOVA như thể khoảng cách giữa mã là có ý nghĩa. Nếu dùng one-hot, mỗi mức trở thành một biến nhị phân; cần lưu ý nhóm tham chiếu và nhiều phép kiểm định.

## 8. Thực hành với pandas và SciPy

Giả sử có DataFrame df gồm:

- monthly_logins: số lần đăng nhập trong tháng.
- monthly_spend: tổng chi tiêu.
- avg_session_minutes: thời lượng phiên trung bình.
- churn: nhãn nhị phân 0 = còn hoạt động, 1 = rời bỏ.
- payment_method: danh mục phương thức thanh toán.

Đây là các tên cột minh họa. Trong dữ liệu thật, phải kiểm tra grain, missingness, thời điểm ghi nhận và việc đặc trưng có tồn tại **trước thời điểm dự đoán**.

### 8.1. Pearson và Spearman

```python
import pandas as pd
from scipy.stats import pearsonr, spearmanr

numeric_features = [
    "monthly_logins",
    "monthly_spend",
    "avg_session_minutes",
]
target = "churn"

# Chỉ dùng các dòng hợp lệ cho từng cặp trong ví dụ minh họa.
for feature in numeric_features:
    pair = df[[feature, target]].dropna()
    r, p_pearson = pearsonr(pair[feature], pair[target])
    rho, p_spearman = spearmanr(pair[feature], pair[target])
    print(
        feature,
        "Pearson r =", r, "p =", p_pearson,
        "Spearman rho =", rho, "p =", p_spearman,
    )
```

Với churn nhị phân, Pearson là tương quan point-biserial theo mã hóa 0/1. Dấu phụ thuộc quy ước lớp dương. Cần có đủ quan sát và phương sai khác 0; nếu cột hằng hoặc mẫu quá nhỏ, phép tính có thể không có ý nghĩa hoặc trả cảnh báo.

### 8.2. Chi-square cho hai biến phân loại

```python
import pandas as pd
from scipy.stats import chi2_contingency

table = pd.crosstab(df["payment_method"], df["churn"])
chi2, p_value, dof, expected = chi2_contingency(table)

print("Observed counts:")
print(table)
print("Chi-square:", chi2)
print("p-value:", p_value)
print("Degrees of freedom:", dof)
print("Expected counts:")
print(expected)
```

Hãy xem ma trận expected. Nếu có nhiều ô kỳ vọng quá nhỏ, xấp xỉ chi-square có thể kém; cân nhắc gộp nhóm theo quy tắc nghiệp vụ, dùng kiểm định chính xác hoặc phương pháp phù hợp. Không gộp nhóm chỉ để đạt p-value mong muốn.

### 8.3. Chi-square feature score trong scikit-learn

```python
from sklearn.feature_selection import chi2

# X_train_counts: ma trận đặc trưng đếm/tần suất không âm.
# y_train: nhãn phân loại.
# Không truyền mã danh mục tùy ý hoặc dữ liệu âm vào phép đo này.
scores, p_values = chi2(X_train_counts, y_train)
```

Đoạn này dùng ma trận **đếm/tần suất không âm** trên tập train. Hàm chi2 trong scikit-learn được thiết kế cho đặc trưng không âm, thường là số đếm hoặc tần suất; không truyền trực tiếp đặc trưng âm hoặc mã số danh mục tùy ý. Với danh mục gốc, one-hot encoding tạo các cột chỉ báo phù hợp hơn việc biến danh mục thành mã số rồi coi khoảng cách giữa các mã có ý nghĩa. Nếu cần học encoder hoặc bước biến đổi từ dữ liệu, đặt chúng trong pipeline để fit riêng ở mỗi fold.

### 8.4. Mutual information

```python
from sklearn.feature_selection import mutual_info_classif
from sklearn.feature_selection import mutual_info_regression

# Bài toán phân loại:
mi_class = mutual_info_classif(
    X_train_numeric,
    y_train_class,
    discrete_features=False,
    random_state=42,
)

# Bài toán hồi quy:
mi_reg = mutual_info_regression(
    X_train_numeric,
    y_train_numeric,
    discrete_features=False,
    random_state=42,
)

print("MI classification:", mi_class)
print("MI regression:", mi_reg)
```

Trong ví dụ, ma trận đầu vào được giả định là **các đặc trưng liên tục**. Nếu có cột rời rạc, phải khai báo discrete_features bằng mask/giá trị phù hợp, hoặc tách các nhóm biến và dùng phương pháp mã hóa/ước lượng đúng. Không để mặc định sai rồi diễn giải MI như thể các kiểu biến đã được xử lý chính xác.

MI không trả p-value. Điểm MI ước lượng có thể dương do nhiễu và sai số ước lượng; muốn đánh giá độ tin cậy cần kiểm tra ổn định, permutation hoặc phương pháp suy luận phù hợp.

## 9. Dùng SelectKBest và đặt filter trong pipeline

Scikit-learn cung cấp các selector đơn biến như SelectKBest và SelectPercentile. Selector nhận một hàm score và giữ lại k đặc trưng có điểm cao nhất.

### 9.1. Chọn K đặc trưng với ANOVA F

```python
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

model = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("selector", SelectKBest(score_func=f_classif, k=10)),
    ("scaler", StandardScaler()),
    ("classifier", LogisticRegression(max_iter=2000)),
])

model.fit(X_train_numeric, y_train_class)
pred = model.predict(X_valid_numeric)
```

Trong ví dụ, X_train_numeric chỉ gồm đặc trưng số phù hợp với ANOVA F và y_train_class là nhãn phân loại. Với dữ liệu phân loại, missing hoặc các kiểu biến khác, cần ColumnTransformer và transformer tương ứng. SelectKBest được fit bên trong pipeline nên mỗi fold chỉ chọn đặc trưng từ phần train của fold.

### 9.2. Xem tên đặc trưng và điểm số

```python
import pandas as pd

selector = model.named_steps["selector"]
scores = pd.Series(
    selector.scores_,
    index=X_train_numeric.columns,
    name="f_score",
)
p_values = pd.Series(
    selector.pvalues_,
    index=X_train_numeric.columns,
    name="p_value",
)

ranking = pd.concat([scores, p_values], axis=1).sort_values(
    "f_score", ascending=False
)
print(ranking)

selected_mask = selector.get_support()
selected_features = X_train_numeric.columns[selected_mask].tolist()
print(selected_features)
```

scores_ và pvalues_ là kết quả trên tập dữ liệu mà selector đã fit. Nếu fit trên toàn bộ train rồi dùng bảng đó để mô tả lựa chọn, điều đó phù hợp cho bước fit cuối sau khi thiết kế đã được chốt; nhưng khi ước lượng hiệu năng lựa chọn, phải đặt selector trong cross-validation.

### 9.3. Cross-validation để đánh giá cả lựa chọn và mô hình

```python
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("select", SelectKBest(f_classif, k=10)),
    ("scale", StandardScaler()),
    ("model", LogisticRegression(max_iter=2000)),
])

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
result = cross_validate(
    pipeline,
    X_train_numeric,
    y_train_class,
    cv=cv,
    scoring=["accuracy", "f1", "roc_auc"],
    return_train_score=True,
)

for metric in ["test_accuracy", "test_f1", "test_roc_auc"]:
    print(metric, result[metric].mean(), result[metric].std())
```

Ví dụ giả định dữ liệu IID, hai lớp đủ số mẫu và không có cấu trúc nhóm/thời gian. Nếu có nhiều dòng của cùng khách hàng, dùng group-aware split; nếu dự đoán tương lai, dùng time-aware split. Không dùng random stratified split một cách máy móc.

### 9.4. Chọn K như một siêu tham số

k=10 trong ví dụ chỉ là giá trị minh họa. Có thể thử một số K qua GridSearchCV với selector nằm trong pipeline:

```python
from sklearn.model_selection import GridSearchCV

search = GridSearchCV(
    estimator=pipeline,
    param_grid={"select__k": [5, 10, 20, "all"]},
    scoring="roc_auc",
    cv=cv,
    n_jobs=-1,
)
search.fit(X_train_numeric, y_train_class)

print("Best K:", search.best_params_["select__k"])
print("CV score:", search.best_score_)
```

Nếu dùng cross-validation để chọn K và đồng thời báo điểm CV tốt nhất như ước lượng cuối cùng, điểm đó có thể lạc quan vì đã chọn cấu hình dựa trên chính các fold ấy. Để có đánh giá không thiên lệch hơn, dùng **nested cross-validation** hoặc giữ một test độc lập chỉ dùng một lần sau khi đã chốt quy trình.

## 10. Nhiều kiểm định và lựa chọn đặc trưng: kiểm soát phát hiện giả

Khi có hàng trăm hoặc hàng nghìn đặc trưng, kiểm định từng biến với p<0,05 làm tăng nguy cơ phát hiện dương tính giả.

### 10.1. Bonferroni

Với m kiểm định và mức lỗi toàn cục alpha:

$$
\alpha_{\mathrm{per-test}}=\frac{\alpha}{m}.
$$

Ví dụ m=100 và alpha=0,05 thì ngưỡng mỗi kiểm định là 0,0005. Cách này dễ giải thích nhưng có thể bảo thủ, làm giảm power khi các đặc trưng tương quan.

### 10.2. Benjamini-Hochberg

Sắp xếp p-value tăng dần p_(1) ≤ ... ≤ p_(m). Với mức FDR mục tiêu q, tìm hạng lớn nhất k thỏa:

$$
p_{(k)}\le\frac{k}{m}q.
$$

Sau đó chọn các giả thuyết từ hạng 1 đến k theo quy trình BH. Cần nêu điều kiện phụ thuộc giữa kiểm định và mục tiêu FDR; không diễn giải FDR là xác suất một đặc trưng cụ thể được chọn bị sai.

### 10.3. Điểm số và p-value trả lời hai câu hỏi khác nhau

Ví dụ hai đặc trưng:

| Đặc trưng | Điểm liên hệ | p-value | Cỡ mẫu |
| --- | ---: | ---: | ---: |
| A | Hiệu ứng vừa | 0,0001 | 100.000 |
| B | Hiệu ứng lớn hơn | 0,03 | 30 |

Đặc trưng A có bằng chứng thống kê mạnh hơn theo p-value, nhưng đặc trưng B có thể có hiệu ứng lớn hơn và bất định lớn hơn do mẫu nhỏ. Không thể chọn chỉ bằng cách sắp p-value. Hãy báo cả effect size, khoảng tin cậy khi phù hợp, cỡ mẫu, chất lượng dữ liệu và hiệu năng dự đoán.

## 11. Độ ổn định của lựa chọn đặc trưng

Nếu một đặc trưng đứng đầu trong một lần chia dữ liệu nhưng biến mất khi thay seed hoặc giai đoạn, lựa chọn có thể không ổn định.

Một cách kiểm tra:

1. Lặp lại lựa chọn trên các fold hoặc bootstrap mẫu train.
2. Lưu tập đặc trưng được chọn ở mỗi lần.
3. Tính **tần suất được chọn**:

$$
frequency(X_j)=
\frac{\text{số lần }X_j\text{ được chọn}}
{\text{tổng số lần chạy}}.
$$

4. So sánh thứ hạng, hướng hiệu ứng và độ lớn điểm số giữa các lần.
5. Kiểm tra các nhóm có phân phối khác nhau theo thời gian hoặc nguồn dữ liệu.

Một đặc trưng được chọn 10/10 lần không tự động có giá trị nhân quả, nhưng mức ổn định cao có thể là bằng chứng thực dụng tốt hơn một thứ hạng duy nhất. Khi các biến tương quan mạnh, thuật toán có thể luân phiên chọn một trong vài biến gần tương đương; vì thế tần suất từng cột thấp chưa chắc toàn bộ nhóm thông tin không ổn định.

### 11.1. Tương quan theo nhóm và Simpson's paradox

Một tương quan gộp có thể khác với tương quan trong từng nhóm. Ví dụ, dữ liệu từ hai vùng có quy mô khách hàng và tỷ lệ rời bỏ khác nhau; mối liên hệ giữa số lần đăng nhập và churn có thể đảo chiều khi tách theo vùng. Trước khi chọn đặc trưng, xem các nhóm có ý nghĩa nghiệp vụ và kiểm tra cách lấy mẫu.

Đừng phân nhóm quá nhiều chỉ để tìm một tương quan đẹp: phân tích sau khi xem kết quả có thể tạo thêm vấn đề kiểm định nhiều lần.

## 12. Những giới hạn của filter đơn biến

### 12.1. Không thấy tương tác XOR

Ví dụ XOR ở mục 5 cho thấy mỗi đặc trưng riêng có MI bằng 0 với Y, nhưng cặp đặc trưng xác định Y. Nếu chọn từng biến bằng một filter đơn biến rồi loại cả hai, ta mất tín hiệu hoàn toàn.

### 12.2. Chọn nhiều biến trùng lặp

Nếu 20 cột đều là biến đổi gần giống nhau của total_spend, từng cột có thể được chấm điểm cao. Filter đơn biến không tự biết 20 cột đang chứa thông tin trùng lặp. Có thể kết hợp:

- Ma trận tương quan hoặc kiểm tra tương đồng.
- Gom nhóm đặc trưng tương quan và giữ đại diện.
- Đánh giá mô hình sau lựa chọn.
- Regularization hoặc embedded method.

### 12.3. Thiên lệch do biến nhiều mức và số lượng mẫu

MI ước lượng, chi-square và các kiểm định có thể bị ảnh hưởng bởi số mức, số lần xuất hiện, lớp hiếm và cỡ mẫu. Biến có cardinality cao có thể có điểm MI ước lượng lớn hơn chỉ vì nhiều cách phân chia. Cần kiểm tra tần suất, điều chỉnh/hoán vị khi phù hợp và xác minh bằng validation.

### 12.4. Leakage qua đặc trưng

Một cột days_until_churn có thể tương quan gần hoàn hảo với nhãn churn, nhưng nó chỉ được biết **sau khi khách hàng đã rời bỏ**. Đây không phải đặc trưng hợp lệ nếu mục tiêu là dự báo trước sự kiện. Filter score cao không phát hiện được vấn đề thời điểm này; cần kiểm tra quy trình tạo dữ liệu và cutoff.

## 13. Quy trình chọn đặc trưng filter có thể tái lập

1. **Xác định bài toán và thời điểm dự đoán:** biến mục tiêu, đơn vị quan sát, horizon và điều kiện dùng dữ liệu.
2. **Kiểm tra chất lượng dữ liệu:** dtype, missingness, giá trị bất khả thi, bản ghi trùng, nhãn và thời gian.
3. **Chọn phép đo theo loại biến:** Pearson/Spearman cho quan hệ tương ứng; ANOVA F/chi-square/MI cho trường hợp phù hợp.
4. **Tính điểm trên tập train:** không dùng test để xếp hạng hoặc chọn ngưỡng.
5. **Kiểm tra kiểm định nhiều lần:** hiệu chỉnh p-value khi mục tiêu là suy luận thống kê.
6. **Kiểm tra đặc trưng dư thừa:** tương quan giữa biến, nhóm biến cùng nguồn, quan hệ phụ thuộc.
7. **Đánh giá độ ổn định:** lặp trên folds/nhóm/thời gian thích hợp.
8. **Đặt selector trong pipeline:** imputer, encoder, scaler/selector được fit đúng trên train của từng fold.
9. **So sánh mô hình và baseline:** cùng cách chia dữ liệu, metric và ngân sách tìm kiếm.
10. **Xác nhận trên test độc lập:** chỉ sau khi chốt pipeline; lưu tên biến, score, p-value, tham số và phiên bản dữ liệu.

### 13.1. Checklist trước khi chấp nhận một đặc trưng

- Đặc trưng có sẵn tại thời điểm dự đoán?
- Có nguy cơ chứa nhãn hoặc thông tin hậu nghiệm?
- Kiểu biến và phép đo có phù hợp?
- Điểm cao có đi kèm effect size có ý nghĩa?
- Có kiểm soát multiple testing nếu cần?
- Có biến khác gần như trùng thông tin?
- Lựa chọn có ổn định qua các fold/giai đoạn?
- Hiệu năng mô hình có cải thiện trên validation/test?
- Có thể thu thập và vận hành đặc trưng trong thực tế?

## 14. Bài tập tự luyện

Các bài dưới đây độc lập; dữ liệu và giả định trong từng bài chỉ dùng cho bài đó.

**Bài 1 — Chọn phép đo tương quan.** Một biến đầu vào là số lần mua hàng; mục tiêu là doanh thu số. Quan hệ dự kiến tăng đơn điệu nhưng có thể cong. Nên bắt đầu xem Pearson hay Spearman? Có thể dùng cả hai để hiểu điều gì?

**Bài 2 — Mã hóa danh mục.** region có các mức north, central, south; mục tiêu là churn 0/1. Vì sao gán mã 1, 2, 3 rồi tính Pearson có thể gây hiểu nhầm? Nêu hai phương pháp phù hợp hơn.

**Bài 3 — ANOVA F.** Có một đặc trưng số monthly_spend và mục tiêu churn gồm ba lớp low, medium, high. f_classif đang kiểm tra điều gì? Điểm F cao có chứng minh quan hệ đơn điệu giữa chi tiêu và thứ tự lớp không?

**Bài 4 — Chi-square.** Một bảng chéo giữa payment_method và churn có nhiều ô expected count bằng 1 hoặc 2. Vì sao cần thận trọng với xấp xỉ chi-square? Nêu một hướng kiểm tra thay thế phù hợp.

**Bài 5 — Multiple testing.** Bạn kiểm định 200 đặc trưng ở mức alpha 0,05. Theo Bonferroni, ngưỡng mỗi kiểm định là bao nhiêu? Vì sao p-value nhỏ chưa đủ để nói đặc trưng sẽ cải thiện dự đoán?

**Bài 6 — XOR.** Với Y là XOR của hai biến nhị phân độc lập, vì sao Pearson giữa từng biến riêng lẻ với Y bằng 0? Filter đơn biến có thể mắc lỗi gì?

**Bài 7 — Data leakage.** Một đặc trưng có tương quan 0,98 với nhãn nhưng được tạo sau khi sự kiện mục tiêu xảy ra. Có nên chọn nó không? Cần kiểm tra gì?

**Bài 8 — Pipeline.** Một nhóm tính MI và chọn top 20 đặc trưng trên toàn bộ dữ liệu rồi mới cross-validate mô hình. Vấn đề nằm ở đâu? Hãy nêu cách tổ chức đúng.

**Bài 9 — Tương quan giữa đặc trưng.** Hai đặc trưng có Pearson r = 0,96. Có thể kết luận chắc chắn phải bỏ một biến không? Nêu các yếu tố cần xem xét trước quyết định.

### Tự đối chiếu đáp án

1. **Spearman** là điểm bắt đầu phù hợp nếu quan hệ đơn điệu nhưng cong; Pearson bổ sung góc nhìn tuyến tính. So sánh cả hai giúp nhận ra quan hệ đơn điệu phi tuyến hoặc tuyến tính, nhưng cần xem biểu đồ và ngoại lệ.
2. Mã 1/2/3 tạo ra một thứ tự và khoảng cách giả nếu vùng chỉ là danh mục. Có thể dùng **chi-square independence** trên bảng tần suất hoặc one-hot encoding rồi dùng MI/selector phù hợp.
3. ANOVA F kiểm tra giả thuyết **trung bình monthly_spend bằng nhau giữa ba nhóm**. F cao không chứng minh quan hệ đơn điệu theo thứ tự low–medium–high; có thể nhóm medium có mean cao nhất.
4. Expected count thấp làm xấp xỉ phân phối chi-square kém tin cậy. Với bảng 2×2 có thể cân nhắc **Fisher exact test**; bảng lớn hơn cần phương pháp exact/Monte Carlo hoặc cách xử lý nhóm có cơ sở.
5. 0,05/200 = **0,00025**. p-value không đo mức cải thiện dự đoán; cần xem effect size, leakage, độ ổn định và hiệu năng qua validation/test.
6. Do X1 và X2 độc lập và phân bố đều, biết riêng một biến vẫn để Y có xác suất 0,5 cho cả hai lớp; vì vậy covariance và Pearson bằng 0. Filter đơn biến có thể loại cả hai dù tương tác của chúng xác định hoàn toàn Y.
7. **Không chọn làm đặc trưng dự báo trước sự kiện.** Kiểm tra thời điểm tạo, nguồn dữ liệu, cutoff, luồng cập nhật và liệu có chứa thông tin hậu nghiệm/nhãn.
8. Việc chọn top 20 đã nhìn thấy dữ liệu validation/fold trước khi cross-validation, gây **selection leakage** và điểm đánh giá lạc quan. Đặt MI selector trong pipeline để fit riêng trong từng fold; dùng nested CV hoặc test độc lập khi chọn siêu tham số.
9. **Không kết luận phải bỏ.** Xem ý nghĩa nghiệp vụ, chất lượng/thiếu, chi phí thu thập, quan hệ với mục tiêu, phần thông tin riêng, loại mô hình và hiệu năng khi giữ/bỏ từng biến hoặc nhóm biến.

## Ghi nhớ

**Filter method** chấm điểm đặc trưng bằng thống kê hoặc thông tin trước khi gắn với một mô hình cụ thể. Pearson đo liên hệ tuyến tính; Spearman đo liên hệ đơn điệu theo thứ hạng; kiểm định F và chi-square kiểm tra những giả thuyết phù hợp với kiểu biến; **mutual information** đo mức phụ thuộc rộng hơn nhưng cần ước lượng và khai báo kiểu dữ liệu đúng. Điểm số cao không chứng minh nhân quả hay cải thiện dự đoán. Hãy xác định đúng loại biến, kiểm soát kiểm định nhiều lần, loại thông tin dư thừa có căn cứ, kiểm tra độ ổn định và đặt mọi bước chọn đặc trưng trong pipeline/cross-validation để tránh leakage trước khi đánh giá trên test độc lập.
