# Tạo biến tỷ lệ, chênh lệch, tương tác và biến tổng hợp

## Mục tiêu

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Dữ liệu thô thường chưa biểu diễn trực tiếp điều mô hình cần học. Một bảng bán hàng có giá, số lượng và tiền giảm giá; nhưng câu hỏi nghiệp vụ có thể là “mức giảm giá chiếm bao nhiêu phần trăm giá gốc?”, “giá bán lệch bao nhiêu so với giá tham chiếu?” hoặc “mức giảm giá có quan hệ dự đoán khác nhau theo thời gian gắn bó của khách hàng không?”.

**Feature engineering (xây dựng đặc trưng)** biến các trường dữ liệu gốc thành những biến đầu vào có ý nghĩa hơn đối với mục tiêu dự đoán. Bài học tập trung vào bốn nhóm:

- **Biến tỷ lệ (ratio/rate):** so sánh hai đại lượng hoặc chuẩn hóa theo quy mô/phơi nhiễm.
- **Biến chênh lệch (difference/delta):** biểu diễn khoảng cách giữa hai thời điểm, hai mức hoặc giá trị thực tế và tham chiếu.
- **Biến tương tác (interaction):** mô tả việc quan hệ dự đoán của một biến thay đổi theo biến khác.
- **Biến tổng hợp (aggregate):** tóm tắt nhiều quan sát thành đặc trưng ở cấp khách hàng, thiết bị, cửa hàng, nhóm hoặc cửa sổ thời gian.

Các phép biến đổi có thể làm tín hiệu dễ học hơn, nhưng cũng có thể tạo sai số nếu sai đơn vị, mẫu số bằng 0, thời điểm không phù hợp hoặc dữ liệu tương lai bị đưa vào quá khứ. Một đặc trưng có công thức đúng về toán học vẫn có thể **sai về nghiệp vụ**.

Sau bài học, bạn có thể chọn và tính các loại biến trên; xử lý giá trị 0/thiếu; tổng hợp đúng cấp và cửa sổ thời gian; ngăn leakage; đưa phép biến đổi vào pipeline; và kiểm tra giá trị ngoài mẫu.

## 1. Xác định ngữ nghĩa trước khi viết công thức

Trước khi tạo đặc trưng, hãy xác định:

| Câu hỏi | Ví dụ |
|---|---|
| **Đơn vị quan sát (grain) là gì?** | Một hàng là đơn hàng, dòng sản phẩm, khách hàng hay khách hàng tại thời điểm dự đoán? |
| **Đại lượng nào được đo?** | Doanh thu sau giảm giá, giá niêm yết, số lượng hay số lượt truy cập? |
| **Đơn vị đo là gì?** | VND, nghìn VND, sản phẩm, phút, lần? |
| **Mốc thời gian nào được phép dùng?** | Tại lúc chốt đơn, cuối ngày hay trước thời điểm dự đoán? |
| **Biến phục vụ mục tiêu nào?** | Dự đoán hủy đơn, doanh thu kỳ sau, rủi ro thiết bị hay phân nhóm khách hàng? |

Ví dụ, tỷ lệ doanh thu / số lượng có thể là giá bán trung bình mỗi sản phẩm nếu doanh thu và số lượng cùng thuộc một đơn vị quan sát. Nhưng nếu doanh thu là tổng của nhiều đơn, còn số lượng chỉ là số sản phẩm của một dòng, tỷ lệ đó không còn ý nghĩa.

Một định nghĩa đặc trưng nên ghi rõ tên, ý nghĩa nghiệp vụ, tử số, mẫu số, đơn vị, quy tắc với giá trị 0/âm/thiếu, thời điểm tính, nguồn dữ liệu và phiên bản logic.

## 2. Biến tỷ lệ: đưa các đại lượng về cùng thang đo

### 2.1. Tỷ lệ và tốc độ

Một tỷ lệ thường có dạng:

\[
r=\frac{A}{B},\qquad B\ne0.
\]

Ví dụ: giá bán trung bình = doanh thu / số sản phẩm; tỷ lệ giảm giá = tiền giảm / giá trị niêm yết; tỷ lệ chuyển đổi = số chuyển đổi / số lượt đủ điều kiện; tỷ lệ lỗi = số lần lỗi / số lần thử.

Nếu B là lượng **phơi nhiễm** (*exposure*) hoặc cơ hội quan sát, tỷ lệ giúp so sánh nhóm có quy mô khác nhau. Một cửa hàng bán 100 đơn từ 10.000 lượt ghé và một cửa hàng bán 30 đơn từ 1.000 lượt ghé có tổng đơn khác nhau, nhưng tỷ lệ chuyển đổi lần lượt là 1% và 3%.

**Tỷ lệ và tốc độ không luôn giống nhau.** Tốc độ thường có đơn vị như km/giờ hoặc lỗi/triệu yêu cầu; tỷ lệ phần trăm thường không có đơn vị nếu tử và mẫu cùng loại. Cần giữ đơn vị để người đọc hiểu đại lượng.

### 2.2. Chọn mẫu số đúng

Mẫu số phải đại diện đúng cho tập cơ hội tạo ra tử số.

| Mục tiêu | Tử số | Mẫu số phù hợp |
|---|---|---|
| Tỷ lệ chuyển đổi | Số đơn hợp lệ | Lượt truy cập đủ điều kiện |
| Tỷ lệ lỗi | Số yêu cầu lỗi | Tổng yêu cầu đã xử lý |
| Tỷ lệ giảm giá | Tiền giảm | Tổng giá trị trước giảm |
| Tỷ lệ vắng mặt | Số buổi vắng | Số buổi phải tham dự |
| Tỷ lệ sử dụng | Thời gian hoạt động | Thời gian có thể hoạt động |

Không nên dùng số lượng khách hàng làm mẫu số cho số đơn nếu một khách có thể đặt nhiều đơn và câu hỏi là tỷ lệ chuyển đổi theo phiên. Cũng không nên dùng tổng thời gian lịch làm mẫu số cho uptime nếu thiết bị có những khoảng bảo trì đã lên lịch.

### 2.3. Mẫu số bằng 0 và dữ liệu thiếu

Khi \(B=0\), tỷ lệ \(A/B\) **không xác định**. Không nên tự động thay bằng 0:

- \(0/0\) không có nghĩa tỷ lệ bằng 0; không có cơ hội quan sát.
- \(5/0\) không phải tỷ lệ vô hạn có ý nghĩa để đưa thẳng vào mô hình.
- Mẫu số thiếu khác với mẫu số thực sự bằng 0.

Các cách xử lý phụ thuộc nghiệp vụ:

1. Gán NaN/giá trị thiếu và thêm cờ denominator_is_zero nếu trạng thái không có cơ hội quan sát có ý nghĩa riêng.
2. Giữ tử số và mẫu số riêng để mô hình hoặc bước sau xử lý theo chính sách.
3. Dùng mẫu số hiệu chỉnh (*smoothing*) nếu có cơ sở thống kê, ví dụ tỷ lệ Beta-Binomial:

\[
\widehat p=\frac{k+\alpha}{n+\alpha+\beta},
\]

trong đó k là số thành công, n là số cơ hội, \(\alpha,\beta>0\) là tham số prior. Không thêm một hằng số rất nhỏ vào mọi mẫu số chỉ để tránh lỗi chia 0 rồi coi kết quả là tỷ lệ thực.

Nếu mẫu số là số cơ hội nhỏ, tỷ lệ thô có phương sai cao. Ví dụ 1/1 = 100% nhưng chưa đủ bằng chứng rằng tỷ lệ nền là 100%. Có thể giữ thêm số đếm tử/mẫu, dùng smoothing có kiểm soát hoặc mô hình xác suất phù hợp.

### 2.4. Tỷ lệ của tổng khác trung bình các tỷ lệ

Giả sử hai cửa hàng:

| Cửa hàng | Đơn thành công | Lượt truy cập | Tỷ lệ |
|---|---:|---:|---:|
| A | 1 | 2 | 50% |
| B | 30 | 100 | 30% |

Trung bình không trọng số của hai tỷ lệ là 40%. Tỷ lệ gộp là:

\[
\frac{1+30}{2+100}=\frac{31}{102}\approx30{,}39\%.
\]

Trung bình tỷ lệ theo nhóm coi mỗi cửa hàng có trọng số ngang nhau; tỷ lệ gộp coi mỗi lượt truy cập có trọng số ngang nhau. Hãy quyết định cần mean_store_conversion_rate hay overall_conversion_rate.

### 2.5. Tỷ lệ có thể làm mất thông tin về quy mô

Hai nhóm có thể cùng tỷ lệ 10% nhưng một nhóm có 1/10 sự kiện, nhóm kia có 1.000/10.000. Mức bất định rất khác nhau. Khi phù hợp, giữ cả tỷ lệ success_rate, số thành công success_count và số cơ hội exposure_count. Không nên chỉ giữ tỷ lệ rồi bỏ mẫu số.

## 3. Biến chênh lệch: đo khoảng cách giữa hai đại lượng

### 3.1. Chênh lệch tuyệt đối

Với hai giá trị cùng đơn vị:

\[
\Delta=X_{\text{current}}-X_{\text{reference}}.
\]

Ví dụ: doanh thu tháng này trừ tháng trước; nhiệt độ thực tế trừ mục tiêu; thời gian giao thực tế trừ thời gian cam kết; điểm sau đào tạo trừ điểm trước đào tạo.

Chênh lệch giữ nguyên đơn vị của đại lượng gốc. \(\Delta=+20\) VND và \(\Delta=-20\) VND có hướng khác nhau; không nên lấy trị tuyệt đối nếu hướng tăng/giảm mang ý nghĩa nghiệp vụ.

### 3.2. Chênh lệch tương đối và phần trăm thay đổi

Khi muốn chuẩn hóa chênh lệch theo mức tham chiếu:

\[
\Delta_{\mathrm{rel}}=
\frac{X_{\mathrm{current}}-X_{\mathrm{reference}}}
{X_{\mathrm{reference}}},
\qquad X_{\mathrm{reference}}\ne0.
\]

Phần trăm thay đổi là \(100\Delta_{\mathrm{rel}}\%\). Ví dụ doanh thu tăng từ 100 triệu lên 120 triệu:

\[
\Delta=20\text{ triệu},\qquad
\Delta_{\mathrm{rel}}=\frac{120-100}{100}=20\%.
\]

Nếu doanh thu giảm từ 100 xuống 80 triệu, chênh lệch tương đối là -20%. Khi giá trị tham chiếu bằng 0 hoặc âm, tỷ lệ phần trăm thay đổi có thể không xác định hoặc khó diễn giải; cần định nghĩa riêng thay vì áp dụng máy móc.

### 3.3. Tỷ số và log-ratio

Với hai giá trị dương, có thể dùng:

\[
q=\frac{X_{\mathrm{current}}}{X_{\mathrm{reference}}},
\qquad
\ell=\log\left(\frac{X_{\mathrm{current}}}{X_{\mathrm{reference}}}\right).
\]

Log-ratio có tính đối xứng theo hướng thay đổi: tăng gấp đôi cho \(\log 2\), giảm còn một nửa cho \(-\log 2\). Nó hữu ích khi biến thiên mang tính nhân hoặc dữ liệu lệch phải. Chỉ dùng khi hai đại lượng dương và có cùng đơn vị; xử lý số 0 cần quy tắc được giải thích, không thêm hằng số tùy ý.

### 3.4. Chênh lệch theo thời gian cần căn chỉnh đúng

Khi tạo revenue_delta_30d, cần định nghĩa rõ khoảng 30 ngày là \([t-30d,t)\) hay tháng lịch; mốc t có bao gồm sự kiện đúng thời điểm đó không; dữ liệu đến muộn có được cập nhật lại không; và các kỳ có cùng số ngày/mùa vụ không.

Nếu so tháng 2 với tháng 1, số ngày khác nhau có thể làm tổng doanh thu khác nhau dù tốc độ bán không đổi. Khi câu hỏi là tốc độ, có thể cần chuẩn hóa theo số ngày hoặc số cơ hội; khi câu hỏi là tổng doanh thu kỳ, giữ tổng là đúng mục tiêu.

**Không so sánh sai đơn vị thời gian.** Chênh lệch giữa một giá trị tích lũy từ đầu năm và giá trị của riêng tháng không có ý nghĩa như chênh lệch tháng-tháng.

## 4. Biến tương tác: một đặc trưng thay đổi ý nghĩa theo đặc trưng khác

### 4.1. Tương tác trong mô hình tuyến tính

Giả sử kết quả Y phụ thuộc X và Z:

\[
Y=\beta_0+\beta_1X+\beta_2Z+\beta_3(XZ)+\epsilon.
\]

Nếu không có thành phần tương tác, mô hình giả định tác động biên của X không đổi theo Z (trong dạng tuyến tính này). Với \(XZ\):

\[
\frac{\partial E[Y\mid X,Z]}{\partial X}
=\beta_1+\beta_3Z.
\]

Tác động liên hệ của X thay đổi theo mức Z. Hệ số \(\beta_3\) dương cho biết độ dốc theo X tăng khi Z tăng; dấu này phải được diễn giải trong bối cảnh mã hóa, đơn vị và các thành phần khác.

Ví dụ, mức giảm giá có thể liên hệ với số lượng bán khác nhau giữa khách mới và khách thân thiết. Đặc trưng discount_rate × is_loyal_customer cho phép mô hình tuyến tính biểu diễn khác biệt độ dốc đó.

### 4.2. Tương tác số–số và số–phân loại

| Loại tương tác | Ví dụ đặc trưng | Ý nghĩa |
|---|---|---|
| Số × số | temperature × humidity | Ảnh hưởng của nhiệt độ thay đổi theo độ ẩm |
| Số × nhị phân | discount_rate × is_member | Độ dốc theo giảm giá khác giữa thành viên và không thành viên |
| Số × phân loại nhiều mức | price × region_one_hot | Quan hệ giá–nhu cầu khác nhau theo vùng |
| Nhị phân × nhị phân | is_weekend × is_campaign | Tình huống cuối tuần đồng thời có chiến dịch |
| Nhóm × nhóm | product_category × customer_segment | Tổ hợp loại sản phẩm và phân khúc |

Với biến phân loại nhiều mức, thường mã hóa thành one-hot hoặc cách biểu diễn phù hợp rồi tạo tương tác. Cần chọn **mức tham chiếu** rõ ràng để diễn giải hệ số.

### 4.3. Tâm hóa biến trước khi tạo tích

Nếu X và Z có trung bình xa 0, các biến \(X\), \(Z\), \(XZ\) có thể tương quan mạnh về mặt số học. Có thể tâm hóa:

\[
X_c=X-\bar X_{\mathrm{train}},\qquad
Z_c=Z-\bar Z_{\mathrm{train}},
\qquad XZ_{\mathrm{centered}}=X_cZ_c.
\]

Tâm hóa thường làm hệ số chính dễ diễn giải hơn tại mức trung bình của biến còn lại và có thể giảm một phần đa cộng tuyến không cần thiết giữa thành phần chính và tích. Nó **không thay đổi việc có hay không có tương tác**, và không loại bỏ mọi đa cộng tuyến.

Các trung bình dùng để tâm hóa phải được tính **chỉ trên tập train** trong từng fold, rồi áp dụng cho validation/test. Nếu tính trên toàn bộ dữ liệu trước chia tập, quy trình đã dùng thông tin từ tập đánh giá.

### 4.4. Nguyên tắc phân cấp

Khi đưa \(XZ\) vào mô hình tuyến tính, thường nên giữ cả X và Z (nguyên tắc phân cấp) trừ khi có lý do đặc biệt. Nếu bỏ hai thành phần chính, mô hình có thể phụ thuộc vào điểm gốc mã hóa và hệ số tương tác khó diễn giải. Với mô hình phi tuyến hoặc regularization, cách chọn tương tác có thể khác, nhưng vẫn cần kiểm tra ý nghĩa và độ ổn định.

**Không sinh mọi tích một cách mù quáng.** Nếu có 100 biến, số cặp có thể lên tới 4.950; số tương tác lớn dễ gây overfitting, tăng chi phí và làm khó giải thích. Hãy dựa trên cơ chế nghiệp vụ, kiểm định trong cross-validation và regularization phù hợp.

### 4.5. Tương tác không đồng nghĩa nhân quả

Một mô hình dự đoán có tương tác giữa X và Z chỉ nói rằng **quan hệ dự đoán** giữa X và Y khác nhau theo Z trong mô hình. Nó không tự chứng minh rằng can thiệp X tạo hiệu ứng khác nhau theo Z. Muốn diễn giải là hiệu ứng nhân quả dị biệt, cần thiết kế và giả định nhân quả phù hợp, bao gồm xử lý confounding và chọn mẫu.

## 5. Biến tổng hợp: tóm tắt lịch sử và nhóm

### 5.1. Các phép tổng hợp cơ bản

Với một nhóm quan sát G, có thể tạo:

| Phép tổng hợp | Đặc trưng ví dụ | Câu hỏi trả lời |
|---|---|---|
| Count | order_count_90d | Có bao nhiêu đơn trong 90 ngày? |
| Sum | revenue_sum_30d | Tổng doanh thu trong cửa sổ? |
| Mean | avg_basket_value | Giá trị trung bình mỗi đơn? |
| Median | median_delivery_time | Thời gian điển hình, ít nhạy ngoại lệ? |
| Min / Max | max_delay_30d | Cực trị trong giai đoạn? |
| Standard deviation | spend_std_90d | Mức biến động giữa các lần? |
| Quantile | p90_latency_7d | Ngưỡng 90% của độ trễ? |
| Nunique | distinct_product_count | Có bao nhiêu loại sản phẩm khác nhau? |
| First / Last | first_purchase_at, last_purchase_at | Lần đầu/cuối quan sát được khi nào? |

Một biến tổng hợp chỉ có ý nghĩa khi **nhóm và cửa sổ** được định nghĩa. avg_order_value_all_time khác avg_order_value_30d; order_count theo khách hàng khác theo thiết bị hoặc theo cửa hàng.

### 5.2. Tạo đặc trưng ở cấp thực thể và thời điểm

Trong dự đoán theo thời điểm, đơn vị mẫu thường là:

\[
\text{sample key}=(\text{entity\_id},\text{prediction\_time}).
\]

Với khách hàng C01 tại ngày 01/03, chỉ được tổng hợp các sự kiện **đã xảy ra và khả dụng trước thời điểm dự đoán**. Một số đặc trưng: số đơn trong \([t-30d,t)\), tổng doanh thu trong \([t-90d,t)\), số ngày từ lần đặt gần nhất tới t, giá trị đơn trung bình 90 ngày và số nhóm sản phẩm khác nhau.

Nếu một khách có 20 đơn trong 90 ngày, mỗi đơn là một hàng; sau tổng hợp sẽ thành một hàng cho **khách–thời điểm**. Với khách không có lịch sử, số đơn và tổng doanh thu có thể bằng 0; thời gian từ lần mua gần nhất không xác định và nên để thiếu kèm cờ has_prior_order=0.

### 5.3. Cửa sổ thời gian và ranh giới

Một quy tắc rõ ràng thường dùng khoảng nửa mở:

\[
[t-W,t)=\{e:t-W\le e.\text{event\_time}<t\}.
\]

Sự kiện đúng thời điểm t không được dùng nếu dự đoán được thực hiện **trước khi sự kiện đó khả dụng**. Nếu hệ thống ghi timestamp theo thời gian xử lý thay vì thời gian sự kiện, cần phân biệt:

- event_time: sự kiện thực tế xảy ra.
- available_at / ingested_at: dữ liệu được hệ thống biết và có thể sử dụng.

Đặc trưng chỉ hợp lệ tại t khi cả sự kiện và thông tin cần dùng đã khả dụng theo quy tắc nghiệp vụ. Một giao dịch xảy ra trước t nhưng được đồng bộ sau t không thể tự động được xem là thông tin đã biết ở t.

### 5.4. Rolling và expanding aggregates

- **Rolling window:** tổng hợp trong cửa sổ trượt, ví dụ 7/30/90 ngày gần nhất.
- **Expanding window:** tổng hợp toàn bộ lịch sử từ đầu đến thời điểm hiện tại.
- **Cumulative:** tổng tích lũy theo thực thể hoặc chuỗi thời gian.
- **Lag features:** lấy giá trị ở kỳ trước, ví dụ doanh thu ngày \(t-1\), \(t-7\).

Khi dùng rolling, cần sắp xếp đúng theo thực thể và thời gian, kiểm tra việc cửa sổ có bao gồm dòng hiện tại không. Nếu dự đoán trước khi sự kiện hiện tại xảy ra, phải dịch cửa sổ (shift) hoặc lọc nhỏ hơn prediction_time để không dùng chính kết quả đang cần dự đoán.

### 5.5. Tỷ lệ tổng hợp: cộng tử và mẫu trước

Với tỷ lệ chuyển đổi lịch sử, nên tính:

\[
\text{conversion\_rate}_{30d}
=\frac{\sum_{e\in W_{30d}}\text{conversions}_e}
{\sum_{e\in W_{30d}}\text{eligible\_visits}_e},
\]

thay vì mặc định lấy trung bình các tỷ lệ từng ngày. Nếu mỗi ngày có lượng truy cập khác nhau, hai cách cho kết quả khác nhau. Cần giữ thêm tử số/mẫu số để phản ánh quy mô và có thể smoothing khi mẫu nhỏ.

## 6. Tránh leakage khi tạo đặc trưng tổng hợp

### 6.1. Target leakage

**Target leakage** xảy ra khi đặc trưng chứa trực tiếp hoặc gián tiếp thông tin về nhãn mà tại thời điểm dự đoán mô hình chưa thể biết.

Ví dụ dự đoán khách có hủy đơn hay không tại thời điểm đặt: thời điểm hủy hoặc tiền hoàn phát sinh sau khi đặt là thông tin tương lai; tỷ lệ hủy toàn thời gian nếu tính cả các đơn sau thời điểm dự đoán sẽ rò rỉ; tỷ lệ hủy nhóm nếu chứa nhãn của chính dòng hoặc nhãn test cũng có thể rò rỉ.

Đặc trưng lịch sử phải dùng **chỉ những sự kiện và nhãn đã khả dụng trước mốc dự đoán**.

### 6.2. Leakage khi tổng hợp theo nhóm

Nếu tính tỷ lệ hoàn tiền theo khách từ toàn bộ dữ liệu rồi chia train/test, một hàng test có thể góp nhãn của chính nó vào đặc trưng. Nếu khách có giao dịch trong train và test, thống kê còn có thể mang thông tin từ nhãn test vào train.

Các cách kiểm soát:

1. Tạo thống kê từ **lịch sử có trước mốc dự đoán**.
2. Với thống kê dựa trên nhãn, tính trong **train fold** và dùng mapping đó cho validation fold.
3. Dùng **out-of-fold encoding** cho các mẫu train để mỗi mẫu không tự đóng góp nhãn của mình vào đặc trưng.
4. Với dữ liệu thời gian, dùng cách chia theo thời gian; không để tương lai đóng góp vào thống kê quá khứ.
5. Khi không có lịch sử cho một nhóm, dùng fallback rõ ràng (global prior, missing flag hoặc giá trị mặc định được học trong train).

### 6.3. Dữ liệu đến muộn và point-in-time correctness

Trong kho dữ liệu, một bản ghi có thể có event_time=10:00 nhưng chỉ đến hệ thống lúc available_at=14:00. Nếu dự đoán tại 11:00, không thể dùng bản ghi ấy dù sự kiện ngoài đời đã xảy ra lúc 10:00. **Point-in-time correctness** yêu cầu mọi đặc trưng được tạo từ đúng phiên bản thông tin mà hệ thống có thể biết tại thời điểm đó.

Một phép join lịch sử cần điều kiện thời gian, không chỉ điều kiện entity_id:

```sql
SELECT s.entity_id, s.prediction_time, e.event_time, e.amount
FROM prediction_snapshots AS s
LEFT JOIN events AS e
  ON e.entity_id = s.entity_id
 AND e.event_time < s.prediction_time
 AND e.available_at < s.prediction_time;
```

Đây là truy vấn minh họa; hệ thống thực tế cần chọn đúng phiên bản, múi giờ, quy tắc xóa/sửa và cách xử lý sự kiện đến muộn. Nếu có nhiều bản cập nhật cho cùng sự kiện, phải dùng phiên bản có hiệu lực và khả dụng tại thời điểm dự đoán.

## 7. Ví dụ xuyên suốt: dữ liệu đơn hàng

Giả sử mỗi hàng là một đơn hàng đã được xác nhận. Các trường gồm mã đơn, mã khách, thời điểm đơn, doanh thu sau giảm giá (VND), số sản phẩm, giá niêm yết mỗi sản phẩm (VND/sản phẩm), tổng tiền giảm (VND), số phiên, số lần nhấp và thời gian gắn bó tại lúc đơn (tháng).

### 7.1. Tính tay một vài đặc trưng

Với một đơn có giá niêm yết mỗi sản phẩm 120.000 VND, số lượng 2, tiền giảm 40.000 VND, doanh thu sau giảm 200.000 VND, 5 phiên và 2 lượt nhấp; khách đã gắn bó 12 tháng:

\[
\begin{aligned}
\text{gross\_value}&=120.000\times2=240.000\text{ VND},\\
\text{discount\_rate}&=40.000/240.000\approx16{,}67\%,\\
\text{unit\_net\_price}&=200.000/2=100.000\text{ VND/sản phẩm},\\
\text{price\_gap}&=100.000-120.000=-20.000\text{ VND/sản phẩm},\\
\text{click\_rate}&=2/5=40\%,\\
\text{interaction}&=16{,}67\%\times12=2{,}0\text{ (đơn vị tỷ lệ × tháng)}.
\end{aligned}
\]

Đặc trưng tương tác cuối cùng chỉ là một tích để mô hình kiểm tra quan hệ khác nhau theo tenure; không có nghĩa “2 tháng” hay một đại lượng nghiệp vụ độc lập.

### 7.2. Ví dụ tổng hợp lịch sử

Giả sử khách C01 có hai đơn trước ngày dự đoán 01/02:

| Đơn | Ngày | Doanh thu | Số lượng | Phiên | Nhấp |
|---|---|---:|---:|---:|---:|
| O01 | 05/01 | 200.000 | 2 | 5 | 2 |
| O02 | 20/01 | 300.000 | 3 | 4 | 1 |

Tại 01/02, nếu cả hai đơn đã khả dụng: số đơn = 2; tổng doanh thu = 500.000 VND; tổng số lượng = 5; giá trị đơn trung bình = 250.000 VND/đơn; tỷ lệ nhấp gộp = (2+1)/(5+4) = 33,33%; số ngày từ đơn gần nhất = 12.

Nếu lấy trung bình hai tỷ lệ từng đơn: \((2/5+1/4)/2=32,5\%\), khác với tỷ lệ gộp 33,33%. Tỷ lệ gộp coi mỗi phiên là một cơ hội; trung bình theo đơn coi mỗi đơn có trọng số ngang nhau.

## 8. Cài đặt Python: tạo tỷ lệ, chênh lệch, tương tác và tổng hợp point-in-time

Đoạn mã dùng pandas và numpy. Dữ liệu giả lập, mỗi hàng trong bảng events là **một đơn hàng duy nhất**, event_time là thời điểm xác nhận và available_at là lúc thông tin sẵn sàng cho hệ thống.

```python
import numpy as np
import pandas as pd

events = pd.DataFrame([
    {
        "order_id": "O01", "customer_id": "C01",
        "event_time": "2026-01-05 10:00:00",
        "available_at": "2026-01-05 10:02:00",
        "revenue": 200_000, "quantity": 2,
        "list_unit_price": 120_000, "discount_amount": 40_000,
        "sessions": 5, "clicks": 2, "tenure_months": 12,
    },
    {
        "order_id": "O02", "customer_id": "C01",
        "event_time": "2026-01-20 09:00:00",
        "available_at": "2026-01-20 09:01:00",
        "revenue": 300_000, "quantity": 3,
        "list_unit_price": 110_000, "discount_amount": 30_000,
        "sessions": 4, "clicks": 1, "tenure_months": 12,
    },
    {
        "order_id": "O03", "customer_id": "C01",
        "event_time": "2026-02-03 12:00:00",
        "available_at": "2026-02-03 12:03:00",
        "revenue": 100_000, "quantity": 1,
        "list_unit_price": 100_000, "discount_amount": 0,
        "sessions": 2, "clicks": 1, "tenure_months": 13,
    },
    {
        "order_id": "O04", "customer_id": "C02",
        "event_time": "2026-01-10 14:00:00",
        "available_at": "2026-01-10 14:01:00",
        "revenue": 150_000, "quantity": 1,
        "list_unit_price": 180_000, "discount_amount": 30_000,
        "sessions": 3, "clicks": 1, "tenure_months": 3,
    },
])

events["event_time"] = pd.to_datetime(events["event_time"], utc=True)
events["available_at"] = pd.to_datetime(events["available_at"], utc=True)
assert events["order_id"].is_unique

events["gross_value"] = events["list_unit_price"] * events["quantity"]
events["discount_rate"] = np.divide(
    events["discount_amount"].to_numpy(dtype=float),
    events["gross_value"].to_numpy(dtype=float),
    out=np.full(len(events), np.nan),
    where=events["gross_value"].to_numpy() > 0,
)
events["unit_net_price"] = np.divide(
    events["revenue"].to_numpy(dtype=float),
    events["quantity"].to_numpy(dtype=float),
    out=np.full(len(events), np.nan),
    where=events["quantity"].to_numpy(dtype=float) > 0,
)
events["click_rate"] = np.divide(
    events["clicks"].to_numpy(dtype=float),
    events["sessions"].to_numpy(dtype=float),
    out=np.full(len(events), np.nan),
    where=events["sessions"].to_numpy(dtype=float) > 0,
)
events["price_gap"] = events["unit_net_price"] - events["list_unit_price"]
events["relative_price_gap"] = np.divide(
    events["price_gap"].to_numpy(dtype=float),
    events["list_unit_price"].to_numpy(dtype=float),
    out=np.full(len(events), np.nan),
    where=events["list_unit_price"].to_numpy(dtype=float) != 0,
)
events["discount_x_tenure"] = (
    events["discount_rate"] * events["tenure_months"]
)

snapshots = pd.DataFrame([
    {"customer_id": "C01", "prediction_time": "2026-02-01 00:00:00"},
    {"customer_id": "C02", "prediction_time": "2026-02-01 00:00:00"},
    {"customer_id": "C03", "prediction_time": "2026-02-01 00:00:00"},
])
snapshots["prediction_time"] = pd.to_datetime(
    snapshots["prediction_time"], utc=True
)


def make_history_features(events, snapshots):
    rows = []
    for snapshot in snapshots.itertuples(index=False):
        customer_id = snapshot.customer_id
        cutoff = snapshot.prediction_time
        history = events[
            (events["customer_id"] == customer_id)
            & (events["event_time"] < cutoff)
            & (events["available_at"] < cutoff)
        ].copy()

        order_count = history["order_id"].nunique()
        revenue_sum = history["revenue"].sum()
        quantity_sum = history["quantity"].sum()
        sessions_sum = history["sessions"].sum()
        clicks_sum = history["clicks"].sum()

        if history.empty:
            recency_days = np.nan
            avg_order_value = np.nan
            avg_discount_rate = np.nan
        else:
            last_order = history["event_time"].max()
            recency_days = (cutoff - last_order).total_seconds() / 86400
            avg_order_value = revenue_sum / order_count
            avg_discount_rate = history["discount_rate"].mean()

        click_rate = clicks_sum / sessions_sum if sessions_sum > 0 else np.nan
        rows.append({
            "customer_id": customer_id,
            "prediction_time": cutoff,
            "has_prior_order": int(order_count > 0),
            "order_count": order_count,
            "revenue_sum": revenue_sum,
            "quantity_sum": quantity_sum,
            "avg_order_value": avg_order_value,
            "avg_discount_rate": avg_discount_rate,
            "click_rate_weighted": click_rate,
            "days_since_last_order": recency_days,
        })
    return pd.DataFrame(rows)


history_features = make_history_features(events, snapshots)
c01 = history_features.loc[
    history_features["customer_id"] == "C01"
].iloc[0]
assert c01["order_count"] == 2
assert c01["revenue_sum"] == 500_000
assert c01["quantity_sum"] == 5
assert c01["avg_order_value"] == 250_000
assert np.isclose(c01["click_rate_weighted"], 3 / 9)
assert np.isclose(c01["days_since_last_order"], 12)

c02 = history_features.loc[
    history_features["customer_id"] == "C02"
].iloc[0]
c03 = history_features.loc[
    history_features["customer_id"] == "C03"
].iloc[0]
assert c02["order_count"] == 1
assert c03["order_count"] == 0
assert c03["has_prior_order"] == 0
assert pd.isna(c03["days_since_last_order"])

# O03 xảy ra sau cutoff của C01, không được đưa vào lịch sử.
assert c01["revenue_sum"] == 500_000
print(events[[
    "order_id", "discount_rate", "unit_net_price",
    "price_gap", "click_rate", "discount_x_tenure"
]])
print(history_features)
```

### 8.1. Vì sao giữ giá trị thiếu cho một số đặc trưng?

Với C03 chưa có đơn, order_count=0, revenue_sum=0, quantity_sum=0 có ý nghĩa vì không có giao dịch lịch sử. avg_order_value và days_since_last_order không xác định. Có thể thêm has_prior_order=0 và dùng imputer trong pipeline. Không nên biến mọi trường hợp không xác định thành 0 vì số 0 có thể mang ý nghĩa khác, ví dụ vừa mua hôm nay có recency 0 ngày.

### 8.2. Mở rộng sang cửa sổ 30/90 ngày

Trong hàm make_history_features, thay lịch sử toàn bộ bằng điều kiện:

```python
window_start = cutoff - pd.Timedelta(days=30)
history_30d = history[
    history["event_time"] >= window_start
]
```

Vẫn cần điều kiện event_time < cutoff và available_at < cutoff trước đó. Đối với 90 ngày, thay 30 bằng 90. Tạo các cột có tên rõ như order_count_30d và revenue_sum_90d.

## 9. Đưa feature engineering vào pipeline huấn luyện

### 9.1. Fit thống kê chỉ trên train

Các phép biến đổi dùng tham số học từ dữ liệu như trung bình/độ lệch chuẩn, median điền giá trị thiếu, ngưỡng clipping, danh sách category, cách mã hóa và chọn đặc trưng theo nhãn phải được **fit chỉ trên train**. Sau đó cùng phép biến đổi đã fit được áp dụng lên validation/test.

Nếu tính mean/std hoặc chọn biến trên toàn bộ dữ liệu trước khi chia, ta đã đưa thông tin tập đánh giá vào quy trình. Với đặc trưng tỷ lệ/chênh lệch có công thức nghiệp vụ cố định, phép tính có thể được tạo trước nếu đầu vào sẵn có tại thời điểm dự đoán. Các tham số học như ngưỡng clipping, prior smoothing hoặc trung bình tâm hóa vẫn phải fit trong fold.

### 9.2. Ví dụ pipeline scikit-learn

Đoạn mã sau minh họa xử lý đầu vào sau khi đã tạo đặc trưng theo thời điểm. Pipeline đảm bảo imputer và scaler được fit riêng trên mỗi tập train của cross-validation:

```python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.model_selection import cross_validate, StratifiedKFold

numeric_features = [
    "discount_rate", "unit_net_price", "price_gap",
    "discount_x_tenure", "order_count", "revenue_sum",
    "days_since_last_order",
]
categorical_features = ["region"]
numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
    ("scaler", StandardScaler()),
])
categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])
preprocess = ColumnTransformer([
    ("num", numeric_pipeline, numeric_features),
    ("cat", categorical_pipeline, categorical_features),
])
model = Pipeline([
    ("preprocess", preprocess),
    ("classifier", LogisticRegression(max_iter=1000)),
])

# X phải được tạo point-in-time trước; y cùng grain với từng hàng X.
# Chọn cv theo thực thể hoặc thời gian nếu tình huống triển khai yêu cầu.
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
scores = cross_validate(
    model, X, y, cv=cv,
    scoring=("roc_auc", "f1"),
    return_train_score=False,
)
print("ROC-AUC:", scores["test_roc_auc"].mean())
print("F1:", scores["test_f1"].mean())
```

Ví dụ này giả định X, y đã tồn tại, có đủ mẫu ở mỗi lớp và cách chia fold phù hợp. Với dữ liệu theo khách hàng, thiết bị, cửa hàng hoặc thời gian, **không mặc định dùng StratifiedKFold ngẫu nhiên**: có thể cần GroupKFold, StratifiedGroupKFold hoặc chia theo thời gian.

Pipeline không tự ngăn leakage do **tạo aggregate bằng toàn bộ lịch sử tương lai** trước đó. Những đặc trưng phụ thuộc thời gian phải được tạo đúng point-in-time trước khi đưa vào pipeline.

## 10. Kiểm tra chất lượng đặc trưng mới

Với mỗi đặc trưng, kiểm tra đơn vị, miền giá trị, dấu của chênh lệch, thang đo của tương tác, grain/cửa sổ của aggregate và cách xử lý mẫu số 0/thiếu.

Các bất biến có thể kiểm tra:

\[
\text{gross\_value}=\text{list\_unit\_price}\times\text{quantity},
\]

\[
\text{discount\_rate}\in[0,1]
\quad\text{nếu tiền giảm không âm và không vượt giá trị gốc}.
\]

Nếu discount rate ngoài [0,1], có thể là dữ liệu sai, hoàn tiền/điều chỉnh đặc biệt hoặc định nghĩa tiền giảm khác; không tự động clip mà không điều tra.

| Trường hợp biên | Kỳ vọng cần xác định |
|---|---|
| Số lượng bằng 0 | Giá mỗi sản phẩm là thiếu/không xác định; không chia 0 |
| Giá gốc bằng 0 | Tỷ lệ giảm không xác định hoặc có quy tắc riêng |
| Không có lịch sử | Count/sum có thể bằng 0; mean/recency có thể thiếu |
| Chỉ có một quan sát | Độ lệch chuẩn mẫu có thể thiếu; không tự thay bằng 0 |
| Giá trị âm do hoàn tiền | Phân biệt giao dịch bán với điều chỉnh/hoàn tiền |
| Sự kiện đúng thời điểm cutoff | Xác định có sẵn trước hay sau thời điểm dự đoán |
| Sự kiện đến muộn | Không sử dụng nếu available_at sau cutoff |
| Trùng sự kiện nguồn | Khử theo khóa sự kiện đã xác minh, không theo số tiền/ngày |

Để đánh giá giá trị dự đoán, xây baseline chỉ dùng biến gốc; thêm từng nhóm đặc trưng; so sánh bằng cross-validation đúng nhóm/thời gian; theo dõi metric chính và metric theo phân khúc; kiểm tra độ ổn định khi đổi thời kỳ; và đo chi phí tính, độ trễ, bộ nhớ, độ thiếu.

Nếu thêm một aggregate làm AUC tăng mạnh trên split ngẫu nhiên nhưng giảm khi split theo thời gian, hãy điều tra leakage hoặc drift trước khi kết luận đặc trưng hữu ích.

**Giá trị dự đoán không đồng nghĩa tác động nhân quả.** discount_rate × tenure_months có thể cải thiện dự đoán mua lại. Điều đó không chứng minh tăng giảm giá sẽ làm khách gắn bó lâu hơn. Kết luận về can thiệp cần thiết kế và giả định nhân quả riêng.

## 11. Sai lầm phổ biến

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chia cho mẫu số bằng 0 rồi thay bằng 0 | Trộn “không có cơ hội” với “tỷ lệ bằng 0” | Giữ thiếu/cờ và định nghĩa fallback |
| Chọn mẫu số theo cột có sẵn | Tỷ lệ không đại diện câu hỏi nghiệp vụ | Xác định population/exposure trước |
| Lấy trung bình tỷ lệ khi cần tỷ lệ gộp | Nhóm nhỏ và lớn có trọng số sai | Cộng tử/mẫu rồi chia |
| Dùng phần trăm thay đổi khi baseline bằng 0 | Vô nghĩa hoặc bùng nổ số | Dùng chênh lệch tuyệt đối hoặc định nghĩa riêng |
| Tạo tương tác mọi cặp biến | Số đặc trưng tăng nhanh, overfit | Dựa trên giả thuyết và kiểm tra ngoài mẫu |
| Tính aggregate từ toàn bộ dữ liệu | Nhãn/tương lai lọt vào đặc trưng | Point-in-time join và OOF encoding |
| Join nhiều bảng rồi sum trực tiếp | Đếm lặp do grain một-nhiều | Kiểm tra grain, tổng hợp đúng cấp |
| Dùng lịch sử sau cutoff | Leakage thời gian | Ràng buộc cả event_time và available_at |
| Điền 0 cho mọi giá trị thiếu | Mất khác biệt giữa zero thật và không xác định | Missing indicator và quy tắc nghiệp vụ |
| Chỉ xem metric tổng | Bỏ qua nhóm bị suy giảm | Đánh giá theo phân khúc, thời gian và cỡ mẫu |

## 12. Bài tập tự luyện

**Bài 1 — Tỷ lệ giảm giá.** Một đơn có 4 sản phẩm, giá niêm yết mỗi sản phẩm 75.000 VND và tổng tiền giảm 30.000 VND. Tính giá trị gốc, tỷ lệ giảm và doanh thu sau giảm nếu không có phí khác.

**Bài 2 — Tỷ lệ gộp.** Cửa hàng A có 10 đơn từ 100 lượt truy cập; B có 90 đơn từ 900 lượt. Tính trung bình không trọng số của hai tỷ lệ cửa hàng và tỷ lệ gộp. Hai con số khác nhau không?

**Bài 3 — Mẫu số bằng 0.** Một thiết bị có 0 lần thử và 0 lỗi trong cửa sổ. error_rate nên là 0 hay thiếu? Cần thêm đặc trưng nào để mô hình phân biệt thiết bị chưa được thử với thiết bị đã thử nhưng không lỗi?

**Bài 4 — Chênh lệch.** Doanh thu tuần trước là 80 triệu, tuần này là 100 triệu. Tính chênh lệch tuyệt đối và tương đối. Nếu tuần trước bằng 0, tỷ lệ phần trăm thay đổi có còn dùng được không?

**Bài 5 — Tương tác.** Mô hình có \(Y=\beta_0+\beta_1D+\beta_2T+\beta_3DT\), trong đó D là tỷ lệ giảm giá và T là số tháng gắn bó. Viết tác động biên của D theo T và giải thích ý nghĩa của \(\beta_3\).

**Bài 6 — Tỷ lệ lịch sử.** Trong 30 ngày, một cửa hàng có ngày A 1 chuyển đổi/2 lượt, ngày B 30 chuyển đổi/100 lượt. Tính trung bình hai tỷ lệ theo ngày và tỷ lệ gộp. Khi nào mỗi đại lượng phù hợp?

**Bài 7 — Aggregate theo thời điểm.** Một khách có đơn lúc 10:00 nhưng dữ liệu chỉ khả dụng lúc 14:00. Snapshot dự đoán tạo lúc 11:00. Đơn có được dùng trong order_count_30d không? Vì sao?

**Bài 8 — Leakage của target encoding.** Bạn tạo customer_cancel_rate bằng tỷ lệ hủy của mỗi khách trên toàn bộ dataset, rồi chia train/test. Nêu hai cách tạo encoding tránh dùng nhãn test và tránh một mẫu train tự đóng góp nhãn của chính nó.

**Bài 9 — Join và grain.** Một đơn có 3 dòng sản phẩm. Sau join, order_total xuất hiện trên cả ba dòng. Nếu sum cột này, kết quả bị ảnh hưởng thế nào? Hãy đề xuất cách tổng hợp đúng.

**Bài 10 — Đánh giá feature mới.** Một biến revenue_sum_all_time làm metric test tăng mạnh trong random split nhưng giảm mạnh trong time split. Nêu ít nhất ba giả thuyết cần kiểm tra trước khi giữ biến.

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Giá trị gốc \(4\times75.000=300.000\) VND; tỷ lệ giảm \(30.000/300.000=10\%\); doanh thu sau giảm 270.000 VND.
2. A = 10%, B = 10%; trung bình không trọng số 10%, tỷ lệ gộp \(100/1.000=10\%\). Trong ví dụ này bằng nhau vì hai tỷ lệ bằng nhau; nếu thay tỷ lệ hoặc quy mô, hai phép tính có thể khác.
3. 0/0 không xác định; để thiếu và thêm exposure_count=0 hoặc has_trial=0. Thiết bị đã thử nhưng không lỗi có rate 0 với mẫu số dương.
4. Chênh lệch +20 triệu; tương đối \(20/80=25\%\). Nếu baseline 0, tỷ lệ phần trăm thay đổi không xác định; cần dùng chênh lệch tuyệt đối hoặc định nghĩa nghiệp vụ khác.
5. \(\partial E[Y]/\partial D=\beta_1+\beta_3T\). \(\beta_3\) cho biết độ dốc theo D thay đổi bao nhiêu khi T tăng một đơn vị, theo đơn vị của Y và D.
6. Trung bình theo ngày \((50\%+30\%)/2=40\%\); tỷ lệ gộp \(31/102\approx30,39\%\). Dùng trung bình khi mỗi ngày có trọng số ngang nhau; dùng tỷ lệ gộp khi mỗi lượt truy cập là một cơ hội ngang nhau.
7. Không. Dù event_time=10:00, available_at=14:00 > cutoff 11:00; hệ thống chưa biết đơn ở thời điểm dự đoán.
8. Tạo mapping chỉ từ train fold rồi áp dụng sang validation/test; với các hàng train dùng out-of-fold encoding để mỗi hàng được encode từ những fold train khác, không dùng nhãn của chính nó. Cần fallback cho khách chưa thấy.
9. Tổng order_total bị nhân ba nếu sum trên ba dòng. Hãy tổng hợp ở cấp đơn trước khi join hoặc chỉ tính tổng một lần theo khóa đơn; xác định grain của bảng kết quả.
10. Kiểm tra leakage tương lai trong all-time, lịch sử không bị giới hạn cutoff, khác biệt phân phối theo thời gian, khách/nhóm xuất hiện ở cả train/test, dữ liệu đến muộn và thay đổi định nghĩa doanh thu. So sánh bằng point-in-time features và split phản ánh triển khai.

</details>

## 13. Tổng kết

Biến **tỷ lệ** chuẩn hóa theo mẫu số có ý nghĩa; biến **chênh lệch** mô tả khoảng cách giữa hai đại lượng cùng định nghĩa; biến **tương tác** cho phép quan hệ dự đoán thay đổi theo một biến khác; biến **tổng hợp** tóm tắt lịch sử hoặc nhóm thành đặc trưng ở đúng cấp quan sát.

Để xây dựng chúng đáng tin cậy, phải bắt đầu từ grain, đơn vị, mẫu số, thời điểm và câu hỏi nghiệp vụ. Xử lý riêng mẫu số 0, giá trị thiếu, baseline bằng 0, sự kiện đến muộn và quan hệ một-nhiều. Với đặc trưng lịch sử, chỉ dùng thông tin thực sự khả dụng trước thời điểm dự đoán; với tham số học từ dữ liệu, fit trong train của từng fold.

Cuối cùng, một đặc trưng tốt không chỉ có công thức hợp lý mà còn phải cải thiện kết quả **ngoài mẫu**, ổn định theo thời gian/nhóm, không rò rỉ và có thể duy trì trong hệ thống. Feature engineering là bước biến hiểu biết nghiệp vụ thành biểu diễn dữ liệu mà mô hình có thể học, đồng thời giữ được tính đúng đắn của quá trình đánh giá và khả năng khái quát hóa.
