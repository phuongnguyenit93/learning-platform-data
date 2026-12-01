# Tách startup, readiness và liveness ở mức khái niệm vận hành

Trong chương **Vòng đời triển khai và cập nhật ứng dụng an toàn**, bài học này phân biệt ba câu hỏi vận hành thường bị gộp thành một: ứng dụng đã khởi động xong chưa, hiện tại có thể nhận traffic chưa và tiến trình còn hoạt động đúng hay đã rơi vào trạng thái cần khởi động lại. Ba trạng thái startup, readiness và liveness phục vụ các quyết định khác nhau trong vòng đời container. Thiết kế đúng giúp tránh đưa instance chưa sẵn sàng vào phục vụ, đồng thời tránh restart một ứng dụng chỉ vì dependency tạm thời gặp sự cố.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi triển khai image thành container, runtime có thể khởi chạy tiến trình rất nhanh, nhưng điều đó không có nghĩa ứng dụng đã nạp cấu hình, kết nối dependency hoặc sẵn sàng phục vụ. Startup, readiness và liveness giúp hệ thống điều phối vòng đời theo đúng trạng thái thực tế của ứng dụng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt startup, readiness và liveness theo câu hỏi mà mỗi trạng thái trả lời.
- Giải thích vì sao container ở trạng thái running chưa chắc đã phục vụ được request.
- Phân biệt Docker HEALTHCHECK với startup/readiness/liveness probe của orchestrator.
- Hiểu hành vi khi probe thành công, thất bại và vượt ngưỡng.
- Thiết kế endpoint hoặc command kiểm tra sức khỏe phù hợp.
- Chọn timeout, period, failure threshold và startup budget hợp lý.
- Tránh dùng liveness để kiểm tra dependency bên ngoài một cách thiếu kiểm soát.
- Kết hợp readiness với rolling update, load balancer và service discovery.
- Quan sát trạng thái health bằng Docker, Compose và Kubernetes.
- Chẩn đoán các tình huống khởi động chậm, chưa sẵn sàng, deadlock và restart loop.

## 1. Ba câu hỏi vận hành khác nhau

Một ứng dụng container có thể đã tạo process nhưng chưa hoàn tất khởi tạo. Nó cũng có thể khởi động thành công nhưng chưa thể nhận request vì đang warm cache, chờ migration hoặc chưa kết nối được dependency bắt buộc. Trong một số tình huống, ứng dụng đã phục vụ bình thường nhưng sau đó bị deadlock hoặc không còn xử lý request.

Ba khái niệm tương ứng với ba câu hỏi:

| Khái niệm | Câu hỏi | Hành động vận hành thường gắn với nó |
|---|---|---|
| Startup | Ứng dụng đã hoàn tất giai đoạn khởi động chưa? | Cho phép chuyển sang kiểm tra readiness/liveness hoặc xác định startup thất bại |
| Readiness | Instance có thể nhận và xử lý traffic ngay lúc này không? | Đưa instance vào hoặc rút instance khỏi tập endpoint nhận traffic |
| Liveness | Tiến trình còn ở trạng thái có thể tiếp tục hoạt động không? | Nếu thất bại liên tục, yêu cầu runtime/orchestrator khởi động lại container |

Có thể hình dung vòng đời:

~~~text
Container được tạo
      |
      v
Process bắt đầu chạy
      |
      v
STARTUP: nạp cấu hình, khởi tạo runtime, warm-up
      |
      +---- startup thất bại quá ngưỡng ----> restart / đánh dấu lỗi
      |
      v
STARTUP hoàn tất
      |
      v
READINESS: đủ điều kiện nhận traffic?
      |
      +---- chưa sẵn sàng ----> không nhận traffic mới
      |
      +---- sẵn sàng ---------> nhận traffic
      |
      v
LIVENESS: process còn hoạt động đúng?
      |
      +---- thất bại liên tục -> restart theo chính sách
      |
      +---- thành công -------> tiếp tục chạy
~~~

Sơ đồ mô tả ý nghĩa vận hành chung. Chi tiết hành vi phụ thuộc nền tảng. Docker Engine có HEALTHCHECK để báo trạng thái health; Kubernetes có startup, readiness và liveness probe riêng. Không nên coi ba thuật ngữ này là ba trạng thái mặc định giống nhau trong mọi container runtime.

## 2. Vì sao process running chưa có nghĩa ứng dụng đã sẵn sàng?

Docker hoặc container runtime thường xác định container đang chạy dựa trên trạng thái tiến trình chính. Nếu PID 1 còn tồn tại, container có thể ở trạng thái running dù ứng dụng chưa mở cổng HTTP hoặc chưa thể xử lý nghiệp vụ.

Ví dụ:

1. JVM bắt đầu khởi tạo.
2. Ứng dụng đọc cấu hình và nạp class.
3. Connection pool bắt đầu tạo kết nối.
4. Ứng dụng chạy migration hoặc kiểm tra schema.
5. Cache được nạp từ nguồn dữ liệu.
6. HTTP server bắt đầu nhận request.

Trong khoảng giữa bước 1 và bước 6, process có thể đang chạy nhưng client gửi request sẽ nhận connection refused, timeout hoặc lỗi 503.

Một ví dụ khác là ứng dụng khởi động xong, trả HTTP 200 nhưng sau đó một worker thread bị deadlock. Process vẫn tồn tại và cổng vẫn mở, nhưng request nghiệp vụ không được xử lý. Một TCP check đơn giản có thể vẫn thành công trong tình huống này.

Do đó, cần đo trạng thái ở cấp ứng dụng thay vì chỉ dựa vào sự tồn tại của process hoặc container.

## 3. Startup: xác định giai đoạn khởi động đã hoàn tất

Startup là giai đoạn ứng dụng chuyển từ lúc process bắt đầu chạy sang trạng thái đã hoàn tất các bước khởi tạo cần thiết. Những công việc này có thể gồm:

- Đọc và xác thực cấu hình.
- Khởi tạo framework, dependency injection và runtime.
- Nạp chứng thư, key hoặc cấu hình bảo mật.
- Tạo connection pool tới dependency bắt buộc.
- Kiểm tra schema hoặc thực hiện migration theo quy trình.
- Nạp model, cache hoặc dữ liệu khởi tạo.
- Khởi tạo worker và scheduler.
- Mở listener phục vụ request.

Startup không nhất thiết đồng nghĩa readiness. Ứng dụng có thể đã hoàn tất khởi tạo nội bộ nhưng vẫn tạm thời không sẵn sàng do dependency đang mất kết nối hoặc đang trong giai đoạn chuyển traffic.

### Startup check trả lời điều gì?

Startup check nên xác nhận ứng dụng đã vượt qua các bước khởi tạo bắt buộc để bước sang chế độ vận hành bình thường. Nó không nên chờ mọi hệ thống bên ngoài hoạt động hoàn hảo nếu các dependency đó có thể được phục hồi sau khi process đã khởi động.

Ví dụ, ứng dụng có thể hoàn tất khởi tạo server và cấu hình, nhưng database tạm thời không sẵn sàng. Tùy kiến trúc, ứng dụng có thể tiếp tục retry kết nối và giữ readiness là false. Không nhất thiết phải coi đây là lỗi startup khiến container bị restart liên tục.

### Startup probe trong Kubernetes

Kubernetes có startup probe để bảo vệ ứng dụng khởi động chậm. Trong khi startup probe chưa thành công, kubelet chưa chạy readiness và liveness probe cho container đó. Khi startup probe vượt ngưỡng thất bại, kubelet xử lý container như startup thất bại và khởi động lại theo chính sách.

Ví dụ:

~~~yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 30
~~~

Với chu kỳ 5 giây và failure threshold 30, ngân sách chờ có thể xấp xỉ 150 giây, chưa tính một số chi tiết về lần kiểm tra đầu tiên và thời gian thực thi probe. Cần đặt giá trị theo thời gian khởi động thực tế và tải lúc deploy.

Startup probe giúp tránh liveness probe kết luận ứng dụng khởi động chậm là bị treo. Nó không thay thế readiness và không tự bảo đảm ứng dụng đã có thể nhận traffic.

## 4. Readiness: quyết định có nhận traffic hay không

Readiness biểu thị instance có đủ điều kiện phục vụ request tại thời điểm kiểm tra hay không. Một ứng dụng có thể đang chạy bình thường nhưng readiness vẫn false.

Các nguyên nhân hợp lý khiến instance chưa ready:

- Đang warm-up hoặc nạp cache cần thiết.
- Chưa kết nối được database bắt buộc.
- Chưa lấy được cấu hình hoặc lease cần thiết.
- Đang xử lý chuyển đổi trạng thái nội bộ.
- Đã nhận tín hiệu shutdown và ngừng nhận request mới.
- Pool tài nguyên cần thiết đã cạn và ứng dụng chủ động từ chối nhận thêm tải.
- Instance chưa hoàn tất bước đồng bộ cần thiết sau khi khởi động.

Readiness thường điều khiển việc đưa instance vào hoặc rút instance khỏi endpoint nhận traffic. Khi readiness false, orchestrator hoặc service discovery có thể ngừng gửi request mới tới instance. Tiến trình vẫn tiếp tục chạy để có thể phục hồi.

### Readiness không phải lệnh restart

Một lần readiness thất bại không nên mặc định làm container restart. Nếu database tạm mất kết nối, ứng dụng có thể vẫn chạy và tự kết nối lại khi database phục hồi. Restart liên tục tất cả instance trong lúc database gặp sự cố có thể làm tình hình nặng hơn.

Readiness giúp tách trạng thái “đang sống” khỏi trạng thái “có thể nhận việc”. Khi dependency phục hồi và ứng dụng sẵn sàng, probe có thể thành công trở lại, instance được đưa vào tập endpoint.

### Readiness trong Kubernetes

Ví dụ:

~~~yaml
readinessProbe:
  httpGet:
    path: /health/ready
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 2
~~~

Khi probe thất bại đủ số lần theo cấu hình, Pod được đánh dấu not ready. Endpoint controller/service routing sẽ cập nhật danh sách endpoint phù hợp. Việc cập nhật có độ trễ nhất định; readiness false không bảo đảm mọi kết nối đang tồn tại bị đóng ngay lập tức.

Với success threshold lớn hơn 1, ứng dụng cần có nhiều lần kiểm tra thành công liên tiếp trước khi được đánh dấu ready lại. Điều này có thể giảm dao động trạng thái khi hệ thống đang phục hồi.

## 5. Liveness: xác định tiến trình có cần được khởi động lại

Liveness biểu thị ứng dụng còn có thể tiếp tục hoạt động hay đã rơi vào trạng thái không thể tự phục hồi. Liveness probe nên phát hiện lỗi nội tại nghiêm trọng như:

- Event loop bị treo.
- Deadlock làm ứng dụng không xử lý được công việc.
- Main service loop ngừng tiến triển.
- Internal worker thiết yếu bị kẹt và không có cơ chế phục hồi.
- Ứng dụng ở trạng thái lỗi không thể tự hồi phục bằng retry thông thường.

Nếu liveness thất bại liên tục vượt ngưỡng, orchestrator có thể kết thúc và khởi động lại container theo restart policy.

### Liveness không nên kiểm tra mọi dependency

Một thiết kế dễ gây sự cố là để liveness gọi database, message broker và mọi API bên ngoài. Khi một dependency tạm thời mất kết nối, liveness của tất cả ứng dụng phụ thuộc có thể đồng loạt thất bại. Orchestrator sau đó restart hàng loạt container dù process vẫn có thể phục hồi bằng retry.

Hậu quả có thể là:

- Restart storm.
- Mất kết nối đồng loạt và tăng tải khởi tạo.
- Connection pool tạo lại cùng lúc.
- Retry dồn dập tới dependency đang yếu.
- Tăng thời gian phục hồi và giảm khả năng quan sát nguyên nhân gốc.

Liveness nên trả lời câu hỏi về khả năng tự tiến triển của chính ứng dụng. Dependency readiness thường phù hợp hơn để quyết định instance có nhận traffic hay không.

### Liveness trong Kubernetes

Ví dụ:

~~~yaml
livenessProbe:
  httpGet:
    path: /health/live
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

Nếu probe thất bại liên tiếp theo cấu hình, kubelet sẽ restart container. Việc restart có thể khiến ứng dụng mất dữ liệu trong bộ nhớ, thực hiện lại startup và tạo thêm tải lên dependency. Vì vậy, liveness cần được thiết kế cẩn thận.

## 6. So sánh startup, readiness và liveness

| Đặc điểm | Startup | Readiness | Liveness |
|---|---|---|---|
| Mục đích | Xác nhận khởi tạo đã hoàn tất | Xác định có nhận traffic không | Phát hiện trạng thái cần restart |
| Giai đoạn chính | Đầu vòng đời process | Sau startup và trong suốt vận hành | Trong suốt vận hành |
| Thất bại thường dẫn tới | Startup timeout/failure, có thể restart | Rút khỏi endpoint nhận traffic | Restart sau khi vượt ngưỡng |
| Dependency bên ngoài | Chỉ kiểm tra phần bắt buộc để hoàn tất khởi tạo | Có thể kiểm tra dependency thiết yếu cho request | Tránh phụ thuộc trực tiếp vào dependency ngoài |
| Thành công có nghĩa | Đã qua giai đoạn khởi tạo | Có thể phục vụ traffic hiện tại | Ứng dụng vẫn có thể tiến triển |
| Có thay thế nhau không? | Không | Không | Không |

Một ứng dụng có thể ở các trạng thái sau:

| Startup | Readiness | Liveness | Diễn giải |
|---|---|---|---|
| Chưa đạt | Chưa xét | Chưa xét | Ứng dụng vẫn đang khởi tạo |
| Đạt | Chưa đạt | Đạt | Process hoạt động nhưng chưa nhận traffic |
| Đạt | Đạt | Đạt | Instance đang phục vụ bình thường |
| Đạt | Chưa đạt | Không đạt | Instance không sẵn sàng và có dấu hiệu cần restart |
| Đạt | Đạt trước đó | Không đạt | Ứng dụng đã phục vụ nhưng hiện bị kẹt; cần xử lý theo liveness |
| Đạt | Đạt | Đạt nhưng lỗi nghiệp vụ | Probe quá nông hoặc không đại diện cho chức năng thực tế |

## 7. Docker HEALTHCHECK khác gì các probe của orchestrator?

Dockerfile có chỉ thị HEALTHCHECK để khai báo một lệnh kiểm tra trạng thái container. Docker Engine lưu kết quả health với các trạng thái như starting, healthy hoặc unhealthy.

Ví dụ:

~~~dockerfile
FROM nginx:alpine

HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
~~~

Docker HEALTHCHECK có một loại health check cho container. Nó không cung cấp ba probe độc lập startup/readiness/liveness giống Kubernetes.

Một số điểm cần phân biệt:

- Trạng thái starting cho biết health check đang trong khoảng khởi động hoặc chưa có đủ kết quả thành công/thất bại theo semantics của Docker.
- healthy nghĩa là health command gần nhất thành công theo quy tắc driver.
- unhealthy nghĩa là số lần thất bại liên tiếp đã vượt ngưỡng retries.
- Docker ghi health status vào metadata container và có thể phát health_status event.
- HEALTHCHECK thất bại không tự động làm Docker Engine restart container.
- Restart policy của Docker chủ yếu phản ứng với trạng thái kết thúc của process/container, không phải chỉ vì health status là unhealthy.

Có thể xem trạng thái:

~~~bash
docker ps
docker inspect --format '{{.State.Health.Status}}' web
docker inspect --format '{{json .State.Health}}' web
~~~

Xem event:

~~~bash
docker events --filter container=web --filter event=health_status
~~~

Nếu cần hành vi restart khi health check thất bại trong Docker Engine đơn lẻ, phải có cơ chế giám sát hoặc automation riêng được thiết kế có kiểm soát. Không giả định restart: always sẽ tự restart container chỉ vì HEALTHCHECK báo unhealthy.

## 8. Docker Compose và điều kiện service healthy

Docker Compose cho phép khai báo healthcheck cho service. Ví dụ:

~~~yaml
services:
  database:
    image: postgres:16
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: example
      POSTGRES_DB: app
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d app"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  api:
    image: example/api:1.0
    depends_on:
      database:
        condition: service_healthy
~~~

Với long syntax và condition service_healthy, Compose chờ dependency được đánh dấu healthy trước khi khởi tạo service phụ thuộc theo cơ chế hỗ trợ của phiên bản Compose. Điều này cải thiện thứ tự khởi động.

Tuy nhiên:

- service_healthy không phải readiness probe cho load balancer.
- Compose không tự rút service khỏi traffic routing chỉ vì healthcheck thất bại.
- Healthcheck của database không bảo đảm API có thể phục vụ request nghiệp vụ.
- Ứng dụng vẫn cần retry và xử lý dependency mất kết nối sau khi khởi động.
- Short syntax depends_on chỉ điều phối thứ tự khởi động; không mặc định chờ service healthy.

Compose healthcheck hữu ích cho môi trường đơn host và điều phối startup cơ bản. Nếu cần phân phối traffic, rolling update và tự phục hồi theo probe riêng, cần nền tảng orchestrator có các cơ chế đó.

## 9. Ba probe trong Kubernetes: ví dụ đầy đủ

Kubernetes biểu diễn startup, readiness và liveness riêng trong cấu hình container:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api:2.4.1
          ports:
            - name: http
              containerPort: 8080

          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30

          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
            successThreshold: 2

          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Trong ví dụ:

- Startup cho ứng dụng tối đa một khoảng thời gian khởi tạo dự kiến trước khi bị xem là startup thất bại.
- Readiness kiểm tra thường xuyên để cập nhật khả năng nhận traffic.
- Liveness kiểm tra thưa hơn và chỉ restart khi ứng dụng không còn khỏe theo tiêu chí nội tại.

Khi startup probe được khai báo, kubelet chưa thực hiện readiness và liveness cho đến khi startup probe thành công. Điều này giúp ứng dụng khởi động chậm không bị liveness probe kết luận lỗi quá sớm.

Không nên sao chép các con số vào mọi workload. Cần đo thời gian khởi động, latency endpoint và thời gian phục hồi thực tế.

## 10. Các kiểu probe và giới hạn của chúng

Kubernetes hỗ trợ một số cách thực hiện probe:

### HTTP GET

Kubelet gửi HTTP request tới endpoint của container. Phản hồi status code trong dải thành công theo quy tắc Kubernetes được xem là pass; lỗi kết nối, timeout hoặc status không thành công làm probe fail.

Phù hợp khi ứng dụng có endpoint health rõ ràng. Endpoint cần nhẹ, không thực hiện truy vấn nặng hoặc tạo tải lớn.

### TCP Socket

Kubelet thử mở TCP connection tới port. Kết nối thành công chứng minh socket đang accept kết nối, nhưng không chứng minh request nghiệp vụ được xử lý đúng.

TCP probe phù hợp với service không có HTTP health endpoint, nhưng thường chỉ kiểm tra được mức thấp.

### Exec

Kubelet chạy command trong container. Exit code 0 biểu thị thành công; mã khác biểu thị thất bại.

Ví dụ:

~~~yaml
readinessProbe:
  exec:
    command:
      - sh
      - -c
      - test -f /tmp/app-ready
  periodSeconds: 5
  failureThreshold: 2
~~~

Exec probe cần command có sẵn trong image. Image tối giản có thể không có shell, curl hoặc wget. Command cũng tiêu thụ tài nguyên và có thể tạo tải nếu chạy quá thường xuyên.

### gRPC

Kubernetes hỗ trợ gRPC health probe cho ứng dụng triển khai chuẩn gRPC health checking protocol. Cần bật và cấu hình health service đúng trong ứng dụng. Không phải mọi gRPC server đều tự có endpoint health tương thích.

Probe type phải phản ánh đúng khả năng cần kiểm tra. TCP mở không tương đương HTTP sẵn sàng, và một command kiểm tra file không thể chứng minh toàn bộ request path hoạt động.

## 11. Thiết kế endpoint health trong ứng dụng

Một thiết kế thường dùng là tách endpoint theo ý nghĩa:

| Endpoint | Nội dung kiểm tra | Trả kết quả khi |
|---|---|---|
| /health/startup | Các bước khởi tạo bắt buộc đã hoàn tất | Startup state chuyển sang complete |
| /health/ready | Instance có thể xử lý loại request được định tuyến tới nó | Dependency và tài nguyên thiết yếu đạt điều kiện |
| /health/live | Main process/event loop còn tiến triển | Không có lỗi nội tại cần restart |

Các endpoint chỉ là ví dụ đặt tên; ứng dụng có thể dùng tên khác. Điều quan trọng là mỗi endpoint có semantics rõ và được tài liệu hóa.

### Startup endpoint

Có thể trả 503 khi ứng dụng còn nạp cấu hình hoặc warm-up. Sau khi hoàn tất các bước bắt buộc, endpoint trả thành công. Nếu startup thất bại vĩnh viễn do cấu hình sai, ứng dụng có thể log lỗi rõ và thoát với exit code khác 0 để runtime xử lý theo restart policy, tùy thiết kế.

### Readiness endpoint

Readiness có thể kiểm tra các dependency thiết yếu cho request hiện tại. Ví dụ API đọc/ghi database cần connection pool hoạt động. Tuy nhiên, không nên chạy một truy vấn nặng mỗi vài giây. Có thể dựa trên trạng thái health được cập nhật bất đồng bộ từ background monitor.

Một service có thể có nhiều nhóm request với dependency khác nhau. Khi đó readiness cần được thiết kế theo mô hình traffic và service boundary; không nên gộp mọi dependency tùy chọn thành điều kiện bắt buộc cho toàn bộ instance.

### Liveness endpoint

Liveness nên nhẹ và chỉ phản ánh khả năng tiến triển nội tại. Có thể kiểm tra event loop, heartbeat nội bộ hoặc trạng thái worker thiết yếu. Không nên chỉ trả 200 vì HTTP server còn mở nếu phần xử lý request đã deadlock.

Cũng không nên thực hiện thao tác tự sửa chữa phức tạp trong probe. Probe nên quan sát; recovery logic thuộc ứng dụng hoặc orchestrator.

## 12. Readiness và dependency bên ngoài

Một quyết định khó là dependency nào cần được đưa vào readiness.

Ví dụ API orders phụ thuộc:

- Database lưu đơn hàng.
- Message broker để phát event.
- Cache để tối ưu đọc.
- Dịch vụ gửi email tùy chọn.

Có thể phân loại:

| Dependency | Có thể là điều kiện readiness? | Lý do |
|---|---|---|
| Database bắt buộc để xử lý request | Thường có | Không thể phục vụ luồng nghiệp vụ chính nếu mất kết nối |
| Broker bắt buộc cho mọi thao tác tạo đơn | Tùy semantics | Nếu có outbox hoặc buffer bền vững, API có thể vẫn nhận request |
| Cache có thể fallback database | Thường không | Cache lỗi có thể làm chậm nhưng chưa chắc làm service không phục vụ được |
| Email provider tùy chọn | Thường không | Có thể xếp hàng gửi sau |
| Telemetry collector | Thường không | Mất telemetry không nên làm API ngừng nhận request |

Readiness nên phản ánh khả năng phục vụ contract của service, không phải trạng thái mọi hệ thống liên quan đều xanh. Nếu một dependency không thiết yếu làm readiness false, một sự cố nhỏ có thể rút toàn bộ instance khỏi traffic.

### Tránh vòng phụ thuộc health

Nếu API readiness gọi một service khác, còn service đó lại kiểm tra API, hai service có thể phụ thuộc health của nhau và cùng bị đánh dấu not ready. Thiết kế health dependency theo hướng một chiều hoặc dùng trạng thái cục bộ được cập nhật độc lập.

## 13. Readiness khi rolling update và scale

Trong rolling update, orchestrator tạo instance mới, chờ nó ready rồi mới tăng traffic hoặc giảm instance cũ theo chiến lược rollout. Readiness vì thế có vai trò quan trọng trong việc tránh gửi request tới container mới chưa hoàn tất startup.

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant N as Instance mới
    participant L as Load balancer
    participant P as Instance cũ
    O->>N: Tạo container
    N->>N: Startup
    O->>N: Kiểm tra readiness
    N-->>O: Not ready
    O->>N: Kiểm tra lại
    N-->>O: Ready
    O->>L: Thêm endpoint mới
    L->>N: Gửi traffic
    O->>P: Bắt đầu dừng instance cũ
    P-->>L: Ngừng nhận request mới
    O->>P: Kết thúc sau grace period
~~~

Trình tự thực tế phụ thuộc chiến lược deployment, readiness gate, load balancer và thời gian cập nhật endpoint. Không nên giả định traffic chuyển ngay tại thời điểm probe trả thành công.

Cần xem xét:

- Số replica tối thiểu luôn ready.
- Max unavailable và max surge.
- Thời gian startup p95/p99.
- Readiness threshold và propagation delay.
- Thời gian drain kết nối.
- Grace period trước khi kill process.
- Khả năng rollback khi instance mới không ready.

Nếu readiness endpoint trả thành công quá sớm, rollout có thể đưa instance lỗi vào traffic. Nếu trả false quá lâu, rollout có thể bị treo hoặc thiếu capacity.

## 14. Shutdown và readiness

Khi nhận tín hiệu kết thúc, ứng dụng nên ngừng nhận request mới trước khi process thoát. Một quy trình graceful shutdown có thể:

1. Nhận SIGTERM từ runtime/orchestrator.
2. Chuyển readiness sang false.
3. Ngừng nhận request hoặc job mới.
4. Hoàn tất request đang xử lý trong giới hạn grace period.
5. Flush log và telemetry cần thiết.
6. Đóng connection pool và resource.
7. Thoát process.

Readiness cần chuyển false đủ sớm để hệ thống routing cập nhật endpoint. Tuy nhiên, endpoint update và propagation có độ trễ; ứng dụng vẫn cần xử lý an toàn các request đến trong khoảng chuyển tiếp.

Kubernetes có terminationGracePeriodSeconds và lifecycle hooks có thể tham gia điều phối shutdown. Docker gửi tín hiệu dừng theo cấu hình, thường là SIGTERM rồi sau timeout mới SIGKILL. Ứng dụng cần xử lý signal đúng thay vì để process bị kill đột ngột.

Ví dụ khai báo thời gian grace trong Pod:

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
~~~

Thời gian này phải đủ cho request/job hợp lệ hoàn tất, nhưng không quá dài khiến rollout hoặc scale-in bị chậm.

## 15. Cấu hình thời gian và ngưỡng probe

Các tham số thường gặp trong Kubernetes:

| Tham số | Ý nghĩa |
|---|---|
| initialDelaySeconds | Thời gian chờ trước khi bắt đầu probe; startup probe thường phù hợp hơn với startup chậm |
| periodSeconds | Khoảng thời gian giữa các lần probe |
| timeoutSeconds | Thời gian tối đa cho một lần probe |
| failureThreshold | Số lần thất bại liên tiếp trước khi chuyển trạng thái |
| successThreshold | Số lần thành công liên tiếp cần có để trở lại thành công; với liveness/startup phải là 1 |
| terminationGracePeriodSeconds | Thời gian cho container kết thúc trước khi bị cưỡng bức dừng |

Một ngân sách thời gian khái quát:

~~~text
Startup budget
  ~= failureThreshold x periodSeconds
     + thời gian probe/độ trễ điều phối

Readiness detection delay
  ~= số lần thất bại cần thiết x periodSeconds
     + timeout và propagation

Liveness recovery
  ~= failureThreshold x periodSeconds
     + thời gian dừng process
     + thời gian khởi động lại
~~~

Đây là cách ước lượng để lập kế hoạch, không phải công thức timing chính xác cho mọi phiên bản. Thời gian thực tế còn phụ thuộc thời điểm probe đầu tiên, timeout, kubelet scheduling, node load và rollout controller.

### Chọn timeout theo độ trễ thực tế

Nếu health endpoint thường phản hồi trong 10 ms nhưng timeout đặt 10 giây, phát hiện lỗi sẽ chậm. Nếu timeout đặt 10 ms trong khi node có tải cao, probe có thể false negative. Đo latency thực tế ở điều kiện tải và chọn timeout có headroom phù hợp.

### Chọn failure threshold theo hậu quả

- Readiness threshold thấp giúp rút instance nhanh khi không thể phục vụ, nhưng dễ dao động.
- Liveness threshold quá thấp có thể restart nhầm khi node bận.
- Startup budget quá ngắn có thể restart ứng dụng khởi động chậm.
- Period quá ngắn làm tăng tần suất gọi health endpoint và overhead.

Không tối ưu các con số độc lập. Cần đánh giá tổng thời gian phát hiện, tác động đến traffic và thời gian phục hồi.

## 16. Tránh probe gây tải hoặc tạo lỗi giả

Health check là traffic do hệ thống điều phối tạo ra. Nếu có hàng trăm replica và mỗi replica probe mỗi giây, endpoint health có thể tạo lượng request đáng kể.

Các nguyên tắc:

- Giữ handler health nhẹ và có thời gian xử lý dự đoán được.
- Không chạy migration hoặc truy vấn dữ liệu lớn trong probe.
- Không gọi tuần tự nhiều dịch vụ bên ngoài ở mỗi lần probe.
- Dùng timeout ngắn nhưng thực tế.
- Cache kết quả dependency check nếu cần, cập nhật bằng background task.
- Giới hạn log cho các lần probe lặp lại.
- Không để probe cần credential có thể bị lộ qua command hoặc log.
- Bảo đảm endpoint không bị rate limit bởi middleware chỉ dành cho client.
- Tránh probe đi qua public load balancer rồi quay lại chính service.

Probe nên đo trạng thái của instance từ góc nhìn phù hợp, không tạo một request nghiệp vụ nặng mỗi lần kiểm tra.

## 17. Các anti-pattern thường gặp

### Dùng cùng một endpoint cho cả ba mục đích mà không phân biệt semantics

Một endpoint trả 200 khi process còn sống nhưng không phản ánh startup hoặc khả năng nhận traffic. Hãy định nghĩa rõ hợp đồng của từng check, ngay cả khi implementation dùng chung một health framework.

### Liveness kiểm tra database

Database gián đoạn khiến tất cả pod restart, tạo thêm kết nối khi database đang phục hồi. Dùng readiness để ngừng nhận request nếu database thực sự cần cho luồng nghiệp vụ; để liveness tập trung vào khả năng tiến triển nội tại.

### Readiness luôn trả thành công

Instance khởi động xong nhưng dependency thiết yếu chưa sẵn sàng vẫn nhận traffic và trả lỗi cho client. Readiness cần phản ánh khả năng phục vụ thực tế.

### Startup timeout quá ngắn

Ứng dụng cần thời gian warm-up hoặc migration bị restart liên tục trước khi có thể khởi động. Đo startup duration và đặt startup budget phù hợp.

### Liveness kiểm tra quá sâu

Health endpoint chạy truy vấn nặng, kiểm tra mọi dependency hoặc chờ lock có thể tự gây timeout. Giữ liveness đơn giản và giới hạn thời gian.

### Dùng TCP probe để chứng minh nghiệp vụ hoạt động

Socket mở không chứng minh request được xử lý. Dùng HTTP/gRPC hoặc check phù hợp khi cần xác nhận service layer.

### Nhầm Docker HEALTHCHECK với restart policy

Docker có thể đánh dấu container unhealthy nhưng không tự restart chỉ vì health status là unhealthy. Cần phân biệt health metadata với process exit và restart policy.

### Cho rằng readiness false sẽ dừng mọi kết nối ngay lập tức

Endpoint routing có độ trễ và connection hiện tại có thể tiếp tục tồn tại. Ứng dụng vẫn cần graceful shutdown và connection draining.

## 18. Ví dụ thiết kế health cho API Java

Một API Java có thể cung cấp ba endpoint:

~~~text
GET /health/startup
GET /health/ready
GET /health/live
~~~

Một mô hình trạng thái nội bộ:

~~~java
enum StartupState {
    INITIALIZING,
    COMPLETE,
    FAILED
}

enum ReadinessState {
    NOT_READY,
    READY,
    DRAINING
}
~~~

Trong giai đoạn khởi động, ứng dụng đặt StartupState là INITIALIZING. Sau khi nạp cấu hình và khởi tạo thành phần bắt buộc, nó chuyển sang COMPLETE. Nếu lỗi cấu hình không thể phục hồi, ứng dụng có thể chuyển FAILED và thoát theo chính sách.

ReadinessState được cập nhật khi connection pool, dependency thiết yếu và trạng thái drain thay đổi. Khi nhận SIGTERM, ứng dụng chuyển DRAINING để readiness trả false và ngừng nhận request mới.

Liveness có thể quan sát heartbeat của event loop hoặc worker quan trọng. Nếu heartbeat không tiến triển trong thời gian vượt ngưỡng và ứng dụng không có recovery nội bộ, liveness trả thất bại.

Ví dụ pseudocode:

~~~java
boolean isStartupComplete() {
    return startupState == StartupState.COMPLETE;
}

boolean isReady() {
    return startupState == StartupState.COMPLETE
        && readinessState == ReadinessState.READY
        && !shutdownRequested;
}

boolean isLive() {
    return mainLoopHeartbeat.isAdvancing()
        && !fatalInternalFailure;
}
~~~

Đây là pseudocode mô tả ý tưởng. Ứng dụng thực tế cần đồng bộ thread-safe, giới hạn thời gian và xử lý trạng thái chuyển tiếp phù hợp. Không dùng một biến boolean duy nhất để đại diện cả ba khái niệm.

## 19. Ví dụ Docker HEALTHCHECK cho môi trường đơn host

Nếu ứng dụng có endpoint health tổng quát và chỉ cần Docker ghi nhận một trạng thái health:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar

HEALTHCHECK --interval=15s --timeout=3s --start-period=60s --retries=3 \
  CMD ["sh", "-c", "wget -q -O - http://127.0.0.1:8080/health/ready >/dev/null || exit 1"]

USER 10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Lưu ý:

- Image phải có công cụ wget và shell nếu dùng command trên; image tối giản có thể không có.
- HEALTHCHECK chỉ tạo một health status, không có semantics riêng cho startup/readiness/liveness.
- Docker không tự ngừng route traffic qua một load balancer chỉ vì container unhealthy.
- Docker restart policy không tự restart container chỉ vì health check thất bại.
- Nếu muốn giám sát nhiều trạng thái, ứng dụng và hệ thống điều phối cần cung cấp cơ chế tương ứng.

Một cách khác là dùng binary healthcheck nhỏ được build vào image để tránh phụ thuộc shell/wget. Binary đó cần được quản lý như thành phần của chuỗi cung ứng.

## 20. Quan sát và chẩn đoán trạng thái health

### Docker

Xem trạng thái tổng quát:

~~~bash
docker ps
docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' api
~~~

Xem lịch sử health check:

~~~bash
docker inspect --format '{{json .State.Health.Log}}' api
~~~

Xem event:

~~~bash
docker events --filter container=api
~~~

Nếu container không có HEALTHCHECK, trường health có thể không tồn tại. Không diễn giải trạng thái rỗng thành healthy.

### Docker Compose

~~~bash
docker compose ps
docker compose logs --tail 200 api
docker inspect "$(docker compose ps -q api)"
~~~

Compose có thể hiển thị trạng thái health nếu service định nghĩa healthcheck. Hãy xem log ứng dụng và health log để biết command thất bại ở đâu.

### Kubernetes

~~~bash
kubectl get pods
kubectl describe pod <pod-name>
kubectl logs <pod-name> -c api
kubectl get events --sort-by=.lastTimestamp
~~~

describe pod thường hiển thị trạng thái probe và event như liveness/readiness/startup probe failed. Khi container restart, xem previous logs:

~~~bash
kubectl logs <pod-name> -c api --previous
~~~

Nếu Pod có nhiều container, chỉ rõ container cần xem. Kiểm tra restart count, last state, exit code, event timestamp và probe configuration.

## 21. Chẩn đoán theo biểu hiện

| Biểu hiện | Khả năng nguyên nhân | Hướng điều tra |
|---|---|---|
| Container running nhưng request thất bại lúc đầu | Startup chưa hoàn tất | Kiểm tra startup duration và endpoint startup |
| Pod không vào Ready | Readiness false hoặc probe timeout | Kiểm tra dependency, endpoint và event |
| Container restart liên tục | Startup/liveness thất bại hoặc process exit | Xem previous logs, exit code và probe thresholds |
| Readiness dao động | Dependency chập chờn, timeout quá thấp hoặc check quá sâu | Đo latency và điều chỉnh threshold |
| Liveness pass nhưng request treo | Probe quá nông hoặc không quan sát worker | Kiểm tra event loop, thread dump và request path |
| Mọi replica restart cùng lúc | Liveness phụ thuộc dịch vụ bên ngoài hoặc node pressure | Kiểm tra dependency và node events |
| Compose service phụ thuộc khởi động quá sớm | depends_on dùng short syntax hoặc healthcheck chưa đúng | Dùng service_healthy nếu phù hợp |
| Container unhealthy nhưng vẫn chạy | Docker HEALTHCHECK thất bại; process vẫn tồn tại | Kiểm tra health log và cơ chế recovery riêng |
| Rolling update bị treo | Instance mới không đạt readiness | Kiểm tra startup, readiness và rollout events |

### Khi container restart loop

1. Xem trạng thái restart và exit code.
2. Đọc log hiện tại và log trước lần restart.
3. Kiểm tra startup/liveness probe có timeout quá ngắn không.
4. Kiểm tra OOMKilled và resource limits.
5. Xem node pressure, CPU throttling và I/O latency.
6. Xác định lỗi do ứng dụng, dependency hay probe.
7. Điều chỉnh một yếu tố rồi quan sát lại.

Không tăng failure threshold vô hạn để che lỗi ứng dụng. Cần tìm nguyên nhân startup chậm hoặc liveness false negative.

## 22. Checklist thiết kế probe cho production

- [ ] Định nghĩa riêng semantics của startup, readiness và liveness.
- [ ] Đo startup duration ở tải và cấu hình production tương đương.
- [ ] Dùng startup probe nếu ứng dụng có giai đoạn khởi động chậm.
- [ ] Readiness phản ánh khả năng phục vụ request hiện tại.
- [ ] Liveness phản ánh khả năng tiến triển nội tại của process.
- [ ] Không làm liveness phụ thuộc trực tiếp vào database hoặc API bên ngoài nếu không có lý do mạnh.
- [ ] Chọn HTTP, TCP, exec hoặc gRPC theo điều cần xác minh.
- [ ] Đảm bảo probe command có sẵn trong image.
- [ ] Chọn timeout, period và failure threshold dựa trên số đo.
- [ ] Giữ health endpoint nhẹ và có giới hạn thời gian.
- [ ] Xử lý readiness false trong quá trình shutdown/draining.
- [ ] Đảm bảo load balancer/service routing nhận cập nhật endpoint.
- [ ] Kiểm thử dependency outage mà không gây restart storm.
- [ ] Kiểm thử startup chậm, deadlock và endpoint timeout.
- [ ] Quan sát probe failure, restart count và thời gian phục hồi.
- [ ] Phân biệt Docker HEALTHCHECK với probe của orchestrator.
- [ ] Xác nhận restart policy không bị hiểu nhầm là restart theo health status.
- [ ] Ghi runbook xử lý unhealthy, not ready và restart loop.

## Những nhầm lẫn thường gặp

### Container running nghĩa là ứng dụng đã sẵn sàng

Process có thể còn chạy trong khi ứng dụng đang khởi tạo hoặc chưa thể phục vụ request. Cần kiểm tra startup và readiness.

### Startup và readiness là một

Startup xác nhận hoàn tất khởi tạo. Readiness xác định có thể nhận traffic tại thời điểm hiện tại. Một ứng dụng đã startup vẫn có thể not ready.

### Readiness thất bại thì container sẽ restart

Readiness chủ yếu điều khiển traffic routing. Process vẫn chạy để có thể phục hồi. Liveness hoặc startup failure mới có thể kích hoạt restart theo cơ chế orchestrator.

### Liveness kiểm tra database giúp phát hiện lỗi nhanh hơn

Nó có thể làm tất cả replica restart khi database tạm thời gặp sự cố. Liveness nên tập trung vào trạng thái nội tại; readiness mới phản ánh dependency cần cho request.

### TCP port mở chứng minh ứng dụng khỏe

Port có thể mở trong khi worker deadlock hoặc request handler lỗi. Probe cần phản ánh đúng mức chức năng cần kiểm tra.

### Docker HEALTHCHECK tương đương ba probe Kubernetes

Docker HEALTHCHECK cung cấp một health status chung. Kubernetes có startup, readiness và liveness riêng với hành vi điều phối khác nhau.

### Docker restart policy sẽ restart container unhealthy

Restart policy thông thường dựa trên việc process/container kết thúc. HEALTHCHECK thất bại tự nó không làm process thoát.

### Readiness false đóng ngay mọi kết nối đang tồn tại

Việc cập nhật endpoint có độ trễ; connection hiện hữu có thể tiếp tục. Ứng dụng cần graceful shutdown và connection draining.

### Health endpoint nên kiểm tra tất cả dependency

Kiểm tra quá sâu làm probe chậm và gây false failure. Chỉ kiểm tra dependency thực sự cần thiết cho mục đích của probe.

## Tự kiểm tra

1. Startup, readiness và liveness trả lời ba câu hỏi vận hành nào?
2. Vì sao container running chưa chắc ứng dụng đã nhận request được?
3. Startup probe trong Kubernetes bảo vệ ứng dụng khởi động chậm như thế nào?
4. Readiness thất bại ảnh hưởng tới traffic ra sao?
5. Liveness thất bại liên tục có thể dẫn tới hành động nào?
6. Vì sao không nên đưa mọi dependency bên ngoài vào liveness check?
7. Docker HEALTHCHECK cung cấp những trạng thái nào và có giới hạn gì?
8. Vì sao Docker restart policy không tự restart container chỉ vì HEALTHCHECK unhealthy?
9. depends_on condition service_healthy trong Compose giải quyết vấn đề gì?
10. HTTP, TCP, exec và gRPC probe khác nhau ở mức kiểm tra nào?
11. Những tham số nào ảnh hưởng startup budget và thời gian phát hiện lỗi?
12. Vì sao readiness false không bảo đảm mọi kết nối đang tồn tại đóng ngay?
13. Hãy thiết kế ba endpoint health cho API phụ thuộc database và message broker, nêu rõ dependency nào thuộc readiness và liveness.
14. Khi Pod restart liên tục, cần đọc những log, event và trạng thái nào?
15. Hãy giải thích cách startup/readiness/liveness phối hợp trong một rolling update.

Khi tách rõ startup, readiness và liveness, người vận hành có thể điều phối đúng thời điểm đưa container vào phục vụ, rút instance khỏi traffic khi cần và chỉ restart khi ứng dụng thực sự không thể tiếp tục hoạt động.

