# Kiểm tra sống (liveness), sẵn sàng (readiness) và khởi động (startup)

Một tiến trình ứng dụng đang chạy chưa chắc đã có thể phục vụ người dùng. Ứng dụng có thể đã mở cổng nhưng vẫn đang nạp dữ liệu, kết nối database chưa hoàn tất, hoặc một luồng xử lý đã bị treo. Ngược lại, một dịch vụ có thể tạm thời không nhận thêm lưu lượng nhưng vẫn khỏe và không cần khởi động lại. Nếu nền tảng triển khai chỉ kiểm tra tiến trình còn tồn tại hay không, nó sẽ khó phân biệt những trạng thái này.

Trong môi trường container, ba loại health probe thường được dùng để mô tả ba câu hỏi khác nhau:

- **Startup probe:** ứng dụng đã hoàn tất giai đoạn khởi động chưa?
- **Liveness probe:** tiến trình còn hoạt động theo cách có thể tự phục hồi không?
- **Readiness probe:** instance hiện có đủ điều kiện nhận yêu cầu mới không?

Ba probe có mục tiêu riêng. Dùng đúng loại giúp nền tảng biết khi nào cần chờ, khi nào cần ngừng gửi lưu lượng và khi nào cần khởi động lại container. Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, đây là phần quan trọng của kiểm tra sức khỏe, điều phối lưu lượng và xác minh sau phát hành.

## 1. Phân biệt ba trạng thái sức khỏe

### Startup: ứng dụng đã khởi động xong chưa?

Startup probe kiểm tra quá trình khởi động đã hoàn tất hay chưa. Nó hữu ích với ứng dụng có thời gian khởi động dài hoặc không ổn định, chẳng hạn:

- JVM cần thời gian nạp class, khởi tạo framework và warm up.
- Ứng dụng cần đọc dữ liệu lớn hoặc nạp model vào bộ nhớ.
- Tiến trình phải thực hiện bước khởi tạo nội bộ trước khi có thể phục vụ.
- Một workload cần hoàn tất quá trình khôi phục trạng thái trước khi sẵn sàng.

Trong Kubernetes, khi Pod có startup probe, kubelet chưa chạy liveness và readiness probe cho container đó cho đến khi startup probe thành công. Điều này ngăn liveness probe kết luận ứng dụng khởi động chậm là bị treo và khởi động lại nó quá sớm.

Startup probe không có nghĩa là mọi bước chuẩn bị nghiệp vụ đều đã hoàn tất. Endpoint startup nên phản ánh các bước bắt buộc để tiến trình vào trạng thái hoạt động ổn định. Nếu ứng dụng vẫn cần thời gian để nhận lưu lượng an toàn sau đó, readiness probe tiếp tục kiểm tra điều kiện này.

### Liveness: tiến trình còn có thể tiếp tục hoạt động không?

Liveness probe kiểm tra ứng dụng có đang ở trạng thái cần khởi động lại hay không. Ví dụ:

- Event loop bị chặn hoặc worker thread chính bị deadlock.
- Vòng lặp xử lý nội bộ ngừng tiến triển.
- Tiến trình mất trạng thái nội bộ cần thiết và không thể tự phục hồi.
- HTTP server vẫn mở cổng nhưng thành phần điều phối yêu cầu đã bị treo.

Khi liveness probe thất bại đủ số lần liên tiếp theo cấu hình, kubelet khởi động lại container. Liveness vì thế là cơ chế phục hồi bằng restart.

Liveness không nên phụ thuộc trực tiếp vào mọi dịch vụ bên ngoài. Nếu database tạm thời mất kết nối, ứng dụng có thể vẫn hoạt động và tự kết nối lại. Nếu liveness coi database không truy cập được là ứng dụng chết, tất cả replica có thể bị restart cùng lúc, làm tăng tải khi database đang gặp sự cố và tạo vòng lặp lỗi.

### Readiness: instance có thể nhận yêu cầu mới không?

Readiness probe xác định container có nên nhận lưu lượng hay chưa. Khi readiness thất bại, Kubernetes đánh dấu Pod là not ready và loại Pod khỏi các endpoint phục vụ thông thường của Service. Container vẫn chạy; Kubernetes không khởi động lại nó chỉ vì readiness probe thất bại.

Readiness hữu ích trong các tình huống:

- Ứng dụng đã khởi động nhưng còn warm up cache.
- Một dependency bắt buộc cho chức năng chính chưa sẵn sàng.
- Instance đang quá tải và tạm thời không nên nhận thêm yêu cầu.
- Ứng dụng đang drain kết nối để chuẩn bị dừng.
- Một bước đồng bộ trạng thái hoặc nạp cấu hình chưa hoàn tất.

Readiness nên phản ánh khả năng phục vụ của instance. Nếu một chức năng phụ không thiết yếu bị lỗi nhưng các chức năng chính vẫn hoạt động, không nhất thiết phải đánh dấu toàn bộ Pod là not ready. Phạm vi readiness cần khớp với hợp đồng phục vụ của ứng dụng.

## 2. So sánh hành vi của ba probe

| Probe | Câu hỏi | Khi thất bại | Có khởi động lại container? | Tác động chính |
| --- | --- | --- | --- | --- |
| Startup | Khởi động đã hoàn tất chưa? | Startup chưa thành công trong cửa sổ cho phép | Có, sau khi vượt ngưỡng thất bại | Bảo vệ giai đoạn khởi động dài |
| Liveness | Tiến trình còn hoạt động có thể phục hồi không? | Lỗi liên tiếp vượt ngưỡng | Có | Kích hoạt restart |
| Readiness | Instance có thể nhận yêu cầu mới không? | Lỗi liên tiếp vượt ngưỡng | Không | Ngừng đưa lưu lượng mới đến Pod |

Có thể hình dung vòng đời như sau:

~~~mermaid
flowchart TD
    A["Container bắt đầu chạy"] --> B{"Có startup probe?"}
    B -- "Có" --> C["Kiểm tra startup"]
    C --> D{"Startup thành công?"}
    D -- "Chưa" --> E{"Vượt ngưỡng thất bại?"}
    E -- "Chưa" --> C
    E -- "Rồi" --> R["Restart container"]
    D -- "Rồi" --> F["Bắt đầu kiểm tra readiness và liveness"]
    B -- "Không" --> F
    F --> G{"Readiness đạt?"}
    G -- "Không" --> H["Pod không nhận lưu lượng mới"]
    G -- "Có" --> I["Pod có thể nhận lưu lượng"]
    H --> F
    I --> J{"Liveness đạt?"}
    J -- "Thất bại đủ ngưỡng" --> R
    J -- "Đạt" --> I
~~~

Một Pod có thể đang chạy nhưng chưa ready. Đây là trạng thái bình thường trong lúc khởi động hoặc khi ứng dụng tạm thời không thể nhận thêm lưu lượng. Cũng có thể một Pod ready trong khi một số chức năng phụ không hoạt động; điều đó phụ thuộc cách ứng dụng định nghĩa khả năng phục vụ.

## 3. Các phương thức kiểm tra

Kubernetes hỗ trợ nhiều phương thức probe. Chọn phương thức phù hợp với giao thức và khả năng của ứng dụng.

### HTTP GET

Kubelet gửi HTTP GET đến địa chỉ và cổng được cấu hình. Endpoint trả mã trạng thái thành công trong khoảng 200 đến 399 được xem là probe thành công; mã ngoài khoảng đó được xem là thất bại.

~~~yaml
httpGet:
  path: /health/ready
  port: 8080
  scheme: HTTP
~~~

HTTP probe phù hợp với web service vì có thể kiểm tra một endpoint riêng và cho phép ứng dụng trả kết quả dựa trên trạng thái nội bộ. Endpoint không nên thực hiện công việc nặng hoặc trả về thông tin cấu hình, secret hay dữ liệu nội bộ nhạy cảm.

### TCP socket

Kubelet thử mở kết nối TCP đến cổng được chỉ định. Kết nối thành công được xem là probe thành công.

~~~yaml
tcpSocket:
  port: 8080
~~~

TCP probe đơn giản và hữu ích khi ứng dụng không có HTTP health endpoint. Tuy nhiên, nó chỉ chứng minh cổng có thể nhận kết nối. Nó không xác nhận ứng dụng xử lý yêu cầu đúng, đã nạp dữ liệu xong hoặc có thể truy cập dependency.

### Exec command

Kubelet chạy một lệnh bên trong container. Mã thoát bằng 0 là thành công; mã khác 0 là thất bại.

~~~yaml
exec:
  command:
    - /bin/sh
    - -c
    - test -f /tmp/app-ready
~~~

Exec probe linh hoạt khi cần kiểm tra trạng thái qua công cụ hoặc file cục bộ. Nhưng lệnh được chạy định kỳ có thể tạo tải, phụ thuộc shell hoặc binary trong image và khó kiểm soát nếu script phức tạp. Chỉ nên dùng lệnh nhẹ, có thời gian chạy giới hạn và kết quả rõ ràng.

### gRPC health check

Với dịch vụ dùng gRPC, Kubernetes có thể gọi health checking protocol qua cổng được chỉ định. Ứng dụng cần triển khai giao thức health check tương ứng.

~~~yaml
grpc:
  port: 50051
  service: orders.v1.Orders
~~~

gRPC probe phù hợp với ứng dụng gRPC-native và tránh phải dựng một HTTP endpoint riêng chỉ để phục vụ health check. Cần bảo đảm tên service và trạng thái được ứng dụng cập nhật đúng.

## 4. Thiết kế endpoint sức khỏe

Một ứng dụng nên tách rõ endpoint theo mục đích hoặc ít nhất tách logic đánh giá của từng probe. Ví dụ:

| Endpoint | Mục đích | Điều kiện điển hình |
| --- | --- | --- |
| /health/startup | Xác nhận khởi tạo bắt buộc đã hoàn tất | Config đã nạp, listener đã khởi tạo, bước phục hồi nội bộ đã xong |
| /health/live | Xác nhận tiến trình có thể tiếp tục hoạt động | Event loop/worker chính còn tiến triển, không ở trạng thái deadlock |
| /health/ready | Xác nhận instance nhận yêu cầu mới an toàn | Startup hoàn tất, cấu hình hợp lệ, tài nguyên bắt buộc sẵn sàng |

Đường dẫn chỉ là quy ước. Có thể dùng tên khác, miễn là semantics nhất quán và được tài liệu hóa.

### Startup endpoint

Startup endpoint nên trả thành công sau khi những bước cần thiết để ứng dụng bắt đầu vận hành đã hoàn tất. Ví dụ, nếu ứng dụng phải nạp schema cache hoặc hoàn tất khôi phục trạng thái trước khi hoạt động, các bước đó có thể nằm trong điều kiện startup.

Không nên để startup endpoint chờ những dịch vụ không cần thiết cho mọi chức năng. Một dependency tùy chọn bị chậm không nên khiến container bị restart liên tục nếu tiến trình vẫn có thể hoạt động an toàn.

### Liveness endpoint

Liveness nên kiểm tra trạng thái nội bộ của tiến trình. Có thể dùng heartbeat từ worker chính, bộ đếm tiến triển của event loop hoặc trạng thái deadlock được phát hiện bởi ứng dụng.

Tránh thực hiện truy vấn database, gọi API bên ngoài hoặc kiểm tra hàng loạt dependency trong liveness endpoint. Một dependency outage có thể kéo theo restart đồng loạt, khiến tình trạng quá tải nghiêm trọng hơn.

Liveness cũng không nên luôn trả thành công chỉ vì HTTP server còn nhận request. Nếu luồng xử lý chính đã deadlock nhưng health handler vẫn chạy trên thread khác, probe có thể không phát hiện được sự cố. Cần chọn tín hiệu nội bộ có liên hệ với khả năng phục hồi thực tế.

### Readiness endpoint

Readiness nên kiểm tra những điều kiện cần để xử lý yêu cầu mới. Với orders API, điều kiện có thể gồm:

- Cấu hình production đã nạp và được xác thực.
- Pool kết nối database có thể sử dụng.
- Queue hoặc dịch vụ bắt buộc cho luồng chính có thể truy cập.
- Ứng dụng chưa ở chế độ draining hoặc bảo trì.
- Giới hạn năng lực chưa bị vượt đến mức không thể nhận thêm lưu lượng.

Không nên kiểm tra quá nhiều dependency tùy chọn. Nếu readiness phụ thuộc vào một dịch vụ phụ không thiết yếu, lỗi của dịch vụ đó có thể khiến mọi replica bị đánh dấu not ready dù ứng dụng vẫn có thể phục vụ phần lớn yêu cầu.

## 5. Cấu hình probe trong Kubernetes

Ví dụ sau mô tả một ứng dụng HTTP có startup, liveness và readiness probe:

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
      terminationGracePeriodSeconds: 40
      containers:
        - name: orders-api
          image: registry.example.com/orders-api@sha256:4d3f...full-digest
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
            failureThreshold: 3
            successThreshold: 1
~~~

Các giá trị chỉ là ví dụ ban đầu, cần điều chỉnh theo thời gian khởi động và hành vi thực tế của ứng dụng.

Trong ví dụ:

- Startup probe chạy mỗi 5 giây và cho phép tối đa 30 lần thất bại liên tiếp trước khi container bị restart. Cửa sổ này xấp xỉ 150 giây, chưa tính một số chi tiết về thời điểm bắt đầu và thời gian xử lý probe.
- Khi startup thành công, liveness và readiness mới bắt đầu hoạt động.
- Liveness thất bại 3 lần liên tiếp sẽ kích hoạt restart.
- Readiness thất bại 3 lần liên tiếp sẽ đánh dấu Pod không sẵn sàng nhận lưu lượng.
- Readiness cần một lần thành công liên tiếp để trở lại trạng thái ready theo cấu hình này.

Khi có startup probe, không cần đặt initialDelaySeconds của liveness quá dài để cố bảo vệ ứng dụng khởi động chậm. Startup probe cung cấp cửa sổ khởi động riêng. Tuy nhiên, nếu không dùng startup probe, cần tính initialDelaySeconds và các ngưỡng sao cho không restart ứng dụng trước khi nó có cơ hội khởi động xong.

## 6. Hiểu các tham số thời gian và ngưỡng

Các tham số quan trọng:

| Tham số | Ý nghĩa | Tác động khi chọn giá trị |
| --- | --- | --- |
| initialDelaySeconds | Thời gian chờ trước lần probe đầu tiên | Quá ngắn có thể kiểm tra khi ứng dụng chưa bắt đầu; quá dài làm chậm phát hiện lỗi |
| periodSeconds | Khoảng thời gian giữa các lần probe | Quá ngắn tạo thêm tải; quá dài làm phát hiện chậm |
| timeoutSeconds | Thời gian tối đa chờ một lần probe | Quá ngắn có thể gây false negative khi hệ thống bận |
| failureThreshold | Số lần thất bại liên tiếp trước khi áp dụng hành động thất bại | Cao hơn giảm restart hoặc loại lưu lượng do lỗi thoáng qua nhưng phát hiện chậm hơn |
| successThreshold | Số lần thành công liên tiếp để trở lại trạng thái thành công | Hữu ích cho readiness để tránh dao động trạng thái |
| terminationGracePeriodSeconds | Thời gian cho container kết thúc có kiểm soát | Cần đủ thời gian drain và hoàn tất công việc đang xử lý |

Với một probe chạy định kỳ, cửa sổ phát hiện lỗi thường có quan hệ gần đúng với periodSeconds nhân failureThreshold, cộng thêm thời gian chờ của lần kiểm tra và các yếu tố lập lịch. Đây là ước lượng để thiết kế, không phải thời gian chính xác tuyệt đối.

Ví dụ, period 10 giây và failureThreshold 3 có thể cần khoảng vài chục giây để xác định thất bại. Nếu ứng dụng cần phát hiện nhanh hơn, giảm chu kỳ hoặc ngưỡng nhưng phải cân nhắc lỗi tạm thời và tải probe.

Lưu ý:

- successThreshold chỉ có thể lớn hơn 1 với readiness probe; startup và liveness yêu cầu giá trị 1.
- timeoutSeconds phải lớn hơn thời gian xử lý bình thường trong điều kiện tải dự kiến, nhưng không nên quá lớn đến mức kéo dài phát hiện lỗi.
- failureThreshold của startup probe quyết định cửa sổ cho phép khởi động. Cần dựa trên số liệu khởi động thực tế, kể cả lúc node chịu tải.
- Probe nên nhẹ và có thời gian thực thi dự đoán được.

## 7. Probe và quá trình rollout

Readiness ảnh hưởng trực tiếp đến cách Deployment thay thế phiên bản. Trong rolling update, Pod mới cần trở thành ready trước khi được tính là sẵn sàng phục vụ theo trạng thái mong muốn. Nếu readiness sai hoặc quá nghiêm ngặt, rollout có thể bị chặn dù ứng dụng thực tế có thể phục vụ.

Một chuỗi triển khai điển hình:

1. Deployment tạo Pod mới.
2. Container bắt đầu chạy và thực hiện startup probe.
3. Startup thành công; readiness và liveness bắt đầu kiểm tra.
4. Khi readiness thành công, Pod được đưa vào các endpoint phục vụ.
5. Bộ điều khiển tiếp tục thay Pod cũ theo chiến lược rollout.
6. Nếu Pod mới không ready, rollout có thể chờ hoặc dừng tiến triển tùy cấu hình và tiến trình triển khai.

Liveness không phải cơ chế điều phối lưu lượng. Nếu ứng dụng không thể phục vụ yêu cầu nhưng vẫn có thể tự phục hồi, readiness nên đánh dấu not ready. Chỉ dùng liveness để restart khi tiến trình thực sự cần được khởi động lại.

Các probe không thay thế strategy rollout như rolling, canary hoặc blue-green. Chúng cung cấp tín hiệu sức khỏe để nền tảng quyết định trạng thái của từng instance; chiến lược rollout quyết định cách và tốc độ thay đổi lưu lượng hoặc phiên bản.

## 8. Readiness và dependency: tránh loại bỏ toàn bộ replica

Một lỗi thiết kế thường gặp là readiness kiểm tra tất cả dependency của ứng dụng. Giả sử orders API có database chính, payment gateway và dịch vụ gửi email. Khi email provider tạm thời lỗi, API vẫn có thể tạo đơn hàng và xử lý thanh toán, nhưng nếu readiness yêu cầu email provider phải hoạt động, mọi Pod có thể bị đánh dấu not ready.

Điều đó có thể làm Service không còn endpoint, gây gián đoạn rộng hơn lỗi ban đầu. Cần phân loại dependency:

- **Bắt buộc cho mọi yêu cầu chính:** có thể là điều kiện readiness nếu thiếu nó thì instance không thể phục vụ hợp đồng chính.
- **Chỉ bắt buộc cho một số chức năng:** cân nhắc xử lý lỗi ở tầng chức năng, không nhất thiết loại toàn bộ instance.
- **Tùy chọn hoặc có thể suy giảm:** không nên làm readiness thất bại nếu ứng dụng vẫn có thể phục vụ phần cốt lõi.

Readiness cũng không nên thực hiện truy vấn sâu, tốn tài nguyên mỗi vài giây. Có thể dùng trạng thái kết nối hoặc health signal được cập nhật bất đồng bộ. Khi dependency phục hồi, ứng dụng cập nhật trạng thái readiness mà không tạo một đợt tải kiểm tra đồng thời quá lớn.

## 9. Graceful shutdown và trạng thái draining

Probe không chỉ quan trọng khi khởi động. Trong lúc dừng hoặc thay thế Pod, ứng dụng cần ngừng nhận yêu cầu mới trước khi kết thúc tiến trình.

Một quá trình graceful shutdown thường gồm:

1. Nhận tín hiệu dừng hoặc bắt đầu lifecycle hook.
2. Chuyển readiness sang false để Pod ngừng nhận lưu lượng mới.
3. Cho endpoint và load balancer thời gian cập nhật trạng thái.
4. Ngừng nhận kết nối hoặc yêu cầu mới.
5. Hoàn tất request đang xử lý và đóng kết nối theo thời hạn.
6. Dừng worker, flush dữ liệu cần thiết và thoát trước khi hết termination grace period.

~~~mermaid
sequenceDiagram
    participant K as Kubernetes
    participant P as Pod
    participant S as Service/Endpoint
    participant C as Client
    K->>P: Gửi tín hiệu dừng
    P->>P: Đặt trạng thái draining
    P->>S: Readiness chuyển sang false
    S-->>C: Ngừng chọn Pod cho yêu cầu mới
    P->>P: Hoàn tất yêu cầu đang xử lý
    P->>P: Đóng kết nối và dừng worker
    P-->>K: Tiến trình kết thúc
~~~

Thứ tự chính xác còn phụ thuộc vào preStop hook, tín hiệu SIGTERM, thời gian cập nhật endpoint và cấu hình của ingress hoặc load balancer. Ứng dụng cần xử lý tín hiệu dừng một cách idempotent và không giả định lưu lượng sẽ ngừng ngay tức thì sau khi readiness chuyển false.

## 10. Giám sát và chẩn đoán probe

Khi probe thất bại, cần phân biệt lỗi ứng dụng với lỗi của chính health check. Các tín hiệu hữu ích gồm:

- Trạng thái Pod và container, số lần restart.
- Event của Kubernetes như probe failed, BackOff hoặc Unhealthy.
- Log ứng dụng quanh thời điểm probe thất bại.
- Thời gian phản hồi của health endpoint.
- CPU, memory, throttling và số lượng thread/worker.
- Tỷ lệ Pod ready, số endpoint trong Service và tiến độ rollout.
- Trạng thái dependency, connection pool và queue backlog.

Một số lệnh quan sát:

~~~bash
kubectl get pods -l app=orders-api
kubectl describe pod <pod-name>
kubectl logs <pod-name> -c orders-api --previous
kubectl get endpointslice -l kubernetes.io/service-name=orders-api
~~~

Lệnh logs với --previous hữu ích khi container đã restart và cần xem log của lần chạy trước. Event và log cần được đối chiếu theo thời gian; chỉ nhìn trạng thái hiện tại có thể bỏ qua nguyên nhân đã xảy ra trước đó.

Không nên dùng health endpoint làm nguồn duy nhất cho monitoring người dùng. Probe thường chạy từ node đến container và chỉ đánh giá một lát cắt của trạng thái. Cần thêm synthetic transaction từ bên ngoài, metric SLI/SLO, tracing và kiểm tra luồng nghiệp vụ để biết dịch vụ có thực sự phục vụ người dùng.

## 11. Những cấu hình sai thường gặp

**Dùng cùng một endpoint cho cả ba probe mà không phân biệt semantics:** endpoint có thể khiến một lỗi dependency tạm thời kích hoạt restart. Nên tách mục tiêu và điều kiện của từng probe.

**Liveness kiểm tra database hoặc API bên ngoài:** dependency outage có thể khiến tất cả replica restart đồng thời. Liveness nên tập trung vào khả năng tiến trình tự phục hồi.

**Readiness luôn trả thành công:** Pod có thể nhận lưu lượng khi còn warm up hoặc chưa có dependency thiết yếu. Readiness cần phản ánh khả năng phục vụ thực tế.

**Startup probe có cửa sổ quá ngắn:** ứng dụng khởi động chậm trong điều kiện tải cao sẽ bị restart lặp lại. Cần đo thời gian khởi động và đặt failureThreshold phù hợp.

**Timeout quá thấp:** một endpoint khỏe nhưng bị CPU throttling hoặc node bận có thể bị đánh dấu thất bại. Chọn timeout dựa trên độ trễ thực tế và ngân sách phát hiện lỗi.

**Probe quá nặng:** truy vấn nhiều bảng hoặc gọi nhiều dependency ở mỗi lần kiểm tra có thể tự tạo tải. Dùng health signal nhẹ và cập nhật trạng thái bất đồng bộ.

**Không thiết kế draining:** Pod bị xóa khi request vẫn đang xử lý, dẫn đến lỗi kết nối hoặc giao dịch dở dang. Kết hợp readiness false, graceful shutdown và thời gian kết thúc phù hợp.

**Cho rằng Pod Running đồng nghĩa Ready:** Running chỉ cho biết container đã được tạo và đang chạy; readiness là trạng thái riêng quyết định Pod có nên nhận lưu lượng hay không.

## 12. Checklist thiết kế và kiểm tra probe

- [ ] Startup probe phản ánh các bước khởi tạo bắt buộc và có cửa sổ đủ dài.
- [ ] Liveness probe phát hiện trạng thái tiến trình không thể tự phục hồi.
- [ ] Liveness không phụ thuộc trực tiếp vào mọi dịch vụ bên ngoài.
- [ ] Readiness phản ánh khả năng nhận yêu cầu mới theo hợp đồng phục vụ.
- [ ] Dependency tùy chọn không làm toàn bộ replica bị loại khỏi Service.
- [ ] HTTP, TCP, exec hoặc gRPC được chọn phù hợp với ứng dụng.
- [ ] Endpoint nhẹ, không thực hiện công việc nặng hoặc lộ thông tin nhạy cảm.
- [ ] period, timeout, failureThreshold và successThreshold dựa trên số liệu thực tế.
- [ ] Đã kiểm tra hành vi khi startup chậm, dependency outage và tiến trình bị treo.
- [ ] Rollout dừng hoặc chờ đúng cách khi Pod mới chưa ready.
- [ ] Graceful shutdown chuyển readiness sang false và drain yêu cầu đang xử lý.
- [ ] Có metric, event, log và cảnh báo để điều tra probe failure.
- [ ] Có kiểm tra bên ngoài và synthetic transaction cho các luồng nghiệp vụ quan trọng.

## Kết luận

Startup, liveness và readiness mô tả ba trạng thái khác nhau: khởi động hoàn tất, tiến trình còn có thể hoạt động và instance có thể nhận lưu lượng. Startup bảo vệ giai đoạn khởi tạo; liveness kích hoạt restart khi tiến trình không thể tự phục hồi; readiness điều khiển việc đưa Pod vào hoặc ra khỏi các endpoint phục vụ. Khi endpoint được thiết kế đúng, ngưỡng probe dựa trên số liệu thực tế và graceful shutdown được phối hợp với draining, nền tảng có thể rollout và phục hồi ứng dụng an toàn hơn.
