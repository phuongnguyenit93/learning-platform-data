# Phân tích phân phối biến số, biến phân loại và nhãn

Trước khi huấn luyện mô hình học máy (Machine Learning — ML), cần hiểu dữ liệu đang chứa những giá trị nào, chúng xuất hiện với tần suất ra sao và có điểm bất thường gì. **Phân tích khám phá dữ liệu (Exploratory Data Analysis — EDA)** giúp trả lời các câu hỏi đó bằng thống kê mô tả, bảng tần suất và biểu đồ. Một phần trọng tâm của EDA là phân tích riêng **biến số**, **biến phân loại** và **nhãn mục tiêu**, sau đó xem chúng liên hệ với nhau như thế nào.

Trong module AI và ML, EDA là bước chuẩn bị để chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình cổ điển; đồng thời phân tích sai số và khả năng khái quát hóa. Nếu phân phối dữ liệu bị hiểu sai, mô hình có thể học từ giá trị lỗi, bỏ sót nhóm hiếm hoặc đạt điểm đánh giá cao một cách giả tạo.

Sau bài học, người học có thể:

1. Phân loại đúng biến số, biến phân loại, biến định danh và nhãn.
2. Đọc histogram, boxplot, ECDF và thống kê mô tả để hiểu phân phối biến số.
3. Dùng bảng tần suất, tỷ lệ, cardinality và biểu đồ cột để hiểu biến phân loại.
4. Phân tích phân phối nhãn cho bài toán phân loại và hồi quy.
5. So sánh phân phối đặc trưng theo nhãn mà không suy diễn quan hệ nhân quả.
6. Phát hiện dữ liệu thiếu, giá trị bất thường, mất cân bằng lớp, lệch phân phối và nguy cơ rò rỉ dữ liệu.
7. Viết một quy trình EDA bằng Python với pandas, NumPy và Matplotlib.

## 1. EDA bắt đầu từ câu hỏi và ý nghĩa của từng cột

Giả sử một nền tảng học tập muốn dự đoán liệu học viên có hoàn tất một học phần hay không. Bảng dữ liệu có thể chứa:

| Cột | Ví dụ giá trị | Loại biến | Vai trò có thể có |
| --- | --- | --- | --- |
| `student_id` | `S01` | Định danh | Nhận diện bản ghi/học viên, thường không dùng trực tiếp làm đặc trưng |
| `study_minutes` | 35 | Số liên tục hoặc số đếm theo phút | Đặc trưng số |
| `sessions_7d` | 4 | Số đếm rời rạc | Đặc trưng số |
| `course_type` | `Intro`, `Advanced` | Phân loại danh nghĩa | Đặc trưng phân loại |
| `device` | `Mobile`, `Web` | Phân loại danh nghĩa | Đặc trưng phân loại |
| `completed` | 0 hoặc 1 | Nhị phân | Nhãn cho bài toán phân loại |
| `score` | 78.0 | Số liên tục | Có thể là kết quả cần phân tích hoặc nhãn hồi quy trong một bài toán khác |

**Vai trò của cột phụ thuộc vào câu hỏi dự đoán.** Nếu mục tiêu là dự đoán `completed` trước khi học viên làm bài kiểm tra cuối kỳ, `score` được tạo sau thời điểm đó có thể là thông tin tương lai và gây **data leakage**. Cùng một cột có thể là nhãn trong bài toán này, đặc trưng trong bài toán khác, hoặc không nên sử dụng vì không có tại thời điểm dự đoán.

### 1.1. Phân biệt loại biến

- **Biến số liên tục:** đo đại lượng có thể nhận nhiều giá trị trên một khoảng, ví dụ thời lượng hoặc điểm số.
- **Biến số rời rạc:** thường là số đếm, ví dụ số buổi học. Dù lưu dưới dạng số nguyên, không nên mặc định khoảng cách giữa các giá trị luôn có ý nghĩa tuyến tính.
- **Biến phân loại danh nghĩa (nominal):** các nhóm không có thứ tự tự nhiên, ví dụ loại thiết bị hoặc ngành học.
- **Biến phân loại thứ bậc (ordinal):** nhóm có thứ tự, ví dụ Beginner, Intermediate, Advanced. Khoảng cách giữa các mức không nhất thiết bằng nhau.
- **Biến định danh (identifier):** mã học viên, mã giao dịch hoặc mã bản ghi. Mã có thể là chuỗi hoặc số, nhưng con số của mã thường không có ý nghĩa định lượng.
- **Nhãn (target):** đầu ra cần dự đoán. Nhãn có thể là lớp phân loại, số liên tục, thứ hạng hoặc một chuỗi sự kiện theo thời gian.

Trước khi vẽ biểu đồ, cần kiểm tra kiểu dữ liệu, đơn vị, phạm vi hợp lệ, giá trị thiếu và ý nghĩa nghiệp vụ. Một cột `age` đọc thành chuỗi do có giá trị `unknown`, hoặc một cột mã định danh lưu dưới dạng số, có thể khiến thống kê tự động trở nên sai lệch.

## 2. Thống kê mô tả cho biến số

Với một biến số \(X\), nên xem ít nhất bốn khía cạnh: **vị trí trung tâm**, **mức phân tán**, **hình dạng phân phối** và **giá trị bất thường**.

### 2.1. Vị trí trung tâm

| Thống kê | Ý nghĩa | Khi hữu ích |
| --- | --- | --- |
| **Mean (trung bình)** | Tổng các giá trị chia cho số quan sát hợp lệ | Phân phối tương đối cân đối, không có ngoại lệ chi phối mạnh |
| **Median (trung vị)** | Phân vị 50%, chia dữ liệu thành hai nửa | Phân phối lệch hoặc có ngoại lệ |
| **Mode (mốt)** | Giá trị hoặc vùng giá trị xuất hiện nhiều nhất | Nhận diện đỉnh phân phối, đặc biệt với biến rời rạc |

Mean nhạy với giá trị cực đoan. Nếu 11 học viên có thời gian học từ 10 đến 60 phút nhưng một học viên ghi 240 phút, mean có thể tăng đáng kể trong khi median ít thay đổi hơn. Khi mô tả dữ liệu lệch, nên báo cáo **median cùng các phân vị** thay vì chỉ nêu mean.

### 2.2. Mức phân tán

- **Range:** giá trị lớn nhất trừ giá trị nhỏ nhất; dễ hiểu nhưng nhạy với ngoại lệ.
- **Variance:** trung bình bình phương độ lệch quanh mean (tùy quy ước tổng thể hay mẫu).
- **Standard deviation (độ lệch chuẩn):** căn bậc hai của variance, có cùng đơn vị với biến.
- **Interquartile range (IQR):** \(Q_3-Q_1\), độ rộng của 50% dữ liệu ở giữa.
- **Phân vị (quantile):** các mốc như 5%, 25%, 50%, 75%, 95%, giúp mô tả đuôi phân phối.

IQR và median thường bền vững hơn mean và standard deviation trước một số giá trị cực đoan. Tuy vậy, không có một thống kê nào phù hợp cho mọi phân phối; cần đọc chúng cùng biểu đồ và ngữ cảnh.

### 2.3. Hình dạng phân phối

Các đặc điểm thường cần nhận diện:

- **Đối xứng:** hai phía quanh vùng trung tâm có hình dạng tương đối giống nhau.
- **Lệch phải (right-skewed):** đuôi kéo dài về phía giá trị lớn; mean thường lớn hơn median.
- **Lệch trái (left-skewed):** đuôi kéo dài về phía giá trị nhỏ; mean thường nhỏ hơn median.
- **Nhiều đỉnh (multimodal):** có nhiều vùng tập trung, có thể phản ánh các nhóm con hoặc quy trình sinh dữ liệu khác nhau.
- **Dồn ở 0 hoặc một giá trị đặc biệt:** có thể do bản chất dữ liệu, cách ghi nhận hoặc quy trình đo.
- **Đuôi dày:** giá trị cực đoan xuất hiện thường xuyên hơn so với một phân phối tham chiếu có đuôi mỏng.

Không nên kết luận phân phối chuẩn chỉ từ một histogram có hình chuông gần đúng. Khi mô hình cần giả định phân phối, cần kiểm tra kỹ hơn và xác định giả định đó áp dụng cho **biến quan sát, sai số hay phần dư**.

## 3. Biểu đồ cho biến số: đọc gì và tránh hiểu sai gì?

### 3.1. Histogram

**Histogram** chia trục giá trị thành các khoảng (*bins*) rồi đếm số quan sát trong từng khoảng. Nó giúp nhận diện độ lệch, nhiều đỉnh, vùng trống và đuôi phân phối.

Kết quả phụ thuộc vào **độ rộng và điểm bắt đầu của bins**. Một số bins quá ít có thể che mất nhiều đỉnh; quá nhiều bins khiến biểu đồ trông nhiễu. Khi so sánh hai nhóm, nên dùng cùng bins và cùng thang trục để tránh tạo ấn tượng sai.

### 3.2. Boxplot

Boxplot thường hiển thị \(Q_1\), median, \(Q_3\), IQR và các điểm ngoài phạm vi whisker. Một quy tắc phổ biến đặt whisker tại:

\[
[Q_1-1{,}5\,IQR,\;Q_3+1{,}5\,IQR].
\]

Các điểm ngoài whisker được **đánh dấu là ứng viên ngoại lệ theo quy tắc**, không tự động là dữ liệu sai. Boxplot hữu ích để so sánh median và độ phân tán giữa các nhóm, nhưng có thể che khuất nhiều đỉnh hoặc chi tiết của phân phối.

### 3.3. ECDF

**Empirical cumulative distribution function (ECDF)** tại \(x\) là tỷ lệ quan sát nhỏ hơn hoặc bằng \(x\):

\[
\widehat F_n(x)=\frac{1}{n}\sum_{i=1}^{n}\mathbf 1(X_i\le x).
\]

ECDF không cần chọn bins. Nó giúp trả lời các câu như “bao nhiêu phần trăm phiên học kéo dài không quá 30 phút?” và so sánh phân vị giữa các nhóm.

### 3.4. Scatter plot và biểu đồ theo nhóm

Histogram mô tả từng biến riêng. Khi cần xem quan hệ giữa hai biến số, có thể dùng scatter plot; khi cần so sánh phân phối một biến giữa các lớp nhãn, có thể dùng boxplot/violin plot theo lớp. Quan hệ nhìn thấy trên biểu đồ **không tự chứng minh quan hệ nhân quả**.

## 4. Biến phân loại: tần suất, tỷ lệ và cardinality

Với biến phân loại \(C\), câu hỏi đầu tiên là **mỗi giá trị xuất hiện bao nhiêu lần** và **chiếm bao nhiêu phần trăm**.

Nếu `device` có 6 bản ghi `Mobile` và 6 bản ghi `Web`, tỷ lệ lần lượt là 50%. Tỷ lệ được tính trên mẫu số đã xác định; phải nói rõ có loại bỏ giá trị thiếu hay xem thiếu là một nhóm riêng.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Frequency** | Số lần xuất hiện | `Mobile`: 6 |
| **Relative frequency** | Tỷ lệ trên tổng số quan sát được tính | `Mobile`: 50% |
| **Cardinality** | Số giá trị phân loại khác nhau | `device`: 2 loại |
| **Rare category** | Nhóm có tần suất rất thấp theo tiêu chí xác định | Một loại thiết bị chỉ có 2 bản ghi |
| **Unknown/unseen category** | Giá trị chưa xuất hiện trong dữ liệu huấn luyện | Loại thiết bị mới sau khi triển khai |

### 4.1. Biểu đồ cột và Pareto

**Bar chart** phù hợp để so sánh số lượng hoặc tỷ lệ của các nhóm. Nên sắp xếp theo thứ tự nghiệp vụ hoặc tần suất, ghi rõ mẫu số và giữ thang trục dễ đọc.

Biểu đồ **Pareto** sắp nhóm từ nhiều đến ít và có thể thêm đường tỷ lệ tích lũy. Nó giúp nhận diện một số nhóm chiếm phần lớn bản ghi, nhưng không có nghĩa những nhóm ít gặp là không quan trọng.

### 4.2. Cardinality cao và nhóm hiếm

Biến như `country`, `course_id`, `teacher_id` hoặc mã chiến dịch có thể có hàng trăm hay hàng nghìn giá trị. Cardinality cao ảnh hưởng đến:

- Số lượng đặc trưng sau one-hot encoding.
- Khả năng mô hình ghi nhớ các nhóm xuất hiện ít.
- Khả năng xử lý category chưa thấy khi dự đoán dữ liệu mới.
- Rủi ro biến định danh trở thành dấu hiệu rò rỉ hoặc proxy cho thời gian/nhóm người dùng.

Không nên gộp mọi nhóm hiếm thành `Other` một cách máy móc. Nhóm hiếm có thể quan trọng về nghiệp vụ, hoặc sự xuất hiện ít là dấu hiệu dữ liệu lỗi. Nếu gộp nhóm, cần quy định ngưỡng, áp dụng **chỉ dựa trên tập train** và có cách xử lý category mới khi inference.

### 4.3. Biến phân loại có thứ bậc

Nếu `Beginner`, `Intermediate`, `Advanced` có thứ tự thật, cần giữ đúng thứ tự đó khi trực quan hóa hoặc mã hóa. Tuy nhiên, ordinal encoding với số 0, 1, 2 ngầm giả định thứ tự và có thể khiến mô hình diễn giải khoảng cách số học không phù hợp. Hãy chọn cách mã hóa theo loại mô hình và ý nghĩa biến.

## 5. Phân phối nhãn mục tiêu

**Nhãn** là đầu ra mà mô hình cần dự đoán. EDA phải xem phân phối nhãn riêng, bởi đây là cơ sở chọn baseline, chỉ số đánh giá, cách chia tập và cách xử lý mất cân bằng.

### 5.1. Bài toán phân loại

Với nhãn nhị phân `completed`:

- Đếm số mẫu lớp 0 và lớp 1.
- Tính tỷ lệ mỗi lớp trên tập dữ liệu có nhãn hợp lệ.
- Kiểm tra nhãn thiếu, giá trị ngoài tập lớp cho phép và thay đổi tỷ lệ theo thời gian/nhóm.
- Xác định lớp nào là lớp cần quan tâm về nghiệp vụ; không mặc định lớp 1 luôn là lớp quan trọng.

Ví dụ, nếu 8/12 bản ghi hoàn tất và 4/12 chưa hoàn tất, phân phối nhãn là **66,7% và 33,3%**. Tập dữ liệu nhỏ này không cân bằng hoàn toàn, nhưng chưa thể kết luận mất cân bằng nghiêm trọng. Cần so với quy mô, mục tiêu và cách lấy mẫu thực tế.

Với phân loại nhiều lớp, cần xem **tần suất từng lớp**, lớp hiếm, nhãn bị nhầm lẫn và liệu một số lớp có quá ít mẫu để đánh giá đáng tin cậy hay không.

### 5.2. Bài toán hồi quy

Nếu nhãn là `score`, cần phân tích phân phối số như một biến mục tiêu:

- Phạm vi hợp lệ, giá trị thiếu và các điểm bất thường.
- Mean, median, quantile, độ lệch và nhiều đỉnh.
- Các vùng nhãn có ít quan sát, có thể khiến mô hình dự đoán kém.
- Mối quan hệ giữa nhãn và từng đặc trưng, đồng thời kiểm tra đặc trưng có tồn tại tại thời điểm dự đoán không.

Không nên tự chia nhãn liên tục thành lớp thấp/trung bình/cao chỉ để dùng biểu đồ phân loại nếu không có lý do nghiệp vụ. Việc phân nhóm làm mất thông tin và có thể che khuất cấu trúc của biến mục tiêu.

### 5.3. Mất cân bằng lớp và hệ quả đánh giá

Nếu 99% mẫu thuộc lớp 0, mô hình luôn dự đoán 0 đạt accuracy 99% nhưng có thể bỏ sót toàn bộ lớp 1. Khi đó nên xem:

- **Confusion matrix** để thấy false positive và false negative.
- **Precision** và **recall** theo lớp.
- **F1-score** nếu cần cân bằng precision và recall.
- **PR-AUC** khi lớp dương hiếm và khả năng tìm đúng lớp dương là trọng tâm.
- **ROC-AUC**, calibration và chi phí quyết định theo mục tiêu thực tế.

Không có một chỉ số tốt nhất cho mọi bài toán. Cần xác định chi phí bỏ sót, báo động nhầm, ngưỡng hành động và cách lấy mẫu kiểm tra. Nếu tập dữ liệu bị lấy mẫu lại theo lớp, tỷ lệ lớp trong dữ liệu có thể **khác tỷ lệ vận hành thực tế**, ảnh hưởng đến xác suất dự đoán và calibration.

## 6. Phân tích phân phối đặc trưng theo nhãn

Sau khi hiểu từng biến riêng, hãy xem **phân phối có điều kiện theo nhãn**. Ví dụ:

- `study_minutes` có khác nhau giữa học viên hoàn tất và chưa hoàn tất không?
- `course_type` có tỷ lệ hoàn tất khác nhau không?
- `device` có liên hệ với nhãn hay không?

Với biến phân loại \(C\) và nhãn \(Y\), bảng chéo có thể biểu diễn:

\[
P(Y=y\mid C=c)
=\frac{\#\{C=c,Y=y\}}{\#\{C=c\}},
\]

miễn là mẫu số của nhóm \(c\) lớn hơn 0 và mẫu được xác định nhất quán.

**Phải chọn đúng mẫu số.** Tỷ lệ `completed=1` trong từng loại khóa học khác với tỷ lệ khóa học thuộc từng loại trong nhóm `completed=1`. Hai đại lượng trả lời hai câu hỏi khác nhau.

### 6.1. Numeric theo từng lớp

Có thể dùng boxplot, histogram tách màu hoặc ECDF để so sánh `study_minutes` theo `completed`. Nên đọc:

- Median và IQR của từng lớp.
- Mức chồng lấp giữa hai phân phối.
- Nhóm có đuôi dài hoặc nhiều điểm ngoại lệ.
- Số quan sát của từng lớp, nhất là lớp hiếm.

Nếu hai phân phối khác nhau, biến có thể hữu ích cho dự đoán, nhưng chưa đủ để khẳng định học lâu **gây ra** hoàn tất. Học viên có động lực cao có thể vừa học lâu vừa có xác suất hoàn tất cao; độ khó học phần cũng có thể ảnh hưởng cả hai.

### 6.2. Categorical theo từng lớp

Với `course_type` và `completed`, bảng chéo theo hàng giúp xem tỷ lệ hoàn tất trong từng loại khóa. Khi nhóm có số lượng nhỏ, tỷ lệ có thể dao động mạnh; nên luôn hiển thị **count cùng percentage**.

Nếu một loại khóa có 1 người và người đó hoàn tất, tỷ lệ là 100% nhưng bằng chứng rất yếu. Tránh xếp hạng nhóm chỉ dựa trên phần trăm mà bỏ qua kích thước mẫu.

### 6.3. Phân tích theo thời gian và nhóm

Phân phối có thể thay đổi theo tuần, khóa học, giảng viên, khu vực hoặc phiên bản sản phẩm. Hãy so sánh:

- Tỷ lệ lớp theo tháng/tuần.
- Median và quantile của biến số theo giai đoạn.
- Nhóm có nhiều dữ liệu thiếu hoặc ngoại lệ.
- Tỷ lệ category mới xuất hiện so với tập train.

Nếu phân phối thay đổi, đó có thể là **data drift** hoặc **concept drift**. Data drift nói về thay đổi phân phối đầu vào; concept drift nói về thay đổi quan hệ giữa đầu vào và nhãn. EDA có thể phát hiện tín hiệu nhưng cần kiểm tra thêm để xác định nguyên nhân.

## 7. Dữ liệu thiếu, ngoại lệ và chất lượng nhãn

### 7.1. Giá trị thiếu

Trước khi tính phân phối, cần đo số lượng và tỷ lệ thiếu cho từng cột. Với dữ liệu có nhiều nhóm, nên xem tỷ lệ thiếu theo thời gian và nhãn:

| Kiểu thiếu (khung lý thuyết) | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **MCAR** | Khả năng thiếu không phụ thuộc dữ liệu quan sát hay chưa quan sát | Giả định mạnh, không nên mặc định |
| **MAR** | Việc thiếu có thể giải thích bằng biến đã quan sát | Có thể cần mô hình hóa cơ chế thiếu theo các biến đó |
| **MNAR** | Khả năng thiếu còn phụ thuộc chính giá trị bị thiếu hoặc yếu tố chưa quan sát | Xử lý khó hơn; chỉ điền median có thể gây sai lệch |

Không nên xóa mọi hàng có giá trị thiếu trước khi tìm hiểu lý do. Ví dụ, thời lượng học thiếu có thể do học viên dùng thiết bị không gửi telemetry; việc thiếu dữ liệu có thể mang thông tin về nhóm thiết bị hoặc quy trình thu thập.

### 7.2. Ngoại lệ không đồng nghĩa với lỗi

Quy tắc IQR có thể đánh dấu một giá trị là ứng viên ngoại lệ, nhưng giá trị đó có thể:

- Là lỗi nhập liệu hoặc sai đơn vị (240 phút bị ghi nhầm thành 240 giờ).
- Là hành vi hiếm nhưng hợp lệ (học viên mở một phiên dài).
- Là trường hợp thuộc một nhóm khác (khóa học đặc biệt).
- Là tín hiệu quan trọng mà mô hình cần học.

Quy trình hợp lý: **phát hiện → kiểm tra nguồn và đơn vị → đối chiếu quy tắc nghiệp vụ → quyết định giữ/sửa/loại có ghi nhận**. Không loại điểm chỉ vì nó làm histogram xấu hoặc làm giảm accuracy.

### 7.3. Nhãn sai hoặc không nhất quán

Nhãn có thể được tạo tự động, do giáo viên gán, hoặc suy ra từ hành vi. Cần kiểm tra:

- Định nghĩa nhãn có nhất quán giữa các khóa học và thời điểm không?
- Nhãn có được ghi trước hay sau thời điểm mô hình cần dự đoán?
- Có nhóm nhãn bị thiếu hoặc gán sai có hệ thống không?
- Các trường hợp khó có cần người chuyên môn xác minh không?

EDA có thể phát hiện phân phối bất thường, nhưng không tự xác định nhãn nào đúng. Muốn kết luận chất lượng nhãn cần quy trình xác minh, lấy mẫu kiểm tra hoặc đánh giá độc lập.

## 8. Ví dụ dữ liệu nhỏ: đọc phân phối trước khi huấn luyện

Bảng sau là **dữ liệu giả lập phục vụ minh họa**, không phải thống kê của một nền tảng thực:

| Học viên | Phút học | Buổi trong 7 ngày | Loại khóa | Thiết bị | Hoàn tất | Điểm |
| --- | ---: | ---: | --- | --- | ---: | ---: |
| S01 | 10 | 1 | Intro | Mobile | 0 | 42 |
| S02 | 15 | 2 | Intro | Mobile | 0 | 48 |
| S03 | 20 | 2 | Intro | Web | 0 | 55 |
| S04 | 25 | 3 | Intro | Mobile | 1 | 65 |
| S05 | 30 | 3 | Advanced | Web | 1 | 70 |
| S06 | 35 | 4 | Advanced | Web | 1 | 72 |
| S07 | 40 | 4 | Advanced | Mobile | 1 | 78 |
| S08 | 45 | 5 | Advanced | Web | 1 | 82 |
| S09 | 50 | 5 | Intro | Mobile | 1 | 85 |
| S10 | 55 | 6 | Advanced | Web | 1 | 88 |
| S11 | 60 | 7 | Intro | Web | 1 | 91 |
| S12 | 240 | 1 | Advanced | Mobile | 0 | 20 |

### 8.1. Nhìn nhanh các phân phối

Từ 12 bản ghi giả lập:

- `study_minutes` có mean khoảng **52,1 phút**, median **37,5 phút**. Giá trị 240 làm mean tăng rõ rệt; phân phối lệch phải.
- `course_type`: Intro 6 bản ghi, Advanced 6 bản ghi; mỗi loại chiếm 50%.
- `device`: Mobile 6, Web 6; mỗi loại chiếm 50%.
- `completed`: lớp 1 có 8 bản ghi (66,7%), lớp 0 có 4 bản ghi (33,3%).
- `score` có khoảng giá trị từ 20 đến 91; cần xác định đây là nhãn cần dự đoán hay thông tin chỉ xuất hiện sau mốc dự đoán.

Với quy tắc IQR trên `study_minutes`, \(Q_1=23{,}75\), \(Q_3=51{,}25\), \(IQR=27{,}5\). Cận trên là \(51{,}25+1{,}5(27{,}5)=92{,}5\); giá trị 240 được đánh dấu là **ứng viên ngoại lệ**. Chưa có căn cứ để loại S12: cần kiểm tra xem đây là phiên học hợp lệ, lỗi ghi nhận hay khác biệt đơn vị.

### 8.2. So sánh theo nhãn

Trong bảng giả lập, bốn học viên chưa hoàn tất gồm S01, S02, S03 và S12. Thời lượng của S12 là 240 phút, trong khi ba học viên còn lại có 10, 15 và 20 phút. Điều này làm nhóm chưa hoàn tất có phân phối thời lượng rộng và lệch phải; mean của nhóm có thể gây hiểu lầm. Nên xem median, IQR và từng bản ghi.

Ví dụ này **không chứng minh** thời lượng học cao làm giảm khả năng hoàn tất. S12 có thể là lỗi dữ liệu, học viên gặp khó khăn, hoặc một trường hợp thực tế khác. Cỡ mẫu chỉ có 12, không đủ để suy luận ổn định về khác biệt nhóm.

## 9. Thực hành Python với pandas và Matplotlib

Đoạn mã dưới đây tạo lại bộ dữ liệu minh họa, sau đó tính thống kê số, bảng tần suất, phân phối nhãn, dữ liệu thiếu, bảng chéo và vẽ một số biểu đồ. Cài các thư viện nếu môi trường chưa có:

```bash
python -m pip install pandas numpy matplotlib
```

### 9.1. Tạo dữ liệu và kiểm tra cấu trúc

```python
import pandas as pd
import matplotlib.pyplot as plt

data = [
    ("S01", 10, 1, "Intro", "Mobile", 0, 42),
    ("S02", 15, 2, "Intro", "Mobile", 0, 48),
    ("S03", 20, 2, "Intro", "Web", 0, 55),
    ("S04", 25, 3, "Intro", "Mobile", 1, 65),
    ("S05", 30, 3, "Advanced", "Web", 1, 70),
    ("S06", 35, 4, "Advanced", "Web", 1, 72),
    ("S07", 40, 4, "Advanced", "Mobile", 1, 78),
    ("S08", 45, 5, "Advanced", "Web", 1, 82),
    ("S09", 50, 5, "Intro", "Mobile", 1, 85),
    ("S10", 55, 6, "Advanced", "Web", 1, 88),
    ("S11", 60, 7, "Intro", "Web", 1, 91),
    ("S12", 240, 1, "Advanced", "Mobile", 0, 20),
]

columns = [
    "student_id", "study_minutes", "sessions_7d",
    "course_type", "device", "completed", "score"
]
df = pd.DataFrame(data, columns=columns)

df.info()
print(df.head())
print("Duplicate rows:", df.duplicated().sum())
print("Duplicate student IDs:", df["student_id"].duplicated().sum())
```

`student_id` được giữ để kiểm tra bản ghi nhưng **không** được đưa mặc định vào tập đặc trưng. Trong dự án thực tế, hãy kiểm tra kiểu dữ liệu, đơn vị, phạm vi hợp lệ và khóa định danh theo định nghĩa nguồn dữ liệu.

### 9.2. Thống kê và biểu đồ biến số

```python
numeric_cols = ["study_minutes", "sessions_7d", "score"]

print(df[numeric_cols].describe(
    percentiles=[0.05, 0.25, 0.50, 0.75, 0.95]
).T)

fig, axes = plt.subplots(1, len(numeric_cols), figsize=(13, 3.5))
for ax, col in zip(axes, numeric_cols):
    ax.hist(df[col].dropna(), bins="auto", edgecolor="black")
    ax.set_title(col)
    ax.set_ylabel("Count")
plt.tight_layout()
plt.show()

fig, ax = plt.subplots(figsize=(6, 4))
df.boxplot(column="study_minutes", by="completed", ax=ax)
ax.set_title("Study minutes by completion label")
ax.set_xlabel("completed (0/1)")
ax.set_ylabel("Minutes")
fig.suptitle("")
plt.tight_layout()
plt.show()
```

Histogram giúp nhìn hình dạng từng biến; boxplot theo `completed` so sánh trung tâm và độ phân tán giữa hai lớp. Với dữ liệu thật, nên cân nhắc trục log khi đuôi rất dài, nhưng phải ghi rõ biến đổi và không che mất số lượng quan sát bằng cách chỉ trình bày biểu đồ đã biến đổi.

### 9.3. Bảng tần suất biến phân loại và nhãn

```python
categorical_cols = ["course_type", "device"]

for col in categorical_cols:
    counts = df[col].value_counts(dropna=False)
    proportions = df[col].value_counts(
        normalize=True, dropna=False
    )
    summary = pd.DataFrame({
        "count": counts,
        "proportion": proportions,
    })
    print(f"\n{col}")
    print(summary)

label_counts = df["completed"].value_counts(dropna=False).sort_index()
label_rates = df["completed"].value_counts(
    normalize=True, dropna=False
).sort_index()
print("\nLabel counts:")
print(label_counts)
print("\nLabel proportions:")
print(label_rates)

label_counts.plot(kind="bar", rot=0, title="Completion label distribution")
plt.xlabel("completed")
plt.ylabel("Count")
plt.tight_layout()
plt.show()
```

### 9.4. Phân phối theo nhãn và dữ liệu thiếu

```python
# Tỷ lệ hoàn tất trong từng loại khóa; normalize="index" chia theo từng hàng.
course_by_label = pd.crosstab(
    df["course_type"],
    df["completed"],
    normalize="index",
)
print("Completion proportion within each course type:")
print(course_by_label)

# Đếm và tính tỷ lệ thiếu theo cột.
missing_summary = pd.DataFrame({
    "missing_count": df.isna().sum(),
    "missing_rate": df.isna().mean(),
})
print("Missingness:")
print(missing_summary)

# ECDF của thời lượng học.
values = df["study_minutes"].dropna().sort_values()
ecdf = [(i + 1) / len(values) for i in range(len(values))]
plt.step(values, ecdf, where="post")
plt.xlabel("Study minutes")
plt.ylabel("Empirical cumulative proportion")
plt.title("ECDF of study minutes")
plt.tight_layout()
plt.show()
```

`normalize="index"` tạo tỷ lệ theo **từng loại khóa**. Nếu đổi thành `normalize="columns"`, câu hỏi sẽ thành tỷ lệ loại khóa trong từng lớp nhãn. Luôn đọc lại mẫu số trước khi diễn giải bảng chéo.

### 9.5. Quy tắc IQR chỉ để đánh dấu ứng viên

```python
col = "study_minutes"
q1 = df[col].quantile(0.25)
q3 = df[col].quantile(0.75)
iqr = q3 - q1
lower = q1 - 1.5 * iqr
upper = q3 + 1.5 * iqr

candidates = df.loc[
    (df[col] < lower) | (df[col] > upper),
    ["student_id", col, "completed"],
]
print("IQR bounds:", lower, upper)
print("Potential outliers:")
print(candidates)
```

Kết quả của dữ liệu minh họa đánh dấu S12. Hãy xem đây là **danh sách cần điều tra**, không phải lệnh xóa dòng. Nếu cần biến đổi, điền thiếu, gộp category hoặc chuẩn hóa, hãy ước lượng tham số biến đổi từ **tập train** rồi áp dụng lên validation/test để tránh rò rỉ.

## 10. EDA phải gắn với thời điểm dự đoán và cách chia dữ liệu

Một phân phối đẹp trên toàn bộ dữ liệu vẫn có thể dẫn đến mô hình không dùng được nếu EDA và tiền xử lý vô tình nhìn thấy dữ liệu tương lai.

### 10.1. Phân biệt dữ liệu có sẵn và dữ liệu phát sinh sau mục tiêu

Giả sử dự đoán `completed` tại ngày thứ 7 của khóa học. Khi đó:

- `sessions_7d` và `study_minutes` tính đến hết ngày thứ 7 có thể là đặc trưng nếu hệ thống thực sự có chúng tại thời điểm đó.
- `score` của bài kiểm tra cuối khóa, ngày hoàn tất và số buổi học sau ngày thứ 7 là dữ liệu **tương lai**; không được dùng làm đặc trưng cho dự đoán tại ngày thứ 7.
- `student_id` có thể vô tình mã hóa thời gian đăng ký hoặc nhóm người dùng; không đưa vào mô hình chỉ vì nó là cột số/chuỗi.

Mỗi đặc trưng cần một **định nghĩa thời điểm**: nó được tính từ dữ liệu nào, có sẵn lúc nào, cửa sổ quan sát bắt đầu/kết thúc ở đâu.

### 10.2. Chọn cách chia train/validation/test

| Cấu trúc dữ liệu | Cách chia thường cần cân nhắc | Rủi ro nếu chia ngẫu nhiên đơn giản |
| --- | --- | --- |
| Bản ghi độc lập, cùng phân phối | Random split; stratify theo nhãn khi phù hợp | Lớp hiếm có thể biến mất ở một tập nhỏ |
| Nhiều dòng của cùng học viên | Group split theo học viên | Một người xuất hiện ở cả train và test |
| Dữ liệu theo thời gian | Time-based split | Dùng dữ liệu tương lai để dự đoán quá khứ |
| Nhiều khóa học/đơn vị | Group hoặc temporal split theo mục tiêu triển khai | Kết quả quá lạc quan vì train/test dùng chung nhóm |

**Stratified split** giữ tỷ lệ lớp gần nhau giữa các tập khi thích hợp, nhưng không thay thế group split hoặc time split nếu dữ liệu có phụ thuộc theo người hay thời gian. Không phải lúc nào cũng nên cố giữ cùng phân phối: nếu mục tiêu là kiểm tra khả năng hoạt động trên một giai đoạn hoặc nhóm mới, tập kiểm thử cần phản ánh đúng điều kiện mới đó.

### 10.3. Tiền xử lý phải học từ train

Các bước như chuẩn hóa, điền giá trị thiếu, xác định category hiếm, chọn ngưỡng ngoại lệ hoặc giảm chiều có thể **học tham số từ dữ liệu**. Quy trình an toàn:

1. Chia train/validation/test theo thiết kế phù hợp.
2. `fit` bước tiền xử lý trên train.
3. `transform` train, validation và test bằng đúng đối tượng đã fit.
4. Không chọn cách xử lý dựa trên kết quả test rồi tiếp tục báo test là đánh giá độc lập.

Khi dùng scikit-learn, có thể đóng gói bước tiền xử lý trong **Pipeline** và **ColumnTransformer** để bảo đảm việc fit diễn ra đúng trong từng fold của cross-validation.

## 11. Checklist diễn giải phân phối

| Nhóm câu hỏi | Điều cần ghi lại |
| --- | --- |
| **Kiểu biến** | Numeric, count, nominal, ordinal, ID hay target? Đơn vị và miền giá trị hợp lệ? |
| **Phân phối số** | Mean, median, quantile, IQR, độ lệch, nhiều đỉnh, vùng dồn giá trị? |
| **Phân phối phân loại** | Count, tỷ lệ, cardinality, nhóm hiếm, giá trị mới/không hợp lệ? |
| **Phân phối nhãn** | Lớp nào chiếm ưu thế, nhãn thiếu, nhãn hiếm, phạm vi và hình dạng nếu hồi quy? |
| **Theo nhóm** | Phân phối có khác theo nhãn, thời gian, khóa học hay nhóm người dùng? Mẫu số có rõ? |
| **Chất lượng** | Có trùng bản ghi, thiếu dữ liệu, ngoại lệ, sai đơn vị hoặc nhãn không nhất quán? |
| **Thời điểm** | Mỗi đặc trưng có tồn tại tại thời điểm dự đoán? Có leakage? |
| **Khái quát hóa** | Phân phối train/test có khác? Có drift, nhóm mới hoặc dữ liệu ngoài miền? |
| **Hành động tiếp theo** | Cần xác minh nguồn, biến đổi, thu thập thêm, điều chỉnh cách chia hay giữ nguyên? |

Một báo cáo EDA tốt không chỉ có biểu đồ. Nó phải ghi rõ **phát hiện, bằng chứng, giới hạn và quyết định tiếp theo**. Ví dụ: “Thời lượng có đuôi phải do một bản ghi 240 phút; chưa loại bản ghi, cần xác minh đơn vị và nguồn telemetry” hữu ích hơn câu “dữ liệu có outlier nên xóa”.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| Mean luôn đại diện tốt cho dữ liệu | Với phân phối lệch hoặc có ngoại lệ, median và quantile thường dễ diễn giải hơn |
| Histogram cho thấy hình dạng duy nhất của dữ liệu | Kết quả phụ thuộc bins; nên đối chiếu ECDF, boxplot và thống kê |
| Mọi điểm ngoài whisker đều là lỗi | IQR chỉ đánh dấu ứng viên; cần kiểm tra ngữ cảnh và nguồn |
| Mã định danh dạng số là biến số | Thứ tự số của ID thường không có ý nghĩa định lượng |
| Biến phân loại ít gặp có thể xóa | Nhóm hiếm có thể quan trọng hoặc biểu thị lỗi cần điều tra |
| Nhãn 70/30 là mất cân bằng nghiêm trọng | Mức độ phụ thuộc bài toán, chi phí sai và baseline |
| Accuracy cao chứng minh mô hình tốt | Có thể do lớp đa số; cần xem precision/recall, PR-AUC và chi phí |
| Hai nhóm có tỷ lệ khác nhau nghĩa là có quan hệ nhân quả | EDA mô tả liên hệ, không tự xác lập nguyên nhân |
| Bảng chéo phần trăm nào cũng dùng cùng mẫu số | Phải xác định normalize theo hàng, cột hay toàn bộ |
| Điền thiếu hoặc chuẩn hóa trên toàn bộ dữ liệu là vô hại | Có thể gây leakage; fit preprocessing trên train |
| Phân phối train và test giống nhau là đủ | Còn cần kiểm tra leakage, nhãn, nhóm và thời điểm triển khai |

## 13. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — Đọc phân phối biến số

Với `study_minutes` trong bảng ở mục 8:

1. Tính mean và median.
2. Dùng \(Q_1=23{,}75\), \(Q_3=51{,}25\) để tính IQR và cận trên theo quy tắc \(1{,}5IQR\).
3. Nêu bản ghi bị đánh dấu ứng viên ngoại lệ.
4. Nêu hai giả thuyết khác nhau có thể giải thích giá trị đó và dữ liệu cần kiểm tra để phân biệt.

### Bài tập 2 — Phân phối biến phân loại và nhãn

Từ 12 bản ghi giả lập:

1. Tính tần suất và tỷ lệ Intro/Advanced.
2. Tính tỷ lệ lớp `completed=0` và `completed=1`.
3. Tính tỷ lệ hoàn tất trong nhóm Intro và Advanced.
4. Vì sao không thể kết luận loại khóa gây ra khác biệt tỷ lệ hoàn tất?

### Bài tập 3 — Chọn cách chia dữ liệu

Một học viên có thể tạo nhiều bản ghi phiên học trong nhiều tuần. Mục tiêu là dự đoán khả năng hoàn tất của **học viên mới** ở khóa sắp mở. Hãy đề xuất cách chia train/test và giải thích vì sao random split từng dòng có thể gây đánh giá quá lạc quan.

### Bài tập 4 — Nhận diện leakage

Mục tiêu là dự đoán tại ngày thứ 7 xem học viên có hoàn tất khóa học hay không. Các cột có sẵn gồm:

- Số buổi học trong 7 ngày đầu.
- Tổng số buổi học đến khi kết thúc khóa.
- Điểm bài kiểm tra cuối khóa.
- Loại thiết bị được ghi nhận trong 7 ngày đầu.

Hãy xác định cột nào có thể dùng, cột nào có nguy cơ leakage và lý do.

### Gợi ý tự đối chiếu

**Bài 1:** Tổng thời lượng là 625 phút, mean \(625/12\approx52{,}1\); median là \((35+40)/2=37{,}5\). IQR \(=51{,}25-23{,}75=27{,}5\); cận trên \(=51{,}25+1{,}5(27{,}5)=92{,}5\). S12 (240 phút) là ứng viên ngoại lệ. Có thể là lỗi đơn vị/ghi nhận, hoặc phiên học thật nhưng rất dài; cần kiểm tra log gốc, cách tính phiên và quy tắc giới hạn thời lượng.

**Bài 2:** Intro có 6/12 (50%), Advanced có 6/12 (50%). `completed=1` có 8/12 (66,7%), `completed=0` có 4/12 (33,3%). Intro hoàn tất 3/6 (50%); Advanced hoàn tất 5/6 (83,3%). Chênh lệch trong bảng giả lập chỉ mô tả 12 bản ghi; cỡ mẫu nhỏ và yếu tố gây nhiễu khiến không thể kết luận loại khóa gây ra khác biệt.

**Bài 3:** Nếu triển khai trên học viên mới, nên tách theo **student_id** để một học viên không xuất hiện ở cả train và test; có thể kết hợp thời gian nếu khóa sắp mở là tương lai. Random split theo dòng có thể để những phiên gần nhau của cùng học viên rơi vào hai tập, khiến mô hình học đặc điểm cá nhân đã thấy.

**Bài 4:** Số buổi trong 7 ngày đầu và thiết bị ghi nhận trong 7 ngày đầu có thể dùng nếu chúng thật sự sẵn có tại thời điểm dự đoán. Tổng số buổi đến cuối khóa và điểm cuối khóa xuất hiện sau ngày thứ 7, nên gây leakage cho mục tiêu dự đoán tại ngày 7.

## 14. Ghi nhớ

Khi phân tích phân phối, hãy lần lượt trả lời:

1. **Biến này đại diện cho điều gì?** Xác định kiểu, đơn vị, vai trò đặc trưng/nhãn và thời điểm có dữ liệu.
2. **Giá trị tập trung ở đâu và phân tán thế nào?** Xem mean, median, quantile, IQR và hình dạng phân phối.
3. **Các nhóm xuất hiện với tỷ lệ nào?** Đọc count, percentage, cardinality và nhóm hiếm.
4. **Nhãn có phân phối ra sao?** Kiểm tra lớp đa số/hiếm, phạm vi nhãn và chất lượng ghi nhận.
5. **Phân phối thay đổi theo nhóm hay thời gian không?** So sánh có điều kiện, ghi rõ mẫu số và tránh kết luận nhân quả.
6. **Phát hiện có dẫn đến hành động nào?** Xác minh ngoại lệ, tìm nguyên nhân thiếu dữ liệu, tránh leakage và chọn phép đánh giá phù hợp.

EDA không phải bước trang trí bằng biểu đồ trước khi huấn luyện. Nó là cách **kiểm tra giả định về dữ liệu**, nhận diện vấn đề có thể làm sai mô hình và đặt nền tảng cho việc xây dựng đặc trưng, chọn thuật toán, đánh giá sai số và kiểm tra khả năng khái quát hóa.
