# Xác định kiểm tra sức khỏe và điều kiện chuyển lưu lượng

Một bản phát hành có thể triển khai thành công nhưng vẫn chưa sẵn sàng nhận người dùng. Container đã chạy, tiến trình trả lời HTTP và deployment controller báo `Available` chưa đủ để chứng minh ứng dụng xử lý giao dịch đúng, kết nối đến dependency ổn định hoặc đáp ứng SLI/SLO. Nếu chuyển toàn bộ lưu lượng ngay khi instance vừa khởi động, lỗi cấu hình, migration, cache lạnh hoặc thiếu capacity có thể ảnh hưởng toàn bộ khách hàng.

Kiểm tra sức khỏe (health checks) cung cấp tín hiệu về trạng thái của ứng dụng và các luồng nghiệp vụ. Điều kiện chuyển lưu lượng (traffic-shifting criteria) xác định khi nào một phiên bản mới được nhận một phần hoặc toàn bộ request. Hai phần cần được thiết kế cùng nhau: health checks phải đo đúng điều cần bảo vệ; traffic policy phải dùng các tín hiệu đó để quyết định tiếp tục, tạm dừng hoặc quay lui.

Trong module `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, việc xác định health checks và điều kiện chuyển lưu lượng là một phần của chuẩn bị phát hành an toàn. Dịch vụ cần có owner, SLI/SLO, dashboard, cảnh báo, runbook và quy trình ứng phó sự cố. Operational Readiness Review (ORR) cần xem bằng chứng cho thấy phiên bản mới chỉ nhận traffic khi đạt tiêu chí, có thể dừng rollout khi có dấu hiệu xấu và có phương án khôi phục phù hợp.

## 1. Mục đích của health checks trong một lần phát hành

Health check là phép kiểm tra có thể lặp lại để đánh giá một thành phần có đáp ứng một điều kiện sức khỏe xác định hay không. Kết quả có thể được dùng bởi load balancer, orchestrator, service discovery, deployment controller hoặc hệ thống giám sát.

Một lần phát hành cần trả lời ba câu hỏi khác nhau:

1. **Ứng dụng đã khởi động đủ để bắt đầu kiểm tra chưa?** Runtime có hoàn tất khởi tạo, nạp cấu hình và mở các tài nguyên bắt buộc không?
2. **Instance có thể nhận request mới ngay lúc này không?** Nó có đủ khả năng xử lý luồng được giao, không bị quá tải và đã sẵn sàng nhận traffic?
3. **Ứng dụng có còn sống và có thể tự phục hồi không?** Tiến trình có bị treo hoặc rơi vào trạng thái không thể tiến triển, cần được khởi động lại không?

Ba câu hỏi này thường tương ứng với startup probe, readiness probe và liveness probe. Chúng không thể thay thế lẫn nhau. Ví dụ, một ứng dụng khởi động chậm có thể chưa sẵn sàng nhưng vẫn đang tiến triển; nếu liveness check thất bại quá sớm, orchestrator có thể liên tục restart và ngăn ứng dụng khởi động xong.

Health check cũng không phải là bài kiểm thử đầy đủ cho mọi chức năng. Một endpoint trả `200 OK` có thể chỉ chứng minh web server còn phản hồi. Để xác nhận phát hành, cần kết hợp tín hiệu ở cấp process, dependency, request và nghiệp vụ.

## 2. Phân biệt startup, liveness và readiness

### 2.1. Startup check

Startup check xác định ứng dụng đã hoàn tất giai đoạn khởi tạo ban đầu hay chưa. Nó hữu ích cho ứng dụng có thời gian startup dài do JIT, migration được phép, tải model, nạp cấu hình hoặc khởi tạo connection pool.

Startup check nên xác minh các bước khởi tạo bắt buộc đã hoàn tất và ứng dụng có thể bắt đầu các probe tiếp theo. Nó không nên báo thành công chỉ vì process tồn tại. Nếu startup phụ thuộc vào một dịch vụ ngoài, cần xác định rõ phụ thuộc đó có thực sự bắt buộc để khởi động hay có thể được kết nối lại sau.

### 2.2. Liveness check

Liveness check trả lời liệu tiến trình có còn hoạt động và có thể tiến triển hay không. Nó thường kiểm tra event loop, main worker, internal watchdog hoặc trạng thái runtime cơ bản.

Liveness không nên thất bại chỉ vì database hoặc API ngoài đang chậm. Nếu mọi instance cùng restart khi một dependency gặp sự cố, hệ thống có thể tạo restart storm và làm tình hình nghiêm trọng hơn. Chỉ dùng liveness để kích hoạt restart khi restart có khả năng giúp khôi phục tiến trình.

### 2.3. Readiness check

Readiness xác định instance có nên nhận request mới không. Một instance có thể còn sống nhưng chưa sẵn sàng vì:

- Startup chưa hoàn tất.
- Đang drain để triển khai hoặc shutdown.
- Cấu hình hoặc secret bắt buộc chưa được nạp.
- Connection pool hoặc worker pool chưa sẵn sàng.
- Một dependency bắt buộc không khả dụng và chức năng không có fallback.
- Instance đang quá tải hoặc không còn capacity an toàn.
- Warm-up hoặc kiểm tra dữ liệu cần thiết chưa hoàn tất.

Khi readiness thất bại, load balancer hoặc service discovery nên ngừng gửi request mới đến instance theo cơ chế của nền tảng. Instance không nhất thiết phải restart; nó có thể trở lại ready khi điều kiện được khôi phục.

### 2.4. So sánh ba loại probe

| Probe | Câu hỏi | Khi thất bại | Sai lầm thường gặp |
|---|---|---|---|
| Startup | Khởi tạo ban đầu đã hoàn tất chưa? | Chưa đưa instance vào vòng kiểm tra readiness/liveness theo cấu hình nền tảng | Dùng timeout quá ngắn cho startup vốn cần thời gian |
| Liveness | Tiến trình còn tiến triển được không? | Có thể restart instance sau ngưỡng thất bại | Kiểm tra mọi dependency và gây restart hàng loạt khi dependency lỗi |
| Readiness | Instance có thể nhận traffic mới không? | Loại instance khỏi endpoint nhận traffic | Chỉ kiểm tra process sống mà bỏ qua trạng thái phục vụ |

Tên gọi và hành vi chính xác phụ thuộc nền tảng. Cần đọc semantics của orchestrator và load balancer đang sử dụng, đặc biệt cách xử lý timeout, failure threshold, initial delay và thời gian loại instance khỏi pool.

## 3. Thiết kế endpoint và phép kiểm tra sức khỏe

Một health endpoint nên nhẹ, ổn định, có timeout ngắn và không tạo thêm tải đáng kể. Nếu mỗi probe thực hiện nhiều truy vấn nặng, bản thân hệ thống giám sát có thể làm tăng tải hoặc tạo vòng lặp sự cố.

### 3.1. Tách endpoint theo mục đích

Một ứng dụng có thể cung cấp các endpoint riêng:

```text
/health/startup    Khởi tạo đã hoàn tất
/health/live       Tiến trình còn tiến triển
/health/ready      Instance có thể nhận traffic
/health/details    Thông tin chẩn đoán có kiểm soát quyền
```

Tên endpoint chỉ là ví dụ. Không nên công khai chi tiết nội bộ qua endpoint health không xác thực. Endpoint dành cho load balancer có thể chỉ trả trạng thái tổng quát; endpoint chẩn đoán chi tiết cần giới hạn mạng, danh tính và quyền.

### 3.2. Kiểm tra nội bộ và dependency checks

Readiness có thể bao gồm các điều kiện nội bộ như:

- Cấu hình bắt buộc hợp lệ.
- Worker pool đã khởi tạo.
- Queue consumer đã kết nối nếu chức năng yêu cầu.
- Connection pool không ở trạng thái lỗi nghiêm trọng.
- Instance chưa được đánh dấu draining.
- Các thành phần nội bộ cần thiết có thể xử lý request.

Dependency check cần phân biệt phụ thuộc bắt buộc và phụ thuộc tùy chọn. Nếu một tính năng có thể chạy với fallback, không nhất thiết phải đánh dấu toàn bộ instance unready khi phụ thuộc đó mất. Ví dụ, dịch vụ checkout có thể tiếp tục xem giỏ hàng khi dịch vụ recommendation lỗi, nhưng không thể xác nhận thanh toán nếu payment authorization không hoạt động.

Không nên gọi tất cả dependency trên mỗi probe với tần suất cao. Có thể dùng trạng thái kết nối đã được theo dõi, kiểm tra nhẹ theo chu kỳ hoặc cache kết quả trong thời gian rất ngắn. Cần đặt timeout và circuit breaker để probe không bị treo.

### 3.3. Health check không được tạo tác dụng phụ

Probe nên đọc trạng thái hoặc thực hiện thao tác kiểm tra an toàn. Tránh tạo đơn hàng, gửi thanh toán, gửi email hoặc ghi dữ liệu thật trong mỗi lần gọi health endpoint.

Nếu cần kiểm tra end-to-end, dùng synthetic transaction riêng với tài khoản và dữ liệu thử được quản lý. Synthetic test có thể kiểm tra một luồng nghiệp vụ thật nhưng cần cleanup, idempotency, giới hạn tần suất và tách khỏi health probe có tần suất cao.

### 3.4. Trả trạng thái và thông tin chẩn đoán

Response của probe cần đơn giản, nhất quán và không chứa secret. Có thể trả status, timestamp, version hoặc component state ở mức an toàn. Không trả connection string, token, hostname nội bộ nhạy cảm, stack trace hoặc cấu hình chi tiết cho endpoint công khai.

Nếu một dependency check thất bại, log nội bộ cần ghi component, error category, duration và correlation ID; không ghi credential hoặc payload nhạy cảm. Điều này giúp người trực tìm nguyên nhân mà không cần mở rộng bề mặt thông tin.

## 4. Kiểm tra sức khỏe ở cấp request và nghiệp vụ

Probe của process chỉ cho biết instance có thể nhận traffic. Một phiên bản vẫn có thể trả lỗi ở một endpoint cụ thể hoặc xử lý sai dữ liệu dù readiness đang xanh. Vì vậy, cần bổ sung kiểm tra từ bên ngoài và từ luồng nghiệp vụ.

### 4.1. Synthetic checks

Synthetic check mô phỏng một request hoặc chuỗi request từ vị trí gần người dùng hoặc từ một điểm kiểm tra độc lập. Ví dụ:

- Gọi endpoint đăng nhập bằng tài khoản thử.
- Đọc một sản phẩm đã định danh.
- Tạo một đơn hàng thử trong sandbox.
- Gửi một message thử và xác nhận consumer xử lý.
- Kiểm tra một endpoint qua DNS, TLS, gateway và load balancer như người dùng thực.

Synthetic checks giúp phát hiện lỗi định tuyến, chứng thư, DNS, xác thực, dependency và cấu hình mà probe nội bộ có thể bỏ sót. Chúng cần chạy ở tần suất hợp lý, có dữ liệu thử riêng và không ảnh hưởng metric nghiệp vụ thật.

### 4.2. Smoke tests sau deploy

Smoke test chạy sau khi phiên bản được triển khai vào môi trường hoặc pool đích. Nó kiểm tra các luồng quan trọng ở mức cơ bản: ứng dụng trả lời, cấu hình đúng, dependency thiết yếu truy cập được và một số thao tác nghiệp vụ có kết quả mong đợi.

Smoke test thường là gate trước khi chuyển traffic tiếp. Nếu test thất bại, giữ phiên bản mới ngoài traffic hoặc dừng rollout; không bỏ qua lỗi chỉ vì deployment controller báo thành công.

### 4.3. SLI theo luồng nghiệp vụ

Trong quá trình canary hoặc blue/green, nên theo dõi SLI riêng cho phiên bản mới và phiên bản ổn định:

- Request success/error rate.
- Latency p50, p95, p99.
- Throughput và tỷ lệ request bị từ chối.
- Timeout, retry và circuit breaker state.
- Tỷ lệ hoàn thành giao dịch hoặc tác vụ nền.
- Queue age, consumer lag và lỗi xử lý.
- Saturation CPU, memory, connection và thread pool.

Chỉ số cần gắn nhãn version, deployment, region hoặc canary cohort để so sánh đúng. Không dùng một dashboard tổng hợp tất cả phiên bản nếu nó che mất lỗi riêng của phiên bản mới.

### 4.4. Kiểm tra dữ liệu và tương thích

Một phiên bản có thể khỏe ở mức HTTP nhưng không tương thích schema hoặc dữ liệu. Với thay đổi database, queue message hoặc API contract, cần kiểm tra:

- Phiên bản mới đọc được dữ liệu do phiên bản cũ tạo.
- Phiên bản cũ còn hoạt động được trong giai đoạn rollout hỗn hợp.
- Event/message schema tương thích theo chiến lược đã chọn.
- Migration đã hoàn tất hoặc có trạng thái trung gian được hỗ trợ.
- Không có ghi kép hoặc xử lý trùng ngoài kiểm soát.

Traffic shifting không thể sửa một migration phá vỡ tương thích. Với thay đổi stateful, kế hoạch phát hành cần tách schema migration, application rollout và cleanup theo các bước có thể khôi phục.

## 5. Xác định traffic-shifting criteria

Traffic shifting là quá trình thay đổi tỷ lệ request được gửi đến phiên bản mới. Tiêu chí chuyển cần xác định điều kiện bắt đầu, mức tăng, thời gian quan sát, điều kiện dừng và điều kiện quay lui.

### 5.1. Điều kiện trước khi phiên bản mới nhận traffic

Trước khi đưa traffic vào canary hoặc blue environment, xác nhận:

- Deployment hoàn tất và instance mới đạt startup/readiness.
- Smoke test và synthetic check quan trọng đạt.
- Phiên bản, cấu hình, secret và feature flag đúng môi trường.
- Dependency bắt buộc có thể truy cập và không có lỗi tương thích.
- Dashboard, log, trace và alert nhận diện được phiên bản mới.
- Có đủ capacity để chạy song song hoặc phục vụ tỷ lệ traffic ban đầu.
- Runbook, người trực và rollback path sẵn sàng.
- Không có incident hoặc change freeze đang cấm chuyển traffic.

Nếu thiếu một điều kiện quan trọng, không nên tăng tỷ lệ chỉ để đáp ứng lịch phát hành. Ghi rõ ngoại lệ, người có thẩm quyền và biện pháp giảm thiểu nếu tổ chức cho phép tiếp tục với rủi ro đã biết.

### 5.2. Chuyển traffic theo từng giai đoạn

Một rollout canary tham khảo:

| Giai đoạn | Tỷ lệ traffic mới | Mục tiêu |
|---|---:|---|
| Shadow/dry run | 0% request phục vụ; có thể mirror request an toàn | Kiểm tra hành vi mà không ảnh hưởng response người dùng |
| Canary nhỏ | 1-5% | Phát hiện lỗi cấu hình hoặc lỗi phổ biến ở phạm vi nhỏ |
| Canary mở rộng | 10-25% | Xác minh metric với mẫu lớn và tải đa dạng hơn |
| Majority | 50-75% | Kiểm tra dưới phần lớn tải thật và dependency tương ứng |
| Full rollout | 100% | Chuyển hoàn toàn sau khi các guardrail đạt |

Tỷ lệ và thời gian quan sát chỉ là ví dụ. Một dịch vụ có traffic thấp có thể cần thời gian dài hơn để thu thập đủ mẫu; dịch vụ nhiều traffic có thể cần ít thời gian hơn nhưng vẫn phải bao phủ các luồng quan trọng và chu kỳ nghiệp vụ phù hợp.

### 5.3. Định nghĩa guardrails

Guardrail là ngưỡng hoặc điều kiện quyết định rollout có thể tiếp tục hay phải dừng. Guardrail nên bao gồm:

- Error rate và latency của phiên bản mới so với baseline hoặc phiên bản ổn định.
- SLI/SLO quan trọng của dịch vụ.
- Tỷ lệ giao dịch thành công và lỗi nghiệp vụ.
- Dependency timeout, retry, connection saturation và queue lag.
- CPU, memory, restart và autoscaling behavior.
- Synthetic test và smoke test.
- Lỗi bảo mật, quyền truy cập hoặc dữ liệu sai.

Không chỉ kiểm tra ngưỡng tuyệt đối. Nếu baseline error rate là 0.1% và canary tăng lên 0.8%, mức tăng có thể đáng lo dù SLO cho phép tối đa 1%. Có thể dùng cả absolute threshold và relative regression threshold.

### 5.4. Đảm bảo mẫu đủ lớn và thời gian quan sát đủ dài

Một vài request thành công không chứng minh phiên bản ổn định. Cần xác định tối thiểu:

- Số request hoặc giao dịch cần quan sát.
- Thời gian tối thiểu ở mỗi giai đoạn.
- Những endpoint hoặc luồng phải xuất hiện trong mẫu.
- Thời gian chờ để metric và log được cập nhật.
- Chu kỳ nền cần bao phủ như batch, token refresh hoặc scheduled job.

Với traffic thấp, dùng synthetic traffic có kiểm soát hoặc giữ canary lâu hơn. Không nên tăng tỷ lệ chỉ vì thời gian đã hết nếu chưa có đủ dữ liệu để đánh giá.

### 5.5. Xem xét tải và capacity khi tăng tỷ lệ

Canary không chỉ là phần trăm traffic. Cần tính tổng capacity khi hai phiên bản chạy đồng thời, gồm:

- CPU/memory và node/pod quota.
- Database connection và query capacity.
- Queue consumer và message broker quota.
- API rate limit của dependency ngoài.
- Cache footprint, warm-up và key distribution.
- Network, load balancer và connection tracking.

Một phiên bản mới có thể sử dụng nhiều memory hơn hoặc tạo nhiều connection hơn phiên bản cũ. Khi cả hai cùng chạy, hệ thống có thể vượt capacity dù từng phiên bản riêng lẻ đã đạt load test.

## 6. Chọn chiến lược chuyển lưu lượng

### 6.1. Rolling deployment

Rolling deployment thay thế instance theo từng batch. Mỗi batch cần có số instance tối thiểu khỏe, readiness gate và thời gian quan sát. Cần bảo đảm capacity còn lại đáp ứng tải trong lúc node cũ bị drain và node mới khởi động.

Ưu điểm là không cần duy trì toàn bộ môi trường song song. Rủi ro là phiên bản cũ và mới cùng chạy trong một thời gian, do đó API, schema và message phải tương thích trong giai đoạn hỗn hợp.

### 6.2. Canary release

Canary đưa một tỷ lệ nhỏ traffic đến phiên bản mới rồi tăng dần theo guardrails. Nó cho phép quan sát hành vi với traffic thật trong phạm vi ảnh hưởng giới hạn.

Canary cần có cách chọn cohort và định danh traffic. Nếu chỉ một nhóm khách hàng hoặc một vùng được chọn, cần xác nhận nhóm đó đại diện cho workload và không tạo thiên lệch. Cần theo dõi cả request mới, retry, session và background jobs.

### 6.3. Blue/green deployment

Blue/green duy trì hai môi trường tương đối độc lập. Phiên bản mới được kiểm tra ở green trước khi chuyển routing từ blue sang green. Chuyển đổi có thể nhanh, nhưng yêu cầu capacity và quản lý state/data phù hợp.

Trước cutover, cần kiểm tra:

- Green đã được warm-up và có đủ capacity.
- DNS, load balancer, route hoặc gateway có thể chuyển và quay lại.
- Session, cookie, cache và connection có tương thích.
- Cả hai môi trường không ghi xung đột vào cùng dữ liệu.
- Database schema hỗ trợ phiên bản cũ và mới trong giai đoạn chuyển.
- Background worker chỉ có một bên xử lý hoặc có cơ chế idempotency/leader election.

Không phải blue/green nào cũng có thể rollback tức thời. Nếu green đã ghi dữ liệu theo schema hoặc semantics mà blue không hiểu, chuyển traffic trở lại blue có thể gây lỗi hoặc mất dữ liệu.

### 6.4. Shadow traffic

Shadow traffic sao chép request đến phiên bản mới nhưng response của phiên bản mới không được dùng để trả cho người dùng. Nó hữu ích để kiểm tra latency, lỗi và hành vi đọc dưới traffic thật.

Không mirror mù quáng các thao tác ghi hoặc request có side effect. Cần dùng dữ liệu sandbox, mock dependency, chặn write hoặc cơ chế replay an toàn. Bảo vệ dữ liệu cá nhân và secret trong payload mirror; chỉ lưu thông tin cần thiết.

### 6.5. Feature flag và traffic routing

Feature flag có thể bật một tính năng cho nhóm người dùng nhỏ mà không chuyển toàn bộ phiên bản. Tuy nhiên, flag không thay thế deployment health checks. Một code path mới có thể lỗi dù instance vẫn ready.

Flag cần owner, trạng thái mặc định, phạm vi, thời hạn và cách tắt khẩn cấp. Routing và flag nên được theo dõi riêng để biết lỗi đến từ phiên bản mới, nhóm người dùng hay chức năng vừa bật.

## 7. Điều kiện dừng và quay lui

Rollout phải có tiêu chí dừng rõ ràng trước khi bắt đầu. Nếu chờ đến khi sự cố nghiêm trọng mới quyết định, phạm vi ảnh hưởng có thể đã lan rộng.

### 7.1. Stop conditions

Ví dụ điều kiện dừng:

- Error rate vượt ngưỡng tuyệt đối hoặc tăng đáng kể so với baseline.
- p95/p99 latency vượt SLO hoặc có regression kéo dài.
- Tỷ lệ giao dịch thành công giảm hoặc dữ liệu sai xuất hiện.
- Dependency timeout, retry hoặc circuit breaker tăng bất thường.
- Database connection, queue age, CPU hoặc memory tiến gần giới hạn an toàn.
- Restart loop, crash, OOM hoặc readiness flap.
- Synthetic test quan trọng thất bại.
- Phát hiện lỗi bảo mật, quyền truy cập hoặc migration không tương thích.

Stop condition có thể kích hoạt pause rollout, giữ tỷ lệ hiện tại hoặc rollback tùy mức độ. Không phải mọi cảnh báo đều yêu cầu rollback ngay; cần phân loại mức độ, độ tin cậy của tín hiệu và khả năng cô lập tính năng.

### 7.2. Pause, rollback và roll-forward

- **Pause:** dừng tăng tỷ lệ và giữ trạng thái hiện tại để điều tra khi tín hiệu chưa đủ rõ.
- **Rollback traffic:** chuyển request về phiên bản ổn định nếu phiên bản cũ còn tương thích và có đủ capacity.
- **Rollback deployment:** loại phiên bản mới khỏi pool hoặc khôi phục artifact trước.
- **Roll-forward:** phát hành bản sửa mới khi rollback không an toàn hoặc không thể khôi phục trạng thái dữ liệu.
- **Disable feature:** tắt tính năng qua feature flag nếu lỗi nằm trong code path mới và thao tác tắt an toàn.

Runbook cần chỉ rõ ai quyết định, thao tác nào tự động, thao tác nào cần phê duyệt và cách xác minh sau rollback. Việc chuyển traffic về phiên bản cũ không tự đảo ngược database migration hoặc side effect đã xảy ra.

### 7.3. Giữ đủ capacity cho rollback

Khi chuyển phần lớn traffic sang phiên bản mới, phiên bản cũ có thể đã scale down hoặc bị xóa. Nếu rollback cần đưa traffic trở lại ngay, phải bảo đảm phiên bản cũ còn artifact, cấu hình, secret, capacity và dependency tương thích.

Blue/green cần duy trì môi trường blue trong thời gian rollback window. Canary/rolling cần giữ khả năng tái tạo phiên bản trước và có capacity để nhận lại tải. Không scale down toàn bộ pool cũ trước khi quyết định phát hành hoàn tất và hết thời gian theo dõi đã định.

### 7.4. Hysteresis và tránh dao động

Nếu traffic policy tự động tăng khi metric tốt và giảm khi metric xấu, ngưỡng quá nhạy có thể gây dao động liên tục. Dùng thời gian duy trì ngưỡng, số mẫu tối thiểu, cooldown và ngưỡng phục hồi khác ngưỡng kích hoạt khi phù hợp. Cần ghi rõ trạng thái chuyển tiếp và hành vi khi telemetry thiếu.

## 8. Xử lý dữ liệu và session trong quá trình chuyển traffic

Traffic shifting dễ hơn với dịch vụ stateless. Với session, cache, database và queue, cần quản lý trạng thái dùng chung giữa phiên bản cũ và mới.

### 8.1. Session và sticky routing

Nếu session lưu trong memory của instance, chuyển request sang phiên bản khác có thể làm mất session hoặc yêu cầu đăng nhập lại. Sticky session có thể giảm vấn đề nhưng làm giảm khả năng phân phối đều và không xử lý được khi instance bị mất.

Ưu tiên session store dùng chung hoặc token stateless có kiểm soát, đồng thời bảo đảm phiên bản cũ và mới hiểu cùng format. Nếu cần migration session, thực hiện theo chiến lược có version và thời gian tương thích.

### 8.2. Database migration tương thích

Một quy trình expand-and-contract thường an toàn hơn việc thay đổi schema phá vỡ trong cùng một lần phát hành:

1. **Expand:** thêm cột hoặc cấu trúc mới mà phiên bản cũ vẫn hoạt động được.
2. **Deploy compatible code:** phiên bản mới có thể đọc/ghi theo cách tương thích trong giai đoạn chuyển.
3. **Migrate/backfill:** chuyển dữ liệu theo batch, có kiểm tra và khả năng tiếp tục.
4. **Switch behavior:** chuyển ứng dụng sang schema hoặc semantics mới sau khi dữ liệu sẵn sàng.
5. **Contract:** chỉ xóa cấu trúc cũ khi không còn phiên bản hoặc consumer nào cần nó và rollback window đã kết thúc.

Không thực hiện contract quá sớm nếu blue/green hoặc rollback vẫn cần phiên bản cũ. Với migration không thể đảo ngược, cần backup, validation và quyết định roll-forward được phê duyệt.

### 8.3. Queue và background workers

Khi hai phiên bản cùng chạy, cả hai có thể đọc cùng queue. Cần bảo đảm message schema tương thích, consumer group được thiết kế đúng và xử lý idempotent. Với job chỉ được chạy một lần, dùng lock, leader election hoặc cơ chế claim nguyên tử.

Traffic shifting HTTP không tự động chuyển background workload. Cần một kế hoạch riêng cho scheduler, cron, event consumer và batch worker để tránh xử lý trùng hoặc bỏ sót.

### 8.4. Cache và warm-up

Phiên bản mới có thể dùng cache namespace hoặc schema khác. Cache lạnh có thể làm tăng tải database ngay khi chuyển traffic. Warm-up theo batch, giới hạn miss concurrency và theo dõi source load trước khi tăng tỷ lệ. Không flush cache toàn cục chỉ để bảo đảm phiên bản mới có dữ liệu mới nếu điều đó tạo avalanche.

## 9. Ví dụ cấu hình rollout và guardrails

Ví dụ YAML sau minh họa một policy canary. Đây không phải schema chuẩn của một công cụ cụ thể; ngưỡng cần được hiệu chỉnh theo SLO, baseline và đặc tính dịch vụ.

```yaml
release:
  service: checkout
  version: "2026.12.1"
  strategy: canary
  initial_traffic_percent: 5
  stages:
    - traffic_percent: 5
      minimum_duration: "15m"
      minimum_requests: 1000
    - traffic_percent: 20
      minimum_duration: "20m"
      minimum_requests: 5000
    - traffic_percent: 50
      minimum_duration: "30m"
      minimum_requests: 10000
    - traffic_percent: 100
      minimum_duration: "30m"
      minimum_requests: 20000
  preconditions:
    startup_passed: true
    readiness_passed: true
    smoke_tests_passed: true
    synthetic_checkout_passed: true
    rollback_capacity_reserved: true
  guardrails:
    error_rate_max_percent: 0.5
    p99_latency_max_ms: 900
    payment_success_rate_min_percent: 99.5
    restart_count_max: 0
    dependency_timeout_rate_max_percent: 0.2
  actions:
    on_warning: pause
    on_critical: rollback_traffic
  owners:
    release: checkout-service-owner
    operations: production-oncall
    rollback_approver: incident-commander
```

Các giá trị 5%, 20%, 50%, thời lượng, số request và ngưỡng trong ví dụ không phải khuyến nghị dùng trực tiếp. Với traffic thấp, số request có thể không đạt trong thời gian ngắn; với endpoint hiếm, cần synthetic test hoặc tiêu chí riêng. Ngưỡng error rate cần phân biệt lỗi vốn có trong baseline và lỗi mới do phiên bản.

### Luồng quyết định chuyển traffic

```mermaid
flowchart TD
    A[Deploy phiên bản mới ngoài traffic] --> B[Startup và readiness checks]
    B --> C{Probe và smoke test đạt?}
    C -->|Không| D[Giữ traffic ở phiên bản ổn định, điều tra]
    C -->|Có| E[Chuyển tỷ lệ canary nhỏ]
    E --> F[Quan sát SLI, synthetic, dependency và saturation]
    F --> G{Đủ thời gian và mẫu?}
    G -->|Chưa| F
    G -->|Đủ| H{Guardrails đạt?}
    H -->|Không| I[Pause hoặc rollback theo mức độ]
    H -->|Có| J[Tăng tỷ lệ theo stage]
    J --> K{Đã đạt 100% và ổn định?}
    K -->|Chưa| F
    K -->|Có| L[Hoàn tất rollout, tiếp tục theo dõi]
    I --> M[Phân tích, sửa và phát hành lại khi đủ điều kiện]
    D --> M
```

## 10. Quy trình thực hiện một lần chuyển lưu lượng

Một quy trình phát hành có thể chia thành các giai đoạn sau:

### Trước khi deploy

1. Xác định phiên bản, phạm vi, chiến lược rollout và người quyết định.
2. Xác nhận SLI/SLO, baseline, guardrails và tiêu chí dừng.
3. Kiểm tra tương thích schema, API, message, session và cache.
4. Xác nhận health endpoints, synthetic checks và dashboard nhận diện version.
5. Kiểm tra rollback artifact, cấu hình, secret, capacity và runbook.
6. Thông báo lịch, on-call và các đội phụ thuộc.

### Sau khi deploy nhưng trước khi chuyển traffic

1. Chờ startup probe hoàn tất.
2. Xác minh readiness trên từng instance hoặc pool.
3. Chạy smoke test và synthetic test.
4. Kiểm tra version/configuration, dependency và migration status.
5. Xác nhận telemetry không thiếu và alert routing hoạt động.

### Trong khi chuyển traffic

1. Chuyển tỷ lệ ban đầu theo policy.
2. Theo dõi metric riêng cho phiên bản mới và baseline.
3. Chờ đủ thời gian và số mẫu ở từng stage.
4. Kiểm tra luồng nghiệp vụ quan trọng và saturation của dependency.
5. Chỉ tăng tỷ lệ khi guardrails đạt và người chịu trách nhiệm xác nhận theo quy trình.
6. Pause hoặc rollback nếu stop condition xuất hiện.

### Sau khi chuyển 100%

1. Tiếp tục theo dõi trong rollback window.
2. Kiểm tra batch, queue, scheduled job và luồng ít tần suất.
3. Giữ phiên bản cũ và capacity rollback theo chính sách.
4. Đối chiếu SLI/SLO, incident, error budget và phản hồi người dùng.
5. Chỉ kết thúc release khi tiêu chí ổn định và bằng chứng được lưu.
6. Thực hiện contract/cleanup sau khi rollback window và phụ thuộc cũ đã được xử lý.

## 11. Vận hành health checks và traffic policy

Health checks cần được theo dõi như một phần của hệ thống production. Probe flapping, timeout hoặc trạng thái không nhất quán có thể làm load balancer liên tục thêm/bớt instance và tạo dao động traffic.

### 11.1. Metric cần quan sát

| Nhóm | Metric gợi ý | Mục đích |
|---|---|---|
| Probe | Startup/readiness/liveness pass rate, duration, timeout | Phát hiện instance không khởi tạo hoặc readiness không ổn định |
| Deployment | Available replicas, updated replicas, unavailable replicas | Theo dõi tiến độ rollout và capacity |
| Routing | Traffic share theo version, region, cohort | Xác nhận tỷ lệ thực tế đúng policy |
| Application | Error rate, latency, throughput, rejected request | Đánh giá chất lượng phiên bản mới |
| Business | Checkout success, payment authorization, order completion | Phát hiện lỗi nghiệp vụ mà HTTP health không thấy |
| Dependency | Timeout, retry, pool saturation, circuit breaker | Xác định ảnh hưởng lan sang dependency |
| Resource | CPU, memory, restart, queue age, connection count | Phát hiện bão hòa hoặc leak khi chạy song song |
| Synthetic | Success rate và duration theo location/flow | Xác nhận trải nghiệm từ ngoài hệ thống |

Gắn nhãn `release_id`, `version`, `deployment`, `region` và canary cohort khi cần. Tránh label có cardinality cao như user ID hoặc request ID.

### 11.2. Alert cho rollout

Alert nên chỉ rõ:

- Release ID và phiên bản bị ảnh hưởng.
- Stage và tỷ lệ traffic hiện tại.
- Guardrail nào bị vi phạm, trong bao lâu và với bao nhiêu mẫu.
- Metric baseline hoặc phiên bản ổn định để so sánh.
- Hành động tự động đã thực hiện: pause, reduce traffic hoặc rollback.
- Owner, on-call route và runbook.

Nếu tự động pause rollout, cần thông báo người trực và lưu audit event. Nếu tự động rollback, cần bảo đảm điều kiện rollback an toàn và có cách xác minh kết quả. Không để hệ thống tự động chuyển traffic mà không có log quyết định.

### 11.3. Runbook cho probe thất bại

Khi readiness fail, kiểm tra startup, cấu hình, secret, dependency, pool và trạng thái draining. Khi liveness fail, xác định process có thực sự bị treo hay chỉ dependency chậm; xem restart count và log trước khi tăng restart. Khi probe flapping, kiểm tra timeout, threshold, tải CPU, network và probe endpoint có tạo truy vấn quá nặng không.

Không sửa ngưỡng probe trong lúc phát hành chỉ để làm deployment xanh nếu chưa hiểu nguyên nhân. Thay đổi threshold có thể che lỗi hoặc làm instance không khỏe nhận traffic.

### 11.4. Runbook cho canary regression

Khi canary có error/latency regression:

1. Pause tăng tỷ lệ và ghi nhận stage, traffic share, version.
2. Xác nhận metric theo version, endpoint và cohort; loại trừ sự cố telemetry.
3. Kiểm tra deployment diff, config, feature flag, migration và dependency.
4. Đánh giá lỗi có ảnh hưởng dữ liệu hoặc side effect không.
5. Chọn rollback traffic, tắt feature hoặc roll-forward theo runbook.
6. Xác minh traffic đã trở về pool ổn định và SLI/SLO phục hồi.
7. Ghi incident/change record và bằng chứng quyết định.

## 12. Ví dụ: chuyển traffic cho phiên bản checkout mới

Giả sử checkout phát hành phiên bản mới thay đổi cách gọi payment provider và tối ưu truy vấn đơn hàng. Service Owner xác định SLO giao dịch, Development chuẩn bị smoke test và migration tương thích, Operations điều phối canary và Platform bảo đảm capacity hai phiên bản.

**Chuẩn bị:** phiên bản mới được triển khai với 0% traffic. Startup probe xác nhận runtime đã khởi tạo; readiness xác nhận cấu hình, pool và các thành phần bắt buộc đã sẵn sàng. Liveness chỉ kiểm tra tiến trình có thể tiến triển. Synthetic test chạy giao dịch sandbox và xác minh response, không tạo thanh toán thật.

**Canary 5%:** router gửi một phần request đến phiên bản mới. Dashboard tách error rate, p99 latency, payment success, database connection và restart theo version. Nhóm chờ đủ request và thời gian quan sát, đồng thời kiểm tra các luồng xem giỏ hàng, tạo đơn và truy vấn trạng thái.

**Tăng lên 20% và 50%:** chỉ tăng khi guardrails đạt. Nếu payment timeout tăng, nhóm pause và kiểm tra dependency, retry và connection pool. Nếu lỗi nằm ở phiên bản mới, rollback traffic về phiên bản ổn định; nếu chỉ một feature flag gây lỗi và tắt flag an toàn, có thể vô hiệu hóa chức năng.

**Hoàn tất:** sau khi 100% traffic chuyển sang phiên bản mới, giữ phiên bản cũ và capacity trong rollback window. Theo dõi thêm queue, job đối soát và luồng ít tần suất. Khi SLI/SLO ổn định, không còn lỗi chưa xử lý và các đội xác nhận, release được đóng; schema cũ chỉ được xóa ở một thay đổi riêng sau khi hết phụ thuộc.

Ví dụ cho thấy health checks, synthetic tests, business SLI và traffic policy cần bổ sung cho nhau. Instance có thể ready nhưng canary vẫn không đạt vì giao dịch thất bại; ngược lại, một dependency tùy chọn lỗi không nhất thiết phải loại toàn bộ instance khỏi traffic nếu chức năng chính vẫn hoạt động an toàn.

## 13. Bằng chứng trong Operational Readiness Review

ORR cần xác minh rằng quyết định chuyển traffic có căn cứ, có thể lặp lại và có người chịu trách nhiệm. Bằng chứng nên gồm:

| Hạng mục | Bằng chứng cần xem | Câu hỏi readiness |
|---|---|---|
| Probe design | Startup/liveness/readiness semantics, endpoint và timeout | Probe có đo đúng trạng thái và tránh restart storm không? |
| Dependency policy | Danh sách dependency bắt buộc/tùy chọn, fallback | Dependency lỗi có làm loại traffic quá rộng không? |
| Synthetic/smoke | Test cases, test data, kết quả theo version | Các luồng quan trọng có được kiểm tra sau deploy không? |
| SLI/SLO | Baseline, error budget, latency/error/business metrics | Guardrail có phản ánh chất lượng người dùng không? |
| Traffic policy | Stage, tỷ lệ, thời gian, mẫu tối thiểu và threshold | Có điều kiện rõ để tăng, pause và rollback không? |
| Capacity | Tính toán chạy song song, dependency quota và rollback headroom | Có đủ tài nguyên ở từng giai đoạn không? |
| Compatibility | Migration plan, API/message schema và session strategy | Phiên bản cũ/mới có thể cùng hoạt động không? |
| Observability | Dashboard theo version, alert và audit event | Có nhận biết được traffic share và regression không? |
| Rollback | Artifact, routing, config, data compatibility và runbook | Có thể quay lại mà không làm hỏng dữ liệu không? |
| Ownership | Release owner, on-call, approver và incident commander | Ai quyết định khi guardrail vi phạm? |
| Release evidence | Deployment ID, stage history, decision log và kết quả cuối | Có thể truy vết vì sao traffic được chuyển không? |

### Checklist readiness trước khi chuyển traffic

- [ ] Startup, liveness và readiness được phân biệt đúng mục đích.
- [ ] Probe có timeout, threshold và tần suất phù hợp; không tạo tải lớn.
- [ ] Dependency bắt buộc và tùy chọn được phân loại.
- [ ] Synthetic test và smoke test bao phủ luồng nghiệp vụ quan trọng.
- [ ] Dashboard tách metric theo version, release và traffic cohort.
- [ ] SLI/SLO, baseline, guardrails và stop conditions được thống nhất trước.
- [ ] Mỗi stage có thời gian quan sát và số mẫu tối thiểu.
- [ ] Capacity đủ cho phiên bản cũ và mới chạy đồng thời.
- [ ] Session, database, queue, cache và background jobs tương thích trong rollout.
- [ ] Traffic routing thực tế được xác minh sau mỗi lần tăng tỷ lệ.
- [ ] Có người trực, approver và runbook pause/rollback.
- [ ] Rollback artifact, config, secret và capacity còn sẵn sàng.
- [ ] Có rollback window và điều kiện kết thúc phát hành.
- [ ] Bằng chứng quyết định và kết quả được lưu theo release ID.

Nếu một điều kiện quan trọng chưa đạt, ghi nhận rủi ro, owner và biện pháp giảm thiểu. Không coi trạng thái deployment xanh là bằng chứng duy nhất để xác nhận readiness.

## 14. Những sai lầm thường gặp

- **Dùng một endpoint cho mọi probe:** liveness kiểm tra database và làm restart hàng loạt khi database lỗi. Tách mục đích và dependency policy.
- **Readiness chỉ kiểm tra process:** instance chưa có config hoặc pool vẫn nhận traffic. Kiểm tra điều kiện phục vụ thực tế.
- **Probe quá nặng:** mỗi lần health check tạo truy vấn sâu và làm tăng tải. Dùng kiểm tra nhẹ, timeout và chu kỳ phù hợp.
- **Chuyển 100% ngay sau deploy:** bỏ qua lỗi chỉ xuất hiện dưới traffic thật. Dùng stage và guardrail.
- **Tăng tỷ lệ khi chưa đủ mẫu:** vài request thành công không đại diện. Đặt minimum duration và sample count.
- **Chỉ theo dõi metric tổng:** lỗi canary bị che bởi phiên bản ổn định. Tách metric theo version/cohort.
- **Chỉ dùng HTTP success:** giao dịch nghiệp vụ có thể thất bại dù API trả 200. Theo dõi business SLI và synthetic flow.
- **Không tính capacity chạy song song:** hai phiên bản cùng hoạt động có thể vượt quota database hoặc dependency. Tính tổng capacity và headroom.
- **Bỏ qua background jobs:** HTTP traffic đã chuyển nhưng consumer cũ và mới cùng xử lý message. Quản lý worker/scheduler riêng.
- **Rollback không xem xét dữ liệu:** phiên bản cũ có thể không đọc schema mới hoặc đảo ngược side effect. Dùng migration tương thích và roll-forward khi cần.
- **Tắt probe hoặc nới threshold để rollout tiếp:** che dấu trạng thái không khỏe. Điều tra nguyên nhân và thay đổi policy qua review.
- **Không giữ rollback capacity:** phiên bản cũ không thể nhận lại traffic khi cần. Duy trì artifact, config và tài nguyên trong rollback window.
- **Không lưu quyết định chuyển traffic:** khó điều tra ai đã tăng tỷ lệ và dựa trên metric nào. Ghi audit event và release history.

Health checks và traffic-shifting criteria tạo thành một cơ chế kiểm soát phát hành từ lúc ứng dụng khởi động đến khi nhận toàn bộ traffic. Khi probe đo đúng trạng thái, synthetic test xác nhận luồng nghiệp vụ, guardrail dựa trên SLI/SLO và mỗi giai đoạn có điều kiện tăng hoặc dừng rõ ràng, nhóm có thể giới hạn ảnh hưởng của lỗi và quay lui có kiểm soát. Bằng chứng từ dashboard, rollout history, runbook và quyết định của owner giúp ORR xác nhận dịch vụ đã sẵn sàng tiếp nhận production traffic.
