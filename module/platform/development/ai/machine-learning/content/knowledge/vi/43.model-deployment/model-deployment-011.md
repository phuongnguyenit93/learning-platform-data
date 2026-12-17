# Đánh giá thử nghiệm trực tuyến khi kết quả offline chưa phản ánh tác động thực

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao offline metrics tốt hơn chưa chắc tạo ra tác động tốt hơn trong production.
2. Phân biệt offline evaluation, shadow test, canary release và randomized online experiment.
3. Xác định đơn vị randomization, population, eligibility, exposure và estimand cho A/B test.
4. Thiết kế nhóm control và treatment sao cho khác biệt chính là thay đổi cần kiểm tra.
5. Chọn primary metric, guardrail và diagnostic metrics phù hợp với mục tiêu sản phẩm.
6. Phát hiện sample ratio mismatch và lỗi logging trước khi diễn giải kết quả.
7. Ước lượng cỡ mẫu, thời lượng thử nghiệm và mức cải thiện tối thiểu có ý nghĩa.
8. Kiểm soát repeated peeking, delayed outcomes, novelty effects và interference.
9. Phân tích kết quả theo nguyên tắc intention-to-treat và nhận diện selection bias.
10. Ra quyết định rollout, rollback hoặc thử nghiệm tiếp dựa trên hiệu quả và rủi ro.

Bài thuộc chương **Triển khai mô hình** của module **AI_MACHINE_LEARNING**. Offline evaluation thường dùng một tập dữ liệu cố định để đo dự đoán của mô hình. Nhưng khi mô hình đi vào sản phẩm, dự đoán có thể thay đổi hành vi người dùng, thứ tự nội dung được nhìn thấy, quyết định của nhân viên hoặc dữ liệu sẽ được ghi nhận trong tương lai. Vì vậy, mô hình có AUC, F1 hoặc RMSE tốt hơn chưa chắc cải thiện conversion, thời gian xử lý, chất lượng dịch vụ hay lợi ích thực tế. Thử nghiệm trực tuyến có kiểm soát giúp đo tác động của toàn bộ thay đổi trong môi trường sử dụng thật.

## 1. Vì sao offline tốt hơn chưa chắc online tốt hơn?

Offline evaluation thường giữ cố định:

- Tập quan sát và nhãn.
- Cách tạo feature.
- Quy tắc đánh giá.
- Mô hình được dùng để tạo dự đoán.

Trong production, nhiều yếu tố khác cùng ảnh hưởng:

- Người dùng nhìn thấy hoặc tương tác với output của mô hình.
- Quyết định của mô hình làm thay đổi hành vi tiếp theo.
- Hệ thống có giới hạn latency, throughput và availability.
- Feature có thể đến trễ, thiếu hoặc khác với offline.
- Người vận hành có thể bỏ qua, sửa hoặc override gợi ý.
- Mô hình mới thay đổi tập dữ liệu được quan sát và gán nhãn.
- Tác động có thể khác giữa người dùng mới, người dùng cũ hoặc các nguồn traffic.

Ví dụ, một mô hình xếp hạng có NDCG offline cao hơn nhưng đưa nội dung ít đa dạng lên đầu. Người dùng có thể nhấp nhiều hơn lúc đầu nhưng nhanh chán, làm retention giảm sau vài tuần. Metric offline không đo được toàn bộ hiệu ứng này.

## 2. Offline evaluation, shadow, canary và A/B test

| Phương pháp | Cách hoạt động | Trả lời câu hỏi gì? |
|---|---|---|
| Offline evaluation | Chạy mô hình trên dữ liệu đã lưu | Mô hình dự đoán thế nào trên tập tham chiếu? |
| Shadow deployment | Mô hình mới nhận traffic thật nhưng output không điều khiển quyết định | Pipeline mới có chạy đúng, đủ nhanh và tạo output hợp lệ không? |
| Canary release | Một tỷ lệ nhỏ traffic thực sự dùng phiên bản mới | Hệ thống có lỗi vận hành hoặc rủi ro nghiêm trọng khi rollout không? |
| Randomized A/B test | Phân bổ ngẫu nhiên đơn vị vào control/treatment | Thay đổi có gây ra khác biệt về outcome trong population thử nghiệm không? |

Shadow test hữu ích để kiểm tra parity, latency và lỗi serving, nhưng không đo được tác động hành vi nếu output không được sử dụng. Canary chủ yếu kiểm soát rủi ro triển khai; nếu traffic canary không được randomize hoặc không có đối chứng phù hợp, chênh lệch outcome không tự động là ước lượng nhân quả.

A/B test là thiết kế phổ biến để đo tác động, nhưng cần có randomization hợp lệ, logging đầy đủ và phân tích đúng đơn vị.

## 3. Xác định câu hỏi thử nghiệm

Trước khi triển khai, viết câu hỏi theo cấu trúc:

**Đối với population nào, việc thay đổi thành phần nào so với control sẽ làm thay đổi outcome nào trong khoảng thời gian nào?**

Ví dụ:

- Population: người dùng đã đăng nhập và có ít nhất một phiên hoạt động trong giai đoạn tuyển mẫu.
- Treatment: dùng mô hình xếp hạng phiên bản mới.
- Control: tiếp tục dùng mô hình hiện tại.
- Primary outcome: tỷ lệ người dùng hoàn tất một hành động có giá trị trong vòng bảy ngày.
- Guardrails: crash rate, latency p95, tỷ lệ ẩn nội dung và tỷ lệ khiếu nại.

Không bắt đầu bằng câu “mô hình mới có tốt hơn không?” vì chưa xác định tốt hơn theo outcome nào.

## 4. Định nghĩa treatment và control

Treatment phải mô tả chính xác thay đổi đang được thử:

- Model artifact/version.
- Feature version.
- Threshold hoặc policy.
- Vị trí hiển thị hoặc cách sử dụng output.
- Các thay đổi phụ thuộc cần thiết.

Control là quy trình hiện tại hoặc một baseline được định nghĩa trước.

Nếu treatment đồng thời đổi model, UI, pricing và notification, kết quả chỉ đo tác động của cả gói thay đổi. Không thể quy toàn bộ khác biệt cho mô hình.

Khi cần hiểu đóng góp riêng, tách thành các thử nghiệm hoặc thiết kế factorial với đủ cỡ mẫu và phân tích tương tác đã định trước.

## 5. Chọn đơn vị randomization

Đơn vị randomization là thực thể được gán vào control hoặc treatment:

- User.
- Account hoặc household.
- Device.
- Session.
- Request.
- Store, branch hoặc region.

Chọn đơn vị sao cho phù hợp với cách treatment tác động.

### Randomize theo user

Phù hợp khi người dùng có nhiều phiên và treatment có thể ảnh hưởng trải nghiệm xuyên phiên. Một user cần giữ cùng variant để tránh trải nghiệm không nhất quán.

### Randomize theo request hoặc session

Có thể phù hợp với thay đổi không có carryover và các request độc lập. Nếu cùng user nhận nhiều variant, hiệu ứng có thể bị trộn hoặc người dùng phản ứng với trải nghiệm không nhất quán.

### Cluster randomization

Nếu người dùng trong cùng cửa hàng, nhóm làm việc hoặc khu vực ảnh hưởng lẫn nhau, có thể randomize cả cluster. Khi đó, phân tích phải tính đến tương quan nội cụm; số cluster độc lập quan trọng hơn chỉ tổng số hàng.

## 6. Random assignment và persistent bucketing

Randomization cần có thể kiểm tra và tái lập:

1. Xác định eligibility trước khi gán nhóm.
2. Dùng random assignment hoặc hash ổn định trên ID đã được chuẩn hóa.
3. Lưu experiment ID, variant, assignment time và unit ID.
4. Duy trì variant nhất quán trong thời gian thử nghiệm nếu thiết kế yêu cầu.
5. Không đổi variant dựa trên hành vi xảy ra sau assignment.

Ví dụ, hash user ID cùng experiment salt có thể tạo bucket ổn định. Cần kiểm tra ID không bị thiếu, trùng hoặc thay đổi định dạng giữa các hệ thống.

Không dùng timestamp hoặc thuộc tính có liên quan đến outcome để gán nhóm vì điều đó có thể tạo phân bổ không ngẫu nhiên.

## 7. Eligibility, assignment và exposure

Ba khái niệm này cần được phân biệt:

- **Eligibility:** đơn vị đủ điều kiện tham gia thử nghiệm.
- **Assignment:** đơn vị được gán vào control hoặc treatment.
- **Exposure:** đơn vị thực sự nhận hoặc nhìn thấy treatment.

Primary analysis thường nên theo assignment (intention-to-treat, ITT). Nếu chỉ phân tích người đã exposed, có thể tạo selection bias vì exposure xảy ra sau assignment và có thể phụ thuộc hành vi.

Ví dụ, mô hình mới chỉ được gọi khi người dùng mở trang. Nếu treatment làm thay đổi khả năng mở trang, phân tích riêng những người đã mở trang có thể loại bỏ một phần tác động của treatment.

Có thể báo exposure và per-protocol metrics như phân tích bổ sung, nhưng cần nêu rõ giả định và không thay ITT một cách tùy tiện.

## 8. Chọn primary metric

Primary metric là outcome chính dùng để trả lời câu hỏi thử nghiệm. Chỉ nên có một metric chính hoặc một cấu trúc primary endpoint được xác định trước.

Ví dụ:

- Conversion rate trên mỗi user đủ điều kiện.
- Revenue per randomized user.
- Tỷ lệ hoàn thành tác vụ.
- Tỷ lệ lỗi nghiệp vụ.
- Thời gian xử lý trung vị hoặc p95.
- Retention ở ngày 7 hoặc ngày 30.

Metric cần có:

- Định nghĩa tử số và mẫu số.
- Đơn vị phân tích.
- Cửa sổ thời gian.
- Quy tắc loại trừ đã định trước.
- Hướng cải thiện mong muốn.

Không chọn primary metric sau khi đã xem nhiều dashboard và chỉ báo metric thuận lợi nhất.

## 9. Guardrail và diagnostic metrics

Primary metric không đủ để bảo vệ hệ thống.

### Guardrail metrics

Guardrail là các chỉ số an toàn hoặc chất lượng không được suy giảm quá mức:

- Error rate.
- Crash rate.
- Latency p95/p99.
- Tỷ lệ khiếu nại hoặc hủy.
- Tỷ lệ giao dịch bị đảo ngược.
- Tỷ lệ nội dung bị báo cáo.
- Chi phí phục vụ.

### Diagnostic metrics

Diagnostic metrics giúp hiểu vì sao primary metric thay đổi:

- Impression và click-through rate.
- Tỷ lệ feature missing.
- Model score distribution.
- Tỷ lệ fallback.
- Số lần model được gọi.
- Tỷ lệ human override.

Guardrail cần có ngưỡng và người chịu trách nhiệm. Nếu chỉ theo dõi mà không định nghĩa khi nào phải dừng, nó khó bảo vệ người dùng.

## 10. Định nghĩa estimand và intention-to-treat

Estimand là đại lượng tác động mà thử nghiệm muốn ước lượng.

Với hai nhóm, ITT có thể biểu diễn:

\[
\tau_{ITT}=E[Y\mid Z=1]-E[Y\mid Z=0],
\]

trong đó Z là assignment ngẫu nhiên.

ITT đo tác động của việc được gán vào treatment theo chính sách thử nghiệm, kể cả khi một số đơn vị không thực sự dùng treatment.

Đây thường là câu hỏi phù hợp với rollout: nếu triển khai chính sách gán treatment cho population đủ điều kiện, outcome trung bình thay đổi thế nào?

Nếu treatment không được thực thi đúng hoặc exposure thấp, ITT vẫn phản ánh tác động của chính sách assignment đã thử, nhưng có thể nhỏ hơn tác động khi thực thi hoàn hảo. Cần báo fidelity của triển khai và exposure rate.

## 11. Sample ratio mismatch (SRM)

SRM xảy ra khi tỷ lệ số đơn vị được phân bổ vào các variant khác đáng kể so với tỷ lệ randomization dự kiến.

Ví dụ, thử nghiệm 50/50 nhưng số user được ghi nhận là 65/35. Đây có thể là dấu hiệu:

- Bug trong assignment hoặc bucketing.
- Một variant không được logging.
- Eligibility áp dụng khác nhau giữa nhóm.
- ID bị mất hoặc trùng.
- Một nhánh hệ thống lỗi trước khi ghi assignment.
- Phân tích đếm event thay vì đơn vị randomization.

SRM là tín hiệu cần điều tra trước khi diễn giải outcome. Không sửa bằng cách loại ngẫu nhiên một số hàng để ép tỷ lệ về 50/50.

### Kiểm tra SRM

Với số nhóm và tỷ lệ kỳ vọng đã định trước, có thể dùng chi-square goodness-of-fit test. Cần kiểm tra ở đúng đơn vị randomization và population đủ điều kiện.

Một p-value nhỏ không cho biết nguyên nhân SRM; nó chỉ cho biết số lượng quan sát lệch đáng kể so với tỷ lệ kỳ vọng theo mô hình kiểm định.

## 12. Kiểm tra logging và exposure integrity

Trước khi đọc kết quả:

- Mỗi unit chỉ có một assignment hợp lệ cho experiment.
- Assignment được ghi trước outcome.
- Variant không bị thay đổi ngoài protocol.
- Exposure log có timestamp và model version.
- Control không vô tình gọi treatment.
- Không có traffic ngoài eligibility bị trộn vào phân tích.
- Event deduplication và identity stitching nhất quán.
- Outcome được ghi theo cùng định nghĩa giữa hai nhóm.

Nếu một variant làm tăng lỗi logging, phân tích outcome có thể bị lệch ngay cả khi mô hình không có vấn đề.

## 13. Cỡ mẫu và minimum detectable effect

Cỡ mẫu phụ thuộc:

- Baseline rate hoặc variance.
- Minimum detectable effect (MDE).
- Significance level \(\alpha\).
- Statistical power \(1-\beta\).
- Tỷ lệ phân bổ giữa các nhóm.
- Tương quan nếu randomize theo cluster hoặc đo lặp theo user.

MDE là mức cải thiện nhỏ nhất mà thử nghiệm được thiết kế để phát hiện với power đã chọn. MDE nên gắn với giá trị thực tiễn, không chỉ chọn để thời gian thử nghiệm ngắn.

Với conversion rate nhị phân, ước lượng ban đầu thường dùng công thức so sánh hai tỷ lệ. Với metric liên tục, cần baseline variance. Khi có clustering hoặc repeated measures, cỡ mẫu cần điều chỉnh theo thiết kế.

Không tăng thời gian thử nghiệm vô hạn để tìm một p-value nhỏ. Nếu thử nghiệm không đủ power, kết quả không có ý nghĩa thống kê không chứng minh hai phương án tương đương.

## 14. Statistical significance và practical significance

P-value nhỏ không đồng nghĩa mức cải thiện có giá trị nghiệp vụ lớn.

Ví dụ:

- Conversion tăng 0,05 điểm phần trăm nhưng tạo thêm chi phí phục vụ đáng kể.
- Latency giảm 2 ms nhưng không ảnh hưởng SLA hoặc trải nghiệm.
- Recall tăng nhưng false positive tăng vượt mức nhân viên có thể xử lý.

Nên báo:

- Effect size tuyệt đối.
- Effect size tương đối.
- Confidence interval.
- P-value hoặc phương pháp suy luận.
- Chi phí và guardrails.
- MDE và mức tác động tối thiểu có ý nghĩa thực tiễn.

Nếu confidence interval chứa cả tác động có lợi đáng kể và tác động có hại đáng kể, kết quả còn chưa đủ chính xác để ra quyết định chắc chắn.

## 15. Chọn thời lượng thử nghiệm

Thời lượng không chỉ phụ thuộc số user mỗi ngày. Cần bao phủ:

- Chu kỳ ngày trong tuần.
- Chu kỳ thanh toán hoặc mùa vụ.
- Thời gian outcome xuất hiện.
- Độ trễ gán nhãn.
- Hành vi mới lạ ban đầu.
- Thời gian cần để người dùng quay lại.

Ví dụ, thử nghiệm retention không thể kết luận sau vài giờ nếu outcome được định nghĩa ở ngày 7. Cần chờ cohort đủ thời gian trưởng thành.

Không dừng thử nghiệm ngay khi metric vừa vượt ngưỡng mong muốn nếu thiết kế là fixed-horizon test. Việc liên tục xem và dừng tùy p-value làm tăng false positive.

## 16. Repeated peeking và sequential testing

Nếu kiểm tra p-value mỗi ngày và dừng khi p-value nhỏ hơn 0,05, xác suất false positive tổng thể sẽ lớn hơn mức 5% của một lần kiểm định cố định.

Hai cách xử lý:

### Fixed-horizon

- Định trước cỡ mẫu hoặc thời lượng.
- Chỉ phân tích xác nhận tại thời điểm đã định.
- Có thể theo dõi guardrail vận hành riêng theo quy tắc dừng an toàn.

### Sequential design

Dùng phương pháp được thiết kế cho việc xem dữ liệu nhiều lần:

- Alpha spending.
- Group sequential boundaries.
- Always-valid confidence sequences hoặc p-values phù hợp.

Không tự áp dụng một ngưỡng p-value cố định sau mỗi lần xem và gọi đó là sequential testing.

## 17. Novelty effect và hiệu ứng dài hạn

Người dùng có thể phản ứng khác trong giai đoạn đầu vì:

- Giao diện hoặc nội dung mới lạ.
- Nhân viên chú ý hơn do biết đang thử nghiệm.
- Người dùng chưa hình thành thói quen mới.
- Một thay đổi tạm thời làm tăng tương tác nhưng giảm giá trị lâu dài.

Nên xem metric theo cohort/time window đã định trước và theo dõi outcome dài hạn nếu quyết định phụ thuộc retention, churn hoặc chất lượng sử dụng.

Không kéo dài thử nghiệm chỉ để chờ kết quả đẹp hơn. Thời lượng và các phân tích theo thời gian cần được xác định trước.

## 18. Interference và network effects

Randomized A/B test đơn giản giả định treatment của một đơn vị không ảnh hưởng outcome của đơn vị khác.

Giả định này có thể sai khi:

- Người dùng tương tác với nhau.
- Nội dung hoặc hàng hóa có nguồn cung hữu hạn.
- Nhân viên phục vụ nhiều khách hàng ở cả hai nhóm.
- Một marketplace thay đổi giá hoặc matching do treatment.
- Một mô hình chống gian lận làm thay đổi hành vi của đối tượng gian lận.

Khi có interference, randomize theo cluster hoặc dùng thiết kế switchback/market-level có thể phù hợp hơn. Phân tích cần phản ánh đơn vị randomization và phụ thuộc giữa các quan sát.

## 19. Cluster randomization và design effect

Khi randomize theo cluster, các đơn vị trong cùng cluster thường có outcome tương quan.

Một xấp xỉ phổ biến cho design effect:

\[
DE=1+(m-1)\rho,
\]

trong đó:

- m là kích thước cluster trung bình.
- \(\rho\) là intraclass correlation (ICC).

Cỡ mẫu hiệu dụng có thể nhỏ hơn số hàng quan sát vì các hàng trong cluster không độc lập.

Nếu chỉ có vài cluster, ước lượng uncertainty có thể rất kém. Cần thiết kế đủ số cluster và dùng phân tích cluster-aware.

## 20. CUPED và variance reduction

CUPED dùng một biến trước thử nghiệm có tương quan với outcome để giảm phương sai.

Một dạng điều chỉnh:

\[
Y_{adj}=Y-\theta(X-\bar X),
\]

trong đó X là metric pre-period và \(\theta\) được ước lượng từ dữ liệu phù hợp.

Lợi ích:

- Có thể tăng power mà không cần tăng thời gian thử nghiệm.
- Giảm nhiễu do khác biệt baseline giữa các đơn vị.

Điều kiện:

- Covariate được đo trước treatment.
- Có quan hệ dự báo với outcome.
- Được áp dụng nhất quán cho cả hai nhóm.
- Không bị treatment ảnh hưởng.

Không dùng biến sau treatment để điều chỉnh theo cách có thể loại bỏ một phần tác động cần đo.

## 21. Phân tích theo user-level thay vì event-level

Nếu randomize theo user, metric thường cần tổng hợp theo user:

- Có chuyển đổi ít nhất một lần hay không.
- Doanh thu mỗi user trong cửa sổ.
- Số phiên mỗi user.
- Thời gian đến sự kiện đầu tiên.

Nếu đếm hàng event như các quan sát độc lập, một user hoạt động nhiều có thể chi phối kết quả và làm standard error quá nhỏ.

Đơn vị phân tích cần khớp đơn vị randomization hoặc dùng phương pháp xử lý clustering phù hợp.

## 22. Heterogeneous treatment effects

Tác động trung bình có thể che giấu sự khác biệt theo:

- Người dùng mới/cũ.
- Thiết bị.
- Khu vực.
- Loại sản phẩm.
- Mức độ hoạt động trước thử nghiệm.

Phân tích subgroup hữu ích để hiểu ai được lợi hoặc bị hại, nhưng càng nhiều subgroup càng tăng nguy cơ tìm thấy chênh lệch may mắn.

Nên:

- Xác định subgroup quan trọng trước.
- Báo sample size và confidence interval.
- Phân biệt confirmatory và exploratory analysis.
- Kiểm soát multiple comparisons khi đưa ra nhiều kết luận.
- Xác nhận phát hiện mới trong thử nghiệm độc lập.

Không triển khai treatment riêng cho một subgroup chỉ dựa trên vài mẫu hoặc một kết quả hậu nghiệm.

## 23. A/B test cho mô hình ranking và recommendation

Với ranking/recommendation, offline metrics như NDCG, MAP hoặc Recall@K không đo hết tác động sản phẩm.

Online metrics có thể gồm:

- Click-through rate.
- Conversion per user.
- Revenue per user.
- Session depth.
- Retention.
- Diversity hoặc catalog coverage.
- Hide/report rate.

### Position bias

Item ở vị trí cao có cơ hội được nhìn thấy và nhấp nhiều hơn. Click không phải nhãn relevance thuần túy.

Nếu thay ranking, phân phối vị trí cũng thay đổi. Cần tránh diễn giải click tăng như chất lượng nội dung tăng nếu không kiểm soát exposure và position effects.

### Long-term effects

Một recommender có thể tối ưu click ngắn hạn nhưng làm giảm diversity, khám phá hoặc retention. Cần guardrail và metric dài hạn.

## 24. A/B test cho mô hình dự báo hoặc quyết định

Với mô hình dự báo:

- Đo outcome thực tế sau dự báo.
- Xác định cửa sổ thời gian phù hợp.
- Theo dõi tỷ lệ quyết định được chấp nhận.
- Đo chi phí sai số theo nghiệp vụ.

Với mô hình quyết định:

- Ghi cả đề xuất model và quyết định cuối của con người.
- Theo dõi override rate và lý do override.
- Đo outcome sau quyết định.
- Kiểm tra treatment có làm thay đổi quy trình làm việc không.

Nếu con người có quyền override, treatment là mô hình cộng với quy trình sử dụng output, không chỉ riêng model artifact.

## 25. Delayed outcomes và censoring

Một số outcome chỉ quan sát được sau thời gian dài:

- Churn.
- Default.
- Hoàn trả.
- Bảo hành.
- Retention.

Nếu kết thúc thử nghiệm trước khi đủ thời gian, một số cohort chưa có outcome hoàn chỉnh. Đây là right censoring hoặc label maturity issue tùy thiết kế.

Không gán các outcome chưa đến hạn thành 0. Cần:

- Định nghĩa maturity window.
- Báo số cohort đủ trưởng thành.
- Dùng survival analysis hoặc phương pháp phù hợp nếu cần.
- Chờ đủ cửa sổ cho primary endpoint nếu thiết kế yêu cầu.

## 26. Safety monitoring và dừng thử nghiệm

Một thử nghiệm có thể cần dừng sớm vì rủi ro an toàn hoặc vận hành, dù primary metric chưa đủ mẫu.

Định trước:

- Ngưỡng crash/error.
- Ngưỡng latency.
- Ngưỡng khiếu nại hoặc harm.
- Quyền quyết định dừng.
- Quy trình rollback.
- Cách ghi nhận lý do dừng.

Safety stopping khác với dừng vì p-value vừa thuận lợi. Có thể theo dõi guardrail liên tục bằng ngưỡng vận hành được phê duyệt mà không dùng nó để tuyên bố hiệu quả thống kê sớm.

## 27. Quy trình rollout theo giai đoạn

Một rollout có kiểm soát có thể gồm:

1. Offline validation và data checks.
2. Shadow deployment để kiểm tra pipeline, latency và output.
3. Canary nhỏ để phát hiện lỗi nghiêm trọng.
4. Randomized experiment để đo tác động.
5. Mở rộng traffic theo các ngưỡng đã định.
6. Theo dõi sau rollout và duy trì holdout nếu cần.

Canary và A/B test có mục tiêu khác nhau. Canary phát hiện rủi ro khi tăng traffic; A/B test ước lượng tác động giữa các nhóm được randomize.

Không mở rộng traffic chỉ vì model score offline tăng.

## 28. Quyết định sau thử nghiệm

Có ba nhóm quyết định thường gặp:

### Rollout

Chỉ cân nhắc khi:

- Primary metric đạt tiêu chí đã định.
- Confidence interval và effect size đủ thuyết phục.
- Guardrails không vượt ngưỡng rủi ro.
- Không có subgroup quan trọng bị ảnh hưởng không chấp nhận được.
- Pipeline và logging đáng tin cậy.

### Rollback

Thực hiện khi:

- Guardrail vi phạm ngưỡng an toàn.
- Có lỗi nghiêm trọng về dữ liệu hoặc serving.
- Outcome chính xấu đi ở mức có ý nghĩa.
- Có bằng chứng harm cần ngăn chặn.

### Thử nghiệm tiếp hoặc chưa kết luận

Phù hợp khi:

- Cỡ mẫu chưa đủ.
- Outcome chưa trưởng thành.
- CI còn rộng.
- SRM hoặc logging chưa được giải quyết.
- Có kết quả trái chiều cần một thiết kế mới.

Không có ý nghĩa thống kê không đồng nghĩa hai phiên bản giống hệt nhau. Cần phân biệt “không phát hiện được khác biệt” với “đã chứng minh tương đương”.

## 29. Ví dụ Python: kiểm tra sample ratio mismatch

Ví dụ giả định randomization 50/50 ở cấp user và bảng assignment đã được deduplicate theo user. Kiểm tra phải dùng số đơn vị được assign, không dùng số event hoặc số lần exposure.

~~~python
import numpy as np
from scipy.stats import chisquare

observed = np.array([5200, 4800])
expected_share = np.array([0.50, 0.50])

total = observed.sum()
expected = total * expected_share

result = chisquare(
    f_obs=observed,
    f_exp=expected,
)

print("Observed counts:", observed)
print("Expected counts:", expected)
print("Chi-square:", result.statistic)
print("SRM p-value:", result.pvalue)

if result.pvalue < 0.001:
    print("Investigate assignment, eligibility and logging before analysis.")
~~~

Ngưỡng 0,001 ở đây là một quy tắc cảnh báo minh họa, không phải chuẩn bắt buộc cho mọi nền tảng. Nếu phát hiện SRM, điều tra assignment, eligibility, identity, logging và event deduplication trước khi phân tích outcome.

## 30. Ví dụ Python: phân tích conversion theo đơn vị randomization

Ví dụ giả định mỗi hàng là một user đã được assign đúng một lần và cột converted là 0/1 trong cửa sổ outcome đã định trước.

~~~python
import pandas as pd
from statsmodels.stats.proportion import proportions_ztest

# columns: user_id, variant, converted
# One row per randomized user.
if assignments["user_id"].duplicated().any():
    raise ValueError(
        "Aggregate outcomes to one row per randomized user before analysis."
    )

user_level = assignments[
    ["user_id", "variant", "converted"]
].copy()

summary = (
    user_level.groupby("variant")["converted"]
    .agg(["sum", "count", "mean"])
)
print(summary)

control = summary.loc["control"]
treatment = summary.loc["treatment"]

successes = [
    int(control["sum"]),
    int(treatment["sum"]),
]
sample_sizes = [
    int(control["count"]),
    int(treatment["count"]),
]

z_stat, p_value = proportions_ztest(
    count=successes,
    nobs=sample_sizes,
    alternative="two-sided",
)

absolute_lift = treatment["mean"] - control["mean"]
relative_lift = (
    absolute_lift / control["mean"]
    if control["mean"] != 0
    else float("nan")
)

print("Absolute lift:", absolute_lift)
print("Relative lift:", relative_lift)
print("Z statistic:", z_stat)
print("Two-sided p-value:", p_value)
~~~

Ví dụ dùng kiểm định hai tỷ lệ cho một metric nhị phân và giả định user-level observations độc lập. Nếu randomize theo cluster, có repeated observations hoặc metric bị lệch mạnh, cần dùng phân tích phù hợp với thiết kế thay vì áp dụng z-test trực tiếp.

## 31. Ví dụ Python: CUPED adjustment

Ví dụ dùng metric pre-period để điều chỉnh metric post-period. Treatment được randomize ở cấp user; covariate pre-period phải được đo trước assignment.

~~~python
import statsmodels.formula.api as smf

# One row per randomized unit.
# metric_pre is measured before assignment.
# metric_post is measured in the predefined experiment window.
fit = smf.ols(
    "metric_post ~ treatment + metric_pre",
    data=experiment_users,
).fit(cov_type="HC3")

print(fit.summary())
print("Adjusted treatment effect:", fit.params["treatment"])
print("95% CI:", fit.conf_int().loc["treatment"].tolist())
~~~

Ở đây treatment cần được mã hóa 0/1. Ví dụ dùng robust standard errors ở cấp hàng; nếu randomize theo cluster hoặc có phụ thuộc nội cụm, cần cluster-robust inference ở cấp randomization unit. Không đưa covariate sau treatment vào mô hình điều chỉnh nếu nó có thể là mediator.

## 32. Những lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Chỉ dựa vào offline score | Không đo hành vi và tác động production | Dùng online experiment phù hợp |
| Nhầm shadow với A/B test | Shadow output không điều khiển trải nghiệm | Dùng randomized exposure để đo tác động |
| Randomize theo request khi hiệu ứng kéo dài theo user | Cùng user nhận nhiều treatment | Randomize theo user/account |
| Phân tích chỉ người đã exposed | Exposure có thể phụ thuộc treatment | Primary analysis theo ITT |
| Không kiểm tra SRM | Có thể có bug assignment/logging | Kiểm tra assignment counts trước outcome |
| Đếm event thay vì randomization units | User hoạt động nhiều bị tính quá mức | Tổng hợp theo unit hoặc dùng cluster-aware model |
| Chọn metric sau khi xem dashboard | Multiple comparisons và cherry-picking | Định trước primary metric |
| Dừng khi p-value vừa nhỏ | False positive tăng do repeated peeking | Fixed horizon hoặc sequential design |
| Kết thúc trước khi outcome trưởng thành | Coi nhãn chưa đến hạn như không xảy ra | Định nghĩa maturity window |
| Bỏ qua novelty effect | Tác động ngắn hạn bị nhầm là dài hạn | Theo dõi cohort/time windows đã định |
| Không xét interference | Control và treatment ảnh hưởng lẫn nhau | Cluster hoặc switchback design |
| Không đặt guardrails | Primary metric tăng nhưng hệ thống gây harm | Định trước safety thresholds |
| Dùng per-protocol thay ITT | Có thể tạo selection bias | Báo ITT là primary, exposure là diagnostic |
| Không kiểm tra serving parity | Offline và online dùng feature khác nhau | Shadow/replay và version logging |
| Kết luận tương đương từ p-value lớn | Thiếu power không chứng minh equivalence | Dùng equivalence/non-inferiority design nếu cần |
| Rollout theo subgroup hậu nghiệm | Có thể chọn nhầm hiệu ứng may mắn | Định trước subgroup và xác nhận độc lập |

## 33. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Offline/online gap

Một recommender có NDCG@10 tăng 6% offline nhưng conversion online không đổi và retention giảm.

1. Nêu ít nhất bốn giả thuyết có thể giải thích.
2. Đề xuất diagnostic metrics và guardrails.

### Bài 2 — Chọn randomization unit

Một nhân viên xử lý hồ sơ của nhiều khách hàng. Treatment thay đổi giao diện gợi ý của nhân viên và có thể ảnh hưởng cách họ xử lý các hồ sơ khác.

Nên randomize theo request, customer, employee hay team? Giải thích trade-off.

### Bài 3 — SRM

Thử nghiệm dự kiến 50/50 nhưng assignment log có 7.000 control và 5.000 treatment.

1. Có nên phân tích conversion ngay không?
2. Nêu các nguồn lỗi cần kiểm tra.

### Bài 4 — ITT và exposure

70% user được assign treatment thực sự nhìn thấy nội dung mới; control có 5% user nhìn thấy do cache bug.

Vì sao không nên chỉ lọc những người đã nhìn thấy nội dung? Cần xử lý thế nào?

### Bài 5 — Repeated peeking

Nhóm chạy thử nghiệm 30 ngày nhưng xem p-value mỗi ngày và dừng vào ngày đầu tiên p < 0,05.

Rủi ro là gì? Nêu hai cách thiết kế lại.

### Bài 6 — Delayed outcome

Mô hình dự báo default có outcome trưởng thành sau 90 ngày. Thử nghiệm mới chạy 30 ngày.

Vì sao chưa thể dùng default rate của cohort chưa trưởng thành như metric cuối? Nên theo dõi gì trong thời gian chờ?

### Bài 7 — Cluster effect

Một thử nghiệm randomize theo cửa hàng, mỗi cửa hàng có nhiều khách hàng. Vì sao z-test trên từng khách hàng có thể đánh giá sai độ bất định?

### Bài 8 — Quyết định rollout

Treatment tăng conversion 1,2% tương đối, CI 95% từ -0,2% đến 2,6%; latency p95 tăng 18% và vượt guardrail.

Có nên rollout toàn bộ không? Nêu cách diễn giải.

### Gợi ý tự đối chiếu

1. NDCG offline không phản ánh position/exposure, catalog diversity, latency, novelty, user adaptation hoặc conversion funnel. Theo dõi impression, CTR, conversion per user, retention cohort, diversity, hide/report rate và latency.
2. Nếu nhân viên dùng giao diện mới trên nhiều hồ sơ và học từ treatment, randomize theo employee hoặc team có thể giảm contamination. Nếu nhân viên tương tác trong team, cluster theo team. Cần đủ số cluster và phân tích cluster-aware.
3. Chưa nên diễn giải outcome trước khi điều tra SRM. Kiểm tra eligibility, assignment service, identity stitching, logging, exposure, lỗi theo variant và deduplication.
4. Lọc exposed có thể tạo selection bias vì exposure là biến sau assignment. Giữ ITT là phân tích chính, điều tra cache bug, báo exposure fidelity và sửa logging/serving trước thử nghiệm xác nhận.
5. Repeated peeking làm tăng false positive. Dùng fixed horizon với cỡ mẫu định trước hoặc sequential design có alpha-spending/always-valid inference.
6. Cohort chưa đủ 90 ngày có outcome chưa quan sát; không thể xem là không default. Theo dõi leading indicators đã xác thực, tỷ lệ cohort trưởng thành, lỗi vận hành và chờ outcome chính.
7. Khách hàng trong cùng cửa hàng có thể tương quan. z-test IID bỏ qua ICC và làm standard error quá nhỏ. Dùng cluster-robust hoặc randomization inference ở cấp cửa hàng.
8. Không rollout toàn bộ khi guardrail đã vượt ngưỡng. CI của conversion còn chứa tác động âm nhỏ; cần điều tra latency, tối ưu serving và chạy xác nhận mới nếu thay đổi treatment.

## 34. Checklist thiết kế online experiment

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Question | Câu hỏi thử nghiệm có nêu population, treatment và outcome không? |
| Variants | Control và treatment có khác đúng thành phần cần kiểm tra không? |
| Unit | Đơn vị randomization và phân tích đã thống nhất chưa? |
| Eligibility | Quy tắc đủ điều kiện có được xác định trước assignment không? |
| Assignment | Bucketing có ngẫu nhiên, ổn định và được log không? |
| Exposure | Assignment và actual exposure có được phân biệt không? |
| Estimand | ITT hay estimand khác đã được định nghĩa chưa? |
| Primary metric | Tử số, mẫu số, cửa sổ và hướng cải thiện đã khóa chưa? |
| Guardrails | Ngưỡng an toàn và người chịu trách nhiệm dừng đã rõ chưa? |
| SRM | Có kiểm tra sample ratio mismatch ở đúng unit không? |
| Logging | Assignment, model version, exposure và outcome có nối được không? |
| Power | MDE, alpha, power và cỡ mẫu có được tính trước không? |
| Duration | Thời lượng có bao phủ chu kỳ và outcome maturity không? |
| Peeking | Fixed horizon hay sequential method đã được chọn chưa? |
| Interference | Có carryover hoặc network effect cần cluster randomization không? |
| Analysis | Có phân tích theo randomization unit và xử lý clustering không? |
| Subgroups | Nhóm chính đã định trước và có đủ support không? |
| Decision | Rollout, rollback và inconclusive criteria đã rõ chưa? |
| Follow-up | Có kế hoạch monitoring sau rollout không? |

**Ghi nhớ:** Offline evaluation đo mô hình trên dữ liệu tham chiếu; online experiment đo tác động của một chính sách sử dụng mô hình trong môi trường thật. Hãy định nghĩa treatment, control, randomization unit, primary metric và guardrails trước khi chạy. Kiểm tra SRM và logging, phân tích theo assignment, xử lý repeated peeking, interference và outcome trễ. Chỉ rollout khi hiệu quả có ý nghĩa thực tiễn, guardrails an toàn và kết quả được đo bằng một thiết kế đáng tin cậy.
