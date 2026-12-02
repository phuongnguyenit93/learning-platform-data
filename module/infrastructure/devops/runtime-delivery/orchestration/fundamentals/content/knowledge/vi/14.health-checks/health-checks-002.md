# Vai trò của kiểm tra khởi động, sống còn và sẵn sàng

## Vì sao workload cần kiểm tra sức khỏe?

Một container ở trạng thái Running chưa chắc ứng dụng bên trong đã khởi tạo xong hoặc có thể phục vụ yêu cầu. Tiến trình có thể đang tải dữ liệu, mở kết nối, khởi tạo cache, chạy bước chuẩn bị hoặc chờ một tài nguyên cần thiết. Ứng dụng cũng có thể bị treo sau khi đã khởi động, hoặc vẫn chạy nhưng tạm thời không đủ điều kiện nhận thêm lưu lượng.

Kubernetes cung cấp ba loại probe để kubelet đánh giá các khía cạnh khác nhau của một container:

- **Startup probe** xác định ứng dụng đã hoàn tất giai đoạn khởi động hay chưa.
- **Liveness probe** xác định container có còn hoạt động theo tiêu chí của ứng dụng hay cần được khởi động lại.
- **Readiness probe** xác định container đã sẵn sàng nhận lưu lượng hay chưa.

Ba loại probe này có mục đích riêng. Startup bảo vệ ứng dụng khởi động chậm khỏi bị kiểm tra liveness quá sớm. Liveness giúp phát hiện tiến trình bị treo hoặc không thể tự phục hồi. Readiness điều khiển việc đưa Pod vào tập endpoint phục vụ traffic. Chọn sai probe hoặc cấu hình ngưỡng quá gắt có thể gây restart liên tục, loại nhầm Pod khỏe khỏi Service hoặc đưa Pod chưa sẵn sàng vào phục vụ.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần hiểu cách kubelet thực hiện probe, cách trạng thái container ảnh hưởng đến Pod và Service, cũng như cách thiết kế health endpoint và chẩn đoán sự cố khi probe thất bại.

## Probe được thực hiện ở đâu?

Probe được khai báo trong cấu hình từng container của Pod. Kubelet trên node nơi Pod chạy thực hiện kiểm tra theo chu kỳ đã cấu hình và cập nhật trạng thái tương ứng. Kết quả readiness ảnh hưởng đến điều kiện Ready của container và Pod; trạng thái Pod sau đó được phản ánh vào các đối tượng endpoint mà Service sử dụng.

~~~mermaid
flowchart TD
    Pod[Pod được gán vào node] --> Kubelet[Kubelet trên node]
    Kubelet --> Startup[Startup probe]
    Startup -->|Chưa thành công| Retry[Tiếp tục thử trong giới hạn]
    Retry --> Startup
    Startup -->|Thành công| Live[Liveness probe]
    Startup -->|Thành công| Ready[Readiness probe]
    Live -->|Thất bại đủ ngưỡng| Restart[Khởi động lại container]
    Live -->|Thành công| Running[Container tiếp tục chạy]
    Ready -->|Thành công| PodReady[Pod có thể ở trạng thái Ready]
    Ready -->|Thất bại| NotReady[Pod chưa sẵn sàng]
    PodReady --> Endpoints[EndpointSlice / Service]
    NotReady --> Endpoints
~~~

Sơ đồ minh họa quan hệ logic. Khi có startup probe, kubelet chưa chạy liveness và readiness probe cho container cho đến khi startup probe thành công. Sau đó, liveness và readiness hoạt động độc lập theo chu kỳ của chúng. Probe được thực hiện ở cấp container; trạng thái sẵn sàng của Pod còn có thể phụ thuộc readiness của các container khác và readiness gate nếu Pod sử dụng.

## Startup probe: xác nhận giai đoạn khởi động đã hoàn tất

Một số ứng dụng cần thời gian khởi động dài hoặc không cố định. Ví dụ, database có thể cần phục hồi log, ứng dụng Java cần nạp nhiều thư viện, hoặc dịch vụ tìm kiếm cần tải metadata và dựng index trong bộ nhớ. Nếu liveness probe bắt đầu kiểm tra quá sớm, ứng dụng vẫn đang khởi tạo bình thường nhưng probe có thể thất bại và làm container bị khởi động lại liên tục.

Startup probe giải quyết tình huống này. Khi startup probe được khai báo, kubelet chỉ bắt đầu liveness và readiness sau khi startup probe thành công. Nếu startup probe thất bại liên tiếp đến ngưỡng **failureThreshold**, kubelet kết thúc container và xử lý khởi động lại theo restart policy của Pod.

Ví dụ, ứng dụng cần tối đa khoảng năm phút để hoàn tất khởi tạo. Có thể cấu hình startup probe với chu kỳ 10 giây và cho phép 30 lần thất bại liên tiếp:

~~~yaml
startupProbe:
  httpGet:
    path: /startup
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 30
~~~

Ngân sách thời gian khởi động theo cấu hình này xấp xỉ 300 giây, chưa kể sai khác do thời điểm bắt đầu probe và lịch thực thi trên node. Nếu ứng dụng cần nhiều thời gian hơn, cần xem lại số lần thử, chu kỳ và nguyên nhân khởi động chậm thay vì tăng ngưỡng vô hạn.

Endpoint **/startup** nên trả về thành công khi các bước khởi tạo bắt buộc của tiến trình đã hoàn tất. Nó không nhất thiết phải chứng minh mọi dịch vụ bên ngoài đều đang khỏe. Nếu ứng dụng không thể hoàn tất khởi động khi một dependency chưa sẵn sàng, cần xác định rõ đó là yêu cầu thực sự hay ứng dụng có thể khởi động trước rồi tự kết nối lại sau.

Startup probe chỉ có ý nghĩa trong giai đoạn khởi động. Sau khi thành công, nó ngừng kiểm tra và liveness/readiness đảm nhận các nhiệm vụ tiếp theo.

## Liveness probe: xác định khi nào cần khởi động lại container

Liveness probe trả lời câu hỏi: **tiến trình trong container còn hoạt động đủ tốt để tiếp tục chạy không?** Nếu probe thất bại liên tiếp đạt **failureThreshold**, kubelet kết thúc container. Với workload thông thường như Pod do Deployment quản lý, restart policy là Always nên container sẽ được khởi động lại trong Pod.

Liveness phù hợp để phát hiện những lỗi mà khởi động lại tiến trình có thể khắc phục, ví dụ:

- Event loop bị deadlock và không xử lý được công việc.
- Tiến trình rơi vào trạng thái treo mà không tự phục hồi.
- Một thành phần nội bộ bị lỗi khiến ứng dụng không thể tiếp tục.
- Ứng dụng không còn phản hồi trên endpoint sức khỏe cục bộ.

Ví dụ:

~~~yaml
livenessProbe:
  httpGet:
    path: /live
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

Trong ví dụ, ba lần kiểm tra liên tiếp thất bại sẽ khiến kubelet thực hiện hành động khởi động lại container. Liveness không phải cơ chế sửa lỗi ứng dụng. Nếu image có lỗi logic hoặc cấu hình sai, container có thể tiếp tục thất bại sau mỗi lần restart và rơi vào trạng thái CrashLoopBackOff.

### Không dùng liveness để kiểm tra mọi dependency

Một lỗi thiết kế phổ biến là làm endpoint liveness trả về thất bại khi database, cache hoặc một API bên ngoài tạm thời không truy cập được. Khi dependency gặp sự cố, mọi replica của ứng dụng có thể đồng loạt bị restart. Điều đó tạo thêm kết nối, tải khởi động và áp lực lên dependency đang gặp lỗi, khiến sự cố lan rộng.

Liveness nên tập trung vào khả năng tiến trình tự tiếp tục hoạt động. Nếu database tạm thời mất kết nối nhưng ứng dụng có thể retry và phục hồi, liveness vẫn nên thành công. Readiness có thể phản ánh ứng dụng hiện chưa thể phục vụ một loại yêu cầu cần database, tùy cách ứng dụng được thiết kế.

Cũng cần tránh endpoint liveness quá đơn giản chỉ kiểm tra tiến trình HTTP vẫn trả lời trong khi worker xử lý chính đã deadlock. Health endpoint nên đo trạng thái nội bộ có ý nghĩa, nhưng phải nhẹ, nhanh và không tạo ra thêm phụ thuộc phức tạp.

## Readiness probe: xác định khi nào được nhận lưu lượng

Readiness probe trả lời câu hỏi: **container đã sẵn sàng xử lý yêu cầu của client chưa?** Khi readiness probe thất bại, container không bị khởi động lại chỉ vì lý do đó. Thay vào đó, container và Pod được đánh dấu chưa sẵn sàng; endpoint tương ứng thường không được chọn để nhận traffic qua Service.

Readiness hữu ích trong các tình huống:

- Ứng dụng đã chạy nhưng còn đang nạp cấu hình hoặc dữ liệu.
- Kết nối đến dependency bắt buộc chưa được thiết lập.
- Pool kết nối hoặc cache cần thời gian chuẩn bị.
- Ứng dụng đang quá tải và muốn tạm ngừng nhận yêu cầu mới.
- Một replica cần hoàn tất đồng bộ trước khi phục vụ truy vấn đọc.

Ví dụ:

~~~yaml
readinessProbe:
  httpGet:
    path: /ready
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
  successThreshold: 2
~~~

Với cấu hình này, hai lần kiểm tra liên tiếp thành công mới đưa container trở lại trạng thái sẵn sàng; hai lần thất bại liên tiếp làm container trở thành chưa sẵn sàng. Readiness probe có thể dùng **successThreshold** lớn hơn 1 để giảm dao động trạng thái khi endpoint chập chờn. Liveness và startup probe yêu cầu **successThreshold** bằng 1.

### Readiness ảnh hưởng đến Service như thế nào?

Service chọn Pod dựa trên selector, còn EndpointSlice phản ánh các endpoint liên quan và trạng thái sẵn sàng của chúng. Khi Pod không Ready, endpoint thường có điều kiện **ready: false**, vì vậy data plane không chọn Pod đó cho các kết nối mới theo hành vi Service thông thường.

Readiness không xóa Pod và không dừng container. Pod vẫn có thể ở trạng thái Running nhưng Ready là false. Nếu mọi replica của Service đều chưa sẵn sàng, Service có thể không còn endpoint phù hợp để phục vụ lưu lượng.

Có một số ngoại lệ và cấu hình đặc biệt, ví dụ Service dùng **publishNotReadyAddresses**; do đó khi điều tra cần kiểm tra Service và EndpointSlice thực tế thay vì chỉ dựa vào trạng thái Pod.

## So sánh ba loại probe

| Tiêu chí | Startup probe | Liveness probe | Readiness probe |
| --- | --- | --- | --- |
| Câu hỏi | Ứng dụng đã khởi động xong chưa? | Tiến trình còn hoạt động tốt không? | Ứng dụng có thể nhận traffic chưa? |
| Thời điểm hoạt động | Trong giai đoạn khởi động | Sau khi startup probe thành công, hoặc từ đầu nếu không có startup probe | Sau khi startup probe thành công, hoặc từ đầu nếu không có startup probe |
| Khi thất bại đủ ngưỡng | Container bị kết thúc và khởi động lại theo restart policy | Container bị kết thúc và khởi động lại theo restart policy | Container/Pod được đánh dấu chưa sẵn sàng |
| Có trực tiếp loại khỏi Service endpoint không? | Không phải mục đích trực tiếp; container chưa qua startup nên chưa sẵn sàng | Không; container bị restart và readiness sẽ phản ánh trạng thái | Có, endpoint thường không nhận traffic khi Pod chưa Ready |
| Tình huống phù hợp | Ứng dụng khởi động chậm | Deadlock hoặc trạng thái không thể tự phục hồi | Chưa có khả năng phục vụ yêu cầu |

Một container có thể cần cả ba probe. Chúng không thay thế nhau: startup giới hạn thời gian khởi tạo; liveness quyết định khi nào restart có ích; readiness điều khiển khả năng nhận lưu lượng.

## Các phương thức thực hiện probe

Kubernetes hỗ trợ nhiều phương thức kiểm tra. Cần chọn phương thức phản ánh đúng điều kiện cần xác minh.

### HTTP GET

Kubelet gửi HTTP GET đến địa chỉ và cổng của container. Phản hồi HTTP thành công theo quy tắc probe được xem là đạt; phản hồi lỗi, timeout hoặc không kết nối được sẽ được tính là thất bại.

HTTP probe phù hợp khi ứng dụng có health endpoint riêng như **/startup**, **/live** và **/ready**. Endpoint nên trả lời nhanh, không thực hiện truy vấn nặng hoặc thao tác có tác dụng phụ.

~~~yaml
readinessProbe:
  httpGet:
    path: /ready
    port: 8080
    scheme: HTTP
  periodSeconds: 5
  timeoutSeconds: 2
~~~

Có thể dùng named port thay cho số cổng nếu container khai báo port có tên tương ứng. Nếu ứng dụng chỉ phục vụ HTTPS, cần cấu hình scheme phù hợp.

### TCP socket

Kubelet thử mở kết nối TCP đến cổng chỉ định. Kết nối thành công được xem là probe đạt; nếu cổng không lắng nghe hoặc kết nối timeout thì probe thất bại.

TCP probe hữu ích cho dịch vụ không có HTTP health endpoint, chẳng hạn một số broker hoặc database. Tuy nhiên, việc cổng TCP mở chỉ chứng minh có tiến trình chấp nhận kết nối ở cổng đó; nó không chứng minh ứng dụng đã sẵn sàng xử lý truy vấn hoặc dữ liệu nhất quán.

~~~yaml
livenessProbe:
  tcpSocket:
    port: 5432
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

### Exec command

Kubelet chạy một lệnh bên trong container. Lệnh kết thúc với mã 0 được xem là thành công; mã khác 0 hoặc timeout được xem là thất bại.

Exec probe hữu ích khi ứng dụng cung cấp công cụ kiểm tra nội bộ hoặc cần xác minh một điều kiện cục bộ. Nhưng mỗi lần kiểm tra sẽ tạo tiến trình mới trong container. Nếu chạy quá thường xuyên hoặc script thực hiện công việc nặng, probe có thể tiêu tốn tài nguyên và làm tăng tải.

~~~yaml
readinessProbe:
  exec:
    command:
      - sh
      - -c
      - test -s /var/run/app/ready
  periodSeconds: 5
  timeoutSeconds: 2
~~~

Lệnh trên kiểm tra tệp readiness tồn tại và không rỗng. Cách này chỉ phù hợp nếu ứng dụng cập nhật tệp một cách tin cậy và xóa hoặc vô hiệu hóa nó khi không còn sẵn sàng. Một tệp cũ còn sót lại có thể làm probe báo thành công sai.

### gRPC health check

Với ứng dụng triển khai giao thức gRPC Health Checking Protocol, Kubernetes có thể gọi probe gRPC đến cổng của container. Ứng dụng cần triển khai health service tương ứng. Có thể chỉ định tên service để phân biệt trạng thái tổng thể với từng dịch vụ logic nếu ứng dụng hỗ trợ.

~~~yaml
readinessProbe:
  grpc:
    port: 50051
    service: catalog.v1.CatalogService
  periodSeconds: 5
  timeoutSeconds: 2
~~~

Khả năng gRPC probe phụ thuộc phiên bản Kubernetes và yêu cầu của cluster. Cần kiểm tra phiên bản đang vận hành và cách ứng dụng triển khai health checking trước khi dùng.

## Các tham số cấu hình probe

Một probe có nhiều tham số điều khiển tần suất, thời gian chờ và số lần thành công/thất bại liên tiếp:

| Trường | Ý nghĩa | Lưu ý thiết kế |
| --- | --- | --- |
| **initialDelaySeconds** | Thời gian chờ trước khi bắt đầu probe | Hữu ích khi không dùng startup probe; tránh tạo khoảng chờ tùy tiện quá dài |
| **periodSeconds** | Khoảng thời gian giữa các lần probe | Chu kỳ quá ngắn làm tăng tải; quá dài làm phát hiện lỗi chậm |
| **timeoutSeconds** | Thời gian tối đa cho một lần probe | Phải đủ cho endpoint nhẹ trong điều kiện bình thường |
| **failureThreshold** | Số lần thất bại liên tiếp trước khi probe được xem là thất bại | Quyết định mức chịu đựng lỗi tạm thời |
| **successThreshold** | Số lần thành công liên tiếp để chuyển sang thành công | Với readiness có thể lớn hơn 1; startup/liveness phải bằng 1 |

Các giá trị cần được chọn dựa trên thời gian khởi động và đặc tính ứng dụng. Ví dụ, ứng dụng khởi động trong 90 giây nhưng startup probe chỉ cho phép khoảng 30 giây sẽ bị restart trước khi hoàn tất. Ngược lại, liveness có chu kỳ dài và failure threshold quá lớn có thể làm phát hiện deadlock chậm.

Một cách ước lượng thời gian cho phép startup là:

\[
T_{\text{startup}} \approx \text{failureThreshold} \times \text{periodSeconds}
\]

Đây là ước lượng ngân sách dựa trên chu kỳ, không phải thời gian đảm bảo chính xác tuyệt đối. Thời điểm bắt đầu probe, timeout và lịch thực thi của kubelet cũng ảnh hưởng thời gian thực tế.

Không nên cấu hình tất cả probe cùng một bộ tham số theo mẫu. Startup có thể cần ngân sách dài, readiness cần phản ứng nhanh khi ứng dụng không còn phục vụ được, còn liveness nên tránh phản ứng với một lỗi ngắn có thể tự phục hồi.

## Ví dụ Deployment dùng đủ ba probe

Ví dụ sau triển khai ba bản sao ứng dụng catalog. Startup probe cho phép ứng dụng tối đa khoảng năm phút để khởi tạo. Sau khi startup thành công, readiness kiểm tra khả năng nhận traffic và liveness theo dõi tình trạng tiến trình.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:v2.1.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
---
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: shop
spec:
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

Các endpoint trong ví dụ cần được ứng dụng triển khai với ý nghĩa tách biệt:

- **/startup** trả thành công khi quá trình khởi tạo bắt buộc đã hoàn tất.
- **/live** trả thành công khi tiến trình còn có thể tiếp tục xử lý và không rơi vào trạng thái cần restart.
- **/ready** trả thành công khi ứng dụng có thể nhận yêu cầu theo hợp đồng phục vụ đã định nghĩa.

Readiness có **successThreshold: 2**, vì vậy một lần kiểm tra thành công đơn lẻ chưa đủ đưa container trở lại Ready. Điều này giúp giảm dao động khi trạng thái phục vụ thay đổi ngắn hạn. Liveness dùng **failureThreshold: 3** để tránh restart do một lần kiểm tra lỗi thoáng qua.

## Readiness, rollout và quá trình kết thúc Pod

Readiness probe đóng vai trò quan trọng trong rollout. Khi Deployment tạo Pod mới, Pod chưa Ready sẽ chưa trở thành endpoint nhận traffic thông thường của Service. Khi probe thành công và Pod đạt Ready, endpoint được cập nhật để nhận kết nối. Controller triển khai có thể dựa vào trạng thái sẵn sàng để tiếp tục rollout theo chiến lược và giới hạn đã khai báo.

Khi Pod bị xóa hoặc thay thế, Kubernetes cập nhật trạng thái endpoint và bắt đầu quy trình kết thúc. Ứng dụng nên xử lý tín hiệu dừng, ngừng nhận yêu cầu mới, hoàn tất hoặc hủy an toàn công việc đang chạy và đóng kết nối trong khoảng thời gian grace period. Readiness không thay thế graceful shutdown: một Pod cần ngừng nhận request mới và đồng thời xử lý các request đang tồn tại theo cách ứng dụng hỗ trợ.

Với ứng dụng xử lý tác vụ dài, cần cân nhắc readiness, thời gian drain kết nối, timeout của load balancer/gateway và **terminationGracePeriodSeconds**. Nếu tiến trình bị kết thúc trước khi hoàn tất công việc, cần có cơ chế retry hoặc idempotency để tránh mất hoặc xử lý trùng tác vụ.

## Thiết kế health endpoint có ý nghĩa

Một health endpoint tốt cần phản ánh đúng mục đích của probe và không gây tải đáng kể. Một số nguyên tắc:

- Tách endpoint startup, liveness và readiness nếu mỗi loại cần kiểm tra điều kiện khác nhau.
- Trả lời nhanh, tránh truy vấn lớn, quét dữ liệu hoặc gọi chuỗi dịch vụ bên ngoài ở mỗi lần probe.
- Liveness tập trung vào khả năng tự tiếp tục của tiến trình; không restart chỉ vì dependency tạm thời không khả dụng.
- Readiness phản ánh khả năng phục vụ thực tế, gồm các dependency bắt buộc mà ứng dụng không thể xử lý khi chúng lỗi.
- Startup xác nhận các bước khởi tạo cần thiết đã hoàn tất, không thay thế kiểm tra readiness.
- Không đưa thông tin nhạy cảm, token, cấu hình nội bộ hoặc stack trace vào response health.
- Đảm bảo endpoint không bị chặn bởi authentication của người dùng cuối theo cách khiến kubelet không thể kiểm tra; nếu cần header hoặc cơ chế truy cập riêng, cấu hình có chủ đích.
- Kiểm thử cả tình huống thành công và thất bại, bao gồm dependency mất kết nối, khởi động chậm và tiến trình bị treo.

Một số hệ thống dùng cùng một endpoint cho liveness và readiness. Cách này đơn giản nhưng chỉ phù hợp khi hai probe thực sự có cùng ngữ nghĩa. Nếu readiness phụ thuộc database còn liveness chỉ cần xác nhận event loop hoạt động, dùng chung endpoint dễ khiến database tạm thời lỗi dẫn đến restart không cần thiết.

## Chẩn đoán probe thất bại

Khi Pod không Ready hoặc container restart liên tục, hãy bắt đầu từ trạng thái Pod, event và log. Sau đó xác định probe nào thất bại, endpoint nào được gọi và điều kiện nào khiến ứng dụng trả kết quả đó.

Các lệnh thường dùng:

~~~bash
# Quan sát trạng thái Pod và số lần restart
kubectl get pods -n shop -o wide
kubectl get pods -n shop -w

# Xem cấu hình, trạng thái probe và event
kubectl describe pod <pod-name> -n shop
kubectl get events -n shop --sort-by=.lastTimestamp

# Đọc log container hiện tại và lần chạy trước
kubectl logs <pod-name> -n shop -c catalog
kubectl logs <pod-name> -n shop -c catalog --previous

# Kiểm tra endpoint mà Service có thể sử dụng
kubectl get endpointslices -n shop -l kubernetes.io/service-name=catalog
kubectl describe service catalog -n shop
~~~

Một số dấu hiệu phổ biến:

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Startup probe failed | Ứng dụng khởi động chậm, endpoint sai hoặc bước init chưa hoàn tất | Xem log khởi động, xác minh endpoint và ngân sách startup |
| Liveness probe failed rồi restart | Tiến trình treo, endpoint không phản hồi, timeout quá ngắn hoặc dependency bị đưa nhầm vào liveness | Kiểm tra log, tài nguyên, health handler và ngữ nghĩa liveness |
| Pod Running nhưng 0/1 Ready | Readiness thất bại, dependency chưa sẵn sàng hoặc cấu hình endpoint sai | Kiểm tra event, readiness endpoint và trạng thái dependency |
| CrashLoopBackOff | Container liên tục thoát hoặc bị liveness/startup kết thúc | Xem log --previous, exit code, probe và cấu hình |
| Pod Ready nhưng request vẫn lỗi | Probe chưa kiểm tra đủ điều kiện phục vụ hoặc lỗi nằm ở Service/network/app | Kiểm tra EndpointSlice, Service, NetworkPolicy và kiểm thử request thực tế |
| Probe timeout không ổn định | Endpoint quá tải, CPU bị throttling, timeout quá thấp hoặc node chịu áp lực | Đối chiếu metric CPU/memory, latency và tải của health handler |

Không nên chỉ tăng **failureThreshold** khi probe thất bại. Trước tiên hãy xác định endpoint có phản ánh đúng tình trạng cần đo không, có bị nghẽn bởi tác vụ nặng không, và các tham số có phù hợp với thời gian phản hồi bình thường không.

## Phân biệt health probe với giám sát dịch vụ đầu cuối

Probe của kubelet chủ yếu trả lời câu hỏi về container và Pod tại node. Nó không chứng minh người dùng từ bên ngoài cluster có thể truy cập ứng dụng, DNS hoạt động trên mọi node, database xử lý đúng giao dịch hoặc toàn bộ chuỗi dịch vụ không có lỗi.

Một hệ thống production thường cần nhiều lớp quan sát:

- **Container probe:** startup, liveness và readiness để kubelet quản lý vòng đời container và trạng thái nhận traffic.
- **Service-level monitoring:** kiểm tra tỷ lệ lỗi, latency, số request, queue depth và khả năng xử lý của ứng dụng.
- **Synthetic/end-to-end check:** tạo yêu cầu thử từ góc nhìn client hoặc bên ngoài cluster để kiểm tra DNS, gateway, xác thực và luồng nghiệp vụ.
- **Dependency monitoring:** theo dõi database, cache, broker, storage và dịch vụ bên ngoài.

Không nên thay thế kiểm tra đầu cuối bằng probe nội bộ. Cả hai loại kiểm tra cung cấp tín hiệu khác nhau và cần được đối chiếu khi điều tra sự cố.

## Nguyên tắc lựa chọn và vận hành probe

- Dùng startup probe cho ứng dụng có thời gian khởi động dài hoặc dao động.
- Dùng liveness để phát hiện trạng thái tiến trình mà restart có khả năng khắc phục.
- Dùng readiness để quyết định Pod có thể nhận traffic hay cần tạm rút khỏi Service.
- Không đưa mọi dependency bên ngoài vào liveness; tránh tạo vòng lặp restart khi dịch vụ phụ thuộc gặp sự cố.
- Chọn HTTP, TCP, exec hoặc gRPC theo khả năng kiểm tra thực tế của ứng dụng.
- Điều chỉnh period, timeout và threshold theo latency bình thường cùng thời gian phục hồi.
- Kiểm tra EndpointSlice khi Pod Running nhưng không nhận traffic.
- Kết hợp probe với graceful shutdown, rollout strategy và giám sát end-to-end.
- Kiểm thử hành vi khi khởi động chậm, mất dependency, quá tải và tiến trình bị treo trước khi đưa vào production.

Startup probe xác nhận ứng dụng đã hoàn tất khởi tạo; liveness probe giúp kubelet nhận biết khi nào cần khởi động lại container; readiness probe kiểm soát việc Pod có được đưa vào phục vụ hay không. Phân định đúng ba mục đích này giúp workload phục hồi có kiểm soát, rollout ổn định và tránh restart hoặc loại traffic không cần thiết trong cluster Kubernetes.
