# Ngăn probe gây vòng lặp khởi động lại khi dịch vụ phụ thuộc gặp lỗi

Một API đang chạy trên Kubernetes phụ thuộc cơ sở dữ liệu, dịch vụ xác thực hoặc một message broker. Khi một hệ thống phụ thuộc gặp sự cố, API vẫn có thể nhận HTTP request và xử lý một số chức năng. Nhưng nếu endpoint **livenessProbe** của API luôn gọi tới database và trả lỗi mỗi khi database mất kết nối, kubelet có thể liên tục **khởi động lại container**. Nhiều Pod cùng làm như vậy sẽ tạo tải kết nối lớn khi database phục hồi, khiến sự cố kéo dài và lan rộng.

Giải pháp là thiết kế đúng ý nghĩa của ba loại probe: **startup** để xác định ứng dụng đã khởi động xong, **liveness** để xác định container có cần được khởi động lại vì lỗi nội tại không thể tự phục hồi, và **readiness** để xác định Pod có nên nhận lưu lượng mới hay không. Một probe không nên biến lỗi tạm thời của dịch vụ phụ thuộc thành tín hiệu “tiến trình này cần chết”.

Bài học thuộc chương **Sức khỏe và vòng đời** trong module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, gắn với triển khai, cập nhật, giám sát và khắc phục sự cố workload Kubernetes. Kiến thức này liên quan trực tiếp đến Pod, Deployment, Service, networking, scheduling, lưu trữ, RBAC và autoscaling theo nguyên tắc **desired state** và vận hành an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt liveness, readiness và startup probe theo **quyết định mà kubelet thực hiện** khi probe thất bại.
- Giải thích vì sao liveness phụ thuộc database, Redis, Kafka hoặc một API bên ngoài có thể gây **restart loop** và sự cố dây chuyền.
- Thiết kế endpoint **/livez**, **/readyz**, **/startupz** với phạm vi kiểm tra phù hợp, có timeout và chi phí thấp.
- Cấu hình các tham số **initialDelaySeconds**, **periodSeconds**, **timeoutSeconds**, **failureThreshold**, **successThreshold** và startupProbe một cách có chủ đích.
- Phân biệt **container restart**, **Pod Ready=False**, **Pod phase** và **Pod bị controller thay thế**.
- Dùng kubectl để theo dõi restartCount, Pod conditions, EndpointSlice, events và logs; từ đó tách lỗi probe với OOMKilled, lỗi ứng dụng hoặc sự cố node.
- Thực hành mô phỏng dependency tạm thời lỗi: Pod ngừng nhận traffic thông qua readiness nhưng **restartCount không tăng** vì liveness vẫn đúng.

## 2. Probe là tín hiệu để kubelet quyết định hành động

**Kubelet** trên node thực hiện các container probes theo cấu hình trong Pod spec. Probe thường truy cập ứng dụng trong container qua **HTTP**, **TCP socket**, **exec** hoặc **gRPC**. Nó không phải một cơ chế tổng quát để kiểm tra mọi hệ thống liên quan tới dịch vụ.

| Probe | Câu hỏi cần trả lời | Nếu thất bại đủ ngưỡng | Mục tiêu |
| --- | --- | --- | --- |
| **livenessProbe** | Tiến trình/container có còn hoạt động đúng ở mức cần thiết, hay đã kẹt không thể tự phục hồi? | Kubelet **khởi động lại container** theo cơ chế restart tương ứng | Phục hồi lỗi nội tại cần restart |
| **readinessProbe** | Pod này có đủ điều kiện nhận lưu lượng mới ngay lúc này không? | Container **không bị restart vì readiness**; trạng thái Ready chuyển false và endpoint thường không được dùng cho traffic Service thông thường | Điều tiết lưu lượng/availability |
| **startupProbe** | Ứng dụng đã hoàn tất giai đoạn khởi động ban đầu chưa? | Nếu thất bại liên tiếp đến ngưỡng, kubelet **khởi động lại container** | Cho phép startup chậm có giới hạn mà không bị liveness làm gián đoạn |

Khi **startupProbe** được cấu hình, kubelet đợi nó thành công trước khi thực thi liveness/readiness probes. Sau đó các probe còn lại hoạt động theo cấu hình riêng. Startup probe bảo vệ quá trình khởi động chậm; nó **không nên bị dùng làm kiểm tra thường xuyên của database**.

~~~mermaid
flowchart TD
    A["Container được tạo và bắt đầu chạy"] --> B{"Có startupProbe?"}
    B -->|Có| C{"Startup probe đã thành công?"}
    C -->|Chưa, chưa vượt ngưỡng| C
    C -->|Thất bại tới ngưỡng| R["Kubelet khởi động lại container"]
    C -->|Đã thành công| D["Liveness và readiness hoạt động"]
    B -->|Không| D
    D --> L{"Liveness thất bại đủ ngưỡng?"}
    L -->|Có| R
    L -->|Không| N{"Readiness thành công?"}
    N -->|Có| Y["Container có thể Ready"]
    N -->|Không| Z["Container NotReady; không restart chỉ vì readiness"]
~~~

Sơ đồ minh họa quyết định của probe. **Pod Ready** còn phụ thuộc điều kiện của các container khác, readiness gates nếu có, và tình trạng Pod; một lần HTTP 200 của một container không đủ để khẳng định toàn bộ Pod sẵn sàng.

### 2.1. Trạng thái nào thay đổi khi probe lỗi?

- **Readiness thất bại:** trạng thái **ContainersReady** và **Ready** có thể chuyển false; Service/EndpointSlice phản ánh endpoint không sẵn sàng theo cơ chế phù hợp. Kubelet không restart container vì kết quả readiness.
- **Liveness thất bại:** kubelet yêu cầu dừng rồi restart container theo Pod restartPolicy; **containerID**, **restartCount** có thể thay đổi, nhưng **Pod UID thường giữ nguyên**.
- **Startup thất bại đến ngưỡng:** kubelet xử lý restart container theo policy. Sau khi restart, startup lại được kiểm tra.
- **Ứng dụng tự thoát hoặc bị OOMKilled:** container có thể được restart dù không có livenessProbe; cần xem **Last State**, exit code và reason để phân biệt.

**CrashLoopBackOff** thường là trạng thái chờ/backoff trong việc khởi động lại container liên tục; nó **không phải** một Pod phase độc lập. Pod có thể ở phase Running trong khi một container chưa Ready hoặc đang chờ restart.

## 3. Phản ví dụ: liveness phụ thuộc database gây vòng lặp restart

Giả sử một API có endpoint:

~~~text
GET /health
  1. Kiểm tra HTTP server còn hoạt động
  2. SELECT 1 từ PostgreSQL
  3. PING Redis
  4. Gọi API xác thực ngoài
  => Nếu một bước lỗi, trả HTTP 503
~~~

Và Pod cấu hình:

~~~yaml
livenessProbe:
  httpGet:
    path: /health
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 1
  failureThreshold: 3
~~~

Khi PostgreSQL mất kết nối:

1. Endpoint **/health** trả 503 dù tiến trình API vẫn đang chạy và có thể tự reconnect.
2. Sau số lần thất bại liên tiếp đạt ngưỡng, kubelet xem container không còn live và khởi động lại nó.
3. API phải startup, tạo connection pool và tải cấu hình lại; thời gian này làm giảm khả năng phục vụ.
4. Nếu nhiều Pod cùng cấu hình, chúng có thể restart cùng lúc; khi PostgreSQL phục hồi, lượng kết nối khởi tạo dồn dập làm sự cố nặng thêm.
5. Restart tiếp tục diễn ra nếu dependency vẫn lỗi hoặc quá tải; theo dõi thấy restartCount tăng, trạng thái container chờ/backoff và Service thiếu endpoint Ready.

~~~mermaid
flowchart LR
    DB["Database tạm thời lỗi"] --> H["Liveness kiểm tra DB trả 503"]
    H --> K["Kubelet restart API container"]
    K --> S["API startup và tạo lại connection pool"]
    S --> P["Tải tăng, latency tăng"]
    P --> DB
~~~

**Nguyên nhân gốc** là ghép lỗi của dependency có thể phục hồi vào quyết định restart tiến trình API. Kubernetes thực hiện đúng cấu hình được khai báo; probe đã phản ánh sai ý định vận hành.

Cách thay đổi hướng xử lý: khi database tạm thời mất kết nối, ứng dụng cần **retry có backoff**, timeout, circuit breaker hoặc trả lỗi phù hợp theo chức năng. Chỉ đánh dấu **readiness=false** nếu bản thân Pod không thể phục vụ **loại request đang nhận** một cách chấp nhận được; không nên khiến **liveness** thất bại chỉ vì database lỗi.

## 4. Thiết kế ba endpoint theo ba trách nhiệm riêng

Một mô hình thường hiệu quả:

~~~text
/livez     -> HTTP 200 khi tiến trình còn hoạt động và có thể tự phục hồi
/readyz    -> HTTP 200 khi Pod đủ điều kiện nhận request mới
/startupz  -> HTTP 200 khi khởi tạo tối thiểu đã hoàn tất
~~~

### 4.1. Liveness: kiểm tra điều kiện nội tại

Liveness nên phản ánh lỗi mà **restart container có khả năng sửa được**, chẳng hạn một event loop hoặc thành phần nội bộ bị kẹt, không còn khả năng xử lý. Nếu process chết hẳn, kubelet có thể phát hiện container kết thúc mà không nhất thiết cần liveness probe.

**Không nên** khiến liveness phụ thuộc trực tiếp vào:

- PostgreSQL, MySQL, Redis hoặc broker ở xa.
- DNS công cộng, Internet hoặc API bên thứ ba.
- Khả năng xác thực một request nghiệp vụ end-to-end.
- Thời gian truy vấn nặng, full table scan, kiểm tra tất cả microservice.
- Một workload khác có thể bị rollout, scale hoặc tạm thời không Ready.

Liveness cần phản hồi **nhanh, ít tài nguyên, tránh tạo thêm tải**. Nó nên kiểm tra trạng thái nội bộ đủ tin cậy để phân biệt “ứng dụng cần restart” với “ứng dụng đang chờ dependency phục hồi”. Nếu không có tín hiệu chắc chắn rằng restart sửa được lỗi, có thể **không cấu hình livenessProbe** ở giai đoạn đầu và dựa trên cơ chế process exit/restartPolicy, rồi bổ sung sau khi đã đo thực tế.

### 4.2. Readiness: khả năng nhận traffic mới

Readiness phù hợp để loại Pod khỏi pool phục vụ khi:

- Ứng dụng chưa tải xong cấu hình hoặc warmup cache cần thiết.
- Pod đang quá tải và cần backpressure trong một khoảng ngắn.
- Ứng dụng đang draining để chuẩn bị dừng.
- Dependency **thật sự thiết yếu** để trả lời phần lớn request mà Service đang đưa tới Pod và chưa có phương án suy giảm có kiểm soát.

Tuy nhiên, không phải **mọi** sự cố dependency đều phải làm readiness false. Nếu một API vẫn phục vụ được dữ liệu cache, chức năng read-only hoặc các endpoint không cần dependency, việc đánh dấu mọi Pod NotReady khi một dịch vụ dùng chung lỗi có thể khiến Service không còn endpoint phục vụ **bất kỳ** request nào.

| Tình huống | Liveness | Readiness | Lý do |
| --- | --- | --- | --- |
| Database tạm thời mất, API có retry và vẫn phục vụ một số chức năng | Pass | Tùy chính sách phục vụ và mức suy giảm chấp nhận được | Restart API không sửa database |
| Mọi request chính đều cần database, không thể phục vụ | Pass | Có thể Fail | Dừng nhận traffic không đáp ứng được, chờ phục hồi |
| Một tính năng phụ như email notification lỗi | Pass | Thường Pass nếu API chính còn phục vụ | Không nên loại toàn bộ API vì phụ thuộc không thiết yếu |
| Ứng dụng đang khởi động, chưa tải xong cấu hình | Pass hoặc chưa xét khi có startupProbe | Fail | Chưa nhận traffic |
| Tiến trình bị kẹt không thể phục hồi, liveness kiểm tra được | Fail | Thường Fail | Restart có thể giúp phục hồi |
| CPU bị spike khiến /readyz phản hồi chậm | Cần tránh false negative | Có thể Fail tạm thời | Điều chỉnh tải và probe threshold phù hợp |

Readiness chỉ điều tiết **lưu lượng được định tuyến theo cơ chế readiness**; nó không ngăn mọi loại kết nối tới Pod, không làm dừng process, và không đảm bảo tác vụ chạy nền của Pod ngừng hoạt động. Với Service đặc biệt như **publishNotReadyAddresses**, hoặc cơ chế routing ngoài Kubernetes thông thường, cách xử lý endpoint không Ready có thể khác và phải kiểm tra riêng.

### 4.3. Startup: dành thời gian khởi động hợp lý

Một ứng dụng Java có thể mất vài chục giây để tải class, khởi động runtime và warmup. Nếu liveness bắt đầu kiểm tra quá sớm, kubelet restart nó trước khi startup xong. Sử dụng startupProbe:

~~~yaml
startupProbe:
  httpGet:
    path: /startupz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 24
~~~

Cấu hình này có **khoảng ngân sách khởi động xấp xỉ 24 × 5 = 120 giây**, chưa tính chính xác độ trễ, timeout và nhịp scheduling. Khi startupProbe thành công, liveness/readiness bắt đầu hoạt động bình thường.

**Không dùng startupProbe như công cụ “chờ database sống mãi mãi”.** Nếu startup phụ thuộc chặt vào database, phải thiết kế retry có giới hạn hoặc khả năng khởi tạo lại độc lập. Tăng startup window vô hạn sẽ che các lỗi startup thật và có thể giữ rollout chưa hoàn thành rất lâu.

## 5. Cấu hình probe và cách chọn ngưỡng

Ví dụ dành cho một HTTP API đang hoạt động trên cổng 8080:

~~~yaml
ports:
  - name: http
    containerPort: 8080
startupProbe:
  httpGet:
    path: /startupz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 24
livenessProbe:
  httpGet:
    path: /livez
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
readinessProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
  successThreshold: 2
~~~

Đây là **đoạn bên trong container spec**, không phải manifest Pod hoàn chỉnh.

| Trường | Ý nghĩa | Cách suy nghĩ khi chọn |
| --- | --- | --- |
| **initialDelaySeconds** | Thời gian đợi trước khi bắt đầu probe tương ứng | Có ích cho startup đơn giản; startupProbe linh hoạt hơn với thời gian khởi động biến động |
| **periodSeconds** | Khoảng chu kỳ kiểm tra dự kiến | Không quá dày đến mức tạo tải; cân bằng tốc độ phát hiện và chi phí |
| **timeoutSeconds** | Thời gian tối đa cho một lần probe | Phù hợp latency bình thường và biến động; tránh 1 giây mặc định quá ngắn nếu ứng dụng dễ bận |
| **failureThreshold** | Số lần fail liên tiếp trước khi quyết định fail | Liveness nên có đủ độ chịu lỗi thoáng qua |
| **successThreshold** | Số lần success liên tiếp để được xem là thành công trở lại | Có thể lớn hơn 1 với readiness để hạn chế flapping; với liveness/startup phải là 1 |
| **terminationGracePeriodSeconds** | Thời gian xử lý graceful termination trên Pod hoặc một số probe được hỗ trợ | Ảnh hưởng quá trình dừng container khi bị yêu cầu restart; không biến readiness thành restart |

Các giá trị mặc định và quy tắc tối thiểu được API kiểm tra. Tính năng và field áp dụng ở cấp probe có thể phụ thuộc phiên bản Kubernetes; luôn xác minh với API server hiện hành.

### 5.1. Ước lượng thời gian phát hiện

Nếu liveness có:

~~~yaml
periodSeconds: 10
timeoutSeconds: 2
failureThreshold: 3
~~~

Kubelet thường cần **3 lần thất bại liên tiếp**. Có thể ước lượng thô theo vài chu kỳ, nhưng không khẳng định chính xác “sẽ restart sau 30 giây”: thời điểm lỗi xuất hiện so với chu kỳ probe, thời gian timeout, tải node và tiến trình kubelet đều ảnh hưởng.

Một **timeoutSeconds** quá nhỏ cộng với CPU throttling hoặc GC pause có thể tạo false positive; nhiều Pod restart cùng lúc còn làm áp lực CPU/node tăng. Mục tiêu là độ nhạy đủ phát hiện deadlock nhưng không giết ứng dụng do những chậm trễ vô hại.

### 5.2. Hysteresis với readiness

**successThreshold: 2** yêu cầu hai lần thành công liên tiếp để chuyển về trạng thái sẵn sàng sau khi failure; điều này giúp giảm dao động Ready/NotReady khi dependency chập chờn. Tuy nhiên, nó cũng kéo dài thời gian Pod quay lại nhận traffic. Nên đo tần suất thay đổi trạng thái, SLO và latency phục hồi thay vì tự động đặt successThreshold rất lớn.

Liveness dùng cơ chế khác: **failureThreshold** đủ cao để tránh restart sai. Không nên dựa vào readiness để restart một process bị deadlock; readiness chỉ điều tiết traffic.

## 6. Khi probe thực hiện HTTP, TCP, exec hoặc gRPC

| Cơ chế | Khi nào phù hợp | Rủi ro chính |
| --- | --- | --- |
| **httpGet** | Ứng dụng có HTTP health endpoints rõ ràng | Endpoint kiểm tra sai dependency, redirect bất ngờ, timeout |
| **tcpSocket** | Chỉ cần biết có kết nối TCP được tới port | TCP accept thành công chưa chứng minh ứng dụng xử lý request đúng |
| **exec** | Ứng dụng không có endpoint, cần kiểm tra nội bộ đơn giản | Spawn process định kỳ có overhead; script có thể block, thiếu binary |
| **grpc** | Ứng dụng triển khai gRPC Health Checking Protocol | Phải cấu hình đúng cổng/health service và phiên bản hỗ trợ; không thay bằng request gRPC tùy ý |

Với HTTP probe, status code **200–399** được xem là thành công; 400 trở lên là thất bại. Probe theo endpoint ứng dụng **không cần đi qua Service**: kubelet thường truy cập Pod IP và cổng được khai báo, nên không đặt liveness phụ thuộc DNS Service hoặc network load balancer nếu mục tiêu là đo sức khỏe nội tại container.

TCP probe chỉ kiểm tra khả năng mở kết nối, không biết dữ liệu ứng dụng có đúng. Exec probe có thể tốn tài nguyên đáng kể nếu cứ mỗi vài giây tạo shell, gọi curl và truy vấn nhiều dịch vụ. gRPC probe cần triển khai giao thức health check tương ứng, không đủ chỉ có một RPC endpoint bất kỳ.

**Không đặt auth phức tạp hoặc gọi hệ thống nhận dạng ngoài vào /livez.** Health endpoints nên giới hạn cách truy cập ở phạm vi nội bộ theo mô hình mạng/bảo mật của hệ thống, dùng endpoint đơn giản và không trả thông tin nhạy cảm.

## 7. Khi dependency lỗi, chọn tín hiệu nào?

Hãy xác định khả năng phục vụ từ góc nhìn **hành vi của Pod** và **vai trò của dependency**.

### 7.1. Database là dependency bắt buộc

Nếu API phải truy vấn database cho gần như mọi request và không có fallback, khi DB mất kết nối:

- **/livez** vẫn trả OK nếu API runtime còn hoạt động và có thể kết nối lại.
- **/readyz** có thể trả 503 nếu API không đáp ứng dịch vụ chính.
- Ứng dụng cần retry với backoff, connection pool và circuit breaker để phục hồi.
- Kubelet không restart vì readiness, nhưng EndpointSlice/Service có thể tạm thời không định tuyến traffic tới Pod đó.
- Nếu tất cả Pod cùng NotReady, Service có thể không có endpoint Ready: phải chấp nhận đây là biểu hiện mất dịch vụ có chủ đích, hoặc thiết kế thêm chế độ fallback thay vì cố giữ trạng thái Ready giả.

### 7.2. Dependency không bắt buộc

Nếu hệ thống gửi email, thống kê phụ hoặc ghi nhật ký sang dịch vụ ngoài:

- Không dùng lỗi dependency phụ để fail liveness.
- Readiness vẫn có thể pass khi luồng API chính còn xử lý được.
- Thất bại được phản ánh qua metrics, logs, tracing, hàng đợi retry hoặc trạng thái chức năng.
- Đặt timeout và bulkhead để một dependency chậm không chiếm hết thread/connection của API.

### 7.3. Nhiều API được phục vụ bởi cùng một Pod

Một /readyz duy nhất chỉ biểu diễn trạng thái Pod cho Service routing, khó diễn tả rằng API **/reports** hỏng nhưng **/catalog** còn tốt. Có thể cần:

- Tách những chức năng có khả năng phục vụ khác nhau thành Deployment/Service độc lập.
- Dùng degraded mode, cache fallback hoặc response đặc thù theo API.
- Giữ readiness true nếu phần lớn request qua Service vẫn đáp ứng SLO, đồng thời báo lỗi riêng cho chức năng hỏng.
- Định nghĩa rõ mức độ nghiêm trọng thay vì hỏi mọi dependency “có hoạt động không”.

**Readiness không phải một bài kiểm tra end-to-end toàn hệ thống.** Nếu tất cả Pod cùng probe một dependency chung quá thường xuyên, chính health check có thể làm dependency quá tải.

## 8. Tránh thác lỗi: retry, backoff, circuit breaker và giới hạn tải

Chỉnh probe là điều kiện quan trọng, nhưng chưa đủ để ngăn lỗi dây chuyền. Khi dependency lỗi:

1. **Timeout:** đặt giới hạn thời gian cho kết nối/truy vấn; tránh request treo vô hạn.
2. **Retry có backoff và jitter:** không cho mọi Pod truy vấn lại cùng lúc; tránh retry dồn dập.
3. **Circuit breaker:** ngừng gọi dependency đang lỗi trong khoảng thời gian phù hợp rồi thử phục hồi có kiểm soát.
4. **Bulkhead/concurrency limit:** tách pool thread/connection của các tính năng để một dependency không làm nghẽn toàn bộ API.
5. **Cache/fallback:** nếu sản phẩm cho phép, trả dữ liệu cuối cùng hợp lệ hoặc trạng thái degraded rõ ràng.
6. **Health endpoint chi phí thấp:** dùng tín hiệu lỗi đã thu thập trong quá trình phục vụ, tránh health check tự tạo thêm hàng trăm request tới DB.

~~~mermaid
flowchart TD
    A["Dependency xảy ra sự cố"] --> B["Ứng dụng xử lý timeout + circuit breaker"]
    B --> C{"Pod còn phục vụ chức năng chính?"}
    C -->|Có / suy giảm chấp nhận được| R["Readiness có thể giữ True"]
    C -->|Không| NR["Readiness False; ngừng nhận traffic thường"]
    R --> L["Liveness True vì process còn phục hồi được"]
    NR --> L
    L --> W["Retry có backoff, dependency phục hồi"]
    W --> S["Ứng dụng hồi phục; readiness xét lại"]
~~~

Liveness chỉ nên fail khi có một tín hiệu **lỗi nội tại mà restart dự kiến giải quyết**, chẳng hạn event loop thực sự ngừng tiến triển. Không nên “đẩy” mọi loại lỗi dependency sang liveness vì nó là nút reset mạnh nhất.

### 8.1. Dùng cached dependency health có trách nhiệm

Nếu readiness thật sự phải phản ánh database, không nên mỗi lần kubelet ping lại thực hiện nhiều truy vấn. Có thể sử dụng:

- Trạng thái connection pool hoặc health signal được cập nhật bởi worker nội bộ.
- Một probe nhẹ có timeout chặt, tần suất hợp lý.
- Cache ngắn hạn với cơ chế giới hạn truy vấn khi xảy ra lỗi.
- Threshold/hysteresis để tránh readiness flapping.

Tuy nhiên, cache quá lâu làm readiness phản ánh dữ liệu cũ. Phải cân bằng giữa **tính mới của tín hiệu**, **tốc độ loại/nhận lại traffic** và **tải lên dependency**. Xác định rõ chính sách khi kết quả kiểm tra cũ đã hết hạn.

## 9. Vì sao startupProbe có thể cứu liveness nhưng không sửa lỗi dependency?

Một ứng dụng cần 90 giây để tạo index ban đầu hoặc warmup JVM. Nếu liveness chạy sau 5 giây và timeout ngắn, kubelet liên tục restart trước khi khởi tạo xong. **startupProbe** cung cấp giai đoạn đầu đủ dài để ứng dụng tiến tới trạng thái khởi động.

Nhưng nếu **database không hoạt động trong 30 phút**, tăng startupProbe lên 30 phút chỉ trì hoãn quyết định restart, không giúp database phục hồi. Nếu ứng dụng có thể startup không cần DB rồi reconnect, nên để startup phản ánh khả năng tiến trình khởi tạo, còn readiness phản ánh khả năng phục vụ theo chính sách.

| Dấu hiệu | Điều chỉnh phù hợp |
| --- | --- |
| Ứng dụng startup chậm nhưng ổn định | Dùng startupProbe với ngưỡng hợp lý |
| Application process bị deadlock sau khi chạy | Liveness kiểm tra tiến triển nội tại đáng tin cậy |
| Database lỗi tạm thời | Retry/backoff/circuit breaker, readiness tùy nhu cầu |
| Pod chưa warmup để nhận request | Readiness fail cho đến khi warmup hoàn tất |
| Liveness timeout khi CPU bị throttling | Xem tài nguyên, chi phí probe và timeout; tránh chỉ tăng ngưỡng mù quáng |
| Chỉ 1/5 chức năng mất do dịch vụ phụ | Cân nhắc degraded mode, metric riêng, không mặc định NotReady |

## 10. Lab: dependency lỗi làm readiness fail nhưng container không restart

Lab tự chứa sử dụng **Python HTTP server** để mô phỏng API. File **/tmp/dependency-down** là công tắc giả lập sự cố dependency; khi file tồn tại, **/readyz** trả 503, còn **/livez** luôn trả 200. Đây là **mô hình kiểm chứng hành vi probe**, không phải health logic production.

**Điều kiện:** cluster thử nghiệm, kubectl đã cấu hình, có quyền tạo namespace/Deployment/Service hoặc namespace lab được cấp. Cần pull được image demo **python:3.12-slim**. Không làm thí nghiệm trên workload production.

### Bước 1 — Xác nhận context và tạo namespace

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace probe-lab
kubectl auth can-i create deployments -n probe-lab
kubectl auth can-i create services -n probe-lab
~~~

Nếu namespace **probe-lab** đã tồn tại, chỉ dùng nếu được phân bổ riêng cho bài tập. Nếu không có quyền tạo, sử dụng namespace lab được cấp và chỉnh mọi **metadata.namespace** cùng lệnh **-n** tương ứng.

### Bước 2 — Lưu manifest lab

Lưu nội dung sau thành **probe-demo.yaml**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: probe-demo
  namespace: probe-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: probe-demo
  template:
    metadata:
      labels:
        app.kubernetes.io/name: probe-demo
    spec:
      terminationGracePeriodSeconds: 20
      containers:
        - name: demo
          image: python:3.12-slim
          command: ["python", "-u", "-c"]
          args:
            - |
              from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
              from pathlib import Path

              marker = Path("/tmp/dependency-down")

              class Handler(BaseHTTPRequestHandler):
                  def do_GET(self):
                      if self.path == "/livez":
                          status = 200
                      elif self.path == "/readyz":
                          status = 503 if marker.exists() else 200
                      else:
                          status = 404
                      self.send_response(status)
                      self.send_header("Content-Type", "text/plain")
                      self.end_headers()
                      self.wfile.write(b"ok\n" if status == 200 else b"unavailable\n")

                  def log_message(self, format, *args):
                      pass

              ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
            successThreshold: 2
          resources:
            requests:
              cpu: 25m
              memory: 64Mi
            limits:
              memory: 256Mi
          volumeMounts:
            - name: runtime-state
              mountPath: /tmp
      volumes:
        - name: runtime-state
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: probe-demo
  namespace: probe-lab
spec:
  selector:
    app.kubernetes.io/name: probe-demo
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

Trong lab:

- **startupProbe** đợi HTTP server sẵn sàng nhận request ban đầu.
- **livenessProbe** chỉ hỏi **/livez**, không phụ thuộc cờ lỗi mô phỏng.
- **readinessProbe** hỏi **/readyz**; khi marker tồn tại thì nhận 503.
- Container lưu marker trong **emptyDir**. Bài lab không cần database thật, tránh làm gián đoạn dịch vụ khác.
- Service được dùng để quan sát EndpointSlice và kết quả readiness.

### Bước 3 — Kiểm tra và tạo tài nguyên

~~~bash
kubectl apply --dry-run=server -f probe-demo.yaml
kubectl apply -f probe-demo.yaml
kubectl -n probe-lab rollout status deployment/probe-demo --timeout=120s
kubectl -n probe-lab get pods -l 'app.kubernetes.io/name=probe-demo' -o wide
~~~

**--dry-run=server** có thể kiểm tra schema, RBAC và admission mà không lưu object; nó không chạy tiến trình Python hoặc kiểm tra HTTP thực tế. Khi triển khai xong, trạng thái container và Pod Ready phản ánh kết quả probe theo thời gian.

### Bước 4 — Ghi nhận UID và số lần restart ban đầu

~~~bash
kubectl -n probe-lab get pods -l 'app.kubernetes.io/name=probe-demo' \
  -o jsonpath='{range .items[*]}{.metadata.name}{" UID="}{.metadata.uid}{" RESTARTS="}{.status.containerStatuses[0].restartCount}{"\n"}{end}'

kubectl -n probe-lab get endpointslices \
  -l 'kubernetes.io/service-name=probe-demo' \
  -o yaml
~~~

Ghi nhận **UID**, **restartCount**, Pod Ready và **EndpointSlice conditions.ready**. Với một replica vừa khởi động, restartCount dự kiến bằng **0** nếu không có lỗi khác. Nếu nó đã lớn hơn 0, phải xem Events và Last State trước khi tiếp tục.

### Bước 5 — Mô phỏng dependency gặp lỗi

Chạy lệnh sau để tạo marker trong container:

~~~bash
kubectl -n probe-lab exec deployment/probe-demo -- touch /tmp/dependency-down
~~~

Sau vài chu kỳ readinessProbe, kiểm tra:

~~~bash
kubectl -n probe-lab get pods -l 'app.kubernetes.io/name=probe-demo'
kubectl -n probe-lab describe deployment probe-demo
kubectl -n probe-lab get endpointslices \
  -l 'kubernetes.io/service-name=probe-demo' \
  -o yaml
kubectl -n probe-lab get events --sort-by=.metadata.creationTimestamp
~~~

Kết quả kỳ vọng khi dependency giả lập lỗi:

- **readinessProbe** gặp HTTP 503 và Pod sẽ **NotReady** khi đạt failureThreshold.
- **EndpointSlice** có thể vẫn liệt kê endpoint với điều kiện **ready=false**; traffic Service thông thường không dùng endpoint NotReady.
- **livenessProbe** vẫn thành công vì **/livez** trả 200; kubelet **không restart container vì readiness failure**.
- **UID của Pod giữ nguyên** và **restartCount không tăng do lỗi mô phỏng**, trừ khi có lỗi độc lập.

Có thể xác minh lại số lần restart:

~~~bash
kubectl -n probe-lab get pods -l 'app.kubernetes.io/name=probe-demo' \
  -o jsonpath='{range .items[*]}{.metadata.name}{" RESTARTS="}{.status.containerStatuses[0].restartCount}{"\n"}{end}'
~~~

Nếu thấy số lần restart tăng, kiểm tra **describe pod**, **Last State** và events để xác định có OOM, liveness thật sự lỗi, container crash hoặc quá trình thay Pod nào khác không. Không tự quy mọi restart cho marker.

### Bước 6 — Mô phỏng dependency phục hồi

~~~bash
kubectl -n probe-lab exec deployment/probe-demo -- rm -f /tmp/dependency-down
kubectl -n probe-lab wait --for=condition=Ready pod \
  -l 'app.kubernetes.io/name=probe-demo' --timeout=120s
kubectl -n probe-lab get endpointslices \
  -l 'kubernetes.io/service-name=probe-demo' -o yaml
~~~

Readiness cần đủ lần success liên tiếp theo cấu hình. Sau đó Pod quay lại Ready và endpoint trở thành ứng viên nhận traffic. **Pod vẫn là cùng object với UID ban đầu**; đây là phục hồi trạng thái sẵn sàng, không phải rollout tạo Pod mới.

### Bước 7 — Dọn lab

~~~bash
kubectl -n probe-lab delete -f probe-demo.yaml
~~~

Chỉ xóa namespace **probe-lab** nếu bạn tạo riêng cho bài này và đã xác nhận nó không chứa tài nguyên của người khác.

## 11. Bài toán thực tế: không phải cứ mất database là tất cả Pod phải NotReady

Giả sử có ba Pod API:

~~~text
API Pod A --\
API Pod B ----> PostgreSQL (đang lỗi)
API Pod C --/
~~~

Nếu cả ba Pod có readiness bắt buộc truy vấn PostgreSQL và đều thất bại, Service không có endpoint Ready. Đây có thể là kết quả chấp nhận được nếu API hoàn toàn không thể phục vụ request. Nhưng nếu API còn các chức năng độc lập, mọi Pod NotReady có thể khiến người dùng **mất cả phần chức năng vẫn hoạt động**.

Một quyết định tốt cần trả lời:

1. Request nào qua Service thực sự cần PostgreSQL?
2. Khi PostgreSQL lỗi, ứng dụng có thể trả kết quả cache hoặc trạng thái degraded không?
3. Có cần tách API read-only và API ghi dữ liệu thành Service/Deployment khác nhau không?
4. Có thể dùng per-request timeout và circuit breaker thay vì global readiness=false không?
5. Trạng thái Ready/NotReady dao động liên tục có làm lưu lượng dồn sang một số Pod còn Ready không?
6. Khi PostgreSQL phục hồi, liệu đồng thời nhiều Pod tạo lại connection pool có gây quá tải không?

**Khi chọn readiness=false cho lỗi dependency**, đó là quyết định chính sách điều tiết traffic. **Khi chọn liveness=false**, bạn đang yêu cầu kubelet restart tiến trình. Hai quyết định này không nên dùng chung một endpoint tổng hợp toàn hệ thống.

## 12. Probe và rollout của Deployment

Một Deployment có hai bản sao, sử dụng rolling update với **maxUnavailable: 0**. Nếu phiên bản mới có readinessProbe trỏ sai cổng, Pod mới không Ready; Deployment có thể không đạt available replicas mong muốn, rollout bị chậm hoặc vượt progress deadline. Nhưng liveness không nhất thiết lỗi.

Ví dụ cấu hình Deployment:

~~~yaml
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    spec:
      containers:
        - name: api
          image: registry.example.com/api:1.4.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
~~~

Đây là **đoạn minh họa**, chưa đủ các field của một Deployment hoàn chỉnh. Khi thay **spec.template**, controller tạo Pod mới và chờ điều kiện availability theo chiến lược rollout; liveness failure có thể làm container restart, còn readiness failure làm chậm việc được tính là Available.

Đừng “sửa” rollout chậm bằng cách xóa readinessProbe để làm Pod Ready giả. Hãy xem:

~~~bash
kubectl -n production rollout status deployment/api --timeout=180s
kubectl -n production describe deployment api
kubectl -n production get pods -l app=api -o wide
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Nếu rollout bị chậm do dependency chung, cần quyết định có nên dừng triển khai, rollback hoặc cho ứng dụng chạy degraded mode. **Liveness restart loop** chỉ làm rollout khó phục hồi hơn.

### 12.1. terminationGracePeriodSeconds và shutdown

Khi cần dừng container trong rollout hoặc khi liveness thất bại, ứng dụng có thể cần thời gian ngừng nhận request mới, hoàn tất request đang xử lý và đóng connection. Cấu hình **terminationGracePeriodSeconds** cùng handling của tín hiệu dừng phù hợp với thời gian graceful shutdown thực tế.

**Readiness fail** là cơ chế điều tiết nhận traffic, không phải tín hiệu khởi động lại. **Termination** lại là vòng đời dừng container. Nên thiết kế cả hai để tránh cắt request đột ngột khi Deployment thay Pod.

## 13. Tác động của HPA, node pressure và networking

### 13.1. HPA không giải quyết probe sai

Horizontal Pod Autoscaler (HPA) thay đổi số replicas theo metrics. Nếu tất cả Pod mới đều fail liveness vì chung một database lỗi, tăng replicas có thể làm số Pod restart cùng lúc nhiều hơn. HPA không sửa thiết kế health endpoint hoặc kết nối dependency.

Nếu readiness fail, số endpoint Ready giảm; các Pod còn Ready có thể nhận tải cao hơn, dẫn tới timeout probe và thêm Pod NotReady. Cần cân nhắc tài nguyên requests/limits, concurrency, autoscaling, circuit breaker và scale capacity.

### 13.2. CPU throttling, memory pressure và false positive

Một endpoint **/livez** rất đơn giản vẫn có thể timeout khi tiến trình bị treo do GC pause, CPU throttle nặng hoặc node quá tải. Với một số runtime, đây có thể là dấu hiệu cần tối ưu hoặc tăng tài nguyên, chứ không nhất thiết cần restart ngay.

Kiểm tra cùng lúc:

- **kubectl top pods/nodes** khi metrics server có sẵn.
- CPU requests/limits, memory usage và **OOMKilled**.
- Lịch sử container restart, exit code, lastState và events.
- Latency của health endpoint so với timeoutSeconds.
- Số lần Pod Ready thay đổi, tỷ lệ request 5xx và latency thực tế.

Một liveness failure do timeout chưa đủ để kết luận process deadlock. Hãy kiểm tra resource pressure và sự kiện trước khi tăng hoặc giảm ngưỡng.

### 13.3. NetworkPolicy và Service không phải đường probe bắt buộc

HTTP probe thông thường do kubelet truy cập vào **Pod IP + port**, không phải gọi đường DNS của Service rồi chuyển qua endpoint khác. Nếu cấu hình /livez tự gọi DNS Service của chính ứng dụng hoặc một Service phụ thuộc, bạn đã đưa lỗi networking/dependency vào quyết định restart.

Các chính sách mạng, service mesh, sidecar proxy và plugin có thể ảnh hưởng cách probe hoạt động. Khi sử dụng service mesh, cần kiểm tra cơ chế rewrite/intercept probe của sản phẩm tương ứng và tránh để một proxy chưa sẵn sàng khiến liveness ứng dụng bị đánh giá sai.

## 14. Quan sát và xác định nguyên nhân restart

### 14.1. Đọc restartCount, state và lastState

~~~bash
kubectl -n production get pods -o wide
kubectl -n production describe pod <pod-name>
kubectl -n production get pod <pod-name> -o yaml
kubectl -n production logs <pod-name> -c api --previous
~~~

Trong YAML/status, chú ý:

~~~yaml
status:
  containerStatuses:
    - name: api
      ready: false
      restartCount: 5
      state:
        waiting:
          reason: CrashLoopBackOff
      lastState:
        terminated:
          reason: Error
          exitCode: 137
~~~

Đây là ví dụ minh họa; **exitCode 137 không tự động chứng minh OOMKilled**. Cần xem **reason**, events, node pressure và logs. Khi container chưa từng chạy trước đó, **--previous** không có log là bình thường.

### 14.2. Phân biệt các dấu hiệu

| Dấu hiệu | Khả năng | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| **Unhealthy: Liveness probe failed** rồi **Killing container** | Kubelet restart vì liveness | Pod Events, thời gian giữa probe failure và restart |
| **Readiness probe failed** nhưng restartCount không tăng | Pod mất readiness, container vẫn sống | Pod conditions, EndpointSlice conditions |
| **Startup probe failed** rồi restart | Startup vượt ngân sách được cho phép | Startup time, command, logs, failureThreshold |
| **OOMKilled** | Container vượt điều kiện memory hoặc bị OOM | lastState.reason, memory limits, node metrics |
| **CrashLoopBackOff** không có liveness failure | App process có thể tự thoát, command lỗi, thiếu config | exit code, logs --previous, events |
| Pod **Pending** | Scheduling, PVC, image pull hoặc resource | describe Pod, scheduler/runtime events; probe chưa phải nguyên nhân |
| Pod Ready nhưng request vẫn lỗi | Probe không phản ánh đường phục vụ hoặc phụ thuộc lỗi | Application metrics, traces, Service/Ingress/network |
| Pod NotReady cùng lúc trên toàn cluster | Shared dependency, config hoặc hạ tầng chung | Timeline, dependency metrics, network health |
| Restart tăng sau giờ rollout | Image mới, probe mới, startup mới, thiếu capacity | Diff Pod template, history và events |

**Pod UID** giúp phân biệt restart container trong cùng Pod với việc controller tạo Pod thay thế. Nếu UID đổi, bạn đang quan sát object Pod mới; nếu UID giữ nguyên nhưng restartCount tăng, đó thường là container restart trong Pod hiện tại.

### 14.3. Theo dõi sự kiện và log theo mốc thời gian

Một quy trình gọn:

1. Xem **kubectl describe pod** và xác định event liveness/readiness/startup hoặc OOM.
2. So timestamps với dashboard database/Redis/broker và các đợt rollout.
3. So Pod UID, restartCount, lastState; xem container có bị thay bằng Pod mới không.
4. Kiểm tra probe path, port, timeout, failureThreshold và thời gian startup.
5. Nếu mọi Pod cùng lỗi, kiểm tra dependency/hạ tầng chung trước khi restart hàng loạt.
6. Thử thay probe trên namespace thử nghiệm, theo dõi Ready, EndpointSlice và request success.

Không dùng **kubectl delete pod** liên tục như cách chữa một hệ thống có liveness sai. Controller tạo Pod mới nhưng cấu hình probe không đổi, vì vậy lỗi sẽ lặp lại.

## 15. Các anti-pattern và cách sửa

| Anti-pattern | Tác hại | Cách thiết kế lại |
| --- | --- | --- |
| **/livez** gọi SELECT 1 tới DB ở mọi lần probe | DB lỗi làm toàn bộ API restart | Liveness kiểm tra tiến trình; dependency xử lý bằng readiness/retry theo chính sách |
| **/livez** gọi API bên thứ ba | Lỗi Internet gây restart cluster-wide | Loại external dependency khỏi liveness |
| Dùng cùng endpoint **/health** tổng hợp cho cả ba probe | Mọi lỗi trở thành restart | Tách startup, liveness, readiness theo hành động |
| timeoutSeconds quá nhỏ so với runtime latency/GC | False positive, restart lúc quá tải | Đo probe latency, chỉnh timeout và tài nguyên |
| periodSeconds rất ngắn, probe làm truy vấn nặng | Tự tăng tải lên app và dependency | Probe nhẹ, cache hợp lý, tần suất đủ dùng |
| Không có startupProbe cho app warmup dài | Restart trước khi app startup xong | Thêm startupProbe với ngân sách có giới hạn |
| Readiness luôn kiểm tra mọi dependency phụ | Mất traffic cả API khi tính năng phụ lỗi | Xác định khả năng phục vụ thực tế hoặc tách Service |
| Readiness luôn true dù Pod không nhận request được | Routing vào backend hỏng | Đánh giá tín hiệu readiness gắn với khả năng phục vụ |
| Force rollout/restart hàng loạt khi DB lỗi | Thêm load khởi động, mất thêm capacity | Cách ly nguyên nhân, retry/backoff, thay probe có kiểm soát |
| Dùng kết quả readiness làm kết luận app process chết | Nhầm health với khả năng phục vụ | Đọc liveness, container state và logs riêng |

## 16. Checklist vận hành trước khi phát hành probe

Trước khi áp dụng thay đổi probe trên workload thực tế, cần trả lời:

1. **Liveness fail có nghĩa restart có khả năng phục hồi không?** Nếu không, bỏ dependency đó khỏi liveness.
2. **Readiness fail có nghĩa Pod không nên nhận traffic mới không?** Xét cả chức năng chính, khả năng degraded và số endpoint còn lại.
3. **Startup window** có bao phủ p95/p99 thời gian khởi động hợp lý không, và có bị che lỗi startup thật không?
4. **Probe có nhanh và ít tốn tài nguyên không?** Có thực hiện truy vấn hàng loạt hoặc gọi nhiều dịch vụ ngoài không?
5. **Failure/success thresholds** có tránh chập chờn do timeout hoặc lỗi mạng thoáng qua không?
6. **Khi dependency lỗi đồng loạt**, nhiều Pod có tạo connection storm/retry storm không?
7. **Pod UID, restartCount, Ready condition và EndpointSlice** có được theo dõi trong dashboard/cảnh báo không?
8. **Nguồn desired state** là GitOps/Helm/Deployment nào? Có controller tự đổi lại probe sau khi bạn patch trực tiếp không?
9. **Readiness có đi cùng chiến lược rollout và termination** để tránh cắt traffic ngoài ý muốn không?
10. **Đã thử lỗi dependency có kiểm soát** trên môi trường không ảnh hưởng người dùng thật chưa?

Để triển khai an toàn, nên sửa **Pod template** trong nguồn quản lý Deployment và kiểm tra diff/dry-run trước khi rollout:

~~~bash
kubectl config current-context
kubectl -n production get deployment api -o yaml
kubectl diff -f deployment.yaml
kubectl apply --dry-run=server -f deployment.yaml
~~~

Sau khi được phê duyệt theo quy trình môi trường, áp dụng thay đổi và quan sát:

~~~bash
kubectl apply -f deployment.yaml
kubectl -n production rollout status deployment/api --timeout=180s
kubectl -n production get pods -l app=api
kubectl -n production get endpointslices \
  -l 'kubernetes.io/service-name=api' -o yaml
~~~

Một **server dry-run thành công** chỉ chứng minh API server chấp nhận thay đổi theo schema/chính sách; nó không chứng minh health endpoint đúng nghĩa hoặc dependency outage sẽ được xử lý tốt. Cần kiểm thử ứng dụng thật khi dependency chậm, lỗi và phục hồi.

## 17. Câu hỏi tự kiểm tra

1. Vì sao endpoint liveness gọi database có thể gây nhiều Pod cùng restart khi database lỗi, và vì sao restart không giải quyết được nguyên nhân?
2. Sự khác biệt về hành động của kubelet khi **readinessProbe** và **livenessProbe** thất bại là gì?
3. StartupProbe giúp ứng dụng Java khởi động chậm ra sao? Tại sao không nên dùng nó để chờ dependency luôn hoạt động?
4. Khi database lỗi nhưng ứng dụng còn trả dữ liệu cache, bạn nên cân nhắc readiness như thế nào?
5. Vì sao **periodSeconds × failureThreshold** chỉ là cách ước lượng, không phải thời gian phát hiện chính xác?
6. Tại sao **successThreshold > 1** hữu ích với readiness nhưng không áp dụng cùng cách cho liveness?
7. Nếu Pod NotReady và restartCount không tăng, cần xem các điều kiện/endpoint nào thay vì tìm nguyên nhân restart?
8. Khi Pod trong Deployment bị rollout thay mới, vì sao phải theo dõi UID để không nhầm Pod replacement với container restart?
9. Một container bị **OOMKilled** và restart liên tục dù không có livenessProbe. Bạn sẽ tìm nguyên nhân ở đâu?
10. Với cluster có mười Pod cùng gọi health check nặng tới một DB mỗi vài giây, những rủi ro dây chuyền nào có thể xuất hiện?
11. Vì sao một Service không có endpoint Ready sau khi dependency lỗi chưa đủ để kết luận kubelet hoặc kube-apiserver hỏng?
12. Hãy thiết kế quy trình lab chứng minh dependency lỗi khiến readiness fail nhưng liveness pass và UID/restartCount không thay đổi.

**Ghi nhớ:** **Liveness kiểm tra điều kiện cần restart, readiness quyết định khả năng nhận traffic và startup bảo vệ giai đoạn khởi động.** Lỗi của dependency không nên mặc định biến thành liveness failure. Khi sự cố xảy ra, hãy ưu tiên timeout/retry/backoff, circuit breaker, degraded mode và tín hiệu readiness phù hợp; dùng logs, events, Pod conditions, restartCount và EndpointSlice để xác minh kết quả thay vì liên tục khởi động lại container.
