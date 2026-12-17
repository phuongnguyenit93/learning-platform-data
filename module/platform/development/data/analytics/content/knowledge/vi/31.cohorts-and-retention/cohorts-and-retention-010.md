# Phân tích tái kích hoạt và thay đổi hành vi sau can thiệp

## 1. Người dùng quay lại có thực sự được “giữ chân” không?

Một sản phẩm đặt thuê gửi thông điệp nhắc quay lại cho những người đã không có hành động giá trị trong ít nhất 28 ngày. Sau đó dashboard báo tỷ lệ quay lại tăng từ 20% lên 30%. Đây có phải là một chiến dịch tốt?

Chưa chắc. Một phần người dùng có thể **tự quay lại dù không được nhắc**. Thông điệp có thể chỉ kéo về một lần mở ứng dụng nhưng không dẫn tới hoạt động có giá trị, booking hoặc sử dụng lâu dài. Một số người được nhắc nhiều lần có thể chọn **ngừng nhận thông báo**. Ngoài ra, nếu chỉ phân tích những người đã mở tin nhắn hoặc đã quay lại, mẫu sẽ bị **chọn lọc sau can thiệp**, khiến kết luận về nguyên nhân và hiệu quả có thể sai.

Trong chương **Cohort và giữ chân**, nội dung của **DATA_ANALYTICS** là biến câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu có căn cứ: xác định người dùng đủ điều kiện, thời điểm bắt đầu, hành động tái kích hoạt, cửa sổ theo dõi, nhóm so sánh, chất lượng dữ liệu rồi sử dụng Python/R/SQL để khám phá, kiểm định, phân khúc và đưa ra khuyến nghị. Bài này đi từ **người dùng đã ngưng hoạt động** đến **tác động ngắn hạn, hành vi sau quay lại và quyết định có nên mở rộng can thiệp**.

**Thông điệp chính:** reactivation không đồng nghĩa retention, activity tăng không tự chứng minh do can thiệp, và **so tỷ lệ trên những người đã quay lại** không thay thế phép so sánh trên **toàn bộ nhóm được phân bổ ban đầu**.

Mọi dữ liệu, con số và kịch bản trong tài liệu là **giả định phục vụ học tập**, không phải dữ liệu của một doanh nghiệp thực.

## 2. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **inactive/lapsed, churn, reactivation, resurrection, short-term engagement và sustained return**.
2. Thiết kế cohort **eligible trước khi can thiệp**, tránh chọn người theo kết quả xảy ra sau can thiệp.
3. Xác định **t0, cửa sổ 14 ngày tái kích hoạt và 14 ngày hành vi tiếp theo**, maturity, nguồn chuẩn và vùng thời gian.
4. So sánh **intent-to-treat (ITT)** giữa can thiệp và đối chứng thay vì chỉ người đã nhận/mở/click tin nhắn.
5. Tính risk difference, relative lift, số người quay lại tăng thêm kỳ vọng và khoảng tin cậy xấp xỉ.
6. Phân biệt outcome tái kích hoạt với **sustained return**, booking và guardrail ngừng nhận thông báo.
7. Hiểu vì sao tỷ lệ hoạt động **trong những người đã tái kích hoạt** dễ tạo sai lệch chọn mẫu.
8. Phân tích recency, timing, khác biệt phân khúc và thay đổi tổng ngày hoạt động.
9. Thực hành Python, SQL và R trên số liệu giả định với quy tắc đối soát.
10. Viết readout nêu rõ kết quả, bất định, chi phí, rủi ro và điều kiện triển khai.

## 3. Thuật ngữ cần tách rõ

| Khái niệm | Ý nghĩa trong ngữ cảnh này | Dễ nhầm với |
| --- | --- | --- |
| **Inactive** | Không có event đủ điều kiện trong khoảng quan sát đã định | Người không còn muốn dùng sản phẩm |
| **Lapsed / dormant** | Đã có sử dụng trước đây, nay không hoạt động liên tục một số ngày theo contract | Khách hàng đã hủy tài khoản |
| **Churn** | Trạng thái mất khách do doanh nghiệp định nghĩa, có thể dựa vào không hoạt động hoặc chấm dứt quan hệ | Một cửa sổ không có event |
| **Reactivation** | Người đã lapsed thực hiện lại **hành động giá trị** trong cửa sổ sau mốc t0 | Mở app hoặc nhận push |
| **Resurrection** | Một cách gọi người dùng “sống lại” sau thời gian vắng mặt dài, chỉ có ý nghĩa nếu định nghĩa recency rõ | Một event bất kỳ |
| **Short-term response** | Mở/click thông điệp, vào ứng dụng, tương tác tức thì | Tăng giá trị sản phẩm dài hạn |
| **Sustained return** | Quay lại rồi tiếp tục có hành vi giá trị trong một khoảng sau đó | Một lần tái kích hoạt |
| **Retention** | Nhóm người được theo dõi còn/tiếp tục hoạt động ở những mốc sau theo định nghĩa cohort | Tỷ lệ mở thông điệp |
| **Incremental lift** | Chênh kết quả do can thiệp so với counterfactual phù hợp, nếu thiết kế và giả định cho phép | Tổng số user đã quay lại sau khi gửi |

**“Churned 28 ngày” không phải một quy luật thiên nhiên.** Với sản phẩm giao dịch ít thường xuyên, 28 ngày không đặt thuê có thể bình thường. Mốc lapsed cần được chọn theo chu kỳ sử dụng, hành động giá trị và câu hỏi kinh doanh, có thể khác 14/28/56 ngày giữa phân khúc.

## 4. Chốt event nào là hoạt động giá trị

Trong tình huống đặt thuê giả định, một **qualifying action** thuộc tập:

\[
\mathcal E_{\mathrm{valuable}}=
\{\texttt{search\_completed},\
\texttt{listing\_saved},\
\texttt{booking\_request\_accepted}\}.
\]

| Event | Tính là hoạt động giá trị? | Source/điều kiện |
| --- | --- | --- |
| **search_completed** | Có | Tìm kiếm có kết quả hợp lệ; source theo contract |
| **listing_saved** | Có | Hành động chủ động lưu listing |
| **booking_request_accepted** | Có | Backend chấp nhận yêu cầu, chưa đồng nghĩa confirmed |
| **app_opened** | Không | Mở app chưa chứng minh nhận giá trị |
| **push_delivered** | Không | Hệ thống gửi thông báo, không phải user action |
| **message_opened** | Không | Tương tác với thông điệp, không phải reactivation sản phẩm |
| **background_sync** | Không | Tác vụ nền |
| **booking_confirmed** | Outcome kinh doanh riêng | Domain state; không thay thế quy tắc reactivation |

Nếu mục tiêu chính là **booking confirmed** thay vì tái kích hoạt, hãy chọn booking confirmed làm primary, không đổi metric sau khi xem kết quả. Một user có thể search rồi quay lại nhưng chưa booking; đó là reactivation theo contract trên, **không phải booking conversion**.

**Một hành động xảy ra nhiều lần cùng ngày không tạo nhiều “người quay lại”.** Unique user là grain cho reactivation; số event và số active days được phân tích riêng để hiểu cường độ sử dụng.

## 5. Eligibility phải xác định trước khi biết kết quả

Định nghĩa nhóm có thể nhận can thiệp tại t0:

- Đã từng có ít nhất một qualifying event trước thời kỳ vắng mặt; đây là **người dùng quay lại**, không phải first-time activation.
- **Không có qualifying event** trong **28 ngày ngay trước t0**: khoảng nửa mở \([t0-28\ \text{ngày},t0)\).
- Tài khoản đang hợp lệ, chưa khóa/xóa, thuộc thị trường hỗ trợ.
- Có quyền được tiếp cận bằng kênh dùng trong chiến dịch theo chính sách consent và quyền riêng tư.
- Có ID ổn định và nguồn dữ liệu đủ để phân loại lịch sử hoạt động.
- Chưa tham gia một chiến dịch xung đột theo quy tắc thử nghiệm đã đăng ký trước.

Ví dụ, **không hoạt động 28 ngày** khác **không có booking 28 ngày**. Một người tìm kiếm thường xuyên nhưng chưa booking không phải lapsed nếu qualifying set gồm search_completed. Muốn đổi định nghĩa, phải công bố version metric/cohort mới.

Không chọn “chỉ người đã nhận tin” sau randomization để định nghĩa eligible, vì việc tin có được giao hay không có thể phụ thuộc thiết bị, consent biến động, thời gian online và chính can thiệp.

## 6. Cohort, t0 và các khoảng thời gian chính

Giả sử cả **1.200 người đủ điều kiện** được randomize vào **01/10/2026**, mỗi người một assignment:

- **600 người nhánh T (treatment):** được phân bổ chiến lược nhắc quay lại mới.
- **600 người nhánh C (control):** không nhận chiến lược mới, tiếp tục trải nghiệm chính sách nền đã xác định.
- **t0:** 00:00 ngày **01/10/2026**, timezone **Asia/Ho_Chi_Minh**, tương ứng một UTC timestamp chuẩn trong bảng gốc.
- **Cửa sổ tái kích hoạt:** D0–D13, từ **01/10 đến hết 14/10/2026**.
- **Cửa sổ hoạt động tiếp theo:** D14–D27, từ **15/10 đến hết 28/10/2026**.
- **Snapshot phân tích:** **04/11/2026**, sau khi nguồn dữ liệu đến hết 28/10 đã được giả định **COMPLETE**.

~~~mermaid
flowchart LR
    P["Trước t0: 28 ngày không qualifying activity"] --> T["t0: 01/10/2026 phân bổ T/C"]
    T --> R["D0-D13: 01-14/10 đo reactivation"]
    R --> S["D14-D27: 15-28/10 đo sustained activity"]
    S --> A["04/11 snapshot: chờ maturity + source COMPLETE"]
~~~

Các cửa sổ dùng **ngày lịch địa phương** vì mọi t0 trong ví dụ được chốt ở nửa đêm. Nếu t0 ở các giờ khác nhau, phải quyết định **elapsed 14×24 giờ** hay **14 local calendar days** và áp dụng nhất quán. Không trộn thời gian gửi tin, nhận tin và thời điểm user thực hiện qualifying action.

## 7. Định nghĩa các outcome, trước khi mở dữ liệu

### 7.1. Primary: tái kích hoạt trong 14 ngày

\[
Y^{(R)}_u=
\mathbb 1\{\text{user }u\text{ có ≥1 qualifying action trong D0–D13}\}.
\]

Chỉ số nhánh \(g\) là:

\[
\widehat p^{(R)}_g=
\frac{\sum_{u:A_u=g}Y^{(R)}_u}
{N_g}.
\]

**Mẫu số là toàn bộ người đã được randomize đủ điều kiện**, kể cả người không nhận, không mở hoặc không click tin nhắn, với điều kiện outcome đã trưởng thành và có source completeness.

### 7.2. Secondary: quay lại bền vững

Định nghĩa **sustained return** của bài:

\[
Y^{(S)}_u=
\mathbb 1\{
Y^{(R)}_u=1
\ \text{và user có qualifying activity vào ≥2 ngày khác nhau trong D14–D27}
\}.
\]

Lưu ý: đây là **composite outcome theo thời gian kể từ t0**, không phải “day-14 retention kể từ lần user quay lại”. Người tái kích hoạt ngày D0 và ngày D13 có thời gian giữa mốc quay lại và D14 khác nhau; nếu muốn đo retention tương đối với **ngày tái kích hoạt cá nhân**, cần thiết kế riêng và tránh selection/immortal-time bias.

### 7.3. Kết quả kinh doanh và guardrail

- **Confirmed booking user:** có ≥1 booking confirmed hợp lệ trong D0–D27, từ **booking domain**; đây là outcome riêng.
- **Marketing opt-out:** có chuyển trạng thái ngừng nhận liên lạc tiếp thị trong D0–D27; đo đồng nhất hai nhánh từ consent ledger.
- **Active user-days:** tổng ngày khác nhau có ≥1 qualifying activity trong D0–D27 trên toàn user được gán; mỗi người-ngày một lần.

Những outcome này có thể **chồng lấn**; không cộng số người booking, opt-out, sustained như các nhóm loại trừ nhau.

## 8. Bảng dữ liệu giả định 1.200 người

| Metric theo cohort đã randomize | **T: can thiệp** | **C: đối chứng** |
| --- | ---: | ---: |
| Assigned eligible users | **600** | **600** |
| Nhận thông điệp can thiệp thành công | **540** | Không áp dụng |
| Có qualifying activity trong D0–D13 | **180** | **120** |
| Đạt sustained return như mục 7 | **72** | **60** |
| Có ≥1 booking confirmed trong D0–D27 | **60** | **54** |
| Marketing opt-out trong D0–D27 | **24** | **6** |
| Tổng active user-days D0–D27 | **600** | **480** |

Các dòng đều là **số liệu minh họa**. Cột **delivered=540** chỉ kiểm tra khả năng tiếp cận kênh; không thay denominator ITT của treatment bằng 540. Bài giả định không có thiếu outcome, không có đổi nhóm sau phân bổ, consent/marketing opt-out được đo ở cả hai nhánh và tất cả người đều có đủ 28 ngày follow-up.

Số **180 vs 120** là người đã tái kích hoạt quan sát được sau phân bổ; nếu thiết kế ngẫu nhiên và các điều kiện đo lường hợp lệ, **chênh lệch giữa hai nhánh** mới cung cấp bằng chứng về hiệu ứng trung bình của **chiến lược được gán**, không phải mọi người T quay lại đều do tin nhắn.

## 9. Tính hiệu ứng tái kích hoạt theo ITT

Tỷ lệ quan sát:

\[
\widehat p_T=\frac{180}{600}=\mathbf{30\%},
\qquad
\widehat p_C=\frac{120}{600}=\mathbf{20\%}.
\]

**Risk difference (RD), theo điểm phần trăm:**

\[
\boxed{\widehat{RD}
=\widehat p_T-\widehat p_C
=30\%-20\%
=\mathbf{+10\ điểm\ phần\ trăm}.}
\]

**Risk ratio (RR) và relative lift:**

\[
\widehat{RR}=\frac{0{,}30}{0{,}20}=\boxed{1{,}5},
\quad
\mathrm{RelativeLift}=(1{,}5-1)\times100\%=\boxed{+50\%}.
\]

Đây là **hai cách diễn đạt cùng chênh lệch**; không được viết “tăng 50 điểm phần trăm”.

Nếu có **600 người treatment** và tỷ lệ counterfactual bằng tỷ lệ C=20% dưới giả định randomization hợp lệ:

\[
600\times(0{,}30-0{,}20)
=\boxed{60\ \text{người tái kích hoạt thêm theo kỳ vọng}}.
\]

Số **60 là chênh lệch kỳ vọng ở cấp nhóm**, không thể xác định chính xác 60 cá nhân nào “chỉ quay lại nhờ tin nhắn”. Trong marketing có thể gọi là **incremental reactivated users** với điều kiện xác minh thiết kế và dữ liệu.

**NNT minh họa:** \(1/0{,}10=\boxed{10}\). Có thể nói trung bình cần **gán khoảng 10 người lapsed vào chiến lược mới** để có thêm một người tái kích hoạt trong 14 ngày so với đối chứng, nếu hiệu ứng được duy trì ở quần thể mục tiêu. Không phải bảo đảm cứ 10 người sẽ có đúng một người thêm.

## 10. Kiểm tra độ bất định của uplift 14 ngày

Với hai nhánh người dùng được randomize độc lập, outcome nhị phân, và **bỏ qua các cấu trúc cụm/strata chưa được nêu trong ví dụ**, sai số chuẩn không gộp của risk difference có thể ước lượng:

\[
SE(\widehat{RD})=
\sqrt{
\frac{\widehat p_T(1-\widehat p_T)}{n_T}
+\frac{\widehat p_C(1-\widehat p_C)}{n_C}
}.
\]

Thay số:

\[
SE=
\sqrt{
\frac{0{,}30\times0{,}70}{600}
+\frac{0{,}20\times0{,}80}{600}
}
=\sqrt{0{,}000616667}
\approx\boxed{0{,}02483}.
\]

**Khoảng tin cậy Wald 95% xấp xỉ**, trên thang risk difference:

\[
\widehat{RD}\pm1{,}96SE
=0{,}10\pm1{,}96(0{,}02483)
\approx[0{,}0513;0{,}1487].
\]

Tương đương **+5,13 tới +14,87 điểm phần trăm**. Đây là một **xấp xỉ minh họa**, không phải kết luận khoa học cho dữ liệu thực; nếu randomization theo cụm, có repeated exposure, covariate adjustment hoặc phân tầng, phải dùng phương pháp SE/CI phù hợp thiết kế. Với sample nhỏ/sát biên, có thể cân nhắc Newcombe score, bootstrap có đơn vị resampling đúng hoặc mô hình phù hợp.

**Không nhầm CI với xác suất 95% hiệu ứng thật nằm trong khoảng theo cách đọc tần suất.** CI có ý nghĩa dài hạn về quy trình lập khoảng dưới các giả định mô hình.

## 11. Hiệu ứng lên hành vi bền vững nhỏ hơn hiệu ứng quay lại

Theo định nghĩa sustained ở mục 7:

\[
\widehat p^{(S)}_T=\frac{72}{600}=\mathbf{12\%},
\quad
\widehat p^{(S)}_C=\frac{60}{600}=\mathbf{10\%}.
\]

\[
\boxed{\widehat{RD}_{S}=12\%-10\%=\mathbf{+2\ đpt}.}
\]

Nếu dùng cùng xấp xỉ SE độc lập:

\[
SE_S=
\sqrt{\frac{0{,}12(0{,}88)}{600}
+\frac{0{,}10(0{,}90)}{600}}
\approx0{,}01806.
\]

\[
95\%\ CI_{\mathrm{Wald}}
\approx0{,}02\pm1{,}96(0{,}01806)
\approx[-0{,}0154;\ 0{,}0554].
\]

Đổi sang điểm phần trăm: khoảng **−1,54 đến +5,54 đpt**, **bao gồm 0**. Vì vậy, ngay trong ví dụ giả định, bằng chứng cho thay đổi về **quay lại bền vững** yếu hơn bằng chứng cho reactivation ban đầu.

**Không tuyên bố chiến dịch cải thiện retention dài hạn 10 đpt.** Primary +10 đpt là **quay lại trong 14 ngày**; sustained chỉ **+2 đpt ở cửa sổ D14–D27** và có bất định. Nếu muốn retention ở tháng thứ 2 hoặc thứ 3, cần tiếp tục theo dõi đúng thời gian, không ngoại suy từ 28 ngày.

## 12. Vì sao nhìn tỷ lệ sau khi tái kích hoạt có thể kết luận ngược?

Một bảng thường được trình bày là “chất lượng người quay lại”:

| Metric **trong những người đã reactivated D0–D13** | Treatment | Control |
| --- | ---: | ---: |
| Số người tái kích hoạt | **180** | **120** |
| Trong số đó, đạt sustained | **72** | **60** |
| Sustained / reactivated | **40%** | **50%** |

Người xem có thể nói: “Treatment làm giảm khả năng gắn bó sau quay lại 10 điểm phần trăm”. **Kết luận nhân quả này không hợp lệ.**

Vì **reactivated là kết quả xảy ra sau randomization**, điều kiện hóa trên nó có thể mở ra sai lệch chọn mẫu (*post-treatment conditioning/collider bias*). Chiến lược mới có thể đưa thêm nhiều người vốn có ý định thấp quay lại thử, trong khi nhóm tự quay lại của control có thể gồm những người quyết tâm cao hơn. **Hai tập 180 và 120 không còn tương đương do randomization.**

Chỉ số **40% so 50% có thể dùng để mô tả composition** và gợi giả thuyết, nhưng không được gọi là “tác động lên retention trong người đã reactivated” khi chưa có thiết kế/principal-stratum assumptions hoặc phương pháp nhân quả tương ứng.

Để đánh giá chính sách ở cấp quần thể, nên báo **12% vs 10% sustained trên toàn 600 assigned mỗi nhánh**, giữ nguyên ITT denominator.

## 13. Booking và thay đổi tần suất hoạt động: kiểm tra giá trị sâu hơn

### Confirmed booking users

\[
\widehat p^{(B)}_T=\frac{60}{600}=\mathbf{10\%},
\quad
\widehat p^{(B)}_C=\frac{54}{600}=\mathbf{9\%},
\]

\[
\boxed{\widehat{RD}_{B}=\mathbf{+1\ đpt}},
\qquad
600\times0{,}01=\boxed{6\text{ confirmed users thêm theo chênh lệch nhóm}}.
\]

Booking confirmed lấy từ **booking domain state**, không dùng client success screen. Số 6 là **ước lượng chênh lệch nhóm giả định**, không chứng minh 6 user cụ thể do tin nhắn khiến họ đặt.

### Cường độ hoạt động toàn nhóm

Tổng qualifying **active user-days** D0–D27:

\[
\frac{600\ \mathrm{user\!-\!days}}{600\ \mathrm{assigned}}
=\boxed{1{,}00\ \mathrm{active\ days/assigned\ user}}
\]

với T, và:

\[
\frac{480}{600}=\boxed{0{,}80}
\]

với C, chênh **+0,20 active days/assigned user** trong 28 ngày.

Chỉ số này dùng **mẫu số assignment**, vì vậy tránh việc chỉ so những người đã quay lại, nhưng nó vừa phản ánh **nhiều user hoạt động hơn** vừa có thể phản ánh **tần suất cao hơn trong cùng user**. Muốn phân rã, cần phân phối số ngày hoạt động trên 0,1,2,3+ ngày; không suy từ trung bình 1,00 rằng “mỗi người dùng một ngày”.

Ngoài ra, **sustained và booking** là những outcome riêng: không mặc định booking users là subset sustained, hay ngược lại.

## 14. Guardrail: tác dụng phụ có thể tăng khi kéo người dùng quay lại

Trong ví dụ, người ngừng nhận marketing:

\[
\frac{24}{600}=4\%\ \mathrm{(T)},
\qquad
\frac{6}{600}=1\%\ \mathrm{(C)},
\]

\[
\boxed{\widehat{RD}_{\mathrm{optout}}=\mathbf{+3\ đpt}.}
\]

Tức có **18 opt-outs thêm theo chênh lệch nhóm** trên 600 người treatment trong dữ liệu giả định. Điều này không tự phủ định hiệu ứng reactivation, nhưng là **chi phí lâu dài có thể đáng kể**; mất quyền liên lạc có thể ảnh hưởng giá trị tương lai và cần đánh giá cùng compliance/experience.

Các guardrail khác có thể gồm: khiếu nại, báo spam, xóa tài khoản, đổi consent, tỷ lệ hủy booking, refund, payment failure, tiêu tốn ưu đãi, saturation và chất lượng chăm sóc khách hàng. Tất cả phải có **định nghĩa và cửa sổ giống nhau giữa hai nhánh**.

Không nên ra quyết định chỉ vì **+10 đpt reactivation** nếu điều kiện tổn hại, chi phí hoặc tăng confirmed thực chưa phù hợp mục tiêu kinh doanh.

## 15. Tại sao không chỉ đo những người được gửi hoặc đã mở thông điệp?

Trong 600 người treatment, **540 được giao thông điệp**; 60 không được giao, ví dụ do push token hết hạn hoặc offline. Sai lầm thường gặp là:

\[
\frac{180}{540}=\mathbf{33{,}33\%}
\]

rồi so với **120/600=20%** của control. Phép chia này vừa có thể sai về mặt dữ liệu (không biết 180 reactivated có phải đều thuộc nhóm delivered), vừa **làm lệch mẫu số**; delivery là biến **sau assignment** và gắn với khả năng quan sát hành vi. Không thể coi 180/540 là tỷ lệ đã nhận mà chưa kiểm tra numerator thuộc tập đó.

**ITT đúng của primary:** 180/600 so 120/600.

Nếu muốn ước lượng hiệu ứng **của việc thực sự nhận tin** (treatment-on-treated, CACE/LATE), cần dữ liệu delivery theo từng người và giả định công cụ phù hợp (random assignment ảnh hưởng outcome qua receipt, monotonicity, no interference, v.v.), không đơn giản lọc theo delivered/opened/clicked. Những giả định ấy có thể khó tin nếu can thiệp còn đổi cách hiển thị trong ứng dụng.

Một thông điệp có thể không được mở mà người dùng vẫn quay lại tự nhiên; một email-open pixel có thể báo “opened” khi máy đọc tự tải ảnh. Do đó **delivered/opened/clicked là diagnostic cho cơ chế tiếp cận**, không là định nghĩa tái kích hoạt có giá trị.

## 16. Phân khúc theo thời gian vắng mặt trước can thiệp

Một giả thuyết thực tế: người mới rời sản phẩm có thể dễ quay lại hơn người đã vắng mặt lâu. Phân nhóm phải dựa vào **recency được xác định trước t0**:

| Recency tại t0 | T assigned | T reactivated | T rate | C assigned | C reactivated | C rate | **RD T−C** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Vắng 28–55 ngày** | **300** | **110** | **36,67%** | **300** | **80** | **26,67%** | **+10 đpt** |
| **Vắng ≥56 ngày** | **300** | **70** | **23,33%** | **300** | **40** | **13,33%** | **+10 đpt** |
| **Tổng** | **600** | **180** | **30,00%** | **600** | **120** | **20,00%** | **+10 đpt** |

Ở dữ liệu giả định này:

- Người vắng 28–55 ngày có **baseline return cao hơn** nhóm vắng ≥56 ngày.
- **RD của hai phân khúc đều +10 đpt**, nhưng relative lift khác: \(36{,}67/26{,}67-1\approx37{,}5\%\) so với \(23{,}33/13{,}33-1\approx75\%\).
- Không thể nói “can thiệp hiệu quả hơn ở người vắng lâu” chỉ vì **relative lift** lớn hơn. Với mục tiêu số người tăng thêm, RD và quy mô quần thể có thể phù hợp hơn.
- Bảng được chia cân bằng 300 người/nhánh cho từng segment **để minh họa**. Trong dữ liệu thật phải kiểm tra assignment, cân bằng covariates và khoảng tin cậy ở từng segment.

Không chọn phân khúc bằng **hành vi sau t0**, ví dụ “người mở email nhiều”, rồi so như nhóm randomize từ đầu. Nếu chạy nhiều phân khúc, cần ghi rõ các phép kiểm định là **tiền định hay thăm dò**, kiểm soát multiplicity và tránh overfit.

### Phân khúc hành vi sau tái kích hoạt

Trong nhóm vắng 28–55 ngày, giả định T có **50 người sustained** và C có **45**; nhóm vắng ≥56 ngày có T **22** và C **15**. Tổng 50+22=72 và 45+15=60.

Theo **toàn bộ assigned trong mỗi segment**:

\[
RD_{S,\mathrm{28-55}}
=\frac{50}{300}-\frac{45}{300}
=\boxed{+1{,}67\ \text{đpt}},
\]

\[
RD_{S,\mathrm{56+}}
=\frac{22}{300}-\frac{15}{300}
=\boxed{+2{,}33\ \text{đpt}}.
\]

Các số nhỏ, chưa có uncertainty/kiểm định tương tác; không dựa vào chênh 0,66 đpt giữa hai phân khúc để tuyên bố heterogeneous treatment effect.

## 17. Thời gian đến lần quay lại đầu tiên có thể quan trọng hơn mốc 14 ngày

Binary reactivation trong 14 ngày nói có quay lại hay không, nhưng không cho biết **quay lại khi nào**. Có thể phân tích:

- **Cumulative reactivation by day k:** tỷ lệ trong toàn cohort đã có qualifying event đầu tiên từ t0 tới trước mốc \(k+1\) ngày.
- **Time-to-first-reactivation:** thời gian từ assignment tới qualifying action đầu tiên.
- **Hazard theo thời gian:** xác suất quay lại tại thời điểm/chu kỳ khi chưa quay lại trước đó, với cách xử lý at-risk và censoring phù hợp.
- **Nhịp thay đổi:** chiến dịch kéo người quay lại sớm hơn nhưng không làm thay đổi số người quay lại sau 28 ngày?

Nếu một người **chưa quay lại trước snapshot** nhưng vẫn chưa đủ 14 ngày theo dõi, họ là **right-censored** trong phép phân tích time-to-event, không phải thất bại đã xác nhận.

Với ví dụ hiện tại mọi người có đủ follow-up và outcome window complete, nên binary 180/600 vs 120/600 có ý nghĩa. Trên hệ thống có enrollment liên tục, không được gom cohort mới và cũ rồi tính tỷ lệ “return within14d” khi người vào gần đây mới có 2 ngày.

Nếu tài khoản bị đóng/xóa, hoặc có **competing event** khiến tái kích hoạt không còn khả thi, cần quyết định đó là outcome/competing risk, không âm thầm xem như censoring phi thông tin. Kaplan–Meier chuẩn đòi giả định censoring phù hợp; khi có competing risks, cân nhắc cumulative incidence thay cho 1−KM.

## 18. Hai chiếc đồng hồ: tính từ assignment hay từ ngày tái kích hoạt?

Một chiến dịch có thể đo:

| Thước đo | Mốc thời gian | Vấn đề nếu trộn |
| --- | --- | --- |
| Return within 14d | **Assignment t0** | Cần đủ 14 ngày cho mỗi user |
| Sustained in D14–D27 | **Assignment t0** | Cùng cửa sổ hai nhánh, đo composite |
| D7 after reactivation | **Ngày qualifying action đầu tiên** | Người tái kích hoạt muộn không đủ follow-up |
| Next 30 calendar days engagement | **Một ngày lịch chung** | Người được gán các ngày khác nhau có exposure time khác |
| Time-to-return | **Assignment t0** | Cần survival/censoring đúng |

Trong ví dụ, **sustained** là một outcome theo assignment: reactivation D0–D13 **và** ≥2 ngày hoạt động trong D14–D27. Nó **không được đồng nhất** với retention D7/D14 sau từng lần quay lại.

Nếu muốn phân tích “14 ngày sau ngày user tái kích hoạt”, chỉ những người tái kích hoạt mới có thời điểm bắt đầu đồng hồ thứ hai. Việc chỉ giữ người tái kích hoạt tạo nhóm **bị chọn sau treatment**; dùng kết quả ấy để ước lượng hiệu ứng nhân quả giữa T/C cần phương pháp phù hợp hơn, không đơn giản so hai tỷ lệ trong nhóm đã quay lại.

### Tránh immortal-time bias

Nếu điều kiện vào phân tích là “user đã reactivated trong 14 ngày”, họ phải duy trì khả năng quan sát tới ngày quay lại, trong khi những người không quay lại không có mốc tương tự. Kể cả khi đo số ngày từ reactivation đúng, **chọn mẫu có điều kiện ở thời điểm sau t0** vẫn có thể tạo sai lệch. Hãy giữ cả phân tích **theo assignment time** và mô tả có điều kiện **theo return time**, dán nhãn estimand rõ ràng.

## 19. Phân biệt tự quay lại, chạm vào chiến dịch và tác động có thể quy

Trong nhánh control giả định có **120/600=20%** người tự quay lại trong 14 ngày mà không nhận chiến lược mới. Vì vậy, ở treatment **không thể gọi tất cả 180 người reactivated là do chiến dịch**.

Randomized control cung cấp đối chứng cho hoạt động tự nhiên, mùa vụ, thông tin từ các kênh nền và những thay đổi sản phẩm áp dụng giống nhau. Khi giả định phân bổ hợp lệ:

\[
\text{Incremental return dự kiến trong 600 T}
=\text{Observed T return}-600\times\widehat p_C
=180-120=\boxed{60}.
\]

Điều đó **không** xác định 60 cá nhân “được cứu”. Có thể một số người được thúc đẩy quay lại sớm hơn nhưng lẽ ra cũng tự quay lại trước ngày 14; có người bị can thiệp gây phản cảm và không quay lại. Hiệu ứng trung bình là **chênh kết quả gộp**, không thể đọc counterfactual của từng user.

Nếu có nhiều kênh (email, push, quảng cáo, hỗ trợ), cùng user có thể nhận nhiều touchpoints. **Last-click attribution** trả lời một quy tắc ghi công hành trình, **không tự là incremental causal effect**. Khi triển khai nhiều campaign, cần kiểm tra contamination, suppression/holdout và overlap giữa các nhóm để không đếm cùng kết quả cho nhiều can thiệp.

## 20. Khi không thể randomize: phân tích quan sát có giới hạn

Trong nhiều hệ thống, người được gửi thông điệp được chọn bởi model “khả năng quay lại cao”, điểm giá trị khách hàng, quyền liên lạc hoặc giờ hoạt động. So người nhận và không nhận trực tiếp dễ bị:

- **Confounding by propensity:** người có khả năng tự quay lại cao cũng có khả năng được nhắm mục tiêu.
- **Regression to the mean:** sau một giai đoạn im lặng bất thường, một phần người tự nhiên quay về mức dùng bình thường.
- **Seasonality và campaign overlap:** thời điểm lễ, thu nhập, nhu cầu thuê và các chiến dịch khác đổi đồng thời.
- **Selection/censoring:** người vừa mới mất hoạt động hoặc nguồn không đủ bị loại khác nhau giữa nhóm.
- **Measurement drift:** app version thay đổi tracking, làm outcome khác nhau dù hành vi giống nhau.

Nếu không có A/B control, các phương án gồm:

1. **Matched/weighted comparison:** ghép hoặc trọng số theo covariates **trước t0**, kiểm tra overlap/positivity và balance; vẫn cần no unmeasured confounding.
2. **Difference-in-differences:** so thay đổi trước/sau giữa nhóm bị tác động và nhóm tương tự, với giả định **parallel trends trong absence of treatment** và các điều kiện liên quan; không chỉ lấy (post−pre) một nhóm.
3. **Interrupted time series:** kiểm tra xu hướng nền, seasonality, thay đổi đồng thời; một cú tăng ngay sau chiến dịch không đủ chứng minh nguyên nhân.
4. **Regression discontinuity:** nếu eligibility có ngưỡng rõ, cần kiểm tra không thao túng ngưỡng và các giả định về tính liên tục.

Những thiết kế này **không khôi phục ngẫu nhiên hóa tự động**. Phải báo thiếu sót, sensitivity với confounding và tránh gọi correlation là lift causal.

## 21. Data contract và source of truth cho reactivation

Một pipeline đủ tin cậy cần các bảng/khóa:

| Dữ liệu | Grain/key | Source chuẩn hoặc lưu ý |
| --- | --- | --- |
| **Eligibility snapshot** | experiment_id + canonical_user_id | Chốt **trước assignment**, gồm 28 ngày vắng mặt và consent |
| **Assignment log** | experiment_id + randomization unit | Hệ thống phân nhóm; không thay bằng danh sách đã gửi |
| **Message delivery/open** | message_id/event_id | Diagnostic từ CRM/client, có thể thiếu và retry |
| **Product activity** | producer + event_id | Qualifying event, occurred_at, user_id, schema version |
| **Active user-day** | canonical_user_id + local_date | Sau dedup, time conversion và identity QA |
| **Booking confirmation** | booking_id/transition_version | Domain state authoritative; khác booking_created |
| **Marketing consent/opt-out** | user_id + transition/event ID | Ledger quyền liên lạc, đồng nhất hai nhánh |
| **Source completeness** | date/source/cohort window | Xác nhận ingestion, late arrivals, watermark |

Không gộp **message_opened** với **search_completed** thành một “reactivation event”. Không dùng client success page làm booking confirmed nếu backend domain chưa xác nhận.

**Timezone:** trong ví dụ cohort được gán lúc 00:00 **Asia/Ho_Chi_Minh**. Timestamps thô nên lưu UTC, rồi chuyển sang reporting timezone để xác định D0–D27 theo local dates. Tránh dùng **received_at** thay **occurred_at** cho hoạt động offline đến muộn nếu contract quy định hành động theo lúc xảy ra; đồng thời cần kiểm tra clock skew.

## 22. Maturity và completeness là hai điều kiện độc lập

Một user được gán ngày **20/10** chưa đủ D14–D27 tại snapshot **04/11**, dù toàn bộ log tới snapshot đều đã tới warehouse. Đó là **chưa trưởng thành theo dõi (not matured)**, không phải outcome=0.

Một user được gán 01/10 đã qua D27, nhưng log app ngày 26/10 bị mất có thể khiến reactivation/active-day bị đánh giá sai. Đó là **source INCOMPLETE**, không khắc phục chỉ bằng cách chờ hết thời gian.

| Trạng thái | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **MATURED + COMPLETE** | 01/10 assignment, snapshot 04/11, các nguồn đủ | Có thể đánh giá outcome cuối |
| **IMMATURE** | User chưa đủ 28 ngày từ t0 | Không gọi sustained failure; chờ hoặc time-to-event |
| **MATURED + INCOMPLETE** | Đã đủ 28 ngày nhưng thiếu dữ liệu 19/10 | Không tự gán inactive; backfill/sensitivity |
| **LATE EVENT** | Event 13/10 được gửi ngày 02/11 | Phân loại theo occurred_at sau kiểm tra skew; restate |
| **IDENTITY UNRESOLVED** | Guest ID chuyển sang user_id nhưng chưa merge | Cảnh báo outcome missing hoặc mapping policy |

Trong A/B test, việc **lọc chỉ người COMPLETE** sau randomization có thể làm hỏng so sánh ITT nếu độ đầy đủ chịu ảnh hưởng treatment. Hãy báo số assigned, missingness **theo nhánh**, tìm nguyên nhân và dùng thiết kế/phương pháp xử lý missing phù hợp, không âm thầm đổi denominator.

## 23. Kiểm tra sample ratio, contamination và hiện tượng giao thoa

Số assigned giả định là 600/600; đó là **tỷ lệ phân bổ kỳ vọng 1:1**. Nhưng số lượng cân bằng **không chứng minh randomization hợp lệ**. Cần kiểm tra:

- Mỗi canonical_user_id được gán **một variant duy nhất** và không thay đổi giữa thiết bị.
- Eligibility/recency, lịch sử hoạt động, market, platform được đo **trước treatment** và có cân bằng hợp lý.
- **Sample Ratio Mismatch (SRM):** tỷ lệ phân nhóm thực có phù hợp kế hoạch không? Nếu lệch phải điều tra assignment và logging.
- **Cross-exposure:** control có thấy thông điệp mới qua shared device, forwarded referral hoặc marketing overlap?
- **Interference:** ưu đãi, hàng tồn kho cạnh tranh, referral khiến outcome user này phụ thuộc treatment của user khác?
- **Cluster assignment:** nếu randomize ở cấp hộ gia đình, thị trường hay doanh nghiệp, phải phân tích/SE theo cụm thay vì coi từng người độc lập.

Nếu đồng thời nền tảng thay đổi hệ thống tìm kiếm cho cả T/C, kết quả đo được là chênh **chiến lược mới so với nền trong bối cảnh đó**, không tự ngoại suy sang mùa khác hoặc tập người dùng khác.

## 24. Phân tích giá trị kinh tế: reactivation không tự là doanh thu

Trong bảng giả định, **incremental reactivation khoảng 60 người** nhưng **incremental confirmed users chỉ khoảng 6 người** trên 600 treatment theo chênh lệch nhóm.

Giả định riêng: mỗi confirmed user tăng thêm tạo **300.000 VNĐ contribution margin** đã quy về đúng đơn vị **user có ≥1 confirmed**, và chi phí gửi/thiết lập liên hệ là **2.000 VNĐ trên một người assigned treatment**:

\[
\mathrm{ExpectedIncrementalContribution}
=6\times300.000
=\boxed{1.800.000\ \mathrm{VNĐ}}.
\]

\[
\mathrm{MessageCost}=600\times2.000
=\boxed{1.200.000\ \mathrm{VNĐ}}.
\]

\[
\mathrm{NetOfMessageCost}
=1.800.000-1.200.000
=\boxed{600.000\ \mathrm{VNĐ}}.
\]

**Đây là phép sizing kinh tế theo giả định**, không phải lợi nhuận đã chứng minh. Chưa trừ chi phí ưu đãi, vận hành, support, mất giá trị tương lai do opt-out, rủi ro hủy/hoàn tiền và uncertainty của hiệu ứng booking +1 đpt. Nên tính thêm **giá trị dài hạn (incremental LTV) có mô hình/holdout được kiểm chứng**, không gọi 60 người quay lại là 60 khách hàng tạo doanh thu.

Nếu phân tích giá trị booking theo **số booking** thay vì **số user có booking**, phải đổi metric và áp dụng phân phối số booking/user. Không nhân số incremental users với giá trị đơn hàng trung bình mà bỏ qua số booking hoặc refund.

## 25. Báo cáo độ bất định và nhiều mục tiêu

Một chiến dịch có thể “thắng” chỉ số tái kích hoạt nhưng chưa rõ trên sustained, booking hoặc guardrails. Để tránh cherry-pick:

1. **Đăng ký trước primary outcome:** reactivation D0–D13 trên toàn assigned.
2. **Secondary/gates:** sustained D14–D27, booking D0–D27 và opt-out D0–D27.
3. **Quy tắc quyết định:** mức lợi ích tối thiểu có ý nghĩa kinh doanh, giới hạn chấp nhận opt-out, chi phí và điều kiện bảo vệ người dùng.
4. **Multiple testing/repeated looks:** nếu kiểm nhiều outcome/segment hoặc nhìn kết quả hàng ngày, dùng phương pháp suy luận phù hợp thiết kế, không lấy p nhỏ nhất để tuyên bố thành công.
5. **Heterogeneity:** pre-specify recency/platform/market. Báo hiệu ứng với CI, kiểm tra interaction thay vì chỉ so p-values giữa nhóm.
6. **Theo dõi dài hạn:** nếu muốn retention 30/60/90 ngày sau can thiệp, chờ đủ maturity và có holdout duy trì; không suy từ D14–D27.

**Đừng biến chênh +2 đpt sustained thành kết luận chắc chắn** khi CI xấp xỉ gồm 0. Đồng thời, **opt-out +3 đpt** cần xem xét về trải nghiệm và quyền liên lạc ngay cả khi primary reactivation tăng rõ.

## 26. Quy trình kiểm tra nguyên nhân thay đổi hành vi

~~~mermaid
flowchart TD
    A["Chốt eligible lapsed users trước t0"] --> B["Randomize T/C, xác nhận ID và balance"]
    B --> C["D0-D13: qualifying reactivation"]
    C --> D["D14-D27: active dates, sustained/booking"]
    D --> E["Chờ maturity + source completeness"]
    E --> F["Tính ITT theo mọi assigned users"]
    F --> G["CI, guardrails và độ nhạy với missingness"]
    G --> H["Phân khúc recency trước t0 và timing"]
    H --> I["So booking, sustained, active days và opt-out"]
    I --> J{"Lợi ích có đủ và an toàn?"}
    J -->|"Chưa rõ"| K["Điều tra, theo dõi thêm hoặc test mới"]
    K --> G
    J -->|"Đủ bằng chứng"| L["Readout, quyết định rollout và monitor"]
~~~

Điểm then chốt là **khóa cohort và outcome trước khi nhìn dữ liệu**, đối chiếu những gì log ghi được với **sự thật nghiệp vụ**, sau đó mới dùng chênh lệch để bàn về cơ chế nhân quả.

## 27. Một mẫu dashboard cho can thiệp tái kích hoạt

| Thẻ/bảng | Hiển thị cần có | Tránh cách diễn giải |
| --- | --- | --- |
| **Eligible & assigned** | 1.200; T600/C600; eligibility ngày t0 | Nhầm số delivered thành denominator |
| **Primary ITT reactivation** | T30%, C20%, RD **+10 đpt**, CI | Gọi 180 T returns đều “do campaign” |
| **Sustained outcome** | T12%, C10%, RD **+2 đpt** | So 40% vs50% conditional như causal |
| **Booking outcome** | T10%, C9%, RD **+1 đpt** | Gọi booking_created là confirmed |
| **Guardrail opt-out** | T4%, C1%, RD **+3 đpt** | Bỏ qua rủi ro người dùng |
| **Intensity** | Active user-days/assigned: 1,00 vs0,80 | Suy mỗi người dùng một ngày |
| **Recency cohorts** | 28–55d và ≥56d từ pre-t0 | Phân khúc theo message_opened |
| **Timeline** | D0–13, D14–27, as-of và watermark | So người chưa mature với người đã đủ kỳ |
| **Quality** | Assigned, source COMPLETE, unmatched IDs | Ngầm coi missing là 0 |

Một biểu đồ đơn lẻ thường không đủ. Nên có **cumulative reactivation over time** theo assignment, một bảng secondary/guardrails cùng cửa sổ, và một bảng hoạt động theo recency baseline. Đừng vẽ 14-day outcomes và 28-day outcomes dưới cùng nhãn “retention” mà không chỉ rõ ngày bắt đầu/kết thúc.

## 28. Python — đối soát bảng tổng hợp và khoảng tin cậy

Mã sau **tự chứa**, chỉ yêu cầu pandas và NumPy; dùng đúng số liệu 600/600 của ví dụ chính. Đoạn mã để người học chạy trong môi trường của họ, **không chạy trong bước biên soạn Knowledge**.

~~~python
import numpy as np
import pandas as pd

tab = pd.DataFrame({
    "arm": ["T", "C"],
    "assigned": [600, 600],
    "reactivated14d": [180, 120],
    "sustained28d": [72, 60],
    "confirmed28d": [60, 54],
    "optout28d": [24, 6],
    "active_user_days28d": [600, 480],
}).set_index("arm")

assert tab["assigned"].sum() == 1200
assert tab.loc["T", "reactivated14d"] == 180
assert tab.loc["C", "reactivated14d"] == 120
assert (tab["sustained28d"] <= tab["reactivated14d"]).all()
assert (tab["confirmed28d"] <= tab["assigned"]).all()
assert (tab["optout28d"] <= tab["assigned"]).all()

for metric in [
    "reactivated14d", "sustained28d",
    "confirmed28d", "optout28d",
]:
    tab[metric + "_rate"] = tab[metric] / tab["assigned"]

p_t = tab.loc["T", "reactivated14d_rate"]
p_c = tab.loc["C", "reactivated14d_rate"]
n_t = tab.loc["T", "assigned"]
n_c = tab.loc["C", "assigned"]

rd = p_t - p_c
rr = p_t / p_c
se = np.sqrt(
    p_t*(1-p_t)/n_t + p_c*(1-p_c)/n_c
)
ci = (rd - 1.96*se, rd + 1.96*se)
incremental = n_t * rd
nnt = 1/rd

assert np.isclose(p_t, 0.30)
assert np.isclose(p_c, 0.20)
assert np.isclose(rd, 0.10)
assert np.isclose(rr, 1.50)
assert np.isclose(incremental, 60)
assert np.isclose(nnt, 10)
assert np.isclose(se, np.sqrt(0.0006166666666666666))
assert np.allclose(ci, [0.051327, 0.148673], atol=1e-5)

secondary = {
    "sustained_rd": (
        tab.loc["T", "sustained28d_rate"]
        - tab.loc["C", "sustained28d_rate"]
    ),
    "confirmed_rd": (
        tab.loc["T", "confirmed28d_rate"]
        - tab.loc["C", "confirmed28d_rate"]
    ),
    "optout_rd": (
        tab.loc["T", "optout28d_rate"]
        - tab.loc["C", "optout28d_rate"]
    ),
    "days_per_assigned_T": (
        tab.loc["T", "active_user_days28d"] / n_t
    ),
    "days_per_assigned_C": (
        tab.loc["C", "active_user_days28d"] / n_c
    ),
}
assert np.isclose(secondary["sustained_rd"], 0.02)
assert np.isclose(secondary["confirmed_rd"], 0.01)
assert np.isclose(secondary["optout_rd"], 0.03)
assert secondary["days_per_assigned_T"] == 1.0
assert secondary["days_per_assigned_C"] == 0.8

# CI xấp xỉ sustained, trên toàn assigned, không
# phải 72/180 so với 60/120.
s_t = tab.loc["T", "sustained28d_rate"]
s_c = tab.loc["C", "sustained28d_rate"]
se_s = np.sqrt(
    s_t*(1-s_t)/n_t + s_c*(1-s_c)/n_c
)
ci_s = (
    secondary["sustained_rd"] - 1.96*se_s,
    secondary["sustained_rd"] + 1.96*se_s,
)
assert ci_s[0] < 0 < ci_s[1]

print(tab)
print("ITT reactivation RD:", rd)
print("ITT approximate Wald 95% CI:", ci)
print("Sustained RD and CI:", secondary["sustained_rd"], ci_s)
print("Other outcomes:", secondary)
~~~

**Các CI trong code là xấp xỉ Wald không hiệu chỉnh** cho hai tỷ lệ nhị phân ở hai nhóm user độc lập. Với randomization theo cụm, thiếu dữ liệu, phân tầng, repeated looks hoặc sample nhỏ, cần dùng suy luận phù hợp thiết kế. Đừng coi 40% vs50% trong những người đã tái kích hoạt là treatment effect.

## 29. Python — xử lý sự kiện từng người và các ranh giới D13/D14/D28

Đây là một **micro-demo riêng gồm 8 người**, không được cộng vào cohort 1.200 người. Các user đã đủ điều kiện lapsed trước t0 theo giả định và có nguồn đầy đủ. t0 là **01/10/2026 00:00 Asia/Ho_Chi_Minh** cho cả tám người.

Các event minh họa:

| User | Arm | Hành vi theo thời gian |
| --- | --- | --- |
| **t1** | T | 03/10 qualifying; 15 và 18/10 qualifying |
| **t2** | T | 14/10 qualifying; 20/10 qualifying |
| **t3** | T | 15 và 22/10 qualifying, **không** reactivated D0–D13 |
| **t4** | T | 01/10 chỉ app_opened |
| **c1** | C | 05/10 qualifying; 16 và 21/10 qualifying |
| **c2** | C | 10/10 qualifying; 20/10 qualifying |
| **c3** | C | 29/10 qualifying, nằm **ngoài D0–D27** |
| **c4** | C | 11/10 chỉ push_received |

Vì t3 có hai ngày hoạt động D14–D27 nhưng **không có D0–D13 reactivation**, t3 **không đạt composite sustained** của bài. Đây là lý do cần triển khai đúng cả hai điều kiện.

~~~python
import pandas as pd

assignments = pd.DataFrame({
    "user_id": ["t1", "t2", "t3", "t4",
                "c1", "c2", "c3", "c4"],
    "arm": ["T"]*4 + ["C"]*4,
})
assert assignments["user_id"].is_unique
t0 = pd.Timestamp(
    "2026-10-01T00:00:00+07:00"
).tz_convert("UTC")
end_reactivation = t0 + pd.Timedelta(days=14)
end_followup = t0 + pd.Timedelta(days=28)

raw = pd.DataFrame([
    ("t1", "2026-10-03T09:00:00+07:00",
     "search_completed", "client", "e01"),
    ("t1", "2026-10-03T09:00:00+07:00",
     "search_completed", "client", "e01"),  # Retry.
    ("t1", "2026-10-15T10:00:00+07:00",
     "listing_saved", "client", "e02"),
    ("t1", "2026-10-18T11:00:00+07:00",
     "search_completed", "client", "e03"),
    ("t2", "2026-10-14T14:00:00+07:00",
     "search_completed", "client", "e04"),
    ("t2", "2026-10-20T14:00:00+07:00",
     "listing_saved", "client", "e05"),
    ("t3", "2026-10-15T08:00:00+07:00",
     "search_completed", "client", "e06"),
    ("t3", "2026-10-22T08:00:00+07:00",
     "listing_saved", "client", "e07"),
    ("t4", "2026-10-01T08:00:00+07:00",
     "app_opened", "client", "e08"),
    ("c1", "2026-10-05T09:00:00+07:00",
     "search_completed", "client", "e09"),
    ("c1", "2026-10-16T09:00:00+07:00",
     "listing_saved", "client", "e10"),
    ("c1", "2026-10-21T09:00:00+07:00",
     "search_completed", "client", "e11"),
    ("c2", "2026-10-10T12:00:00+07:00",
     "search_completed", "client", "e12"),
    ("c2", "2026-10-20T12:00:00+07:00",
     "listing_saved", "client", "e13"),
    ("c3", "2026-10-29T12:00:00+07:00",
     "booking_request_accepted", "booking_service", "e14"),
    ("c4", "2026-10-11T09:00:00+07:00",
     "push_received", "notification_service", "e15"),
], columns=[
    "user_id", "occurred_at", "event_name",
    "producer", "event_id"
])
raw["occurred_at"] = pd.to_datetime(
    raw["occurred_at"], utc=True
)
assert len(raw) == 16

# Event ID của retry ổn định, collision payload được
# kiểm tra trước khi loại hàng gửi lại.
key = ["producer", "event_id"]
for col in ["user_id", "event_name", "occurred_at"]:
    assert (
        raw.groupby(key)[col].nunique(dropna=False).max()
        == 1
    )
ev = raw.drop_duplicates(key).copy()
assert len(ev) == 15

active = {
    "search_completed",
    "listing_saved",
    "booking_request_accepted",
}
ev = ev.loc[ev["event_name"].isin(active)].copy()
ev["local_date"] = (
    ev["occurred_at"]
    .dt.tz_convert("Asia/Ho_Chi_Minh")
    .dt.date
)

r0 = ev.loc[
    (ev["occurred_at"] >= t0)
    & (ev["occurred_at"] < end_reactivation)
]
post = ev.loc[
    (ev["occurred_at"] >= end_reactivation)
    & (ev["occurred_at"] < end_followup)
]
reac_ids = set(r0["user_id"])
post_days = post.groupby("user_id")["local_date"].nunique()

out = assignments.copy()
out["reactivated"] = out["user_id"].isin(reac_ids)
out["post_active_days"] = (
    out["user_id"].map(post_days).fillna(0).astype(int)
)
out["sustained"] = (
    out["reactivated"] & out["post_active_days"].ge(2)
)

assert reac_ids == {"t1", "t2", "c1", "c2"}
assert set(out.loc[out["sustained"], "user_id"]) == {
    "t1", "c1"
}
assert out.loc[out["user_id"].eq("t3"),
               "post_active_days"].iloc[0] == 2
assert not out.loc[
    out["user_id"].eq("t3"), "sustained"
].iloc[0]
assert not out.loc[
    out["user_id"].eq("c3"), "reactivated"
].iloc[0]

summary = out.groupby("arm").agg(
    n_assigned=("user_id", "count"),
    n_reactivated=("reactivated", "sum"),
    n_sustained=("sustained", "sum"),
)
assert summary["n_assigned"].to_dict() == {
    "T": 4, "C": 4
}
assert summary["n_reactivated"].to_dict() == {
    "T": 2, "C": 2
}
assert summary["n_sustained"].to_dict() == {
    "T": 1, "C": 1
}
print(out)
print(summary)
~~~

**Điểm cần chú ý:** micro-demo chỉ kiểm tra **logic thời gian, sự kiện hợp lệ và composite outcome**; bốn người/nhánh **không** dùng để chứng minh tác động thống kê. Đừng gộp dữ liệu micro với số tổng hợp 600/600.

## 30. SQL — tạo user-level outcome từ assignment, không lọc theo người quay lại

Ví dụ SQL theo phong cách **PostgreSQL** dưới đây minh họa tạo outcome theo từng user trên các nguồn authoritative. Giả định:

- **experiment_assignments** có **duy nhất một dòng trên experiment_id + canonical_user_id**, với arm T/C, eligible_at_t0, t0_utc là **nửa đêm địa phương** của ngày gán, matured_28d và all_sources_complete từ pipeline QA.
- **product_events** có canonical_user_id, occurred_at (timestamptz), producer, event_id, event_name; đã kiểm tra collision và khử replay ở tầng upstream.
- **booking_confirmed_facts** có fact hợp lệ theo booking domain (không lấy UI success), user_id, confirmed_at.
- **consent_transitions** có user_id, occurred_at và transition_type ghi marketing_opt_out.
- Mọi assignment trong ví dụ cùng ngày 01/10, timezone Việt Nam **không có DST**. Với các timezone có DST hoặc t0 khác 00:00, cần thay cách định nghĩa ranh giới sang N **local dates** theo contract, không mặc định interval giờ tương đương.

~~~sql
WITH cohort AS (
    SELECT
        canonical_user_id AS user_id,
        arm,
        t0_utc AS t0,
        matured_28d,
        all_sources_complete
    FROM experiment_assignments
    WHERE experiment_id = 'reactivation-demo'
      AND eligible_at_t0 = TRUE
),
reactivated AS (
    SELECT DISTINCT a.user_id
    FROM cohort AS a
    JOIN product_events AS e
      ON e.canonical_user_id = a.user_id
     AND e.event_name IN (
        'search_completed',
        'listing_saved',
        'booking_request_accepted'
     )
     AND e.occurred_at >= a.t0
     AND e.occurred_at < a.t0 + INTERVAL '14 days'
),
post_activity_days AS (
    SELECT
        a.user_id,
        COUNT(DISTINCT (
            e.occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date) AS n_post_days
    FROM cohort AS a
    JOIN product_events AS e
      ON e.canonical_user_id = a.user_id
     AND e.event_name IN (
        'search_completed',
        'listing_saved',
        'booking_request_accepted'
     )
     AND e.occurred_at >= a.t0 + INTERVAL '14 days'
     AND e.occurred_at < a.t0 + INTERVAL '28 days'
    GROUP BY a.user_id
),
booked AS (
    SELECT DISTINCT a.user_id
    FROM cohort AS a
    JOIN booking_confirmed_facts AS b
      ON b.canonical_user_id = a.user_id
     AND b.confirmed_at >= a.t0
     AND b.confirmed_at < a.t0 + INTERVAL '28 days'
     AND b.is_valid_confirmation = TRUE
),
opted_out AS (
    SELECT DISTINCT a.user_id
    FROM cohort AS a
    JOIN consent_transitions AS c
      ON c.canonical_user_id = a.user_id
     AND c.transition_type = 'marketing_opt_out'
     AND c.occurred_at >= a.t0
     AND c.occurred_at < a.t0 + INTERVAL '28 days'
),
user_outcomes AS (
    SELECT
        a.user_id,
        a.arm,
        -- NULL là chưa đánh giá được, KHÔNG phải 0.
        CASE
            WHEN a.matured_28d IS DISTINCT FROM TRUE
              OR a.all_sources_complete IS DISTINCT FROM TRUE
              THEN NULL
            WHEN r.user_id IS NOT NULL THEN 1
            ELSE 0
        END AS reactivated14d,
        CASE
            WHEN a.matured_28d IS DISTINCT FROM TRUE
              OR a.all_sources_complete IS DISTINCT FROM TRUE
              THEN NULL
            WHEN r.user_id IS NOT NULL
             AND COALESCE(p.n_post_days, 0) >= 2 THEN 1
            ELSE 0
        END AS sustained28d,
        CASE
            WHEN a.matured_28d IS DISTINCT FROM TRUE
              OR a.all_sources_complete IS DISTINCT FROM TRUE
              THEN NULL
            WHEN b.user_id IS NOT NULL THEN 1
            ELSE 0
        END AS confirmed28d,
        CASE
            WHEN a.matured_28d IS DISTINCT FROM TRUE
              OR a.all_sources_complete IS DISTINCT FROM TRUE
              THEN NULL
            WHEN o.user_id IS NOT NULL THEN 1
            ELSE 0
        END AS optout28d
    FROM cohort AS a
    LEFT JOIN reactivated AS r USING (user_id)
    LEFT JOIN post_activity_days AS p USING (user_id)
    LEFT JOIN booked AS b USING (user_id)
    LEFT JOIN opted_out AS o USING (user_id)
)
SELECT
    arm,
    COUNT(*) AS n_assigned,
    COUNT(reactivated14d) AS n_evaluable,
    COUNT(*) - COUNT(reactivated14d) AS n_missing,
    SUM(reactivated14d) AS n_reactivated,
    AVG(reactivated14d::numeric) AS rate_reactivated,
    SUM(sustained28d) AS n_sustained,
    AVG(sustained28d::numeric) AS rate_sustained,
    SUM(confirmed28d) AS n_confirmed_users,
    AVG(confirmed28d::numeric) AS rate_confirmed,
    SUM(optout28d) AS n_optout,
    AVG(optout28d::numeric) AS rate_optout
FROM user_outcomes
GROUP BY arm
ORDER BY arm;
~~~

**Gates bắt buộc trước khi gọi đây là ITT:**

1. Kiểm tra **cohort unique user_id** và assignment đúng experiment, không âm thầm SELECT DISTINCT để che việc gán một user vào nhiều variants.
2. Xác minh cờ **matured_28d** và **all_sources_complete** phản ánh đầy đủ nguồn từ t0 tới cuối D27, trên từng user; có thể dùng quality watermark theo ngày/prod.
3. Nếu **n_missing > 0**, tỷ lệ AVG trên non-NULL là **complete-case**, **không tự là ITT**. Báo missing theo arm và điều tra/cân nhắc phương pháp missing-data phù hợp thay vì lọc rồi tuyên bố causal.
4. Khử replay bằng event ID ở nguồn, kiểm tra identity mapping as-of và định nghĩa qualifying actions nhất quán giữa T/C.
5. Đảm bảo confirmed là booking state authoritative và optout là consent transition, không suy từ client UI.
6. Với enrollment tại nhiều mốc ngày hoặc vùng có DST, chốt ranh giới **local dates**, không lấy ngày lịch tùy tiện từ timestamp UTC.
7. Nếu treatment làm user đổi định danh hoặc chuyển thiết bị, kiểm tra missingness/identity drift **theo arm**.

Truy vấn tính cửa sổ 14/28 ngày trong ví dụ theo t0; cần thêm kiểm tra privacy và giới hạn truy cập dữ liệu. Với kho dữ liệu lớn, nên materialize distinct user-days và tối ưu join/partition, nhưng không đánh đổi tính đúng của outcome.

## 31. R base — tự kiểm tra ITT và outcomes phụ

Đoạn R **độc lập với Python**, dùng bảng tổng hợp giả định. Không cần cài package ngoài:

~~~r
arm <- c("T", "C")
assigned <- c(600L, 600L)
reactivated <- c(180L, 120L)
sustained <- c(72L, 60L)
confirmed <- c(60L, 54L)
optout <- c(24L, 6L)
user_days <- c(600L, 480L)

stopifnot(
  sum(assigned) == 1200,
  all(sustained <= reactivated),
  all(confirmed <= assigned),
  all(optout <= assigned)
)

p_r <- reactivated / assigned
rd <- p_r[1] - p_r[2]
rr <- p_r[1] / p_r[2]
se_rd <- sqrt(
  p_r[1]*(1-p_r[1])/assigned[1] +
  p_r[2]*(1-p_r[2])/assigned[2]
)
ci_rd <- rd + c(-1, 1)*1.96*se_rd

p_s <- sustained / assigned
rd_s <- p_s[1] - p_s[2]
se_s <- sqrt(
  p_s[1]*(1-p_s[1])/assigned[1] +
  p_s[2]*(1-p_s[2])/assigned[2]
)
ci_s <- rd_s + c(-1, 1)*1.96*se_s

rd_b <- confirmed[1]/assigned[1] -
        confirmed[2]/assigned[2]
rd_o <- optout[1]/assigned[1] -
        optout[2]/assigned[2]
days_per_assigned <- user_days / assigned

stopifnot(
  isTRUE(all.equal(unname(p_r), c(.3, .2))),
  isTRUE(all.equal(rd, .10)),
  isTRUE(all.equal(rr, 1.5)),
  isTRUE(all.equal(rd_s, .02)),
  isTRUE(all.equal(rd_b, .01)),
  isTRUE(all.equal(rd_o, .03)),
  isTRUE(all.equal(days_per_assigned, c(1, .8))),
  ci_rd[1] > 0,
  ci_s[1] < 0 && ci_s[2] > 0
)

print(data.frame(
  arm, assigned, reactivated, sustained,
  confirmed, optout, user_days
))
print(list(
  reactivation_RD = rd, reactivation_RR = rr,
  reactivation_CI95_Wald = ci_rd,
  sustained_RD = rd_s, sustained_CI95_Wald = ci_s,
  confirmed_RD = rd_b, optout_RD = rd_o,
  days_per_assigned = days_per_assigned
))
~~~

Vì R và Python nhận cùng **bảng tổng hợp**, kết quả tương ứng phải khớp. Đây là kiểm tra phép tính, **không tự xác thực điều kiện ngẫu nhiên hóa, source completeness hay hiệu ứng lâu dài**.

## 32. Mẫu readout cho stakeholder: hiệu ứng ngắn hạn và giới hạn

| Nội dung | Kết quả trong dữ liệu giả định |
| --- | --- |
| **Đối tượng** | 1.200 users lapsed ≥28 ngày, T600/C600, được gán 01/10 |
| **Primary** | Reactivation D0–D13, T30% vs C20%, **RD +10 đpt** |
| **Độ bất định primary** | Wald 95% CI xấp xỉ **+5,13 tới +14,87 đpt** |
| **Incremental return** | Khoảng **60 reactivated users thêm** trên 600 T theo chênh nhóm |
| **Sustained composite** | T12% vs C10%, **RD +2 đpt**, CI xấp xỉ gồm 0 |
| **Booking confirmed** | T10% vs C9%, **RD +1 đpt**, chưa chắc có giá trị kinh tế thực |
| **Marketing opt-out** | T4% vs C1%, **RD +3 đpt**, guardrail đáng lo |
| **Intensity** | 1,00 vs 0,80 qualifying active user-days/assigned trong D0–D27 |
| **Điều kiện** | User-level assignment, 28d lapsed, matured và source COMPLETE |
| **Chưa suy được** | Hiệu ứng retention dài hạn, LTV bền vững, hiệu ứng riêng của tin nhắn đã nhận |
| **Hành động tiếp** | Xem lại thiết kế thông điệp, opt-out, theo dõi dài hơn và test về confirmed/value |

Đoạn diễn giải mẫu:

> “Trong bộ dữ liệu thử nghiệm giả định, chiến lược mới tăng tỷ lệ người dùng lapsed quay lại trong 14 ngày từ **20% lên 30%** theo ITT, chênh **+10 điểm phần trăm**. Tuy nhiên, outcome quay lại bền vững ở D14–D27 chỉ tăng **+2 điểm phần trăm** với khoảng tin cậy xấp xỉ bao gồm 0, trong khi marketing opt-out tăng **+3 điểm phần trăm**. Vì vậy, chưa đủ cơ sở chỉ từ primary lift để khẳng định chiến dịch cải thiện retention hoặc giá trị dài hạn; cần xem nguyên nhân opt-out, booking outcome, uncertainty và theo dõi thêm.”

**Readout tốt cần giữ cả thành công và hạn chế cùng hiện diện.** Không giấu guardrail dưới phần phụ lục trong khi headline chỉ ghi “reactivation +50%” mà không có thông tin 50% là **relative lift của primary**.

## 33. Các sai lầm thường gặp

| Sai lầm | Điều gì sai | Cách sửa |
| --- | --- | --- |
| Gọi người không active 28 ngày là đã churn chắc chắn | Chu kỳ sử dụng khác nhau | Định nghĩa lapsed/churn theo sản phẩm |
| Reactivation chỉ bằng app_opened hoặc push_received | Tăng tương tác kỹ thuật giả | Dùng qualifying action có giá trị |
| Chọn eligible sau khi nhìn kết quả | Selection bias | Eligibility snapshot trước t0 |
| So tỷ lệ trước/sau một nhóm rồi gọi lift causal | Không có counterfactual | Randomized holdout hoặc thiết kế quan sát có giả định |
| Gọi cả 180 người T quay lại là “do campaign” | Còn 20% baseline tự quay lại | Chênh ITT T−C |
| Dùng delivered=540 làm mẫu số T nhưng assigned=600 cho C | Post-treatment denominator | Giữ toàn bộ assigned cho ITT |
| Chỉ so người đã mở email | Chọn lọc người đã phản ứng | Open/click là diagnostic, không là quần thể gốc |
| So 72/180 vs 60/120 và gọi hiệu ứng retention | Conditioning on outcome sau treatment | So 72/600 vs60/600 cho composite ITT |
| Coi 1 lần quay lại là giữ chân lâu dài | Một event không chứng minh bền vững | Outcome sustained và cohort follow-up dài |
| Đồng nhất D14–D27 theo assignment với D14 kể từ return | Trộn hai đồng hồ | Viết rõ anchor và cửa sổ |
| Phân loại người mới 2 ngày vào nghiên cứu 14d là thất bại | Right censoring | Maturity hoặc survival model |
| Ngày không có log được tính inactive | Source INCOMPLETE khác 0 | Watermark, backfill, status unknown |
| Ghép anonymous và user ID sai | Overcount/undercount | Identity mapping as-of |
| Retry event làm tăng active count | Duplicate occurrences | Stable event_id và dedup |
| Sử dụng booked_from_UI làm booking confirmed | Sai business fact | Domain state transition |
| Phân khúc theo click/open sau treatment | Collider/selection | Chỉ dùng pre-treatment segments cho effect heterogeneity |
| So segment p-value nhỏ với segment p-value lớn | Không kiểm định tương tác | Ước lượng effect interaction và CI |
| Tuyên bố hiệu ứng LTV từ return 14 ngày | Ngoại suy vượt cửa sổ | Theo dõi dài hạn, net contribution |
| Quên opt-out, spam, hoàn tiền | Tối ưu sai mục tiêu | Guardrails và threshold quyết định |
| Đọc CI của sustained như chắc chắn tăng | CI bao gồm 0 | Báo uncertainty trung thực |
| Gọi low/base/high scenario là CI | Nhầm giả định và suy luận | Phân biệt scenario vs interval |
| Dùng cùng user cho nhiều campaign không có holdout | Attribution chồng lấn | Phân bổ/suppression và kiểm tra contamination |
| Lọc source-complete hậu treatment không báo missing | ITT biến thành complete-case | Nêu n_assigned, n_missing và sensitivity |
| Không kiểm tra SRM và randomization unit | Có thể sai ngay từ assignment | QA trước khi ước lượng effect |

## 34. Bài tập thực hành độc lập: chiến dịch 800 người

Đây là **một bộ dữ liệu hoàn toàn khác** với ví dụ 1.200 người và micro-demo tám người. Không cộng hoặc so trực tiếp các lượng outcome giữa ba bộ.

Giả định **800 người dùng lapsed ít nhất 28 ngày**, qualifying action giống phần chính, có đầy đủ lịch sử và eligibility trước t0. Experiment randomize **400 người T, 400 người C** ngày **01/11/2026**, t0 lúc 00:00 theo Asia/Ho_Chi_Minh. Reactivation được đo từ **01–14/11 (D0–D13)**, sustained composite yêu cầu reactivated trong D0–D13 và ≥2 active dates từ **15–28/11 (D14–D27)**. Snapshot **06/12/2026** đã trưởng thành và tất cả nguồn giả định COMPLETE.

| Chỉ số theo cohort | **T** | **C** |
| --- | ---: | ---: |
| Assigned users | **400** | **400** |
| Delivered thông điệp T | **360** | Không áp dụng |
| Reactivated D0–D13 | **116** | **84** |
| Sustained composite D0–D27 | **40** | **36** |
| Users ≥1 booking confirmed D0–D27 | **32** | **30** |
| Marketing opt-out D0–D27 | **20** | **4** |

Phân nhóm **trước t0** theo số ngày đã vắng mặt:

| Recency | T assigned | T reactivated | C assigned | C reactivated |
| --- | ---: | ---: | ---: | ---: |
| **28–55 ngày** | **200** | **70** | **200** | **50** |
| **≥56 ngày** | **200** | **46** | **200** | **34** |

Các số ở hai bảng **đã đối soát**: T reactivated 70+46=116 và C 50+34=84.

Giả định kinh tế cho bài tập: mỗi **confirmed user tăng thêm** mang **250.000 VNĐ contribution margin**, còn chi phí gửi chiến lược là **1.000 VNĐ trên mỗi người T được phân bổ** (đều là giả định, chưa kể ưu đãi/rủi ro).

### Yêu cầu

1. Tính **reactivation rate T/C**, **risk difference theo đpt**, **risk ratio** và **relative lift**.
2. Nếu cả 400 người T có outcome quan sát đầy đủ và assignment ngẫu nhiên hợp lệ, có **bao nhiêu người tái kích hoạt thêm theo kỳ vọng** so với counterfactual control?
3. Tính **NNT = 1/RD** và giải thích vì sao đây không phải số người chắc chắn sẽ quay lại.
4. Tính **SE không gộp và khoảng tin cậy Wald 95% xấp xỉ** cho reactivation risk difference.
5. Tính **sustained rate trên toàn assigned**, chênh theo đpt; sau đó tính **sustained/returned** ở hai nhánh và giải thích vì sao **không** so tỷ lệ sau return như hiệu ứng causal.
6. Tính **booking confirmed user rate**, opt-out rate và các chênh T−C.
7. Tính RD tái kích hoạt riêng cho hai phân khúc pre-t0 và nhận xét điều gì có thể/không thể suy về heterogeneity.
8. Một đồng nghiệp lấy **116/360** rồi so với 84/400. Nêu ít nhất hai lý do cách tính ấy không phải primary ITT.
9. Dưới giả định kinh tế ở trên, quy đổi incremental confirmed users và chi phí chiến lược thành contribution **sau chi phí gửi**. Vì sao chưa được gọi là net profit/ROI?
10. Viết readout gồm **primary, sustained, guardrail, uncertainty và đề xuất bước tiếp theo**, không khẳng định hiệu quả retention dài hạn từ một lần quay lại.

Hãy ghi công thức, đơn vị và cửa sổ. Không dùng T delivered=360 làm denominator của primary, và không cộng số liệu bài này với ví dụ chính.

## 35. Tự đối chiếu bài tập

### 1. Primary reactivation

\[
\widehat p_T=116/400=\boxed{29\%},
\qquad
\widehat p_C=84/400=\boxed{21\%}.
\]

\[
\boxed{\widehat{RD}=29\%-21\%=+8\ \text{đpt}}.
\]

\[
\widehat{RR}=\frac{29\%}{21\%}
\approx\boxed{1{,}381},
\]

\[
\text{Relative lift}=(1{,}381-1)\times100\%
\approx\boxed{+38{,}10\%}.
\]

Không gọi “+8%” là đủ rõ vì có thể hiểu là relative lift, trong khi đây là **+8 điểm phần trăm**.

### 2–3. Incremental returns và NNT

\[
400\times0{,}08=\boxed{32\ \text{reactivated users thêm theo kỳ vọng}}.
\]

\[
NNT=1/0{,}08=\boxed{12{,}5}.
\]

Có thể làm tròn thành **khoảng 13 người được gán treatment cho một reactivation thêm trung bình** theo mức hiệu ứng này. Đây là nghịch đảo RD ước lượng, không phải bảo đảm có đúng một người cụ thể được cứu cứ sau 13 người.

### 4. Khoảng tin cậy xấp xỉ

\[
SE=
\sqrt{\frac{0{,}29(0{,}71)}{400}
+\frac{0{,}21(0{,}79)}{400}}
=\sqrt{0{,}0009295}
\approx\boxed{0{,}03049}.
\]

\[
95\%\ CI_{\mathrm{Wald}}
\approx0{,}08\pm1{,}96(0{,}03049)
\approx[0{,}0202;\ 0{,}1398].
\]

Trên thang điểm phần trăm: **+2,02 đến +13,98 đpt**. Đây là **Wald CI xấp xỉ**, chỉ có ý nghĩa khi các giả định thiết kế/sai số chuẩn phù hợp, không thay đánh giá chất lượng event và missing.

### 5. Sustained return

Trên **toàn assigned**:

\[
p_{S,T}=40/400=\boxed{10\%},
\qquad p_{S,C}=36/400=\boxed{9\%}.
\]

\[
\boxed{RD_{S}=+1\ \text{đpt}}.
\]

Trong **những người đã reactivated**, tỷ lệ mô tả:

\[
40/116\approx\boxed{34{,}48\%},
\quad36/84\approx\boxed{42{,}86\%}.
\]

Không suy treatment “làm giảm chất lượng” từ so sánh này, vì **điều kiện reactivated là kết quả sau randomization** và hai tập người đã chọn có thể khác nhau về động lực, nhu cầu và khả năng hoạt động dài hạn.

### 6. Booking và opt-out

Booking confirmed users:

\[
32/400=8\%\ \mathrm{(T)},
\quad30/400=7{,}5\%\ \mathrm{(C)},
\quad\boxed{RD_B=+0{,}5\ \text{đpt}}.
\]

Opt-out:

\[
20/400=5\%\ \mathrm{(T)},
\quad4/400=1\%\ \mathrm{(C)},
\quad\boxed{RD_O=+4\ \text{đpt}}.
\]

Tăng primary reactivation rõ hơn tăng booking, trong khi opt-out cao hơn; cần xem trọng cả hiệu quả và guardrail.

### 7. Phân khúc recency trước t0

Nhóm vắng **28–55 ngày**:

\[
70/200-50/200=35\%-25\%
=\boxed{+10\ \text{đpt}}.
\]

Nhóm vắng **≥56 ngày**:

\[
46/200-34/200=23\%-17\%
=\boxed{+6\ \text{đpt}}.
\]

Hai RD quan sát khác nhau **4 đpt**, nhưng sample mỗi segment chỉ 200 người/arm; cần confidence intervals và kiểm định tương tác trước khi nói can thiệp thật sự hiệu quả hơn theo recency. So một p-value nhỏ với một p-value lớn **không thay thế interaction test**.

### 8. Không dùng delivered làm denominator primary

**116/360≈32,22%** không được coi là rate trong nhóm delivered nếu chưa biết bao nhiêu người trong 116 thực sự nằm trong 360. Hơn nữa, **delivery xảy ra sau assignment** và có thể liên quan thiết bị/khả năng online hoặc hành vi; lọc nó làm mất randomization. ITT chuẩn theo bài là **116/400 so với 84/400**.

### 9. Contribution sau chi phí gửi

Tỷ lệ booking T−C **+0,5 đpt**, nên theo 400 người T:

\[
400\times0{,}005=\boxed{2\ \text{confirmed users thêm theo chênh nhóm}}.
\]

\[
\text{Incremental contribution}=2\times250.000
=\boxed{500.000\ \text{VNĐ}}.
\]

\[
\text{Cost}=400\times1.000=\boxed{400.000\ \text{VNĐ}}.
\]

\[
\text{Net of send cost}=500.000-400.000
=\boxed{100.000\ \text{VNĐ}}.
\]

Đây chỉ là **kịch bản giá trị trước các chi phí/rủi ro khác**; booking difference nhỏ và chưa được chứng minh đủ độ chắc chắn. Chưa kể opt-out ảnh hưởng giá trị tương lai, ưu đãi, support và sai số margin, nên không gọi đó là lợi nhuận ròng chắc chắn.

### 10. Readout mẫu

> “Trong nhóm 800 người lapsed giả định được randomize, chiến lược mới cho tỷ lệ reactivation 14 ngày là **29%**, so **21%** ở control; RD **+8 đpt**, CI Wald 95% xấp xỉ **+2,02 tới +13,98 đpt**. Tuy nhiên sustained composite chỉ **10% vs 9%** và opt-out **5% vs 1%**, vì vậy chưa có bằng chứng đủ để gọi đây là cải thiện giữ chân dài hạn. Trước khi mở rộng cần xác minh chất lượng event, cân bằng phân bổ, tác động booking, nguyên nhân opt-out và theo dõi thêm với holdout phù hợp.”

## 36. Quy trình nghiệm thu phân tích tái kích hoạt

| Bước | Câu hỏi kiểm tra | Dấu hiệu cần xử lý |
| --- | --- | --- |
| **Cohort snapshot** | Lapsed 28d được tính trước t0? | Eligibility cập nhật sau campaign |
| **Assignment** | Mỗi user đúng một arm, đúng unit? | SRM, trùng ID, đổi variant |
| **Exposure** | Delivery/open chỉ là diagnostic? | Denominator thay theo delivered |
| **Reactivation** | Qualifying event có thực sự có giá trị? | Dùng push_received hoặc app_opened |
| **Timeline** | D0–13/D14–27 và timezone đúng? | Event D14 bị gắn D13; clock skew |
| **Maturity** | Mọi user đủ thời gian follow-up? | Người mới gán bị coi 0 |
| **Source completeness** | Có watermark và restatement? | Missing thành no return |
| **Identity** | Guest/login, nhiều thiết bị đã giải quyết? | Một người thành nhiều ID |
| **Booking** | Confirmed state từ domain? | Client success screen được xem là booking |
| **ITT** | Giữ denominator theo assignment? | Chỉ phân tích opened/clicked |
| **Secondary** | Sustained có đúng composite đã chốt? | Dùng thời gian từ reactivation không báo |
| **Guardrails** | Opt-out, spam, refund được đo cả hai arm? | Chỉ nhìn reactivation |
| **Uncertainty** | SE theo đơn vị randomization? | Dùng CI user-iid cho cluster test |
| **Segments** | Pre-t0 và interaction đủ tin cậy? | Phân khúc sau treatment |
| **Economics** | Margin đúng đơn vị, đủ chi phí? | Gọi return users là bookings/revenue |
| **Decision** | Có ngưỡng lợi ích/rủi ro và follow-up? | Chốt rollout chỉ theo một headline |

## 37. Checklist trước khi đề xuất mở rộng chiến dịch

- [ ] Đã định nghĩa inactive, lapsed, churn và reactivation phù hợp chu kỳ sản phẩm.
- [ ] Eligibility snapshot dùng **dữ liệu trước t0**, gồm 28 ngày vắng hoạt động và quyền liên lạc.
- [ ] Có nhóm đối chứng hoặc thiết kế nhân quả với giả định rõ ràng.
- [ ] Randomization unit, assignment version, SRM và contamination đã QA.
- [ ] Cửa sổ reactivation D0–D13 và sustained D14–D27 được chốt trước khi xem dữ liệu.
- [ ] Không đồng nhất “sau assignment” với “sau khi reactivated”.
- [ ] Qualifying event có giá trị; app_opened/push_received không tự đủ điều kiện.
- [ ] Đã phân biệt first return, multiple events và active user-days.
- [ ] Có nguồn chuẩn cho booking confirmed và consent opt-out.
- [ ] Event ID, identity, dedup, timezone và occurred_at được đối soát.
- [ ] Mọi user đủ maturity; source COMPLETE hoặc missingness được báo rõ theo arm.
- [ ] Mẫu số primary ITT là **tất cả assigned eligible**, không chỉ delivered/opened.
- [ ] Có bảng T/C reactivation, risk difference đpt, RR và uncertainty phù hợp.
- [ ] Không gọi 180 return của T đều do chiến dịch; incremental so counterfactual C.
- [ ] Nếu dùng NNT, mô tả là nghịch đảo RD ước lượng, không cam kết cá nhân.
- [ ] Sustained outcome dùng **toàn assigned denominator** để so causal ITT.
- [ ] Tỷ lệ sustained conditional-on-reactivated chỉ gắn nhãn mô tả, không suy nhân quả.
- [ ] Đã phân tích booking và cường độ hoạt động, không chỉ one-time return.
- [ ] Marketing opt-out, spam, cancel/refund và các guardrails được xem xét.
- [ ] Phân khúc recency/platform được đo trước can thiệp và kiểm tra interaction khi cần.
- [ ] Không đồng nhất relative lift với điểm phần trăm hoặc scenario range với CI.
- [ ] Nếu có multiple tests/peeking, cách kiểm soát bất định phù hợp đã được áp dụng.
- [ ] Đánh giá ROI/LTV dựa trên outcome kinh doanh, đơn vị margin và đầy đủ chi phí.
- [ ] Không nhân kết quả một cohort sang quần thể khác nếu thiếu kiểm tra khả năng ngoại suy.
- [ ] Có kế hoạch tiếp tục theo dõi retention dài hạn và giữ holdout hợp lý.
- [ ] Readout lưu rõ t0, cửa sổ, snapshot, metric version, nguồn, code, bất định và người phụ trách.

**Ghi nhớ:** Tái kích hoạt trả lời **“người dùng đã lapsed có quay lại làm hành động giá trị trong một cửa sổ sau t0 hay không?”**. Giữ chân bền vững trả lời **“họ có tiếp tục tạo giá trị ở những giai đoạn sau không?”**. Một chiến dịch có thể tăng người quay lại ngắn hạn mà chưa tạo booking, chưa cải thiện hành vi dài hạn và còn gây opt-out. **Hãy giữ cohort và mẫu số ITT, đo đồng thời outcome dài hơn và guardrail, tách quan sát khỏi counterfactual, kiểm tra nguồn dữ liệu và độ bất định trước khi ra quyết định.**
