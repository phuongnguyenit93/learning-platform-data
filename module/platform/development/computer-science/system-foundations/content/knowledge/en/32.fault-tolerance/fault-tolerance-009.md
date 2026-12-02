# Kiểm tra sống, kiểm tra sẵn sàng và rủi ro khởi động lại dây chuyền

Một tiến trình đang chạy chưa chắc có thể phục vụ request. Nó có thể bị deadlock, event loop ngừng tiến triển, pool kết nối đã cạn, dữ liệu khởi tạo chưa tải xong hoặc dependency đang quá tải. Ngược lại, một dịch vụ không kết nối được đến database trong vài giây chưa chắc cần bị khởi động lại: process có thể vẫn khỏe và chỉ cần chờ database phục hồi.

Hệ thống vận hành thường dùng ba loại probe để phân biệt các trạng thái:

- **Liveness (kiểm tra sống):** tiến trình có còn tiến triển đủ để tiếp tục chạy không? Nếu không, restart có khả năng khôi phục nó không?
- **Readiness (kiểm tra sẵn sàng):** instance hiện có thể nhận thêm request mới một cách an toàn không?
- **Startup (kiểm tra khởi động):** ứng dụng đã hoàn tất giai đoạn khởi tạo ban đầu chưa?

Thiết kế sai có thể biến một sự cố nhỏ thành **cascading failure**. Ví dụ, database chậm làm health check thất bại trên mọi instance; bộ điều phối restart tất cả cùng lúc; các instance khởi động lại đồng loạt tạo connection storm, cache lạnh và tải tăng thêm lên database. Vì vậy, health check phải phản ánh đúng trạng thái cần điều khiển, còn restart cần có giới hạn và thời gian phục hồi.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này kết nối chịu lỗi, tiến trình, mạng và độ tin cậy dịch vụ. Ta sẽ phân biệt liveness/readiness/startup, thiết kế probe có timeout và ngưỡng hợp lý, hiểu failure detector và false positive, áp dụng vào Kubernetes/systemd, quản lý restart loop, graceful shutdown, circuit breaker và bulkhead, rồi diễn tập các tình huống có nguy cơ khởi động lại dây chuyền.

## 1. Process đang chạy không đồng nghĩa service đang khỏe

Một process có PID và vẫn tiêu thụ CPU/RAM có thể ở nhiều trạng thái:

- Đang xử lý request bình thường.
- Đang chờ I/O hoặc chờ một dependency.
- Bị deadlock và không còn xử lý công việc.
- Event loop bị chặn bởi một thao tác đồng bộ lâu.
- Thread pool đã hết worker.
- Queue nội bộ đầy và không thể nhận thêm dữ liệu.
- Đang khởi tạo cấu hình, cache hoặc kết nối.
- Đã mất kết nối đến một dịch vụ bắt buộc.
- Vẫn phục vụ được một phần chức năng nhưng một số chức năng bị suy giảm.

Một phép kiểm tra chỉ xác nhận process trả lời HTTP hoặc mở được TCP port chưa chắc phản ánh khả năng xử lý nghiệp vụ. Ngược lại, nếu health check đòi hỏi mọi dependency đều hoàn hảo, một lỗi bên ngoài có thể làm mọi instance bị đánh dấu không khỏe dù chúng vẫn phục vụ được các request khác.

Trước khi chọn probe, cần xác định chính xác câu hỏi mà probe sẽ trả lời và hành động nào sẽ được thực hiện khi probe thất bại.

## 2. Liveness: tiến trình còn khả năng tiến triển?

Liveness kiểm tra xem process có còn ở trạng thái mà restart có thể giúp phục hồi hay không.

Các dấu hiệu có thể kiểm tra:

- Main loop hoặc event loop còn tiến triển.
- Worker thread quan trọng không bị treo vô hạn.
- Process không rơi vào trạng thái lỗi nội bộ không thể tự phục hồi.
- Một watchdog heartbeat được cập nhật trong lúc công việc chính còn tiến triển.
- Runtime có thể trả lời probe trong thời gian giới hạn.

Liveness nên tập trung vào tình trạng nội bộ của process. Một lỗi tạm thời ở database hoặc API bên ngoài thường không đủ để kết luận process đã chết.

### Khi nào restart có ích?

Restart có thể hữu ích nếu:

- Process bị deadlock hoặc internal state không thể phục hồi.
- Event loop chính bị treo.
- Một tài nguyên nội bộ bị rò rỉ hoặc hỏng và không có cơ chế tự sửa.
- Process rơi vào trạng thái không thể phục vụ bất kỳ request nào dù dependency đã hoạt động.

Restart ít có ích hoặc có thể gây hại nếu nguyên nhân nằm ngoài process, chẳng hạn database đang quá tải, DNS lỗi hoặc mạng bị partition. Restart nhiều client chỉ tạo thêm tải và làm mất trạng thái cache/kết nối còn dùng được.

## 3. Readiness: instance có thể nhận request mới không?

Readiness kiểm tra khả năng phục vụ tại thời điểm hiện tại. Instance có thể sống nhưng chưa sẵn sàng:

- Ứng dụng vẫn đang tải cấu hình hoặc dữ liệu khởi tạo.
- Connection pool chưa tạo được số kết nối tối thiểu.
- Replica database chưa bắt kịp mốc dữ liệu cần thiết.
- Queue nội bộ đã chạm giới hạn và instance cần giảm tải.
- Một dependency bắt buộc cho endpoint chính đang không sẵn sàng.
- Instance đang drain để shutdown hoặc bảo trì.

Khi readiness thất bại, bộ điều phối hoặc service discovery thường ngừng gửi request mới đến instance đó. Process tiếp tục chạy để có thể phục hồi và trở lại ready.

Readiness không nhất thiết có nghĩa toàn bộ chức năng đều hoạt động. Nếu service hỗ trợ chế độ degraded, có thể vẫn nhận các request không phụ thuộc vào thành phần đang lỗi. Khi đó, readiness policy cần phản ánh loại request mà instance có thể phục vụ và cách router chọn endpoint.

## 4. Startup: ứng dụng đã khởi tạo xong chưa?

Startup probe dành cho ứng dụng có thời gian khởi tạo dài hoặc biến động:

- Đọc cấu hình lớn.
- Warm cache.
- Replay journal hoặc WAL.
- Nạp model hoặc dữ liệu vào RAM.
- Chờ schema migration hoặc service discovery.
- Khởi tạo JIT/runtime.

Nếu liveness được bật quá sớm, một ứng dụng khởi động chậm nhưng bình thường có thể bị restart liên tục trước khi hoàn tất startup.

Startup probe cho phép dành một khoảng thời gian khởi tạo riêng. Trong Kubernetes, khi startupProbe được cấu hình, liveness và readiness probe chưa được thực hiện cho container cho đến khi startup probe thành công. Nếu startup probe thất bại vượt ngưỡng, container bị restart theo cơ chế của kubelet.

## 5. So sánh ba loại probe

| Probe | Câu hỏi | Khi thất bại thường dẫn đến | Không nên dùng để |
|---|---|---|---|
| Startup | Khởi tạo ban đầu đã hoàn tất? | Restart sau khi vượt ngưỡng startup failure | Đo chất lượng từng request sau startup |
| Liveness | Process còn tiến triển? | Restart container/process theo supervisor | Theo dõi mọi dependency bên ngoài |
| Readiness | Instance có nhận request mới được? | Đánh dấu không sẵn sàng, ngừng route traffic mới | Tự động restart process |

Một service có thể cần cả ba probe. Một chương trình nhỏ khởi động nhanh và ít trạng thái có thể chỉ cần readiness/liveness đơn giản. Chọn probe theo hành vi ứng dụng, không thêm probe chỉ vì framework có sẵn template.

## 6. Health endpoint: liveness và readiness nên tách riêng

Một thiết kế HTTP phổ biến dùng endpoint riêng:

- /livez: kiểm tra process còn tiến triển.
- /readyz: kiểm tra điều kiện nhận traffic.
- /startupz: kiểm tra hoàn tất khởi tạo.

Tên endpoint chỉ là quy ước; framework hoặc nền tảng có thể dùng tên khác.

Ví dụ phản hồi:

~~~http
GET /livez
HTTP/1.1 200 OK
Content-Type: text/plain

ok
~~~

~~~http
GET /readyz
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"status":"not_ready","reason":"draining"}
~~~

Health endpoint nên:

- Trả lời nhanh và có timeout rõ ràng.
- Không tạo tải lớn hoặc thực hiện truy vấn nặng.
- Không trả secret, connection string hoặc dữ liệu nhạy cảm.
- Dùng status code nhất quán.
- Ghi metric và log khi trạng thái thay đổi.
- Không phụ thuộc chính xác vào một đồng hồ hoặc một node bên ngoài nếu không cần.

Không nên để health endpoint thực hiện cùng một truy vấn database nặng mỗi giây từ mọi replica. Khi database chậm, chính health check có thể làm tải tăng thêm.

## 7. Shallow probe và deep probe

**Shallow probe** kiểm tra tín hiệu cục bộ, nhanh:

- Process trả lời được.
- Event loop xử lý được callback probe.
- Worker pool còn khả năng nhận việc.
- Server socket đang hoạt động.

**Deep probe** kiểm tra thêm các dependency hoặc chức năng:

- Database có thể thực hiện truy vấn.
- Broker có thể publish/consume.
- Object storage có thể truy cập.
- Replica đã bắt kịp.
- Một thao tác nghiệp vụ nhỏ có thể hoàn tất.

Deep probe có thể giúp xác định readiness của một chức năng, nhưng dễ tạo coupling giữa service và dependency. Cần giới hạn phạm vi: chỉ kiểm tra dependency thực sự cần để nhận loại request đang được route đến instance.

Một endpoint /livez thường nên shallow. /readyz có thể bao gồm các điều kiện dependency quan trọng nhưng phải tránh biến một lỗi ngoài hệ thống thành lý do restart toàn bộ process.

## 8. Kiểm tra dependency: cần phân biệt sống và sẵn sàng

Giả sử service A cần database D:

- Nếu D tạm thời không truy cập được, process A có thể vẫn chạy tốt và tự kết nối lại.
- A có thể không sẵn sàng cho endpoint cần D.
- A vẫn có thể phục vụ endpoint đọc cache hoặc status không cần D.
- Nếu D phục hồi, A có thể trở lại ready mà không cần restart.

Do đó, việc dependency thất bại thường nên ảnh hưởng readiness hoặc trạng thái degraded thay vì liveness.

Nếu service không thể phục vụ bất kỳ request nào khi D lỗi, readiness có thể chuyển false. Nhưng cần đánh giá tác động khi mọi replica cùng chuyển false: load balancer có thể không còn endpoint; client retry có thể dồn vào một vùng khác; sự cố có thể lan rộng.

### Dependency không quan trọng

Một dịch vụ gửi email có thể phụ thuộc hệ thống analytics để ghi metric. Analytics lỗi không nên làm dịch vụ gửi email mất readiness nếu chức năng gửi vẫn hoạt động an toàn. Chỉ các dependency nằm trên critical path của request mới nên ảnh hưởng readiness tương ứng.

## 9. Failure detector và false positive

Probe không thể luôn phân biệt process chết với process chỉ phản hồi chậm. Timeout có thể xảy ra vì:

- CPU bị tranh chấp.
- Garbage collection pause.
- Disk I/O chậm.
- Scheduler trì hoãn thread.
- Network packet loss hoặc congestion.
- DNS hoặc TLS handshake bị chậm.
- Host đang chịu memory pressure.

Đánh dấu một node lỗi khi nó chỉ chậm là **false positive**. Nếu nhiều probe cùng timeout trong một đợt tải cao, bộ điều phối có thể loại bỏ hoặc restart thêm instance, làm capacity giảm đúng lúc hệ thống cần capacity nhất.

Failure detector vì vậy nên được xem là bộ ước lượng trạng thái dựa trên timeout, heartbeat và ngưỡng, không phải bằng chứng tuyệt đối rằng máy đã chết.

## 10. Timeout, period và failure threshold

Một probe thường có các tham số:

- **Period/interval:** khoảng cách giữa hai lần kiểm tra.
- **Timeout:** thời gian tối đa chờ phản hồi.
- **Failure threshold:** số lần thất bại liên tiếp trước khi đổi trạng thái.
- **Success threshold:** số lần thành công cần có để phục hồi trạng thái (tùy loại probe/nền tảng).
- **Initial delay/startup grace:** khoảng thời gian trì hoãn hoặc dành cho startup.

Nếu timeout quá ngắn, tải cao hoặc jitter mạng dễ tạo false positive. Nếu timeout quá dài, phát hiện lỗi thật bị chậm.

Thời gian phát hiện gần đúng có thể được ước lượng từ interval, timeout và failure threshold, nhưng chi tiết phụ thuộc thời điểm probe, cách nền tảng tính lần thất bại và probe có chạy chồng lấp hay không. Không nên lấy một công thức giản lược làm cam kết thời gian chính xác.

### Chọn ngưỡng

- Dựa trên latency bình thường ở percentile cao, không chỉ latency trung bình.
- Đo trong điều kiện CPU, memory và network tải cao.
- Dùng timeout nhỏ hơn deadline request nhưng đủ rộng cho probe.
- Tránh probe chạy thường xuyên hơn khả năng xử lý của endpoint.
- Dùng ngưỡng phục hồi để tránh trạng thái flapping.
- Kiểm thử startup duration ở cold start và sau khi node chịu tải.

## 11. Flapping: trạng thái liên tục đổi qua lại

Một instance có thể chuyển ready/not-ready liên tục khi queue depth dao động quanh ngưỡng hoặc dependency chập chờn. Đây là **health flapping**.

Hậu quả:

- Router liên tục thêm/bớt endpoint.
- Connection pool và client phải reconnect nhiều.
- Tải dồn sang các instance còn lại.
- Metrics và alert trở nên nhiễu.
- Một instance vừa phục hồi lại nhận quá nhiều traffic ngay lập tức.

Có thể giảm flapping bằng:

- High/low watermark hoặc hysteresis.
- Nhiều lần thành công liên tiếp trước khi ready lại.
- Thời gian ổn định tối thiểu.
- Giới hạn tốc độ thay đổi trạng thái.
- Readiness có xét queue age và in-flight capacity thay vì một sample đơn lẻ.

## 12. Kubernetes: livenessProbe, readinessProbe và startupProbe

Kubernetes hỗ trợ ba probe chính trong cấu hình container:

- livenessProbe: khi thất bại liên tiếp vượt failureThreshold, kubelet restart container.
- readinessProbe: khi thất bại, container được đánh dấu not ready; Pod không được xem là Ready và endpoint controller/service routing sẽ ngừng chọn endpoint đó sau khi trạng thái được cập nhật.
- startupProbe: bảo vệ thời gian khởi động; liveness/readiness chưa chạy cho đến khi startup probe thành công.

Các kiểu probe thường gặp:

- HTTP GET.
- TCP socket.
- Exec command trong container.
- gRPC health checking trên nền tảng hỗ trợ.

Ví dụ minh họa:

~~~yaml
containers:
  - name: api
    image: example/api:1.0
    ports:
      - containerPort: 8080
    startupProbe:
      httpGet:
        path: /startupz
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 36
    livenessProbe:
      httpGet:
        path: /livez
        port: 8080
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /readyz
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 2
~~~

Các giá trị chỉ là ví dụ, không phải cấu hình khuyến nghị chung. Cần điều chỉnh theo startup time, latency, loại workload và số replica. failureThreshold của liveness/startup và readiness có semantics riêng; ví dụ không thay thế tài liệu phiên bản Kubernetes đang triển khai.

### Một số điểm cần nhớ

- Liveness failure dẫn đến restart container, không nhất thiết tạo một Pod mới ngay lập tức.
- Readiness failure không restart container.
- Startup probe giúp tránh liveness restart ứng dụng đang khởi tạo hợp lệ.
- Probe endpoint phải lắng nghe đúng interface/port mà kubelet có thể truy cập.
- Probe exec tiêu tốn process creation và tài nguyên; không nên dùng lệnh nặng.
- Nhiều Pod cùng probe một dependency có thể tạo tải kiểm tra đáng kể.

## 13. Readiness và Service endpoints

Khi Pod chuyển not ready, Kubernetes cập nhật trạng thái endpoint để Service không chọn Pod đó cho traffic mới theo cơ chế endpoint controller và data plane. Việc lan truyền có thể mất một khoảng thời gian; kết nối đang tồn tại không nhất thiết bị đóng ngay.

Readiness không tự xử lý mọi request đang bay. Ứng dụng vẫn cần:

- Dừng nhận request mới khi shutdown.
- Hoàn tất hoặc hủy request đang xử lý theo deadline.
- Đóng listener hoặc ngừng accept theo trình tự.
- Đảm bảo client retry có backoff.

Nếu tất cả Pod cùng not-ready do một dependency chung, Service có thể không còn endpoint. Đây có thể là hành vi mong muốn để fail fast, nhưng cũng có thể làm toàn bộ dịch vụ ngừng phục vụ. Cần cân nhắc khả năng degraded mode và policy fallback.

## 14. systemd watchdog và supervisor

Không chỉ container orchestrator mới dùng health monitoring. Process supervisor như systemd có thể theo dõi service thông qua watchdog:

- Service gửi heartbeat định kỳ theo giao thức notify/watchdog.
- Nếu heartbeat không đến trong khoảng cấu hình, systemd có thể xem service bị treo và thực hiện action như restart theo cấu hình.
- Watchdog heartbeat nên được phát ra khi phần xử lý quan trọng thực sự tiến triển.

Ví dụ cấu hình khái quát:

~~~ini
[Service]
Type=notify
WatchdogSec=30s
Restart=on-failure
RestartSec=5s
~~~

Đây là cấu hình minh họa; service cần hỗ trợ systemd notification và gửi watchdog keep-alive đúng giao thức. Nếu timer thread riêng vẫn gửi heartbeat trong khi worker chính deadlock, watchdog có thể báo khỏe sai. Heartbeat nên phản ánh progress của thành phần cần bảo vệ.

## 15. Watchdog heartbeat và progress signal

Một heartbeat đơn giản có thể chỉ chứng minh process còn chạy. Một **progress signal** mạnh hơn gắn với tiến triển của công việc:

- Consumer hoàn tất hoặc nhận được một đơn vị công việc trong thời gian hợp lý.
- Event loop xử lý được callback đã xếp.
- Scheduler tick hoặc worker generation counter tiếp tục tăng.
- Một state machine chuyển qua các checkpoint hợp lệ.

Không nên yêu cầu mọi workload luôn có tiến triển liên tục: ứng dụng idle có thể không có request. Có thể dùng heartbeat của event loop hoặc kiểm tra khả năng thực hiện một tác vụ nội bộ nhẹ thay vì đòi hỏi business transaction luôn chạy.

## 16. Liveness check không nên gọi sâu mọi dependency

Một anti-pattern phổ biến:

~~~text
/livez:
  -> query database
  -> ping message broker
  -> call payment service
  -> check object storage
  -> return 200 only if all succeed
~~~

Nếu database ngừng hoạt động, mọi instance có thể fail liveness và restart. Khi database phục hồi, tất cả instance đồng loạt tạo connection mới và tải warm-up.

Liveness nên trả lời: “process này có bị treo đến mức restart có thể giúp không?” Dependency readiness nên được đánh giá riêng và chỉ ảnh hưởng route/feature liên quan.

## 17. Deep readiness có thể làm giảm capacity toàn cụm

Giả sử service có 10 replica, tất cả dùng chung database. Database chậm nên readiness probe của 10 replica cùng thất bại:

1. Router loại 10 replica khỏi endpoint pool.
2. Client nhận lỗi và retry sang vùng hoặc service khác.
3. Một số replica chưa bị loại tiếp nhận lượng traffic tăng.
4. Queue và connection pool ở các replica còn lại đầy.
5. Các probe khác cũng timeout.

Readiness đã phản ánh đúng dependency không khỏe nhưng hành động loại tất cả instance có thể làm hệ thống tệ hơn. Cần quyết định có nên:

- Giữ một phần replica ready để trả lỗi nhanh hoặc phục vụ chức năng không phụ thuộc DB.
- Giới hạn concurrency và load shedding ở ứng dụng.
- Dùng endpoint riêng cho các nhóm chức năng.
- Giữ readiness true nhưng trả lỗi theo từng request nếu service có thể tự bảo vệ.

Readiness policy phải gắn với hành vi router và khả năng degraded của ứng dụng.

## 18. Restart loop và CrashLoopBackOff

Restart loop xảy ra khi một process/container khởi động rồi thất bại lặp đi lặp lại. Nguyên nhân có thể là:

- Lỗi cấu hình hoặc secret.
- Dependency chưa sẵn sàng.
- Migration hoặc startup task thất bại.
- OOM kill.
- Liveness probe quá nhạy.
- Crash do bug hoặc dữ liệu đầu vào.
- Quyền file hoặc mount sai.

Restart không sửa được cấu hình sai hay dependency chưa phục hồi. Nếu supervisor restart liên tục, nó có thể tạo tải và log rất lớn.

Kubernetes dùng trạng thái backoff như CrashLoopBackOff để giãn khoảng chờ giữa các lần restart liên tiếp. Các supervisor khác có thể hỗ trợ RestartSec, start limit hoặc cơ chế tương tự.

## 19. Exponential backoff và jitter khi restart/retry

Nếu nhiều instance restart cùng lúc và cùng chờ một khoảng cố định, chúng có thể khởi động lại đồng loạt. **Exponential backoff** tăng dần khoảng chờ sau mỗi lần thất bại:

\[
t_n=\min(t_{\max},t_0\cdot 2^n)
\]

Trong đó \(t_0\) là thời gian chờ ban đầu, \(t_{\max}\) là giới hạn tối đa và n là số lần thất bại liên tiếp. Công thức là mô hình minh họa; hệ thống thực tế có thể dùng hệ số và giới hạn khác.

**Jitter** thêm độ ngẫu nhiên vào thời gian chờ để các instance không đồng bộ lại cùng thời điểm:

\[
t'_n \sim U(a_n,b_n)
\]

Backoff giúp dependency có thời gian phục hồi; jitter giảm synchronized retry/restart. Cần có reset policy khi service đã chạy ổn định đủ lâu để không giữ backoff lớn mãi sau một lỗi ngắn.

## 20. Restart storm và cascading restart

**Restart storm** là tình huống nhiều instance hoặc nhiều service restart trong một khoảng thời gian ngắn. Nó có thể xảy ra khi:

- Health check dùng chung dependency và timeout đồng loạt.
- Một bản phát hành mới có lỗi startup.
- Node hoặc zone khởi động lại cùng lúc.
- Secret/certificate/config sai khiến mọi instance crash.
- Probe timeout quá ngắn khi tải tăng.
- Một sự cố mạng làm heartbeat mất trên diện rộng.

Restart có chi phí:

- Mất cache nóng.
- Tạo lại connection pool.
- Replay log hoặc warm model.
- Tải cấu hình và secret.
- Chạy migration/startup task.
- Tạo burst kết nối đến database/broker.
- Tạm thời giảm số worker có thể phục vụ.

Nếu restart làm dependency vốn chậm càng quá tải, hệ thống có thể rơi vào vòng lặp tự khuếch đại.

## 21. Graceful shutdown: rời khỏi traffic có kiểm soát

Restart an toàn cần có quy trình shutdown:

1. Đánh dấu instance not ready để router ngừng gửi request mới.
2. Dừng nhận công việc mới từ queue/broker hoặc listener.
3. Chờ request đang xử lý hoàn tất trong thời gian giới hạn.
4. Hủy công việc vượt deadline hoặc lưu trạng thái có thể tiếp tục.
5. Flush dữ liệu cần thiết và đóng tài nguyên.
6. Thoát process trước termination deadline.

Nếu process bị kill ngay, request đang xử lý có thể thất bại, message chưa ACK có thể được redeliver và transaction đang mở có thể rollback. Graceful shutdown giảm gián đoạn nhưng không thay thế idempotency hoặc durability.

## 22. Readiness false trước khi shutdown

Khi nhận SIGTERM hoặc tín hiệu dừng:

- Chuyển readiness sang false.
- Chờ thời gian để endpoint/routing cập nhật.
- Ngừng nhận request mới.
- Drain kết nối và request đang xử lý.
- Kết thúc trước khi hết grace period.

Trong Kubernetes, terminationGracePeriodSeconds giới hạn thời gian kết thúc Pod/container. Có thể dùng lifecycle hook như preStop, nhưng hook cũng tiêu thụ thời gian trong grace period. Ứng dụng cần tính cả thời gian propagation của endpoint và thời gian drain.

Không nên chỉ sleep cố định rồi giả định mọi router đã cập nhật. Nếu nền tảng hỗ trợ, ứng dụng nên có trạng thái drain và quan sát số request/in-flight connection còn lại.

## 23. Readiness và connection đang tồn tại

Readiness chủ yếu ảnh hưởng lựa chọn endpoint cho traffic mới. Nó không bảo đảm:

- Kết nối TCP hiện có bị đóng ngay.
- HTTP keep-alive connection không gửi thêm request.
- WebSocket hoặc stream dài tự kết thúc.
- Message đã giao cho worker được hủy.

Ứng dụng có thể cần thông báo client, đặt deadline cho stream, từ chối request mới trên connection cũ hoặc drain theo protocol. Với HTTP/2 hoặc gRPC, cần xử lý nhiều stream đang cùng dùng một connection.

## 24. Circuit breaker: ngăn gọi dependency đang lỗi

**Circuit breaker** theo dõi kết quả gọi dependency và chuyển qua các trạng thái:

- **Closed:** cho phép request đi qua; ghi nhận lỗi và latency.
- **Open:** tạm chặn request đến dependency để tránh tiếp tục tạo tải.
- **Half-open:** cho phép một số request thử nghiệm để kiểm tra dependency đã phục hồi chưa.

Khi dependency lỗi kéo dài, circuit breaker giúp service trả lỗi có kiểm soát hoặc dùng fallback. Nó giảm áp lực lên dependency và tránh thread/connection bị giữ quá lâu.

Circuit breaker không thay thế timeout, retry policy hoặc readiness. Một service có thể vẫn ready nhưng circuit breaker cho một dependency cụ thể đang open; service có thể phục vụ các endpoint khác.

## 25. Bulkhead và giới hạn tài nguyên

**Bulkhead** chia tài nguyên thành các vùng độc lập để một dependency hoặc workload không chiếm hết capacity:

- Pool thread riêng cho từng dependency.
- Connection pool có giới hạn.
- Queue riêng theo loại công việc.
- Semaphore giới hạn concurrency.
- CPU/memory quota theo container hoặc worker group.
- Rate limit theo tenant.

Nếu mọi request cùng dùng một thread pool và database chậm, các request không liên quan cũng có thể bị kẹt. Bulkhead giữ một phần capacity cho chức năng còn khỏe.

Bulkhead cần kết hợp timeout và queue limit. Một pool riêng nhưng queue vô hạn vẫn có thể tích lũy memory và latency.

## 26. Timeout, retry và health probe phải nhất quán

Một request có deadline 2 giây nhưng health check chờ dependency 10 giây là không hợp lý. Probe có thể treo thread và làm nhiều check chồng lấp.

Nên xác định:

- Timeout của dependency call.
- Deadline request end-to-end.
- Timeout của health probe.
- Khoảng cách giữa các lần probe.
- Ngưỡng lỗi liên tiếp.
- Retry budget và backoff.
- Thời gian startup và shutdown.

Health probe nên có timeout ngắn, bounded và không thực hiện retry dài. Probe thất bại cần phản ánh trạng thái trong thời gian dự đoán được mà không chiếm quá nhiều tài nguyên.

## 27. Health check không nên tạo tải đồng bộ lên dependency

Nếu 500 instance cùng kiểm tra database mỗi giây bằng một truy vấn nặng, health check trở thành một workload định kỳ lớn. Khi database chậm, các truy vấn health cũng chậm, tạo thêm timeout và restart.

Giảm tác động bằng cách:

- Dùng một truy vấn rất nhẹ nếu thực sự cần.
- Giãn interval và thêm jitter khi nền tảng cho phép.
- Cache kết quả kiểm tra dependency trong một khoảng ngắn.
- Dùng một health monitor nền thay vì mỗi probe tạo kết nối mới.
- Giới hạn số check đồng thời.
- Kiểm tra dependency ở tầng quan sát/alert thay vì đưa mọi thứ vào readiness.

Cache health result cần có timestamp/freshness. Một kết quả healthy cũ không được dùng vô thời hạn khi dependency đã mất kết nối.

## 28. Health theo chức năng và degraded mode

Một service lớn có thể có nhiều chức năng với dependency khác nhau:

| Chức năng | Dependency chính | Khi dependency lỗi |
|---|---|---|
| Xem hồ sơ từ cache | Cache | Có thể tiếp tục phục vụ nếu dữ liệu còn hợp lệ |
| Cập nhật hồ sơ | Database | Tạm từ chối hoặc chờ có giới hạn |
| Gửi email | Mail provider/queue | Có thể xếp durable job nếu queue còn capacity |
| Báo cáo phân tích | Data warehouse | Có thể trả báo cáo cũ kèm timestamp |

Một /readyz duy nhất có thể quá thô cho service có nhiều endpoint. Có thể giữ service ready ở mức tổng thể nhưng từng API trả trạng thái degraded hoặc lỗi có phân loại. Nếu router có thể định tuyến theo capability, readiness có thể được chia theo nhóm endpoint.

Degraded mode cần công bố rõ cho client: dữ liệu có thể cũ, thao tác ghi tạm khóa hoặc kết quả chỉ là best effort. Không được trả HTTP 200 với payload giả vờ thành công khi nghiệp vụ chưa hoàn tất.

## 29. Startup storm và warm-up control

Khi nhiều instance cùng khởi động:

- Chúng có thể tải cùng một model hoặc file lớn.
- Cùng mở hàng nghìn connection đến database.
- Cùng chạy migration hoặc cache warm-up.
- Cùng gọi service discovery và secret store.

Để tránh startup storm:

- Giới hạn rollout concurrency.
- Dùng jitter cho warm-up và reconnect.
- Giới hạn connection pool ban đầu.
- Chỉ warm cache cần thiết cho traffic đầu tiên.
- Dùng shared artifact/cache nếu phù hợp.
- Tránh chạy migration không phối hợp từ mọi replica.
- Dùng startup probe với thời gian đủ rộng nhưng có giới hạn.

Startup probe bảo vệ ứng dụng khỏi bị đánh giá liveness quá sớm; nó không làm startup nhanh hơn và không ngăn tất cả instance khởi động cùng lúc.

## 30. Readiness trong rolling update

Trong rolling update, orchestrator thay instance cũ bằng instance mới theo từng đợt. Readiness giúp chỉ đưa instance mới vào service khi đã khởi tạo đủ.

Các yếu tố cần phối hợp:

- Số replica tối thiểu còn phục vụ.
- maxUnavailable và maxSurge trong chiến lược rollout.
- Startup duration.
- Readiness success threshold.
- Thời gian drain instance cũ.
- Khả năng tương thích schema giữa phiên bản cũ và mới.

Nếu readiness quá lỏng, instance mới có thể nhận traffic trước khi hoàn tất warm-up. Nếu quá chặt, rollout có thể bị kẹt dù service vẫn có thể phục vụ ở chế độ degraded. Cần thiết kế readiness theo tiêu chí phục vụ thực tế.

## 31. Observability: theo dõi trạng thái và hành động

Nên theo dõi các chỉ số:

| Nhóm | Chỉ số |
|---|---|
| Probe | Success/failure count, latency, timeout, failure reason |
| Liveness | Số lần restart do liveness, thời gian process không tiến triển |
| Readiness | Ready replica count, thời gian not-ready, flapping |
| Startup | Startup duration, startup failure count |
| Restart | Restart rate, backoff duration, CrashLoopBackOff |
| Dependency | Latency, error rate, connection pool usage, circuit state |
| Capacity | CPU, memory, queue depth/age, in-flight request |
| Shutdown | Drain duration, request bị hủy, message redelivery |
| Rollout | Available replicas, unavailable replicas, rollout duration |

Alert cần phân biệt:

- Một instance không ready.
- Nhiều instance cùng mất readiness.
- Liveness restart tăng.
- Startup failure sau deploy.
- Dependency latency tăng nhưng process vẫn sống.
- Restart đồng loạt hoặc restart theo chu kỳ.

Một cảnh báo health check failed chung chung không đủ để xác định hành động. Log nên ghi probe type, instance, endpoint, latency, timeout và trạng thái dependency liên quan.

## 32. Quy trình điều tra khi nhiều instance bị restart

Khi restart rate tăng bất thường:

1. Xác định loại probe nào thất bại: startup, liveness hay readiness.
2. Kiểm tra thời điểm bắt đầu và có trùng với deploy/config change không.
3. So sánh probe failure với CPU, memory, GC pause, I/O và network.
4. Kiểm tra dependency latency, connection pool và error rate.
5. Xác định restart do app crash, OOM, watchdog hay orchestrator.
6. Kiểm tra các instance có restart đồng thời hay theo từng đợt.
7. Xem backoff, jitter và rollout concurrency.
8. Kiểm tra startup task, migration, warm-up và connection storm.
9. Khôi phục capacity an toàn: rollback, giảm concurrency, tạm dừng rollout hoặc điều chỉnh probe nếu có bằng chứng false positive.
10. Sau khi ổn định, tái hiện trong staging và cập nhật runbook.

Không nên tăng failureThreshold hoặc tắt liveness ngay lập tức mà không tìm nguyên nhân. Thay đổi ngưỡng có thể che giấu process bị treo thật.

## 33. Diễn tập: database chậm nhưng process còn khỏe

Tình huống:

- Service có 6 replica.
- Database tăng latency từ 20 ms lên 3 giây.
- API có một endpoint chỉ đọc cache và một endpoint cần ghi database.
- Liveness hiện tại gọi truy vấn database.

Phân tích:

1. Vì sao liveness có thể làm 6 replica restart?
2. Endpoint nào cần bị ảnh hưởng readiness?
3. Có thể phục vụ endpoint đọc cache ở degraded mode không?
4. Cần giới hạn concurrency/retry nào để bảo vệ database?
5. Khi database phục hồi, instance trở lại ready theo điều kiện gì?

Gợi ý:

- Liveness không nên phụ thuộc trực tiếp vào database nếu process vẫn tiến triển.
- Readiness hoặc capability riêng có thể phản ánh chức năng ghi database.
- Endpoint cache có thể tiếp tục phục vụ nếu freshness và semantics được công bố.
- Dùng timeout, circuit breaker, bulkhead và retry backoff.
- Chỉ resume traffic khi dependency health đủ ổn định và queue/connection pool còn capacity.

## 34. Diễn tập: restart storm sau rolling update

Tình huống:

- 20 replica được cập nhật.
- Mỗi instance cần 90 giây để warm cache.
- Liveness bắt đầu sau 15 giây và timeout 1 giây.
- Database chỉ chịu được 30 connection mới mỗi giây.
- Các instance cùng warm cache và mở connection ngay khi start.

Hãy xác định:

1. Startup probe cần phản ánh điều kiện nào?
2. Liveness nên bắt đầu sau khi nào?
3. Rollout concurrency cần giới hạn ra sao?
4. Connection pool có nên mở toàn bộ ngay lúc startup?
5. Làm thế nào thêm jitter và theo dõi tiến trình warm-up?

Gợi ý:

- Dùng startup probe đủ thời gian cho cold start thực tế.
- Liveness chỉ kiểm tra progress nội bộ sau hoặc trong startup theo cấu hình phù hợp.
- Giới hạn surge và số instance warm-up đồng thời.
- Tạo connection theo nhu cầu hoặc giới hạn ramp-up.
- Đo startup duration, DB connection rate, readiness và restart rate.

## 35. Những hiểu nhầm thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Process có PID nghĩa là service khỏe | Process có thể deadlock hoặc không nhận request |
| Liveness thất bại nên kiểm tra mọi dependency | Dependency lỗi thường nên ảnh hưởng readiness/capability, không tự động restart process |
| Readiness thất bại sẽ restart container | Readiness thường chỉ loại instance khỏi route traffic mới |
| Startup probe làm ứng dụng khởi động nhanh hơn | Nó chỉ bảo vệ giai đoạn startup khỏi liveness/readiness quá sớm |
| Deep health check càng nhiều càng tốt | Check nặng có thể tạo tải và khuếch đại sự cố |
| Restart luôn giúp phục hồi | Restart có thể làm mất cache, tạo connection storm và giảm capacity |
| Timeout ngắn giúp phát hiện lỗi nhanh hơn mà không có đánh đổi | Timeout quá ngắn tạo false positive khi host hoặc mạng chậm |
| Readiness false đóng mọi kết nối hiện có | Nó chủ yếu ảnh hưởng chọn endpoint cho traffic mới |
| Circuit breaker thay thế health probe | Circuit breaker điều tiết call đến dependency; probe phục vụ điều khiển instance |
| Backoff chỉ làm phục hồi chậm | Backoff có thể ngăn retry/restart đồng loạt làm dependency quá tải hơn |

## 36. Checklist thiết kế probe và restart

### Liveness

- [ ] Probe đo tiến triển nội bộ có ý nghĩa không?
- [ ] Dependency bên ngoài có bị đưa nhầm vào liveness không?
- [ ] Restart có khả năng khôi phục lỗi mà probe phát hiện không?
- [ ] Timeout và threshold có chịu được tải cao, GC pause và scheduler delay không?

### Readiness

- [ ] Điều kiện nhận traffic mới đã được định nghĩa theo chức năng chưa?
- [ ] Có xét queue capacity, connection pool và dependency critical path không?
- [ ] Degraded mode có được hỗ trợ và công bố rõ không?
- [ ] Khi tất cả replica not-ready, hệ thống sẽ hành xử thế nào?

### Startup và shutdown

- [ ] Startup probe có đủ thời gian cho cold start và recovery không?
- [ ] Warm-up/migration có được phối hợp giữa replica không?
- [ ] Shutdown có chuyển not-ready trước khi drain không?
- [ ] Có deadline cho in-flight request và thời gian kết thúc không?

### Restart safety

- [ ] Restart có backoff, jitter và giới hạn tần suất không?
- [ ] Có giới hạn restart đồng thời/rollout concurrency không?
- [ ] Connection pool và warm-up có ramp-up không?
- [ ] Có circuit breaker, bulkhead, timeout và load shedding phù hợp không?
- [ ] Có metric phân biệt probe failure, crash, OOM và dependency failure không?
- [ ] Đã diễn tập dependency slowdown, network partition, startup storm và graceful shutdown chưa?

## 37. Kết nối với chịu lỗi và độ tin cậy

Liveness, readiness và startup trả lời ba câu hỏi khác nhau. Liveness xác định process có còn tiến triển và restart có thể giúp hay không. Readiness xác định instance có nên nhận request mới. Startup bảo vệ giai đoạn khởi tạo hợp lệ trước khi các probe vận hành khác bắt đầu.

Health check chỉ là một failure detector dựa trên tín hiệu và timeout; nó có thể tạo false positive khi host, mạng hoặc dependency chậm. Nếu liveness phụ thuộc sâu vào dependency, một lỗi bên ngoài có thể kích hoạt restart hàng loạt. Restart làm mất cache nóng, tạo kết nối mới và tăng tải lên dependency, dẫn đến restart storm và cascading failure.

Một hệ thống chịu lỗi tốt tách rõ trạng thái process với trạng thái dependency, giới hạn tác động của lỗi bằng readiness, timeout, circuit breaker, bulkhead và load shedding, đồng thời dùng backoff/jitter và graceful shutdown để kiểm soát vòng đời instance. Khi thiết kế probe, hãy luôn hỏi: **probe đang đo điều gì, thất bại sẽ kích hoạt hành động nào, và hành động đó có làm hệ thống phục hồi hay khiến sự cố lan rộng hơn?**
