# Thiết kế A/B test với cỡ mẫu, guardrail và kế hoạch phân tích

## Mục tiêu học tập và sản phẩm của dự án

Một nhóm sản phẩm đề xuất thay đổi giao diện để tăng tỷ lệ người dùng hoàn tất bước đặt dịch vụ. Nếu chỉ so tỷ lệ hoàn tất trước và sau khi thay đổi, kết quả có thể bị nhiễu bởi ngày trong tuần, lưu lượng quảng cáo, mùa vụ hoặc thay đổi thành phần người dùng. Một **A/B test được thiết kế tốt** giúp ước lượng tác động nhân quả của thay đổi trong nhóm người dùng đủ điều kiện, đồng thời phát hiện rủi ro không mong muốn.

Trong chương **Dự án thực hành**, bài này hướng dẫn một dự án trọn vẹn: **thiết kế A/B test với cỡ mẫu, guardrail và kế hoạch phân tích**. Đây là ứng dụng của **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm và đề xuất khuyến nghị có căn cứ.

Sau bài học, người học có thể:

1. Chuyển một yêu cầu “tăng chuyển đổi” thành hypothesis, estimand và decision rule có thể kiểm tra.
2. Xác định population, unit ngẫu nhiên hóa, assignment, exposure, treatment và control.
3. Định nghĩa primary metric, mẫu số, cửa sổ đo và các metric phụ.
4. Chọn baseline, minimum detectable effect (MDE), alpha, power và ước lượng cỡ mẫu trước khi chạy.
5. Thiết lập guardrail với ngưỡng tổn hại chấp nhận được, cách kiểm định và kế hoạch phản ứng.
6. Viết analysis plan trước khi nhìn outcome; phòng tránh peeking, p-hacking và multiple testing.
7. Kiểm sample ratio mismatch (SRM), tracking, chất lượng dữ liệu và cân bằng phân bổ.
8. Phân tích ví dụ kết quả bằng SQL, Python và R; báo effect size, uncertainty, guardrail và chi phí.
9. Soạn decision memo có điều kiện thay vì tuyên bố “p nhỏ nên rollout”.
10. Bàn giao các artifact để người khác kiểm tra hoặc tái lập.

**Phạm vi:** Đây là bài Knowledge có bộ dữ liệu tổng hợp và mã giả lập tự chứa. Không có dữ liệu hay kết quả thật của bất kỳ công ty nào; tất cả số liệu là giả định minh họa. Các đoạn code nhằm giúp người học thực hành sau này, **không phải kết quả đã được chạy và xác minh trong quá trình biên soạn bài**.

## 1. Tình huống kinh doanh và câu hỏi quyết định

### 1.1. Bối cảnh giả định

Một nền tảng số có quy trình: người dùng xem sản phẩm → xem chi tiết → điền thông tin → xác nhận một yêu cầu dịch vụ. Nhóm thiết kế đề xuất rút gọn màn hình xác nhận. Sản phẩm hiện tại là **A (control)**, giao diện mới là **B (treatment)**.

Người phụ trách cần trả lời:

> Có nên đưa giao diện B vào sử dụng rộng hơn vì nó tăng tỷ lệ xác nhận yêu cầu, **mà không làm tỷ lệ lỗi thanh toán hoặc trải nghiệm người dùng xấu đi vượt mức chấp nhận được**?

Các câu hỏi cụ thể:

- B có làm tăng tỷ lệ xác nhận trong vòng bảy ngày kể từ lúc được phân vào thử nghiệm không?
- Mức tăng tối thiểu có ý nghĩa kinh doanh là bao nhiêu?
- Cần bao nhiêu người dùng để phát hiện mức tăng đó với power đủ lớn?
- Có dấu hiệu tăng lỗi thanh toán, liên hệ hỗ trợ hoặc độ trễ không?
- Khi nào đủ dữ liệu để kết luận và ai phê duyệt?

Một thử nghiệm có thể có kết quả primary metric dương nhưng **chưa đủ điều kiện rollout** nếu guardrail còn bất định hoặc xấu đi.

### 1.2. Thông số giả định được dùng xuyên suốt

| Thành phần | Giá trị minh họa | Vai trò |
|---|---|---|
| Control | Giao diện A hiện hành | Đối chứng |
| Treatment | Giao diện B rút gọn | Thay đổi cần đánh giá |
| Randomization unit | Người dùng đủ điều kiện, duy nhất theo account | Tránh một người rơi vào hai nhánh |
| Assignment ratio | 50:50 | Tối ưu cân bằng khi chi phí tương đương |
| Primary outcome | Có xác nhận yêu cầu ít nhất một lần trong 7 ngày sau assignment | Binary per-user |
| Baseline control conversion | **10%** | Giả định để tính cỡ mẫu |
| MDE | **+2 điểm phần trăm** (từ 10% lên 12%) | Mức muốn đủ power để phát hiện |
| Relative MDE | **+20%** so với baseline | \(2/10=20\%\) |
| Alpha | **0,05**, kiểm định hai phía | Quy tắc kiểm định chính |
| Target power | **80%** ở mức hiệu ứng MDE | Quy hoạch sample size |
| Primary-powered minimum | Khoảng **3.840 người/nhánh**, làm tròn **4.000** | Chỉ cho primary metric; chưa đủ kết luận guardrail |
| Final target assignment | **10.000 người/nhánh**, tổng **20.000** | Chọn theo yêu cầu power của guardrail |
| Outcome window | 7 ngày cố định cho mỗi người | Quan sát đầy đủ trước khi chốt |
| Guardrail chính | Có ít nhất một lỗi thanh toán trong 7 ngày, trên mỗi người assigned | Đo rủi ro per-user bằng ITT |
| Guardrail baseline giả định | **2%** ở control | Dùng để tính sample guardrail |
| Guardrail tolerance | Treatment không được làm tăng tỷ lệ lỗi quá **+0,5 điểm phần trăm** | Margin kinh doanh định trước |

**Quan trọng:** Baseline, MDE, guardrail margin, chi phí và thời hạn cần được chủ sở hữu sản phẩm, kỹ thuật và rủi ro chấp thuận trước thử nghiệm. Các con số trên được đặt để thực hành phép tính; không phải khuyến nghị mặc định cho mọi sản phẩm.

### 1.3. Không gộp các đại lượng khác nhau

- **Assignment:** hệ thống gán người dùng vào A hoặc B.
- **Exposure:** người dùng thực sự nhìn thấy giao diện; có thể xảy ra sau assignment.
- **Primary outcome:** có xác nhận trong cửa sổ đo hay không.
- **Payment failure:** trong ví dụ là *người được phân bổ có gặp ít nhất một lỗi thanh toán trong 7 ngày hay không*, không phải tỷ lệ lỗi trên lượt thanh toán.
- **Conversion rate:** số người đạt primary outcome / tổng số người được assigned đủ điều kiện theo quy tắc đã định.

Nếu chỉ phân tích người thật sự thấy giao diện, ta có thể loại những người không vào funnel và tạo selection bias sau randomization. Chọn denominator và estimand trước khi chạy.

## 2. Chuyển câu hỏi thành causal estimand và giả thuyết

### 2.1. Potential outcomes và ITT

Ký hiệu \(Y_i(1)\) là outcome bảy ngày của người dùng \(i\) nếu được assigned B, và \(Y_i(0)\) nếu được assigned A. Chỉ quan sát được một outcome thực tế cho mỗi người; assignment ngẫu nhiên giúp so sánh trung bình hai nhóm để ước lượng tác động.

Estimand chính:

\[
\Delta_{\mathrm{ITT}}
=E[Y_i(1)-Y_i(0)\mid i\text{ thuộc population đủ điều kiện}].
\]

Với outcome nhị phân, \(\Delta_{\mathrm{ITT}}\) là chênh lệch xác suất xác nhận tính theo **điểm phần trăm**, khi gán B thay vì A. ITT (intention-to-treat) bao gồm những người đã được randomize dù họ có thực sự nhìn thấy B hay không, miễn outcome có thể theo dõi theo quy tắc đã định.

ITT trả lời tác động của **chính sách assignment**, không nhất thiết bằng tác động của việc thực sự nhìn thấy giao diện đối với người xem. “Per-protocol” hay “exposed-only” thường không còn giữ tính ngẫu nhiên nếu exposure phụ thuộc hành vi.

### 2.2. Định nghĩa population

Ví dụ tiêu chí đủ điều kiện, xác định **trước randomization**:

- Account đang hoạt động và có quyền sử dụng tính năng.
- Chưa được gán vào thử nghiệm này.
- Không phải account kiểm thử, bot hoặc nội bộ theo danh sách loại trừ đã chốt.
- Thuộc thị trường có thể hiển thị cả giao diện A và B một cách hợp lệ.
- Có hệ thống ghi nhận assignment và outcome theo cùng chuẩn.

Không loại người dùng sau assignment chỉ vì không mở ứng dụng, không bấm CTA hoặc không đạt outcome. Nếu một account thuộc nhiều thiết bị, phải giữ assignment nhất quán theo account; nếu hành vi lan truyền giữa người trong cùng household, cân nhắc randomization theo household/cluster.

### 2.3. Giả thuyết thống kê

Với tỷ lệ xác nhận \(p_B\) ở nhóm B và \(p_A\) ở nhóm A:

\[
H_0:p_B-p_A=0,\qquad
H_1:p_B-p_A\neq0.
\]

Kiểm định **hai phía** vì thiết kế cần nhận diện cả tăng và giảm, dù mong muốn kinh doanh là tăng. Kết quả thống kê có dấu âm vẫn cần được báo và có thể dẫn đến dừng thử nghiệm.

Định trước \(\alpha=0,05\) cho primary outcome. Không chuyển thành kiểm định một phía sau khi nhìn thấy kết quả thuận lợi.

### 2.4. Primary metric contract

| Thuộc tính | Định nghĩa |
|---|---|
| Unit | Một account được assigned một lần |
| Numerator | Số account có ít nhất một sự kiện xác nhận hợp lệ trong 7 ngày |
| Denominator | Tất cả account assigned thuộc eligible population |
| Time origin | Timestamp assignment đầu tiên |
| Window | \([assignment\_at,assignment\_at+7\text{ ngày})\) |
| Multiple events | Nhiều xác nhận của cùng account vẫn tính outcome = 1 |
| Late events | Chỉ chốt sau watermark và độ trễ ingestion được quy định |
| Missing data | Không âm thầm thay missing bằng 0; báo completeness và theo kế hoạch thiếu dữ liệu |
| Timezone | Lưu timestamp chuẩn UTC; dùng business timezone chỉ khi cần hiển thị |
| Attribution | Outcome phải liên kết với account được assigned, không chỉ với session/event |

Nếu cửa sổ mới trôi qua ba ngày, không thể coi chưa thấy xác nhận là không chuyển đổi bảy ngày. Cần đợi cohort trưởng thành hoặc dùng phương pháp censoring phù hợp được định trước.

### 2.5. Guardrails không phải secondary “nice-to-have”

Một sản phẩm tăng conversion nhưng tăng lỗi thanh toán, khiếu nại hoặc chậm phản hồi có thể gây hại. Guardrail cần:

- Định nghĩa metric rõ như primary metric.
- Ngưỡng tổn hại chịu đựng được trước khi test.
- Phương pháp thống kê và đủ sample cho việc chứng minh an toàn nếu đó là yêu cầu.
- Quy trình dừng, điều tra và thông báo khi xuất hiện nguy cơ nghiêm trọng.
- Chủ sở hữu có quyền quyết định.

Không suy ra “an toàn” từ việc guardrail có p-value lớn hơn 0,05.

## 3. Thiết kế ngẫu nhiên hóa và luồng thử nghiệm

### 3.1. Đơn vị phân bổ phải phù hợp đơn vị outcome

Nếu cùng account có 5 session, randomize theo session có thể làm một người nhận cả A và B, gây contamination và không độc lập. Với primary outcome per-user, randomize ổn định theo account là phương án đơn giản.

Nếu một thay đổi tác động tới cả nhóm hoặc marketplace (ví dụ nguồn cung dùng chung), có thể có **interference**: assignment của người này ảnh hưởng outcome của người khác. Khi đó SUTVA không phù hợp và cần thiết kế cluster, geo hoặc switchback cùng phương pháp ước lượng tương ứng.

### 3.2. Quy trình assignment

1. Kiểm eligibility trước khi gán.
2. Xác định unique user key và experiment ID.
3. Gán A/B bằng dịch vụ randomization ổn định 50:50.
4. Ghi immutable assignment event: experiment, user key, arm, timestamp, version.
5. Khi người dùng quay lại, trả về cùng arm.
6. Ghi exposure riêng biệt, không dùng exposure thay assignment.
7. Ghi outcome và guardrail với timestamp, entity key, event version.

Không tạo bucket bằng thao tác lấy ký tự cuối ID tuần tự: nếu ID liên quan cohort hoặc kênh, phân bổ có thể lệch. Ưu tiên dịch vụ phân bổ đã được kiểm thử, có salt riêng theo experiment và kiểm SRM liên tục.

### 3.3. Sơ đồ quy trình

~~~mermaid
flowchart TD
    A["Xác định eligibility trước assignment"] --> B["Randomize account 50:50"]
    B --> C["Persist assignment A hoặc B"]
    C --> D["A: giao diện cũ"]
    C --> E["B: giao diện mới"]
    D --> F["Thu thập event trong cửa sổ 7 ngày"]
    E --> F
    F --> G["Kiểm SRM, tracking, completeness, duplication"]
    G --> H{"Data quality PASS?"}
    H -->|No| I["Khoanh vùng lỗi và hoãn kết luận"]
    H -->|Yes| J["ITT primary + guardrail + CI"]
    J --> K["Decision memo và phê duyệt"]
~~~

### 3.4. Chiến lược rollout theo giai đoạn

Có thể kiểm tra instrumentation và guardrail bằng A/A test hoặc tỷ lệ traffic nhỏ trước khi lên phân bổ 50:50. Tuy nhiên nếu chạy A/B thật qua nhiều giai đoạn, phải ghi rõ:

- Giai đoạn nào được đưa vào phân tích xác nhận?
- Treatment và outcome có cùng version hay không?
- Các thay đổi khác có xảy ra giữa giai đoạn không?
- Có dùng dữ liệu interim để thay kế hoạch hay không?

Không tự gộp thời kỳ pilot không randomize đúng với giai đoạn chính để tăng sample. Cần phân tích theo thiết kế thật đã thực hiện.

### 3.5. Pre-treatment stratification

Nếu các nhóm nền có tỷ lệ chuyển đổi rất khác nhau, randomization có thể phân tầng theo biến **trước assignment**, ví dụ thị trường hoặc nhóm thiết bị. Phân bổ 50:50 trong từng strata giúp ổn định cân bằng. Analysis plan phải mô tả cách gộp strata, trọng số và variance.

Không stratify hoặc lọc theo biến phát sinh sau treatment (ví dụ số lần mở app, số bước hoàn thành) rồi coi đó là so sánh ngẫu nhiên.

## 4. Tính cỡ mẫu: phải xét cả primary metric và guardrail

### 4.1. Bắt đầu từ mục tiêu chứ không từ “chạy hai tuần”

Cỡ mẫu A/B test không nên được chọn bằng cảm tính. Những đầu vào cần thống nhất:

1. Baseline của primary metric và nguồn ước lượng.
2. MDE — hiệu ứng **tối thiểu cần phát hiện** để quyết định, không phải hiệu ứng dự đoán chắc chắn sẽ xảy ra.
3. Mức ý nghĩa \(\alpha\), kiểm định một/hai phía và multiple testing plan.
4. Power mong muốn cho một effect size cụ thể.
5. Tỷ lệ assignment A:B và đơn vị ngẫu nhiên hóa.
6. Variance, clustering, repeated observations hoặc covariate adjustment.
7. Yêu cầu riêng về precision/power của guardrails.
8. Thời gian đủ thu thập mẫu và quan sát outcome maturity.

Nếu phải chứng minh rằng một metric an toàn không bị suy giảm quá giới hạn, sample cần đủ sức mạnh cho **guardrail**, không chỉ cho primary metric.

### 4.2. Phân biệt ba khái niệm trong câu hỏi cỡ mẫu

| Khái niệm | Vai trò |
|---|---|
| Baseline conversion \(p_A\) | Giả định tỷ lệ outcome của A, ở đây **0,10** |
| MDE tuyệt đối \(\delta\) | Mức chênh muốn phát hiện, ở đây **0,02 = 2 điểm phần trăm** |
| Relative lift | \(\delta/p_A=0,02/0,10=20\%\) |

“Tăng 2%” mơ hồ: có thể là **2 điểm phần trăm** (10% → 12%) hoặc **2% tương đối** (10% → 10,2%). Hai trường hợp đòi hỏi cỡ mẫu rất khác nhau. Luôn ghi rõ đơn vị MDE.

**MDE không đồng nghĩa với MPE (minimum practically important effect).** MDE là hiệu ứng được chọn để tính power; MPE là ngưỡng lợi ích kinh doanh tối thiểu. MPE cần được thống nhất riêng từ unit economics. Ví dụ nếu MPE bằng +2 pp, CI [+1,13; +2,87] pp ở phần kết quả không chứng minh hiệu ứng thực ít nhất +2 pp, dù estimate đạt +2 pp và p-value so với 0 rất nhỏ. Không được chuyển “phát hiện được hiệu ứng” thành “đã chứng minh đạt mục tiêu kinh doanh”.

### 4.3. Công thức xấp xỉ cho hai tỷ lệ độc lập

Với phân bổ 1:1, kiểm định hai phía và mỗi nhóm có \(n\) người độc lập, một công thức quy hoạch thường dùng:

\[
n\approx
\frac{\left[
z_{1-\alpha/2}\sqrt{2\bar p(1-\bar p)}
+z_{1-\beta}\sqrt{p_A(1-p_A)+p_B(1-p_B)}
\right]^2}{(p_B-p_A)^2},
\qquad
\bar p=\frac{p_A+p_B}{2}.
\]

Trong đó:

- \(z_{1-\alpha/2}\approx 1,96\) với \(\alpha=0,05\) hai phía.
- \(z_{1-\beta}\approx0,842\) với power \(1-\beta=80\%\).
- \(p_A=0,10\), \(p_B=0,12\), \(\bar p=0,11\).
- \(\delta=0,02\) là absolute risk difference.

Thế số:

\[
\begin{aligned}
n
&\approx \frac{
\left[
1,96\sqrt{2(0,11)(0,89)}
+0,842\sqrt{(0,10)(0,90)+(0,12)(0,88)}
\right]^2
}{(0,02)^2}\\
&\approx 3.840\text{ người mỗi nhánh}.
\end{aligned}
\]

Đây là xấp xỉ chuẩn, có thể lệch vài đơn vị tùy việc làm tròn z và phương pháp phần mềm; **chọn 4.000 người/nhánh cho mục tiêu primary** để có phần đệm khi ước lượng và triển khai. Không ngụ ý mẫu này đã được chứng minh đủ cho mọi guardrail.

### 4.4. Vì sao guardrail có thể đòi hỏi mẫu lớn hơn?

Giả sử tỷ lệ người dùng gặp lỗi thanh toán trong 7 ngày ở A là **2%**. Product owner chấp nhận B làm tăng không quá **+0,5 điểm phần trăm**. Gọi \(\Delta_g=p_{g,B}-p_{g,A}\); giá trị dương là xấu.

Thiết kế non-inferiority một phía:

\[
H_{0,g}:\Delta_g\geq0,005,\qquad
H_{1,g}:\Delta_g<0,005.
\]

Nếu giả định hiệu ứng thật của B lên lỗi thanh toán là **0** và hai nhóm có tỷ lệ gần 2%, xấp xỉ cỡ mẫu mỗi nhóm để có power 80% với \(\alpha_g=0,05\) một phía là:

\[
n_g\approx
\frac{
2p_g(1-p_g)\,[z_{1-\alpha_g}+z_{1-\beta}]^2
}{m_g^2},
\]

với \(p_g=0,02\), \(m_g=0,005\):

\[
n_g\approx
\frac{2(0,02)(0,98)(1,645+0,842)^2}
{(0,005)^2}
\approx9.700\text{ người mỗi nhánh}.
\]

Do đó chọn **10.000 người/nhánh, tổng 20.000 người**, nếu yêu cầu non-inferiority này thực sự là điều kiện cứng trước khi rollout.

**Điểm đáng học:** cỡ mẫu cần xét **tất cả tiêu chí quyết định quan trọng**. Thử nghiệm với 4.000 người/nhánh có thể đủ power cho primary conversion nhưng **thiếu power để chứng minh guardrail không xấu hơn margin**. Khi đó báo cáo phải nói “guardrail chưa kết luận được” — không được đổi câu đó thành “guardrail an toàn”.

### 4.5. Hạn chế của công thức xấp xỉ

Công thức trên giả định:

- Đơn vị quan sát độc lập và không bị interference.
- Outcome nhị phân, phương sai theo Bernoulli.
- Phân bổ 1:1 và phương pháp kiểm định tương ứng.
- Baseline và effect size giả định hợp lý.
- Không có missing outcome có khả năng gây bias.
- Không có sequential testing hoặc điều chỉnh multiplicity làm thay đổi ngưỡng.

Nếu randomize cluster/household, phải xét **design effect**, intraclass correlation (ICC), số cụm và kích thước cụm. Không thể dùng 20.000 event như 20.000 người độc lập khi event lặp lại theo user.

Với outcome hiếm hơn hoặc số nhóm nhỏ, approximation chuẩn có thể kém; nên dùng phần mềm power chuyên biệt, exact/simulation-based power hoặc mô phỏng theo thiết kế thật. Các bước kiểm chứng đó thuộc giai đoạn thực thi dự án.

### 4.6. Thời gian lấy mẫu và cửa sổ trưởng thành

Ví dụ có **500 account mới đủ điều kiện mỗi ngày**, ổn định và không trùng lặp. Để có 20.000 account randomize cần xấp xỉ:

\[
20.000/500=40\text{ ngày tuyển mẫu}.
\]

Vì outcome đo trong 7 ngày sau assignment, người cuối cùng cần **thêm 7 ngày follow-up**, cộng ví dụ **2 ngày ingestion buffer** đã định trước. Tổng thời gian từ bắt đầu đến snapshot đủ trưởng thành xấp xỉ **49 ngày**, nếu lưu lượng ổn định và không có vấn đề upstream.

Đây là kế hoạch giả định, không phải lịch chạy được xác nhận. Cần xem tính mùa vụ, số lượng unique eligible account, ngày nghỉ, thay đổi marketing và khả năng sản phẩm giữ nguyên trong suốt thử nghiệm.

### 4.7. Đừng “bù” dữ liệu thiếu bằng cách drop sau randomization

Nếu 10% người dùng không có log outcome do tracking failure, không thể đơn giản tăng sample rồi loại họ khỏi ITT. Missingness có thể khác nhau giữa A và B, gây bias ngay cả khi cỡ mẫu lớn. Phải:

- Sửa/kiểm tracking trước test.
- Ghi tỷ lệ missing theo arm và lý do.
- Định nghĩa outcome source có tính đầy đủ được kiểm chứng.
- Đặt gate dừng/hoãn nếu mất dữ liệu.
- Nếu không thể phục hồi, báo sensitivity/bounds theo kế hoạch.

Nếu 10% người dùng **không đủ điều kiện trước assignment**, đó là vấn đề tuyển đối tượng; dự báo traffic cần tính thêm, nhưng denominator ITT vẫn là người thực tế đã randomize hợp lệ.

## 5. Guardrail: định nghĩa, ngưỡng và cách ra quyết định

### 5.1. Chia guardrail theo mức nghiêm trọng

| Guardrail | Ví dụ định nghĩa | Hành động |
|---|---|---|
| **Critical safety** | Sự cố thanh toán nghiêm trọng, lộ dữ liệu, giao dịch sai | Dừng/rollback ngay theo playbook; không chờ p-value |
| **Statistical non-inferiority** | Tỷ lệ người có ít nhất một lỗi thanh toán không tăng quá +0,5 pp | Kiểm cận trên một phía so với margin |
| **Experience/quality** | Support contacts per assigned user, crash rate, latency p95 | Ngưỡng và owner riêng; báo uncertainty |
| **Business** | Hoàn tiền, chi phí khuyến mãi, gross margin per assigned user | Đối chiếu hiệu quả ròng |
| **Fairness/access** | Tác động khác nhau theo nhóm được đánh giá hợp lệ | Review nguy cơ bất lợi và khả năng tiếp cận |

Không nên đặt quá nhiều guardrail chỉ để “trông đầy đủ”. Chọn những tổn hại quan trọng, có instrumentation đáng tin, owner và cơ chế hành động.

### 5.2. Phân biệt guardrail hypothesis với primary hypothesis

Primary muốn phát hiện khác biệt:

\[
H_0:\Delta=0,\quad H_1:\Delta\neq0.
\]

Guardrail muốn **loại trừ suy giảm quá ngưỡng**:

\[
H_{0,g}:\Delta_g\geq m_g,\quad
H_{1,g}:\Delta_g<m_g.
\]

Đối với guardrail mà giá trị **cao hơn là xấu**, dùng **cận trên một phía**. Với \(\alpha_g=0,05\):

\[
U_g=\widehat{\Delta_g}
+z_{0,95}SE(\widehat{\Delta_g}).
\]

Chỉ xác nhận đạt non-inferiority khi \(U_g<m_g\) theo phương pháp đã định trước. Một p-value lớn trong phép kiểm equality \(H_0:\Delta_g=0\) **không** chứng minh an toàn.

### 5.3. Guardrail phải có kế hoạch xử lý

Trước chạy, thống nhất:

- **Red:** critical incident hoặc predefined hard stop → pause/rollback, điều tra.
- **Amber:** uncertainty lớn, CI còn chứa vùng tổn hại quá margin → không rollout rộng, thu thập thêm dữ liệu/điều tra.
- **Green:** dữ liệu/tracking đạt QA; cận trên guardrail nhỏ hơn margin; không có critical issue; các điều kiện còn lại được đáp ứng.

Nhãn màu chỉ là cách diễn giải nội bộ; không thay thế p-value, CI hoặc metric definition. Kể cả khi đạt guardrail, vấn đề rủi ro ngoài dữ liệu hoặc adverse effects hiếm vẫn cần review.

### 5.4. Kiểm định nhiều guardrail

Nếu rollout chỉ khi **tất cả** điều kiện an toàn thiết yếu đều qua, từng guardrail có thể là gate riêng trong một cấu trúc intersection-union phù hợp; tuy vậy các kết luận dương tính, báo cáo nhiều metric và thử nhiều hypothesis vẫn cần một multiplicity plan nhất quán với error rate mục tiêu. Không tự áp dụng hoặc bỏ điều chỉnh theo cảm tính.

Chỉ định trước:

- Đâu là primary efficacy test?
- Đâu là safety gate (phải thỏa đồng thời)?
- Đâu là secondary/exploratory metric?
- Có gatekeeping/hierarchical order hoặc alpha allocation không?
- Điều kiện quyết định và ý nghĩa error rate là gì?

Các ngưỡng không nên được điều chỉnh sau khi thấy B có kết quả không thuận lợi.

## 6. Analysis plan: viết trước khi nhìn outcome

Một **pre-analysis plan** ngắn nhưng đủ tốt giúp tránh việc sau thử nghiệm mới chọn metric, cửa sổ hoặc subgroup sao cho đẹp.

### 6.1. Protocol tối thiểu

| Mục | Quyết định phải ghi |
|---|---|
| Experiment ID | Ví dụ: `checkout_shortform_v1` |
| Owner và người duyệt | Product, Analytics, Engineering, Payments, Privacy |
| Câu hỏi quyết định | Tăng xác nhận trong 7 ngày mà không tăng lỗi thanh toán >0,5 pp |
| Population/eligibility | Quy tắc trước randomization, vùng, phiên bản app |
| Assignment | Account-level, sticky 50:50, hash/salt hoặc allocation service |
| Treatment/control | Mô tả thay đổi duy nhất và version |
| Primary estimand | ITT difference in 7-day confirmation probabilities |
| Primary test | Z-test hai phía cho hai tỷ lệ; \(\alpha=0,05\) |
| Primary MDE/power | Baseline 10%, MDE +2 pp, power 80% |
| Guardrail estimand | ITT difference in 7-day per-user payment-failure risk |
| Guardrail test | One-sided non-inferiority, margin +0,5 pp, \(\alpha_g=0,05\) |
| Target N | **10.000/arm** theo guardrail power; **20.000 total** |
| Follow-up | 7 ngày sau assignment cho mọi account |
| Ingestion lag | Ví dụ 2 ngày; kiểm actual watermark trước khóa |
| Exclusions | Chỉ pre-assignment eligibility; exceptions/quality rules được ghi trước |
| Missingness | QA gate, completeness theo arm, sensitivity rule |
| SRM | 50:50 assignment; alert threshold minh họa \(p<0,001\) |
| Multiplicity | Một primary, một formal guardrail; các metric khác exploratory trừ khi định trước |
| Interim looks | Không quyết định theo p-value giữa kỳ nếu không có sequential plan |
| Decision | Primary dương có đủ precision, guardrail chứng minh không vượt margin, QA PASS, không critical harms |

### 6.2. Primary, secondary và exploratory

**Primary:** outcome duy nhất xác định trước, quyết định chính dựa vào nó.

**Secondary:** chẳng hạn net revenue per assigned user, số yêu cầu hợp lệ, thời gian hoàn tất. Báo estimate và uncertainty; muốn diễn giải confirmatory phải có kế hoạch multiple testing.

**Exploratory:** phân tích theo thiết bị, khu vực, cohort mới/cũ, tương tác. Tác dụng là sinh giả thuyết cho nghiên cứu sau, không biến một subgroup có p<0,05 thành kết luận khẳng định khi đã thử hàng chục subgroup.

Chỉ dùng **pre-treatment variables** để xác định subgroup chính. Tránh phân tích “người đã nhấp nút B” như một subgroup ngẫu nhiên.

### 6.3. Quy tắc kết thúc và optional stopping

Chốt một trong hai thiết kế:

1. **Fixed horizon:** chỉ làm phân tích xác nhận khi đủ sample và outcome maturity; được theo dõi dữ liệu vận hành/SRM/safety trong khi chạy nhưng không dừng vì primary p qua 0,05 giữa kỳ.
2. **Sequential design:** định trước thời điểm nhìn, alpha spending/boundary, max sample và phương pháp inference phù hợp.

Việc báo p-value cố định sau mỗi ngày rồi dừng khi thấy ý nghĩa làm tăng Type I error. Nếu có yêu cầu kiểm liên tục để đảm bảo an toàn, dùng safety monitoring được thiết kế và có quyền dừng riêng.

### 6.4. Phân tích ngưỡng tác động và chi phí

Giả sử mỗi xác nhận tăng thêm tạo đóng góp biên **150.000 VND** sau chi phí phục vụ thay đổi nhưng trước chi phí triển khai. Nếu B tăng xác nhận **+2 pp**, trong 10.000 account assigned B sẽ có khoảng:

\[
10.000\times0,02=200
\]

xác nhận tăng thêm so với lượng kỳ vọng nếu cùng 10.000 account đó dùng A. Đóng góp biên tăng thêm ước tính:

\[
200\times150.000=30.000.000\text{ VND}.
\]

Nếu chi phí chiến dịch/phát hành cho 10.000 account B là **10.000.000 VND**, net contribution minh họa là **+20.000.000 VND**. Đây là phép tính *conditional on estimated uplift and cost assumptions*, không phải một bằng chứng nhân quả bổ sung. Cần kiểm tra định nghĩa đóng góp, hoàn tiền, chi phí thực tế và các guardrail.

### 6.5. Hệ quả nếu đổi kế hoạch giữa chừng

Các thay đổi sau khi xem outcome cần ghi trong deviation log:

- Tăng/giảm sample vì primary p nhỏ/lớn.
- Chọn lại KPI chính.
- Bỏ segment có kết quả xấu.
- Đổi one-sided/two-sided.
- Thay rule loại trừ hoặc cửa sổ 7 ngày.
- Đổi non-inferiority margin vì CI không qua.

Một phân tích exploratory sau thay đổi vẫn có thể hữu ích, nhưng không nên trình bày như kết quả confirmatory nguyên thủy. Nếu vấn đề nghiêm trọng, cần đóng trial, điều tra, hoặc thiết kế trial mới.

## 7. Instrumentation và data contract

### 7.1. Ba lớp dữ liệu nên tách

**Bảng assignment** — một dòng cho mỗi account trong thử nghiệm:

| Trường | Kiểu | Contract |
|---|---|---|
| `experiment_id` | string | Không rỗng |
| `account_key` | pseudonymous string | Duy nhất trong experiment |
| `arm` | enum | Chính xác A hoặc B |
| `assigned_at` | UTC timestamp | Không null |
| `eligible_at_assignment` | bool | Xác định trước randomization |
| `allocation_version` | string | Ghi config/salt/version |
| `stratum` | string, nếu có | Thuộc tính trước assignment |

**Bảng exposure** — một dòng mỗi lần hiển thị có event ID:

| Trường | Ý nghĩa |
|---|---|
| `event_id` | Duy nhất, dùng để deduplicate |
| `account_key` | Liên kết với account đã assigned |
| `experiment_id` và `arm_seen` | Kiểm contamination |
| `exposed_at` | UTC timestamp |
| `feature_version` | Phiên bản giao diện thực sự nhìn thấy |

**Bảng outcome** — mỗi sự kiện có type, timestamp và entity key:

| Trường | Ý nghĩa |
|---|---|
| `event_id` | Dedup key của event |
| `account_key` | Cùng identity namespace với assignment |
| `event_type` | `confirmation`, `payment_failure`, ... |
| `event_at` | Event time chuẩn UTC |
| `ingested_at` | Thời điểm event vào kho để kiểm late arrival |
| `event_schema_version` | Truy vết thay đổi tracking |

Không dùng định danh trực tiếp như email trong báo cáo thử nghiệm nếu pseudonymous key đủ dùng. Quyền truy cập raw/mapping phải được quản trị riêng.

### 7.2. Test dữ liệu trước khi xem kết quả

| Kiểm tra | Ý nghĩa | Cách xử lý nếu fail |
|---|---|---|
| Unique assignment | Không account nào xuất hiện ở hai arm | Dừng/điều tra randomizer |
| SRM | Tỷ lệ assignment gần 50:50 theo quy tắc kiểm | Điều tra phân bổ/log/eligibility |
| Event dedup | Không đếm trùng cùng event | Sửa ingestion; không sửa denominator tùy ý |
| Exposure consistency | Account A không thấy B và ngược lại | Đánh giá contamination, potential invalidity |
| Timestamp order | Outcome nằm trong cửa sổ sau assignment | Sửa timezone, event semantics |
| Mature window | Đủ 7 ngày + lag đã định | Chưa chốt primary outcome |
| Completeness by arm | Tracking không mất cân đối A/B | Hoãn hoặc sensitivity analysis |
| Business event validity | Chỉ xác nhận hợp lệ; không test/bot | Áp dụng contract đã duyệt |
| Guardrail coverage | Payment failures được ghi ở cả arm | Hoãn kết luận an toàn |
| Concurrent experiments | Không có xung đột tính năng gây interference | Xét interaction hoặc exclusion trước thiết kế |

### 7.3. SRM không phải một kiểm định hiệu quả

Với 20.000 assigned, kỳ vọng **10.000 A và 10.000 B**. Một phép kiểm chi-square SRM có:

\[
\chi^2=\sum_{j\in\{A,B\}}
\frac{(O_j-E_j)^2}{E_j},
\qquad E_A=E_B=10.000.
\]

Ví dụ nếu quan sát 10.300 A và 9.700 B:

\[
\chi^2=\frac{300^2}{10.000}
+\frac{(-300)^2}{10.000}=18.
\]

Với 1 bậc tự do, p-value xấp xỉ \(2,2\times10^{-5}\). Đây là dấu hiệu assignment/logging có vấn đề đáng điều tra; **không** phải bằng chứng B tốt hơn hoặc kém hơn A.

Ngưỡng SRM \(p<0,001\) là rule cảnh báo minh họa có thể đặt trước. P-value SRM lớn cũng không bảo đảm randomizer đúng; phải kiểm eligibility, phân bổ theo strata, consistency và event QA.

### 7.4. Không đọc dữ liệu chưa mature

Nếu account được assigned lúc 16:00 ngày 01/11, outcome window là từ 16:00 ngày 01/11 đến trước 16:00 ngày 08/11 theo chuẩn timestamp. Một sự kiện xác nhận ngày 09/11 không được tính vào outcome 7 ngày.

Nếu warehouse chỉ có dữ liệu đến ngày 06/11, account trên chưa có kết quả đầy đủ. Coi “chưa quan sát thấy sự kiện” là 0 lúc đó sẽ làm tỷ lệ chuyển đổi thấp giả tạo, đặc biệt nếu phân bổ A/B theo thời gian khác nhau.

### 7.5. Data provenance cho kết quả

Mỗi lần chạy phân tích nên ghi:

- Experiment ID, assignment version, sampling frame version.
- Snapshot/watermark và cutoff của event.
- Code/Git commit, config và method version.
- Số account assigned A/B, tỷ lệ missing và số event bị dedup.
- KPI definitions, estimand, alpha, CI method, analysis window.
- Output hash, analyst và reviewer.

Không sửa thẳng báo cáo sau khi thấy kết quả; nếu sửa metric definition, tạo revision và ghi lý do.

## 8. Bộ số liệu tổng hợp giả định sau thử nghiệm

### 8.1. Bảng đầu ra từ pipeline đã được QA

Giả sử hoàn thành phân bổ **20.000 account** theo đúng kế hoạch, mỗi account có 7 ngày outcome mature, không có dữ liệu thiếu được biết đến và assignment balance 50:50.

| Chỉ số | A (control) | B (treatment) |
|---|---:|---:|
| Assigned accounts | **10.000** | **10.000** |
| Confirmed accounts within 7 days | **1.000** | **1.200** |
| Primary conversion rate | **10,00%** | **12,00%** |
| Accounts with ≥1 payment failure in 7 days | **200** | **210** |
| Payment-failure risk per assigned account | **2,00%** | **2,10%** |

Tất cả số liệu là **số liệu mô phỏng**. Không suy ra rằng một công ty thực sự đạt các kết quả này.

### 8.2. Tác động primary: absolute và relative

Chênh lệch tuyệt đối:

\[
\hat\Delta=\hat p_B-\hat p_A
=\frac{1.200}{10.000}-\frac{1.000}{10.000}
=0,02
=\boxed{+2,00\text{ điểm phần trăm}}.
\]

Relative lift:

\[
\frac{\hat p_B-\hat p_A}{\hat p_A}
=\frac{0,12-0,10}{0,10}=20\%.
\]

Đây là **+2 điểm phần trăm**, tương đương **+20% tương đối**; không được viết đơn thuần “+2%” mà không rõ mẫu số.

### 8.3. Kiểm định z hai tỷ lệ cho primary

Ước lượng tỷ lệ pooled dưới H₀:

\[
\hat p_{\mathrm{pool}}
=\frac{1.200+1.000}{10.000+10.000}
=0,11.
\]

Standard error dưới H₀:

\[
SE_{0}=
\sqrt{\hat p_{\mathrm{pool}}
(1-\hat p_{\mathrm{pool}})
\left(\frac1{n_A}+\frac1{n_B}\right)}
=\sqrt{0,11(0,89)(0,0002)}
\approx0,004425.
\]

Test statistic:

\[
z=\frac{0,12-0,10}{0,004425}
\approx4,52.
\]

P-value hai phía dưới normal approximation là **khoảng \(6,2\times10^{-6}\)**, nhỏ hơn mức \(\alpha=0,05\). Vậy dữ liệu giả định này cung cấp bằng chứng bác bỏ giả thuyết bằng nhau về tỷ lệ theo kiểm định đã định.

**Không** diễn giải p-value là xác suất H₀ đúng hoặc xác suất B thắng khi rollout.

### 8.4. Khoảng tin cậy cho primary effect

Với Wald approximation đơn giản cho chênh lệch hai tỷ lệ:

\[
SE_{\hat\Delta}
=\sqrt{\frac{0,10(0,90)}{10.000}
+\frac{0,12(0,88)}{10.000}}
\approx0,004423.
\]

\[
\mathrm{CI}_{95\%}
=0,02\pm1,96(0,004423)
\approx[0,0113;\ 0,0287].
\]

Diễn giải: estimate primary là **+2,00 điểm phần trăm**, khoảng tin cậy 95% xấp xỉ **[+1,13; +2,87] điểm phần trăm** theo phương pháp đã dùng.

Wald CI chỉ là công cụ học tập dễ kiểm chứng với tỷ lệ và cỡ mẫu này. Với mẫu nhỏ, tỷ lệ sát 0/1, số nhóm không cân bằng hoặc thiết kế phức tạp, cần cân nhắc score/Newcombe, exact hoặc cluster-robust/randomization-based methods phù hợp.

### 8.5. Guardrail: chênh lệch lỗi thanh toán

\[
\widehat{\Delta_g}
=\frac{210}{10.000}-\frac{200}{10.000}
=0,001
=\boxed{+0,10\text{ điểm phần trăm}}.
\]

Standard error xấp xỉ:

\[
SE_g=
\sqrt{\frac{0,021(0,979)}{10.000}
+\frac{0,020(0,980)}{10.000}}
\approx0,002004.
\]

Với upper confidence bound một phía 95%:

\[
U_g
=0,001+1,645(0,002004)
\approx0,00430
=\boxed{+0,43\text{ điểm phần trăm}}.
\]

Vì **+0,43 pp < +0,50 pp**, theo *quy tắc non-inferiority đã định trước*, dữ liệu giả định đủ để loại trừ suy giảm guardrail lớn hơn margin ở mức một phía 5% theo approximation này. Ước lượng điểm vẫn là **tăng lỗi +0,10 pp**, tức không khẳng định lỗi giảm hoặc không tăng.

Một phép kiểm trực tiếp tại biên \(H_{0,g}:\Delta_g=0,005\) cho:

\[
z_g=\frac{0,001-0,005}{0,002004}\approx-2,00
\quad\Rightarrow\quad
p_{\mathrm{NI}}\approx0,023.
\]

Lưu ý giá trị p gần đúng phụ thuộc cách ước lượng variance (plug-in, constrained, score). Cận trên và p minh họa sử dụng cùng approximation unpooled; implementation production cần khóa phương pháp trước.

### 8.6. Kết quả tổng hợp không thay thế xem xét harms hiếm

Một guardrail non-inferiority đạt ngưỡng không có nghĩa:

- Không có ai gặp lỗi thanh toán.
- Không có lỗi nghiêm trọng hiếm.
- Hệ thống không có tác động bất lợi với subgroup.
- Thử nghiệm chắc chắn tổng quát hóa cho mọi khu vực và thời điểm.

Tiếp tục kiểm incident logs, payment integrity, support tickets, phản hồi người dùng, fraud và khả năng rollback. Các metric phụ chưa được phân tích ở ví dụ này phải ghi là **chưa kết luận**, không được tự gắn nhãn PASS.

## 9. Phương án quyết định và diễn giải có điều kiện

### 9.1. Decision matrix

| Primary hiệu quả | Guardrail | QA | Hướng quyết định |
|---|---|---|---|
| Có bằng chứng tăng phù hợp MPE | Non-inferiority đạt | PASS | Cân nhắc rollout có kiểm soát sau review economics và risks |
| Có bằng chứng tăng | Chưa đủ precision | PASS | Chưa rollout rộng; cân nhắc mở rộng sample hoặc kiểm thêm |
| Có bằng chứng tăng | Vượt ngưỡng tổn hại | PASS | Không rollout; điều tra, sửa thiết kế |
| Không đủ bằng chứng tăng | Guardrail đạt | PASS | Không tuyên bố không có hiệu ứng; so với MPE/CI |
| Bất kỳ | Bất kỳ | FAIL | Dừng kết luận, xử lý data quality/tracking |
| Bất kỳ | Critical safety incident | Bất kỳ | Pause/rollback theo playbook, ưu tiên an toàn |

### 9.2. Diễn giải kết quả giả định

Với ví dụ ở mục 8:

- Primary conversion: A 10,00%, B 12,00%, absolute +2,00 pp, relative +20%.
- Primary 95% CI khoảng [+1,13; +2,87] pp, p hai phía khoảng \(6,2\times10^{-6}\).
- Guardrail payment failure: A 2,00%, B 2,10%, chênh lệch +0,10 pp.
- Cận trên guardrail một phía 95% khoảng +0,43 pp, dưới margin +0,50 pp.
- Sample và follow-up giả định đã đủ, SRM và tracking giả định PASS.

Kết quả **ủng hộ việc cân nhắc rollout có kiểm soát**, nhưng chưa đủ để tự ra quyết định cuối. Cần xem chi phí triển khai, phân tích rủi ro còn lại, nhóm dễ bị ảnh hưởng, vận hành thanh toán, khả năng rollback và người có thẩm quyền phê duyệt.

### 9.3. Unit economics giả định

Nếu mỗi xác nhận tăng thêm có contribution margin 150.000 VND, **200 xác nhận tăng thêm** ở 10.000 account được assigned B tương ứng:

\[
200\times150.000=30.000.000\text{ VND gross incremental contribution}.
\]

Giả sử chi phí để áp dụng B cho 10.000 account là 10.000.000 VND:

\[
\text{Net incremental contribution}
=30.000.000-10.000.000
=\boxed{+20.000.000\text{ VND}}.
\]

Đây là **ước lượng điều kiện trên các giả định**, không phải dữ liệu tài chính đã quan sát. Chưa tính risk cost, refund, interference, forecast rollout population hay uncertainty của contribution margin. Không ngoại suy tuyến tính lên toàn bộ user base mà không kiểm tra heterogeneity và saturation.

### 9.4. Một decision brief mẫu

> **Câu hỏi:** Giao diện B có nên được triển khai từng phần? **Thiết kế:** Randomize 20.000 account hợp lệ theo 50:50, ITT, primary là xác nhận trong 7 ngày. **Kết quả giả lập:** A 10%, B 12%, chênh lệch +2,00 pp (95% CI xấp xỉ +1,13 đến +2,87 pp; kiểm định hai phía p khoảng 0,000006). **Guardrail:** lỗi thanh toán per-user tăng 0,10 pp; cận trên một phía 95% +0,43 pp, thấp hơn margin +0,50 pp. **Rủi ro:** outcome và lỗi đo bằng event tracking, phải xác nhận completeness, critical incidents và ảnh hưởng theo nhóm. **Khuyến nghị có điều kiện:** cân nhắc rollout giới hạn nếu technical/finance/safety owner xác nhận QA, chi phí, kế hoạch monitor và rollback; tiếp tục theo dõi guardrails trong rollout. **Không diễn giải:** kết quả chưa chứng minh B luôn tốt hơn mọi phân khúc hay mọi thời điểm.

Một brief tốt không chỉ ghi “p<0,05 nên ship”; nó cho biết **quyết định, bằng chứng, uncertainty, rủi ro và điều kiện hành động**.

## 10. SQL: từ assignment/event đến số liệu ITT

### 10.1. Kiểm tra allocation và duplicate trước khi tổng hợp

Giả định dùng PostgreSQL, hai bảng nguồn:

- `experiment_assignments(experiment_id, account_key, arm, assigned_at, eligible_at_assignment)`.
- `product_events(event_id, account_key, event_type, event_at, ingested_at)`.

**Đây là tên bảng giả định để giải thích tư duy**, không phải bảng thực của nền tảng nào.

Kiểm tra một account không bị gán nhiều arm hoặc nhiều timestamp trong cùng experiment:

~~~sql
SELECT
    account_key,
    COUNT(*) AS assignment_rows,
    COUNT(DISTINCT arm) AS distinct_arms
FROM experiment_assignments
WHERE experiment_id = 'checkout_shortform_v1'
GROUP BY account_key
HAVING COUNT(*) <> 1
    OR COUNT(DISTINCT arm) <> 1;
~~~

Query cần trả **0 dòng** đối với contract assignment một lần duy nhất. Nếu có duplicate, không được tùy tiện chọn lần đầu và tiếp tục phân tích; phải điều tra nguồn, chính sách dedup và ảnh hưởng đến phân bổ.

Kiểm SRM theo assignment:

~~~sql
SELECT arm, COUNT(*) AS assigned_accounts
FROM experiment_assignments
WHERE experiment_id = 'checkout_shortform_v1'
  AND eligible_at_assignment = TRUE
GROUP BY arm
ORDER BY arm;
~~~

Kết quả minh họa kỳ vọng: A 10.000, B 10.000. Không dùng bảng exposure để tính SRM vì việc nhìn thấy giao diện có thể phụ thuộc hành vi và lỗi client.

### 10.2. Tổng hợp outcome bằng EXISTS để tránh fan-out

Khi một người có nhiều sự kiện, join trực tiếp và count dòng dễ nhân đôi. Với outcome binary per-user, dùng `EXISTS` giúp mỗi account chỉ được tính một lần:

~~~sql
WITH assigned AS (
    SELECT account_key, arm, assigned_at
    FROM experiment_assignments
    WHERE experiment_id = 'checkout_shortform_v1'
      AND eligible_at_assignment = TRUE
),
user_flags AS (
    SELECT
        a.account_key,
        a.arm,
        EXISTS (
            SELECT 1
            FROM product_events e
            WHERE e.account_key = a.account_key
              AND e.event_type = 'confirmation_succeeded'
              AND e.event_at >= a.assigned_at
              AND e.event_at < a.assigned_at + INTERVAL '7 days'
        ) AS converted,
        EXISTS (
            SELECT 1
            FROM product_events e
            WHERE e.account_key = a.account_key
              AND e.event_type = 'payment_failed'
              AND e.event_at >= a.assigned_at
              AND e.event_at < a.assigned_at + INTERVAL '7 days'
        ) AS had_payment_failure
    FROM assigned a
)
SELECT
    arm,
    COUNT(*) AS assigned_accounts,
    COUNT(*) FILTER (WHERE converted) AS converters,
    COUNT(*) FILTER (WHERE had_payment_failure) AS
        accounts_with_payment_failure,
    AVG(CASE WHEN converted THEN 1.0 ELSE 0.0 END)
        AS primary_conversion_rate,
    AVG(CASE WHEN had_payment_failure THEN 1.0 ELSE 0.0 END)
        AS payment_failure_risk
FROM user_flags
GROUP BY arm
ORDER BY arm;
~~~

**Điều kiện trước khi chạy query:**

- Dữ liệu assignment đúng một dòng/account/experiment.
- Outcome source đã đủ 7 ngày cho toàn bộ account và ingestion watermark qua thời hạn buffer.
- Event timestamp có timezone thống nhất và event definitions được phê duyệt.
- Nếu source có missingness, phải gắn flag và xử lý theo protocol; **không coi mọi event chưa tới là outcome=0**.
- Account còn được tính vào mẫu ngay cả khi không có exposure.

`EXISTS` tránh nhân đôi người do nhiều event, nhưng không tự kiểm tra dữ liệu event bị thiếu hoặc sai loại.

### 10.3. Reconciliation và contract QA

Trước khi diễn giải primary và guardrail, pipeline cần đối chiếu:

~~~sql
-- Distribution of assigned arms
SELECT
  arm,
  COUNT(*) AS n
FROM experiment_assignments
WHERE experiment_id = 'checkout_shortform_v1'
  AND eligible_at_assignment = TRUE
GROUP BY arm;

-- Unknown or missing arm values
SELECT COUNT(*) AS invalid_arms
FROM experiment_assignments
WHERE experiment_id = 'checkout_shortform_v1'
  AND eligible_at_assignment = TRUE
  AND (arm IS NULL OR arm NOT IN ('A', 'B'));

-- Duplicate event IDs: investigate event ingestion, not just metric code
SELECT event_id, COUNT(*) AS n
FROM product_events
WHERE event_id IS NOT NULL
GROUP BY event_id
HAVING COUNT(*) > 1;
~~~

Một query chỉ kiểm tra một phần contract. Còn phải kiểm lệch arm theo thời gian/strata, assignment-exposure consistency, missing account key, event lag, các account không đủ eligible và timestamp bất hợp lý.

### 10.4. Snapshot consistency

Nếu query ngày thứ Hai dùng snapshot event khác query thứ Ba, kết quả có thể đổi vì late-arriving events. Hãy lưu source snapshot, code version, data watermark và run ID. Không trình bày hai phiên bản khác nhau mà bỏ thông tin thời điểm dữ liệu.

## 11. Python: tính cỡ mẫu và phân tích kết quả tổng hợp

### 11.1. Tính hai cỡ mẫu rồi chọn mức đủ cho quyết định

Ví dụ Python dùng `math` và `scipy.stats.norm`:

~~~python
import math
from scipy.stats import norm

alpha_primary = 0.05
power = 0.80
p_a = 0.10
p_b = 0.12
delta = p_b - p_a
p_bar = (p_a + p_b) / 2

z_alpha_primary = norm.ppf(1 - alpha_primary / 2)
z_power = norm.ppf(power)

n_primary = (
    (
        z_alpha_primary
        * math.sqrt(2 * p_bar * (1 - p_bar))
        + z_power
        * math.sqrt(
            p_a * (1 - p_a) + p_b * (1 - p_b)
        )
    ) ** 2
    / delta**2
)

alpha_guard = 0.05
p_guard_base = 0.02
margin_guard = 0.005
n_guard = (
    2 * p_guard_base * (1 - p_guard_base)
    * (norm.ppf(1 - alpha_guard) + z_power) ** 2
    / margin_guard**2
)

print("Primary minimum per arm:", math.ceil(n_primary))
print("Guardrail minimum per arm:", math.ceil(n_guard))

assert 3_800 < n_primary < 3_900
assert 9_600 < n_guard < 9_900

planned_per_arm = 10_000
assert planned_per_arm > max(n_primary, n_guard)
print("Final planned total:", 2 * planned_per_arm)
~~~

Kết quả dự kiến:

- Primary minimum: khoảng **3,84 nghìn/nhánh**.
- Guardrail non-inferiority minimum: khoảng **9,7 nghìn/nhánh**.
- Chọn **10.000/nhánh**, tổng **20.000**.

**Giới hạn:** Đây là normal approximation; power/CI/test method phải cùng logic với protocol. Với cluster randomization, outcome hiếm hoặc group sequential, phải thay công thức/mô phỏng phù hợp.

### 11.2. Phân tích từ bảng tổng hợp đã QA

~~~python
import math
import pandas as pd
from scipy.stats import norm, chi2

summary = pd.DataFrame([
    {
        "arm": "A",
        "assigned": 10_000,
        "converters": 1_000,
        "payment_failure_users": 200,
    },
    {
        "arm": "B",
        "assigned": 10_000,
        "converters": 1_200,
        "payment_failure_users": 210,
    },
]).set_index("arm")

assert set(summary.index) == {"A", "B"}
assert summary["assigned"].sum() == 20_000
assert (
    summary["converters"] <= summary["assigned"]
).all()
assert (
    summary["payment_failure_users"] <= summary["assigned"]
).all()

n_a = int(summary.loc["A", "assigned"])
n_b = int(summary.loc["B", "assigned"])
c_a = int(summary.loc["A", "converters"])
c_b = int(summary.loc["B", "converters"])

rate_a = c_a / n_a
rate_b = c_b / n_b
delta_hat = rate_b - rate_a
relative_lift = delta_hat / rate_a

# Primary z-test: pooled SE under H0, unpooled CI.
p_pool = (c_a + c_b) / (n_a + n_b)
se_null = math.sqrt(
    p_pool * (1 - p_pool) * (1 / n_a + 1 / n_b)
)
z_primary = delta_hat / se_null
p_primary = 2 * norm.sf(abs(z_primary))

se_unpooled = math.sqrt(
    rate_a * (1 - rate_a) / n_a
    + rate_b * (1 - rate_b) / n_b
)
critical_95 = norm.ppf(0.975)
ci_low = delta_hat - critical_95 * se_unpooled
ci_high = delta_hat + critical_95 * se_unpooled

# Guardrail: increased failure is harmful.
g_a = int(summary.loc["A", "payment_failure_users"]) / n_a
g_b = int(summary.loc["B", "payment_failure_users"]) / n_b
g_diff = g_b - g_a
g_margin = 0.005
se_guard = math.sqrt(
    g_a * (1 - g_a) / n_a
    + g_b * (1 - g_b) / n_b
)
upper_one_sided_95 = g_diff + norm.ppf(0.95) * se_guard
z_noninferiority = (g_diff - g_margin) / se_guard
p_noninferiority = norm.cdf(z_noninferiority)

# SRM check on assignment counts, not exposure counts.
expected_a = (n_a + n_b) / 2
expected_b = (n_a + n_b) / 2
chi2_srm = (
    (n_a - expected_a) ** 2 / expected_a
    + (n_b - expected_b) ** 2 / expected_b
)
p_srm = chi2.sf(chi2_srm, df=1)

print("Primary A rate:", rate_a)
print("Primary B rate:", rate_b)
print("Primary uplift (pp):", 100 * delta_hat)
print("Primary relative lift (%):", 100 * relative_lift)
print("Primary 95% CI (pp):", 100 * ci_low, 100 * ci_high)
print("Primary two-sided p:", p_primary)
print("Guardrail difference (pp):", 100 * g_diff)
print("Guardrail upper 95% bound (pp):", 100 * upper_one_sided_95)
print("Guardrail NI p:", p_noninferiority)
print("SRM p:", p_srm)

assert delta_hat > 0
assert p_primary < 0.05
assert upper_one_sided_95 < g_margin
assert chi2_srm == 0
~~~

Các assertions kiểm ví dụ giả lập. Trong production, **đừng mã hóa “p phải nhỏ hơn 0,05” thành kiểm tra chất lượng dữ liệu**: p có thể lớn trong một thử nghiệm hợp lệ. Chỉ contract/data QA là điều kiện kỹ thuật; p-value và CI là kết quả phân tích được báo theo protocol.

### 11.3. Kết quả dự kiến từ số liệu giả định

| Đại lượng | Giá trị xấp xỉ |
|---|---:|
| Primary A | 10,00% |
| Primary B | 12,00% |
| Absolute uplift | +2,00 pp |
| Relative lift | +20% |
| Primary CI 95% | [+1,13; +2,87] pp |
| Primary two-sided p | 0,0000062 |
| Guardrail A/B | 2,00% / 2,10% |
| Guardrail difference | +0,10 pp |
| Guardrail one-sided 95% upper | +0,43 pp |
| Guardrail non-inferiority p | Khoảng 0,023 |
| SRM chi-square | 0 |
| SRM p | 1 |

Đây là giá trị kỳ vọng theo phép tính lý thuyết, không phải output đã chạy tại thời điểm soạn bài.

### 11.4. Giảm sai lệch diễn giải

Code phân biệt:

- **Pooled SE** để kiểm equality \(H_0:\Delta=0\).
- **Unpooled SE** cho CI Wald đơn giản của risk difference.
- **One-sided upper bound** cho guardrail non-inferiority.
- **Chi-square SRM** để kiểm phân bổ, không dùng như kiểm định treatment effect.

Chọn và khóa phương pháp từ đầu. Nếu cần phân tích theo strata, cluster, covariate adjustment hoặc CUPED, không áp dụng thẳng công thức này mà phải xây estimator/variance phản ánh thiết kế.

## 12. R base: phân tích cùng bộ số liệu

### 12.1. Cỡ mẫu primary và guardrail

~~~r
p_a <- 0.10
p_b <- 0.12
p_bar <- (p_a + p_b)/2
delta <- p_b - p_a
alpha_primary <- 0.05
alpha_guard <- 0.05
power <- 0.80

z_primary <- qnorm(1 - alpha_primary/2)
z_power <- qnorm(power)

n_primary <- (
  (
    z_primary * sqrt(2*p_bar*(1-p_bar))
    + z_power * sqrt(p_a*(1-p_a)+p_b*(1-p_b))
  )^2
) / delta^2

p_guard <- 0.02
margin_guard <- 0.005
n_guard <- (
  2*p_guard*(1-p_guard)
  * (qnorm(1-alpha_guard)+z_power)^2
) / margin_guard^2

print(ceiling(n_primary))
print(ceiling(n_guard))
stopifnot(n_primary < 10000, n_guard < 10000)
~~~

### 12.2. Phân tích primary và guardrail

~~~r
n_a <- 10000
n_b <- 10000
converted_a <- 1000
converted_b <- 1200
failure_a <- 200
failure_b <- 210

rate_a <- converted_a/n_a
rate_b <- converted_b/n_b
delta_hat <- rate_b-rate_a
relative_lift <- delta_hat/rate_a

p_pool <- (converted_a+converted_b)/(n_a+n_b)
se_null <- sqrt(
  p_pool*(1-p_pool)*(1/n_a+1/n_b)
)
z_primary <- delta_hat/se_null
p_primary <- 2*pnorm(-abs(z_primary))

se_unpooled <- sqrt(
  rate_a*(1-rate_a)/n_a
  + rate_b*(1-rate_b)/n_b
)
ci <- delta_hat+c(-1,1)*qnorm(.975)*se_unpooled

g_a <- failure_a/n_a
g_b <- failure_b/n_b
g_diff <- g_b-g_a
g_margin <- 0.005
se_g <- sqrt(
  g_a*(1-g_a)/n_a
  + g_b*(1-g_b)/n_b
)
g_upper <- g_diff+qnorm(.95)*se_g
p_noninferiority <- pnorm((g_diff-g_margin)/se_g)

chi2_srm <- sum(
  (c(n_a,n_b)-c(10000,10000))^2/c(10000,10000)
)
p_srm <- pchisq(chi2_srm,df=1,lower.tail=FALSE)

print(list(
  primary_diff_pp=100*delta_hat,
  relative_lift_percent=100*relative_lift,
  primary_ci_pp=100*ci,
  primary_p=p_primary,
  guardrail_diff_pp=100*g_diff,
  guardrail_upper_pp=100*g_upper,
  guardrail_p=p_noninferiority,
  srm_p=p_srm
))

stopifnot(
  abs(delta_hat-0.02) < 1e-12,
  p_primary < 0.05,
  g_upper < g_margin,
  chi2_srm == 0
)
~~~

Giống ví dụ Python, đây là phép tính trên số liệu tổng hợp đã giả định. Trong một dự án thật, phải kiểm assignment/event-level data, số dòng, mất dữ liệu, source snapshot và quyền sử dụng dữ liệu trước khi xây báo cáo.

## 13. Tổ chức thực thi, giám sát và bàn giao

### 13.1. Các giai đoạn của dự án

| Giai đoạn | Việc phải hoàn tất | Điều kiện chuyển giai đoạn |
|---|---|---|
| **Discovery** | Câu hỏi, causal mechanism, phạm vi, event contract, MPE và rủi ro | Business/analytics owner duyệt mục tiêu |
| **Design** | Hypotheses, randomization unit, sample size cả primary/guardrail, analysis plan | Protocol được ký duyệt và version hóa |
| **Instrumentation** | Assignment, exposure, outcome, payment failure, timestamps | QA event đầy đủ, không double count |
| **Pre-launch QA** | A/A, SRM, assignment consistency, rollout control | Engineering/analytics sign-off |
| **Enrollment** | Randomize account, bảo đảm sticky arm, theo dõi quality/safety | Đạt target 10.000/arm theo protocol |
| **Follow-up** | Đợi 7 ngày cho account cuối cùng và ingestion lag | Watermark và completeness PASS |
| **Analysis** | Freeze snapshot; run pre-specified ITT, CI, guardrail, economics | Review data quality/statistics |
| **Decision** | Decision brief, approval, rollout/hold/stop | Chủ sở hữu quyết định chấp thuận |
| **Post-launch** | Canary rollout, monitor/rollback, ghi nhận tình huống mới | Không phát sinh critical harm ngoài ngưỡng |

Không có lý do nào để “mở khóa outcome” khi instrumentation chưa đạt QA. Có thể xem log vận hành để bảo đảm an toàn, nhưng **đọc kết quả primary giữa kỳ phải tuân thủ sequential plan**, không tùy ý.

### 13.2. Lịch thực hành minh họa

Giả sử:

- 500 account unique eligible mỗi ngày.
- Cần 20.000 account, dự kiến tuyển **40 ngày**.
- Follow-up của account cuối: **7 ngày**.
- Event ingestion buffer được chốt: **2 ngày**.

Theo giả định lưu lượng không đổi và không trùng lặp:

| Khoảng | Công việc |
|---|---|
| Trước ngày 1 | Ký duyệt protocol, sample size, owner, QA và rollback |
| Ngày 1–40 | Enrollment, chỉ xem quality/SRM/safety theo kế hoạch |
| Ngày 41–47 | Chờ cohort cuối đủ 7 ngày |
| Ngày 48–49 | Chờ ingestion buffer và xác nhận warehouse watermark |
| Sau khi data lock | Kiểm completeness, chạy analysis plan, review kết quả |
| Sau phê duyệt | Canary/rollout có giám sát hoặc quyết định giữ nguyên |

Đây là lịch mô tả quan hệ phụ thuộc, không phải dự báo SLA. Nếu lưu lượng giảm, nghỉ lễ, upstream trì hoãn hoặc có critical incident, lịch phải được điều chỉnh và ghi deviation.

### 13.3. Ai làm gì?

| Vai trò | Trách nhiệm |
|---|---|
| **Product owner** | Định nghĩa quyết định, MPE, phạm vi rollout và chi phí |
| **Analytics owner** | Estimand, power, analysis plan, QA, inference và memo |
| **Engineering** | Randomizer, sticky assignment, feature flag, event tracking, rollback |
| **Payments/Operations** | Định nghĩa severity, payment-failure guardrail và incident response |
| **Privacy/Data steward** | Dữ liệu cần thiết, pseudonymous IDs, retention, access và consent/policy |
| **Decision committee/approver** | Duyệt evidence và guardrails trước khi mở rộng |

Định nghĩa người thay thế khi owner vắng mặt. Một A/B test chạy 40 ngày không nên phụ thuộc duy nhất vào laptop hoặc kiến thức của một analyst.

### 13.4. Runbook khi gặp bất thường

**Nếu SRM fail:** dừng việc suy luận về treatment effect, kiểm eligibility, assignment logs, duplicate keys, traffic routing, app versions, time slices và exposure mismatch. Sửa nguyên nhân; cân nhắc có cần chạy lại một thử nghiệm mới hay không.

**Nếu missing outcomes khác theo arm:** kiểm event pipeline, feature behavior và chính sách imputation; không tự drop account. Lưu extent, nguyên nhân, ảnh hưởng lên estimand và bounds.

**Nếu critical safety event:** kích hoạt pause/rollback không cần chờ đủ sample hoặc p-value. Ghi điều tra và phạm vi affected users.

**Nếu guardrail CI chưa đủ hẹp:** không kết luận “an toàn”. Nếu chưa chạy đủ sample plan, tiếp tục theo protocol. Nếu đã đủ sample mà vẫn chưa đạt safety gate, giữ nguyên hoặc lập thử nghiệm mới; không đổi margin hậu nghiệm.

**Nếu winner về primary nhưng economics âm:** báo cáo cả hai, không dựa vào một số thống kê để che việc chi phí vượt lợi ích.

### 13.5. Dấu vết audit một thử nghiệm

Mỗi project nên lưu manifest:

~~~yaml
experiment_id: checkout_shortform_v1
protocol_version: "1.0"
assignment_unit: account
assignment_ratio:
  A: 0.5
  B: 0.5
primary_metric: confirmed_within_7d_itt
primary_alpha_two_sided: 0.05
primary_baseline: 0.10
primary_mde_absolute: 0.02
guardrail_metric: any_payment_failure_within_7d_itt
guardrail_margin_absolute: 0.005
guardrail_alpha_one_sided: 0.05
target_n_per_arm: 10000
outcome_window_days: 7
ingestion_buffer_days: 2
data_snapshot: "<immutable-snapshot-reference>"
analysis_commit: "<git-commit>"
run_status: "example-not-executed"
~~~

Đây là **manifest minh họa cho bài học**, không phải YAML metadata của bài và không phải kết quả thử nghiệm đã chạy. Trong triển khai thực, snapshot, commit, version, approvers và các thông số phải được ghi từ nguồn thật một cách tự động hoặc được phê duyệt.

## 14. Các biến thể thiết kế và phương pháp nâng cao

### 14.1. Khi cần cluster randomization

Nếu ảnh hưởng của treatment lan truyền trong household, đội nhóm hoặc marketplace, không thể giả định các account độc lập. Có thể randomize theo cluster (household, khu vực, nhóm cửa hàng), nhưng cần tính:

- ICC — mức tương quan outcome trong cùng cụm.
- Design effect và số cụm thực tế.
- Mức chênh kích thước cụm.
- Khả năng kiểm định/CI ở cấp cụm.
- Spillover giữa cụm.

Với các cụm có kích thước gần bằng \(m\), một xấp xỉ đơn giản:

\[
DE=1+(m-1)\rho,
\]

trong đó \(\rho\) là ICC. Ví dụ \(m=10\), \(\rho=0,02\):

\[
DE=1+9(0,02)=1,18.
\]

Về trực giác cần khoảng **18% nhiều quan sát hơn** để đạt precision tương đương trong trường hợp đơn giản này, nhưng thực tế còn phụ thuộc số cụm, variance và phân tích. Không dùng công thức người dùng độc lập nếu đã randomize cluster.

### 14.2. Marketplace interference và switchback

Trong hệ thống chia sẻ nguồn cung, treatment có thể thay đổi hành vi đối tác và ảnh hưởng cùng lúc cả hai arm; các account không độc lập. Một thiết kế switchback ngẫu nhiên hóa theo khung thời gian/khu vực có thể phù hợp hơn.

Khi đó:

- Randomization unit là geo×time block, không phải account.
- Cần xét carryover, seasonality, washout và time-of-week.
- Variance cần phản ánh số block độc lập và sự tương quan theo thời gian.
- Power và guardrail phải được tính lại, không chuyển nguyên 20.000-user plan.

Chọn thiết kế trước khi thực nghiệm dựa trên mechanism of interference.

### 14.3. CUPED và covariate adjustment

Nếu có pre-treatment metric liên quan outcome, có thể giảm variance bằng CUPED hoặc regression adjustment được xác định trước. Với \(Y\) là outcome và \(X\) là biến nền:

\[
Y_{\mathrm{adj}}
=Y-\theta(X-E[X]),\qquad
\theta\approx\frac{\mathrm{Cov}(Y,X)}{\mathrm{Var}(X)}.
\]

Không dùng covariate chịu ảnh hưởng của B (post-treatment) để “điều chỉnh” rồi diễn giải kết quả là ITT nguyên thủy. Cần cross-fitting hoặc phương pháp inference phù hợp nếu estimator/covariate selection phức tạp, và ghi analysis plan rõ.

### 14.4. Heterogeneous treatment effects

Sau khi phân tích overall, có thể kiểm effect theo platform, device, vùng hoặc nhóm mới/cũ. Nhưng:

- Phân tích subgroup cần đủ sample và điều chỉnh multiplicity nếu đưa ra khẳng định xác nhận.
- “Nhóm A có p<0,05, nhóm B p>0,05” **không chứng minh effect giữa hai nhóm khác nhau**; cần interaction test hoặc CI cho chênh lệch hai effect.
- Subgroup nhỏ có thể cho estimate không ổn định hoặc làm tăng rủi ro quyền riêng tư.
- Không thay đổi population rollout chỉ dựa trên một subgroup được phát hiện sau khi thử nhiều nhóm.

### 14.5. Noncompliance và exposure

Nếu nhiều người được assigned B nhưng không thấy giao diện do client cũ hoặc lỗi feature flag, ITT thường nhỏ hơn effect among exposed. Không tự chuyển sang phân tích exposed-only để làm p nhỏ hơn. Có thể định nghĩa instrumental-variable/complier analysis nếu các giả định mạnh được thỏa và đã lên kế hoạch, nhưng kết luận đó khác estimand ITT.

Exposure mismatch cần được xem như vấn đề implementation/QA, không chỉ là “lọc dữ liệu cho sạch”.

### 14.6. Tác động dài hạn và novelty effect

Một UI đổi mới có thể tăng conversion trong tuần đầu nhưng làm người dùng khó chịu hoặc tăng lỗi về sau. Primary 7-day outcome không chứng minh:

- Tác động retention sau ba tháng.
- Tác động supply/demand khi rollout toàn bộ.
- Không có novelty effect hoặc learning effect.
- Không có chi phí hỗ trợ tích lũy.

Nếu quyết định phụ thuộc dài hạn, cần holdout dài hơn, follow-up riêng hoặc kế hoạch kiểm sau rollout. Không nâng outcome dài hạn chưa được đo thành kết luận.

## 15. Sai lầm thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Chỉ nói “tăng 2%” | MDE thiếu đơn vị, lệch cỡ mẫu | Ghi +2 pp và +20% tương đối |
| Chọn sample theo số ngày | Power không rõ, dễ kết luận sớm | Tính từ baseline/MDE/alpha/power |
| Chỉ power primary | Guardrail không đủ precision | Tính cỡ mẫu safety riêng; lấy điều kiện lớn nhất |
| Dùng p>0,05 làm bằng chứng an toàn | Không loại trừ suy giảm lớn | Guardrail NI với margin và cận trên |
| Đổi margin vì CI không qua | Hậu nghiệm làm mất ý nghĩa quyết định | Chốt trước; thay đổi thì new protocol |
| Randomize theo session, đo theo user | Một user vào nhiều arm, sai SE | Sticky account assignment |
| Lọc exposed-only | Selection bias sau assignment | Báo ITT làm primary |
| Có 5 event/account đếm 5 user | Denominator/numerator sai | Deduplicate cấp account |
| Không đợi 7 ngày outcome | Censoring không đều | Data maturity gate |
| SRM fail nhưng bỏ qua | Có thể có lỗi randomizer/tracking | Điều tra và hoãn inference |
| Check SRM bằng exposed count | Exposure không ngẫu nhiên | Dùng assignment count |
| Dùng event time lẫn ingestion time | Late event bị đếm sai | Timestamp chuẩn và watermark |
| Không kiểm missingness theo arm | Bias ngay cả N lớn | QA gate, sensitivity |
| Peeking rồi dừng khi p<0,05 | Tăng Type I error | Fixed horizon hoặc sequential plan |
| Thử hàng chục subgroup rồi chọn nhóm đẹp | Multiplicity và p-hacking | Pre-specification và nhãn exploratory |
| Chọn kiểm định một phía sau khi thấy dấu | Inflate evidence | Chọn hướng trước |
| Lấy p-value làm xác suất B hiệu quả | Đảo điều kiện xác suất | Diễn giải theo null sampling distribution |
| Báo relative lift không báo absolute lift | Phóng đại ý nghĩa | Báo cả pp và % tương đối |
| Chỉ báo p không báo CI | Không thấy uncertainty/magnitude | Estimate + CI + assumptions |
| Dữ liệu bị interference | SUTVA vi phạm | Cluster/geo/switchback phù hợp |
| CUPED dùng biến post-treatment | Có thể gây bias | Chỉ pre-treatment covariates |
| Kết luận p khác nhau là interaction | Sai logic subgroup | Kiểm trực tiếp effect difference |
| Không tính net contribution | Conversion tăng nhưng kinh tế xấu | Margin, cost, refunds, guardrail |
| Không có critical stop rule | Có thể gây hại khi chờ đủ N | Safety playbook và owner |
| Mô tả “chắc chắn an toàn” | Hiệu ứng hiếm chưa đo | Nêu giới hạn precision và follow-up |
| Không giữ assignment snapshot/version | Không tái lập phân tích | Manifest, QA, code/config lock |
| Không có rollback | Rủi ro sau khi rollout | Canary, monitor và rollback trigger |

## 16. Bộ artifact cần nộp cho dự án thực hành

Một dự án tốt không chỉ nộp notebook có p-value. Tập artifact gợi ý:

1. **Problem brief:** một trang mô tả quyết định, expected mechanism, users chịu tác động, constraints.
2. **Metric dictionary:** numerator/denominator, grain, timestamps, window và guardrail definitions.
3. **Experiment protocol:** eligibility, unit, assignment ratio, feature versions, sample size, alpha/power, stopping rule.
4. **Power sheet/notebook:** công thức cho primary và guardrail, giả định, sensitivity theo baseline/MDE.
5. **Instrumentation QA:** assignment uniqueness, SRM, event dedup, exposure consistency, completeness, watermark.
6. **Analysis code:** SQL tạo user-level ITT flags và Python/R để tính estimate/CI/tests.
7. **Analysis manifest:** code version, source snapshot/hash, event schema, randomization config và run ID.
8. **Decision memo:** hiệu ứng, CI, guardrail, economics, limitations, recommendation và approvers.
9. **Runbook:** khi SRM/tracking/safety fail phải làm gì, ai được pause/rollback.
10. **Post-test monitoring plan:** canary rollout, adverse event checks, retention horizon và mốc review.

### 16.1. Tiêu chí đánh giá một bài nộp

| Tiêu chí | Chưa đạt | Đạt yêu cầu |
|---|---|---|
| Hypothesis/estimand | Chỉ nêu “B tốt hơn” | Nêu population, assignment, outcome, estimand, H₀/H₁ |
| Cỡ mẫu | Theo cảm tính | Tính từ baseline, MDE, alpha, power và guardrail |
| Guardrail | Chỉ có tên metric | Có denominator, margin, inference, safety action |
| Randomization | Không rõ unit | Account-level hoặc giải thích cluster/interference |
| Data QA | Chỉ so conversion | SRM, uniqueness, mature window, missingness |
| Analysis | Chỉ p-value | ITT, absolute/relative effect, CI, test và uncertainty |
| Decision | “p<0,05, ship” | Có điều kiện, economics, owners, rollback |
| Reproducibility | Notebook không rõ snapshot | Có code/config/data version và readme |

### 16.2. Gợi ý bố cục báo cáo cuối

~~~text
01. Decision question and owner
02. Experiment design, eligibility and randomization
03. Pre-registered metrics, sample size and stop rules
04. Assignment/event quality checks and SRM
05. Primary ITT effect with CI and p-value
06. Guardrail risk difference with non-inferiority upper bound
07. Secondary/exploratory findings with multiplicity context
08. Net contribution and operational impacts
09. Limitations, assumptions, missingness and heterogeneity
10. Recommendation, rollout gates and monitoring plan
~~~

Nêu rõ kết quả nào là giả định minh họa, kết quả nào quan sát thực, và kết luận nào chỉ mang tính khám phá. Trong dự án thực tế, người duyệt cần có thể truy về input snapshot và analysis plan để kiểm chứng.

## 17. Bài tập dự án tự luyện

Các bài dưới đây sử dụng chung bộ số liệu **giả định** đã trình bày ở mục 1 và mục 8, trừ khi đề nêu một biến thể riêng. Hãy làm trước khi đọc đáp án ở mục 18.

### Bài 1 — Viết giả thuyết và estimand

Viết \(H_0\), \(H_1\) và causal estimand cho thử nghiệm giao diện B. Vì sao mẫu số ITT cần bao gồm account assigned nhưng không exposed?

### Bài 2 — MDE tuyệt đối và tương đối

Control baseline là 10%. Treatment mục tiêu 12%. Hãy tính MDE theo điểm phần trăm và phần trăm tương đối. Vì sao “tăng 2%” là cách viết chưa đủ?

### Bài 3 — Tính cỡ mẫu primary

Với \(p_A=0,10\), \(p_B=0,12\), \(\alpha=0,05\) hai phía và power 80%, hãy dùng công thức normal approximation ở mục 4 để ước lượng số người mỗi nhánh. Có nên lấy đúng 1.000 người/nhánh vì dễ tuyển không?

### Bài 4 — Guardrail quyết định cỡ mẫu

Payment-failure baseline là 2%, margin +0,5 pp, alpha một phía 5%, power 80% và effect thật giả định bằng 0. Hãy ước lượng cỡ mẫu non-inferiority và so với cỡ mẫu primary. Cỡ mẫu cuối nên chọn thế nào nếu rollout phải chứng minh cả hai điều kiện?

### Bài 5 — Thời gian chạy và data maturity

Nếu có trung bình 500 account unique đủ điều kiện/ngày, cần 20.000 assignment, outcome window là 7 ngày và ingestion buffer là 2 ngày. Tính thời gian tuyển mẫu và thời điểm sớm nhất có thể khóa dữ liệu trong mô hình giả định.

### Bài 6 — Tính conversion và lift

Nhóm A có 1.000/10.000 xác nhận, B có 1.200/10.000. Tính conversion từng arm, absolute uplift, relative uplift và số xác nhận tăng thêm trên 10.000 account B theo control counterfactual.

### Bài 7 — Kiểm định z primary

Dùng pooled proportion và standard error của hai nhóm 10.000 account, tính z-statistic và p-value hai phía xấp xỉ. Diễn giải p-value đúng.

### Bài 8 — Confidence interval

Dùng unpooled SE và critical value 1,96, tính khoảng tin cậy 95% cho chênh lệch conversion. Giải thích vì sao CI hữu ích hơn chỉ báo p-value.

### Bài 9 — Guardrail non-inferiority

Control có 200/10.000 người gặp lỗi thanh toán, treatment có 210/10.000. Tính chênh lệch, SE và cận trên một phía 95%. Với margin +0,5 pp, guardrail có đạt không?

### Bài 10 — Một trường hợp guardrail chưa đủ mẫu

Biến thể: chỉ có 4.000 account mỗi arm, control 80 người gặp lỗi và treatment 84 người gặp lỗi. Ước tính cận trên một phía 95% cho chênh lệch lỗi. Có thể gọi “an toàn” khi kiểm định equality không có ý nghĩa không?

### Bài 11 — Sample ratio mismatch

Kế hoạch 50:50 cho 20.000 account, nhưng assignment thực là A 10.300, B 9.700. Tính \(\chi^2\) SRM và nêu ba nguyên nhân cần kiểm.

### Bài 12 — Phòng tránh fan-out

Một account có ba sự kiện xác nhận hợp lệ trong 7 ngày. Nếu mục tiêu là binary per-user outcome, numerator có tăng 3 không? Vì sao join trực tiếp assignment–events dễ gây sai?

### Bài 13 — ITT, exposure và selection bias

Trong 10.000 assigned B chỉ 7.000 người thực sự thấy giao diện. Analyst đề xuất bỏ 3.000 người còn lại để “đo effect thật”. Hãy giải thích vấn đề và đề xuất estimand chính.

### Bài 14 — Optional stopping

Trial theo fixed sample 10.000/arm nhưng nhóm xem primary p mỗi ngày và muốn dừng khi p<0,05 ở mốc 4.000/arm. Vì sao điều này làm hỏng test plan nếu không có sequential design?

### Bài 15 — Missingness theo arm

Tracking outcome thiếu 1% ở A và 8% ở B. Có nên drop account thiếu rồi tính conversion trên phần còn lại? Nêu phương án xử lý.

### Bài 16 — Multiplicity và subgroup

Nhóm xem 20 segment độc lập, tất cả H₀ đúng, mỗi test có alpha 0,05. Xác suất có ít nhất một false positive là bao nhiêu? Nếu một subgroup có p<0,05 và subgroup khác không có, có chứng minh treatment effect của chúng khác nhau không?

### Bài 17 — Cluster design effect

Giả sử randomization thực tế ở cluster 10 account với ICC 0,02. Tính design effect xấp xỉ. Vì sao không còn dùng nguyên sample/SE của account-level independent test?

### Bài 18 — Unit economics

Với 200 xác nhận tăng thêm trên 10.000 account B, contribution margin 150.000 VND mỗi xác nhận và chi phí áp dụng B là 10.000.000 VND, hãy tính gross incremental contribution và net incremental contribution minh họa. Còn rủi ro gì chưa nằm trong phép tính?

### Bài 19 — Phát hiện một kết luận sai

Một báo cáo viết: “p=0,000006 chứng minh 99,9994% khả năng B tốt hơn. Payment failure không khác đáng kể nên B an toàn. Ship ngay.” Hãy chỉ ra ít nhất bốn vấn đề và viết lại câu kết luận.

### Bài 20 — Bàn giao dự án

Liệt kê ít nhất tám artifact/kiểm tra cần bàn giao để nhóm khác có thể tái lập quyết định. Phân biệt kết quả nào là exploratory, kết quả nào được xác nhận theo protocol.

## 18. Lời giải và tự đối chiếu

<details>
<summary>Mở đáp án sau khi tự giải</summary>

**Bài 1 — Hypothesis và estimand.**

\[
H_0:p_B-p_A=0,\qquad H_1:p_B-p_A\neq0.
\]

Estimand là chênh lệch xác suất xác nhận trong 7 ngày khi **assigned** B thay vì A trên population đủ điều kiện. ITT giữ tất cả account assigned để bảo toàn sự so sánh do randomization tạo ra; exposure phụ thuộc hành vi có thể là biến sau treatment và việc lọc exposed-only gây selection bias.

**Bài 2 — MDE.**

\[
12\%-10\%=2\text{ điểm phần trăm};
\quad(12-10)/10=20\%\text{ tương đối}.
\]

“Tăng 2%” không rõ tuyệt đối hay tương đối. Nếu tăng 2% tương đối từ baseline 10%, mục tiêu chỉ là 10,2%, tức +0,2 điểm phần trăm, nhỏ gấp 10 lần về độ chênh tuyệt đối và đòi hỏi sample khác nhiều.

**Bài 3 — Cỡ mẫu primary.**

Thế \(p_A=0,10\), \(p_B=0,12\), z hai phía 1,96 và z power khoảng 0,842 vào công thức mục 4 cho **khoảng 3.840/arm**. Chọn **4.000/arm** là mức làm tròn thực hành cho primary. Không chọn 1.000/arm chỉ vì thuận tiện: power sẽ thấp hơn thiết kế và negative result khó diễn giải.

**Bài 4 — Guardrail.**

Với \(p_g=0,02\), \(m=0,005\), z một phía 1,645 và z power 0,842:

\[
n_g\approx
\frac{2(0,02)(0,98)(1,645+0,842)^2}{0,005^2}
\approx 9.700/\text{arm}.
\]

Chọn **10.000/arm**, tổng 20.000, vì lớn hơn cỡ mẫu primary. Đây là approximation dưới giả định effect guardrail thật bằng 0 và account độc lập. Nếu thay đổi giả định hoặc thiết kế, tính lại.

**Bài 5 — Thời gian.**

\[
20.000/500=40\text{ ngày tuyển mẫu}.
\]

Theo timeline mô tả, thêm 7 ngày cho account cuối và 2 ngày ingestion → khoảng **49 ngày** từ bắt đầu đến dữ liệu mature. Không thể chốt ngay khi đủ 20.000 account.

**Bài 6 — Conversion.**

- A = \(1.000/10.000=10\%\).
- B = \(1.200/10.000=12\%\).
- Absolute lift = **+2,00 pp**.
- Relative lift = \((12-10)/10=20\%\).
- Trên 10.000 assigned B, số xác nhận tăng thêm so với mức kỳ vọng dưới A = \(10.000(0,12-0,10)=200\).

**Bài 7 — Z-test.**

\[
\hat p=(1.000+1.200)/20.000=0,11,
\qquad
SE_0=\sqrt{0,11(0,89)(1/10.000+1/10.000)}
\approx0,004425.
\]

\[
z=0,02/0,004425\approx4,52.
\]

p-value hai phía xấp xỉ **0,0000062**. Diễn giải: nếu H₀ tỷ lệ bằng nhau và assumptions đúng, test statistic có trị tuyệt đối ít nhất như quan sát rất hiếm; không phải xác suất H₀ đúng.

**Bài 8 — CI.**

\[
SE=\sqrt{\frac{0,10(0,90)}{10.000}
+\frac{0,12(0,88)}{10.000}}
\approx0,004423,
\]

\[
0,02\pm1,96(0,004423)
\approx[0,0113;0,0287].
\]

CI 95% xấp xỉ **[+1,13; +2,87] pp** cho biết range hiệu ứng tương thích theo mô hình và precision, giúp so với MPE.

**Bài 9 — Guardrail.**

Control 2,00%, treatment 2,10%, chênh lệch \(\hat\Delta_g=0,001=+0,10\) pp.

\[
SE_g=\sqrt{\frac{0,020(0,980)+0,021(0,979)}{10.000}}
\approx0,002004.
\]

\[
U_g=0,001+1,645(0,002004)
\approx0,00430=+0,43\text{ pp}.
\]

Vì +0,43 pp thấp hơn margin +0,50 pp, đạt non-inferiority theo phương pháp một phía đã định trước. Estimate point vẫn cho thấy lỗi tăng +0,10 pp.

**Bài 10 — Guardrail thiếu mẫu.**

Control \(80/4.000=2,00\%\); treatment \(84/4.000=2,10\%\); difference +0,10 pp.

\[
SE\approx\sqrt{
\frac{0,020(0,980)+0,021(0,979)}{4.000}
}\approx0,003169.
\]

Upper một phía 95%:

\[
0,001+1,645(0,003169)
\approx0,00621
=+0,62\text{ pp}.
\]

Cận trên **vượt margin +0,50 pp**, nên không chứng minh non-inferiority. P-value equality lớn không có nghĩa guardrail an toàn.

**Bài 11 — SRM.**

Expected A=B=10.000:

\[
\chi^2=\frac{300^2}{10.000}
+\frac{(-300)^2}{10.000}=18.
\]

p với df=1 khoảng \(2,2\times10^{-5}\). Kiểm randomization config, eligibility/filter theo arm, assignment logging, duplicate account, traffic routing, app version và thời điểm enrollment. Hoãn phân tích efficacy đến khi hiểu nguyên nhân.

**Bài 12 — Fan-out.**

Binary per-user outcome = 1 nếu account có ít nhất một xác nhận; ba event vẫn tính **một** converter. Join raw events có thể tạo ba dòng cho một account và làm sai COUNT(*). Dùng dedup user-level hoặc SQL EXISTS; kiểm riêng contract event IDs.

**Bài 13 — ITT/exposure.**

Không loại 3.000 người chưa exposed khỏi primary. Việc exposure có thể liên quan thiết bị, nhu cầu hoặc tình trạng lỗi; lọc sau assignment gây selection bias. Primary estimand vẫn là ITT trên mọi account assigned; báo exposure/compliance rate riêng và điều tra instrumentation. Phân tích per-protocol chỉ là bổ sung với giả định/hạn chế rõ.

**Bài 14 — Optional stopping.**

Kiểm primary p mỗi ngày và dừng khi p nhỏ không còn là test fixed horizon với alpha 0,05; nhiều cơ hội dừng làm tăng Type I error. Nếu cần quyết định sớm, phải có sequential boundary/alpha-spending và analysis plan từ trước. Critical safety stop vẫn được phép theo playbook riêng vì mục tiêu bảo vệ người dùng.

**Bài 15 — Missingness.**

Không drop ngay vì arm B thiếu nhiều hơn (8% so với 1%), rất có thể selection/measurement bias. Kiểm log client, platform, event ingestion và tính chất missing; sửa tracking nếu có thể, hoãn kết luận và làm sensitivity/bounding analysis đã định trước. Nếu không khôi phục được, không tuyên bố causal estimate đáng tin một cách vô điều kiện.

**Bài 16 — Multiplicity/subgroup.**

\[
P(\geq1\text{ false positive})
=1-0,95^{20}\approx0,6415=64,15\%.
\]

Điều này giả định 20 test độc lập và tất cả H₀ đúng. Việc subgroup X có p nhỏ và subgroup Y có p lớn **không** trực tiếp chứng minh treatment effects khác nhau; cần test interaction/chênh lệch hai effect và điều chỉnh multiplicity nếu đưa ra khẳng định.

**Bài 17 — Cluster design effect.**

\[
DE=1+(10-1)(0,02)=1,18.
\]

Các account trong cluster tương quan nên effective sample nhỏ hơn số account độc lập cùng kích thước. Cần tính lại sample và dùng phương pháp cluster-aware, không giữ SE độc lập và coi mọi event/account là unit ngẫu nhiên hóa.

**Bài 18 — Unit economics.**

Gross incremental contribution \(=200\times150.000=30.000.000\) VND. Net minh họa \(=30.000.000-10.000.000=\boxed{20.000.000\text{ VND}}\). Chưa có uncertainty của margin, refund/chi phí rủi ro, supply constraints, heterogeneity, long-term retention và guardrails ngoài payment failure.

**Bài 19 — Sửa kết luận sai.**

Vấn đề:

1. P-value không phải xác suất B hiệu quả hay H₀ sai.
2. “Payment failure không khác đáng kể” không chứng minh an toàn.
3. Chưa báo effect size, CI, sample, exposure/missingness và SRM.
4. Chưa xem margin non-inferiority, critical safety, economics và rollout risk.
5. Không nên ship ngay chỉ từ thống kê.

Viết lại: “Trong số liệu giả lập, ITT conversion tăng +2,00 pp (CI 95% xấp xỉ +1,13 đến +2,87 pp), có bằng chứng thống kê chống H₀ tỷ lệ bằng nhau. Cận trên một phía của chênh lệch payment failure khoảng +0,43 pp, thấp hơn margin +0,50 pp theo protocol. Cân nhắc rollout có kiểm soát **sau** khi QA, safety, economics và approvers xác nhận.”

**Bài 20 — Bàn giao.**

Nên có: problem brief; metric dictionary; assignment/eligibility protocol; sample size calculation cho primary và guardrail; SRM/event QA; frozen analysis plan; SQL tạo user flags; Python/R inference; snapshot/manifest và code version; decision memo; incident/rollback runbook; post-launch monitoring. Primary và guardrail formal được phân tích theo protocol là confirmatory trong giới hạn thiết kế; subgroup, metric bổ sung không pre-register hoặc post-hoc models phải ghi nhãn exploratory và xác nhận bằng nghiên cứu tiếp.

</details>

## 19. Phân tích độ nhạy của thiết kế và giới hạn suy luận

### 19.1. MDE nhỏ hơn có thể làm tăng sample rất mạnh

Trong công thức hai tỷ lệ, nếu xác suất baseline không đổi nhiều thì:

\[
n\propto\frac{1}{\delta^2}.
\]

Do đó, khi muốn phát hiện effect chỉ bằng **một nửa** MDE ban đầu, cỡ mẫu có thể tăng **khoảng bốn lần**, chứ không chỉ gấp đôi. Ví dụ từ +2 pp xuống +1 pp ở baseline gần 10% sẽ cần xấp xỉ vài lần sample lớn hơn; phải tính chính xác với các tỷ lệ mới.

### 19.2. Margin guardrail nhỏ hơn có giá

Giữ nguyên các giả định khác, xấp xỉ cỡ mẫu non-inferiority cho guardrail cũng tỷ lệ nghịch với bình phương margin:

\[
n_g\propto\frac1{m_g^2}.
\]

Nếu giảm mức tăng lỗi cho phép từ +0,5 pp xuống +0,25 pp, cỡ mẫu guardrail xấp xỉ **gấp bốn lần** (từ gần 9.700 lên gần 38.800 mỗi nhánh), nếu effect thật giả định bằng 0 và cấu trúc variance không đổi nhiều. Giảm margin có thể cần thiết về mặt an toàn, nhưng phải đánh giá traffic và duration khả thi.

### 19.3. Baseline ước lượng không chắc chắn

Baseline 10% hoặc payment-failure 2% có thể khác do:

- Thị trường và thiết bị khác nhau.
- Ngày trong tuần và mùa vụ.
- Thay đổi nguồn traffic.
- Ra mắt tính năng khác.
- Tracking và event definition thay đổi.

Nên tính power ở vài kịch bản baseline, không chỉ một giá trị trung bình. Đừng chọn giả định có sample thấp nhất chỉ vì dễ triển khai. Nếu baseline không ổn định, cân nhắc re-estimation đã định trước với phương pháp giữ Type I error phù hợp, hoặc tăng buffer hợp lý.

### 19.4. Độ nhạy với kết quả guardrail thật

Cỡ mẫu 9.700/nhánh ở mục 4 được tính với **giả định hiệu ứng guardrail thật bằng 0**. Nếu lỗi thực tế tăng gần +0,5 pp, khả năng chứng minh non-inferiority sẽ thấp; đó là điều hợp lý vì tình huống ấy nằm sát mức tổn hại không chấp nhận được.

Không được tăng sample hoặc đổi margin sau khi đã thấy effect bất lợi chỉ để “ép” kết luận an toàn. Cần phân biệt:

- **Không đủ độ chính xác**: interval quá rộng, có thể cần thêm dữ liệu theo kế hoạch hợp lệ.
- **Có dấu hiệu tổn hại**: estimate và incident pattern cho thấy cần giảm traffic/điều tra.
- **Vi phạm safety rule**: dừng theo quy trình, không chờ đạt significance.

### 19.5. Cần thận trọng khi ngoại suy

ITT result từ eligible account trong kỳ thử nghiệm phản ánh population và cơ chế assignment đó. Trước rollout rộng cần đánh giá:

- Người dùng mới so với người dùng cũ.
- Platform/market chưa được đưa vào experiment.
- Sự thay đổi lưu lượng và mức tải.
- Learning effect và novelty effect.
- Interaction với marketing, hỗ trợ, payment providers hoặc nguồn cung.
- Các outcomes dài hạn chưa được quan sát.

Không ngoại suy cơ học từ 10.000 account B sang hàng triệu người và khẳng định mọi hiệu ứng cùng tỷ lệ.

## 20. Checklist nghiệm thu dự án trước khi kết luận

### A. Câu hỏi và thiết kế

- [ ] Decision question gắn với một chủ sở hữu cụ thể.
- [ ] H₀, H₁, estimand và population được mô tả rõ.
- [ ] Unit randomization khớp causal mechanism; kiểm interference.
- [ ] Treatment/control version và eligibility được chốt trước.
- [ ] Assignment sticky 50:50, log immutable và có feature rollback.
- [ ] Primary được định nghĩa là **confirmed within 7 days per assigned account**.
- [ ] MDE được ghi rõ **+2 pp** (10% → 12%), không nhầm +2% tương đối.
- [ ] MPE được tính từ economics và chốt **riêng** với MDE.

### B. Cỡ mẫu và lịch

- [ ] Baseline primary 10% có nguồn và được kiểm sensitivity.
- [ ] Primary sample khoảng 3.840/arm tại power 80%, alpha hai phía 5%.
- [ ] Guardrail baseline 2%, margin +0,5 pp và alpha một phía 5% được duyệt.
- [ ] Non-inferiority power calculation cho guardrail khoảng 9.700/arm.
- [ ] Final target là **10.000/arm = 20.000 account** nếu cả hai gate là bắt buộc.
- [ ] Cửa sổ outcome 7 ngày và ingestion buffer 2 ngày được ghi.
- [ ] Traffic dự báo 500 account unique/ngày → khoảng 40 ngày enrollment.
- [ ] Không khóa dữ liệu trước khi account cuối có 7 ngày outcome và dữ liệu source đầy đủ.
- [ ] Không áp dụng stopping tùy ý khi không có sequential plan.

### C. Data quality

- [ ] Assignment đúng một account–experiment, không có dual arm.
- [ ] SRM kiểm trên assignment count và không có dấu hiệu đáng ngờ.
- [ ] Event ID dedup; outcome tính binary per-user.
- [ ] Missingness được đo theo arm và source.
- [ ] Timestamp UTC, time origin và 7-day window thống nhất.
- [ ] Exposure và assignment được phân biệt, không lọc exposed-only khỏi ITT.
- [ ] Safety data và guardrail có coverage.
- [ ] Snapshot, watermark, code và metric version được lưu.

### D. Phân tích và kết luận

- [ ] A 1.000/10.000 = 10%; B 1.200/10.000 = 12%.
- [ ] Primary absolute lift **+2,00 pp**, relative **+20%**.
- [ ] Primary z khoảng 4,52; two-sided p khoảng \(6,2\times10^{-6}\).
- [ ] CI 95% primary xấp xỉ **[+1,13; +2,87] pp**.
- [ ] Guardrail A 200/10.000 = 2%; B 210/10.000 = 2,1%.
- [ ] Guardrail estimate **+0,10 pp**; upper bound một phía 95% **+0,43 pp**.
- [ ] Guardrail margin **+0,50 pp**; chỉ kết luận non-inferiority theo rule đã định.
- [ ] Không diễn giải p-value là xác suất giả thuyết đúng.
- [ ] Chỉ kết luận causal cho population/assignment và giả định phù hợp.
- [ ] Metric exploratory được gắn nhãn, không dùng subgroup p-value để chọn “winner”.

### E. Quyết định và vận hành

- [ ] Có decision brief nêu estimate, interval, guardrail và missingness.
- [ ] Unit economics, chi phí, privacy và khả năng rollback đã được review.
- [ ] Critical incidents được đánh giá riêng, không đợi p-value.
- [ ] Product/Analytics/Payments/Engineering owners đã ký duyệt tương ứng.
- [ ] Có kế hoạch canary, monitoring và stop/rollback threshold.
- [ ] Limitations về interference, generalizability, long-term outcomes được nêu.
- [ ] Có manifest và artifact để người khác tái lập phép tính.
- [ ] **STEP 4 chỉ hoàn thành phần viết Knowledge; vòng Content QA STEP 6 chưa được thực hiện.**

## Ghi nhớ

Một **A/B test đáng tin** bắt đầu từ câu hỏi quyết định, không bắt đầu từ dashboard có hai màu. Hãy xác định population, account-level assignment, ITT estimand, primary outcome và guardrail trước khi chạy. Cỡ mẫu phải được tính cho cả mục tiêu hiệu quả và điều kiện an toàn: trong ví dụ giả định, conversion 10% → 12% đòi hỏi khoảng **3.840 account/nhánh**, nhưng guardrail lỗi thanh toán baseline 2% với margin +0,5 pp đòi hỏi khoảng **9.700/nhánh**; vì vậy chọn **10.000/nhánh**. Với số liệu minh họa, B tăng conversion **+2,00 điểm phần trăm** (CI 95% khoảng **+1,13 đến +2,87 pp**) và cận trên một phía của thay đổi lỗi thanh toán là **+0,43 pp**, dưới margin +0,5 pp. Kết quả đó chỉ ủng hộ **cân nhắc rollout có kiểm soát**, sau khi SRM/tracking/guardrails, unit economics và safety review đều đạt. Không dùng p-value làm xác suất giả thuyết đúng, không đánh đồng MDE với MPE, và không dùng “không có ý nghĩa thống kê” để chứng minh không có tổn hại. Trong **DATA_ANALYTICS**, kế hoạch phân tích được định trước, dữ liệu có thể truy vết và một recommendation nêu rõ điều kiện mới làm thử nghiệm thực sự hữu ích cho quyết định kinh doanh.
