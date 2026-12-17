# Đề xuất cách sử dụng dự báo theo sai số và chi phí quyết định

> **Chương:** Dự báo  
> **Phạm vi dịch vụ:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Dự báo ít sai hơn có luôn giúp vận hành tốt hơn?

Một nền tảng đặt thuê tài sản cần chốt **số suất điều phối giao nhận cho ngày mai**. Mỗi suất có thể phục vụ một yêu cầu giao tài sản đủ điều kiện. Nếu chuẩn bị quá ít, khách có thể bị chậm giao hoặc doanh nghiệp phải thuê điều phối khẩn cấp. Nếu chuẩn bị quá nhiều, suất dư không được sử dụng vẫn gây chi phí.

Nhóm Data thử hai mô hình dự báo nhu cầu:

- **Mô hình A:** sai số tuyệt đối trung bình **MAE = 8 suất/ngày**.
- **Mô hình B:** sai số lớn hơn, **MAE = 19 suất/ngày**, có xu hướng dự báo cao để tránh thiếu công suất.

Nếu chỉ xem MAE, A tốt hơn B. Nhưng theo chính sách chi phí giả định, một suất **thiếu** tốn 300.000 VND, còn một suất **thừa** tốn 40.000 VND:

- Quyết định chuẩn bị đúng bằng dự báo A gây **14,90 triệu VND** chi phí thiếu/thừa trong 10 ngày.
- Quyết định chuẩn bị đúng bằng dự báo B gây **7,60 triệu VND**.
- Nếu dùng A **cộng thêm 10 suất dự phòng/ngày**, chi phí theo chính bảng lịch sử chỉ **3,60 triệu VND**, dù MAE của quyết định tăng thành **9 suất/ngày**.

**Vì vậy, câu hỏi không chỉ là “dự báo nào gần thực tế nhất?” mà còn là “dùng phân phối dự báo để chốt hành động nào, với chi phí sai quyết định là bao nhiêu?”**

Bài sẽ phân biệt **chất lượng dự báo**, **chất lượng quyết định** và **hiệu quả kinh doanh đã được kiểm chứng**. Ba khái niệm có liên hệ nhưng không đồng nghĩa.

**Mọi tài khoản, ngày, kết quả mô hình, giá trị chi phí, xác suất và phương án trong bài là tình huống học tập hư cấu; không phản ánh dữ liệu thật của Rental App hay bất cứ doanh nghiệp nào.**

## 2. Mục tiêu đầu ra

Sau bài, người học có thể:

1. Xác định **forecast target, horizon, cadence, forecast origin, unit, group level và thời điểm khóa quyết định**.
2. Tính và diễn giải **MAE, RMSE, bias, WAPE**, và tỷ lệ đáp ứng nhu cầu dựa trên capacity.
3. Phân biệt sai số tuyệt đối có dấu với lỗi **thiếu** và **thừa**, cùng chi phí bất đối xứng.
4. Chứng minh trên một bảng số liệu rằng **MAE thấp hơn không nhất thiết dẫn tới expected business cost thấp hơn**.
5. Chuyển từ **point forecast** sang **quyết định công suất có dự phòng**, tránh coi forecast là lệnh tự động.
6. Tính **simulated underage/overage cost, cost per demand, coverage, utilization** và **incremental regret** so với benchmark.
7. Dùng \(C_u\) và \(C_o\) để xác định **critical fractile** \(C_u/(C_u+C_o)\) trong mô hình quyết định một kỳ.
8. Giải thích vì sao **phân vị dự báo có điều kiện** phù hợp chi phí bất đối xứng hơn median/mean trong một số bài toán.
9. Đánh giá **coverage, calibration, bias theo phân khúc và tail risk**; không đánh đồng “10/10 ngày đáp ứng” với bảo đảm tương lai.
10. Phân chia **training, policy tuning/validation, final test** theo thời gian, tránh leakage khi chọn buffer và báo kết quả.
11. Lập kịch bản **thay đổi chi phí thiếu/thừa** và xác định khi nào chính sách ưu tiên bị đảo.
12. Xử lý **capacity constraints, lead time, feasibility, chất lượng dữ liệu, drift và cost ledger**.
13. Tái lập bằng **Python/pandas, R và PostgreSQL**, nêu QA gates, soạn memo và tự giải bài tập.

## 3. Chốt hợp đồng đo lường trước khi “đề xuất dùng dự báo”

| Trường | Quy ước giả định |
| --- | --- |
| **Sản phẩm** | Marketplace thuê tài sản; chỉ dự báo số yêu cầu **cần một suất điều phối giao nhận** trong ngày |
| **Target \(y_t\)** | Số **eligible dispatch requests** phát sinh và cần được xử lý trong ngày hoạt động \(t\), sau chống trùng request ID |
| **Grain** | Một `service_day × service_region`; ca chỉ có **một vùng** hư cấu |
| **Lịch** | **Thứ Hai–Thứ Sáu**, không có ngày nghỉ lễ trong giai đoạn minh họa |
| **Ngày đánh giá** | **02–06/11/2026** và **09–13/11/2026**: 10 ngày hoạt động |
| **Forecast origin** | **17:00+07 ngày làm việc trước đó**, dùng dữ liệu đã biết tại origin |
| **Decision freeze** | **18:00+07 ngày làm việc trước ngày phục vụ** |
| **Horizon** | Công suất cho **ngày hoạt động kế tiếp**; không dự báo cuối tuần riêng trong ca |
| **Point predictions** | Hai mô hình A và B đều dự báo **số suất/ngày** như số nguyên |
| **Action \(q_t\)** | Số **suất điều phối được chốt** sau khi dùng dự báo và chính sách bổ sung |
| **Giới hạn khả thi** | **0–170 suất/ngày**, chọn số nguyên, giả định mọi action trong bài đều khả thi |
| **Overage \(o_t\)** | \(\max(q_t-y_t,0)\): suất chuẩn bị nhưng không dùng |
| **Underage \(u_t\)** | \(\max(y_t-q_t,0)\): yêu cầu vượt khả năng chuẩn bị |
| **Chi phí thiếu \(C_u\)** | **300.000 VND/suất thiếu**, chi phí tăng thêm hợp nhất do điều phối khẩn cấp/SLA theo policy hư cấu |
| **Chi phí thừa \(C_o\)** | **40.000 VND/suất dư**, chi phí chuẩn bị không thu hồi được theo policy hư cấu |
| **Cost scope** | Chỉ **chi phí mismatch tăng thêm** giữa thiếu và thừa; bỏ các khoản phục vụ bình thường giống nhau ở mọi policy |
| **Validation** | Bảng 10 ngày là **bài tập mô phỏng retrospective**, không phải A/B test, cost thật hay holdout được cam kết độc lập |
| **Timezone** | `Asia/Ho_Chi_Minh`; timestamp event UTC được convert trước khi tạo service date |
| **Data-as-of** | Chốt bản số hư cấu đã đầy đủ vào **15/11/2026 00:00+07** để đọc kết quả; không chứng minh nguồn thật mature |
| **Đơn vị** | \(y,q,u,o\) là **suất hoặc yêu cầu/ngày**; \(C_u,C_o\) là **VND/suất**; loss là **VND** |

**Điểm trọng yếu:** trong ca này, một yêu cầu đủ điều kiện cần **một suất**, và suất không dùng bị tính cost theo giả định. Trong dữ liệu thật, request có thể bị hủy trước giao, dùng nhiều tài sản, giao theo tuyến/đợt hoặc có mức phục vụ khác nhau; khi đó phải chuyển target sang **workload hours, route capacity hoặc dispatch slots** có đơn vị đúng, không áp tỉ lệ một-một mù quáng.

## 4. Xác định sai số có dấu và chi phí quyết định

Gọi:

- \(y_t\): nhu cầu thực trong ngày \(t\).
- \(\hat y_{A,t}\), \(\hat y_{B,t}\): hai point forecasts.
- \(q_t\): capacity thực sự **được chốt**, có thể khác \(\hat y_t\).
- \(e_t=q_t-y_t\): lỗi công suất có dấu.

Chọn dấu **\(\text{capacity}-\text{demand}\)**, nên:

\[
\boxed{u_t=(y_t-q_t)_+=\max(y_t-q_t,0)}
\]

là số suất thiếu, và

\[
\boxed{o_t=(q_t-y_t)_+=\max(q_t-y_t,0)}
\]

là số suất thừa.

Hàm chi phí bất đối xứng:

\[
\boxed{L_t(q_t,y_t)=C_u u_t+C_o o_t}
\]

với \(C_u=300.000\), \(C_o=40.000\) VND/suất.

Chi phí tổng trên 10 ngày:

\[
\boxed{L_{\mathrm{total}}=\sum_{t=1}^{10}L_t.}
\]

Đối chiếu: một ngày **thiếu 10 suất** tốn **3.000.000 VND**, còn ngày **thừa 10 suất** tốn **400.000 VND**. Cùng sai số tuyệt đối 10 nhưng giá trị kinh doanh khác nhau **7,5 lần**.

### Không trộn “chi phí thiếu” với mất tiền thuê gộp

Chi phí 300.000 ở đây được **quy định là penalty/hậu quả tăng thêm ròng mà nền tảng gánh chịu**, không tự là giá trị thuê gộp (GBV) hay tiền thu hộ đối tác. Nếu hợp đồng có phần revenue lost do đơn hủy, chỉ tính **mức contribution thực sự bị mất** và tránh cộng trùng với khoản SLA compensation/expedite đã nằm trong \(C_u\).

**Hàm loss là mô hình hóa phục vụ ra quyết định**, không phải bản sao tự động của số kế toán hoặc cash.

## 5. Bộ dữ liệu thực hành: 10 ngày, một vùng, ba cột dự báo/công suất

Tất cả ngày đều **ngày làm việc**, đủ target \(y_t\), không có missing. Dữ liệu cố ý đặt để minh họa lựa chọn mô hình có chi phí bất đối xứng.

| Ngày 2026 | Thứ | Nhu cầu thực \(y_t\) | Dự báo A | Dự báo B | Quyết định A+10 |
| --- | --- | ---: | ---: | ---: | ---: |
| **02/11** | Hai | **80** | **90** | **105** | **100** |
| **03/11** | Ba | **100** | **95** | **115** | **105** |
| **04/11** | Tư | **120** | **110** | **135** | **120** |
| **05/11** | Năm | **90** | **100** | **115** | **110** |
| **06/11** | Sáu | **110** | **110** | **125** | **120** |
| **09/11** | Hai | **130** | **120** | **145** | **130** |
| **10/11** | Ba | **90** | **100** | **115** | **110** |
| **11/11** | Tư | **120** | **110** | **135** | **120** |
| **12/11** | Năm | **100** | **105** | **125** | **115** |
| **13/11** | Sáu | **140** | **130** | **155** | **140** |
| **Tổng** | | **1.080** | **1.070** | **1.270** | **1.170** |

Công thức quyết định:

\[
q_{A,t}=\hat y_{A,t},\qquad
q_{B,t}=\hat y_{B,t},\qquad
q_{A+10,t}=\min(170,\hat y_{A,t}+10).
\]

Trong bộ 10 ngày này, mức A+10 cao nhất là 140 nên **không bị chặn bởi giới hạn 170**.

**Dữ liệu mô hình phải là dự báo đã được tạo/cố định trước ngày phục vụ**. Trong ví dụ, giả định forecast origin và snapshot đều đúng; không huấn luyện lại A/B bằng chính kết quả ngày tương lai rồi gọi đó là đánh giá ngoài mẫu.

## 6. Đánh giá dự báo thuần túy: MAE, RMSE, bias và WAPE

Với **point forecast** \(\hat y_t\), khác với quyết định \(q_t\) sau policy:

\[
\mathrm{MAE}=\frac{1}{n}\sum_{t=1}^{n}
|\hat y_t-y_t|.
\]

\[
\mathrm{RMSE}=
\sqrt{\frac{1}{n}\sum_{t=1}^{n}
(\hat y_t-y_t)^2}.
\]

\[
\mathrm{Bias}=\frac{1}{n}\sum_{t=1}^{n}
(\hat y_t-y_t).
\]

\[
\mathrm{WAPE}=
\frac{\sum_t|\hat y_t-y_t|}
{\sum_t|y_t|},
\quad \sum_t|y_t|>0.
\]

Trong bài, forecast/error/capacity là **suất/ngày**, WAPE là **tỷ lệ không đơn vị**, còn loss là **VND**.

| Metric trên 10 ngày | A (point forecast) | B (point forecast) |
| --- | ---: | ---: |
| Tổng actual \(y\) | **1.080** | **1.080** |
| Tổng forecast | **1.070** | **1.270** |
| Tổng absolute errors | **80** | **190** |
| **MAE** | **8,00 suất/ngày** | **19,00 suất/ngày** |
| **RMSE** | **8,66 suất/ngày** | **19,62 suất/ngày** |
| **Bias (forecast − actual)** | **−1,00 suất/ngày** | **+19,00 suất/ngày** |
| **WAPE** | **7,41%** | **17,59%** |

**Kết luận thống kê trên bảng này:** A dự báo **gần actual hơn** theo MAE, RMSE và WAPE. B có xu hướng **dự báo dư 19 suất/ngày**. Nhưng thứ hạng đó **chưa trả lời** chính sách công suất nào rẻ nhất khi **thiếu tốn nhiều hơn thừa**.

### Bias gần 0 không bảo đảm rủi ro thấp

A có bias trung bình chỉ **−1**, vì thừa 35 suất và thiếu 45 suất **triệt tiêu gần hết về dấu**. Tuy nhiên, phần thiếu vẫn gây cost lớn. Không báo “A hầu như không thiên lệch, nên không cần safety buffer”.

### Vì sao MAPE có thể không phù hợp?

\[
\mathrm{MAPE}=\frac{1}{n}\sum_t\left|\frac{\hat y_t-y_t}{y_t}\right|
\]

không xác định khi \(y_t=0\). Với nhu cầu theo ngày có thể có ngày **0 thật**, đừng tự điền epsilon tùy ý rồi so nhiều phân khúc như thể MAPE có cùng ý nghĩa. MAE/WAPE và cost loss thường minh bạch hơn trong ca capacity.

## 7. Kiểm từng ngày: thiếu và thừa có giá rất khác nhau

Chi phí từng ngày theo chính sách \(q_A=\hat y_A\) và \(q_B=\hat y_B\):

| Ngày | Actual | \(q_A\) | A thiếu | A thừa | Loss A (triệu VND) | \(q_B\) | B thừa | Loss B (triệu VND) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 02/11 | 80 | 90 | 0 | 10 | **0,40** | 105 | 25 | **1,00** |
| 03/11 | 100 | 95 | 5 | 0 | **1,50** | 115 | 15 | **0,60** |
| 04/11 | 120 | 110 | 10 | 0 | **3,00** | 135 | 15 | **0,60** |
| 05/11 | 90 | 100 | 0 | 10 | **0,40** | 115 | 25 | **1,00** |
| 06/11 | 110 | 110 | 0 | 0 | **0,00** | 125 | 15 | **0,60** |
| 09/11 | 130 | 120 | 10 | 0 | **3,00** | 145 | 15 | **0,60** |
| 10/11 | 90 | 100 | 0 | 10 | **0,40** | 115 | 25 | **1,00** |
| 11/11 | 120 | 110 | 10 | 0 | **3,00** | 135 | 15 | **0,60** |
| 12/11 | 100 | 105 | 0 | 5 | **0,20** | 125 | 25 | **1,00** |
| 13/11 | 140 | 130 | 10 | 0 | **3,00** | 155 | 15 | **0,60** |
| **Tổng** | **1.080** | **1.070** | **45** | **35** | **14,90** | **1.270** | **190** | **7,60** |

Đối với A:

\[
\mathrm{Under}_A=45,\quad
\mathrm{Over}_A=35.
\]

\[
\boxed{L_A=45(300.000)+35(40.000)
=13.500.000+1.400.000
=14.900.000\ \mathrm{VND}.}
\]

Đối với B:

\[
\mathrm{Under}_B=0,\quad \mathrm{Over}_B=190.
\]

\[
\boxed{L_B=0+190(40.000)
=7.600.000\ \mathrm{VND}.}
\]

Nhìn trên **loss do mismatch** ở chính bảng này:

\[
L_A-L_B=14,90-7,60
=\boxed{7,30\ \text{triệu VND}}.
\]

Mặc dù **MAE của B xấu hơn**, B lại **rẻ hơn 7,30 triệu** theo hàm chi phí bất đối xứng đã định nghĩa.

**Cảnh báo về diễn giải:** đây là **retrospective simulated loss** nếu thật sự chốt công suất bằng từng forecast, không phải khoản tiền doanh nghiệp đã chi hay saving causal được A/B thử nghiệm xác nhận. Muốn biến chênh loss thành quyết định thật, cần kiểm tra policy, khả năng thực hiện, thị trường, cost estimates và thử nghiệm/rollout có kiểm soát.

## 8. Tách forecast khỏi quyết định: thêm buffer 10 suất vào A

Ta có thể dùng mô hình A vì nó dự báo trung tâm khá tốt, nhưng **không buộc capacity bằng point forecast**. Xét chính sách:

\[
\boxed{q_{A+10,t}=\min(170,\hat y_{A,t}+10).}
\]

Sai số capacity \(q_{A+10}-y\) trong 10 ngày:

\[
[20,\ 5,\ 0,\ 20,\ 10,\ 0,\ 20,\ 0,\ 15,\ 0].
\]

Vì tất cả đều \(\ge0\):

\[
\mathrm{Under}_{A+10}=0,\quad
\mathrm{Over}_{A+10}=90.
\]

\[
\boxed{L_{A+10}=90(40.000)
=3.600.000\ \mathrm{VND}.}
\]

Khi đó:

- **MAE của action** \(q_{A+10}\) so với actual là \(90/10=\boxed{9}\) suất/ngày.
- MAE của **forecast gốc A vẫn là 8**; không đổi tên “forecast A” thành “forecast A+10” nếu đây là policy cộng buffer.
- Loss mô phỏng giảm **14,90−3,60=11,30 triệu VND** so với quyết định \(q_A\).
- Loss thấp hơn mô phỏng \(q_B\) **7,60−3,60=4,00 triệu VND**.
- Bảng 10 ngày cho thấy **10/10 ngày có capacity đáp ứng đủ demand**, nhưng **không bảo đảm tương lai sẽ có service level 100%**.

**Một bài toán forecasting có thể cần hai đầu ra riêng:** `forecast_point` giúp người dùng hiểu nhu cầu kỳ vọng/trung tâm, còn `recommended_capacity` phải dựa trên **phân phối, risk/cost policy và constraints**. Không nên tự động tăng số forecast để báo mô hình “chính xác hơn”.

## 9. So nhiều mức buffer: chính sách tối ưu trên lịch sử chưa chắc tối ưu tương lai

Đặt \(q_t(b)=\min(170,\hat y_{A,t}+b)\) với \(b\in\{0,5,10,15\}\).

| Buffer \(b\) | Under units | Over units | MAE của action | Loss mô phỏng (triệu VND) | Ngày đủ capacity |
| ---: | ---: | ---: | ---: | ---: | ---: |
| **0** | **45** | **35** | **8,00** | **14,90** | **5/10** |
| **+5** | **20** | **60** | **8,00** | **8,40** | **6/10** |
| **+10** | **0** | **90** | **9,00** | **3,60** | **10/10** |
| **+15** | **0** | **140** | **14,00** | **5,60** | **10/10** |
| **B không cộng buffer** | **0** | **190** | **19,00** | **7,60** | **10/10** |

Điểm ít hiển nhiên: **A và A+5 có cùng MAE=8 nhưng loss khác lớn** (14,90 vs 8,40 triệu). Điều này chứng minh chọn policy theo MAE đơn thuần không đủ khi hai phía sai số có giá khác nhau.

**Không được chọn +10 vì nó nhỏ loss nhất trên chính bảng 10 ngày rồi cũng dùng cùng bảng ấy để công bố “ước tính loss tương lai sẽ là 3,6 triệu” với tư cách test độc lập.** Đây là **in-sample policy selection trên minh họa**. Quy trình đúng ở mục 20–22 phải dùng **rolling-origin train → validation/tune policy → final untouched test**, và nếu rollout thật thì tiếp tục kiểm actual costs.

## 10. “Dự báo tốt” và “quyết định tốt” có những mục đích khác nhau

| Đầu ra | Trả lời | Metric phù hợp |
| --- | --- | --- |
| **Point forecast** | Nhu cầu trung tâm/điểm dự kiến ngày mai là bao nhiêu? | MAE, RMSE, bias, WAPE, so với baseline |
| **Probabilistic forecast** | Nhu cầu có thể nằm ở đâu, độ bất định thế nào? | Pinball loss, interval coverage, calibration, sharpness |
| **Decision/policy output** | Nên chốt bao nhiêu suất trước 18:00? | Expected incremental business loss, feasibility, service constraints, tail loss |
| **Operational outcome** | Khách được phục vụ đủ, đúng hạn và ít khiếu nại không? | Service level, SLA, fulfillment, complaints, cost |
| **Experiment effect** | Chính sách mới gây ra cải thiện bao nhiêu? | ITT/treatment effect, CI và guardrails trên nhóm hợp lệ |

Lợi ích của forecasting thể hiện qua **quyết định được cải thiện** chứ không phải chỉ qua biểu đồ forecast–actual sát nhau. Ngược lại, một forecast có số đẹp không nhất thiết cần dùng tự động nếu chất lượng đầu vào kém hoặc chi phí sai quyết định lớn.

## 11. Cách chọn mục tiêu sử dụng dự báo theo mức độ rủi ro

Không phải mọi quyết định cần cùng độ chính xác hoặc cùng mức tự động hóa.

| Quyết định | Sai thiếu | Sai thừa | Cách dùng dự báo |
| --- | --- | --- | --- |
| **Chốt số suất giao thuê ngày mai** | Chậm giao, khẩn cấp, SLA | Suất dư không dùng | **Đề xuất capacity theo cost-sensitive quantile** |
| **Phân công ca chăm sóc khách** | Hàng đợi hỗ trợ, mất SLA | Nhân lực rỗi | Forecast calls + capacity/queue model + service-level guard |
| **Đặt trước hàng thuê từ partner** | Mất đơn hoặc giao không đủ | Chi phí lưu kho/đặt cọc dư | Forecast demand distribution + lead time/inventory constraints |
| **Dự báo doanh thu cho board** | Thiếu ngân sách | Phân bổ nguồn lực quá mức | Interval/scenario với rủi ro hai phía, không cố một point |
| **Dự báo tín hiệu fraud/an toàn** | Bỏ lọt sự cố nghiêm trọng | Kiểm tra/đình chỉ nhầm | Safety-first thresholds, human oversight; không tối ưu chỉ bằng VND |
| **Quyết định mở rộng thị trường** | Bỏ lỡ cơ hội | Đầu tư không hoàn vốn | Scenario, uncertainty, option value; không lấy MAE ngày làm ROI |

**Nguyên tắc:** bắt đầu từ **hành động và hậu quả**, sau đó mới chọn **forecast output/metric**. Một chỉ số MAE chung không phản ánh toàn bộ yêu cầu của từng nghiệp vụ.

## 12. Hiểu đúng chi phí: phần thừa và thiếu không tự đối xứng

Trong mô hình:

\[
C_u=300.000,\quad C_o=40.000\quad (\mathrm{VND/unit}).
\]

Tỷ lệ:

\[
\frac{C_u}{C_o}=\boxed{7,5}.
\]

Tại cùng 10 suất sai:

- Thiếu 10: **3,00 triệu VND**.
- Thừa 10: **0,40 triệu VND**.

Nếu Finance đánh giá lại và thấy **chi phí thiếu chỉ 50.000**, còn **thừa tốn 300.000** (một tình huống chi phí thay thế giả định khác), chính sách xếp hạng sẽ đảo: B luôn dự báo cao sẽ tốn kém hơn nhiều. **Không chuyển một policy từ thị trường hay mùa này sang thị trường khác chỉ dựa theo thứ hạng MAE hoặc lợi ích một lần**.

Đồng thời, chi phí thiếu có thể **phi tuyến** (số ca vượt SLA một ngưỡng khiến phạt hợp đồng tăng vọt), over-capacity có thể có **fixed shift cost** hoặc sunk cost. Khi đó **linear loss** trong bài chỉ là baseline minh bạch, cần mở rộng theo hợp đồng cụ thể.
## 13. Từ chi phí thiếu/thừa đến **critical fractile**

Một bài toán ra quyết định một kỳ với nhu cầu ngẫu nhiên \(Y\), công suất chọn trước \(q\), không có ảnh hưởng lên nhu cầu và chi phí tuyến tính có dạng:

\[
\operatorname{E}[L(q,Y)\mid X]
=C_u\operatorname{E}[(Y-q)_+\mid X]
+C_o\operatorname{E}[(q-Y)_+\mid X],
\]

trong đó \(X\) là **thông tin được phép biết trước khi ra quyết định**.

Điều kiện tối ưu trong mô hình đơn giản với phân phối liên tục là:

\[
\boxed{F_{Y\mid X}(q^*\mid X)
=\tau=\frac{C_u}{C_u+C_o}.}
\]

Với phân phối rời rạc như số suất nguyên, chọn một **phân vị nhỏ nhất đạt xác suất tích lũy ít nhất \(\tau\)**, rồi áp constraints và quy tắc tie-breaking phù hợp.

Trong bài:

\[
\tau=\frac{300.000}{300.000+40.000}
=\frac{15}{17}\approx\boxed{88,24\%}.
\]

Đây là lý do mô hình quyết định theo chi phí thường cần **phân vị nhu cầu khoảng 88,24%**, không phải mặc định mean/median.

### Diễn giải \(\tau\) không quá đà

- **88,24% là xác suất tích lũy mục tiêu trong mô hình kinh tế**, không phải forecast accuracy “đạt 88,24%”.
- Nếu phân phối điều kiện được ước lượng và hiệu chỉnh đúng, quantile có xu hướng tạo **mức đáp ứng tương ứng** trong dài hạn; không bảo đảm ngày nào cũng đủ capacity.
- Nếu hành động ảnh hưởng **tỷ lệ khách đặt**, availability, giá, hành vi đối tác hoặc phát sinh cost cố định/phi tuyến, công thức quantile đơn giản có thể **không còn tối ưu**.
- Nếu capacity giới hạn 170, \(\boxed{q_t=\min(170,Q_{0,8824}(Y_t\mid X_t))}\) chỉ là bước **clip một quyết định rời rạc** trong trường hợp cost/lợi ích không có coupling giữa các ngày và feasible units là nguyên; với nhiều ràng buộc, cần giải bài toán tối ưu tổng thể.

## 14. Ví dụ phân phối nhu cầu rời rạc để kiểm \(\tau\)

Xét **một ngày giả định riêng** có phân phối điều kiện, không cộng vào bảng 10 ngày ở mục 5:

| Nhu cầu \(Y\) (suất) | Xác suất giả định | \(F_Y(y)=P(Y\le y)\) |
| ---: | ---: | ---: |
| **80** | **10%** | **10%** |
| **100** | **20%** | **30%** |
| **120** | **40%** | **70%** |
| **140** | **30%** | **100%** |
| **Tổng** | **100%** | |

Vì \(F_Y(120)=70\%<88,24\%\), còn \(F_Y(140)=100\%\ge88,24\%\), lựa chọn theo critical fractile là:

\[
\boxed{q^*=140\ \text{suất}}.
\]

Kiểm expected mismatch cost cho một vài quyết định, dùng \(C_u=300.000\), \(C_o=40.000\) VND/suất:

| Capacity \(q\) | Các thành phần expected cost (triệu VND) | **Tổng kỳ vọng (triệu VND)** |
| ---: | --- | ---: |
| **100** | \(0,1(0,8)+0,4(6,0)+0,3(12,0)\) | **6,08** |
| **120** | \(0,1(1,6)+0,2(0,8)+0,3(6,0)\) | **2,12** |
| **130** | \(0,1(2,0)+0,2(1,2)+0,4(0,4)+0,3(3,0)\) | **1,50** |
| **140** | \(0,1(2,4)+0,2(1,6)+0,4(0,8)\) | **0,88** |
| **150** | Mọi mức demand đều dưới q, expected dư \(150-E[Y]=32\) suất | **1,28** |

Tính mean nhu cầu trong phân phối:

\[
E[Y]=80(0,1)+100(0,2)+120(0,4)+140(0,3)=\boxed{118}.
\]

**Point forecast trung bình 118** khác **quyết định cost-optimal 140** trong ví dụ độc lập này. Không có mâu thuẫn: chúng tối ưu **hai mục tiêu khác nhau**.

### Những điều kiện đang được giả định

- Distribution được biết/calibrated và giữ nguyên cho quyết định này.
- Một đơn vị capacity phục vụ đúng một demand unit.
- Chi phí tuyến tính và chỉ phát sinh theo mismatch.
- Không có chi phí cố định bật ca, không có spillover ngày sau, không có ảnh hưởng của quyết định lên demand.
- Không có hard safety constraint đòi bảo đảm phục vụ mọi trường hợp.

Nếu các giả định thay đổi, phải thiết kế lại tối ưu; **88,24% không phải khuyến nghị cố định áp mọi doanh nghiệp**.

## 15. Quan hệ với **pinball loss** cho quantile forecast

Với quantile level \(\tau\), đặt \(r=y-q\) và:

\[
\rho_\tau(r)=
\begin{cases}
\tau r,&r\ge0;\\
(1-\tau)(-r),&r<0.
\end{cases}
\]

Khi \(\tau=C_u/(C_u+C_o)\):

\[
\boxed{L(q,y)=(C_u+C_o)\rho_\tau(y-q)}.
\]

Vì vậy, nếu mục tiêu kinh doanh thực sự tuyến tính theo số suất thiếu/thừa và \(q\) là action capacity, **minimizing pinball loss ở \(\tau=88,24\%\)** tương đương **minimizing mismatch cost** sau nhân hằng số \(340.000\).

Khác với MAE:

- **MAE** cho thiếu một suất và thừa một suất cùng trọng số 1.
- **Pinball loss** ở quantile cao phạt thiếu nhiều hơn thừa.
- **Business loss** nhân quy đổi sang **VND** theo giả định kinh tế.
- **Risk constraint/guardrail** có thể không được mô tả đầy đủ bởi một scalar loss; cần đặt giới hạn riêng.

**Pinball loss là scoring rule cho phân vị**, không phải phép biến point forecast thành distribution đã được hiệu chỉnh. Một mô hình chỉ xuất \(\hat y\) trung tâm cộng buffer +10 có thể phù hợp trên 10 ngày nhưng **không được gọi là q88 calibrated** khi chưa kiểm coverage/conditional calibration.

## 16. Không khuyến nghị “cộng 10 cho mọi vùng, mọi mùa”

A+10 thấp loss nhất trong **bốn buffers mô phỏng** của bảng nhưng là một quy tắc rất thô. Nhu cầu có thể biến đổi theo:

- **Ngày trong tuần** (thứ Hai và thứ Sáu).
- **Loại tài sản**, giá trị thuê, kích cỡ cần giao.
- **Vùng**, quãng đường, giờ đóng kho.
- **Đối tác**, độ tin cậy listing và năng lực vận chuyển.
- **Ngày lễ hoặc campaign**, forecast variance tăng.
- **Quy mô nhu cầu**, lỗi ±10 suất có ý nghĩa khác nhau giữa nơi có 20 và 2.000 bookings.
- **Biến động chi phí** thuê ngoài, SLA hoặc availability của courier.

Nếu uncertainty tăng khi nhu cầu tăng (heteroscedastic), một buffer tuyệt đối 10 suất có thể **quá cao cho vùng nhỏ và quá thấp cho vùng lớn**. Cách tốt hơn thường là:

1. Dự báo **conditional distribution** hoặc quantile trực tiếp theo nhóm đủ dữ liệu.
2. Áp **\(C_u,C_o\)** hợp lệ theo thị trường, thời điểm, loại dịch vụ.
3. Chọn **feasible capacity** theo constraints.
4. Kiểm **cost-sensitive validation và calibration** trên tương lai chưa dùng để tune.
5. Cho phép **override có audit** khi gặp sự kiện bất thường hoặc rủi ro nghiêm trọng.

Nếu không đủ dữ liệu tin cậy cho quantile model, một buffer policy có điều kiện và được kiểm chứng **có thể là giải pháp tạm**, nhưng phải kèm alert về drift và quá tuổi dữ liệu.

## 17. Có nhiều cách đo mức độ đáp ứng — đừng đổi tên chúng

Trong ca, một suất phục vụ một eligible request và một ngày “đủ capacity” khi \(q_t\ge y_t\).

| Chỉ tiêu retrospective | Quyết định A | Quyết định B | A+10 |
| --- | ---: | ---: | ---: |
| Số ngày đủ capacity | **5/10** | **10/10** | **10/10** |
| Tổng suất thiếu | **45** | **0** | **0** |
| Tổng suất thừa | **35** | **190** | **90** |
| Tổng capacity đã chốt | **1.070** | **1.270** | **1.170** |
| Tổng nhu cầu thực | **1.080** | **1.080** | **1.080** |
| Nhu cầu có thể phục vụ theo mô hình \(\sum\min(q,y)\) | **1.035** | **1.080** | **1.080** |
| **Demand coverage theo suất** | **95,83%** | **100%** | **100%** |
| **Capacity utilization** | **96,73%** | **85,04%** | **92,31%** |

Công thức:

\[
\boxed{\mathrm{DemandCoverage}
=\frac{\sum_t\min(q_t,y_t)}{\sum_ty_t}.}
\]

\[
\boxed{\mathrm{CapacityUtilization}
=\frac{\sum_t\min(q_t,y_t)}{\sum_tq_t}.}
\]

Điểm khác nhau:

- **Số ngày đủ capacity** đo toàn bộ ngày, rất nhạy với chỉ một suất thiếu.
- **Demand coverage** đo tỷ lệ suất demand có thể được phục vụ.
- **Utilization** đo mức sử dụng capacity đã chuẩn bị.
- Những con số trên là **simulated potential**, không phải tỷ lệ actual deliveries đúng hạn, vì đơn có thể chậm vì những lý do khác dù capacity đủ.

A có utilization **cao hơn B** nhưng loss **cao hơn** vì thiếu suất đắt. Không ưu tiên max utilization như mục tiêu duy nhất nếu SLA nghiêm ngặt.

## 18. Cost per request và “regret” cần gắn đúng benchmark

Để chuẩn hóa một mức tổn thất giữa các kỳ có tổng nhu cầu khác nhau:

\[
\mathrm{MismatchCostPerRequest}
=\frac{\sum_tL(q_t,y_t)}{\sum_ty_t}.
\]

Trong ví dụ:

| Policy | Total mismatch loss | Cost / actual request |
| --- | ---: | ---: |
| **A** | 14.900.000 VND | **13.796,30 VND** |
| **B** | 7.600.000 VND | **7.037,04 VND** |
| **A+10** | 3.600.000 VND | **3.333,33 VND** |

Nếu so quyết định \(q\) với **oracle biết nhu cầu hoàn hảo trước**:

\[
\mathrm{OraclePolicy}:q_t^{oracle}=y_t,\quad
L(q_t^{oracle},y_t)=0.
\]

Khi đó **hindsight regret** bằng chính mismatch loss. Nhưng **oracle không khả thi** tại forecast origin, vì \(y_t\) tương lai chưa biết. Dùng oracle để đo upper bound của việc dự báo, **không** tuyên bố đội có thể thực tế làm tốt bằng 0.

Một benchmark **triển khai được** là policy đang vận hành, chẳng hạn số suất cố định 110/ngày hoặc model B, với snapshot forecast tương đương. Đánh giá **incremental benefit** cần so cost, service outcomes, intervention costs và rủi ro rollout — không chỉ oracle regret.

## 19. Kiểm độ nhạy với chi phí: thứ hạng có thể đảo

Thử một hợp đồng chi phí **khác hoàn toàn, vẫn là số hư cấu**:

\[
C_u'=50.000,\qquad C_o'=300.000
\quad(\mathrm{VND/suất}).
\]

| Policy | Under | Over | Loss với \(C_u=300k,C_o=40k\) | Loss với \(C_u'=50k,C_o'=300k\) |
| --- | ---: | ---: | ---: | ---: |
| **A** | 45 | 35 | **14,90m** | **12,75m** |
| **B** | 0 | 190 | **7,60m** | **57,00m** |
| **A+10** | 0 | 90 | **3,60m** | **27,00m** |

Tính ví dụ cho A theo chi phí mới:

\[
L_A'=45(50.000)+35(300.000)
=\boxed{12.750.000}.
\]

Còn B:

\[
L_B'=190(300.000)=\boxed{57.000.000}.
\]

**A tốt hơn B** trong chính kịch bản chi phí mới, ngược lại với kịch bản gốc.

### Ngưỡng chi phí khiến A/B đổi hạng trên cùng lịch sử

So A và B:

\[
45C_u+35C_o\quad \text{với}\quad190C_o.
\]

A rẻ hơn B khi:

\[
45C_u<155C_o
\Longleftrightarrow
\boxed{\frac{C_u}{C_o}<\frac{155}{45}\approx3,44}.
\]

Với tỷ lệ gốc **7,50**, B rẻ hơn A. Với tỷ lệ mới **\(50/300\approx0,17\)**, A rẻ hơn B. **Ngưỡng 3,44 phụ thuộc chính bộ 10 ngày và hai policies A/B**; không phải ngưỡng phổ quát cho bài toán điều phối.

## 20. Giá trị kinh doanh có thể bị đo sai nếu ước lượng \(C_u,C_o\) sai

Các bộ phận khác nhau có thể định nghĩa chi phí khác nhau:

| Thành phần | Có thể thuộc chi phí thiếu | Có thể thuộc chi phí thừa |
| --- | --- | --- |
| Phí điều phối/thuê ngoài khẩn cấp | Có, nếu thực tăng vì shortage | Không |
| SLA penalty nền tảng phải chịu | Có, theo hợp đồng | Không |
| Contribution margin mất từ đơn không được phục vụ | Có, nhưng phải ước lượng counterfactual và tránh trùng | Không |
| Phí đặt ca nhân lực không hủy được | Không nhất thiết | Có |
| Thuê xe/slot dư không dùng | Không | Có |
| Chi phí tiền thu hộ hoặc GBV | **Không tự là platform cost** | **Không** |
| Base delivery cost của suất phục vụ bình thường | Chỉ nếu action thay đổi chi phí cơ sở | Chỉ nếu action thay đổi chi phí cơ sở |
| Refund/compensation đã bao gồm trong SLA charge | Không cộng lần hai | Không |
| Chi phí pháp lý, an toàn, uy tín | Có thể là constraint riêng | Không nên ép hết thành VND tùy ý |

**Finance cần ký định nghĩa cost scope**: actual cost nào đã quan sát, estimate nào suy từ mẫu, khoản nào đã net reimbursements, đơn vị VND/suất, tháng giá áp dụng, phân khúc và mốc data-as-of.

Nếu chính sách mới làm khách **không đặt đơn** do hiển thị hết slot, demand quan sát \(y_t\) bị **censor bởi quyết định**. Khi đó dùng \(\max(y-q,0)\) từ số đã đặt có thể **đánh giá thấp nhu cầu thực và tổn thất của shortage**. Cần đo latent demand/cancellation/rejected attempts hoặc thiết kế thử nghiệm phù hợp.

## 21. Không được chọn buffer và chấm điểm cuối trên cùng dữ liệu

Trong ca, số 10 là **giá trị đem kiểm** bằng lịch sử 10 ngày; nó không được chỉ định sẵn từ một tập validation độc lập. Nếu thử b=0,1,2,...,30 và chọn b có loss nhỏ nhất trên cùng 10 ngày, ta đã **overfit policy** vào lỗi thực của 10 ngày.

**Cách phân chia đúng:**

1. **Train:** các ngày quá khứ để fit point/quantile model; mọi features phải có sẵn trước forecast origin.
2. **Validation/policy tuning:** các origin về sau, dùng để chọn mô hình, buffer, threshold, quantile và constraints.
3. **Final untouched test:** giai đoạn sau nữa, **không dùng để chọn bất kỳ hyperparameter/policy nào**; chỉ đo một lần với policy frozen.
4. **Rollout evaluation:** nếu chấp nhận dùng thật, theo dõi các quyết định/action, costs và service guardrails; cần thử nghiệm đối chứng nếu hành động có thể thay đổi demand/outcomes.

Không có quy tắc luôn phải chia 70/15/15 theo số dòng; chọn lịch phù hợp **lead time, mùa vụ, độ trễ ghi nhận outcome và độ dài dữ liệu**. Chỉ có 10 ngày như ca **không đủ để kết luận chính sách ổn định** qua lễ, thị trường khác hoặc mùa cao điểm.

### Không báo validation loss như final realized benefit

Bản demo có thể nói:

> “Trong 10 ngày hư cấu, lựa chọn A+10 cho *retrospective modeled mismatch cost* 3,60m VND, thấp nhất trong các policies được minh họa; cần đánh giá ngoài mẫu trước quyết định triển khai.”

Không được nói:

> “A+10 đã được chứng minh tiết kiệm 11,30m VND trong thực tế và sẽ tiếp tục như thế.”

## 22. Rolling-origin backtest đúng **thời điểm biết dữ liệu**

Trong dự báo nhu cầu ngày \(t\), cần chốt thông tin được phép sử dụng **tại 17:00 ngày làm việc trước**:

- Bookings lịch sử đã hoàn tất và ingest trước origin.
- Số lượng listing/partner/slots **đã xác nhận** tại origin.
- Lịch ngày trong tuần, ngày lễ được biết trước.
- Quảng cáo **đã lên kế hoạch trước origin**, không dùng actual impressions/spend ngày \(t\) khi chưa xảy ra.
- Giá/khuyến mãi đã công bố tại origin.
- Những event gần nhất có thể còn **late/pending**, cần `known_at` cutoff.

Backtest rolling-origin:

1. Chọn một loạt origin \(o_1<o_2<\cdots<o_k\).
2. Ở từng origin \(o\), build features chỉ từ \(\mathrm{known\_at}\le o\), với event-time và source completeness phù hợp.
3. Dự báo demand **ngày hoạt động kế tiếp**; lưu \(\hat y\) hoặc phân phối, `model_version`, `origin_at`.
4. Tại thời điểm freeze, policy tạo `capacity_committed` đúng constraints; **không được chỉnh lại bằng actual hôm sau**.
5. Khi \(y\) đã đủ maturity, đánh giá forecast metrics và cost, coverage, tail risk.
6. Chọn model/policy trên **validation origins**; giữ final test origins **chưa đụng**.
7. Với nhiều vùng/partner có khả năng tác động lẫn nhau, group theo cluster phù hợp để không giả độc lập tất cả ngày.

Một phép `train_test_split(shuffle=True)` trên hàng ngày thường là sai vì **phụ thuộc thời gian và rò thông tin tương lai**. Một lần “fit lại trên toàn dữ liệu rồi backtest trước đó” cũng không phản ánh dữ liệu được biết khi quyết định.

## 23. Kiểm forecast distribution: calibration quan trọng hơn một point đẹp

Nếu muốn quyết định theo \(Q_{0,8824}\), mô hình nên cung cấp **phân phối có điều kiện được hiệu chỉnh** hoặc quantiles có kiểm chứng.

Cần kiểm:

- **Quantile coverage:** tỷ lệ ngày actual \(y_t\le\hat q_{0,8824,t}\) trên future untouched observations, kèm sample size và CI phù hợp.
- **Conditional coverage:** theo ngày trong tuần, vùng, volume, cao điểm và ngày có chiến dịch; marginal 88% không bảo đảm mỗi phân khúc 88%.
- **Pinball loss:** khả năng dự báo đúng phân vị cost-sensitive.
- **Interval coverage/sharpness:** nếu báo P10/P90 hoặc P05/P95, kiểm percentiles không bị đảo và khoảng có đủ bao phủ actual.
- **Bias/drift:** nếu model dự báo thấp trong peak days, thiếu capacity dù MAE overall tốt.
- **Extreme tail:** rare surges có thể không xuất hiện trong một validation nhỏ.
- **Uncertainty about \(C_u,C_o\):** ngay cả distribution tốt cũng cho policy sai nếu finance cost estimates sai.

A+10 ở 10 ngày minh họa bao phủ **100%**, nhưng sample size 10 quá nhỏ và policy đã được lựa chọn trên dữ liệu này. Không được kết luận nó là **quantile forecast được calibrated 100% hoặc 88,24%**.

## 24. Kiểm chi phí theo nhóm: global MAE có thể che ngày quan trọng

Một MAE thấp ở các ngày bình thường có thể che các sai số lớn ở:

- **Ngày cao điểm/khuyến mãi**.
- **Đối tác giao tài sản kích thước lớn**, khó thay thế capacity.
- **Vùng xa hoặc cuối giờ đóng kho**, chi phí khẩn cấp cao.
- **Ngày có thời tiết xấu**, tỷ lệ chậm giao cao.
- **Mùa lễ**, demand distribution có tail dày.
- **Các khách có yêu cầu an toàn/tiếp cận đặc biệt**, cần constraints riêng.

Các phép phân tích tối thiểu:

\[
\mathrm{LossPerRequest}_{s}
=\frac{\sum_{t\in s}L_t}
{\sum_{t\in s}y_t},
\]

cùng số ngày, số requests, tổng cost, dưới/over, median/p95 per-day loss và tail scenario.

**Không gọi phân khúc có cost cao là do mô hình gây ra** nếu cost/rate cơ sở khác theo địa bàn hoặc mix dịch vụ. So trên **eligible opportunities cùng scope**, có policy cost thích hợp và chấp nhận confidence/sample size limitations.

## 25. Ràng buộc vận hành có thể làm quantile không thực hiện được

Trong thực tế, \(q\) không phải số bất kỳ:

| Ràng buộc | Ví dụ | Hệ quả |
| --- | --- | --- |
| **Capacity max** | Tối đa 170 suất/ngày | Cần clip/reallocate hoặc cảnh báo overflow |
| **Minimum shift** | Chỉ thuê theo block 5 suất | Round theo block và recompute cost |
| **Lead time** | Chốt nguồn lực trước 18:00 hôm trước | Không dùng forecast cập nhật 09:00 hôm sau để đánh giá quyết định |
| **Skills/asset handling** | Tài sản lớn cần loại xe và nhân lực khác | Forecast tổng có thể không đủ |
| **Partner-specific quotas** | Một đối tác giới hạn đơn tiếp nhận | Tối ưu phân bổ theo cụm, không chỉ tổng |
| **Budget ceiling** | Giới hạn chi phí nhân lực/thuê ngoài | Phân bổ tối ưu đa ngày, ưu tiên nhóm rủi ro |
| **Labor/safety** | Giờ làm tối đa, quy định nghỉ | Hard constraints độc lập penalty VND |
| **Inventory coupling** | Suất xe/nhân lực chuyển sang ngày tiếp theo | Mô hình nhiều kỳ/state-dependent |
| **Service-level floor** | SLA hoặc mức phục vụ tối thiểu | Constraint \(\mathrm{P}(Y\le q)\) hoặc tối ưu có guardrail |

Với nhiều ngày và tài nguyên chia sẻ, lựa chọn \(q_t\) theo quantile từng ngày **có thể không tối ưu toàn cục**. Cần bài toán scheduling, inventory, integer programming hoặc stochastic optimization, và nên báo **feasible alternative** khi quantile vượt capacity thực.

## 26. Không coi tối ưu cost là tối ưu giá trị tổng thể

Một policy có thể giảm mismatch penalty mà lại làm xấu:

- Customer wait time hoặc tỷ lệ hủy do hiển thị hết slot.
- Booking acceptance, GMV/GBV hoặc contribution margin.
- Partner cancellation, chất lượng giao và tỷ lệ tài sản hư hại.
- Công bằng giữa vùng/nhóm khách nếu suất giao bị dồn cho phân khúc nhiều tiền.
- An toàn và điều kiện làm việc của nhân viên.
- Chi phí thật của các ca phụ thuộc nhau hoặc hợp đồng thay đổi.
- Mức độ phức tạp và công vận hành mô hình.

Vì vậy **không thay mọi guardrail bằng một giá trị penalty 300.000 VND**. Safety, compliance, quyền lợi khách và cam kết bắt buộc cần **hard thresholds và chủ sở hữu phê duyệt riêng**.

Một đề xuất chỉ đáng tin khi metric mục tiêu rõ, loss được đối soát, policy khả thi và rủi ro chưa định lượng không bị bỏ qua.

## 27. Một framework quyết định: từ forecast tới hành động có bằng chứng

~~~mermaid
flowchart TD
    A["Câu hỏi vận hành: chốt bao nhiêu suất cho ngày mai?"]
    --> B["Xác định y, horizon, origin, capacity và lead time"]
    B --> C["Finance xác nhận chi phí thiếu/thừa và hard constraints"]
    C --> D["Forecast baseline, point, interval hoặc conditional quantiles"]
    D --> E["Rolling-origin train / validation, kiểm quality và calibration"]
    E --> F["Chọn policy q theo expected cost, guardrails, feasibility"]
    F --> G["Freeze policy và final untouched test"]
    G --> H{"Cost/risk vượt baseline với bất định phù hợp?"}
    H -->|Không| I["Giữ baseline, backfill hoặc nghiên cứu thêm"]
    H -->|Có| J["Staged rollout, theo dõi actual outcomes, drift và safety"]
    J --> K["Audit cost, restatement, retrain hoặc rollback có owner"]
~~~

**“Dùng dự báo để tối ưu quyết định”** không có nghĩa tự bật full automation ngay sau khi MAE tốt hơn một model cũ. Cần đánh giá cả **can thiệp vận hành**: policy có thực thi đúng số suất, chi phí có được ghi nhận, khách/đối tác có bị ảnh hưởng và signal có phản hồi ngược lên nhu cầu hay không.
## 28. Chất lượng dữ liệu: một loss đúng công thức vẫn có thể sai quyết định

| Điều cần kiểm | Vì sao | Gate nếu không đạt |
| --- | --- | --- |
| **Một request ID logic** | Retry/duplicate làm \(y_t\) phình | Dedup/canonicalize theo phiên bản |
| **Đúng cohort eligible dispatch** | Không phải mọi booking đều cần giao | Kiểm trạng thái đủ điều kiện trước freeze |
| **Actual đủ mature** | Chậm ingest làm underage giả thấp | Chỉ chấm final sau SLA nguồn |
| **Service calendar** | Ngày nghỉ và ca cuối tuần khác vùng | Đúng ngày hoạt động và timestamp |
| **Forecast origin** | Có thể dùng feature của ngày tương lai | `known_at <= origin_at` |
| **Prediction frozen** | Revised prediction sau actual làm MAE giả tốt | Immutable forecast version/id |
| **Action frozen** | Capacity quyết định phải được ghi trước target | Immutable decision snapshot |
| **Actual loss cost** | Co/Cu chỉ là giả định nếu không có ledger | Finance ký price book theo effective date |
| **Cost units** | Mỗi suất thiếu có thể phục vụ khẩn cấp | Tách source of mismatch, cost/slot |
| **Operational feasibility** | q>max slots hoặc sai skill type | Constraints/hard stops |
| **Policy selection leakage** | Buffer tune và report trên cùng test | Split theo chronology |
| **Different scope** | Model A dự báo vùng khác B | Cùng target rows, cùng horizon/cutoff |
| **Incident outcomes** | SLA, delay, complaints có thể đổi khi q đổi | Theo dõi guardrails và causal design |
| **Version** | Metric/cost/calendar đổi qua thời gian | Recompute/restate có audit |

Một forecast timestamp chỉ có ngày mà không có **origin/time-of-availability** không đủ chứng minh đó là dự báo được tạo trước khi hành động. Cần giữ **bằng chứng pipeline** về forecast version, model version và decision logging.

## 29. Tách cost model khỏi ghi nhận P&L và ROI

Để nói “sử dụng dự báo giảm chi phí”, hãy định nghĩa bảng đối soát:

| Lớp | Trường/tài liệu cần | Kết luận cho phép |
| --- | --- | --- |
| **Forecast errors** | `target_date, origin_at, y, prediction, model_version` | MAE/RMSE/bias/WAPE |
| **Policy simulation** | `q, under, over, Cu, Co, constraints` | Modeled counterfactual mismatch cost |
| **Decision recorded** | `capacity_committed, frozen_at, owner, override_reason` | Chính sách thực sự được sử dụng |
| **Operational actual** | `fulfilled, delayed, emergency_capacity, unused_slots` | Mức phục vụ và suất thực đã dùng |
| **Finance actual** | `incremental_labor, expedite_fees, penalties, reimbursements` | Actual incremental expense/revenue impact theo scope |
| **Evaluation design** | Control/treatment, eligibility, rollout plan | Incremental impact có thể gắn nhân quả nếu giả định hợp lệ |
| **Executive decision** | Expected value, uncertainty, hard constraints, owner | Tiếp tục/giới hạn/thử lại/dừng |

Chi phí \(\sum(C_uu+C_oo)\) là **mô hình minh họa**. Không ghi **11,30 triệu VND tiết kiệm** vào sổ tài chính chỉ vì mô phỏng cho A và A+10 chênh nhau 11,30 triệu. Có thể mọi yêu cầu thiếu vẫn được xử lý bằng on-call với phí thấp hơn giả định, hoặc action +10 gây chi phí fixed mà mô hình chưa tính.

**Hợp đồng metric phải ghi “modeled cost”, “observed finance cost” và “incremental causal impact” ở ba dòng riêng.**

## 30. Quy tắc sử dụng dự báo tùy mức bằng chứng

| Mức độ trưởng thành của forecast và cost model | Cách sử dụng hợp lý |
| --- | --- |
| **Thiếu actual/missing data lớn** | Dùng làm cảnh báo/điều tra, **không tự động chốt công suất** |
| **Có point forecast, MAE/bias ổn, chưa định giá loss** | Hỗ trợ con người lập kế hoạch, kết hợp SLA buffer do Operations phê duyệt |
| **Có cost estimates và đủ validation, chưa có calibrated distribution** | So candidate buffer policies, lưu giả định và confidence/sensitivity, staged approval |
| **Có calibrated conditional quantiles, cost/constraints đã ký** | Đề xuất capacity có mức độ tự động hóa theo policy/risk tier |
| **Final out-of-time test tốt và rollout an toàn** | Mở rộng từng giai đoạn, giám sát actual cost, drift và override |
| **Data incident/drift hoặc guardrail xấu** | Fallback sang baseline/điều phối thủ công, rollback có audit |

Đây là **khuyến nghị thiết kế quy trình**, không phải mô hình có thể triển khai trực tiếp nếu thiếu dữ liệu và phê duyệt. Cấp tự động hóa nên phụ thuộc cả **rủi ro đảo ngược quyết định, quyền lợi khách, pháp lý và khả năng rollback**.

## 31. Mẫu memo: chọn cách sử dụng dự báo dựa trên loss

> **Câu hỏi:** Nên dùng forecast nào để chốt số suất điều phối giao thuê cho ngày làm việc kế tiếp?  
> **Dữ liệu:** 10 ngày hư cấu 02–13/11/2026 của một vùng; 1.080 eligible dispatch requests; A/B là forecasts phát trước decision freeze, cùng target/horizon. Cost thiếu **300.000 VND/suất**, thừa **40.000 VND/suất**, capacity tối đa 170/ngày. Đây là **mô phỏng retrospective**, chưa có pilot hoặc actual cost ledger.  
> **Sai số dự báo:** A có **MAE 8**, RMSE 8,66, WAPE 7,41%; B có **MAE 19**, RMSE 19,62, WAPE 17,59%. A dự báo gần actual hơn.  
> **Chi phí quyết định:** Chốt \(q=A\) thiếu 45/thừa 35 → **14,90m VND** modeled mismatch cost. Chốt \(q=B\) thiếu 0/thừa 190 → **7,60m**. Thử policy \(q=A+10\) thiếu 0/thừa 90 → **3,60m**, dù MAE của action tăng từ 8 lên 9. Những khoản chênh **không phải measured savings**.  
> **Căn cứ kinh tế:** Tỷ lệ chi phí thiếu/thừa là **7,5:1**, cho critical fractile \(\tau=88,24\%\) nếu conditional demand distribution được calibrated và loss tuyến tính. Nên phát triển **cost-sensitive quantile forecast** thay vì luôn chốt capacity bằng mean point.  
> **Đề xuất:** Xem A+10 là **ứng viên thử nghiệm**, không mặc định triển khai. Rebuild rolling-origin validation, tune buffer trên validation, đo **untouched future test**, kiểm cost assumptions và constraints. Chạy pilot/rollout có guardrails về SLA, đơn bị chặn, partner quality, cost thực và safety; dùng fallback/manual override khi source lỗi hoặc drift.  
> **Giới hạn:** Chỉ 10 ngày, hiệu quả chọn buffer bị optimistic nếu dùng cùng dữ liệu tune/test; chưa có uncertainty distribution, phân đoạn, variance và bằng chứng can thiệp thay đổi hành vi khách.

### Một câu cho ban điều hành

**“Mô hình có MAE thấp nhất không nhất thiết tạo quyết định rẻ nhất; cần chấm cả forecast errors và chi phí thiếu/thừa của công suất được chốt, sau đó xác minh ngoài mẫu và khi triển khai.”**

## 32. Python/pandas: dữ liệu 10 ngày và các bất biến

Mã sau là **ví dụ tự chứa**, yêu cầu Python 3, pandas, NumPy; **không kết nối dữ liệu thực**.

~~~python
import numpy as np
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"
days = pd.date_range(
    "2026-11-02", "2026-11-13", freq="B", tz=TZ
)
assert len(days) == 10

d = pd.DataFrame({
    "actual_demand": [
        80, 100, 120, 90, 110, 130, 90, 120, 100, 140
    ],
    "forecast_A": [
        90, 95, 110, 100, 110, 120, 100, 110, 105, 130
    ],
    "forecast_B": [
        105, 115, 135, 115, 125, 145, 115, 135, 125, 155
    ],
}, index=days)

MAX_CAPACITY = 170
CU_VND = 300_000
CO_VND = 40_000

assert d.index.is_unique
assert d.index.tz is not None
assert d["actual_demand"].sum() == 1_080
assert d["forecast_A"].sum() == 1_070
assert d["forecast_B"].sum() == 1_270
assert (d >= 0).all().all()
assert d.notna().all().all()
assert (d[["forecast_A", "forecast_B"]] <= MAX_CAPACITY).all().all()

# Hypothetical choices; forecast_A remains the point prediction.
d["capacity_A"] = d["forecast_A"]
d["capacity_B"] = d["forecast_B"]
d["capacity_A_plus_5"] = np.minimum(
    MAX_CAPACITY, d["forecast_A"] + 5
)
d["capacity_A_plus_10"] = np.minimum(
    MAX_CAPACITY, d["forecast_A"] + 10
)
d["capacity_A_plus_15"] = np.minimum(
    MAX_CAPACITY, d["forecast_A"] + 15
)

assert d["capacity_A_plus_10"].sum() == 1_170
assert d["capacity_A_plus_10"].max() == 140
print(d)
~~~

Trong production, một bảng forecast cần thêm `forecast_id`, `generated_at`, `feature_data_as_of`, `prediction_target_date`, `model_version` và `decision_frozen_at` để chứng minh **không dùng thông tin tương lai**.

## 33. Python: tính MAE, RMSE, bias, WAPE đúng tên

~~~python
def forecast_diagnostics(actual, prediction):
    actual = np.asarray(actual, dtype=float)
    prediction = np.asarray(prediction, dtype=float)
    if len(actual) != len(prediction):
        raise ValueError("Different forecast/actual lengths")
    if len(actual) == 0 or not np.isfinite(actual).all():
        raise ValueError("Actual cannot be empty/missing")
    if not np.isfinite(prediction).all():
        raise ValueError("Missing/nonfinite forecasts")

    error = prediction - actual
    abs_error = np.abs(error)
    denom = np.abs(actual).sum()
    return {
        "MAE": float(abs_error.mean()),
        "RMSE": float(np.sqrt(np.mean(error**2))),
        "Bias_prediction_minus_actual": float(error.mean()),
        "WAPE": (
            float(abs_error.sum()/denom)
            if denom > 0 else np.nan
        ),
        "sum_abs_error": float(abs_error.sum()),
    }

forecast_A_quality = forecast_diagnostics(
    d["actual_demand"], d["forecast_A"]
)
forecast_B_quality = forecast_diagnostics(
    d["actual_demand"], d["forecast_B"]
)

assert np.isclose(forecast_A_quality["MAE"], 8.0)
assert np.isclose(forecast_A_quality["RMSE"], np.sqrt(75))
assert np.isclose(forecast_A_quality["Bias_prediction_minus_actual"], -1)
assert np.isclose(forecast_A_quality["WAPE"], 80/1_080)

assert np.isclose(forecast_B_quality["MAE"], 19)
assert np.isclose(forecast_B_quality["RMSE"], np.sqrt(385))
assert np.isclose(forecast_B_quality["Bias_prediction_minus_actual"], 19)
assert np.isclose(forecast_B_quality["WAPE"], 190/1_080)

print("A:", forecast_A_quality)
print("B:", forecast_B_quality)
~~~

**Không gọi `MAE(capacity_A_plus_10)` là MAE của mô hình A**; đó là sai số của **quyết định sau policy**, dù có thể tính bằng cùng hàm. Forecast model A vẫn có `MAE=8` trong ca.

## 34. Python: hàm loss, coverage, utilization và bảng so buffer

~~~python
def decision_metrics(actual, capacity,
                     cu_vnd=300_000, co_vnd=40_000):
    y = np.asarray(actual, dtype=float)
    q = np.asarray(capacity, dtype=float)
    if len(y) != len(q) or len(y) == 0:
        raise ValueError("Invalid shapes")
    if not (np.isfinite(y).all() and np.isfinite(q).all()):
        raise ValueError("Missing values: do not replace NA with zero")
    if (y < 0).any() or (q < 0).any():
        raise ValueError("Negative demand/capacity")
    if cu_vnd < 0 or co_vnd < 0:
        raise ValueError("Invalid economic costs")

    under = np.maximum(y-q, 0)
    over = np.maximum(q-y, 0)
    fulfilled = np.minimum(y,q)
    cost = under*cu_vnd + over*co_vnd

    return {
        "under_units": float(under.sum()),
        "over_units": float(over.sum()),
        "mismatch_cost_vnd": float(cost.sum()),
        "days_full_coverage": int((q >= y).sum()),
        "MAE_of_action": float(np.abs(q-y).mean()),
        "demand_coverage": (
            float(fulfilled.sum()/y.sum())
            if y.sum() > 0 else np.nan
        ),
        "capacity_utilization": (
            float(fulfilled.sum()/q.sum())
            if q.sum() > 0 else np.nan
        ),
        "cost_per_demand_request": (
            float(cost.sum()/y.sum())
            if y.sum() > 0 else np.nan
        ),
    }

choices = {
    "A": d["capacity_A"],
    "B": d["capacity_B"],
    "A+5": d["capacity_A_plus_5"],
    "A+10": d["capacity_A_plus_10"],
    "A+15": d["capacity_A_plus_15"],
    "fixed110": np.repeat(110, len(d)),
}

comparison = pd.DataFrame.from_dict({
    name: decision_metrics(d["actual_demand"], q)
    for name,q in choices.items()
}, orient="index")

expected_costs_vnd = {
    "A": 14_900_000,
    "B": 7_600_000,
    "A+5": 8_400_000,
    "A+10": 3_600_000,
    "A+15": 5_600_000,
    "fixed110": 24_600_000,
}

for name, expected in expected_costs_vnd.items():
    assert np.isclose(
        comparison.loc[name,"mismatch_cost_vnd"], expected
    )

assert comparison.loc["A","under_units"] == 45
assert comparison.loc["A","over_units"] == 35
assert comparison.loc["B","over_units"] == 190
assert comparison.loc["A+5","under_units"] == 20
assert comparison.loc["A+5","over_units"] == 60
assert comparison.loc["A+10","under_units"] == 0
assert comparison.loc["A+10","over_units"] == 90
assert comparison.loc["A+15","over_units"] == 140

assert comparison.loc["A","days_full_coverage"] == 5
assert comparison.loc["B","days_full_coverage"] == 10
assert comparison.loc["A+5","days_full_coverage"] == 6
assert comparison.loc["A+10","days_full_coverage"] == 10
assert comparison.loc["A+10","MAE_of_action"] == 9.0

assert np.isclose(
    comparison.loc["A","demand_coverage"], 1_035/1_080
)
assert np.isclose(
    comparison.loc["A+10","capacity_utilization"], 1_080/1_170
)
print(comparison)
~~~

**Lưu ý:** `expected_costs_vnd` là số đối soát từ dữ liệu hư cấu, không phải target để mô hình tối ưu cố đạt. Nếu thiếu một actual row hoặc chưa đủ maturity, hàm cố ý **raise error**, không tự coi thiếu dữ liệu là demand 0.

## 35. Python: quantile mục tiêu và expected cost trên phân phối rời rạc

~~~python
support = np.array([80,100,120,140], dtype=int)
probabilities = np.array([.10,.20,.40,.30], dtype=float)

assert np.isclose(probabilities.sum(),1.0)
assert (probabilities >= 0).all()
assert (np.diff(support) > 0).all()

tau = CU_VND/(CU_VND+CO_VND)
assert np.isclose(tau,15/17)
cdf = np.cumsum(probabilities)
ix = np.searchsorted(cdf,tau,side="left")
quantile_capacity = int(support[ix])
assert quantile_capacity == 140

def expected_mismatch_cost(q):
    shortage = np.maximum(support-q,0)
    excess = np.maximum(q-support,0)
    per_outcome = shortage*CU_VND + excess*CO_VND
    return float(np.dot(probabilities,per_outcome))

expected_costs = {
    int(q): expected_mismatch_cost(q)
    for q in [100,120,130,140,150]
}

assert np.isclose(expected_costs[100],6_080_000)
assert np.isclose(expected_costs[120],2_120_000)
assert np.isclose(expected_costs[130],1_500_000)
assert np.isclose(expected_costs[140],880_000)
assert np.isclose(expected_costs[150],1_280_000)

assert np.isclose(
    np.dot(support,probabilities),118
)
print("critical fractile:",tau)
print("recommended capacity under assumptions:",quantile_capacity)
print(expected_costs)
~~~

Đoạn này là **ví dụ phân phối xác suất riêng**. Không gộp expected costs tại đây vào tổng **14,90m/7,60m/3,60m** của ca 10 ngày, vì chúng trả lời hai bài tính khác nhau.

## 36. Python: pinball loss và so hai kịch bản cost policy

~~~python
def pinball_loss(y,q,tau):
    residual = np.asarray(y,dtype=float) - np.asarray(q,dtype=float)
    return np.maximum(tau*residual, (tau-1)*residual)

y = d["actual_demand"].to_numpy()
for policy_name in ["A","B","A+10"]:
    q = np.asarray(choices[policy_name],dtype=float)
    direct_cost = decision_metrics(y,q)["mismatch_cost_vnd"]
    via_pinball = (CU_VND+CO_VND)*pinball_loss(y,q,tau).sum()
    assert np.isclose(direct_cost,via_pinball)

reversed_costs = pd.DataFrame.from_dict({
    name: decision_metrics(
        d["actual_demand"],choices[name],
        cu_vnd=50_000, co_vnd=300_000
    )
    for name in ["A","B","A+10"]
},orient="index")

assert reversed_costs.loc["A","mismatch_cost_vnd"] == 12_750_000
assert reversed_costs.loc["B","mismatch_cost_vnd"] == 57_000_000
assert reversed_costs.loc["A+10","mismatch_cost_vnd"] == 27_000_000

cost_crossover_ratio = (190-35)/45
assert np.isclose(cost_crossover_ratio,155/45)
assert CU_VND/CO_VND > cost_crossover_ratio
assert 50_000/300_000 < cost_crossover_ratio

print("Loss via pinball equals direct loss under linear model.")
print(reversed_costs)
~~~

Điểm cần ghi nhớ: **pinball loss phù hợp với phân vị** nhưng `A+10` chưa được chứng minh là output của một **quantile model được calibrated**. Các kiểm tra trên chỉ xác nhận **phép tính toán học và chi phí trong mô hình hư cấu**.
## 37. R (base R): tự kiểm lại forecast errors và decision costs

Đoạn R sau **tự chứa**, không đọc tệp hoặc dữ liệu thật.

~~~r
date <- as.Date(c(
  "2026-11-02","2026-11-03","2026-11-04","2026-11-05",
  "2026-11-06","2026-11-09","2026-11-10","2026-11-11",
  "2026-11-12","2026-11-13"
))
actual <- c(80,100,120,90,110,130,90,120,100,140)
a <- c(90,95,110,100,110,120,100,110,105,130)
b <- c(105,115,135,115,125,145,115,135,125,155)
cu <- 300000
co <- 40000
stopifnot(length(date)==10L, length(unique(date))==10L,
          sum(actual)==1080,sum(a)==1070,sum(b)==1270)

forecast_metrics <- function(y,p) {
  e <- p-y
  c(MAE=mean(abs(e)),RMSE=sqrt(mean(e^2)),
    bias=mean(e),WAPE=sum(abs(e))/sum(abs(y)))
}
decision_metrics <- function(y,q,cu=300000,co=40000) {
  under <- pmax(y-q,0)
  over <- pmax(q-y,0)
  served <- pmin(y,q)
  c(under=sum(under),over=sum(over),
    loss=sum(cu*under+co*over),
    action_MAE=mean(abs(y-q)),
    full_days=sum(q>=y),
    demand_coverage=sum(served)/sum(y),
    utilization=sum(served)/sum(q))
}

qA <- a
qB <- b
q5 <- pmin(170,a+5)
q10 <- pmin(170,a+10)
q15 <- pmin(170,a+15)

fa <- forecast_metrics(actual,a)
fb <- forecast_metrics(actual,b)
mA <- decision_metrics(actual,qA)
mB <- decision_metrics(actual,qB)
m5 <- decision_metrics(actual,q5)
m10 <- decision_metrics(actual,q10)
m15 <- decision_metrics(actual,q15)

stopifnot(
  isTRUE(all.equal(fa["MAE"],8)),
  isTRUE(all.equal(fb["MAE"],19)),
  isTRUE(all.equal(fa["RMSE"],sqrt(75))),
  isTRUE(all.equal(fb["RMSE"],sqrt(385))),
  mA["under"]==45,mA["over"]==35,mA["loss"]==14900000,
  mB["under"]==0,mB["over"]==190,mB["loss"]==7600000,
  m5["loss"]==8400000,
  m10["under"]==0,m10["over"]==90,m10["loss"]==3600000,
  m15["loss"]==5600000,
  mA["full_days"]==5,m10["full_days"]==10,
  m10["action_MAE"]==9
)
print(data.frame(date,actual,forecast_A=a,forecast_B=b,
                 committed_A_plus_10=q10))
print(rbind(A=mA,B=mB,A_plus_5=m5,
            A_plus_10=m10,A_plus_15=m15))
~~~

**Không gọi `mean(q-y)` của A+10 là bias của model A**: model A là point forecast \(a\), A+10 là action. Với dữ liệu có `NA`, cần kiểm source completeness; đừng bật `na.rm=TRUE` rồi chấm mỗi mô hình trên một tập ngày khác nhau.

## 38. R: phân vị chi phí và thử kịch bản đảo chiều

~~~r
support <- c(80,100,120,140)
prob <- c(.10,.20,.40,.30)
stopifnot(isTRUE(all.equal(sum(prob),1)))
tau <- cu/(cu+co)
q_star <- support[which(cumsum(prob)>=tau)[1]]

expected_cost <- function(q) {
  sum(prob*(cu*pmax(support-q,0)+co*pmax(q-support,0)))
}
candidates <- sapply(c(100,120,130,140,150),expected_cost)
stopifnot(
  isTRUE(all.equal(tau,15/17)),
  q_star==140,
  isTRUE(all.equal(unname(candidates),
                   c(6080000,2120000,1500000,880000,1280000)))
)

rA <- decision_metrics(actual,qA,cu=50000,co=300000)
rB <- decision_metrics(actual,qB,cu=50000,co=300000)
r10 <- decision_metrics(actual,q10,cu=50000,co=300000)
stopifnot(
  rA["loss"]==12750000,
  rB["loss"]==57000000,
  r10["loss"]==27000000
)
print(list(quantile_target=tau,recommended_q=q_star,
           expected_costs=candidates,
           reverse_cost_policy=c(A=rA["loss"],B=rB["loss"],
                                 A_plus_10=r10["loss"])))
~~~

**Các số là kết quả của giả định**, không phải bằng chứng phân phối nhu cầu thật được calibrated. Ví dụ phân phối ở mục 14 độc lập với ca 10 ngày.

## 39. PostgreSQL: so chi phí ba quyết định từ `VALUES`

Truy vấn SQL **tự chứa trên số liệu hư cấu**:

~~~sql
WITH day_data (service_day,actual,forecast_a,forecast_b) AS (
    VALUES
      (DATE '2026-11-02',80,90,105),
      (DATE '2026-11-03',100,95,115),
      (DATE '2026-11-04',120,110,135),
      (DATE '2026-11-05',90,100,115),
      (DATE '2026-11-06',110,110,125),
      (DATE '2026-11-09',130,120,145),
      (DATE '2026-11-10',90,100,115),
      (DATE '2026-11-11',120,110,135),
      (DATE '2026-11-12',100,105,125),
      (DATE '2026-11-13',140,130,155)
),
decisions AS (
    SELECT service_day,actual,'A' AS policy,
           forecast_a AS capacity FROM day_data
    UNION ALL
    SELECT service_day,actual,'B',
           forecast_b FROM day_data
    UNION ALL
    SELECT service_day,actual,'A+10',
           LEAST(170,forecast_a+10) FROM day_data
),
day_loss AS (
    SELECT service_day,actual,policy,capacity,
           GREATEST(actual-capacity,0) AS under_units,
           GREATEST(capacity-actual,0) AS over_units
    FROM decisions
)
SELECT
    policy,COUNT(*) AS days,
    SUM(actual) AS total_actual,
    SUM(capacity) AS total_capacity,
    SUM(under_units) AS under_units,
    SUM(over_units) AS over_units,
    300000::bigint*SUM(under_units)
       +40000::bigint*SUM(over_units) AS modeled_loss_vnd,
    ROUND(AVG(ABS(capacity-actual)::numeric),2)
       AS action_mae,
    COUNT(*) FILTER (WHERE capacity >= actual)
       AS days_fully_covered
FROM day_loss
GROUP BY policy
ORDER BY modeled_loss_vnd;
~~~

| Policy | Under | Over | Action MAE | Modeled loss VND | Fully-covered days |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A+10** | **0** | **90** | **9** | **3.600.000** | **10** |
| **B** | **0** | **190** | **19** | **7.600.000** | **10** |
| **A** | **45** | **35** | **8** | **14.900.000** | **5** |

**Chỉ có thể kết luận trên mười dòng hư cấu**; muốn đánh giá production cần prediction frozen, target có đủ maturity, finance cost version và đúng decision logs.

## 40. PostgreSQL: tìm candidate buffers và phân vị của ví dụ rời rạc

Đây là một truy vấn SQL **độc lập** cho bốn buffer của mô hình A:

~~~sql
WITH input (actual,pred_a) AS (
    VALUES (80,90),(100,95),(120,110),(90,100),(110,110),
           (130,120),(90,100),(120,110),(100,105),(140,130)
),
buffer AS (
    SELECT generate_series(0,15,5)::integer AS b
),
loss_rows AS (
    SELECT
      b.b,input.actual,
      LEAST(170,input.pred_a+b.b) AS capacity
    FROM input CROSS JOIN buffer AS b
)
SELECT
    b AS buffer_units,
    SUM(GREATEST(actual-capacity,0)) AS under_units,
    SUM(GREATEST(capacity-actual,0)) AS over_units,
    ROUND(AVG(ABS(capacity-actual)::numeric),2) AS action_mae,
    300000::bigint*SUM(GREATEST(actual-capacity,0))
    +40000::bigint*SUM(GREATEST(capacity-actual,0))
      AS modeled_loss_vnd
FROM loss_rows
GROUP BY b
ORDER BY modeled_loss_vnd,buffer_units;
~~~

Bảng kết quả sắp theo loss: **+10: 3,60m; +15: 5,60m; +5: 8,40m; +0: 14,90m**. Đây là ranking để giải thích logic, **không đủ cơ sở chọn buffer trên future test nếu đã dùng chính 10 ngày để tune**.

SQL tìm phân vị:

~~~sql
WITH distribution (demand,p) AS (
    VALUES (80,0.10::numeric),(100,0.20::numeric),
           (120,0.40::numeric),(140,0.30::numeric)
),
cumulative AS (
    SELECT demand,
           SUM(p) OVER (
             ORDER BY demand
             ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
           ) AS cdf
    FROM distribution
)
SELECT demand AS optimal_capacity_under_assumptions
FROM cumulative
WHERE cdf>=300000.0/(300000.0+40000.0)
ORDER BY demand ASC
LIMIT 1;
~~~

Kết quả **140 suất**, dưới giả định chi phí tuyến tính, xác suất đã biết và không có coupling giữa ngày.

## 41. Dữ liệu vận hành: phải lưu dự báo, quyết định và actual riêng

Một thiết kế **minh họa**, không khẳng định tên bảng nào đang tồn tại:

| Nguồn | Grain/key | Trường cần cho đánh giá |
| --- | --- | --- |
| `eligible_dispatch_requests` | `request_id` | `service_day, region, eligible_at, request_version` |
| `daily_target_actuals` | `region × service_day × snapshot_version` | `demand, is_complete, data_as_of` |
| `frozen_predictions` | `forecast_id × version` | `origin_at, target_day, model_version, point, quantiles, feature_known_at` |
| `frozen_capacity_actions` | `decision_id` | `forecast_id, decided_at, frozen_at, capacity, policy_id, override_reason` |
| `unit_cost_policy` | `region × effective_window × cost_version` | `Cu, Co, currency, finance_owner` |
| `delivery_outcomes` | `region × service_day × snapshot_version` | `fulfilled, late, emergency, idle, canceled, safety_issues` |
| `finance_cost_items` | `cost_item_id` | `decision_id, cost_type, amount_vnd, posted_at, reversal_of` |

**Không JOIN raw requests × raw forecast versions × raw finance lines rồi SUM**: một ngày có nhiều forecast versions và nhiều cost items nên khoản tiền dễ bị nhân. Chỉ dùng **đúng forecast đã freeze** của từng quyết định; aggregate cost theo `decision_id` rồi đối soát.

Ví dụ kiểm tra thời điểm nếu các bảng gợi ý tồn tại:

~~~sql
SELECT
    a.decision_id, a.decided_at, a.frozen_at,
    p.forecast_id, p.origin_at, p.feature_known_at
FROM frozen_capacity_actions AS a
JOIN frozen_predictions AS p ON p.forecast_id=a.forecast_id
WHERE p.origin_at > a.frozen_at
   OR p.feature_known_at > p.origin_at
   OR a.decided_at > a.frozen_at;
~~~

Các kết quả trả về là **cờ cần điều tra** về thời gian, không phải chứng cứ hoàn chỉnh của leakage. Không có row trả về **cũng chưa chứng minh** feature lineage hay model training đều không dùng tương lai.

**Chặn final scoring nếu `daily_target_actuals.is_complete=FALSE`**. Không `COALESCE(demand,0)` để làm đẹp chart vì ngày mất nguồn có thể khiến buffer policy trông tệ hoặc tốt giả.

## 42. Dashboard hai trục: forecast quality và decision quality

| Lớp | Đặt trên dashboard | Thông điệp |
| --- | --- | --- |
| **Forecast quality** | MAE/RMSE/bias/WAPE, sample size, completeness | A gần demand hơn B |
| **Uncertainty** | P10/P50/P90, quantile/pinball score, calibration, tail | Point error không đủ cho cost bất đối xứng |
| **Action** | Capacity, buffer/quantile, constraints, override, policy version | q không nhất thiết là point forecast |
| **Modeled decision loss** | Shortage, excess, Cu/Co, total/per-demand cost | A+10 có apparent 3,60m trên bảng |
| **Operations actual** | Delay, accepted/blocked requests, emergency capacity, idle labor | Có đạt service quality không? |
| **Finance actual** | Expense ledger, reimbursement, intervention cost | Cost thật có khác giả định không? |
| **Guardrails** | Customer/partner outcomes, safety, cancellations | Không đánh đổi nghĩa vụ bắt buộc |
| **Governance** | As-of, model drift, sample size, fallback actions | Có nên tiếp tục automation? |

Báo cáo chỉ nêu “MAE cải thiện” dễ che **chi phí shortage tăng**; báo cáo chỉ nêu “modeled savings” lại có thể bỏ qua **quality, actual cost và rủi ro an toàn**. Hai lớp số phải hiển thị song song.

## 43. Sai lầm dễ gặp khi chuyển forecast thành quyết định

| Sai lầm | Rủi ro | Khắc phục |
| --- | --- | --- |
| Chọn A vì MAE thấp nhất mà không xem Cu/Co | Thiếu suất đắt | Đánh giá decision loss |
| Xóa B vì bias dự báo cao | Có thể B rẻ hơn theo risk asymmetric | Giữ scoring đa mục tiêu |
| Gọi A+10 là mô hình khác đã cải thiện forecast | Policy bị lẫn với model | Lưu forecast và action riêng |
| Gọi 11,30m simulated difference là tiết kiệm thật | Chưa có finance ledger/counterfactual | Pilot và kiểm actual |
| Dùng 10/10 ngày đủ để tuyên bố 100% SLA | Sample nhỏ và policy đã được lựa chọn | Untouched future test/tail |
| Lấy GBV thuê làm shortage cost | Tiền thu hộ không là margin nền tảng | Contribution/real incremental costs |
| Double count SLA compensation và expedite fee | Inflated Cu | Cost-item audit |
| Gắn Cu/Co chung cho mọi vùng và mùa | Bối cảnh cost khác | Effective cost version |
| Áp \(\tau=88,24\%\) như universal model accuracy | Quantile level phụ thuộc ratio cost | Recompute target/tail calibration |
| Buffer +10 cố định ở mọi quy mô | Heteroscedastic demand | Conditional quantiles/segments |
| Tune buffer trên final test | Optimistic policy loss | Separate validation/test |
| Dùng features tạo sau forecast origin | Look-ahead leakage | Known-at-origin cutoff |
| Dùng actual incomplete khi tính loss | Chấm score sai | Mature/quality gate |
| Raw join nhiều dự báo/finance line | Nhân amount | Freeze ID và aggregate grain |
| Random split time series | Leakage thời gian | Rolling-origin backtesting |
| Bỏ p95/day hoặc rare surges | Tail risk lớn | P95/expected-shortfall scenarios |
| q vượt capacity/labor limits | Đề xuất không thực hiện được | Feasible optimizer/manual override |
| Chỉ tối ưu VND và bỏ safety | Có thể gây hại nghiêm trọng | Hard guardrails |
| Dùng oracle \(q=y\) làm benchmark khả thi | Biết trước tương lai | So với deployable baseline |
| Coi rollout không ảnh hưởng demand | Demand bị censored theo availability | Log attempts/rejected/cancelled |
| Bỏ override logs | Không tái lập hành động | Decision audit/provenance |
| Tiếp tục automation khi drift/outage | Nguy cơ đứt SLA | Fallback, rollback, owners |
## 44. Bài tập thực hành: chọn cách dùng dự báo theo chi phí

**Chỉ dùng bộ dữ liệu 10 ngày ở mục 5** cho các câu A–B: actual \([80,100,120,90,110,130,90,120,100,140]\), A \([90,95,110,100,110,120,100,110,105,130]\), B \([105,115,135,115,125,145,115,135,125,155]\). \(C_u=300.000\) VND/suất thiếu, \(C_o=40.000\) VND/suất thừa; tối đa 170 suất/ngày. Phân phối rời rạc ở mục 14 dùng **riêng cho phần C**. Đừng xem đáp án ở mục 45 trước khi giải.

### A. Forecast target và sai số dự báo

1. Target \(y_t\) trong ca là gì, đơn vị nào? Nó có đồng nghĩa mọi booking requests hoặc GBV không?
2. Phân biệt `forecast_origin`, `decision_freeze` và `target_service_day`.
3. Có bao nhiêu ngày hoạt động, tổng nhu cầu thực và capacity tối đa/ngày?
4. Tính tổng dự báo của A và B, so với tổng actual.
5. Với dấu \(e_t=q_t-y_t\), \(e_t<0\) là thiếu hay thừa? Viết \(u_t,o_t\).
6. Ngày 02/11, nếu chọn \(q_A=90\) với actual 80, thiếu/thừa bao nhiêu và cost bao nhiêu?
7. Ngày 03/11, nếu chọn \(q_A=95\) với actual 100, cost bao nhiêu?
8. Ngày 04/11, nếu chọn \(q_A=110\) với actual 120, cost bao nhiêu?
9. Tính tổng under và over units nếu capacity bằng forecast A.
10. Tính tổng under và over units nếu capacity bằng forecast B.
11. Tính MAE và RMSE của point forecast A.
12. Tính MAE và RMSE của point forecast B.
13. Tính bias (prediction − actual) của A và B; tại sao bias nhỏ chưa đủ?
14. Tính WAPE của A và B, dùng 1.080 làm tổng actual.
15. Theo MAE/RMSE/WAPE, forecast nào chính xác hơn? Có phải policy của nó tự động rẻ hơn không?

### B. Chi phí quyết định và chính sách buffer

16. Viết công thức \(L_t\) cho underage/overage theo \(C_u,C_o\).
17. Tính loss mô phỏng 10 ngày cho chính sách \(q=A\).
18. Tính loss mô phỏng 10 ngày cho \(q=B\).
19. Chênh loss của A so với B bằng bao nhiêu? Dùng từ “realized savings” có đúng không?
20. Với chính sách \(q=A+10\), viết danh sách 10 lỗi có dấu \(q-y\), under và over tổng.
21. Tính loss của \(q=A+10\).
22. Với \(q=A+5\), tính under, over, MAE của action và loss.
23. Với \(q=A+15\), tính under, over và loss.
24. Loss của A+10 thấp hơn A bao nhiêu theo bảng? Vì sao chưa được gọi là tiết kiệm thực?
25. A+10 có MAE của action bằng bao nhiêu? MAE của **forecast model A** có thay đổi không?
26. Số ngày đủ capacity của A, B và A+10 lần lượt bao nhiêu?
27. Tính tỷ lệ **demand coverage theo số suất** của A.
28. Tính **capacity utilization** của B và A+10.
29. Tính **modeled mismatch cost per actual request** của A, B, A+10.
30. Nếu dùng chính sách cố định 110 suất/ngày, tính under, over và loss.

### C. Phân vị, chi phí thay đổi và đánh giá chính sách

31. Tính critical fractile \(\tau=C_u/(C_u+C_o)\), giải thích ý nghĩa.
32. Với phân phối riêng \(Y=80,100,120,140\) và xác suất \(0,1;0,2;0,4;0,3\), tính \(E[Y]\).
33. Tìm phân vị nhỏ nhất có \(F_Y(q)\ge\tau\), giải thích vì sao không là mean 118.
34. Theo phân phối phần C, expected mismatch cost nếu chọn \(q=120\) là bao nhiêu?
35. Expected mismatch cost nếu chọn \(q=140\) là bao nhiêu? Chênh với \(q=120\)?
36. Viết quan hệ giữa asymmetric business loss và pinball loss tại \(\tau\).
37. Nếu chi phí thay bằng \(C_u'=50.000\), \(C_o'=300.000\), loss A/B/A+10 là bao nhiêu?
38. Trên bộ 10 ngày, tìm ngưỡng \(C_u/C_o\) để A rẻ hơn B.
39. Tại sao kết luận chọn A/B có thể đảo khi chi phí hoặc điều kiện hợp đồng đổi?
40. Oracle hindsight chọn \(q_t=y_t\) có loss bằng 0. Vì sao không được dùng làm benchmark vận hành có thể triển khai?

### D. Kiểm chứng, giới hạn và memo

41. Vì sao chọn buffer +10 vì thấy tốt trên chính bảng 10 ngày rồi báo loss này như final test là **policy selection leakage**?
42. Nêu ba loại thời điểm cần lưu để chắc chắn forecast/action không dùng thông tin tương lai.
43. Một policy đủ capacity **10/10 ngày** trên bảng minh họa có chứng minh service level tương lai 100% hoặc quantile 88,24% calibrated không? Cần kiểm gì thêm?
44. Liệt kê bốn kiểm soát dữ liệu/chi phí và ba guardrails khi đưa quyết định capacity vào thực tế.
45. Viết memo **150–220 từ** gửi Product/Operations/Finance: forecast accuracy vs decision cost, policy được khuyến nghị thử, nguồn bất định, kế hoạch kiểm chứng và điều kiện dừng/rollback.

## 45. Tự đối chiếu 45 bài tập

1. \(y_t\) là **số yêu cầu giao thuê đủ điều kiện cần một suất trong ngày hoạt động**, đơn vị suất/yêu cầu; không phải mọi booking requests, không là GBV hoặc doanh thu.
2. `origin` là lúc tạo forecast với features đã biết; `freeze` là lúc chốt q; `target_service_day` là ngày thực hiện/ngày có actual. Trong ca origin 17:00, freeze 18:00 ngày làm việc trước.
3. **10 ngày hoạt động**, actual tổng **1.080 suất**, max feasible capacity **170 suất/ngày**.
4. A **1.070**, B **1.270**; so actual 1.080 thì A tổng thấp hơn **10**, B tổng cao hơn **190**.
5. \(e=q-y<0\) là **thiếu**; \(u=\max(y-q,0)\), \(o=\max(q-y,0)\).
6. **Thừa 10, thiếu 0**, loss \(10(40.000)=\boxed{400.000\ \mathrm{VND}}\).
7. **Thiếu 5** → \(5(300.000)=\boxed{1.500.000\ \mathrm{VND}}\).
8. **Thiếu 10** → \(10(300.000)=\boxed{3.000.000\ \mathrm{VND}}\).
9. A **45 suất thiếu**, **35 suất thừa**.
10. B **0 thiếu**, **190 thừa**.
11. A **MAE 8**, **RMSE \(\sqrt{75}\approx8,66\)** suất/ngày.
12. B **MAE 19**, **RMSE \(\sqrt{385}\approx19,62\)** suất/ngày.
13. A **−1 suất/ngày**, B **+19 suất/ngày**. A gần bias 0 vì thiếu và thừa triệt tiêu về dấu; điều đó không làm shortage cost thấp.
14. A \(80/1.080=\boxed{7,41\%}\); B \(190/1.080=\boxed{17,59\%}\).
15. **A** gần actual hơn theo cả ba metrics; nhưng khi \(C_u=300k>C_o=40k\), capacity \(q=A\) vẫn có loss cao hơn B.
16. \(\boxed{L_t=300.000\max(y_t-q_t,0)+40.000\max(q_t-y_t,0)}\).
17. \(45(300.000)+35(40.000)=\boxed{14.900.000\ \mathrm{VND}}\).
18. \(190(40.000)=\boxed{7.600.000\ \mathrm{VND}}\).
19. \(14,90-7,60=\boxed{7,30\ \mathrm{triệu\ VND}}\) modeled difference, **không** là realized savings hay causal lift.
20. \([20,5,0,20,10,0,20,0,15,0]\), under **0**, over **90**.
21. \(90(40.000)=\boxed{3.600.000\ \mathrm{VND}}\).
22. A+5 under **20**, over **60**, MAE action \((20+60)/10=\boxed{8}\), loss \(20(300.000)+60(40.000)=\boxed{8.400.000}\).
23. A+15 under **0**, over **140**, loss \(140(40.000)=\boxed{5.600.000}\).
24. \(14,90-3,60=\boxed{11,30\ \mathrm{triệu}}\) modeled; chưa được thử nghiệm thật, buffer đã được so trên cùng lịch sử, giả định chi phí có thể sai.
25. MAE of action A+10 \(90/10=\boxed{9}\); **forecast A giữ MAE 8** vì point forecast không đổi.
26. A **5/10**, B **10/10**, A+10 **10/10** ngày đủ capacity trên ca.
27. \((1.080-45)/1.080=1.035/1.080\approx\boxed{95,83\%}\) demand units có thể phục vụ.
28. B \(1.080/1.270\approx\boxed{85,04\%}\); A+10 \(1.080/1.170\approx\boxed{92,31\%}\).
29. A \(14.900.000/1.080\approx\boxed{13.796,30}\); B \(7.600.000/1.080\approx\boxed{7.037,04}\); A+10 \(3.600.000/1.080\approx\boxed{3.333,33}\) VND/actual request.
30. Fixed 110/ngày: under **70**, over **90**, loss \(70(300k)+90(40k)=\boxed{24.600.000}\).
31. \(300.000/(300.000+40.000)=15/17\approx\boxed{88,24\%}\). Trong mô hình loss tuyến tính, đây là target quantile demand cho capacity, không phải accuracy.
32. \(80(0,1)+100(0,2)+120(0,4)+140(0,3)=\boxed{118}\).
33. \(F(120)=70\%<88,24\%\), \(F(140)=100\%\ge88,24\%\), nên **\(q^*=140\)**. Mean tối ưu squared error trong một số điều kiện, còn quantile tối ưu cost bất đối xứng ở đây.
34. \(0,1(1,6m)+0,2(0,8m)+0,3(6m)=\boxed{2.120.000\ \mathrm{VND}}\).
35. \(0,1(2,4m)+0,2(1,6m)+0,4(0,8m)=\boxed{880.000}\). Thấp hơn q120 **1.240.000 VND** theo giả định.
36. Với \(\tau=C_u/(C_u+C_o)\), \(\boxed{L(q,y)=(C_u+C_o)\rho_\tau(y-q)}\).
37. A **12.750.000**, B **57.000.000**, A+10 **27.000.000 VND**. Thứ hạng phụ thuộc cost regime.
38. A rẻ hơn B khi \(45C_u+35C_o<190C_o\) → \(\boxed{C_u/C_o<155/45\approx3,44}\); bằng nhau ở ngưỡng.
39. Cu/Co có thể đổi theo SLA/region/contract/season; cost scope, constraints, distribution và demand feedback cũng có thể thay, nên tối ưu cũ không chuyển nguyên sang môi trường khác.
40. Oracle biết trước \(y_t\) và chốt \(q=y\), chỉ cho **hindsight lower bound 0**, không khả thi tại forecast origin khi tương lai chưa xảy ra. So thêm deployable baseline.
41. Chọn buffer tối ưu bằng loss của 10 ngày rồi báo loss trên chính 10 ngày là **tune/test overlap**, gây selection optimism; dùng validation để tune, final untouched future test để chấm.
42. Tối thiểu **`origin_at`, `decision_frozen_at`, `target_service_day`**, thêm **`feature_known_at`/as-of** và outcome maturity nếu muốn audit đầy đủ.
43. **Không**. 10 ngày quá ít và buffer được lựa chọn trên cùng dữ liệu; kiểm rolling-origin untouched test, quantile coverage/pinball, tail by segment và CI/maturity phù hợp.
44. Dữ liệu/chi phí ví dụ: unique eligible request IDs, forecast version frozen, target `is_complete`, finance cost-item reconciliation, cost policy effective window và feasible q. Guardrails: on-time SLA, booking acceptance/blocked demand, partner/courier safety, complaints hoặc excessive overtime.
45. Memo đạt nếu nêu target 10 ngày/1.080 demand, A **MAE 8** vs B **19**, A loss **14,90m** vs B **7,60m**; buffer A+10 có modeled loss **3,60m**, \(\tau\approx88,24\%\) giả định; **không gọi chênh là realized saving**. Đề xuất thử A+10 hoặc calibrated conditional quantile sau train/validation/test đúng thời gian; đối chiếu chi phí với Finance, constraints với Ops; monitor SLA, blocked demand, safety/drift và rollback khi quality fail.

## 46. Checklist trước khi khuyến nghị sử dụng dự báo

~~~text
ĐẶT BÀI TOÁN
[ ] Xác định hành động cụ thể: q suất điều phối chốt trước 18:00.
[ ] Target eligible dispatch requests, không trộn mọi booking/GBV.
[ ] Grain đúng ngày hoạt động x vùng, timezone Asia/Ho_Chi_Minh.
[ ] Một slot xử lý một request chỉ là giả định đã nêu.
[ ] Chốt forecast origin, horizon, lead time và constraints 0..170.

DỮ LIỆU VÀ FORECAST
[ ] Actual/y có unique request IDs, date đúng và đủ mature.
[ ] Không dùng dữ liệu tạo hoặc ingest sau origin làm features.
[ ] Forecast frozen có model_version, origin_at, known_at.
[ ] Action frozen có forecast ID, policy version và override reason.
[ ] Test và validation không dùng lẫn để chọn buffer.
[ ] Có baseline triển khai được, không chỉ oracle hindsight.

FORECAST QUALITY
[ ] A total 1070, actual1080, MAE8, RMSE~8.66, bias-1, WAPE7.41%.
[ ] B total1270, MAE19, RMSE~19.62, bias+19, WAPE17.59%.
[ ] WAPE có mẫu số >0 và không bỏ qua days có zero thật.
[ ] Accuracy và business cost được đánh giá riêng.
[ ] Quantile/interval phải kiểm pinball/coverage, không suy từ MAE.
[ ] Tail risk và segment calibration được xem xét.

COST POLICY / DECISION
[ ] Cu=300k VND/short slot, Co=40k VND/excess slot được Finance duyệt.
[ ] Không dùng GBV hoặc pass-through làm chi phí platform.
[ ] Không double count SLA/expedite/actual expense.
[ ] Under=max(y-q,0), over=max(q-y,0).
[ ] A under45 over35 -> modeled loss14.90m.
[ ] B under0 over190 -> modeled loss7.60m.
[ ] A+5 under20 over60 -> modeled loss8.40m.
[ ] A+10 under0 over90 -> modeled loss3.60m.
[ ] A+15 under0 over140 -> modeled loss5.60m.
[ ] Cost A-to-A+10 difference11.30m chỉ là simulated.
[ ] Action A+10 MAE9 khác forecast A MAE8.
[ ] Critical fractile Cu/(Cu+Co)=88.24% dưới linear cost assumptions.
[ ] Không gọi A+10 là quantile forecast calibrated khi chưa đo.
[ ] Kiểm độ nhạy đảo costs Cu=50k, Co=300k.

THỰC THI / MONITORING
[ ] Capacity integer, feasible 0..170 và đúng labor/partner constraints.
[ ] SLA, demand coverage, booking blocked, safety là guardrails riêng.
[ ] Cost/fulfillment actual được đối soát với Finance/Operations.
[ ] Missing target hoặc drift kích hoạt fallback, không auto chốt.
[ ] Pilot/staged rollout hoặc kiểm nhân quả phù hợp nếu q đổi demand.
[ ] Tỷ lệ full days và demand coverage không bị đặt tên lẫn nhau.
[ ] Báo loss VND, cost/request, MAE, calibration và sample size.
[ ] Giữ source snapshot, data_as_of, policy/model/cost version và audit.
[ ] Chưa có final future evaluation thì chỉ nói "ứng viên thử nghiệm".
~~~

## 47. Kết luận: hãy tối ưu **quyết định**, không chỉ tối ưu sai số

Trong 10 ngày hư cấu, mô hình **A có MAE 8**, nhỏ hơn nhiều so với **MAE 19** của B. Nhưng khi **thiếu một suất tốn 300.000 VND** và **thừa một suất chỉ tốn 40.000 VND**, chốt công suất theo dự báo A tạo **14,90 triệu VND** mismatch loss mô phỏng, còn B tạo **7,60 triệu**. Một policy dùng forecast A nhưng **cộng 10 suất dự phòng** tạo **3,60 triệu** loss trên cùng bảng, dù MAE của chính **action** tăng thành **9**.

Đây không phải bằng chứng +10 luôn tối ưu. Quy tắc thêm buffer được so trên cùng một bảng ngắn, chi phí là giả định, thiếu nhiều điều kiện vận hành thật. Theo mô hình loss một kỳ tuyến tính, tỷ lệ \(C_u/(C_u+C_o)=\boxed{88,24\%}\) gợi ý sử dụng **conditional demand quantile** thay vì point mean nếu mục tiêu tối thiểu hóa expected shortage/idle costs. Nhưng quantile cũng cần **calibration, feasibility, số liệu đủ trưởng thành và kiểm soát tail**.

**Thông điệp cuối:** một đề xuất dự báo đáng tin phải bắt đầu từ **hành động cần chốt và hậu quả của sai quyết định**, sau đó chọn forecast target, error measures, phân phối/buffer, quy tắc loss, validation tách thời gian, hard constraints và monitoring actual. **MAE thấp là thông tin hữu ích; quyết định ít tốn chi phí, khả thi và không gây hại mới là mục tiêu kinh doanh cần kiểm chứng.**








