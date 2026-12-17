# Dự báo quantile và đánh giá độ phủ khoảng dự báo

## 1. Vì sao dự báo cần đi kèm độ bất định?

Một hệ thống dự báo nhu cầu điện có thể dự đoán ngày mai cần 1.000 MWh. Con số này hữu ích để lập kế hoạch, nhưng người vận hành còn cần biết nhu cầu có thể thấp đến đâu và cao đến đâu. Nếu dự báo chỉ đưa ra một giá trị, nhóm vận hành khó chuẩn bị phương án khi nhu cầu tăng bất ngờ.

**Quantile forecasting (dự báo phân vị)** ước lượng các phân vị có điều kiện của biến mục tiêu tại thời điểm tương lai. Thay vì chỉ dự báo trung bình hoặc trung vị, mô hình có thể đưa ra phân vị 10%, 50% và 90%. Từ hai phân vị biên, ta tạo một khoảng dự báo và kiểm tra xem khoảng đó có bao phủ quan sát thực tế với tần suất phù hợp hay không.

Ví dụ:
- q10 = 920 MWh.
- q50 = 1.000 MWh.
- q90 = 1.110 MWh.

Khoảng [920, 1.110] là khoảng dự báo trung tâm danh nghĩa 80% nếu q10 và q90 được hiệu chuẩn tốt. Điều đó không có nghĩa chắc chắn ngày mai nhu cầu nằm trong khoảng này; ý nghĩa 80% được kiểm tra trên nhiều dự báo ngoài mẫu, trong điều kiện dữ liệu và quy trình đánh giá phù hợp.

Bài học này tập trung vào ba câu hỏi:

1. Mô hình ước lượng quantile có chính xác theo từng mức phân vị không?
2. Khoảng dự báo có bao phủ giá trị thực tế gần với mức danh nghĩa không?
3. Khoảng dự báo có đủ hẹp để hữu ích cho quyết định không?

Trong module **AI_MACHINE_LEARNING**, người học chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình, phân tích sai số và khả năng khái quát hóa. Dự báo quantile mở rộng dự báo điểm bằng cách mô hình hóa các mức rủi ro khác nhau và kiểm tra độ tin cậy của khoảng dự báo trên dữ liệu tương lai.

Sau bài học, người học có thể:

1. Giải thích conditional quantile và ý nghĩa của các mức q10, q50, q90.
2. Phân biệt dự báo quantile với dự báo trung bình và trung vị.
3. Tính và diễn giải pinball loss.
4. Tạo khoảng dự báo trung tâm từ các quantile thấp và cao.
5. Tính empirical coverage, interval width và interval score.
6. Hiểu trade-off giữa độ phủ và độ hẹp của khoảng.
7. Phát hiện quantile crossing và lựa chọn cách xử lý.
8. Đánh giá calibration theo horizon, mùa vụ và phân khúc.
9. Sử dụng conformal calibration một cách thận trọng với dữ liệu chuỗi thời gian.
10. Xây dựng quy trình backtesting và ví dụ Python tránh leakage.

## 2. Quantile và conditional quantile

### 2.1. Phân vị là gì?

Với biến ngẫu nhiên Y có hàm phân phối tích lũy F(y), quantile mức τ là giá trị phân chia phân phối sao cho khoảng τ của xác suất nằm ở phía dưới hoặc bằng giá trị đó.

Một định nghĩa tổng quát:

**Qτ(Y) = inf{y : F(y) ≥ τ}**, với 0 < τ < 1.

Ví dụ:
- q10 là phân vị thứ 10: khoảng 10% phân phối nằm ở phía dưới (theo quy ước CDF).
- q50 là trung vị.
- q90 là phân vị thứ 90: khoảng 90% phân phối nằm ở phía dưới.

Các quantile không chia dữ liệu thành các khoảng có độ rộng bằng nhau. Khoảng q10–q50 có thể hẹp hơn hoặc rộng hơn q50–q90.

### 2.2. Conditional quantile trong dự báo

Trong forecasting, ta quan tâm phân phối của giá trị tương lai Yₜ₊ₕ khi biết thông tin Xₜ có sẵn tại thời điểm dự báo:

**Qτ(Yₜ₊ₕ | Xₜ)**.

Xₜ có thể gồm:
- Giá trị quá khứ của chuỗi.
- Lag features.
- Rolling statistics được tính từ dữ liệu quá khứ.
- Ngày trong tuần, tháng, mùa vụ.
- Lịch nghỉ lễ đã biết trước.
- Biến ngoại sinh có thể dự báo hoặc đã biết tại thời điểm phát hành forecast.

Conditional quantile thay đổi theo ngữ cảnh. Ví dụ ngày lễ có thể có q90 nhu cầu cao hơn ngày thường; khi biến động tăng, khoảng q10–q90 có thể rộng hơn.

### 2.3. Ba quantile thường gặp

| Quantile | Diễn giải | Vai trò |
| --- | --- | --- |
| q10 | Mức thấp, chỉ khoảng 10% giá trị thấp hơn theo CDF | Kịch bản thấp |
| q50 | Trung vị có điều kiện | Dự báo trung tâm robust |
| q90 | Mức cao, khoảng 90% giá trị thấp hơn theo CDF | Kịch bản cao |

Nếu mô hình được hiệu chuẩn tốt, với nhiều trường hợp có điều kiện tương tự:
- Khoảng 10% quan sát sẽ thấp hơn q10.
- Khoảng 50% quan sát sẽ thấp hơn q50.
- Khoảng 90% quan sát sẽ thấp hơn q90.

Đây là tính chất cần kiểm tra trên dữ liệu đánh giá, không phải điều được bảo đảm chỉ vì mô hình trả ra tên quantile tương ứng.

### 2.4. Quantile khác mean và median như thế nào?

- Mean tối thiểu hóa expected squared error.
- Median tối thiểu hóa expected absolute error.
- Quantile τ tối thiểu hóa expected pinball loss ở mức τ.

Mean nhạy với outlier và mô tả trung tâm theo trung bình. Median bền vững hơn với đuôi phân phối. Quantile thấp/cao mô tả các mức rủi ro khác nhau.

Trong dữ liệu lệch phải, q90 có thể cách q50 xa hơn nhiều so với q10. Đây là thông tin quan trọng khi lập kế hoạch tồn kho, nhân lực hoặc công suất dự phòng.

## 3. Pinball loss cho quantile regression

### 3.1. Hàm mất mát bất đối xứng

Với quantile τ, dự đoán q và giá trị thật y, residual:

**e = y − q**.

Pinball loss:

**ρτ(e) = e × (τ − I(e < 0))**.

Viết theo từng trường hợp:

- Nếu y ≥ q: loss = τ(y−q).
- Nếu y < q: loss = (1−τ)(q−y).

Mô hình bị phạt bất đối xứng:
- Với quantile cao, dự đoán thấp hơn thực tế bị phạt nặng hơn.
- Với quantile thấp, dự đoán cao hơn thực tế bị phạt nặng hơn.

Đây là đặc điểm khiến mô hình học đúng phân vị thay vì chỉ học trung bình.

### 3.2. Ví dụ pinball loss

Giả sử τ=0,9, dự đoán q=100 và giá trị thật y=110:

- e = 10.
- Loss = 0,9 × 10 = **9**.

Nếu y=90:

- e = −10.
- Loss = (1−0,9) × 10 = **1**.

Với quantile 90%, dự đoán thấp hơn thực tế bị phạt nặng hơn vì mục tiêu là tạo ngưỡng mà khoảng 90% quan sát nằm ở phía dưới.

Với τ=0,1, hai mức phạt đổi vai trò. Nếu dự đoán q=100 và y=90, loss = 0,9×10 = 9; nếu y=110, loss = 0,1×10 = 1.

### 3.3. Quantile loss trung bình

Với N dự báo:

**MeanPinball(τ) = (1/N) Σᵢ ρτ(yᵢ − qᵢ,τ)**.

Giá trị càng thấp càng tốt khi so sánh các mô hình trên cùng tập đánh giá và cùng quantile.

Có thể tính riêng cho từng τ:
- Pinball(q10).
- Pinball(q50).
- Pinball(q90).

Hoặc lấy trung bình qua các quantile được quan tâm. Khi gộp, cần ghi rõ danh sách quantile và trọng số.

### 3.4. Pinball loss là proper scoring rule

Pinball loss là một scoring rule phù hợp cho quantile: trong kỳ vọng, dự báo tối ưu theo loss ở mức τ là quantile τ của phân phối có điều kiện.

Điều này quan trọng vì metric không chỉ kiểm tra độ gần của dự báo, mà khuyến khích mô hình ước lượng đúng mức phân vị.

### 3.5. Không dùng MAE thay cho mọi quantile

MAE tối ưu trung vị trong điều kiện phù hợp, không tối ưu q10 hay q90. Nếu mô hình cần dự báo nhiều quantile, hãy dùng pinball loss tương ứng để đánh giá từng mức.

Có thể báo MAE cho q50 như một góc nhìn bổ sung, nhưng không nên xem MAE là metric chính cho toàn bộ quantile.

## 4. Tạo khoảng dự báo từ quantile

### 4.1. Khoảng dự báo trung tâm

Với mức phủ danh nghĩa 1−α, chọn:
- Lower quantile: qα/2.
- Upper quantile: q1−α/2.

Khoảng dự báo:

**PI₁₋α(x) = [qα/2(x), q1−α/2(x)]**.

Ví dụ:
- q10 và q90 tạo khoảng trung tâm danh nghĩa 80%.
- q05 và q95 tạo khoảng trung tâm danh nghĩa 90%.
- q025 và q975 tạo khoảng trung tâm danh nghĩa 95%.

Khoảng dự báo là dự báo cho giá trị tương lai, có tính đến bất định của kết quả. Nó khác khoảng tin cậy của tham số mô hình, vốn mô tả bất định khi ước lượng tham số.

### 4.2. Ý nghĩa của mức phủ danh nghĩa

Khoảng [q10,q90] có mức phủ danh nghĩa 80% nếu:
- Hai quantile là conditional quantiles đúng.
- Phân phối dữ liệu tương lai phù hợp với điều kiện đánh giá.
- Không có sai lệch nghiêm trọng do thay đổi phân phối hoặc leakage.

Trên nhiều quan sát ngoài mẫu, tỷ lệ giá trị thật nằm trong khoảng kỳ vọng xấp xỉ 80% theo phân phối đánh giá. Không có nghĩa từng khoảng riêng lẻ có xác suất 80% theo cách diễn giải frequentist đơn giản; quantile là các ngưỡng điều kiện được kiểm tra qua nhiều trường hợp.

### 4.3. Khoảng đối xứng không phải luôn tốt nhất

Khoảng quantile không cần đối xứng quanh q50. Nếu phân phối lệch phải, q90−q50 có thể lớn hơn q50−q10.

Điều này giúp mô tả rủi ro bất đối xứng:
- Nhu cầu có thể tăng vọt nhưng khó giảm sâu.
- Thời gian giao hàng có đuôi phải dài.
- Giá có thể tăng đột biến.
- Tải hệ thống có thể xuất hiện peak.

Không nên thay khoảng quantile bằng q50 ± một hằng số nếu dữ liệu có phương sai thay đổi theo ngữ cảnh.

## 5. Đánh giá độ phủ khoảng dự báo

### 5.1. Empirical coverage / PICP

Prediction Interval Coverage Probability (PICP), còn gọi empirical coverage, đo tỷ lệ giá trị thật nằm trong khoảng dự báo:

**PICP = (1/N) Σᵢ I(Lᵢ ≤ yᵢ ≤ Uᵢ)**.

Trong đó:
- Lᵢ là lower bound.
- Uᵢ là upper bound.
- yᵢ là quan sát thật.
- N là số dự báo được đánh giá.

Nếu khoảng danh nghĩa 80% và có 1.000 dự báo, một kết quả coverage 79% nghĩa là 790 quan sát nằm trong khoảng.

Coverage thấp hơn danh nghĩa có thể cho thấy khoảng quá hẹp hoặc quantile chưa hiệu chuẩn. Coverage cao hơn nhiều có thể do khoảng quá rộng, vì vậy cần xem cùng width.

### 5.2. Coverage theo quantile

Có thể kiểm tra calibration của từng quantile:

**EmpiricalCDFAtQ(τ) = (1/N) Σᵢ I(yᵢ ≤ qᵢ,τ)**.

Nếu quantile τ được hiệu chuẩn marginal tốt, tỷ lệ này gần τ.

Ví dụ q90 có empirical CDF 0,82 nghĩa là chỉ khoảng 82% quan sát thấp hơn hoặc bằng q90, thấp hơn mục tiêu 90%; q90 có xu hướng quá thấp trên tập đánh giá.

Tương tự, nếu q10 có empirical CDF 0,18, nhiều quan sát nằm dưới q10 hơn mục tiêu 10%; q10 có xu hướng quá cao.

### 5.3. Coverage không đồng nghĩa xác suất đúng cho từng trường hợp

Coverage là tỷ lệ thực nghiệm trên một tập các dự báo. Coverage marginal 80% không bảo đảm:
- Mỗi nhóm sản phẩm đều đạt 80%.
- Mỗi horizon đều đạt 80%.
- Ngày lễ và ngày thường đều đạt 80%.
- Mọi giá trị feature đều có conditional coverage 80%.

Một mô hình có thể đạt 80% tổng thể nhưng chỉ 55% ở nhóm ngày cao điểm và 95% ở nhóm bình thường. Cần kiểm tra theo phân khúc và điều kiện vận hành.

### 5.4. Coverage theo horizon

Với forecast nhiều bước h=1,…,H, bất định thường tăng theo horizon. Nên tính riêng:
- Coverage@h.
- Mean interval width@h.
- Pinball loss@h,τ.
- Interval score@h.

Nếu gộp mọi horizon, hiệu năng tốt ở bước gần có thể che giấu khoảng dự báo quá hẹp ở bước xa.

## 6. Độ rộng khoảng dự báo và sharpness

### 6.1. Mean Prediction Interval Width

Mean Prediction Interval Width (MPIW):

**MPIW = (1/N) Σᵢ (Uᵢ − Lᵢ)**.

Độ rộng nhỏ thường tốt vì khoảng dự báo cung cấp thông tin cụ thể hơn. Nhưng chỉ tối thiểu hóa width có thể khiến coverage giảm mạnh.

### 6.2. Chuẩn hóa width

Nếu các chuỗi có thang đo khác nhau, width tuyệt đối khó so sánh. Có thể chuẩn hóa theo range hoặc scale tham chiếu:

**NMPIW = MPIW / (y_max − y_min)**

hoặc chia cho một scale ổn định đã định nghĩa trước, ví dụ median tuyệt đối của train hoặc seasonal naive scale.

Không dùng min/max của test để chuẩn hóa nếu mục tiêu là đánh giá không phụ thuộc thông tin tương lai. Nêu rõ scale tham chiếu trong báo cáo.

### 6.3. Sharpness

Sharpness mô tả mức độ tập trung của phân phối dự báo hoặc độ hẹp của khoảng. Một forecast sắc nét có khoảng hẹp.

Tuy nhiên, sharpness chỉ có ý nghĩa khi calibration hợp lý. Khoảng cực hẹp nhưng bỏ sót nhiều quan sát không phải dự báo tốt.

Nguyên tắc đánh giá:
1. Trước hết kiểm tra coverage/calibration.
2. Trong các mô hình có calibration tương đương, ưu tiên khoảng hẹp hơn.
3. Dùng proper scoring rule như interval score để kết hợp hai yếu tố.

## 7. Interval score và Winkler score

### 7.1. Vì sao cần một metric kết hợp coverage và width?

Hai mô hình có thể có coverage tương tự nhưng width rất khác nhau. Hoặc một mô hình có width nhỏ nhưng bỏ sót nhiều quan sát.

Interval score phạt cả:
- Khoảng rộng.
- Quan sát nằm dưới lower bound.
- Quan sát nằm trên upper bound.

Với khoảng trung tâm có mức phủ 1−α:

**ISα(L,U;y) = (U−L) + (2/α)(L−y)I(y<L) + (2/α)(y−U)I(y>U)**.

Giá trị thấp hơn tốt hơn.

### 7.2. Diễn giải

Nếu y nằm trong [L,U]:
- IS = U−L.
- Khoảng càng hẹp càng tốt.

Nếu y < L:
- Cộng thêm penalty tỷ lệ với mức độ vượt lower bound.
- Hệ số 2/α khiến bỏ sót ở mức phủ cao bị phạt mạnh.

Nếu y > U:
- Cộng penalty tương tự cho phần vượt upper bound.

Winkler score thường dùng cùng dạng interval score cho khoảng đối xứng danh nghĩa. Cần ghi rõ quy ước công thức và α.

### 7.3. Ví dụ

Giả sử khoảng dự báo danh nghĩa 80%, α=0,2:
- L=90.
- U=110.

Trường hợp y=100:
- Nằm trong khoảng.
- IS = 110−90 = **20**.

Trường hợp y=85:
- Thấp hơn L 5 đơn vị.
- IS = 20 + (2/0,2)×5 = **70**.

Trường hợp y=120:
- Cao hơn U 10 đơn vị.
- IS = 20 + (2/0,2)×10 = **120**.

Bỏ sót xa khỏi khoảng bị phạt nặng hơn.

### 7.4. Weighted Interval Score (WIS)

Nếu mô hình đưa ra nhiều khoảng dự báo ở các mức phủ khác nhau, có thể tổng hợp các interval scores thành Weighted Interval Score. WIS kết hợp:
- Sai số trung vị.
- Độ rộng các khoảng.
- Penalty khi quan sát nằm ngoài khoảng.
- Nhiều mức phủ.

WIS giúp đánh giá một tập quantile thay vì chỉ một khoảng duy nhất. Cần dùng đúng trọng số và quy ước của triển khai, đồng thời so sánh trên cùng tập quantile.

## 8. Calibration và sharpness là hai yêu cầu khác nhau

### 8.1. Calibration

Một quantile τ được marginally calibrated nếu tỷ lệ y ≤ qτ trên tập đánh giá xấp xỉ τ.

Một khoảng 1−α calibrated nếu tỷ lệ y nằm trong khoảng xấp xỉ 1−α.

Calibration phản ánh tần suất bao phủ trong dài hạn trên phân phối đánh giá.

### 8.2. Sharpness

Sharpness phản ánh độ tập trung của dự báo:
- Quantile thấp và cao càng gần nhau thì khoảng càng hẹp.
- Khoảng hẹp thường hữu ích hơn cho quyết định nếu coverage vẫn đạt yêu cầu.

### 8.3. Đọc đồng thời coverage và width

| Mô hình | Coverage danh nghĩa 80% | Coverage thực nghiệm | MPIW |
| --- | ---: | ---: | ---: |
| A | 80% | 79% | 18 |
| B | 80% | 91% | 34 |
| C | 80% | 62% | 10 |

Diễn giải:
- A có coverage gần mục tiêu và width hẹp hơn B; có thể là lựa chọn cân bằng.
- B bao phủ nhiều hơn nhưng khoảng rộng đáng kể.
- C rất hẹp nhưng bỏ sót nhiều quan sát.

Không kết luận chỉ từ bảng này nếu chưa xem interval score, phân khúc và độ bất định của coverage.

### 8.4. Calibration có thể cần theo nhóm

Nếu mô hình phục vụ nhiều nhóm có phân phối khác nhau, hãy kiểm tra:
- Theo horizon.
- Theo mùa/ngày trong tuần.
- Theo nhóm sản phẩm hoặc thiết bị.
- Theo vùng địa lý.
- Theo mức dự báo q50.
- Theo giai đoạn có volatility cao/thấp.

Nếu một nhóm liên tục undercoverage, có thể cần feature tương tác, mô hình riêng, quantile calibration hoặc dữ liệu đại diện hơn.

## 9. Quantile crossing

### 9.1. Hiện tượng

Các quantile phải có thứ tự:

**qτ₁(x) ≤ qτ₂(x) nếu τ₁ < τ₂**.

Ví dụ:
- q10 = 105.
- q50 = 100.
- q90 = 120.

q10 lớn hơn q50 là không hợp lệ theo thứ tự quantile. Hiện tượng này gọi là quantile crossing.

### 9.2. Nguyên nhân

Quantile crossing có thể xảy ra khi:
- Huấn luyện từng quantile bằng các mô hình độc lập.
- Dữ liệu ít hoặc nhiễu.
- Mô hình có độ linh hoạt cao.
- Feature space thưa.
- Các quantile được tuning riêng.
- Mô hình không áp đặt ràng buộc monotonic theo τ.

### 9.3. Đo crossing rate

Với các mức quantile τ₁ < … < τM:

**CrossingRate = số cặp liền kề vi phạm / tổng số cặp liền kề được đánh giá**.

Có thể tính theo từng forecast origin và horizon. Cần báo tỷ lệ crossing vì nó ảnh hưởng khả năng tạo khoảng dự báo hợp lệ.

### 9.4. Cách xử lý

Một số lựa chọn:
- Huấn luyện mô hình chung có ràng buộc thứ tự quantile.
- Dùng kiến trúc output đảm bảo monotonicity.
- Rearrangement: sắp xếp các dự đoán quantile theo giá trị tại từng mẫu.
- Post-processing bằng isotonic hoặc projection lên tập các vector không giảm.
- Tăng dữ liệu và regularization để giảm crossing.

Sắp xếp đầu ra là biện pháp đơn giản nhưng có thể thay đổi calibration từng quantile. Sau post-processing phải tính lại pinball loss, coverage và interval score. Không chỉ sửa thứ tự rồi mặc định chất lượng tốt hơn.

## 10. Conformal prediction và hiệu chuẩn khoảng dự báo

### 10.1. Ý tưởng conformal calibration

Quantile regression tạo lower/upper bounds nhưng có thể undercoverage. Conformal calibration dùng residual trên tập calibration để điều chỉnh độ rộng khoảng.

Với dự báo quantile ban đầu Lᵢ, Uᵢ, định nghĩa nonconformity score:

**sᵢ = max(Lᵢ−yᵢ, yᵢ−Uᵢ, 0)**.

Tính quantile hiệu chỉnh q̂ của các score calibration theo mức α với quy tắc finite-sample phù hợp. Khoảng hiệu chỉnh:

**[L(x)−q̂, U(x)+q̂]**.

Các điểm nằm ngoài khoảng ban đầu có score dương; các điểm nằm trong có score bằng 0.

### 10.2. Conformalized Quantile Regression

Conformalized Quantile Regression (CQR) kết hợp quantile regression và conformal calibration:
1. Fit mô hình lower/upper quantile trên train.
2. Tính nonconformity score trên calibration.
3. Lấy quantile hiệu chỉnh.
4. Nới khoảng dự báo.
5. Đánh giá coverage và width trên test độc lập.

Trong điều kiện exchangeability của mẫu calibration và test, conformal prediction có thể cung cấp bảo đảm coverage marginal hữu hạn mẫu theo định lý tương ứng.

### 10.3. Cảnh báo với chuỗi thời gian

Dữ liệu chuỗi thời gian thường phụ thuộc và không exchangeable. Residual liên tiếp có tự tương quan, phân phối có thể drift và mùa vụ.

Do đó, không được áp dụng bảo đảm coverage exchangeability một cách máy móc cho time series. Cần cân nhắc:
- Calibration theo rolling window.
- Block-based calibration.
- Adaptive conformal methods.
- EnbPI hoặc phương pháp conformal dành cho time series.
- Đánh giá trên nhiều giai đoạn tương lai.

Các phương pháp này có giả định và bảo đảm riêng; phải mô tả rõ thay vì khẳng định coverage chắc chắn cho mọi phân phối thời gian.

### 10.4. Calibration set phải tách biệt

Không dùng test để tính correction q̂. Tách:
- Train: fit quantile model.
- Calibration: tính nonconformity score và correction.
- Test: đánh giá coverage/width sau hiệu chỉnh.

Nếu tuning hyperparameter bằng calibration, cần thêm split hoặc nested procedure để không dùng cùng dữ liệu vừa chọn mô hình vừa tuyên bố calibration độc lập.

## 11. Dự báo nhiều bước và nhiều chuỗi

### 11.1. Multi-horizon quantiles

Với horizon h:

**qτ,h(xₜ) = Qτ(Yₜ₊ₕ | Xₜ)**.

Bất định thường tăng theo h, nhưng không phải lúc nào cũng tăng đơn điệu nếu có mùa vụ hoặc cấu trúc chu kỳ. Đánh giá riêng từng h giúp phát hiện khoảng dự báo mất calibration ở bước xa.

### 11.2. Marginal coverage theo horizon

Tính coverage riêng cho từng h:

**Coverage(h) = (1/N) Σᵢ I(Lᵢ,h ≤ yᵢ,h ≤ Uᵢ,h)**.

Không gộp các horizon nếu mỗi bước có ý nghĩa vận hành khác nhau.

### 11.3. Coverage đồng thời cho cả đường dự báo

Nếu người dùng cần toàn bộ quỹ đạo H bước nằm trong dải, metric phù hợp hơn là simultaneous path coverage:

**PathCoverage = (1/N) Σᵢ I(∀h∈{1,…,H}: Lᵢ,h ≤ yᵢ,h ≤ Uᵢ,h)**.

Path coverage thường thấp hơn marginal coverage từng horizon vì yêu cầu tất cả bước cùng nằm trong khoảng.

Ví dụ mỗi horizon có marginal coverage 90%, nhưng xác suất cả 10 bước đều nằm trong khoảng có thể thấp hơn nhiều. Không được suy ra simultaneous coverage bằng tích các marginal coverages nếu không có giả định độc lập.

### 11.4. Nhiều chuỗi và panel forecasting

Với nhiều cửa hàng, sản phẩm hoặc thiết bị:
- Báo coverage tổng thể.
- Báo macro coverage theo chuỗi.
- Báo width theo chuỗi.
- Báo kết quả theo quy mô và nhóm.
- Xem các chuỗi ít dữ liệu hoặc mới xuất hiện.

Nếu chỉ gộp mọi điểm, các chuỗi lớn sẽ chi phối metric tổng thể. Macro theo chuỗi giúp thấy mức phục vụ trung bình giữa các đơn vị.

## 12. Backtesting và đánh giá theo thời gian

### 12.1. Rolling-origin evaluation

Trong rolling-origin backtesting:
1. Chọn thời điểm cutoff đầu tiên.
2. Fit mô hình trên lịch sử trước cutoff.
3. Dự báo H bước tương lai.
4. So sánh với giá trị thực sau khi có dữ liệu.
5. Dời cutoff và lặp lại.

Mỗi forecast origin mô phỏng một lần triển khai thật. Feature chỉ được dùng dữ liệu có sẵn tại origin đó.

### 12.2. Expanding window và sliding window

**Expanding window:** tập train tăng dần theo thời gian, giữ toàn bộ lịch sử.

**Sliding window:** tập train giữ một độ dài cố định, chỉ dùng lịch sử gần đây.

Expanding window tận dụng nhiều dữ liệu nhưng có thể giữ chế độ cũ không còn phù hợp. Sliding window phản ứng với drift nhanh hơn nhưng có ít dữ liệu và có thể bỏ qua chu kỳ dài.

### 12.3. Forecast origin và horizon

Phải lưu định danh mỗi dự báo:
- Origin timestamp.
- Target timestamp.
- Horizon.
- Model version.
- Quantile level.
- Lower/upper bounds.
- Actual sau khi quan sát.

Không nhầm nhiều horizon dự báo cùng một target với nhiều quan sát độc lập. Khi tính uncertainty hoặc bootstrap, cần xét phụ thuộc theo origin/target/time block.

### 12.4. Baseline

So sánh quantile forecast với baseline phù hợp:
- Seasonal naive quantile nếu có thể ước lượng từ residual lịch sử.
- Quantile của phân phối lịch sử theo weekday/season.
- Một mô hình quantile tuyến tính đơn giản.
- Một mô hình point forecast kèm residual intervals.

Baseline phải được tạo chỉ từ dữ liệu có trước forecast origin.

## 13. Python: huấn luyện quantile regression với scikit-learn

Ví dụ dưới đây tạo một chuỗi nhu cầu tổng hợp, xây feature lag/rolling chỉ từ quá khứ, chia theo thời gian và fit ba quantile bằng GradientBoostingRegressor.

~~~python
import numpy as np
import pandas as pd

from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_pinball_loss

rng = np.random.default_rng(42)

n = 1400
t = np.arange(n)

weekly = 12 * np.sin(2 * np.pi * t / 7)
yearly = 20 * np.sin(2 * np.pi * t / 365.25)
trend = 0.015 * t
noise_scale = 5 + 0.006 * t

y = (
    100
    + weekly
    + yearly
    + trend
    + rng.normal(0, noise_scale, size=n)
)

df = pd.DataFrame({
    "y": y,
    "time_index": t,
})

# Mỗi hàng dự báo y_t bằng dữ liệu chỉ có trước thời điểm t.
df["lag_1"] = df["y"].shift(1)
df["lag_7"] = df["y"].shift(7)
df["rolling_mean_7"] = df["y"].shift(1).rolling(7).mean()
df["rolling_std_7"] = df["y"].shift(1).rolling(7).std()
df["day_of_week"] = df["time_index"] % 7
df["annual_phase_sin"] = np.sin(2 * np.pi * df["time_index"] / 365.25)
df["annual_phase_cos"] = np.cos(2 * np.pi * df["time_index"] / 365.25)

data = df.dropna().reset_index(drop=True)

feature_columns = [
    "time_index",
    "lag_1",
    "lag_7",
    "rolling_mean_7",
    "rolling_std_7",
    "day_of_week",
    "annual_phase_sin",
    "annual_phase_cos",
]

X = data[feature_columns]
target = data["y"]

cutoff = int(len(data) * 0.8)

X_train = X.iloc[:cutoff]
y_train = target.iloc[:cutoff]
X_test = X.iloc[cutoff:]
y_test = target.iloc[cutoff:]

quantiles = [0.10, 0.50, 0.90]
models = {}
predictions = {}

for q in quantiles:
    model = GradientBoostingRegressor(
        loss="quantile",
        alpha=q,
        n_estimators=250,
        max_depth=2,
        learning_rate=0.04,
        random_state=42,
    )

    model.fit(X_train, y_train)
    models[q] = model
    predictions[q] = model.predict(X_test)

raw_quantiles = np.column_stack([
    predictions[q]
    for q in quantiles
])
raw_q10, raw_q50, raw_q90 = raw_quantiles.T

raw_crossing_rate = np.mean(
    raw_quantiles[:, :-1] > raw_quantiles[:, 1:]
)
print("Raw quantile crossing rate:", raw_crossing_rate)

# Rearrangement đơn giản để bảo đảm thứ tự q10 <= q50 <= q90.
# Đây là post-processing; cần đánh giá lại pinball loss sau bước này.
ordered_quantiles = np.sort(raw_quantiles, axis=1)
q10, q50, q90 = ordered_quantiles.T

for q, prediction in zip(quantiles, [q10, q50, q90]):
    loss = mean_pinball_loss(y_test, prediction, alpha=q)
    print(f"Post-processed pinball loss q={q:.2f}: {loss:.4f}")
~~~

### 13.1. Giải thích

- Lag và rolling features được dịch bằng shift(1), nên không dùng y ở thời điểm đang dự báo.
- Chia train/test theo thứ tự thời gian, không shuffle.
- Mỗi quantile được fit bằng một mô hình có loss tương ứng.
- mean_pinball_loss dùng đúng alpha của quantile.
- Các quantile độc lập có thể crossing; ví dụ đo crossing rate thô rồi sắp xếp đầu ra theo từng mẫu để tạo thứ tự hợp lệ.
- Rearrangement có thể thay đổi calibration từng quantile; vì vậy pinball loss được tính lại sau post-processing.
- q50 là median forecast; q10/q90 tạo khoảng danh nghĩa 80%.

Ví dụ này mô phỏng dự báo cuốn chiếu một bước: khi dự báo thời điểm tiếp theo, actual của thời điểm trước đã có thể được quan sát và dùng làm lag. Nếu nghiệp vụ phát hành một forecast cố định cho 14 ngày mà không cập nhật actual giữa chừng, phải tạo feature theo đúng forecast origin và dùng direct hoặc recursive strategy; không được lấy actual ở các ngày test tương lai làm lag.

## 14. Python: coverage, width và interval score

~~~python
import numpy as np

def interval_metrics(y_true, lower, upper, alpha):
    y_true = np.asarray(y_true, dtype=float)
    lower = np.asarray(lower, dtype=float)
    upper = np.asarray(upper, dtype=float)

    if not 0 < alpha < 1:
        raise ValueError("alpha must be between 0 and 1")

    if not (len(y_true) == len(lower) == len(upper)):
        raise ValueError("Array length mismatch")

    if np.any(lower > upper):
        raise ValueError("Lower bound exceeds upper bound")

    covered = (y_true >= lower) & (y_true <= upper)
    widths = upper - lower

    below = y_true < lower
    above = y_true > upper

    interval_score = (
        widths
        + (2 / alpha) * (lower - y_true) * below
        + (2 / alpha) * (y_true - upper) * above
    )

    return {
        "coverage": float(np.mean(covered)),
        "mean_width": float(np.mean(widths)),
        "mean_interval_score": float(np.mean(interval_score)),
        "below_rate": float(np.mean(below)),
        "above_rate": float(np.mean(above)),
    }


metrics = interval_metrics(
    y_true=y_test,
    lower=q10,
    upper=q90,
    alpha=0.20,
)

print(metrics)
~~~

### 14.1. Cách đọc

- coverage gần 0,80 là mục tiêu marginal cho khoảng q10–q90.
- mean_width càng nhỏ càng sắc nét, nếu coverage vẫn phù hợp.
- mean_interval_score kết hợp width và penalty khi bỏ sót.
- below_rate và above_rate giúp biết khoảng lệch về phía nào.

Nếu below_rate lớn hơn nhiều above_rate, lower bound có thể quá cao hoặc phân phối sai lệch. Nếu above_rate lớn, upper bound có thể quá thấp.

## 15. Python: kiểm tra quantile calibration và crossing

~~~python
import numpy as np

def quantile_calibration(y_true, quantile_predictions, quantile_levels):
    y_true = np.asarray(y_true)

    results = {}

    for q in quantile_levels:
        pred = np.asarray(quantile_predictions[q])
        empirical = np.mean(y_true <= pred)

        results[q] = {
            "target_quantile": q,
            "empirical_cdf": float(empirical),
            "calibration_error": float(empirical - q),
        }

    return results


def quantile_crossing_rate(predictions_by_quantile, quantile_levels):
    ordered_levels = sorted(quantile_levels)
    matrix = np.column_stack([
        predictions_by_quantile[q]
        for q in ordered_levels
    ])

    violations = matrix[:, :-1] > matrix[:, 1:]

    return float(np.mean(violations))


pred_by_q = {
    0.10: raw_q10,
    0.50: raw_q50,
    0.90: raw_q90,
}

print("Raw quantile calibration:", quantile_calibration(
    y_test,
    pred_by_q,
    [0.10, 0.50, 0.90],
))

print("Raw adjacent quantile crossing rate:", quantile_crossing_rate(
    pred_by_q,
    [0.10, 0.50, 0.90],
))

postprocessed_by_q = {
    0.10: q10,
    0.50: q50,
    0.90: q90,
}

print("Post-processed quantile calibration:", quantile_calibration(
    y_test,
    postprocessed_by_q,
    [0.10, 0.50, 0.90],
))
print("Post-processed crossing rate:", quantile_crossing_rate(
    postprocessed_by_q,
    [0.10, 0.50, 0.90],
))
~~~

Đoạn code so sánh calibration và crossing trước/sau rearrangement. Nếu quantile crossing xảy ra, cần xem tỷ lệ theo thời gian và horizon. Sắp xếp quantile đầu ra có thể tạo khoảng hợp lệ về thứ tự nhưng không bảo đảm calibration; phải đánh giá lại pinball loss và interval score sau post-processing.

## 16. Python: conformal calibration cho prediction interval

Ví dụ sau minh họa split conformal correction trên calibration set. Nó không tự bảo đảm coverage hữu hạn mẫu cho chuỗi thời gian phụ thuộc; phần giả định exchangeability cần được xem xét trước khi dùng.

~~~python
import numpy as np

def conformal_interval_correction(
    y_calibration,
    lower_calibration,
    upper_calibration,
    alpha,
):
    y_calibration = np.asarray(y_calibration)
    lower_calibration = np.asarray(lower_calibration)
    upper_calibration = np.asarray(upper_calibration)

    if not 0 < alpha < 1:
        raise ValueError("alpha must be between 0 and 1")

    if not (
        len(y_calibration)
        == len(lower_calibration)
        == len(upper_calibration)
    ):
        raise ValueError("Calibration array length mismatch")

    if np.any(lower_calibration > upper_calibration):
        raise ValueError("Calibration lower bound exceeds upper bound")

    scores = np.maximum.reduce([
        lower_calibration - y_calibration,
        y_calibration - upper_calibration,
        np.zeros_like(y_calibration, dtype=float),
    ])

    n = len(scores)

    if n == 0:
        raise ValueError("Calibration set is empty")

    # Finite-sample conformal quantile rank.
    rank = int(np.ceil((n + 1) * (1 - alpha)))
    if rank > n:
        return float("inf")
    rank = max(rank, 1)

    correction = np.sort(scores)[rank - 1]
    return float(correction)


# Giả định lower_cal/upper_cal là dự báo ngoài mẫu cho một calibration
# window đứng sau train và trước test; y_cal là actual của đúng window đó.
# correction chỉ được tính trên calibration, không dùng test.
correction = conformal_interval_correction(
    y_calibration=y_cal,
    lower_calibration=lower_cal,
    upper_calibration=upper_cal,
    alpha=0.20,
)

lower_test_calibrated = q10 - correction
upper_test_calibrated = q90 + correction
~~~

### 16.1. Giải thích và giới hạn

- Nonconformity score đo mức độ quan sát vượt ra ngoài khoảng ban đầu.
- Correction không âm, nên khoảng được nới rộng hoặc giữ nguyên.
- Rank finite-sample phụ thuộc quy ước quantile conformal; nếu rank vượt n, correction là vô hạn theo quy ước finite-sample thay vì âm thầm lấy score lớn nhất.
- Calibration predictions phải là out-of-sample predictions cho calibration period.
- Không dùng test để tính correction.
- Với chuỗi thời gian có phụ thuộc, exchangeability có thể không đúng. Cần rolling/block/adaptive conformal hoặc phương pháp được thiết kế cho time series và đánh giá thực nghiệm trên các giai đoạn tương lai.

## 17. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng MAE để đánh giá mọi quantile | Không đo đúng bất đối xứng của quantile | Dùng pinball loss theo từng τ |
| Nhầm q90 với khoảng dự báo 90% hai phía | Diễn giải sai mức phủ | q10–q90 là khoảng trung tâm danh nghĩa 80% |
| Chỉ báo coverage | Khoảng cực rộng vẫn có thể đạt coverage cao | Báo width và interval score |
| Chỉ tối thiểu hóa width | Khoảng hẹp nhưng undercoverage | Kiểm tra calibration/coverage |
| Dùng coverage tổng thể duy nhất | Che giấu nhóm hoặc horizon undercoverage | Báo theo horizon, season, segment |
| Không kiểm tra quantile crossing | Lower có thể lớn hơn upper | Đo crossing và xử lý có đánh giá lại |
| Sắp xếp quantile rồi mặc định tốt hơn | Có thể làm thay đổi calibration | Tính lại pinball loss và coverage |
| Tính rolling feature có chứa target hiện tại | Leakage | Shift trước khi rolling |
| Shuffle chuỗi thời gian trước khi split | Đánh giá lạc quan | Temporal/rolling-origin split |
| Dùng calibration set để tuning không kiểm soát | Coverage hiệu chỉnh bị lạc quan | Tách train, validation, calibration và test |
| Áp dụng conformal exchangeability cho time series | Bảo đảm coverage có thể không còn đúng | Dùng phương pháp phù hợp phụ thuộc thời gian |
| Gộp mọi horizon | Horizon xa bị che bởi horizon gần | Báo metric theo từng h |
| Nhầm marginal và simultaneous coverage | Đánh giá sai xác suất cả quỹ đạo nằm trong dải | Tính path coverage riêng |
| Chuẩn hóa width bằng thống kê test | Dùng thông tin tương lai | Dùng scale train đã định nghĩa |
| So sánh model trên tập khác nhau | Chênh lệch do dữ liệu | Cùng origin, horizon, target và test |
| Không lưu forecast origin | Khó tái lập backtest | Lưu origin, target time, horizon và model version |

## 18. Quy trình thực hành dự báo quantile

1. **Xác định quyết định:** cần dự báo mức thấp/cao để lập kế hoạch nào?
2. **Chọn horizon và origin:** dự báo trước bao lâu, phát hành vào thời điểm nào?
3. **Chuẩn bị dữ liệu:** timestamp, missing, outlier, lịch và biến ngoại sinh.
4. **Tạo feature quá khứ:** lag, rolling, seasonality; bảo đảm chỉ dùng thông tin sẵn có.
5. **Chọn quantile:** ví dụ q10/q50/q90 hoặc các mức phù hợp với chi phí rủi ro.
6. **Chia thời gian:** train, validation, calibration (nếu dùng) và test.
7. **Huấn luyện:** fit một mô hình cho mỗi quantile hoặc mô hình chung có ràng buộc.
8. **Tuning:** dùng pinball loss trên validation và kiểm tra crossing.
9. **Tạo interval:** ghép lower/upper quantile thành khoảng dự báo.
10. **Đánh giá calibration:** empirical quantile coverage và interval coverage.
11. **Đánh giá sharpness:** MPIW/NMPIW cùng interval score hoặc WIS.
12. **Phân tích phân khúc:** horizon, mùa vụ, nhóm sản phẩm và volatility.
13. **Hiệu chỉnh:** conformal hoặc calibration phù hợp nếu có undercoverage.
14. **Backtest:** rolling origin trên nhiều thời điểm.
15. **So sánh baseline:** quantile naive, seasonal baseline và mô hình khác.
16. **Triển khai:** lưu model, quantile levels, schema và forecast origin.
17. **Giám sát:** coverage thực tế sau khi actual xuất hiện, width, crossing và drift.
18. **Cập nhật:** retrain/calibrate theo lịch hoặc khi phát hiện thay đổi phân phối.

## 19. Bài tập tự luyện

### Bài 1 — Pinball loss

Một quantile model có τ=0,9 và dự báo q=100.

1. Tính pinball loss khi y=110.
2. Tính pinball loss khi y=90.
3. Vì sao lỗi dự báo thấp hơn thực tế bị phạt nặng hơn ở q90?
4. Nếu τ=0,1 thì hai mức phạt thay đổi thế nào?

### Bài 2 — Độ phủ khoảng dự báo

Một mô hình tạo 200 khoảng dự báo danh nghĩa 90%. Có 174 giá trị thật nằm trong khoảng.

1. Tính empirical coverage.
2. Coverage lệch bao nhiêu điểm phần trăm so với nominal?
3. Có thể kết luận mô hình đã calibrated chỉ từ một con số này không?
4. Cần phân tích thêm theo những chiều nào?

### Bài 3 — Coverage và width

Ba mô hình cho khoảng dự báo danh nghĩa 80%:

| Mô hình | Coverage | MPIW |
| --- | ---: | ---: |
| A | 79% | 12 |
| B | 91% | 25 |
| C | 60% | 8 |

1. Mô hình nào có coverage gần nominal nhất?
2. Mô hình nào có khoảng hẹp nhất?
3. Vì sao C không mặc nhiên tốt nhất?
4. Metric nào có thể kết hợp width và penalty khi miss?

### Bài 4 — Interval score

Khoảng dự báo danh nghĩa 80%, nên α=0,2. Khoảng [90,110].

1. Tính interval score nếu y=100.
2. Tính nếu y=85.
3. Tính nếu y=120.
4. Vì sao penalty ngoài khoảng lớn hơn width cơ bản?

### Bài 5 — Quantile crossing

Mô hình dự đoán:
- q10 = 50.
- q50 = 47.
- q90 = 70.

1. Vi phạm nào xảy ra?
2. Vì sao thứ tự quantile phải không giảm?
3. Nêu hai cách xử lý.
4. Sau xử lý cần đánh giá lại metric nào?

### Bài 6 — Conformal calibration

Một calibration set có 99 nonconformity scores đã sắp xếp tăng dần, α=0,1.

1. Theo rank ceil((n+1)(1−α)), rank là bao nhiêu?
2. Correction lấy từ score thứ mấy?
3. Vì sao không được dùng test để tính correction?
4. Vì sao chuỗi thời gian cần thận trọng với bảo đảm exchangeability?

### Bài 7 — Backtesting và leakage

Một nhóm dự báo nhu cầu tại thời điểm t bằng rolling mean 7 ngày và lag 1. Họ tạo rolling mean không shift rồi chia dữ liệu ngẫu nhiên.

1. Nêu hai nguồn leakage.
2. Sửa cách tạo rolling feature.
3. Đề xuất train/validation/test theo thời gian.
4. Nếu dự báo 14 bước, nên báo coverage như thế nào?

---

## 20. Đáp án tự đối chiếu

**Bài 1.**

- y=110: e=10, loss = 0,9×10 = **9**.
- y=90: e=−10, loss = (1−0,9)×10 = **1**.
- q90 cần đặt ngưỡng sao cho khoảng 90% quan sát ở dưới; dự báo thấp hơn thực tế vi phạm mục tiêu nhiều hơn nên bị phạt nặng.
- Với q10, y<q bị phạt theo τ=0,1; y>q bị phạt theo 1−τ=0,9. Hai mức phạt đổi vai trò.

**Bài 2.**

- Coverage = 174/200 = **87%**.
- Lệch so với nominal 90% là **−3 điểm phần trăm**.
- Chưa thể kết luận chỉ từ một con số; cần xem sai số lấy mẫu, số origin và drift.
- Phân tích theo horizon, mùa vụ, nhóm sản phẩm/thiết bị, mức dự báo và giai đoạn thời gian.

**Bài 3.**

1. A gần nominal nhất: lệch 1 điểm phần trăm.
2. C có MPIW nhỏ nhất: 8.
3. C chỉ bao phủ 60%, thấp hơn đáng kể so với mục tiêu 80%; khoảng hẹp nhưng bỏ sót nhiều.
4. Interval score/Winkler score kết hợp width và penalty khi quan sát nằm ngoài khoảng.

**Bài 4.**

Với α=0,2:
- y=100: nằm trong khoảng, IS = 110−90 = **20**.
- y=85: dưới L 5, IS = 20 + (2/0,2)×5 = **70**.
- y=120: trên U 10, IS = 20 + (2/0,2)×10 = **120**.
- Penalty làm mô hình trả giá cho khoảng không bao phủ giá trị thật, đặc biệt khi miss xa.

**Bài 5.**

1. q10=50 lớn hơn q50=47, nên vi phạm thứ tự.
2. Quantile cao hơn không thể có ngưỡng thấp hơn quantile thấp hơn tại cùng điều kiện.
3. Dùng mô hình chung có ràng buộc monotonicity; hoặc rearrangement/sắp xếp đầu ra như post-processing.
4. Tính lại pinball loss từng quantile, crossing rate, coverage, width và interval score.

**Bài 6.**

- Rank = ceil((99+1)×0,9) = ceil(90) = **90**.
- Correction là score thứ **90** trong dãy đã sắp xếp tăng dần.
- Test phải độc lập; dùng test để tính correction sẽ khiến đánh giá coverage không còn độc lập.
- Chuỗi thời gian có phụ thuộc, drift và mùa vụ, nên các điểm calibration/test không nhất thiết exchangeable; bảo đảm conformal chuẩn có thể không áp dụng.

**Bài 7.**

1. Rolling mean không shift có thể chứa y_t trong feature dùng để dự báo y_t; random split đưa tương lai vào train khi đánh giá dự báo quá khứ.
2. Dùng y.shift(1).rolling(7).mean() để chỉ lấy 7 giá trị trước t.
3. Train ở giai đoạn đầu; validation ở giai đoạn tiếp theo; test ở giai đoạn tương lai hơn. Có thể dùng rolling-origin backtest.
4. Báo coverage và width riêng từng horizon h=1,…,14; nếu cần cả đường dự báo, tính thêm simultaneous path coverage.

## 21. Ghi nhớ

- **Quantile forecasting** ước lượng phân vị có điều kiện của giá trị tương lai; q50 là median, không nhất thiết là mean.
- **Pinball loss** là metric phù hợp cho từng quantile và phạt bất đối xứng theo τ.
- Khoảng trung tâm q10–q90 có mức phủ danh nghĩa 80%; q05–q95 có mức phủ danh nghĩa 90%.
- **Empirical coverage/PICP** đo tỷ lệ actual nằm trong khoảng; cần đọc cùng **MPIW/sharpness**.
- **Interval score/Winkler score** kết hợp độ rộng và penalty khi actual nằm ngoài khoảng; WIS tổng hợp nhiều mức khoảng.
- Calibration marginal tổng thể không bảo đảm calibration theo từng nhóm hoặc horizon.
- **Quantile crossing** vi phạm thứ tự quantile; sau post-processing phải đánh giá lại calibration và loss.
- Conformal calibration cần tập calibration riêng; bảo đảm exchangeability chuẩn cần thận trọng với chuỗi thời gian phụ thuộc.
- Dùng temporal split và rolling-origin backtesting; lag/rolling features chỉ được dùng dữ liệu có sẵn trước forecast origin.
- Đánh giá multi-horizon riêng từng bước và phân biệt marginal coverage với simultaneous path coverage.

Dự báo quantile cung cấp các kịch bản thấp, trung tâm và cao để hỗ trợ quyết định. Một khoảng dự báo hữu ích cần **bao phủ đúng mức mục tiêu, đủ hẹp để hành động và được kiểm tra trên những thời điểm tương lai mà mô hình chưa từng nhìn thấy**.
