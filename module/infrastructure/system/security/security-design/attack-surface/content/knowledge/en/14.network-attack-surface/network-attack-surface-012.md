# Health endpoint

Health endpoint là điểm kiểm tra trạng thái của một ứng dụng hoặc dịch vụ để load balancer, orchestrator, monitoring system hay nền tảng vận hành biết instance có đang khởi động, còn sống và sẵn sàng nhận traffic hay không. Các endpoint thường gặp gồm liveness, readiness và startup probe. Một số hệ thống còn cung cấp dependency health hoặc diagnostic endpoint để phục vụ điều tra sự cố.

Những endpoint này có vẻ đơn giản vì thường chỉ trả về một trạng thái như healthy hoặc unhealthy. Tuy nhiên, chúng nằm trên ranh giới giữa ứng dụng và hạ tầng vận hành. Nếu thiết kế sai, health check có thể tiết lộ thông tin nội bộ, tạo tải lên dependency, kích hoạt restart hàng loạt, làm sai lệch trạng thái load balancer hoặc trở thành một đường truy cập không được kiểm soát tới hệ thống.

Trong quản lý network attack surface, health endpoint cần được kiểm kê như một điểm vào riêng: ai có thể gọi, từ mạng nào, endpoint kiểm tra thành phần gì, dữ liệu nào được trả về, request có tạo side effect không và hệ thống vận hành phản ứng ra sao khi endpoint báo lỗi. Một endpoint chỉ dành cho máy nội bộ vẫn cần kiểm soát vì mạng nội bộ có thể bị xâm nhập hoặc bị cấu hình sai.

Bài học này hướng dẫn cách phân biệt liveness, readiness và startup; thiết kế dependency check có giới hạn; bảo vệ endpoint khỏi truy cập trái phép và lộ thông tin; tích hợp với Kubernetes, load balancer và monitoring; xử lý graceful shutdown; kiểm thử hành vi khi lỗi; và duy trì health endpoint trong attack surface inventory.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của health endpoint trong vận hành và network attack surface.
- Phân biệt liveness, readiness, startup, dependency health và diagnostic endpoint.
- Chọn tín hiệu phù hợp cho từng loại health check.
- Tránh để liveness phụ thuộc vào database hoặc dịch vụ ngoài gây restart dây chuyền.
- Giới hạn nội dung response để không tiết lộ topology, secret hoặc thông tin nhạy cảm.
- Kiểm soát network exposure, authentication, authorization và rate limit.
- Cấu hình timeout, threshold, interval và failure behavior hợp lý.
- Tích hợp health check với Kubernetes, load balancer và monitoring.
- Thiết kế dependency check có cache, concurrency limit và timeout.
- Xử lý startup, readiness transition và graceful shutdown.
- Kiểm thử health endpoint trong môi trường được phê duyệt và theo dõi thay đổi.

## 1. Health endpoint trong kiến trúc dịch vụ

Health endpoint cung cấp tín hiệu trạng thái cho một thành phần bên ngoài ứng dụng. Thành phần gọi thường là kubelet, container platform, load balancer, service discovery, synthetic monitor hoặc hệ thống giám sát.

Một health endpoint tốt trả lời một câu hỏi vận hành cụ thể. Nó không nên trở thành API tổng hợp mọi thông tin nội bộ của hệ thống.

Luồng tham chiếu:

~~~mermaid
flowchart LR
    O[Orchestrator / kubelet] -->|Probe| H[Health endpoint]
    L[Load balancer] -->|Readiness check| H
    M[Monitoring] -->|Status check| H
    H --> A[Application state]
    H --> D[Selected dependency signals]
    O -->|Restart or keep running| P[Pod / process lifecycle]
    L -->|Route or stop traffic| S[Service endpoints]
~~~

Health check có thể ảnh hưởng trực tiếp tới hành vi của hạ tầng. Một response không thành công có thể khiến load balancer ngừng gửi traffic, orchestrator restart container hoặc hệ thống cảnh báo tạo incident. Vì vậy, định nghĩa trạng thái và failure behavior cần được thiết kế cùng nhau.

### 1.1. Các loại endpoint và mục đích

| Loại | Câu hỏi chính | Hành vi khi thất bại thường gặp |
|---|---|---|
| Liveness | Process có còn hoạt động và có thể tiếp tục chạy không? | Orchestrator có thể restart instance |
| Readiness | Instance có thể nhận request nghiệp vụ ngay lúc này không? | Load balancer/orchestrator ngừng route traffic tới instance |
| Startup | Ứng dụng đã hoàn tất giai đoạn khởi động chưa? | Probe khác có thể được trì hoãn; startup failure có thể dẫn tới restart |
| Dependency health | Dependency được chọn có đang đáp ứng yêu cầu không? | Hiển thị trạng thái thành phần hoặc ảnh hưởng readiness theo policy |
| Diagnostic | Vì sao hệ thống đang gặp vấn đề? | Dùng cho điều tra với quyền truy cập hạn chế |
| Synthetic check | Luồng người dùng quan trọng có hoạt động từ góc nhìn bên ngoài không? | Cảnh báo hoặc điều phối failover theo thiết kế |

Không nên gộp tất cả vào một endpoint duy nhất nếu các caller có nhu cầu và quyền khác nhau. Liveness thường cần đơn giản và ổn định; diagnostic có thể chứa chi tiết nhạy cảm và cần bảo vệ chặt hơn.

## 2. Liveness probe

Liveness trả lời liệu process có còn ở trạng thái hoạt động để tiếp tục phục vụ vòng đời của nó hay đã rơi vào trạng thái không thể tự phục hồi. Trong Kubernetes, liveness probe thất bại liên tiếp vượt ngưỡng có thể khiến kubelet restart container.

### 2.1. Tín hiệu phù hợp

Liveness có thể kiểm tra:

- HTTP server vẫn xử lý được request health.
- Event loop hoặc runtime không bị treo hoàn toàn.
- Worker chính còn hoạt động.
- Ứng dụng không ở trạng thái deadlock đã biết.
- Thành phần nội bộ thiết yếu của process vẫn phản hồi.

Liveness không nhất thiết phải chứng minh mọi dependency đều khỏe. Một ứng dụng có thể vẫn hoạt động dù database tạm thời mất kết nối; restart toàn bộ instance không tự sửa được database và có thể làm tình hình xấu hơn.

### 2.2. Tránh dependency cascade

Nếu liveness gọi database, cache, message broker và nhiều API ngoài, một sự cố dependency có thể khiến mọi instance đồng loạt bị đánh dấu chết. Orchestrator restart các instance, làm tăng kết nối mới, tải startup và áp lực lên dependency đang lỗi.

Ví dụ tình huống:

1. Database bị quá tải.
2. Liveness của mọi pod truy vấn database.
3. Probe timeout hoặc nhận lỗi.
4. Orchestrator restart nhiều pod.
5. Pod khởi động lại tạo thêm kết nối và warm-up query.
6. Database chịu tải cao hơn và thời gian phục hồi kéo dài.

Liveness nên phản ánh khả năng tự phục hồi của process. Dependency health thường phù hợp hơn ở readiness hoặc một endpoint status riêng, tùy vai trò của dependency đối với request.

### 2.3. Liveness không phải kiểm tra bảo mật

Response liveness không chứng minh ứng dụng an toàn, dữ liệu nhất quán hoặc mọi request sẽ thành công. Nó chỉ là tín hiệu cho quyết định vòng đời instance. Không dùng một kết quả liveness thành công làm căn cứ bỏ qua authorization, validation hoặc kiểm soát vận hành.

## 3. Readiness probe

Readiness trả lời liệu instance có thể nhận traffic nghiệp vụ tại thời điểm hiện tại hay không. Một instance chưa sẵn sàng có thể vẫn đang chạy bình thường nhưng chưa hoàn tất startup, đang drain để shutdown hoặc thiếu dependency bắt buộc.

### 3.1. Tín hiệu phù hợp

Readiness có thể kiểm tra:

- HTTP listener và routing nội bộ đã sẵn sàng.
- Cấu hình bắt buộc đã được nạp và xác thực.
- Connection pool có khả năng phục vụ request.
- Dependency thiết yếu đang đáp ứng hoặc có trạng thái phù hợp với chế độ degraded.
- Ứng dụng chưa bắt đầu graceful shutdown.
- Worker hoặc consumer đã đạt trạng thái nhận việc theo yêu cầu.

Chỉ đưa dependency vào readiness nếu request được route tới instance thực sự không thể hoàn thành khi dependency đó lỗi. Một API chỉ đọc cache tùy chọn có thể vẫn phục vụ bằng database; một API xử lý thanh toán có thể không sẵn sàng nếu payment provider hoặc ledger store không hoạt động.

### 3.2. Readiness không đồng nghĩa với mọi tính năng đều khỏe

Một ứng dụng có thể có một số chức năng bị suy giảm nhưng vẫn phục vụ các chức năng khác. Nếu readiness tổng thể quá nghiêm ngặt, một dependency không quan trọng có thể khiến toàn bộ instance bị loại khỏi load balancer.

Có thể tách readiness theo workload hoặc service boundary. Ví dụ, API đọc và worker xử lý thanh toán có thể có dependency set khác nhau. Trạng thái tổng thể cần phản ánh đúng traffic mà instance sẽ nhận, không chỉ phản ánh một bảng liệt kê dependency.

### 3.3. Chuyển trạng thái readiness

Readiness nên có các trạng thái rõ ràng:

- Starting: chưa hoàn tất khởi động.
- Ready: có thể nhận traffic.
- Not ready: tạm thời không nhận traffic.
- Draining: đang kết thúc và không nhận request mới.
- Degraded: một chức năng không thiết yếu bị suy giảm nhưng service vẫn đáp ứng một phần traffic, nếu kiến trúc hỗ trợ.

Cần xác định cách trạng thái chuyển đổi và độ trễ giữa ứng dụng, orchestrator, service discovery và load balancer. Khi readiness chuyển sang false, traffic hiện hữu có thể vẫn đang chạy; ứng dụng cần tiếp tục xử lý request đang hoạt động theo shutdown policy.

## 4. Startup probe

Startup probe dùng để xác định ứng dụng đã hoàn tất giai đoạn khởi động chưa. Trong Kubernetes, khi startup probe được cấu hình, liveness và readiness probe được trì hoãn cho tới khi startup probe thành công.

Startup check hữu ích với ứng dụng có thời gian khởi động dài, migration nội bộ, tải schema hoặc warm-up. Nó tránh việc liveness bắt đầu quá sớm và restart process trước khi ứng dụng có cơ hội hoàn tất startup.

Startup probe cần:

- Có ngưỡng thời gian đủ cho startup bình thường.
- Không chờ một tác vụ ngoài có thể kéo dài vô hạn.
- Phân biệt startup chậm với lỗi không thể phục hồi.
- Không trả thông tin cấu hình hoặc secret trong response.
- Có timeout và failure threshold phù hợp.
- Được kiểm thử với cold start, tải cao và dependency chậm.

Không dùng startup probe để chạy migration hoặc tạo side effect mỗi lần probe gọi. Startup action cần có cơ chế riêng, có tính idempotent và được điều phối rõ ràng.

## 5. Dependency health

Dependency health thể hiện trạng thái của thành phần mà ứng dụng phụ thuộc, chẳng hạn database, cache, message broker, identity provider, object storage hoặc API bên ngoài.

### 5.1. Phân loại dependency

| Loại dependency | Ví dụ | Câu hỏi đánh giá |
|---|---|---|
| Critical synchronous | Database cần cho mọi request ghi | Request có thể hoàn thành nếu dependency lỗi không? |
| Critical asynchronous | Message broker cho event bắt buộc | Có thể queue tạm, retry hoặc chuyển degraded không? |
| Optional | Cache hoặc recommendation service | Có fallback an toàn không? |
| External provider | Payment, email, identity API | Có timeout, circuit breaker và alternative flow không? |
| Control plane | Config service, secret manager | Ứng dụng có thể tiếp tục với cấu hình hiện tại không? |

### 5.2. Chọn cách phản ánh trạng thái

Dependency có thể được kiểm tra theo nhiều cách:

- Kết nối TCP hoặc TLS có thể thiết lập.
- Giao thức ứng dụng trả về response hợp lệ.
- Một truy vấn read-only rất nhỏ có thể hoàn tất.
- Connection pool có khả năng cấp kết nối.
- Circuit breaker đang mở hoặc đóng.
- Consumer lag hoặc queue depth nằm trong ngưỡng vận hành.

Một TCP connect thành công không chứng minh thao tác nghiệp vụ thành công. Ngược lại, một truy vấn kiểm tra sâu có thể tạo tải đáng kể. Chọn phép kiểm tra nhẹ nhất đủ trả lời câu hỏi vận hành.

### 5.3. Không biến health check thành load test

Probe được gọi lặp lại từ nhiều instance và nhiều hệ thống. Nếu mỗi lần kiểm tra thực hiện truy vấn nặng, quét queue hoặc gọi nhiều dịch vụ ngoài, health system có thể tạo tải đáng kể.

Giới hạn số dependency được kiểm tra, thời gian kiểm tra, tần suất, concurrency và kích thước response. Tránh gọi health check theo kiểu fan-out không giới hạn.

## 6. Diagnostic endpoint

Diagnostic endpoint cung cấp thông tin sâu hơn để điều tra, ví dụ dependency status, version, queue lag, connection pool, cache state hoặc subsystem error. Đây là loại endpoint có nguy cơ lộ thông tin cao hơn liveness/readiness.

Thông tin không nên công khai gồm:

- Hostname, IP nội bộ, port và topology.
- Database name, schema, queue/topic và bucket.
- Tên user, service account hoặc tenant.
- Secret, token, connection string hoặc certificate detail.
- Stack trace, exception message và filesystem path.
- Cấu hình feature flag hoặc thông tin deployment nhạy cảm.
- Version chính xác của thành phần dễ bị khai thác nếu không cần thiết.

Nên tách response tối thiểu cho probe với diagnostic chi tiết. Diagnostic chỉ nên truy cập từ mạng quản trị hoặc hệ thống quan sát được ủy quyền, có authentication, authorization và audit.

### 6.1. Response theo mức độ chi tiết

Ví dụ response tối thiểu:

~~~json
{
  "status": "ok"
}
~~~

Ví dụ response diagnostic nội bộ:

~~~json
{
  "status": "degraded",
  "components": {
    "database": "ok",
    "message_broker": "timeout",
    "cache": "ok"
  },
  "checked_at": "2026-11-28T10:00:00Z",
  "correlation_id": "health-7f31"
}
~~~

Đây chỉ là cấu trúc minh họa. Response nội bộ không nên trả hostname, connection string, exception detail hoặc secret. Có thể trả component code ổn định và trạng thái tổng quát; thông tin chi tiết cần lấy qua log/trace có kiểm soát quyền.

## 7. Thiết kế response và HTTP semantics

Health endpoint cần có contract ổn định để caller diễn giải đúng.

### 7.1. HTTP status code

Thông thường:

- 200 OK: kiểm tra thành công theo tiêu chí endpoint.
- 503 Service Unavailable: instance chưa sẵn sàng hoặc thành phần bắt buộc không đáp ứng.
- 500 Internal Server Error: lỗi xử lý endpoint; không nên dùng thay thế tùy tiện cho trạng thái not ready.
- 404 Not Found: path không tồn tại hoặc endpoint không được expose ở listener đó.
- 401/403: caller không được xác thực/ủy quyền cho endpoint được bảo vệ.

Chọn status code nhất quán với công cụ probe. Một số load balancer cho phép cấu hình matcher riêng; không giả định mọi công cụ chỉ coi 200 là healthy hoặc xử lý 3xx giống nhau.

### 7.2. Body tối thiểu

Body của liveness/readiness thường chỉ cần một trạng thái hoặc mã ngắn. Tránh trả stack trace, exception text, dependency URL, IP, hostname hoặc dữ liệu cấu hình.

Không trả trạng thái “healthy” nếu ứng dụng chưa hoàn tất authorization hoặc chưa sẵn sàng nhận traffic. Ngược lại, không trả lỗi chỉ vì một dependency tùy chọn không quan trọng.

### 7.3. Cache và response headers

Health response nên phản ánh trạng thái hiện tại hoặc trạng thái gần nhất theo contract. Có thể dùng Cache-Control: no-store để tránh intermediary giữ response không phù hợp. Nếu sử dụng cache nội bộ cho dependency checks, phải phân biệt cache trạng thái với HTTP response cache.

Không để CDN hoặc shared proxy cache readiness response của một instance rồi áp dụng cho instance khác. Kiểm tra header và routing end-to-end.

## 8. Bảo vệ network exposure

Health endpoint thường cần được gọi từ kubelet, load balancer hoặc monitoring agent. Điều đó không có nghĩa endpoint cần public Internet.

### 8.1. Phân vùng truy cập

- Đặt health listener trên interface hoặc network path nội bộ khi kiến trúc cho phép.
- Giới hạn source network/security group/firewall rule theo caller.
- Tách listener health khỏi public application ingress nếu cần.
- Không expose diagnostic port ra Internet.
- Giới hạn Kubernetes NetworkPolicy hoặc equivalent để chỉ thành phần cần thiết truy cập.
- Rà soát service type, ingress, gateway và load balancer rule.
- Không dựa duy nhất vào private IP như một biện pháp xác thực.

### 8.2. Authentication và authorization

Liveness/readiness do orchestrator gọi có thể cần cơ chế đơn giản tương thích với nền tảng. Nếu không dùng authentication ở endpoint probe, hãy giảm nội dung response và giới hạn network source. Diagnostic endpoint cần authentication mạnh hơn và quyền truy cập riêng.

Các lựa chọn có thể gồm:

- mTLS giữa monitoring agent và diagnostic service.
- Workload identity hoặc token dành riêng cho monitoring.
- Reverse proxy nội bộ xác thực caller.
- Network policy kết hợp response tối thiểu.
- Role riêng chỉ được đọc health diagnostics.

Không dùng một admin credential dùng chung cho probe. Không cho phép health endpoint thực hiện hành động quản trị như restart, flush cache hoặc thay đổi config.

### 8.3. Host header và request routing

Nếu ứng dụng định tuyến health check dựa trên Host header hoặc forwarded header, không tin giá trị do client tùy ý gửi. Cấu hình allowed host rõ ràng và chỉ tin proxy header từ proxy đã được xác minh.

Health endpoint không nên chuyển hướng sang URL do request cung cấp. Redirect hoặc callback động có thể tạo SSRF hoặc khiến probe kiểm tra nhầm host.

## 9. Dependency check an toàn

Một health check có thể gây hại nếu nó gọi dependency không giới hạn hoặc nhận target từ caller.

Nguyên tắc:

- Danh sách dependency được xác định trong cấu hình tin cậy.
- Không nhận hostname, URL, IP hoặc port tùy ý từ query parameter.
- Dùng timeout ngắn và rõ ràng.
- Giới hạn số lần retry; probe thường không nên retry sâu.
- Giới hạn concurrency và dùng single-flight hoặc cache trạng thái khi phù hợp.
- Không quét port hoặc gọi nhiều endpoint chỉ để kiểm tra health.
- Không gửi credential tới host ngoài allowlist.
- Không kiểm tra dịch vụ metadata của cloud hoặc địa chỉ link-local như một phần probe.
- Dùng circuit breaker và fallback để tránh fan-out khi dependency đang lỗi.
- Che thông tin kết nối trong log và response.

Nếu health endpoint nhận tham số component, chỉ cho phép tên component trong allowlist và chỉ trả trạng thái tổng quát. Không cho người gọi chọn URL để endpoint fetch, vì đó có thể biến health endpoint thành SSRF proxy.

### 9.1. Cache dependency state

Có thể kiểm tra dependency ở background rồi lưu trạng thái gần nhất để endpoint trả lời nhanh. Cách này giảm tải và tránh probe đồng bộ chặn request. Cần ghi thời điểm kiểm tra và age của trạng thái; nếu dữ liệu quá cũ, response phải phản ánh unknown/stale theo contract.

Không để cache status cũ báo healthy vô thời hạn. Đặt TTL, xử lý lỗi refresh và giám sát tuổi của health sample.

### 9.2. Timeout và retry budget

Tổng thời gian của health check cần nhỏ hơn timeout của caller. Nếu caller timeout trước, kết quả có thể bị hiểu sai hoặc probe chồng lấn. Thiết kế timeout theo từng dependency và ngân sách tổng.

Ví dụ tham chiếu:

| Thành phần | Timeout minh họa | Ghi chú |
|---|---:|---|
| Local process check | Rất ngắn | Không gọi network dependency |
| Readiness dependency check | Vài trăm ms đến giới hạn theo SLO | Chỉ dependency thiết yếu |
| Diagnostic check | Có thể dài hơn nhưng phải giới hạn | Chỉ dành cho caller nội bộ |
| Probe interval | Theo nền tảng và tải | Tránh tần suất quá dày |
| Cache TTL | Ngắn hơn mức chấp nhận trạng thái stale | Theo dõi tuổi mẫu |

Các con số cần được xác định theo latency thực tế và nền tảng triển khai; không sao chép thành mặc định chung.

## 10. Kubernetes probes

Kubernetes hỗ trợ startupProbe, livenessProbe và readinessProbe. Kubelet thực hiện probe theo cấu hình và cập nhật trạng thái container/pod; readiness ảnh hưởng tới việc pod được xem là endpoint sẵn sàng của Service.

### 10.1. Khác biệt hành vi

| Probe | Khi thành công | Khi thất bại vượt ngưỡng |
|---|---|---|
| startupProbe | Đánh dấu startup hoàn tất; các probe khác bắt đầu | Container có thể bị restart |
| livenessProbe | Container được xem là còn sống | Kubelet restart container |
| readinessProbe | Pod được xem là sẵn sàng nhận traffic | Pod bị đánh dấu not ready và loại khỏi endpoint routing tương ứng |

Readiness failure không nhất thiết restart container. Liveness failure có thể restart. Startup probe giúp bảo vệ ứng dụng khởi động chậm khỏi liveness check quá sớm.

### 10.2. Ví dụ cấu hình

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: example-api
spec:
  containers:
    - name: api
      image: example/api:stable
      ports:
        - name: http
          containerPort: 8080
      startupProbe:
        httpGet:
          path: /health/startup
          port: http
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 36
      livenessProbe:
        httpGet:
          path: /health/live
          port: http
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3
      readinessProbe:
        httpGet:
          path: /health/ready
          port: http
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 2
~~~

Đây là ví dụ cấu trúc, không phải cấu hình áp dụng cho mọi workload. Cần điều chỉnh initial delay, period, timeout, success/failure threshold và startup budget theo thời gian khởi động, latency và yêu cầu availability. Tránh probe quá dày hoặc timeout quá thấp gây false negative.

### 10.3. Probe handler và quyền truy cập

Kubernetes HTTP probe có thể cấu hình HTTP headers và scheme. Cần bảo đảm kubelet truy cập được endpoint qua network path thực tế. Nếu ứng dụng dùng authentication bắt buộc, kiểm tra khả năng cấu hình probe và bảo vệ credential trong manifest/secret. Không đưa token vào header nếu có thể tránh; ưu tiên endpoint tối thiểu trên đường mạng chỉ kubelet hoặc node được phép truy cập.

Không mở public ingress chỉ để kubelet gọi probe. Phân biệt container port, Service port, Ingress và node-level probe path.

## 11. Load balancer và service discovery

Load balancer có thể dùng health check để quyết định backend nào nhận traffic. Service discovery có thể loại instance khỏi danh sách endpoint khi readiness thay đổi.

Cần xác định:

- Protocol, path và port health check.
- Success status matcher.
- Timeout và interval.
- Healthy/unhealthy threshold.
- Source IP hoặc security group của health checker.
- TLS certificate validation và SNI nếu health check dùng HTTPS.
- Hành vi khi tất cả backend unhealthy.
- Cách xử lý connection đang mở khi backend bị loại.
- Sự khác biệt giữa health check nội bộ và synthetic check từ Internet.

Nếu health check chỉ kiểm tra TCP port, nó có thể báo healthy khi ứng dụng không xử lý được request. Nếu health check gọi endpoint quá sâu, nó có thể tạo tải hoặc gây false negative. Chọn mức kiểm tra phù hợp với mục đích routing.

### 11.1. Health check và fail-open/fail-closed

Một số load balancer có thể fail-open khi mọi backend đều unhealthy hoặc có hành vi fallback khác. Cần đọc semantics cụ thể của nền tảng và kiểm thử. Không giả định trạng thái unhealthy luôn đồng nghĩa không có traffic.

Đối với dịch vụ nhạy cảm, xác định rõ khi không có backend healthy thì request nên bị từ chối, chuyển vùng dự phòng hay tiếp tục tới backend theo cơ chế emergency. Ghi quyết định trong runbook.

## 12. Graceful shutdown và readiness draining

Khi instance chuẩn bị shutdown, readiness cần chuyển sang not ready trước khi process kết thúc để ngừng nhận traffic mới. Sau đó ứng dụng hoàn tất request đang chạy, dừng consumer và đóng kết nối theo thứ tự.

Luồng tham chiếu:

1. Nhận tín hiệu shutdown hoặc preStop event.
2. Đặt trạng thái nội bộ thành draining.
3. Readiness endpoint trả not ready.
4. Service discovery/load balancer bắt đầu ngừng route request mới.
5. Ứng dụng tiếp tục xử lý request đang hoạt động trong grace period.
6. Worker ngừng nhận job mới và hoàn tất hoặc nhả lease theo policy.
7. Đóng connection pool, flush telemetry và kết thúc process.
8. Nếu hết grace period, xử lý timeout và cleanup theo chính sách.

Readiness cần chuyển trạng thái đủ sớm để hạ tầng cập nhật endpoint. Có thể cần một khoảng drain delay tùy nền tảng, nhưng không dùng sleep cố định dài mà không đo propagation delay.

Không để liveness thất bại ngay khi draining bắt đầu nếu điều đó khiến orchestrator restart process thay vì cho phép shutdown có kiểm soát.

## 13. Rate limiting và chống lạm dụng

Health endpoint thường nhẹ, nhưng có thể bị gọi với tần suất cao hoặc bị dùng để tạo tải lên dependency nếu nó thực hiện deep check.

Biện pháp:

- Giới hạn nguồn truy cập ở network layer.
- Giới hạn request rate và concurrent requests.
- Không cho phép caller yêu cầu kiểm tra tùy ý.
- Cache dependency state và giới hạn refresh concurrency.
- Giới hạn response size và thời gian xử lý.
- Không ghi log chi tiết cho mọi probe thành công nếu gây nhiễu.
- Phân biệt monitoring traffic với user traffic.
- Cảnh báo khi probe rate tăng bất thường hoặc caller lạ xuất hiện.

Nếu probe rate bị giới hạn quá thấp, orchestrator có thể nhận false failure khi nhiều probe hợp lệ cùng đến. Thiết kế limit theo số caller và interval dự kiến, không áp dụng một ngưỡng chung thiếu căn cứ.

## 14. Health endpoint và thông tin nhạy cảm

Endpoint công khai có thể trở thành kênh reconnaissance nếu response tiết lộ trạng thái thành phần hoặc cấu hình nội bộ. Kẻ tấn công có thể dùng thông tin đó để xác định công nghệ, phiên bản, hostname, dependency và thời điểm hệ thống suy yếu.

Không trả:

- Tên hoặc phiên bản chính xác của framework, database, broker nếu không cần.
- Hostname, private IP, port và topology.
- Database/schema/table name.
- Queue/topic/bucket hoặc internal service URL.
- Credential, token, key, certificate private material.
- Stack trace hoặc exception message.
- Filesystem path, environment variable hoặc config dump.
- User/tenant identifier hoặc dữ liệu nghiệp vụ.
- Thông tin deployment chi tiết không phục vụ caller.

Có thể trả mã lỗi chung và correlation ID để đội vận hành tra cứu log. Diagnostic chi tiết cần quyền truy cập riêng và không nên được public ingress route.

### 14.1. Timing và side-channel

Response time có thể vô tình tiết lộ dependency đang chậm hoặc trạng thái nội bộ. Với endpoint public, giữ response đơn giản và không thực hiện deep check đồng bộ. Không trả thời gian chi tiết của từng dependency cho caller không được ủy quyền.

## 15. Health endpoint không phải monitoring toàn diện

Một health endpoint chỉ kiểm tra một tập điều kiện tại một thời điểm. Nó không thay thế metrics, logs, traces, synthetic monitoring, alerting hoặc SLO.

| Công cụ | Câu hỏi |
|---|---|
| Health endpoint | Instance có đáp ứng tiêu chí trạng thái cụ thể không? |
| Metrics | Hệ thống đang vận hành với latency, error và resource usage thế nào? |
| Logs | Sự kiện và lỗi nào đã xảy ra? |
| Traces | Request đi qua những thành phần nào và chậm ở đâu? |
| Synthetic monitoring | Người dùng bên ngoài có hoàn tất luồng quan trọng không? |
| SLO/error budget | Mức độ dịch vụ đáp ứng mục tiêu trong thời gian dài ra sao? |

Không thêm quá nhiều logic vào health endpoint để biến nó thành dashboard. Dùng telemetry chuyên biệt để cung cấp chẩn đoán sâu và bảo vệ quyền truy cập phù hợp.

## 16. Health endpoint trong kiến trúc microservices

Trong hệ thống nhiều dịch vụ, một health endpoint có thể bị gọi bởi nhiều tầng: kubelet, load balancer, service mesh, API gateway và monitoring agent. Cần tránh các vòng phụ thuộc.

Ví dụ, service A gọi health của B; B gọi health của C; C lại gọi health của A. Nếu các check đồng bộ, một sự cố có thể tạo chuỗi timeout và deadlock. Health endpoint nên trả trạng thái cục bộ hoặc dependency set được chọn, không gọi đệ quy qua toàn bộ service graph.

Các nguyên tắc:

- Mỗi service sở hữu health contract của chính nó.
- Không để health check gọi lại caller hoặc phụ thuộc vòng.
- Chọn dependency critical theo chức năng của service.
- Dùng timeout tổng và circuit breaker.
- Không kiểm tra mọi downstream cho mọi probe.
- Theo dõi dependency graph bằng telemetry riêng.
- Tách readiness theo workload khi cần.
- Tránh để một dịch vụ tùy chọn loại toàn bộ hệ thống khỏi traffic.

## 17. Network segmentation và service mesh

Health endpoint có thể được kiểm tra qua pod network, node network, service mesh sidecar hoặc load balancer. Các lớp này có thể làm thay đổi source identity, TLS termination và đường đi request.

Cần rà soát:

- NetworkPolicy hoặc firewall có cho đúng caller tới health port không?
- Sidecar có intercept health path hoặc yêu cầu mTLS không?
- Kubelet probe có bypass service mesh theo cấu hình hay không?
- Load balancer health checker có source range riêng không?
- Diagnostic path có bị route qua public gateway không?
- Ingress có rewrite path hoặc redirect health request không?
- TLS certificate/SNI có được xác minh đúng không?
- Proxy header có thể bị client giả mạo không?

Không tắt toàn bộ mTLS hoặc network policy chỉ để probe hoạt động. Tạo ngoại lệ hẹp theo identity, port và path; ghi rõ owner và lý do.

## 18. Xử lý lỗi và trạng thái không xác định

Health check có thể gặp timeout, lỗi DNS, TLS failure, connection pool exhaustion, partial response hoặc trạng thái không xác định. Cần định nghĩa kết quả cho từng trường hợp.

Ví dụ trạng thái nội bộ:

- Healthy: kiểm tra thành công.
- Unhealthy: điều kiện bắt buộc thất bại.
- Degraded: service vẫn phục vụ một phần chức năng.
- Unknown: chưa có mẫu mới hoặc không thể xác định.
- Starting: chưa hoàn tất startup.
- Draining: không nhận request mới.

Không biến mọi exception thành healthy. Cũng không biến mọi lỗi dependency thành liveness failure. Ánh xạ trạng thái sang HTTP status theo contract của từng endpoint.

Nếu diagnostic store hoặc monitoring backend lỗi, endpoint liveness không nên phụ thuộc vào nó. Health endpoint nên tránh ghi log đồng bộ tới một dịch vụ đang lỗi nếu điều đó làm endpoint cũng thất bại.

## 19. Kiểm thử health endpoint trong phạm vi được duyệt

Kiểm thử sử dụng môi trường, workload và caller thử nghiệm. Không tạo tải lớn hoặc chủ động làm sập dependency production nếu chưa có phê duyệt riêng.

### 19.1. Endpoint contract và response

- Xác minh từng endpoint có mục đích rõ ràng.
- Kiểm tra status code và response body theo contract.
- Xác minh response không chứa secret, hostname, private IP hoặc stack trace.
- Kiểm tra redirect, cache header và content type.
- Kiểm tra endpoint không nhận URL/host tùy ý làm target kiểm tra.
- Xác minh lỗi nội bộ không làm lộ chi tiết cho caller public.

### 19.2. Network exposure và access control

- Xác minh health port chỉ truy cập được từ caller được phê duyệt.
- Kiểm tra diagnostic endpoint yêu cầu identity và role phù hợp.
- Kiểm tra public ingress không route diagnostic path.
- Xác minh firewall/NetworkPolicy chỉ mở source và port cần thiết.
- Kiểm tra Host/forwarded header không thể làm thay đổi routing ngoài policy.
- Kiểm tra mTLS hoặc workload identity theo cấu hình thực tế.

### 19.3. Probe semantics

- Làm chậm startup trong môi trường thử nghiệm và xác minh startup probe không gây restart sớm.
- Làm cho dependency tùy chọn lỗi và xác minh liveness vẫn thành công.
- Làm cho dependency bắt buộc lỗi và xác minh readiness phản ánh đúng policy.
- Kiểm tra process deadlock hoặc local server failure được liveness phát hiện.
- Kiểm tra readiness chuyển not ready khi draining.
- Xác minh readiness failure không tự restart container ngoài thiết kế.
- Kiểm tra false positive/negative với latency gần ngưỡng.

### 19.4. Timeout, tải và cascade

- Gửi probe theo tần suất dự kiến và kiểm tra request overhead.
- Mô phỏng dependency chậm trong môi trường test.
- Xác minh timeout và concurrency limit hoạt động.
- Kiểm tra nhiều instance không tạo burst dependency check đồng thời.
- Xác minh cache status không stale vô thời hạn.
- Kiểm tra circuit breaker và fallback không tạo vòng gọi lặp.
- Kiểm tra rate limit không chặn caller hợp lệ.

### 19.5. Orchestrator và load balancer

- Xác minh kubelet hoặc load balancer gọi đúng path/port.
- Kiểm tra success matcher và threshold.
- Kiểm tra tất cả backend unhealthy theo fail-open/fail-closed policy.
- Xác minh pod bị loại khỏi service endpoints khi not ready.
- Kiểm tra graceful shutdown và connection draining.
- Xác minh probe không bị redirect hoặc cache nhầm.
- Kiểm tra service mesh/network policy không chặn caller hợp lệ.

### 19.6. Điều kiện dừng

Dừng kiểm thử nếu probe tạo restart hàng loạt, loại toàn bộ backend ngoài dự kiến, tạo tải dependency bất thường, làm lộ dữ liệu thật hoặc truy cập endpoint ngoài scope. Ghi môi trường, caller identity, endpoint, thời điểm, status code và correlation ID; không ghi secret hoặc diagnostic payload nhạy cảm. Báo đầu mối theo Rules of Engagement.

## 20. Ví dụ: API service chạy trên Kubernetes

Một API service có endpoint nghiệp vụ cần database để đọc/ghi, cache để tăng tốc và message broker để phát event. Cache là dependency tùy chọn; database là dependency bắt buộc cho phần lớn request; broker chỉ bắt buộc với thao tác tạo đơn.

Thiết kế tham chiếu:

| Endpoint | Kiểm tra | Caller | Response |
|---|---|---|---|
| /health/startup | Config, route và initialization hoàn tất | Kubelet | Tối thiểu, 200 khi startup xong |
| /health/live | Process/event loop hoạt động | Kubelet | 200 khi process có thể tiếp tục |
| /health/ready | API có thể nhận request hiện tại; database pool sẵn sàng | Kubelet/LB nội bộ | 200 hoặc 503 |
| /internal/health/dependencies | Trạng thái database, cache, broker ở mức tổng quát | Monitoring nội bộ có quyền | Chi tiết giới hạn, audit |
| Metrics endpoint | Counters, latency, queue lag | Monitoring agent | Không chứa credential hoặc payload |

Quy tắc:

- Cache lỗi không làm liveness thất bại; ứng dụng có fallback hoặc readiness vẫn true nếu request có thể xử lý.
- Database lỗi khiến readiness false nếu API không thể phục vụ chức năng cốt lõi.
- Broker lỗi có thể làm readiness false cho worker publish bắt buộc; API đọc vẫn có thể sẵn sàng nếu route/workload được tách riêng.
- Liveness không gọi database hoặc broker.
- Dependency diagnostic có timeout, cache trạng thái và không nhận host từ request.
- Khi shutdown, readiness chuyển false trước khi process ngừng nhận request mới.

Cấu hình probe trong Kubernetes cần được điều chỉnh theo thời gian khởi động và SLO. Không dùng một probe deep check chung cho mọi workload.

## 21. Mẫu hồ sơ kiểm soát health endpoint

YAML sau minh họa cách ghi nhận health endpoints cho một service. Các giá trị cần điều chỉnh theo nền tảng và luồng traffic thực tế.

~~~yaml
health_endpoints:
  service:
    id: orders-api
    owner: platform-api-team
    environment: production
  endpoints:
    startup:
      path: /health/startup
      purpose: initialization_complete
      caller: kubelet
      response_detail: minimal
    liveness:
      path: /health/live
      purpose: process_can_continue
      checks:
        - local_runtime
      dependency_calls: forbidden
      caller: kubelet
      response_detail: minimal
    readiness:
      path: /health/ready
      purpose: accept_business_traffic
      critical_dependencies:
        - database_pool
      optional_dependencies:
        - cache
      caller:
        - kubelet
        - internal_load_balancer
      response_detail: minimal
    diagnostic:
      path: /internal/health/dependencies
      purpose: operational_diagnostics
      authentication: workload_identity
      authorization: monitoring_read_role
      network_scope: management_network
      response_detail: restricted
  network:
    public_ingress: false
    allowed_sources:
      - cluster_probe_network
      - monitoring_subnet
    tls: required_by_platform_policy
  controls:
    timeout_ms: policy_defined
    interval_seconds: policy_defined
    failure_threshold: policy_defined
    rate_limit: enabled
    dependency_cache_ttl_seconds: policy_defined
    caller_supplied_target: forbidden
    response_cache: disabled
  lifecycle:
    readiness_false_on_draining: true
    graceful_shutdown: required
    connection_drain: required
  logging:
    log_secrets: false
    log_full_diagnostic: false
    record_caller_and_result: true
  review:
    last_verified: "2026-11-28"
    test_suite: health-endpoint-security
~~~

Các giá trị policy_defined cần được xác định theo latency, startup duration, probe frequency, SLO và yêu cầu của orchestrator. Không sao chép mẫu thành cấu hình mặc định cho mọi ứng dụng.

## 22. Chỉ số giám sát

Health endpoint cần được giám sát cùng với metrics ứng dụng và hạ tầng. Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Probe success/failure rate | Tỷ lệ probe thành công/thất bại theo loại endpoint |
| Probe latency | Thời gian phản hồi của từng health check |
| Readiness transition count | Số lần instance chuyển ready/not ready |
| Liveness restart count | Số lần container/process restart do liveness |
| Startup duration | Thời gian từ start tới startup success |
| Dependency check latency | Độ trễ của từng dependency check |
| Dependency status age | Tuổi của mẫu health gần nhất |
| Probe request rate | Tần suất probe theo caller/source |
| Unauthorized health access | Số request diagnostic bị từ chối |
| Health response size | Kích thước response và thay đổi bất thường |
| Backend healthy count | Số backend còn được route traffic |
| Drain completion time | Thời gian từ draining tới process exit |
| Probe-induced load | CPU, connection và request overhead do health check |

Theo dõi theo service, endpoint, instance, caller và dependency. Tăng liveness failure có thể là triệu chứng của resource exhaustion hoặc probe timeout; cần đối chiếu application metrics và node status trước khi kết luận process lỗi.

## 23. Sai lầm thường gặp

**Dùng một endpoint deep check cho cả liveness và readiness.** Dependency chậm có thể làm orchestrator restart hàng loạt. Tách mục đích và chỉ kiểm tra thành phần phù hợp.

**Để liveness gọi database hoặc API ngoài.** Dependency failure không đồng nghĩa process chết. Giữ liveness ở phạm vi cục bộ và có khả năng tự phục hồi.

**Trả toàn bộ dependency detail ra public endpoint.** Response có thể tiết lộ topology và công nghệ nội bộ. Tách diagnostic và giới hạn quyền.

**Expose health port ra Internet để monitoring dễ gọi.** Endpoint trở thành điểm reconnaissance và có thể bị lạm dụng. Giới hạn network path và caller.

**Cho caller truyền URL để health check.** Endpoint có thể bị biến thành SSRF proxy. Dùng dependency allowlist phía server.

**Probe quá thường xuyên hoặc timeout quá thấp.** Probe có thể tạo tải và false negative. Đo latency và cấu hình threshold phù hợp.

**Retry sâu trong mỗi probe.** Một lỗi tạm thời có thể nhân thành nhiều request. Giới hạn retry và dùng cache/circuit breaker.

**Đánh dấu readiness false vì dependency tùy chọn lỗi.** Instance có thể bị loại dù vẫn phục vụ được. Phân loại dependency theo chức năng và fallback.

**Dùng readiness thay cho liveness.** Instance treo có thể vẫn được xem là sống nếu readiness check chỉ đọc trạng thái cũ. Xác định tín hiệu process health riêng.

**Không xử lý graceful shutdown.** Instance có thể bị loại quá muộn hoặc request đang chạy bị cắt. Chuyển readiness trước và drain connection.

**Cache response health ở shared proxy.** Trạng thái của instance này có thể bị dùng cho instance khác. Tránh cache HTTP response hoặc phân vùng đúng.

**Coi health endpoint là monitoring đầy đủ.** Một probe không thay thế metrics, logs, traces, synthetic check và SLO.

## 24. Quy trình rà soát health endpoint

Một vòng rà soát có thể thực hiện theo trình tự:

1. Liệt kê mọi health, probe, status, diagnostic và metrics endpoint của service.
2. Xác định caller: kubelet, load balancer, service mesh, monitoring agent hoặc người vận hành.
3. Ghi listener, interface, port, path, protocol, ingress và network zone.
4. Phân loại endpoint thành startup, liveness, readiness, dependency health hoặc diagnostic.
5. Xác định từng điều kiện kiểm tra, dependency, timeout, retry, cache và failure behavior.
6. Xác minh liveness không phụ thuộc sâu vào dependency ngoài hoặc tạo restart cascade.
7. Kiểm tra response không tiết lộ secret, topology, hostname, version hoặc stack trace.
8. Rà soát authentication, authorization, mTLS, source allowlist và rate limit.
9. Kiểm tra Kubernetes probe, load balancer matcher, service discovery và fail-open/fail-closed behavior.
10. Xác minh graceful shutdown, readiness draining và connection handling.
11. Kiểm thử timeout, dependency failure, startup delay, caller không hợp lệ và probe load trong scope được duyệt.
12. Ghi phát hiện, bằng chứng, Owner, mức ưu tiên và thời hạn khắc phục; cập nhật attack surface inventory.

Mỗi health endpoint cần có owner, purpose, caller, network exposure, response contract, dependency set, timeout, threshold, access policy và bằng chứng kiểm thử. Khi các thông tin này được duy trì, nhóm vận hành và bảo mật có thể xác định endpoint nào đang mở, ai đang sử dụng và lỗi probe có thể ảnh hưởng tới availability ra sao.

## Kết luận

Health endpoint là một điểm vào vận hành có thể ảnh hưởng tới routing, restart và khả năng phục hồi của dịch vụ. Thiết kế an toàn cần tách liveness, readiness và startup theo đúng câu hỏi; giữ liveness đơn giản; chỉ đưa dependency thiết yếu vào readiness; giới hạn diagnostic detail; kiểm soát caller bằng network policy và identity; đặt timeout, threshold, cache và rate limit phù hợp; đồng thời xử lý graceful shutdown và connection draining. Khi health endpoint được kiểm kê cùng caller, network path, response contract và failure behavior, tổ chức có thể giảm lộ thông tin nội bộ, tránh probe-induced outage và duy trì khả năng phục vụ ổn định.
