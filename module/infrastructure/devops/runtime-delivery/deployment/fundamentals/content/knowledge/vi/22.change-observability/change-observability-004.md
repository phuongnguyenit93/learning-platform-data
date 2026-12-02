# So sánh với mức nền trước thay đổi và với nhóm đang chạy bản cũ

Khi triển khai một phiên bản mới, các chỉ số sau phát hành có thể thay đổi vì nhiều lý do: code mới, lưu lượng tăng, cơ cấu request khác đi, dependency chậm, một chiến dịch marketing bắt đầu hoặc hạ tầng vừa được scale. Nếu chỉ nhìn dashboard sau khi deploy, nhóm khó biết thay đổi nào thực sự liên quan tới phiên bản mới. So sánh với **mức nền trước thay đổi (pre-change baseline)** và với **nhóm đối chứng vẫn chạy phiên bản cũ (control cohort)** giúp đặt số liệu vào đúng bối cảnh.

Baseline cho biết dịch vụ hoạt động ra sao trước khi thay đổi trong các điều kiện tương tự. Control cohort cung cấp một điểm so sánh đồng thời: trong cùng khoảng thời gian, một nhóm workload hoặc request vẫn chạy phiên bản cũ. Khi cả nhóm mới và nhóm cũ cùng chịu tác động của traffic, thời tiết hạ tầng hoặc dependency, chênh lệch giữa hai nhóm giúp phát hiện tín hiệu có khả năng liên quan tới bản phát hành.

Hai phép so sánh bổ trợ nhau nhưng không tự động chứng minh quan hệ nhân quả. Muốn kết luận hợp lý, nhóm cần bảo đảm cohort tương đương, theo dõi đúng metric và mẫu số, kiểm soát các yếu tố gây nhiễu, quan sát đủ lâu và ghi nhận chính xác release metadata.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, cách làm này hỗ trợ canary, progressive delivery và quyết định tiếp tục, tạm dừng hoặc rollback. Mục tiêu là đưa ra quyết định dựa trên bằng chứng có thể kiểm tra, thay vì so một con số đơn lẻ với ngưỡng cố định.

## 1. Vì sao cần cả baseline và control cohort?

Có hai câu hỏi khác nhau khi đánh giá một thay đổi:

- Dịch vụ hiện tại tốt hơn hay xấu hơn so với trước khi triển khai?
- Trong cùng điều kiện thời gian, phiên bản mới có hành vi khác nhóm vẫn chạy phiên bản cũ không?

Baseline trả lời câu hỏi thứ nhất. Control cohort giúp trả lời câu hỏi thứ hai.

Ví dụ, sau khi deploy phiên bản 5.2, p95 latency tăng từ 180 ms lên 230 ms. Nhìn riêng trước/sau có thể cho rằng phiên bản mới chậm hơn. Nhưng nếu cùng thời điểm, nhóm chạy phiên bản cũ cũng tăng từ 175 ms lên 225 ms vì database đang chịu tải cao, mức tăng có thể chủ yếu đến từ dependency hoặc traffic chung.

Ngược lại, nếu nhóm cũ giữ p95 khoảng 180 ms trong khi nhóm mới tăng lên 230 ms, phiên bản mới đáng được điều tra.

Baseline và control không thay thế nhau:

- Baseline giúp nhận diện thay đổi tổng thể của dịch vụ.
- Control đồng thời giúp tách một phần ảnh hưởng chung theo thời gian.
- Phân tích release cần thêm thông tin về traffic mix, cấu hình, dependency và hành vi nghiệp vụ.

## 2. Xác định baseline trước khi triển khai

Baseline là tập dữ liệu mô tả hoạt động bình thường trước thay đổi. Không nên chỉ lấy một điểm đo ngay trước khi deploy vì thời điểm đó có thể bất thường.

Một baseline hữu ích cần bao gồm:

- Khoảng thời gian đủ đại diện cho chu kỳ traffic.
- Request rate và throughput.
- Latency phân vị như p50, p95, p99.
- Error rate theo loại lỗi và route.
- Tỷ lệ thành công của giao dịch nghiệp vụ.
- Mức sử dụng và saturation của CPU, memory, connection pool, queue và storage.
- Dependency latency và lỗi downstream.
- Queue depth, consumer lag và tuổi message.
- Số replica, cấu hình tài nguyên và trạng thái autoscaling.
- Release version, artifact digest và cấu hình đang chạy.

Khoảng thời gian baseline phụ thuộc đặc điểm dịch vụ. Một API có tải tương đối ổn định có thể cần ít thời gian hơn một hệ thống có chu kỳ ngày/đêm, cuối tuần, ngày lĩnh lương hoặc chiến dịch bán hàng. Cần bao phủ các mẫu tải có ý nghĩa đối với quyết định phát hành.

### Baseline phải có bối cảnh

Một con số p95 không đủ nếu không biết request mix và traffic volume. Ví dụ, p95 của phiên bản mới có thể tăng vì nhóm canary nhận nhiều request tìm kiếm phức tạp hơn nhóm cũ. Trước khi so sánh, cần ghi nhận route, loại giao dịch, region, tenant segment và các điều kiện tải có thể ảnh hưởng.

Baseline cũng cần ghi nhận các thay đổi đồng thời như nâng cấp database, thay đổi cache, thay đổi node pool, cấu hình autoscaler hoặc cập nhật dependency. Nếu nhiều thay đổi diễn ra cùng lúc, không thể quy toàn bộ chênh lệch cho artifact mới.

## 3. Chọn metric phù hợp với thay đổi

Không phải metric nào cũng có giá trị như nhau cho mọi release. Metric cần phản ánh rủi ro mà thay đổi có thể tạo ra.

Ví dụ:

| Loại thay đổi | Metric cần theo dõi |
|---|---|
| Thay đổi xử lý API | Request rate, p95/p99 latency, 4xx/5xx, timeout |
| Thay đổi database query | Query latency, lock wait, connection pool, deadlock, replication lag |
| Thay đổi worker | Queue age, throughput, retry, dead-letter count |
| Thay đổi cache | Hit ratio, miss latency, eviction, backend request rate |
| Thay đổi routing | Error rate theo upstream, traffic distribution, connection reset |
| Thay đổi thanh toán | Tỷ lệ thanh toán thành công, duplicate, timeout, reconciliation |
| Thay đổi authentication | 401/403, token exchange failure, latency xác thực |
| Thay đổi resource limits | CPU throttling, OOM, restart, saturation |

Nên chọn một nhóm nhỏ metric chính và một tập guardrail bổ sung. Quá nhiều metric có thể tạo cảnh báo nhiễu và khiến người vận hành bỏ lỡ tín hiệu quan trọng.

## 4. SLI, SLO và guardrail

SLI là chỉ số đo chất lượng dịch vụ, ví dụ tỷ lệ request thành công hoặc latency. SLO là mục tiêu cho SLI trong một cửa sổ thời gian. Guardrail là điều kiện bảo vệ dùng để quyết định rollout có thể tiếp tục hay cần dừng.

Ví dụ:

- SLI: tỷ lệ request thành công của checkout.
- SLO: 99,9% request checkout thành công trong cửa sổ đánh giá đã định.
- Guardrail: canary không được làm error rate tăng vượt giới hạn đã phê duyệt hoặc làm latency vi phạm ngân sách.

Guardrail nên bao gồm cả chất lượng kỹ thuật và kết quả nghiệp vụ. Một phiên bản có thể trả HTTP 200 nhưng tạo đơn hàng thiếu dữ liệu, xử lý thanh toán trùng hoặc không phát event. Chỉ số HTTP không phát hiện hết các lỗi này.

Cần phân biệt SLO dài hạn với ngưỡng rollout ngắn hạn. Một SLO tính theo 30 ngày có thể không đủ nhạy để phát hiện sự cố canary trong 10 phút. Có thể dùng burn rate hoặc cửa sổ ngắn phù hợp để bảo vệ rollout, nhưng phải tránh phản ứng với một spike đơn lẻ không có ý nghĩa.

## 5. Control cohort là gì?

Control cohort là nhóm request, người dùng, tenant hoặc instance tiếp tục chạy phiên bản cũ trong lúc nhóm treatment chạy phiên bản mới.

Một control cohort tốt cần:

- Chạy cùng môi trường hoặc điều kiện hạ tầng tương đương.
- Nhận loại traffic có đặc điểm tương tự nhóm mới.
- Dùng dependency và cấu hình chung nếu mục tiêu là so sánh tác động của code.
- Không nhận feature flag hoặc hành vi mới đang được đánh giá.
- Được nhận diện ổn định trong telemetry.
- Có đủ lưu lượng để tạo số liệu có ý nghĩa.
- Được duy trì trong thời gian đủ dài nhưng không giữ phiên bản cũ quá mức cần thiết.

Control có thể là một tập Pod chạy image cũ, một nhóm tenant được giữ phiên bản cũ hoặc một phần traffic được route tới deployment cũ. Cách chọn phụ thuộc kiến trúc và khả năng phân tách.

### Control cohort không phải nhóm bị bỏ quên

Phiên bản cũ vẫn cần được giám sát về lỗi và bảo mật. Không nên giữ một phiên bản có lỗ hổng nghiêm trọng chỉ để làm đối chứng. Với thay đổi bảo mật khẩn cấp, có thể phải bỏ control cohort cũ và dùng baseline lịch sử, shadow traffic hoặc một phương pháp kiểm thử khác.

## 6. Chọn đơn vị phân nhóm

Đơn vị phân nhóm ảnh hưởng trực tiếp tới chất lượng so sánh.

Các lựa chọn phổ biến:

- **Instance/pod cohort:** một số instance chạy phiên bản mới, phần còn lại chạy phiên bản cũ.
- **Request cohort:** router phân phối request theo tỷ lệ hoặc thuộc tính.
- **User cohort:** người dùng được gán cố định vào nhóm treatment hoặc control.
- **Tenant cohort:** toàn bộ request của tenant thuộc một nhóm.
- **Region/zone cohort:** một vùng chạy phiên bản mới, vùng khác giữ phiên bản cũ.

Không có lựa chọn tốt nhất cho mọi hệ thống.

Phân nhóm theo Pod dễ triển khai nhưng có thể lệch nếu Pod mới ở node khác hoặc nhận traffic khác. Phân nhóm theo user/tenant giữ trải nghiệm nhất quán nhưng cần routing ổn định và kiểm soát dữ liệu. Phân nhóm theo region dễ vận hành trong một số hệ thống nhưng dễ bị nhiễu bởi khác biệt địa lý, network và tải.

Nên chọn đơn vị sao cho hai nhóm giống nhau về yếu tố không phải treatment và có thể đo được kết quả riêng.

## 7. Duy trì cohort ổn định

Nếu một user lúc được route tới phiên bản mới, lúc lại sang phiên bản cũ, trải nghiệm và số liệu có thể bị trộn. Một giao dịch bắt đầu ở phiên bản mới nhưng tiếp tục ở phiên bản cũ có thể tạo ra hành vi khó giải thích.

Có thể dùng sticky assignment theo user, tenant hoặc session để giữ cohort ổn định trong một khoảng thời gian. Với request độc lập, router có thể dùng hash ổn định trên một key phù hợp.

Cần tránh dùng dữ liệu nhạy cảm hoặc giá trị có thể đoán được làm cohort key công khai. Assignment phải được kiểm soát và không được dùng để bỏ qua authorization.

Với workload nền, có thể gán worker pool hoặc consumer group vào phiên bản cụ thể. Cần ghi nhận phiên bản xử lý message và tránh một message bị xử lý bởi hai cohort theo cách làm side effect trùng.

## 8. Bảo đảm hai nhóm có thể so sánh

Control và treatment nên tương đồng về những yếu tố có thể ảnh hưởng kết quả:

- Loại request và tỷ lệ route.
- Region, zone và network path.
- Loại instance và CPU/memory allocation.
- Database, cache và dependency.
- Traffic volume và burst pattern.
- Tenant size và mức độ hoạt động.
- Feature flags và cấu hình khác ngoài thay đổi đang thử.
- Thời điểm xử lý và chu kỳ tải.

Nếu phiên bản mới chạy trên node mới nhanh hơn, trong khi control ở node cũ, khác biệt latency có thể đến từ hạ tầng. Nếu canary nhận toàn bộ request có payload nhỏ, control nhận request phức tạp, so sánh cũng không công bằng.

Khi không thể tạo hai nhóm hoàn toàn tương đương, hãy ghi nhận khác biệt và phân tích theo segment phù hợp. Đừng che giấu yếu tố nhiễu bằng cách chỉ so số trung bình toàn dịch vụ.

## 9. So sánh trước/sau theo cùng một định nghĩa

Để baseline có giá trị, định nghĩa metric phải nhất quán trước và sau thay đổi.

Cần bảo đảm:

- Cùng đơn vị đo.
- Cùng cách định nghĩa request thành công/thất bại.
- Cùng histogram bucket hoặc cách tính quantile phù hợp.
- Cùng cửa sổ thời gian.
- Cùng sampling và instrumentation.
- Cùng cách loại trừ health check hoặc synthetic traffic.
- Cùng cách tính denominator.

Ví dụ, error rate nên được tính bằng số lỗi chia cho số request phù hợp, không chỉ đếm số lỗi tuyệt đối. Nếu traffic tăng gấp đôi, số lỗi có thể tăng dù tỷ lệ lỗi không đổi.

Với latency, không nên so p95 của một route với p95 tổng hợp của nhiều route khác nhau. Hãy so cùng route hoặc cùng loại operation, sau đó mới tổng hợp có trọng số phù hợp.

## 10. So sánh song song giữa phiên bản mới và cũ

Trong giai đoạn canary, dashboard nên hiển thị treatment và control cạnh nhau, với cùng khoảng thời gian và định nghĩa metric.

Ví dụ minh họa:

| Metric | Baseline trước release | Control: bản cũ | Treatment: bản mới |
|---|---:|---:|---:|
| Request/giây | 1.000 | 1.180 | 1.175 |
| p95 latency | 180 ms | 205 ms | 218 ms |
| Error rate | 0,20% | 0,24% | 0,62% |
| Checkout success | 99,70% | 99,65% | 99,10% |
| CPU trung bình | 55% | 62% | 64% |

Trong ví dụ, tải hiện tại cao hơn baseline nên control cũng xấu đi. Tuy nhiên, treatment có p95 và error rate xấu hơn control, đồng thời checkout success thấp hơn. Đây là tín hiệu cần dừng mở rộng và điều tra phiên bản mới.

Các con số chỉ nhằm minh họa cách đọc bảng. Trong production, cần kiểm tra cỡ mẫu, độ phân tán, phân bố request và khoảng thời gian đo trước khi kết luận.

## 11. Dùng chênh lệch thay vì chỉ nhìn trị tuyệt đối

Có thể tính chênh lệch giữa treatment và control:

\[
\Delta = M_{\text{treatment}} - M_{\text{control}}
\]

Với latency và error rate, giá trị dương thường là dấu hiệu xấu hơn. Với throughput thành công hoặc checkout success, giá trị âm có thể là dấu hiệu xấu hơn.

Ví dụ, nếu p95 treatment là 218 ms và control là 205 ms, chênh lệch là +13 ms. Nếu checkout success treatment là 99,10% và control là 99,65%, chênh lệch là -0,55 điểm phần trăm.

Cần phân biệt **điểm phần trăm** và **phần trăm thay đổi tương đối**. Error rate tăng từ 0,2% lên 0,4% là tăng 0,2 điểm phần trăm nhưng tăng 100% tương đối. Hai cách diễn đạt mang ý nghĩa khác nhau.

Không nên so chênh lệch tuyệt đối giữa metric có thang đo khác nhau mà không chuẩn hóa hoặc giải thích.

## 12. Phân tích thay đổi theo thời gian: Difference-in-Differences

Khi có baseline trước thay đổi cho cả treatment và control, có thể dùng cách nhìn difference-in-differences (DiD):

\[
DiD = (T_{\text{after}} - T_{\text{before}})
      - (C_{\text{after}} - C_{\text{before}})
\]

Trong đó:

- T là metric của treatment cohort.
- C là metric của control cohort.
- before là cửa sổ trước thay đổi.
- after là cửa sổ sau thay đổi.

Ví dụ với latency:

- Treatment trước release: 180 ms.
- Treatment sau release: 218 ms, tăng 38 ms.
- Control trước release: 178 ms.
- Control sau release: 205 ms, tăng 27 ms.
- DiD = 38 - 27 = +11 ms.

Mức tăng thêm của treatment so với xu hướng control là khoảng 11 ms trong ví dụ này. Nó giúp loại bớt ảnh hưởng chung mà cả hai nhóm cùng trải qua.

DiD là công cụ phân tích, không phải bằng chứng nhân quả tự động. Cách diễn giải cần thận trọng, đặc biệt khi hai nhóm có xu hướng trước thay đổi khác nhau, traffic mix thay đổi hoặc có tác động lan từ treatment sang control.

### Giả định cần xem xét

- Hai nhóm có xu hướng tương tự trước thay đổi.
- Không có thay đổi khác chỉ tác động vào treatment cùng thời điểm.
- Treatment không làm thay đổi trực tiếp kết quả của control.
- Cách đo và thành phần cohort ổn định qua các cửa sổ.
- Không có thay đổi lớn về cách phân phối traffic giữa hai nhóm.

Nếu các giả định không hợp lý, hãy dùng DiD như tín hiệu tham khảo và bổ sung phân tích segment, lịch sử hoặc thử nghiệm có kiểm soát khác.

## 13. Chú ý với latency percentile

Latency p95 hoặc p99 là quantile của phân phối, không phải giá trị trung bình. Không nên lấy trung bình p95 của các Pod để suy ra p95 toàn cohort. Cách tổng hợp đúng cần dựa trên histogram hoặc dữ liệu phân phối tương ứng.

Khi so sánh hai cohort:

- Dùng cùng bucket boundaries nếu sử dụng histogram.
- Kiểm tra số lượng request trong mỗi bucket.
- So cùng route, method và loại operation.
- Xem cả p50, p95, p99 và max nếu phù hợp.
- Quan sát timeout và request bị hủy.
- Không chỉ nhìn latency của request thành công nếu request lỗi hoặc timeout bị loại khỏi mẫu.

Nếu nhóm treatment có ít traffic, p99 có thể dao động mạnh. Cần đủ số lượng quan sát và cửa sổ thời gian để quantile có ý nghĩa. Một vài request chậm không nhất thiết phản ánh xu hướng bền vững, nhưng một tail latency tăng kéo dài có thể ảnh hưởng lớn tới người dùng.

## 14. Chú ý với error rate và mẫu số

Error rate cần có định nghĩa rõ về request được tính vào tử số và mẫu số.

Ví dụ:

\[
Error\ Rate = \frac{\text{Số request lỗi}}{\text{Tổng request đủ điều kiện}} \times 100\%
\]

Cần xác định có tính 4xx do client, 429 do rate limit, timeout, retry, cancelled request và lỗi dependency hay không. Có thể theo dõi từng nhóm riêng để tránh che khuất nguyên nhân.

Nếu treatment nhận 100 request và có 2 lỗi, error rate là 2%. Control nhận 10.000 request và có 100 lỗi, error rate là 1%. Chênh lệch 1 điểm phần trăm có thể đáng quan tâm, nhưng treatment có mẫu nhỏ nên độ bất định lớn hơn.

Nên hiển thị cả tỷ lệ và số lượng tuyệt đối. Một tỷ lệ lỗi thấp trên 10 request không có cùng độ tin cậy với tỷ lệ đó trên hàng triệu request.

## 15. Segment để tránh kết luận sai do traffic mix

Số liệu tổng hợp có thể che giấu một nhóm request bị ảnh hưởng nặng. Cần phân đoạn theo những chiều có ý nghĩa:

- Route hoặc API operation.
- Region, zone hoặc cluster.
- Tenant tier hoặc loại khách hàng.
- Loại thiết bị/client version nếu phù hợp.
- Loại payload hoặc độ phức tạp xử lý.
- Dependency hoặc database shard.
- Phiên bản ứng dụng và cấu hình.
- Request interactive so với batch/background.

Ví dụ, phiên bản mới có latency tổng thể tốt hơn vì canary nhận nhiều request cache hit, nhưng route thanh toán lại chậm hơn. Phân tích theo route sẽ phát hiện điều này.

Không nên tạo quá nhiều segment nhỏ tới mức mỗi nhóm chỉ còn vài request. Chọn segment theo giả thuyết và giữ mẫu đủ lớn.

## 16. Kiểm soát yếu tố gây nhiễu

Một yếu tố gây nhiễu (confounder) vừa có liên hệ với cohort hoặc thời điểm vừa ảnh hưởng metric. Nó có thể khiến nhóm quy kết sai nguyên nhân.

Ví dụ:

- Autoscaler đặt treatment lên node mới còn control ở node cũ.
- Database failover xảy ra đúng lúc rollout.
- Traffic marketing tăng và thay đổi request mix.
- Một tenant lớn chỉ được route vào treatment.
- Cache vừa được warm ở nhóm mới.
- Một dependency nâng phiên bản đồng thời.
- Batch job chạy trên cùng database trong cửa sổ đo.
- Feature flag khác chỉ bật ở treatment.

Cách giảm nhiễu:

1. Ghi nhận mọi thay đổi đồng thời trong release timeline.
2. Giữ cấu hình và hạ tầng tương đương nếu mục tiêu là đo tác động code.
3. So sánh theo route, region và loại request.
4. Kiểm tra xu hướng của control.
5. Lặp lại quan sát ở nhiều cửa sổ phù hợp.
6. Thử nghiệm riêng thay đổi có thể tách biệt.
7. Ghi rõ giới hạn khi không thể cô lập hoàn toàn.

Không phải lúc nào cũng cần loại bỏ mọi yếu tố khác biệt. Điều quan trọng là nhận diện và giải thích chúng, để mức độ chắc chắn của kết luận tương ứng với bằng chứng.

## 17. Tránh control contamination

Control contamination xảy ra khi nhóm đối chứng bị ảnh hưởng bởi thay đổi đang thử hoặc vô tình nhận một phần treatment.

Ví dụ:

- Control chạy code cũ nhưng dùng chung cache đã được ghi bởi code mới.
- Hai phiên bản ghi vào cùng một schema hoặc table theo cách làm thay đổi dữ liệu chung.
- Một feature flag bật ở cấp tenant khiến cả hai cohort đều dùng logic mới.
- Một consumer mới xử lý message được tạo bởi treatment và làm thay đổi trạng thái dùng chung.
- Control và treatment cùng gọi một dependency vừa được cấu hình khác.

Khi có shared state, chênh lệch giữa hai cohort có thể bị giảm hoặc méo. Cần xác định thành phần nào được chia sẻ và liệu treatment có thể ảnh hưởng control hay không.

Với thay đổi schema hoặc dữ liệu, có thể cần thử nghiệm ở môi trường tách biệt, dùng shadow read hoặc chọn một thay đổi ít tác động tới shared state trước khi tạo control cohort production.

## 18. Chọn tỷ lệ canary và thời gian quan sát

Tỷ lệ traffic dành cho treatment cần cân bằng giữa tốc độ thu thập dữ liệu và phạm vi ảnh hưởng nếu có lỗi.

Tỷ lệ thấp giảm rủi ro nhưng có thể khiến số mẫu quá ít. Tỷ lệ cao tăng tốc độ thu thập dữ liệu nhưng tăng blast radius.

Thời gian quan sát cần đủ để bao phủ:

- Số request cần thiết cho metric.
- Chu kỳ traffic trong ngày.
- Tác vụ định kỳ hoặc batch.
- Token refresh, cache expiry hoặc connection recycling.
- Các luồng ít xảy ra nhưng quan trọng.
- Thời gian để lỗi xuất hiện và được ghi nhận.

Không nên chọn thời gian chỉ theo số phút cố định. Ví dụ, một service ít traffic có thể cần nhiều giờ mới đủ mẫu; một hệ thống thanh toán cao lưu lượng có thể có đủ mẫu sớm nhưng vẫn cần quan sát một chu kỳ đối soát.

## 19. Cỡ mẫu và mức độ chắc chắn

Số liệu canary có thể biến động do ngẫu nhiên. Trước khi quyết định, cần biết số lượng request, giao dịch hoặc đơn vị độc lập trong mỗi cohort.

Các điểm cần xem xét:

- Số quan sát của treatment và control.
- Tỷ lệ lỗi nền.
- Mức thay đổi tối thiểu có ý nghĩa vận hành.
- Độ biến động theo thời gian.
- Tính độc lập của các quan sát.
- Tác động của user/tenant lặp lại nhiều lần.
- Khoảng tin cậy hoặc dải bất định phù hợp.

Nếu cùng một user gửi nhiều request, các request đó không hoàn toàn độc lập. Một cohort gồm vài tenant lớn cũng có thể bị chi phối bởi hành vi của một tenant. Nên xem xét đơn vị phân tích phù hợp và không diễn giải số lượng request như số lượng người dùng độc lập.

Không cần biến mọi quyết định vận hành thành nghiên cứu thống kê phức tạp. Nhưng cần tránh kết luận mạnh từ vài quan sát hoặc một spike ngắn. Với metric rủi ro cao, có thể đặt guardrail bảo thủ và dừng sớm khi có tín hiệu nghiêm trọng.

## 20. Practical significance và statistical significance

Một chênh lệch có thể có ý nghĩa thống kê nhưng không đáng kể về mặt vận hành; ngược lại, một thay đổi nhỏ nhưng ảnh hưởng tới giao dịch quan trọng có thể đáng xử lý dù chưa đạt ngưỡng ý nghĩa thống kê.

Ví dụ:

- p95 tăng 2 ms trên một endpoint ít quan trọng có thể không ảnh hưởng SLO.
- Tỷ lệ thanh toán thất bại tăng 0,1 điểm phần trăm có thể gây thiệt hại đáng kể.
- CPU tăng 5% nhưng latency và error không đổi có thể chấp nhận nếu còn headroom.
- Một lỗi quyền truy cập xuất hiện trên API quản trị có thể cần dừng ngay dù chỉ có một request.

Cần xác định ngưỡng thực tiễn trước khi rollout: thay đổi nào được chấp nhận, thay đổi nào cần điều tra và thay đổi nào yêu cầu dừng ngay. Không nên chỉ dựa vào p-value hoặc màu đỏ/xanh trên dashboard.

## 21. Gắn release metadata vào metric, log và trace

Muốn so sánh hai cohort, telemetry phải cho biết request hoặc operation thuộc phiên bản nào.

Các thuộc tính hữu ích:

- service name.
- environment.
- release version.
- artifact digest.
- deployment ID.
- cohort: treatment hoặc control.
- region/zone.
- route hoặc operation.
- feature flag revision nếu có.
- configuration revision.
- dependency name.

Không nên đưa user ID, request ID hoặc session ID có cardinality cao vào metric label. Những giá trị này phù hợp hơn trong log hoặc trace khi cần điều tra một request cụ thể.

Release metadata cần được gắn nhất quán ở application instrumentation, gateway, worker và job. Nếu một phần telemetry thiếu version, nhóm có thể vô tình trộn số liệu của hai cohort.

### Ví dụ metric label

~~~text
http_server_request_duration_seconds{
  service="orders-api",
  environment="production",
  version="5.2.0",
  cohort="treatment",
  route="/checkout"
}
~~~

Đây là ví dụ minh họa. Cần kiểm soát tập giá trị label và cardinality trong hệ thống metrics thực tế.

## 22. Thiết kế dashboard so sánh

Một dashboard release nên giúp người trực trả lời nhanh:

- Phiên bản mới đang nhận bao nhiêu traffic?
- Control đang nhận bao nhiêu traffic?
- Hai nhóm có request mix tương tự không?
- Metric chính khác nhau bao nhiêu?
- Chênh lệch có kéo dài hay chỉ xuất hiện trong một spike?
- Dependency nào đang ảnh hưởng cả hai nhóm?
- Có segment nào bị tác động nặng hơn?
- Rollout đang ở bước nào và có điều kiện dừng nào chưa?

Một bố cục tham khảo:

| Khu vực | Nội dung |
|---|---|
| Release context | Version, digest, deployment ID, thời điểm bắt đầu, tỷ lệ canary |
| Cohort health | Request volume, error rate, latency của control và treatment |
| Business outcomes | Checkout success, payment completion, order correctness |
| Dependency | Database, cache, broker, external API latency/error |
| Capacity | CPU, memory, connection pool, queue và saturation |
| Segments | Route, region, tenant tier, client version |
| Decision | Guardrail, trạng thái rollout, người quyết định và lý do |

Đặt metric control và treatment trên cùng trục thời gian và cùng đơn vị. Nếu dashboard dùng các cửa sổ khác nhau, người xem có thể đọc nhầm chênh lệch.

## 23. Phân biệt lỗi của phiên bản với sự cố chung

Nếu cả control và treatment cùng xấu đi gần như đồng thời, nguyên nhân có thể nằm ở dependency, hạ tầng hoặc traffic chung. Nếu chỉ treatment xấu đi, cần điều tra thay đổi mới.

Đây là heuristic, không phải kết luận tự động. Một phiên bản mới có thể làm tăng tải database dùng chung và khiến control cũng chậm theo. Khi đó, cả hai cohort đều xấu đi nhưng treatment có thể là nguyên nhân khởi phát. Cần quan sát thêm database load, query rate, connection pool và thời điểm thay đổi.

Tương tự, nếu treatment tăng số request tới dependency, dependency chậm có thể là tác động gián tiếp của code mới. Không nên loại dependency khỏi phân tích chỉ vì nó dùng chung.

Hãy kết hợp:

- Chênh lệch treatment/control.
- Metric của dependency.
- Trace theo request.
- Thời điểm rollout và thay đổi hạ tầng.
- Traffic distribution.
- Business outcome.

## 24. Tiêu chí tiếp tục, tạm dừng và rollback

Quyết định rollout nên được định nghĩa trước và có người chịu trách nhiệm.

### Tiếp tục

Có thể mở rộng khi:

- Guardrail chính nằm trong phạm vi cho phép.
- Treatment không kém control ở mức có ý nghĩa.
- Business outcome ổn định.
- Không xuất hiện lỗi nghiêm trọng mới.
- Số mẫu và thời gian quan sát đủ theo kế hoạch.
- Dependency và capacity còn headroom.

### Tạm dừng

Nên giữ tỷ lệ canary hiện tại khi:

- Metric dao động nhưng chưa đủ dữ liệu.
- Một segment có dấu hiệu xấu nhưng phạm vi chưa rõ.
- Có thay đổi hạ tầng đồng thời làm kết quả khó diễn giải.
- Telemetry thiếu version hoặc cohort label.
- Control và treatment không còn tương đương.

### Rollback hoặc tắt feature

Cần dừng mở rộng và cân nhắc rollback khi:

- Error rate hoặc latency vượt guardrail đã định.
- Business success giảm rõ rệt.
- Có mất dữ liệu, giao dịch sai hoặc lỗi bảo mật.
- Dependency bị quá tải do hành vi phiên bản mới.
- Một lỗi nghiêm trọng lặp lại và có bằng chứng liên quan tới release.

Với lỗi có hậu quả nghiêm trọng, không cần chờ đủ cỡ mẫu hoặc hết cửa sổ quan sát. Dừng rollout trước, điều tra sau. Ngược lại, không nên rollback chỉ vì một metric phụ dao động ngắn nếu guardrail và business outcome vẫn đạt.

## 25. Rollback cần giữ nguyên khả năng đối chiếu

Khi rollback, cần tiếp tục gắn version và cohort metadata để biết traffic đã quay về đâu. Nếu telemetry đổi nhãn hoặc dashboard gộp các phiên bản, nhóm sẽ khó xác minh rollback có hiệu quả.

Sau rollback:

- Xác nhận tỷ lệ traffic của phiên bản lỗi giảm về mức dự kiến.
- Kiểm tra instance và worker còn chạy version mới.
- Xác minh business outcome phục hồi.
- Theo dõi dependency nếu phiên bản mới đã tạo tải bổ sung.
- Ghi nhận side effect đã phát sinh và việc cần đối soát.
- Giữ dữ liệu telemetry của release để phân tích sau sự cố.

Rollback code không tự hoàn tác database migration, message đã phát, giao dịch đã commit hoặc thay đổi cấu hình bên ngoài. Những tác động đó cần được đánh giá riêng.

## 26. Ví dụ: canary cho orders-api phiên bản 5.2

Giả sử orders-api phiên bản 5.1 đang chạy trên toàn bộ production. Nhóm triển khai 5.2 cho 10% tenant được chọn, trong khi 90% còn lại tiếp tục dùng 5.1. Cả hai cohort cùng sử dụng database và pricing-service.

Trước rollout, nhóm thu baseline trong các cửa sổ traffic đại diện và xác định guardrail: checkout success, p95 latency, error rate, database connection wait và payment timeout.

Trong canary:

- Gateway gắn release version và cohort vào telemetry.
- Routing giữ tenant ở cùng cohort trong thời gian thử nghiệm.
- Dashboard so sánh request volume và loại checkout của hai nhóm.
- Trace cho thấy request mới gọi thêm một truy vấn pricing.
- Treatment có database connection wait cao hơn control và checkout success thấp hơn.
- Nhóm dừng mở rộng ở mức 10%, kiểm tra query plan và giới hạn concurrency.
- Sau khi sửa và triển khai lại, nhóm chạy một cửa sổ canary mới và xác minh số liệu trước khi mở rộng.

Bảng số liệu minh họa:

| Metric | Treatment trước | Treatment sau | Control trước | Control sau |
|---|---:|---:|---:|---:|
| p95 checkout | 190 ms | 242 ms | 188 ms | 205 ms |
| Error rate | 0,18% | 0,55% | 0,17% | 0,22% |
| DB connection wait | 4 ms | 19 ms | 4 ms | 7 ms |
| Checkout success | 99,72% | 99,20% | 99,74% | 99,60% |

Treatment tăng p95 thêm 52 ms, control tăng 17 ms; chênh lệch theo cách tính DiD là +35 ms. Error rate treatment tăng mạnh hơn control và checkout success giảm rõ hơn. Các tín hiệu đồng thuận này đủ để dừng mở rộng và điều tra.

~~~mermaid
flowchart TD
    A["Chốt baseline và guardrail"] --> B["Chia control 90% và canary 10%"]
    B --> C["Gắn version/cohort vào telemetry"]
    C --> D["So sánh metric cùng cửa sổ"]
    D --> E{"Có đủ mẫu và cohort tương đương?"}
    E -->|Không| F["Giữ rollout, sửa instrumentation hoặc chờ thêm"]
    F --> D
    E -->|Có| G{"Guardrail và business outcome đạt?"}
    G -->|Có| H["Mở rộng canary theo từng bước"]
    H --> D
    G -->|Không| I["Dừng mở rộng và điều tra"]
    I --> J{"Có lỗi nghiêm trọng liên quan release?"}
    J -->|Có| K["Rollback hoặc tắt feature"]
    J -->|Chưa rõ| L["Giữ tỷ lệ hiện tại, bổ sung bằng chứng"]
    L --> D
~~~

Ví dụ cho thấy việc so sánh treatment với control giúp nhận ra mức suy giảm vượt quá xu hướng chung. Trace và metric dependency giúp tìm ra nguyên nhân kỹ thuật cần xử lý.

## 27. Những trường hợp không nên giữ phiên bản cũ làm control

Control cohort có giá trị nhưng không phải lúc nào cũng an toàn hoặc phù hợp.

Không nên giữ phiên bản cũ khi:

- Phiên bản cũ có lỗ hổng bảo mật nghiêm trọng.
- Phiên bản cũ gây lỗi dữ liệu hoặc có hành vi không tuân thủ.
- Schema mới không tương thích và không thể duy trì hai phiên bản.
- Dependency hoặc vendor không hỗ trợ đồng thời hai giao thức.
- Thay đổi cần áp dụng đồng bộ để bảo đảm tính nhất quán.
- Giữ control làm tăng rủi ro cho người dùng.

Các lựa chọn khác:

- So sánh với baseline lịch sử đã điều chỉnh theo chu kỳ.
- Dùng shadow traffic nếu có thể chạy code mới mà không tạo side effect.
- Dùng synthetic test hoặc replay dữ liệu đã ẩn danh.
- Thử nghiệm trên môi trường staging có dữ liệu và tải đại diện.
- Dùng một control đã cập nhật bản vá bảo mật nhưng chưa bật feature mới.

Nếu không có control đồng thời, cần ghi rõ mức độ chắc chắn thấp hơn và không trình bày so sánh trước/sau như một thử nghiệm ngẫu nhiên.

## 28. Shadow traffic và giới hạn của nó

Shadow traffic gửi bản sao request tới phiên bản mới để đo latency, lỗi hoặc kết quả tính toán mà không dùng response của bản sao để trả cho người dùng.

Cách này có thể hữu ích khi không thể route người dùng thật tới phiên bản mới. Tuy nhiên:

- Không được để shadow request tạo giao dịch hoặc side effect trùng.
- Dữ liệu nhạy cảm cần được bảo vệ.
- Request có thể không đại diện cho toàn bộ workload.
- Cache và dependency có thể bị tăng tải bởi traffic nhân đôi.
- Kết quả shadow không phản ánh hoàn toàn hành vi khi phục vụ thật.

Nếu shadow code ghi database hoặc gửi message, cần sandbox, read-only path hoặc cơ chế chặn side effect. Shadow không tự động là an toàn.

## 29. Lưu bằng chứng và ghi lại quyết định phát hành

Sau mỗi đợt canary hoặc progressive rollout, nên lưu:

- Artifact digest và release version.
- Commit cấu hình và policy revision.
- Thời điểm bắt đầu/kết thúc từng giai đoạn.
- Định nghĩa control/treatment và cách phân nhóm.
- Baseline window và cohort window.
- Metric chính, guardrail và business outcome.
- Số mẫu và traffic distribution.
- Diff giữa treatment/control.
- Sự cố hoặc thay đổi hạ tầng đồng thời.
- Quyết định tiếp tục, tạm dừng hoặc rollback.
- Người ra quyết định và lý do.
- Link tới dashboard, trace hoặc incident.

Bằng chứng giúp lần phát hành sau có thể so sánh với lịch sử và giúp nhóm điều tra khi metric bất thường. Cần lưu theo chính sách retention và không đưa dữ liệu cá nhân hoặc secret vào artifact báo cáo.

## 30. Những nhầm lẫn thường gặp

**“Chỉ cần so sánh trước và sau deploy.”** Traffic, thời điểm và dependency có thể thay đổi. Control đồng thời giúp nhận diện xu hướng chung.

**“Control cohort chứng minh nguyên nhân chắc chắn.”** Control chỉ hữu ích khi cohort tương đương và không bị treatment tác động. Cần đánh giá confounder và contamination.

**“Một p95 trung bình của Pod có thể đại diện p95 toàn hệ thống.”** Quantile không thể tổng hợp bằng cách lấy trung bình các quantile riêng. Cần histogram hoặc phân phối phù hợp.

**“Tỷ lệ lỗi giảm nghĩa là số lỗi giảm.”** Nếu traffic tăng, số lỗi tuyệt đối có thể tăng dù error rate giảm. Cần xem cả numerator và denominator.

**“Canary 5% luôn đủ mẫu.”** Cỡ mẫu phụ thuộc traffic, tỷ lệ lỗi nền và metric cần đo. Một service ít traffic có thể không đủ mẫu trong thời gian ngắn.

**“Hai nhóm chạy cùng lúc thì chắc chắn tương đương.”** Region, node, route, tenant và request mix vẫn có thể khác nhau.

**“Metric tốt thì nghiệp vụ chắc chắn đúng.”** Cần theo dõi kết quả nghiệp vụ như thanh toán, tạo đơn, dữ liệu và event.

**“Rollback xong thì sự cố đã được hoàn tác.”** Migration, message, giao dịch và side effect đã commit có thể còn tồn tại.

**“Giữ phiên bản cũ làm control trong mọi tình huống.”** Có thể không an toàn khi bản cũ có lỗ hổng hoặc không tương thích. Cần lựa chọn phương pháp khác.

## 31. Checklist so sánh baseline và control cohort

Trước khi bắt đầu rollout, nhóm nên xác nhận:

- Baseline có bao phủ chu kỳ traffic đại diện không?
- Baseline ghi nhận version, artifact digest và cấu hình không?
- Metric có định nghĩa và denominator nhất quán không?
- SLI, SLO và guardrail đã được xác định trước chưa?
- Control cohort có chạy phiên bản cũ ổn định và an toàn không?
- Đơn vị phân nhóm có phù hợp với kiến trúc không?
- Cohort có được gán ổn định và không bị trộn không?
- Treatment và control có request mix, region và hạ tầng tương đương không?
- Có nguy cơ control contamination qua database, cache hoặc message không?
- Telemetry có gắn release version và cohort không?
- Dashboard có hiển thị hai nhóm cùng cửa sổ và đơn vị không?
- Có đủ số mẫu và thời gian quan sát không?
- Có theo dõi latency percentile đúng cách không?
- Có phân tích segment và dependency không?
- Có ghi nhận thay đổi đồng thời và confounder không?
- Tiêu chí tiếp tục, tạm dừng và rollback đã được thống nhất chưa?
- Có cách dừng ngay khi xuất hiện lỗi nghiêm trọng không?
- Bằng chứng và quyết định phát hành có được lưu lại không?

## 32. Kết nối baseline và control với vòng đời triển khai

So sánh với mức nền trước thay đổi cho biết dịch vụ đã biến đổi ra sao; so sánh với nhóm vẫn chạy phiên bản cũ giúp đặt biến đổi đó cạnh xu hướng xảy ra cùng thời điểm. Khi kết hợp hai góc nhìn với metric nghiệp vụ, release metadata, phân đoạn traffic và trace, nhóm có thể nhận diện sớm tác động của phiên bản mới.

Một quy trình tốt xác định baseline và guardrail trước rollout, tạo cohort có thể so sánh, giữ assignment ổn định, đo đủ lâu và ghi nhận mọi thay đổi đồng thời. Nếu treatment xấu hơn control ở mức đáng kể, nhóm dừng mở rộng để điều tra. Nếu dữ liệu chưa đủ hoặc cohort không còn tương đương, nhóm giữ rollout và cải thiện phép đo. Chỉ mở rộng khi bằng chứng cho thấy chất lượng kỹ thuật và kết quả nghiệp vụ vẫn trong giới hạn.

Baseline và control không loại bỏ mọi bất định, nhưng giúp quyết định phát hành minh bạch và có thể kiểm chứng. Chúng biến quan sát sau deploy thành một phần có cấu trúc của progressive delivery, hỗ trợ nhóm biết khi nào nên tiếp tục, khi nào cần chờ thêm và khi nào phải rollback.

