# Viết tóm tắt cho nhà tuyển dụng về phương pháp, giới hạn và giá trị dự kiến

> **Chương:** Hồ sơ năng lực Data Analyst  
> **Dịch vụ:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Vì sao portfolio cần một bản tóm tắt dành cho nhà tuyển dụng?

Nhà tuyển dụng thường xem nhiều hồ sơ trong thời gian ngắn. Họ cần hiểu nhanh:
- Bạn giải quyết câu hỏi kinh doanh nào?
- Bạn chịu trách nhiệm phần việc nào?
- Dữ liệu và phương pháp có đủ đáng tin không?
- Bạn hiểu giới hạn của kết quả đến đâu?
- Kết quả giúp người ra quyết định làm gì?
- Giá trị được đo thực tế hay mới là tiềm năng dự kiến?

Một portfolio tốt không chỉ liệt kê Python, SQL, R, dashboard hoặc thuật toán. Nó chứng minh cách bạn chuyển một câu hỏi chưa rõ thành phân tích có thể kiểm tra và một khuyến nghị có thể hành động.

Bản tóm tắt cho nhà tuyển dụng (recruiter-facing project summary) là phần giới thiệu ngắn giúp người đọc quyết định có nên xem sâu hơn. Nó cần đủ cụ thể để tạo niềm tin, nhưng không biến một dự án học tập thành thành tích kinh doanh chưa được xác nhận.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định mục tiêu của bản tóm tắt portfolio.
2. Viết câu mở đầu nêu câu hỏi và bối cảnh kinh doanh.
3. Mô tả vai trò cá nhân và phạm vi công việc.
4. Tóm tắt dữ liệu, grain, population và thời gian.
5. Chọn phương pháp phù hợp với câu hỏi.
6. Phân biệt kết quả mô tả, dự báo và nhân quả.
7. Nêu giới hạn có ảnh hưởng đến kết luận.
8. Phân biệt giá trị đã đạt được với giá trị dự kiến.
9. Tính scenario value minh bạch, có giả định.
10. Trình bày kết quả bằng ngôn ngữ dễ hiểu.
11. Tạo phiên bản ngắn cho CV/LinkedIn và phiên bản dài cho portfolio.
12. Bảo vệ quyền riêng tư và thông tin doanh nghiệp.
13. Làm cho dự án có thể tái lập và được review.
14. Dùng Python hoặc R để tạo bảng chỉ số minh họa.
15. Tự đánh giá chất lượng bản tóm tắt trước khi công bố.

## 3. Người tuyển dụng cần đọc được điều gì?

Một bản tóm tắt hiệu quả trả lời sáu câu hỏi theo thứ tự:

| Câu hỏi của người đọc | Thông tin cần có |
| --- | --- |
| Vấn đề là gì? | Business question, người dùng kết quả, phạm vi |
| Bạn làm gì? | Vai trò, ownership, đóng góp cá nhân |
| Dùng bằng chứng nào? | Nguồn dữ liệu, quy mô, thời gian, chất lượng |
| Phân tích ra sao? | Phương pháp và lý do chọn |
| Kết quả đáng tin đến đâu? | Findings, uncertainty, assumptions, limitations |
| Có ích gì? | Quyết định được hỗ trợ, giá trị thực tế hoặc scenario value |

Không cần đưa mọi chi tiết kỹ thuật vào phần mở đầu. Hãy đưa bằng chứng đủ để người đọc hiểu kết quả, sau đó liên kết tới notebook, query, dashboard hoặc tài liệu phương pháp nếu được phép chia sẻ.

## 4. Bắt đầu từ câu hỏi kinh doanh, không bắt đầu từ danh sách công cụ

Câu “Tôi dùng Python, pandas, seaborn và scikit-learn” chưa cho biết dự án giải quyết vấn đề nào.

Hãy chuyển thành câu hỏi cụ thể:
- Đội vận hành muốn biết nhóm booking nào có tỷ lệ hủy cao để ưu tiên điều tra.
- Marketing muốn so sánh hiệu quả kênh theo cùng định nghĩa conversion.
- Product muốn hiểu bước nào trong funnel có tỷ lệ rơi lớn nhất.
- Finance muốn đối soát dòng tiền và tìm nguyên nhân chênh lệch.
- Leadership muốn dự báo nhu cầu để lập kế hoạch năng lực.

Một câu hỏi tốt có:
- Đối tượng/phạm vi.
- Outcome hoặc metric.
- Khoảng thời gian.
- Đơn vị phân tích.
- Quyết định dự kiến được hỗ trợ.

Ví dụ: “Trong các booking đã đủ 7 ngày quan sát, nhóm nào có tỷ lệ hủy cao và có thể ưu tiên điều tra nguyên nhân?” rõ hơn “Phân tích booking bằng Python”.

## 5. Phân biệt business question, analytical question và decision

Ba lớp này liên kết nhưng khác nhau:

| Lớp | Ví dụ |
| --- | --- |
| Business question | Vì sao tỷ lệ hủy tăng và đội vận hành nên tập trung ở đâu? |
| Analytical question | Tỷ lệ hủy theo cohort, khu vực và lý do thay đổi thế nào sau khi kiểm tra dữ liệu? |
| Decision | Ưu tiên điều tra khu vực/partner nào; có cần thử nghiệm biện pháp hỗ trợ không? |

Một phân tích có thể trả lời analytical question nhưng chưa đủ để quyết định can thiệp. Bản tóm tắt cần nói rõ kết quả hỗ trợ bước nào và quyết định nào vẫn cần bằng chứng bổ sung.

## 6. Mô tả vai trò cá nhân chính xác

Nếu dự án nhóm, ghi rõ bạn thực hiện phần nào:
- Làm rõ yêu cầu và định nghĩa metric.
- Trích xuất dữ liệu bằng SQL.
- Làm sạch và kiểm tra chất lượng.
- Phân tích khám phá và trực quan hóa.
- Xây dựng/đánh giá mô hình.
- Diễn giải kết quả và đề xuất.
- Thiết kế dashboard hoặc tài liệu bàn giao.

Không nhận công việc của cả nhóm làm thành đóng góp cá nhân. Có thể viết “Tôi phụ trách thiết kế metric, truy vấn SQL và phân tích cohort; đồng đội xây pipeline và triển khai dashboard”. Phân định rõ giúp người tuyển dụng hiểu năng lực thực tế.

Nếu dự án là bài tập cá nhân, ghi “dự án cá nhân”, “case study mô phỏng” hoặc “phân tích trên dữ liệu công khai”. Không ngụ ý bạn từng làm tại doanh nghiệp nếu không đúng.

## 7. Mô tả dữ liệu đủ để đánh giá phạm vi

Nhà tuyển dụng không cần toàn bộ data dictionary trong phần tóm tắt, nhưng cần hiểu:
- Nguồn dữ liệu: công khai, mô phỏng, nội bộ được phép chia sẻ hay tổng hợp.
- Quy mô: số dòng, số entity hoặc số kỳ.
- Khoảng thời gian.
- Grain: một dòng là booking, event, customer, ngày hay giao dịch?
- Population và điều kiện eligibility.
- Các trường quan trọng.
- Mức độ missingness/duplicate hoặc vấn đề chất lượng có ảnh hưởng.

Ví dụ: “Phân tích 10.000 booking giả lập, mỗi booking một dòng sau khi chuẩn hóa trạng thái; cohort được theo dõi đủ 7 ngày.” Câu này giúp người đọc hiểu denominator và maturity.

Không đưa dữ liệu cá nhân, mã khách hàng, transaction reference hoặc thông tin bí mật vào portfolio. Nếu nguồn nội bộ không được phép công bố, hãy mô tả ở mức tổng hợp hoặc dùng dữ liệu mô phỏng tương đương.

## 8. Nêu phương pháp và lý do lựa chọn

Đừng chỉ liệt kê thuật toán. Giải thích ngắn vì sao phương pháp phù hợp:

| Câu hỏi | Phương pháp | Vì sao |
| --- | --- | --- |
| Tỷ lệ hủy có thay đổi? | Cohort analysis, proportion comparison | Giữ cùng population và cửa sổ quan sát |
| Nhóm nào có outcome khác? | Segment analysis, confidence intervals | Cho thấy khác biệt và uncertainty |
| Funnel rơi ở đâu? | Step conversion và cohort funnel | Định vị điểm mất người dùng |
| Nhu cầu sắp tới? | Time-series baseline và backtesting | Kiểm tra forecast ngoài mẫu |
| Yếu tố nào liên hệ với hủy? | Logistic regression hoặc tree model | Ước lượng/ranking association |
| Can thiệp có làm giảm hủy? | Randomized experiment hoặc causal design | Đánh giá tác động dưới giả định thiết kế |

Một phương pháp phức tạp không tự động tốt hơn. Baseline đơn giản, định nghĩa đúng và validation phù hợp thường tạo bằng chứng tốt hơn mô hình phức tạp nhưng không giải thích được.

## 9. Nêu quy trình phân tích theo logic có thể tái lập

Một câu tóm tắt có thể mô tả pipeline theo thứ tự:

1. Làm rõ câu hỏi và metric.
2. Xác định source, grain và population.
3. Kiểm tra chất lượng dữ liệu.
4. Tạo dataset phân tích.
5. Thực hiện EDA và phân tích chính.
6. Kiểm tra robustness/uncertainty.
7. Diễn giải kết quả theo phạm vi.
8. Đề xuất bước tiếp theo và cách đo hiệu quả.

Không cần kể mọi thao tác notebook. Chọn các bước thể hiện judgment và kỹ năng quan trọng nhất.

## 10. Kết quả cần cụ thể nhưng không phóng đại

Một kết quả tốt nêu:
- Metric và đơn vị.
- Nhóm/kỳ so sánh.
- Mức chênh hoặc hiệu ứng.
- Số quan sát/denominator.
- Bất định hoặc giới hạn chính.

Ví dụ: “Trong dữ liệu mô phỏng, tỷ lệ hủy 7 ngày ở nhóm A là 18% (360/2.000), so với 5,5% (440/8.000) ở các nhóm còn lại.” Đây là kết quả mô tả trong mẫu, không có nghĩa nhóm A gây ra hủy.

Tránh câu chung chung như “tìm ra insight quan trọng”, “tăng hiệu quả đáng kể” hoặc “tối ưu doanh thu” nếu không có metric và bằng chứng cụ thể.

## 11. Phân biệt mô tả, dự báo và nhân quả

| Loại kết quả | Có thể nói | Không được tự suy ra |
| --- | --- | --- |
| Descriptive | Nhóm A có tỷ lệ cao hơn trong dữ liệu quan sát | A gây ra hủy |
| Predictive | Mô hình dự báo xác suất hủy trên population/horizon đã đánh giá | Thay đổi feature sẽ làm giảm hủy |
| Causal | Ước lượng tác động của can thiệp theo thiết kế và giả định | Tác động chắc chắn áp dụng mọi nơi |
| Scenario | Nếu giả định X xảy ra, giá trị tính toán là Y | Y là lợi ích đã đạt được |

Đây là một trong những điểm nhà tuyển dụng có thể hỏi sâu. Thể hiện được ranh giới suy luận là dấu hiệu của tư duy phân tích trưởng thành.

## 12. Nêu giới hạn có ảnh hưởng đến quyết định

Không cần liệt kê mọi hạn chế nhỏ. Hãy chọn 2–4 giới hạn quan trọng nhất, chẳng hạn:
- Dữ liệu mô phỏng hoặc không đại diện population thật.
- Thiếu biến quan trọng như thời tiết, giá hoặc partner availability.
- Cohort chưa đủ maturity.
- Sample nhỏ ở một số segment.
- Missingness hoặc event tracking chưa ổn định.
- Phân tích quan sát nên không chứng minh nhân quả.
- Model chưa được đánh giá trên thời kỳ mới.
- Kết quả phụ thuộc giả định về chi phí hoặc năng suất.

Nêu giới hạn cùng tác động: “Dữ liệu không có lịch availability của partner nên chưa thể xác định nguyên nhân hủy; kết quả hiện dùng để ưu tiên điều tra, không dùng để tự động xử phạt partner.”

## 13. Giá trị đã đạt được khác với giá trị dự kiến

Phân biệt ba trạng thái:

- **Observed result:** điều đã đo trong dữ liệu, ví dụ 140 booking hủy trong cohort.
- **Realized impact:** thay đổi đã xảy ra sau khi hành động và được đo bằng thiết kế/đối chiếu phù hợp.
- **Expected/potential value:** lợi ích kịch bản nếu các giả định và hành động trong tương lai thành công.

Nếu chưa triển khai can thiệp, không viết “giảm 60 booking hủy” như một thành tích. Có thể viết “kịch bản minh họa cho thấy nếu giảm tỷ lệ hủy 3 điểm phần trăm trên 2.000 booking mục tiêu, có thể giữ lại khoảng 60 booking; cần pilot để kiểm chứng”.

## 14. Ca thực hành giả định: phân tích rủi ro hủy booking

**Tất cả số liệu trong ca này là giả định để học cách viết portfolio, không phải kết quả của một doanh nghiệp thật.**

Một nền tảng cho thuê muốn ưu tiên điều tra nhóm booking có nguy cơ hủy cao.

Dataset mô phỏng:
- 10.000 booking đã đủ 7 ngày theo dõi.
- Tổng số booking hủy: 800, tương ứng 8%.
- Nhóm A: 2.000 booking, 360 hủy, tỷ lệ 18%.
- Các nhóm còn lại: 8.000 booking, 440 hủy, tỷ lệ 5,5%.
- Phân tích dùng cohort, segment và logistic regression.
- Dữ liệu không có đầy đủ partner availability, thời tiết hoặc lịch bảo trì.
- Mô hình được đánh giá trên holdout theo thời gian; AUC giả định 0,72. Chỉ số này minh họa khả năng xếp hạng, không chứng minh xác suất đã calibrated hay mô hình có giá trị triển khai.

Câu hỏi:
- Nhóm A có tỷ lệ hủy cao hơn bao nhiêu?
- Có thể nói nhóm A gây ra hủy không?
- Nên đề xuất hành động nào?
- Có thể ước lượng giá trị dự kiến thế nào mà không biến nó thành lợi ích đã đạt?

## 15. Tính các chỉ số trong ca thực hành

Tỷ lệ hủy tổng:

\[
800/10.000=8\%
\]

Tỷ lệ nhóm A:

\[
360/2.000=18\%
\]

Tỷ lệ nhóm còn lại:

\[
440/8.000=5,5\%
\]

Chênh lệch tuyệt đối:

\[
18\%-5,5\%=12,5\text{ điểm phần trăm}
\]

Tỷ số tỷ lệ:

\[
18\%/5,5\%\approx3,27
\]

Nhóm A có tỷ lệ hủy quan sát cao hơn khoảng 3,27 lần. Đây là liên hệ trong dữ liệu giả định; cần kiểm tra confounding, chất lượng tracking, sample selection và các yếu tố khác trước khi giải thích nguyên nhân.

## 16. Từ phát hiện đến khuyến nghị có điều kiện

Khuyến nghị phù hợp với bằng chứng quan sát có thể là:
- Ưu tiên kiểm tra partner availability và lý do hủy ở nhóm A.
- Đối chiếu trạng thái booking với event log.
- Xác minh các yếu tố bị thiếu như thời tiết, lịch bảo trì hoặc loại tài sản.
- Chạy pilot hỗ trợ/nhắc xác nhận với nhóm đủ điều kiện.
- Đo outcome bằng thử nghiệm hoặc thiết kế đánh giá phù hợp.

Không nên khuyến nghị tự động giảm hiển thị hoặc phạt nhóm A chỉ vì tỷ lệ hủy quan sát cao. Một nhóm có thể có mix booking khác hoặc chịu điều kiện ngoại cảnh khác.


## 17. Tính giá trị dự kiến bằng scenario minh bạch

Giả sử team muốn thử một biện pháp hỗ trợ cho 2.000 booking thuộc nhóm A. Đặt các giả định minh họa:
- Baseline cancellation rate của nhóm A: 18%.
- Scenario sau can thiệp: 15%.
- Contribution margin giả định mỗi booking được giữ lại: 300.000 đồng.
- Chi phí triển khai/pilot: 5.000.000 đồng.

Số booking có thể giữ lại trong scenario:

\[
2.000\times(18\%-15\%)=60\text{ booking}
\]

Giá trị đóng góp gộp dự kiến:

\[
60\times300.000=18.000.000\text{ đồng}
\]

Giá trị ròng scenario sau chi phí pilot:

\[
18.000.000-5.000.000=13.000.000\text{ đồng}
\]

Đây không phải lợi ích đã đạt và cũng chưa phải causal estimate. Mức giảm 3 điểm phần trăm là giả định cần kiểm chứng bằng pilot. Nếu không có bằng chứng rằng can thiệp làm giảm hủy, hãy gọi đây là **scenario value** hoặc **potential value**, không gọi là ROI thực tế.

## 18. Sensitivity giúp không phụ thuộc một giả định duy nhất

Giả sử chi phí pilot vẫn là 5 triệu đồng và margin mỗi booking là 300.000 đồng:

| Mức giảm cancellation rate giả định | Booking giữ lại | Giá trị gộp | Giá trị ròng sau chi phí |
| ---: | ---: | ---: | ---: |
| 1 điểm phần trăm | 20 | 6 triệu | 1 triệu |
| 3 điểm phần trăm | 60 | 18 triệu | 13 triệu |
| 5 điểm phần trăm | 100 | 30 triệu | 25 triệu |

Bảng cho thấy giá trị dự kiến nhạy với hiệu quả can thiệp. Portfolio nên nêu range hoặc nhiều kịch bản nếu outcome chưa được xác minh. Không chỉ chọn kịch bản cao nhất để tạo ấn tượng.

Nếu contribution margin thay đổi theo loại booking, hãy tính theo phân phối margin phù hợp thay vì dùng một số bình quân không có căn cứ.

## 19. Nêu cách xác nhận giá trị sau khi triển khai

Muốn chuyển expected value thành realized impact, cần kế hoạch đo:
- Xác định eligibility và population.
- Chọn treatment/control hoặc phương pháp causal phù hợp.
- Định nghĩa primary outcome và guardrail metrics.
- Xác định thời gian theo dõi và maturity.
- Kiểm tra sample size/power nếu là experiment.
- Đo effect size và uncertainty.
- Trừ chi phí thực tế, kể cả chi phí vận hành.
- Theo dõi tác dụng phụ như support load hoặc partner churn.

Nếu không thể randomized, có thể dùng quasi-experimental design nhưng phải nêu giả định và kiểm tra robustness. Không so đơn giản trước/sau rồi khẳng định toàn bộ thay đổi do can thiệp.

## 20. Mẫu cấu trúc bản tóm tắt cho nhà tuyển dụng

Một bản tóm tắt 100–180 từ có thể theo cấu trúc:

1. **Problem:** câu hỏi kinh doanh.
2. **Role:** đóng góp cá nhân.
3. **Data:** nguồn, quy mô, grain và thời gian.
4. **Method:** cách phân tích và validation.
5. **Finding:** kết quả chính có số liệu.
6. **Limitations:** giới hạn quan trọng.
7. **Value/next step:** quyết định được hỗ trợ hoặc giá trị dự kiến có điều kiện.

Nếu dùng cho CV, rút xuống 2–3 bullet. Nếu dùng portfolio website/GitHub README, có thể mở rộng thêm links, biểu đồ, query và phương pháp.

## 21. Ví dụ bản tóm tắt hoàn chỉnh

**Ví dụ giả định để học cách viết, không phải thành tích thật:**

> Phân tích 10.000 booking mô phỏng để xác định nhóm cần ưu tiên điều tra tỷ lệ hủy. Tôi xây dựng định nghĩa cancellation trong 7 ngày, kiểm tra cohort maturity và chất lượng dữ liệu, sau đó dùng segment analysis và logistic regression với holdout theo thời gian. Nhóm A có tỷ lệ hủy 18% (360/2.000), so với 5,5% ở các nhóm còn lại; mô hình đạt AUC minh họa 0,72 trên holdout. Do dữ liệu thiếu partner availability và yếu tố ngoại cảnh, kết quả chỉ hỗ trợ ưu tiên điều tra, chưa chứng minh nguyên nhân hoặc tác động của can thiệp. Một scenario giảm 3 điểm phần trăm trên 2.000 booking tương đương 60 booking giữ lại và 18 triệu đồng contribution margin gộp theo giả định; cần pilot để xác minh.

Bản tóm tắt này cho biết câu hỏi, vai trò, dữ liệu, phương pháp, finding, limitation và expected value. Nó cũng nói rõ số liệu giả định và không biến scenario thành thành tích.

## 22. Phiên bản ngắn cho CV

Có thể rút gọn thành 2–3 bullet:

- Phân tích 10.000 booking mô phỏng bằng cohort/segment analysis để xác định nhóm A có cancellation rate 18% so với 5,5% ở nhóm còn lại.
- Xây logistic regression và đánh giá trên temporal holdout (AUC minh họa 0,72); ghi rõ giới hạn do thiếu partner availability và biến ngoại cảnh.
- Đề xuất pilot hỗ trợ nhóm rủi ro cao; scenario giảm 3 điểm phần trăm tương đương 60 booking giữ lại, cần thử nghiệm để xác nhận.

Nếu đây là dự án cá nhân, ghi rõ “case study mô phỏng” trong tên hoặc mô tả. Không để người đọc hiểu các số liệu là kết quả doanh nghiệp thật.

## 23. Viết tiêu đề dự án có thông tin

Tiêu đề nên nêu bài toán và kết quả phân tích, ví dụ:
- “Phân tích cohort và rủi ro hủy booking trên dữ liệu mô phỏng”.
- “Đối soát funnel conversion theo kênh và nhóm khách”.
- “Dự báo nhu cầu hỗ trợ và đánh giá sai số theo horizon”.
- “Phân tích A/B test: effect size, confidence interval và guardrails”.

Tránh tiêu đề chỉ có tên công cụ như “Pandas Project”, “Power BI Dashboard” hoặc “Machine Learning Model”. Công cụ nên nằm trong phần stack, không thay thế câu hỏi kinh doanh.

## 24. Cho biết mức độ sở hữu và độ trưởng thành của dự án

Dùng nhãn rõ ràng:
- **Personal project:** tự thực hiện trên dữ liệu công khai/mô phỏng.
- **Academic project:** bài tập hoặc đồ án trong chương trình học.
- **Team project:** dự án nhóm, nêu rõ vai trò.
- **Professional project:** công việc thực tế được phép mô tả/công bố.
- **Prototype:** bản thử nghiệm chưa triển khai.
- **Production:** đã vận hành thật và có monitoring, nếu đúng.

Không gắn nhãn production nếu notebook chỉ chạy trên máy cá nhân. Không gọi dashboard là “được doanh nghiệp sử dụng” nếu chưa có xác nhận.

## 25. Làm portfolio có thể kiểm tra được

Một cấu trúc repository gọn có thể gồm:

~~~text
booking-cancellation-analysis/
├── README.md
├── data/
│   └── README.md
├── sql/
│   ├── 01_metric_definition.sql
│   └── 02_cohort_summary.sql
├── notebooks/
│   ├── 01_data_quality.ipynb
│   └── 02_analysis_and_model.ipynb
├── src/
│   └── metrics.py
├── reports/
│   ├── executive_summary.md
│   └── figures/
├── tests/
│   └── test_metrics.py
└── requirements.txt
~~~

Không bắt buộc mọi dự án phải có đủ folder. Cấu trúc chỉ nên phản ánh những gì thực sự có. README trong data folder có thể giải thích cách lấy dữ liệu công khai hoặc tạo dữ liệu giả lập mà không commit file nhạy cảm.

README nên có:
- Business question.
- Data dictionary và nguồn.
- Setup/reproduce instructions.
- Metric definition.
- Methodology.
- Findings và limitations.
- Expected value assumptions.
- Links tới notebook/report.
- License và attribution của dataset.

## 26. Reproducibility làm tăng độ tin cậy

Một nhà tuyển dụng kỹ thuật có thể muốn xem bạn có tái lập kết quả không. Hãy lưu:
- Version Python/R và package.
- SQL/query version.
- Data snapshot hoặc cách tải dữ liệu.
- Random seed khi có stochastic procedure.
- Model configuration.
- Train/validation/test split.
- Metric definitions.
- Run instructions và expected outputs.

Nếu dữ liệu không thể công khai, cung cấp synthetic sample hoặc schema minh họa, không tải dữ liệu nội bộ lên GitHub. Mô tả rõ synthetic data không phải dữ liệu production.

## 27. Python: tạo bảng chỉ số cho bản tóm tắt

Ví dụ dùng dữ liệu giả định trong ca thực hành:

~~~python
import pandas as pd

segments = pd.DataFrame([
    ("A", 2000, 360),
    ("Other", 8000, 440),
], columns=["segment", "eligible", "cancelled"])

segments["cancellation_rate"] = (
    segments["cancelled"] / segments["eligible"]
)

segments["rate_pct"] = (
    segments["cancellation_rate"] * 100
).round(1)

print(segments)
~~~

Kết quả:
- A: 18%.
- Other: 5,5%.

Hãy hiển thị cả numerator và denominator. Một tỷ lệ không có sample size có thể tạo cảm giác chắc chắn hơn thực tế.

## 28. Python: tính scenario value mà không gọi nhầm là realized impact

~~~python
target_bookings = 2_000
baseline_rate = 0.18
scenario_rate = 0.15
contribution_margin = 300_000
pilot_cost = 5_000_000

bookings_retained_scenario = round(
    target_bookings * (baseline_rate - scenario_rate)
)

gross_value_scenario = (
    bookings_retained_scenario * contribution_margin
)

net_value_scenario = gross_value_scenario - pilot_cost

print({
    "bookings_retained_scenario": bookings_retained_scenario,
    "gross_value_scenario_vnd": gross_value_scenario,
    "net_value_scenario_vnd": net_value_scenario,
    "label": "scenario_only_not_realized_impact",
})
~~~

Kết quả scenario là 60 booking, 18 triệu đồng giá trị gộp và 13 triệu đồng sau chi phí giả định. Chỉ đổi nhãn thành realized impact khi đã có triển khai và phép đo phù hợp.

## 29. R: tạo bảng chỉ số cho portfolio

~~~r
segments <- data.frame(
  segment = c("A", "Other"),
  eligible = c(2000, 8000),
  cancelled = c(360, 440)
)

segments$cancellation_rate <- (
  segments$cancelled / segments$eligible
)

segments$rate_pct <- round(
  segments$cancellation_rate * 100,
  1
)

segments
~~~

Kết quả có cùng định nghĩa và denominator như ví dụ Python. Khi chuyển giữa công cụ, cần kiểm tra kiểu dữ liệu, NA handling, timezone và rounding để tránh số liệu khác nhau.

## 30. R: tính scenario value và hiển thị giả định

~~~r
target_bookings <- 2000
baseline_rate <- 0.18
scenario_rate <- 0.15
contribution_margin <- 300000
pilot_cost <- 5000000

bookings_retained <- round(
  target_bookings * (baseline_rate - scenario_rate)
)

gross_value <- bookings_retained * contribution_margin
net_value <- gross_value - pilot_cost

data.frame(
  bookings_retained_scenario = bookings_retained,
  gross_value_scenario = gross_value,
  pilot_cost_assumption = pilot_cost,
  net_value_scenario = net_value,
  interpretation = "Scenario only; not realized impact"
)
~~~

Đây là phép tính điều kiện theo input, không phải mô hình dự báo xác suất. Nếu rate change hoặc margin chưa có căn cứ, hãy trình bày range và người chịu trách nhiệm xác nhận giả định.

## 31. Cách nói về mô hình mà không gây hiểu nhầm

Nếu portfolio có model:
- Ghi target, prediction horizon và population.
- Nêu cách split dữ liệu.
- Báo metric phù hợp với base rate.
- Nêu baseline để so sánh.
- Kiểm tra calibration nếu dùng predicted probability.
- Nêu threshold và trade-off.
- Nêu drift hoặc giới hạn ngoài sample.

AUC không cho biết xác suất đã calibrated. Accuracy có thể gây hiểu nhầm khi lớp hiếm. Với cancellation rate 8%, một model dự đoán tất cả booking “không hủy” vẫn đạt accuracy 92% nhưng không phát hiện booking hủy nào. Chọn metric theo mục tiêu như precision, recall, PR AUC, calibration, expected cost và capacity.

## 32. Trình bày biểu đồ cho người không chuyên

Mỗi biểu đồ cần:
- Tiêu đề nêu thông điệp, không chỉ tên chart.
- Đơn vị, thời gian và denominator.
- Nguồn dữ liệu và filter.
- Chú giải dễ hiểu.
- Trục và thang đo phù hợp.
- Ghi rõ observed, forecast hay scenario.
- Nêu sample size hoặc uncertainty khi quan trọng.

Ví dụ tiêu đề tốt: “Nhóm A có cancellation rate 18%, cao hơn nhóm còn lại 5,5% trong cohort mô phỏng đã mature”. Tiêu đề này nói rõ nhóm, số liệu và phạm vi. Tránh tiêu đề “Cancellation Analysis” không nêu insight.

## 33. Viết phần giới hạn thành câu có tác động

Không viết “Dữ liệu có hạn chế” chung chung. Hãy viết:
- “Không có partner availability tại thời điểm booking nên chưa thể phân biệt partner unavailable với lựa chọn khách.”
- “Một số segment có sample nhỏ nên tỷ lệ biến động mạnh; kết quả segment chỉ dùng để định hướng điều tra.”
- “Dữ liệu mô phỏng không đại diện hành vi thị trường; không dùng ước lượng giá trị để lập ngân sách.”
- “Phân tích quan sát không chứng minh can thiệp sẽ làm giảm hủy; cần pilot có control.”
- “Model chưa được kiểm tra trên thời kỳ sau thay đổi policy nên khả năng generalize chưa xác nhận.”

Giới hạn tốt giúp nhà tuyển dụng thấy bạn biết điều gì dữ liệu chưa thể trả lời.

## 34. Bảo vệ dữ liệu và quyền sở hữu trí tuệ

Trước khi công bố portfolio:
- Kiểm tra quyền chia sẻ dataset và code.
- Xóa tên, email, số điện thoại, địa chỉ, booking ID và transaction reference.
- Không đưa secret, API key, connection string hoặc credential.
- Không chụp màn hình dashboard nội bộ có dữ liệu khách hàng.
- Không công bố logic kinh doanh hoặc giá hợp đồng mật.
- Dùng synthetic/aggregated data nếu cần.
- Kiểm tra metadata, notebook output và file history trước khi public.

Ẩn tên cột hoặc đổi ID không tự động làm dữ liệu vô danh. Một nhóm nhỏ hoặc tổ hợp thuộc tính hiếm vẫn có thể nhận diện cá nhân. Tuân theo policy và xin phép owner trước khi chia sẻ dữ liệu công việc.

## 35. Chuẩn bị để trả lời phỏng vấn từ bản tóm tắt

Nhà tuyển dụng có thể hỏi:
- Tại sao chọn metric này?
- Grain và denominator là gì?
- Bạn xử lý missingness/duplicate thế nào?
- Vì sao chọn phương pháp này thay vì baseline?
- Kết quả có uncertainty ra sao?
- Có thể kết luận nhân quả không?
- Giá trị dự kiến phụ thuộc giả định nào?
- Bạn sẽ thiết kế pilot ra sao?
- Nếu có thêm dữ liệu, bạn sẽ làm gì tiếp?

Hãy chuẩn bị câu trả lời dựa trên notebook và decision log. Không học thuộc một đoạn văn rồi không giải thích được phép tính phía sau.


## 36. Những lỗi thường gặp khi viết project summary

| Lỗi | Vì sao làm giảm độ tin cậy | Cách sửa |
| --- | --- | --- |
| Chỉ liệt kê công cụ | Không nói bạn giải quyết vấn đề gì | Mở đầu bằng business question |
| Không ghi vai trò | Không biết phần nào là đóng góp cá nhân | Nêu ownership cụ thể |
| Không mô tả grain | Không đánh giá được cách đếm | Nêu đơn vị quan sát |
| Chỉ nêu phần trăm | Không thấy quy mô mẫu | Ghi numerator/denominator |
| Gọi association là causation | Phóng đại suy luận | Dùng ngôn ngữ mô tả đúng |
| Chỉ chọn metric đẹp | Có thể che trade-off | Nêu baseline và guardrails |
| Không có limitation | Tạo cảm giác chắc chắn giả | Chọn giới hạn ảnh hưởng quyết định |
| Expected value thành realized impact | Gây hiểu nhầm thành tích | Gắn nhãn scenario và giả định |
| Chọn scenario thuận lợi nhất | Làm giá trị thiếu cân bằng | Báo sensitivity/range |
| Dùng AUC làm bằng chứng lợi ích | AUC không đo trực tiếp business impact | Nối model với decision/pilot |
| Dùng accuracy khi class imbalance | Có thể model vô dụng vẫn accuracy cao | Báo precision/recall/PR AUC |
| Không có baseline | Không biết phương pháp tốt hơn gì | So với rule/model đơn giản |
| Không nêu thời gian | Kết quả không rõ phạm vi | Ghi cohort, cutoff và horizon |
| Đưa số liệu nội bộ lên public | Có thể lộ thông tin | Xin phép hoặc dùng dữ liệu mô phỏng |
| Nhận công của nhóm | Sai sự thật về ownership | Nêu rõ phần cá nhân |
| Tuyên bố production cho prototype | Phóng đại mức trưởng thành | Ghi prototype/personal project |
| README thiếu cách chạy | Người khác không kiểm chứng được | Ghi setup và reproducibility |
| Dùng quá nhiều thuật ngữ | Người không chuyên khó hiểu | Dịch thuật ngữ và giải thích ngắn |
| Viết quá dài ở phần mở đầu | Người đọc khó nắm ý chính | Summary ngắn, chi tiết ở phần sau |

## 37. Checklist biên tập trước khi công bố

~~~text
A. BUSINESS / ROLE
[ ] Câu hỏi kinh doanh được viết cụ thể.
[ ] Người dùng kết quả và quyết định được hỗ trợ đã rõ.
[ ] Vai trò cá nhân và phần việc nhóm được phân biệt.
[ ] Dự án được gắn nhãn personal/academic/team/professional/prototype/production đúng.

B. DATA / METHOD
[ ] Nguồn, thời gian, quy mô, grain và population được nêu.
[ ] Metric, numerator, denominator và maturity được định nghĩa.
[ ] Phương pháp gắn với câu hỏi, có baseline phù hợp.
[ ] Validation, holdout hoặc backtest được mô tả đúng.
[ ] Kết quả có sample size và uncertainty khi cần.

C. FINDING / LIMITATIONS / VALUE
[ ] Finding có số liệu và đơn vị.
[ ] Mô tả, dự báo, nhân quả và scenario được phân biệt.
[ ] Giới hạn quan trọng được nêu cùng tác động.
[ ] Expected value có công thức và assumptions.
[ ] Realized impact chỉ được nêu khi đã đo sau triển khai.
[ ] Có guardrail và kế hoạch xác nhận giá trị.

D. PRESENTATION / GOVERNANCE
[ ] Bản tóm tắt có độ dài phù hợp người đọc.
[ ] Tiêu đề nêu bài toán thay vì chỉ nêu công cụ.
[ ] README và hướng dẫn tái lập đủ rõ.
[ ] Không có dữ liệu cá nhân, credential hoặc thông tin mật.
[ ] Dataset/license/attribution được ghi.
[ ] Notebook output và file history đã kiểm tra.
[ ] Các con số trong summary khớp với notebook/report.
~~~

## 38. Bài tập thực hành

Dùng ca mô phỏng ở mục 14:
- 10.000 booking đã đủ 7 ngày quan sát.
- Tổng hủy 800, tương ứng 8%.
- Nhóm A: 2.000 booking, 360 hủy, tỷ lệ 18%.
- Nhóm còn lại: 8.000 booking, 440 hủy, tỷ lệ 5,5%.
- AUC holdout minh họa: 0,72.
- Scenario: 2.000 booking mục tiêu, tỷ lệ từ 18% xuống 15%, margin 300.000 đồng/booking giữ lại, chi phí pilot 5 triệu đồng.

Trả lời trước khi xem đáp án.

### A. Business question và phương pháp

1. Viết lại câu hỏi “Phân tích booking bằng Python” thành business question cụ thể.
2. Phân biệt business question, analytical question và decision.
3. Nêu ba thông tin về grain/population cần ghi.
4. Vì sao phải nêu vai trò cá nhân trong dự án nhóm?
5. Chọn một phương pháp phù hợp để so sánh tỷ lệ hủy giữa nhóm A và nhóm còn lại.
6. Vì sao temporal holdout có thể phù hợp hơn random split cho dữ liệu thời gian?
7. AUC 0,72 có thể nói điều gì và không thể nói điều gì?
8. Nêu hai giới hạn của dữ liệu mô phỏng.

### B. Finding và value

9. Tính cancellation rate toàn bộ dataset.
10. Tính tỷ lệ hủy của nhóm A.
11. Tính tỷ lệ hủy của nhóm còn lại.
12. Tính chênh lệch tuyệt đối theo điểm phần trăm.
13. Tính tỷ số tỷ lệ giữa nhóm A và nhóm còn lại.
14. Nếu tỷ lệ nhóm A giảm từ 18% xuống 15%, số booking giữ lại theo scenario là bao nhiêu?
15. Tính giá trị đóng góp gộp scenario.
16. Tính giá trị ròng scenario sau chi phí pilot.
17. Vì sao không được gọi 13 triệu đồng là realized impact?
18. Nếu mức giảm chỉ 1 điểm phần trăm, giá trị ròng scenario là bao nhiêu?

### C. Communication và governance

19. Viết một limitation có tác động tới quyết định từ việc thiếu partner availability.
20. Nêu bốn mục cần có trong README để người khác tái lập.
21. Vì sao không được công bố booking ID hoặc dashboard nội bộ?
22. Viết một câu phân biệt association với causal effect.
23. Nêu ba câu hỏi nhà tuyển dụng có thể hỏi về model.
24. Vì sao phải báo numerator/denominator bên cạnh tỷ lệ?
25. Viết bản tóm tắt 100–150 từ có problem, role, data, method, finding, limitation và expected value; ghi rõ dữ liệu là mô phỏng.

## 39. Đáp án và hướng suy luận

1. Ví dụ: “Trong booking đã đủ 7 ngày, nhóm nào có cancellation rate cao và nên ưu tiên điều tra ở đâu?”
2. Business question nêu vấn đề; analytical question xác định phân tích cần làm; decision là hành động được hỗ trợ.
3. Một dòng là gì, population/eligibility nào, khoảng thời gian/cohort và maturity.
4. Để người đọc hiểu năng lực thực sự của bạn và không nhận công của người khác.
5. So sánh hai tỷ lệ kèm CI/effect size; phân tích theo segment và kiểm tra điều kiện độc lập.
6. Vì random split có thể đưa tương lai vào train và quá khứ vào test, không phản ánh cách model được dùng.
7. AUC 0,72 phản ánh khả năng xếp hạng tương đối trên holdout giả định; không chứng minh calibration, causal effect hoặc lợi ích tài chính.
8. Không đại diện thị trường thật; quy trình tạo dữ liệu có thể không phản ánh missingness, noise hoặc confounding thực tế.
9. 800/10.000 = 8%.
10. 360/2.000 = 18%.
11. 440/8.000 = 5,5%.
12. 18% − 5,5% = 12,5 điểm phần trăm.
13. 18/5,5 ≈ 3,27 lần.
14. 2.000 × (0,18 − 0,15) = 60 booking.
15. 60 × 300.000 = 18.000.000 đồng.
16. 18.000.000 − 5.000.000 = 13.000.000 đồng.
17. Vì mức giảm 3 điểm phần trăm chưa được quan sát sau can thiệp; đây là giả định scenario, cần pilot để kiểm chứng.
18. 2.000 × 1% = 20 booking; gross 6 triệu; net sau 5 triệu chi phí là 1 triệu đồng.
19. Ví dụ: “Không có partner availability tại thời điểm booking nên chưa thể xác định nhóm A hủy do đối tác không sẵn sàng hay do yếu tố khác; kết quả chỉ dùng để ưu tiên điều tra.”
20. Business question, nguồn/dictionary, setup/reproduce instructions, metric/method, findings/limitations và license/attribution (nêu ít nhất bốn).
21. Có thể tiết lộ dữ liệu cá nhân hoặc thông tin kinh doanh mật; cần xin phép hoặc dùng synthetic/aggregated data.
22. Ví dụ: “Nhóm A có tỷ lệ hủy cao hơn trong dữ liệu quan sát; điều này chưa chứng minh thuộc tính nhóm A gây ra hủy.”
23. Vì sao chọn metric; cách split; baseline; calibration; threshold; class imbalance; drift; uncertainty (nêu ba).
24. Vì tỷ lệ riêng lẻ không cho thấy sample size và độ ổn định; cùng 18% có thể là 9/50 hoặc 1.800/10.000.
25. Bản viết cần ghi rõ dữ liệu mô phỏng, vai trò cá nhân, phương pháp, finding, giới hạn và scenario value; không trình bày scenario như kết quả đã đạt.

## 40. Kết luận: tóm tắt tốt thể hiện cả năng lực lẫn sự trung thực

Một bản tóm tắt cho nhà tuyển dụng không phải danh sách công cụ hay lời quảng cáo. Nó cho thấy bạn hiểu câu hỏi kinh doanh, xác định đúng dữ liệu và metric, chọn phương pháp phù hợp, kiểm tra bằng chứng và giải thích giới hạn. Con số có ý nghĩa khi đi cùng denominator, thời gian, phạm vi và uncertainty.

Giá trị dự kiến cần được tách khỏi lợi ích đã đạt. Trong ca mô phỏng, scenario giảm 3 điểm phần trăm trên 2.000 booking tạo ra 60 booking giữ lại và 18 triệu đồng contribution margin gộp theo giả định; sau chi phí pilot là 13 triệu đồng. Đây là kịch bản cần thử nghiệm, không phải thành tích thực tế. Chỉ sau khi triển khai và đo bằng thiết kế phù hợp mới có thể báo realized impact.

Hãy để nhà tuyển dụng thấy ba điều: **bạn đã làm gì, bằng chứng hỗ trợ kết luận đến đâu và bước tiếp theo có thể tạo giá trị như thế nào**. Một portfolio đáng tin không cần phóng đại; nó cần rõ ràng, có thể kiểm tra và trung thực về điều chưa biết.

**Thông điệp cuối:** Viết để người đọc hiểu cách bạn suy nghĩ và ra quyết định cùng dữ liệu, không chỉ biết bạn từng mở công cụ nào.

