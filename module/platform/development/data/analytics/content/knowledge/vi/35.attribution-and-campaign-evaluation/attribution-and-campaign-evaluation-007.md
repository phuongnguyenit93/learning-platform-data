# Kiểm tra mùa vụ, thay đổi ngân sách và xu hướng trước chiến dịch

> **Ý chính:** Một đường bookings, doanh thu hoặc conversion tăng sau ngày mở chiến dịch **không đủ để nói chiến dịch tạo ra mức tăng đó**. Trước khi quy gán tác động, phải kiểm tra **mùa vụ/ngày trong tuần, biến động ngân sách và phân phối kênh, xu hướng đã tồn tại trước chiến dịch**, đồng thời giữ nhất quán thời gian quan sát, sự kiện, quần thể và nguồn đo lường. Các kiểm tra này giúp nhận diện những cách giải thích thay thế và đánh giá mức tin cậy của phương pháp, **không tự biến quan sát thành kết luận nhân quả**.

Bài thuộc chương **Quy gán và đánh giá chiến dịch** trong module **DATA_ANALYTICS**. Theo phạm vi module, ta chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Ở đây, trọng tâm là làm một **pre-campaign diagnostic** có thể kiểm toán trước khi ước lượng tác động.

**Mục tiêu học tập:** Sau bài, bạn có thể:

1. Phân biệt **biến động quan sát được**, **quy gán theo điểm chạm (attribution)** và **tác động nhân quả/incrementality**.
2. Chốt `t_0`, cửa sổ trước/sau, chỉ số kết quả, ngân sách và quần thể so sánh.
3. Phát hiện **mùa vụ theo ngày/tuần/tháng**, sự kiện lịch và độ dài ngày quan sát khác nhau; hiểu khi nào dữ liệu chưa đủ để ước lượng seasonality.
4. Kiểm tra thay đổi **tổng ngân sách, ngân sách theo kênh, spend pacing, cost per outcome và lag/adstock** mà không gọi ratio thô là ROI nhân quả.
5. So sánh **xu hướng trước chiến dịch** của treatment/control, phát hiện rủi ro vi phạm **parallel trends**, dùng placebo/negative control/đồ thị lead-event hợp lý.
6. Tính một ví dụ hai thị trường: raw before–after, difference-in-differences (DiD) đơn giản và điều chỉnh minh họa cho **pretrend khác nhau**; giải thích vì sao vẫn **chưa phải causal lift**.
7. Tái hiện bằng **Python/pandas**, **R**, SQL và bài tập có đáp án; xây checklist trước khi khuyến nghị tăng ngân sách.

**Tất cả thị trường, số booking, chi phí và tuần trong bài đều là dữ liệu giả định phục vụ học tập**. Không sử dụng chúng để mô tả khách hàng hay hoạt động thực. Chi phí trong bảng chính tính bằng **triệu VND/tuần** và số booking là **booking completed được backend xác nhận trong tuần**, không phải số lần click hay số conversion tự báo từ nền tảng quảng cáo.

## 1. Vì sao kiểm tra tiền đề quan trọng hơn một biểu đồ “tăng trưởng đẹp”?

Giả sử ứng dụng cho thuê triển khai một chiến dịch mới tại **thị trường A** vào **thứ Hai 28/09/2026**, trong khi **thị trường B** chưa triển khai. Sau bốn tuần, bookings tại A tăng rõ rệt.

Có ít nhất sáu cách giải thích khác nhau:

1. **Chiến dịch hiệu quả:** quảng cáo/thông điệp thực sự mang thêm booking.
2. **Xu hướng sẵn có:** A đã tăng nhanh hơn B **trước** ngày triển khai.
3. **Mùa vụ:** nhu cầu thuê/tìm nhà thường tăng vào các tuần đầu tháng hoặc giai đoạn chuyển chỗ ở.
4. **Ngân sách:** A tăng tổng chi marketing mạnh, nên số booking tăng có thể do thêm media exposure chứ không phải nội dung sáng tạo.
5. **Thay đổi sản phẩm hay thị trường:** inventory, giá, phí, checkout, thanh toán hoặc nguồn cầu thay đổi đồng thời.
6. **Đo lường:** tracking/attribution window hoặc độ trễ xác nhận booking thay đổi.

Không thể loại các giả thuyết này bằng công thức `post-pre`. Cần một lịch sử phù hợp, nhóm so sánh có lý do lựa chọn và các kiểm tra tính tương đồng/độ ổn định.

### 1.1. Ba khái niệm cần tách

| Phát biểu | Loại kết quả | Điều dữ liệu cần chứng minh |
|---|---|---|
| “Book­ings A tăng sau 28/09” | **Quan sát trước–sau** | Đếm sự kiện, cùng định nghĩa và cửa sổ |
| “Nền tảng ads ghi công 200 bookings” | **Attribution theo quy tắc** | Window, last/first-touch, dedup, cross-device, backend |
| “Chiến dịch tạo thêm 200 bookings” | **Incrementality/nhân quả** | Counterfactual có căn cứ: thí nghiệm hoặc thiết kế nhận diện |

Attribution trả lời **được ghi công theo quy tắc nào**; incrementality hỏi **nếu không triển khai thì kết quả sẽ ra sao**. Hai câu hỏi khác nhau, dù đều dùng từ “đánh giá chiến dịch”.

## 2. Khóa câu hỏi, estimand, cohort và lịch quan sát

Trong ví dụ chính:

- **Can thiệp:** gói chiến dịch marketing mới bắt đầu ở thị trường A ngày **28/09/2026**. Đồng thời có thay đổi mức chi ngân sách — đây là một **co-intervention có thật trong thiết kế giả định**.
- **Comparison:** thị trường B chưa chạy **gói chiến dịch mới** này, nhưng chi marketing thông thường của B **cũng có biến động**. Do đó B không phải “không có marketing”.
- **Outcome chính:** số **completed bookings** của khách ở mỗi thị trường trong từng tuần, lấy theo `completed_at` backend.
- **Grain:** một `market_id × week_start_local`; mỗi booking có một ID và đúng một market theo quy tắc đã chốt.
- **Tuần:** `[Monday\ 00{:}00,\ next\ Monday\ 00{:}00)`, cùng timezone **Asia/Ho_Chi_Minh**.
- **Trước chiến dịch:** tám tuần từ **03/08/2026** đến hết **27/09/2026**.
- **Trong chiến dịch:** bốn tuần từ **28/09/2026** đến hết **25/10/2026**.
- **Snapshot số liệu:** ví dụ đã hoàn tất kiểm tra trạng thái booking, retry và late ingestion theo một mốc báo cáo nhất quán (giả định **01/11/2026 00:00 +07**). Nếu backend còn cập nhật trạng thái sau đó, phải nêu quy tắc **as-of** hoặc bản restated.
- **Chi phí:** tổng **acquisition marketing spend** theo thị trường/tuần, triệu VND, không chỉ ngân sách riêng cho creative mới.

**Câu hỏi mô tả:** “Sau khi triển khai, số booking và chi ngân sách của A thay đổi thế nào, so với lịch sử A và cùng thời kỳ ở B?”

**Câu hỏi nhân quả:** “So với trạng thái A **nếu không triển khai gói chiến dịch**, kết quả thay đổi bao nhiêu?” Câu này **chưa thể trả lời chắc chắn** chỉ bằng bảng quan sát nếu xu hướng, ngân sách, nhu cầu và các thay đổi khác chưa được kiểm soát bằng thiết kế đáng tin.

### 2.1. Không chọn `t_0` theo lúc đường tăng

Ngày mở chiến dịch, nhóm được tiếp cận, KPI chính và attribution window nên **được chốt trước khi xem hậu kỳ**. Nếu chọn lại ngày bắt đầu thành mốc booking đột nhiên tăng, ước lượng trước–sau sẽ bị thiên lệch do chọn thời điểm thuận lợi (**post hoc selection**).

### 2.2. Số booking trong tuần khác số khách hàng được acquisition trong tuần

Một người có thể xem quảng cáo tháng 9 nhưng booking tháng 10; một booking trong tuần có thể do khách cũ hoặc lead từ tuần trước. Vì vậy **spend/weekly bookings** ở bài này chỉ là ratio vận hành cùng kỳ, **không tự là CAC hay cost per incremental booking**. Khi đo CAC theo acquisition cohort cần theo dõi lead→first booking đúng cohort và conversion window.

## 3. Dữ liệu 12 tuần: tám tuần trước, bốn tuần sau

Mỗi dòng là **một tuần bắt đầu thứ Hai**. A là thị trường có campaign mới từ tuần 9; B là thị trường so sánh. `Bookings` là số booking completed **duy nhất**; `Spend` là triệu VND marketing acquisition trong tuần.

| Tuần `w` | Ngày bắt đầu (2026) | Giai đoạn | **A: bookings** | **A: spend** | **B: bookings** | **B: spend** |
|---:|---|---|---:|---:|---:|---:|
| 1 | 03/08 | Trước | **100** | **10** | **80** | **8** |
| 2 | 10/08 | Trước | **104** | **10** | **83** | **8** |
| 3 | 17/08 | Trước | **108** | **10** | **86** | **8** |
| 4 | 24/08 | Trước | **112** | **10** | **89** | **8** |
| 5 | 31/08 | Trước | **116** | **10** | **92** | **8** |
| 6 | 07/09 | Trước | **120** | **10** | **95** | **8** |
| 7 | 14/09 | Trước | **124** | **10** | **98** | **8** |
| 8 | 21/09 | Trước | **128** | **10** | **101** | **8** |
| 9 | 28/09 | Chiến dịch A | **145** | **16** | **105** | **9** |
| 10 | 05/10 | Chiến dịch A | **150** | **16** | **109** | **9** |
| 11 | 12/10 | Chiến dịch A | **152** | **18** | **113** | **10** |
| 12 | 19/10 | Chiến dịch A | **157** | **18** | **117** | **10** |

**Nguồn của bảng:** bộ giả định duy nhất tự tạo cho bài; không có dữ liệu ngoài bảng. Các ngày bắt đầu nằm cách nhau **đúng bảy ngày**, nên khắc phục sai lệch về số ngày nếu so các tuần đủ dữ liệu.

### 3.1. Kiểm tra số học trước khi phân tích

**Tám tuần trước:**

\[
\begin{aligned}
\text{Bookings A}&=100+104+\dots+128=\boxed{912},\\
\text{Bookings B}&=80+83+\dots+101=\boxed{724},\\
\text{Spend A}&=8\times10=\boxed{80\ \text{triệu VND}},\\
\text{Spend B}&=8\times8=\boxed{64\ \text{triệu VND}}.
\end{aligned}
\]

**Bốn tuần sau:**

\[
\begin{aligned}
\text{Bookings A}&=145+150+152+157=\boxed{604},\\
\text{Bookings B}&=105+109+113+117=\boxed{444},\\
\text{Spend A}&=16+16+18+18=\boxed{68\ \text{triệu VND}},\\
\text{Spend B}&=9+9+10+10=\boxed{38\ \text{triệu VND}}.
\end{aligned}
\]

**Không so thẳng 912 với 604:** trước là **8 tuần**, sau chỉ **4 tuần**. Phải chuẩn hóa thời lượng hoặc so hai khoảng cùng bốn tuần. Với mọi so sánh dưới đây dùng **bốn tuần trước gần nhất** (w5–w8) so với **bốn tuần sau** (w9–w12); tám tuần trước vẫn dùng để kiểm tra xu hướng.

## 4. Baseline đúng thời lượng: bốn tuần sát ngày triển khai

Bốn tuần trước gần nhất là w5–w8:

\[
\begin{aligned}
A_{\mathrm{pre4}}&=116+120+124+128=\boxed{488},\\
B_{\mathrm{pre4}}&=92+95+98+101=\boxed{386}.
\end{aligned}
\]

Bốn tuần sau:

\[
A_{\mathrm{post4}}=\boxed{604},\qquad
B_{\mathrm{post4}}=\boxed{444}.
\]

| Thị trường | Pre4 bookings | Post4 bookings | Chênh lệch | Tăng trưởng so Pre4 |
|---|---:|---:|---:|---:|
| **A** | **488** | **604** | **+116** | **+23,77%** |
| **B** | **386** | **444** | **+58** | **+15,03%** |

Tính cho A:

\[
\Delta_A=604-488=\boxed{116},
\quad
g_A=\frac{116}{488}\approx\boxed{23{,}77\%}.
\]

Cho B:

\[
\Delta_B=444-386=\boxed{58},
\quad
g_B=\frac{58}{386}\approx\boxed{15{,}03\%}.
\]

**Diễn giải hợp lệ:** Bookings A cao hơn 116 trong bốn tuần sau, so với bốn tuần ngay trước. **Không nói:** “Chiến dịch làm tăng 116 bookings”, vì không quan sát được A nếu không chạy chiến dịch.

### 4.1. Tại sao so tuần liền kề chưa xử lý hết mùa vụ?

Dù hai khoảng đều đủ bốn tuần, chúng khác nhau về **tháng, mùa tìm thuê, ngày phát lương, kỳ tuyển sinh và hoạt động đối thủ**. So cùng độ dài chỉ loại một loại thiên lệch do **số ngày**, không loại thiên lệch do **mức cầu theo lịch**.

Ngoài ra, một tháng có bốn hoặc năm tuần tùy cách xác định tuần; nếu dùng “trung bình theo tháng” mà không điều chỉnh độ dài và ngày trong tuần, có thể nhìn thấy tăng trưởng giả.

## 5. Thay đổi ngân sách là một co-intervention quan trọng

Đối với cùng pre4 và post4:

| Thị trường | Spend pre4 (triệu) | Spend post4 (triệu) | Chênh lệch spend | % thay đổi |
|---|---:|---:|---:|---:|
| **A** | **40** | **68** | **+28** | **+70,00%** |
| **B** | **32** | **38** | **+6** | **+18,75%** |

\[
g_{\mathrm{spend},A}=\frac{68-40}{40}=\boxed{70\%},\quad
g_{\mathrm{spend},B}=\frac{38-32}{32}=\boxed{18{,}75\%}.
\]

A vừa mở chiến dịch mới **vừa tăng chi marketing 70%** trong cửa sổ so sánh; B cũng tăng ngân sách 18,75%. Vì vậy A và B không khác nhau **chỉ** về creative/targeting mới.

### 5.1. Chỉ số hiệu suất cùng tuần có thể đi ngược booking count

| Thị trường | Pre4 bookings / triệu VND | Post4 bookings / triệu VND |
|---|---:|---:|
| **A** | `488/40=\boxed{12{,}20}` | `604/68\approx\boxed{8{,}88}` |
| **B** | `386/32=\boxed{12{,}06}` | `444/38\approx\boxed{11{,}68}` |

Dù A tăng số booking, **bookings / 1 triệu VND chi marketing** từ **12,20 xuống 8,88**. Đây là một **ratio vận hành**, không phải incremental return on ad spend: bookings có thể gồm khách cũ, chịu độ trễ từ spend các tuần trước và khác nhau về margin.

Không kết luận “hiệu quả chiến dịch âm” chỉ từ ratio này, cũng không kết luận “chiến dịch hiệu quả” chỉ từ số booking tăng. Cần biết câu hỏi mục tiêu là **tổng gói chiến dịch + chi thêm ngân sách** hay **riêng thông điệp/creative**.

### 5.2. Estimand nào khi ngân sách thay đổi?

- Nếu muốn đo **toàn bộ gói triển khai** gồm creative, targeting và tăng spend, thay đổi ngân sách là **một phần treatment**. Không được tự động “kiểm soát spend” như một confounder trước treatment rồi nói đang đo total effect.
- Nếu muốn đo **tác động của creative giữ spend cố định**, cần thiết kế giữ ngân sách tương đương hoặc randomize creative trong cùng spend/exposure; quan sát post hoc khó tách hai yếu tố.
- Nếu spend là quyết định bị thay đổi **sau khi nhìn thấy kết quả booking**, thêm spend vào hồi quy như biến kiểm soát có thể gây **post-treatment bias/collider issues**. Phải vẽ đúng thứ tự thời gian và causal graph/estimand trước.

## 6. Kiểm tra xu hướng **trước** chiến dịch: thấy khác biệt ngay trên bảng

Từ tám tuần trước:

\[
A_w=96+4w,\qquad B_w=77+3w,\quad w=1,\dots,8.
\]

Đây là công thức **mô tả đúng dữ liệu giả định** trong pre-period, không phải mô hình dự báo đã được kiểm định trên thế giới thực.

**Xu hướng theo tuần trước chiến dịch:**

- A tăng đều **4 bookings/tuần** theo mức tuyệt đối.
- B tăng đều **3 bookings/tuần**.
- Chênh lệch A–B tại tuần `w`:
  \[
  D_w=A_w-B_w=(96-77)+(4-3)w=\boxed{19+w}.
  \]

| Tuần pre | A−B |
|---:|---:|
| **1** | **20** |
| **2** | **21** |
| **3** | **22** |
| **4** | **23** |
| **5** | **24** |
| **6** | **25** |
| **7** | **26** |
| **8** | **27** |

Vì `D_w` đã **tăng 1 booking/tuần trước campaign**, hai thị trường có **pretrend khác nhau trên thang mức tuyệt đối**. Đây là cảnh báo quan trọng với giả định **parallel trends** của DiD mức độ.

### 6.1. Parallel trends đòi hỏi điều gì?

Đối với DiD cơ bản, giả định cốt lõi là nếu không có treatment thì **chênh lệch kết quả tiềm năng** giữa hai nhóm sẽ có xu hướng thay đổi song song trong giai đoạn đánh giá. Pretrends tương tự làm giả định **hợp lý hơn**, nhưng **không chứng minh** giả định đúng sau ngày triển khai.

Nếu trước chiến dịch A đã tăng nhanh hơn B, phép DiD post–pre đơn giản có thể **ghi nhầm phần tiếp diễn xu hướng** thành lift của campaign.

**Không cứu bằng cách chỉ chạy t-test rồi thấy p-value không đáng kể:** Với ít tuần, pretrend test có thể thiếu power. Cần xem đồ thị/độ lớn/khoảng tin cậy, tính hợp lý của đối chứng, placebo và sensitivity, không xem `p>0{,}05` là bằng chứng hai xu hướng hoàn toàn song song.

### 6.2. Mức tuyệt đối khác tốc độ tăng theo tỷ lệ

A tăng 4 booking/tuần và B tăng 3 booking/tuần theo **mức tuyệt đối**. Do baseline A và B khác nhau, xu hướng theo **log hoặc %** có thể đưa ra câu chuyện khác.

Trước khi kiểm định, phải chọn estimand:
- **Additional bookings** → quan tâm chênh lệch trên **mức tuyệt đối**.
- **Relative lift (%)** → có thể cần log rate/trend và mẫu số phù hợp.
- **Conversion rate** → cần biết eligible users/sessions khác nhau và variance phù hợp.

Không chọn thang đo hậu kiểm chỉ vì thang đó khiến pretrends trông đẹp hơn.

## 7. Difference-in-differences đơn giản và cảnh báo trước khi dùng

Với bốn tuần ngay trước và bốn tuần sau, mô hình DiD thô trên **mức booking hàng tuần**:

\[
\widehat{\delta}_{\mathrm{DiD}}
=(\overline Y_{A,\mathrm{post4}}-
\overline Y_{A,\mathrm{pre4}})
-(\overline Y_{B,\mathrm{post4}}-
\overline Y_{B,\mathrm{pre4}}).
\]

Các trung bình tuần:

\[
\begin{aligned}
\overline Y_{A,\mathrm{pre4}}&=488/4=\boxed{122},\\
\overline Y_{A,\mathrm{post4}}&=604/4=\boxed{151},\\
\overline Y_{B,\mathrm{pre4}}&=386/4=\boxed{96{,}5},\\
\overline Y_{B,\mathrm{post4}}&=444/4=\boxed{111}.
\end{aligned}
\]

Suy ra:

\[
\widehat{\delta}_{\mathrm{DiD}}
=(151-122)-(111-96{,}5)
=29-14{,}5=\boxed{14{,}5\ \text{bookings/tuần}}.
\]

Bốn tuần tương ứng:

\[
4\times14{,}5=\boxed{58\ \text{bookings}}.
\]

**Đây là chênh lệch kép quan sát, không được gọi chắc chắn “58 incremental bookings”.** Hai tiền đề chưa ổn:
1. **Pretrends không song song**: `A-B` tăng `1 booking/tuần` trong tám tuần trước.
2. **Spending khác biệt**: A tăng `70\%`, B tăng `18{,}75\%`. B cũng có thay đổi spend, không thể mặc định B chỉ phản ánh “mùa vụ thuần túy”.

## 8. Một điều chỉnh xu hướng mang tính minh họa — vẫn không phải causal lift

Để thấy **mức độ nhạy của kết quả** khi tính đến xu hướng có trước, ta xây **một kịch bản counterfactual có điều kiện**, không tuyên bố đây là sự thật.

**Giả định minh họa:**

1. Nếu không có chiến dịch, xu hướng tuyến tính pre-period của A tiếp tục sau w8: `\widehat A_{0,w}=96+4w`.
2. Phần lệch so xu hướng tuyến tính của B ở mỗi post-week là **proxy shock chung** áp được cho A ở thang booking tuyệt đối.
3. Ngoài các yếu tố này, không có thay đổi riêng A khác ảnh hưởng outcome — **giả định này không được dữ liệu chứng minh**, đặc biệt khi spend A/B thay đổi khác nhau.

Công thức:

\[
\widehat A^{\,\mathrm{proxy}}_{0,w}
=\underbrace{(96+4w)}_{\text{ngoại suy A pretrend}}
+\underbrace{[B_{w}-(77+3w)]}_{\text{lệch B so pretrend}},
\quad w=9,\dots,12.
\]

| w | A pretrend ngoại suy | B pretrend ngoại suy | B thực tế | Phần lệch ở B | A “không can thiệp” theo proxy | A thực tế | Chênh lệch A |
|---:|---:|---:|---:|---:|---:|---:|---:|
| **9** | 132 | 104 | 105 | **+1** | **133** | 145 | **+12** |
| **10** | 136 | 107 | 109 | **+2** | **138** | 150 | **+12** |
| **11** | 140 | 110 | 113 | **+3** | **143** | 152 | **+9** |
| **12** | 144 | 113 | 117 | **+4** | **148** | 157 | **+9** |
| **Tổng** | 552 | 434 | 444 | **+10** | **562** | **604** | **+42** |

Tổng residual:

\[
\sum_{w=9}^{12}(A_w-\widehat A^{\,\mathrm{proxy}}_{0,w})
=12+12+9+9=\boxed{42\ \text{bookings}}.
\]

Trung bình mỗi tuần `42/4=\boxed{10{,}5}`, **khác DiD đơn giản 14,5**. Phần chênh lệch **4 bookings/tuần** là giá trị ngầm ghi công cho pretrend differential kéo dài từ pre4 sang post4 trong phép tính này.

**Tại sao không gọi 42 là hiệu ứng chiến dịch?** Phần lệch của B `(+1,+2,+3,+4)` có thể chứa biến động ngân sách, thị trường, tracking và các can thiệp khác, **không thuần là mùa vụ**. Ngay cả khi phép ngoại suy đúng số học, A có thể có co-interventions riêng, spillover, thay đổi supply hoặc ngân sách. “42” chỉ là **residual dưới giả định cụ thể**; cần thiết kế nhận diện đáng tin hơn để gọi là causal effect.

## 9. Mùa vụ và thời gian: nhìn calendar trước khi fit mô hình

Mùa vụ (**seasonality**) là thành phần hành vi biến đổi có chu kỳ như:

- **Theo thứ trong tuần**: cuối tuần có thể có nhiều lượt tìm phòng hơn.
- **Theo đầu/cuối tháng**: thời điểm nhận lương, trả tiền thuê, chuyển chỗ ở.
- **Theo kỳ học/lịch nghỉ**: nhập học, kỳ nghỉ, du lịch, sự kiện ở thị trường cho thuê.
- **Theo năm**: chu kỳ nhu cầu lặp, **nhưng cần đủ năm lịch sử** mới so chắc.
- **Theo giờ trong ngày**: nhiều người tìm nhà ngoài giờ làm việc.

Một biến động **không lặp** như đối thủ ngừng hoạt động, mất inventory, đổi chính sách visa hoặc một sự kiện bất thường là **calendar/event shock**, không tự là seasonality định kỳ.

### 9.1. Ví dụ độc lập: so cuối tuần với ngày thường

**Bảng sau là ví dụ riêng về lượng sessions trong một tuần**, không phải 12 tuần bookings của A/B ở trên và **không được cộng hai bảng với nhau**.

| Thứ | Sessions (giả định) |
|---|---:|
| Thứ Hai | 80 |
| Thứ Ba | 90 |
| Thứ Tư | 100 |
| Thứ Năm | 105 |
| Thứ Sáu | 120 |
| Thứ Bảy | 160 |
| Chủ Nhật | 150 |
| **Tổng** | **805** |

Số sessions/ngày trung bình:
- **Ngày thường:** `(80+90+100+105+120)/5=495/5=\boxed{99}`.
- **Cuối tuần:** `(160+150)/2=310/2=\boxed{155}`.
- **Chênh lệch tương đối:** `155/99-1\approx\boxed{56{,}57\%}`.

Nếu so **hai ngày cuối tuần** với **hai ngày thường** rồi gọi chênh lệch 56,57% là hiệu ứng chiến dịch sẽ sai ngay cả khi không có thay đổi marketing. Phải kiểm soát **day-of-week mix**, chọn cửa sổ chứa cùng các thứ hoặc dùng mô hình/chuẩn hóa phù hợp.

### 9.2. Khi nào dữ liệu chưa đủ nhận diện mùa vụ?

- **8 tuần trước** trong bảng A/B đủ để thấy xu hướng tuyến tính minh họa, **không đủ** ước lượng chắc mùa vụ **hằng năm**.
- Quan sát **một mùa** không chứng minh chu kỳ nhiều năm.
- Một dịp nghỉ/lễ thay đổi theo **âm lịch**, nên so đúng ngày dương lịch năm trước có thể lệch mùa vụ.
- Nếu campaign chạy cùng đợt tăng supply hoặc thay đổi sản phẩm, không thể gọi phần tăng chung của thị trường là “seasonal” mà không có bằng chứng.
- Nếu data quality hoặc tracking đổi đúng ngày ra mắt, mùa vụ giả có thể đến từ **instrumentation**.

**Hành động:** Lập calendar table riêng chứa weekday, month, holidays, school calendar, competitor/price/inventory events được biết **trước** campaign. Không tạo “holiday adjustment” theo sau khi đã nhìn kết quả để hợp thức hóa hiệu ứng mong muốn.

## 10. Lịch sử bao nhiêu là đủ? Thiết kế cửa sổ phân tích

Thời gian baseline phụ thuộc **chu kỳ**, variance và mục tiêu:

| Mục tiêu | Lịch sử tối thiểu nên cân nhắc | Lưu ý |
|---|---|---|
| Khác biệt theo **thứ trong tuần** | Nhiều tuần đủ thứ, không thiếu ngày | Dữ liệu ngày hoặc giờ, weekend mix |
| Xu hướng **ngắn hạn** | Nhiều tuần trước đủ dài để xem drift | Outliers, ngày launch, pre-existing slope |
| Mùa vụ **theo tháng** | Nhiều tháng, tốt hơn có chu kỳ lặp | Paydays, marketing calendar |
| Mùa vụ **hằng năm** | Nhiều năm hoặc nhóm đối chứng phù hợp | Lịch nghỉ thay đổi, growth baseline, pricing |
| Thay đổi **ngân sách/creative** | Có spend, impressions và media mix **trước và sau** | Không chỉ nhìn ngân sách tổng |

Đây là **khuyến nghị thiết kế**, không phải ngưỡng đảm bảo suy luận. Nếu chỉ có tám tuần trước, hãy nói rõ **không đủ chứng minh/loại mùa vụ năm**; đừng thay dữ liệu thiếu bằng hệ số seasonal đoán mò.

### 10.1. Trước khi dựng mô hình, hãy vẽ các đường riêng

Ít nhất nên có:
- Outcome raw theo tuần, **hai đường A và B** với đường dọc tại launch.
- Spend theo thị trường và kênh, không che phần tăng ngân sách.
- Hiệu `A-B` **chỉ ở pre-period** để xem drift.
- Outcome normalized per eligible user nếu population thay đổi.
- Tỷ lệ logging completeness, cancellations/refunds, inventory availability.
- Nếu dùng daily data: weekday pattern và calendar flags.

## 11. Placebo trước chiến dịch: phép kiểm tra rất đáng làm

Một kiểm tra đơn giản là **giả vờ có launch ở một ngày nằm hoàn toàn trước chiến dịch thật** và xem phương pháp có báo “hiệu ứng” ngay cả khi không có intervention hay không.

Trong bộ chính, chia tám tuần trước thành **w1–w4** và **w5–w8**:

| Thị trường | w1–w4 | w5–w8 | Thay đổi |
|---|---:|---:|---:|
| **A** | `100+104+108+112=\boxed{424}` | **488** | **+64** |
| **B** | `80+83+86+89=\boxed{338}` | **386** | **+48** |

Placebo DiD theo tổng bốn tuần:

\[
\widehat\delta_{\mathrm{placebo,4w}}
=(488-424)-(386-338)
=64-48=\boxed{16\ \text{bookings}}.
\]

Hay **4 bookings/tuần**, mặc dù **không có chiến dịch mới trong bất kỳ tuần nào w1–w8**.

Đây là tín hiệu rằng **pretrend differential tạo ra hiệu ứng giả cho DiD thô**. Cách giải thích phù hợp không phải “một chiến dịch bí mật đã tạo thêm 16 booking”, mà là phương pháp có thể lầm phần tăng chênh lệch A–B thành tác động.

### 11.1. Placebo không thay được chứng minh counterfactual

Một placebo bằng 0 (nếu xảy ra) **không** bảo đảm counterfactual giai đoạn sau đúng. Nhưng placebo đáng kể, có hướng và độ lớn nhất quán với drift trước đó khiến cần xem lại nhóm control, xu hướng, lựa chọn baseline và các thay đổi thị trường. Với mẫu nhỏ, tránh chỉ dựa vào p-value; nên báo trực tiếp **số booking placebo và khoảng bất định nếu có thiết kế suy luận hợp lệ**.

### 11.2. Kiểm tra độ nhạy với chiều dài baseline

Nếu dùng **toàn bộ 8 tuần trước** thay vì 4 tuần sát launch:

\[
\overline Y_{A,\mathrm{pre8}}=912/8=\boxed{114},
\quad
\overline Y_{B,\mathrm{pre8}}=724/8=\boxed{90{,}5}.
\]

Trong khi post4 bình quân A=151, B=111:

\[
\delta_{\mathrm{DiD,pre8}}
=(151-114)-(111-90{,}5)
=37-20{,}5=\boxed{16{,}5\ \text{bookings/tuần}}.
\]

So với **14,5 bookings/tuần** khi dùng pre4, chỉ việc chọn baseline đã tạo khác biệt **2 bookings/tuần** trong ví dụ tuyến tính đơn giản. Đây là **sensitivity**, không phải lý do chọn một cửa sổ đem lại số đẹp hơn.

## 12. Quản lý các thay đổi đồng thời trước khi quy kết chiến dịch

Lập một **change log** theo market × week:

| Nhóm thay đổi | Dữ liệu cần thu | Nguy cơ nếu bỏ qua |
|---|---|---|
| **Ngân sách và đấu giá** | Spend theo kênh, impressions, CPM/CPC, bidding policy, pacing | Bookings tăng do tăng media exposure hoặc price |
| **Targeting/creative** | Audience, frequency cap, campaign IDs, launch/rollback logs | Trộn nhiều treatment thành một |
| **Supply/inventory** | Listing active, phòng trống, tỷ lệ phản hồi, giá | Thiếu supply làm conversion giảm dù demand tăng |
| **Sản phẩm** | App release, checkout, payment failure, UX changes | Booking lift do cải tiến khác |
| **Mùa vụ/lịch** | Weekday, holidays, school calendars, paydays, local events | So hai giai đoạn có demand cycle khác |
| **Cạnh tranh** | Đối thủ giảm giá, ngừng chiến dịch, thị trường mới | Shock riêng của A/B |
| **Đo lường** | Event schema, consent, SDK coverage, attribution lookback | Conversion count có thể nhảy do instrumentation |
| **Lag nghiệp vụ** | Lead→booking delay, status maturation, refunds | Outcome post chưa đủ độ chín |

Không phải biến nào trong bảng cũng được “thêm vào hồi quy” vô điều kiện. Phải phân loại **pre-treatment covariate**, **common calendar factor**, **co-intervention**, **mediator** hoặc **hậu quả của outcome**.

### 12.1. Causal graph để suy nghĩ về spend

Một DAG khái niệm đơn giản:

```mermaid
flowchart LR
    season["Mùa vụ / cầu thị trường"] --> budget["Ngân sách marketing"]
    season --> booking["Completed bookings"]
    package["Gói chiến dịch"] --> creative["Creative và targeting"]
    package --> budget
    creative --> exposure["Tiếp xúc quảng cáo"]
    budget --> exposure
    exposure --> booking
    supply["Inventory / giá / product"] --> booking
```

DAG này là **cách đặt câu hỏi**, không phải mô hình đầy đủ hoặc bằng chứng hướng mũi tên đã được kiểm định. Nếu muốn tác động **tổng gói campaign**, budget là một phần đường tác động, nên kiểm soát budget sau can thiệp có thể loại mất effect cần đo. Nếu muốn **creative-only effect**, thiết kế cần giữ spend tương đương giữa các nhánh trước khi điều trị.

## 13. Kiểm tra spend và traffic composition có cấu trúc

Thay vì chỉ so tổng `Spend_A=40\to68`, nên tách:

\[
\Delta C_{\mathrm{total}}
=\sum_{k\in \text{channel}}
(C_{k,\mathrm{post}}-C_{k,\mathrm{pre}}).
\]

Với mỗi kênh kiểm tra:

1. **Spend share** `C_k/C_{\mathrm{total}}`: tỷ trọng Search/Social/Referral có đổi?
2. **Impressions, reach, frequency**: nhiều chi phí có dẫn tới thêm người thực sự tiếp cận?
3. **CPM/CPC/CPL**: giá auction và chất lượng traffic có đổi?
4. **New vs returning**: acquisition spend có đi vào khách đã biết nhiều hơn không?
5. **Geo/segment mix**: vùng, device, new user vs returning có đổi?
6. **Lead quality/booking maturity**: numerator và denominator cùng kỳ tuổi?
7. **Lag**: exposure tuần w có thể ảnh hưởng booking w+1, w+2, v.v.

**Không gọi bookings/spend là ROAS** nếu chưa định nghĩa **doanh thu quy gán**, và cũng không gọi là **incremental ROAS** nếu chưa có counterfactual. Một tỷ số có đơn vị bookings/triệu VND là **productivity proxy**, không phải một ước lượng nhân quả.

### 13.1. Ví dụ phân bổ spend minh họa thêm, không phải nguồn dữ liệu mới

Để thấy rủi ro mix, một cách phân bổ **giả định** của **cùng tổng A** tại w8 và w9 có thể là:

| Kênh marketing | A w8 (triệu VND) | A w9 (triệu VND) |
|---|---:|---:|
| Paid Search | 6 | 9 |
| Paid Social | 2 | 5 |
| Partnerships | 1 | 1 |
| Organic ops | 1 | 1 |
| **Tổng** | **10** | **16** |

Ví dụ này **chỉ minh họa phân rã số 10→16 đã có**, không thể coi là dữ kiện thực độc lập về hiệu suất kênh. Nếu Paid Social tăng share từ `2/10=20\%` lên `5/16=31{,}25\%`, cấu trúc traffic thay đổi. Do đó kết quả booking có thể chịu **mix shift**, không chỉ lượng spend tăng.

Không được suy mỗi nghìn đồng spend của từng kênh có cùng độ hiệu quả hoặc giả định mọi booking tại w9 đến từ spend w9.

## 14. Seasonality decomposition: mô hình gợi ý và điều kiện dùng

Với dữ liệu ngày và nhiều chu kỳ, một mô hình **mô tả** có thể viết:

\[
Y_{g,t}
=\alpha_g
+f_g(t)
+\gamma_{\operatorname{dow}(t)}
+\eta_{\operatorname{calendar}(t)}
+\varepsilon_{g,t},
\]

trong đó:

- `g`: thị trường/khu vực;
- `f_g(t)`: xu hướng theo thời gian (linear/spline/hình thức tiền chỉ định);
- `\gamma_{\operatorname{dow}}`: day-of-week effect;
- `\eta_{\operatorname{calendar}}`: dịp nghỉ, lễ, sự kiện có lịch;
- `\varepsilon`: phần biến động chưa được mô hình giải thích.

**Đây chưa phải causal model.** Việc có đủ biến weekday/holiday trong hồi quy không loại được confounding do inventory, audience hoặc budget nội sinh. Nếu dùng chính bookings hậu can thiệp để fit seasonal component rồi nói phần dư là “tác động chiến dịch”, mô hình có thể hấp thụ **một phần treatment vào mùa vụ/xu hướng**.

### 14.1. Những lỗi nhận diện thường gặp

- Với **12 tuần**, không fit hàng chục biến holiday/seasonal dummies như dữ liệu lớn. Có thể bị overfit và không có chu kỳ lặp.
- Nếu chỉ có **weekly totals**, một week đầy đủ chứa đủ 7 thứ nên **weekday composition cân bằng**, nhưng **ngày nghỉ đặc biệt** vẫn có thể làm lệch.
- Với dữ liệu daily, nên kiểm tra complete days và phân biệt **0 bookings** với **thiếu bảng/sự kiện**.
- Cần xử lý **autocorrelation**, time-varying variance và thay đổi số người đủ điều kiện nếu muốn inference.
- Khi can thiệp diễn ra cùng với nhiều sản phẩm/giá, điều chỉnh mùa vụ tốt vẫn chưa nhận diện riêng creative lift.

### 14.2. Đừng fit seasonality từ đúng bốn tuần post rồi ngoại suy một năm

Hàm theo chu kỳ cần dữ liệu bao phủ **chu kỳ**. Tám tuần pre + bốn tuần post chỉ đủ kiểm tra **một số dấu hiệu ngắn hạn**. Khi thiếu lịch sử, cách trình bày đúng là **hạn chế tính sẵn có của dữ liệu** và ưu tiên thiết kế có đối chứng/holdout phù hợp.

## 15. Một bộ diagnostics tối thiểu trước khi xem “lift”

| Kiểm tra | Câu hỏi | Dấu hiệu rủi ro ở ví dụ |
|---|---|---|
| **Maturity** | Outcome đã qua thời gian xác nhận/chuyển đổi? | Dữ liệu giả định đã chốt; thực tế phải xác minh |
| **Period balance** | Trước/sau có cùng độ dài, thứ và timezone? | So raw 8 tuần với 4 tuần là sai |
| **Pretrend** | A–B thay đổi trước campaign thế nào? | A–B tăng **1 booking/tuần** |
| **Pre-placebo** | “Effect” giả có xuất hiện khi chưa có campaign? | Placebo **+16 bookings/4 tuần** |
| **Spend** | Tổng ngân sách và mix có khác? | A **+70%**, B **+18,75%** |
| **Seasonality** | Paydays, weekday, holidays/school terms có đồng pha? | Chưa có đủ nhiều năm |
| **Control suitability** | B có sản phẩm, khách, supply và demand gần A? | Chưa chứng minh |
| **Measurement** | Backend booking, duplicate, attribution, lost events có đổi? | Cần data contract |
| **Lag** | Chi tuần trước ảnh hưởng booking tuần sau không? | Chưa mô hình hóa |
| **SUTVA/interference** | Người dùng/ads có tràn từ A sang B không? | Chưa kiểm tra |
| **Unit economics** | Incremental margin và guardrails ra sao? | Không có trong bộ bookings |
| **Uncertainty** | Số đơn vị thị trường có đủ inference không? | Chỉ **1 A + 1 B** |

**Điểm quan trọng:** Nhiều kiểm tra “không phát hiện vấn đề” không tự là bằng chứng “không có vấn đề”; đặc biệt mẫu nhỏ, không đủ power để loại các sai lệch kinh doanh đáng kể.

## 16. Những phương pháp thiết kế tốt hơn phép chia trước–sau

### 16.1. Geo-experiment có phân nhóm ngẫu nhiên

Nếu có nhiều thị trường tương đương và ít spillover, có thể randomize **cụm địa lý** cho treatment/control, cân bằng theo pre-period booking, spend, supply và seasonality. Chốt **ngân sách theo arm** phù hợp estimand:

- **Total campaign package:** ngẫu nhiên hóa cả gói sáng tạo/targeting/budget theo thiết kế.
- **Creative-only effect:** giữ spend/opportunity tương đương giữa các arm, chỉ thay creative.

Khi phân tích phải dùng **đơn vị ngẫu nhiên hóa là market/cluster** (không giả 12 tuần × nhiều booking là nhiều treatment units độc lập), kiểm tra contamination, inference theo số cụm và dữ liệu trước.

**Trong bộ chính chỉ có một thị trường A và một B**, không đủ để suy luận tổng quát bằng một t-test trên 12 tuần như thể chúng là quan sát độc lập ngẫu nhiên. Không báo confidence interval nhân quả giả chắc chắn.

### 16.2. Matched controls, synthetic control, DiD có xu hướng

Khi không thể randomize:

- Chọn nhiều markets donor **không nhận campaign**, so pretrends và đặc điểm khác.
- Dùng **synthetic control** nếu có nhiều donor, dữ liệu tiền can thiệp đủ dài và assumptions hợp lý.
- Dùng **DiD** sau khi kiểm tra pre-period patterns, common shocks, design và inference.
- Một mô hình cho phép **group-specific pretrends** có thể hữu ích như **sensitivity**, nhưng ngoại suy trend vào post cần giả định riêng, có rủi ro overfit.

Với chỉ **tám tuần pre và một B**, “fit mô hình nâng cao” không tự giải quyết được độ thiếu thông tin. Nên nêu **không nhận diện chắc causal effect** nếu assumptions không đủ.

### 16.3. Negative control và placebo khác

- **Placebo date:** thử ngày launch giả trong pre-period; hiệu ứng khác 0 cảnh báo mô hình.
- **Negative-control outcome:** outcome mà chiến dịch không thể tác động một cách hợp lý, nhưng cùng chịu shock đo lường/mùa vụ; nếu nó cũng nhảy, xem lại measurement và confounding.
- **Negative-control market:** thị trường không có exposure nhưng có điều kiện lịch tương tự, nếu không bị spillover.
- **Event-study leads:** vẽ các kỳ trước launch như những thời điểm placebo; chỉ diễn giải khi mô hình đúng giả định và mẫu đủ. **Các hệ số lead không có ý nghĩa thống kê không chứng minh parallel trends**.

## 17. Khi phải báo cáo sớm: dùng nhãn kết quả đúng bản chất

| Khả năng dữ liệu | Cách báo hợp lệ |
|---|---|
| Chỉ có A trước/sau | **Before–after observed change**, với seasonality/spend caveat |
| Có A/B nhưng pretrends lệch | **Descriptive comparative change**, kèm placebo và sensitivity |
| Có nhiều đối chứng, pre-fit tốt nhưng observational | **Quasi-experimental estimate under explicit assumptions**, kèm robustness |
| Có geo-/user-randomized holdout đúng thiết kế | **Experimental incremental estimate**, kèm uncertainty, spillover/maturity checks |
| Chỉ có last-click conversions | **Attributed conversions**, không gọi causal lift |

Với ví dụ của chúng ta, câu báo được phép là:

> “A có thêm **116 completed bookings** trong bốn tuần sau so bốn tuần trước; B tăng **58**. DiD thô là **14,5 booking/tuần**. Tuy nhiên, trước chiến dịch A–B đã tăng **1 booking/tuần**, phép placebo pre-period báo **4 booking/tuần**, còn spend A tăng **70%** so với **18,75%** ở B. Một counterfactual minh họa có điều kiện cho residual **42 bookings/4 tuần**, nhưng không đủ căn cứ gọi đây là **incremental campaign lift**. Đề xuất thiết kế geo holdout hoặc đối chứng được xây dựng/kiểm định chặt hơn trước quyết định phân bổ ngân sách lớn.”

**Quy tắc ngôn ngữ:** “tăng sau khi triển khai”, “chênh lệch điều chỉnh mô tả”, “được quy gán” là những câu khác nhau. Hãy giữ từ “**do chiến dịch gây ra**” cho thiết kế nhận diện nhân quả có đủ bằng chứng.

## 18. Python: dựng đúng 24 quan sát market × week

Đoạn thực hành dùng **Python 3, pandas, NumPy**. Nó tự tạo dữ liệu chính trong mục 3, không cần đọc file hay API. **Mã minh họa không được thực thi trong bước biên soạn bài**; các `assert` nhằm giúp người học tự kiểm tra khi thực hành.

```python
import numpy as np
import pandas as pd

week_starts = pd.date_range(
    "2026-08-03", periods=12, freq="7D",
    tz="Asia/Ho_Chi_Minh"
)

A_bookings = [100, 104, 108, 112, 116, 120, 124, 128,
              145, 150, 152, 157]
B_bookings = [80, 83, 86, 89, 92, 95, 98, 101,
              105, 109, 113, 117]
A_spend_m = [10] * 8 + [16, 16, 18, 18]
B_spend_m = [8] * 8 + [9, 9, 10, 10]

rows = []
for idx, week_start in enumerate(week_starts):
    w = idx + 1
    for market, bookings, spend in [
        ("A", A_bookings[idx], A_spend_m[idx]),
        ("B", B_bookings[idx], B_spend_m[idx]),
    ]:
        rows.append({
            "week": w,
            "week_start": week_start,
            "market": market,
            "period": "pre" if w <= 8 else "post",
            "completed_bookings": bookings,
            "acquisition_spend_m_vnd": spend,
            "campaign_active": int(market == "A" and w >= 9),
        })

weekly = pd.DataFrame(rows).sort_values(
    ["week", "market"]
).reset_index(drop=True)

assert len(weekly) == 24
assert not weekly.duplicated(["market", "week"]).any()
assert set(weekly["market"]) == {"A", "B"}
assert set(x.weekday() for x in week_starts) == {0}  # Mondays
assert weekly.groupby("market")["week"].nunique().to_dict() == {
    "A": 12, "B": 12
}
assert int(weekly["campaign_active"].sum()) == 4

pivot_y = weekly.pivot(
    index="week",
    columns="market",
    values="completed_bookings",
).sort_index()
pivot_c = weekly.pivot(
    index="week",
    columns="market",
    values="acquisition_spend_m_vnd",
).sort_index()

assert pivot_y["A"].tolist() == A_bookings
assert pivot_y["B"].tolist() == B_bookings
assert pivot_c["A"].tolist() == A_spend_m
assert pivot_c["B"].tolist() == B_spend_m

print(weekly.to_string(index=False))
```

**Đơn vị:** `completed_bookings` là số booking completed backend trong tuần. `acquisition_spend_m_vnd` là **triệu VND** theo một cost scope cố định. Phải kiểm tra định nghĩa, timezone và retry/status trước khi triển khai trên dữ liệu sản phẩm thật.

### 18.1. Khi dữ liệu thật thiếu tuần

Bảng canonical từ database có thể chỉ xuất hiện tuần có booking hoặc có spend. Nếu tuần thiếu vì **ETL không chạy**, không được tự ghép giá trị 0 và coi như zero bookings. Cần phân biệt rõ:
- **zero verified**: hệ thống ghi nhận đầy đủ nhưng không có event;
- **missing**: không có nguồn xác nhận;
- **not matured**: booking/status/attribution chưa đủ kỳ;
- **out of scope**: khu vực/sản phẩm không triển khai hoặc không được đo.

## 19. Python: before–after, spend change, DiD và placebo

Dùng `weekly` từ mục 18. **Bốn tuần trước gần nhất** là `w5..w8`; campaign là `w9..w12`.

```python
pre4 = weekly.loc[weekly["week"].between(5, 8)].copy()
post4 = weekly.loc[weekly["week"].between(9, 12)].copy()

pre_book = pre4.groupby("market")["completed_bookings"].sum()
post_book = post4.groupby("market")["completed_bookings"].sum()
pre_spend = pre4.groupby("market")["acquisition_spend_m_vnd"].sum()
post_spend = post4.groupby("market")["acquisition_spend_m_vnd"].sum()

assert pre_book.to_dict() == {"A": 488, "B": 386}
assert post_book.to_dict() == {"A": 604, "B": 444}
assert pre_spend.to_dict() == {"A": 40, "B": 32}
assert post_spend.to_dict() == {"A": 68, "B": 38}

relative_booking_change = post_book / pre_book - 1
relative_spend_change = post_spend / pre_spend - 1

assert np.isclose(relative_booking_change["A"], 116/488)
assert np.isclose(relative_booking_change["B"], 58/386)
assert np.isclose(relative_spend_change["A"], 0.70)
assert np.isclose(relative_spend_change["B"], 0.1875)

# DiD: bình quân booking một tuần, không phải cumulative totals.
pre_mean = pre4.groupby("market")["completed_bookings"].mean()
post_mean = post4.groupby("market")["completed_bookings"].mean()

did_weekly = (
    (post_mean["A"] - pre_mean["A"])
    - (post_mean["B"] - pre_mean["B"])
)
assert np.isclose(did_weekly, 14.5)
assert np.isclose(did_weekly * 4, 58.0)

# Placebo launch tại w5, hoàn toàn trong pre-period.
first_pre4 = weekly.loc[weekly["week"].between(1, 4)]
second_pre4 = weekly.loc[weekly["week"].between(5, 8)]
before = first_pre4.groupby("market")["completed_bookings"].sum()
after = second_pre4.groupby("market")["completed_bookings"].sum()

assert before.to_dict() == {"A": 424, "B": 338}
assert after.to_dict() == {"A": 488, "B": 386}

placebo_did_4weeks = (
    (after["A"] - before["A"])
    - (after["B"] - before["B"])
)
assert placebo_did_4weeks == 16
assert placebo_did_4weeks / 4 == 4

# Ratio quan sát: bookings trên 1 triệu VND spend.
ratio_pre = pre_book / pre_spend
ratio_post = post_book / post_spend
assert np.isclose(ratio_pre["A"], 12.2)
assert np.isclose(ratio_post["A"], 604 / 68)
assert np.isclose(ratio_pre["B"], 386 / 32)
assert np.isclose(ratio_post["B"], 444 / 38)

print("Pre4 bookings:", pre_book.to_dict())
print("Post4 bookings:", post_book.to_dict())
print("Booking growth:", relative_booking_change.to_dict())
print("Spend growth:", relative_spend_change.to_dict())
print("Observed DiD/bookings per week:", did_weekly)
print("Placebo DiD on 4 pre weeks:", placebo_did_4weeks)
print("Bookings per million spend, pre:", ratio_pre.to_dict())
print("Bookings per million spend, post:", ratio_post.to_dict())
```

**Cảnh báo khi đọc:** `did_weekly=14.5` và `placebo=16` được tính **đúng toán học** trên dữ liệu mô phỏng, nhưng điều đó **không làm DiD có nhận diện nhân quả**. Placebo khác 0 là lý do xem lại pretrends. Bookings/spend là ratio cùng kỳ, không là ROI hoặc CAC theo acquisition cohort.

## 20. Python: fit tuyến tính pretrend và xây proxy counterfactual

Mục này **minh họa độ nhạy**, không suy effect thật. Fit đường thẳng **chỉ trên w1..w8**, sau đó dùng B post residual như một **proxy common shock** theo giả định.

```python
pre_weeks = np.arange(1, 9, dtype=float)

slope_a, intercept_a = np.polyfit(
    pre_weeks, pivot_y.loc[1:8, "A"].to_numpy(), 1
)
slope_b, intercept_b = np.polyfit(
    pre_weeks, pivot_y.loc[1:8, "B"].to_numpy(), 1
)

assert np.isclose(slope_a, 4.0)
assert np.isclose(intercept_a, 96.0)
assert np.isclose(slope_b, 3.0)
assert np.isclose(intercept_b, 77.0)
assert np.isclose(slope_a - slope_b, 1.0)

w_post = np.arange(9, 13, dtype=float)
trend_a_post = intercept_a + slope_a * w_post
trend_b_post = intercept_b + slope_b * w_post

observed_b_post = pivot_y.loc[9:12, "B"].to_numpy()
observed_a_post = pivot_y.loc[9:12, "A"].to_numpy()

# B residual KHÔNG mặc nhiên thuần mùa vụ.
common_proxy = observed_b_post - trend_b_post
counterfactual_a_proxy = trend_a_post + common_proxy
residual_a = observed_a_post - counterfactual_a_proxy

assert np.allclose(trend_a_post, [132, 136, 140, 144])
assert np.allclose(trend_b_post, [104, 107, 110, 113])
assert np.allclose(common_proxy, [1, 2, 3, 4])
assert np.allclose(
    counterfactual_a_proxy, [133, 138, 143, 148]
)
assert np.allclose(residual_a, [12, 12, 9, 9])
assert np.isclose(residual_a.sum(), 42.0)
assert np.isclose(residual_a.mean(), 10.5)

summary = pd.DataFrame({
    "week": w_post.astype(int),
    "A_observed": observed_a_post,
    "B_observed": observed_b_post,
    "A_pretrend": trend_a_post,
    "B_pretrend": trend_b_post,
    "B_residual_proxy": common_proxy,
    "A_counterfactual_proxy": counterfactual_a_proxy,
    "A_residual": residual_a,
})
print(summary.round(3).to_string(index=False))
```

**Chính giới hạn của phép tính là nội dung cần học:** `common_proxy` có thể chứa tăng budget B, khác biệt demand, supply hoặc data logging. Việc A tăng spend nhiều hơn B cũng chưa được tách ra. `42` bookings là phần dư **theo những giả định trên**, **không phải số incremental bookings đã được xác minh**.

### 20.1. Một mô hình có group-specific trends không tự tạo ra causal estimate

Có thể viết mô hình mô tả:

\[
Y_{g,w}=\alpha_g+\beta_g w+\lambda_w+
\delta\mathbf 1(g=A,w\ge9)+\varepsilon_{g,w}.
\]

Nhưng nếu `\lambda_w` là common shocks thật sự khác nhau theo market, hoặc `\beta_g` đổi do chi phí/supply sau treatment, `\delta` chưa được nhận diện chắc. Với **1 market treated, 1 control, 12 weeks**, không nên báo p-value và CI như thể có 24 treatment units độc lập. Cần nhiều markets/replications, mô hình inference phù hợp, và giả định được bảo vệ bằng thiết kế.

## 21. Python: trực quan hóa pretrend, launch và weekday pattern

Đồ thị thứ nhất dùng dữ liệu chính; đồ thị thứ hai dùng **một ví dụ weekday độc lập**, không trộn sessions với bookings.

```python
import matplotlib.pyplot as plt

# Đồ thị 1: hai thị trường qua 12 tuần.
fig, ax = plt.subplots(figsize=(9, 5))
ax.plot(pivot_y.index, pivot_y["A"], marker="o", label="A")
ax.plot(pivot_y.index, pivot_y["B"], marker="o", label="B")
ax.axvline(8.5, linestyle="--", label="Campaign starts (w9)")
ax.set_xlabel("Tuần liên tiếp từ 03/08/2026")
ax.set_ylabel("Completed bookings / tuần")
ax.set_title("Hai thị trường: xu hướng đã khác nhau trước launch")
ax.legend()
ax.grid(alpha=0.2)
plt.show()

# Đồ thị 2: riêng pre-period, A - B.
pre_gap = pivot_y.loc[1:8, "A"] - pivot_y.loc[1:8, "B"]
assert pre_gap.tolist() == [20, 21, 22, 23, 24, 25, 26, 27]

fig, ax = plt.subplots(figsize=(8, 4))
ax.plot(pre_gap.index, pre_gap.to_numpy(), marker="o")
ax.set_xlabel("Tuần pre")
ax.set_ylabel("A - B (bookings / tuần)")
ax.set_title("Chênh lệch pretrend tăng 1 booking/tuần")
ax.grid(alpha=0.2)
plt.show()

# Ví dụ ĐỘC LẬP về sessions theo thứ trong tuần.
daily = pd.DataFrame({
    "day": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    "sessions": [80, 90, 100, 105, 120, 160, 150],
    "weekend": [False, False, False, False, False, True, True],
})
weekday_mean = daily.loc[~daily["weekend"], "sessions"].mean()
weekend_mean = daily.loc[daily["weekend"], "sessions"].mean()

assert daily["sessions"].sum() == 805
assert np.isclose(weekday_mean, 99)
assert np.isclose(weekend_mean, 155)
assert np.isclose(weekend_mean / weekday_mean - 1, 155/99 - 1)

print("Weekday sessions/day:", weekday_mean)
print("Weekend sessions/day:", weekend_mean)
print("Weekend relative gap:", weekend_mean / weekday_mean - 1)
```

**Lưu ý:** Một tuần sessions chỉ minh họa phép so ngày thường/cuối tuần, **không đủ để kết luận mùa vụ ổn định**. Nếu muốn vẽ nhiều chu kỳ thật, cần dữ liệu nhiều tuần/tháng, kiểm soát missing/outliers, chuẩn hóa exposure và trình bày uncertainty phù hợp. Các biểu đồ trên **không thay cho kiểm tra nhận diện**.

## 22. R: tính trước–sau, placebo, pretrend và proxy residual

Mã **base R** bên dưới tự khai báo dữ liệu 12 tuần để chạy độc lập với Python. Đây là các phép tính **mô tả và sensitivity**, không phải bài kiểm định nhân quả trên sample được ngẫu nhiên hóa.

```r
weeks <- 1:12
weekly <- data.frame(
  week = weeks,
  week_start = as.Date("2026-08-03") + 7 * (weeks - 1),
  A = c(100, 104, 108, 112, 116, 120, 124, 128,
        145, 150, 152, 157),
  B = c(80, 83, 86, 89, 92, 95, 98, 101,
        105, 109, 113, 117),
  spend_A_m = c(rep(10, 8), 16, 16, 18, 18),
  spend_B_m = c(rep(8, 8), 9, 9, 10, 10),
  stringsAsFactors = FALSE
)

stopifnot(
  nrow(weekly) == 12L,
  length(unique(weekly$week)) == 12L,
  all(diff(weekly$week_start) == 7),
  sum(weekly$A[1:8]) == 912,
  sum(weekly$B[1:8]) == 724,
  sum(weekly$A[9:12]) == 604,
  sum(weekly$B[9:12]) == 444
)

# Phần A/B trước 4 tuần gần nhất và sau 4 tuần.
pre4_A <- sum(weekly$A[5:8])
pre4_B <- sum(weekly$B[5:8])
post4_A <- sum(weekly$A[9:12])
post4_B <- sum(weekly$B[9:12])

stopifnot(
  pre4_A == 488, pre4_B == 386,
  post4_A == 604, post4_B == 444
)

did_per_week <- (
  (post4_A - pre4_A) - (post4_B - pre4_B)
) / 4
stopifnot(isTRUE(all.equal(did_per_week, 14.5)))

# Ngân sách tăng đáng kể ở A và cũng tăng ở B.
pre4_spend_A <- sum(weekly$spend_A_m[5:8])
post4_spend_A <- sum(weekly$spend_A_m[9:12])
pre4_spend_B <- sum(weekly$spend_B_m[5:8])
post4_spend_B <- sum(weekly$spend_B_m[9:12])

stopifnot(
  pre4_spend_A == 40,
  post4_spend_A == 68,
  pre4_spend_B == 32,
  post4_spend_B == 38
)
stopifnot(isTRUE(all.equal(
  post4_spend_A / pre4_spend_A - 1, 0.70
)))
stopifnot(isTRUE(all.equal(
  post4_spend_B / pre4_spend_B - 1, 0.1875
)))

# Placebo: so w1..w4 với w5..w8, đều chưa có campaign.
placebo_4w <- (
  (sum(weekly$A[5:8]) - sum(weekly$A[1:4]))
  - (sum(weekly$B[5:8]) - sum(weekly$B[1:4]))
)
stopifnot(placebo_4w == 16)

# Fit chỉ trên tám tuần pre-period.
fit_A <- lm(A ~ week, data=weekly[1:8, ])
fit_B <- lm(B ~ week, data=weekly[1:8, ])

stopifnot(isTRUE(all.equal(
  unname(coef(fit_A)), c(96, 4), tolerance=1e-10
)))
stopifnot(isTRUE(all.equal(
  unname(coef(fit_B)), c(77, 3), tolerance=1e-10
)))

future_weeks <- data.frame(week=9:12)
trend_A <- as.numeric(predict(fit_A, newdata=future_weeks))
trend_B <- as.numeric(predict(fit_B, newdata=future_weeks))

# B residual là proxy shock, KHÔNG mặc định là mùa vụ thuần.
proxy_shock <- weekly$B[9:12] - trend_B
counterfactual_A_proxy <- trend_A + proxy_shock
A_residual <- weekly$A[9:12] - counterfactual_A_proxy

stopifnot(isTRUE(all.equal(
  trend_A, c(132, 136, 140, 144), tolerance=1e-10
)))
stopifnot(isTRUE(all.equal(
  trend_B, c(104, 107, 110, 113), tolerance=1e-10
)))
stopifnot(isTRUE(all.equal(
  proxy_shock, c(1, 2, 3, 4), tolerance=1e-10
)))
stopifnot(isTRUE(all.equal(
  counterfactual_A_proxy,
  c(133, 138, 143, 148), tolerance=1e-10
)))
stopifnot(isTRUE(all.equal(
  A_residual, c(12, 12, 9, 9), tolerance=1e-10
)))
stopifnot(isTRUE(all.equal(
  sum(A_residual), 42, tolerance=1e-10
)))

print(data.frame(
  week = 9:12,
  observed_A = weekly$A[9:12],
  proxy_counterfactual_A = counterfactual_A_proxy,
  descriptive_residual_A = A_residual
))
cat("Observed DiD/bookings per week:", did_per_week, "\n")
cat("Pre-period placebo/4 weeks:", placebo_4w, "\n")
cat("Conditional proxy residual/4 weeks:", sum(A_residual), "\n")

plot(
  weekly$week, weekly$A, type="b", pch=16,
  xlab="Tuần", ylab="Completed bookings/tuần",
  main="Quan sát A/B, launch trước tuần 9"
)
lines(weekly$week, weekly$B, type="b", pch=1, lty=2)
abline(v=8.5, lty=3)
legend(
  "topleft", c("Thị trường A", "Thị trường B"),
  lty=c(1,2), pch=c(16,1), bty="n"
)
```

**Rủi ro đọc sai:** Vì dữ liệu giả định cố tình có đường tuyến tính hoàn hảo trước chiến dịch, `lm` sẽ fit chính xác trong pre-period. Điều đó **không chứng minh xu hướng thực sẽ kéo dài tuyến tính** sau launch, càng không chứng minh phần dư là tác động nhân quả. Code không làm thay công việc chọn control và kiểm tra giả định.

### 22.1. Vì sao không đưa p-value trong ví dụ?

Chỉ có **hai thị trường** và 12 tuần cố ý cấu trúc gần như tất định, không phải tập đơn vị randomized độc lập. Một t-test trên 24 dòng có thể cho khoảng tin cậy trông chính xác nhưng không phản ánh variation ở cấp treatment unit. Để suy luận, cần số market clusters phù hợp hoặc một thiết kế/quy trình inference thời gian và đối chứng được biện minh độc lập.

## 23. SQL: dựng bảng market × week mà không nhân dòng

Trước khi thực hiện Python/R, warehouse cần đảm bảo:

1. **Booking canonical** theo `booking_id`, có `market_id` nhất quán, `completed_at` backend và trạng thái **đúng as-of**.
2. **Chi phí marketing** được phân bổ riêng theo `market_id × week_start_local`, có `allocation_id` không đúp, cùng currency và cost scope.
3. Calendar spine có đủ **12 tuần và 2 thị trường**; tổng **24 dòng** nếu cả hai nơi đều thuộc phạm vi.
4. Không join raw booking với từng impression/click/spend line trước khi tổng hợp, vì dễ nhân bookings hoặc chi phí theo số event.

### 23.1. Khung PostgreSQL-style: hai aggregate rồi mới join calendar

Giả định các view đã tồn tại trong hệ thống ứng dụng (không phải dữ liệu thực của bài):

- `canonical_bookings_asof(booking_id,market_id,completed_at,status_asof)`: mỗi booking một dòng, với snapshot đã nhất quán tới `01/11/2026 00:00+07`.
- `marketing_spend_allocations(allocation_id,market_id,week_start_local,allocated_cost_vnd)`: mỗi khoản chi chỉ xuất hiện một lần và được gán đúng tuần theo scope.
- Tất cả timestamp backend lưu kiểu `timestamptz`; tuần được xác định theo **Asia/Ho_Chi_Minh**, bắt đầu thứ Hai.

```sql
-- PostgreSQL-style illustrative SQL; không thực thi trên production.
WITH market_spine AS (
    SELECT v.market_id
    FROM (VALUES ('A'), ('B')) AS v(market_id)
),
week_spine AS (
    SELECT s.week_start::date AS week_start_local
    FROM generate_series(
        TIMESTAMP '2026-08-03 00:00:00',
        TIMESTAMP '2026-10-19 00:00:00',
        INTERVAL '7 days'
    ) AS s(week_start)
),
market_weeks AS (
    SELECT m.market_id, w.week_start_local
    FROM market_spine AS m
    CROSS JOIN week_spine AS w
),
bookings_by_week AS (
    SELECT
        b.market_id,
        date_trunc(
            'week',
            b.completed_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS week_start_local,
        COUNT(DISTINCT b.booking_id) AS completed_bookings
    FROM canonical_bookings_asof AS b
    WHERE b.status_asof = 'completed'
      AND b.completed_at >=
          TIMESTAMPTZ '2026-08-03 00:00:00+07'
      AND b.completed_at <
          TIMESTAMPTZ '2026-10-26 00:00:00+07'
      AND b.market_id IN ('A', 'B')
    GROUP BY b.market_id, 2
),
spend_by_week AS (
    SELECT
        s.market_id,
        s.week_start_local,
        SUM(s.allocated_cost_vnd) / 1000000.0
            AS spend_m_vnd
    FROM marketing_spend_allocations AS s
    WHERE s.week_start_local >= DATE '2026-08-03'
      AND s.week_start_local <= DATE '2026-10-19'
      AND s.market_id IN ('A', 'B')
    GROUP BY s.market_id, s.week_start_local
)
SELECT
    g.market_id,
    g.week_start_local,
    1 + (g.week_start_local - DATE '2026-08-03') / 7
        AS week_no,
    CASE
      WHEN g.week_start_local < DATE '2026-09-28'
      THEN 'pre' ELSE 'post'
    END AS period,
    COALESCE(b.completed_bookings, 0) AS completed_bookings,
    COALESCE(s.spend_m_vnd, 0) AS acquisition_spend_m_vnd
FROM market_weeks AS g
LEFT JOIN bookings_by_week AS b
  ON b.market_id = g.market_id
 AND b.week_start_local = g.week_start_local
LEFT JOIN spend_by_week AS s
  ON s.market_id = g.market_id
 AND s.week_start_local = g.week_start_local
ORDER BY week_no, g.market_id;
```

**Cảnh báo về `COALESCE(...,0)`:** Chỉ áp dụng sau khi QA xác nhận **nguồn booking/spend đầy đủ** và thiếu dòng thật sự đồng nghĩa **zero event/zero spend**. Nếu ETL hỏng, chưa ingest đủ hoặc một market không nằm trong phạm vi, `COALESCE` che mất missing và tạo xu hướng giả.

**Cảnh báo về `status_asof`:** Nếu chỉ query **trạng thái hiện tại** sau khi đã hoàn tiền/hủy trong tương lai, số quá khứ có thể thay đổi so với snapshot 01/11. Cần historical state reconstruction hoặc restatement policy, không gọi hai bản không cùng as-of là một chuỗi thời gian đồng nhất.

### 23.2. SQL kiểm tra nhân dòng và attribution

```sql
-- Booking canonical phải thực sự có một booking/record.
SELECT booking_id, COUNT(*) AS n
FROM canonical_bookings_asof
GROUP BY booking_id
HAVING COUNT(*) > 1;

-- Một allocation ID không được ghi chi phí hai lần.
SELECT allocation_id, COUNT(*) AS n
FROM marketing_spend_allocations
GROUP BY allocation_id
HAVING COUNT(*) > 1;

-- Một booking không được thuộc hai market trong cùng metric contract.
SELECT booking_id, COUNT(DISTINCT market_id) AS n_markets
FROM canonical_bookings_asof
GROUP BY booking_id
HAVING COUNT(DISTINCT market_id) > 1;
```

Nếu ba truy vấn bất thường trả dòng, phải điều tra trước khi cộng. Sau khi materialize kết quả market-week (trong quy trình triển khai thật), đối chiếu **24 dòng**, `A_{\mathrm{pre8}}=912`, `B_{\mathrm{pre8}}=724`, `A_{\mathrm{post4}}=604`, `B_{\mathrm{post4}}=444`, và spend A/B như mục 3. Kiểm tra rằng **các tuần bắt đầu thứ Hai**; window và timezone không bị đổi giữa hai view.

### 23.3. Không đo hiệu quả acquisition bằng join cùng tuần tùy tiện

Nếu muốn báo **qualified leads, new customers hoặc CAC của campaign**, cần một pipeline khác với cohort entry, unique identity, conversion windows, spend attribution và snapshot maturity phù hợp. Bảng `market-week bookings` ở trên **không tự cung cấp một acquisition conversion denominator**. Không viết `SUM(spend)/SUM(completed_bookings)` rồi đặt tên CAC nếu trong bookings có cả khách quay lại hoặc booking ảnh hưởng từ nhiều tuần trước.

## 24. Checklist quyết định: trước khi dùng kết quả để thay đổi ngân sách

Đối với báo cáo đánh giá chiến dịch, cần kiểm tra tối thiểu những điểm sau.

### 24.1. Hợp đồng đo lường

1. **Objective/estimand:** Đo **incremental bookings**, gross booking volume, new customers hay contribution margin? Có đang gọi attribution là causal lift không?
2. **Unit:** `booking_id` có unique không? Market, user, channel hoặc region được gán thống nhất?
3. **Time zero:** Ngày giờ ra mắt campaign có log độc lập? Có pre-registration của ngày launch và KPI không?
4. **Window:** Pre/post có cùng độ dài khi dùng totals? Tuần là Monday–Sunday theo business timezone?
5. **Outcome:** `completed` đã xác nhận backend, không phải click/booking attempt? Event retry/status update được xử lý?
6. **Snapshot:** Dữ liệu đã mature, late arrivals và refunds/cancellations có policy as-of?
7. **Population:** Quy mô eligible users/listings/markets có đổi không? Có báo **rate** khi mẫu số dịch chuyển?

### 24.2. Seasonality, spend và counterfactual

8. **Weekday mix:** Các cửa sổ daily có cùng cấu trúc weekday/weekend? Có missing days?
9. **Seasonal calendar:** Holiday, đầu tháng, kỳ học, lễ hội, local events và mùa du lịch có được ghi nhận trước khi nhìn post?
10. **Độ dài lịch sử:** Có đủ chu kỳ lặp cho **annual seasonality**? Nếu chỉ 8 tuần pre, có ghi hạn chế không?
11. **Pretrend:** Đồ thị A/B và gap A−B trước launch có drift không? Ví dụ này có **+1 booking/tuần**.
12. **Pre-placebo:** Có hiệu ứng giả trong pre-period không? Ở ví dụ **+16 bookings/4 tuần**.
13. **Budget:** A chi từ 40 lên 68 triệu (**+70%**) và B từ 32 lên 38 (**+18,75%**); có được trình bày cạnh outcome không?
14. **Spend mix:** Search/Social/referral, CPM/CPC, pacing và reach có đổi không?
15. **Co-intervention:** Product, price, supply, policy, marketing measurement có đổi trùng ngày launch?
16. **Control validity:** B có chịu shock riêng, chiến dịch khác, spend change và spillover từ A không?
17. **Sensitivity:** Kết quả có ổn khi đổi prewindow, phương pháp, donor markets, bỏ outlier/holiday weeks?
18. **Lag/adstock:** Booking trong tuần có thể đến từ media exposure các tuần trước không?

### 24.3. Suy luận, kinh tế và hành động

19. **Mô hình/giả định:** Có diễn giải điều kiện nhận diện của DiD/synthetic control/ITS thay vì chỉ fit p-value?
20. **Independence:** Có đúng đơn vị ngẫu nhiên hóa/cluster? Không dùng nhiều tuần cùng một thị trường như nhiều đơn vị treatment độc lập?
21. **Uncertainty:** Có interval/độ nhạy với assumptions, không tuyên bố chắc chắn từ cỡ mẫu nhỏ?
22. **Economics:** Có contribution margin, refunds, CAC theo đúng acquisition cohort, inventory và chất lượng khách?
23. **Privacy/data governance:** Có giới hạn sử dụng ID, attribution theo consent, báo missing/unknown thay vì giả khớp mọi thứ?
24. **Action threshold:** Quyết định mở rộng ngân sách có dựa trên **incremental value** và rủi ro, không chỉ observed bookings?
25. **Reproducibility:** Lưu code/query version, dataset snapshot, lịch campaign, cost scope và các giả định.

### 24.4. Mẫu tóm tắt khuyến nghị

> “Quan sát cho thấy A có **604 bookings** trong bốn tuần sau so **488** trong bốn tuần trước gần nhất (**+23,77%**). B tương ứng từ **386 lên 444** (**+15,03%**). DiD mô tả trên trung bình tuần là **+14,5 bookings/tuần**, nhưng trước chiến dịch gap A–B đã có **xu hướng +1 booking/tuần** và phép placebo pre-period cho **+16 bookings/bốn tuần**. Đồng thời spend A tăng **70%**, trong khi B tăng **18,75%**. Một phép ngoại suy có điều kiện cho dư **+42 bookings** trong bốn tuần, không loại được khác biệt ngân sách, supply, calendar shocks hoặc nhiễu đo lường. **Chưa có căn cứ kết luận số booking tăng là do riêng chiến dịch.** Đề xuất đối soát changes và triển khai geo-holdout/đối chứng nhiều thị trường trước khi điều chuyển ngân sách lớn.”

Mẫu này **cố tình không** dùng từ “incremental lift +42” để tránh biến residual từ mô hình chưa nhận diện thành claim causal.

## 25. Bài tập thực hành

Trừ khi bài tập nói rõ “**kịch bản độc lập**”, các câu dưới đây dùng **bảng 12 tuần** tại mục 3 và giả định hai thị trường A/B. Các ví dụ sessions trong mục 9 và mix chi tại mục 13.1 là **minh họa riêng**, không cộng dữ liệu khác grain vào bảng 12 tuần.

**Bài 1 — Khái niệm.** Phân biệt câu “bookings tăng sau campaign”, “ads ghi công bookings” và “campaign gây ra bookings tăng thêm”.

**Bài 2 — Thời gian.** Ngày ra mắt chiến dịch, tám tuần pre và bốn tuần post trong ví dụ là những khoảng nào? Một tuần được định nghĩa ra sao?

**Bài 3 — Tính tổng pre.** Tính tổng bookings và spend tại A, B trong cả tám tuần trước. Có nên so thẳng tổng pre8 với post4 không?

**Bài 4 — Baseline pre4.** Tính tổng bookings ở A/B của w5–w8.

**Bài 5 — Post4.** Tính tổng bookings ở A/B của w9–w12, rồi tính chênh lệch bookings so với pre4.

**Bài 6 — Tăng trưởng.** Tính phần trăm thay đổi bookings của A và B trong post4 so với pre4.

**Bài 7 — Ngân sách.** Tính spend pre4/post4 và tỷ lệ tăng chi của A/B. Điều gì làm so sánh creative-only trở nên khó?

**Bài 8 — Ratio vận hành.** Tính bookings/triệu VND cho A pre4 và post4. Tại sao chưa thể gọi đây là incremental ROAS hay CAC?

**Bài 9 — Pretrend.** Từ w1–w8, slope bookings/tuần của A và B là bao nhiêu? Gap A−B thay đổi ra sao?

**Bài 10 — Parallel trends.** Giả định parallel trends của DiD nói gì? Dữ liệu pre-period có ủng hộ chặt giả định ở thang mức tuyệt đối không?

**Bài 11 — DiD thô.** Tính DiD theo trung bình bookings/tuần khi so pre4/post4. Quy đổi sang tổng bốn tuần.

**Bài 12 — Placebo.** Giả sử chiến dịch “mở” trước w5; tính DiD giữa w1–w4 và w5–w8. Tại sao kết quả này cảnh báo?

**Bài 13 — Sensitivity window.** Nếu lấy pre8 thay vì pre4, DiD theo trung bình tuần là bao nhiêu? Vì sao không chọn cửa sổ chỉ để có kết quả cao?

**Bài 14 — Pretrend projection.** Từ đường pretrend, dự báo A/B tại w9–w12 bằng công thức `A_w=96+4w`, `B_w=77+3w`.

**Bài 15 — Common proxy.** Tính residual ở B: `B_{\mathrm{observed}}-B_{\mathrm{pretrend}}` cho bốn post-weeks. Tại sao không tự gọi residual này là mùa vụ thuần túy?

**Bài 16 — Proxy counterfactual.** Cộng B residual vào A pretrend để có `\widehat A_{0,w}`. Tính tổng A counterfactual proxy và chênh lệch A quan sát.

**Bài 17 — Hai kết quả khác nhau.** So DiD thô **+58 bookings** với proxy residual **+42 bookings** trong bốn tuần. Có thể chọn số nhỏ hơn/lớn hơn rồi gọi causal lift không?

**Bài 18 — Weekday effect (kịch bản độc lập).** Với sessions `(80,90,100,105,120,160,150)` từ thứ Hai tới Chủ Nhật, tính sessions/ngày trung bình của weekdays, weekends và phần trăm chênh lệch.

**Bài 19 — Annual seasonality.** Vì sao tám tuần pre không đủ ước lượng mùa vụ hằng năm? Nêu hai dữ liệu bổ sung có thể giúp.

**Bài 20 — Budget mix (minh họa mục 13.1).** Ở A, Paid Social spend share tăng từ 2/10 lên 5/16. Tính hai tỷ trọng và giải thích rủi ro mix shift.

**Bài 21 — Treatment definition.** Nếu campaign package **bao gồm tăng spend**, vì sao thêm spend hậu can thiệp vào regression có thể làm sai estimand total effect?

**Bài 22 — Data-quality QA.** Nêu ít nhất sáu kiểm tra đối với booking backend, media spend, week_start, market mapping, snapshot và completeness.

**Bài 23 — Thiết kế nhân quả.** Đề xuất thiết kế geo-experiment hoặc random holdout để ước lượng incrementality khi có nhiều thị trường. Nêu unit randomization, primary outcome, chi phí và guardrails.

**Bài 24 — Báo cáo.** Viết 5–7 câu cho marketing lead, gồm observed change của A/B, DiD thô, placebo, spend changes, cảnh báo pretrend, và một bước kiểm chứng tiếp.

## 26. Đáp án và gợi ý tự đối chiếu

1. **Before–after** là biến động quan sát; **attribution** gán credit theo rule; **incrementality** là khác biệt so với counterfactual nếu không có intervention. Chỉ loại cuối mới là phát biểu nhân quả khi thiết kế cho phép.
2. Launch **28/09/2026**; pre `[03/08,28/09)` gồm 8 tuần, post `[28/09,26/10)` gồm 4 tuần, giờ Việt Nam; tuần `[Monday\ 00{:}00,next\ Monday\ 00{:}00)`.
3. Pre8 **A=912 bookings, 80 triệu VND**, **B=724 bookings, 64 triệu VND**. Không so tổng pre8 trực tiếp post4 vì 8 tuần khác 4 tuần.
4. Pre4 A `116+120+124+128=\boxed{488}`; B `92+95+98+101=\boxed{386}`.
5. Post4 A `145+150+152+157=\boxed{604}`, B `105+109+113+117=\boxed{444}`; tăng **A=+116**, **B=+58**.
6. A `116/488\approx\boxed{23{,}77\%}`; B `58/386\approx\boxed{15{,}03\%}`.
7. A pre4=**40** và post4=**68** triệu (**+70%**); B pre4=**32**, post4=**38** triệu (**+18,75%**). Creative/targeting mới và thay đổi ngân sách đồng thời, khó tách effect.
8. A pre `488/40=\boxed{12{,}20}` bookings/triệu; post `604/68\approx\boxed{8{,}88}`. Đây là cùng-kỳ bookings/spend, không phải first-customer CAC hay causal incremental ROAS vì lags, returning bookings và attribution.
9. Pre slope A **+4 bookings/tuần**, B **+3**; gap `A-B=19+w` tăng **1/tuần**, từ **20 ở w1** lên **27 ở w8**.
10. Parallel trends đòi hỏi chênh lệch counterfactual giữa A/B sẽ biến thiên song song nếu không có campaign. Pre gap tăng rõ rệt ⇒ **cảnh báo không song song theo mức tuyệt đối**. Nhưng pretrend checks không chứng minh post assumptions.
11. DiD `(151-122)-(111-96{,}5)=\boxed{14{,}5}` bookings/tuần, tương ứng **58 bookings/bốn tuần**. Không tự gán là causal.
12. Pre1-4 A=**424**, B=**338**; pre5-8 A=**488**, B=**386**; placebo DiD `(488-424)-(386-338)=\boxed{16}` bookings/bốn tuần, dù chưa campaign. Đây là tín hiệu pretrend differential.
13. Pre8 bình quân A=`912/8=114`, B=`724/8=90,5`. DiD `(151-114)-(111-90{,}5)=\boxed{16{,}5}` bookings/tuần, khác pre4 **14,5**. Chọn window theo mục tiêu/định nghĩa đã chốt và báo sensitivity.
14. Pretrend A w9–12: **132, 136, 140, 144**; B: **104, 107, 110, 113**. Đây là **ngoại suy**, không quan sát counterfactual.
15. B observed w9–12 **105,109,113,117**, trừ B pretrend được **+1,+2,+3,+4**. Có thể chứa budget, supply, measurement và shock riêng, không thuần mùa vụ.
16. A proxy counterfactual **133,138,143,148**, tổng **562**; A thực tế **604**, residual `604-562=\boxed{42}` bookings, trung bình **10,5/tuần**.
17. **58** là DiD thô dưới implicit parallel trends; **42** là residual dưới giả định riêng về continuation slopes và B common-proxy. **Không** số nào được chọn tùy ý để khẳng định campaign caused lift.
18. Weekday mean `(80+90+100+105+120)/5=\boxed{99}` sessions/ngày; weekend `(160+150)/2=\boxed{155}`. Chênh lệch `155/99-1\approx\boxed{56{,}57\%}`.
19. Chỉ có một phần nhỏ của năm, chưa thấy chu kỳ lặp, dễ nhầm trend/shock với seasonality. Có thể thu thêm **nhiều năm daily/weekly history**, holiday/school calendar và đối chứng có demand cycle tương đồng.
20. Social share w8 `2/10=\boxed{20\%}`; w9 `5/16=\boxed{31{,}25\%}`. Đổi mix traffic có thể đổi booking conversion, không thể gọi mọi chênh lệch là effect creative.
21. Khi ngân sách tăng là một thành phần treatment, kiểm soát spend **sau can thiệp** có thể chặn một đường nhân quả cần đo (mediator) hoặc gây post-treatment bias. Muốn creative-only effect, giữ spend tương đồng bằng thiết kế.
22. Ví dụ: unique booking IDs, correct completed_at local timezone, canonical market mapping, dedup retries, status as-of và late logging maturity, weeks Monday không thiếu, spend allocation IDs unique, market-week aggregation riêng, cùng cost scope/currency.
23. Với đủ thị trường: **randomize thị trường/cluster** cho gói treatment/control, cân bằng baseline/supply, chống spillover, chốt ngân sách theo estimand. Primary outcome có thể **incremental completed bookings hoặc contribution margin/cluster** trong kỳ, guardrails refund/cancel, opt-out, support load, supply/price. Inference theo cluster và báo CI.
24. Bản đạt nêu A **488→604 (+116, 23,77%)**, B **386→444 (+58,15,03%)**, DiD **+14,5/tuần**, pre-placebo **+16/4 tuần**, pre gap **+1/tuần**, spend A **+70%**, B **+18,75%**, proxy residual **42** chỉ mang tính điều kiện, và khuyến nghị geo holdout/đối chứng tốt hơn trước khi scale.

## 27. Ghi nhớ

- **Trước khi nói chiến dịch có tác động**, kiểm tra **mùa vụ và calendar shocks, thay đổi ngân sách/media mix, xu hướng trước chiến dịch và độ trưởng thành dữ liệu**.
- **Attribution khác incrementality:** click hoặc bookings được ghi công theo rule không tự là bookings mà chiến dịch tạo thêm.
- So cùng **độ dài tuần/kỳ**, timezone, event definition và as-of; không dùng tổng **8 tuần trước** so thẳng tổng **4 tuần sau**.
- Trong ví dụ giả định, A bookings tăng **488→604 (+116)** ở pre4/post4, B **386→444 (+58)**; spend A tăng **40→68 triệu (+70%)**, B **32→38 triệu (+18,75%)**.
- **Pretrends A/B không song song theo mức booking**: A +4/tuần, B +3/tuần; gap A−B tăng **1 booking/tuần** từ trước. Placebo ở pre-period tạo **+16 bookings/bốn tuần** dù không có campaign.
- **DiD thô = 14,5 bookings/tuần (58/4 tuần)**. Một proxy counterfactual có điều kiện, ngoại suy pretrend và lấy B residual làm common shock, cho **42 bookings/4 tuần**. **Cả hai không phải causal lift đã xác nhận**.
- **Spend/bookings cùng tuần** chỉ là tỷ số vận hành, không phải CAC theo lead cohort hay incremental ROAS; creative-only effect và total campaign-package effect là **hai estimands khác nhau**.
- Với ít thị trường và ngắn lịch sử, **không dùng p-value hoặc một mô hình phức tạp để che lấp giới hạn nhận diện**. Ưu tiên geo holdout/randomization, nhiều đối chứng, pre-registered outcomes, inference theo đúng unit và sensitivity checks.
- Chuyển quan sát thành khuyến nghị có căn cứ bằng **giả định công khai, số học có thể đối soát, guardrails về margin/chất lượng và mức độ bất định** — không chỉ dựa vào biểu đồ tăng trưởng đẹp.





