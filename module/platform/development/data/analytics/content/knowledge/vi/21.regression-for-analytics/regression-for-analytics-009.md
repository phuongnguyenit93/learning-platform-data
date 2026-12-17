# Regularization khi mục tiêu chính là dự đoán

Một nhóm dữ liệu của nền tảng cho thuê thiết bị muốn dự báo **giá trị các đơn thuê được xác nhận trong bảy ngày sắp tới** để lên kế hoạch năng lực vận hành. Bảng dữ liệu có lượt truy cập, lượt truy cập di động, ngân sách tiếp thị, mức giá niêm yết, lịch khuyến mãi và kênh truy cập. Hai biến lưu lượng truy cập **rất tương quan** vì lượt di động là một phần lớn của tổng lượt. Khi thêm nhiều đặc trưng, hồi quy tuyến tính thông thường có thể khớp dữ liệu huấn luyện tốt nhưng hệ số thay đổi mạnh, và sai số dự báo trên những tuần chưa thấy không được cải thiện.

Nhóm không cần kết luận rằng “thêm một lượt truy cập **gây ra** bao nhiêu triệu đồng giá trị đặt thuê”. Mục tiêu chính của họ là **dự đoán tốt trên những tuần tương lai**. Đây là tình huống nên cân nhắc **regularization (điều chuẩn)**: cho mô hình chấp nhận một mức sai lệch có kiểm soát ở dữ liệu huấn luyện để giảm độ phức tạp, giảm phương sai ước lượng và có thể cải thiện kết quả **ngoài mẫu**.

Bài thuộc chương **Hồi quy cho phân tích** của học phần **DATA_ANALYTICS**. Phạm vi học phần là chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài học tập trung vào việc **dùng regularization phục vụ dự báo**, phân biệt **Ridge (L2), Lasso (L1), Elastic Net**, chọn mức phạt bằng validation và kiểm định chéo, chuẩn hóa biến trong pipeline, xử lý đặc trưng tương quan và báo cáo hiệu năng đúng thời điểm.

**Nguyên tắc quan trọng:** regularization không mặc nhiên làm mọi mô hình tốt hơn. Nó tạo **đánh đổi bias–variance**. Mức điều chuẩn chỉ đáng chọn nếu kết quả trên dữ liệu **không tham gia huấn luyện và chọn tham số** hỗ trợ quyết định đó; đặc biệt phải so với **baseline** và một mô hình **không điều chuẩn**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa **độ khớp dữ liệu huấn luyện**, **khả năng khái quát hóa** và **rủi ro overfitting** khi mục tiêu là dự báo.
2. Viết và diễn giải hàm mục tiêu của **Ridge/L2**, **Lasso/L1** và **Elastic Net**, hiểu ý nghĩa của `alpha`, `l1_ratio` và `C` trong các thư viện thông dụng.
3. Nhận biết vì sao **đa cộng tuyến**, nhiều biến so với số dòng, biến nhiễu và đặc trưng mã hóa có thể khiến hệ số thiếu ổn định.
4. Phân biệt **Ridge làm co hệ số**, **Lasso có thể đưa hệ số về đúng 0**, và **Elastic Net phối hợp hai loại phạt**.
5. Thiết lập **scaling, one-hot encoding và mô hình** trong cùng một `Pipeline` để tránh rò rỉ tiền xử lý.
6. Chọn thuật toán/mức regularization bằng **cross-validation trên tập phát triển**, giữ riêng validation và **test cuối**.
7. Sử dụng **TimeSeriesSplit với gap** khi dữ liệu theo tuần có nhãn đến trễ; phân biệt thời điểm đặc trưng được biết và thời điểm nhãn đã trưởng thành.
8. Đánh giá dự báo liên tục với **MAE, RMSE, R²**, so baseline và hiểu hạn chế của từng metric.
9. Kiểm tra hệ số, độ ổn định, độ nhạy theo thời gian/phân khúc và tránh diễn giải hệ số dự báo như tác động nhân quả.
10. Thiết kế quy trình có thể tái lập bằng pandas, NumPy và scikit-learn, với một bộ dữ liệu **mô phỏng tự chứa**.

## 2. Vì sao regularization có ích khi đích đến là dự đoán?

### 2.1. Mô hình tốt trên train chưa chắc tốt trong tương lai

Giả sử từ `n` tuần lịch sử, ta muốn ước lượng:

\[
y_i=\beta_0+\beta_1x_{i1}+\cdots+\beta_px_{ip}+\varepsilon_i.
\]

Nếu chỉ tìm hệ số làm nhỏ tổng bình phương sai số trên train, mô hình có thể **học cả nhiễu ngẫu nhiên** chứ không chỉ quan hệ lặp lại được. Kết quả:

- Sai số trên train nhỏ, nhưng validation/test lại lớn.
- Hệ số rất lớn với các biến tương quan mạnh, có khi trái dấu chỉ để bù trừ nhau.
- Thêm/bớt vài tuần dữ liệu khiến hệ số thay đổi mạnh.
- Dự báo cho tổ hợp đặc trưng chưa gặp có thể cực đoan.

Đây là vấn đề **overfitting** và **độ bất ổn khi ước lượng**. Một nguyên nhân thường gặp là dữ liệu có quá nhiều đặc trưng so với thông tin độc lập thật; một nguyên nhân khác là các cột gần như diễn tả cùng một tín hiệu.

### 2.2. Đánh đổi bias–variance

Một mô hình rất linh hoạt thường có **bias thấp trên cấu trúc quan sát** nhưng **variance cao** khi tập train thay đổi. Điều chuẩn làm hệ số “ít tự do hơn”, có thể:

- Tăng một phần bias vì hệ số bị kéo về 0.
- Giảm variance của ước lượng và độ nhạy với nhiễu.
- Giảm sai số dự báo **trên phân phối tương lai tương tự** khi giảm variance có ích hơn bias tăng thêm.

Tuy nhiên:

- Phạt quá yếu có thể gần như **không giải quyết overfitting**.
- Phạt quá mạnh có thể khiến dự báo gần giá trị trung bình/baseline và **underfit**.
- Nếu dữ liệu thay đổi cơ chế mạnh giữa train và test, điều chuẩn **không tự sửa được distribution shift**.
- Nếu có **target leakage**, regularization không làm biến tương lai trở nên hợp lệ.

### 2.3. Mục tiêu dự báo khác mục tiêu diễn giải

| Câu hỏi | Ưu tiên | Cảnh báo |
|---|---|---|
| “Tuần tới giá trị đặt thuê được xác nhận khoảng bao nhiêu?” | **Sai số ngoài mẫu**, khả năng cập nhật, độ ổn định | Regularization là ứng viên hữu ích |
| “Tăng ngân sách quảng cáo 1 triệu VND sẽ **gây tăng** bao nhiêu giá trị đặt thuê?” | Thiết kế nhân quả, can thiệp, nhiễu, sai số ước lượng | Hệ số Ridge/Lasso **không tự là tác động nhân quả** |
| “Biến nào thực sự có liên quan sau khi kiểm soát biến khác?” | Định nghĩa quan hệ, chọn biến dựa trên lý thuyết, bất định | Lasso chọn biến không cung cấp p-value suy luận hợp lệ theo cách thông thường |
| “Có cần giảm số đặc trưng để chạy nhanh hơn không?” | Chi phí triển khai, độ ổn định, khả năng giám sát | Không xóa biến chỉ vì một lần Lasso cho hệ số 0 |

**Đừng dùng kết luận “Lasso chọn biến A” thay bằng “A là nguyên nhân quan trọng nhất”.** Mục tiêu của penalty là tối ưu dự báo theo hàm mất mát và giả định mô hình, không xác nhận quan hệ nhân quả.

## 3. Hồi quy không điều chuẩn (OLS) làm điểm xuất phát

Với target liên tục `y`, hồi quy bình phương tối thiểu thông thường (ordinary least squares, OLS) tìm:

\[
\widehat\beta_{\mathrm{OLS}}
=\underset{\beta_0,\beta}{\arg\min}
\sum_{i=1}^n\left(y_i-\beta_0-\boldsymbol{x}_i^\top\beta\right)^2.
\]

Ở đây:

- `n`: số đơn vị quan sát; trong ví dụ sắp tới là **tuần**.
- `p`: số biến giải thích sau mã hóa.
- `\beta_0`: hệ số chặn (*intercept*).
- `\beta_j`: hệ số của đặc trưng `j`.
- `y_i-\hat y_i`: phần dư trên một tuần.

Nếu hai cột `visits_prev_7d` và `mobile_visits_prev_7d` gần như tuyến tính với nhau, nhiều tổ hợp hệ số có thể tạo dự báo tương tự nhau trên train. OLS có thể khó xác định **đóng góp riêng** của từng biến; hệ số rất nhạy khi dữ liệu thay đổi.

**Quan trọng:** đa cộng tuyến không tự có nghĩa sai số dự báo luôn tệ. Có những bài toán mà OLS vẫn dự đoán tốt mặc dù hệ số bất ổn. Vì vậy cần **đánh giá thật trên validation** thay vì chọn Ridge chỉ vì nghe thấy từ “collinearity”.

### 3.1. Ví dụ trực giác về shrinkage

Giả sử chỉ có **một biến đã được đưa về trung bình 0**, các cặp:

\[
x=(-2,-1,1,2),\qquad y=2x=(-4,-2,2,4).
\]

Khi không phạt, OLS cho hệ số dốc **2**, không có sai số trên train. Với Ridge:

\[
\min_{\beta}\sum_i(y_i-\beta x_i)^2+\alpha\beta^2,
\]

nghiệm khi `x` và `y` đã được căn giữa:

\[
\widehat\beta_{\mathrm{Ridge}}
=\frac{\sum_i x_i y_i}{\sum_i x_i^2+\alpha}.
\]

Ở đây `\sum x_iy_i=20`, `\sum x_i^2=10`; với `\alpha=5`, hệ số là:

\[
\widehat\beta_{\mathrm{Ridge}}=\frac{20}{10+5}
=\frac43\approx1.3333.
\]

Regularization làm hệ số giảm từ 2 xuống khoảng 1,33, đồng thời **tăng sai số trên chính bốn điểm train** vốn hoàn hảo. Trong ví dụ không có nhiễu này, Ridge không có lý do chắc chắn sẽ dự báo tốt hơn OLS. **Shrinkage có lợi khi nó giải quyết được variance/nhiễu**, không phải chỉ vì hệ số nhỏ.

## 4. Ridge (L2): co hệ số để giảm độ nhạy

### 4.1. Hàm mục tiêu

Một dạng thường gặp:

\[
\underset{\beta_0,\beta}{\min}
\left[
\sum_{i=1}^n
(y_i-\beta_0-\boldsymbol{x}_i^\top\beta)^2
+\alpha\sum_{j=1}^p\beta_j^2
\right],
\qquad \alpha\ge0.
\]

Trong scikit-learn, `Ridge(alpha=...)` dùng dạng **tổng bình phương phần dư + `alpha` lần tổng bình phương hệ số**. Đừng so giá trị số `alpha` của Ridge trực tiếp với `alpha` của Lasso vì cách chuẩn hóa hàm mất mát và dạng penalty khác.

**L2** là bình phương độ lớn hệ số:

\[
\lVert\beta\rVert_2^2=\sum_j\beta_j^2.
\]

Với `alpha` tăng:

- Hệ số (không bao gồm intercept trong thiết lập thông dụng) có xu hướng bị co mạnh hơn.
- Các biến tương quan cao có thể cùng giữ đóng góp thay vì buộc chọn một biến.
- Mô hình có thể ổn định hơn.
- Phạt quá mạnh sẽ làm dự báo kém đi.

Ridge **thường không đưa hệ số về đúng 0** như Lasso. Nếu cần dự đoán tốt khi nhiều biến mang tín hiệu tương tự nhau, Ridge là baseline có điều chuẩn đáng thử.

### 4.2. Ridge không có nghĩa “giữ mọi biến là tốt”

Ridge co hệ số nhưng vẫn có thể:

- Giữ biến bị rò rỉ tương lai.
- Giữ biến đo không ổn định hoặc thiếu rất nhiều.
- Dự báo sai trên kênh mới/chính sách giá mới.
- Đưa ra hệ số khó giải thích khi các biến gần đồng tuyến.

**Phải làm data quality và feature audit trước.** Regularization hỗ trợ kiểm soát độ phức tạp; nó không thay thế kiểm tra nghiệp vụ.

## 5. Lasso (L1): một số hệ số có thể thành đúng 0

### 5.1. Hàm mục tiêu

Với `Lasso(alpha=...)` trong scikit-learn, hàm mất mát được viết:

\[
\underset{\beta_0,\beta}{\min}
\left[
\frac{1}{2n}
\sum_{i=1}^n
(y_i-\beta_0-\boldsymbol{x}_i^\top\beta)^2
+\alpha\sum_{j=1}^p|\beta_j|
\right].
\]

**L1** là:

\[
\lVert\beta\rVert_1=\sum_j|\beta_j|.
\]

L1 có thể tạo **nghiệm sparse**: một số `\hat\beta_j=0` đúng bằng 0. Đây là lợi thế nếu muốn mô hình đơn giản hơn hoặc có nhiều biến nhiễu, nhưng không đảm bảo hiệu năng tốt hơn Ridge.

### 5.2. Khi hai biến gần như diễn tả cùng một tín hiệu

Giả sử có:

- Tổng lượt truy cập tuần trước.
- Số lượt từ di động tuần trước, chiếm phần lớn tổng lượt.

Hai biến thường có **tương quan dương mạnh**. Lasso có thể chọn tổng lượt và đưa hệ số mobile về 0, hoặc ngược lại, tùy biến động rất nhỏ của train và `alpha`. Việc đổi biến được chọn giữa hai lần huấn luyện không chứng minh một tín hiệu “không liên quan” về nghiệp vụ.

**Đừng coi một tập hệ số khác 0 trong một lần chạy là danh sách đặc trưng quan trọng đã được xác minh.** Muốn đánh giá ổn định chọn biến, có thể xem qua nhiều lần chia dữ liệu theo thiết kế hợp lệ hoặc dùng phương pháp lựa chọn ổn định, nhưng vẫn phải tách mục tiêu dự báo khỏi suy luận nguyên nhân.

### 5.3. Trường hợp Lasso không thuận lợi

- Nhiều đặc trưng **cùng hữu ích và tương quan cao**: chọn một biến tùy ý có thể bất ổn.
- Mối quan hệ thật phân bố trên nhiều biến yếu: penalty L1 có thể **xóa cả tín hiệu nhỏ**.
- Mã hóa category nhiều cột: một số mức bị triệt tiêu có thể khó diễn giải và phụ thuộc cách mã.
- Dữ liệu nhỏ: tập biến được chọn có thể thay đổi mạnh khi thêm vài quan sát.

Khi đó nên so **Ridge** và **Elastic Net**, chứ không mặc định Lasso tốt nhất vì tiết kiệm feature.

## 6. Elastic Net: kết hợp L1 và L2

Trong scikit-learn, `ElasticNet(alpha=..., l1_ratio=r)` với `0<r≤1` tối ưu:

\[
\underset{\beta_0,\beta}{\min}
\left[
\frac{1}{2n}\sum_{i=1}^n
(y_i-\beta_0-\boldsymbol{x}_i^\top\beta)^2
+\alpha r\sum_j|\beta_j|
+\frac{\alpha(1-r)}{2}\sum_j\beta_j^2
\right].
\]

- `alpha`: cường độ phạt tổng.
- `l1_ratio=r`: phần đóng góp theo L1 so với L2 theo tham số hóa này.
- `r=1`: khớp dạng Lasso với cùng `alpha`.
- `0<r<1`: phối hợp lựa chọn biến và co hệ số.
- `r=0` về công thức chỉ còn L2 nhưng triển khai `ElasticNet` thuần L2 có cảnh báo/không tối ưu bằng `Ridge` chuyên dụng.

Elastic Net là ứng viên khi có **nhiều biến tương quan** và vẫn muốn một số hệ số bằng 0. Nó không phải “Lasso và Ridge cộng lại nên chắc tốt nhất”. Cần đánh giá `alpha`, `l1_ratio` và hiệu năng ngoài mẫu.

### 6.1. Bảng so sánh

| Mô hình | Phạt | Hành vi hệ số thường gặp | Khi nên thử | Rủi ro |
|---|---|---|---|---|
| **OLS** | Không | Hệ số có thể rất lớn/bất ổn khi X tương quan | Baseline tuyến tính, ít biến, dữ liệu đủ | Overfit, đa cộng tuyến |
| **Ridge** | `L2` | Co liên tục, thường không triệt tiêu đúng 0 | Nhiều biến có tín hiệu chồng lấn | Giữ biến không cần thiết, underfit nếu phạt mạnh |
| **Lasso** | `L1` | Một số hệ số bằng 0 | Nhiều biến nhiễu, muốn mô hình sparse | Chọn biến không ổn định khi tương quan |
| **Elastic Net** | `L1 + L2` | Vừa co vừa có thể chọn biến | Nhiều biến, nhóm tương quan | Thêm tham số cần tune, vẫn có thể underfit |

**Mọi so sánh phải thực hiện trên cùng dữ liệu, cùng cách chia và metric phù hợp.** Không so MAE của Ridge ở tập test với MAE của OLS ở tập train.

## 7. Đơn vị đo và scaling: bước không thể bỏ qua

Trong tình huống dự báo đặt thuê:

- `visits_prev_7d` có thể từ **1.000–3.000 lượt**.
- `listed_daily_rate_vnd` ở khoảng **200.000 VND/ngày**.
- `planned_ads_budget_million` vào khoảng **20–40 triệu VND**.
- `promo_scheduled_next_7d` là **0/1**.

Nếu phạt trực tiếp **hệ số** mà không chuẩn hóa, đổi đơn vị từ VND sang **triệu VND** làm thay đổi thang của hệ số, từ đó **thay đổi penalty thực tế** cho cùng một tác động dự báo.

### 7.1. Chuẩn hóa trước khi phạt

Với một biến số trên **train**:

\[
z_{ij}=\frac{x_{ij}-\overline x_{j,\mathrm{train}}}
{s_{j,\mathrm{train}}},
\]

trong đó `s` là thang đo do bộ scaler quy định. `StandardScaler` trong scikit-learn dùng độ lệch chuẩn theo quy ước tính của nó trên tập fit (phương sai mẫu số `n`, không phải `n-1`). Chỉ số khi đó thường có mean 0 và độ lệch chuẩn khoảng 1 trên train.

Với category danh nghĩa `dominant_channel_prev_7d`, có thể dùng **one-hot encoding**. Tránh gán `app=1, web=2` rồi coi chênh lệch số học là khoảng cách tự nhiên nếu không có định nghĩa nghiệp vụ.

**Không fit scaler trên tất cả 156 tuần trước khi chia train/validation/test.** Mean/SD của tương lai bị dùng để biến đổi dữ liệu quá khứ sẽ gây **preprocessing leakage**. Đặt `StandardScaler`, `OneHotEncoder` và mô hình trong **cùng pipeline**, để mỗi lần cross-validation chỉ fit các bước trên fold train.

### 7.2. Vì sao hệ số sau scaling cần diễn giải cẩn thận?

Sau chuẩn hóa, hệ số của biến số gần với thay đổi dự báo khi feature tăng **một độ lệch chuẩn train**, giữ biến khác trong mô hình không đổi. Nó không còn là tác động trên **1 VND**, **1 lượt** hay **1 triệu VND**. One-hot không mặc định có cùng thang chuẩn hóa như biến số, nên so **độ lớn tuyệt đối của mọi hệ số** để xếp thứ tự “quan trọng nhất” có thể gây hiểu sai.

Nếu thật sự cần giải thích tầm quan trọng **dự báo**, cân nhắc **permutation importance trên holdout phù hợp**, kiểm tra biến tương quan và khả năng thay thế lẫn nhau. Importance thấp do hai biến dự phòng cùng nhau không có nghĩa biến đó vô ích về nghiệp vụ.

## 8. Ví dụ xuyên suốt: dự báo giá trị đơn được xác nhận trong bảy ngày kế tiếp

### 8.1. Quy định bài toán trước khi xem dữ liệu

Giả sử nhóm vận hành cần một dự báo **mỗi thứ Hai lúc 00:00 UTC** cho **giá trị danh nghĩa các đơn thuê sẽ được xác nhận trong bảy ngày tiếp theo**. Đơn vị target là **triệu VND**. Đây là **giá trị đặt thuê được xác nhận**, **không phải tiền đã thu, lợi nhuận hay doanh thu được ghi nhận kế toán**.

| Thành phần | Định nghĩa trong bài |
|---|---|
| **Grain** | Một dòng cho mỗi **tuần dự báo**, bắt đầu thứ Hai UTC |
| **Khóa** | `week_start_utc` duy nhất |
| **Prediction time** | Đầu tuần, thứ Hai `00:00 UTC` |
| **Target `y`** | Tổng **giá trị danh nghĩa** đơn thuê được xác nhận trong **7 ngày sắp diễn ra**, triệu VND |
| **Feature cutoff** | Tại lúc dự báo; không dùng hoạt động của 7 ngày tương lai |
| **Label availability** | Giả định số liệu được đối soát xong **một tuần sau khi kết thúc tuần target** |
| **Quan hệ dữ liệu** | Các tuần kế tiếp có thể tương quan; không chia random theo dòng |
| **Mục tiêu quyết định** | Lập kế hoạch vận hành và kịch bản nguồn lực; không kết luận nhân quả |
| **Metric chính** | MAE theo triệu VND, trên tuần chưa tham gia chọn mô hình |

**Tất cả dữ liệu và tham số trong phần thực hành là mô phỏng hoàn toàn**; không dùng để ước lượng hay khẳng định chỉ số thật của Rental App. Không có dữ liệu ngoài hoặc tình huống bắt buộc từ dự án được cung cấp cho bài này.

### 8.2. Feature có sẵn tại thời điểm dự báo

| Feature | Đơn vị | Biết khi thứ Hai bắt đầu? | Vai trò |
|---|---|---|---|
| `visits_prev_7d` | Lượt truy cập | Có, từ tuần vừa kết thúc | Lưu lượng tổng |
| `mobile_visits_prev_7d` | Lượt | Có, là một phần của tổng lượt | Biến mạnh tương quan với `visits_prev_7d` |
| `planned_ads_budget_million` | Triệu VND | **Giả định kế hoạch đã chốt** | Ngân sách quảng cáo cho tuần sắp tới |
| `listed_daily_rate_vnd` | VND/ngày | Có, snapshot giá niêm yết tại lúc dự báo | Không phải giá đã thu |
| `promo_scheduled_next_7d` | 0/1 | Có **nếu lịch đã chốt trước** | Khuyến mãi được lên lịch |
| `week_sin`, `week_cos` | Không đơn vị | Có, từ lịch | Tính mùa vụ tuần đã biết |
| `dominant_channel_prev_7d` | app/web | Có, từ tuần đã khép | Category của lưu lượng quá khứ |

**Những biến cần loại** khỏi X dự báo đầu tuần:

- Tổng lượt truy cập **của tuần sắp diễn ra**.
- Số đơn đã xác nhận **trong tuần target**.
- Ngân sách quảng cáo **thực chi cuối tuần** nếu nó chỉ biết sau thời điểm dự báo.
- Mã trạng thái đơn hoặc tổng tiền **sau khi hoàn tất tuần target**.
- Feature được tổng hợp từ **toàn bộ 156 tuần** trước khi chia dữ liệu, ví dụ `mean_target_by_channel` tính từ cả validation/test.

Đây là quy tắc **point-in-time correctness**: dữ liệu có giá trị lịch sử tại `t_0` **chưa đủ**, nó phải **thực sự khả dụng trong hệ thống tại `t_0`**, kể cả khi nguồn có độ trễ ingestion.

### 8.3. Tạo 156 tuần dữ liệu giả định bằng NumPy/pandas

Ví dụ sử dụng công thức sinh dữ liệu công khai để có thể chạy lại, không dựa vào tập tin ngoài. Kết quả `target_value_million` được sinh theo các tín hiệu biết trước dự báo cộng nhiễu, **không phải bằng chứng các tín hiệu ấy gây ra kết quả trong kinh doanh thật**.

~~~python
import numpy as np
import pandas as pd

rng = np.random.default_rng(2026)
n_weeks = 156
t = np.arange(n_weeks)

week_start = pd.date_range(
    "2023-01-02",
    periods=n_weeks,
    freq="W-MON",
    tz="UTC",
)

season_sin = np.sin(2*np.pi*t/52)
season_cos = np.cos(2*np.pi*t/52)

visits_prev = np.maximum(
    300,
    np.rint(
        1450 + 4*t + 230*season_sin
        + rng.normal(0, 90, n_weeks)
    ),
).astype(int)

# Mobile là phần lớn tổng lượt, nên hai biến tương quan.
mobile_prev = np.maximum(
    0,
    np.rint(
        0.70*visits_prev + rng.normal(0, 45, n_weeks)
    ),
).astype(int)

planned_budget = np.maximum(
    3.0,
    28 + .05*t + 5*season_sin
    + rng.normal(0, 3, n_weeks),
)

listed_rate = np.maximum(
    50_000,
    210_000 + 15_000*np.cos(2*np.pi*t/26)
    + rng.normal(0, 6500, n_weeks),
)

promo_next = (t % 8 == 0).astype(int)
dominant_channel = np.where(
    t % 13 < 5, "app", "web"
)

# Target cho 7 ngày ngay sau mỗi thứ Hai, triệu VND:
# Công thức sau chỉ để MÔ PHỎNG dữ liệu thực hành.
target = (
    20.0
    + 0.022*visits_prev
    + 0.25*planned_budget
    - 0.00010*listed_rate
    + 2.5*promo_next
    + 4.0*season_sin
    + 2.0*(dominant_channel == "app")
    + rng.normal(0, 3.5, n_weeks)
)

data = pd.DataFrame({
    "week_start_utc": week_start,
    "visits_prev_7d": visits_prev,
    "mobile_visits_prev_7d": mobile_prev,
    "planned_ads_budget_million": planned_budget,
    "listed_daily_rate_vnd": listed_rate,
    "promo_scheduled_next_7d": promo_next,
    "week_sin": season_sin,
    "week_cos": season_cos,
    "dominant_channel_prev_7d": dominant_channel,
    "target_value_million": target,
})

assert len(data) == 156
assert data["week_start_utc"].is_unique
assert data["week_start_utc"].is_monotonic_increasing
assert (data["target_value_million"] > 0).all()
assert data.notna().all().all()
assert (data["mobile_visits_prev_7d"]
        <= data["visits_prev_7d"]).all()

print(data.head(3))
print(data.dtypes)
~~~

**Khác dữ liệu thật:** công thức đã biết và dữ liệu khá sạch để thực hành. Trong sản xuất, phải tính Y từ lịch sử đơn được xác nhận, kiểm tra hoàn/huỷ/sửa đơn, timezone và đơn vị tiền, phân biệt **ngày sự kiện** và **ngày dữ liệu có thể được đọc**, rồi xử lý missing theo quy tắc đã thống nhất.

### 8.4. Kiểm tương quan, nhưng không xóa biến vội

~~~python
corr = data[[
    "visits_prev_7d",
    "mobile_visits_prev_7d",
    "planned_ads_budget_million",
    "listed_daily_rate_vnd",
]].corr()

print(corr.round(3))
~~~

Trong dữ liệu sinh, mobile gần bằng **70% tổng lượt cộng nhiễu**, nên tương quan giữa hai cột thường cao. Điều này giúp minh họa lý do Ridge/Elastic Net có thể hữu ích.

**Tương quan cao không đủ để tự động xóa một feature.** Hai biến có thể tạo tín hiệu bổ sung ở các tuần cụ thể; hoặc một biến chỉ là proxy không cần thiết. Giữ/xóa phải dựa trên thiết kế tính năng, độ trễ, chi phí vận hành và **chất lượng ngoài mẫu**.

## 9. Chia train, validation và test theo thời gian với **gap**

### 9.1. Vì sao phải có khoảng cách?

Giả định **nhãn một tuần** được xác nhận sau khi tuần đó kết thúc và cần thêm **một tuần để đối soát**. Với một hàng dự báo tuần bắt đầu vào thứ Hai `t`, Y chỉ khả dụng vào đầu tuần `t+2`.

Ví dụ:

- Hàng tuần bắt đầu **05/01** dự đoán giá trị được xác nhận từ **05/01 đến trước 12/01**.
- Hệ thống cần đến **19/01** để chốt nhãn.
- Nếu một lần backtest thử dự báo **12/01**, **không thể** dùng nhãn của hàng 05/01 để huấn luyện lúc đó.

Với các hàng cách nhau một tuần, `gap=1` giữa khối train và validation/test là một ví dụ **embargo** đơn giản để không dùng nhãn ngay trước kỳ đánh giá khi chưa trưởng thành.

**Gap một hàng không phải quy tắc chung.** Nếu horizon hoặc độ trễ khác, cần tính đúng theo timestamp `label_available_at`, kể cả khi dữ liệu không cách nhau đều một tuần.

### 9.2. Phân chia dữ liệu của bài

Tổng **156 tuần** được chia **cố định trước khi chọn model**:

| Phần | Chỉ số hàng Python | Số tuần | Dùng vào việc gì? |
|---|---|---:|---|
| **Train ban đầu** | `0:100` | **100** | Fit và chọn tham số bằng CV **bên trong train** |
| **Gap train–validation** | `100` | **1** | Không dùng nhãn chưa trưởng thành cho phép dự báo đầu validation |
| **Validation** | `101:127` | **26** | So ứng viên thắng CV với baseline, quyết định mô hình |
| **Gap validation–test** | `127` | **1** | Không dùng nhãn chưa trưởng thành ở thời điểm bắt đầu test |
| **Test cuối** | `128:156` | **28** | Đánh giá một lần sau khi mọi lựa chọn đã được chốt |

Ở thời điểm bắt đầu test (hàng `128`), có thể đã biết nhãn các hàng **tới 126**, nên khi huấn luyện mô hình cuối cùng được phép dùng các hàng `0:127`, bao gồm hàng gap đầu tiên `100` và validation `101:127`. Hàng `127` vẫn **chưa đủ điều kiện có nhãn** tại thời điểm ấy nên không đưa vào fit.

~~~python
target_col = "target_value_million"
numeric_features = [
    "visits_prev_7d",
    "mobile_visits_prev_7d",
    "planned_ads_budget_million",
    "listed_daily_rate_vnd",
    "promo_scheduled_next_7d",
    "week_sin",
    "week_cos",
]
categorical_features = [
    "dominant_channel_prev_7d"
]
feature_cols = numeric_features + categorical_features

train = data.iloc[:100].copy()
validation = data.iloc[101:127].copy()
test = data.iloc[128:].copy()

assert (len(train), len(validation), len(test)) == (
    100, 26, 28
)
assert len(set(train.index)
           & set(validation.index)) == 0
assert len(set(validation.index)
           & set(test.index)) == 0

X_train = train[feature_cols]
y_train = train[target_col]
X_valid = validation[feature_cols]
y_valid = validation[target_col]
X_test = test[feature_cols]
y_test = test[target_col]
~~~

**Cách đọc test đúng:** ta giả định mỗi tuần `t` trong 28 tuần test, các feature mang hậu tố `prev_7d` và lịch đã chốt đều **biết vào đầu tuần đó**. Mô hình được **đóng băng từ đầu test**, nhưng X cho từng tuần chỉ xuất hiện vào lúc dự báo tuần ấy. Đây là **đánh giá triển khai hàng tuần với model cố định**, **không phải** yêu cầu dự báo cùng lúc 28 tuần tương lai ngay ở hàng `128`. Nếu cần dự báo nhiều bước từ một mốc, các feature tương lai chưa biết phải được dự báo hoặc xây theo kịch bản riêng.

### 9.3. Vì sao không random train_test_split cho mục tiêu này?

Random split sẽ trộn tuần trước/sau, làm train có thể chứa:

- Thông tin về mùa vụ hoặc xu hướng xuất hiện **sau** thời điểm cần dự báo.
- Feature và nhãn có liên hệ theo thời gian.
- Hàng có label chưa thể biết vào lúc dự báo thử nghiệm.

Random split có thể trả lời một câu hỏi nội suy giả định iid, nhưng **không đại diện đầy đủ cho triển khai dự báo tuần tiếp theo**. Cần dùng thiết kế validation bám sát **luồng thời gian và độ trễ nhãn**.

## 10. Pipeline ngăn leakage khi tune mức regularization

### 10.1. Vì sao phải dùng Pipeline?

Trong từng fold CV:

1. Chọn các tuần train đủ điều kiện.
2. **Fit StandardScaler và OneHotEncoder chỉ trên fold train**.
3. Biến đổi fold validation bằng transformer đã fit.
4. Fit mô hình với tham số đang thử trên fold train.
5. Chấm MAE ở fold validation; **không fit lại trên fold validation**.
6. Lặp qua các fold và cấu hình.

Nếu scaler được fit trước trên cả 100 tuần train **rồi** chạy TimeSeriesSplit trong train, các fold đầu đã nhìn **mean/SD của những tuần tương lai trong train ngoài fold**, tạo leakage ở CV. Pipeline xử lý việc fit tuần tự cho từng fold.

### 10.2. Thiết lập scikit-learn

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import (
    StandardScaler, OneHotEncoder
)
from sklearn.linear_model import (
    LinearRegression, Ridge, Lasso, ElasticNet
)
from sklearn.model_selection import (
    TimeSeriesSplit, GridSearchCV
)

preprocess = ColumnTransformer(
    transformers=[
        (
            "numeric",
            StandardScaler(),
            numeric_features,
        ),
        (
            "category",
            OneHotEncoder(handle_unknown="ignore"),
            categorical_features,
        ),
    ],
    remainder="drop",
)

pipe = Pipeline([
    ("prep", preprocess),
    ("regressor", Ridge()),
])
~~~

`OneHotEncoder(handle_unknown="ignore")` cho phép xử lý nhãn chưa thấy trong fold train mà không báo lỗi. Tuy nhiên, mã hóa toàn số 0 cho category mới **không có nghĩa mô hình đã hiểu category mới**; cần theo dõi tần suất xuất hiện nhãn mới khi triển khai.

Ở ví dụ không có missing. Trong dữ liệu thật, đặt `SimpleImputer` trong nhánh numeric/categorical **trước scaler/encoder**, và xác định chính sách theo nguyên nhân missing. **Không** điền toàn bộ missing trước khi chia tập bằng thống kê được tính từ tương lai.

## 11. Chọn loại điều chuẩn và hyperparameter bằng TimeSeriesSplit

### 11.1. Vì sao cần thử nhiều `alpha`?

Mức regularization quá nhỏ và quá lớn thường cho hành vi khác hẳn nhau. Không nên chọn `alpha=1` chỉ vì đó là mặc định. Mức phù hợp phụ thuộc vào:

- Số đặc trưng, thang đo sau tiền xử lý.
- Số dòng độc lập và mức nhiễu.
- Hình dạng tương quan giữa các cột.
- Mục tiêu MAE/RMSE và phân phối những tuần tương lai.
- Hàm mục tiêu của từng estimator.

**Phương pháp học từ dữ liệu:** tạo một danh sách cấu hình hợp lý, đánh giá bằng **cross-validation trong tập train**, chọn cấu hình có MAE trung bình tốt nhất; sau đó xem kết quả trên **validation ngoài CV**.

### 11.2. TimeSeriesSplit có một tuần gap

~~~python
cv = TimeSeriesSplit(
    n_splits=4,
    test_size=15,
    gap=1,
)

# Kiểm tra thứ tự fold và khoảng cách giữa train/validation.
for fold, (idx_tr, idx_va) in enumerate(
    cv.split(X_train), start=1
):
    assert idx_tr.max() < idx_va.min()
    assert idx_va.min() - idx_tr.max() >= 2
    print(
        fold,
        "n_train=", len(idx_tr),
        "n_valid=", len(idx_va),
    )
~~~

Với 100 tuần train, mỗi validation fold có **15 tuần**, một hàng gap nằm ngay trước fold validation; số tuần train của các fold trước đó tăng dần. Tất cả những tuần được dùng để chọn `alpha` vẫn thuộc **100 tuần train ban đầu**, không đụng tới validation 26 tuần hoặc test 28 tuần bên ngoài.

**Lưu ý về thời điểm nhãn:** `gap=1` chỉ phù hợp với giả định tuần target + một tuần đối soát nêu ở mục 9. Với dữ liệu timestamp lộn xộn, khách lặp hoặc nhãn trễ biến thiên, cần split theo **thời điểm biết nhãn thực** và thiết kế phù hợp; `TimeSeriesSplit` không tự làm thay điều đó.

### 11.3. Thử cả OLS, Ridge, Lasso và Elastic Net

~~~python
param_grid = [
    {
        "regressor": [LinearRegression()],
    },
    {
        "regressor": [Ridge()],
        "regressor__alpha": [0.1, 1.0, 10.0, 100.0, 1000.0],
    },
    {
        "regressor": [Lasso(max_iter=20_000)],
        "regressor__alpha": [0.01, 0.1, 1.0, 10.0],
    },
    {
        "regressor": [ElasticNet(max_iter=20_000)],
        "regressor__alpha": [0.01, 0.1, 1.0, 10.0],
        "regressor__l1_ratio": [0.2, 0.5, 0.8],
    },
]

search = GridSearchCV(
    estimator=pipe,
    param_grid=param_grid,
    scoring="neg_mean_absolute_error",
    cv=cv,
    refit=True,
    n_jobs=1,
    error_score="raise",
)

search.fit(X_train, y_train)

print("Mô hình và tham số thắng CV:")
print(search.best_params_)

print("MAE CV trung bình tốt nhất:",
      -search.best_score_)
~~~

**Vì sao `scoring="neg_mean_absolute_error"`?** Trong scikit-learn, `GridSearchCV` **tối đa hóa score**. Để chọn **MAE nhỏ nhất**, thư viện dùng dấu âm; `-search.best_score_` mới là MAE dương dễ hiểu.

**Không có bảo đảm Ridge luôn thắng:** chính code chủ động cho phép **OLS không điều chuẩn** thắng nếu dữ liệu hỗ trợ. Đây là cách đúng khi mục tiêu là dự báo, không phải minh họa “regularization bắt buộc phải tốt”.

### 11.4. Bảng kết quả CV để xem đánh đổi

~~~python
cv_results = pd.DataFrame(search.cv_results_)

display_cols = [
    "param_regressor",
    "param_regressor__alpha",
    "param_regressor__l1_ratio",
    "mean_test_score",
    "std_test_score",
    "rank_test_score",
]

available_cols = [
    name for name in display_cols
    if name in cv_results.columns
]

ranking = cv_results[available_cols].copy()
ranking["cv_mae"] = -cv_results["mean_test_score"]

print(
    ranking.sort_values("rank_test_score")
           .head(12)
           .to_string(index=False)
)
~~~

Các cột tham số không áp dụng với OLS/Ridge có thể là NaN hoặc giá trị masked; **không phải lỗi**. Muốn so sánh độ ổn định, xem cả **độ lệch score giữa các fold** và thời điểm fold; trung bình tốt hơn vài phần nghìn nhưng một fold tệ hơn rất nhiều có thể không đáng đổi lấy mô hình phức tạp.

Nếu có nhiều cấu hình gần bằng nhau, có thể ưu tiên **mô hình đơn giản/ổn định hơn** theo quy tắc đã chốt, thay vì tiếp tục thử hàng trăm cấu hình trên chính một validation nhỏ cho đến khi may mắn thắng.

## 12. So với baseline trên validation ngoài CV

Một mô hình dự báo phức tạp cần chứng minh nó giúp cải thiện so với một phương án rất đơn giản. Với target liên tục và **MAE**, baseline lấy **median Y trong train** là lựa chọn cơ sở hợp lý.

### 12.1. Tính MAE, RMSE và R²

Với `m` tuần được đánh giá:

\[
\mathrm{MAE}=\frac1m\sum_i|y_i-\hat y_i|.
\]

\[
\mathrm{RMSE}
=\sqrt{\frac1m\sum_i(y_i-\hat y_i)^2}.
\]

\[
R^2=1-\frac{\sum_i(y_i-\hat y_i)^2}
{\sum_i(y_i-\bar y_{\mathrm{test}})^2}.
\]

- **MAE**: dễ hiểu, cùng đơn vị **triệu VND**, cho biết sai số tuyệt đối trung bình.
- **RMSE**: nhạy với tuần có sai số rất lớn; hữu ích nếu sai số cực đoan gây hậu quả nặng.
- **R²**: mức cải thiện so với dự báo bằng mean của **chính tập đánh giá** trong định nghĩa điểm số; có thể **âm** trên dữ liệu ngoài mẫu và khó ổn định ở tập rất nhỏ.
- `R²` không có nghĩa mô hình đã giải thích **nguyên nhân** của bao nhiêu phần trăm doanh thu.
- Khi một tập có ít nhất hai giá trị nhưng variance cực nhỏ, R² kém hữu ích; báo metric và baseline đúng nghiệp vụ.

### 12.2. Code so ứng viên CV thắng với baseline

~~~python
from sklearn.dummy import DummyRegressor
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)

def metric_table(y_true, y_pred):
    return {
        "MAE_million": mean_absolute_error(y_true, y_pred),
        "RMSE_million": np.sqrt(
            mean_squared_error(y_true, y_pred)
        ),
        "R2": r2_score(y_true, y_pred),
    }

baseline = DummyRegressor(strategy="median")

# Baseline không cần category; dùng numeric X cho rõ kiểu.
baseline.fit(X_train[numeric_features], y_train)
pred_baseline_valid = baseline.predict(
    X_valid[numeric_features]
)

# Cấu hình tốt nhất trên CV chỉ fit lại trên train ban đầu.
chosen_cv_model = search.best_estimator_
pred_cv_valid = chosen_cv_model.predict(X_valid)

print("Baseline valid:",
      metric_table(y_valid, pred_baseline_valid))
print("CV winner valid:",
      metric_table(y_valid, pred_cv_valid))
~~~

**Không đặt trước con số “mô hình cải thiện 20%” nếu chưa tính thật.** Đoạn mã in ra kết quả từ dữ liệu mô phỏng. Điều quan trọng là phương pháp so sánh **cùng validation, cùng target, cùng đơn vị**.

### 12.3. Chọn mô hình bằng validation, rồi khóa quyết định

Ở đây ta đưa ra một quy tắc minh họa **chốt trước khi xem test**:

> Nếu ứng viên thắng CV có **MAE trên validation nhỏ hơn baseline**, dùng ứng viên; nếu không, dùng baseline. Các trường hợp gần bằng nhau nên xem thêm độ ổn định và chi phí triển khai theo quy trình thực tế.

~~~python
mae_cv_valid = mean_absolute_error(
    y_valid, pred_cv_valid
)
mae_base_valid = mean_absolute_error(
    y_valid, pred_baseline_valid
)

use_cv_candidate = mae_cv_valid < mae_base_valid
selected_family = (
    "CV-selected regression"
    if use_cv_candidate else
    "Median baseline"
)

print("Quyết định trước test:", selected_family)
~~~

Trong dự án thật, nên chốt thêm **mức cải thiện tối thiểu có ý nghĩa nghiệp vụ**, độ ổn định theo mùa và guardrail. Quy tắc “thắng dù rất nhỏ” trong bài chỉ để thực hành logic **không dùng test cho chọn mô hình**.

## 13. Refit một lần và đánh giá tập test cuối

### 13.1. Lấy đúng nhãn đã trưởng thành trước test

Theo giả định đối soát của bài, khi bắt đầu tuần **hàng 128**:

- Nhãn những tuần **0 đến 126** đã biết.
- Nhãn tuần **127** chưa biết; phải để ra.
- Những đặc trưng của các tuần test sẽ được quan sát **tại đầu từng tuần tương ứng**, không dùng sớm.

Vì vậy có thể refit trên **127 tuần đầu**, gồm train, hàng gap 100 và các tuần validation, nhưng **không dùng hàng 127**.

### 13.2. Refit với cấu hình đã khóa

~~~python
from sklearn.base import clone

final_train = data.iloc[:127].copy()
assert len(final_train) == 127
assert 127 not in final_train.index
assert set(final_train.index).isdisjoint(test.index)

X_final = final_train[feature_cols]
y_final = final_train[target_col]

if use_cv_candidate:
    final_model = clone(chosen_cv_model)
    final_model.fit(X_final, y_final)
    pred_test = final_model.predict(X_test)
else:
    final_model = DummyRegressor(strategy="median")
    final_model.fit(
        X_final[numeric_features], y_final
    )
    pred_test = final_model.predict(
        X_test[numeric_features]
    )

test_metrics = metric_table(y_test, pred_test)

print("Selected:", selected_family)
print("Test metrics:", test_metrics)

test_report = pd.DataFrame({
    "week_start_utc": test["week_start_utc"].to_numpy(),
    "actual_million": y_test.to_numpy(),
    "predicted_million": pred_test,
})
test_report["abs_error_million"] = (
    test_report["actual_million"]
    - test_report["predicted_million"]
).abs()

print(test_report.head())
~~~

**Không dùng test để tiếp tục thay `alpha`, đổi feature hay sửa quy tắc cho tới khi MAE đẹp.** Khi đã dùng test để ra quyết định mới, test đó trở thành một phần của quá trình phát triển; cần **một holdout mới** để đánh giá độc lập sau thay đổi.

Các phép đánh giá ở đây chỉ là **demo thuật toán**. Dữ liệu hoàn toàn mô phỏng, đặc trưng được sinh cùng công thức nên không đo được khả năng dự báo của một hệ thống thật.

### 13.3. Nếu dự báo giá trị âm thì sao?

Một mô hình Ridge/Lasso/Elastic Net với target liên tục có thể dự báo **số âm**, dù giá trị đặt thuê thực tế không âm. Trong dữ liệu mô phỏng hiện tại target dương, nhưng không có bảo đảm dự báo luôn dương ở ngoài phân phối train.

~~~python
negative_predictions = int(
    np.sum(np.asarray(pred_test) < 0)
)

print("Số dự báo âm trên test:", negative_predictions)
~~~

Nếu dữ liệu vận hành thật xuất hiện dự báo âm, cần quyết định **trước đánh giá** về cách xử lý, ví dụ mô hình có log-link/biến đổi target, phân phối phù hợp, hoặc hậu xử lý với quy tắc đã chốt. Chỉ `clip` dự báo âm trên **test sau khi xem kết quả** rồi so với mô hình chưa clip là lựa chọn hậu nghiệm không công bằng.

## 14. Đọc hệ số khi mục tiêu là dự đoán

### 14.1. Trích hệ số từ pipeline ứng viên

Mô hình linear đã thắng CV có `coef_`, gồm cả OLS, Ridge, Lasso, Elastic Net. Cần lấy **tên feature sau biến đổi**, vì category đã được one-hot và các biến số đã được chuẩn hóa.

~~~python
candidate = search.best_estimator_

names = (
    candidate.named_steps["prep"]
             .get_feature_names_out()
)
coefs = (
    candidate.named_steps["regressor"]
             .coef_
)

coef_table = pd.DataFrame({
    "feature_after_preprocessing": names,
    "coefficient": coefs,
})
coef_table["abs_coefficient"] = (
    coef_table["coefficient"].abs()
)

print(
    coef_table.sort_values(
        "abs_coefficient", ascending=False
    ).to_string(index=False)
)
~~~

**Cách đọc đúng:** đây là các hệ số của **mô hình được chọn theo CV trên train**, không phải mô hình nhân quả; đơn vị và thang đo là **sau preprocessing**. Nếu validation đã chọn baseline, bảng hệ số ứng viên vẫn có thể được in để học phương pháp nhưng **không phải hệ số của mô hình cuối** đã được triển khai.

### 14.2. Vì sao Ridge thường giúp các hệ số “bớt cực đoan”?

Khi `visits_prev_7d` và `mobile_visits_prev_7d` gần giống nhau, OLS có thể cho một hệ số dương lớn và một hệ số âm lớn để triệt tiêu nhau. Ridge phạt tổng bình phương, khiến các tổ hợp hệ số có độ lớn quá cao trở nên đắt trong hàm mục tiêu, thường ổn định hơn.

**Không được kết luận:** vì Ridge đưa hệ số mobile về nhỏ hơn nên traffic mobile ít quan trọng hơn về thực tế. Hệ số có thể phản ánh **tín hiệu trùng** với tổng lượt.

### 14.3. Số hệ số bằng 0 của Lasso/Elastic Net

Nếu muốn xem độ sparse của một mô hình đã fit:

~~~python
reg = candidate.named_steps["regressor"]
nonzero = int(np.sum(np.abs(reg.coef_) > 1e-10))
total = len(reg.coef_)

print("Hệ số khác 0 (ngưỡng 1e-10):",
      nonzero, "/", total)
~~~

Ngưỡng `1e-10` là cách kiểm gần 0 về số học, không phải mức ý nghĩa thống kê. Với Lasso/Elastic Net, việc một hệ số bằng 0 sau tối ưu **không có nghĩa** p-value lớn hơn 0,05 hoặc feature bị chứng minh “không ảnh hưởng”.

### 14.4. Feature importance có tương quan cao cũng dễ gây hiểu lầm

Permutation importance đo sự giảm hiệu năng khi hoán vị một cột trên tập đánh giá. Nếu hai cột gần như trùng thông tin, khi hoán vị một cột, mô hình vẫn dựa vào cột còn lại, khiến importance từng cột **có thể thấp dù cả nhóm rất hữu ích**.

Vì vậy:

- Diễn giải **theo nhóm tín hiệu** khi phù hợp.
- Kiểm định trên thời điểm/khách chưa tham gia chọn model.
- Không dùng một lần xếp hạng importance để đưa ra quyết định nhân quả.
- Nếu chỉ cần dự báo, độ ổn định và chi phí tính feature có thể quan trọng hơn xếp hạng biến.

## 15. Logistic regression cũng có regularization, nhưng tham số khác

Regularization không chỉ dùng cho target liên tục. Nếu câu hỏi là **một đơn có thanh toán trong 7 ngày không**, target là `0/1` và logistic regression thường là ứng viên.

Với `LogisticRegression` trong scikit-learn:

- Tham số `C` là **nghịch đảo cường độ regularization** theo tham số hóa của estimator.
- **`C` nhỏ → phạt mạnh hơn**.
- **`C` lớn → phạt yếu hơn**.
- Lựa chọn `penalty` và `solver` phải tương thích với phiên bản scikit-learn.
- `alpha` của Ridge/Lasso và `C` của logistic **không dùng cùng chiều** và không thể so giá trị số trực tiếp.

Ví dụ minh họa cú pháp:

~~~python
from sklearn.linear_model import LogisticRegression

weak_penalty = LogisticRegression(
    C=100.0, max_iter=2000
)
strong_penalty = LogisticRegression(
    C=0.1, max_iter=2000
)
~~~

**Không fit hai đối tượng này trực tiếp với target liên tục của bài**. Chúng chỉ dùng cho **nhãn phân loại** theo mục tiêu khác. Với logistic, cần đánh giá **log loss, Brier, calibration, PR-AUC/ROC-AUC** theo bài toán và tỷ lệ lớp, không áp MAE triệu VND từ bài dự báo giá trị đặt thuê.

Nếu muốn sparse logistic, có thể cần `penalty="l1"` với solver tương thích (ví dụ `liblinear` cho bài toán nhị phân) và tune `C`. Chọn solver phải đối chiếu tài liệu phiên bản hiện dùng, nhất là khi bài toán có nhiều lớp hoặc class weights.

## 16. Những trường hợp regularization **không** sửa được

### 16.1. Target leakage và không khớp thời điểm

Nếu đưa `target_value_million` của tuần cần dự báo hoặc kết quả được cập nhật cuối tuần vào feature, Ridge có thể cho test score rất cao khi chia sai. Nhưng lúc đầu tuần, biến ấy **chưa tồn tại**. Regularization không sửa được tính không khả dụng của feature.

**Biện pháp:** kiểm `event_time`, `known_at`, `feature_cutoff`, timestamp nhãn, và viết kiểm thử ở ranh giới.

### 16.2. Đổi định nghĩa target giữa train và production

Dữ liệu train là **giá trị đơn được xác nhận**; dữ liệu production lại báo **doanh thu đã thu**. Hai đại lượng khác nhau về hủy, hoàn, chiết khấu, ghi nhận kỳ. Độ chính xác trên nhãn cũ không đảm bảo độ chính xác trên nhãn mới.

**Biện pháp:** data/modeling contract với tên, đơn vị, cửa sổ, nguồn, chính sách chốt và owner.

### 16.3. Distribution shift

Giả sử hệ thống đổi chính sách giá, triển khai một nhóm thiết bị mới hoặc chạy chiến dịch marketing khác hẳn. Phân phối X và mối quan hệ Y|X thay đổi; Ridge/Lasso có thể vẫn dự báo tệ.

**Biện pháp:** đánh giá rolling window, theo dõi drift, kiểm lỗi theo phân khúc, quy tắc retrain và kế hoạch fallback. Dữ liệu mô phỏng với quy luật ổn định **không kiểm tra được mọi shift**.

### 16.4. Hồi quy tuyến tính không diễn tả được quan hệ phi tuyến quan trọng

Ridge/Lasso/Elastic Net trên X gốc vẫn là mô hình **tuyến tính theo feature sau biến đổi**. Nếu thực tế có ngưỡng, hiệu ứng bão hòa hoặc tương tác phức tạp, chỉ phạt hệ số không tạo được quan hệ mới.

Có thể tạo đặc trưng phi tuyến **có căn cứ**, dùng spline, mô hình cây, GAM hoặc các họ khác, với cùng thiết kế validation. Không chọn thuật toán phức tạp hơn chỉ vì trên train nó khớp hơn.

### 16.5. Thiết kế lấy mẫu và rủi ro quyết định

Nếu dữ liệu chỉ có tuần cao điểm hoặc chỉ một thị trường, mô hình có thể thiếu đại diện. Nếu mục tiêu là phân bổ nhân sự, sai số dự báo **thiếu** năng lực có thể đắt hơn sai số **thừa** năng lực, nên MAE đối xứng có thể chưa phản ánh chi phí quyết định.

**Biện pháp:** xác định loss/metric theo nghiệp vụ, kịch bản đánh giá và mức an toàn; không dùng một MAE tốt để chứng minh quyết định vận hành tối ưu.

## 17. Mức regularization, kích thước mẫu và số đặc trưng

### 17.1. Nhiều cột hơn số quan sát

Sau one-hot encoding, số cột có thể tăng từ vài chục lên hàng nghìn. Nếu `p` lớn so với `n`, OLS có thể có nghiệm không duy nhất hoặc variance lớn; Ridge thường hỗ trợ ổn định hơn, Lasso/Elastic Net có thể tạo sparse solutions.

Nhưng **số dòng không phải số quan sát độc lập tuyệt đối** nếu dữ liệu theo tuần có tự tương quan mạnh. 156 tuần liên tục có thể mang ít thông tin mới hơn 156 tuần độc lập lý tưởng.

### 17.2. Alpha tối ưu không phải một hằng số của doanh nghiệp

`alpha` phụ thuộc:

- Định nghĩa Y và đơn vị của Y.
- Cách chuẩn hóa X.
- Số lượng và loại biến.
- Số tuần có dữ liệu và mức biến động.
- Tập thời gian dùng để fit.
- Hàm loss mà thuật toán tối ưu và metric dùng để chọn.

Nếu target đổi từ **triệu VND** sang **VND**, giá trị alpha phù hợp có thể thay đổi ngay cả khi thực chất target chỉ đổi đơn vị. Không sao chép một mức alpha “đã tốt” qua bài toán khác mà bỏ qua scaling và validation.

### 17.3. Không tune vô hạn trên một validation

Nếu thử một nghìn cấu hình và liên tục điều chỉnh feature theo MAE của **cùng 26 tuần validation**, chính validation dần bị dùng như **train gián tiếp**. Sai số validation trở nên lạc quan.

Cách giảm rủi ro:

- Lập phạm vi `alpha` và metric trước.
- Sử dụng CV có thiết kế thời gian phù hợp trong tập phát triển.
- Giữ test cuối chưa động tới.
- Với nhiều vòng phát triển, sử dụng **nested CV** hoặc test mới theo thời gian.
- Dừng tinh chỉnh khi lợi ích nhỏ so với biến thiên giữa fold và chi phí triển khai.

## 18. Đọc biểu đồ đường học và đường regularization

Hai trực quan có giá trị trong thực hành:

### 18.1. Đường `alpha → CV MAE`

Một đồ thị `alpha` trên trục log và MAE CV trên trục tung giúp thấy:

- Phạt yếu quá: mô hình có thể dao động và MAE cao.
- Vùng trung gian: có thể giảm sai số.
- Phạt mạnh quá: underfit, MAE tăng.

**Không bảo đảm đường cong luôn có hình chữ U rõ**: dữ liệu và metric có thể khiến tốt nhất nằm ở biên grid. Khi ấy cân nhắc mở rộng grid một cách có kế hoạch và đánh giá lại trên một tập validation chưa bị dùng quá nhiều.

~~~python
# Ví dụ vẽ chỉ riêng Ridge; không cần seaborn.
import matplotlib.pyplot as plt

ridge_rows = cv_results[
    cv_results["param_regressor"].map(
        lambda obj: isinstance(obj, Ridge)
    )
].copy()

ridge_rows["alpha_num"] = ridge_rows[
    "param_regressor__alpha"
].astype(float)

ridge_rows = ridge_rows.sort_values("alpha_num")

plt.figure(figsize=(7, 4))
plt.semilogx(
    ridge_rows["alpha_num"],
    -ridge_rows["mean_test_score"],
    marker="o",
)
plt.xlabel("Ridge alpha (thang log)")
plt.ylabel("MAE trung bình trong TimeSeriesSplit (triệu VND)")
plt.title("Đường regularization trên train CV")
plt.grid(alpha=0.25)
plt.show()
~~~

Đồ thị chỉ dùng **kết quả CV trong train**, không được vẽ test MAE theo alpha rồi chọn mức alpha tốt nhất trên test.

### 18.2. Đường hệ số `alpha → coefficient`

Có thể fit Ridge ở nhiều `alpha` trên **cùng tập train** và biểu diễn quỹ đạo hệ số. Đây là đồ thị **mô tả shrinkage**, không dùng để chọn alpha nếu thiếu CV.

~~~python
from sklearn.base import clone

ridge_alphas = [0.1, 1.0, 10.0, 100.0, 1000.0]
coefficient_paths = []

for alpha in ridge_alphas:
    model = clone(pipe).set_params(
        regressor=Ridge(alpha=alpha)
    )
    model.fit(X_train, y_train)

    coefficient_paths.append(
        model.named_steps["regressor"].coef_
    )

coef_paths = np.vstack(coefficient_paths)
print(coef_paths.shape)
# (5, số feature sau preprocessing)
~~~

Nếu diễn giải hệ số theo mức alpha, nhớ rằng các cột đã **chuẩn hóa và one-hot**. Một số hệ số có thể thay đổi dấu hoặc độ lớn không đơn điệu do tương quan giữa biến; không áp quy tắc “mọi hệ số luôn nhỏ đi đơn điệu” cho từng biến riêng lẻ.

## 19. Quy trình triển khai và theo dõi mô hình có điều chuẩn

### 19.1. Những gì phải lưu cùng model

Một gói triển khai nên chứa:

- Phiên bản pipeline gồm **scaler, encoder và estimator**.
- Danh sách feature, kiểu dữ liệu, đơn vị và **thời điểm khả dụng**.
- Định nghĩa target, horizon, lịch đối soát nhãn.
- Phiên bản thư viện Python/scikit-learn.
- Cách chọn `alpha`, `l1_ratio`, CV, gap và metric.
- Tập train cuối cùng và **mốc cutoff**.
- Kết quả baseline, validation, test, giới hạn phân khúc.
- Quy tắc xử lý missing, nhãn category mới và lỗi input.
- Owner, lịch đánh giá, điều kiện rollback/fallback.

Chỉ lưu mảng hệ số `coef_` mà quên scaler có thể khiến dự báo production **khác hoàn toàn** offline. Đó là lý do pipeline end-to-end quan trọng.

### 19.2. Theo dõi kết quả ngoài thực tế

Khi nhãn tuần đã hoàn tất đối soát, theo dõi:

| Đo lường | Ví dụ câu hỏi |
|---|---|
| **MAE/RMSE thực** | Sai số tăng lên theo từng tháng không? |
| **Thiên lệch dự báo** | Mô hình liên tục dự báo thấp hơn số thực tế? |
| **Độ ổn định theo mùa** | Tuần lễ/tết có sai số khác rõ? |
| **Theo phân khúc** | App/web, nhóm thiết bị, khu vực nào bị lệch? |
| **Feature freshness** | Số lượt tuần trước có được tính xong khi dự báo? |
| **Category drift** | Có kênh hoặc loại thiết bị mới không? |
| **Lịch nhãn** | Dữ liệu tuần trước đã chốt hay còn backfill? |
| **Rủi ro quyết định** | Khi dự báo thấp, có gây thiếu năng lực xử lý đơn? |

Đừng cập nhật thường xuyên chỉ vì một tuần lỗi lớn. Cần xét **độ biến động thông thường, sự cố, thay đổi nghiệp vụ và chi phí retrain**. Một đợt vận hành đặc biệt có thể cần **dự báo theo kịch bản** thay vì coi lịch sử là hoàn toàn đại diện.

## 20. Sai lầm thường gặp khi dùng regularization để dự báo

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Chọn Ridge chỉ vì nghe “đa cộng tuyến” | Có thể không cải thiện MAE | So OLS, Ridge, Lasso, Elastic Net bằng CV phù hợp |
| Tin train R² cao là đủ | Overfitting bị che | Đánh giá validation/test ngoài mẫu |
| Fit scaler trên toàn bộ dữ liệu trước CV | Leak phân phối tương lai vào fold | Pipeline fit scaler trong từng fold |
| Không chuẩn hóa biến trước L1/L2 | Penalty lệch theo đơn vị VND/lượt | StandardScaler trên train |
| So alpha của Ridge và Lasso như cùng một thang | Hiểu sai mức phạt | Đọc đúng objective từng estimator |
| Nhầm `C` logistic với `alpha` Ridge | Tune ngược chiều | `C` nhỏ là logistic regularization mạnh |
| Tăng alpha vô hạn vì hệ số “đẹp hơn” | Underfit | Chọn theo MAE ngoài mẫu |
| Coi Lasso chọn biến là chứng minh nhân quả | Kết luận nghiệp vụ quá mức | Phân biệt prediction và causal inference |
| Xóa biến do Lasso có hệ số 0 một lần | Feature selection không ổn định | Kiểm ổn định và độ phủ thời gian |
| Dùng target tương lai làm X | Dự báo không triển khai được | Feature cutoff/label audit |
| Random split dữ liệu tuần | Điểm số có thể lạc quan | TimeSeriesSplit/gap phù hợp |
| Dùng nhãn tuần chưa đối soát để train | Look-ahead bias | Tính `label_available_at` |
| Dùng test để chọn alpha | Test không còn độc lập | Tune trong train, chọn ở validation |
| Không so baseline | Không biết mô hình có thêm giá trị | So median/seasonal naive phù hợp |
| So metric khác đơn vị | Sai kết luận | Dùng cùng target/metric/đơn vị |
| RMSE nhỏ nên mọi tuần đều an toàn | Đuôi lỗi có thể rất lớn | Xem phân vị lỗi và kịch bản rủi ro |
| Chỉ có 156 tuần mà coi tất cả độc lập | Có thể đánh giá sai bất định | Xét tự tương quan và hiệu quả mẫu |
| One-hot category nhưng không xử lý nhãn mới | Pipeline thất bại/drift | `handle_unknown`, monitor |
| Coi mean của target là doanh thu thực | Sai định nghĩa KPI | Nêu rõ giá trị đơn xác nhận ≠ tiền thu |
| Không lưu scaler cùng model | Prediction offline–online khác | Lưu nguyên pipeline và contract |
| Chỉ tối ưu MAE dù thiếu nguồn lực rất nguy hiểm | Metric không khớp chi phí quyết định | Kết hợp loss nghiệp vụ và guardrail |

## 21. Bài tập thực hành

### Đề bài

Sử dụng **bộ dữ liệu mô phỏng 156 tuần tại mục 8** và các đoạn Python của bài. Không cần tải dữ liệu ngoài. Các con số phát sinh ngẫu nhiên phải được tính **bằng code có seed**, không đoán số cố định chưa được in ra.

1. Giải thích vì sao mô hình có **train MAE nhỏ nhất** không nhất thiết có test MAE nhỏ nhất.
2. Viết hàm mất mát Ridge và chỉ ra yếu tố làm hệ số bị co khi `alpha` tăng.
3. Với ví dụ `x=(-2,-1,1,2)`, `y=2x`, tính hệ số OLS và Ridge khi `alpha=5`; giải thích vì sao Ridge làm train loss tăng.
4. Viết hàm mất mát Lasso theo cách tham số hóa của scikit-learn và giải thích tại sao có thể có hệ số bằng 0.
5. Phân biệt Elastic Net `alpha` với `l1_ratio`. Khi `l1_ratio=1`, dạng penalty tương ứng mô hình nào?
6. Hai biến `visits_prev_7d` và `mobile_visits_prev_7d` gần đồng tuyến. Ridge và Lasso có thể phản ứng khác nhau thế nào?
7. Vì sao phải scale `listed_daily_rate_vnd` (VND) và `planned_ads_budget_million` (triệu VND) trước khi dùng L1/L2?
8. Trong bảng tuần, xác định **grain, prediction time, target và label_available_at** theo giả định của bài.
9. Chỉ ra ba cột nếu đưa vào X sẽ gây **target/temporal leakage** khi dự báo đầu tuần.
10. Giải thích vì sao cần **`gap=1`** giữa train và validation/test trong bài, và tình huống nào buộc gap lớn hơn.
11. Tính số dòng train, validation, test và hai hàng gap trong cách chia `0:100`, `101:127`, `128:156`.
12. Vì sao `StandardScaler` phải nằm trong `Pipeline` khi dùng `TimeSeriesSplit`?
13. Nếu `GridSearchCV(scoring="neg_mean_absolute_error")` trả `best_score_=-4.2`, MAE CV là bao nhiêu?
14. Sử dụng code để tìm loại regressor và tham số thắng CV. Nếu OLS thắng, có buộc đổi sang Ridge để “đúng bài” không?
15. So MAE của mô hình thắng CV với `DummyRegressor(strategy="median")` trên **cùng validation**. Nên làm gì nếu baseline tốt hơn?
16. Vì sao cuối cùng được fit trên `data.iloc[:127]` nhưng không trên `data.iloc[:128]` khi bắt đầu test ở hàng 128?
17. Phân biệt R² trên test với “phần biến động do marketing gây ra”. Vì sao hai cách nói không tương đương?
18. Một lần chạy Lasso cho hệ số `mobile_visits_prev_7d=0`. Có thể kết luận mobile không liên quan về nghiệp vụ không?
19. Nếu target đổi thành **đơn có thanh toán trong 7 ngày (0/1)**, metric và họ mô hình phải đổi thế nào? Tham số `C` trong logistic đi cùng chiều alpha của Ridge không?
20. Viết kết luận bốn đến sáu câu cho một kết quả bạn tự chạy, có **baseline, validation, test, đơn vị MAE, giới hạn mô phỏng và hành động tiếp theo**, không tuyên bố nguyên nhân.

### Gợi ý tự đối chiếu

1. Train MAE không phạt độ phức tạp và có thể khớp cả nhiễu; test đánh giá khả năng dự báo trên những tuần chưa dùng fit.
2. Ridge tối ưu `\sum_i(y_i-\hat y_i)^2+\alpha\sum_j\beta_j^2`; `alpha` lớn làm hệ số lớn bị phạt mạnh.
3. OLS dốc `2`, Ridge dốc `20/(10+5)=4/3≈1.3333`; dữ liệu không nhiễu có fit hoàn hảo ở OLS nên Ridge tăng sai số train.
4. Lasso tối ưu `(1/(2n))SSE+\alpha\sum_j|\beta_j|`; penalty L1 có thể đưa một số hệ số về đúng 0.
5. `alpha` là cường độ tổng, `l1_ratio` là tỷ lệ đóng góp L1; `l1_ratio=1` tương ứng Lasso.
6. Ridge thường phân bố/co đóng góp giữa các cột tương quan; Lasso có thể chọn một biến và xóa biến kia, đôi khi không ổn định giữa mẫu.
7. Vì penalty áp trên hệ số nên thang đo X khác nhau làm mức phạt thực tế khác; phải fit scaler chỉ trên train/fold train.
8. Một dòng/một tuần UTC; dự báo thứ Hai đầu tuần; target là giá trị đơn xác nhận trong bảy ngày tới **triệu VND**; nhãn giả định có sau khi kết thúc tuần và chờ thêm một tuần đối soát.
9. Ví dụ `visits_current_week`, `confirmed_value_current_week`, `actual_ads_spend_current_week` nếu chúng chỉ biết khi tuần kết thúc.
10. Nhãn hàng ngay trước validation/test chưa trưởng thành tại thời điểm dự báo đầu fold; horizon/latency dài hơn hoặc không đều cần tính gap/embargo theo timestamp.
11. Train **100**, validation **26**, test **28**, gap là hàng **100** và **127**, mỗi gap một tuần.
12. Nếu fit scaler trên toàn bộ dữ liệu, fold train sẽ bị ảnh hưởng bởi mean/SD của các tuần validation; pipeline fit trên fold train.
13. **4,2 triệu VND** MAE nếu Y được đo bằng triệu VND; `best_score_` âm vì sklearn tối đa hóa score.
14. Không. Chọn theo CV/validation và mục tiêu thật; OLS có thể thắng nếu regularization không thêm giá trị.
15. Nếu baseline tốt hơn, giữ baseline theo quy tắc đã chốt; không dùng test để sửa quyết định theo hướng có lợi.
16. Ở đầu hàng 128, nhãn đến hàng 126 đã biết theo giả định; nhãn hàng 127 còn trễ một tuần nên chưa thể fit.
17. R² đo mức phù hợp dự báo so với một baseline liên quan tới mean trong dữ liệu đánh giá, không chứng minh quan hệ nhân quả của marketing.
18. Không. Biến tương quan với tổng lượt, Lasso có thể chọn đại diện khác; hệ số 0 không là kiểm định giả thuyết về nguyên nhân.
19. Dùng logistic hoặc mô hình phân loại phù hợp; đánh giá log loss, Brier, PR-AUC/ROC-AUC, calibration. `C` nhỏ **phạt mạnh hơn**, ngược chiều alpha Ridge.
20. Cấu trúc: “Dữ liệu 156 tuần hoàn toàn mô phỏng; metric chính là MAE triệu VND trên tuần chưa dùng chọn mô hình. [Ghi baseline validation] và [mô hình validation], chốt trước khi mở test. Test MAE [kết quả in ra] mô tả sai số dự báo của pipeline trên chuỗi giả định, không chứng minh hiệu quả thật hay tác động của marketing. Cần backtest trên dữ liệu đã đối soát, theo dõi drift và đánh giá chi phí quyết định trước triển khai”.

## 22. Checklist trước khi sử dụng regularization cho dự báo

- [ ] Đã xác định rõ **bài toán dự báo**, không dùng hệ số thay bằng kết luận nhân quả.
- [ ] Có estimand, target, grain, cửa sổ dự báo, thời điểm nhãn trưởng thành.
- [ ] Mọi feature có sẵn tại **prediction time**, kể cả `known_at`/ingestion delay.
- [ ] Đã kiểm tra **missing, duplicate, đơn vị tiền, timezone, category và nguồn**.
- [ ] Đã đánh giá sự phụ thuộc, đa cộng tuyến và số biến so với số quan sát hữu ích.
- [ ] Có baseline **không dùng đặc trưng** và mô hình **không điều chuẩn** để đối chiếu.
- [ ] Đã hiểu sự khác nhau giữa **L1, L2, Elastic Net**, không giả định một mô hình luôn thắng.
- [ ] Scaler/encoder/imputer nằm trong pipeline và **chỉ fit trên train/fold train**.
- [ ] Quy tắc chọn `alpha`/`l1_ratio`/`C` được ghi trước khi xem test.
- [ ] Sử dụng cross-validation **phù hợp thời gian/cụm** và có gap nếu nhãn đến trễ.
- [ ] Không dùng validation/test làm dữ liệu huấn luyện **trước khi khóa mô hình**.
- [ ] Test cuối chỉ được sử dụng **để đánh giá**, không chọn lại alpha trên test.
- [ ] Metric và đơn vị phản ánh mục tiêu quyết định; có so MAE/RMSE và lỗi theo phân khúc.
- [ ] Không gọi **hệ số 0 của Lasso** là bằng chứng biến không có tác động.
- [ ] Không gọi hệ số Ridge đã co là ước lượng nhân quả hay “tầm quan trọng thật”.
- [ ] Đã kiểm tra nguy cơ **underfitting** khi regularization quá mạnh.
- [ ] Đã kiểm tra mô hình có thể tạo dự báo **âm/ngoài miền hợp lệ** không.
- [ ] Có kiểm tra distribution shift, tuần đặc biệt, mùa vụ và các chỉ số guardrail.
- [ ] Giữ nguyên pipeline, phiên bản và **feature contract** khi chuyển sang production.
- [ ] Có kế hoạch theo dõi sai số khi nhãn đã đối soát, phát hiện drift và rollback.
- [ ] Đã nêu rõ bộ số liệu trong bài **giả định**; không suy rộng thành KPI thực tế.
- [ ] Kết luận tách **kết quả ngoài mẫu, giới hạn và hành động xác minh tiếp theo**.

**Ghi nhớ:** khi mục tiêu chính là **dự đoán**, regularization là công cụ điều chỉnh **mức phức tạp và độ nhạy của hệ số** để tìm mô hình có kết quả tốt hơn ngoài mẫu. **Ridge (L2)** thường co hệ số và hữu ích khi tín hiệu chồng lấn; **Lasso (L1)** có thể tạo hệ số bằng 0 nhưng việc chọn biến có thể bất ổn; **Elastic Net** kết hợp cả hai. Không có phương pháp nào thay thế việc **chọn target đúng, kiểm tra feature theo thời điểm, chuẩn hóa trong pipeline, chia dữ liệu đúng thiết kế, tune bằng CV và so baseline trên holdout**. Một mô hình có điều chuẩn chỉ đáng triển khai khi dự báo của nó cải thiện được quyết định nghiệp vụ trong điều kiện thực tế, với độ bất định và giới hạn được nói rõ.
