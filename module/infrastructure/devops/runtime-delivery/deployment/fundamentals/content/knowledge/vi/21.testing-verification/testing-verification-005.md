# Kiểm thử tải và ảnh hưởng của khởi động lạnh

Một dịch vụ có thể đáp ứng tốt khi đã chạy ổn định nhưng phản hồi chậm hoặc lỗi trong những phút đầu sau khi khởi động. Hiện tượng này thường xuất hiện khi triển khai phiên bản mới, scale out, khởi động lại node, phục hồi sau sự cố hoặc đưa một hàm serverless ra khỏi trạng thái ngủ. Kiểm thử tải chỉ đo trên hệ thống đã được làm nóng có thể bỏ sót khoảng thời gian người dùng chịu ảnh hưởng lớn nhất.

Kiểm thử tải (load testing) đánh giá cách hệ thống xử lý một mô hình nhu cầu xác định, bao gồm lưu lượng, số người dùng đồng thời, tốc độ đến của request và thời gian duy trì tải. Khởi động lạnh (cold start) mô tả lần khởi chạy hoặc lần xử lý đầu tiên khi một phần tài nguyên cần thiết chưa được khởi tạo hoặc làm nóng. Tùy kiến trúc, phần khởi động có thể gồm cấp phát compute, khởi tạo process, tải image, nạp runtime, thiết lập kết nối, nạp cache hoặc biên dịch mã.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, hai yếu tố này cần được kiểm tra cùng nhau để biết một bản phát hành có đáp ứng được SLO trong điều kiện thực tế hay không. Nhóm cần đo riêng hiệu năng ổn định và độ trễ khởi động, sau đó kiểm tra tình huống rollout, scale out và phục hồi khi nhiều instance cùng bắt đầu phục vụ.

## 1. Kiểm thử tải dùng để trả lời câu hỏi gì?

Load testing xác định hiệu năng và khả năng xử lý của hệ thống dưới một mô hình tải có chủ đích. Nó giúp trả lời:

- Hệ thống xử lý được bao nhiêu request hoặc transaction mỗi giây?
- Độ trễ thay đổi thế nào khi số request đồng thời tăng?
- Khi nào CPU, memory, network, database hoặc queue trở thành bottleneck?
- Tỷ lệ lỗi bắt đầu tăng ở mức tải nào?
- Hệ thống có giữ được SLO trong giờ cao điểm không?
- Khi tăng replica, throughput có tăng tương ứng không?
- Sau khi rollout hoặc scale out, hệ thống mất bao lâu để trở lại trạng thái ổn định?

Load test không chỉ là tạo thật nhiều request. Một bài test hữu ích phải mô phỏng loại request, tỷ lệ thao tác, dữ liệu, thời gian suy nghĩ và phân bố tải gần với cách người dùng hoặc hệ thống khác sử dụng dịch vụ.

## 2. Phân biệt load test, stress test, spike test và soak test

Các bài kiểm thử hiệu năng có mục tiêu khác nhau:

| Loại kiểm thử | Mục tiêu | Mô hình thực hiện |
|---|---|---|
| Load test | Xác minh hệ thống đáp ứng tải dự kiến | Tăng đến mức tải bình thường hoặc tải đỉnh đã xác định |
| Stress test | Tìm giới hạn và cách hệ thống suy giảm | Tăng tải vượt mức thiết kế cho đến khi xuất hiện lỗi hoặc saturation |
| Spike test | Kiểm tra phản ứng với biến động tải đột ngột | Tăng nhanh từ tải thấp lên tải cao rồi giảm |
| Soak test | Phát hiện vấn đề tích lũy theo thời gian | Duy trì tải ổn định trong thời gian dài |
| Cold-start test | Đo thời gian và chất lượng phục vụ khi tài nguyên vừa khởi động | Tạo điều kiện cache/runtime/instance chưa được làm nóng |
| Scalability test | Đánh giá khả năng tăng năng lực khi thêm tài nguyên | Thay đổi replica hoặc node và đo throughput/latency |

Một chiến dịch kiểm thử có thể kết hợp nhiều loại. Ví dụ, load test trên fleet đã warm kiểm tra năng lực ổn định; spike test kiểm tra phản ứng với đỉnh lưu lượng; cold-start test đo ảnh hưởng khi autoscaler tạo instance mới.

Không nên dùng kết quả stress test để mô tả năng lực vận hành bình thường. Stress test chủ yếu tìm giới hạn và hành vi suy giảm, trong khi capacity target nên được xác định ở mức còn dư địa và vẫn đáp ứng SLO.

## 3. Khởi động lạnh là gì?

Cold start là khoảng thời gian một thành phần phải thực hiện công việc khởi tạo trước khi có thể phục vụ request với hiệu năng bình thường. Khái niệm này phụ thuộc kiến trúc:

- **Container hoặc pod mới:** scheduler phải tìm node, image có thể cần được tải, volume được mount và process bắt đầu chạy.
- **VM mới:** hệ thống cần cấp máy, boot OS, cấu hình agent và khởi chạy ứng dụng.
- **Serverless function:** nền tảng có thể cần cấp execution environment, tải package, khởi tạo runtime và chạy initialization code.
- **Ứng dụng JVM hoặc runtime có JIT:** class loading, dependency initialization và biên dịch nóng có thể khiến request đầu chậm hơn.
- **Cache lạnh:** dữ liệu chưa có trong memory cache, CDN hoặc local cache nên request đầu phải đọc nguồn gốc.
- **Connection pool mới:** ứng dụng phải tạo TLS/database connections và thực hiện handshake trước khi xử lý hiệu quả.

Cold start không có một định nghĩa thời gian chung cho mọi nền tảng. Một nhóm cần ghi rõ điểm bắt đầu và điểm kết thúc của phép đo. Ví dụ: từ lúc yêu cầu tạo pod đến khi pod Ready; hoặc từ lúc request đầu tiên đến khi response hoàn tất. Hai phép đo này trả lời hai câu hỏi khác nhau.

## 4. Các giai đoạn tạo ra cold-start latency

Độ trễ khởi động có thể đến từ nhiều giai đoạn nối tiếp hoặc chồng lấp:

1. **Provisioning:** cấp VM, node hoặc execution environment.
2. **Scheduling:** tìm tài nguyên phù hợp và gán workload vào node.
3. **Image/package loading:** tải container image, function package hoặc dependency.
4. **Storage setup:** mount volume, đọc secret/configuration hoặc tải file.
5. **Process bootstrap:** khởi tạo process, runtime và thư viện.
6. **Application initialization:** nạp cấu hình, tạo object, load model hoặc khởi tạo module.
7. **Dependency connection:** phân giải DNS, TLS handshake, database connection và kết nối service khác.
8. **Cache population:** nạp dữ liệu cần thiết vào memory cache hoặc local cache.
9. **Readiness transition:** ứng dụng đạt điều kiện có thể nhận traffic.
10. **First-request work:** xử lý request đầu tiên, có thể gồm lazy initialization hoặc JIT compilation.

Không phải mọi ứng dụng đều có đủ các giai đoạn này. Cần dùng timestamp, trace và log để đo từng đoạn thay vì quy toàn bộ thời gian cho một khái niệm chung là startup.

## 5. Warm start và cold start khác nhau thế nào?

Warm start xảy ra khi môi trường đã tồn tại và một phần tài nguyên được khởi tạo sẵn. Ví dụ process vẫn chạy, runtime đã nạp thư viện, connection pool đã có kết nối và cache đã chứa dữ liệu thường dùng.

Cold start thường bắt đầu với một hoặc nhiều trạng thái chưa được khởi tạo. Tuy nhiên, cold không nhất thiết có nghĩa mọi cache đều rỗng hoặc toàn bộ hạ tầng phải boot lại. Một pod mới trên node đã có image có thể bỏ qua image pull; một function có execution environment mới nhưng dùng cache dùng chung; một process mới có thể đọc page cache của OS còn nóng.

Vì vậy, cần định nghĩa các trạng thái test cụ thể:

| Trạng thái | Ví dụ điều kiện |
|---|---|
| Cold instance | Instance mới, process chưa chạy |
| Cold application | Process mới, cache nội bộ chưa có dữ liệu |
| Warm process, cold cache | Process tồn tại nhưng cache ứng dụng bị xóa |
| Warm dependency, cold client pool | Database hoạt động, connection pool vừa tạo |
| Warm fleet | Các instance đã Ready, cache và connection pool đã ổn định |
| Scale-out cold capacity | Fleet đang phục vụ tải, autoscaler tạo thêm instance mới |

Nếu không mô tả trạng thái, hai lần test được gọi là cold-start có thể đang đo hai điều kiện hoàn toàn khác nhau.

## 6. Vì sao cold start ảnh hưởng đến người dùng?

Khi instance mới chưa sẵn sàng, request có thể phải chờ, được xếp hàng, chuyển sang instance khác hoặc thất bại. Khi instance đã Ready nhưng cache hoặc connection pool còn lạnh, request đầu vẫn có thể chậm.

Các ảnh hưởng thường gặp:

- Time to first response tăng.
- Latency p95 hoặc p99 xấu đi trong một khoảng thời gian.
- Tỷ lệ timeout và lỗi tăng khi nhiều instance khởi động cùng lúc.
- Request dồn lên các instance cũ, khiến chúng bị quá tải trong lúc chờ instance mới.
- Queue backlog tăng vì worker mới chưa xử lý kịp.
- Database bị tăng đột biến connection và truy vấn cache miss.
- Chi phí tăng do autoscaler phải giữ thêm capacity hoặc scale quá mức để bù thời gian khởi động.
- Một rollout có thể làm SLO bị vi phạm dù hiệu năng sau khi warm vẫn tốt.

Ảnh hưởng không chỉ nằm ở request đầu tiên. Nếu khởi động đồng loạt làm hàng nghìn instance cùng tải dữ liệu hoặc mở kết nối, dependency dùng chung có thể bị quá tải và gây ảnh hưởng lan rộng.

## 7. Thiết kế workload model gần với thực tế

Một workload model nên phản ánh cách traffic thật đến hệ thống. Cần xác định:

- Request rate trung bình, giờ cao điểm và đỉnh ngắn hạn.
- Tỷ lệ từng endpoint hoặc loại transaction.
- Số người dùng đồng thời và thời gian giữa các hành động.
- Kích thước request/response và payload phân bố.
- Tỷ lệ đọc/ghi và mức độ truy cập dữ liệu nóng/lạnh.
- Phân bố tenant, user, key hoặc partition.
- Cache hit/miss và tỷ lệ dữ liệu mới.
- Retry, timeout và client behavior.
- Các dependency được gọi trong một transaction.

Nếu chỉ gọi một endpoint nhẹ với một payload nhỏ, kết quả không đại diện cho luồng nghiệp vụ thực tế có nhiều truy vấn database, gọi dịch vụ phụ trợ và ghi event.

Dữ liệu test nên có phân bố đủ đa dạng để tránh cache hit 100% hoặc truy cập một khóa duy nhất. Với dữ liệu nhạy cảm, dùng dữ liệu tổng hợp hoặc bản sao đã được xử lý theo chính sách.

## 8. Chọn mô hình tải: closed workload và open workload

Hai cách tạo tải phổ biến có hành vi khác nhau:

- **Closed workload:** giữ một số lượng virtual users cố định; mỗi user gửi request, chờ response rồi mới gửi request tiếp theo. Khi hệ thống chậm, tốc độ phát request tự giảm.
- **Open workload:** phát request theo arrival rate đã đặt, độc lập với thời gian response trước đó. Khi hệ thống chậm, request có thể tích tụ hoặc generator cần báo không theo kịp.

Closed workload phù hợp với mô hình người dùng tương tác tuần tự. Open workload phù hợp với hệ thống nhận sự kiện hoặc request theo tốc độ đến bên ngoài.

Nếu chỉ dùng closed workload, hệ thống quá chậm có thể khiến generator tự giảm tải và che giấu mức độ quá tải. Với workload có arrival rate cố định, cần theo dõi cả số request dự kiến và số request thực sự phát ra để phát hiện generator không đạt tốc độ.

Cần tránh hiện tượng coordinated omission: khi generator chỉ đo latency của request đã được gửi, những khoảng thời gian lẽ ra có request nhưng không được gửi vì hệ thống chậm có thể không xuất hiện trong thống kê. Chọn công cụ và mô hình tải có khả năng ghi nhận đúng thời điểm dự kiến của request.

## 9. Các chỉ số cần đo

Một bài load test nên theo dõi đồng thời trải nghiệm người dùng và trạng thái hệ thống.

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Latency | p50, p90, p95, p99, max | Phân bố thời gian phản hồi |
| Throughput | requests/s, transactions/s | Lượng công việc hoàn thành |
| Reliability | error rate, timeout, retry | Mức độ request thất bại |
| Concurrency | active requests, in-flight work | Số công việc đang xử lý |
| Saturation | CPU, memory, disk I/O, network | Mức sử dụng tài nguyên |
| Queue | depth, lag, wait time | Công việc chờ xử lý |
| Database | connection count, query latency, lock wait | Tình trạng dependency dữ liệu |
| Startup | provisioning, startup, Ready time | Thời gian instance sẵn sàng |
| Cold request | first-request latency, init duration | Chi phí khởi tạo khi xử lý request đầu |
| Cache | hit ratio, miss rate, load time | Mức độ nóng của cache |
| Autoscaling | scale decision, pending pods, node ready time | Khả năng bổ sung capacity |

Không chỉ xem average latency. Trung bình có thể che giấu một nhóm request rất chậm; p95/p99 giúp thấy tail latency nhưng cần đủ số mẫu. Nếu chỉ có vài chục request, p99 không ổn định và không nên dùng để kết luận.

Cần thống nhất cách đo latency ở client, load balancer và server. Client-side latency thường bao gồm DNS, kết nối, TLS, queue và network; server-side latency có thể chỉ đo thời gian xử lý bên trong ứng dụng.

## 10. Đo cold start một cách có thể lặp lại

Để đo cold start đáng tin cậy, cần kiểm soát điều kiện và lặp lại đủ số lần:

1. Xác định trạng thái lạnh cần đo: instance mới, process mới, cache lạnh hay connection pool mới.
2. Xóa hoặc cô lập cache đúng phạm vi cần kiểm tra; không xóa cache dùng chung của production.
3. Tạo instance mới hoặc đưa workload về trạng thái scale-to-zero theo kịch bản.
4. Ghi timestamp ở các mốc provisioning, process start, readiness và first request.
5. Gửi request đầu tiên với payload đại diện.
6. Ghi latency và kết quả của request đầu.
7. Gửi chuỗi request tiếp theo để đo quá trình warm-up.
8. Lặp lại qua nhiều lần khởi động và nhiều node/zone nếu cần.
9. So sánh phân bố cold start với warm start.
10. Ghi lại cấu hình runtime, image, tài nguyên và dependency.

Nên báo cáo phân bố cold-start duration, không chỉ một con số trung bình. Có thể có một số lần khởi động rất chậm do node mới, image pull, DNS hoặc dependency. Các tail event này thường quan trọng với SLO.

Cần phân biệt thời gian từ lúc tạo resource đến Ready với thời gian từ request đầu đến response. Một hệ thống có readiness tốt nhưng first-request latency cao vẫn có thể làm người dùng gặp chậm.

## 11. Kiểm thử tải trong lúc scale out

Một tình huống quan trọng là hệ thống đang chịu tải và autoscaler phải tạo thêm instance. Trong lúc đó, các instance mới chưa phục vụ ngay, còn instance cũ tiếp tục nhận traffic.

Kịch bản test:

1. Khởi động fleet ở mức replica tối thiểu.
2. Tạo tải tăng dần đến gần ngưỡng autoscaling.
3. Tăng arrival rate để kích hoạt scale out.
4. Theo dõi thời điểm autoscaler quyết định, pod/VM được tạo, Ready và nhận traffic.
5. Đo latency, error rate, queue depth và saturation trong toàn bộ giai đoạn.
6. Tiếp tục tải đến khi capacity mới ổn định.
7. Giảm tải và theo dõi scale in, cooldown và tác động đến request đang chạy.

Cần kiểm tra liệu autoscaler có phản ứng đủ nhanh so với tốc độ tăng traffic hay không. Nếu provisioning mất 90 giây nhưng tải tăng gấp đôi trong 10 giây, hệ thống cần headroom hoặc queue để hấp thụ khoảng trễ.

Autoscaling không thể tạo capacity tức thời. Việc tăng min replicas, giữ warm pool, dùng scheduled scaling hoặc điều chỉnh threshold có thể giảm tác động cold start nhưng làm tăng chi phí.

## 12. Kiểm thử trong rolling deployment và canary

Rollout tạo ra trạng thái hỗn hợp: một số instance mới khởi động trong khi instance cũ vẫn phục vụ. Bài test cần quan sát cả hai nhóm.

Nên kiểm tra:

- Instance mới không nhận traffic trước khi readiness đạt.
- Readiness không chuyển thành Ready quá sớm khi cache hoặc dependency thiết yếu chưa sẵn sàng.
- Startup probe cho phép ứng dụng có thời gian khởi tạo hợp lý.
- Lưu lượng không bị dồn quá mức lên instance cũ trong khi chờ instance mới.
- Image pull và startup không làm node hết tài nguyên.
- Phiên bản mới không tạo connection storm đến database.
- Canary có đủ thời gian để quan sát first-request và warm-up behavior.
- Khi rollback, instance cũ có thể nhận lại traffic và dữ liệu vẫn tương thích.

Không nên dùng readiness để chờ mọi cache có thể có được nạp đầy nếu cache đó không thiết yếu. Làm vậy có thể kéo dài thời gian rollout. Cần xác định phần nào phải sẵn sàng trước khi nhận traffic và phần nào có thể warm dần trong nền.

## 13. Cache warming và prewarming

Cache warming là quá trình nạp trước dữ liệu hoặc trạng thái thường dùng để giảm cache miss khi instance bắt đầu phục vụ. Prewarming thường diễn ra trước khi chuyển traffic hoặc trước một thời điểm dự kiến có tải.

Một số cách:

- Gọi các endpoint hoặc query đại diện trên instance mới trước khi nhận traffic.
- Nạp tập dữ liệu phổ biến từ database hoặc object storage.
- Làm nóng CDN cache bằng request có kiểm soát.
- Tạo trước connection pool đến dependency.
- Tải model hoặc cấu hình lớn trong giai đoạn startup.
- Dùng warm pool để giữ một số instance đã khởi tạo.

Cần cân nhắc giới hạn:

- Warming quá mạnh có thể làm database hoặc cache server quá tải.
- Cache keyspace lớn có thể khiến prewarm mất nhiều thời gian.
- Dữ liệu có thể thay đổi giữa lúc warm và lúc phục vụ.
- Nạp quá nhiều dữ liệu làm tăng memory pressure.
- Cache cũ có thể không tương thích với schema hoặc version mới.
- Warming không thay thế kiểm thử cold start vì người dùng vẫn có thể tạo key chưa từng thấy.

Chỉ prewarm những dữ liệu có lợi ích rõ ràng. Nên dùng rate limit, batch và giới hạn concurrency để tránh tạo đỉnh tải mới lên dependency.

## 14. Tối ưu container và image startup

Với container, một phần startup delay có thể đến từ image và cấu hình runtime:

- Image quá lớn làm tăng thời gian pull.
- Nhiều layer hoặc dependency không cần thiết làm tăng dung lượng.
- Startup script chạy công việc đồng bộ dài.
- Migration hoặc seed dữ liệu chạy trong mọi replica.
- Ứng dụng nạp model hoặc file lớn trước khi mở cổng.
- CPU request quá thấp làm startup bị throttling.
- Node chưa có image nên phải tải từ registry.

Các hướng cải thiện:

- Dùng multi-stage build và image tối giản.
- Loại bỏ package, file và layer không cần trong runtime.
- Đặt image ở registry gần môi trường đích hoặc dùng cache phân phối phù hợp.
- Tránh chạy migration đồng thời trong từng replica.
- Chuyển công việc warm-up không thiết yếu sang background.
- Đặt CPU/memory requests phù hợp với giai đoạn startup.
- Đo riêng image pull, container create và application initialization.
- Kiểm tra startup probe và readiness probe với thời gian thực tế.

Image nhỏ hơn thường giúp pull nhanh hơn, nhưng không nên loại bỏ công cụ hoặc thư viện runtime cần thiết chỉ để giảm kích thước. Tối ưu cần dựa trên profile và kiểm thử.

## 15. Serverless và runtime initialization

Serverless platform có thể tạo execution environment mới khi không có instance ấm sẵn hoặc khi tải vượt số môi trường đang tồn tại. Cold start có thể gồm cấp runtime, tải package, chạy initialization code và thiết lập kết nối.

Các yếu tố ảnh hưởng:

- Kích thước package hoặc container image.
- Runtime và phiên bản runtime.
- Số lượng dependency cần nạp.
- Code chạy ở giai đoạn module initialization.
- VPC/network attachment và DNS.
- Secret retrieval và kết nối database.
- Concurrency burst và giới hạn tạo environment.
- Cơ chế provisioned concurrency hoặc minimum instances của nền tảng.

Cần đo riêng initialization duration và function execution duration nếu nền tảng cung cấp. Nếu chỉ đo tổng request duration, khó biết chậm do khởi tạo hay do logic nghiệp vụ.

Provisioned concurrency hoặc giữ warm instance có thể giảm cold start nhưng tăng chi phí và cần kiểm tra giới hạn scale. Cũng cần thiết kế function để có thể tạo nhiều execution environment đồng thời mà không gây trùng side effect hoặc vượt giới hạn dependency.

## 16. JVM, JIT và các runtime có quá trình warm-up

Một số runtime tối ưu dần sau khi ứng dụng chạy:

- JVM có thể cần class loading, JIT compilation và tối ưu code path.
- .NET có thể có chi phí JIT, assembly loading và initialization.
- JavaScript runtime có thể cần parse/compile module và tối ưu đường thực thi.
- Python hoặc các runtime khác có thể chịu chi phí import module, khởi tạo client và nạp model.

Một process có thể Ready rất sớm nhưng request đầu hoặc một số code path hiếm vẫn chậm. Vì vậy, test cần gọi các luồng quan trọng trong giai đoạn warm-up, không chỉ kiểm tra cổng HTTP mở.

Có thể dùng startup warm-up request, profile-guided optimization, ahead-of-time compilation hoặc cache module tùy runtime. Cần cân bằng thời gian khởi động với hiệu năng ổn định và footprint bộ nhớ.

Không nên loại bỏ mọi request đầu tiên khỏi báo cáo chỉ vì chúng chậm. Nếu người dùng thật có thể là người đầu tiên gọi một endpoint sau deploy, first-request latency là một phần của trải nghiệm và cần được đánh giá.

## 17. Tác động đến dependency và connection pool

Cold start của ứng dụng có thể tạo ra cold-start storm ở dependency. Ví dụ, khi 50 pod mới cùng khởi động, mỗi pod mở 20 database connections, database có thể nhận thêm 1.000 connection trong thời gian ngắn.

Cần theo dõi:

- Số kết nối được mở mỗi giây.
- Thời gian TLS và database handshake.
- Connection pool size và thời gian chờ connection.
- DNS lookup và service discovery.
- Retry storm khi dependency chưa sẵn sàng.
- Cache miss và query rate.
- Queue consumer rebalance và backlog.
- API rate limit của dịch vụ bên ngoài.

Một số biện pháp:

- Giới hạn pool size theo tổng số replica có thể chạy.
- Tạo kết nối theo nhu cầu thay vì mở tối đa ngay lúc startup.
- Dùng exponential backoff và jitter cho retry.
- Hạn chế concurrency của warm-up.
- Dùng connection proxy hoặc pooling service nếu phù hợp.
- Tạo readiness condition dựa trên dependency thực sự cần thiết.
- Tránh để tất cả instance thực hiện cùng một tác vụ nặng khi khởi động.

Cần tính tổng connection budget ở mức cluster, không chỉ từng pod. Một pool size hợp lý cho một pod có thể trở thành quá lớn khi autoscaler tăng lên hàng chục pod.

## 18. Xác định tiêu chí đạt và giới hạn tải

Trước khi chạy test, cần định nghĩa tiêu chí pass/fail. Ví dụ:

- p95 latency của luồng chính nằm dưới SLO.
- Error rate dưới ngưỡng cho phép.
- Throughput đạt arrival rate mục tiêu mà không backlog tăng liên tục.
- CPU và memory không duy trì saturation quá mức.
- Database connections còn trong quota.
- Cold-start duration p95 nằm trong ngân sách startup.
- Tỷ lệ request đầu thất bại không vượt ngưỡng.
- Sau scale out hoặc rollout, hệ thống trở lại SLO trong thời gian mục tiêu.

Ngưỡng cần dựa trên SLO, business impact và baseline thực tế. Không nên chọn một con số chung cho mọi dịch vụ.

Cần xác định capacity envelope: vùng tải mà hệ thống có thể phục vụ ổn định với dư địa cho biến động và một số lỗi thành phần. Capacity target thường nên thấp hơn điểm bắt đầu saturation để còn khả năng hấp thụ spike hoặc mất một replica.

## 19. Quy trình thực hiện một chiến dịch load và cold-start test

Một quy trình thực tế:

1. Xác định mục tiêu: kiểm tra tải đỉnh, startup sau deploy, scale out hoặc phục hồi.
2. Xác định phạm vi: service, dependency, region, node, version và loại request.
3. Lập workload model từ dữ liệu đã được phê duyệt hoặc production telemetry đã ẩn danh.
4. Định nghĩa trạng thái cold/warm và mốc timestamp cần đo.
5. Chọn load generator đủ năng lực và đặt gần topology cần mô phỏng.
6. Kiểm tra dữ liệu, quota, network và giới hạn an toàn trước khi test.
7. Chạy baseline ở tải thấp và warm fleet.
8. Chạy load test ở tải dự kiến và tải đỉnh.
9. Chạy cold-start test qua nhiều lần tạo instance.
10. Chạy spike hoặc scale-out test để đo thời gian bổ sung capacity.
11. Thu thập metric, trace, log và trạng thái autoscaler.
12. Phân tích bottleneck, tail latency, startup phases và dependency saturation.
13. Điều chỉnh cấu hình hoặc code, sau đó chạy lại đúng kịch bản.
14. Ghi lại artifact digest, cấu hình và kết quả để so sánh qua các lần phát hành.

Giữ môi trường test nhất quán giữa các lần chạy. Nếu thay image, CPU request, node type hoặc dữ liệu cùng lúc, khó xác định yếu tố nào tạo ra cải thiện.

## 20. Load generator cũng có thể trở thành bottleneck

Nếu load generator hết CPU, network hoặc connection, nó không tạo đủ tải và kết quả sẽ đánh giá thấp năng lực hệ thống. Cần theo dõi cả generator:

- CPU và memory của generator.
- Network bandwidth và packet rate.
- Số socket và connection.
- Số virtual users hoặc worker đang hoạt động.
- Arrival rate dự kiến so với thực tế.
- Thời gian chờ và lỗi của chính generator.
- Vị trí địa lý và network path đến hệ thống đích.

Có thể dùng nhiều generator phân tán để tạo tải lớn. Khi đó cần đồng bộ thời gian, phân bổ workload và tổng hợp metric nhất quán. Tránh để một generator tập trung tạo traffic qua một điểm mạng không đại diện cho người dùng thật.

Không dùng production làm mục tiêu cho load test nếu chưa có kế hoạch, giới hạn tốc độ, cửa sổ thực hiện và người chịu trách nhiệm. Load test có thể gây ảnh hưởng đến người dùng, dữ liệu, quota và dịch vụ phụ trợ.

## 21. Đọc kết quả và tìm bottleneck

Khi throughput không tăng dù tải tăng, cần tìm thành phần đã đạt giới hạn. Các dấu hiệu:

- CPU gần bão hòa hoặc bị throttling.
- Memory tăng liên tục, GC pause hoặc OOM.
- Disk I/O latency cao.
- Network throughput hoặc connection limit đạt ngưỡng.
- Database query latency, lock wait hoặc connection wait tăng.
- Queue depth tăng nhanh hơn tốc độ xử lý.
- Cache miss rate tăng làm nguồn dữ liệu bị quá tải.
- Autoscaler không tạo đủ instance hoặc node.
- Pod Pending do thiếu tài nguyên.
- Retry làm tăng tổng request đến dependency.

Đối với cold start, so sánh timeline giữa các instance. Nếu thời gian lớn nhất nằm ở image pull, tối ưu image/cache registry; nếu ở application initialization, profile code startup; nếu ở connection setup, kiểm tra DNS/TLS/database; nếu ở readiness, xác định probe đang chờ điều kiện nào.

Không tối ưu một metric riêng lẻ nếu nó chuyển bottleneck sang dependency khác. Ví dụ, tăng concurrency có thể giảm queue tại ứng dụng nhưng làm database quá tải.

## 22. Ví dụ: kiểm thử rollout có cold-start và scale-out

Giả sử một API chạy 4 replica, mỗi replica xử lý an toàn 100 request/giây. Tải bình thường là 250 request/giây và có thể tăng lên 500 request/giây trong một đợt cao điểm. Instance mới mất khoảng 45 giây từ lúc được tạo đến khi Ready.

Một kịch bản test:

1. Warm 4 replica và chạy baseline 250 request/giây.
2. Tăng tải lên 350 request/giây để kích hoạt autoscaling.
3. Ghi thời điểm autoscaler quyết định scale out.
4. Đo thời gian node/pod mới được tạo và Ready.
5. Theo dõi p95/p99, error rate và queue trong 45 giây chờ.
6. Khi replica mới nhận traffic, tiếp tục đo first-request latency và thời gian cache warm-up.
7. Tăng lên 500 request/giây và kiểm tra capacity ổn định.
8. Thực hiện rolling deployment trong cùng mức tải để xem cold-start của revision mới.
9. Giảm tải và quan sát scale-in, drain và thời gian phục hồi.

Nếu hệ thống không giữ được SLO trong 45 giây chờ, có thể cần tăng baseline replica, giữ warm capacity, điều chỉnh scaling threshold hoặc dùng queue để hấp thụ burst. Nếu pod Ready nhanh nhưng first-request latency cao, cần kiểm tra initialization, JIT, cache và connection pool.

Các con số chỉ là giả định minh họa. Kết luận phải dựa trên benchmark của ứng dụng, tải thật và capacity của dependency.

## 23. Các lỗi kiểm thử thường gặp

**Chỉ test warm fleet:** không đo được startup delay và first-request latency.

**Chỉ báo average:** che giấu tail latency và những lần cold start rất chậm.

**Không định nghĩa cold state:** mỗi lần test có trạng thái cache, image và dependency khác nhau nên kết quả khó so sánh.

**Tạo tải không giống người dùng:** một endpoint hoặc một key duy nhất làm cache hit và contention sai lệch.

**Generator không đủ tải:** hệ thống đích trông có vẻ nhanh vì load generator đã chạm giới hạn.

**Không đo autoscaler:** chỉ nhìn CPU ứng dụng mà không biết vì sao capacity mới đến chậm.

**Readiness quá sớm:** pod nhận traffic khi dependency hoặc initialization thiết yếu chưa sẵn sàng.

**Readiness quá muộn:** pod bị giữ ngoài traffic dù đã có thể phục vụ request cơ bản.

**Warm-up gây quá tải:** tất cả replica cùng nạp cache hoặc mở connection trong một khoảng ngắn.

**Không lặp lại:** một lần cold start không phản ánh phân bố thực tế.

**Không kiểm soát môi trường:** thay nhiều biến cùng lúc làm kết quả không thể quy nguyên nhân.

## 24. Checklist trước khi phát hành

Về mục tiêu và workload:

- [ ] Có SLO và tiêu chí pass/fail cho latency, throughput và error rate.
- [ ] Workload model phản ánh request rate, concurrency và mix nghiệp vụ.
- [ ] Có kịch bản load, spike hoặc soak phù hợp.
- [ ] Định nghĩa rõ cold instance, cold application và warm fleet.
- [ ] Dữ liệu test đại diện và không gây tác động ngoài phạm vi.

Về đo lường:

- [ ] Đo p50, p95, p99 và error rate.
- [ ] Đo throughput, queue depth và in-flight requests.
- [ ] Đo provisioning, startup, readiness và first-request latency riêng.
- [ ] Theo dõi CPU, memory, network, disk và dependency.
- [ ] Kiểm tra load generator không phải bottleneck.
- [ ] Lặp lại cold start đủ số lần và báo cáo phân bố.

Về triển khai:

- [ ] Readiness và startup probes phù hợp với startup behavior.
- [ ] Image/package và initialization được tối ưu theo số liệu.
- [ ] Cache warming có rate limit và không gây đỉnh tải dependency.
- [ ] Connection pool phù hợp với tổng số replica có thể chạy.
- [ ] Autoscaling có đủ headroom trong thời gian provisioning.
- [ ] Rollout được test ở tải đại diện và có theo dõi cold-start.

Sau test:

- [ ] Bottleneck và nguyên nhân cold start được xác định.
- [ ] Kết quả được gắn với artifact digest và cấu hình cụ thể.
- [ ] SLO được đáp ứng cả khi warm và trong giai đoạn khởi động đã định.
- [ ] Có quyết định capacity, min replicas hoặc warm pool dựa trên dữ liệu.
- [ ] Các giới hạn và rủi ro còn lại được ghi nhận trước phát hành.

## Kết luận

Load testing cho biết hệ thống xử lý tải ra sao; cold-start testing cho biết người dùng và dependency chịu ảnh hưởng thế nào khi instance, process, runtime hoặc cache vừa được khởi tạo. Cần định nghĩa trạng thái cold/warm, mô phỏng workload thực tế, đo latency theo percentile, throughput, lỗi, saturation và từng giai đoạn startup. Kiểm thử trong lúc scale out và rolling deployment giúp phát hiện khoảng trống capacity, retry storm, cache miss và connection burst.

Một dịch vụ chỉ được xem là sẵn sàng phát hành khi không chỉ đáp ứng tải trên fleet đã warm mà còn có hành vi khởi động và bổ sung capacity nằm trong ngân sách SLO. Kết quả cần được lặp lại, gắn với artifact và cấu hình cụ thể, rồi dùng để điều chỉnh resource request, readiness, autoscaling, cache warming và chiến lược rollout.
