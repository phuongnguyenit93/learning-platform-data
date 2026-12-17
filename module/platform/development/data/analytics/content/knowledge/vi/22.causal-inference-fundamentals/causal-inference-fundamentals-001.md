# Phân biệt tương quan, dự đoán và tác động nhân quả

> **Chương:** Cơ sở suy luận nhân quả  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Ba câu hỏi gần giống nhau nhưng không thể trả lời thay nhau

Giả sử nhóm tiếp thị của một nền tảng cho thuê quan sát thấy khách **được gửi voucher giảm phí** hoàn tất đơn nhiều hơn khách **không được gửi**. Một báo cáo viết:

> “Gửi voucher khiến khách hoàn tất thuê nhiều hơn 35 điểm phần trăm.”

Có thể câu này đúng, sai hoặc chưa đủ căn cứ. Trước tiên phải phân biệt ba dạng câu hỏi:

1. **Tương quan / liên hệ (association):** Trong dữ liệu đã quan sát, người được gửi voucher và người không được gửi có **tỷ lệ hoàn tất khác nhau không**?
2. **Dự đoán (prediction):** Với thông tin hiện có trước thời điểm ra quyết định, có thể **dự đoán ai sẽ hoàn tất thuê** chính xác đến đâu?
3. **Tác động nhân quả (causal effect):** Nếu **chủ động gửi voucher** thay vì không gửi **cho cùng loại người dùng**, xác suất hoàn tất thuê **sẽ thay đổi bao nhiêu**?

Một mô hình dự đoán có thể dự đoán rất tốt mà không trả lời được “điều gì xảy ra nếu can thiệp”. Một tương quan rất mạnh cũng có thể do **chọn người nhận**, do đặc điểm nền hoặc do sai lệch dữ liệu chứ không phải tác động của voucher.

**Thông điệp của bài:** trước khi chọn mô hình, hãy xác định **động từ trong câu hỏi kinh doanh**: “đi kèm”, “dự báo” hay “làm thay đổi”. Chọn sai loại câu hỏi có thể khiến doanh nghiệp triển khai chương trình tốn kém chỉ vì một tín hiệu quan sát.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Viết lại câu hỏi nghiệp vụ theo **association**, **prediction** và **causal effect**, kèm đúng đại lượng cần tính.
- Phân biệt **tỷ lệ có điều kiện** với **xác suất dưới can thiệp**; hiểu ký hiệu `do(T=t)`.
- Nhận diện **confounding**, **Simpson's paradox**, **selection bias**, **reverse causation**, **mediator** và **collider**.
- Định nghĩa **potential outcomes**, **ATE**, **ATT** và mục tiêu dự đoán; nêu vấn đề **không quan sát được phản thực**.
- Tính tay tỷ lệ thô, tỷ lệ theo nhóm và tỷ lệ **chuẩn hóa theo cùng cơ cấu** trên một bộ dữ liệu nhất quán.
- Giải thích vì sao điều chỉnh theo biến quan sát được **chưa đủ** nếu giả định nhận dạng nhân quả không được hỗ trợ.
- Thiết kế A/B ngẫu nhiên và nhận biết khi nào cần phương pháp quan sát như matching/IPW, DiD, RD.
- Tái lập phép đối soát bằng Python, R, SQL; trình bày kết luận và giới hạn theo mức bằng chứng.

**Dữ liệu trong bài hoàn toàn giả định để học tập**; không mô tả người dùng hay chiến dịch thực của bất kỳ doanh nghiệp nào.

## 2. Tình huống xuyên suốt: gửi voucher và hoàn tất thuê trong 14 ngày

Một đội tăng trưởng gửi voucher cho những khách **có ý định thuê cao** thường xuyên hơn, vì họ được đánh giá có khả năng hoàn tất sớm. Sau chiến dịch, nhóm muốn biết có nên gửi voucher rộng hơn hay không.

Chốt dữ liệu giả định:

| Thành phần | Quy ước |
| --- | --- |
| Đơn vị phân tích | **Một người dùng** đủ điều kiện, không phải một dòng đơn hàng |
| Treatment \(T\) | `T=1`: hệ thống **đã gửi voucher** trước cửa sổ theo dõi; `T=0`: không gửi |
| Treatment không phải | **Đã sử dụng voucher**, vì dùng voucher có thể xảy ra sau khi bắt đầu thuê |
| Outcome \(Y\) | `Y=1` nếu có **ít nhất một đơn COMPLETED hợp lệ trong 14 ngày** kể từ mốc chiến dịch; ngược lại 0 |
| Biến nền \(C\) | `prior_intent=high/low` xác định từ hành vi **trước khi gửi voucher** |
| Thiết kế | **Quan sát, không ngẫu nhiên hóa**: đội tiếp thị ưu tiên gửi voucher cho người có ý định thuê cao |
| Quần thể mô tả gần | **400** người trong cohort chiến dịch được chốt, gồm 200 người high và 200 người low |
| Thời gian | Một chiến dịch giả định tháng 10/2026; chỉ phân tích khi mọi người có đủ 14 ngày theo dõi |
| Kiểm soát nguồn | Một user có một trạng thái treatment và một cờ outcome; loại tài khoản test trước khi tạo khung |
| Câu hỏi nhân quả | Nếu gửi **cho toàn bộ 400 người đủ điều kiện** so với **không gửi cho ai**, tỷ lệ hoàn tất kỳ vọng thay đổi bao nhiêu? |

**Điều kiện nguồn:** cờ `prior_intent` đã được tính trước khi voucher của chiến dịch này được gửi, không dùng click voucher, redemption hoặc completed để định nghĩa intent.

**Quan trọng:** không có biến ngẫu nhiên `assignment` trong bộ ví dụ. Việc gửi voucher do chính sách nhắm mục tiêu quyết định, nên không thể mặc định hai nhóm có cùng đặc điểm nền.

## 3. Bảng dữ liệu gốc: 400 người và bốn ô phân tầng

Dữ liệu được tổng hợp ở cấp **người × nhóm intent × trạng thái gửi**, với số hoàn tất thuê:

| Ý định thuê trước chiến dịch | Đã gửi voucher \(T=1\) | Hoàn tất trong nhóm gửi | Không gửi \(T=0\) | Hoàn tất trong nhóm không gửi |
| --- | ---: | ---: | ---: | ---: |
| **High** | **180** | **108** | **20** | **13** |
| **Low** | **20** | **2** | **180** | **27** |
| **Tổng** | **200** | **110** | **200** | **40** |

Có thể kiểm tra ngay:

- Người high: 180 + 20 = **200**.
- Người low: 20 + 180 = **200**.
- Người đã gửi: 180 + 20 = **200**, hoàn tất 108 + 2 = **110**.
- Người không gửi: 20 + 180 = **200**, hoàn tất 13 + 27 = **40**.
- Tổng hoàn tất: 110 + 40 = **150/400**, tức **37,5%** của cohort.
- Trong từng ô, số hoàn tất không vượt số người.

Tỷ lệ gửi voucher có điều kiện theo intent:

\[
P(T=1\mid C=\mathrm{high})=\frac{180}{200}=90\%,
\]

\[
P(T=1\mid C=\mathrm{low})=\frac{20}{200}=10\%.
\]

**Đây là chênh lệch rất lớn về cơ hội nhận voucher** giữa hai nhóm. Nó là tín hiệu đầu tiên cho thấy nhóm gửi và nhóm không gửi **không hoán đổi được** trước khi xem outcome.

## 4. Tương quan: mô tả điều gì đã đi cùng điều gì trong dữ liệu?

Trong bộ ví dụ, tỷ lệ hoàn tất **thô**, chưa phân tầng, là:

\[
P(Y=1\mid T=1)=\frac{110}{200}=\boxed{55\%},
\]

\[
P(Y=1\mid T=0)=\frac{40}{200}=\boxed{20\%}.
\]

Chênh lệch quan sát:

\[
\boxed{
D_{\mathrm{observed}}
=P(Y=1\mid T=1)-P(Y=1\mid T=0)
=55\%-20\%=+35\ \text{điểm phần trăm}.
}
\]

Tỷ số tỷ lệ (risk ratio) thô:

\[
RR_{\mathrm{observed}}=\frac{0{,}55}{0{,}20}
=\boxed{2{,}75}.
\]

Odds ratio thô:

\[
OR_{\mathrm{observed}}
=\frac{110/90}{40/160}
=\frac{110\cdot160}{90\cdot40}
\approx\boxed{4{,}89}.
\]

Đây đều là **đặc điểm của dữ liệu quan sát**. Chúng trả lời những câu như “nhóm nhận voucher có tỷ lệ hoàn tất cao hơn bao nhiêu?”, chứ **không tự xác định** kết quả nếu nhóm không gửi được can thiệp để nhận voucher.

### Tên gọi quan trọng

- **Risk difference thô:** 55% − 20% = **+35 điểm phần trăm**.
- **Relative lift thô:** \((0{,}55-0{,}20)/0{,}20=175\%\) *so với nhóm không gửi*.
- **Risk ratio thô:** **2,75 lần**.
- **Odds ratio thô:** khoảng **4,89**.

**Không đánh đồng** \(+35\) điểm phần trăm với “tăng 35%” hay với OR = 4,89. Quan trọng hơn, **không gắn chữ “do voucher gây ra” vào bất kỳ số nào** chỉ từ bảng này.

## 5. Nhìn theo nhóm: Simpson's paradox xuất hiện

Khi phân tầng theo **ý định trước chiến dịch**, tỷ lệ đổi hướng:

| Nhóm trước chiến dịch | Tỷ lệ hoàn tất khi đã gửi | Tỷ lệ hoàn tất khi không gửi | Chênh lệch trong nhóm |
| --- | ---: | ---: | ---: |
| **High** | 108/180 = **60%** | 13/20 = **65%** | **−5 điểm phần trăm** |
| **Low** | 2/20 = **10%** | 27/180 = **15%** | **−5 điểm phần trăm** |
| **Gộp thô** | 110/200 = **55%** | 40/200 = **20%** | **+35 điểm phần trăm** |

**Trong cả hai nhóm intent, tỷ lệ hoàn tất của người được gửi lại thấp hơn 5 điểm phần trăm; nhưng khi gộp, nhóm gửi cao hơn 35 điểm phần trăm.**

Đây là một minh họa của **Simpson's paradox (đảo chiều khi gộp nhóm)**: chênh lệch tổng thể và chênh lệch theo từng nhóm có thể đi **ngược hướng** vì **cơ cấu nhóm khác nhau** giữa hai phía so sánh.

Tại sao?

- Trong người đã gửi voucher, **90%** thuộc high (180/200).
- Trong người không gửi, chỉ **10%** thuộc high (20/200).
- High có xác suất hoàn tất **cao hơn low** dù xét ở nhóm nào.
- Khi gộp, nhóm đã gửi chứa **nhiều người high sẵn có khả năng hoàn tất cao**, làm tỷ lệ thô 55% lớn hơn 20%.

**Simpson's paradox không tự chứng minh tác động thực là âm 5 điểm phần trăm.** Nó chứng minh rằng **chênh lệch thô phụ thuộc cơ cấu**, và cần thiết kế/giả định nhân quả riêng để xem phần nào là tác động thực.

## 6. Cách tỷ lệ gộp hình thành từ các tỷ lệ theo nhóm

Với \(C\) là `prior_intent\), quy tắc xác suất toàn phần:

\[
P(Y=1\mid T=t)
=\sum_c P(Y=1\mid T=t,C=c)\,P(C=c\mid T=t).
\]

**Nhóm đã gửi** có 90% high và 10% low:

\[
\begin{aligned}
P(Y=1\mid T=1)
&=0{,}90(0{,}60)+0{,}10(0{,}10)\\
&=0{,}54+0{,}01
=\boxed{0{,}55}.
\end{aligned}
\]

**Nhóm không gửi** có 10% high và 90% low:

\[
\begin{aligned}
P(Y=1\mid T=0)
&=0{,}10(0{,}65)+0{,}90(0{,}15)\\
&=0{,}065+0{,}135
=\boxed{0{,}20}.
\end{aligned}
\]

Hai phép tính **đúng về mô tả**. Điều gây nhầm lẫn là mỗi vế dùng **một bộ trọng số phân khúc khác nhau**.

Muốn so sánh “cùng một cơ cấu người dùng” theo hướng chuẩn hóa, phải dùng **cùng trọng số mục tiêu** ở cả hai phía. Tuy nhiên, việc làm đó chỉ tạo một **chênh lệch đã chuẩn hóa**; để gọi là tác động nhân quả cần thêm các giả định ở mục 13.

## 7. Chuẩn hóa về cùng cơ cấu: từ +35 thành −5 điểm phần trăm

Trong toàn bộ cohort 400 người:

\[
P(C=\mathrm{high})=\frac{200}{400}=0{,}5,\qquad
P(C=\mathrm{low})=\frac{200}{400}=0{,}5.
\]

Sử dụng **cùng phân phối intent của cohort** để tạo hai tỷ lệ đã chuẩn hóa:

\[
\begin{aligned}
r_1^{\mathrm{std}}
&=0{,}5\cdot0{,}60+0{,}5\cdot0{,}10\\
&=\boxed{35\%};
\end{aligned}
\]

\[
\begin{aligned}
r_0^{\mathrm{std}}
&=0{,}5\cdot0{,}65+0{,}5\cdot0{,}15\\
&=\boxed{40\%}.
\end{aligned}
\]

Chênh lệch chuẩn hóa:

\[
\boxed{
D_{\mathrm{std}}=35\%-40\%
=-5\ \text{điểm phần trăm}.
}
\]

| Cách so sánh | Voucher gửi | Không gửi | Chênh lệch |
| --- | ---: | ---: | ---: |
| **Thô**, mỗi phía dùng cơ cấu quan sát riêng | **55%** | **20%** | **+35 pp** |
| **Chuẩn hóa**, cả hai phía dùng cơ cấu high/low = 50/50 | **35%** | **40%** | **−5 pp** |

Như vậy, đổi từ trọng số **90/10 vs 10/90** thành **50/50 cho cả hai phía** đã đảo dấu chênh lệch.

**Đọc đúng kết quả:**

> “Sau khi chuẩn hóa hai tỷ lệ theo cùng cơ cấu high/low của cohort, chênh lệch quan sát theo điều kiện là −5 điểm phần trăm.”

**Chưa nên viết:**

> “Voucher làm giảm hoàn tất thuê 5 điểm phần trăm.”

Vì chuẩn hóa chỉ cho **ước lượng nhân quả** nếu mọi yếu tố gây nhiễu liên quan đã được đo/điều chỉnh đúng, hai lựa chọn treatment đều có cơ hội xuất hiện trong mỗi phân khúc, outcome và treatment được định nghĩa phù hợp, và các điều kiện nhận dạng khác được thỏa.

Trong ví dụ, nhóm high chỉ có **20 người không gửi**, nhóm low chỉ có **20 người đã gửi**; các tỷ lệ **13/20** và **2/20** còn nhiều bất định lấy mẫu. Chênh lệch đã chuẩn hóa **không phải một chân lý chắc chắn**.

## 8. Dự đoán: “Ai sẽ hoàn tất?”, không phải “Nên gửi voucher cho ai?”

Mục tiêu của một bài toán dự đoán có thể là:

\[
\hat f(X)\approx P(Y=1\mid X),
\]

trong đó \(X\) gồm các đặc điểm **có sẵn tại thời điểm chấm điểm** (hành vi trước chiến dịch, lịch sử thuê, thiết bị...) và \(Y\) là có hoàn tất trong 14 ngày hay không.

Một mô hình học từ dữ liệu quan sát có thể phát hiện:

- Người có `prior_intent=high` thường hoàn tất nhiều hơn low.
- Người được gửi voucher thường xuất hiện trong nhóm high.
- Kênh, vùng, loại tài sản và hành vi trước đó cùng dự đoán tỷ lệ hoàn tất.

Nếu mô hình đánh giá trên **cohort có chính sách gửi voucher giống trước đây**, một dự đoán tốt có thể hỗ trợ dự báo khối lượng đơn, ưu tiên nhân sự hoặc quản lý năng lực vận hành.

Nhưng câu hỏi “**nên gửi voucher cho ai để tạo thêm đơn?**” là câu hỏi **tác động điều trị riêng theo người/nhóm**, chứ không chỉ xác suất người ấy hoàn tất.

### Hai con số không giống nhau

- \(\hat P(Y=1\mid T=1,C=\mathrm{high})\approx60\%\): **tỷ lệ quan sát** của nhóm high đã được gửi.
- \(P(Y(1)=1\mid C=\mathrm{high})\): xác suất hoàn tất của **toàn bộ người high nếu đều được gửi**, là đại lượng **phản thực** có thể cần nhận dạng.

Hai số **có thể bằng nhau** nếu giả định nhân quả phù hợp, nhưng **không được mặc định bằng nhau**.

### Dự đoán được đánh giá bằng gì?

Một pipeline dự đoán cần:

- **Tập train/validation/test** tách theo thời gian hoặc đơn vị hợp lý, tránh cùng người xuất hiện qua nhiều tập một cách rò rỉ.
- **Độ hiệu chuẩn (calibration):** trong nhóm được dự đoán xác suất 0,6, tỷ lệ thực có gần 0,6 không?
- **Brier score, log loss:** chấm chất lượng xác suất.
- **ROC-AUC/PR-AUC:** khả năng xếp hạng, đặc biệt khi tỷ lệ thành công mất cân bằng.
- **Đánh giá theo phân khúc và drift:** mô hình có ổn định qua kỳ mới/chính sách gửi khác không?
- **Feature availability:** chỉ dùng biến có thể biết trước thời điểm ra quyết định.

**Điểm đánh giá dự đoán cao không chứng minh uplift hoặc tác động nhân quả.** Một mô hình có thể học rất tốt chính sách nhắm khách high của lịch sử rồi dự đoán “voucher liên quan đến đơn”, nhưng không biết điều gì sẽ xảy ra khi chuyển voucher sang nhóm low.

## 9. Tương quan và dự đoán có giá trị riêng trong kinh doanh

Không nên vì quan tâm suy luận nhân quả mà coi tất cả tương quan/dự đoán là vô ích.

| Nhu cầu nghiệp vụ | Loại câu hỏi phù hợp | Một chỉ số/đầu ra |
| --- | --- | --- |
| Báo cáo tình hình chiến dịch vừa chạy | **Mô tả / liên hệ** | Tỷ lệ hoàn tất theo trạng thái voucher, cơ cấu intent |
| Ước lượng số đơn tuần tới dưới chính sách hiện tại | **Dự đoán** | Xác suất hoàn tất được kiểm định ngoài mẫu, tổng dự báo |
| Phát hiện nhóm cần hỗ trợ sớm | **Dự đoán** | Nguy cơ không hoàn tất / xác suất rời bỏ |
| Quyết định có tăng ngân sách gửi voucher không | **Nhân quả** | Hiệu ứng nếu gửi thêm so với không gửi, sau chi phí |
| Chọn nhóm mà voucher **tạo thêm** nhiều hoàn tất nhất | **Nhân quả dị biệt** | CATE/uplift theo nhóm, có thiết kế xác nhận |
| Báo cáo “voucher đi cùng tỷ lệ hoàn tất cao” | **Liên hệ** | +35 pp thô, có chú thích không nhân quả |
| Báo cáo “voucher gây tăng 35 pp” | **Nhân quả** | Cần thiết kế nhận dạng; bảng hiện tại không đủ |

Một mô hình dự đoán vận hành tốt có thể là đầu vào của **một hệ thống ra quyết định**, nhưng để tối ưu can thiệp phải xét **đáp ứng dưới các hành động khác nhau**, chứ không chỉ xác suất outcome dưới chính sách đã quan sát.

## 10. Tác động nhân quả: phải đặt câu hỏi phản thực

Với người dùng \(i\), ký hiệu:

- \(Y_i(1)\): outcome hoàn tất trong 14 ngày **nếu người đó được gửi voucher**.
- \(Y_i(0)\): outcome tương ứng **nếu người đó không được gửi voucher**.
- \(T_i\in\{0,1\}\): hành động **thực tế đã xảy ra**.
- \(Y_i\): outcome **đã quan sát**.

Theo **consistency** khi treatment được định nghĩa rõ:

\[
\boxed{
Y_i=T_iY_i(1)+(1-T_i)Y_i(0).
}
\]

Mỗi người có hai kết quả **tiềm năng**, nhưng trong thực tế thường chỉ quan sát được **một** kết quả ứng với hành động đã xảy ra.

| Người | Đã gửi \(T\) | Quan sát được | Phản thực không quan sát được |
| --- | ---: | --- | --- |
| U01 | 1 | \(Y_{01}(1)\) | \(Y_{01}(0)\) |
| U02 | 0 | \(Y_{02}(0)\) | \(Y_{02}(1)\) |

Không thể quay ngược thời gian và gửi/không gửi voucher của **cùng một người trong đúng cùng hoàn cảnh** để quan sát cả hai trạng thái. Đây là **fundamental problem of causal inference**: mỗi đơn vị chỉ thể hiện một nhánh của thế giới phản thực.

Tác động cá nhân:

\[
\tau_i=Y_i(1)-Y_i(0).
\]

Vì \(Y_i(t)\) là 0/1 trong bài, \(\tau_i\) có thể là −1, 0 hoặc +1. Nhưng thông thường **không xác định được \(\tau_i\) của từng cá nhân** từ một lần quan sát.

Vì vậy các bài toán thực tế hay nhắm tác động **trung bình** thay vì khẳng định chắc điều gì đã xảy ra với từng khách.

## 11. ATE, ATT và CATE: “tác động” của ai?

### 11.1. Average Treatment Effect (ATE)

\[
\boxed{
ATE=E[Y(1)-Y(0)].
}
\]

Trong bài, đối tượng mục tiêu là **400 người thuộc cohort được xác định** hoặc một quần thể lớn hơn có điều kiện phù hợp, nhưng phải ghi rõ.

**Câu hỏi tương ứng:** nếu gửi voucher cho toàn bộ người trong quần thể mục tiêu so với không gửi cho ai, xác suất hoàn tất trung bình khác nhau bao nhiêu?

### 11.2. Average Treatment Effect on the Treated (ATT)

\[
\boxed{
ATT=E[Y(1)-Y(0)\mid T=1].
}
\]

ATT hỏi về **những người đã thực sự được gửi**. Nó có thể khác ATE nếu hiệu ứng thay đổi theo intent, điều kiện thu nhập, loại đơn hoặc nhóm khách.

### 11.3. Conditional Average Treatment Effect (CATE)

\[
\boxed{
CATE(c)=E[Y(1)-Y(0)\mid C=c].
}
\]

CATE theo high/low có thể giúp quyết định nhóm nào được hưởng lợi nhiều hơn — **nếu** ước lượng được theo thiết kế nhận dạng phù hợp và mẫu đủ mạnh.

### 11.4. Không được đổi estimand âm thầm

- Phân tích **người đã dùng voucher** không phải mặc định tác động của việc **gửi voucher**.
- Phân tích **chỉ người đã hoàn tất** không thể trả lời tác động lên **tỷ lệ hoàn tất**.
- Phân tích **khách high** không tự áp dụng cho **mọi khách**.
- **ATT** của những người đã được tiếp thị nhắm đến có thể khác **ATE** khi mở rộng chiến dịch.
- Trong RCT có không tuân thủ (noncompliance), **ITT** đo tác động của **phân bổ**; tác động của **thực sự sử dụng** cần estimand/phương pháp khác.

Nhất quán giữa **hành động can thiệp, mẫu số và quần thể** là điều kiện của một câu trả lời nhân quả có nghĩa.

## 12. Quan sát T=1 không giống “can thiệp đặt T=1”

Trong ngôn ngữ mô hình nhân quả, ta phân biệt:

\[
P(Y=1\mid T=1)
\]

với

\[
\boxed{P(Y=1\mid \operatorname{do}(T=1))}.
\]

- \(P(Y=1\mid T=1)\): trong dữ liệu đã phát sinh theo **chính sách hiện tại**, tỷ lệ hoàn tất của những người **đã được gửi**.
- \(P(Y=1\mid\operatorname{do}(T=1))\): kết quả khi **chủ động đặt hành động gửi voucher** theo một can thiệp xác định, thay vì để chính sách nhắm mục tiêu lịch sử quyết định.

Nếu người high có nhiều khả năng được gửi, điều kiện `T=1` đồng thời **lọc ra nhiều người high**. Can thiệp `do(T=1)` đối với toàn bộ 400 người **không lọc đối tượng theo chính quy tắc ấy**.

Khi can thiệp có thể xác định rõ và các điều kiện nhận dạng đáp ứng, ta mới ước lượng được:

\[
ATE=P(Y=1\mid\operatorname{do}(T=1))
-P(Y=1\mid\operatorname{do}(T=0)).
\]

**Ký hiệu `do` không tự làm phát sinh dữ liệu phản thực.** Nó nói rõ **câu hỏi**; việc trả lời còn phụ thuộc thiết kế và giả định.

## 13. Những giả định nhận dạng cần có để chuẩn hóa thành ước lượng nhân quả

Nếu chỉ dùng dữ liệu quan sát và biến \(C=\mathrm{prior\_intent}\), công thức g-computation/standardization:

\[
\boxed{
E[Y(t)]=\sum_c E[Y\mid T=t,C=c]P(C=c)
}
\]

được diễn giải **nhân quả** khi có ít nhất các điều kiện:

### 13.1. Consistency — treatment được định nghĩa đủ rõ

Nếu \(T=t\) là hành động đã xảy ra, outcome quan sát phản ánh \(Y(t)\) theo cùng định nghĩa can thiệp.

Trong thực tế, “được gửi voucher” có thể gồm nhiều phiên bản: mệnh giá khác nhau, thời điểm khác nhau, kênh gửi khác nhau. Nếu trộn các phiên bản mà không nêu quy tắc, \(Y(1)\) có thể **không phải một treatment nhất quán**.

### 13.2. Conditional exchangeability / no unmeasured confounding

\[
\boxed{
(Y(0),Y(1))\ \perp\!\!\!\perp\ T\mid C.
}
\]

Sau khi biết \(C\), việc có được gửi voucher được coi là **không còn liên quan** đến các outcome phản thực theo giả định. Nghĩa là high nhận và không nhận có thể so với nhau, tương tự low, nếu **không còn yếu tố gây nhiễu chưa đo**.

Đây là **giả định khó kiểm chứng hoàn toàn bằng dữ liệu quan sát**. Ví dụ giá thuê, khả năng chi trả, thời gian cần thuê hoặc một ưu đãi trước đó có thể tác động cả lựa chọn gửi và hoàn tất dù `prior_intent` đã có.

### 13.3. Positivity / overlap

\[
0<P(T=t\mid C=c)<1
\]

cho mỗi trạng thái treatment và phân khúc có người trong quần thể mục tiêu.

Trong ví dụ, high có gửi **180**, không gửi **20**; low có gửi **20**, không gửi **180**. Positivity **không bị vi phạm hoàn toàn**, vì ô nào cũng có người. Nhưng **overlap yếu**: chỉ 10% high không gửi và 10% low được gửi, nên ước lượng trong những ô đó ít ổn định hơn.

### 13.4. No interference / quy tắc tác động giữa người dùng

Cách đặt \(Y_i(t)\) giả định outcome của người \(i\) không bị ảnh hưởng bởi việc **người khác** nhận voucher, hoặc mô hình can thiệp đã nêu rõ các ảnh hưởng ấy.

Nếu voucher khiến nguồn cung tài sản hữu hạn bị chiếm nhanh, gửi voucher cho người A có thể làm người B không thuê được. Khi đó can thiệp “gửi cho mọi người” có tác động mạng lưới/chung thị trường cần phương pháp phù hợp.

### 13.5. Chất lượng đo và đúng mốc thời gian

- C được đo **trước** treatment.
- T=1 thực sự là **đã gửi**, không là “đã dùng” sau outcome.
- Y được chốt cùng cửa sổ 14 ngày và trạng thái COMPLETED.
- Người dùng đủ điều kiện được ghi nhận, không bị mất hàng chỉ vì không có event.
- Có cùng định nghĩa giữa các nhóm và không có chọn lọc sau treatment.

**Chỉ khi các điều kiện phù hợp**, \(D_{\mathrm{std}}=-5\) điểm phần trăm có thể là một **ước lượng ATE** cho cohort đã định nghĩa. Nếu không, nó chỉ là một **chênh lệch mô tả đã chuẩn hóa theo C**.

## 14. DAG: thấy các đường gây nhiễu trước khi chọn biến điều chỉnh

**Directed Acyclic Graph (DAG)** là sơ đồ các quan hệ nhân quả được **giả định** theo kiến thức về cơ chế. Nó giúp nêu lý do chọn biến điều chỉnh, chứ **không phải bằng chứng xác minh các mũi tên chỉ từ dữ liệu**.

### 14.1. DAG tối giản có confounder đã quan sát

~~~mermaid
flowchart LR
    C["Ý định trước chiến dịch C"] --> T["Được gửi voucher T"]
    C --> Y["Hoàn tất thuê Y"]
    T --> Y
~~~

Ở đây có đường gây nhiễu **T ← C → Y**. Nếu C là **tập biến đủ** chặn tất cả đường backdoor và các giả định ở mục 13 thỏa, ta có thể điều chỉnh C.

### 14.2. DAG có yếu tố chưa đo

~~~mermaid
flowchart LR
    C["Ý định trước chiến dịch C"] --> T["Gửi voucher T"]
    C --> Y["Hoàn tất Y"]
    U["Khả năng chi trả chưa đo U"] --> T
    U --> Y
    T --> Y
~~~

Điều chỉnh C **không chặn** đường **T ← U → Y**. Vì U chưa quan sát, chuẩn hóa chỉ theo high/low không bảo đảm loại hết bias.

**Không tự khẳng định U có tồn tại hay tác động mạnh đúng như sơ đồ trong dữ liệu thật**; đây là một khả năng cần xét bằng hiểu biết nghiệp vụ, đặc tả nguồn và phân tích độ nhạy.

### 14.3. Điều chỉnh không phải “thêm càng nhiều cột càng tốt”

Các cột như **mở voucher**, **nhập mã**, **click trang thanh toán** phát sinh **sau khi gửi**. Chúng có thể là biến trung gian, biến chọn lọc hoặc collider. Điều chỉnh bừa bãi có thể làm sai estimand và mở đường bias.

Quyết định điều chỉnh cần dựa vào **thứ tự thời gian, câu hỏi tác động tổng hay tác động trực tiếp, và DAG hợp lý**; không chỉ dựa vào tương quan mạnh với outcome.

## 15. Confounder, mediator và collider: ba vai trò khác nhau

### 15.1. Confounder — nguyên nhân chung trước treatment

Một confounder \(C\) là yếu tố có thể ảnh hưởng **cả T và Y**, thường đo trước T:

~~~mermaid
flowchart LR
    C["C: ý định thuê trước đó"] --> T["T: được gửi voucher"]
    C --> Y["Y: hoàn tất"]
    T --> Y
~~~

Điều chỉnh một **tập confounder đủ** có thể giúp chặn đường backdoor. Không phải mọi biến liên quan đến Y đều là confounder.

### 15.2. Mediator — một phần đường tác động

Voucher có thể khiến người dùng **mở trang ưu đãi**, từ đó hoàn tất thuê:

~~~mermaid
flowchart LR
    T["T: gửi voucher"] --> M["M: mở trang ưu đãi"]
    M --> Y["Y: hoàn tất"]
    T --> Y
~~~

Khi cần **tổng tác động của việc gửi**, điều chỉnh M có thể **chặn một phần chính tác động cần đo**. Muốn phân tích **tác động trực tiếp** hoặc trung gian cần estimand và các giả định trung gian riêng, không đơn giản thêm M vào hồi quy.

### 15.3. Collider — cùng chịu ảnh hưởng của hai nguyên nhân

Giả sử việc **trả lời khảo sát** \(R\) bị ảnh hưởng bởi cả gửi voucher và trải nghiệm hoàn tất:

~~~mermaid
flowchart LR
    T["T: gửi voucher"] --> R["R: có trả lời khảo sát"]
    Y["Y: hoàn tất"] --> R
~~~

Trong sơ đồ tối giản, R là **collider** trên đường T → R ← Y. Điều kiện hóa theo `R=1` (chỉ phân tích respondents) có thể **tạo mối liên hệ giả giữa T và Y**, ngay cả nếu ngoài đường này không có tác động nhân quả trực tiếp T → Y.

**Ví dụ:** khách được nhận voucher hoặc khách hoàn tất thuê có lý do trả lời khảo sát nhiều hơn. Chỉ phân tích người trả lời có thể làm T và Y trông liên quan theo một hướng không phản ánh cả cohort.

### Ghi nhớ ba vai trò

| Vai trò | Cấu trúc điển hình | Khi ước lượng tổng tác động T→Y |
| --- | --- | --- |
| Confounder | T ← C → Y | Cân nhắc điều chỉnh nếu thuộc tập backdoor phù hợp |
| Mediator | T → M → Y | **Không mặc định** điều chỉnh, vì có thể loại một phần tác động |
| Collider | T → R ← Y | **Không điều kiện hóa** nếu không có lý do và chiến lược xử lý selection hợp lệ |

Một biến có thể giữ nhiều vai trò trong một DAG thực tế. **Không áp mẹo “biến sau treatment luôn xấu” tuyệt đối** mà thay phân tích cấu trúc; tuy nhiên với bài toán tổng tác động, việc điều chỉnh biến sau treatment là một cảnh báo quan trọng.

## 16. Đảo chiều nhân quả, chọn mẫu và sai mốc thời gian

### 16.1. Reverse causation — nguyên nhân/ kết quả bị đặt ngược

Nếu phân tích “người **đã dùng voucher** có hoàn tất thuê cao hơn” trong khi chỉ sau khi đặt đơn mới ghi `voucher_redeemed=1`, biến redemption có thể là **hệ quả của hành vi thuê**, không phải treatment được xác định trước.

Khi đó phát biểu “dùng voucher làm tăng hoàn tất” có thể bị đảo chiều quan hệ.

**Bài dùng `voucher_sent` trước khi bắt đầu theo dõi** chính vì lý do này. Nó vẫn có confounding, nhưng ít nhất có thứ tự thời gian rõ.

### 16.2. Selection bias — chọn hàng theo hành vi sau treatment

Chỉ giữ user **đã mở voucher**, **đã truy cập trang thanh toán** hoặc **đã trả lời khảo sát** để so sánh có thể chọn một nhóm chịu tác động bởi T và Y hoặc các nguyên nhân của Y.

Ví dụ nếu gửi voucher làm nhiều người mở app hơn, phân tích chỉ người mở app sẽ loại những người không mở theo **một cách có thể khác giữa nhóm**.

### 16.3. Immortal time và theo dõi chưa đủ

Nếu đặt `T=1` bằng việc người dùng **sử dụng voucher ở ngày thứ 10** nhưng tính outcome từ ngày 0, nhóm “đã dùng” có thể phải **tồn tại/hoạt động tới ngày 10** mới được phân loại, tạo **immortal time bias** trong một số thiết kế.

Nếu có người mới được quan sát 3 ngày, chưa có completed không đồng nghĩa outcome cuối 14 ngày bằng 0. Cần đợi đủ thời gian hoặc dùng mô hình thời gian đến sự kiện với xử lý censoring.

### 16.4. Tác động theo thời gian và chính sách

Chiến dịch voucher có thể trùng một đợt giảm giá chung, mùa lễ hoặc thay đổi sản phẩm. So “trước voucher” với “sau voucher” mà không có nhóm đối chứng phù hợp rất dễ lẫn **xu hướng thời gian** với tác động chiến dịch.

**Đến trước** là một điều kiện cần cho nhiều quan hệ nhân quả, nhưng **không đủ** để chứng minh nhân quả.

## 17. Tại sao phản thực chưa biết? Hai thế giới cùng tạo một bảng quan sát

Trong số 400 người của bộ ví dụ, ta biết:

- **200 người đã gửi**: quan sát tổng \(Y(1)=110\).
- **200 người không gửi**: quan sát tổng \(Y(0)=40\).

Ta **không biết**:

- \(Y(0)\) của **200 người đã gửi**.
- \(Y(1)\) của **200 người không gửi**.

Có thể xây **hai thế giới phản thực khác nhau** mà vẫn giữ nguyên mọi số liệu quan sát.

### Thế giới A — voucher hoàn toàn không có tác động cá nhân

Giả định ở **mọi người**:

\[
Y_i(1)=Y_i(0).
\]

Những người vốn sẽ hoàn tất vẫn hoàn tất bất kể có voucher; việc được gửi chỉ xảy ra nhiều hơn ở người có khả năng hoàn tất cao theo chính sách chọn khách.

Thế giới này có thể tạo đúng **110/200 và 40/200** quan sát được, nhưng:

\[
\boxed{ATE=0}.
\]

Đây không phải nhận định về chiến dịch thật, chỉ là ví dụ **có thể tương thích** với bảng.

### Thế giới B — gán mọi phản thực còn thiếu theo hướng có lợi cho voucher

Giữ nguyên dữ liệu đã thấy; giả định:

- Với 200 người đã gửi, nếu **không gửi**, tất cả có \(Y(0)=0\).
- Với 200 người không gửi, nếu **gửi**, tất cả có \(Y(1)=1\).

Khi đó tổng:

\[
\sum_iY_i(1)=110+200=310,
\qquad
\sum_iY_i(0)=0+40=40.
\]

Và:

\[
\boxed{ATE=\frac{310-40}{400}=+67{,}5\ \text{điểm phần trăm}.}
\]

Thế giới B cũng tương thích với dữ liệu quan sát, vì chỉ thay **những kết quả phản thực không được đo**.

### Giới hạn cực trị nếu không đặt giả định nhân quả thêm

Vì outcome nhị phân:

\[
110\le\sum_iY_i(1)\le310,\qquad
40\le\sum_iY_i(0)\le240.
\]

Do đó ATE trên 400 người có thể nằm trong:

\[
\boxed{
\frac{110-240}{400}
\le ATE\le
\frac{310-40}{400}
}
\]

hay:

\[
\boxed{
-32{,}5\ \text{đến }+67{,}5\ \text{điểm phần trăm}.
}
\]

Đây là **giới hạn logic rất thô** của potential outcomes nhị phân khi không dùng các giả định khác; **không phải CI 95%** và không phải khoảng dự báo. Tất cả những đại lượng như **+35 pp thô**, **−5 pp chuẩn hóa** và **0 pp trong Thế giới A** đều cần được phân biệt theo đúng bản chất.

**Bài học nhận dạng:** dù các tổng tần suất quan sát được chính xác đến từng người, **không có đủ thông tin để suy trực tiếp tác động nhân quả** nếu thiếu thiết kế/giả định.

## 18. Vì sao dự đoán hoàn hảo cũng không giải quyết phản thực?

Giả sử một mô hình dự đoán biết chính xác outcome quan sát của tất cả 400 người, tức trong hồi cứu nó dự đoán \(\hat Y_i=Y_i\) không lỗi.

Ta vẫn chỉ biết:

\[
Y_i=T_iY_i(1)+(1-T_i)Y_i(0).
\]

Mô hình không thấy **giá trị chưa xảy ra**. Nó có thể dự đoán rất tốt **thế giới mà chính sách nhắm mục tiêu đã tạo ra** và vẫn không biết sẽ thế nào nếu đổi chính sách.

### Một score cao có thể chỉ là “dễ mua”, không phải “cần voucher”

Hai người high đều có xác suất hoàn tất cao, nhưng một người có thể **tự mua dù không giảm giá**. Gửi voucher cho người này làm tốn tiền mà không tạo thêm đơn.

Ngược lại, một người có xác suất mua tự nhiên thấp vẫn có thể có **đáp ứng tăng mạnh** với voucher — điều này không thể suy từ score dự báo outcome khi chưa can thiệp.

Phân biệt:

\[
\text{Risk score: }P(Y=1\mid X=x)
\]

với

\[
\text{Uplift/CATE: }
E[Y(1)-Y(0)\mid X=x].
\]

Hai mục tiêu này **không phải cùng một mô hình hay cùng nhãn huấn luyện**, dù có thể dùng nhiều đặc trưng đầu vào giống nhau.

## 19. Thiết kế A/B ngẫu nhiên để trả lời câu hỏi nhân quả

Nếu có thể triển khai thử nghiệm, cách thiết kế mạnh là **ngẫu nhiên hóa voucher trước outcome**:

1. **Chốt quần thể và quyền tham gia:** những người đủ điều kiện theo quy tắc khách hàng, thời gian, quyền riêng tư, không phải test.
2. **Ngẫu nhiên hóa ở đúng đơn vị:** mỗi user được phân bổ một lần \(Z=1\) (gửi voucher) hoặc \(Z=0\) (không gửi), bảo đảm không dùng hành vi hậu phân bổ để quyết định.
3. **Chốt treatment:** mệnh giá, cách gửi, thời điểm, nội dung, phiên bản; xác định rõ điều gì là **assignment** và điều gì là **delivery/redemption**.
4. **Giữ outcome chung:** ít nhất một đơn COMPLETED hợp lệ trong 14 ngày từ assignment, đủ 14 ngày quan sát.
5. **Intention-to-treat (ITT):** phân tích tất cả người đã được **phân bổ** theo nhánh ban đầu, kể cả người không mở/thực sự dùng voucher.
6. **Kiểm tra phân bổ và cân bằng:** sample ratio mismatch (SRM), đặc điểm trước treatment, lỗi phân bổ, user trùng, khác thiết bị.
7. **Kiểm tra spillover:** voucher có gây thiếu hàng/giới thiệu cho bạn bè/tác động chung thị trường không? Nếu có, cân nhắc phân bổ theo cụm hoặc thiết kế thị trường.
8. **Cỡ mẫu và dừng thử:** định trước MDE, power, KPI chính, guardrails, thời điểm xem/điều chỉnh nhìn lặp.
9. **Phân tích:** ước lượng chênh lệch ITT, khoảng tin cậy, độ bất định; không chỉ báo p-value.
10. **Khả năng suy rộng:** mẫu trong thử nghiệm có phản ánh nhóm dự định triển khai thực tế không?

Trong một RCT thực thi đúng, randomization giúp **độc lập giữa assignment và các potential outcomes theo thiết kế**, nên chênh lệch trung bình outcome giữa nhánh được phân bổ có thể nhận dạng **tác động ITT** phù hợp, cùng độ bất định do lấy mẫu/ngẫu nhiên hóa.

**Không được áp dụng kết luận của RCT cho bảng quan sát 400 người ở mục 3.** Ở đó T được gửi theo chính sách ưu tiên high, **không ngẫu nhiên hóa**.

### Tuân thủ và estimand

Nếu voucher được **gửi** nhưng một số người không **nhận** hoặc **sử dụng**, ITT vẫn trả lời tác động của **chính sách phân bổ/gửi**. Để đo tác động **thực sự dùng voucher**, cần thêm thiết kế và giả định; chỉ so người redemption với người không redemption thường bị selection bias.

## 20. Khi không thử nghiệm được: các phương pháp quan sát cần giả định gì?

Không phải chương trình nào cũng cho phép RCT. Khi phải dùng dữ liệu quan sát, nên phân biệt **công cụ tính toán** với **điều kiện nhận dạng**.

| Phương pháp | Ý tưởng | Điều kiện/giới hạn quan trọng |
| --- | --- | --- |
| **Stratification/standardization** | So trong các lớp confounder và gộp cùng cơ cấu | Exchangeability có điều kiện, positivity, consistency |
| **Outcome regression / g-computation** | Ước lượng \(E[Y\mid T,C]\), rồi dự đoán dưới từng T cho cùng quần thể | Mô hình outcome đúng và không còn confounder chưa điều chỉnh |
| **Propensity score matching** | Ghép người gửi/không gửi có khả năng được gửi gần nhau | Chỉ cân bằng được **biến quan sát**, cần overlap; cách ghép đổi quần thể đích |
| **Inverse probability weighting (IPW)** | Tái cân bằng theo \(1/P(T\mid C)\) | Propensity đúng/ổn định, positivity, không còn confounder chưa đo |
| **Doubly robust/AIPW** | Kết hợp outcome và propensity models | Có tính vững khi **ít nhất một** nuisance model được đặc tả đúng, nhưng vẫn cần nhận dạng nhân quả và điều kiện kỹ thuật |
| **Difference-in-differences (DiD)** | So chênh lệch thay đổi theo thời gian giữa nhóm áp dụng/chưa áp dụng | **Xu hướng song song** trong thế giới không treatment; không có cú sốc khác/anticipation phù hợp |
| **Regression discontinuity (RD)** | So đơn vị sát ngưỡng gán chính sách | Tính liên tục của potential outcomes tại ngưỡng, không thao túng chính xác biến ngưỡng; **hiệu ứng cục bộ** |
| **Instrumental variables (IV)** | Dùng biến ảnh hưởng đến treatment nhưng không tác động outcome ngoài treatment | Relevance, exclusion restriction, independence và các điều kiện thêm (ví dụ monotonicity để nhận dạng LATE) |
| **Interrupted time series** | Xem thay đổi mức/xu hướng quanh thời điểm can thiệp | Xu hướng nền, thay đổi đồng thời, mùa vụ và autocorrelation phải xử lý |

**Cảnh báo:** không chọn một tên phương pháp rồi coi tác động đã được nhận dạng. Ví dụ, “đã dùng propensity matching” **không chứng minh** không còn khả năng chi trả chưa đo. “Có nhiều điểm thời gian” **không chứng minh** xu hướng song song.

Tốt nhất là ghi **thiết kế nhận dạng**, **DAG**, **giả định phản thực**, **kiểm tra khả thi** và **phân tích độ nhạy** trước khi báo tác động.

## 21. Propensity score và IPW trên chính bộ ví dụ

Trong dữ liệu quan sát của bài:

\[
e(c)=P(T=1\mid C=c)
\]

là **propensity score**: xác suất được gửi voucher **dưới chính sách quan sát**, theo nhóm intent.

Ta có:

\[
e(\mathrm{high})=180/200=0{,}9,
\qquad
e(\mathrm{low})=20/200=0{,}1.
\]

Đối với ATE trong quần thể mục tiêu, trọng số IPW đơn giản:

\[
w_i=
\begin{cases}
1/e(C_i), & T_i=1;\\
1/[1-e(C_i)], & T_i=0.
\end{cases}
\]

Trọng số nhóm ít xuất hiện **lớn hơn**:

| Intent | Gửi \(T=1\) | Không gửi \(T=0\) |
| --- | ---: | ---: |
| High | \(1/0{,}9\approx1{,}111\) | \(1/0{,}1=10\) |
| Low | \(1/0{,}1=10\) | \(1/0{,}9\approx1{,}111\) |

### 21.1. Tỷ lệ IPW bên gửi

Số hoàn tất được cân:

\[
\frac{108/0{,}9+2/0{,}1}
     {180/0{,}9+20/0{,}1}
=\frac{120+20}{200+200}
=\boxed{35\%}.
\]

### 21.2. Tỷ lệ IPW bên không gửi

\[
\frac{13/(1-0{,}9)+27/(1-0{,}1)}
     {20/(1-0{,}9)+180/(1-0{,}1)}
=\frac{130+30}{200+200}
=\boxed{40\%}.
\]

Chênh lệch:

\[
\boxed{D_{\mathrm{IPW}}=35\%-40\%=-5\ \text{điểm phần trăm}.}
\]

Trên bộ ví dụ hai nhóm đơn giản, IPW với propensity từ tần suất đã quan sát cho cùng kết quả **chuẩn hóa 50/50**.

**Điều phải nhấn mạnh:** IPW chỉ xử lý sự khác nhau về **C** mà mô hình biết. Nếu khả năng chi trả hoặc động lực thuê chưa quan sát ảnh hưởng cả T và Y, **IPW vẫn có thể bias**. Những trọng số 10 ở ô hiếm làm kết quả nhạy với ít người; cần kiểm tra overlap, extreme weights, ESS và phương sai đúng.

Không nên làm “propensity score” bằng mô hình có đầu vào **click voucher** hoặc **completed** vì đó là biến hậu treatment/outcome gây sai điều kiện hóa.

## 22. Python/pandas: tái tạo 400 người và đối soát ba câu trả lời

Đoạn Python sau **tự chứa**; không cần tải CSV, không có kết nối dữ liệu thật, và chỉ dùng NumPy/pandas. Ta mở rộng bảng tổng hợp thành **400 hàng người**, tạo ID riêng, tính chênh lệch thô và chuẩn hóa.

~~~python
import numpy as np
import pandas as pd

# Một hàng = một ô quan sát (intent, voucher).
cells = pd.DataFrame(
    {
        "prior_intent": ["high", "high", "low", "low"],
        "voucher_sent": [1, 0, 1, 0],
        "users_n": [180, 20, 20, 180],
        "completed_n": [108, 13, 2, 27],
    }
)

assert (cells["users_n"] > 0).all()
assert (
    (cells["completed_n"] >= 0)
    & (cells["completed_n"] <= cells["users_n"])
).all()
assert not cells.duplicated(
    ["prior_intent", "voucher_sent"]
).any()

# Mở các ô thành user duy nhất; số người COMPLETED bằng completed_n.
user_parts = []
for cell in cells.itertuples(index=False):
    part = pd.DataFrame({
        "prior_intent": [cell.prior_intent] * cell.users_n,
        "voucher_sent": [cell.voucher_sent] * cell.users_n,
        "completed_14d": (
            [1] * cell.completed_n
            + [0] * (cell.users_n - cell.completed_n)
        ),
    })
    user_parts.append(part)

users = pd.concat(user_parts, ignore_index=True)
users.insert(
    0, "user_id", [f"U{i:03d}" for i in range(1, len(users) + 1)]
)

assert len(users) == 400
assert users["user_id"].is_unique
assert int(users["completed_14d"].sum()) == 150
assert users["completed_14d"].isin([0, 1]).all()

# 1) TƯƠNG QUAN: so sánh hai nhóm gửi/không gửi theo quan sát.
crude = users.groupby("voucher_sent", as_index=False).agg(
    users_n=("user_id", "nunique"),
    completed_n=("completed_14d", "sum"),
    rate=("completed_14d", "mean"),
)
crude_rates = crude.set_index("voucher_sent")["rate"]

raw_difference = crude_rates.loc[1] - crude_rates.loc[0]
assert np.isclose(crude_rates.loc[1], 0.55)
assert np.isclose(crude_rates.loc[0], 0.20)
assert np.isclose(raw_difference, 0.35)

# 2) TƯƠNG QUAN CÓ ĐIỀU KIỆN: so theo prior_intent.
by_intent = users.groupby(
    ["prior_intent", "voucher_sent"], as_index=False
).agg(
    users_n=("user_id", "nunique"),
    completed_n=("completed_14d", "sum"),
    rate=("completed_14d", "mean"),
)

rate_by_cell = by_intent.set_index(
    ["prior_intent", "voucher_sent"]
)["rate"]

assert np.isclose(rate_by_cell.loc[("high", 1)], 0.60)
assert np.isclose(rate_by_cell.loc[("high", 0)], 0.65)
assert np.isclose(rate_by_cell.loc[("low", 1)], 0.10)
assert np.isclose(rate_by_cell.loc[("low", 0)], 0.15)

# 3) CHUẨN HÓA: dùng CÙNG cơ cấu intent của cả 400 người.
target_share = users["prior_intent"].value_counts(
    normalize=True
)
assert np.isclose(target_share.loc["high"], 0.5)
assert np.isclose(target_share.loc["low"], 0.5)

standardized = {}
for t in [0, 1]:
    standardized[t] = sum(
        target_share.loc[c] * rate_by_cell.loc[(c, t)]
        for c in target_share.index
    )

std_difference = standardized[1] - standardized[0]
assert np.isclose(standardized[1], 0.35)
assert np.isclose(standardized[0], 0.40)
assert np.isclose(std_difference, -0.05)

print("Crude:", crude)
print("Within intent:", by_intent)
print("Crude difference:", raw_difference)
print("Standardized difference:", std_difference)
~~~

### Diễn giải đầu ra

~~~text
N = 400 users; completed = 150
Voucher sent:    110 / 200 = 55%
No voucher sent:  40 / 200 = 20%
Crude association:      +35 điểm phần trăm

High: voucher 108/180 = 60%, no voucher 13/20 = 65%
Low:  voucher 2/20   = 10%, no voucher 27/180 = 15%
Standardized (50/50): 35% − 40% = −5 điểm phần trăm
~~~

**Không có lệnh `cause()` trong pandas.** Đoạn mã trên chỉ thực hiện phép tính từ dữ liệu quan sát. Nó **không chứng minh** conditional exchangeability hay loại trừ U chưa đo; kết quả chuẩn hóa chỉ được gọi là ATE khi có lập luận nhận dạng độc lập.

## 23. Python: IPW, balance và cảnh báo overlap yếu

Tiếp tục từ DataFrame `users` đã dựng trong mục 22. Propensity trong ví dụ chỉ phụ thuộc `prior_intent`.

~~~python
# Propensity P(T=1 | C) từ chính bảng người giả định.
e_by_intent = users.groupby("prior_intent")[
    "voucher_sent"
].mean()

assert np.isclose(e_by_intent.loc["high"], 0.90)
assert np.isclose(e_by_intent.loc["low"], 0.10)

users["propensity"] = users["prior_intent"].map(e_by_intent)
assert users["propensity"].between(0, 1, inclusive="neither").all()

users["ipw_weight"] = np.where(
    users["voucher_sent"].eq(1),
    1.0 / users["propensity"],
    1.0 / (1.0 - users["propensity"]),
)

# Hájek-style normalized IPW rates theo từng trạng thái.
ipw_rates = {}
for t in [0, 1]:
    part = users.loc[users["voucher_sent"].eq(t)]
    ipw_rates[t] = np.average(
        part["completed_14d"],
        weights=part["ipw_weight"],
    )

assert np.isclose(ipw_rates[1], 0.35)
assert np.isclose(ipw_rates[0], 0.40)
assert np.isclose(ipw_rates[1] - ipw_rates[0], -0.05)

# Kiểm tra balance high sau reweight: mỗi bên thành 50%.
for t in [0, 1]:
    part = users.loc[users["voucher_sent"].eq(t)]
    high_weight_share = (
        part.loc[
            part["prior_intent"].eq("high"), "ipw_weight"
        ].sum()
        / part["ipw_weight"].sum()
    )
    assert np.isclose(high_weight_share, 0.5)

print(ipw_rates)
print(users.groupby(
    ["prior_intent", "voucher_sent"]
)["ipw_weight"].first())
~~~

### Hai cảnh báo về IPW

1. **Bảo đảm về phương sai không tự có:** vì propensity được **ước lượng** và trọng số có thể rất lớn, khoảng tin cậy/SE cho IPW cần phương pháp thích hợp (influence function, bootstrap ở cấp đơn vị độc lập, v.v.), chứ không dùng ngay công thức SE của hai tỷ lệ không trọng số.
2. **Balance trên C chưa phải balance trên mọi nguyên nhân:** điều chỉnh `prior_intent` làm tỷ trọng high về 50% ở hai phía, nhưng không chứng minh không còn confounder chưa đo hoặc sai phép đo.

Nếu propensity tiến sát 0 hay 1, IPW có thể không ổn định. Việc **cắt trọng số (trimming/clipping)** thay đổi ước lượng/đối tượng mục tiêu và có thể thêm bias; cần quy tắc đặt trước, độ nhạy và đối soát thay vì tùy tiện sửa để kết quả đẹp.

## 24. R: tính lại tương quan và chuẩn hóa bằng một bảng tổng hợp

Đoạn R độc lập dùng số liệu **bốn ô** giống mục 3, không cần bảng người chi tiết của Python. Kết quả mong đợi giống nhau.

~~~r
cells <- data.frame(
  prior_intent = c("high", "high", "low", "low"),
  voucher_sent = c(1L, 0L, 1L, 0L),
  users_n = c(180L, 20L, 20L, 180L),
  completed_n = c(108L, 13L, 2L, 27L),
  stringsAsFactors = FALSE
)

stopifnot(
  nrow(cells) == 4L,
  sum(cells$users_n) == 400L,
  sum(cells$completed_n) == 150L,
  all(cells$completed_n <= cells$users_n),
  !anyDuplicated(
    paste(cells$prior_intent, cells$voucher_sent)
  )
)

cells$rate <- cells$completed_n / cells$users_n

# Số người, completed theo treatment.
n_sent <- sum(cells$users_n[cells$voucher_sent == 1L])
n_not  <- sum(cells$users_n[cells$voucher_sent == 0L])
y_sent <- sum(cells$completed_n[cells$voucher_sent == 1L])
y_not  <- sum(cells$completed_n[cells$voucher_sent == 0L])

crude_sent <- y_sent / n_sent
crude_not  <- y_not / n_not
crude_diff <- crude_sent - crude_not

stopifnot(
  n_sent == 200L, n_not == 200L,
  y_sent == 110L, y_not == 40L,
  isTRUE(all.equal(crude_diff, 0.35))
)

# Phân phối intent trong TOÀN BỘ 400 người.
N_by_intent <- aggregate(
  users_n ~ prior_intent, data = cells, FUN = sum
)
N_by_intent$share <- (
  N_by_intent$users_n / sum(N_by_intent$users_n)
)
stopifnot(all(N_by_intent$share == 0.5))

# Áp cùng trọng số mục tiêu cho cả sent và not-sent.
cell_with_share <- merge(
  cells,
  N_by_intent[, c("prior_intent", "share")],
  by = "prior_intent",
  all.x = TRUE
)

std_sent <- sum(
  with(
    subset(cell_with_share, voucher_sent == 1L),
    rate * share
  )
)
std_not <- sum(
  with(
    subset(cell_with_share, voucher_sent == 0L),
    rate * share
  )
)
std_diff <- std_sent - std_not

stopifnot(
  isTRUE(all.equal(std_sent, 0.35)),
  isTRUE(all.equal(std_not, 0.40)),
  isTRUE(all.equal(std_diff, -0.05))
)

print(cells)
print(c(
  raw_difference = crude_diff,
  standardized_difference = std_diff
))
~~~

**Đơn vị tỷ lệ trong code** là phần tỷ lệ (0–1); nhân 100 để trình bày dưới dạng điểm phần trăm. Không so `0.35` với `-5` mà quên đơn vị; `std_diff=-0.05` chính là **−5 điểm phần trăm**.

Nếu muốn mở rộng thành suy luận ATE từ dữ liệu quan sát thật, phải lập luận các giả định ở mục 13 và có phương pháp ước lượng độ bất định phù hợp. Phần R chỉ minh họa **phép chuẩn hóa**, không tự tạo chứng cứ ngẫu nhiên hóa.

## 25. SQL: giữ đúng grain người khi ghép outcome

Một hệ thống thực có thể có:

- `eligible_users(campaign_id, user_id, assigned_at, prior_intent, voucher_sent, is_test)`: khung người đủ điều kiện, **một hàng trên user và campaign**.
- `rental_orders(order_id, user_id, completed_at, status, is_test)`: nhiều đơn trên một user.

Câu SQL PostgreSQL minh họa **cách dựng outcome**, không phải nguồn dữ liệu đã tồn tại. Chỉ chạy sau khi đối chiếu schema, timezone, trạng thái và dữ liệu mốc chốt.

~~~sql
-- Minh họa cấu trúc, dùng cohort đã chốt và đầy đủ 14 ngày follow-up.
WITH user_frame AS (
    SELECT
        campaign_id,
        user_id,
        assigned_at,
        prior_intent,
        CASE WHEN voucher_sent THEN 1 ELSE 0 END AS voucher_sent
    FROM eligible_users
    WHERE campaign_id = 'HYPOTHETICAL_OCT2026'
      AND is_test = FALSE
      AND voucher_sent IS NOT NULL
      AND prior_intent IN ('high', 'low')
),
user_outcomes AS (
    SELECT
        f.campaign_id,
        f.user_id,
        f.prior_intent,
        f.voucher_sent,
        CASE WHEN EXISTS (
            SELECT 1
            FROM rental_orders AS o
            WHERE o.user_id = f.user_id
              AND o.status = 'COMPLETED'
              AND o.is_test = FALSE
              AND o.completed_at >= f.assigned_at
              AND o.completed_at < f.assigned_at + INTERVAL '14 days'
        ) THEN 1 ELSE 0 END AS completed_14d
    FROM user_frame AS f
)
SELECT
    prior_intent,
    voucher_sent,
    COUNT(*) AS users_n,
    SUM(completed_14d) AS completed_n,
    ROUND(
        100.0 * SUM(completed_14d)
        / NULLIF(COUNT(*), 0),
        2
    ) AS completed_rate_pct
FROM user_outcomes
GROUP BY prior_intent, voucher_sent
ORDER BY prior_intent, voucher_sent;
~~~

### Trước khi tính, phải xác minh thêm

1. `user_frame` có **đúng một hàng trên (campaign_id,user_id)**; nếu một user được gửi nhiều lần, cần chốt một lần assignment có hiệu lực.
2. T không được suy từ **redemption** hoặc số đơn sau assignment.
3. `prior_intent` thực sự là biến đo **trước** `assigned_at`; nếu thiếu/không hợp lệ, báo riêng trạng thái chưa biết.
4. Người không có đơn `COMPLETED` hợp lệ sau khi dữ liệu đã **đủ 14 ngày và đồng bộ** mới được gán outcome 0.
5. Không cộng nhầm đơn test, hủy, pending hoặc đơn hoàn tất ngoài cửa sổ 14 ngày.
6. Phân biệt `created_at` và `completed_at` theo **định nghĩa KPI**; trong bài dùng **thời điểm hoàn tất**.
7. Không làm `INNER JOIN` tới đơn, vì người **không hoàn tất** sẽ biến mất khỏi mẫu số.
8. Với dữ liệu thực, phải lọc **đợt đủ thời gian quan sát** theo `data_as_of` đã chốt, không coi tất cả hàng trong `eligible_users` đã chín dữ liệu.
9. Khi có nhiều campaign, tránh ghép đơn thuộc các giai đoạn treatment chồng lấn mà không có quy tắc attribution.

**SQL chỉ xây đúng bảng quan sát**, chưa biến dữ liệu thành thí nghiệm. Cần phần thiết kế nhân quả độc lập để diễn giải chênh lệch.

## 26. Đối soát dữ liệu và phân tích độ nhạy trước khi nói “tác động”

Một bảng phân tích có thể tính chính xác nhưng vẫn không **nhận dạng** được tác động. Do đó QA phải gồm cả **kiểm tra kỹ thuật** và **kiểm tra giả định thiết kế**.

### 26.1. Kiểm tra kỹ thuật

| Kiểm tra | Kỳ vọng trong bộ giả định | Mục đích |
| --- | ---: | --- |
| Khung unique user | **400** | Không nhân đơn/user |
| Nhóm high / low | **200 / 200** | Cơ cấu mục tiêu không đổi |
| Gửi / không gửi | **200 / 200** | Mẫu số thô |
| Hoàn tất gửi / không gửi | **110 / 40** | Tử số đúng |
| Hoàn tất toàn khung | **150** | Đối soát tổng |
| High gửi | **180 user, 108 completed** | Ô thứ nhất |
| High không gửi | **20 user, 13 completed** | Ô thứ hai |
| Low gửi | **20 user, 2 completed** | Ô thứ ba |
| Low không gửi | **180 user, 27 completed** | Ô thứ tư |
| Tỷ lệ gửi có điều kiện high/low | **90% / 10%** | Bằng chứng imbalance |
| Chênh lệch quan sát thô | **+35 pp** | Liên hệ không điều chỉnh |
| Chênh lệch trong high/low | **−5 / −5 pp** | Đảo chiều khi phân tầng |
| Chênh lệch chuẩn hóa 50/50 | **−5 pp** | So cùng cơ cấu |
| Giới hạn ATE không giả định | **[−32,5;+67,5] pp** | Nhận diện thiếu phản thực |

### 26.2. Kiểm tra giả định nhân quả

- Biến nào gây **cả lựa chọn gửi voucher và outcome**? Đã đo hết chưa?
- Có **đơn vị nào hoàn toàn không có cơ hội** nhận hoặc không nhận trong cùng nhóm đặc điểm?
- Các ô ít người có ổn định không? Trọng số có quá lớn không?
- Có event nào **sau gửi** bị đưa nhầm vào tập biến điều chỉnh không?
- Khả năng chi trả, chương trình ưu đãi khác hay đặc điểm thị trường có thể tạo **unmeasured confounding** không?
- Có người bị loại sau treatment theo trạng thái tương tác không?
- Gửi voucher cho người khác có làm thay đổi cơ hội hoàn tất của người đang xét không?
- Có khác biệt về tỷ lệ **thiếu dữ liệu hoặc không đủ follow-up** giữa nhóm?
- Có sự thay đổi theo **thời gian, nhóm khách, vùng hay nguồn cung** làm giả định không còn phù hợp không?
- Có kế hoạch **negative controls, falsification tests hoặc sensitivity analysis** nhằm kiểm tra mức độ hợp lý của giả định không?

**Giới hạn:** nhiều giả định như “không còn confounding chưa đo” **không thể được chứng minh hoàn toàn bằng kiểm định thống kê trên chính dữ liệu quan sát**. Kiểm tra balance sau điều chỉnh giúp nhưng không tạo bằng chứng cho các biến chưa được đo.

## 27. Tương quan có ý nghĩa thống kê vẫn chưa thành nhân quả

Giả sử bảng quan sát có **nhiều người hơn rất nhiều** nhưng giữ cấu trúc nhắm mục tiêu như cũ. Chênh lệch thô +35 pp có thể có sai số chuẩn rất nhỏ và p-value cực nhỏ.

Điều đó chỉ làm rõ rằng **liên hệ trong dữ liệu rất khó quy cho dao động mẫu theo mô hình kiểm định**, chứ không chứng minh liên hệ ấy **do voucher gây ra**.

| Nhận định | Mức chứng cứ cần |
| --- | --- |
| “Gửi voucher liên quan tới tỷ lệ hoàn tất cao hơn trong dữ liệu” | Bảng quan sát +35 pp, đúng mẫu số và thời kỳ |
| “Mô hình dự đoán xác suất hoàn tất tốt” | Kiểm định ngoài mẫu, calibration/discrimination và kiểm tra drift |
| “Voucher làm tăng hoàn tất” | Thiết kế nhân quả/giả định nhận dạng, ước lượng hiệu ứng và bất định |
| “Voucher làm tăng tối thiểu 5 pp cho toàn bộ khách tương lai” | Nhận dạng tác động, khoảng bất định/ngưỡng, kiểm chứng khả năng chuyển quần thể |
| “Nên gửi voucher cho nhóm high” | Tác động tăng thêm **theo nhóm**, chi phí, guardrails, khả năng mở rộng |

**Nhớ hai trục khác nhau:**

- **Độ chính xác thống kê (precision):** kết quả ước lượng có nhiễu mẫu nhỏ hay lớn?
- **Độ đúng nhân quả (identification/bias):** ước lượng đó có nhắm **đúng đại lượng tác động** hay không?

Một con số được đo cực kỳ chính xác **vẫn có thể là ước lượng rất chính xác của một mối tương quan không mang nghĩa nhân quả**.

## 28. Báo cáo kết quả: ba câu trả lời, ba cách diễn đạt

Một báo cáo tốt có thể chia thành ba phần rõ:

### 28.1. Phần mô tả

> “Trong cohort giả định gồm 400 người, tỷ lệ hoàn tất trong 14 ngày ở nhóm đã được gửi voucher là **110/200 = 55%**, so với **40/200 = 20%** ở nhóm không gửi. Chênh lệch quan sát là **+35 điểm phần trăm**.”

Không viết “voucher giúp tăng 35 điểm phần trăm” ở đây.

### 28.2. Phần dự đoán

> “Nhóm dữ liệu sẽ kiểm định khả năng dự đoán `completed_14d` từ các biến **có sẵn trước quyết định**, trên tập kiểm tra tách theo thời gian, báo calibration, Brier/log loss và hiệu quả theo high/low. Mức dự đoán chính xác không được hiểu là hiệu ứng của việc cấp voucher.”

Nếu chưa thực sự huấn luyện mô hình, **không bịa ROC-AUC** hoặc tuyên bố dự đoán đã được kiểm chứng.

### 28.3. Phần suy luận nhân quả

> “Gửi voucher được ưu tiên cho người có ý định thuê cao (90% high được gửi, 10% low được gửi); do đó hai nhóm so sánh khác cơ cấu nền. Trong từng nhóm intent, chênh lệch quan sát là **−5 điểm phần trăm**; sau chuẩn hóa về cùng cơ cấu high/low 50/50, chênh lệch là **−5 điểm phần trăm**. Đây **chưa phải tác động đã được nhận dạng** vì chưa xác minh không còn confounder chưa đo và các điều kiện nhận dạng. Khuyến nghị thực hiện A/B ngẫu nhiên hoặc một thiết kế quan sát có cơ sở, rồi đánh giá hiệu ứng, độ bất định, chi phí và KPI bảo vệ.”

Các con số **+35 pp** và **−5 pp** không mâu thuẫn về số học; chúng là **hai đại lượng thống kê khác nhau** do cách cân cơ cấu. Cả hai đều không tự trả lời chính xác ATE.

## 29. Quy trình lựa chọn hướng phân tích cho một câu hỏi mới

~~~mermaid
flowchart TD
    A["Câu hỏi kinh doanh"] --> B{"Đang hỏi điều gì?"}
    B -->|Đi cùng nhau?| C["Mô tả liên hệ"]
    B -->|Sẽ xảy ra?| D["Dự đoán outcome"]
    B -->|Nếu can thiệp?| E["Suy luận nhân quả"]
    C --> C1["Chốt population, grain, mẫu số; báo liên hệ và giới hạn"]
    D --> D1["Chốt thời điểm dùng feature; train/test; calibration"]
    E --> F{"Có thể ngẫu nhiên hóa hợp lệ?"}
    F -->|Có| G["Thiết kế A/B theo đơn vị, ITT, guardrails"]
    F -->|Không| H["DAG, estimand, confounders, giả định nhận dạng"]
    H --> I["Overlap, adjustment, sensitivity, giới hạn"]
    G --> J["Ước lượng hiệu ứng, CI, chi phí"]
    I --> J
~~~

Dù bắt đầu từ nhánh nào, nhóm phân tích nên ghi:

1. **Quần thể và thời kỳ**: câu trả lời nói về ai?
2. **Grain và outcome**: người, đơn hay sự kiện; trạng thái nào là thành công?
3. **Đối tượng so sánh**: đã nhận voucher vs không nhận hay can thiệp gửi cho cùng loại người?
4. **Cơ chế tạo dữ liệu**: random, nhắm mục tiêu hay tự chọn?
5. **Mục tiêu**: tương quan, xác suất dự đoán hay hiệu ứng phản thực?
6. **Đánh giá phù hợp**: đối soát mô tả, kiểm thử dự đoán hay thiết kế nhân quả?
7. **Giới hạn**: biến thiếu, confounder, thị trường, thời gian và khả năng suy rộng.
8. **Quyết định**: ngưỡng lợi ích, chi phí, rủi ro và bước kiểm chứng tiếp.

## 30. Những lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai/thiếu? | Cách sửa |
| --- | --- | --- |
| “Người được gửi mua nhiều hơn, vậy voucher hiệu quả” | Selection theo intent | Báo +35 pp là liên hệ; xem cơ chế chọn và thiết kế nhân quả |
| “Có p nhỏ nên có tác động” | Precision không giải quyết confounding | Phân biệt liên hệ với tác động phản thực |
| “AUC cao nên gửi voucher đúng nhóm” | Risk prediction khác uplift | Ước lượng CATE/hiệu ứng tăng thêm theo nhóm |
| “Chuẩn hóa −5 pp nghĩa là voucher gây hại” | Có thể còn U chưa đo | Ghi giả định exchangeability và phân tích nhạy cảm |
| “Điều chỉnh tất cả cột liên quan outcome” | Có mediator/collider/post-treatment | Xây DAG, chọn tập confounder phù hợp |
| “Voucher redemption là treatment gửi voucher” | Redemption là hành vi sau gửi | Định nghĩa assignment/sent trước outcome |
| “Không có đơn trong bảng join thì bỏ user” | Mất người không hoàn tất | Giữ user frame và dựng cờ outcome |
| “Một user có 3 đơn = 3 khách” | Sai grain và độc lập | Một người, một outcome 0/1 cho KPI |
| “Chỉ xét người mở app” | Có thể chọn mẫu sau treatment | ITT trong RCT; phân tích selection nếu quan sát |
| “So trước–sau là nhân quả” | Dễ lẫn xu hướng/mùa vụ | Kiểm tra đối chứng, DiD, ITS và giả định |
| “Đã matching nên không còn nhiễu” | Matching chỉ cân biến đo được | Kiểm tra overlap, balance, U chưa đo |
| “Propensity 0 hoặc 1 vẫn dùng IPW bình thường” | Không có overlap, trọng số không xác định | Hạn chế vùng suy rộng hoặc đổi thiết kế/quần thể |
| “Dữ liệu 3 ngày bằng outcome thất bại 14 ngày” | Outcome chưa trưởng thành | Chốt cửa sổ hoặc mô hình censoring |
| “RCT một nhóm nhỏ áp cho mọi khách” | External validity chưa xác nhận | Đánh giá transportability/kiểm chứng mới |
| “Tổng tỷ lệ theo nhóm phải bằng tỷ lệ thô” | Trọng số khác nhau | Nêu công thức gộp/chuẩn hóa rõ |
| “OR ≈4,89 là tăng xác suất 4,89 lần” | Odds khác risk | Báo risk, odds và mẫu số đúng tên |
| “Người high cần voucher hơn vì high dự đoán mua cao” | High mua cao có thể ngay cả khi không gửi | So increment/uplift và chi phí |
| “Chỉ chọn người phản hồi khảo sát để đo outcome” | Collider/selection có thể xuất hiện | Dùng cohort nguồn đầy đủ, xử lý missing |
| “Dùng biến tương lai trong mô hình trước quyết định” | Data leakage | Chỉ dùng feature sẵn có ở thời điểm prediction |
| “AI dự đoán phản thực nên chắc là nhân quả” | Mô hình học từ outcome quan sát, phản thực chưa có nhãn | Giả định nhận dạng/experimental data và validation |

## 31. Bài tập thực hành — tự phân biệt câu hỏi và tính số

### Đề bài

**Chỉ dùng dữ liệu 400 người trong bảng mục 3**, trừ khi câu hỏi nêu rõ đây là một tình huống giả định độc lập. Không cộng các ví dụ ở phần sơ đồ/thiết kế vào mẫu dữ liệu.

1. Hãy viết ba câu hỏi riêng về voucher tương ứng **association**, **prediction** và **causation**.
2. Trong ví dụ, treatment T được định nghĩa là **đã gửi** hay **đã sử dụng** voucher? Vì sao điều này quan trọng?
3. Tính tỷ lệ hoàn tất thô ở nhóm gửi và không gửi. Tính chênh lệch **điểm phần trăm**.
4. Tính risk ratio và tăng tương đối của tỷ lệ thô. Chúng có đồng nghĩa “tác động nhân quả” không?
5. Trong nhóm high, so sánh 108/180 và 13/20. Trong nhóm low, so sánh 2/20 và 27/180.
6. Vì sao dấu chênh lệch thô **+35 pp** ngược dấu chênh lệch ở từng nhóm **−5 pp**?
7. Hãy tính \(P(C=\mathrm{high}\mid T=1)\) và \(P(C=\mathrm{high}\mid T=0)\).
8. Sử dụng phân phối high/low **50/50 của toàn cohort** để tính hai tỷ lệ chuẩn hóa.
9. Kết quả chuẩn hóa **−5 pp** có đủ để khẳng định ATE=−5 pp không? Nêu tối thiểu **ba giả định** cần cân nhắc.
10. Viết \(Y_i(1)\), \(Y_i(0)\), \(ATE\), \(ATT\), \(CATE(\mathrm{high})\) bằng ngôn ngữ bài.
11. Vì sao người U01 nhận voucher chỉ cho ta một trong hai outcome tiềm năng?
12. Giải thích khác nhau giữa \(P(Y=1\mid T=1)\) và \(P(Y=1\mid do(T=1))\).
13. Nêu một **confounder chưa đo** có thể tác động cả gửi voucher và hoàn tất, nhưng không trùng với intent high/low.
14. `voucher_opened` sau gửi có nên tự thêm vào mô hình ước lượng **tổng tác động** không? Vì sao?
15. Nếu cả T và Y ảnh hưởng xác suất trả lời khảo sát R, tại sao chỉ giữ `R=1` có thể nguy hiểm?
16. Tính \(e(\mathrm{high})\), \(e(\mathrm{low})\) và trọng số IPW cho **low được gửi** và **high không gửi**.
17. Tính tỷ lệ IPW của nhóm gửi, nhóm không gửi và chênh lệch. Tại sao khớp chuẩn hóa trong bộ dữ liệu này?
18. Tính **giới hạn logic thô** cho ATE nếu không giả định gì về các phản thực bị thiếu. Đây có phải khoảng tin cậy 95% không?
19. Tại sao mô hình dự đoán hoàn hảo outcome **đã quan sát** chưa cho biết có nên gửi voucher?
20. Trong một RCT gửi voucher, phân tích ITT nên dựa trên **assignment** hay **redemption**? Nếu user không dùng voucher phải làm gì?
21. Nếu chiến dịch thay đổi nguồn cung chung của thị trường, giả định nào trong potential outcomes có thể bị vi phạm?
22. Khi nào nên nghĩ đến DiD thay vì chỉ so trước–sau? Giả định quan trọng nhất là gì?
23. Nếu một nhóm không có bất kỳ người không gửi voucher, điều đó ảnh hưởng positivity và suy rộng ra sao?
24. Viết một đoạn báo cáo 120–180 từ phân biệt **+35 pp thô**, **−5 pp chuẩn hóa**, giới hạn và bước kiểm chứng tiếp theo.

### Tự đối chiếu

1. **Association:** tỷ lệ hoàn tất của người đã được gửi và không gửi khác nhau bao nhiêu? **Prediction:** với hành vi đã biết trước chiến dịch, ai có khả năng hoàn tất trong 14 ngày? **Causation:** nếu gửi thay vì không gửi cho cùng quần thể, xác suất hoàn tất thay đổi bao nhiêu?
2. T=1 là **đã gửi voucher trước outcome**; dùng voucher có thể là hành vi sau treatment hoặc sau quyết định thuê, gây reverse causation/selection nếu thay treatment.
3. Gửi **110/200=55%**, không gửi **40/200=20%**, chênh thô **+35 điểm phần trăm**.
4. Risk ratio **2,75 lần**, tăng tương đối **175%** từ 20% lên 55%. Đây là **liên hệ quan sát**, không mặc nhiên tác động.
5. High: **60%−65%=−5 pp**; low: **10%−15%=−5 pp**.
6. Nhóm gửi có **90% high** còn nhóm không gửi chỉ **10% high**; high vốn có tỷ lệ hoàn tất cao hơn low, gây **đảo chiều khi gộp**.
7. \(180/200=90\%\) và \(20/200=10\%\).
8. Gửi: \(0{,}5(0{,}60)+0{,}5(0{,}10)=35\%\); không gửi: \(0{,}5(0{,}65)+0{,}5(0{,}15)=40\%\). Chênh **−5 pp**.
9. **Chưa đủ.** Cần **consistency**, **conditional exchangeability/no unmeasured confounding**, **positivity**, xử lý interference và dữ liệu/đo lường phù hợp.
10. \(Y_i(1)\): outcome nếu gửi; \(Y_i(0)\): nếu không gửi. \(ATE=E[Y(1)-Y(0)]\); \(ATT=E[Y(1)-Y(0)\mid T=1]\); \(CATE(high)=E[Y(1)-Y(0)\mid C=high]\).
11. Vì user thực tế chỉ chịu một hành động trong bối cảnh cụ thể; outcome ở hành động không xảy ra là **phản thực không quan sát**.
12. Vế một là tỷ lệ nhóm **đã nhận theo chính sách**, vế hai là kết quả **can thiệp gửi** cho đối tượng mục tiêu; hai phân phối người có thể khác nhau.
13. Ví dụ **khả năng chi trả chưa đo**, nhu cầu cần thuê gấp hoặc chiến dịch ưu đãi khác, nếu thực sự ảnh hưởng cả T và Y.
14. **Không mặc định.** Nó xảy ra sau gửi và có thể là mediator; điều chỉnh có thể chặn đường tác động hoặc gây selection.
15. R là collider **T→R←Y** trong mô hình ví dụ; chọn R=1 có thể mở quan hệ giả trong tập được chọn.
16. \(e(high)=0{,}9\), \(e(low)=0{,}1\). Trọng số **low được gửi** = \(1/0{,}1=10\); **high không gửi** = \(1/(1-0{,}9)=10\).
17. Gửi **(108/0,9+2/0,1)/(180/0,9+20/0,1)=35%**; không gửi **(13/0,1+27/0,9)/(20/0,1+180/0,9)=40%**; chênh **−5 pp**. Trọng số cân hai phân khúc về 50/50 trên chính bộ số.
18. Tổng Y1 trong [110,310], tổng Y0 trong [40,240], nên ATE nằm trong **[−32,5; +67,5] pp**. Đây là **logic partial-identification bounds**, không phải CI 95%.
19. Vì dự đoán quan sát không cho phản thực Y(1)/Y(0) của cùng người; risk prediction khác uplift.
20. ITT theo **assignment ban đầu**, kể cả người không mở/không dùng voucher; không chuyển họ sang nhóm không gửi chỉ vì không redemption.
21. **No interference** có thể bị vi phạm, do việc gửi cho một người ảnh hưởng cơ hội thuê của người khác khi nguồn cung chung hữu hạn.
22. Khi có nhóm xử lý và nhóm đối chứng cùng quan sát trước/sau, và có căn cứ cho **parallel trends** trong thế giới không treatment; vẫn cần kiểm tra anticipation, cú sốc đồng thời, thay đổi thành phần.
23. Không có overlap ở trạng thái T=0 trong nhóm đó; không thể ước lượng trực tiếp phản thực không gửi trong nhóm bằng đối chiếu nội nhóm, cần thay đổi thiết kế/quần thể hoặc giả định mô hình rất mạnh.
24. Bản tốt ghi **n=400**, gửi **110/200** vs không gửi **40/200** ⇒ **+35 pp liên hệ thô**; khác cơ cấu high/low (90% vs 10% high), trong nhóm/chuẩn hóa **−5 pp**; chưa nhận dạng tác động do có thể còn confounder; đề nghị A/B đúng đơn vị hoặc thiết kế quan sát với DAG, positivity, độ nhạy và KPI bảo vệ.

## 32. Checklist trước khi công bố “tác động nhân quả”

~~~text
XÁC ĐỊNH LOẠI CÂU HỎI
[ ] Đã viết rõ câu hỏi: liên hệ, dự đoán hay tác động của can thiệp?
[ ] Không dùng chỉ số AUC/p-value để thay một estimand nhân quả.
[ ] Nêu quần thể, thời kỳ, treatment, outcome, đơn vị và mốc quan sát.
[ ] Phân biệt đã gửi, đã nhận, đã mở và đã dùng voucher.
[ ] Đã định nghĩa ATE/ATT/CATE và quần thể suy rộng nếu nói tác động.

DỮ LIỆU VÀ CƠ CHẾ LẤY MẪU
[ ] Một user có đúng một trạng thái treatment và một outcome của bài.
[ ] Khung user giữ cả người không có COMPLETED; không INNER JOIN làm mất họ.
[ ] Dữ liệu đủ thời gian 14 ngày, cùng timezone và cutoff.
[ ] Không dùng biến hậu treatment để định nghĩa intent trước chiến dịch.
[ ] Không loại người vì đã/không mở, đã/không redemption, hoặc đã hoàn tất.
[ ] Đã kiểm tra confounders, reverse causation và selection.
[ ] Chênh lệch cơ cấu giữa treated/control được đối soát đầy đủ.

NHẬN DẠNG NHÂN QUẢ
[ ] Có DAG hoặc lập luận cơ chế rõ về confounder, mediator, collider.
[ ] Consistency và định nghĩa phiên bản can thiệp được kiểm tra.
[ ] Có căn cứ về exchangeability/no unmeasured confounding hoặc randomization.
[ ] Positivity/overlap được kiểm tra trong quần thể mục tiêu.
[ ] Spillover/no-interference được đánh giá nếu nguồn cung chung hữu hạn.
[ ] Không coi balance của biến đã đo là bằng chứng không còn U chưa đo.
[ ] Không coi IPW/matching/regression tự tạo quan hệ nhân quả.
[ ] Có phân tích nhạy cảm với giả định/biến chưa đo khi phù hợp.

TÍNH TOÁN VÀ BÁO CÁO
[ ] Tử số/mẫu số thô và theo phân khúc đối soát được.
[ ] Nhãn đơn vị nhất quán: tỷ lệ, điểm phần trăm, RR và OR.
[ ] Chuẩn hóa dùng cùng phân phối mục tiêu cho hai phía.
[ ] Tách chênh lệch thô khỏi chênh lệch điều chỉnh và khỏi ATE.
[ ] Có cỡ mẫu từng ô, phương sai/CI phù hợp với thiết kế.
[ ] Không suy chiều tác động từ sign của tỷ lệ gộp khi có Simpson.
[ ] Mô hình dự đoán được đánh giá ngoài mẫu; không gọi score là uplift.
[ ] Nếu có RCT, nêu phân bổ, ITT, SRM, guardrails và thời điểm dừng.
[ ] Không tự áp kết quả cohort một kỳ cho mọi khách/kỳ tương lai.
[ ] Kết luận và khuyến nghị cân xứng với mức chứng cứ nhân quả thực có.
~~~

**Ghi nhớ:** **Tương quan mô tả những gì cùng xuất hiện; dự đoán ước lượng điều gì có thể xảy ra dưới điều kiện dữ liệu/chính sách phù hợp; suy luận nhân quả hỏi điều gì sẽ thay đổi nếu can thiệp.** Trong ví dụ 400 người, nhóm gửi voucher có tỷ lệ hoàn tất **55% so với 20%** (liên hệ thô **+35 điểm phần trăm**), nhưng khi so trong từng nhóm ý định hoặc chuẩn hóa cùng cơ cấu, chênh lệch là **−5 điểm phần trăm**. **Không con số nào tự chứng minh tác động của voucher.** Muốn kết luận nhân quả phải chốt **estimand, can thiệp, quần thể, DAG, thiết kế nhận dạng và giả định phản thực**, sau đó đối soát dữ liệu, lượng hóa độ bất định và cân nhắc chi phí cùng KPI bảo vệ.
