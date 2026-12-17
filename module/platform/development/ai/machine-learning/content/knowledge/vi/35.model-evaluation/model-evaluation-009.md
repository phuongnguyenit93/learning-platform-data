# Phân biệt metric offline với kết quả sử dụng thực tế

## 1. Vì sao mô hình có điểm offline cao vẫn có thể thất bại khi triển khai?

Một nhóm xây dựng hệ thống xếp hạng kết quả tìm kiếm. Trên tập dữ liệu gán nhãn, mô hình mới đạt NDCG@10 cao hơn mô hình cũ 8%. Nhóm triển khai và kỳ vọng người dùng tìm thấy thông tin nhanh hơn. Tuy nhiên, sau khi đưa vào sản phẩm, tỷ lệ tìm kiếm không có kết quả phù hợp tăng, số lần người dùng sửa truy vấn tăng và thời gian tải trang dài hơn. Mô hình đã sắp xếp tốt hơn theo nhãn offline, nhưng trải nghiệm thực tế lại kém đi.

Đây là khác biệt giữa **offline metrics (chỉ số đánh giá ngoại tuyến)** và **online outcomes (kết quả sử dụng thực tế)**.

Offline metrics được tính trên một tập dữ liệu cố định, thường là dữ liệu lịch sử đã có nhãn. Chúng giúp so sánh mô hình trong điều kiện kiểm soát, lặp lại được và ít tốn chi phí. Online outcomes được đo khi hệ thống thực sự phục vụ người dùng hoặc quy trình vận hành, bao gồm hành vi, kết quả nghiệp vụ, chi phí, độ trễ và các tác động ngoài dự đoán.

Hai loại phép đo liên quan nhưng không thể thay thế nhau. Offline metric tốt là bằng chứng hữu ích để chọn ứng viên; nó không tự chứng minh rằng thay đổi mô hình sẽ cải thiện sản phẩm. Muốn xác định tác động thực tế, cần thiết kế phép đo online phù hợp, thường bằng thử nghiệm có đối chứng.

Trong module **AI_MACHINE_LEARNING**, người học chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình, phân tích sai số và khả năng khái quát hóa. Bài học này nối đánh giá mô hình với kết quả người dùng và nghiệp vụ: định nghĩa metric đúng, thiết kế A/B test, theo dõi guardrail và giải thích khoảng cách giữa hiệu năng offline với online.

Sau bài học, người học có thể:

1. Phân biệt offline metric, online metric và outcome nghiệp vụ.
2. Giải thích vì sao điểm offline cao không bảo đảm tác động tích cực khi triển khai.
3. Chọn metric phù hợp với loại bài toán và quyết định thực tế.
4. Định nghĩa đơn vị đo, mẫu số, cửa sổ thời gian và quy tắc attribution.
5. Thiết kế A/B test với randomization unit, primary metric và guardrail metrics.
6. Diễn giải absolute lift, relative lift, confidence interval và statistical significance.
7. Nhận diện novelty effect, position bias, selection bias và feedback loop.
8. Triển khai staged rollout, canary và monitoring.
9. Phân tích kết quả theo nhóm, thời gian và chi phí vận hành.
10. Xây dựng quy trình quyết định dựa trên bằng chứng offline và online.

## 2. Offline metrics và online outcomes

### 2.1. Offline metrics

Offline metric đo chất lượng mô hình trên dữ liệu đã thu thập, thường theo một protocol cố định:

- Accuracy, Precision, Recall, F1, ROC-AUC hoặc PR-AUC cho classification.
- MAE, RMSE, WAPE hoặc pinball loss cho forecasting.
- NDCG@K, MAP@K, Recall@K hoặc MRR cho ranking/recommendation.
- BLEU, ROUGE, exact match hoặc human preference trên bộ đánh giá cho NLP/generation.
- Calibration error, Brier score hoặc log loss cho xác suất dự đoán.

Ưu điểm:
- Có thể tính trước khi triển khai.
- So sánh nhiều mô hình trên cùng tập dữ liệu.
- Dễ tái lập nếu split và protocol được cố định.
- Ít rủi ro cho người dùng và chi phí thấp hơn thử nghiệm online.
- Hữu ích cho debugging, ablation và phân tích lỗi.

Giới hạn:
- Phụ thuộc chất lượng và tính đại diện của dataset.
- Nhãn offline có thể không phản ánh sở thích hoặc kết quả thật.
- Không đo đầy đủ giao diện, latency, adoption và tác động hệ thống.
- Dữ liệu lịch sử được tạo bởi chính sách cũ, không nhất thiết phản ánh phản ứng với mô hình mới.
- Có thể bị data leakage hoặc selection bias.

### 2.2. Online metrics

Online metric được đo khi mô hình hoặc hệ thống chạy trong môi trường thực tế. Ví dụ:

- Tỷ lệ chuyển đổi, doanh thu hoặc giá trị đơn hàng trên người dùng đủ điều kiện.
- Tỷ lệ tìm kiếm thành công, số lần sửa truy vấn hoặc thời gian hoàn thành tác vụ.
- Tỷ lệ click, add-to-cart, mua hàng, quay lại hoặc giữ chân.
- Tỷ lệ phát hiện gian lận thực tế, tổn thất gian lận và tỷ lệ từ chối nhầm.
- Tỷ lệ ticket được giải quyết, thời gian xử lý và tỷ lệ phải chuyển cho nhân viên.
- Latency, error rate, uptime, chi phí inference và tải hệ thống.

Online metric có thể đo gần với hành vi thực tế hơn, nhưng chịu ảnh hưởng của nhiều yếu tố: mùa vụ, chiến dịch, giá, giao diện, đối thủ, thay đổi chính sách và cách người dùng tương tác.

### 2.3. Business outcome

Outcome nghiệp vụ mô tả kết quả mà tổ chức thực sự muốn cải thiện, ví dụ:
- Tăng số tác vụ hoàn tất thành công.
- Giảm tổn thất do gian lận.
- Giảm thời gian chờ hoặc chi phí vận hành.
- Tăng tỷ lệ khách hàng duy trì sử dụng.
- Giảm tỷ lệ lỗi hoặc quyết định gây hại.
- Tăng doanh thu bền vững thay vì chỉ tăng lượt click.

Một online metric có thể chỉ là proxy của outcome. Ví dụ CTR tăng không nhất thiết doanh thu hoặc mức hài lòng tăng. Do đó cần chọn metric gần outcome nhất có thể và đo các guardrail liên quan.

### 2.4. Bảng phân biệt

| Khía cạnh | Offline metric | Online metric/outcome |
| --- | --- | --- |
| Nguồn dữ liệu | Dataset lịch sử hoặc benchmark | Tương tác và vận hành thực |
| Bối cảnh | Cố định, tái lập | Thay đổi theo người dùng và thời điểm |
| Mục tiêu | Đo chất lượng dự đoán theo nhãn | Đo tác động khi dùng hệ thống |
| Chi phí | Thường thấp hơn | Có thể cao, cần thiết kế thử nghiệm |
| Rủi ro | Leakage, label bias, split không đại diện | Confounding, interference, novelty, logging lỗi |
| Ví dụ | NDCG@10, PR-AUC, MAE | Conversion/user, fraud loss, task success, latency |
| Kết luận | Ứng viên có chất lượng trên benchmark | Thay đổi có tạo tác động thực tế hay không |

## 3. Vì sao offline và online có thể khác nhau?

### 3.1. Nhãn offline chỉ là đại diện cho mục tiêu

Nhãn thường được tạo từ:
- Quyết định của chuyên gia.
- Click hoặc hành vi lịch sử.
- Quy tắc nghiệp vụ.
- Một tập benchmark được tuyển chọn.
- Kết quả quan sát được trong một khoảng thời gian.

Nhãn có thể thiếu ngữ cảnh hoặc không đo trực tiếp outcome. Ví dụ click không đồng nghĩa người dùng hài lòng; một bài viết được click có thể khiến người dùng thoát ngay vì nội dung không hữu ích.

### 3.2. Dữ liệu lịch sử phản ánh chính sách cũ

Mô hình mới được đánh giá trên dữ liệu do hệ thống cũ tạo ra. Nếu hệ thống cũ chỉ hiển thị một số loại nội dung, dữ liệu không có phản hồi cho các lựa chọn chưa từng được hiển thị.

Ví dụ recommendation:
- Sản phẩm được xếp hạng cao thường nhận nhiều impression và click.
- Sản phẩm ở cuối danh sách ít được nhìn thấy.
- Mô hình học từ click có thể học lại thiên lệch vị trí của hệ thống cũ.

Offline replay có thể đánh giá sai mô hình mới nếu không xử lý exposure/propensity và selection bias.

### 3.3. Người dùng thay đổi hành vi khi hệ thống thay đổi

Khi một hệ thống được triển khai, người dùng có thể:
- Click vào nội dung mới lạ trong vài ngày đầu.
- Thay đổi truy vấn vì kết quả tìm kiếm khác.
- Học cách tương tác với giao diện.
- Bỏ qua gợi ý sau khi quen.
- Phản ứng với thay đổi giá, thời gian hoặc thứ tự.

Vì vậy, kết quả trong giai đoạn đầu có thể khác kết quả dài hạn.

### 3.4. Model metric không bao phủ toàn hệ thống

Mô hình có thể cải thiện chất lượng dự đoán nhưng hệ thống vẫn tệ hơn do:
- Inference latency tăng.
- Feature service chậm hoặc lỗi.
- Tỷ lệ timeout cao.
- Kết quả không phù hợp giao diện.
- Nội dung bị lặp.
- Nhân viên vận hành không tin hoặc không sử dụng gợi ý.
- Chi phí phục vụ tăng vượt lợi ích.

Online outcome chịu ảnh hưởng của cả model, data pipeline, serving, UI, quy trình và người dùng.

### 3.5. Distribution shift

Phân phối production có thể khác offline test:
- Người dùng mới hoặc vùng mới.
- Mùa vụ và chiến dịch mới.
- Hành vi thay đổi sau khi ra mắt.
- Đối thủ hoặc chính sách thay đổi.
- Sensor hoặc nguồn dữ liệu thay đổi.

Offline test chỉ phản ánh phân phối mà nó đại diện. Cần theo dõi drift và đánh giá theo thời gian.

### 3.6. Threshold và capacity làm thay đổi outcome

Một classifier có ROC-AUC cao vẫn có thể tạo kết quả nghiệp vụ kém nếu threshold không phù hợp. Ví dụ mô hình phát hiện gian lận có recall cao nhưng gửi quá nhiều giao dịch hợp lệ đến đội điều tra, vượt quá capacity và làm tăng thời gian xử lý.

Online outcome phụ thuộc threshold, chính sách xử lý, nguồn lực và chi phí của từng loại lỗi, không chỉ ranking score.

## 4. Chọn metric gắn với quyết định thực tế

### 4.1. Bắt đầu từ quyết định

Trước khi chọn metric, hãy hỏi:
1. Ai sử dụng dự đoán?
2. Dự đoán được đưa ra vào thời điểm nào?
3. Dự đoán thay đổi hành động nào?
4. Hành động đó tạo ra outcome gì?
5. Chi phí của false positive, false negative và không hành động là bao nhiêu?
6. Outcome được quan sát sau bao lâu?

Metric phải phản ánh quyết định và chi phí, không chỉ dễ tính.

### 4.2. Classification

| Offline metric | Online outcome cần xem |
| --- | --- |
| Precision/Recall | Tỷ lệ cảnh báo đúng, số trường hợp bỏ sót |
| PR-AUC/ROC-AUC | Chất lượng xếp hạng trước khi chọn threshold |
| Calibration/Brier score | Độ tin cậy của xác suất trong quyết định |
| Confusion matrix | Chi phí false positive/false negative theo quy trình |
| Recall tại một FPR | Số phát hiện ở mức cảnh báo đội vận hành chịu được |

Ví dụ fraud detection:
- Offline: PR-AUC, recall tại false positive rate giới hạn, calibration.
- Online: fraud loss trên giao dịch đủ điều kiện, tỷ lệ giao dịch hợp lệ bị chặn, số case điều tra mỗi ngày, thời gian xử lý và khiếu nại.

### 4.3. Ranking và recommendation

| Offline metric | Online outcome cần xem |
| --- | --- |
| NDCG@K/MAP@K | Search success, task completion |
| Recall@K | Tỷ lệ tìm thấy nội dung/sản phẩm hữu ích |
| MRR | Thời gian hoặc số bước để tìm kết quả phù hợp |
| CTR trên log lịch sử | Conversion, revenue, retention và satisfaction |
| Diversity/coverage offline | Mức độ khám phá, nội dung lặp và phân bổ exposure |

CTR có thể tăng vì nội dung gây tò mò hoặc clickbait. Cần xem thêm dwell time có ý nghĩa, task success, conversion, complaint và retention.

### 4.4. Forecasting

| Offline metric | Online outcome cần xem |
| --- | --- |
| MAE/RMSE | Chi phí sai lệch trong kế hoạch |
| WAPE | Sai số tương đối theo tổng nhu cầu |
| Pinball loss | Chất lượng quantile forecast |
| Interval coverage/width | Stockout, overstock và service level |
| Forecast bias | Chi phí thiếu hoặc dư nguồn lực |

Dự báo tồn kho có MAE tốt hơn chưa chắc giảm stockout nếu sai số tập trung vào sản phẩm quan trọng hoặc thời điểm cao điểm. Outcome cần cân nhắc cost-weighted errors.

### 4.5. NLP và hệ thống sinh nội dung

| Offline metric | Online outcome cần xem |
| --- | --- |
| BLEU/ROUGE/Exact Match | Tỷ lệ tác vụ hoàn tất |
| Human preference benchmark | Mức hài lòng hoặc đánh giá của người dùng |
| Factuality score | Tỷ lệ câu trả lời cần sửa hoặc gây hậu quả |
| Safety benchmark | Tỷ lệ sự cố và escalation |
| Response quality | Thời gian hoàn thành, số lượt trao đổi, tỷ lệ chuyển nhân viên |

Một câu trả lời ngắn có thể có ROUGE thấp nhưng giải quyết vấn đề tốt; ngược lại câu trả lời giống reference có thể không hữu ích trong ngữ cảnh thực tế.

### 4.6. Metric phải có định nghĩa đo lường

Với mỗi metric, ghi rõ:
- Tên và mục đích.
- Đơn vị đo: user, session, request, transaction, device hay order.
- Tử số và mẫu số.
- Population đủ điều kiện.
- Cửa sổ attribution.
- Thời điểm bắt đầu/kết thúc đo.
- Quy tắc loại trừ.
- Nguồn log và độ trễ dữ liệu.
- Hướng tốt hơn (tăng hay giảm).
- Phân khúc quan trọng.

Ví dụ “conversion rate” không đủ rõ. Cần biết conversion trên user hay session, tính trong 1 ngày hay 7 ngày, tính từ lần nhìn thấy hay lần click, và user không có cơ hội nhìn thấy feature có nằm trong mẫu số hay không.

## 5. Đo outcome theo funnel

Một sản phẩm thường có nhiều bước giữa model output và outcome cuối:

**Eligible → Exposed → Engaged → Action → Outcome**

Ví dụ recommendation:
1. Eligible: người dùng đủ điều kiện nhận recommendation.
2. Exposed: recommendation thực sự được hiển thị.
3. Engaged: người dùng click hoặc tương tác.
4. Action: thêm vào giỏ hoặc bắt đầu tác vụ.
5. Outcome: mua hàng, hoàn tất tác vụ hoặc quay lại.

Mỗi bước có metric riêng:
- Exposure rate.
- CTR.
- Add-to-cart rate.
- Purchase conversion.
- Revenue per eligible user.
- Retention.

Nếu chỉ đo CTR, hệ thống có thể tăng click nhưng không tăng mua hàng. Nếu chỉ đo purchase conversion, có thể bỏ qua thay đổi exposure hoặc latency. Cần xem funnel để hiểu cơ chế tác động.

### 5.1. Denominator và population

Giả sử treatment làm tăng tỷ lệ người nhìn thấy recommendation vì UI thay đổi. Conversion trên exposed users có thể tăng hoặc giảm do composition của nhóm exposed thay đổi. Conversion trên eligible users theo assignment (intention-to-treat) thường phù hợp hơn để ước lượng tác động của việc phân vào treatment.

Tỷ lệ trên exposed users có thể hữu ích để chẩn đoán funnel, nhưng exposed là biến sau treatment; so sánh trực tiếp exposed-only có thể tạo selection bias.

### 5.2. Attribution window

Nếu conversion xảy ra sau nhiều ngày, phải định nghĩa cửa sổ ghi nhận. Cửa sổ dài hơn có thể tăng số conversion được gán cho treatment nhưng cũng tăng nguy cơ ghi nhận những hành vi không còn liên quan.

Dùng cùng attribution window cho control và treatment, và chờ đủ thời gian trưởng thành của outcome trước khi chốt kết quả.

## 6. A/B testing để đo tác động thực tế

### 6.1. Ý tưởng

A/B test là thử nghiệm ngẫu nhiên có đối chứng:
- **Control (A):** nhóm dùng phiên bản hiện tại.
- **Treatment (B):** nhóm dùng mô hình hoặc trải nghiệm mới.

Người dùng hoặc đơn vị thử nghiệm được phân ngẫu nhiên vào hai nhóm. Nếu randomization và đo lường được thực hiện đúng, khác biệt trung bình giữa hai nhóm có thể ước lượng tác động nhân quả của treatment trong population và giai đoạn thử nghiệm.

### 6.2. Vì sao không chỉ so sánh trước và sau?

Giả sử doanh thu tăng 5% sau khi triển khai mô hình mới. Trong cùng thời gian có thể:
- Bắt đầu chiến dịch giảm giá.
- Vào mùa cao điểm.
- Có thay đổi traffic.
- Đối thủ tăng giá.
- Cơ cấu khách hàng thay đổi.

So sánh trước/sau không tách được các yếu tố này khỏi tác động mô hình. Randomized control giúp hai nhóm chịu ảnh hưởng của điều kiện chung trong cùng thời gian.

### 6.3. Randomization unit

Đơn vị ngẫu nhiên hóa có thể là:
- User.
- Account/household.
- Session.
- Store/region.
- Device.
- Cluster như team hoặc branch.

Chọn unit theo cách treatment được áp dụng và mức độ tương tác giữa các đơn vị. Nếu một user dùng nhiều thiết bị, randomize theo device có thể khiến cùng user nhìn thấy cả hai phiên bản. Nếu nhân viên dùng chung quy trình, randomize theo user nhưng cùng nhân viên xử lý có thể gây contamination.

### 6.4. Interference và contamination

Giả định đơn giản của A/B là outcome của một đơn vị không bị ảnh hưởng bởi assignment của đơn vị khác. Giả định này có thể sai khi:
- Người dùng chia sẻ nội dung hoặc giá.
- Một nhóm nhân viên phục vụ cả control và treatment.
- Inventory có giới hạn, treatment tiêu thụ hàng khiến control thiếu hàng.
- Marketplace có cạnh tranh giữa người mua/người bán.
- Network effects làm treatment ảnh hưởng bạn bè trong control.

Khi có interference, cân nhắc cluster randomization, geo experiment, switchback design hoặc phương pháp phù hợp với cấu trúc hệ thống.

### 6.5. Intention-to-treat

Phân tích intention-to-treat (ITT) so sánh theo nhóm được phân ngẫu nhiên, bất kể người dùng có thực sự tương tác với treatment hay không.

ITT giữ lợi ích của randomization và đo tác động của việc triển khai/đề xuất treatment trong điều kiện thực tế. Phân tích chỉ trên người đã exposed hoặc engaged có thể bị selection bias vì hành vi tiếp xúc chịu ảnh hưởng của treatment.

## 7. Thiết kế metric cho A/B test

### 7.1. Primary metric

Primary metric là kết quả chính dùng để quyết định thử nghiệm. Chỉ nên có một hoặc một số rất ít primary metrics được xác định trước.

Ví dụ:
- Conversion trên eligible user.
- Revenue per eligible user.
- Task success rate.
- Fraud loss trên tổng giao dịch đủ điều kiện.
- Tỷ lệ giải quyết ticket mà không cần chuyển tuyến.

Metric phải đủ gần với mục tiêu và có định nghĩa rõ.

### 7.2. Secondary metrics

Secondary metrics giúp giải thích cơ chế:
- CTR.
- Add-to-cart.
- Average order value.
- Session duration.
- Number of queries.
- Tỷ lệ mở chi tiết.
- Tỷ lệ dùng gợi ý.

Không nên chọn secondary metric thuận lợi sau khi xem kết quả rồi thay thế primary metric.

### 7.3. Guardrail metrics

Guardrail là metric cần không xấu đi vượt ngưỡng chấp nhận, ví dụ:
- Latency p95/p99.
- Error rate.
- Crash rate.
- Complaint rate.
- Refund/return rate.
- False positive rate.
- Tỷ lệ bỏ cuộc.
- Chi phí inference.
- Tỷ lệ nội dung không an toàn hoặc vi phạm chính sách.

Một treatment có thể tăng conversion nhưng đồng thời làm latency, khiếu nại hoặc chi phí tăng đến mức không thể chấp nhận.

### 7.4. North-star metric và metric cục bộ

North-star metric đại diện giá trị dài hạn mà sản phẩm muốn tạo ra. Metric cục bộ giúp theo dõi từng bước. Không nên tối ưu một metric cục bộ đến mức làm hại mục tiêu tổng thể.

Ví dụ tối ưu click có thể tạo clickbait; tối ưu số ticket đóng có thể khiến nhân viên đóng ticket quá sớm. Đây là dạng Goodhart's law: khi một chỉ số trở thành mục tiêu, nó có thể mất khả năng đại diện cho điều ta thực sự quan tâm.

### 7.5. Metric tree

Có thể phân rã outcome:

**Revenue = Eligible users × Conversion rate × Average order value**

Công thức đơn giản này giúp đặt câu hỏi:
- Model tác động đến conversion?
- Thay đổi exposure làm số eligible/exposed thay đổi?
- Giá trị đơn hàng có bị ảnh hưởng?
- Có tăng refund hoặc giảm retention sau mua?

Metric tree giúp hiểu nguồn thay đổi thay vì chỉ quan sát một con số tổng.

## 8. Statistical significance và practical significance

### 8.1. Absolute lift và relative lift

Giả sử conversion rate:
- Control: 10,0%.
- Treatment: 10,4%.

Absolute lift:

**10,4% − 10,0% = +0,4 percentage points (pp)**.

Relative lift:

**(10,4% − 10,0%)/10,0% = +4%**.

Cần phân biệt 0,4 điểm phần trăm với tăng 0,4%. Cách diễn giải rõ giúp tránh phóng đại tác động.

### 8.2. Confidence interval

Với hai tỷ lệ độc lập p₁, p₀ và kích thước mẫu n₁, n₀, sai số chuẩn xấp xỉ của chênh lệch:

**SE = sqrt[p₁(1−p₁)/n₁ + p₀(1−p₀)/n₀]**.

Khoảng tin cậy 95% xấp xỉ:

**(p₁−p₀) ± 1,96 × SE**.

Công thức này là xấp xỉ cho tỷ lệ với mẫu đủ lớn và giả định quan sát độc lập. Với cluster randomization, repeated measures, tỷ lệ hiếm hoặc phân phối phức tạp, cần phương pháp phân tích phù hợp hơn.

### 8.3. Ví dụ A/B

Giả sử:
- Control: 10.000 conversion trên 100.000 eligible users, p₀=0,10.
- Treatment: 10.400 conversion trên 100.000 eligible users, p₁=0,104.

Chênh lệch:

**Δ = 0,104 − 0,10 = 0,004 = +0,4 pp**.

Relative lift = 0,004/0,10 = **+4%**.

Sai số chuẩn xấp xỉ:

**SE = sqrt[0,10×0,90/100.000 + 0,104×0,896/100.000] ≈ 0,001353**.

Khoảng tin cậy 95%:

**0,004 ± 1,96×0,001353 ≈ [0,00135; 0,00665]**.

Tức khoảng **[+0,135 pp; +0,665 pp]**. Trong giả định của ví dụ, khoảng không chứa 0, nên dữ liệu phù hợp với mức tăng dương theo kiểm định hai phía ở mức 5%.

Tuy nhiên, ý nghĩa thống kê chưa đủ để quyết định rollout. Cần xem:
- Guardrails có đạt không?
- Mức tăng có đủ giá trị kinh tế không?
- Kết quả có ổn định theo nhóm không?
- Thử nghiệm có kéo dài đủ chu kỳ không?
- Logging và randomization có đáng tin không?

### 8.4. Statistical significance không phải xác suất treatment tốt

p-value không phải xác suất giả thuyết treatment có lợi là đúng. Nó đo mức độ bất thường của dữ liệu nếu giả thuyết không có hiệu ứng và các giả định kiểm định đúng.

Confidence interval thể hiện khoảng giá trị hiệu ứng tương thích với dữ liệu theo phương pháp đã chọn. Cả hai đều phụ thuộc thiết kế, cỡ mẫu và giả định.

### 8.5. Practical significance

Một hiệu ứng rất nhỏ có thể có ý nghĩa thống kê khi traffic lớn nhưng không đáng triển khai do:
- Chi phí inference.
- Chi phí bảo trì.
- Rủi ro vận hành.
- Tác động phụ đến nhóm nhỏ.
- Chi phí cơ hội.

Ngược lại, một hiệu ứng có vẻ lớn nhưng confidence interval rộng có thể chưa đủ bằng chứng. Cần đặt ngưỡng tác động tối thiểu có ý nghĩa trước thử nghiệm.

## 9. Sample size, duration và kiểm soát sai lầm thử nghiệm

### 9.1. Sample size

Cỡ mẫu cần thiết phụ thuộc:
- Baseline rate/variance.
- Minimum detectable effect (MDE).
- Mức ý nghĩa α.
- Statistical power (1−β).
- Randomization unit và mức tương quan trong cluster.
- Tỷ lệ mất dữ liệu hoặc không đủ điều kiện.

MDE là mức tác động nhỏ nhất mà thử nghiệm được thiết kế để phát hiện với power mong muốn. MDE quá nhỏ đòi hỏi sample size lớn; MDE quá lớn có thể bỏ qua cải thiện có ý nghĩa thực tế.

### 9.2. Duration

Không chỉ dừng khi vừa đạt p<0,05. Thời gian thử nghiệm cần đủ để:
- Đạt sample size đã tính.
- Bao phủ chu kỳ tuần/tháng hoặc mùa vụ quan trọng.
- Outcome có đủ thời gian trưởng thành.
- Hạn chế ảnh hưởng novelty.
- Quan sát guardrails và delayed outcomes.

### 9.3. Peeking

Nếu liên tục xem p-value và dừng ngay khi nó xuống dưới 0,05, xác suất false positive tổng thể có thể tăng. Nên định trước sample size/duration và thời điểm phân tích, hoặc dùng sequential testing với quy tắc được thiết kế cho việc xem dữ liệu nhiều lần.

### 9.4. Multiple comparisons

Thử nhiều primary metrics, nhiều segment và nhiều biến thể làm tăng khả năng tìm thấy một kết quả “có ý nghĩa” chỉ do ngẫu nhiên.

Cách kiểm soát:
- Định nghĩa primary metric trước.
- Phân biệt confirmatory và exploratory analysis.
- Điều chỉnh multiple testing khi phù hợp, ví dụ Holm hoặc Benjamini-Hochberg.
- Xác nhận phát hiện khám phá trong thử nghiệm độc lập.

### 9.5. Sample Ratio Mismatch

Nếu phân bổ dự kiến 50/50 nhưng thực tế 60/40, cần điều tra trước khi diễn giải kết quả. Đây gọi là Sample Ratio Mismatch (SRM).

Nguyên nhân có thể:
- Randomization bug.
- Logging thiếu ở một nhánh.
- Eligibility/filter khác nhau.
- Một treatment làm request thất bại trước khi log.
- Identity mapping không nhất quán.

SRM là cảnh báo chất lượng thử nghiệm; không nên bỏ qua chỉ vì metric chính có vẻ tốt.

## 10. Bias và giới hạn trong online measurement

### 10.1. Position bias

Trong ranking, kết quả ở vị trí đầu có xác suất được click cao hơn chỉ vì dễ nhìn thấy. Click không chỉ phản ánh relevance mà còn phản ánh vị trí.

Nếu mô hình mới thay đổi thứ tự, so sánh click thô có thể bị ảnh hưởng bởi position bias. Cần randomization có kiểm soát, interleaving hoặc phương pháp propensity/counterfactual phù hợp khi đánh giá ranking.

### 10.2. Exposure bias

Chỉ những item được hiển thị mới có cơ hội được click. Item không được hiển thị không đồng nghĩa không phù hợp.

Dữ liệu click là dữ liệu có điều kiện theo exposure. Cần ghi nhận impression, vị trí, policy tạo log và xác suất exposure nếu muốn áp dụng phương pháp counterfactual.

### 10.3. Novelty effect

Người dùng có thể tương tác nhiều hơn với tính năng mới vì tò mò. Lift ban đầu có thể giảm sau khi tính mới lạ mất đi. Nên theo dõi theo cohort và đủ thời gian.

### 10.4. Survivorship bias

Nếu chỉ phân tích người dùng còn hoạt động hoặc phiên có tương tác, những người bỏ cuộc sớm bị loại khỏi dữ liệu. Kết quả có thể trông tích cực hơn thực tế.

### 10.5. Feedback loop

Model quyết định nội dung nào được hiển thị, từ đó quyết định dữ liệu nào được thu thập. Dữ liệu mới lại dùng để huấn luyện model tiếp theo.

Nếu không duy trì exploration hoặc audit ngẫu nhiên, hệ thống có thể tự củng cố sở thích và bias của chính nó, khiến lựa chọn ít được hiển thị ngày càng ít có cơ hội được học.

### 10.6. Counterfactual evaluation

Counterfactual evaluation ước lượng kết quả của một policy mới từ log do policy cũ tạo ra. Một phương pháp phổ biến là inverse propensity scoring:

**IPS = (1/N) Σᵢ [I(aᵢ=π(xᵢ)) × rᵢ / p(aᵢ|xᵢ)]**.

Trong đó p(aᵢ|xᵢ) là xác suất policy logging chọn hành động aᵢ. Cần có logging propensity đáng tin và overlap: policy mới không chọn hành động chưa từng có xác suất xuất hiện trong dữ liệu log.

IPS có thể có variance lớn khi propensity nhỏ; có thể dùng clipping hoặc doubly robust estimator nhưng cần hiểu bias-variance trade-off và giả định. Counterfactual offline evaluation không thay thế hoàn toàn A/B test khi có thể thử nghiệm an toàn.

## 11. Staged rollout: từ offline đến production

Một quy trình triển khai có thể gồm:

1. **Offline evaluation:** đánh giá trên holdout/test độc lập, kiểm tra lỗi và leakage.
2. **Replay/counterfactual analysis:** đánh giá trên log lịch sử nếu có đủ thông tin exposure/propensity.
3. **Shadow mode:** chạy model mới song song nhưng không ảnh hưởng quyết định người dùng; so sánh output, latency và lỗi.
4. **Canary:** bật cho một tỷ lệ nhỏ traffic có giám sát và rollback rõ ràng.
5. **A/B test:** randomize control/treatment để đo tác động.
6. **Ramp-up:** tăng traffic theo các bước khi primary và guardrails đạt tiêu chí.
7. **Full rollout:** triển khai rộng, tiếp tục monitoring và kiểm tra drift.

### 11.1. Shadow mode

Shadow mode hữu ích để kiểm tra:
- Feature availability.
- Prediction distribution.
- Latency và resource use.
- Error rate.
- Chênh lệch output so với model hiện tại.

Vì output không được hiển thị hoặc dùng để quyết định, shadow mode không đo trực tiếp tác động hành vi của người dùng.

### 11.2. Canary

Canary giới hạn blast radius nếu có lỗi. Cần định trước:
- Tỷ lệ traffic.
- Guardrail threshold.
- Thời gian quan sát.
- Điều kiện rollback.
- Người chịu trách nhiệm.
- Quy trình xử lý khi metric xấu.

Canary chủ yếu là cơ chế giảm rủi ro vận hành; nó không tự tạo ra ước lượng nhân quả như A/B test nếu không có đối chứng phù hợp.

### 11.3. Rollback

Rollback khi:
- Error rate hoặc latency vượt ngưỡng.
- Guardrail nghiệp vụ suy giảm đáng kể.
- Phát hiện dữ liệu sai hoặc leakage trong feature.
- Model output không hợp lệ.
- Có sự cố an toàn hoặc compliance.
- Hệ thống không thể phục vụ ổn định.

Cần giữ model version, feature schema và cấu hình để rollback nhanh và tái lập.

## 12. Theo dõi sau triển khai

### 12.1. Data quality và feature monitoring

Theo dõi:
- Missing rate.
- Invalid value.
- Schema change.
- Feature distribution.
- Feature freshness và availability delay.
- Tỷ lệ giá trị ngoài miền.
- Training-serving skew.

### 12.2. Prediction monitoring

Theo dõi:
- Prediction distribution.
- Score quantiles.
- Class distribution.
- Threshold crossing rate.
- Calibration khi nhãn đã trưởng thành.
- Tỷ lệ abstain hoặc human review.

Prediction drift không tự chứng minh model performance giảm; nó là tín hiệu cần điều tra.

### 12.3. Outcome monitoring

Outcome có thể đến trễ. Ví dụ:
- Churn cần 30 ngày.
- Default cần một khoảng quan sát.
- Refund có thể phát sinh sau mua hàng.
- Retention cần theo cohort.

Cần theo dõi label maturity và không coi mẫu chưa đủ thời gian quan sát là negative.

### 12.4. Operational monitoring

Theo dõi:
- Latency p50/p95/p99.
- Throughput.
- Error/timeout.
- CPU/GPU/memory.
- Cost per prediction.
- Availability.
- Queue depth.
- Human review load.

Một model có offline score tốt nhưng chi phí phục vụ vượt ngân sách vẫn có thể là lựa chọn không phù hợp.

### 12.5. Cohort và segment monitoring

Báo cáo theo:
- Người dùng mới/cũ.
- Khu vực.
- Thiết bị.
- Nhóm sản phẩm.
- Ngôn ngữ.
- Mức độ hoạt động.
- Thời gian và mùa vụ.
- Nhóm có mức rủi ro khác nhau.

Metric trung bình có thể che giấu tác động xấu lên một nhóm nhỏ nhưng quan trọng.

## 13. Cách diễn giải khi offline tốt nhưng online không cải thiện

Khi offline metric tăng nhưng online outcome không đổi hoặc giảm, hãy kiểm tra theo thứ tự:

1. **Metric alignment:** offline label có thực sự đại diện outcome không?
2. **Evaluation split:** test có leakage hoặc khác population triển khai không?
3. **Logging:** impression, assignment và outcome có được ghi nhận đầy đủ không?
4. **Serving parity:** feature online có cùng định nghĩa với offline không?
5. **Exposure:** người dùng có thật sự nhìn thấy prediction mới không?
6. **Latency/capacity:** hệ thống có chậm hoặc giảm availability không?
7. **Threshold/policy:** output được chuyển thành hành động thế nào?
8. **Experiment quality:** randomization, SRM, contamination và sample size có ổn không?
9. **Novelty/seasonality:** thử nghiệm có đủ thời gian và bao phủ chu kỳ không?
10. **Segment effects:** nhóm nào hưởng lợi hoặc chịu thiệt?
11. **Delayed outcomes:** đã chờ đủ thời gian trưởng thành của label chưa?
12. **Business cost:** cải thiện metric có tạo giá trị ròng sau chi phí không?

Không nên tự động kết luận model sai. Có thể mô hình dự đoán tốt hơn nhưng downstream workflow chưa tận dụng được thông tin; hoặc online test chưa đủ power; hoặc metric offline đang tối ưu nhầm mục tiêu.

## 14. Ví dụ thực hành: hệ thống recommendation

Một hệ thống recommendation hiện tại hiển thị 10 sản phẩm. Nhóm phát triển model mới.

### 14.1. Offline evaluation

Tập test được tạo theo thời gian, mỗi user chỉ có dữ liệu trước cutoff trong feature. Nhãn relevance được xác định từ hành vi sau cutoff theo quy tắc đã thống nhất.

Metric:
- NDCG@10: chất lượng thứ tự item.
- Recall@10: tỷ lệ item tương tác có mặt trong top 10.
- Catalog coverage: độ rộng danh mục được đề xuất.
- Diversity@10: độ đa dạng của danh sách.

Model mới tăng NDCG@10 từ 0,31 lên 0,34, tức +0,03 absolute, tương đương khoảng +9,7% relative.

Kết quả này cho thấy ranking tốt hơn theo nhãn offline. Nó chưa chứng minh conversion hoặc retention sẽ tăng.

### 14.2. Online experiment

Chia user ngẫu nhiên:
- Control: recommendation hiện tại.
- Treatment: model mới.

Primary metric:
- Purchase conversion trên eligible user trong attribution window 7 ngày.

Secondary metrics:
- CTR.
- Add-to-cart rate.
- Revenue per eligible user.
- Product discovery.

Guardrails:
- Refund/return rate.
- Complaint rate.
- Page latency p95.
- Recommendation error rate.
- Catalog exposure concentration.

### 14.3. Đọc kết quả

Có thể xảy ra:
- NDCG tăng và purchase conversion tăng: offline improvement đi cùng outcome.
- NDCG tăng nhưng CTR tăng, purchase không đổi: model thu hút click nhưng chưa cải thiện ý định mua.
- NDCG tăng nhưng conversion giảm: có thể ranking ưu tiên nội dung hấp dẫn nhưng ít phù hợp, hoặc có vấn đề exposure/UI.
- NDCG tăng nhưng latency tăng mạnh: lợi ích relevance có thể bị triệt tiêu bởi trải nghiệm chậm.
- Average conversion tăng nhưng nhóm người dùng mới giảm: cần phân tích segment và cân nhắc guardrail.

Quyết định rollout dựa trên primary metric, confidence interval, guardrails, cost và độ ổn định; không chỉ dựa trên NDCG.

## 15. Python: tính conversion rate và lift trong A/B test

Ví dụ dùng số lượng eligible users và số conversion ở hai nhóm. Giả định mỗi user là một đơn vị ngẫu nhiên hóa độc lập, mỗi user đóng góp một outcome nhị phân trong attribution window.

~~~python
import math


def compare_conversion(
    control_conversions,
    control_users,
    treatment_conversions,
    treatment_users,
):
    if min(
        control_users,
        treatment_users,
    ) <= 0:
        raise ValueError("Group sizes must be positive")

    if not (
        0 <= control_conversions <= control_users
        and 0 <= treatment_conversions <= treatment_users
    ):
        raise ValueError("Conversions must be between zero and group size")

    p_control = control_conversions / control_users
    p_treatment = treatment_conversions / treatment_users

    absolute_lift = p_treatment - p_control
    relative_lift = (
        absolute_lift / p_control
        if p_control > 0
        else float("nan")
    )

    standard_error = math.sqrt(
        p_control * (1 - p_control) / control_users
        + p_treatment * (1 - p_treatment) / treatment_users
    )

    ci_low = absolute_lift - 1.96 * standard_error
    ci_high = absolute_lift + 1.96 * standard_error

    return {
        "control_rate": p_control,
        "treatment_rate": p_treatment,
        "absolute_lift": absolute_lift,
        "relative_lift": relative_lift,
        "ci_95_absolute": (ci_low, ci_high),
    }


result = compare_conversion(
    control_conversions=10_000,
    control_users=100_000,
    treatment_conversions=10_400,
    treatment_users=100_000,
)

for key, value in result.items():
    print(key, value)
~~~

### 15.1. Diễn giải

- absolute_lift là chênh lệch tỷ lệ, ví dụ 0,004 tương ứng +0,4 điểm phần trăm.
- relative_lift là mức tăng tương đối so với control.
- ci_95_absolute là khoảng tin cậy xấp xỉ cho chênh lệch hai tỷ lệ độc lập.
- Nếu khoảng chứa 0, dữ liệu chưa đủ bằng chứng cho chênh lệch khác 0 theo xấp xỉ này.
- Nếu nhóm được randomize theo cluster hoặc mỗi user có nhiều outcome tương quan, cần phân tích theo thiết kế tương ứng.
- Đây không phải công thức phù hợp cho mọi metric; revenue/user, count, time-to-event hoặc outcome có đuôi dài cần phương pháp khác.
- Ví dụ không kiểm tra sample ratio mismatch, multiple testing hay sequential peeking; các bước này phải được quản lý trong experiment protocol.

## 16. Python: kiểm tra sample ratio mismatch đơn giản

Với phân bổ dự kiến 50/50 và hai nhóm có tổng số user quan sát được, có thể dùng kiểm định chi-square goodness-of-fit đơn giản để phát hiện sai lệch phân bổ lớn.

~~~python
from scipy.stats import chisquare


control_count = 50_800
treatment_count = 49_200

observed = [control_count, treatment_count]
total = sum(observed)
expected = [total / 2, total / 2]

chi2_stat, p_value = chisquare(
    f_obs=observed,
    f_exp=expected,
)

print("Chi-square:", chi2_stat)
print("SRM p-value:", p_value)
~~~

Đây chỉ là ví dụ cho phân bổ 50/50 với quan sát độc lập. Trong thực tế cần kiểm tra assignment logs, eligibility, identity resolution, missing events và randomization unit. SRM là tín hiệu cần điều tra nguyên nhân trước khi tin vào A/B result.

## 17. Quy trình đánh giá từ offline đến online

1. **Định nghĩa outcome:** xác định hành vi hoặc giá trị nghiệp vụ cần cải thiện.
2. **Chọn offline metric:** chọn metric phản ánh chất lượng dự đoán và phù hợp với task.
3. **Audit dữ liệu:** split, label quality, leakage và tính đại diện.
4. **Thiết lập baseline:** model hiện tại và heuristic đơn giản.
5. **Offline comparison:** cùng test, cùng protocol và nhiều seed khi phù hợp.
6. **Error analysis:** xem lỗi theo segment, thời gian, threshold và chi phí.
7. **Replay/shadow:** kiểm tra output và serving behavior trên traffic thực.
8. **Thiết kế A/B:** primary, secondary, guardrail, unit, MDE, sample size và duration.
9. **Kiểm tra experiment integrity:** SRM, exposure, logging, contamination và delayed labels.
10. **Đánh giá outcome:** absolute/relative lift, confidence interval và practical significance.
11. **Segment analysis:** xem nhóm nào hưởng lợi hoặc bị ảnh hưởng.
12. **Quyết định rollout:** dựa trên lợi ích, guardrail, chi phí và rủi ro.
13. **Ramp-up:** tăng traffic từng bước, có rollback.
14. **Monitor:** data, prediction, outcome, latency và feedback loop.
15. **Re-evaluate:** chạy lại offline/online khi distribution hoặc mục tiêu thay đổi.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi offline metric là outcome cuối | Triển khai model tốt trên benchmark nhưng kém trong sản phẩm | Đo online outcome và business KPI |
| Tối ưu CTR duy nhất | Click tăng nhưng conversion/satisfaction giảm | Thêm primary outcome và guardrails |
| So sánh trước/sau không đối chứng | Nhầm seasonality/campaign với tác động model | Dùng randomized experiment khi phù hợp |
| Chọn exposed-only population sau treatment | Selection bias | Phân tích ITT theo assignment |
| Không định nghĩa denominator | Metric không thể diễn giải hoặc so sánh | Ghi rõ eligible population và đơn vị đo |
| Attribution window không nhất quán | Conversion bị gán sai hoặc thiếu | Định nghĩa cùng window và chờ label maturity |
| Bỏ qua latency | Relevance tăng nhưng trải nghiệm chậm | Đo p95/p99 và error rate |
| Bỏ qua guardrail | Lợi ích ngắn hạn gây thiệt hại khác | Đặt guardrail và rollback threshold trước |
| Dừng khi vừa có p<0,05 | False positive tăng do peeking | Định trước sample/duration hoặc sequential method |
| Thử nhiều metric rồi chọn metric đẹp | Multiple testing và selective reporting | Đăng ký primary metric trước |
| Bỏ qua SRM | Kết quả A/B có thể bị lỗi phân bổ/logging | Kiểm tra assignment và event pipeline |
| Nhầm p-value với xác suất model tốt | Diễn giải sai bằng chứng | Báo effect size và confidence interval |
| Bỏ qua novelty effect | Lift ngắn hạn bị hiểu là dài hạn | Theo dõi cohort và đủ thời gian |
| Không xử lý position/exposure bias | Click log không phản ánh relevance thuần | Dùng randomized exposure hoặc counterfactual method |
| Chỉ xem average | Nhóm nhỏ chịu tác động xấu bị che giấu | Phân tích segment và guardrail |
| Không chờ outcome trưởng thành | Nhãn chưa đến bị coi là không có outcome | Theo dõi delayed labels và censoring |
| Rollout toàn bộ ngay | Blast radius lớn khi có lỗi | Shadow, canary, ramp-up và rollback |
| Không đo chi phí inference | Lift không tạo lợi ích ròng | Theo dõi cost per prediction và operational load |

## 19. Checklist trước khi kết luận model tạo giá trị

- [ ] Offline test độc lập, không leakage và đại diện mục tiêu triển khai.
- [ ] Metric offline được chọn theo task, không chỉ vì dễ tối ưu.
- [ ] Có baseline và error analysis theo nhóm.
- [ ] Đã xác định outcome nghiệp vụ cần cải thiện.
- [ ] Metric online có đơn vị, denominator, attribution window và data source rõ.
- [ ] Primary, secondary và guardrail metrics được định nghĩa trước.
- [ ] Randomization unit phù hợp với cách treatment tác động.
- [ ] Có kiểm tra interference, contamination và exposure.
- [ ] Sample size, MDE, power và duration được tính/định trước.
- [ ] Có quy tắc xử lý peeking và multiple comparisons.
- [ ] Đã kiểm tra SRM và logging integrity.
- [ ] Outcome đã đủ thời gian trưởng thành.
- [ ] Báo absolute lift, relative lift và confidence interval.
- [ ] Đã xem practical significance, chi phí và guardrails.
- [ ] Đã phân tích segment và novelty/seasonality.
- [ ] Có shadow/canary, rollback và monitoring sau rollout.

## 20. Bài tập tự luyện

### Bài 1 — Offline metric và outcome

Một model recommendation tăng NDCG@10 từ 0,30 lên 0,33 nhưng online CTR không đổi.

1. Điều gì có thể kết luận từ offline result?
2. Vì sao chưa thể kết luận model tạo giá trị cho người dùng?
3. Nêu ba online outcome nên đo thêm.
4. Cần kiểm tra điều gì trong logging và exposure?

### Bài 2 — Absolute và relative lift

Control có conversion 8,0%, treatment có conversion 8,4%.

1. Tính absolute lift theo percentage points.
2. Tính relative lift.
3. Nếu có 50.000 eligible users trong mỗi nhóm, số conversion tăng thêm quan sát được là bao nhiêu?
4. Vì sao chưa thể kết luận có ý nghĩa thống kê nếu không biết variance/cỡ mẫu phù hợp và thiết kế?

### Bài 3 — Primary và guardrail

Một model fraud detection tăng recall từ 70% lên 82%, nhưng số giao dịch hợp lệ bị chặn tăng 40%.

1. Vì sao recall không đủ để quyết định rollout?
2. Chọn một primary metric gần outcome.
3. Nêu ít nhất ba guardrail.
4. Cần xét capacity của đội điều tra thế nào?

### Bài 4 — A/B experiment

Một sản phẩm có user dùng trên nhiều thiết bị. Nhóm randomize theo device nhưng cùng một user có thể vào cả control và treatment.

1. Vấn đề contamination là gì?
2. Nên chọn randomization unit nào?
3. Nếu người dùng chia sẻ nội dung giữa hai nhóm, giả định nào bị ảnh hưởng?
4. Có thể dùng cluster hoặc geo experiment trong trường hợp nào?

### Bài 5 — Confidence interval

Control conversion 10,0%, treatment 10,4%. Mỗi nhóm có 100.000 user. Sai số chuẩn xấp xỉ của chênh lệch là 0,001353.

1. Tính 95% confidence interval cho absolute lift.
2. Khoảng có chứa 0 không?
3. Kết quả có ý nghĩa thống kê ở mức 5% theo xấp xỉ này không?
4. Cần thêm điều gì trước quyết định rollout?

### Bài 6 — Novelty và delayed outcome

Một tính năng mới làm CTR tăng mạnh trong 3 ngày đầu. Purchase conversion chỉ có thể quan sát sau 7 ngày.

1. Vì sao chưa nên kết luận từ CTR 3 ngày?
2. Cần chờ điều gì?
3. Nên phân tích cohort như thế nào?
4. Nếu novelty effect giảm sau 2 tuần, điều đó ảnh hưởng diễn giải ra sao?

### Bài 7 — Offline-online gap

Một model forecasting giảm MAE 12% trên test nhưng sau triển khai stockout không giảm.

1. Nêu bốn nguyên nhân có thể.
2. Cần kiểm tra metric nào ngoài MAE?
3. Feature và forecast horizon có khớp quy trình đặt hàng không?
4. Thiết kế phép đo online hoặc pilot thế nào để xác định tác động?

---

## 21. Đáp án tự đối chiếu

**Bài 1.**

- Offline result cho thấy ranking tốt hơn theo nhãn và protocol test đã dùng.
- Chưa chứng minh giá trị vì nhãn relevance có thể không phản ánh hành vi hoặc outcome; exposure, UI, latency và feedback cũng ảnh hưởng.
- Có thể đo task success, conversion, revenue/user, retention, search reformulation hoặc complaint.
- Kiểm tra impression logs, vị trí hiển thị, assignment, exposure và policy tạo dữ liệu lịch sử.

**Bài 2.**

- Absolute lift = 8,4%−8,0% = **+0,4 pp**.
- Relative lift = 0,4%/8,0% = **+5%**.
- Control có 4.000 conversion; treatment có 4.200; chênh lệch **200 conversion** trên 50.000 user.
- Cần sai số chuẩn/confidence interval, randomization đúng, outcome definition, sample independence và kiểm tra guardrails trước kết luận.

**Bài 3.**

1. Recall tăng có thể đi kèm false positive và chi phí chặn giao dịch hợp lệ rất lớn.
2. Primary có thể là fraud loss trên tổng giá trị giao dịch đủ điều kiện, với định nghĩa attribution và thời gian rõ.
3. Guardrails: legitimate transaction decline rate, complaint rate, investigation workload, approval latency, customer retention.
4. Đội điều tra có capacity hữu hạn; số case/ngày và thời gian xử lý phải nằm trong giới hạn vận hành.

**Bài 4.**

- Một user có thể nhận hai phiên bản, gây contamination và làm treatment effect bị pha trộn.
- Thường randomize theo user/account để mọi thiết bị của user nhận cùng assignment.
- Interference xảy ra nếu outcome của một user bị ảnh hưởng bởi treatment của user khác.
- Cluster/geo experiment phù hợp khi tác động lan giữa người dùng trong cùng nhóm/khu vực hoặc khó tách assignment cá nhân.

**Bài 5.**

- Lift = 0,104−0,10 = **0,004**.
- CI = 0,004 ± 1,96×0,001353 ≈ 0,004 ± 0,002653.
- CI ≈ **[0,00135; 0,00665]**, tương ứng **[+0,135 pp; +0,665 pp]**.
- Không chứa 0; có ý nghĩa thống kê ở mức 5% theo xấp xỉ độc lập đã nêu.
- Vẫn cần guardrails, practical significance, SRM, segment effects, duration, delayed outcomes và chi phí.

**Bài 6.**

- CTR là metric cục bộ, có thể tăng do novelty hoặc curiosity click.
- Cần chờ attribution window 7 ngày và label đủ trưởng thành; đồng thời thử nghiệm đủ thời gian.
- So sánh cohort theo ngày bắt đầu, thời gian kể từ lần exposure và nhóm người dùng mới/cũ.
- Nếu lift giảm sau 2 tuần, hiệu ứng ban đầu có thể do novelty; cần báo tác động ổn định dài hạn thay vì chỉ lấy 3 ngày đầu.

**Bài 7.**

- MAE không phản ánh cost asymmetry giữa thiếu và dư; sai số có thể tập trung vào sản phẩm/giờ quan trọng; forecast horizon không khớp lead time đặt hàng; downstream replenishment policy không dùng forecast mới; inventory constraint hoặc supplier delay có thể chi phối stockout.
- Đo bias, quantile loss, interval coverage, service level, stockout rate, overstock/waste, fill rate và cost-weighted error.
- Kiểm tra feature availability, forecast origin/horizon và thời điểm đặt hàng thực tế.
- Pilot theo cửa hàng/sản phẩm hoặc cluster ngẫu nhiên, giữ control với policy cũ, đo stockout và chi phí trong thời gian đủ dài, kiểm soát mùa vụ và guardrails.

## 22. Ghi nhớ

- **Offline metrics** đo chất lượng mô hình trên dataset cố định; **online outcomes** đo tác động khi hệ thống được dùng thật.
- Offline metric tốt giúp chọn ứng viên nhưng không tự chứng minh tác động nghiệp vụ.
- Chọn metric từ quyết định và outcome, ghi rõ unit, denominator, eligible population, attribution window và data source.
- Đo funnel để biết model tác động ở bước exposure, engagement, action hay outcome.
- A/B test cần randomization unit phù hợp, primary metric, secondary metrics và guardrails được xác định trước.
- Báo absolute lift, relative lift và confidence interval; phân biệt statistical significance với practical significance.
- Kiểm soát sample size, duration, peeking, multiple comparisons và Sample Ratio Mismatch.
- Click và exposure chịu position bias, selection bias và feedback loops; offline replay cần giả định và propensity đáng tin.
- Dùng shadow, canary, A/B và ramp-up để giảm rủi ro trước full rollout.
- Theo dõi outcome đã trưởng thành, segment, latency, error rate, cost và training-serving skew sau triển khai.

Đánh giá mô hình chỉ có ý nghĩa khi metric offline liên hệ được với quyết định thực tế và kết quả người dùng. Hãy dùng offline evaluation để sàng lọc và hiểu mô hình, rồi dùng đo lường online có đối chứng, guardrails và monitoring để xác định **hệ thống có thực sự tạo ra giá trị bền vững hay không**.
