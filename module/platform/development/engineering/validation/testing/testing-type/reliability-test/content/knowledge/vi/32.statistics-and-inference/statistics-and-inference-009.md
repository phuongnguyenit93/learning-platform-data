# So sánh nhiều lần chạy với baseline trong điều kiện tương đương

## Mục tiêu

Một lần reliability test đạt kết quả tốt chưa chứng minh thay đổi phần mềm đã cải thiện độ tin cậy. Kết quả có thể bị ảnh hưởng bởi workload khác nhau, dataset nhỏ hơn, cache đã nóng, dependency khỏe hơn, topology thay đổi hoặc thời điểm chạy ít contention. Ngược lại, một lần chạy xấu có thể do nhiễu ngẫu nhiên chứ không phải regression thực sự. Vì vậy, cần lặp lại thí nghiệm và so sánh với baseline trong điều kiện tương đương để phân biệt thay đổi có ý nghĩa với biến động tự nhiên giữa các lần chạy.

Baseline là mốc tham chiếu được tạo từ một cấu hình và điều kiện đã xác định. Một run là một lần thực hiện workload/scenario theo protocol. Nhiều run giúp ước lượng độ biến động, phát hiện outlier, đánh giá độ ổn định và định lượng mức thay đổi. So sánh chỉ hợp lệ khi nhóm kiểm soát các yếu tố có thể ảnh hưởng kết quả, dùng cùng định nghĩa SLI, cùng cách lấy mẫu và ghi rõ những khác biệt còn lại.

Bài học này thuộc chương **Thống kê và suy luận** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách xây dựng baseline, thiết kế repeated runs, ghép cặp run khi phù hợp, kiểm soát biến gây nhiễu, chọn thống kê mô tả và phương pháp ước lượng bất định, phân biệt ý nghĩa thống kê với ý nghĩa vận hành, xử lý outlier và đưa ra kết luận có giới hạn. Mục tiêu là chứng minh một thay đổi reliability có cải thiện ổn định hay không bằng dữ liệu có thể tái lập và truy nguyên.

## 1. Vì sao cần nhiều lần chạy?

Kết quả performance và reliability thường biến động giữa các lần chạy. Các nguyên nhân gồm:
- Scheduler phân bổ CPU khác nhau.
- Garbage collection xảy ra ở thời điểm khác.
- Cache và connection pool có trạng thái khởi đầu khác nhau.
- Database có checkpoint, vacuum, compaction hoặc background job.
- Network latency và packet loss biến động.
- Dependency có traffic từ workload khác.
- Key distribution tạo hot partition khác nhau.
- Autoscaler thay đổi số replica.
- Một fault injection bắt đầu lệch thời điểm so với workload.
- Nhiễu đo lường và sampling.

Nếu chỉ chạy một lần trước và một lần sau thay đổi, nhóm không biết chênh lệch là do bản sửa, do môi trường hay do biến động tự nhiên. Nhiều run cho phép quan sát phân bố kết quả và ước lượng độ không chắc chắn.

### Ví dụ

Sau khi tối ưu retry policy, p99 latency đo được:
- Baseline run 1: 1,8 giây.
- Candidate run 1: 1,5 giây.

Chênh lệch 0,3 giây có thể là cải thiện, nhưng cũng có thể do candidate chạy khi database ít tải hơn. Nếu các lần baseline vốn dao động từ 1,4 đến 2,0 giây, một cặp số đơn lẻ không đủ chứng minh thay đổi.

Cần chạy nhiều lần theo cùng protocol, kiểm soát điều kiện và so sánh phân bố hoặc chênh lệch từng cặp.

## 2. Baseline là gì và khi nào được coi là hợp lệ?

Baseline là tập kết quả tham chiếu gắn với một cấu hình cụ thể, không chỉ là một con số được ghi trong báo cáo. Baseline nên có:
- Build hoặc image digest.
- Source revision.
- Config version và effective config.
- Schema/message version nếu có.
- Topology, region, zone và replica count.
- Dataset size và phân bố dữ liệu.
- Workload profile, concurrency và request mix.
- Dependency version/health.
- Warm-up và steady-state duration.
- Fault scenario và thời điểm kích hoạt.
- Metric query/version và sampling policy.
- Thời gian chạy và điều kiện môi trường.

Baseline hợp lệ khi đại diện cho trạng thái tham chiếu mà nhóm muốn so sánh và có đủ thông tin để tái lập. Nếu baseline được tạo từ một cấu hình đã lỗi thời hoặc môi trường không còn tương đương, cần tạo baseline mới hoặc ghi rõ giới hạn so sánh.

### Baseline không phải mục tiêu

Baseline cho biết trạng thái trước thay đổi. SLO, RTO, RPO và invariant cho biết mức chấp nhận. Một hệ thống có thể cải thiện so với baseline nhưng vẫn không đạt mục tiêu; cũng có thể giảm throughput nhưng cải thiện correctness hoặc recovery.

Báo cáo nên có cả:
- Baseline actual.
- Candidate actual.
- Delta giữa hai bên.
- Target/acceptance threshold.
- Verdict theo mục tiêu.
- Confidence/uncertainty và giới hạn.

## 3. Xác định câu hỏi so sánh trước khi chạy

Trước khi thiết kế repeated runs, viết rõ giả thuyết và chỉ số quyết định.

Ví dụ:
- Thay đổi circuit breaker có giảm tỷ lệ request lỗi khi dependency chậm không?
- Tối ưu connection pool có giảm p99 latency mà không làm tăng database contention không?
- Thay đổi consumer concurrency có giảm backlog drain time mà không tăng duplicate effect không?
- Bản sửa memory leak có làm heap sau GC ổn định qua soak window không?
- Thay đổi failover procedure có giảm business RTO mà vẫn giữ RPO không?

Một câu hỏi tốt xác định:
- Treatment: thay đổi đang được đánh giá.
- Control/baseline: trạng thái tham chiếu.
- Primary metric: metric chính dùng để kết luận.
- Guardrail metrics: metric không được xấu đi vượt ngưỡng.
- Workload/scenario: điều kiện thử.
- Unit of analysis: run, journey, transaction, host hay time window.
- Acceptance threshold: mức cải thiện hoặc giới hạn cần đạt.

Không chọn primary metric sau khi xem kết quả vì điều đó dễ dẫn tới chọn metric thuận lợi và bỏ qua regression khác.

## 4. Điều kiện tương đương cần kiểm soát

Hai run chỉ có thể so sánh trực tiếp khi các yếu tố ảnh hưởng chính được giữ tương đương hoặc được đo và điều chỉnh rõ ràng.

### Workload

- Offered load và concurrency.
- Request mix/operation mix.
- Payload size và data shape.
- Key/tenant distribution và hot-key ratio.
- Burst, ramp-up, hold và recovery profile.
- Retry/cancellation behavior.
- Thời lượng steady-state và fault window.

### Dữ liệu

- Dataset size.
- Index và partition layout.
- Data skew và cardinality.
- Cache state.
- Transaction history.
- Queue backlog ban đầu.
- Snapshot/backup point nếu đo recovery.

### Môi trường

- CPU/memory/storage class.
- Node count, replica count và placement.
- Runtime/JVM/container limits.
- Kernel, network policy và storage configuration.
- Database/broker/dependency version.
- Background workload và noisy neighbor.
- Region, zone và network path.

### Phương pháp đo

- Cùng metric definition và query version.
- Cùng histogram bucket hoặc raw event source.
- Cùng scrape interval và sampling policy.
- Cùng warm-up rule.
- Cùng clock source và timestamp semantics.
- Cùng cách loại test traffic hoặc invalid sample.

Nếu không thể giữ một yếu tố cố định, phải ghi nhận nó và quyết định liệu có thể stratify, pair hoặc điều chỉnh trong phân tích hay không.

## 5. Phân biệt biến kiểm soát, biến độc lập và biến gây nhiễu

- **Biến độc lập:** thay đổi mà thí nghiệm muốn đánh giá, ví dụ retry policy v1 so với v2.
- **Biến phụ thuộc:** kết quả được đo, ví dụ success ratio, p99 latency hoặc drain time.
- **Biến kiểm soát:** yếu tố được giữ cố định, ví dụ dataset và concurrency.
- **Biến gây nhiễu (confounder):** yếu tố thay đổi cùng lúc với treatment và có thể giải thích chênh lệch kết quả.

Ví dụ, nếu candidate chạy trên database instance lớn hơn baseline, không thể gán toàn bộ throughput tăng cho bản sửa code. Nếu candidate chạy sau khi cache đã nóng còn baseline chạy cold, latency có thể được cải thiện giả.

### Ghi nhận confounder

Mỗi run nên ghi:
- Yếu tố nào đã giữ cố định.
- Yếu tố nào thay đổi.
- Giá trị đo được của yếu tố thay đổi.
- Hướng tác động có thể có.
- Cách xử lý trong phân tích.
- Kết luận có còn hợp lệ nếu yếu tố đó khác nhau không.

Không che giấu khác biệt môi trường bằng cách gọi hai run là equivalent. Nếu điều kiện lệch đáng kể, phân loại là non-comparable hoặc cần chạy lại.

## 6. Chọn thiết kế repeated runs

Có nhiều cách tổ chức các lần chạy.

### Independent runs

Mỗi run được khởi tạo độc lập từ cùng cấu hình và trạng thái đầu. Phù hợp khi có thể reset môi trường, restore dataset hoặc tạo workload mới.

Ưu điểm:
- Giảm carry-over từ run trước.
- Dễ diễn giải mỗi run như một lần lặp độc lập hơn.
- Phù hợp so sánh hai cấu hình trên môi trường có thể tái tạo.

Rủi ro:
- Khởi tạo môi trường có thể tạo biến động.
- Reset không hoàn toàn có thể để lại cache, queue hoặc background state.
- Hai run vẫn có thể không độc lập nếu dùng chung dependency.

### Paired runs

Mỗi cặp baseline/candidate được chạy trong điều kiện tương ứng càng giống nhau càng tốt, ví dụ cùng dataset snapshot, workload seed, thời điểm hoặc nhóm host tương đương.

Thay vì chỉ so sánh hai trung bình riêng, tính chênh lệch trong từng cặp:

\[
d_i = Candidate_i - Baseline_i
\]

Sau đó phân tích phân bố của \(d_i\). Pairing có thể loại bớt biến động chung giữa các cặp, nhưng chỉ hữu ích nếu việc ghép cặp có cơ sở và không tạo carry-over.

### Crossover design

Một host hoặc environment chạy cả hai treatment theo thứ tự được hoán đổi giữa các block. Ví dụ một block chạy baseline trước rồi candidate; block tiếp theo chạy candidate trước rồi baseline. Thiết kế này giúp tách treatment khỏi khác biệt host/time, nhưng cần reset state và kiểm soát carry-over.

### Chọn thiết kế

| Thiết kế | Phù hợp khi | Điều cần chú ý |
|---|---|---|
| Independent | Có thể reset hoàn toàn | Shared dependency và môi trường vẫn gây tương quan |
| Paired | Có cặp điều kiện tương ứng | Ghép cặp phải hợp lý; tránh carry-over |
| Crossover | Có thể đổi treatment trên cùng đơn vị | Randomize order và reset giữa giai đoạn |
| Blocked | Có nhóm môi trường/thời điểm khác nhau | So sánh trong từng block trước khi tổng hợp |

Không gọi các request trong một run là hàng trăm lần lặp độc lập nếu tất cả cùng chịu một trạng thái host, cache và dependency. Unit of analysis phải phản ánh đơn vị thực sự độc lập.

## 7. Randomization và thứ tự chạy

Nếu luôn chạy baseline trước rồi candidate sau, treatment bị trộn với thời gian. Candidate có thể hưởng lợi vì cache nóng hoặc chịu thiệt vì dependency đang tăng tải.

Có thể:
- Randomize thứ tự baseline/candidate trong mỗi block.
- Chạy xen kẽ nếu reset và isolation cho phép.
- Dùng seed cố định cho workload khi muốn paired comparison.
- Dùng seed khác nhau giữa các block để kiểm tra độ nhạy.
- Ghi thứ tự và thời gian của mọi run.

Randomization giúp cân bằng yếu tố không quan sát được theo kỳ vọng; nó không thay thế việc kiểm soát các biến đã biết. Với hệ thống dùng chung production dependency, không randomize fault nếu điều đó gây rủi ro cho người dùng; thử trong môi trường cô lập và theo change window được phép.

## 8. Warm-up, steady state và reset giữa các lần chạy

Warm-up có thể làm thay đổi kết quả do JIT compilation, cache population, connection establishment, autoscaling và lazy initialization.

Một protocol nên quy định:
1. Reset hoặc restore trạng thái đầu.
2. Khởi động service và dependency.
3. Chạy warm-up theo workload xác định.
4. Chờ hệ thống ổn định theo điều kiện đã định.
5. Bắt đầu measurement window.
6. Chạy workload/fault theo profile.
7. Thu thập metric và transaction evidence.
8. Kết thúc, lưu artifact và cleanup.
9. Xác minh trạng thái đầu cho run tiếp theo.

Không bỏ qua warm-up cho candidate nếu baseline đã có warm-up. Không đo warm-up như steady-state nếu mục tiêu là so sánh throughput ổn định. Ngược lại, nếu startup latency là mục tiêu, phải đo warm-up/startup riêng.

### Carry-over effects

Run trước có thể ảnh hưởng run sau qua:
- Cache.
- Connection pool.
- Queue backlog.
- Database compaction/checkpoint.
- JVM heap hoặc class loading.
- Rate limiter state.
- Circuit breaker state.
- Autoscaler history.
- Replica lag.

Nếu không thể reset hoàn toàn, dùng block design, ghi carry-over state và tránh coi các run liên tiếp là độc lập.

## 9. Chọn số lần chạy và mức độ bất định

Không có số lần chạy cố định phù hợp cho mọi thí nghiệm. Số run phụ thuộc vào:
- Mức biến động tự nhiên.
- Mức cải thiện tối thiểu có ý nghĩa vận hành.
- Độ lớn của hiệu ứng dự kiến.
- Mức tin cậy mong muốn.
- Chi phí và thời gian một run.
- Rủi ro của fault scenario.
- Unit of analysis và mức tương quan.

### Pilot run

Có thể chạy pilot để ước lượng variance và kiểm tra protocol. Pilot giúp phát hiện workload không ổn định, metric sai hoặc reset không sạch. Nếu dùng pilot để ước lượng sample size, ghi rõ nó là giai đoạn thiết kế; không chọn số run chỉ vì kết quả pilot thuận lợi.

### Sample size và power

Với phép so sánh trung bình đơn giản, sample size có thể được thiết kế dựa trên variance, minimum detectable effect, significance level và power. Nhưng reliability metric thường lệch, có heavy tail, autocorrelation hoặc chỉ có ít run độc lập. Khi đó cần phương pháp phù hợp với phân bố và cấu trúc dữ liệu, chẳng hạn paired analysis, bootstrap theo run/block hoặc mô hình phân cấp.

Không tăng số lượng request trong cùng một run rồi xem chúng như tăng số independent runs. Điều đó tạo pseudoreplication và confidence interval quá hẹp.

### Sequential evaluation

Có thể dùng thiết kế sequential nếu quy tắc dừng đã được xác định trước. Không liên tục xem p-value rồi dừng ngay khi kết quả vừa có ý nghĩa mà không điều chỉnh phương pháp; điều đó làm tăng false positive. Nếu chạy tới khi đủ evidence, dùng sequential method hoặc kế hoạch sample size rõ.

## 10. Chọn thống kê mô tả phù hợp

Một con số trung bình không mô tả đầy đủ hiệu năng hoặc reliability.

### Latency

Báo:
- Median/p50.
- p90/p95/p99 hoặc percentile theo SLO.
- Phân bố histogram.
- Tail behavior và số timeout.
- Latency theo route/operation/region khi cần.

Percentile được tính từ dữ liệu đủ chất lượng. Không lấy trung bình các p99 theo run để gọi đó là p99 tổng hợp; cách tổng hợp đúng thường cần histogram/count hoặc raw observations được gộp theo phương pháp phù hợp.

### Throughput và goodput

Báo:
- Offered load.
- Admitted rate.
- Attempt throughput.
- Verified completion/goodput.
- Rejection, retry và duplicate rate.

Một candidate có attempt throughput cao nhưng goodput thấp có thể là regression.

### Resource và soak test

Báo:
- CPU/memory theo thời gian.
- Heap sau GC hoặc retained heap.
- Connection/worker count.
- Queue depth và oldest age.
- Resource slope theo thời gian.
- Số lần restart/OOM.
- Phân bố giữa các host/instance.

Với memory leak, trend theo nhiều chu kỳ và retained object evidence quan trọng hơn một điểm RSS đơn lẻ.

### Recovery

Báo:
- RTO thực tế từng run.
- RPO theo transaction manifest.
- Time to first valid request.
- Business recovery time.
- Replication catch-up.
- Reconciliation completion.
- Backlog drain time.
- Missing/duplicate/unresolved transaction.

Không gộp RTO và RPO thành một điểm reliability duy nhất.

## 11. So sánh phân bố, không chỉ so sánh trung bình

Hai cấu hình có cùng median nhưng tail khác nhau. Ví dụ candidate có p50 tốt hơn nhưng p99 tệ hơn do contention hoặc retry.

Cần so sánh:
- Median và percentile chính.
- Spread/dispersion như IQR hoặc standard deviation khi phù hợp.
- Tail và outlier.
- Số lỗi và timeout.
- Tỷ lệ invariant violation.
- Phân bố giữa run và trong mỗi run.

### Chọn summary theo câu hỏi

- Mean hữu ích khi tổng lượng công việc hoặc expected cost là quan trọng và phân bố không quá lệch.
- Median bền vững hơn với outlier nhưng có thể bỏ qua tail.
- Percentile phù hợp với latency objective.
- Rate/proportion phù hợp với success, error và duplicate.
- Slope phù hợp với leak hoặc degradation theo thời gian.
- Max/worst observed hữu ích cho hard limit nhưng nhạy với nhiễu và sample size.

Luôn báo số run và đơn vị quan sát đi kèm summary. Không so sánh percentile nếu baseline và candidate có cách sampling khác nhau.

## 12. Paired comparison và phân tích chênh lệch

Khi mỗi candidate run được ghép với một baseline run trong cùng block, tính delta cho từng cặp. Ví dụ latency thấp hơn là tốt, nên:

\[
d_i = Candidate_i - Baseline_i
\]

Giá trị âm thể hiện candidate nhanh hơn. Với metric mà cao hơn tốt như goodput, dấu diễn giải ngược lại.

### Ví dụ

| Block | Baseline p99 (ms) | Candidate p99 (ms) | Delta (ms) |
|---:|---:|---:|---:|
| 1 | 1.820 | 1.690 | -130 |
| 2 | 1.760 | 1.710 | -50 |
| 3 | 1.940 | 1.820 | -120 |
| 4 | 1.800 | 1.850 | +50 |
| 5 | 1.880 | 1.730 | -150 |

Delta âm trong bốn cặp và dương trong một cặp. Điều này gợi ý cải thiện nhưng chưa đủ kết luận nếu số block ít và variance lớn. Cần xem phân bố delta, khoảng bất định, guardrail và mức cải thiện tối thiểu cần đạt.

### Vì sao paired design có ích?

Nếu cả baseline và candidate cùng chịu một ngày dependency chậm, chênh lệch trong cặp có thể loại bớt tác động chung. Nhưng nếu candidate luôn chạy sau baseline trong cùng host mà không reset, pairing có thể bị bias bởi cache/warm-up. Pairing cần dựa trên block tương đương và thứ tự được kiểm soát.

## 13. Ước lượng khoảng bất định

Một kết quả điểm đơn lẻ không thể hiện độ chắc chắn. Khoảng tin cậy hoặc khoảng bất định giúp thể hiện các giá trị tương thích với dữ liệu và phương pháp đã chọn.

### Mean difference

Nếu các delta độc lập và điều kiện phân tích phù hợp, có thể dùng khoảng tin cậy cho mean paired difference. Với phân bố lệch hoặc sample nhỏ, cân nhắc bootstrap theo cặp/block hoặc phương pháp robust.

### Bootstrap

Bootstrap lấy mẫu lại các đơn vị quan sát với hoàn lại để ước lượng phân bố của statistic. Với paired design, phải resample các cặp nguyên vẹn; không tách baseline và candidate vì sẽ phá quan hệ ghép cặp.

Với dữ liệu có autocorrelation, không resample từng request độc lập. Có thể resample theo run, block hoặc time block phù hợp với cấu trúc phụ thuộc.

### Khoảng tin cậy không phải xác suất target đúng

Một confidence interval 95% không có nghĩa có 95% xác suất tham số cố định nằm trong khoảng theo cách diễn giải frequentist đơn giản. Cần nêu phương pháp, đơn vị resampling và giả định. Nếu dùng Bayesian interval, ghi rõ prior và model.

Nếu evidence ít, báo khoảng rộng và kết luận chưa đủ chắc chắn thay vì tạo cảm giác chính xác bằng nhiều chữ số thập phân.

## 14. Ý nghĩa thống kê và ý nghĩa vận hành

Một thay đổi có thể đạt statistical significance nhưng lợi ích quá nhỏ để đáng triển khai. Ngược lại, một cải thiện lớn về mặt vận hành có thể chưa đạt significance vì số run ít.

Trước khi chạy, xác định **minimum practically important difference** (mức chênh lệch tối thiểu có ý nghĩa vận hành).

Ví dụ:
- p99 latency giảm 5 ms nhưng SLO cho phép 2 giây; lợi ích có thể không đáng kể.
- RTO giảm từ 35 xuống 18 phút khi target là 20 phút; đây là cải thiện quan trọng vì thay đổi verdict.
- Duplicate rate giảm từ 0,01% xuống 0 nhưng vẫn còn evidence về một invariant violation; không thể chỉ dựa vào rate trung bình.
- Goodput tăng 10% nhưng error rate và data mismatch cũng tăng; candidate có thể không chấp nhận được.

### Guardrail metrics

Một thay đổi chỉ được xem là tốt nếu primary metric cải thiện và guardrail không vượt ngưỡng:
- Correctness/invariant.
- Durability/RPO.
- Error ratio.
- Tail latency.
- Resource saturation.
- Queue oldest age.
- Recovery time.
- Security/authorization behavior.

Không đổi correctness lấy throughput nếu contract không cho phép.

## 15. Phân tích outlier và run bất thường

Outlier có thể là:
- Nhiễu đo lường.
- Run bị ảnh hưởng bởi workload ngoài.
- Lỗi thực của candidate.
- Lỗi môi trường.
- Một failure mode hiếm nhưng quan trọng.

Không tự động xóa outlier chỉ vì nó làm kết quả xấu. Trước khi loại:
1. Xác định quy tắc loại đã định nghĩa trước hay chưa.
2. Kiểm tra log/trace và environment telemetry.
3. Xác định run có vi phạm protocol không.
4. Phân biệt external interference với failure mode thuộc hệ thống.
5. Ghi lý do và ảnh hưởng khi giữ/loại.
6. Báo cả kết quả có và không có run bị loại nếu quyết định còn tranh luận.

Nếu run thất bại vì candidate gây OOM, crash hoặc mất dữ liệu, đó không phải outlier để loại; đó là kết quả chính cần đưa vào đánh giá.

### Robust summary

Khi phân bố có tail nặng, dùng median, IQR, trimmed mean hoặc phương pháp robust phù hợp. Không dùng robust statistic để che một hard failure. Báo riêng số lần crash, data loss, invariant violation và worst observed outcome.

## 16. Kiểm soát drift và thay đổi môi trường

Một baseline lưu từ nhiều tuần trước có thể không còn tương đương do:
- Hardware hoặc instance family thay đổi.
- Database statistics và dataset growth.
- Dependency version được nâng cấp.
- Traffic mix thay đổi.
- Network path hoặc region topology đổi.
- Runtime/OS update.
- Feature flag hoặc config drift.
- Số tenant và hot key tăng.

### Baseline refresh

Khi có drift:
- Xác định yếu tố thay đổi và thời điểm.
- Đánh giá ảnh hưởng tới metric.
- Tạo baseline mới nếu cần.
- Giữ liên kết giữa baseline cũ và mới.
- Không ghi đè lịch sử.
- Chạy bridge experiment nếu cần so sánh hai môi trường.
- Ghi rõ kết luận chỉ áp dụng trong phạm vi nào.

Một baseline mới không xóa kết quả cũ; nó tạo mốc tham chiếu mới cho cấu hình/môi trường mới.

## 17. Nhiều metric và multiple comparisons

Reliability test thường đo hàng chục metric. Nếu kiểm tra đủ nhiều metric, một vài metric có thể trông khác biệt chỉ do ngẫu nhiên.

Cách giảm rủi ro:
- Chọn primary metric trước.
- Chọn một số guardrail có ý nghĩa.
- Ghi exploratory metrics riêng.
- Dùng điều chỉnh multiple comparisons khi cần đưa ra nhiều kết luận xác nhận.
- Không chọn metric thuận lợi sau khi xem dữ liệu.
- Báo tất cả metric quan trọng, kể cả kết quả bất lợi.

Nếu một metric là hard invariant, không cần chờ statistical significance để xử lý một vi phạm đã được xác nhận. Một acknowledged data loss là finding quan trọng dù chỉ xuất hiện một lần.

## 18. So sánh reliability theo loại metric

### Tỷ lệ lỗi và success ratio

Tỷ lệ là số event lỗi chia cho số event đủ điều kiện. Cần xác định denominator, logical operation, retry và confidence interval cho proportion. Khi lỗi rất hiếm, số lượng sample cần lớn; zero observed failures không chứng minh xác suất lỗi bằng zero.

### Latency percentile

Tail latency cần histogram hoặc raw observations đủ chính xác. So sánh percentile giữa run bằng cách giữ nguyên bucket, window và workload. Không lấy trung bình p99 của các run để suy ra p99 tổng.

### Time-to-recovery

RTO thường có một giá trị cho mỗi run/scenario. So sánh phân bố giữa run và báo worst observed. Nếu recovery chưa hoàn tất trong thời gian quan sát, đó là censored observation hoặc fail theo deadline đã định, không được bỏ khỏi mẫu.

### Time-to-failure/soak

Với long-running test, một số run có thể chưa gặp failure khi kết thúc. Đây là dữ liệu censored. Không lấy thời gian chạy tối đa làm thời gian failure. Có thể dùng survival analysis nếu câu hỏi là xác suất sống sót theo thời gian; cần ghi censoring và giả định.

### Data correctness

Các invariant quan trọng thường là hard constraints. Báo số violation và transaction-level evidence; không chỉ so sánh tỷ lệ trung bình. Một lỗi dữ liệu nghiêm trọng có thể quyết định verdict dù metric khác cải thiện.

## 19. Xây dựng protocol repeated-run có thể tái lập

Một protocol nên ghi:
- Mục tiêu và giả thuyết.
- Baseline/candidate build và config.
- Workload seed/profile.
- Dataset snapshot và reset method.
- Topology và dependency state.
- Warm-up/steady-state duration.
- Số block/run và thứ tự treatment.
- Fault injection timing.
- Primary/guardrail metrics.
- Metric query/version.
- Stop condition.
- Rule xử lý outlier và missing data.
- Phương pháp phân tích và acceptance criteria.

### Ví dụ protocol

~~~yaml
experiment_id: REL-REPEAT-BASELINE-01
question: Candidate retry policy có cải thiện goodput mà không tăng duplicate không?
design: paired_blocks
blocks_planned: 8
treatments:
  - baseline
  - candidate
workload:
  profile: steady_plus_dependency_delay
  seed_per_block: recorded
  offered_rate: fixed
controls:
  dataset_snapshot: snapshot-2026-12-01
  topology: 3-zone-test
  dependency_version: pinned
  warmup_minutes: 10
measurement:
  primary: verified_goodput
  guardrails:
    - duplicate_effect_count
    - p99_latency
    - queue_oldest_age
analysis:
  unit: block
  paired_delta: candidate_minus_baseline
  report: median_mean_interval_and_all_runs
~~~

Các giá trị minh họa; protocol thực tế cần được điều chỉnh theo hệ thống và mức rủi ro.

## 20. Ví dụ thực hành: so sánh hai retry policy

Một service xử lý event dùng retry policy cũ và candidate. Mục tiêu là tăng goodput khi dependency chậm mà không tạo duplicate side effect.

### Thiết kế

- Chọn paired blocks.
- Mỗi block dùng cùng dataset snapshot và workload seed.
- Chạy baseline và candidate với thứ tự được randomize.
- Reset queue và service state theo protocol.
- Warm-up giống nhau.
- Giữ dependency fault profile cố định.
- Đo verified goodput, duplicate count, p99 latency, oldest queue age.
- Lặp lại đủ block theo kế hoạch.

### Kết quả minh họa

| Block | Baseline goodput (ops/s) | Candidate goodput (ops/s) | Delta |
|---:|---:|---:|---:|
| 1 | 420 | 455 | +35 |
| 2 | 405 | 438 | +33 |
| 3 | 430 | 442 | +12 |
| 4 | 398 | 425 | +27 |
| 5 | 415 | 449 | +34 |
| 6 | 410 | 430 | +20 |
| 7 | 425 | 452 | +27 |
| 8 | 402 | 436 | +34 |

Candidate có goodput cao hơn trong cả tám block. Tuy nhiên, kết luận chưa hoàn tất nếu chưa kiểm tra:
- Duplicate effect count có bằng zero theo invariant không?
- p99 latency có vượt guardrail không?
- Queue oldest age có giảm không?
- Error ratio và unresolved operation có tăng không?
- Run có thực sự tương đương và không có interference?
- Khoảng bất định của paired delta có loại trừ mức cải thiện không đáng kể không?

Nếu goodput tăng nhưng duplicate xuất hiện, candidate không đạt reliability objective dù primary metric tốt hơn.

### Kết luận có điều kiện

Có thể kết luận candidate cải thiện goodput trong workload và dependency scenario đã thử nếu:
- Paired comparison cho thấy mức tăng ổn định.
- Khoảng bất định và practical threshold hỗ trợ kết luận.
- Guardrail và invariant đều đạt.
- Không có run bị loại thiếu lý do.
- Build/config và điều kiện được truy nguyên.

Không suy rộng kết quả sang mọi workload hoặc production topology nếu chưa kiểm tra các điều kiện đó.

## 21. Báo cáo kết quả giữa baseline và candidate

Một báo cáo có thể dùng cấu trúc:

| Metric | Baseline | Candidate | Delta | Target/guardrail | Verdict |
|---|---:|---:|---:|---:|---|
| Verified goodput | 413 ops/s | 441 ops/s | +28 ops/s | >= 430 ops/s | Candidate đạt |
| p99 latency | 1,8 s | 1,9 s | +0,1 s | <= 2,0 s | Đạt nhưng xấu hơn |
| Duplicate effect | 0 | 0 | 0 | 0 | Đạt |
| Oldest queue age | 14 phút | 9 phút | -5 phút | <= 10 phút | Candidate đạt |
| RTO | 18 phút | 17 phút | -1 phút | <= 20 phút | Đạt |

Các số chỉ minh họa. Báo cáo thực tế cần bổ sung:
- Số run/block.
- Unit of analysis.
- Mean/median/percentile và spread.
- Khoảng bất định.
- Thứ tự chạy và randomization.
- Outlier/exclusion.
- Environment drift.
- Evidence links/IDs.
- Giới hạn ngoại suy.

### Kết luận ngắn gọn

Một kết luận tốt nêu:
1. Câu hỏi và phạm vi.
2. Điều kiện tương đương đã giữ.
3. Số run và phương pháp so sánh.
4. Primary metric và guardrail.
5. Mức thay đổi cùng khoảng bất định.
6. Verdict theo target.
7. Giới hạn và scenario chưa thử.

Không chỉ viết “candidate nhanh hơn 7%”. Nêu rõ trong workload nào, metric nào, có bao nhiêu run và có regression nào.

## 22. Những sai lầm thường gặp

**So sánh một run baseline với một run candidate.** Không ước lượng được variance. Lặp lại theo protocol.

**Coi request trong cùng run là independent runs.** Chúng chia sẻ host, cache và dependency. Chọn đúng unit of analysis.

**Chỉ giữ workload rate mà bỏ request mix.** Hai run có cùng RPS nhưng chi phí xử lý khác nhau. Giữ hoặc ghi rõ mix.

**Không reset cache/queue.** Carry-over làm lệch kết quả. Chuẩn hóa trạng thái đầu hoặc dùng block design.

**Luôn chạy baseline trước candidate.** Thứ tự bị trộn với treatment. Randomize hoặc counterbalance.

**So sánh baseline cũ với môi trường mới mà không ghi drift.** Không thể quy chênh lệch cho code. Refresh/bridge baseline.

**Dùng mean cho tail latency.** Mean có thể che p99 regression. Báo percentile/histogram.

**Lấy trung bình p99 giữa các run.** Không tương đương p99 tổng. Gộp histogram/raw observations đúng cách.

**Xóa outlier làm kết quả xấu.** Có thể xóa chính failure mode quan trọng. Chỉ loại theo rule định trước và báo minh bạch.

**Dừng chạy khi p-value vừa đạt ngưỡng.** Tăng false positive nếu không có sequential design. Chốt sample plan.

**Chỉ báo statistical significance.** Mức thay đổi có thể không có ý nghĩa vận hành. Đặt practical threshold.

**Không kiểm tra guardrail.** Goodput tăng nhưng duplicate hoặc RPO xấu hơn vẫn là regression. Xác minh invariant.

**Kết luận zero failure nghĩa là zero risk.** Sample hữu hạn không chứng minh xác suất bằng zero. Báo giới hạn và exposure.

**Không giữ evidence theo từng run.** Không thể điều tra outlier hoặc tái lập. Lưu Run ID và artifact riêng.

## 23. Checklist so sánh nhiều lần chạy với baseline

### Trước khi chạy

- [ ] Câu hỏi, giả thuyết và primary metric được chốt.
- [ ] Baseline có build/config/topology/dataset/workload metadata.
- [ ] Candidate chỉ khác các yếu tố được chủ đích thay đổi.
- [ ] Workload profile, request mix và seed được định nghĩa.
- [ ] Dataset snapshot và reset method được xác định.
- [ ] Warm-up, steady-state và fault timing giống nhau.
- [ ] Unit of analysis và số run/block được xác định.
- [ ] Paired/independent/crossover design được chọn có lý do.
- [ ] Thứ tự run được randomize/counterbalance khi phù hợp.
- [ ] Primary, guardrail và practical threshold được chốt.
- [ ] Metric query, sampling và outlier rules được version hóa.

### Trong khi chạy

- [ ] Mỗi run có Run ID và artifact riêng.
- [ ] Effective config và environment state được ghi.
- [ ] Workload thực tế khớp profile.
- [ ] Warm-up và measurement window tuân thủ protocol.
- [ ] Fault được kích hoạt theo cùng timeline.
- [ ] Dependency interference và drift được ghi nhận.
- [ ] Missing sample, restart, timeout và protocol violation được lưu.
- [ ] Không thay đổi acceptance criteria giữa chừng.

### Sau khi chạy

- [ ] Run không hợp lệ được phân loại với lý do.
- [ ] Baseline/candidate được so sánh theo đúng unit of analysis.
- [ ] Paired delta được tính khi thiết kế ghép cặp.
- [ ] Phân bố, spread và khoảng bất định được báo.
- [ ] Percentile được tổng hợp đúng từ histogram/raw data.
- [ ] Primary metric và mọi guardrail đều được đánh giá.
- [ ] SLI/SLO, RTO/RPO và data invariant được đối chiếu.
- [ ] Statistical significance và practical significance được phân biệt.
- [ ] Environment drift và giới hạn ngoại suy được nêu.
- [ ] Evidence đủ để tái lập và kiểm tra từng run.

So sánh nhiều lần chạy với baseline trong điều kiện tương đương giúp phân biệt cải thiện thực với nhiễu, carry-over và thay đổi môi trường. Khi baseline được version hóa, workload và trạng thái đầu được kiểm soát, repeated runs có thiết kế phù hợp, phân bố và khoảng bất định được báo đầy đủ, đồng thời guardrail về correctness/RTO/RPO được giữ, nhóm có thể đưa ra kết luận reliability đáng tin cậy và có thể tái lập.
