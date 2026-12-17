# Đặc trưng đa thức và giới hạn khi mở rộng số chiều

Một mô hình tuyến tính có thể dự báo thời gian học dựa trên số bài đã hoàn thành. Nhưng mối quan hệ giữa hai đại lượng có thể không tuyến tính: hoàn thành thêm vài bài đầu tiên có thể giúp rút ngắn thời gian đáng kể, trong khi lợi ích của những bài tiếp theo giảm dần. **Đặc trưng đa thức (polynomial features)** là một cách mở rộng đầu vào để mô hình tuyến tính theo hệ số có thể biểu diễn đường cong và tương tác giữa các biến.

Ý tưởng này rất hữu ích trong **xây dựng đặc trưng (feature engineering)**, nhưng có một đánh đổi: khi số biến đầu vào hoặc bậc đa thức tăng, số đặc trưng có thể tăng rất nhanh. Mô hình dễ trở nên khó diễn giải, đa cộng tuyến mạnh, tốn bộ nhớ và overfit nếu dữ liệu không đủ.

Bài học thuộc chương **Xây dựng đặc trưng** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Trong bài này, ta xem mở rộng đa thức là một phép biến đổi đặc trưng phải được thiết kế, fit và đánh giá có kiểm soát; **thêm nhiều cột không đồng nghĩa mô hình sẽ học tốt hơn**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao đặc trưng đa thức giúp mô hình tuyến tính biểu diễn quan hệ phi tuyến theo đầu vào.
2. Tạo các hạng tử bậc hai, bậc ba và tương tác giữa biến từ tập đặc trưng ban đầu.
3. Tính số đặc trưng được sinh ra theo số biến và bậc đa thức.
4. Nhận diện đa cộng tuyến, overfitting, độ nhạy với ngoại lệ, chi phí tính toán và rủi ro ngoại suy.
5. Sử dụng scaling, regularization, cross-validation và pipeline để lựa chọn bậc đa thức hợp lý.
6. Phân biệt mở rộng đa thức với mã hóa phân loại, biến đổi log, spline và các phương pháp mô hình hóa phi tuyến khác.
7. Viết quy trình Python với scikit-learn để so sánh mô hình tuyến tính và mô hình có đặc trưng đa thức mà không rò rỉ thông tin từ validation/test.

## 2. Vì sao cần mở rộng đặc trưng?

Giả sử ta muốn dự báo điểm đánh giá khóa học \(y\) từ số giờ tự học \(x\). Hồi quy tuyến tính đơn giản:

\[
\hat y=\beta_0+\beta_1x
\]

chỉ biểu diễn một đường thẳng. Nếu quan hệ thật có dạng cong, đường thẳng có thể bỏ sót cấu trúc.

Ta thêm đặc trưng bình phương:

\[
x^2
\]

và xây dựng:

\[
\hat y=\beta_0+\beta_1x+\beta_2x^2.
\]

Mô hình vẫn tuyến tính theo các hệ số \(\beta_0,\beta_1,\beta_2\), nhưng đường dự đoán theo \(x\) có thể là một parabol. Đây là điểm quan trọng: **hồi quy đa thức là mô hình tuyến tính theo tham số trên một không gian đặc trưng đã biến đổi**, không phải thuật toán tối ưu phi tuyến theo hệ số.

### 2.1. Ví dụ trực quan

Giả sử mức độ tiến bộ tăng nhanh ở giai đoạn đầu khi học viên tăng thời gian luyện tập, rồi chậm dần. Một đường thẳng có thể đánh giá quá thấp giai đoạn đầu và quá cao giai đoạn sau. Hạng tử bình phương giúp mô hình biểu diễn độ cong:

\[
\hat y=\beta_0+\beta_1x+\beta_2x^2.
\]

Nếu \(\beta_2<0\), đường cong có thể lõm xuống; nếu \(\beta_2>0\), đường cong có thể lõm lên. Dấu và độ lớn hệ số cần được học từ dữ liệu; không tự gán dấu theo trực giác.

### 2.2. Nhiều biến: tương tác và độ cong riêng

Với hai biến đầu vào \(x_1,x_2\), mở rộng tới bậc hai thường tạo:

\[
\phi(x_1,x_2)=
\left[1,\ x_1,\ x_2,\ x_1^2,\ x_1x_2,\ x_2^2\right].
\]

Mô hình:

\[
\hat y=\beta_0+\beta_1x_1+\beta_2x_2
+\beta_3x_1^2+\beta_4x_1x_2+\beta_5x_2^2.
\]

Các thành phần có ý nghĩa khác nhau:

- \(x_1^2\), \(x_2^2\): biểu diễn độ cong theo từng biến.
- \(x_1x_2\): biểu diễn tương tác; tác động của \(x_1\) có thể thay đổi theo mức \(x_2\).
- \(x_1,x_2\): các hiệu ứng bậc một.

Ví dụ, thời gian tự học có thể liên hệ với điểm số khác nhau tùy số bài tập đã làm. Hạng tử tương tác \(x_1x_2\) cho phép mô hình thể hiện một phần quan hệ đó. Nó **không tự chứng minh tương tác nhân quả**; cần kiểm tra thiết kế dữ liệu và diễn giải phù hợp.

## 3. Các loại hạng tử đa thức

Với \(n\) đặc trưng đầu vào, mở rộng đa thức có thể sinh hạng tử từ tích của các đặc trưng.

### 3.1. Hạng tử bậc một

Các đặc trưng gốc:

\[
x_1,x_2,\ldots,x_n.
\]

Đây là đầu vào của mô hình tuyến tính thông thường. Trong nhiều thư viện, khi sinh đa thức, các hạng tử bậc một vẫn được giữ lại.

### 3.2. Hạng tử bậc hai

Bao gồm:

- Bình phương: \(x_1^2,x_2^2,\ldots,x_n^2\).
- Tương tác cặp: \(x_ix_j\) với \(i\ne j\).

Ví dụ với ba biến:

\[
x_1,\ x_2,\ x_3,\ x_1^2,\ x_1x_2,\ x_1x_3,\
x_2^2,\ x_2x_3,\ x_3^2.
\]

### 3.3. Hạng tử bậc ba trở lên

Ở bậc ba, có các dạng:

\[
x_i^3,\quad x_i^2x_j,\quad x_ix_jx_k.
\]

Bậc càng cao, đường cong và tương tác càng linh hoạt. Tuy nhiên, mô hình có thể dao động mạnh giữa các điểm dữ liệu, nhất là ở vùng ít quan sát hoặc ngoài phạm vi train.

### 3.4. Bậc tổng của một hạng tử

**Bậc của hạng tử** là tổng số mũ của các biến trong tích. Ví dụ:

| Hạng tử | Bậc tổng |
| --- | ---: |
| \(x_1\) | 1 |
| \(x_1^2\) | 2 |
| \(x_1x_2\) | 2 |
| \(x_1^2x_2\) | 3 |
| \(x_1x_2x_3\) | 3 |
| \(x_1^2x_2x_3^2\) | 5 |

Khi chọn degree bằng 3 trong PolynomialFeatures của scikit-learn, mặc định sẽ tạo **mọi hạng tử có tổng bậc từ 0 đến 3**, nếu include_bias=True. Nếu không muốn cột hằng 1, đặt include_bias=False; mô hình có intercept riêng thường dùng cách này.

## 4. Số lượng đặc trưng tăng nhanh như thế nào?

Đây là giới hạn quan trọng nhất khi mở rộng số chiều.

Với \(n\) biến đầu vào và tất cả hạng tử có tổng bậc **không vượt quá \(d\)**, số hạng tử bao gồm cả hằng số là:

\[
\boxed{N(n,d)=\binom{n+d}{d}
=\frac{(n+d)!}{n!\,d!}}.
\]

Nếu không tạo hằng số (bias), số đặc trưng mới là:

\[
N_{\text{no-bias}}(n,d)=\binom{n+d}{d}-1.
\]

### 4.1. Ví dụ tính số chiều

| Số biến gốc \(n\) | Bậc \(d\) | Số hạng tử có bias | Không có bias |
| ---: | ---: | ---: | ---: |
| 2 | 2 | 6 | 5 |
| 5 | 2 | 21 | 20 |
| 10 | 2 | 66 | 65 |
| 10 | 3 | 286 | 285 |
| 20 | 3 | 1.771 | 1.770 |
| 100 | 3 | 176.851 | 176.850 |

Chỉ tăng từ 10 lên 100 biến gốc ở bậc ba đã làm số hạng tử tăng từ **286** lên **176.851** (tính cả bias). Nếu số hàng dữ liệu không lớn hơn số cột, mô hình càng dễ gặp vấn đề về độ ổn định và tổng quát hóa.

### 4.2. Vì sao công thức là tổ hợp có lặp?

Mỗi hạng tử có dạng:

\[
x_1^{a_1}x_2^{a_2}\cdots x_n^{a_n},
\]

với \(a_i\) là số nguyên không âm và:

\[
a_1+a_2+\cdots+a_n\le d.
\]

Đếm số nghiệm nguyên không âm của bất đẳng thức trên tương đương thêm một biến phụ để biến tổng thành \(d\); dùng quy tắc **stars and bars** cho ta \(\binom{n+d}{d}\).

### 4.3. Chỉ lấy tương tác không lặp biến

Nếu không muốn các lũy thừa như \(x_i^2\), có thể chỉ lấy tích của các biến **khác nhau**. Với bậc tối đa \(d\), số hạng tử gồm cả bias là:

\[
N_{\text{interaction-only}}(n,d)
=\sum_{j=0}^{\min(n,d)}\binom nj.
\]

Ví dụ, với \(n=3,d=2\), các hạng tử gồm:

\[
1,\ x_1,x_2,x_3,\ x_1x_2,x_1x_3,x_2x_3.
\]

Tùy chọn này giảm số cột so với đầy đủ đa thức ở cùng bậc, nhưng tương tác vẫn có thể tăng nhanh khi \(n\) lớn. Nó cũng không thể biểu diễn độ cong riêng theo từng biến vì không có bình phương.

### 4.4. Ước lượng tài nguyên trước khi tạo

Trước khi chạy PolynomialFeatures, nên:

1. Tính số hạng tử theo \(n,d\).
2. Ước lượng kích thước ma trận: số hàng × số cột × số byte mỗi giá trị.
3. Dự trù thêm bản sao trong scaling, cross-validation, solver và quá trình tìm siêu tham số.
4. Kiểm tra ma trận có thưa (sparse) hay dày (dense); phép nhân đa thức thường làm dữ liệu thưa trở nên dày hơn.
5. Chỉ sinh những tương tác có lý do hoặc có thể học được từ số mẫu hiện có.

Ví dụ, ma trận 100.000 hàng × 176.850 cột với float64 cần xấp xỉ:

\[
100{,}000\times176{,}850\times8
=141{,}480{,}000{,}000\text{ bytes},
\]

tức khoảng **141,5 GB theo đơn vị thập phân**, chưa kể bản sao và overhead. Đây là ví dụ cho thấy chỉ nhìn số lượng biến gốc là chưa đủ; cần tính cả số hàng và kiểu dữ liệu.

## 5. Giới hạn khi mở rộng số chiều

Đặc trưng đa thức có thể tăng năng lực biểu diễn, nhưng đồng thời làm tăng số tham số cần ước lượng và độ phức tạp của quy trình.

### 5.1. Lời nguyền số chiều và nguy cơ overfitting

Khi số đặc trưng tăng:

- Mô hình có nhiều cách khớp các dao động ngẫu nhiên trong train.
- Cần nhiều dữ liệu hơn để ước lượng quan hệ ổn định.
- Một số vùng của không gian đặc trưng có rất ít quan sát.
- Kết quả validation có thể dao động mạnh giữa các lần chia.
- Chi phí lưu ma trận, huấn luyện và tìm siêu tham số tăng.

Không có một tỷ lệ cố định kiểu “số mẫu phải gấp 10 lần số đặc trưng” đúng cho mọi mô hình. Rủi ro phụ thuộc cấu trúc dữ liệu, mức nhiễu, độ tương quan, regularization, số chiều hiệu dụng và mục tiêu dự báo. Tuy nhiên, khi số cột tăng nhanh mà số mẫu giữ nguyên, cần kiểm soát độ phức tạp nghiêm ngặt hơn.

### 5.2. Đa cộng tuyến giữa các hạng tử

Đặc trưng đa thức thường tương quan mạnh với nhau. Nếu \(x\) chủ yếu nằm trong khoảng dương, \(x\) và \(x^2\) có thể tương quan cao. Khi đó:

- Hệ số ước lượng có thể thay đổi mạnh khi thêm/bớt một vài quan sát.
- Sai số chuẩn của hệ số có thể lớn.
- Dấu của hệ số riêng lẻ có thể khó diễn giải.
- Dự báo trong vùng dữ liệu vẫn có thể ổn định hơn hệ số, nhưng cần kiểm tra.

Đa cộng tuyến không nhất thiết làm dự báo train sai; nó làm việc phân tách đóng góp riêng của từng hạng tử khó hơn và có thể khiến ước lượng kém ổn định.

### 5.3. Scaling và centering

Nếu \(x\) có giá trị từ 0 đến 10.000, thì \(x^3\) có thể lên đến \(10^{12}\). Các cột ở thang đo rất khác nhau khiến tối ưu số học khó khăn và regularization phạt các hệ số không đồng đều theo cách mong muốn.

Một quy trình thường dùng:

1. **Impute** giá trị thiếu bằng quy tắc được fit trên train.
2. **Center/scale đặc trưng gốc** trước khi tạo lũy thừa và tương tác.
3. Tạo đặc trưng đa thức.
4. **Scale các đặc trưng đã mở rộng** nếu thuật toán hoặc regularization nhạy với thang đo.
5. Fit mô hình có regularization.

Chuẩn hóa không loại bỏ mọi đa cộng tuyến và không ngăn overfitting; nó giúp thang đo dễ quản lý hơn và regularization hoạt động hợp lý hơn.

Nếu dùng intercept trong mô hình, thường đặt **include_bias=False** để tránh cột hằng 1 trùng với intercept. Nếu không có intercept, có thể cân nhắc cột bias theo cấu hình thuật toán.

### 5.4. Ngoại lệ bị khuếch đại bởi lũy thừa

Một giá trị đầu vào cực lớn có thể trở nên rất lớn sau khi bình phương hoặc lập phương. Ví dụ \(x=100\) thì \(x^3=1.000.000\); một ngoại lệ đo lường có thể chi phối hàm mất mát và hệ số.

Trước khi mở rộng:

- Kiểm tra đơn vị, miền giá trị và lỗi nhập liệu.
- Xem phân phối và các phân vị cao.
- Xem xét biến đổi log hoặc robust scaling khi phù hợp với miền dữ liệu.
- Không xóa ngoại lệ hợp lệ chỉ vì nó gây khó cho mô hình.
- So sánh độ nhạy của mô hình khi có/không có những quan sát đã xác minh là lỗi.

### 5.5. Ngoại suy có thể nguy hiểm

Đa thức có thể khớp tốt trong phạm vi train nhưng dao động mạnh ngoài phạm vi đó. Một đa thức bậc cao có thể tăng hoặc giảm rất nhanh ở biên, tạo dự đoán không hợp lý như xác suất ngoài [0,1], số lượng âm hoặc điểm vượt giới hạn thực tế.

Không nên coi đường cong khớp đẹp trong khoảng quan sát là bằng chứng dự báo tốt ở xa ngoài khoảng. Với mục tiêu bị chặn, cần mô hình hóa miền đầu ra phù hợp hoặc biến đổi mục tiêu theo cách có căn cứ; với dự báo theo thời gian, cần kiểm tra riêng các giai đoạn tương lai.

### 5.6. Khó diễn giải hệ số

Trong mô hình đa thức, hệ số \(\beta_2\) của \(x^2\) không phải “tác động của x” độc lập. Với:

\[
\hat y=\beta_0+\beta_1x+\beta_2x^2,
\]

tốc độ thay đổi theo \(x\) là:

\[
\frac{d\hat y}{dx}=\beta_1+2\beta_2x.
\]

Do đó tác động biên phụ thuộc mức \(x\). Với nhiều biến, đạo hàm theo \(x_j\) còn phụ thuộc các biến khác nếu có tương tác. Khi báo cáo, nên dùng đồ thị hiệu ứng biên hoặc dự báo theo kịch bản thay vì diễn giải từng hệ số như hiệu ứng cố định.

## 6. Kiểm soát độ phức tạp bằng regularization

Regularization thêm hình phạt vào hàm mục tiêu để hạn chế hệ số quá lớn. Đây là cách thường dùng khi số đặc trưng đa thức tăng nhanh hoặc có tương quan.

### 6.1. Ridge (L2)

Với hồi quy tuyến tính có đặc trưng đã mở rộng \(Z\), Ridge tối ưu:

\[
\min_{\beta_0,\beta}
\left\|y-\beta_0\mathbf 1-Z\beta\right\|_2^2
+\alpha\|\beta\|_2^2.
\]

Intercept \(\beta_0\) thường không bị phạt. \(\alpha\ge0\) điều khiển mức regularization:

- \(\alpha\) nhỏ: gần với hồi quy ít regularization hơn.
- \(\alpha\) lớn: hệ số bị co về 0 mạnh hơn.

Ridge thường hữu ích khi nhiều hạng tử tương quan; nó giảm độ lớn hệ số và có thể làm dự báo ổn định hơn. Ridge thường **không đưa hệ số chính xác về 0**, nên không tự loại bỏ đặc trưng.

### 6.2. Lasso (L1) và Elastic Net

Lasso thêm hình phạt:

\[
\alpha\|\beta\|_1.
\]

Nó có thể đưa một số hệ số về 0, tạo lựa chọn đặc trưng thưa. Nhưng khi các đặc trưng tương quan mạnh, lựa chọn có thể không ổn định giữa các mẫu.

Elastic Net kết hợp L1 và L2, có thể hữu ích khi muốn lựa chọn một phần đặc trưng và đồng thời xử lý nhóm biến tương quan. Việc lựa chọn vẫn cần cross-validation; không nên coi hệ số bị loại là bằng chứng biến không có ý nghĩa nghiệp vụ.

### 6.3. Vì sao scaling quan trọng với regularization?

Nếu một đặc trưng đo bằng nghìn và một đặc trưng đo bằng phần trăm, cùng một thay đổi dự báo có thể đòi hỏi hệ số với độ lớn rất khác. L1/L2 phạt độ lớn hệ số, nên không chuẩn hóa có thể khiến mức phạt phụ thuộc đơn vị đo.

Đặc trưng đa thức càng làm vấn đề rõ hơn vì \(x\), \(x^2\), \(x_1x_2\) có thang đo khác nhau. Fit scaler **trên train trong pipeline**, sau đó áp dụng cùng phép biến đổi cho validation/test.

### 6.4. Regularization không thay thế lựa chọn đặc trưng

Một mô hình với hàng triệu hạng tử vô nghĩa không tự trở nên tốt chỉ vì dùng Ridge/Lasso. Nên:

- Giữ biến gốc có căn cứ.
- Chỉ tạo tương tác có ý nghĩa hoặc có thể kiểm chứng.
- Chọn bậc thấp làm baseline.
- Dùng regularization và CV để đánh giá độ ổn định.
- Xem xét độ nhạy theo nhóm và thời gian.

## 7. Chọn bậc đa thức và số tương tác

Không nên chọn bậc chỉ vì đường cong trên train trông mượt hoặc có \(R^2\) cao. Bậc đa thức là **siêu tham số** cần lựa chọn theo validation/cross-validation.

### 7.1. Bias–variance trade-off

- Bậc quá thấp có thể không mô tả đủ cấu trúc (**underfitting**, bias cao).
- Bậc quá cao có thể bám sát nhiễu và dao động mạnh (**overfitting**, variance cao).
- Bậc trung gian có thể cân bằng khả năng biểu diễn và ổn định.

Đây là nguyên tắc tổng quát; không có quy tắc bậc 2 luôn tốt hơn bậc 1 hoặc bậc 3 luôn overfit.

### 7.2. So sánh trên cùng thiết kế

Một bảng so sánh nên dùng cùng split, cùng metric và cùng dữ liệu:

| Ứng viên | Bậc | Regularization | RMSE train | RMSE validation | Ghi chú |
| --- | ---: | --- | ---: | ---: | --- |
| Linear | 1 | Ridge/L2 | Chờ đo | Chờ đo | Baseline. |
| Polynomial | 2 | Ridge/L2 | Chờ đo | Chờ đo | Thêm độ cong và tương tác cặp. |
| Polynomial | 3 | Ridge/L2 | Chờ đo | Chờ đo | Nhiều hạng tử hơn. |

Không điền số giả định vào cột metric. Chỉ ghi kết quả sau khi thực sự chạy đánh giá trên dữ liệu.

### 7.3. Cross-validation và nested selection

Nếu dữ liệu độc lập và cùng phân phối, K-fold cross-validation có thể ước lượng độ ổn định của lựa chọn. Với dữ liệu theo thời gian, dùng split theo thời gian; với nhiều dòng trên một thực thể, cân nhắc group split. Chọn chiến lược phản ánh cách mô hình được sử dụng.

Nếu thử nhiều bậc và nhiều alpha trên cùng CV rồi báo điểm tốt nhất như ước lượng cuối không thiên lệch, kết quả có thể lạc quan do quá trình lựa chọn. Có thể dùng:

- Một tập test độc lập chỉ đánh giá sau khi chốt mô hình.
- Nested cross-validation khi cần ước lượng quy trình lựa chọn trên dữ liệu hạn chế.
- Một giai đoạn kiểm thử tương lai mới trong bài toán thời gian.

### 7.4. Nguyên tắc phân cấp (hierarchy)

Khi đưa một tương tác bậc cao vào mô hình, thường nên giữ các hạng tử bậc thấp tương ứng. Ví dụ nếu có \(x_1x_2\), giữ \(x_1\) và \(x_2\); nếu có \(x_1^2x_2\), cân nhắc giữ các hạng tử bậc thấp liên quan.

Đây là **hierarchical principle** trong xây dựng mô hình. Nó giúp mô hình dễ diễn giải và giảm tình huống tương tác tồn tại trong khi các hiệu ứng nền bị bỏ qua. Một số bài toán chuyên biệt có thể dùng ràng buộc khác, nhưng cần nêu rõ lý do.

## 8. Quy trình Python với scikit-learn

Ví dụ dưới đây dùng dữ liệu tổng hợp để minh họa việc so sánh hồi quy tuyến tính và hồi quy đa thức bậc 2–3. Quy trình gồm:

1. Chia riêng tập test trước khi lựa chọn mô hình.
2. Đặt imputation, scaling và PolynomialFeatures **bên trong pipeline**.
3. Dùng cross-validation trên train để chọn bậc và alpha.
4. Đánh giá test một lần sau khi lựa chọn.

~~~python
import numpy as np
import pandas as pd

from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV, KFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler


# Dữ liệu tổng hợp: quan hệ có độ cong và tương tác.
rng = np.random.default_rng(42)
n_samples = 500

study_hours = rng.uniform(0, 10, size=n_samples)
practice_tasks = rng.uniform(0, 20, size=n_samples)
attendance_rate = rng.uniform(0, 1, size=n_samples)
noise = rng.normal(0, 2, size=n_samples)

X = pd.DataFrame({
    "study_hours": study_hours,
    "practice_tasks": practice_tasks,
    "attendance_rate": attendance_rate,
})

y = (
    40
    + 2.0 * study_hours
    - 0.4 * practice_tasks
    + 0.25 * study_hours**2
    + 0.12 * study_hours * practice_tasks
    + 5.0 * attendance_rate
    + noise
)

# Giữ test riêng trong toàn bộ quá trình lựa chọn.
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# Pipeline fit mọi phép biến đổi bên trong từng fold.
pipeline = Pipeline([
    ("impute", SimpleImputer(strategy="median")),
    ("scale_input", StandardScaler()),
    ("poly", PolynomialFeatures(include_bias=False)),
    ("scale_poly", StandardScaler()),
    ("ridge", Ridge()),
])

# KFold ngẫu nhiên phù hợp với ví dụ tổng hợp i.i.d.
# Với dữ liệu thời gian/nhóm, phải thay bằng split phù hợp.
cv = KFold(n_splits=5, shuffle=True, random_state=42)

search = GridSearchCV(
    estimator=pipeline,
    param_grid={
        "poly__degree": [1, 2, 3],
        "ridge__alpha": [0.01, 0.1, 1.0, 10.0, 100.0],
    },
    scoring="neg_root_mean_squared_error",
    cv=cv,
    refit=True,
    n_jobs=-1,
)

search.fit(X_train, y_train)
best_model = search.best_estimator_

# Chỉ đánh giá test sau khi đã chốt cấu hình theo CV.
test_prediction = best_model.predict(X_test)
test_rmse = mean_squared_error(y_test, test_prediction) ** 0.5
test_r2 = r2_score(y_test, test_prediction)

feature_names = best_model.named_steps["poly"].get_feature_names_out(
    X_train.columns
)

print("Best parameters:", search.best_params_)
print("Best CV RMSE:", -search.best_score_)
print("Test RMSE:", test_rmse)
print("Test R2:", test_r2)
print("Expanded feature count:", len(feature_names))
print("Feature names:", feature_names)
~~~

### 8.1. Đọc pipeline theo thứ tự

| Bước | Vai trò | Vì sao đặt trong pipeline? |
| --- | --- | --- |
| SimpleImputer | Điền giá trị thiếu theo trung vị train. | Mỗi fold phải học median riêng từ phần train của fold. |
| StandardScaler đầu | Center/scale biến gốc trước khi tạo lũy thừa. | Không dùng mean/std từ validation hoặc test. |
| PolynomialFeatures | Sinh các hạng tử theo bậc được thử. | Bậc là siêu tham số được chọn bằng CV. |
| StandardScaler sau | Đưa các hạng tử về thang đo phù hợp hơn cho Ridge. | Thống kê scale được fit riêng trong mỗi fold. |
| Ridge | Fit hệ số với regularization L2. | Alpha được chọn trong cùng quy trình CV. |

Nếu scale hoặc impute **toàn bộ dữ liệu trước khi chia fold**, thông tin từ validation/test có thể ảnh hưởng phép biến đổi. Dù không dùng nhãn, đây vẫn là một dạng rò rỉ dữ liệu và làm điểm đánh giá lạc quan.

### 8.2. Vì sao degree 1 là baseline?

PolynomialFeatures với degree 1 tạo các đặc trưng bậc một. Do đó GridSearchCV có thể so sánh:

- Degree 1: mô hình tuyến tính cơ sở.
- Degree 2: thêm bình phương và tương tác cặp.
- Degree 3: thêm hạng tử tổng bậc ba.

Tất cả dùng cùng split, cùng metric và cùng họ Ridge. Điều này giúp đánh giá xem phần mở rộng có cải thiện dự báo ngoài mẫu đủ để bù độ phức tạp hay không.

### 8.3. Lựa chọn CV theo dữ liệu

Ví dụ dùng KFold xáo trộn vì dữ liệu tổng hợp được sinh độc lập. Trong thực tế:

- Chuỗi thời gian: dùng TimeSeriesSplit hoặc đánh giá rolling-origin; không shuffle tương lai vào train.
- Nhiều dòng cùng học viên: dùng GroupKFold hoặc GroupShuffleSplit nếu mục tiêu là tổng quát hóa sang học viên mới.
- Dữ liệu có cả thời gian và nhóm: thiết kế split theo đúng tình huống triển khai, có thể cần tự tạo các fold theo nhóm và thời gian.

Chọn sai chiến lược CV có thể làm mô hình có vẻ tốt vì nó đã thấy cùng thực thể hoặc dữ liệu gần tương lai trong train.

### 8.4. Kiểm tra số lượng đặc trưng sau khi fit

~~~python
poly = best_model.named_steps["poly"]
print("Input features:", poly.n_features_in_)
print("Output features:", poly.n_output_features_)
~~~

Số cột sinh ra cần được đối chiếu với công thức tổ hợp. Nếu kết quả bất ngờ, kiểm tra include_bias, interaction_only, số biến đầu vào sau tiền xử lý và bậc đã chọn.

**Lưu ý:** code là ví dụ minh họa, chưa được thực thi trong bài học. Kết quả cụ thể phụ thuộc phiên bản thư viện và môi trường. Khi triển khai, cần khóa phiên bản Python, NumPy, pandas và scikit-learn để tái lập.

## 9. Biến phân loại và tương tác có chọn lọc

PolynomialFeatures được thiết kế cho ma trận đặc trưng số. Không nên chuyển nhãn danh mục thành số nguyên rồi bình phương hoặc nhân trực tiếp như thể các mã có khoảng cách số học.

Ví dụ, mã khóa học A=1, B=2, C=3 không có nghĩa C gấp ba lần A. Nếu đưa các mã đó vào polynomial expansion, mô hình có thể học quan hệ giả từ thứ tự mã.

### 9.1. One-hot encoding trước khi tạo tương tác

Một biến phân loại có thể được one-hot encode thành các cột 0/1. Tuy nhiên:

- Bình phương cột one-hot không tạo thông tin mới vì \(z^2=z\) với \(z\in\{0,1\}\).
- Tích giữa hai mức loại trừ nhau trong cùng một biến thường luôn bằng 0.
- Tích giữa biến số và cột one-hot có thể biểu diễn hệ số dốc khác nhau theo nhóm.
- Nếu có nhiều biến phân loại nhiều mức, số tương tác có thể tăng rất nhanh.

Vì vậy, thường nên tạo **tương tác có chủ đích** giữa biến liên tục và nhóm quan trọng, hoặc dùng ColumnTransformer để xử lý riêng nhánh số và nhánh phân loại. Không áp dụng đa thức mù quáng cho mọi cột.

### 9.2. Tương tác có căn cứ nghiệp vụ

Ví dụ:

- Số giờ tự học × số bài luyện tập.
- Số lần truy cập × số ngày kể từ lần hoạt động cuối.
- Khối lượng bài × loại khóa học.

Các tương tác nên có giả thuyết giải thích được và đủ dữ liệu để ước lượng. Nếu thử hàng trăm tương tác rồi chỉ giữ tương tác có p-value nhỏ, cần tính đến vấn đề nhiều phép thử và lựa chọn theo dữ liệu.

## 10. Khi nào nên dùng phương pháp khác?

Đặc trưng đa thức không phải lựa chọn duy nhất để biểu diễn phi tuyến.

| Phương pháp | Khi hữu ích | Hạn chế/đánh đổi |
| --- | --- | --- |
| **Log/Box-Cox/Yeo-Johnson** | Quan hệ nhân, độ lệch phải hoặc phương sai thay đổi theo mức. | Cần kiểm tra miền giá trị, diễn giải và cách biến đổi mục tiêu. |
| **Splines** | Muốn đường cong mềm, kiểm soát độ linh hoạt theo knot. | Cần chọn số/vị trí knot và điều kiện biên. |
| **Generalized Additive Model (GAM)** | Muốn hiệu ứng phi tuyến riêng cho từng biến nhưng vẫn có thể diễn giải. | Tương tác không tự xuất hiện nếu không thêm thành phần phù hợp. |
| **Decision tree / Random forest** | Quan hệ phi tuyến và tương tác phức tạp, ít cần scaling. | Cần kiểm soát độ sâu, số lá và độ ổn định; diễn giải toàn cục khó hơn. |
| **Gradient boosting** | Dự báo bảng dữ liệu với cấu trúc phi tuyến mạnh. | Cần tuning, kiểm soát overfitting và theo dõi hiệu chuẩn nếu dự báo xác suất. |
| **Kernel methods** | Quan hệ phi tuyến trong không gian ngầm, số mẫu vừa phải. | Có thể tốn bộ nhớ/thời gian; cần scale và chọn kernel/hyperparameter. |
| **Feature selection/domain interactions** | Chỉ có một số quan hệ tương tác được kỳ vọng. | Có nguy cơ bỏ sót tương tác chưa biết; cần xác nhận ngoài mẫu. |

### 10.1. Polynomial hay spline?

Đa thức toàn cục dùng một bộ hệ số cho toàn miền; thay đổi dữ liệu ở một vùng có thể ảnh hưởng đường cong ở vùng khác. Spline chia miền thành các đoạn với hàm cơ sở cục bộ, thường linh hoạt hơn trong việc kiểm soát hình dạng và biên.

Nếu dữ liệu có nhiều điểm ở giữa nhưng ít ở hai đầu, spline hoặc GAM có thể ổn định hơn đa thức bậc cao. Dù vậy, spline cũng cần chọn độ mượt và knot, không tự miễn nhiễm overfitting.

### 10.2. Khi nào không cần mở rộng?

Giữ mô hình tuyến tính đơn giản nếu:

- Quan hệ gần tuyến tính trong miền sử dụng.
- Dữ liệu nhỏ và nhiễu cao.
- Hệ số cần giải thích trực tiếp.
- Bậc cao không cải thiện validation/test một cách ổn định.
- Chi phí vận hành hoặc độ trễ không cho phép ma trận lớn.

Mô hình đơn giản có thể là lựa chọn tốt hơn nếu sai số dự báo tương đương và dễ kiểm soát hơn.

## 11. Chọn đặc trưng trước khi mở rộng

PolynomialFeatures tạo mọi hạng tử theo quy tắc đã chọn. Nó không biết biến nào vô nghĩa, biến nào chỉ là mã định danh hay biến nào có thể xuất hiện sau thời điểm dự báo. Vì vậy, **chất lượng tập đầu vào** quan trọng hơn việc chỉ tăng bậc.

### 11.1. Loại biến không phù hợp

Không nên tự động đưa vào phép mở rộng:

- **ID thuần túy** như learner_id, event_id, order_id. Mã số không biểu diễn khoảng cách hay thứ tự có ý nghĩa.
- **Timestamp thô** được chuyển thành số lớn rồi bình phương/lập phương. Nên tạo đặc trưng thời gian có ý nghĩa như giờ, thứ, mùa vụ hoặc thời gian kể từ mốc.
- **Mã phân loại số nguyên** không có thang đo thứ bậc thực. Cần one-hot encoding hoặc biểu diễn theo cấu trúc phù hợp.
- **Biến gần như hằng** hoặc có quá ít giá trị phân biệt, trừ khi có lý do nghiệp vụ rõ.
- **Biến được tính từ nhãn hoặc tương lai**. Mọi phép biến đổi đa thức của nó đều tiếp tục mang leakage.

### 11.2. Giữ tương tác có ý nghĩa

Nếu có 50 biến, tạo toàn bộ tương tác cặp đã có:

\[
\binom{50}{2}=1.225
\]

hạng tử tương tác, chưa kể bình phương và hạng tử bậc cao. Nếu kiến thức miền cho biết chỉ một số cặp có tương tác hợp lý, tạo đúng những cặp đó có thể giảm số chiều và cải thiện diễn giải.

Tuy nhiên, lựa chọn theo chuyên môn cũng cần được kiểm chứng; giả thuyết nghiệp vụ không thay thế đánh giá ngoài mẫu.

### 11.3. Lựa chọn đặc trưng có giám sát

Có thể dùng:

- Regularization L1/Elastic Net.
- Permutation importance trên validation hoặc test được dùng đúng quy trình.
- Sequential feature selection trong cross-validation.
- Kiểm tra độ ổn định của hệ số qua các fold.
- Kiến thức miền và nguyên tắc phân cấp.

Mọi thao tác chọn đặc trưng có dùng nhãn phải nằm **bên trong từng fold** hoặc chỉ được fit trên train. Nếu chọn đặc trưng bằng toàn bộ dữ liệu rồi mới chia train/test, điểm test có thể lạc quan.

### 11.4. Kiểm tra độ ổn định của hệ số

Đối với mô hình đa thức, không chỉ xem hệ số ở một lần fit. Có thể so sánh:

- Dấu và độ lớn hệ số giữa các fold.
- Hạng tử nào thường được chọn bởi Lasso.
- Dự báo tại các điểm đại diện của miền dữ liệu.
- Độ nhạy khi bỏ một nhóm quan sát hoặc một khoảng thời gian.

Hệ số thay đổi mạnh nhưng dự báo ổn định có thể là dấu hiệu đa cộng tuyến. Nếu cả dự báo cũng thay đổi mạnh, mô hình có thể quá nhạy với mẫu.

## 12. Phân tích sai số sau khi mở rộng

Một mô hình bậc cao có thể giảm RMSE trung bình nhưng vẫn thất bại ở một nhóm hoặc vùng đầu vào cụ thể. Sau khi chọn bậc, cần phân tích **mô hình sai ở đâu và vì sao**.

### 12.1. So sánh train và validation

| Kết quả | Dấu hiệu có thể có | Việc cần xem |
| --- | --- | --- |
| Train tốt, validation kém rõ | Overfitting hoặc split khác phân phối. | Giảm bậc, tăng regularization, kiểm tra drift và leakage. |
| Cả train và validation đều kém | Underfitting, thiếu biến hoặc sai dạng mô hình. | Kiểm tra quan hệ, thêm đặc trưng có căn cứ hoặc thử phương pháp khác. |
| Cả hai tốt nhưng test kém | Test có phân phối khác, hoặc đã lựa chọn quá nhiều theo validation. | Kiểm tra thời gian, nhóm và quy trình chọn mô hình. |
| Điểm trung bình tốt nhưng lỗi nhóm lớn | Mô hình không đồng đều theo phân khúc. | Báo metric theo nhóm, cỡ mẫu và sai số đuôi. |

### 12.2. Xem residual theo từng đặc trưng

Với hồi quy:

\[
e_i=y_i-\hat y_i.
\]

Vẽ residual theo giá trị dự đoán, từng biến gốc, thời gian và nhóm. Một mẫu hình cong còn lại có thể cho thấy mô hình chưa nắm được dạng quan hệ; hình phễu có thể báo hiệu phương sai thay đổi; cụm sai số theo nhóm có thể cho thấy thiếu biến điều kiện.

Không nên chỉ xem \(R^2\). Với dữ liệu có ngoại lệ, RMSE bị ảnh hưởng mạnh; MAE, quantile loss hoặc metric theo mục tiêu nghiệp vụ có thể bổ sung thông tin.

### 12.3. Kiểm tra vùng biên

Đặc trưng đa thức bậc cao dễ tạo dự báo bất thường gần biên và ngoài miền train. Nên:

1. Xác định khoảng giá trị train của mỗi biến.
2. Vẽ dự báo khi thay đổi một biến và giữ các biến khác ở các mức đại diện.
3. Kiểm tra tương tác ở các tổ hợp có dữ liệu thực.
4. Không diễn giải các tổ hợp đầu vào không xuất hiện hoặc không thể xảy ra trong nghiệp vụ.
5. Báo rõ vùng dự báo được hỗ trợ bởi dữ liệu và vùng ngoại suy.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tạo đa thức trước khi chia train/test rồi fit scaler trên toàn bộ | Rò rỉ thông tin thống kê từ test. | Đặt imputer, scaler và expansion trong pipeline. |
| Chọn bậc theo \(R^2\) train | Bậc cao thường tăng độ khớp train dù tổng quát hóa kém. | Dùng validation/CV và test độc lập. |
| Tạo mọi tương tác dù không có căn cứ | Số chiều và nhiễu tăng nhanh. | Chọn biến/tương tác theo mục tiêu và domain. |
| Không scale các hạng tử | Regularization phụ thuộc đơn vị, tối ưu số học khó. | Scale biến gốc và/hoặc đặc trưng mở rộng trong pipeline. |
| Đưa ID hoặc mã category vào phép đa thức | Tạo quan hệ số học giả. | Loại ID, mã hóa phân loại phù hợp. |
| Dùng include_bias cùng intercept mà không cần thiết | Có cột hằng trùng intercept, gây dư thừa. | Thường đặt include_bias=False khi estimator có intercept. |
| Bỏ hạng tử bậc thấp khi giữ tương tác | Diễn giải và cấu trúc mô hình khó ổn định. | Cân nhắc nguyên tắc phân cấp. |
| Dùng Lasso rồi coi hệ số 0 là vô nghĩa | Lựa chọn không ổn định khi các biến tương quan. | Kiểm tra độ ổn định, dùng kiến thức miền và validation. |
| Đọc hệ số đa thức như tác động cố định | Tác động biên thực tế phụ thuộc giá trị các biến khác. | Xem đạo hàm, hiệu ứng biên và dự báo theo kịch bản. |
| Tin dự báo ngoài phạm vi train | Đa thức có thể tăng/giảm rất nhanh ở biên. | Đánh dấu extrapolation và kiểm tra miền hợp lệ. |
| Dùng KFold shuffle cho panel/thời gian | Thông tin cùng thực thể hoặc tương lai lọt vào fold. | Chọn split theo thời gian/nhóm đúng mục tiêu. |

## 14. Checklist trước khi dùng đặc trưng đa thức

**Mô hình hóa**

- [ ] Câu hỏi dự báo và biến mục tiêu đã rõ.
- [ ] Các biến đầu vào có ý nghĩa và có sẵn tại prediction time.
- [ ] Đã có baseline tuyến tính hoặc mô hình đơn giản.
- [ ] Bậc đa thức và loại tương tác có lý do để thử.

**Số chiều và tài nguyên**

- [ ] Đã tính số hạng tử theo số biến và bậc.
- [ ] Đã ước lượng bộ nhớ, thời gian và số bản sao ma trận trong CV.
- [ ] Đã xem xét loại bỏ ID, biến hằng, biến trùng hoặc tương tác không cần thiết.

**Tiền xử lý**

- [ ] Imputation, scaling và lựa chọn đặc trưng nằm trong pipeline.
- [ ] Đã cân nhắc centering/scaling trước và sau expansion.
- [ ] include_bias được chọn phù hợp với intercept của estimator.
- [ ] Biến phân loại được mã hóa đúng, không coi mã nhãn là đại lượng liên tục.

**Đánh giá**

- [ ] Chiến lược CV phản ánh thời gian, nhóm hoặc đối tượng mới cần tổng quát hóa.
- [ ] Bậc và regularization được chọn trên train/validation, không dùng test để tuning.
- [ ] Có phân tích sai số theo nhóm, vùng đầu vào và vùng biên.
- [ ] Đã so với spline/GAM/tree hoặc mô hình đơn giản nếu có căn cứ.
- [ ] Có ghi rõ phiên bản, đặc trưng, số chiều, split và giới hạn sử dụng.

## 15. Bài tập thực hành

### Bài A — Liệt kê hạng tử bậc hai

Với hai biến \(x_1,x_2\), hãy viết tất cả đặc trưng đa thức có tổng bậc không quá 2, gồm cả bias. Có bao nhiêu cột? Nếu không có bias thì còn bao nhiêu?

### Bài B — Tính số chiều

Tính số hạng tử đa thức gồm bias cho:

1. \(n=5,d=2\).
2. \(n=10,d=3\).
3. \(n=20,d=3\).

Nếu bỏ bias, mỗi trường hợp còn bao nhiêu đặc trưng?

### Bài C — Ước lượng bộ nhớ

Một ma trận đa thức có 50.000 hàng và 10.000 cột, mỗi phần tử float64 (8 byte). Ước lượng dung lượng thô theo GB thập phân. Chưa tính bản sao, chỉ số ma trận và overhead, con số đó có đủ để kết luận pipeline sẽ chạy được không?

### Bài D — Chọn tương tác

Một mô hình dự báo thời gian hoàn thành khóa học có 30 biến đầu vào: tuổi, loại khóa, số bài, số lần truy cập, mã học viên, mã lớp và nhiều biến khác. Hãy nêu ít nhất bốn bước trước khi tạo đặc trưng đa thức. Vì sao không nên mở rộng toàn bộ 30 cột một cách tự động?

### Bài E — Đọc mô hình bậc hai

Cho:

\[
\hat y=10+3x-0{,}5x^2.
\]

1. Tính dự báo tại \(x=2\) và \(x=4\).
2. Tính đạo hàm theo \(x\).
3. Tại \(x=2\), tác động biên là bao nhiêu? Tại \(x=4\) thì sao?
4. Vì sao hệ số 3 không thể được diễn giải là mức tăng dự báo cố định khi tăng \(x\) một đơn vị?

### Bài F — Phát hiện leakage

Một nhóm chuẩn hóa toàn bộ dữ liệu rồi mới chia train/test; tiếp đó tạo đa thức và fit Ridge. Hãy chỉ ra phần nào gây leakage và viết lại thứ tự pipeline an toàn hơn.

### Bài G — Chọn mô hình

Kết quả CV:

| Bậc | RMSE train | RMSE CV |
| ---: | ---: | ---: |
| 1 | 8,2 | 8,5 |
| 2 | 5,1 | 6,0 |
| 3 | 2,0 | 9,4 |

Bậc nào nên được ưu tiên để kiểm tra tiếp? Vì sao bậc 3 có thể có RMSE train thấp nhất nhưng CV cao nhất? Kết quả CV đã đủ để công bố chất lượng cuối cùng chưa?

### Bài H — Chọn phương pháp thay thế

Một biến thời gian xử lý có quan hệ phi tuyến nhưng chỉ thay đổi mạnh tại vài vùng, còn các vùng khác gần tuyến tính. Đa thức bậc 6 tạo đường dao động mạnh ở biên. Hãy đề xuất ít nhất hai phương pháp thay thế và nêu một đánh đổi của mỗi phương pháp.

## 16. Gợi ý đáp án và tự đối chiếu

**Bài A.** Các hạng tử gồm:

\[
1,\ x_1,\ x_2,\ x_1^2,\ x_1x_2,\ x_2^2.
\]

Có **6 cột gồm bias**, hoặc **5 cột không có bias**.

**Bài B.**

1. \(\binom{5+2}{2}=\binom72=21\), bỏ bias còn 20.
2. \(\binom{10+3}{3}=\binom{13}{3}=286\), bỏ bias còn 285.
3. \(\binom{20+3}{3}=\binom{23}{3}=1.771\), bỏ bias còn 1.770.

**Bài C.**

\[
50.000\times10.000\times8
=4.000.000.000\text{ bytes}=4\text{ GB}.
\]

Chưa đủ kết luận pipeline chạy được: còn bản sao ở bước biến đổi, CV, solver, dữ liệu trung gian và bộ nhớ khả dụng. Cần xem ma trận dense/sparse và số fold.

**Bài D.** Có thể: (1) xác định grain và prediction time; (2) loại ID thuần và biến không hợp lệ; (3) mã hóa biến phân loại; (4) chọn biến số có ý nghĩa và kiểm tra missing/outlier; (5) xác định tương tác có căn cứ; (6) tính số chiều và bộ nhớ trước khi sinh. Mở rộng mọi cột có thể tạo hạng tử giả từ mã ID/category, số chiều rất lớn và overfit.

**Bài E.**

1. \(x=2:\ \hat y=10+6-2=14\). \(x=4:\ \hat y=10+12-8=14\).
2. \(\frac{d\hat y}{dx}=3-x\).
3. Tại \(x=2\), tác động biên bằng 1; tại \(x=4\), bằng −1.
4. Tác động biên thay đổi theo \(x\); hệ số 3 chỉ là thành phần bậc một trong biểu thức, không phải tác động cố định của toàn mô hình.

**Bài F.** Fit scaler trên toàn bộ dữ liệu đã dùng thống kê từ test. Phải chia test trước, rồi đặt imputer → scaler đầu vào → polynomial expansion → scaler đặc trưng mở rộng → Ridge trong một pipeline. Cross-validation cũng phải fit toàn bộ pipeline riêng trong từng fold.

**Bài G.** Ưu tiên bậc 2 để kiểm tra tiếp vì RMSE CV thấp nhất. Bậc 3 có thể bám nhiễu train, tạo nhiều hạng tử và variance cao. CV là bằng chứng lựa chọn, chưa thay thế đánh giá cuối trên test độc lập hoặc đánh giá tương lai theo mục tiêu sử dụng.

**Bài H.** Có thể dùng **splines/GAM** để tạo đường cong cục bộ và kiểm soát độ mượt; đánh đổi là chọn knot/độ mượt và diễn giải phức tạp hơn. Có thể dùng **tree-based model** để mô tả ngưỡng và tương tác; đánh đổi là đường dự báo có thể không mượt và cần kiểm soát độ sâu. Một mô hình piecewise hoặc biến đổi có căn cứ miền cũng có thể phù hợp.

## 17. Ghi nhớ

- **Đặc trưng đa thức mở rộng không gian biểu diễn** để mô hình tuyến tính theo hệ số học được độ cong và tương tác.
- Với \(n\) biến và bậc tối đa \(d\), số hạng tử gồm bias là \(\binom{n+d}{d}\); số chiều tăng nhanh khi tăng số biến hoặc bậc.
- **Scaling, centering và regularization** giúp kiểm soát thang đo và độ lớn hệ số, nhưng không thay thế việc chọn biến và đánh giá đúng.
- **Bậc đa thức là siêu tham số**; lựa chọn bằng cross-validation phù hợp, giữ test riêng và kiểm tra độ ổn định.
- Không đưa ID, mã category tùy tiện hoặc đặc trưng chứa tương lai vào expansion. Tương tác nên có căn cứ và tuân thủ thời điểm dự báo.
- Bậc cao có thể gây đa cộng tuyến, overfitting, tốn tài nguyên, nhạy với ngoại lệ và ngoại suy không hợp lý.
- **Spline, GAM, cây và boosting** là các lựa chọn thay thế khi đa thức toàn cục không phù hợp.
- Trong module **AI_MACHINE_LEARNING**, xây dựng đặc trưng là một quyết định mô hình hóa cần kiểm chứng: mục tiêu không phải tạo nhiều cột nhất, mà là tạo biểu diễn giúp mô hình học được tín hiệu và khái quát hóa tốt trên dữ liệu mới.
