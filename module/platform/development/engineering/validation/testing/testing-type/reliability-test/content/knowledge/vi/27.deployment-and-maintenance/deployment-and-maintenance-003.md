# Readiness, liveness và ảnh hưởng đến việc điều phối lưu lượng

## Mục tiêu

Trong một hệ thống phân tán, một tiến trình đang chạy chưa chắc đã sẵn sàng nhận request; một instance chưa sẵn sàng cũng không nhất thiết cần khởi động lại. Readiness và liveness là hai loại kiểm tra sức khỏe có mục đích khác nhau. Readiness cho biết instance có nên nhận traffic hay không. Liveness cho biết tiến trình có còn hoạt động đủ tốt để tiếp tục hay cần được khởi động lại. Nhiều nền tảng còn có startup probe để dành thời gian cho ứng dụng khởi động trước khi áp dụng hai kiểm tra còn lại.

Cấu hình sai probe có thể gây ra hai loại sự cố trái ngược. Nếu readiness quá dễ đạt, traffic được gửi tới instance chưa khởi tạo xong hoặc dependency chưa sẵn sàng. Nếu readiness quá nghiêm ngặt, instance khỏe có thể liên tục bị loại khỏi load balancer, làm giảm capacity và đẩy tải sang các instance còn lại. Nếu liveness kiểm tra dependency bên ngoài, một sự cố database có thể khiến toàn bộ application instance restart cùng lúc, tạo restart storm và làm sự cố lan rộng.

Bài học này thuộc chương **Triển khai và bảo trì** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung giải thích semantics của readiness, liveness và startup probe; cách chúng tác động tới endpoint, load balancer, rollout và traffic routing; cách đặt ngưỡng, thời gian và phạm vi kiểm tra; cùng các kịch bản xác minh trong kiểm thử độ tin cậy. Mục tiêu là bảo đảm traffic chỉ được chuyển tới instance đủ điều kiện, đồng thời cơ chế tự phục hồi không làm tình hình xấu hơn.

## 1. Phân biệt readiness, liveness và startup probe

Ba loại probe thường được dùng để trả lời ba câu hỏi khác nhau.

| Probe | Câu hỏi | Khi thất bại thường dẫn tới | Không nên dùng để |
|---|---|---|---|
| Readiness | Instance có thể nhận traffic mới ngay lúc này không? | Đánh dấu instance chưa sẵn sàng và ngừng route traffic tới nó | Yêu cầu restart process chỉ vì dependency tạm thời lỗi |
| Liveness | Process có còn hoạt động và có thể tự tiếp tục không? | Restart container/process theo chính sách nền tảng | Kiểm tra mọi dependency hoặc mọi giao dịch nghiệp vụ |
| Startup | Ứng dụng đã hoàn tất giai đoạn khởi động chưa? | Tạm hoãn readiness/liveness cho tới khi startup probe thành công | Thay thế readiness trong suốt vòng đời vận hành |

### Readiness

Readiness phản ánh khả năng nhận thêm công việc. Một instance có thể đang chạy nhưng chưa sẵn sàng vì:
- Chưa nạp cấu hình hoặc dữ liệu cần thiết.
- Chưa hoàn tất migration hoặc warm-up bắt buộc.
- Chưa đăng ký vào service discovery.
- Worker pool hoặc connection pool chưa khởi tạo.
- Đang drain để shutdown hoặc bảo trì.
- Đã vượt giới hạn nội bộ và tạm thời không thể nhận thêm request.

Khi readiness thất bại, nền tảng điều phối thường đánh dấu endpoint không sẵn sàng và ngừng gửi traffic mới tới instance đó. Hành vi chính xác phụ thuộc nền tảng, service mesh, ingress và load balancer; cần kiểm tra đường đi thực tế thay vì giả định mọi thành phần cập nhật tức thời.

Readiness không nhất thiết có nghĩa ứng dụng bị lỗi. Một instance đang drain trước khi rollout có thể chủ động chuyển sang not ready để không nhận request mới, trong khi vẫn hoàn tất request đang chạy.

### Liveness

Liveness phản ánh tiến trình có còn hoạt động theo cách có thể phục hồi nội bộ hay không. Ví dụ:
- Event loop bị deadlock.
- Main worker không còn tiến triển.
- Process bị kẹt và không xử lý được công việc.
- Internal watchdog phát hiện trạng thái không thể tự phục hồi.

Khi liveness thất bại đủ số lần theo cấu hình, nền tảng có thể restart container hoặc process. Restart có chi phí: request đang chạy có thể bị ngắt, cache mất, connection phải tạo lại và tải chuyển sang instance khác. Vì vậy, liveness phải phát hiện trạng thái process thực sự không thể tiếp tục, không phải mọi lỗi tạm thời.

### Startup

Startup probe dành cho ứng dụng có thời gian khởi động dài hoặc không ổn định. Khi startup probe chưa thành công, nền tảng có thể trì hoãn việc thực hiện readiness và liveness theo semantics của nền tảng đó. Điều này tránh liveness đánh giá process là treo chỉ vì ứng dụng cần thời gian nạp dữ liệu hoặc khởi tạo runtime.

Startup cần có giới hạn thời gian hợp lý. Nếu probe không bao giờ thành công, hệ thống phải tạo tín hiệu rõ ràng về startup failure thay vì giữ instance ở trạng thái không xác định vô thời hạn.

## 2. Readiness tác động tới traffic routing như thế nào?

Readiness thường tham gia vào chuỗi điều phối traffic:

~~~text
Ứng dụng khởi động
       |
       v
Startup probe thành công
       |
       v
Readiness probe kiểm tra
       |
   +---+---+
   |       |
Ready   Not ready
   |       |
   v       v
Endpoint  Không nhận traffic mới
được công bố
   |
   v
Service discovery / load balancer / ingress
   |
   v
Request được route tới instance
~~~

Khi readiness chuyển từ success sang failure:
1. Nền tảng nhận kết quả probe.
2. Trạng thái endpoint được cập nhật.
3. Service discovery hoặc endpoint controller truyền thay đổi.
4. Proxy/load balancer cập nhật danh sách backend.
5. Request mới được route tới các endpoint còn đủ điều kiện.

Các bước có thể có độ trễ. Trong khoảng hội tụ, một số proxy có thể vẫn giữ endpoint cũ. Do đó, readiness failure không bảo đảm mọi request đang bay lập tức dừng lại. Cần có timeout, retry an toàn, graceful handling và drain để bảo vệ request đang xử lý.

### Readiness không phải công tắc tức thời

Kiểm thử cần đo thời gian từ khi ứng dụng trả readiness failure tới khi traffic thực tế ngừng được gửi tới instance. Độ trễ có thể đến từ:
- Probe interval và timeout.
- Failure threshold.
- Chu kỳ cập nhật endpoint.
- Cache service discovery.
- Thời gian đồng bộ giữa control plane và data plane.
- Keep-alive connection hoặc connection pool ở proxy.
- Request đã được gửi trước khi endpoint bị loại.

Không kết luận routing đã dừng chỉ vì dashboard báo NotReady. Hãy quan sát access log, request counter theo instance, proxy endpoint state và synthetic request qua đường traffic thực tế.

## 3. Readiness không đồng nghĩa với sức khỏe của mọi dependency

Một ứng dụng có thể phụ thuộc vào database, cache, broker, identity provider và dịch vụ ngoài. Nếu readiness kiểm tra tất cả dependency theo kiểu “chỉ cần một dependency lỗi là not ready”, một sự cố dependency dùng chung có thể làm toàn bộ instance bị loại khỏi routing.

Ví dụ:
- Database tạm thời không khả dụng.
- Tất cả instance cùng đánh readiness vào database.
- Readiness của tất cả instance thất bại.
- Load balancer không còn backend nhận traffic.
- Request mới bị từ chối ở toàn hệ thống dù một số chức năng đọc cache hoặc fallback vẫn có thể hoạt động.

Cần phân biệt:
- **Process readiness:** ứng dụng đã khởi tạo và có thể tiếp nhận request.
- **Operation readiness:** một operation cụ thể có thể thực hiện.
- **Dependency health:** trạng thái của một dependency.
- **Business readiness:** hành trình nghiệp vụ quan trọng có thể hoàn tất.

Một dependency có thể ảnh hưởng tới một số operation nhưng không ảnh hưởng tới toàn service. Thay vì loại toàn bộ instance, có thể dùng circuit breaker, fallback, per-route routing, admission control hoặc trả lỗi có kiểm soát cho đúng operation.

### Chọn dependency nào đưa vào readiness

Chỉ đưa một dependency vào readiness khi thiếu nó khiến instance không thể phục vụ bất kỳ traffic nào mà instance được phép nhận. Nếu dependency chỉ cần cho một route tùy chọn, readiness toàn instance có thể quá rộng.

Hãy ghi:
- Operation nào cần dependency.
- Có fallback hay không.
- Fallback có đáp ứng SLO không.
- Dependency failure có tạm thời hay khiến process không thể tự phục hồi.
- Việc loại instance có làm giảm capacity toàn hệ thống nguy hiểm hơn không.

Không dùng liveness để restart toàn bộ instance khi dependency dùng chung bị lỗi. Khi đó, restart không sửa được nguyên nhân và có thể tạo thêm tải reconnect.

## 4. Thiết kế endpoint probe rõ ràng

Probe endpoint nên có semantics rõ, phản hồi nhanh, an toàn và ít phụ thuộc. Không nên dùng một endpoint duy nhất để trả “healthy” cho mọi khía cạnh nếu không thể biết chính xác nó đang xác minh điều gì.

Một thiết kế có thể gồm:

- Endpoint liveness chỉ xác minh process và vòng lặp xử lý còn tiến triển.
- Endpoint readiness xác minh điều kiện nội bộ để nhận request mới.
- Endpoint startup xác minh các bước khởi tạo bắt buộc đã hoàn tất.
- Endpoint dependency diagnostics riêng để theo dõi database, broker hoặc nhà cung cấp ngoài.
- Synthetic transaction riêng để kiểm tra hành trình nghiệp vụ đầy đủ.

### Probe nên tránh

- Truy vấn nặng hoặc scan dữ liệu lớn.
- Thực hiện giao dịch có side effect mỗi vài giây.
- Gọi chuỗi dependency dài có thể tạo tải dây chuyền.
- Chờ vô hạn một lock hoặc thread pool.
- Trả kết quả cache cũ mà không kiểm tra freshness.
- Dùng cùng một endpoint nặng cho liveness và readiness.
- Tiết lộ secret hoặc thông tin hạ tầng nhạy cảm trong response.

Probe cần có timeout ngắn và giới hạn tài nguyên. Nếu probe bị treo, nền tảng có thể coi là failure; nếu endpoint probe tự chiếm hết thread pool, chính việc kiểm tra có thể làm ứng dụng mất khả năng phục vụ.

### Response contract

Nên quy định rõ:
- HTTP status hoặc mã kết quả tương đương.
- Payload tối thiểu nếu cần.
- Timeout và deadline.
- Cách biểu diễn degraded, not ready và unknown.
- Thông tin correlation để truy vết.
- Không chứa credential, token hoặc dữ liệu người dùng.

Không dựa vào body có chữ “healthy” nếu nền tảng chỉ kiểm tra status code. Hành vi đánh giá response phải khớp với cấu hình probe.

## 5. Cấu hình interval, timeout và failure threshold

Một probe thường có các tham số:
- **Period/interval:** khoảng cách giữa hai lần kiểm tra.
- **Timeout:** thời gian tối đa chờ một lần probe.
- **Failure threshold:** số lần thất bại liên tiếp trước khi đổi trạng thái.
- **Success threshold:** số lần thành công liên tiếp cần để phục hồi trạng thái trong một số nền tảng.
- **Initial delay/startup budget:** thời gian dành cho khởi tạo.
- **Probe path/port/command:** endpoint hoặc lệnh được kiểm tra.

Các tham số này quyết định độ nhạy và thời gian phản ứng.

Ví dụ, nếu readiness được kiểm tra mỗi 5 giây, timeout 2 giây và cần 3 lần thất bại liên tiếp, thời gian loại endpoint sẽ gồm cả thời gian chờ tới các lần probe và độ trễ cập nhật routing. Không thể chỉ lấy 5 nhân 3 rồi coi đó là thời gian chính xác; cần đo từ timeline thực tế.

### Cân bằng phát hiện nhanh và tránh dao động

- Interval quá ngắn làm tăng probe traffic và nhạy với spike ngắn.
- Timeout quá dài có thể giữ request probe và thread lâu.
- Failure threshold quá thấp có thể loại instance vì một lỗi thoáng qua.
- Threshold quá cao có thể giữ traffic trên instance đã lỗi.
- Success threshold quá thấp có thể đưa instance trở lại routing quá sớm.

Ngưỡng nên dựa trên SLI, latency bình thường, độ biến động và thời gian chấp nhận được để loại/khôi phục endpoint. Kiểm thử cả spike ngắn, lỗi kéo dài và phục hồi chập chờn.

## 6. Startup probe và ứng dụng khởi động lâu

Ứng dụng có thể cần thời gian để:
- Nạp cấu hình và secret.
- Tải model hoặc dữ liệu tham chiếu.
- Tạo connection pool.
- Hoàn tất migration hoặc kiểm tra schema.
- Khởi tạo cache.
- Khôi phục consumer offset.
- Warm-up runtime hoặc JIT.
- Đăng ký service và hoàn thành handshake.

Nếu liveness bắt đầu quá sớm, process có thể bị restart lặp lại dù đang khởi động bình thường. Startup probe giúp dành một ngân sách thời gian cho giai đoạn này.

### Kiểm tra startup

- Đo thời gian khởi động ở trạng thái lạnh và nóng.
- Xác định các bước bắt buộc và bước có thể hoàn tất sau khi nhận traffic.
- Kiểm tra startup probe không báo success trước khi ứng dụng có thể đáp ứng readiness.
- Kiểm tra startup failure khi một bước bắt buộc bị treo.
- Kiểm tra ứng dụng không bị restart liên tục do startup budget quá ngắn.
- Kiểm tra readiness/liveness bắt đầu đúng thời điểm sau startup.

Không kéo dài startup timeout để che giấu một lỗi khởi tạo không thể phục hồi. Nếu startup không hoàn tất, cần log và alert đủ rõ để phân biệt lỗi cấu hình, dependency và process deadlock.

## 7. Liveness sai có thể tạo restart storm

Restart storm xảy ra khi nhiều instance cùng bị liveness đánh dấu thất bại và restart trong một khoảng thời gian ngắn. Nó có thể làm giảm capacity, tạo tải khởi động, reconnect và cache warm-up, rồi tiếp tục khiến các instance còn lại quá tải.

### Nguyên nhân phổ biến

- Liveness gọi dependency dùng chung đang lỗi.
- Probe timeout ngắn hơn độ trễ bình thường trong giờ cao điểm.
- Endpoint liveness cần thread pool đang bị bão hòa.
- Garbage collection hoặc stop-the-world pause gây probe timeout.
- CPU throttling khiến probe không được schedule kịp.
- Tất cả instance có cùng chu kỳ probe và cùng điều kiện lỗi.
- Restart không có jitter hoặc rollout đồng thời.

### Hành vi mong đợi

Liveness chỉ nên thất bại khi process thực sự không thể tự phục hồi. Khi dependency ngoài lỗi nhưng process vẫn hoạt động, readiness hoặc circuit breaker có thể phản ánh tác động phù hợp; không nên restart toàn bộ process chỉ để thử lại dependency.

Kiểm thử cần quan sát:
- Số lần restart và lý do.
- Số instance ready theo thời gian.
- Capacity còn lại trong suốt sự cố.
- Tải reconnect và warm-up.
- Request lỗi do endpoint bị loại.
- Thời gian hệ thống trở lại đủ capacity.

Nếu restart là hành động phục hồi hợp lệ, cần có giới hạn restart, backoff và cảnh báo để tránh vòng lặp vô hạn.

## 8. Readiness, graceful shutdown và connection draining

Trong rollout hoặc bảo trì, instance cần ngừng nhận request mới trước khi process kết thúc. Một quy trình shutdown an toàn thường gồm:

1. Đánh dấu instance not ready.
2. Chờ routing và load balancer ngừng gửi request mới.
3. Drain hoặc hoàn tất request đang chạy trong thời hạn.
4. Dừng nhận công việc mới từ queue/consumer.
5. Hoàn tất hoặc hủy task theo chính sách.
6. Đóng connection, worker và tài nguyên.
7. Kết thúc process.

Nếu process dừng ngay khi readiness đổi trạng thái, request đang bay có thể bị reset. Nếu readiness không chuyển not ready, traffic mới có thể tiếp tục tới instance đang shutdown.

### Connection draining

Load balancer có thể có keep-alive connection hoặc HTTP/2 connection đã mở. Dù endpoint đã bị loại khỏi danh sách backend, connection hiện có có thể vẫn gửi request tùy chính sách. Cần xác minh:
- Thời gian drain.
- Hành vi với request mới trên connection cũ.
- Timeout graceful shutdown.
- Request đang streaming hoặc upload.
- Worker đang xử lý task bất đồng bộ.
- Hành vi khi deadline drain hết.

Không giả định readiness failure tự kết thúc mọi kết nối hiện hữu. Ứng dụng và proxy cần phối hợp graceful shutdown.

## 9. Readiness ảnh hưởng tới rollout và autoscaling

Trong rolling deployment, readiness quyết định khi nào phiên bản mới được xem là đủ điều kiện nhận traffic và khi nào phiên bản cũ có thể bị thay thế.

Nếu readiness quá dễ đạt:
- Traffic chuyển sang phiên bản mới trước khi cache hoặc dependency sẵn sàng.
- Lỗi khởi tạo xuất hiện dưới tải thật.
- Nhiều instance cũ bị thay trước khi instance mới đủ capacity.

Nếu readiness quá khó đạt:
- Rollout bị kẹt.
- Capacity mới không được đưa vào phục vụ.
- Autoscaler hoặc deployment controller có thể giữ nhiều instance ở trạng thái không ready.
- Các instance cũ tiếp tục gánh tải lâu hơn dự kiến.

### Kiểm tra rolling update

- Phiên bản mới không nhận traffic trước khi readiness đạt.
- Phiên bản cũ chỉ drain khi phiên bản mới đủ capacity theo rollout policy.
- Deployment không vượt giới hạn unavailable đã định.
- Một instance not ready không làm toàn bộ service mất endpoint nếu vẫn còn capacity.
- Rollback hoạt động khi readiness không đạt trong thời hạn.
- Readiness của instance mới không bị đánh dấu healthy nhờ một dependency hoặc cache cũ không đại diện.

### Autoscaling

Readiness và liveness cũng ảnh hưởng tới cách quan sát capacity. Một pod đang chạy nhưng not ready không đóng góp capacity phục vụ. Autoscaler có thể cần metric khác để quyết định scale; không nên giả định số replica Running bằng số replica có thể nhận traffic.

Theo dõi riêng:
- Desired replicas.
- Running replicas.
- Ready replicas.
- Endpoints được công bố.
- Capacity thực tế và request rate.
- Pending/terminating replicas.
- Scale-up delay và readiness delay.

## 10. Phục hồi một phần và dependency dùng chung

Một dependency có thể phục hồi không đồng đều giữa node, zone hoặc operation. Readiness probe toàn instance có thể che khuất khác biệt đó.

Ví dụ:
- Read path hoạt động nhưng write path chưa sẵn sàng.
- Một replica database đã khỏe, các replica khác còn lag.
- Broker nhận kết nối nhưng consumer group chưa ổn định.
- Identity provider trả health success nhưng token issuance còn lỗi.
- Một region hoạt động, region khác chưa cập nhật DNS.

Cần xác định instance phục vụ operation nào và routing có thể phân biệt operation hay không. Nếu không, readiness cần phản ánh mức sẵn sàng tối thiểu cho toàn bộ traffic mà instance có thể nhận.

Không đặt readiness quá rộng nếu hệ thống có fallback cho một số chức năng; nhưng cũng không tuyên bố ready khi các request mà instance nhận chắc chắn sẽ thất bại.

### Probe và circuit breaker

Readiness thường là tín hiệu về khả năng nhận traffic của instance; circuit breaker bảo vệ một lời gọi hoặc dependency cụ thể. Hai cơ chế có thể bổ sung:
- Circuit breaker mở để ngừng gọi dependency đang lỗi.
- Fallback tiếp tục phục vụ một số request.
- Readiness vẫn thành công nếu instance còn phục vụ được các operation được phép.
- Nếu dependency là bắt buộc cho mọi operation, readiness có thể chuyển not ready.

Cần kiểm tra tránh vòng phản hồi: dependency lỗi làm readiness fail; tất cả instance bị loại; traffic bị dồn hoặc không còn backend; probe lại càng khó thành công. Cũng cần tránh liveness restart process hàng loạt khi circuit breaker đang mở.

## 11. Thiết kế ma trận kiểm thử readiness/liveness

Mỗi test case nên xác định trạng thái đầu, fault, kết quả probe, hành vi routing và tiêu chí phục hồi.

| Kịch bản | Probe dự kiến | Routing/recovery cần xác minh |
|---|---|---|
| Ứng dụng đang startup | Startup chưa thành công; readiness/liveness được trì hoãn theo thiết kế | Không nhận traffic sớm, không restart do khởi động hợp lệ |
| Instance healthy | Readiness và liveness thành công | Instance có trong endpoint set |
| Instance không sẵn sàng nội bộ | Readiness thất bại | Traffic mới ngừng route tới instance |
| Process deadlock | Liveness thất bại sau threshold | Process restart theo policy; capacity còn lại đủ |
| Dependency dùng chung lỗi | Dependency check/alert phản ánh lỗi | Không restart toàn bộ instance nếu process vẫn sống |
| Một operation lỗi | Readiness theo phạm vi thiết kế | Operation bị xử lý bằng breaker/fallback hoặc route phù hợp |
| Probe endpoint treo | Timeout được ghi nhận | Không giữ thread vô hạn; trạng thái đổi đúng threshold |
| Probe trả stale success | Freshness check phát hiện dữ liệu cũ | Không route nhầm vào instance chưa sẵn sàng |
| Recovery chập chờn | Success/failure xen kẽ | Không flapping quá mức |
| Rolling update | Instance mới chỉ Ready sau điều kiện startup | Traffic chuyển dần, capacity không tụt dưới ngưỡng |
| Graceful shutdown | Readiness chuyển NotReady trước khi dừng | Request đang chạy được drain trong deadline |
| Telemetry mất | No-data/unknown được phân biệt | Không coi mất quan sát là healthy |

### Test case mẫu

**ID:** PROBE-ROUTING-01

**Mục tiêu:** xác minh instance chỉ nhận traffic sau khi readiness thành công và được loại khỏi routing khi không còn sẵn sàng.

**Tiền điều kiện:**
- Có ít nhất hai instance trong môi trường thử.
- Access log và request counter có thể phân biệt từng instance.
- Probe interval, timeout và threshold đã được ghi.
- Có endpoint readiness và liveness riêng.
- Load balancer/service discovery có thể quan sát endpoint state.

**Thực hiện:**
1. Chờ cả hai instance startup và readiness thành công.
2. Gửi request tổng hợp và xác nhận traffic được phân phối tới hai instance.
3. Làm instance A mất điều kiện readiness nhưng giữ process hoạt động.
4. Ghi thời điểm readiness failure và thời điểm request cuối cùng được route tới A.
5. Tiếp tục gửi request qua load balancer và xác minh instance B nhận traffic.
6. Khôi phục điều kiện readiness của A.
7. Đo thời gian A được thêm lại vào endpoint set và nhận traffic.
8. Dừng graceful instance A và xác minh drain.
9. Gỡ fault, kiểm tra SLI và trạng thái cuối.

**Tiêu chí đạt:**
- Instance chưa ready không nhận traffic mới sau thời gian hội tụ đã định.
- Liveness không restart instance chỉ vì readiness failure.
- Instance khỏe còn lại không bị quá tải ngoài ngưỡng.
- Instance A chỉ được route lại sau khi readiness đạt theo threshold.
- Shutdown drain request đang chạy theo deadline.
- Không có request hoặc task bị mất ngoài chính sách.
- Timeline probe, endpoint và routing có đủ bằng chứng.

## 12. Đo độ trễ điều phối và tác động tới SLI/SLO

Probe không chỉ cần đúng trạng thái mà còn phải phản ứng đủ nhanh. Đo các mốc:

- T0: điều kiện khiến instance không sẵn sàng bắt đầu.
- T1: lần probe đầu tiên thất bại.
- T2: probe đạt failure threshold.
- T3: endpoint được cập nhật not ready.
- T4: proxy/load balancer ngừng route request mới.
- T5: instance phục hồi điều kiện readiness.
- T6: probe đạt success threshold.
- T7: endpoint được công bố lại.
- T8: traffic thực tế quay lại instance.

Từ timeline có thể đo:
- Detection delay: T2 - T0.
- Endpoint propagation delay: T3 - T2.
- Traffic drain delay: T4 - T3.
- Recovery detection delay: T6 - T5.
- Re-admission delay: T8 - T7.

Các giá trị phải đo trên hệ thống thực tế. Probe interval và threshold chỉ giúp ước lượng; control plane, proxy và connection reuse có thể làm thời gian khác dự kiến.

### Tác động tới SLI

Trong lúc một instance bị loại:
- Success ratio của request cần được duy trì bởi capacity còn lại.
- p95/p99 latency có thể tăng do traffic dồn vào các instance khác.
- Queue age có thể tăng nếu worker capacity giảm.
- Error ratio có thể tăng nếu routing còn gửi request tới instance not ready.
- Thời gian phục hồi service có thể dài hơn thời gian probe báo healthy.

Một probe đạt không có nghĩa SLO đã phục hồi. Đo SLI ở cấp caller và hành trình nghiệp vụ trong suốt quá trình loại endpoint, phục hồi và đưa traffic trở lại.

### Capacity headroom

Nếu service có 4 instance và một instance bị loại, 3 instance còn lại cần đủ capacity cho traffic hiện tại. Nếu không, readiness có thể làm đúng việc nhưng toàn hệ thống vẫn suy giảm vì thiếu headroom. Kiểm thử cần đo cả số ready replica và saturation của phần còn lại.

## 13. Kiểm tra alert, log và bằng chứng vận hành

Probe state cần được quan sát như một phần của reliability signal. Các cảnh báo hữu ích có thể gồm:
- Instance not ready kéo dài.
- Startup không hoàn tất trong ngân sách.
- Liveness failure hoặc restart tăng bất thường.
- Ready replica thấp hơn mức tối thiểu.
- Endpoint propagation chậm.
- Readiness flapping.
- Tất cả instance cùng not ready.
- Probe endpoint timeout hoặc no-data.
- Rollout bị kẹt do readiness.

Log và metric nên cung cấp:
- Instance/pod ID và version.
- Probe type và kết quả.
- Failure reason có phân loại.
- Timestamp và duration.
- Threshold/interval config version.
- Endpoint membership trước/sau.
- Request count theo instance.
- Restart count và termination reason.
- SLI caller trong cùng cửa sổ.

Không ghi secret hoặc dữ liệu cá nhân vào probe response/log. Cần tránh log mỗi lần probe thành công ở mức gây nhiễu; có thể dùng metric và log tập trung khi state chuyển đổi hoặc khi lỗi kéo dài.

## 14. Tiêu chí đạt/rớt và điều kiện dừng

Một cấu hình probe có thể được xem là đạt khi:
- Startup probe cho đủ thời gian khởi tạo nhưng vẫn phát hiện startup failure.
- Readiness chỉ thành công khi instance có thể nhận loại traffic được route tới nó.
- Readiness failure loại endpoint trong thời gian hội tụ đã xác định.
- Liveness chỉ restart process khi process thực sự không thể tiếp tục.
- Dependency failure không gây restart storm ngoài thiết kế.
- Probe timeout và no-data được xử lý rõ ràng.
- Recovery cần đủ số lần thành công và không flapping.
- Rolling update duy trì capacity tối thiểu.
- Graceful shutdown ngừng traffic mới và drain request đang chạy.
- SLI caller đáp ứng mục tiêu trong các tình huống loại/đưa lại endpoint.

Dừng hoặc abort thí nghiệm nếu:
- Số ready instance xuống dưới ngưỡng an toàn.
- Request lỗi hoặc latency vượt stop condition.
- Probe gây tải đáng kể lên dependency.
- Restart storm xuất hiện.
- Traffic bị route tới môi trường ngoài phạm vi.
- Không còn telemetry đủ để xác định endpoint state.
- Cơ chế rollback hoặc cleanup không hoạt động.

Điều kiện dừng cần được xác định trước, có owner và hành động cụ thể. Không tiếp tục tạo fault chỉ để đạt đủ số mẫu khi hệ thống đã vượt giới hạn an toàn.

## 15. Những sai lầm thường gặp

**Dùng readiness và liveness như cùng một kiểm tra.** Một instance không sẵn sàng có thể chỉ cần ngừng nhận traffic, không cần restart.

**Đưa mọi dependency vào liveness.** Dependency dùng chung lỗi có thể khiến tất cả process restart đồng thời. Liveness nên tập trung vào khả năng tự tiếp tục của process.

**Readiness quá nông.** Endpoint trả 200 ngay khi process mở port dù worker hoặc cấu hình chưa sẵn sàng. Kiểm tra điều kiện thực sự cần cho traffic.

**Readiness quá rộng.** Một dependency tùy chọn lỗi làm toàn bộ instance bị loại. Xác định phạm vi operation và fallback.

**Probe timeout quá ngắn.** Spike latency hoặc CPU throttling gây trạng thái chập chờn. Chọn threshold theo phân phối bình thường và SLO.

**Probe quá nặng.** Health check tạo truy vấn hoặc tải đáng kể, làm dependency suy giảm. Dùng phép kiểm tra nhẹ và có budget.

**Coi NotReady là request đang chạy đã dừng.** Request trên connection hiện có có thể vẫn tiếp tục. Dùng graceful drain và deadline.

**Coi Running là Ready.** Process đang chạy chưa chắc đã nằm trong endpoint set hoặc có thể phục vụ. Theo dõi ready replica riêng.

**Đóng rollout khi chỉ có một instance ready.** Phiên bản mới có thể chưa đủ capacity. Xác minh số ready và policy rollout.

**Không đo thời gian propagation.** Dashboard probe đổi trạng thái nhưng load balancer có thể cập nhật chậm. Đo request routing thực tế.

**Không phân biệt no-data với success.** Collector mất dữ liệu có thể khiến probe trông như khỏe. Theo dõi freshness và collection health.

## 16. Checklist kiểm tra readiness, liveness và routing

- [ ] Readiness, liveness và startup có mục đích riêng và được mô tả.
- [ ] Endpoint probe kiểm tra đúng điều kiện cần thiết, phản hồi nhanh và an toàn.
- [ ] Readiness không phụ thuộc quá rộng vào dependency tùy chọn.
- [ ] Liveness không restart process chỉ vì dependency dùng chung tạm thời lỗi.
- [ ] Startup budget phù hợp với thời gian khởi tạo thực tế.
- [ ] Interval, timeout, failure/success threshold có cơ sở từ SLI và baseline.
- [ ] Probe no-data, stale result và timeout được phân biệt.
- [ ] Endpoint membership và traffic routing được quan sát độc lập.
- [ ] Đo thời gian từ probe failure tới khi traffic ngừng tới instance.
- [ ] Đo thời gian từ recovery tới khi instance nhận traffic trở lại.
- [ ] Kiểm tra connection reuse và request đang bay trong giai đoạn drain.
- [ ] Rolling update duy trì capacity và rollback đúng khi readiness fail.
- [ ] Autoscaling phân biệt Running, Ready và capacity thực tế.
- [ ] Dependency failure không tạo restart storm hoặc readiness cascade.
- [ ] Graceful shutdown drain request và task trong deadline.
- [ ] SLI/SLO của caller được xác minh trong suốt quá trình.
- [ ] Alert, log, metric và timeline đủ để truy nguyên.
- [ ] Stop condition, cleanup và bằng chứng được gắn với Experiment ID.

Readiness và liveness ảnh hưởng trực tiếp tới việc instance được đưa vào hoặc rút khỏi đường đi của traffic. Khi probe phản ánh đúng khả năng phục vụ, liveness chỉ xử lý tình trạng process không thể tự phục hồi, startup có đủ ngân sách và routing được kiểm tra bằng request thực tế, hệ thống có thể triển khai, thay thế và phục hồi instance mà không tạo ra gián đoạn hoặc restart storm không cần thiết.
