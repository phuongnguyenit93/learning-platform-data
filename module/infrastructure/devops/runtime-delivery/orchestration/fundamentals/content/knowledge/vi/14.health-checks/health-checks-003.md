# Thiết kế endpoint kiểm tra phản ánh đúng trạng thái cần đo

Trong module DEVOPS_ORCHESTRATION_FUNDAMENTALS, workload cần được kiểm tra sức khỏe để Kubernetes biết khi nào ứng dụng khởi tạo xong, khi nào có thể nhận lưu lượng và khi nào tiến trình không còn hoạt động đúng. Ba trạng thái này có ý nghĩa khác nhau. Nếu dùng một endpoint duy nhất trả về lỗi cho mọi tình huống, hệ thống có thể restart Pod khi chỉ một dependency tạm thời gặp sự cố, hoặc tiếp tục gửi traffic tới Pod chưa sẵn sàng.

Kubernetes cung cấp ba loại probe chính: startup, readiness và liveness. Mỗi loại trả lời một câu hỏi riêng và tạo ra hành động khác nhau. Thiết kế endpoint tốt bắt đầu từ việc xác định trạng thái cần đo, sau đó mới chọn giao thức, mã phản hồi, chu kỳ kiểm tra và ngưỡng thất bại.

## 1. Ba câu hỏi sức khỏe không giống nhau

- **Startup:** ứng dụng đã hoàn tất khởi tạo và có thể bắt đầu được kiểm tra theo các điều kiện hoạt động thông thường chưa?
- **Readiness:** tại thời điểm này, Pod có thể nhận và xử lý loại traffic mà Service công bố hay không?
- **Liveness:** tiến trình còn hoạt động và có khả năng tiếp tục tiến triển, hay đã rơi vào trạng thái cần được khởi động lại?

| Probe | Trạng thái cần đo | Khi thất bại | Có restart container? |
|---|---|---|---|
| Startup | Quá trình khởi tạo đã hoàn tất | Kubelet tiếp tục thử đến khi đạt ngưỡng thất bại | Có, khi vượt failure threshold |
| Readiness | Container/Pod có thể nhận traffic | Pod được đánh dấu không Ready; endpoint phục vụ thông thường bị loại hoặc đánh dấu không sẵn sàng | Không |
| Liveness | Tiến trình có còn hoạt động theo tiêu chí nội tại | Kubelet kết thúc container sau ngưỡng thất bại | Có, tùy restartPolicy; workload Deployment thông thường dùng Always |

Readiness thất bại không có nghĩa ứng dụng đã chết. Một API có thể vẫn chạy nhưng chưa kết nối được database cần thiết để phục vụ request. Trong trường hợp đó, ngừng gửi request mới tới Pod thường phù hợp hơn restart liên tục.

Liveness thất bại có tác động mạnh hơn vì nó yêu cầu kubelet kết thúc container. Nếu nguyên nhân chỉ là database bên ngoài đang bảo trì, restart mọi Pod không khắc phục được database và có thể tạo thêm tải kết nối khi hệ thống phục hồi.

## 2. Thiết kế ba endpoint với hợp đồng rõ ràng

Một ứng dụng HTTP có thể cung cấp ba đường dẫn nội bộ:

| Endpoint | Thành công | Thất bại | Nội dung kiểm tra |
|---|---|---|---|
| /health/startup | 200 | 503 | Cấu hình đã nạp, migration/initialization bắt buộc hoàn tất, tài nguyên nội bộ đã sẵn sàng |
| /health/ready | 200 | 503 | Ứng dụng có thể phục vụ request mới; không ở chế độ drain; dependency bắt buộc đủ khả năng phục vụ |
| /health/live | 200 | 503 | Process còn tiến triển, event loop hoặc cơ chế xử lý chính không bị treo không thể phục hồi |

Đây là hợp đồng minh họa. Mã phản hồi có thể khác theo ứng dụng, nhưng cần nhất quán và dễ hiểu. Với HTTP probe của Kubernetes, mã trạng thái từ 200 đến 399 được xem là thành công. Vì vậy, endpoint kiểm tra nên trả trực tiếp 200 khi đạt và 503 khi không đạt, tránh redirect 302 khiến một trạng thái chưa rõ ràng bị xem là thành công.

Endpoint nên:

- Trả lời nhanh và có giới hạn thời gian rõ ràng.
- Không thực hiện truy vấn nặng hoặc tạo tải lớn mỗi lần kubelet kiểm tra.
- Không yêu cầu cookie người dùng hoặc đăng nhập tương tác.
- Không trả password, token, connection string, stack trace hoặc thông tin hạ tầng nhạy cảm.
- Phản ánh trạng thái hiện tại, không chỉ trả 200 vì process có thể nhận kết nối HTTP.
- Có metric/log để giải thích vì sao không Ready mà không công khai chi tiết nhạy cảm qua endpoint.

Nếu endpoint cần một cổng riêng, chỉ mở cổng đó trong phạm vi mạng node/cluster phù hợp. Không công bố endpoint chẩn đoán nội bộ ra Internet nếu không cần thiết.

## 3. Startup probe: phân biệt khởi tạo chậm với tiến trình bị treo

Một ứng dụng có thể cần thời gian để đọc cấu hình, nạp model, khôi phục dữ liệu, chạy migration hoặc tạo connection pool. Trong khoảng này, readiness và liveness có thể chưa đạt dù tiến trình vẫn khởi tạo bình thường.

Startup probe cho phép ứng dụng có thời gian khởi động riêng. Khi Pod có startup probe, kubelet chưa chạy readiness và liveness probe cho container đó cho tới khi startup probe thành công. Nếu startup probe thất bại liên tục vượt failure threshold, kubelet kết thúc container; restart policy quyết định việc khởi động lại.

Ví dụ, ứng dụng cần tối đa khoảng 150 giây để nạp dữ liệu:

~~~~yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 30
~~~~

Ngân sách kiểm tra xấp xỉ 30 chu kỳ nhân 5 giây, tức khoảng 150 giây; thời điểm probe đầu tiên, thời gian xử lý mỗi lần và lịch thực thi thực tế có thể làm thời gian quan sát khác đôi chút. Chọn giá trị dựa trên thời gian khởi tạo đo được ở điều kiện tải và node thực tế, có thêm headroom hợp lý.

Startup endpoint chỉ nên trả thành công khi các bước bắt buộc để process hoạt động đã hoàn tất. Không nên chờ một dependency tùy chọn nếu ứng dụng vẫn có thể khởi động và phục vụ chức năng chính mà không có dependency đó.

## 4. Readiness probe: quyết định Pod có nhận traffic hay không

Readiness phản ánh khả năng nhận request mới tại thời điểm kiểm tra. Pod có thể đang Running nhưng chưa Ready vì ứng dụng còn khởi tạo, đang tải cấu hình, đang drain hoặc không thể truy cập dependency thiết yếu.

Khi readiness probe thất bại, kubelet đánh dấu container chưa sẵn sàng. Trạng thái Ready của Pod cũng bị ảnh hưởng; EndpointSlice của Service chọn Pod thường phản ánh endpoint không còn Ready để nhận traffic thông thường. Service data plane và proxy cần thời gian đồng bộ trạng thái endpoint, vì vậy một lượng kết nối có thể vẫn đang tồn tại trong giai đoạn chuyển tiếp.

Readiness nên kiểm tra những điều kiện thực sự cần để nhận request mới:

- Cấu hình bắt buộc đã được nạp và xác thực.
- Ứng dụng đã mở listener và có thể xử lý request.
- Connection pool tới database hoặc broker thiết yếu đã sẵn sàng nếu mọi request cần dependency đó.
- Pod không ở trạng thái draining hoặc shutdown.
- Hàng đợi nội bộ chưa vượt ngưỡng mà ứng dụng không còn khả năng tiếp nhận thêm công việc.

Không phải dependency nào cũng phải nằm trong readiness. Nếu dịch vụ gửi email bị lỗi nhưng API vẫn có thể nhận đơn hàng và ghi tác vụ vào queue, readiness không nhất thiết phải thất bại. Nếu database là nơi bắt buộc để xử lý mọi request, readiness có thể phản ánh việc không thể sử dụng database. Hãy định nghĩa rõ phạm vi traffic mà Pod tuyên bố có thể phục vụ.

Readiness là trạng thái cấp Pod/container, thường tác động tới tất cả Service endpoint chọn Pod đó. Nếu ứng dụng có nhiều nhóm chức năng với dependency khác nhau, một readiness boolean duy nhất có thể quá thô. Có thể tách workload hoặc Service theo chức năng, hoặc để ứng dụng trả lỗi có kiểm soát cho một tính năng suy giảm thay vì loại toàn Pod khỏi mọi đường traffic.

## 5. Liveness probe: chỉ kiểm tra điều kiện cần restart

Liveness nên phát hiện tình trạng process không còn tiến triển và cần được khởi động lại, chẳng hạn deadlock làm event loop không xử lý được công việc hoặc một trạng thái nội bộ không thể tự phục hồi.

Liveness không nên thất bại chỉ vì:

- Database bên ngoài tạm thời không kết nối được.
- API đối tác bị timeout.
- Một queue hoặc cache dùng chung đang bảo trì.
- Node có tải cao trong thời gian ngắn nhưng process vẫn tiến triển.
- Một request nghiệp vụ cụ thể trả lỗi.

Nếu liveness phụ thuộc vào database, sự cố database có thể làm tất cả Pod đồng loạt thất bại probe và restart. Khi Pod mới khởi động, chúng lại tạo kết nối tới database đang lỗi, làm tăng connection storm và khiến hệ thống phục hồi chậm hơn.

Một liveness endpoint tốt thường kiểm tra trạng thái nội bộ nhẹ: process còn phản hồi, event loop còn xử lý callback, worker chính không bị deadlock và các invariant nội bộ quan trọng còn đúng. Nếu health handler chạy trên một thread riêng hoàn toàn không phụ thuộc đường xử lý chính, nó có thể trả 200 dù worker pool thực sự đã treo; cần thiết kế phép đo sao cho đại diện đúng khả năng tiến triển của ứng dụng.

Khi liveness thất bại đủ số lần, kubelet kết thúc container. Với Deployment có restartPolicy Always, container được khởi động lại trong cùng Pod; Pod không nhất thiết bị xóa và tạo mới. Các lần restart liên tục có thể dẫn tới CrashLoopBackOff, khi kubelet tăng thời gian chờ giữa các lần restart.

## 6. Vì sao không nên dùng một endpoint deep health cho cả ba probe?

Một endpoint tổng hợp có thể kiểm tra process, database, Redis, broker, API đối tác và mọi dịch vụ phụ thuộc rồi trả 503 nếu bất kỳ thành phần nào lỗi. Cách làm này có vẻ toàn diện nhưng thường tạo ra hành vi không mong muốn:

- Dependency tùy chọn lỗi làm Pod bị loại khỏi Service dù phần lớn chức năng vẫn hoạt động.
- Dependency dùng chung lỗi làm mọi Pod readiness hoặc liveness thất bại cùng lúc.
- Liveness kích hoạt restart hàng loạt trong khi nguyên nhân nằm ngoài container.
- Endpoint gọi nhiều dependency mỗi vài giây tạo thêm tải đúng lúc hệ thống đang suy giảm.
- Một lần timeout ngẫu nhiên làm trạng thái Pod dao động Ready/NotReady liên tục.

Nên tách ba mục đích. Startup xác nhận initialization. Readiness đánh giá khả năng phục vụ request mới theo hợp đồng dịch vụ. Liveness đánh giá khả năng tiến triển nội bộ và quyết định restart. Deep diagnostics có thể là endpoint hoặc dashboard riêng, được truy cập có kiểm soát và không gắn trực tiếp vào liveness.

## 7. Tham số probe và ý nghĩa

Kubernetes hỗ trợ các tham số chính sau:

| Tham số | Mặc định | Ý nghĩa |
|---|---:|---|
| initialDelaySeconds | 0 | Chờ trước lần probe đầu tiên; startup probe thường phù hợp hơn cho ứng dụng khởi động lâu |
| periodSeconds | 10 | Khoảng cách giữa các lần probe |
| timeoutSeconds | 1 | Thời gian tối đa chờ một lần probe |
| failureThreshold | 3 | Số lần thất bại liên tiếp để coi probe thất bại |
| successThreshold | 1 | Số lần thành công liên tiếp để khôi phục trạng thái thành công |

Với startup và liveness probe, successThreshold phải là 1. Readiness probe có thể dùng successThreshold lớn hơn 1 để tránh đánh dấu Ready ngay sau một lần phản hồi thành công chập chờn.

Readiness có thể cần failureThreshold thấp để loại Pod khỏi traffic sớm khi không còn khả năng phục vụ. Liveness nên có ngưỡng đủ dung sai với jitter, GC pause và tải cao để tránh restart không cần thiết. Startup nên có ngân sách đủ cho thời gian khởi tạo lớn nhất đã đo được.

Đừng chỉ nhân periodSeconds với failureThreshold rồi xem đó là deadline chính xác. Probe còn có timeout, độ trễ lập lịch, thời điểm bắt đầu và trạng thái thực thi. Hãy kiểm thử với log timestamp và quan sát thời gian thực tế từ khi endpoint bắt đầu lỗi tới khi kubelet đổi trạng thái hoặc restart container.

## 8. Ví dụ cấu hình đầy đủ cho Deployment

Manifest sau minh họa ba endpoint tách biệt cho một API. Ứng dụng giả định lắng nghe trên cổng HTTP có tên http:

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: ghcr.io/example/catalog-api:2.1.0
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
            timeoutSeconds: 1
            failureThreshold: 2
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~~

Trong cấu hình này, startup probe cho ứng dụng khoảng 150 giây để khởi tạo theo chu kỳ dự kiến. Sau khi startup thành công, readiness và liveness bắt đầu hoạt động. Readiness yêu cầu hai lần thành công liên tiếp trước khi đưa Pod trở lại trạng thái sẵn sàng; hai lần thất bại liên tiếp sẽ khiến Pod không Ready. Liveness cần ba lần thất bại liên tiếp trước khi kubelet kết thúc container.

Các con số chỉ là điểm bắt đầu. Cần hiệu chỉnh theo thời gian khởi động, latency endpoint, tải, GC và mục tiêu phục hồi của ứng dụng. Nếu endpoint health bị throttling vì CPU limit quá thấp, probe có thể timeout dù ứng dụng chưa hỏng; cần xem cả metric tài nguyên và log trước khi tăng ngưỡng.

## 9. HTTP probe và mã phản hồi

HTTP probe gửi request tới Pod IP và port được cấu hình. Kubelet xem mã trạng thái từ 200 đến 399 là thành công. Vì vậy:

- Trả 200 khi điều kiện được đo đạt.
- Trả 503 khi startup chưa xong hoặc ứng dụng chưa thể nhận traffic.
- Trả 503 cho liveness khi process không còn tiến triển và cần restart.
- Tránh trả 302/307 từ health endpoint; redirect có thể được xem là thành công.
- Không trả 401/403 do endpoint yêu cầu đăng nhập nếu kubelet không được cấu hình cơ chế xác thực tương ứng.

Ví dụ hợp đồng phản hồi:

~~~~text
GET /health/live
200 OK
{"status":"ok"}

GET /health/ready khi database bắt buộc chưa sẵn sàng
503 Service Unavailable
{"status":"not_ready"}
~~~~

Response body chỉ nên chứa thông tin tối thiểu. Kubelet chủ yếu dựa vào kết quả probe; người vận hành cần log hoặc metric riêng để biết nguyên nhân readiness thất bại. Không trả chi tiết như hostname database, tên secret, connection string hoặc stack trace.

HTTP probe hỗ trợ khai báo request headers. Nếu ứng dụng định tuyến theo Host header, có thể cấu hình header Host thay vì đổi địa chỉ đích của probe. Tránh để health endpoint phụ thuộc host routing phức tạp hoặc redirect qua một domain bên ngoài.

## 10. TCP, exec và gRPC probe

Không phải ứng dụng nào cũng có HTTP endpoint. Kubernetes hỗ trợ các kiểu probe khác:

| Kiểu probe | Cách kiểm tra | Phù hợp với | Giới hạn |
|---|---|---|---|
| HTTP GET | Gửi request và xét mã trạng thái | Web/API có health endpoint | Không chứng minh toàn bộ nghiệp vụ hoạt động |
| TCP socket | Thử mở kết nối TCP tới port | Database proxy hoặc server không có HTTP health endpoint | Port mở không chứng minh ứng dụng xử lý request đúng |
| Exec | Chạy command trong container; exit code 0 là thành công | Ứng dụng có CLI kiểm tra nội bộ | Tốn tài nguyên process và command phải có trong image |
| gRPC | Gọi gRPC Health Checking Protocol | Dịch vụ gRPC có triển khai health service | Cần đúng protocol; cấu hình probe native có giới hạn về TLS/auth và dùng port số |

Ví dụ TCP probe:

~~~~yaml
livenessProbe:
  tcpSocket:
    port: 5432
  periodSeconds: 10
  failureThreshold: 3
~~~~

Ví dụ trên chỉ xác nhận có thể mở TCP connection tới cổng 5432. Nó không chứng minh database đã phục hồi, nhận truy vấn hoặc có thể commit transaction. Nếu cần đánh giá khả năng phục vụ, hãy dùng health protocol của ứng dụng hoặc database phù hợp và xác định rõ nên gắn kết quả vào readiness hay liveness.

Ví dụ exec probe:

~~~~yaml
readinessProbe:
  exec:
    command:
      - /app/bin/healthcheck
      - --mode=ready
  periodSeconds: 5
  timeoutSeconds: 2
~~~~

Command phải tồn tại trong image, kết thúc nhanh và trả mã thoát đáng tin cậy. Tránh command gọi mạng hoặc chạy truy vấn nặng ở mỗi chu kỳ.

Với gRPC, native probe sử dụng gRPC Health Checking Protocol. Ứng dụng cần triển khai health service và cập nhật trạng thái service tương ứng. Probe cấu hình port dạng số; nếu cần TLS hoặc metadata xác thực đặc thù, phải kiểm tra giới hạn của native gRPC probe và cân nhắc giải pháp health endpoint phù hợp khác.

## 11. Readiness và Service endpoint

Service chọn Pod bằng label selector. Readiness ảnh hưởng tới trạng thái endpoint được công bố trong EndpointSlice; endpoint không Ready thường không được dùng cho traffic thông thường của Service. Tuy nhiên, readiness không đóng ngay mọi TCP connection đã được thiết lập. Proxy, conntrack và client có thể còn connection đang mở tới Pod.

Một Pod có nhiều container thông thường chỉ được coi là Ready khi các container liên quan đều sẵn sàng và các readiness gate được cấu hình cũng đạt. Nếu sidecar proxy chưa sẵn sàng, Pod có thể chưa nhận traffic dù container ứng dụng chính đã trả 200. Khi chẩn đoán, cần kiểm tra trạng thái từng container và điều kiện Ready của Pod.

Service có thể dùng publishNotReadyAddresses trong một số trường hợp khám phá peer, chẳng hạn StatefulSet cần tìm thành viên chưa Ready để bootstrap. Cấu hình này thay đổi cách endpoint được công bố và cần cân nhắc kỹ; không áp dụng cho Service phục vụ client traffic thông thường nếu chưa hiểu hệ quả.

## 12. Dependency checks: kiểm tra sâu đến đâu?

Một dependency nên xuất hiện trong readiness khi thiếu nó khiến Pod không thể phục vụ loại request mà Service đó nhận. Ví dụ:

- API đọc/ghi đơn hàng cần database để xử lý mọi request: database connection pool có thể là điều kiện readiness.
- API có thể nhận request và lưu tác vụ vào queue ngay cả khi email provider lỗi: email provider có thể không cần làm readiness thất bại.
- Cache chỉ tăng tốc nhưng database vẫn đáp ứng: cache mất kết nối có thể làm hiệu năng giảm nhưng không nhất thiết khiến Pod không Ready.
- Dịch vụ chỉ xử lý đọc khi hệ thống ghi đang bảo trì: cần xác định readiness theo khả năng phục vụ của endpoint/Service cụ thể, không đánh đồng mọi chức năng.

Không nên kiểm tra một dependency bằng truy vấn nặng mỗi lần probe. Có thể duy trì trạng thái kết nối từ connection pool, dùng một phép kiểm tra nhẹ có timeout, hoặc cập nhật health state bất đồng bộ. Cần tránh để mọi Pod đồng thời thực hiện health query dồn dập khi dependency vừa phục hồi.

Nếu dependency dùng chung lỗi, toàn bộ Pod có thể đồng loạt NotReady. Đây có thể là kết quả đúng nếu không Pod nào phục vụ được request, nhưng phải có quan sát riêng để phân biệt lỗi ứng dụng với lỗi dependency. Liveness vẫn nên phản ánh tiến trình nội bộ thay vì sao chép readiness.

## 13. Khởi tạo và readiness cho ứng dụng có trạng thái

Ứng dụng stateful có thể cần phục hồi log, đồng bộ dữ liệu, tìm leader hoặc tham gia quorum trước khi nhận traffic. Startup nên phản ánh việc khởi tạo cục bộ đã hoàn tất; readiness cần phản ánh vai trò hiện tại có đủ điều kiện phục vụ request.

Ví dụ, một replica database có thể đã khởi động process nhưng còn đang replay log. Startup chưa nên thành công cho tới khi khôi phục cục bộ hoàn tất. Sau đó, follower có thể Ready cho peer traffic nhưng không phù hợp nhận request ghi. Leader mới có thể Ready cho client write khi đã được giao thức xác nhận quyền và có thể commit theo quy tắc của hệ thống.

Không nên để liveness thất bại chỉ vì replica chưa được bầu làm leader. Follower là trạng thái hợp lệ, không phải process bị treo. Nếu mỗi follower restart vì không phải leader, cluster có thể không bao giờ hình thành quorum ổn định.

Với hệ thống có nhiều loại traffic, có thể tách Service peer và Service client, dùng endpoint/routing riêng hoặc để ứng dụng từ chối loại thao tác không phù hợp. Readiness của Pod vẫn là một trạng thái chung; cần thiết kế rõ cách công bố endpoint và vai trò replica.

## 14. Kết thúc êm và chuyển readiness sang false

Khi Pod bị xóa hoặc rollout, Kubernetes đặt Pod vào trạng thái terminating và EndpointSlice được cập nhật để phản ánh endpoint không còn Ready cho traffic thông thường. Ứng dụng vẫn cần xử lý kết nối đang mở và thời gian propagation giữa các thành phần mạng.

Một ứng dụng có thể chủ động chuyển readiness sang false khi nhận tín hiệu shutdown hoặc khi bắt đầu drain:

1. Đặt cờ draining để readiness endpoint trả 503.
2. Ngừng nhận request hoặc job mới.
3. Chờ EndpointSlice và proxy cập nhật trong khoảng thời gian phù hợp.
4. Hoàn tất request, transaction hoặc stream đang chạy.
5. Đóng listener và dependency trước khi hết termination grace period.

Không dùng liveness để báo trạng thái draining; nếu liveness trả lỗi, kubelet có thể kết thúc container ngay cả khi ứng dụng đang hoàn tất request có kiểm soát. Shutdown nên phối hợp với preStop, SIGTERM và terminationGracePeriodSeconds.

## 15. Các anti-pattern thường gặp

| Anti-pattern | Hệ quả | Cách thiết kế phù hợp |
|---|---|---|
| Dùng một /health kiểm tra mọi dependency cho cả readiness và liveness | Dependency lỗi gây restart hàng loạt | Tách startup, readiness và liveness theo mục tiêu |
| Liveness phụ thuộc database hoặc API đối tác | Restart storm khi hệ thống ngoài lỗi | Liveness chỉ kiểm tra tiến triển nội bộ |
| Readiness luôn trả 200 miễn process còn sống | Traffic đi tới Pod chưa thể phục vụ | Kiểm tra cấu hình, initialization, drain và dependency thiết yếu |
| Probe chạy truy vấn nặng | Tăng tải khi hệ thống đang suy giảm | Dùng phép kiểm tra nhẹ, có timeout và trạng thái được cập nhật |
| Timeout probe quá ngắn | False negative khi node tải cao hoặc GC pause | Đo latency và đặt timeout có headroom |
| Startup probe không có hoặc ngân sách quá thấp | Ứng dụng khởi động chậm bị restart | Dùng startup probe với ngân sách dựa trên dữ liệu |
| Endpoint trả redirect | 3xx có thể được xem là thành công | Trả trực tiếp 200 hoặc 503 |
| Health endpoint công khai chi tiết lỗi | Lộ thông tin nội bộ | Trả trạng thái tối thiểu, giữ diagnostics trong log/metric có kiểm soát |
| Dùng TCP probe để kết luận nghiệp vụ khỏe | Port mở nhưng app không xử lý đúng | Dùng protocol health hoặc HTTP endpoint phù hợp |

## 16. Chẩn đoán khi probe thất bại

Khi Pod restart liên tục hoặc không Ready, hãy xem trạng thái probe và nguyên nhân trước khi tăng ngưỡng:

~~~~bash
# Xem Pod, node và số lần restart
kubectl get pods -l app=catalog-api -n shop -o wide

# Xem probe, trạng thái container và Events
kubectl describe pod <pod-name> -n shop

# Xem log hiện tại
kubectl logs <pod-name> -c api -n shop

# Xem log lần chạy trước nếu container đã restart
kubectl logs <pod-name> -c api -n shop --previous

# Xem trạng thái rollout
kubectl rollout status deployment/catalog-api -n shop

# Xem endpoint được Service công bố
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=catalog-api -o yaml

# Kiểm tra tài nguyên node và Pod
kubectl top pod -n shop
kubectl top node
~~~~

Trong Events, tìm các thông báo như Startup probe failed, Readiness probe failed hoặc Liveness probe failed. Đối chiếu timestamp với log ứng dụng, CPU throttling, memory pressure, GC pause và lỗi dependency.

| Triệu chứng | Cần kiểm tra |
|---|---|
| Startup probe thất bại | Thời gian initialization, config, migration, volume, DNS/dependency bắt buộc và ngân sách startup |
| Readiness thất bại nhưng container vẫn chạy | Dependency thiết yếu, trạng thái draining, connection pool, queue saturation và logic endpoint |
| Liveness thất bại rồi container restart | Deadlock, event loop, timeout endpoint, CPU throttling, GC pause và timeout quá ngắn |
| Pod Ready nhưng request vẫn lỗi | Readiness contract quá nông, Service selector, EndpointSlice, proxy, ứng dụng và dependency |
| Pod liên tục Ready/NotReady | Probe threshold thấp, dependency chập chờn, timeout thiếu headroom hoặc health state không ổn định |
| Probe timeout khi node tải cao | CPU/memory pressure, limit, scheduling contention và thời gian xử lý endpoint |

Không tăng failureThreshold để che lỗi trước khi biết nguyên nhân. Tăng ngưỡng có thể phù hợp khi đã đo được jitter bình thường, nhưng cũng có thể làm phát hiện sự cố chậm hơn. Mọi thay đổi cần được đánh giá theo mục tiêu phục hồi và khả năng chịu lỗi của workload.

## 17. Quan sát sức khỏe ngoài probe

Probe chỉ là tín hiệu điều khiển cho kubelet và Service endpoint. Nó không thay thế monitoring, alerting, log, trace hoặc synthetic check từ góc nhìn người dùng.

Nên theo dõi:

- Tỷ lệ probe thất bại theo loại và theo Pod.
- Số lần container restart và thời gian trong CrashLoopBackOff.
- Thời gian từ Pod start tới startup success và Ready.
- Tỷ lệ Pod Ready/desired replicas của workload.
- Latency và error rate của endpoint nghiệp vụ.
- Lỗi và độ trễ của dependency quan trọng.
- CPU throttling, memory working set, OOMKilled và node pressure.
- Thời gian drain và số request/stream bị ngắt trong rollout.

Một endpoint readiness trả 200 không chứng minh người dùng có thể hoàn tất giao dịch từ Internet. Synthetic monitoring bên ngoài cần kiểm tra đường đi thực tế qua DNS, load balancer, gateway và ứng dụng; probe nội bộ giúp Kubernetes quản lý vòng đời Pod.

## 18. Quy trình thiết kế endpoint health

Khi thiết kế cho một workload mới, thực hiện theo thứ tự:

1. Liệt kê các giai đoạn khởi tạo và xác định điều kiện hoàn tất startup.
2. Xác định loại request mà Service đưa tới Pod và dependency nào thật sự bắt buộc để xử lý chúng.
3. Xác định trạng thái nội bộ nào cho thấy process không còn tiến triển và cần restart.
4. Tạo hợp đồng endpoint riêng cho startup, readiness và liveness; quy định mã thành công/thất bại.
5. Chọn HTTP, TCP, exec hoặc gRPC dựa trên protocol và khả năng kiểm tra cần thiết.
6. Đo thời gian phản hồi endpoint, thời gian khởi động và độ trễ bình thường dưới tải.
7. Chọn period, timeout, failureThreshold và successThreshold theo mục tiêu phục hồi.
8. Kiểm thử dependency outage, startup chậm, deadlock, CPU throttling và shutdown/rollout.
9. Kiểm tra EndpointSlice và hành vi Service khi readiness đổi trạng thái.
10. Bổ sung log/metric giải thích probe fail mà không lộ dữ liệu nhạy cảm.

## 19. Những điểm cần nắm vững

- Startup xác nhận ứng dụng khởi tạo xong; readiness xác nhận có thể nhận traffic; liveness xác nhận process còn tiến triển và có cần restart không.
- Startup probe trì hoãn readiness và liveness cho tới khi startup thành công.
- Readiness thất bại loại Pod khỏi nhóm endpoint sẵn sàng thông thường; nó không restart container.
- Liveness thất bại khiến kubelet kết thúc container sau failure threshold; restart policy quyết định hành vi tiếp theo.
- Dependency thiết yếu có thể ảnh hưởng readiness; dependency tùy chọn hoặc lỗi bên ngoài thường không nên làm liveness thất bại.
- HTTP probe xem mã 200–399 là thành công; endpoint health nên trả trực tiếp 200/503 và tránh redirect.
- TCP probe chỉ xác nhận port mở; exec và gRPC probe cần đúng command hoặc health protocol.
- Timeout và threshold cần dựa trên số liệu thực tế; probe quá nhạy tạo false positive, probe quá lỏng làm phát hiện lỗi chậm.
- Probe là tín hiệu điều khiển nội bộ, cần kết hợp monitoring, logging, tracing và synthetic checks.

Khi endpoint phản ánh đúng trạng thái cần đo, Kubernetes có thể chờ ứng dụng khởi tạo, chỉ gửi traffic tới Pod sẵn sàng và restart những tiến trình thực sự mất khả năng tiến triển. Điều này giúp giảm gián đoạn do probe sai và làm cho hành vi tự phục hồi của workload dễ dự đoán hơn.
