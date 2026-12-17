# Robust regression khi dữ liệu có nhiễu hoặc ngoại lệ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao bình phương sai số của OLS khiến hồi quy tuyến tính nhạy với một số quan sát cực đoan.
2. Phân biệt **outlier theo trục mục tiêu**, **high-leverage point** và **influential observation**; không đồng nhất mọi điểm hiếm với dữ liệu lỗi.
3. So sánh loss bình phương, absolute loss và Huber loss; giải thích cách các phương pháp Huber, RANSAC và Theil–Sen xử lý nhiễu khác nhau.
4. Chọn phương pháp robust regression theo cấu trúc nhiễu, số lượng ngoại lệ, kích thước dữ liệu và mục tiêu dự báo hoặc suy luận.
5. Kiểm tra residual, leverage, ảnh hưởng của từng quan sát và hiệu năng trên tập kiểm thử phù hợp.
6. Đưa tiền xử lý, chọn ngưỡng và mô hình robust vào cross-validation đúng cách, tránh data leakage và không xóa trường hợp hiếm hợp lệ.

Bài thuộc chương **Hồi quy tuyến tính** của module **AI_MACHINE_LEARNING**. Trong quy trình chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình cổ điển, hồi quy tuyến tính thường là baseline dễ diễn giải. Tuy nhiên, dữ liệu thực tế có thể chứa lỗi đo, sự kiện hiếm hợp lệ, nhiễu có đuôi nặng hoặc một số quan sát có ảnh hưởng rất lớn. Robust regression cung cấp những cách ước lượng ít nhạy hơn với một số dạng nhiễu đó.

## 1. Vì sao OLS nhạy với ngoại lệ?

Hồi quy tuyến tính với Ordinary Least Squares (OLS) tìm hệ số bằng cách tối thiểu hóa tổng bình phương residual:

\[
\boxed{\min_{\beta_0,\beta}\sum_{i=1}^{n}
\left(y_i-\beta_0-x_i^\top\beta\right)^2.}
\]

Residual của quan sát \(i\) là:

\[
r_i=y_i-\hat y_i.
\]

Vì residual được bình phương, một sai lệch lớn có thể đóng góp rất nhiều vào hàm mục tiêu. Ví dụ:

| Residual | Bình phương residual |
|---:|---:|
| 1 | 1 |
| 2 | 4 |
| 5 | 25 |
| 10 | 100 |
| 30 | 900 |

Một điểm có residual 30 đóng góp bằng tổng đóng góp của 900 điểm có residual bằng 1. Vì vậy, một vài quan sát cực đoan có thể kéo đường hồi quy về phía chúng.

### Ví dụ trong nền tảng học tập

Giả sử ta dự đoán điểm cuối khóa từ số giờ luyện tập:

- Phần lớn người học có 1–8 giờ luyện tập và điểm nằm trong vùng phổ biến.
- Một số bản ghi ghi 300 giờ do lỗi đơn vị phút/giờ.
- Một người học thực sự luyện tập rất nhiều trước kỳ thi và đạt điểm cao.
- Một người có số giờ luyện tập bình thường nhưng điểm thấp do sự cố riêng.

Ba trường hợp cuối/đầu có thể đều tạo ra điểm xa đường hồi quy, nhưng nguyên nhân khác nhau. Robust regression giảm ảnh hưởng của một số residual lớn; nó **không xác định được bản ghi nào là lỗi dữ liệu** và không thay thế việc kiểm tra nguồn.

## 2. Phân biệt outlier, leverage và influence

Ba khái niệm thường bị nhầm lẫn:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Vertical outlier** | Giá trị \(y\) lệch xa giá trị dự đoán tại \(x\) | Cùng 4 giờ học nhưng điểm thấp khác thường |
| **High leverage point** | Vector đặc trưng \(x\) nằm xa vùng đặc trưng phổ biến | Một người có 100 giờ học trong khi đa số dưới 10 giờ |
| **Influential observation** | Bỏ quan sát đó làm hệ số hoặc dự đoán thay đổi đáng kể | Một điểm cực trị kéo mạnh độ dốc của đường hồi quy |

Một điểm high leverage không nhất thiết có residual lớn. Nếu nó nằm đúng xu hướng, điểm đó có thể giúp xác định độ dốc. Một điểm residual lớn cũng không nhất thiết có ảnh hưởng lớn đến hệ số nếu nó nằm ở vùng \(x\) phổ biến. **Influence** phụ thuộc cả vị trí trong không gian đặc trưng và residual.

### Hình dung trên dữ liệu một chiều

~~~text
y
^
|                          x  high leverage
|                       /
|          o  o  o    /
|       o  o  o  o  /
|    o  o  o       /
|              x  vertical outlier
|____________________________> x
~~~

Sơ đồ chỉ mang tính khái niệm. Điểm ở xa theo trục \(x\) có leverage cao; điểm xa theo trục \(y\) so với xu hướng có residual lớn. Một quan sát có thể đồng thời thuộc cả hai nhóm.

### Vì sao phân biệt này quan trọng?

- Huber loss giảm ảnh hưởng của **residual lớn**, nhưng một điểm high leverage có thể kéo mô hình khiến residual của chính nó không còn lớn.
- RANSAC tìm một nhóm quan sát nhất quán với mô hình và có thể loại điểm không phù hợp khỏi consensus set.
- Theil–Sen dùng trung vị của nhiều ước lượng nên bền hơn với một số quan sát cực đoan trong bài toán phù hợp.
- Không phương pháp nào tự bảo đảm chống mọi dạng contamination, nhất là khi dữ liệu có nhiều nhóm hợp lệ hoặc quan hệ phi tuyến.

## 3. OLS và các hàm mất mát robust

### Bình phương loss (L2)

\[
\rho(r)=\frac{1}{2}r^2.
\]

Đạo hàm theo residual là \(\psi(r)=r\), nên độ lớn ảnh hưởng tăng không giới hạn khi residual tăng. Đây là lý do OLS nhạy với residual cực lớn.

### Absolute loss (L1)

\[
\rho(r)=|r|.
\]

L1 tăng tuyến tính theo độ lớn residual, ít bị một vài residual cực lớn chi phối hơn bình phương loss. Hồi quy tối thiểu tổng trị tuyệt đối thường ước lượng **conditional median** của \(Y\) theo \(X\), không phải conditional mean.

Một cách tổng quát hơn là quantile regression với quantile \(\tau\), tối thiểu hóa pinball loss:

\[
\rho_\tau(r)=
\begin{cases}
\tau r,&r\ge0,\\
(\tau-1)r,&r<0.
\end{cases}
\]

Với \(\tau=0{,}5\), loss tỷ lệ với absolute loss và mô hình nhắm đến trung vị có điều kiện.

### Huber loss

Huber kết hợp L2 cho residual nhỏ và L1 cho residual lớn:

\[
\boxed{
\rho_\delta(r)=
\begin{cases}
\frac{1}{2}r^2,&|r|\le\delta,\\
\delta\left(|r|-\frac{1}{2}\delta\right),&|r|>\delta.
\end{cases}}
\]

- Khi \(|r|\le\delta\), loss giống bình phương loss, giữ độ nhạy với sai lệch nhỏ.
- Khi \(|r|>\delta\), loss tăng tuyến tính, giảm mức chi phối của residual cực lớn.
- \(\delta\) là điểm chuyển giữa hai vùng; cách chọn cần dựa trên thang đo residual và kiểm định.

Đạo hàm theo residual:

\[
\psi_\delta(r)=
\begin{cases}
r,&|r|\le\delta,\\
\delta\,\operatorname{sign}(r),&|r|>\delta.
\end{cases}
\]

Độ lớn \(\psi\) bị chặn ở \(\delta\), nên một residual rất lớn không tiếp tục tăng tuyến tính ảnh hưởng lên phương trình ước lượng như OLS.

### So sánh trực giác

| Độ lớn residual | OLS: \(r^2/2\) | Huber | L1 |
|---:|---:|---:|---:|
| Nhỏ | Tăng theo bình phương | Tăng theo bình phương | Tăng tuyến tính |
| Vừa | Tăng nhanh | Có thể còn ở vùng bình phương | Tăng tuyến tính |
| Rất lớn | Tăng rất nhanh | Tăng tuyến tính | Tăng tuyến tính |

Huber là một lựa chọn trung gian: giữ hiệu quả của bình phương loss với residual nhỏ và giảm nhạy với residual lớn. Huber vẫn không miễn nhiễm với điểm có leverage cao.

## 4. M-estimation và cách hiểu trọng số robust

Nhiều phương pháp robust thuộc họ **M-estimators**: thay tổng bình phương bằng tổng một hàm loss ít nhạy hơn:

\[
\hat\beta=\arg\min_\beta
\sum_{i=1}^{n}\rho\left(
\frac{y_i-\beta_0-x_i^\top\beta}{s}
\right),
\]

trong đó \(s\) là thước đo scale residual. Chia cho scale giúp ngưỡng loss có ý nghĩa tương đối với độ nhiễu.

Một cách tính thường gặp là **Iteratively Reweighted Least Squares (IRLS)**:

1. Khởi tạo hệ số hồi quy.
2. Tính residual đã chuẩn hóa.
3. Tính trọng số từ hàm \(\psi(r)/r\).
4. Giải bài toán bình phương có trọng số.
5. Lặp lại đến khi hệ số hoặc loss hội tụ.

Với Huber, quan sát có residual nhỏ thường nhận trọng số gần 1; quan sát có residual lớn nhận trọng số giảm xấp xỉ tỷ lệ nghịch với độ lớn residual. Đây là trọng số **được cập nhật từ residual của mô hình**, khác với trọng số biết trước trong Weighted Least Squares.

### Robust regression không đồng nghĩa robust standard errors

Hai khái niệm này giải quyết hai vấn đề khác nhau:

- **Robust regression:** thay đổi cách ước lượng hệ số để giảm ảnh hưởng của một số quan sát.
- **Heteroskedasticity-robust standard errors:** giữ ước lượng OLS nhưng điều chỉnh ước lượng phương sai/sai số chuẩn để suy luận bền hơn với phương sai sai số không đồng nhất, dưới các điều kiện thích hợp.

Robust standard errors không làm đường OLS bớt bị kéo bởi outlier. Ngược lại, dùng Huber loss không tự động giải quyết mọi vấn đề về sai số chuẩn, phụ thuộc theo nhóm hoặc đặc tả mô hình sai.

## 5. Huber regression

Huber regression ước lượng hệ số bằng Huber loss. Trong scikit-learn, HuberRegressor có các tham số quan trọng:

- **epsilon:** ngưỡng residual chuẩn hóa; phải lớn hơn 1. Giá trị mặc định 1,35 là lựa chọn thường dùng, không phải tối ưu cho mọi dữ liệu.
- **alpha:** mức regularization L2.
- **fit_intercept:** có ước lượng intercept hay không.
- **max_iter:** số vòng lặp tối đa.

Trong HuberRegressor, ngưỡng outlier được xác định tương đối theo scale residual mà thuật toán ước lượng. Không nên nhầm epsilon trực tiếp với một ngưỡng điểm số hay số phút trên thang \(y\).

### Khi phù hợp

- Nhiễu mục tiêu có một số residual lớn nhưng phần lớn quan sát vẫn tuân theo xu hướng chung.
- Muốn giữ đóng góp của mọi quan sát nhưng giảm ảnh hưởng của các residual lớn.
- Cần một baseline robust tương đối dễ triển khai.

### Giới hạn

- Có thể vẫn bị ảnh hưởng bởi high leverage points.
- Không tự phát hiện lỗi đo lường hoặc sai đơn vị.
- Nếu dữ liệu có hai nhóm quan hệ khác nhau, Huber có thể tìm một đường trung gian không phù hợp nhóm nào.
- Cần chuẩn hóa đặc trưng khi thang đo khác nhau, đặc biệt khi có regularization.

## 6. RANSAC regression

**RANdom SAmple Consensus (RANSAC)** tìm mô hình phù hợp với một tập con quan sát gọi là *inliers*:

1. Chọn ngẫu nhiên một tập con đủ để fit mô hình.
2. Fit mô hình trên tập con đó.
3. Tính residual của các quan sát còn lại.
4. Đánh dấu inlier nếu residual nhỏ hơn ngưỡng.
5. Lặp nhiều lần và chọn mô hình có consensus set tốt theo tiêu chí đã định.
6. Fit lại mô hình trên consensus set.

### Tham số quan trọng

| Tham số | Ý nghĩa |
|---|---|
| min_samples | Số mẫu tối thiểu để fit một mô hình ứng viên |
| residual_threshold | Ngưỡng residual để một điểm được xem là inlier |
| max_trials | Số lần lấy mẫu tối đa |
| stop_probability | Xác suất dừng dựa trên khả năng đã tìm được consensus đủ tốt |
| random_state | Seed để tăng khả năng tái lập |

**residual_threshold** phải được hiểu theo đơn vị của biến mục tiêu khi dùng estimator hồi quy thông thường. Ngưỡng quá nhỏ có thể loại nhầm nhiều quan sát hợp lệ; ngưỡng quá lớn có thể giữ cả điểm nhiễu.

### Khi phù hợp

- Một phần đáng kể dữ liệu là inlier tuân theo cùng một quan hệ.
- Có một số outlier mạnh không tuân theo mô hình.
- Có thể xác định ngưỡng residual có ý nghĩa.

### Giới hạn

- Cần đủ số inlier; nếu phần lớn dữ liệu bị nhiễm hoặc có nhiều cấu trúc khác nhau, consensus có thể sai.
- Kết quả có tính ngẫu nhiên; cần cố định seed và đánh giá độ ổn định.
- Không đảm bảo tìm đúng mô hình nếu ngưỡng, min_samples hoặc số lần thử không phù hợp.
- Nếu inlier/outlier khác nhau theo nhóm hợp lệ, RANSAC có thể loại một nhóm thật.

## 7. Theil–Sen regression

Trong hồi quy tuyến tính đơn, Theil–Sen ước lượng độ dốc bằng **trung vị của các độ dốc giữa từng cặp điểm**:

\[
\hat\beta_1=
\operatorname{median}_{i<j}
\left(\frac{y_j-y_i}{x_j-x_i}\right),
\]

với các cặp \(x_i\ne x_j\). Intercept có thể được ước lượng từ trung vị của \(y_i-\hat\beta_1x_i\).

Trung vị ít bị một vài độ dốc cực lớn chi phối hơn trung bình. Với nhiều đặc trưng, Theil–Sen có các biến thể dựa trên trung vị của nhiều ước lượng từ các tập con.

### Khi phù hợp

- Dữ liệu vừa hoặc nhỏ, muốn một phương pháp bền với một số outlier.
- Quan hệ gần tuyến tính và cần baseline ít phụ thuộc giả định Gaussian.
- Có thể chấp nhận chi phí tính toán cao hơn OLS.

### Giới hạn

- Tính toán có thể tốn kém khi số mẫu hoặc số đặc trưng lớn vì phải xét nhiều tập con.
- Không tự giải quyết quan hệ phi tuyến hoặc nhiều nhóm dữ liệu.
- High leverage points vẫn cần được kiểm tra; robust không có nghĩa bất khả xâm phạm.
- Với dữ liệu lớn, có thể phải dùng giới hạn số tổ hợp hoặc một phương pháp khác.

## 8. Chọn phương pháp theo cấu trúc nhiễu

| Tình huống | Phương pháp nên xem xét | Điều cần kiểm tra |
|---|---|---|
| Một số residual lớn, phần lớn dữ liệu theo cùng xu hướng | Huber | Scale residual, epsilon, leverage |
| Có nhóm inlier rõ và outlier lớn | RANSAC | Tỷ lệ inlier, ngưỡng residual, consensus set |
| Dữ liệu nhỏ/vừa, cần ước lượng bền với vài điểm cực đoan | Theil–Sen | Chi phí tính toán, cấu trúc nhiều biến |
| Mục tiêu là conditional median | LAD/Quantile regression với \(\tau=0.5\) | Ý nghĩa median so với mean |
| Phương sai thay đổi theo mức dự đoán nhưng không có outlier lớn | Weighted Least Squares hoặc mô hình hóa variance | Cơ chế phương sai và trọng số |
| Sai số có đuôi nặng nhưng mọi quan sát đều hợp lệ | Huber/L1 và đánh giá robust | Metric phù hợp với mục tiêu nghiệp vụ |
| Sai đơn vị, log trùng hoặc timestamp sai | Sửa quy trình dữ liệu | Đối chiếu nguồn, không trông chờ estimator |

### Cây quyết định khái niệm

~~~mermaid
flowchart TD
    A["Kiểm tra residual, X và nguồn dữ liệu"] --> B{"Có lỗi dữ liệu được xác minh?"}
    B -->|"Có"| C["Sửa từ nguồn hoặc quarantine theo chính sách"]
    B -->|"Không / chưa rõ"| D{"Phần lớn dữ liệu theo một quan hệ chung?"}
    D -->|"Có"| E{"Có residual lớn đáng kể?"}
    E -->|"Không"| H["OLS baseline và chẩn đoán"]
    E -->|"Có"| F{"Có nhóm inlier tách biệt rõ?"}
    F -->|"Không"| G["Thử Huber và kiểm tra leverage"]
    F -->|"Có"| J["Thử RANSAC"]
    D -->|"Không"| I["Phân tích nhóm, phi tuyến hoặc đặc tả sai"]
    G --> K["Đánh giá trên test phù hợp"]
    H --> K
    I --> K
    J --> K
~~~

Sơ đồ là hướng khám phá, không phải thuật toán tự động chọn mô hình. Nếu quan hệ thật sự phi tuyến hoặc có nhiều nhóm khác nhau, thay loss robust có thể không giải quyết đúng vấn đề.

## 9. Phân tích leverage và influential observations

Đối với hồi quy tuyến tính OLS, ma trận hat:

\[
H=X(X^\top X)^{-1}X^\top
\]

với thiết kế có hạng đầy đủ. Giá trị đường chéo \(h_{ii}\) được gọi là **leverage**. Điểm có leverage cao nằm xa tâm không gian đặc trưng.

Một số công cụ chẩn đoán:

- **Studentized residual:** residual đã chuẩn hóa theo độ biến thiên ước lượng.
- **Cook's distance:** đánh giá mức thay đổi của toàn bộ fitted values khi bỏ một quan sát.
- **DFBETAS:** đo mức thay đổi của từng hệ số khi bỏ quan sát.
- **Leverage:** phát hiện vị trí đặc trưng xa vùng trung tâm.

Các ngưỡng tham khảo như \(2p/n\), \(4/n\) hoặc Cook's distance gần 1 đôi khi được dùng để sàng lọc, nhưng phụ thuộc thiết kế và không phải quy tắc xóa tự động. Cần xem biểu đồ, quy mô mẫu, mục tiêu và bằng chứng nguồn.

### Residual plot

Vẽ residual theo fitted values hoặc từng đặc trưng để tìm:

- Đường cong có hệ thống: mô hình tuyến tính có thể sai dạng.
- Hình phễu: phương sai residual thay đổi.
- Một số residual cực lớn: ứng viên vertical outlier.
- Cụm riêng: có thể thiếu biến nhóm hoặc có nhiều cơ chế sinh dữ liệu.

Một mô hình robust không sửa được mô hình tuyến tính sai dạng. Nếu quan hệ thực tế cong, có thể cần spline, biến đổi hợp lý hoặc mô hình phi tuyến thay vì chỉ giảm trọng số residual.

## 10. Đánh giá robust regression đúng mục tiêu

Không có một metric duy nhất phù hợp mọi trường hợp.

| Metric | Đặc điểm | Khi dùng |
|---|---|---|
| MAE | Trung bình trị tuyệt đối residual | Dễ diễn giải theo đơn vị \(y\), ít nhạy hơn RMSE với residual cực lớn |
| Median Absolute Error | Trung vị trị tuyệt đối residual | Đo sai số điển hình, ít bị một số lỗi cực trị chi phối |
| RMSE | Căn trung bình bình phương residual | Khi sai số lớn cần bị phạt mạnh |
| Huber loss | L2 ở vùng nhỏ, L1 ở vùng lớn | Khi muốn dung hòa sai số nhỏ và ngoại lệ |
| Quantile loss | Phạt bất đối xứng theo quantile | Khi quan tâm phân vị hoặc chi phí sai số bất đối xứng |
| \(R^2\) | So sánh với baseline trung bình | Cần diễn giải cẩn trọng khi test có outlier hoặc shift |

### Test phải phản ánh mục tiêu triển khai

Nếu hệ thống sẽ gặp cả các trường hợp cực đoan hợp lệ, không nên chỉ tạo test “sạch” không có điểm cực trị để làm robust model trông tốt. Có thể báo cáo song song:

1. **Test đại diện:** giữ phân phối thật và các trường hợp hợp lệ như môi trường triển khai.
2. **Stress test:** kiểm tra riêng nhóm có nhiễu lớn, nguồn dữ liệu khác hoặc tình huống hiếm.
3. **Clean reference set:** nếu có tập nhãn chất lượng cao, dùng để đo khả năng ước lượng xu hướng cơ bản; mô tả rõ phạm vi suy luận.

So sánh OLS, Huber, RANSAC và Theil–Sen trên **cùng split**, cùng đặc trưng và cùng metric. Không chọn ngưỡng dựa trên test cuối.

## 11. Ví dụ Python: so sánh OLS, Huber, RANSAC và Theil–Sen

Ví dụ sử dụng Python 3.10+, NumPy, pandas và scikit-learn. Dữ liệu tổng hợp có quan hệ tuyến tính, nhiễu thông thường và một số điểm bị nhiễm theo trục mục tiêu trong train. Test được sinh sạch từ cùng quan hệ cơ bản để minh họa khả năng khôi phục xu hướng.

~~~python
import numpy as np
import pandas as pd
from sklearn.linear_model import (
    LinearRegression,
    HuberRegressor,
    RANSACRegressor,
    TheilSenRegressor,
)
from sklearn.metrics import mean_absolute_error, mean_squared_error

rng = np.random.default_rng(23)

# Train: y = 4 + 3x + noise, sau đó thêm vertical outliers.
n_train = 240
X_train = rng.uniform(-3, 3, size=(n_train, 1))
y_train = 4 + 3 * X_train[:, 0] + rng.normal(0, 1.5, n_train)

outlier_idx = rng.choice(n_train, size=18, replace=False)
y_train[outlier_idx] += rng.choice(
    [-1, 1], size=len(outlier_idx)
) * rng.uniform(18, 35, size=len(outlier_idx))

# Test sạch từ cùng cơ chế nền; giữ độc lập với train.
n_test = 1000
X_test = rng.uniform(-3, 3, size=(n_test, 1))
y_test = 4 + 3 * X_test[:, 0] + rng.normal(0, 1.5, n_test)

models = {
    "OLS": LinearRegression(),
    "Huber": HuberRegressor(
        epsilon=1.35,
        alpha=0.0001,
        max_iter=1000,
    ),
    "RANSAC": RANSACRegressor(
        estimator=LinearRegression(),
        min_samples=2,
        residual_threshold=4.5,
        max_trials=500,
        random_state=23,
    ),
    "Theil-Sen": TheilSenRegressor(
        random_state=23,
        max_subpopulation=10000,
    ),
}

rows = []
for name, model in models.items():
    model.fit(X_train, y_train)
    prediction = model.predict(X_test)
    # RANSAC bọc estimator cơ sở trong thuộc tính estimator_.
    fitted_estimator = getattr(model, "estimator_", model)
    rows.append({
        "model": name,
        "intercept": float(fitted_estimator.intercept_),
        "slope": float(np.ravel(fitted_estimator.coef_)[0]),
        "MAE_clean_test": mean_absolute_error(y_test, prediction),
        "RMSE_clean_test": mean_squared_error(
            y_test, prediction
        ) ** 0.5,
    })
    if hasattr(model, "inlier_mask_"):
        print("RANSAC inliers:", int(model.inlier_mask_.sum()))

print(pd.DataFrame(rows).round(3).to_string(index=False))
print("Số điểm bị nhiễm trong train:", len(outlier_idx))
~~~

### Cách đọc kết quả

- Đường sinh dữ liệu có intercept 4 và slope 3. Đây là giá trị tham chiếu của ví dụ tổng hợp, không phải mục tiêu biết trước trong dữ liệu thực.
- OLS có thể bị các vertical outliers kéo lệch; Huber giảm ảnh hưởng residual lớn; RANSAC tìm consensus; Theil–Sen dùng trung vị của nhiều độ dốc.
- Các con số cụ thể thay đổi theo seed, phiên bản thư viện và ngưỡng. Không có thứ hạng đảm bảo giữa các phương pháp.
- Test sạch chỉ trả lời câu hỏi về xu hướng nền. Nếu môi trường thật có outliers hợp lệ, cần thêm test đại diện có các trường hợp đó.
- RANSAC threshold 4,5 có đơn vị là đơn vị \(y\) trong ví dụ. Với bài toán khác, cần chọn theo scale residual/định nghĩa nghiệp vụ, không sao chép máy móc.

## 12. Ví dụ riêng: vì sao high leverage cần kiểm tra khác

Một điểm có \(x\) rất xa phần còn lại có thể kéo độ dốc, ngay cả khi số lượng điểm đó nhỏ. Residual-based robust loss không nhất thiết loại được nó: sau khi mô hình bị kéo, residual của chính điểm leverage có thể nhỏ.

Ví dụ:

~~~python
import numpy as np
from sklearn.linear_model import LinearRegression, HuberRegressor

rng = np.random.default_rng(31)
x = rng.uniform(-2, 2, size=100)
y = 5 + 2 * x + rng.normal(0, 0.4, size=100)

# Một điểm high leverage: x rất xa miền thông thường.
# y được đặt lệch khỏi xu hướng để minh họa ảnh hưởng.
x = np.append(x, 25.0)
y = np.append(y, -10.0)
X = x.reshape(-1, 1)

ols = LinearRegression().fit(X, y)
huber = HuberRegressor(epsilon=1.35).fit(X, y)

print("OLS:", ols.intercept_, ols.coef_[0])
print("Huber:", huber.intercept_, huber.coef_[0])
~~~

Đoạn mã cho phép quan sát hai đường fit; nó không phải phép kiểm định tổng quát rằng Huber thất bại với mọi high leverage point. Cần xem leverage, residual, Cook's distance hoặc DFBETAS trên baseline phù hợp, kiểm tra nguồn và đánh giá độ nhạy khi bỏ/giữ điểm đó.

## 13. Các quyết định tiền xử lý trước robust regression

### Sửa lỗi đã xác minh

Nếu một cột thời gian bị ghi theo giây nhưng schema yêu cầu phút, hãy sửa tại nguồn hoặc bằng phép chuyển đổi có thể truy vết. Robust loss không nên được dùng để che một lỗi đơn vị đã biết.

### Giữ trường hợp hiếm hợp lệ

Nếu người học thực sự có thời gian luyện tập cao và thuộc quần thể mục tiêu, loại họ sẽ làm mô hình kém đại diện. Có thể:

- Giữ dữ liệu và dùng loss ít nhạy nếu mục tiêu phù hợp.
- Phân tích riêng nhóm hành vi đặc biệt.
- Thêm đặc trưng ngữ cảnh để mô hình giải thích được sự khác biệt.
- Báo cáo hiệu năng trên nhóm hiếm.

### Biến đổi đặc trưng hoặc mục tiêu

Log-transform có thể phù hợp với đại lượng dương lệch phải, nhưng thay đổi thang đo và cách diễn giải. Nếu biến đổi \(y\), dự đoán sau khi inverse-transform có thể cần hiệu chỉnh để ước lượng mean trên thang gốc. Không biến đổi chỉ để loại bỏ điểm bất thường mà chưa xác định estimand.

### Robust scaling

RobustScaler dùng median và IQR để scale đặc trưng, ít bị cực trị ảnh hưởng hơn StandardScaler. Nó giúp một số thuật toán tối ưu/khoảng cách hoạt động ổn định hơn, nhưng **không biến high leverage thành điểm bình thường** và không thay thế robust loss.

Mọi imputer, scaler, biến đổi và ngưỡng học từ dữ liệu phải được fit trên train/fold rồi áp dụng lên validation/test.

## 14. Những giới hạn và trường hợp robust regression không giải quyết được

1. **Sai đặc tả mô hình:** quan hệ phi tuyến hoặc thiếu tương tác; đổi loss không tự sửa dạng hàm.
2. **Nhiều nhóm hợp lệ:** một đường chung có thể không đại diện cho nhóm nào; cần phân tầng, biến nhóm, tương tác hoặc mô hình phân cấp.
3. **High leverage:** residual-based robust estimator có thể vẫn bị điểm xa trong không gian X tác động.
4. **Nhiễu không đối xứng:** Huber/L1 không tự giải quyết mọi dạng sai lệch có điều kiện hoặc bias đo lường.
5. **Phương sai thay đổi:** nếu variance tăng theo fitted value, cần kiểm tra heteroskedasticity và có thể mô hình hóa variance/weights.
6. **Dữ liệu phụ thuộc:** chuỗi thời gian, người học lặp lại hoặc lớp học có tương quan nội nhóm; robust loss không thay thế mô hình hóa cấu trúc phụ thuộc và sai số chuẩn theo cluster.
7. **Contamination quá lớn:** nếu phần lớn dữ liệu sai hoặc có nhiều cơ chế khác nhau, không có bảo đảm tìm được xu hướng đúng.
8. **Nhãn sai có hệ thống:** robust regression có thể giảm ảnh hưởng một số điểm nhưng không sửa định nghĩa nhãn sai.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Robust regression luôn tốt hơn OLS.” | Nếu nhiễu gần Gaussian, không có outlier ảnh hưởng lớn và mục tiêu là mean, OLS có thể hiệu quả hơn. |
| “Huber loại bỏ outlier.” | Huber giảm ảnh hưởng residual lớn trong hàm loss; quan sát vẫn có thể tham gia fit. |
| “Huber xử lý mọi high leverage point.” | Huber chủ yếu robust theo residual; leverage cần chẩn đoán riêng. |
| “RANSAC biết điểm nào là lỗi dữ liệu.” | Nó tìm consensus theo mô hình và ngưỡng, không xác định nguyên nhân lỗi. |
| “Theil–Sen phù hợp với mọi cỡ dữ liệu.” | Chi phí có thể lớn khi nhiều mẫu/đặc trưng; cần kiểm tra giới hạn tính toán. |
| “Robust standard errors làm OLS thành robust regression.” | Chúng điều chỉnh suy luận/sai số chuẩn, không thay đổi hệ số OLS. |
| “MAE luôn là metric tốt nhất cho robust model.” | Metric phải phản ánh chi phí sai số và mục tiêu nghiệp vụ; RMSE vẫn quan trọng khi sai số lớn cần bị phạt mạnh. |
| “Cứ loại điểm có residual lớn là mô hình tốt hơn.” | Residual lớn có thể là trường hợp hợp lệ hoặc dấu hiệu mô hình sai dạng. |
| “RANSAC threshold có thể sao chép giữa bài toán.” | Threshold mang đơn vị mục tiêu và phụ thuộc scale nhiễu. |
| “RobustScaler giải quyết outlier trong y.” | RobustScaler chủ yếu scale X; không sửa nhãn y cực trị. |
| “Một điểm high leverage luôn gây ảnh hưởng lớn.” | Leverage cao không đồng nghĩa influential; cần xét residual và thay đổi fit. |
| “Test sạch là đủ để chứng minh mô hình triển khai tốt.” | Test phải phản ánh các trường hợp hợp lệ mà hệ thống sẽ gặp; stress/clean tests chỉ bổ sung. |

## 16. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Ảnh hưởng của bình phương loss

Hai mô hình có residual trên bốn quan sát lần lượt:

- Mô hình A: \(0,0,0,10\).
- Mô hình B: \(3,3,3,3\).

Tính tổng bình phương residual và MAE của mỗi mô hình. Metric nào ưu tiên A, metric nào ưu tiên B? Vì sao?

### Bài 2 — Phân loại điểm dữ liệu

Một quan sát có đặc trưng \(x\) nằm xa toàn bộ dữ liệu còn lại nhưng residual nhỏ. Nó thuộc nhóm nào? Có thể kết luận nó influential không? Cần kiểm tra gì?

### Bài 3 — Chọn phương pháp

Một bộ dữ liệu có 90% quan sát theo một đường tuyến tính và 10% quan sát có residual rất lớn, không theo quan hệ đó. Bạn muốn tìm xu hướng của nhóm đa số. Hãy so sánh Huber và RANSAC, nêu điều kiện/ngưỡng cần chọn.

### Bài 4 — Phân biệt robust regression và robust standard errors

Một báo cáo dùng OLS với heteroskedasticity-robust standard errors. Một số điểm extreme vẫn kéo độ dốc. Tại sao điều này không mâu thuẫn? Cần đổi điều gì nếu muốn giảm ảnh hưởng của residual cực lớn?

### Bài 5 — Thiết kế đánh giá

Bạn dự đoán điểm cuối khóa. Test thật có cả người học chuyên sâu hợp lệ và một số lỗi nhập liệu chưa được xác minh. Hãy đề xuất cách xây tập đánh giá, metric và quy trình kiểm tra trước khi kết luận Huber tốt hơn OLS.

### Gợi ý tự đối chiếu

1. A: SSE \(=0+0+0+100=100\), MAE \(=10/4=2{,}5\). B: SSE \(=9+9+9+9=36\), MAE \(=3\). **MAE ưu tiên A**, còn **SSE/RMSE ưu tiên B**. A tốt ở ba điểm nhưng có một sai số lớn; B sai đều hơn. Metric được chọn phải phản ánh chi phí của sai số lớn trong bài toán.
2. Đây là **high leverage point**; residual nhỏ không chứng minh không influential. Kiểm tra leverage, Cook's distance, DFBETAS và độ nhạy của hệ số khi fit có/không có điểm đó, đồng thời xác minh nguồn.
3. Huber giữ mọi điểm nhưng giảm trọng số residual lớn; RANSAC tìm consensus set và có thể phù hợp khi nhóm đa số thật sự tuân theo một mô hình chung. Chọn Huber threshold/scale hoặc RANSAC residual_threshold, min_samples, max_trials trên validation; kiểm tra tỷ lệ inlier và nhóm bị loại.
4. Robust standard errors chỉ thay đổi ước lượng bất định của hệ số, không thay hệ số OLS. Muốn giảm ảnh hưởng residual lớn, cân nhắc Huber/L1/RANSAC/Theil–Sen tùy cấu trúc và mục tiêu, sau khi xác minh dữ liệu.
5. Tạo test đại diện có người học chuyên sâu hợp lệ; lỗi nhập liệu cần xác minh từ nguồn hoặc đánh dấu thành nhóm riêng, không gộp với trường hợp hiếm hợp lệ. Báo MAE/RMSE và metric theo nhóm; có thể thêm clean reference/stress test. Chọn mô hình trên train/validation, khóa ngưỡng và đánh giá test cuối; so sánh hệ số/residual và phân tích các điểm high leverage.

## 17. Checklist trước khi chọn robust regression

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Mục tiêu | Dự báo mean, median, quantile hay tìm xu hướng của nhóm inlier? |
| Nguồn dữ liệu | Có lỗi đơn vị, duplicate, timestamp hoặc nhãn sai đã xác minh không? |
| Outlier | Điểm có residual lớn, leverage cao hay influential? |
| Cấu trúc | Có một quan hệ chung hay nhiều nhóm/phi tuyến? |
| Baseline | OLS và residual diagnostics đã được đánh giá chưa? |
| Loss | L2, L1, Huber hay quantile phù hợp chi phí sai số nào? |
| RANSAC | Inlier ratio, residual threshold và số lần thử có cơ sở không? |
| Theil–Sen | Kích thước dữ liệu và chi phí tính toán có phù hợp không? |
| Tiền xử lý | Imputer/scaler/transform có fit trên train/fold không? |
| Đánh giá | Test đại diện, clean reference và stress test có được phân biệt không? |
| Ổn định | Hệ số, residual, inlier set và metric có ổn định theo split không? |
| Truy vết | Có lưu estimator, tham số, threshold, phiên bản và lý do xử lý không? |

**Ghi nhớ:** Robust regression giảm độ nhạy của ước lượng trước một số dạng nhiễu hoặc residual cực lớn; **Huber** làm loss chuyển từ bình phương sang tuyến tính, **RANSAC** tìm nhóm nhất quán, còn **Theil–Sen** dựa trên trung vị của nhiều ước lượng. Trước khi chọn phương pháp, hãy phân biệt lỗi dữ liệu với trường hợp hiếm hợp lệ, kiểm tra cả residual lẫn leverage, xác định mục tiêu dự báo/suy luận và đánh giá trên tập dữ liệu phản ánh đúng môi trường sử dụng.
