# Phân biệt tiến trình đang chạy với ứng dụng hoạt động đúng

Một tiến trình có thể tồn tại trên máy chủ nhưng ứng dụng vẫn không phục vụ được người dùng. Ví dụ, web server đã mở cổng TCP nhưng chưa nạp xong cấu hình; worker còn chạy nhưng mất kết nối đến message broker; API trả HTTP 200 cho endpoint kiểm tra đơn giản trong khi mọi yêu cầu tạo đơn hàng đều thất bại. Nếu chỉ nhìn PID hoặc trạng thái Running, đội ngũ có thể kết luận nhầm rằng lần triển khai đã thành công.

Để xác minh một lần triển khai, cần phân biệt **tiến trình đang chạy**, **ứng dụng đã khởi tạo**, **ứng dụng sẵn sàng nhận công việc** và **ứng dụng đang hoạt động đúng theo yêu cầu**. Các trạng thái này liên quan nhưng không đồng nghĩa. Việc thiết kế startup sequence, health check và kiểm tra sau triển khai giúp hệ thống quản lý dịch vụ, bộ điều phối và đội vận hành nhận biết đúng tình trạng của ứng dụng.

## 1. Tiến trình tồn tại không đồng nghĩa ứng dụng khỏe mạnh

Khi hệ điều hành tạo một process, chương trình đã bắt đầu thực thi. Tuy nhiên, ứng dụng có thể cần thêm thời gian để nạp cấu hình, mở connection pool, kiểm tra schema, khởi tạo cache, kết nối broker và đăng ký với service discovery.

Có thể phân biệt các trạng thái sau:

| Trạng thái | Ý nghĩa | Ví dụ bằng chứng |
|---|---|---|
| Process started | Hệ điều hành đã tạo tiến trình | PID tồn tại, process state đang hoạt động |
| Application initialized | Các thành phần nội bộ cần thiết đã khởi tạo | Startup log, initialization result |
| Ready | Ứng dụng có thể nhận loại công việc được giao | Readiness probe thành công |
| Healthy | Ứng dụng đáp ứng các điều kiện sức khỏe đã định | Health status, dependency state, error/latency signals |
| Functionally correct | Hành trình và kết quả nghiệp vụ hoạt động đúng | Smoke test, synthetic transaction, data verification |

Ví dụ, một API có thể tạo PID và bind cổng 8080 ngay khi khởi động. Sau đó ứng dụng mới bắt đầu tạo database connection pool. Nếu load balancer chuyển traffic ngay khi cổng mở, request đầu tiên có thể thất bại vì database chưa sẵn sàng. Process started chỉ chứng minh tiến trình đã tồn tại; nó không chứng minh ứng dụng đã sẵn sàng.

Một tình huống khác là ứng dụng hoạt động ổn định về mặt kỹ thuật nhưng trả kết quả nghiệp vụ sai. Health endpoint có thể trả HTTP 200, trong khi quy tắc tính phí đang dùng nhầm cấu hình. Khi đó, kiểm tra sức khỏe kỹ thuật chưa đủ để xác nhận tính đúng đắn của sản phẩm.

## 2. Startup sequence và thời điểm sẵn sàng

Startup sequence là chuỗi bước ứng dụng thực hiện trước khi nhận công việc. Một trình tự thường gặp:

1. Đọc tham số khởi chạy và xác định môi trường.
2. Nạp file cấu hình, biến môi trường và secret reference.
3. Validate cấu hình, kiểu dữ liệu và các giá trị bắt buộc.
4. Khởi tạo logger, telemetry và các thành phần nội bộ.
5. Tạo connection pool hoặc client cho database, cache, broker.
6. Nạp metadata, schema version hoặc cache cần thiết.
7. Đăng ký endpoint, consumer hoặc service discovery.
8. Đánh dấu ứng dụng sẵn sàng nhận công việc.

Không phải ứng dụng nào cũng cần mọi bước hoặc theo cùng thứ tự. Ví dụ, một API có thể phục vụ endpoint đọc độc lập trong khi một dependency tùy chọn chưa sẵn sàng. Một worker tiêu thụ queue lại cần broker hoạt động trước khi có thể nhận việc. Vì vậy, readiness phải phản ánh đúng khả năng mà instance cần cung cấp.

### Khởi tạo đồng bộ và bất đồng bộ

Một số thành phần được khởi tạo đồng bộ trong quá trình start. Những thành phần khác chạy nền và tiếp tục hoàn thiện sau khi HTTP server đã bắt đầu lắng nghe. Nếu ứng dụng báo ready quá sớm, traffic có thể đến trước khi các thành phần thiết yếu sẵn sàng.

Cần xác định rõ điểm chuyển trạng thái readiness. Ví dụ:

- API chỉ ready khi cấu hình hợp lệ, route đã đăng ký và các dependency bắt buộc có thể dùng.
- Worker chỉ ready khi đã xác thực với broker, đăng ký consumer và có thể nhận message.
- Scheduler chỉ ready khi đã nạp lịch và có cơ chế tránh chạy trùng trên nhiều instance.
- Batch job không nhất thiết cần readiness endpoint; có thể dùng trạng thái job, exit code và tiến độ xử lý.

Không nên dùng thời gian ngủ cố định như `sleep 30` để giả định ứng dụng đã khởi tạo xong. Thời gian khởi động thay đổi theo tải, môi trường và trạng thái dependency. Tín hiệu readiness thực tế đáng tin cậy hơn một khoảng chờ được đoán trước.

## 3. Ba loại probe phổ biến

Các nền tảng điều phối và giám sát thường dùng ba loại probe để đánh giá vòng đời ứng dụng: startup, readiness và liveness. Tên và cơ chế cấu hình khác nhau theo nền tảng, nhưng mục tiêu cơ bản tương tự.

### Startup probe — kiểm tra khởi động

Startup probe xác định ứng dụng đã hoàn thành quá trình khởi tạo ban đầu hay chưa. Nó hữu ích cho ứng dụng khởi động chậm, cần migration nhỏ, nạp cache hoặc tải model.

Khi startup probe chưa thành công, nền tảng có thể trì hoãn việc thực hiện liveness và readiness probe theo cơ chế của nó. Điều này tránh việc một ứng dụng đang khởi động bình thường bị đánh dấu lỗi quá sớm.

Startup probe nên có ngưỡng và thời gian đủ cho trường hợp khởi động hợp lệ, nhưng không quá dài để che giấu một lần khởi động bị treo. Nếu quá trình khởi tạo thất bại, log cần cho biết bước nào không hoàn thành.

### Readiness probe — kiểm tra khả năng nhận công việc

Readiness probe trả lời câu hỏi: instance này có nên nhận traffic hoặc công việc mới vào lúc này không?

Một instance có thể chưa ready trong khi khởi động, đang drain để dừng, đang mất dependency bắt buộc hoặc đang quá tải theo chính sách. Khi readiness thất bại, load balancer hoặc orchestrator có thể ngừng gửi công việc mới đến instance đó, trong khi tiến trình vẫn tiếp tục chạy để phục hồi.

Readiness không nhất thiết yêu cầu mọi dependency tùy chọn đều hoạt động. Hãy xác định dependency nào thực sự cần cho loại công việc mà instance nhận. Nếu một dịch vụ phụ trợ không ảnh hưởng đến một số endpoint, có thể đánh giá readiness theo khả năng phục vụ thay vì làm toàn bộ ứng dụng unavailable vì một phụ thuộc không thiết yếu.

### Liveness probe — kiểm tra tiến trình có cần được khởi động lại không

Liveness probe xác định ứng dụng còn hoạt động nội bộ hay đã rơi vào trạng thái không thể tự phục hồi, ví dụ deadlock hoặc event loop bị treo. Nếu liveness thất bại liên tục theo chính sách, nền tảng có thể restart container hoặc process.

Liveness nên kiểm tra những dấu hiệu nội bộ có ý nghĩa. Không nên phụ thuộc trực tiếp vào database, payment gateway hoặc dịch vụ ngoài nếu sự cố của các phụ thuộc đó không có nghĩa là tiến trình đã chết. Nếu database tạm thời mất kết nối mà mọi replica đều fail liveness, orchestrator có thể restart đồng loạt và làm sự cố nặng hơn.

### So sánh ba probe

| Probe | Câu hỏi | Khi thất bại thường dẫn đến |
|---|---|---|
| Startup | Ứng dụng đã hoàn tất khởi tạo chưa? | Tiếp tục chờ hoặc restart theo chính sách |
| Readiness | Instance có nên nhận công việc mới không? | Ngừng đưa traffic/công việc mới đến instance |
| Liveness | Process có còn hoạt động nội bộ và tự phục hồi được không? | Restart instance/process theo chính sách |

Ba probe phục vụ các quyết định khác nhau. Không nên dùng một endpoint chung với cùng logic cho cả ba nếu hậu quả của việc thất bại khác nhau.

## 4. Thiết kế health endpoint có ý nghĩa

Một ứng dụng web thường cung cấp endpoint phục vụ health check, chẳng hạn:

- `/health/live`: kiểm tra tình trạng nội bộ cần thiết để tiếp tục chạy.
- `/health/ready`: kiểm tra khả năng nhận request hoặc traffic.
- `/health/startup`: cho biết quá trình khởi tạo đã hoàn tất.

Đây là các tên minh họa; framework hoặc nền tảng có thể quy định tên khác. Endpoint nên nhẹ, có thời gian phản hồi giới hạn và không tạo tải đáng kể lên dependency.

Ví dụ phản hồi readiness:

~~~json
{
  "status": "ready",
  "checks": {
    "configuration": "ok",
    "database": "ok",
    "message_broker": "ok"
  },
  "application_version": "4.8.0"
}
~~~

Ví dụ trên chỉ minh họa cấu trúc. Trong môi trường thật, chỉ trả các trường không nhạy cảm và không để lộ hostname nội bộ, connection string, token, query, stack trace hoặc secret. Endpoint quản trị chi tiết cần xác thực và giới hạn truy cập.

### Mã trạng thái và ý nghĩa

Với HTTP health endpoint, có thể dùng:

- HTTP 200 khi trạng thái tương ứng đạt.
- HTTP 503 khi instance chưa sẵn sàng hoặc trạng thái health được kiểm tra không đạt.
- Các mã khác theo quy ước rõ ràng của nền tảng và client kiểm tra.

Điều quan trọng là probe phải diễn giải phản hồi đúng. Một endpoint trả HTTP 200 cho mọi tình huống sẽ không giúp phát hiện lỗi. Ngược lại, endpoint trả lỗi vì một dependency không thiết yếu có thể loại instance khỏi traffic dù nó vẫn phục vụ phần lớn chức năng.

Không nên dùng endpoint business thật làm liveness probe. Một request kiểm tra thanh toán có thể tạo giao dịch, gửi thông điệp hoặc ghi dữ liệu. Health check nên có side effect bằng không hoặc được cô lập rõ ràng.

## 5. Kiểm tra dependency đúng mức

Ứng dụng thường phụ thuộc vào database, cache, broker, object storage, DNS hoặc API bên ngoài. Việc kiểm tra các phụ thuộc cần phân biệt khả năng kết nối, khả năng sử dụng và khả năng hoàn thành nghiệp vụ.

Có thể chia dependency thành:

- **Bắt buộc để khởi tạo:** thiếu dependency này thì ứng dụng không thể tạo trạng thái ban đầu hợp lệ.
- **Bắt buộc để nhận một loại công việc:** ví dụ worker cần broker trước khi nhận message.
- **Quan trọng nhưng có thể suy giảm:** ứng dụng vẫn phục vụ một phần chức năng khi cache hoặc dịch vụ phụ trợ tạm thời lỗi.
- **Tùy chọn:** một tích hợp không ảnh hưởng đến khả năng phục vụ chính.

Health check cần có timeout ngắn và giới hạn tần suất. Không chạy query nặng hoặc kiểm tra toàn bộ dữ liệu ở mỗi lần probe. Nếu có nhiều replica cùng kiểm tra một dependency theo chu kỳ dày, health check có thể tạo thêm tải đúng lúc hệ thống đang gặp sự cố.

Một số kiểm tra phù hợp:

| Dependency | Kiểm tra nhẹ | Điều cần lưu ý |
|---|---|---|
| Database | Mở/kiểm tra connection hoặc query đơn giản có timeout | Không chạy truy vấn quét bảng lớn |
| Message broker | Kiểm tra kết nối và trạng thái session | Không gửi message thử vào queue nghiệp vụ mỗi lần probe |
| Cache | Kiểm tra thao tác đơn giản hoặc trạng thái client | Cache có thể không bắt buộc cho mọi request |
| Object storage | Kiểm tra credential và khả năng truy cập bucket thử nghiệm | Tránh tạo/xóa object liên tục |
| External API | Kiểm tra qua cơ chế riêng hoặc synthetic monitor có kiểm soát | Lỗi bên ngoài không nên làm liveness của ứng dụng thất bại |

Khi dependency không sẵn sàng, ứng dụng có thể retry với backoff, giới hạn concurrency, dùng circuit breaker hoặc chuyển sang chế độ suy giảm. Readiness nên phản ánh khả năng phục vụ theo chính sách; liveness không nên ép restart chỉ vì dependency bên ngoài đang gặp sự cố.

## 6. Áp dụng health check trong hệ thống điều phối

Các nền tảng có thể thực hiện health check ở nhiều lớp:

- **Process supervisor hoặc service manager:** theo dõi tiến trình và trạng thái service.
- **Container runtime:** theo dõi health check của container.
- **Orchestrator:** dùng startup, readiness và liveness probe để quyết định vòng đời workload và phân phối traffic.
- **Load balancer hoặc ingress:** kiểm tra backend có nhận request hay không.
- **Monitoring system:** thu thập health status và phát cảnh báo cho đội vận hành.

Các lớp này có thể dùng endpoint hoặc tín hiệu khác nhau. Cần tránh để chúng mâu thuẫn. Ví dụ, orchestrator đã đánh dấu Pod NotReady nhưng load balancer bên ngoài vẫn gửi traffic do health check riêng chưa cập nhật; hoặc service manager báo Running trong khi ứng dụng chưa hoàn thành initialization.

Trong Kubernetes, startupProbe, readinessProbe và livenessProbe được cấu hình riêng trên container. Readiness ảnh hưởng đến việc Pod được đưa vào endpoint phục vụ Service; liveness có thể dẫn đến restart container khi thất bại theo ngưỡng; startup probe bảo vệ ứng dụng khởi động chậm khỏi bị liveness kiểm tra quá sớm. Cần chọn `initialDelaySeconds`, `periodSeconds`, `timeoutSeconds`, `failureThreshold` và `successThreshold` theo thời gian khởi động, tải và hành vi phục hồi thực tế.

Ví dụ cấu hình minh họa:

~~~yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: 8080
  periodSeconds: 5
  failureThreshold: 24

readinessProbe:
  httpGet:
    path: /health/ready
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3

livenessProbe:
  httpGet:
    path: /health/live
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

Đây là cấu hình minh họa, không phải ngưỡng dùng chung cho mọi workload. Với worker không có HTTP server, có thể dùng exec probe hoặc cơ chế phù hợp khác. Cần kiểm tra lệnh probe không tạo tác động phụ và có thời gian thực thi ngắn.

## 7. Dừng có trật tự và trạng thái draining

Health không chỉ quan trọng khi khởi động. Khi triển khai phiên bản mới, instance cũ cần ngừng nhận công việc mới và hoàn tất công việc đang xử lý trước khi dừng.

Một quy trình shutdown có trật tự thường gồm:

1. Nhận tín hiệu hoặc lệnh dừng từ service manager/orchestrator.
2. Chuyển readiness sang trạng thái không nhận công việc mới.
3. Gỡ instance khỏi load balancer hoặc service discovery theo cơ chế của nền tảng.
4. Chờ các request đang xử lý hoàn tất trong giới hạn thời gian.
5. Dừng nhận message mới và xử lý/acknowledge công việc theo ngữ nghĩa an toàn.
6. Đóng connection pool, socket, thread và tài nguyên.
7. Kết thúc process trước khi hết shutdown timeout.

Khoảng thời gian draining phải phối hợp với thời gian deregistration của load balancer, termination grace period và timeout của ứng dụng. Nếu service manager gửi kill quá sớm, request hoặc message đang xử lý có thể bị ngắt. Nếu chờ vô hạn, rollout có thể bị treo.

Với worker xử lý message, cần xác định khi shutdown: message đang xử lý sẽ được hoàn thành, nack/requeue hay lưu checkpoint. Handler nên idempotent nếu có khả năng message được giao lại. Với HTTP API, cần hỗ trợ connection draining và tránh nhận request mới sau khi readiness đã chuyển sang false.

## 8. Quan sát sức khỏe bằng log, metric và trace

Health endpoint là tín hiệu tức thời; nó không thay thế quan sát liên tục. Để hiểu tại sao ứng dụng không khỏe hoặc vì sao người dùng gặp lỗi, cần kết hợp ba nguồn telemetry:

- **Log:** ghi lại sự kiện, lỗi, bước khởi động, shutdown và thay đổi trạng thái. Nên có timestamp, severity, service name, version và correlation ID.
- **Metric:** đo số liệu theo thời gian như startup duration, readiness transitions, restart count, request rate, error rate, latency, queue lag và dependency failures.
- **Trace:** nối các thao tác qua nhiều dịch vụ để xác định bước nào trong request hoặc workflow bị chậm hay thất bại.

Một số metric hữu ích:

| Metric | Ý nghĩa | Dấu hiệu cần điều tra |
|---|---|---|
| Startup duration | Thời gian từ start đến ready | Tăng bất thường hoặc vượt timeout |
| Readiness state / transitions | Trạng thái và số lần chuyển ready/not-ready | Chuyển trạng thái liên tục |
| Restart count | Số lần process/container bị khởi động lại | Tăng nhanh hoặc restart loop |
| Liveness failures | Số lần probe liveness thất bại | Có thể do deadlock hoặc probe thiết kế sai |
| Dependency error rate | Lỗi kết nối database, broker, cache | Dependency suy giảm hoặc cấu hình sai |
| Request error rate | Tỷ lệ request lỗi | Ứng dụng không xử lý đúng |
| p95/p99 latency | Độ trễ ở các phân vị cao | Nghẽn tài nguyên hoặc phụ thuộc chậm |
| Queue lag | Độ trễ xử lý message | Worker không theo kịp lượng công việc |

Không nên gắn nhãn metric bằng giá trị có cardinality cao như user ID, request ID hoặc order ID. Những dữ liệu này phù hợp hơn trong log hoặc trace có kiểm soát. Health telemetry cũng cần tránh chứa secret và thông tin cá nhân.

## 9. Xác minh sau triển khai ở nhiều lớp

Sau khi service manager hoặc orchestrator báo ứng dụng đã chạy, cần xác minh từ tiến trình đến kết quả nghiệp vụ.

| Lớp | Cần xác minh | Ví dụ |
|---|---|---|
| Process | Process đúng, không crash/restart liên tục | PID, restart count, exit code |
| Startup | Initialization hoàn tất | Startup state, log, startup probe |
| Readiness | Instance nhận được công việc | Ready replicas, backend health |
| Dependency | Các phụ thuộc bắt buộc dùng được | DB connection, broker session |
| Application | Endpoint và worker xử lý đúng | Smoke test, synthetic request |
| Business | Kết quả cuối đúng | Tạo đơn thử, đối soát trạng thái và số tiền |

Smoke test nên đi qua đường đi thực tế gần với người dùng: DNS, TLS, ingress, authentication, API và dependency. Nếu chỉ gọi localhost bên trong container, test có thể bỏ qua lỗi routing, certificate hoặc load balancer.

Với API, kiểm tra một request đại diện và xác nhận response lẫn trạng thái dữ liệu liên quan. Với worker, gửi một message thử vào kênh riêng hoặc môi trường cô lập rồi xác minh kết quả xử lý. Với scheduler, kiểm tra job đã được đăng ký và chạy theo lịch thử nghiệm đúng như dự kiến.

Cần phân biệt synthetic test với giao dịch thật. Synthetic test phải dùng tài khoản, dữ liệu và endpoint được cô lập để không tạo tác động ngoài ý muốn đến khách hàng hoặc nhà cung cấp.

## 10. Lỗi thường gặp khi thiết kế và đọc health check

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Process Running nhưng request thất bại | Ứng dụng chưa initialized hoặc chưa ready | Kiểm tra startup sequence và readiness |
| Container liên tục restart khi database mất kết nối | Liveness phụ thuộc trực tiếp vào database | Tách liveness khỏi dependency check; xem retry và circuit breaker |
| Instance không bao giờ Ready | Readiness yêu cầu dependency tùy chọn hoặc timeout quá ngắn | Xác định dependency bắt buộc và đo thời gian khởi tạo |
| Health endpoint trả 200 nhưng nghiệp vụ sai | Probe chỉ kiểm tra process hoặc route đơn giản | Bổ sung smoke test và kiểm tra kết quả nghiệp vụ |
| Rollout treo khi dừng instance | Shutdown không drain hoặc timeout quá ngắn | Kiểm tra signal handling, request đang chạy và grace period |
| Health check làm database quá tải | Probe chạy query nặng hoặc tần suất quá cao | Dùng kiểm tra nhẹ, timeout và chu kỳ phù hợp |
| Worker Ready nhưng không xử lý message | Probe chỉ kiểm tra process, không kiểm tra consumer state | Xác minh broker session, subscription và queue lag |
| Chỉ một số replica không khỏe | Config, dependency hoặc tài nguyên khác nhau | So sánh version, config revision, placement và log |

Khi điều tra, hãy xem chuỗi thời gian: thời điểm process start, thời điểm readiness chuyển trạng thái, lỗi dependency đầu tiên, lần restart và thời điểm traffic bắt đầu được gửi. Trình tự này giúp phân biệt lỗi khởi động, lỗi probe và lỗi phát sinh sau khi nhận tải.

## 11. Checklist startup và health trước khi phát hành

Trước khi cho phép một phiên bản nhận traffic, hãy xác nhận:

- [ ] Startup sequence và các dependency bắt buộc được xác định.
- [ ] Cấu hình được validate trước khi ứng dụng báo ready.
- [ ] Process started, initialized và ready có tín hiệu phân biệt rõ.
- [ ] Startup probe có thời gian và ngưỡng phù hợp với ứng dụng.
- [ ] Readiness chỉ phản ánh khả năng nhận công việc thực tế.
- [ ] Liveness kiểm tra tình trạng nội bộ và không restart chỉ vì dependency ngoài tạm lỗi.
- [ ] Health endpoint nhẹ, có timeout, không tạo side effect và không lộ thông tin nhạy cảm.
- [ ] Worker, scheduler và batch job có cách xác minh phù hợp với loại workload.
- [ ] Shutdown chuyển readiness về false, drain công việc và đóng tài nguyên có trật tự.
- [ ] Timeout của ứng dụng, load balancer và orchestrator được phối hợp.
- [ ] Log, metric, trace và alert cho startup, probe, restart và dependency đã sẵn sàng.
- [ ] Smoke test qua đường đi thực tế xác nhận endpoint và hành trình quan trọng.
- [ ] Kết quả nghiệp vụ đại diện được xác minh sau triển khai.

Một process tồn tại chỉ chứng minh hệ điều hành đã khởi chạy chương trình. Ứng dụng chỉ nên nhận traffic khi đã khởi tạo và đạt readiness; liveness giúp phát hiện trạng thái nội bộ cần phục hồi; kiểm tra nghiệp vụ xác nhận người dùng nhận được kết quả đúng. Kết hợp các tín hiệu này giúp đội ngũ điều phối rollout chính xác, tránh restart không cần thiết và phát hiện sớm những lỗi mà trạng thái Running không thể phản ánh.

