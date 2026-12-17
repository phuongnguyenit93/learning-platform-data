# Truyền đạt bất định mà vẫn giữ rõ ý nghĩa của kết quả

Một nhóm sản phẩm thử thay đổi cách hiển thị phí trước khi người dùng xác nhận đặt chỗ. Trên mẫu thử giả định, tỷ lệ đặt chỗ ở phiên bản mới **6,9%**, cao hơn **6,4%** của phiên bản hiện tại. Câu “phiên bản mới giúp tăng chuyển đổi 7,8%” nghe rất rõ và lạc quan, nhưng có thể khiến người ra quyết định hiểu lầm rằng **tác động đã được chứng minh**. Câu “kết quả không có ý nghĩa thống kê” cũng không đủ: nó che mất quy mô ước lượng, những cải thiện vẫn phù hợp với dữ liệu và giới hạn của thí nghiệm.

Một cách kể chuyện bằng dữ liệu tốt hơn:

> **Phiên bản mới có tín hiệu cải thiện chuyển đổi +0,5 điểm phần trăm** (6,4% → 6,9%), tương đương khoảng 50 lượt đặt chỗ thêm trên mỗi 10.000 người dùng đủ điều kiện. Tuy nhiên, khoảng tin cậy 95% xấp xỉ **−0,19 đến +1,19 điểm phần trăm**; dữ liệu hiện tại vẫn phù hợp với cả giảm nhẹ lẫn tăng đáng kể. Rủi ro phát sinh yêu cầu hỗ trợ cũng chưa được loại trừ. **Chưa nên khẳng định hiệu quả hoặc mở rộng ngay**; cần kiểm tra chất lượng dữ liệu, tiêu chí triển khai đã chốt và tiếp tục thu thập bằng chứng theo kế hoạch.

Bài **“Truyền đạt bất định mà vẫn giữ rõ ý nghĩa của kết quả”** thuộc chương **Kể chuyện bằng dữ liệu**, module **DATA_ANALYTICS**. Module này chuyển câu hỏi kinh doanh thành kế hoạch phân tích; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Trọng tâm bài là **ngôn ngữ, cấu trúc lập luận, trực quan hóa và quy tắc ra quyết định** khi bằng chứng còn bất định — không phải chỉ tính thêm một p-value.

> **Toàn bộ số liệu, sản phẩm, người dùng, chi phí, ngưỡng quyết định và mốc thời gian trong bài là dữ liệu giả định để học.** Không có dữ liệu doanh nghiệp thực được truy xuất. Các ô Python và SQL được biên soạn để tự thực hành, **chưa được chạy trong lượt viết Markdown**; kiểm định học thuật và thực thi thuộc quy trình QA tiếp theo. Không dùng các kết quả này làm căn cứ triển khai sản phẩm thật.

## 1. Mục tiêu học tập

Sau bài này, người đọc có thể:

1. Nêu **kết quả chính** bằng một câu có hướng thay đổi, quy mô, đơn vị, nhóm đo và thời điểm.
2. Phân biệt **số liệu quan sát, ước lượng, khoảng bất định, giả định mô hình và kết luận ra quyết định**.
3. Giải thích **sampling uncertainty, measurement uncertainty, model uncertainty, causal uncertainty và future uncertainty** bằng ví dụ kinh doanh.
4. Phân biệt **khoảng tin cậy của hiệu ứng**, **prediction interval**, **credible interval** và dải scenario không có xác suất.
5. Tính chênh lệch tuyệt đối bằng **điểm phần trăm** và chênh lệch tương đối bằng **%**, tránh dùng lẫn.
6. Tính một khoảng tin cậy 95% xấp xỉ cho chênh lệch hai tỷ lệ nhị phân độc lập.
7. Diễn giải đúng **mức 95% theo thủ tục lấy mẫu lặp**, không gọi đó là xác suất hậu nghiệm hiệu ứng nằm trong khoảng đã tính.
8. Hiểu vì sao **khoảng chứa 0** không chứng minh “không có hiệu ứng”.
9. Phân biệt **ý nghĩa thống kê** và **ý nghĩa thực tiễn** theo ngưỡng kinh doanh đã thống nhất.
10. Trình bày **risk/guardrail** bên cạnh primary KPI, không chỉ chọn số thuận lợi nhất.
11. Hiểu rủi ro **peeking, multiple comparisons, selective reporting, small subgroups và repeated users**.
12. Đọc kết quả theo phân khúc mà không tự biến “một nhóm có ý nghĩa thống kê, một nhóm không” thành bằng chứng **khác biệt giữa hai nhóm**.
13. Dùng Python/pandas/NumPy/matplotlib dựng bảng kết quả, khoảng tin cậy và biểu đồ trung thực.
14. Viết **headline, supporting evidence, caveat và action** bằng ngôn ngữ không khoa trương hoặc mơ hồ.
15. Chuyển điểm ước lượng và khoảng bất định sang **bài toán giá trị kinh tế có điều kiện**, nêu rõ những giả định chưa đo.
16. Trình bày **ngưỡng ra quyết định** và lý do không tuyên bố “đạt” nếu còn thiếu bằng chứng.
17. Cân nhắc khác biệt giữa **sự không chắc chắn của quá khứ đã đo** và **sự không chắc chắn khi mở rộng ra tương lai**.
18. Thiết kế **decision memo, dashboard annotation và checklist review** có thể kiểm toán.

## 2. Khi nói “bất định”, phải nói bất định của cái gì

### 2.1. Bất định không đồng nghĩa “chưa biết gì”

| Loại bất định | Câu hỏi | Ví dụ với thử nghiệm đặt chỗ | Cách truyền đạt |
| --- | --- | --- | --- |
| **Lấy mẫu** (*sampling*) | Ước lượng có thể dao động thế nào nếu lặp lấy mẫu? | 690/10.000 và 640/10.000 không bằng chính xác xác suất thật của hai phiên bản | Ước lượng + CI với điều kiện áp dụng |
| **Đo lường** (*measurement*) | Event/tử số/mẫu số có chính xác? | Tracking thiếu booking hoặc người dùng bị ghi nhận trùng | Data-quality flags, audit, coverage |
| **Mô hình** (*model*) | Giả định mô hình ảnh hưởng kết quả? | Giả độc lập giữa users; có khách đặt nhiều lần? | Sensitivity, alternative models |
| **Nhân quả** (*causal*) | Chênh lệch có do can thiệp tạo ra không? | Randomization có đúng, hai nhóm có cùng thời gian, contamination không? | Thiết kế thử nghiệm và giới hạn |
| **Tương lai** (*forecast/transport*) | Khi triển khai ngoài thử nghiệm, hiệu quả còn tương tự? | Mùa cao điểm, traffic mới, supply khác | Forecast/scenario, external-validity caveats |
| **Quyết định** (*decision*) | Sai số/chi phí nào chấp nhận được? | Tăng conversion nhưng support ticket cũng có thể tăng | Decision thresholds, downside and guardrails |

Một CI cho chênh lệch tỷ lệ **chủ yếu nói về sampling uncertainty dưới mô hình xác định**, không tự bao phủ **bug tracking, confounding, thay đổi thị trường hoặc chi phí**. Câu “95% chắc chắn mọi rủi ro đã nằm trong khoảng này” là sai.

### 2.2. Bốn tầng của một thông điệp đáng tin

~~~text
THÔNG ĐIỆP CHÍNH
    │
    ├─ 1. ƯỚC LƯỢNG: +0,50 điểm phần trăm
    │      Ai? KPI gì? Kỳ nào? Đơn vị nào?
    │
    ├─ 2. ĐỘ BẤT ĐỊNH: CI95% −0,19 đến +1,19 pp
    │      Phương pháp, n, assumptions, data quality
    │
    ├─ 3. Ý NGHĨA: Có thể có lợi, chưa loại trừ hại
    │      Ngưỡng thực tiễn và guardrail support
    │
    └─ 4. HÀNH ĐỘNG: Chưa rollout diện rộng theo gate
           Kiểm tra đo lường và theo dõi đến mốc mẫu chốt
~~~

Không đặt caveat ở trang cuối rồi mở đầu bằng một headline quá chắc chắn. **Sự bất định phải hiện cạnh con số được dùng để ra quyết định**, không bị giấu trong chú thích chỉ đọc khi hover.

### 2.3. Khác nhau giữa “không đủ bằng chứng” và “bằng chứng không có tác động”

- **Đúng:** “Khoảng tin cậy còn chứa cả hiệu ứng âm và dương; dữ liệu hiện tại chưa đủ để kết luận phiên bản mới tăng chuyển đổi.”
- **Sai:** “Không có ý nghĩa thống kê, nên hai phiên bản chắc chắn giống nhau.”
- **Đúng:** “Ước lượng hiện tại là +0,5 pp; một cải thiện có ích vẫn phù hợp với dữ liệu.”
- **Sai:** “Khoảng tin cậy chứa 0, nên ước lượng +0,5 pp không có giá trị.”

Nếu muốn chứng minh **tương đương** hay **không thua kém**, phải thiết kế bài kiểm định equivalence/non-inferiority với **ngưỡng thực tiễn được chốt trước**, không lấy p>0,05 rồi suy “tương đương”.

## 3. Câu chuyện kinh doanh và metric contract

### 3.1. Câu hỏi ra quyết định

Một nền tảng lưu trú giả định thử **đưa thông tin phí dịch vụ lên sớm hơn trước bước xác nhận đặt chỗ**.

- **Control A:** luồng hiện tại.
- **Treatment B:** giao diện mới giải thích phí sớm.
- **Đối tượng:** người dùng mới đủ điều kiện, mỗi người được randomize **một lần** và có một cơ hội chuyển đổi, không lấy mỗi lần page view làm đơn vị.
- **Thời gian assignment:** 01–31/10/2026 UTC.
- **Cửa sổ quan sát:** xác nhận booking hợp lệ trong **7 ngày từ assignment**, mỗi user có outcome nhị phân (0 hoặc 1).
- **As-of:** 15/12/2026 UTC, đủ thời gian để các assignment cuối tháng đi hết cửa sổ 7 ngày.
- **Outcome chính:** \(Y_i=\mathbf1(\text{có ít nhất một booking confirmed trong 7 ngày})\).
- **Guardrail:** \(S_i=\mathbf1(\text{có ít nhất một yêu cầu support trong 7 ngày})\).
- **Nội dung được test:** *giao diện giải thích phí sớm*; không đồng thời thay giá, khuyến mãi hay attribution rule.
- **Estimand dự kiến:** \(P(Y=1\mid\text{assigned B})-P(Y=1\mid\text{assigned A})\), tức **intention-to-treat risk difference** trên eligible randomized users.

Bài giả định tất cả người được phân bổ có assignment hợp lệ, tracking đủ, không trùng user, không crossover, follow-up đủ. **Trong dữ liệu thật phải kiểm tra các điều đó**; không thể xác nhận chỉ từ bốn hàng tổng hợp. Randomization đúng giúp nhận diện chênh lệch trung bình *trong quần thể thử nghiệm* dưới các điều kiện phù hợp, nhưng không bảo đảm hiệu ứng tương lai ở mọi quần thể.

### 3.2. Kết quả tổng hợp của thử nghiệm giả định

| Metric | **A — control** | **B — treatment** |
| --- | ---: | ---: |
| Users được randomize | **10.000** | **10.000** |
| Users có booking confirmed trong 7 ngày | **640** | **690** |
| **Booking conversion** | **6,40%** | **6,90%** |
| Users có ≥1 support ticket trong 7 ngày | **270** | **290** |
| Support-ticket incidence | **2,70%** | **2,90%** |

**B nhìn tốt hơn ở booking conversion và cao hơn ở support incidence.** Nhưng đây đều là các **ước lượng** có độ bất định; không kết luận treatment làm tăng booking chắc chắn hoặc chắc chắn gây thêm ticket.

Các counts này giả định đã được **dedupe theo user**, không dùng số booking transaction hoặc số ticket event lặp trong numerator. Nếu một user tạo ba ticket, vẫn chỉ **1** trong metric support incidence.

### 3.3. Phân khúc thiết bị phục vụ diễn giải, không dùng để chọn hậu nghiệm

| Thiết bị | Nhánh | Randomized users | Booking users | Support users |
| --- | --- | ---: | ---: | ---: |
| **Mobile** | A | **6.000** | **360** | **165** |
| **Mobile** | B | **6.000** | **420** | **180** |
| **Desktop** | A | **4.000** | **280** | **105** |
| **Desktop** | B | **4.000** | **270** | **110** |
| **Tổng** | A | **10.000** | **640** | **270** |
| **Tổng** | B | **10.000** | **690** | **290** |

Mỗi nhánh có **60% mobile, 40% desktop** trong bộ dữ liệu dựng. Đây là chia theo một đặc điểm được xác định **trước assignment** hoặc không bị treatment tác động. Trong thực tế, nếu dùng “thiết bị đang sử dụng sau khi thấy treatment” để phân khúc, có thể tạo **post-treatment bias**.

### 3.4. Bản đồ các con số cần bảo toàn

- Booking conversion A: \(640/10000=\boxed{6{,}40\%}\).
- Booking conversion B: \(690/10000=\boxed{6{,}90\%}\).
- Chênh tuyệt đối: \(6{,}90-6{,}40=\boxed{+0{,}50\text{ điểm phần trăm (pp)}}\).
- Chênh tương đối: \((6{,}90/6{,}40)-1=\boxed{+7{,}8125\%}\).
- Chênh counts quan sát: **+50 booking users** trên **mỗi 10.000 người** đã randomize mỗi nhánh.
- Support incidence A/B: **2,70%/2,90%**, chênh **+0,20 pp**.

**+0,50 pp không bằng +0,50% tương đối.** Viết “conversion tăng 7,8%” phải đi kèm baseline **6,4%** và chênh **+0,5 pp**, nếu không người đọc có thể lầm tưởng thay đổi 7,8 pp.

## 4. Tính và diễn giải khoảng tin cậy 95%

### 4.1. Chọn công thức phù hợp với trường hợp

Với hai tỷ lệ nhị phân từ hai **nhóm người độc lập** do randomization, dùng xấp xỉ chuẩn *unpooled Wald* để minh họa:

\[
\boxed{
\hat p_A=\frac{x_A}{n_A},\qquad
\hat p_B=\frac{x_B}{n_B},\qquad
\hat\Delta=\hat p_B-\hat p_A.
}
\]

\[
\boxed{
SE(\hat\Delta)=
\sqrt{
\frac{\hat p_A(1-\hat p_A)}{n_A}
+\frac{\hat p_B(1-\hat p_B)}{n_B}
}.
}
\]

\[
\boxed{
CI_{95\%,\,Wald}=
\left[
\hat\Delta-1{,}96SE(\hat\Delta),\,
\hat\Delta+1{,}96SE(\hat\Delta)
\right].
}
\]

Với \(n_A=n_B=10000\), \(x_A=640\), \(x_B=690\):

\[
\boxed{
SE\approx0{,}0035234
=\boxed{0{,}35234\text{ pp}}.
}
\]

\[
\boxed{
\hat\Delta=0{,}005
\Longrightarrow
CI_{95\%}\approx[-0{,}001906,\;0{,}011906].
}
\]

Tính theo điểm phần trăm:

\[
\boxed{
\text{Ước lượng }+0{,}5000\text{ pp;}
\qquad
CI_{95\%}\approx
\boxed{[-0{,}1906,\;+1{,}1906]\text{ pp}}.
}
\]

**Giới hạn của công thức:** Wald là một xấp xỉ và có thể có coverage kém với tỷ lệ rất thấp/cỡ mẫu nhỏ hoặc gần 0/1. Với dữ liệu thật có clustering, trọng số, repeated users hoặc thiết kế phức tạp, phải dùng phương pháp SE/CI phù hợp (ví dụ score/Newcombe cho hai tỷ lệ, cluster-robust hoặc randomization-based inference), không áp công thức này máy móc. Bài dùng nhóm 10.000 users mỗi arm, tỷ lệ khoảng 6–7%, để minh họa cách kể chuyện.

### 4.2. Interval có nghĩa gì và không có nghĩa gì?

Trong khung **frequentist**, nếu ta lặp thủ tục lấy mẫu/thử nghiệm theo các điều kiện giả định, **xấp xỉ 95% các khoảng tính theo thủ tục sẽ bao phủ hiệu ứng thật cố định**. Khoảng vừa quan sát **không** trực tiếp cho phép kết luận:

- “Có 95% xác suất hiệu ứng thật nằm trong **khoảng cụ thể** này.”
- “Có 95% khả năng phiên bản B tốt hơn.”
- “95% người dùng sẽ cải thiện.”
- “Độ chính xác tracking là 95%.”

Một **Bayesian credible interval** có thể có diễn giải xác suất hậu nghiệm của tham số nếu mô hình, prior và likelihood được chỉ định rõ. Không lấy một frequentist CI rồi đổi nhãn thành posterior credible interval. Nếu sản phẩm thật cần **xác suất B có lợi** hoặc **xác suất vượt ngưỡng kinh doanh**, cần một mô hình hậu nghiệm/decision model phù hợp và giải trình giả định.

### 4.3. Khoảng chứa 0 dẫn đến thông điệp nào?

Khoảng **−0,19 đến +1,19 pp** bao gồm:

- Một **giảm nhẹ** conversion, gần −0,19 pp;
- Mức **không thay đổi** (0 pp);
- Một **tăng đáng kể** có thể tới gần +1,19 pp, theo mô hình.

Không có đủ bằng chứng theo quy tắc kiểm định hai phía chuẩn 5% để nói **tác động khác 0**. Nhưng điều đó **không chứng minh effect bằng 0**, cũng không phủ định khả năng cải thiện hữu ích.

Nói ngắn gọn: **“Tín hiệu dương, nhưng độ bất định vẫn lớn so với ngưỡng quyết định.”**

### 4.4. Đừng trình bày p-value như thước đo kích thước tác động

Từ \(\hat\Delta/SE\approx1{,}42\), p-value hai phía xấp xỉ 0,16 trong phép chuẩn. Nhưng p-value **không đo**:

- xác suất null là đúng;
- xác suất treatment “không hiệu quả”;
- mức lợi ích kinh tế;
- khả năng lặp lại cùng hướng ở thị trường khác.

Truyền đạt tốt hơn bảng “p=0,16 → fail”: cung cấp **chênh +0,50 pp, CI95% −0,19..+1,19 pp, n=10.000 mỗi nhóm**, và câu giải thích **chưa thể loại trừ giảm nhẹ**. Có thể ghi p-value theo analysis plan, nhưng không thay thế diễn giải hiệu ứng và điều kiện ra quyết định.

## 5. Guardrail và giá trị thực tiễn phải xuất hiện gần primary metric

### 5.1. Support-ticket incidence là guardrail, không phải KPI phụ có thể bỏ qua

Từ A270/10000 và B290/10000:

\[
\boxed{
\hat\Delta_{\text{support}}
=2{,}90\%-2{,}70\%
=\boxed{+0{,}20\text{ pp}}.
}
\]

Dùng cùng công thức sai số cho hai tỷ lệ:

\[
\boxed{
CI_{95\%,\,support}
\approx\boxed{[-0{,}2573,\;+0{,}6573]\text{ pp}}.
}
\]

Khoảng này **cũng chứa 0**; không nói “B chắc chắn làm support ticket tăng”, nhưng cũng không nói “không có rủi ro hỗ trợ”. Nếu guardrail là **không vượt tăng +0,30 pp**, upper bound xấp xỉ **+0,6573 pp** chưa loại trừ mức tăng vượt ngưỡng. Một khoảng không khác 0 có ý nghĩa thống kê **không đồng nghĩa đạt guardrail**.

### 5.2. Ngưỡng quyết định phải chốt trước khi nhìn kết quả

Một cổng quyết định **giả định**, được xác định trước thí nghiệm:

1. **Primary efficacy:** cận dưới CI95% của chênh booking conversion phải **trên 0**.
2. **Support safety:** cận trên CI95% của chênh support incidence phải **thấp hơn +0,30 pp**.
3. **Data quality:** randomization, eligibility, 7-day maturity, dedupe và event consistency **PASS**.
4. **Business viability:** expected contribution và rollout costs có assumptions rõ, không chỉ nhìn p-value.

Đối chiếu số liệu:

| Điều kiện gate | Kết quả hiện có | Đánh giá |
| --- | --- | --- |
| Cận dưới conversion >0 pp | **−0,1906 pp** | **Chưa đạt** |
| Cận trên support <+0,30 pp | **+0,6573 pp** | **Chưa đạt** |
| Chất lượng tracking | **Chỉ giả định hợp lệ trong ví dụ** | Cần audit ở thực tế |
| Lợi ích kinh tế | Mô hình phụ thuộc margin, quy mô và chi phí | Chưa chứng minh |

**Kết luận trong ví dụ:** chưa đủ cơ sở mở rộng toàn bộ theo chính các điều kiện giả định đã chốt. Không kết luận “B tệ” hay “B không bao giờ nên triển khai”; hướng tiếp theo là kiểm tra dữ liệu và theo dõi thử nghiệm theo kế hoạch đã được thiết kế, hoặc đánh giá lại mục tiêu/biên rủi ro **trước một thử nghiệm mới**.

**Lưu ý về nhiều tiêu chí:** từng khoảng hai phía 95% không bảo đảm **độ tin cậy đồng thời 95%** cho tất cả các kết luận nếu ra quyết định trên nhiều chỉ số. Quy trình nghiêm ngặt cần kế hoạch kiểm định primary/guardrail và xử lý multiplicity, one-sided bounds hoặc confidence bands phù hợp. Ví dụ dùng hai intervals riêng để dạy cách giải thích, **không tuyên bố familywise error đã được kiểm soát**.

### 5.3. Ý nghĩa thống kê không tự cho biết có đáng triển khai không

Giả sử lợi nhuận đóng góp mỗi booking xác nhận thêm là:

- Phần phí nền tảng: **0,18 triệu VND/booking** (đã theo chính sách giả định).
- Chi phí biến đổi mỗi booking: **0,05 triệu VND/booking**.
- **Incremental contribution margin:** \(0,18-0,05=\boxed{0,13\text{ triệu VND/booking}}\).

Nếu hiệu ứng conversion **+0,5 pp** duy trì trên 10.000 người dùng khác tương tự, số booking tăng **50 kỳ vọng** và phần đóng góp tăng:

\[
\boxed{
50\times0{,}13=\boxed{6{,}50\text{ triệu VND}}.
}
\]

Chuyển **khoảng hiệu ứng conversion** sang đóng góp dưới giả định **margin cố định và hiệu ứng ổn định**:

\[
\boxed{
10.000\times0{,}13\times
[-0{,}001906,\;0{,}011906]
\approx\boxed{[-2{,}478,\;+15{,}478]\text{ triệu VND}}.
}
\]

Đây là **khoảng biến đổi tuyến tính của CI conversion dưới các giả định kinh tế**, **không phải forecast interval đầy đủ** cho lợi nhuận; nó không tính biến động ABV, take rate, chi phí hỗ trợ, thanh toán, cancellation, attribution, seasonal demand, saturation hoặc uncertainty do extrapolation. Không gọi \([−2,48;\;+15,48]\) là “95% toàn bộ trường hợp triển khai sẽ nằm trong dải”.

### 5.4. Khi ngoại suy sang rollout, bất định tăng chứ không tự biến mất

Giả sử triển khai cho **50.000 người dùng mới tương tự** và có **8 triệu VND chi phí triển khai một lần**, giữ nguyên incremental margin 0,13 triệu/booking:

\[
\boxed{
ExpectedNetValue_{\text{illustrative}}
=50.000\times0{,}005\times0{,}13-8
=\boxed{+24{,}50\text{ triệu VND}}.
}
\]

Biến đổi tuyến tính CI conversion:

\[
\boxed{
50.000\times0{,}13\times
[-0{,}00190585,\;0{,}01190585]-8
\approx\boxed{[-20{,}388,\;+69{,}388]\text{ triệu VND}}.
}
\]

**Không gọi dải này là phân phối lợi nhuận rollout trong thực tế.** Nó chỉ phóng đại **uncertainty của ước lượng hiệu ứng trung bình** qua cùng một giả định hiệu ứng và margin. Forecast thực tế còn có uncertainty của nhu cầu, cost, seasonality, cancellation và phản ứng thị trường; nếu deployment làm thay đổi population, effect có thể khác. Dải này có cận âm nên **điểm ước lượng dương không xóa bỏ downside**.

### 5.5. Có ngưỡng kinh tế, không có ngưỡng thống kê “thần kỳ”

Để bù **8 triệu VND** trên **50.000** người dùng với margin **0,13 triệu/booking**, hiệu ứng booking conversion cần ít nhất:

\[
\boxed{
\Delta_{\mathrm{break-even}}
=\frac{8}{50.000\times0{,}13}
\approx0{,}00123077
=\boxed{+0{,}1231\text{ pp}}.
}
\]

Điểm ước lượng +0,5 pp vượt ngưỡng, **nhưng CI chưa loại trừ mức dưới ngưỡng**. Vì vậy câu “expected value dương nên chắc chắn nên launch” là một bước nhảy. Người ra quyết định có thể chọn quy tắc rủi ro khác nhau, nhưng phải ghi **trọng số hậu quả sai, tiền có thể mất, khả năng đảo quyết định và chi phí thu thập thêm bằng chứng**.

## 6. Phân khúc: đừng kể quá chắc từ các ô nhỏ

### 6.1. Tín hiệu mobile và desktop

| Thiết bị | A conversion | B conversion | Chênh B−A |
| --- | ---: | ---: | ---: |
| **Mobile** | 360/6000 = **6,00%** | 420/6000 = **7,00%** | **+1,00 pp** |
| **Desktop** | 280/4000 = **7,00%** | 270/4000 = **6,75%** | **−0,25 pp** |
| **Tổng** | **6,40%** | **6,90%** | **+0,50 pp** |

Khoảng tin cậy Wald độc lập (minh họa):

- **Mobile:** +1,00 pp, CI95% khoảng **+0,118 đến +1,882 pp**.
- **Desktop:** −0,25 pp, CI95% khoảng **−1,359 đến +0,859 pp**.

Một câu sai thường gặp: “Mobile có ý nghĩa thống kê còn Desktop không, nên đã chứng minh hiệu ứng khác nhau theo device.” **Sai**: cần **kiểm định tương tác** hoặc CI của chênh lệch hai hiệu ứng, không suy từ trạng thái “significant” riêng rẽ.

### 6.2. Chênh lệch hiệu ứng giữa thiết bị còn bất định

\[
\boxed{
\hat\Delta_{\mathrm{interaction}}
=(+1{,}00)-(-0{,}25)
=\boxed{+1{,}25\text{ pp}}.
}
\]

Dưới giả định các nhóm thiết bị và arm không trùng người, khoảng 95% xấp xỉ cho **chênh hai chênh lệch**:

\[
\boxed{
CI_{95\%,\,interaction}
\approx\boxed{[-0{,}167,\;+2{,}667]\text{ pp}}.
}
\]

Khoảng **chứa 0**, nên chưa đủ bằng chứng kết luận treatment effect khác nhau giữa mobile và desktop theo thiết kế này. Điều đó **không chứng minh không có heterogeneity**.

**Phân tích phân khúc chỉ nên là exploratory** nếu chưa prespecify primary interaction, số lượng phân khúc và kiểm soát multiple testing. Đừng “mua chính sách” bằng cách tìm kiếm hàng chục lát cắt rồi chọn cái có cận dưới dương.

### 6.3. Tách phân khúc điều tra và phân khúc ra quyết định

Có thể đề xuất:

- **Explore mobile:** xem flow, latency, screen sizes, support reasons, data completeness.
- **Explore desktop:** kiểm tra step-level funnel và small-sample uncertainty.
- **Confirm:** một thí nghiệm tương tác được chốt trước, hoặc kết quả nhân quả phù hợp với randomization và kiểm định hiệu ứng theo device.
- **Avoid:** tắt B trên desktop hoặc rollout riêng mobile chỉ vì một lát cắt exploratory trông đẹp.

Nếu dùng các segment để thiết kế phiên bản trải nghiệm khác nhau, phải kiểm tra fairness, user experience và capacity; không áp kết quả synthetic này để tạo phân biệt đối xử trong sản phẩm thật.
## 7. Kể chuyện bằng dữ liệu: cấu trúc đủ rõ mà không thổi phồng

### 7.1. Bắt đầu bằng một câu trả lời, không phải một danh sách số

Người ra quyết định thường có câu hỏi: **“Có nên triển khai phiên bản B không?”**. Câu trả lời nên có bốn phần có thứ tự:

1. **Kết quả:** B có conversion quan sát **6,9% vs 6,4%**, chênh **+0,5 pp**.
2. **Bất định:** CI95% khoảng **−0,19..+1,19 pp**; chưa loại trừ hại nhẹ hoặc xác nhận lợi ích.
3. **Rủi ro:** Support-ticket incidence **+0,2 pp**, CI95% khoảng **−0,26..+0,66 pp**, có thể vượt ngưỡng guardrail +0,30 pp.
4. **Quyết định:** Cổng triển khai giả định **chưa đạt**; kiểm tra đo lường và làm theo kế hoạch thử nghiệm tiếp theo, không rollout chỉ vì một điểm ước lượng dương.

Một headline như **“Tăng 7,8% conversion”** có thể là tính đúng số tương đối nhưng **sai về mức chắc chắn** nếu bỏ CI. Một headline như **“Không có kết quả”** lại **sai về ý nghĩa** vì che giấu tác động ước lượng và dải hiệu ứng còn phù hợp.

### 7.2. Kim tự tháp thông tin: cái gì cần xuất hiện ở tầng nào?

~~~text
TẦNG 1 — QUYẾT ĐỊNH / HEADLINE
  B có tín hiệu +0,50 pp, chưa đủ để rollout theo gate.

TẦNG 2 — BẰNG CHỨNG TRỌNG YẾU
  A 640/10.000=6,4%; B 690/10.000=6,9%.
  CI95% của B−A: −0,19..+1,19 pp.
  Support: +0,20 pp; CI −0,26..+0,66 pp.

TẦNG 3 — Ý NGHĨA / TRADE-OFF
  10.000 users: điểm ước lượng +50 booking users.
  Margin giả định 0,13 triệu/booking; range kinh tế.
  Mobile vs desktop exploratory và interaction còn rộng.

TẦNG 4 — PHƯƠNG PHÁP / GIỚI HẠN
  One randomized assignment per eligible user;
  7-day outcome; n=10k/arm; Wald approximate CI.
  Data quality assumed; sample size, multiple looks.

TẦNG 5 — ACTION / FOLLOW-UP
  Verify logging and guardrail; review prespecified rule;
  run enough sample / next confirmatory experiment;
  owner, decision date, stop/rollback conditions.
~~~

Tầng 1 không cần liệt kê mọi phép toán. Nhưng nó phải **đúng** khi người đọc chỉ xem một screenshot; còn tầng 2–5 cho phép người xem kiểm chứng và hiểu vì sao đưa ra hành động.

### 7.3. Viết kết luận theo mức bằng chứng

| Cách nói | Vấn đề | Cách viết có căn cứ |
| --- | --- | --- |
| “B **chắc chắn** tăng booking 7,8%” | Không nói uncertainty; nhầm hiệu ứng quan sát với xác nhận | “Ước lượng B cao hơn **+0,50 pp** (tương đối +7,81%); CI chứa 0.” |
| “Không có hiệu ứng” | Không có significance không chứng minh bằng 0 | “Chưa có đủ bằng chứng xác nhận khác 0 ở ngưỡng kiểm định đã định.” |
| “B có **95% cơ hội thắng**” | Đọc sai frequentist CI thành posterior | “Theo thủ tục Wald, CI95% cho hiệu ứng là −0,19..+1,19 pp.” |
| “Mobile thắng, Desktop thua” | Nhìn điểm ước lượng phân khúc và bỏ CI | “Mobile +1,0 pp; Desktop −0,25 pp; interaction CI còn chứa 0.” |
| “Support không tăng” | CI guardrail chứa tăng lớn | “Chưa loại trừ mức tăng support quá ngưỡng +0,30 pp.” |
| “Sẽ thêm 250 booking khi rollout 50k” | Extrapolation coi như chắc chắn | “Nếu tác động giữ nguyên, điểm ước lượng tương ứng ~250 booking users thêm; cần forecast/validation.” |
| “Lợi nhuận chắc chắn +24,5 triệu” | Giả định margin/cost và hiệu ứng chưa xác nhận | “Mô hình điều kiện cho điểm +24,5 triệu, nhưng dải chuyển đổi CI còn cho giá trị âm.” |
| “A/B cho thấy người dùng thích B hơn” | Booking conversion không đo cảm xúc/hài lòng | “B có conversion quan sát cao hơn; cần survey/usability để đo cảm nhận.” |
| “Dữ liệu rất chính xác” | Counts đúng chưa kiểm tra tracking | “Độ bất định sampling đã tính; measurement/causal checks còn cần xác nhận.” |

### 7.4. Câu chữ thể hiện bất định mà không mơ hồ

Có thể dùng mẫu câu:

> “Trong **[quần thể và kỳ đo]**, **[metric]** của B là **[estimate]** so với A. Chênh lệch **[absolute units]** với **[interval và phương pháp]**. Dữ liệu **[điều đã hỗ trợ]**, nhưng **[điều chưa thể loại trừ hoặc chưa chứng minh]**. Vì **[ngưỡng rủi ro/điều kiện ra quyết định]**, chúng tôi đề xuất **[hành động có owner và mốc]**.”

Câu tốt không dùng liên tiếp “có thể”, “có lẽ”, “có khả năng” mà **không có thông tin định lượng**; cũng không gạt uncertainty đi cho headline “quyết đoán”. Nếu chưa có mô hình xác suất tương ứng, dùng “**phù hợp với dữ liệu**”, “**chưa loại trừ**”, “**chưa đủ để xác nhận**” thay vì nói “xác suất X%”.

### 7.5. Dẫn chứng không nên ở quá xa headline

Khi thiết kế slide/report:

- **Tiêu đề kết luận**: “Tín hiệu +0,5 pp, chưa đủ bằng chứng để rollout.”
- **Biểu đồ hiệu ứng**: điểm +0,5 pp và interval −0,19..+1,19 pp, trục có **0 pp**.
- **Dòng số trực tiếp**: “A 640/10k (6,4%); B 690/10k (6,9%); 7-day users, Oct 2026”.
- **Guardrail** cạnh kết quả: “Support +0,2 pp; upper CI +0,66 pp > limit +0,30 pp.”
- **Decision gate**: trạng thái chưa đạt, không dùng màu đơn lẻ.
- **Chú thích cần thiết**: Wald approximate; randomization and tracking assumed valid in example; no multiplicity adjustment.
- **Link phụ lục**: dictionary, checks, segmentation và kinh tế giả định.

Một biểu đồ cột chỉ hiển thị 6,4% vs 6,9% có thể **phóng đại sự chắc chắn**; nếu dùng, nên gắn uncertainty interval hoặc dùng biểu đồ hiệu ứng, không chỉ phóng to trục y từ 6% đến 7%.

## 8. Trực quan hóa uncertainty và xử lý thứ tự nhìn

### 8.1. Hình nên dùng: point estimate + interval + reference line

Trục ngang **chênh lệch B−A theo điểm phần trăm**. Vạch **0 pp** là không thay đổi. Khoảng tin cậy là thanh ngang, điểm trung tâm là ước lượng. Người xem thấy ngay:

- Hiệu ứng quan sát là dương.
- Khoảng vẫn đi qua 0.
- Biên âm tương đối nhỏ nhưng không thể bỏ qua khi tổn thất lớn.
- Cận dương có thể đủ lớn để đáng đo tiếp.

Với primary và guardrail, **không đặt chúng cùng trục nếu người xem dễ nhầm “positive” luôn tốt**; primary tăng là mong muốn, support tăng là rủi ro. Chú thích rõ hướng lợi/hại.

### 8.2. Hình nên tránh

- Cột A/B không có interval và trục y bị cắt khiến 0,5 pp nhìn như thay đổi rất lớn.
- Một dấu sao “p<0,05” thay cho effect size và mẫu số.
- Pie chart diễn tả “95% chắc chắn thắng” dựa vào frequentist CI.
- Dải error bar không ghi **95% CI của cái gì** (mean, proportion, effect, prediction).
- Nhiều màu xanh/đỏ cho từng subgroup mà không hiển thị n, CI và interaction check.
- Thể hiện ước lượng kinh tế +24,5 triệu như một forecast P50 được hiệu chuẩn.
- Báo headline “Không hiệu quả” chỉ vì CI chứa 0.
- Không ghi nguồn thời gian và as-of khiến người đọc lẫn dữ liệu chưa đủ follow-up.

### 8.3. Phải có chú giải cho mọi dải

Cần một caption tự chứa, ví dụ:

> “Chấm là chênh tỷ lệ booking confirmed B−A ở nhóm randomize 10.000 users/arm; thanh ngang là CI95% Wald xấp xỉ của risk difference, tính trên kết quả trong 7 ngày. Vạch 0 biểu diễn không thay đổi. Dải không bao gồm sai lệch tracking hoặc độ bất định khi mở rộng thị trường.”

Nếu vẽ **prediction interval** thì chú giải phải đổi: nó bao quát biến động của **một outcome tương lai** dưới mô hình, không phải chỉ độ bất định của mean effect. Không thay nhãn CI bằng PI cho cùng một phép tính.

## 9. Phân biệt các loại khoảng trước khi đưa lên slide

| Công cụ | Tham số/đối tượng | Diễn giải hợp lệ | Không được nhầm |
| --- | --- | --- | --- |
| **Frequentist confidence interval** | Hiệu ứng hoặc tham số **cố định** chưa biết | Thủ tục có coverage dài hạn khi giả định đúng | Không là posterior P(effect>0) |
| **Bayesian credible interval** | Tham số theo **posterior** | Xác suất hậu nghiệm trong dải có điều kiện prior/likelihood | Không tự độc lập với prior/model |
| **Prediction interval** | Outcome **mới trong tương lai** | Dải biến động dự đoán theo mô hình/coverage | Không bằng CI của trung bình |
| **Bootstrap interval** | Tham số/ước lượng qua resampling | Xấp xỉ uncertainty dưới quy tắc bootstrap | Không tự sửa selection bias |
| **Scenario range** | Những trạng thái giả định được lựa chọn | “Nếu driver X/Y đổi thì kết quả sẽ…” | Không là khoảng 90%/95% nếu chưa gán xác suất |
| **Sensitivity band** | Kết quả khi đổi giả định | Thấy độ nhạy và điểm đảo quyết định | Không thay causal identification |
| **Tolerance/operational limit** | Mức rủi ro được chấp nhận | Quy tắc kinh doanh/safety | Không phải CI |
| **Range của nhóm con** | Khác biệt descriptive giữa segments | Mô tả variation có sample size | Không tự chứng minh interaction |

Bài tính **Wald CI cho chênh hai tỷ lệ**. Nếu muốn gắn nhãn “95% PI doanh thu quý sau”, phải lập forecast model có demand variability, seasonality, margin uncertainty, calibration và out-of-sample performance.

### 9.1. CI và ngưỡng thực tiễn có thể mâu thuẫn theo hướng nào?

Giả sử threshold kinh doanh yêu cầu **tăng ít nhất 0,4 pp** để đủ nguồn lực triển khai. Kể cả một kết quả có CI95% **[0,05; 0,35] pp** không chứa 0 vẫn **không đạt ngưỡng 0,4 pp**. Ngược lại, CI [−0,19; 1,19] pp chưa xác nhận khác 0 nhưng **không loại trừ lợi ích >0,4 pp**. Truyền đạt cần hai trục: **statistical evidence** và **decision materiality**.

Không chọn threshold 0,4 pp **sau khi thấy estimate 0,5 pp** rồi kể như đã chốt trước. Threshold phải xuất phát từ chi phí, lợi ích tối thiểu, rủi ro và chiến lược có thể giải trình.

### 9.2. Tác động của thiết kế thí nghiệm đến độ rộng interval

Độ rộng CI cho risk difference giảm xấp xỉ theo \(1/\sqrt{n}\) khi các điều kiện khác ổn định, không phải \(1/n\). Nếu tăng mẫu **4 lần**, standard error giảm khoảng **một nửa**. Nhưng thêm người dùng không sửa được:

- assignment bị sai;
- tracking conversion thiếu;
- bias do chọn người theo hậu quả;
- rollout không cùng traffic;
- metric bị thay định nghĩa;
- peeking và selective stopping không được thiết kế trước.

**Dữ liệu nhiều hơn không cứu được một thiết kế sai.** Với nhiều lần đọc kết quả trước khi đạt n định sẵn, cần quy tắc sequential monitoring/alpha spending hoặc Bayesian stopping policy được ghi từ trước; không xem mỗi lần CI95% như một test độc lập không tốn alpha.

## 10. Thực hành Python: chuẩn bị dữ liệu và đối soát các kết luận

Các ô thực hành sử dụng **Python 3, pandas, NumPy, matplotlib**, chạy theo thứ tự, tự tạo dữ liệu tổng hợp, không tải tệp ngoài. **Không chạy thực thi trong lượt soạn bài.** Các `assert` ghi các phép đối soát dự kiến khi người học thực hành; nếu không đạt, cần rà dữ liệu/formula trước khi dùng kết luận.

### Ô 1 — Khóa đối tượng, mốc thời gian, mục tiêu và đơn vị

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

ASSIGNMENT_START = pd.Timestamp(
    "2026-10-01T00:00:00Z"
)
ASSIGNMENT_END_EXCLUSIVE = pd.Timestamp(
    "2026-11-01T00:00:00Z"
)
FOLLOWUP_DAYS = 7
AS_OF = pd.Timestamp("2026-12-15T00:00:00Z")

ARM_ORDER = ["A","B"]
DEVICES = ["Mobile","Desktop"]
Z_95 = 1.96
MAX_SUPPORT_INCREASE_PP = 0.30
INCREMENTAL_MARGIN_M_PER_BOOKING = 0.13
ROLLOUT_FIXED_COST_M = 8.0
ANALYSIS_VERSION = "fee_clarity_storytelling_v1"

assert ASSIGNMENT_START < ASSIGNMENT_END_EXCLUSIVE
assert AS_OF >= (
    ASSIGNMENT_END_EXCLUSIVE
    + pd.Timedelta(days=FOLLOWUP_DAYS)
)
assert ARM_ORDER == ["A","B"]
assert DEVICES == ["Mobile","Desktop"]
assert Z_95 == 1.96
assert MAX_SUPPORT_INCREASE_PP == 0.30
print(ANALYSIS_VERSION,AS_OF)
~~~

**7-day maturity** phải có sau assignment cuối tháng. “Snapshot đã cập nhật hôm nay” không đủ nếu một số users chưa đi hết cửa sổ theo dõi; dashboard phải phân biệt **refresh time** với **outcome maturity**.

### Ô 2 — Nhập đúng bốn hàng giả định arm × device

~~~python
facts = pd.DataFrame([
    {"arm":"A","device":"Mobile",
     "users":6000,"booked_users":360,
     "support_users":165},
    {"arm":"B","device":"Mobile",
     "users":6000,"booked_users":420,
     "support_users":180},
    {"arm":"A","device":"Desktop",
     "users":4000,"booked_users":280,
     "support_users":105},
    {"arm":"B","device":"Desktop",
     "users":4000,"booked_users":270,
     "support_users":110},
])
facts["outcome_window_days"] = FOLLOWUP_DAYS
facts["as_of_utc"] = AS_OF

assert facts.shape == (4,7)
assert not facts.duplicated(
    ["arm","device"]
).any()
assert facts["users"].sum() == 20000
assert facts["booked_users"].sum() == 1330
assert facts["support_users"].sum() == 560

print(facts.to_string(index=False))
~~~

Bốn dòng **không chứng minh assignment thật đã randomize đúng**; muốn kiểm tra thực nghiệm cần dữ liệu user-level canonical, assignment log, A/A test nếu có, Sample Ratio Mismatch (SRM), event completeness và rollout exposure.

### Ô 3 — QA metric contract và denominator

~~~python
assert set(facts["arm"]) == set(ARM_ORDER)
assert set(facts["device"]) == set(DEVICES)
assert facts[
    ["users","booked_users","support_users"]
].notna().all().all()
assert facts["users"].gt(0).all()
assert facts["booked_users"].ge(0).all()
assert facts["support_users"].ge(0).all()
assert facts["booked_users"].le(
    facts["users"]
).all()
assert facts["support_users"].le(
    facts["users"]
).all()
assert facts["outcome_window_days"].eq(7).all()
assert facts["as_of_utc"].eq(AS_OF).all()

for arm in ARM_ORDER:
    sub = facts.loc[facts["arm"].eq(arm)]
    assert len(sub) == 2
    assert sub["users"].sum() == 10000

assert facts.groupby("arm")[
    "users"
].sum().to_dict() == {"A":10000,"B":10000}
print("Input QA PASS (synthetic aggregate constraints)")
~~~

Trong production nên kiểm tra thêm **uniqueness ở cấp user**, công bằng assignment, missing event, crossover, bot/employee filtering và ghi nhận segment **trước treatment**. Kiểm tra `users=10000` không chứng minh các user thực sự độc lập nếu identity bị gộp/trùng.

### Ô 4 — Cơ chế tổng hợp: cộng users trước khi chia

~~~python
overall = (
    facts.groupby("arm",as_index=True)
    .agg(
        users=("users","sum"),
        booked_users=("booked_users","sum"),
        support_users=("support_users","sum"),
    )
    .reindex(ARM_ORDER)
)
overall["booking_rate"] = (
    overall["booked_users"]/overall["users"]
)
overall["support_rate"] = (
    overall["support_users"]/overall["users"]
)

assert overall["users"].tolist() == [
    10000,10000
]
assert overall["booked_users"].tolist() == [
    640,690
]
assert overall["support_users"].tolist() == [
    270,290
]
np.testing.assert_allclose(
    overall["booking_rate"],[.064,.069]
)
np.testing.assert_allclose(
    overall["support_rate"],[.027,.029]
)
print(overall.round(6).to_string())
~~~

Không dùng `AVG(booking_rate)` của Mobile và Desktop vì nhóm có quy mô khác nhau: đúng là **SUM(booked_users)/SUM(users)**.

### Ô 5 — Quy đổi điểm phần trăm, tỷ lệ tương đối và counts

~~~python
p_a = float(overall.loc["A","booking_rate"])
p_b = float(overall.loc["B","booking_rate"])
n_a = int(overall.loc["A","users"])
n_b = int(overall.loc["B","users"])

delta_booking_rate = p_b-p_a
delta_booking_pp = 100*delta_booking_rate
relative_lift = delta_booking_rate/p_a
delta_booked_users = (
    int(overall.loc["B","booked_users"])
    -int(overall.loc["A","booked_users"])
)

assert np.isclose(p_a,.064)
assert np.isclose(p_b,.069)
assert np.isclose(delta_booking_rate,.005)
assert np.isclose(delta_booking_pp,.5)
assert np.isclose(relative_lift,.078125)
assert delta_booked_users == 50

print({
    "A_booking_rate":p_a,
    "B_booking_rate":p_b,
    "delta_pp":delta_booking_pp,
    "relative_lift_pct":100*relative_lift,
    "observed_difference_in_users":
        delta_booked_users,
})
~~~

**Δ0,5 pp** là absolute risk difference. **+7,8125%** là relative uplift so với 6,4% của A. Không lấy 0,5% tương đối khi kết luận là 0,5 pp.

### Ô 6 — Hàm CI Wald xấp xỉ cho chênh hai tỷ lệ

~~~python
def risk_difference_wald(
    x_a,n_a,x_b,n_b,z=Z_95
):
    if not (
        0 <= x_a <= n_a
        and 0 <= x_b <= n_b
        and n_a > 0 and n_b > 0
    ):
        raise ValueError(
            "Invalid successes or denominators"
        )
    pa = x_a/n_a
    pb = x_b/n_b
    estimate = pb-pa
    se = np.sqrt(
        pa*(1-pa)/n_a
        +pb*(1-pb)/n_b
    )
    return {
        "p_a":pa,
        "p_b":pb,
        "delta":estimate,
        "se":float(se),
        "ci_low":float(estimate-z*se),
        "ci_high":float(estimate+z*se),
    }

booking_ci = risk_difference_wald(
    x_a=640,n_a=10000,
    x_b=690,n_b=10000,
)
assert np.isclose(
    booking_ci["delta"],.005
)
assert np.isclose(
    booking_ci["se"],.0035233932508307955
)
assert np.isclose(
    booking_ci["ci_low"],-.0019058507716283547
)
assert np.isclose(
    booking_ci["ci_high"],.011905850771628364
)
assert booking_ci["ci_low"] < 0
assert booking_ci["ci_high"] > 0

print({
    k:round(v,7)
    for k,v in booking_ci.items()
})
~~~

**Thủ tục Wald** cho interval dựa trên xấp xỉ chuẩn, nhóm độc lập và metric được đo đúng. Nếu n nhỏ hoặc p gần 0/1, nên cân nhắc score/Newcombe hoặc phương pháp phù hợp thiết kế. Dùng CI có sẵn không thay thế thử nghiệm randomization/data-quality checks.

### Ô 7 — Guardrail cũng có hiệu ứng và CI, không chỉ một p-value

~~~python
support_ci = risk_difference_wald(
    x_a=270,n_a=10000,
    x_b=290,n_b=10000,
)

assert np.isclose(
    support_ci["p_a"],.027
)
assert np.isclose(
    support_ci["p_b"],.029
)
assert np.isclose(
    support_ci["delta"],.002
)
assert np.isclose(
    support_ci["se"],.0023330237889914456
)
assert np.isclose(
    support_ci["ci_low"],-.002572726626423232
)
assert np.isclose(
    support_ci["ci_high"],.006572726626423235
)
assert support_ci["ci_low"] < 0
assert (
    100*support_ci["ci_high"]
    > MAX_SUPPORT_INCREASE_PP
)

print({
    "support_effect_pp":
        100*support_ci["delta"],
    "support_CI_low_pp":
        100*support_ci["ci_low"],
    "support_CI_high_pp":
        100*support_ci["ci_high"],
})
~~~

**Chưa loại trừ** mức tăng support lớn hơn ngưỡng +0,30 pp. Không gọi B “an toàn về support” chỉ vì CI support chứa 0 hoặc p-value hai phía không đạt ngưỡng.

### Ô 8 — DataFrame sẵn cho một biểu đồ hiệu ứng

~~~python
effect_rows = pd.DataFrame([
    {
        "metric":"Booking conversion (higher better)",
        "effect_pp":100*booking_ci["delta"],
        "low_pp":100*booking_ci["ci_low"],
        "high_pp":100*booking_ci["ci_high"],
        "n_A":10000,"n_B":10000,
        "direction":"increase desired",
    },
    {
        "metric":"Support incidence (higher worse)",
        "effect_pp":100*support_ci["delta"],
        "low_pp":100*support_ci["ci_low"],
        "high_pp":100*support_ci["ci_high"],
        "n_A":10000,"n_B":10000,
        "direction":"increase undesired",
    },
])

assert len(effect_rows) == 2
assert effect_rows["n_A"].eq(10000).all()
assert effect_rows["n_B"].eq(10000).all()
assert effect_rows[
    "low_pp"
].lt(effect_rows["effect_pp"]).all()
assert effect_rows[
    "high_pp"
].gt(effect_rows["effect_pp"]).all()

print(effect_rows.round(4).to_string(index=False))
~~~

Nên ghi **direction tốt/xấu** riêng cho từng metric; +0,2 pp support không thể dùng cùng ngữ nghĩa màu xanh như +0,5 pp booking.
### Ô 9 — Biểu đồ estimate và CI có vạch 0

~~~python
fig,ax = plt.subplots(figsize=(10,4))

for idx,row in enumerate(
    effect_rows.itertuples(index=False)
):
    left_error = (
        row.effect_pp-row.low_pp
    )
    right_error = (
        row.high_pp-row.effect_pp
    )
    ax.errorbar(
        row.effect_pp,
        idx,
        xerr=np.array([
            [left_error],[right_error]
        ]),
        fmt="o",
        capsize=6,
    )
    ax.annotate(
        f"{row.effect_pp:+.2f} pp"
        f" [{row.low_pp:+.2f},"
        f" {row.high_pp:+.2f}]",
        (row.effect_pp,idx),
        xytext=(7,8),
        textcoords="offset points",
    )

ax.axvline(
    0,linestyle="--",
    label="No change (0 pp)"
)
ax.set_yticks(range(len(effect_rows)))
ax.set_yticklabels(
    effect_rows["metric"].tolist()
)
ax.set_xlim(-0.6,1.6)
ax.set(
    xlabel="B − A, percentage points",
    title=(
        "Approximate 95% Wald confidence intervals"
        " — 10,000 users/arm"
    ),
)
ax.invert_yaxis()
ax.legend()
plt.tight_layout()
plt.show()

assert effect_rows["low_pp"].lt(0).all()
assert effect_rows["high_pp"].gt(0).all()
~~~

Người xem thấy **cả hai khoảng cắt qua 0**, thay vì bị cuốn theo hai con số trung bình của A/B. Không tô cả hai “tốt” chỉ vì điểm ước lượng dương: **support tăng là hướng bất lợi**, trong khi booking tăng là hướng mong muốn. Vạch 0 không phải ngưỡng kinh doanh duy nhất.

### Ô 10 — Chênh booking conversion và CI theo device

~~~python
device_results = []
for device in DEVICES:
    pair = facts.loc[
        facts["device"].eq(device)
    ].set_index("arm")
    result = risk_difference_wald(
        x_a=int(pair.loc["A","booked_users"]),
        n_a=int(pair.loc["A","users"]),
        x_b=int(pair.loc["B","booked_users"]),
        n_b=int(pair.loc["B","users"]),
    )
    device_results.append({
        "device":device,
        "n_A":int(pair.loc["A","users"]),
        "n_B":int(pair.loc["B","users"]),
        **result,
    })

device_effects = (
    pd.DataFrame(device_results)
    .set_index("device")
    .reindex(DEVICES)
)
assert device_effects["n_A"].tolist() == [
    6000,4000
]
assert device_effects["n_B"].tolist() == [
    6000,4000
]
assert np.isclose(
    device_effects.loc["Mobile","delta"],.01
)
assert np.isclose(
    device_effects.loc["Desktop","delta"],-.0025
)
assert np.isclose(
    device_effects.loc["Mobile","ci_low"],.00118
)
assert np.isclose(
    device_effects.loc["Mobile","ci_high"],.01882
)
assert np.isclose(
    device_effects.loc["Desktop","ci_low"],
    -.013589328992324108
)
assert np.isclose(
    device_effects.loc["Desktop","ci_high"],
    .008589328992324107
)

print(
    (device_effects[[
        "delta","ci_low","ci_high"
    ]]*100).round(4).to_string()
)
~~~

Mobile và desktop là **exploratory segments** nếu không được chốt trong analysis plan. Khi đọc nhiều phân khúc, cần ghi số lượng đã thử, sample sizes và tránh chọn kết luận “đẹp” nhất sau khi xem dữ liệu.

### Ô 11 — Kiểm tra interaction thay vì so hai nhãn “significant”

~~~python
mobile = device_effects.loc["Mobile"]
desktop = device_effects.loc["Desktop"]

interaction_delta = (
    mobile["delta"]-desktop["delta"]
)
interaction_se = np.sqrt(
    mobile["se"]**2+desktop["se"]**2
)
interaction_low = (
    interaction_delta-Z_95*interaction_se
)
interaction_high = (
    interaction_delta+Z_95*interaction_se
)

assert np.isclose(interaction_delta,.0125)
assert np.isclose(
    interaction_se,.007229172670506633
)
assert np.isclose(
    interaction_low,-.0016691784341929996
)
assert np.isclose(
    interaction_high,.026669178434193003
)
assert interaction_low < 0 < interaction_high

print({
    "difference_of_effects_pp":
        100*interaction_delta,
    "CI95_low_pp":100*interaction_low,
    "CI95_high_pp":100*interaction_high,
})
~~~

**CI interaction chứa 0**. Vì vậy **không** kết luận “treatment chắc chắn hiệu quả hơn trên mobile”. Phần cộng phương sai ở đây dựa trên giả định các nhóm users/arms độc lập theo thiết kế bài; nếu cùng người có nhiều device hoặc phân cụm, phải điều chỉnh covariance.

### Ô 12 — Tái đối soát tổng từ nhóm và weights

~~~python
device_weights_a = (
    facts.loc[facts["arm"].eq("A")]
    .set_index("device")["users"]
    .reindex(DEVICES)/n_a
)
device_weights_b = (
    facts.loc[facts["arm"].eq("B")]
    .set_index("device")["users"]
    .reindex(DEVICES)/n_b
)
assert np.isclose(
    device_weights_a.sum(),1
)
assert np.isclose(
    device_weights_b.sum(),1
)
np.testing.assert_allclose(
    device_weights_a,device_weights_b
)
np.testing.assert_allclose(
    device_weights_a.to_numpy(),[.6,.4]
)

reweighted_difference = (
    device_weights_b.to_numpy()
    *device_effects["delta"].to_numpy()
).sum()
assert np.isclose(
    reweighted_difference,
    delta_booking_rate
)
assert np.isclose(
    .6*.01+.4*(-.0025),.005
)

print({
    "weights":device_weights_b.to_dict(),
    "weighted_device_delta_pp":
        100*reweighted_difference,
})
~~~

Trong bộ ví dụ, weights device **giống nhau ở hai arm**, nên tổng chênh đúng bằng weighted mean của hai device effects. Nếu weights khác nhau hoặc phân khúc bị treatment ảnh hưởng, cần xem lại estimand và cách chuẩn hóa; không suy cùng một phép cộng đơn giản.

### Ô 13 — Chuyển effect sang contribution với giả định rõ

~~~python
PLATFORM_FEE_M_PER_BOOKING = 0.18
VARIABLE_COST_M_PER_BOOKING = 0.05

incremental_margin_m = (
    PLATFORM_FEE_M_PER_BOOKING
    -VARIABLE_COST_M_PER_BOOKING
)
assert np.isclose(
    incremental_margin_m,
    INCREMENTAL_MARGIN_M_PER_BOOKING
)

CIRCULATION_USERS = 10000
expected_extra_booking_users = (
    CIRCULATION_USERS*delta_booking_rate
)
conditional_value_m = (
    expected_extra_booking_users
    *incremental_margin_m
)
conditional_value_ci_m = (
    np.array([
        booking_ci["ci_low"],
        booking_ci["ci_high"],
    ])
    *CIRCULATION_USERS
    *incremental_margin_m
)

assert np.isclose(
    expected_extra_booking_users,50
)
assert np.isclose(conditional_value_m,6.5)
np.testing.assert_allclose(
    conditional_value_ci_m,
    [-2.477606003116861,
     15.477606003116874],
)

print({
    "expected_extra_users":expected_extra_booking_users,
    "point_contribution_m":conditional_value_m,
    "CI_contribution_m":conditional_value_ci_m,
})
~~~

**Đây là dải biến đổi của CI conversion với margin cố định**, không phải CI bao phủ mọi chi phí và doanh thu. Nếu customer support tăng, cancellation khác, ABV hay take rate thay đổi thì contribution thực có thể khác. Không xem 50 booking users thêm là doanh thu chắc chắn trong tương lai.

### Ô 14 — Rollout hypothetical cho 50.000 users và chi phí cố định

~~~python
ROLLOUT_USERS = 50000

net_value_point_m = (
    ROLLOUT_USERS
    *delta_booking_rate
    *incremental_margin_m
    -ROLLOUT_FIXED_COST_M
)
net_value_ci_m = (
    np.array([
        booking_ci["ci_low"],
        booking_ci["ci_high"],
    ])
    *ROLLOUT_USERS
    *incremental_margin_m
    -ROLLOUT_FIXED_COST_M
)
break_even_delta_rate = (
    ROLLOUT_FIXED_COST_M
    /(ROLLOUT_USERS*incremental_margin_m)
)

assert np.isclose(net_value_point_m,24.5)
np.testing.assert_allclose(
    net_value_ci_m,
    [-20.388030015584306,
     69.38803001558436],
)
assert np.isclose(
    100*break_even_delta_rate,
    .12307692307692308
)
assert (
    booking_ci["ci_low"]
    <break_even_delta_rate
    <booking_ci["ci_high"]
)
print({
    "point_net_m":net_value_point_m,
    "transformed_CI_net_m":net_value_ci_m,
    "break_even_delta_pp":
        100*break_even_delta_rate,
})
~~~

**Cận âm không có nghĩa rollout chắc lỗ**, điểm dương không có nghĩa rollout chắc lãi. Cả hai dựa trên giả định hiệu ứng giữ nguyên, cost cố định và margin có thể dùng để quy đổi; không bao gồm biến động nhu cầu/giá/chi phí thực tế.

### Ô 15 — Sensitivity theo số users và margin mỗi booking

~~~python
VOLUMES = [10000,50000,100000]
MARGINS_M = [.10,.13,.16]
sensitivity_rows = []

for volume in VOLUMES:
    for margin in MARGINS_M:
        sensitivity_rows.append({
            "rollout_users":volume,
            "margin_m_per_booking":margin,
            "point_net_m":(
                volume*delta_booking_rate*margin
                -ROLLOUT_FIXED_COST_M
            ),
            "lower_net_m":(
                volume*booking_ci["ci_low"]*margin
                -ROLLOUT_FIXED_COST_M
            ),
            "upper_net_m":(
                volume*booking_ci["ci_high"]*margin
                -ROLLOUT_FIXED_COST_M
            ),
        })

sensitivity = pd.DataFrame(
    sensitivity_rows
)
assert sensitivity.shape == (9,5)
row_50k_13 = sensitivity.loc[
    sensitivity["rollout_users"].eq(50000)
    &sensitivity[
        "margin_m_per_booking"
    ].eq(.13)
].iloc[0]
assert np.isclose(
    row_50k_13["point_net_m"],24.5
)
assert (
    sensitivity["lower_net_m"]
    <=sensitivity["point_net_m"]
).all()
assert (
    sensitivity["upper_net_m"]
    >=sensitivity["point_net_m"]
).all()

print(sensitivity.round(3).to_string(index=False))
~~~

Với nhóm triển khai 10.000 users và fixed cost 8 triệu, điểm net với margin0,13m chỉ **−1,5 triệu**, khác rollout50k **+24,5 triệu**. **Scale làm thay đổi kinh tế**, đồng thời có thể làm chính hiệu ứng conversion/margin/guardrail thay đổi; bảng sensitivity không phải forecast thực nghiệm về quy mô.

### Ô 16 — Kích thước mẫu tham khảo để đạt độ chính xác tốt hơn

~~~python
# Simple independent two-arm normal-approximation design,
# 80% power, two-sided alpha=0.05, target absolute delta=.005.
ALPHA_Z = 1.96
POWER_80_Z = 0.8416
PLANNING_BASELINE_P = 0.0665
TARGET_ABSOLUTE_DELTA = 0.005

approx_n_per_arm = np.ceil(
    2
    *(ALPHA_Z+POWER_80_Z)**2
    *PLANNING_BASELINE_P
    *(1-PLANNING_BASELINE_P)
    /TARGET_ABSOLUTE_DELTA**2
)
assert 38000 < approx_n_per_arm < 40000
assert approx_n_per_arm > 10000
print({
    "approx_users_per_arm":int(
        approx_n_per_arm
    ),
    "target_effect_pp":
        100*TARGET_ABSOLUTE_DELTA,
})
~~~

Kết quả **xấp xỉ 39.000 users mỗi arm** dưới công thức cân bằng hai nhóm, độc lập, không có repeated looks/cluster/covariates và giả định baseline đúng. Đây là **planning heuristic**, không phải cam kết kết quả sẽ có ý nghĩa thống kê khi đạt n hoặc khuyến nghị “kéo dài vô hạn”. Với guardrail, nhiều outcome và rollout constraints, cần **power/design riêng** và xác định stop rules từ đầu.

### Ô 17 — Mô phỏng plug-in sampling uncertainty, không phải posterior

~~~python
rng = np.random.default_rng(20261215)
REPLICATIONS = 5000

# Parametric plug-in simulation under fitted pA and pB.
sim_x_a = rng.binomial(
    n=n_a,p=p_a,size=REPLICATIONS
)
sim_x_b = rng.binomial(
    n=n_b,p=p_b,size=REPLICATIONS
)
sim_deltas = (
    sim_x_b/n_b-sim_x_a/n_a
)
sim_quantiles = np.quantile(
    sim_deltas,[.025,.975]
)
assert len(sim_deltas) == REPLICATIONS
assert len(sim_quantiles) == 2
assert sim_quantiles[0] < sim_quantiles[1]
assert -.01 < sim_quantiles[0] < .01
assert 0 < sim_quantiles[1] < .03

print({
    "simulated_delta_quantiles_pp":
        100*sim_quantiles,
    "wald_ci_pp":
        100*np.array([
            booking_ci["ci_low"],
            booking_ci["ci_high"],
        ]),
})
~~~

Đây là **mô phỏng phân phối lấy mẫu từ tỷ lệ plug-in đã ước lượng**. Các quantiles thay đổi chút theo seed và không phải credible interval hậu nghiệm. **Đặc biệt, tỷ lệ lần mô phỏng có delta>0 không phải xác suất posterior hiệu ứng thật dương**. Nó dùng để quan sát độ dao động của ước lượng dưới mô hình giả định; đừng biến nó thành bằng chứng nhân quả mới.

### Ô 18 — Decision gate và bản tóm tắt có thể bàn giao

~~~python
primary_gate = (
    booking_ci["ci_low"] > 0
)
support_gate = (
    100*support_ci["ci_high"]
    <MAX_SUPPORT_INCREASE_PP
)
# Synthetic input QA passed in this notebook, but real
# tracking/randomization QA is NOT established.
real_data_quality_verified = False

ready_for_rollout = (
    primary_gate
    and support_gate
    and real_data_quality_verified
)
decision = (
    "ROLL_OUT" if ready_for_rollout
    else "HOLD_FOR_MORE_EVIDENCE"
)

handoff = pd.DataFrame([{
    "analysis_version":ANALYSIS_VERSION,
    "source_type":"SYNTHETIC",
    "snapshot_as_of_utc":str(AS_OF),
    "population":"eligible new randomized users",
    "outcome_window_days":FOLLOWUP_DAYS,
    "n_users_A":n_a,
    "n_users_B":n_b,
    "booking_rate_A":p_a,
    "booking_rate_B":p_b,
    "booking_delta_pp":delta_booking_pp,
    "booking_relative_lift":relative_lift,
    "booking_CI95_low_pp":
        100*booking_ci["ci_low"],
    "booking_CI95_high_pp":
        100*booking_ci["ci_high"],
    "CI_method":"approx unpooled Wald",
    "support_delta_pp":
        100*support_ci["delta"],
    "support_CI95_low_pp":
        100*support_ci["ci_low"],
    "support_CI95_high_pp":
        100*support_ci["ci_high"],
    "interaction_delta_pp":
        100*interaction_delta,
    "interaction_CI95_low_pp":
        100*interaction_low,
    "interaction_CI95_high_pp":
        100*interaction_high,
    "rollout_users_scenario":ROLLOUT_USERS,
    "margin_m_per_extra_booking":incremental_margin_m,
    "one_time_rollout_cost_m":
        ROLLOUT_FIXED_COST_M,
    "hypothetical_point_net_m":
        net_value_point_m,
    "hypothetical_CI_low_net_m":
        float(net_value_ci_m[0]),
    "hypothetical_CI_high_net_m":
        float(net_value_ci_m[1]),
    "primary_gate_met":primary_gate,
    "support_gate_met":support_gate,
    "real_tracking_verified":
        real_data_quality_verified,
    "decision":decision,
    "causal_caveat":
        "randomization assumed, not audited",
    "external_validity":
        "not established for future rollout",
}])
assert len(handoff) == 1
assert handoff.shape[1] >= 30
assert not primary_gate
assert not support_gate
assert decision == "HOLD_FOR_MORE_EVIDENCE"
assert handoff.loc[
    0,"source_type"
] == "SYNTHETIC"

print(handoff.round(5).to_string(index=False))
~~~

**Handoff không có nghĩa experiment đã đủ điều kiện công bố hoặc triển khai.** Kết quả có thể dùng làm template *sau* khi data owner xác minh assignment events, control/treatment leakage, nguyên tắc follow-up, outcome definitions, sample ratio mismatch, monitoring plan, metric owner, safeguard và phê duyệt bởi người có trách nhiệm.
## 11. SQL minh họa: bảo toàn denominator và cửa sổ kết quả

Hai truy vấn dưới đây dùng cú pháp **PostgreSQL minh họa**, không kết nối database thật. Giả định data source đã được kiểm duyệt:

- `experiment_assignments` có **đúng một** assignment canonical cho mỗi user: `user_id`, `assigned_at_utc`, `arm`, `device_at_assignment`, `experiment_id`, `is_eligible`.
- `booking_events` có `user_id`, `confirmed_at_utc`, `ingested_at_utc`, `is_valid_confirmed`.
- `support_tickets` có `user_id`, `created_at_utc`, `ingested_at_utc`, `ticket_is_valid`.

### 11.1. Một user một dòng outcome, không join làm nhân bản người

~~~sql
-- PostgreSQL example only.
-- Verify uniqueness and assignment-arm consistency FIRST.
WITH assigned_users AS (
    SELECT
        user_id,
        arm,
        device_at_assignment AS device,
        assigned_at_utc
    FROM experiment_assignments
    WHERE experiment_id = 'fee_clarity_v1'
      AND is_eligible = TRUE
      AND assigned_at_utc >=
          TIMESTAMPTZ '2026-10-01 00:00:00+00'
      AND assigned_at_utc <
          TIMESTAMPTZ '2026-11-01 00:00:00+00'
),
outcomes AS (
    SELECT
        a.user_id,
        a.arm,
        a.device,
        CASE WHEN EXISTS (
            SELECT 1
            FROM booking_events AS b
            WHERE b.user_id = a.user_id
              AND b.is_valid_confirmed = TRUE
              AND b.confirmed_at_utc >= a.assigned_at_utc
              AND b.confirmed_at_utc <
                  a.assigned_at_utc + INTERVAL '7 days'
              AND b.ingested_at_utc <
                  TIMESTAMPTZ '2026-12-15 00:00:00+00'
        ) THEN 1 ELSE 0 END AS booked_user,
        CASE WHEN EXISTS (
            SELECT 1
            FROM support_tickets AS t
            WHERE t.user_id = a.user_id
              AND t.ticket_is_valid = TRUE
              AND t.created_at_utc >= a.assigned_at_utc
              AND t.created_at_utc <
                  a.assigned_at_utc + INTERVAL '7 days'
              AND t.ingested_at_utc <
                  TIMESTAMPTZ '2026-12-15 00:00:00+00'
        ) THEN 1 ELSE 0 END AS support_user
    FROM assigned_users AS a
)
SELECT
    arm, device,
    COUNT(*) AS users,
    SUM(booked_user) AS booked_users,
    SUM(support_user) AS support_users
FROM outcomes
GROUP BY arm, device
ORDER BY arm, device;
~~~

**Hợp đồng quan trọng:** nếu `experiment_assignments` thực tế có hai rows cho một user do retry, cần dedupe/resolve conflicts **trước** query và ghi audit. `EXISTS` giúp một user có ba booking events vẫn chỉ **1** trong numerator; nó **không cứu** lỗi duplicate ở assignment table. Khi một user có multiple assignments/crossover phải xử lý theo prespecified rule, không lặng lẽ bỏ bất lợi.

**Cohort:** booking/ticket được liên kết với **user đã assigned**, trong **7 ngày sau assignment**, không đo theo tháng booking. Với real data, nếu outcome xảy ra trước khi UI thực sự được render, cần làm rõ exposure, ITT estimand và tracking; không tự chuyển denominator sang chỉ users đã click sản phẩm.

### 11.2. Tỷ lệ đúng phải tính từ COUNT và SUM

Nếu đã có `experiment_user_outcomes` một row/user với outcome nhị phân:

~~~sql
SELECT
    arm,
    COUNT(*) AS randomized_users,
    SUM(booked_user) AS booked_users,
    SUM(support_user) AS support_users,
    SUM(booked_user)::numeric
        / NULLIF(COUNT(*),0) AS booking_rate,
    SUM(support_user)::numeric
        / NULLIF(COUNT(*),0) AS support_rate
FROM experiment_user_outcomes
WHERE experiment_id = 'fee_clarity_v1'
  AND eligible = TRUE
GROUP BY arm
ORDER BY arm;
~~~

**Không lấy `AVG(rate)` của từng device** hoặc đếm số event click/booking thay cho distinct randomized users nếu KPI là xác suất một user có conversion. Nếu một arm thiếu denominator, hiển thị **N/A và điều tra data quality**, không gán 0%.

### 11.3. Checklist trước khi công bố một biểu đồ bất định

- Khóa `experiment_id`, `metric_version`, `randomization_unit`, `population`, `start/end dates` và `as_of`.
- Kiểm tra **SRM** và số user distinct theo arm; đối soát assignment với analytics.
- Nếu có **repeated users** hoặc assignment theo cụm, không dùng SE IID đơn giản.
- Bảo đảm outcome 7 ngày đã mature và late arrivals trong policy.
- Tách booking confirmed khỏi payment/refund/cancelled booking nếu bản chất quyết định cần chúng.
- Support ticket là người có ít nhất một ticket, không phải số tickets.
- Kiểm tra đồng nhất events và feature rollout theo arm, không có contamination.
- Nếu có segment, segment phải được định nghĩa trước treatment hoặc giải thích post-treatment caveat.
- CI được gắn tên phương pháp, mức tin cậy, effect unit và baseline.
- Không bỏ nhóm/test trông xấu hoặc đổi ngưỡng sau khi xem outcome.

## 12. Viết kết quả cho ba đối tượng khác nhau

### 12.1. Cho lãnh đạo: một câu quyết định có điều kiện

Một bản tóm tắt không cần chi tiết công thức ngay trang đầu:

> “Phiên bản B có conversion quan sát cao hơn A **+0,50 pp**, nhưng CI95% **−0,19..+1,19 pp** chưa xác nhận lợi ích; upper CI của support incidence **+0,66 pp** còn vượt ngưỡng chấp nhận **+0,30 pp**. Theo gate thí nghiệm giả định đã xác định trước, chưa triển khai diện rộng. Kiểm tra randomization/tracking, tiếp tục theo sample plan và xem lại kết quả tại mốc đánh giá tiếp theo.”

Câu này **trực tiếp trả lời quyết định**, nêu bằng chứng quan trọng và không làm người đọc phải tự suy từ hàng loạt biểu đồ.

### 12.2. Cho Product/Growth: làm rõ cơ chế và giả thuyết

> “Trong nhóm mobile, B có conversion 7,00% so với 6,00% của A; ở desktop là 6,75% so với 7,00%. Chênh hai hiệu ứng ước lượng **+1,25 pp**, nhưng CI tương tác khoảng **−0,17..+2,67 pp**, nên chưa xác nhận hiệu ứng khác nhau giữa các thiết bị. Cần kiểm tra funnel và chất lượng exposure theo device, đồng thời chốt trước liệu sẽ dùng segmentation cho một confirmatory test hay chỉ để chẩn đoán.”

Câu Product/Growth có thể nêu **cơ chế khả dĩ** như độ rõ thông tin phí trên màn hình nhỏ, nhưng phải gọi là **giả thuyết**, không là root cause đã được đo.

### 12.3. Cho Finance/Operations: tách phép quy đổi kinh tế khỏi bằng chứng

> “Nếu giữ +0,5 pp trên 50.000 users và mỗi booking tăng đóng góp 0,13 triệu VND, điểm tính toán là **+32,5 triệu trước chi phí 8 triệu**, còn **+24,5 triệu** sau chi phí. Dải chuyển đổi từ CI của effect cho net proxy khoảng **−20,4 đến +69,4 triệu** với margin/cost cố định. Đó không phải dự báo lợi nhuận đầy đủ; cần kiểm tra cancellation, support burden, ABV và khả năng duy trì hiệu ứng trước khi đưa vào kế hoạch tài chính.”

Không tự báo **“95% NPV nằm trong dải”** khi chưa có mô hình cash flows, chiết khấu, variance/covariance của drivers hoặc forecast calibration.

### 12.4. Rút ngắn mà không bỏ những từ quyết định nghĩa

Các bản tóm tắt có thể rút còn **hai câu**, nhưng không được bỏ bốn thành tố:

- **Hiệu ứng và đơn vị**: +0,50 pp.
- **Bất định**: −0,19..+1,19 pp, approximate 95% CI.
- **Rủi ro/giới hạn**: support guardrail và điều kiện validity.
- **Hành động**: chưa đủ cơ sở để rollout theo gate, cần kiểm chứng.

Viết “**B có tín hiệu tăng booking; chưa đủ bằng chứng để rollout**” chấp nhận được trong tiêu đề **nếu ngay bên dưới có n, CI, guardrail và quyết định**. Không nên viết “có lẽ tạm ổn” vì không cho người đọc biết rủi ro nào quyết định hành động.

## 13. Bất định ngoài con số: cách xử lý khi dữ liệu chưa hoàn chỉnh

### 13.1. Nếu thiếu tracking của một arm

Giả sử sau khi viết báo cáo phát hiện treatment không ghi một loại booking event trên phiên bản app cũ. **Không** nên chỉ thêm ±0,2 pp vào CI cho “an toàn”; đó là **measurement bias có cấu trúc**, không nhất thiết tuân mô hình thống kê. Cần:

1. Phân định phát hành nào và bao nhiêu users bị ảnh hưởng.
2. So nguồn booking canonical khác nếu tồn tại.
3. Kiểm tra differential missingness theo arm/device.
4. Thiết kế bounded/sensitivity analyses có giả định rõ về missing outcomes.
5. Nếu không thể khôi phục, công bố **quality hold** và không dùng kết quả để rollout.

**Nhiều decimals** trong một interval không bù lại việc dữ liệu sai.

### 13.2. Nếu kết quả bị nhìn quá sớm

Nếu đội kiểm tra mỗi ngày và dừng ngay khi p<0,05 rồi gọi đó là kết luận cuối, false-positive error có thể tăng nếu không có sequential design. Các biện pháp:

- Định trước **sample size và decision checkpoint**.
- Nếu cần giám sát sớm vì an toàn, thiết kế **alpha spending/group sequential** hoặc Bayesian stopping decision phù hợp.
- Ghi mọi lần interim look và lý do.
- Không đổi primary metric sau khi thấy tác động ở subgroup khác.
- Nếu thử nhiều hypotheses, có kế hoạch multiplicity và phân biệt exploratory/confirmatory.

Ở ví dụ, sample size 10.000/arm **chưa đủ để khẳng định positive effect** theo CI 95%; không được tự “thu thêm 1.000 mỗi ngày cho tới khi đẹp p” mà không có phương pháp stopping.

### 13.3. Nếu mẫu lớn làm effect nhỏ có ý nghĩa

Với mẫu đủ lớn, một chênh **+0,05 pp** có thể có CI không chứa 0, nhưng nếu chi phí triển khai vượt giá trị thêm thì **không đáng làm**. Conversely, một chênh **+0,5 pp** chưa significance ở mẫu nhỏ vẫn có thể **đáng tiếp tục đo** nếu giá trị tiềm năng lớn và chi phí thông tin thấp.

Thông điệp phải có **hai ngưỡng**:

\[
\boxed{
\text{Statistical evidence}
\quad\text{và}\quad
\text{Decision value / risk tolerance}.
}
\]

Không biến ngưỡng 0,05 p-value thành ngưỡng lợi ích kinh doanh.

### 13.4. Nếu quan sát phân khúc với n rất nhỏ

Một nhóm 20 users có 2 bookings ở A và 4 ở B có vẻ tăng từ10% lên20% — tức +10 pp — nhưng uncertainty rất lớn. Một chart gắn nhãn “+100%” dễ lừa. Luôn báo **n, absolute counts**, uncertainty nếu phù hợp, và có chính sách **minimum sample display / suppression** để tránh rò rỉ thông tin về nhóm rất nhỏ.

**Không chỉ phóng to segment đẹp rồi bỏ global result**; cần báo toàn bộ tập segment đã thử hoặc giải thích exploratory selection.

### 13.5. Nếu stakeholder cần một quyết định ngay

Không phải lúc nào cũng có thể “thu thêm dữ liệu”. Khi thời gian hạn chế:

- Ghi **alternative actions**: rollout toàn bộ, rollout có giới hạn, giữ control, thêm thí nghiệm.
- Ghi **cost of wrong decision**, reversibility và stakeholder constraints.
- Xem **điểm ước lượng + downside plausible + guardrails**.
- Phân biệt **điều đã đo** với **các giả định ra quyết định**.
- Đề xuất **canary/rollback, monitoring và stop condition** khi mức rủi ro cho phép.
- Nếu rủi ro high-stakes hoặc guardrail chưa đạt, không dùng “ước lượng dương” để bỏ qua điều kiện an toàn.

Đây là **quy tắc ra quyết định dưới bất định**, không phải công thức bắt buộc phải chờ p<0,05 trong mọi tình huống. Nhưng bất kỳ quy tắc nào cũng phải nhất quán với chính sách, rủi ro và precommitment.

## 14. Bài tập tự thực hành

**Bài 1 — Nói đúng một câu.** Với A640/10.000 và B690/10.000, hãy viết một headline dưới 25 từ có chênh tuyệt đối và caveat. Vì sao “B tăng conversion 7,8% chắc chắn” là sai dù phép tính tỷ lệ tương đối đúng?

**Bài 2 — Tử số và mẫu số.** Định nghĩa booking conversion, randomization unit, window, timezone, as-of và lý do không dùng số booking transactions thay cho converted users. Liệt kê ba kiểm tra dữ liệu phải làm trước khi báo thử nghiệm.

**Bài 3 — Absolute vs relative.** Tính booking conversion A, B, chênh pp và relative uplift. Một quản lý viết “chênh +0,5%”, bạn sẽ sửa thế nào?

**Bài 4 — CI thủ công.** Tính \(\hat\Delta\), standard error và CI95% Wald xấp xỉ từ counts 640/10000 và690/10000. Đổi interval sang pp.

**Bài 5 — Diễn giải frequentist.** Phát biểu ý nghĩa hợp lệ của CI95% và giải thích vì sao câu “95% khả năng tác động thật nằm trong khoảng đã thấy” không phải cách diễn giải frequentist.

**Bài 6 — Kết quả chưa xác nhận.** Vì sao CI [−0,19; +1,19] pp chứa 0 không có nghĩa “B không có tác dụng”? Nêu hai tác động vẫn phù hợp với khoảng trong ví dụ.

**Bài 7 — Guardrail.** Với support users A270, B290 (mỗi arm10000), tính support incidence, effect pp, CI95% xấp xỉ; gate upper CI <+0,30 pp có đạt không?

**Bài 8 — Quy tắc quyết định.** Nếu primary gate yêu cầu lower CI95% >0 và support gate upper CI95% <+0,30 pp, bài hiện có đáp ứng điều kiện nào? Viết kết luận không tự biến kết quả thành “B tệ”.

**Bài 9 — Theo thiết bị.** Tính conversion mobile và desktop hai nhánh; chênh pp. Vì sao không nên chỉ nhìn mobile rate+1 pp để rollout riêng mobile ngay?

**Bài 10 — Interaction.** Chênh hai hiệu ứng theo device bằng bao nhiêu pp, CI95% tương tác xấp xỉ bao nhiêu? Vì sao “mobile significant, desktop insignificant” không chứng minh có interaction?

**Bài 11 — Quy đổi kinh tế trên 10.000 users.** Với incremental margin 0,13 triệu/booking, chuyển điểm ước lượng và CI booking conversion thành số booking users và contribution ước lượng. Nêu điều giả định chưa đo.

**Bài 12 — Rollout 50.000 users.** Với cost triển khai một lần 8 triệu, tính point net value và dải transform từ CI, ngưỡng conversion uplift hòa vốn theo pp. Có được gọi dải là “95% prediction interval lợi nhuận” không?

**Bài 13 — Sample size.** Giải thích vì sao tăng mẫu giúp thu hẹp SE xấp xỉ \(1/\sqrt n\), không sửa measurement bias. Dùng công thức planning của bài cho p≈6,65%, Δ0,5 pp, alpha5%, power80% cho n/arm xấp xỉ bao nhiêu? Có nên nhìn p-value liên tục không?

**Bài 14 — Cách trình bày biểu đồ.** Phác một biểu đồ cho effect booking conversion với point, CI95%, 0 pp và chú giải. Nêu ba cách vẽ dễ gây hiểu sai, gồm ít nhất một lỗi về đơn vị và một lỗi về uncertainty.

**Bài 15 — Các loại bất định.** Phân biệt confidence, credible, prediction, scenario ranges bằng một câu cho mỗi loại. Nếu booking events của arm B bị thiếu do tracking, việc tăng n có khắc phục được không?

**Bài 16 — Memo hỗ trợ quyết định.** Soạn 8–10 câu cho Product, Growth, Finance: con số A/B, +0,5 pp, CI, guardrail, phân khúc, giả định kinh tế, lý do chưa rollout, và đề xuất kiểm chứng tiếp theo có owner/mốc. Không dùng “chắc chắn”, không gọi frequentist CI là xác suất hậu nghiệm.

## 15. Đáp án tự đối chiếu

1. **Bài 1:** Ví dụ: “B có tín hiệu tăng conversion **+0,50 pp**, nhưng CI95% vẫn chứa 0; chưa đủ cơ sở xác nhận lợi ích.” “+7,8%” là **relative** đúng nếu baseline6,4%, nhưng “chắc chắn” sai vì CI **−0,19..+1,19 pp** và validity chưa được kiểm tra ngoài dữ liệu dựng.

2. **Bài 2:** Randomization unit **eligible new user** (1 assignment/user); numerator là **users có ít nhất một booking confirmed trong 7 ngày**, denominator là **eligible assigned users** của arm. Assignment Oct2026 UTC, follow-up7 ngày, as-of 15/12/2026. Không dùng số booking transactions vì một user có thể booking nhiều lần làm thay metric. Kiểm tra user/assignment uniqueness, 7-day maturity, event/log completeness, arm ratio, crossover và cùng metric version.

3. **Bài 3:** A \(640/10000=\boxed{6,40\%}\); B \(690/10000=\boxed{6,90\%}\). Tuyệt đối \(\boxed{+0,50\text{ điểm phần trăm}}\), tương đối \((6,9-6,4)/6,4=\boxed{+7,8125\%}\). Sửa thành “+0,50 **điểm phần trăm** (tương đối +7,81% so với baseline6,4%)”.

4. **Bài 4:** \(\hat\Delta=0,069-0,064=\boxed{0,005}\). \(SE=\sqrt{0,064×0,936/10000+0,069×0,931/10000}\approx\boxed{0,00352339}\). CI \(\hat\Delta±1,96SE≈\boxed{[-0,00190585;\;0,01190585]}\), tức **[−0,1906; +1,1906] pp**.

5. **Bài 5:** Nếu lặp quy trình tạo và phân tích dữ liệu nhiều lần với các giả định phù hợp, xấp xỉ **95% các CI tạo ra sẽ bao phủ hiệu ứng thật cố định**. Khoảng cụ thể sau khi tính là cố định trong cách nhìn frequentist; không được nói có posterior probability95% trong chính khoảng đó. Muốn probability statement cần Bayesian likelihood/prior hoặc mô hình xác suất phù hợp.

6. **Bài 6:** Khoảng chứa 0 nên chưa loại trừ **không có hiệu ứng**, nhưng cũng không loại trừ **giảm nhẹ khoảng −0,1 pp** hoặc **tăng thực tiễn khoảng +1,0 pp** dưới mô hình; dữ liệu không đủ phân định chắc. Không có ý nghĩa thống kê không phải chứng minh effect bằng0 hay equivalence.

7. **Bài 7:** A \(270/10000=\boxed{2,70\%}\), B \(290/10000=\boxed{2,90\%}\), effect **+0,20 pp**. \(SE≈0,0023330\) (tỷ lệ), CI95% \([−0,0025727;\;0,0065727]\) tức **[−0,2573; +0,6573] pp**. Upper +0,6573 > limit +0,30, nên **chưa đạt gate**, mặc dù CI chứa0 và điểm effect+0,2 thấp hơn limit.

8. **Bài 8:** Primary gate cần lower CI>0 nhưng lower **−0,1906 pp**; support gate cần upper<+0,30 nhưng upper **+0,6573 pp**. **Cả hai chưa đạt**. Kết luận: “Ước lượng conversion dương nhưng chưa đủ bằng chứng để mở rộng theo tiêu chí đã chốt; tiếp tục kiểm tra chất lượng measurement/thiết kế và cân nhắc thử nghiệm tiếp.” Không nói “B chắc chắn xấu”.

9. **Bài 9:** Mobile A360/6000=**6,00%**, B420/6000=**7,00%**, effect **+1,00 pp**, CI95% **[+0,118; +1,882] pp**. Desktop A280/4000=**7,00%**, B270/4000=**6,75%**, effect **−0,25 pp**, CI95% **[−1,359; +0,859] pp**. Là exploratory segments; cần interaction test, multiple testing và confirmatory design trước policy theo device.

10. **Bài 10:** Interaction \(1,00-(-0,25)=\boxed{+1,25\text{ pp}}\). Với hai nhóm độc lập, \(SE_{\mathrm{interaction}}\approx0,0072292\), CI95% **[−0,167; +2,667] pp**. **Bao gồm 0**, chưa đủ bằng chứng chênh effect theo device; so “one significant / one non-significant” không phải kiểm định khác biệt giữa hai nhóm.

11. **Bài 11:** Trên10k users, điểm effect0,005 tương ứng **50 booking users thêm**, margin0,13 triệu → **6,50 triệu VND** contribution. Transform CI thành số booking users **[−19,0585; +119,0585]**, contribution **[−2,4776; +15,4776] triệu**. Giả định margin cố định, effect ổn định, chưa tính cancellation/support/refund/đổi traffic hay uncertainty khác; không phải toàn bộ forecast interval lợi nhuận.

12. **Bài 12:** 50k users: point thêm **250 booking users**; contribution **32,5 triệu**, trừ cost8 triệu còn **+24,5 triệu**. Dải từ CI conversion transform theo giả định **[−20,388; +69,388] triệu**. Break-even effect \(8/(50000×0,13)=0,00123077=\boxed{+0,1231\text{ pp}}\). **Không** gọi là prediction interval đầy đủ vì chưa mô hình hóa biến động nhu cầu, margin, chi phí, rollout effect và các rủi ro khác.

13. **Bài 13:** Standard error của chênh tỷ lệ giảm gần theo **\(1/\sqrt n\)** khi assumptions ổn định; n gấp4 cho SE khoảng một nửa. Planning formula cho alpha0,05 hai phía, power0,80, p≈0,0665, Δ=.005 cho **khoảng 39.000 users/arm**. Không kiểm tra p-value ngày nào cũng dừng khi “đẹp”; cần prespecified sample/checkpoints và sequential method nếu có peeking.

14. **Bài 14:** Vẽ trục x **B−A (pp)**, point **+0,5 pp**, horizontal CI **−0,19 đến +1,19 pp**, vertical line **0 pp**; caption “risk difference, unpooled Wald approximate CI95%, n=10k mỗi arm, 7-day outcome”. Tránh (a) dùng trục % nhưng vẽ pp không quy đổi; (b) bỏ CI; (c) cắt trục bar khiến A/B trông cách biệt lớn; (d) gắn nhãn 95% xác suất B thắng; (e) tô màu theo significance mà bỏ sample.

15. **Bài 15:** Frequentist CI: thủ tục bao phủ tham số cố định theo xác suất dài hạn. Bayesian credible interval: dải có xác suất **hậu nghiệm** có điều kiện prior/likelihood. Prediction interval: dải **outcome tương lai** theo mô hình, gồm variation outcome. Scenario range: tập kết quả dưới **các giả định chọn trước**, không có coverage xác suất nếu chưa hiệu chuẩn. Tracking thiếu armB tạo **systematic measurement bias**; tăng n không sửa định nghĩa/event bị thiếu, phải audit và phục hồi/source validation hoặc quality hold.

16. **Bài 16:** Ví dụ memo: “Trong thí nghiệm **10.000 eligible new users mỗi arm** với booking confirmed trong bảy ngày, phiên bản A ghi **640/10.000=6,40%** và B ghi **690/10.000=6,90%**. Chênh ước lượng là **+0,50 pp** (relative +7,81% từ baseline6,4%). CI95% Wald xấp xỉ là **−0,19..+1,19 pp**, chưa loại trừ giảm nhẹ hoặc xác nhận hiệu ứng tăng. Support incidence B so A là **2,90% vs2,70%**, CI95% của chênh **−0,26..+0,66 pp** nên chưa loại trừ vượt guardrail +0,30 pp. Phân tích thiết bị thấy mobile +1,00 pp và desktop −0,25 pp, nhưng interaction CI chứa 0 và là exploratory. Nếu hiệu ứng giữ nguyên trên50.000 users và margin0,13 triệu/booking, mô hình điều kiện cho net +24,5 triệu sau 8 triệu cost, nhưng dải biến đổi CI còn âm và chưa phải forecast lợi nhuận. Theo tiêu chí rollout giả định đã chốt trước, chưa đạt hai gate về conversion và support. Data owner cần kiểm tra assignment log, event completeness, cohort maturity và definition, Growth/Product review sample-size/sequential plan và chất lượng device segmentation. Người ra quyết định sẽ xem lại bằng chứng tại checkpoint đã thống nhất; không suy triển khai toàn bộ từ điểm ước lượng hoặc từ một phân khúc đẹp.”

## 16. Checklist kiểm tra trước khi phát hành câu chuyện dữ liệu

### Kết quả và ý nghĩa

- [ ] Câu đầu trả lời trực tiếp câu hỏi kinh doanh, không chỉ có tên biểu đồ.
- [ ] Có numerator/denominator, nhóm, metric, thời gian và data as-of.
- [ ] Chênh tỷ lệ có **pp** và relative change có **%**, không dùng lẫn.
- [ ] Độ bất định xuất hiện cạnh point estimate, không giấu ở cuối.
- [ ] Interval ghi rõ **CI/PI/credible/scenario**, mức và phương pháp.
- [ ] Không gọi frequentist CI là posterior probability.
- [ ] “Không đủ bằng chứng” không được viết thành “chắc chắn không có effect”.
- [ ] Có giá trị thực tiễn hoặc threshold để giải thích **đáng làm không**.
- [ ] Guardrail xuất hiện cùng primary KPI và nói rõ hướng tốt/xấu.
- [ ] Nếu có segment, có n, CI và interaction check theo analysis plan.
- [ ] Không dùng “một subgroup significant” suy các effect khác nhau.
- [ ] Không biến correlation/decomposition thành causal conclusion.

### Phương pháp và trung thực thống kê

- [ ] Định nghĩa randomization unit, estimand, exposure, outcome window, ITT.
- [ ] Kiểm tra identity uniqueness, assignment version, SRM, crossovers, rollout contamination.
- [ ] Maturity của 7-day outcome đã đủ cho tất cả cohorts theo as-of.
- [ ] Booking/support numerator được dedupe đúng đơn vị user.
- [ ] Dùng SE phù hợp mẫu độc lập hay clustered/repeated users.
- [ ] Không áp Wald CI máy móc khi dữ liệu hiếm/n nhỏ hoặc nhiều weights.
- [ ] Ghi phương pháp kiểm định, multiplicity và test plan đã chốt trước.
- [ ] Nếu có interim peeking, có stopping procedure phù hợp.
- [ ] Không thay primary KPI/threshold sau khi xem data rồi tuyên bố prespecified.
- [ ] Nêu rõ data quality vs sampling uncertainty và khả năng measurement bias.
- [ ] Nếu có posterior, ghi prior/likelihood/sensitivity và kiểm định mô hình.
- [ ] Nếu có forecast, ghi model uncertainty, population shift và backtesting.

### Trình bày và hành động

- [ ] Biểu đồ interval có điểm, cap/limits, vạch 0 và trục đúng đơn vị.
- [ ] Màu không mang tải thông tin duy nhất; label hiển thị định lượng.
- [ ] Tránh truncated-axis làm phóng đại chênh tỷ lệ A/B.
- [ ] Caption nói “interval của cái gì”, n, thời kỳ, mô hình và caveat.
- [ ] Hình export/screenshot vẫn mang đủ data as-of và filter state.
- [ ] Kinh tế có margin, quy mô, chi phí, assumptions và dải downside.
- [ ] Không gọi dải transform từ CI là forecast lợi nhuận toàn diện.
- [ ] Cổng quyết định có tiêu chí và chủ sở hữu trước khi đo.
- [ ] Khuyến nghị có điều kiện, người phụ trách, checkpoint và escalation.
- [ ] Có đánh giá reversibility, canary/rollback và rủi ro không thể chấp nhận.
- [ ] Tài liệu không lộ dữ liệu nhạy cảm hoặc thông tin nhóm rất nhỏ.
- [ ] Có đường dẫn đến source/version để độc giả kiểm toán.

## 17. Ghi nhớ

- **Bất định không làm câu chuyện yếu đi** nếu nó được dùng để xác định điều đã biết, chưa biết và hành động hợp lý.
- Thí nghiệm mô phỏng có **10.000 users/arm**, A **640 bookings=6,4%**, B **690 bookings=6,9%**; chênh **+0,50 pp**, relative **+7,8125%**.
- CI95% Wald xấp xỉ của chênh booking conversion **[−0,1906; +1,1906] pp**, **chứa 0**; không xác nhận lợi ích nhưng không chứng minh hiệu ứng bằng0.
- Support incidence A/B **2,7/2,9%**, chênh **+0,20 pp**, CI95% **[−0,2573; +0,6573] pp**; chưa loại trừ vượt support guardrail +0,30 pp.
- **Frequentist CI** nói về coverage của phương pháp trên nhiều lần lặp dưới giả định, không là “95% xác suất hiệu ứng nằm trong khoảng cụ thể” hay “95% B thắng”.
- Mobile effect **+1,00 pp**, desktop **−0,25 pp**; interaction effect **+1,25 pp**, CI95% **[−0,167; +2,667] pp**, chưa xác nhận heterogeneity.
- Giá trị kinh tế minh họa **0,13 triệu VND thêm mỗi booking** tạo point **+6,5 triệu/10k users**; transformed CI khoảng **[−2,48;+15,48] triệu**, không bao gồm mọi uncertainty của kinh tế.
- 50k-user rollout cùng effect/margin và cost8 triệu cho point **+24,5 triệu**, transformed interval **[−20,39;+69,39] triệu**, chỉ là **scenario có điều kiện**.
- Ngưỡng hòa vốn kinh tế 50k users **+0,1231 pp**, nhưng interval vẫn chứa mức dưới ngưỡng.
- **Tổng effect, khoảng bất định, ngưỡng thực tiễn và guardrail phải được đọc cùng nhau**.
- **Ý nghĩa thống kê ≠ ý nghĩa kinh tế**, và **không có ý nghĩa thống kê ≠ không có tác động**.
- Những rủi ro như **tracking bias, peeking, multiple testing, phân cụm users, population shift** không tự được giải quyết bằng CI95% cơ bản.
- Một câu chuyện có trách nhiệm gồm **điểm ước lượng + độ bất định + tác động thực tiễn + quyết định/next step**, với bằng chứng rõ để kiểm toán.

Tư duy **“khóa câu hỏi và estimand → đo đúng tử số/mẫu số → ước lượng effect → mô tả đúng các loại bất định → đặt interval cạnh kết luận → đối chiếu materiality và guardrail → kiểm tra nhóm con và rủi ro suy luận → diễn giải tiền dưới giả định → chốt quyết định có điều kiện và bước xác minh”** giúp người làm DATA_ANALYTICS truyền đạt bất định mà vẫn giữ rõ ý nghĩa của kết quả: người đọc biết điều gì đã được quan sát, điều gì còn chưa chắc và cần hành động ra sao.


