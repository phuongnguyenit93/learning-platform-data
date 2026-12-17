# Phân tích kịch bản cơ sở, thuận lợi và bất lợi

Một đội vận hành nền tảng cho thuê lưu trú cần chốt số nhân sự hỗ trợ khách hàng **trước tháng 01/2027**. Nhu cầu đặt phòng tháng tới chưa biết: lưu lượng truy cập có thể cao hoặc thấp, tỷ lệ chuyển đổi và hủy thay đổi, thời gian xử lý mỗi yêu cầu hỗ trợ cũng có thể khác kỳ vọng. Nếu chỉ lấy một dự báo điểm, ví dụ “cần 396 giờ hỗ trợ”, rồi tuyển đúng ba nhân sự, nhóm có thể thiếu năng lực ở tháng nhu cầu cao. Nhưng nếu dự phòng năm nhân sự cho mọi tình huống, chi phí cố định có thể dư thừa khi nhu cầu thấp.

**Phân tích kịch bản cơ sở, thuận lợi và bất lợi** giúp nhìn rõ những kết quả có thể xảy ra **với cùng một quyết định được chốt trước**, những giả định nào tạo khác biệt, phương án nào hiệu quả trong từng kịch bản và lựa chọn sẽ đảo chiều khi xác suất hay chi phí thay đổi.

Trong bài thuộc chương **Hỗ trợ quyết định**, module **DATA_ANALYTICS**, người học sẽ chuyển câu hỏi kinh doanh thành mô hình dữ liệu định lượng bằng **Python/pandas/NumPy**, xây cây chỉ số, tạo ba kịch bản kết hợp các yếu tố liên quan, tính lợi nhuận đóng góp và nhu cầu hỗ trợ, so ba phương án nhân sự, đọc **ma trận payoff–regret**, phân tích hòa vốn, độ nhạy, stress test, EVPI và đề xuất một quyết định có điều kiện.

> **Tất cả lưu lượng, tỷ lệ, chi phí, nhân sự, tên tình huống và kết quả số trong bài đều do bài học dựng để giảng dạy.** Không có dữ liệu nội bộ hoặc ngân sách thật được truy cập. Kỳ quyết định **01/2027** là tương lai so với mốc dựng kế hoạch **15/12/2026 00:00 UTC**; không có actual tháng 01/2027 ở thời điểm ra quyết định. Những “xác suất” trong phần expected value chỉ là **trọng số giả định để minh họa**, không phải xác suất dự báo đã được hiệu chuẩn. Các ô Python là mã thực hành có assertions, **không được chạy trong lượt biên soạn Markdown này**; Content QA học thuật và thực thi thuộc bước sau.

## 1. Mục tiêu học tập

Sau bài này, người đọc có thể:

1. Phân biệt **phân tích kịch bản** với dự báo điểm, khoảng tin cậy, forecast quantile và thí nghiệm nhân quả.
2. Xác định **một quyết định phải chốt trước khi kết quả xảy ra**, đơn vị đo, chân trời, owner và các ràng buộc.
3. Thiết lập ba kịch bản **cơ sở, thuận lợi, bất lợi** bằng các bộ giả định *đồng thời*, không trộn các biến một cách vô căn cứ.
4. Lập **driver tree** cho lượt truy cập → đặt phòng → giá trị giao dịch → doanh thu nền tảng → lợi nhuận đóng góp.
5. Dịch số booking thành **ticket support và giờ lao động** theo tỷ lệ phát sinh ticket và thời gian xử lý.
6. Giữ đúng **đơn vị**: lượt truy cập, bookings kỳ vọng, triệu VND, ticket, giờ và FTE.
7. Chọn rõ **decision alternatives** và tính chi phí nhân sự, thiếu giờ xử lý và payoff trong từng trạng thái.
8. Nhận biết **cùng một kịch bản thuận lợi về doanh thu có thể gây bất lợi cho năng lực phục vụ**.
9. Tính **payoff matrix**, phương án tối ưu nếu biết trước trạng thái và **regret matrix**.
10. So các quy tắc **maximin**, **minimax regret** và **expected value** khi có trọng số kịch bản có cơ sở.
11. Hiểu điều kiện áp dụng của **trọng số kịch bản**, sự khác biệt giữa “illustrative weights” và xác suất xác nhận bằng dữ liệu.
12. Tính **EVPI** (giá trị kỳ vọng của thông tin hoàn hảo) nhưng không nhầm với ROI của công cụ phân tích.
13. Tính ngưỡng **hòa vốn của xác suất kịch bản thuận lợi** và ngưỡng chi phí thiếu năng lực.
14. Thực hiện **one-way sensitivity**, two-way sensitivity và tornado chart, hiểu tương tác phi tuyến tại giới hạn capacity.
15. Thiết kế **stress test ngoài ba kịch bản**, làm rõ khi nào phương án từng bị coi là thừa trở nên hữu ích.
16. Kiểm tra **dữ liệu có sẵn tại ngày quyết định**, chất lượng lịch sử và phương pháp tạo kịch bản.
17. Viết khuyến nghị có điều kiện với trigger/guardrail/owner, không che dấu bất đồng giữa các tiêu chí quyết định.
18. Tránh những lỗi như cộng tỷ lệ thay vì nhân, nhầm gross với net bookings, double-count cost, suy nhân quả hoặc coi expected value là kết quả chắc chắn.

## 2. Câu hỏi kinh doanh: chốt nhân sự cho tháng 01/2027

**Quyết định được giao trong ví dụ:** Chọn **3, 4 hoặc 5 FTE** hỗ trợ khách hàng cho **tháng 01/2027**, chốt vào **15/12/2026**. Giả định các nhân sự là *capacity đã được cam kết*, không thể tự thay đổi ngay khi thấy nhu cầu thực tế. Mỗi FTE tạo **140 giờ xử lý hữu ích/tháng** sau khi trừ nghỉ, họp, đào tạo và thời gian không trực tiếp xử lý ticket.

| Thành phần | Quy tắc bài học | Đơn vị |
| --- | --- | --- |
| Kỳ mục tiêu | 01/01–31/01/2027, theo lịch UTC minh họa | tháng |
| Mốc ra quyết định | 15/12/2026 00:00 UTC | timestamp |
| Chủ quyết định giả định | Vận hành Support cùng Finance | role |
| Lựa chọn | **3 FTE**, **4 FTE**, **5 FTE** | nhân sự tương đương toàn thời gian |
| Năng suất khả dụng | **140** giờ/FTE/tháng | giờ |
| Chi phí cam kết | **16 triệu VND/FTE/tháng** | triệu VND |
| Tổn thất khi thiếu năng lực | **1 triệu VND/giờ không phục vụ** | triệu VND/giờ |
| Đơn vị payoff | Lợi nhuận đóng góp sau nhân sự và chi phí thiếu năng lực | triệu VND |
| Tình huống | Bất lợi, cơ sở, thuận lợi | joint assumptions |
| Trọng số xác suất | **Không bắt buộc**; sau đó minh họa p=25%/50%/25% | chỉ là giả định |
| Bắt buộc báo | MAE dự báo lịch sử nếu có, scenario assumptions, payoff, regret, sensitivity, triggers | scorecard |

**Tổn thất 1 triệu VND/giờ thiếu phục vụ** là một cách đơn giản hóa để đại diện cho chargeback, bồi hoàn, overtime, churn hoặc rủi ro chất lượng. Nó **không phải chi phí đã đo được** và chưa mô hình hóa peak hours, hàng đợi, khả năng chuyển ticket sang ngày khác, outsourcing hay quan hệ nhân quả tới mất booking. Nếu chi phí thật thấp hoặc cao hơn, kết luận có thể đảo. Bài sẽ tính ngưỡng đảo chiều thay vì giả vờ con số này chắc chắn.

### 2.1. Phạm vi quyết định và điều gì giữ nguyên

Bài cố định:

- Thuế, chi phí vốn, chi phí gián tiếp khác, thời gian tuyển người, luật lao động và lạm phát **ngoài phạm vi**.
- **Take rate 12%** trên tổng giá trị booking hoàn tất ở cả ba kịch bản.
- Chi phí biến đổi ngoài support staffing là **0,06 triệu VND/net booking**; không bao gồm chi phí nhân viên và tổn thất thiếu giờ, để tránh đếm đôi.
- Quyết định FTE **không làm thay đổi** sessions, conversion, cancellation hoặc AOV trong mô hình đơn giản này.
- Dữ liệu kịch bản là **mức kỳ vọng kế toán**; số bookings/tickets kỳ vọng có thể là số lẻ. Không coi 877,2 bookings là 0,2 giao dịch quan sát được.
- Không có các quyết định phản ứng giữa kỳ; nếu được phép thuê thời vụ theo giờ hoặc làm overtime, cần thêm phương án và lập lại bài toán.

Nếu thiếu dịch vụ support thực sự khiến khách hủy booking hoặc giảm conversion, giả định “nhu cầu độc lập với staffing” không còn đúng. Khi đó cần mô hình **feedback và dynamic decisions**, không tự gán kết quả của bài là tác động nhân quả của số FTE.

### 2.2. Phân tích kịch bản không tự trả lời câu hỏi nhân quả

Một bảng cho thấy *payoff nếu trạng thái A xảy ra và ta chọn phương án B* là **mô hình điều kiện trên giả định**. Nó không chứng minh phương án B **gây ra** mức conversion cụ thể hoặc chính sách hỗ trợ mới làm tăng booking. Nếu muốn đo causal effect của service level lên retention/cancellation cần experiment, quasi-experiment hoặc mô hình cấu trúc có dữ liệu kiểm định.

### 2.3. Ba loại bất định khác nhau

| Loại | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **Thị trường** | Sessions, conversion, giá booking tháng 01 chưa biết | Base/up/down joint scenarios; forecasting |
| **Vận hành** | Ticket per booking và handling time thay đổi | Capacity scenario, staffing, stress |
| **Tham số mô hình/chi phí** | Chi phí 1 triệu/giờ thiếu có thể sai | Sensitivity, break-even và data validation |

Không trộn **mức xấu về thị trường** với **tình huống xấu nhất về vận hành**. Tháng nhu cầu yếu có thể làm lợi nhuận thấp nhưng lại ít cần nhân sự; tháng nhu cầu cao có thể tăng đóng góp kinh doanh nhưng gây thiếu giờ support.

## 3. Cây chỉ số từ đầu vào đến payoff

### 3.1. Cùng một driver tree cho cả ba kịch bản

Từ sessions có đủ điều kiện (không phải page views hoặc user count), ta mô hình:

\[
\boxed{
GrossBookings
=QualifiedSessions\times ConversionRate.
}
\]

\[
\boxed{
NetBookings
=GrossBookings\times(1-CancellationRate).
}
\]

\[
\boxed{
GBV_{\mathrm{triệu}}
=NetBookings\times ABV_{\mathrm{triệu/booking}}.
}
\]

\[
\boxed{
PlatformRevenue_{\mathrm{triệu}}
=GBV_{\mathrm{triệu}}\times TakeRate.
}
\]

\[
\boxed{
VariableCost_{\mathrm{triệu}}
=NetBookings\times CostPerNetBooking_{\mathrm{triệu}}.
}
\]

\[
\boxed{
PreSupportContribution
=PlatformRevenue-VariableCost.
}
\]

\[
\boxed{
ExpectedTickets
=NetBookings\times TicketsPerNetBooking.
}
\]

\[
\boxed{
SupportHours
=ExpectedTickets\times AHT_{\mathrm{giờ/ticket}}.
}
\]

Với \(k\in\{3,4,5\}\) FTE, năng lực:

\[
\boxed{
CapacityHours(k)=140k.
}
\]

Giờ thiếu:

\[
\boxed{
ShortageHours(s,k)
=\max(SupportHours_s-140k,0).
}
\]

Payoff cuối cùng, tính bằng **triệu VND**:

\[
\boxed{
Payoff(s,k)
=PreSupportContribution_s-16k
-\lambda\max(SupportHours_s-140k,0),
}
\]

trong đó \(\lambda=1\) triệu VND/giờ ở minh họa chính. **Chi phí cố định nhân sự** và **tổn thất giờ thiếu** là hai mục khác nhau, không tính ngầm chi phí nhân viên thêm một lần trong variable cost.

### 3.2. Sơ đồ luồng

~~~text
Qualified sessions
    │ × Conversion rate
    ▼
Gross bookings
    │ × (1 − Cancellation rate)
    ▼
Net bookings ───────────────┐
    │ × Average booking value│ × Tickets per net booking
    ▼                         ▼
Completed GBV             Support tickets
    │ × Take rate              │ × Handling hours / ticket
    ▼                          ▼
Platform revenue           Required support hours
    │                           │
    │ − Other variable cost     │ compare with FTE × 140
    ▼                           ▼
Pre-support contribution   Shortage hours
    │                           │
    └──────────┬────────────────┘
               │ − FTE × 16 triệu VND
               │ − shortage × λ triệu VND/hour
               ▼
      Payoff for each scenario × FTE option
~~~

**Mỗi mũi tên là một giả định có thể kiểm chứng.** Ví dụ, “TicketsPerNetBooking” có thể tăng khi nhiều người gặp lỗi nghiêm trọng, nhưng cũng có thể giảm khi self-service cải thiện. Vì vậy không chỉ nhập một số ticket volume mà không biết nguồn tác động.

### 3.3. Gross, net, GBV và revenue khác nhau

Nếu kịch bản cơ sở có **1.600 gross bookings** và **10% hủy**, thì **1.440 net bookings**. Với ABV **1,8 triệu VND/booking**, GBV hoàn tất là **2.592 triệu VND**, nhưng **doanh thu nền tảng không phải 2.592 triệu** nếu doanh nghiệp chỉ thu **12% take rate**. Revenue là:

\[
\boxed{
2.592\times0{,}12=\boxed{311{,}04\text{ triệu VND}}.
}
\]

Nếu lấy GBV làm revenue rồi trừ chi phí, ta sẽ **thổi phồng payoff**. Nếu take rate thay đổi theo nhóm sản phẩm hoặc cancellation có phí riêng, phải thay công thức bằng dữ liệu thực tế và ghi rõ.

## 4. Xây ba bộ giả định có quan hệ với nhau

### 4.1. Bảng đầu vào

Ba kịch bản dùng **cùng công thức** nhưng thay **các biến đồng thời**:

| Driver | **Bất lợi** | **Cơ sở** | **Thuận lợi** |
| --- | ---: | ---: | ---: |
| Qualified sessions/tháng | **30.000** | **40.000** | **50.000** |
| Conversion rate | **3,4%** | **4,0%** | **4,5%** |
| Cancellation rate | **14%** | **10%** | **8%** |
| ABV, triệu VND/net booking | **1,65** | **1,80** | **1,90** |
| Platform take rate | **12%** | **12%** | **12%** |
| Variable cost, triệu VND/net booking | **0,06** | **0,06** | **0,06** |
| Tickets/net booking | **0,65** | **0,55** | **0,50** |
| AHT, giờ/ticket | **0,60** | **0,50** | **0,45** |

Nhóm **thuận lợi** giả định marketing/demand tốt hơn, conversion cao, hủy thấp, AOV cao, tỷ lệ ticket và thời gian xử lý thấp hơn. Dù vậy, **số booking quá lớn vẫn khiến tổng giờ support cao hơn**. Nhóm **bất lợi** giả định nhu cầu yếu, hủy cao và mỗi booking phát sinh nhiều việc hỗ trợ hơn; nhưng tổng booking thấp nên tổng giờ support vẫn thấp hơn mức cơ sở.

**Đây là bộ giả định có cấu trúc, không phải mẫu đã được ước lượng từ dữ liệu thật.** Trong triển khai, cần nguồn và chủ sở hữu cho từng driver: forecast sessions, regression/historical conversion, cancellation cohort, ABV, take rate hợp đồng, cost accounting, support ticket rates và handling-time distribution.

### 4.2. Tránh “mỗi biến tự chọn quantile riêng” mà không xét phụ thuộc

Nếu chọn **P90 sessions**, **P90 conversion**, **P90 ABV**, **P10 cancellations**, **P10 tickets per booking** riêng rẽ, một “thuận lợi” ghép từ các cận trên/cận dưới có thể **không có tính khả tín chung**. Các biến có thể phụ thuộc vào:

- price/promotions: tăng conversion nhưng giảm ABV hoặc take rate;
- campaigns: tăng sessions nhưng có thể làm conversion thấp hơn do traffic mix;
- source/market expansion: tăng booking kèm ticket rate cao do onboarding;
- operational incident: tăng cancellations, ticket rate, AHT đồng thời;
- seasonality và capacity supply: tạo constraint chung giữa traffic và conversion.

Một scenario nên là **narrative + joint driver values + evidence**. Có thể lấy từ lịch sử các giai đoạn tương tự, model dự báo **joint distribution**, giả định chuyên gia với kiểm tra consistency hoặc simulation tôn trọng tương quan. **Không gọi ba scenarios là P10/P50/P90** nếu chúng chưa được hiệu chuẩn theo một mô hình xác suất chung; và dù có P10/P50/P90 của một KPI, không tự suy mỗi driver nhận cùng percentile.

### 4.3. Kịch bản cơ sở không nhất thiết là kỳ vọng xác suất

“Cơ sở” ở đây là **tập giá trị lập kế hoạch trung tâm**, **không có nghĩa** mọi driver đều là trung bình hoặc có xác suất xảy ra chính xác 50%. Do các phép nhân:

\[
\boxed{
E[X\cdot Y]\neq E[X]E[Y]
}
\]

nói chung khi X,Y phụ thuộc. Tương tự, \(E[\max(H-C,0)]\neq \max(E[H]-C,0)\) nói chung. Một “kịch bản trung bình” đưa thẳng vào công thức phi tuyến **không thể thay thế** tính kỳ vọng trên phân phối trạng thái.

## 5. Tính kết quả cho từng kịch bản

### 5.1. Funnel và biên đóng góp

| Kết quả | **Bất lợi** | **Cơ sở** | **Thuận lợi** |
| --- | ---: | ---: | ---: |
| Gross bookings kỳ vọng | **1.020** | **1.600** | **2.250** |
| Net bookings kỳ vọng | **877,2** | **1.440** | **2.070** |
| Completed GBV, triệu VND | **1.447,38** | **2.592,00** | **3.933,00** |
| Platform revenue, triệu VND | **173,6856** | **311,04** | **471,96** |
| Other variable cost, triệu VND | **52,6320** | **86,40** | **124,20** |
| **Pre-support contribution, triệu VND** | **121,0536** | **224,64** | **347,76** |

Tính mẫu ở kịch bản bất lợi:

\[
\boxed{
30.000\times0{,}034
=\boxed{1.020\text{ gross bookings}}.
}
\]

\[
\boxed{
1.020(1-0{,}14)
=\boxed{877{,}2\text{ net bookings kỳ vọng}}.
}
\]

\[
\boxed{
877{,}2(1{,}65\times0{,}12-0{,}06)
=\boxed{121{,}0536\text{ triệu VND}}.
}
\]

**Không làm tròn bookings ở mỗi phép nhân** nếu đang tính expected values; chỉ làm tròn khi trình bày. Một forecast kỳ vọng 877,2 không phải thực tế phát sinh 0,2 booking, mà là trung bình mô hình trên các khả năng.

### 5.2. Nhu cầu giờ hỗ trợ

| Kết quả | **Bất lợi** | **Cơ sở** | **Thuận lợi** |
| --- | ---: | ---: | ---: |
| Tickets kỳ vọng | **570,18** | **792,00** | **1.035,00** |
| AHT, giờ/ticket | 0,60 | 0,50 | 0,45 |
| **Support hours kỳ vọng** | **342,108** | **396,00** | **465,75** |
| 3 FTE capacity | 420 | 420 | 420 |
| 4 FTE capacity | 560 | 560 | 560 |
| 5 FTE capacity | 700 | 700 | 700 |

Ví dụ thuận lợi:

\[
\boxed{
2.070\times0{,}50\times0{,}45
=\boxed{465{,}75\text{ giờ}}.
}
\]

Ba FTE chỉ có **420 giờ**, tức thiếu **45,75 giờ** nếu demand thuận lợi và không có nguồn bổ sung. Bốn FTE có 560 giờ, đủ xét **tổng giờ của tháng**.

**Đủ tổng giờ không có nghĩa service level theo ca/giờ đủ.** Ticket có thể tập trung vào giờ cao điểm hoặc sự cố làm AHT tăng. Capacity planning thực tế cần arrival curve, queueing, SLA, staff skills, scheduling, shrinkage, overtime và tỷ lệ ticket không hoàn tất. Bài chỉ mô hình hóa tổng giờ để dạy cách so scenarios.

### 5.3. “Thuận lợi” và “bất lợi” phải ghi theo mục tiêu

- **Thuận lợi về kết quả thương mại:** contribution cao nhất **347,76 triệu**, nhưng support hours cũng cao nhất **465,75**.
- **Bất lợi về kết quả thương mại:** contribution thấp nhất **121,0536 triệu**, nhưng support hours chỉ **342,108**.
- **Bất lợi về rủi ro phục vụ** có thể xuất hiện ở **tháng demand cao**, trái tên scenario bất lợi thương mại. Một báo cáo tốt không mặc định “mọi KPI ở kịch bản thuận lợi đều tốt hơn”.

## 6. Các phương án nhân sự và ma trận lợi ích

### 6.1. Ma trận payoff sau staff và shortage cost

Cả ba phương án có chi phí nhân sự/tháng:

| Lựa chọn | Công suất | Chi phí cố định |
| --- | ---: | ---: |
| **3 FTE** | **420 giờ** | **48 triệu VND** |
| **4 FTE** | **560 giờ** | **64 triệu VND** |
| **5 FTE** | **700 giờ** | **80 triệu VND** |

Với \(\lambda=1\) triệu/giờ thiếu:

| Payoff (triệu VND) | **Bất lợi** | **Cơ sở** | **Thuận lợi** |
| --- | ---: | ---: | ---: |
| **3 FTE** | **73,0536** | **176,64** | **254,01** |
| **4 FTE** | **57,0536** | **160,64** | **283,76** |
| **5 FTE** | **41,0536** | **144,64** | **267,76** |

3 FTE ở thuận lợi có thiếu 45,75 giờ:

\[
\boxed{
Payoff(\text{thuận lợi},3)
=347{,}76-48-45{,}75
=\boxed{254{,}01\text{ triệu}}.
}
\]

4 FTE ở thuận lợi không thiếu giờ:

\[
\boxed{
Payoff(\text{thuận lợi},4)
=347{,}76-64
=\boxed{283{,}76\text{ triệu}}.
}
\]

Chênh lệch:

\[
\boxed{
Payoff(\text{thuận lợi},4)
-Payoff(\text{thuận lợi},3)
=\boxed{29{,}75\text{ triệu}}.
}
\]

Ngược lại ở cơ sở hoặc bất lợi, 3 FTE đã đủ tổng giờ; thêm FTE thứ tư chỉ **tăng chi phí 16 triệu** trong mô hình này.

### 6.2. Phương án có điều kiện nếu biết trước kịch bản

| Trạng thái đã biết | Phương án payoff cao nhất | Lý do |
| --- | --- | --- |
| **Bất lợi** | **3 FTE**, 73,0536 triệu | Cả ba đủ giờ, 3 rẻ nhất |
| **Cơ sở** | **3 FTE**, 176,64 triệu | 396 giờ thấp hơn capacity 420 |
| **Thuận lợi** | **4 FTE**, 283,76 triệu | Thêm 16 triệu FTE tránh 45,75 triệu thiếu giờ |

**Nhưng trước ngày 15/12 không biết trạng thái nào sẽ xảy ra.** Bảng “phương án tối ưu theo trạng thái” là một chuẩn tham chiếu *hindsight/perfect information*, không phải một chính sách có thể thực hiện với thông tin hiện tại.

### 6.3. Dominance phụ thuộc tập trạng thái đang xét

Trong **ba kịch bản chính**, 5 FTE luôn có cùng shortage như 4 FTE (đều không thiếu giờ) nhưng tốn thêm **16 triệu**. Vì vậy **4 FTE strictly dominates 5 FTE** trên tập ba trạng thái này:

\[
\boxed{
Payoff(s,4)-Payoff(s,5)=16
\quad\forall s\in\{\text{bất lợi,cơ sở,thuận lợi}\}.
}
\]

**Không khẳng định 5 FTE bị thống trị trên mọi thế giới có thể xảy ra.** Nếu một stress scenario khiến support hours vượt 560, 5 FTE có thể tránh shortage và trở thành lựa chọn tốt. Bài sẽ mở rộng stress để minh họa điều này.

## 7. Ma trận tiếc nuối và các quy tắc quyết định

### 7.1. Regret so với lựa chọn tốt nhất của từng kịch bản

Với \(P^*_s=\max_k Payoff(s,k)\):

\[
\boxed{
Regret(s,k)=P^*_s-Payoff(s,k)\ge0.
}
\]

| Regret (triệu VND) | **Bất lợi** | **Cơ sở** | **Thuận lợi** | **Max regret** |
| --- | ---: | ---: | ---: | ---: |
| **3 FTE** | **0** | **0** | **29,75** | **29,75** |
| **4 FTE** | **16** | **16** | **0** | **16** |
| **5 FTE** | **32** | **32** | **16** | **32** |

**Regret không nhất thiết là khoản chi phí thật đã mất.** Nó là chênh lợi ích so với quyết định tối ưu **nếu biết trước kịch bản**, hỗ trợ nghĩ về cơ hội bị bỏ lỡ.

### 7.2. Ba tiêu chí có thể cho lựa chọn khác nhau

| Quy tắc | Cách chọn | Kết quả ở mô hình chính |
| --- | --- | --- |
| **Maximin payoff** | Chọn phương án có **payoff thấp nhất** cao nhất | **3 FTE**; worst payoff **73,0536 triệu** |
| **Minimax regret** | Chọn phương án có **regret lớn nhất** nhỏ nhất | **4 FTE**; max regret **16 triệu** |
| **Expected value** | Chọn payoff kỳ vọng cao nhất **nếu có xác suất có cơ sở** | Minh họa chọn **3 FTE** ở trọng số 25/50/25 |

Vì sao maximin chọn 3, không phải 4? **Worst payoff** theo ba states nằm ở **tháng bất lợi về thương mại**, và trong tháng đó 3 FTE tiết kiệm 16 triệu chi phí. Minimax regret lại bảo vệ trước việc **bỏ lỡ lợi ích 29,75 triệu** nếu nhu cầu thuận lợi nhưng chọn 3. Hai tiêu chí **khác mục tiêu**, không ai “sai” vì cho kết quả khác.

Một decision memo có trách nhiệm phải ghi **stakeholder thực sự tối ưu điều gì**: bảo vệ dòng tiền tối thiểu, hạn chế regret, mức service level hay lợi nhuận kỳ vọng. Không chọn quy tắc sau khi nhìn thấy phương án mình thích.

### 7.3. Trọng số xác suất chỉ minh họa

Chỉ để dạy expected value, giả sử:

\[
\boxed{
p_{\mathrm{bất lợi}}=0{,}25,\quad
p_{\mathrm{cơ sở}}=0{,}50,\quad
p_{\mathrm{thuận lợi}}=0{,}25.
}
\]

Những trọng số này **không được ước lượng từ dữ liệu**, không phải phân phối đã hiệu chuẩn và **không hàm ý** ba kịch bản bao phủ tất cả các trạng thái thật. Chỉ tính EV dưới điều kiện giả định này:

\[
\boxed{
EV(k)=\sum_s p_s\,Payoff(s,k).
}
\]

| Lựa chọn | **Expected payoff** (triệu VND) | Expected regret (triệu) |
| --- | ---: | ---: |
| **3 FTE** | **170,0859** | **7,4375** |
| **4 FTE** | **165,5234** | **12,0000** |
| **5 FTE** | **149,5234** | **28,0000** |

Trọng số minh họa chọn **3 FTE**, vượt 4 FTE về EV **4,5625 triệu**. Nhưng **lợi nhuận thực tháng 01** có thể rất khác EV; EV không phải forecast điểm chắc chắn về payoff.

### 7.4. Giá trị thông tin hoàn hảo (EVPI)

Nếu biết trước chính xác trạng thái **trước khi chốt staffing**, hypothetical expected payoff của lựa chọn tốt nhất theo từng state:

\[
\boxed{
EV_{\mathrm{perfect}}
=0{,}25(73{,}0536)+0{,}5(176{,}64)
+0{,}25(283{,}76)
=\boxed{177{,}5234}.
}
\]

Payoff EV tốt nhất khi chưa biết trạng thái là \(170{,}0859\) triệu, nên:

\[
\boxed{
EVPI=177{,}5234-170{,}0859
=\boxed{7{,}4375\text{ triệu VND}}.
}
\]

Trong **mô hình và trọng số giả định**, đây là **giới hạn trên** của giá trị kỳ vọng khi thông tin hoàn hảo trở nên sẵn có trước quyết định. **Không phải** giá bán hợp lý, ROI, NPV hay lợi ích đã được chứng minh của một dashboard/forecast model. Một mô hình dự báo thực tế có thông tin **không hoàn hảo**, cần likelihood của tín hiệu và xác suất hậu nghiệm mới tính **EVSI** (giá trị thông tin mẫu); không tự lấy EVPI làm giá trị chắc chắn của dự án phân tích.
## 8. Phân tích điểm hòa vốn, độ nhạy và stress ngoài ba kịch bản

### 8.1. Ngưỡng xác suất kịch bản thuận lợi để 4 FTE thắng 3 FTE

Trong **mô hình chính**:

- Bất lợi hoặc cơ sở: \(Payoff(4)-Payoff(3)=-16\) triệu.
- Thuận lợi: \(Payoff(4)-Payoff(3)=+29{,}75\) triệu.

Gọi \(p_U\) là xác suất xảy ra đúng trạng thái thuận lợi và **giả định** các trạng thái còn lại đều không thiếu giờ ở 3 FTE. Khi ấy:

\[
\boxed{
\Delta EV_{4-3}
=p_U(29{,}75)+(1-p_U)(-16)
=45{,}75p_U-16.
}
\]

4 FTE thắng theo EV khi:

\[
\boxed{
p_U>\frac{16}{45{,}75}
\approx\boxed{34{,}97\%}.
}
\]

- Nếu minh họa \(p_U=25\%\), \(\Delta EV=11{,}4375-16=\boxed{-4{,}5625}\) triệu: 3 FTE hơn.
- Nếu \(p_U=50\%\), \(\Delta EV=22{,}875-16=\boxed{+6{,}875}\) triệu: 4 FTE hơn.
- Ngưỡng phụ thuộc **giờ thiếu và đơn giá tổn thất đã giả định**; thay chúng phải tính lại.

**Đừng nói “xác suất 35% đã được xác minh”.** 34,97% là **ngưỡng quyết định điều kiện**, không phải ước lượng likelihood của kịch bản. Muốn ước lượng \(p_U\) từ dữ liệu phải định nghĩa chính xác trạng thái thuận lợi, tránh chồng nhau và kiểm tra mô hình xác suất.

### 8.2. Ngưỡng chi phí một giờ không phục vụ

Nếu kịch bản thuận lợi xảy ra chắc chắn, 3 FTE thiếu **45,75 giờ**, FTE thứ tư tốn **16 triệu**. 4 FTE thắng khi:

\[
\boxed{
\lambda>\frac{16}{45{,}75}
\approx\boxed{0{,}3497\text{ triệu VND/giờ}}.
}
\]

Nếu giữ **trọng số minh họa** \(p_U=0{,}25\), ngưỡng cho expected payoff là:

\[
\boxed{
\lambda>
\frac{16}{0{,}25\times45{,}75}
\approx\boxed{1{,}3989\text{ triệu VND/giờ}}.
}
\]

Điều này cho thấy **định giá chi phí thiếu dịch vụ** rất quan trọng. Nếu 1 triệu/giờ chỉ là một ước lượng chưa được đo, không nên đưa ra quyết định nhân sự cứng từ chênh EV 4,5625 triệu mà không tìm hiểu cost thật hoặc phương án linh hoạt hơn.

### 8.3. One-way sensitivity: thay một driver, giữ các driver khác ở cơ sở

Phân tích **one-way** thay lần lượt một driver; dùng cùng một công thức và cùng định nghĩa payoff. Ví dụ:

| Driver và thay đổi so với cơ sở | Hệ quả trực tiếp | Ảnh hưởng có thể có |
| --- | --- | --- |
| Sessions ±10% | Gross bookings và demand hours thay đổi | Có thể vượt mốc capacity 420 |
| Conversion ±10% tương đối (3,6–4,4%) | Bookings và support cùng đổi | Payoff và shortage phi tuyến |
| Cancellation 8–12% | Net bookings thay đổi ngược chiều | Đừng cộng/trừ 2% vào gross count |
| ABV 1,65–1,95 triệu | Revenue/net booking thay đổi | Không đổi support hours trong mô hình |
| Tickets per booking 0,45–0,65 | Ticket load thay đổi | Có thể đảo lựa chọn 3↔4 |
| AHT 0,40–0,60 giờ | Workload thay đổi mạnh | 3 FTE có thể thiếu đáng kể |

**Cảnh báo:** one-way sensitivity giúp định vị những driver có đòn bẩy nhưng có thể tạo **tổ hợp khó xảy ra** (ví dụ tăng conversion mà giả định unchanged supply và ticket mix). Không dùng one-way bands thay cho **joint scenarios**; nên có **two-way grid** hoặc stress case khi các driver cùng đổi.

### 8.4. Stress test ngoài ba trạng thái: AHT tăng 30%

Giả định một sự cố quy trình, thời gian xử lý **AHT tăng 30% trong từng kịch bản**; sessions, conversion, cancellation, tickets-per-booking và contribution **không đổi**. Đây là **stress riêng**, không tự gán trọng số xác suất. Nhu cầu support hours mới:

| Kịch bản | Hours gốc | **Hours khi AHT +30%** |
| --- | ---: | ---: |
| **Bất lợi** | 342,108 | **444,7404** |
| **Cơ sở** | 396,00 | **514,8000** |
| **Thuận lợi** | 465,75 | **605,4750** |

Payoff stress (triệu VND):

| Phương án | **Bất lợi + AHT stress** | **Cơ sở + AHT stress** | **Thuận lợi + AHT stress** |
| --- | ---: | ---: | ---: |
| **3 FTE** | **48,3132** | **81,8400** | **114,2850** |
| **4 FTE** | **57,0536** | **160,6400** | **238,2850** |
| **5 FTE** | **41,0536** | **144,6400** | **267,7600** |

Ở stress thuận lợi, **4 FTE không còn đủ** (560 giờ so yêu cầu 605,475), trong khi 5 FTE đủ. Phương án 5 FTE từ chỗ **bị thống trị trên ba kịch bản gốc** đã thành **tối ưu ở stress thuận lợi** (267,76 so 238,285 triệu). Vì vậy kết luận dominance chỉ đúng trên **tập trạng thái được đưa vào mô hình**.

**Stress test không phải một dự báo “bất lợi” có xác suất**. Nó là phép kiểm tra sức chịu đựng dưới một cú sốc có thể xảy ra nhưng chưa biết likelihood. Không tự lấy AHT+30% là một “P95” nếu chưa có phân phối thực nghiệm.

### 8.5. Sensitivity hai chiều và bề mặt chuyển quyết định

Nếu cả \(p_U\) lẫn \(\lambda\) chưa chắc:

\[
\boxed{
\Delta EV_{4-3}
=p_U\times45{,}75\times\lambda-16.
}
\]

| \(p_U\) giả định | \(\lambda=0,5\) triệu/h | \(\lambda=1,0\) triệu/h | \(\lambda=1,5\) triệu/h |
| --- | ---: | ---: | ---: |
| **10%** | **−13,7125** | **−11,4250** | **−9,1375** |
| **25%** | **−10,2813** | **−4,5625** | **+1,1563** |
| **35%** | **−7,9938** | **+0,0125** | **+8,0188** |
| **50%** | **−4,5625** | **+6,8750** | **+18,3125** |

Đây là **chênh EV (4 FTE trừ 3 FTE), triệu VND**, không phải expected payoff của 4 FTE. Số dương → **4 FTE tốt hơn theo EV**, số âm → **3 FTE tốt hơn**, số gần 0 → kết luận rất nhạy với sai số ước lượng. Bảng làm tròn hiển thị, còn code giữ full precision.

**Lưu ý:** công thức lưới trên giả định chỉ kịch bản thuận lợi gây shortage ở 3 FTE, và 4 FTE không shortage trong cả ba trạng thái. Nếu \(\lambda\), workload, product mix hoặc capacity thay đổi đồng thời khiến điều kiện này sai, phải tính lại toàn bộ payoff matrix, **không áp công thức tắt ngoài miền giả định**.

### 8.6. Đừng đánh đồng stress, forecast interval và confidence interval

- **Base/upside/downside:** vài **bộ giả định có câu chuyện và con số** để đánh giá phương án; có thể không có probabilities.
- **Stress:** tổ hợp bất lợi hiếm/ngoài vùng trung tâm để thử ranh giới phương án.
- **Prediction interval:** khoảng cho **giá trị tương lai** dưới một mô hình xác suất, phải kiểm tra coverage/calibration.
- **Confidence interval:** độ bất định ước lượng tham số/hiệu ứng dưới giả định thống kê, không phải khoảng chứa outcome tương lai.
- **Probabilistic scenario distribution:** cần định nghĩa các trạng thái rời nhau/bao phủ hoặc phân phối joint, calibration và backtest để có probabilities đáng tin.

Không gọi “base/down/up” là P50/P90/P10 tự động; cũng không tính expected payoff bằng cách **trung bình ba scenarios với trọng số bằng nhau** nếu chưa có lý do để gán xác suất 1/3.

## 9. Nguồn dữ liệu, phụ thuộc, kiểm định và governance

### 9.1. Cần dữ liệu nào để chuyển ví dụ thành phân tích thực tế?

| Driver | Nguồn phù hợp | Kiểm tra cần có |
| --- | --- | --- |
| Qualified sessions | Analytics tracking theo người/phiên, bot filters | Identity, duplicate events, source coverage, attribution |
| Conversion | Gross bookings từ cùng cohort sessions | Time window, delayed conversion, censoring, denominator |
| Cancellation | Booking lifecycle và maturity | Cancel vs refund vs no-show, as-of, realized date |
| ABV | Completed booking ledger | Currency, tax/fees, outliers, gross/net treatment |
| Take rate | Financial/contract ledger | Segment policy, realized commission, recognition |
| Variable cost | Cost accounting theo booking | Không đếm support staff hai lần |
| Tickets/net booking | Support case IDs join booking IDs | Duplicate cases, tickets không có booking, cross-channel |
| Average handling time | Agent logs/work management | Pause/waiting time, channel, severity, skills |
| Productive hours/FTE | Workforce planning | Paid vs productive, leave, attrition, training |
| Shortage cost/hour | Historical SLA, chargebacks, CSAT, finance | Causal vs correlational loss, monetization assumptions |

**Không cần thiết mọi ticket đều gắn được với một booking.** Tỷ lệ “tickets per net booking” trong bài là proxy đơn giản. Dữ liệu thật có ticket từ người chưa booking, host, refund sau tháng target hoặc nhiều ticket cho cùng booking; cần mô hình workload theo **nguyên nhân và timestamp** đúng hơn.

### 9.2. As-of và chống nhìn thấy tương lai

Tại **15/12/2026**, chưa thể biết actual tháng **01/2027**. Khi tạo scenarios thực tế:

- Features và assumptions phải có **available_at ≤ 15/12/2026 00 UTC**.
- Không dùng GBV/net booking tháng 01 làm dữ liệu input đã biết.
- Không fit driver correlations, scaling hoặc calibration bằng dữ liệu January actual rồi gọi là pre-decision forecasting.
- Những dữ liệu backfill sau mốc quyết định cần **version/replay**.
- Nếu lấy biến đầu vào từ nhiều nguồn, cần kiểm tra timezone, currency, data latency và mốc khóa sổ khác nhau.
- Scenario table phải có **scenario_version**, author/owner, timestamp, nguồn và rationale; không cập nhật sau khi biết outcome mà vẫn gọi là scenario được chốt từ trước.

### 9.3. Backtesting scenarios và các giả định

Để kiểm tra chất lượng scenario planning trong nhiều tháng:

1. Đóng băng bảng scenarios **trước** tháng mục tiêu tại từng forecast origin.
2. Khi actual chín muồi, đối chiếu actual drivers với dải scenarios, nêu **coverage** từng metric.
3. Nếu mô hình xác suất được dùng, kiểm tra **calibration** và joint coverage của biến, không chỉ các khoảng đơn biến.
4. Đánh giá **decision loss/regret ngoài mẫu** với chính decision rule đã được chốt, không hindsight-pick.
5. Tách lỗi do **forecast drivers**, lỗi do **operational productivity**, lỗi do **cost model**.
6. Ghi các cú sốc không có trong ba scenarios để cải thiện stress catalog.
7. Giữ **data/metric/scenario versions** khi so chất lượng theo tháng, tránh rebase definitions âm thầm.

Một kịch bản không sai chỉ vì actual không khớp nó: kịch bản là một **giả định điều kiện**, không phải dự báo chắc chắn. Nhưng nếu actual liên tục nằm ngoài dải dự tính, cách tạo kịch bản có thể không đủ rộng hoặc thiếu driver quan trọng.

### 9.4. Quan hệ nhân quả và actionability

Nếu quyết định staffing ảnh hưởng tới tỷ lệ hủy hoặc conversion qua chất lượng hỗ trợ, payoff model hiện tại bỏ qua **hiệu ứng ngược**. Khi đó cần:

- định nghĩa điều gì xảy ra **với** và **không có** nhân viên bổ sung;
- dùng causal evidence từ experiment/quasi-experiment nếu khả thi;
- phân biệt **chi phí một giờ không phục vụ** với **tác động thực tế của tăng FTE**;
- đưa chi phí tuyển mới, đào tạo, chất lượng agent và ramp-up vào model;
- xem xét decision timing: ký hợp đồng outsource có thể linh hoạt hơn tuyển full-time.

**Không dùng bảng payoff dựng để kết luận tăng nhân viên chắc chắn tăng doanh thu thật.** Nó là mô hình để đặt câu hỏi, đo tác động nhạy cảm, xác định giá trị thông tin và điều kiện cần kiểm tra trước quyết định.

### 9.5. Kết luận quản trị phải gắn tiêu chí và ngưỡng chuyển hướng

Một memo có thể ghi:

> “Ở ba kịch bản đã định nghĩa, 3 FTE tối đa hóa expected payoff dưới trọng số minh họa 25/50/25 (170,09 triệu so 165,52 triệu của 4 FTE), nhưng 4 FTE giảm max regret từ 29,75 xuống 16 triệu. Ở kịch bản thuận lợi, 3 FTE thiếu 45,75 giờ; nếu khả năng xảy ra kịch bản này lớn hơn 34,97% hoặc chi phí thiếu năng lực tăng, 4 FTE có thể tốt hơn về kỳ vọng. Nếu AHT tăng 30% trên trạng thái thuận lợi, ngay cả 4 FTE vẫn thiếu giờ và 5 FTE trở nên tối ưu trong stress. Trước khi cam kết, cần xác nhận ticket rate, AHT, chi phí thiếu phục vụ, độ linh hoạt nhân sự và ngưỡng SLA; chuẩn bị trigger cho overtime/outsourcing khi workload vượt mức dự kiến.”

Đây là **mẫu diễn giải trên dữ liệu mô phỏng**, không phải lời khuyên ngân sách cho một công ty cụ thể. Một câu kết luận tốt không chỉ nêu “chọn 3”, mà phải ghi **“chọn theo tiêu chí nào, trong điều kiện nào, với rủi ro và trigger nào”**.

## 10. Thực hành Python: dựng scenarios và bảng kết quả

Mã dùng **Python 3, pandas, NumPy và matplotlib**. Chạy các ô **theo thứ tự** trong một notebook, không tải file hoặc truy cập nguồn dữ liệu ngoài. Cột đơn vị `_m` là **triệu VND**, `_hours` là giờ, `_rate` là tỷ lệ 0–1, không phải phần trăm kiểu 4 thay vì 0.04. Các `assert` phục vụ bài tập/kiểm tra sau, không có nghĩa đã thực thi trong lượt soạn.

### Ô 1 — Thiết lập mô hình và mốc ra quyết định

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

DECISION_AT_UTC = pd.Timestamp(
    "2026-12-15T00:00:00Z"
)
TARGET_MONTH_UTC = pd.Timestamp(
    "2027-01-01T00:00:00Z"
)
SCENARIO_NAMES = [
    "Bất lợi","Cơ sở","Thuận lợi"
]
FTE_OPTIONS = [3,4,5]
HOURS_PER_FTE = 140.0
LABOR_COST_M_PER_FTE = 16.0
SHORTAGE_LOSS_M_PER_HOUR = 1.0
MODEL_VERSION = "decision_support_scenarios_v1"

assert DECISION_AT_UTC < TARGET_MONTH_UTC
assert SCENARIO_NAMES == [
    "Bất lợi","Cơ sở","Thuận lợi"
]
assert FTE_OPTIONS == [3,4,5]
assert HOURS_PER_FTE == 140.0
assert LABOR_COST_M_PER_FTE == 16.0
assert SHORTAGE_LOSS_M_PER_HOUR == 1.0
print(MODEL_VERSION, DECISION_AT_UTC, TARGET_MONTH_UTC)
~~~

**Không có actual tháng 01/2027** trong ví dụ tại thời điểm 15/12/2026. Các giá trị tiếp theo là inputs do người phân tích **giả định**, không phải kết quả đã xảy ra.

### Ô 2 — Bảng giả định ba kịch bản có cùng cấu trúc

~~~python
scenario_inputs = pd.DataFrame([
    {
        "scenario":"Bất lợi",
        "qualified_sessions":30_000,
        "conversion_rate":0.034,
        "cancellation_rate":0.14,
        "avg_booking_value_m":1.65,
        "take_rate":0.12,
        "variable_cost_m_per_net_booking":0.06,
        "tickets_per_net_booking":0.65,
        "aht_hours_per_ticket":0.60,
        "illustrative_weight":0.25,
    },
    {
        "scenario":"Cơ sở",
        "qualified_sessions":40_000,
        "conversion_rate":0.040,
        "cancellation_rate":0.10,
        "avg_booking_value_m":1.80,
        "take_rate":0.12,
        "variable_cost_m_per_net_booking":0.06,
        "tickets_per_net_booking":0.55,
        "aht_hours_per_ticket":0.50,
        "illustrative_weight":0.50,
    },
    {
        "scenario":"Thuận lợi",
        "qualified_sessions":50_000,
        "conversion_rate":0.045,
        "cancellation_rate":0.08,
        "avg_booking_value_m":1.90,
        "take_rate":0.12,
        "variable_cost_m_per_net_booking":0.06,
        "tickets_per_net_booking":0.50,
        "aht_hours_per_ticket":0.45,
        "illustrative_weight":0.25,
    },
])
assert scenario_inputs.shape == (3,10)
assert scenario_inputs["scenario"].tolist() == (
    SCENARIO_NAMES
)
assert scenario_inputs["scenario"].is_unique
assert np.isclose(
    scenario_inputs["illustrative_weight"].sum(),1.0
)
print(scenario_inputs.to_string(index=False))
~~~

**Trọng số 0,25/0,50/0,25 là minh họa**. Có thể thực hiện đầy đủ payoff/regret **không cần weights**. Chỉ dùng chúng trong phần expected value và phải gắn nhãn rõ là chưa được hiệu chuẩn.

### Ô 3 — QA đơn vị, miền giá trị và thứ tự scenarios

~~~python
required_rate_columns = [
    "conversion_rate",
    "cancellation_rate",
    "take_rate",
]
nonnegative_columns = [
    "qualified_sessions",
    "avg_booking_value_m",
    "variable_cost_m_per_net_booking",
    "tickets_per_net_booking",
    "aht_hours_per_ticket",
]

assert scenario_inputs.notna().all().all()
assert scenario_inputs[
    required_rate_columns
].ge(0).all().all()
assert scenario_inputs[
    required_rate_columns
].le(1).all().all()
assert scenario_inputs[
    nonnegative_columns
].gt(0).all().all()
assert scenario_inputs["qualified_sessions"].tolist() == [
    30_000,40_000,50_000
]
assert scenario_inputs["conversion_rate"].tolist() == [
    0.034,0.04,0.045
]
assert scenario_inputs["cancellation_rate"].tolist() == [
    0.14,0.10,0.08
]
assert scenario_inputs[
    "aht_hours_per_ticket"
].tolist() == [0.60,0.50,0.45]
assert scenario_inputs[
    "tickets_per_net_booking"
].tolist() == [0.65,0.55,0.50]

print("Scenario inputs QA: PASS")
~~~

QA miền giá trị **không chứng minh giả định có cơ sở thống kê**. Sau khi có dữ liệu thật cần thêm lineage, unit tests cho denominators, consistency về cancellation maturity, income recognition và khả năng cùng xảy ra của các giả định.

### Ô 4 — Hàm driver tree tái sử dụng cho sensitivity/stress

~~~python
def evaluate_drivers(inputs):
    out = inputs.copy()
    out["gross_bookings"] = (
        out["qualified_sessions"]
        * out["conversion_rate"]
    )
    out["net_bookings"] = (
        out["gross_bookings"]
        * (1-out["cancellation_rate"])
    )
    out["completed_gbv_m"] = (
        out["net_bookings"]
        * out["avg_booking_value_m"]
    )
    out["platform_revenue_m"] = (
        out["completed_gbv_m"]
        * out["take_rate"]
    )
    out["other_variable_cost_m"] = (
        out["net_bookings"]
        * out["variable_cost_m_per_net_booking"]
    )
    out["pre_support_contribution_m"] = (
        out["platform_revenue_m"]
        - out["other_variable_cost_m"]
    )
    out["expected_tickets"] = (
        out["net_bookings"]
        * out["tickets_per_net_booking"]
    )
    out["required_hours"] = (
        out["expected_tickets"]
        * out["aht_hours_per_ticket"]
    )
    return out

scenarios = evaluate_drivers(
    scenario_inputs
)
assert len(scenarios) == 3
assert scenarios["net_bookings"].gt(0).all()
assert scenarios["pre_support_contribution_m"].gt(0).all()
assert scenarios["required_hours"].gt(0).all()
print(scenarios[[
    "scenario","gross_bookings","net_bookings",
    "pre_support_contribution_m",
    "expected_tickets","required_hours",
]].round(4).to_string(index=False))
~~~

Viết một **hàm driver tree chung** giúp tránh tình trạng kịch bản bất lợi dùng công thức revenue khác kịch bản cơ sở. Khi thay inputs, nên gọi lại hàm, **không copy số payoff đã làm tròn**.

### Ô 5 — Đối soát gross/net/GBV/revenue/contribution/hours

~~~python
np.testing.assert_allclose(
    scenarios["gross_bookings"].to_numpy(),
    [1020,1600,2250],
)
np.testing.assert_allclose(
    scenarios["net_bookings"].to_numpy(),
    [877.2,1440,2070],
)
np.testing.assert_allclose(
    scenarios["completed_gbv_m"].to_numpy(),
    [1447.38,2592,3933],
)
np.testing.assert_allclose(
    scenarios["platform_revenue_m"].to_numpy(),
    [173.6856,311.04,471.96],
)
np.testing.assert_allclose(
    scenarios["other_variable_cost_m"].to_numpy(),
    [52.632,86.4,124.2],
)
np.testing.assert_allclose(
    scenarios["pre_support_contribution_m"].to_numpy(),
    [121.0536,224.64,347.76],
)
np.testing.assert_allclose(
    scenarios["expected_tickets"].to_numpy(),
    [570.18,792,1035],
)
np.testing.assert_allclose(
    scenarios["required_hours"].to_numpy(),
    [342.108,396,465.75],
)

assert scenarios["required_hours"].is_monotonic_increasing
assert scenarios["pre_support_contribution_m"].is_monotonic_increasing
assert np.isclose(
    scenarios.loc[
        scenarios["scenario"].eq("Cơ sở"),
        "platform_revenue_m",
    ].iloc[0],311.04
)
print("Driver tree checks: PASS")
~~~

**Chỉ làm tròn để hiển thị**, không làm tròn bookings kỳ vọng 877,2 trước khi tính GBV, tickets hay support hours. Trên thực tế, kết quả là **kỳ vọng**, không có giao dịch 0,2 booking.

### Ô 6 — Hàm payoff cho mọi scenario × FTE

~~~python
def evaluate_decisions(
    evaluated_scenarios,
    fte_options=FTE_OPTIONS,
    shortage_loss_m_per_hour=SHORTAGE_LOSS_M_PER_HOUR,
):
    rows = []
    for s in evaluated_scenarios.itertuples(index=False):
        for fte in fte_options:
            capacity = (
                float(fte)*HOURS_PER_FTE
            )
            shortage = max(
                float(s.required_hours)-capacity,0.0
            )
            labor_cost = (
                float(fte)*LABOR_COST_M_PER_FTE
            )
            shortage_cost = (
                shortage*shortage_loss_m_per_hour
            )
            payoff = (
                float(s.pre_support_contribution_m)
                - labor_cost-shortage_cost
            )
            rows.append({
                "scenario":s.scenario,
                "fte":int(fte),
                "required_hours":float(
                    s.required_hours
                ),
                "capacity_hours":capacity,
                "shortage_hours":shortage,
                "labor_cost_m":labor_cost,
                "shortage_cost_m":shortage_cost,
                "pre_support_contribution_m":float(
                    s.pre_support_contribution_m
                ),
                "payoff_m":payoff,
                "illustrative_weight":float(
                    s.illustrative_weight
                ),
            })
    return pd.DataFrame(rows)

decision_rows = evaluate_decisions(
    scenarios
)
assert decision_rows.shape == (9,10)
assert not decision_rows.duplicated([
    "scenario","fte"
]).any()
assert decision_rows.groupby(
    "scenario"
).size().eq(3).all()
assert decision_rows["shortage_hours"].ge(0).all()
np.testing.assert_allclose(
    decision_rows["capacity_hours"].unique(),
    [420,560,700],
)

print(decision_rows[[
    "scenario","fte","required_hours",
    "capacity_hours","shortage_hours",
    "payoff_m",
]].round(4).to_string(index=False))
~~~

Đây là phép **kết hợp mỗi state với mỗi quyết định được chốt trước**, không có suy đoán model đã biết trước state. Chi phí shortage **chỉ phát sinh nếu support hours vượt capacity**; quy tắc piecewise này làm payoff có ngưỡng đổi nhanh khi input gần mốc 420/560 giờ.

### Ô 7 — Payoff matrix và tình trạng 3 FTE thiếu giờ ở thuận lợi

~~~python
payoff_matrix = (
    decision_rows.pivot(
        index="fte",
        columns="scenario",
        values="payoff_m",
    )
    .reindex(
        index=FTE_OPTIONS,
        columns=SCENARIO_NAMES,
    )
)

expected_payoffs = np.array([
    [73.0536,176.64,254.01],
    [57.0536,160.64,283.76],
    [41.0536,144.64,267.76],
])
np.testing.assert_allclose(
    payoff_matrix.to_numpy(),
    expected_payoffs,atol=1e-8,
)

shortage_3_upside = decision_rows.loc[
    decision_rows["scenario"].eq("Thuận lợi")
    & decision_rows["fte"].eq(3),
    "shortage_hours",
].iloc[0]
assert np.isclose(shortage_3_upside,45.75)
assert decision_rows.loc[
    decision_rows["fte"].eq(4),
    "shortage_hours",
].eq(0).all()
assert decision_rows.loc[
    decision_rows["fte"].eq(5),
    "shortage_hours",
].eq(0).all()
assert np.isclose(
    payoff_matrix.loc[4,"Thuận lợi"]
    - payoff_matrix.loc[3,"Thuận lợi"],
    29.75,
)
print(payoff_matrix.round(4).to_string())
~~~

**Không lấy max payoff theo từng cột rồi báo đó là kết quả của một quyết định duy nhất**, vì ba cột là những trạng thái chưa biết khi phải chốt FTE. Cần một quy tắc ra quyết định trước khi biết kết quả.

### Ô 8 — Regret matrix và phương án tối ưu nếu biết state

~~~python
best_per_state = payoff_matrix.max(axis=0)
regret_matrix = (
    best_per_state - payoff_matrix
)
max_regret = regret_matrix.max(axis=1)

np.testing.assert_allclose(
    regret_matrix.to_numpy(),
    [
        [0,0,29.75],
        [16,16,0],
        [32,32,16],
    ],
)
np.testing.assert_allclose(
    max_regret.to_numpy(),
    [29.75,16,32],
)
assert regret_matrix.ge(0).all().all()
assert payoff_matrix["Bất lợi"].idxmax() == 3
assert payoff_matrix["Cơ sở"].idxmax() == 3
assert payoff_matrix["Thuận lợi"].idxmax() == 4

print("Best state-conditional payoffs:")
print(best_per_state.round(4).to_string())
print("Regret matrix:")
print(regret_matrix.round(4).to_string())
~~~

Regret đo **chênh so với lựa chọn tốt nhất nếu biết state**. Nó khác shortfall so với mục tiêu doanh thu, khác chi phí thực và **không phải một biến “cần tối thiểu hóa” tự động** nếu công ty ưu tiên ngân sách hoặc maximin payoff hơn.
### Ô 9 — So maximin, minimax regret và tính thống trị

~~~python
worst_payoff = payoff_matrix.min(axis=1)
minimax_regret_by_fte = regret_matrix.max(axis=1)

choice_maximin = int(worst_payoff.idxmax())
choice_minimax_regret = int(
    minimax_regret_by_fte.idxmin()
)

assert choice_maximin == 3
assert choice_minimax_regret == 4
np.testing.assert_allclose(
    worst_payoff.to_numpy(),
    [73.0536,57.0536,41.0536],
)
np.testing.assert_allclose(
    minimax_regret_by_fte.to_numpy(),
    [29.75,16,32],
)

# Dominance is relative to the INCLUDED scenarios.
assert (
    payoff_matrix.loc[4]
    > payoff_matrix.loc[5]
).all()
np.testing.assert_allclose(
    (payoff_matrix.loc[4]
     - payoff_matrix.loc[5]).to_numpy(),
    [16,16,16],
)

print("Maximin FTE:",choice_maximin)
print("Minimax regret FTE:",choice_minimax_regret)
print("5 FTE dominated by 4 in the 3 base scenarios")
~~~

**Maximin** bảo vệ payoff thấp nhất; **minimax regret** bảo vệ chênh lệch so với lựa chọn tối ưu khi biết trước state. Hai tiêu chí cùng chính xác về toán học mà chọn **hai phương án khác nhau**. Không tự động gọi maximin là phương án “an toàn nhất về SLA”; nó chỉ là **maximin lợi nhuận**, và worst payoff nằm ở thị trường bất lợi.

### Ô 10 — Expected value dưới trọng số giả định

~~~python
weights = (
    scenarios.set_index("scenario")[
        "illustrative_weight"
    ].reindex(SCENARIO_NAMES)
)
assert weights.index.tolist() == SCENARIO_NAMES
np.testing.assert_allclose(
    weights.to_numpy(),[0.25,0.50,0.25]
)
assert np.isclose(weights.sum(),1.0)

expected_payoff = (
    payoff_matrix.mul(weights,axis=1)
    .sum(axis=1)
)
expected_regret = (
    regret_matrix.mul(weights,axis=1)
    .sum(axis=1)
)
choice_expected_value = int(
    expected_payoff.idxmax()
)

np.testing.assert_allclose(
    expected_payoff.to_numpy(),
    [170.0859,165.5234,149.5234],
    atol=1e-8,
)
np.testing.assert_allclose(
    expected_regret.to_numpy(),
    [7.4375,12.0,28.0],
    atol=1e-8,
)
assert choice_expected_value == 3
assert np.isclose(
    expected_payoff.loc[3]
    -expected_payoff.loc[4],
    4.5625,
)

print(pd.DataFrame({
    "expected_payoff_m":expected_payoff,
    "expected_regret_m":expected_regret,
}).round(4).to_string())
~~~

**Trọng số chỉ minh họa**, chưa được hiệu chuẩn bằng dữ liệu. Nếu không có nguồn xác suất, nên báo payoff matrix, regret và sensitivity; không nên đưa expected value ra như một forecast đáng tin.

### Ô 11 — EVPI và giới hạn giá trị thông tin

~~~python
state_optimal_payoff = (
    payoff_matrix.max(axis=0)
)
expected_with_perfect_info = float(
    (state_optimal_payoff*weights).sum()
)
best_expected_without_info = float(
    expected_payoff.max()
)
evpi_m = (
    expected_with_perfect_info
    -best_expected_without_info
)

assert np.isclose(
    expected_with_perfect_info,
    177.5234,
    atol=1e-8,
)
assert np.isclose(
    best_expected_without_info,
    170.0859,
    atol=1e-8,
)
assert np.isclose(
    evpi_m,7.4375,atol=1e-8
)
assert evpi_m >= 0
assert np.isclose(
    evpi_m,
    expected_regret.loc[choice_expected_value],
)

print({
    "perfect_info_expected_payoff_m":
        expected_with_perfect_info,
    "best_fixed_expected_payoff_m":
        best_expected_without_info,
    "EVPI_m":evpi_m,
})
~~~

EVPI là mức **trần lý thuyết** của giá trị thông tin hoàn hảo trong bộ mô hình và trọng số đang xét; **không phải** lợi ích chắc chắn của một dashboard, không phải doanh thu tăng thêm đã được thực nghiệm xác nhận. EVSI của một tín hiệu dự báo không hoàn hảo phải dựa vào chất lượng tín hiệu và khả năng đổi quyết định.

### Ô 12 — Ngưỡng xác suất thuận lợi cho lựa chọn 4 FTE

~~~python
upside_shortage_at_3 = float(
    decision_rows.loc[
        decision_rows["scenario"].eq("Thuận lợi")
        & decision_rows["fte"].eq(3),
        "shortage_hours",
    ].iloc[0]
)
incremental_labor_m = (
    LABOR_COST_M_PER_FTE
)
assert np.isclose(upside_shortage_at_3,45.75)

p_upside_break_even = (
    incremental_labor_m
    / (
        SHORTAGE_LOSS_M_PER_HOUR
        * upside_shortage_at_3
    )
)
assert np.isclose(
    p_upside_break_even,
    0.34972677595628415,
)

def expected_increment_4_vs_3(
    p_upside,loss_m_per_hour=1.0
):
    return (
        p_upside*upside_shortage_at_3
        *loss_m_per_hour
        -incremental_labor_m
    )

assert np.isclose(
    expected_increment_4_vs_3(0.25),
    -4.5625,
)
assert np.isclose(
    expected_increment_4_vs_3(0.50),
    6.875,
)
assert np.isclose(
    expected_increment_4_vs_3(
        p_upside_break_even
    ),
    0.0,atol=1e-10,
)

print({
    "break_even_p_upside":
        p_upside_break_even,
    "at_25pct_delta_EV_4_minus_3_m":
        expected_increment_4_vs_3(0.25),
})
~~~

Công thức tắt đúng vì trong **ba kịch bản gốc**, chỉ **thuận lợi** khiến 3 FTE thiếu 45,75 giờ và 4 FTE luôn đủ. Nếu workload cơ sở cũng vượt 420 giờ thì phải **tính payoff matrix đầy đủ**, không tiếp tục dùng công thức tắt này.

### Ô 13 — Độ nhạy theo chi phí một giờ thiếu phục vụ

~~~python
LOSS_LEVELS = [0.5,1.0,1.5]
loss_sensitivity = []

for loss in LOSS_LEVELS:
    fresh_decisions = evaluate_decisions(
        scenarios,
        shortage_loss_m_per_hour=loss,
    )
    matrix = fresh_decisions.pivot(
        index="fte",
        columns="scenario",
        values="payoff_m",
    ).reindex(
        index=FTE_OPTIONS,
        columns=SCENARIO_NAMES,
    )
    ev = matrix.mul(
        weights,axis=1
    ).sum(axis=1)
    loss_sensitivity.append({
        "shortage_loss_m_per_hour":loss,
        "EV_3_m":float(ev.loc[3]),
        "EV_4_m":float(ev.loc[4]),
        "delta_EV_4_minus_3_m":float(
            ev.loc[4]-ev.loc[3]
        ),
        "break_even_upside_probability":(
            incremental_labor_m
            / (loss*upside_shortage_at_3)
        ),
    })

loss_sensitivity = pd.DataFrame(
    loss_sensitivity
)
np.testing.assert_allclose(
    loss_sensitivity[
        "delta_EV_4_minus_3_m"
    ],
    [
        0.25*45.75*0.5-16,
        0.25*45.75*1.0-16,
        0.25*45.75*1.5-16,
    ],
    atol=1e-9,
)
np.testing.assert_allclose(
    loss_sensitivity[
        "break_even_upside_probability"
    ],
    [
        16/(0.5*45.75),
        16/(1.0*45.75),
        16/(1.5*45.75),
    ],
)
assert loss_sensitivity.iloc[-1][
    "delta_EV_4_minus_3_m"
] > 0

print(loss_sensitivity.round(5).to_string(index=False))
~~~

Khi chi phí thiếu giờ tăng lên **1,5 triệu VND/h**, xác suất thuận lợi minh họa 25% đã đủ khiến **4 FTE thắng 3 FTE về EV**. Vì thế một chi phí “proxy” chưa được đo tốt có thể làm thay đổi khuyến nghị.

### Ô 14 — One-way sensitivity quanh kịch bản cơ sở

~~~python
BASE_DRIVER_BANDS = {
    "qualified_sessions":(36_000,44_000),
    "conversion_rate":(0.036,0.044),
    "cancellation_rate":(0.08,0.12),
    "avg_booking_value_m":(1.65,1.95),
    "tickets_per_net_booking":(0.45,0.65),
    "aht_hours_per_ticket":(0.40,0.60),
}

base_driver_row = (
    scenario_inputs.loc[
        scenario_inputs["scenario"].eq("Cơ sở")
    ].iloc[0].to_dict()
)

def evaluate_single_driver_variant(
    driver,value
):
    modified = base_driver_row.copy()
    modified[driver] = value
    one_scenario = evaluate_drivers(
        pd.DataFrame([modified])
    )
    result = evaluate_decisions(
        one_scenario,
        fte_options=[3,4],
    ).set_index("fte")
    return {
        "required_hours":float(
            one_scenario["required_hours"].iloc[0]
        ),
        "contribution_m":float(
            one_scenario[
                "pre_support_contribution_m"
            ].iloc[0]
        ),
        "payoff_3_m":float(
            result.loc[3,"payoff_m"]
        ),
        "payoff_4_m":float(
            result.loc[4,"payoff_m"]
        ),
        "delta_4_minus_3_m":float(
            result.loc[4,"payoff_m"]
            -result.loc[3,"payoff_m"]
        ),
    }

sensitivity_rows = []
for driver,(lo,hi) in BASE_DRIVER_BANDS.items():
    low = evaluate_single_driver_variant(
        driver,lo
    )
    high = evaluate_single_driver_variant(
        driver,hi
    )
    sensitivity_rows.append({
        "driver":driver,
        "low_value":lo,
        "high_value":hi,
        "low_hours":low["required_hours"],
        "high_hours":high["required_hours"],
        "low_payoff_3_m":low["payoff_3_m"],
        "high_payoff_3_m":high["payoff_3_m"],
        "low_delta_4_minus_3_m":
            low["delta_4_minus_3_m"],
        "high_delta_4_minus_3_m":
            high["delta_4_minus_3_m"],
        "payoff_3_swing_m":abs(
            high["payoff_3_m"]
            -low["payoff_3_m"]
        ),
    })

oneway = pd.DataFrame(
    sensitivity_rows
).set_index("driver")

assert len(oneway) == 6
assert np.isclose(
    oneway.loc[
        "avg_booking_value_m",
        "low_delta_4_minus_3_m",
    ],
    -16.0,
)
assert np.isclose(
    oneway.loc[
        "avg_booking_value_m",
        "high_delta_4_minus_3_m",
    ],
    -16.0,
)
assert oneway.loc[
    "aht_hours_per_ticket",
    "high_delta_4_minus_3_m",
] > 0
assert oneway.loc[
    "tickets_per_net_booking",
    "high_delta_4_minus_3_m",
] > 0
assert oneway.loc[
    "qualified_sessions",
    "high_hours",
] > 420.0

print(oneway.round(4).to_string())
~~~

**Điểm đổi chế độ ở 420 giờ** tạo sự phi tuyến: khi support hours tăng vượt năng lực 3 FTE, payoff3 chịu thêm shortage cost; bên dưới 420, thêm FTE chỉ tăng labor cost. One-way sensitivity không phản ánh tương quan thật giữa các drivers; dùng nó để **xác định driver cần đo kỹ**, không để tạo một “tập hợp các biến xấu nhất” không thực tế.

### Ô 15 — Lưới xác suất thuận lợi × chi phí thiếu giờ

~~~python
PROB_UPSIDE_GRID = [0.10,0.25,0.35,0.50]
LOSS_GRID = [0.5,1.0,1.5]

grid_rows = []
for p_up in PROB_UPSIDE_GRID:
    for loss in LOSS_GRID:
        grid_rows.append({
            "p_upside":p_up,
            "shortage_loss_m_per_hour":loss,
            "delta_EV_4_minus_3_m":
                expected_increment_4_vs_3(
                    p_up,loss
                ),
        })
sensitivity_grid = pd.DataFrame(grid_rows)
grid_matrix = sensitivity_grid.pivot(
    index="p_upside",
    columns="shortage_loss_m_per_hour",
    values="delta_EV_4_minus_3_m",
).reindex(
    index=PROB_UPSIDE_GRID,
    columns=LOSS_GRID,
)

np.testing.assert_allclose(
    grid_matrix.loc[0.25].to_numpy(),
    [-10.28125,-4.5625,1.15625],
)
assert np.isclose(
    grid_matrix.loc[0.35,1.0],
    0.0125,
)
assert grid_matrix.loc[0.25,0.5] < 0
assert grid_matrix.loc[0.25,1.5] > 0

fig,ax = plt.subplots(figsize=(8,4))
heat = ax.imshow(
    grid_matrix.to_numpy(),
    aspect="auto",
)
ax.set_xticks(range(len(LOSS_GRID)))
ax.set_xticklabels(
    [f"{v:.1f}" for v in LOSS_GRID]
)
ax.set_yticks(range(len(PROB_UPSIDE_GRID)))
ax.set_yticklabels(
    [f"{v:.0%}" for v in PROB_UPSIDE_GRID]
)
ax.set(
    xlabel="Chi phí shortage (triệu VND/giờ)",
    ylabel="Xác suất thuận lợi giả định",
    title="EV(4 FTE) − EV(3 FTE), triệu VND",
)
for (i,j),value in np.ndenumerate(
    grid_matrix.to_numpy()
):
    ax.text(j,i,f"{value:+.2f}",
            ha="center",va="center")
fig.colorbar(
    heat,ax=ax,
    label="Chênh EV 4−3 (triệu VND)",
)
plt.tight_layout()
plt.show()

print(grid_matrix.round(4).to_string())
~~~

**Vùng chuyển quyết định nằm ở nơi chênh EV≈0.** Ở đó sai số ước lượng p_up hoặc cost nhỏ cũng đủ đảo khuyến nghị, nên giải pháp linh hoạt (overtime, contractor theo điều kiện) có thể đáng xem xét. Lưới chỉ áp dụng công thức tắt cho tập ba scenarios gốc.

### Ô 16 — Stress AHT tăng 30% trên cả ba scenarios

~~~python
STRESS_AHT_FACTOR = 1.30

stress_inputs = scenario_inputs.copy()
stress_inputs[
    "aht_hours_per_ticket"
] = (
    stress_inputs["aht_hours_per_ticket"]
    * STRESS_AHT_FACTOR
)
stress_scenarios = evaluate_drivers(
    stress_inputs
)
stress_decisions = evaluate_decisions(
    stress_scenarios
)
stress_payoff_matrix = (
    stress_decisions.pivot(
        index="fte",
        columns="scenario",
        values="payoff_m",
    )
    .reindex(
        index=FTE_OPTIONS,
        columns=SCENARIO_NAMES,
    )
)

np.testing.assert_allclose(
    stress_scenarios[
        "required_hours"
    ].to_numpy(),
    [444.7404,514.8,605.475],
)
np.testing.assert_allclose(
    stress_payoff_matrix.to_numpy(),
    [
        [48.3132,81.84,114.285],
        [57.0536,160.64,238.285],
        [41.0536,144.64,267.76],
    ],
    atol=1e-8,
)
assert stress_payoff_matrix[
    "Thuận lợi"
].idxmax() == 5
assert stress_payoff_matrix[
    "Cơ sở"
].idxmax() == 4
assert stress_payoff_matrix[
    "Bất lợi"
].idxmax() == 4
assert (
    stress_payoff_matrix.loc[5,"Thuận lợi"]
    > stress_payoff_matrix.loc[4,"Thuận lợi"]
)

print(stress_payoff_matrix.round(4).to_string())
~~~

**Không thêm stress vào xác suất 25/50/25 như một kịch bản thứ tư có likelihood chưa biết.** Stress chỉ kiểm tra **độ bền của kết luận**: nếu xử lý ticket chậm đi 30%, 5 FTE có thể tối ưu ở trạng thái nhu cầu thuận lợi.

### Ô 17 — Hiển thị utilization và rủi ro phục vụ

~~~python
service = decision_rows.copy()
service["utilization_ratio"] = (
    service["required_hours"]
    / service["capacity_hours"]
)
service["covered_hours_ratio"] = (
    1.0
    -service["shortage_hours"]
    / service["required_hours"]
)

assert service[
    "utilization_ratio"
].gt(0).all()
assert service[
    "covered_hours_ratio"
].between(0,1).all()
assert np.isclose(
    service.loc[
        service["scenario"].eq("Cơ sở")
        & service["fte"].eq(3),
        "utilization_ratio",
    ].iloc[0],
    396/420,
)
assert np.isclose(
    service.loc[
        service["scenario"].eq("Thuận lợi")
        & service["fte"].eq(3),
        "covered_hours_ratio",
    ].iloc[0],
    420/465.75,
)

fig,ax = plt.subplots(figsize=(9,4))
for fte in FTE_OPTIONS:
    series = (
        service.loc[service["fte"].eq(fte)]
        .set_index("scenario")
        .reindex(SCENARIO_NAMES)
    )
    ax.plot(
        SCENARIO_NAMES,
        series["utilization_ratio"]*100,
        marker="o",
        label=f"{fte} FTE",
    )
ax.axhline(
    100,linestyle="--",
    label="Capacity = required hours",
)
ax.set(
    title="Monthly workload / capacity theo kịch bản",
    ylabel="Utilization (%)",
)
ax.legend()
plt.tight_layout()
plt.show()

print(service[[
    "scenario","fte","required_hours",
    "capacity_hours","utilization_ratio",
    "covered_hours_ratio","shortage_hours",
]].round(4).to_string(index=False))
~~~

**Covered hours ratio chỉ là proxy trên tổng giờ tháng**, không phải phần trăm ticket được giải quyết đúng SLA. Nếu ticket arrivals tập trung vào giờ cao điểm, một kịch bản có utilization tháng dưới 100% vẫn có thể vi phạm SLA. Cần staffing theo ca, skill mix, queueing và sự phân bố yêu cầu.

### Ô 18 — Bảng bàn giao có kiểm tra giả định và quyết định

~~~python
handoff = pd.DataFrame([{
    "model_version":MODEL_VERSION,
    "decision_at_utc":str(DECISION_AT_UTC),
    "target_month_utc":str(TARGET_MONTH_UTC),
    "n_scenarios":len(SCENARIO_NAMES),
    "n_decision_options":len(FTE_OPTIONS),
    "scenario_weights_are_empirical":False,
    "scenario_weights_are_illustrative":True,
    "hours_per_fte":HOURS_PER_FTE,
    "labor_cost_m_per_fte":
        LABOR_COST_M_PER_FTE,
    "shortage_loss_m_per_hour":
        SHORTAGE_LOSS_M_PER_HOUR,
    "base_net_bookings":float(
        scenarios.loc[
            scenarios["scenario"].eq("Cơ sở"),
            "net_bookings",
        ].iloc[0]
    ),
    "base_support_hours":float(
        scenarios.loc[
            scenarios["scenario"].eq("Cơ sở"),
            "required_hours",
        ].iloc[0]
    ),
    "upside_support_hours":float(
        scenarios.loc[
            scenarios["scenario"].eq("Thuận lợi"),
            "required_hours",
        ].iloc[0]
    ),
    "upside_shortage_3_fte_hours":
        shortage_3_upside,
    "maximin_fte":choice_maximin,
    "minimax_regret_fte":
        choice_minimax_regret,
    "illustrative_ev_fte":
        choice_expected_value,
    "expected_payoff_3_fte_m":float(
        expected_payoff.loc[3]
    ),
    "expected_payoff_4_fte_m":float(
        expected_payoff.loc[4]
    ),
    "max_regret_3_fte_m":float(
        max_regret.loc[3]
    ),
    "max_regret_4_fte_m":float(
        max_regret.loc[4]
    ),
    "evpi_m":evpi_m,
    "p_upside_break_even":
        p_upside_break_even,
    "lambda_break_even_if_p_upside_25pct":
        incremental_labor_m
        / (0.25*upside_shortage_at_3),
    "stress_factor_aht":STRESS_AHT_FACTOR,
    "stress_upside_best_fte":int(
        stress_payoff_matrix[
            "Thuận lợi"
        ].idxmax()
    ),
    "decision_scope_note":
        "single month; 3/4/5 committed FTE",
    "financial_scope_note":
        "synthetic contribution after staff and shortage",
    "causal_claim":"NONE",
    "production_readiness":
        "NOT READY: assumptions not calibrated",
}])

assert handoff.shape == (1,30)
assert handoff.loc[0,"base_net_bookings"] == 1440
assert handoff.loc[0,"base_support_hours"] == 396
assert handoff.loc[0,"upside_support_hours"] == 465.75
assert handoff.loc[0,"maximin_fte"] == 3
assert handoff.loc[0,"minimax_regret_fte"] == 4
assert handoff.loc[0,"illustrative_ev_fte"] == 3
assert np.isclose(
    handoff.loc[0,"evpi_m"],7.4375
)
assert handoff.loc[
    0,"stress_upside_best_fte"
] == 5
assert handoff.loc[
    0,"production_readiness"
].startswith("NOT READY")

print(handoff.round(5).to_string(index=False))
~~~

Bảng handoff ghi **các định nghĩa và phiên bản tối thiểu**, không tự động là dữ liệu sẵn dùng cho tuyển nhân sự thật. Khi production cần bổ sung owner, dữ liệu source/as-of, confidence cho từng driver, cost reconciliation, scenario provenance, backtests, phân bổ workload theo ca, SLA threshold, constraints, hành động thay thế linh hoạt và kế hoạch kiểm tra sau quyết định.
## 11. Đọc kết quả để đề xuất hành động, không chỉ chọn một con số

### 11.1. Một khuyến nghị tốt có ba lớp

**Lớp 1 — Quan sát trong mô hình:** 3 FTE đủ tổng giờ ở cơ sở và bất lợi, nhưng thiếu **45,75 giờ** trong thuận lợi. 4 FTE đủ ở cả ba tình huống chính. 5 FTE tốn thêm 16 triệu so với 4 mà không tăng capacity được sử dụng trong ba trạng thái đó.

**Lớp 2 — Quy tắc quyết định:** nếu quản trị tối ưu **expected payoff** với trọng số giả định 25/50/25 và chi phí thiếu 1 triệu/giờ, 3 FTE thắng EV **4,5625 triệu** so với 4. Nếu quản trị ưu tiên **minimax regret**, 4 FTE thắng vì max regret **16 triệu**, thấp hơn **29,75 triệu** của 3.

**Lớp 3 — Điều kiện xác minh và trigger:** nên thu thập thêm dữ liệu về xác suất nhu cầu thuận lợi, ticket mix và AHT, xác nhận tổn thất thực khi thiếu giờ; có contingency nếu observed early leading signals hoặc forecast workload vượt ngưỡng. Ví dụ, thay vì tuyển full-time thêm một người ngay lập tức, có thể đánh giá **hợp đồng overtime/outsourcing có thể kích hoạt khi cần**. Nhưng một phương án linh hoạt mới phải có **lead time, giá, chất lượng, điều kiện sử dụng và ma trận payoff riêng**; không mặc định luôn tốt hơn.

Một quyết định “dùng 3 FTE” mà thiếu lớp 2 và lớp 3 là một **kết luận quá mức chắc chắn** từ những giả định chưa được kiểm định.

### 11.2. Mục tiêu SLA có thể khác mục tiêu lợi nhuận

Payoff ở bài dùng **giờ phục vụ thiếu có chi phí tiền tệ**, nhưng tổ chức có thể đặt một **ràng buộc tối thiểu** không quy đổi hoàn toàn thành tiền: ví dụ không quá 5% demand hours bị thiếu, hoặc không quá một số giờ chậm xử lý theo cấp độ ưu tiên.

Xét kịch bản thuận lợi với 3 FTE:

\[
\boxed{
CoverageHours
=\frac{420}{465{,}75}
\approx\boxed{90{,}18\%}.
}
\]

Do đó **9,82% tổng giờ hỗ trợ có nguy cơ thiếu** theo proxy đơn giản. Nếu rule nội bộ bắt buộc coverage ít nhất **95% hours** trong mọi kịch bản chính, **3 FTE không đạt điều kiện**, dù nó có EV cao hơn. 4 FTE đạt proxy full-hour coverage trong cả ba scenarios chính; tuy nhiên **không thể đồng nhất proxy tổng giờ với SLA trả lời trong 10 phút hoặc CSAT**.

Khi có các ràng buộc cứng (service level, tuân thủ, an toàn), hãy **lọc phương án vi phạm trước**, rồi tối ưu payoff trên tập khả thi. Không thay một ràng buộc pháp lý bắt buộc bằng một penalty tiền tùy ý.

### 11.3. Tìm ngưỡng trigger bằng available-at features

Một đề xuất vận hành có thể ghi:

- **Mốc khóa quyết định:** tuyển/cam kết FTE theo chính sách ngày 15/12.
- **Mốc theo dõi:** kiểm tra forecast sessions/booking pace và lịch sự kiện hàng tuần khi vào tháng 01.
- **Nguồn leading signal hợp lệ:** bookings pipeline đã hình thành, kế hoạch campaign được phê duyệt, staffing absenteeism đã biết, case complexity theo ticket đang mở.
- **Ngưỡng đánh giá:** dự báo demand hours vượt **420 giờ** hoặc upper forecast bound vượt mức SLA tolerance.
- **Hành động phản ứng:** đàm phán phụ trợ staffing theo giờ, chuyển ca, queue prioritization; phải được chốt trước với lead time và cost.
- **Guardrails:** CSAT, severe unresolved tickets, backlog, overtime fatigue, cancellation/complaint increase.
- **Tái đánh giá:** khi actual đã matured, so scenario assumptions với outcomes và quyết định đã được thực hiện.

**Không dùng actual cuối tháng để tuyên bố đã có tín hiệu từ đầu tháng.** Một trigger có ích phải dùng dữ liệu **đã available trước khi hành động**, không phải hindsight.

### 11.4. Phân biệt quyết định tĩnh và quyết định theo giai đoạn

Mô hình bài chọn duy nhất số FTE trước tháng, không cho điều chỉnh. Nhưng trong kinh doanh có thể có **hai bước**:

1. Cam kết 3 FTE cố định.
2. Nếu signal nhu cầu cao vượt ngưỡng ở giữa tháng, thuê thêm giờ hỗ trợ/đổi ca nếu có hợp đồng.

Khi đó bài toán không chỉ là chọn \(k\in\{3,4,5\}\), mà là **policy có điều kiện** \(\pi(signal)\), đòi hỏi:

- phân phối tín hiệu conditional on true scenario;
- chi phí và lead time hành động bổ sung;
- hiệu quả thực tế của thêm capacity;
- dữ liệu signal thực sự có sớm;
- đánh giá ex ante/policy backtest thay vì “chọn theo actual scenario”.

Đây là bước mở rộng hợp lý sau scenario analysis, nhưng **không thể tự tính giá trị** khi chưa có thông tin về tín hiệu và phương án phản ứng.

### 11.5. Báo “dữ liệu không chắc” một cách định lượng

Khi nguồn assumptions không đáng tin, memo có thể tách:

| Loại giá trị | Đang biết chắc? | Cần xác minh |
| --- | --- | --- |
| Sessions 30k/40k/50k | **Không** — giả định | Forecast calibration, traffic source mix |
| Conversion 3,4%–4,5% | **Không** — giả định | Booking funnel cohort, historical intervals |
| Cancellation 8%–14% | **Không** — giả định | Maturity, refund, seasonality |
| AHT 0,45–0,60h | **Không** — giả định | Severity, channel, time recording |
| 140 giờ/FTE | **Chỉ trong mô hình** | Absences, shift scheduling, training |
| 16 triệu/FTE | **Chỉ trong mô hình** | Fully loaded cost, ramp-up, overtime |
| 1 triệu/giờ thiếu | **Chưa đo được** | SLA causality, chargebacks, lost customers |
| Xác suất 25/50/25 | **Minh họa** | Joint scenario distribution/backtest |

**Không biến thiếu dữ liệu thành xác suất chính xác giả.** Nếu trọng số không có nguồn, trình bày **dải kết quả và ngưỡng đảo quyết định** có thể trung thực hơn một con số EV làm tròn.

### 11.6. Đầu ra quản trị nên có gì?

Một **decision brief** có thể gồm:

1. Câu hỏi quyết định, ngày chốt và owner.
2. Những phương án thực tế khả thi và constraints.
3. Ba scenario narratives với joint drivers, nguồn và ngày khóa.
4. KPI dẫn xuất: gross/net bookings, revenue, contribution, ticket hours.
5. Bảng payoff và regret có đơn vị.
6. Tiêu chí quyết định được thống nhất từ trước.
7. Sensitivity đến probability, loss cost, ticket rate, AHT và capacity.
8. Stress cases, đặc biệt những tình huống vượt capacity mà ba states gốc chưa bao phủ.
9. Dữ liệu cần bổ sung và **trigger/contingency**.
10. Rủi ro, kiểm soát quality và ngày đánh giá lại sau quyết định.

**Không trình bày chỉ một bảng “cơ sở/thuận lợi/bất lợi” mà thiếu cơ chế tạo số và quyết định tương ứng**. Một scenario analysis hữu ích là một **quy trình ra quyết định có thể kiểm toán**.

## 12. Các sai lầm thường gặp khi phân tích kịch bản

| Sai lầm | Vì sao sai | Cách kiểm soát |
| --- | --- | --- |
| “Thuận lợi” nghĩa mọi KPI vận hành đều tốt | Demand cao có thể vượt capacity | Tính giờ, shortage và SLA cho từng state |
| Coi “bất lợi” chắc chắn là workload lớn nhất | Thị trường yếu có thể ít ticket hơn | Tách commercial và operational dimensions |
| Gọi ba scenarios là P10/P50/P90 tự động | Chưa có joint calibrated distribution | Ghi assumptions và evidence |
| Gán 25/50/25 mà không nói giả định | Tạo expected value có vẻ chắc chắn | Gắn nhãn illustrative, sensitivity |
| Tính sessions × conversion rồi trừ 10 bookings thay vì hủy 10% | Nhầm rate với count | Nhân \((1-cancel)\) |
| Dùng gross bookings để tính completed GBV | Bao gồm giao dịch đã hủy | Xác định net/cancel maturation |
| Xem GBV là platform revenue | Không trừ take rate | Doanh thu = GBV × take rate |
| Chi phí biến đổi đã gồm support nhưng trừ staff lần nữa | Double count | Cost taxonomy minh bạch |
| “Net bookings 877,2” là số giao dịch quan sát | Đây là expected value | Giữ số thực đến cuối, ghi kỳ vọng |
| Chỉ đổi một KPI và gọi là joint scenario | Bỏ phụ thuộc giữa drivers | Joint narratives/correlation |
| Chọn P90 mỗi biến rồi cho chúng xảy ra cùng nhau | Có thể tạo tổ hợp bất khả thi | Kiểm tra dependency/supply constraints |
| Lấy arithmetic mean của ba outcomes thành forecast chắc chắn | Không có xác suất và phi tuyến | Không gán trọng số không có nguồn |
| Lấy payoff max mỗi scenario làm một lựa chọn trước kỳ | Hindsight/perfect information | Chọn rule ex ante |
| Nhầm maximin với minimax regret | Hai mục tiêu khác nhau | Báo worst payoff và max regret riêng |
| Chọn maximin rồi gọi “an toàn SLA” | Maximin profit không đo SLA trực tiếp | Đặt hard guardrail SLA |
| Xem 5 FTE dominated cho mọi tình huống | Dominance phụ thuộc states trong bảng | Stress ngoài ba states |
| Gọi expected value là actual forecast chắc chắn | EV là kỳ vọng điều kiện | Báo variability/tail risk |
| Gọi EVPI là ROI của mô hình dự báo | Perfect info khác noisy signal | EVSI, deployment cost, trial |
| Chỉ làm one-way sensitivity rồi chốt rủi ro tổng | Drivers có tương quan và phi tuyến | Two-way/joint stress |
| Tính ở mức tháng nhưng kết luận không vi phạm SLA theo giờ | Aggregate che peaks | Queue/shift/skills analysis |
| Dùng data January actual vào scenario chốt December | Look-ahead leakage | As-of data snapshot |
| Đổi assumption sau khi nhìn actual mà không version | Không replay được | Freeze scenario version |
| Không có owner cho conversion/ticket rate | Inputs không được kiểm chứng | Data dictionary và lineage |
| Chọn số FTE theo một KPI “đẹp” nhất | Chỉ số không phản ánh cost/constraints | Decision objective + guards |
| Xem đổi FTE là nguyên nhân của thay đổi conversion | Mô hình chưa có phản hồi causal | Experiment/causal model khi cần |
| Tính chi phí shortage như tiền thật đã mất | Penalty là proxy giả định | Validate bằng causal/business evidence |
| Không xem phi tuyến tại mốc 420/560h | Decision thay đổi đột ngột gần capacity | Grid/stress quanh ngưỡng |
| Cắt giảm FTE dựa riêng trên ví dụ synthetic | Không có dữ liệu thực | Pilot, governance, approval |

## 13. Bài tập thực hành

**Bài 1 — Khóa phạm vi.** Doanh nghiệp cần ra quyết định gì, vào thời điểm nào, cho tháng nào? Kể tên ba phương án và năng lực giờ hỗ trợ mỗi phương án. Vì sao actual tháng mục tiêu chưa được dùng để tính scenarios?

**Bài 2 — Ba kịch bản.** Liệt kê sessions/conversion/cancellation/AOV và tỷ lệ ticket/AHT của cơ sở. Vì sao một kịch bản thuận lợi về doanh thu vẫn có thể gây thiếu giờ hỗ trợ?

**Bài 3 — Funnel cơ sở.** Tính gross bookings và net bookings từ 40.000 sessions, conversion4%, cancellations10%. Giải thích tại sao net bookings có thể khác gross.

**Bài 4 — Revenue và contribution cơ sở.** Với ABV 1,8 triệu, take rate12% và cost0,06 triệu/net booking, tính GBV, platform revenue, variable cost và pre-support contribution. Vì sao GBV không phải platform revenue?

**Bài 5 — Kịch bản bất lợi.** Tính net bookings, revenue, contribution, expected tickets và support hours từ bộ driver bất lợi trong bảng. Giải thích vì sao 877,2 bookings có thể xuất hiện trong một phép phân tích nhưng không phải giao dịch quan sát được.

**Bài 6 — Kịch bản thuận lợi.** Tính expected tickets, required support hours và shortage nếu chọn 3 FTE/4 FTE. Tại sao tổng giờ dưới 560 chưa đủ bảo đảm mọi SLA theo ca?

**Bài 7 — Payoff matrix.** Với nhân sự 16 triệu/FTE và shortage penalty1 triệu/giờ, tính payoff cơ sở cho 3/4/5 FTE, payoff thuận lợi cho 3/4/5 FTE. Lựa chọn nào tối ưu nếu biết chắc trạng thái thuận lợi?

**Bài 8 — Regret.** Từ payoff matrix, lập regret ở bất lợi/cơ sở/thuận lợi. Tính max regret từng FTE; phương án nào thắng theo minimax regret?

**Bài 9 — Maximin.** Lấy payoff nhỏ nhất trong ba states cho mỗi phương án, chọn maximin. Vì sao kết quả có thể khác minimax regret mà không có một quy tắc nào bị tính sai?

**Bài 10 — Expected value.** Giả định trọng số bất lợi25%, cơ sở50%, thuận lợi25% chỉ để tính minh họa. Tính EV của 3,4,5 FTE và chênh EV 3−4. Được gọi 3 FTE là lựa chọn chắc chắn tốt nhất không?

**Bài 11 — EVPI.** Tính payoff kỳ vọng nếu biết trước state và được chọn FTE tối ưu riêng từng state; từ đó tính EVPI. Vì sao EVPI không phải ROI chắc chắn của một dự án forecast/dashboard?

**Bài 12 — Ngưỡng xác suất.** Với shortage 3 FTE tại thuận lợi45,75 giờ và chi phí bổ sung nhân sự 16 triệu, chứng minh \(\Delta EV_{4-3}=45,75p_U-16\). Tính \(p_U\) hòa vốn và giải thích điều kiện để công thức tắt hợp lệ.

**Bài 13 — Ngưỡng chi phí thiếu giờ và lưới hai chiều.** Nếu p_U=25%, shortage penalty phải vượt bao nhiêu để 4 FTE thắng EV? Với p_U=35%, penalty=1 triệu/giờ, quyết định nào chỉ vừa nhỉnh hơn và chênh EV bao nhiêu?

**Bài 14 — Stress AHT.** Tăng AHT của mọi scenario thêm 30%. Tính required hours mới và payoff thuận lợi của 3,4,5 FTE; lựa chọn tối ưu là gì? Điều này có phủ nhận mệnh đề 5 FTE dominated trong ba scenarios gốc không?

**Bài 15 — Sensitivity, dữ liệu và bias.** Nếu kịch bản cơ sở có tickets per booking tăng từ 0,55 lên 0,65 trong khi mọi input khác giữ nguyên, support hours là bao nhiêu và phương án 3 hay4 có payoff lớn hơn? Kể năm nguồn dữ liệu cần xác minh và một rủi ro khi gộp quantiles các driver.

**Bài 16 — Memo hỗ trợ quyết định.** Viết 8–10 câu cho đội vận hành/Finance: nêu kỳ quyết định, ba scenarios, payoff tại cơ sở/thuận lợi, khác biệt maximin–minimax regret–EV, ngưỡng 34,97%, stress AHT, dữ liệu cần xác minh, rủi ro SLA và trigger ứng phó. Trình bày sao cho người đọc không hiểu nhầm giả định là số liệu thực.

## 14. Đáp án tự đối chiếu

1. **Bài 1:** Chốt số **FTE hỗ trợ khách cho tháng 01/2027** vào **15/12/2026 00 UTC**. Lựa chọn **3/4/5 FTE** có công suất **420/560/700 giờ/tháng**, chi phí **48/64/80 triệu VND**. Actual tháng 01 chưa xảy ra tại mốc chốt nên không được nhìn tương lai; đây là mô hình dự báo điều kiện, không phải báo cáo actual.

2. **Bài 2:** Cơ sở có **40.000 sessions**, **4% conversion**, **10% hủy**, **ABV 1,8 triệu**, **0,55 ticket/net booking**, **AHT 0,5 giờ/ticket**, take rate12%, variable cost0,06 triệu/booking. Thuận lợi về doanh thu có bookings nhiều hơn nên tổng ticket hours **465,75**, vượt **420 giờ của 3 FTE** dù mỗi ticket xử lý nhanh hơn.

3. **Bài 3:** Gross \(40.000×0,04=\boxed{1.600}\) bookings; net \(1.600×0,90=\boxed{1.440}\) bookings. Net loại kỳ vọng hủy; phải dùng đúng thời điểm đo cancellation và không coi gross=completed.

4. **Bài 4:** GBV \(1.440×1,8=\boxed{2.592}\) triệu VND. Revenue \(2.592×0,12=\boxed{311,04}\) triệu. Variable cost \(1.440×0,06=\boxed{86,40}\) triệu. Pre-support contribution \(311,04-86,40=\boxed{224,64}\) triệu. GBV là giá trị booking hoàn tất, nền tảng chỉ ghi phần take rate trong mô hình.

5. **Bài 5:** Gross \(30.000×0,034=1.020\); net \(1.020×0,86=\boxed{877,2}\). GBV \(877,2×1,65=1.447,38\), revenue \(1.447,38×0,12=\boxed{173,6856}\) triệu; variable cost \(877,2×0,06=52,632\); contribution \(\boxed{121,0536}\) triệu. Tickets \(877,2×0,65=\boxed{570,18}\), hours \(570,18×0,60=\boxed{342,108}\). Các số lẻ là **kỳ vọng mô hình**, không phải phần giao dịch thực.

6. **Bài 6:** Net2070; tickets \(2.070×0,50=\boxed{1.035}\); hours \(1.035×0,45=\boxed{465,75}\). Với 3 FTE thiếu \(465,75-420=\boxed{45,75}\) giờ, 4 FTE thiếu **0** ở tổng giờ tháng. Peak-hour arrival, shift overlap, skill mix và queue SLA có thể vẫn làm thiếu dịch vụ khi tổng giờ đủ.

7. **Bài 7:** Cơ sở pre-support contribution224,64 triệu và không phương án nào thiếu giờ, nên payoffs **3/4/5 FTE =176,64/160,64/144,64 triệu**. Thuận lợi contribution347,76 và 3 FTE thiếu45,75 giờ ⇒ payoffs **254,01/283,76/267,76 triệu**. Nếu biết chắc thuận lợi trước khi chốt FTE, **4 FTE** tối ưu.

8. **Bài 8:** Regret 3 FTE theo bất lợi/cơ sở/thuận lợi là **0/0/29,75**; 4 FTE là **16/16/0**; 5 FTE là **32/32/16**. Max regret tương ứng **29,75/16/32** triệu. Minimax regret chọn **4 FTE**.

9. **Bài 9:** Worst payoffs của 3/4/5 FTE là **73,0536/57,0536/41,0536 triệu**, nên maximin chọn **3 FTE**. Maximin bảo vệ **mức lợi ích thấp nhất**, minimax regret bảo vệ **độ tiếc nuối so với phương án tốt nhất sau khi biết state**; hai objective khác nhau.

10. **Bài 10:** \(EV_3=0,25×73,0536+0,5×176,64+0,25×254,01=\boxed{170,0859}\) triệu. \(EV_4=\boxed{165,5234}\), \(EV_5=\boxed{149,5234}\). Chênh \(EV_3-EV_4=\boxed{4,5625}\) triệu. **Không** gọi đây là lựa chọn chắc chắn vì weights chỉ minh họa, costs và states cũng giả định; có thể thay đổi quyết định nếu mục tiêu SLA khác.

11. **Bài 11:** Perfect information cho phép 3 FTE ở bất lợi/cơ sở, 4 FTE ở thuận lợi. \(EV_{\mathrm{perfect}}=0,25×73,0536+0,5×176,64+0,25×283,76=\boxed{177,5234}\) triệu. \(EVPI=177,5234-170,0859=\boxed{7,4375}\) triệu. Perfect information chưa có thật; forecast là noisy signal, còn project có chi phí triển khai, nên EVPI **không phải ROI/giá trị chắc chắn**.

12. **Bài 12:** Ở bất lợi/cơ sở, thêm FTE thứ tư tốn16 triệu mà không giảm shortage: \(\Delta=-16\). Ở thuận lợi, tránh45,75 triệu shortage và tốn16 triệu: \(\Delta=+29,75\). Do đó \(\Delta EV=p_U(29,75)+(1-p_U)(-16)=45,75p_U-16\). Hòa vốn \(p_U=16/45,75≈\boxed{34,97\%}\). Công thức tắt chỉ đúng khi **các states còn lại không thiếu với 3 FTE** và **4 FTE luôn đủ giờ**, với \(\lambda=1\), như ba scenarios gốc.

13. **Bài 13:** Với p_U=0,25, điều kiện \(0,25×45,75×\lambda>16\) cho \(\lambda>\boxed{1,3989\text{ triệu VND/giờ}}\). Với p_U=0,35 và \(\lambda=1\), chênh \(\Delta EV=0,35×45,75-16=\boxed{+0,0125\text{ triệu VND}}\) (≈12.500 VND): **4 FTE chỉ vừa hơn**, một thay đổi nhỏ của giả định có thể đảo.

14. **Bài 14:** Hours khi AHT+30%: bất lợi \(342,108×1,3=\boxed{444,7404}\), cơ sở \(396×1,3=\boxed{514,8}\), thuận lợi \(465,75×1,3=\boxed{605,475}\). Payoff thuận lợi stress của 3/4/5 FTE: **114,285/238,285/267,76 triệu**, tối ưu là **5 FTE**. Điều này không mâu thuẫn vì mệnh đề “5 FTE bị 4 thống trị” chỉ áp dụng **ba trạng thái gốc**, không phải stress mới.

15. **Bài 15:** Net cơ sở1440 không đổi; tickets mới \(1440×0,65=\boxed{936}\); hours \(936×0,5=\boxed{468}\). 3 FTE thiếu48 giờ nên payoff \(224,64-48-48=\boxed{128,64}\) triệu; 4 FTE đủ và payoff \(224,64-64=\boxed{160,64}\), do đó **4 FTE hơn32 triệu** trong sensitivity case. Nguồn xác minh có thể là sessions analytics, booking ledger/conversion, cancellations lifecycle, support tickets/booking IDs, AHT agent logs, contract take rate/cost accounting, workforce productive hours. Một rủi ro của việc ghép quantiles là tạo **tổ hợp các driver không có tính khả tín chung** do tương quan/constraints.

16. **Bài 16:** Ví dụ memo: “Đội cần chốt nhân sự hỗ trợ khách **tháng 01/2027** vào ngày **15/12/2026**, khi chưa có actual tháng mục tiêu. Mô hình giả định ba trạng thái bất lợi/cơ sở/thuận lợi với qualified sessions **30.000/40.000/50.000** và mức chuyển đổi, hủy, giá trị booking, ticket rate, AHT tương ứng. Nhu cầu support hours được suy ra là **342,108/396/465,75**. Ba FTE có 420 giờ, nên đủ tại cơ sở nhưng thiếu **45,75 giờ** nếu nhu cầu thuận lợi. Với penalty giả định 1 triệu/giờ, payoff cơ sở của 3/4 FTE là **176,64/160,64 triệu**, nhưng ở thuận lợi là **254,01/283,76 triệu**. **Maximin** và **EV theo trọng số giả định 25/50/25** chọn 3 FTE, còn **minimax regret** chọn 4 FTE; không có tiêu chí nào tự có quyền ưu tiên nếu chưa thống nhất mục tiêu. Bốn FTE vượt ba FTE theo EV khi xác suất thuận lợi lớn hơn **34,97%**, một **ngưỡng điều kiện**, không phải xác suất đã ước lượng. Stress AHT+30% có thể làm ngay cả 4 FTE thiếu giờ ở thuận lợi và 5 FTE trở nên tốt nhất trong stress. Trước khi quyết định cần xác minh AHT, ticket rate, fully loaded FTE cost, tổn thất thiếu dịch vụ, nguồn forecast và ràng buộc SLA. Nên chuẩn bị trigger theo workload đã quan sát và phương án overtime/outsourcing có lead time, cùng lịch đánh giá lại sau actual mature; mọi số trên chỉ là dữ liệu tổng hợp để học.”

## 15. Checklist chất lượng phân tích kịch bản

### Trước khi xây số

- [ ] Nêu **một quyết định** cụ thể cần chốt trước khi kết quả xảy ra.
- [ ] Ghi thời điểm ra quyết định, kỳ mục tiêu, timezone, owner và approver.
- [ ] Xác định các phương án thực sự thực thi được, lead time và constraints.
- [ ] Chốt objective trước: EV, worst payoff, regret, SLA hoặc multiple criteria.
- [ ] Xác định từng driver và đơn vị đo, không trộn % với count.
- [ ] Định nghĩa gross/net bookings, GBV, platform revenue và cost taxonomy.
- [ ] Đảm bảo variable cost không double-count support labor hay shortage penalty.
- [ ] Chọn **joint scenarios có câu chuyện và nguồn**; không ghép P90 đơn biến máy móc.
- [ ] Ghi rõ base/up/down là giả định, **không tự gọi là forecast quantiles**.
- [ ] Không gán probabilities nếu chưa có nguồn; nếu minh họa, gắn nhãn rõ.

### Kiểm tra model và phép tính

- [ ] Một driver tree được dùng nhất quán cho cả ba scenarios.
- [ ] Conversion, cancellation, take rate dùng số thập phân đúng quy ước.
- [ ] Expected tickets và net bookings có thể là số lẻ; chỉ làm tròn khi hiển thị.
- [ ] Capacity = productive hours/FTE × FTE được giải thích và kiểm tra.
- [ ] Shortage = max(workload − capacity,0), không âm.
- [ ] Payoff = contribution − FTE cost − shortage penalty, đúng đơn vị.
- [ ] Payoff matrix đúng số phương án × số kịch bản.
- [ ] Regret = best payoff theo state − payoff phương án, không âm.
- [ ] Dominance chỉ được kết luận trong **tập states** đang xét.
- [ ] EV chỉ được tính từ weights không âm và tổng bằng1, có caveat về nguồn.
- [ ] EVPI không âm và được diễn giải là giới hạn trên của perfect information.
- [ ] Threshold quyết định được kiểm tra bằng bảng payoff, không công thức tắt ngoài điều kiện.
- [ ] Các bảng và đồ thị hiển thị cả đơn vị triệu VND/giờ/FTE.
- [ ] Không sửa giả định sau khi thấy actual mà không version/restate.

### Nhạy cảm, rủi ro và vận hành

- [ ] One-way sensitivity có band theo dữ liệu hoặc phạm vi giả định rõ.
- [ ] Two-way sensitivity cho các cặp có thể đảo lựa chọn.
- [ ] Có stress test ngoài ba scenarios, bao gồm spikes và operational disruption.
- [ ] Nếu kịch bản thuận lợi về doanh thu gây overload, ghi rõ tradeoff.
- [ ] Không đồng nhất total-hour capacity với SLA theo ca hoặc giờ cao điểm.
- [ ] Có data-source owner, as-of availability và source/revision policy.
- [ ] Có kế hoạch backtest scenario ranges và decision loss ngoài mẫu.
- [ ] Có guardrails về SLA, customer impact, compliance và fatigue.
- [ ] Nếu ra quyết định dưới rủi ro, ưu tiên cost estimates có căn cứ.
- [ ] Có phương án contingency/outsourcing nếu khả thi, với lead time và cost model.
- [ ] Memo ghi tiêu chí đã chọn, phương án được đề xuất **có điều kiện**, và trigger thay đổi.
- [ ] Không coi số mô phỏng là khuyến nghị nhân sự thực tế hoặc bằng chứng nhân quả.

## 16. Ghi nhớ

- **Kịch bản cơ sở, thuận lợi, bất lợi** là ba bộ giả định **cùng cơ chế tạo kết quả**, không phải ba dự báo chắc chắn hay tự động tương ứng P10/P50/P90.
- Ví dụ tháng 01/2027 có ba trạng thái: sessions **30k/40k/50k**, conversion **3,4%/4%/4,5%**, cancellation **14%/10%/8%**. Phải mô hình hóa các drivers **cùng nhau**.
- Net bookings kỳ vọng **877,2/1.440/2.070**; pre-support contribution **121,0536/224,64/347,76 triệu VND**.
- Nhu cầu giờ hỗ trợ **342,108/396/465,75**; FTE 3/4/5 có năng lực **420/560/700 giờ** và chi phí **48/64/80 triệu**.
- Payoff 3 FTE **73,0536/176,64/254,01 triệu**; payoff 4 FTE **57,0536/160,64/283,76 triệu** theo bất lợi/cơ sở/thuận lợi.
- **Maximin payoff chọn 3 FTE**; **minimax regret chọn 4 FTE**. Không có một tiêu chí thống trị mọi mục tiêu quản trị.
- Với **trọng số minh họa 25/50/25**, expected payoff của 3/4/5 FTE là **170,0859/165,5234/149,5234 triệu**. Đây **không phải xác suất đã hiệu chuẩn**.
- **EVPI≈7,4375 triệu** chỉ là trần giá trị của perfect information trong mô hình, **không** phải ROI của dashboard hoặc dự án forecasting.
- 4 FTE thắng theo EV khi \(p_U>34,97\%\) với penalty1 triệu/h; hoặc \(\lambda>1,3989\) triệu/h khi \(p_U=25\%\).
- Kịch bản **thuận lợi về nhu cầu vẫn thiếu 45,75 giờ** nếu chỉ có 3 FTE, cho thấy tốt cho doanh thu chưa chắc tốt cho service capacity.
- Nếu **AHT tăng 30%**, giờ hỗ trợ lên **444,7404/514,8/605,475**, và 5 FTE trở thành tối ưu trong **stress thuận lợi**, nên dominance không thể ngoại suy ra ngoài tập scenarios.
- **One-way sensitivity** giúp tìm driver mạnh nhưng không thay được phân tích **joint uncertainty**, two-way interactions và stress có tính khả tín.
- Mọi con số phải **có as-of và giả định**, tránh data leakage, double-count cost và nhầm gross/net booking với revenue.
- Khuyến nghị có giá trị cần **mục tiêu quyết định, guardrails SLA, nguồn xác minh, triggers và trách nhiệm kiểm tra sau kỳ**; không chỉ một dòng “chọn phương án X”.

Tư duy **“khóa quyết định trước kỳ → xác định các phương án và constraints → dựng joint scenarios có nguồn → dùng cùng driver tree để tính kết quả → lập payoff/regret matrix → chọn tiêu chí ra quyết định → thử độ nhạy của xác suất, chi phí và năng suất → stress ngoài ba states → xác nhận dữ liệu/sự phụ thuộc/causal assumptions → công bố khuyến nghị có điều kiện cùng trigger và guardrails”** giúp người làm DATA_ANALYTICS phân tích kịch bản cơ sở, thuận lợi và bất lợi một cách minh bạch, có thể kiểm toán và hữu ích cho quyết định kinh doanh.
