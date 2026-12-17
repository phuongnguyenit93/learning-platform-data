# Phân biệt doanh thu được quy gán với doanh thu tăng thêm do chiến dịch

## 1. Vì sao một chiến dịch có ROAS quy gán rất cao vẫn có thể lỗ?

Một nhóm marketing báo: “Chiến dịch mang về **420 triệu VNĐ doanh thu**, chi phí **30 triệu VNĐ**, ROAS = **14 lần**. Nên tăng ngân sách ngay.” Dòng “420 triệu doanh thu” có thể chỉ có nghĩa **420 triệu được mô hình last-click gắn nhãn cho chiến dịch**, chứ chưa trả lời điều quan trọng hơn: **nếu không chạy chiến dịch, bao nhiêu giao dịch vẫn xảy ra?**

Giả sử một phép thử ngẫu nhiên hợp lệ trên hai nhóm người giống nhau cho thấy nhóm nhận chiến dịch có **600 triệu VNĐ doanh thu**, còn nhóm đối chứng không nhận chiến dịch mới có **525 triệu VNĐ**. Chênh lệch doanh thu ở cùng quy mô mỗi nhóm là **75 triệu VNĐ** — không phải 420 triệu VNĐ. Nếu chi phí biến đổi của đơn hàng chiếm 75% doanh thu tăng thêm, phần contribution tăng thêm chỉ là **18,75 triệu VNĐ**. Sau 30 triệu VNĐ chi phí chiến dịch, giá trị tăng thêm ròng trong phạm vi mô hình là **âm 11,25 triệu VNĐ**.

Đây là tình huống **giả định phục vụ đào tạo**, không phải dữ liệu thực tế. Nhưng sự khác biệt về phương pháp là nền tảng cho chương **Quy gán và đánh giá chiến dịch**: 

- **Attribution (quy gán)** trả lời: “Theo *quy tắc ghi công* đã chọn, kênh hoặc điểm chạm nào được ghi nhận bao nhiêu giao dịch/doanh thu?”
- **Incrementality (gia tăng nhân quả)** trả lời: “Nếu *không có chính sách chiến dịch mới*, kết quả kinh doanh sẽ khác bao nhiêu?”
- **Hiệu quả kinh tế** trả lời: “Doanh thu tăng thêm, sau margin, chi phí chiến dịch và các chi phí/rủi ro khác, có đủ giá trị để triển khai không?”

Trong **DATA_ANALYTICS**, nhiệm vụ là chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R khám phá, kiểm định giả thuyết, phân khúc/dự báo và đề xuất quyết định có căn cứ. Một dashboard ghi công chuyển đổi không thay thế một thiết kế đánh giá tác động.

**Ghi nhớ ngay từ đầu:** **Doanh thu được quy gán không đồng nghĩa doanh thu tăng thêm**. Có thể quy gán nhiều giao dịch tự nhiên cho một kênh, và cũng có thể có hiệu quả tăng thêm mà quy tắc last-click không ghi công cho kênh đó.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa rõ **attributed bookings/revenue**, **observed total revenue**, **incremental revenue**, **contribution** và **incremental ROI/ROAS**.
2. Diễn giải first-touch, last-touch, last non-direct, linear và các phương pháp multi-touch mà **không gán nhầm ý nghĩa nhân quả**.
3. Khóa **population, grain, campaign exposure, randomization, t0, outcome window và source of truth** trước phân tích.
4. Dùng nhóm holdout để tính chênh tỷ lệ chuyển đổi, doanh thu tăng thêm, incremental ROAS và lợi ích sau chi phí.
5. Trình bày **độ bất định** của ước lượng incremental effect và giới hạn của một ví dụ chỉ có tổng số.
6. Phát hiện **selection bias, post-treatment conditioning, cannibalization, halo, spillover, cross-channel overlap**.
7. Kiểm tra chất lượng dữ liệu UTM/click_id, identity, booking, refund, source completeness và denominator.
8. Hiểu giới hạn của before/after, matching, difference-in-differences, geo experiments và các phương án không randomize.
9. Dùng Python, SQL, R để tái lập phép tính trên dữ liệu giả định.
10. Viết báo cáo có **phát hiện, độ tin cậy, giá trị kinh tế, guardrails và quyết định hành động**.

## 3. Khóa từ vựng: những con số cùng mang tên “doanh thu chiến dịch”

| Tên chỉ số | Tử số/đối tượng đo | Có ý nghĩa nhân quả tự động? |
| --- | --- | --- |
| **Total observed revenue in treatment** | Tất cả doanh thu hợp lệ từ người được gán T trong cửa sổ | **Không**: gồm cả nhu cầu tự nhiên |
| **Attributed revenue** | Doanh thu giao dịch được mô hình attribution ghi công cho campaign | **Không**: phụ thuộc touchpoint/identity/window/rule |
| **Attributed ROAS** | Attributed revenue / spend cùng phạm vi | **Không**: ROAS ghi công, không phải hiệu quả tăng thêm |
| **Incremental revenue** | Khác biệt doanh thu T so với counterfactual không chạy chính sách, quy mô hóa đúng | **Có thể**, nếu thiết kế/giả định nhân quả hợp lệ |
| **Incremental ROAS (iROAS)** | Incremental revenue / incremental media spend | Phản ánh hiệu suất doanh thu *tăng thêm* theo định nghĩa spend |
| **Incremental contribution** | Incremental revenue sau phần chi phí biến đổi tương ứng | Cần margin/cost contract nhất quán |
| **Net incremental value** | Incremental contribution trừ campaign spend và chi phí tăng thêm khác trong scope | Không tự bằng lợi nhuận kế toán toàn công ty |
| **Incremental ROMI/ROI** | Net incremental value / spend hoặc investment base đã công bố | Phải nêu chính xác tử số/mẫu số, không dùng tên chung |
| **Assisted conversions** | Giao dịch từng có touchpoint campaign trong path | Không có bằng chứng counterfactual |

Nếu chỉ có một ô “revenue from campaign”, hãy yêu cầu **định nghĩa, đơn vị, thuật toán attribution và population**. Một chỉ số doanh thu gán nhãn không chứng minh khách hàng chỉ mua vì đã nhận quảng cáo.

## 4. Câu hỏi kinh doanh và estimand trước khi xem số

Ví dụ xuyên suốt chọn câu hỏi:

> “Nếu phân bổ người dùng đủ điều kiện cho chiến dịch gợi ý đặt thuê mới thay vì giữ chính sách nền, chiến dịch có làm tăng **số người có booking confirmed và doanh thu hợp lệ trong 14 ngày từ t0** đủ để bù chi phí không?”

Đại lượng đích (estimand) là **hiệu ứng intent-to-treat (ITT) trên người được randomize**:

\[
\tau_R =
\mathbb E[R_u(1)-R_u(0)\mid u\in\mathcal E],
\]

trong đó \(R_u(1)\) là doanh thu hợp lệ 14 ngày của người \(u\) nếu được **gán** chính sách chiến dịch mới, \(R_u(0)\) là doanh thu nếu được gán đối chứng, và \(\mathcal E\) là quần thể eligible **được xác định trước phân bổ**.

Không thể quan sát đồng thời cả \(R_u(1)\) và \(R_u(0)\) cho cùng một người: đó là **vấn đề counterfactual**. Randomization phù hợp giúp ước lượng hiệu ứng **trung bình theo nhóm**, không cho phép gắn chắc từng booking là “do chiến dịch”.

**Đừng thay estimand ITT bằng “doanh thu trên người đã click quảng cáo”**: click là hành vi xảy ra sau phân bổ, nên nhóm đã click có thể khác nhóm không click ngay cả khi không có quảng cáo.

## 5. Hợp đồng dữ liệu cho tình huống chính

| Thành phần | Định nghĩa giả định |
| --- | --- |
| **Quần thể** | 10.000 canonical users đủ điều kiện, chưa được tiếp xúc với chính sách mới trước t0 |
| **Phân bổ** | 5.000 users **T** được gán chiến dịch mới; 5.000 users **C** không được gán chiến dịch mới |
| **Baseline** | Cả hai nhánh tiếp tục các điều kiện sản phẩm và marketing nền giống nhau |
| **Đơn vị randomization** | Canonical user; assignment bền vững xuyên thiết bị |
| **t0** | **01/10/2026 00:00 Asia/Ho_Chi_Minh** |
| **Cửa sổ outcome** | Từ t0 tới **trước t0+14 ngày** (01–14/10/2026 theo quy ước mốc) |
| **Snapshot** | **01/11/2026**, giả định đủ maturity, refunds/điều chỉnh theo contract và source COMPLETE |
| **Booking hợp lệ** | Booking ở trạng thái CONFIRMED trong domain, loại duplicate/reversed theo chính sách đã chốt |
| **Grain kinh tế** | Một người có tối đa **một booking confirmed** trong bộ giả định; mỗi booking có doanh thu hợp lệ **1.000.000 VNĐ** |
| **Giá trị đang đo** | Doanh thu hợp lệ trong 14 ngày, **chưa** trừ chi phí biến đổi |
| **Attributed booking** | Booking được last non-direct touch trong cửa sổ attribution gán nhãn cho **chiến dịch mới** |
| **Spend** | **30.000.000 VNĐ** tổng chi phí chiến dịch mới cho 5.000 người T |
| **Contribution margin giả định** | **25% doanh thu hợp lệ tăng thêm**, sau các chi phí biến đổi thuộc contract, trước campaign spend |
| **Dữ liệu** | Dữ liệu tổng hợp minh họa, **không phải kết quả A/B thực tế** |

Tình huống được cố ý giản lược: một booking/user và giá trị mỗi booking cố định giúp chuyển đổi từ **user conversion** sang **revenue** trực tiếp. Ở sản phẩm thật có nhiều booking mỗi người, AOV biến động, refund và margin khác nhau; khi đó phải phân tích **user-level revenue**, không chỉ tỷ lệ có một booking rồi nhân AOV tùy tiện.

**Chi phí 30 triệu chỉ áp cho T**, còn C không nhận chiến dịch mới. Nếu C có chi phí holdout/alternative policy riêng, incremental spend phải lấy chênh chi phí T−C với cùng phạm vi, không mặc định bằng tổng spend của T.

## 6. Bảng kết quả nền: ba con số phải được giữ riêng

| Chỉ số trong 14 ngày | **T: chiến dịch mới** | **C: đối chứng** |
| --- | ---: | ---: |
| **Người được gán** | **5.000** | **5.000** |
| **Users có ≥1 booking confirmed** | **600** | **525** |
| **Tổng doanh thu từ tất cả booking hợp lệ** | **600.000.000 VNĐ** | **525.000.000 VNĐ** |
| **Trong T: doanh thu gán last non-direct cho chiến dịch mới** | **420.000.000 VNĐ** | Không áp dụng |
| **Trong T: doanh thu không gán cho chiến dịch mới** | **180.000.000 VNĐ** | Không áp dụng |
| **Spend của chính sách mới** | **30.000.000 VNĐ** | **0 VNĐ** |

Vì có đúng một booking triệu đồng/người, **420 triệu được ghi công** tương ứng **420 confirmed bookings/users của T**. **180 triệu còn lại** đến từ booking hợp lệ của T nhưng last non-direct credit thuộc nơi khác hoặc không có campaign touch hợp lệ.

**Không được dùng 420 + 525 để ra tổng doanh thu incremental.** Doanh thu attribution của T là **một phần trong 600 triệu T**, còn toàn bộ 525 triệu C là cơ sở so sánh counterfactual về kết quả, không phải một kênh phân bổ ngân sách.

## 7. Cơ chế quy gán: mô hình “cho ai công” một chuyển đổi

Một hành trình đơn giản của khách giả định:

~~~mermaid
flowchart LR
    A["Paid social: thấy quảng cáo"] --> B["Email campaign: click"]
    B --> C["Direct: truy cập lại"]
    C --> D["Domain: booking confirmed 1 triệu VNĐ"]
    D --> E["Attribution: phân bổ credit theo rule"]
    D --> F["Incrementality: cần kết quả nếu KHÔNG có campaign"]
~~~

Các mô hình quy gán thường gặp:

| Mô hình attribution | Cách ghi công cho booking 1 triệu ví dụ | Giới hạn |
| --- | --- | --- |
| **First-touch** | Toàn bộ 1 triệu vào touchpoint đầu đủ điều kiện | Có thể bỏ qua tác động các bước sau |
| **Last-touch** | Toàn bộ 1 triệu vào touchpoint cuối, có thể là direct | Dễ phụ thuộc hành vi truy cập sát booking |
| **Last non-direct** | Bỏ qua direct cuối, có thể ghi 1 triệu vào email | Tùy rule loại direct, định danh và lookback |
| **Linear multi-touch** | Chia 1 triệu cho các touchpoint đủ điều kiện | Chia credit theo số touch, không theo causal effect |
| **Time-decay** | Cho các touchpoint gần conversion trọng số cao hơn | Trọng số là quy ước hoặc model, không chứng minh nhân quả |
| **Position-based** | Tăng trọng số cho touch đầu và cuối | Phản ánh lựa chọn nghiệp vụ |
| **Data-driven attribution** | Phân bổ credit theo thuật toán từ paths | Mô hình thống kê vẫn có thể bị confounding/selection |

Nếu touchpoints eligible là Paid social, Email và Direct, **linear** có thể chia đều 1/3 cho ba touch; nếu **chỉ** Paid social và Email eligible theo rule loại direct, linear có thể chia 1/2–1/2. Không có một tỷ lệ “đúng bản chất” nếu chưa nêu rule.

**Attribution là một hệ thống kế toán ghi công theo dữ liệu có thể quan sát.** Không thể nhìn một path và biết khách có mua nếu không nhận email. Một khách vốn đã muốn đặt vẫn có thể click email rồi mua.

## 8. Attribution window, channel identity và quyền ghi công

Một báo cáo attribution phải lưu:

1. **Conversion event:** booking confirmed hay booking_created? Doanh thu hay số đơn?
2. **Attribution window:** 1, 7 hay 30 ngày từ touch đến conversion, tính theo timestamp/timezone nào?
3. **Touch eligibility:** impression, click, email-open, push-delivered, direct có được coi là touch không?
4. **Channel taxonomy:** Paid social, paid search, email, affiliates, organic, direct… có mapping version rõ?
5. **Identity:** click_id, UTM, session, user ID, logged-in cross-device, anonymous mapping và privacy limits.
6. **Priority/order:** last click, last non-direct, first touch, nhiều touch cùng giờ xử lý thế nào?
7. **Revenue definition:** confirmed hợp lệ, refunds, discounts, tax, FX, fees và booking cancellations.
8. **Credit conservation:** single-touch thường cộng credit từng booking tối đa 1; multi-touch phải quy định tổng trọng số trên một booking.
9. **As-of/replay:** UTM hoặc event tới muộn, mapping thay đổi, conversion bị reverse có được restate không?

Một chiến dịch có thể tăng “attributed revenue” chỉ vì **attribution window kéo từ 7 lên 30 ngày** hoặc click tracking hoạt động tốt hơn. Điều đó không chứng minh doanh thu thật tăng.

Nếu người dùng không consent tracking hoặc cross-device mapping thất bại, **missing touch không tương đương “organic conversion”**. Cần có trạng thái unattributed/unknown và đánh giá source completeness.

## 9. Tính attributed ROAS trong bộ ví dụ

Giả định **last non-direct attribution** gắn 420 triệu VNĐ của T cho chiến dịch:

\[
\mathrm{AttributedROAS}
=\frac{\mathrm{AttributedRevenue}}{\mathrm{CampaignSpend}}
=\frac{420.000.000}{30.000.000}
=\boxed{14}.
\]

Đơn vị **14 đồng doanh thu được ghi công/1 đồng chi phí**, hoặc **14×**, không phải lợi nhuận 14 lần. Attribution credit bằng:

\[
\frac{420}{600}=\boxed{70\%}
\]

doanh thu T; **30% còn lại** không gán cho chiến dịch mới.

Số **70%** trả lời “bao nhiêu doanh thu trong nhánh T mang nhãn theo rule?” chứ không trả lời “70% bookings do chiến dịch gây ra”. Một chính sách mới có thể tác động đến các booking được hệ thống quy gán cho organic, email khác hoặc direct; ngược lại, nhiều booking quy gán cho campaign có thể tự xảy ra nếu không chạy.

## 10. Tính incremental effect từ nhóm đối chứng

Nếu randomization đúng và không có vấn đề nghiêm trọng về interference, missingness, contamination, hai nhóm có khả năng so sánh theo thiết kế. Primary ITT conversion:

\[
\widehat p_T=\frac{600}{5.000}=\boxed{12\%},
\qquad
\widehat p_C=\frac{525}{5.000}=\boxed{10{,}5\%}.
\]

**Risk difference (RD):**

\[
\widehat{RD}=0{,}12-0{,}105
=\boxed{+0{,}015=+1{,}5\ \text{điểm phần trăm}}.
\]

**Relative lift về xác suất có booking:**

\[
\frac{0{,}12}{0{,}105}-1
=\boxed{14{,}2857\%\ \text{tương đối}}.
\]

Không gọi +1,5 điểm phần trăm là “tăng 1,5% tương đối”; không đồng nhất uplift conversion với uplift revenue khi AOV/margin có thể khác.

Với nT=nC=5.000 và mỗi booking bằng 1 triệu VNĐ:

\[
\widehat{\Delta\mathrm{Bookings}}
=5.000(0{,}12-0{,}105)
=\boxed{75\ \text{booking users thêm theo kỳ vọng}}.
\]

\[
\boxed{
\widehat{\Delta R}=75\times1.000.000
=75.000.000\ \mathrm{VNĐ}.
}
\]

Hoặc theo doanh thu **trên mỗi assigned user**:

\[
\bar R_T=600.000.000/5.000=120.000,
\quad
\bar R_C=525.000.000/5.000=105.000,
\]

\[
\widehat\tau_R=\bar R_T-\bar R_C
=15.000\ \mathrm{VNĐ/assigned\ user}.
\]

Nhân chênh bình quân với **5.000 người T** cho **75 triệu VNĐ doanh thu incremental kỳ vọng** trên quy mô T. Chỉ đơn giản lấy tổng T−C vì **hai nhóm có cùng cỡ**; với quy mô khác nhau cần chuẩn hóa theo per-user hoặc dùng estimator có thiết kế thích hợp.

## 11. Vì sao attributed 420 triệu và incremental 75 triệu không mâu thuẫn?

Ba lượng được vẽ riêng:

~~~mermaid
flowchart TD
    T["T: Tổng doanh thu confirmed 600 triệu"] --> A["Last-non-direct credit cho campaign: 420 triệu"]
    T --> N["Không credit cho campaign mới: 180 triệu"]
    C["C: Tổng doanh thu confirmed 525 triệu"] --> I["Counterfactual benchmark: 525 triệu ở cùng quy mô"]
    T --> I
    I --> D["Incremental revenue ước lượng: 75 triệu"]
~~~

- **600 triệu**: mọi doanh thu hợp lệ xảy ra trong T.
- **420 triệu**: phần của 600 triệu được *quy tắc attribution* ghi công cho campaign.
- **525 triệu**: doanh thu xảy ra trong control cùng điều kiện nền, là cơ sở ước lượng kết quả nếu không có campaign mới.
- **75 triệu**: **chênh kết quả T−C** sau chuẩn hóa cỡ nhóm, có thể phản ánh tác động ITT nếu thiết kế hợp lệ.

Không thể chỉ từ bảng gộp xác định **trong 420 triệu attributed có bao nhiêu đồng thực sự incremental**, vì counterfactual của từng booking không quan sát được. Đừng viết “420 triệu tự nhiên và 75 triệu tăng thêm nằm trong các tập booking loại trừ nhau”: attribution và nhân quả là **hai cách đo khác nhau**, không phải hai phần cộng đủ của một tập.

## 12. Cách đo giá trị kinh tế đúng: incremental margin, spend và net

Tình huống giả định contribution margin trước spend là **25% của doanh thu incremental**:

\[
\mathrm{IncrementalContribution}
=75.000.000\times25\%
=\boxed{18.750.000\ \mathrm{VNĐ}}.
\]

Sau chi phí campaign mới **30 triệu VNĐ**:

\[
\boxed{
\mathrm{NetIncrementalValue}
=18.750.000-30.000.000
=-11.250.000\ \mathrm{VNĐ}.
}
\]

Các chỉ số cần phân biệt:

| Chỉ số | Công thức trong ví dụ | Kết quả |
| --- | --- | ---: |
| **Attributed ROAS** | 420m / 30m | **14×** |
| **Incremental revenue ROAS (iROAS)** | 75m / 30m | **2,5×** |
| **Incremental contribution/spend** | 18,75m / 30m | **0,625×** |
| **Net incremental ROMI theo spend** | (18,75m−30m) / 30m | **−37,5%** |
| **Net incremental value** | 18,75m−30m | **−11,25 triệu VNĐ** |

**ROAS ≠ ROI.** Revenue ROAS không trừ cost of service, campaign production, fee, refund hoặc cơ hội sử dụng ngân sách; muốn quyết định về **net profit**, cần contract chi phí toàn diện hơn.

Trong ví dụ, attributed ROAS **14×** rất cao nhưng **net variable contribution after campaign spend âm**. Không có gì sai về số học: cả hai con số đo **những đối tượng khác nhau**.

## 13. Điểm hòa vốn và giá trị tăng thêm tối thiểu

Với spend 30m và margin 25%, doanh thu incremental cần ít nhất:

\[
\boxed{
\Delta R_{\mathrm{break-even}}
=\frac{30.000.000}{0{,}25}
=120.000.000\ \mathrm{VNĐ}.
}
\]

Với booking 1 triệu VNĐ cố định:

\[
\mathrm{IncrementalBookings}_{BE}=120.
\]

Tương đương mức chênh conversion trên 5.000 người T:

\[
\frac{120}{5.000}
=\boxed{+2{,}4\ \text{điểm phần trăm}}.
\]

Chênh ước lượng hiện tại chỉ **+1,5 đpt/75 booking**, thấp hơn ngưỡng 120 booking cần hòa vốn **45 booking**. Điều đó gợi ý kịch bản cơ sở **chưa hợp lý kinh tế**, nhưng quyết định thực tế còn phải tính độ bất định của effect và margin, hiệu ứng dài hạn, chi phí khác cùng các guardrails.

Không gọi +2,4 đpt là “MDE của experiment” — đó là **break-even effect theo mô hình kinh tế**, khác với **minimum detectable effect** phụ thuộc cỡ mẫu, variance, alpha và power.

## 14. Độ bất định của ước lượng conversion increment

Trong **tình huống được đơn giản hóa** một user tối đa một booking, booking value cố định, mỗi arm có 5.000 user độc lập do randomize ở cấp user, chênh conversion là chênh mean nhị phân.

Sai số chuẩn không gộp xấp xỉ:

\[
SE(\widehat{RD})
=\sqrt{
\frac{\widehat p_T(1-\widehat p_T)}{n_T}
+\frac{\widehat p_C(1-\widehat p_C)}{n_C}
}.
\]

Thay số:

\[
SE=
\sqrt{
\frac{0{,}12(0{,}88)}{5.000}
+\frac{0{,}105(0{,}895)}{5.000}}
\approx\boxed{0{,}006318}.
\]

Khoảng tin cậy normal/Wald **95% xấp xỉ**:

\[
\widehat{RD}\pm1{,}96SE
=0{,}015\pm1{,}96(0{,}006318)
\approx\boxed{[0{,}002617;\ 0{,}027383]}.
\]

Trên thang điểm phần trăm là **+0,262 đến +2,738 đpt**. Điều này chỉ là khoảng xấp xỉ minh họa dưới thiết kế/sampling assumptions đã nêu; không phải bảo đảm độ đúng của source revenue, margin hay tính ngoại suy. Nếu có cluster randomization hoặc người dùng tương tác lẫn nhau, SE phải theo đúng đơn vị thiết kế.

**Không sử dụng CI nhị phân này nếu doanh thu có nhiều booking hoặc AOV biến đổi.** Khi đó dùng phân phối **user-level revenue**, kể cả zeros, trong phép tính SE/CI, hoặc randomization inference/cluster bootstrap phù hợp.

## 15. Chuyển CI conversion thành khoảng hiệu ứng revenue có điều kiện

Vì ví dụ có một booking 1 triệu VNĐ trên người converted và nT=5.000, ta quy đổi **cùng scale**:

\[
5.000\times1.000.000\times
[0{,}002617;\ 0{,}027383]
\approx
\boxed{[13{,}09;\ 136{,}91]\ \text{triệu VNĐ}}.
\]

Đây là **CI xấp xỉ có điều kiện** của incremental revenue trên quy mô nT, trong mô hình **giá trị mỗi booking cố định và booking binary**. Nó **không** bao gồm uncertainty của margin, cost, refund policy, sample missing hoặc việc triển khai tại thị trường mới.

Kịch bản net value cùng margin 25% và spend 30m **được coi biết chắc**:

\[
[13{,}09;\ 136{,}91]\times25\%-30
\approx
\boxed{[-26{,}73;\ +4{,}23]\ \text{triệu VNĐ}}.
\]

Khoảng **bao gồm cả âm và dương**. Do đó không thể dựa trên một điểm -11,25m để tuyên bố bất cứ phiên bản chính sách nào cũng chắc chắn lỗ, hoặc dựa trên attributed ROAS 14× để tuyên bố chắc chắn có lãi.

**Phạm vi suy luận**: Đây là một phép chuyển đổi tuyến tính của interval hiệu ứng nhị phân với cost/margin cố định. Không phải một khoảng dự báo đã hiệu chỉnh cho “lợi nhuận kỳ tới” khi target population, budget, seasonality và saturation thay đổi.

## 16. Quan sát/chạm quảng cáo chưa chắc là tác động quảng cáo

Người dùng có ý định thuê cao thường:

- Tự tìm kiếm trên Google, xem nhiều listing và cuối cùng thấy remarketing.
- Có thể click email thông báo dù họ đã định đặt thuê.
- Dễ được hệ thống quảng cáo nhắm trúng vì lịch sử hoạt động/giỏ hàng.
- Có xác suất mua tự nhiên cao hơn người không được nhắm quảng cáo.

Đó là **selection by intent/confounding**. Nếu chỉ so “người nhìn thấy/click campaign” với “người không nhìn thấy”, cả hai nhóm có thể khác trước khi quảng cáo xuất hiện.

~~~mermaid
flowchart LR
    I["Ý định mua trước chiến dịch"] --> E["Có khả năng được nhắm/click quảng cáo"]
    I --> Y["Booking confirmed"]
    E --> Y
~~~

Mũi tên **E→Y** là hiệu ứng muốn đo, nhưng đường **E←I→Y** tạo liên hệ ngay cả nếu hiệu ứng E→Y bằng 0. Attribution có thể gán 1 triệu cho quảng cáo nếu click cuối, nhưng không loại bỏ được đường confounding này.

**Không suy causal uplift từ việc một booking có UTM/click_id.** Cần nhóm phản thực hoặc một thiết kế quan sát có giả định được đánh giá nghiêm túc.

## 17. Nền tảng thực nghiệm: gán trước khi exposure

Một thí nghiệm user-level nên thực hiện theo trình tự:

1. **Chốt đủ điều kiện trước t0:** canonical ID, geo, app version, consent, campaign eligibility, prior activity/recency và khả năng đo outcome.
2. **Đăng ký trước estimand:** effect của chính sách gán T so với chính sách nền C trên người được randomize, cùng 14-day window.
3. **Randomize T/C** theo một khóa ổn định, không phụ thuộc vào việc user có mở app, nhận tin hoặc click sau t0.
4. **Ghi assignment log authoritative**: experiment ID, arm, timestamp, assignment unit, salt/version và eligibility snapshot.
5. **Thực hiện treatment:** gửi thông điệp/hiển thị campaign theo policy; log delivered/impressions/click như **diagnostic**.
6. **Theo dõi mọi assigned user**, kể cả người chưa mở app, không có event, không nhận tin.
7. **Đo confirmed booking và revenue từ domain**, không lấy công cụ attribution làm source chính cho ITT.
8. **Chờ maturity và source completeness**, rồi phân tích conversion, user-level revenue, cost và guardrails.
9. **Kiểm tra SRM**, cân bằng biến pre-treatment, contamination, cross-device identity, missingness theo arm.
10. **Báo điểm, interval, cơ chế và giới hạn**; không chọn lại metric hoặc phân khúc sau khi thấy kết quả.

**Randomization unit phải tương thích với treatment mechanism.** Nếu người dùng chia sẻ hộ gia đình/mã ưu đãi, hay nhiều người cùng tranh một lượng hàng tồn kho, treatment của một người có thể làm đổi outcome người khác. Khi có interference, có thể cần randomize theo thị trường/hộ gia đình hoặc thiết kế cụm, chứ không mặc định user-level independence.

## 18. Vì sao ITT không lọc chỉ người nhận/click quảng cáo?

Giả sử trong 5.000 người T, chỉ 4.200 người **được gửi thành công** và 1.800 người **click**. Ta **không** được:

- Lấy toàn bộ 600 booking của T chia cho **4.200 delivered**, vì chưa biết 600 booking nằm ở những người nào.
- So doanh thu người đã click (post-treatment) với toàn bộ C rồi gọi chênh là campaign lift.
- Loại những user offline/không có quảng cáo nếu họ đã được randomize vào T, trừ khi thiết kế/estimand được xác định từ trước và phân tích thích hợp.
- Gọi effect trong “người tiếp xúc thật” là ITT.

Delivered, impression và click có thể chịu ảnh hưởng của kết nối, thiết bị, thời gian online, ý định mua và **chính treatment**. Lọc theo chúng phá vỡ sự so sánh do randomization, tạo **post-treatment selection bias**.

Nếu muốn ước lượng hiệu ứng *của exposure thực sự* (CACE/LATE hoặc treatment-on-treated), cần thiết kế và giả định bổ sung như assignment là công cụ thích hợp, exclusion restriction, monotonicity, no interference và dữ liệu exposure hợp lệ. Đừng lấy \(\mathrm{ITT}/\mathrm{delivery\ rate}\) theo bản năng rồi coi là causal effect.

## 19. Attribution nhìn đường đi; incrementality nhìn thế giới không có campaign

Hai hình thức chứng cứ có giá trị khác nhau:

| Loại phân tích | Quan sát cần có | Kết luận có thể rút ra | Kết luận không thể tự rút ra |
| --- | --- | --- | --- |
| **Last-click attribution** | Clickpath, identity, conversion, rule/window | Booking nào được rule gắn cho touch nào | Nếu không có touch, booking có xảy ra không |
| **Multi-touch allocation** | Nhiều touchpoint, weights, timestamp | Credit phân bổ giữa các touch theo model | Mỗi credit fraction là causal share |
| **Randomized holdout** | Random assignment, outcomes đầy đủ ở T/C | ITT effect trung bình trong tested population | Chính xác cá nhân nào “chỉ mua vì quảng cáo” |
| **Geo holdout** | Markets ngẫu nhiên/ghép và outcomes vùng | Lift theo geo dưới thiết kế phù hợp | User-level effect hoặc ngoại suy mọi market tự động |
| **Observational model** | Covariates trước treatment, outcomes và assumptions | Association/conditional causal estimate nếu assumptions đủ | Hiệu ứng chắc chắn khi có unmeasured confounding |
| **MMM** | Time-series aggregate spend, response và controls | Phân rã đóng góp chi tiêu ở mức tổng trong model | Hoàn toàn miễn nhiễm với confounding và model identification |

Attribution vẫn hữu ích cho **vận hành kênh, kiểm tra hành trình, nhận diện touchpoint, tối ưu nội dung, phân tích độ phủ và báo cáo ghi công**. Vấn đề không nằm ở việc dùng attribution, mà ở việc **dùng attribution để trả lời nhầm một câu hỏi nhân quả**.

## 20. Đánh giá chiến dịch có thể cần cả ngắn hạn và dài hạn

14 ngày là cửa sổ primary của ví dụ. Tuy nhiên:

- **Pull-forward:** quảng cáo khiến khách đặt sớm hơn, nhưng sau 60 ngày tổng booking không khác.
- **Cannibalization:** chương trình giảm giá khiến khách vốn định mua giá đầy đủ dùng ưu đãi.
- **Cross-channel substitution:** paid channel được credit nhiều hơn nhưng doanh thu organic giảm.
- **Halo/spillover:** người thấy quảng cáo sau này vào direct và mua mà không còn click tracking.
- **Repeat/referral:** chiến dịch có thể tạo booking lần sau hoặc giới thiệu người khác ngoài window 14 ngày.
- **Ad fatigue/opt-out:** tăng booking trước mắt nhưng giảm tương tác hoặc quyền tiếp cận về sau.

Nên đăng ký trước primary 14d, secondary 28/60/90d khi có đủ follow-up và guardrails hủy/hoàn, margin, complaint, frequency cap. **Không tự cộng 90-day value giả định vào 14-day ITT rồi gọi đó là effect đo được.**

Một chiến dịch có thể **incremental trong 14 ngày** nhưng không incremental **lifetime**; kết luận luôn cần gắn với horizon.

## 21. Cửa sổ attribution không phải cửa sổ đánh giá causal

Phân biệt:

- **Attribution lookback 7 ngày:** conversion được gắn credit cho click đủ điều kiện gần nhất **trong 7 ngày trước booking**.
- **Experiment outcome 14 ngày:** mọi booking confirmed của assigned users xảy ra **từ t0 tới trước t0+14 ngày**, không cần có click hay touch.
- **Enrollment/assignment window:** thời điểm user được randomize, phải biết đủ follow-up.
- **Financial adjustment window:** refund/chargeback có thể ghi nhận muộn; cần policy as-of và restatement.

Một booking vào ngày D13 có thể được last-touch credit từ click ngày D8, hoặc không có touch; **cả hai vẫn là outcome ITT**. Một booking ngày D20 có click trong 7 ngày trước đó nhưng **không** thuộc primary experiment 14d.

Nếu ai đó tăng attribution lookback lên 30 ngày, attributed revenue có thể tăng dù confirmed bookings thực không đổi. Ngược lại, kéo experiment follow-up từ 14 lên 30 ngày **đổi câu hỏi kinh doanh** và cần maturity tương ứng.

## 22. Heterogeneity: hai phân khúc có thể khác nhau

Chia **chính 10.000 người** giả định thành hai nhóm **App/Web được xác định trước treatment**, không chồng lấn:

| Segment trước t0 | T assigned | T confirmed | T rate | C assigned | C confirmed | C rate | Incremental bookings dự kiến ở quy mô T |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **App** | **3.000** | **360** | **12%** | **3.000** | **330** | **11%** | **30** |
| **Web** | **2.000** | **240** | **12%** | **2.000** | **195** | **9,75%** | **45** |
| **Tổng** | **5.000** | **600** | **12%** | **5.000** | **525** | **10,5%** | **75** |

Theo từng segment:

\[
RD_{\mathrm{App}}=12\%-11\%=+1\ \mathrm{đpt},
\]

\[
RD_{\mathrm{Web}}=12\%-9{,}75\%=+2{,}25\ \mathrm{đpt}.
\]

Do hai segment có cùng tỷ trọng ở T và C, hiệu ứng tổng về số bookings thêm ở quy mô T là:

\[
3.000(0{,}01)+2.000(0{,}0225)=30+45=\boxed{75}.
\]

**Không kết luận Web thật sự hưởng lợi hơn App chỉ vì 2,25 > 1 đpt.** Phải có interval và kiểm định tương tác theo thiết kế (nhất là nếu phân tích nhiều subgroups). Bảng này cố ý đặt số cho dễ đối soát, không có thông tin đủ để chứng minh heterogeneous treatment effect.

Nếu một segment được tạo bằng **click quảng cáo sau t0**, không nên xem đó là pre-treatment subgroup để so causal effects theo randomization.

## 23. Khi không randomize: before/after dễ nhầm mùa vụ thành uplift

Giả sử doanh thu **trước chiến dịch** là 500 triệu và **sau chiến dịch** là 600 triệu. Chênh +100 triệu chưa chứng minh chiến dịch tạo +100 triệu:

- Có thể nhu cầu thuê tăng do mùa vụ.
- Giá, hàng tồn kho hoặc luồng checkout thay đổi cùng thời điểm.
- Customer mix chuyển từ organic sang trả phí.
- Booking được xác nhận muộn và dồn vào giai đoạn sau.
- Doanh thu tăng do cả marketing nền, giảm đối thủ, khuyến mãi hoặc sự kiện ngoài sản phẩm.

**Before/after trên một nhóm là mô tả thay đổi theo thời gian**, không phải đo counterfactual. So cùng thời điểm với holdout thích hợp thường tốt hơn nếu thiết kế được.

Nếu không thể randomize, cần **đặt giả định rõ** cho phương pháp quan sát và sensitivity; không đổi tên “before/after uplift” thành incremental revenue chỉ vì có công thức.

## 24. Difference-in-differences (DiD) — ví dụ độc lập

Một tình huống **khác** (đơn vị triệu VNĐ, không cộng với bộ 10.000 user) có thị trường A được chạy campaign và thị trường B chưa chạy:

| Thị trường | Trước campaign | Sau campaign | Thay đổi |
| --- | ---: | ---: | ---: |
| **A, được can thiệp** | **100** | **140** | **+40** |
| **B, đối chiếu** | **80** | **110** | **+30** |

Ước lượng DiD:

\[
\widehat{\tau}_{DiD}
=(140-100)-(110-80)
=\boxed{10\ \text{triệu VNĐ}}.
\]

Điều này chỉ có thể diễn giải causal dưới các giả định phù hợp, quan trọng gồm **parallel trends trong absence of treatment**, không có spillovers, không có anticipatory behavior, đo lường ổn định và không có shock khác biệt trùng thời điểm. **Một mốc pre đơn lẻ không chứng minh parallel trends**; cần nhiều kỳ trước can thiệp, kiểm tra pre-trends, placebo/falsification, market composition và uncertainty phù hợp với cấp xử lý.

Tình huống DiD này chỉ minh họa **nguyên tắc trừ thay đổi nền**, không chứng minh campaign A thực sự tạo 10 triệu.

## 25. Geo experiment và giới hạn khi không thể randomize theo user

Khi chiến dịch chạy trên TV, outdoor, geo-targeted ads hoặc thuật toán nền tảng không cho gán từng user, có thể cân nhắc:

- **Geo randomized holdouts:** phân thị trường tương đương, ngẫu nhiên T/C, chuẩn hóa scale, dùng nhiều cụm và inference theo geo/cluster.
- **Matched markets/synthetic control:** chọn geo đối chiếu bằng dữ liệu lịch sử; cần kiểm tra fit, placebo, pre-trends và shock khác biệt.
- **Time-based switches:** luân phiên T/C theo thời gian nếu có thể tránh carryover, seasonality, learning và interference.
- **Media mix modeling (MMM):** model time series spend và outcomes với controls, adstock/saturation, priors/regularization; cần đánh giá identifiability và confounding.

Không thể lấy n=100.000 users rồi tính SE như 100.000 quan sát độc lập nếu **chỉ có vài thị trường được gán**. Đơn vị ngẫu nhiên thực là geo, và hiệu quả của mô hình phụ thuộc số cụm, tính cân bằng, stability và spillover giữa thị trường.

Khi nguồn đủ kém, có thể chỉ đưa ra **dải sensitivity và khuyến nghị thử nghiệm trong tương lai**, không hứa đo được causal effect chính xác bằng một phép hồi quy.

## 26. Khác biệt giữa “last click”, “lift test” và “marketing mix model”

| Công cụ/phương pháp | Mức dữ liệu chính | Đầu ra hữu ích | Cảnh báo |
| --- | --- | --- | --- |
| **Last-click/reporting attribution** | User journey và touchpoint | Credit theo kênh và rule | Không tự có counterfactual |
| **Lift experiment** | Random assignment và outcomes | ITT incremental conversion/revenue | Cần đủ mẫu, maturity, kiểm tra contamination |
| **Geo-lift** | Nhiều thị trường, thời gian | Incremental theo thị trường có điều kiện | Inference theo cụm và geo comparability |
| **MMM** | Chi tiêu, marketing hoạt động, doanh thu theo thời gian/geo | Mô hình phản ứng ngân sách tổng hợp | Nhiều assumptions, observational identification |
| **Multi-touch attribution** | Cross-channel touchpaths | Phân bổ credit trên một booking | Tracking gaps và mô hình credit ≠ causal |

Có thể dùng **experiment để hiệu chỉnh MMM hoặc kiểm tra phán đoán attribution**. Nhưng không ép ba kết quả bằng nhau vì khác population, horizon, chi phí, channel scope, saturation và definition của outcome.

## 27. Làm thế nào để tránh đếm hai lần khi một booking chạm nhiều kênh?

Giả sử một booking 1 triệu đồng có cả paid search và email touches:

- Nếu mỗi kênh báo “assisted revenue = 1 triệu” và cộng hai báo cáo, ta sẽ thấy **2 triệu assisted revenue** từ **một booking thật**.
- Với last-touch exclusive, chỉ một kênh được 1 triệu; cần quyết định **direct/unknown** và attribution eligibility.
- Với multi-touch weights, tổng credit **trên một booking** phải được chuẩn hóa về 1 **nếu** mục tiêu kế toán là phân bổ hết doanh thu 1 triệu giữa các kênh.
- Nếu campaign IDs tồn tại trong nhiều tên kênh/UTM, cần versioned channel taxonomy và chính sách dedup.

Tuy nhiên, **tổng credit = doanh thu tổng** chỉ là bất biến kế toán của mô hình allocation. Nó **không** nói “tổng tác động causal của các kênh bằng doanh thu tổng” hay “mọi booking có marketing touch đều incremental”.

Ở multi-channel testing, tác động có thể **tương tác**: chạy Paid và Email cùng nhau không nhất thiết bằng tổng tác động của từng kênh khi chạy riêng. Không cộng iROAS/causal lift từ những thí nghiệm chồng lấn mà không đánh giá interaction và population.

## 28. Quality gates: chuỗi dữ liệu từ click tới booking và revenue

| Nguồn | Grain/source of truth | Kiểm tra tối thiểu |
| --- | --- | --- |
| **Experiment assignment** | experiment_id + canonical_user_id | Unique arm/user, timestamp t0, eligibility, randomization unit, SRM |
| **Campaign delivery** | message/ad delivery ID | Sent/delivered/served, frequency cap, retry, consent |
| **Touchpoints** | click_id/event_id + occurred_at | UTM, source/medium/campaign map, bot, referrer, attribution window |
| **Identity** | canonical user map as-of | Guest/logged-in, cross-device, no join fanout, privacy |
| **Booking fact** | booking_id + state transition | CONFIRMED thật, cancellation/chargeback, refund/restatement |
| **Revenue ledger** | booking_id + ledger entry/amount | Currency, net/gross, signed adjustments, cutoffs |
| **Campaign spend** | spend fact + period/channel/campaign | Same population/time, cash vs accrual, creative/discount cost |
| **Source completeness** | cohort/window/source watermark | Late events, missing SDK, missing platform, matured follow-up |
| **Guardrails** | user/domain events | Opt-out, complaint, refund, abuse, negative experience |

Một chiến dịch có thể trông **attributed revenue tăng** vì SDK bắt đầu gửi click_id đầy đủ hơn. **Confirmed booking từ domain có thể không thay đổi**. Cần phân biệt lỗi measurement với hiệu ứng business.

Booking PENDING hoặc UI success **không** được tự tính thành confirmed. Nếu refund ghi nhận sau ngày kết thúc, cần policy as-of để không thay đổi hiệu ứng/ROAS mỗi lần refresh mà không có giải thích.

## 29. Giữ nguyên người được phân bổ và đánh dấu missingness

Các trạng thái cần phân biệt:

| Trạng thái | Ý nghĩa | Cách báo |
| --- | --- | --- |
| **Assigned, matured, COMPLETE** | Người đã đủ 14d và source domain đủ | Tính outcome T/C |
| **Assigned, not matured** | Chưa đủ 14d | Không gọi là 0 confirmed |
| **Assigned, source INCOMPLETE** | Đã qua 14d nhưng payment/revenue nguồn thiếu | Không tự điền 0; điều tra và sensitivity |
| **Assignment conflict** | Một user nhận nhiều arm | BLOCK QA, sửa assignment |
| **Attribution identity missing** | Booking có thể có nhưng không gắn click | Giữ booking trong ITT; ghi attribution UNKNOWN |
| **Cross-exposed control** | Control nhận campaign mới | Báo contamination, có thể giảm ITT contrast |

**Outcome missing khác conversion=0.** Nếu marketing treatment làm người dùng cài app mới hoặc thay device, độ đầy đủ tracking có thể khác giữa T/C, gây bias. Một phép phân tích complete-case sau randomization không tự còn là ITT nếu missing phụ thuộc treatment.

T0 và cửa sổ outcome phải chốt trên **tất cả assigned users**; không “chọn cohort người có một lần visit sau campaign” làm mẫu số vì visit có thể là hậu quả của treatment.

## 30. Chi phí và margin thường gây khác biệt lớn hơn một vài điểm của ROAS

Trong mô hình ví dụ:

\[
\mathrm{NetIncremental}
=\Delta R\times\mathrm{ContributionMargin}-\mathrm{CampaignSpend}.
\]

Giữ \(\Delta R=75\) triệu VNĐ, spend=30 triệu:

| Contribution margin giả định | Contribution incremental | Net sau spend |
| --- | ---: | ---: |
| **15%** | **11,25 triệu** | **−18,75 triệu VNĐ** |
| **25%** | **18,75 triệu** | **−11,25 triệu VNĐ** |
| **40%** | **30,00 triệu** | **0 VNĐ** |
| **50%** | **37,50 triệu** | **+7,50 triệu VNĐ** |

Giữ margin=25%, spend=30 triệu:

| Incremental revenue giả định | Incremental contribution | Net sau spend |
| --- | ---: | ---: |
| **40 triệu** | **10 triệu** | **−20 triệu VNĐ** |
| **75 triệu** | **18,75 triệu** | **−11,25 triệu VNĐ** |
| **120 triệu** | **30 triệu** | **0 VNĐ** |
| **150 triệu** | **37,50 triệu** | **+7,50 triệu VNĐ** |

Hai bảng là **sensitivity scenarios**, **không** phải khoảng tin cậy hoặc phân phối xác suất đã được kiểm chứng. Nếu margin 25% chỉ là gross margin mà chưa trừ fulfillment, payment fee và service cost, kết quả net hiện có thể vẫn được **ước lượng quá cao**.

Không đưa các con số giả định vào forecast năm bằng cách nhân số cohort với 12 tháng nếu chưa xác minh **số người mới mỗi tháng, saturation, frequency, overlap, returns và chi phí tăng theo scale**.

## 31. Phân biệt ROI quy gán, ROI incremental và tác động lên ngân sách

Một số báo cáo dùng “ROI” cho những tỷ số không giống nhau:

\[
\mathrm{AttributedROAS}
=\frac{\mathrm{AttributedRevenue}}{\mathrm{MediaSpend}}.
\]

\[
\mathrm{iROAS}
=\frac{\mathrm{IncrementalRevenue}}{\mathrm{IncrementalSpend}}.
\]

\[
\mathrm{ROMI}_{\mathrm{net}}
=\frac{\mathrm{IncrementalContribution}-\mathrm{IncrementalSpend}}
{\mathrm{IncrementalSpend}}.
\]

Trong ví dụ, ba giá trị lần lượt là **14×, 2,5× và −37,5%**. Khi đặt cạnh nhau phải ghi:

- **Cùng currency và period** hay không?
- **Spend** gồm media, creative, incentive, agency cost hay không?
- **Incremental revenue** đã trừ refunds/cancellations và định nghĩa booking thế nào?
- **Margin** theo order, booking hay user, và có phù hợp incremental customers?
- Tính trên **assigned user cohort**, geo, market hay người click?
- Interval của effect/chi phí, mức hòa vốn và giới hạn ngoại suy?

Nếu chuẩn bị ngân sách cần tối ưu **đồng ngân sách biên**, kết quả ở mức spend hiện tại **không tự dự báo marginal iROAS khi scale** vì saturation, cạnh tranh giá quảng cáo và audience overlap. Cần thí nghiệm mức chi hoặc mô hình response curve có kiểm định.

## 32. Python — dựng bộ dữ liệu giả định cấp người dùng

Đoạn code tự chứa dùng pandas và NumPy. Để người học **tái lập đúng các bảng số**, ta tạo 10.000 ID minh họa và gán outcome theo số lượng đã định trước. **Điều này là thao tác tạo synthetic data, không phải một thuật toán thực hiện randomization thực tế hoặc bằng chứng causal**.

~~~python
import numpy as np
import pandas as pd

BOOKING_REVENUE_VND = 1_000_000
CAMPAIGN_SPEND_VND = 30_000_000
CONTRIBUTION_MARGIN = 0.25

def make_synthetic_arm(arm, segment, n, booked, attributed=0):
    """One row per fictional assigned user; outcomes are pre-specified."""
    i = np.arange(n)
    return pd.DataFrame({
        "user_id": [
            f"{arm}-{segment}-{j:05d}" for j in i
        ],
        "arm": arm,
        "segment_pre_t0": segment,
        "confirmed": i < booked,
        "campaign_last_touch": i < attributed,
    })

users = pd.concat([
    make_synthetic_arm("T", "App", 3000, 360, 250),
    make_synthetic_arm("T", "Web", 2000, 240, 170),
    make_synthetic_arm("C", "App", 3000, 330),
    make_synthetic_arm("C", "Web", 2000, 195),
], ignore_index=True)

assert len(users) == 10_000
assert users["user_id"].is_unique
assert not (
    users["campaign_last_touch"] & ~users["confirmed"]
).any()
assert not (
    users.loc[users["arm"].eq("C"), "campaign_last_touch"]
).any()

users["revenue_vnd"] = (
    users["confirmed"].astype(int) * BOOKING_REVENUE_VND
)
users["attributed_revenue_vnd"] = np.where(
    users["campaign_last_touch"],
    users["revenue_vnd"],
    0,
)

summary = users.groupby("arm").agg(
    n_assigned=("user_id", "size"),
    n_confirmed_users=("confirmed", "sum"),
    observed_revenue_vnd=("revenue_vnd", "sum"),
    attributed_revenue_vnd=("attributed_revenue_vnd", "sum"),
)
summary["confirmed_rate"] = (
    summary["n_confirmed_users"] / summary["n_assigned"]
)

assert summary.loc["T", "n_assigned"] == 5000
assert summary.loc["C", "n_assigned"] == 5000
assert summary.loc["T", "n_confirmed_users"] == 600
assert summary.loc["C", "n_confirmed_users"] == 525
assert summary.loc["T", "observed_revenue_vnd"] == 600_000_000
assert summary.loc["C", "observed_revenue_vnd"] == 525_000_000
assert summary.loc["T", "attributed_revenue_vnd"] == 420_000_000

print(summary)
~~~

Trong dữ liệu thật, **campaign_last_touch** phải xuất phát từ **attribution model đã công bố và touchpath có thời gian hợp lệ**, không gán nó theo vị trí index. Ở đây việc đặt 250 App + 170 Web thành 420 conversion được credit chỉ để tái tạo bảng mô tả giả định.

## 33. Python — attribution ROAS, incrementality và net economic value

Tiếp nối DataFrame **summary** và các hằng số ở mục 32:

~~~python
import numpy as np

n_t = int(summary.loc["T", "n_assigned"])
n_c = int(summary.loc["C", "n_assigned"])
r_t = float(summary.loc["T", "confirmed_rate"])
r_c = float(summary.loc["C", "confirmed_rate"])

rd = r_t - r_c
relative_lift = r_t / r_c - 1
attributed_rev = float(
    summary.loc["T", "attributed_revenue_vnd"]
)
rev_per_t = (
    summary.loc["T", "observed_revenue_vnd"] / n_t
)
rev_per_c = (
    summary.loc["C", "observed_revenue_vnd"] / n_c
)

# Chuẩn hóa hiệu ứng trên quy mô T; ở đây nT == nC.
incremental_revenue_vnd = n_t * (
    rev_per_t - rev_per_c
)
incremental_booking_users = n_t * rd
incremental_contribution_vnd = (
    incremental_revenue_vnd * CONTRIBUTION_MARGIN
)
net_incremental_vnd = (
    incremental_contribution_vnd - CAMPAIGN_SPEND_VND
)
attributed_roas = attributed_rev / CAMPAIGN_SPEND_VND
incremental_roas = (
    incremental_revenue_vnd / CAMPAIGN_SPEND_VND
)
net_romi = net_incremental_vnd / CAMPAIGN_SPEND_VND
break_even_incremental_revenue = (
    CAMPAIGN_SPEND_VND / CONTRIBUTION_MARGIN
)

assert np.isclose(rd, .015)
assert np.isclose(relative_lift, 1/7)
assert np.isclose(incremental_booking_users, 75)
assert np.isclose(incremental_revenue_vnd, 75_000_000)
assert np.isclose(incremental_contribution_vnd, 18_750_000)
assert np.isclose(net_incremental_vnd, -11_250_000)
assert np.isclose(attributed_roas, 14)
assert np.isclose(incremental_roas, 2.5)
assert np.isclose(net_romi, -.375)
assert np.isclose(break_even_incremental_revenue, 120_000_000)

print({
    "attributed_roas": attributed_roas,
    "incremental_roas": incremental_roas,
    "incremental_bookings_expected": incremental_booking_users,
    "incremental_revenue_vnd": incremental_revenue_vnd,
    "incremental_contribution_vnd": incremental_contribution_vnd,
    "net_incremental_vnd": net_incremental_vnd,
    "net_romi": net_romi,
    "break_even_incremental_revenue": break_even_incremental_revenue,
})
~~~

**Chi tiết quan trọng:** attributed revenue đã được tính riêng từ **campaign_last_touch**. Incremental revenue **không dùng cột campaign_last_touch**; nó dùng all-revenue outcome T/C, đúng với câu hỏi ITT.

## 34. Python — khoảng tin cậy của effect trong giả định booking nhị phân

Trong synthetic data này, biến **confirmed** được dựng với một booking giá trị cố định. Khoảng tin cậy được tính theo **công thức lý thuyết minh họa**; dữ liệu synthetic không làm phát sinh một thực nghiệm thực sự.

~~~python
import numpy as np

p_t = r_t
p_c = r_c
se_rd = np.sqrt(
    p_t*(1-p_t)/n_t + p_c*(1-p_c)/n_c
)
ci_rd = np.array([
    rd - 1.96*se_rd,
    rd + 1.96*se_rd,
])

ci_incremental_revenue = (
    n_t * BOOKING_REVENUE_VND * ci_rd
)
ci_net = (
    ci_incremental_revenue * CONTRIBUTION_MARGIN
    - CAMPAIGN_SPEND_VND
)

assert np.isclose(se_rd, 0.0063178319065958066)
assert np.allclose(
    ci_rd,
    [0.0026170494630722192, 0.02738295053692778],
)
assert np.allclose(
    ci_incremental_revenue,
    [13_085_247.31536, 136_914_752.68464],
    atol=1,
)
assert np.allclose(
    ci_net,
    [-26_728_688.17116, 4_228_688.17116],
    atol=1,
)

print("RD:", rd, "95% approx CI:", ci_rd)
print("Incremental revenue CI (VND):", ci_incremental_revenue)
print("Net after spend CI (VND):", ci_net)
~~~

Ở sản phẩm thật, **booking value và số booking/user thường khác nhau**. Khi đó cần tính trên **mỗi assigned user tổng revenue**, bao gồm zeros và refunds, rồi dùng user-level SE hoặc thiết kế phù hợp; không áp dụng máy móc CI Bernoulli nhân 1 triệu.

## 35. Python — phân khúc pre-treatment và kiểm tra đồng nhất

~~~python
import numpy as np

seg_summary = users.groupby(
    ["segment_pre_t0", "arm"]
).agg(
    assigned=("user_id", "size"),
    converted=("confirmed", "sum"),
    revenue=("revenue_vnd", "sum"),
)
seg_rates = (
    seg_summary["converted"] / seg_summary["assigned"]
).unstack("arm")
seg_counts = seg_summary["assigned"].unstack("arm")

seg_rd = seg_rates["T"] - seg_rates["C"]
seg_incremental_users = seg_rd * seg_counts["T"]

assert np.isclose(seg_rates.loc["App", "T"], .12)
assert np.isclose(seg_rates.loc["App", "C"], .11)
assert np.isclose(seg_rates.loc["Web", "T"], .12)
assert np.isclose(seg_rates.loc["Web", "C"], .0975)
assert np.isclose(seg_incremental_users.loc["App"], 30)
assert np.isclose(seg_incremental_users.loc["Web"], 45)
assert np.isclose(seg_incremental_users.sum(), 75)

print(seg_summary)
print("By pre-t0 platform, RD:", seg_rd)
print("Incremental bookings expected by segment:",
      seg_incremental_users)
~~~

**Chênh 2,25 đpt ở Web so với 1 đpt ở App là mô tả** trong synthetic data; không có kiểm định tương tác/corrected interval thì chưa chứng minh hiệu ứng khác nhau thật. Segment phải được định nghĩa **trước assignment** nếu muốn diễn giải causal subgroup ITT.

## 36. SQL — chuẩn hóa booking revenue rồi mới ghép credit attribution

Ví dụ theo **PostgreSQL-style** cho kho dữ liệu có:

- **experiment_assignments**: một dòng trên experiment_id + canonical_user_id, arm T/C, eligible_at_t0, t0_utc, matured_14d, domain_revenue_complete, cùng policy consent.
- **booking_confirmed_revenue_facts**: **một dòng trên booking_id** với canonical_user_id, confirmed_at, valid_revenue_vnd đã tính theo policy refunds/currency, is_valid_confirmation; sự kiện backend authoritative.
- **booking_last_non_direct_credit**: **một dòng tối đa trên booking_id** chứa campaign_id được mô hình last non-direct gán. Booking không có touch phù hợp có thể không có dòng.
- **campaign_costs**: chi phí chiến dịch có grain và thời gian đã đối soát **ngoài** query này, ví dụ spend campaign 30 triệu.

~~~sql
WITH cohort AS (
    SELECT
        a.canonical_user_id AS user_id,
        a.arm,
        a.t0_utc AS t0,
        a.matured_14d,
        a.domain_revenue_complete
    FROM experiment_assignments AS a
    WHERE a.experiment_id = 'new-campaign-demo'
      AND a.eligible_at_t0 = TRUE
),
per_user_observed AS (
    SELECT
        c.user_id,
        c.arm,
        c.matured_14d,
        c.domain_revenue_complete,
        -- LEFT JOIN giữ người không có booking trong mẫu.
        COALESCE(COUNT(b.booking_id), 0) AS n_confirmed,
        COALESCE(SUM(b.valid_revenue_vnd), 0)
            AS all_confirmed_revenue_vnd,
        COALESCE(SUM(
            CASE
                WHEN x.campaign_id = 'new-campaign'
                THEN b.valid_revenue_vnd
                ELSE 0
            END
        ), 0) AS last_touch_attributed_revenue_vnd
    FROM cohort AS c
    LEFT JOIN booking_confirmed_revenue_facts AS b
      ON b.canonical_user_id = c.user_id
     AND b.is_valid_confirmation = TRUE
     AND b.confirmed_at >= c.t0
     AND b.confirmed_at < c.t0 + INTERVAL '14 days'
    LEFT JOIN booking_last_non_direct_credit AS x
      ON x.booking_id = b.booking_id
    GROUP BY
        c.user_id, c.arm, c.matured_14d,
        c.domain_revenue_complete
),
evaluated AS (
    SELECT
        user_id,
        arm,
        CASE
            WHEN matured_14d IS TRUE
             AND domain_revenue_complete IS TRUE
            THEN (n_confirmed > 0)::integer
            ELSE NULL
        END AS confirmed_user,
        CASE
            WHEN matured_14d IS TRUE
             AND domain_revenue_complete IS TRUE
            THEN all_confirmed_revenue_vnd
            ELSE NULL
        END AS all_revenue_vnd,
        CASE
            WHEN matured_14d IS TRUE
             AND domain_revenue_complete IS TRUE
            THEN last_touch_attributed_revenue_vnd
            ELSE NULL
        END AS campaign_attributed_revenue_vnd
    FROM per_user_observed
)
SELECT
    arm,
    COUNT(*) AS n_assigned,
    COUNT(all_revenue_vnd) AS n_evaluable,
    COUNT(*) - COUNT(all_revenue_vnd) AS n_not_evaluable,
    SUM(confirmed_user) AS confirmed_users,
    AVG(confirmed_user::numeric) AS confirmed_rate,
    SUM(all_revenue_vnd) AS observed_total_revenue_vnd,
    AVG(all_revenue_vnd) AS revenue_per_evaluable_user,
    SUM(campaign_attributed_revenue_vnd)
        AS campaign_last_touch_revenue_vnd
FROM evaluated
GROUP BY arm
ORDER BY arm;
~~~

**Bắt buộc QA trước khi diễn giải:**

1. Một người **chỉ một assignment arm**. Nếu trùng dòng, JOIN nhân booking làm sai revenue.
2. Mỗi **booking_id một bản ghi authoritative sau khi chuẩn hóa state/adjustments**; mỗi booking_id tối đa một dòng last-touch credit. Nếu attribution table có nhiều touch, phải chọn/normalize ở CTE riêng trước join. **COUNT(DISTINCT booking_id) không sửa được SUM(revenue) bị nhân dòng**.
3. **n_not_evaluable** phải được báo. Nếu khác 0 và missing phụ thuộc arm/treatment, AVG trên người non-null **không tự là ITT đầy đủ**.
4. Những user không có booking trong nguồn **COMPLETE** được ghi revenue=0; còn source incomplete hoặc chưa đủ 14d là **NULL**, không phải zero.
5. Chỉ **confirmed domain state** hợp lệ, cùng policy hủy/hoàn/điều chỉnh, được tính vào revenue. Tùy mục tiêu, có thể cần thời gian chờ adjustment dài hơn 14 ngày.
6. Cần metric version cho last-touch model, lookback, campaign IDs và handling của unattributed booking.
7. SQL output **không** tự tính incremental spend và net; cần chi phí cùng period/population từ nguồn spend chuẩn.

Muốn tạo readout incremental từ output SQL, ước lượng **difference of per-assigned-user total revenue** rồi nhân với quy mô T, với điều kiện tất cả 5.000 mỗi nhánh evaluable hoặc có phương pháp missing-data đúng; **không dùng difference của campaign_attributed_revenue**.

## 37. R base — tính attribution, ITT, CI và kinh tế độc lập

Mã R dùng đúng số liệu tổng hợp **5.000/5.000**, không cần package ngoài:

~~~r
nT <- 5000
nC <- 5000
bookT <- 600
bookC <- 525
bookingValue <- 1000000
attributedT <- 420000000
campaignSpend <- 30000000
margin <- .25

pT <- bookT/nT
pC <- bookC/nC
rd <- pT-pC
relativeLift <- pT/pC-1
se <- sqrt(pT*(1-pT)/nT + pC*(1-pC)/nC)
ci <- rd + c(-1,1)*1.96*se

allRevenueT <- bookT * bookingValue
allRevenueC <- bookC * bookingValue
incrementalRevenue <- nT*(
  allRevenueT/nT - allRevenueC/nC
)
attributedROAS <- attributedT/campaignSpend
iROAS <- incrementalRevenue/campaignSpend
incrementalContribution <- incrementalRevenue*margin
netIncremental <- incrementalContribution-campaignSpend
netROMI <- netIncremental/campaignSpend
breakEvenIncrementalRevenue <- campaignSpend/margin
ciRevenue <- nT*bookingValue*ci
ciNet <- margin*ciRevenue-campaignSpend

stopifnot(
  isTRUE(all.equal(pT,.12)),
  isTRUE(all.equal(pC,.105)),
  isTRUE(all.equal(rd,.015)),
  isTRUE(all.equal(relativeLift,1/7)),
  isTRUE(all.equal(se,.006317831906595807,
                   tolerance=1e-9)),
  isTRUE(all.equal(unname(ci),
    c(.002617049463,.027382950537),
    tolerance=1e-8)),
  incrementalRevenue==75000000,
  attributedROAS==14,
  iROAS==2.5,
  incrementalContribution==18750000,
  netIncremental == -11250000,
  netROMI == -.375,
  breakEvenIncrementalRevenue==120000000,
  ciNet[1] < 0, ciNet[2] > 0
)
print(list(
  conversion_RD=rd,
  conversion_RR_lift=relativeLift,
  conversion_CI95_approx=ci,
  attributed_ROAS=attributedROAS,
  incremental_ROAS=iROAS,
  incremental_revenue=incrementalRevenue,
  contribution=incrementalContribution,
  net_incremental=netIncremental,
  net_ROMI=netROMI,
  incremental_revenue_CI95_conditional=ciRevenue,
  net_CI95_conditional=ciNet
))
~~~

Như Python, R tái hiện **phép toán theo dữ liệu minh họa**. Không chạy SQL/Python/R trong lượt biên soạn Knowledge; tính đúng con số không xác nhận tính hợp lệ của randomization, booking domain, margin hay attribution.

## 38. Mẫu readout cho stakeholder: credited revenue và causal lift đặt cạnh nhau

| Thành phần báo cáo | Tình huống minh họa |
| --- | --- |
| **Câu hỏi kinh doanh** | Chiến dịch mới có tạo thêm booking/revenue 14d đủ bù chi phí không? |
| **Population** | 10.000 user eligible; T=5.000, C=5.000; unit canonical user |
| **Outcome** | User có ≥1 confirmed booking, total valid revenue; cửa sổ D0–D13 |
| **Observed T/C booking** | T600 vs C525; conversion **12% vs 10,5%** |
| **Observed T/C revenue** | **600 triệu vs 525 triệu VNĐ** |
| **Attributed revenue của T** | **420 triệu VNĐ** theo last non-direct campaign credit |
| **Attributed ROAS** | **14×** trên campaign spend 30 triệu |
| **Estimated ITT conversion lift** | **+1,5 điểm phần trăm** (relative lift khoảng +14,29%) |
| **Estimated incremental revenue** | **+75 triệu VNĐ** trên quy mô T |
| **Incremental revenue ROAS** | **2,5×** |
| **Incremental contribution** | **+18,75 triệu** nếu margin 25% |
| **Net after campaign spend** | **−11,25 triệu VNĐ** trước fixed/other incremental costs |
| **95% approximate CI RD** | **+0,262 đến +2,738 điểm phần trăm** |
| **CI incremental revenue có điều kiện** | **+13,09 đến +136,91 triệu VNĐ** |
| **CI net có điều kiện** | **−26,73 đến +4,23 triệu VNĐ** |
| **Điểm hòa vốn** | **120 triệu VNĐ incremental revenue**, tức +2,4 đpt conversion |
| **Các giả định** | 1 booking/user, AOV cố định 1m, margin 25%, chi phí 30m cố định |
| **Giới hạn** | Synthetic data, không kiểm định randomization thực, economics dài hạn chưa biết |
| **Đề xuất tiếp** | Kiểm tra metric/margin và guardrails; đánh giá chi phí, test thiết kế/creative khác, không scale chỉ theo attributed ROAS |

Đoạn tóm tắt mẫu:

> “Trong bộ thử nghiệm giả định, last non-direct attribution ghi công **420 triệu VNĐ** cho chiến dịch mới, tương đương attributed ROAS **14×**. Tuy nhiên, khi so tất cả người được randomize vào campaign với holdout, doanh thu tăng thêm kỳ vọng chỉ **75 triệu VNĐ**, hay incremental ROAS **2,5×**; với giả định contribution margin 25%, giá trị sau chi phí campaign là **−11,25 triệu VNĐ**. Khoảng tin cậy xấp xỉ của hiệu ứng revenue vẫn khá rộng, và net interval có điều kiện bao gồm 0. Do đó **không thể dùng doanh thu gán nhãn để khẳng định chiến dịch sinh lời**; cần xác thực margin/cost, chất lượng nguồn và thử nghiệm các phương án can thiệp tiết kiệm hơn.”

Đoạn readout này **không** nói 420 triệu là giả hay vô nghĩa: đó là attribution credit thật **trong hệ thống quy tắc đã giả định**. Nhưng nó **không phải** kết quả phản thực cần cho quyết định phân bổ thêm ngân sách.

## 39. Bài tập độc lập: chiến dịch khác với 4.000 người mỗi nhánh

Đây là **một tình huống giả định hoàn toàn độc lập** với 10.000 người ở ví dụ chính, ví dụ DiD hai thị trường và mọi code bên trên. Không cộng số khách, doanh thu hoặc chi phí giữa các tình huống.

Một dịch vụ đặt thuê giả định triển khai chiến dịch mới, randomize theo canonical user ở t0, chốt outcome **booking confirmed hợp lệ trong 14 ngày**, nguồn domain/revenue COMPLETE, mỗi người có tối đa **một booking** và mỗi booking có doanh thu hợp lệ **800.000 VNĐ**, chưa trừ biến phí.

| Chỉ số | T: được gán campaign mới | C: holdout |
| --- | ---: | ---: |
| **Assigned users** | **4.000** | **4.000** |
| **Confirmed booking users** | **400** | **360** |
| **Doanh thu booking hợp lệ** | **320.000.000 VNĐ** | **288.000.000 VNĐ** |
| **Trong T: booking được last-touch ghi công cho campaign** | **280 booking** | Không áp dụng |
| **Spend của campaign mới** | **12.000.000 VNĐ** | **0 VNĐ** |

Các điều kiện bổ sung:

- Last-touch revenue tương ứng **280 booking × 800.000 VNĐ**, không phải một khoản doanh thu riêng cộng thêm vào 320 triệu T.
- Contribution margin trước campaign spend là **30% của doanh thu incremental**.
- Chưa tính fixed costs và ảnh hưởng dài hạn.
- Từ trên cùng experiment, phân nhóm theo **platform đo trước t0**: App T2500/250 confirmed, C2500/225 confirmed; Web T1500/150 confirmed, C1500/135 confirmed. Bảng segment khớp tổng 400/360.
- Để minh họa tracking change, giả định khi thay last-touch lookback từ 7 lên 30 ngày, số booking của T **được ghi công** tăng từ **280 lên 320**, trong khi **booking và doanh thu thực của T/C không đổi**.

### Câu hỏi

1. Tính **attributed revenue theo rule 7 ngày** và **attributed ROAS**.
2. Tính tỷ lệ confirmed T/C, **risk difference theo điểm phần trăm** và **relative lift**.
3. Tính số confirmed booking users tăng thêm kỳ vọng trong quy mô T và **doanh thu incremental**.
4. Tính **incremental revenue ROAS**, phân biệt với attributed ROAS.
5. Với margin 30%, tính **incremental contribution**, **net incremental value sau spend** và **net ROMI**.
6. Tính **break-even incremental revenue**, số confirmed booking users tăng thêm cần có để hòa vốn, và risk difference cần đạt ở quy mô T.
7. Tính **SE không gộp của RD** và CI Wald 95% xấp xỉ theo giả định independent user-level Bernoulli outcome. Quy đổi hai đầu mút thành **CI incremental revenue có điều kiện**, giải thích giới hạn.
8. Tính incremental confirmed users riêng **App/Web**, kiểm tra tổng khớp và đánh giá có đủ để kết luận heterogeneity không.
9. Khi attribution lookback đổi từ 7 ngày lên 30 ngày làm số booking được ghi công từ 280 lên 320, tính attributed ROAS mới. **Incremental revenue có thay đổi không?**
10. Một báo cáo so “booking trên người đã click campaign” với toàn bộ C và tuyên bố causal lift. Nêu sai lệch và cách sửa.
11. Nếu không thể randomize, đề xuất thiết kế quan sát/geo khả thi và các giả định cần kiểm tra.
12. Viết readout 4–6 câu có **attributed revenue, incremental revenue, economic net, uncertainty, guardrails và khuyến nghị**.

Hãy tự tính trước khi xem lời giải. Lưu ý **“tăng số booking được credit” không đồng nghĩa tăng số booking thật**, và một giá trị margin giả định không tự là lợi nhuận kế toán.

## 40. Tự đối chiếu bài tập độc lập

### 40.1. Attributed revenue và attributed ROAS

\[
\mathrm{AttributedRevenue}
=280\times800.000
=\boxed{224.000.000\ \mathrm{VNĐ}}.
\]

\[
\mathrm{AttributedROAS}
=224.000.000/12.000.000
\approx\boxed{18{,}67\times}.
\]

Attributed revenue 224 triệu là **một phần** trong total T revenue 320 triệu, không phải doanh thu incremental 224 triệu.

### 40.2. Conversion và relative lift

\[
p_T=400/4.000=\boxed{10\%},
\qquad
p_C=360/4.000=\boxed{9\%}.
\]

\[
\boxed{RD=+1\ \text{điểm phần trăm}}.
\]

\[
\mathrm{RelativeLift}
=\frac{10\%}{9\%}-1
\approx\boxed{11{,}11\%}.
\]

Tăng một **điểm phần trăm** khác với tăng **1% tương đối**.

### 40.3. Incremental bookings và revenue

Số booking users tăng thêm kỳ vọng trên 4.000 người T:

\[
4.000(0{,}10-0{,}09)=\boxed{40}.
\]

\[
\boxed{
\mathrm{IncrementalRevenue}
=40\times800.000
=32.000.000\ \mathrm{VNĐ}.
}
\]

Doanh thu 320 triệu T khác doanh thu 288 triệu C đúng **32 triệu**, vì hai nhóm cùng quy mô và fixed booking value.

### 40.4. Incremental revenue ROAS

\[
\mathrm{iROAS}=\frac{32.000.000}{12.000.000}
\approx\boxed{2{,}67\times}.
\]

**Attributed ROAS ~18,67×** và **iROAS ~2,67×** khác nhau vì tử số lần lượt là **doanh thu được quy tắc ghi công** và **doanh thu tăng thêm từ so nhóm**.

### 40.5. Incremental contribution, net và ROMI

\[
\mathrm{IncrementalContribution}
=32.000.000\times30\%
=\boxed{9.600.000\ \mathrm{VNĐ}}.
\]

\[
\mathrm{NetIncrementalValue}
=9.600.000-12.000.000
=\boxed{-2.400.000\ \mathrm{VNĐ}}.
\]

\[
\mathrm{NetROMI}=-2.400.000/12.000.000
=\boxed{-20\%}.
\]

Đây là contribution net **chỉ sau campaign spend**, chưa trừ fixed costs, các chi phí tăng thêm khác hoặc giá trị dài hạn.

### 40.6. Break-even theo economics

\[
\Delta R_{\mathrm{BE}}
=12.000.000/0{,}30
=\boxed{40.000.000\ \mathrm{VNĐ}}.
\]

Với một booking 800.000:

\[
\mathrm{IncrementalBookings}_{BE}
=40.000.000/800.000
=\boxed{50}.
\]

Mức RD cần là:

\[
50/4.000=\boxed{+1{,}25\ \text{điểm phần trăm}}.
\]

Quan sát mô hình hiện chỉ +40 booking (+1 đpt), nên thiếu **10 booking incremental** để hòa vốn theo các assumptions.

### 40.7. SE và CI 95% xấp xỉ

\[
SE=
\sqrt{
\frac{0{,}10\times0{,}90}{4.000}
+\frac{0{,}09\times0{,}91}{4.000}
}
=\sqrt{0{,}000042975}
\approx\boxed{0{,}006556}.
\]

\[
\mathrm{CI}_{95\%,RD}
\approx0{,}01\pm1{,}96(0{,}006556)
\approx\boxed{[-0{,}002849;\ 0{,}022849]}.
\]

Tương đương **−0,285 tới +2,285 điểm phần trăm**, **bao gồm 0**. Nếu quy đổi bằng 4.000 người T và booking value cố định:

\[
\mathrm{CI}_{95\%,\Delta R}
\approx\boxed{[-9{,}12;\ +73{,}12]\ \text{triệu VNĐ}}.
\]

Đây là **CI điều kiện của incremental revenue** dưới Bernoulli/fixed-AOV assumptions, không bao trùm chi phí/margin model uncertainty hoặc drift. **Không** dùng CI này cho doanh thu đa đơn/giá trị biến thiên nếu không tính theo user-level revenue.

### 40.8. Hai phân khúc trước t0

App: \(250/2.500=10\%\) ở T; \(225/2.500=9\%\) ở C:

\[
2.500(0{,}10-0{,}09)=\boxed{25\ \text{booking thêm}}.
\]

Web: \(150/1.500=10\%\) ở T; \(135/1.500=9\%\) ở C:

\[
1.500(0{,}10-0{,}09)=\boxed{15\ \text{booking thêm}}.
\]

Tổng **25+15=40**. RD ở cả hai nhóm bằng **+1 đpt** trong dữ liệu giả định, nhưng vẫn cần interval/power trước khi tuyên bố **tác động bằng nhau thật**; không reject interaction không chứng minh tương đương.

### 40.9. Attribution lookback dài hơn, campaign thực không đổi

Với **320 booking credited**:

\[
\mathrm{AttributedRevenue}_{30d}
=320\times800.000
=\boxed{256.000.000\ \mathrm{VNĐ}}.
\]

\[
\mathrm{AttributedROAS}_{30d}
=256.000.000/12.000.000
\approx\boxed{21{,}33\times}.
\]

Tuy nhiên **T booking=400, C booking=360, incremental revenue=32 triệu và iROAS≈2,67× đều không đổi**, vì chỉ thay credit rule, **không** thay assignment hoặc outcome.

### 40.10. Không chọn người đã click để suy causal

Click xảy ra sau khi assignment và có liên hệ với ý định mua, sự hiện diện trực tuyến và tác động của campaign. So người đã click với C tạo **post-treatment selection**, không còn hai quần thể tương đương do randomization. Để đánh giá chính sách, dùng **mọi assigned T/C** và outcome authoritative trong cùng cửa sổ, rồi phân tích delivered/clicked ở phần diagnostic.

### 40.11. Khi không thể randomize user

Có thể đề xuất geo randomization/matched markets, DiD hoặc MMM theo khả năng triển khai. Phải kiểm tra pre-trends/parallel trends (DiD), geo comparability, spillover, external shocks, source completeness, period alignment, số cluster đủ và inference theo cấp phân bổ. Không chọn phương pháp chỉ vì nó luôn tạo ra một con số “incremental”.

### 40.12. Readout mẫu

> “Trong bộ thử nghiệm giả định 4.000 người mỗi nhánh, last-touch quy gán **224 triệu VNĐ** cho chiến dịch mới, tương đương attributed ROAS **18,67×**. Tuy nhiên, tổng doanh thu confirmed T/C cho thấy **32 triệu VNĐ incremental revenue**, tức iROAS **2,67×** theo mô hình một booking/người giá 800 nghìn. Với margin 30% và spend 12 triệu, net incremental value theo giả định là **−2,4 triệu VNĐ**. Khoảng tin cậy xấp xỉ của hiệu ứng conversion có cả 0, và kết quả phụ thuộc margin/cost và chất lượng assignment/source. Trước khi scale, cần kiểm tra guardrails, dữ liệu booking/attribution, hiệu ứng trên các cohort khác và thử nghiệm phương án chi phí thấp hơn.”

## 41. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| **Attribution revenue = incremental revenue** | Thổi phồng contribution của quảng cáo | Tách credit và counterfactual |
| **Attributed ROAS cao = chắc lời** | Không xét margin/cost và tự mua | iROAS, net contribution, uncertainty |
| **Cộng assisted revenue của nhiều kênh** | Double count booking | Credit conservation và dedup |
| **Thay attribution window không đánh dấu version** | ROAS nhảy do rule | Lưu model/lookback version |
| **Click_id trống = organic thật** | Attribution bias | UNKNOWN/tracking coverage |
| **Booking UI success = domain confirmed** | Outcome giả | State machine authoritative |
| **Chỉ đếm booking, bỏ revenue âm/refunds** | Chỉ số tài chính sai | Signed revenue ledger và adjustment policy |
| **Đếm nhiều booking thành nhiều users** | Sai grain conversion | Distinct user vs booking ID riêng |
| **Lọc người đã click/đã nhận làm treatment** | Post-treatment selection | ITT trên assigned |
| **Dùng cùng tổng revenue với hai nhóm cỡ khác nhau** | So sánh lệch mẫu số | Revenue/assigned và quy đổi |
| **Dùng CI Bernoulli cho AOV biến thiên** | SE sai | User-level revenue/cluster inference |
| **Before/after = causal lift** | Confounding mùa vụ | Randomization hoặc designs có assumptions |
| **DiD có một kỳ pre = parallel trends được bảo đảm** | Không kiểm tra counterfactual | Multi-period pretrends/sensitivity |
| **Geo experiment phân tích như user-level iid** | SE quá nhỏ | Cluster-level design/inference |
| **Tổng uplift từng kênh = uplift phối hợp** | Bỏ overlap và interactions | Factorial tests hoặc joint policy evaluation |
| **Không chờ 14d maturity** | User mới bị gán 0 | Matured/cohort gates |
| **Missing backend revenue = no booking** | Kết quả treatment sai lệch | Source completeness và missingness sensitivity |
| **Coi uplift click là uplift booking** | Tối ưu hành vi trung gian | Confirmed revenue primary |
| **Relative lift và điểm phần trăm như nhau** | Sai quy đổi economics | Báo RD, RR rõ đơn vị |
| **Spend không cùng period/population với revenue** | ROAS vô nghĩa | Aligned cost ledger |
| **Gọi incremental revenue là profit** | Bỏ qua biến phí | Contribution và net cost |
| **Coi scenario range là CI 95%** | Phóng đại độ tin cậy | Gắn nhãn riêng từng uncertainty |
| **Không báo guardrails** | ROAS tốt nhưng customer harm | Opt-out, refund, complaint, fraud |
| **Lấy lift tại budget hiện tại ngoại suy khi scale** | Saturation/auction costs làm lift khác | Response curve, incremental budget tests |
| **Phân khúc theo hành vi hậu quảng cáo** | Collider bias | Pre-treatment segments và interaction tests |

## 42. Quy trình phân tích từ booking fact tới quyết định chiến dịch

~~~mermaid
flowchart TD
    A["Câu hỏi: ghi công hay tác động tăng thêm?"] --> B["Chốt eligible, t0, unit, outcome và horizon"]
    B --> C["QA assignment và source booking/revenue"]
    C --> D["Tách touchpath attribution và domain outcomes"]
    D --> E["Attribution reporting: credited revenue theo rule"]
    D --> F["Incrementality: T/C total outcomes theo assignment"]
    F --> G["Ước lượng RD, revenue effect, uncertainty"]
    E --> H["Đặt credit cạnh incremental: không gộp nhầm"]
    G --> H
    H --> I["Cộng margin/campaign spend và guardrails"]
    I --> J["Sensitivity về cost, attribution và horizon"]
    J --> K{"Có bằng chứng tốt và hiệu quả kinh tế?"}
    K -->|"Chưa"| L["QA, mở rộng sample hoặc thử nghiệm mới"]
    L --> C
    K -->|"Có"| M["Rollout có giới hạn, monitor lift và saturation"]
~~~

Nếu QA chưa đạt, ví dụ control bị cross-exposed hoặc revenue domain thiếu cho một arm, **không công bố causal lift như đã xác thực**. Tạm báo attributed revenue theo đúng rule cũng được, nhưng phải rõ đó không phải bằng chứng tăng thêm.

## 43. Checklist trước khi phát hành báo cáo attribution và campaign evaluation

### Phạm vi đo và định nghĩa

- [ ] Phân biệt **observed total revenue**, **attributed revenue**, **incremental revenue** ngay trong tiêu đề.
- [ ] Campaign, channel, policy và eligible population có định nghĩa cụ thể.
- [ ] Unit là canonical user, booking hay geo; kết quả được tính theo cùng grain.
- [ ] Timezone, t0, attribution window, outcome horizon và snapshot đã ghi rõ.
- [ ] Booking confirmed từ domain, dùng đúng chính sách refund/cancel/ledger.
- [ ] Có thông tin về cost scope, margin, currency và period alignment.
- [ ] Attributed ROAS không được dán nhãn causal profit/ROI.

### Attribution và tracking

- [ ] First/last/last-non-direct/multi-touch model được ghi tên và version.
- [ ] Touch eligibility, lookback, tie-breaking và direct handling được chốt.
- [ ] Click ID, UTM, user identity và cross-device được QA.
- [ ] Không coi touch bị thiếu là organic thật nếu tracking incomplete.
- [ ] Single-touch không double count; multi-touch credits được normalize nếu cần.
- [ ] Conversion domain và attribution totals được đối soát; có UNKNOWN/unattributed.
- [ ] Các thay đổi tracking/window được tách khỏi biến động booking thực.

### Incrementality và nhân quả

- [ ] Có counterfactual/holdout phù hợp hoặc báo rõ chỉ có observational evidence.
- [ ] Randomization và eligibility được chốt **trước treatment**.
- [ ] ITT dùng toàn bộ assigned T/C, không chỉ delivered/opened/clicked.
- [ ] Sample ratio mismatch, covariate balance và contamination được kiểm tra.
- [ ] Outcome có 0 cho người không booking **khi nguồn COMPLETE**, không thay missing bằng 0.
- [ ] Cohort đủ follow-up; ngày đến muộn và restatement được xử lý.
- [ ] Nếu geo/cluster randomization, SE/CI tính theo đúng unit thiết kế.
- [ ] Nếu DiD/MMM, các assumptions và kiểm tra pretrend/sensitivity được công bố.
- [ ] Incremental revenue chuẩn hóa theo population; không trừ tổng hai arm khác cỡ một cách thô.
- [ ] Nếu booking count/AOV biến thiên, dùng user-level revenue chứ không nhân AOV một cách vô điều kiện.
- [ ] Báo hiệu ứng trên horizon được chốt; không tự ngoại suy dài hạn.
- [ ] Không cộng causal lift nhiều campaign có overlap mà không kiểm tra interaction.

### Kinh tế, rủi ro và quyết định

- [ ] Báo riêng attributed ROAS, iROAS, incremental contribution và net value.
- [ ] Giữ revenue, margin và cost cùng một economic unit/currency.
- [ ] Có ngưỡng break-even theo incremental value, không nhầm với statistical MDE.
- [ ] Có sensitivity khi margin, spend, saturation, refunds thay đổi.
- [ ] Confidence interval/uncertainty được ghi đúng giả định, không gọi scenario là CI.
- [ ] Guardrails gồm opt-out, complaint, refund, fraud, service quality hoặc yêu cầu bảo vệ người dùng.
- [ ] Không quyết định scale chỉ dựa attributed ROAS hoặc một chênh point estimate.
- [ ] Có owner, decision threshold, next experiment và plan kiểm tra sau rollout.
- [ ] Lưu experiment assignment, cost/booking source lineage, metric/model version và code để tái lập.

**Ghi nhớ:** **Attribution phân bổ công trạng; incrementality ước lượng tác động.** Một booking có thể được last-click ghi công cho quảng cáo ngay cả khi khách sẽ đặt thuê nếu không có quảng cáo. Ngược lại, quảng cáo có thể tạo thêm booking nhưng credit cuối rơi vào direct/organic. Muốn quyết định ngân sách, hãy **so tất cả outcome trên nhóm can thiệp và counterfactual hợp lệ, quy đổi thành contribution sau chi phí, báo uncertainty và guardrails**; đừng biến ROAS ghi công thành kết luận về lợi nhuận nhân quả.
