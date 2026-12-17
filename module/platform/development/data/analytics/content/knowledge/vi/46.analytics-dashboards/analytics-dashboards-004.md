# Lựa chọn KPI, baseline, mục tiêu và mốc so sánh

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. **Bắt đầu từ quyết định** mà dashboard cần hỗ trợ, thay vì chọn chỉ số vì dữ liệu có sẵn hoặc biểu đồ đẹp.
2. Phân biệt **metric, KPI, north-star/primary outcome, leading indicator, diagnostic metric và guardrail**; chọn một nhóm chỉ số đủ để hành động nhưng không làm người đọc quá tải.
3. Viết **metric contract** có grain, numerator, denominator, event time, eligibility, timezone, attribution window, định nghĩa hủy, đơn vị và người chịu trách nhiệm.
4. Chọn **baseline phù hợp câu hỏi**: kỳ liền trước, kỳ tương đương theo lịch, rolling historical baseline, cohort, segment-adjusted baseline, target plan hoặc đối chứng/thử nghiệm; nêu giới hạn mỗi cách.
5. Tính chính xác **chênh tuyệt đối, điểm phần trăm (pp), biến động tương đối, target gap, expected count at target** và phân biệt “so với tuần trước” với “so với mục tiêu”.
6. Hiểu cách **tổng đếm tăng trong khi tỷ lệ giảm**, cách ratio-of-sums khác trung bình không trọng số, và tác động của cơ cấu traffic giữa các nhóm.
7. Thiết kế dashboard gồm **KPI cards, trend có baseline/target, breakdown đủ mẫu số, guardrail, freshness và panel hành động** phù hợp thói quen sử dụng.
8. Thiết lập **as-of timestamp, data completeness, partial period, delayed outcomes, versioning, filter semantics, access control** và điều kiện không được so sánh.
9. Dùng **Python/pandas/NumPy**, **base R** và SQL minh họa để tái dựng dữ liệu, kiểm tra phép đối soát, sinh bảng so sánh và vẽ biểu đồ.
10. Viết một **nhận định có căn cứ nhưng không suy diễn nhân quả**, đồng thời xác định điều kiện cảnh báo, người sở hữu và bước kiểm chứng tiếp theo.

Bài nằm trong chương **Dashboard phân tích** của dịch vụ **DATA_ANALYTICS**. Phạm vi dịch vụ là chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Dashboard trong bài là **công cụ ra quyết định có hợp đồng dữ liệu**, không phải một tập hợp những con số đơn lẻ.

> **Câu hỏi xuyên suốt:** “Trong tuần gần nhất, số đặt chỗ hoàn tất tăng nhưng tỷ lệ chuyển đổi giảm. Chúng ta nên coi đây là tiến triển hay cảnh báo, so với mức nào, thiếu bao nhiêu so với mục tiêu và điều tra phân khúc nào trước?”

**Phạm vi dữ kiện:** Mọi tuần, sessions, booking, tỷ lệ hủy, tiền VND và phân khúc trong bài là **số liệu giả định để học tập**, không phải dữ liệu sản phẩm thực tế. Không có PRACTICE_CONTEXT bổ sung và SPECIAL_NOTE được giao là rỗng. Những tình huống độc lập được ghi rõ, không cộng vào fixture chính. Mọi kiểm định thống kê chỉ là minh họa theo giả định, không được coi là bằng chứng về một quần thể thật được lấy mẫu ngẫu nhiên.

## 1. Dashboard phục vụ ai, quyết định gì?

### 1.1. Bắt đầu từ decision statement

Một dashboard vận hành có giá trị khi trả lời được:

> “Mỗi thứ Hai sau khi dữ liệu đã trưởng thành, Product và Growth cần xác định tỷ lệ phiên đặt chỗ thành công có đạt **22%** không; nếu chưa đạt, xác định **quy mô gap, nhóm/luồng có liên quan, trạng thái hủy và chất lượng dữ liệu**, rồi quyết định có cần điều tra hoặc thử nghiệm cải thiện checkout trong tuần tới hay không.”

Từ đó mới quyết định KPI, baseline và cách trình bày.

| Thành phần | Quy ước ví dụ |
| --- | --- |
| **Người sử dụng chính** | Product Lead và Growth Lead |
| **Người hỗ trợ** | Data Analytics, Engineering, Operations |
| **Câu hỏi** | Khối lượng booking, tỷ lệ chuyển đổi và hủy có đang cải thiện? |
| **Cadence** | Review theo tuần đã hoàn chỉnh, vào đầu tuần kế tiếp hoặc khi data mature |
| **KPI chính** | Session-to-qualified-booking conversion rate |
| **Metric khối lượng** | Eligible sessions, converting sessions/bookings |
| **Metric kinh tế ngữ cảnh** | Gross booking value (GBV), AOV |
| **Guardrail** | Tỷ lệ bookings bị hủy trong 7 ngày |
| **Mục tiêu kế hoạch** | CR tối thiểu 22%; cancellation rate tối đa 5% |
| **Baseline cần hiển thị** | Tuần trước, ba tuần trước đã hoàn chỉnh (weighted), mục tiêu |
| **Hành động mong đợi** | Mở phân tích theo channel, xác thực dữ liệu, đăng ký giả thuyết |

Nếu dashboard chủ yếu cho Finance, có thể chọn **contribution margin, revenue recognition và refund loss** làm chỉ số chính; nếu dùng để kiểm tra lỗi dịch vụ, ưu tiên **booking failure rate, latency và payment incidents**. **Không có một danh sách KPI phổ quát cho mọi quyết định.**

### 1.2. Metric không nhất thiết là KPI

- **Metric:** một đại lượng đo được, chẳng hạn số sessions, số bookings hoặc AOV.
- **KPI:** một metric được chọn làm thước đo tiến triển của **mục tiêu cụ thể**, có owner, target/cadence và điều kiện diễn giải.
- **Primary outcome:** chỉ số kết quả quan trọng nhất cho câu hỏi; ví dụ conversion rate trong dashboard checkout.
- **North-star metric:** một metric định hướng giá trị dài hạn cho sản phẩm, không mặc nhiên trùng với KPI vận hành tuần.
- **Leading indicator:** dấu hiệu sớm, ví dụ số sessions bắt đầu checkout, OTP success rate, payment attempt success.
- **Lagging indicator:** kết quả xuất hiện muộn, ví dụ booking hoàn tất, lợi nhuận ròng, retention 30 ngày.
- **Diagnostic metric:** chỉ số giúp giải thích vì sao biến động xảy ra, ví dụ conversion theo channel/device, funnel step và mix.
- **Guardrail:** chỉ số/ràng buộc cần bảo vệ dù primary tăng, ví dụ cancellation, fraud, refund, support complaints.

Một **số liệu rất dễ đo** không tự là KPI tốt. Số trang xem (page views) có thể tăng do lỗi refresh, bot traffic hoặc người dùng phải lặp thao tác; nếu mục tiêu là hoàn tất booking và chất lượng giao dịch, page views chỉ là ngữ cảnh.

### 1.3. Cây chỉ số theo cơ chế kinh doanh

~~~text
KẾT QUẢ KHÁCH HÀNG / KINH DOANH
  Qualified booking completion
      ├── Eligible sessions (quy mô nhu cầu)
      └── Session conversion rate (hiệu suất)
              ├── Tỷ trọng nguồn Organic/Paid
              ├── Tỷ lệ chuyển đổi từng nguồn
              ├── Checkout step success
              └── Payment attempt success

  Gross booking value (GBV)
      ├── Số booking hợp lệ
      └── AOV (giá trị mỗi booking)

  GUARDRAILS
      ├── Tỷ lệ hủy trong 7 ngày
      ├── Payment failure / fraud
      └── Chất lượng dịch vụ / hoàn tiền
~~~

Đây là **metric tree theo định nghĩa**, không phải causal graph. Việc thấy tỷ trọng Paid tăng đồng thời CR giảm chưa chứng minh Paid campaign gây giảm, và AOV tăng chưa chứng minh tăng giá niêm yết. Cây giúp **chọn nơi drill-down**, chưa xác nhận cơ chế nhân quả.

## 2. Bộ dữ liệu thực hành bốn tuần: đầy đủ, không trộn đơn vị

### 2.1. Kỳ thời gian và quy ước

Giả sử Product theo dõi bốn tuần **liền nhau** theo giờ Việt Nam (IANA timezone **Asia/Ho_Chi_Minh**, UTC+07):

| Kỳ | Khoảng ngày (gồm đầu và cuối) | Trạng thái giả định |
| --- | --- | --- |
| **W1** | 02–08/11/2026 | Hoàn chỉnh |
| **W2** | 09–15/11/2026 | Hoàn chỉnh |
| **W3** | 16–22/11/2026 | Hoàn chỉnh |
| **W4** | 23–29/11/2026 | Hoàn chỉnh |

**As-of giả định của dashboard: 08/12/2026, 09:00 (UTC+07).** W4 kết thúc ngày 29/11, nên các booking cuối W4 có đủ **7 ngày theo dõi đến hết 06/12**, cộng **ít nhất 24 giờ ingestion buffer** đến hết 07/12. Do đó W4 là **tuần gần nhất trong ví dụ đủ trưởng thành đồng thời cho CR và cancel7d**; W5 (30/11–06/12) tuy đã hết tuần lịch nhưng **cancel7d chưa đủ theo dõi**. Đây là **snapshot phiên bản báo cáo**, không phải lời cam kết dữ liệu sản phẩm thật có chất lượng hoàn hảo.

Trong truy vấn nên dùng khoảng **[start, next_week_start)** theo event timestamps và timezone kinh doanh để tránh trùng/thiếu sự kiện đúng nửa đêm. Tên W4 không có nghĩa “tuần này” mãi mãi: dashboard dùng snapshot cố định; khi dữ liệu được làm mới, kỳ hiển thị và baseline phải có version.

### 2.2. Metric contract bắt buộc

**Eligible session:** một phiên trải nghiệm đặt chỗ hợp lệ đã qua bot/test filtering và chính sách sessionization, có một session_id duy nhất.

**Converting session:** eligible session có ít nhất một **qualified completed booking** theo cửa sổ attribution được định nghĩa. **Trong fixture**, giả định **mỗi converting session chỉ tạo một qualified booking**, vì vậy bookings = converting sessions. Ngoài thực tế, một session có thể có nhiều đơn; khi đó **orders count khác converting session count** và không được trộn hai định nghĩa.

**Conversion rate (CR):**

\[
\mathrm{CR}_t
=\frac{\text{converting eligible sessions in week }t}
{\text{all eligible sessions in week }t}.
\]

**Gross booking value (GBV):** tổng giá trị booking hợp lệ trước khi trừ cancellations, refund, commissions/taxes/discounts trừ khi được metric contract loại trừ. Trong fixture, **GBV = số qualified booking × AOV**, đơn vị **VND**.

**Cancellation rate trong 7 ngày:** số qualified bookings của cohort đã bị hủy trong vòng 7 ngày sau booking, chia cho **qualified bookings của cùng cohort**.

\[
\mathrm{Cancel7d}_t
=\frac{\text{qualified bookings in week }t
\text{ canceled within 7 days}}
{\text{qualified bookings in week }t}.
\]

Chú ý **khác cửa sổ thời gian**: CR có grain **session start week**, booking attribution áp vào sessions theo quy tắc; cancellation rate có cohort **qualified booking date** và cần đủ 7 ngày follow-up. Fixture giả định hai population booking được reconcile nhờ một booking trên mỗi converting session cùng tuần. Không nên coi quan hệ đó đúng mặc định ngoài đời.

### 2.3. Dữ liệu tổng hợp

| Chỉ số | W1 | W2 | W3 | W4 |
| --- | ---: | ---: | ---: | ---: |
| Eligible sessions \(S\) | **10.000** | **12.000** | **11.000** | **13.000** |
| Converting sessions / qualified bookings \(B\) | **2.000** | **2.520** | **2.200** | **2.470** |
| Conversion rate \(B/S\) | **20,0%** | **21,0%** | **20,0%** | **19,0%** |
| AOV, VND/booking | **100.000** | **110.000** | **110.000** | **120.000** |
| GBV, triệu VND | **200,0** | **277,2** | **242,0** | **296,4** |
| Canceled bookings trong 7 ngày | **80** | **126** | **88** | **148** |
| Cancellation rate 7d | **4,00%** | **5,00%** | **4,00%** | **5,99%** |

Mọi hàng có số nguyên hoặc đơn vị tiền chính xác. CR và tỷ lệ hủy trong bảng được **làm tròn để hiển thị**, mọi phép tính/code dùng **tử số, mẫu số gốc**.

### 2.4. Kiểm tra số học cơ bản

\[
\mathrm{CR}_{W3}=\frac{2200}{11000}=0{,}20=20\%,
\qquad
\mathrm{CR}_{W4}=\frac{2470}{13000}=0{,}19=19\%.
\]

\[
\mathrm{GBV}_{W4}=2470\times120.000
=\boxed{296.400.000\text{ VND}},
\]

\[
\mathrm{Cancel7d}_{W4}=\frac{148}{2470}
\approx\boxed{5{,}9919\%}.
\]

W4 vừa có **booking count cao hơn W3** và **GBV cao hơn**, vừa có **CR thấp hơn** và **tỷ lệ hủy cao hơn**. Một dashboard chỉ có thẻ “Booking count +12,3%” có thể khiến người ra quyết định bỏ qua hiệu suất và chất lượng.

## 3. Chọn KPI bằng một ma trận quyết định

### 3.1. Chỉ số chính, bổ trợ và guardrail

| Vai trò | Metric | Câu hỏi hỗ trợ | Tần suất | Tại sao quan trọng? |
| --- | --- | --- | --- | --- |
| **Primary KPI** | Session-to-booking CR | Trong nhu cầu đủ điều kiện, tỷ lệ chuyển đổi là bao nhiêu? | Weekly | Phản ánh hiệu suất trải nghiệm đặt chỗ |
| **Volume context** | Eligible sessions | Có bao nhiêu cơ hội chuyển đổi? | Daily/weekly | Không nhầm biến động quy mô với hiệu suất |
| **Volume context** | Qualified bookings | Đã có bao nhiêu booking thực? | Weekly | Gắn với vận hành và cung/cầu |
| **Economic outcome** | GBV | Giá trị booking gross thay đổi thế nào? | Weekly | Không đánh đồng CR và giá trị giao dịch |
| **Diagnostic** | CR theo channel/device | Nhóm nào gắn với thay đổi? | Khi CR lệch | Định vị giả thuyết, không tự là causal effect |
| **Leading indicator** | Checkout/payment success | Rơi rụng ở bước nào? | Daily | Nhìn tín hiệu sớm có thể kiểm tra |
| **Guardrail** | Cancel7d rate | Booking có bị hủy tăng không? | Chỉ khi cohort mature | Ngăn tối ưu booking ảo/kém chất lượng |
| **Guardrail bổ sung** | Fraud/refund/complaints | Có làm hại khách/chi phí không? | Theo mức độ rủi ro | Bảo vệ chất lượng và an toàn |

Không nhất thiết mọi chỉ số đều là một thẻ nổi bật. Nên dành **một thẻ chính cho KPI phục vụ quyết định**, vài chỉ số giải thích và một cụm guardrail dễ nhìn. Các chỉ số khác nằm ở drill-down hoặc trang chuyên sâu.

### 3.2. Năm phép thử khi chọn KPI

1. **Relevance:** KPI có thay đổi khi mục tiêu kinh doanh thật sự cải thiện không? Một product có thể tăng sessions bằng cách bắt khách retry lỗi nhiều lần.
2. **Controllability:** Đội nhận KPI có thể ảnh hưởng kết quả qua công việc hợp pháp và đúng thẩm quyền không?
3. **Measurability:** Định nghĩa có thể truy ngược tới dữ liệu gốc và kiểm tra được numerator/denominator không?
4. **Robustness:** KPI có dễ bị gaming bằng thay đổi eligibility, loại traffic khó hoặc rút ngắn cửa sổ đo không?
5. **Balance:** Đã có metric bảo vệ chất lượng, chi phí, tác động dài hạn và trải nghiệm khách chưa?

**Ví dụ:** Nếu chỉ tối ưu CR, đội có thể loại Paid New traffic có conversion thấp khỏi denominator. CR aggregate sẽ tăng **cơ học** dù qualified bookings và khách mới giảm. Vì vậy phải đi kèm eligible sessions, bookings, contribution economics và chất lượng.

### 3.3. KPI dictionary thay vì đặt tên mơ hồ

Tên “conversion” có thể ám chỉ:

- Session → booking **theo unique converting sessions**.
- User signup → first booking **trong 7 ngày**.
- Listing views → booking clicks.
- Booking attempts → paid orders.
- Booking started → booking completed.

Những tỷ lệ này không cùng numerator/denominator, không được dùng chung target hoặc baseline. **Tên KPI cần chứa đối tượng và sự kiện**, ví dụ **Eligible session → qualified booking CR (7-day cancellation guardrail)**; còn tên ngắn “Conversion rate” trên card có thể dẫn tới metric definition chi tiết.

### 3.4. Dữ liệu tốt nhưng KPI sai vẫn gây quyết định sai

Một dashboard có query chính xác, refresh nhanh và đồ thị đẹp vẫn có thể khiến người ra quyết định sai nếu:

- Chỉ số quá xa mục tiêu: views tăng nhưng bookings không tăng.
- Đơn vị không rõ: “19” là 19%, 19 pp hay 19 bookings?
- Không có context: CR 19% có tốt không nếu không thấy baseline 20%, target22%?
- Không có denominator: rate 60% với 5 sessions được đặt ngang rate19% với 13.000 sessions.
- Bỏ qua guardrail: bookings tăng nhưng cancellation/fraud tăng nhanh hơn.

Dashboard cần trả lời **“Đã xảy ra gì? So với đâu? Có đáng lo? Quyết định tiếp là gì?”**, không chỉ “số là bao nhiêu?”.

## 4. Baseline là gì và tại sao không được tự thay đổi?

### 4.1. Baseline không đồng nghĩa target

- **Baseline**: mức tham chiếu mô tả, dự kiến hoặc đối chứng để đánh giá điều đã thay đổi.
- **Target**: mức muốn đạt theo quyết định kinh doanh, capacity, kỳ hạn và điều kiện được phê duyệt.
- **Forecast/expected**: dự đoán từ mô hình có uncertainty và assumptions.
- **Benchmark**: mức của thị trường/peer/best practice nếu định nghĩa và scope so sánh được; có thể không phải baseline hợp lệ cho doanh nghiệp mình.
- **Control/counterfactual**: kết quả sẽ xảy ra nếu không can thiệp trong cùng điều kiện — thường không quan sát trực tiếp và không thay thế được bằng “tuần trước” nếu điều kiện thay đổi.

Một KPI có thể **tăng so với baseline** nhưng **chưa đạt target**; hoặc **đạt target** song giảm so với cùng kỳ năm trước. Vì thế cần **hai hoặc ba đường tham chiếu với tên khác nhau**, không một cột “delta” vô nghĩa.

### 4.2. Những lựa chọn baseline

| Loại baseline | Cách lấy | Phù hợp khi | Rủi ro/cạm bẫy |
| --- | --- | --- | --- |
| **Previous complete period** | W4 vs W3 | Review ngắn hạn, phát hiện thay đổi gần nhất | Nhạy với nhiễu tuần, lễ, campaign |
| **Trailing historical weighted** | W4 vs aggregate W1–W3 | Có nhiều tuần chuẩn, muốn giảm nhiễu một tuần | Phải exclude W4; weighting đúng mẫu số; vài tuần có thể chưa đủ mùa vụ |
| **Matched weekday/calendar** | So cùng thứ/cùng loại ngày | Rõ day-of-week effects | Holiday/sự kiện không tương đồng |
| **Year-over-year comparable** | So cùng tuần năm trước với lịch đã chuẩn hóa | Mùa vụ theo năm mạnh | Product/taxonomy/pricing đã thay đổi |
| **Pre-intervention baseline** | Trước release/campaign | Điều tra một thay đổi rõ thời điểm | Concurrent shocks, regression to mean |
| **Segment-adjusted baseline** | Giữ cơ cấu traffic theo quy tắc được nêu | Mix đổi lớn, muốn tách within performance | Là một **counterfactual mô tả**, không xác định causal effect |
| **Forecasted expected range** | Dự báo với trend/seasonality/exposure | Alert có mùa vụ và historical data đủ | Model error/drift, interval calibration |
| **Randomized control** | Kết quả control trong thí nghiệm | Đánh giá can thiệp có randomization hợp lệ | Interference, attrition, mismatched randomization unit |
| **Business target** | 22% CR theo kế hoạch | Xem mức độ hoàn thành cam kết | **Target không phải baseline lịch sử**; không tự suy rằng không đạt là anomaly |

Một dashboard cần ghi rõ **reference label** như “vs W3”, “vs weighted W1–W3”, “vs goal 22%”, hoặc “vs modeled expectation”. **Không đổi định nghĩa baseline vì một cách cho delta đẹp hơn.**

## 5. Ví dụ ba mốc so sánh của cùng CR W4

### 5.1. So với tuần liền trước W3

\[
r_{W3}=\frac{2200}{11000}=20\%,
\quad
r_{W4}=\frac{2470}{13000}=19\%.
\]

Chênh tuyệt đối:

\[
\Delta_{\mathrm{WoW}}=19\%-20\%
=\boxed{-1{,}0\text{ pp}}.
\]

Thay đổi tương đối:

\[
\frac{0{,}19-0{,}20}{0{,}20}
=\boxed{-5{,}0\%}.
\]

**Nên hiển thị:** “CR 19,0% | −1,0 pp so W3 (−5,0% tương đối)” — chỉ khi cần cả hai cách biểu diễn, không xếp số âm −5 bên cạnh label pp.

### 5.2. So với baseline ba tuần W1–W3: ratio-of-sums

Khi đánh giá một tỷ lệ trong nhiều kỳ, baseline weighted theo exposure:

\[
r_{\mathrm{base},3W}
=\frac{\sum_{t=W1}^{W3}B_t}{\sum_{t=W1}^{W3}S_t}
=\frac{2000+2520+2200}{10000+12000+11000}.
\]

\[
r_{\mathrm{base},3W}
=\frac{6720}{33000}
=\boxed{0{,}20363636\ldots=20{,}3636\%}.
\]

So W4:

\[
19\%-20{,}3636\%
=\boxed{-1{,}3636\text{ pp}}.
\]

Relative change so baseline:

\[
\frac{0{,}19-6720/33000}{6720/33000}
\approx\boxed{-6{,}70\%}.
\]

**Đây là baseline ba tuần weighted**, không phải target và không phải kỳ tương đương mùa vụ đã được kiểm chứng.

### 5.3. Vì sao mean(20%,21%,20%) không đúng bằng baseline weighted?

Trung bình không trọng số:

\[
\frac{20\%+21\%+20\%}{3}
=\boxed{20{,}3333\%}.
\]

Nó khác **20,3636%** vì W2 có nhiều sessions (12.000) và rate cao (21%), nên đóng góp lớn hơn. Nếu muốn ước lượng khả năng chuyển đổi của **một eligible session được chọn ngẫu nhiên từ cả ba tuần**, dùng **6720/33000**. Nếu câu hỏi thật sự là “trung bình rate của mỗi tuần, mỗi tuần trọng số bằng nhau”, 20,3333% là một **estimand khác**, phải gọi đúng tên.

**Không đánh đồng việc dùng weighted với ‘cách duy nhất đúng cho mọi câu hỏi’**. Chọn phép tính theo population và estimand được quyết định trước.

### 5.4. So với mục tiêu kế hoạch 22%

Giả định Product/Growth đã phê duyệt target:

\[
r_{\mathrm{goal}}=22\%.
\]

Target gap:

\[
\mathrm{Gap}_{\mathrm{goal}}
=r_{W4}-r_{\mathrm{goal}}
=19\%-22\%
=\boxed{-3{,}0\text{ pp}}.
\]

Target attainment nếu muốn báo *tỷ lệ hoàn thành mục tiêu* theo phép chia đơn giản:

\[
\frac{19\%}{22\%}
\approx\boxed{86{,}36\%}.
\]

Chỉ số attainment **không phải** bằng chứng nhóm đã làm đúng 86,36% công việc; với metric có baseline khác 0 và nonlinear business value, tỉ số attainment dễ gây hiểu lầm. Nên ưu tiên **actual/goal và gap pp**.

Nếu giữ \(S_{W4}=13.000\) sessions và mỗi converting session tạo một booking:

\[
\mathrm{TargetBookings}
=13.000\times0{,}22
=\boxed{2.860}.
\]

\[
\mathrm{ShortfallAtSameVolume}
=2.860-2.470
=\boxed{390\text{ conversions}}.
\]

390 là **gap cơ học tại cùng denominator** nếu rate đạt 22%, **không phải 390 bookings chắc chắn sẽ tạo ra bằng một thay đổi sản phẩm**. Không được lấy 390 nhân AOV để tuyên bố doanh thu incrementally tạo ra đã được xác định nhân quả.

### 5.5. Một thẻ KPI, ba câu hỏi khác nhau

| So sánh | Reference | W4 actual | Delta đúng | Người đọc hiểu |
| --- | ---: | ---: | ---: | --- |
| **Tuần gần nhất** | **W3 =20,0%** | 19,0% | **−1,0 pp** | Hiệu suất thấp hơn tuần trước |
| **Baseline 3 tuần weighted** | **20,3636%** | 19,0% | **−1,3636 pp** | Thấp hơn mức tổng hợp lịch sử gần |
| **Mục tiêu kế hoạch** | **22,0%** | 19,0% | **−3,0 pp** | Chưa đạt target, thiếu 390 conversion ở S=13.000 |

Nếu card chỉ ghi “−3% vs benchmark” mà không có baseline, target, đơn vị pp, người đọc không thể biết con số thuộc dòng nào.

## 6. Số booking tăng, CR giảm: đặt KPI cùng chỉ số bối cảnh

### 6.1. Bốn kiểu biến động không được đánh đồng

Giữa W3 và W4:

| Metric | W3 | W4 | Delta tuyệt đối | Delta tương đối |
| --- | ---: | ---: | ---: | ---: |
| Eligible sessions | 11.000 | 13.000 | **+2.000** | **+18,18%** |
| Qualified bookings | 2.200 | 2.470 | **+270** | **+12,27%** |
| Session-to-booking CR | 20,0% | 19,0% | **−1,0 pp** | **−5,00%** |
| AOV | 110.000 VND | 120.000 VND | **+10.000 VND/booking** | **+9,09%** |
| GBV | 242,0 triệu VND | 296,4 triệu VND | **+54,4 triệu VND** | **+22,48%** |
| Cancel7d rate | 4,00% | 5,99% | **+1,99 pp** | **≈+49,80%** |

**Chú ý:** Cancellation tăng từ 4,00% lên \(148/2470\approx5,9919\%\), mức tăng tương đối \(\approx49,80\%\), trong khi chênh tuyệt đối xấp xỉ +1,99 **điểm phần trăm**. Trên dashboard chất lượng nên ưu tiên pp để người đọc không nhầm thành gần “50 điểm phần trăm”.

### 6.2. Phân rã thay đổi booking count theo volume và hiệu suất

Với \(B_t=S_t\,r_t\), thay đổi có thể viết **chính xác** theo thứ tự “volume trước, rate sau”:

\[
\begin{aligned}
B_1-B_0
&=(S_1-S_0)\,r_0\\
&\quad+S_1(r_1-r_0).
\end{aligned}
\]

Ở W3→W4:

\[
\mathrm{VolumeEffect}
=(13.000-11.000)\times20\%
=\boxed{+400\text{ bookings}},
\]

\[
\mathrm{RateEffect}
=13.000\times(19\%-20\%)
=\boxed{-130\text{ bookings}},
\]

\[
\boxed{+400-130=+270}.
\]

Đây là decomposition theo một **quy ước cập nhật**. Nếu đổi thứ tự (“rate trước, volume sau”), phần rate là \(11.000(-0{,}01)=-110\) và volume \(2.000(0{,}19)=+380\), vẫn tổng **+270**. Không lấy +400 của quy ước thứ nhất rồi cộng −110 của quy ước thứ hai.

**Ý nghĩa:** Booking count tăng do tăng quy mô phiên, **đồng thời tỷ lệ chuyển đổi giảm**. Việc volume tăng chưa xác định liệu campaigns tạo ra *incremental demand* tốt hay bot/repeated attempts; cần kiểm tra nguồn và chất lượng khách.

### 6.3. GBV = booking count × AOV

\[
\mathrm{GBV}_t=B_t\times\mathrm{AOV}_t.
\]

Trong fixture, thay đổi GBV cũng phân rã được:

\[
\Delta\mathrm{GBV}
=(B_1-B_0)\,\mathrm{AOV}_0
+B_1(\mathrm{AOV}_1-\mathrm{AOV}_0).
\]

Thành phần số booking:

\[
270\times110.000
=\boxed{29{,}7\text{ triệu VND}}.
\]

Thành phần AOV:

\[
2.470\times10.000
=\boxed{24{,}7\text{ triệu VND}}.
\]

Tổng:

\[
\boxed{29{,}7+24{,}7=54{,}4\text{ triệu VND}}.
\]

**Không gọi AOV component là hiệu quả tăng giá thuần túy.** AOV có thể đổi do mix sản phẩm, loại booking, discounts, duration, market, taxes hoặc pricing. Hơn nữa **GBV gross không phải revenue recognized hay contribution profit**, đặc biệt khi cancellation rate đang tăng.

### 6.4. Nếu KPI tăng nhưng guardrail vi phạm?

W4 có CR=19% so target≥22% và cancel rate≈5,99% so cap≤5%. Không nên nói “tăng trưởng tốt” chỉ vì bookings +12,27% và GBV +22,48%.

Một decision rule cân bằng:

1. Kiểm tra **primary**: CR có đạt target/đi đúng hướng không?
2. Xem **volume**: eligible sessions và bookings thay đổi vì tăng nhu cầu hay thay eligibility?
3. Xem **economic metric**: GBV và unit economics.
4. Kiểm tra **guardrails**: cancellation 7d, payment/fraud/refund, data maturity.
5. Chỉ kết luận hành động sau khi kiểm tra **segments và quality**.

**Không buộc mọi KPI phải tăng đồng thời mới được hành động.** Có thể ưu tiên giảm hủy trước khi tăng CR; chính sách kinh doanh cần chỉ rõ trade-off và các ngưỡng không đánh đổi.

## 7. Baseline chung có thể che thay đổi cơ cấu channel

### 7.1. Dữ liệu phân nhóm W3 và W4

Hai channel **Organic** và **Paid** được giả định phân hoạch mọi eligible session ở hai tuần. Đây là cùng dữ liệu W3/W4 trong bảng chính, không thêm sessions:

| Kỳ | Channel | Eligible sessions | Qualified bookings | CR |
| --- | --- | ---: | ---: | ---: |
| **W3** | Organic | **7.000** | **1.540** | **22,0%** |
| **W3** | Paid | **4.000** | **660** | **16,5%** |
| **W3 TOTAL** | — | **11.000** | **2.200** | **20,0%** |
| **W4** | Organic | **6.500** | **1.430** | **22,0%** |
| **W4** | Paid | **6.500** | **1.040** | **16,0%** |
| **W4 TOTAL** | — | **13.000** | **2.470** | **19,0%** |

Organic CR không đổi **22%→22%**; Paid giảm **16,5%→16,0%** (−0,5 pp). Tỷ trọng Paid trong eligible sessions tăng:

\[
w_{\mathrm{Paid,W3}}=\frac{4000}{11000}
\approx\boxed{36{,}36\%},
\]

\[
w_{\mathrm{Paid,W4}}=\frac{6500}{13000}
=\boxed{50\%}.
\]

Vì Paid có CR thấp hơn Organic, tỷ trọng tăng kéo CR aggregate xuống, **ngay cả khi Organic không giảm**. Đây là sự thay đổi **composition/mix** quan trọng; không thể đọc CR tổng mà bỏ qua mẫu số theo nhóm.

### 7.2. Phân rã chính xác: thay mix trước, rate sau

Đặt \(w_{t,g}=S_{t,g}/S_t\), \(r_{t,g}=B_{t,g}/S_{t,g}\). Khi đó:

\[
r_t=\sum_g w_{t,g}\,r_{t,g}.
\]

Thay đổi:

\[
\begin{aligned}
\Delta r
&=\underbrace{\sum_g(w_{1,g}-w_{0,g})\,r_{0,g}}
_{\text{Mix effect tại rates W3}}\\
&\quad+\underbrace{\sum_gw_{1,g}(r_{1,g}-r_{0,g})}
_{\text{Within-rate effect tại shares W4}}.
\end{aligned}
\]

Với Organic/Paid:

\[
\Delta w_{\mathrm{Organic}}
=\frac12-\frac7{11}
=-\frac3{22},
\quad
\Delta w_{\mathrm{Paid}}
=\frac12-\frac4{11}
=+\frac3{22}.
\]

\[
\mathrm{Mix}
=-\frac3{22}(0{,}22)
+\frac3{22}(0{,}165)
=\boxed{-0{,}0075=-0{,}75\text{ pp}}.
\]

\[
\mathrm{Within}
=0{,}5(0{,}22-0{,}22)
+0{,}5(0{,}16-0{,}165)
=\boxed{-0{,}0025=-0{,}25\text{ pp}}.
\]

\[
\boxed{-0{,}75\text{ pp}-0{,}25\text{ pp}
=-1{,}00\text{ pp}}.
\]

Như vậy **75% độ giảm CR aggregate** theo phép phân rã và convention này đến từ **dịch chuyển tỷ trọng vào Paid có rate thấp hơn**, còn **25%** là thay đổi rates từng nhóm (ở đây Paid −0,5 pp). “75%” là **share của biến động số học được chọn**, **không phải 75% nguyên nhân nhân quả đã xác định**.

### 7.3. Booking contributions theo nhóm kể câu chuyện khác

| Channel | Bookings W3 | Bookings W4 | Chênh booking |
| --- | ---: | ---: | ---: |
| Organic | 1.540 | 1.430 | **−110** |
| Paid | 660 | 1.040 | **+380** |
| **TỔNG** | **2.200** | **2.470** | **+270** |

**Paid có +380 bookings** nhưng Paid mix gia tăng có thể làm aggregate CR thấp hơn. Hai điều này không mâu thuẫn: **count contribution** và **rate/mix contribution** là hai cách trả lời **hai câu hỏi khác nhau**. Không gắn nhãn “Paid tốt” hoặc “Paid xấu” chỉ từ một trong hai bảng.

### 7.4. Phân bổ mix có tâm hóa theo CR W3

Nếu muốn hiển thị mỗi nhóm đang **cao hay thấp so aggregate W3=20%**, có thể dùng:

\[
\mathrm{CenteredMix}_g
=(w_{1,g}-w_{0,g})(r_{0,g}-0{,}20).
\]

| Channel | \(\Delta w\) | \(r_{W3,g}-20\%\) | Mix centered contribution |
| --- | ---: | ---: | ---: |
| Organic | −13,636 pp | +2 pp | **−0,273 pp** |
| Paid | +13,636 pp | −3,5 pp | **−0,477 pp** |
| **Tổng** | 0 | — | **−0,750 pp** |

Vì \(\sum_g\Delta w_g=0\), center bằng một reference chung **không đổi tổng mix**. Nhưng kết quả theo nhóm phụ thuộc reference; đây là **phương pháp trình bày số học**, không phải ước lượng tác động của chính sách Paid.

### 7.5. Cẩn thận khi drill xuống sâu hơn

Nếu tách Paid thành **New/Returning**, các phần trước gọi là “within Paid” có thể chuyển sang “mix giữa New/Returning”. Vì vậy:

- Xác định **granularity** và grouping rules.
- Báo số group sessions và qualified bookings.
- Khi drill down, mỗi cấp có reconciliation riêng.
- **Không cộng contribution cấp channel với contribution cấp channel×user_type**, vì như vậy double count cùng biến động.
- Tránh tìm hàng trăm slices rồi chọn delta thấp nhất để kết luận do may rủi.

Một phân khúc có 1/1 booking =100% không nên xếp ưu tiên hơn 2.470/13.000 nếu không thấy n và uncertainty.

## 8. Thiết lập mục tiêu: từ ambition thành một hợp đồng đo lường

### 8.1. Target không tự xuất hiện từ biểu đồ

Một target tốt trả lời:

1. **Mục tiêu kinh doanh:** Tăng số booking thành công có giá trị, không hạ chất lượng.
2. **Metric:** Session-to-qualified-booking CR với định nghĩa cố định.
3. **Cấp áp dụng:** Toàn bộ eligible sessions, cùng scope của dashboard.
4. **Horizon:** Ví dụ mục tiêu 22% cho các tuần đủ trưởng thành trong giai đoạn kế hoạch.
5. **Quyền phê duyệt:** Product/Growth cùng Finance và Operations nếu có trade-off chi phí/chất lượng.
6. **Độ khả thi:** Historical trend, capacity, forecast, chi phí thay đổi checkout và traffic mix.
7. **Guardrails:** Cancel7d ≤5% và không tăng lỗi thanh toán/fraud.
8. **Quy tắc đánh giá:** Dùng **tử số/mẫu số gốc**, so đúng kỳ, ghi lý do target revisions.

Target 22% của bài là **một giả định kế hoạch được đưa ra trước khi đọc kết quả W4**. Nó không được suy từ mẫu ngẫu nhiên, không phải industry benchmark và không có bảo đảm phù hợp ngân sách. Để triển khai thật, phải xác minh khả năng tác động, cost curve và tác động lên khách hàng.

### 8.2. Threshold/target cần chỉ rõ hướng

| Metric | Hướng mong muốn | Target ví dụ | Trạng thái W4 |
| --- | --- | --- | --- |
| **Conversion rate** | Cao hơn nếu giữ chất lượng | **≥22,0%** | **19,0%**, thiếu 3,0 pp |
| **Cancel7d rate** | Thấp hơn | **≤5,0%** | **≈5,99%**, vượt ≈0,99 pp |
| **Eligible sessions** | Bối cảnh, không tối đa hóa vô điều kiện | **Không có target trong fixture** | 13.000 |
| **Qualified bookings** | Tăng cùng chất lượng | Không có target riêng; 2.860 là count implied bởi CR goal ở S=13.000 | 2.470 |
| **GBV** | Tăng cùng unit economics | **Không có target trong fixture** | 296,4 triệu VND |

Không lấy target “≥22% CR” rồi tự tạo target “GBV≥343,2 triệu” chỉ vì 2.860×AOV120.000. AOV có thể đổi với mix của 390 bookings tăng thêm và cancellations/refunds; 343,2 triệu chỉ là **mechanical scenario** nếu cả AOV và denominator giữ nguyên.

### 8.3. Khoảng cách có thể biến thành backlog, nhưng không thành lời hứa

Với target 22% và W4 sessions 13.000:

\[
\mathrm{ConversionsAtTarget}=2.860,\quad
\mathrm{Gap}=2.860-2.470=390.
\]

Có thể viết:

> “Cần tìm cách cải thiện conversion, **tương đương** 390 converting sessions ở quy mô W4 **nếu** lượng traffic, mix và eligibility giữ nguyên.”

**Không viết:** “Sửa checkout sẽ mang lại chắc chắn 390 bookings.”

Nếu ở tương lai S=15.000, 22% tương ứng **3.300 converting sessions**, không phải 2.860. Để theo dõi gap thời gian, nên báo **rate gap pp** bên cạnh **count-equivalent gap ở denominator hiện tại** và ghi quy tắc làm tròn.

### 8.4. Cancellation guardrail có ngưỡng count khác CR

W4 có \(B=2.470\), \(C=148\) bookings hủy trong 7 ngày:

\[
\mathrm{Cancel7d}_{W4}
=\frac{148}{2470}
\approx5{,}9919\%.
\]

Cap 5% ở **cùng số bookings W4** cho phép tối đa:

\[
\left\lfloor2470\times0{,}05\right\rfloor
=\boxed{123\text{ cancellations}}.
\]

Tại chính denominator W4, giảm từ 148 xuống ≤123 nghĩa là **ít nhất 25 bookings không bị hủy** so với quan sát. Đây là khoảng cách **số học để đạt guardrail**, không phải ước lượng tác động của một tính năng hỗ trợ khách.

Không đổi denominator cancel7d thành sessions. Cũng không hiển thị tỷ lệ hủy W5 đang thiếu dữ liệu như 0% hoặc “tốt” chỉ vì vài booking mới chưa đủ 7 ngày để bị hủy.

### 8.5. Target vs alert threshold vs control limit

Ba loại đường tham chiếu khác nhau:

- **Goal/commit:** CR mục tiêu 22% do bên kinh doanh đặt.
- **Alert threshold:** ví dụ CR thấp hơn baseline W3 ≥1 pp **và** n đủ lớn → yêu cầu điều tra.
- **Statistical control/prediction limit:** khoảng kỳ vọng từ mô hình lịch sử đã kiểm định, có uncertainty và seasonality.

CR thấp hơn goal **không đồng nghĩa bất thường thống kê**: doanh nghiệp có thể đặt một stretch goal chưa từng đạt. Ngược lại CR 21,5% có thể **trên baseline**, **dưới goal22%** nhưng không trigger cảnh báo nếu nằm trong vùng dao động dự kiến.

Không lấy ±2 standard deviations cho một đường kontrol tùy ý nếu dữ liệu có weekly seasonality, nonstationarity, nhiều sessions trên một user hoặc repeated peeking; cần mô hình/threshold đúng data process.

### 8.6. Target version và target thay đổi giữa năm

Nếu Product thay target từ 20% lên 22%:

| Thông tin | Quy tắc quản trị |
| --- | --- |
| **target_version** | V1=20%, V2=22% |
| **effective_from** | Ngày bắt đầu áp dụng target mới |
| **approval** | Người phê duyệt và lý do |
| **applicable_scope** | Market/channel/product/metric definition |
| **historical display** | Có thể hiển thị target cũ theo effective date |
| **restatement** | Không tự hồi tố như thể team đã được giao mục tiêu mới từ trước |

Một dashboard không có version thường vẽ đường mục tiêu 22% xuyên cả những tháng target thực là 20%, tạo ấn tượng sai rằng mọi tháng trước đều “không đạt kế hoạch”.

## 9. Quy tắc chọn mốc thời gian để so sánh công bằng

### 9.1. Chỉ so những kỳ thật sự cùng trạng thái

Một dashboard có thể hiển thị:

- **Live today-to-date:** số tạm tính, còn thiếu giờ trong ngày và delayed events.
- **Last complete calendar week:** đủ ngày lịch nhưng có thể chưa mature outcome.
- **Last matured week:** đủ ngày, đủ conversion/cancellation window, watermark.
- **Last frozen reporting week:** đã QA và ký kết snapshot, có version.

Trong fixture, **W4 là last matured week cho gói chỉ số CR+Cancel7d tại snapshot 08/12/2026 09:00**. W5 đã kết thúc lịch 06/12 nhưng chưa thể có cancel7d đầy đủ cho bookings đến 06/12. **Không trộn CR của W5 với cancel7d của W4 trong một hàng “Latest week” mà không gắn nhãn từng kỳ riêng.**

### 9.2. Tránh so partial với full week

Ví dụ độc lập: thứ Tư mới có 4.000 sessions, 840 bookings (**21%**) từ thứ Hai đến sáng thứ Tư, trong khi tuần trước full7 ngày có 11.000 sessions, 2.200 bookings (**20%**). Dù rate 21% cao hơn 20%, số bookings 840 vs 2.200 **không đủ kết luận volume tuần đang giảm** vì thiếu nhiều ngày.

Để so công bằng, có thể:

- So **Mon–Wed cùng giờ** của hai tuần, cùng filters.
- Dùng **weekday-aligned expected** và exposure model có kiểm định.
- Đợi hoàn chỉnh/mature rồi mới kết luận tuần.

Không “scale bookings ×7/3” một cách mặc định nếu lưu lượng không đều theo ngày và giờ, campaign có thể chỉ chạy cuối tuần.

### 9.3. Rolling baseline loại kỳ đang kiểm tra

Baseline “W1–W3” để so W4 **không bao gồm W4**. Nếu dùng W1–W4 làm baseline, dữ liệu kỳ đang phát hiện đã tràn vào chính tham chiếu, kéo khoảng cách về 0:

\[
\frac{2000+2520+2200+2470}{10000+12000+11000+13000}
=\frac{9190}{46000}
\approx19{,}9783\%.
\]

So W4=19% với baseline **bao gồm W4** cho chênh khoảng −0,9783 pp, **khác** baseline trailing W1–W3 (−1,3636 pp). Không nên chọn baseline tùy cách làm chênh nhỏ hơn. Có thể dùng rolling window như một **trend** trên dashboard, nhưng dùng nó làm comparator phải công bố inclusion/exclusion policy.

### 9.4. Seasonality và matched comparisons

Weekly CR có thể khác vì:

- Thứ trong tuần, kỳ nghỉ, thời tiết.
- Marketing campaigns và ngân sách.
- Product releases, pricing, supply availability.
- Khách mới/quay lại, Organic/Paid traffic mix.
- Quy định mới, khu vực, thiết bị, độ trưởng thành của ứng dụng.

Một “same week last year” cũng không tự hợp lệ nếu product đã thay đổi booking flow, taxonomy hoặc eligibility. Khi không có comparable period, nên ghi **“Không đủ baseline lịch sử tương đương”** và dùng **forecast/adjusted comparator** sau khi kiểm chứng assumptions, thay vì bịa số.

### 9.5. Baseline cho từng segment, không áp target tổng tùy tiện

Ở W4:

- Organic CR=22%, bằng **target aggregate22%**.
- Paid CR=16%, thấp hơn target aggregate22%.

Điều đó **không tự** nghĩa Paid team thất bại: aggregate target có thể gắn với **channel mix dự kiến** và sự khác biệt khách hàng đầu vào. Một target hợp lý theo segment cần cân nhắc support, profitability, user cohorts và điều kiện actionability.

Nếu buộc Paid đạt22% trong khi Organic giữ22% thì aggregate cũng22%, nhưng chi phí để làm Paid từ16→22% có thể bất khả thi; phương án khác có thể là thay mix, traffic quality hoặc nâng flow. **Tránh dùng cùng target không xét đầu vào làm thước phán xét con người/đội ngũ.**

## 10. Thiết kế dashboard cho một quyết định thực

### 10.1. Nguyên tắc từ trên xuống

Người sử dụng thường quét dashboard theo thứ tự:

1. **Trạng thái:** Primary KPI có đạt target và thay đổi so baseline không?
2. **Quy mô:** Bao nhiêu sessions, bookings và GBV?
3. **Chất lượng:** Guardrails có bị vượt không? Dữ liệu có đủ chín và đầy đủ không?
4. **Diễn biến:** Thay đổi đột ngột hay xu hướng, có mùa vụ không?
5. **Định vị:** Nhóm nào làm metric thay đổi và denominator của nhóm đó lớn bao nhiêu?
6. **Hành động:** Giả thuyết nào cần kiểm tra, ai chịu trách nhiệm, khi nào review?

Một dashboard chỉ có một dãy KPI cards thường chỉ trả lời **bước 1–2**. Cần ít nhất một trend view, một panel breakdown và một phần hành động/nguồn để người đọc không phải nhắn riêng cho analyst hỏi “thế giờ làm gì?”.

### 10.2. Wireframe dạng chữ cho báo cáo W4

~~~text
BOOKING HEALTH / 08-12-2026 09:00 UTC+07 / W4: 23-29 Nov
Scope: eligible sessions • Source: snapshot v1 • Maturity: PASS
Filters: Market=All | Channel=All | Device=All | Weeks=W1..W4

┌────────────────────────────────────────────────────────────┐
│ PRIMARY: Session → booking CR   19.0%                       │
│ −1.0 pp vs W3   |   −1.36 pp vs weighted W1–W3              │
│ Goal ≥22.0%: gap −3.0 pp (=390 conversions at S=13,000)     │
├──────────────┬──────────────┬──────────────┬────────────────┤
│ Sessions     │ Bookings     │ GBV          │ Cancel 7d      │
│ 13,000       │ 2,470        │ VND 296.4m   │ 5.99% >5% cap  │
│ +18.18% WoW  │ +12.27% WoW  │ +22.48% WoW  │ +1.99 pp WoW   │
├─────────────────────────────┬──────────────────────────────┤
│ Trend CR W1–W4              │ Target and guardrail details  │
│ Actual: 20,21,20,19 (%)     │ Target: 22% CR                │
│ Historical baseline         │ Cancel cap: 5%               │
│ Goal line 22%               │ Data maturity: W4 complete   │
├─────────────────────────────┴──────────────────────────────┤
│ Breakdown W3 → W4: Channel                                   │
│ Organic 22% →22% | Paid 16.5% →16% | Paid share 36.4%→50%   │
│ Mix −0.75 pp | Within −0.25 pp = Total −1.00 pp             │
├────────────────────────────────────────────────────────────┤
│ NEXT ACTION: Check traffic mix, tracking, paid quality      │
│ Owner: Growth + Data Eng | Evidence needed | Review date   │
└────────────────────────────────────────────────────────────┘
~~~

**Lưu ý:** Wireframe là **gợi ý cấu trúc**, không phải một dashboard production đã kết nối dữ liệu. Nên dùng thẻ/tên viết đủ nghĩa, bố cục phù hợp màn hình nhỏ và responsive, không nhồi nhiều chart trang trí.

### 10.3. Nội dung tốt cho KPI card

Một card CR đầy đủ có thể viết:

| Thuộc tính trên card | Giá trị |
| --- | --- |
| **Tên ngắn** | Session → qualified booking CR |
| **Actual** | **19,0%** |
| **Mốc chính** | **W4: 23–29/11/2026** |
| **vs previous matured week** | **−1,0 pp so W3** |
| **vs historical baseline** | **−1,36 pp so weighted W1–W3** |
| **Target** | **≥22,0%; gap −3,0 pp** |
| **Denominator** | **13.000 eligible sessions** |
| **Numerator** | **2.470 converting sessions** |
| **Data timestamp** | **As-of 08/12/2026 09:00 UTC+07** |
| **Definition/source** | Có link tới KPI contract và version |

Không nhất thiết hiển thị toàn bộ metadata trên card nhỏ: có thể cho **actual, main delta, target** trên mặt trước và denominator, definitions, freshness trong popover/chi tiết. Nhưng metadata phải **truy cập được**, không bị mất.

### 10.4. Tên và định dạng tự nói được đơn vị

- **19,0%** chứ không chỉ “19”.
- **−1,0 pp so W3** chứ không “−1,0%”.
- **2.470 bookings** hoặc **2.470 converting sessions**, đúng metric contract.
- **296,4 triệu VND GBV** chứ không gắn nhãn “revenue” hoặc trộn USD/VND.
- **08/12/2026 09:00 UTC+07** chứ không “updated recently”.

Sử dụng dấu phẩy/dấu chấm nhất quán theo ngôn ngữ hiển thị. Mã Python/R có thể dùng dấu thập phân chấm, nhưng dashboard tiếng Việt nên hiển thị **19,0%** và **13.000**, không làm người đọc nhầm “13.000” là 13 phẩy 000 trong ngữ cảnh code.

## 11. Chọn loại biểu đồ và đường tham chiếu

### 11.1. Trend chart của CR

Dùng **line chart theo tuần** cho W1–W4:

- X-axis: tuần theo thứ tự thời gian.
- Y-axis: conversion rate (%), ghi đơn vị.
- Line actual: [20%,21%,20%,19%].
- Horizontal goal line: 22%, nhãn “Mục tiêu kế hoạch”.
- Baseline trailing3 dùng **một điểm/label comparator cho W4**, hoặc rolling line ở các kỳ **đủ ít nhất ba tuần trước**, không vẽ lịch sử chưa có.
- Annotate W4: “−1,0 pp vs W3, −3,0 pp vs goal”.
- Denominator tooltip: n sessions, m bookings.

Nếu vẽ đường baseline W1–W3=20,3636% chạy xuyên mọi tuần mà không ghi đó là một baseline **chỉ áp dụng comparator W4**, người dùng có thể tưởng mỗi tuần đều được so với một giá trị dự báo tiền nghiệm. Cần đặt legend chú thích rõ.

### 11.2. Bar cho volume, line cho rate — tránh trục kép tùy tiện

Sessions 11.000→13.000 và CR 20%→19% có **đơn vị khác nhau**. Một chart trục kép có thể tạo tương quan thị giác giả bởi tỷ lệ trục tùy ý. Thường tốt hơn:

- **Hai small-multiples đồng bộ trục thời gian**: volume (sessions/bookings) và CR.
- Hoặc một card trend CR kèm bảng khối lượng ở dưới.
- Nếu buộc phải dùng combo chart, ghi rõ axes/units, kiểm tra accessibility và chú thích không suy causal.

Với GBV và AOV, không đặt chung một trục tỷ lệ nếu một biến là VND còn biến kia VND/booking. Cân nhắc **waterfall GBV changes** ở trang driver thay vì chart quá tải.

### 11.3. Phân nhóm: dumbbell hoặc side-by-side bars

Để so CR Organic/Paid W3 vs W4:

| Channel | W3 | W4 | Delta |
| --- | ---: | ---: | ---: |
| Organic | 22% | 22% | **0 pp** |
| Paid | 16,5% | 16% | **−0,5 pp** |

Dùng dumbbell/line slope chart hoặc grouped bars; **hiển thị sample size** Organic W4 6.500, Paid W4 6.500. Nếu người đọc cần hiểu aggregate CR giảm −1pp dù rates nội bộ ít đổi, **thêm biểu đồ thay đổi shares** hoặc panel decomposition mix/within.

### 11.4. Một biểu đồ không trả lời mọi câu hỏi

| Câu hỏi | Visual phù hợp | Điều phải tránh |
| --- | --- | --- |
| CR đang đi lên hay xuống? | Line theo thời gian | Truncated time axis/partial weeks |
| Đạt target chưa? | Actual vs threshold, bullet/line | Một màu không có nhãn |
| Gap do nhóm nào? | Paired bars/dumbbell và share table | Chỉ hiện group rate, giấu denominator |
| Volume tăng vì gì? | Waterfall ΔS/ΔB | Trộn count và pp |
| Driver của rate thay đổi? | Mix/within waterfall theo pp | Cộng raw mix với centered mix |
| Chất lượng có xấu đi? | Guardrail trend, threshold | Tỷ lệ hủy chưa trưởng thành coi là 0 |
| Có seasonality? | Calendar/weekday-aligned chart | So Mon–Tue với full week |
| Phát hiện outlier phân khúc? | Dot plot với n/CI nếu thích hợp | Ranking 100% trên 1 session |

### 11.5. Không bắt buộc khởi trục y=0 cho mọi line rate

- Với **bar chart biểu diễn chiều dài từ gốc**, gốc 0 giúp tỷ lệ hình học không bị phóng đại.
- Với **line chart** diễn biến CR19–21%, trục y thu hẹp có thể giúp thấy biến động, **nếu ghi rõ scale** và không diễn giải biên độ bằng độ cao tuyệt đối.
- Tốt nhất hiển thị **con số và delta pp** ngay trên card để không phụ thuộc cảm giác hình.

Đừng cắt trục ngầm để làm CR giảm 1 pp trông giống “mất một nửa”.

## 12. Thiết kế tương tác: filter phải có ngữ nghĩa

### 12.1. Các filters cơ bản

| Filter | Cách hiểu | Rủi ro |
| --- | --- | --- |
| **Date range** | Chọn kỳ đã mature hoặc scope rõ | Partial + full weeks không đồng nhất |
| **Channel** | Organic/Paid theo taxonomy version | Attribution theo click cuối vs session origin |
| **Device** | Device lúc session start | Device đổi trong checkout |
| **Market** | Thị trường đủ điều kiện | Currency/holiday/capacity khác nhau |
| **Customer type** | New/Returning tại session timestamp | Look-ahead leakage nếu dùng trạng thái cuối kỳ |
| **Product/category** | Loại booking | Người dùng có thể có nhiều categories trong một session |
| **Campaign** | Mã campaign liên kết source | Một session nhiều marketing touches |

**Một filter không thể chỉ “lọc numerator” rồi giữ denominator tổng** mà vẫn gọi kết quả session CR nhóm. Nếu lọc Paid, phải dùng:

\[
\mathrm{CR}_{\mathrm{Paid}}
=\frac{B_{\mathrm{Paid}}}{S_{\mathrm{Paid}}},
\]

không phải \(B_{\mathrm{Paid}}/S_{\mathrm{All}}\). Phân biệt “share of platform bookings from Paid” với “Paid conversion rate”.

### 12.2. Target và baseline sau khi filter

Nếu chọn channel=Paid:

- CR W4=16% và CR W3=16,5%.
- Target 22% của **toàn platform** không tự trở thành **target Paid**.
- Baseline W1–W3 của Paid **không có dữ liệu W1/W2 ở fixture**, nên phải báo **unavailable** chứ không lấy aggregate baseline 20,3636% làm “Paid historical” mà không gắn nhãn rõ.
- Nếu target là **global fixed goal**, UI có thể vẫn cho xem nhưng ghi “Global goal (not channel-specific)”.
- Nếu cần segment-specific target, phải lấy từ target table có dimension scope và version, không nội suy tuỳ tiện.

**Target-aware filtering** cần quy tắc fallback: nếu không có mục tiêu phù hợp, hiển thị “Chưa có target cho lựa chọn này” thay vì một số 0/22% vô căn cứ.

### 12.3. Reset và điều kiện trống

Dashboard cần cho biết:

- Filters đang chọn và nút reset.
- Khi không có dữ liệu: **“Không có quan sát trong scope”**, không tự coi CR=0%.
- Nếu denominator \(S=0\): tỷ lệ **không xác định (N/A)**, không hiển thị 0%.
- Khi data chưa mature: **“Preliminary / chưa đủ theo dõi 7 ngày”**, không vẽ guardrail như hoàn chỉnh.
- Khi target không tồn tại: **“Chưa được phê duyệt/không áp dụng”**, không hiển thị 0% attainment.
- Nếu filter vi phạm privacy threshold ở nhóm nhỏ: ẩn/suppress hoặc tổng hợp theo policy, **không để suy ra thông tin cá nhân từ drill-down**.

### 12.4. Filter order và attribution policy

Một user có thể đổi device, campaign và gói qua nhiều sessions. Để tránh số thay đổi bất thường khi filter:

1. Chuẩn hóa **session_id** là grain.
2. Gắn channel/device/market theo **timestamp và attribution rule tại session start**.
3. Phân loại **eligible** trước khi tính numerator/denominator.
4. Gắn qualified booking vào đúng session theo conversion window.
5. Tổng hợp theo tuần×dimensions **sau** khi deduplicate.
6. Chỉ sau đó thực hiện filters trên cả numerator và denominator.

Nếu pre-aggregated dataset không chứa dimension campaign, filter campaign không thể được áp dụng đúng bằng cách chia tỷ lệ từ total. **Không suy diễn từ aggregation đã làm mất thông tin.**

## 13. Data freshness, quyền truy cập và chất lượng của baseline

### 13.1. Bốn thời điểm cần phân biệt

Trong data pipeline:

- **Event time:** người dùng bắt đầu session hoặc hoàn tất booking lúc nào?
- **Ingestion time:** hệ thống ghi/nhận event lúc nào?
- **Processing/as-of time:** dữ liệu được aggregate và QA khi nào?
- **Reporting/decision time:** dashboard đang hiển thị snapshot nào, người dùng đọc lúc nào?

Dashboard ghi “cập nhật 09:00” nhưng không ghi **watermark của event time** vẫn có thể che sự thật rằng booking events chỉ được xử lý đến hôm qua. Data freshness phải nêu rõ **độ mới và độ đầy đủ**, không chỉ thời điểm query chạy.

### 13.2. Data maturity theo metric riêng

| Metric | Delay cần xét | Cách hiển thị |
| --- | --- | --- |
| Eligible sessions | Sessionization, dedup, bot filtering | Preliminary cho ngày chưa khóa |
| Converting sessions | Attribution từ session sang booking và late-arriving events | Mature khi conversion window đã đóng |
| Qualified bookings | Payment completion/qualification, corrections | Provisional khi settlement pending |
| GBV | Booking qualification, currency, cancel/refund adjustment policy | “Gross” và as-of rõ |
| Cancel7d | **7 ngày sau từng booking + ingestion buffer** | Chỉ hiện finalized cohort đã mature |
| Revenue recognized | Accounting recognition, refund/settlement | Tách khỏi GBV dashboard nếu định nghĩa khác |

W5 (30/11–06/12/2026) tuy kết thúc lịch 06/12, ở as-of 08/12 **không đủ 7 ngày theo dõi cho các bookings cuối W5**. Nếu cần thấy CR W5 mới nhất, hãy tách khu vực **“CR preliminary W5”** với **“cancel7d finalized W4”** và ghi kỳ riêng.

### 13.3. Xử lý corrections/restate

Một đơn booking có thể bị xác nhận gian lận sau kỳ báo hoặc bị backfill; nếu cập nhật dữ liệu W3, baseline W1–W3 có thể thay đổi dù W4 giữ nguyên. Cần:

- Lưu snapshot version hoặc as-of timestamp.
- Phân biệt **provisional**, **frozen** và **restated**.
- Khi dùng cùng baseline để đánh giá quyết định quá khứ, báo chính xác version đã thấy tại thời điểm đó.
- Có audit trail lý do correction: refund, dedup, backfill, taxonomy, FX.
- Kiểm tra tổng aggregates từ source of truth sau mỗi release ETL.

Không ghi đè số lịch sử và đánh giá team như thể họ đã biết phiên bản dữ liệu sau khi restate.

### 13.4. Bảo mật, phân quyền và cỡ nhóm tối thiểu

Một dashboard public team-wide thường chỉ cần **aggregated counts**. Truy cập session-level IDs và booking details nên được kiểm soát bằng roles, mục đích và retention policy.

- **Row-level security** theo tenant/market/quyền nếu cần; phải áp dụng ở data source, không chỉ ẩn UI.
- **Small cell suppression:** không hiển thị các phân khúc quá nhỏ gây nguy cơ re-identification.
- Không để người dùng lách suppression bằng cách lấy tổng trừ một nhóm bị ẩn.
- Audit filter changes, export, downloads, người được cấp quyền và metric versions.
- Đặt guardrails với các phân tích liên quan khách hàng nhạy cảm hoặc protected groups.

Đặc biệt, metric “user loyalty” không cần expose tên, số điện thoại hoặc lịch sử đặt chỗ cụ thể chỉ để báo CR theo tuần.

### 13.5. KPI contract như một hợp đồng giữa teams

| Field | Ví dụ cho fixture | Chủ trách nhiệm |
| --- | --- | --- |
| **metric_id** | eligible_session_booking_cr | Analytics |
| **metric_label** | Session → qualified booking CR | Analytics/Product |
| **grain** | unique session_id, assigned to session-start week | Data Engineering |
| **numerator** | unique eligible sessions with qualified booking | Product/Analytics |
| **denominator** | unique eligible sessions | Product/Analytics |
| **timezone** | Asia/Ho_Chi_Minh | Business owner |
| **conversion window** | Theo approved attribution contract | Product/Analytics |
| **qualified booking** | Payment/booking rules, test/fraud exclusions | Operations/Product |
| **filters** | Channel, device, market, customer type at session time | Analytics |
| **baseline_primary** | Previous fully matured week | Product |
| **baseline_secondary** | Weighted aggregate of 3 preceding matured weeks | Analytics/Product |
| **target** | ≥22% global CR (versioned) | Product/Growth |
| **guardrail** | 7-day cancellation ≤5% | Operations |
| **data_freshness** | snapshot as-of and event watermark | Data Engineering |
| **display_unit** | %, percentage-point delta | Design/Analytics |
| **alerts** | Baseline gap, guardrail cap, data-quality gating | Product/Analytics |
| **owner** | Explicit KPI owner | Product |

**Baseline logic và target phải là metadata có version**, không chỉ ghi trong nhãn vẽ. Khi người khác dùng lại KPI ở một dashboard khác, định nghĩa không được lặng lẽ thay đổi.

## 14. Cảnh báo thống kê: dashboard không tự là kiểm định nguyên nhân

### 14.1. Alert threshold khác statistical significance

Giả sử Product đặt một trigger:

> Nếu CR của tuần fully matured thấp hơn W3 **từ 1,0 pp trở lên**, n sessions ≥5.000 và dữ liệu complete, yêu cầu Analytics điều tra.

W4 có CR19%, W3=20%, n13.000 nên **trigger theo rule**. Nhưng trigger là **quy ước vận hành**, chưa chứng minh biến động ngoài nhiễu ngẫu nhiên hoặc do một release.

Một alert có thể:

- Là dấu hiệu có giá trị cần kiểm tra.
- Là dao động ngẫu nhiên của traffic.
- Do mùa vụ hoặc dịch chuyển segment mix.
- Do delayed events, lỗi đo lường, bot traffic.
- Do can thiệp Product/Growth hoặc shock bên ngoài.

### 14.2. Approximate uncertainty cho chênh hai tỷ lệ, dưới điều kiện mạnh

**Tình huống suy luận minh họa:** Nếu 11.000 sessions W3 và 13.000 sessions W4 là các Bernoulli trials độc lập, không có users lặp và hai kỳ được lấy mẫu theo một quá trình ổn định:

\[
\widehat{\mathrm{SE}}(\widehat r_4-\widehat r_3)
\approx\sqrt{
\frac{0{,}20(1-0{,}20)}{11000}
+\frac{0{,}19(1-0{,}19)}{13000}
}.
\]

\[
\widehat{\mathrm{SE}}
\approx\boxed{0{,}00514=0{,}514\text{ pp}}.
\]

Với Wald-style 95%:

\[
(-0{,}01)\pm1{,}96(0{,}00514)
\approx[-0{,}0201;\,0{,}0001],
\]

hay khoảng **[−2,01; +0,01] pp** sau làm tròn; interval **gần chạm và có thể chứa 0**.

**Không dùng khoảng này như một kết luận kiểm định thực tế:** Một user có nhiều sessions, sessions theo ngày và channel không độc lập, model có weekly seasonality và W4 là tuần được chọn vì có cảnh báo. Với **full-population records**, việc CR W4 thật sự là 19% không có sampling uncertainty về mô tả kỳ đó; uncertainty liên quan **tổng quát hóa sang quy trình/phương án tương lai**. Để phát hiện anomaly đúng cần time-aware baseline, clustering và multiple-testing controls nếu phù hợp.

### 14.3. Không nhầm control band và business target

Giả sử một mô hình dự báo đầy đủ trả expected CR **20%±0,8 pp** cho W4 (một ví dụ **độc lập**, chưa được ước lượng từ bốn tuần này):

- Target 22% vẫn là mục tiêu muốn đạt.
- Expected ~20% là mô hình dự báo trung tâm.
- Dải dự báo giả định 19,2–20,8% là **expected range**, không phải target range.
- Actual W4=19% thấp hơn cả target và dải ấy trong tình huống giả định.

**Không dùng dải trên như số liệu có bằng chứng**: chưa có model/validation, chỉ minh họa cách phân biệt legend. Một bộ bốn tuần là quá ít để ước lượng chắc seasonality và prediction intervals.

### 14.4. Cảnh báo nhiều KPI và nhiều phân khúc

Theo dõi 100 KPI×50 groups×52 tuần sẽ tạo hàng trăm nghìn opportunities for extremes. Nếu sau khi thấy alert mới chọn ngưỡng và khoe đoạn tệ nhất, nguy cơ **cherry-picking** cao.

Nên:

1. Chốt primary KPI và important guardrails trước.
2. Dùng thresholds phục vụ quyết định, không chỉ p-value.
3. Khi dùng inference cho nhiều checks, cân nhắc error-control/confirmation design.
4. Tách **discovery** trên một tuần với **confirmation** trên dữ liệu khác.
5. Dùng minimum denominator và stability checks cho segment alerts.
6. Có quy trình suppression/triage thay vì gửi một thông báo cho mỗi fluctuation.

**Một dashboard tốt giúp nhận diện và kiểm chứng, không thay người phân tích kết luận nhân quả.**

## 15. Thực hành Python: tạo fixture và kiểm tra KPI contract

Các khối Python dùng **pandas, NumPy và matplotlib**. Chạy theo thứ tự trong một Python session có các packages cần thiết. Không cần dữ liệu ngoài; bài **không chạy mã trong quy trình worker**, các assertions là cách người học tự đối soát khi thực hành.

### 15.1. Khai báo bốn tuần

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

weekly = pd.DataFrame({
    "week": ["W1", "W2", "W3", "W4"],
    "week_start": pd.to_datetime([
        "2026-11-02", "2026-11-09",
        "2026-11-16", "2026-11-23",
    ]),
    "eligible_sessions": [10000, 12000, 11000, 13000],
    "converting_sessions": [2000, 2520, 2200, 2470],
    "aov_vnd": [100000, 110000, 110000, 120000],
    "canceled_7d": [80, 126, 88, 148],
})

# Fixture assumption: one qualified booking per converting session.
weekly["qualified_bookings"] = weekly["converting_sessions"]
weekly["conversion_rate"] = (
    weekly["converting_sessions"] /
    weekly["eligible_sessions"]
)
weekly["gbv_vnd"] = (
    weekly["qualified_bookings"] * weekly["aov_vnd"]
)
weekly["cancel7d_rate"] = (
    weekly["canceled_7d"] / weekly["qualified_bookings"]
)
weekly["week_end_exclusive"] = (
    weekly["week_start"] + pd.Timedelta(days=7)
)

assert len(weekly) == 4
assert weekly["week"].is_unique
assert weekly["week_start"].is_unique
assert weekly["eligible_sessions"].gt(0).all()
assert weekly["converting_sessions"].le(
    weekly["eligible_sessions"]
).all()
assert weekly["canceled_7d"].le(
    weekly["qualified_bookings"]
).all()
assert weekly[[
    "eligible_sessions", "converting_sessions",
    "qualified_bookings", "canceled_7d"
]].notna().all().all()
assert np.allclose(
    weekly["conversion_rate"].to_numpy(),
    [.20, .21, .20, .19]
)
assert weekly["gbv_vnd"].tolist() == [
    200_000_000, 277_200_000,
    242_000_000, 296_400_000
]
print(weekly.to_string(index=False))
~~~

**Định nghĩa dùng một booking trên mỗi converting session là điều kiện riêng của fixture.** Nếu dữ liệu thật có một session nhiều bookings, không được tự đặt bookings=converting sessions như mã trên; cần COUNT DISTINCT session để tính CR và COUNT DISTINCT qualified booking_id cho AOV/GBV.

### 15.2. Metadata của snapshot cố định

~~~python
snapshot = {
    "as_of_local": "2026-12-08 09:00:00+07:00",
    "timezone": "Asia/Ho_Chi_Minh",
    "last_matured_week": "W4",
    "booking_conversion_definition": (
        "unique eligible session with qualified booking"
    ),
    "cancellation_window_days": 7,
    "minimum_ingestion_buffer_hours": 24,
    "metric_version": "illustrative_v1",
    "goal_cr": 0.22,
    "cancel7d_cap": 0.05,
}

assert snapshot["last_matured_week"] == "W4"
assert snapshot["goal_cr"] > weekly["conversion_rate"].iloc[-1]
assert snapshot["cancel7d_cap"] < weekly["cancel7d_rate"].iloc[-1]
print(snapshot)
~~~

**Đừng viết dữ liệu W4 “đã complete” chỉ vì dictionary có chữ W4**. Trên production, trạng thái phải lấy từ **watermark/ingestion SLA**, thời gian khóa sessionization, delayed booking và 7-day cancellation follow-up, rồi QA nguồn.

## 16. Thực hành Python: tuần trước, weighted baseline và target

### 16.1. Ba reference numbers từ cùng một DataFrame

~~~python
current = weekly.loc[
    weekly["week"].eq("W4")
].iloc[0]
previous = weekly.loc[
    weekly["week"].eq("W3")
].iloc[0]
history = weekly.loc[
    weekly["week"].isin(["W1", "W2", "W3"])
]

cr_current = float(current["conversion_rate"])
cr_previous = float(previous["conversion_rate"])
cr_history_weighted = (
    history["converting_sessions"].sum() /
    history["eligible_sessions"].sum()
)
cr_history_week_mean = float(
    history["conversion_rate"].mean()
)
cr_goal = float(snapshot["goal_cr"])

assert np.isclose(cr_current, 0.19)
assert np.isclose(cr_previous, 0.20)
assert history["eligible_sessions"].sum() == 33000
assert history["converting_sessions"].sum() == 6720
assert np.isclose(cr_history_weighted, 6720/33000)
assert np.isclose(cr_history_week_mean, (0.20+0.21+0.20)/3)
assert not np.isclose(
    cr_history_week_mean, cr_history_weighted
)

references = pd.DataFrame({
    "comparison": [
        "vs W3", "vs weighted W1-W3", "vs goal"
    ],
    "reference_rate": [
        cr_previous, cr_history_weighted, cr_goal
    ],
})
references["actual_W4"] = cr_current
references["gap_pp"] = (
    100 * (references["actual_W4"] -
           references["reference_rate"])
)
references["relative_change_pct"] = (
    100 *
    (references["actual_W4"] -
     references["reference_rate"]) /
    references["reference_rate"]
)

assert np.isclose(references.loc[0, "gap_pp"], -1.0)
assert np.isclose(
    references.loc[1, "gap_pp"],
    100*(.19-6720/33000)
)
assert np.isclose(references.loc[2, "gap_pp"], -3.0)
assert np.isclose(
    references.loc[0, "relative_change_pct"], -5.0
)
print(references.round(6).to_string(index=False))
~~~

**Chú ý:** Một average của W1/W2/W3 rates trả lời câu hỏi “tuần trung bình” với trọng số bằng nhau; historical CR weighted trả lời câu hỏi “converting sessions trên eligible sessions gộp ba tuần”. Cả hai có ngữ nghĩa khác nhau. **Không chọn cách tính sau khi đã xem kết quả rồi đổi legend mơ hồ thành historical baseline.**

### 16.2. Gap tính theo count phải giữ denominator hiện tại

~~~python
target_sessions = int(current["eligible_sessions"])
actual_bookings = int(current["qualified_bookings"])

bookings_at_goal = target_sessions * cr_goal
count_equivalent_gap = bookings_at_goal - actual_bookings
cancel_count_cap = int(
    np.floor(
        current["qualified_bookings"] *
        snapshot["cancel7d_cap"]
    )
)
cancel_excess_count = (
    int(current["canceled_7d"]) - cancel_count_cap
)

assert bookings_at_goal == 2860
assert count_equivalent_gap == 390
assert cancel_count_cap == 123
assert cancel_excess_count == 25

print({
    "goal_CR": cr_goal,
    "current_CR": cr_current,
    "gap_pp": 100*(cr_current-cr_goal),
    "bookings_at_goal_same_sessions": bookings_at_goal,
    "count_equivalent_shortfall": count_equivalent_gap,
    "max_cancel_count_at_current_bookings": cancel_count_cap,
    "excess_cancellations_vs_cap": cancel_excess_count,
})
~~~

Con số “390 missing bookings” trong báo cáo phải ghi **“count-equivalent gap tại cùng 13.000 eligible sessions”**. Nếu Product điều chỉnh traffic để đạt CR target, denominator có thể đổi, nên count gap cũng đổi. Tương tự nếu phát triển bookings thành 2.860, cancellation cap count không còn 123; **không trộn target volume chưa xảy ra với denominator của guardrail quan sát**.

### 16.3. Tách rate from relative change trong helper

~~~python
def compare_rate(actual_n, actual_d, reference_n, reference_d):
    """Return actual/reference ratio plus pp and relative delta."""
    if actual_d <= 0 or reference_d <= 0:
        raise ValueError("Both denominators must be > 0")
    actual = actual_n / actual_d
    reference = reference_n / reference_d
    return {
        "actual": actual,
        "reference": reference,
        "gap_percentage_points": 100*(actual-reference),
        "relative_change_pct": (
            100*(actual-reference)/reference
            if reference != 0 else np.nan
        ),
    }

wow = compare_rate(2470, 13000, 2200, 11000)
history_comparison = compare_rate(
    2470, 13000, 6720, 33000
)
assert np.isclose(wow["gap_percentage_points"], -1.0)
assert np.isclose(wow["relative_change_pct"], -5.0)
assert np.isclose(
    history_comparison["gap_percentage_points"],
    100*(.19-6720/33000)
)
print(wow)
print(history_comparison)
~~~

Khi baseline rate=0, **relative change undefined**, không in vô hạn hoặc ±100% tùy ý. Có thể báo **delta pp** và số đếm; nếu denominator bằng 0 thì ratio không xác định.

## 17. Thực hành Python: volume×rate và GBV bridge

### 17.1. Tăng bookings dù CR giảm

~~~python
S0, B0 = 11000, 2200
S1, B1 = 13000, 2470
r0 = B0/S0
r1 = B1/S1

volume_effect = (S1-S0)*r0
rate_effect = S1*(r1-r0)
assert np.isclose(volume_effect, 400)
assert np.isclose(rate_effect, -130)
assert np.isclose(volume_effect+rate_effect, B1-B0)

# Reverse order is also exact, but allocations differ.
rate_effect_first = S0*(r1-r0)
volume_effect_last = (S1-S0)*r1
assert np.isclose(rate_effect_first, -110)
assert np.isclose(volume_effect_last, 380)
assert np.isclose(
    rate_effect_first+volume_effect_last, B1-B0
)
print({
    "booking_change": B1-B0,
    "volume_then_rate": (volume_effect, rate_effect),
    "rate_then_volume": (
        rate_effect_first, volume_effect_last
    ),
})
~~~

**Đây là phân rã số học**, không chứng minh tăng traffic là nguyên nhân nhân quả của +400 bookings thực tế so một counterfactual. Nếu tỷ lệ sẽ biến đổi khi volume đổi, việc giả định giữ r0 khi đổi S là một quy tắc attribution, không phải lời hứa intervention.

### 17.2. GBV tăng từ 242 triệu lên 296,4 triệu VND

~~~python
bookings_old, bookings_new = 2200, 2470
aov_old, aov_new = 110000, 120000

gbv_old = bookings_old*aov_old
gbv_new = bookings_new*aov_new
orders_effect_vnd = (
    (bookings_new-bookings_old)*aov_old
)
aov_effect_vnd = (
    bookings_new*(aov_new-aov_old)
)

assert gbv_old == 242_000_000
assert gbv_new == 296_400_000
assert orders_effect_vnd == 29_700_000
assert aov_effect_vnd == 24_700_000
assert (
    orders_effect_vnd+aov_effect_vnd
    == gbv_new-gbv_old
)
print({
    "delta_GBV_vnd": gbv_new-gbv_old,
    "booking_volume_component_vnd": orders_effect_vnd,
    "AOV_component_vnd": aov_effect_vnd,
})
~~~

Đơn vị **VND**, không phải bookings hoặc pp; nếu chart dùng một waterfall cho GBV thì chỉ dùng các components có đơn vị VND. Tỷ lệ hủy đang xấu đi; **gross booking value không thay thế doanh thu hoặc lợi nhuận đã ghi nhận**.

## 18. Thực hành Python: dashboard breakdown và mix/within

### 18.1. Tạo bảng Organic/Paid từ W3 và W4

~~~python
channels = pd.DataFrame([
    ("W3", "Organic", 7000, 1540),
    ("W3", "Paid",    4000,  660),
    ("W4", "Organic", 6500, 1430),
    ("W4", "Paid",    6500, 1040),
], columns=[
    "week", "channel", "eligible_sessions",
    "converting_sessions"
])
channels["rate"] = (
    channels["converting_sessions"] /
    channels["eligible_sessions"]
)

assert len(channels) == 4
assert not channels.duplicated(["week", "channel"]).any()
assert channels["eligible_sessions"].gt(0).all()
assert channels["converting_sessions"].le(
    channels["eligible_sessions"]
).all()

channel_totals = channels.groupby("week")[
    ["eligible_sessions", "converting_sessions"]
].sum().sort_index()
assert channel_totals.loc["W3"].to_list() == [11000, 2200]
assert channel_totals.loc["W4"].to_list() == [13000, 2470]
print(channels.to_string(index=False))
~~~

### 18.2. Kiểm tra weighted rate theo channel

~~~python
wide = channels.pivot(
    index="channel",
    columns="week",
    values=["eligible_sessions", "converting_sessions"]
).sort_index()

seg = pd.DataFrame({
    "channel": wide.index,
    "S0": wide[("eligible_sessions", "W3")].to_numpy(),
    "S1": wide[("eligible_sessions", "W4")].to_numpy(),
    "B0": wide[("converting_sessions", "W3")].to_numpy(),
    "B1": wide[("converting_sessions", "W4")].to_numpy(),
})
seg["r0"] = seg["B0"]/seg["S0"]
seg["r1"] = seg["B1"]/seg["S1"]
seg["w0"] = seg["S0"]/seg["S0"].sum()
seg["w1"] = seg["S1"]/seg["S1"].sum()
seg["delta_w"] = seg["w1"] - seg["w0"]
seg["delta_rate"] = seg["r1"] - seg["r0"]
seg["delta_bookings"] = seg["B1"] - seg["B0"]

assert list(seg["channel"]) == ["Organic", "Paid"]
assert np.allclose(seg["r0"].to_numpy(), [.22, .165])
assert np.allclose(seg["r1"].to_numpy(), [.22, .16])
assert np.allclose(seg["w0"].to_numpy(), [7/11, 4/11])
assert np.allclose(seg["w1"].to_numpy(), [.5, .5])
assert seg["delta_bookings"].tolist() == [-110, 380]

R0 = float((seg["w0"]*seg["r0"]).sum())
R1 = float((seg["w1"]*seg["r1"]).sum())
assert np.isclose(R0, .20)
assert np.isclose(R1, .19)
print(seg.round(6).to_string(index=False))
~~~

### 18.3. Phân rã exact: mix tại baseline rates, within tại final shares

~~~python
seg["mix_base_rates"] = (
    seg["delta_w"] * seg["r0"]
)
seg["within_final_shares"] = (
    seg["w1"] * seg["delta_rate"]
)
seg["group_direct_rate_delta"] = (
    seg["w1"]*seg["r1"] -
    seg["w0"]*seg["r0"]
)
seg["mix_centered"] = (
    seg["delta_w"] * (seg["r0"]-R0)
)

mix = float(seg["mix_base_rates"].sum())
within = float(seg["within_final_shares"].sum())

assert np.isclose(mix, -.0075)
assert np.isclose(within, -.0025)
assert np.isclose(mix+within, R1-R0)
assert np.allclose(
    seg["mix_base_rates"] + seg["within_final_shares"],
    seg["group_direct_rate_delta"]
)
assert np.isclose(seg["mix_centered"].sum(), mix)
assert np.allclose(
    100*seg["mix_centered"].to_numpy(),
    [-3/11, -21/44]
)
assert seg["delta_bookings"].sum() == 270

seg_report = seg[[
    "channel", "S0", "B0", "S1", "B1",
    "delta_bookings"
]].copy()
seg_report["mix_centered_pp"] = (
    100*seg["mix_centered"]
)
seg_report["within_pp"] = (
    100*seg["within_final_shares"]
)
print(seg_report.round(5).to_string(index=False))
print({
    "mix_pp": 100*mix,
    "within_pp": 100*within,
    "total_delta_pp": 100*(R1-R0),
})
~~~

**Điểm kiểm tra quan trọng:** vector centered mix [−3/11; −21/44] ở đơn vị pp tương ứng khoảng **−0,27273 pp Organic** và **−0,47727 pp Paid**. Tổng là **−0,75 pp**. Nếu code sai sign do swap w0/w1, assertions sẽ chặn. **Không cộng bản centered mix với bản raw mix**.

### 18.4. Biến denominator thành tooltip có thể kiểm tra

~~~python
tooltip = seg_report.copy()
tooltip["CR_W3_pct"] = 100*seg["r0"]
tooltip["CR_W4_pct"] = 100*seg["r1"]
tooltip["share_W3_pct"] = 100*seg["w0"]
tooltip["share_W4_pct"] = 100*seg["w1"]
tooltip["delta_CR_pp"] = (
    tooltip["CR_W4_pct"] -
    tooltip["CR_W3_pct"]
)
assert np.isclose(
    tooltip.loc[
        tooltip["channel"].eq("Paid"),
        "share_W4_pct"
    ].iloc[0], 50.0
)
print(tooltip.round(4).to_string(index=False))
~~~

Một table/chart chỉ hiển thị “Organic=22%, Paid=16%” không đủ để giải thích aggregate 19%; phải hiện **tỷ trọng 50/50** hoặc số sessions theo nhóm, và nên so với cơ cấu W3.

## 19. Thực hành Python: biểu đồ với reference đúng tên

### 19.1. CR trend và target/weighted baseline

~~~python
fig, ax = plt.subplots(figsize=(9, 4.5))
weeks = weekly["week"].tolist()

ax.plot(
    weeks,
    100*weekly["conversion_rate"],
    marker="o",
    label="CR thực tế theo tuần"
)
ax.axhline(
    100*cr_goal, linestyle="--",
    label="Mục tiêu kế hoạch 22%"
)

# This baseline is specifically for comparing W4 with W1-W3.
ax.scatter(
    ["W4"], [100*cr_history_weighted],
    marker="x",
    s=100,
    label="Baseline weighted W1-W3 (comparator W4)"
)
ax.set_title("Session-to-booking CR — bốn tuần đã trưởng thành")
ax.set_xlabel("Tuần")
ax.set_ylabel("Conversion rate (%)")
ax.grid(alpha=0.25)
ax.legend()
plt.tight_layout()
plt.show()
~~~

**Vì sao baseline chỉ là một dấu tại W4?** Vì giá trị 20,3636% đã được xác định từ W1–W3 để so W4. Nếu vẽ nó như đường baseline thời gian cho W1–W3, có thể gây hiểu nhầm đó là comparator lịch sử tiền nghiệm của chính các tuần đó.

### 19.2. Hai biểu đồ nhỏ cùng trục tuần: sessions và bookings

~~~python
fig, ax = plt.subplots(figsize=(9, 4.5))
ax.plot(
    weeks, weekly["eligible_sessions"],
    marker="o", label="Eligible sessions"
)
ax.plot(
    weeks, weekly["qualified_bookings"],
    marker="s", label="Qualified bookings"
)
ax.set_title("Volume theo tuần — đều là số lượng")
ax.set_xlabel("Tuần")
ax.set_ylabel("Số sự kiện/đơn vị đúng metric contract")
ax.legend()
ax.grid(alpha=0.25)
plt.tight_layout()
plt.show()
~~~

Vì hai chuỗi đều là **count** nhưng scale khác nhiều, nếu bookings bị ép sát gốc và khó đọc, có thể dùng **hai separate charts** hoặc chỉ highlight tỷ lệ chuyển đổi ở trend trước. Đừng dựng một trục thứ hai không có lời giải thích chỉ để đường bookings trông dao động mạnh.

### 19.3. Guardrail của cancellation rate

~~~python
fig, ax = plt.subplots(figsize=(9, 4.5))
ax.plot(
    weeks,
    100*weekly["cancel7d_rate"],
    marker="o",
    label="Tỷ lệ hủy trong 7 ngày (matured)"
)
ax.axhline(
    100*snapshot["cancel7d_cap"],
    linestyle="--",
    label="Guardrail tối đa 5%"
)
ax.set_title("Booking cohort 7-day cancellation")
ax.set_xlabel("Tuần booking")
ax.set_ylabel("Cancel7d rate (%)")
ax.legend()
ax.grid(alpha=0.25)
plt.tight_layout()
plt.show()
~~~

Một chart này **chỉ có dữ liệu mature W1–W4**. Không thêm điểm W5=0% nếu 7-day follow-up chưa đóng. **Missing/unmatured không phải zero**.

### 19.4. Một biểu đồ bridge bằng pp, tránh trộn với count

~~~python
labels = ["Mix (W3 rates)", "Within (W4 shares)"]
components_pp = [100*mix, 100*within]

fig, ax = plt.subplots(figsize=(8, 4.5))
ax.bar(labels, components_pp)
ax.axhline(0, linestyle="--")
ax.set_ylabel("Đóng góp vào thay đổi CR (pp)")
ax.set_title("CR W3→W4: −0,75 pp mix; −0,25 pp within")
for i, v in enumerate(components_pp):
    ax.text(i, v, f"{v:+.2f} pp", va="top", ha="center")
ax.grid(axis="y", alpha=0.25)
plt.tight_layout()
plt.show()
~~~

**Không đưa +270 bookings lên cùng trục này.** Một là số lượng booking, một là percentage point contribution. Nếu người xem cần cả hai, dùng hai panels có label unit rõ.

## 20. Thực hành Python: chống lỗi denominator, target và alert

### 20.1. Hàm kiểm tra dữ liệu aggregate đầu vào

~~~python
def validate_weekly_metrics(data):
    required = [
        "week", "eligible_sessions",
        "converting_sessions", "qualified_bookings",
        "canceled_7d", "gbv_vnd"
    ]
    if not set(required).issubset(data.columns):
        raise ValueError("Missing required metric fields")
    if data[required].isna().any().any():
        raise ValueError("Missing metric field")
    if data["week"].duplicated().any():
        raise ValueError("Duplicate weekly grain")
    if not data["eligible_sessions"].gt(0).all():
        raise ValueError("Zero/negative denominator")
    if not data["converting_sessions"].between(
        0, data["eligible_sessions"]
    ).all():
        raise ValueError("Invalid converting sessions")
    if not data["canceled_7d"].between(
        0, data["qualified_bookings"]
    ).all():
        raise ValueError("Invalid cancellation count")
    if not data["gbv_vnd"].ge(0).all():
        raise ValueError("Negative GBV needs separate policy")
    return True

assert validate_weekly_metrics(weekly)

duplicated_week = pd.concat(
    [weekly, weekly.iloc[[0]]], ignore_index=True
)
try:
    validate_weekly_metrics(duplicated_week)
except ValueError as error:
    assert "Duplicate" in str(error)
else:
    raise AssertionError("Should have rejected duplicate week")
~~~

**Cảnh báo:** Fixture cho numerator ≤denominator vì mỗi session có binary conversion, không phải mọi tỷ lệ doanh nghiệp đều có cấu trúc đó (ví dụ revenue/session không phải xác suất). Đừng dùng validator “numerator≤denominator” cho bất cứ KPI tùy ý.

### 20.2. Tính một “card payload” có provenance

~~~python
card = pd.DataFrame([{
    "metric_id": "eligible_session_booking_cr",
    "metric_version": snapshot["metric_version"],
    "period": "W4",
    "period_start": "2026-11-23",
    "period_end_exclusive": "2026-11-30",
    "data_as_of_local": snapshot["as_of_local"],
    "data_status": "MATURED_FIXTURE",
    "actual_numerator": 2470,
    "actual_denominator": 13000,
    "actual_rate": cr_current,
    "previous_week_rate": cr_previous,
    "historical_baseline_method": "ratio_of_sums_W1_W3",
    "historical_baseline_rate": cr_history_weighted,
    "global_target_version": "illustrative_goal_v1",
    "global_target_rate": cr_goal,
    "gap_vs_previous_pp": 100*(cr_current-cr_previous),
    "gap_vs_history_pp": 100*(cr_current-cr_history_weighted),
    "gap_vs_goal_pp": 100*(cr_current-cr_goal),
    "target_count_equivalent_gap": count_equivalent_gap,
    "target_scope": "platform_all_eligible_sessions",
    "causal_claim": "NOT_IDENTIFIED",
}])

assert len(card) == 1
assert card.loc[0, "actual_denominator"] == 13000
assert np.isclose(card.loc[0, "actual_rate"], .19)
assert np.isclose(card.loc[0, "gap_vs_goal_pp"], -3.0)
assert card.loc[0, "target_count_equivalent_gap"] == 390
assert card.loc[0, "causal_claim"] == "NOT_IDENTIFIED"
print(card.T.to_string(header=False))
~~~

Một reusable dashboard API nên trả về **đủ numerator/denominator, method, target version, as-of**. Không chỉ trả “actual=19”, “delta=-1” rồi giao frontend tự đoán đơn vị và reference.

### 20.3. Rule cảnh báo có data gate

~~~python
def evaluate_weekly_cr_alert(
    current_n, current_d,
    previous_n, previous_d,
    matured, source_complete,
    threshold_pp=1.0,
    min_sessions=5000,
):
    if not matured or not source_complete:
        return {
            "status": "DATA_NOT_READY",
            "reason": "Source or outcome maturity incomplete",
        }
    if current_d < min_sessions or previous_d <= 0:
        return {
            "status": "NOT_EVALUABLE",
            "reason": "Insufficient denominator",
        }
    current_rate = current_n/current_d
    previous_rate = previous_n/previous_d
    gap_pp = 100*(current_rate-previous_rate)
    return {
        "status": (
            "REVIEW_REQUIRED"
            if gap_pp <= -threshold_pp
            else "NO_THRESHOLD_BREACH"
        ),
        "gap_pp": gap_pp,
        "current_rate": current_rate,
        "reference_rate": previous_rate,
        "policy": "illustrative_threshold_not_significance_test",
    }

alert = evaluate_weekly_cr_alert(
    2470, 13000, 2200, 11000,
    matured=True, source_complete=True
)
assert alert["status"] == "REVIEW_REQUIRED"
assert np.isclose(alert["gap_pp"], -1.0)

immature = evaluate_weekly_cr_alert(
    2470, 13000, 2200, 11000,
    matured=False, source_complete=True
)
assert immature["status"] == "DATA_NOT_READY"
print(alert)
print(immature)
~~~

**Status REVIEW_REQUIRED là lời mời phân tích**, không phải lệnh tự động dừng marketing hoặc thay đổi checkout. Một alert thật cần owner, routing và alert-fatigue policy; ngưỡng1 pp ở đây là **quy ước minh họa, chưa được calibration**.

### 20.4. Theo dõi lỗi khi chọn channel-specific baseline

~~~python
channel_cr = channels.pivot(
    index="channel",
    columns="week",
    values="rate"
)
assert np.isclose(channel_cr.loc["Paid", "W4"], .16)
assert np.isclose(channel_cr.loc["Paid", "W3"], .165)

# The fixture has only W3/W4 per channel.
available_weeks = set(channels["week"])
has_paid_w1_to_w3_history = {"W1", "W2", "W3"}.issubset(
    available_weeks
)
assert not has_paid_w1_to_w3_history
print({
    "paid_W4_rate": channel_cr.loc["Paid", "W4"],
    "paid_W3_rate": channel_cr.loc["Paid", "W3"],
    "paid_weighted_W1_W3_baseline": None,
    "reason": "W1/W2 channel rows unavailable",
    "goal_22_percent_scope": "global, not Paid-specific",
})
~~~

**Không thay missing segment baseline bằng aggregate baseline mà giữ nguyên nhãn “Paid baseline”.** Nếu truy vấn chưa có W1/W2 theo channel, so channel W4 với W3 hoặc báo thiếu lịch sử.

## 21. Thực hành base R: bốn tuần và các baseline

Phần **base R độc lập với Python**, dữ liệu được khai báo lại đầy đủ, không cần tệp hay package bên ngoài. Chạy các khối R theo thứ tự trong cùng một R session.

### 21.1. Tạo bảng và kiểm tra

~~~r
weekly <- data.frame(
  week=c("W1","W2","W3","W4"),
  week_start=as.Date(c(
    "2026-11-02","2026-11-09",
    "2026-11-16","2026-11-23"
  )),
  eligible_sessions=c(10000,12000,11000,13000),
  converting_sessions=c(2000,2520,2200,2470),
  aov_vnd=c(100000,110000,110000,120000),
  canceled_7d=c(80,126,88,148),
  stringsAsFactors=FALSE
)

# Fixture only: one qualified booking per converting session.
weekly$qualified_bookings <- weekly$converting_sessions
weekly$cr <- (
  weekly$converting_sessions / weekly$eligible_sessions
)
weekly$gbv_vnd <- (
  weekly$qualified_bookings * weekly$aov_vnd
)
weekly$cancel7d <- (
  weekly$canceled_7d / weekly$qualified_bookings
)
weekly$end_exclusive <- weekly$week_start+7

stopifnot(
  nrow(weekly)==4L,
  !anyDuplicated(weekly$week),
  !anyNA(weekly),
  all(weekly$eligible_sessions>0),
  all(weekly$converting_sessions>=0),
  all(weekly$converting_sessions<=weekly$eligible_sessions),
  all(weekly$canceled_7d<=weekly$qualified_bookings),
  all(abs(weekly$cr-c(.20,.21,.20,.19))<1e-12),
  all(weekly$gbv_vnd==
      c(200000000,277200000,242000000,296400000))
)
print(weekly)
~~~

### 21.2. Weighted baseline, mean of weekly rates và goal gap

~~~r
old <- weekly[weekly$week=="W3", ]
current <- weekly[weekly$week=="W4", ]
history <- weekly[weekly$week %in% c("W1","W2","W3"), ]

cr_W3 <- old$cr
cr_W4 <- current$cr
weighted_baseline <- (
  sum(history$converting_sessions) /
  sum(history$eligible_sessions)
)
unweighted_week_mean <- mean(history$cr)
goal <- .22

gap_WoW_pp <- 100*(cr_W4-cr_W3)
gap_history_pp <- 100*(cr_W4-weighted_baseline)
gap_target_pp <- 100*(cr_W4-goal)
relative_WoW_pct <- 100*(cr_W4-cr_W3)/cr_W3

stopifnot(
  sum(history$eligible_sessions)==33000,
  sum(history$converting_sessions)==6720,
  abs(weighted_baseline-6720/33000)<1e-12,
  abs(unweighted_week_mean-61/300)<1e-12,
  abs(weighted_baseline-unweighted_week_mean)>1e-5,
  abs(gap_WoW_pp-(-1))<1e-12,
  abs(gap_target_pp-(-3))<1e-12,
  abs(relative_WoW_pct-(-5))<1e-12
)

bookings_at_goal <- current$eligible_sessions*goal
count_gap <- bookings_at_goal-current$qualified_bookings
cancel_cap <- floor(current$qualified_bookings*.05)
cancel_excess <- current$canceled_7d-cancel_cap
stopifnot(
  bookings_at_goal==2860,
  count_gap==390,
  cancel_cap==123,
  cancel_excess==25
)
print(c(
  CR_W4=cr_W4,
  CR_W3=cr_W3,
  CR_weighted_W1_W3=weighted_baseline,
  CR_week_mean_W1_W3=unweighted_week_mean,
  goal=goal,
  WoW_gap_pp=gap_WoW_pp,
  history_gap_pp=gap_history_pp,
  target_gap_pp=gap_target_pp,
  count_equivalent_target_gap=count_gap
))
~~~

**Đừng cộng W4 vào lịch sử để tính comparator của chính W4** nếu phương pháp đã thống nhất là “3 complete weeks trước current”. Nếu cần một biểu đồ moving average, định nghĩa khoảng rolling và minimum periods rõ ràng.

## 22. Thực hành base R: breakdown, driver và chart

### 22.1. Organic/Paid theo W3/W4

~~~r
channels <- data.frame(
  week=c("W3","W3","W4","W4"),
  channel=c("Organic","Paid","Organic","Paid"),
  sessions=c(7000,4000,6500,6500),
  bookings=c(1540,660,1430,1040),
  stringsAsFactors=FALSE
)
channels$cr <- channels$bookings/channels$sessions

stopifnot(
  nrow(channels)==4L,
  !anyDuplicated(paste(channels$week,channels$channel)),
  all(channels$sessions>0),
  all(channels$bookings<=channels$sessions),
  sum(channels$sessions[channels$week=="W3"])==11000,
  sum(channels$sessions[channels$week=="W4"])==13000,
  sum(channels$bookings[channels$week=="W3"])==2200,
  sum(channels$bookings[channels$week=="W4"])==2470
)

s0 <- channels[channels$week=="W3", ]
s1 <- channels[channels$week=="W4", ]
s0 <- s0[order(s0$channel), ]
s1 <- s1[order(s1$channel), ]
rownames(s0) <- NULL
rownames(s1) <- NULL
stopifnot(identical(s0$channel,s1$channel))

seg <- data.frame(
  channel=s0$channel,
  S0=s0$sessions,
  S1=s1$sessions,
  B0=s0$bookings,
  B1=s1$bookings,
  stringsAsFactors=FALSE
)
seg$w0 <- seg$S0/sum(seg$S0)
seg$w1 <- seg$S1/sum(seg$S1)
seg$r0 <- seg$B0/seg$S0
seg$r1 <- seg$B1/seg$S1
seg$delta_w <- seg$w1-seg$w0
seg$delta_r <- seg$r1-seg$r0
seg$delta_bookings <- seg$B1-seg$B0

stopifnot(
  identical(seg$channel,c("Organic","Paid")),
  all(abs(seg$w0-c(7/11,4/11))<1e-12),
  all(abs(seg$w1-c(.5,.5))<1e-12),
  all(abs(seg$r0-c(.22,.165))<1e-12),
  all(abs(seg$r1-c(.22,.16))<1e-12),
  all(seg$delta_bookings==c(-110,380))
)
print(seg)
~~~

### 22.2. Mix −0,75 pp, within −0,25 pp

~~~r
R0 <- sum(seg$w0*seg$r0)
R1 <- sum(seg$w1*seg$r1)
seg$mix <- seg$delta_w*seg$r0
seg$within <- seg$w1*seg$delta_r
seg$direct_rate_delta <- (
  seg$w1*seg$r1-seg$w0*seg$r0
)
seg$mix_centered <- seg$delta_w*(seg$r0-R0)

mix_total <- sum(seg$mix)
within_total <- sum(seg$within)
stopifnot(
  abs(R0-.20)<1e-12,
  abs(R1-.19)<1e-12,
  abs(mix_total-(-.0075))<1e-12,
  abs(within_total-(-.0025))<1e-12,
  abs(mix_total+within_total-(R1-R0))<1e-12,
  abs(sum(seg$mix_centered)-mix_total)<1e-12,
  all(abs(seg$mix+seg$within-
          seg$direct_rate_delta)<1e-12),
  all(abs(100*seg$mix_centered-
          c(-3/11,-21/44))<1e-12)
)

print(data.frame(
  channel=seg$channel,
  change_bookings=seg$delta_bookings,
  mix_centered_pp=100*seg$mix_centered,
  within_pp=100*seg$within
))
print(c(
  mix_pp=100*mix_total,
  within_pp=100*within_total,
  total_CR_change_pp=100*(R1-R0)
))
~~~

### 22.3. Volume/rate and GBV accounting checks

~~~r
# W3 -> W4: count changes
S0 <- 11000; B0 <- 2200
S1 <- 13000; B1 <- 2470
r0 <- B0/S0; r1 <- B1/S1
volume_component <- (S1-S0)*r0
rate_component <- S1*(r1-r0)

stopifnot(
  abs(volume_component-400)<1e-10,
  abs(rate_component-(-130))<1e-10,
  abs(volume_component+rate_component-270)<1e-10
)

# GBV = qualified bookings * AOV, unit VND.
aov0 <- 110000
aov1 <- 120000
orders_component_vnd <- (B1-B0)*aov0
aov_component_vnd <- B1*(aov1-aov0)

stopifnot(
  orders_component_vnd==29700000,
  aov_component_vnd==24700000,
  orders_component_vnd+aov_component_vnd==54400000,
  B1*aov1-B0*aov0==54400000
)
print(c(
  delta_booking=B1-B0,
  volume_component=volume_component,
  rate_component=rate_component,
  delta_GBV_vnd=54400000
))
~~~

### 22.4. Vẽ CR và target với base R

~~~r
week_labels <- weekly$week
cr_percent <- 100*weekly$cr

plot(
  seq_along(cr_percent), cr_percent,
  type="b", pch=19,
  xaxt="n",
  xlab="Tuần đã trưởng thành",
  ylab="Session-to-booking CR (%)",
  main="CR W1-W4 vs global goal 22%"
)
axis(
  1, at=seq_along(week_labels),
  labels=week_labels
)
abline(h=22, lty=2)
points(4,100*weighted_baseline,pch=4,cex=1.5)
legend(
  "topright",
  legend=c(
    "CR actual",
    "Goal 22%",
    "Weighted W1-W3 comparator for W4"
  ),
  lty=c(1,2,NA),
  pch=c(19,NA,4),
  bty="n",
  cex=.8
)
~~~

### 22.5. Một bảng màn hình chủ đề đáng xem

~~~r
dashboard <- data.frame(
  week="W4",
  current_CR=cr_W4,
  previous_CR=cr_W3,
  weighted_history_CR=weighted_baseline,
  goal_CR=goal,
  gap_vs_previous_pp=gap_WoW_pp,
  gap_vs_history_pp=gap_history_pp,
  gap_vs_goal_pp=gap_target_pp,
  eligible_sessions=current$eligible_sessions,
  qualified_bookings=current$qualified_bookings,
  count_equivalent_goal_gap=count_gap,
  cancel7d=current$cancel7d,
  cancel7d_cap=.05,
  data_status="MATURED_FIXTURE",
  causal_conclusion="NOT_IDENTIFIED",
  stringsAsFactors=FALSE
)
stopifnot(
  nrow(dashboard)==1L,
  dashboard$qualified_bookings==2470,
  abs(dashboard$current_CR-.19)<1e-12,
  abs(dashboard$gap_vs_goal_pp-(-3))<1e-12,
  dashboard$count_equivalent_goal_gap==390
)
print(dashboard)
~~~

R không có vấn đề dùng dấu thập phân theo locale trong **tính toán**: giá trị CR là **0.19** (số), còn trên dashboard tiếng Việt hiển thị **19,0%**. Cách format không được sửa giá trị số học để tạo so sánh.

## 23. SQL: xây metric một lần, nhiều dashboard dùng chung

### 23.1. Cấp dữ liệu đầu vào giả định

Tại production, nên có một nguồn canonical ở **session grain**, với fields:

| Cột | Định nghĩa |
| --- | --- |
| session_id | Unique eligible session ID |
| session_start_local | Thời điểm session start đã chuẩn hóa sang timezone kinh doanh |
| eligible_flag | Session hợp lệ sau policy bots/tests |
| channel_at_start | Channel immutable tại session start |
| converted_booking_flag | Ít nhất một qualified booking trong attribution window |
| booking_value_vnd | GBV của booking hợp lệ, theo scope rõ |
| canceled_7d_flag | Qualified booking bị hủy trong 7 ngày |
| canceled_7d_mature_flag | Outcome cancel của booking đủ follow-up + ingestion buffer |
| metric_version | Version định nghĩa và taxonomy |

**Trong ví dụ SQL dưới**, ta sử dụng **ràng buộc fixture một booking trên một converting session**. Nếu sản phẩm thực có nhiều booking/session, cần **tách fact session và fact booking**, tổng hợp đúng grain trước join hoặc dùng distinct IDs có policy để tránh nhân numerator.

### 23.2. Truy vấn minh họa theo kiểu PostgreSQL

~~~sql
-- Illustrative PostgreSQL-style SQL, not executed.
-- session_start_local is already converted to business local time.
-- week_start_local uses Monday-start weeks.
-- All four weeks must pass upstream maturity checks.
WITH eligible AS (
    SELECT
        DATE_TRUNC('week', session_start_local) AS week_start_local,
        session_id,
        channel_at_start,
        CASE
          WHEN converted_booking_flag THEN 1 ELSE 0
        END AS converted,
        CASE
          WHEN converted_booking_flag
          THEN booking_value_vnd ELSE 0
        END AS booking_value_vnd,
        CASE
          WHEN converted_booking_flag AND canceled_7d_flag
          THEN 1 ELSE 0
        END AS canceled_7d,
        CASE
          WHEN NOT converted_booking_flag THEN 1
          WHEN canceled_7d_mature_flag THEN 1
          ELSE 0
        END AS cancellation_mature
    FROM fact_session_booking
    WHERE eligible_flag = TRUE
      AND metric_version = 'illustrative_v1'
      AND session_start_local >= TIMESTAMP '2026-11-02 00:00:00'
      AND session_start_local < TIMESTAMP '2026-11-30 00:00:00'
),
weekly AS (
    SELECT
        week_start_local,
        COUNT(*) AS eligible_sessions,
        SUM(converted) AS converting_sessions,
        SUM(booking_value_vnd) AS gbv_vnd,
        SUM(canceled_7d) AS canceled_bookings_7d,
        MIN(cancellation_mature) AS all_cancellations_mature
    FROM eligible
    GROUP BY week_start_local
)
SELECT
    week_start_local,
    eligible_sessions,
    converting_sessions,
    1.0 * converting_sessions /
        NULLIF(eligible_sessions, 0) AS conversion_rate,
    gbv_vnd,
    CASE
      WHEN all_cancellations_mature = 1
      THEN 1.0 * canceled_bookings_7d /
           NULLIF(converting_sessions, 0)
      ELSE NULL
    END AS cancellation_rate_7d
FROM weekly
ORDER BY week_start_local;
~~~

**Truy vấn này là minh họa, không phải production-ready cho mọi schema.** Bảng canonical cần được kiểm tra có **một dòng/session** trước COUNT(*), đúng attribution window, xử lý multiple bookings, cancel status và timezone. Null cancellation khi chưa mature tốt hơn hiển thị 0 sai. Nếu có sessions không converting nhưng follow-up booking attribution chưa mature, cũng phải dùng **conversion maturity gate** upstream, không chỉ gate cancellation.

### 23.3. Baseline weighted trong SQL

~~~sql
-- Given an already validated weekly aggregate table:
SELECT
    SUM(converting_sessions) * 1.0 /
        NULLIF(SUM(eligible_sessions), 0)
        AS weighted_CR_W1_W3
FROM validated_weekly_metrics
WHERE week_start_local >= DATE '2026-11-02'
  AND week_start_local < DATE '2026-11-23'
  AND metric_version = 'illustrative_v1'
  AND data_maturity_status = 'MATURED';
~~~

**Không dùng AVG(conversion_rate)** để thay ratio-of-sums nếu muốn session-weighted baseline. Một tuần có 12.000 sessions cần weight khác tuần có 10.000 sessions. Để so W4, điều kiện thời gian phải **dừng trước tuần W4**, không bao gồm dữ liệu W4.

### 23.4. Filter đúng denominator

~~~sql
-- Illustrative channel-level calculation using validated aggregates.
SELECT
    week_start_local,
    channel,
    SUM(converting_sessions) * 1.0 /
        NULLIF(SUM(eligible_sessions), 0) AS channel_CR
FROM validated_weekly_channel_metrics
WHERE week_start_local >= DATE '2026-11-16'
  AND week_start_local < DATE '2026-11-30'
  AND metric_version = 'illustrative_v1'
GROUP BY week_start_local, channel
ORDER BY week_start_local, channel;
~~~

Không lọc numerator theo Paid rồi giữ denominator all traffic; nếu cần **share of total bookings by channel**, đó là metric khác và phải đặt tên khác. Hãy xử lý **maturity/eligibility và campaign attribution** trước khi tổng hợp.

## 24. Viết một decision note từ dashboard

### 24.1. Scorecard đầy đủ của W4

| Chủ đề | Kết quả kiểm tra từ fixture |
| --- | --- |
| **Khoảng kỳ** | W4: 23–29/11/2026 |
| **As-of** | 08/12/2026 09:00 UTC+07, đủ mature cho metric bundle theo giả định |
| **Eligible sessions** | **13.000** |
| **Qualified bookings/converting sessions** | **2.470** |
| **KPI chính CR** | **19,0%** |
| **vs W3** | **−1,0 pp**, tương đối −5,0% |
| **vs weighted W1–W3** | **−1,3636 pp**, baseline 20,3636% |
| **vs goal** | **−3,0 pp** tới goal22% |
| **Implied bookings at target** | **2.860** nếu giữ S=13.000 |
| **Count-equivalent shortfall** | **390**, không phải incremental effect của intervention |
| **Booking count WoW** | **+270**, tương đối +12,27% |
| **Booking volume/rate bridge** | **+400 volume −130 rate =+270** |
| **GBV W4** | **296,4 triệu VND**, +54,4 triệu vs W3 |
| **GBV bridge** | **+29,7 triệu bookings component +24,7 triệu AOV component** |
| **Cancel7d** | **148/2.470≈5,99%**, vượt guardrail5% |
| **Count cap cancellations** | ≤123 ở cùng bookings W4; **excess 25** |
| **Paid share** | **36,36%→50%** từ W3 sang W4 |
| **CR decomposition** | **−0,75 pp mix −0,25 pp within = −1,0 pp** |
| **Causal conclusion** | **NOT IDENTIFIED** |
| **Điều chưa biết** | Campaign mix thực hay tracking? Source complete? Chất lượng booking của cohort? |

**Scorecard là bản đối soát fixture**, không xác thực thực trạng doanh nghiệp thật. Trong production phải lấy status từ data contract, watermark, kiểm tra source và được chủ sở hữu metric phê duyệt.

### 24.2. Ví dụ câu trả lời điều hành có căn cứ

> “Trong tuần W4 đã hoàn chỉnh theo snapshot 08/12, **CR đặt chỗ đạt 19%**, thấp hơn **1,0 điểm phần trăm so W3**, **1,36 điểm phần trăm so baseline weighted ba tuần trước**, và **3,0 điểm phần trăm so mục tiêu 22%**. Với 13.000 eligible sessions, khoảng cách tới target tương đương **390 conversions**, nếu mẫu số không đổi. Số bookings thực tăng **270** và GBV tăng **54,4 triệu VND** so W3, chủ yếu phản ánh thay đổi volume và AOV trong phép phân rã số học; tuy nhiên **tỷ lệ hủy tăng từ 4,0% lên xấp xỉ 6,0%**, vượt cap 5%. Trong phân nhóm Organic/Paid, CR giảm 1,0 pp gồm **−0,75 pp do dịch chuyển mix** và **−0,25 pp do thay đổi CR trong nhóm** theo quy tắc đã công bố. Cần kiểm tra attribution/tracking, Paid traffic quality, booking cancellations và tính đầy đủ nguồn trước khi quy nguyên nhân cho một chiến dịch hay đề xuất cắt traffic.”

Điểm mạnh của nhận định này:

- Có **actual, baseline, target** với ba nhãn rõ.
- Có **số tuyệt đối và mẫu số** để hiểu quy mô.
- Có **guardrail** bảo vệ chất lượng.
- Có **số học attribution** nhưng không vượt sang causal claim.
- Có **next checks**, không buộc người đọc tự đoán.

### 24.3. Action register

| Ưu tiên | Giả thuyết/điều cần kiểm tra | Bằng chứng cần có | Owner ví dụ | Điều kiện hoàn tất |
| --- | --- | --- | --- | --- |
| **P0** | Tracking channel/eligibility có đổi giữa W3/W4? | Schema/release logs, source referrer, Unknown share | Data Engineering | Source reconciliation và metric version |
| **P0** | Cancel7d W4 đã đủ mature và các refunds/hủy hợp lệ? | Booking event lifecycle, watermark, correction history | Operations/Analytics | Cohort maturity + cancellation audit |
| **P1** | Paid share tăng là mix thực hay reclassification? | Campaign budgets/UTM plans, acquisition logs | Growth | Chênh cơ cấu được xác nhận |
| **P1** | Paid CR giảm 16,5→16% do nhóm khách nào? | Device/market/new-returning subsegments, counts | Product Analytics | Drill-down có minimum n và overlap |
| **P1** | Booking count tăng nhưng unit economics giảm? | Net contribution, cancellation/refund, CAC | Finance/Growth | Kết luận business guardrails |
| **P2** | Checkout flow có ma sát mới không? | Funnel stages, error rates, release history | Product/Engineering | Giả thuyết đủ bằng chứng để thử nghiệm |

**P0/P1/P2 ở đây là mã ưu tiên công việc**, khác ký hiệu kỳ (W1…W4). Trong một hệ thống thực, nên dùng “Urgent/High/Medium” hoặc tên khác để tránh nhập nhằng.

Không ra quyết định cắt Paid traffic chỉ vì CR thấp: Paid W4 có **1.040 bookings**, cao hơn W3 **380 bookings**. Thay đổi campaign phải xét **incrementality, CAC, margin, retention, quality**, không chỉ tỷ lệ trong một dashboard.

### 24.4. Điều gì khiến một dashboard đáng tin?

Ngoài việc không lỗi số học, một dashboard đáng tin còn:

- Cùng KPI definition trên toàn sản phẩm và teams.
- Không cho người dùng vô tình so partial/mature.
- Cho chọn baseline có tên đầy đủ và version.
- Chỉ hiện mục tiêu áp đúng scope/time.
- Biết chuyển đổi **% vs pp vs relative %**.
- Có nguồn và data freshness.
- Có denominator và uncertainty/low n khi cần.
- Có guardrails và quyền truy cập đúng.
- Có owner để xử lý alert.
- Có đường đi từ nhìn thấy anomaly tới **người làm bước tiếp theo**.

Dashboard phải giúp người dùng **trì hoãn kết luận sai khi dữ liệu chưa sẵn sàng**, không chỉ giúp họ ra quyết định nhanh.

## 25. Quy trình triển khai một dashboard trong tổ chức

### 25.1. Từ yêu cầu mơ hồ thành cấu hình có thể kiểm tra

Một yêu cầu thường gặp:

> “Làm dashboard booking hiệu suất thật trực quan, có conversion và so mục tiêu.”

Chuyển thành acceptance criteria:

1. Trên mặt đầu hiển thị CR W4 19%, actual B=2.470/S=13.000, target22% và gap−3 pp.
2. Baseline previous matured week W3=20%, gap−1 pp; trailing weighted W1–W3=20,3636%, gap−1,3636 pp.
3. Kỳ W4 đủ mature cho Cancel7d; W5 chưa mature thì không được hiện Cancel7d như 0%.
4. Đủ số booking và GBV; units VND/booking, VND gross, pp đúng.
5. Breakdown Organic/Paid phản ánh tổng W3=11.000/2.200, W4=13.000/2.470.
6. Filter channel áp vào cả tử số/mẫu số; khi target segment không tồn tại, hiển thị unavailable/aggregate label.
7. Có error states cho no data, source incomplete, denominator0, unauthorized.
8. Có link tới metric definition, data source, version và timestamp.
9. Alerts cần data-quality/maturity gates, không tự action.
10. Quyền truy cập, performance và responsive/accessibility được kiểm tra.

### 25.2. Thử nghiệm nghiệm thu với các ca cố ý gây lỗi

| Test case | Expected behavior |
| --- | --- |
| **W4 CR** | 2470/13000 =19% |
| **W3 vs W4** | −1,0 pp, không −1% tương đối |
| **Historical** | 6720/33000≈20,3636%; không average ba rates |
| **Goal count** | 2860 at S=13.000; gap390 |
| **Cancel cap** | floor(0,05×2470)=123; excess25 |
| **Organic filter W4** | 1430/6500=22% |
| **Paid filter W4** | 1040/6500=16% |
| **Organic/Paid sums** | Sessions13000, bookings2470 |
| **Paid baseline W1–W3** | Unavailable vì thiếu W1/W2 channel-level |
| **W5 Cancel7d** | Preliminary/hidden ở as-of08/12, không 0% |
| **Zero denominator** | N/A, không NaN/Infinity hoặc 0% giả |
| **Target missing for segment** | Unavailable/explicit global target |
| **Tracking version change** | Flag/restate/reconciliation |
| **Unknown channel** | Counted/segregated per policy; không xóa vô hình |
| **Small group** | Minimum n/privacy suppression, không xếp 1/1 lên top |
| **Partial week** | So cùng exposure/time hoặc gắn provisional |
| **Access denied** | Row-level security ở source, không leak qua export |
| **Metric corrected/backfilled** | Version/timestamp, historical audit |

### 25.3. Monitoring dashboard cũng cần monitoring

Dashboard có thể **đang hiển thị sai mà không có lỗi frontend**. Cần theo dõi:

- Age of latest processed event và data freshness SLA.
- Số hàng theo grain và mức tăng bất thường của duplicates/Unknown labels.
- Reconciliation giữa daily vs weekly, session vs booking facts.
- Mức missing của conversion/cancellation fields.
- Tỷ lệ KPI cards bị N/A, stale hoặc suppress.
- Query latency, failed refresh, dashboard access errors.
- Người sử dụng, frequency of decisions và phản hồi về tính rõ ràng.
- Chênh giữa metric semantic layer và hệ thống source-of-truth khác.

**Dashboard usage tăng không tự là dấu hiệu phân tích tốt hơn.** Giá trị phụ thuộc việc người dùng hiểu đúng KPI, ra quyết định phù hợp và đánh giá kết quả sau hành động.

## 26. Những lỗi thường gặp khi chọn KPI, baseline và goal

| Lỗi | Vì sao gây hại? | Cách sửa |
| --- | --- | --- |
| Chọn KPI vì dữ liệu dễ lấy | Có thể không phản ánh giá trị khách hàng | Decision statement và metric tree |
| Đặt 12 cards đều “KPI chính” | Mất ưu tiên | Một primary, một số drivers/guardrails |
| Gọi sessions tăng là thành công | Có thể do retry/bots | Đọc CR, quality, booking outcomes |
| Gọi GBV là revenue/profit | Gross chưa trừ cancellations/refunds/cost | Ghi GBV và accounting contract |
| Gọi W4=19% là “giảm 19%” | Lẫn actual và delta | Actual 19%, gap−1 pp vs W3 |
| Lẫn pp và relative % | −1 pp từ20→19 là −5% relative | Báo đơn vị rõ |
| Trung bình rate nhóm không weighted | Mẫu số khác nhau | Ratio-of-sums theo estimand |
| Dùng W1–W4 làm baseline cho W4 | Kỳ đang xét tự lọt vào comparator | Exclude current kỳ |
| Chọn baseline cho delta đẹp hơn | Cherry-picking | Baseline policy/version trước |
| So partial với full period | Exposure khác nhau | Matched weekday/horizon |
| So chưa mature với mature | Right censoring/lateness | As-of/watermark/maturity |
| Dùng target làm historical baseline | Gán performance gap là anomaly | Phân biệt goal vs expectation |
| Một target22% cho mọi channel | Scope/traffic quality khác | Target per scope hoặc global label |
| Lấy count tăng để nói rate tăng | Booking +270 nhưng CR−1 pp | Volume×rate bridge |
| Dùng count delta để giải thích rate | Không xét denominator/mix | Weights×rates decomposition |
| Cộng channel và nested segmentation | Double counting | Drill-down riêng từng cấp |
| Gọi Paid mix−0,75 pp là nguyên nhân nhân quả | Đây là accounting decomposition | Audit campaign/tracking; causal design |
| Chỉ coi target attainment % là tiến độ | Mất baseline và nonlinear value | Actual vs target và gap pp |
| Vẽ bar chart có trục cắt âm thầm | Phóng đại cảm giác biến động | Scale minh bạch, annotations |
| Gộp count/VND/pp một trục | Đơn vị không so được | Separate panels |
| Guardrail chưa mature in 0% | Làm xấu dữ liệu thành “không hủy” | N/A/preliminary |
| Filter chỉ numerator | Tỷ lệ sai | Filter cả num/denom đúng scope |
| Dùng trạng thái user ở cuối kỳ để phân nhóm kỳ đầu | Look-ahead/selection | Attribute at event time |
| Nhóm có 0 denominator hiện 0% | Không xác định khác 0 | N/A |
| Nhóm n=1 xếp hạng100% | Noise/privacy | Sample size, suppression |
| Target thay mà không version | Lịch sử bị đánh giá hồi tố | Effective-date governance |
| Query nhanh nhưng watermark cũ | Stale data | Freshness SLA và event watermark |
| Alert ngưỡng = bằng chứng nhân quả | False action | Triage, hypothesis, verification |
| Quan sát nhiều KPI không hiệu chỉnh alert fatigue | Noise, cherry-picking | Primary hierarchy và confirmation |
| Không có owner/action | Dashboard trở thành trang xem tĩnh | Action register, deadlines |

## 27. Checklist hoàn chỉnh trước khi công bố dashboard

### 27.1. Business question và người chịu trách nhiệm

- [ ] Đã ghi rõ câu hỏi quyết định, user persona, cadence và hành động dự kiến.
- [ ] Có một **primary KPI** cùng metric volume, economic context và guardrails.
- [ ] KPI có owner và đơn vị rõ; không nhầm metric “đang có” với metric “nên tối ưu”.
- [ ] Target có approval, effective date, metric definition và scope.
- [ ] Ngưỡng alert khác mục tiêu kinh doanh và khác statistical control band.
- [ ] Không có hard guardrail nào bị che bởi một card số đẹp.

### 27.2. Metric contract

- [ ] CR = unique eligible converting sessions / unique eligible sessions.
- [ ] Fixture giả định mỗi converting session tạo một booking; dữ liệu thật không tự có điều kiện này.
- [ ] Session ID unique, bot/test filtering và attribution window nhất quán.
- [ ] Qualified booking rule và GBV gross được mô tả rõ.
- [ ] Cancellation 7d theo **cohort booking**, numerator/denominator cùng scope.
- [ ] Channel/device/customer type theo event time, không dùng thông tin tương lai.
- [ ] Timestamp, timezone, week definition và period boundaries rõ.
- [ ] Không join fanout, duplicate session IDs, thiếu Unknown group.

### 27.3. Baseline, target, maturity

- [ ] W1–W4 được coi là matured trong snapshot; W4=23–29/11/2026.
- [ ] Data as-of **08/12/2026 09:00 UTC+07**, đủ 7 ngày+buffer cho cancellation của W4.
- [ ] W5 cancel7d chưa mature, không coi là 0%.
- [ ] W3 vs W4 CR: 20%→19%, **−1,0 pp (−5% relative)**.
- [ ] Historical weighted W1–W3 =**6720/33000≈20,3636%**.
- [ ] Historical gap W4≈**−1,3636 pp**.
- [ ] Mean of weekly rates **20,3333%** là estimand khác, không thay thế ratio-of-sums.
- [ ] Goal 22% global: W4 **−3,0 pp**, booking count-equivalent gap**390** ở S=13.000.
- [ ] Goal scope/version và guardrail cap ≤5% được ghi nhãn.
- [ ] Không đưa W4 vào baseline ba tuần “trước W4”.
- [ ] Không so partial/full hoặc segment/global nếu không có nhãn/chính sách thích hợp.

### 27.4. Reconciliation và business quality

- [ ] W4 sessions=13.000, bookings=2.470, AOV=120.000 VND, GBV=296,4 triệu VND.
- [ ] W3 sessions=11.000, bookings=2.200, AOV=110.000 VND, GBV=242 triệu VND.
- [ ] Booking +270=+400 volume −130 rate theo convention đã định.
- [ ] GBV +54,4 triệu=+29,7 triệu booking count +24,7 triệu AOV.
- [ ] Cancel7d W4=148/2470≈5,9919%, tăng≈1,9919 pp vs W3.
- [ ] Guardrail 5% ở B=2470 cho phép tối đa123 cancellations, excess25.
- [ ] W3 channels cộng S=11.000, B=2.200; W4 S=13.000, B=2.470.
- [ ] Organic W3/W4 CR22%; Paid CR16,5%→16%.
- [ ] Mix−0,75 pp + within−0,25 pp = CR−1,0 pp.
- [ ] Không trộn count contributions và percentage-point contributions.
- [ ] Không khẳng định campaign cause từ mix decomposition.

### 27.5. UI, filter và trust

- [ ] Có card CR actual, WoW, historical, goal với đơn vị pp chính xác.
- [ ] Trend chart dùng đúng tuần đã mature, baseline/goal có legend khác.
- [ ] Filters áp vào cả tử số/mẫu số, target theo scope hoặc explicit global label.
- [ ] Tooltip có denominator/numerator, timestamp, metric version, source.
- [ ] No data, denominator0, unavailable target, preliminary đều có UI state riêng.
- [ ] Low-n/small cells có suppression hoặc treatment thích hợp.
- [ ] Không dùng chỉ màu đỏ/xanh để thể hiện tốt/xấu; có text/icon/chú thích, có contrast và hỗ trợ bàn phím.
- [ ] Charts có captions, labels dễ đọc trên mobile và khi xuất báo cáo.
- [ ] RLS/permissions, export controls và privacy được kiểm tra.
- [ ] Alert có data QA gate, owner, action list và review cadence.
- [ ] Có testing cho metric revisions, late corrections và hiệu năng query.

## 28. Bài tập thực hành

**Bài A–F** dùng chung bộ dữ liệu bốn tuần và phân nhóm W3/W4 của bài. **Bài G–H** là tình huống vận hành/phản biện độc lập, không thêm số vào fixture chính. Trước khi mở phần đáp án, hãy ghi rõ **đơn vị, numerator, denominator, baseline method và kỳ** trong mọi phép tính.

### Bài A — Chọn KPI theo quyết định

Giả sử Product/Growth cần kiểm tra hiệu suất đặt chỗ theo tuần, còn Finance quan tâm chất lượng và giá trị booking.

1. Viết một decision statement 2–3 câu có owner, cadence, đối tượng và hành động dự kiến.
2. Chọn một primary KPI cho câu hỏi checkout conversion và giải thích.
3. Kể ba metrics bối cảnh/hỗ trợ.
4. Kể hai guardrails tối thiểu.
5. Vì sao page views hoặc total sessions đơn lẻ không phải KPI đầy đủ?
6. Nếu công ty ưu tiên lợi nhuận sau hủy, KPI nào cần đặt ở tầng cao hơn?
7. Nêu rủi ro khi tối ưu conversion tổng bằng cách loại Paid traffic có tỷ lệ thấp.
8. Viết metric contract tối thiểu cho session-to-qualified-booking CR.

### Bài B — Tính CR, GBV và cancellation của bốn tuần

| Tuần | Sessions | Converting/booking | AOV (VND) | Hủy trong 7 ngày |
| --- | ---: | ---: | ---: | ---: |
| W1 | 10.000 | 2.000 | 100.000 | 80 |
| W2 | 12.000 | 2.520 | 110.000 | 126 |
| W3 | 11.000 | 2.200 | 110.000 | 88 |
| W4 | 13.000 | 2.470 | 120.000 | 148 |

1. Tính CR của từng tuần.
2. Tính GBV (triệu VND) từng tuần.
3. Tính Cancel7d rate từng tuần, làm tròn hai chữ số phần trăm.
4. W3→W4: bookings đổi bao nhiêu tuyệt đối và tương đối?
5. W3→W4: sessions đổi bao nhiêu?
6. CR W3→W4 thay đổi bao nhiêu pp và % tương đối?
7. GBV W3→W4 tăng bao nhiêu VND và % tương đối?
8. Vì sao không thể nói “hiệu suất tốt hơn” chỉ vì GBV tăng?

### Bài C — Chọn và đối soát các baseline

Dùng W1–W4 của B, target CR≥22%.

1. Tính baseline W3, delta CR W4 theo pp và relative %.
2. Tính historical baseline **ratio-of-sums W1–W3**.
3. Tính **mean không trọng số** của weekly CR W1–W3. Vì sao khác?
4. Tính W4 gap so historical weighted, cả pp và relative %.
5. Tính W4 gap so goal22%, đơn vị pp.
6. Tính số bookings tương đương nếu CR W4 đạt22% với S=13.000; tính shortfall.
7. Nếu S tăng thành 15.000 và vẫn target22%, bookings target thay đổi thành bao nhiêu?
8. Vì sao lấy baseline W1–W4 để đánh giá W4 có thể gây kết luận khác?
9. Khi nào dùng **matched weekday** thay vì previous complete week?

### Bài D — Cây chỉ số, volume/rate và GBV decomposition

Giữa W3 và W4 có:

- Sessions: **11.000→13.000**.
- Booking: **2.200→2.470**.
- AOV: **110.000→120.000 VND**.

1. Viết \(B=S\times r\), giải thích đơn vị.
2. Với quy ước “volume trước, rate sau”, tính volume effect, rate effect và đối soát \(\Delta B\).
3. Nếu đổi thứ tự “rate trước, volume sau”, hai thành phần lần lượt là bao nhiêu?
4. Có được cộng volume của cách thứ nhất với rate của cách thứ hai không? Vì sao?
5. Viết \(GBV=B\times AOV\).
6. Phân rã \(\Delta GBV\) thành booking component và AOV component theo quy tắc booking trước.
7. “AOV component tăng 24,7 triệu nghĩa là nâng giá niêm yết đã gây thêm 24,7 triệu” có phải kết luận đúng không?
8. Các contributions của GBV có thể cho vào biểu đồ CR pp không?

### Bài E — Mix/within theo Organic và Paid

| Tuần | Channel | Sessions | Bookings |
| --- | --- | ---: | ---: |
| W3 | Organic | 7.000 | 1.540 |
| W3 | Paid | 4.000 | 660 |
| W4 | Organic | 6.500 | 1.430 |
| W4 | Paid | 6.500 | 1.040 |

1. Tính CR từng channel/từng tuần.
2. Tính session shares từng channel hai tuần.
3. Chứng minh weighted channel CR tổng khớp W3=20% và W4=19%.
4. Phân rã \(\Delta r\) bằng \(\sum\Delta w\,r_{W3}+\sum w_{W4}\Delta r_g\).
5. Tính mix-centered contributions tại reference aggregate CR W3=20%.
6. Tính booking count change theo Organic/Paid và đối soát.
7. Vì sao Paid có bookings tăng nhưng CR tổng thấp đi?
8. Có được nói “Paid campaign gây 75% suy giảm CR” từ mix result không?
9. Nếu chọn filter Paid, mẫu số của Paid CR W4 là bao nhiêu?

### Bài F — Guardrail và data maturity

W4 có 2.470 qualified bookings, trong đó 148 bị hủy trong 7 ngày; target cap=5%. Snapshot as-of **08/12/2026 09:00 UTC+07**. W5 kết thúc 06/12/2026.

1. Tính Cancel7d rate W4.
2. Tính gap vs cap5% bằng điểm phần trăm.
3. Với cùng 2.470 bookings, tối đa bao nhiêu hủy để đạt cap≤5%?
4. Số hủy cần giảm ít nhất là bao nhiêu tại cùng denominator?
5. Vì sao không được tính Cancel7d W5 đầy đủ ở snapshot 08/12?
6. Nếu dữ liệu hủy W5 bằng NULL, có nên biến thành 0 không?
7. Nêu event time, ingestion time và reporting as-of khác nhau thế nào.
8. Nếu W4 CR đã mature nhưng W4 Cancel7d chưa mature, dashboard nên biểu diễn trạng thái thế nào?
9. Nêu ba data-quality gates trước khi kích hoạt alert.

### Bài G — Thiết kế dashboard và lỗi tương tác (tình huống độc lập)

Một PM viết yêu cầu: “Hiển thị CR hiện tại, target, so sánh và bảng channel. Khi filter Paid thì vẫn giữ baseline và target toàn platform, nhưng không ghi scope; nếu không có dữ liệu thì hiện 0%. Cho biểu đồ hai trục bookings và CR để dễ thấy xu hướng. Show Cancel7d W5=0 vì dữ liệu hủy chưa đến. Chỉ dùng màu đỏ/xanh cho cảnh báo.”

1. Liệt kê ít nhất **tám lỗi** hoặc yêu cầu cần điều kiện hóa.
2. Đề xuất cấu trúc trang đầu gồm tối đa năm nhóm thông tin.
3. Viết nhãn card CR W4 đúng actual, baseline, goal, denominator và timestamp.
4. Chọn biểu đồ để thể hiện trend CR và volume.
5. Ghi cách dashboard trả lời khi denominator=0.
6. Quy tắc hiển thị target khi channel=Paid mà không có target Paid-specific?
7. Chọn một metadata contract để frontend không phải suy đoán.
8. Làm thế nào để hiển thị trạng thái alert dễ hiểu khi người dùng không phân biệt được màu?

### Bài H — Phản biện một bản báo cáo thiếu trách nhiệm

Một bản memo giả định viết:

> “W4 conversion giảm 1% nên chỉ còn 19% hiệu suất. Nhưng bookings tăng 12%, vậy hệ thống đã tốt hơn. Baseline tính AVG(weekly_conversion) trong cả W1–W4 để khách thấy chênh nhỏ. Target22% có nghĩa Product chắc chắn làm mất390 đơn. Paid làm CR giảm do đội Marketing thất bại, vì Paid tăng380 bookings mà tỷ lệ Paid thấp. Tỷ lệ hủy W5 là 0%, cho thấy chất lượng cải thiện mạnh. Để công bằng, áp target global22% lên mọi channel. Chúng tôi có confidence 95% vì trigger mức −1 pp đã chạy. Dashboard không cần số sessions, thời điểm cập nhật, version định nghĩa hay owner; biểu đồ càng nhiều càng tốt.”

1. Chỉ ra ít nhất **mười lỗi** thống kê, dữ liệu, diễn giải hoặc quản trị.
2. Viết hai câu mô tả đúng CR actual và ba mốc so sánh.
3. Viết một câu về booking count và volume/rate bridge.
4. Viết một câu về cancel7d W4 và target cap.
5. Viết một câu về mix/within mà không gán causal impact.
6. Lập năm next checks, gắn owner minh họa.
7. Viết một decision note 4–6 câu để lãnh đạo biết điều nào cần điều tra, không vội cắt traffic.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A.** Decision statement mẫu: “Mỗi tuần sau khi cohort đã mature, Product Lead và Growth Lead review hiệu suất đặt chỗ trên **eligible sessions**; nếu CR dưới mục tiêu và guardrails xấu đi, phân tích channel/device và đăng ký next action có owner. Finance và Operations xem song song GBV, hủy và unit economics trước mọi thay đổi traffic.” Primary KPI là **unique eligible session → qualified booking CR** vì liên hệ trực tiếp hiệu suất đặt chỗ theo quy mô cơ hội. Chỉ số bối cảnh: eligible sessions, qualified bookings, GBV/AOV; leading diagnostics có checkout/payment success. Guardrails: Cancel7d, payment/fraud/refund/support rate. Page views/sessions có thể tăng do bot, retry, hoặc ux khó; không đủ phản ánh booking completion/chất lượng. Nếu mục tiêu là lợi nhuận, primary ở tầng kinh doanh cần **incremental contribution profit / net revenue after returns and costs**, còn CR là driver. Cắt Paid chỉ vì conversion thấp có thể tăng CR tổng **cơ học** nhưng mất khách mới/booking/profit. Metric contract: numerator unique eligible session IDs with qualified booking trong approved attribution window, denominator all unique eligible session IDs cùng kỳ theo session_start và timezone, filtering bot/test, dimensions tại thời điểm event, eligibility, version, as-of/watermark và owner rõ ràng.

**Bài B.** CR W1–W4 lần lượt **20%,21%,20%,19%**. GBV tương ứng **200,0;277,2;242,0;296,4 triệu VND**. Cancel7d lần lượt **80/2000=4,00%**, **126/2520=5,00%**, **88/2200=4,00%**, **148/2470≈5,99%**. Bookings W3→W4 **+270**, tương đối \(270/2200\approx\boxed{+12{,}27\%}\). Sessions **+2.000** (2000/11000≈+18,18%). CR **20%→19%: −1,0 pp**, tương đối \((-1)/20=\boxed{-5\%}\). GBV \(296{,}4-242=\boxed{+54{,}4\text{ triệu VND}}\), tương đối \(54{,}4/242\approx\boxed{+22{,}48\%}\). Không kết luận hiệu suất hơn từ GBV vì CR giảm và tỷ lệ hủy tăng; hơn nữa GBV gross không phải profit.

**Bài C.** Baseline W3 \(2200/11000=\boxed{20\%}\); W4−W3=\(\boxed{-1{,}0\text{ pp}}\), tương đối **−5,0%**. Historical weighted W1–W3 \( (2000+2520+2200)/(10000+12000+11000)=\boxed{6720/33000\approx20{,}3636\%}\). Mean tuần không weighted \((20+21+20)/3=\boxed{20{,}3333\%}\), khác vì W2 rate21% có exposure12.000 thay vì11.000/10.000; estimand ratio-of-sums coi mọi eligible session cùng trọng số, weekly mean coi mọi tuần bằng nhau. W4 vs historical \(19-20{,}3636=\boxed{-1{,}3636\text{ pp}}\), relative \((-1{,}3636)/20{,}3636\approx\boxed{-6{,}70\%}\). W4 vs target22%=**−3,0 pp**. Booking count implied \(13000\times.22=\boxed{2860}\), shortfall \(2860-2470=\boxed{390}\); nếu S=15000, target count \(15000\times.22=\boxed{3300}\). Historical ratio W1–W4 \(9190/46000\approx19{,}9783\%\) làm W4 gap chỉ \(-0{,}9783\) pp, do đã **trộn kỳ đang đánh giá vào comparator**, không đúng quy tắc trailing3 trước W4. Matched weekday phù hợp khi so partial day/week, weekday seasonality lớn; phải cùng local time và cutoff.

**Bài D.** \(B=S\times r\): S là eligible sessions (count), r là số converting sessions trên mỗi eligible session (dimensionless), B là converting sessions/bookings trong fixture. Quy tắc volume trước: \((13000-11000)(.20)=\boxed{+400}\), rate sau \(13000(.19-.20)=\boxed{-130}\), net **+270**. Thứ tự ngược: rate trước \(11000(-.01)=\boxed{-110}\); volume sau \(2000(.19)=\boxed{+380}\), net vẫn +270. **Không cộng** +400 với −110 vì interaction phân bổ khác. \(GBV=B\times AOV\); GBV count component \((2470-2200)(110000)=\boxed{29{,}7\text{ triệu VND}}\), AOV component \(2470(120000-110000)=\boxed{24{,}7\text{ triệu VND}}\), tổng \(\boxed{54{,}4\text{ triệu VND}}\). AOV thay đổi bởi mix, discounts, duration, prices... nên chưa chứng minh hiệu quả tăng niêm yết. Không trộn VND và pp trên một waterfall axis.

**Bài E.** W3 Organic \(1540/7000=\boxed{22\%}\), Paid \(660/4000=\boxed{16{,}5\%}\). W4 Organic \(1430/6500=\boxed{22\%}\), Paid \(1040/6500=\boxed{16\%}\). Shares W3 Organic \(7/11\approx63{,}64\%\), Paid \(4/11\approx36{,}36\%\); W4 mỗi channel 50%. Weighted W3 \( (7/11)(.22)+(4/11)(.165)=\boxed{.20}\); W4 \(0{,}5(.22)+0{,}5(.16)=\boxed{.19}\). Mix \((.5-7/11)(.22)+(.5-4/11)(.165)=\boxed{-.0075=-0{,}75\text{ pp}}\); within \(.5(0)+.5(.16-.165)=\boxed{-.0025=-0{,}25\text{ pp}}\). Centered tại20%: Organic \((-3/22)(.22-.20)=\boxed{-0{,}2727\text{ pp}}\), Paid \((+3/22)(.165-.20)=\boxed{-0{,}4773\text{ pp}}\), tổng mix−0,75 pp. Bookings Organic \(1430-1540=\boxed{-110}\), Paid \(1040-660=\boxed{+380}\); total+270. Paid có thể mang nhiều booking vì volume tăng, dù rate Paid thấp hơn Organic và Paid share tăng gây áp lực cơ cấu xuống aggregate. Không nói “campaign gây75% drop” vì chỉ là decomposition theo reference và không có causal identification. Khi lọc Paid W4, denominator **6.500 eligible Paid sessions**; numerator1040, CR16%.

**Bài F.** Cancel7d W4 \(148/2470=\boxed{0{,}059919\approx5{,}9919\%}\). Gap vs cap5% =\(\boxed{+0{,}9919\text{ pp}}\) (xấp xỉ +0,99 pp). Với B=2470, count hủy tối đa \( \lfloor0{,}05\times2470\rfloor=\boxed{123}\), phải giảm \(148-123=\boxed{25}\) cancellations để đạt cap tại cùng denominator. Booking cuối W5 ngày06/12 còn cần 7 ngày follow-up đến13/12, cộng ingestion buffer; snapshot08/12 **chưa mature**, không báo tỷ lệ hủy đầy đủ. NULL/“chưa đủ dữ liệu” khác **0**, phải báo preliminary/unavailable. Event time: thời điểm hành vi xảy ra; ingestion time: dữ liệu đến hệ thống; as-of: snapshot/report đã phản ánh đến mốc nào. Nếu CR W4 mature nhưng Cancel7d W4 chưa, tách hai card ghi timestamp/period và trạng thái riêng, không kết hợp không nhãn. QA gates: unique sessions/dedup, numerator/denominator reconciliation, event watermark/maturity, taxonomy version, sessionization, Unknown group, tracking release logs.

**Bài G.** Ít nhất tám lỗi: (1) target22% global không tự áp thành Paid target; (2) baseline global không tự thành Paid historical; (3) filter Paid phải áp vào cả numerator/denominator; (4) no data không phải 0%; (5) Cancel7d W5 chưa mature; (6) trục kép có thể làm méo tương quan; (7) màu đỏ/xanh không đủ accessible; (8) thiếu n/metric version/freshness; (9) partial period không báo; (10) không có guardrails hay action owner. Trang đầu gợi ý năm nhóm: primary CR card với baselines/goal, volume+GBV, guardrails+freshness, time trend, segmentation+next actions. Nhãn chính: “Session→booking CR **19,0%** (2470/13000) | W4 23–29/11 | **−1,0 pp vs W3** | **−1,36 pp vs weighted W1–W3** | target≥22%, **gap−3,0 pp** | as-of08/12/2026 09:00 UTC+07.” Vẽ CR line với goal line và comparator marker; volume line/bar riêng. Denominator0: N/A, không 0 hoặc infinity. Paid không có target riêng: ghi rõ “global target22%, not Paid-specific” hoặc “target unavailable”, không phán performance. Metadata quan trọng: metric_id/version, source, numerator/denominator, period, timezone, as-of, maturity, baseline_method, target_scope/version. Alerts có text label “Review required — giảm1 pp, data complete” và accessible icon/pattern/contrast, không chỉ dựa vào màu.

**Bài H.** Lỗi: (1) −1 pp không phải −1% relative (relative−5%); (2) actual19% khác delta; (3) bookings tăng không chứng minh hiệu suất CR cải thiện; (4) cố tình AVG ratios sai estimand; (5) baseline bao gồm W4 gây leakage; (6) target22% không suy hiệu ứng nhân quả 390; (7) 390 chỉ target gap tại current denominator; (8) Paid bookings tăng không khẳng định Marketing thất bại hay campaign gây decrease; (9) Cancel7d W5 chưa mature không bằng0; (10) cùng target cho mọi channel không có target_scope; (11) trigger−1 pp không tự có CI 95%; (12) thiếu denominator n, freshness, definition version, target owner; (13) bỏ qua guardrail hủy tăng; (14) nhiều chart không cải thiện quyết định; (15) không kiểm tra taxonomy/mix. Mô tả CR đúng: “W4 actual CR=**2470/13000=19%**; thấp hơn W3 **1,0 pp**, thấp hơn weighted W1–W3 **1,3636 pp** và thấp hơn target22% **3,0 pp**. Gap tới target tương đương390 converting sessions ở cùng denominator, không phải bookings bị lỗi gây ra.” Count bridge: “Bookings +270 vs W3 theo decomposition volume+400/rate−130; nên count tăng và hiệu suất CR giảm đồng thời.” Guardrail: “Cancel7d W4 **148/2470≈5,99%** vượt cap5%, dù W4 booking volume/GBV tăng.” Mix: “CR giảm −1,0 pp, mix−0,75 pp và within−0,25 pp theo convention, chưa chứng minh nguyên nhân chiến dịch.” Next checks và owners: Data Engineering kiểm tra tracking/watermark, Analytics kiểm tra metric/reconciliation, Growth kiểm tra Paid mix/campaign, Product Engineering kiểm tra funnel/payment, Finance/Operations kiểm tra cancellations/refunds/CAC/quality. Memo mẫu: “Trong W4 đã đủ dữ liệu, CR đạt19%, giảm1 pp so W3, giảm1,36 pp so baseline ba tuần có trọng số và chưa đạt mục tiêu22%. Booking count tăng270 chủ yếu đi cùng traffic tăng, nhưng cancellation7d xấp xỉ5,99% đã vượt cap5%. Phân rã Organic/Paid cho thấy mix−0,75 pp và within−0,25 pp; chưa thể quy nguyên nhân cho campaign hoặc thay đổi sản phẩm. Data Engineering sẽ xác minh tracking, watermark và taxonomy; Growth/Product kiểm tra mix và checkout funnel, Operations kiểm tra hủy. Sau khi có bằng chứng và economics, nhóm mới xem xét thử nghiệm điều chỉnh thay vì vội cắt Paid traffic.”

</details>

## 29. Ghi nhớ

- **Chọn KPI theo quyết định cần hỗ trợ**, không theo số liệu dễ lấy hoặc chart đẹp. Một primary KPI cần có **mẫu số, owner, cadence, target và guardrails**.
- **Metric contract** phải chốt grain, numerator, denominator, source, timezone, cửa sổ attribution/follow-up, filters và version.
- Fixture bốn tuần: W4 eligible sessions **13.000**, bookings **2.470**, CR **19%**, GBV **296,4 triệu VND**, Cancel7d **148/2470≈5,99%**.
- Ba mốc của cùng W4 CR không thể dùng thay nhau: **−1,0 pp so W3 (20%)**, **−1,3636 pp so weighted W1–W3 (20,3636%)**, và **−3,0 pp so target22%**.
- **Relative % khác điểm phần trăm**: 20%→19% là **−1,0 pp** hay **−5% tương đối**, không phải −1% relative.
- **Weighted historical CR = 6720/33000**, không phải mean không trọng số của ba weekly rates nếu mục tiêu là session-weighted conversion.
- CR target22% tại S=13.000 tương đương **2.860 converting sessions**, gap **390**. Đây là gap số học, không phải causal uplift của một intervention.
- W3→W4 bookings **+270** vì **+400 volume −130 rate** theo quy ước; count tăng không xóa cảnh báo CR giảm.
- GBV **+54,4 triệu VND** là **+29,7 triệu booking-count component +24,7 triệu AOV component**, không phải revenue/profit tự động.
- Organic/Paid: **CR −1,0 pp = mix −0,75 pp + within-rate −0,25 pp** theo convention; traffic Paid share tăng không tự chứng minh campaign gây drop.
- Cancel7d guardrail5% tại 2.470 bookings cho phép tối đa**123 hủy**; W4 có148, excess**25**. Chỉ so các booking cohorts **đã đủ 7 ngày+buffer**, không biến chưa mature thành0%.
- **Target, historical baseline, forecast expectation và control group** là bốn tham chiếu khác nhau; phải ghi nhãn, đúng scope và có version.
- Khi filter Paid hoặc một segment, phải lọc **cả tử số lẫn mẫu số**. Không tự áp target global thành segment goal khi chưa có target per scope.
- Dashboard tốt có **card, trend, breakdown, guardrail, data freshness và action register**; accessibility và bảo mật không phải phụ kiện.
- **Alert threshold không tự là statistical significance và càng không là causal proof**. Đối soát dữ liệu rồi lập giả thuyết, kiểm chứng và theo dõi hậu quyết định.

Trước khi cho một KPI lên dashboard, hãy hỏi: **“Ai sẽ quyết định điều gì từ con số này, mẫu số và kỳ nào đang được đo, đường so sánh là baseline hay target, dữ liệu đã đủ trưởng thành chưa, và guardrail nào bảo vệ chúng ta khỏi một quyết định nhìn đẹp nhưng gây hại?”**












