# Liên kết mỗi khuyến nghị với phát hiện và bằng chứng hỗ trợ

Một đội sản phẩm thấy tỷ lệ liên hệ đủ điều kiện trên Android thấp hơn iOS và đề xuất “đưa nút Liên hệ lên đầu trang”. Đây có thể là một giả thuyết tốt, nhưng **chênh lệch giữa hai nhóm không chứng minh vị trí nút là nguyên nhân**. Một số người tham gia phỏng vấn cũng nói khó tìm nút, nhưng mẫu phỏng vấn nhỏ không cho biết bao nhiêu phần trăm người dùng gặp vấn đề. Một thử nghiệm ngẫu nhiên cho thấy tỷ lệ liên hệ ở phiên bản mới cao hơn, nhưng khoảng tin cậy còn bao gồm cả mức giảm và mức tăng đáng kể. Nếu báo cáo chỉ viết “Dữ liệu chứng minh cần đổi nút”, người ra quyết định sẽ nhận một kết luận mạnh hơn bằng chứng thực sự hỗ trợ.

Trong chương **Khuyến nghị có căn cứ** của dịch vụ **DATA_ANALYTICS**, bài này hướng dẫn tạo một đường liên kết có thể kiểm tra từ **câu hỏi kinh doanh → bằng chứng → phát hiện → khuyến nghị → quyết định → kết quả sau hành động**. Người phân tích dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết và đánh giá thử nghiệm, nhưng mục tiêu cuối cùng là giúp người ra quyết định hiểu **điều gì đã biết, điều gì chỉ là giả thuyết, lựa chọn nào hợp lý và cần đo gì tiếp theo**.

**Tất cả số liệu, tổ chức, sản phẩm, cuộc phỏng vấn và kết quả thử nghiệm trong bài là dữ liệu tổng hợp phục vụ học tập**, không phải dữ liệu hay khuyến nghị của doanh nghiệp thật. Những ví dụ phụ được ghi rõ là độc lập, không cộng vào mẫu dữ liệu chính.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **dữ kiện, chỉ số, phát hiện, diễn giải, giả thuyết, khuyến nghị và quyết định**.
2. Viết câu hỏi kinh doanh và **decision statement** trước khi chọn phân tích.
3. Liên kết từng phát hiện với nguồn, kỳ đo, mẫu số, phương pháp và giới hạn.
4. Đánh giá **độ tin cậy, tính phù hợp, độ mới, tính đại diện và khả năng tái lập** của bằng chứng.
5. Phân biệt **mô tả, tương quan, dự đoán và bằng chứng nhân quả**.
6. Không biến một phân khúc có chỉ số thấp thành kết luận về nguyên nhân.
7. Diễn giải khoảng tin cậy và kết quả A/B test đúng mức.
8. Kết hợp dữ liệu định lượng, nghiên cứu định tính và kiến thức vận hành mà không đánh đồng vai trò của chúng.
9. Viết một **finding statement** có số liệu, mẫu số, phạm vi, thời gian và giới hạn.
10. Viết một **recommendation statement** có hành động, đối tượng, lý do, mức tin cậy, chi phí và điều kiện.
11. Gắn mỗi khuyến nghị với **một hoặc nhiều finding ID** và nguồn evidence ID.
12. So sánh lựa chọn thay thế, chi phí cơ hội, rủi ro và khả năng đảo ngược.
13. Chọn hành động theo mức bằng chứng: triển khai, thử nghiệm, nghiên cứu thêm hoặc chưa hành động.
14. Dùng Python/pandas, base R và SQL để tạo bảng đối soát và truy vết.
15. Theo dõi kết quả sau triển khai mà không nhầm tương quan trước–sau với tác động nhân quả.
16. Viết decision memo có thể kiểm tra và cập nhật khi bằng chứng mới xuất hiện.

## 2. Chuỗi lập luận cần giữ nguyên

Một báo cáo có căn cứ cần giữ ranh giới giữa sáu thành phần:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Question** | Ta cần ra quyết định gì? | Có nên thay vị trí nút Liên hệ trên Android? |
| **Evidence** | Dữ liệu nào quan sát được? | Event logs 4 tuần, 12 cuộc phỏng vấn, pilot A/B |
| **Finding** | Dữ liệu cho thấy điều gì trong phạm vi đo? | Android có tỷ lệ liên hệ thấp hơn iOS trong kỳ |
| **Interpretation** | Có thể giải thích bằng cơ chế nào? | Nút khó tìm là một giả thuyết có thể kiểm tra |
| **Recommendation** | Nên làm gì, cho ai, với điều kiện nào? | Thiết kế lại prototype và chạy test đủ mẫu |
| **Decision/outcome** | Người có thẩm quyền chọn gì, kết quả ra sao? | Giữ A, thử B có kiểm soát, đo lại guardrails |

Luồng:

~~~text
Business question
      ↓
Decision & scope
      ↓
Evidence inventory
      ↓
Validated findings
      ↓
Interpretation + uncertainty
      ↓
Options & trade-offs
      ↓
Recommendation
      ↓
Decision owner approves / declines / defers
      ↓
Implementation + monitoring
      ↓
Observed outcome + post-decision review
~~~

**Không được bỏ qua bước bằng chứng và nhảy từ một biểu đồ thẳng sang một yêu cầu triển khai.** Một finding tốt có thể dẫn tới nhiều phương án; một recommendation tốt phải cho thấy vì sao phương án đó hợp lý hơn các lựa chọn khác.

## 3. Bối cảnh quyết định: nút Liên hệ trên trang chỗ ở

Một nền tảng đặt chỗ giả định muốn cải thiện việc người dùng tìm thấy thông tin liên hệ. Product owner đặt câu hỏi:

> “Có nên đưa nút Liên hệ lên vị trí nổi bật hơn trên Android để tăng tỷ lệ người dùng tạo liên hệ đủ điều kiện mà không làm tăng yêu cầu hỗ trợ hoặc thao tác nhầm?”

**Decision owner:** Product owner.  
**Population:** người dùng đủ điều kiện xem trang chi tiết chỗ ở trên ứng dụng Android.  
**Primary outcome:** tỷ lệ người dùng có ít nhất một qualified contact trong vòng 7 ngày sau khi được phân nhóm.  
**Guardrails:** tỷ lệ người dùng có ít nhất một yêu cầu hỗ trợ, lỗi kỹ thuật nghiêm trọng và sự cố giao dịch.  
**Time horizon:** 4 tuần để ra quyết định thử nghiệm/mở rộng, theo dõi outcome 7 ngày.  
**Các lựa chọn:** giữ giao diện hiện tại; thay đổi prototype rồi kiểm tra usability; chạy A/B test đủ mẫu; hoặc triển khai có giới hạn nếu đã đáp ứng các điều kiện an toàn.

Đây là một câu hỏi về **lựa chọn hành động**, không phải câu hỏi chung “Android có conversion thấp không?”. Câu hỏi đầu tiên định nghĩa cả outcome, đối tượng, guardrails và thời điểm quyết định.

### 3.1. Các giả định phải ghi rõ

- Một người dùng được tính **một lần** trong mẫu số của mỗi nhóm; không đếm sessions như unique users.
- Qualified contact được xác định theo quy tắc nghiệp vụ cố định, không thay bằng raw button click.
- A/B test gán người dùng ngẫu nhiên, assignment ổn định theo user ID và phân tích chính theo **intention-to-treat (ITT)**.
- Cửa sổ 7 ngày của từng người dùng phải hoàn tất trước khi tính outcome.
- Không có bằng chứng nào trong bài được xem là xác nhận nguyên nhân nếu thiết kế không hỗ trợ suy luận nhân quả.

## 4. Bộ bằng chứng tổng hợp

Ba nguồn evidence được tạo cho bài tập:

**E1 — Funnel analytics:** dữ liệu tổng hợp trong bốn tuần, theo nền tảng. Đơn vị là unique eligible users; các outcome được deduplicate theo user.

| Nền tảng | Eligible users | Viewed listing detail | Qualified-contact users | Booking users |
| --- | ---: | ---: | ---: | ---: |
| **Android** | **12.000** | **6.600** | **1.188** | **356** |
| **iOS** | **8.000** | **5.400** | **1.212** | **364** |
| **Tổng** | **20.000** | **12.000** | **2.400** | **720** |

**E2 — User interviews:** 12 người dùng Android được mời phỏng vấn có chủ đích. Trong số đó, 7 người nói họ khó nhận ra vị trí nút Liên hệ ở giao diện hiện tại; 5 người không nêu khó khăn này. Đây là **mẫu định tính nhỏ**, không phải mẫu ngẫu nhiên đại diện toàn bộ người dùng Android.

**E3 — Randomized pilot A/B:** 2.000 người dùng Android đủ điều kiện, chia ngẫu nhiên 1:1; mỗi nhóm có 1.000 người. Outcome được quan sát đủ 7 ngày.

| Nhóm | Assigned users | Qualified-contact users | Support-contact users |
| --- | ---: | ---: | ---: |
| **A — giao diện hiện tại** | **1.000** | **180** | **30** |
| **B — nút nổi bật hơn** | **1.000** | **205** | **42** |

Các số trong bảng E1–E3 là **dữ liệu tổng hợp có chủ ý** để minh họa cách lập luận. Không coi E1, E2 và E3 là ba bằng chứng độc lập hoàn toàn nếu chúng đo những nhóm người dùng hoặc giai đoạn có liên quan; mỗi nguồn có phạm vi và sai số riêng.

## 5. Tính các chỉ số mô tả đúng mẫu số

Từ E1:

\[
\begin{aligned}
\mathrm{DetailRate}_{Android}
&=\frac{6.600}{12.000}
=\boxed{55\%},\\
\mathrm{DetailRate}_{iOS}
&=\frac{5.400}{8.000}
=\boxed{67{,}5\%}.
\end{aligned}
\]

Qualified-contact rate trên eligible users:

\[
\begin{aligned}
\mathrm{ContactRate}_{Android}
&=\frac{1.188}{12.000}
=\boxed{9{,}9\%},\\
\mathrm{ContactRate}_{iOS}
&=\frac{1.212}{8.000}
=\boxed{15{,}15\%}.
\end{aligned}
\]

Booking rate trên eligible users:

\[
\begin{aligned}
\mathrm{BookingRate}_{Android}
&=\frac{356}{12.000}
\approx\boxed{2{,}97\%},\\
\mathrm{BookingRate}_{iOS}
&=\frac{364}{8.000}
=\boxed{4{,}55\%}.
\end{aligned}
\]

Chênh lệch contact rate iOS−Android là **5,25 điểm phần trăm**. Nhưng đây là **chênh lệch mô tả giữa hai nhóm**, không phải tác động của việc thay vị trí nút. Người dùng iOS và Android có thể khác nhau về traffic source, phiên bản ứng dụng, hành vi, loại thiết bị và đặc điểm khác.

### 5.1. Không trộn funnel stage

Qualified contacts có thể được tính:

- Trên **eligible users**: 1.188/12.000 = 9,9% ở Android.
- Trên **users viewed detail**: 1.188/6.600 = 18% ở Android.

Hai tỷ lệ đều có thể hợp lệ, nhưng trả lời câu hỏi khác nhau. Nếu mục tiêu là hiệu quả từ eligible user tới contact, dùng mẫu số eligible. Nếu mục tiêu là tỷ lệ người đã xem chi tiết rồi liên hệ, dùng viewed-detail users. Không đổi mẫu số giữa Android và iOS hoặc giữa các kỳ để tạo chênh lệch thuận lợi.

## 6. Từ con số thành finding, không thêm nguyên nhân chưa đo

Một finding cần tối thiểu:

1. **Scope:** population, platform, region, channel hoặc segment.
2. **Time window:** ngày bắt đầu/kết thúc và timezone nếu liên quan.
3. **Metric contract:** numerator, denominator, grain và event definition.
4. **Observed result:** số đếm, tỷ lệ, chênh lệch và uncertainty phù hợp.
5. **Source:** evidence ID, dataset/version hoặc đường truy vấn có thể truy vết.
6. **Limitation:** missingness, selection bias, confounding, sample size hoặc độ mới.

Ví dụ:

> **F1 — Funnel difference:** Trong bộ dữ liệu tổng hợp bốn tuần, Android có qualified-contact rate **1.188/12.000 = 9,9%**, còn iOS **1.212/8.000 = 15,15%**; chênh lệch mô tả **5,25pp**. Nguồn E1, grain unique eligible users. Phân tích này không kiểm soát các khác biệt về traffic mix, thiết bị hoặc hành vi, nên **không xác định nguyên nhân**.

Một câu yếu:

> “Android conversion thấp vì nút Liên hệ khó nhìn.”

Câu này đưa **nguyên nhân** vào finding mà E1 không đo. E2 gợi ý giả thuyết về khả năng tìm thấy nút, nhưng cũng chưa chứng minh nguyên nhân cho toàn bộ chênh lệch.

## 7. Bằng chứng định tính hỗ trợ cơ chế, không ước lượng prevalence

E2 cho thấy **7/12 người được phỏng vấn** nói khó nhận ra nút. Có thể viết:

> **F2 — Usability signal:** Trong 12 cuộc phỏng vấn có chủ đích với người dùng Android, 7 người mô tả khó nhận ra nút Liên hệ. Các phản hồi cung cấp tín hiệu về khả năng tìm thấy CTA và gợi ý kiểm tra bằng usability task hoặc experiment. Mẫu phỏng vấn không đại diện thống kê cho toàn bộ người dùng.

Không viết:

> “58,3% người dùng Android không tìm được nút.”

7/12 = 58,3% chỉ là tỷ lệ **trong mẫu phỏng vấn đã tuyển**, không phải ước lượng prevalence trong population. Tuyển người tham gia có chủ đích hữu ích để khám phá cơ chế, ngôn ngữ và trải nghiệm, nhưng không tạo xác suất chọn mẫu đã biết.

### 7.1. Trích dẫn qualitative cần bảo toàn ngữ cảnh

Khi dùng lời người tham gia:

- Nêu mã participant đã ẩn danh và tiêu chí tuyển, không đưa thông tin nhận dạng.
- Giữ ngữ cảnh câu hỏi và tình huống; không cắt một câu để biến thành endorsement.
- Phân biệt **quote**, **researcher interpretation** và **theme**.
- Tìm cả phản hồi trái chiều/negative cases, không chỉ quote ủng hộ đề xuất.
- Không suy prevalence từ số lần một theme xuất hiện nếu quy trình mã hóa không hỗ trợ.

Một finding định tính tốt cho biết **ai đã trải nghiệm gì trong tình huống nào**, không giả vờ thay thế một khảo sát đại diện.

## 8. Kết quả A/B pilot: hiệu ứng ước lượng và bất định

Từ E3:

\[
\begin{aligned}
\hat p_A&=\frac{180}{1.000}=\boxed{18\%},\\
\hat p_B&=\frac{205}{1.000}=\boxed{20{,}5\%},\\
\widehat\Delta_{B-A}
&=20{,}5\%-18\%
=\boxed{+2{,}5pp}.
\end{aligned}
\]

Relative lift theo baseline A:

\[
\frac{20{,}5\%-18\%}{18\%}
=\boxed{13{,}89\%}.
\]

Đừng gọi +2,5pp là “tăng 2,5% tương đối”. **Điểm phần trăm** và **phần trăm tương đối** có mẫu so sánh khác nhau.

Sai số chuẩn Wald xấp xỉ cho hai tỷ lệ độc lập:

\[
SE(\widehat\Delta)
=\sqrt{
\frac{0{,}18(1-0{,}18)}{1.000}
+\frac{0{,}205(1-0{,}205)}{1.000}
}
\approx\boxed{0{,}01762}.
\]

Khoảng tin cậy Wald 95%:

\[
\begin{aligned}
0{,}025\pm1{,}96(0{,}01762)
&\approx0{,}025\pm0{,}03454\\
&=\boxed{[-0{,}0095;\ 0{,}0595]}.
\end{aligned}
\]

Tương đương **−0,95pp tới +5,95pp**. Khoảng này bao gồm 0, nên pilot chưa cung cấp bằng chứng đủ chính xác để khẳng định nút B làm tăng qualified-contact rate ở population theo tiêu chuẩn hai phía 5% này. Kết quả cũng **không chứng minh hai phiên bản tương đương**; khoảng còn chứa cả tác động âm và dương.

### 8.1. Guardrail support contact

\[
\begin{aligned}
\hat q_A&=30/1.000=3\%,\\
\hat q_B&=42/1.000=4{,}2\%,\\
\widehat\Delta_{support}&=\boxed{+1{,}2pp}.
\end{aligned}
\]

Sai số chuẩn Wald:

\[
SE_S=\sqrt{
\frac{0{,}03(0{,}97)}{1.000}
+\frac{0{,}042(0{,}958)}{1.000}
}
\approx0{,}00833.
\]

Khoảng Wald 95%:

\[
0{,}012\pm1{,}96(0{,}00833)
\approx\boxed{[-0{,}0043;\ 0{,}0283]},
\]

tức **−0,43pp tới +2,83pp**. Điểm ước lượng support tăng, nhưng khoảng vẫn chứa 0 và có thể chứa mức tăng đáng kể. Cần xem severity, nguyên nhân ticket, mẫu số và guardrail đã định trước; không thể kết luận “không có harm” chỉ vì CI chứa 0.

### 8.2. Kết quả pilot có thể hỗ trợ điều gì?

- **Có thể hỗ trợ:** B đáng được nghiên cứu tiếp; metric/assignment có thể kiểm tra; cần điều tra tín hiệu support tăng.
- **Chưa hỗ trợ:** tuyên bố hiệu quả conversion dương đã được chứng minh; mở 100% chỉ dựa trên point estimate; kết luận support chắc chắn an toàn.
- **Cần thêm:** sample đủ precision theo minimum practical effect, xác minh guardrail, kiểm tra segment quan trọng và giữ holdout theo thiết kế.

## 9. Bằng chứng có nhiều mức chất lượng, không phải một bảng xếp hạng cứng

Không có một “thang chứng cứ” áp dụng giống nhau cho mọi câu hỏi. Một thử nghiệm ngẫu nhiên có thể phù hợp cho causal effect, nhưng không tự trả lời trải nghiệm accessibility; một nghiên cứu phỏng vấn có thể khám phá cơ chế, nhưng không ước lượng prevalence. Đánh giá evidence theo **fit-for-purpose**:

| Chiều | Câu hỏi | Ví dụ kiểm tra |
| --- | --- | --- |
| **Relevance** | Bằng chứng có trả lời đúng câu hỏi không? | Click có đại diện qualified contact không? |
| **Validity** | Đo có đúng khái niệm không? | Có dedup theo user/attempt không? |
| **Reliability** | Kết quả có ổn định khi lặp/quy trình thay đổi nhỏ? | Event logging có đối soát không? |
| **Representativeness** | Mẫu có phù hợp population không? | Phỏng vấn tuyển có chủ đích hay random sample? |
| **Recency** | Bằng chứng còn phù hợp hiện tại không? | App version/flow đã đổi chưa? |
| **Precision** | Mức bất định định lượng thế nào? | CI, sample size, missing coverage |
| **Independence** | Nguồn có phụ thuộc cùng pipeline/selection không? | Dashboard và report cùng dùng một bảng lỗi? |
| **Reproducibility** | Người khác có thể tái lập? | Query, code, version, as-of, assumptions |
| **Decision relevance** | Evidence có thể thay đổi lựa chọn không? | Có phân biệt rollout và test thêm? |

Một nguồn có nhiều dòng dữ liệu không tự đáng tin hơn một nghiên cứu nhỏ có thiết kế tốt. Ngược lại, một thử nghiệm ngẫu nhiên không tự có giá trị nếu randomization hỏng, outcome bị mất hoặc intervention không đúng phiên bản được định nghĩa.

## 10. Evidence ledger: ghi nguồn trước khi viết kết luận

Một **evidence ledger** là danh mục nguồn bằng chứng, định nghĩa, phạm vi và hạn chế. Nó giúp người đọc biết finding được tạo ra từ đâu và có thể kiểm tra lại.

| Evidence ID | Nguồn | Phạm vi | Phương pháp | Có thể hỗ trợ | Giới hạn chính |
| --- | --- | --- | --- | --- | --- |
| **E1** | Event/funnel aggregates | Android/iOS, 4 tuần tổng hợp | Descriptive rates | Chênh lệch funnel theo platform | Confounding, event definitions, sample selection |
| **E2** | 12 phỏng vấn Android | 12 participant tuyển có chủ đích | Thematic/usability synthesis | Cơ chế khó tìm nút, giả thuyết UX | Không đại diện prevalence |
| **E3** | Randomized A/B pilot | Android, 1.000 A và 1.000 B | ITT, binary 7-day outcomes | Ước lượng hiệu ứng B so A trong pilot | CI rộng, sample nhỏ cho hiệu ứng vừa |

Các trường nên có trong evidence ledger:

- `evidence_id`, title, owner và ngày tạo.
- Source table/file/query hoặc research protocol.
- Population, inclusion/exclusion, grain và kỳ quan sát.
- Metric definition, numerator/denominator, units.
- Data version, as-of timestamp, timezone và code/analysis version.
- Method, assumptions, missingness và quality checks.
- Findings được hỗ trợ và claims **không** được hỗ trợ.
- Access classification, retention và link tới dữ liệu đã phân quyền.

**Không** chỉ ghi “Google Analytics” hay “khảo sát khách hàng”. Tên hệ thống không cho biết dataset nào, thời điểm nào, metric nào và ai đã kiểm tra.

## 11. Finding register: phát hiện có ID và phạm vi

Từ E1–E3, có thể lập một finding register:

| Finding ID | Phát hiện | Evidence | Confidence/strength | Không được suy |
| --- | --- | --- | --- | --- |
| **F1** | Android qualified-contact rate 9,9%, iOS 15,15%, chênh mô tả +5,25pp cho iOS | E1 | Mô tả; độ chính xác của bảng đã biết trong ví dụ | Không chứng minh platform gây ra chênh lệch |
| **F2** | 7/12 interviewees Android mô tả khó nhận ra nút | E2 | Tín hiệu định tính, gợi ý cơ chế | Không suy 58,3% toàn bộ người dùng gặp khó |
| **F3** | Pilot B 20,5%, A 18%, estimate +2,5pp; CI 95% Wald −0,95pp đến +5,95pp | E3 | Randomized pilot; estimate chưa chính xác | Không kết luận B chắc chắn tốt hơn |
| **F4** | Support users B 4,2%, A 3,0%, estimate +1,2pp; CI −0,43pp đến +2,83pp | E3 | Guardrail signal cần theo dõi | Không kết luận support chắc chắn không tăng |

Một finding tốt có thể bị **bác bỏ hoặc cập nhật** khi nguồn mới xuất hiện. Không sửa nội dung cũ mà không ghi version; lưu **finding status** như `DRAFT`, `VALIDATED`, `SUPERSEDED` hoặc `REJECTED` cùng lý do.

### 11.1. Finding statement có cấu trúc

Mẫu:

> Trong **[population/scope]**, trong **[time window]**, **[metric]** đạt **[numerator/denominator/value]** so với **[comparison]**, theo **[source/method]**. Kết quả hỗ trợ **[claim type]** trong phạm vi **[boundary]**. Các giới hạn chính là **[limitations]**.

Không viết finding theo kiểu “Android kém hơn”, “nút khó dùng”, “B thành công”. Đó là các nhãn đánh giá không chỉ rõ metric, evidence và giới hạn.

## 12. Traceability matrix: từ khuyến nghị ngược về nguồn

Một bảng truy vết tối thiểu:

| Recommendation | Finding IDs | Evidence IDs | Mức hỗ trợ | Điều kiện/giới hạn |
| --- | --- | --- | --- | --- |
| **R1:** Không rollout B 100% chỉ từ pilot hiện tại; thiết kế test đủ precision sau QA | F3, F4 | E3 | Hỗ trợ mạnh cho việc **chưa đủ chắc chắn**; không chứng minh B vô hiệu | Kiểm tra power, sample, outcome maturity, guardrail |
| **R2:** Chạy usability task/prototype Android để kiểm tra discoverability | F1, F2 | E1, E2 | Hỗ trợ giả thuyết cần nghiên cứu | Tuyển mẫu đa dạng; không suy prevalence từ 12 người |
| **R3:** Kiểm tra funnel events và segmentation trước khi đổi UI | F1, F3 | E1, E3 | Hỗ trợ nhu cầu xác minh/giảm confounding | Event definitions và assignment QA |
| **R4:** Theo dõi support-contact rate trong mọi lần thử tiếp theo | F4 | E3 | Tín hiệu guardrail tăng trong pilot | Predefine threshold và severity, không p-hack |

**R1 là khuyến nghị về quản trị bất định**, không phải khẳng định B không có tác động. **R2/R3 là các bước học thêm**, không phải bằng chứng nguyên nhân đã xác nhận. R4 được hỗ trợ bởi một guardrail có estimate tăng, dù CI còn rộng.

### 12.1. Không có finding nào? Không nên có recommendation nhân quả

Nếu một khuyến nghị không truy được về finding hoặc nguồn evidence, hãy hỏi:

- Đây có phải là yêu cầu bắt buộc từ pháp lý/an toàn/contract không?
- Đây có phải là một **judgment/strategy choice** được decision owner nêu rõ?
- Đây là best practice/kiến thức chuyên gia ngoài dữ liệu nghiên cứu hiện tại?
- Có một giả định chưa đo đang được coi như sự thật?

Các lý do khác ngoài data findings vẫn có thể hợp lệ, nhưng phải ghi đúng nguồn. **Không bịa finding để hợp thức hóa một quyết định đã có sẵn.**

## 13. Claim ladder: loại tuyên bố phải khớp thiết kế

| Loại claim | Ví dụ | Bằng chứng phù hợp | Ngôn ngữ |
| --- | --- | --- | --- |
| **Descriptive** | Android contact rate 9,9% trong 4 tuần | Dataset có định nghĩa/coverage đúng | “Quan sát được”, “trong mẫu/kỳ này” |
| **Comparative** | Android thấp hơn iOS 5,25pp | Hai nhóm metric/denominator tương thích | “Chênh lệch mô tả” |
| **Associational** | Version app cũ đi cùng tỷ lệ thấp hơn | Phân tích association, confounders | “Có liên quan”, không phải “gây ra” |
| **Predictive** | Model dự báo nhóm có nguy cơ drop | Holdout, calibration, performance | “Dự báo”, không tự giải thích nguyên nhân |
| **Causal** | B làm tăng qualified-contact rate | Randomization/identification assumptions | “Ước lượng tác động” với CI và assumptions |
| **Normative/decision** | Nên thử tiếp trước rollout | Findings + objectives + constraints + trade-offs | “Khuyến nghị có điều kiện” |

E1 hỗ trợ descriptive/comparative. E2 hỗ trợ qualitative mechanism exploration. E3 được randomize nên có thể hỗ trợ causal estimation **nếu** randomization, consistency, no interference, outcome tracking và analysis assumptions hợp lệ; trong ví dụ, estimate **chưa chính xác**, nên không đủ khẳng định tác động dương.

### 13.1. Không gọi “không có ý nghĩa thống kê” là “không có tác động”

Nếu CI bao gồm 0, có thể nói **chưa đủ bằng chứng để loại trừ không có khác biệt theo test đã chọn**. Không thể tự nói:

- B chắc chắn không tác động.
- A và B tương đương.
- B vô dụng.
- Pilot đã chứng minh không có harm.

Muốn kết luận **equivalence/non-inferiority**, cần biên thực tiễn định trước, thiết kế/cỡ mẫu phù hợp và kiểm định/CI theo đúng mục tiêu. Một thử nghiệm thiếu power không chứng minh hai phương án giống nhau.

## 14. Causal reasoning: vì sao E1 không chứng minh vị trí nút là nguyên nhân?

Platform không được gán ngẫu nhiên trong E1. Những người chọn Android có thể khác iOS về:

- Nguồn traffic, chiến dịch, địa lý và thời gian sử dụng.
- Model thiết bị, phiên bản OS/app, tốc độ mạng.
- Hành vi tìm kiếm, loại chỗ ở, ý định đặt chỗ.
- Tình trạng tài khoản, phương thức thanh toán, trải nghiệm trước.
- Tỷ lệ eligible/returning users và cách tracking.

Các yếu tố này có thể ảnh hưởng cả platform composition và qualified contact. Vì vậy chênh lệch E1 không xác định tác động của **nút Liên hệ**.

### 14.1. DAG đơn giản

~~~mermaid
flowchart LR
  U[User intent / traffic mix] --> P[Platform]
  U --> Y[Qualified contact]
  V[App version / device] --> P
  V --> Y
  P --> X[UI exposure / CTA placement]
  X --> Y
~~~

Đây chỉ là sơ đồ giả thuyết. Nếu muốn xác định causal effect của CTA placement, ngẫu nhiên hóa phiên bản UI trong nhóm Android đủ điều kiện có thể loại bỏ confounding ở mức assignment (với các giả định thực nghiệm phù hợp). Nhưng E3 cũng cần kiểm tra **assignment, contamination, missing outcomes, treatment consistency và guardrails**.

### 14.2. Causal claim vẫn cần phạm vi

Ngay cả khi A/B hợp lệ, causal estimate áp dụng cho:

- Population đủ điều kiện đã tham gia experiment.
- Version/UI và thời gian thử nghiệm cụ thể.
- Outcome definition và cửa sổ 7 ngày đã định nghĩa.
- Chính sách gán treatment, không nhất thiết là hiệu ứng của “đã nhìn thấy nút” trên từng cá nhân.

Không tự suy rộng từ Android 1.000 người/nhóm sang iOS, mọi quốc gia, mùa cao điểm hoặc retention 90 ngày.

## 15. Triangulation: kết hợp nguồn nhưng không nhân đôi cùng một sự thật

Ba nguồn E1–E3 có thể bổ sung nhau:

- E1 cho thấy **where**: chênh lệch funnel theo platform trong kỳ.
- E2 gợi ý **what users experienced**: một số người phỏng vấn khó tìm CTA.
- E3 kiểm tra **whether a specific change may affect the outcome** trong nhóm Android được randomize.

Sự phù hợp giữa ba nguồn làm giả thuyết **đáng nghiên cứu hơn**, nhưng không được nói “ba nguồn xác nhận độc lập 3 lần” nếu E2 participants cũng xuất hiện trong E1 hoặc E3, hoặc các nguồn chia sẻ cùng event pipeline.

### 15.1. Bảng triangulation

| Giả thuyết | E1 | E2 | E3 | Đánh giá hiện tại |
| --- | --- | --- | --- | --- |
| **H1:** discoverability là một trở ngại trên Android | Funnel Android thấp hơn, nhưng không chỉ ra nguyên nhân | 7/12 interviewees nêu khó tìm | B có point estimate cao hơn nhưng CI rộng | **Plausible, chưa xác nhận** |
| **H2:** CTA B tăng qualified contacts | E1 không so treatment | E2 không ước lượng causal effect | +2,5pp estimate; CI −0,95pp đến +5,95pp | **Inconclusive** |
| **H3:** B không làm tăng support contacts | E1 không trả lời | E2 không đo guardrail | +1,2pp estimate; CI −0,43pp đến +2,83pp | **Chưa đủ bằng chứng an toàn** |

Triangulation tốt giữ **vai trò khác nhau** của từng nguồn, không cộng số lượng nguồn thành một “confidence score” giả.

## 16. Từ finding sang recommendation: mẫu câu

Một recommendation có thể kiểm tra:

> **Khuyến nghị [R-ID]:** Thực hiện **[hành động cụ thể]** cho **[population/scope]** trong **[time horizon]**, vì **[finding IDs]** được hỗ trợ bởi **[evidence IDs]** cho thấy **[kết quả trong phạm vi]**. Mức tin cậy/độ chắc chắn là **[mô tả]**; các giới hạn chính là **[limitations]**. Triển khai khi **[preconditions/guardrails]** thỏa mãn; dừng/đánh giá lại nếu **[trigger]**. Owner **[role]** chịu trách nhiệm; thành công được đo bằng **[metric, denominator, window]**.

Ví dụ R1:

> **R1 — Chưa mở rộng B lên 100%:** Giữ giao diện hiện tại trong khi hoàn tất QA và chuẩn bị một thử nghiệm có cỡ mẫu phù hợp cho Android. F3/E3 cho point estimate qualified contact +2,5pp nhưng CI Wald 95% còn từ −0,95pp đến +5,95pp; F4/E3 có support estimate +1,2pp với khoảng bất định rộng. Đây là khuyến nghị **quản trị bất định**, không phải kết luận B vô hiệu. Product owner chỉ phê duyệt rollout sau khi outcome maturity, experiment integrity và guardrail criteria được xác nhận.

Ví dụ R2:

> **R2 — Kiểm tra discoverability:** Thực hiện usability task với người dùng Android ở các nhóm thiết bị/kinh nghiệm khác nhau, dùng prototype của vị trí CTA thay thế. F1/E1 xác định bước funnel cần khám phá; F2/E2 gợi ý khó tìm nút ở một phần mẫu phỏng vấn. Không dùng 7/12 làm tỷ lệ prevalence; mục tiêu của nghiên cứu tiếp theo là xác định **cơ chế, điều kiện và lỗi UX cụ thể** trước khi chốt thiết kế.

## 17. Khuyến nghị không phải một danh sách mệnh lệnh

Một báo cáo tốt thường trình bày **lựa chọn thay thế**:

| Option | Mô tả | Evidence fit | Chi phí/rủi ro | Khi nào chọn |
| --- | --- | --- | --- | --- |
| **A. Giữ hiện trạng** | Không thay UI, tiếp tục theo dõi | Hợp lý nếu pilot chưa đủ chắc | Opportunity cost nếu B thực sự có ích | Khi risk/uncertainty chưa được giải quyết |
| **B. Usability research/prototype** | Kiểm tra khả năng tìm nút trước khi sửa | Phù hợp với E2 signal | Tốn thời gian nghiên cứu; chưa ước lượng causal lift | Khi cần xác định cơ chế |
| **C. Powered A/B** | Test B với sample/guardrails định trước | Phù hợp để estimate causal effect | Traffic/time/operational cost | Khi hypothesis và risk budget rõ |
| **D. Full rollout** | Áp dụng B cho mọi Android user | Evidence hiện tại chưa đủ hỗ trợ | Blast radius lớn, khó rollback trải nghiệm | Chỉ sau khi điều kiện bằng chứng/safety đạt |

Đừng chỉ nêu phương án ưa thích rồi bỏ qua lựa chọn “không làm”. **Giữ hiện trạng** cũng là một quyết định có chi phí cơ hội; cần nêu điều gì sẽ tiếp tục được theo dõi và thời điểm xem lại.

## 18. Từ bằng chứng tới hành động theo mức độ chắc chắn

Một ma trận hướng dẫn:

| Evidence state | Tác động nếu sai | Hành động thường hợp lý |
| --- | --- | --- |
| Mạnh, lặp lại, trực tiếp phù hợp; risk thấp | Thấp | Có thể triển khai có giám sát |
| Tín hiệu tốt nhưng estimate còn rộng | Thấp và có thể đảo ngược | Pilot/test thêm, giới hạn blast radius |
| Bằng chứng mô tả hoặc định tính về cơ chế | Trung bình | Prototype/usability/research bổ sung |
| Nguồn thiếu hoặc metric không hợp lệ | Bất kỳ mức nào | Sửa data/định nghĩa trước khi kết luận |
| Evidence trái chiều, impact lớn | Cao | Hold/escalate, review alternatives và risk controls |
| Hard safety/legal/privacy constraint bị vi phạm | Rất cao | Dừng hoặc không triển khai; không dùng ROI để bù |

Đây là **decision aid**, không phải thuật toán tự động phê duyệt. Người có thẩm quyền phải xác định risk tolerance, nghĩa vụ và mức bằng chứng chấp nhận được.

### 18.1. “Chưa biết” là một kết quả hợp lệ

Khi E3 có CI rộng, recommendation có thể là **chưa mở rộng, cần test thêm**. Khi source chưa đủ, recommendation có thể là **không dùng số liệu đó để ra quyết định, khôi phục pipeline trước**. Một báo cáo trung thực không bắt buộc phải có kết luận “làm ngay”; giá trị của phân tích là giúp tránh quyết định vượt quá bằng chứng.

## 19. Ưu tiên khuyến nghị: impact, effort, confidence và reversibility

Một danh sách recommendation thường có nhiều hơn một hành động. Có thể đánh giá từng phương án theo:

- **Impact:** nếu thành công, giá trị đối với người dùng/kinh doanh lớn đến đâu?
- **Evidence strength:** bằng chứng trực tiếp, đáng tin và phù hợp tới đâu?
- **Effort/cost:** nguồn lực, thời gian, chi phí vận hành và opportunity cost.
- **Risk:** hậu quả nếu giả thuyết sai, bao gồm harm không thể quy đổi tiền.
- **Reversibility:** có thể giới hạn phạm vi và quay lại trạng thái an toàn không?
- **Time to learn:** khi nào có bằng chứng đủ để cập nhật quyết định?

| Recommendation | Impact potential | Evidence | Effort | Risk/reversibility | Thứ tự đề xuất |
| --- | --- | --- | --- | --- | --- |
| **R1 — QA và thiết kế powered test** | Cao nếu quyết định rollout có giá trị lớn | E3 chưa precision; cần bổ sung | Trung bình/cao | Thấp hơn nếu giữ A, thử có giới hạn | **Ưu tiên trước rollout** |
| **R2 — Usability prototype/task** | Trung bình/cao nếu discoverability thật là vấn đề | E2 gợi ý; E1 xác định funnel | Thấp/trung bình | Có thể đảo ngược, blast radius nhỏ | **Học nhanh song song** |
| **R3 — Instrumentation/funnel audit** | Cao cho chất lượng quyết định | E1/E3 cần metric integrity | Trung bình | Giảm rủi ro đo sai | **Điều kiện bắt buộc** |
| **R4 — Theo dõi support guardrail** | Cao để tránh tác động phụ không được phát hiện | F4/E3 cho estimate tăng nhưng CI rộng | Thấp/trung bình | Cần taxonomy, threshold và owner rõ | **Bắt buộc trong mọi test tiếp theo** |

### 19.1. Không biến score ưu tiên thành sự thật khách quan

Có thể dùng ma trận 1–5 để hỗ trợ workshop, nhưng không nên nhân các điểm thành một con số duy nhất rồi nói “R4 đạt 87,2 điểm nên phải làm”. Trọng số và điểm impact/confidence thường là **judgment**. Hãy lưu:

- Ai chấm và theo tiêu chí nào.
- Bằng chứng nào hỗ trợ từng điểm.
- Mức bất định và các hard constraints.
- Điều gì làm thứ tự ưu tiên thay đổi.

Một rủi ro pháp lý/an toàn bắt buộc có thể **loại phương án** trước khi xếp điểm ROI.

## 20. Đưa chi phí và lợi ích vào recommendation

Khuyến nghị phải làm rõ **đầu ra được kỳ vọng**, không mặc định mỗi contact là doanh thu. Trong ví dụ, ta chưa có dữ liệu về doanh thu hoặc giá trị downstream của một qualified contact. Vì vậy không thể nói B tạo thêm booking hay tăng revenue chỉ từ E3.

Một mô hình business case chỉ nên xuất hiện khi có các thành phần đo được hoặc được ghi rõ là assumption:

\[
\mathrm{NetValue}
=\mathrm{IncrementalBenefit}
-\mathrm{ImplementationCost}
-\mathrm{OperatingCost}
-\mathrm{ExpectedHarmCost}.
\]

Nếu giá trị một contact chưa được xác minh, hãy đưa **scenario range**:

| Giả định | Conservative | Central | Optimistic |
| --- | ---: | ---: | ---: |
| Qualified contact value | 0 VND | 20.000 VND | 50.000 VND |
| Extra support cost/user | 15.000 VND | 10.000 VND | 5.000 VND |
| Incremental contacts/week | 0 | 250 | 500 |
| Incremental support users/week | 120 | 120 | 120 |

Đây là **bảng giả định độc lập để học cách trình bày kịch bản**, không phải kết quả E3 và không được gắn cho A/B. Nếu dùng để ra quyết định, phải ghi nguồn ước lượng, horizon, discounting, overlap, cost per user và uncertainty.

### 20.1. Không double count

Ví dụ một qualified contact dẫn tới booking. Nếu mô hình đã dùng **gross margin per booking** làm benefit, không cộng thêm **value per qualified contact** nếu hai giá trị đại diện cùng một chuỗi doanh thu. Tương tự, support cost/user không nhất thiết bằng cost/ticket; một người có thể mở nhiều tickets. Đơn vị của benefit/cost phải khớp **unit và denominator**.

### 20.2. Chi phí cơ hội của không hành động

Giữ A có thể trì hoãn một cải thiện thật nếu B có lợi. Nhưng cũng có thể tránh một rollout có guardrail chưa rõ. Ghi cả:

- Giá trị có thể bỏ lỡ nếu không triển khai.
- Rủi ro/chi phí nếu triển khai quá sớm.
- Chi phí để thu thập thêm bằng chứng.
- Giá trị của việc chờ thêm nếu có deadline/seasonality.

Đừng giả định “không làm” có cost bằng 0, hoặc “làm” luôn tạo benefit dương.

## 21. Mức tin cậy: mô tả điều gì làm bằng chứng mạnh hoặc yếu

Có thể dùng nhãn định tính nếu tiêu chí được công bố:

| Mức | Đặc điểm | Cách diễn đạt |
| --- | --- | --- |
| **Strong for stated claim** | Nguồn phù hợp, thiết kế tốt, kết quả nhất quán, uncertainty chấp nhận được, limitations nhỏ | “Bằng chứng hỗ trợ mạnh cho claim trong phạm vi…” |
| **Moderate** | Thiết kế phù hợp nhưng còn giới hạn về mẫu, precision, coverage hoặc replication | “Bằng chứng gợi ý…, cần xác minh…” |
| **Limited** | Mô tả, định tính, mẫu nhỏ hoặc nhiều confounders | “Tín hiệu ban đầu/giả thuyết cần kiểm tra…” |
| **Insufficient** | Data quality/definition/design không cho phép trả lời câu hỏi | “Chưa đủ căn cứ để kết luận…” |

Đây không phải một grading rubric phổ quát. Một nguồn có thể **strong cho descriptive claim** nhưng **insufficient cho causal claim**. E1 có thể strong cho phép tính tỷ lệ trong bảng tổng hợp nếu dữ liệu đúng, nhưng không hỗ trợ mạnh cho câu “CTA gây ra chênh lệch Android/iOS”.

### 21.1. Confidence không phải một con số tự chọn

Tránh câu “độ tin cậy 90%” nếu không có mô hình/calibration cụ thể. Cần phân biệt:

- **Confidence interval:** thuộc tính của phương pháp lấy mẫu và ước lượng theo repeated-sampling interpretation.
- **Posterior probability:** phụ thuộc likelihood và prior trong Bayesian model.
- **Evidence strength:** đánh giá chất lượng/fit-for-purpose của nguồn.
- **Decision confidence:** mức sẵn sàng hành động của decision owner, có thể còn phụ thuộc risk tolerance.

Các khái niệm này không thể thay thế cho nhau.

## 22. Viết ngôn ngữ phù hợp với mức bằng chứng

| Khi evidence cho thấy | Nên viết | Tránh viết |
| --- | --- | --- |
| Descriptive difference | “Trong 4 tuần, Android có rate 9,9%, iOS 15,15%.” | “Android làm giảm conversion.” |
| Interview themes | “7/12 người tham gia mô tả khó tìm CTA.” | “58,3% khách hàng không tìm thấy nút.” |
| CI crosses zero | “Estimate +2,5pp; CI còn tương thích với giảm và tăng.” | “B tăng conversion 13,9% chắc chắn.” |
| Source incomplete | “Outcome chưa xác định; cần chờ nguồn.” | “Không có lead.” |
| Prediction | “Model dự báo nguy cơ cao hơn trong holdout.” | “Đã xác định nguyên nhân.” |
| A/B valid, CI precise | “Ước lượng causal effect trong population/time window đã thử.” | “Mọi platform/thời điểm sẽ tăng tương tự.” |

Một câu nên có đủ **động từ đúng cấp độ**: quan sát, gợi ý, liên quan, dự báo, ước lượng tác động, hỗ trợ quyết định. Chọn động từ mạnh hơn dữ liệu là cách phổ biến khiến một recommendation nghe thuyết phục nhưng không đáng tin.

## 23. Giới hạn và bất định phải đi cùng finding

Các nhóm giới hạn thường gặp:

- **Sampling:** người tham gia không đại diện, self-selection, nonresponse.
- **Measurement:** event thiếu/trùng, định nghĩa qualified thay đổi, sai timezone.
- **Confounding:** platform/segment khác nhau ở nhiều yếu tố.
- **Statistical:** sample nhỏ, CI rộng, multiple comparisons, low power.
- **Temporal:** app version, campaign, seasonality hoặc behavior thay đổi.
- **External validity:** kết quả Android không tự áp dụng iOS; pilot không tự áp dụng toàn traffic.
- **Operational:** rollout, logging và support capacity khác điều kiện thử.
- **Economic:** benefit/cost là giả định, chưa có downstream value.

Không cần chép một danh sách chung vào mọi finding. Chọn **giới hạn có khả năng thay đổi kết luận hoặc lựa chọn**. Nếu giới hạn chỉ ảnh hưởng câu hỏi phụ, ghi ở phần limitations chung.

### 23.1. Sensitivity analysis

Một recommendation tốt nêu **điều gì khiến nó đổi**:

| Nếu phát hiện thêm… | Điều chỉnh khuyến nghị |
| --- | --- |
| A/B sample mới cho CI hẹp và effect vượt practical threshold, guardrails đạt | Cân nhắc staged rollout |
| Usability test cho thấy người dùng vẫn không tìm thấy nút ở B | Thiết kế lại prototype; không chỉ tăng traffic |
| Support tickets tăng có mức độ nghiêm trọng cao | Hold/rollback và điều tra guardrail |
| Event QA phát hiện Android missing contact events | Sửa measurement, tính lại finding trước |
| Hiệu ứng chỉ xuất hiện ở một app version | Giới hạn scope và thử nghiệm tương tác/version |
| Giá trị qualified contact thấp hơn giả định | Tính lại business case/break-even |

Sensitivity không phải dự báo chắc chắn. Nó là cách nêu **điều kiện thay đổi lựa chọn** trước khi kết quả mới xuất hiện.

## 24. Kế hoạch kiểm chứng recommendation

Mỗi recommendation cần một **learning plan**:

| Trường | Kế hoạch thử nghiệm tiếp theo (R1, liên kết R4) |
| --- | --- |
| **Hypothesis** | B cải thiện discoverability và có thể tăng qualified contacts |
| **Population** | Android users đủ điều kiện |
| **Intervention** | Vị trí CTA B đã khóa version |
| **Primary metric** | ITT qualified-contact users / assigned eligible users trong 7 ngày |
| **Guardrails** | Support-contact users, crash/error, transaction/privacy issues |
| **Randomization unit** | User ID ổn định |
| **Analysis** | Risk difference B−A, CI, pre-specified subgroup |
| **Power/sample plan** | Chọn theo minimum practical effect và alpha/power trước thử |
| **Data readiness** | Assignment/exposure/outcome coverage và maturity đã xác minh |
| **Stop rule** | Hard safety trigger ngay; business decision theo checkpoint định trước |
| **Decision date** | Sau khi cohort hoàn tất 7 ngày và nguồn chốt |
| **Owner** | Product owner + experiment/data owner |

### 24.1. Chọn minimum practical effect

Đừng chọn cỡ mẫu chỉ vì muốn p-value nhỏ hơn 0,05. Hãy xác định **minimum practically important effect (MPE)**: thay đổi nhỏ nhất đủ giá trị để bù chi phí và rủi ro. Nếu hiệu nhỏ hơn MPE, có thể không đáng triển khai ngay cả khi thống kê có ý nghĩa; nếu CI quá rộng quanh MPE, cần thêm dữ liệu hoặc giới hạn rollout.

MPE phải được chốt **trước khi xem kết quả test mới**, dựa trên business economics, user experience, risk budget và khả năng vận hành.

## 25. Recommendation register: quản lý trạng thái và chủ sở hữu

Một recommendation không nên biến mất sau khi gửi deck. Lưu:

| Trường | Ví dụ |
| --- | --- |
| **Recommendation ID** | R1 |
| **Title** | Chưa rollout B 100% từ pilot hiện tại |
| **Linked findings** | F3, F4 |
| **Evidence** | E3 |
| **Owner** | Product owner |
| **Action owner** | Experiment lead / Product analyst |
| **Decision status** | PROPOSED |
| **Decision date** | Chưa quyết |
| **Decision** | ACCEPT / MODIFY / DEFER / REJECT |
| **Preconditions** | QA, power, guardrails, rollback |
| **Success metrics** | ITT qualified contact, support guardrail |
| **Review date** | Sau khi đủ 7-day mature outcomes |
| **Outcome status** | PENDING |
| **Supersedes** | Recommendation ID cũ nếu cập nhật |

Trạng thái gợi ý:

- `DRAFT`: đang soạn, chưa review.
- `PROPOSED`: đã trình bày cho decision owner.
- `ACCEPTED`: decision owner chấp thuận.
- `MODIFIED`: quyết định khác một phần so với đề xuất.
- `DEFERRED`: hoãn, có điều kiện/thời điểm xem lại.
- `REJECTED`: từ chối, ghi lý do.
- `IMPLEMENTED`: đã thực hiện, chưa kết luận outcome.
- `EVALUATED`: đã đánh giá kết quả sau hành động.
- `SUPERSEDED`: thay bởi recommendation mới.

**Không gộp ACCEPTED và IMPLEMENTED**. Việc người có thẩm quyền đồng ý không có nghĩa hành động đã triển khai hoặc mang lại kết quả.

## 26. Decision log: ghi lại lựa chọn thực tế và lý do

Recommendation là đề xuất của phân tích; **decision log** ghi quyết định của người có thẩm quyền:

| Trường | Nội dung |
| --- | --- |
| Decision ID | D-2026-014 |
| Linked recommendations | R1, R2, R3 |
| Decision owner | Product owner |
| Decision | DEFER full rollout; ACCEPT usability prototype |
| Rationale | CI rộng, support signal tăng, cần hiểu discoverability |
| Constraints | Privacy, transaction integrity, accessibility |
| Accepted risk | Không rollout trong kỳ hiện tại |
| Rejected options | Full rollout ngay |
| Conditions | Instrumentation QA và test plan được review |
| Review date | Sau khi evidence mới sẵn sàng |
| Dissent/unknowns | Ghi ý kiến bất đồng và giả định chưa xác minh |

Nếu owner quyết định khác recommendation, **không sửa finding để khớp quyết định**. Ghi lý do: deadline, strategy, risk tolerance, resource constraint hoặc thông tin bổ sung. Đây là một phần bình thường của governance.

## 27. Đo outcome sau khi recommendation được chấp thuận

Sau khi hành động, cần phân biệt:

1. **Implementation:** thay đổi đã triển khai đúng phiên bản/đối tượng chưa?
2. **Exposure:** ai thực sự thấy/nhận thay đổi?
3. **Outcome:** metric thay đổi ra sao, mẫu số và cửa sổ nào?
4. **Guardrails:** có harm, support tăng, crash hoặc bất bình đẳng không?
5. **Attribution:** thiết kế có hỗ trợ kết luận thay đổi do intervention không?
6. **Persistence:** hiệu ứng có tồn tại qua thời gian và phiên bản không?

Nếu chỉ so **trước–sau** mà không có control/counterfactual phù hợp, kết luận đúng là **metric thay đổi sau triển khai**, không mặc nhiên “recommendation tạo ra lift”.

### 27.1. Recommendation có thể đúng về quy trình dù outcome không tăng

Ví dụ R2 đề xuất usability research để hiểu cơ chế. Nếu nghiên cứu phát hiện người dùng không gặp khó với vị trí nút mà vướng ở bước đăng nhập, recommendation đã tạo **giá trị học tập** dù giả thuyết CTA ban đầu không được xác nhận. Đánh giá recommendation chỉ bằng conversion lift có thể bỏ qua việc tránh một thay đổi sai.

### 27.2. Negative result vẫn là evidence

Nếu test được thiết kế đủ precision và cho thấy hiệu ứng nằm trong vùng nhỏ hơn MPE, có thể giảm ưu tiên phương án B hoặc chuyển sang giả thuyết khác. Không giấu kết quả không thuận lợi hoặc đổi primary metric sau khi xem data. Lưu cả **null, adverse, inconclusive và positive findings**.

## 28. Python/pandas: tạo bảng evidence và tính lại các findings

Ví dụ tự chứa dưới đây sử dụng **dữ liệu tổng hợp E1 và E3**. Các con số được nhập từ bộ dữ liệu đã công bố ở mục 4, không lấy từ một hệ thống thật.

~~~python
import numpy as np
import pandas as pd

e1 = pd.DataFrame({
    "platform": ["Android", "iOS"],
    "eligible_users": [12_000, 8_000],
    "detail_users": [6_600, 5_400],
    "qualified_contact_users": [1_188, 1_212],
    "booking_users": [356, 364],
})

for outcome in [
    "detail_users",
    "qualified_contact_users",
    "booking_users",
]:
    e1[f"{outcome}_rate"] = (
        e1[outcome] / e1["eligible_users"]
    )

assert e1["eligible_users"].sum() == 20_000
assert e1["detail_users"].sum() == 12_000
assert e1["qualified_contact_users"].sum() == 2_400
assert e1["booking_users"].sum() == 720

android = e1.set_index("platform").loc["Android"]
ios = e1.set_index("platform").loc["iOS"]
descriptive_contact_gap = (
    ios["qualified_contact_users_rate"]
    - android["qualified_contact_users_rate"]
)

assert np.isclose(android["detail_users_rate"], .55)
assert np.isclose(ios["detail_users_rate"], .675)
assert np.isclose(
    android["qualified_contact_users_rate"], .099
)
assert np.isclose(
    ios["qualified_contact_users_rate"], .1515
)
assert np.isclose(descriptive_contact_gap, .0525)
print(e1)
print("iOS - Android descriptive gap:", descriptive_contact_gap)
~~~

### 28.1. Tính A/B risk difference và khoảng tin cậy

~~~python
ab = pd.DataFrame({
    "variant": ["A", "B"],
    "assigned_users": [1_000, 1_000],
    "qualified_contact_users": [180, 205],
    "support_contact_users": [30, 42],
})

for metric in [
    "qualified_contact_users",
    "support_contact_users",
]:
    ab[f"{metric}_rate"] = (
        ab[metric] / ab["assigned_users"]
    )

def risk_difference_wald(
    success_a, n_a, success_b, n_b, z=1.96
):
    if n_a <= 0 or n_b <= 0:
        raise ValueError("Sample sizes must be positive.")
    if not (0 <= success_a <= n_a):
        raise ValueError("Invalid A success count.")
    if not (0 <= success_b <= n_b):
        raise ValueError("Invalid B success count.")
    p_a = success_a / n_a
    p_b = success_b / n_b
    delta = p_b - p_a
    se = np.sqrt(
        p_a*(1-p_a)/n_a + p_b*(1-p_b)/n_b
    )
    return {
        "p_A": p_a,
        "p_B": p_b,
        "delta_B_minus_A": delta,
        "se_wald": se,
        "ci_low": delta-z*se,
        "ci_high": delta+z*se,
    }

primary = risk_difference_wald(180, 1000, 205, 1000)
support = risk_difference_wald(30, 1000, 42, 1000)

assert np.isclose(primary["p_A"], .18)
assert np.isclose(primary["p_B"], .205)
assert np.isclose(primary["delta_B_minus_A"], .025)
assert -.010 < primary["ci_low"] < -.009
assert .059 > primary["ci_high"] > .058

assert np.isclose(support["delta_B_minus_A"], .012)
assert -.005 < support["ci_low"] < -.004
assert .029 > support["ci_high"] > .028

print("Primary:", primary)
print("Support guardrail:", support)
~~~

**Diễn giải:** code cho phép tái lập estimate và Wald interval. Nó **không kiểm tra** randomization thật, event coverage, interference, sample-ratio mismatch hoặc outcome quality; các điều kiện đó cần audit riêng trước khi gọi E3 là bằng chứng causal.

### 28.2. Tạo finding register có liên kết

~~~python
findings = pd.DataFrame([
    {
        "finding_id": "F1",
        "evidence_ids": ["E1"],
        "claim_type": "DESCRIPTIVE",
        "statement": (
            "Android contact rate 9.9%, iOS 15.15%; "
            "descriptive gap 5.25pp."
        ),
        "status": "VALIDATED_FOR_DESCRIPTIVE_SCOPE",
        "limitation": "Platform confounding; not causal.",
    },
    {
        "finding_id": "F2",
        "evidence_ids": ["E2"],
        "claim_type": "QUALITATIVE_SIGNAL",
        "statement": "7 of 12 interviewees described CTA discoverability difficulty.",
        "status": "VALIDATED_FOR_INTERVIEW_SAMPLE",
        "limitation": "Purposive small sample; no population prevalence.",
    },
    {
        "finding_id": "F3",
        "evidence_ids": ["E3"],
        "claim_type": "RANDOMIZED_PILOT_ESTIMATE",
        "statement": "B-A qualified-contact difference estimated at +2.5pp.",
        "status": "INCONCLUSIVE_FOR_POSITIVE_EFFECT",
        "limitation": "Wald CI includes zero; pilot precision limited.",
    },
    {
        "finding_id": "F4",
        "evidence_ids": ["E3"],
        "claim_type": "GUARDRAIL_ESTIMATE",
        "statement": "B-A support-contact difference estimated at +1.2pp.",
        "status": "NEEDS_GUARDRAIL_REVIEW",
        "limitation": "Wald CI includes zero and allows material increase.",
    },
])

assert findings["finding_id"].is_unique
assert findings["evidence_ids"].map(bool).all()
assert findings["evidence_ids"].map(
    lambda ids: set(ids).issubset({"E1", "E2", "E3"})
).all()
print(findings.to_string(index=False))
~~~

## 29. Python: truy vết recommendation về finding và evidence

Một recommendation register có thể được biểu diễn bằng bảng quan hệ:

~~~python
recommendations = pd.DataFrame([
    {
        "recommendation_id": "R1",
        "finding_ids": ["F3", "F4"],
        "action": "Do not full-rollout B from current pilot alone; prepare a powered test.",
        "owner": "Product owner",
        "status": "PROPOSED",
    },
    {
        "recommendation_id": "R2",
        "finding_ids": ["F1", "F2"],
        "action": "Run Android usability tasks on CTA discoverability.",
        "owner": "UX research lead",
        "status": "PROPOSED",
    },
    {
        "recommendation_id": "R3",
        "finding_ids": ["F1", "F3"],
        "action": "Audit funnel event definitions and experiment integrity.",
        "owner": "Analytics lead",
        "status": "PROPOSED",
    },
    {
        "recommendation_id": "R4",
        "finding_ids": ["F4"],
        "action": "Predefine and monitor support-contact guardrails.",
        "owner": "Product operations",
        "status": "PROPOSED",
    },
])

finding_to_evidence = {
    row.finding_id: row.evidence_ids
    for row in findings.itertuples(index=False)
}

recommendations["evidence_ids"] = (
    recommendations["finding_ids"].map(
        lambda ids: sorted({
            evidence_id
            for finding_id in ids
            for evidence_id in finding_to_evidence[finding_id]
        })
    )
)

assert recommendations["recommendation_id"].is_unique
assert recommendations["evidence_ids"].map(bool).all()
assert recommendations.loc[
    recommendations["recommendation_id"].eq("R1"),
    "evidence_ids"
].iloc[0] == ["E3"]
assert recommendations.loc[
    recommendations["recommendation_id"].eq("R2"),
    "evidence_ids"
].iloc[0] == ["E1", "E2"]

print(recommendations.to_string(index=False))
~~~

Trong hệ thống thực, lưu liên kết trong **bảng bridge** (mỗi dòng là một cặp recommendation–finding) thay vì nhét danh sách vào một cột text. Cách này giúp kiểm tra **orphan recommendations** không có finding/evidence, đồng thời cho phép một finding hỗ trợ nhiều khuyến nghị.

### 29.1. Kiểm tra orphan và finding bị supersede

~~~python
known_findings = set(findings["finding_id"])
orphan_recommendations = recommendations[
    ~recommendations["finding_ids"].map(
        lambda ids: set(ids).issubset(known_findings)
    )
]
assert orphan_recommendations.empty

known_evidence = {"E1", "E2", "E3"}
unknown_evidence_links = recommendations[
    ~recommendations["evidence_ids"].map(
        lambda ids: set(ids).issubset(known_evidence)
    )
]
assert unknown_evidence_links.empty
~~~

Đây chỉ là kiểm tra **tham chiếu tồn tại**, không đánh giá finding có thực sự hỗ trợ recommendation hay không. Cần reviewer kiểm tra **semantic fit**: nội dung evidence có trực tiếp nâng đỡ lý do/hành động không, hay chỉ cùng chủ đề.

## 30. Base R: đối soát descriptive và randomized pilot

~~~r
e1 <- data.frame(
  platform = c("Android", "iOS"),
  eligible = c(12000, 8000),
  detail = c(6600, 5400),
  contact = c(1188, 1212),
  booking = c(356, 364)
)

e1$detail_rate <- e1$detail/e1$eligible
e1$contact_rate <- e1$contact/e1$eligible
e1$booking_rate <- e1$booking/e1$eligible

stopifnot(
  sum(e1$eligible)==20000,
  sum(e1$detail)==12000,
  sum(e1$contact)==2400,
  sum(e1$booking)==720,
  abs(e1$detail_rate[1]-.55)<1e-12,
  abs(e1$detail_rate[2]-.675)<1e-12,
  abs(e1$contact_rate[1]-.099)<1e-12,
  abs(e1$contact_rate[2]-.1515)<1e-12
)
descriptive_gap <- e1$contact_rate[2]-e1$contact_rate[1]
stopifnot(abs(descriptive_gap-.0525)<1e-12)

wald_rd <- function(xA,nA,xB,nB,z=1.96) {
  stopifnot(nA>0,nB>0,xA>=0,xA<=nA,xB>=0,xB<=nB)
  pA <- xA/nA
  pB <- xB/nB
  delta <- pB-pA
  se <- sqrt(pA*(1-pA)/nA+pB*(1-pB)/nB)
  c(pA=pA,pB=pB,delta=delta,se=se,
    low=delta-z*se,high=delta+z*se)
}

primary <- wald_rd(180,1000,205,1000)
support <- wald_rd(30,1000,42,1000)
stopifnot(
  abs(primary["delta"]-.025)<1e-12,
  primary["low"]<0, primary["high"]>0,
  abs(support["delta"]-.012)<1e-12,
  support["low"]<0, support["high"]>0
)

print(e1)
print(primary)
print(support)
~~~

### 30.1. Lưu ý khi dùng `prop.test`

Base R có thể dùng `prop.test()` để tính kiểm định/khoảng theo phương pháp score với continuity correction mặc định. Kết quả có thể khác Wald CI ở trên. Khi báo cáo, phải ghi **method cụ thể**; không trộn CI từ một method với p-value của method khác rồi mô tả như một phép phân tích duy nhất.

## 31. PostgreSQL: bảng evidence, finding và recommendation có thể truy vết

Một cấu trúc quan hệ tối giản:

~~~sql
CREATE TABLE evidence (
  evidence_id TEXT PRIMARY KEY,
  source_name TEXT NOT NULL,
  population_scope TEXT NOT NULL,
  time_window TEXT NOT NULL,
  method TEXT NOT NULL,
  limitation TEXT NOT NULL,
  version TEXT NOT NULL,
  as_of TIMESTAMPTZ
);

CREATE TABLE finding (
  finding_id TEXT PRIMARY KEY,
  claim_type TEXT NOT NULL,
  statement TEXT NOT NULL,
  scope TEXT NOT NULL,
  status TEXT NOT NULL,
  limitation TEXT NOT NULL
);

CREATE TABLE finding_evidence (
  finding_id TEXT NOT NULL REFERENCES finding(finding_id),
  evidence_id TEXT NOT NULL REFERENCES evidence(evidence_id),
  role TEXT NOT NULL,
  PRIMARY KEY (finding_id, evidence_id)
);

CREATE TABLE recommendation (
  recommendation_id TEXT PRIMARY KEY,
  action TEXT NOT NULL,
  owner TEXT NOT NULL,
  status TEXT NOT NULL,
  preconditions TEXT NOT NULL,
  review_date DATE
);

CREATE TABLE recommendation_finding (
  recommendation_id TEXT NOT NULL
    REFERENCES recommendation(recommendation_id),
  finding_id TEXT NOT NULL REFERENCES finding(finding_id),
  relation TEXT NOT NULL,
  PRIMARY KEY (recommendation_id, finding_id)
);
~~~

Truy vấn để xem đường dẫn từ recommendation tới evidence:

~~~sql
SELECT
  r.recommendation_id,
  r.action,
  r.owner,
  r.status AS recommendation_status,
  f.finding_id,
  f.claim_type,
  f.statement AS finding_statement,
  e.evidence_id,
  e.source_name,
  e.time_window,
  e.method,
  e.limitation
FROM recommendation AS r
JOIN recommendation_finding AS rf
  ON rf.recommendation_id = r.recommendation_id
JOIN finding AS f
  ON f.finding_id = rf.finding_id
JOIN finding_evidence AS fe
  ON fe.finding_id = f.finding_id
JOIN evidence AS e
  ON e.evidence_id = fe.evidence_id
WHERE r.recommendation_id = 'R1'
ORDER BY f.finding_id, e.evidence_id;
~~~

### 31.1. Kiểm tra recommendation không có nguồn liên kết

~~~sql
SELECT r.recommendation_id, r.action
FROM recommendation AS r
LEFT JOIN recommendation_finding AS rf
  ON rf.recommendation_id = r.recommendation_id
WHERE rf.finding_id IS NULL;
~~~

Kết quả cần được **review**, không phải tự động xóa recommendation: có thể đó là legal obligation, safety rule hoặc chiến lược do decision owner cung cấp. Khi đó phải ghi **non-empirical rationale/source** riêng thay vì giả vờ nó xuất phát từ finding phân tích.

### 31.2. Tránh sửa lịch sử

Khi finding thay đổi, thêm version/status hoặc record mới, ghi ai thay đổi, thời điểm, lý do và evidence mới. Không overwrite statement cũ khiến một recommendation đã được chấp thuận dường như dựa trên bằng chứng mà tại thời điểm quyết định chưa tồn tại.

## 32. Decision memo: cấu trúc để người đọc có thể quyết định

Một memo tốt không phải bản chép lại toàn bộ notebook. Nó cần đặt đúng thông tin theo thứ tự ra quyết định:

1. **Decision required:** ai cần chọn điều gì, trước thời điểm nào?
2. **Recommendation:** đề xuất chính và điều kiện.
3. **Why now:** vấn đề kinh doanh, phạm vi và tác động cần giải quyết.
4. **Key findings:** 2–5 phát hiện quan trọng nhất, có ID.
5. **Evidence and limitations:** nguồn, method, uncertainty, scope và điều không được suy.
6. **Options/trade-offs:** phương án khác, cost, risk, reversibility và opportunity cost.
7. **Implementation/learning plan:** owner, timeline, metric, guardrails và stop rule.
8. **Decision request:** phê duyệt, từ chối, sửa đổi hay hoãn; người chịu trách nhiệm ghi nhận.

### 32.1. Ví dụ memo cho tình huống CTA

> **Quyết định cần đưa ra:** Có mở rộng vị trí nút Liên hệ B cho toàn bộ người dùng Android hay không trong chu kỳ phát hành tiếp theo?
>
> **Khuyến nghị:** Chưa mở rộng 100% từ pilot hiện tại. Hoàn tất kiểm tra instrumentation, thực hiện usability tasks với nhóm Android đa dạng và chuẩn bị một randomized test đủ precision với guardrails được định trước.
>
> **Phát hiện:** E1 cho thấy qualified-contact rate mô tả của Android là **9,9% (1.188/12.000)** và iOS **15,15% (1.212/8.000)**, chênh lệch **5,25pp**. E2 ghi nhận **7/12 người tham gia phỏng vấn có chủ đích** mô tả khó nhận ra CTA. E3 cho estimate B−A **+2,5pp** (20,5% so 18%) nhưng Wald CI 95% khoảng **−0,95pp đến +5,95pp**; support-contact estimate tăng **+1,2pp**, CI khoảng **−0,43pp đến +2,83pp**.
>
> **Diễn giải:** Các nguồn làm giả thuyết discoverability đáng được kiểm tra, nhưng E1 là mô tả platform và E2 là mẫu định tính nhỏ. Pilot E3 chưa đủ precision để khẳng định lợi ích dương hoặc loại trừ support harm đáng kể.
>
> **Lựa chọn:** Giữ A và kiểm tra prototype; chạy powered A/B sau khi metric/assignment QA; hoặc rollout toàn bộ ngay. Phương án rollout toàn bộ có blast radius lớn hơn khi guardrail chưa rõ.
>
> **Kế hoạch:** Product owner quyết định scope; UX research lead tổ chức usability tasks; Analytics lead audit funnel/experiment data. Primary outcome là ITT qualified-contact users trên assigned eligible users trong 7 ngày; support-contact rate, crash/error và sự cố giao dịch là guardrails. Dừng theo hard safety rules; business decision theo checkpoint định trước.
>
> **Giới hạn:** Dữ liệu trong memo là dữ liệu tổng hợp học tập. Chưa có downstream revenue value và chưa xác nhận root cause của chênh lệch Android/iOS. Không kết luận CTA hiện tại gây ra toàn bộ gap hoặc B chắc chắn cải thiện conversion.

### 32.2. Tóm tắt điều kiện quyết định ở đầu memo

Nếu người đọc chỉ có một phút, họ vẫn phải hiểu:

- **Khuyến nghị là gì?**
- **Bằng chứng mạnh nhất là gì?**
- **Bằng chứng còn yếu ở đâu?**
- **Rủi ro nếu làm và nếu không làm là gì?**
- **Cần ai quyết định điều gì tiếp theo?**

Không giấu hạn chế ở cuối một deck dài sau khi đã trình bày tiêu đề “B tăng conversion”.

## 33. Peer review: kiểm tra logic trước khi trình bày

Reviewer không chỉ sửa ngữ pháp. Họ nên thử phá vỡ chuỗi lập luận:

### 33.1. Review câu hỏi và scope

- Recommendation có giải quyết đúng câu hỏi decision owner đặt ra không?
- Population, thời gian, platform và outcome có nhất quán?
- Có lựa chọn thay thế và “không làm” không?

### 33.2. Review evidence

- Mỗi số có source, version, as-of và denominator?
- Có source nào dùng chung pipeline hoặc sample nhưng bị coi là độc lập?
- Có missingness, duplicate, event definition drift hoặc data leakage?
- Phỏng vấn có được diễn giải thành prevalence không?
- CI/method có khớp thiết kế và sample?

### 33.3. Review claim và finding

- Câu nào là descriptive, causal, predictive hoặc normative?
- Ngôn ngữ có mạnh hơn bằng chứng?
- Có confounders hoặc alternative explanations quan trọng?
- Có negative/contradictory evidence bị bỏ qua?
- Finding có ID, scope, limitation và trạng thái?

### 33.4. Review recommendation

- Action có cụ thể, khả thi, có owner và deadline?
- Liên kết finding/evidence có **semantic fit**, không chỉ cùng từ khóa?
- Có guardrails, rollback, cost và MPE?
- Có thể kiểm tra kết quả sau hành động?
- Điều gì sẽ làm recommendation thay đổi?

### 33.5. Reviewer challenge

Một câu hỏi hữu ích:

> “Nếu evidence mạnh nhất trong báo cáo biến mất hoặc bị chứng minh sai, khuyến nghị còn đứng vững không?”

Nếu không, hãy nói rõ khuyến nghị **phụ thuộc** vào nguồn nào và cần xác minh điều gì trước khi hành động.

## 34. Evidence debt: bằng chứng cũng có thể lỗi thời

Recommendation được lập từ dữ liệu đúng hôm nay có thể không còn đúng sau:

- UI, event schema hoặc eligibility definition thay đổi.
- App version mới làm thay đổi discoverability.
- Traffic mix, pricing, seasonality hoặc campaign thay đổi.
- Hệ thống đo lường được sửa và historical data được backfill.
- Guardrail/cost structure thay đổi.
- Một nghiên cứu mới mâu thuẫn với finding cũ.

Lưu **evidence review date** và **refresh trigger**. Không cần chạy lại mọi nghiên cứu theo lịch cố định nếu không có thay đổi; nhưng cần biết điều gì khiến bằng chứng hết hiệu lực.

### 34.1. Một finding nên có expiry/refresh condition

| Finding | Refresh trigger |
| --- | --- |
| F1 platform funnel difference | Thay đổi app version lớn, event definition, eligibility hoặc traffic mix |
| F2 interview theme | UI/flow thay đổi, user population mới hoặc nghiên cứu bổ sung trái chiều |
| F3 A/B pilot estimate | Thay đổi treatment, outcome, assignment logic hoặc test mới |
| F4 support guardrail | Support taxonomy/cost hoặc workflow thay đổi |

Không dùng `last_updated_at` làm bằng chứng freshness nếu không biết dữ liệu gốc và logic đã thay đổi.

## 35. Đánh giá kết quả recommendation mà không tự tạo causal claim

Sau khi triển khai:

| Trạng thái | Ý nghĩa | Báo cáo |
| --- | --- | --- |
| **Not implemented** | Đề xuất chưa được thực hiện | Lý do/decision owner |
| **Implemented, not evaluated** | Đã thực hiện nhưng chưa đủ cửa sổ | Chờ dữ liệu trưởng thành |
| **Observed improvement** | Metric tăng/giảm theo mô tả sau hành động | Nêu before/after và giới hạn |
| **Causal effect estimated** | Thiết kế hỗ trợ ước lượng tác động | Nêu estimand, CI, assumptions |
| **No material effect detected** | CI đủ precision so với MPE nhưng không cho thấy giá trị thực tiễn | Không nói “không có tác động” tuyệt đối |
| **Adverse outcome** | Guardrail hoặc metric bất lợi | Mitigate, rollback/revise |
| **Inconclusive** | Evidence chưa đủ để chọn | Thiết kế thêm hoặc quyết định dưới bất định |

Một recommendation có thể **đúng khi được đưa ra** nhưng outcome sau đó không như kỳ vọng vì bối cảnh đổi; điều quan trọng là đánh giá chất lượng quy trình và giả định tại thời điểm quyết định, không sửa lịch sử để làm báo cáo đẹp.

## 36. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Nhảy từ KPI thấp sang một nguyên nhân | Mô tả không xác định cause | Tách finding và hypothesis |
| Gọi chênh lệch Android/iOS là tác động của CTA | Platform không randomize | Confounders/experiment |
| Gọi 7/12 interviewees là 58,3% toàn population | Mẫu purposive không đại diện | Mô tả trong sample |
| Chỉ đưa nguồn ủng hộ recommendation | Confirmation bias | Ghi contradictory evidence |
| Không có evidence ID/version | Không tái lập được | Evidence ledger |
| Finding không có denominator | Không rõ đơn vị và scope | Metric contract |
| Trộn contact users với sessions/clicks | Grain không khớp | Dedup và unit definition |
| Đổi primary metric sau khi xem test | Outcome switching | Pre-specify |
| CI chứa 0 nên kết luận không có effect | Insufficient precision ≠ equivalence | CI, MPE, power |
| Point estimate +2,5pp nên rollout 100% | Estimate chưa chắc chắn, guardrail rộng | Test/limit rollout |
| Không nhắc support-contact tăng | Chọn lọc evidence | Báo primary và guardrails |
| Gọi relative lift là pp | Sai đơn vị | Nêu cả absolute và relative |
| Dùng CI Wald mà không nói method | Method matters | Ghi method và assumptions |
| Dùng E1 và E2 như ba nguồn độc lập | Dependence/overlap | Kiểm tra provenance |
| Gộp qualitative theme vào confidence score | Khác loại evidence | Triangulate theo vai trò |
| Đưa recommendation không có owner | Không ai thực hiện | Decision/action owner |
| Chỉ nêu phương án mình thích | Không thấy trade-off | So options |
| Bỏ qua cost cơ hội của không làm | Decision frame lệch | Nêu cả hai phía |
| Dùng ROI để bù hard safety constraint | Không thể đánh đổi | Hard gate |
| Gọi ACCEPTED là IMPLEMENTED | Sai trạng thái | Decision log riêng |
| So before/after và kết luận causal | Không có counterfactual | Đúng claim type |
| Chỉ đo metric thành công | Che guardrail harm | Outcome + guardrails |
| Không ghi negative result | Evidence debt/confirmation bias | Lưu null/adverse |
| Recommendation không link finding | Traceability đứt | Traceability matrix |
| Finding không link evidence | Claim không kiểm tra được | Evidence IDs |
| Link chỉ cùng chủ đề | Không semantic support | Reviewer kiểm tra fit |
| Overwrite finding cũ | Mất lịch sử quyết định | Version/supersede |
| Không có refresh trigger | Dùng evidence lỗi thời | Review condition |
| Đưa PII vào memo | Privacy risk | Aggregate/permissioned link |
| Mô tả synthetic data như kết quả thật | Misrepresentation | Nêu giả định và phạm vi |

## 37. Bảng QA số liệu của bài

| Đại lượng | Kết quả đối soát | Diễn giải |
| --- | ---: | --- |
| E1 Android detail rate | **6.600/12.000 = 55%** | Mô tả funnel |
| E1 iOS detail rate | **5.400/8.000 = 67,5%** | Mô tả funnel |
| E1 Android contact rate | **1.188/12.000 = 9,9%** | Mô tả trên eligible users |
| E1 iOS contact rate | **1.212/8.000 = 15,15%** | Mô tả trên eligible users |
| E1 iOS−Android gap | **+5,25pp** | Không causal |
| E1 Android booking rate | **356/12.000 ≈ 2,97%** | Không suy booking lift |
| E1 iOS booking rate | **364/8.000 = 4,55%** | Mô tả |
| E2 interview theme | **7/12** | Trong mẫu purposive |
| E3 A rate | **180/1.000 = 18%** | ITT pilot |
| E3 B rate | **205/1.000 = 20,5%** | ITT pilot |
| E3 primary difference | **+2,5pp** | Point estimate |
| E3 relative lift | **≈13,89%** | So với A |
| E3 primary SE Wald | **≈0,01762** | Xấp xỉ |
| E3 primary CI Wald 95% | **[−0,95pp; +5,95pp]** | Bao gồm 0 |
| E3 support A | **30/1.000 = 3%** | Guardrail |
| E3 support B | **42/1.000 = 4,2%** | Guardrail |
| E3 support difference | **+1,2pp** | Point estimate |
| E3 support SE Wald | **≈0,00833** | Xấp xỉ |
| E3 support CI Wald 95% | **[−0,43pp; +2,83pp]** | Còn có thể tăng đáng kể |
| E1–E3 source IDs | **E1, E2, E3** | Evidence ledger |
| Finding IDs | **F1–F4** | Finding register |
| Recommendation IDs | **R1–R4** | Traceability |

### 37.1. Điều kiện suy luận

Các con số trên là **kết quả tính toán trong dữ liệu tổng hợp**. Muốn dùng cách phân tích này trong thực tế phải xác minh:

- Metric definitions và grain nhất quán.
- Source coverage, dedup, timezone và outcome maturity.
- Phỏng vấn được tuyển/mã hóa đúng quy trình.
- Randomization, assignment stability và sample ratio.
- ITT denominator, contamination và missing outcomes.
- Method CI, power, MPE và guardrails đã định trước.
- Không có thay đổi treatment/measurement trong thời gian test.

Tính đúng số học **không tự xác nhận** các giả định thiết kế hoặc tính đại diện.

## 38. Bài tập thực hành

Các bài **2–9, 11–18 và 23–25** sử dụng bộ dữ liệu tổng hợp E1–E3 ở mục 4. Khi tính CI, sử dụng **Wald 95%** để đối soát theo phương pháp đã nêu; không xem đó là phương pháp mặc định cho mọi nghiên cứu. Các bài còn lại kiểm tra cách lập luận và quản lý traceability.

### Bài 1 — Tách các lớp lập luận

Phân biệt **evidence, finding, interpretation, recommendation và decision** bằng một ví dụ về nút Liên hệ.

### Bài 2 — Funnel Android

Tính detail rate, qualified-contact rate và booking rate của Android trên eligible users.

### Bài 3 — Funnel iOS

Tính ba tỷ lệ tương ứng của iOS. So sánh contact rate Android/iOS theo điểm phần trăm.

### Bài 4 — Mẫu số thay đổi

Tính tỷ lệ qualified contact trên users đã xem detail của Android. Vì sao không được dùng tỷ lệ này thay cho 9,9% khi trả lời câu hỏi trên eligible users?

### Bài 5 — Phỏng vấn

E2 có 7/12 người được phỏng vấn nói khó tìm CTA. Có thể kết luận 58,3% người dùng Android gặp vấn đề không? Viết một finding đúng phạm vi.

### Bài 6 — A/B primary estimate

Tính qualified-contact rate A và B, risk difference B−A và relative lift.

### Bài 7 — Primary CI

Tính SE Wald và 95% CI cho chênh lệch A/B. Nêu điều gì có thể và không thể kết luận.

### Bài 8 — Support guardrail

Tính support-contact rates A/B, difference, SE Wald và 95% CI.

### Bài 9 — Hai loại phần trăm

Giải thích vì sao +2,5pp tương ứng khoảng +13,89% relative lift so với A=18%, không phải +2,5% relative lift.

### Bài 10 — Claim classification

Phân loại các câu sau là descriptive, qualitative, causal hoặc recommendation: (a) Android rate 9,9%; (b) 7/12 interviewees khó tìm CTA; (c) B làm tăng contact; (d) nên chạy test đủ mẫu.

### Bài 11 — Finding F1

Viết finding F1 gồm population, time window, metric, numerator/denominator, comparison, evidence ID và giới hạn causal.

### Bài 12 — Finding F2

Viết finding F2 sao cho không suy prevalence từ mẫu phỏng vấn.

### Bài 13 — Finding F3

Viết finding F3 có estimate +2,5pp và CI; chọn từ ngữ phù hợp về mức chắc chắn.

### Bài 14 — Finding F4

Viết finding guardrail F4 và nêu vì sao CI chứa 0 không chứng minh support không tăng.

### Bài 15 — Traceability

Liên kết R1–R4 với finding/evidence IDs phù hợp theo bảng mục 12. R2 dựa vào nguồn nào?

### Bài 16 — Evidence independence

Nếu dashboard E1 và report E1b cùng lấy từ một event table, có thể gọi đó là hai nguồn xác nhận độc lập không? Vì sao?

### Bài 17 — Causal limitation

Nêu ba confounders có thể giải thích chênh lệch Android/iOS trong E1.

### Bài 18 — A/B scope

Ngay cả khi E3 được randomize hợp lệ, có thể tự suy kết quả áp dụng cho iOS và retention 90 ngày không? Nêu phạm vi đúng.

### Bài 19 — Recommendation R1

Viết một recommendation ngắn không full-rollout B từ pilot hiện tại, liên kết F3/F4 và E3, kèm điều kiện tiếp theo.

### Bài 20 — So sánh phương án

Nêu ít nhất ba lựa chọn khác nhau ngoài full rollout và evidence nào phù hợp cho từng lựa chọn.

### Bài 21 — Business case

Liệt kê ít nhất bốn dữ kiện cần có trước khi quy đổi +2,5pp qualified contact thành doanh thu hoặc ROI.

### Bài 22 — MPE

Giải thích minimum practically important effect (MPE) và tại sao phải định trước khi xem kết quả test tiếp theo.

### Bài 23 — Recommendation register

Phân biệt trạng thái PROPOSED, ACCEPTED, IMPLEMENTED và EVALUATED. Vì sao không được gộp chúng?

### Bài 24 — Before/after

Sau khi đổi nút, contact rate tăng từ 9,9% lên 11%. Nếu chỉ có số trước–sau, có được kết luận đổi nút gây tăng 1,1pp không? Cần thêm thiết kế/bằng chứng nào?

### Bài 25 — Decision memo

Viết **7–9 câu** gồm decision required, recommendation, hai findings, CI/guardrail, lựa chọn thay thế, owner, kế hoạch kiểm chứng và giới hạn. Không tuyên bố B chắc chắn có hiệu quả.

## 39. Đáp án và hướng tự đối chiếu

<details>
<summary>Mở lời giải đầy đủ 25 bài tập</summary>

**Bài 1:** **Evidence** là dữ liệu/nguồn quan sát được (E1 funnel logs, E2 interviews, E3 randomized pilot). **Finding** là câu mô tả kết quả trong phạm vi (F1 Android rate 9,9%; F3 pilot estimate +2,5pp). **Interpretation** là giả thuyết giải thích (khả năng discoverability có thể góp phần). **Recommendation** là hành động được đề xuất (kiểm tra usability và thử nghiệm đủ mẫu trước rollout). **Decision** là lựa chọn thực tế của Product owner (accept/defer/modify/reject). Không dùng interpretation thay finding.

**Bài 2:** Android detail rate `6.600/12.000=\boxed{55\%}`; qualified-contact rate `1.188/12.000=\boxed{9{,}9\%}`; booking rate `356/12.000≈\boxed{2{,}97\%}`. Đây đều là tỷ lệ trên **eligible users**, theo bộ dữ liệu bốn tuần tổng hợp.

**Bài 3:** iOS detail rate `5.400/8.000=\boxed{67{,}5\%}`; contact rate `1.212/8.000=\boxed{15{,}15\%}`; booking rate `364/8.000=\boxed{4{,}55\%}`. Chênh lệch contact rate iOS−Android `15{,}15\%-9{,}9\%=\boxed{5{,}25pp}`. Đây là descriptive comparison, không phải tác động causal của platform hay CTA.

**Bài 4:** Android contact rate trên detail viewers `1.188/6.600=\boxed{18\%}`. Nó có mẫu số **người đã xem detail**, trong khi 9,9% dùng **tất cả eligible users**. Không được thay thế vì sẽ trả lời một funnel stage khác và che mất khác biệt ở bước eligible→detail.

**Bài 5:** **Không.** 7/12=58,3% chỉ là tỷ lệ trong **12 người được phỏng vấn có chủ đích**, không phải sample ngẫu nhiên đại diện population. Finding phù hợp: “Trong 12 người dùng Android tham gia phỏng vấn có chủ đích, 7 người mô tả khó nhận ra vị trí nút Liên hệ; kết quả gợi ý kiểm tra discoverability bằng usability tasks, nhưng không ước lượng prevalence trong toàn bộ Android users.” Evidence ID là **E2**.

**Bài 6:** A `180/1.000=\boxed{18\%}`; B `205/1.000=\boxed{20{,}5\%}`; difference `20{,}5-18=\boxed{+2{,}5pp}`. Relative lift `2{,}5/18≈\boxed{13{,}89\%}` so baseline A. Point estimate chưa cho biết độ chắc chắn.

**Bài 7:** `SE=\sqrt{0{,}18(0{,}82)/1.000+0{,}205(0{,}795)/1.000}=\sqrt{0{,}000310575}\approx\boxed{0{,}01762}`. Margin `1{,}96(0{,}01762)\approx0{,}03454`. Wald CI `0{,}025\pm0{,}03454=\boxed{[-0{,}0095;\ 0{,}0595]}`, tương đương **−0,95pp tới +5,95pp**. Khoảng chứa 0, nên chưa đủ precision để khẳng định effect dương theo cách kiểm tra hai phía 95%; cũng không chứng minh B không tác động hoặc A/B tương đương.

**Bài 8:** A support `30/1.000=3\%`; B `42/1.000=4,2\%`; difference `\boxed{+1{,}2pp}`. `SE=\sqrt{0{,}03(0{,}97)/1.000+0{,}042(0{,}958)/1.000}\approx\boxed{0{,}00833}`. Wald CI `0{,}012\pm1{,}96(0{,}00833)\approx\boxed{[-0{,}0043;\ 0{,}0283]}`, tức **−0,43pp đến +2,83pp**. CI chứa 0 và còn cho phép mức tăng đáng kể; không thể kết luận support chắc chắn không tăng.

**Bài 9:** Relative lift `(20{,}5-18)/18=2{,}5/18≈13{,}89\%`. +2,5pp là chênh lệch tuyệt đối của **hai tỷ lệ**, còn 13,89% là chênh lệch tương đối chia cho baseline 18%. Hai đơn vị khác nhau.

**Bài 10:** (a) **Descriptive**; (b) **Qualitative signal** trong sample interview; (c) **Causal claim** vì nói B làm tăng contact; (d) **Recommendation**. (c) cần thiết kế causal và uncertainty; E3 là randomized pilot nhưng CI rộng nên chưa hỗ trợ khẳng định effect dương.

**Bài 11:** Ví dụ: “Trong bộ dữ liệu tổng hợp bốn tuần, Android có **1.188/12.000 unique eligible users** tạo ít nhất một qualified contact (**9,9%**), so với iOS **1.212/8.000 (15,15%)**, chênh lệch mô tả **5,25pp** (E1). Metric là qualified-contact users/eligible users; kết quả không kiểm soát traffic mix, device, app version hoặc user intent nên **không xác định nguyên nhân**.” Cần ghi rõ thời gian/nguồn/version trong evidence ledger khi triển khai thật.

**Bài 12:** Ví dụ: “Trong 12 người dùng Android tham gia phỏng vấn có chủ đích, 7 người mô tả khó nhận ra nút Liên hệ ở giao diện hiện tại (E2). Đây là tín hiệu định tính để kiểm tra discoverability và thiết kế usability tasks; không phải tỷ lệ 58,3% của toàn bộ Android users.” Có thể bổ sung theme, quote đã ẩn danh và phản hồi trái chiều nếu có.

**Bài 13:** Ví dụ: “Trong pilot ngẫu nhiên tổng hợp trên Android với 1.000 người mỗi nhóm và outcome 7 ngày theo ITT, B có qualified-contact rate 20,5%, A 18%; risk difference B−A **+2,5pp**, Wald CI 95% khoảng **−0,95pp đến +5,95pp** (E3). Estimate dương nhưng chưa đủ precision để khẳng định B cải thiện outcome; không kết luận hai phiên bản tương đương.”

**Bài 14:** Ví dụ: “Support-contact users là 42/1.000 (4,2%) ở B và 30/1.000 (3,0%) ở A, chênh **+1,2pp**, Wald CI 95% khoảng **−0,43pp đến +2,83pp** (E3). Point estimate gợi ý guardrail có thể tăng; khoảng chứa 0 nhưng vẫn cho phép mức tăng tới gần 2,83pp, nên cần xem severity và thiết kế guardrail tiếp theo.” CI chứa 0 **không phải chứng cứ không harm**.

**Bài 15:** R1 liên kết **F3/F4 → E3**. R2 liên kết **F1/F2 → E1/E2**. R3 liên kết **F1/F3 → E1/E3**. R4 liên kết **F4 → E3**. R2 dựa E2 để hiểu trải nghiệm người tham gia và E1 để xác định funnel/segment cần khám phá; hai nguồn hỗ trợ vai trò khác nhau.

**Bài 16:** **Không.** Hai báo cáo cùng lấy từ một event table có thể là hai cách trình bày của **cùng một nguồn**. Chúng có thể đối soát phép tính/logic nhưng không là hai xác nhận độc lập về measurement quality hoặc causal truth. Evidence ledger cần ghi provenance và dependency.

**Bài 17:** Có thể gồm **traffic source/campaign**, **app version/device/OS**, **user intent/returning status**, **region/network**, hoặc **listing/category mix**. Chỉ cần nêu ba yếu tố có thể ảnh hưởng cả thành phần platform và outcome. Vì E1 không randomize platform, chênh lệch có thể bị confounding.

**Bài 18:** **Không.** E3 nếu hợp lệ hỗ trợ causal estimate cho **Android eligible users tham gia test, UI version đã thử, assignment policy và qualified-contact outcome trong 7 ngày**. Không tự áp dụng cho iOS, thị trường khác, mùa khác, hoặc retention 90 ngày; cần evidence/experiment riêng hoặc external-validity analysis.

**Bài 19:** Ví dụ: “**R1 — Chưa rollout B 100%:** Giữ A trong khi hoàn tất QA và chuẩn bị một randomized test đủ precision trên Android. F3/E3 có point estimate +2,5pp nhưng CI 95% từ −0,95pp tới +5,95pp; F4/E3 cho support estimate +1,2pp với CI −0,43pp tới +2,83pp. Đây là quyết định quản trị bất định, không phải kết luận B vô hiệu. Product owner chỉ cân nhắc mở rộng sau khi assignment, outcome maturity, guardrails và MPE được chốt.” Cần có owner, deadline và review condition.

**Bài 20:** Có thể chọn **usability research/prototype** dựa trên F2/E2; **funnel instrumentation audit** dựa trên F1/E1 và F3/E3; **powered randomized A/B** để estimate causal effect; hoặc **giữ A và theo dõi** khi chưa đủ bằng chứng. Full rollout là một lựa chọn nhưng hiện chưa được E3 hỗ trợ đủ precision/guardrail. Mỗi option cần effort, risk và evidence fit.

**Bài 21:** Cần ít nhất: (i) tỷ lệ qualified contact chuyển thành booking theo cohort; (ii) gross margin/contribution per booking hoặc giá trị downstream có định nghĩa; (iii) incremental support cost và severity; (iv) implementation/maintenance cost; (v) thời gian duy trì effect và volume eligible; (vi) refund/cancellation/cannibalization; (vii) uncertainty/counterfactual. Không nhân +2,5pp với một giá trị tự đặt rồi gọi là realized revenue.

**Bài 22:** MPE là **minimum practically important effect**, mức thay đổi nhỏ nhất đủ đáng để hành động sau chi phí/rủi ro. Chốt trước giúp tính sample size và tránh thay tiêu chuẩn sau khi nhìn dữ liệu; nó cũng phân biệt “statistically detectable” với “business useful”. MPE cần dựa vào unit economics, user experience, guardrails và decision horizon.

**Bài 23:** **PROPOSED** là đề xuất đã được trình bày; **ACCEPTED** là owner chấp thuận; **IMPLEMENTED** là hành động đã triển khai; **EVALUATED** là outcome sau hành động đã được đánh giá. Không gộp vì chấp thuận không bảo đảm thực thi, và thực thi không bảo đảm thành công.

**Bài 24:** **Không.** Chỉ thấy rate sau đổi tăng từ 9,9% lên 11%, tức **+1,1pp mô tả trước–sau**. Thay đổi có thể do seasonality, traffic mix, campaign, app version, logging hoặc xu hướng khác. Cần control/counterfactual phù hợp, chẳng hạn randomized A/B với metric/guardrail định trước, hoặc thiết kế quasi-experimental có giả định được kiểm tra.

**Bài 25:** Ví dụ 8 câu: “Product owner cần quyết định có mở rộng nút B cho người dùng Android trong chu kỳ tiếp theo hay không. Tôi khuyến nghị **chưa rollout 100%** từ pilot hiện tại và hoàn tất QA cùng một thử nghiệm đủ precision. E1 cho thấy Android contact rate 9,9% so iOS 15,15%, nhưng đây là chênh lệch mô tả có thể bị confounding. E2 ghi nhận 7/12 interviewees có chủ đích khó nhận ra CTA, chỉ là tín hiệu định tính. E3 cho estimate +2,5pp nhưng CI 95% khoảng −0,95pp đến +5,95pp; support estimate tăng +1,2pp và guardrail CI còn rộng. Các lựa chọn gồm giữ A, usability prototype, powered A/B hoặc rollout toàn bộ; rollout hiện có blast radius lớn hơn khi evidence chưa đủ. Product owner là decision owner, UX research lead và Analytics lead phụ trách các bước tiếp. Thành công đo bằng ITT qualified-contact users/assigned eligible users trong 7 ngày, cùng support/crash/transaction guardrails. Dữ liệu tổng hợp không chứng minh CTA là nguyên nhân của gap hoặc B chắc chắn cải thiện outcome.”

</details>

## 40. Checklist trước khi trình bày khuyến nghị

- [ ] Decision question nêu rõ **ai quyết định điều gì và khi nào**.
- [ ] Population, scope, platform, region và time window đã xác định.
- [ ] Alternatives bao gồm **giữ hiện trạng/không hành động**.
- [ ] Metric contract có grain, numerator, denominator, unit và window.
- [ ] Event definitions và business definitions được version hóa.
- [ ] Data source, query/protocol, as-of và timezone được lưu.
- [ ] Coverage, freshness, missingness và duplicate đã kiểm tra.
- [ ] Đơn vị phân tích khớp đơn vị randomization hoặc sampling.
- [ ] E1/E2/E3 có evidence ID và mô tả provenance.
- [ ] Các nguồn có phụ thuộc chung pipeline/sample đã được ghi nhận.
- [ ] Finding có ID, scope, số liệu và giới hạn.
- [ ] Finding phân biệt descriptive, qualitative, predictive, causal và normative.
- [ ] Không biến segment difference thành causal explanation.
- [ ] Không suy population prevalence từ purposive interview sample.
- [ ] Qualitative quotes được ẩn danh và giữ ngữ cảnh.
- [ ] Có ghi evidence trái chiều/negative cases.
- [ ] Primary metric và guardrails được báo cùng nhau.
- [ ] Sample size, effect estimate và CI có phương pháp rõ.
- [ ] Relative percent và percentage points không bị nhầm.
- [ ] CI rộng không bị diễn giải là “không có tác động”.
- [ ] Không kết luận equivalence khi chưa có equivalence design.
- [ ] Causal claim có assumptions/design và phạm vi.
- [ ] A/B có ITT denominator, assignment integrity và maturity checks.
- [ ] Có kiểm tra contamination/interference/missing outcomes.
- [ ] Recommendation ID liên kết tới finding IDs và evidence IDs.
- [ ] Link recommendation–finding có **semantic fit**, không chỉ trùng chủ đề.
- [ ] Recommendation ghi action, population, owner, deadline và preconditions.
- [ ] Recommendation nêu uncertainty và limitations quan trọng.
- [ ] Có ít nhất một lựa chọn thay thế và trade-off.
- [ ] Chi phí triển khai/vận hành và opportunity cost được cân nhắc.
- [ ] Benefit/cost có đúng unit, không double count.
- [ ] Assumptions kinh tế được ghi riêng khỏi observed data.
- [ ] Hard safety/privacy/legal/accessibility constraints được kiểm tra.
- [ ] Risk và reversibility/blast radius được xem xét.
- [ ] MPE và decision thresholds được xác định trước test tiếp theo.
- [ ] Learning plan có primary metric, guardrails, window và sample plan.
- [ ] Stop/rollback rules được định nghĩa trước và có owner.
- [ ] Decision owner có thẩm quyền được nêu rõ.
- [ ] Decision log phân biệt ACCEPTED, MODIFIED, DEFERRED và REJECTED.
- [ ] Recommendation status phân biệt PROPOSED, ACCEPTED, IMPLEMENTED và EVALUATED.
- [ ] Decision rationale được lưu, kể cả khi owner không chọn recommendation.
- [ ] Outcome review phân biệt observed change và causal effect.
- [ ] Có kế hoạch theo dõi guardrails và adverse outcomes.
- [ ] Findings cũ có version/status và không bị overwrite mất lịch sử.
- [ ] Evidence có review date và refresh trigger.
- [ ] Có peer review thử phá vỡ chuỗi lập luận.
- [ ] Memo tóm tắt recommendation và evidence mạnh nhất ở đầu.
- [ ] Không dùng từ ngữ mạnh hơn thiết kế hỗ trợ.
- [ ] Không mô tả dữ liệu tổng hợp như kết quả doanh nghiệp thật.
- [ ] PII và raw sensitive data không xuất hiện trong memo không cần thiết.
- [ ] Code/query/analysis version có thể tái lập.
- [ ] Các phép tính trong memo khớp evidence ledger và finding register.

## 41. Ghi nhớ

Một khuyến nghị có căn cứ cần trả lời **ba câu hỏi liên tiếp**:

1. **Ta quan sát được điều gì?** Nguồn, mẫu số, kỳ đo, method và uncertainty phải rõ.
2. **Bằng chứng cho phép kết luận điều gì?** Phân biệt mô tả, liên quan, dự báo và nhân quả; nêu giới hạn.
3. **Vì sao nên chọn hành động này?** So phương án, lợi ích, chi phí, rủi ro, điều kiện và cách đo sau triển khai.

Trong tình huống tổng hợp:

| Finding | Evidence | Điều có thể nói | Điều chưa thể nói |
| --- | --- | --- | --- |
| **F1** | **E1** | Android contact rate 9,9%, iOS 15,15%, gap mô tả 5,25pp | CTA/platform là nguyên nhân |
| **F2** | **E2** | 7/12 người phỏng vấn có chủ đích mô tả khó tìm CTA | 58,3% toàn bộ Android users gặp khó |
| **F3** | **E3** | A/B pilot estimate +2,5pp, CI Wald 95% −0,95pp đến +5,95pp | B chắc chắn làm tăng contact |
| **F4** | **E3** | Support estimate +1,2pp, CI −0,43pp đến +2,83pp | B chắc chắn không làm tăng support |

Các khuyến nghị được truy vết:

- **R1 ← F3/F4 ← E3:** chưa full-rollout B từ pilot hiện tại; cần QA và thử nghiệm đủ precision.
- **R2 ← F1/F2 ← E1/E2:** kiểm tra discoverability bằng usability tasks/prototype.
- **R3 ← F1/F3 ← E1/E3:** audit funnel và experiment integrity.
- **R4 ← F4 ← E3:** theo dõi support guardrails với tiêu chí định trước.

### 41.1. Nguyên tắc thực hành

- **Evidence before interpretation:** viết điều đã quan sát trước khi giải thích.
- **Claim matches design:** không nói nhân quả nếu thiết kế chỉ mô tả.
- **Trace every recommendation:** mỗi hành động phải có finding/evidence hoặc một nguồn lý do khác được ghi rõ.
- **Show uncertainty:** khoảng rộng và nguồn yếu phải được nhìn thấy trong quyết định.
- **Compare alternatives:** nêu lựa chọn, chi phí, rủi ro và hậu quả của không hành động.
- **Assign ownership:** ai quyết định, ai thực hiện và ai đánh giá kết quả?
- **Close the loop:** sau hành động, đo outcome và cập nhật evidence/finding/recommendation version.

Quy trình của **DATA_ANALYTICS** không kết thúc khi một slide có dòng “khuyến nghị”. Nó kết thúc khi người ra quyết định có thể **lần ngược từ hành động tới finding, từ finding tới nguồn, hiểu giới hạn của bằng chứng, chọn phương án có trách nhiệm và đánh giá lại kết quả sau đó**. Đó là cách biến phân tích dữ liệu thành quyết định có thể giải thích, kiểm tra và cải thiện theo thời gian.
