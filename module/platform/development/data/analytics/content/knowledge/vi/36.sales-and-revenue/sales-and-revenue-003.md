# Kiểm tra thay đổi xác suất chốt khi cơ hội bị mở lại hoặc đổi giai đoạn

## 1. Vì sao xác suất chốt sau khi mở lại cơ hội khó đọc hơn một tỷ lệ thắng?

Một nhân viên kinh doanh nhận thấy những cơ hội **được mở lại** có tỷ lệ thắng 35%, trong khi các cơ hội còn lại chỉ đạt khoảng 26,7%. Có thể kết luận “mở lại cơ hội làm tăng khả năng chốt” không? **Không.** Nhóm mở lại có thể tập trung nhiều ở giai đoạn đàm phán, có mức độ quan tâm cao hoặc có lịch sử deal value khác. Nếu so trong cùng giai đoạn, kết quả thậm chí có thể đảo chiều.

Tương tự, khi một cơ hội được chuyển từ **Qualified** sang **Proposal**, hệ thống CRM có thể nâng xác suất chốt từ 20% lên 50%. Đó có thể chỉ là **quy tắc forecast dựa vào stage**, chưa chứng minh nhân viên vừa tạo được **30 điểm phần trăm tác động nhân quả**. Việc chuyển stage có thể là **dấu hiệu** về tiến trình đã có, không phải nguyên nhân độc lập làm tăng xác suất thắng.

Trong chương **Bán hàng và doanh thu**, dịch vụ **DATA_ANALYTICS** chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc/dự báo và đưa ra khuyến nghị có căn cứ. Vì vậy, bài này tập trung vào cách xây cohort, đo trạng thái và đánh giá khả năng thắng **đúng thời điểm**, chứ không chỉ cộng các tỷ lệ hiển thị trên CRM.

**Thông điệp cốt lõi:** “Sau khi mở lại/chuyển stage, xác suất chốt quan sát được khác nhau” là một **mối liên hệ dự báo hoặc mô tả**. “Hành động mở lại/chuyển stage làm xác suất chốt tăng” là một **phát biểu nhân quả** cần thiết kế riêng.

Tất cả cơ hội, ngày, tiền, xác suất và số liệu bên dưới đều là **giả định phục vụ đào tạo**, không phản ánh kết quả thực tế của một tổ chức.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa **cơ hội bán hàng**, trạng thái thắng/thua/đang mở, **reopened** và **stage transition** trên một hệ thống CRM có lịch sử sự kiện.
2. Chốt **snapshot t0, lookback window và outcome horizon**, tránh sử dụng stage tương lai để dự báo quá khứ.
3. Tính **P(WON trong 30 ngày trên mọi cơ hội open tại t0)**, **P(CLOSED bất kỳ)** và **win rate trong số đã kết thúc**, phân biệt ba mẫu số.
4. So sánh xác suất thắng quan sát ở nhóm không đổi, tiến stage, lùi stage và mở lại.
5. Nhận ra **confounding do stage mix** và nghịch lý Simpson; dùng tỷ lệ chuẩn hóa theo stage để kiểm tra.
6. Phân biệt **rủi ro chọn mẫu, immortal-time bias, competing risks và censoring** trong pipeline có nhiều lần chuyển trạng thái.
7. Kiểm tra chất lượng **opportunity ID, transition history, stage taxonomy, timestamps, owner, pipeline amount và missingness**.
8. Dùng **khoảng tin cậy, calibration, validation theo thời gian** thay cho việc đọc một tỷ lệ điểm như chắc chắn.
9. Hiểu khi nào forecast probability có thể được cập nhật, và vì sao không được nhân stage probability với amount rồi gọi đó là doanh thu chắc chắn.
10. Thực hành bằng **Python, SQL và R**, giải bài độc lập và đưa ra đề xuất vận hành có giới hạn rõ ràng.

## 3. Thống nhất ngôn ngữ: opportunity, stage, status và action

| Thuật ngữ | Định nghĩa trong bài | Cạm bẫy nếu lẫn |
| --- | --- | --- |
| **Opportunity** | Một cơ hội bán hàng có **opportunity_id** ổn định, account, owner, amount và lịch sử chuyển trạng thái | Nhiều event của cùng cơ hội bị đếm thành nhiều deal |
| **Stage** | Mức tiến trình của deal còn mở, ví dụ Qualified, Discovery, Proposal, Negotiation | Stage rank thay đổi giữa pipeline/version |
| **Closed Won** | Trạng thái kết thúc thành công hợp lệ theo chính sách CRM | Không đồng nghĩa doanh thu đã được ghi nhận kế toán |
| **Closed Lost** | Trạng thái kết thúc không thắng, có lý do và thời điểm | Không nhất thiết là trạng thái vĩnh viễn nếu CRM cho reopen |
| **Reopened** | Transition hợp lệ từ **Closed Lost → một stage OPEN**, giữ ID và có lý do | “Tạo opportunity mới cùng khách” không tự là reopen |
| **Advanced** | Có ít nhất một **stage tiến** trong lookback, không có regression hoặc reopen ưu tiên cao hơn | Tăng rank do sửa taxonomy bị hiểu là tiến bán hàng |
| **Regressed** | Có ít nhất một **stage lùi** trong lookback, không có reopen | Lùi stage để sửa dữ liệu không tự là mất niềm tin khách |
| **Unchanged** | Không có reopen, regression hoặc progression hợp lệ trong lookback đã đủ dữ liệu | Thiếu logs bị hiểu nhầm là không đổi |
| **Win probability** | Xác suất đạt outcome **WON trong horizon cụ thể** trên một population được chỉ rõ | Nhầm với odds, tỷ lệ thắng đã đóng, hoặc forecast mặc định CRM |
| **Stage movement** | Tín hiệu quan sát từ lịch sử CRM; đôi khi đồng thời là kết quả của hành động sales | Nhầm correlation với tác động nhân quả của nhân viên |

Một cơ hội chuyển từ Proposal về Discovery **không** được gộp vào “không tiến” nếu cần đo regression riêng. Một cơ hội có lịch sử CLOSED_LOST rồi tái mở có thể mang nhiều lần stage movement; cần **quy tắc phân loại không chồng lấn** nếu muốn lập bảng so sánh.

## 4. Thiết kế cohort: nhìn từ cùng một điểm quan sát

Ta chọn một ví dụ xuyên suốt với **2.000 cơ hội đang mở**:

| Thành phần | Quy ước |
| --- | --- |
| **t0** | **01/10/2026 00:00 Asia/Ho_Chi_Minh** |
| **Population** | **2.000 opportunity_id duy nhất**, trạng thái **OPEN tại t0**, đủ lịch sử |
| **Lookback để phân loại** | 14 ngày **trước t0**: từ 17/09/2026 00:00 tới trước 01/10/2026 00:00 |
| **Horizon outcome** | 30 ngày **sau t0**: từ t0 tới trước 31/10/2026 00:00 |
| **Snapshot kiểm chứng** | **15/11/2026**, giả định source và corrections đủ để chốt outcome |
| **Primary** | Xác suất cơ hội chuyển sang **Closed Won hợp lệ** trong D0–D29 |
| **Các outcome còn lại** | **Closed Lost** trong D0–D29 hoặc **vẫn OPEN** ở cuối kỳ |
| **Stage tại t0** | Nhóm **Early** hoặc **Late**, được xác định trước outcome |
| **Phân loại movement** | **Reopened → Regressed → Advanced → Unchanged** theo thứ tự ưu tiên |
| **Grain** | **Một opportunity**, không phải một account, contact, event hay stage change |
| **Quy mô hợp đồng minh họa** | Mỗi cơ hội có **contract amount 20.000.000 VNĐ**, cố định để tập tính |
| **Tính chất dữ liệu** | Tổng hợp giả định, không phải experiment và không phải bằng chứng nhân quả |

Tất cả cơ hội phải **đang OPEN tại t0**. Một deal đang Closed Lost tại t0 không thuộc cohort này, dù sau đó có thể được mở lại trong outcome window. Nếu muốn đo **xác suất tái mở của toàn bộ lost opportunities**, đó là **cohort và mẫu số khác**: cần lấy closed-lost pool ở một t0 riêng, không dùng 200 cơ hội đã mở lại trong cohort OPEN hiện tại.

**Cần chốt cả ngày quan sát và ngày quyết định.** Tại 01/10, người phân tích chỉ được biết history tới trước t0; trạng thái cuối tháng 10 là nhãn để kiểm chứng dự báo, **không** được đưa ngược làm feature.

## 5. Taxonomy theo lịch sử chuyển trạng thái, không theo nhãn cuối cùng

Ví dụ các stage OPEN được xếp theo rank:

| Stage OPEN | Rank theo version giả định | Nhóm tại t0 |
| --- | ---: | --- |
| Qualified | **1** | Early |
| Discovery / Needs Analysis | **2** | Early |
| Proposal | **3** | Late |
| Negotiation | **4** | Late |
| Closed Won | Không áp rank | Trạng thái kết thúc |
| Closed Lost | Không áp rank | Trạng thái kết thúc |

**Không gán Closed Won = rank 5 để rồi tính là advancement bình thường.** Won/Lost là terminal outcome types, không phải một stage OPEN. Nếu pipeline thực tế cho phép đổi rank giữa các phiên bản, phải dùng **stage taxonomy có effective date/version**, không so rank mới với rank cũ mà thiếu mapping.

### Quy tắc phân nhóm duy nhất trong 14 ngày trước t0

1. **Reopened:** có ít nhất một transition hợp lệ Closed Lost → OPEN; nếu cùng kỳ cũng lùi/tiến stage, vẫn thuộc **Reopened**.
2. **Regressed:** không Reopened, có ít nhất một chuyển OPEN stage rank giảm.
3. **Advanced:** không Reopened/Regressed, có ít nhất một chuyển OPEN stage rank tăng.
4. **Unchanged:** không có các event nêu trên và history đã **COMPLETE**.

Vì precedence, một cơ hội tiến Qualified → Proposal rồi lùi Proposal → Discovery trong kỳ sẽ thuộc **Regressed**, dù stage cuối cao hơn rank ban đầu. Đây là **một chính sách phân loại đã công bố**, không phải định nghĩa duy nhất hợp lệ. Nếu business muốn đo **net rank change** hoặc **most recent transition**, phải xây KPI khác và không trộn kết quả.

Nếu thiếu nhật ký 14 ngày, ghi **UNKNOWN/INCOMPLETE**, không ép thành Unchanged. Nếu opp từng Won rồi bị đảo trạng thái vì correction, cần review audit thay vì tự coi “reopen từ won” là hành vi bán hàng thường gặp.

## 6. Bảng kết quả 30 ngày của bốn nhóm

| Tình trạng trong 14d trước t0 | OPEN ở t0 | **WON trong D0–D29** | **LOST trong D0–D29** | **Vẫn OPEN cuối D29** | **WON / tất cả tại t0** |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Unchanged** | **800** | **180** | **120** | **500** | **22,5%** |
| **Advanced** | **600** | **240** | **90** | **270** | **40%** |
| **Regressed** | **400** | **60** | **100** | **240** | **15%** |
| **Reopened** | **200** | **70** | **50** | **80** | **35%** |
| **Tổng** | **2.000** | **550** | **360** | **1.090** | **27,5%** |

Kiểm tra:

\[
800+600+400+200=2.000.
\]

\[
550+360+1.090=2.000,\qquad
180+240+60+70=550.
\]

Các hàng **loại trừ nhau** theo prior-history label; các cột trạng thái cuối **loại trừ nhau** theo chính sách tại cutoff. Một người có hai cơ hội vẫn có thể xuất hiện hai lần ở **opportunity-level analysis**: nếu các cơ hội cùng account phụ thuộc nhau, phần uncertainty phải xử lý clustering.

## 7. Ba mẫu số trả lời ba câu hỏi khác nhau

### 7.1. Xác suất thắng trong 30 ngày trên toàn cohort OPEN tại t0

\[
\widehat P(WON_{30})=\frac{550}{2.000}
=\boxed{27{,}5\%}.
\]

Đây là **primary của bài**. Cơ hội chưa kết thúc tại D29 **vẫn ở mẫu số** và đóng vai trò không WON trong **cửa sổ 30 ngày đã trưởng thành**. Chúng không được gọi là LOST.

### 7.2. Xác suất kết thúc bất kỳ trong 30 ngày

\[
\widehat P(CLOSED_{30})=\frac{550+360}{2.000}
=\frac{910}{2.000}
=\boxed{45{,}5\%}.
\]

Đây là xác suất ra khỏi trạng thái OPEN (Won hoặc Lost) trong horizon, **không** phải win probability.

### 7.3. Tỷ lệ thắng trong số các deal đã kết thúc

\[
\widehat P(WON\mid CLOSED_{\le30})
=\frac{550}{550+360}
=\frac{550}{910}
\approx\boxed{60{,}44\%}.
\]

Con số **60,44% không đồng nghĩa 27,5%**, vì nó **loại 1.090 cơ hội chưa kết thúc** khỏi mẫu số và điều kiện CLOSED có thể chịu ảnh hưởng stage/owner/chính sách. Nó hữu ích để đánh giá **chất lượng kết quả trong các deal đã quyết định**, nhưng không là xác suất WON trong 30 ngày của toàn pipeline ở t0.

**Tùy câu hỏi, “xác suất chốt” có thể ám chỉ kết thúc bất kỳ hoặc thắng.** Trong bài, “xác suất chốt thành công” luôn là **WON trong 30 ngày trên toàn opportunity OPEN tại t0**; báo cáo phải ghi rõ.

## 8. Win probability theo nhóm movement

| Nhóm | \(P(WON_{30})\) | \(P(CLOSED_{30})\) | \(P(WON\mid CLOSED_{30})\) |
| --- | ---: | ---: | ---: |
| **Unchanged** | 180/800 = **22,50%** | 300/800 = **37,50%** | 180/300 = **60,00%** |
| **Advanced** | 240/600 = **40,00%** | 330/600 = **55,00%** | 240/330 ≈ **72,73%** |
| **Regressed** | 60/400 = **15,00%** | 160/400 = **40,00%** | 60/160 = **37,50%** |
| **Reopened** | 70/200 = **35,00%** | 120/200 = **60,00%** | 70/120 ≈ **58,33%** |
| **Tổng** | 550/2.000 = **27,50%** | 910/2.000 = **45,50%** | 550/910 ≈ **60,44%** |

Nếu một dashboard chỉ báo “win rate sau reopening = 58,33%” trong số các cơ hội **đã đóng**, người đọc có thể tưởng rằng **58,33% của mọi cơ hội được mở lại** sẽ thắng trong 30 ngày. Primary thật là **35%**.

Trong thực tiễn, khi còn các opp OPEN ở cuối horizon, bài toán có thể cần **time-to-event/competing-risk**. Đừng chuyển OPEN thành LOST chỉ để đạt bảng 100% win/loss.

## 9. “Reopened thắng 35%” so với “không reopened thắng 26,67%” là gì?

Gộp ba nhóm không reopened:

\[
n_{\mathrm{not\ reopened}}
=800+600+400=1.800,
\]

\[
WON_{\mathrm{not\ reopened}}
=180+240+60=480.
\]

\[
\widehat p_R=\frac{70}{200}=\boxed{35\%},
\qquad
\widehat p_N=\frac{480}{1.800}
\approx\boxed{26{,}67\%}.
\]

**Chênh lệch thô (raw risk difference):**

\[
\widehat{RD}_{raw}
=0{,}35-\frac{480}{1.800}
\approx\boxed{+8{,}33\ \text{điểm phần trăm}}.
\]

**Tỷ số xác suất (risk ratio):**

\[
\widehat{RR}_{raw}
=\frac{0{,}35}{480/1.800}
=\boxed{1{,}3125}.
\]

Relative difference là **+31,25%**, nhưng đây chỉ là **tỷ lệ WON 30d ở hai nhóm lịch sử khác nhau**, không là “reopen làm xác suất thắng tăng 31,25%”. Có thể cùng tồn tại khác biệt stage, deal age, account type, amount, source lead, người phụ trách và điều kiện được cho phép reopen.

## 10. Một phép kiểm rất quan trọng: stage mix

Giả sử mỗi cơ hội được phân loại **Early** hoặc **Late** tại t0 (không dùng stage trong 30 ngày sau t0). Phân rã **đúng cùng 2.000 cơ hội**:

| Nhóm tại t0 | Stage tại t0 | Số cơ hội | WON D0–D29 | Tỷ lệ WON 30d |
| --- | --- | ---: | ---: | ---: |
| **Reopened** | **Early** | **40** | **4** | **10%** |
| **Reopened** | **Late** | **160** | **66** | **41,25%** |
| **Không reopened** | **Early** | **1.400** | **280** | **20%** |
| **Không reopened** | **Late** | **400** | **200** | **50%** |
| **Tổng** | — | **2.000** | **550** | **27,5%** |

Đối soát:

- Reopened có **40+160=200** opp và **4+66=70** WON.
- Non-reopened có **1.400+400=1.800** opp và **280+200=480** WON.
- Tổng Early có **1.440** opp; tổng Late có **560** opp.

**Trong từng stage**, nhóm reopened có win probability thấp hơn nhóm không reopened:

\[
\mathrm{Early:}\quad10\%<20\%,
\]

\[
\mathrm{Late:}\quad41{,}25\%<50\%.
\]

Nhưng ở bảng tổng, reopened thắng **35% > 26,67%**! Đây là tình huống minh họa **nghịch lý Simpson**: nhóm reopened tập trung **80% ở Late (160/200)**, trong khi non-reopened chỉ **22,22% ở Late (400/1.800)**. Stage có liên hệ mạnh với outcome nên sự khác biệt về cơ cấu có thể đảo chiều kết quả.

**Không kết luận reopening tốt từ chênh thô; cũng không kết luận reopening có hại từ chênh trong stage.** Vì “được mở lại” không được ngẫu nhiên phân bổ, cả hai cách so sánh là **associations**, chưa xác nhận causal effect.

## 11. Chuẩn hóa theo stage chung trước khi so sánh

Muốn hỏi “nếu hai nhóm có cùng tỷ trọng Early/Late của toàn cohort, tỷ lệ dự kiến từ các rate từng stage sẽ ra sao?”, dùng chuẩn hóa trực tiếp theo mix tại t0:

\[
w_E=1.440/2.000=\boxed{72\%},
\qquad
w_L=560/2.000=\boxed{28\%}.
\]

**Reopened, chuẩn hóa:**

\[
\widehat p_R^{std}
=0{,}72(0{,}10)+0{,}28(0{,}4125)
=\boxed{18{,}75\%}.
\]

**Không reopened, chuẩn hóa:**

\[
\widehat p_N^{std}
=0{,}72(0{,}20)+0{,}28(0{,}50)
=\boxed{28{,}40\%}.
\]

\[
\boxed{
\widehat{RD}_{std}
=18{,}75\%-28{,}40\%
=-9{,}65\ \text{điểm phần trăm}.
}
\]

Kết quả đã **đổi dấu** từ raw **+8,33 đpt** sang standardized **−9,65 đpt**. Phép tính không sửa tất cả confounding; nó **chỉ cân bằng giả định một biến Stage Early/Late** và đòi hỏi đủ số người ở mỗi strata (positivity) cùng các điều kiện thống kê nếu muốn suy rộng.

**Không được coi \(p_R^{std}\) là tỷ lệ thực quan sát 70/200**: đó là tỷ lệ **tái trọng số** theo mix chung. Số opp WON thật không thay đổi.

## 12. Vì sao không thể “gây tăng chốt” chỉ bằng sửa stage trong CRM?

Stage là một **tóm tắt thông tin về tiến độ thực**. Một nhân viên đặt nhãn Negotiation cho mọi cơ hội có thể khiến CRM hiển thị forecast probability cao hơn theo lookup table, nhưng **không làm khách hàng có nhu cầu mua hơn**.

Phân biệt rõ:

- **Phát hiện tín hiệu:** khách đã nhận proposal hoặc yêu cầu thương lượng → stage cập nhật; xác suất được ước lượng có thể thay đổi hợp lý.
- **Tác động thực:** hành động giải quyết blocker, tư vấn phù hợp, hỗ trợ pháp lý, cải thiện sản phẩm… có thể đổi xác suất chốt thật; cần kiểm chứng.
- **Chỉnh dữ liệu:** thao tác chuyển stage/đổi owner/đổi ngày kết thúc mà không có thay đổi nghiệp vụ, không được gọi là sales uplift.

Nếu target của đội sales là “tỷ lệ deal advance stage”, nhân viên có thể được khuyến khích chuyển stage quá sớm. Nên có guardrails về **stage quality, stage reversal, won/lost, forecast calibration và kinh tế thực** để tránh tối ưu nhầm chỉ số trung gian.

## 13. Kiểm tra thời gian: lookback và outcome phải tách nhau

Trong ví dụ:

- **17/09–30/09/2026:** Lịch sử thay đổi stage/reopening.
- **01/10/2026:** Khóa cohort OPEN và stage tại t0.
- **01/10–30/10/2026:** Quan sát WON/LOST/vẫn OPEN trong 30 ngày.
- **15/11/2026:** Snapshot giả định đã đối soát nguồn và điều chỉnh.

Nếu tại 31/10 mới xác định “deal đã advance stage trong tháng 10” rồi dùng chính kết quả thắng tháng 10 để báo “advance làm tăng xác suất thắng tháng 10”, ta đang **chọn exposure từ tương lai của prediction t0**. Một deal thắng ngày 03/10 không có cơ hội tích lũy stage movements sau đó; deal vẫn OPEN đủ 30 ngày có nhiều thời gian để chuyển stage hơn.

**Không so đơn giản “từng đổi stage trong follow-up” với “không đổi stage” như hai nhóm xác định tại t0.** Có nguy cơ **immortal-time/guarantee-time bias** và reverse causation. Cần fixed landmark sau một khoảng quan sát đã chốt, hoặc mô hình **time-varying state/risk set** nếu mục đích là cập nhật dự báo trong quá trình deal vận động.

## 14. Các đại lượng khác nhau cần tên khác nhau trên dashboard

| Tên đề xuất | Công thức/định nghĩa | Tránh nhầm |
| --- | --- | --- |
| **WON-in-30d rate** | N WON tới D29 / N OPEN tại t0 | Không phải win rate chỉ trên deal đã đóng |
| **Closed-in-30d rate** | N WON+LOST / N OPEN tại t0 | Không nói kết quả tốt hay xấu |
| **Win among decided** | N WON/(N WON+LOST) | Conditioning on CLOSED |
| **Reopen share** | N reopened trong lookback/N OPEN tại t0 | Không là tỷ lệ reopen của mọi lost opportunities |
| **Advance share** | N advanced theo precedence/N OPEN tại t0 | Không là causal effect của advancing |
| **Stage-specific WON rate** | N WON trong từng stage/movement / eligible ở cùng stratum | Có thể nhiều confounders khác |
| **Standardized WON rate** | Trung bình rates theo reference stage weights | Số **ước lượng chuẩn hóa**, không phải counts thật |
| **Forecast calibration** | Predicted vs observed trên matured cohort | Không lấy model p làm ground truth |
| **Pipeline expected won value** | Tổng amount × P(WON trong horizon) đã kiểm định | Không là doanh thu kế toán chắc chắn |
| **Causal policy lift** | Chênh outcome dưới chính sách T/C hợp lệ | Cần counterfactual và thiết kế đánh giá |

Mọi tỷ lệ phải đi kèm **horizon, mẫu số, unit và stage snapshot time**. “Win rate reopened 35%” mà không có “within 30 days among open-at-t0 reopened-in-lookback opportunities” là thiếu định nghĩa.

## 15. Độ bất định của chênh lệch reopened và không reopened

Một bảng tỷ lệ cần báo **kích thước mẫu** và mức bất định. Trong tình huống rất đơn giản, coi mỗi cơ hội là một đơn vị Bernoulli độc lập, follow-up đã đủ và không có điều chỉnh phức tạp:

\[
\widehat p_R=0{,}35,\quad n_R=200,
\quad \widehat p_N=\frac{480}{1.800},\quad n_N=1.800.
\]

Sai số chuẩn của **chênh tỷ lệ thô**:

\[
SE(\widehat{RD}_{raw})
=\sqrt{
\frac{0{,}35(0{,}65)}{200}
+\frac{(480/1.800)(1-480/1.800)}{1.800}
}
\approx\boxed{0{,}03530}.
\]

Khoảng Wald 95% xấp xỉ:

\[
0{,}083333\pm1{,}96(0{,}03530)
\approx\boxed{[0{,}01414;\ 0{,}15252]}.
\]

Tương đương **+1,41 tới +15,25 điểm phần trăm**. Khoảng này là **uncertainty lấy mẫu của chênh thô dưới giả định độc lập**; nó **không điều chỉnh stage mix hay confounding**. Bài đã có ví dụ ngay trên cùng dữ liệu mà chênh chuẩn hóa theo stage **đổi dấu**.

Nếu một account có nhiều cơ hội, cơ hội cùng seller/territory có thể tương quan, hoặc data lấy theo chi nhánh, cần suy luận theo **cluster/thiết kế mẫu**. Đừng coi 2.000 opportunity luôn là 2.000 quan sát độc lập.

**Khoảng tin cậy hẹp không sửa được sai số định nghĩa.** Nếu reopen events bị thiếu hoặc stage bị sửa hậu kỳ, CI thống kê có thể rất “đẹp” nhưng vẫn trả lời sai câu hỏi.

## 16. Vì sao cohort đang OPEN khác cohort từng LOST?

Tập 200 reopened tại t0 chỉ bao gồm các deal đã **mở lại thành công trước t0** và **vẫn còn OPEN tại t0**. Đó là nhóm **đã vượt qua quá trình chọn lọc**.

Ba câu hỏi sau cần ba mẫu số:

| Câu hỏi | Cohort đúng | Đại lượng |
| --- | --- | --- |
| **Deal OPEN sau khi reopen có thắng trong 30d không?** | Reopened, đang OPEN tại t0 | WON/200 = **35%** trong ví dụ |
| **Bao nhiêu deal Closed Lost được mở lại?** | **Tất cả eligible Closed Lost tại một t0 riêng** | Reopened within horizon / lost-eligible population |
| **Thử chính sách hỗ trợ tái mở có cải thiện doanh thu?** | Tập đủ điều kiện hỗ trợ **trước khi thực thi chính sách**, randomize T/C | Incremental WON/revenue theo assignment |

Không dùng \(200\) cơ hội đã reopen làm **mẫu số** để tính “reopen rate từ lost”, vì nó bỏ qua tất cả những cơ hội lost **không được mở lại**. Không tính “hiệu quả nhân viên hồi sinh deal” từ riêng các trường hợp hồi sinh được; đó là **selection on success of a prior step**.

## 17. Tỷ lệ chốt theo ngày và competing risks

WON, LOST và vẫn OPEN **không** là ba giá trị thay thế hoàn toàn nhau khi người dùng hỏi về thời gian đến kết thúc.

Tại ngày \(d\), một cơ hội vẫn có thể:

- Chuyển từ OPEN → WON.
- Chuyển từ OPEN → LOST.
- Tiếp tục OPEN.
- Có các correction/reopen theo policy, nếu hệ thống cho phép.

Với mô hình **có hai kết cục kết thúc cạnh tranh** trong một chu kỳ chuẩn hóa, ta có thể ước lượng:

\[
F_W(d)=P(T_{\mathrm{WON}}\le d,\ \text{WON trước LOST}),
\]

\[
F_L(d)=P(T_{\mathrm{LOST}}\le d,\ \text{LOST trước WON}).
\]

Ở cohort đã đủ 30 ngày, tỷ lệ **WON 27,5%** và **LOST 18%** là các xác suất tích lũy thô tại cutoff theo dữ liệu tổng hợp. Nếu dữ liệu được vào cohort rải rác, có censoring hoặc nhiều vòng reopen, phải mô hình hóa **risk sets và multi-state process** phù hợp. Không tự dùng \(1-\mathrm{Kaplan\!-\!Meier}\) của WON khi coi LOST là censor không thông tin: LOST có thể là **competing event**, dẫn tới cách diễn giải khác.

Để nghiên cứu khung thời gian 7/14/30/60 ngày, cần tính từ **cùng anchor của từng cơ hội**, báo maturity theo horizon và bảo đảm số deal đủ follow-up.

## 18. Các mô hình thời gian có thể cập nhật xác suất theo stage

Nếu mục đích là “mỗi sáng dự báo liệu cơ hội sẽ WON trong 30 ngày tiếp theo”, lựa chọn tự nhiên là **landmark prediction**:

1. Chọn các mốc dự báo có lịch sử tới chính mốc đó, ví dụ ngày đầu mỗi tuần.
2. Tại mỗi landmark lấy các cơ hội vẫn ở **risk set hợp lệ** (thường OPEN).
3. Tính feature stage, age, amount, prior reopen, history of regressions **tới trước landmark**.
4. Đo WON trong 30 ngày **từ landmark**, không từ một t0 cũ.
5. Giữ việc train/test theo thời gian và xử lý cùng cơ hội xuất hiện ở nhiều landmarks.

Nếu muốn nghiên cứu **hazard của thay đổi trạng thái**, có thể dùng:

- **Discrete-time hazard** với một dòng opportunity-day/week trong thời gian at risk.
- **Cause-specific hazards** cho WON và LOST, với competing risks.
- **Multi-state modeling** khi CLOSED_LOST có thể quay lại OPEN nhiều lần.
- **Time-varying Cox-type models**, nếu assumptions và definition phù hợp.

Một stage mới có thể tạo update forecast vì nó mang **thông tin mới đã quan sát**. Điều đó **không** chứng minh chỉ thay nhãn stage mà không đổi hành vi sẽ tạo hiệu ứng kinh doanh.

## 19. Multi-state process: CLOSED_LOST không phải lúc nào cũng hấp thụ vĩnh viễn

Một sơ đồ hợp đồng trạng thái đơn giản:

~~~mermaid
flowchart TD
    Q["OPEN: Qualified / Discovery"] --> P["OPEN: Proposal / Negotiation"]
    P --> Q
    Q --> L["CLOSED_LOST"]
    P --> L
    Q --> W["CLOSED_WON"]
    P --> W
    L --> R["REOPEN event được kiểm toán"]
    R --> Q
    R --> P
~~~

Trong mô hình đơn giản hóa, **CLOSED_WON là trạng thái kết thúc**; correction sau WON cần được ghi và đối soát, không thể tự động tạo “deal đã thắng nhiều lần”. CLOSED_LOST có thể có một hoặc nhiều lần reopen theo chính sách. Khi phân tích:

- Lịch sử **vào–ra OPEN** ảnh hưởng số ngày mỗi opportunity ở risk set.
- Số lần reopen có thể là feature trước landmark, nhưng phải xem có đủ lịch sử hay không.
- Nếu CRM tạo **opportunity_id mới** thay vì reopen ID cũ, cần chính sách liên kết “duplicate/replacement”, không gộp tùy ý.
- Reopen hợp lệ từ LOST cần timestamp và lý do; không nhầm thao tác sửa sai trạng thái hoặc data migration.
- Không đếm một opportunity được WON hai lần chỉ vì lifecycle events có retry.

Để đo probability WON **trong 30d của những deal OPEN tại t0**, bài chọn **kết quả hợp lệ tại cutoff** trên cùng opportunity_id. Mọi reversal/correction được xử lý trước khi chốt bảng; trong sản xuất cần một event-state contract rõ hơn tùy CRM.

## 20. Forecast theo stage phải được kiểm định, không lấy xác suất CRM làm sự thật

Giả sử một mô hình cố định từ **các cohort lịch sử độc lập** dự báo:

| Stage family tại t0 | \(P(WON_{30})\) giả định từ lịch sử |
| --- | ---: |
| **Early** | **20%** |
| **Late** | **50%** |

Không được **ước lượng** hai xác suất này từ future label của chính cohort 2.000 rồi giả vờ dự báo trước t0. Ta coi chúng là **rule forecast đã khóa trước 01/10** để minh họa kiểm định ngoài kỳ.

Ở cohort hiện tại có **1.440 Early** và **560 Late**, số WON kỳ vọng:

\[
\widehat W_{\mathrm{forecast}}
=1.440(0{,}20)+560(0{,}50)
=288+280
=\boxed{568}.
\]

Quan sát thực trong D0–D29 chỉ **550 WON**; sai lệch forecast là:

\[
\mathrm{ForecastError}
=550-568=\boxed{-18\ \text{WON opportunities}}.
\]

Nếu định nghĩa **bias = prediction − actual**, thì bias là **+18**. Hai cách đánh dấu ngược nhau; báo cáo phải nêu công thức.

Riêng reopened: 40 Early + 160 Late cho số forecast:

\[
40(0{,}20)+160(0{,}50)=\boxed{88},
\]

trong khi thực tế có **70 WON**, tức **model stage-only dự đoán cao hơn quan sát 18 cơ hội** ở nhóm reopened. Non-reopened được dự đoán \(1.400(0{,}20)+400(0{,}50)=480\), trùng **480 WON** quan sát trong ví dụ. Đó là một kiểm tra calibration theo subgroup, **không** khẳng định mô hình stage-only đã đúng cho mọi khách hàng hoặc mọi tháng.

## 21. Dự báo pipeline value: xác suất nhân amount với hợp đồng đơn vị phù hợp

Ví dụ mỗi opportunity có **contract amount 20 triệu VNĐ**, định nghĩa là **giá trị hợp đồng thắng (booked contract value)**, không phải revenue recognized kỳ này. Số lượng đã thắng thực trong D0–D29 là 550:

\[
\mathrm{ObservedWonContractValue}
=550\times20.000.000
=\boxed{11.000.000.000\ \mathrm{VNĐ}}.
\]

Forecast từ stage probabilities:

\[
\widehat{\mathrm{ExpectedWonContractValue}}
=568\times20.000.000
=\boxed{11.360.000.000\ \mathrm{VNĐ}}.
\]

Sai lệch kỳ vọng (forecast − actual) theo hợp đồng:

\[
11{,}36-11{,}00=\boxed{0{,}36\ \text{tỷ VNĐ}},
\]

tương đương **360 triệu VNĐ dự báo cao hơn kết quả** trong cohort giả định.

**Giới hạn của phép nhân amount × probability:** Nếu giá trị hợp đồng thắng có thể thay đổi khi đàm phán, bị giảm scope, hoàn tiền hoặc được ghi nhận doanh thu trải nhiều tháng, thì cần mô hình **expected realized amount/recognized revenue** tương ứng. Weighted pipeline theo amount × P(WON) **không tự là doanh thu hạch toán**.

Không cộng giá trị deal LOST hoặc OPEN vào “đã chốt” chỉ vì weighted pipeline có dự báo dương. Forecast cần đi kèm **as-of, horizon, stage/score version và uncertainty**.

## 22. Kiểm tra calibration của xác suất chốt

Một mô hình hiển thị “40%” có ý nghĩa xác suất khi, xét nhiều cơ hội giống nhau ở mức score đó và **cùng horizon**, tần suất WON thực tương ứng gần 40% (trên dữ liệu ngoài mẫu, với sai số được lượng hóa). Nên kiểm tra:

- **Calibration-in-the-large:** số WON kỳ vọng so với số WON thực trên cohort.
- **Calibration theo buckets:** các nhóm score 0–10%, 10–20%, … có observed rate tương ứng?
- **Calibration theo stage/segment:** reopening, regression, owner, kênh và market có over/underprediction khác không?
- **Brier score:** mean của \((y_i-\widehat p_i)^2\), cần so với benchmark.
- **Log loss:** đánh giá xác suất, đặc biệt phạt overconfidence; cần clip hợp lệ khi gần 0/1.
- **Discrimination:** ranking/AUC nếu muốn ưu tiên deal, nhưng AUC tốt không đồng nghĩa score đã calibrated.
- **Out-of-time validation:** so theo các tháng t0 khác nhau, vì pipeline, chính sách và thị trường đổi.

Trong ví dụ stage-only rule tổng thể dự báo 568 so thực 550, nhưng bias tập trung ở reopened. **Một forecast nhìn khá đúng tổng thể có thể sai mạnh trên subgroup quan trọng.**

Không dùng các tỷ lệ WON tính sau 30 ngày làm xác suất CRM ở ngày t0 **trừ khi đã huấn luyện trên historical training periods và kiểm định ngoài kỳ**.

## 23. Độ bất định của probability forecast và phân khúc nhỏ

Các nhóm có N khác nhau:

- Reopened Early: **4 WON / 40** (10%).
- Reopened Late: **66 WON / 160** (41,25%).
- Non-reopened Early: **280 / 1.400** (20%).
- Non-reopened Late: **200 / 400** (50%).

Tỷ lệ 10% từ **40 opp** kém ổn định hơn 20% từ **1.400 opp**. Một chuyển đổi của nhóm 40 làm tỷ lệ đổi **2,5 điểm phần trăm**, trong khi một chuyển đổi của nhóm 1.400 chỉ đổi khoảng **0,071 điểm phần trăm**.

Khi phân tích rất nhiều stage/owner/geo:

1. Báo **n, events, rate và interval** theo từng ô.
2. Đặt ngưỡng privacy và tính ổn định; không xếp hạng nhân viên dựa trên vài deal.
3. Cân nhắc **regularization/partial pooling** hoặc hierarchical models đã được kiểm định ngoài mẫu.
4. Không chọn cắt ngưỡng stage/owner theo cell có tỷ lệ đẹp nhất rồi báo như kết quả xác nhận.
5. Nếu có nhiều kiểm định, xác định phân tích **tiền định hay thăm dò**, tránh cherry-pick.

Các interval theo cell cũng phụ thuộc account/seller clustering và định nghĩa cohort; không dùng cùng một công thức iid cho mọi trường hợp.

## 24. Những yếu tố có thể gây confounding khi so reopened với deal khác

| Biến trước t0 | Cơ chế liên quan reopen và WON | Gợi ý kiểm tra |
| --- | --- | --- |
| **Stage tại t0** | Deal late có tín hiệu quyết định sắp xảy ra | Stratify/standardize như ví dụ Simpson |
| **Deal age** | Deal lâu có thể có lịch sử thất bại hoặc đàm phán dài | Kiểm tra age distribution, nonlinear effects |
| **Số lần đã reopen** | Deal được tái kích hoạt nhiều lần có thể khó đóng | Feature có sẵn trước t0, risk-set logic |
| **Contract amount** | Deal lớn có quy trình phê duyệt lâu | Calibrate theo size, weighted value |
| **Source của lead** | Inbound/referral khác outbound về ý định mua | So phân phối nguồn trước t0 |
| **Industry/market** | Chu kỳ mua và nhu cầu khác | Time/geographic comparability |
| **Seller/owner/team** | Phân công deal không ngẫu nhiên, sales process khác | Cluster, kiểm tra handoff và selection |
| **Discount/offer đã phê duyệt** | Khuyến mãi có thể làm deal tái mở, tác động margin | Đo net contribution, không chỉ WON |
| **Chất lượng dữ liệu** | Một nhóm dùng CRM mới log nhiều transitions hơn | Source version/completeness QA |
| **Thời điểm cuối quý** | Nhân viên đẩy deal qua stage, hành vi cuối kỳ | Seasonality và quota effects |

Stage mix chỉ là **một** phần confounding. Nếu team muốn nói “reopening làm tăng xác suất thắng”, phải đo **can thiệp thực sự có thể thực hiện**, không chỉ điều chỉnh hồi quy cho vài biến rồi coi result causal.

## 25. Quan sát khác biệt không đồng nghĩa hiệu quả của chiến lược chăm sóc

Một cơ hội có thể được mở lại vì khách hàng **chủ động quay lại với nhu cầu thật**. Nhân viên sales cập nhật stage sau khi nhận tín hiệu đó. Nguyên nhân của sự tái mở (nhu cầu mới) đồng thời làm tăng khả năng WON.

Ví dụ sơ đồ:

~~~mermaid
flowchart LR
    I["Ý định mua/điều kiện khách thay đổi"] --> R["Có reopen hoặc advance"]
    I --> W["WON trong 30 ngày"]
    F["Chiến lược follow-up của sales"] --> R
    F --> W
~~~

Đường **R ← Ý định mua → WON** tạo liên hệ ngay cả khi hành động sửa trạng thái trên CRM không làm tăng cơ hội. Một chiến lược follow-up thật sự có thể tạo ảnh hưởng, nhưng cần so **được gán chính sách T** với **được gán C** trên những người đủ điều kiện trước khi tương tác.

**Không randomize “trạng thái” bằng cách ép CRM đổi label.** Nên randomize **chính sách hành động** nếu phù hợp, ví dụ lời nhắc/đào tạo/ưu tiên chăm sóc với guardrails, rồi đo WON và contribution.

## 26. Thiết kế A/B cho chiến lược chăm sóc cơ hội từng bị lost

Nếu doanh nghiệp muốn kiểm tra “quy trình follow-up mới có tăng xác suất chốt của lost opportunities không?”:

1. **Chốt eligible lost opportunities** tại t0 (một cohort **khác** cohort 2.000 OPEN của bài chính).
2. Randomize theo opportunity/account/team tùy nguy cơ spillover và phân bổ nhân viên.
3. T là chính sách follow-up mới, C là chính sách nền/đối chứng được phép và an toàn.
4. Giữ một opportunity đúng một arm; chặn trùng channel/action có thể làm contamination.
5. Đo **reopen rate** làm mediator/secondary, nhưng primary business nên là **WON/contract value/net contribution** trong horizon đủ dài.
6. Phân tích **intent-to-treat (ITT)** theo toàn bộ cơ hội được phân bổ, gồm cơ hội không nhận follow-up hoặc không reopen.
7. Báo difference in outcome, SE/CI theo randomization unit, spend/cost và guardrails: complaint, discount, customer harm, re-open churn.
8. Nếu người mua trong cùng account có nhiều opportunities, thiết kế cần xét **account-level interference** và cluster.

**Không chỉ lấy cơ hội đã được mở lại trong T để so với cơ hội không mở lại trong C**: reopened là một kết quả sau treatment, điều kiện lọc phá cân bằng ngẫu nhiên. Nếu muốn hiệu ứng “ở nhóm thật sự tuân thủ/tiếp xúc”, cần giả định và phân tích riêng, không thay ITT.

## 27. Không randomize được thì phân tích quan sát có giới hạn gì?

Các lựa chọn, khi dữ liệu đủ:

- **Matched/weighted cohort** trên feature **đo trước thời điểm chính sách**, kiểm tra overlap và balance; vẫn giả định không có unmeasured confounding.
- **Difference-in-differences (DiD)** nếu có nhóm đối chứng và nhiều kỳ trước/sau; cần giả định xu hướng song song nếu không có chính sách, không có shock đồng thời khác biệt.
- **Interrupted time series** nếu can thiệp toàn tổ chức; kiểm tra seasonality, quota cycle, thay đổi CRM và sản phẩm cùng thời điểm.
- **Regression discontinuity** nếu phân bổ hỗ trợ có ngưỡng rule rõ và không bị thao túng.
- **Multi-state/hazard models** để dự báo chứ không nhất thiết ước lượng causal effect, nếu dữ liệu thời điểm đủ.

Mọi phương pháp quan sát có **assumptions** khó kiểm chứng hoàn toàn. Một hồi quy logistic thêm Stage và Deal Age có thể cho association đã điều chỉnh, nhưng không chứng minh reopen làm thay đổi WON vì còn intent, seller actions, price, lost reason và selection.

Nếu điều kiện causal chưa đủ, nói rõ kết luận là **liên hệ có điều kiện hoặc khả năng dự báo**, không đổi nhãn thành “tác động của reopening”.

## 28. Data contract và kiểm tra lineage cho opportunity history

| Nguồn | Grain/khóa | Rủi ro cần QA |
| --- | --- | --- |
| **Opportunity entity** | opportunity_id + version | Duplicates, deleted/merged opp, account mapping |
| **Status transition log** | opportunity_id + transition_id | Duplicate retries, out-of-order, missing corrections |
| **Stage transition log** | opportunity_id + event_id | Stage taxonomy version/rank, migration |
| **Opportunity snapshot** | opportunity_id + as_of_timestamp | Một opp nhiều snapshot, dùng sai ngày |
| **Account/owner mapping** | account_id, seller/team as-of | Reassignment, account merge, clustering |
| **Amount/currency** | opportunity_id + amount_version | Scale, FX, discounts, scope changes |
| **Closed Won business fact** | opportunity_id + audited state | Correction, reopen after lost, invalid won |
| **Booked/recognized revenue ledger** | contract/line-item/period | Booked value ≠ recognized revenue/cash |
| **Source completeness** | source, period, pipeline, watermark | Missing events bị hiểu Unchanged |
| **Experiment assignment nếu có** | experiment_id + randomization unit | Cross-arm leakage, SRM, outcome missingness |

Mỗi transition cần có **occurred_at** và **recorded_at/ingested_at**, tác nhân tạo, from_state/to_state, stage version và nguồn. Để trả lời “đã biết gì tại t0”, phải tránh dùng event **xảy ra trước t0 nhưng chỉ được nhập nhiều ngày sau t0** nếu hệ thống scoring lúc t0 không thể nhìn thấy. Với retrospective data-quality analysis có thể dùng late corrected history, nhưng phải nêu rằng **khả năng triển khai tại t0** của forecast khác.

Không gộp opportunity với account/contact/line items 1-n rồi **COUNT(*)** và nghĩ đó là số cơ hội. Giữ một opportunity-level label trước khi join các bảng phát sinh nhiều dòng.

## 29. Maturity, censoring và “không có log” là ba chuyện khác nhau

| Tình trạng | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **MATURED + COMPLETE** | Deal OPEN tại 01/10, nguồn tới 31/10 đủ | Đánh giá WON/LOST/OPEN tại cutoff |
| **IMMATURE** | Deal vào cohort 25/10, snapshot 01/11 mới 7 ngày | Không gọi no-WON full 30d |
| **MATURED + INCOMPLETE** | 30 ngày đã qua nhưng stage/status log mất tuần 3 | UNKNOWN/backfill, không tự ghi OPEN |
| **LATE TRANSITION** | WON event 15/10 đến warehouse 05/11 | Đối soát occurred_at, restate hợp lệ |
| **ID MERGED / DUPLICATE** | Cùng deal tạo hai opp IDs hoặc merge sau t0 | Crosswalk as-of và policy dedup |
| **CORRECTION** | WON event bị đảo vì nhập sai hoặc invalid contract | Dùng outcome domain đã audit theo policy |

Nếu một nguồn không đủ, “không thấy WON event” **không tự là không WON**. Tương tự, nếu stage change log thiếu, “không thấy thay đổi” **không tự là Unchanged**. Dashboard nên báo tỷ lệ **UNKNOWN/missingness theo movement, owner và source**, bởi missingness có thể không ngẫu nhiên.

Với 2.000 cơ hội giả định, bài coi **mọi nguồn đủ**. Dữ liệu thật phải kiểm tra trước khi dùng bảng để đánh giá đội sales.

## 30. Khi thay đổi stage xảy ra nhiều lần, nên đo gì ngoài nhãn ưu tiên?

Một nhãn như Regressed giữ mọi deal có ít nhất một lần lùi, nhưng có thể che:

- Số lần chuyển stage trong 14 ngày.
- Thời gian **dwell** tại từng stage.
- Khoảng cách từ lần reopen gần nhất tới t0.
- Net rank change từ đầu đến cuối window.
- Cả số lần advance và regression, không chỉ một nhãn.
- Lý do stage change: khách xác nhận yêu cầu, thiếu tài liệu, đổi owner, migration.
- Số lần closed-lost → open trong toàn lịch sử.

Đây là các **feature dự báo tiềm năng** nếu đều có tại prediction time. Không nên lập tức đưa tất cả vào model: phải kiểm tra validity, correlations, leakage, nhãn không ổn định và khả năng giải thích.

**Bản chất câu hỏi cũng khác nhau:**

| Câu hỏi | Cách phân tích phù hợp |
| --- | --- |
| Cơ hội đã regress trong 14 ngày có tỷ lệ WON 30d thế nào? | Fixed landmark cohort như bài chính |
| Sau mỗi lần advance, hazard WON thay đổi ra sao? | Time-varying multi-state/hazard với at-risk logic |
| Follow-up policy có làm tăng chốt không? | Randomized experiment hoặc causal design |
| Stage nào dự báo doanh số hợp đồng tháng tới tốt nhất? | Out-of-time calibration với amount và horizon |

Đừng dùng kết quả của một thiết kế để khẳng định một câu hỏi khác.

## 31. Python — dựng bảng opportunity-level tương đương cho 2.000 cơ hội

Code sau dùng **pandas** và **NumPy**. Nó tạo dữ liệu **tổng hợp cố định**, gán status theo số lượng minh họa; **không mô phỏng thí nghiệm ngẫu nhiên** và **không chạy trong bước biên soạn Knowledge**.

Để có thể kiểm tra Simpson ở mức từng opportunity, ta chia tiếp mỗi movement group theo stage tại t0. Tổng WON/LOST/OPEN của mọi ô khớp bảng chính ở mục 6.

~~~python
import numpy as np
import pandas as pd

# (movement, stage at t0, n, WON, LOST).
# OPEN cuối kỳ = n - WON - LOST.
cells = [
    ("Unchanged", "Early", 700, 120, 100),
    ("Unchanged", "Late",  100,  60,  20),
    ("Advanced",  "Early", 400, 120,  60),
    ("Advanced",  "Late",  200, 120,  30),
    ("Regressed", "Early", 300,  40,  85),
    ("Regressed", "Late",  100,  20,  15),
    ("Reopened",  "Early",  40,   4,  12),
    ("Reopened",  "Late",  160,  66,  38),
]

records = []
for movement, stage, n, won, lost in cells:
    assert 0 <= won + lost <= n
    labels = (
        ["WON"] * won
        + ["LOST"] * lost
        + ["OPEN"] * (n - won - lost)
    )
    for outcome in labels:
        records.append({
            "opportunity_id": f"OPP-{len(records)+1:05d}",
            "movement": movement,
            "stage_t0": stage,
            "outcome_d30": outcome,
            "contract_amount_vnd": 20_000_000,
        })

deals = pd.DataFrame(records)
assert len(deals) == 2_000
assert deals["opportunity_id"].is_unique
assert set(deals["stage_t0"]) == {"Early", "Late"}
assert set(deals["outcome_d30"]) == {"WON", "LOST", "OPEN"}

movement_order = [
    "Unchanged", "Advanced", "Regressed", "Reopened"
]
tab = deals.groupby("movement").agg(
    n=("opportunity_id", "size"),
    won=("outcome_d30", lambda x: (x == "WON").sum()),
    lost=("outcome_d30", lambda x: (x == "LOST").sum()),
    open_end=("outcome_d30", lambda x: (x == "OPEN").sum()),
).reindex(movement_order)

assert tab["n"].tolist() == [800, 600, 400, 200]
assert tab["won"].tolist() == [180, 240, 60, 70]
assert tab["lost"].tolist() == [120, 90, 100, 50]
assert tab["open_end"].tolist() == [500, 270, 240, 80]
assert tab["won"].sum() == 550
assert tab["lost"].sum() == 360
assert tab["open_end"].sum() == 1090
assert tab.sum(axis=1).tolist() == [
    1600, 1200, 800, 400
]  # Each row sums n+WON+LOST+OPEN = 2n.

tab["won_30d_rate"] = tab["won"] / tab["n"]
tab["closed_30d_rate"] = (
    (tab["won"] + tab["lost"]) / tab["n"]
)
tab["win_among_decided"] = (
    tab["won"] / (tab["won"] + tab["lost"])
)
assert np.allclose(
    tab["won_30d_rate"], [.225, .4, .15, .35]
)
assert np.isclose(550/2000, .275)
assert np.isclose(910/2000, .455)
assert np.isclose(550/910, .6043956043956044)
print(tab)
~~~

**Chú ý:** Dòng assert tổng hàng bằng **2n** là phép kiểm do bảng gồm bốn cột n/WON/LOST/OPEN; không có nghĩa mỗi opportunity thật được đếm hai lần. Nếu muốn check partition trực tiếp, kiểm tra \(\mathrm{WON}+\mathrm{LOST}+\mathrm{OPEN}=\mathrm n\) theo từng hàng.

Các nhãn được tạo có chủ đích để minh họa, không đại diện sự phân phối thực trên một CRM. Code có thể dùng để tập kiểm tra **grain, totals, status labels và rate denominators**.

## 32. Python — chênh lệch thô, nghịch lý Simpson và chuẩn hóa theo stage

Đoạn code tiếp nối **deals** ở mục 31:

~~~python
import numpy as np
import pandas as pd

deals["is_reopened"] = deals["movement"].eq("Reopened")
deals["won_30d"] = deals["outcome_d30"].eq("WON")

raw = deals.groupby("is_reopened").agg(
    n=("opportunity_id", "size"),
    won=("won_30d", "sum"),
)
p_r = raw.loc[True, "won"] / raw.loc[True, "n"]
p_n = raw.loc[False, "won"] / raw.loc[False, "n"]
rd_raw = p_r - p_n
rr_raw = p_r / p_n
se_rd = np.sqrt(
    p_r * (1-p_r) / raw.loc[True, "n"]
    + p_n * (1-p_n) / raw.loc[False, "n"]
)
ci_rd_raw = rd_raw + np.array([-1.96, 1.96])*se_rd

assert np.isclose(p_r, .35)
assert np.isclose(p_n, 480/1800)
assert np.isclose(rd_raw, 1/12)  # +8.333 pp.
assert np.isclose(rr_raw, 1.3125)
assert np.isclose(se_rd, .03530073618649676)
assert np.allclose(
    ci_rd_raw, [.014143890408, .152522776259]
)

# Rates in each (reopened, stage) cell.
strata = deals.groupby(
    ["is_reopened", "stage_t0"]
).agg(
    n=("opportunity_id", "size"),
    won=("won_30d", "sum"),
)
strata["rate"] = strata["won"] / strata["n"]
rates = strata["rate"].unstack("stage_t0").reindex(
    columns=["Early", "Late"]
)
weights = (
    deals["stage_t0"].value_counts(normalize=True)
    .reindex(["Early", "Late"])
)
std = rates.mul(weights, axis=1).sum(axis=1)
rd_standardized = std.loc[True] - std.loc[False]

assert np.isclose(weights["Early"], .72)
assert np.isclose(weights["Late"], .28)
assert np.isclose(rates.loc[True, "Early"], .10)
assert np.isclose(rates.loc[False, "Early"], .20)
assert np.isclose(rates.loc[True, "Late"], .4125)
assert np.isclose(rates.loc[False, "Late"], .50)
assert np.isclose(std.loc[True], .1875)
assert np.isclose(std.loc[False], .284)
assert np.isclose(rd_standardized, -.0965)

print("Raw RD/CI:", rd_raw, ci_rd_raw)
print("Stage rates:", rates)
print("Reference stage mix:", weights)
print("Stage-standardized rates:", std)
print("Standardized difference:", rd_standardized)
~~~

**Điều cần giữ trong report:** Raw RD = **+8,33 đpt**, standardized RD = **−9,65 đpt**; **không** gọi số âm là causal harm của reopening. Chuẩn hóa chỉ kiểm soát một yếu tố mix đã thấy. Vì reopened không random, vẫn có lựa chọn do seller, intent, deal age và nhiều biến khác.

## 33. Python — forecast won value và kiểm tra calibration ngoài kỳ

Giả định một **mô hình stage-only đã được fit từ các cohort lịch sử độc lập** với xác suất WON 30d là Early20%, Late50%. Đoạn minh họa chỉ dùng cohort 2.000 opp làm **test set**, không train lại probabilities từ label của test set.

~~~python
import numpy as np

prior_stage_prob = {
    "Early": .20,
    "Late": .50,
}
deals["p_won30_stage_model"] = (
    deals["stage_t0"].map(prior_stage_prob)
)
assert deals["p_won30_stage_model"].notna().all()

expected_won = float(deals["p_won30_stage_model"].sum())
actual_won = int(deals["won_30d"].sum())

expected_contract_value = float(
    (deals["contract_amount_vnd"]
     * deals["p_won30_stage_model"]).sum()
)
actual_won_contract_value = int(
    deals.loc[
        deals["won_30d"], "contract_amount_vnd"
    ].sum()
)

assert np.isclose(expected_won, 568)
assert actual_won == 550
assert np.isclose(
    expected_contract_value, 11_360_000_000
)
assert actual_won_contract_value == 11_000_000_000
assert np.isclose(
    expected_contract_value - actual_won_contract_value,
    360_000_000
)

group_forecast = deals.groupby("is_reopened").agg(
    n=("opportunity_id", "size"),
    predicted_won=("p_won30_stage_model", "sum"),
    observed_won=("won_30d", "sum"),
)
assert np.isclose(
    group_forecast.loc[True, "predicted_won"], 88
)
assert group_forecast.loc[True, "observed_won"] == 70
assert np.isclose(
    group_forecast.loc[False, "predicted_won"], 480
)
assert group_forecast.loc[False, "observed_won"] == 480

binary_y = deals["won_30d"].astype(float)
pred = deals["p_won30_stage_model"]
brier = float(((binary_y - pred)**2).mean())
assert np.isclose(brier, .184)

print(group_forecast)
print({
    "expected_won": expected_won,
    "actual_won": actual_won,
    "forecast_minus_actual_won": expected_won - actual_won,
    "expected_contract_value_vnd": expected_contract_value,
    "actual_won_contract_value_vnd": actual_won_contract_value,
    "brier_score_test_set": brier,
})
~~~

**Brier = 0,184** trong bộ synthetic không có nghĩa mô hình calibrated trên doanh nghiệp thực. Để kiểm tra một model thật, cần so Brier/calibration với benchmark trên nhiều matured cohorts, kiểm soát leakage và drift. **Won contract value không tự là recognized revenue**.

## 34. Python — QA thứ tự thời gian và precedence của events

Đây là một **micro-demo tách biệt** gồm vài lifecycle events, không cộng vào 2.000 cơ hội. Dữ liệu dùng local timestamp của Việt Nam, lưu UTC sau khi parse. Mục đích là kiểm tra:

- Reopen trong **lookback** khác reopen sau t0.
- Reopen được ưu tiên hơn regression/advancement trong lookback.
- Cơ hội CLOSED_LOST tại t0 không thuộc cohort OPEN tại t0.
- Event có **occurred_at = t0** không được dùng làm feature trước t0.
- Retry event không được đếm hai lần.

~~~python
import pandas as pd

t0 = pd.Timestamp(
    "2026-10-01 00:00:00+07:00"
).tz_convert("UTC")
lookback_start = t0 - pd.Timedelta(days=14)
t1 = t0 + pd.Timedelta(days=30)

events = pd.DataFrame([
    # id, time, from, to, event_id
    ("X1", "2026-09-26T10:00:00+07:00",
     "CLOSED_LOST", "OPEN", "ev1"),
    ("X1", "2026-09-28T10:00:00+07:00",
     "OPEN_EARLY", "OPEN_LATE", "ev2"),
    ("X2", "2026-09-20T10:00:00+07:00",
     "OPEN_EARLY", "OPEN_LATE", "ev3"),
    ("X2", "2026-09-27T10:00:00+07:00",
     "OPEN_LATE", "OPEN_EARLY", "ev4"),
    ("X2", "2026-09-27T10:00:00+07:00",
     "OPEN_LATE", "OPEN_EARLY", "ev4"),  # Retry.
    ("X3", "2026-10-03T10:00:00+07:00",
     "CLOSED_LOST", "OPEN", "ev5"),
    ("X4", "2026-10-01T00:00:00+07:00",
     "OPEN_EARLY", "OPEN_LATE", "ev6"),
], columns=[
    "opportunity_id", "occurred_at",
    "from_state", "to_state", "event_id"
])
events["occurred_at"] = pd.to_datetime(
    events["occurred_at"], utc=True
)
assert len(events) == 7

# Deduplicate stable event id, after checking that retry is
# identical on the business attributes.
for col in [
    "opportunity_id", "occurred_at",
    "from_state", "to_state",
]:
    assert events.groupby("event_id")[col].nunique().max() == 1
dedup = events.drop_duplicates("event_id")

history = dedup.loc[
    (dedup["occurred_at"] >= lookback_start)
    & (dedup["occurred_at"] < t0)
]
assert len(history) == 4
assert "ev5" not in set(history["event_id"])
assert "ev6" not in set(history["event_id"])

def classify_event_history(df):
    if (
        (df["from_state"] == "CLOSED_LOST")
        & (df["to_state"] == "OPEN")
    ).any():
        return "Reopened"
    if (
        (df["from_state"] == "OPEN_LATE")
        & (df["to_state"] == "OPEN_EARLY")
    ).any():
        return "Regressed"
    if (
        (df["from_state"] == "OPEN_EARLY")
        & (df["to_state"] == "OPEN_LATE")
    ).any():
        return "Advanced"
    return "Unchanged"

labels = {
    opp: classify_event_history(g)
    for opp, g in history.groupby("opportunity_id")
}
assert labels == {
    "X1": "Reopened",
    "X2": "Regressed",
}

# Eligibility is a SEPARATE snapshot fact; X3 is LOST at t0,
# so it is excluded from an open-at-t0 cohort.
open_at_t0 = {"X1", "X2", "X4"}
assert "X3" not in open_at_t0
assert labels.get("X4", "Unchanged") == "Unchanged"
assert t1 > t0
print(labels)
~~~

Trong dữ liệu thực, không thể gán “Unchanged” cho X4 nếu **history completeness chưa được xác nhận**. Việc X4 có event đúng t0 không thuộc lookback là một **quy tắc nửa khoảng** \([t0-14d,t0)\), không chứng minh toàn bộ lịch sử của X4 luôn yên tĩnh. Việc X3 có reopen sau t0 cũng không làm X3 trở thành OPEN tại t0.

## 35. SQL — tái dựng snapshot movement và outcome bằng event history

Ví dụ **PostgreSQL-style** dưới đây mang tính minh họa cho các bảng đã quản lý version:

- **opportunity_snapshots**: grain **opportunity_id + as_of_utc**, lưu trạng thái, stage family, amount, history_complete_at_t0 và cutoff_source_complete. Snapshot có thể chụp ở **t0** hoặc **t1=t0+30 ngày**.
- **opportunity_transition_events**: grain **transition_id**, gồm opportunity_id, occurred_at, available_at, from_status, to_status, from_stage_rank, to_stage_rank và is_valid_transition; đã dedup stable event IDs.
- Các stage ranks dùng cùng một **taxonomy version** cho toàn cửa sổ.
- Chính sách outcome là **trạng thái hợp lệ tại cutoff** sau corrections; CLOSED_WON, CLOSED_LOST hoặc OPEN. Các nguồn hoàn chỉnh được đánh dấu riêng.

**Không kỳ vọng query tự sinh đúng bảng 2.000 nếu chạy trên một cơ sở dữ liệu khác**; số chính chỉ là dữ liệu giả định. Truy vấn giữ **UNKNOWN** cho history/source thiếu.

~~~sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-10-01 00:00:00+07' AS t0,
        TIMESTAMPTZ '2026-10-31 00:00:00+07' AS t1
),
cohort AS (
    SELECT
        s.opportunity_id,
        s.stage_family AS stage_t0,
        s.contract_amount_vnd,
        s.history_complete_at_t0
    FROM opportunity_snapshots AS s
    CROSS JOIN params AS p
    WHERE s.as_of_utc = p.t0
      AND s.lifecycle_status = 'OPEN'
      AND s.is_eligible = TRUE
),
history_flags AS (
    SELECT
        c.opportunity_id,
        MAX(CASE
            WHEN e.from_status = 'CLOSED_LOST'
             AND e.to_status = 'OPEN'
            THEN 1 ELSE 0
        END) AS had_reopen,
        MAX(CASE
            WHEN e.from_status = 'OPEN'
             AND e.to_status = 'OPEN'
             AND e.from_stage_rank > e.to_stage_rank
            THEN 1 ELSE 0
        END) AS had_regression,
        MAX(CASE
            WHEN e.from_status = 'OPEN'
             AND e.to_status = 'OPEN'
             AND e.from_stage_rank < e.to_stage_rank
            THEN 1 ELSE 0
        END) AS had_advance
    FROM cohort AS c
    CROSS JOIN params AS p
    LEFT JOIN opportunity_transition_events AS e
      ON e.opportunity_id = c.opportunity_id
     AND e.is_valid_transition = TRUE
     AND e.occurred_at >= p.t0 - INTERVAL '14 days'
     AND e.occurred_at < p.t0
     -- Reproduce information available to a scorer at t0.
     AND e.available_at <= p.t0
    GROUP BY c.opportunity_id
),
cutoff_state AS (
    SELECT
        c.opportunity_id,
        s.lifecycle_status AS status_at_t1,
        s.cutoff_source_complete
    FROM cohort AS c
    CROSS JOIN params AS p
    LEFT JOIN opportunity_snapshots AS s
      ON s.opportunity_id = c.opportunity_id
     AND s.as_of_utc = p.t1
),
user_grain AS (
    SELECT
        c.opportunity_id,
        c.stage_t0,
        c.contract_amount_vnd,
        CASE
            WHEN c.history_complete_at_t0 IS DISTINCT
                 FROM TRUE THEN 'UNKNOWN'
            WHEN h.had_reopen = 1 THEN 'Reopened'
            WHEN h.had_regression = 1 THEN 'Regressed'
            WHEN h.had_advance = 1 THEN 'Advanced'
            ELSE 'Unchanged'
        END AS movement,
        CASE
            WHEN o.cutoff_source_complete IS DISTINCT
                 FROM TRUE THEN NULL
            WHEN o.status_at_t1 = 'CLOSED_WON' THEN 'WON'
            WHEN o.status_at_t1 = 'CLOSED_LOST' THEN 'LOST'
            WHEN o.status_at_t1 = 'OPEN' THEN 'OPEN'
            ELSE NULL
        END AS outcome_d30
    FROM cohort AS c
    JOIN history_flags AS h
      ON h.opportunity_id = c.opportunity_id
    JOIN cutoff_state AS o
      ON o.opportunity_id = c.opportunity_id
),
evaluated AS (
    SELECT
        *,
        CASE
            WHEN outcome_d30 IS NULL THEN NULL
            WHEN outcome_d30 = 'WON' THEN 1
            ELSE 0
        END AS won_30d,
        CASE
            WHEN outcome_d30 IS NULL THEN NULL
            WHEN outcome_d30 IN ('WON','LOST') THEN 1
            ELSE 0
        END AS closed_30d
    FROM user_grain
)
SELECT
    movement,
    stage_t0,
    COUNT(*) AS n_open_at_t0,
    COUNT(outcome_d30) AS n_evaluable_d30,
    COUNT(*) - COUNT(outcome_d30) AS n_outcome_missing,
    SUM(won_30d) AS n_won_d30,
    SUM(CASE
        WHEN outcome_d30 = 'LOST' THEN 1
        WHEN outcome_d30 IS NOT NULL THEN 0
        ELSE NULL
    END) AS n_lost_d30,
    SUM(CASE
        WHEN outcome_d30 = 'OPEN' THEN 1
        WHEN outcome_d30 IS NOT NULL THEN 0
        ELSE NULL
    END) AS n_still_open_d30,
    AVG(won_30d::numeric) AS won_rate_on_evaluable,
    AVG(closed_30d::numeric)
        AS closed_rate_on_evaluable
FROM evaluated
GROUP BY movement, stage_t0
ORDER BY movement, stage_t0;
~~~

### 35.1. Bốn cảnh báo cho query

1. **History và outcome có thể NULL do nguồn thiếu**; việc nhóm 'UNKNOWN' được giữ trong output giúp thấy lỗi, nhưng rate **AVG trên non-null chỉ là complete-case rate** nếu thiếu outcome, không tự đại diện cho cohort gốc.
2. **available_at ≤ t0** phản ánh feature thật sự có sẵn lúc scoring; nếu business muốn phân tích lịch sử đã được sửa sau này, cần một **reconciled retrospective view khác**, tránh đánh đồng hai chế độ.
3. Nếu stage rank đổi version trong lookback, so từ rank sang rank sai có thể tạo advancement/regression giả. Phải có mapping theo taxonomy effective date.
4. Nếu opportunity_snapshots không unique trên opportunity_id + as_of_utc, JOIN sẽ nhân bản số cơ hội và cả SUM; **COUNT DISTINCT** chỉ khắc phục một phần đếm, không sửa được mọi phép tính.

### 35.2. Checklist đối soát query

- Tổng assigned OPEN tại t0 phải khớp số unique opportunity_id; hợp đồng duplicate/merge phải rõ.
- Snapshot t0 và cutoff phải có định nghĩa giờ/timezone nhất quán.
- Lịch sử được nhìn theo **occurred_at** và **available_at**; không lấy event tương lai làm baseline.
- Phân loại theo priority Reopened > Regressed > Advanced > Unchanged, UNKNOWN khi data không đủ.
- Outcome WON/LOST/OPEN phải loại trừ nhau, corrections và invalid events đã được đối soát.
- Nếu không đủ maturity/source, **không** gán OPEN mặc định.
- Report phải có n_movement, n_won, n_lost, n_still_open, n_missing trước khi tính tỷ lệ.
- Nếu muốn forecast theo contract amount, dùng snapshot amount tại t0 và xác định thật rõ **booked value ≠ recognized revenue**.

## 36. R base — độc lập tính rates, Simpson và forecast

R không cần thêm package; tiếp nhận đúng **bảng tổng hợp giả định**.

~~~r
movement <- c(
  "Unchanged", "Advanced", "Regressed", "Reopened"
)
n <- c(800, 600, 400, 200)
won <- c(180, 240, 60, 70)
lost <- c(120, 90, 100, 50)
open_end <- c(500, 270, 240, 80)

stopifnot(
  sum(n)==2000,
  sum(won)==550,
  sum(lost)==360,
  sum(open_end)==1090,
  all(n==won+lost+open_end)
)

p_won <- won/n
p_closed <- (won+lost)/n
p_win_given_closed <- won/(won+lost)

stopifnot(
  isTRUE(all.equal(p_won, c(.225,.4,.15,.35))),
  isTRUE(all.equal(sum(won)/sum(n), .275)),
  isTRUE(all.equal(
    (sum(won)+sum(lost))/sum(n), .455
  )),
  isTRUE(all.equal(
    sum(won)/(sum(won)+sum(lost)),
    550/910
  ))
)

p_r <- 70/200
p_other <- 480/1800
rd_raw <- p_r-p_other
rr_raw <- p_r/p_other
se <- sqrt(
  p_r*(1-p_r)/200 +
  p_other*(1-p_other)/1800
)
ci_raw <- rd_raw + c(-1,1)*1.96*se
stopifnot(
  isTRUE(all.equal(rd_raw, 1/12)),
  isTRUE(all.equal(rr_raw, 1.3125)),
  isTRUE(all.equal(se, .03530073618649676)),
  isTRUE(all.equal(
    unname(ci_raw),
    c(.0141438904078,.1525227762589),
    tolerance=1e-8
  ))
)

weight_early <- 1440/2000
weight_late <- 560/2000
std_reopened <- weight_early*(4/40) +
                weight_late*(66/160)
std_other <- weight_early*(280/1400) +
             weight_late*(200/400)
std_difference <- std_reopened-std_other

stopifnot(
  isTRUE(all.equal(std_reopened, .1875)),
  isTRUE(all.equal(std_other, .284)),
  isTRUE(all.equal(std_difference, -.0965))
)

# Probabilities from an INDEPENDENT historical model,
# not fitted to this test cohort's future outcomes.
prior_p_early <- .20
prior_p_late <- .50
expected_won <- 1440*prior_p_early +
                560*prior_p_late
reopened_expected <- 40*prior_p_early +
                     160*prior_p_late
expected_won_value <- expected_won*20000000
observed_won_value <- sum(won)*20000000

stopifnot(
  isTRUE(all.equal(expected_won,568)),
  isTRUE(all.equal(reopened_expected,88)),
  expected_won_value==11360000000,
  observed_won_value==11000000000
)
print(data.frame(
  movement, n, won, lost, open_end,
  p_won, p_closed, p_win_given_closed
))
print(list(
  raw_RD=rd_raw, raw_RR=rr_raw,
  raw_CI95_approx=ci_raw,
  stage_adjusted_reopened=std_reopened,
  stage_adjusted_other=std_other,
  stage_adjusted_difference=std_difference,
  forecast_won=expected_won,
  observed_won=sum(won),
  forecast_contract_value=expected_won_value,
  observed_won_contract_value=observed_won_value
))
~~~

**Không kết luận causal từ bất kỳ output nào của R này.** Bảng không có randomization, probability forecast từ một model đã khóa là assumption, còn cùng cơ hội/account có thể phụ thuộc nhau. Đây là bài kiểm tra **phép tính và ngữ nghĩa chỉ số**.

## 37. Quy trình kiểm tra thay đổi xác suất chốt

~~~mermaid
flowchart TD
    A["Chốt câu hỏi: mô tả, dự báo hay tác động?"] --> B["Xác định opportunity cohort OPEN tại t0"]
    B --> C["QA ID, snapshot, transition history và stage taxonomy"]
    C --> D["Khóa lịch sử 14 ngày trước t0"]
    D --> E["Gán Reopened / Regressed / Advanced / Unchanged"]
    E --> F["Kiểm tra UNKNOWN, mix Early/Late và other covariates"]
    F --> G["Chờ 30d maturity và nguồn WON/LOST/OPEN đủ"]
    G --> H["Tính WON/OPEN-at-t0, CLOSED và win-among-decided"]
    H --> I["Raw contrast, stage-stratification và standardization"]
    I --> J["Uncertainty, clustering, Simpson và QA missingness"]
    J --> K["Kiểm tra stage model và amount forecast ngoài kỳ"]
    K --> L{"Cần chứng minh chiến lược làm thay đổi WON?"}
    L -->|"Không"| M["Báo association/calibration và cảnh báo"]
    L -->|"Có"| N["Randomize sales follow-up policy hoặc causal design"]
    N --> O["ITT WON/net value, guardrails và confidence interval"]
    M --> P["Readout, người phụ trách và monitor"]
    O --> P
~~~

Một dashboard chỉ có các tỷ lệ WON sau stage movement thiếu ít nhất **chất lượng data**, **mix stage**, **độ bất định** và **phương pháp đánh giá nhân quả**. Quy trình trên chỉ ra tại sao không nên dừng ở một biểu đồ các cột rate.

## 38. Bài tập thực hành độc lập: 1.200 cơ hội tại một snapshot khác

Đây là **tình huống giả định độc lập** với bộ 2.000 opportunities và micro-demo lifecycle events. **Không cộng dồn** cơ hội, kết quả hoặc amount giữa các tình huống.

Một đội sales có **1.200 cơ hội OPEN ở t0 = 01/11/2026 00:00 Asia/Ho_Chi_Minh**. Các labels lịch sử được xác định trong **14 ngày trước t0**, theo priority Reopened > Regressed > Advanced > Unchanged. Kết quả tại **t0 + 30 ngày** đã đủ maturity/source, gán vào WON, LOST hoặc vẫn OPEN. Mỗi cơ hội có **booked contract amount 10.000.000 VNĐ nếu WON**, không đồng nghĩa doanh thu kế toán.

| Label trước t0 | OPEN tại t0 | WON trong 30d | LOST trong 30d | OPEN cuối D29 |
| --- | ---: | ---: | ---: | ---: |
| **Unchanged** | **500** | **125** | **75** | **300** |
| **Advanced** | **300** | **120** | **60** | **120** |
| **Regressed** | **250** | **35** | **65** | **150** |
| **Reopened** | **150** | **45** | **45** | **60** |
| **Tổng** | **1.200** | **325** | **245** | **630** |

Khi đối soát thêm **stage Early/Late đã biết tại t0**, có bảng dưới đây trên **chính 1.200 cơ hội**:

| Reopen status | Stage tại t0 | OPEN ở t0 | WON trong 30d |
| --- | --- | ---: | ---: |
| **Reopened** | Early | **30** | **3** |
| **Reopened** | Late | **120** | **42** |
| **Không reopened** | Early | **840** | **168** |
| **Không reopened** | Late | **210** | **112** |
| **Tổng** | — | **1.200** | **325** |

Một mô hình dự báo **được giả định đã khóa từ dữ liệu lịch sử khác** chấm cho mọi Early cơ hội xác suất WON trong 30d **20%**, mọi Late **50%**. Đây là **quy tắc forecast giả định**, không được fit lại trên outcome của bài.

### Yêu cầu

1. Đối soát mọi hàng/cột. Tính \(P(WON_{30})\), \(P(CLOSED_{30})\) và \(P(WON\mid CLOSED_{\le30})\) trên toàn cohort. Vì sao ba tỷ lệ khác nhau?
2. Tính **WON-in-30d rate** của Unchanged, Advanced, Regressed và Reopened. Nhóm nào có tỷ lệ cao nhất?
3. So **Reopened với không Reopened**: n, WON, raw RD theo điểm phần trăm, RR và relative difference.
4. Dưới giả định đơn giản các opportunity độc lập và outcome Bernoulli, tính **SE và Wald 95% CI xấp xỉ** của raw RD. CI có bao gồm 0 không?
5. So tỷ lệ WON reopened và non-reopened **trong từng stage Early/Late**. Hướng khác biệt có giống bảng gộp không? Tình huống này minh họa điều gì?
6. Chuẩn hóa trực tiếp hai nhóm theo **stage mix của toàn 1.200 opp**: tỷ trọng Early/Late, tỷ lệ standardized cho Reopened và non-reopened, standardized RD.
7. Vì sao **standardized RD âm** không đủ để kết luận “hành động reopen làm cơ hội khó thắng”?
8. Nếu forecast stage-only Early20%/Late50% đã được khóa trước t0, tính **số WON kỳ vọng** toàn cohort, **sai lệch forecast − actual**, và riêng cho reopened.
9. Quy đổi forecast WON và observed WON thành **won contract value** với mỗi WON 10 triệu VNĐ, nêu rõ không được gọi đó là recognized revenue.
10. Một đồng nghiệp chỉ giữ **570 deal đã đóng** và báo win rate = WON/570; người đó có thể sử dụng tỷ lệ này làm **P(WON trong 30 ngày) trên mọi 1.200 open-at-t0 deals** không?
11. Giả sử có 40 cơ hội khác không có đầy đủ history 14 ngày và 20 cơ hội khác chưa đủ follow-up 30d tại snapshot (hai tình huống **mở rộng riêng**), xử lý thế nào để không biến missing thành “Unchanged” hay no-WON?
12. Viết một đoạn readout 4–6 câu mô tả raw difference, stage standardization, forecast, uncertainty và việc cần kiểm chứng tiếp. **Không** tuyên bố causal effect của reopening.

**Làm bài trước khi xem đáp án.** Không dùng outcome sau t0 để tạo label stage trước t0 và không trộn số liệu 1.200 của bài tập vào cohort 2.000 ở ví dụ chính.

## 39. Tự đối chiếu bài tập

### 39.1. Đối soát và ba xác suất của toàn cohort

\[
500+300+250+150=1.200.
\]

\[
325+245+630=1.200.
\]

\[
\boxed{P(WON_{30})=325/1.200\approx27{,}08\%.}
\]

\[
\boxed{P(CLOSED_{30})=(325+245)/1.200
=570/1.200=47{,}50\%.}
\]

\[
\boxed{P(WON\mid CLOSED_{\le30})
=325/570\approx57{,}02\%.}
\]

Chúng khác nhau vì **CLOSED** bao gồm cả WON và LOST, còn **win-among-decided** loại 630 deal vẫn OPEN khỏi mẫu số.

### 39.2. WON-in-30d theo movement

| Label | Công thức | WON-in-30d |
| --- | --- | ---: |
| Unchanged | 125/500 | **25%** |
| Advanced | 120/300 | **40%** |
| Regressed | 35/250 | **14%** |
| Reopened | 45/150 | **30%** |

**Advanced 40%** cao nhất ở bảng raw. Đây là association giữa lịch sử advancement và future outcome, **không** là tác động của việc chỉ đổi stage CRM.

### 39.3. Reopened so với không Reopened

Không reopened:

\[
n_N=500+300+250=\boxed{1.050},
\quad WON_N=125+120+35=\boxed{280}.
\]

\[
p_R=45/150=\boxed{30\%},
\qquad p_N=280/1.050\approx\boxed{26{,}67\%}.
\]

\[
\boxed{RD_{raw}=30\%-26{,}67\%
=+3{,}33\ \text{điểm phần trăm}}.
\]

\[
RR_{raw}=\frac{0{,}30}{280/1.050}
=\boxed{1{,}125}.
\]

Relative difference là **+12,5%**. Đây vẫn chỉ là chênh mô tả giữa nhóm.

### 39.4. SE và khoảng tin cậy

\[
SE=
\sqrt{\frac{0{,}30(0{,}70)}{150}
+\frac{(280/1.050)(1-280/1.050)}{1.050}}
\approx\boxed{0{,}03983}.
\]

\[
95\%\ CI_{\mathrm{Wald}}(RD_{raw})
\approx0{,}033333\pm1{,}96(0{,}03983)
\approx\boxed{[-0{,}04473;\ 0{,}11140]}.
\]

Trên thang điểm phần trăm là **−4,47 tới +11,14 đpt**, **bao gồm 0**. Chưa có cơ sở chắc chắn nói nhóm reopened khác nhóm không reopened về raw rate theo xấp xỉ này; và kể cả CI không gồm 0, confounding vẫn có thể khiến diễn giải causal sai.

### 39.5. Stage-specific rates và Simpson

| Stage | Reopened | Không reopened | Nhận xét |
| --- | ---: | ---: | --- |
| Early | 3/30 = **10%** | 168/840 = **20%** | Reopened thấp hơn **10 đpt** |
| Late | 42/120 = **35%** | 112/210 ≈ **53,33%** | Reopened thấp hơn **18,33 đpt** |
| Gộp | 45/150 = **30%** | 280/1.050 ≈ **26,67%** | Reopened **cao hơn 3,33 đpt** |

Đây là nghịch lý Simpson theo mix stage. Nhóm reopened có **120/150 = 80% Late**, nhóm không reopened chỉ **210/1.050 = 20% Late**. Không tự quy kết reopen gây ra sự đảo chiều.

### 39.6. Chuẩn hóa theo mix chung của cohort

Toàn cohort:

\[
w_E=(30+840)/1.200=870/1.200
=\boxed{72{,}5\%}.
\]

\[
w_L=(120+210)/1.200=330/1.200
=\boxed{27{,}5\%}.
\]

Reopened:

\[
p_R^{std}
=0{,}725(0{,}10)+0{,}275(0{,}35)
=\boxed{16{,}875\%}.
\]

Không reopened:

\[
p_N^{std}
=0{,}725(0{,}20)+0{,}275(112/210)
\approx\boxed{29{,}1667\%}.
\]

\[
\boxed{RD_{std}
=16{,}875\%-29{,}1667\%
\approx-12{,}29\ \text{điểm phần trăm}}.
\]

Raw RD dương nhưng standardized RD âm: **tỷ trọng Early/Late khác nhau** giải thích vì sao so chung dễ sai. Số quan sát vẫn là 325 WON; đây là **standardized comparison**, không đổi số thắng thực.

### 39.7. Vì sao vẫn không có kết luận nhân quả?

Reopening xảy ra vì nhu cầu, người bán, khả năng liên hệ, lý do thất bại cũ và nhiều biến khác. **Stage adjustment chỉ kiểm soát một biến**. Reopened cũng là một trạng thái đã xảy ra trước cohort OPEN tại t0, không phải can thiệp được phân bổ ngẫu nhiên. Nếu muốn đo hiệu quả **quy trình follow-up**, phải thiết kế assignment T/C cho một chính sách hành động trên population eligible **trước treatment**.

### 39.8. Dự báo theo stage đã được khóa

Early có **870** opportunity, Late **330**:

\[
\widehat W=870(0{,}20)+330(0{,}50)
=174+165
=\boxed{339}.
\]

Thực tế **325 WON**, nên:

\[
\mathrm{ForecastMinusActual}=339-325
=\boxed{+14\ \text{opportunities}}.
\]

Riêng reopened có 30 Early + 120 Late:

\[
\widehat W_R=30(0{,}20)+120(0{,}50)
=6+60=\boxed{66},
\]

so với **45 WON thực**: stage-only forecast cao hơn **21** trong reopened. Nhóm còn lại có forecast \(840(0{,}20)+210(0{,}50)=168+105=273\), trong khi thực **280 WON**, tức thấp hơn thực 7; cộng sai lệch \(+21-7=+14\).

### 39.9. Contract value, không phải doanh thu đã ghi nhận

Forecast:

\[
339\times10.000.000
=\boxed{3.390.000.000\ \mathrm{VNĐ}}.
\]

Won contract value thực:

\[
325\times10.000.000
=\boxed{3.250.000.000\ \mathrm{VNĐ}}.
\]

Stage-only model dự báo cao hơn thực:

\[
\boxed{140.000.000\ \mathrm{VNĐ}}.
\]

**Booked contract value ≠ recognized revenue/cash receipts** nếu hợp đồng thực hiện qua kỳ khác, discount/cancellation hay các quy định kế toán khác. Không dùng 3,39 tỷ như “doanh thu chắc chắn tháng tới”.

### 39.10. Win among decided không phải primary

\[
325/570\approx57{,}02\%.
\]

Đây là tỷ lệ thắng **trên các cơ hội đã quyết định WON/LOST**, không phải xác suất thắng trong 30 ngày trên **tất cả 1.200 open-at-t0**. Primary là **325/1.200≈27,08%**.

### 39.11. Missing history và chưa đủ follow-up

Các tình huống mở rộng **không thuộc tập 1.200 đã hoàn chỉnh**:

- **40 cơ hội không đủ lịch sử 14 ngày:** gắn **UNKNOWN_HISTORY**, ghi denominator và lý do, backfill/QA trước khi phân loại; không coi Unchanged.
- **20 cơ hội chưa đủ 30 ngày:** gắn **IMMATURE_OUTCOME**, không gọi WON=0 full 30d. Chờ đủ follow-up hoặc dùng survival/censoring-aware model thích hợp.

Không âm thầm thêm 60 người vào bốn nhóm của bảng bài tập vì như vậy làm **thay đổi cohort**. Khi reporting production phải xác định cohort gốc và báo missingness tường minh.

### 39.12. Readout mẫu

> “Trong cohort giả định 1.200 cơ hội OPEN ở t0, **27,08% WON trong 30 ngày** và **47,5% kết thúc bất kỳ**, trong khi tỷ lệ thắng trên các cơ hội đã kết thúc là **57,02%**. Nhóm reopened có raw WON rate **30%** so với **26,67%** ở nhóm khác, nhưng CI Wald xấp xỉ của chênh thô là **−4,47 tới +11,14 đpt**, và khi chuẩn hóa theo mix Early/Late, chênh đổi sang khoảng **−12,29 đpt**. Mô hình stage-only dự báo **339 WON** trong khi thực tế chỉ **325**, đặc biệt dự báo cao hơn ở nhóm reopened. Vì vậy, chưa thể suy việc mở lại cơ hội làm tăng hoặc giảm xác suất thắng; cần QA transition history, kiểm tra stage mix/model calibration và đánh giá một chính sách follow-up bằng thiết kế phù hợp.”

## 40. Những sai lầm thường gặp

| Sai lầm | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| **“35% reopened WON” là hiệu ứng nhân quả của reopen** | Nhóm reopen được chọn theo lịch sử/ý định mua | Gọi là association, thiết kế test chính sách riêng |
| **Gộp mọi stage rồi so raw rate** | Khác stage mix tạo Simpson | Báo stratum rates và standardized rates |
| **“CI raw không gồm 0” chứng minh tác động** | CI không khử confounding, leakage | Tách bất định thống kê và causal validity |
| **Reopened có p cao hơn = nên ép mọi deal reopen** | Đổi nhãn không đổi nhu cầu | Đánh giá hành động thật và chất lượng stage |
| **“Win rate” không có mẫu số** | 550/2000 khác 550/910 | Ghi WON-in-30d, CLOSED-in-30d, win-among-decided |
| **Cơ hội OPEN tại D29 bị ghi LOST** | OPEN khác kết quả thất bại | Giữ ba trạng thái WON/LOST/OPEN |
| **Chỉ xét deal đã chốt** | Chọn theo outcome CLOSED | Primary tính trên OPEN-at-t0 cohort |
| **Dùng stage tại D29 để dự đoán tại t0** | Future leakage | Lock stage snapshot trước outcome |
| **Gắn reopened nếu reopen xảy ra trong D0–D29** | Exposure được xác định sau t0 | Fixed landmark hoặc time-varying risk sets |
| **Thời gian ở risk set bị bỏ qua** | Deal OPEN lâu có nhiều cơ hội chuyển stage | Landmark/survival/multi-state |
| **Đếm mỗi transition như một opportunity** | Opp chuyển 5 lần bị nhân mẫu số | Stable opportunity_id và aggregation |
| **Không ưu tiên khi có cả advance/regress/reopen** | Các nhóm chồng lấn, tổng vượt N | Document precedence hoặc labels đa chiều |
| **Tạo deal mới cùng account được coi reopen deal cũ** | Sai ID/grain | Entity linkage policy, audit merges |
| **Không thấy transition = Unchanged** | Có thể thiếu event log | Source COMPLETE hoặc UNKNOWN |
| **Gộp Lost rồi Reopen thành hai deal thắng/thua riêng** | Double count và lifecycle sai | Multi-state/event history theo ID |
| **Stage rank luôn cố định qua CRM versions** | Data migration tạo giả change | Versioned stage taxonomy |
| **Coi mọi Closed Won đều hợp lệ** | Có corrections, reversals, duplications | Audit domain state và cutoff policy |
| **So amount × probability với recognized revenue** | Booked contract value ≠ doanh thu | Ghi scope, accounting timing và margins |
| **Forecast p từ chính cohort test sau khi thấy outcome** | Hindsight leakage/overfit | Prior fit và out-of-time validation |
| **Forecast đúng tổng thể = calibrated mọi subgroup** | Sai lệch có thể triệt tiêu | Calibration theo reopened, stage, owner, market |
| **Một nhóm 40 deal có tỷ lệ chắc chắn** | Variance lớn và high sensitivity | n/events/CI hoặc pooling |
| **Dùng CI iid khi nhiều deals chung account/seller** | SE có thể đánh giá thấp | Cluster-aware inference |
| **Dùng 2.000 opp để kết luận 2.000 khách độc lập** | Một account có thể nhiều opp | Nêu đúng randomization/analysis grain |
| **Đổi horizon 30d→90d nhưng giữ tên KPI** | Event probabilities khác theo thời gian | Version metric và đủ maturity |
| **Thiếu outcome được điền no-WON** | Missing có thể có nguyên nhân hệ thống | Quality gate, sensitivity |
| **Coi risk difference là risk ratio** | +8,33 đpt khác +31,25% tương đối | Báo cả RD và RR với đơn vị |
| **Chọn nhóm có p-value tốt nhất rồi tuyên bố** | Multiple testing, winner's curse | Pre-specify hoặc xác minh ngoài mẫu |
| **Tối ưu tỷ lệ advance thay vì WON/value** | Có thể gamify CRM | Outcome cuối và guardrails |
| **Chỉ báo tỷ lệ WON không báo lost/open** | Che conversion speed và risk | Báo decomposition của cohort |
| **Dùng giá trị 30d cho toàn bộ lifetime** | Ngoại suy không kiểm chứng | Horizon rõ, dài hạn phải đo/dự báo riêng |
| **So opportunity owners mà không điều chỉnh case mix** | Owner được giao deal khác nhau | Stage/source/amount/territory comparability |
| **Chỉ so deal nhân viên đã follow-up** | Follow-up choice liên quan intent | Randomize policy/ITT |
| **Không ghi source time và timezone** | Events bị phân sai lookback/cutoff | occurred_at, available_at, as-of snapshot |
| **Khẳng định ảo giác độ chính xác từ percent 2 chữ số** | Số học đúng không bảo đảm data validity | Báo N, source quality và uncertainty |

## 41. Mẫu readout cho đội sales và quản lý doanh thu

Một bản readout nên bắt đầu bằng **câu hỏi và estimand**, sau đó mới đến tỷ lệ:

| Hạng mục | Kết quả trong bộ dữ liệu giả định |
| --- | --- |
| **Câu hỏi** | Lịch sử reopen/advance/regress trong 14d trước t0 liên hệ thế nào với xác suất WON 30d? |
| **Population** | **2.000 opportunities OPEN** ngày 01/10/2026, unique opportunity_id |
| **Source/QC** | Giả định history, stage và cutoff outcome COMPLETE, một dòng/opp |
| **Primary** | WON 30d = **550/2.000 = 27,5%** |
| **Secondary** | Closed 30d = **45,5%**; win among decided ≈ **60,44%** |
| **By movement** | Unchanged **22,5%**; Advanced **40%**; Regressed **15%**; Reopened **35%** |
| **Raw reopened vs other** | **35% vs 26,67%**, RD **+8,33 đpt** |
| **Raw uncertainty** | CI Wald 95% xấp xỉ **+1,41 đến +15,25 đpt** dưới giả định iid opp |
| **Stage-stratified rates** | Early **10% vs20%**, Late **41,25% vs50%** (R vs other) |
| **Stage standardized** | Reopened **18,75%**, other **28,4%**, RD **−9,65 đpt** |
| **Giải thích giới hạn** | Stage mix/selection gây đảo chiều; không suy causal effect |
| **Stage-only prior forecast** | Expected **568 WON** so actual **550**, overpredict **18** |
| **Subgroup forecast** | Reopened forecast **88** so actual **70**, overpredict **18** |
| **Contract value minh họa** | Forecast won contract value **11,36 tỷ**, actual **11 tỷ VNĐ** |
| **Không thể suy** | Hiệu ứng nhân quả của hành động reopen, revenue recognized, lifetime outcomes |
| **Bước tiếp** | Audit stage version/unknown, out-of-time calibration, kiểm tra owner/account mix, test chính sách follow-up nếu cần causal |

Đoạn khuyến nghị mẫu:

> “Trong cohort giả định 2.000 cơ hội đang mở tại t0, tỷ lệ WON trong 30 ngày là **27,5%**. Nhóm có lịch sử reopened đạt raw WON rate **35%**, cao hơn **26,67%** ở nhóm khác, nhưng phân tích theo stage cho kết quả ngược: **10% so 20% ở Early**, **41,25% so 50% ở Late**; chuẩn hóa theo cơ cấu stage chung cho chênh **−9,65 điểm phần trăm**. Vì vậy **không thể coi thao tác mở lại cơ hội là nguyên nhân giúp tăng xác suất chốt**. Mô hình dự báo stage-only dự báo **568 WON** trong khi thực tế **550**, cho thấy cần kiểm tra calibration theo movement. Nên chuẩn hóa lịch sử CRM và thử nghiệm **chính sách chăm sóc thực sự** trên nhóm eligible đã khóa, thay vì thúc ép nhân viên chỉ đổi nhãn stage để cải thiện chỉ số.”

Đoạn này vừa giải thích sự khác biệt giữa số thô và số chuẩn hóa, vừa không cường điệu confidence interval thành bằng chứng nhân quả. Nếu báo cáo production có nhiều deal cùng account, phải cập nhật phương pháp SE/CI cho đúng cấu trúc phụ thuộc.

## 42. Checklist trước khi công bố xác suất chốt theo reopen/stage

### Cohort, trạng thái và thời gian

- [ ] Đã ghi rõ business question: **mô tả, dự báo hay causal effect**.
- [ ] Định nghĩa opportunity ID, pipeline, t0, lookback, outcome horizon và snapshot.
- [ ] Tất cả thành viên primary cohort thực sự **OPEN tại t0**.
- [ ] Cohort gồm **opportunity** hay **account/customer**, không đổi grain giữa các phép tính.
- [ ] Stage taxonomy, rank, status transitions và version được chốt.
- [ ] Closed Won/Closed Lost là trạng thái kết thúc nghiệp vụ, không gộp vào stage rank OPEN.
- [ ] Reopened có transition hợp lệ **CLOSED_LOST → OPEN**, giữ đúng ID và có audit.
- [ ] Priority Reopened > Regressed > Advanced > Unchanged, hoặc một rule thay thế đã công bố.
- [ ] Không dùng events/tình trạng sau t0 làm baseline feature ở t0.
- [ ] Không trộn thời gian xảy ra event với thời gian ghi nhận/ingestion thiếu kiểm tra.
- [ ] Cohort có đủ 30-day maturity và source completeness cho mọi opp được báo.
- [ ] UNKNOWN history và missing outcome không bị âm thầm gán “Unchanged” hoặc “no-WON”.
- [ ] Với nhiều lần reopen, có chính sách corrections và multi-state rõ ràng.

### Chỉ số và phép so sánh

- [ ] WON-in-30d có **tất cả OPEN-at-t0 opp** trong mẫu số, kể cả vẫn OPEN cuối kỳ.
- [ ] Closed-in-30d dùng WON+LOST, không nhầm với WON.
- [ ] Win-among-decided được gắn tên **có điều kiện**, không đổi thành primary rate.
- [ ] Mỗi movement group có **n, WON, LOST, OPEN**, tổng đối soát 2.000.
- [ ] Chênh tỷ lệ ghi rõ **điểm phần trăm** hay **relative difference/RR**.
- [ ] Stage mix Early/Late và các biến account/deal age/amount có được kiểm tra.
- [ ] Nếu chuẩn hóa, có reference weights, rates từng stage và positivity.
- [ ] Đã kiểm tra khả năng **Simpson reversal**, không chỉ xem bảng gộp.
- [ ] Báo SE/CI và assumptions; nếu nhiều opp cùng account/seller, cân nhắc cluster inference.
- [ ] Các subgroup nhỏ có n/events/uncertainty, tránh kết luận quá mạnh.
- [ ] Không suy ý nghĩa causal từ một chênh xác suất hoặc p-value dù nhỏ.

### Dự báo, giá trị và tính hành động

- [ ] Dự báo p(WON) có **horizon** và model version đã khóa từ trước outcome.
- [ ] Có out-of-time test, calibration, Brier và kiểm tra error theo reopened/stage/owner.
- [ ] Không fit trên tương lai rồi gọi in-sample score là forecast tại t0.
- [ ] Nếu contract amount được dùng để forecast, tiền tệ, amount as-of và phạm vi contract rõ.
- [ ] **Won contract value** không bị gọi là recognized revenue hoặc cash receipts.
- [ ] Có guardrails về CRM stage quality, invalid deal, seller workflow, discount và trust.
- [ ] Không coi việc chỉ sửa stage label là can thiệp tạo giá trị kinh doanh.
- [ ] Nếu cần đo hiệu quả follow-up, có thiết kế counterfactual/ITT đúng population.
- [ ] Không điều kiện hóa trên hậu treatment như “chỉ deal đã reopen sau T”.
- [ ] Có quyết định phù hợp với độ bất định, owner, kế hoạch đánh giá và nguồn tái lập.

**Ghi nhớ:** Khi cơ hội được **mở lại hoặc chuyển giai đoạn**, xác suất chốt quan sát có thể đổi vì thông tin mới về khách, thời điểm, người bán và cơ cấu pipeline. Để đọc đúng, hãy **khóa cohort ở t0, tách lịch sử trước t0 khỏi kết quả sau t0, giữ WON/LOST/OPEN, kiểm tra stage mix, độ bất định và calibration**, rồi mới bàn về hành động. **Một stage label cao hơn không tự tạo doanh thu; association sau reopen không chứng minh reopening gây tăng WON.**
