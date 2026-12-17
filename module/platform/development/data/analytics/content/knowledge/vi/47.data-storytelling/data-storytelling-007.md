# Tách kết quả quan sát được, diễn giải và giả thuyết cần kiểm tra

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **kết quả quan sát được (observation)**, **diễn giải (interpretation)**, **giả thuyết (hypothesis)**, **dự đoán có điều kiện (prediction)** và **kết luận nhân quả (causal conclusion)**.
2. Viết một câu chuyện dữ liệu bắt đầu từ câu hỏi quyết định, nêu rõ metric, population, kỳ, mẫu số và nguồn.
3. Tách điều dữ liệu trực tiếp chứng minh khỏi điều đang suy luận, điều chưa biết và các cách giải thích cạnh tranh.
4. Đánh giá mức bằng chứng: mô tả, tương quan/quan sát, phân rã theo nhóm, thử nghiệm ngẫu nhiên và thiết kế nhân quả bán thực nghiệm.
5. Trình bày thay đổi bằng **count, rate, percentage points, relative percent, uncertainty** đúng đơn vị.
6. Dùng phân khúc, funnel, cohort và decomposition để định vị tín hiệu mà không gán nguyên nhân cho một nhóm chỉ vì nó có tương quan.
7. Viết giả thuyết **có thể kiểm tra và có khả năng bị bác bỏ**, xác định dữ liệu cần thu, kết quả dự đoán và tiêu chí phân biệt giả thuyết.
8. Chọn biểu đồ và trình tự kể chuyện giúp người nghe hiểu điều gì đã xảy ra, tại sao cần quan tâm, điều gì có thể giải thích và bước tiếp theo.
9. Viết tóm tắt cho lãnh đạo, ghi rõ uncertainty, giới hạn, guardrails và action owner.
10. Tái lập phân tích bằng **Python/pandas** hoặc **base R**, kiểm tra số học và phát hiện các câu chuyện bị thổi phồng.

Bài thuộc chương **Kể chuyện bằng dữ liệu** của dịch vụ **DATA_ANALYTICS**. Dịch vụ chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Kể chuyện bằng dữ liệu là cách **trình bày một chuỗi lập luận có thể kiểm chứng** để hỗ trợ quyết định, không phải trang trí biểu đồ hoặc biến suy đoán thành sự thật.

> **Câu hỏi xuyên suốt:** “Tỷ lệ đặt chỗ giảm. Chúng ta biết chắc điều gì, có thể diễn giải điều gì, đang giả thuyết điều gì, và cần kiểm tra ra sao trước khi thay đổi ngân sách hoặc sản phẩm?”

**Dữ liệu trong bài:** Toàn bộ số liệu, kỳ, phân khúc và thử nghiệm dưới đây là **fixture giả định để học tập**, không phải dữ liệu thực của một doanh nghiệp. Không có PRACTICE_CONTEXT bổ sung; SPECIAL_NOTE được giao là rỗng. Các tình huống phụ được đánh dấu độc lập, không cộng dồn với fixture chính. Mọi câu chuyện đều phải ghi rõ phạm vi và trạng thái bằng chứng.

## 1. Vì sao phải tách observation, interpretation và hypothesis?

### 1.1. Ba lớp thường bị gộp thành một câu

Giả sử dashboard cho thấy:

- Eligible sessions ở cả hai kỳ: **10.000**.
- Qualified bookings giảm từ **2.320** xuống **1.740**.
- Conversion rate giảm từ **23,2%** xuống **17,4%**.

Một câu kể vội:

> “Paid marketing làm conversion giảm vì đội Growth mua traffic kém chất lượng.”

Câu này nhảy qua nhiều bước. Dữ liệu chỉ cho biết conversion và cơ cấu nhóm thay đổi; chưa biết campaign, tracking, seasonality, app release hay hành vi khách hàng gây ra thay đổi.

Tách thành ba lớp:

| Lớp | Câu viết đúng với fixture | Mức được phép khẳng định |
| --- | --- | --- |
| **Observation** | “CR giảm 23,2%→17,4%, tức −5,8 điểm phần trăm; sessions giữ ở 10.000.” | **Trực tiếp tính được từ bảng** |
| **Interpretation** | “Tỷ trọng Paid tăng, và CR Paid thấp hơn Organic; thay đổi cơ cấu có thể giải thích một phần sụt giảm tổng.” | **Diễn giải số học có quy ước**, chưa phải nguyên nhân |
| **Hypothesis** | “Một thay đổi campaign/targeting đã tăng tỷ trọng Paid và làm thay đổi chất lượng traffic.” | **Cần kiểm tra** bằng campaign, tracking và thiết kế phù hợp |

Một giả thuyết tốt cần chỉ ra **cơ chế có thể quan sát**, dữ liệu có thể bác bỏ và cách phân biệt với các giả thuyết khác.

### 1.2. Năm khái niệm cần giữ riêng

1. **Observation — điều đã quan sát:** số đo, kỳ, scope, metric definition và dữ liệu nguồn.
2. **Interpretation — cách đọc kết quả:** mối liên hệ số học hoặc ý nghĩa kinh doanh hợp lý, có thể có nhiều cách diễn giải.
3. **Hypothesis — giả thuyết:** lời giải thích có cơ chế, điều kiện và dự đoán kiểm tra được.
4. **Prediction — dự đoán:** kết quả mong đợi trong một điều kiện/tương lai cụ thể; cần nói rõ model/assumptions và uncertainty.
5. **Causal conclusion — kết luận nhân quả:** phát biểu rằng can thiệp/thay đổi tạo ra kết quả so với counterfactual, dựa trên thiết kế và assumptions đủ mạnh.

**Tương quan, phân khúc, decomposition hoặc mô hình dự báo không tự nâng một interpretation thành causal conclusion.**

### 1.3. Ví dụ câu nào vượt quá dữ liệu?

| Phát biểu | Đánh giá | Lý do |
| --- | --- | --- |
| “CR giảm 5,8 pp giữa P0 và P1.” | **Observation** | Có tử số/mẫu số hai kỳ |
| “Bookings giảm 580 dù sessions không đổi.” | **Observation** | Đếm được từ fixture |
| “Paid share tăng từ 30% lên 60%.” | **Observation** | Tỷ trọng theo sessions |
| “Mix shift đóng góp −4,8 pp theo base-rate decomposition.” | **Accounting decomposition** | Đúng theo convention, không causal |
| “Paid traffic làm CR giảm.” | **Causal claim chưa được chứng minh** | Chưa có counterfactual |
| “Campaign mới đã thu hút người dùng ít nhu cầu.” | **Hypothesis** | Cần dữ liệu acquisition/intent và kiểm chứng |
| “Nếu không đổi gì, tuần tới CR sẽ là 17,4%.” | **Prediction chưa có model** | Baseline kỳ trước không đảm bảo tương lai |
| “Một test ngẫu nhiên cho thấy ITT +0,6 pp, CI còn chứa 0.” | **Experimental estimate** | Có thể ước lượng tác động theo design, còn uncertainty |

### 1.4. Quy tắc viết một câu chuyện đáng tin

**Nêu kết quả trước, sau đó nêu lý do nó quan trọng, rồi phân biệt bằng chứng với cách giải thích, cuối cùng đề xuất bước tiếp theo.**

Không mở đầu bằng một giả thuyết hấp dẫn rồi chọn chart để chứng minh nó. Nếu có nhiều cách giải thích, trình bày các lựa chọn cạnh tranh thay vì chỉ giữ câu chuyện mình thích.

## 2. Fixture thực hành: cùng quy mô sessions, conversion giảm

### 2.1. Kỳ và metric contract

Giả sử:

- **P0:** kỳ trước, đã hoàn chỉnh.
- **P1:** kỳ quan sát, đã hoàn chỉnh.
- Hai kỳ có **10.000 eligible sessions** mỗi kỳ.
- Một converting session có ít nhất một **qualified completed booking**; trong fixture, mỗi converting session chỉ tạo một booking.
- Channel Organic/Paid phân hoạch tất cả sessions, không overlap.
- CR = qualified converting sessions / eligible sessions.
- Channel được xác định tại thời điểm session start.

### 2.2. Bảng tổng

| Metric | P0 | P1 |
| --- | ---: | ---: |
| Eligible sessions | **10.000** | **10.000** |
| Qualified bookings / converting sessions | **2.320** | **1.740** |
| Conversion rate | **23,2%** | **17,4%** |

Tính:

\[
\Delta CR=17{,}4\%-23{,}2\%
=\boxed{-5{,}8\text{ điểm phần trăm (pp)}}.
\]

Relative change:

\[
\frac{17{,}4\%-23{,}2\%}{23{,}2\%}
\approx\boxed{-25\%}.
\]

Bookings:

\[
\Delta B=1740-2320=\boxed{-580\text{ bookings}}.
\]

Sessions không đổi. Vì vậy, trong fixture **quy mô cơ hội được đo bằng eligible sessions không đổi**, trong khi tỷ lệ hoàn tất và số booking giảm. Chưa biết tại sao.

### 2.3. Bảng phân khúc theo channel

| Kỳ | Channel | Eligible sessions | Qualified bookings | CR | Session share |
| --- | --- | ---: | ---: | ---: | ---: |
| **P0** | Organic | **7.000** | **1.960** | **28,0%** | **70,0%** |
| **P0** | Paid | **3.000** | **360** | **12,0%** | **30,0%** |
| **P0 total** | — | **10.000** | **2.320** | **23,2%** | **100%** |
| **P1** | Organic | **4.000** | **1.080** | **27,0%** | **40,0%** |
| **P1** | Paid | **6.000** | **660** | **11,0%** | **60,0%** |
| **P1 total** | — | **10.000** | **1.740** | **17,4%** | **100%** |

### 2.4. Những điều trực tiếp thấy được

- Tổng sessions **không đổi: 10.000→10.000**.
- Total bookings **giảm 580: 2.320→1.740**.
- Aggregate CR **giảm 5,8 pp: 23,2%→17,4%**.
- Organic sessions giảm **3.000**; Paid sessions tăng **3.000**.
- Organic share giảm **30 pp**; Paid share tăng **30 pp**.
- Organic CR giảm **1 pp**; Paid CR giảm **1 pp**.
- Organic bookings giảm **880**; Paid bookings tăng **300**.

Đây là **observation layer**. Câu “Paid tăng 300 bookings” và câu “Paid CR thấp hơn Organic” đều đúng, nhưng chưa đủ để nói Paid tốt hay xấu. Một kênh có volume lớn hơn nhưng efficiency thấp hơn có thể kéo rate tổng xuống, trong khi count riêng vẫn tăng.

### 2.5. Một bảng dữ liệu không nói được điều gì?

Bảng trên không cho biết:

- Campaign nào tạo ra thay đổi tỷ trọng.
- Attribution có đổi từ last-click sang another-touchpoint không.
- Traffic Paid mới có cùng intent/market/device với traffic P0 không.
- Có release/bug nào làm mất conversion event hay không.
- Có sự kiện, ngày nghỉ hoặc nguồn cung thay đổi giữa hai kỳ không.
- Việc tăng Paid có thay thế Organic hay tạo thêm demand mới.
- Nếu không có thay đổi, P1 sẽ ra sao trong cùng thời điểm.

Đó là các câu hỏi để xây **hypotheses**, không phải facts có thể thêm vào headline.

## 3. Phân rã để hiểu phần nào của biến động đến từ mix và phần nào từ within

### 3.1. Công thức tổng hợp

Với channel \(g\):

\[
r_t=\sum_g w_{t,g}r_{t,g},
\qquad
w_{t,g}=\frac{S_{t,g}}{S_t}.
\]

Thay đổi aggregate CR được phân rã theo quy ước **thay mix trước, cập nhật rate sau**:

\[
\Delta r
=\underbrace{\sum_g(w_{1,g}-w_{0,g})r_{0,g}}_{\mathrm{Mix}}
+\underbrace{\sum_gw_{1,g}(r_{1,g}-r_{0,g})}_{\mathrm{Within}}.
\]

### 3.2. Tính mix contribution

Organic share thay đổi \(0{,}40-0{,}70=-0{,}30\); Paid share thay đổi \(0{,}60-0{,}30=+0{,}30\).

\[
\mathrm{Mix}
=(-0{,}30)(0{,}28)
+(+0{,}30)(0{,}12)
=-0{,}084+0{,}036
=\boxed{-4{,}8\text{ pp}}.
\]

### 3.3. Tính within-rate contribution

Organic CR giảm 28%→27%; Paid giảm 12%→11%.

\[
\mathrm{Within}
=0{,}40(0{,}27-0{,}28)
+0{,}60(0{,}11-0{,}12)
=\boxed{-1{,}0\text{ pp}}.
\]

Đối soát:

\[
-4{,}8\text{ pp}+-1{,}0\text{ pp}
=\boxed{-5{,}8\text{ pp}}.
\]

### 3.4. Hai biểu diễn mix trả lời hai câu hỏi khác nhau

**Mix raw** tại rates P0:

| Channel | \(\Delta w\) | Rate P0 | Raw mix contribution |
| --- | ---: | ---: | ---: |
| Organic | −30 pp | 28% | **−8,4 pp** |
| Paid | +30 pp | 12% | **+3,6 pp** |
| **Total** | 0 | — | **−4,8 pp** |

Nếu muốn biểu diễn mỗi channel so với aggregate P0 \(r_0=23{,}2\%\), có thể center:

\[
\mathrm{CenteredMix}_g
=(w_{1,g}-w_{0,g})(r_{0,g}-r_0).
\]

| Channel | Tính toán | Centered mix |
| --- | --- | ---: |
| Organic | \((-0{,}30)(0{,}28-0{,}232)\) | **−1,44 pp** |
| Paid | \((+0{,}30)(0{,}12-0{,}232)\) | **−3,36 pp** |
| **Total** | — | **−4,80 pp** |

Hai cách cho **cùng tổng mix**, nhưng phân bổ đóng góp theo channel khác nhau. Centered mix nói nhóm có rate cao/thấp hơn aggregate baseline đóng góp ra sao theo convention. **Không cộng raw mix với centered mix**; cũng không gọi một con số channel là causal effect.

### 3.5. Booking count contribution kể chuyện khác CR

| Channel | Bookings P0 | Bookings P1 | Delta |
| --- | ---: | ---: | ---: |
| Organic | 1.960 | 1.080 | **−880** |
| Paid | 360 | 660 | **+300** |
| **Total** | **2.320** | **1.740** | **−580** |

Tỷ lệ thấp hơn của Paid và tỷ trọng Paid tăng là một lý do số học khiến CR aggregate giảm; Paid vẫn tạo nhiều bookings hơn. **Một câu chuyện chỉ dùng count** (“Paid mang thêm 300 bookings”) hoặc chỉ dùng rate (“Paid kéo CR xuống”) đều thiếu ngữ cảnh.

### 3.6. Phân rã booking counts trong từng channel

Với \(B=S\times r\), theo quy ước volume trước, rate sau:

**Organic:**

\[
(-3000)(0{,}28)+4000(0{,}27-0{,}28)
=-840-40=\boxed{-880}.
\]

**Paid:**

\[
(3000)(0{,}12)+6000(0{,}11-0{,}12)
=360-60=\boxed{+300}.
\]

Đây là phép phân bổ số học. Không thể suy rằng tăng 3.000 Paid sessions **gây ra** +360 booking so counterfactual; cũng không thể suy campaign tạo ra traffic đó là hiệu quả vì chưa biết chi phí/quality.

### 3.7. Cách viết câu chuyện sau decomposition

**Có thể viết:**

> “Aggregate CR giảm 5,8 pp. Theo decomposition dùng rates P0 và shares P1, thay đổi cơ cấu Organic/Paid đóng góp −4,8 pp, còn rate trong từng channel đóng góp −1,0 pp. Paid share tăng 30 pp trong khi CR Paid thấp hơn Organic; cần kiểm tra campaign mix và tracking trước khi xác định cơ chế.”

**Không nên viết:**

> “Paid gây ra 82,8% sụt giảm nên phải cắt ngân sách Paid.”

Tỷ lệ \(4,8/5,8\approx82,8\%\) chỉ là tỷ trọng **mix component trong decomposition cụ thể**; nó không chứng minh 82,8% nguyên nhân, không tính lợi nhuận và không đánh giá counterfactual nếu cắt Paid.

## 4. Evidence ladder: mỗi loại bằng chứng cho phép nói tới đâu?

### 4.1. Năm mức bằng chứng

| Loại bằng chứng | Ví dụ | Có thể nói | Chưa tự cho phép nói |
| --- | --- | --- | --- |
| **Descriptive** | CR P0 23,2%, P1 17,4% | CR đã giảm trong hai kỳ | Nguyên nhân giảm |
| **Segment association** | Paid share tăng cùng CR tổng giảm | Biến động gắn với thay đổi mix | Paid campaign gây giảm |
| **Accounting decomposition** | Mix−4,8 pp, within−1,0 pp | Phân bổ số học theo convention | Counterfactual causal effect |
| **Randomized experiment** | ITT treatment−control | Effect estimate cho eligible population theo design | Effect mọi thị trường/tương lai, nếu assumption sai |
| **Quasi-experimental** | DiD với nhóm đối chứng phù hợp | Causal estimate nếu identification assumptions hợp lý | Causal certainty không điều kiện |

### 4.2. Descriptive evidence

Descriptive evidence trả lời **đã đo thấy gì** trong phạm vi đã xác định. Nó cần:

- Metric contract.
- Numerator/denominator và grain.
- Kỳ, timezone, data maturity.
- Filters, exclusions và source.
- Kiểm tra reconciliation/duplicates.

Không có những điều này, câu “CR giảm” có thể chỉ phản ánh tracking version hoặc denominator bị thay.

### 4.3. Association và phân rã

Phân tích phân khúc cho thấy một pattern; regression có thể điều chỉnh covariates; decomposition có thể phân bổ tổng delta. Nhưng vẫn có thể còn:

- Confounding từ acquisition intent, price, market, device.
- Selection bias: ai trở thành Paid/New không ngẫu nhiên.
- Measurement bias: attribution/eligibility đổi.
- Reverse causality: một chiến dịch được tăng ngân sách **vì** conversion đã giảm.
- Simpson's paradox: aggregate và within-group trends đi ngược nhau.

### 4.4. Randomized experiment

Nếu người dùng eligible được phân ngẫu nhiên vào control/treatment, difference có thể ước lượng **intention-to-treat effect** theo protocol, khi:

- Randomization được thực thi đúng và assignment được giữ nhất quán.
- Không có interference đáng kể giữa các units, hoặc thiết kế xử lý cluster.
- Outcome được đo cùng cách, maturity như nhau.
- Attrition/missingness và noncompliance được xử lý đúng.
- Không optional stop/chọn metric sau khi xem kết quả.

Kết quả áp dụng trực tiếp cho **population, intervention và horizon đã thử**, không tự generalize mọi channel/market.

### 4.5. Quasi-experimental designs

Khi không randomize, có thể cân nhắc Difference-in-Differences, regression discontinuity, synthetic control, interrupted time series hoặc matching với giả định riêng. Cần nêu:

- Treatment/control và thời điểm intervention.
- Assumptions nhận dạng (ví dụ parallel trends trong DiD).
- Concurrent events, spillovers, selection và data revisions.
- Robustness/sensitivity checks.

**Trước–sau đơn thuần không tự là DiD hay causal estimate.**

## 5. Từ pattern đến giả thuyết có thể bác bỏ

### 5.1. Một giả thuyết phải có bốn phần

1. **Cơ chế:** điều gì được cho là xảy ra?
2. **Population/time:** ảnh hưởng tới ai, ở kỳ/điều kiện nào?
3. **Dự đoán quan sát được:** nếu cơ chế đúng, metric/log/segment nào thay đổi?
4. **Bằng chứng bác bỏ/phân biệt:** dữ liệu nào khiến giả thuyết yếu đi so với giải thích cạnh tranh?

Mẫu câu:

> “Nếu **[cơ chế]** xảy ra với **[population]** trong **[time window]**, ta kỳ vọng thấy **[measurable signature]**. Nếu **[evidence]** không xuất hiện hoặc giả thuyết cạnh tranh giải thích pattern tốt hơn, ta sẽ hạ mức tin tưởng.”

### 5.2. Cây giả thuyết cho fixture

| ID | Giả thuyết | Dấu hiệu dự đoán | Dữ liệu cần kiểm tra | Điều làm giả thuyết yếu đi |
| --- | --- | --- | --- | --- |
| **H1 — Traffic mix thực đổi** | Campaign/targeting làm Paid share tăng | Spend/impressions/clicks, source sessions, campaign start cùng thời điểm | Ad platform, UTM, finance spend, campaign plan | Paid share trong raw source không đổi; chỉ mapping dashboard đổi |
| **H2 — Intent/quality Paid đổi** | Traffic Paid P1 có intent khác P0 | Funnel drop, booking value/cancel/refund, new vs returning thay đổi | Cohort, landing page, device, downstream quality | Mix/intent covariates ổn định; conversion decline ở mọi source |
| **H3 — Tracking/attribution đổi** | Một thay đổi taxonomy hoặc event pipeline làm Paid share/CR sai | Unknown/reassigned share, event loss, duplicate, schema/deployment version | Raw events, data lineage, mapping release | Reconciliation raw logs xác nhận definitions bất biến |
| **H4 — Product friction** | Checkout/auth/payment friction tăng | Error rate/retry/latency tăng ở step/version liên quan | Funnel logs, release timeline, support | Không có thay đổi errors; controlled test không cải thiện |
| **H5 — External/seasonal supply** | Giá, availability, holiday hoặc market shift làm hành vi đổi | Availability, price, region, calendar, competitor events | Supply/pricing/calendar/market data | Các yếu tố ổn định hoặc đối chứng tương tự không đổi |

Các giả thuyết **có thể cùng đúng**. Ví dụ campaign đổi mix thật, đồng thời tracking mapping cũng đổi; cần kiểm tra riêng để không quy toàn bộ pattern cho một nguyên nhân.

### 5.3. Chọn kiểm tra có khả năng phân biệt

Không chỉ hỏi “có bằng chứng ủng hộ H1 không?”. Hãy hỏi **H1 và H3 dự đoán khác nhau ở đâu?**

| Kiểm tra | Nếu H1 (mix thực) | Nếu H3 (tracking đổi) |
| --- | --- | --- |
| Ad platform spend/clicks | Có thể thay đổi phù hợp campaign | Không nhất thiết đổi |
| Raw UTM/referrer trước mapping | Paid sessions thực tăng | Có thể không đổi |
| Mapping/taxonomy release | Có thể không đổi | Có version change đáng chú ý |
| Recompute từ raw events theo cùng rule | Vẫn thấy mix shift | Có thể làm pattern giảm/mất |
| Downstream customer quality | Có thể khác cohort | Có thể không đổi nếu chỉ lỗi nhãn |

**Ưu tiên kiểm tra phân biệt được nhiều giả thuyết**, thay vì chỉ lấy thêm một chart có cùng dữ liệu tổng hợp.

### 5.4. Đặt thứ tự kiểm tra

Một thứ tự hợp lý:

1. **Data integrity trước:** metric definitions, source completeness, dedup, attribution.
2. **Thời điểm thay đổi:** releases, campaigns, pricing, seasonality.
3. **Cơ chế funnel:** event step, failure/retry, latency.
4. **Chất lượng business outcome:** cancellation, refunds, AOV, margin.
5. **Causal test:** nếu can thiệp an toàn và có câu hỏi đủ cụ thể, randomize/holdout.

Không chạy thử nghiệm sản phẩm trên một metric đang bị tracking sai mà chưa khôi phục đo lường; kết quả test khi đó khó diễn giải.

## 6. Viết story theo trình tự giúp người đọc hiểu

### 6.1. Decision-first story arc

Một bản kể chuyện ngắn có thể theo sáu nhịp:

1. **Decision/question:** người nghe cần quyết định điều gì?
2. **Headline finding:** phát hiện quan trọng nhất là gì, có đơn vị?
3. **Evidence:** số liệu, kỳ, mẫu số, phân nhóm và nguồn.
4. **Interpretation:** pattern có thể có nghĩa gì, cách decomposition nào được dùng?
5. **Uncertainty/hypotheses:** điều gì chưa biết, những giải thích cạnh tranh?
6. **Next step:** kiểm tra gì, ai làm, khi nào review, điều kiện dừng/ra quyết định?

Không cần mọi slide đều lặp sáu phần; nhưng cả câu chuyện phải có đủ để người nghe **không nhầm quan sát với giải thích**.

### 6.2. Headline là kết luận có bằng chứng

| Headline yếu | Headline tốt hơn |
| --- | --- |
| “Paid performance” | “Paid share tăng 30 pp trong khi CR tổng giảm 5,8 pp” |
| “Conversion is bad” | “CR giảm 23,2%→17,4% (−5,8 pp) trên cùng 10.000 sessions” |
| “Marketing caused the decline” | “Mix shift giải thích −4,8 pp theo decomposition; nguyên nhân campaign chưa được xác định” |
| “Need more analysis” | “Đối soát raw UTM với taxonomy release để phân biệt traffic shift thật và mapping change” |

Một headline nên **nói insight**, không chỉ tên chủ đề. Nhưng nó phải giữ giới hạn bằng chứng ngay trong câu.

### 6.3. Một slide — một ý chính

- **Title:** kết luận hoặc câu hỏi rõ.
- **Subtitle:** population, period, metric và baseline.
- **Visual:** một biểu đồ/ bảng hỗ trợ claim.
- **Annotation:** điểm cần chú ý, không che uncertainty.
- **Footnote:** định nghĩa, source, n, window, assumptions.
- **Takeaway/action:** điều người nghe nên cân nhắc tiếp.

Nếu có ba biểu đồ để chứng minh ba câu chuyện khác nhau, thường nên tách thành ba slide hoặc một trang overview cộng drill-down; đừng ép tất cả vào một hình nhiều trục.

### 6.4. Kể chuyện theo đối tượng

| Audience | Cần biết | Tránh |
| --- | --- | --- |
| **CEO/Leadership** | Tác động kinh doanh, quyết định cần xin, rủi ro, confidence | SQL internals, 20 KPI không có ưu tiên |
| **Product** | Funnel, segments, experience, experiment/next test | Chỉ đưa revenue mà không có hành vi |
| **Growth/Marketing** | Channel mix, spend, incrementality, CAC/quality | Đổ lỗi channel theo conversion đơn lẻ |
| **Finance** | Net contribution, cost, cash timing, sensitivity | Gọi GBV là profit |
| **Engineering/Data** | Metric contract, event lineage, errors, version, reproduction | “Dashboard sai” không có sample/trace |
| **Operations/Support** | Booking quality, cancellations, failure types, owner | P-value không liên quan vận hành |

Storytelling là **đổi trọng tâm theo câu hỏi**, không đổi sự thật để chiều người nghe.

## 7. Chọn biểu đồ phù hợp với câu hỏi của câu chuyện

### 7.1. Chart selection theo claim

| Câu hỏi | Biểu đồ phù hợp | Thông tin phải đi kèm |
| --- | --- | --- |
| CR thay đổi theo thời gian? | Line chart theo kỳ | Period, actual, baseline, target, n |
| Nhóm nào đóng góp bookings? | Bar chart theo count | Numerator và group scope |
| Mix channel thay đổi? | 100% stacked bar hoặc paired share bars | Sessions và share từng kỳ |
| Rate từng nhóm thay đổi? | Dot/dumbbell chart | Rate, denominator, period |
| Mix/within phân rã ra sao? | Waterfall theo **pp** | Convention, reference rates/shares |
| Funnel rơi ở đâu? | Funnel bars | Denominator mỗi step, eligible population |
| Bất định estimate? | Point estimate + interval/forest plot | Method, sample size, assumptions |
| Hai metric khác đơn vị? | Small multiples | Axis riêng, units rõ |

### 7.2. Chart không được vượt claim

- **Line chart** cho thấy trend, không chứng minh một release gây ra điểm gãy.
- **Stacked bars** cho thấy composition, không tự giải thích vì sao composition đổi.
- **Waterfall** phân bổ số học theo convention, không phải causal impact.
- **Scatter plot** cho thấy association, không chứng minh hướng tác động.
- **Funnel chart** cho thấy số/ tỷ lệ qua bước, nhưng nếu người dùng có thể đi đường khác, denominator và pathway phải định nghĩa.
- **Confidence interval** phản ánh uncertainty theo phương pháp, không bảo đảm model không bias.

### 7.3. Tránh chart gây hiểu lầm

1. Trục y bị cắt khiến biến động nhỏ trông rất lớn.
2. Không có đơn vị hoặc sample size.
3. Trộn counts, pp, VND trên một axis.
4. So sánh nhóm có denominators khác xa nhưng chỉ hiển thị percentages.
5. Xếp hạng hàng chục phân khúc, làm người xem tưởng rank1 chắc chắn tốt nhất.
6. Dùng màu đỏ/xanh duy nhất để truyền đạt tốt/xấu; không có label hoặc pattern.
7. 3D chart, dual axes tùy ý, quá nhiều legend.
8. Chỉ chọn khoảng thời gian có kết quả ủng hộ câu chuyện.

### 7.4. Khi nào dùng table thay chart?

Dùng bảng nếu người đọc cần:

- Exact numerator/denominator.
- Nhiều đơn vị hoặc nhiều mốc baseline.
- Kiểm tra reconciliation.
- Nhìn những giá trị gần nhau không dễ đọc bằng màu.
- So assumptions, evidence level và owner.

Chart tạo **pattern recognition**; table tạo **auditability**. Một báo cáo quan trọng thường cần cả hai.

## 8. Nói đúng mức chắc chắn: từ số liệu đến ngôn ngữ

### 8.1. Động từ gắn với bằng chứng

| Cách viết | Mức bằng chứng cần |
| --- | --- |
| “Quan sát thấy”, “được ghi nhận” | Descriptive metric có scope |
| “Tăng/giảm”, “cao hơn/thấp hơn” | So sánh có baseline/đơn vị rõ |
| “Đi cùng”, “có liên hệ”, “tương quan với” | Association analysis |
| “Đóng góp theo decomposition” | Công thức và convention được nêu |
| “Dự kiến”, “dự báo” | Forecast assumptions/model + interval |
| “Ước lượng effect trong thử nghiệm” | Randomized/causal design phù hợp |
| “Làm tăng”, “gây ra”, “dẫn đến” | Causal identification và assumptions |
| “Chắc chắn”, “chứng minh tuyệt đối” | Hầu như không thích hợp với dữ liệu thực tế |

### 8.2. Những từ nên tránh nếu không có bằng chứng

| Từ/cụm | Rủi ro | Cách thay thế |
| --- | --- | --- |
| “Do” / “gây ra” | Gán causal effect từ correlation | “đi cùng”, “có thể liên quan”, “giả thuyết” |
| “Chứng minh” | Quá mạnh với descriptive analysis | “cho thấy trong phạm vi quan sát” |
| “Chắc chắn sẽ” | Không thể hiện uncertainty | “dự kiến dưới assumptions” |
| “Thất bại” | Quy trách nhiệm khi chưa biết scope | “chưa đạt target”, “cần điều tra” |
| “Tốt hơn” | Không nói metric/guardrail | “CR cao hơn nhưng cancellation cũng cao hơn” |
| “Đóng góp X% nguyên nhân” | Nhầm decomposition share với causal share | “mix component chiếm X% delta theo convention” |
| “Không có tác động” | Không significant ≠ effect zero | “chưa đủ bằng chứng về effect khác 0; interval...” |

### 8.3. Uncertainty không chỉ là p-value

Một câu chuyện có thể cần nêu:

- **Measurement uncertainty:** tracking, dedup, taxonomy, missing events.
- **Sampling uncertainty:** sample size, clustering, selection.
- **Model uncertainty:** forecast specification, calibration, drift.
- **Causal uncertainty:** confounding, interference, counterfactual.
- **Business uncertainty:** cost, marginal value, operational feasibility.
- **External uncertainty:** seasonality, competitor, supply, policy.

Không nên gói tất cả thành “confidence 95%”. Confidence interval của một estimate không bao phủ tự động mọi measurement bias, model misspecification và causal confounding.

### 8.4. Không significant không đồng nghĩa không effect

Nếu experiment estimate +0,6 pp với CI95% [−0,92; +2,12] pp:

- Dữ liệu **chưa đủ để khẳng định uplift dương ở mức 5% hai phía** theo cách kiểm định tương ứng.
- CI vẫn chứa những effect âm nhỏ và positive effects đến khoảng +2,12 pp.
- Không được viết “treatment không có tác động”.
- Cũng không được viết “treatment đã tăng conversion 0,6 pp chắc chắn”.

Để ra quyết định cần xét **interval, break-even effect, guardrails, sample plan và cost of delay**.

### 8.5. Đặt uncertainty ngay cạnh claim

Không đặt footnote “kết quả chỉ mang tính tham khảo” sau một headline khẳng định tuyệt đối. Hãy ghi trực tiếp:

> “Mix shift giải thích −4,8 pp trong decomposition theo rates P0; điều này chưa xác định campaign là nguyên nhân.”

Hoặc:

> “Thử nghiệm ước lượng ITT +0,6 pp, nhưng CI95% [−0,92; +2,12] còn chứa 0; cần thêm bằng chứng trước rollout diện rộng.”

## 9. Tình huống thử nghiệm: khi nào câu chuyện được phép tiến xa hơn?

### 9.1. Bộ số A/B độc lập với fixture P0/P1

Giả sử một thử nghiệm ngẫu nhiên riêng:

| Arm | Eligible users assigned | Activated in 7 days | Rate |
| --- | ---: | ---: | ---: |
| Control | **5.000** | **900** | **18,0%** |
| Treatment | **5.000** | **930** | **18,6%** |

ITT point estimate:

\[
\widehat{\tau}=18{,}6\%-18{,}0\%
=\boxed{+0{,}6\text{ pp}}.
\]

Với giả định Bernoulli độc lập:

\[
\mathrm{SE}
=\sqrt{\frac{0{,}18(1-0{,}18)}{5000}
+\frac{0{,}186(1-0{,}186)}{5000}}
\approx0{,}00773
=0{,}773\text{ pp}.
\]

Wald 95% interval xấp xỉ:

\[
0{,}6\pm1{,}96(0{,}773)
=\boxed{[-0{,}92;\,+2{,}12]\text{ pp}}.
\]

Đây là **số liệu giả định độc lập**, không phải kết quả từ fixture channel. Point estimate dương, nhưng uncertainty còn rộng và interval chứa 0. Nếu trial thực được randomize đúng, estimate có thể hỗ trợ causal interpretation trong **eligible population đã randomize**, nhưng cần kiểm tra randomization, sample ratio, maturity, missing outcomes, interference và protocol.

### 9.2. Câu chuyện trước và sau khi có experiment

**Trước experiment:**

> “CR giảm trong hai kỳ và Paid share tăng. Một giả thuyết là traffic quality/mix thay đổi; chúng tôi sẽ đối soát raw source và funnel trước khi can thiệp.”

**Sau experiment giả định:**

> “Trong thử nghiệm user-level, treatment có ITT point estimate +0,6 pp so control, nhưng CI95% [−0,92;+2,12] pp chứa 0. Kết quả chưa đủ để kết luận uplift dương; cần cân nhắc thêm sample hoặc thay đổi thiết kế, đồng thời theo dõi guardrails.”

Không dùng A/B result để giải thích ngược toàn bộ P0/P1 decline nếu experiment đo một population, intervention hoặc time horizon khác.

### 9.3. Khi nào được dùng từ “tác động”?

Nếu randomized trial đúng thiết kế, có thể viết:

> “Trong eligible users được phân ngẫu nhiên, treatment được ước lượng làm tăng 7-day activation ITT **0,6 pp**, với CI95% [−0,92;+2,12] pp.”

Nhưng phải ghi **ước lượng** và uncertainty. Tránh “treatment làm tăng chính xác 0,6 pp cho mọi khách hàng”. Generalization ra ngoài trial cần thêm assumptions hoặc replication.

### 9.4. Phân biệt causal effect và business effect

Ngay cả khi trial xác nhận CR tăng, chưa đủ để kết luận lợi ích kinh doanh ròng:

- Cancellation/refund có thể tăng.
- Average booking value hoặc contribution margin có thể giảm.
- Chi phí messaging/support/infra có thể vượt giá trị.
- Tác động retention 30 ngày chưa chín.
- Treatment có thể chỉ hiệu quả ở một segment nhỏ.

Story cần nêu **primary effect và guardrails**, sau đó nối với **business outcome** theo cửa sổ đo phù hợp.

## 10. Tạo câu chuyện có thể kiểm chứng bằng một claim ledger

### 10.1. Bốn cột cho mỗi claim

| Claim | Evidence | Status | Next check |
| --- | --- | --- | --- |
| CR giảm 5,8 pp | B/S P0 và P1 | Observed | Verify metric contract |
| Paid share tăng 30 pp | Sessions theo channel | Observed | Raw UTM/spend reconciliation |
| Mix đóng góp −4,8 pp | Base-rate decomposition | Accounting | Validate stable channel mapping |
| Campaign tạo traffic kém chất lượng | Chưa có direct evidence | Hypothesis | Campaign cohort/downstream quality |
| Treatment tăng CR | A/B estimate +0,6 pp, CI chứa0 | Inconclusive estimate | More sample/replication |

Claim ledger giúp người viết **không vô tình nâng một dòng giả thuyết thành một dòng sự thật** khi chuyển từ notebook sang slide.

### 10.2. Evidence status vocabulary

- **Observed / verified:** kiểm tra được trong nguồn dữ liệu và scope đã mô tả.
- **Derived:** phép tính từ những số liệu đã xác minh, ví dụ pp change/decomposition.
- **Associated:** pattern quan sát liên hệ nhưng không có identification.
- **Hypothesis:** giải thích có thể kiểm tra.
- **Predicted:** output mô hình, phụ thuộc assumptions.
- **Experimentally estimated:** effect estimate theo design ngẫu nhiên.
- **Not identified:** chưa có thiết kế/giả định để xác định causal effect.
- **Unknown / unavailable:** thiếu dữ liệu hoặc chưa mature.

### 10.3. Mỗi headline cần một audit trail

Khi người nghe hỏi “con số này từ đâu?”, analyst nên có:

1. Metric ID và version.
2. Source table/event definitions.
3. Grain, numerator, denominator, filters.
4. Timezone, period, as-of, maturity.
5. Code/query và transformation logic.
6. Baseline/weighting/decomposition convention.
7. Sample size và uncertainty method.
8. Known limitations, corrections và owner.

Nếu không truy được các thông tin này, headline cần hạ mức certainty hoặc tạm không xuất bản.

## 11. Viết headline, annotation và lời kể theo mức bằng chứng

### 11.1. Mẫu headline có cấu trúc

Một headline có thể theo công thức:

> **[Metric] [đã thay đổi bao nhiêu] trong [population/kỳ], so với [reference]; [diễn giải thận trọng] và [điều cần kiểm tra].**

Ví dụ cho fixture:

> “Session-to-booking CR giảm **5,8 pp** từ P0 sang P1 trên **10.000 eligible sessions mỗi kỳ**; thay đổi mix Organic/Paid đóng góp **−4,8 pp theo decomposition**, cần đối soát campaign và tracking trước khi kết luận nguyên nhân.”

Headline này không đổ lỗi và không giấu thông tin quan trọng.

### 11.2. Viết annotation cho chart

Annotation nên nêu:

- Mốc thời gian có ý nghĩa: campaign start, app release, policy change.
- Điều quan sát: “Paid share 30%→60%”.
- Điều không được suy ra: “Không chứng minh campaign làm CR giảm”.
- Mốc mẫu số/nguồn: “10.000 sessions mỗi kỳ; channel mapping v1”.

Nếu release xảy ra cùng thời điểm CR giảm, chỉ ghi **“release occurred at the same time”**. Muốn nói release liên quan đến drop cần log/funnel/experiment hoặc evidence khác.

### 11.3. Mẫu một đoạn executive summary

**Kết quả → ý nghĩa → giới hạn → hành động:**

> “CR đặt chỗ giảm từ 23,2% xuống 17,4% (−5,8 pp) trong hai kỳ có cùng 10.000 eligible sessions. Paid share tăng từ 30% lên 60%; decomposition theo rates P0 và shares P1 phân bổ −4,8 pp cho mix và −1,0 pp cho within-channel rate. Đây là mô tả và phân rã số học, chưa xác định campaign hoặc sản phẩm là nguyên nhân; tracking, acquisition intent và funnel changes vẫn là các giải thích cạnh tranh. Đề nghị đối soát raw source/mapping và event logs trước, sau đó thiết kế kiểm chứng nếu phát hiện một cơ chế can thiệp an toàn.”

### 11.4. Mẫu nói trong cuộc họp

1. “Đây là điều chúng ta quan sát được.”
2. “Đây là phép tính và quy ước dùng để phân rã.”
3. “Đây là cách diễn giải phù hợp với pattern hiện tại.”
4. “Đây là điều chúng ta chưa thể kết luận.”
5. “Đây là dữ liệu tiếp theo có thể phân biệt các giả thuyết.”
6. “Đây là quyết định cần người sở hữu phê duyệt.”

Nếu người nghe hỏi “vậy nguyên nhân là gì?”, có thể trả lời: **“Hiện chưa xác định. Pattern cho thấy mix là thành phần lớn trong phân rã, nhưng để kết luận nguyên nhân campaign cần xác minh source/mapping và counterfactual.”** Một câu trả lời có giới hạn là dấu hiệu phân tích tốt, không phải yếu kém.

## 12. Storytelling trong bối cảnh dữ liệu không hoàn hảo

### 12.1. Missing data và unknown categories

Không được tự động loại “Unknown channel” khỏi denominator chỉ vì khó kể chuyện. Hãy hiển thị:

- Tỷ lệ Unknown và số sessions.
- Có đổi so với kỳ trước không?
- Mapping/source missingness có thể giải thích pattern không?
- Phần unknown có đủ lớn để thay đổi conclusion không?

Nếu 30% sessions chưa phân loại channel, câu “Paid share tăng từ 30% lên 60%” có thể không đáng tin nếu mẫu số chỉ là phần đã gán channel. Phải ghi rõ **share of classified sessions** hay **share of all eligible sessions**.

### 12.2. Outliers và chọn cửa sổ

Một ngày traffic spike có thể kéo cả tuần; nếu loại ngày đó, phải có **quy tắc loại được định trước** hoặc ghi sensitivity. Không loại ngày bất lợi chỉ vì nó phá headline.

Story nên cho biết:

- Kết quả full-period.
- Sensitivity với outlier nếu có cơ sở.
- Lý do và policy của exclusions.
- Kết luận có đổi khi dùng scope khác không.

### 12.3. Small sample và segment ranking

Rate 100% từ 1/1 không có độ chắc chắn tương đương 100% từ 10.000/10.000. Khi kể theo segment:

- Hiển thị numerator/denominator.
- Đặt minimum sample threshold.
- Nêu uncertainty hoặc suppress nhóm quá nhỏ theo privacy policy.
- Tách exploratory slice khỏi confirmatory result.
- Kiểm soát multiple comparisons khi quét nhiều nhóm.

Không kể “top performing segment” từ một sample nhỏ mà không có caveat.

### 12.4. Simpson's paradox và thay đổi aggregate

Aggregate có thể giảm dù một số nhóm tăng, hoặc aggregate tăng trong khi từng nhóm giảm, do cơ cấu population thay đổi. Vì thế câu chuyện cần có:

- Tổng population và rate.
- Segment shares và segment rates.
- Reconciliation giữa aggregate và weighted segments.
- Một decomposition được định nghĩa trước.

**Không chọn một cấp segmentation thuận với headline rồi bỏ qua cấp còn lại.**

### 12.5. Forecast không phải observation

Một dự báo CR tuần sau 18% phải có:

- Model/version, training window, forecast origin.
- Prediction interval hoặc uncertainty.
- Assumptions về traffic mix, seasonality, interventions.
- Actual-versus-forecast monitoring sau khi kỳ kết thúc.

Không đưa forecast vào chart actual mà không phân biệt nét/màu/legend. Khi actual thấp hơn forecast, đó là **forecast error**, không tự là bằng chứng của một nguyên nhân mới.

## 13. Từ story đến kế hoạch kiểm tra

### 13.1. Bảng phân biệt giả thuyết cạnh tranh

| Giả thuyết | Metric chính để kiểm tra | Phân khúc/cắt dữ liệu | Thiết kế tiếp theo |
| --- | --- | --- | --- |
| **Traffic mix thực đổi** | Spend, eligible sessions, raw source share | Campaign/channel/market | Reconcile source; matched analysis |
| **Paid intent đổi** | Landing→booking funnel, quality, cancel/refund | Campaign, new/returning, device | Cohort comparison; randomized audience/landing test |
| **Tracking đổi** | Event completeness, duplicate, mapping versions | Source, app version, event schema | Raw event audit/recompute |
| **Product friction** | Step success, error, retry, latency | App version/device/step | Safe randomized flow experiment |
| **Seasonality/supply** | Availability, price, calendar, demand | Market/category/day | Matched calendar, time-series controls |

### 13.2. Định nghĩa trước success criteria

Nếu kiểm tra product friction bằng thử nghiệm:

- **Primary outcome:** qualified booking conversion trong cửa sổ định trước.
- **Randomization unit:** user hoặc session, chọn theo interference/behavior.
- **Eligible population:** xác định trước, không đổi sau khi nhìn outcome.
- **Control/treatment:** khác nhau đúng can thiệp được nêu.
- **Maturity:** outcome window và ingestion buffer.
- **Guardrails:** cancel/refund/payment errors, support, fraud.
- **Sample size/power:** dựa trên baseline và minimum detectable effect.
- **Stopping rule:** fixed horizon hoặc sequential method được thiết kế trước.
- **Analysis:** ITT primary; treatment-on-treated chỉ bổ sung khi assumptions hợp lý.

Không cần A/B cho mọi câu hỏi. Tracking bug có thể xác minh bằng logs; supply shortage có thể cần operations audit; campaign effect có thể cần holdout/geo experiment; chọn design theo cơ chế và quyết định.

### 13.3. Bảng hành động có owner

| Ưu tiên | Việc làm | Evidence/deliverable | Owner ví dụ |
| --- | --- | --- | --- |
| **P0** | Đối soát raw channel source và taxonomy | Raw UTM/referrer, mapping version, unknown share | Data Engineering |
| **P0** | Xác minh eligible sessions và booking events | Event completeness, dedup, attribution window | Analytics Engineering |
| **P1** | Kiểm tra campaign audience/landing changes | Spend, audience, campaign start, downstream quality | Growth |
| **P1** | Kiểm tra checkout/payment funnel | Step drop-off, retry, error, release logs | Product/Engineering |
| **P1** | Đánh giá booking quality | Cancellation, refund, support, margin | Operations/Finance |
| **P2** | Thiết kế thử nghiệm nếu cơ chế được xác nhận | Protocol, sample size, guardrails, owner | Experimentation/Product |

Priority P0/P1/P2 là thứ tự công việc minh họa; không phải nhãn kỳ dữ liệu hoặc kết quả bằng chứng.

### 13.4. Quyết định theo điều kiện

Một khuyến nghị có thể viết:

> “Tạm thời **chưa điều chỉnh ngân sách channel chỉ từ conversion rate**. Nếu raw source xác nhận Paid share tăng thật, phân tích thêm audience/landing và quality theo cohort; nếu tracking mapping thay đổi, restate dữ liệu trước khi đánh giá campaign. Nếu funnel logs xác nhận friction sản phẩm và có phương án an toàn, đăng ký thử nghiệm user-level với primary conversion cùng guardrails cancellation/payment. Review lại sau khi dữ liệu outcome mature.”

Đây là một **decision path có điều kiện**, không phải né tránh đưa ra khuyến nghị. Nó nêu rõ điều gì sẽ làm thay đổi quyết định.




## 14. Thực hành Python: tái lập observation và decomposition

Các khối Python dùng **Python 3, pandas, NumPy và matplotlib**. Dữ liệu được khai báo ngay trong bài; không cần file ngoài. Chạy theo thứ tự trong một Python session. Đây là ví dụ hướng dẫn, chưa được thực thi trong quy trình soạn.

### 14.1. Tạo fixture

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

data = pd.DataFrame([
    ("P0", "Organic", 7000, 1960),
    ("P0", "Paid",    3000,  360),
    ("P1", "Organic", 4000, 1080),
    ("P1", "Paid",    6000,  660),
], columns=[
    "period", "channel", "eligible_sessions", "bookings"
])
data["cr"] = data["bookings"] / data["eligible_sessions"]

assert len(data) == 4
assert not data.duplicated(["period", "channel"]).any()
assert data[["period", "channel", "eligible_sessions", "bookings"]].notna().all().all()
assert data["eligible_sessions"].gt(0).all()
assert data["bookings"].ge(0).all()
assert data["bookings"].le(data["eligible_sessions"]).all()

totals = (
    data.groupby("period")[["eligible_sessions", "bookings"]]
    .sum()
    .sort_index()
)
totals["cr"] = totals["bookings"] / totals["eligible_sessions"]
assert totals.loc["P0", "eligible_sessions"] == 10000
assert totals.loc["P1", "eligible_sessions"] == 10000
assert totals.loc["P0", "bookings"] == 2320
assert totals.loc["P1", "bookings"] == 1740
assert np.isclose(totals.loc["P0", "cr"], .232)
assert np.isclose(totals.loc["P1", "cr"], .174)
print(data.to_string(index=False))
print(totals.to_string())
~~~

### 17.5. A/B estimate và khoảng Wald minh họa

~~~r
trial <- data.frame(
  arm=c("Control","Treatment"),
  assigned=c(5000,5000),
  activated=c(900,930),
  stringsAsFactors=FALSE
)
trial$rate <- trial$activated/trial$assigned
p0 <- trial$rate[trial$arm=="Control"]
p1 <- trial$rate[trial$arm=="Treatment"]
n0 <- trial$assigned[trial$arm=="Control"]
n1 <- trial$assigned[trial$arm=="Treatment"]
itt <- p1-p0
se <- sqrt(p0*(1-p0)/n0+p1*(1-p1)/n1)
ci <- c(itt-1.96*se,itt+1.96*se)

stopifnot(
  all(trial$assigned==5000),
  abs(itt-.006)<1e-12,
  se>.007 && se<.008,
  ci[1]>(-.010) && ci[1]<(-.008),
  ci[2]>.020 && ci[2]<.022
)
print(c(
  ITT_uplift_pp=100*itt,
  SE_pp=100*se,
  CI95_lower_pp=100*ci[1],
  CI95_upper_pp=100*ci[2]
))
~~~

Khoảng Wald là ví dụ dưới giả định hai arm Bernoulli độc lập. Trong thử nghiệm thật phải kiểm tra randomization, sample ratio, user-level clustering, maturity, missingness và protocol trước khi dùng interval trong story.

### 17.6. Biểu đồ cơ bản với base R

~~~r
plot(
  1:2, 100*totals$cr,
  type="b", pch=19, xaxt="n",
  xlab="Period", ylab="Conversion rate (%)",
  main="Aggregate CR P0 to P1"
)
axis(1,at=1:2,labels=c("P0","P1"))
grid()
~~~

~~~r
plot(
  1:2, c(.28,.27)*100,
  type="b", pch=19, ylim=c(0,32),
  xaxt="n", xlab="Period", ylab="CR (%)",
  main="CR by channel"
)
lines(1:2,c(.12,.11)*100,type="b",pch=17)
axis(1,at=1:2,labels=c("P0","P1"))
legend(
  "topright",
  legend=c("Organic","Paid"),
  pch=c(19,17), lty=1, bty="n"
)
grid()
~~~

~~~r
shares <- rbind(
  P0=c(.70,.30),
  P1=c(.40,.60)
)
barplot(
  t(shares)*100,
  beside=FALSE,
  names.arg=c("P0","P1"),
  ylab="Share of eligible sessions (%)",
  main="Channel composition",
  legend.text=c("Organic","Paid")
)
~~~

Ba biểu đồ trả lời ba câu hỏi khác nhau: aggregate trend, within-channel rates và channel composition. Không dùng một chart duy nhất để khẳng định campaign gây giảm CR.

### 14.2. Viết observation với đơn vị

~~~python
p0 = totals.loc["P0"]
p1 = totals.loc["P1"]

delta_bookings = int(p1["bookings"] - p0["bookings"])
delta_cr_pp = 100 * (p1["cr"] - p0["cr"])
relative_cr_change_pct = (
    100 * (p1["cr"] - p0["cr"]) / p0["cr"]
)

assert delta_bookings == -580
assert np.isclose(delta_cr_pp, -5.8)
assert np.isclose(relative_cr_change_pct, -25.0)

observation = {
    "eligible_sessions_P0": int(p0["eligible_sessions"]),
    "eligible_sessions_P1": int(p1["eligible_sessions"]),
    "bookings_P0": int(p0["bookings"]),
    "bookings_P1": int(p1["bookings"]),
    "bookings_delta": delta_bookings,
    "CR_P0_pct": 100 * p0["cr"],
    "CR_P1_pct": 100 * p1["cr"],
    "CR_delta_pp": delta_cr_pp,
    "CR_relative_change_pct": relative_cr_change_pct,
}
print(observation)
~~~

**Cách viết tự động từ dictionary phải vẫn giữ unit**. Tránh một trường delta = -5.8 mà không nói đó là pp; người dùng có thể hiểu là −5,8% tương đối.

### 14.3. Tính share, within và direct group contribution

~~~python
wide = data.pivot(
    index="channel",
    columns="period",
    values=["eligible_sessions", "bookings", "cr"]
).sort_index()

seg = pd.DataFrame({
    "channel": wide.index,
    "S0": wide[("eligible_sessions", "P0")].to_numpy(),
    "S1": wide[("eligible_sessions", "P1")].to_numpy(),
    "B0": wide[("bookings", "P0")].to_numpy(),
    "B1": wide[("bookings", "P1")].to_numpy(),
})
seg["w0"] = seg["S0"] / seg["S0"].sum()
seg["w1"] = seg["S1"] / seg["S1"].sum()
seg["r0"] = seg["B0"] / seg["S0"]
seg["r1"] = seg["B1"] / seg["S1"]
seg["delta_w"] = seg["w1"] - seg["w0"]
seg["delta_r"] = seg["r1"] - seg["r0"]
seg["delta_bookings"] = seg["B1"] - seg["B0"]

assert list(seg["channel"]) == ["Organic", "Paid"]
assert np.allclose(seg["w0"], [.7, .3])
assert np.allclose(seg["w1"], [.4, .6])
assert np.allclose(seg["r0"], [.28, .12])
assert np.allclose(seg["r1"], [.27, .11])
assert seg["delta_bookings"].tolist() == [-880, 300]
print(seg.round(5).to_string(index=False))
~~~

### 14.4. Phân rã đúng tổng

~~~python
R0 = float((seg["w0"] * seg["r0"]).sum())
R1 = float((seg["w1"] * seg["r1"]).sum())
seg["mix_raw"] = seg["delta_w"] * seg["r0"]
seg["within"] = seg["w1"] * seg["delta_r"]
seg["direct_rate_delta"] = (
    seg["w1"]*seg["r1"] - seg["w0"]*seg["r0"]
)
seg["mix_centered"] = seg["delta_w"] * (seg["r0"]-R0)

mix_raw = float(seg["mix_raw"].sum())
within = float(seg["within"].sum())
centered_mix = float(seg["mix_centered"].sum())

assert np.isclose(R0, .232)
assert np.isclose(R1, .174)
assert np.isclose(mix_raw, -.048)
assert np.isclose(within, -.010)
assert np.isclose(mix_raw+within, R1-R0)
assert np.isclose(centered_mix, mix_raw)
assert np.allclose(
    seg["mix_raw"]+seg["within"],
    seg["direct_rate_delta"]
)
assert np.allclose(
    100*seg["mix_raw"].to_numpy(), [-8.4, 3.6]
)
assert np.allclose(
    100*seg["mix_centered"].to_numpy(), [-1.44, -3.36]
)
print({
    "mix_raw_pp": 100*mix_raw,
    "within_pp": 100*within,
    "centered_mix_total_pp": 100*centered_mix,
    "total_CR_change_pp": 100*(R1-R0),
})
~~~

Nếu đổi order decomposition, interaction sẽ được phân bổ khác. Không cộng mix raw với centered mix, và không lấy centered contribution từng nhóm làm causal effect.

### 14.5. Tính volume/rate bridge cho từng channel

~~~python
seg["volume_effect_bookings"] = (
    (seg["S1"]-seg["S0"]) * seg["r0"]
)
seg["rate_effect_bookings"] = (
    seg["S1"] * (seg["r1"]-seg["r0"])
)
assert np.allclose(
    seg["volume_effect_bookings"]+
    seg["rate_effect_bookings"],
    seg["delta_bookings"]
)
assert np.allclose(
    seg["volume_effect_bookings"], [-840, 360]
)
assert np.allclose(
    seg["rate_effect_bookings"], [-40, -60]
)
assert np.isclose(seg["delta_bookings"].sum(), -580)
print(seg[[
    "channel", "delta_bookings",
    "volume_effect_bookings", "rate_effect_bookings"
]].to_string(index=False))
~~~

### 14.6. Tạo claim ledger có trạng thái

~~~python
claims = pd.DataFrame([
    (
        "CR declined 5.8 pp",
        "P0/P1 aggregate numerator and denominator",
        "OBSERVED",
        "Confirm metric contract and event completeness",
    ),
    (
        "Paid share increased 30 pp",
        "P0/P1 eligible sessions by channel",
        "OBSERVED",
        "Reconcile raw source and attribution mapping",
    ),
    (
        "Mix contributes -4.8 pp",
        "Base-rate mix/within decomposition",
        "DERIVED_ACCOUNTING",
        "Validate stable channel taxonomy",
    ),
    (
        "Campaign caused lower CR",
        "No causal design yet",
        "HYPOTHESIS",
        "Inspect campaign history and identify counterfactual",
    ),
], columns=["claim", "evidence", "status", "next_check"])

assert claims["claim"].is_unique
assert claims.loc[3, "status"] == "HYPOTHESIS"
assert claims.loc[2, "status"] == "DERIVED_ACCOUNTING"
print(claims.to_string(index=False))
~~~

**Claim ledger** có thể dùng trực tiếp làm checklist review slide: mỗi headline phải chỉ ra evidence và status.

## 15. Thực hành Python: uncertainty của một thử nghiệm giả định

### 15.1. Dựng số liệu A/B độc lập

~~~python
trial = pd.DataFrame({
    "arm": ["Control", "Treatment"],
    "assigned_users": [5000, 5000],
    "activated_7d": [900, 930],
})
trial["rate"] = trial["activated_7d"] / trial["assigned_users"]
assert trial["assigned_users"].sum() == 10000
assert np.allclose(trial["rate"], [.18, .186])

control = trial.set_index("arm").loc["Control"]
treatment = trial.set_index("arm").loc["Treatment"]
itt = float(treatment["rate"]-control["rate"])
se = np.sqrt(
    control["rate"]*(1-control["rate"]) /
    control["assigned_users"] +
    treatment["rate"]*(1-treatment["rate"]) /
    treatment["assigned_users"]
)
ci = (itt-1.96*se, itt+1.96*se)

assert np.isclose(itt, .006)
assert 0.007 < se < 0.008
assert -0.010 < ci[0] < -0.008
assert 0.020 < ci[1] < 0.022
print({
    "ITT_uplift_pp": 100*itt,
    "SE_pp": 100*se,
    "Wald_CI95_pp": (100*ci[0], 100*ci[1]),
})
~~~

### 15.2. Sinh câu chuyện không vượt bằng chứng

~~~python
if ci[0] <= 0 <= ci[1]:
    evidence_status = "INCONCLUSIVE_FOR_POSITIVE_EFFECT"
else:
    evidence_status = "INTERVAL_EXCLUDES_ZERO"

story = (
    f"Treatment ITT estimate = {100*itt:.2f} pp; "
    f"illustrative Wald 95% CI = "
    f"[{100*ci[0]:.2f}, {100*ci[1]:.2f}] pp; "
    f"status = {evidence_status}. "
    "Interpret only if randomization, maturity, and inference assumptions hold."
)
print(story)
~~~

Code giúp tránh nhầm point estimate với certainty. **Nó không thay thế kiểm tra design**: randomization unit, sample ratio, missing outcomes, clusters, multiple looks và outcome maturity vẫn cần xác minh.

## 16. Thực hành Python: biểu đồ để kể câu chuyện

### 16.1. Aggregate trend và segment rates

~~~python
period_order = ["P0", "P1"]
aggregate = totals.loc[period_order]

fig, ax = plt.subplots(figsize=(8, 4.5))
ax.plot(
    period_order,
    100*aggregate["cr"],
    marker="o",
    label="Aggregate CR"
)
ax.set_title("Session-to-booking conversion: P0 to P1")
ax.set_xlabel("Period")
ax.set_ylabel("Conversion rate (%)")
ax.grid(alpha=.25)
ax.legend()
plt.tight_layout()
plt.show()
~~~

~~~python
fig, ax = plt.subplots(figsize=(8, 4.5))
for channel, group in data.groupby("channel"):
    group = group.set_index("period").loc[period_order]
    ax.plot(
        period_order,
        100*group["cr"],
        marker="o",
        label=channel
    )
ax.set_title("CR within channel")
ax.set_xlabel("Period")
ax.set_ylabel("Conversion rate (%)")
ax.legend(title="Channel")
ax.grid(alpha=.25)
plt.tight_layout()
plt.show()
~~~

**Đọc hai chart cùng nhau:** Aggregate giảm mạnh; cả hai channel giảm nhẹ hơn; nhưng session mix chuyển từ Organic sang Paid. Không chart nào chứng minh campaign là nguyên nhân.

### 16.2. Composition chart

~~~python
share_table = data.pivot(
    index="period", columns="channel",
    values="eligible_sessions"
).loc[period_order]
share_table = share_table.div(
    share_table.sum(axis=1), axis=0
)

ax = (100*share_table).plot(
    kind="bar",
    stacked=True,
    figsize=(8, 4.5)
)
ax.set_title("Eligible session mix by channel")
ax.set_xlabel("Period")
ax.set_ylabel("Share of eligible sessions (%)")
ax.legend(title="Channel")
ax.grid(axis="y", alpha=.25)
plt.tight_layout()
plt.show()
~~~

### 16.3. Decomposition chart theo pp

~~~python
components = pd.Series({
    "Mix (P0 rates)": 100*mix_raw,
    "Within (P1 shares)": 100*within,
})

ax = components.plot(
    kind="bar",
    figsize=(8, 4.5),
)
ax.axhline(0, linestyle="--")
ax.set_title("CR change: mix and within contributions")
ax.set_xlabel("Component")
ax.set_ylabel("Contribution (percentage points)")
ax.grid(axis="y", alpha=.25)
plt.tight_layout()
plt.show()
~~~

Waterfall này dùng **cùng một convention**: rates P0 cho mix và shares P1 cho within. Nếu muốn dùng symmetric decomposition, phải tính lại cả hai components và ghi tên phương pháp.

## 17. Thực hành base R: tái lập observation và decomposition

Phần này dùng **base R**, không cần package ngoài. Dữ liệu được khai báo lại độc lập; chạy theo thứ tự trong cùng một R session. Chưa thực thi các khối R trong quy trình soạn bài.

### 17.1. Tạo fixture và kiểm tra

~~~r
data <- data.frame(
  period=c("P0","P0","P1","P1"),
  channel=c("Organic","Paid","Organic","Paid"),
  sessions=c(7000,3000,4000,6000),
  bookings=c(1960,360,1080,660),
  stringsAsFactors=FALSE
)
data$cr <- data$bookings/data$sessions

stopifnot(
  nrow(data)==4L,
  !anyDuplicated(paste(data$period,data$channel)),
  !anyNA(data),
  all(data$sessions>0),
  all(data$bookings>=0),
  all(data$bookings<=data$sessions)
)

totals <- aggregate(
  cbind(sessions,bookings)~period,
  data=data, FUN=sum
)
totals <- totals[order(totals$period), ]
totals$cr <- totals$bookings/totals$sessions
stopifnot(
  all(totals$sessions==c(10000,10000)),
  all(totals$bookings==c(2320,1740)),
  all(abs(totals$cr-c(.232,.174))<1e-12)
)
print(data)
print(totals)
~~~

### 17.2. Tính delta với đúng đơn vị

~~~r
p0 <- totals[totals$period=="P0", ]
p1 <- totals[totals$period=="P1", ]

delta_bookings <- p1$bookings-p0$bookings
delta_cr_pp <- 100*(p1$cr-p0$cr)
relative_cr_pct <- 100*(p1$cr-p0$cr)/p0$cr

stopifnot(
  delta_bookings== -580,
  abs(delta_cr_pp-(-5.8))<1e-12,
  abs(relative_cr_pct-(-25))<1e-12
)
print(c(
  bookings_delta=delta_bookings,
  CR_P0_pct=100*p0$cr,
  CR_P1_pct=100*p1$cr,
  CR_delta_pp=delta_cr_pp,
  CR_relative_change_pct=relative_cr_pct
))
~~~

### 17.3. Shares và mix/within

~~~r
old <- data[data$period=="P0", ]
new <- data[data$period=="P1", ]
old <- old[order(old$channel), ]
new <- new[order(new$channel), ]
stopifnot(identical(old$channel,new$channel))

seg <- data.frame(
  channel=old$channel,
  S0=old$sessions,
  S1=new$sessions,
  B0=old$bookings,
  B1=new$bookings,
  stringsAsFactors=FALSE
)
seg$w0 <- seg$S0/sum(seg$S0)
seg$w1 <- seg$S1/sum(seg$S1)
seg$r0 <- seg$B0/seg$S0
seg$r1 <- seg$B1/seg$S1
seg$delta_w <- seg$w1-seg$w0
seg$delta_r <- seg$r1-seg$r0
seg$delta_bookings <- seg$B1-seg$B0

R0 <- sum(seg$w0*seg$r0)
R1 <- sum(seg$w1*seg$r1)
seg$mix_raw <- seg$delta_w*seg$r0
seg$within <- seg$w1*seg$delta_r
seg$mix_centered <- seg$delta_w*(seg$r0-R0)
mix_raw <- sum(seg$mix_raw)
within <- sum(seg$within)

stopifnot(
  all(abs(seg$w0-c(.7,.3))<1e-12),
  all(abs(seg$w1-c(.4,.6))<1e-12),
  all(abs(seg$r0-c(.28,.12))<1e-12),
  all(abs(seg$r1-c(.27,.11))<1e-12),
  all(seg$delta_bookings==c(-880,300)),
  abs(R0-.232)<1e-12,
  abs(R1-.174)<1e-12,
  abs(mix_raw-(-.048))<1e-12,
  abs(within-(-.010))<1e-12,
  abs(mix_raw+within-(R1-R0))<1e-12,
  abs(sum(seg$mix_centered)-mix_raw)<1e-12,
  all(abs(100*seg$mix_centered-c(-1.44,-3.36))<1e-12)
)
print(seg)
print(c(
  mix_raw_pp=100*mix_raw,
  within_pp=100*within,
  total_change_pp=100*(R1-R0)
))
~~~

### 17.4. Volume/rate bridge

~~~r
seg$volume_effect <- (seg$S1-seg$S0)*seg$r0
seg$rate_effect <- seg$S1*(seg$r1-seg$r0)
stopifnot(
  all(abs(seg$volume_effect-c(-840,360))<1e-12),
  all(abs(seg$rate_effect-c(-40,-60))<1e-12),
  all(abs(seg$volume_effect+seg$rate_effect-
          seg$delta_bookings)<1e-12),
  sum(seg$delta_bookings)== -580
)
print(seg[,c(
  "channel","delta_bookings","volume_effect","rate_effect"
)])
~~~


## 18. Mẫu câu chuyện hoàn chỉnh và bản rút gọn

### 18.1. Bản phân tích dài cho người cần xem evidence

**Câu hỏi:** Vì sao conversion giảm, và nên kiểm tra điều gì trước khi điều chỉnh channel?

**Kết quả quan sát:** Hai kỳ đều có 10.000 eligible sessions. Qualified bookings giảm từ 2.320 xuống 1.740, khiến CR giảm từ 23,2% xuống 17,4%, tức −5,8 pp (−25% tương đối).

**Phân khúc:** Organic share giảm 70% xuống 40%, Paid share tăng 30% lên 60%. Organic CR giảm 28% xuống 27%; Paid CR giảm 12% xuống 11%. Organic bookings giảm 880; Paid bookings tăng 300.

**Diễn giải số học:** Theo decomposition dùng rates P0 và shares P1, mix đóng góp −4,8 pp, within-channel rate đóng góp −1,0 pp. Đây là accounting attribution theo convention; không phải causal attribution.

**Giả thuyết cạnh tranh:** Campaign targeting có thể thay đổi intent; taxonomy/UTM có thể đổi; checkout friction có thể tăng; supply/price/seasonality có thể tác động. Chưa có bằng chứng đủ để chọn một nguyên nhân.

**Hành động:** Đối soát raw source và mapping version; kiểm tra event completeness; so campaign spend/audience/landing; drill-down funnel và cancellation/refund; nếu cơ chế sản phẩm được xác nhận và có thể can thiệp an toàn, thiết kế thử nghiệm có holdout, primary outcome và guardrails.

### 18.2. Bản rút gọn cho lãnh đạo

> “CR đặt chỗ giảm **5,8 pp** giữa hai kỳ có cùng 10.000 eligible sessions; bookings giảm 580. Paid share tăng 30 pp trong khi Organic share giảm 30 pp. Decomposition cho thấy mix đóng góp −4,8 pp và within-rate −1,0 pp theo quy ước đã nêu, nhưng chưa xác định nguyên nhân campaign hay sản phẩm. Đề nghị đối soát tracking/source trước, sau đó kiểm tra audience quality và funnel để quyết định có cần thử nghiệm hay không.”

### 18.3. Một câu trả lời trong cuộc họp

> “Điều chúng ta biết là CR đã giảm và cơ cấu traffic đã đổi. Mix shift giải thích phần lớn biến động theo decomposition, nhưng đó chưa phải bằng chứng Paid gây ra giảm CR. Tôi đề nghị xác minh raw attribution trước khi thay ngân sách.”

### 18.4. Câu chuyện không nên dùng

> “Marketing đã làm hỏng conversion; Paid gây ra 82,8% mức giảm và chúng ta cần cắt ngay.”

Vì:

- 82,8% là \(4,8/5,8\), tỷ trọng component mix trong một decomposition, không phải causal share.
- Paid bookings vẫn tăng 300.
- Không có spend/CAC/incrementality hoặc profit data.
- Chưa kiểm tra tracking và campaign mapping.
- Cắt Paid có thể làm total bookings và contribution giảm thêm.

## 19. Kiểm tra chất lượng câu chuyện trước khi chia sẻ

### 19.1. Claim audit

Với mỗi headline, hãy hỏi:

1. Claim có metric ID/definition không?
2. Numerator, denominator và grain có khớp?
3. Period, timezone, maturity và as-of có rõ?
4. Baseline hoặc comparison có được nêu tên?
5. Count, rate, pp, relative percent và currency có đúng đơn vị?
6. Có segmentation/mix effects cần nêu không?
7. Có missing/unknown/outliers/filters ảnh hưởng kết luận?
8. Claim thuộc observed, derived, associated, hypothesis, prediction hay causal?
9. Có uncertainty/alternative explanations?
10. Next test có thể phân biệt hypotheses?

### 19.2. Audience audit

- Người nghe biết họ phải quyết định điều gì không?
- Headline có nêu kết quả trước khi nói phương pháp không?
- Chart có một thông điệp rõ, không cần người thuyết trình giải mã?
- Các từ “do”, “gây ra”, “chắc chắn” có evidence tương ứng không?
- Guardrail hoặc customer impact có bị lược bỏ?
- Người đọc có thể tìm numerator/denominator và source?
- Có một owner/action/date sau story?

### 19.3. Ethical storytelling

Không:

- Cắt trục, bỏ nhóm hoặc chọn kỳ chỉ để tạo cảm giác đúng.
- Dùng màu sắc/label để gắn nhãn một team “thất bại” khi chưa có bằng chứng.
- Giấu uncertainty hoặc nhóm có kết quả trái với headline.
- Tiết lộ dữ liệu cá nhân/nhóm nhỏ không cần thiết.
- Chọn metric dễ gaming mà bỏ qua customer outcome.
- Dùng một correlation để thúc đẩy quyết định gây ảnh hưởng đến người dùng mà không có kiểm chứng.

Nên:

- Ghi rõ phạm vi và giới hạn.
- Dùng số liệu aggregate, suppression và access control.
- Nêu evidence trái chiều.
- Sửa/restate story khi dữ liệu được cập nhật; lưu version.
- Phân biệt learning từ discovery với kết luận đã xác nhận.

## 20. Bài tập thực hành

**Bài A–E** dùng fixture P0/P1 và Organic/Paid ở mục 2. **Bài F** dùng A/B trial độc lập ở mục 9. **Bài G–H** là tình huống kể chuyện và ra quyết định. Không cộng dữ liệu các tình huống phụ vào fixture chính. Khi trả lời, hãy ghi rõ **metric, đơn vị, scope và evidence status**.

### Bài A — Phân loại observation, interpretation và hypothesis

Với dữ liệu P0/P1:

1. Phân loại: “CR giảm 23,2% xuống 17,4%”.
2. Phân loại: “Paid share tăng từ 30% lên 60%”.
3. Phân loại: “Mix đóng góp −4,8 pp theo base-rate decomposition”.
4. Phân loại: “Campaign mới thu hút khách hàng ít intent”.
5. Phân loại: “Nếu không thay đổi gì, CR tuần tới sẽ là 17,4%”.
6. Phân loại: “Paid campaign gây ra 82,8% mức giảm CR”.
7. Với từng câu 4–6, cần loại bằng chứng nào để nâng mức tin tưởng?
8. Viết lại câu 6 thành một phát biểu đúng mức bằng chứng hiện có.

### Bài B — Tự tính aggregate và segment facts

| Period | Channel | Sessions | Bookings |
| --- | --- | ---: | ---: |
| P0 | Organic | 7.000 | 1.960 |
| P0 | Paid | 3.000 | 360 |
| P1 | Organic | 4.000 | 1.080 |
| P1 | Paid | 6.000 | 660 |

1. Tính aggregate CR P0 và P1.
2. Tính bookings delta và CR delta theo pp.
3. Tính CR relative change.
4. Tính session share từng channel mỗi kỳ.
5. Tính CR từng channel và thay đổi pp.
6. Tính booking count delta từng channel.
7. Nêu ba observation chính, không giải thích nguyên nhân.
8. Vì sao “Paid bookings tăng 300” không mâu thuẫn với “aggregate CR giảm 5,8 pp”?

### Bài C — Decomposition và giới hạn diễn giải

Với cùng dữ liệu B:

1. Tính mix contribution theo rates P0.
2. Tính within contribution theo shares P1.
3. Đối soát tổng với aggregate CR delta.
4. Tính raw mix contribution từng channel.
5. Tính centered mix từng channel tại aggregate CR P0=23,2%.
6. Vì sao raw mix và centered mix có cùng tổng nhưng khác phân bổ?
7. Tỷ lệ 4,8/5,8≈82,8% có thể gọi là “phần trăm nguyên nhân do Paid” không?
8. Viết một câu kể đúng decomposition và giới hạn.

### Bài D — Phân biệt giả thuyết cạnh tranh

Một analyst nhận thấy Paid share tăng mạnh trong P1. Hãy xây ba giả thuyết:

- H1: Traffic Paid thực sự tăng do campaign budget/targeting.
- H2: Channel attribution hoặc taxonomy thay đổi.
- H3: Product friction làm CR giảm ở nhiều channel.

1. Với mỗi giả thuyết, ghi cơ chế và ít nhất hai dấu hiệu dự đoán.
2. Chọn nguồn dữ liệu cần kiểm tra.
3. Nêu một kết quả quan sát có thể làm giả thuyết yếu đi.
4. Chọn thứ tự kiểm tra đầu tiên và giải thích tại sao.
5. Viết một câu headline không gán causal.
6. Nếu raw source cho thấy Paid share thực tăng nhưng campaign spend không tăng, cần xem yếu tố nào tiếp theo?
7. Nếu mapping version đổi đúng đầu P1, điều đó có chứng minh toàn bộ CR drop là tracking error không?
8. Đề xuất một thử nghiệm nếu giả thuyết product friction được hỗ trợ.

### Bài E — Story headline và chart

1. Viết ba headline: một cho CEO, một cho Growth, một cho Engineering.
2. Chọn một chart để kể aggregate CR trend và một chart để kể composition.
3. Vì sao không dùng một stacked bar duy nhất để chứng minh campaign gây giảm conversion?
4. Viết footnote tối thiểu cần có cho decomposition chart.
5. Nếu Paid CR là 11% và Organic CR là 27% ở P1, nên hiển thị denominator gì?
6. Nêu hai cách biểu diễn uncertainty cho một effect estimate.
7. Viết một annotation nếu có release app trùng thời điểm P1 nhưng chưa xác định causal.
8. Nêu ba yếu tố khiến chart dễ gây hiểu lầm.

### Bài F — Đọc một thử nghiệm có uncertainty

Tình huống A/B độc lập:

| Arm | Users | Activated 7d |
| --- | ---: | ---: |
| Control | 5.000 | 900 |
| Treatment | 5.000 | 930 |

1. Tính rate mỗi arm và ITT point estimate.
2. Tính SE xấp xỉ theo công thức hai tỷ lệ độc lập.
3. Tính Wald CI95%.
4. CI có chứa 0 không? Viết kết luận đúng.
5. Có được nói “treatment không có tác động” không?
6. Nếu thử nghiệm randomize user đúng, câu nào có thể dùng về causal effect trong eligible population?
7. Nêu ít nhất bốn điều kiện design cần kiểm tra.
8. Vì sao không được dùng trial này để giải thích ngược toàn bộ P0/P1 decline?

### Bài G — Phản biện memo vượt bằng chứng

Memo giả định:

> “Conversion giảm 25% vì Paid marketing làm hỏng chất lượng khách. Mix decomposition chứng minh Paid gây 82,8% mức giảm. Organic mất 880 booking nên Organic team thất bại; Paid tăng 300 booking nên Paid team tốt. Chúng ta chắc chắn nên cắt Paid và chuyển toàn bộ ngân sách sang Organic. Không cần kiểm tra tracking vì các con số cộng khớp. Kết quả A/B +0,6 pp ở trial chứng minh thay đổi sản phẩm sẽ phục hồi conversion của toàn platform.”

1. Chỉ ra ít nhất **10 lỗi** về đơn vị, evidence, attribution, nhân quả hoặc business decision.
2. Viết lại headline đúng.
3. Nêu ba giải thích cạnh tranh và cách phân biệt.
4. Nêu dữ liệu kinh tế còn thiếu trước quyết định ngân sách.
5. Viết một câu về trial A/B đúng uncertainty.
6. Viết decision path có điều kiện cho Growth/Product.
7. Nêu bằng chứng nào mới cho phép đề xuất một thử nghiệm hoặc thay đổi ngân sách.
8. Viết lại memo thành 4–6 câu cho lãnh đạo.

### Bài H — Viết story có claim ledger

Bạn phải trình bày với Product, Growth và Finance trong 5 phút.

1. Viết decision question một câu.
2. Tạo claim ledger gồm ít nhất bốn dòng: observation, derived, hypothesis, unknown.
3. Viết headline 20–30 từ, có actual delta và population.
4. Chọn hai visual và nêu câu hỏi mỗi visual trả lời.
5. Nêu hai giả thuyết cạnh tranh.
6. Nêu hai bước kiểm tra P0 và một test tiếp theo.
7. Viết phần giới hạn 2 câu.
8. Viết kết luận 4–6 câu, có owner và mốc review giả định.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A.** (1) Observation: CR aggregate từ23,2% xuống17,4%. (2) Observation: Paid share từ30% lên60%. (3) Derived/accounting decomposition: mix−4,8 pp theo rates P0. (4) Hypothesis về intent quality, cần campaign audience/landing/cohort downstream quality. (5) Prediction chưa có model; cần forecast/time-series baseline, seasonality và uncertainty. (6) Causal claim không được chứng minh; 82,8%=4,8/5,8 chỉ là tỷ trọng mix component trong một convention. Câu đúng: “Mix component là−4,8 pp trong tổng CR change−5,8 pp theo decomposition rates P0/shares P1; nguyên nhân campaign chưa được xác định.” Nâng bằng chứng câu4 bằng cohort intent, downstream conversion/cancellation và experiment/holdout; câu5 bằng model được backtest; câu6 bằng causal design có counterfactual và campaign evidence.

**Bài B.** P0 total sessions10.000, bookings2.320, CR**23,2%**. P1 sessions10.000, bookings1.740, CR**17,4%**. Bookings delta**−580**; CR delta**−5,8 pp**, relative \(−5,8/23,2=\boxed{−25\%}\). Shares P0 Organic70%, Paid30%; P1 Organic40%, Paid60%. Organic CR28%→27% (−1 pp); Paid12%→11% (−1 pp). Organic bookings delta1080−1960=**−880**; Paid660−360=**+300**. Observation: sessions giữ nguyên; bookings giảm580; Paid share tăng30 pp và Organic share giảm30 pp; cả hai channel CR đều giảm1 pp. Paid bookings tăng vì sessions Paid tăng3.000, dù rate Paid giảm1 pp; aggregate bị tác động bởi cả mix và within.

**Bài C.** Mix \((−.30)(.28)+(.30)(.12)=\boxed{−4,8\text{ pp}}\). Within \(.40(−.01)+.60(−.01)=\boxed{−1,0\text{ pp}}\). Tổng**−5,8 pp**. Raw mix Organic−8,4 pp, Paid+3,6 pp. Centered tại23,2%: Organic \((−.30)(.28−.232)=\boxed{−1,44\text{ pp}}\); Paid \((+.30)(.12−.232)=\boxed{−3,36\text{ pp}}\); tổng−4,8 pp. Tổng giống vì weights changes cộng0; từng group allocation khác vì reference rate thay đổi. Không gọi82,8% là phần trăm nguyên nhân. Câu đúng: “Theo decomposition dùng rates P0 và shares P1, mix component là−4,8 pp và within component−1,0 pp; đây là phân bổ số học, không xác định campaign là nguyên nhân.”

**Bài D.** H1: campaign targeting/budget tăng Paid sessions; dự đoán spend, impressions, raw UTM sessions và launch timing đổi; kiểm tra ad platform, spend, UTM, campaign plan; yếu nếu raw Paid source không đổi. H2: taxonomy/attribution thay; dự đoán mapping version, unknown share hoặc channel reassignment đổi; kiểm tra schema, event raw, ETL, source mapping; yếu nếu raw và mapped sources cùng thay đổi. H3: checkout friction; dự đoán step errors/retry/payment failure tăng ở cả channels hoặc device/version; kiểm tra funnel logs, release timeline, support; yếu nếu step success/error ổn định và safe experiment không cải thiện. Thứ tự: audit tracking/metric trước, rồi campaign mix và funnel, vì measurement lỗi làm sai các phân tích sau. Headline: “Paid share tăng30 pp cùng CR tổng giảm5,8 pp; cần xác minh source và funnel trước khi quy nguyên nhân.” Nếu spend không tăng, kiểm tra organic cannibalization, attribution window/last-touch, market/device mix, campaign efficiency, changes in referral partners. Mapping đổi không chứng minh toàn bộ drop là tracking error; phải recompute raw event và reconciliation. Nếu friction được hỗ trợ, thiết kế user-level randomized test, ITT primary, same maturity, guardrails payment/cancel/refund, sample/power và stopping rule.

**Bài E.** CEO: “CR giảm5,8 pp trên cùng10.000 sessions; mix giải thích−4,8 pp theo convention, nguyên nhân chưa xác định.” Growth: “Paid share tăng30 pp, bookings Paid+300 nhưng CR Paid−1 pp; cần đối soát spend, intent và downstream quality.” Engineering: “CR hai channels cùng giảm1 pp; cần kiểm tra event completeness, release, retry và checkout logs.” Aggregate CR dùng line chart; composition dùng 100% stacked bars/paired share bars. Stacked bar chỉ mô tả shares, không chứng minh campaign effect. Footnote decomposition: P0/P1 periods, sessions, rates/shares, formula/convention, units pp, channel taxonomy, source/version, no causal identification. Denominators: Paid P1 6.000 sessions, Organic P1 4.000. Uncertainty: confidence interval/credible interval, bootstrap distribution, prediction interval tùy estimand/model. Annotation: “App release occurred at the start of P1; temporal coincidence only, effect not identified.” Chart pitfalls: truncated axis, missing n, mixed units, partial periods, over-segmentation, color-only cues.

**Bài F.** Control \(900/5000=\boxed{18\%}\); treatment \(930/5000=\boxed{18,6\%}\); ITT**+0,6 pp**. \(SE=\sqrt{.18(.82)/5000+.186(.814)/5000}\approx\boxed{0,00773=0,773\text{ pp}}\). CI95 \(0,6\pm1,96(0,773)\approx\boxed{[−0,92;+2,12]\text{ pp}}\), chứa0. Kết luận: point estimate dương nhưng chưa đủ bằng chứng loại trừ effect0 theo Wald approximation; interval vẫn tương thích với một số effect âm và positive. Không nói “không có tác động”; nói “chưa xác định uplift dương; estimate+0,6 pp với CI...”. Nếu randomization hợp lệ, có thể nói “trial ước lượng ITT trong eligible population là+0,6 pp với uncertainty...”. Kiểm tra assignment/SRM, maturity, missingness, clustering/interference, protocol/multiple looks. Trial độc lập có population/intervention/horizon khác fixture P0/P1; không thể giải thích ngược observational drop.

**Bài G.** Lỗi: (1) “giảm25%” không nêu absolute−5,8 pp/relative−25%; (2) mix−4,8 pp không chứng minh campaign; (3) 82,8% là mix share chứ causal; (4) Organic bookings−880 không chứng minh team thất bại; (5) Paid bookings+300 không chứng minh hiệu quả vì volume tăng; (6) không có spend/CAC/profit; (7) không có customer quality/cancellation; (8) không kiểm tra tracking; (9) cộng khớp chỉ là arithmetic, không chứng minh measurement validity; (10) A/B CI chứa0, không chứng minh uplift chắc chắn; (11) trial không giải thích toàn platform P0/P1; (12) cắt Paid có thể làm mất bookings/incrementality. Headline: “CR giảm5,8 pp trên10.000 eligible sessions mỗi kỳ; mix shift đóng góp−4,8 pp theo decomposition, nguyên nhân chưa xác định.” Giải thích cạnh tranh: campaign mix thực, mapping/tracking, product friction/seasonality. Cần spend, impressions, click costs, CAC, contribution margin, incremental bookings/holdout, cancel/refund/retention. Trial sentence: “A/B estimate ITT+0,6 pp, CI95%[−0,92;+2,12] pp chứa0; chưa đủ bằng chứng uplift dương.” Decision path: audit source/tracking; inspect campaign and funnel; validate unit economics; design test; review mature outcomes/guardrails before budget shift. Memo mẫu: “CR giảm5,8 pp giữa hai kỳ có cùng10.000 eligible sessions. Mix component là−4,8 pp theo decomposition, nhưng đây không phải bằng chứng Paid gây ra sụt giảm. Paid bookings tăng300 trong khi Organic giảm880; cần đọc cùng spend, CAC, contribution và quality. Data Engineering sẽ đối soát raw source/mapping, Growth xác minh campaign/audience, Product kiểm tra funnel và release logs. Chỉ đề xuất đổi ngân sách sau khi có evidence incrementality và guardrails, với review sau khi cohort outcome mature.”

**Bài H.** Decision question: “Chúng ta cần xác định nguyên nhân khả dĩ và hành động kiểm chứng nào trước khi điều chỉnh channel budget.” Claim ledger mẫu: (1) CR23,2→17,4%, −5,8 pp — OBSERVED; (2) Paid share30→60% — OBSERVED; (3) mix−4,8/within−1,0 pp — DERIVED_ACCOUNTING; (4) campaign targeting đổi intent — HYPOTHESIS; (5) attribution mapping đổi — UNKNOWN/TEST. Headline: “CR giảm5,8 pp trên10.000 sessions mỗi kỳ; mix shift giải thích−4,8 pp theo convention, chưa xác định nguyên nhân.” Visuals: aggregate/segment CR trend trả lời rate changes; 100% stacked bar trả lời mix change. Hypotheses: traffic mix thực đổi; tracking taxonomy thay; product friction. Checks: raw UTM/spend/mapping release, event completeness/step logs; sau đó test holdout nếu cần. Limitations: fixture chỉ có hai kỳ và hai channel; decomposition không causal. Memo: “CR đặt chỗ giảm5,8 pp trên cùng10.000 eligible sessions mỗi kỳ, trong khi Paid share tăng30 pp. Phân rã cho thấy mix−4,8 pp và within−1,0 pp theo quy ước đã nêu. Kết quả chưa xác định campaign hay sản phẩm là nguyên nhân. Data Engineering kiểm tra source/mapping và Product kiểm tra funnel logs; Growth đối chiếu spend/audience. Sau khi đối soát, nhóm đăng ký thử nghiệm phù hợp và review kết quả sau khi outcome mature, trước khi điều chỉnh ngân sách.”

</details>

## 21. Ghi nhớ

- **Observation là điều dữ liệu trực tiếp cho thấy; interpretation là cách đọc; hypothesis là giải thích có thể kiểm tra; prediction là dự đoán có điều kiện; causal conclusion cần thiết kế nhận dạng.**
- Fixture: sessions P0/P1 đều **10.000**; bookings **2.320→1.740**; CR **23,2%→17,4%**, tức **−5,8 pp** và **−25% tương đối**.
- Organic share **70%→40%**, Paid share **30%→60%**; Organic CR **28%→27%**, Paid CR **12%→11%**.
- Booking count: Organic **−880**, Paid **+300**, total **−580**. Count tăng trong một channel không đồng nghĩa rate hoặc hiệu quả tổng tăng.
- Theo decomposition rates P0/shares P1: **mix−4,8 pp**, **within−1,0 pp**, tổng **−5,8 pp**. Đây là accounting attribution, không phải causal attribution.
- Raw mix contributions **−8,4/+3,6 pp**; centered mix tại aggregate P0=23,2% là **−1,44/−3,36 pp**. Cùng tổng nhưng phân bổ khác; không cộng hai biểu diễn.
- Một tỷ lệ **4,8/5,8≈82,8%** chỉ mô tả tỷ trọng mix component trong decomposition, không phải phần trăm nguyên nhân do Paid.
- Headline tốt có **metric, delta, population, period, baseline và evidence status**; không chỉ nêu chủ đề.
- Hypothesis tốt có cơ chế, population, dự đoán quan sát được và evidence có thể bác bỏ.
- Chart cho thấy pattern, không tự chứng minh nguyên nhân. Table, numerator/denominator và source trail giúp kiểm chứng.
- Trial độc lập có ITT **+0,6 pp**, Wald CI95% xấp xỉ **[−0,92;+2,12] pp**; interval chứa0 nên không thể khẳng định uplift dương chắc chắn hoặc effect bằng0.
- Câu chuyện phải nêu uncertainty, alternatives, guardrails, owner và bước tiếp theo; không đổ lỗi cho team/channel khi evidence chưa đủ.

Trước khi kể một câu chuyện dữ liệu, hãy tự hỏi: **“Điều gì là quan sát trực tiếp, điều gì chỉ là diễn giải, giả thuyết nào có thể kiểm tra, bằng chứng nào có thể bác bỏ nó, và câu chuyện này cho phép người nghe đưa ra quyết định nào mà không vượt quá những gì dữ liệu hỗ trợ?”**
