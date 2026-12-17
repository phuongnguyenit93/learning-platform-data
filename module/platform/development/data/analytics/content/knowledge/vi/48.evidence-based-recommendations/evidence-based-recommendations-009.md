# Đối chiếu tác động thực tế với kỳ vọng ban đầu

Một dự án phân tích có thể đạt KPI đã hứa trong bản trình bày, nhưng không tạo ra lợi ích như dự kiến. Ngược lại, kết quả thực tế có thể thấp hơn mục tiêu ban đầu mà vẫn là một cải thiện đáng kể so với phương án không triển khai. Vì vậy, khi đánh giá một sáng kiến, người làm phân tích cần trả lời riêng ba câu hỏi:

- **Chúng ta đã kỳ vọng điều gì trước khi bắt đầu?**
- **Điều gì thực sự xảy ra, và mức thay đổi nào có thể quy cho sáng kiến?**
- **Khoảng cách giữa kỳ vọng và kết quả có ý nghĩa gì đối với quyết định tiếp theo?**

Bài **“Đối chiếu tác động thực tế với kỳ vọng ban đầu”** thuộc chương **Khuyến nghị có căn cứ**, module **DATA_ANALYTICS**. Module này chuyển câu hỏi kinh doanh thành kế hoạch phân tích; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

Trọng tâm của bài là cách đối chiếu **business case đã khóa trước triển khai**, **kết quả đo được sau triển khai**, **tác động tăng thêm so với đối chứng**, **độ bất định**, và **giá trị kinh tế**. Một bảng “target vs actual” có thể là điểm khởi đầu, nhưng chưa phải kết luận: chênh lệch có thể đến từ sai dự báo, thay đổi quy mô, hiệu ứng thực tế, dữ liệu sai, chi phí phát sinh hoặc điều kiện thị trường.

> **Toàn bộ tên sản phẩm, nhóm, số liệu, thời gian, chi phí và kết quả trong bài là dữ liệu giả định phục vụ học tập; không phải dữ liệu hay kết quả thực của Rental App hoặc một doanh nghiệp cụ thể.** Các đoạn Python/SQL là mã thực hành để người học tự chạy sau; **chưa được thực thi trong lượt viết Markdown này**. Bài được soạn để đáp ứng bước viết Knowledge; QA học thuật và kiểm tra mã thuộc quy trình tiếp theo.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **mục tiêu, giả định, dự báo, kết quả quan sát và tác động nhân quả**.
2. Khóa phiên bản business case trước khi xem dữ liệu sau triển khai.
3. Chọn metric chính, guardrail, đơn vị phân tích, population, time window và mốc trưởng thành dữ liệu.
4. Phân biệt **chênh lệch so với baseline** và **incremental impact so với counterfactual**.
5. Hiểu vì sao kết quả “đạt target” không tự chứng minh sáng kiến có tác động.
6. Tính tỷ lệ, chênh lệch tuyệt đối, chênh lệch tương đối và số lượng tăng thêm đúng mẫu số.
7. Đánh giá thử nghiệm randomize theo cụm và giải thích vì sao phải tính sai số ở đúng cấp randomization.
8. Đọc khoảng tin cậy của hiệu ứng và không biến estimate thành một con số chắc chắn.
9. So sánh forecast với point estimate và interval, tránh kết luận target bị hụt khi dữ liệu vẫn tương thích với target.
10. Phân rã khoảng cách forecast–actual thành volume, effect, mix, margin, cost và timing.
11. Chuyển incremental outcome thành contribution/net value dưới giả định minh bạch.
12. Tính ngưỡng hòa vốn và nhận diện khi khoảng bất định còn bao gồm kịch bản lỗ.
13. Phân biệt **giá trị được mô hình hóa** với **giá trị tài chính đã ghi nhận**.
14. Xây dựng khuyến nghị có điều kiện, gắn với guardrail và mức rủi ro chấp nhận được.
15. Thiết kế bước tiếp theo: mở rộng, thử nghiệm tiếp, điều chỉnh, dừng hoặc giữ nguyên.
16. Dùng Python/pandas và SQL để đối soát business case với outcome ledger.
17. Viết một bản memo giúp lãnh đạo hiểu điều đã xảy ra, điều chưa biết và hành động cần làm.
18. Lưu lại giả định, nguồn, phiên bản, owner và ngày đánh giá để có thể kiểm toán quyết định.

## 2. Năm khái niệm phải tách biệt

### 2.1. Mục tiêu không phải dự báo, và dự báo không phải tác động

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Mục tiêu (target)** | Muốn đạt mức nào? | Tăng tỷ lệ xác nhận yêu cầu đặt chỗ trong 7 ngày thêm 3 điểm phần trăm |
| **Giả định (assumption)** | Điều gì được giả sử đúng khi lập kế hoạch? | Mỗi yêu cầu đủ điều kiện có thể được nhắc đúng thời điểm; chi phí tin nhắn là 500 VND |
| **Dự báo/business case** | Nếu giả định và kịch bản xảy ra thì kết quả dự kiến là gì? | 100.000 yêu cầu × +3 pp × 120.000 VND contribution |
| **Kết quả quan sát (observed outcome)** | Dữ liệu sau triển khai ghi nhận điều gì? | Nhóm nhắc chủ nhà xác nhận 32,2% yêu cầu |
| **Tác động tăng thêm (incremental impact)** | Chênh lệch nào có thể quy cho can thiệp so với counterfactual? | +2,2 pp so với nhóm đối chứng trong thử nghiệm được randomize theo chủ nhà |

Target có thể được chọn vì tham vọng chiến lược. Forecast dựa trên giả định và thông tin có tại thời điểm lập kế hoạch. Actual outcome là số đã đo. Incremental impact cần một phương pháp so sánh hợp lệ để ước lượng điều **sẽ xảy ra nếu không có can thiệp**.

Nếu báo cáo chỉ ghi **“conversion sau launch là 32,2%, target 33%”**, người đọc chưa biết baseline, đối chứng, quy mô, thời gian và mức bất định. Nếu ghi **“conversion tăng 2,2 pp so với control”**, người đọc hiểu tốt hơn về tác động, nhưng vẫn cần thiết kế và interval.

### 2.2. Bản đồ logic từ kỳ vọng tới quyết định

~~~text
BUSINESS QUESTION
"Nhắc chủ nhà có giúp nhiều yêu cầu được xác nhận hơn không?"
        │
        ▼
BUSINESS CASE ĐÃ KHÓA TRƯỚC
baseline, target, forecast, volume, margin, cost, assumptions
        │
        ▼
DESIGN & IMPLEMENTATION
eligibility, randomization, exposure, rollout, fidelity
        │
        ▼
MEASURED OUTCOMES
response within 24h, booking confirmed within 7d,
support incidence, maturity, data quality
        │
        ▼
COUNTERFACTUAL / INCREMENTAL EFFECT
treatment − control, uncertainty, guardrails
        │
        ▼
FORECAST VS ACTUAL RECONCILIATION
volume × effect × margin − variable cost − fixed cost
        │
        ▼
RECOMMENDATION
scale / limited pilot / adjust / hold / stop
owner, trigger, date, rollback and next evidence
~~~

Không nhảy từ “actual thấp hơn forecast” thẳng tới “sáng kiến thất bại”. Trước tiên phải biết **forecast dựa trên giả định nào** và **actual nào là incremental**.

### 2.3. So sánh phải cùng định nghĩa

Trước khi đối chiếu, kiểm tra:

- Cùng **population**: loại yêu cầu, thị trường, kênh và điều kiện đủ tư cách.
- Cùng **unit**: yêu cầu đặt chỗ, người dùng, chủ nhà, hay giao dịch.
- Cùng **numerator/denominator**.
- Cùng **cohort date/timezone** và cửa sổ quan sát.
- Cùng định nghĩa “đã xác nhận”, “đúng hạn”, “hỗ trợ” và “hủy”.
- Cùng treatment/version; biết ngày rollout và mức exposure thực tế.
- Cùng quy tắc loại bot, test accounts, duplicate, cancelled/invalid requests.
- Cùng mốc data-as-of và **maturity**; cohort chưa đủ 7 ngày không thể so với cohort đã trưởng thành.

Nếu business case dự báo **số booking**, nhưng actual báo **số yêu cầu được xác nhận**, không thể đặt hai con số cạnh nhau rồi gọi là forecast error. Nếu một bên tính theo ngày gửi yêu cầu và bên kia theo ngày booking, seasonality có thể tạo chênh lệch giả.

## 3. Tình huống thực hành: nhắc chủ nhà xác nhận yêu cầu đặt chỗ

Một marketplace lưu trú giả định muốn giảm số yêu cầu đặt chỗ bị bỏ chờ. Nhóm sản phẩm đề xuất gửi **một lời nhắc tự động sau 2 giờ** nếu chủ nhà chưa phản hồi.

- **Control A:** quy trình hiện tại, không có lời nhắc mới.
- **Treatment B:** gửi một lời nhắc sau 2 giờ nếu yêu cầu còn chờ phản hồi.
- **Đơn vị randomization:** chủ nhà (host cluster) để một chủ nhà không nhìn thấy hai chính sách khác nhau cho các yêu cầu trong cùng thời gian.
- **Quy mô:** 100 chủ nhà mỗi nhánh; mỗi chủ nhà có đúng 100 yêu cầu đủ điều kiện trong bộ dữ liệu tổng hợp; tổng cộng 10.000 yêu cầu/arm.
- **Thời gian:** 01–28/10/2026 UTC.
- **Maturity:** outcome booking/support trong 7 ngày; snapshot 15/12/2026, đủ thời gian quan sát cho toàn bộ cohort.
- **Primary outcome:** yêu cầu được xác nhận thành booking trong 7 ngày.
- **Leading outcome:** chủ nhà phản hồi trong 24 giờ.
- **Guardrail:** tỷ lệ yêu cầu đủ điều kiện có ít nhất một liên hệ hỗ trợ trong 7 ngày.
- **Định nghĩa support incidence:** số yêu cầu có ít nhất một liên hệ hỗ trợ chia cho tổng yêu cầu đủ điều kiện; không phải số lượng ticket.
- **Estimand:** chênh lệch trung bình giữa các yêu cầu thuộc host được gán B và A theo **intention-to-treat**, với suy luận có xét cụm chủ nhà.

Tất cả số liệu dưới đây được tạo từ 200 cụm chủ nhà giả định. Mỗi cụm có cùng 100 yêu cầu, nên trung bình tỷ lệ theo host bằng tỷ lệ theo request. Với dữ liệu thật, kích thước cụm có thể khác; khi đó phải nêu estimand (trung bình theo host hay theo request), cân nhắc trọng số và dùng sai số chuẩn phù hợp.

## 4. Metric contract và nguồn dữ liệu

### 4.1. Định nghĩa ba chỉ số

**A. Chủ nhà phản hồi trong 24 giờ**

\[
Response24hRate
=\frac{\text{eligible requests được host phản hồi trong 24h}}
{\text{tất cả eligible requests}}.
\]

**B. Booking được xác nhận trong 7 ngày**

\[
Confirmed7dRate
=\frac{\text{eligible requests có booking confirmed trong 7d}}
{\text{tất cả eligible requests}}.
\]

Mỗi yêu cầu được tính tối đa một lần, dù hệ thống có thể phát sinh nhiều event hoặc nhiều bản ghi retry.

**C. Support-contact incidence trong 7 ngày**

\[
Support7dRate
=\frac{\text{eligible requests có ≥1 support contact trong 7d}}
{\text{tất cả eligible requests}}.
\]

Một yêu cầu có ba lần liên hệ vẫn chỉ là **một request có support contact**. Đây là chỉ số burden trên toàn bộ yêu cầu đủ điều kiện, không phải xác suất có ticket **trên những booking đã xác nhận**. Nếu cần phân tích support conditional-on-booking, phải định nghĩa riêng denominator và diễn giải riêng.

### 4.2. Mẫu số và thời điểm

| Thành phần | Quy tắc trong bài |
| --- | --- |
| Grain của fact | Một dòng / eligible booking request |
| Khóa | request_id canonical |
| Đơn vị gán can thiệp | host_id (cluster) |
| Outcome chính | Có booking confirmed trong 7 ngày |
| Leading outcome | Host response trong 24 giờ |
| Guardrail | Có ít nhất một support contact trong 7 ngày |
| Cửa sổ | Từ thời điểm request đủ điều kiện |
| Cohort | Ngày request được tạo |
| Timezone | UTC |
| Snapshot | 15/12/2026 UTC |
| Cluster count | 100 host/arm |
| Requests/cluster | 100, bằng nhau trong dữ liệu học tập |

### 4.3. Những gì cần lấy từ hệ thống thật

| Nguồn | Trường cần có | Mục đích |
| --- | --- | --- |
| Request ledger | request_id, host_id, created_at, eligibility | Denominator và cluster |
| Experiment assignment | host_id, arm, assigned_at, version | Ý định can thiệp |
| Reminder delivery | request_id, sent_at, delivered, retry | Treatment fidelity |
| Host response | request_id, responded_at, response status | Response within 24h |
| Booking ledger | request_id, confirmed_at, status | Primary outcome |
| Support system | request_id, contact time, valid contact flag | Guardrail |
| Finance | contribution per confirmed booking, cost | Economic reconciliation |
| Data quality | source version, ingestion time, duplicates | Audit, maturity |

**Không lấy số lần gửi reminder làm bằng chứng can thiệp đã đến được host.** Cần phân biệt assigned, eligible, attempted, delivered và actually exposed; ITT vẫn dựa trên assigned cluster, còn fidelity là một tầng kiểm tra triển khai.

## 5. Khóa business case trước khi xem actual

### 5.1. Kỳ vọng đã phê duyệt

Giả định nhóm dự án đã khóa business case trước khi pilot bắt đầu:

| Thành phần | Kỳ vọng ban đầu | Đơn vị / diễn giải |
| --- | ---: | --- |
| Baseline response within 24h | **72%** | Historical comparable requests |
| Mục tiêu response | **+5 pp** | Kỳ vọng 77% |
| Baseline confirmed booking within 7d | **30%** | Historical comparable requests |
| Mục tiêu booking impact | **+3 pp** | Kỳ vọng 33% |
| Guardrail support incidence | **Không tăng quá +0,5 pp** | Upper-risk threshold |
| Eligible requests khi scale | **100.000** | Một kỳ kế hoạch |
| Contribution mỗi booking tăng thêm | **0,12 triệu VND** | Giả định net contribution |
| Chi phí reminder biến đổi | **500 VND/request** | 0,0005 triệu VND/request |
| Chi phí build/setup một lần | **18 triệu VND** | Fixed cost |
| Horizon business case | **Một kỳ 100.000 requests** | Chưa tính giá trị nhiều kỳ |

Business case dự báo số booking tăng thêm:

\[
100.000\times0{,}03=\boxed{3.000\text{ bookings}}.
\]

Contribution trước chi phí:

\[
3.000\times0{,}12
=\boxed{360\text{ triệu VND}}.
\]

Chi phí biến đổi:

\[
100.000\times500
=\boxed{50\text{ triệu VND}}.
\]

Net business-case value:

\[
360-50-18
=\boxed{292\text{ triệu VND}}.
\]

**292 triệu VND là forecast có điều kiện**, không phải lợi nhuận đã ghi nhận. Nó giả định volume100.000, effect+3 pp, margin0,12 triệu, reminder cost500 VND và fixed cost18 triệu; chưa tính sai số forecast, chi phí hỗ trợ tăng thêm hoặc hiệu ứng dài hạn.

### 5.2. Lưu bản forecast đã khóa

Một business case tốt cần ghi:

- forecast_id, ngày phê duyệt, người chịu trách nhiệm;
- source và thời kỳ dùng để ước lượng baseline;
- target và forecast point estimate tách riêng;
- volume, eligible population, ramp-up và exposure;
- effect assumptions theo từng metric;
- unit economics, fixed/variable costs, currency và horizon;
- các guardrails, ngưỡng chấp nhận và rollback;
- phiên bản mô hình, sensitivity, low/base/high scenarios;
- thay đổi nào được phép và ai phê duyệt restatement.

Không ghi đè forecast cũ sau khi xem actual. Nếu giả định được cập nhật, lưu **forecast version mới** và giải thích lý do; nếu không, nhóm có thể vô tình “điều chỉnh kỳ vọng để khớp kết quả”.

## 6. Thiết kế đối chứng và cách tính bất định ở cấp host

### 6.1. Vì sao randomize theo host?

Một host có thể nhận nhiều booking requests. Nếu randomize theo request, cùng host có thể nhận reminder ở request này nhưng không ở request khác; hành vi phản hồi có thể thay đổi chung cho tất cả yêu cầu, gây contamination. Vì vậy ví dụ gán **toàn bộ host vào một arm**.

- 100 hosts A và 100 hosts B.
- Mỗi host có 100 requests đủ điều kiện.
- Tổng mỗi arm là 10.000 requests.
- Suy luận về effect phải xem **host là cluster**.
- Không coi 20.000 requests là 20.000 quan sát độc lập khi treatment được gán theo host.

Dữ liệu được dựng để minh họa phân bố host-level. Các cluster có cùng kích thước nên average host rate bằng pooled request rate; nếu cluster size không bằng nhau, hai estimand có thể khác.

### 6.2. Khoảng tin cậy minh họa theo cluster means

Với mỗi host \(j\), tính tỷ lệ outcome \(r_j\). Với mỗi arm, lấy trung bình và phương sai mẫu của **100 host rates**. Sai số chuẩn xấp xỉ của chênh lệch hai trung bình độc lập:

\[
\boxed{
SE(\bar r_B-\bar r_A)
=\sqrt{\frac{s_A^2}{G_A}+\frac{s_B^2}{G_B}},
}
\]

trong đó \(G_A=G_B=100\) là số host clusters và \(s_A,s_B\) là độ lệch chuẩn mẫu của host-level rates.

\[
\boxed{
CI_{95\%}\approx
(\bar r_B-\bar r_A)\pm1{,}96SE.
}
\]

Đây là **xấp xỉ normal ở cấp cluster** để học. Khi triển khai thật, cần xem số cụm, phân bố kích thước, randomization scheme, small-cluster corrections hoặc randomization inference; không dùng Wald/cluster formula máy móc cho mọi thử nghiệm.

### 6.3. Tại sao không dùng sai số chuẩn nhị thức theo 10.000 requests?

Các request trong cùng host có thể tương quan vì:

- cùng một người nhận reminder và cùng thói quen phản hồi;
- cùng inventory, chính sách giá, chất lượng listing;
- cùng lịch làm việc, timezone và năng lực vận hành;
- cùng các sự kiện ngoại sinh tác động lên host.

Nếu giả định độc lập cho mọi request, standard error thường **quá nhỏ**. Bài dùng 100 clusters mỗi arm và tính variation giữa host-level rates. Khi số host nhỏ, hoặc host có số request rất khác nhau, cần thiết kế/inference sâu hơn.

## 7. Kết quả pilot giả định

### 7.1. Kết quả tổng hợp

| Metric | **A — Control** | **B — Reminder** | **B−A** | CI95% xấp xỉ theo host |
| --- | ---: | ---: | ---: | ---: |
| Response within 24h | 7.200/10.000 = **72,0%** | 7.600/10.000 = **76,0%** | **+4,0 pp** | **[+1,77; +6,23] pp** |
| Confirmed booking within 7d | 3.000/10.000 = **30,0%** | 3.220/10.000 = **32,2%** | **+2,2 pp** | **[+0,50; +3,90] pp** |
| Support incidence within 7d | 500/10.000 = **5,0%** | 540/10.000 = **5,4%** | **+0,4 pp** | **[−0,45; +1,25] pp** |

Các khoảng là **cluster-level normal approximations** từ 100 host-level rates mỗi arm, dùng \(z=1,96\). Không phải số liệu doanh nghiệp thật hoặc khoảng dự báo cho rollout.

### 7.2. Đọc từng metric theo đúng vai trò

**Primary — confirmed booking:** estimate **+2,2 pp**; khoảng 95% xấp xỉ **+0,50 đến +3,90 pp**. Trong mô hình và thiết kế giả định, khoảng không chứa 0; có bằng chứng thống kê về mức tăng booking trong pilot. Tuy nhiên, estimate thấp hơn target+3 pp **0,8 pp** và khoảng vẫn chứa +3 pp, nên chưa có bằng chứng rằng tác động thật thấp hơn target.

**Leading — response within 24h:** estimate **+4 pp**, thấp hơn kỳ vọng+5 pp **1 pp**. Khoảng **+1,77 đến +6,23 pp** vẫn chứa +5 pp. Không nên kết luận “nhắc host không đạt mục tiêu” chỉ từ point estimate.

**Guardrail — support incidence:** estimate **+0,4 pp**, thấp hơn ngưỡng tăng+0,5 pp về mặt point estimate. Nhưng upper bound **+1,25 pp** vượt ngưỡng; dữ liệu chưa chứng minh mức rủi ro support nằm trong giới hạn chấp nhận. Một điểm ước lượng dưới threshold không thay thế được kiểm tra upper confidence bound.

### 7.3. Kết quả tốt hơn baseline không đồng nghĩa dự án đạt mọi kỳ vọng

| So sánh | Kết quả | Cách diễn giải |
| --- | --- | --- |
| B vs A — booking | +2,2 pp | Ước lượng incremental trong pilot |
| Actual effect vs booking target | 2,2 pp vs 3,0 pp | Point estimate thấp hơn0,8 pp; target vẫn nằm trong CI |
| B vs A — response | +4,0 pp | Cải thiện leading metric |
| Actual effect vs response target | 4,0 pp vs 5,0 pp | Point estimate thấp hơn1 pp; target vẫn nằm trong CI |
| Support effect vs guardrail | +0,4 pp vs +0,5 pp | Point dưới ngưỡng; upper CI vượt ngưỡng |
| Actual net point vs business case | 196m vs292m | Thấp hơn96m theo point scenario; uncertainty vẫn lớn |

**Không trộn các loại đối chiếu.** Booking effect được so với control; target được so với effect dự báo; support là guardrail; net value là một phép quy đổi tài chính. Mỗi kết luận có điều kiện và mẫu số riêng.

## 8. Đối chiếu kỳ vọng với actual: phân tích khoảng cách có cấu trúc

### 8.1. Bảng forecast vs realized estimate

| Thành phần | Kỳ vọng đã khóa | Kết quả pilot / quy đổi điểm | Chênh lệch point |
| --- | ---: | ---: | ---: |
| Response uplift | +5,0 pp | +4,0 pp | **−1,0 pp** |
| Booking uplift | +3,0 pp | +2,2 pp | **−0,8 pp** |
| Support increase | ≤+0,5 pp | +0,4 pp | Còn dưới ngưỡng0,1 pp ở point |
| Extra bookings trên100k | 3.000 | 2.200 | **−800** |
| Gross contribution | 360m | 264m | **−96m** |
| Variable reminder cost | 50m | 50m | 0m theo giả định |
| Fixed setup | 18m | 18m | 0m theo giả định |
| Net point value | **292m** | **196m** | **−96m** |

Điểm estimate booking+2,2 pp **không có nghĩa effect thật chắc chắn thấp hơn +3 pp**: CI booking [0,50;3,90] vẫn bao gồm+3 pp. Vì vậy chênh−96m là **forecast-to-point-estimate gap**, chưa phải bằng chứng rằng giá trị thật thấp hơn business case 96m.

### 8.2. Phân rã chênh lệch theo các driver

Khi forecast khác actual, nên lần lượt kiểm tra:

1. **Volume:** eligible requests có đúng 100.000 như kế hoạch không? Tỷ lệ requests được nhắc thành công?
2. **Effect:** actual treatment effect so với forecast +3 pp là bao nhiêu, interval thế nào?
3. **Mix:** host tier, market, device, seasonality hoặc request complexity có khác?
4. **Fidelity:** reminder được gửi/đến đúng host và đúng thời điểm không?
5. **Margin:** contribution/booking thực có còn0,12 triệu?
6. **Variable cost:** phí gửi, retry, hỗ trợ và vận hành có đúng500 VND/request?
7. **Fixed cost:** build/setup có đúng18 triệu hay có cost overrun?
8. **Timing:** outcome đã mature? Có booking bị ghi nhận muộn?
9. **External changes:** pricing, supply, marketing, policy hoặc mùa vụ có đổi?
10. **Data quality:** duplicate, missing, identity mapping, source version có sai?

Không thể chỉ nhìn effect và kết luận “team triển khai kém”. Một forecast miss có thể do volume thấp, một metric sai, hiệu ứng khác giả định, chi phí tăng hoặc một biến cố ngoại sinh.

### 8.3. Tách forecast error khỏi estimation uncertainty

Có hai câu hỏi khác nhau:

- **Forecast point có lệch khỏi estimate hiện tại không?** Có: +3,0 pp kỳ vọng so với +2,2 pp point estimate, chênh−0,8 pp.
- **Dữ liệu có chứng minh hiệu ứng thật thấp hơn +3,0 pp không?** Chưa: +3,0 pp nằm trong CI[+0,50;+3,90] pp.

Khi so với target, có thể báo **ước lượng thấp hơn mục tiêu** nhưng phải kèm interval. Không dùng từ “missed target statistically” nếu chưa có phép kiểm định target/threshold tương ứng.

## 9. Tác động tài chính: point value, interval và ngưỡng hòa vốn

### 9.1. Business case ban đầu

Với100.000 eligible requests, effect dự kiến+3 pp và contribution0,12 triệu/booking:

- Incremental bookings kỳ vọng: **3.000**.
- Gross contribution: **360 triệu VND**.
- Variable reminder cost: **50 triệu VND**.
- Fixed build/setup: **18 triệu VND**.
- Net forecast: **292 triệu VND**.

### 9.2. Quy đổi point estimate sau pilot

Effect booking quan sát so với control là **+2,2 pp**. Nếu áp dụng cho100.000 requests có population tương tự:

\[
100.000\times0{,}022=\boxed{2.200\text{ booking tăng thêm (ước lượng)}}.
\]

\[
2.200\times0{,}12
=\boxed{264\text{ triệu VND contribution}}.
\]

\[
264-50-18
=\boxed{196\text{ triệu VND net point estimate}}.
\]

Chênh so với forecast:

\[
196-292=\boxed{-96\text{ triệu VND}}.
\]

Tỷ lệ thấp hơn forecast net point khoảng \(96/292\approx\boxed{32,9\%}\). Đây là **một đối chiếu point-to-point**, không phải con số đã được Finance ghi nhận.

### 9.3. Truyền bất định của effect vào scenario kinh tế

CI booking effect xấp xỉ **[+0,4968; +3,9032] pp**. Nếu giữ cố định volume100.000, margin0,12 triệu và cost68 triệu:

\[
\boxed{
NetValueRange_{\mathrm{conditional}}
=100.000\times0{,}12\times
[0{,}004968,\;0{,}039032]-68
}
\]

\[
\boxed{
\approx[-8{,}39;\;+400{,}39]\text{ triệu VND}.
}
\]

Dải này truyền **sampling uncertainty của booking effect** qua một công thức tuyến tính, trong khi coi volume, margin và chi phí là cố định. Nó **không** bao gồm uncertainty của forecast volume, host mix, contribution margin, support cost, implementation cost, external validity hoặc hiệu ứng thay đổi khi scale. Không gọi nó là “95% prediction interval của lợi nhuận thật”.

### 9.4. Tính break-even và xem CI có nằm trên ngưỡng không

Chi phí tổng trong kỳ kế hoạch là \(50+18=68\) triệu. Để hòa vốn:

\[
\boxed{
\Delta_{\mathrm{break-even}}
=\frac{68}{100.000\times0{,}12}
=0{,}005667
\approx\boxed{+0{,}5667\text{ pp}}.
}
\]

Point effect+2,2 pp cao hơn ngưỡng. Nhưng lower CI+0,4968 pp thấp hơn+0,5667 pp, nên khoảng vẫn cho phép kịch bản net âm nhẹ. Đồng thời support guardrail chưa được chứng minh. **Một point estimate dương không tự đủ để khuyến nghị rollout.**

### 9.5. Các giá trị chưa được tính trong business case

Mô hình hiện tại chưa bao gồm:

- chi phí support tăng thêm do reminder gây thắc mắc;
- chi phí host churn hoặc listing quality;
- cancellation, refund và payment failure nếu contribution chưa net các khoản đó;
- khác biệt margin theo market/host tier;
- cost retry, SMS/notification provider và monitoring;
- hiệu ứng mỏi thông báo khi host nhận nhiều reminders;
- tác động lâu dài tới response habits;
- opportunity cost của engineering, operations và support;
- thay đổi population hoặc treatment effect khi rollout rộng.

Vì vậy **196 triệu VND là một scenario net point theo giả định**, không phải realized accounting profit. Chỉ khi đối soát Finance ledger, cost và attribution thực mới có thể báo realized contribution.

## 10. Khuyến nghị từ bằng chứng: hold rollout rộng, tiếp tục kiểm chứng

### 10.1. Quyết định trong ví dụ

Với dữ liệu giả định:

- Booking uplift **+2,2 pp** có CI xấp xỉ [0,50;3,90] pp: tín hiệu tăng booking trong pilot.
- Response uplift **+4,0 pp** có CI [1,77;6,23] pp: tín hiệu cải thiện phản hồi.
- Support incidence **+0,4 pp** có CI [−0,45;1,25] pp: chưa loại trừ mức tăng vượt guardrail+0,5 pp.
- Net point scenario **196m** thấp hơn business case292m; khoảng quy đổi còn gồm net âm và dương lớn.

**Khuyến nghị:** chưa triển khai reminder trên toàn bộ100.000 requests. Giữ control làm mặc định trong lúc kiểm tra nguyên nhân tăng support, audit chất lượng delivery và thử nghiệm một phiên bản reminder/targeting đã được điều chỉnh. Nếu vận hành cần tiếp tục pilot, chỉ thực hiện theo giới hạn host và volume đã phê duyệt, có stop/rollback rõ; không tự mở rộng theo point estimate booking.

### 10.2. Hành động, owner và bằng chứng cần có

| Hành động | Owner giả định | Bằng chứng cần kiểm tra | Gate trước bước tiếp |
| --- | --- | --- | --- |
| Audit reminder delivery/time | Data Engineering | Assigned→sent→delivered, duplicate, delay | Coverage và identity khớp |
| Phân loại support contacts | Support Operations | Lý do liên hệ, timing, severity | Hiểu phần tăng+0,4 pp đến từ đâu |
| Review host experience | Product Research | Interview/usability, notification fatigue | Nội dung không gây hiểu lầm |
| Reconcile booking margin | Finance | Contribution/booking theo cohort | Margin0,12m có hợp lệ |
| Thiết kế confirmatory pilot | DATA_ANALYTICS + Product | Host randomization, power, sample plan | Primary + guardrail prespecified |
| Quyết định rollout/hold | Product + Operations | Effect, interval, guardrail, cost | Gate được phê duyệt trước |

Tên vai trò là **phân công minh họa**, không phải tên người hoặc tổ chức thực.

### 10.3. Khi nào nên mở rộng, điều chỉnh hay dừng?

- **Scale:** primary effect có giá trị và uncertainty đáp ứng gate đã định; guardrails đạt; data quality và capacity PASS; net value đủ tốt dưới scenario thận trọng.
- **Continue pilot:** tín hiệu tích cực nhưng interval còn cắt ngưỡng thực tiễn hoặc guardrail chưa được chứng minh; có phương án thu thêm bằng chứng có kiểm soát.
- **Adjust:** xác định được vấn đề delivery, message, timing hoặc phân khúc từ dữ liệu hợp lệ; phải coi thay đổi là phiên bản can thiệp mới và đánh giá lại.
- **Hold:** dữ liệu chưa mature, identity mismatch, event missing hoặc support risk chưa rõ.
- **Stop:** có harm vượt giới hạn, hiệu ứng không có giá trị theo decision threshold, hoặc chi phí/rủi ro vượt lợi ích.

Không chọn action bằng p-value một mình. Quyết định cần gắn **tác động, bất định, mức thiệt hại, khả năng đảo ngược, chi phí thông tin và guardrail**.

## 11. Viết memo đối chiếu forecast và actual

Một bản memo có thể dùng cấu trúc sau:

~~~text
DECISION
Chưa mở rộng toàn bộ; tiếp tục pilot có kiểm soát sau khi xác minh support.

WHAT WAS EXPECTED
+5 pp response; +3 pp confirmed booking; support increase <=+0.5 pp.
100k requests, 0.12m VND contribution per booking,
500 VND variable reminder cost, 18m fixed setup.
Expected net business case: 292m VND.

WHAT WAS OBSERVED
Response: 72% control vs 76% reminder (+4.0 pp).
Booking: 30.0% vs 32.2% (+2.2 pp).
Support incidence: 5.0% vs 5.4% (+0.4 pp).

HOW CERTAIN
Host-cluster CI for booking: +0.50..+3.90 pp.
Support CI: -0.45..+1.25 pp; upper bound exceeds +0.5 pp guardrail.
The booking CI still contains the +3 pp target.

FINANCIAL RECONCILIATION
Expected net: 292m; realized-effect point scenario: 196m.
Difference: -96m; conditional net range: -8.39..+400.39m.
Volume, margin and costs treated as fixed; not realized accounting profit.

RECOMMENDATION
Hold broad rollout; audit support reasons and delivery;
run a pre-specified host-randomized follow-up pilot.
Owner, next review date, decision gate and rollback trigger.
~~~

Memo phải đặt **quyết định trước**, nhưng evidence quan trọng phải đủ gần để người đọc kiểm tra. Không ghi “actual net 196m” nếu Finance chưa xác nhận; dùng “net point scenario theo giả định”.

## 12. Trực quan hóa forecast vs actual

### 12.1. Bảng variance bridge

Một waterfall/bridge có thể đi theo thứ tự:

1. **Expected net business case:** +292m.
2. **Booking effect point shortfall:** −96m.
3. **Expected/actual volume:** 100k/100k trong ví dụ, nên volume variance=0.
4. **Contribution margin variance:** 0 theo giả định cố định.
5. **Variable/fixed cost variance:** 0 theo giả định cố định.
6. **Actual net point scenario:** +196m.

Bridge này **không được hiển thị như accounting reconciliation đã kiểm toán**. Nó là một phân rã có chủ đích, với các driver chưa quan sát được gán 0 chỉ vì ví dụ giả định cố định. Trong hệ thống thật cần số thực tế và thứ tự decomposition nhất quán.

### 12.2. Hiển thị interval cùng target và break-even

Một biểu đồ hiệu ứng booking nên có:

- point estimate **+2,2 pp**;
- host-cluster CI **+0,50..+3,90 pp**;
- vạch **0 pp** (không có effect);
- vạch target **+3 pp**;
- vạch break-even **+0,5667 pp** nếu đang nói về economics;
- caption nói rõ interval là **CI của effect**, không phải forecast range đầy đủ.

Trên guardrail support, hướng tốt/xấu ngược với booking. Biểu đồ phải ghi **support increase ≤+0,5 pp** là threshold và upper bound +1,25 pp đang vượt ngưỡng. Không dùng màu xanh chỉ vì point estimate+0,4 thấp hơn+0,5.

### 12.3. Tránh biểu đồ làm sai câu chuyện

- Không đặt hai cột “target 3%” và “actual 2,2%” mà không nói target là **incremental pp**, không phải rate tổng.
- Không vẽ point estimate thành đường forecast chắc chắn.
- Không giấu khoảng bất định trong tooltip.
- Không dùng trục y cắt từ 29% đến33% để phóng đại 2,2 pp.
- Không đặt booking, response và support trên cùng thang mà không phân biệt hướng tốt/xấu.
- Không gọi interval biến đổi từ booking effect là “95% profit forecast” khi margin, cost và volume cố định.
- Không trình bày target nằm trong CI như “đã đạt mục tiêu”; CI chứa target chỉ nói dữ liệu chưa loại trừ giá trị đó.

## 13. Thực hành Python A: tạo dữ liệu cluster và đối soát kết quả

Các ô dưới đây dùng **Python 3, pandas, NumPy và matplotlib**, chạy nối tiếp trong một notebook. Không cần tải tệp ngoài. Bộ dữ liệu tạo 200 host clusters, mỗi host có100 requests. Các phân bố host rates được dựng để tổng hợp đúng bảng trong bài. **Code chưa được chạy trong lượt soạn thảo**; người học chạy từng ô và kiểm tra assertion.

### Ô 1 — Khóa kỳ đo và giả định business case

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

AS_OF = pd.Timestamp("2026-12-15T00:00:00Z")
PILOT_START = pd.Timestamp("2026-10-01T00:00:00Z")
PILOT_END_EXCLUSIVE = pd.Timestamp("2026-10-29T00:00:00Z")
OUTCOME_WINDOW_DAYS = 7

HOSTS_PER_ARM = 100
REQUESTS_PER_HOST = 100
ARMS = ["A","B"]
METRICS = [
    "response_24h",
    "booking_7d",
    "support_7d",
]

EXPECTED_RESPONSE_LIFT = 0.05
EXPECTED_BOOKING_LIFT = 0.03
SUPPORT_GUARDRAIL = 0.005
SCALE_REQUESTS = 100_000
MARGIN_M_PER_BOOKING = 0.12
REMINDER_COST_VND_PER_REQUEST = 500
FIXED_SETUP_COST_M = 18.0

VARIABLE_COST_M_PER_REQUEST = (
    REMINDER_COST_VND_PER_REQUEST/1_000_000
)
assert HOSTS_PER_ARM == 100
assert REQUESTS_PER_HOST == 100
assert AS_OF >= (
    PILOT_END_EXCLUSIVE
    +pd.Timedelta(days=OUTCOME_WINDOW_DAYS)
)
assert np.isclose(VARIABLE_COST_M_PER_REQUEST,.0005)
assert ARMS == ["A","B"]
print(AS_OF, PILOT_START, PILOT_END_EXCLUSIVE)
~~~

Cửa sổ outcome 7 ngày bắt đầu từ request đủ điều kiện; PILOT_END_EXCLUSIVE là mốc cuối của thời gian tạo request. Mốc as-of đủ xa để outcome của cohort cuối trưởng thành.

### Ô 2 — Tạo 200 host-level clusters

~~~python
response_A = [64]*50 + [80]*50
response_B = [68]*50 + [84]*50

booking_A = [24]*50 + [36]*50
booking_B = [26]*50 + [38]*40 + [40]*10

support_A = [2]*50 + [8]*50
support_B = [2]*45 + [8]*50 + [10]*5

host_rows = []
for arm,response,booking,support in [
    ("A",response_A,booking_A,support_A),
    ("B",response_B,booking_B,support_B),
]:
    assert len(response) == HOSTS_PER_ARM
    assert len(booking) == HOSTS_PER_ARM
    assert len(support) == HOSTS_PER_ARM
    for i,(r,b,s) in enumerate(
        zip(response,booking,support),start=1
    ):
        host_rows.append({
            "host_id":f"{arm}-H{i:03d}",
            "arm":arm,
            "eligible_requests":REQUESTS_PER_HOST,
            "response_24h_count":r,
            "booking_7d_count":b,
            "support_7d_count":s,
        })

hosts = pd.DataFrame(host_rows)
assert len(hosts) == 200
assert hosts["host_id"].is_unique
assert hosts.groupby("arm").size().to_dict() == {
    "A":100,"B":100
}
assert hosts["eligible_requests"].sum() == 20000
print(hosts.head().to_string(index=False))
~~~

### Ô 3 — Kiểm tra dữ liệu theo cluster

~~~python
count_cols = [
    "response_24h_count",
    "booking_7d_count",
    "support_7d_count",
]
assert hosts["eligible_requests"].gt(0).all()
assert hosts[count_cols].notna().all().all()
assert hosts[count_cols].ge(0).all().all()
assert hosts[count_cols].le(
    hosts["eligible_requests"],axis=0
).all().all()
assert hosts.groupby("arm")[
    "eligible_requests"
].sum().to_dict() == {
    "A":10000,"B":10000
}
assert hosts.groupby("arm")[
    "host_id"
].nunique().to_dict() == {
    "A":100,"B":100
}
assert (
    hosts["booking_7d_count"]
    <=hosts["response_24h_count"]
).all()
print("Cluster grain and count QA PASS")
~~~

### Ô 4 — Tạo host rates và summary theo arm

~~~python
hosts["response_rate"] = (
    hosts["response_24h_count"]
    /hosts["eligible_requests"]
)
hosts["booking_rate"] = (
    hosts["booking_7d_count"]
    /hosts["eligible_requests"]
)
hosts["support_rate"] = (
    hosts["support_7d_count"]
    /hosts["eligible_requests"]
)

summary = (
    hosts.groupby("arm")
    .agg(
        hosts=("host_id","nunique"),
        requests=("eligible_requests","sum"),
        response_count=("response_24h_count","sum"),
        booking_count=("booking_7d_count","sum"),
        support_count=("support_7d_count","sum"),
    )
    .reindex(ARMS)
)
summary["response_rate"] = (
    summary["response_count"]/summary["requests"]
)
summary["booking_rate"] = (
    summary["booking_count"]/summary["requests"]
)
summary["support_rate"] = (
    summary["support_count"]/summary["requests"]
)

assert summary["requests"].tolist() == [10000,10000]
assert summary["response_count"].tolist() == [7200,7600]
assert summary["booking_count"].tolist() == [3000,3220]
assert summary["support_count"].tolist() == [500,540]
np.testing.assert_allclose(
    summary["response_rate"],[.72,.76]
)
np.testing.assert_allclose(
    summary["booking_rate"],[.30,.322]
)
np.testing.assert_allclose(
    summary["support_rate"],[.05,.054]
)
print(summary.round(5).to_string())
~~~

### Ô 5 — Hàm tính CI ở cấp host clusters

~~~python
Z_95 = 1.96

def cluster_difference_ci(
    frame,rate_column,z=Z_95
):
    groups = {
        arm:frame.loc[
            frame["arm"].eq(arm),
            rate_column
        ].to_numpy()
        for arm in ARMS
    }
    a = groups["A"]
    b = groups["B"]
    if len(a)<2 or len(b)<2:
        raise ValueError("Need multiple clusters per arm")
    mean_a = float(a.mean())
    mean_b = float(b.mean())
    var_a = float(a.var(ddof=1))
    var_b = float(b.var(ddof=1))
    se = float(np.sqrt(
        var_a/len(a)+var_b/len(b)
    ))
    estimate = mean_b-mean_a
    return {
        "n_clusters_A":len(a),
        "n_clusters_B":len(b),
        "mean_A":mean_a,
        "mean_B":mean_b,
        "estimate":estimate,
        "se_cluster":se,
        "ci_low":estimate-z*se,
        "ci_high":estimate+z*se,
    }

response_ci = cluster_difference_ci(
    hosts,"response_rate"
)
booking_ci = cluster_difference_ci(
    hosts,"booking_rate"
)
support_ci = cluster_difference_ci(
    hosts,"support_rate"
)
assert response_ci["n_clusters_A"] == 100
assert booking_ci["n_clusters_B"] == 100
assert np.isclose(response_ci["estimate"],.04)
assert np.isclose(booking_ci["estimate"],.022)
assert np.isclose(support_ci["estimate"],.004)
print(response_ci,booking_ci,support_ci)
~~~

### Ô 6 — Đối soát interval dự kiến

~~~python
ci_table = pd.DataFrame([
    {"metric":"Response within 24h",**response_ci},
    {"metric":"Confirmed booking within 7d",**booking_ci},
    {"metric":"Support incidence within 7d",**support_ci},
])
for col in ["estimate","se_cluster","ci_low","ci_high"]:
    ci_table[col+"_pp"] = 100*ci_table[col]

np.testing.assert_allclose(
    ci_table["ci_low_pp"],
    [1.771341845,0.496770696,-0.450474757],
    atol=.002,
)
np.testing.assert_allclose(
    ci_table["ci_high_pp"],
    [6.228658155,3.903229304,1.250474757],
    atol=.002,
)
assert booking_ci["ci_low"] > 0
assert booking_ci["ci_high"] > EXPECTED_BOOKING_LIFT
assert booking_ci["ci_low"] < EXPECTED_BOOKING_LIFT
assert support_ci["ci_high"] > SUPPORT_GUARDRAIL
print(ci_table[[
    "metric","estimate_pp","ci_low_pp","ci_high_pp"
]].round(4).to_string(index=False))
~~~

Booking CI chứa target+3pp nhưng lower bound trên0; support CI upper bound vượt guardrail+0,5pp. **Hai kết luận không mâu thuẫn**: có bằng chứng booking tăng trong pilot, nhưng chưa chứng minh rủi ro support nằm trong giới hạn.

### Ô 7 — So forecast target với realized point estimate

~~~python
realized = {
    "response_lift":response_ci["estimate"],
    "booking_lift":booking_ci["estimate"],
    "support_increase":support_ci["estimate"],
}
variance = pd.DataFrame([
    {
        "metric":"Response within 24h",
        "expected_lift":EXPECTED_RESPONSE_LIFT,
        "realized_estimate":realized["response_lift"],
    },
    {
        "metric":"Confirmed booking within 7d",
        "expected_lift":EXPECTED_BOOKING_LIFT,
        "realized_estimate":realized["booking_lift"],
    },
])
variance["point_gap"] = (
    variance["realized_estimate"]
    -variance["expected_lift"]
)
variance["expected_attainment"] = (
    variance["realized_estimate"]
    /variance["expected_lift"]
)

assert np.isclose(
    variance.loc[0,"point_gap"],-.01
)
assert np.isclose(
    variance.loc[1,"point_gap"],-.008
)
assert np.isclose(
    variance.loc[0,"expected_attainment"],.8
)
assert np.isclose(
    variance.loc[1,"expected_attainment"],.7333333333333334
)
assert booking_ci["ci_low"] < EXPECTED_BOOKING_LIFT
assert booking_ci["ci_high"] > EXPECTED_BOOKING_LIFT
print(variance.round(5).to_string(index=False))
~~~

expected_attainment là so sánh point estimate với mục tiêu, **không phải xác suất đạt mục tiêu**. Vì booking CI còn chứa+3pp, không thể kết luận effect thật thấp hơn business-case target.

### Ô 8 — Reconcile expected net và actual point scenario

~~~python
expected_incremental_bookings = (
    SCALE_REQUESTS*EXPECTED_BOOKING_LIFT
)
actual_incremental_bookings = (
    SCALE_REQUESTS*realized["booking_lift"]
)
variable_cost_m = (
    SCALE_REQUESTS*VARIABLE_COST_M_PER_REQUEST
)
total_cost_m = (
    variable_cost_m+FIXED_SETUP_COST_M
)
expected_gross_contribution_m = (
    expected_incremental_bookings
    *MARGIN_M_PER_BOOKING
)
actual_gross_contribution_m = (
    actual_incremental_bookings
    *MARGIN_M_PER_BOOKING
)
expected_net_m = (
    expected_gross_contribution_m-total_cost_m
)
actual_net_m = (
    actual_gross_contribution_m-total_cost_m
)

assert expected_incremental_bookings == 3000
assert np.isclose(actual_incremental_bookings,2200)
assert np.isclose(variable_cost_m,50)
assert np.isclose(total_cost_m,68)
assert np.isclose(expected_gross_contribution_m,360)
assert np.isclose(actual_gross_contribution_m,264)
assert np.isclose(expected_net_m,292)
assert np.isclose(actual_net_m,196)
assert np.isclose(actual_net_m-expected_net_m,-96)

print({
    "expected_net_m":expected_net_m,
    "actual_point_net_m":actual_net_m,
    "gap_m":actual_net_m-expected_net_m,
    "relative_shortfall_pct":
        100*(actual_net_m/expected_net_m-1),
})
~~~


### Ô 9 — Khoảng bất định của net scenario và ngưỡng hòa vốn

~~~python
net_ci_low_m = booking_ci["ci_low"]*SCALE_REQUESTS*MARGIN_M_PER_BOOKING-total_cost_m
net_ci_high_m = booking_ci["ci_high"]*SCALE_REQUESTS*MARGIN_M_PER_BOOKING-total_cost_m
break_even_lift = total_cost_m/(SCALE_REQUESTS*MARGIN_M_PER_BOOKING)

assert np.isclose(net_ci_low_m,-8.38751643074292)
assert np.isclose(net_ci_high_m,400.38751643074335)
assert np.isclose(break_even_lift,.005666666666666667)
assert booking_ci["ci_low"] < break_even_lift
assert booking_ci["ci_high"] > break_even_lift
print({"conditional_net_low_m":net_ci_low_m,
       "conditional_net_high_m":net_ci_high_m,
       "break_even_lift_pp":100*break_even_lift})
~~~

CI effect được nhân với volume và margin rồi trừ cost cố định. Đây chỉ là **biến đổi tuyến tính có điều kiện**, không mô hình hóa phân phối đầy đủ của lợi nhuận.

### Ô 10 — Tạo bảng forecast-to-actual có cùng đơn vị

~~~python
forecast_actual = pd.DataFrame([
    {"driver":"Booking uplift","planned":EXPECTED_BOOKING_LIFT,
     "realized_point":realized["booking_lift"],"unit":"rate difference"},
    {"driver":"Response uplift","planned":EXPECTED_RESPONSE_LIFT,
     "realized_point":realized["response_lift"],"unit":"rate difference"},
    {"driver":"Extra bookings at 100k","planned":expected_incremental_bookings,
     "realized_point":actual_incremental_bookings,"unit":"incremental bookings"},
    {"driver":"Gross contribution","planned":expected_gross_contribution_m,
     "realized_point":actual_gross_contribution_m,"unit":"million VND"},
    {"driver":"Net value","planned":expected_net_m,
     "realized_point":actual_net_m,"unit":"million VND"},
])
forecast_actual["gap"] = forecast_actual["realized_point"]-forecast_actual["planned"]
assert np.isclose(forecast_actual.loc[0,"gap"],-.008)
assert np.isclose(forecast_actual.loc[2,"gap"],-800)
assert np.isclose(forecast_actual.loc[4,"gap"],-96)
assert forecast_actual["unit"].nunique() == 3
print(forecast_actual.round(4).to_string(index=False))
~~~

Không cộng hoặc so sánh trực tiếp gap của rate, bookings và triệu VND. Cột unit giúp ngăn một variance bridge trộn các đại lượng khác đơn vị.

### Ô 11 — Kiểm tra target có còn tương thích với CI không

~~~python
booking_target_compatible = (
    booking_ci["ci_low"] <= EXPECTED_BOOKING_LIFT <= booking_ci["ci_high"]
)
response_target_compatible = (
    response_ci["ci_low"] <= EXPECTED_RESPONSE_LIFT <= response_ci["ci_high"]
)
booking_positive_evidence = booking_ci["ci_low"] > 0
support_guardrail_demonstrated = support_ci["ci_high"] < SUPPORT_GUARDRAIL

assert booking_target_compatible
assert response_target_compatible
assert booking_positive_evidence
assert not support_guardrail_demonstrated

interpretation = {
    "booking_effect_interval_excludes_zero":booking_positive_evidence,
    "booking_target_plus_3pp_inside_CI":booking_target_compatible,
    "response_target_plus_5pp_inside_CI":response_target_compatible,
    "support_guardrail_upper_bound_below_0_5pp":support_guardrail_demonstrated,
}
print(interpretation)
~~~

Một target nằm trong CI **không có nghĩa đã đạt target**; nó có nghĩa dữ liệu hiện tại chưa loại trừ mức effect đó. Ngược lại, point estimate thấp hơn target không đủ chứng minh effect thật thấp hơn target.

### Ô 12 — Biểu đồ hiệu ứng, target và guardrail

~~~python
effects = pd.DataFrame([
    {"metric":"Response within 24h","estimate_pp":100*response_ci["estimate"],
     "low_pp":100*response_ci["ci_low"],"high_pp":100*response_ci["ci_high"]},
    {"metric":"Confirmed booking within 7d","estimate_pp":100*booking_ci["estimate"],
     "low_pp":100*booking_ci["ci_low"],"high_pp":100*booking_ci["ci_high"]},
    {"metric":"Support incidence within 7d","estimate_pp":100*support_ci["estimate"],
     "low_pp":100*support_ci["ci_low"],"high_pp":100*support_ci["ci_high"]},
])
fig,ax = plt.subplots(figsize=(10,5))
for idx,row in enumerate(effects.itertuples(index=False)):
    ax.errorbar(row.estimate_pp,idx,
        xerr=[[row.estimate_pp-row.low_pp],
              [row.high_pp-row.estimate_pp]],
        fmt="o",capsize=5)
    ax.annotate(f"{row.estimate_pp:+.2f} pp",
        (row.estimate_pp,idx),xytext=(6,7),
        textcoords="offset points")
ax.axvline(0,linestyle="--",label="No effect")
ax.axvline(3,linestyle=":",label="Booking target +3 pp")
ax.axvline(.5,linestyle="-.",label="Support guardrail +0.5 pp")
ax.set_yticks(range(len(effects)))
ax.set_yticklabels(effects["metric"])
ax.set(xlabel="Treatment − control (percentage points)",
       title="Pilot effect estimates and approximate host-cluster 95% CI")
ax.legend()
ax.invert_yaxis()
plt.tight_layout()
plt.show()
assert len(effects) == 3
assert effects.loc[2,"high_pp"] > .5
~~~

Trên hình này các đường target/guardrail có **ý nghĩa khác nhau**. Booking target+3pp là kỳ vọng hiệu ứng; support+0,5pp là giới hạn rủi ro; vạch0 là không có chênh lệch. Caption phải ghi support tăng là hướng bất lợi.

### Ô 13 — So sánh business-case net với net point scenario

~~~python
value_comparison = pd.DataFrame({
    "scenario":["Initial business case","Pilot effect point scenario"],
    "gross_contribution_m":[expected_gross_contribution_m,actual_gross_contribution_m],
    "variable_cost_m":[variable_cost_m,variable_cost_m],
    "fixed_cost_m":[FIXED_SETUP_COST_M,FIXED_SETUP_COST_M],
    "net_m":[expected_net_m,actual_net_m],
})
assert value_comparison["net_m"].tolist() == [292.0,196.0]
assert np.isclose(value_comparison.loc[1,"net_m"]-value_comparison.loc[0,"net_m"],-96)
fig,ax = plt.subplots(figsize=(8,4))
bars = ax.bar(value_comparison["scenario"],value_comparison["net_m"])
for bar,value in zip(bars,value_comparison["net_m"]):
    ax.annotate(f"{value:.0f}m VND",
        (bar.get_x()+bar.get_width()/2,bar.get_height()),
        xytext=(0,5),textcoords="offset points",ha="center")
ax.set(ylabel="Conditional net scenario (million VND)",
       title="Business case vs pilot point estimate")
plt.xticks(rotation=10)
plt.tight_layout()
plt.show()
~~~

Đây là **hai point scenarios** với cùng volume, margin và costs giả định; chưa phải accounting reconciliation. Nếu actual volume, reminder delivery hoặc cost khác, phải tính variance từng driver thay vì giữ các dòng chi phí bằng nhau.

### Ô 14 — Sensitivity theo volume và contribution margin

~~~python
volume_scenarios = [50000,100000,150000]
margin_scenarios = [.08,.12,.16]
sensitivity_rows = []
for volume in volume_scenarios:
    for margin in margin_scenarios:
        sensitivity_rows.append({
            "requests":volume,
            "margin_m":margin,
            "point_net_m":volume*booking_ci["estimate"]*margin
                -volume*VARIABLE_COST_M_PER_REQUEST-FIXED_SETUP_COST_M,
            "low_net_m":volume*booking_ci["ci_low"]*margin
                -volume*VARIABLE_COST_M_PER_REQUEST-FIXED_SETUP_COST_M,
            "high_net_m":volume*booking_ci["ci_high"]*margin
                -volume*VARIABLE_COST_M_PER_REQUEST-FIXED_SETUP_COST_M,
        })
sensitivity = pd.DataFrame(sensitivity_rows)
assert sensitivity.shape == (9,5)
assert (sensitivity["low_net_m"]<=sensitivity["point_net_m"]).all()
assert (sensitivity["point_net_m"]<=sensitivity["high_net_m"]).all()
assert np.isclose(
    sensitivity.loc[
        sensitivity["requests"].eq(100000)&sensitivity["margin_m"].eq(.12),
        "point_net_m",
    ].iloc[0],196)
print(sensitivity.round(2).to_string(index=False))
~~~

Sensitivity table cho thấy net value phụ thuộc cả volume và margin. Nó vẫn giả định effect và variable cost/request giữ nguyên khi scale; nếu host mix, capacity hoặc notification fatigue thay đổi, cần một mô hình hiệu ứng theo quy mô.

### Ô 15 — Leave-one-host-out influence check

~~~python
loo_effects = []
for arm_to_drop in ARMS:
    arm_hosts = hosts.loc[hosts["arm"].eq(arm_to_drop)].copy()
    other_hosts = hosts.loc[hosts["arm"].ne(arm_to_drop)].copy()
    for host_id in arm_hosts["host_id"]:
        reduced = pd.concat([
            arm_hosts.loc[arm_hosts["host_id"].ne(host_id)],
            other_hosts,
        ],ignore_index=True)
        reduced_means = reduced.groupby("arm")["booking_rate"].mean()
        loo_effects.append({
            "dropped_arm":arm_to_drop,
            "dropped_host":host_id,
            "booking_effect":reduced_means["B"]-reduced_means["A"],
        })
loo = pd.DataFrame(loo_effects)
assert len(loo) == 200
assert loo["booking_effect"].notna().all()
assert loo["booking_effect"].between(.015,.03).all()
print({
    "full_effect":booking_ci["estimate"],
    "loo_min":loo["booking_effect"].min(),
    "loo_max":loo["booking_effect"].max(),
})
~~~

Đây là kiểm tra **độ nhạy với một host**, không phải interval thay thế hoặc kiểm định chính thức. Nếu một cluster làm thay đổi mạnh kết luận, cần điều tra dữ liệu và báo rõ, không tự xóa cluster đó.

### Ô 16 — Bootstrap theo host clusters

~~~python
rng = np.random.default_rng(20261215)
a_hosts = hosts.loc[hosts["arm"].eq("A"),"booking_rate"].to_numpy()
b_hosts = hosts.loc[hosts["arm"].eq("B"),"booking_rate"].to_numpy()
bootstrap_deltas = np.empty(5000)
for i in range(len(bootstrap_deltas)):
    a_sample = rng.choice(a_hosts,size=len(a_hosts),replace=True)
    b_sample = rng.choice(b_hosts,size=len(b_hosts),replace=True)
    bootstrap_deltas[i] = b_sample.mean()-a_sample.mean()
bootstrap_ci = np.quantile(bootstrap_deltas,[.025,.975])
assert len(bootstrap_deltas) == 5000
assert bootstrap_ci[0] < booking_ci["estimate"]
assert bootstrap_ci[1] > booking_ci["estimate"]
assert bootstrap_ci[0] < bootstrap_ci[1]
print({
    "cluster_bootstrap_low_pp":100*bootstrap_ci[0],
    "cluster_bootstrap_high_pp":100*bootstrap_ci[1],
    "cluster_normal_low_pp":100*booking_ci["ci_low"],
    "cluster_normal_high_pp":100*booking_ci["ci_high"],
})
~~~

Bootstrap phải resample **host clusters**, không resample từng request riêng lẻ. Percentile bootstrap là một cách kiểm tra độ nhạy; nó không sửa randomization failure, missingness hoặc các vấn đề đo lường.

### Ô 17 — Tạo decision gate từ primary và guardrail

~~~python
primary_gate = booking_ci["ci_low"]>0
support_safety_gate = support_ci["ci_high"]<SUPPORT_GUARDRAIL
data_quality_gate = True  # synthetic data only
economic_downside_gate = net_ci_low_m>=0

if primary_gate and support_safety_gate and data_quality_gate and economic_downside_gate:
    recommendation = "CONSIDER_SCALE"
else:
    recommendation = "HOLD_AND_RUN_FOLLOW_UP"

assert primary_gate
assert not support_safety_gate
assert not economic_downside_gate
assert recommendation == "HOLD_AND_RUN_FOLLOW_UP"
print({
    "primary_gate":primary_gate,
    "support_safety_gate":support_safety_gate,
    "data_quality_gate":data_quality_gate,
    "economic_downside_gate":economic_downside_gate,
    "recommendation":recommendation,
})
~~~

Trong ví dụ, primary có tín hiệu dương nhưng support upper bound vượt threshold và net lower bound âm; do đó rule minh họa trả về **hold and follow-up**. data_quality_gate=True chỉ áp dụng cho dữ liệu tổng hợp đã dựng, không chứng minh nguồn thật đã được audit.

### Ô 18 — Scorecard bàn giao có assumption và caveat

~~~python
handoff = pd.DataFrame([{
    "analysis_id":"host_reminder_plan_vs_actual_v1",
    "data_type":"SYNTHETIC_TRAINING_DATA",
    "pilot_start_utc":str(PILOT_START),
    "pilot_end_exclusive_utc":str(PILOT_END_EXCLUSIVE),
    "as_of_utc":str(AS_OF),
    "outcome_window_days":OUTCOME_WINDOW_DAYS,
    "randomization_unit":"host cluster",
    "hosts_per_arm":HOSTS_PER_ARM,
    "requests_per_host":REQUESTS_PER_HOST,
    "requests_per_arm":10000,
    "planned_response_lift_pp":100*EXPECTED_RESPONSE_LIFT,
    "observed_response_lift_pp":100*response_ci["estimate"],
    "planned_booking_lift_pp":100*EXPECTED_BOOKING_LIFT,
    "observed_booking_lift_pp":100*booking_ci["estimate"],
    "booking_ci_low_pp":100*booking_ci["ci_low"],
    "booking_ci_high_pp":100*booking_ci["ci_high"],
    "support_guardrail_pp":100*SUPPORT_GUARDRAIL,
    "observed_support_lift_pp":100*support_ci["estimate"],
    "support_ci_low_pp":100*support_ci["ci_low"],
    "support_ci_high_pp":100*support_ci["ci_high"],
    "planned_net_m":expected_net_m,
    "actual_point_net_m":actual_net_m,
    "net_gap_m":actual_net_m-expected_net_m,
    "conditional_net_ci_low_m":net_ci_low_m,
    "conditional_net_ci_high_m":net_ci_high_m,
    "break_even_lift_pp":100*break_even_lift,
    "primary_gate":primary_gate,
    "support_gate":support_safety_gate,
    "recommendation":recommendation,
    "causal_scope":"pilot host-randomized effect under assumptions",
    "rollout_scope":"not established by pilot alone",
}])
assert len(handoff)==1
assert handoff.shape[1]>=25
assert handoff.loc[0,"recommendation"]=="HOLD_AND_RUN_FOLLOW_UP"
assert handoff.loc[0,"data_type"]=="SYNTHETIC_TRAINING_DATA"
print(handoff.round(4).to_string(index=False))
~~~


## 14. SQL minh họa: dựng outcome đúng grain và đối soát theo cluster

Hai truy vấn sau dùng **PostgreSQL minh họa**, không kết nối hoặc chạy trên database thật. Giả định:

- host_assignments: một dòng/host, có arm và experiment version;
- eligible_requests: một dòng/request canonical, có host, created time và eligibility;
- host_responses, booking_events, support_contacts: event tables có request_id và event timestamps;
- các bảng nguồn đã có dedupe/canonicalization hoặc được xử lý trước query.

### 14.1. Một dòng mỗi request, rồi mới aggregate về host

~~~sql
WITH assigned_hosts AS (
    SELECT host_id, arm, experiment_version
    FROM host_assignments
    WHERE experiment_version = 'host_reminder_v1'
),
eligible AS (
    SELECT
        r.request_id,
        r.host_id,
        r.created_at_utc,
        a.arm
    FROM eligible_requests AS r
    JOIN assigned_hosts AS a
      ON a.host_id = r.host_id
    WHERE r.is_eligible = TRUE
      AND r.created_at_utc >=
          TIMESTAMPTZ '2026-10-01 00:00:00+00'
      AND r.created_at_utc <
          TIMESTAMPTZ '2026-10-29 00:00:00+00'
),
request_outcomes AS (
    SELECT
        e.request_id,
        e.host_id,
        e.arm,
        CASE WHEN EXISTS (
            SELECT 1
            FROM host_responses AS h
            WHERE h.request_id = e.request_id
              AND h.responded_at_utc >= e.created_at_utc
              AND h.responded_at_utc <
                  e.created_at_utc + INTERVAL '24 hours'
              AND h.is_valid = TRUE
        ) THEN 1 ELSE 0 END AS response_24h,
        CASE WHEN EXISTS (
            SELECT 1
            FROM booking_events AS b
            WHERE b.request_id = e.request_id
              AND b.confirmed_at_utc >= e.created_at_utc
              AND b.confirmed_at_utc <
                  e.created_at_utc + INTERVAL '7 days'
              AND b.is_valid_confirmed = TRUE
        ) THEN 1 ELSE 0 END AS booking_7d,
        CASE WHEN EXISTS (
            SELECT 1
            FROM support_contacts AS s
            WHERE s.request_id = e.request_id
              AND s.contact_at_utc >= e.created_at_utc
              AND s.contact_at_utc <
                  e.created_at_utc + INTERVAL '7 days'
              AND s.is_valid_contact = TRUE
        ) THEN 1 ELSE 0 END AS support_7d
    FROM eligible AS e
),
host_facts AS (
    SELECT
        host_id,
        arm,
        COUNT(*) AS eligible_requests,
        SUM(response_24h) AS response_24h_count,
        SUM(booking_7d) AS booking_7d_count,
        SUM(support_7d) AS support_7d_count,
        AVG(response_24h::numeric) AS response_rate,
        AVG(booking_7d::numeric) AS booking_rate,
        AVG(support_7d::numeric) AS support_rate
    FROM request_outcomes
    GROUP BY host_id, arm
)
SELECT *
FROM host_facts
ORDER BY arm, host_id;
~~~

EXISTS giữ mỗi request tối đa một lần cho từng outcome, dù có nhiều event. Tuy nhiên, host_assignments vẫn phải unique theo host; nếu assignment trùng hoặc host bị gán cả hai arm thì phải xử lý conflict trước. Query cũng giả định event timestamp và status hợp lệ; cần thêm as-of, late-arrival và maturity filters theo data contract thực.

### 14.2. Cluster-level estimate và khoảng tin cậy xấp xỉ

Truy vấn này giả định kết quả request_outcomes ở mục 14.1 đã được lưu thành temporary table hoặc view cùng tên. Trong hệ thống thật, staging relation phải có phiên bản, mốc as-of và kiểm tra uniqueness rõ ràng.

~~~sql
WITH host_facts AS (
    SELECT
        host_id,
        arm,
        AVG(response_24h::numeric) AS response_rate,
        AVG(booking_7d::numeric) AS booking_rate,
        AVG(support_7d::numeric) AS support_rate
    FROM request_outcomes
    GROUP BY host_id, arm
),
long_metrics AS (
    SELECT host_id, arm, metric, rate
    FROM host_facts
    CROSS JOIN LATERAL (
        VALUES
          ('response_24h', response_rate),
          ('booking_7d', booking_rate),
          ('support_7d', support_rate)
    ) AS v(metric, rate)
),
arm_stats AS (
    SELECT
        metric,
        arm,
        COUNT(*) AS n_hosts,
        AVG(rate) AS mean_rate,
        VAR_SAMP(rate) AS sample_variance
    FROM long_metrics
    GROUP BY metric, arm
),
paired AS (
    SELECT
        metric,
        MAX(n_hosts) FILTER (WHERE arm='A') AS hosts_a,
        MAX(n_hosts) FILTER (WHERE arm='B') AS hosts_b,
        MAX(mean_rate) FILTER (WHERE arm='A') AS mean_a,
        MAX(mean_rate) FILTER (WHERE arm='B') AS mean_b,
        MAX(sample_variance) FILTER (WHERE arm='A') AS var_a,
        MAX(sample_variance) FILTER (WHERE arm='B') AS var_b
    FROM arm_stats
    GROUP BY metric
),
effects AS (
    SELECT
        *,
        mean_b-mean_a AS effect,
        SQRT(
            var_a/NULLIF(hosts_a,0)
            +var_b/NULLIF(hosts_b,0)
        ) AS cluster_se
    FROM paired
)
SELECT
    metric,
    hosts_a,
    hosts_b,
    effect,
    cluster_se,
    effect-1.96*cluster_se AS ci_low_approx,
    effect+1.96*cluster_se AS ci_high_approx
FROM effects
ORDER BY metric;
~~~

Đây là normal approximation từ host-level rates với các clusters độc lập giữa arm. Khi số cluster ít, size không cân bằng, hoặc có stratification/matching, cần phương pháp phù hợp hơn. Không dùng query này để thay cho randomization audit, balance check hay kiểm tra contamination.

## 15. Quản trị forecast và actual sau khi pilot kết thúc

### 15.1. Lưu forecast version bất biến

Một quy trình tốt có ít nhất ba bản ghi:

1. **Original approved forecast:** dự báo đã phê duyệt trước can thiệp, không ghi đè.
2. **Pilot readout:** effect, interval, fidelity, guardrails, data quality và actual costs.
3. **Revised forecast:** kịch bản mới dựa trên evidence mới, nêu rõ thay đổi assumptions và ngày hiệu lực.

Nếu volume dự kiến 100.000 nhưng actual đủ điều kiện chỉ 82.000, cần phân rã:
- forecast volume100k → eligible actual82k;
- effect assumption+3pp → estimate+2,2pp;
- contribution assumption0,12m → Finance actual?;
- variable cost500 VND/request → actual?;
- fixed cost18m → actual?;
- time horizon một kỳ → thực tế đã theo dõi đủ chưa?

Không dùng một con số “forecast variance” duy nhất để đổ mọi nguyên nhân vào hiệu ứng sản phẩm.

### 15.2. Tách ba sổ số liệu

| Sổ | Nội dung | Ai xác nhận |
| --- | --- | --- |
| **Measurement ledger** | Requests, assignments, outcomes, timestamps, source versions | Data owner |
| **Experiment/impact ledger** | Estimand, effect, CI, randomization, guardrails, limitations | DATA_ANALYTICS |
| **Finance ledger** | Contribution, variable/fixed costs, realized net, accounting treatment | Finance |

Kết quả phân tích có thể là cơ sở ra quyết định, nhưng không thay thế xác nhận kế toán. Mọi con số financial trong report cần trạng thái **forecast, scenario, estimated incremental contribution hoặc realized accounting result**.

### 15.3. Theo dõi các mốc sau quyết định

- Ngày kết thúc enrollment và thời điểm cohort đủ maturity.
- Ngày chốt data quality / event reconciliation.
- Ngày readout primary + guardrail.
- Ngày xác nhận chi phí và contribution từ Finance.
- Ngày review tiếp theo sau thay đổi can thiệp.
- Owner và người phê duyệt scale/hold/stop.
- Ngưỡng rollback nếu support, host opt-out hoặc service reliability vượt giới hạn.

Một recommendation tốt có **điều kiện kích hoạt** và **điều kiện dừng**, không chỉ có động từ “triển khai”.

## 16. Những sai lầm thường gặp khi đối chiếu kỳ vọng và actual

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| So target với actual rate tổng thay vì incremental effect | So sai đại lượng | Dùng cùng baseline, denominator và control |
| Lấy forecast point làm “ground truth” | Kỳ vọng bị coi như sự thật | Ghi rõ forecast là giả định/kịch bản |
| Chỉ báo estimate, không có interval | Che độ bất định | Hiển thị CI/credible interval phù hợp |
| Estimate dưới target nên gọi dự án thất bại | Bỏ qua target có thể còn nằm trong CI | Kiểm tra interval so với threshold |
| Effect dương nên scale ngay | Bỏ qua guardrail và downside | Đọc primary + guardrails + cost |
| Trừ số actual khỏi forecast rồi gọi causal impact | Forecast variance bị nhầm với treatment effect | Dùng đối chứng/counterfactual |
| So nhóm đã exposed với nhóm chưa exposed tự chọn | Selection bias | Phân tích theo assignment/ITT |
| Xem requests là independent khi randomize host | SE quá nhỏ | Cluster-level inference |
| Tính support bằng số tickets / requests | Đổi metric incidence thành event count | Chốt một request có ticket hay không |
| Đếm nhiều booking event thành nhiều converted requests | Phóng đại numerator | Canonical request-level outcome |
| Dùng cohort chưa đủ 7 ngày | Right censoring/maturity bias | Snapshot và cohort maturity |
| Giữ cost/volume cố định mà gọi ROI realized | Ngoại suy quá mức | Gắn nhãn conditional scenario |
| Quên support burden trong net contribution | Lợi ích bị thổi phồng | Định giá guardrails và downstream costs |
| Đổi target sau khi xem kết quả | Hindsight bias | Khóa business case, version mọi thay đổi |
| Chọn segment tốt nhất sau khi thử nhiều lát cắt | Multiple testing/cherry-picking | Prespecify hoặc gắn nhãn exploratory |
| Dùng một forecast variance duy nhất | Không xác định driver | Bridge volume/effect/mix/margin/cost |
| Gọi CI effect là prediction interval net profit | Diễn giải sai uncertainty | Ghi rõ dải chỉ truyền effect uncertainty |
| Không gắn owner và mốc quyết định | Phân tích không dẫn tới hành động | Memo có action, trigger, date, rollback |


## 17. Bài tập thực hành

**Bài 1 — Phân biệt các khái niệm.** Với business case nhắc host, hãy nêu đâu là target, assumption, forecast, observed outcome và incremental effect. Vì sao con số 292 triệu VND không phải lợi nhuận đã ghi nhận?

**Bài 2 — Metric contract.** Viết numerator/denominator của response within24h, confirmed booking within7d và support incidence. Vì sao support ticket count không tương đương support incidence?

**Bài 3 — Thiết kế.** Vì sao randomize theo host thay vì request? Đơn vị nào quyết định cách tính sai số chuẩn? Nêu hai rủi ro nếu dùng 20.000 requests như IID.

**Bài 4 — Tái tạo tỷ lệ.** Tính response, booking và support rate ở hai arm từ counts trong bảng kết quả. Tính ba chênh lệch B−A theo pp.

**Bài 5 — Đọc CI.** Diễn giải booking effect +2,2 pp với CI[+0,50;+3,90] pp. Có bằng chứng effect dương trong pilot không? Target+3 pp có còn tương thích với dữ liệu?

**Bài 6 — Guardrail.** Support effect là +0,4 pp với CI[−0,45;+1,25] pp, guardrail tăng không quá+0,5 pp. Có thể xác nhận guardrail đạt không? Vì sao point estimate không đủ?

**Bài 7 — Forecast attainment.** So expected booking uplift+3 pp với realized point+2,2 pp. Tính gap và expected attainment. Tại sao không gọi là xác suất đạt target?

**Bài 8 — Response target.** Expected response uplift+5 pp, actual point+4 pp, CI[+1,77;+6,23] pp. Có thể kết luận effect thật dưới+5 pp không?

**Bài 9 — Financial bridge.** Tính expected extra bookings, gross contribution, variable cost, fixed cost và net forecast cho100.000 requests.

**Bài 10 — Actual point scenario.** Dùng uplift+2,2 pp để tính extra bookings, contribution, net scenario và gap so với forecast. Vì sao đây không phải accounting profit?

**Bài 11 — Khoảng kinh tế.** Chuyển booking effect CI[+0,4968;+3,9032] pp sang net scenario cho100.000 requests với margin0,12 triệu và cost68 triệu. Cận dưới có thể âm không? Vì sao?

**Bài 12 — Break-even.** Tính uplift hòa vốn. So với point estimate và lower CI. Điều này có ý nghĩa gì đối với recommendation?

**Bài 13 — Phân rã variance.** Nêu ít nhất sáu driver có thể giải thích chênh forecast–actual. Chỉ ra driver nào trong ví dụ đang bị giữ cố định theo giả định.

**Bài 14 — Recommendation.** Viết quyết định cho tình huống booking CI dương nhưng support guardrail chưa chứng minh. Có nên scale toàn bộ ngay không? Nêu điều kiện cho follow-up pilot.

**Bài 15 — SQL/data quality.** Vì sao cần aggregate mỗi request trước khi aggregate host? Giải thích vai trò EXISTS, assignment uniqueness, as-of và maturity.

**Bài 16 — Decision memo.** Viết 8–10 câu cho Product/Operations/Finance: kỳ vọng ban đầu, actual, CI, guardrail, chênh financial, các giả định, recommendation, owner và mốc review. Không gọi forecast variance là causal effect hoặc scenario net là realized profit.

## 18. Đáp án tự đối chiếu

1. **Bài 1:** Target là **+3 pp booking** và **+5 pp response**, support increase không quá+0,5 pp. Assumptions gồm volume100k, contribution0,12m/booking, reminder500 VND/request và fixed cost18m. Forecast net292m là phép tính có điều kiện từ các giả định; observed outcome là counts/rates A/B; incremental effect là B−A trong host-randomized pilot. 292m chưa phải Finance ledger/realized profit.

2. **Bài 2:** Response numerator là requests có host response trong24h, denominator mọi eligible requests. Booking numerator là requests có confirmed booking trong7d, denominator mọi eligible requests. Support numerator là requests có ít nhất một support contact trong7d, denominator mọi eligible requests. Một request có nhiều ticket vẫn chỉ tính một trong incidence; event count đo burden khác metric.

3. **Bài 3:** Host randomization giúp một host chỉ nhận một policy và giảm contamination giữa requests của cùng host. Treatment unit là **host cluster**; standard error phải xét 100 hosts/arm. Nếu coi requests IID, tương quan trong host bị bỏ qua và interval có thể quá hẹp; đồng thời giả số đơn vị randomization sai.

4. **Bài 4:** Response A7200/10000=72%, B7600/10000=76%, delta**+4,0 pp**. Booking A3000/10000=30%, B3220/10000=32,2%, delta**+2,2 pp**. Support A500/10000=5%, B540/10000=5,4%, delta**+0,4 pp**.

5. **Bài 5:** Booking effect ước lượng+2,2 pp; CI95% xấp xỉ theo host[+0,50;+3,90] pp không chứa0, nên có bằng chứng về booking increase trong pilot dưới assumptions của thiết kế. +3 pp vẫn nằm trong khoảng, nên chưa có bằng chứng effect thật thấp hơn target. Không có nghĩa target đã được xác nhận đạt.

6. **Bài 6:** Không. Upper CI+1,25 pp lớn hơn guardrail+0,5 pp, nên chưa chứng minh support increase nằm trong mức chấp nhận. Point+0,4 thấp hơn ngưỡng chỉ là estimate trung tâm; uncertainty còn cho phép mức tăng lớn hơn.

7. **Bài 7:** Gap \(2,2-3,0=\boxed{-0,8\text{ pp}}\). Expected attainment \(2,2/3,0=\boxed{73,3\%}\). Đây là tỷ số giữa point estimate và target, không phải probability; CI của booking effect vẫn chứa+3 pp.

8. **Bài 8:** Chưa thể kết luận effect thật dưới+5 pp vì+5 pp nằm trong CI[+1,77;+6,23] pp. Có thể nói point estimate thấp hơn target1 pp nhưng uncertainty chưa loại trừ target.

9. **Bài 9:** Extra bookings \(100000×0,03=3000\). Gross contribution \(3000×0,12=360\) triệu. Variable cost \(100000×500=50\) triệu. Fixed18 triệu. Net forecast \(360-50-18=\boxed{292\text{ triệu VND}}\).

10. **Bài 10:** Extra bookings point \(100000×0,022=2200\). Gross contribution264 triệu. Total costs68 triệu. Net point scenario \(264-68=\boxed{196\text{ triệu VND}}\). Gap so với forecast **−96 triệu**, tương đương point scenario thấp hơn khoảng32,9%. Đây không phải accounting profit vì volume/margin/cost và attribution vẫn là giả định.

11. **Bài 11:** Booking effect CI dạng tỷ lệ [0,0049677;0,0390323]. Gross contribution range \(100000×0,12×CI\) khoảng[59,61;468,39] triệu; trừ68 triệu thành **[−8,39;+400,39] triệu**. Cận dưới âm vì lower effect chưa vượt break-even; interval không bao gồm uncertainty của volume, margin và costs.

12. **Bài 12:** Break-even \(68/(100000×0,12)=0,0056667=\boxed{+0,5667\text{ pp}}\). Point+2,2 pp cao hơn, nhưng lower CI+0,4968 pp thấp hơn. Có thể có net âm trong dải phù hợp; recommendation cần xét downside và support guardrail, không chỉ point.

13. **Bài 13:** Driver gồm volume, effect, host/request mix, treatment fidelity, margin, variable cost, fixed cost, outcome maturity, external changes và data quality. Trong bài volume100k, margin0,12m, variable500VND, fixed18m và horizon được giữ cố định để làm phép tính; production phải thay bằng actual đã đối soát.

14. **Bài 14:** Chưa scale toàn bộ vì support upper CI vượt+0,5 pp dù booking CI dương. Giữ control mặc định, audit reminder delivery và support reasons, xác nhận chi phí/margin, thiết kế follow-up host-randomized với primary/guardrail và stop rule prespecified. Chỉ mở rộng khi support gate, data quality, economics và capacity đạt tiêu chí đã duyệt.

15. **Bài 15:** Một request có thể nhiều response/booking/support events; join raw events trực tiếp có thể fanout. EXISTS tạo indicator 0/1 mỗi request, sau đó group theo host để tạo cluster rate. Assignment phải unique theo host và arm; as-of chặn late arrivals, maturity bảo đảm đủ7-day window.

16. **Bài 16:** Ví dụ memo: “Business case ban đầu dự kiến response uplift+5 pp, confirmed booking uplift+3 pp và support incidence không tăng quá+0,5 pp. Trên pilot giả định randomize theo host với100 hosts mỗi arm, response tăng+4 pp và booking tăng+2,2 pp so với control. Booking CI host-cluster xấp xỉ[+0,50;+3,90] pp, do đó có tín hiệu booking dương và target+3 pp vẫn nằm trong khoảng. Support incidence tăng+0,4 pp nhưng upper CI+1,25 pp vượt guardrail+0,5 pp, nên chưa xác nhận an toàn. Với100.000 requests, margin0,12 triệu và cost68 triệu, net point scenario là196 triệu so forecast292 triệu, gap−96 triệu. Khoảng net biến đổi theo booking CI là khoảng−8,39 đến+400,39 triệu, chỉ giữ volume/margin/cost cố định và không phải accounting result. Chúng tôi đề xuất chưa mở rộng toàn bộ, audit delivery/support và kiểm tra contribution với Finance. DATA_ANALYTICS cùng Product thiết kế follow-up host-randomized pilot với power, guardrails và stopping rule khóa trước. Operations giữ control mặc định cho đến checkpoint đã thống nhất và ghi rõ owner/rollback trigger.”

## 19. Checklist trước khi kết luận và ghi nhớ

### 19.1. Checklist

**Business case**
- [ ] Có bản forecast được khóa trước can thiệp và phiên bản bất biến.
- [ ] Target, forecast point, assumption và guardrail được tách riêng.
- [ ] Volume, effect, mix, margin, cost, timing và horizon có nguồn.
- [ ] Có low/base/high scenario và người phê duyệt thay đổi.

**Measurement và design**
- [ ] Primary, leading và guardrail có numerator/denominator rõ.
- [ ] Randomization unit và inference unit được xác định.
- [ ] Cluster, repeated user và contamination được xử lý.
- [ ] Event dedupe, identity, eligibility, maturity và as-of được kiểm tra.
- [ ] Treatment delivery/fidelity được đo riêng assignment.

**Actual vs expectation**
- [ ] So sánh cùng population, grain, time window và metric version.
- [ ] Report point estimate, uncertainty interval và sample/cluster counts.
- [ ] Target nằm trong CI được diễn giải là chưa loại trừ, không phải target đã đạt.
- [ ] Forecast gap không bị gọi nhầm thành causal impact.
- [ ] Variance được phân rã theo driver thay vì quy hết cho product effect.

**Economics và recommendation**
- [ ] Incremental contribution tách khỏi gross booking value/revenue.
- [ ] Variable và fixed cost được đối soát.
- [ ] Break-even và downside được xem cùng point estimate.
- [ ] Scenario transform từ CI ghi rõ giả định cố định và uncertainty chưa bao gồm.
- [ ] Guardrail được chứng minh trước rollout rộng.
- [ ] Recommendation có action, owner, checkpoint, gate và rollback.
- [ ] Finance xác nhận realized value trước khi gọi là realized profit.

### 19.2. Ghi nhớ

- **Target ≠ forecast ≠ observed outcome ≠ causal impact ≠ realized profit.**
- Business case giả định+3 pp booking, +5 pp response, support increase≤+0,5 pp; 100k requests, margin0,12m, variable500 VND và fixed18m cho forecast net**292m VND**.
- Pilot giả định host-randomized có100 host/arm,100 requests/host; response72→76% (**+4 pp**), booking30→32,2% (**+2,2 pp**), support5→5,4% (**+0,4 pp**).
- Cluster CI booking khoảng**[+0,50;+3,90 pp]**; target+3 pp vẫn nằm trong CI. Không kết luận effect thật hụt target chỉ vì point estimate thấp hơn.
- Support CI khoảng**[−0,45;+1,25 pp]**; upper bound vượt guardrail+0,5 pp. Không scale chỉ vì point support+0,4 dưới ngưỡng.
- Net point scenario196m thấp hơn forecast292m **96m**, nhưng dải net có điều kiện khoảng**[−8,39;+400,39m]**. Không gọi dải này là prediction interval đầy đủ hoặc accounting profit.
- Break-even effect khoảng**+0,5667 pp**; lower booking CI+0,4968 pp thấp hơn ngưỡng, nên downside net âm vẫn có thể xảy ra.
- Khi randomize theo host, phân tích phải xét **host clusters**, không giả mọi request độc lập.
- Phân rã forecast miss theo **volume, effect, mix, fidelity, margin, cost, timing và data quality** trước khi kết luận.
- Khuyến nghị cần nói rõ **điều gì đã biết, điều gì chưa biết, điều kiện nào phải đạt và ai sẽ làm bước tiếp theo**.

Tư duy **“khóa business case → xác định metric và counterfactual → đo actual ở đúng grain → ước lượng effect cùng uncertainty → đối chiếu target nhưng không nhầm target với kiểm định → phân rã variance theo driver → chuyển sang economics với giả định và downside → đọc guardrail → đề xuất scale, pilot, adjust, hold hoặc stop có điều kiện”** giúp người làm DATA_ANALYTICS đối chiếu tác động thực tế với kỳ vọng ban đầu một cách minh bạch, có thể kiểm toán và hữu ích cho quyết định kinh doanh.

