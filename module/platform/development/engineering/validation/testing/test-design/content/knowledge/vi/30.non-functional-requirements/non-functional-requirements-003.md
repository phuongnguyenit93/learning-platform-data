# Chọn ngưỡng, thời lượng và môi trường đo theo mục tiêu

## Mục tiêu

Một kết quả kiểm thử phi chức năng chỉ có ý nghĩa khi nhóm biết mình đang đo điều gì, điều kiện nào được xem là đạt và phép đo đại diện cho môi trường sử dụng thực tế đến đâu. Cùng một hệ thống có thể đạt độ trễ trung vị nhưng vẫn chậm với nhóm request ở đuôi phân phối; có thể xử lý tốt tải ngắn nhưng suy giảm sau nhiều giờ; hoặc đạt throughput trong máy phát tải mạnh nhưng thất bại khi chạy trên hạ tầng production.

Ba quyết định cần được thiết kế cùng nhau:

1. **Ngưỡng đo:** giá trị nào phân biệt đạt và không đạt, áp dụng cho metric nào và tại mức tải nào.
2. **Thời lượng đo:** cần warm-up, đo steady state, quan sát suy giảm hay kiểm tra phục hồi trong bao lâu.
3. **Môi trường đo:** cấu hình phần cứng, phần mềm, dữ liệu, mạng, dependency và tải nền nào đủ phù hợp với mục tiêu.

Chọn sai một trong ba yếu tố có thể tạo kết luận sai dù công cụ đo hoạt động chính xác. Ví dụ, ngưỡng latency không có tải đi kèm không thể diễn giải đầy đủ; thời lượng quá ngắn không phát hiện memory leak; môi trường nhỏ hơn production có thể làm thay đổi điểm nghẽn. Vì vậy, mỗi test case cần nêu rõ mục tiêu, workload, metric, ngưỡng, thời lượng, môi trường và quy tắc kết luận.

Trong phạm vi VALIDATION_TESTING_TEST_DESIGN, bài học này hướng dẫn biến yêu cầu phi chức năng thành tiêu chí đo được; chọn percentile, throughput, error rate và resource metric; thiết kế thời lượng cho benchmark, load, stress, spike, soak và capacity test; chọn môi trường đại diện; kiểm soát nhiễu và độ tin cậy của phép đo; cùng ví dụ và mẫu truy vết để kết quả có thể lặp lại và giải thích được.

## 1. Bắt đầu từ mục tiêu chất lượng

Không chọn ngưỡng trước khi xác định mục tiêu. Một metric có thể phù hợp với mục tiêu này nhưng không đủ để trả lời mục tiêu khác.

### 1.1. Phân biệt mục tiêu, metric và ngưỡng

- **Mục tiêu:** điều người dùng hoặc hệ thống cần đạt, ví dụ trang tìm kiếm phản hồi nhanh trong giờ cao điểm.
- **Metric:** đại lượng được quan sát, ví dụ p95 latency của request tìm kiếm.
- **Ngưỡng:** điều kiện chấp nhận, ví dụ p95 không vượt 500 ms ở mức 300 request/giây.
- **Điều kiện đo:** workload, môi trường, dữ liệu, thời lượng và cách thu thập.
- **Quy tắc kết luận:** cách xử lý mẫu thiếu, lỗi đo, warm-up, khoảng tin cậy và vi phạm ngưỡng.

Một câu như “hệ thống phải nhanh” chưa phải tiêu chí kiểm thử. Một câu có thể đo là: “Ở mức 300 request/giây với phân bố truy vấn đại diện, p95 thời gian phản hồi của endpoint tìm kiếm không vượt 500 ms trong giai đoạn steady state 20 phút, error rate dưới 0,5%.”

Các con số trong ví dụ chỉ minh họa cách viết. Ngưỡng thực tế phải lấy từ yêu cầu, SLO, dữ liệu production hoặc quyết định của chủ sở hữu sản phẩm.

### 1.2. Xác định ai cần kết quả đo

Ngưỡng có thể phục vụ nhiều quyết định:

- Product owner xác nhận trải nghiệm người dùng.
- SRE đánh giá SLO, error budget và khả năng vận hành.
- Engineering xác nhận một thay đổi không làm suy giảm hiệu năng.
- Security đánh giá giới hạn chống lạm dụng hoặc thời gian phản ứng.
- Capacity planning dự đoán quy mô hạ tầng.
- Release owner quyết định có đủ điều kiện phát hành hay không.

Mỗi quyết định cần metric và mức bằng chứng khác nhau. Benchmark nội bộ có thể phát hiện regression tương đối; release gate thường cần điều kiện tải, môi trường và độ tin cậy rõ hơn.

### 1.3. Phân biệt target, limit và alert threshold

- **Target:** mục tiêu chất lượng cần đạt.
- **Limit:** giới hạn cứng mà vượt qua có thể gây lỗi hoặc vi phạm contract.
- **Alert threshold:** mức kích hoạt cảnh báo vận hành.
- **Test pass threshold:** quy tắc dùng để kết luận một lần kiểm thử.

Các giá trị này có thể khác nhau. Alert threshold có thể được đặt sớm hơn giới hạn cứng để đội vận hành có thời gian xử lý. Test pass threshold có thể dùng margin để tính đến độ nhiễu đo.

## 2. Chuyển yêu cầu phi chức năng thành tiêu chí đo được

Một yêu cầu đo được phải mô tả đối tượng, điều kiện, metric, ngưỡng và khoảng thời gian.

### 2.1. Cấu trúc câu yêu cầu

Có thể dùng cấu trúc:

~~~text
Trong [điều kiện workload và môi trường],
[đối tượng/hành trình] phải đạt [metric] <= [threshold]
trong [measurement window], với [điều kiện phụ].
~~~

Ví dụ:

~~~text
Trong môi trường staging có cấu hình tương đương production,
API tạo đơn phải giữ p95 latency <= 700 ms ở tải 120 request/giây,
error rate < 0.2% trong 15 phút steady state.
~~~

### 2.2. Các trường cần làm rõ

- Thành phần hoặc hành trình được đo.
- Loại request hoặc nhóm người dùng.
- Tải đồng thời, arrival rate hoặc throughput mục tiêu.
- Metric và đơn vị.
- Ngưỡng, toán tử so sánh và biên có bao gồm hay không.
- Thời gian warm-up và measurement window.
- Môi trường, cấu hình và dependency.
- Dữ liệu đầu vào và phân bố kích thước.
- Điều kiện lỗi, retry và timeout.
- Cách loại bỏ hoặc xử lý outlier.
- Số lần chạy và quy tắc tổng hợp.

### 2.3. Không dùng một ngưỡng cho mọi nhóm request

API đọc cache, truy vấn báo cáo lớn và tạo giao dịch có chi phí khác nhau. Nếu gộp chúng vào một metric tổng, nhóm request chậm có thể bị che bởi số lượng request nhanh.

Phân nhóm theo hành trình, endpoint, kích thước payload, tenant, loại truy vấn hoặc mức ưu tiên. Ngưỡng phải gắn với nhóm có ý nghĩa nghiệp vụ.

### 2.4. Định nghĩa chính xác điểm bắt đầu và kết thúc

Latency có thể được đo từ lúc:

- Client bắt đầu gửi request.
- Gateway nhận đủ request.
- Application bắt đầu xử lý.
- Database query bắt đầu.

Điểm kết thúc cũng có thể là lúc server gửi byte đầu tiên, gửi byte cuối cùng hoặc client nhận và parse response. Những cách đo này không tương đương.

Ghi rõ measurement boundary để so sánh giữa công cụ, môi trường và phiên bản.

## 3. Chọn metric phù hợp với mục tiêu

Không có một metric đơn lẻ đại diện cho chất lượng phi chức năng.

### 3.1. Latency

Latency là thời gian một operation hoàn tất theo boundary đã chọn. Với trải nghiệm người dùng, có thể cần đo end-to-end latency. Với chẩn đoán, đo riêng gateway, application, database và dependency.

Phải ghi đơn vị, điểm bắt đầu/kết thúc và cách xử lý timeout. Request timeout không nên bị loại khỏi thống kê latency như thể nó chưa từng xảy ra.

### 3.2. Percentile

Percentile mô tả phân vị của phân phối latency:

- p50 là trung vị.
- p90 là mức mà 90% mẫu không vượt qua.
- p95 là mức mà 95% mẫu không vượt qua.
- p99 phản ánh phần đuôi chậm hơn.
- p99.9 có thể hữu ích với hệ thống có lượng request rất lớn, nhưng cần đủ mẫu.

Không lấy trung bình thay cho percentile khi mục tiêu là trải nghiệm ở đuôi phân phối. Một số ít request rất chậm có thể bị che bởi mean.

### 3.3. Throughput và arrival rate

- **Throughput:** số operation hoàn tất trong một đơn vị thời gian.
- **Arrival rate:** tốc độ request đi vào hệ thống.
- **Concurrency:** số operation đang hoạt động đồng thời.

Ba đại lượng có quan hệ nhưng không thể thay thế nhau. Khi hệ thống chậm, throughput có thể giảm dù arrival rate giữ nguyên và số request đang chờ tăng.

### 3.4. Error rate

Error rate cần định nghĩa rõ lỗi nào được tính:

- HTTP 4xx hay chỉ 5xx.
- Timeout ở client.
- Business rejection hợp lệ.
- Dependency failure.
- Request bị drop hoặc không được nhận.
- Retry cuối cùng thành công nhưng có attempt thất bại.

Không gộp business rejection hợp lệ với lỗi hệ thống nếu mục tiêu đo độ tin cậy của dịch vụ. Có thể báo riêng tỷ lệ từng loại.

### 3.5. Resource metrics

Metric tài nguyên có thể gồm:

- CPU utilization và throttling.
- Memory resident, heap, allocation và garbage collection.
- Disk IOPS, throughput và latency.
- Network bandwidth, retransmission và connection count.
- Thread, worker, queue depth và pool saturation.
- Database connection pool, lock wait và cache hit ratio.

Resource metric giải thích điểm nghẽn và khả năng dự phòng. CPU thấp không tự chứng minh hệ thống còn capacity nếu đang bị chặn bởi database hoặc external dependency.

### 3.6. Reliability và availability

Đối với reliability, có thể đo tỷ lệ operation thành công, số lỗi trên tổng operation, thời gian phục hồi và khả năng duy trì invariant sau lỗi. Availability cần định nghĩa service có được xem là usable trong từng điều kiện hay không.

Một lần test ngắn không đủ chứng minh availability dài hạn. Cần kết hợp kiểm thử fault, failover, recovery và dữ liệu vận hành.

## 4. Chọn percentile và cỡ mẫu

Percentile ở đuôi phân phối cần số mẫu đủ lớn. Nếu chỉ có vài trăm request, p99 gần như được quyết định bởi một vài quan sát cuối và có thể biến động mạnh.

### 4.1. Cỡ mẫu ảnh hưởng cách diễn giải

Với N mẫu, p99 chỉ có khoảng 1% mẫu nằm ở phía đuôi trên. Nếu N nhỏ, số mẫu đuôi rất ít. Ví dụ 1.000 request chỉ tạo khoảng 10 mẫu phía trên p99; con số này có thể chưa đủ để đánh giá ổn định một ngưỡng nghiêm ngặt.

Chọn cỡ mẫu theo:

- Percentile cần đánh giá.
- Mức biến động của hệ thống.
- Mức chênh lệch cần phát hiện.
- Độ tin cậy mong muốn.
- Chi phí và thời gian chạy.

### 4.2. Báo cả số mẫu

Mỗi kết quả percentile nên kèm:

- Số request hợp lệ.
- Số timeout và lỗi.
- Measurement window.
- Load profile.
- Phiên bản hệ thống và cấu hình môi trường.

Không báo p99 đơn lẻ mà thiếu N và điều kiện đo.

### 4.3. Khoảng tin cậy và độ biến động

Nếu quyết định phát hành phụ thuộc vào chênh lệch nhỏ, xem xét khoảng tin cậy hoặc chạy nhiều lần độc lập. Không kết luận regression từ một dao động nhỏ nằm trong mức nhiễu bình thường.

Có thể dùng bootstrap hoặc phương pháp thống kê phù hợp để ước lượng khoảng tin cậy cho percentile. Phương pháp phải được chọn và ghi lại; không thay đổi sau khi thấy kết quả.

### 4.4. Tránh so sánh percentile từ các nhóm mẫu khác nhau

So p95 của một lần chạy có 10.000 request với p95 của lần chạy có 300 request có thể gây hiểu lầm. Cố gắng giữ workload, số mẫu và measurement window tương đương. Nếu không thể, ghi rõ hạn chế.

### 4.5. Không loại bỏ outlier tùy tiện

Outlier có thể là nhiễu môi trường, nhưng cũng có thể là hiện tượng sản phẩm cần phát hiện. Chỉ loại mẫu khi có quy tắc đo được định nghĩa trước, ví dụ request phát sinh lỗi của load generator. Báo số mẫu bị loại và lý do.

## 5. Chọn ngưỡng theo mục tiêu và rủi ro

Ngưỡng có thể lấy từ nhiều nguồn, nhưng cần biết nguồn nào có thẩm quyền.

### 5.1. Nguồn ngưỡng

- Requirement hoặc acceptance criteria.
- SLO/SLA đã được phê duyệt.
- Baseline production.
- Nghiên cứu người dùng hoặc UX budget.
- Capacity planning.
- Contract của dependency.
- Quy định pháp lý hoặc tiêu chuẩn áp dụng.
- Mục tiêu nội bộ cho regression detection.

Nếu không có nguồn ngưỡng, ghi rõ đây là baseline đề xuất cần xác nhận, không trình bày như cam kết đã thống nhất.

### 5.2. Ngưỡng tuyệt đối và tương đối

**Ngưỡng tuyệt đối** đặt giới hạn rõ, ví dụ p95 dưới 500 ms. Nó phù hợp khi có mục tiêu sản phẩm hoặc SLO.

**Ngưỡng tương đối** so với baseline, ví dụ throughput không giảm quá 5% so với bản chuẩn trong cùng môi trường. Nó phù hợp để phát hiện regression khi chưa có target tuyệt đối.

Ngưỡng tương đối cần baseline ổn định và cùng điều kiện đo. Nếu baseline đã chậm hoặc có bug, việc giữ nguyên hiệu năng không có nghĩa sản phẩm đạt chất lượng.

### 5.3. Dùng margin hợp lý

Nếu target là p95 không vượt 500 ms, nhóm có thể đặt cảnh báo nội bộ ở 450 ms để tạo khoảng dự phòng. Margin phải dựa trên độ biến động, headroom và rủi ro; không tùy tiện nới target để test pass.

### 5.4. Ngưỡng kết hợp

Một hệ thống chỉ đạt khi nhiều điều kiện đồng thời thỏa mãn:

~~~text
p95 latency <= 500 ms
AND error rate < 0.5%
AND throughput >= 300 requests/second
AND no invariant violation
~~~

Không để latency đẹp che error rate cao hoặc throughput thấp. Ghi rõ điều kiện nào là hard gate và điều kiện nào chỉ để chẩn đoán.

### 5.5. Ngưỡng theo tải

Latency phải gắn với mức tải. p95 300 ms ở 20 request/giây không chứng minh hệ thống đạt p95 300 ms ở 500 request/giây.

Thiết kế nhiều điểm tải nếu mục tiêu là tìm capacity curve hoặc vùng bão hòa. Chọn mức tải dựa trên production profile và mức tăng trưởng dự kiến.

## 6. Chọn thời lượng: warm-up, steady state và observation window

Thời gian chạy cần phù hợp với hiện tượng muốn quan sát.

### 6.1. Warm-up

Warm-up giúp hệ thống đạt trạng thái đại diện trước khi đo. Nó có thể bao gồm:

- JIT compilation.
- Cache population.
- Connection pool initialization.
- Database buffer/cache warm-up.
- Autoscaling và service discovery.
- Load generator khởi tạo connection.

Không tính warm-up vào measurement window nếu mục tiêu là steady-state performance. Tuy nhiên, nếu cold start là yêu cầu cần kiểm tra, phải đo riêng cold-start behavior thay vì bỏ qua.

### 6.2. Steady-state window

Sau warm-up, đo trong một khoảng đủ dài để có số mẫu và quan sát được biến động. Window phải dài hơn chu kỳ hoạt động liên quan, chẳng hạn batch job, cache refresh hoặc autoscaling nếu chúng ảnh hưởng metric.

### 6.3. Thời lượng phụ thuộc mục tiêu

| Mục tiêu | Kiểu test | Thời lượng điển hình cần cân nhắc |
|---|---|---|
| So sánh tốc độ hàm nhỏ | Microbenchmark | Nhiều iteration sau warm-up |
| Kiểm tra latency/throughput ở tải dự kiến | Load test | Warm-up và steady-state đủ mẫu |
| Tìm điểm bão hòa | Stress/capacity test | Tăng tải theo từng bậc, giữ mỗi bậc đủ ổn định |
| Kiểm tra tăng tải đột ngột | Spike test | Trước spike, trong spike và phục hồi |
| Phát hiện rò rỉ hoặc suy giảm tích lũy | Soak test | Nhiều giờ hoặc lâu hơn tùy chu kỳ tài nguyên |
| Kiểm tra failover và recovery | Resilience test | Bao gồm trước lỗi, sự cố, chuyển đổi và phục hồi |

Các khoảng thời gian là gợi ý thiết kế, không phải chuẩn cố định. Cần căn cứ vào mục tiêu, chu kỳ hệ thống và chi phí thực thi.

### 6.4. Đừng chọn duration chỉ theo thói quen

Chạy mọi performance test 5 phút có thể quá dài với microbenchmark nhưng quá ngắn với memory leak, cache churn hoặc token/session expiration. Hãy xác định hiện tượng cần xuất hiện và chu kỳ của nó.

## 7. Chọn loại kiểm thử hiệu năng và độ bền

### 7.1. Microbenchmark

Đo một đoạn code nhỏ hoặc operation hẹp. Cần kiểm soát JIT, allocation, warm-up, dead-code elimination, CPU frequency và nhiễu của process khác. Kết quả microbenchmark không đại diện trực tiếp cho end-to-end latency.

### 7.2. Load test

Chạy workload đại diện ở tải dự kiến để xác minh latency, throughput, error rate và resource utilization. Load profile phải mô tả arrival rate hoặc concurrency, ramp-up và phân bố request.

### 7.3. Stress test

Tăng tải vượt mức bình thường để tìm điểm bão hòa, cách hệ thống suy giảm và khả năng bảo vệ. Expected result không nhất thiết là giữ mọi request thành công; có thể là từ chối có kiểm soát, queue không tăng vô hạn và phục hồi sau khi giảm tải.

### 7.4. Spike test

Tạo thay đổi tải đột ngột để kiểm tra autoscaling, queue, cache và khả năng phục hồi. Đo cả thời gian phản ứng, mức suy giảm trong spike và thời gian trở lại baseline.

### 7.5. Soak test

Giữ tải ổn định hoặc theo chu kỳ trong thời gian dài để phát hiện:

- Memory leak.
- Connection leak.
- Queue hoặc backlog tăng dần.
- File descriptor hoặc thread tăng không giới hạn.
- Cache churn.
- Disk growth.
- Degradation do log, compaction hoặc background maintenance.

Soak test cần quan sát xu hướng theo thời gian, không chỉ tổng kết p95 ở cuối.

### 7.6. Capacity test

Tăng tải theo từng bậc để tìm mức tối đa vẫn đáp ứng tiêu chí. Capacity cần định nghĩa “đạt” bằng nhiều metric, không chỉ số request hoàn tất.

### 7.7. Resilience và recovery test

Chủ động làm hỏng dependency, node hoặc network path theo kịch bản được kiểm soát. Đo thời gian phát hiện, failover, phục hồi và mức dữ liệu bị ảnh hưởng.

## 8. Thiết kế workload đại diện

Ngưỡng và duration chỉ có ý nghĩa khi workload phản ánh hành vi sử dụng.

### 8.1. Arrival rate và closed-loop load

- **Closed-loop:** mỗi virtual user gửi request tiếp theo sau khi request trước hoàn tất. Khi hệ thống chậm, tốc độ gửi tự giảm.
- **Open-loop:** request được phát theo arrival rate định trước, ít phụ thuộc response time. Nó giúp quan sát queue growth và latency khi hệ thống bị quá tải.

Chọn mô hình theo mục tiêu. Closed-loop có thể che saturation vì tải tự giảm khi latency tăng. Open-loop có thể tạo queue rất lớn nếu rate vượt khả năng xử lý; cần giới hạn và theo dõi.

### 8.2. Phân bố request

Workload nên phản ánh tỷ lệ các hành trình:

- Read/write.
- Cache hit/cache miss.
- Payload nhỏ/lớn.
- Query đơn giản/phức tạp.
- User mới/user đã có session.
- Tenant nhỏ/tenant lớn.
- Request thành công/validation rejection.

Không chỉ chạy một endpoint dễ nhất rồi suy rộng ra toàn dịch vụ.

### 8.3. Think time và user behavior

Với hành trình nhiều bước, think time giữa thao tác có thể ảnh hưởng concurrency. Nếu người dùng thực tế đọc kết quả trước khi gửi request tiếp theo, mô hình gửi liên tục có thể tạo tải không đại diện.

### 8.4. Dữ liệu và cardinality

Kích thước dataset, số tenant, số key, độ phân bố hot key và mức cache hit có thể thay đổi kết quả lớn. Dùng dữ liệu đủ đại diện về kích thước và phân bố, đồng thời bảo vệ dữ liệu nhạy cảm.

### 8.5. Load generator không được trở thành bottleneck

Theo dõi CPU, memory, network và event loop của load generator. Nếu generator đạt saturation trước hệ thống, throughput đo được không phản ánh capacity của sản phẩm.

Có thể dùng nhiều generator hoặc phân phối tải, nhưng phải ghi số node và cách tổng hợp.

## 9. Chọn môi trường đo phù hợp

Môi trường càng gần điều kiện mục tiêu thì kết luận càng có giá trị, nhưng không phải mọi test đều cần production-like environment.

### 9.1. Các yếu tố môi trường

- CPU model, core count, clock và architecture.
- Memory capacity, limit và garbage collector.
- Disk type, IOPS và filesystem.
- Network latency, bandwidth, packet loss và topology.
- OS, kernel, runtime và container configuration.
- Replica count, autoscaling và resource quota.
- Database engine, schema, index và dataset.
- Cache, broker và external dependency.
- TLS, authentication, observability agent và sidecar.
- Background jobs và tải nền.

### 9.2. Mức độ đại diện

| Môi trường | Phù hợp với | Hạn chế |
|---|---|---|
| Developer machine | Microbenchmark sơ bộ, regression nhanh | Nhiễu và cấu hình khác production |
| CI shared runner | So sánh nhanh có kiểm soát tương đối | Tài nguyên chia sẻ, biến động tải nền |
| Dedicated CI runner | Benchmark regression lặp lại | Có thể thiếu topology và dependency thật |
| Staging production-like | Load, soak và integration performance | Dữ liệu/tải nền có thể chưa giống production |
| Production canary | Xác minh hành vi dưới traffic thật có giới hạn | Cần kiểm soát rủi ro và không gây ảnh hưởng người dùng |
| Production observation | SLO và capacity thực tế | Không phải lúc nào cũng cho phép thử tải chủ động |

### 9.3. Chọn fidelity theo câu hỏi

- Đo thuật toán: môi trường cô lập, runtime ổn định có thể đủ.
- Đo database query: database engine, index và dataset phải tương đương mục tiêu.
- Đo network latency: topology, TLS và dependency path cần đại diện.
- Đo autoscaling: cần môi trường có autoscaler và quota tương ứng.
- Đo failover: cần topology nhiều node và cơ chế chuyển đổi thật.
- Đo user journey: cần các dependency và bước xử lý có ảnh hưởng đáng kể.

### 9.4. Không giả định staging giống production

Ghi rõ khác biệt:

- Ít replica hơn.
- Dataset nhỏ hơn.
- Không có traffic nền.
- Cache đã warm sẵn.
- Không bật TLS hoặc tracing.
- CPU/memory limit khác.
- Dependency dùng sandbox hoặc mock.

Nếu khác biệt có thể tác động metric, kết quả cần được giới hạn phạm vi diễn giải hoặc bổ sung test ở môi trường phù hợp hơn.

## 10. Kiểm soát nhiễu và độ tin cậy phép đo

Measurement noise có thể đến từ hệ thống, môi trường, công cụ hoặc workload.

### 10.1. Nguồn nhiễu phổ biến

- CPU frequency scaling và thermal throttling.
- Process khác tranh CPU, memory hoặc disk.
- Network jitter.
- Autoscaling hoặc rescheduling.
- Garbage collection.
- Cache state khác nhau.
- Database maintenance, compaction hoặc checkpoint.
- Logging và tracing overhead.
- Load generator bị giới hạn.
- Test runner chạy song song.

### 10.2. Chuẩn hóa điều kiện

Giữ ổn định phiên bản, cấu hình, dữ liệu, workload, warm-up và measurement window khi so sánh. Nếu một yếu tố buộc phải thay đổi, ghi lại và đánh giá tác động.

### 10.3. Chạy lặp độc lập

Chạy nhiều lần để đánh giá độ biến động. Không chỉ lấy lần tốt nhất. Có thể báo median của các run, range hoặc confidence interval, tùy quyết định.

Nếu một lần chạy có lỗi môi trường rõ ràng, đánh dấu invalid theo quy tắc đã định và lưu bằng chứng. Không âm thầm bỏ lần chạy xấu.

### 10.4. Hiệu chỉnh đồng hồ và điểm đo

Khi đo end-to-end qua nhiều máy, clock skew có thể làm timestamp không nhất quán. Ưu tiên đo duration bằng monotonic clock trong cùng process hoặc dùng tracing có cơ chế đồng bộ phù hợp. Không trừ hai wall-clock timestamp ở hai node mà không xét sai lệch.

### 10.5. Overhead của instrumentation

Profiler, tracing, debug logging và packet capture có thể làm thay đổi latency hoặc CPU. Đo baseline không bật công cụ nặng, sau đó bật instrumentation có chọn lọc để chẩn đoán. Ghi cấu hình instrumentation trong kết quả.

## 11. Đặt thời lượng theo hiện tượng cần quan sát

### 11.1. Hiệu năng ngắn hạn

Đối với latency/throughput, cần đủ thời gian để warm-up và thu đủ mẫu ổn định. Nếu workload có chu kỳ, measurement window nên bao phủ chu kỳ liên quan.

### 11.2. Memory leak và resource leak

Leak nhỏ có thể không thấy trong vài phút. Chọn duration đủ dài để xu hướng tăng vượt nhiễu. Ghi memory sau mỗi khoảng và kiểm tra sau GC hoặc checkpoint phù hợp, nhưng không ép GC tùy tiện nếu production không vận hành như vậy.

### 11.3. Queue buildup

Theo dõi queue depth, arrival rate và completion rate theo thời gian. Nếu arrival rate cao hơn completion rate, backlog có thể tăng dần dù error rate ban đầu thấp.

### 11.4. Token, session và lease expiration

Duration phải bao phủ thời điểm hết hạn và hành vi refresh/renew. Test cần quan sát trước, đúng tại và sau expiry, cộng với thời gian xử lý bất đồng bộ nếu có.

### 11.5. Failover và recovery

Bao gồm:

- Baseline trước sự cố.
- Thời điểm inject fault.
- Detection window.
- Failover hoặc degradation period.
- Recovery window.
- Thời gian ổn định sau phục hồi.

Chỉ đo thời gian node khởi động lại là chưa đủ nếu service vẫn chưa phục vụ được request thành công.

### 11.6. Chọn duration theo chu kỳ vận hành

Nếu hệ thống chạy batch mỗi giờ, test 10 phút không quan sát được batch effect. Nếu cache refresh mỗi 30 phút, soak test cần bao phủ nhiều chu kỳ refresh để phát hiện churn hoặc stampede.

## 12. Định nghĩa pass/fail và quy tắc dừng

Test cần quy tắc kết luận trước khi chạy để tránh diễn giải theo kết quả mong muốn.

### 12.1. Hard gate và diagnostic metric

**Hard gate** quyết định pass/fail, ví dụ:

- p95 latency không vượt target.
- Error rate dưới giới hạn.
- Không có invariant violation.
- Recovery time trong giới hạn.

**Diagnostic metric** giúp giải thích, ví dụ:

- CPU utilization.
- GC pause.
- Queue depth.
- Cache hit ratio.
- DB lock wait.

Diagnostic metric có thể chỉ ra nguyên nhân nhưng không nên tự động trở thành hard gate nếu requirement không nói vậy.

### 12.2. Điều kiện dừng sớm

Dừng test khi:

- Có nguy cơ ảnh hưởng hệ thống hoặc dữ liệu ngoài phạm vi.
- Error rate vượt mức an toàn đã định.
- Queue hoặc resource tăng không kiểm soát.
- Load generator hoặc dependency bị saturation.
- Có invariant violation hoặc corruption.
- Đạt giới hạn chi phí hoặc thời gian.

Quy tắc dừng phải được thiết kế trước, nhất là với stress test và capacity test.

### 12.3. Không dừng sớm vì một mẫu xấu

Một spike đơn lẻ có thể do noise. Nếu mục tiêu là percentile trong window, dùng quy tắc thống kê và thời gian xác nhận phù hợp. Tuy nhiên, lỗi nghiêm trọng như data corruption hoặc security invariant violation cần dừng ngay theo policy.

### 12.4. Xử lý run invalid

Định nghĩa trường hợp run không hợp lệ:

- Generator không đạt load profile.
- Monitoring mất dữ liệu.
- Environment thay đổi trong lúc chạy.
- Dependency test bị lỗi ngoài mục tiêu.
- Warm-up hoặc sample count không đạt.

Run invalid không phải pass. Ghi lý do và chạy lại theo quy trình.

## 13. Ví dụ: chọn ngưỡng và thời lượng cho API tìm kiếm

Giả sử mục tiêu là giữ trải nghiệm tìm kiếm ổn định trong giờ cao điểm.

### 13.1. Yêu cầu minh họa

| Thuộc tính | Giá trị ví dụ |
|---|---|
| Endpoint | Search API |
| Workload | Truy vấn phổ biến, cache hit/miss theo production mix |
| Arrival rate | 300 request/giây |
| Latency gate | p95 <= 500 ms |
| Error gate | Error rate < 0.5% |
| Throughput gate | >= 300 response/giây trong steady state |
| Warm-up | 5 phút |
| Measurement window | 20 phút |
| Repetitions | 3 run độc lập |
| Environment | Staging production-like |

Các con số chỉ là ví dụ minh họa.

### 13.2. Test case

**Precondition**

- Phiên bản ứng dụng và cấu hình được cố định.
- Dataset có kích thước và phân bố truy vấn đại diện.
- Cache được khởi tạo theo kịch bản đã định.
- Load generator đủ capacity.
- Monitoring ghi latency, error, throughput, CPU, memory và DB metrics.

**Execution**

1. Khởi động workload với ramp-up đã định.
2. Chờ warm-up 5 phút.
3. Giữ arrival rate 300 request/giây trong 20 phút.
4. Thu thập histogram latency, error và throughput theo từng window.
5. Lặp lại ba run với cùng cấu hình.

**Expected result**

- Mỗi run đạt hard gate.
- Không có queue tăng liên tục.
- Không có resource saturation kéo dài.
- Không có data integrity issue.
- Các run có độ biến động nằm trong giới hạn đã thống nhất.

### 13.3. Cách diễn giải

Nếu p95 đạt nhưng throughput chỉ 250 response/giây, test không pass. Nếu throughput đạt nhưng error rate vượt ngưỡng, test cũng không pass. Nếu generator không phát đủ 300 request/giây, run không hợp lệ để kết luận hệ thống đạt tải mục tiêu.

## 14. Ví dụ: chọn thời lượng cho soak test

Giả sử hệ thống xử lý job nền và nghi ngờ memory hoặc connection leak.

### 14.1. Mục tiêu

Kiểm tra memory, connection count và queue depth có tăng không kiểm soát khi chạy workload ổn định qua nhiều chu kỳ batch.

### 14.2. Thiết kế

- Workload giữ ở mức đại diện cho tải bình thường.
- Warm-up để cache và connection pool đạt trạng thái hoạt động.
- Chạy đủ lâu để bao phủ nhiều chu kỳ batch và maintenance.
- Lấy snapshot resource theo interval cố định.
- Theo dõi số job đến, job hoàn tất, backlog và lỗi.
- Kiểm tra cleanup sau khi kết thúc.

### 14.3. Expected result

- Memory có thể dao động nhưng không có xu hướng tăng liên tục vượt ngưỡng.
- Connection count trở về vùng ổn định sau mỗi chu kỳ.
- Queue depth không tăng liên tục khi arrival rate và completion rate cân bằng.
- Không có thread hoặc file descriptor tăng không giới hạn.
- Không có error tăng dần theo thời gian.

### 14.4. Chọn duration

Duration phải bao phủ đủ nhiều chu kỳ của batch, cache refresh, token renewal và background maintenance. Nếu chưa biết chu kỳ, đo baseline vận hành hoặc chạy exploratory observation trước khi chốt thời lượng.

## 15. Ví dụ: capacity test và điểm bão hòa

Mục tiêu capacity test là xác định mức tải cao nhất mà hệ thống vẫn đáp ứng các tiêu chí.

### 15.1. Ramp theo bậc

| Bậc | Arrival rate ví dụ | Mục đích |
|---|---:|---|
| 1 | 100 req/s | Baseline |
| 2 | 200 req/s | Kiểm tra vùng tăng tải |
| 3 | 300 req/s | Mức mục tiêu |
| 4 | 400 req/s | Tìm gần vùng bão hòa |
| 5 | 500 req/s | Xác định suy giảm có kiểm soát |

Giữ mỗi bậc đủ lâu để queue và latency ổn định hoặc bộc lộ xu hướng. Không tăng bậc quá nhanh khiến kết quả phản ánh ramp transient thay vì capacity.

### 15.2. Định nghĩa capacity đạt

Capacity đạt có thể yêu cầu đồng thời:

- p95/p99 dưới ngưỡng.
- Error rate dưới giới hạn.
- Throughput hoàn tất gần arrival rate.
- Queue depth không tăng liên tục.
- CPU, memory, disk và connection pool còn headroom.
- Không vi phạm invariant dữ liệu.

### 15.3. Phân biệt saturation và overload protection

Khi quá tải, hệ thống có thể từ chối có kiểm soát hoặc trả 429/503. Nếu overload protection hoạt động đúng, một số request bị từ chối nhưng hệ thống vẫn bảo vệ được core function và phục hồi sau khi giảm tải.

Không đánh giá overload test chỉ bằng tỷ lệ request thành công. Cần kiểm tra degradation, backpressure, queue bound và recovery.

## 16. Chọn môi trường và dữ liệu cho từng mục tiêu

### 16.1. Ma trận mục tiêu và môi trường

| Mục tiêu | Môi trường nên ưu tiên | Thành phần cần giống |
|---|---|---|
| Microbenchmark thuật toán | Máy/runner cô lập | CPU architecture, runtime và compiler |
| API latency | Staging production-like | Replica, gateway, network, TLS và dependency |
| Database performance | Staging có DB tương đương | Engine, index, schema, dataset và connection pool |
| Autoscaling | Môi trường có autoscaler thật | Quota, metric, node group và policy |
| Soak/resource leak | Môi trường ổn định, giám sát đầy đủ | Runtime, limits, workload và chu kỳ nền |
| Failover | Topology nhiều node | Replication, routing và health check |
| Security rate limit | Môi trường an toàn, policy tương đương | Gateway, identity, quota và network path |

### 16.2. Dataset có tính đại diện

Dataset cần phản ánh:

- Số lượng bản ghi.
- Kích thước record.
- Cardinality và độ phân bố key.
- Tỷ lệ dữ liệu nóng/lạnh.
- Tỷ lệ cache hit/miss.
- Tỷ lệ read/write.
- Tenant skew.
- Mức độ index selectivity.

Dataset nhỏ hơn nhiều có thể làm cache hit cao hơn, query plan khác và không bộc lộ bottleneck.

### 16.3. An toàn dữ liệu

Không sao chép dữ liệu production nhạy cảm vào môi trường test nếu chưa có cơ chế bảo vệ và phê duyệt phù hợp. Có thể dùng dữ liệu tổng hợp giữ phân bố, cardinality và kích thước tương đương.

### 16.4. Dependency thật hay mô phỏng

Mock dependency giúp cô lập một component, nhưng không đo được latency, throughput, retry hoặc giới hạn của dependency thật. Dùng mock cho kiểm tra logic và contract; dùng sandbox hoặc dependency tương đương khi mục tiêu là hiệu năng tích hợp.

## 17. Baseline, regression và so sánh phiên bản

Baseline là kết quả tham chiếu trong điều kiện đã xác định.

### 17.1. Baseline cần có metadata

- Commit/build ID.
- Runtime và dependency version.
- Hardware/instance type.
- OS/container limits.
- Dataset version.
- Load profile.
- Warm-up và measurement window.
- Tool version và cấu hình.
- Instrumentation state.

Không dùng baseline thiếu metadata để kết luận regression.

### 17.2. So sánh cùng điều kiện

Giữ workload, môi trường và thời lượng tương đương. Nếu hạ tầng thay đổi, có thể cần baseline mới hoặc normalization có căn cứ.

### 17.3. Regression threshold

Ví dụ, p95 không được tăng quá 5% so với baseline. Cần xác định:

- So sánh median của nhiều run hay từng run?
- Chênh lệch tuyệt đối hay tương đối?
- Có yêu cầu minimum sample count không?
- Mức nhiễu tự nhiên là bao nhiêu?
- Khi baseline thay đổi, ai phê duyệt?

### 17.4. Không nhầm improvement tương đối với đạt mục tiêu

Latency giảm 20% so với baseline vẫn có thể không đạt SLO. Ngược lại, một thay đổi nhỏ làm p99 tăng có thể vẫn nằm trong target nhưng cần theo dõi nếu xu hướng ảnh hưởng headroom.

## 18. Báo cáo kết quả đo

Một báo cáo tốt cho phép người khác hiểu kết quả mà không phải đoán điều kiện.

### 18.1. Thông tin tối thiểu

- Mục tiêu và requirement ID.
- Metric, đơn vị và boundary.
- Ngưỡng pass/fail.
- Workload và load profile.
- Warm-up, measurement window và repetitions.
- Môi trường và cấu hình.
- Dataset và dependency.
- Công cụ đo và phiên bản.
- Số mẫu, lỗi và mẫu bị loại.
- Kết quả từng run và kết quả tổng hợp.
- Deviation, noise và limitation.
- Quyết định pass/fail/invalid.

### 18.2. Báo kết quả theo từng run

Không chỉ đưa một con số đã tổng hợp. Bảng theo từng run giúp thấy độ biến động và run bất thường.

| Run | p95 latency | Throughput | Error rate | Validity |
|---|---:|---:|---:|---|
| 1 | 430 ms | 305 req/s | 0.12% | Valid |
| 2 | 445 ms | 302 req/s | 0.15% | Valid |
| 3 | 438 ms | 304 req/s | 0.10% | Valid |

Các số liệu minh họa. Báo cáo thực tế cần số mẫu và điều kiện đi kèm.

### 18.3. Nêu rõ hạn chế

Ví dụ:

- Staging có ít replica hơn production.
- Dataset chỉ đại diện 70% cardinality.
- Dependency dùng sandbox.
- Load generator chạy cùng network segment.
- Tracing làm tăng overhead.

Nêu hạn chế giúp người đọc hiểu phạm vi kết luận, không làm mất giá trị của phép đo.

## 19. Mẫu test case đo yêu cầu phi chức năng

~~~text
Test ID:
Requirement ID:
Quality objective:
Target component / user journey:

Metric:
Measurement boundary:
Unit:
Threshold and comparison operator:
Secondary gates:

Workload:
Arrival rate / concurrency:
Request distribution:
Dataset:
Warm-up:
Measurement duration:
Repetitions:
Stop conditions:

Environment:
Hardware / runtime:
Topology / replicas:
Dependency:
Resource limits:
Instrumentation:

Preconditions:
Execution steps:
Expected result:
Invalid-run conditions:
Evidence to retain:
Known limitations:
Traceability:
~~~

Mẫu này giúp reviewer kiểm tra ngưỡng, thời lượng và môi trường có nhất quán với mục tiêu hay không.

## 20. Quy trình chọn ngưỡng, duration và environment

1. **Xác định mục tiêu:** performance, capacity, reliability, scalability, resilience hay resource stability.
2. **Xác định hành trình:** endpoint, operation hoặc nhóm người dùng cần bảo vệ.
3. **Chọn metric:** latency, percentile, throughput, error, resource hoặc recovery.
4. **Chốt measurement boundary:** thời điểm bắt đầu/kết thúc và đơn vị.
5. **Lấy nguồn ngưỡng:** requirement, SLO, baseline, UX hoặc capacity plan.
6. **Định nghĩa điều kiện tải:** arrival rate, concurrency, mix và dataset.
7. **Chọn thời lượng:** warm-up, steady state, observation window và repetitions.
8. **Chọn môi trường:** mức fidelity cần cho câu hỏi đo.
9. **Kiểm tra load generator:** bảo đảm công cụ có headroom.
10. **Định nghĩa pass/fail và stop condition:** hard gate, diagnostic metric và invalid run.
11. **Chạy thử và kiểm tra độ ổn định:** xác nhận đủ mẫu, không có nhiễu nghiêm trọng.
12. **Lưu bằng chứng:** metadata, raw samples/histogram, cấu hình và từng run.
13. **Diễn giải trong phạm vi:** nêu rõ kết luận và limitation.
14. **Duy trì baseline:** cập nhật có kiểm soát khi workload hoặc môi trường thay đổi.

## 21. Anti-pattern cần tránh

| Anti-pattern | Vấn đề | Cách điều chỉnh |
|---|---|---|
| Chỉ báo average latency | Che phần đuôi chậm | Báo p50/p95/p99 và sample count |
| Ngưỡng không gắn với tải | Không thể so sánh công bằng | Gắn threshold với workload |
| Chạy quá ngắn | Bỏ sót warm-up, leak hoặc chu kỳ nền | Chọn duration theo hiện tượng |
| Staging nhỏ hơn nhiều production | Điểm nghẽn khác nhau | Nêu fidelity và bổ sung môi trường phù hợp |
| Load generator bị saturation | Đánh giá thấp capacity sản phẩm | Theo dõi và phân phối generator |
| Chỉ chạy một lần | Không thấy độ biến động | Repetition và quy tắc tổng hợp |
| Loại outlier sau khi thấy kết quả | Thiên lệch kết luận | Định nghĩa invalid sample trước |
| Mock dependency khi đo end-to-end | Bỏ qua chi phí tích hợp | Dùng dependency/sandbox phù hợp |
| Warm cache nhưng mục tiêu là cold start | Bỏ qua hành vi khởi động | Đo cold và warm riêng |
| Chỉ kiểm tra latency | Bỏ qua error, throughput và resource | Dùng hard gates kết hợp |
| Dừng ngay khi có một spike nhỏ | Nhầm noise với regression | Quy tắc xác nhận theo window |
| Baseline thiếu metadata | So sánh không tái lập | Lưu build, env, data và tool version |
| Dùng kết quả stress test làm SLO | Mục tiêu và điều kiện khác nhau | Phân biệt overload behavior với normal-load target |

## 22. Checklist trước khi phê duyệt phép đo

- [ ] Mục tiêu phi chức năng và requirement được xác định.
- [ ] Metric có đơn vị và measurement boundary rõ.
- [ ] Ngưỡng có nguồn và được phê duyệt.
- [ ] Hard gate được phân biệt với diagnostic metric.
- [ ] Percentile phù hợp với mục tiêu và đủ sample count.
- [ ] Error rate định nghĩa rõ loại lỗi được tính.
- [ ] Throughput, arrival rate và concurrency không bị nhầm lẫn.
- [ ] Workload phản ánh tỷ lệ request, dữ liệu và hành vi người dùng.
- [ ] Warm-up và measurement window được xác định.
- [ ] Duration bao phủ chu kỳ cần quan sát.
- [ ] Loại test phù hợp: microbenchmark, load, stress, spike, soak, capacity hoặc resilience.
- [ ] Môi trường có mức fidelity phù hợp với câu hỏi đo.
- [ ] Khác biệt staging/production được ghi nhận.
- [ ] Dataset có kích thước, cardinality và phân bố đại diện.
- [ ] Load generator có đủ headroom.
- [ ] Nhiễu và instrumentation overhead được kiểm soát.
- [ ] Có repetitions và quy tắc tổng hợp.
- [ ] Quy tắc loại sample và invalid run được định nghĩa trước.
- [ ] Stop condition bảo vệ hệ thống và dữ liệu.
- [ ] Báo cáo lưu metadata, kết quả từng run và limitation.
- [ ] Kết luận chỉ áp dụng trong phạm vi môi trường và workload đã đo.

Chọn ngưỡng, thời lượng và môi trường là một phần của thiết kế test, không phải cấu hình phụ sau khi đã viết test case. Ngưỡng phải gắn với mục tiêu và tải; duration phải đủ để quan sát hiện tượng; môi trường phải đại diện cho dependency và điểm nghẽn cần đánh giá. Khi ghi rõ workload, measurement boundary, sample count, điều kiện chạy và giới hạn của kết quả, nhóm có thể lặp lại phép đo, so sánh phiên bản và đưa ra quyết định chất lượng có căn cứ.
