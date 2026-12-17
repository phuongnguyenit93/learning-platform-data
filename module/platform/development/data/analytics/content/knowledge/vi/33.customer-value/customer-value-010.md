# Trình bày độ bất định và giới hạn của ước lượng giá trị khách hàng

## 1. Vì sao một con số CLV “đẹp” có thể dẫn tới quyết định sai?

Một nhóm marketing báo: “Giá trị khách hàng dự kiến là 360.000 VNĐ, chi phí thu hút khách hàng (CAC) là 320.000 VNĐ; vậy mỗi khách hàng mang lại 40.000 VNĐ và nên tăng ngân sách.” Kết luận này đang thiếu ít nhất bốn câu hỏi: **360.000 VNĐ đo trong bao lâu, là doanh thu hay phần đóng góp sau chi phí biến đổi, đã quan sát hay dự báo, và có thể sai lệch bao nhiêu?**

Nếu 360.000 VNĐ gồm **280.000 VNĐ đã quan sát trong 180 ngày** cộng **80.000 VNĐ dự báo cho 185 ngày còn lại**, thì 80.000 VNĐ là một giả định về tương lai. Nếu phần tương lai chỉ đạt 30.000 VNĐ, giá trị cả năm là 310.000 VNĐ và chênh so CAC thành **âm 10.000 VNĐ**. Thậm chí khoảng tin cậy hẹp của 280.000 VNĐ lịch sử cũng không tự bảo vệ chúng ta khỏi sai lệch của mô hình dự báo, các khách hàng chưa đủ tuổi quan sát hoặc biến động thị trường.

Trong chương **Giá trị khách hàng**, dịch vụ **DATA_ANALYTICS** dùng Python hoặc R để khám phá, kiểm định giả thuyết, phân khúc và dự báo, rồi chuyển số liệu thành khuyến nghị kinh doanh có căn cứ. Vì thế, báo cáo giá trị khách hàng cần trình bày **đại lượng đang ước lượng, thời điểm và quần thể, độ bất định có nguồn gốc từ đâu, các giới hạn không đo được bằng một CI, và quyết định có thể thay đổi thế nào khi giả định sai**.

**Nguyên tắc cốt lõi:** Không trình bày một ước lượng điểm về customer value như một khoản tiền chắc chắn nhận được. Hãy phân biệt **giá trị lịch sử đã ghi nhận**, **giá trị tương lai dự báo**, **độ phân tán giữa khách hàng**, **bất định của trung bình/mô hình** và **giá trị tăng thêm do can thiệp**.

Tất cả con số, đơn vị kinh tế và tình huống trong bài là **dữ liệu tổng hợp giả định phục vụ đào tạo**, không phải dữ liệu của doanh nghiệp thật.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Chốt đúng **customer value estimand**: doanh thu, gross margin, contribution, horizon, cohort, đồng tiền và mức chiết khấu.
2. Phân biệt **historical realized value**, **predictive CLV** và **incremental causal value**.
3. Phân biệt **phân phối kết quả của từng khách hàng** với **khoảng tin cậy của giá trị trung bình**.
4. Tính trung bình, phương sai, standard error và khoảng tin cậy xấp xỉ trên một cohort đã trưởng thành.
5. Thiết kế **bootstrap theo customer**, không phá vỡ cấu trúc lặp lại của đơn hàng.
6. Đánh giá horizon maturity, right censoring, returns/refunds, thiếu dữ liệu, danh tính và leakage.
7. Trình bày độ nhạy của dự báo CLV với giả định mua lại, margin, churn, future tail và chiết khấu.
8. Báo cáo hiệu năng mô hình theo **out-of-time validation**, calibration và subgroup coverage thay vì chỉ một R²/MAE.
9. Phân biệt ước lượng CLV với **hiệu ứng thực sự do một chiến dịch tạo ra**.
10. Đưa ra readout cân bằng: point estimate, uncertainty, scenarios, limitations, guardrails, quyết định và hành động kiểm chứng tiếp.

## 3. “Giá trị khách hàng” có nhiều định nghĩa không thể thay nhau

| Đại lượng | Ý nghĩa | Giới hạn khi dùng để ra quyết định |
| --- | --- | --- |
| **Revenue/customer** | Tổng doanh thu ghi nhận trên khách | Không phản ánh refund, khuyến mãi và chi phí |
| **Gross profit/customer** | Doanh thu trừ cost of goods/services theo hợp đồng kế toán | Chưa chắc gồm chi phí phục vụ, thanh toán, hỗ trợ |
| **Contribution/customer** | Giá trị sau những **chi phí biến đổi được quy định rõ** | Có thể chưa trừ CAC, overhead, fixed costs |
| **Historical observed value** | Contribution thực ghi trong một cửa sổ quá khứ đã hoàn tất | Không tự là lifetime value |
| **Forecast value** | Kỳ vọng contribution trong horizon tương lai | Phụ thuộc mô hình, assumptions, drift |
| **Discounted CLV** | Kỳ vọng present value của future contribution flows trong horizon | Phải nói rõ rate, mốc thời gian và quy ước |
| **Net CLV after CAC** | CLV theo contract trừ chi phí thu hút phân bổ tương ứng | Không tự là net profit toàn doanh nghiệp |
| **Incremental causal value** | Chênh value nếu có và không có can thiệp | Không suy được từ CLV score cao một cách trực tiếp |

**Customer value = 360.000 VNĐ** là một câu chưa đủ. Cần ghi “giá trị đóng góp danh nghĩa kỳ vọng **trong 365 ngày từ signup, trên mỗi người được thu hút**, bao gồm người không có booking, **chưa trừ CAC**, với dữ liệu tính đến một snapshot và mô hình version cụ thể”.

Người dùng có nhiều booking phải được gom thành **user-level value** nếu mẫu số là khách hàng; không đếm riêng từng booking thành một “customer”.

## 4. Bản hợp đồng đo lường cho ví dụ xuyên suốt

Ví dụ minh họa về người dùng bắt đầu sử dụng một ứng dụng đặt thuê:

| Thành phần | Định nghĩa |
| --- | --- |
| **Cohort gốc** | 1.000 canonical customers được thu hút tại cùng mốc **01/01/2026 00:00 Asia/Ho_Chi_Minh** |
| **Đơn vị** | Một canonical customer, không phải session/booking/device |
| **Cửa sổ lịch sử** | D0–D179: từ t0 tới trước **t0 + 180 ngày**; mọi khách đã đủ kỳ |
| **As-of/điểm chấm dự báo** | **30/06/2026 lúc 00:00 (t0+180 ngày)**; ví dụ lý tưởng hóa rằng nguồn D0–D179 đã COMPLETE tại lúc khóa, gồm adjustments theo policy. Trong production thường phải chờ watermark và bảo đảm không dùng dữ liệu từ D180 trở đi khi chấm tại D180. |
| **Cửa sổ dự báo còn lại** | D180–D364, từ t0+180 ngày tới trước t0+365 ngày |
| **Horizon quyết định** | **365 ngày từ ngày thu hút**; không gọi là toàn bộ lifetime vô hạn |
| **Value** | Tổng contribution danh nghĩa trên khách, trừ các chi phí biến đổi đã định nghĩa; có thể âm |
| **Đơn vị tiền** | VNĐ, trình bày bảng chi tiết bằng nghìn VNĐ để dễ kiểm tra |
| **CAC minh họa** | 320.000 VNĐ **trên mỗi acquired customer** trong chính cohort đó |
| **Không tính trong baseline** | Chiết khấu dòng tiền, fixed overhead và ảnh hưởng nhân quả của campaign |
| **Mục đích** | Phân biệt ước lượng observed 180d, forecast 365d và bất định khi so với CAC |

Một người không có giao dịch trong 180 ngày **vẫn nằm trong mẫu số acquired customers** với contribution bằng 0, hoặc âm nếu phát sinh chi phí biến đổi được ghi hợp lệ. Không được chỉ lấy **buyers** để tính “giá trị bình quân của acquired users” rồi so với CAC trên toàn acquired users.

Trong dữ liệu thật, nếu khách được thu hút vào nhiều ngày khác nhau, cần tính D0–D179 **theo ngày t0 của từng khách**, không lọc chung theo một tháng lịch rồi gọi là 180-day cohort CLV.

## 5. Công thức theo horizon: historical, forecast và present value

Gọi \(u\) là customer, \(t\) là thời điểm tương đối từ ngày thu hút:

\[
V_{u,[0,H)}
=\sum_{j:\ 0\le t_{uj}<H}
\mathrm{NetContribution}_{uj},
\]

trong đó mỗi giao dịch/điều chỉnh \(j\) có thể là khoản đóng góp **dương hoặc âm** (refund, hỗ trợ, thu phí, chi phí vận hành theo contract). Chỉ ghi chi phí vào đúng một nơi, tránh trừ refund hai lần.

Giá trị bình quân lịch sử 180d:

\[
\widehat \mu_{180}
=\frac{1}{N}\sum_{u=1}^{N}V_{u,[0,180)}.
\]

Giá trị kỳ vọng trong 365d nếu dùng mô hình tail:

\[
\boxed{
\widehat{\mathrm{CLV}}_{365}
=\widehat\mu_{180}
+\widehat T_{[180,365)}.
}
\]

\(\widehat T\) là **dự báo contribution bổ sung trên mỗi acquired user** trong 185 ngày sau mốc 180, không phải số booking mới hay giá trị trên buyers mà chưa quy đổi mẫu số.

Nếu áp chiết khấu theo ngày, cùng một quy ước thời gian \(r> -1\):

\[
\widehat{\mathrm{PV}}_{H}
=\frac{1}{N}\sum_u
\sum_{j:t_{uj}<H}
\frac{\mathrm{NetContribution}_{uj}}
{(1+r)^{t_{uj}/365}}.
\]

Trong đó \(r\) là **effective annual discount rate** của giả định. Không cộng 180d contribution **chưa chiết khấu** với tail **đã chiết khấu** rồi gọi tổng là discounted CLV; phải nhất quán tất cả dòng tiền.

## 6. Cohort tổng hợp: mỗi khách hàng có thể âm, bằng 0 hoặc rất cao

Trên đúng 1.000 khách hàng đã trưởng thành 180 ngày:

| Contribution 180d trên mỗi người | Số khách | Tỷ trọng | Tổng contribution |
| --- | ---: | ---: | ---: |
| **−100.000 VNĐ** | **100** | **10%** | **−10.000.000 VNĐ** |
| **0 VNĐ** | **300** | **30%** | **0 VNĐ** |
| **300.000 VNĐ** | **400** | **40%** | **120.000.000 VNĐ** |
| **700.000 VNĐ** | **150** | **15%** | **105.000.000 VNĐ** |
| **1.300.000 VNĐ** | **50** | **5%** | **65.000.000 VNĐ** |
| **Tổng** | **1.000** | **100%** | **280.000.000 VNĐ** |

Giả sử nhóm contribution âm đã gồm các khoản chi phí/refund hợp lệ theo contract. **Không** cắt tất cả giá trị âm về 0 để bảng đẹp hơn; làm vậy có thể thổi phồng mean value và đánh giá thấp rủi ro.

Giá trị lịch sử bình quân:

\[
\boxed{
\widehat\mu_{180}
=280.000.000/1.000
=280.000\ \mathrm{VNĐ/customer}.
}
\]

Tỷ lệ customer có contribution dương là \(600/1.000=60\%\); tỷ lệ contribution âm là 10%; 30% bằng 0. **Mean 280.000 VNĐ không có nghĩa một người điển hình chắc chắn tạo 280.000 VNĐ.**

## 7. Trung bình, trung vị và phần đuôi phân phối kể các câu chuyện khác nhau

Ở phân phối trên:

- **Mean:** 280.000 VNĐ.
- **Median:** 300.000 VNĐ, vì vị trí thứ 500 và 501 trong dãy đã sắp xếp đều thuộc nhóm 300.000.
- **10% người contribution âm; 30% bằng 0**.
- **5% người giá trị 1,3 triệu VNĐ** góp tổng 65 triệu VNĐ, tương đương khoảng 23,21% tổng contribution ròng 280 triệu VNĐ của cohort.
- **Min/Max quan sát:** −100.000 và 1.300.000 VNĐ.

Khoảng min–max là **range lịch sử**, không phải khoảng dự báo cho người mới. Những người ở đuôi trên có thể tạo phần lớn lợi ích trong những cohort khác, nhưng tỷ lệ ở đây là sản phẩm của dữ liệu tổng hợp.

Các phân phối value thường có khối tại 0, giá trị âm vì refunds và **đuôi phải dài**. Median, quantiles, tỷ lệ giá trị âm, cỡ cohort và tỷ trọng đóng góp của top groups thường giúp lãnh đạo hiểu rủi ro tốt hơn chỉ một mean.

**Tỷ lệ top 5% và mức giá trị top 5% không phải hiệu ứng của việc nhắm mục tiêu top 5%.** Đó là mô tả lịch sử; gửi ưu đãi cho người vốn có giá trị cao có thể chỉ làm phát sinh chi phí.

## 8. Sai số chuẩn của trung bình khác độ phân tán giữa khách hàng

Đổi đơn vị thành **nghìn VNĐ**: các giá trị \(x_u\) là −100, 0, 300, 700 và 1.300.

Mean:

\[
\bar x=\frac{
100(-100)+300(0)+400(300)+150(700)+50(1.300)
}{1.000}=\boxed{280}.
\]

Mean của bình phương:

\[
\overline{x^2}
=\frac{
100(100^2)+300(0^2)+400(300^2)+150(700^2)+50(1.300^2)
}{1.000}
=\boxed{195.000}.
\]

Phương sai theo mẫu với mẫu số \(n-1\):

\[
s^2
=\frac{n}{n-1}\left(\overline{x^2}-\bar x^2\right)
=\frac{1.000}{999}(195.000-78.400)
\approx\boxed{116.716{,}72}.
\]

Đơn vị của \(s^2\) là **(nghìn VNĐ)²**, không phải nghìn VNĐ. Suy ra:

\[
s\approx341{,}64\ \text{nghìn VNĐ/customer}.
\]

Nếu coi 1.000 người là quan sát độc lập từ một quần thể sinh dữ liệu ổn định và mẫu phù hợp với mục tiêu suy luận, sai số chuẩn của **mean**:

\[
\boxed{
SE(\bar x)=\frac{s}{\sqrt{1.000}}
\approx10{,}80\ \text{nghìn VNĐ}.
}
\]

**Standard deviation ~342 nghìn VNĐ** mô tả **độ phân tán giữa người**; **standard error ~10,8 nghìn VNĐ** mô tả độ bất định do lấy mẫu của **mean** dưới các giả định. Không đổi nhãn hai đại lượng hoặc coi SE là dao động dự kiến của một khách hàng.

## 9. Khoảng tin cậy 95% cho trung bình lịch sử: đọc đúng phạm vi

Với cỡ mẫu 1.000, minh họa một **normal/Wald CI**:

\[
\bar x\pm1{,}96\,SE(\bar x)
\approx280\pm1{,}96(10{,}80)
\approx[258{,}83;\ 301{,}17].
\]

Đổi lại đơn vị:

\[
\boxed{
95\%\ CI_{\mathrm{approx}}(\mu_{180})
\approx[258.830;\ 301.170]\ \mathrm{VNĐ/customer}.
}
\]

Khoảng này **chỉ** nhằm nói về **trung bình contribution 180d** của một quần thể giả định mà 1.000 người là mẫu đại diện độc lập; **không** phải:

- Xác suất 95% giá trị của một người ngẫu nhiên nằm trong [258.830; 301.170].
- Khoảng chứa 95% giá trị customer cá thể.
- Khoảng chắc chắn chứa CLV 365d, 730d hoặc lifetime vô hạn.
- Khoảng bao trùm lỗi mapping user, refund chưa về, future model drift hoặc sai cost allocation.
- Chứng cứ rằng campaign tăng value.

Nếu 1.000 người là **toàn bộ finite cohort quan tâm và có dữ liệu đầy đủ**, mean 280.000 VNĐ là một **giá trị mô tả xác định** của cohort đó, không có sampling error vì không lấy mẫu từ chính cohort ấy. CI trên chỉ có ý nghĩa khi suy từ 1.000 người sang **một quần thể sinh dữ liệu rộng hơn** với các giả định trao đổi/độc lập phù hợp.

## 10. Khoảng tin cậy của mean không phải predictive interval của cá nhân

Hai câu hỏi khác nhau:

1. **“Mean 180d của quần thể giống cohort này là bao nhiêu?”** → sampling/estimation uncertainty, có thể dùng CI cho mean.
2. **“Một người mới sẽ tạo bao nhiêu contribution trong 180d?”** → predictive distribution cho cá nhân, gồm cả dị biệt thật giữa khách hàng và bất định mô hình.

Số lượng khách lớn làm **CI của mean hẹp hơn** khoảng \(1/\sqrt n\), nhưng **không xóa độ biến động giữa người**. Dữ liệu tổng hợp có khách âm −100.000, bằng 0 và tới +1.300.000; một người mới vẫn có thể ở bất kỳ nhóm nào nếu không có feature dự báo.

Muốn đưa **individual prediction interval**, phải dùng mô hình predictive distribution có kiểm định **out-of-time coverage** ở mức customer và mục tiêu, cùng cách xử lý tail/zero/negative đúng. Không được tự lấy \(\bar x\pm1{,}96\,SE\) làm khoảng dự báo từng người.

## 11. Bất định đến từ nhiều tầng, không thể gộp thành một “±”

| Loại bất định/giới hạn | Câu hỏi | Cách trình bày hợp lý |
| --- | --- | --- |
| **Individual heterogeneity** | Customer values thực khác nhau bao nhiêu? | Median, quantiles, histogram, tỷ lệ 0/âm, predictive interval |
| **Sampling/parameter uncertainty** | Mean/hệ số được ước lượng từ mẫu nên biến động bao nhiêu? | SE, CI/posterior interval có thiết kế phù hợp |
| **Forecast/process uncertainty** | Mua lại, churn, margin tương lai thay đổi ra sao? | Distribution dự báo, forecast interval, backtest |
| **Model uncertainty** | Nếu dùng mô hình hoặc giả định khác, kết quả lệch bao nhiêu? | Benchmark models, sensitivity, scenario |
| **Measurement uncertainty** | Booking/refund/identity/cost ghi nhận đúng và đầy đủ không? | Data-quality flags, đối soát, missing bounds |
| **Temporal/market uncertainty** | Mix kênh, mùa vụ, giá, tồn kho đổi sau cohort gốc? | Out-of-time validation, stress scenarios |
| **Causal uncertainty** | Một can thiệp có thực sự tạo thêm value không? | Randomized holdout hoặc thiết kế nhân quả thích hợp |
| **Economic uncertainty** | CAC/margin/chiết khấu/cost allocation đúng không? | Độ nhạy tới quyết định, các khung định nghĩa song song |

**Một bootstrap của 1.000 khách hàng không thể đo mọi dòng trong bảng.** Bootstrap từ dữ liệu lịch sử chỉ mô phỏng một cơ chế lấy mẫu trên lịch sử; nó thường **không** bao phủ tác động của định nghĩa sai, thiếu tất cả refund, hay mô hình tương lai được đặc tả sai.

## 12. Horizon dài hơn thường đồng nghĩa bất định cao hơn

Một phép so sánh giá trị phải thống nhất **horizon và điều kiện maturity**:

| Thước đo | Trạng thái trong ví dụ | Mức độ có thể kiểm chứng |
| --- | --- | --- |
| **Observed 180-day contribution** | 1.000 khách đã hoàn tất D0–D179, nguồn giả định COMPLETE | Có thể đối soát fact ledger |
| **Incremental D180–D364** | Chưa quan sát tại snapshot 15/07 | Phải dự báo / nêu assumptions |
| **Forecast nominal 365-day value** | Observed 180d + dự báo tail | Có cả sampling và model uncertainty |
| **Unlimited lifetime CLV** | Không định nghĩa thời điểm kết thúc | Thường phụ thuộc giả định tail và chiết khấu mạnh |
| **Discounted present value** | Chưa áp dụng trong bảng nominal | Cần timing từng dòng tiền và rate rõ |
| **Incremental CLV from campaign** | Không đo trong cohort mô tả | Cần counterfactual, chi phí và experimental design |

Không chọn horizon 365d chỉ vì nhìn đẹp hơn CAC. Cần gắn nó với **chu kỳ sản phẩm, quyết định tài chính, đủ dữ liệu để backtest và chi phí vốn/chiết khấu**, rồi báo các mốc 90/180/365d nếu có ích.

## 13. Tại sao cohort chưa trưởng thành gây thiên lệch?

Nếu lấy khách signup tháng 11 và tháng 1, chụp vào giữa tháng 12, rồi so **tổng contribution đã đến giờ**:

- Khách tháng 1 có nhiều tháng để mua lại; khách tháng 11 có thể mới vài tuần.
- Không thể gọi người chưa đủ 180 ngày là “180-day zero value” chỉ vì chưa đến lúc mua lại.
- Việc chỉ giữ người đã hoàn tất ít nhất một booking sẽ khiến dữ liệu bị **survivorship/selection bias** và loại những khách bằng 0.

Hai giải pháp phổ biến:

1. **Matured cohorts:** chỉ tính observed 180d với người đã đủ thời gian theo dõi và nguồn COMPLETE.
2. **Censoring-aware survival/forecast:** nếu cần dùng cohort chưa đủ tuổi, xây mô hình có **exposure time**, censoring và giả định thích hợp; không dùng tổng đến hiện tại như kết quả cùng horizon.

**Không lọc theo “đã mua lại” hoặc “còn active”** để ước lượng mean value trên toàn acquired cohort. Đó là điều kiện chọn dựa trên outcome và thường làm value tăng giả.

## 14. Source completeness không giống đủ thời gian quan sát

Hai vấn đề độc lập:

- **IMMATURE:** khách mới 45 ngày từ signup, trong khi metric cần 180 ngày.
- **SOURCE INCOMPLETE:** khách đã qua 180 ngày nhưng payment ledger, refunds hoặc cost allocation còn thiếu.

Một metric hợp lệ cần kiểm tra cả hai:

| Trạng thái | Báo cáo |
| --- | --- |
| **MATURED + COMPLETE** | Có thể ghi observed 180d theo contract |
| **IMMATURE + COMPLETE so far** | Chỉ có observed-to-date, không gắn nhãn full 180d |
| **MATURED + INCOMPLETE** | Không tự tính missing booking/refund là 0; QA/backfill/sensitivity |
| **UNKNOWN ID/merge** | Báo số khách không ghép được, tránh double count |
| **LATE COST ADJUSTMENT** | Dùng policy restatement và as-of version |

Nếu refund phát sinh sau thời điểm cutoff cho booking cũ, phải có chính sách nhất quán: attribution về ngày booking, ngày refund, hay provision dự kiến. Mỗi cách trả lời một đại lượng khác nhau. Báo cáo phải ghi rõ **as-of, accounting cutoffs và restatement**.

## 15. Nhìn sâu vào sự thiếu dữ liệu bằng phân tích độ nhạy

**Tình huống mở rộng riêng**: giả sử ngoài 1.000 khách có đầy đủ 180d data ở trên, còn **100 khách eligible khác chưa biết contribution** do nguồn thiếu. Khi đó quần thể mục tiêu là **1.100 người**, chứ không phải 1.000.

Tổng contribution đã biết của 1.000 khách là 280 triệu VNĐ. Nếu contribution bình quân của **100 người thiếu** là \(m_{\mathrm{miss}}\):

\[
\boxed{
\mu_{1.100}
=\frac{280.000.000+100m_{\mathrm{miss}}}{1.100}.
}
\]

| Giả định về mean của 100 khách thiếu | Mean trên cả 1.100 khách |
| --- | ---: |
| **−100.000 VNĐ** | **245.455 VNĐ** |
| **0 VNĐ** | **254.545 VNĐ** |
| **+500.000 VNĐ** | **300.000 VNĐ** |

Đây là **sensitivity assumptions**, không phải 95% confidence limits. Nếu thiếu dữ liệu **không ngẫu nhiên** (MNAR), ví dụ những khách refund hoặc thất bại thanh toán thường bị mất ledger, bootstrap 1.000 khách có dữ liệu đầy đủ sẽ **không sửa được bias** đó.

Không phải mọi khách chưa có log đều có value=0. Trước khi kết luận, cần xem **coverage theo kênh, app version, market, acquisition date, payment method** và đối soát số liệu backend.

## 16. Khi nào mô hình ước lượng giá trị tương lai có thể sai?

Một model dự báo CLV365 thường chứa nhiều thành phần:

\[
\mathbb E[V_{365}]
\approx
\sum_{t=1}^{365}
\underbrace{\Pr(\text{khách còn khả năng mua ở }t)}_{\text{retention/survival}}
\times
\underbrace{\mathbb E[\text{số giao dịch hoặc giá trị}\mid\text{trạng thái}]}_{\text{frequency/amount}}
\times
\underbrace{\mathbb E[\text{contribution rate}\mid\text{trạng thái}]}_{\text{margin}}
\]

đây chỉ là **phác thảo**, không phải công thức chính xác cho mọi cơ chế phụ thuộc. Về mặt tổng quát cần \(\mathbb E[N_t\times M_t]\), không mặc định bằng \(\mathbb E[N_t]\mathbb E[M_t]\) khi hai đại lượng tương quan. Số liệu kế toán cần phân bổ refund/chargeback và cost đúng thời điểm.

Các nguồn lỗi phổ biến:

- **Mua lại/thời gian quay lại** không có phân phối ổn định.
- **Thay đổi giá và chiết khấu** làm margin/order khác lịch sử.
- **Availability/hàng tồn kho**, kênh, mùa vụ, hành vi sau onboarding đổi.
- **Marketing treatment** thay đổi future flows so với historical baseline.
- **Tail quá dài** và chưa có đủ matured cohort để backtest.
- **Survivorship/selection:** train chỉ trên những người đã mua hoặc đã trở lại.
- **Overfitting/leakage:** dùng purchases trong 365 ngày làm feature cho dự báo tại t0.
- **Trượt schema hoặc identity:** khách mới khác khách cũ, đơn hoàn tiền chưa được nối đúng.

Không suy rằng mô hình có train MAE thấp là dự báo được CLV cá nhân sau 12 tháng tốt trên các cohort mới.

## 17. Scenario analysis cho 185 ngày chưa quan sát

Tại snapshot, 180-day observed mean = **280.000 VNĐ**. Giả sử future incremental contribution nominal trên mỗi acquired customer trong **D180–D364** là:

| Kịch bản tail chưa quan sát | Future contribution / acquired customer | **Forecast nominal CLV365** |
| --- | ---: | ---: |
| **Thấp** | **30.000 VNĐ** | **310.000 VNĐ** |
| **Cơ sở** | **80.000 VNĐ** | **360.000 VNĐ** |
| **Cao** | **140.000 VNĐ** | **420.000 VNĐ** |

Tính cơ sở:

\[
\boxed{
\widehat{\mathrm{CLV}}_{365,\mathrm{base}}
=280.000+80.000
=360.000\ \mathrm{VNĐ/customer}.
}
\]

Ba số 30/80/140 nghìn **chỉ là giả định đào tạo**, chưa được khẳng định bằng một mô hình đã hiệu chỉnh. **[310.000;420.000] là dải kịch bản, không phải CI 95% hay prediction interval có coverage kiểm chứng.**

Khi báo cáo, hãy thể hiện **separate uncertainty layers**: (a) mean 180d có CI theo sampling assumptions; (b) tail future phụ thuộc model/scenarios; (c) CAC và cost có độ bất định riêng. Không chọn con số đẹp nhất rồi quên hai lớp còn lại.

## 18. So sánh với CAC: kết luận có thể đổi dấu theo kịch bản

Giả sử CAC của cohort tương ứng là **320.000 VNĐ trên mỗi acquired customer**. Đây là giả định đã phân bổ đầy đủ theo contract, chưa tính chi phí cố định ngoài phạm vi contribution.

| Kịch bản | Nominal CLV365 | CAC | **CLV365 − CAC** | CLV365/CAC |
| --- | ---: | ---: | ---: | ---: |
| **Thấp** | **310.000 VNĐ** | **320.000 VNĐ** | **−10.000 VNĐ** | **0,969** |
| **Cơ sở** | **360.000 VNĐ** | **320.000 VNĐ** | **+40.000 VNĐ** | **1,125** |
| **Cao** | **420.000 VNĐ** | **320.000 VNĐ** | **+100.000 VNĐ** | **1,313** |

Với observed 180d contribution = 280.000 VNĐ, tail cần đạt bao nhiêu để **vừa đủ bù CAC danh nghĩa**?

\[
\boxed{
T_{\mathrm{break-even}}=320.000-280.000
=40.000\ \mathrm{VNĐ/customer}.
}
\]

Kịch bản thấp tail 30.000 VNĐ nằm **dưới ngưỡng hòa vốn**, trong khi base 80.000 nằm trên. Nếu quyết định nhạy với chênh **chỉ 10.000–40.000 VNĐ**, cần ưu tiên **kiểm định forecast tail, cost allocation và giới hạn rủi ro** thay vì báo một tỷ lệ CLV/CAC đơn lẻ.

**Không gọi CLV365/CAC=1,125 là bằng chứng sinh lời chắc chắn.** Khoảng này dựa trên dòng tiền danh nghĩa, chưa chiết khấu, chưa xét fixed costs, chi phí vốn, adverse selection, churn, rủi ro gian lận và bất định mô hình.

## 19. Chồng một CI mẫu lên kịch bản tương lai: cần gắn đúng nhãn

Giả sử tail 80.000 VNĐ **được biết chắc** và giống nhau cho quần thể quan tâm. Khi ấy việc cộng hằng số vào CI của mean 180d cho:

\[
[258.825;301.175]+80.000
=[338.825;381.175]\ \mathrm{VNĐ}.
\]

Đó chỉ là **CI xấp xỉ có điều kiện trên tail = 80.000 VNĐ cố định** và các giả định sampling của mean. Nó **không phải CI cho CLV365 thực** khi tail đang được dự báo với uncertainty.

Để thấy độ lớn của rủi ro giả định, ghép một cách cơ học các đầu mút:

\[
[258.825;301.175]+[30.000;140.000]
=[288.825;441.175].
\]

**Dải 288.825–441.175 VNĐ là stress envelope minh họa**, không phải khoảng tin cậy 95%, không phải predictive interval có coverage, và không thể gán một xác suất chỉ vì đã ghép các con số. Khoảng CI mẫu và dải scenario có **ý nghĩa thống kê khác nhau**.

Nếu team cần một **probabilistic interval** cho CLV365, phải đặc tả phân phối và phụ thuộc giữa observed-mean uncertainty, tail parameters, process variance, inflation/margin, đồng thời kiểm định coverage trên những cohort đã có đủ 365 ngày.

## 20. Chiết khấu: không nhất thiết mọi đồng nhận sau này có cùng giá trị hôm nay

Khi cần present value, phải nêu lãi suất chiết khấu, quy tắc nominal/real, mốc 0 và thời điểm phát sinh dòng tiền.

Một ví dụ nhỏ **riêng biệt**: 100.000 VNĐ contribution nhận **đúng một năm từ hôm nay** với effective annual discount rate 10% có present value:

\[
\mathrm{PV}=\frac{100.000}{1{,}10}
\approx\boxed{90.909\ \mathrm{VNĐ}}.
\]

Nếu contribution xảy ra sớm hơn, mẫu số chiết khấu sẽ khác. Trên thực tế, một cohort có nhiều dòng tiền dương/âm tại các ngày khác nhau; phải chiết khấu **từng flow** rồi mới cộng để đo PV.

| Nội dung | Quy tắc báo cáo |
| --- | --- |
| **Nominal CLV365** | Không chiết khấu; trong ví dụ chính là 310/360/420 nghìn VNĐ |
| **Discounted CLV365** | Cần toàn bộ dòng tiền dự kiến và thời điểm, không thể suy chỉ từ tổng nominal |
| **CAC tại t0** | Có thể trừ từ PV nếu cùng currency, basis và scope |
| **Inflation/margin** | Không phối lãi suất real với cash flow nominal mà không điều chỉnh |
| **Discount rate uncertainty** | Xem độ nhạy theo rate có căn cứ, không tự ấn định phù hợp mọi doanh nghiệp |

Chênh lệch **nominal CLV–CAC** của ví dụ là một phép minh họa kinh tế, **không thay thế** định giá DCF hoặc quyết định ngân sách đầy đủ.

## 21. Vì sao đổi quần thể mục tiêu có thể làm hỏng ước lượng?

CLV là **conditional on a population**: acquired users từ kênh nào, quốc gia nào, chiến dịch nào, vào thời điểm nào, có đủ điều kiện không?

Ví dụ 1.000 khách đầu năm có thể có tỷ trọng organic cao và ít ưu đãi; nếu tháng sau phần lớn khách từ paid social với ưu đãi lớn, **mean value 280.000 VNĐ không tự áp dụng được**. Thị trường có tỷ lệ hoàn tiền cao hơn có thể làm contribution khác dù doanh thu tương đương.

Các nguồn dịch chuyển (*dataset shift*) gồm:

- **Covariate shift:** phân bố kênh, thiết bị, khu vực, source campaign, loại sản phẩm đổi.
- **Concept drift:** với cùng feature, xác suất mua lại hoặc margin đổi do sản phẩm/thị trường.
- **Policy change:** ưu đãi, giá, phí giao dịch, fraud rules, contact strategy đổi.
- **Selection bias:** training chỉ gồm khách có identity resolved hoặc có transaction.
- **Outcome definition drift:** cách tính refund, phí, thời điểm confirmed thay đổi.
- **Temporal shock:** mùa vụ, gián đoạn dịch vụ, thay đổi hàng tồn kho.

Ngay cả một CI nhỏ trên 1.000 khách cũ **không đo được** sai lệch do những thay đổi này. Cần báo **population applicability** và thử độ bền theo cohort thời gian/kênh, có thể recalibrate hoặc retrain khi cần.

## 22. Một điểm quan trọng: mô hình chấm tại ngày nào?

Hai estimand hoàn toàn khác:

1. **Dự báo ở t0 (acquisition):** muốn biết value trong 365 ngày tới **trước khi khách sử dụng sản phẩm**. Chỉ dùng thông tin có sẵn **tại t0**; không được dùng observed 180d future activity làm feature.
2. **Dự báo cập nhật tại D180:** đã thấy 180 ngày lịch sử, muốn dự báo contribution bổ sung D180–D364 **cho những khách còn trong population gốc**.

Ví dụ của bài là **báo cáo cập nhật tại D180**: \(\widehat\mu_{180}=280.000\) đã quan sát và \(\widehat T\) là ước lượng tail. Không được dùng con số này như một **per-user prediction có sẵn ở thời điểm quyết định chi CAC tại t0**, vì phần 180d tương lai chưa tồn tại khi ra quyết định thu hút khách.

Nếu cần quyết định acquisition **tại t0**, phải xây và kiểm định một mô hình CLV365 có feature pre-acquisition/t0; phân tích 180d historical cohort chỉ là **bằng chứng hiệu chỉnh hoặc báo cáo ex post**, không phải dữ liệu tiên tri.

## 23. Out-of-time validation: dự báo tương lai phải được kiểm tra trong tương lai

Một quy trình kiểm định model:

1. Chọn **prediction timestamp** cố định (t0 hoặc D180); chỉ dùng feature có thể quan sát lúc đó.
2. Tạo label 365d trên **matured cohorts**, gồm 0/âm và tất cả acquired users đủ điều kiện.
3. Chia **train → validation → test** theo thời điểm acquisition/prediction, không chỉ random chia rows rồi bỏ qua drift.
4. Không cho user, household hoặc nhiều record tương quan chảy giữa các tập theo cách gây leakage.
5. Trên test out-of-time, báo **mean prediction bias**, MAE/RMSE, calibration theo decile/kênh và coverage của các khoảng dự báo được công bố.
6. Tách **mô hình baseline đơn giản** như mean theo cohort/segment khỏi mô hình phức tạp để thấy có thêm giá trị thực.
7. Ghi source completeness và policy refund/cost giống nhau giữa train/test hoặc phân tích thay đổi định nghĩa.
8. Re-evaluate theo thời gian khi mix, seasonality, margin hoặc source coverage đổi.

**Random train/test split có thể kiểm tra overfitting tại một thời điểm**, nhưng không thay thế out-of-time validation nếu mục tiêu thật là dự báo cohorts mới.

Nếu model CLV365 được chấm ngày D180, không đánh giá trên những cohort mới D90 rồi coi outcome đến thời điểm hiện tại là nhãn CLV365. Có thể dùng kỹ thuật censoring-aware riêng với assumptions, nhưng phải báo khác với fully observed test.

## 24. Đo model uncertainty trên đúng câu hỏi của stakeholder

| Câu hỏi đánh giá | Metric/biểu đồ nên có |
| --- | --- |
| **Mean tổng cohort có lệch không?** | Predicted mean vs realized mean, signed mean error |
| **Độ sai của customer-level value?** | MAE, RMSE, phân phối residual, zero/negative cases |
| **Xếp hạng high-value users có tốt không?** | Calibration theo decile, concentration/lift curve, nhưng không suy causal |
| **Forecast interval có đáng tin?** | Coverage trên future cohorts, width, tail coverage |
| **Có nhóm nào bị dự báo quá cao?** | Error/calibration theo kênh, signup month, market, app version |
| **Độ ổn định theo thời gian?** | Rolling origin, cohort backtest, monitoring drift |
| **Hành động kinh doanh có thật sự tốt hơn?** | Holdout/A/B trên incremental outcome và net contribution |

Ví dụ **minh họa riêng** trên một future-matured test segment:

| Segment | Predicted mean nominal CLV365 | Realized mean CLV365 | Signed bias |
| --- | ---: | ---: | ---: |
| X | 400.000 | 320.000 | **+80.000** (overprediction) |
| Y | 250.000 | 260.000 | **−10.000** (underprediction) |

Đây là hai giá trị minh họa để đọc signed bias, **không thuộc 1.000 khách của ví dụ chính**. Muốn mean error toàn sample phải **trọng số theo số khách từng segment**, không lấy \((80.000-10.000)/2\) nếu size X/Y khác nhau.

Một mô hình có **mean calibration tốt** vẫn có thể sai rất nhiều với cá nhân; một mô hình có **rank tốt** vẫn có thể sai nghiêm trọng về VNĐ. Phải đánh giá đúng chức năng sử dụng.

## 25. Kiểm tra khoảng dự báo bằng coverage ngoài mẫu

Giả sử mô hình công bố “80% prediction interval” cho **individual future CLV365**. Trên tập test đầy đủ đã trưởng thành có \(N_{\mathrm{test}}\) người, tính:

\[
\widehat{\mathrm{Coverage}}_{80\%}
=\frac{1}{N_{\mathrm{test}}}
\sum_{u=1}^{N_{\mathrm{test}}}
\mathbb 1\{L_u\le V_{u,365}\le U_u\}.
\]

Nếu 80% interval chỉ chứa **62% kết quả thực**, khoảng dự báo đang **quá hẹp hoặc lệch** trên test population đó; nếu chứa 99% nhưng rất rộng, có thể không hữu ích cho quyết định.

Phải đánh giá cả **marginal coverage và subgroup coverage**, ví dụ theo kênh acquisition, mức giá trị dự kiến, thời điểm signup và nhóm refund. Một khoảng đạt 80% tổng thể vẫn có thể thiếu coverage ở khách nhiều giá trị âm hoặc high-value.

**Conformal prediction** hoặc phương pháp phân phối khác có thể giúp xây khoảng với những bảo đảm cụ thể dưới assumptions (exchangeability, calibration set, thiết kế thích hợp), nhưng **không miễn trừ drift, adaptive policy change, target censoring và data leakage**. Không tuyên bố 80% coverage đảm bảo cho mọi cohort tương lai.

## 26. Cần phân biệt prediction interval, confidence interval và scenario

| Cách trình bày | Đối tượng | Nguồn giả định | Có thể kết luận |
| --- | --- | --- | --- |
| **Mean CI 180d** [258,83k;301,17k] | Mean lịch sử của superpopulation giả định | Customer iid sample và normal approximation | Bất định lấy mẫu của mean 180d |
| **Individual PI 365d** | CLV của một customer mới | Predictive model + calibration | Khoảng cho kết quả cá nhân dưới coverage assumptions |
| **Forecast interval of mean 365d** | Mean của cohort tương lai | Sampling, parameter/process/model dependencies | Bất định của future cohort mean nếu được đặc tả đúng |
| **Scenario low/base/high** 310/360/420k | Kịch bản mean CLV365 | Future tail giả định | Điều gì xảy ra nếu từng assumption đúng |
| **Sensitivity bound vì thiếu data** | Mean có thể khác khi missing users có mean khác | Plausible missing values | Độ nhạy, không tự có xác suất thống kê |
| **Causal effect CI** | \(\mathbb E[Y(1)-Y(0)]\) trong trial | Randomization/design | Bất định ước lượng hiệu ứng can thiệp |

**Bốn kiểu interval khác nhau có thể cùng tính bằng số**, nhưng ý nghĩa không được hoán đổi. Trên dashboard, tên loại bất định phải được ghi ngay bên cạnh con số, không đặt tất cả trong một dải tô màu gọi chung là confidence.

## 27. Causal value: CLV cao không đồng nghĩa chiến dịch có tác dụng

Với một chiến dịch hoặc ưu đãi, đại lượng cần cho quyết định thường là:

\[
\tau=
\mathbb E[V_H(1)-V_H(0)]
\]

trên **những người đủ điều kiện được gán chính sách**, với horizon và cost contract giống nhau. Khác với:

\[
\mathbb E[V_H\mid\mathrm{received\ offer}],
\quad
\mathbb E[V_H\mid\mathrm{clicked}],
\quad
\mathbb E[V_H\mid\mathrm{high\ predicted\ CLV}].
\]

Những nhóm cuối có thể khác nhau ngay cả **khi không có tác động chính sách**. Chọn chỉ người mở tin hay đã quay lại là điều kiện hậu treatment; so các nhóm đã phản ứng không còn giữ sự tương đương do randomization.

Trong A/B test, giữ **intent-to-treat (ITT)**: so value theo mọi người được randomize vào treatment/control, kể cả người không nhận thông điệp. Nếu randomization theo market/hộ gia đình, phải dùng suy luận theo cấp phân bổ/cluster, không coi user độc lập.

Một chương trình làm tăng revenue có thể giảm **net contribution** do discount/refund/cost; outcome của causal trial phải gắn với câu hỏi business và có guardrails tương ứng.

## 28. Tình huống A/B độc lập: chênh trung bình chưa được chứng minh dương

Một thử nghiệm **khác hẳn cohort 1.000 người** gán ngẫu nhiên **500 người T và 500 người C**. Mỗi người được theo dõi 90 ngày đầy đủ; outcome là contribution **nghìn VNĐ trên mỗi assigned user**.

| Arm | Assigned | Mean 90d contribution | Sample SD |
| --- | ---: | ---: | ---: |
| **T** | **500** | **120 nghìn VNĐ** | **250 nghìn VNĐ** |
| **C** | **500** | **110 nghìn VNĐ** | **230 nghìn VNĐ** |

Chênh trung bình:

\[
\widehat\tau=120-110=\boxed{+10\ \mathrm{nghìn\ VNĐ/user}}.
\]

Với user-level independent randomized arms, SE xấp xỉ:

\[
SE(\widehat\tau)=
\sqrt{\frac{250^2}{500}+\frac{230^2}{500}}
=\sqrt{230{,}8}
\approx\boxed{15{,}19\ \mathrm{nghìn\ VNĐ}}.
\]

Khoảng tin cậy Wald/normal xấp xỉ 95%:

\[
10\pm1{,}96(15{,}19)
\approx\boxed{[-19{,}78;\ 39{,}78]\ \mathrm{nghìn\ VNĐ/user}}.
\]

Khoảng **bao gồm 0** và cả tác động âm. Vì vậy không tuyên bố chiến dịch chắc chắn tạo +10.000 VNĐ incremental/customer. Đây là phép tính minh họa; test thực cần xem SRM, adherence, missingness theo arm, interference, cluster structure, multiple outcomes và guardrails.

**Không cộng chênh lệch +10 nghìn của trial này vào 360 nghìn ở ví dụ chính**, vì đây là **cohort, horizon và treatment khác nhau**.

## 29. Bootstrap mean theo customer — không lấy từng order làm một mẫu độc lập

Nếu một khách có 20 giao dịch, các giao dịch đó có thể tương quan vì cùng nhu cầu, khả năng chi tiêu và cơ chế refund. Khi muốn bootstrap **mean per acquired customer**, đơn vị resample thường là **customer (cả lịch sử dòng tiền của người đó)**, không phải mỗi order như một quan sát độc lập.

Kỹ thuật cơ bản:

1. Khóa cohort eligible và 180d maturity.
2. Gộp contribution của từng người trong cửa sổ, gồm người zero/negative.
3. Resample **N customer IDs có hoàn lại**, N lần cho một bootstrap replicate.
4. Tính mean trên replicate, lặp B lần.
5. Lấy quantiles percentile 2,5% và 97,5% như **bootstrap CI minh họa**, ghi phương pháp và giả định.

Khi dữ liệu được phân tầng/cluster (ví dụ campaign theo thị trường) cần **resample theo đúng đơn vị thiết kế** hoặc bootstrap phân tầng/phù hợp, không mặc định i.i.d. customers. Với n nhỏ, tails nặng hoặc cấu trúc zero-inflated, percentile bootstrap có thể chưa đủ tốt; hãy đánh giá độ bền và phương pháp thay thế.

## 30. Python — tái tạo dữ liệu 1.000 khách và thống kê mô tả

Code tự chứa, dùng NumPy và pandas; các giá trị bên dưới là số **tổng hợp** và code **chưa được thực thi trong bước biên soạn Knowledge**.

~~~python
import numpy as np
import pandas as pd

contribution_values_vnd = np.array(
    [-100_000, 0, 300_000, 700_000, 1_300_000],
    dtype=np.int64,
)
counts = np.array([100, 300, 400, 150, 50])
values = np.repeat(contribution_values_vnd, counts)

assert len(values) == 1000
assert counts.sum() == 1000
assert values.sum() == 280_000_000
assert np.isclose(values.mean(), 280_000)
assert np.isclose(np.median(values), 300_000)
assert np.mean(values < 0) == 0.10
assert np.mean(values == 0) == 0.30
assert np.mean(values > 0) == 0.60

# Tính trên nghìn VNĐ cho dễ đọc, nhưng không
# quên đổi đơn vị khi dùng với CAC theo VNĐ.
x = values / 1000.0
mean_k = float(np.mean(x))
sd_k = float(np.std(x, ddof=1))
se_k = sd_k / np.sqrt(len(x))
ci_k = mean_k + np.array([-1.96, 1.96])*se_k

assert np.isclose(mean_k, 280.0)
assert np.isclose(
    sd_k**2, 116_716.71671671672
)
assert np.isclose(se_k, 10.803551116032022)
assert np.allclose(
    ci_k, [258.8250398126, 301.1749601874],
    atol=1e-5,
)

summary = pd.Series({
    "n_customers": len(x),
    "mean_180d_kvnd": mean_k,
    "median_180d_kvnd": float(np.median(x)),
    "sd_customer_kvnd": sd_k,
    "se_mean_kvnd": se_k,
    "ci_lower_kvnd": float(ci_k[0]),
    "ci_upper_kvnd": float(ci_k[1]),
    "negative_share": float(np.mean(x < 0)),
    "zero_share": float(np.mean(x == 0)),
})
print(summary)
~~~

**Lưu ý:** các assert ở đây kiểm tra đúng số học ví dụ, không cho phép bỏ qua lỗi dữ liệu thực hoặc gọi phân phối này là phân phối khách hàng của doanh nghiệp.

## 31. Python — bootstrap CI cho mean lịch sử

~~~python
import numpy as np

# Tiếp nối biến values hoặc x ở mục 30.
rng = np.random.default_rng(20261215)
n = len(x)
n_boot = 4000
boot_means_k = np.empty(n_boot, dtype=float)

for b in range(n_boot):
    customer_sample = rng.choice(
        x, size=n, replace=True
    )
    boot_means_k[b] = customer_sample.mean()

ci_boot_k = np.quantile(
    boot_means_k, [0.025, 0.975]
)
print("Normal approx CI for mean (kVND):", ci_k)
print("Bootstrap percentile CI (kVND):", ci_boot_k)
print("Bootstrap SE (kVND):", boot_means_k.std(ddof=1))

assert len(boot_means_k) == 4000
assert ci_boot_k[0] < ci_boot_k[1]
~~~

Bootstrap có thể cho một khoảng khác nhẹ với **normal CI** vì percentile phụ thuộc mô phỏng, seed và dạng phân phối. **Không báo bootstrap interval như bằng chứng về tail D180–D364 chưa quan sát.** Nếu 1.000 người là census của đúng finite cohort, bootstrap vẫn đang giả lập một superpopulation hoặc cơ chế resampling, không tạo “sai số lấy mẫu” cho mean đã ghi nhận của chính census đó.

## 32. Python — scenario tail, CAC và sensitivity vì thiếu data

~~~python
import numpy as np
import pandas as pd

observed_180 = float(values.mean())
tail_scenarios_vnd = np.array(
    [30_000, 80_000, 140_000],
    dtype=float,
)
cac_vnd_per_acquired = 320_000

nominal_365 = observed_180 + tail_scenarios_vnd
net_of_cac = nominal_365 - cac_vnd_per_acquired
clv_cac = nominal_365 / cac_vnd_per_acquired
break_even_tail = cac_vnd_per_acquired - observed_180

assert np.allclose(
    nominal_365, [310_000, 360_000, 420_000]
)
assert np.allclose(
    net_of_cac, [-10_000, 40_000, 100_000]
)
assert np.isclose(break_even_tail, 40_000)

scenarios = pd.DataFrame({
    "scenario": ["Low", "Base", "High"],
    "tail_D180_D364_vnd": tail_scenarios_vnd,
    "nominal_clv365_vnd": nominal_365,
    "cac_vnd": cac_vnd_per_acquired,
    "net_of_cac_vnd": net_of_cac,
    "clv_to_cac": clv_cac,
})

# Phân tích thiếu dữ liệu RIÊNG: 100 người eligible khác
# thiếu outcome; đây KHÔNG phải sampling CI.
n_missing = 100
n_known = len(values)
total_known = float(values.sum())
missing_mean_assumptions = np.array(
    [-100_000, 0, 500_000],
    dtype=float,
)
full_mean_scenarios = (
    total_known + n_missing*missing_mean_assumptions
) / (n_known+n_missing)
assert np.allclose(
    full_mean_scenarios,
    [245_454.5454545, 254_545.4545455, 300_000],
    atol=.01,
)

print(scenarios)
print("Break-even future tail (VND):", break_even_tail)
print("Mean 180d under missingness assumptions:",
      full_mean_scenarios)
~~~

Code không được diễn giải CLV365 low/high là probabilistic 95% interval. Nếu người thiếu dữ liệu có contribution vượt xa các giả định −100k/0/+500k, dải sensitivity ở đây không phải bound chắc chắn.

## 33. SQL — value của mọi acquired customers, kể cả người không có booking

Ví dụ **PostgreSQL-style**, giả định warehouse đã có:

- **customer_cohort_snapshot**: một dòng duy nhất trên mỗi canonical_user_id, có cohort_id, acquired_at, matured_180d, source_complete_180d và CAC đã phân bổ theo contract.
- **customer_contribution_ledger**: mỗi entry có stable ledger_entry_id, canonical_user_id, occurred_at, signed net_contribution_vnd. Bảng đã khử replay và không ghi hai lần khoản refund/cost.
- Tất cả timestamp có timezone chuẩn; t0 là acquired_at của chính người dùng, 180 ngày được định nghĩa theo **elapsed days** trong ví dụ.

~~~sql
WITH cohort AS (
    SELECT
        c.canonical_user_id AS user_id,
        c.acquired_at AS t0,
        c.matured_180d,
        c.source_complete_180d,
        c.cac_allocated_vnd
    FROM customer_cohort_snapshot AS c
    WHERE c.cohort_id = 'demo-2026-01-01'
),
value_by_user AS (
    SELECT
        c.user_id,
        COALESCE(SUM(l.signed_net_contribution_vnd), 0)
            AS contribution_180d_vnd
    FROM cohort AS c
    LEFT JOIN customer_contribution_ledger AS l
      ON l.canonical_user_id = c.user_id
     AND l.occurred_at >= c.t0
     AND l.occurred_at < c.t0 + INTERVAL '180 days'
    GROUP BY c.user_id
),
evaluated AS (
    SELECT
        c.user_id,
        c.cac_allocated_vnd,
        CASE
            WHEN c.matured_180d IS TRUE
             AND c.source_complete_180d IS TRUE
            THEN v.contribution_180d_vnd
            ELSE NULL
        END AS value_180d_vnd
    FROM cohort AS c
    JOIN value_by_user AS v USING (user_id)
)
SELECT
    COUNT(*) AS n_acquired,
    COUNT(DISTINCT user_id) AS n_distinct_users,
    COUNT(value_180d_vnd) AS n_evaluable_180d,
    COUNT(*) - COUNT(value_180d_vnd)
        AS n_immature_or_incomplete,
    AVG(value_180d_vnd) AS mean_on_evaluable_vnd,
    SUM(value_180d_vnd) AS total_on_evaluable_vnd,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY value_180d_vnd
    ) AS median_on_evaluable_vnd,
    COUNT(*) FILTER (
        WHERE value_180d_vnd < 0
    ) AS n_negative_value,
    COUNT(*) FILTER (
        WHERE value_180d_vnd = 0
    ) AS n_zero_value,
    AVG(cac_allocated_vnd) AS mean_allocated_cac_vnd
FROM evaluated;
~~~

**Điểm dễ sai:** COALESCE về 0 chỉ đặt bên trong value_by_user sau khi xác định **không có dòng ledger**; còn người **chưa trưởng thành hoặc nguồn chưa đủ** thì value trong evaluated phải là **NULL, không phải 0**. Để gọi kết quả là mean của toàn cohort đã acquired, cần mọi người có mature và COMPLETE hoặc có mô hình/thiết kế xử lý missingness phù hợp.

**Chú ý về query:** HAVING count distinct không giải quyết tự động nếu một user bị nhân nhiều dòng **trong customer_cohort_snapshot**; phải kiểm tra uniqueness ở nguồn trước. Nếu n_acquired khác n_distinct_users, không được âm thầm coi mean đã hợp lệ. Một refund nhận sau ngày cutoff cần theo policy accounting rõ ràng; query này không tự backdate khoản điều chỉnh vào giai đoạn 180 ngày.

## 34. R base — tự đối chiếu mean, CI và các kịch bản

Đoạn R tự chứa, không cần file ngoài và **không chạy trong lượt biên soạn bài**:

~~~r
values_k <- rep(
  c(-100, 0, 300, 700, 1300),
  times=c(100, 300, 400, 150, 50)
)
n <- length(values_k)
mu <- mean(values_k)
s <- sd(values_k)
se <- s / sqrt(n)
ci <- mu + c(-1, 1)*1.96*se

stopifnot(
  n==1000,
  sum(values_k)==280000,
  isTRUE(all.equal(mu, 280)),
  isTRUE(all.equal(median(values_k), 300)),
  isTRUE(all.equal(
    unname(s), 341.6382834471522,
    tolerance=1e-8
  )),
  isTRUE(all.equal(
    unname(se), 10.803551116032022,
    tolerance=1e-8
  )),
  isTRUE(all.equal(
    unname(ci), c(258.8250398126,301.1749601874),
    tolerance=1e-7
  ))
)

tail_k <- c(30, 80, 140)
clv365_nominal_k <- mu + tail_k
cac_k <- 320
net_of_cac_k <- clv365_nominal_k - cac_k
break_even_tail_k <- cac_k - mu

stopifnot(
  isTRUE(all.equal(
    clv365_nominal_k, c(310,360,420)
  )),
  isTRUE(all.equal(
    net_of_cac_k, c(-10,40,100)
  )),
  isTRUE(all.equal(break_even_tail_k, 40))
)

missing_k <- c(-100, 0, 500)
full_mean_k <- (
  sum(values_k) + 100*missing_k
) / 1100
stopifnot(isTRUE(all.equal(
  full_mean_k, c(245.4545454545,
                 254.5454545455, 300),
  tolerance=1e-7
)))
print(list(
  n=n, mean_180d_kvnd=mu,
  sd_customer_kvnd=s, se_mean_kvnd=se,
  normal_CI95_mean_180d_kvnd=ci,
  nominal_365_scenarios_kvnd=clv365_nominal_k,
  net_of_cac_scenarios_kvnd=net_of_cac_k,
  missingness_sensitivity_kvnd=full_mean_k
))
~~~

R và Python cùng kết quả chứng tỏ **phép số học trên dữ liệu minh họa** nhất quán, **không xác thực dữ liệu doanh nghiệp, forecast tail hoặc mô hình có calibration tốt**.

## 35. Biểu đồ thế nào để không đánh tráo bất định?

Một trang báo cáo nên tách **phân phối theo khách hàng** và **giá trị trung bình/CI**:

1. **Histogram hoặc bar chart:** contribution 180d từng customer, gồm 0 và âm; trục y là số người.
2. **Mean + confidence interval:** riêng mean 180d và **sampling assumptions**.
3. **Scenario chart:** nominal CLV365 low/base/high, cùng một đường CAC 320k; caption “giả định tail chưa quan sát”.
4. **Waterfall theo value:** gross revenue → refunds → variable costs → contribution; sau đó mới trừ CAC nếu cùng unit.
5. **Calibration/backtest:** predicted vs realized mean trên matured cohorts, kèm cỡ mẫu, signed error và coverage.

Màu sắc hoặc shading không được làm người xem nghĩ **scenario envelope là 95% CI**. Chú thích nguồn, snapshot và loại interval nên đặt **ngay dưới hình**, không ẩn trong tài liệu phương pháp ít người đọc.

### Python — vẽ tách riêng cohort distribution và kịch bản

~~~python
import matplotlib.pyplot as plt
import numpy as np

# Tiếp nối values và scenarios ở mục 30/32.
levels_k = np.array([-100, 0, 300, 700, 1300])
frequencies = np.array([100, 300, 400, 150, 50])

fig1, ax1 = plt.subplots(figsize=(8, 4.5))
ax1.bar(
    [str(int(v)) for v in levels_k],
    frequencies,
)
ax1.set_xlabel("Contribution 180d / customer (nghìn VNĐ)")
ax1.set_ylabel("Số customers")
ax1.set_title("Phân phối lịch sử: âm, 0 và đuôi phải")
ax1.grid(axis="y", alpha=.2)
fig1.tight_layout()
plt.show()

fig2, ax2 = plt.subplots(figsize=(8, 4.5))
ax2.bar(
    ["Low", "Base", "High"],
    nominal_365/1000.0,
)
ax2.axhline(
    cac_vnd_per_acquired/1000.0,
    linestyle="--",
    label="CAC 320 nghìn VNĐ",
)
ax2.set_ylabel("Nominal CLV365 / customer (nghìn VNĐ)")
ax2.set_title(
    "BA KỊCH BẢN GIẢ ĐỊNH, KHÔNG PHẢI CI 95%"
)
ax2.legend()
ax2.grid(axis="y", alpha=.2)
fig2.tight_layout()
plt.show()
~~~

Các biểu đồ trên không hàm ý giá trị trong cột High có xác suất hay confidence được định lượng. Muốn vẽ **forecast distribution**, cần model xác suất và đánh giá coverage ngoài mẫu.

## 36. Mẫu báo cáo một trang: ba tầng bằng chứng và một quyết định

| Trường | Báo cáo mẫu trên dữ liệu giả định |
| --- | --- |
| **Đại lượng** | Contribution nominal 365 ngày từ acquisition, theo acquired customer, chưa trừ CAC |
| **Observed** | 1.000 matured users, 180d mean **280.000 VNĐ**, tổng **280 triệu VNĐ** |
| **Sự khác biệt giữa người** | SD **341,64 nghìn VNĐ**, median **300.000**, 10% âm, 30% zero |
| **Sampling CI cho mean 180d** | Approx 95% **258,83–301,17 nghìn VNĐ**, chỉ dưới sample/superpopulation assumptions |
| **Chưa quan sát** | Future tail D180–D364, model/policy chưa được backtest |
| **Giả định tail** | Low **30k**, base **80k**, high **140k** VNĐ / acquired user |
| **Forecast nominal CLV365** | Low **310k**, base **360k**, high **420k** VNĐ |
| **CAC theo cùng denominator** | **320k VNĐ/acquired customer**, đã phân bổ theo contract |
| **CLV365 − CAC** | Low **−10k**, base **+40k**, high **+100k** |
| **Điểm hòa vốn của tail** | **40k VNĐ/customer**, chưa chiết khấu |
| **Bất định chưa trong CI** | Tail model, missingness, drift, cost allocation, refunds, timing |
| **Hành động trước quyết định** | Backtest tail trên matured 365d cohorts, audit CAC/refunds, stress test theo kênh, theo dõi margin và privacy/guardrails |

Một đoạn diễn giải thích hợp:

> “Trong cohort tổng hợp gồm 1.000 acquired customers đã hoàn tất 180 ngày, contribution bình quân quan sát được là **280 nghìn VNĐ/người**. Nếu coi cohort như mẫu độc lập từ một quần thể ổn định, CI xấp xỉ 95% của **mean 180d** là **259–301 nghìn VNĐ**, nhưng khoảng này **không** chứa bất định dự báo của 185 ngày tiếp theo. Khi giả định tail 30/80/140 nghìn VNĐ, nominal CLV365 là **310/360/420 nghìn**, trong khi CAC giả định là 320 nghìn, khiến chênh giá trị có thể chuyển từ âm sang dương. Cần xác thực mô hình tail, cost/refund policy và tập khách hàng áp dụng trước khi tăng mức cam kết kinh doanh.”

Đoạn này không phóng đại một CI, không bỏ qua thông tin rủi ro và nêu rõ bước cần kiểm chứng.

## 37. Decision threshold giúp chuyển bất định thành việc cần làm

Một ước lượng có thể **đủ dùng** để ra quyết định nếu hành động không nhạy với sai số hợp lý, nhưng không có quy tắc chung cho mọi doanh nghiệp.

Ví dụ khi CAC=320k:

- Để nominal CLV365 **vượt CAC**, tail cần **lớn hơn 40k** trên acquired user.
- Low tail=30k → chênh **âm 10k**.
- Base tail=80k → chênh **dương 40k**.
- High tail=140k → chênh **dương 100k**.

Vì quyết định **đổi dấu** giữa low và base, cần ưu tiên học về **tail mean**, cost thực, missingness và nhóm khách tạo giá trị cao. Ngược lại, nếu một quyết định vẫn có lợi ích đủ lớn trong toàn bộ miền giả định có căn cứ, có thể xem xét canary/pilot cùng guardrails, **không biến điều đó thành chắc chắn 100%**.

Nếu CFO cần xác suất thua lỗ hay expected downside, phải có **mô hình xác suất** của revenue, margin, tail và CAC, không thể suy xác suất chỉ từ ba scenario.

## 38. Hạn chế diễn giải và rủi ro đạo đức của “khách hàng giá trị thấp”

Giá trị được đo phụ thuộc thời gian, hành động của doanh nghiệp và cách phân bổ chi phí:

- Một người contribution âm 180d có thể đang gặp lỗi hỗ trợ đáng được giải quyết, **không phải người kém giá trị về con người**.
- CLV dự báo thấp không được dùng làm lý do phủ nhận dịch vụ bắt buộc, quyền lợi hợp đồng, hỗ trợ an toàn hoặc đối xử bất công.
- Phân khúc theo CLV có thể phản ánh các biến proxy liên quan đến khả năng tiếp cận, thiết bị hoặc khu vực; cần kiểm tra kết quả gây bất lợi và giới hạn sử dụng.
- Privacy, consent, purpose limitation và minimization phải được áp dụng cho features/marketing channels.
- Dữ liệu CLV dễ nhạy cảm vì lịch sử giao dịch, refunds và nguồn thu; bảo vệ truy cập và không công bố giá trị cá nhân khi không cần.
- Các ước lượng **không phải định giá giá trị cá nhân**, chỉ là một thước đo đóng góp kinh tế trong một contract.

Đặc biệt, mục tiêu **tối đa CLV trong nhóm được liên hệ** có thể khuyến khích bỏ mặc những người khó phục vụ. Một chính sách phù hợp cần có **guardrails về chất lượng, an toàn, công bằng và nghĩa vụ phục vụ** ngoài chỉ số tài chính.

## 39. Bài tập độc lập: 500 acquired customers và ước lượng 365 ngày

Bộ dữ liệu này **hoàn toàn riêng** với cohort 1.000 người, ví dụ missing 1.100 người và A/B test 500/500 ở phần trước. Không gộp mẫu hoặc số tiền giữa các tình huống.

Giả định sản phẩm có **500 acquired customers** cùng t0, đã trưởng thành và có **180 ngày contribution** hoàn chỉnh, gồm người không mua và người có contribution âm. Không có discounting trong bài tập; mọi con số dưới đây là **nominal VNĐ**, margin đã trừ biến phí theo contract, nhưng chưa trừ CAC.

| Contribution 180d / customer | Số người |
| --- | ---: |
| **−50.000 VNĐ** | **50** |
| **0 VNĐ** | **200** |
| **+200.000 VNĐ** | **150** |
| **+500.000 VNĐ** | **80** |
| **+1.000.000 VNĐ** | **20** |
| **Tổng** | **500** |

Ước lượng tail D180–D364 chưa quan sát, ba giả định **trên mỗi acquired customer**:

| Scenario | Tail nominal contribution |
| --- | ---: |
| **Low** | **25.000 VNĐ** |
| **Base** | **75.000 VNĐ** |
| **High** | **150.000 VNĐ** |

**CAC theo mỗi acquired customer:** 260.000 VNĐ. Công thức mục tiêu:

\[
\mathrm{NominalCLV}_{365}
=\mathrm{ObservedMean}_{180}
+\mathrm{ForecastTail}_{180:365}.
\]

Không gọi tổng giá trị này là discounted PV hoặc causal incremental value.

### Câu hỏi

1. Đối soát số lượng, tính **tổng contribution 180d và mean** theo acquired customer.
2. Tính tỷ lệ contribution **âm, bằng 0, dương** và **median**. Vì sao median có thể khác mean?
3. Tính \(E[X^2]\), sample variance \(s^2\), sample SD \(s\) (trên **nghìn VNĐ**), rồi \(SE(\bar x)\).
4. Tính **normal/Wald CI xấp xỉ 95% của mean observed 180d**; giải thích rõ điều kiện sample/superpopulation.
5. Tại sao khoảng trên **không** là prediction interval 95% cho customer mới?
6. Tính **nominal CLV365** cho Low/Base/High.
7. Với CAC 260.000 VNĐ, tính **CLV365−CAC** theo từng kịch bản và **future tail cần thiết để hòa vốn**.
8. Một đồng nghiệp đề nghị lấy CI mean 180d rồi cộng 75.000 VNĐ và công bố là “CI 95% CLV365”. Nêu điều kiện giả định không thực tế đang bị bỏ qua.
9. **Tình huống missingness độc lập mở rộng:** ngoài 500 người có dữ liệu, còn **50 người eligible nhưng outcome bị thiếu**. Tính mean 180d trên đủ **550** người nếu contribution trung bình của 50 người thiếu lần lượt là **−50.000, 0, +400.000 VNĐ**. Đây có phải CI không?
10. Nếu một nhóm **chỉ gồm 20 khách có value 1 triệu** được chọn sau khi nhìn outcome để báo “CLV khách tiềm năng”, điều gì sai khi dùng mean đó làm giá trị toàn acquired cohort?
11. Nêu ít nhất bốn kiểm tra source/forecast trước khi dùng CLV để phân bổ ngân sách marketing.
12. Viết một readout 4–6 câu có observed mean, CI đúng nhãn, scenarios, CAC, uncertainty và hành động tiếp theo.

Hãy giải trước khi xem phần tự đối chiếu. Những người không mua vẫn nằm trong mẫu số, và **kịch bản kinh tế không thay cho bằng chứng nhân quả**.

## 40. Tự đối chiếu bài tập

### 40.1. Tổng contribution và mean

Đổi sang nghìn VNĐ cho gọn:

\[
\mathrm{Total}_{180}
=50(-50)+200(0)+150(200)+80(500)+20(1000)
=\boxed{87.500\ \text{nghìn VNĐ}}.
\]

Tức **87.500.000 VNĐ**. Giá trị bình quân trên 500 acquired customers:

\[
\boxed{\bar x=87.500/500=175\ \text{nghìn VNĐ}}
\quad(175.000\ \mathrm{VNĐ}).
\]

### 40.2. Cơ cấu và median

- Âm: \(50/500=\boxed{10\%}\).
- Bằng 0: \(200/500=\boxed{40\%}\).
- Dương: \((150+80+20)/500=\boxed{50\%}\).
- 250 người đầu sau khi sắp theo giá trị thuộc nhóm âm (50) + nhóm zero (200). Vị trí 250 là **0**, vị trí 251 là **200 nghìn**, nên median của 500 quan sát bằng \((0+200)/2=\boxed{100\ \text{nghìn VNĐ}}\).

Mean 175 nghìn cao hơn median 100 nghìn vì phân phối lệch phải, một số khách có value 500 nghìn/1 triệu kéo mean lên. **Median không dùng để thay mean khi mục tiêu là tổng contribution**; cả hai nên được báo với đúng câu hỏi.

### 40.3. Sample variance, SD, SE

\[
\overline{x^2}=
\frac{
50(50^2)+200(0^2)+150(200^2)
+80(500^2)+20(1000^2)
}{500}
=\boxed{92.250}.
\]

\[
s^2=\frac{500}{499}(92.250-175^2)
=\boxed{61.748{,}50}\quad
\left[(\text{nghìn VNĐ})^2\right].
\]

\[
s\approx\boxed{248{,}49\ \text{nghìn VNĐ}},\qquad
SE(\bar x)=\frac{s}{\sqrt{500}}
\approx\boxed{11{,}11\ \text{nghìn VNĐ}}.
\]

### 40.4. Khoảng tin cậy xấp xỉ 95% của mean 180d

\[
175\pm1{,}96(11{,}11292)
\approx\boxed{[153{,}22;\ 196{,}78]}
\quad\text{nghìn VNĐ}.
\]

Khoảng này nói về **mean trong một hypothetical larger population** mà 500 khách là một mẫu độc lập đại diện dưới giả định normal approximation. Nếu 500 là **census của toàn finite cohort** đang mô tả, giá trị mean 175 nghìn đã biết chính xác theo ledger COMPLETE; không có sampling uncertainty cho mean chính cohort ấy.

### 40.5. Tại sao không phải individual predictive interval?

Khách trong sample có giá trị từ **−50 tới 1.000 nghìn VNĐ**, với 40% bằng 0. CI mean 153,22–196,78 nghìn **hẹp vì N=500**, không phản ánh độ phân tán giữa các khách. Muốn cá nhân 95% predictive coverage, cần một predictive distribution và kiểm định out-of-time coverage, không lấy CI mean để gắn cho khách mới.

### 40.6. Ba kịch bản CLV365

\[
\mathrm{Low}=175+25=\boxed{200\ \text{nghìn VNĐ}},
\]

\[
\mathrm{Base}=175+75=\boxed{250\ \text{nghìn VNĐ}},
\]

\[
\mathrm{High}=175+150=\boxed{325\ \text{nghìn VNĐ}}.
\]

Đây là **ba assumptions về tail**, không phải ba quantiles có xác suất đã được hiệu chỉnh.

### 40.7. So CAC và điểm hòa vốn

CAC=260 nghìn:

| Scenario | CLV365 | **CLV365−CAC** |
| --- | ---: | ---: |
| **Low** | **200 nghìn** | **−60 nghìn VNĐ** |
| **Base** | **250 nghìn** | **−10 nghìn VNĐ** |
| **High** | **325 nghìn** | **+65 nghìn VNĐ** |

\[
\mathrm{BreakEvenTail}=260-175
=\boxed{85\ \text{nghìn VNĐ/customer}}.
\]

Kịch bản base tail 75 nghìn **dưới break-even 10 nghìn**. Không kết luận chắc chắn cohort bị lỗ toàn diện vì chưa đánh giá discounting, overhead, giá trị ngoài horizon và độ bất định của margin/CAC.

### 40.8. Vấn đề khi cộng 75 nghìn vào CI

Nếu tail là **hằng số biết chính xác** và quần thể/maturity không đổi, cộng 75 nghìn dịch CI sampling mean thành **[228,22;271,78] nghìn VNĐ**. Nhưng đây là **CI có điều kiện giả định tail không có bất định**, không đo uncertainty thật của forecast tail hoặc market drift. Không gọi nó là CI 95% CLV365 khi điều kiện chưa được xác minh.

### 40.9. Sensitivity 50 người missing

500 người quan sát có tổng **87.500 nghìn VNĐ**. Với 50 người chưa biết contribution bình quân \(m\) (nghìn VNĐ):

\[
\mu_{550}=\frac{87.500+50m}{550}.
\]

| Mean giả định của 50 missing users | Mean 180d trên đủ 550 users |
| --- | ---: |
| **−50 nghìn VNĐ** | \(\boxed{154{,}55\ \text{nghìn VNĐ}}\) |
| **0 nghìn VNĐ** | \(\boxed{159{,}09\ \text{nghìn VNĐ}}\) |
| **+400 nghìn VNĐ** | \(\boxed{195{,}45\ \text{nghìn VNĐ}}\) |

Đây là **sensitivity scenarios**, không phải statistical CI hay chứng minh missing at random.

### 40.10. Không chọn nhóm dựa trên outcome để nói về toàn cohort

Chỉ giữ 20 người ở nhóm value 1 triệu sau khi biết kết quả tạo **selection on outcome** và đẩy mean lên cực cao. Đó là thống kê về một subgroup xác định bằng kết quả, không phải khả năng dự báo trước thời điểm ra quyết định hay mean của 500 acquired customers.

### 40.11. Các kiểm tra cần có

Có thể chọn các kiểm tra sau: canonical ID/dedup; sourced ledger/refunds/variable cost; maturity 180d/365d; completeness và late adjustments; CAC phân bổ theo cùng acquired denominator; đối soát zero/negative value; feature availability tại scoring time; train/validation/test theo thời gian; calibration trên matured cohorts; coverage theo kênh và decile; source drift; consent/fairness và guardrails nếu dùng để nhắm mục tiêu.

### 40.12. Readout mẫu

> “Trong bộ 500 acquired customers giả định đã đủ 180 ngày, contribution bình quân quan sát là **175 nghìn VNĐ/customer**, với median **100 nghìn** và một phần đáng kể khách bằng 0. Nếu suy ra một larger superpopulation bằng giả định mẫu độc lập, CI normal xấp xỉ 95% của **mean lịch sử 180d** là **153–197 nghìn**, không phải khoảng dự báo cho người mới. Với tail D180–D364 giả định 25/75/150 nghìn, nominal CLV365 là **200/250/325 nghìn** so với CAC **260 nghìn**, vì thế chênh sau CAC có thể âm hoặc dương. Cần kiểm định tail trên mature 365d cohorts, kiểm tra missing/refund và cost allocation trước khi điều chỉnh chiến lược acquisition.”

## 41. Những sai lầm thường gặp và cách khắc phục

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| **Revenue = contribution = CLV** | Bỏ qua cost, refunds và horizon | Ghi economic contract cụ thể |
| **Chỉ đếm buyers** | Mean acquired CLV bị phóng đại | Bao gồm users zero/negative |
| **Đếm booking thành customer** | Sai denominator và dependence | Canonical user-level aggregation |
| **Một cohort chưa trưởng thành bị gán 0 full 365d** | Right censoring | Matured cohorts hoặc censoring-aware model |
| **Thiếu source được coi là 0** | Measurement bias | Completeness gate và missing sensitivity |
| **Ghi lại refund sau ngày kết sổ tùy tiện** | Mean thay đổi không giải thích được | Accounting/restatement policy |
| **Cắt contribution âm về 0** | Thổi phồng mean, bỏ rủi ro | Giữ signed ledger theo contract |
| **CI mean gọi là khoảng 95% khách cá nhân** | Trộn parameter với predictive uncertainty | Tách SD, SE, PI và calibration |
| **Normal CI của mean là CI CLV365** | Bỏ model tail | Gắn nhãn 180d-only và tail sensitivity |
| **Scenario Low/High gọi CI** | Không có coverage xác suất | Ghi đây là assumptions |
| **Bootstrap giải quyết hết bias** | Không chữa thiếu refund/model drift | Multi-layer uncertainty và QA |
| **Resample từng order cho customer mean** | Phá correlation trong user | Resample customer hoặc đúng cluster |
| **Cohort là census nhưng báo sample CI thiếu giải thích** | Estimand không rõ | Chỉ dùng CI cho target superpopulation |
| **Dùng future behavior như feature at t0** | Target leakage | As-of feature snapshot |
| **Random split thay out-of-time test** | Không đánh giá drift | Temporal validation |
| **MAE tốt nghĩa là mean calibrated** | Individual errors có thể bù nhau | Báo signed bias và calibration |
| **Mean calibrated nghĩa là PI calibrated** | Interval có thể quá hẹp | Đo empirical coverage theo cohort/segment |
| **CLV/CAC cơ sở >1 nghĩa chắc có lãi** | Bỏ uncertainty và fixed cost | Stress scenario, discount, cost assumptions |
| **Đổi unit margin/booking thành margin/user tùy tiện** | Sai giá trị tăng thêm | Giữ đúng user/booking grain |
| **High-value propensity = high uplift** | Có thể cannibalize giá trị | Randomized incremental test |
| **A/B phân tích chỉ opened/clicked** | Selection hậu treatment | ITT theo assignment |
| **Có p-value nhỏ nghĩa tác động đáng tiền** | Không xét effect size/cost | Economic threshold và guardrails |
| **Không xét equity/privacy trong targeting** | Có thể gây bất lợi | Guardrails và kiểm toán |

## 42. Quy trình báo cáo bất định có thể kiểm toán

~~~mermaid
flowchart TD
    A["Câu hỏi kinh doanh: value gì và quyết định nào?"] --> B["Chốt cohort, grain, t0, horizon, currency và cost"]
    B --> C["QA identity, ledger, refunds, CAC và maturity"]
    C --> D["Tạo customer-level contribution gồm 0/âm"]
    D --> E["Observed stats: mean, median, SD và phân phối"]
    E --> F["Sampling uncertainty: SE/CI đúng target"]
    F --> G["Forecast remaining tail: model/version"]
    G --> H["Out-of-time validation và interval coverage"]
    H --> I["Scenario, missingness, drift và discount sensitivity"]
    I --> J["So CAC/cost, decision threshold và guardrails"]
    J --> K{"Là forecast hay causal policy effect?"}
    K -->|"Forecast"| L["Báo point estimate + CI đúng nhãn + scenarios"]
    K -->|"Causal"| M["Holdout/A-B theo assignment, ITT value"]
    L --> N["Decision memo, sources, caveats và owner"]
    M --> N
    N --> O["Theo dõi drift, refunds và restatement"]
~~~

Không cần cố gom mọi thông tin vào một khoảng duy nhất. Điều có giá trị cho người ra quyết định là **biết con số nào đã quan sát, con số nào là dự báo, phạm vi nào được suy luận thống kê bảo vệ, giả định nào có thể làm kết luận đổi dấu và hành động học thêm có lợi nhất**.

## 43. Checklist trước khi công bố ước lượng customer value

### Estimand và mẫu số

- [ ] Ghi **revenue/gross margin/contribution**, không dùng nhãn CLV chung chung.
- [ ] Có horizon 90/180/365 ngày hoặc lifetime rõ, không trộn các mốc.
- [ ] Nêu acquired/cohort/customer population và t0.
- [ ] Grain là canonical customer; booking và event được gom đúng người.
- [ ] Bao gồm người chưa mua, người value=0 và value âm theo contract.
- [ ] Không gọi CLV nominal là discounted PV khi chưa chiết khấu toàn bộ flows.
- [ ] Có currency, thời điểm giá trị tiền, CAC scope và margin/cost definitions.
- [ ] Nếu CAC trừ vào CLV, mẫu số per acquired customer và cost allocation đồng nhất.

### Dữ liệu và thời gian

- [ ] Các cohort được so cùng maturity hoặc dùng censoring-aware method hợp lệ.
- [ ] Source ledger, payment, refund, variable cost và identity đã được đối soát.
- [ ] Không có duplicate booking/order/customer, JOIN fanout hoặc refund double count.
- [ ] Không tự điền missing source thành 0; có completeness flags và watermark.
- [ ] Có chính sách late adjustments, restatement và as-of snapshot.
- [ ] Feature được chốt đúng thời điểm scoring, không có post-t0 leakage.
- [ ] Có kiểm tra distribution drift theo acquisition cohort/channel/market.
- [ ] Có báo missingness/unknown population và sensitivity khi cần.

### Độ bất định và dự báo

- [ ] Báo mean, median, SD, zero/negative share và tails khi có ích.
- [ ] SE/CI dùng đúng unit resampling và sampling/superpopulation assumptions.
- [ ] Không gọi CI của mean là prediction interval cá nhân.
- [ ] Forecast future tail được tách khỏi observed value.
- [ ] Low/Base/High được ghi là **scenarios**, không dán nhãn 95% CI.
- [ ] Nếu có predictive/forecast intervals, đã kiểm định coverage out-of-time.
- [ ] Có calibration, signed bias, MAE/RMSE và subgroup checks phù hợp mục tiêu.
- [ ] Mô hình giữ full cohort và negative/zero values; không train chỉ trên buyers.
- [ ] Có sensitivity với retention, repeat rate, margin, CAC, refunds và discount.
- [ ] Nếu phụ thuộc hoặc cluster, inference dùng đúng đơn vị phân bổ/lấy mẫu.

### Quyết định, nhân quả và trách nhiệm

- [ ] Có decision threshold và ghi khi nào kịch bản làm đổi dấu kết luận.
- [ ] Không coi high-CLV prediction là high-incremental-treatment-effect.
- [ ] Nếu ra quyết định marketing intervention, có thiết kế holdout/counterfactual hợp lệ.
- [ ] A/B dùng ITT denominator và đúng randomization unit; không chỉ opened/clicked.
- [ ] Có guardrails về privacy, fairness, opt-out, service quality, refund/fraud.
- [ ] Không dùng “giá trị thấp” như nhãn đánh giá phẩm giá con người.
- [ ] Báo nguồn, snapshot, metric/model version và người chịu trách nhiệm.
- [ ] SQL/Python/R, assumptions, CI method và backtest được lưu để tái lập.
- [ ] Kết luận phân biệt **số quan sát, dự báo, độ bất định, giới hạn và việc cần kiểm chứng**.

**Ghi nhớ:** Một ước lượng customer value đáng tin không chỉ có **giá trị điểm** mà còn phải nói **nó là giá trị gì, của ai, ở thời điểm nào, trong bao lâu, được quan sát bao nhiêu phần và còn phải dự báo bao nhiêu phần**. **CI của mean không bảo vệ ta khỏi mọi sai số**, dải kịch bản không phải CI, và customer value cao không chứng minh chiến dịch tạo value tăng thêm. Hãy trình bày rõ các tầng bất định, độ nhạy của quyết định và kế hoạch kiểm chứng trước khi sử dụng CLV cho khuyến nghị kinh doanh.
