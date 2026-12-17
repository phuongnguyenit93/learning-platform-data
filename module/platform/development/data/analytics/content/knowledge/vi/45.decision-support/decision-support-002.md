# Đánh giá phương án theo giá trị kỳ vọng, chi phí và rủi ro

Một nhóm vận hành sản phẩm phải chọn cách xử lý tình trạng bỏ dở yêu cầu thuê trong quý tới. Có ba lựa chọn: **giữ quy trình hiện tại (A)**, **cải thiện thông báo chủ động (B)** hoặc **mở rộng mạng lưới đối tác để tăng năng lực đáp ứng (C)**. Nhìn vào kịch bản thuận lợi nhất, C tạo ra giá trị lớn nhất. Nhưng C cũng có chi phí ban đầu cao hơn và có thể lỗ nặng nếu nhu cầu thấp. Nếu chỉ nhìn một dự báo “nhiều khả năng nhất”, một chỉ số ROI hay một biểu đồ doanh thu, nhóm có thể bỏ qua rủi ro làm cạn ngân sách.

Quyết định cần trả lời không phải “mô hình nào dự báo chính xác nhất?” mà là:

> **Với các phương án, kịch bản bất định, xác suất, chi phí, mức chịu rủi ro và giới hạn nguồn lực đã nêu, nên làm gì, vì sao, và bằng chứng nào cần thu thập trước khi cam kết?**

Bài **“Đánh giá phương án theo giá trị kỳ vọng, chi phí và rủi ro”** thuộc chương **Hỗ trợ quyết định** của học phần **DATA_ANALYTICS**. Học phần hướng tới chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, rồi đề xuất khuyến nghị có căn cứ. Ở bài này, kết quả phân tích phải được biến thành **ma trận lựa chọn, ngưỡng ra quyết định, kiểm tra độ nhạy và kế hoạch xác minh dữ liệu**.

**Toàn bộ đối tác, số booking, xác suất, mức chi phí, giá trị tiền, lựa chọn và tình huống bên dưới đều là giả định hư cấu phục vụ học tập, không phải dữ liệu hay quy tắc ngân sách thực tế của Rental App.** Bộ case chính chỉ có **một quý**, đơn vị tiền **triệu đồng Việt Nam (triệu VND)**, ba trạng thái nhu cầu và ba phương án A/B/C. Các bài tập phụ có dữ liệu riêng phải được đánh dấu độc lập, **không cộng vào số chính**.

Bài sẽ giải thích cả những điều **không thể khẳng định**: xác suất giả định không phải xác suất đã được hiệu chuẩn; “số booking tăng nhờ cải tiến” là giả thuyết cần đánh giá nhân quả, không tự suy từ tương quan; rủi ro tài chính không chỉ là phương sai; và giá trị kỳ vọng cao hơn không tự hợp thức hóa một lựa chọn vi phạm ngân sách, an toàn, chất lượng hoặc điều kiện pháp lý.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **mục tiêu kinh doanh**, **quyết định**, **phương án có thể hành động**, **trạng thái bất định** và **kết quả theo kịch bản**.
2. Chọn đúng **horizon, đơn vị tiền, baseline và phương án không hành động**.
3. Phân biệt **doanh thu/GMV**, **lợi nhuận góp**, **lợi ích gộp**, **chi phí cố định**, **giá trị ròng** và **dòng tiền**.
4. Lập **decision/payoff matrix** với một outcome cho mỗi phương án × trạng thái.
5. Kiểm tra phân phối xác suất cộng bằng 1, dự báo hợp lý, tính loại trừ và phạm vi bao phủ của trạng thái.
6. Tính **Expected Monetary Value (EMV)** bằng xác suất nhân kết quả ròng.
7. Giải thích vì sao phương án tối đa hóa EMV không nhất thiết tối thiểu hóa rủi ro.
8. Tính variance, standard deviation, xác suất lỗ, tổn thất tệ nhất và **expected downside**.
9. Phân biệt **rủi ro tuyệt đối** và **rủi ro tăng thêm so với phương án gốc**.
10. Đọc **tail risk**, worst-quarter outcome, VaR/CVaR theo quy ước đã ghi và giới hạn của dữ liệu ít kịch bản.
11. Kiểm tra ngân sách, năng lực thực thi, các ngưỡng chất lượng, pháp lý và risk appetite **trước** khi tối ưu hóa.
12. So sánh lựa chọn theo **max-EMV, minimax regret, maximin, risk constraints** mà không trộn mục tiêu.
13. Tính **opportunity loss / regret** cho từng phương án và từng trạng thái.
14. Tính **Expected Value of Perfect Information (EVPI)** và giải thích tại sao đó là trần giá trị của thông tin.
15. Tính **Expected Value of Sample Information (EVSI)** cho một tín hiệu dự báo không hoàn hảo.
16. Dùng định lý Bayes cập nhật xác suất trạng thái từ độ chính xác có điều kiện của tín hiệu.
17. Kiểm khi nào chi phí thu thập thông tin đáng trả và khi nào tín hiệu không thể thay đổi quyết định.
18. Xác định **break-even** bằng đơn vị contribution margin và số booking tăng thêm.
19. Phân tích độ nhạy với xác suất trạng thái, chi phí, margin, hiệu quả can thiệp và thời điểm nhận dòng tiền.
20. Giải ngưỡng xác suất mà thứ tự ưu tiên B/C thay đổi.
21. Tách **uncertainty trong xác suất** khỏi **variability của kết quả khi trạng thái đã xảy ra**.
22. Dùng pandas/NumPy để tái lập bảng EMV, SD, downside, regrets và value of information.
23. Sử dụng mô phỏng Monte Carlo đúng ý nghĩa, không ngụy tạo kiểm định độc lập từ số draws.
24. Diễn giải confidence intervals, causal effect, selection bias, forecast error và model risk khi ước lượng input.
25. Thiết kế **sensitivity, stress tests, monitoring triggers, staged rollout và rollback criteria**.
26. Viết một decision memo tách **dữ kiện, giả định, kết quả tính toán, giới hạn và đề xuất có điều kiện**.
27. Hoàn thành bài tập có đáp án tách riêng và checklist kiểm tra quyết định.

## 2. Một quyết định gồm năm phần, không chỉ một công thức

Một **decision problem** cần được viết rõ:

| Thành phần | Câu hỏi | Case hư cấu |
|---|---|---|
| **Alternatives** | Nhóm có thể thực thi những lựa chọn nào? | A, B, C; loại trừ nhau trong quý |
| **States of nature** | Điều gì bất định, không kiểm soát trực tiếp? | Nhu cầu thấp, cơ sở, cao |
| **Payoff** | Nếu chọn phương án i và trạng thái s xảy ra, giá trị ròng là gì? | Triệu VND/quý tăng thêm so với hiện trạng |
| **Probabilities** | Mỗi trạng thái có khả năng thế nào? | 25%, 50%, 25%, **giả định** |
| **Decision rule / constraints** | Tối ưu tiêu chí nào và có giới hạn gì? | Max EMV, hoặc budget/risk cap |

**Không thể đánh giá bằng EMV nếu “lựa chọn” mơ hồ** như “nâng cao trải nghiệm”. Cần chuyển nó thành phương án có **phạm vi, owner, deadline, chi phí, kết quả kỳ vọng và điều kiện dừng**.

### 2.1. Phương án A rất quan trọng

**Không làm gì mới** (A) là lựa chọn đối chứng về **giá trị tăng thêm**, không phải khẳng định doanh nghiệp không có doanh thu hoặc chi phí. Đặt A=0 là vì tất cả payoff được định nghĩa **so với A trên cùng trạng thái**. Nếu thay baseline theo từng dòng, hiệu số không còn so sánh được.

### 2.2. Cây quyết định ở mức khái niệm

~~~mermaid
flowchart TD
    D{"Chọn phương án trước khi biết nhu cầu"} --> A["A: Giữ hiện trạng"]
    D --> B["B: Thông báo chủ động"]
    D --> C["C: Mở rộng đối tác"]
    A --> AL["Nhu cầu thấp: 0"]
    A --> AN["Nhu cầu cơ sở: 0"]
    A --> AH["Nhu cầu cao: 0"]
    B --> BL["Thấp: -10"]
    B --> BN["Cơ sở: +30"]
    B --> BH["Cao: +70"]
    C --> CL["Thấp: -100"]
    C --> CN["Cơ sở: +30"]
    C --> CH["Cao: +140"]
~~~

Các nhánh **trạng thái sau mỗi phương án** có cùng xác suất trong case. Điều này là một **giả định mô hình**: trạng thái nhu cầu là điều kiện thị trường chung và không bị chính quyết định làm thay đổi. Với một dự án thay đổi cầu, nếu các phương án thay cả xác suất trạng thái, phải viết xác suất **theo phương án** và tránh so một ma trận sai cấu trúc.

## 3. Chốt đơn vị, thời gian và phạm vi chi phí

Toàn bộ bài dùng:

- **Thời hạn:** một quý ra quyết định.
- **Đơn vị tiền:** triệu VND, không phải VND đồng lẻ, không phải USD.
- **Giá trị gộp:** lợi nhuận góp tăng thêm do **booking hoàn tất tăng thêm** trong quý, trước khi trừ chi phí dự án cố định.
- **Contribution margin giả định:** **0,5 triệu VND/booking hoàn tất tăng thêm**, sau một số chi phí biến đổi liên quan đơn vị booking.
- **Chi phí dự án:** chi phí cố định phát sinh để triển khai từng lựa chọn trong quý, **không** đã được trừ trong cột lợi ích gộp.
- **Payoff:** giá trị ròng tăng thêm **so với A** trong cùng trạng thái; ký hiệu \(N_{a,s}\).
- **Baseline A:** payoff tăng thêm 0 ở cả ba trạng thái; không phải lợi nhuận tổng của công ty.
- **Quy ước thời điểm:** bảng cơ sở chưa chiết khấu trong quý; phần NPV có quy ước dòng tiền riêng.

Giá trị tăng thêm được dựng bằng giả định **hiệu quả can thiệp thực sự**; đây là điều chỉ có thể ước lượng đáng tin từ **experiment/quasi-experiment** hoặc model có assumptions đủ rõ, không thể dùng số booking quan sát của hai nhóm khác nhau rồi tự gán là “do phương án”.

### 3.1. Contribution margin không phải GMV

Giả sử một booking tạo GMV 2 triệu VND, nhưng phần đóng góp tăng thêm sau chi phí biến đổi chỉ **0,5 triệu VND**. Đưa GMV 2 triệu vào payoffs sẽ **phóng đại giá trị gấp bốn lần** trong ví dụ này.

Không được dùng interchangeably:

\[
\mathrm{GMV}\ne\mathrm{Net\ Revenue}\ne
\mathrm{Contribution\ Margin}\ne\mathrm{Profit}.
\]

Nếu đã lấy margin sau phí xử lý giao dịch, không cộng lại phí đó vào chi phí dự án trừ khi nó là **khoản cố định khác và không trùng**. Nếu chi phí vận hành tăng theo mỗi booking, cần trừ trong **per-unit contribution**, không chỉ đặt cố định 100% chi phí.

### 3.2. Không nhầm dòng tiền và lợi nhuận kế toán

Chi phí tiền mặt trả hôm nay khác chi phí ghi nhận dần; doanh thu dự kiến có thể thu trong các kỳ sau. Khi quyết định có thời gian kéo dài, cần **incremental cash flows**, thuế, depreciation khi có tác động dòng tiền, vốn lưu động, thời điểm và chiết khấu. Base case dùng **một quý và payoff đơn giản** để học logic, không thay quy trình thẩm định vốn đầy đủ.

## 4. Ba trạng thái bất định và xác suất

| Trạng thái nhu cầu | Mã | Xác suất giả định | Ý nghĩa định tính |
|---|---|---:|---|
| **Thấp** | `low` | **0,25** | Ít booking đủ điều kiện, công suất thừa |
| **Cơ sở** | `normal` | **0,50** | Nhu cầu gần kế hoạch |
| **Cao** | `high` | **0,25** | Nhu cầu mạnh, năng lực đáp ứng quan trọng |
| **Tổng** | | **1,00** | Ba trạng thái loại trừ nhau trong case |

\[
P(L)+P(N)+P(H)=0,25+0,50+0,25
=\boxed{1}.
\]

**Những xác suất này do người viết đặt sẵn, không phải kết quả dự báo hay tần suất đã kiểm từ thị trường.** Chúng là input phải đưa vào sensitivity analysis; đừng cho bảng EMV sáu chữ số thập phân rồi gây ấn tượng rằng probabilities có độ chắc chắn như vậy.

### 4.1. Không cần quá nhiều kịch bản nhưng phải bao phủ rủi ro quan trọng

Ba trạng thái low/normal/high có thể bỏ sót **rủi ro cực đoan** như gián đoạn đối tác, thay đổi chính sách, payment outage, thiên tai hoặc chi phí phát sinh. Tùy quyết định thật, thêm **stress scenario**, test tính phụ thuộc giữa demand/capacity/cost, và xem rủi ro ngoài phân phối base. Một kịch bản “worst plausible” không nhất thiết có xác suất đủ để lượng hóa tin cậy.

### 4.2. Khi trạng thái có mối quan hệ phụ thuộc

Nếu nhu cầu cao đi kèm chi phí làm thêm giờ tăng, không thể lấy **expected bookings** và **expected cost** từ hai phân phối giả định độc lập khi thực tế chúng correlated. Cần payoff **trong từng joint scenario** hoặc mô hình joint distribution có assumptions. Bảng dưới đây giả định chi phí cố định theo phương án, margin/unit cố định, và số booking tăng thêm đã phản ánh tất cả hiệu ứng của trạng thái.

## 5. Chi phí dự án và lợi ích gộp theo kịch bản

### 5.1. Ba phương án có thể thực thi

| Phương án | Phạm vi hư cấu | Chi phí cố định trong quý |
|---|---|---:|
| **A — Giữ hiện trạng** | Không khởi động dự án mới | **0 triệu** |
| **B — Thông báo chủ động** | Tự động nhắc và cập nhật trạng thái cho người thuê | **40 triệu** |
| **C — Mở rộng đối tác** | Tích hợp thêm năng lực đáp ứng đơn thuê | **100 triệu** |

Chi phí **B =25 triệu triển khai +10 triệu hạ tầng tin nhắn +5 triệu đào tạo vận hành =40 triệu**.

Chi phí **C =45 triệu tích hợp +35 triệu kích hoạt đối tác +20 triệu vận hành ban đầu =100 triệu**.

Chúng là **chi phí giả định của một quý**, không phải báo giá hoặc cam kết ngân sách thật.

### 5.2. Số booking hoàn tất tăng thêm do phương án — giả định có điều kiện

| Phương án | Nhu cầu thấp | Cơ sở | Cao |
|---|---:|---:|---:|
| **A** | 0 | 0 | 0 |
| **B** | **60** | **140** | **220** |
| **C** | **0** | **260** | **480** |

Đơn vị: **booking hoàn tất tăng thêm trong quý so với A của cùng trạng thái**. Số tăng thêm được đưa vào để **minh họa phép tính**, chưa có thực nghiệm xác nhận.

### 5.3. Lợi ích gộp (incremental contribution) trước fixed cost

Với margin **0,5 triệu VND/booking**:

\[
G_{a,s}
=\mathrm{IncrementalBookings}_{a,s}
\times0,5.
\]

| Phương án | Thấp | Cơ sở | Cao |
|---|---:|---:|---:|
| A | **0** | **0** | **0** |
| B | **30** | **70** | **110** |
| C | **0** | **130** | **240** |

Tất cả giá trị trong bảng này là **triệu VND/quý trước khi trừ chi phí cố định**. Ví dụ ở trạng thái cao, C có \(480\times0,5=\boxed{240}\) triệu giá trị gộp, **không phải 240 triệu giá trị ròng**.

### 5.4. Ma trận payoff ròng

Công thức:

\[
N_{a,s}=G_{a,s}-F_a,
\]

trong đó \(F_a\) là chi phí cố định của phương án \(a\).

| Payoff ròng tăng thêm (triệu VND) | Nhu cầu thấp (25%) | Cơ sở (50%) | Cao (25%) |
|---|---:|---:|---:|
| **A — Giữ nguyên** | **0** | **0** | **0** |
| **B — Thông báo** | **−10** | **+30** | **+70** |
| **C — Đối tác** | **−100** | **+30** | **+140** |

Ví dụ:

- B, low: \(30-40=\boxed{-10}\) triệu.
- B, normal: \(70-40=\boxed{30}\) triệu.
- C, low: \(0-100=\boxed{-100}\) triệu.
- C, high: \(240-100=\boxed{140}\) triệu.

**Không trừ chi phí hai lần.** Mọi metric từ đây sẽ dùng trực tiếp ma trận net payoff này, trừ khi một phần khác ghi rõ thay assumptions.

## 6. Tính giá trị kỳ vọng (Expected Monetary Value)

Với xác suất trạng thái \(p_s\) cộng bằng 1 và payoff ròng \(N_{a,s}\):

\[
EMV(a)=E[N_a]
=\sum_s p_sN_{a,s}.
\]

### 6.1. Tính bằng tay

**A:**

\[
EMV(A)=0,25(0)+0,50(0)+0,25(0)
=\boxed{0\text{ triệu}}.
\]

**B:**

\[
EMV(B)
=0,25(-10)+0,50(30)+0,25(70)
=-2,5+15+17,5
=\boxed{30\text{ triệu}}.
\]

**C:**

\[
EMV(C)
=0,25(-100)+0,50(30)+0,25(140)
=-25+15+35
=\boxed{25\text{ triệu}}.
\]

| Phương án | Expected gross value | Fixed cost | **EMV ròng** |
|---|---:|---:|---:|
| **A** | 0 | 0 | **0** |
| **B** | 70 | 40 | **+30** |
| **C** | 125 | 100 | **+25** |

Đơn vị mọi cột tiền: **triệu VND/quý**.

Nếu **chỉ** tối đa hóa EMV và mọi lựa chọn đều khả thi, B đứng đầu: **30 > 25 > 0**. Nhưng đây là **kết quả có điều kiện trên xác suất, margin, cost và quyền thực hiện**.

### 6.2. Hai lỗi diễn giải rất phổ biến

1. **EMV=30 không có nghĩa quý tới chắc chắn lời 30.** Trong bảng, B chỉ có thể nhận \(-10,30,70\) theo ba trạng thái; con số 30 là **trung bình có trọng số qua các tình huống**, không nhất thiết một kết quả “thường thấy”.
2. **EMV cao nhất không chứng minh B có tác động 30 triệu.** Payoff của từng state đã **giả định** hiệu quả tăng booking, nên cần xác thực causal lift, unit contribution, chi phí và probabilities trước khi quyết định thật.

### 6.3. Giá trị kỳ vọng gắn với số lần lặp thế nào?

Nếu các quyết định tương tự được lặp nhiều lần **trong điều kiện phân phối ổn định**, tổng payoff có thể gần kỳ vọng theo luật số lớn. Nhưng một **dự án lớn chỉ được thực hiện một lần** có rủi ro không thể đa dạng hóa, nên tổ chức có thể ưu tiên tránh downside dù EMV thấp hơn. Không được dùng lập luận “trung bình dài hạn” để bỏ qua thanh khoản hay khả năng phá vỡ hoạt động ở một trạng thái.

## 7. ROI, break-even và giới hạn khi so phương án

### 7.1. ROI kỳ vọng theo fixed cost của case

Nếu định nghĩa riêng cho bài:

\[
ROI_{\mathrm{expected}}
=\frac{EMV_{\mathrm{net}}}{F_a},
\quad F_a>0,
\]

thì:

- **B:** \(30/40=\boxed{75\%}\).
- **C:** \(25/100=\boxed{25\%}\).
- **A:** không tính ROI theo công thức này vì denominator bằng 0.

Đây là **tỷ suất một quý dựa trên chi phí dự án cố định giả định**, không phải ROI năm, IRR hay lợi nhuận tài chính được kiểm toán. Một dự án có ROI cao nhưng tạo tổng lợi ích tiền thấp cũng có thể không đáp ứng mục tiêu; xem cả **EMV tuyệt đối, ngân sách, thời điểm, rủi ro và nguồn lực**.

### 7.2. Break-even số booking tăng thêm

Muốn net payoff không âm:

\[
n_{\mathrm{incremental}}
\times0,5-F_a\ge0.
\]

**B:** \(n\ge40/0,5=\boxed{80}\) booking tăng thêm trong quý.

**C:** \(n\ge100/0,5=\boxed{200}\) booking tăng thêm trong quý.

| Phương án | Break-even booking | Low state | Normal state | High state |
|---|---:|---|---|---|
| B | **80** | 60 → **lỗ 10** | 140 → lãi 30 | 220 → lãi 70 |
| C | **200** | 0 → **lỗ 100** | 260 → lãi 30 | 480 → lãi 140 |

Break-even đúng **dưới giả định margin 0,5 triệu**. Nếu margin giảm xuống 0,4 triệu/booking, ngưỡng tăng thành **100 booking với B**, **250 booking với C**, và mọi payoff phải tính lại.

### 7.3. Chi phí đã chìm và chi phí cơ hội

Quyết định **từ thời điểm hiện tại trở đi** nên so các **dòng tiền tương lai có thể thay đổi**, không cộng chi phí đã chi mà không thể thu hồi vào lựa chọn tiếp theo. Nếu triển khai C cần thêm nguồn lực kỹ thuật khiến dự án khác bị hoãn, giá trị cơ hội **cần được đưa vào** khi có thể ước lượng đáng tin. Không mặc định “chi phí nhân viên nội bộ = 0” khi nhân sự có công việc thay thế tạo giá trị.

## 8. Đo rủi ro: EMV cao không đủ

Một bảng payoff cho thấy B và C đều có **25% trạng thái lỗ**, nhưng **mức lỗ** rất khác nhau.

| Chỉ số trên net payoff | A | B | C |
|---|---:|---:|---:|
| **EMV (triệu)** | 0 | **30** | **25** |
| **Worst outcome (triệu)** | 0 | **−10** | **−100** |
| **Best outcome (triệu)** | 0 | **+70** | **+140** |
| **P(net < 0)** | 0% | **25%** | **25%** |
| **P(net > 0)** | 0% | **75%** | **75%** |
| **Expected shortfall below zero** | 0 | **2,5** | **25** |
| **Standard deviation (triệu)** | 0 | **≈28,284** | **85** |

Ở đây **expected shortfall below zero** được định nghĩa tường minh là:

\[
ES_0(a)=E[\max(0,-N_a)].
\]

Do đó:

\[
ES_0(B)=0,25(10)=\boxed{2,5},
\qquad
ES_0(C)=0,25(100)=\boxed{25}.
\]

Đây **không phải** mặc định cùng đại lượng với *Expected Shortfall/CVaR tại mức tin cậy 95%*. Nó là **kỳ vọng phần lỗ thực tế so với mức 0**, đếm cả trường hợp không lỗ như giá trị 0; cần đặt tên và định nghĩa rõ để tránh lẫn các thước đo downside.

### 8.1. Vì sao probability of loss giống nhau vẫn chưa đủ?

B và C cùng xác suất lỗ **25%**, nhưng:

- B lỗ tối đa **10 triệu**.
- C lỗ tối đa **100 triệu**.
- Expected downside below 0 của C lớn **10 lần** B.
- Khả năng B/C được thực thi còn chịu giới hạn ngân sách và sức chịu lỗ.

Nếu rủi ro ảnh hưởng tới khả năng thanh toán hoặc trải nghiệm khách, không nên chọn chỉ dựa vào **P(loss)**.

### 8.2. Expected value khác most-likely outcome

State có xác suất lớn nhất là **normal (50%)**; ở state này **B và C cùng net +30 triệu**. Nếu chỉ nhìn most-likely state, hai phương án trông như nhau. Nhưng EMV của B cao hơn C **5 triệu** nhờ sự khác nhau giữa loss ở low và upside ở high.

Một phương án đôi khi có EMV lớn hơn nhưng state có xác suất cao nhất cho net thấp; phải xem **cả phân phối**, không chỉ mode.

## 9. Phương sai, độ lệch chuẩn và phân bố rủi ro

Với \(E[N_a]=\mu_a\):

\[
Var(N_a)
=\sum_s p_s(N_{a,s}-\mu_a)^2,\qquad
SD(N_a)=\sqrt{Var(N_a)}.
\]

### 9.1. Tính SD phương án B

\[
\mu_B=30.
\]

\[
Var(B)
=0,25(-10-30)^2
+0,50(30-30)^2
+0,25(70-30)^2
=400+0+400=\boxed{800}.
\]

\[
SD(B)=\sqrt{800}\approx\boxed{28,284\text{ triệu}}.
\]

### 9.2. Tính SD phương án C

\[
\mu_C=25.
\]

\[
Var(C)
=0,25(-100-25)^2
+0,50(30-25)^2
+0,25(140-25)^2
=3906,25+12,5+3306,25
=\boxed{7225}.
\]

\[
SD(C)=\sqrt{7225}=\boxed{85\text{ triệu}}.
\]

Độ lệch chuẩn C lớn hơn khoảng ba lần B. Nhưng **SD phạt cả upside và downside**, nên không tự đủ để quyết định: một người ra quyết định có thể chấp nhận biến động upside mà không chấp nhận lỗ lớn. Cần xem **lower tail, cash exposure, worst state, safety constraints** ngoài SD.

### 9.3. Risk không chỉ là sự dao động lợi nhuận

Trong vận hành, rủi ro có thể bao gồm:

- Không đủ đối tác đúng tiêu chuẩn an toàn/chất lượng.
- Vượt công suất hỗ trợ, chậm hoàn tiền.
- Tổn thất danh tiếng/niềm tin.
- Vi phạm cam kết hoặc quy định áp dụng.
- Lock-in với nhà cung cấp, mất khả năng rollback.
- An toàn dữ liệu người dùng, gian lận hoặc lộ thông tin.
- Sai ước lượng contribution margin, delayed payment, bad debt.
- Chi phí cơ hội của đội vận hành và kỹ thuật.

Không nên giả vờ tất cả những yếu tố này đều được quy đổi chính xác về một số triệu VND. Nếu có **hard constraint**, phải xử lý constraint trước EMV.

## 10. Tail risk, VaR và CVaR theo định nghĩa rõ

Với phân bố ba trạng thái rời rạc trong case, **25% xác suất nằm ở low state**, tạo payoff thấp nhất của B/C.

### 10.1. Mean của 25% outcomes xấu nhất

Nếu định nghĩa riêng:

\[
LowerTailMean_{25\%}(a)
=E[N_a\mid N_a\text{ thuộc 25% trường hợp tệ nhất}],
\]

thì vì low state chiếm đúng 25%:

- A: **0 triệu**.
- B: **−10 triệu**.
- C: **−100 triệu**.

Trong phân bố có mass/ties, cách lấy **chính xác 25% xác suất xấu nhất** có thể cần chia một phần mass; không chỉ viết điều kiện thông thường mà không xử lý ties. **Đừng gọi đây là CVaR95**. Với báo cáo rủi ro chuyên nghiệp, quy định rõ thước đo trên **loss hay payoff**, mức tail, quantile convention, dữ liệu và phương pháp ước lượng.

### 10.2. VaR ở mức 95% và giới hạn

Định nghĩa **loss** \(L=-N\), và VaR 95% là phân vị mức 95% của **loss** theo quy ước phân vị trái:

\[
VaR_{0,95}(L)=\inf\{\ell:P(L\le\ell)\ge0,95\}.
\]

Theo phân bố rời rạc này:

- B có losses \(-70,-30,10\) với xác suất 0,25;0,50;0,25. **VaR95=10 triệu**.
- C có losses \(-140,-30,100\) theo cùng probabilities. **VaR95=100 triệu**.
- A có loss 0 chắc chắn, nên **VaR95=0**.

Vì low state đã chiếm 25%, VaR95 nằm trên chính worst loss; VaR95 **không** cho biết tần suất/sắc thái những biến cố khắc nghiệt **ngoài ba trạng thái đã mô hình hóa**. Với việc thêm một trạng thái cực đoan xác suất 1%, VaR95/CVaR và worst loss có thể thay lớn. Không dùng ba điểm hỗ trợ xác suất để tuyên bố đã đo chính xác tail risk thị trường.

## 11. Ràng buộc trước khi tối ưu: ngân sách, thanh khoản và guardrails

### 11.1. Case ngân sách cố định

Giả sử ngân sách đầu tư mới trong quý chỉ có **60 triệu**:

| Phương án | Fixed cost | Có khả thi với budget 60? |
|---|---:|---|
| A | 0 | Có |
| B | 40 | **Có** |
| C | 100 | **Không** |

Với constraint này, **C không thể được chọn** dù kỳ vọng hoặc upside có thế nào; không có ý nghĩa tối ưu hóa một phương án vượt budget mà chưa có cơ chế cấp vốn được phê duyệt.

### 11.2. Case giới hạn lỗ tệ nhất

Giả sử một quy tắc rủi ro giả định là:

\[
\min_s N_{a,s}\ge-50\text{ triệu}.
\]

- A: worst 0 ⇒ đạt.
- B: worst −10 ⇒ **đạt**.
- C: worst −100 ⇒ **không đạt**.

Khi chọn trong các phương án hợp lệ theo **max EMV**, B vẫn đứng đầu. Nhưng đây là **kết luận có điều kiện** trên risk cap −50, không phải tuyên bố mọi doanh nghiệp đều có ngưỡng như vậy.

### 11.3. Case hạn chế xác suất lỗ

Nếu quy tắc khác là:

\[
P(N_a<0)\le0,20,
\]

thì **A** đạt, còn **B và C đều không đạt** (mỗi bên 25%); quy tắc này dẫn tới A. Đây không phải mâu thuẫn — hai chính sách **đặt ngưỡng khác nhau**. Chỉ tổ chức có thẩm quyền mới xác định ngưỡng phù hợp với khả năng hấp thụ lỗ.

### 11.4. Một phương án không được chấm điểm nếu vi phạm điều kiện an toàn

Nếu C cần đối tác chưa đạt tiêu chuẩn an toàn, kiểm soát dữ liệu hoặc hợp đồng bắt buộc, không nên dùng EMV=25 để bù trừ vi phạm. **Gating criteria** như an toàn, tuân thủ, privacy, chất lượng tối thiểu và khả năng rollback phải được xác minh độc lập trước khi cân nhắc lợi ích.

## 12. Max-EMV, maximin, minimax regret và risk-adjusted score

| Quy tắc | Cách chọn | Kết quả trên case chính nếu không ràng buộc |
|---|---|---|
| **Max EMV** | Chọn phương án có kỳ vọng net cao nhất | **B (30)** |
| **Maximin** | Chọn worst payoff lớn nhất | **A (0)** |
| **Minimax regret** | Chọn phương án có mức tiếc nuối tối đa thấp nhất | Cần tính regret (mục 13) |
| **Risk constraint + max EMV** | Chỉ xếp hạng các phương án vượt qua hard constraints | B nếu cap loss −50; A nếu P(loss)≤20% |
| **Mean−λ×SD** | Một điểm rủi ro heuristic với λ định trước | Có thể ra B, nhưng λ cần governance |

### 12.1. Maximin rất thận trọng, nhưng không nhất thiết tối ưu tổ chức

Worst outcomes: A=0, B=−10, C=−100. Maximin chọn A vì 0 lớn nhất. Điều này bảo vệ worst case **đã liệt kê**, nhưng có thể bỏ qua **expected value 30 triệu của B**. Trạng thái extreme ngoài bảng có thể khiến worst case thực còn xấu hơn — maximin cũng phụ thuộc cách dựng state space.

### 12.2. Điểm risk-adjusted chỉ là heuristic nếu không hiệu chuẩn

Một ví dụ mô tả:

\[
Score(a)=EMV(a)-\lambda SD(N_a).
\]

Nếu **λ=0,2** (đặt tùy ý cho bài, không phải risk preference thật):

- A: \(0-0,2(0)=\boxed{0}\).
- B: \(30-0,2(28,284)\approx\boxed{24,343}\).
- C: \(25-0,2(85)=\boxed{8}\).

B đứng đầu. Nhưng **không gọi điểm này là expected profit**: λ là trọng số chấp nhận rủi ro **chưa được hiệu chuẩn**. Với đơn vị payoff triệu VND, score cũng là triệu VND theo công thức, song không mang ý nghĩa cash flow thực. Với rủi ro không tuyến tính, có thể dùng expected utility/mean–variance phù hợp, nhưng phải công khai hàm tiện ích và risk appetite.

## 13. Regret: chi phí cơ hội khi không chọn phương án tốt nhất trong từng trạng thái

**Regret** của phương án \(a\) ở trạng thái \(s\):

\[
R_{a,s}=\max_j N_{j,s}-N_{a,s}.
\]

Regret luôn không âm vì so với **best feasible payoff ở state đó**. Ở đây tạm coi A/B/C đều khả thi để học ma trận; nếu có ngân sách 60, phải loại C và **tính lại max theo tập khả thi**.

### 13.1. Chọn best payoff theo trạng thái

| Trạng thái | Max payoff có thể đạt nếu biết trước | Phương án tối ưu nếu biết trạng thái |
|---|---:|---|
| Low | **0** | A |
| Normal | **+30** | B hoặc C |
| High | **+140** | C |

Ma trận regret:

| Regret (triệu VND) | Low | Normal | High |
|---|---:|---:|---:|
| **A** | 0 | 30 | 140 |
| **B** | 10 | 0 | 70 |
| **C** | 100 | 0 | 0 |

### 13.2. Expected Opportunity Loss (EOL)

\[
EOL(a)=\sum_s p_sR_{a,s}.
\]

- A: \(0,25(0)+0,50(30)+0,25(140)=\boxed{50}\).
- B: \(0,25(10)+0,50(0)+0,25(70)=\boxed{20}\).
- C: \(0,25(100)+0,50(0)+0,25(0)=\boxed{25}\).

| Phương án | Maximum regret | Expected regret (EOL) |
|---|---:|---:|
| A | **140** | **50** |
| B | **70** | **20** |
| C | **100** | **25** |

**Minimax regret** chọn **B** vì maximum regret **70** là thấp nhất (so A140, C100). **Min EOL** cũng chọn B (20), vì với một tập trạng thái/payoffs cố định, min expected regret tương đương max EMV. Điều này không có nghĩa minimax regret luôn trùng max EMV — trong case chúng cùng chọn B.

### 13.3. Vì sao regret không bằng lỗ?

Ở trạng thái cao, **B lãi +70** nhưng regret **70** vì C sẽ lãi +140 nếu biết trước trạng thái. Ở low, **C lỗ −100** và regret 100 so A0. Regret đo **đánh đổi so với lựa chọn tốt nhất sau khi trạng thái đã được tiết lộ**, không phải negative cash flow.

Regret hữu ích khi người ra quyết định muốn giảm hậu quả **chọn nhầm** trước sự bất định, nhưng nó không phản ánh trực tiếp khả năng thanh toán nếu chưa xem dòng tiền ròng.

## 14. Giá trị của thông tin hoàn hảo — EVPI

**Expected Value of Perfect Information (EVPI)** trả lời:

> “Nếu có thể biết chắc trạng thái nhu cầu **trước khi cam kết chi phí**, ta sẵn sàng trả tối đa bao nhiêu cho thông tin đó trong mô hình hiện tại?”

Không có thông tin mới, lựa chọn **B** có EMV cao nhất **30 triệu**.

Nếu biết trước trạng thái, ta chọn:

- Low: **A**, payoff **0** thay vì chọn B lỗ 10.
- Normal: **B hoặc C**, payoff **30**.
- High: **C**, payoff **140** thay vì B lãi 70.

Giá trị kỳ vọng với perfect information:

\[
EV_{\mathrm{perfect}}
=0,25(0)+0,50(30)+0,25(140)
=\boxed{50\text{ triệu}}.
\]

Do đó:

\[
EVPI=EV_{\mathrm{perfect}}
-\max_a EMV(a)
=50-30
=\boxed{20\text{ triệu}}.
\]

**Trong case không ràng buộc**, 20 triệu là **trần giá trị kỳ vọng của việc biết trạng thái hoàn hảo**, **trước chi phí thu thập thông tin**. Nếu một dịch vụ dự báo hoàn hảo có giá **25 triệu**, nó không đáng mua theo tiêu chí **EMV** của case vì trần benefit chỉ 20. Nếu giá thấp hơn 20, vẫn cần kiểm khả năng sử dụng kết quả, độ tin cậy, thời điểm và rủi ro.

### 14.1. EVPI bằng EOL tối thiểu

Ở mục trước:

\[
\min_a EOL(a)=EOL(B)=\boxed{20}.
\]

Đây chính là EVPI ở trên. Lý do:

\[
EOL(a)
=E[\max_jN_{j,S}]-E[N_{a,S}].
\]

Lấy phương án có EMV lớn nhất tương ứng EOL nhỏ nhất:

\[
EVPI=E[\max_jN_{j,S}]-\max_aE[N_{a,S}]
=\min_aEOL(a).
\]

Đây là **đẳng thức đại số** khi tập hành động và ma trận payoff giống nhau, không đòi một dự báo thật đã tồn tại.

### 14.2. Constraints làm EVPI thay đổi

Nếu ngân sách chỉ **60 triệu**, C (chi phí100) không khả thi. Khi biết trạng thái, trong tập khả thi A/B ta chọn A ở low, B ở normal và high.

\[
EV_{\mathrm{perfect,budget60}}
=0,25(0)+0,50(30)+0,25(70)
=\boxed{32,5\text{ triệu}}.
\]

Không có thông tin, B vẫn có EMV **30 triệu**. Vậy:

\[
EVPI_{\mathrm{budget60}}
=32,5-30=\boxed{2,5\text{ triệu}}.
\]

**Không lấy EVPI=20 của tập A/B/C đem áp cho trường hợp C bị loại**. Giá trị thông tin phụ thuộc **những hành động nào thực sự có thể thực hiện sau khi biết thông tin**.

### 14.3. Perfect information không có nghĩa không có rủi ro khác

Biết trạng thái nhu cầu không bảo đảm biết chính xác:

- Chi phí triển khai thực tế.
- Margin biến đổi.
- Lỗi kỹ thuật và đối tác.
- Thời gian triển khai/khả năng rollback.
- Phản ứng người dùng sau can thiệp.
- Sự thay đổi luật lệ hoặc rủi ro đuôi ngoài mô hình.

EVPI chỉ “hoàn hảo” đối với **biến trạng thái duy nhất** đã mô hình, không phải khả năng nhìn trước toàn bộ tương lai.

## 15. Tín hiệu không hoàn hảo và giá trị thông tin mẫu — EVSI

Giả sử nhóm có thể mua một **tín hiệu dự báo nhu cầu** trước khi chọn A/B/C. Tín hiệu trả một trong hai giá trị:

- **“High likely”** = `positive`.
- **“Not high”** = `negative`.

Giả định chất lượng tín hiệu:

\[
P(+\mid H)=0,80,
\]

\[
P(+\mid L)=P(+\mid N)=0,20.
\]

Tức tín hiệu có độ nhạy 80% với state H và tỷ lệ dương giả 20% ở state không cao. Đây **không phải** một model đã fit hay accuracy được xác thực; chỉ là likelihoods hư cấu được đưa vào bài tính.

### 15.1. Tính phân phối chung của state và signal

Theo quy tắc tích:

\[
P(s,+)=P(s)P(+\mid s).
\]

| State | Prior P(state) | P(+\|state) | Joint P(state,+) | Joint P(state,−) |
|---|---:|---:|---:|---:|
| **Low** | 0,25 | 0,20 | **0,05** | **0,20** |
| **Normal** | 0,50 | 0,20 | **0,10** | **0,40** |
| **High** | 0,25 | 0,80 | **0,20** | **0,05** |
| **Tổng** | **1,00** | — | **0,35** | **0,65** |

\[
P(+)=0,05+0,10+0,20=\boxed{0,35},
\]

\[
P(-)=0,20+0,40+0,05=\boxed{0,65}.
\]

Mẫu số posterior là **xác suất của tín hiệu đã thấy**, không phải xác suất state trước tín hiệu.

### 15.2. Dùng Bayes cập nhật xác suất trạng thái

\[
P(s\mid+)=\frac{P(s,+)}{P(+)},
\quad
P(s\mid-)=\frac{P(s,-)}{P(-)}.
\]

| State | Posterior nếu tín hiệu + | Posterior nếu tín hiệu − |
|---|---:|---:|
| Low | \(0,05/0,35\approx\)**14,286%** | \(0,20/0,65\approx\)**30,769%** |
| Normal | \(0,10/0,35\approx\)**28,571%** | \(0,40/0,65\approx\)**61,538%** |
| High | \(0,20/0,35\approx\)**57,143%** | \(0,05/0,65\approx\)**7,692%** |
| **Tổng** | **100%** | **100%** |

Tín hiệu dương làm high-state posterior tăng từ 25% lên **57,143%**, nhưng không biến thành chắc chắn 100%.

### 15.3. Tối ưu sau khi thấy từng tín hiệu

Với **tín hiệu dương**, expected payoff có điều kiện:

\[
EMV(B\mid+)
=\frac{
0,05(-10)+0,10(30)+0,20(70)
}{0,35}
=\frac{16,5}{0,35}
\approx\boxed{47,143}.
\]

\[
EMV(C\mid+)
=\frac{
0,05(-100)+0,10(30)+0,20(140)
}{0,35}
=\frac{26}{0,35}
\approx\boxed{74,286}.
\]

A bằng 0. **Chọn C** nếu chỉ tối đa hóa kỳ vọng có điều kiện.

Với **tín hiệu âm**:

\[
EMV(B\mid-)
=\frac{
0,20(-10)+0,40(30)+0,05(70)
}{0,65}
=\frac{13,5}{0,65}
\approx\boxed{20,769}.
\]

\[
EMV(C\mid-)
=\frac{
0,20(-100)+0,40(30)+0,05(140)
}{0,65}
=\frac{-1}{0,65}
\approx\boxed{-1,538}.
\]

A bằng 0. **Chọn B**.

| Tín hiệu | P(tín hiệu) | Best action | Conditional EMV (triệu) | P(tín hiệu)×EMV |
|---|---:|---|---:|---:|
| **Positive** | **0,35** | **C** | **≈74,286** | **26,0** |
| **Negative** | **0,65** | **B** | **≈20,769** | **13,5** |
| **Tổng** | **1,00** | | | **39,5** |

Giá trị kỳ vọng **sau quan sát tín hiệu, trước phí mua tín hiệu**:

\[
EV_{\mathrm{signal}}
=0,35(74,286)+0,65(20,769)
=\boxed{39,5\text{ triệu}}.
\]

Số chính xác theo joint terms là \(26+13,5=39,5\), tránh sai số do làm tròn intermediate values.

### 15.4. EVSI và chi phí mua tín hiệu

\[
EVSI=EV_{\mathrm{signal}}-\max_aEMV(a)
=39,5-30=\boxed{9,5\text{ triệu}}.
\]

Giả sử tín hiệu có chi phí hư cấu **6 triệu** và phải trả dù tín hiệu dương hay âm:

\[
EV_{\mathrm{with\ signal,\ net}}
=39,5-6
=\boxed{33,5\text{ triệu}}.
\]

So với không mua tín hiệu và chọn B có EMV=30:

\[
\mathrm{Net\ value\ of\ signal}
=33,5-30
=\boxed{3,5\text{ triệu}}.
\]

Vậy **theo max EMV, với đủ quyền chọn A/B/C và khả năng nhận tín hiệu trước khi cam kết chi phí**, mua tín hiệu có lợi kỳ vọng **3,5 triệu**. Đây là **kết luận trong mô hình hư cấu**, không là khuyến nghị ký hợp đồng với nhà cung cấp dự báo thật.

### 15.5. EVSI không bao giờ vượt EVPI của cùng bài toán

\[
0\le EVSI\le EVPI
\]

khi thông tin có thể được bỏ qua nếu bất lợi, không có phí trong EVSI và bài toán có cùng tập quyết định/điều kiện. Ở đây:

\[
0\le\boxed{9,5}\le\boxed{20}.
\]

Nếu chương trình tính ra EVSI **lớn hơn EVPI**, cần kiểm:

- Có trộn payoff gộp và ròng?
- Tập phương án có đổi giữa hai phép tính?
- Có cộng chi phí ở nơi này nhưng không ở nơi khác?
- Probabilities/posteriors có cộng đúng 1 không?
- Signal có được nhận trước quyết định như mô hình giả định không?
- Có đếm double benefit do pilot hay không?

### 15.6. Khi C bị giới hạn ngân sách, tín hiệu không đáng mua theo EMV

Trong tập khả thi **A/B** với ngân sách60:

- Tín hiệu dương: B có EMV≈47,143 > A0.
- Tín hiệu âm: B có EMV≈20,769 > A0.

**Hành động vẫn là B dù tín hiệu thế nào**, nên:

\[
EVSI_{\mathrm{A/B\ only}}
=\boxed{0}.
\]

Nếu vẫn trả 6 triệu cho tín hiệu, expected payoff chỉ **30−6=24 triệu**, thấp hơn lựa chọn B không mua tín hiệu. **Thông tin có thể chính xác nhưng không có giá trị quyết định nếu nó không đổi hành động khả thi.**

### 15.7. Không dùng xác suất giả định như performance thật

Một dự báo “80% sensitivity” cần được kiểm:

- Định nghĩa state high bằng biến nào và mốc thời gian nào?
- Sensitivity đo trên sample nào; có leakage không?
- Specificity có thay đổi theo mùa/vùng không?
- Calibration và Brier/log loss thế nào?
- Tín hiệu có đến **trước** quyết định, đủ thời gian triển khai C không?
- Nếu dự báo sai, ai chịu chi phí?
- Khả năng C được kích hoạt nhanh theo signal có thật không?
- Chuyển sang C khi tín hiệu dương còn đáp ứng giới hạn rủi ro không?

Nếu câu trả lời chưa rõ, **EVSI=9,5 chỉ là bài tính điều kiện**, không dùng làm giá mua dữ liệu hoặc mô hình thật.

## 16. Phân tích độ nhạy với xác suất trạng thái

Gọi:

\[
\ell=P(L),\qquad
h=P(H),\qquad
P(N)=1-\ell-h.
\]

Điều kiện:

\[
\ell\ge0,\ h\ge0,\ \ell+h\le1.
\]

Từ ma trận payoff:

\[
EMV(B)
=-10\ell+30(1-\ell-h)+70h
=\boxed{30-40\ell+40h}.
\]

\[
EMV(C)
=-100\ell+30(1-\ell-h)+140h
=\boxed{30-130\ell+110h}.
\]

Chênh giữa C và B:

\[
EMV(C)-EMV(B)
=\boxed{-90\ell+70h}.
\]

### 16.1. Ngưỡng đổi thứ tự B/C

C hơn B về expected net payoff khi:

\[
70h>90\ell
\quad\Longleftrightarrow\quad
\boxed{h>\frac97\ell}.
\]

Tại \(\ell=0,25\):

\[
h>\frac97(0,25)
=\frac9{28}\approx\boxed{0,321429}.
\]

- Nếu high probability dưới khoảng **32,14%** với low giữ 25%, B có EMV lớn hơn C.
- Nếu high probability **35%**, low vẫn 25% (normal còn 40%), ta có:
  - B: \(30-40(0,25)+40(0,35)=\boxed{34}\) triệu.
  - C: \(30-130(0,25)+110(0,35)=\boxed{36}\) triệu.
  - C đứng đầu **theo max EMV nếu đủ budget/risk appetite**.

**Đây là threshold có điều kiện**, không phải prediction rằng high demand sẽ đạt 35%.

### 16.2. Lưu ý xác suất là một tổng cố định

Không thể tăng \(P(H)\) từ 25% lên 35% mà vẫn giữ cả \(P(L)=25\%\) và \(P(N)=50\%\): tổng thành 110%. Khi chọn \(\ell=0,25,\ h=0,35\), normal phải bằng **0,40**. Mọi sensitivity grid phải giữ xác suất **không âm và tổng1**.

### 16.3. Tại sao bảng threshold có thể hữu ích hơn dự báo điểm?

Quản lý không nhất thiết cần phân biệt 30,00 với 30,01 triệu, nhưng cần biết: **“Nếu khả năng high vượt 32,14% với low giữ 25%, thứ tự EMV đổi từ B sang C.”** Việc này giúp quyết định **cần thêm dữ liệu gì**: nếu dự báo high đang quanh 20%, khó có khả năng đổi lựa chọn; nếu đang quanh 32%, độ bất định của probability quan trọng hơn.

## 17. Độ nhạy với chi phí và contribution margin

### 17.1. So C với B trên expected gross

Ở base probabilities:

- Expected incremental bookings B: \(0,25(60)+0,50(140)+0,25(220)=\boxed{140}\).
- Expected incremental bookings C: \(0,25(0)+0,50(260)+0,25(480)=\boxed{250}\).
- Expected gross B: \(140\times0,5=\boxed{70}\) triệu.
- Expected gross C: \(250\times0,5=\boxed{125}\) triệu.

C đem lại **55 triệu expected gross cao hơn B**, nhưng **đắt hơn 60 triệu fixed cost**:

\[
EMV(C)-EMV(B)=55-60=\boxed{-5}.
\]

Do đó, một câu chuyện “C tạo thêm 110 bookings kỳ vọng so với B” **chưa đủ** chọn C; cần xem **margin/unit và incremental fixed cost**.

### 17.2. Ngưỡng fixed cost của C

Giữ nguyên gross của hai phương án và cost B40:

\[
EMV(B)=70-40=30.
\]

Để C hòa EMV B:

\[
125-F_C=30
\quad\Rightarrow\quad
\boxed{F_C=95\text{ triệu}}.
\]

- Nếu C cost **100**: EMV C25 < B30.
- Nếu C cost **95**: EMV C30 = B30.
- Nếu C cost **90**: EMV C35 > B30.

Những ngưỡng này chỉ đúng nếu **giảm chi phí không làm đổi số booking, quality, thời gian và rủi ro** — một giả định cần kiểm trong thực tế.

### 17.3. Ngưỡng contribution margin

Gọi \(m\) là triệu VND đóng góp cho mỗi booking tăng thêm, giả sử cùng margin B/C:

\[
EMV(B)=140m-40,
\qquad
EMV(C)=250m-100.
\]

C hơn B khi:

\[
(250-140)m>100-40
\quad\Rightarrow\quad
m>\frac{60}{110}
=\boxed{0,545455\text{ triệu/booking}}.
\]

| Margin/booking (triệu) | EMV B | EMV C | Đứng đầu giữa B/C |
|---|---:|---:|---|
| **0,40** | **16** | **0** | B |
| **0,50** | **30** | **25** | B |
| **0,60** | **44** | **50** | C |

Margin thay đổi có thể kéo theo chi phí vận hành và nhu cầu; bảng giả định **only-one-input-changes**. Khi costs và margin cùng thay, cần joint scenarios.

## 18. Robust analysis khi probabilities chưa đáng tin

Thay vì coi prior 25–50–25 là chính xác, giả sử do bằng chứng còn yếu nên chỉ biết:

\[
0,15\le P(L)\le0,35,
\]

\[
0,15\le P(H)\le0,35,
\]

\[
P(N)=1-P(L)-P(H)\ge0.
\]

Với các giới hạn này, \(P(N)\in[0,30;0,70]\).

### 18.1. Worst-case EMV trong vùng xác suất cho phép

Từ công thức mục16:

\[
EMV(B)=30-40\ell+40h,
\]

\[
EMV(C)=30-130\ell+110h.
\]

Cả hai nhỏ nhất tại \(\ell=0,35,\ h=0,15\) (normal=0,50):

- B: \(30-40(0,35)+40(0,15)=\boxed{22}\) triệu.
- C: \(30-130(0,35)+110(0,15)=\boxed{1}\) triệu.
- A: 0 ở mọi xác suất.

**Maximin over probability-uncertainty** chọn **B** vì worst expected payoff B22 > C1 > A0. Nhưng đây là một **mô hình ambiguity set do người viết đặt**, không phải CI cho probabilities. Nếu vùng xác suất rộng hơn hoặc rủi ro xuất hiện state mới, kết quả có thể khác.

### 18.2. Robustness không đồng nghĩa “an toàn chắc chắn”

B có worst **EMV** 22 trong **nhóm phân phối giả định**, nhưng payoff trong low state vẫn **−10**. Điều này không mâu thuẫn: một bên là **kỳ vọng tệ nhất qua các phân phối**, một bên là **kết quả tệ nhất ở một trạng thái**. Người ra quyết định cần hiểu mình đang bảo vệ tiêu chí nào.

## 19. Stress scenario ngoài phân phối cơ sở

**Mini-case thay đổi model, không cộng vào bảng base như kịch bản thứ tư với tổng xác suất 105%.**

Giả sử có nguy cơ gián đoạn nghiêm trọng chiếm **5% xác suất toàn quý**. Nếu không gián đoạn (95%), ba trạng thái cũ giữ tỷ trọng tương đối 25–50–25. Payoff ở gián đoạn:

- A: **0 triệu** (định nghĩa incremental so baseline; trong thực tế A cũng có thể bị ảnh hưởng).
- B: **−80 triệu**.
- C: **−250 triệu**.

Xác suất mới:

| State | Xác suất mới |
|---|---:|
| Low nhưng không gián đoạn | \(0,95\times0,25=\)**0,2375** |
| Normal nhưng không gián đoạn | \(0,95\times0,50=\)**0,4750** |
| High nhưng không gián đoạn | \(0,95\times0,25=\)**0,2375** |
| Gián đoạn | **0,0500** |
| **Tổng** | **1,0000** |

EMV mới:

\[
EMV_{\mathrm{stress}}(B)
=0,95(30)+0,05(-80)
=\boxed{24,5\text{ triệu}}.
\]

\[
EMV_{\mathrm{stress}}(C)
=0,95(25)+0,05(-250)
=\boxed{11,25\text{ triệu}}.
\]

Với kịch bản này, B vẫn có EMV cao hơn, nhưng **worst payoff giảm từ −10 xuống −80**. Stress scenario không chỉ làm thay đổi average; nó mở ra rủi ro đuôi có thể **vi phạm hard loss cap −50**. Nếu quy tắc rủi ro áp dụng cho cả state severe, B **không còn đạt** cap đó, có thể phải chọn A hoặc thiết kế phương án giảm thiểu.

Điều cần học: **ràng buộc an toàn không thể được “bù” bằng xác suất biến cố hiếm nhỏ** nếu tổ chức yêu cầu bảo vệ tail outcomes.

## 20. Dòng tiền theo thời gian và chiết khấu

Base case trừ gross và fixed cost trong cùng quý **không chiết khấu**. Nếu triển khai thật, nên xét thời điểm dòng tiền.

**Mini-case thời điểm tách biệt**, vẫn dùng gross kỳ vọng B70/C125 triệu:

- Chi phí cố định chi **ngay đầu quý (t=0)**.
- Lợi ích gộp nhận **cuối quý (t=1 quý)**.
- Giả sử tỷ lệ chiết khấu **3% hiệu dụng cho đúng một quý** (hư cấu).

\[
NPV(a)
=-F_a+\frac{E[G_a]}{1+0,03}.
\]

Do đó:

\[
NPV(B)=-40+\frac{70}{1,03}
\approx\boxed{27,961\text{ triệu}}.
\]

\[
NPV(C)=-100+\frac{125}{1,03}
\approx\boxed{21,359\text{ triệu}}.
\]

A vẫn bằng 0 theo incremental baseline. **Không so NPV đã chiết khấu của B với EMV chưa chiết khấu của C**. Nếu muốn tính risk/EVPI/EVSI sau chiết khấu, cần **tính lại toàn bộ scenario payoffs** theo cùng timing convention.

### 20.1. Tránh double-count risk trong discount rate

Một quy trình thẩm định có thể dùng risk-adjusted discount rates, certainty-equivalent cash flows hoặc utility/constraint approach. Nếu vừa dùng **rate đã cộng risk premium**, vừa trừ tiếp một expected-loss allowance cho **chính rủi ro đã phản ánh**, có thể double-count. Phải nêu rõ **loại rủi ro được xử lý ở đâu**; không tùy tiện tăng discount rate vì “C trông rủi ro”.

### 20.2. Quý so với năm

Rate 3% ở đây là **cho một quý**, không phải 3%/năm. Nếu có cost of capital năm \(r_y\), tỷ lệ hiệu dụng theo quý có thể quy đổi \((1+r_y)^{1/4}-1\) khi phù hợp quy ước. Không lấy 12%/năm rồi tự coi tương đương chính xác 3%/quý nếu không ghi giả định.

## 21. Khi nào một dự án có thể triển khai thử theo giai đoạn?

Không phải lúc nào cũng phải quyết định “A/B/C cho toàn bộ quý ngay hôm nay”. Có thể có **phương án giai đoạn**:

1. Thử B trên một nhóm eligible nhỏ, có holdout và safety guardrails.
2. Đo causal lift của confirmed bookings, contact rate, quality, variable costs.
3. Cập nhật ước lượng margin, trạng thái nhu cầu, thực hiện/chi phí thực tế.
4. Chỉ mở rộng theo ngưỡng evidence đã xác định.
5. Nếu C có phần triển khai không đảo ngược, cân nhắc pilot, stop-loss và option to wait.
6. Tách **chi phí thông tin** của thử nghiệm khỏi **giá trị sản phẩm do pilot tạo ra** để tránh double-count.
7. Nếu việc thử pilot làm lỡ mùa nhu cầu cao, tính thêm **cost of delay**.

Một rollout theo giai đoạn là **phương án D mới** với cash flows, thông tin và timing riêng, không thể giả định nó có value bằng EVSI9,5 cộng EMV B30 mà chưa mô hình khả năng chuyển đổi và phí.

## 22. Phân biệt bất định dự báo và biến động kết quả

Có hai lớp bất định:

- **Aleatory variability:** trạng thái nhu cầu thay đổi; ngay cả biết phân phối chính xác, outcome quý có thể khác EMV.
- **Epistemic/model uncertainty:** ta không biết xác suất trạng thái thật, margin, số booking tăng thêm hoặc cơ chế causal đủ chính xác.

Ví dụ:

- **SD(B)≈28,284** đo độ phân tán **trong phân phối ba trạng thái đã giả định**.
- Khoảng \(P(H)\in[0,15;0,35]\) ở mục18 thể hiện **khả năng xác suất đầu vào chưa chắc**, không làm SD tự thành confidence interval.
- Một mô hình dự báo có uncertainty khoảng ước lượng probability cần kiểm **calibration và thời gian quan sát**.
- Một lift estimate từ A/B có confidence interval riêng; đưa distribution của lift vào decision model đòi tránh **giả định độc lập không đúng** giữa cost, demand, margin và lift.

Không được dùng một bộ seeds của Monte Carlo để đánh giá tất cả uncertainty nếu input distributions chỉ là con số đặt tùy ý.

### 22.1. Làm gì khi xác suất không đáng tin?

- Công bố chúng là **assumptions**, không phải estimated facts.
- Tìm historical data đủ kỳ và kiểm seasonality/channel/product changes.
- Nếu dùng expert elicitation, ghi nguồn, calibration và bất đồng.
- Phân tích **ngưỡng đổi quyết định**, không chỉ forecast điểm.
- Làm stress tests với low-probability/high-impact states.
- Theo dõi realized outcomes để cập nhật distributions định kỳ.
- Nếu quan trọng, thiết kế pilot/data collection có EVSI dựa trên performance được kiểm.
- Không dùng posterior quá tự tin với sample quá ít.

## 23. Để dự báo số booking tăng thêm, cần thiết kế causal phù hợp

Các bảng booking tăng thêm của B/C không thể suy ra bằng cách lấy tổng booking sau cải tiến trừ trước cải tiến rồi gọi là causal lift.

Một phép đo đáng tin hơn có thể gồm:

1. **Định nghĩa outcome**: confirmed/completed bookings, net contribution, refunds/cancellations.
2. **Eligibility và assignment unit**: user, booking, region hoặc vendor; xác định interference.
3. **Cửa sổ quan sát**: bao lâu sau khi gửi thông báo/tích hợp đối tác.
4. **Control group / counterfactual**: A/B randomized khi khả thi hoặc quasi-experiment có assumptions rõ.
5. **Intention-to-treat**: tránh chọn chỉ người đã nhận thông báo/hoàn tất booking nếu điều đó bị treatment ảnh hưởng.
6. **Baseline mix**: demand, seasonality, repeat/new users và channel traffic.
7. **Uncertainty**: CI hoặc distribution cho incremental bookings; sample size/power.
8. **Guardrails**: complaints, delivery quality, fraud, latency, refunds và partner capacity.
9. **Unit economics**: margin per incremental booking, cannibalization và variable operational cost.
10. **External validity**: pilot population có đại diện lúc rollout cả quý không?

Nếu thiếu causal design, nên gọi những con số này là **planning assumptions/scenarios**, không gắn nhãn “tác động đã được chứng minh”.

## 24. Bảng dữ liệu đầu vào phải có hợp đồng kiểm tra

Trước một phép tính EMV, cần tối thiểu:

| Kiểm tra | Yêu cầu |
|---|---|
| Scenario IDs | Mỗi trạng thái có một mã và định nghĩa |
| Exhaustive/mutually exclusive | State set đủ bao phủ/không trùng theo mô hình |
| Probabilities | Không âm, finite, tổng bằng1 |
| Action IDs | Không trùng, có owner/scope |
| Feasibility | Ngân sách, rủi ro, chất lượng, hợp đồng |
| Gross value | Cùng metric/unit/timing |
| Cost | Trừ đúng một lần, phân loại fixed/variable |
| Cash flow | Incremental so cùng baseline và state |
| Missing | Không tự coi missing payoff =0 |
| Scenario probability | Nếu bị action ảnh hưởng, phải mô hình conditional |
| Alignment | Trường `low` của B phải là **cùng trạng thái** với low của C |
| Sensitivity | Có khoảng plausible/provenance |
| Reproducibility | Snapshot, version, tác giả assumptions |
| Decision rule | Max EMV, risk cap, info decision hoặc utility rõ ràng |

Một lỗi nhỏ như **sắp xếp cột state theo chữ cái** ở bảng A nhưng theo business order ở B có thể khiến phép dot product nhân sai xác suất — một con số Python vẫn hợp lệ về kiểu nhưng **sai mô hình kinh doanh**.

## 25. Khuyến nghị phải tách rõ ba lớp

| Lớp | Có thể viết gì ở case? | Không nên viết gì? |
|---|---|---|
| **Dữ kiện/giả định** | “Giả sử P(L/N/H)=25/50/25%, margin0,5 triệu/booking, cost B40/C100” | “Đây là xác suất thị trường và chi phí đã được xác minh” |
| **Kết quả tính theo model** | “EMV B30, C25; C có worst loss100; EVPI20” | “B sẽ chắc chắn đem thêm 30 triệu” |
| **Quyết định có điều kiện** | “Với max EMV và constraints của case, ưu tiên B; xác minh causal lift/cost và theo dõi trigger” | “B là lựa chọn tốt nhất mọi điều kiện” |

Một mô hình quyết định tốt phải có **chữ “nếu” có ý nghĩa**. Hãy nói **nếu** xác suất, chi phí, margin và constraints đúng, kết quả là gì; **nếu** high probability vượt một ngưỡng thì phải tái đánh giá; **nếu** rủi ro vượt cap thì không tiếp tục dù EMV dương.

### 25.1. Đừng biến mô hình thành quyết định tự động

Kết quả có thể hỗ trợ hội đồng duyệt ngân sách, nhưng cần người có quyền quản trị:

- Xác minh input assumptions và nguồn.
- Phê duyệt appetite/constraints.
- Xem hậu quả không quy đổi được ra tiền.
- Phê duyệt phương án, điều kiện dừng và trách nhiệm.
- Kiểm quyền riêng tư/an toàn và tác động lên người dùng.
- Theo dõi thực tế, phản hồi khi dự báo sai.

**“Maximize a formula” không phải quyền phê duyệt.** Người phân tích có trách nhiệm minh bạch phạm vi và bất định.

## 26. Decision tree có tín hiệu: nhớ thứ tự thời gian

~~~mermaid
flowchart TD
    START["Trước khi đầu tư"] --> DEC{"Có mua tín hiệu giá 6?"}
    DEC -->|Không| NOW["Chọn B theo EMV 30"]
    DEC -->|Có| SIG{"Nhận tín hiệu nhu cầu"}
    SIG -->|Positive, P=0.35| POS["Nếu mọi phương án khả thi: chọn C"]
    SIG -->|Negative, P=0.65| NEG["Chọn B"]
    POS --> V1["Expected value contribution: 26"]
    NEG --> V2["Expected value contribution: 13.5"]
    V1 --> T["EV trước phí 39.5; sau phí 33.5"]
    V2 --> T
~~~

Cây này chỉ hợp lý nếu **mua tín hiệu trước**, kết quả được biết **trước khi commit chi phí B/C**, và **không có ràng buộc budget/risk loại C**. Nếu C cần ba tháng để tích hợp nhưng tín hiệu đến vào cuối quý, hành động C sau tín hiệu **không khả thi**; EVSI thực có thể bằng 0 hoặc thấp hơn.

Dấu phân nhánh là quyết định và thông tin, không phải mô hình causal. **Kết luận của EVSI phụ thuộc chronology và feasibility**, không chỉ Bayes.

## 27. Notebook Python: tạo ma trận quyết định trong bộ nhớ

Các đoạn mã tiếp theo là **ví dụ tự chứa bằng Python/pandas/NumPy**, chạy theo thứ tự trong notebook, không gọi API hoặc dữ liệu thật. Các con số xuất hiện trong `assert` được tính từ bảng giả định đã trình bày; đây là **hàng rào kiểm tính nhất quán**, không phải bằng chứng mô hình đã được kiểm bằng dữ liệu khách.

### 27.1. Khởi tạo scenario probabilities

~~~python
import numpy as np
import pandas as pd

STATES = ["low", "normal", "high"]
ACTIONS = ["A", "B", "C"]

probs = pd.Series(
    [0.25, 0.50, 0.25],
    index=STATES,
    name="probability",
    dtype=float,
)

assert probs.index.tolist() == STATES
assert probs.notna().all()
assert np.isfinite(probs.to_numpy()).all()
assert probs.ge(0).all()
assert np.isclose(probs.sum(), 1.0)

print(probs.to_string())
~~~

**Kiểm định nghĩa state phải đến trước phép toán.** Cột `normal` của phương án B phải đúng cùng bối cảnh demand với `normal` của C. Nếu đổi labels hoặc thiếu một state, phép toán theo vị trí dễ sinh output sai mà không báo lỗi.

### 27.2. Booking tăng thêm và fixed costs

~~~python
bookings = pd.DataFrame(
    [
        [0, 0, 0],
        [60, 140, 220],
        [0, 260, 480],
    ],
    index=ACTIONS,
    columns=STATES,
    dtype=float,
)

fixed_cost = pd.Series(
    {"A": 0.0, "B": 40.0, "C": 100.0},
    name="fixed_cost_million_vnd",
)

margin_per_booking = 0.5

assert bookings.shape == (3, 3)
assert bookings.index.tolist() == ACTIONS
assert bookings.columns.tolist() == STATES

assert bookings.ge(0).all().all()
assert fixed_cost.index.is_unique
assert fixed_cost.ge(0).all()
assert margin_per_booking > 0

print("Incremental bookings:")
print(bookings.to_string())
~~~

Một **bookings matrix** không phải là booking log thật. Nó chứa **giá trị gia tăng dự kiến do phương án gây ra** dưới từng trạng thái, tức giả định causal uplift cho mô hình quyết định. Nếu các con số đến từ forecast, cần lưu nguồn, cutoff, confidence interval và các điều chỉnh cannibalization/retention.

### 27.3. Lập gross contribution và net payoff

~~~python
gross = bookings * margin_per_booking

net = gross.sub(
    fixed_cost,
    axis="index",
)

expected_net_matrix = pd.DataFrame(
    [
        [0, 0, 0],
        [-10, 30, 70],
        [-100, 30, 140],
    ],
    index=ACTIONS,
    columns=STATES,
    dtype=float,
)

assert net.shape == (3, 3)
assert np.allclose(
    net.to_numpy(),
    expected_net_matrix.to_numpy(),
)

assert np.isfinite(net.to_numpy()).all()
assert net.loc["B", "low"] == -10.0
assert net.loc["C", "high"] == 140.0

print(
    "Net payoff (million VND):"
)
print(net.to_string())
~~~

`.sub(fixed_cost, axis="index")` căn fixed cost theo **tên phương án trên index**, không theo vị trí mảng vô danh. Đây là lợi thế của pandas, nhưng vẫn cần `assert` về nhãn/shape và completeness: một tên hành động bị gõ sai có thể tạo `NaN`, không được tự `fillna(0)`.

## 28. Notebook: EMV, ROI, break-even và risk summary

### 28.1. Tính expected gross và EMV bằng căn nhãn state

~~~python
expected_gross = gross.mul(
    probs, axis="columns"
).sum(axis=1)

emv = net.mul(
    probs, axis="columns"
).sum(axis=1)

assert np.allclose(
    expected_gross.loc[ACTIONS].to_numpy(),
    [0.0, 70.0, 125.0],
)

assert np.allclose(
    emv.loc[ACTIONS].to_numpy(),
    [0.0, 30.0, 25.0],
)

assert np.allclose(
    expected_gross-fixed_cost,
    emv,
)

best_action = str(emv.idxmax())

assert best_action == "B"

print(
    "EMV (million VND):"
)
print(emv.to_string())
~~~

Chú ý `emv` là **ròng** vì được tính từ `net`. Nếu vô tình dùng `gross`, C có expected gross125 > B70 nhưng **đó không phải expected net**; lựa chọn theo gross sẽ sai mục tiêu.

### 28.2. ROI và số booking hòa vốn

~~~python
expected_incremental_bookings = (
    bookings.mul(
        probs, axis="columns"
    ).sum(axis=1)
)

assert np.allclose(
    expected_incremental_bookings[
        ACTIONS
    ].to_numpy(),
    [0.0, 140.0, 250.0],
)

roi = (
    emv.loc[["B", "C"]]
    / fixed_cost.loc[["B", "C"]]
)

assert np.isclose(roi.loc["B"], 0.75)
assert np.isclose(roi.loc["C"], 0.25)

break_even_bookings = (
    fixed_cost.loc[["B", "C"]]
    / margin_per_booking
)

assert break_even_bookings.loc["B"] == 80.0
assert break_even_bookings.loc["C"] == 200.0

print("ROI (one quarter):")
print((roi*100).round(2))

print("Break-even additional bookings:")
print(break_even_bookings)
~~~

Không thực hiện phép chia ROI cho A vì chi phí cố định bằng 0. Muốn tính **incremental ROI cho một phương án staged pilot**, phải định nghĩa total fixed/variable costs và incremental payoffs riêng, không sao chép ROI B/C.

### 28.3. Variance, SD, P(loss), expected downside

~~~python
centered = net.sub(
    emv, axis="index"
)

variance = (
    centered.pow(2)
    .mul(probs, axis="columns")
    .sum(axis=1)
)

standard_deviation = np.sqrt(
    variance
)

p_loss = (
    net.lt(0)
    .astype(float)
    .mul(probs, axis="columns")
    .sum(axis=1)
)

# Loss magnitude below zero:
downside_amount = (-net).clip(
    lower=0
)

expected_downside = (
    downside_amount
    .mul(probs, axis="columns")
    .sum(axis=1)
)

worst_payoff = net.min(axis=1)
best_payoff = net.max(axis=1)

assert np.allclose(
    variance.loc[ACTIONS].to_numpy(),
    [0.0, 800.0, 7225.0],
)

assert np.allclose(
    standard_deviation.loc[ACTIONS].to_numpy(),
    [0.0, np.sqrt(800.0), 85.0],
)

assert np.allclose(
    p_loss.loc[ACTIONS].to_numpy(),
    [0.0, 0.25, 0.25],
)

assert np.allclose(
    expected_downside.loc[ACTIONS].to_numpy(),
    [0.0, 2.5, 25.0],
)

risk_report = pd.DataFrame({
    "EMV_million": emv,
    "variance_million_squared": variance,
    "SD_million": standard_deviation,
    "P_loss": p_loss,
    "expected_downside_million": (
        expected_downside
    ),
    "worst_million": worst_payoff,
    "best_million": best_payoff,
})

print(risk_report.round(3).to_string())
~~~

`variance` có đơn vị **(triệu VND)²**, còn `SD`, EMV, downside là **triệu VND**. `P_loss` là xác suất thuần (0–1). Đừng in variance800 triệu như một khoản tiền.

### 28.4. Kiểm cận trên/dưới của kỳ vọng

Với xác suất không âm, tổng bằng1:

\[
\min_s N_{a,s}
\le EMV(a)\le
\max_sN_{a,s}.
\]

~~~python
assert (
    emv >= worst_payoff
).all()

assert (
    emv <= best_payoff
).all()
~~~

Nếu một kỳ vọng nằm ngoài min/max payoff thì rất có thể probabilities tổng khác1, nhân sai cột, double-count costs hoặc code đang dùng một payoff matrix khác.

## 29. Notebook: regret, maximin, minimax regret và EVPI

### 29.1. Ma trận regret

~~~python
best_by_state = net.max(axis=0)

assert np.allclose(
    best_by_state.loc[STATES].to_numpy(),
    [0.0, 30.0, 140.0],
)

regret = (
    best_by_state - net
)

expected_regret = (
    regret.mul(
        probs, axis="columns"
    ).sum(axis=1)
)

max_regret = regret.max(axis=1)

assert np.allclose(
    regret.loc[ACTIONS, STATES].to_numpy(),
    [
        [0, 30, 140],
        [10, 0, 70],
        [100, 0, 0],
    ],
)

assert np.allclose(
    expected_regret.loc[ACTIONS].to_numpy(),
    [50.0, 20.0, 25.0],
)

assert np.allclose(
    max_regret.loc[ACTIONS].to_numpy(),
    [140.0, 70.0, 100.0],
)

assert expected_regret.idxmin() == "B"
assert max_regret.idxmin() == "B"

print("Regret matrix:")
print(regret.to_string())

print("Expected regret:")
print(expected_regret.to_string())
~~~

`regret = best_by_state-net` tận dụng index alignment theo **state columns**; nên vẫn kiểm ma trận mục tiêu. Nếu lấy max payoff từ một phương án **không đủ điều kiện**, regret cho feasible actions có thể bị phóng đại so với lựa chọn thực hiện được.

### 29.2. Tính EVPI và đẳng thức EOL

~~~python
ev_with_perfect_information = float(
    best_by_state.mul(probs).sum()
)

ev_without_new_information = float(
    emv.max()
)

evpi = (
    ev_with_perfect_information
    - ev_without_new_information
)

assert np.isclose(
    ev_with_perfect_information,
    50.0,
)

assert np.isclose(evpi, 20.0)

assert np.isclose(
    evpi, expected_regret.min()
)

print("EVPI (million VND):", evpi)
~~~

### 29.3. Tập phương án bị ngân sách hạn chế

~~~python
budget_cap = 60.0

feasible_actions = fixed_cost[
    fixed_cost <= budget_cap
].index.tolist()

assert feasible_actions == ["A", "B"]

feasible_net = net.loc[
    feasible_actions
]

perfect_feasible = float(
    feasible_net.max(axis=0)
    .mul(probs)
    .sum()
)

no_info_feasible = float(
    emv.loc[
        feasible_actions
    ].max()
)

evpi_feasible = (
    perfect_feasible
    - no_info_feasible
)

assert np.isclose(
    perfect_feasible, 32.5
)

assert np.isclose(
    evpi_feasible, 2.5
)
~~~

Thông tin hoàn hảo về state chỉ có giá trị tối đa **2,5 triệu** nếu A/B là hai lựa chọn khả thi; không đem EVPI 20 từ bài toán có C sang.

## 30. Notebook: kiểm hard constraints trước khi chọn

~~~python
budget = 60.0
maximum_acceptable_loss = 50.0

budget_ok = fixed_cost <= budget

loss_cap_ok = (
    net.min(axis=1)
    >= -maximum_acceptable_loss
)

feasible_mask = (
    budget_ok & loss_cap_ok
)

assert feasible_mask.to_dict() == {
    "A": True,
    "B": True,
    "C": False,
}

feasible_emv = emv.loc[
    feasible_mask
]

assert feasible_emv.idxmax() == "B"

# Một chính sách thay thế, giới hạn P(loss):
p_loss_cap = 0.20

chance_constraint = (
    p_loss <= p_loss_cap
)

assert chance_constraint.to_dict() == {
    "A": True,
    "B": False,
    "C": False,
}

assert emv.loc[
    chance_constraint
].idxmax() == "A"
~~~

Hai constraints cho hai kết quả khác nhau không có nghĩa code sai; chúng phản ánh **chính sách chấp nhận rủi ro khác nhau**. Nếu một phương án vi phạm quy định bắt buộc hoặc chất lượng tối thiểu, cần loại trước, ngay cả khi pass các phép kiểm số học này.

## 31. Notebook: sensitivity với probabilities low/high

### 31.1. Viết hàm có kiểm vùng xác suất hợp lệ

~~~python
def emv_under_state_probs(
    p_low, p_high, payoff_matrix=net
):
    p_normal = (
        1.0 - p_low - p_high
    )

    scenario_prob = pd.Series(
        [p_low, p_normal, p_high],
        index=STATES,
        dtype=float,
    )

    if not np.isfinite(
        scenario_prob.to_numpy()
    ).all():
        raise ValueError(
            "Probabilities must be finite"
        )

    if scenario_prob.lt(-1e-12).any():
        raise ValueError(
            "Probabilities cannot be negative"
        )

    if not np.isclose(
        scenario_prob.sum(), 1.0
    ):
        raise ValueError(
            "Probabilities must sum to one"
        )

    if not payoff_matrix.columns.equals(
        scenario_prob.index
    ):
        raise ValueError(
            "State labels/order mismatch"
        )

    return payoff_matrix.mul(
        scenario_prob,
        axis="columns",
    ).sum(axis=1)


base_from_function = emv_under_state_probs(
    0.25, 0.25
)

assert np.allclose(
    base_from_function.loc[ACTIONS].to_numpy(),
    [0.0, 30.0, 25.0],
)
~~~

Với mô hình thực có hàng trăm states, nên dùng vector xác suất được lấy trực tiếp từ **model version** và kiểm normalization/coverage theo trạng thái; không tự sắp cột và giả định đã align.

### 31.2. So high probability 25% và 35%

~~~python
shifted = emv_under_state_probs(
    p_low=0.25,
    p_high=0.35,
)

assert np.isclose(
    shifted.loc["B"], 34.0
)

assert np.isclose(
    shifted.loc["C"], 36.0
)

assert shifted.idxmax() == "C"

threshold_high = (
    90.0/70.0
    * 0.25
)

assert np.isclose(
    threshold_high,
    9/28,
)

print(
    "High probability threshold at low=25%:",
    threshold_high,
)
~~~

Nếu C có worst loss −100 và không đạt risk cap, **không** tự chọn C chỉ vì high probability 35% làm EMV C36 > B34. Threshold này chỉ nói **thứ tự kỳ vọng**, không thay feasibility.

### 31.3. Grid robustness trên vùng xác suất giả định

~~~python
grid_rows = []

low_grid = np.linspace(
    0.15, 0.35, 21
)

high_grid = np.linspace(
    0.15, 0.35, 21
)

for p_low in low_grid:
    for p_high in high_grid:
        if p_low + p_high > 1.0:
            continue

        result = emv_under_state_probs(
            p_low, p_high
        )

        for action in ACTIONS:
            grid_rows.append({
                "p_low": p_low,
                "p_high": p_high,
                "action": action,
                "EMV": float(result[action]),
            })

grid = pd.DataFrame(grid_rows)

assert len(grid) == 21*21*3

worst_over_probabilities = (
    grid.groupby("action")["EMV"].min()
)

assert np.isclose(
    worst_over_probabilities.loc["A"],
    0.0,
)

assert np.isclose(
    worst_over_probabilities.loc["B"],
    22.0,
)

assert np.isclose(
    worst_over_probabilities.loc["C"],
    1.0,
)

assert (
    worst_over_probabilities.idxmax()
    == "B"
)
~~~

Đây là **grid rời rạc** trên khoảng probabilities; vì EMV ở case tuyến tính theo low/high, điểm xấu nhất của hình chữ nhật có thể kiểm bằng các biên. Với mô hình có nonlinear interactions hoặc constraints phức tạp, grid thưa có thể **bỏ sót** worst-case; cần giải bài toán tối ưu/robustness phù hợp.

### 31.4. Vẽ đường ranh giới B/C theo xác suất

~~~python
import matplotlib.pyplot as plt

p_low_plot = np.linspace(
    0.0, 0.40, 100
)

p_high_threshold = (
    90.0/70.0
    * p_low_plot
)

fig, ax = plt.subplots(figsize=(8, 5))

ax.plot(
    p_low_plot,
    p_high_threshold,
    label="EMV C = EMV B",
)

ax.scatter(
    [0.25, 0.25],
    [0.25, 0.35],
)

ax.set_xlim(0, 0.40)
ax.set_ylim(0, 0.60)

ax.set_xlabel("P(nhu cầu thấp)")
ax.set_ylabel("P(nhu cầu cao)")

ax.set_title(
    "Ngưỡng EMV theo xác suất giả định"
)

ax.legend()
ax.grid(alpha=.25)

plt.tight_layout()
plt.show()
~~~

Đường biểu diễn cân bằng EMV trong vùng low/high khả thi. Phần \(p_{\mathrm{low}}+p_{\mathrm{high}}>1\) không phải phân phối hợp lệ, dù trục hình có thể hiển thị; nên mask vùng đó nếu tạo heatmap quyết định thực tế.

## 32. Notebook: độ nhạy với cost và contribution margin

~~~python
expected_bookings = (
    bookings.mul(
        probs, axis="columns"
    ).sum(axis=1)
)

assert np.isclose(
    expected_bookings["B"], 140
)

assert np.isclose(
    expected_bookings["C"], 250
)

expected_gross_gap = (
    expected_gross["C"]
    - expected_gross["B"]
)

incremental_fixed_cost = (
    fixed_cost["C"]
    - fixed_cost["B"]
)

assert expected_gross_gap == 55.0
assert incremental_fixed_cost == 60.0

assert np.isclose(
    emv["C"]-emv["B"],
    -5.0,
)

cost_C_break_even = (
    expected_gross["C"] - emv["B"]
)

assert np.isclose(
    cost_C_break_even,
    95.0,
)

margin_break_even = (
    incremental_fixed_cost
    / (
        expected_bookings["C"]
        - expected_bookings["B"]
    )
)

assert np.isclose(
    margin_break_even,
    60/110,
)

for margin in [0.4, 0.5, 0.6]:
    projected_emv = (
        expected_bookings*margin
        - fixed_cost
    )

    print(
        f"Margin={margin:.2f} million/booking",
        projected_emv.round(2).to_dict(),
    )
~~~

Trong case, ngưỡng margin khoảng **0,5455 triệu/booking** cho B/C hòa EMV. Nhưng nếu margin thay vì **mix sản phẩm** thì uplift bookings và các costs cũng có thể đổi theo; đây chỉ là **one-way sensitivity**.

## 33. Notebook: mô hình tín hiệu và Bayes cho EVSI

### 33.1. Tạo likelihood P(positive|state)

~~~python
signal_positive_given_state = pd.Series(
    [0.20, 0.20, 0.80],
    index=STATES,
    name="P_positive_given_state",
)

assert (
    signal_positive_given_state
    .between(0, 1)
).all()

joint_positive = (
    probs * signal_positive_given_state
)

joint_negative = (
    probs
    * (1-signal_positive_given_state)
)

prob_positive = float(
    joint_positive.sum()
)

prob_negative = float(
    joint_negative.sum()
)

assert np.isclose(
    prob_positive, 0.35
)

assert np.isclose(
    prob_negative, 0.65
)

assert np.allclose(
    (joint_positive+joint_negative)
    .loc[STATES].to_numpy(),
    probs.loc[STATES].to_numpy(),
)
~~~

Đây là likelihoods **giả định**, không phải confusion matrix của model đã được đánh giá. Nếu tín hiệu có độ trễ khiến không thể chuyển sang C sau khi xem, cần giới hạn tập hành động từ đầu.

### 33.2. Tính posteriors và expected payoffs có điều kiện

~~~python
posterior_positive = (
    joint_positive/prob_positive
)

posterior_negative = (
    joint_negative/prob_negative
)

assert np.isclose(
    posterior_positive.sum(), 1.0
)

assert np.isclose(
    posterior_negative.sum(), 1.0
)

expected_given_positive = (
    net.mul(
        posterior_positive,
        axis="columns",
    ).sum(axis=1)
)

expected_given_negative = (
    net.mul(
        posterior_negative,
        axis="columns",
    ).sum(axis=1)
)

assert np.isclose(
    expected_given_positive["B"],
    16.5/0.35,
)

assert np.isclose(
    expected_given_positive["C"],
    26.0/0.35,
)

assert np.isclose(
    expected_given_negative["B"],
    13.5/0.65,
)

assert np.isclose(
    expected_given_negative["C"],
    -1.0/0.65,
)

assert (
    expected_given_positive.idxmax()
    == "C"
)

assert (
    expected_given_negative.idxmax()
    == "B"
)
~~~

### 33.3. EVSI, phí tín hiệu và giới hạn EVPI

~~~python
ev_with_signal = (
    prob_positive
    * expected_given_positive.max()
    + prob_negative
    * expected_given_negative.max()
)

evsi = (
    ev_with_signal
    - ev_without_new_information
)

signal_cost = 6.0

ev_with_signal_after_cost = (
    ev_with_signal
    - signal_cost
)

net_value_of_signal = (
    ev_with_signal_after_cost
    - ev_without_new_information
)

assert np.isclose(
    ev_with_signal, 39.5
)

assert np.isclose(evsi, 9.5)

assert np.isclose(
    ev_with_signal_after_cost,
    33.5,
)

assert np.isclose(
    net_value_of_signal,
    3.5,
)

assert 0 <= evsi <= evpi

print({
    "EVSI_before_cost": evsi,
    "EV_after_signal_cost": (
        ev_with_signal_after_cost
    ),
    "Net_gain_vs_no_signal": (
        net_value_of_signal
    ),
})
~~~

### 33.4. Signal không có giá trị nếu tập khả thi chỉ A/B

~~~python
net_budget_60 = net.loc[
    ["A", "B"]
]

positive_feasible = (
    net_budget_60.mul(
        posterior_positive,
        axis="columns",
    ).sum(axis=1)
)

negative_feasible = (
    net_budget_60.mul(
        posterior_negative,
        axis="columns",
    ).sum(axis=1)
)

ev_signal_budget = (
    prob_positive*positive_feasible.max()
    + prob_negative*negative_feasible.max()
)

evsi_budget = (
    ev_signal_budget
    - emv.loc[["A", "B"]].max()
)

assert (
    positive_feasible.idxmax()
    == "B"
)

assert (
    negative_feasible.idxmax()
    == "B"
)

assert np.isclose(
    ev_signal_budget, 30.0
)

assert np.isclose(
    evsi_budget, 0.0
)
~~~

Nếu nghiệp vụ có quy tắc risk cap, phải áp **cùng constraint cho mọi signal path**; không được “cho phép C trong nhánh +” chỉ vì conditional EMV tăng nếu C vẫn vi phạm loss cap.

## 34. Notebook: Monte Carlo để tái hiện phân phối giả định

Khi nhiều trạng thái liên tục/phụ thuộc phức tạp, Monte Carlo có thể giúp **lan truyền input uncertainty và ước lượng phân bố output**. Nhưng trong case chỉ có ba states, phép cộng xác suất ở mục6 đã cho kết quả **chính xác theo giả định**; Monte Carlo chủ yếu để minh họa.

~~~python
rng = np.random.default_rng(2026)

n_draws = 200_000

drawn_states = rng.choice(
    np.arange(len(STATES)),
    size=n_draws,
    replace=True,
    p=probs.loc[STATES].to_numpy(),
)

simulated_net = net.loc[
    ACTIONS, STATES
].to_numpy()[:, drawn_states]

assert simulated_net.shape == (
    len(ACTIONS), n_draws
)

simulated_means = (
    simulated_net.mean(axis=1)
)

simulated_p_loss = (
    simulated_net < 0
).mean(axis=1)

simulation_report = pd.DataFrame({
    "action": ACTIONS,
    "MC_mean": simulated_means,
    "theoretical_EMV": (
        emv.loc[ACTIONS].to_numpy()
    ),
    "MC_P_loss": simulated_p_loss,
    "theoretical_P_loss": (
        p_loss.loc[ACTIONS].to_numpy()
    ),
})

print(
    simulation_report.round(3)
    .to_string(index=False)
)
~~~

Mã đặt seed để có thể tái lập trong cùng môi trường, nhưng **không ghi trước exact simulated sample means** khi chưa chạy. Monte Carlo samples là **các kết quả giả lập từ phân phối đã giả định**, không phải 200.000 booking thật hoặc 200.000 thử nghiệm độc lập về tác động B/C.

### 34.1. Numerical simulation error khác model uncertainty

Khi \(n_{\mathrm{draws}}\) tăng, sai lệch trung bình mô phỏng với EMV lý thuyết thường giảm do **Monte Carlo numerical error**. Điều đó **không chứng minh** probabilities 0,25/0,50/0,25, costs hay uplift đúng. Mô phỏng hàng triệu draws từ phân phối sai vẫn có thể hội tụ cực chính xác tới **một câu trả lời sai về đời thực**.

### 34.2. Giữ phụ thuộc cùng state khi so hai phương án

~~~python
# Cả B và C chịu CÙNG drawn state ở mỗi draw.
index_b = ACTIONS.index("B")
index_c = ACTIONS.index("C")

simulated_C_minus_B = (
    simulated_net[index_c]
    - simulated_net[index_b]
)

theoretical_difference = (
    emv["C"]-emv["B"]
)

assert np.isclose(
    theoretical_difference, -5.0
)

print(
    "MC mean(C-B):",
    simulated_C_minus_B.mean()
)

print(
    "Expected C-B:", theoretical_difference
)
~~~

Nếu mô phỏng B và C **từ hai tập state draws không cùng kịch bản** rồi so per-draw differences như paired observations, bạn sẽ thay đổi mô hình covariance của hai phương án. Với decision comparison, phương án thường chịu cùng tình trạng thị trường theo counterfactual scenario; dùng **common random numbers** khi mục đích là so chính xác theo từng state, nhưng vẫn phải ghi rõ assumptions về phụ thuộc.

## 35. Notebook: stress test, discounted payoff và kiểm tối ưu có điều kiện

### 35.1. Thêm state gián đoạn đúng normalization

~~~python
stress_probability = 0.05

new_probs = pd.Series({
    "low": 0.95*0.25,
    "normal": 0.95*0.50,
    "high": 0.95*0.25,
    "disruption": 0.05,
})

disruption_payoff = pd.Series({
    "A": 0.0,
    "B": -80.0,
    "C": -250.0,
})

stress_payoff = net.copy()

stress_payoff["disruption"] = (
    disruption_payoff
)

assert np.isclose(
    new_probs.sum(), 1.0
)

assert stress_payoff.shape == (3, 4)

stress_emv = stress_payoff.mul(
    new_probs,
    axis="columns",
).sum(axis=1)

assert np.isclose(
    stress_emv["B"], 24.5
)

assert np.isclose(
    stress_emv["C"], 11.25
)

assert (
    stress_emv.idxmax()
    == "B"
)

assert stress_payoff.min(axis=1)["B"] == -80
assert stress_payoff.min(axis=1)["C"] == -250
~~~

**Đây là thay đổi mô hình**: thêm disruption mass 5% và tỷ lệ các states còn lại được giảm theo hệ số 0,95. Không giữ nguyên xác suất cũ và cộng disruption như một state mới, vì tổng sẽ thành 105%.

### 35.2. NPV dưới giả định chiết khấu 3%/quý

~~~python
quarterly_discount_rate = 0.03

npv_expected = (
    expected_gross
    / (1+quarterly_discount_rate)
    - fixed_cost
)

assert np.isclose(
    npv_expected["B"],
    70/1.03-40,
)

assert np.isclose(
    npv_expected["C"],
    125/1.03-100,
)

assert np.isclose(
    npv_expected["A"], 0.0
)

print(
    npv_expected.round(3).to_string()
)
~~~

Đây là một **timing mini-case**: cost trả ngay, gross value cuối quý. Không dùng NPV làm cơ sở tính EVPI của payoffs **chưa chiết khấu** nếu muốn đối chiếu thống nhất; cần chiết khấu từng outcome trước.

## 36. Kiểm tra trước khi đưa báo cáo vào cuộc họp quyết định

Một notebook đáng tin cần tự kiểm các bất biến:

~~~python
def check_decision_inputs(
    payoff_matrix, state_probs
):
    if not payoff_matrix.index.is_unique:
        raise ValueError(
            "Duplicate action IDs"
        )

    if not payoff_matrix.columns.is_unique:
        raise ValueError(
            "Duplicate state IDs"
        )

    if not payoff_matrix.columns.equals(
        state_probs.index
    ):
        raise ValueError(
            "Payoff/probability state mismatch"
        )

    if not np.isfinite(
        payoff_matrix.to_numpy(
            dtype=float
        )
    ).all():
        raise ValueError(
            "Payoffs have missing/inf"
        )

    p = state_probs.to_numpy(
        dtype=float
    )

    if not np.isfinite(p).all():
        raise ValueError(
            "Nonfinite probabilities"
        )

    if (p < 0).any():
        raise ValueError(
            "Negative state probability"
        )

    if not np.isclose(
        p.sum(), 1.0
    ):
        raise ValueError(
            "Probabilities do not sum to 1"
        )

    return True


assert check_decision_inputs(
    net, probs
)

assert check_decision_inputs(
    stress_payoff, new_probs
)

assert emv.idxmax() == "B"
assert np.isclose(evpi, 20.0)
assert np.isclose(evsi, 9.5)
assert evsi <= evpi
~~~

Hàm này **kiểm tính đầy đủ và alignment kỹ thuật**, **không xác nhận** probabilities, causal lift, cost figures, discount rate hoặc compliance. Một mô hình có thể qua 100% asserts nhưng các giả định đầu vào vẫn sai; vì vậy kiểm toán nguồn và owner assumptions là bắt buộc khi dùng thật.

### 36.1. Ranh giới giữa một notebook đúng và một quyết định đúng

- Notebook đúng: sums, alignments, formulas, unit tests, reproducibility.
- Input đủ chất lượng: probabilities được hiệu chuẩn, costs được thẩm định, uplift từ design có thể tin, external risks được xem.
- Quyết định đúng: objective/phương án feasible, risk appetite được phê duyệt, hành động có trách nhiệm, monitoring/rollback.
- Kết quả thực tế: vẫn có bất định; outcome xấu không tự chứng minh quyết định ban đầu thiếu lý trí nếu các bằng chứng và assumptions khi ra quyết định hợp lý.

**Đánh giá chất lượng quyết định theo quy trình và thông tin lúc quyết định**, không chỉ lấy realized outcome một lần làm phán xét.

## 37. Ma trận ra quyết định cần đi cùng nguồn và mức tin cậy

Các bảng trước có ba loại con số, không nên trình bày như cùng độ chắc chắn:

| Input | Trạng thái case | Bằng chứng phải có nếu dùng thật | Rủi ro khi sai |
|---|---|---|---|
| Probabilities low/normal/high | **Giả định 25/50/25%** | Historical forecast calibration, expert review | Sai thứ tự EMV/EVSI |
| Incremental bookings B/C | **Kịch bản được đặt sẵn** | Controlled experiment, causal model và CI | Gán sai tác động cho phương án |
| Contribution margin 0,5 triệu | **Giả định unit economics** | Finance model, variable cost ledger | Phóng đại gross value |
| Fixed cost B40/C100 | **Giả định** | Báo giá, engineering/ops budget, contingency | Đánh giá thiếu ngân sách |
| One-quarter horizon | **Quy ước** | Project schedule/cashflow timing | Sai NPV, bỏ cost delay |
| Kịch bản severe | **Stress giả định** | Incident data, risk workshop | Bỏ sót tail exposure |
| Signal accuracy 80/20 | **Likelihood hư cấu** | Backtest theo kỳ, leakage audit, reliability | EVSI ảo |
| Risk cap | **Chính sách giả định** | Approval của risk/finance/operations | Tối ưu hóa phương án không khả thi |
| Capacity constraints | **Chưa mô hình** | Partner SLA/fulfillment limits | Booking uplift không thể thực hiện |
| Causal external validity | **Chưa kiểm** | Rollout/pilot cohort và interference analysis | Lift pilot không đại diện |

Một kết quả tốt phải nêu **nguồn, owner, độ tin cậy, cập nhật cuối và phạm vi áp dụng** cho input chủ chốt. Cần phân biệt dữ kiện đo lường từ hệ thống, dự báo từ mô hình, đánh giá chuyên gia và số người viết tự đặt để học.

### 37.1. Khi không có dữ liệu xác suất

Không nên chuyển cảm nhận “cao” thành 0,25 chỉ vì muốn bảng đủ ba trạng thái. Có thể:

1. Bắt đầu với **range** và ngưỡng đảo quyết định.
2. Thu thập historical demand với định nghĩa low/normal/high trước.
3. Kiểm mùa vụ và cách chọn kỳ quan sát, không chỉ đếm tần suất thô.
4. Dùng forecast probabilistic có calibration/backtesting khi có đủ dữ liệu.
5. Ghi uncertainty/assumptions và đưa ra **conditional decision**, không giả p-value.
6. Xem EVSI của thông tin bổ sung **sau khi** có bằng chứng về chất lượng signal.
7. Khi rủi ro cao, thiết kế stress/outage scenarios riêng thay vì làm probabilities quá chắc chắn.

### 37.2. Kiểm tránh data leakage trong forecast nhu cầu

Nếu dùng số booking thực tế đã diễn ra để gắn “high demand” cho một quý, sau đó dùng chính thông tin quý đó làm tín hiệu tại thời điểm trước quý, bạn đã dùng **future information**. EVSI sẽ bị phóng đại vì xem khả năng biết tương lai như một năng lực thực tế. Backtest phải dùng **features available at decision time**, với lead time đủ để chọn B/C.

## 38. Lựa chọn B/C nhìn theo xác suất thắng không giống EMV

Trong cùng ba trạng thái:

| Trạng thái | Payoff B | Payoff C | C−B | Ai hơn? |
|---|---:|---:|---:|---|
| Low (25%) | −10 | −100 | **−90** | B |
| Normal (50%) | 30 | 30 | **0** | Hòa |
| High (25%) | 70 | 140 | **+70** | C |

Vậy:

- \(P(C>B)=\boxed{25\%}\).
- \(P(C=B)=\boxed{50\%}\).
- \(P(B>C)=\boxed{25\%}\).

Tuy tỷ lệ thắng/thua ngang nhau, **chênh lệch trung bình có dấu**:

\[
E[C-B]=0,25(-90)+0,50(0)+0,25(70)
=-22,5+17,5
=\boxed{-5\text{ triệu}}.
\]

Thắng 70 ở high **không bù** thua 90 ở low với xác suất đối xứng. **Đếm số kịch bản thắng không phải giá trị kỳ vọng**. Khi các kịch bản có xác suất khác nhau hoặc mức payoff khác nhau, điều này còn quan trọng hơn.

### 38.1. Một câu sai thường gặp

“C có upside140, lớn gấp đôi B70 nên nên chọn C” — sai vì bỏ qua **P(state)** và **chi phí100**. Một câu đúng hơn: “C đem lại upside140 khi high, nhưng worst loss100, expected net25 thấp hơn B30 dưới assumptions; việc có muốn chấp nhận rủi ro và nguồn lực để đổi lấy upside cần chính sách rõ.”

## 39. Quyết định dưới nhiều mục tiêu và guardrails

Phần lớn quyết định thực tế không chỉ tối đa hóa một khoản tiền.

| Trục đánh giá | Ví dụ metric hoặc điều kiện | Có nhất thiết quy đổi tiền không? |
|---|---|---|
| Expected value | EMV / NPV ròng | Có thể |
| Worst financial exposure | Worst loss, committed cash | Có |
| Khả năng thực hiện | Budget, staffing, partner capacity | Có thể là hard gate |
| Chất lượng dịch vụ | Late delivery, cancellation, refund time | Có thể là guardrail |
| Người dùng | Complaints, fairness, accessibility | Có thể là guardrail |
| Quy định/an toàn | Privacy, fraud prevention, compliance | **Hard gate nếu bắt buộc** |
| Reversibility | Rollback cost, contractual lock-in | Định tính hoặc lượng hóa |
| Strategic fit | Phù hợp mục tiêu quý/độ phụ thuộc hệ thống | Một phần định tính |
| Độ tin cậy evidence | Forecast calibration, experimental CI | Không nên ép vào trọng số tùy tiện |

### 39.1. Tránh cộng điểm arbitrary để “hợp thức hóa” kết quả

Một weighted score có thể hữu ích nếu tiêu chí có **trọng số được phê duyệt**, normalization rõ và sensitivity được công bố. Nhưng biến rủi ro an toàn bắt buộc thành điểm thấp rồi **bù** bằng ROI cao là sai với cơ chế hard constraints. Quy trình tốt:

1. Lọc phương án vi phạm bắt buộc.
2. So tài chính/rủi ro trong tập khả thi.
3. Xem sensitivity của trọng số và assumptions.
4. Ghi đánh đổi chưa đo được.
5. Có người chịu trách nhiệm quyết định cuối.

### 39.2. Pareto frontier thay vì một số điểm duy nhất

Một phương án \(x\) **dominate** \(y\) nếu không kém hơn ở mọi tiêu chí có lợi và tốt hơn ở ít nhất một tiêu chí, sau khi đã thống nhất hướng đo. B có EMV cao hơn và worst loss nhỏ hơn C, nhưng C có **upside cao hơn**, nên B không nhất thiết dominate C nếu upside là một tiêu chí được quan tâm. A có worst outcome tốt hơn B nhưng EMV thấp hơn, cũng tạo một đánh đổi.

**Đừng kết luận một phương án bị dominate** chỉ từ hai cột EMV và chi phí khi còn tiêu chí năng lực/công nghệ/chất lượng mà chưa xác định rõ.

## 40. Kiểm tác động của quy mô và capacity limits

Trong bảng, C tăng thêm **480 bookings ở high state**. Số này chỉ khả thi nếu:

- Có đủ người dùng/nhu cầu phù hợp.
- Có supply/partner capacity thực sự trống.
- Thời gian giao/chuẩn bị không tạo bottleneck mới.
- Chi phí phục vụ mỗi booking tăng thêm đã phản ánh trong margin.
- Năng lực hỗ trợ và xử lý refunds vẫn đáp ứng.
- Có thể triển khai tích hợp trước khi quý bắt đầu.
- Không cannibalize booking sẽ hoàn tất ở nhóm khác.
- Không vi phạm tiêu chuẩn chất lượng/an toàn.

Nếu capacity tối đa chỉ có **300 bookings tăng thêm**, C high không thể đạt480; phải thay gross ở high từ 240 thành **150 triệu** (300×0,5), net từ140 thành **50 triệu** nếu fixed cost100 giữ nguyên.

Trong **mini-case capacity mới**, EMV C thay thành:

\[
0,25(-100)+0,50(30)+0,25(50)
=-25+15+12,5=\boxed{2,5\text{ triệu}}.
\]

Đây là **một stress thay đổi giả định khác**, không được gộp với bảng base hay scenario disruption trừ khi thiết kế joint model rõ. Nó cho thấy **sai capacity assumption** có thể làm mất phần lớn upside C.

## 41. Decision memo minh họa có điều kiện

> **Quyết định:** Xét ba phương án hư cấu A (giữ nguyên), B (thông báo chủ động, fixed cost40 triệu) và C (mở rộng đối tác, fixed cost100 triệu) cho một quý. **Giả định:** các trạng thái nhu cầu low/normal/high có xác suất 25/50/25%; margin tăng thêm 0,5 triệu/booking; các booking uplift và chi phí là số dùng để lập kế hoạch, chưa xác minh causal lift. **Kết quả:** EMV A0, B+30, C+25 triệu; B tốt nhất theo max EMV. **Rủi ro:** B có worst loss10 và SD≈28,284 triệu, C có worst loss100 và SD85 triệu; hai phương án đều có P(loss)=25% dưới model. **Ràng buộc:** nếu budget chỉ 60 triệu hoặc worst loss cap 50 triệu, C không khả thi; nếu policy P(loss)≤20%, chỉ A đạt. **Độ nhạy:** C hơn B về EMV nếu \(70P(H)>90P(L)\); tại P(L)=25%, ngưỡng P(H)≈32,14%. **Giá trị thông tin:** EVPI không ràng buộc 20 triệu; tín hiệu hư cấu đạt EVSI9,5 triệu trước phí6 triệu, nhưng không còn EVSI nếu C không khả thi. **Đề xuất có điều kiện:** nếu constraints cho phép B và input đủ đáng tin, ưu tiên đánh giá B theo một pilot có đối chứng, xác minh contribution margin, booking uplift và chất lượng thông báo; không ký triển khai C chỉ dựa trên upside. **Guardrails:** theo dõi delivered notification, cancellation/refund/contact rate, partner service, cost overrun và các quy định an toàn. **Ngưỡng cập nhật:** xem lại khi probability high gần/vượt threshold, margin đổi, cost estimate vượt ngưỡng hoặc phát hiện tail risk. **Giới hạn:** mọi số đều hư cấu; memo không là ước lượng ngân sách hay hiệu quả thực tế.

Một memo ra quyết định đủ tốt có **đề xuất có điều kiện**, **lý do tài chính/rủi ro**, **input evidence** và **trigger** để quay lại quyết định khi assumptions đổi. Không kết luận “B chắc chắn tốt nhất” chỉ vì 30>25 ở một bảng.

### 41.1. Cấu trúc một trang dùng lại

1. **Decision needed:** những lựa chọn loại trừ nhau, hạn chót, owner.
2. **Objective and constraints:** điều tối ưu, ngân sách, risk/quality gate.
3. **Assumptions and evidence quality:** forecast, costs, margin, uplift, time.
4. **Payoff distribution:** EMV, worst, SD, loss likelihood, tail.
5. **Sensitivity and break-even:** các điều kiện đảo lựa chọn.
6. **Information value:** có cần pilot/dự báo thêm, giá tối đa bao nhiêu.
7. **Recommended next action:** bắt đầu, thí điểm, trì hoãn hay loại, có điều kiện.
8. **Monitoring/revision:** triggers, owner, ngày review.
9. **Uncertainties and limitations:** model, causal, data, externalities.
10. **Approval/decision log:** ai phê duyệt, ngày, lý do, điều kiện.

### 41.2. Phân biệt “recommend investigating B” với “approve rollout B”

Một nhà phân tích có thể đề nghị **thí điểm B có kiểm chứng** dựa trên EMV hư cấu mà không tuyên bố phê duyệt triển khai toàn diện. Đề nghị thí điểm phải có cost, ethics/guardrails, population, holdout, randomization, trigger rollback và khả năng quan sát outcome; nếu các điều đó chưa xác định, hãy gọi là **đề xuất thiết kế nghiên cứu**, không là commitment.

## 42. Cơ chế giám sát sau quyết định và điều kiện đảo chiều

Ngay cả một quyết định được lập tốt cũng cần **feedback loop**:

| Chỉ số giám sát | Mục đích | Điều kiện xem lại ví dụ |
|---|---|---|
| Actual cost to date vs plan | Phát hiện cost overrun | Vượt mức chi phí đã duyệt |
| Incremental confirmed bookings | So giả định uplift với thực nghiệm | Lift/CI thấp hơn ngưỡng break-even |
| Margin per additional booking | Kiểm unit economics | Margin thấp hơn ngưỡng quyết định |
| Demand state calibration | Kiểm giả định low/normal/high | Posterior đổi đủ để xếp hạng EMV |
| Quality/complaints/refunds | Guardrails | Vi phạm tiêu chuẩn tối thiểu |
| Partner capacity utilization | Kiểm feasibility C | Capacity không đạt projection |
| Payment/fraud/PII incidents | An toàn | Escalation ngay theo policy |
| Data completeness | Kiểm nguồn và độ trễ | Snapshot chưa mature |
| Implementation timeline | Quyết định có còn kịp kỳ? | Bỏ lỡ thời điểm tạo value |
| Rollback feasibility | Khả năng dừng/chuyển phương án | Hard constraint không còn đạt |

**Các trigger ở đây là ví dụ quy trình, không phải threshold nội bộ.** Với hành động tài chính hoặc tác động khách, các giới hạn cần được nhóm phụ trách có thẩm quyền phê duyệt.

### 42.1. Đừng “chọn lại” sau khi đã biết kết quả rồi gọi là dự báo chính xác

Một cơ chế monitoring hợp lệ có thể cập nhật kế hoạch khi biết thêm dữ liệu, nhưng khi đánh giá mô hình ban đầu phải giữ **timestamp dự báo, nguồn, cutoff, xác suất và quyết định đã đưa ra tại thời điểm đó**. Nếu nhìn outcomes xong sửa lại bảng xác suất, bạn sẽ gây **hindsight bias** và không đo được decision quality.

## 43. Những sai lầm phổ biến và cách kiểm

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| So gross benefit mà bỏ fixed cost | Chọn C vì gross125 > B70 | Dùng net payoff |
| Trừ fixed cost hai lần | EMV thấp giả | Audit variable vs fixed costs |
| Gọi GMV là contribution | Benefit phóng đại | Unit economics contract |
| Lấy booking count như tiền | Sai đơn vị | Margin/unit và unit annotations |
| Không có baseline A | Thiếu counterfactual incremental | Thêm phương án giữ nguyên |
| Định nghĩa A là revenue0 của công ty | Hiểu sai baseline | A incremental net0, không là tổng doanh thu |
| Dùng max-high payoff để ra quyết định | Bỏ qua probability/downside | EMV và risk distribution |
| Nhầm most-likely outcome với EMV | Chỉ xem normal state | Weighted outcomes |
| P(states) không cộng1 | Kết quả sai scale | Normalize/validate provenance |
| B/C có thứ tự state columns khác nhau | Xác suất nhân nhầm payoff | Align by state ID |
| Cho missing payoff=0 | Thay giả định không rõ bằng zero | Block và điều tra |
| Xem p=.25 là đã kiểm chứng | Quá tự tin | Calibration/sensitivity |
| Chỉ xem P(loss), bỏ độ lớn lỗ | B/C trông như nhau | Expected downside, worst, tail |
| Gọi expected downside là CVaR95 | Nhầm risk measure | Định nghĩa thước đo |
| Coi SD là khoản lỗ expected | Sai đơn vị/ý nghĩa | SD vs downside |
| Tối ưu cả phương án không đủ ngân sách | Đề xuất không khả thi | Hard constraints first |
| Dùng một điểm risk-adjusted không rõ λ | Khó kiểm toán | Approved utility/risk appetite |
| Minimax regret và min EOL bị xem như nhau | Khác worst vs expected regret | Ghi decision rule |
| Regret bị gọi là negative payoff | Sai baseline | Max-by-state minus payoff |
| Dùng EVPI khi C bị loại do budget | Định giá thông tin quá cao | Recompute feasible action set |
| Dùng EVSI lớn hơn EVPI | Model hoặc formula inconsistency | Check Bayes/feasible/actions |
| Quên phí tín hiệu | Net value quá cao | Trừ signal cost |
| Tín hiệu đến sau khi quyết định không đảo được | EVSI ảo | Chronology/implementation feasibility |
| Mua tín hiệu dù không đổi action | Tốn phí vô ích | Check conditional optimal action |
| Dùng accuracy forecast nhưng không biết calibration | Posterior không đáng tin | Backtest likelihood by state |
| Chọn C từ ngưỡng high mà bỏ risk cap | Vi phạm guardrail | Filter feasibility first |
| Thay high mà không giảm normal | Probabilities >1 | Enforce sum1 |
| Nhầm confidence interval của uplift với SD outcomes | Trộn uncertainties | Separate parameter vs state risk |
| Chạy 1 triệu Monte Carlo rồi gọi 1 triệu khách | Ngụy tạo n | Simulated draws are not observations |
| Dùng Monte Carlo trên distribution sai | Hội tụ tới sai model | Stress and input audit |
| Dùng discount 3% quý như 3% năm | NPV sai | Time convention |
| Chiết khấu B nhưng không chiết khấu C | So không đồng nhất | Same timing/discount rules |
| Suy causal lift từ after-before thuần | Confounding/selection bias | Experimental/quasi-experimental design |
| Đánh giá chỉ trên completed users | Post-treatment selection | ITT/eligibility definitions |
| Không tính capacity limit | Overstate incremental bookings | Cap demand/fulfillment |
| Bỏ severe tail vì p nhỏ | Worst outcome quá lạc quan | Stress scenario/risk governance |
| Kết luận dự án “đúng” từ một realized outcome | Outcome bias | Review decision process and evidence |
| Thay forecast sau sự kiện để được đúng | Hindsight bias | Timestamp/version/decision log |
| Vi phạm an toàn nhưng ROI cao | Governance failure | Hard gate, không bù điểm |
| Nói số hư cấu là KPI công ty | Sai nguồn | Label hypothetical explicitly |

## 44. Bài tập thực hành

### Đề bài

Dùng **bộ case chính A/B/C** của mục 3–36, trừ câu nào ghi **mini-case thay giả định**. Tất cả tiền dùng **triệu VND/quý**, số booking là booking hoàn tất **tăng thêm**, trừ khi đề nêu rõ thời điểm chiết khấu. Khi trả lời, ghi **giả định, mẫu số của xác suất, đơn vị tiền và tiêu chí chọn**; không biến dữ liệu giả định thành đo lường thực tế. Các stress, signal, discount và capacity mini-case **không được cộng dồn** nếu đề không yêu cầu mô hình joint.

1. Phân biệt decision alternatives, states of nature, payoff, probabilities và decision rule.
2. Tại sao phải có phương án A giữ nguyên?
3. Trong case, A=0 có nghĩa công ty không tạo doanh thu không? Giải thích.
4. Kỳ quyết định và đơn vị tiền dùng trong case là gì?
5. Ba trạng thái nhu cầu có xác suất nào và tổng bằng bao nhiêu?
6. Vì sao xác suất 25/50/25 không phải một dự báo đã được hiệu chuẩn?
7. Ba phương án A/B/C có chi phí cố định bao nhiêu?
8. Chi phí cố định B gồm những thành phần hư cấu nào?
9. Chi phí cố định C gồm những thành phần hư cấu nào?
10. Margin đóng góp mỗi booking tăng thêm là bao nhiêu?
11. Dãy số booking tăng thêm ở B theo low/normal/high?
12. Dãy số booking tăng thêm ở C theo low/normal/high?
13. Tính gross contribution B cho từng trạng thái.
14. Tính gross contribution C cho từng trạng thái.
15. Viết ma trận net payoff A/B/C × low/normal/high.
16. Công thức EMV của một phương án theo scenario probabilities là gì?
17. Tính bằng tay EMV của A.
18. Tính bằng tay EMV của B.
19. Tính bằng tay EMV của C.
20. Theo max EMV không ràng buộc, chọn phương án nào và vì sao?
21. Tại state normal, vì sao xem most-likely state chưa phân biệt được B/C?
22. Tính expected incremental bookings B và C.
23. Tính expected gross contribution B và C.
24. Tính expected ROI một quý B và C theo fixed cost; A có ROI cùng công thức không?
25. Tính số booking tăng thêm hòa vốn của B/C với margin0,5.
26. **Mini-case margin0,4:** tính lại break-even bookings của B/C.
27. Xác suất lỗ của B và C là bao nhiêu? Vì sao vẫn phải xem độ lớn lỗ?
28. Worst/best net payoff của A, B, C là bao nhiêu?
29. Tính expected downside \(E[\max(0,-N)]\) của B và C.
30. Tính variance và SD của B.
31. Tính variance và SD của C.
32. Vì sao SD không đủ để đo tail downside?
33. Với 25% lower-tail mean, B và C có outcome gì? Đó có phải CVaR95 mặc định không?
34. Định nghĩa loss \(L=-N\); VaR95 của B và C là bao nhiêu theo phân vị loss đã nêu?
35. Nếu ngân sách chỉ 60 triệu, phương án nào không khả thi?
36. Nếu worst loss được phép tối đa 50 triệu, phương án nào vượt cap?
37. Nếu P(loss)≤20% là hard constraint, lựa chọn nào còn hợp lệ?
38. Maximin chọn A/B/C theo bảng base? Vì sao khác max EMV?
39. Regret của B khi nhu cầu high là bao nhiêu dù B có lời?
40. Lập ma trận regret cho A/B/C × states.
41. Tính expected regret/EOL của A, B, C.
42. Tính maximum regret của A, B, C và chọn theo minimax regret.
43. Tính expected value nếu biết hoàn hảo state trước quyết định.
44. Tính EVPI khi A/B/C đều khả thi.
45. Chứng minh bằng số EVPI bằng EOL nhỏ nhất.
46. Nếu ngân sách60 loại C, tính EVPI mới trong tập A/B.
47. **Mini-case signal:** P(+|low), P(+|normal), P(+|high) là bao nhiêu?
48. Tính joint P(state,+), P(state,−) và P(+), P(−).
49. Tính posterior low/normal/high khi tín hiệu dương.
50. Tính posterior low/normal/high khi tín hiệu âm.
51. Tính conditional EMV B/C khi tín hiệu dương, chọn action nào?
52. Tính conditional EMV B/C khi tín hiệu âm, chọn action nào?
53. Tính expected payoff khi dùng tín hiệu nhưng chưa trừ phí.
54. Tính EVSI, và kiểm so EVPI của cùng tập A/B/C.
55. Tín hiệu tốn 6 triệu: expected payoff sau phí và net gain so không mua tín hiệu?
56. Nếu ngân sách60 loại C, tín hiệu còn EVSI bao nhiêu, vì sao?
57. Viết biểu thức EMV B và EMV C theo \(\ell=P(L),h=P(H)\).
58. Suy ngưỡng xác suất high để C vượt B theo max EMV.
59. Giữ low25%, high35%, normal40%: tính EMV B/C.
60. Ngưỡng fixed cost C để hòa EMV B là bao nhiêu khi cost B40 và gross không đổi?
61. Tính ngưỡng contribution margin để C vượt B, khi fixed costs giữ nguyên.
62. **Mini-case margin0,4:** EMV B/C lần lượt bao nhiêu?
63. Với \(\ell\in[0,15;0,35]\), \(h\in[0,15;0,35]\), tính worst EMV B/C và chọn robust maximin theo ambiguity set.
64. **Mini-case severe5%:** xác suất mới của low/normal/high/severe là gì?
65. Trong severe scenario, EMV B/C là bao nhiêu và worst loss mới thế nào?
66. **Mini-case discount:** cost trả đầu quý, gross cuối quý, discount3%/quý; tính NPV B/C.
67. **Mini-case capacity:** nếu C high chỉ phục vụ thêm300 booking, C high net và EMV mới là bao nhiêu?
68. Vì sao Monte Carlo 200.000 draws không tương đương 200.000 booking thật và không chứng minh input probabilities đúng?
69. Cần dữ liệu/thiết kế nào để biến số booking uplift B/C từ giả định thành causal estimate?
70. Viết memo 8–12 câu có quyết định, EMV, worst loss, budget/risk constraints, EVPI/EVSI, ngưỡng đảo quyết định, giới hạn và bước xác minh.

## 45. Gợi ý tự đối chiếu và đáp án

Các đáp án chỉ cho **ma trận quyết định hư cấu của bài**; không phải chứng cứ về thị trường, phương án sản phẩm thật hoặc chi phí nội bộ. **Mini-case** thay margin, probabilities, constraint, tín hiệu, severe, discount hoặc capacity được tính **riêng** theo đúng hướng dẫn đề.

1. **Alternatives**: A/B/C được lựa chọn; **states**: low/normal/high chưa biết trước; **payoff**: net triệu VND trong từng kết hợp; **probabilities**: prior theo state; **decision rule**: max EMV, constraint, utility hay regret.
2. A đặt **baseline/counterfactual incremental** và là một hành động khả thi nếu không đầu tư. Không có A, analyst dễ đánh giá mọi dự án chỉ vì lợi ích gộp dương.
3. **Không.** A=0 nghĩa net benefit **tăng thêm so với quy trình hiện trạng** là0; doanh thu/lợi nhuận tổng của công ty vẫn có thể dương hoặc âm.
4. **Một quý**; tiền trong bảng là **triệu VND**. Booking counts là số lượng tăng thêm và cần margin chuyển sang tiền.
5. **Low=0,25; normal=0,50; high=0,25**, tổng **1,00**.
6. Chúng được **đặt sẵn** cho bài học, chưa có historical estimation/backtest/calibration hoặc CI; phải sensitivity và báo assumptions.
7. A **0**, B **40**, C **100 triệu** fixed cost.
8. B: **25 triển khai +10 hạ tầng thông báo +5 đào tạo =40 triệu**.
9. C: **45 tích hợp +35 kích hoạt đối tác +20 vận hành đầu kỳ =100 triệu**.
10. **0,5 triệu VND/booking hoàn tất tăng thêm**, là contribution margin giả định, không phải GMV.
11. B: **60, 140, 220** booking theo low/normal/high.
12. C: **0, 260, 480** booking theo low/normal/high.
13. B gross = bookings×0,5 = **30, 70, 110 triệu**.
14. C gross = bookings×0,5 = **0, 130, 240 triệu**.
15. A \((0,0,0)\), B \((-10,30,70)\), C \((-100,30,140)\), tất cả **triệu VND ròng tăng thêm**.
16. \(EMV(a)=\sum_sP(s)N_{a,s}\), probabilities không âm cộng1 và payoffs cùng timing/đơn vị.
17. \(EMV(A)=0\).
18. \(EMV(B)=0,25(-10)+0,50(30)+0,25(70)=-2,5+15+17,5=\boxed{30\text{ triệu}}\).
19. \(EMV(C)=0,25(-100)+0,50(30)+0,25(140)=-25+15+35=\boxed{25\text{ triệu}}\).
20. **B** do EMV30 > C25 > A0, **nếu** A/B/C đều khả thi và max EMV là rule đã chọn.
21. Ở normal state, B và C **cùng net +30**; chỉ nhìn most likely scenario không thấy chênh ở low/high và risk severity.
22. Expected bookings B \(0,25(60)+0,50(140)+0,25(220)=\boxed{140}\); C \(0+130+120=\boxed{250}\).
23. B expected gross **70 triệu**, C **125 triệu** (expected bookings×margin0,5).
24. B \(30/40=\boxed{75\%}\); C \(25/100=\boxed{25\%}\) theo định nghĩa bài, **một quý**, không tính ROI A vì cost0.
25. B \(40/0,5=\boxed{80}\) booking; C \(100/0,5=\boxed{200}\) booking.
26. Margin0,4: B \(40/0,4=\boxed{100}\); C \(100/0,4=\boxed{250}\) booking.
27. B/C đều \(P(N<0)=\boxed{25\%}\), nhưng B worst−10 còn C worst−100, expected downside khác 10 lần.
28. A worst=best **0**; B worst**−10**, best**+70**; C worst**−100**, best**+140** triệu.
29. \(E[\max(0,-N_B)]=0,25(10)=\boxed{2,5}\); C \(0,25(100)=\boxed{25}\) triệu.
30. B mean30; \(Var=0,25(-40)^2+0,5(0)^2+0,25(40)^2=\boxed{800}\text{ triệu}^2\). \(SD=\sqrt{800}\approx\boxed{28,284}\) triệu.
31. C mean25; \(Var=0,25(-125)^2+0,5(5)^2+0,25(115)^2=3906,25+12,5+3306,25=\boxed{7225}\text{ triệu}^2\). \(SD=\boxed{85}\) triệu.
32. SD phạt cả biến động upside/downside và không thể hiện riêng cash shortage/khả năng vi phạm ngưỡng. Cần P(loss), worst, expected downside, VaR/tail, constraints.
33. Worst25% payoff B**−10**, C**−100** triệu vì low mass đúng25%. **Không** tự gọi là CVaR95; định nghĩa tail percent, payoff/loss và ties rõ.
34. Theo \(L=-N\) và left-quantile VaR95, B **10 triệu**, C **100 triệu**.
35. Với budget60, **C cost100** không khả thi; A0 và B40 khả thi.
36. Worst loss cap50: **C lỗ100** vượt cap; B10 và A0 đạt.
37. Nếu P(loss)≤20%, **chỉ A** đạt; B/C mỗi 25%.
38. **Maximin chọn A** vì worst A0 > B−10 > C−100; khác max EMV vì maximin ưu tiên worst state, không expected outcome.
39. Regret B tại high: best payoff C140−B70=\(\boxed{70}\) triệu, dù B vẫn lãi70.
40. Regret A \((0,30,140)\), B \((10,0,70)\), C \((100,0,0)\).
41. EOL A \(0+15+35=\boxed{50}\), B \(2,5+0+17,5=\boxed{20}\), C \(25+0+0=\boxed{25}\) triệu.
42. Maximum regret A**140**, B**70**, C**100**; **minimax regret chọn B** (70 nhỏ nhất).
43. Nếu state biết trước: chọn A ở low0, B/C ở normal30, C ở high140 ⇒ \(0,25(0)+0,5(30)+0,25(140)=\boxed{50}\) triệu.
44. \(EVPI=50-\max(0,30,25)=\boxed{20}\) triệu, trước chi phí thông tin.
45. EOL nhỏ nhất của B là **20**, bằng EVPI20 theo đẳng thức \(E[\max N]-\max E[N]\).
46. Khi chỉ A/B khả thi: best-by-state (0,30,70), expected perfect= \(0+15+17,5=\boxed{32,5}\). Max EMV vẫn30 ⇒ \(EVPI=\boxed{2,5}\).
47. Signal+ likelihoods: low**0,20**, normal**0,20**, high**0,80**; signal− tương ứng **0,80;0,80;0,20**.
48. Joint+ \( (0,05,\;0,10,\;0,20)\) tổng**0,35**; joint− \((0,20,\;0,40,\;0,05)\) tổng**0,65**. Cộng hai joint vectors trả prior (0,25;0,50;0,25).
49. Posterior signal+ \( (0,05/0,35;\;0,10/0,35;\;0,20/0,35)\approx\boxed{(14,286\%;28,571\%;57,143\%)}\).
50. Posterior signal− \( (0,20/0,65;\;0,40/0,65;\;0,05/0,65)\approx\boxed{(30,769\%;61,538\%;7,692\%)}\).
51. Tín hiệu+: B \(16,5/0,35\approx\boxed{47,143}\), C \(26/0,35\approx\boxed{74,286}\) triệu; A0; **chọn C** khi không constraint.
52. Tín hiệu−: B \(13,5/0,65\approx\boxed{20,769}\), C \(−1/0,65\approx\boxed{−1,538}\) triệu; A0; **chọn B**.
53. \(0,35(26/0,35)+0,65(13,5/0,65)=26+13,5=\boxed{39,5}\) triệu.
54. \(EVSI=39,5-30=\boxed{9,5}\) triệu, thỏa \(0\le9,5\le EVPI20\).
55. Sau phí6: \(39,5-6=\boxed{33,5}\) triệu expected payoff; so B không mua tín hiệu30, **net gain3,5** triệu.
56. Nếu C bị loại, tín hiệu+ hoặc − đều chọn B (conditional EMV B dương), nên EVSI **0**. Mua tín hiệu giá6 làm expected net từ30 giảm còn24.
57. \(EMV(B)=\boxed{30-40\ell+40h}\), \(EMV(C)=\boxed{30-130\ell+110h}\); normal \(1-\ell-h\).
58. C>B iff \(−90\ell+70h>0\), tức \(\boxed{h>(9/7)\ell}\). Với low25%, high threshold \(9/28\approx32,143\%\).
59. Low25%, high35%, normal40%: B \(30-10+14=\boxed{34}\); C \(30-32,5+38,5=\boxed{36}\) triệu; C hơn **2 triệu theo EMV**, chưa xét constraints.
60. Giữ expected gross C125, EMV B30: \(125-F_C=30\Rightarrow\boxed{F_C=95}\) triệu.
61. C hơn B iff \((250-140)m>(100-40)\), nên \(m>\boxed{60/110\approx0,545455}\) triệu/booking.
62. Margin0,4: B \(140(0,4)-40=\boxed{16}\); C \(250(0,4)-100=\boxed{0}\) triệu.
63. Worst \(\ell=0,35,h=0,15\): B \(30-14+6=\boxed{22}\); C \(30-45,5+16,5=\boxed{1}\) triệu; A0. Robust maximin over listed probabilities chọn **B**.
64. New probability low**0,2375**, normal**0,4750**, high**0,2375**, disruption**0,05**; tổng1.
65. B \(0,95(30)+0,05(-80)=\boxed{24,5}\); C \(0,95(25)+0,05(-250)=\boxed{11,25}\) triệu. Worst B**−80**, C**−250**; dưới cap loss50, B không còn đạt.
66. NPV B \(−40+70/1,03\approx\boxed{27,961}\); C \(−100+125/1,03\approx\boxed{21,359}\) triệu, chiết khấu gross cuối quý ở rate3%/quý.
67. C high gross \(300(0,5)=150\), net \(150-100=\boxed{50}\) triệu; \(EMV_C=0,25(-100)+0,50(30)+0,25(50)=\boxed{2,5}\) triệu.
68. Monte Carlo draws từ phân phối hư cấu, **không tạo người dùng/giao dịch quan sát mới**; hội tụ đến số của phân phối đầu vào bất kể probabilities có đúng đời thực hay không.
69. Cần eligibility, assignment unit, control/counterfactual, horizon, margin và variable costs; randomized A/B nếu khả thi, hoặc quasi-experiment có assumptions; ITT, variance/CI, guardrails, seasonality/capacity, external validity và drift.
70. Ví dụ memo: “Trong một quý **hư cấu**, chúng tôi so ba lựa chọn A giữ nguyên, B thông báo chủ động fixed cost40 và C mở rộng đối tác cost100 triệu. Ba trạng thái nhu cầu low/normal/high có xác suất giả định 25/50/25%, margin 0,5 triệu trên booking hoàn tất tăng thêm. Payoff ròng A=(0,0,0), B=(−10,30,70), C=(−100,30,140), đều tính bằng triệu. EMV A0, B30, C25, nên **B đứng đầu theo max EMV** nếu mọi phương án khả thi. Tuy nhiên worst loss B10 và C100; nếu ngân sách chỉ60 hoặc cap lỗ50, C không khả thi. Nếu giới hạn P(loss)20%, cả B/C đều không đạt, nên chỉ A còn. Với đầy đủ A/B/C, EVPI20; một tín hiệu giả định có EVSI9,5 trước phí6 và net gain3,5, nhưng nếu C bị loại thì EVSI của tín hiệu này bằng0. Khi low probability giữ25%, C vượt B về EMV nếu high probability trên32,14%, cho thấy thứ tự nhạy với dự báo. Đây chỉ là mô hình giả định, chưa có evidence về causal booking uplift, chi phí thật, capacity hay quality. Trước khi trình duyệt rollout, nên thí điểm có đối chứng, xác minh unit economics, ràng buộc rủi ro và thiết lập monitoring/rollback.”

## 46. Checklist đánh giá phương án trước khi chốt quyết định

### 46.1. Câu hỏi và ma trận

- [ ] Đã nêu quyết định, người có quyền phê duyệt và horizon.
- [ ] Có phương án giữ nguyên hoặc baseline tương đương khi hợp lý.
- [ ] Các phương án có phạm vi/cost/timing rõ, không mô tả mơ hồ.
- [ ] Trạng thái bất định được định nghĩa và phân biệt khỏi hành động.
- [ ] Đã kiểm các trạng thái loại trừ nhau và đủ bao phủ các rủi ro quan trọng.
- [ ] Xác suất không âm, finite, tổng1 và có provenance.
- [ ] Payoff các phương án dùng cùng trạng thái/cùng population.
- [ ] Đơn vị tiền, booking, contribution và thời gian nhất quán.
- [ ] Không nhầm GMV, revenue, contribution và cashflow.
- [ ] Fixed costs/variable costs được trừ đúng một lần.
- [ ] Missing payoff được xử lý như missing, không điền 0 tùy tiện.
- [ ] Baseline incremental không bị gọi là total company profit.

### 46.2. Tính toán expected value và rủi ro

- [ ] EMV được tính từ **net payoff** và xác suất tương ứng.
- [ ] Kỳ vọng nằm trong min/max payoff theo phân phối hợp lệ.
- [ ] Có worst/best, P(loss), SD, downside và định nghĩa rủi ro.
- [ ] Variance có đơn vị tiền bình phương, SD có đơn vị tiền.
- [ ] Đã phân biệt expected downside0 với CVaR/tail quan tâm.
- [ ] VaR/CVaR được ghi quantile convention, confidence level và loss/payoff.
- [ ] ROI có đúng thời kỳ và denominator; cost0 không chia ROI.
- [ ] Break-even unit count tính từ contribution margin thật phù hợp.
- [ ] Có thông tin capacity, cost overruns và externalities nếu liên quan.
- [ ] Đã xét tail/stress states ngoài ba trạng thái cơ sở.
- [ ] Không dùng xác suất lỗ làm thước đo duy nhất cho rủi ro.

### 46.3. Feasibility và nguyên tắc lựa chọn

- [ ] Budget, cash availability, safety, legal, privacy, quality gate đã xác định.
- [ ] Phương án không khả thi bị loại **trước khi** tối ưu hóa.
- [ ] Risk appetite/cap có owner và thông số được phê duyệt.
- [ ] Decision rule max EMV/maximin/minimax regret/utility được viết tường minh.
- [ ] Regret tính so với **best feasible payoff** theo state.
- [ ] Min EOL và minimax regret không bị nhầm là cùng công thức.
- [ ] Nếu dùng risk-adjusted score, λ/weights có cơ sở và sensitivity.
- [ ] Không dùng utility/ROI để bù một hard safety constraint.
- [ ] Đã ghi tradeoffs EMV vs tail risk vs capacity vs timing.
- [ ] Đã phân biệt “chọn phương án” và “đề nghị pilot để xác minh”.

### 46.4. Information value và sensitivity

- [ ] EVPI dùng cùng payoff states và tập phương án khả thi.
- [ ] EVPI được đối chiếu với min EOL như sanity check.
- [ ] Tín hiệu có likelihoods được định nghĩa theo state và được kiểm.
- [ ] Posterior Bayes có mẫu số và mỗi cột cộng1.
- [ ] Tín hiệu đến trước quyết định/chi phí mà nó thay đổi.
- [ ] EVSI được tính trước phí, rồi mới trừ signal cost.
- [ ] Có kiểm \(0\le EVSI\le EVPI\) cùng bài toán.
- [ ] Nếu signal không đổi action tối ưu, không tự mua vì “accuracy cao”.
- [ ] Sensitivity grid bảo đảm probabilities không âm, tổng1.
- [ ] Có ngưỡng đảo quyết định theo high/low, cost, margin.
- [ ] Có stress tests với probabilities được chuẩn hóa lại.
- [ ] Kết quả discount/NPV được so cùng thời điểm và rate.
- [ ] Không double-count risk qua discount premium và loss allowance.
- [ ] Có xem EVSI/EVPI thay đổi khi feasibility/constraints đổi.

### 46.5. Evidence, kiểm chứng và triển khai

- [ ] Giá trị bookings uplift không bị trình bày là causal khi chưa có design.
- [ ] Có forecast calibration/backtest, uncertainty và thời điểm dữ liệu.
- [ ] Có cost estimate/finance sign-off, variable cost và margin contract.
- [ ] Có assessment of supply/partner capacity và implementation time.
- [ ] Có holdout/control hoặc quasi-experiment phù hợp nếu cần causal lift.
- [ ] Có tránh post-treatment selection, leakage, contamination/interference.
- [ ] Nếu dùng Monte Carlo, draws không bị coi là sample khách hàng thật.
- [ ] Có phân biệt state variability, parameter uncertainty và simulation error.
- [ ] Có owners của input assumptions, phê duyệt và version.
- [ ] Có monitoring triggers, quality guardrails và rollback plan.
- [ ] Có review privacy, fairness, security và rủi ro ngoài tiền.
- [ ] Có ngày cập nhật mô hình khi probabilities, cost hoặc margin đổi.
- [ ] Memo ghi facts, assumptions, calculations, conclusion có điều kiện và limitations.
- [ ] Mọi số trong case được ghi **hư cấu**, không là ngân sách/phương án thật.

## 47. Tổng kết

Để **đánh giá phương án theo giá trị kỳ vọng, chi phí và rủi ro**, cần bắt đầu bằng **quyết định có thể thực hiện**, so trên một baseline chung, xác định states/probabilities, lập net payoffs với đúng contribution margin và fixed costs, sau đó mới chọn decision rule. Nếu chỉ nhìn kịch bản cao nhất hoặc most-likely state, nhóm có thể bỏ qua downside, chi phí cố định và giới hạn triển khai.

Trong case một quý hư cấu, **A** có net payoff \((0,0,0)\), **B** \((-10,30,70)\), **C** \((-100,30,140)\) triệu với xác suất trạng thái **(0,25;0,50;0,25)**. EMV tương ứng **0, 30, 25 triệu**. Vì vậy B đứng đầu **theo max EMV**, dù C có high-state upside **140 triệu**. Nhưng hai phương án cùng P(loss)=25% trong model, trong khi worst loss C **100 triệu**, gấp mười lần B **10 triệu**. Ngân sách, quality và risk constraints có thể loại một phương án **trước khi** so EMV.

Regret cho thấy **min EOL=20 triệu**, bằng **EVPI=20 triệu** khi mọi phương án khả thi. Tín hiệu dự báo hư cấu có **EVSI=9,5 triệu** trước phí và net gain **3,5 triệu** nếu phí6 triệu, **nhưng EVSI=0** nếu ngân sách chỉ cho phép A/B và tín hiệu không đổi lựa chọn. Ngưỡng xác suất \(70P(H)>90P(L)\) và ngưỡng contribution margin khoảng **0,5455 triệu/booking** cho thấy thứ tự B/C có thể đảo khi assumptions thay đổi. Monte Carlo chỉ giúp tính từ **phân phối giả định**; nó không chứng minh các giả định đúng.

**Ghi nhớ cuối bài:** một khuyến nghị đáng tin phải có **payoff ròng, xác suất có nguồn, chi phí không trùng, risk/feasibility gates, độ nhạy, giá trị thông tin, bằng chứng causal khi cần và kế hoạch theo dõi**. Kết quả EMV là công cụ hỗ trợ, không phải lời hứa về kết quả trong một quý và không thay quyền phê duyệt. Hãy chọn rõ **điều kiện nào khiến quyết định đúng — và điều kiện nào buộc phải xem lại**.
