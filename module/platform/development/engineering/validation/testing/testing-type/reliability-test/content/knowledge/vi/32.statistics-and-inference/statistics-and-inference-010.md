# Phân biệt cải thiện có ý nghĩa với biến động ngẫu nhiên

Sau khi tối ưu một dịch vụ, dashboard có thể cho thấy p95 latency giảm, tỷ lệ lỗi thấp hơn hoặc thời gian failover ngắn hơn. Tuy nhiên, một thay đổi quan sát được chưa chắc là cải thiện thật. Traffic có thể nhẹ hơn, cache nóng hơn, vùng triển khai khác, số mẫu ít hoặc phép đo dao động tự nhiên. Nếu kết luận từ một vài con số mà không xem độ bất định, nhóm có thể triển khai một thay đổi không đem lại lợi ích, hoặc bỏ qua một cải thiện có giá trị vì kết quả chưa đủ rõ.

Thống kê và suy luận giúp phân biệt tín hiệu của thay đổi với nhiễu trong dữ liệu. Trong kiểm thử độ tin cậy, mục tiêu không chỉ là hỏi “metric có tăng hay giảm?” mà còn phải hỏi “mức thay đổi lớn đến đâu, có đủ bằng chứng rằng thay đổi không chỉ do ngẫu nhiên, và có đáng kể với người dùng hoặc SLO không?”. Một kết quả có ý nghĩa thống kê vẫn có thể quá nhỏ để tạo khác biệt thực tế. Ngược lại, một cải thiện có tác động lớn nhưng mẫu quá ít có thể chưa đạt ngưỡng tin cậy để kết luận.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Trong chương Thống kê và suy luận, nội dung hướng dẫn cách thiết kế phép so sánh trước/sau hoặc control/treatment, chọn metric và đơn vị phân tích, định lượng effect size, confidence interval và p-value, xử lý tail latency cùng sự kiện hiếm, kiểm soát multiple comparisons và xu hướng thời gian, rồi đưa ra quyết định dựa trên cả bằng chứng thống kê lẫn mức cải thiện thực tế.

## 1. Hai câu hỏi khác nhau: có tín hiệu hay có giá trị?

Khi đánh giá một thay đổi reliability, cần tách hai câu hỏi:

1. **Ý nghĩa thống kê:** dữ liệu quan sát có đủ bằng chứng để bác bỏ giả thuyết rằng khác biệt chỉ là biến động ngẫu nhiên theo mô hình đã chọn không?
2. **Ý nghĩa thực tiễn:** mức khác biệt có đủ lớn để cải thiện trải nghiệm người dùng, giảm rủi ro, tiết kiệm error budget hoặc đáp ứng mục tiêu vận hành không?

Hai câu hỏi liên quan nhưng không thay thế nhau.

| Kết quả | Ý nghĩa thống kê | Ý nghĩa thực tiễn | Cách diễn giải |
|---|---|---|---|
| A | Có | Có | Có bằng chứng về thay đổi và mức thay đổi đáng giá |
| B | Có | Không | Khác biệt có thể rất nhỏ; không nhất thiết đáng triển khai |
| C | Chưa đủ | Có thể có | Ước lượng có vẻ lớn nhưng còn bất định; cần thêm dữ liệu hoặc thử nghiệm tốt hơn |
| D | Chưa đủ | Không rõ/không | Chưa có bằng chứng đủ mạnh về lợi ích |

Ví dụ, một thay đổi giảm p95 latency từ 200 ms xuống 199 ms trên hàng triệu request có thể đạt ý nghĩa thống kê, nhưng 1 ms có thể không đáng kể so với chi phí và rủi ro triển khai. Một thay đổi khác có thể giảm thời gian phục hồi từ 12 phút xuống 7 phút trong một số ít lần thử; mức giảm có giá trị lớn, nhưng số lần thử ít khiến ước lượng còn rộng.

Vì vậy, trước khi chạy thử nghiệm, nhóm cần xác định mức cải thiện tối thiểu có ý nghĩa (minimum practically important difference hoặc practical threshold), cùng độ bất định có thể chấp nhận.

## 2. Biến động ngẫu nhiên trong phép đo reliability

Metric hệ thống thay đổi theo thời gian và điều kiện chạy. Ngay cả khi code không đổi, cùng một workload cũng có thể tạo ra kết quả khác nhau.

Các nguồn biến động thường gặp:

- Traffic mix thay đổi: tỷ lệ read/write, endpoint, tenant hoặc payload khác nhau.
- Mức tải và concurrency thay đổi theo thời điểm.
- Cache warm/cold, connection pool warm-up và JIT compilation.
- CPU scheduling, GC pause, I/O queue, noisy neighbor và autoscaling.
- Network latency, packet loss, DNS cache và routing.
- Database checkpoint, vacuum, compaction, replication lag hoặc backup.
- Vùng, node, instance type, kernel, runtime hoặc dependency version khác nhau.
- Số lượng request ít hoặc sự kiện lỗi hiếm.
- Cách lấy mẫu, scrape interval, histogram bucket và thời điểm cắt cửa sổ.

Một phép đo trước/sau có thể nhầm tác động của thời gian trong ngày với tác động của bản sửa. Ví dụ, deploy phiên bản mới vào giờ thấp điểm rồi so với phiên bản cũ trong giờ cao điểm sẽ không tạo ra so sánh công bằng.

### 2.1. Noise khác với bias

**Noise** là biến động không có hướng cố định quanh giá trị thực hoặc quá trình đang đo. **Bias** là sai lệch có hệ thống khiến phép đo nghiêng về một kết quả.

Ví dụ noise: p95 thay đổi vài mili giây giữa các cửa sổ do scheduling. Ví dụ bias: phiên bản mới chỉ được đo trên node có CPU nhanh hơn, hoặc chỉ lấy request thành công và loại timeout khỏi mẫu.

Tăng số mẫu có thể giảm bất định do noise nếu các quan sát phù hợp với giả định lấy mẫu. Tăng số mẫu không tự sửa bias. Cần thiết kế control, randomization, stratification và instrumentation đúng trước khi chạy.

### 2.2. Phân biệt biến động của hệ thống và biến động của phép đo

Metric có thể dao động vì hệ thống thực sự thay đổi, hoặc vì công cụ đo lấy mẫu/aggregate khác nhau. Ví dụ, p95 tính từ histogram đã scrape có thể khác p95 từ raw request latency; scrape interval quá thưa có thể làm mất burst ngắn.

Ghi rõ:

- Metric được tính ở client, gateway, service hay backend.
- Mẫu số gồm những request nào.
- Cách xử lý timeout, retry, cancellation và request bị drop.
- Histogram bucket, sampling rate và aggregation window.
- Đồng hồ, timestamp và cách đồng bộ giữa các nguồn.
- Phiên bản dashboard/query và định nghĩa SLI.

Nếu định nghĩa metric thay đổi giữa hai phiên bản, chênh lệch có thể đến từ cách đo thay vì hành vi hệ thống.

## 3. Xác định câu hỏi và giả thuyết trước khi xem kết quả

Một thử nghiệm tốt bắt đầu bằng câu hỏi cụ thể. Tránh bắt đầu bằng việc mở dashboard, tìm metric nào đang tốt lên rồi chọn metric đó làm bằng chứng.

Ví dụ câu hỏi:

“Việc giới hạn concurrency của reconnect có làm giảm p99 request latency sau database restart mà không làm tăng RTO hoặc tỷ lệ operation thất bại không?”

Có thể xác định:

- **Metric chính:** p99 user-facing request latency trong cửa sổ recovery.
- **Metric bảo vệ:** request success rate, RTO, database connection count và operation correctness.
- **Treatment:** cấu hình reconnect có concurrency limit và jitter.
- **Control:** cấu hình hiện tại đã được xác định trước.
- **Đơn vị phân tích:** một lần restart độc lập hoặc một cụm thử nghiệm, tùy thiết kế.
- **Mức cải thiện thực tế tối thiểu:** ví dụ giảm p99 ít nhất 10% mà không làm xấu metric bảo vệ.
- **Thời lượng/cỡ mẫu:** xác định từ biến động baseline và mức hiệu ứng cần phát hiện.

### 3.1. Null hypothesis và alternative hypothesis

Giả thuyết không (null hypothesis, \(H_0\)) mô tả trạng thái không có khác biệt hoặc không đạt mức cải thiện đã định. Giả thuyết đối (alternative hypothesis, \(H_1\)) mô tả thay đổi mà nhóm muốn kiểm tra.

Ví dụ với latency:

- \(H_0: \mu_{new} - \mu_{old} = 0\)
- \(H_1: \mu_{new} - \mu_{old} < 0\)

Đây là ví dụ kiểm tra trung bình và hướng giảm. Với p95/p99, tỷ lệ lỗi hoặc RTO, cần dùng phương pháp phù hợp với phân bố và thiết kế lấy mẫu; không mặc định áp dụng kiểm định trung bình.

Có thể dùng kiểm định hai phía nếu cả cải thiện lẫn suy giảm đều quan trọng. Kiểm định một phía chỉ phù hợp khi hướng đã được xác định trước và thay đổi theo hướng ngược lại không được xem là bằng chứng cho giả thuyết đã đặt.

### 3.2. Định nghĩa metric chính và guardrail

Chọn một metric chính hoặc một số rất ít metric chính để tránh tìm kiếm sau khi xem dữ liệu. Guardrail là các metric không được xấu đi quá mức.

Ví dụ:

- Metric chính: tỷ lệ operation hoàn tất đúng trong 30 giây sau failover.
- Guardrail: không có transaction đã ACK bị mất; duplicate bằng 0; RTO không vượt 2 phút; database sessions không vượt capacity budget.

Một thay đổi có thể cải thiện latency nhưng làm tăng data loss hoặc giảm durability. Khi guardrail bị vi phạm, không được kết luận thay đổi là thành công chỉ vì metric chính tốt lên.

## 4. Chọn đơn vị phân tích và thiết kế so sánh

Chọn sai đơn vị phân tích là một nguồn kết luận sai phổ biến. Hàng triệu request trong một lần restart không tương đương hàng triệu lần restart độc lập. Các request trong cùng một incident chia sẻ cùng điều kiện hệ thống và có tương quan.

### 4.1. Request, instance, cluster và experiment run

| Đơn vị | Khi phù hợp | Lưu ý |
|---|---|---|
| Request | Đánh giá latency/error ở workload đủ độc lập hoặc mô hình có xử lý clustering | Request cùng node/cửa sổ thường tương quan |
| Operation | Đánh giá kết quả nghiệp vụ, retry và duplicate | Một operation có thể có nhiều attempt |
| Instance | So sánh behavior giữa process/node | Instance có thể khác tải hoặc phần cứng |
| Cluster/region | Đánh giá failover, overload và capacity | Số cluster độc lập thường nhỏ |
| Experiment run | Đánh giá một lần fault injection hoặc restart | Các run cần điều kiện và quy trình tương đương |
| Time window | Đánh giá SLI theo thời gian | Các cửa sổ liên tiếp có autocorrelation |

Nếu treatment được áp dụng cho toàn cluster, cluster hoặc experiment run có thể là đơn vị phân tích chính. Không dùng từng request như quan sát độc lập để tạo cỡ mẫu giả lớn (pseudoreplication).

### 4.2. Before/after

Thiết kế trước/sau đo cùng hệ thống ở hai giai đoạn. Nó dễ triển khai nhưng nhạy với thay đổi theo thời gian: traffic, dependency, deployment, seasonality và cấu hình hạ tầng.

Để tăng độ tin cậy:

- Chọn các cửa sổ có traffic mix tương đương.
- Ghi các thay đổi hạ tầng và dependency.
- Dùng cùng workload generator và dataset.
- So sánh nhiều chu kỳ thay vì một snapshot.
- Dùng control group nếu có thể.
- Phân tích theo region/endpoint/tenant để phát hiện composition shift.

### 4.3. Control và treatment

Control chạy cấu hình hiện tại; treatment chạy thay đổi mới. Nếu có thể, phân bổ ngẫu nhiên các đơn vị độc lập vào hai nhóm. Randomization giúp cân bằng các yếu tố không quan sát được theo kỳ vọng, nhưng cần đủ số đơn vị và không được để hai nhóm ảnh hưởng lẫn nhau qua shared dependency.

Ví dụ, chia traffic theo tenant hoặc shard có thể phù hợp hơn chia theo request nếu các request cùng tenant chia sẻ cache và database state. Nếu cả control và treatment cùng dùng một database, treatment có thể làm thay đổi tải của control; đây là interference cần được tính đến.

### 4.4. Paired và blocked design

Paired design so sánh hai cấu hình trên cùng một đơn vị hoặc các điều kiện được ghép cặp, ví dụ cùng workload trace chạy trên hai build trong môi trường được reset. Blocking chia mẫu theo yếu tố quan trọng như region, instance type, workload class hoặc time block, rồi so sánh trong từng nhóm.

Các thiết kế này giảm biến động do khác biệt nền nếu pairing/blocking được thực hiện đúng. Cần tránh thứ tự cố định khiến treatment luôn chạy sau control khi cache hoặc hệ thống đã warm hơn. Có thể randomize thứ tự trong từng block.

## 5. Effect size: thay đổi lớn đến đâu?

Effect size mô tả độ lớn của khác biệt. Nó cần được báo cùng đơn vị dễ hiểu với người vận hành.

Các cách báo thường dùng:

- **Absolute difference:** chênh lệch trực tiếp, ví dụ p95 giảm 40 ms.
- **Relative change:** phần trăm thay đổi so với baseline.
- **Risk difference:** chênh lệch tỷ lệ lỗi giữa hai nhóm.
- **Risk ratio:** tỷ lệ giữa hai xác suất lỗi.
- **Rate ratio:** tỷ lệ giữa hai tốc độ sự kiện trên cùng exposure.
- **Standardized effect:** hiệu ứng tính theo độ lệch chuẩn, hữu ích khi so thang đo khác nhau nhưng khó diễn giải vận hành.

Ví dụ, error rate giảm từ 1,0% xuống 0,8%:

\[
Absolute\ change = 0.8\% - 1.0\% = -0.2\ percentage\ points
\]

\[
Relative\ reduction = \frac{1.0\%-0.8\%}{1.0\%} = 20\%
\]

Hai cách diễn đạt đều đúng nhưng nhấn mạnh khía cạnh khác nhau. “Giảm 20%” nghe lớn hơn “giảm 0,2 điểm phần trăm”; cần báo cả hai và số request lỗi thực tế.

### 5.1. Practical threshold

Practical threshold là mức thay đổi nhỏ nhất có giá trị với quyết định. Nó có thể dựa trên:

- Mục tiêu SLO hoặc error budget.
- Mức giảm downtime có ý nghĩa với người dùng.
- Chi phí hạ tầng hoặc độ phức tạp vận hành.
- Rủi ro triển khai và chi phí rollback.
- Ngưỡng capacity hoặc saturation.
- Yêu cầu RTO/RPO.

Ví dụ, nếu SLO p99 là 500 ms và baseline ổn định quanh 300 ms, giảm từ 300 xuống 295 ms có thể ít ý nghĩa. Nhưng nếu p99 đang ở 520 ms, giảm xuống 490 ms có thể đưa dịch vụ trở lại trong SLO và có giá trị vận hành rõ rệt.

### 5.2. Guardrail quan trọng hơn điểm trung bình

Một thay đổi có thể giảm mean latency nhưng làm tăng tail latency hoặc error rate. Vì vậy, effect size phải được xem cùng metric guardrail. Với reliability, một số điều kiện là hard invariant: transaction đã ACK không được mất, stale leader không được ghi, và dữ liệu không được sai invariant. Những điều kiện này không nên được bù trừ bằng cải thiện throughput.

## 6. Confidence interval và độ bất định

Confidence interval (CI) mô tả mức độ bất định của ước lượng theo phương pháp và giả định đã chọn. Một khoảng 95% CI trong repeated sampling có nghĩa là quy trình tạo khoảng sẽ bao phủ tham số thật trong khoảng 95% lần lấy mẫu nếu các giả định mô hình đúng. Nó không có nghĩa xác suất tham số thật nằm trong khoảng đã tính là 95% theo cách diễn giải tần suất cổ điển.

Ví dụ, ước lượng giảm p95 là 35 ms với 95% CI từ 8 ms đến 62 ms. Dữ liệu gợi ý cải thiện, nhưng độ lớn còn bất định. Nếu practical threshold là giảm ít nhất 20 ms, khoảng hiện tại chứa cả mức nhỏ hơn và lớn hơn threshold; cần cân nhắc thêm dữ liệu hoặc thiết kế chính xác hơn.

### 6.1. Khoảng tin cậy cho chênh lệch

Với hai nhóm độc lập và metric gần phân phối phù hợp, CI của chênh lệch thường có dạng:

\[
Estimate \pm Critical\ Value \times Standard\ Error
\]

Standard error phụ thuộc cỡ mẫu, phương sai và thiết kế. Không dùng công thức cho hai nhóm độc lập nếu dữ liệu được paired hoặc clustered mà không điều chỉnh. Với latency lệch phải hoặc quantile, bootstrap hoặc phương pháp quantile phù hợp có thể hữu ích hơn công thức trung bình đơn giản.

### 6.2. CI cho tỷ lệ lỗi

Với \(x\) lỗi trong \(n\) request hợp lệ, ước lượng tỷ lệ lỗi là:

\[
\hat p = \frac{x}{n}
\]

Khi số lỗi ít hoặc tỷ lệ gần 0/1, khoảng Wald đơn giản có thể hoạt động kém. Wilson interval hoặc exact binomial interval thường phù hợp hơn. Nếu request có tương quan theo incident, cần phân tích ở cấp run/cluster hoặc dùng phương pháp điều chỉnh tương quan; tăng request count không giải quyết được số run độc lập quá ít.

### 6.3. CI rộng và CI hẹp

CI rộng cho biết dữ liệu chưa xác định effect size chính xác. CI hẹp giúp quyết định dễ hơn nhưng chỉ có giá trị nếu thiết kế không bias và metric được đo đúng. CI hẹp quanh một metric sai hoặc trên mẫu không đại diện vẫn tạo kết luận sai.

## 7. P-value và cách diễn giải đúng

P-value là xác suất, giả sử null hypothesis và các giả định của kiểm định đúng, quan sát được thống kê kiểm định ít nhất cực đoan như dữ liệu hiện tại. Nó không phải xác suất \(H_0\) đúng, không đo độ lớn hiệu ứng và không nói thay đổi có đáng triển khai hay không.

Một p-value nhỏ có thể xuất hiện với hiệu ứng rất nhỏ nếu cỡ mẫu lớn. Một p-value lớn có thể xuất hiện khi hiệu ứng đáng kể nhưng cỡ mẫu nhỏ hoặc dữ liệu nhiễu.

Không nên:

- Diễn giải `p = 0.03` thành “có 97% xác suất bản sửa tốt hơn”.
- Xem `p > 0.05` là bằng chứng hai cấu hình tương đương.
- Chọn ngưỡng p-value sau khi xem dữ liệu.
- Chạy nhiều phép kiểm định rồi chỉ báo phép có p-value nhỏ nhất.
- Dùng p-value thay cho effect size và confidence interval.

### 7.1. Không có ý nghĩa thống kê không đồng nghĩa không có tác động

Nếu khoảng tin cậy còn rộng, dữ liệu có thể chưa đủ để phân biệt tác động thực với noise. Kết luận đúng là “chưa đủ bằng chứng”, không phải “không có khác biệt”.

### 7.2. Kiểm tra tương đương và non-inferiority

Đôi khi mục tiêu không phải chứng minh treatment tốt hơn, mà chứng minh nó không kém hơn quá một ngưỡng. Ví dụ, một thay đổi giảm chi phí nhưng không được làm p99 latency xấu hơn 5%.

Non-inferiority/equivalence cần định nghĩa margin trước khi thử và dùng phương pháp kiểm định phù hợp. Không thể kết luận hai cấu hình tương đương chỉ vì kiểm định khác biệt không có ý nghĩa thống kê.

## 8. Cỡ mẫu, power và minimum detectable effect

Cỡ mẫu quyết định mức hiệu ứng nào có thể phát hiện với power nhất định trong thiết kế đã chọn. Power là xác suất phát hiện hiệu ứng được giả định khi hiệu ứng đó thực sự tồn tại, theo mô hình và mức alpha đã chọn.

Các yếu tố chính:

- Mức ý nghĩa \(\alpha\), thường được chọn trước.
- Power mục tiêu \(1-\beta\), ví dụ 80% hoặc 90%.
- Variance hoặc tỷ lệ nền.
- Minimum detectable effect (MDE).
- Thiết kế independent/paired/clustered.
- Tỷ lệ phân bổ control/treatment.
- Tỷ lệ mất mẫu hoặc dữ liệu không hợp lệ.

Với metric trung bình, hai nhóm độc lập, phương sai gần bằng nhau và phân bổ bằng nhau, cỡ mẫu mỗi nhóm có thể được ước lượng gần đúng bằng:

\[
n \approx \frac{2\sigma^2 (z_{1-\alpha/2}+z_{1-\beta})^2}{\delta^2}
\]

Trong đó \(\sigma\) là độ lệch chuẩn ước lượng, \(\delta\) là MDE. Đây là công thức xấp xỉ cho thiết kế và giả định cụ thể; không áp dụng trực tiếp cho mọi percentile, tỷ lệ hiếm hoặc dữ liệu clustered.

### 8.1. Chọn MDE theo giá trị vận hành

MDE nên dựa trên mức cải thiện có ý nghĩa thực tiễn. Nếu chọn MDE quá nhỏ, cần cỡ mẫu lớn và thời gian chạy dài để phát hiện một thay đổi ít giá trị. Nếu chọn quá lớn, test có thể bỏ lỡ một cải thiện vừa phải nhưng hữu ích.

### 8.2. Cỡ mẫu không chỉ là số request

Với thử nghiệm failover, một đơn vị độc lập có thể là một lần restart hoặc một lần mất primary. Có 100.000 request trong một lần restart vẫn chỉ có một lần failover. Để ước lượng biến động giữa các lần failover, cần nhiều run độc lập trong điều kiện tương đương.

Với soak test, hàng nghìn điểm metric theo phút không độc lập hoàn toàn vì có autocorrelation. Cần xem xét block/time series methods hoặc tổng hợp theo run/window phù hợp.

### 8.3. Power thấp và kết quả không ổn định

Khi power thấp, kết quả có thể dao động mạnh giữa “có ý nghĩa” và “không có ý nghĩa” tùy mẫu. Không nên diễn giải một p-value sát ngưỡng như ranh giới giữa tốt và xấu. Báo effect size và CI, rồi quyết định có cần thêm run hoặc cải thiện thiết kế.

## 9. Metric latency và tail behavior

Latency thường lệch phải: phần lớn request nhanh, một số ít request rất chậm. Mean có thể không phản ánh trải nghiệm tail. p50, p95, p99 hoặc p99.9 có thể quan trọng hơn, tùy SLO.

### 9.1. Percentile không cộng/trừ đơn giản

Không thể lấy p99 của từng node rồi trung bình để suy ra p99 toàn cụm. Cần hợp nhất histogram/sketch đúng cách hoặc tính từ dữ liệu request phù hợp. Cũng không thể lấy trung bình p99 của nhiều cửa sổ như thể đó là percentile của toàn bộ request.

### 9.2. Ước lượng percentile cần đủ mẫu

Để ước lượng p99, chỉ khoảng 1% quan sát nằm phía trên quantile đó. Với mẫu nhỏ, số điểm tail rất ít nên estimate dễ dao động. p99.9 cần nhiều dữ liệu hơn nữa. Cần báo cỡ mẫu, phương pháp histogram/sketch, bucket resolution và CI nếu quyết định phụ thuộc vào quantile.

### 9.3. Bootstrap cho latency

Bootstrap có thể lấy mẫu lại các quan sát để ước lượng phân phối của statistic như median hoặc p95. Tuy nhiên, lấy mẫu từng request độc lập có thể đánh giá thấp uncertainty khi request có tương quan theo node/time/incident. Với time series, cân nhắc block bootstrap theo cửa sổ hoặc run để giữ cấu trúc tương quan.

### 9.4. Tail latency và SLO

Nếu SLO yêu cầu 99% request dưới 500 ms, cần đo trực tiếp tỷ lệ request đạt deadline hoặc quantile với phương pháp phù hợp. Một p99 giảm nhưng vẫn cao hơn ngưỡng SLO có thể chưa đủ; một p99 không đổi nhưng tỷ lệ request vượt deadline giảm ở nhóm quan trọng có thể có giá trị.

## 10. Tỷ lệ lỗi hiếm và sự kiện reliability

Các sự kiện như data loss, split-brain write hoặc failover thất bại có thể hiếm nhưng tác động rất lớn. Không quan sát thấy lỗi trong một số lần thử nhỏ không chứng minh xác suất lỗi bằng 0.

### 10.1. Quy tắc xấp xỉ khi không thấy sự kiện

Nếu có 0 sự kiện trong (n) phép thử độc lập, một quy tắc gần đúng thường dùng là “rule of three”: cận trên 95% cho tỷ lệ sự kiện xấp xỉ (3/n), khi điều kiện xấp xỉ phù hợp.

Ví dụ, không thấy failover data loss trong 100 lần thử độc lập không chứng minh xác suất bằng 0; cận trên gần đúng vẫn khoảng 3%. Nếu chỉ có 10 lần thử, cận trên còn lớn hơn đáng kể.

Quy tắc này đòi hỏi các phép thử độc lập và có cùng xác suất nền. Nếu các lần chạy cùng một cluster, cùng một lỗi cấu hình hoặc cùng một điều kiện, giả định độc lập có thể không đúng.

### 10.2. Exposure và rate

Với sự kiện đếm được, có thể báo số sự kiện trên một đơn vị exposure: lỗi trên một triệu request, failover thất bại trên số lần failover, hoặc timeout trên giờ chạy. Phải nêu mẫu số và khoảng thời gian. Rate giảm có thể do exposure tăng ở nhóm dễ hơn, vì vậy cần phân tầng theo workload/risk class.

### 10.3. Zero observed không phải zero risk

Khi không thấy data loss, báo số run, số transaction marker, workload profile và giới hạn kịch bản. Không khẳng định “không thể mất dữ liệu”. Test chỉ hỗ trợ kết luận trong phạm vi failure mode và exposure đã quan sát.

## 11. Nhiều metric, nhiều lần nhìn dữ liệu và multiple comparisons

Nếu nhóm kiểm tra hàng chục metric, nhiều region, nhiều endpoint và nhiều cửa sổ rồi chỉ báo kết quả tốt nhất, xác suất tìm thấy một khác biệt có vẻ đáng kể do ngẫu nhiên sẽ tăng.

Ví dụ, nếu thực hiện nhiều phép kiểm định độc lập ở mức alpha 0,05, xác suất ít nhất một phép cho kết quả dương tính giả tăng theo số phép thử. Metric trong hệ thống thường tương quan nên công thức độc lập không áp dụng trực tiếp, nhưng rủi ro chọn lọc kết quả vẫn tồn tại.

Biện pháp:

- Xác định metric chính trước khi chạy.
- Ghi rõ metric phụ và phân tích exploratory.
- Dùng điều chỉnh multiple testing khi cần, như Holm hoặc Benjamini-Hochberg tùy mục tiêu.
- Báo toàn bộ nhóm metric quan trọng, không chỉ kết quả thuận lợi.
- Tránh chia nhỏ dữ liệu sau khi xem kết quả để tìm subgroup tốt.
- Nếu phát hiện một subgroup mới, xác nhận trên dữ liệu độc lập hoặc thử nghiệm mới.

### 11.1. Peeking và dừng thử nghiệm sớm

Nếu liên tục xem p-value rồi dừng ngay khi nó xuống dưới 0,05, tỷ lệ false positive có thể cao hơn mức đã định cho kiểm định cố định. Có thể dùng sequential testing hoặc alpha-spending design nếu cần theo dõi liên tục, nhưng phải chọn phương pháp trước và tuân thủ quy tắc dừng.

Không áp dụng quy tắc “chạy đến khi pass” mà không điều chỉnh. Định nghĩa cỡ mẫu/thời lượng tối thiểu, điều kiện dừng an toàn và phương pháp sequential nếu có.

### 11.2. Phân tích exploratory và confirmatory

Exploratory analysis giúp tìm giả thuyết và nhóm bị ảnh hưởng. Confirmatory analysis kiểm tra giả thuyết đã định trước trên dữ liệu/thiết kế phù hợp. Cả hai đều hữu ích, nhưng không nên trình bày phát hiện exploratory như bằng chứng xác nhận nếu chưa được kiểm tra độc lập.

## 12. Xu hướng thời gian, seasonality và confounder

Metric reliability thường có xu hướng theo giờ, ngày, tuần hoặc chu kỳ batch. Một thay đổi được triển khai đúng lúc traffic giảm có thể trông tốt hơn dù code không cải thiện.

Các yếu tố gây nhiễu:

- Traffic volume và request mix.
- Autoscaling và số instance.
- Cache warm-up và connection pool state.
- Database maintenance, checkpoint và backup.
- Deployment khác hoặc feature flag khác.
- Region/network path và dependency version.
- Thay đổi sampling hoặc telemetry pipeline.
- Thời điểm chạy batch/cron hoặc tải từ tenant lớn.

### 12.1. Randomization và blocking

Randomization phân bổ treatment/control để giảm bias có hệ thống. Blocking ghép các đơn vị tương đồng theo region, instance type hoặc workload class trước khi so sánh. Nếu không thể randomize request vì interference, có thể randomize theo cluster/tenant/region hoặc dùng thiết kế switchback theo time block với thứ tự được ngẫu nhiên hóa.

### 12.2. Switchback experiment

Trong hệ thống có shared resource, một cluster có thể chạy control ở một time block rồi treatment ở block kế tiếp. Switchback có thể hữu ích khi không thể chạy hai nhóm đồng thời, nhưng chịu ảnh hưởng của carryover: cache, queue, connection pool và trạng thái dữ liệu từ block trước có thể kéo dài sang block sau.

Cần xác định washout/reset period, randomize thứ tự block và kiểm tra trạng thái ban đầu tương đương. Nếu carryover không thể loại bỏ, phân tích cần mô hình hóa hoặc chọn thiết kế khác.

### 12.3. Difference-in-differences

Khi có nhóm treatment và control trước/sau thay đổi, difference-in-differences có thể so sánh thay đổi tương đối giữa hai nhóm. Phương pháp này dựa trên giả định xu hướng song song nếu không có treatment. Cần kiểm tra xu hướng trước can thiệp và các thay đổi đồng thời; không dùng chỉ vì có dữ liệu trước/sau ở hai nhóm.

## 13. So sánh SLI/SLO trong kiểm thử độ tin cậy

Một SLI nên có định nghĩa rõ, mẫu số, cửa sổ, phạm vi và điều kiện thành công. Khi so sánh hai phiên bản, giữ định nghĩa SLI không đổi.

Ví dụ:

| SLI | Cách đo | Lưu ý khi suy luận |
|---|---|---|
| Request success | Good eligible requests / eligible requests | Phân loại timeout, retry và invalid request nhất quán |
| Error rate | Failed eligible requests / eligible requests | Báo absolute difference và số lỗi thực tế |
| p95/p99 latency | Quantile của latency theo request | Cần đủ tail sample và phương pháp hợp nhất đúng |
| RTO | User recovery time từ first impact | Một run failover là đơn vị độc lập hơn hàng nghìn request trong run đó |
| RPO/data loss | Recovery point và marker bị thiếu | Sự kiện hiếm; báo exposure và unresolved |
| Queue age | Tuổi message cũ nhất hoặc percentile | Queue có autocorrelation và phụ thuộc arrival rate |
| Connection errors | Lỗi acquire/connect trên tổng attempt | Tách connection failure và logical operation outcome |

### 13.1. Error budget và practical significance

Nếu SLO availability là 99,9%, error budget tương ứng 0,1% theo đơn vị SLO đã định. Một thay đổi giảm error rate từ 0,12% xuống 0,10% có thể giúp trở về trong mục tiêu. Nhưng nếu baseline vốn 0,02%, giảm xuống 0,01% có thể không tạo khác biệt vận hành tương tự.

Đánh giá effect size trong bối cảnh error budget, traffic volume và mức độ nghiêm trọng của lỗi. Một lỗi data loss hiếm có thể cần guardrail tuyệt đối thay vì trung bình hóa vào error rate tổng.

### 13.2. RTO/RPO là phân phối, không chỉ một lần đo

RTO qua nhiều run có thể biến động. Báo median, percentile hoặc range cùng số run, và phân tích các điều kiện như replica lag, workload và fault type. Với RPO, báo cả recovery point theo thời gian lẫn số transaction marker bị mất/không rõ.

Không lấy trung bình RTO để che một số lần failover cực chậm. Tail của recovery time có thể là yếu tố quyết định khả năng đáp ứng cam kết.

## 14. Phương pháp phân tích phù hợp theo loại metric

Không có một kiểm định duy nhất cho mọi metric reliability.

| Loại dữ liệu | Ví dụ | Phương pháp/điểm cần cân nhắc |
|---|---|---|
| Mean gần đối xứng | CPU time, một số latency transform | CI/kiểm định trung bình; kiểm tra phân phối và independence |
| Latency lệch phải | p95/p99 request | Quantile CI, bootstrap phù hợp, block theo run/time |
| Tỷ lệ lỗi | Timeout/request | Wilson/exact interval, risk difference/ratio |
| Count/rate hiếm | Failover failure trên số lần chạy | Exposure, Poisson/binomial model khi giả định phù hợp |
| Paired run | Cùng workload trace trên hai build | Phân tích chênh lệch trong cặp |
| Clustered data | Request trong cùng cluster/region | Cluster-robust method hoặc phân tích ở cấp cluster |
| Time series | Metric theo phút trong soak test | Autocorrelation, block methods, trend/seasonality |
| Hard invariant | ACK transaction bị mất, duplicate | Assertion trực tiếp; không bù trừ bằng metric khác |

### 14.1. Bootstrap

Bootstrap tạo nhiều mẫu giả bằng cách lấy mẫu lại dữ liệu quan sát và tính lại statistic. Nó hữu ích khi phân phối statistic phức tạp, nhưng không sửa được bias và cần lấy mẫu lại đúng đơn vị độc lập. Với dữ liệu clustered, resample cluster; với time series, cân nhắc block bootstrap.

### 14.2. Non-parametric methods

Khi giả định phân phối của kiểm định tham số không phù hợp, các phương pháp phi tham số có thể hữu ích. Tuy nhiên, chúng cũng có giả định về cách lấy mẫu và independence. “Non-parametric” không có nghĩa là không cần kiểm tra thiết kế.

### 14.3. Bayesian analysis

Bayesian inference có thể mô tả phân phối hậu nghiệm của effect size và xác suất hiệu ứng vượt practical threshold, dựa trên likelihood và prior đã chọn. Cần công khai prior, sensitivity analysis và cách mô hình hóa cluster/time. Không nên dùng xác suất hậu nghiệm mà không nêu giả định.

## 15. Ví dụ thực hành: đánh giá cải thiện p99 sau reconnect control

Một thay đổi thêm concurrency limit và jitter cho reconnect sau database restart. Nhóm muốn biết liệu p99 request latency trong recovery window có giảm đủ lớn mà không làm tăng RTO hoặc lỗi nghiệp vụ.

### 15.1. Thiết kế

- Chạy control và treatment trên các environment/run độc lập có cùng topology.
- Dùng cùng workload trace và dataset snapshot.
- Randomize thứ tự chạy trong từng block.
- Reset cache/pool và xác minh baseline trước mỗi run.
- Dùng run là đơn vị phân tích chính; request là dữ liệu bên trong run.
- Chọn p99 latency là metric chính; RTO, error rate, connection peak và data correctness là guardrail.
- Đặt practical threshold trước khi chạy, ví dụ p99 giảm ít nhất 8%.

### 15.2. Thu thập dữ liệu

Mỗi run ghi:

- Build/config version, run ID và seed.
- Database restart time và first user impact.
- Connection creation rate, pool pending/active và database sessions.
- Request latency histogram và outcome.
- First successful user journey, stable recovery và queue drain.
- Transaction marker reconciliation.

### 15.3. Phân tích

Tính chênh lệch p99 theo cặp run hoặc theo thiết kế đã chọn. Tạo CI phù hợp với cấu trúc run. Báo cả absolute ms và relative %. Kiểm tra RTO và error/data guardrail riêng.

Giả sử treatment giảm p99 12% với CI 95% từ 4% đến 19%. Ước lượng trung tâm vượt practical threshold 8%, nhưng CI còn chứa hiệu ứng nhỏ hơn 8%. Kết luận phù hợp là có bằng chứng về cải thiện p99, nhưng chưa đủ chắc rằng mức cải thiện tối thiểu thực tế 8% được bảo đảm. Có thể cần thêm run hoặc đánh giá trade-off trước khi triển khai rộng.

Nếu p99 cải thiện nhưng RTO xấu đi vượt ngưỡng hoặc có transaction marker bị thiếu, guardrail thất bại và thay đổi không đạt tiêu chí tổng thể.

## 16. Ví dụ thực hành: tỷ lệ lỗi hiếm sau failover

Nhóm so sánh hai cấu hình failover để kiểm tra tỷ lệ operation thất bại cuối cùng. Mỗi lần failover tạo nhiều operation, nhưng các operation cùng chia sẻ một lần chuyển đổi và cùng điều kiện cluster.

Thiết kế cần:

1. Xác định một lần failover là đơn vị run độc lập.
2. Lặp nhiều run trong các block có cùng workload và replica lag.
3. Randomize cấu hình trong từng block nếu có thể.
4. Lưu operation manifest và ACK marker.
5. Tính failure rate trong mỗi run và phân tích giữa các run.
6. Báo số run, tổng operation, số failure và CI phù hợp.

Nếu treatment không có lỗi trong 20 run, không được kết luận tỷ lệ lỗi bằng 0. Cần báo cận trên bất định và giới hạn exposure. Nếu chỉ một run treatment có 100.000 operation, các operation đó không thay thế được nhiều run độc lập để đánh giá biến động giữa failover.

## 17. Quy trình ra quyết định từ dữ liệu

1. **Nêu câu hỏi:** thay đổi nào cần đánh giá và quyết định nào sẽ dựa trên kết quả?
2. **Chọn metric chính/guardrail:** giữ định nghĩa SLI, mẫu số và cửa sổ nhất quán.
3. **Đặt practical threshold:** xác định mức thay đổi có giá trị với SLO, error budget, RTO/RPO hoặc người dùng.
4. **Chọn đơn vị phân tích:** request, operation, run, instance, cluster hoặc time block.
5. **Thiết kế control/treatment:** randomization, pairing, blocking hoặc before/after với giới hạn rõ.
6. **Ước lượng cỡ mẫu:** dựa trên variance, MDE, power, alpha và cấu trúc tương quan.
7. **Chốt kế hoạch phân tích:** effect size, CI, phương pháp kiểm định, multiple comparisons và stopping rule.
8. **Đo baseline:** traffic mix, topology, version, cache, pool, replica và telemetry.
9. **Chạy thử nghiệm:** ghi run ID, seed, fault timeline và toàn bộ kết quả liên quan.
10. **Kiểm tra dữ liệu:** missing sample, outlier, metric definition, autocorrelation và confounder.
11. **Phân tích:** báo effect size, CI, p-value nếu phù hợp, practical significance và guardrail.
12. **Quyết định:** triển khai, chạy thêm, rollback hoặc kết luận chưa đủ bằng chứng theo policy.
13. **Lưu evidence:** data snapshot, query/version, analysis code, assumptions và decision record.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Câu hỏi và quyết định cần hỗ trợ] --> B[Metric chính, guardrail và practical threshold]
    B --> C[Đơn vị phân tích và thiết kế control/treatment]
    C --> D[Cỡ mẫu, power và kế hoạch phân tích]
    D --> E[Baseline và kiểm tra chất lượng dữ liệu]
    E --> F[Chạy workload/fault experiment]
    F --> G[Ước lượng effect size và confidence interval]
    G --> H[Kiểm tra significance, guardrail và confounder]
    H --> I{Bằng chứng và giá trị thực tế đủ?}
    I -->|Có| J[Quyết định theo rollout policy]
    I -->|Chưa| K[Thêm dữ liệu hoặc cải thiện thiết kế]
    J --> L[Lưu evidence và theo dõi sau triển khai]
    K --> D
```

## 18. Những sai lầm thường gặp

- **Chỉ nhìn một snapshot:** bỏ qua biến động theo giờ, workload và topology.
- **Chỉ báo p-value:** không cho biết effect size hoặc giá trị vận hành.
- **Coi không significant là tương đương:** có thể do cỡ mẫu nhỏ và CI rộng.
- **Coi significant là đáng triển khai:** hiệu ứng có thể rất nhỏ.
- **Dùng request làm mẫu độc lập cho failover:** tạo pseudoreplication khi nhiều request cùng một run.
- **Chỉ báo relative percent:** che giấu mức thay đổi tuyệt đối và mẫu số.
- **Bỏ timeout khỏi denominator:** làm request success trông tốt giả tạo.
- **Trung bình percentile của node:** không tương đương percentile toàn cụm.
- **Peeking rồi dừng khi pass:** tăng false positive nếu không dùng sequential design.
- **Thử nhiều metric rồi chỉ chọn kết quả đẹp:** multiple comparisons và selective reporting.
- **Tăng sample count mà không xử lý bias:** nhiều dữ liệu sai lệch vẫn cho kết luận sai.
- **Bỏ qua autocorrelation:** CI quá hẹp và confidence bị phóng đại.
- **Không lưu seed/run manifest:** không thể tái tạo kết quả.
- **Để guardrail bị bù trừ:** latency tốt hơn không bù được data loss hoặc correctness failure.
- **Tuyên bố zero risk sau zero event:** exposure nhỏ không chứng minh rủi ro bằng không.
- **Thay đổi metric definition giữa hai nhóm:** so sánh không còn cùng một đại lượng.

## 19. Bằng chứng và báo cáo kết quả

Một báo cáo có thể xem xét lại cần lưu:

- Câu hỏi, giả thuyết \(H_0/H_1\), metric chính và guardrail.
- Practical threshold và lý do lựa chọn.
- Đơn vị phân tích, thiết kế control/treatment và randomization/blocking.
- Cỡ mẫu, số run độc lập, exposure và thời lượng.
- Build/config/topology, workload profile, seed và fault timeline.
- Định nghĩa SLI, mẫu số, cửa sổ, sampling và metric query version.
- Effect size tuyệt đối/tương đối và confidence interval.
- P-value/phương pháp kiểm định nếu được dùng, cùng giả định.
- Phương pháp xử lý percentile, rare event, cluster và autocorrelation.
- Multiple comparison/stopping rule và mọi phân tích exploratory.
- Guardrail: correctness, data loss, duplicate, RTO/RPO, capacity và recovery.
- Missing data, outlier, confounder và giới hạn đo.
- Quyết định, điều kiện rollout/rollback và kế hoạch theo dõi.

Phân biệt rõ `observed`, `estimated` và `inferred`. Không trình bày một CI như bảo đảm cho mọi môi trường; không dùng p-value làm xác suất bản sửa đúng; không suy luận từ một cluster hoặc một incident ra mọi topology.

## 20. Tiêu chí hoàn tất

Một kết luận về cải thiện reliability đạt chất lượng khi:

- Câu hỏi và metric được xác định trước khi xem kết quả.
- Metric chính và guardrail có định nghĩa nhất quán.
- Đơn vị phân tích phản ánh cấu trúc độc lập thực tế.
- Thiết kế giảm bias và kiểm soát các confounder quan trọng.
- Cỡ mẫu/exposure đủ để đánh giá MDE đã chọn hoặc giới hạn bất định được báo rõ.
- Effect size được báo bằng đơn vị vận hành và CI phù hợp.
- Ý nghĩa thống kê được diễn giải đúng; không đánh đồng p-value với xác suất giả thuyết.
- Ý nghĩa thực tiễn được so với practical threshold, SLO và error budget.
- Multiple comparisons, peeking và autocorrelation được xử lý hoặc công khai.
- Hard invariant và guardrail không bị bù trừ bởi metric khác.
- Kết quả có thể tái tạo từ manifest, seed, query và dữ liệu đã lưu.
- Quyết định rollout/rollback nêu rõ bằng chứng và giới hạn.

Không kết luận một thay đổi đã cải thiện reliability chỉ vì một metric tốt lên trong một cửa sổ. Hãy xác định hiệu ứng có thể phân biệt với noise đến mức nào, độ lớn có đáng giá không, guardrail có giữ được không và dữ liệu có đại diện cho failure mode cần bảo vệ không. Nếu bằng chứng còn bất định, kết luận trung thực là chưa đủ dữ liệu hoặc thiết kế chưa đủ mạnh.

Phân biệt cải thiện có ý nghĩa với biến động ngẫu nhiên giúp nhóm tránh triển khai dựa trên dao động ngắn hạn và tránh bỏ qua thay đổi có ích. Khi xác định practical threshold, chọn đúng đơn vị phân tích, kiểm soát confounder, báo effect size cùng confidence interval và giữ guardrail về correctness/RTO/RPO, kết luận reliability sẽ có cơ sở thống kê lẫn giá trị vận hành.
