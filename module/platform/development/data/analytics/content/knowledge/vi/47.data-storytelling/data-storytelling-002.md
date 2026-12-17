# Xây dựng mạch trình bày từ câu hỏi đến bằng chứng và hành động

> **Chương:** Kể chuyện bằng dữ liệu  
> **Dịch vụ:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Một biểu đồ không tự tạo ra quyết định

Hãy hình dung trong một nền tảng kết nối khách và đối tác cho thuê tài sản, ban điều hành nhận thông tin:

> “Tháng 7 có nhiều lượt thuê hoàn tất hơn tháng 6, nhưng tỷ lệ chuyển đổi giảm. Có cần quay lại luồng đặt thuê cũ không?”

Chỉ nói “chuyển đổi giảm một điểm phần trăm” là **đúng về số học nhưng chưa đủ** cho quyết định. Chỉ nói “số lượt thuê hoàn tất tăng 10%” cũng đúng nhưng có thể che chất lượng tăng trưởng. Nếu thêm một đồ thị 10 màu rồi kết luận “luồng mới thất bại” thì đã đi quá xa so với bằng chứng.

**Kể chuyện bằng dữ liệu (data storytelling)** là lựa chọn và sắp xếp bằng chứng để người nghe theo được một chuỗi lập luận:

\[
\boxed{
\text{Câu hỏi quyết định}
\longrightarrow \text{Thước đo và dữ liệu}
\longrightarrow \text{Bằng chứng}
\longrightarrow \text{Diễn giải có giới hạn}
\longrightarrow \text{Hành động}
\longrightarrow \text{Kiểm chứng sau hành động}.
}
\]

Một câu chuyện tốt giúp người ra quyết định phân biệt được **điều đã quan sát**, **điều được suy ra**, **điều còn chưa biết** và **điều nên làm tiếp**. Nó không phải việc kể một câu chuyện hấp dẫn bằng cách bỏ các số liệu bất tiện.

**Toàn bộ dữ liệu, chi phí và tình huống trong bài này đều là số liệu hư cấu để học tập**, không phải dữ liệu thật của Rental App hoặc một doanh nghiệp cụ thể.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Bắt đầu từ **quyết định kinh doanh** thay vì biểu đồ sẵn có.
2. Xác định người nghe, câu hỏi, mốc thời gian, mẫu số, thước đo chính và ngưỡng hành động.
3. Thiết kế một **story spine**: câu hỏi → trả lời ngắn → bằng chứng 1/2/3 → lựa chọn → chủ sở hữu → kiểm chứng.
4. Xây bảng số liệu đủ để người đọc **tái lập** tỷ lệ chuyển đổi, funnel và contribution.
5. Phân biệt **mức tuyệt đối, chênh tương đối, chênh điểm phần trăm** và quy mô mẫu.
6. Nhận diện **hiệu ứng cơ cấu (composition effect)** khiến tổng thể đi ngược từng phân khúc.
7. Phân tách **chỉ số phiên → yêu cầu → hoàn tất** và tránh quy mọi thay đổi cho một bước funnel.
8. Dùng **câu tiêu đề nêu phát hiện** thay cho tiêu đề “Chuyển đổi tháng 7”.
9. Chọn biểu đồ phù hợp, nhấn điểm quan trọng và không che nguồn, mẫu số, độ trễ.
10. Đánh dấu **sự kiện quan sát, giả thuyết, ước lượng, tác động nhân quả và đề xuất** bằng cách diễn đạt đúng mức bằng chứng.
11. Viết memo một trang, kịch bản thuyết trình 60–120 giây và storyboard năm slide.
12. Xử lý câu hỏi phản biện về Simpson's paradox, chi phí, selection bias và phân nhóm.
13. Biến phần “what now?” thành việc có **owner, dữ liệu bổ sung, deadline tương đối, guardrail và điều kiện dừng**.
14. Dùng Python/pandas, base R và PostgreSQL để tạo **một nguồn số liệu chung** cho chuyện kể.
15. Tự kiểm bằng bài tập, đáp án, checklist và memo sau phân tích.

## 3. Câu hỏi gốc phải gắn với người ra quyết định

**Câu hỏi không đủ rõ:** “Tại sao conversion tháng 7 thấp?”

**Câu hỏi đã hướng về quyết định:**

> “Trong hai tháng có cơ cấu Organic/Paid khác nhau, sự giảm tỷ lệ phiên dẫn đến lượt thuê hoàn tất có phản ánh suy giảm trải nghiệm của cả hai kênh hay chủ yếu là thay đổi phân bổ lưu lượng? Trước khi đảo ngược thay đổi sản phẩm, chúng ta cần kiểm chứng điều gì và ưu tiên hành động nào?”

Người nghe có những câu hỏi khác nhau:

| Người nghe | Quyết định họ sở hữu | Câu hỏi họ cần được trả lời |
| --- | --- | --- |
| **Product lead** | Giữ/rollback luồng hoặc điều tra funnel | Sụt giảm có tập trung ở bước nào, kênh nào, có bằng chứng nhân quả không? |
| **Growth lead** | Điều chỉnh phân bổ ngân sách kênh | Thay đổi mix có liên quan thế nào đến conversion, contribution, và lợi ích **biên** của Paid? |
| **Operations** | Cải thiện completion, hỗ trợ đối tác | Có vấn đề ở trạng thái request → completed, độ trễ, supply hoặc hủy không? |
| **Finance** | Kiểm định chất lượng tăng trưởng | Contribution sau chi phí đơn đã thay đổi thế nào, CAC/spend và fixed costs nằm ở đâu? |
| **Data/Analytics** | Chứng cứ và phương pháp kiểm | Thước đo có đồng nhất, dữ liệu mature, attribution không trùng và uncertainty thế nào? |

**Một báo cáo có thể dùng chung dữ liệu nhưng không nên dùng chung câu mở đầu cho mọi người nghe.** Phần tài liệu bên dưới minh họa cách xây một lõi bằng chứng rồi điều chỉnh cách trình bày mà không đổi sự thật.

## 4. Hợp đồng đo lường: dữ liệu nào được phép đi vào câu chuyện?

| Thành phần | Quy định trong ca giả định |
| --- | --- |
| **Kỳ so sánh** | Tháng **6/2026** và **7/2026**, theo `Asia/Ho_Chi_Minh` |
| **Snapshot đánh giá** | **01/09/2026 00:00+07**, sau khi cho phép cửa sổ hoàn tất tối đa 14 ngày và độ trễ nguồn giả định |
| **Grain** | **Phiên đủ điều kiện (eligible session)**, có ID logic duy nhất cho ngày/kỳ |
| **Channel** | Một trong **Organic** hoặc **Paid**, được gắn theo một quy tắc attribution cố định ngay tại phiên |
| **Funnel** | Phiên đủ điều kiện → có xem chi tiết → có tạo yêu cầu hợp lệ → yêu cầu được ghi nhận hoàn tất |
| **Quy tắc đếm** | Mỗi phiên được tính tối đa **một first valid request** và tối đa một lượt hoàn tất được quy thuộc từ request đó; stage counts lồng nhau |
| **Cửa sổ outcome** | Hoàn tất trong **D0–D14 tính từ phiên**, dùng cùng chính sách cho cả hai tháng |
| **KPI chính** | Session-to-completed conversion = số phiên có first request hoàn tất / số phiên đủ điều kiện |
| **KPI giải thích** | Channel share, request/session, completed/request, completion count, contribution |
| **KPI kinh tế** | **Contribution từ lượt thuê hoàn tất** sau chi phí đơn thông thường, **chưa trừ quảng cáo trả phí, fixed expenses và overhead** |
| **Cost giả định** | Mỗi lượt hoàn tất Organic đóng góp **240.000 VND**, Paid **140.000 VND** theo định nghĩa ở trên |
| **Dữ liệu loại trừ** | Test traffic, bot, ineligible, request lỗi theo quy tắc đã chốt **trước khi xem kết quả** |
| **Những gì chưa có** | Chi phí mua traffic, biến động traffic quality, experiments/control group, nguyên nhân thất bại sau request, độ tin cậy thống kê |

**Cẩn trọng:** “lượt thuê hoàn tất” trong bảng là **lượt từ first valid request được quy thuộc cho một phiên đủ điều kiện**, không mặc định bằng **tổng mọi đơn hoàn tất trên toàn nền tảng**. Một phiên có nhiều đơn cần quy tắc khác; muốn báo mọi bookings, phải đổi grain và denominator cùng lúc.

**Đừng so tháng bằng cùng một dữ liệu nhưng thay quy tắc attribution hoặc thời gian mature.** Nếu số tháng 7 chưa đủ 14 ngày quan sát sau phiên, nó sẽ có completed thấp giả.

## 5. Bộ dữ liệu duy nhất: bốn dòng người học có thể tự tính lại

Bảng giả định cho phiên đủ điều kiện, các bước funnel và phần đóng góp sau chi phí đơn:

| Tháng | Kênh | Phiên đủ điều kiện | Phiên xem chi tiết | Phiên tạo yêu cầu hợp lệ | Phiên có first request hoàn tất | Contribution/lượt hoàn tất |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **6/2026** | **Organic** | **6.000** | **4.200** | **1.500** | **900** | **240.000 VND** |
| **6/2026** | **Paid** | **4.000** | **2.400** | **600** | **300** | **140.000 VND** |
| **7/2026** | **Organic** | **4.000** | **3.000** | **1.200** | **680** | **240.000 VND** |
| **7/2026** | **Paid** | **8.000** | **5.600** | **1.600** | **640** | **140.000 VND** |

Các bất biến bắt buộc theo từng dòng:

\[
0\le\text{completed}\le\text{requests}
\le\text{detail sessions}\le\text{eligible sessions}.
\]

Mọi tổng đều là số session có điều kiện tương ứng; bảng này **không cho biết đối tượng là bao nhiêu người duy nhất** hoặc số booking lặp lại ngoài first request.

## 6. Từ bảng nguồn tới các kết quả tổng quan

Cộng hai kênh:

| Metric | Tháng 6 | Tháng 7 | Thay đổi |
| --- | ---: | ---: | --- |
| Phiên đủ điều kiện | **10.000** | **12.000** | **+2.000; +20,00%** |
| Phiên xem chi tiết | **6.600** | **8.600** | **+2.000; +30,30%** |
| Phiên tạo yêu cầu hợp lệ | **2.100** | **2.800** | **+700; +33,33%** |
| Phiên có first request hoàn tất | **1.200** | **1.320** | **+120; +10,00%** |
| **Session-to-completed CVR** | **12,00%** | **11,00%** | **−1,00 điểm phần trăm** |
| Contribution trước ads/fixed | **258,0 triệu** | **252,8 triệu** | **−5,2 triệu; −2,02%** |

Tỷ lệ chính:

\[
\mathrm{CVR}_{6}=\frac{1.200}{10.000}=\boxed{12,00\%},
\]

\[
\mathrm{CVR}_{7}=\frac{1.320}{12.000}=\boxed{11,00\%}.
\]

\[
\boxed{\Delta\mathrm{CVR}=-1,00\ \text{điểm phần trăm (pp)}}.
\]

So theo tỷ lệ tương đối:

\[
\frac{11\%-12\%}{12\%}
=\boxed{-8,33\%\ \text{tương đối}}.
\]

**“Giảm 1pp” khác “giảm 1%”.** Nếu slide viết “conversion giảm 1%” người nghe không biết đó là pp hay relative percent; cần ghi chính xác.

**Thông điệp sơ khởi:** khối lượng hoàn tất tăng **10%**, nhưng tỷ lệ hoàn tất trên phiên giảm **1pp** và contribution trên nhóm đơn được đếm giảm **2,02%**. Ba sự thật này **đều cần có mặt** trước khi khuyến nghị.

## 7. Funnel chỉ ra một điểm nghẽn, nhưng chưa chỉ ra nguyên nhân

| Bước funnel | Tháng 6 | Tháng 7 | Chênh lệch |
| --- | ---: | ---: | ---: |
| Xem chi tiết / phiên đủ điều kiện | \(6.600/10.000=\)**66,00%** | \(8.600/12.000=\)**71,67%** | **+5,67pp** |
| Tạo yêu cầu / phiên xem chi tiết | \(2.100/6.600=\)**31,82%** | \(2.800/8.600=\)**32,56%** | **+0,74pp** |
| Tạo yêu cầu / phiên đủ điều kiện | \(2.100/10.000=\)**21,00%** | \(2.800/12.000=\)**23,33%** | **+2,33pp** |
| **Hoàn tất / yêu cầu hợp lệ** | \(1.200/2.100=\)**57,14%** | \(1.320/2.800=\)**47,14%** | **−10,00pp** |
| Hoàn tất / phiên đủ điều kiện | **12,00%** | **11,00%** | **−1,00pp** |

**Điểm cần điều tra:** trong bảng nguồn, các bước đầu funnel đang tăng theo tỷ lệ, nhưng **request-to-completed giảm đúng khoảng 10pp**. Điều này khiến một câu chuyện chỉ đổ lỗi cho “nút đặt thuê” trở nên thiếu căn cứ.

Tuy nhiên **request-to-completed thấp không tự chứng minh lỗi vận hành hoặc lỗi UX**. Nó cũng có thể chịu tác động của nhóm khách mới, thời gian hoàn tất, supply, xác suất hủy, điều kiện thanh toán hoặc phân loại request.

**Câu nên dùng:** “Tỷ lệ hoàn tất sau request là tín hiệu ưu tiên kiểm tra.”  
**Câu không được kết luận chỉ từ bảng:** “Đối tác đã làm hỏng trải nghiệm và khiến conversion giảm.”

## 8. Tách kênh: tổng thể giảm nhưng trong từng kênh lại tăng

| Kênh | CVR tháng 6 | CVR tháng 7 | Chênh lệch |
| --- | ---: | ---: | ---: |
| **Organic** | \(900/6.000=\)**15,00%** | \(680/4.000=\)**17,00%** | **+2,00pp** |
| **Paid** | \(300/4.000=\)**7,50%** | \(640/8.000=\)**8,00%** | **+0,50pp** |
| **Tổng** | **12,00%** | **11,00%** | **−1,00pp** |

Cơ cấu phiên:

| Kênh | Tỷ trọng tháng 6 | Tỷ trọng tháng 7 |
| --- | ---: | ---: |
| **Organic** | \(6.000/10.000=\)**60,00%** | \(4.000/12.000=\)**33,33%** |
| **Paid** | **40,00%** | **66,67%** |

Số phiên Organic giảm **6.000 → 4.000**, số phiên Paid tăng **4.000 → 8.000**. Paid có CVR thấp hơn Organic ở **cả hai tháng**, nhưng chiếm tỷ trọng lớn hơn nhiều trong tháng 7.

Đây là một dạng của **Simpson's paradox/effect of composition**: xu hướng CVR khi gom lại có thể **ngược dấu** với xu hướng trong từng phân khúc.

**Đừng viết “Paid traffic gây ra sự cố”**. Một mix shift có thể **giải thích về số học** việc CVR tổng đi xuống mà vẫn không xác lập **tác động nhân quả của thay đổi ngân sách**.

## 9. Chuẩn hóa cơ cấu: “nếu tháng 7 giữ mix tháng 6”

Giữ **tỷ trọng phiên tháng 6** nhưng dùng **CVR theo kênh tháng 7**:

\[
\begin{aligned}
\mathrm{CVR}_{7|\mathrm{mix\,6}}
&=0,60(0,17)+0,40(0,08)\\
&=\boxed{13,40\%}.
\end{aligned}
\]

Ta có ba mốc:

| Mốc | CVR |
| --- | ---: |
| Tháng 6 thực tế | **12,00%** |
| **Tháng 7 chuẩn hóa theo tỷ trọng tháng 6** | **13,40%** |
| Tháng 7 thực tế | **11,00%** |

Theo đường phân rã **giữ mix tháng 6 trước rồi mới thay mix**:

\[
\boxed{
12,00\%\to13,40\%\to11,00\%.
}
\]

- **Thay đổi CVR trong kênh** tại mix tháng 6: **+1,40pp**.
- **Chuyển cơ cấu** tại rates tháng 7: **−2,40pp**.
- Tổng **−1,00pp** đúng với quan sát.

**Đây là phân rã số học phụ thuộc thứ tự thay thế**, không phải “nếu Growth thật sự chuyển traffic trở lại thì CVR chắc chắn sẽ 13,4%”. Quy mô Organic có thể không dễ tăng lại; channel quality, saturation, chi phí và giá booking có thể thay đổi cùng mix.

## 10. Cách phân rã đối xứng để tránh tranh luận về thứ tự thay thế

Nếu muốn tách biến động hai kỳ mà không ưu ái một trình tự, có thể dùng phân rã **Kitagawa/Shapley đối xứng** cho tổng tỷ lệ:

\[
R_t=\sum_{c}w_{t,c}r_{t,c}.
\]

Với \(w\) là **tỷ trọng phiên kênh** và \(r\) là **CVR theo kênh**:

\[
\Delta R_{\mathrm{mix}}
=\sum_c (w_{7,c}-w_{6,c})
\frac{r_{6,c}+r_{7,c}}{2},
\]

\[
\Delta R_{\mathrm{within}}
=\sum_c (r_{7,c}-r_{6,c})
\frac{w_{6,c}+w_{7,c}}{2}.
\]

Thay số (không làm tròn tỷ trọng Paid/Organic quá sớm):

\[
\boxed{
\Delta R_{\mathrm{mix}}=-2,20pp,\quad
\Delta R_{\mathrm{within}}=+1,20pp.
}
\]

\[
\boxed{-2,20pp+1,20pp=-1,00pp}.
\]

**Tại sao khác −2,40pp/+1,40pp của mục 9?** Vì hai phương pháp phân bổ phần tương tác khác nhau. Cả hai đều cộng đúng **−1pp**, miễn là nói rõ phương pháp và không tùy chọn cách khiến yếu tố mình quan tâm có số lớn hơn.

Bài học kể chuyện: **kỹ thuật phân rã phải phục vụ giải thích trung thực**, không phải tạo con số chính xác đến hai chữ số mà không nêu phương pháp.

## 11. Một câu chuyện có bằng chứng cần phân biệt ba lớp thông tin

| Lớp | Ví dụ câu nói | Mức cho phép |
| --- | --- | --- |
| **Quan sát trực tiếp** | “Phiên Paid tăng từ 4.000 lên 8.000; tổng CVR giảm 12% → 11%.” | Có thể nói **đã xảy ra trong dữ liệu giả định** |
| **Phân tích/ước lượng từ số liệu** | “Giữ mix tháng 6, CVR tháng 7 chuẩn hóa đạt 13,4%.” | Có thể nói **ước lượng mô tả có điều kiện trên cách giữ mix** |
| **Giả thuyết cần kiểm chứng** | “Paid có thể mang khách ít sẵn sàng hơn; supply/checkout có thể khiến request không hoàn tất.” | Cần kiểm chứng, **không gọi là nguyên nhân đã được chứng minh** |
| **Khuyến nghị có điều kiện** | “Đừng rollback chỉ vì CVR tổng; trước hết kiểm status requests theo kênh và đối soát contribution/CAC.” | Là **đề xuất hành động**, không phải dữ kiện lịch sử |
| **Tác động nhân quả** | “Thay đổi checkout làm CVR giảm Xpp.” | **Không thể kết luận** từ hai tháng quan sát; cần thiết kế phù hợp |

Nếu không kiểm soát cách nói, một câu chuyện có thể biến **“đi cùng thay đổi”** thành **“gây ra thay đổi”**, đặc biệt khi có chiến dịch marketing, mùa vụ, thay đổi giá và giới hạn cung.
## 12. Từ phân tích sang mạch chuyện: **câu hỏi – phát hiện – vì sao – hành động**

Một mạch trình bày có thể viết gọn thành **một câu hỏi và bốn câu trả lời liên kết**:

1. **Câu hỏi:** “Conversion tổng giảm: có nên rollback luồng đặt thuê?”
2. **Phát hiện chính:** “Conversion tổng giảm 1pp dù Organic và Paid đều tăng theo kênh; số hoàn tất tăng 10%, contribution vẫn giảm 5,2m.”
3. **Bằng chứng giải thích:** “Paid tăng tỷ trọng phiên từ 40% lên 66,67%, trong khi CVR Paid thấp hơn Organic; chuẩn hóa theo mix cũ cho 13,4%.”
4. **Dấu hiệu cần kiểm tiếp:** “Request-to-completed giảm từ 57,14% xuống 47,14%, và chi phí quảng cáo chưa nằm trong contribution.”
5. **Hành động có điều kiện:** “Không rollback chỉ dựa vào tỷ lệ tổng. Đối soát dữ liệu funnel, phân tích nguyên nhân request không hoàn tất và đánh giá hiệu quả **biên** của channel; nếu có bằng chứng sản phẩm gây hại trong test phù hợp, xem xét tạm dừng/rollback theo guardrails.”

**Lưu ý diễn đạt:** “Tỷ trọng Paid thay đổi có thể giải thích **về số học** xu hướng tổng” khác với “Paid gây hại”. Hành động phải theo **thứ tự giá trị thông tin**, không chạy thẳng từ một KPI sang quyết định không dễ đảo ngược.

## 13. Viết headline kiểu “so what?” thay vì chỉ đặt tên chart

| Headline yếu | Headline mạnh và kiểm được | Đòi hỏi slide nào chứng minh? |
| --- | --- | --- |
| “Hiệu quả tháng 7” | **“Số hoàn tất tăng 10%, nhưng tỷ lệ trên phiên giảm 1pp.”** | Bảng KPI June/July có mẫu số |
| “Nguồn traffic” | **“Paid tăng từ 40% lên 66,67% phiên trong khi có CVR thấp hơn Organic.”** | 100% stacked mix và CVR từng kênh |
| “Kết quả chuyển đổi” | **“Trong từng kênh, CVR trên phiên tăng dù CVR tổng giảm.”** | Dumbbell/slope chart hai kênh |
| “Funnel” | **“Tạo request dễ hơn, nhưng request → completed giảm 10pp.”** | Funnel step rates cùng định nghĩa |
| “Chất lượng kinh tế” | **“Contribution trước quảng cáo giảm 5,2m dù số hoàn tất tăng.”** | Waterfall bridge theo kênh |
| “Kiến nghị” | **“Chưa rollback chỉ vì CVR tổng; ưu tiên xác minh post-request và unit economics.”** | Decision table/ownership |

Một headline tốt phải:

- Có **chủ ngữ/metric, kỳ, độ lớn và đơn vị** nếu cần.
- Được bằng chứng **ngay trên slide đó** hỗ trợ.
- Không nhảy từ tương quan sang **khẳng định nhân quả**.
- Không thay từ “ước lượng” thành “sự thật” khi con số được chuẩn hóa/counterfactual mô tả.
- Được đọc nhanh mà người xem không cần tra một bảng ở slide khác.

Một headline không nên chứa ba dấu ngoặc hoặc sáu câu phụ. Những chi tiết phương pháp nên đặt **chú thích ngay dưới biểu đồ** và trong appendix kỹ thuật.

## 14. Chọn một câu trả lời điều hành **trước** khi chọn thứ tự slide

Câu trả lời điều hành minh họa:

> “**Chưa có đủ bằng chứng để kết luận luồng đặt thuê làm giảm conversion.** Tháng 7, số lượt hoàn tất được quy thuộc tăng **10%** nhưng CVR theo phiên giảm **12% → 11%**. Cả Organic (**15% → 17%**) và Paid (**7,5% → 8%**) đều cải thiện CVR riêng; tỷ trọng Paid tăng **40% → 66,67%**, giúp giải thích nghịch lý tổng thể. Song **request → completed giảm 10pp** và contribution trước quảng cáo giảm **5,2 triệu VND**. Trước khi quyết định rollback hoặc chuyển ngân sách, chúng ta cần kiểm trạng thái hoàn tất, chất lượng tracking và hiệu quả kinh tế theo kênh; nếu thử nghiệm sản phẩm cho thấy hại rõ, mới kích hoạt quy tắc rollback đã thống nhất.”

Đây là **mẫu kết luận có điều kiện**. Các số trên là giả định giáo dục; nếu áp vào doanh nghiệp thật phải thay dữ kiện theo cùng định nghĩa.

### Câu này đủ nhưng không thừa gì?

- Trả lời thẳng quyết định: **chưa rollback chỉ từ tổng CVR**.
- Nêu **cặp KPI mâu thuẫn trên bề mặt**: count tăng, rate giảm.
- Cung cấp **một cơ chế phân tích**: mix shift.
- Giữ **một cảnh báo thực**: post-request quality và contribution.
- Có **hành động kế tiếp** và điều kiện nâng cấp thành quyết định.
- Không tuyên bố “đã chứng minh thay đổi sản phẩm vô hại”.

## 15. Mạch năm slide: từ nghi vấn đến quyết định

| Slide | Câu hỏi được trả lời | Message title | Bằng chứng cốt lõi |
| --- | --- | --- | --- |
| **1. Vấn đề** | “Ta thấy điều gì?” | “Lượt hoàn tất +10%, CVR theo phiên −1pp.” | Sessions 10k→12k; completed 1.200→1.320; CVR 12→11 |
| **2. Cơ cấu** | “Cùng một bức tranh ở mọi nhóm?” | “Organic và Paid đều tốt lên; mix Paid lớn hơn kéo tỷ lệ tổng xuống.” | CVR theo kênh, share 60/40→33,33/66,67; standardized 13,4% |
| **3. Funnel** | “Có tín hiệu vận hành nào cần kiểm?” | “Request rate tăng, nhưng completion sau request giảm 10pp.” | Requests 2.100→2.800; requests-to-completed 57,14→47,14 |
| **4. Kinh tế** | “Tăng lượt hoàn tất đã tạo giá trị hơn chưa?” | “Contribution trước quảng cáo giảm 5,2m.” | Organic −52,8m; Paid +47,6m; total 258→252,8m |
| **5. Quyết định** | “Ai làm gì tiếp?” | “Giữ quyết định tạm thời, kiểm nguồn, thử giả thuyết, đặt guardrails.” | Owner, kiểm chứng, tiêu chí đẩy hành động, mốc kiểm lại |

Không đưa ba biểu đồ trùng dữ liệu trong slide 1. Nếu buộc phải rút xuống ba slide, có thể ghép:

1. **Kết luận và quy mô**.
2. **Mix shift + funnel + contribution** theo ba bằng chứng ngắn.
3. **Quyết định có điều kiện, owner, khi nào kiểm lại**.

**Slide 5 không phải phần “cảm ơn”**; nó là nơi đưa ra đề xuất, chi phí/rủi ro, điều kiện và người chịu trách nhiệm.

## 16. Sơ đồ mạch lập luận: evidence phải có đường đi tới action

~~~mermaid
flowchart TD
  Q["Câu hỏi: CVR tổng giảm, có nên rollback?"]
  O["Quan sát: 12% xuống 11%, hoàn tất +10%"]
  S["Phân nhóm: Organic/Paid CVR đều tăng"]
  M["Cơ cấu: Paid 40% lên 66,67%"]
  F["Funnel: request-to-completed giảm 10pp"]
  E["Kinh tế: contribution giảm 5,2m trước ads"]
  I["Diễn giải: mix giải thích tỷ lệ; chưa biết nhân quả"]
  A["Hành động: QA tracking, điều tra post-request, kiểm CAC"]
  G{"Có bằng chứng hại và chạm guardrail?"}
  Y["Theo quy tắc đã chốt: pause/rollback"]
  N["Tiếp tục pilot/monitor và đo lại"]

  Q --> O
  O --> S
  S --> M
  M --> I
  O --> F
  O --> E
  F --> I
  E --> I
  I --> A
  A --> G
  G -->|Có| Y
  G -->|Chưa có| N
~~~

Đây là **luồng lập luận**, không phải DAG dùng để nhận dạng tác động nhân quả. Mũi tên biểu diễn **trật tự trình bày và quyết định điều tra**, không nói “Paid gây ra conversion giảm” hay “funnel gây ra profit giảm”.

## 17. Đặt mỗi biểu đồ đúng một nhiệm vụ

| Câu hỏi | Biểu đồ khuyến nghị | Những gì cần có | Những gì không nên làm |
| --- | --- | --- | --- |
| Số phiên và completions thay đổi? | **Hai biểu đồ nhỏ hoặc bảng KPI** | Số tuyệt đối, kỳ, nhãn +20%/+10% | Hai thang đo khác đơn vị trên cùng trục không giải thích |
| CVR theo kênh đổi ra sao? | **Slope/dumbbell** | Organic 15→17, Paid 7,5→8, tổng 12→11 với kiểu nét khác | Chỉ show tổng và che segment |
| Cơ cấu channel thay đổi? | **100% stacked bar** | Organic 60→33,33; Paid 40→66,67 | Dùng phần trăm mà không ghi số phiên mỗi kỳ |
| Funnel bị nghẽn ở đâu? | **Small multiples hoặc bảng stage rates** | Rõ mẫu số từng stage; −10pp request→completed | Dùng funnel shape làm các bước khác kỳ có cùng bề rộng/trục sai |
| Contribution biến động thế nào? | **Waterfall bridge** | 258−52,8+47,6=252,8m | Gọi contribution sau variable cost là profit sau ads |
| Hai giả thuyết đang chờ test? | **Evidence/uncertainty table** | “biết/chưa biết/cách kiểm” | Biến giả thuyết thành đường trend đã chứng minh |

**Chọn biểu đồ theo nhiệm vụ nhận thức**, không phải vì nó trông hấp dẫn. Một chart có quá nhiều encoding khiến người xem tìm điểm chính lâu hơn.

## 18. Nguyên tắc biểu đồ đúng tỷ lệ: tránh điều chỉnh thị giác để thắng tranh luận

Những lỗi có thể thay đổi kết luận của người xem:

1. **Trục y bị cắt mà không ghi rõ**: cột conversion 11% và 12% nếu bắt đầu từ 10,9% sẽ làm chênh lệch 1pp trông khổng lồ.
2. **Dùng diện tích/bubble sai tỷ lệ**: số phiên 10k→12k phải thể hiện theo giá trị, không phóng đường kính 20% thành diện tích lớn hơn nhiều.
3. **Trộn % và pp**: một mũi tên “−1%” vừa thiếu nghĩa vừa dễ khiến hiểu sai.
4. **Chỉ hiển thị tháng 7**: không có tháng 6, người xem không biết mốc so sánh.
5. **Làm tròn quá sớm**: 33,33%+66,67%=100,00% do hiển thị; trong tính weighted rates giữ số chính xác \(4/12\) và \(8/12\).
6. **Dùng màu để ám thị kết luận trước dữ liệu**: màu đỏ cho Paid có thể khiến người xem suy kênh “sai” dù paid bookings tăng và chưa có CAC.
7. **Không hiển thị contribution coverage**: ghi “profit giảm” khi thực tế mới là contribution trước quảng cáo/fixed costs.

Với **bar chart so giá trị tuyệt đối**, bắt đầu trục ở 0 theo mặc định. Với **slope/line chart của tỷ lệ**, có thể dùng thang phù hợp để nhìn thay đổi nhỏ, nhưng phải ghi **trục rõ, vùng hiển thị và số ở hai đầu**; không giả tạo chênh lệch.

## 19. Chú thích biểu đồ phải trả lời bốn câu hỏi tối thiểu

Mẫu dưới một chart conversion:

> **Nguồn:** Bảng giả định 4 dòng, dữ liệu được quy thuộc theo phiên.  
> **Kỳ:** 01–30/06 và 01–31/07/2026 theo Asia/Ho_Chi_Minh.  
> **Định nghĩa:** completed từ first valid request trong tối đa D0–D14 / eligible sessions; lọc test/ineligible giống nhau.  
> **Data-as-of:** 01/09/2026 00:00+07; contribution chưa trừ paid spend/fixed costs.

Một source note tốt không chỉ để đáp ứng kiểm toán. Nó giúp người nghe biết liệu “CVR 11%” có đang được so với **cùng loại phiên**, cùng delay và cùng attribution như “12%” hay không.

**Đừng dồn tất cả chú thích vào appendix nếu một thiếu sót có thể đảo nghĩa slide.** Ví dụ “contribution before advertising spend” nên xuất hiện ngay dưới chart kinh tế.

## 20. Contribution bridge: vì sao booking count tăng mà giá trị giảm?

Contribution giả định theo kênh:

\[
\begin{aligned}
C_{6,\mathrm{Organic}}&=900(240.000)=216,0m,\\
C_{6,\mathrm{Paid}}&=300(140.000)=42,0m,\\
C_{6,\mathrm{Total}}&=\boxed{258,0m\ \mathrm{VND}}.
\end{aligned}
\]

Tháng 7:

\[
\begin{aligned}
C_{7,\mathrm{Organic}}&=680(240.000)=163,2m,\\
C_{7,\mathrm{Paid}}&=640(140.000)=89,6m,\\
C_{7,\mathrm{Total}}&=\boxed{252,8m\ \mathrm{VND}}.
\end{aligned}
\]

Waterfall theo kênh:

\[
\boxed{258,0-52,8+47,6=252,8\ \mathrm{triệu\ VND}}.
\]

| Phần đóng góp thay đổi | Chênh tháng 7 − tháng 6 |
| --- | ---: |
| Organic: 680 thay cho 900 completed | **−52,8m VND** |
| Paid: 640 thay cho 300 completed | **+47,6m VND** |
| **Tổng** | **−5,2m VND** |

**Đây là bridge kế toán mô tả** dựa trên giả định contribution per completed theo kênh không đổi. Nó không ước lượng được **tác động biên của việc thêm Paid sessions** vì ta không biết counterfactual Organic/Paid, spend, saturation, tác động điều phối và chi phí quảng cáo.

### Chất lượng kinh tế theo mẫu số phiên

\[
\begin{aligned}
C_6/\mathrm{sessions}_6
&=258m/10.000=\boxed{25.800\ \mathrm{VND/phiên}},\\
C_7/\mathrm{sessions}_7
&=252,8m/12.000
\approx\boxed{21.066,67\ \mathrm{VND/phiên}}.
\end{aligned}
\]

Số này thay đổi **−18,35%** (giảm khoảng 18,35%). Nhưng vì đây là contribution **trước paid spend**, không được gọi là LTV/CAC hoặc ROI acquisition. Chỉ nên trình bày như một metric **chất lượng đóng góp theo phiên đủ điều kiện** ở đúng phạm vi.

## 21. “Đừng cắt Paid ngay”: trung bình và hiệu quả biên khác nhau

Bảng có:

- Paid CVR thấp hơn Organic (**8% so với 17%** tháng 7).
- Paid được quy thuộc nhiều completions hơn tháng trước (**300 → 640**).
- Paid contribution của các completions trong tập tăng **42,0 → 89,6m**.

Từ đó **không thể** suy “tăng Paid là lãng phí” hoặc “nên tiếp tục tăng Paid không giới hạn”:

1. Có thể nhiều phiên Paid thực sự **tăng thêm** thay vì thay thế Organic — cần counterfactual.
2. **Chi phí quảng cáo** chưa được tính; một kênh contribution dương trước spend vẫn có thể lỗ sau spend.
3. Average CVR/average contribution không dự báo **marginal ROI** khi tăng thêm ngân sách ở một mức khác.
4. Paid có thể mang nhiều người mới với vòng đời dài hơn hoặc khách giá thấp hơn; ca chưa cung cấp retention/LTV đáng tin.
5. Channel attribution session-level không chứng minh **đòn bẩy chi tiêu Paid gây ra các completed orders** nếu có overlap các touchpoints.

**Hành động có căn cứ:** yêu cầu Growth/Finance cung cấp spend và marginal incrementality, đối soát tracking và segment; chỉ đổi ngân sách khi có đủ evidence về lợi ích biên và guardrails, không dựa duy nhất vào aggregate CVR.

## 22. Thêm một lớp ngữ cảnh: tháng có số ngày khác nhau

Tháng 6 có **30 ngày**, tháng 7 có **31 ngày**. Các tổng tháng không cùng số ngày lịch. Có thể chuẩn hóa per-day để tránh khẳng định mức tăng giống nhau về năng lực hoạt động:

| Chỉ số/ngày lịch | Tháng 6 | Tháng 7 |
| --- | ---: | ---: |
| Phiên đủ điều kiện/ngày | \(10.000/30=\)**333,33** | \(12.000/31\approx\)**387,10** |
| Hoàn tất được quy thuộc/ngày | \(1.200/30=\)**40,00** | \(1.320/31\approx\)**42,58** |
| Contribution trước paid spend/ngày | \(258m/30=\)**8,60m** | \(252,8m/31\approx\)**8,15m** |

Điều này **không thay đổi** định nghĩa CVR theo phiên, nhưng giúp kiểm xem tổng tăng một phần vì kỳ dài hơn hay không.

Cần thêm **day-of-week mix, ngày lễ, campaign calendar và thời gian downtime** trước khi tuyên bố năng lực hoạt động tăng đều. Số theo ngày trung bình cũng có thể che chênh lệch cuối tuần — không được suy từ bốn dòng tổng rằng mọi ngày đều cải thiện.

## 23. Vấn đề thứ hai ẩn sau nghịch lý cơ cấu: request-to-completion

Theo từng kênh:

| Kênh | Request → completed tháng 6 | Tháng 7 | Chênh |
| --- | ---: | ---: | ---: |
| Organic | \(900/1.500=\)**60,00%** | \(680/1.200=\)**56,67%** | **−3,33pp** |
| Paid | \(300/600=\)**50,00%** | \(640/1.600=\)**40,00%** | **−10,00pp** |
| Tổng | **57,14%** | **47,14%** | **−10,00pp** |

Đây là tín hiệu **cùng hướng giảm ở từng kênh** cho bước request→completed, khác với chỉ số end-to-end session conversion ở mục 8.

**Một câu chuyện trung thực phải giữ cả hai điều:**

- End-to-end conversion theo kênh **tăng**, còn tổng giảm do cơ cấu.
- Tỷ lệ hoàn tất **sau request** theo kênh lại **giảm**, có thể là điểm nghẽn cần kiểm.

Không được dùng Simpson's paradox để “minh oan hoàn toàn” cho sản phẩm: sự cải thiện ở một KPI **không loại bỏ** rủi ro ở một KPI khác.

### Hypothesis tree cho bước post-request

- **Đo lường:** status mapping sai, event đến muộn, retry tạo duplicate, session attribution lỗi?
- **Nhu cầu:** nhóm Paid gửi request ít đủ điều kiện hơn, nhiều booking speculative hơn?
- **Cung:** inventory hết, đối tác không phản hồi, xác nhận chậm, lịch nhận–trả xung đột?
- **Thanh toán:** payment failure, yêu cầu cọc, hoàn tiền/chính sách?
- **Trải nghiệm:** checkout copy, thông báo, yêu cầu xác nhận, app lỗi?
- **Thời gian:** cửa sổ hoàn tất 14 ngày đủ chưa, cohort có mature giống nhau?

Các nhánh là **giả thuyết để kiểm**, không phải lời buộc tội đối với đối tác hoặc kết luận nguyên nhân.

## 24. Evidence ladder: mỗi bước cần cấp chứng cứ tương ứng

| Cấp | Dữ liệu hoặc phân tích | Có thể kết luận | Không được nhảy tới |
| --- | --- | --- | --- |
| **E0: Data QA** | Keys, schema, dedup, stage ordering, as-of | KPI được tính đúng theo định nghĩa | KPI mô tả phản ánh causal effects |
| **E1: Descriptive** | Tổng/tháng, segment, funnel, contribution | Điều gì thay đổi, ở đâu | “Vì sản phẩm/ads nên đổi” |
| **E2: Standardized/decomposed** | Mix shift, within-channel change | Phân rã **mô tả toán học** | Chính sách mix thực sẽ tạo cùng counterfactual |
| **E3: Diagnostic** | Status reason, payment logs, partner response times | Xác định tác nhân khả nghi/chặng lỗi | Đã cô lập tác động nếu còn confounding |
| **E4: Causal** | Randomized experiment hoặc thiết kế nhận dạng phù hợp | Ước lượng tác động can thiệp với giả định/CI/guardrails | Khẳng định vĩnh viễn mọi phân khúc |
| **E5: Decision + follow-through** | Pilot, owner, stop rules, monitoring sau rollout | Hành động dựa trên tổng bằng chứng và chi phí/rủi ro | Coi action success là một chart đẹp |

Câu chuyện **có thể dừng ở E2 và đề xuất đi lên E3/E4**. Không phải mọi buổi họp đều cần chứng minh toàn bộ nhân quả; điều quan trọng là **nêu rõ chính xác bước còn thiếu trước khi ra quyết định nặng**.
## 25. Bốn vòng lặp chuyển từ phân tích sang nội dung trình bày

Trong thực tế, data storytelling không bắt đầu từ việc chọn màu. Một workflow hiệu quả:

**Vòng 1 — Define:**

- Ai quyết định việc gì, vào thời điểm nào?
- KPI chính là gì, mẫu số nào, kỳ nào?
- Nếu phát hiện A, B hoặc C, quyết định sẽ khác ra sao?
- Có constraint/an toàn/ngân sách nào khiến một lựa chọn không thể chấp nhận?

**Vòng 2 — Explore và falsify:**

- Tổng, phân nhóm, funnel, contribution, độ trễ.
- Tìm dữ liệu **phủ định** giả thuyết đầu tiên (“mọi channel đều xuống”).
- Kiểm do thay đổi định nghĩa, thiếu kỳ mature hay cấu trúc population không.
- Tách facts khỏi hypotheses; kiểm khả năng xảy ra Simpson's paradox.

**Vòng 3 — Compose:**

- Viết **headline một câu** và một **recommendation statement có điều kiện**.
- Chọn tối đa 3–4 mảnh bằng chứng chính, sắp theo logic.
- Chọn chart theo nhiệm vụ; giữ bảng đầy đủ và định nghĩa trong appendix.
- Rà lời nói có dùng “gây ra”, “chứng minh” hay “chắc chắn” vượt bằng chứng không.

**Vòng 4 — Act và learn:**

- Giao owner và mốc kiểm chứng cho từng khoảng trống.
- Đặt guardrails, decision gate và đường rollback.
- Theo dõi actual data sau can thiệp, không dừng ở slide “Next steps”.
- Ghi lại outcome thực, quyết định đã đưa ra và những điều đã học.

**Điểm cốt lõi:** một câu chuyện chỉ thành công nếu người nghe biết **điều gì cần tin, điều gì chưa biết và cần làm gì tiếp**.

## 26. Không chọn bằng chứng để phục vụ kết luận đã quyết sẵn

Giả sử nhóm Product rất muốn giữ một thay đổi UI, có thể chọn **Organic +2pp** và **Paid +0,5pp** để khẳng định “sản phẩm cải thiện mọi thứ”. Nhóm khác muốn rollback có thể chỉ chọn **CVR tổng −1pp** hoặc **request-to-completed −10pp** để chứng minh “sản phẩm tệ đi”.

Cả hai cách có thể sử dụng số **đúng** nhưng kể chuyện **thiếu các bằng chứng đối trọng**.

Một quy tắc đạo đức nghề phân tích:

1. **Ghi câu hỏi trước khi biết kết quả**, nếu có thể.
2. Duy trì cùng kỳ và đối tượng cho các KPI so sánh.
3. Đưa **số trái với giả thuyết ưa thích** vào tóm tắt khi nó có khả năng thay đổi quyết định.
4. Phân biệt khác biệt **có ý nghĩa kinh doanh** với khác biệt **có thể chỉ là nhiễu**.
5. Trình bày **nguồn dữ liệu và quy tắc loại trừ**, không điều chỉnh hậu nghiệm để hợp chuyện.
6. Không gắn nhãn xấu cho kênh/đối tác/nhóm khách chỉ từ số tổng thiếu đối chứng.
7. Nêu **những số chưa có** quan trọng nhất, đặc biệt CAC, reason code, partner supply và thử nghiệm.

**Một story có tính thuyết phục cao nhưng không trung thực là rủi ro**, nhất là khi ảnh hưởng ngân sách, trải nghiệm khách hoặc thu nhập đối tác.

## 27. Mẫu storyboard từng slide để người khác tự kiểm

Mỗi slide nên có một hợp đồng đơn giản:

| Trường | Cần ghi | Ví dụ cho slide 2 |
| --- | --- | --- |
| **Question** | Người xem muốn biết gì? | “Thành phần traffic có thay đổi không?” |
| **Message headline** | Kết luận một câu, không vượt bằng chứng | “Paid chiếm tỷ trọng lớn hơn, cả hai kênh đều tăng CVR.” |
| **Evidence object** | Chart/bảng chính xác nào? | Hai bars 100% stacked share + slope chart CVR |
| **Source/as-of** | Dữ liệu từ đâu và mature chưa? | Bảng hư cấu 4 dòng, as-of 01/09/2026 |
| **Metric contract** | Mẫu số và thuật ngữ | CVR = completed first request / eligible sessions |
| **Limitation** | Điều gì không suy ra được? | Chuẩn hóa mix không phải causal lift |
| **Transition** | Slide sau cần trả lời gì? | “Có bước funnel nào vẫn xấu đi?” |
| **Action hook** | Bằng chứng liên quan quyết định nào? | Chưa rollback chỉ theo aggregate CVR |

Khi cả năm slide có **transition** rõ, bài trình bày vận động theo một **lập luận**, không phải tập hợp dashboard chụp màn hình.

### Dùng tiêu đề slide như chuỗi câu chuyện độc lập

Nếu chỉ đọc năm tiêu đề:

1. “Lượt hoàn tất +10%, nhưng CVR theo phiên −1pp.”
2. “Cả hai kênh cải thiện CVR; tỷ trọng Paid tăng đã đổi kết quả tổng.”
3. “Request-to-completed giảm 10pp — tín hiệu cần kiểm ở chặng cuối.”
4. “Contribution trước quảng cáo giảm 5,2m dù hoàn tất tăng.”
5. “Chưa rollback vội; kiểm lại tracking, nguyên nhân post-request và economics trước quyết định.”

Người nghe vẫn hiểu **câu hỏi, bốn chứng cứ và hành động** dù không xem các chart chi tiết. Đây là phép kiểm storytelling mạnh: **headline chain phải có logic từ đầu đến cuối**.

## 28. Bài nói điều hành 60 giây: kết luận trước, chứng cứ sau

> “Tôi chưa đề xuất rollback luồng đặt thuê chỉ từ CVR tổng. Tháng 7 có 12.000 phiên đủ điều kiện và 1.320 lượt thuê hoàn tất được quy thuộc, tăng 10% số hoàn tất so với tháng 6, nhưng CVR giảm từ 12% xuống 11%. Khi tách kênh, Organic tăng CVR từ 15% lên 17%, Paid từ 7,5% lên 8%; Paid đồng thời tăng tỷ trọng phiên từ 40% lên gần 67%. Điều đó giải thích được hướng giảm của CVR tổng về mặt cơ cấu, chứ chưa chứng minh thay đổi sản phẩm tốt hay xấu. Điểm chưa yên tâm là request-to-completed giảm từ 57% còn 47%, và contribution trước quảng cáo giảm 5,2 triệu đồng. Tôi đề xuất Data kiểm tracking và cohort maturity, Operations rà reason code của các request không hoàn tất, Growth cùng Finance kiểm unit economics và chi phí Paid. Ta chỉ ra quyết định giữ, điều chỉnh hoặc rollback theo bằng chứng bổ sung và các guardrails đã thống nhất.”

**Đây là ví dụ lời nói**, không phải phát biểu dựa trên dữ liệu thật.

### Vì sao không đọc hết bảng lên miệng?

Một người ra quyết định thường nhớ được:

- **Một câu trả lời**: chưa đủ cơ sở quy aggregate CVR cho UI.
- **Hai sự thật đối nghịch**: completed tăng nhưng tỷ lệ tổng giảm; từng channel tăng nhưng tổng giảm.
- **Một rủi ro chưa giải quyết**: post-request completion và contribution.
- **Một hành động**: kiểm chứng trước quyết định khó đảo ngược.

Các chi tiết ±0,74pp hay phép phân rã Kitagawa nên có trong tài liệu hỗ trợ và mở ra khi được hỏi.

## 29. Bài nói hai phút: thêm ngữ cảnh và logic phản biện

Một cấu trúc hai phút có thể chia như sau:

**Mở đầu — câu hỏi quyết định:** “Chúng ta thấy CVR tổng tháng 7 xuống 11% từ 12%, và có câu hỏi có nên quay lại giao diện cũ không. Tôi muốn phân biệt điều đã biết và điều cần kiểm trước khi chọn phương án.”

**Bằng chứng 1 — quy mô:** “Phiên tăng 20%, completions tăng 10% nên count cải thiện nhưng chất lượng conversion bình quân thấp hơn. Tỷ lệ này đo trên eligible session, không phải user duy nhất; tháng 7 có 31 ngày, tháng 6 có 30.”

**Bằng chứng 2 — mix:** “Organic đạt 17% so với 15%; Paid đạt 8% so với 7,5%. Tỷ trọng Paid tăng từ 40% lên 66,67%, làm CVR tổng có thể giảm dù từng channel tăng. Nếu chuẩn hóa July theo June channel share, tỷ lệ mô tả sẽ là 13,4%; không được xem đó là kết quả chắc chắn của việc mua lại Organic traffic.”

**Bằng chứng 3 — điểm chưa rõ:** “Funnel cuối có vấn đề: trong những phiên tạo request, tỷ lệ hoàn tất giảm từ 57,14% còn 47,14%. Đây có thể là mix, supply, thanh toán, hành vi hoặc dữ liệu. Chưa có reason code và thử nghiệm nên không nói đó là lỗi UI.”

**Bằng chứng 4 — business value:** “Contribution trước quảng cáo giảm từ 258 xuống 252,8 triệu đồng vì phần Organic giảm 52,8 triệu chưa được Paid tăng 47,6 triệu bù hết. Không có CAC nên chưa kết luận ROI Paid.”

**Kết:** “Đề xuất giữ quyết định tạm thời trong phạm vi không vi phạm guardrail, kiểm data tracking và post-request, đối soát paid cost rồi chọn thí nghiệm hoặc rollback nếu chứng cứ cho thấy hại. Cần thống nhất owner và mốc đánh giá lại.”

**Thời lượng chỉ là định hướng**, không cần đọc rập khuôn. Hãy thay tốc độ và trọng tâm tùy người nghe; những phát biểu đều phải đi từ đúng mẫu số trong nguồn.

## 30. Mẫu memo một trang: decision-ready, không phải bản nhật ký phân tích

> **Tiêu đề:** Conversion tháng 7 giảm vì chất lượng sản phẩm hay thành phần lưu lượng?  
> **Quyết định cần hỗ trợ:** Có nên rollback thay đổi trải nghiệm đặt thuê hoặc điều chỉnh ngân sách thu hút trước khi xác minh thêm?  
> **Kết luận ngắn:** **Chưa đủ bằng chứng để kết luận UI gây giảm CVR; không rollback chỉ dựa vào CVR tổng.** Cần kiểm bước request→completed, nguồn dữ liệu và contribution sau quảng cáo trước khi chốt phân bổ nguồn lực.  
> **Evidence 1 — top line:** Eligible sessions **10k→12k (+20%)**, first-request completions **1.200→1.320 (+10%)**, CVR **12%→11% (−1pp)**.  
> **Evidence 2 — segmentation:** Organic CVR **15%→17%**, Paid **7,5%→8%**. Paid share **40%→66,67%**. July chuẩn hóa theo June mix: **13,4%**. Đây là **giải thích cơ cấu**, không phải causal effect.  
> **Evidence 3 — funnel:** Tỷ lệ tạo request trên phiên **21,00%→23,33%**, nhưng completed/request **57,14%→47,14% (−10pp)**. Chưa có reason codes nên chưa biết nguyên nhân.  
> **Evidence 4 — contribution:** Organic **216m→163,2m**, Paid **42m→89,6m**; tổng **258m→252,8m (−5,2m)**. Đây là contribution theo kênh **chưa trừ paid spend, fixed costs**.  
> **Đề xuất tuần kiểm chứng tiếp theo:** Data kiểm identity, attribution, D0–D14 maturity và source changes; Operations phân loại request failure/partner response; Growth/Finance đối soát chi tiêu Paid, margin và marginal incrementality; Product chuẩn bị test có đối chứng nếu nghi ngờ UX.  
> **Decision gate:** Khi dữ liệu QA đạt, review đủ sample theo kênh và có bằng chứng đáng tin về post-request harm hoặc guardrail vi phạm, Product/Operations dùng quy tắc pause/rollback đã phê duyệt. Nếu chưa, tiếp tục theo dõi có giới hạn và yêu cầu phân tích bổ sung.  
> **Giới hạn:** Bốn dòng tổng hợp hư cấu, không có user-level variance, CAC, experiment hoặc causal identification. Không kết luận hiệu quả quảng cáo/UX từ before-after đơn thuần.

### Chọn thông tin cắt khỏi memo

Trong một trang, nên bỏ công thức đạo hàm, toàn bộ SQL và danh sách 30 nguyên nhân kỹ thuật. Giữ **kết quả chính, cơ chế, điều chưa biết, hành động, điều kiện quyết định**. Appendix đảm nhận tái lập chi tiết.

## 31. Action register: từ kết luận sang việc có owner và điểm dừng

| Hành động | Chủ sở hữu đề xuất | Dữ liệu cần | Deliverable/gate |
| --- | --- | --- | --- |
| **Đối soát KPI** | Data Engineering + Analytics | Event version, session/request keys, timezone, D0–D14, duplicate/late events | **PASS/FAIL** tính đúng bốn dòng và stage ordering |
| **Điều tra post-request** | Operations + Product | Reason codes: cancel, expire, reject, payment, supply; partner response time | Phân nhóm loss theo nguyên nhân, kênh, đủ maturity |
| **Đánh giá kênh** | Growth + Finance | Spend, attribution window, discounts, unit contribution, acquisition cohorts | Contribution **sau** spend và kiểm lợi ích biên; không chỉ CVR trung bình |
| **Kiểm định UX** | Product + Experimentation | Exposure, treatment/control, rollout timeline, randomization, guardrails | Chỉ quy nhân quả nếu thiết kế nhận dạng hợp lệ |
| **Bảo vệ trải nghiệm** | Trust/Operations | SLA, complaints, cancellations, partner burden, dispute | Điều kiện pause/rollback đã được duyệt |
| **Ra quyết định lại** | Product lead/Growth lead | Tổng hợp QA, economics, causal evidence, guardrails | Memo được version, owner ký, mốc đánh giá kế tiếp |

**Không hứa “nguyên nhân sẽ rõ trong 24 giờ”** nếu còn vấn đề event latency hoặc dữ liệu chưa mature. Đặt **thời hạn theo SLA thực tế** và mô tả điều kiện đóng từng hành động.

## 32. Decision tree: hành động phụ thuộc bằng chứng nào?

Một policy trình bày rõ có thể như sau:

1. **QA không đạt?** Dừng kết luận từ số hiện tại, khắc phục pipeline, re-run KPI với cùng snapshot.
2. **Có sự cố nghiêm trọng về safety/financial loss/SLA bắt buộc?** Dùng cơ chế giảm thiểu khẩn cấp đã được phê duyệt, không chờ thí nghiệm vì muốn hoàn thành slide.
3. **QA đạt, chưa có causal evidence?** Giữ quyết định trong phạm vi an toàn và làm diagnostic + pilot/thí nghiệm. Không gọi aggregate rate là bằng chứng UX.
4. **Thử nghiệm đáng tin cho thấy UI gây hại vượt guardrail?** Cân nhắc pause/rollback theo chính sách, đo lại outcome và external validity.
5. **Đóng góp biên từ Paid sau spend xấu dưới mục tiêu?** Growth xem lại channel mix/bid; cần đối chiếu saturation, incrementality và ảnh hưởng đến tổng contribution.
6. **Có bằng chứng cải thiện trong channel và post-request đã được giải thích/giải quyết?** Có thể mở rộng có kiểm soát, tiếp tục monitoring.

**Decision tree là quy tắc hành động đề xuất**, không phải phát hiện mới trong dataset. Những ngưỡng cụ thể về harm/loss/acceptance phải do stakeholder định trước, không tự gán số không có context.

## 33. Đánh giá sự chắc chắn của chênh lệch: đừng trộn “tỷ lệ” với “nguyên nhân”

Trên hai tập session giả định, nếu **chỉ để minh họa** ta coi outcome completed là Bernoulli độc lập cùng tỷ lệ trong từng tháng, sai số chuẩn của chênh \(p_7-p_6\) có thể ước lượng:

\[
\widehat{\mathrm{SE}}(\hat p_7-\hat p_6)
=\sqrt{\frac{p_6(1-p_6)}{n_6}
+\frac{p_7(1-p_7)}{n_7}}.
\]

Thay \(n_6=10.000\), \(p_6=0,12\), \(n_7=12.000\), \(p_7=0,11\):

\[
\begin{aligned}
\widehat{\mathrm{SE}}
&=\sqrt{
\frac{0,12(0,88)}{10.000}
+\frac{0,11(0,89)}{12.000}}\\
&\approx\boxed{0,0043265}.
\end{aligned}
\]

Khoảng Wald minh họa 95% cho chênh tỷ lệ:

\[
-0,0100\pm1,96(0,0043265)
\approx[-0,01848;-0,00152].
\]

Tương đương **[−1,85pp; −0,15pp]**, nếu **những giả định Bernoulli độc lập được chấp nhận**.

**Nhưng điều này không chứng minh bất kỳ nguyên nhân nào**, cũng không có nghĩa kết quả đủ điều kiện để suy rộng cho tương lai:

- Một người có thể tạo nhiều sessions; sự phụ thuộc theo user/partner khiến variance khác.
- Tháng 6 và 7 **không được random hóa**; mùa vụ/campaign/product changes có thể đồng thời diễn ra.
- Có thể có phân tầng theo market/asset/time và selection vào eligible session.
- Outcome có attribution +14 ngày; event late corrections có thể làm lại ước lượng.
- Multiple metrics/subgroups đã được xem; nếu chốt “significant” sau khi tìm đủ chart sẽ có nguy cơ cherry-picking.

**Chốt:** nếu cần inference, dùng variance/cluster và thiết kế mẫu phù hợp; nếu cần causal impact, dùng thiết kế nhận dạng riêng. Không dùng CI của tổng rate để phủ quyết bằng chứng phân tích kênh hay thay thế câu hỏi kinh doanh.

## 34. Những câu hỏi khó mà người nghe có thể phản biện

**“Tổng giảm, sao anh/chị nói cả hai kênh cải thiện?”**  
Vì tỷ trọng Paid (CVR thấp hơn) tăng mạnh. Tổng là trung bình có trọng số theo phiên, không phải trung bình không trọng số của 15% và 7,5%.

**“Vậy chỉ cần chuyển Paid thành Organic là xong?”**  
Không. Chuẩn hóa theo mix cũ là counterfactual **mô tả**, không biết nếu thu hút thêm Organic thì rates, CAC, saturation và nguồn cung có giữ nguyên không.

**“Request-to-completed giảm 10pp là chứng cứ của UX lỗi?”**  
Không. Đó là signal mạnh ở stage cuối nhưng cần reason code, trạng thái payment/supply, chất lượng request và causal experiment.

**“Lượt hoàn tất tăng, sao contribution giảm?”**  
Organic completions giảm 220, Paid tăng 340; contribution/order Organic giả định 240k, Paid 140k. Net bridge \(-52,8+47,6=-5,2m\). Chưa gồm quảng cáo/fixed.

**“Số 13,4% có nghĩa July đáng lẽ có 1.608 completions?”**  
Nếu **cơ cấu phiên tháng 6 được áp trên đúng 12.000 phiên tháng 7 và các CVR theo kênh tháng 7 giữ nguyên**, phép nhân mô tả cho 1.608, nhưng **không bảo đảm khả thi hoặc causal**. Không gọi 288 completions chênh là tiền chắc chắn bị mất.

**“Có thể kết luận Paid không hiệu quả không?”**  
Chưa, vì không biết spend/incrementality/long-term value; không đồng nhất average CVR với marginal profit.

**“Tại sao không rollback ngay?”**  
Nếu có guardrail an toàn/SLA bị vi phạm thì rollback có thể cần tức thời. Nhưng một aggregate KPI trước–sau không đủ để quy blame cho UX. Trình bày một decision rule có điều kiện thay vì câu trả lời tuyệt đối.

**“Tài liệu này có thể kiểm toán được không?”**  
Có nếu kèm data contract, source as-of, cohort query, code kiểm các tổng, version các biến và action log. Các ví dụ phía sau hướng tới tái lập minh bạch trên **dữ liệu giả định**.

## 35. Review thử với hai vai: người kể và người phản biện

**Người kể** trình bày tối đa hai phút, không mở code. **Người phản biện** kiểm:

- Headline có được số trong slide chứng minh ngay không?
- Kết luận có trượt từ before/after sang causal claim không?
- CVR có cùng denominator/window/channel attribution?
- Có che một KPI đang xấu hơn khi KPI khác tốt hơn không?
- Có đánh tráo contribution trước ads thành profit/ROI không?
- Mức thay đổi được viết pp hay percent tương đối?
- “Next step” có chủ, phạm vi dữ liệu và tiêu chí quyết định lại chưa?
- Nếu số trong appendix sai, câu chuyện có thể tự phát hiện qua assert/QA không?

Nếu không trả lời được một câu, đừng giải thích bằng hình đẹp hơn: hãy **sửa logic hoặc thu thập bằng chứng**.
## 36. Python/pandas: dựng bảng bốn dòng và xác minh grain

Đoạn Python sau tạo **dữ liệu hư cấu trong bộ nhớ**, không dùng file hay kết nối dữ liệu thật. Chạy các khối Python mục 36–40 **theo thứ tự trong cùng phiên**, cần Python 3, pandas, NumPy; phần chart tùy chọn dùng matplotlib.

~~~python
import math
import numpy as np
import pandas as pd

data = pd.DataFrame([
    # period, channel, eligible, detail, request, completed, margin per completed
    ("2026-06","Organic",6000,4200,1500,900,240_000),
    ("2026-06","Paid",4000,2400,600,300,140_000),
    ("2026-07","Organic",4000,3000,1200,680,240_000),
    ("2026-07","Paid",8000,5600,1600,640,140_000),
], columns=[
    "period","channel",
    "eligible_sessions","detail_sessions",
    "request_sessions","completed_sessions",
    "margin_per_completed_vnd"
])

assert len(data) == 4
assert not data[["period","channel"]].duplicated().any()
assert set(data["period"]) == {"2026-06","2026-07"}
assert set(data["channel"]) == {"Organic","Paid"}

for col in [
    "eligible_sessions","detail_sessions",
    "request_sessions","completed_sessions"
]:
    assert pd.api.types.is_numeric_dtype(data[col])
    assert data[col].notna().all()
    assert (data[col] >= 0).all()

assert (data["eligible_sessions"] >= data["detail_sessions"]).all()
assert (data["detail_sessions"] >= data["request_sessions"]).all()
assert (data["request_sessions"] >= data["completed_sessions"]).all()
assert (data["margin_per_completed_vnd"] >= 0).all()

data["contribution_vnd"] = (
    data["completed_sessions"]
    * data["margin_per_completed_vnd"]
)
data["session_cvr"] = (
    data["completed_sessions"]/data["eligible_sessions"]
)
data["request_completion_rate"] = (
    data["completed_sessions"]/data["request_sessions"]
)

assert data["eligible_sessions"].sum() == 22_000
assert data["completed_sessions"].sum() == 2_520
assert data["contribution_vnd"].sum() == 510_800_000
print(data.to_string(index=False))
~~~

**Code này chỉ kiểm tính nhất quán số học của bảng aggregate**. Dữ liệu production cần thêm kiểm tra session IDs/first request/booking mapping, thời điểm tạo request và event completion, valid outcome cutoff, source watermark và channel attribution. Không nhầm assert trên số giả định với chứng cứ một pipeline thật sạch.

## 37. Python: tổng tháng và funnel rates từ đúng một nguồn

~~~python
monthly = (
    data.groupby("period",as_index=False)
    .agg({
        "eligible_sessions":"sum",
        "detail_sessions":"sum",
        "request_sessions":"sum",
        "completed_sessions":"sum",
        "contribution_vnd":"sum",
    })
    .sort_values("period")
    .reset_index(drop=True)
)

monthly["detail_rate"] = (
    monthly["detail_sessions"]/monthly["eligible_sessions"]
)
monthly["request_per_detail"] = (
    monthly["request_sessions"]/monthly["detail_sessions"]
)
monthly["request_per_session"] = (
    monthly["request_sessions"]/monthly["eligible_sessions"]
)
monthly["completed_per_request"] = (
    monthly["completed_sessions"]/monthly["request_sessions"]
)
monthly["session_cvr"] = (
    monthly["completed_sessions"]/monthly["eligible_sessions"]
)
monthly["contribution_per_session_vnd"] = (
    monthly["contribution_vnd"]/monthly["eligible_sessions"]
)

june = monthly.set_index("period").loc["2026-06"]
july = monthly.set_index("period").loc["2026-07"]

assert june["eligible_sessions"] == 10_000
assert july["eligible_sessions"] == 12_000
assert june["detail_sessions"] == 6_600
assert july["detail_sessions"] == 8_600
assert june["request_sessions"] == 2_100
assert july["request_sessions"] == 2_800
assert june["completed_sessions"] == 1_200
assert july["completed_sessions"] == 1_320
assert june["contribution_vnd"] == 258_000_000
assert july["contribution_vnd"] == 252_800_000

assert math.isclose(june["session_cvr"],.12)
assert math.isclose(july["session_cvr"],.11)
assert math.isclose(june["completed_per_request"],1200/2100)
assert math.isclose(july["completed_per_request"],1320/2800)
assert math.isclose(
    july["completed_per_request"]
    -june["completed_per_request"],-.10
)
assert math.isclose(
    july["contribution_per_session_vnd"],252_800_000/12_000
)

print(monthly.to_string(index=False))
print({
    "eligible_sessions_relative_change":12000/10000-1,
    "completed_relative_change":1320/1200-1,
    "cvr_change_pp":100*(.11-.12),
    "contribution_change_vnd":
        july["contribution_vnd"]-june["contribution_vnd"],
    "post_request_completion_change_pp":
        100*(1320/2800-1200/2100),
})
~~~

**Dùng `request_sessions` làm mẫu số của completed/request**; không dùng `eligible_sessions` rồi đặt tên nhầm “request completion”. Nếu có dòng có `request_sessions=0`, cần quy tắc thiếu mẫu số và hiển thị N/A thay vì tự coi conversion=0.

## 38. Python: chuẩn hóa mix và phân rã đối xứng

~~~python
by_channel = data.copy()
by_channel["channel_share"] = (
    by_channel["eligible_sessions"]
    /by_channel.groupby("period")["eligible_sessions"].transform("sum")
)
by_channel = by_channel.set_index(["period","channel"])

channels = ["Organic","Paid"]
w6 = np.array([
    by_channel.loc[("2026-06",c),"channel_share"]
    for c in channels
])
w7 = np.array([
    by_channel.loc[("2026-07",c),"channel_share"]
    for c in channels
])
r6 = np.array([
    by_channel.loc[("2026-06",c),"session_cvr"]
    for c in channels
])
r7 = np.array([
    by_channel.loc[("2026-07",c),"session_cvr"]
    for c in channels
])

assert np.isclose(w6.sum(),1) and np.isclose(w7.sum(),1)
assert np.allclose(w6,[.6,.4])
assert np.allclose(w7,[1/3,2/3])
assert np.allclose(r6,[.15,.075])
assert np.allclose(r7,[.17,.08])

june_observed = float(w6 @ r6)
july_observed = float(w7 @ r7)
july_at_june_mix = float(w6 @ r7)

# Order-dependent bridge: first change within-channel rates,
# then change channel weights at July rates.
within_june_mix = july_at_june_mix-june_observed
mix_at_july_rates = july_observed-july_at_june_mix

# Symmetric (Kitagawa/Shapley) decomposition for two dates.
symmetric_mix = float(((w7-w6)*(r6+r7)/2).sum())
symmetric_within = float(((r7-r6)*(w6+w7)/2).sum())

assert np.isclose(june_observed,.12)
assert np.isclose(july_observed,.11)
assert np.isclose(july_at_june_mix,.134)
assert np.isclose(within_june_mix,.014)
assert np.isclose(mix_at_july_rates,-.024)
assert np.isclose(symmetric_mix,-.022)
assert np.isclose(symmetric_within,.012)
assert np.isclose(
    symmetric_mix+symmetric_within,july_observed-june_observed
)

print({
    "june_cvr":june_observed,
    "july_cvr":july_observed,
    "july_cvr_standardized_to_june_mix":july_at_june_mix,
    "order_dependent_within_pp":within_june_mix*100,
    "order_dependent_mix_pp":mix_at_july_rates*100,
    "symmetric_mix_pp":symmetric_mix*100,
    "symmetric_within_pp":symmetric_within*100,
})
~~~

**Đọc đúng ý nghĩa:** chuẩn hóa không phải evidence nhân quả về điều chỉnh marketing spend. Nếu tài liệu đi ra ngoài nhóm phân tích, ghi rõ dòng “descriptive mix standardization, no causal claim” ngay bên cạnh 13,4%.

## 39. Python: contribution bridge và hai chart có một thông điệp

~~~python
bridge = (
    data.pivot(index="channel",columns="period",values="contribution_vnd")
)
bridge["change_vnd"] = bridge["2026-07"]-bridge["2026-06"]

assert bridge.loc["Organic","2026-06"] == 216_000_000
assert bridge.loc["Organic","2026-07"] == 163_200_000
assert bridge.loc["Paid","2026-06"] == 42_000_000
assert bridge.loc["Paid","2026-07"] == 89_600_000
assert bridge.loc["Organic","change_vnd"] == -52_800_000
assert bridge.loc["Paid","change_vnd"] == 47_600_000
assert bridge["change_vnd"].sum() == -5_200_000

print(bridge.to_string())

# Two separate charts; labels carry conclusions, not just metadata.
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(7,4))
x = np.arange(len(channels))
ax.plot(x,100*r6,marker="o",label="June 2026")
ax.plot(x,100*r7,marker="o",label="July 2026")
ax.set_xticks(x,channels)
ax.set_ylabel("Completed first-request sessions / eligible sessions (%)")
ax.set_title("Within each channel, session conversion improved")
ax.legend()
ax.grid(axis="y",alpha=.2)
fig.tight_layout()
plt.show()

fig, ax = plt.subplots(figsize=(7,4))
channels_plot = ["Organic","Paid"]
share6 = 100*w6
share7 = 100*w7
ax.barh(["June","July"],[share6[0],share7[0]],
        label="Organic")
ax.barh(["June","July"],[share6[1],share7[1]],
        left=[share6[0],share7[0]],label="Paid")
ax.set_xlim(0,100)
ax.set_xlabel("Share of eligible sessions (%)")
ax.set_title("Paid share rose from 40% to about 67%")
ax.legend()
fig.tight_layout()
plt.show()
~~~

Nếu trình bày biểu đồ cho business audience, thêm **`n=10.000` và `n=12.000` phiên** bên cạnh stacked bars; biểu đồ 100% riêng mình che tăng quy mô phiên.

**Không chỉnh màu/scale chỉ để Paid trông “xấu”.** Nếu dùng chart waterfall contribution, gắn trực tiếp nhãn **−52,8m / +47,6m / −5,2m** và “before advertising spend”.

## 40. Python: tạo “story payload” và QA nhất quán thông điệp

Một cách tránh slide đi lệch khỏi bảng phân tích là xuất **payload kết luận** từ cùng code:

~~~python
story = {
    "question":
        "CVR tổng giảm: có nên rollback luồng đặt thuê?",
    "headline":
        "Completed +10%, session CVR -1pp; channel mix matters.",
    "facts": {
        "june_sessions":int(june["eligible_sessions"]),
        "july_sessions":int(july["eligible_sessions"]),
        "june_completed":int(june["completed_sessions"]),
        "july_completed":int(july["completed_sessions"]),
        "june_cvr":float(june["session_cvr"]),
        "july_cvr":float(july["session_cvr"]),
        "june_contribution_vnd":int(june["contribution_vnd"]),
        "july_contribution_vnd":int(july["contribution_vnd"]),
    },
    "descriptive_analyses": {
        "standardized_july_cvr_at_june_mix":july_at_june_mix,
        "symmetric_mix_effect_pp":100*symmetric_mix,
        "symmetric_within_effect_pp":100*symmetric_within,
    },
    "unverified_hypotheses": [
        "Traffic composition may reflect campaign targeting.",
        "Request completion may vary with supply/payment mix.",
        "Product changes may have an effect; causal test needed.",
    ],
    "actions": [
        "QA identity, attribution, D0-D14, event freshness.",
        "Diagnose request status and partner response times.",
        "Check paid spend, margin and incrementality.",
        "Evaluate UX causally if guardrails require.",
    ],
}

assert story["facts"]["july_completed"] == 1320
assert story["facts"]["june_cvr"] == .12
assert story["facts"]["july_cvr"] == .11
assert np.isclose(
    story["descriptive_analyses"]["symmetric_mix_effect_pp"],-2.2
)
assert np.isclose(
    story["descriptive_analyses"]["symmetric_within_effect_pp"],1.2
)
assert (
    story["facts"]["july_contribution_vnd"]
    -story["facts"]["june_contribution_vnd"] == -5_200_000
)

print(story)
~~~

**Tách fields `facts`, `descriptive_analyses`, `unverified_hypotheses` và `actions`** giúp người dựng slide không vô tình nâng giả thuyết thành kết luận. Code chưa có hệ thống cấp quyền hay source verification; đó là những phần phải bổ sung nếu đưa vào pipeline báo cáo thực.

## 41. Base R: tái lập totals/funnel không phụ thuộc Python

Mã R **tự chứa, chỉ dùng base R**, không đọc dữ liệu thật.

~~~r
d <- data.frame(
  period=c("2026-06","2026-06","2026-07","2026-07"),
  channel=c("Organic","Paid","Organic","Paid"),
  eligible=c(6000,4000,4000,8000),
  detail=c(4200,2400,3000,5600),
  request=c(1500,600,1200,1600),
  completed=c(900,300,680,640),
  margin=c(240000,140000,240000,140000),
  stringsAsFactors=FALSE
)
stopifnot(
  nrow(d)==4,nrow(unique(d[c("period","channel")]))==4,
  all(d$eligible>=d$detail),
  all(d$detail>=d$request),
  all(d$request>=d$completed)
)

d$contribution <- d$completed*d$margin
d$cvr <- d$completed/d$eligible
d$post_request <- d$completed/d$request

month <- aggregate(
  cbind(eligible,detail,request,completed,contribution)~period,
  data=d,FUN=sum
)
month <- month[order(month$period),]
month$cvr <- month$completed/month$eligible
month$request_per_session <- month$request/month$eligible
month$post_request <- month$completed/month$request
month$contribution_per_session <- month$contribution/month$eligible

stopifnot(
  identical(as.numeric(month$eligible),c(10000,12000)),
  identical(as.numeric(month$detail),c(6600,8600)),
  identical(as.numeric(month$request),c(2100,2800)),
  identical(as.numeric(month$completed),c(1200,1320)),
  identical(as.numeric(month$contribution),c(258000000,252800000)),
  isTRUE(all.equal(as.numeric(month$cvr),c(.12,.11))),
  isTRUE(all.equal(
    unname(diff(month$post_request)),-.1
  ))
)
print(d)
print(month)
~~~

Cần phân biệt trong R: `aggregate` tính đúng nếu input d đã ở **grain period×channel**; trên dữ liệu raw nhiều dòng mỗi booking, phải dedup/attribution trước, không thể `sum(completed_event)` bừa rồi coi thành số phiên.

## 42. Base R: chuẩn hóa, phân rã và cầu nối contribution

Đoạn này tiếp tục dùng `d` từ mục 41:

~~~r
get <- function(period_value,channel_value) {
  d[d$period==period_value & d$channel==channel_value,]
}

j6o <- get("2026-06","Organic")
j6p <- get("2026-06","Paid")
j7o <- get("2026-07","Organic")
j7p <- get("2026-07","Paid")

w6 <- c(j6o$eligible,j6p$eligible)/10000
w7 <- c(j7o$eligible,j7p$eligible)/12000
r6 <- c(j6o$cvr,j6p$cvr)
r7 <- c(j7o$cvr,j7p$cvr)

standardized <- sum(w6*r7)
mix_symmetric <- sum((w7-w6)*(r6+r7)/2)
within_symmetric <- sum((r7-r6)*(w6+w7)/2)

stopifnot(
  isTRUE(all.equal(unname(standardized),.134)),
  isTRUE(all.equal(unname(mix_symmetric),-.022)),
  isTRUE(all.equal(unname(within_symmetric),.012)),
  isTRUE(all.equal(
    unname(mix_symmetric+within_symmetric),-.01
  ))
)

org_delta <- j7o$contribution-j6o$contribution
paid_delta <- j7p$contribution-j6p$contribution
stopifnot(
  org_delta == -52800000,
  paid_delta == 47600000,
  org_delta+paid_delta == -5200000
)

print(list(
  june_at_july_mix=sum(w7*r6),
  july_at_june_mix=standardized,
  symmetric_mix_pp=100*mix_symmetric,
  symmetric_within_pp=100*within_symmetric,
  contribution_bridge_vnd=
    c(organic=org_delta,paid=paid_delta,total=org_delta+paid_delta)
))
~~~

**Bảng đối soát của R và Python dùng cùng bốn dòng**, vì thế hai công cụ phải cho cùng standardized CVR **13,4%**, mix **−2,2pp**, within **+1,2pp**, contribution bridge **−5,2m**. Nếu không khớp, dừng report và kiểm channel order, rate denominator, phiên bản dữ liệu và làm tròn.
## 43. PostgreSQL: tái lập tổng tháng từ `VALUES`

Truy vấn PostgreSQL này **tự chứa**, không đọc bảng sản xuất. Các dòng nguồn đã ở grain `period × channel`, số đếm là **số phiên** theo data contract:

~~~sql
WITH source_data (
    period,channel,eligible_sessions,detail_sessions,
    request_sessions,completed_sessions,margin_per_completed_vnd
) AS (
  VALUES
    ('2026-06','Organic',6000,4200,1500,900,240000),
    ('2026-06','Paid',4000,2400,600,300,140000),
    ('2026-07','Organic',4000,3000,1200,680,240000),
    ('2026-07','Paid',8000,5600,1600,640,140000)
),
monthly AS (
  SELECT
    period,
    SUM(eligible_sessions)::numeric AS eligible,
    SUM(detail_sessions)::numeric AS detail,
    SUM(request_sessions)::numeric AS requests,
    SUM(completed_sessions)::numeric AS completed,
    SUM(completed_sessions::numeric*margin_per_completed_vnd)
      AS contribution_vnd
  FROM source_data
  GROUP BY period
)
SELECT
  period,eligible,detail,requests,completed,contribution_vnd,
  ROUND(100*detail/NULLIF(eligible,0),2) AS detail_rate_pct,
  ROUND(100*requests/NULLIF(detail,0),2)
    AS request_per_detail_pct,
  ROUND(100*requests/NULLIF(eligible,0),2)
    AS request_per_session_pct,
  ROUND(100*completed/NULLIF(requests,0),2)
    AS completed_per_request_pct,
  ROUND(100*completed/NULLIF(eligible,0),2)
    AS session_cvr_pct,
  ROUND(contribution_vnd/NULLIF(eligible,0),2)
    AS contribution_per_session_vnd
FROM monthly
ORDER BY period;
~~~

Kết quả:

| Tháng | Eligible | Detail | Requests | Completed | CVR/session | Completed/request | Contribution VND |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **2026-06** | **10.000** | **6.600** | **2.100** | **1.200** | **12,00%** | **57,14%** | **258.000.000** |
| **2026-07** | **12.000** | **8.600** | **2.800** | **1.320** | **11,00%** | **47,14%** | **252.800.000** |

**`NULLIF` tránh chia cho 0**, không biến metric có mẫu số không tồn tại thành 0%. Ở môi trường thật, hãy báo **N/A** khi denominator=0, giữ mẫu số và lý do.

## 44. PostgreSQL: chuẩn hóa mix và phân rã đối xứng có tên riêng

Truy vấn độc lập, sử dụng cùng bốn dòng **eligible/completed**:

~~~sql
WITH x (period,channel,eligible,completed) AS (
  VALUES
    ('2026-06','Organic',6000::numeric,900::numeric),
    ('2026-06','Paid',4000::numeric,300::numeric),
    ('2026-07','Organic',4000::numeric,680::numeric),
    ('2026-07','Paid',8000::numeric,640::numeric)
),
rated AS (
  SELECT
    period,channel,eligible,
    completed/NULLIF(eligible,0) AS cvr,
    eligible/SUM(eligible) OVER(PARTITION BY period) AS share
  FROM x
),
compare AS (
  SELECT
    j6.channel,j6.share AS w6,j7.share AS w7,
    j6.cvr AS r6,j7.cvr AS r7
  FROM rated AS j6
  INNER JOIN rated AS j7
    ON j6.channel=j7.channel
   AND j6.period='2026-06'
   AND j7.period='2026-07'
),
decomp AS (
  SELECT
    SUM(w6*r6) AS june_cvr,
    SUM(w7*r7) AS july_cvr,
    SUM(w6*r7) AS july_at_june_mix,
    SUM((w7-w6)*(r6+r7)/2) AS symmetric_mix,
    SUM((r7-r6)*(w6+w7)/2) AS symmetric_within
  FROM compare
)
SELECT
  ROUND(100*june_cvr,2) AS june_pct,
  ROUND(100*july_cvr,2) AS july_pct,
  ROUND(100*july_at_june_mix,2)
    AS july_standardized_to_june_mix_pct,
  ROUND(100*(july_at_june_mix-june_cvr),2)
    AS order_dependent_within_pp,
  ROUND(100*(july_cvr-july_at_june_mix),2)
    AS order_dependent_mix_pp,
  ROUND(100*symmetric_mix,2) AS symmetric_mix_pp,
  ROUND(100*symmetric_within,2) AS symmetric_within_pp,
  ROUND(100*(symmetric_mix+symmetric_within),2)
    AS total_change_pp
FROM decomp;
~~~

| June CVR | July CVR | July@June mix | Within theo thứ tự | Mix theo thứ tự | Mix đối xứng | Within đối xứng | Tổng |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **12,00%** | **11,00%** | **13,40%** | **+1,40pp** | **−2,40pp** | **−2,20pp** | **+1,20pp** | **−1,00pp** |

**Không trộn thành phần của hai cách phân rã.** `−2,40pp/+1,40pp` là sequential order; `−2,20pp/+1,20pp` là symmetric. Cả hai khớp −1pp nhưng **có quy ước phân bổ interaction khác nhau**.

## 45. PostgreSQL: cầu nối contribution và kiểm stage order

~~~sql
WITH source_data (
    period,channel,eligible,detail,requests,completed,margin_vnd
) AS (
  VALUES
    ('2026-06','Organic',6000,4200,1500,900,240000),
    ('2026-06','Paid',4000,2400,600,300,140000),
    ('2026-07','Organic',4000,3000,1200,680,240000),
    ('2026-07','Paid',8000,5600,1600,640,140000)
),
checks AS (
  SELECT
    period,channel,
    completed::numeric*margin_vnd AS contribution_vnd,
    (
      0<=completed AND completed<=requests
      AND requests<=detail AND detail<=eligible
      AND eligible>=0 AND margin_vnd>=0
    ) AS funnel_pass
  FROM source_data
)
SELECT
  channel,
  MAX(contribution_vnd) FILTER (WHERE period='2026-06')
    AS june_contribution_vnd,
  MAX(contribution_vnd) FILTER (WHERE period='2026-07')
    AS july_contribution_vnd,
  MAX(contribution_vnd) FILTER (WHERE period='2026-07')
    -MAX(contribution_vnd) FILTER (WHERE period='2026-06')
    AS contribution_change_vnd,
  BOOL_AND(funnel_pass) AS all_funnel_checks_pass
FROM checks
GROUP BY channel
ORDER BY channel;
~~~

| Channel | June VND | July VND | Change VND | Funnel QA |
| --- | ---: | ---: | ---: | --- |
| **Organic** | **216.000.000** | **163.200.000** | **−52.800.000** | **true** |
| **Paid** | **42.000.000** | **89.600.000** | **+47.600.000** | **true** |

Tổng chênh là **−5.200.000 VND**. `BOOL_AND` chỉ chứng minh thứ tự stage count của **bảng aggregate hư cấu**, không xác minh raw IDs/late events/duplicate statuses trong pipeline thật.

## 46. QA gate trước khi phát hành một data story ảnh hưởng quyết định

| Gate | Câu hỏi kiểm | Hành động khi không đạt |
| --- | --- | --- |
| **G0 — Câu hỏi** | Quyết định, owner, thời điểm và KPI được xác định? | Không phát hành kết luận |
| **G1 — Population** | Eligible session filter giống nhau, không bot/test/duplicate? | Reconcile với nguồn |
| **G2 — Grain** | Một session đúng một first valid request và first outcome trong scope? | Khắc phục session/request mapping |
| **G3 — Funnel** | Completed ≤ request ≤ detail ≤ eligible trong mọi segment? | Kiểm lỗi schema, trạng thái, attribution |
| **G4 — Time** | Timezone Việt Nam, D0–D14, outcome mature as-of? | Chỉ báo provisional |
| **G5 — Channel** | Organic/Paid mutually exclusive, định nghĩa cố định? | Sửa attribution mapping |
| **G6 — Reconcile** | June 10k/2.1k/1.2k, July 12k/2.8k/1.32k? | Chặn biểu đồ không khớp |
| **G7 — Cost** | Contribution 240k/140k sau per-order costs, trước ads/fixed? | Không gọi profit/ROI |
| **G8 — Headline** | Kết luận có đúng mẫu số và số ở slide? | Sửa message title |
| **G9 — Causality** | Tách observations/standardized/hypotheses/causal? | Bỏ mọi claim vượt evidence |
| **G10 — Chart** | Trục, mốc 0, %, pp, chú thích/nguồn đúng? | Vẽ lại |
| **G11 — Action** | Có owner, kiểm chứng, gate và rollback/safety? | Memo chưa dùng để ra quyết định |
| **G12 — Version** | As-of, source/attribution version, query và slide version lưu lại? | Không publish/restate im lặng |

**QA đạt không biến before–after thành causal effect.** Nó bảo đảm người nhận có thể truy xuất câu chuyện từ con số. Nếu một gate không đạt, có thể trình bày bản **provisional** có nhãn phù hợp, không dùng như chứng cứ final cho quyết định rủi ro cao.

### Metadata tối thiểu cho một slide

~~~text
metric: session_to_first_request_completed_D0_D14
periods: 2026-06 and 2026-07
timezone: Asia/Ho_Chi_Minh
grain: eligible_session
channel_rule: fixed session-attributed Organic or Paid
numerator: sessions with first valid request completed within D0-D14
denominator: eligible sessions for the period and channel
data_as_of: 2026-09-01T00:00:00+07:00
attribution_version: HYPOTHETICAL_FIXED_V1
contribution_scope: after ordinary per-order costs,
  BEFORE paid acquisition spend and fixed overhead
scenario_status: FULLY_FICTIONAL_FOR_LEARNING
source: the four-row case table in this lesson
~~~

Đây chỉ là **mẫu metadata trong bài học**, không phải một tệp YAML được giao hoặc một bảng nguồn đang tồn tại. Khi làm báo cáo thật, mọi metric phải có owner và thông tin version/as-of để có thể tái lập sau khi slide được chia sẻ.
## 47. Bài tập thực hành: kể đúng một câu chuyện từ bốn dòng dữ liệu

**Dữ kiện dùng chung:** hai tháng 6–7/2026, phiên đủ điều kiện Organic/Paid và các bước funnel như bảng mục 5. Tất cả là **giả định**. Các câu được chia nhóm để luyện đúng thứ tự **câu hỏi → dữ liệu → bằng chứng → diễn giải → hành động**. Hãy làm trước khi xem đáp án mục 48.

### A. Chọn câu hỏi và tính đúng metric

1. Viết lại câu hỏi “conversion giảm” thành câu hỏi định hướng quyết định, không kết luận nhân quả trước.
2. Đơn vị phân tích và quy tắc gán completed trong bài là gì? Số completed có phải toàn bộ bookings của platform không?
3. Nêu kỳ so sánh, timezone, thời điểm dữ liệu mature/as-of và cửa sổ outcome.
4. Tổng eligible sessions của tháng 6 và 7 là bao nhiêu? Tăng tuyệt đối và tương đối?
5. Tổng completed first requests là bao nhiêu mỗi tháng? Thay đổi tuyệt đối và tương đối?
6. Tính overall session-to-completed CVR của hai tháng và chênh lệch **điểm phần trăm**.
7. CVR giảm từ 12% xuống 11% tương đương giảm bao nhiêu phần trăm **tương đối**? Vì sao không nên ghi chỉ “giảm 1%”?
8. Tính tổng detail sessions và request sessions của mỗi tháng.
9. Tính detail/eligible sessions tháng 6, tháng 7 và chênh điểm phần trăm.
10. Tính request/detail sessions tháng 6, tháng 7 (làm tròn hai chữ số %).
11. Tính request/eligible sessions hai tháng, chênh pp.
12. Tính completed/request sessions hai tháng, chênh pp. Chỉ số này có cùng mẫu số với CVR end-to-end không?

### B. Tách kênh, giải nghịch lý và đọc đúng phân rã

13. Tính Organic CVR tháng 6 và tháng 7, chênh pp.
14. Tính Paid CVR tháng 6 và tháng 7, chênh pp.
15. Tính Organic/Paid session share mỗi tháng.
16. Giải thích bằng lời vì sao **CVR tổng giảm** dù **cả hai kênh tăng** CVR.
17. Tính July CVR chuẩn hóa về tỷ trọng tháng 6.
18. Trong phép phân rã thay rate trước, thay mix sau, tính phần **within** và **mix**, và kiểm tổng.
19. Tính hai thành phần phân rã **đối xứng** Kitagawa/Shapley và kiểm tổng.
20. Tại sao mix effect có thể là **−2,40pp** theo một phép và **−2,20pp** theo phép khác mà không phải lỗi?
21. Nếu đặt tổng 12.000 sessions tháng 7 vào mix tháng 6, dùng rate theo channel tháng 7 thì ra bao nhiêu Organic/Paid completions **mô tả**? Có thể gọi chênh so với observed là lost bookings do Growth không?
22. Tại sao không được suy từ standardized CVR 13,4% rằng chuyển ngân sách Paid về Organic **chắc chắn** sẽ tăng lợi nhuận?
23. Organic eligible sessions thay đổi tương đối thế nào? Paid thay đổi thế nào? Vì sao phải tránh lấy trung bình không trọng số của hai tỷ lệ này?

### C. Funnel, contribution và giới hạn diễn giải

24. Tính completed/request của Organic theo từng tháng; xu hướng?
25. Tính completed/request của Paid theo từng tháng; xu hướng?
26. Một slide chỉ nói “cả hai kênh tăng session CVR nên tất cả bước funnel đều cải thiện” sai ở đâu?
27. Tính contribution tháng 6 theo kênh và tổng, với 240k/140k VND/completion.
28. Tính contribution tháng 7 theo kênh và tổng.
29. Làm bridge từ contribution tháng 6 sang tháng 7: phần Organic và Paid biến động bao nhiêu?
30. Tính contribution/eligible session hai tháng và phần trăm thay đổi tương đối.
31. Tính contribution/completed first request của hai tháng. Có thể gọi đây là **LTV** hay **profit sau CAC** không?
32. Nếu không có chi phí quảng cáo Paid, thông tin hiện tại đủ để khuyến nghị cắt hay tăng ngân sách Paid không? Nêu ba khoảng trống.

### D. Kể chuyện, kiểm chứng và ra hành động

33. Viết **story spine năm câu** bắt đầu từ câu hỏi rollback và kết thúc bằng một hành động có điều kiện.
34. Đề xuất hai **message titles** cho chart: một về tổng và một về cơ cấu kênh. Không dùng “Kết quả tháng 7”.
35. Liệt kê tiêu đề/nhiệm vụ của năm slide theo thứ tự giúp người nghe đi từ câu hỏi đến hành động.
36. Phân loại câu “Paid share tăng” / “Paid làm UX tệ” / “nên kiểm request reason” thành **observed fact, causal claim không chứng minh, recommendation**.
37. Nếu tính Wald CI từ two monthly CVRs trên giả định độc lập, khoảng chênh 95% xấp xỉ bao nhiêu pp? Tại sao nó không chứng minh tác động của một UI release?
38. Chọn biểu đồ phù hợp để trình bày **channel mix, CVR theo kênh, contribution bridge**. Với mỗi chart, chỉ ra một chú thích không thể thiếu.
39. Cần tối thiểu ba nguồn dữ liệu/biến nào để giải thích request-to-completed giảm 10pp mà không bịa nguyên nhân?
40. Viết một thông điệp mở đầu **50–80 từ** cho Product lead gồm answer-first và hai bằng chứng độc lập.
41. Nêu hai điều kiện khiến cần **pause/rollback ngay** và hai điều kiện khiến nên tiếp tục **pilot/QA** thay vì vội rollback.
42. Nêu tối thiểu sáu QA gates liên quan session grain, cohort, attribution, delay, margin và slide wording.
43. Tính completed được quy thuộc **trung bình/ngày lịch** hai tháng. Vì sao cần xem day-of-week trước khi suy năng lực vận hành tăng?
44. Muốn xác định một thay đổi UX có tác động nhân quả lên completed rate, cần bổ sung cấu phần thiết kế nào? Nêu rủi ro confounding trong before–after.
45. Viết memo **150–220 từ** cho Product, Growth, Finance, Operations gồm: câu hỏi quyết định, KPI tổng, phân khúc, funnel, contribution, điều chưa biết và action/owner/guardrail. Không được gọi mix decomposition là causal effect.

## 48. Đáp án và hướng suy luận cho 45 bài tập

1. Ví dụ: “Trong tháng 7, conversion theo phiên giảm có phải suy giảm nhất quán trong kênh hay do cơ cấu lưu lượng, và bằng chứng nào cần có trước khi quyết định rollback?”
2. Một **eligible session**; một first valid request tối đa và một completed outcome từ first request trong D0–D14. Không mặc định bằng mọi đơn trên nền tảng.
3. **01–30/06 và 01–31/07/2026**, `Asia/Ho_Chi_Minh`; as-of **01/09/2026 00:00+07**; completed **D0–D14** từ session.
4. **10.000 → 12.000**, tăng **2.000 sessions (+20,00%)**.
5. **1.200 → 1.320**, tăng **120 completions (+10,00%)**.
6. \(1200/10000=\boxed{12,00\%}\); \(1320/12000=\boxed{11,00\%}\); giảm **1,00pp**.
7. \((11-12)/12=\boxed{-8,33\%\ \text{tương đối}}\). “Giảm 1%” có thể bị hiểu sai giữa 1pp và 1% tương đối.
8. Detail **6.600 → 8.600**; requests **2.100 → 2.800**.
9. \(6600/10000=\boxed{66,00\%}\); \(8600/12000\approx\boxed{71,67\%}\); **+5,67pp**.
10. \(2100/6600\approx\boxed{31,82\%}\); \(2800/8600\approx\boxed{32,56\%}\); **+0,74pp** khi tính ở precision gốc rồi mới hiển thị.
11. \(2100/10000=\boxed{21,00\%}\); \(2800/12000\approx\boxed{23,33\%}\); **+2,33pp**.
12. \(1200/2100\approx\boxed{57,14\%}\), \(1320/2800\approx\boxed{47,14\%}\); giảm đúng **10,00pp**. Mẫu số là **requests**, không phải eligible sessions.
13. Organic \(900/6000=\boxed{15,00\%}\), \(680/4000=\boxed{17,00\%}\): **+2,00pp**.
14. Paid \(300/4000=\boxed{7,50\%}\), \(640/8000=\boxed{8,00\%}\): **+0,50pp**.
15. June Organic \(6000/10000=\boxed{60,00\%}\), Paid **40,00%**; July Organic \(4000/12000\approx\boxed{33,33\%}\), Paid **66,67%**.
16. Paid có CVR thấp hơn Organic ở cả hai tháng, nhưng tỷ trọng tăng từ **40% lên 66,67%**; trung bình có trọng số toàn platform có thể đi xuống dù rate của mỗi group tăng. Đây là **composition effect**, không phải causal proof.
17. \(0,6(0,17)+0,4(0,08)=\boxed{13,40\%}\), so June 12% và July observed 11%.
18. **Within +1,40pp** khi cố định June mix; **mix −2,40pp** tại July rates; tổng **−1,00pp**.
19. Đối xứng **mix −2,20pp**, **within +1,20pp**, tổng **−1,00pp**.
20. Các phương pháp phân bổ **interaction** khác nhau: thay rates trước rồi thay mix dùng July rates cho mix effect, đối xứng lấy trung bình hai kỳ. Không được cộng các thành phần từ **hai phương pháp khác nhau**.
21. Nếu 12.000 sessions có June mix: Organic **7.200 ×17%=1.224**, Paid **4.800 ×8%=384**, tổng **1.608** mô tả; hơn observed 1.320 là **288**. **Không gọi 288 là causal lost bookings**, vì mix và rates có thể đổi khi thay traffic.
22. Chưa có bằng chứng Organic volume có thể tăng tương tự, cũng chưa có **CAC, marginal impact, saturation, supply constraints và causal attribution**. Chuẩn hóa chỉ là calculation.
23. Organic \(4000/6000-1=\boxed{-33,33\%}\); Paid \(8000/4000-1=\boxed{+100,00\%}\). Không lấy trung bình không trọng số vì quy mô khác; cộng lượng tuyệt đối **−2.000+4.000=+2.000** sessions.
24. Organic \(900/1500=\boxed{60,00\%}\) → \(680/1200\approx\boxed{56,67\%}\), giảm khoảng **3,33pp**.
25. Paid \(300/600=\boxed{50,00\%}\) → \(640/1600=\boxed{40,00\%}\), giảm **10,00pp**.
26. End-to-end CVR mỗi kênh tăng nhưng **completed/request giảm trong cả Organic và Paid**; một số bước trước request cải thiện đủ để end-to-end tăng. Không đồng nhất metrics khác mẫu số.
27. June Organic \(900(240k)=\boxed{216,0m}\), Paid \(300(140k)=\boxed{42,0m}\), tổng \(\boxed{258,0m}\) VND.
28. July Organic \(680(240k)=\boxed{163,2m}\), Paid \(640(140k)=\boxed{89,6m}\), tổng \(\boxed{252,8m}\) VND.
29. Organic **−52,8m**, Paid **+47,6m**, tổng **−5,2m**, nên \(258-52,8+47,6=\boxed{252,8m}\).
30. June \(258m/10000=\boxed{25.800}\) VND/session; July \(252,8m/12000\approx\boxed{21.066,67}\) VND/session; tương đối \((21066,67/25800)-1\approx\boxed{-18,35\%}\).
31. June \(258m/1200=\boxed{215.000}\) VND/completion; July \(252,8m/1320\approx\boxed{191.515,15}\). Đây là **contribution per attributed completion** trong scope, chưa gồm ads/fixed, không phải LTV/CAC hay lợi nhuận ròng.
32. **Chưa đủ**. Thiếu ít nhất spend Paid, causal incrementality/marginal ROAS, cấu trúc đối tượng và lifetime value/retention, saturation, cost of traffic và overlap attribution.
33. Ví dụ: “Có cần rollback? → Tổng completed tăng nhưng CVR giảm. → Trong kênh CVR tăng, mix Paid lớn hơn. → Post-request completion giảm và contribution giảm. → Kiểm tracking, post-request và cost trước quyết định có điều kiện.”
34. “**Completed tăng 10% nhưng session CVR giảm 1pp**”; “**Paid share tăng 40%→66,67% trong khi CVR theo kênh đều tốt lên**”. Hai câu đều kiểm được từ bảng.
35. **(1) Tổng và câu hỏi, (2) channel mix và within rate, (3) post-request funnel, (4) contribution bridge, (5) recommendation/owner/decision gate**.
36. “Paid share tăng” là **observed fact**; “Paid làm UX tệ” là **causal claim chưa được hỗ trợ**; “nên kiểm request reason” là **recommendation**.
37. Theo Wald/Bernoulli độc lập: \(\Delta\approx-1,00pp\) và CI minh họa **[−1,85pp;−0,15pp]**. Dữ liệu before–after chưa randomized, session có clustering, kênh/seasonality khác; CI mô tả không xác lập hiệu ứng UI.
38. **100% stacked bar** cho channel mix (kèm n theo tháng); **slope/dumbbell** cho CVR theo kênh (đơn vị %, cả hai mốc); **waterfall** cho contribution (−52,8m/+47,6m, ghi before ads).
39. Ví dụ: **status/reason code** của first requests; **payment/hold/decline logs**; **supply/partner response times**; cancellation reason; event lag/as-of và maturity; đúng channel/session source.
40. Đạt nếu mở đầu **chưa đủ cơ sở rollback chỉ từ total CVR**, sau đó nêu tổng 12%→11% với completed +10%, và phân nhóm Organic15→17/Paid7,5→8 cùng Paid share40→66,67. Tránh “UI đã cải thiện” nếu không có causal test.
41. Pause/rollback khi có **vi phạm nghiêm trọng guardrail safety/SLA** hoặc **bằng chứng đáng tin từ thí nghiệm/incident cho thấy thay đổi gây hại vượt stop rule**. Tiếp tục QA/pilot nếu data chưa mature, chỉ có before–after, hoặc chưa rõ reason codes và không có trigger an toàn.
42. Ví dụ: **unique session IDs; first valid request mapping; D0–D14 maturity; timezone; Organic/Paid attribution version; mutually exclusive channels; completeness/late events; contribution scope; correct % vs pp; source note/owner**.
43. June \(1200/30=\boxed{40,00}\) completions/ngày; July \(1320/31\approx\boxed{42,58}\) completions/ngày. Trung bình chưa nói được weekday/holiday peaks, downtime hay capacity constraints.
44. **Randomized A/B** hoặc thiết kế nhận dạng phù hợp, unit assignment, exposure, ITT, fixed outcome window, guardrails, sample-size/power, SRM và công thức xử lý interference. Before–after có campaign, channel mix, seasonality và supply thay đổi đồng thời.
45. Memo đạt nếu nêu câu hỏi rollback, count +10%/CVR −1pp, within Organic/Paid tăng, share Paid tăng, standardized 13,4% chỉ là mô tả, completed/request giảm 10pp, contribution trước ads −5,2m, missing CAC/reason/causal test, owner Data/Ops/Growth/Finance/Product và guardrail/decision gate. **Không gọi Paid gây hại hoặc UX vô tội** khi chưa có causal proof.
## 49. Checklist trước khi trình bày câu chuyện cho người ra quyết định

~~~text
1) CÂU HỎI VÀ NGƯỜI NGHE
[ ] Tôi biết ai sẽ ra quyết định: Product, Growth, Operations, Finance.
[ ] Quyết định là giữ/rollback/thử nghiệm/đổi phân bổ, không chỉ “xem report”.
[ ] Câu hỏi ban đầu được viết mà không kết luận nguyên nhân trước.
[ ] Headline chính trả lời một câu hỏi cụ thể.
[ ] Có điều kiện thay đổi quyết định, owner và kỳ kiểm lại.

2) DỮ LIỆU GỐC VÀ GRAIN
[ ] Bốn dòng đúng tháng 6/7 x Organic/Paid, hoàn toàn hư cấu.
[ ] June Organic sessions6000 detail4200 request1500 completed900.
[ ] June Paid sessions4000 detail2400 request600 completed300.
[ ] July Organic sessions4000 detail3000 request1200 completed680.
[ ] July Paid sessions8000 detail5600 request1600 completed640.
[ ] Margin per completed Organic240k, Paid140k VND.
[ ] Đơn vị là eligible sessions, không phải unique people.
[ ] Một first valid request và one first completed outcome/session.
[ ] Stage counts lồng nhau completed<=request<=detail<=eligible.
[ ] Outcome D0-D14 và as-of 2026-09-01 00:00+07.
[ ] Period cùng timezone Asia/Ho_Chi_Minh và attribution version.
[ ] Không trộn toàn bộ bookings với first-request completions.

3) TOP-LINE VÀ FUNNEL
[ ] Eligible sessions 10k -> 12k, +20%.
[ ] Detail sessions 6600 -> 8600.
[ ] Request sessions 2100 -> 2800.
[ ] Completed first-request sessions 1200 -> 1320, +10%.
[ ] CVR/session 12% -> 11%, -1pp (tương đối -8.33%).
[ ] Detail/eligible 66% -> 71.67%.
[ ] Request/detail 31.82% -> 32.56%.
[ ] Request/eligible 21% -> 23.33%.
[ ] Completed/request 57.14% -> 47.14%, -10pp.
[ ] Không viết “mọi bước tốt lên” khi stage cuối giảm.

4) SEGMENT / MIX / SIMPSON
[ ] Organic CVR 15% -> 17%, +2pp.
[ ] Paid CVR 7.5% -> 8%, +0.5pp.
[ ] June shares Organic60%, Paid40%.
[ ] July shares Organic33.33%, Paid66.67%.
[ ] July standardized at June mix = 13.4%.
[ ] Sequential within+1.4pp/mix-2.4pp = -1pp.
[ ] Symmetric mix-2.2pp/within+1.2pp = -1pp.
[ ] Không ghép hai thành phần từ hai phương pháp phân rã.
[ ] Chuẩn hóa là mô tả, KHÔNG là causal lost bookings.
[ ] Chỉ nói “phù hợp với thay đổi mix”, không “Paid gây hại”.

5) ĐÓNG GÓP / CHẤT LƯỢNG KINH TẾ
[ ] June Organic216m, Paid42m => total258m.
[ ] July Organic163.2m, Paid89.6m => total252.8m.
[ ] Bridge -52.8m+47.6m=-5.2m.
[ ] Contribution/session 25800 -> 21066.67 VND.
[ ] Contribution chỉ sau per-order costs, TRƯỚC ads/fixed.
[ ] Chưa có paid spend/CAC nên không gọi ROI/profit/LTV.
[ ] Không chuyển từ average channel CVR sang marginal ROI.

6) BIỂU ĐỒ / CÂU CHUYỆN
[ ] Slide1 nêu completed +10% và CVR -1pp.
[ ] Slide2 cho trong-channel CVR và channel mix.
[ ] Slide3 nêu request-to-completed -10pp cần kiểm.
[ ] Slide4 cho contribution bridge trước paid spend.
[ ] Slide5 có action, owner, decision gate, guardrails.
[ ] Chart dùng đúng trục, tỷ lệ, đơn vị, %/pp và denominator.
[ ] Bar tuyệt đối không cắt gốc trục y không giải thích.
[ ] Mix 100% stacked bar kèm n theo tháng, không chỉ shares.
[ ] Slope CVR ghi rõ channel labels và kỳ.
[ ] Story headline có bằng chứng ngay trên slide.
[ ] Nguồn/as-of và định nghĩa metric xuất hiện ở chỗ cần thiết.
[ ] Có appendix cho phương pháp/SQL và source reconciliation.
[ ] Một câu không được nâng hypothesis thành causal finding.
[ ] Người đọc năm slide titles vẫn theo được câu chuyện.

7) QUYẾT ĐỊNH / KIỂM CHỨNG
[ ] QA event identity, attribution, lag/maturity trước final.
[ ] Investigate request reasons, payment, supply, cancellations.
[ ] Growth/Finance kiểm paid spend, margin và incrementality.
[ ] Product dùng experiment/identification khi muốn quy UX impact.
[ ] Safety/SLA có hard guardrails, không chờ mô hình đẹp.
[ ] Có owner và review date theo SLA dữ liệu có thật.
[ ] Có quy tắc pause/rollback nếu guardrails bị vi phạm.
[ ] Nếu không đủ evidence, memo ghi rõ “chưa kết luận nhân quả”.
[ ] Lưu các giả định, source, query và slide version.
[ ] Sau hành động, đo outcome thật so với giả thuyết ban đầu.
~~~

### Ba câu tự kiểm cuối cùng

1. **Nếu người nghe chỉ đọc tiêu đề và biểu đồ đầu, họ có hiểu đúng vấn đề không?**
2. **Nếu một stakeholder muốn bác bỏ kết luận, họ có đủ mẫu số, định nghĩa, source và giả định để kiểm lại không?**
3. **Nếu tất cả số đều đúng, hành động đề xuất có hợp pháp, khả thi và có cơ chế học tiếp/rollback không?**

Trả lời “không” cho một trong ba câu nghĩa là câu chuyện **chưa đủ sẵn sàng** cho quyết định có ảnh hưởng lớn, dù dashboard hoặc mã đã chạy đúng.

## 50. Kết luận: câu chuyện có ích khi người nghe biết **làm gì tiếp và vì sao**

Một bài data storytelling có trách nhiệm **không ép dữ liệu xác nhận ý kiến ban đầu**. Nó lấy câu hỏi quyết định làm điểm xuất phát, bảo toàn định nghĩa metric và mẫu số, tìm bằng chứng trái chiều, lựa chọn một số phát hiện cốt lõi, diễn giải đúng mức độ chắc chắn, rồi chuyển thành hành động có trách nhiệm.

Trong ca giả định:

- **Phiên đủ điều kiện tăng 10.000 → 12.000 (+20%)**.
- **Lượt thuê hoàn tất được quy thuộc tăng 1.200 → 1.320 (+10%)**.
- **CVR theo phiên giảm 12% → 11% (−1pp)**, trong khi **Organic tăng 15%→17%** và **Paid tăng 7,5%→8%**.
- **Tỷ trọng Paid tăng 40%→66,67%**, một thay đổi cơ cấu đủ làm **tổng CVR giảm** dù cả hai kênh cải thiện; July CVR chuẩn hóa theo June mix là **13,4%**.
- **Request-to-completed giảm 57,14%→47,14% (−10pp)**, cần kiểm sâu trạng thái request/supply/payment và dữ liệu.
- **Contribution trước quảng cáo/fixed giảm 258,0m→252,8m (−5,2m VND)**, dù completions tăng.

**Không có dòng dữ liệu nào ở trên tự chứng minh một thay đổi UX gây ra kết quả, Paid thật sự không sinh lời, hoặc nếu đổi mix sẽ có thêm chính xác 288 completions.** Những kết luận đó cần thiết kế đo lường và phản thực (counterfactual) phù hợp — nhất là khi quyết định ảnh hưởng tới khách, đối tác và ngân sách.

**Thông điệp cuối của bài:** Một bài phân tích có thể dừng ở câu “CVR giảm 1pp”. Một câu chuyện dữ liệu tốt đi tiếp: **“CVR giảm vì tổng hợp chịu ảnh hưởng thay đổi cơ cấu; có tín hiệu suy giảm sau request và chất lượng contribution cần kiểm; chưa đủ bằng chứng quy nguyên nhân, vì thế bước tiếp theo là kiểm tracking, nguyên nhân vận hành và hiệu quả kinh tế trước khi chọn rollback, thí nghiệm hoặc thay ngân sách.”**












