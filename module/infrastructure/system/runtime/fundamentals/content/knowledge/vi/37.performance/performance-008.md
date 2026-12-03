# Phân vị độ trễ, ngoại lệ và biến động giữa các lần chạy

## 1. Vì sao một con số latency trung bình chưa đủ?

Một dịch vụ có thể trả lời phần lớn request rất nhanh nhưng một nhóm nhỏ request lại mất nhiều giây. Nếu chỉ xem latency trung bình, nhóm request chậm này có thể bị che khuất. Người dùng gặp đúng request ở phần đuôi sẽ cảm nhận dịch vụ rất chậm dù dashboard vẫn hiển thị một con số trung bình có vẻ tốt.

Hiệu năng vì vậy cần được nhìn như một **phân phối**, không chỉ một giá trị. Phân phối cho biết các lần thực thi trải rộng ra sao; percentile cho biết một tỷ lệ quan sát nằm dưới một ngưỡng latency; outlier giúp tìm những trường hợp khác biệt; và biến động giữa các lần chạy cho biết kết quả benchmark có ổn định hay không.

Ví dụ, hai phiên bản cùng có latency trung bình 100 ms nhưng có thể rất khác nhau:

| Phiên bản | p50 | p95 | p99 | Ý nghĩa |
| --- | ---: | ---: | ---: | --- |
| A | 80 ms | 150 ms | 220 ms | Phần lớn request tương đối đồng đều |
| B | 50 ms | 300 ms | 1.8 s | Median nhanh hơn nhưng tail chậm hơn nhiều |

Nếu chỉ nhìn mean, sự khác biệt quan trọng này biến mất. Nếu chỉ nhìn p99, ta lại có thể bỏ qua thay đổi ở phần lớn request. Cần xem nhiều điểm của phân phối cùng throughput, error rate và điều kiện tải.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Các khái niệm trong bài áp dụng cho process, service, worker, database, storage, network operation, batch job và phần mềm phân tán.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt latency, response time, service time và queueing time.
2. Đọc mean, median, p90, p95, p99 và p99.9 đúng ý nghĩa.
3. Nhận biết tail latency, outlier và phân phối nhiều đỉnh.
4. Hiểu sample size, sai số ước lượng và độ tin cậy của percentile.
5. Phân biệt histogram với summary/quantile đã tính sẵn.
6. Hiểu vì sao percentile không thể cộng hoặc lấy trung bình tùy tiện.
7. Nhận diện coordinated omission trong benchmark.
8. Kiểm soát workload, warm-up, môi trường và nhiễu giữa các lần chạy.
9. So sánh hai phiên bản bằng phương pháp có thể tái lập.
10. Liên hệ percentile với SLO, tail behavior và trải nghiệm thực tế.

## 2. Định nghĩa latency và ranh giới đo

Latency là thời gian trôi qua giữa hai mốc được định nghĩa rõ. Trước khi so sánh hai số latency, phải chắc chắn chúng đo cùng một operation và cùng ranh giới.

### 2.1. Response time

Response time thường đo từ lúc hệ thống nhận một request tới lúc response hoàn tất hoặc được ghi ra cho caller. Tùy hệ thống, mốc kết thúc có thể là lúc ứng dụng tạo xong response, ghi xong socket hoặc client nhận đủ dữ liệu.

### 2.2. Service time

Service time là thời gian thành phần thực sự phục vụ công việc theo ranh giới đo đã chọn. Nó có thể bao gồm CPU, lock wait và dependency call bên trong thành phần đó, tùy cách instrumentation.

### 2.3. Queueing time

Queueing time là thời gian công việc chờ trước khi được worker hoặc tài nguyên bắt đầu phục vụ. Queue time tăng thường báo hiệu arrival rate đang tiến gần hoặc vượt năng lực xử lý, hoặc scheduler/admission policy đang trì hoãn công việc.

### 2.4. Dependency time

Dependency time là thời gian chờ một thành phần khác như database, storage, broker hoặc remote service. Cần xác định span có bao gồm network transit, connection acquisition và retry hay không.

### 2.5. End-to-end latency

End-to-end latency đo toàn bộ hành trình từ góc nhìn caller. Nó có thể bao gồm network, gateway, queue, application, dependency và response transfer.

### 2.6. Ranh giới phải nhất quán

Hai dashboard có thể cùng ghi “request latency” nhưng một bên bắt đầu trước gateway, bên kia bắt đầu sau khi worker nhận request. Các số đó không thể so sánh trực tiếp nếu không hiểu định nghĩa.

### 2.7. Đơn vị và độ phân giải

Ghi rõ đơn vị ms, microsecond hoặc second. Độ phân giải của timer, timestamp và histogram phải đủ để phân biệt các giá trị trong khoảng đang quan tâm. Độ chính xác hiển thị nhiều chữ số không đồng nghĩa phép đo chính xác tương ứng.

## 3. Phân phối latency

Phân phối latency mô tả các giá trị quan sát được trong một tập request hoặc operation.

~~~text
Số lần quan sát
  ^
  |            ####
  |          ########
  |        ############
  |      ##########
  |   #######
  |  ###
  +----------------------------------> Latency
      nhanh                 chậm
~~~

Đây là hình minh họa khái niệm. Phân phối thực tế có thể lệch phải, có nhiều đỉnh, có đuôi dài hoặc có những cụm riêng biệt.

### 3.1. Phân phối thường không đối xứng

Latency thường có giới hạn dưới gần với thời gian xử lý tối thiểu nhưng có thể kéo dài do queue, retry, scheduling, network hoặc dependency. Vì vậy, phân phối có thể có đuôi dài về phía giá trị lớn.

### 3.2. Phân phối nhiều đỉnh

Một hệ thống có thể có nhóm request cache hit nhanh và nhóm cache miss chậm; request nhỏ và request lớn; request nội bộ và request đi qua remote dependency. Histogram nhiều đỉnh thường gợi ý workload hoặc execution path không đồng nhất.

### 3.3. Trộn nhiều nhóm có thể che giấu vấn đề

Nếu 99% request là health check nhanh và 1% là transaction quan trọng chậm, percentile tổng thể có thể không phản ánh đúng trải nghiệm của transaction. Nên phân nhóm theo operation hoặc workload class có ý nghĩa.

### 3.4. Phân phối thay đổi theo tải

Khi concurrency tăng, queueing delay và contention có thể làm đuôi latency mở rộng nhanh hơn median. Đo ở một mức tải thấp không dự báo chắc chắn tail khi tải cao.

## 4. Mean, median và percentile

Các thống kê này trả lời những câu hỏi khác nhau.

| Thống kê | Ý nghĩa |
| --- | --- |
| Mean/average | Tổng các giá trị chia cho số quan sát |
| Median/p50 | Giá trị ở giữa phân phối đã sắp xếp |
| p90 | Khoảng 90% quan sát không vượt quá ngưỡng này |
| p95 | Khoảng 95% quan sát không vượt quá ngưỡng này |
| p99 | Khoảng 99% quan sát không vượt quá ngưỡng này |
| p99.9 | Khoảng 99.9% quan sát không vượt quá ngưỡng này |
| Maximum | Giá trị lớn nhất trong mẫu đã thu thập |

### 4.1. Mean nhạy với giá trị cực lớn

Một số request cực chậm có thể kéo mean lên đáng kể. Điều này hữu ích khi muốn đo tổng chi phí trung bình trên mỗi operation, nhưng mean không mô tả tốt request điển hình hoặc tail.

### 4.2. Median bền vững hơn với outlier

Median ít bị ảnh hưởng bởi một số giá trị cực lớn. Nó cho biết điểm giữa nhưng không cho biết phần đuôi xấu đến mức nào.

### 4.3. Percentile là ngưỡng, không phải tỷ lệ cải thiện

Nếu p99 là 800 ms, điều đó có nghĩa khoảng 99% mẫu có latency không vượt quá 800 ms theo định nghĩa percentile đang dùng. Nó không có nghĩa mỗi request mất 800 ms hoặc 99% request nhanh hơn đúng một khoảng cố định.

### 4.4. Maximum phụ thuộc sample size

Mẫu càng lớn thì cơ hội quan sát một trường hợp cực đoan càng cao. Maximum không ổn định khi số lượng request giữa hai lần chạy khác nhau và thường không phù hợp làm một chỉ số duy nhất để so sánh.

### 4.5. Nên xem nhiều percentile

p50 mô tả vùng giữa; p90/p95 cho thấy phần chậm hơn; p99/p99.9 cho thấy tail sâu hơn nếu sample đủ lớn. Chọn percentile dựa trên tác động nghiệp vụ và lượng dữ liệu, không chọn chỉ vì con số cao hơn có vẻ nghiêm trọng hơn.

## 5. Percentile được tính như thế nào?

Một cách tính đơn giản là sắp xếp N giá trị từ nhỏ tới lớn rồi chọn vị trí tương ứng với percentile.

Với phương pháp nearest-rank:

\[
rank = \lceil p \times N \rceil
\]

Trong đó p là tỷ lệ từ 0 tới 1. Giá trị tại vị trí rank là percentile theo phương pháp này, với quy ước vị trí bắt đầu từ 1.

Ví dụ, có 10 latency đã sắp xếp:

~~~text
10, 12, 14, 15, 17, 20, 22, 30, 45, 100 ms
~~~

- p50 có rank ceil(0.50 × 10) = 5, giá trị 17 ms.
- p90 có rank ceil(0.90 × 10) = 9, giá trị 45 ms.
- p99 có rank ceil(0.99 × 10) = 10, giá trị 100 ms.

### 5.1. Có nhiều quy ước percentile

Một số thư viện dùng interpolation giữa hai vị trí, một số dùng nearest-rank, một số dùng thuật toán xấp xỉ. Vì vậy, hai công cụ có thể trả kết quả hơi khác dù dùng cùng tập dữ liệu.

### 5.2. Ghi rõ thuật toán và quy ước

Khi so sánh kết quả giữa công cụ, cần biết quantile estimator, cách xử lý giá trị bằng nhau, cách làm tròn và cách xử lý sample nhỏ.

### 5.3. Không diễn giải quá mức độ chính xác

Một dashboard hiển thị p99 = 123.456 ms không có nghĩa tail được đo chính xác tới microsecond. Sai số của sample, bucket width và thuật toán xấp xỉ có thể lớn hơn nhiều chữ số thập phân được hiển thị.

## 6. Tail latency và outlier

Tail latency là latency ở phần đuôi chậm của phân phối, thường được quan tâm qua p95, p99 hoặc p99.9.

### 6.1. Vì sao tail quan trọng?

Một request chậm có thể giữ connection, worker hoặc transaction lâu hơn; nó cũng có thể nằm trên critical path của một thao tác tổng hợp. Trong hệ thống có nhiều dependency song song hoặc tuần tự, một thành phần chậm có thể chi phối thời gian hoàn tất end-to-end.

### 6.2. Outlier là quan sát khác biệt, không phải kết luận lỗi

Outlier có thể do scheduling pause, network retransmission, cold cache, GC/cleanup, disk flush, noisy neighbor, retry hoặc dữ liệu đầu vào đặc biệt. Cần điều tra trước khi loại khỏi thống kê.

### 6.3. Outlier có thể là phần quan trọng nhất

Nếu người dùng bị ảnh hưởng bởi tail, loại bỏ các request chậm khỏi benchmark chỉ vì chúng “không bình thường” sẽ tạo ra kết quả đẹp nhưng không phản ánh production.

### 6.4. Phân biệt lỗi với latency lớn

Request timeout hoặc thất bại không nên tự động bị bỏ khỏi tập đo. Có thể ghi latency tới thời điểm timeout và phân loại outcome riêng. Nếu chỉ tính các request thành công, một phiên bản làm nhiều request timeout có thể trông nhanh hơn giả tạo.

### 6.5. Tail amplification

Khi một request gọi nhiều dependency, xác suất có ít nhất một dependency chậm tăng theo số dependency. Fan-out càng lớn, tail end-to-end càng nhạy với tail của từng nhánh.

## 7. Vì sao latency tail tăng nhanh khi tải cao?

Khi hệ thống tiến gần giới hạn năng lực, một lượng nhỏ biến động về arrival hoặc service time có thể tạo queue dài hơn.

### 7.1. Queueing delay

Nếu công việc đến nhanh hơn tốc độ hoàn tất trong một khoảng thời gian, queue tăng. Khi utilization cao, hệ thống có ít headroom để hấp thụ burst hoặc service-time variance.

### 7.2. Service-time variance

Một số request dài có thể chiếm worker hoặc connection, làm request ngắn khác phải chờ. Variance của service time vì vậy ảnh hưởng tail ngay cả khi mean không đổi.

### 7.3. Head-of-line blocking

Nếu công việc dài đứng trước công việc ngắn trong queue hoặc giữ tài nguyên dùng chung, các request phía sau có thể bị trì hoãn. Tách queue theo class hoặc deadline có thể giảm ảnh hưởng.

### 7.4. Retry và timeout

Khi request chậm, caller có thể retry. Retry tạo thêm tải lên hệ thống vốn đang chậm, khiến tail tiếp tục tăng. Cần backoff, jitter, retry budget và deadline propagation.

### 7.5. Shared dependency

Nhiều service có thể cùng gọi một database hoặc storage. Một dependency chậm sẽ tạo tail ở nhiều nơi; tối ưu riêng một process không nhất thiết giải quyết được bottleneck.

## 8. Sample size và độ tin cậy của percentile

Percentile tail cần đủ quan sát. Một percentile sâu được tính từ rất ít điểm dữ liệu sẽ dao động mạnh và có thể gây hiểu nhầm.

### 8.1. Số quan sát ở phần đuôi

Với N mẫu, p99 chỉ để lại khoảng 1% mẫu ở phía trên ngưỡng. Nếu N = 100, phần tail chỉ tương đương khoảng một quan sát. Nếu N = 10.000, có khoảng 100 quan sát ở 1% tail.

### 8.2. Percentile sâu cần nhiều mẫu hơn

p99.9 chỉ để lại khoảng 0.1% quan sát ở tail. Một benchmark có vài nghìn request không đủ dữ liệu để ước lượng p99.9 ổn định.

### 8.3. Không có một ngưỡng sample size đúng cho mọi trường hợp

Sample cần thiết phụ thuộc độ biến động, độ sâu percentile, độ chính xác mong muốn và mức khác biệt cần phát hiện. Nên báo cáo N cùng percentile và tránh tuyên bố chắc chắn khi tail có quá ít quan sát.

### 8.4. Confidence interval

Confidence interval biểu diễn độ bất định của ước lượng. Có thể dùng bootstrap hoặc phương pháp thống kê phù hợp với phân phối và cách lấy mẫu. Với dữ liệu có tương quan theo thời gian, bootstrap ngẫu nhiên từng request có thể đánh giá thấp uncertainty; cần cân nhắc block/time-window resampling.

### 8.5. So sánh cả phân phối và sample count

Hai kết quả p99 khác nhau nhưng sample size khác xa có thể không đủ cơ sở để kết luận phiên bản nào tốt hơn. Cần xem histogram, confidence interval và các lần chạy lặp lại.

## 9. Histogram và summary/quantile

Histogram và summary đều giúp mô tả phân phối nhưng lưu thông tin khác nhau.

| Dạng dữ liệu | Nội dung | Khả năng tổng hợp |
| --- | --- | --- |
| Raw samples | Từng quan sát latency | Có thể tính lại thống kê nếu giữ đủ dữ liệu |
| Histogram | Số lượng quan sát theo bucket | Có thể cộng bucket tương thích rồi tính quantile xấp xỉ |
| Summary | Quantile đã tính tại nơi thu thập cùng count/sum | Các quantile thường không thể gộp chính xác |
| Precomputed percentile | Một giá trị percentile đã tính | Mất phần lớn thông tin phân phối |

### 9.1. Histogram

Histogram chia miền latency thành các bucket và đếm số quan sát rơi vào từng bucket. Bucket càng phù hợp với vùng cần quan sát, ước lượng quantile càng hữu ích.

### 9.2. Cumulative histogram

Một số hệ thống lưu bucket dạng cumulative: bucket tại ngưỡng X đếm mọi quan sát có latency nhỏ hơn hoặc bằng X. Khi tổng hợp, cần tuân theo semantics của hệ thống để tránh cộng lặp sai.

### 9.3. Bucket resolution

Bucket quá rộng ở vùng tail làm p99 bị xấp xỉ thô. Bucket quá dày làm tăng storage/cardinality và chi phí telemetry. Thiết kế bucket quanh SLO và vùng latency cần phân biệt.

### 9.4. Summary

Summary thường tính quantile tại process/instance và gửi các giá trị đã tính. Có thể tiện cho dashboard cục bộ, nhưng không thể lấy trung bình p99 của các instance để tạo p99 toàn cụm.

### 9.5. Raw samples

Raw samples giữ nhiều thông tin nhất nhưng có chi phí lưu trữ, xử lý và bảo mật cao. Có thể dùng sampling hoặc giữ dữ liệu chi tiết trong khoảng thời gian ngắn phục vụ điều tra.

## 10. Vì sao không được lấy trung bình percentile?

Percentile là vị trí trong phân phối, không phải một lượng có tính cộng tuyến tính.

Ví dụ:

| Instance | Request count | p99 |
| --- | ---: | ---: |
| A | 99.000 | 100 ms |
| B | 1.000 | 2.000 ms |

Trung bình đơn giản của hai p99 là 1.050 ms, nhưng đó không phải p99 của toàn bộ 100.000 request. Phân phối tổng hợp phải được xây từ dữ liệu hoặc histogram tương thích của cả hai instance.

### 10.1. Cần trọng số cũng chưa đủ

Trung bình có trọng số của percentile vẫn không tái tạo percentile của hợp phân phối. Trọng số request count không sửa được vấn đề này.

### 10.2. Gộp histogram

Nếu bucket boundaries và semantics giống nhau, có thể cộng count của từng bucket giữa instance rồi tính percentile xấp xỉ trên histogram tổng hợp.

### 10.3. Gộp raw samples

Nếu có toàn bộ sample và cùng định nghĩa đo, có thể gộp các mẫu rồi tính lại percentile theo một thuật toán thống nhất.

### 10.4. Không gộp histogram khác ranh giới tùy tiện

Nếu bucket boundaries hoặc đơn vị khác nhau, cần chuyển đổi có kiểm soát hoặc dùng cách tổng hợp phù hợp. Không coi bucket cùng index là cùng ngưỡng nếu cấu hình khác.

## 11. Coordinated omission trong benchmark

Coordinated omission xảy ra khi cách phát request khiến benchmark bỏ qua những khoảng thời gian mà hệ thống đang chậm, làm latency được báo cáo tốt hơn trải nghiệm thực.

### 11.1. Closed-loop load generator

Trong mô hình closed-loop, client gửi request tiếp theo sau khi request trước hoàn tất. Khi server chậm, tốc độ gửi tự giảm. Khoảng thời gian lẽ ra có request mới đến trong lúc server bị nghẽn không được đo đầy đủ.

### 11.2. Ví dụ

Một generator muốn gửi 100 request/giây nhưng chỉ gửi request mới sau khi response trước về. Khi server dừng 2 giây, generator cũng ngừng gửi; sau khi server hồi phục, mẫu có thể không chứa các request lẽ ra đã xếp hàng trong 2 giây đó.

### 11.3. Open-loop load

Open-loop phát request theo lịch arrival độc lập với thời điểm response trước hoàn tất. Nó giúp quan sát queueing và latency dưới offered load cố định, nhưng cần giới hạn backlog và xử lý generator overload.

### 11.4. Coordinated omission correction

Một số công cụ có thể hiệu chỉnh latency dựa trên expected arrival interval. Hiệu chỉnh hữu ích khi giả định phù hợp, nhưng không thay thế việc chọn workload model đúng.

### 11.5. Báo cáo load model

Benchmark nên ghi rõ closed-loop hay open-loop, arrival schedule, concurrency, pacing, timeout và cách xử lý request bị bỏ lỡ. Nếu không, hai kết quả cùng p99 có thể được tạo từ workload rất khác nhau.

## 12. Workload model và cách phát tải

Mô hình tải quyết định những gì benchmark đang đo.

### 12.1. Fixed concurrency

Giữ số request đồng thời cố định. Phù hợp để nghiên cứu behavior theo concurrency, nhưng arrival rate thay đổi theo response time.

### 12.2. Fixed arrival rate

Phát request theo tốc độ đến định trước. Phù hợp để xem hệ thống đáp ứng một offered load ổn định ra sao, nhưng queue có thể tăng nếu capacity không đủ.

### 12.3. Burst workload

Tạo burst trong thời gian ngắn để kiểm tra headroom, queue capacity, backpressure và khả năng phục hồi.

### 12.4. Steady-state workload

Giữ tải tương đối ổn định đủ lâu để đo behavior sau warm-up và sau khi transient giảm.

### 12.5. Mixed workload

Kết hợp request có kích thước, đường xử lý và tần suất khác nhau để mô phỏng production. Cần ghi tỷ lệ từng class.

### 12.6. Open-loop không tự động tốt hơn

Open-loop hữu ích để kiểm soát arrival rate nhưng generator phải đủ năng lực, đồng hồ phải ổn định và backlog cần được giới hạn. Nếu generator không phát đúng lịch, benchmark cũng sai.

## 13. Warm-up, cold start và steady state

Kết quả lần chạy đầu có thể khác các lần tiếp theo vì runtime và hệ thống cần thời gian chuẩn bị.

### 13.1. Warm-up

Warm-up có thể bao gồm nạp module, tạo connection pool, cache population, JIT compilation, adaptive optimization, page cache và autoscaling. Thời gian này có thể là một phần trải nghiệm production sau restart.

### 13.2. Cold start

Cold-start latency đo thời gian từ môi trường chưa sẵn sàng tới khi workload có thể phục vụ. Đây là chỉ số riêng, không nên trộn với steady-state latency nếu mục tiêu benchmark khác nhau.

### 13.3. Steady state

Steady state là giai đoạn mà các metric chính tương đối ổn định trong điều kiện tải và cấu hình đã chọn. Không nên xác định chỉ bằng một khoảng thời gian cố định nếu hệ thống chưa hội tụ.

### 13.4. Warm-up quá ngắn

Nếu đo khi cache hoặc connection pool chưa ổn định, kết quả có thể phản ánh startup transient hơn là hiệu năng ổn định.

### 13.5. Warm-up quá dài

Nếu chỉ đo sau thời gian dài, có thể bỏ qua vấn đề cold start hoặc leak chỉ xuất hiện sau một chu kỳ workload cụ thể. Nên đo riêng startup, warm-up và steady state khi chúng đều quan trọng.

## 14. Biến động giữa các lần chạy

Hai lần chạy cùng benchmark có thể cho kết quả khác nhau dù code không đổi.

Nguồn biến động:

- CPU frequency, thermal throttling và power management.
- Noisy neighbor hoặc workload khác trên host.
- Background I/O, backup, antivirus hoặc scheduled task.
- Cache state và filesystem page cache.
- Network path, congestion và remote dependency.
- Autoscaling, load balancing và placement.
- Randomized input, request order và data locality.
- Garbage collection, memory reclaim và scheduler behavior.
- Benchmark generator bị giới hạn CPU/network.

### 14.1. Biến động là một phần của kết quả

Không nên chỉ chọn lần chạy nhanh nhất. Cần báo cáo số lần chạy, phân phối giữa các lần chạy và mức độ biến động.

### 14.2. Lặp lại độc lập

Chạy nhiều lần với reset state hoặc điều kiện được xác định. Nếu cache state cần giữ lại để mô phỏng production, hãy áp dụng cùng cách cho mọi phiên bản.

### 14.3. Randomize thứ tự thử

Nếu so sánh A và B, chạy theo thứ tự ngẫu nhiên hoặc xen kẽ để giảm ảnh hưởng drift của nhiệt độ, tải host và thời gian.

### 14.4. Paired comparison

Có thể chạy A và B trên cùng host/điều kiện trong các cặp gần nhau rồi so sánh chênh lệch từng cặp. Cách này giúp giảm một phần nhiễu chung nhưng vẫn cần nhiều lần lặp.

### 14.5. Báo cáo median của run và spread

Có thể báo median p99 giữa các lần chạy cùng range/min-max hoặc interval phù hợp. Cần phân biệt percentile trong một run với percentile của các kết quả run-level.

## 15. Statistical significance và practical significance

Một khác biệt nhỏ trong kết quả đo không tự động có ý nghĩa.

### 15.1. Statistical significance

Statistical significance xem khác biệt quan sát có thể được giải thích bởi biến động lấy mẫu hay không, theo một mô hình và ngưỡng đã chọn.

### 15.2. Practical significance

Practical significance hỏi khác biệt có đủ lớn để ảnh hưởng người dùng, chi phí, capacity hoặc SLO không. Một cải thiện 1% có thể quan trọng ở quy mô lớn nhưng không đáng kể trong một workload nhỏ.

### 15.3. Confidence interval

So sánh interval của metric giữa các lần chạy có thể giúp hiểu uncertainty. Không nên kết luận chỉ dựa trên việc hai interval có chồng lấp hay không mà bỏ qua thiết kế thống kê và phụ thuộc dữ liệu.

### 15.4. Effect size

Ghi cả mức thay đổi tuyệt đối và tương đối. p99 giảm từ 2.0 s xuống 1.8 s là giảm 200 ms, tương đương 10%; hai cách diễn đạt giúp đánh giá impact.

### 15.5. Tránh p-hacking

Không thử nhiều cách cắt dữ liệu rồi chỉ báo cách cho kết quả đẹp. Xác định metric chính, workload, exclusion rule và số lần chạy trước khi benchmark.

## 16. Các cách làm sai khi so sánh benchmark

Một kết quả benchmark có thể sai lệch nếu:

- So sánh p99 với mean.
- Dùng đơn vị hoặc ranh giới latency khác nhau.
- Chạy một phiên bản khi host rảnh, phiên bản kia khi host bận.
- Dùng sample size quá nhỏ cho p99.9.
- Chỉ giữ lần chạy nhanh nhất.
- Bỏ request timeout hoặc error khỏi dữ liệu.
- Không kiểm tra load generator có phát đủ tải không.
- Dùng closed-loop nhưng diễn giải như fixed arrival rate.
- Không warm-up hoặc warm-up không đồng nhất.
- Thay đồng thời nhiều cấu hình giữa hai lần chạy.
- Gộp percentile của các instance bằng trung bình.
- Đổi histogram bucket nhưng vẫn so sánh như cùng phép đo.

### 16.1. So sánh apples-to-apples

Giữ cùng hardware class, OS, runtime, dependency, input distribution, cache policy, concurrency và arrival model nếu mục tiêu là cô lập tác động của một thay đổi.

### 16.2. Ghi rõ khác biệt có chủ ý

Nếu mục tiêu là so sánh cấu hình thực tế, có thể khác resource limit hoặc instance count; cần ghi rõ vì kết quả phản ánh cả thay đổi đó.

### 16.3. Tách benchmark micro và system-level

Microbenchmark đo một operation cô lập. System benchmark đo toàn pipeline với queue, I/O và dependency. Kết quả micro không tự dự báo end-to-end latency.

## 17. Percentile trong hệ thống phân tán

Latency end-to-end thường gồm nhiều span và nhiều thành phần chạy song song hoặc tuần tự.

### 17.1. Percentile không cộng được

Không thể cộng p99 của service A và p99 của service B để suy ra p99 của request đi qua A rồi B. Các percentile có thể đến từ request khác nhau và phân phối có tương quan.

### 17.2. Critical path

Với các nhánh chạy song song, thời gian hoàn tất thường bị chi phối bởi nhánh chậm nhất trên critical path. Trace giúp xác định nhánh nào quyết định response time.

### 17.3. Fan-out

Nếu một request gọi nhiều dependency, xác suất ít nhất một nhánh chậm có thể tăng. Cần xem latency theo request ID và trace thay vì chỉ so từng service percentile riêng.

### 17.4. Clock skew

Timestamp từ nhiều host có thể lệch. Đo duration trong cùng process nên dùng monotonic clock; distributed tracing cần đồng bộ clock và diễn giải span theo quan hệ parent/child cùng duration.

### 17.5. Sampling

Trace sampling có thể bỏ lỡ request hiếm nhưng rất chậm. Tail-based sampling hoặc giữ lại trace có latency/error cao có thể cải thiện khả năng điều tra, nhưng cần kiểm soát chi phí và privacy.

## 18. Histogram design và cách chọn bucket

Bucket boundaries quyết định độ chi tiết của quantile ước lượng từ histogram.

### 18.1. Bucket tuyến tính

Bucket có khoảng cách bằng nhau dễ hiểu trong một vùng latency hẹp, nhưng có thể cần nhiều bucket nếu dải latency rộng.

### 18.2. Bucket theo cấp số nhân

Bucket tăng theo tỷ lệ có thể bao phủ dải latency rộng với số bucket vừa phải. Độ phân giải tuyệt đối ở tail lớn hơn.

### 18.3. Bucket quanh SLO

Nên có bucket đủ chi tiết quanh ngưỡng latency mà người dùng hoặc SLO quan tâm. Nếu SLO là 300 ms nhưng bucket nhảy từ 250 lên 500 ms, ước lượng tại vùng đó sẽ thô.

### 18.4. Bucket overflow

Phải biết cách histogram xử lý latency vượt bucket lớn nhất. Nếu mọi giá trị rất chậm bị gom vào một bucket overflow, không thể biết tail sâu hơn từ histogram đó.

### 18.5. Consistent schema

Các instance cần dùng cùng bucket schema để tổng hợp chính xác. Khi đổi schema, dashboard nên phân biệt metric version hoặc xử lý migration có chủ đích.

## 19. Các thống kê bổ sung ngoài percentile

Percentile không mô tả mọi khía cạnh của hiệu năng.

- **Count:** số quan sát trong cửa sổ.
- **Sum:** tổng thời gian latency của các quan sát.
- **Mean:** latency trung bình.
- **Standard deviation:** mức phân tán quanh mean, hữu ích với một số phân phối.
- **Median absolute deviation:** thước đo phân tán bền vững hơn với outlier.
- **Maximum:** giá trị lớn nhất trong mẫu.
- **Error rate:** tỷ lệ operation thất bại.
- **Timeout rate:** tỷ lệ vượt deadline hoặc timeout.
- **Throughput:** số operation hoàn tất mỗi giây.
- **Queue age:** tuổi của công việc đang chờ lâu nhất hoặc phân phối tuổi queue.

### 19.1. Count là điều kiện để diễn giải

Một p99 đi kèm count thấp cần được xem là ước lượng yếu. Dashboard nên hiển thị sample count cùng percentile.

### 19.2. Error rate phải đi cùng latency

Nếu request chậm bị timeout, latency của request thành công có thể giảm vì các request khó đã bị loại. Xem error/timeout rate cùng latency.

### 19.3. Throughput và latency có quan hệ

Tăng concurrency có thể tăng throughput tới một điểm, sau đó queue và contention làm latency tăng mạnh. Đo cả hai để tìm vùng vận hành phù hợp.

## 20. Percentile và SLO

Service Level Objective (SLO) xác định mục tiêu chất lượng dịch vụ trong một cửa sổ đo.

Ví dụ:

~~~text
Trong cửa sổ 30 ngày:
    99% request hợp lệ hoàn tất trong <= 300 ms
    Error rate < 0.1%
~~~

Đây là ví dụ minh họa, không phải ngưỡng chung cho mọi hệ thống.

### 20.1. SLO cần định nghĩa request population

Phải xác định request nào được tính, request nào loại trừ, mốc bắt đầu/kết thúc, timeout và cách tính lỗi. Nếu không, percentile không có ý nghĩa vận hành ổn định.

### 20.2. Percentile và good-event ratio

SLO dạng latency có thể được biểu diễn bằng tỷ lệ request hoàn tất dưới một ngưỡng. Điều này thường trực tiếp hơn việc chỉ nhìn p99 trong một cửa sổ nhỏ.

### 20.3. Error budget

Error budget là phần vi phạm SLO được cho phép trong cửa sổ. Khi budget tiêu thụ nhanh, cần ưu tiên reliability và giảm thay đổi rủi ro.

### 20.4. Tail không thay thế error rate

Request có thể thất bại nhanh, không có latency cao. SLO nên xem cả latency và availability/error theo contract.

### 20.5. Cửa sổ thời gian

Percentile theo 1 phút có thể dao động mạnh khi traffic thấp. SLO dài hạn và alert ngắn hạn cần cửa sổ phù hợp với request volume và mục tiêu phát hiện.

## 21. Alerting cho tail latency

Alert nên phát hiện tác động người dùng mà không tạo quá nhiều false positive.

### 21.1. Alert theo ngưỡng

Ví dụ, p99 vượt một ngưỡng trong nhiều cửa sổ liên tiếp. Cần kết hợp minimum request count để tránh cảnh báo từ vài sample.

### 21.2. Alert theo SLO burn rate

Theo dõi tốc độ tiêu thụ error budget có thể phát hiện vi phạm nghiêm trọng nhanh hơn một percentile đơn lẻ.

### 21.3. Alert theo xu hướng

Latency tail tăng liên tục, queue age tăng và throughput giảm có thể báo hiệu overload trước khi timeout tăng mạnh.

### 21.4. Phân nhóm alert

Alert theo operation, region, tenant class hoặc dependency có thể khoanh vùng tốt hơn. Tránh label có cardinality quá cao như request ID.

### 21.5. Alert cần có hành động

Alert nên dẫn tới dashboard hoặc runbook có latency distribution, count, error rate, queue, resource usage và trace mẫu. Một cảnh báo chỉ ghi “p99 high” thường chưa đủ để điều tra.

## 22. Quy trình benchmark có thể tái lập

Một quy trình benchmark có kiểm soát:

1. Xác định câu hỏi và metric chính cần so sánh.
2. Định nghĩa ranh giới latency và outcome được tính.
3. Chọn workload model, input mix và offered load.
4. Ghi cấu hình phần cứng, OS, runtime, dependency và resource limits.
5. Kiểm tra benchmark generator không phải bottleneck.
6. Chuẩn bị dữ liệu và trạng thái cache theo kịch bản.
7. Chạy warm-up hoặc đo cold start riêng.
8. Chạy workload đủ lâu và thu sample count phù hợp.
9. Lặp lại nhiều run, randomize thứ tự khi so sánh phiên bản.
10. Lưu raw samples hoặc histogram cùng schema và metadata.
11. Báo cáo mean, p50, p95, p99, count, throughput và error rate.
12. Đánh giá uncertainty, run-to-run variation và practical impact.
13. Lưu artifact/configuration/command để tái lập.

### 22.1. Chốt metric chính trước

Nếu benchmark có quá nhiều metric chính, người phân tích có thể chọn kết quả thuận mắt sau khi chạy. Xác định trước metric primary và metric guardrail.

### 22.2. Kiểm tra load generator

Đo CPU, memory, network và request scheduling của generator. Nếu generator không gửi đủ offered load, server có thể trông nhanh hơn thực tế.

### 22.3. Ghi workload mix

Ghi payload size, operation type, cache hit ratio, read/write mix, connection reuse và dependency behavior.

### 22.4. Lưu dữ liệu gốc

Giữ histogram hoặc raw samples để có thể tính lại percentile khi thay estimator hoặc cần phân tích một khoảng thời gian.

### 22.5. Báo cáo giới hạn

Ghi rõ số lần chạy, sample count, percentile method, bucket schema, warm-up, exclusion rule và môi trường. Người đọc cần biết kết quả áp dụng trong điều kiện nào.

## 23. So sánh hai phiên bản

Khi đánh giá thay đổi A và B, cần tách tác động của phiên bản khỏi nhiễu môi trường.

### 23.1. Giữ điều kiện tương đương

Dùng cùng workload, input, target platform, resource limit, dependency và load model nếu mục tiêu là đo riêng tác động của code change.

### 23.2. Xen kẽ hoặc randomize

Không luôn chạy A trước B nếu host có xu hướng nóng lên hoặc tải nền thay đổi theo thời gian. Xen kẽ thứ tự giúp giảm bias thời gian.

### 23.3. So sánh nhiều percentile

Một thay đổi có thể cải thiện p50 nhưng làm p99 xấu hơn. Đặt guardrail để phát hiện regression ở tail hoặc error rate.

### 23.4. Xem histogram difference

Hai phiên bản có thể cùng p99 nhưng một phiên bản có phân phối hai đỉnh hoặc outlier nhiều hơn. Histogram giúp thấy thay đổi mà một vài percentile không thể hiện.

### 23.5. Kết luận theo effect và uncertainty

Báo mức thay đổi tuyệt đối/tương đối, độ biến động giữa run và confidence interval nếu có. Nếu uncertainty lớn hơn effect, kết luận cần thận trọng hoặc benchmark thêm.

## 24. Ví dụ: mean tốt hơn nhưng p99 xấu hơn

Giả sử phiên bản B giảm thời gian xử lý thông thường nhờ cache nhưng đôi khi tạo cache refresh đồng bộ làm nhiều request chờ.

| Metric | Phiên bản A | Phiên bản B |
| --- | ---: | ---: |
| Mean | 110 ms | 85 ms |
| p50 | 90 ms | 55 ms |
| p95 | 180 ms | 240 ms |
| p99 | 260 ms | 1.2 s |

### 24.1. Diễn giải

B nhanh hơn ở phần lớn request nhưng có tail tệ hơn. Mean và p50 không đủ để kết luận B tốt hơn cho mọi trải nghiệm.

### 24.2. Bằng chứng cần tìm

Phân nhóm request theo cache hit/miss, xem trace quanh thời điểm refresh, lock wait, queue age và số request bị ảnh hưởng cùng lúc.

### 24.3. Hướng cải thiện

Có thể làm refresh nền, single-flight có giới hạn, stale-while-revalidate hoặc chia cache shard tùy semantics. Sau sửa, benchmark lại cả throughput, p50 và tail.

## 25. Ví dụ: p99 dao động giữa các lần chạy

Một benchmark cùng artifact cho p99 lần lượt 400 ms, 900 ms, 450 ms và 1.1 s.

### 25.1. Không chọn lần nhanh nhất

Các kết quả cho thấy phép đo hoặc hệ thống có biến động đáng kể. Chỉ báo cáo 400 ms sẽ che giấu độ bất ổn.

### 25.2. Kiểm tra môi trường

Đối chiếu CPU throttling, host contention, network, cache state, dependency latency, autoscaling và benchmark generator.

### 25.3. Tăng khả năng tái lập

Giữ cùng workload, randomize run order, warm-up nhất quán, kiểm soát tải nền và tăng số lần chạy.

### 25.4. Báo cáo run-level distribution

Báo median p99 giữa các run và spread, đồng thời giữ percentile trong từng run. Hai lớp thống kê này trả lời hai câu hỏi khác nhau.

## 26. Ví dụ: percentile tổng cụm bị tính sai

Ba instance có p99 khác nhau. Dashboard lấy trung bình ba giá trị p99 và gọi đó là p99 toàn dịch vụ.

### 26.1. Vấn đề

Instance có request count khác nhau và phân phối khác nhau. Trung bình percentile không tạo ra quantile của toàn bộ request.

### 26.2. Cách đúng

Tổng hợp histogram có cùng bucket boundaries hoặc dữ liệu raw samples rồi tính percentile lại. Nếu chỉ có summary quantile, không thể khôi phục chính xác phân phối tổng.

### 26.3. Kiểm tra thêm

Đảm bảo các instance dùng cùng đơn vị, ranh giới latency, cửa sổ thời gian và outcome policy.

## 27. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Mean latency đại diện cho mọi request.”**  
Mean có thể che giấu tail và phân phối nhiều đỉnh.

**Nhầm lẫn 2 — “p99 là latency của request chậm nhất.”**  
p99 là ngưỡng mà khoảng 99% quan sát không vượt qua; maximum là giá trị lớn nhất trong mẫu.

**Nhầm lẫn 3 — “p99 thấp hơn luôn có nghĩa hệ thống tốt hơn.”**  
Cần xem sample count, error rate, workload, SLO và các percentile khác.

**Nhầm lẫn 4 — “Lấy trung bình p99 của các instance ra p99 toàn cụm.”**  
Quantile không thể gộp bằng trung bình; cần histogram hoặc raw samples tương thích.

**Nhầm lẫn 5 — “100 request đủ để đo p99 ổn định.”**  
Ở p99 chỉ có khoảng một quan sát trong phần tail; uncertainty rất lớn.

**Nhầm lẫn 6 — “Bỏ request timeout khỏi benchmark để đo latency thành công.”**  
Làm vậy có thể khiến hệ thống tệ hơn trông nhanh hơn. Outcome và timeout phải được báo riêng, có policy rõ.

**Nhầm lẫn 7 — “Closed-loop benchmark mô phỏng mọi traffic.”**  
Closed-loop giảm offered load khi server chậm và có thể che coordinated omission.

**Nhầm lẫn 8 — “Một lần chạy nhanh chứng minh tối ưu.”**  
Run-to-run variation, cache, thermal và noisy neighbor có thể tạo kết quả may mắn.

**Nhầm lẫn 9 — “Warm-up luôn phải bỏ.”**  
Cold start có thể là trải nghiệm quan trọng. Đo riêng cold-start và steady-state.

**Nhầm lẫn 10 — “Percentile của từng service cộng lại thành percentile end-to-end.”**  
Phân phối và quan hệ tương quan giữa span không cho phép cộng percentile đơn giản.

**Nhầm lẫn 11 — “Histogram bucket nào cũng cộng được.”**  
Chỉ tổng hợp trực tiếp khi boundaries, đơn vị và semantics tương thích.

**Nhầm lẫn 12 — “Nhiều chữ số thập phân nghĩa là phép đo chính xác.”**  
Sample uncertainty, bucket resolution và timer precision giới hạn độ chính xác thật.

## 28. Tự kiểm tra kiến thức

### Tình huống A: mean và tail

Phiên bản B có mean thấp hơn nhưng p99 cao gấp bốn lần A. Có thể kết luận B nhanh hơn không?

**Gợi ý:** B nhanh hơn ở một phần phân phối nhưng tail xấu hơn. Cần xem workload class, SLO, error rate và nguyên nhân outlier.

### Tình huống B: sample size

Benchmark có 200 request và báo p99.9. Kết quả có đáng tin không?

**Gợi ý:** rất yếu vì phần tail 0.1% nhỏ hơn một quan sát kỳ vọng. Cần nhiều sample hơn và báo uncertainty.

### Tình huống C: aggregate percentile

Ba instance có p99 lần lượt 100, 200 và 900 ms. Lấy trung bình có ra p99 cụm không?

**Gợi ý:** không. Cần gộp histogram cùng schema hoặc raw samples.

### Tình huống D: coordinated omission

Generator chỉ gửi request mới sau khi response trước hoàn tất. Server pause 2 giây, generator cũng ngừng phát. Vấn đề gì có thể xảy ra?

**Gợi ý:** các request lẽ ra đến trong thời gian pause không được ghi nhận đầy đủ, khiến latency tail bị đánh giá thấp.

### Tình huống E: run-to-run variation

Cùng binary cho p99 khác nhau lớn giữa các run. Nên kiểm tra gì?

**Gợi ý:** host contention, thermal/throttling, cache state, network, dependency, generator, workload và warm-up.

### Tình huống F: histogram và summary

Có p99 summary của từng instance nhưng không có histogram hoặc raw sample. Có thể tính chính xác p99 toàn cụm không?

**Gợi ý:** thường không. Quantile summary riêng không giữ đủ thông tin để tái tạo phân phối hợp.

### Tình huống G: request timeout

Phiên bản mới có p99 thấp hơn vì nhiều request chậm bị timeout sớm. Có thể coi là cải thiện không?

**Gợi ý:** không nếu chỉ nhìn latency thành công. Phải xem timeout/error rate và outcome theo contract.

### Tình huống H: cold start

Phiên bản mới steady-state nhanh hơn nhưng startup chậm hơn. Nên báo cáo thế nào?

**Gợi ý:** tách cold-start latency khỏi steady-state distribution và đánh giá theo nhu cầu triển khai thực tế.

## 29. Ghi nhớ cốt lõi

**Latency là một phân phối. Percentile giúp nhìn các vùng khác nhau của phân phối, nhưng chỉ có ý nghĩa khi định nghĩa đo, sample size và cách tổng hợp rõ ràng.**

- Mean mô tả mức trung bình; median/p50 mô tả điểm giữa; p95/p99/p99.9 mô tả các vùng tail khác nhau.
- Tail latency và outlier có thể ảnh hưởng lớn tới trải nghiệm, dù phần lớn request nhanh.
- Percentile phụ thuộc thuật toán ước lượng và sample size; cần ghi count và uncertainty.
- Histogram giữ thông tin phân phối để tổng hợp; summary quantile thường không thể gộp chính xác.
- Không lấy trung bình percentile giữa instance hoặc cộng percentile của các dependency để suy ra percentile end-to-end.
- Coordinated omission có thể làm benchmark closed-loop đánh giá thấp latency trong lúc hệ thống bị pause hoặc nghẽn.
- Workload model, offered load, concurrency, warm-up, cache và generator ảnh hưởng kết quả.
- Biến động giữa các lần chạy là một phần của phép đo; cần lặp lại, kiểm soát môi trường và báo cáo spread.
- Statistical significance và practical significance là hai câu hỏi khác nhau.
- So sánh cần cùng ranh giới, workload, đơn vị, outcome policy và histogram schema.
- Percentile nên được đọc cùng throughput, error rate, timeout, queue age và SLO.
- Cold start và steady state cần đo riêng nếu cả hai quan trọng.

Đo hiệu năng đáng tin cậy không phải là tìm một con số đẹp nhất, mà là hiểu **phân phối latency, độ bất định của phép đo và điều kiện tạo ra kết quả**. Đây là nguyên tắc chung của runtime chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
