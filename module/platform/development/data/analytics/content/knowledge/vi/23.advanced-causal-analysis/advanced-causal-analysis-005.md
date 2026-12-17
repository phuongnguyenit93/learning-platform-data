# Đánh giá giả định xu hướng song song và các thay đổi xảy ra đồng thời

> **Chương:** Phân tích nhân quả nâng cao  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Bài toán: cùng thời điểm triển khai hai thay đổi, điều gì thực sự tạo ra kết quả?

Giả sử nền tảng cho thuê muốn đo tác động của **giao diện xác nhận đặt thuê mới**. Trong tháng 4/2026, giao diện B được triển khai cho khách ở **khu vực Bắc**; khu vực Nam vẫn dùng A. Tỷ lệ hoàn tất thuê của Bắc tăng nhanh hơn Nam trong ba tháng tiếp theo. Nhóm phân tích dự định dùng **difference-in-differences (DiD)** và viết:

> “Giao diện B làm tăng tỷ lệ hoàn tất thuê 5 điểm phần trăm.”

Nhưng đúng tháng 4/2026, khu vực Bắc **đồng thời triển khai một chương trình giảm phí**, còn Nam không có ưu đãi tương ứng. Bây giờ cần tách **ba vấn đề**:

1. **Xu hướng song song (parallel trends):** Nếu không có các can thiệp, tỷ lệ hoàn tất của Bắc và Nam có tiếp tục thay đổi cùng nhịp hay không?
2. **Các thay đổi đồng thời (concurrent changes):** Một chương trình giảm phí, thay đổi nguồn cung, chính sách bán hàng hoặc sự kiện địa phương có tạo ra phần chênh lệch sau tháng 4 không?
3. **Câu hỏi tác động:** Ta muốn ước lượng **tác động riêng của giao diện**, hay **tác động của gói giao diện + giảm phí**?

DiD loại bỏ **khác biệt mức cố định giữa nhóm** và **cú sốc thời gian chung** theo các giả định. Nó **không tự động loại** cú sốc xảy ra **riêng ở nhóm can thiệp đúng thời điểm triển khai**. Ngay cả khi đường xu hướng **trước tháng 4 hoàn toàn song song**, vẫn có thể không nhận dạng được tác động riêng của giao diện.

**Tất cả dữ liệu, khu vực và chính sách trong bài chỉ là giả định phục vụ học tập**; không phải thông tin sản phẩm hoặc chiến dịch thật.

### Kết quả học tập

Sau bài, người học có thể:

- Đặt đúng **estimand** và đơn vị so sánh của DiD.
- Tính DiD hai nhóm/hai giai đoạn và các chênh lệch động theo tháng trên cùng bộ số liệu.
- Phân biệt **xu hướng song song của kết quả không can thiệp** với “hai đường quan sát giống nhau trước can thiệp”.
- Đọc **pre-trends**, placebo, event-study leads/lags và hiểu **giới hạn kiểm định**.
- Phát hiện thay đổi đồng thời có thể **không tách được bằng hồi quy**, kể cả khi mô hình có fixed effects.
- Kiểm tra **thành phần nhóm, anticipation, spillover, thay đổi thời điểm đo và nguồn dữ liệu**.
- Lập **sensitivity analysis** theo cường độ một cú sốc riêng của nhóm và đề xuất thiết kế bổ sung.
- Viết kết luận kinh doanh không đánh đồng **chênh lệch DiD**, **tác động của gói chính sách** và **tác động riêng của tính năng**.

## 2. Chốt quần thể, kỳ, grain và can thiệp

Chúng ta xét **hai khu vực minh họa**, đặt tên trung tính:

| Thành phần | Quy ước |
| --- | --- |
| Bắc (`T`) | Khu vực **triển khai giao diện B từ 01/04/2026** |
| Nam (`C`) | Khu vực **không triển khai giao diện B** trong 01–06/2026 |
| Thời kỳ trước (`pre`) | Tháng **01–03/2026**, ba cohort tháng |
| Thời kỳ sau (`post`) | Tháng **04–06/2026**, ba cohort tháng |
| Đơn vị kết quả | **User-tháng đủ điều kiện** được gắn vào cohort ngày đầu tháng |
| Outcome `completed_14d` | 1 nếu user có **ít nhất một đơn COMPLETED hợp lệ trong 14 ngày từ mốc cohort**, ngược lại 0 |
| Mẫu số mỗi ô khu vực–tháng | **1.000 user-tháng** có đủ thời gian và log outcome |
| Độ hạt (grain) | Một user được đếm tối đa một lần **trong mỗi tháng**; có thể xuất hiện lại tháng khác |
| Thời điểm trích xuất | Giả định dữ liệu chốt **31/07/2026**, đủ chín 14 ngày cho cả tháng 6 |
| Chính sách giao diện | Bắc dùng B từ tháng 4, Nam vẫn A |
| Chính sách khác cùng lúc | **Chương trình giảm phí chỉ có ở Bắc** từ tháng 4 |
| Mục tiêu mong muốn | Tác động **riêng của B** lên xác suất hoàn tất |
| Mục tiêu có thể xem xét từ thiết kế hiện tại | Chênh lệch DiD của **gói thay đổi riêng Bắc từ tháng 4** so với đối chứng Nam, với giả định nhận dạng |

Không được coi **12.000 user-tháng** trong 12 ô là chắc chắn **12.000 người khác nhau**. Một người có thể có mặt ở nhiều tháng; hơn nữa quyết định triển khai xảy ra **ở cấp khu vực**, không phải 12.000 lần phân bổ độc lập.

### Cửa sổ dữ liệu cần nhất quán

- Outcome lấy theo **ngày bắt đầu theo dõi của từng người**, cùng 14 ngày ở cả hai khu vực.
- Ngày phân loại `pre/post` phải dùng **mốc can thiệp đã biết**, không lấy ngày người đó lần đầu thấy trang B nếu việc thấy trang là hành vi sau treatment.
- Nếu có đơn hoàn tất nhưng hệ thống chưa đồng bộ, không được vội gán `completed_14d=0`.
- Không loại user sau triển khai chỉ vì họ **không mở giao diện B**, vì có thể chính B làm thay đổi khả năng mở.
- Giữ riêng trạng thái test, lỗi kỹ thuật, đơn hủy, đơn chờ xử lý và trạng thái hoàn tất theo định nghĩa KPI.

Các kiểm soát này thuộc **độ đúng đo lường**. Không có chúng, mọi phép đối chiếu xu hướng đều có nguy cơ phản ánh thay đổi pipeline.

## 3. Bảng số liệu sáu tháng và phép đối soát gốc

Bảng sau chứa toàn bộ số liệu được dùng trong các phép tính chính. Mỗi ô có **1.000 user-tháng đủ điều kiện**.

| Tháng | Pha | Bắc: hoàn tất / 1.000 | Bắc: tỷ lệ | Nam: hoàn tất / 1.000 | Nam: tỷ lệ | Chênh Bắc − Nam |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 2026-01 | Trước | **180/1.000** | **18%** | **160/1.000** | **16%** | **+2 pp** |
| 2026-02 | Trước | **200/1.000** | **20%** | **180/1.000** | **18%** | **+2 pp** |
| 2026-03 | Trước | **220/1.000** | **22%** | **200/1.000** | **20%** | **+2 pp** |
| 2026-04 | Sau | **280/1.000** | **28%** | **220/1.000** | **22%** | **+6 pp** |
| 2026-05 | Sau | **310/1.000** | **31%** | **240/1.000** | **24%** | **+7 pp** |
| 2026-06 | Sau | **340/1.000** | **34%** | **260/1.000** | **26%** | **+8 pp** |

**Lưu ý đơn vị:** “pp” là **điểm phần trăm**, không phải “phần trăm tương đối”. Ví dụ 28% − 22% = **6 pp**.

Đối soát theo pha:

| Khu vực | Thời kỳ | Completed | User-tháng đủ điều kiện | Tỷ lệ |
| --- | --- | ---: | ---: | ---: |
| Bắc | Trước | 180 + 200 + 220 = **600** | **3.000** | **20%** |
| Bắc | Sau | 280 + 310 + 340 = **930** | **3.000** | **31%** |
| Nam | Trước | 160 + 180 + 200 = **540** | **3.000** | **18%** |
| Nam | Sau | 220 + 240 + 260 = **720** | **3.000** | **24%** |

Tổng: **12.000 user-tháng**, **2.790** lượt outcome thành công theo user-tháng (600 + 930 + 540 + 720). Số 2.790 **không phải số người duy nhất** nếu một khách xuất hiện ở nhiều cohort tháng.

Định nghĩa kết quả và mẫu số ở bảng này phải được giữ nguyên cho mọi phép tính bên dưới. Không trộn thêm chiến dịch hoặc số liệu từ một ví dụ độc lập.

## 4. Difference-in-differences hai nhóm và hai giai đoạn

Đặt:

- \(G=1\) cho Bắc, \(G=0\) cho Nam.
- \(Post=1\) trong tháng 4–6, \(Post=0\) trong tháng 1–3.
- \(\bar Y_{g,p}\) là tỷ lệ completed trung bình trên **các user-tháng đủ điều kiện** thuộc nhóm \(g\), pha \(p\).

Ước lượng DiD từ quan sát:

\[
\boxed{
\widehat{DID}
=(\bar Y_{1,post}-\bar Y_{1,pre})
-(\bar Y_{0,post}-\bar Y_{0,pre}).
}
\]

Trong bảng:

\[
\begin{aligned}
\Delta_{\mathrm{Bắc}}&=31\%-20\%=+11\ \text{pp},\\
\Delta_{\mathrm{Nam}}&=24\%-18\%=+6\ \text{pp},\\
\widehat{DID}&=11-6=\boxed{+5\ \text{pp}}.
\end{aligned}
\]

Cách tính bằng **khoảng cách giữa hai khu vực**:

\[
\widehat{DID}
=(31\%-24\%)-(20\%-18\%)
=7-2=\boxed{+5\ \text{pp}}.
\]

Hai công thức phải cho cùng kết quả khi **cùng định nghĩa pha, cùng mẫu số và cùng cách gộp**.

### Phát biểu đúng ở mức dữ liệu

> “Trong bảng giả định, tỷ lệ completed của Bắc tăng thêm **5 điểm phần trăm so với thay đổi của Nam** giữa hai pha.”

**Chưa phải kết luận đúng:**

> “Giao diện B làm tăng completed 5 điểm phần trăm.”

Vì Bắc đồng thời đổi **giao diện** và **chương trình giảm phí**, trong khi DiD chỉ quan sát một **chênh lệch kết quả ròng** giữa hai khu vực qua hai pha.

## 5. Công thức nhân quả: DiD muốn nhận dạng tác động của thế giới nào?

Để diễn giải nhân quả, phải định nghĩa kết quả tiềm năng cho **các chế độ chính sách**.

Gọi:

- \(Y_{gt}(0,0)\): tỷ lệ outcome tiềm năng ở khu vực \(g\), thời kỳ \(t\), **không có giao diện B** và **không có giảm phí mới**.
- \(Y_{gt}(1,0)\): tỷ lệ nếu **có B**, nhưng **không có giảm phí**.
- \(Y_{gt}(0,1)\): tỷ lệ nếu **không có B**, nhưng **có giảm phí**.
- \(Y_{gt}(1,1)\): tỷ lệ nếu **có cả B và giảm phí**.

Trong ví dụ:

- Bắc trước và Nam mọi kỳ đều ở chế độ \((0,0)\) theo thiết kế giả định.
- Bắc sau tháng 4 ở chế độ **\((1,1)\)**.
- **Không có ô khu vực–tháng nào** mà B chạy **một mình** \((1,0)\), hoặc giảm phí chạy **một mình** \((0,1)\).

Với điều kiện nhận dạng DiD và **không có các cú sốc riêng không đo khác**, \(\widehat{DID}\) có thể nhắm đến **hiệu ứng của gói \((1,1)\) so với \((0,0)\)** đối với Bắc trong hậu kỳ.

**Tác động riêng của giao diện** lại là một estimand khác, ví dụ:

\[
\tau_F^{M=0}
=E[Y(1,0)-Y(0,0)\mid G=1,\ post],
\]

hoặc tác động của B **khi giảm phí đang bật**:

\[
\tau_F^{M=1}
=E[Y(1,1)-Y(0,1)\mid G=1,\ post].
\]

Hai đại lượng đó cần các thế giới \((1,0)\) hay \((0,1)\) **không được quan sát** ở đây. Vì vậy, dù DiD cho **+5 pp**, **không thể tách tác động riêng của B** chỉ từ bảng này.

## 6. Xu hướng song song là giả định về kết quả không được can thiệp

Giả định **parallel trends** không có nghĩa hai khu vực phải có tỷ lệ completed **bằng nhau**. Nó nói rằng, nếu **không có thay đổi chính sách cần nghiên cứu**, kết quả tiềm năng của hai nhóm sẽ có **mức thay đổi theo thời gian giống nhau theo thang đo đã chọn**.

Dùng \(Y_t(0,0)\) cho outcome **không B, không giảm phí**. Với một kỳ trước \(s\) và một kỳ sau \(t\):

\[
\boxed{
E[Y_t(0,0)-Y_s(0,0)\mid G=1]
=
E[Y_t(0,0)-Y_s(0,0)\mid G=0].
}
\]

Có thể viết tương đương theo **hiệu mức cố định**:

\[
E[Y_t(0,0)\mid G=1]
-E[Y_t(0,0)\mid G=0]
=
E[Y_s(0,0)\mid G=1]
-E[Y_s(0,0)\mid G=0].
\]

Đây là **giả định phản thực**, vì từ tháng 4 **không quan sát** Bắc trong thế giới **không B và không giảm phí**.

### Điều giả định KHÔNG yêu cầu

- Không yêu cầu **Bắc = Nam về mức**: trước kỳ Bắc luôn cao hơn Nam **2 pp** vẫn có thể phù hợp.
- Không yêu cầu **từng người** có cùng outcome hoặc cùng xu hướng.
- Không yêu cầu tất cả biến nền của hai khu vực giống nhau.
- Không yêu cầu **tỷ lệ hoàn tất đã quan sát của Bắc và Nam tiếp tục song song sau tháng 4**, vì chính tác động của can thiệp có thể tạo khoảng cách.
- Không được suy luận rằng pre-trends đẹp **chứng minh** untreated potential outcomes sẽ song song ở hậu kỳ.

### Thang đo có ý nghĩa

Trong bài ta dùng **chênh lệch tuyệt đối của tỷ lệ completed (điểm phần trăm)**. “Song song theo pp” không nhất thiết là song song theo **log-odds, risk ratio hoặc log của doanh thu**. Nếu đổi thang đo sau khi xem kết quả, estimand và giả định thay đổi.

Doanh nghiệp cần định nghĩa trước: **đang muốn tác động tuyệt đối, tương đối hay trên thang khác?**

## 7. Phép kiểm tra trước can thiệp: đường đi tháng 1–3

Trước tháng 4:

| Khoảng | Bắc | Nam | Chênh giữa hai mức thay đổi |
| --- | ---: | ---: | ---: |
| Tháng 01 → 02 | **18% → 20%**: +2 pp | **16% → 18%**: +2 pp | **0 pp** |
| Tháng 02 → 03 | **20% → 22%**: +2 pp | **18% → 20%**: +2 pp | **0 pp** |
| Mức chênh Bắc − Nam | +2 pp tại 01 | +2 pp tại 02 | +2 pp tại 03 |

Trước triển khai, đường quan sát của Bắc và Nam **cùng tăng 2 pp mỗi tháng**. Khoảng cách **2 pp** không đổi.

Đây là **bằng chứng mô tả hỗ trợ tính hợp lý** của giả định song song trong giai đoạn trước, trên thang điểm phần trăm.

**Nhưng không đủ để khẳng định giả định hậu kỳ đúng.** Có hai lý do độc lập:

1. **Chỉ có ba điểm thời gian**: một xu hướng đẹp trên hai khoảng ngắn không thể loại trừ thay đổi cấu trúc ở tháng 4.
2. **Cú sốc riêng sau can thiệp**: chương trình giảm phí **chỉ ở Bắc** bắt đầu đúng tháng 4; nó không để lại dấu hiệu nào trong xu hướng tháng 1–3.

Cũng có thể có mùa vụ, đợt cải thiện nguồn cung hoặc thay đổi tiếp thị phát sinh riêng ở Bắc tháng 4, ngay cả khi không có giao diện B.

### Một cách đọc đúng biểu đồ

- **Trước 04/2026:** xem độ dốc, mức gap, tính liên tục và những biến cố xảy ra trước triển khai.
- **Từ 04/2026:** xem sự thay đổi gap, nhưng gắn chú thích **giao diện B + giảm phí Bắc**.
- **Không** kẻ một đường “counterfactual chắc chắn” chỉ vì hai đường đã song song trong quá khứ.

Nếu vẽ đồ thị để công bố, phải có **vạch dọc 01/04/2026** và ghi rõ **cả hai thay đổi** tại mốc đó, không chỉ đánh dấu “B released”.

## 8. Event study: đọc các hệ số trước và sau thay đổi

Với hai khu vực và một mốc áp dụng, một dạng minh họa của **event-study DiD** là:

\[
Y_{gt}=\alpha_g+\lambda_t+
\sum_{k\ne -1}\beta_k\,
1(G=1)\,1(t-t_0=k)+\varepsilon_{gt},
\]

trong đó:

- \(t_0\) là tháng **04/2026**, nên \(k=0\) ở tháng 4.
- \(\alpha_g\) là **fixed effect khu vực** (mức khác biệt cố định).
- \(\lambda_t\) là **fixed effect tháng** (cú sốc thời gian chung theo dạng cộng).
- \(k=-1\) (tháng 03/2026) làm **mốc tham chiếu**.
- \(\beta_k\) đo **mức thay đổi gap Bắc − Nam so với tháng 3** theo dữ liệu quan sát, trong đặc tả này.

Từ bảng:

| Event time \(k\) | Tháng | Gap Bắc−Nam | Gap mốc tháng 3 | \(\beta_k\) dạng chênh lệch gap |
| ---: | --- | ---: | ---: | ---: |
| −3 | 2026-01 | +2 pp | +2 pp | **0 pp** |
| −2 | 2026-02 | +2 pp | +2 pp | **0 pp** |
| −1 | 2026-03 | +2 pp | +2 pp | **0 pp (mốc, không ước lượng riêng)** |
| 0 | 2026-04 | +6 pp | +2 pp | **+4 pp** |
| +1 | 2026-05 | +7 pp | +2 pp | **+5 pp** |
| +2 | 2026-06 | +8 pp | +2 pp | **+6 pp** |

**Đọc đúng:**

- Hai **lead** \(k=-3,-2\) bằng 0 trong dữ liệu minh họa, nhất quán với **gap pre không đổi**.
- Ba **lag** \(k=0,1,2\) lần lượt **+4,+5,+6 pp** — mức thay đổi gap ròng tăng dần sau khi **cả B và giảm phí** bắt đầu.
- Mức DiD gộp hậu kỳ **+5 pp** bằng trung bình ba chênh lệch \(4,5,6\) vì số user-tháng mỗi ô bằng nhau.
- **Không gọi các lag là “hiệu ứng riêng của B”** khi giảm phí luôn đi cùng B.

### Cẩn trọng về mô hình thống kê

Bảng này cho **phép tính số học**, không cung cấp sai số chuẩn hoặc p-value đáng tin. Với **một Bắc và một Nam** là hai đơn vị triển khai, không thể dựa vào hàng nghìn người trong 12 ô để tuyên bố có hàng nghìn **cụm độc lập** cho suy luận về rollout khu vực.

## 9. Tại sao kiểm định pre-trend không “chứng minh” parallel trends?

Nhiều dashboard tô xanh khi kiểm định:

\[
H_0:\beta_{-3}=\beta_{-2}=0
\]

có p-value **lớn hơn 0,05**. Tuy nhiên:

- **Không bác bỏ \(H_0\) không phải chứng minh hai xu hướng bằng nhau.**
- Chỉ có **hai khoảng biến động pre**, kiểm định có thể **không đủ power** để phát hiện xu hướng khác nhỏ nhưng quan trọng.
- Khi pre-trend được ước lượng với nhiễu lớn, các CI rộng có thể chứa cả 0 **và độ lệch rất lớn**.
- Hệ số pre chỉ nói về **kỳ trước**, không kiểm chứng được **counterfactual hậu kỳ**.
- Với chỉ **hai khu vực**, kiểm định cluster-robust thông thường không có bảo đảm đáng tin.

**Đánh giá tốt hơn:** xem **đường mức, chênh gap, CI phù hợp, quy mô sai lệch tối đa quan trọng về kinh doanh, số kỳ pre, cơ chế thị trường, hành động đồng thời và độ nhạy**. Không dùng mỗi câu “pretrend p>0,05 nên song song”.

### Một câu thận trọng hơn

> “Các tỷ lệ quan sát trước triển khai của Bắc và Nam cùng tăng 2 pp/tháng và giữ gap 2 pp. Đó là dấu hiệu mô tả nhất quán với xu hướng song song ở giai đoạn trước, nhưng không đủ kiểm chứng giả định về diễn biến **không can thiệp** sau tháng 4.”

Nếu có dữ liệu từ nhiều khu vực và nhiều tháng, có thể ước lượng leads với độ bất định, nhưng **số tháng dài hơn không chữa được** việc hai chính sách khởi động cùng lúc chỉ tại nhóm treatment.

## 10. Các cú sốc thời gian chung khác cú sốc riêng nhóm

DiD loại bỏ một số yếu tố gây nhiễu theo hai chiều:

- **Khác biệt cố định theo khu vực:** Bắc có thể cao hơn Nam **2 pp** do vị trí, điều kiện nền hoặc tập khách, nếu chênh lệch mức ấy ổn định.
- **Thay đổi thời gian chung:** một thay đổi hệ thống thanh toán áp dụng **đồng thời và tương đương trên cùng thang đo** ở cả Bắc/Nam có thể được month fixed effects hấp thụ.
- **Thay đổi riêng một khu vực đúng hậu kỳ:** giảm phí chỉ ở Bắc, vấn đề nguồn cung riêng Bắc, chương trình quảng cáo riêng Bắc — **không** bị loại tự động.

Một mô hình đơn giản:

\[
Y_{gt}=\alpha_g+\lambda_t+
\tau F_{gt}+\gamma M_{gt}+u_{gt},
\]

với:

- \(F_{gt}=1\) khi **giao diện B** hoạt động;
- \(M_{gt}=1\) khi **giảm phí mới** hoạt động;
- \(\tau\) và \(\gamma\) là đóng góp theo mô hình cộng, nếu mô hình đó phù hợp.

Trong bảng, **\(F_{gt}=M_{gt}=1(G=\mathrm{Bắc})1(t\ge04/2026)\)** tại mọi ô. Hai cột chính sách **trùng nhau hoàn toàn**.

Vì vậy dữ liệu chỉ chứa thông tin về **tổng đóng góp** theo mô hình:

\[
\boxed{\tau+\gamma},
\]

chứ không đủ xác định riêng \(\tau\) và \(\gamma\).

**Thêm cả hai biến vào cùng hồi quy không khắc phục được**: xảy ra **đồng tuyến hoàn hảo (perfect collinearity)**. Phần mềm sẽ bỏ một cột hoặc gặp hạng ma trận không đủ; tên hệ số được giữ lại **không làm nó trở thành tác động của B**.

## 11. Hai thế giới cùng tạo ra một bảng: tác động riêng không nhận dạng được

Dưới giả định parallel trends đối với thế giới không có cả hai thay đổi, gap không can thiệp của Bắc so với Nam tiếp tục là **+2 pp**.

Vì Nam có tỷ lệ hậu kỳ **22%, 24%, 26%**, đường phản thực **Bắc không B, không giảm phí** sẽ là:

| Tháng | Nam quan sát | Bắc phản thực \((0,0)\) theo PT | Bắc quan sát \((1,1)\) | Chênh gói |
| --- | ---: | ---: | ---: | ---: |
| 2026-04 | 22% | **24%** | **28%** | **+4 pp** |
| 2026-05 | 24% | **26%** | **31%** | **+5 pp** |
| 2026-06 | 26% | **28%** | **34%** | **+6 pp** |
| **Trung bình** | 24% | **26%** | **31%** | **+5 pp** |

Các **24%, 26%, 28%** trong cột phản thực **không được đo trực tiếp**. Chúng được **suy ra dưới giả định** xu hướng song song; không ghi vào dữ liệu nguồn như outcome thật.

Giả sử tạm thời có mô hình **cộng đơn giản, không có tương tác** giữa B và giảm phí. Có ít nhất hai kịch bản tương thích với **toàn bộ dữ liệu quan sát**:

| Tháng | Tác động gói quan sát/suy ra theo PT | Thế giới A: B | Thế giới A: giảm phí | Thế giới B: B | Thế giới B: giảm phí |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2026-04 | +4 pp | **+4 pp** | 0 pp | **+1 pp** | **+3 pp** |
| 2026-05 | +5 pp | **+5 pp** | 0 pp | **+2 pp** | **+3 pp** |
| 2026-06 | +6 pp | **+6 pp** | 0 pp | **+3 pp** | **+3 pp** |
| Trung bình | **+5 pp** | **+5 pp** | 0 pp | **+2 pp** | **+3 pp** |

Hai thế giới **dẫn đến đúng cùng một bảng tỷ lệ đã thấy**. Ta không quan sát ô “B nhưng không giảm phí” hoặc “giảm phí nhưng không B”, nên không thể biết thế giới nào gần thực tế hơn.

**Điểm học thuật:** ngay cả khi **parallel trends đúng hoàn hảo cho thế giới (0,0)**, tác động **riêng của B** vẫn chưa được nhận dạng vì **chương trình giảm phí đồng thời**.

Nếu còn hiệu ứng tương tác giữa B và giảm phí, việc phân rã tác động chung còn cần một **estimand về tương tác** và dữ liệu/thiết kế tương ứng.

## 12. DAG và dòng thời gian: mô tả đồng thời để không kết luận nhầm

Một sơ đồ minh họa về cách chính sách xảy ra:

~~~mermaid
flowchart LR
    Z["Bắc × từ tháng 4"] --> F["Giao diện B hoạt động"]
    Z --> M["Giảm phí mới hoạt động"]
    F --> Y["Hoàn tất thuê trong 14 ngày"]
    M --> Y
    S["Cú sốc nguồn cung riêng Bắc nếu có"] --> Y
    G["Khác biệt nền khu vực"] --> Y
    L["Xu hướng thời gian chung"] --> Y
~~~

Đây là **sơ đồ giả định để diễn giải**, không chứng minh mọi mũi tên đều có tác động trong dữ liệu thật.

**Dòng thời gian giả định:**

~~~text
2026-01     2026-02     2026-03      2026-04     2026-05     2026-06
   |            |            |             |            |            |
     Trước can thiệp: 3 cohort             Sau: 3 cohort
                                ^
                                +-- Giao diện B bật ở Bắc
                                +-- Giảm phí bật ở Bắc
                                +-- Nam không có hai thay đổi ấy
~~~

Một bản phân tích có thể thiếu sót nếu chỉ lấy **log release giao diện** mà không đối chiếu lịch:

- Khuyến mãi và trợ giá.
- Quy trình thanh toán, kiểm duyệt đơn, phí.
- Chiến dịch CRM, quảng cáo, phân phối email/push.
- Thay đổi nguồn cung, số lượng tài sản và giá bán.
- Phân bổ đội chăm sóc hoặc chính sách hỗ trợ khách.
- Thay đổi định nghĩa trạng thái `COMPLETED`.
- Di cư khách hàng giữa khu vực, thay đổi vùng tính toán.

**Cần một change log có thời điểm, phạm vi khu vực/khách, kỳ hiệu lực và liên kết nguồn xác minh**, không chỉ xác nhận miệng “không có sự kiện lớn”.

## 13. Đồng thời không nhất thiết là confounder có thể “điều chỉnh bằng một cột”

Một phản ứng thường gặp là “thêm biến giảm phí vào mô hình DiD để kiểm soát”. Điều này chỉ hữu ích nếu dữ liệu có **biến thiên độc lập đủ để phân biệt** đóng góp của các chính sách.

Ở ví dụ:

\[
F_{gt}=M_{gt}
\quad \text{cho mọi khu vực–tháng}.
\]

Vì vậy:

- Không có nhóm **B=1, giảm phí=0** để so riêng B trong bối cảnh không giảm phí.
- Không có nhóm **B=0, giảm phí=1** để so riêng B trong bối cảnh có giảm phí.
- Biến giảm phí và biến B **đồng tuyến** theo thiết kế.
- Hồi quy có khu vực FE và tháng FE **không tạo ra một so sánh chưa từng xảy ra**.
- Kiểm soát các biến như **giá sau giảm** hoặc **voucher đã dùng** có thể đưa vào biến trung gian/hậu can thiệp và thay đổi estimand.

**Phải sửa từ thiết kế hoặc có nguồn biến thiên khác**, không chỉ tăng số cột trong bảng. Nếu muốn diễn giải hiệu ứng của **gói chính sách**, có thể chốt gói \((B,\text{giảm phí})\) là treatment và kiểm tra các giả định DiD cho gói. Nhưng cần gọi **đúng tên** và không tự quy công cho B.

## 14. Cách lập danh mục các thay đổi đồng thời

Khi điều tra hậu kỳ, hãy xây một bảng sự kiện tối thiểu:

| Sự kiện cần tìm | Phạm vi | Thời điểm | Khả năng ảnh hưởng Y | Cách kiểm chứng |
| --- | --- | --- | --- | --- |
| Giao diện B | Bắc | 01/04/2026 | Có thể thay đổi hoàn tất | Release/deployment và exposure logs |
| Giảm phí | **Chỉ Bắc** | 01/04/2026 | Có thể tăng hoặc thay đổi thành phần đơn | Quy tắc giá, lịch chiến dịch |
| Thay đổi chung của hệ thống thanh toán | Nếu cả Bắc/Nam | Cùng kỳ | Nếu tác động giống nhau trên thang pp, có thể được FE tháng hấp thụ | Payment release và lỗi theo vùng |
| Thay đổi nguồn cung riêng Bắc | Nếu có | Từ tháng 4 | Có thể tác động trực tiếp hoàn tất | Inventory, giá/độ sẵn có theo khu vực |
| Thay đổi cách tính COMPLETED | Nếu khác khu vực | Bất kỳ | Có thể tạo chênh lệch **giả** do đo lường | Metric version, event mapping |
| Đợt tuyển khách mới ở Bắc | Nếu có | Từ tháng 4 | Thay đổi **thành phần** cohort | Acquisition source, tenure, phân khúc |
| Thay đổi giờ xử lý đơn | Nếu chỉ một vùng | Bất kỳ | Có thể tác động tỷ lệ trong 14 ngày | SLA, hoạt động hỗ trợ |

**Không kết luận sự kiện “đã gây ra hiệu ứng” chỉ vì trùng mốc**, nhưng phải coi đó là **nguồn giải thích cạnh tranh** cho tác động cần ước lượng.

Có thể thêm các trường `owner`, `evidence_url`, `scope_id`, `effective_at`, `end_at`, `magnitude`, `data_as_of`, `status_checked`. Trong bài chỉ dùng các sự kiện giả định; trong báo cáo thực cần dẫn chứng hệ thống đáng tin.

## 15. Composition: cùng 1.000 user-tháng vẫn có thể là hai quần thể khác nhau

Mẫu số bằng **1.000** ở mọi khu vực–tháng giúp đối soát số học, **không bảo đảm cơ cấu khách** không đổi.

Ví dụ sau tháng 4 Bắc có thể thu hút thêm:

- Khách đã thuê nhiều lần, có khả năng hoàn tất cao.
- Khách từ kênh quảng cáo có ưu đãi lớn hơn.
- Khách cần thuê gấp; tỷ lệ hoàn tất nền khác người xem tham khảo.
- Người dùng thiết bị mới hoặc app version khác.
- Khách của một loại tài sản vốn dễ hoàn tất hơn.

Khi đó tỷ lệ completed thay đổi có thể phản ánh cả **composition shift**, không chỉ thay đổi hành vi của cùng loại khách.

### Phép kiểm tra cần làm

So **trước và sau, Bắc và Nam** đối với các biến **xác định trước khi treatment tác động**, chẳng hạn:

- Tỷ trọng khách mới/cũ, lịch sử thuê.
- Kênh acquisition **trước cohort**.
- Loại tài sản hoặc vùng nhỏ theo nguồn trước intervention.
- Thiết bị và app version trước khi thấy giao diện mới.
- Mức sử dụng trước cohort, nếu không bị chiến dịch mới thay đổi.

Nếu quan tâm ATE trên **một quần thể chuẩn cố định**, có thể chuẩn hóa/reweight cơ cấu theo phiên bản đã chọn, kiểm tra overlap và báo độ nhạy.

**Rủi ro:** nếu can thiệp làm thay đổi **ai xuất hiện trong cohort**, việc chuẩn hóa theo thành phần quan sát sau treatment có thể tạo **selection bias** hoặc đổi đối tượng mục tiêu. Không mặc định “điều chỉnh thành phần sau can thiệp” giải quyết mọi vấn đề.

Phải quyết định trước: đang đo tác động lên **cùng tập người đã đủ điều kiện trước rollout**, hay thay đổi tỷ lệ trong **tập người được tạo mới theo từng tháng**?

## 16. Anticipation: trước tháng 4 có chắc chưa bị tác động?

Giả sử từ cuối tháng 3 đội marketing đã thông báo:

> “Đầu tháng 4 Bắc sẽ có giảm phí lớn và giao diện mới.”

Một số khách có thể **hoãn thuê trong tháng 3 để chờ ưu đãi**. Khi đó outcome tháng 3 của Bắc đã bị ảnh hưởng bởi **kỳ vọng can thiệp trong tương lai**.

Nếu dùng tháng 3 làm mốc “chưa xử lý” \(k=-1\), ta có thể dùng một baseline **đã bị anticipation**, khiến DiD/event study bị lệch dù các đường 1–2 trông đẹp.

### Cần phân biệt các mốc

- **Ngày công bố dự kiến**.
- **Ngày bật feature** và phân phối người nhận thực tế.
- **Ngày ưu đãi bắt đầu/được truyền thông**.
- **Ngày khách có thể phản ứng**, kể cả trước lúc ưu đãi áp dụng.
- **Cửa sổ outcome 14 ngày**: một cohort cuối tháng 3 có thể có outcome xảy ra sang đầu tháng 4.

Trong bộ giả định, mỗi cohort theo dõi 14 ngày từ **ngày đầu tháng**, nên tháng 3 không giao với tháng 4 về cửa sổ 14 ngày. Nhưng trong dữ liệu thực nếu cohort bắt đầu bất kỳ ngày nào, cần kiểm tra **overlap cửa sổ** và anticipation.

Nếu có anticipation, có thể thiết kế **cửa sổ đệm (donut/buffer)** hoặc định nghĩa treatment sớm hơn theo thời điểm thông tin bắt đầu tác động. Tuy nhiên thay đổi mốc sau khi xem kết quả đòi báo rõ và làm lại giả định; không chỉ xóa tháng khó giải thích.

## 17. Spillover và chính sách ở Nam: đối chứng có thực sự không chịu tác động?

DiD dựa vào một nhóm đối chứng phản ánh **đường không can thiệp** của nhóm treated. Cần xét liệu Nam có bị ảnh hưởng **gián tiếp**:

- Khách ở Nam chuyển sang thuê tài sản ở Bắc để hưởng giảm phí.
- Chủ tài sản ở Nam đổi giá vì nhu cầu chuyển vùng.
- Marketing Bắc lan sang Nam qua truyền thông.
- Đội chăm sóc hoặc cổng thanh toán có năng lực chung, thay đổi phục vụ Nam.
- Định nghĩa nhóm theo địa chỉ người dùng nhưng giao dịch ở địa chỉ tài sản khác.

Nếu có spillover, outcome đối chứng Nam **không còn là Y(0,0) không bị tác động**. DiD khi đó có thể đánh giá sai ngay cả **hiệu ứng gói**.

### Cách kiểm tra

1. Chốt **đơn vị vùng**: địa chỉ khách, địa chỉ tài sản, nơi thực hiện giao dịch hay thị trường đặt thuê.
2. Xem tỷ lệ **cross-region transactions** trước/sau.
3. Kiểm tra kênh truyền thông, chương trình giảm phí và phạm vi áp dụng coupon.
4. Nếu lan truyền đáng kể, cân nhắc **cluster/market design**, vùng đệm hoặc phương pháp mô hình hóa spillover.
5. Không tự giả định Nam “chưa triển khai” đồng nghĩa “không bị ảnh hưởng”.

**SUTVA/no-interference** là một giả định thiết kế cần được đánh giá, không phải đặc tính bảo đảm bởi bảng dữ liệu.

## 18. Placebo và falsification: tìm bằng chứng chống giả định của mình

Một **placebo test** dùng mốc hoặc outcome **không được kỳ vọng chịu tác động** để xem mô hình có tạo ra “hiệu ứng” giả không.

### 18.1. Placebo về thời điểm trong pre-period

Giả sử tạm coi **tháng 2** là thời điểm “can thiệp giả” trong phần dữ liệu trước tháng 4.

- Gap tháng 1: +2 pp.
- Gap tháng 2: +2 pp.
- Gap tháng 3: +2 pp.

Với tháng 1 làm trước và tháng 2 làm sau giả, placebo DiD:

\[
(20\%-18\%)-(18\%-16\%)
=2-2=\boxed{0\ \text{pp}}.
\]

Hoặc dùng **tháng 2 so tháng 3** cũng cho 0 pp.

**Ý nghĩa:** trong dữ liệu minh họa, không xuất hiện thay đổi gap ở pre-period. **Không** chứng minh không có cú sốc riêng ở tháng 4 và **không tách được** B với giảm phí.

### 18.2. Placebo outcome

Có thể tìm một outcome **đã định nghĩa trước** mà giao diện B/giảm phí **không thể tác động trực tiếp hoặc gián tiếp**, nhưng lại nhạy với những thay đổi nguồn dữ liệu hoặc thành phần khách có thể gây nhiễu.

Ví dụ: một chỉ số hành vi **đã hoàn thành hoàn toàn trước khi khách vào cohort** (được lấy từ snapshot cũ), nếu cách xây cohort không làm chọn mẫu theo chỉ số ấy. Một chênh lệch hậu kỳ bất thường trên chỉ số này có thể chỉ ra **composition shift**.

Cẩn thận: không chọn bừa tỷ lệ hủy sau tháng 4 làm “negative control”, vì cả giao diện mới và giảm phí **đều có thể ảnh hưởng hủy**.

### 18.3. Placebo groups

Nếu có nhiều khu vực đối chứng không được triển khai, có thể áp dụng một mốc “treatment giả” cho từng khu vực để xem DiD thường tạo dao động bao nhiêu **trong vùng không can thiệp**.

Nhưng bộ bài chỉ có **một Bắc và một Nam**, nên không tạo được phân phối placebo across many regions một cách đáng tin từ dữ liệu này.

**Một placebo thành công là bằng chứng hỗ trợ chứ không là chứng chỉ nhân quả; một placebo thất bại cần điều tra sâu.**

## 19. Hồi quy fixed effects: công thức và giới hạn

Một đặc tả DiD hai nhóm/hai pha:

\[
Y_{igt}=\alpha+\eta G_g+\lambda Post_t+
\beta(G_g\times Post_t)+\epsilon_{igt}.
\]

Với:

- \(i\): user-tháng;
- \(g\): khu vực;
- \(t\): kỳ;
- \(G_g=1\) cho Bắc;
- \(Post_t=1\) từ tháng 4;
- \(\beta\): hệ số tương tác DiD.

Ở dữ liệu cân bằng theo bốn ô và mô hình tuyến tính của **tỷ lệ**, hệ số tương tác là:

\[
\boxed{\hat\beta=+0{,}05}.
\]

Trong dữ liệu nhiều tháng, có thể viết với **khu vực fixed effects và month fixed effects**:

\[
Y_{igt}=\alpha_g+\lambda_t+\beta D_{gt}+\epsilon_{igt},
\quad D_{gt}=1(g=\mathrm{Bắc},\,t\ge04/2026).
\]

**Cảnh báo quan trọng:**

- Hệ số \(\beta\) của mô hình này là **tác động được gán cho biến treatment sau khi trừ mức khu vực và tháng**, **không tự chứng minh nhân quả**.
- Nếu `feature_on` và `discount_on` giống hệt \(D_{gt}\), không thể ước lượng riêng hai hệ số.
- Thêm **linear trend riêng mỗi vùng** có thể thay đổi kết quả mạnh với chỉ ba tháng pre, nhưng không tạo được sự thật phản thực hậu kỳ.
- Kiểm định ý nghĩa thống kê cần xử lý **mức triển khai khu vực**, serial correlation, cấu trúc panel/repeated cross-sections và số cụm. OLS trên 12.000 user-tháng với SE độc lập theo user **không hợp lệ** để khẳng định tác động của chính sách khu vực khi chỉ có hai vùng.

### Không tự đổi sang logistic regression rồi đọc tương tác là pp DiD

Với outcome nhị phân, tương tác trong **logit** không đơn giản bằng chênh lệch **điểm phần trăm** của DiD; phi tuyến của link làm khác estimand. Nếu mục tiêu là **chênh lệch xác suất tuyệt đối**, cần dự đoán margin thích hợp hoặc phương pháp DiD đã xác định trên thang đo đó.

## 20. Độ bất định: 1 treated cluster và 1 control cluster là vấn đề lớn

Mỗi tháng có **1.000 user-tháng** ở mỗi vùng, nhưng can thiệp được quyết định **theo vùng**. Nếu các cú sốc không quan sát được xuất hiện chung trong vùng và kéo dài theo tháng:

- Quan sát trong cùng vùng có thể **tương quan**.
- Quan sát theo các tháng có thể **serial correlation**.
- Một user xuất hiện ở nhiều tháng gây phụ thuộc trong panel.
- Số “đơn vị can thiệp độc lập” không phải 12.000, thậm chí trong ví dụ chỉ có **hai vùng**.

Với **một treated và một control cluster**, sai số chuẩn cluster-robust tiệm cận thông thường **không đáng tin**; chưa thể tuyên bố CI hoặc p-value đạt chuẩn nhân quả từ bảng tổng hợp này.

**Bài không tạo ra p-value hay 95% CI giả** cho con số +5 pp. Đó là **ước lượng mô tả theo thiết kế DiD**, với các giới hạn rất lớn.

### Trong nghiên cứu thực cần làm gì?

- Nếu khả thi, mở rộng sang **nhiều khu vực độc lập**, đủ thời kỳ trước/sau.
- Nếu triển khai có thể được ngẫu nhiên hóa ở cấp vùng, dùng **thiết kế randomization** và suy luận phù hợp.
- Chọn phương pháp phương sai theo **đơn vị áp dụng chính sách** và cấu trúc lặp, không mặc định user-level SE.
- Khi số cụm nhỏ, tham khảo **randomization inference, phép thử theo thiết kế, phương pháp small-sample hợp lệ** theo cấu trúc cụ thể; không mặc nhiên cluster bootstrap thông thường sẽ cứu.
- Kiểm tra sự nhạy với một khu vực đối chứng, một kỳ hoặc một cú sốc riêng.

**Nhiều người dùng cải thiện độ chính xác của tỷ lệ trong ô, nhưng không thay thế số lượng đơn vị chính sách độc lập.**

## 21. Sensitivity analysis cho cú sốc riêng sau triển khai

Có thể định lượng độ nhạy bằng một tham số **chưa quan sát được**:

- \(\gamma\): **đóng góp trung bình ròng của giảm phí hoặc cú sốc riêng Bắc khác** vào chênh lệch DiD, tính bằng pp.
- \(\tau_F\): đóng góp của riêng giao diện B nếu chấp nhận **giả định cộng**, không có tương tác và parallel trends đúng cho thế giới không cả hai thay đổi.

Trong mô hình độ nhạy đơn giản:

\[
\boxed{\widehat{DID}\approx\tau_F+\gamma},
\]

nên:

\[
\boxed{\tau_F\approx5\ \text{pp}-\gamma}.
\]

**Các giá trị sau là giả định thử độ nhạy, không phải số liệu đo được:**

| Giả định \(\gamma\) | Tác động riêng B suy ra theo giả định | Diễn giải |
| ---: | ---: | --- |
| **0 pp** | **+5 pp** | Giảm phí/cú sốc khác không đóng góp |
| **+1 pp** | **+4 pp** | Một phần hiệu ứng ròng do thay đổi đồng thời |
| **+3 pp** | **+2 pp** | B còn đóng góp dương nhỏ |
| **+5 pp** | **0 pp** | Tất cả DiD có thể do yếu tố đồng thời |
| **+7 pp** | **−2 pp** | B có thể bất lợi dù DiD gộp dương |

Nếu \(\gamma\) có thể là âm (ví dụ nguồn cung giảm riêng ở Bắc), tác động B theo mô hình cộng có thể **lớn hơn** +5 pp; không nên luôn giả định cú sốc đồng thời cùng hướng.

### Sensitivity analysis trả lời điều gì?

- “Phải giả định đóng góp của giảm phí lớn bao nhiêu để tác động B **không còn dương**?” → **+5 pp** trung bình.
- “Có dữ liệu nào đủ sức ràng buộc \(\gamma\) trong khoảng tin cậy?” → Cần thêm biến thiên, thí nghiệm hoặc bằng chứng bên ngoài có liên quan.
- “Nếu có tương tác B×giảm phí?” → Phép trừ đơn giản **không còn đủ**; cần mô hình/estimand khác.

**Không chọn \(\gamma\) theo niềm tin rồi công bố \(\tau_F\) như số đã đo.** Ghi rõ đó là **phân tích giả định, không phải kết quả nhận dạng riêng của B**.

## 22. Thiết kế nào giúp tách giao diện và giảm phí?

### 22.1. Thí nghiệm hai nhân tố (factorial 2×2)

Nếu tính khả thi, quyền riêng tư và khả năng ảnh hưởng chéo cho phép, ngẫu nhiên hóa:

| Nhánh | Giao diện B | Giảm phí |
| --- | --- | --- |
| 00 | Không | Không |
| 10 | Có | Không |
| 01 | Không | Có |
| 11 | Có | Có |

Khi có dữ liệu ở cả bốn điều kiện và randomization phù hợp, ta có thể ước lượng:

- Tác động B **khi không giảm phí**: \(E[Y(1,0)-Y(0,0)]\).
- Tác động B **khi có giảm phí**: \(E[Y(1,1)-Y(0,1)]\).
- Tác động của giảm phí ở các trạng thái giao diện.
- **Tương tác** giữa B và giảm phí nếu đủ power.

Nếu việc giảm phí chỉ áp dụng được ở **cấp khu vực**, cần thiết kế factorial ở **cấp khu vực/cluster** hoặc thiết kế phù hợp; không được ngẫu nhiên hóa user rồi bỏ qua spillover giá hoặc nguồn cung.

### 22.2. Giữ giảm phí giống nhau giữa hai nhánh giao diện

Nếu cả hai nhóm A/B trong **cùng khu vực và thời gian** đều nhận giảm phí giống nhau, và giao diện được phân bổ ngẫu nhiên trước outcome, ta có thể đo tác động B **trong bối cảnh đang có giảm phí**. Điều đó không mặc định cho tác động B **khi không giảm phí**, nếu có tương tác.

### 22.3. Thêm đối chứng có giảm phí nhưng không B

Một khu vực khác có **giảm phí giống Bắc** nhưng chưa bật B có thể giúp tạo biến thiên tách hai chính sách. Tuy nhiên, cần kiểm tra **tính so sánh, trend giả định, spillover và thành phần**, không tự kết luận bổ sung một khu vực là đủ.

### 22.4. Staggered rollout có lý do và đủ dữ liệu

Nếu B/giảm phí có thể triển khai ở **những thời điểm khác nhau giữa nhiều vùng**, có thể tận dụng khác biệt timing, với điều kiện **không có anticipation, lựa chọn thời điểm không thiên lệch theo outcome và phương pháp DiD phù hợp**.

Không “cố ý hoãn” một chính sách quan trọng khi có rủi ro an toàn hoặc quyền lợi người dùng; mọi thiết kế phải được phê duyệt theo yêu cầu nghiệp vụ.

### 22.5. Nếu không thay được thiết kế

Báo cáo phạm vi đã quan sát: **tín hiệu +5 pp của rollout theo gói**, không gắn riêng cho B; thu thập log đầy đủ, phân tích độ nhạy, rồi đề xuất kiểm chứng riêng trong một đợt thử nghiệm khả thi hơn.

## 23. Staggered adoption: cẩn trọng với two-way fixed effects thông thường

Trong trường hợp chỉ có **hai khu vực và cùng một mốc triển khai**, phép tính DiD hai nhóm của bài là đơn giản. Nhưng nhiều doanh nghiệp có **nhiều cohort áp dụng khác thời điểm** (*staggered adoption*).

Với hiệu ứng biến thiên theo **cohort** hoặc **thời gian kể từ rollout**, một mô hình **two-way fixed effects (TWFE)** đơn giản có thể dùng các nhóm **đã được điều trị** làm đối chứng cho nhóm mới điều trị và tạo **trọng số không mong muốn**, thậm chí trọng số âm trong một số phân rã.

### Quy tắc chọn mô hình cần nhớ

- Xác định **cohort nhận treatment lần đầu** và thời điểm hiệu lực thật.
- Ưu tiên so với nhóm **chưa nhận treatment** (*not-yet-treated*) hoặc **không bao giờ nhận** (*never-treated*) khi nhóm ấy phù hợp và còn dữ liệu.
- Cân nhắc các ước lượng **group-time ATT** hoặc event study vững với **heterogeneous treatment effects** theo thiết kế; tránh tự coi hệ số TWFE chung là bình quân ATT có trọng số hợp lý trong mọi tình huống.
- Kiểm tra anticipation và thay đổi đồng thời **theo từng cohort**.
- Báo cách tổng hợp ATT qua thời gian và cohort, trọng số/quần thể mục tiêu, không chỉ một hệ số.

**Bài toán đồng thời vẫn tồn tại:** nếu mọi khu vực đều bật B và giảm phí đúng cùng kỳ của mỗi cohort, thì staggered DiD cũng khó **tách riêng B** vì hai chính sách vẫn đi đôi.

## 24. Python/pandas: dữ liệu tự chứa, chênh lệch DiD và event time

Code dưới đây chỉ tính **thống kê mô tả và DiD trên bảng giả định**. Nó **không chạy hồi quy suy luận nhân quả** và không bịa p-value khi số khu vực triển khai quá ít.

~~~python
import numpy as np
import pandas as pd

months = [
    "2026-01", "2026-02", "2026-03",
    "2026-04", "2026-05", "2026-06",
]
control_counts = [160, 180, 200, 220, 240, 260]
treated_counts = [180, 200, 220, 280, 310, 340]

# Một dòng cho một ô khu vực x tháng; 1.000 user-tháng/ô.
rows = []
for month, c_n, t_n in zip(months, control_counts, treated_counts):
    rows.append({
        "month": month,
        "region": "Nam",
        "eligible_n": 1000,
        "completed_n": c_n,
    })
    rows.append({
        "month": month,
        "region": "Bac",
        "eligible_n": 1000,
        "completed_n": t_n,
    })

df = pd.DataFrame(rows)
df["post"] = df["month"].ge("2026-04")
df["rate"] = df["completed_n"] / df["eligible_n"]

assert len(df) == 12
assert not df.duplicated(["region", "month"]).any()
assert (df["eligible_n"] == 1000).all()
assert (
    (df["completed_n"] >= 0)
    & (df["completed_n"] <= df["eligible_n"])
).all()
assert df["eligible_n"].sum() == 12000
assert df["completed_n"].sum() == 2790

# 1) Pooled 2x2 means theo số user-tháng.
phase = (
    df.groupby(["region", "post"], as_index=False)
      .agg(
          eligible_n=("eligible_n", "sum"),
          completed_n=("completed_n", "sum"),
      )
)
phase["rate"] = phase["completed_n"] / phase["eligible_n"]
rate = phase.set_index(["region", "post"])["rate"]

t_pre = rate.loc[("Bac", False)]
t_post = rate.loc[("Bac", True)]
c_pre = rate.loc[("Nam", False)]
c_post = rate.loc[("Nam", True)]

did = (t_post - t_pre) - (c_post - c_pre)

assert np.isclose(t_pre, 0.20)
assert np.isclose(t_post, 0.31)
assert np.isclose(c_pre, 0.18)
assert np.isclose(c_post, 0.24)
assert np.isclose(did, 0.05)

# 2) Event-time descriptive: gap so với tháng 3.
wide = df.pivot(
    index="month", columns="region", values="rate"
).sort_index()
wide["gap"] = wide["Bac"] - wide["Nam"]
ref_gap = wide.loc["2026-03", "gap"]
wide["gap_change_vs_2026_03"] = wide["gap"] - ref_gap

expected_gap = [0.02, 0.02, 0.02, 0.06, 0.07, 0.08]
expected_change = [0.00, 0.00, 0.00, 0.04, 0.05, 0.06]

assert np.allclose(wide["gap"].to_numpy(), expected_gap)
assert np.allclose(
    wide["gap_change_vs_2026_03"].to_numpy(), expected_change
)

# 3) Đường counterfactual CHỈ DƯỚI GIẢ ĐỊNH parallel trends.
# Không được ghi các giá trị này như outcome quan sát.
wide["bac_no_bundle_assumed"] = wide["Nam"] + ref_gap
post_gap_changes = (
    wide.loc[wide.index >= "2026-04", "gap_change_vs_2026_03"]
)
assert np.allclose(post_gap_changes.to_numpy(), [0.04, 0.05, 0.06])
assert np.isclose(post_gap_changes.mean(), did)

# 4) Placebo hoàn toàn trong pre-period.
placebo_feb = (
    wide.loc["2026-02", "gap"] - wide.loc["2026-01", "gap"]
)
placebo_mar = (
    wide.loc["2026-03", "gap"] - wide.loc["2026-02", "gap"]
)
assert np.isclose(placebo_feb, 0.0)
assert np.isclose(placebo_mar, 0.0)

print("2x2 means:")
print(phase)
print("Event-time descriptive table:")
print(wide)
print("DiD in percentage points:", did * 100)
print("Pre-placebo changes in pp:", 100 * placebo_feb, 100 * placebo_mar)
~~~

**Đọc kết quả code theo đúng phạm vi:**

- `did=0.05` là **+5 pp chênh lệch DiD quan sát**.
- `gap_change_vs_2026_03` ở hậu kỳ là **+4, +5, +6 pp** so với tháng 3.
- `bac_no_bundle_assumed` là **đường phản thực dựa trên giả định**; không có quan sát hậu kỳ Bắc không B/không giảm phí.
- `placebo_feb=placebo_mar=0` trong pre **không chứng minh** untreated trends sẽ song song sau tháng 4.
- Không được dùng `did=+5pp` để báo “tác động riêng giao diện B” khi chính sách giảm phí đồng thời không tách được.

### Tại sao không có kiểm định t/p cho +5 pp?

Vì code chỉ có **một vùng treated và một vùng control** và không mô hình hóa cơ chế ngẫu nhiên hóa hay số cụm đủ cho inference. Việc dùng `stats.ttest_ind` trên 6 tỷ lệ tháng hoặc coi 12.000 user-tháng độc lập sẽ tạo **độ tin cậy không phù hợp** với cấp rollout và serial correlation.

## 25. R: tính DiD, gap trước và chuỗi thay đổi sau bằng cùng số liệu

Đoạn R dưới đây độc lập, dùng **base R** và đúng 12 ô ở mục 3:

~~~r
months <- c(
  "2026-01", "2026-02", "2026-03",
  "2026-04", "2026-05", "2026-06"
)
control_counts <- c(160, 180, 200, 220, 240, 260)
treated_counts <- c(180, 200, 220, 280, 310, 340)

# rbind + as.vector đi theo cột:
# Nam 01, Bac 01, Nam 02, Bac 02, ...
d <- data.frame(
  month = rep(months, each = 2),
  region = rep(c("Nam", "Bac"), times = 6),
  eligible_n = rep(1000L, times = 12),
  completed_n = as.vector(rbind(control_counts, treated_counts)),
  stringsAsFactors = FALSE
)

d$post <- d$month >= "2026-04"
d$rate <- d$completed_n / d$eligible_n

stopifnot(
  nrow(d) == 12L,
  sum(d$eligible_n) == 12000L,
  sum(d$completed_n) == 2790,
  !anyDuplicated(paste(d$region, d$month)),
  all(d$completed_n <= d$eligible_n)
)

agg <- aggregate(
  cbind(completed_n, eligible_n) ~ region + post,
  data = d,
  FUN = sum
)
agg$rate <- agg$completed_n / agg$eligible_n

get_rate <- function(region_name, is_post) {
  idx <- agg$region == region_name & agg$post == is_post
  stopifnot(sum(idx) == 1L)
  agg$rate[idx]
}

t_pre <- get_rate("Bac", FALSE)
t_post <- get_rate("Bac", TRUE)
c_pre <- get_rate("Nam", FALSE)
c_post <- get_rate("Nam", TRUE)
did <- (t_post - t_pre) - (c_post - c_pre)

stopifnot(
  isTRUE(all.equal(t_pre, 0.20)),
  isTRUE(all.equal(t_post, 0.31)),
  isTRUE(all.equal(c_pre, 0.18)),
  isTRUE(all.equal(c_post, 0.24)),
  isTRUE(all.equal(did, 0.05))
)

# Bảng gap theo tháng và event-time chênh so mốc 03/2026.
wide <- reshape(
  d[, c("month", "region", "rate")],
  idvar = "month",
  timevar = "region",
  direction = "wide"
)
wide <- wide[order(wide$month), ]
wide$gap <- wide$rate.Bac - wide$rate.Nam
ref_gap <- wide$gap[wide$month == "2026-03"]
wide$change_from_ref <- wide$gap - ref_gap

stopifnot(
  isTRUE(all.equal(wide$gap,
                   c(0.02, 0.02, 0.02, 0.06, 0.07, 0.08))),
  isTRUE(all.equal(wide$change_from_ref,
                   c(0.00, 0.00, 0.00, 0.04, 0.05, 0.06))),
  isTRUE(all.equal(
    mean(wide$change_from_ref[wide$month >= "2026-04"]),
    did
  ))
)

print(agg)
print(wide)
cat("Descriptive DiD (pp):", 100 * did, "\n")
~~~

Một lần nữa, **đồng nhất kết quả tính toán không phải xác minh giả định nhân quả**. R và Python đang tính đúng đại lượng DiD trên cùng bảng; chuyện có được gọi đó là ATT của một chính sách riêng hay không nằm ở **thiết kế và nhận dạng**.

## 26. SQL: xây bảng tỷ lệ đúng grain trước khi phân tích xu hướng

Trong hệ thống dữ liệu giả định, ta có:

- `cohort_users(user_id, region, cohort_at, is_test)`: một user cho mỗi cohort tháng và vùng, thời điểm theo dõi từ `cohort_at`.
- `rental_orders(user_id, completed_at, status, is_test)`: có thể nhiều đơn trên mỗi user.

Ví dụ PostgreSQL định nghĩa outcome **một cờ/user-tháng**, dùng `EXISTS` thay vì JOIN nhân dòng đơn:

~~~sql
-- Minh họa cấu trúc, KHÔNG giả định bảng này đã tồn tại.
-- Cần xác nhận timestamp with time zone, timezone và cohort rules.
WITH user_frame AS (
    SELECT
        user_id,
        region,
        cohort_at,
        DATE_TRUNC(
            'month',
            cohort_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start
    FROM cohort_users
    WHERE is_test = FALSE
      AND region IN ('Bac', 'Nam')
      AND cohort_at >= TIMESTAMPTZ '2025-12-31 17:00:00+00'
      AND cohort_at <  TIMESTAMPTZ '2026-06-30 17:00:00+00'
),
outcomes AS (
    SELECT
        f.user_id,
        f.region,
        f.month_start,
        CASE WHEN EXISTS (
            SELECT 1
            FROM rental_orders AS o
            WHERE o.user_id = f.user_id
              AND o.status = 'COMPLETED'
              AND o.is_test = FALSE
              AND o.completed_at >= f.cohort_at
              AND o.completed_at < f.cohort_at + INTERVAL '14 days'
        ) THEN 1 ELSE 0 END AS completed_14d
    FROM user_frame AS f
)
SELECT
    TO_CHAR(month_start, 'YYYY-MM') AS month,
    region,
    CASE WHEN month_start >= DATE '2026-04-01'
         THEN TRUE ELSE FALSE END AS post,
    COUNT(*) AS eligible_n,
    SUM(completed_14d) AS completed_n,
    ROUND(
        100.0 * SUM(completed_14d) / NULLIF(COUNT(*), 0),
        2
    ) AS completed_rate_pct
FROM outcomes
GROUP BY month_start, region
ORDER BY month_start, region;
~~~

### Kiểm tra trước khi dùng SQL cho dữ liệu thật

1. `cohort_users` phải có **một dòng trên (user_id, tháng cohort)** theo quy tắc, không phải mỗi lần hiển thị giao diện.
2. `cohort_at` thực sự là **mốc theo dõi từ ngày đầu tháng** nếu muốn tái tạo đúng bộ ví dụ; nếu cohort là ngày bất kỳ, cần xử lý theo thực tế và đo maturation.
3. Mọi user phải có **đủ 14 ngày quan sát và dữ liệu hoàn chỉnh** trước cutoff; SQL minh họa không tự kiểm tra watermark nguồn.
4. Không mất người không có đơn `COMPLETED` vì **INNER JOIN**.
5. `is_test`, trạng thái COMPLETED và các loại đơn phải đồng nhất giữa khu vực và kỳ.
6. Mã vùng thiếu/chưa duyệt phải được đối soát riêng, không tự lọc bỏ rồi vẫn gọi là cả quần thể.
7. Nếu user có thể vào nhiều cohort tháng, cần xác định có **cửa sổ outcome chồng lấn** hay không.
8. Kiểm tra **lịch giảm phí và lịch rollout** từ nguồn quản lý thay đổi độc lập; chỉ bảng outcome không cho biết đầy đủ treatment.
9. Vùng dùng để phân tích phải nhất quán: địa chỉ người dùng, tài sản hay thị trường; không được đổi định nghĩa giữa pre/post.
10. Nhóm `Bac` và `Nam` trong SQL là **mã giả định**, không phải mapping khu vực thực của doanh nghiệp.

Đọc xong bảng SQL phải kiểm tra ra **12 ô**, tổng user-tháng và outcome đúng kỳ. Một bảng chuẩn **không chứng minh xu hướng song song**, nhưng là điều kiện cần để đánh giá nó.

## 27. Quy trình đánh giá xu hướng song song và đồng thời từng bước

### Bước 1 — Viết estimand trước công thức

- Mục tiêu là tác động **riêng của giao diện** hay **cả gói giao diện + giảm phí**?
- Kết quả là tỷ lệ hoàn tất trên **user-tháng đủ điều kiện**, không phải số đơn?
- Đối tượng áp dụng là khu vực Bắc, hai khu vực hay toàn bộ thị trường?
- Tác động hậu kỳ trung bình **ba tháng** hay tháng cụ thể?
- Thang đo là **pp**, tương đối hay logit?

### Bước 2 — Dựng timeline điều trị và mọi thay đổi khác

Lưu ngày công bố, ngày bật, phạm vi vùng, cohort bị ảnh hưởng, chính sách phí, nguồn cung, CRM, hỗ trợ, dữ liệu trạng thái. Nêu rõ sự kiện trùng **01/04/2026**.

### Bước 3 — Kiểm tra dữ liệu và composition

- Một user-tháng một outcome.
- Các kỳ cùng window và dữ liệu chín.
- Không có thay đổi metric schema hoặc mapping vùng.
- Cohort theo intent, loại tài sản, kênh, khách mới/cũ có drift bất thường không?
- Mẫu số, missingness và giao dịch xuyên vùng có cân đối không?

### Bước 4 — Vẽ trước, tính pretrend sau

Vẽ **tỷ lệ của từng nhóm** và **gap Bắc−Nam** với mốc treatment. Xem mức nền, độ dốc, có anticipation hoặc cú sốc trước hay không. Có nhiều tháng trước càng tốt nếu nguồn tin cậy; không tối đa hóa số tháng bằng dữ liệu không còn tương đồng.

### Bước 5 — Kiểm tra lựa chọn đối chứng

Nam có tương đồng về cơ chế nguồn cung, chính sách, xu hướng, phiên bản dữ liệu và khả năng chịu tác động gián tiếp không? Có nhiều đối chứng phù hợp hơn không? Nếu không, giới hạn suy rộng của chỉ hai khu vực phải được nêu rõ.

### Bước 6 — Tính DiD và các chênh lệch động

Tính từ số liệu gốc: **+5 pp tổng**, **+4/+5/+6 pp hậu kỳ**, pre gap **+2 pp**. Đối chiếu hai cách tính DiD.

### Bước 7 — Thử falsification và sensitivity

Placebo pre, negative controls hợp lý, thử bỏ kỳ/vùng nếu có nhiều vùng, alternative comparison groups, sensitivity với cú sốc riêng \(\gamma\), xử lý compositional changes. Nếu cú sốc trùng hoàn toàn với B, ghi **không nhận dạng tác động riêng**.

### Bước 8 — Kết luận theo mức bằng chứng

Báo rõ **ước lượng quan sát**, **điều kiện cần cho nhận dạng tác động gói**, **lỗ hổng tách riêng B**, **độ bất định chưa ước lượng đáng tin** và **thiết kế kiểm chứng tiếp theo**.

**Không chuyển từ “pretrends trông đẹp” tới “chứng minh feature tạo tác động” trong một câu.**

## 28. Mẫu sổ ghi giới hạn (limitation register) cho phân tích DiD

| ID | Phát hiện hoặc giả định | Bằng chứng hiện tại | Tác động đối với kết luận | Mức xử lý |
| --- | --- | --- | --- | --- |
| L01 | Pre-trends gần song song | Gap +2 pp trong 01–03 | Hỗ trợ trực giác, **không kiểm chứng hậu kỳ** | Thêm lịch sử và đối chứng |
| L02 | Hai chính sách trùng thời điểm | B và giảm phí cùng Bắc 01/04 | **Không tách được hiệu ứng riêng B** | Thiết kế có biến thiên độc lập |
| L03 | Chỉ 1 vùng treated/1 control | 2 khu vực trong dữ liệu | Không có SE cluster-robust đáng tin cho rollout | Nhiều vùng/thiết kế theo cụm |
| L04 | Có thể thay đổi cơ cấu khách | Chưa kiểm tra biến nền theo vùng/tháng | Có thể tạo xu hướng giả | Audit composition và reweight có lý do |
| L05 | Có thể có spillover | Khách/nguồn cung qua vùng chưa kiểm tra | Đối chứng có thể bị tác động | Kiểm tra giao dịch xuyên vùng |
| L06 | Anticipation | Chưa xác minh thông báo tháng 3 | Pre baseline có thể đã chịu tác động | Kiểm tra timeline thông báo |
| L07 | Chất lượng outcome | Cần xác minh COMPLETED/14 ngày | Tỷ lệ có thể bị lệch do nguồn | Snapshot/metric QA |
| L08 | Các thay đổi khác | Chưa có change log đầy đủ | Cú sốc riêng làm lệch DID của gói | Lịch chiến dịch/giá/nguồn cung |
| L09 | Khả năng áp dụng rộng | Hai vùng/tháng giả định | Không ngoại suy mọi thị trường | Kiểm chứng trên cohort khác |

Một **giới hạn hữu ích** phải nêu **điều đã biết, điều chưa biết, hệ quả đối với estimand và hành động cần thực hiện**. Không chỉ viết chung “có thể có bias”.

### Mức khẳng định được phép

- **Mô tả:** “Chênh lệch DiD theo số liệu là **+5 pp**.”
- **Có điều kiện:** “Nếu untreated trends song song, không có spillover, composition/mapping ổn định và không có cú sốc riêng khác, DiD nhắm **hiệu ứng gói chính sách**.”
- **Không được khẳng định:** “Giao diện B có **tác động riêng +5 pp**.”
- **Chưa được khẳng định:** “Kết quả có ý nghĩa thống kê ở mức 5%”, vì ví dụ không có **thiết kế suy luận với đủ cụm** và không tính CI/p phù hợp.
- **Khuyến nghị:** “Tách biến thiên giao diện khỏi giảm phí qua A/B/factorial hoặc thiết kế theo khu vực đủ số cụm, sau đó tái đánh giá.”

## 29. Lỗi thường gặp và cách sửa

| Lỗi thường gặp | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| “Hai đường pre song song nên DiD đã chắc đúng” | PT hậu kỳ phản thực không quan sát được | Nêu giả định, bối cảnh và sensitivity |
| “Hai mức pre phải bằng nhau” | PT nói về **thay đổi**, không phải mức | Kiểm tra gap/độ dốc, không ép baseline bằng |
| “Pretest p>0,05 nghĩa là chứng minh PT” | Không bác bỏ khác với xác nhận | Xem CI/power, thời kỳ và ngưỡng sai lệch |
| “Đưa thêm biến giảm phí vào hồi quy là xong” | B và giảm phí trùng nhau hoàn toàn | Thiết kế thêm ô (1,0)/(0,1) |
| “Event-study lags là tác động của B” | Lags đo chênh lệch ròng của gói | Gọi tên gói, kiểm tra concurrent changes |
| “Month FE chữa mọi cú sốc thời gian” | FE chỉ loại cú sốc **chung dạng phù hợp** | Điều tra cú sốc riêng nhóm |
| “City FE chữa mọi khác biệt vùng” | FE không loại biến đổi theo thời gian | Kiểm tra thay đổi thành phần/nguồn cung |
| “12.000 user-tháng tức 12.000 đơn vị rollout” | Chỉ có 2 vùng chịu quy tắc rollout | Xác định cấp chính sách và cụm |
| “SE user-level đủ với 1 treated city” | Phụ thuộc trong cụm, few clusters | Thiết kế nhiều vùng, inference phù hợp |
| “Mẫu số 1.000 mỗi ô nghĩa là cùng người” | Có thể khác composition | Kiểm tra unique user và biến nền |
| “Bỏ user không mở B là hợp lý” | Điều kiện hóa hậu treatment | Dùng phân bổ theo khu vực/cohort, định nghĩa ITT |
| “Đưa click B vào covariate” | Có thể mediator/collider | Chọn covariate trước treatment theo DAG |
| “Nam không có B nên hoàn toàn không chịu tác động” | Spillover qua giá/nguồn cung | Kiểm tra cross-market transactions |
| “Placebo=0 chứng minh causal” | Placebo không kiểm chứng cú sốc mới ở tháng 4 | Coi là một kiểm tra hỗ trợ |
| “DID=5 pp là chắc chắn tăng 5% doanh thu” | KPI tỷ lệ khác doanh thu, pp khác % | Định nghĩa quy đổi chi phí/đơn/hóa đơn |
| “Cùng mốc đổi hai chính sách vẫn tách được với TWFE” | Thiếu biến thiên độc lập | Thiết kế factorial/stagger phù hợp |
| “Dùng logistic interaction là pp DiD” | Link phi tuyến khác thang đo | Dựng marginal effects đúng estimand |
| “Xem dữ liệu rồi đổi mốc rollout cho kết quả đẹp” | Lựa chọn hậu kiểm có thể bias | Mốc theo log chính sách, báo sensitivity |
| “Chạy nhiều giả thuyết và chỉ báo cái đạt” | Multiplicity/selection reporting | Kế hoạch KPI, phân khúc và kiểm định |
| “Chỉ cần kéo pretrend dài vô hạn” | Lịch sử quá cũ có thể không còn tương đồng | Chọn giai đoạn hợp lý, ưu tiên chất lượng |

## 30. Bài tập thực hành và tự đối chiếu

### Đề bài

**Tất cả bài tập dùng đúng bảng 12 ô ở mục 3**, trừ những câu ghi rõ kịch bản giả định mới. Không coi các thế giới A/B của mục 11 là dữ liệu quan sát bổ sung.

1. Viết **câu hỏi tác động riêng của giao diện** và **câu hỏi tác động của gói giao diện + giảm phí**; giải thích vì sao là hai estimand khác nhau.
2. Tính tỷ lệ completed của Bắc và Nam trong từng tháng và gap theo pp.
3. Tính hai tỷ lệ pre/post của Bắc và Nam bằng số completed và số user-tháng. Vì sao phải gộp bằng **tử/mẫu** thay vì trung bình phần trăm tùy ý?
4. Tính DiD bằng **thay đổi từng vùng**, sau đó bằng **thay đổi gap**. Có khớp nhau không?
5. Trong 01→02 và 02→03, hai vùng có mức tăng khác nhau bao nhiêu?
6. Viết giả định parallel trends bằng kết quả tiềm năng \(Y(0,0)\). Vì sao kết quả không can thiệp ở Bắc sau tháng 4 **không quan sát**?
7. Từ gap tháng 03 là +2 pp, tính thay đổi gap ở tháng 04, 05, 06 so với baseline.
8. Chọn tháng 02 là “can thiệp giả” trong pre-period. Placebo DiD bằng bao nhiêu?
9. Vì sao **placebo pre bằng 0** vẫn không đủ để gắn +5 pp cho giao diện?
10. Dưới giả định untreated PT, đường Bắc hậu kỳ **không B, không giảm phí** là các tỷ lệ nào?
11. Định nghĩa \(\tau_F^{M=0}\) và \(\tau_F^{M=1}\). Vì sao dữ liệu chỉ có \((0,0)\) và \((1,1)\) không ước lượng trực tiếp được hai đại lượng ấy?
12. Giải thích vì sao thêm cả `feature_on` và `discount_on` vào hồi quy fixed effects với dữ liệu này gặp **perfect collinearity**.
13. Trong kịch bản cộng minh họa, nếu giảm phí đóng góp +3 pp trung bình, tác động riêng B suy ra là bao nhiêu? Nếu đóng góp +5 pp thì sao?
14. Nếu giảm phí tác động **khác nhau** khi có và không có B, giả định nào của phép trừ \(\tau_F=DID-\gamma\) có thể sai?
15. Tại sao mẫu số 1.000/user-tháng không chứng minh cohort Bắc có cơ cấu ổn định?
16. Hãy nêu hai nguồn **anticipation** có thể khiến tháng 03 không còn là baseline sạch.
17. Một khách Nam chuyển sang thuê tài sản Bắc vì giảm phí. Giả định nào liên quan DiD có thể bị ảnh hưởng?
18. Khi có một Bắc và một Nam, vì sao không được tự báo SE/CI dựa trên 12.000 user-tháng độc lập?
19. Trong event study lấy tháng 03 làm tham chiếu, \(\beta_{-3},\beta_{-2}\) nói gì? Nếu chúng khác 0 lớn, nên làm gì?
20. Nếu thêm nhiều khu vực rollout theo thời gian khác nhau, vì sao một hệ số TWFE có thể khó diễn giải khi hiệu ứng dị biệt?
21. Hãy thiết kế **bốn ô** của một A/B factorial tách B và giảm phí; cần lưu ý gì nếu chính sách phí tác động cả thị trường?
22. Một nhóm dùng CI thường ở user-level và thấy +5 pp “significant”. Nêu hai vấn đề độc lập khiến câu nhân quả này vẫn yếu.
23. Viết một ghi chú báo cáo khoảng 120–180 từ, nêu +5 pp, pre gap, thay đổi đồng thời, giới hạn inference và bước nghiên cứu tiếp theo.
24. Nếu chưa thể triển khai factorial, hãy nêu hai nguồn bằng chứng/thiết kế khác có thể giúp ràng buộc tác động của giảm phí mà **không giả vờ đã tách được** nó.

### Tự đối chiếu

1. Riêng B: \(\tau_F^{M=0}=E[Y(1,0)-Y(0,0)]\) hoặc \(\tau_F^{M=1}=E[Y(1,1)-Y(0,1)]\). Gói: \(E[Y(1,1)-Y(0,0)]\). Khác nhau vì gói chứa thay đổi giảm phí.
2. Bắc **18,20,22,28,31,34%**; Nam **16,18,20,22,24,26%**; gap **2,2,2,6,7,8 pp**.
3. Bắc pre **600/3.000=20%**, post **930/3.000=31%**; Nam pre **540/3.000=18%**, post **720/3.000=24%**. Tính tổng tử/mẫu đúng khi kích thước ô không bằng nhau; ở đây mọi ô 1.000 nên trung bình tháng cùng kết quả.
4. \(11-6=\boxed{+5\text{ pp}}\); \((31-24)-(20-18)=7-2=+5\text{ pp}\).
5. Mỗi kỳ mỗi vùng đều tăng **+2 pp** trước can thiệp, nên chênh thay đổi **0 pp**.
6. Kỳ vọng **mức thay đổi của \(Y(0,0)\)** cho Bắc và Nam bằng nhau giữa pre và post; Bắc hậu kỳ quan sát \(Y(1,1)\), không quan sát \(Y(0,0)\).
7. Tháng 04: \(6-2=+4\) pp; 05: \(7-2=+5\) pp; 06: \(8-2=+6\) pp.
8. Placebo tháng 01→02: gap 2 pp → 2 pp; **0 pp**.
9. Vì giảm phí Bắc cũng bắt đầu tháng 4 và các cú sốc vùng khác vẫn có thể phát sinh. Pre-parallel không tách hai thay đổi đồng thời.
10. Bắc \((0,0)\) theo PT: **24%,26%,28%** ở 04/05/06.
11. Muốn hiệu ứng riêng khi không/có giảm phí cần so **(1,0) với (0,0)** hoặc **(1,1) với (0,1)**; hai điều kiện **(1,0)/(0,1) không có dữ liệu**.
12. Hai cột cùng bằng 1 chỉ cho **Bắc từ tháng 04**, còn mọi ô khác bằng 0; không thể ước lượng riêng hai hệ số.
13. Nếu \(\gamma=+3\) pp, \(\tau_F\approx+2\) pp; nếu \(\gamma=+5\) pp, \(\tau_F\approx0\) pp, **chỉ theo giả định cộng và PT**, không phải đo riêng.
14. Có **interaction**, nên tác động riêng của giảm phí phụ thuộc trạng thái B; phép tách đóng góp cộng đơn giản không xác định một \(\gamma\) chung đủ dùng.
15. Mỗi ô vẫn có thể gồm khách mới/cũ, intent, loại tài sản khác nhau; cùng n không bảo đảm cùng phân phối biến nền.
16. Ví dụ email thông báo ưu đãi cuối tháng 3 hoặc thay đổi kỳ vọng của khách trước ngày bật giao diện; nếu outcome 14 ngày chồng vào tháng 4 cũng có nguy cơ.
17. **Spillover/no-interference** và tính hợp lệ của nhóm đối chứng không chịu can thiệp.
18. Chính sách triển khai ở **cấp khu vực**, chỉ có **2 cluster** và còn tương quan theo tháng/cá nhân; SE user-level phóng đại số đơn vị độc lập.
19. Chênh lệch gap 01 và 02 so với gap 03; ở đây **0/0 pp**. Nếu khác 0 lớn, điều tra chọn control, dữ liệu, anticipation và xu hướng nền, không mặc định loại vài kỳ cho kết quả đẹp.
20. Khi các cohort điều trị sớm trở thành đối chứng cho cohort muộn và hiệu ứng dị biệt, TWFE có thể dùng các so sánh/trọng số không phù hợp; nên xét group-time ATT, never/not-yet treated và mô hình phù hợp.
21. Các ô **(B=0,M=0),(1,0),(0,1),(1,1)**, cần ngẫu nhiên hóa/overlap, đủ power và kiểm soát spillover; nếu giá ảnh hưởng toàn vùng, cần thiết kế theo cụm.
22. (i) **Few-cluster/serial correlation** làm CI user-level không đáng tin. (ii) **Giảm phí đồng thời** khiến riêng B không được nhận dạng, ngay cả nếu p-value đúng cho gói.
23. Bản tốt phải nêu +5 pp **chênh lệch DiD**, pre gap +2 pp không đổi, lags +4/+5/+6, chính sách giảm phí cùng Bắc 01/04, không tách tác động B, thiếu inference đáng tin vì 2 vùng, đề xuất thí nghiệm tách hai chính sách.
24. Ví dụ thêm khu vực **chỉ giảm phí** có dữ liệu pretrend thích hợp, hoặc kiểm chứng bằng **factorial/rand rollout bổ sung**, hoặc dữ liệu lịch sử có thay đổi giảm phí riêng với giả định nhận dạng và sensitivity rõ; không coi một correlation giá là effect nếu thiếu thiết kế.

## 31. Checklist bàn giao kết quả DiD và giả định concurrent changes

~~~text
CÂU HỎI VÀ THIẾT KẾ
[ ] Xác định rõ estimand: riêng B hay cả gói B + giảm phí.
[ ] Quần thể, vùng, tháng, cohort và outcome 14 ngày được chốt.
[ ] Một user có tối đa một outcome trong một cohort tháng.
[ ] Ngày bật B và ngày bật giảm phí có nguồn bằng chứng.
[ ] Phân biệt thực thi vùng với việc user nhìn thấy/dùng feature.

ĐÁNH GIÁ PARALLEL TRENDS
[ ] Xu hướng pre vẽ theo đúng mức tỷ lệ và cùng thang pp.
[ ] Gap pre, thay đổi theo tháng và kỳ tham chiếu được đối soát.
[ ] Nêu rõ untreated post trends là giả định phản thực.
[ ] Không gọi p>0,05 của pretest là xác nhận PT.
[ ] Có kiểm tra anticipation, overlap cửa sổ và mùa vụ.
[ ] Có placebo/falsification hợp lý, ghi giới hạn mỗi phép kiểm tra.

ĐIỀU TRA THAY ĐỔI ĐỒNG THỜI
[ ] Lịch giá, marketing, nguồn cung, thanh toán và vận hành được rà soát.
[ ] Phạm vi áp dụng và thời điểm của từng thay đổi được chốt.
[ ] Biến riêng nhóm/riêng thời gian không bị coi như shock chung.
[ ] Không cố tách hai hệ số khi feature và discount cùng một cột.
[ ] Không điều chỉnh bừa biến hậu treatment/mediator.
[ ] Kiểm tra composition shift và selection do cohort.
[ ] Kiểm tra spillover, chuyển vùng và contamination của control.

SUY LUẬN VÀ ĐỘ BẤT ĐỊNH
[ ] Tính DiD hai cách, sự khác biệt event time và tổng tử/mẫu khớp.
[ ] Số cụm triển khai, serial correlation và panel overlap được ghi rõ.
[ ] Không dùng SE user-level khi treatment ở cấp vùng mà có cluster effects.
[ ] Có kế hoạch suy luận phù hợp nếu số vùng đủ, không bịa CI/p.
[ ] Sensitivity với cú sốc riêng được đặt là giả định, không là dữ liệu thật.
[ ] Nếu staggered adoption, kiểm tra heterogeneous effects và control phù hợp.

BÁO CÁO VÀ QUYẾT ĐỊNH
[ ] Phân biệt tín hiệu DiD, tác động của gói và tác động riêng B.
[ ] Mọi đường counterfactual đều ghi nguồn giả định xây dựng.
[ ] Không quy tác động riêng cho B khi đồng thời có giảm phí.
[ ] Nêu giới hạn chọn control, thay đổi vùng và tính khái quát hóa.
[ ] Báo chi phí, guardrails và chính sách rollback nếu dùng để ra quyết định.
[ ] Có đề xuất thiết kế 2×2, randomization hoặc bằng chứng mới để tách yếu tố.
[ ] Lưu metric version, snapshot, timeline chính sách, code và owner.
~~~

**Ghi nhớ:** **Xu hướng song song là giả định về kết quả không can thiệp sau triển khai, không phải điều có thể chứng minh chỉ bằng biểu đồ trước triển khai.** Trong bộ dữ liệu sáu tháng, Bắc và Nam có gap **+2 pp ổn định ở ba tháng trước**, rồi chênh lệch DiD hậu kỳ là **+5 pp**. Nhưng **giao diện B và giảm phí chỉ ở Bắc bắt đầu cùng ngày**, nên DiD **không nhận dạng riêng tác động của B**. Muốn đưa ra khuyến nghị kinh doanh đáng tin, phải **xác minh timeline đồng thời, kiểm tra pretrends và composition, xử lý phụ thuộc cấp rollout, phân tích độ nhạy và thu thêm biến thiên thiết kế** trước khi nói về nguyên nhân.
