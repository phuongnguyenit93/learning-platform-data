# Phân biệt sức khỏe tài nguyên với hành vi dịch vụ đối với người dùng

Trong một **Internal Developer Platform (IDP)**, lập trình viên có thể tạo một HTTP service, worker hoặc môi trường preview từ template, triển khai qua golden path, rồi theo dõi bằng dashboard được cấp tự động. Trên dashboard, tất cả pod của `billing-api` đều ở trạng thái `Running`; CPU chỉ 18%, RAM còn dư và Kubernetes không báo restart. Nhưng người dùng vẫn nhận `502 Bad Gateway` ở bước thanh toán. Trường hợp ngược lại cũng xảy ra: CPU của service đạt 90% trong một đợt xử lý lớn, nhưng phần lớn yêu cầu vẫn trả kết quả chính xác, đúng thời hạn và không ảnh hưởng người dùng.

Hai ví dụ cho thấy một nguyên tắc quan trọng: **sức khỏe tài nguyên không đồng nghĩa với chất lượng dịch vụ mà người dùng thực sự nhận được**. CPU, memory, pod và network là những tín hiệu chẩn đoán hệ thống; thành công, độ trễ, tính đúng đắn và độ tươi của kết quả là những tín hiệu phản ánh trải nghiệm. Chúng có quan hệ, nhưng không thay thế được nhau.

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, IDP được thiết kế như **sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai theo lộ trình chuẩn. Service catalog ghi danh tính và chủ sở hữu; template cung cấp instrumentation; self-service API cùng policy giữ guardrail; và lớp **quan sát ứng dụng** giúp nhóm phát triển hiểu cả **sức khỏe vận hành bên trong** lẫn **hành vi dịch vụ từ góc nhìn người sử dụng**.

Bài học đi từ mô hình khái niệm, cách chọn chỉ số, lỗ hổng của health check, thiết kế SLI/SLO, dashboard, cảnh báo, phương pháp điều tra và kiểm thử. Các tên metrics, lệnh, cấu hình và số liệu trong ví dụ đều mang tính minh họa; khi triển khai thực tế cần đối chiếu telemetry contract, backend, phiên bản công cụ và chính sách của tổ chức.

## 1. Hai câu hỏi khác nhau nhưng phải được quan sát cùng lúc

**Sức khỏe tài nguyên (resource health)** hỏi: “Các thành phần kỹ thuật có đủ năng lực và đang ở trạng thái vận hành dự kiến không?”

**Hành vi dịch vụ đối với người dùng (user-facing service behavior)** hỏi: “Người dùng có hoàn thành hành trình mà họ cần, đúng kết quả và trong thời gian chấp nhận được không?”

| Góc nhìn | Tín hiệu phổ biến | Điều có thể kết luận | Điều **không** thể tự kết luận |
|---|---|---|---|
| **Host/node** | CPU, RAM, disk I/O, disk full, network drops | Hạ tầng đang chịu tải, có lỗi hoặc gần giới hạn | API có trả kết quả đúng không |
| **Container/pod** | Restart, OOM kill, readiness, throttling, replica availability | Workload có dấu hiệu lỗi runtime hoặc giới hạn tài nguyên | Luồng thanh toán đầu-cuối đã thành công không |
| **Application runtime** | Thread pool, GC pause, connection pool, event loop lag | Ứng dụng có bị tắc nghẽn nội tại không | Người dùng có bị ảnh hưởng trên mọi route không |
| **Dependency** | Database query duration, queue lag, downstream error | Thành phần phụ thuộc có thể gây độ trễ/lỗi | Chắc chắn đã gây lỗi người dùng hay chưa |
| **Service behavior** | Request success rate, error ratio, latency, throughput | Đáp ứng contract dịch vụ ở góc nhìn API/worker | CPU nào là nguyên nhân |
| **User journey** | Hoàn tất thanh toán, tải trang, nhận thông báo đúng hạn | Người dùng có đạt mục tiêu thực tế không | Tài nguyên cụ thể nào cần tăng |
| **Telemetry pipeline** | Exporter errors, dropped spans, freshness | Dữ liệu quan sát có đáng tin và đủ mới không | Service bị lỗi hay chỉ hệ thống quan sát bị lỗi |

Đừng lấy **một điểm xanh ở lớp thấp** làm bằng chứng mọi lớp trên đều xanh. Khi resource health báo tốt nhưng người dùng phàn nàn, có thể ứng dụng lỗi nghiệp vụ, dependency lỗi, route bị cấu hình nhầm, DNS/gateway lỗi hoặc mất khả năng nhận biết lỗi vì telemetry không đầy đủ.

### 1.1. Cách định nghĩa “dịch vụ khỏe” cần gắn với hợp đồng

Với `billing-api`, “khỏe” không chỉ là process đang chạy. Một hợp đồng có thể yêu cầu:

- Phần lớn **yêu cầu hợp lệ** nhận kết quả được chấp nhận, không gặp lỗi do hệ thống.
- Yêu cầu hoàn thành trong **ngưỡng latency** mà người dùng có thể chấp nhận.
- Thanh toán không bị ghi nhận trùng và trạng thái hóa đơn nhất quán.
- Các tác vụ bất đồng bộ có kết quả **trong thời hạn** chứ không chỉ nằm trong queue.
- Hành trình quan trọng hoạt động ở đúng **môi trường/region/phiên bản** được phục vụ.

Với dịch vụ dữ liệu, tính đúng đắn và độ tươi (*freshness*) có thể quan trọng hơn HTTP status. Với batch job chạy mỗi đêm, “không có request lúc 14:00” là bình thường. Vì thế **service behavior phải được xác định theo loại workload và nhu cầu của người sử dụng**, không chỉ theo những metrics đang có sẵn.

## 2. Bốn tình huống khi đặt hai góc nhìn cạnh nhau

Không có tương quan một-một giữa resource health và user experience. Một ma trận hai chiều giúp tránh đọc dashboard theo phản xạ.

| | Hành vi người dùng **đạt** mục tiêu | Hành vi người dùng **không đạt** mục tiêu |
|---|---|---|
| **Tài nguyên ổn** | Bình thường; vẫn cần theo dõi xu hướng | **Sự cố “xanh hạ tầng, đỏ trải nghiệm”**: lỗi logic, dependency, edge/gateway, dữ liệu |
| **Tài nguyên có dấu hiệu xấu** | **Rủi ro tiềm ẩn** hoặc workload dùng tài nguyên hiệu quả; điều tra độ bền | Sự cố có khả năng liên quan capacity, runtime, hạ tầng; cần xác minh quan hệ nhân quả |

### 2.1. Tài nguyên xanh, người dùng đỏ

Ví dụ pod `Ready=1`, CPU 20%, nhưng `POST /invoices/pay` trả 503 vì payment gateway ngoài cluster đang timeout. Cụm Kubernetes không thể biết rằng dependency đáp ứng hợp đồng nghiệp vụ hay không nếu health probe không được thiết kế cho điều đó.

**Hành động:** bắt đầu từ SLI bị ảnh hưởng, xác định route/region/phiên bản, rồi dùng traces/logs tìm dependency hoặc lỗi logic. Không tăng CPU limit chỉ vì “có vấn đề”.

### 2.2. Tài nguyên đỏ, người dùng xanh

CPU đạt 95% trong đợt nén dữ liệu nhưng request latency vẫn ổn, worker backlog không tăng và SLO còn đạt. CPU cao chưa chắc cần page; có thể cảnh báo capacity để chuẩn bị trước khi hiệu năng xuống cấp.

**Hành động:** đo headroom, throttling, backlog, thời gian chịu tải và tác động SLI. Quyết định autoscaling/capacity bằng bằng chứng, không vội xem CPU utilization cao là sự cố người dùng.

### 2.3. Cả hai đỏ

CPU bị throttling, thread pool cạn, p95 latency tăng và 5xx tăng. Đây là dấu hiệu mạnh hơn, nhưng vẫn cần chứng minh nút thắt bằng thời điểm, traces, queue length và các lần deploy.

**Hành động:** xử lý triệu chứng người dùng, khoanh vùng lỗi, áp dụng runbook có kiểm soát; sau đó đánh giá nguyên nhân gốc và capacity.

### 2.4. Cả hai xanh

Là mục tiêu vận hành, nhưng cần phân biệt **có dữ liệu thật** với “không thấy lỗi”. Nếu traffic bằng 0 vì gateway bị cắt kết nối, một biểu đồ error rate không có mẫu có thể trông bình thường hoặc trống, trong khi người dùng hoàn toàn không truy cập được.

**Hành động:** kết hợp traffic, synthetic probes, data freshness và telemetry pipeline health. Không suy “không có metrics lỗi” thành “dịch vụ thành công”.

## 3. Mô hình nhiều lớp: từ tài nguyên đến hành trình người dùng

Một dịch vụ trong IDP có thể trải qua load balancer, ingress, app, auth, database, queue và worker. Mỗi lớp có một sự thật khác nhau.

~~~mermaid
flowchart LR
    U["Người dùng / client"] --> E["Edge / DNS / ingress"]
    E --> A["HTTP service"]
    A --> B["Database / dependency"]
    A --> Q["Message queue"]
    Q --> W["Background worker"]
    E -.-> S["Synthetic / RUM"]
    A -.-> T["Logs + metrics + traces"]
    W -.-> T
    B -.-> T
    N["Node / pod / CPU / RAM"] -.-> A
    C["Service catalog: owner, env, SLO"] -.-> T
~~~

Ở đây:

- **Tài nguyên** gồm node, pod, container, volume, network, database instance và worker capacity.
- **Hành vi thành phần** gồm một handler HTTP, thao tác SQL, publish message hoặc retry.
- **Hành vi dịch vụ** gồm hợp đồng API/worker từ góc nhìn caller.
- **Hành trình người dùng** gồm nhiều bước liên tiếp: đăng nhập → chọn sản phẩm → thanh toán → nhận xác nhận.

Nếu chỉ instrument code bên trong app, ta có thể **bỏ sót lỗi trước khi request tới app**. Ví dụ DNS lỗi, TLS lỗi hoặc ingress không định tuyến; server HTTP metrics chỉ đếm những request thực sự vào server. Đó là lý do cần kết hợp quan sát **inside-out** và **outside-in**.

### 3.1. White-box và black-box

| Loại quan sát | Tín hiệu | Độ mạnh | Giới hạn |
|---|---|---|---|
| **White-box** | CPU, memory, HTTP server metrics, logs, traces, runtime metrics | Chi tiết nguyên nhân, dễ gắn với code/deploy | Có thể không thấy request bị chặn trước app |
| **Black-box** | Synthetic HTTP/TLS/DNS từ bên ngoài, browser journey | Gần trải nghiệm bên ngoài, phát hiện edge outage | Không tự cho biết lớp nào hỏng |
| **Real User Monitoring (RUM)** | Browser/mobile performance, navigation success | Phản ánh người dùng thật và mạng thật | Sampling, quyền riêng tư, ad blockers, kết nối chập chờn |
| **Business outcome** | Thanh toán/đơn hàng xử lý đúng hạn, data freshness | Gần giá trị người dùng nhận | Có thể khó đo, đòi định nghĩa nghiệp vụ rõ |

Một dashboard tốt không bắt người dùng chọn **một trong bốn**. Nó dùng black-box/business SLI để phát hiện tác động và white-box telemetry để điều tra.

## 4. Chọn chỉ số phù hợp với hợp đồng người dùng

Điểm khởi đầu là **hành trình mà người dùng mong đợi**, không phải danh sách metrics do agent xuất ra.

| Loại dịch vụ | Điều người dùng mong đợi | SLI hành vi phù hợp | Tín hiệu tài nguyên để chẩn đoán |
|---|---|---|---|
| **HTTP API** | Request hợp lệ có phản hồi đúng, nhanh | Success ratio, latency good-event ratio | CPU/throttling, connection pool, ingress saturation |
| **Giao diện web** | Trang hiển thị và tương tác đúng | Navigation success, web vitals phù hợp, task completion | Browser errors, edge, CDN, backend resources |
| **Thanh toán** | Giao dịch được ghi nhận đúng một lần | Completion/correctness theo business ID, deadline | Database contention, queue age, retries |
| **Background worker** | Job hoàn thành đúng hạn | % jobs completed before deadline, result correctness | Worker concurrency, queue depth, OOM |
| **Event consumer** | Event được xử lý và xuất kết quả đủ mới | End-to-end processing delay, lag SLI | Consumer lag, broker saturation, thread pool |
| **Batch định kỳ** | Dữ liệu được cập nhật theo lịch | Freshness, completeness, last successful run | Job duration, memory, disk I/O |
| **Preview environment** | Xem thử PR nhanh và ổn định | Provisioning success/time-to-ready, test route success | Pod readiness, image pulls, quotas |
| **Service cấp tài nguyên tự phục vụ** | Yêu cầu cấp DB/namespace hoàn tất an toàn | Request workflow success, time-to-resource-ready | Queue backlog, provider rate limit, worker health |

### 4.1. Không được nhầm tín hiệu phụ trợ với SLI chính

CPU utilization là **dấu hiệu vận hành**, không phải một mục tiêu trải nghiệm người dùng. Nó có thể tương quan với latency, nhưng thường không thể dùng `CPU < 70%` thay cho `99% request hoàn tất dưới 300 ms`.

Tương tự:

- `pod Ready` ≠ giao dịch thành công.
- `HTTP 200` ≠ dữ liệu trả về đúng.
- `message consumed` ≠ nghiệp vụ đã hoàn tất.
- `request accepted 202` ≠ tài nguyên đã được provision.
- `queue depth = 0` ≠ worker đang hoạt động; có thể producer đã hỏng.
- `no alerts` ≠ không có sự cố; có thể pipeline telemetry bị mất dữ liệu.

## 5. Thiết kế SLI có tử số, mẫu số và ranh giới rõ ràng

Một SLI tỷ lệ phải trả lời cụ thể: **trong tập yêu cầu nào, bao nhiêu phần được coi là thành công?**

Ví dụ với HTTP API:

\[
\text{Success SLI} = \frac{\text{Số request hợp lệ đạt điều kiện thành công}}{\text{Tổng số request hợp lệ}}
\]

Đối với latency:

\[
\text{Latency SLI} = \frac{\text{Số request hợp lệ hoàn tất trong ngưỡng}}{\text{Tổng số request hợp lệ}}
\]

**“Request hợp lệ”** là một quyết định hợp đồng: có thể loại health-check, load test hoặc những yêu cầu client gửi sai schema; có thể tính 429 là lỗi trải nghiệm khi throttling từ server khiến người dùng không hoàn thành việc. Không có quy tắc rằng mọi 4xx đều tốt hoặc mọi 5xx luôn là bằng chứng duy nhất của lỗi.

### 5.1. SLO và error budget

Giả sử service owner chọn SLO thành công **99,9% trong 28 ngày**, với bộ request đủ điều kiện được định nghĩa rõ. Error budget được phép là **0,1%** các request hợp lệ trong cửa sổ đó theo mô hình request-based.

Ví dụ minh họa: với 1.000.000 request hợp lệ trong cửa sổ, khoảng 1.000 request không đạt còn nằm trong budget. Con số này giúp bàn về **đánh đổi tốc độ thay đổi với chất lượng**, không có nghĩa cứ dưới 1.000 lỗi thì không cần xử lý incident.

Đối với worker, có thể chọn mục tiêu “99% yêu cầu được hoàn tất trong 10 phút” thay vì chỉ “worker process còn sống”. Đối với data pipeline, có thể chọn “99% các lần cập nhật có dữ liệu mới trước 06:00” thay vì “CPU thấp”.

### 5.2. Request-based và time-based SLI

| Cách đo | Phù hợp | Chú ý |
|---|---|---|
| **Request-based** | HTTP service có traffic đủ | Cần denominator, định nghĩa good/bad và phản ánh tải |
| **Time-based/window-based** | Probe theo chu kỳ hoặc hệ thống ít traffic | Chọn cửa sổ và tần suất kiểm tra phù hợp |
| **Event/job-based** | Worker, batch, provisioning workflow | Theo dõi đến **kết quả cuối**, không chỉ nhận job |
| **Business transaction-based** | Thanh toán, đơn hàng, gửi xác nhận | Cần định nghĩa chống đếm trùng và nguồn dữ liệu đáng tin |

Một dịch vụ ít request không nên bị đánh giá bằng percentile 5 phút với 2 mẫu mà không có cảnh báo **low sample size**. Khi không có request, denominator bằng 0 và SLI không xác định; không nên biến tự động thành 100%.

### 5.3. SLO phải có owner

Service catalog cần lưu hoặc tham chiếu `serviceId`, môi trường, team chịu trách nhiệm, profile quan sát, SLI definition và SLO hiện hành. Nền tảng hỗ trợ generator/template; **service owner** xác nhận mục tiêu theo nhu cầu người dùng.

Không lấy SLO của production áp nguyên sang preview hay staging nếu mục tiêu sử dụng khác hẳn.

## 6. Resource health: bộ tín hiệu chẩn đoán có giá trị riêng

Không nên bỏ resource metrics vì chúng **giải thích và dự báo khả năng suy giảm**. Tuy nhiên, ý nghĩa của từng chỉ số phải rõ.

### 6.1. CPU và throttling

- **CPU utilization** đo mức sử dụng, phụ thuộc định nghĩa theo core/limit/request.
- **CPU throttling** cho biết container có thể bị giới hạn bởi CPU quota, gây tăng latency dù CPU chart nhìn không đặc biệt cao.
- **Run queue/event-loop lag** có thể mô tả app đang chờ CPU hoặc bị block.
- **Autoscaling** theo CPU không bảo đảm latency đạt SLO khi nút thắt ở database/queue.

CPU 90% có thể bình thường với batch task tối ưu hiệu suất; CPU 25% trên một service latency cao cũng có thể là do chờ I/O hoặc lock.

### 6.2. Memory và GC

- Memory working set, RSS, heap usage giúp nhận diện tăng trưởng hoặc áp lực GC.
- `OOMKilled` và restart là dấu hiệu rõ ràng của vấn đề runtime, nhưng trước khi restart có thể service đã trả lỗi hoặc bị chậm.
- Garbage collection pause có thể làm tail latency tăng mà CPU/heap trung bình không phản ánh đầy đủ.
- Cache tăng memory có thể giúp latency tốt hơn; không kết luận “memory dùng cao là lỗi” nếu không xem giới hạn và xu hướng.

### 6.3. Disk, network, connection pool

- Disk latency/saturation hoặc đầy volume ảnh hưởng ghi dữ liệu, không nhất thiết làm process crash ngay.
- Network drops, retransmits, DNS/TLS lỗi có thể chỉ ảnh hưởng một region/route.
- Database connection pool cạn làm request chờ, trong khi CPU app thấp.
- Queue buffer, thread pool và token bucket bị giới hạn có thể gây lỗi 429/timeout.

### 6.4. Các chữ U-S-E và R-E-D

**USE (Utilization, Saturation, Errors)** thường giúp điều tra tài nguyên. **RED (Rate, Errors, Duration)** thường giúp quan sát hành vi request-driven service.

| Mô hình | Nhóm | Đối tượng phù hợp |
|---|---|---|
| USE | Utilization | CPU, memory, disk, connection pools |
| USE | Saturation | Queue length, throttling, wait time |
| USE | Errors | OOM, disk/network errors, failed IO |
| RED | Rate | HTTP requests, RPC calls, completed jobs |
| RED | Errors | Failed requests, terminal job errors |
| RED | Duration | Request/job completion time |

**Không ép RED vào mọi batch workflow**, và không dùng USE làm thay thế SLI về người dùng. Một dashboard nên kết hợp hai mô hình theo thứ tự ưu tiên của tình huống.

## 7. Liveness, readiness và startup probes không phải SLI

Trong Kubernetes, ba loại probe có nhiệm vụ khác nhau:

| Probe | Mục đích | Đối tượng quyết định | Không bảo đảm |
|---|---|---|---|
| **Liveness** | Phát hiện tiến trình cần restart vì không thể tự phục hồi | Kubelet restart container khi probe thất bại theo cấu hình | API người dùng đang khỏe |
| **Readiness** | Xác định pod có sẵn sàng nhận traffic qua Service endpoint không | Endpoint routing/scheduling tùy controller | Mọi dependency hoặc hành trình đều đúng |
| **Startup** | Cho ứng dụng đủ thời gian khởi động trước khi áp dụng liveness/readiness | Kubelet theo cơ chế probe | Khởi động xong = chức năng nghiệp vụ đạt |

### 7.1. Đừng biến liveness thành bài kiểm tra toàn bộ dependency

Nếu liveness gọi database và dependency tạm gián đoạn, **hàng loạt pod có thể bị restart đồng thời**, khiến sự cố nặng hơn. Liveness thường nên kiểm tra khả năng tự duy trì của tiến trình; readiness có thể kiểm tra điều kiện tối thiểu để xử lý request theo cách không tạo vòng lặp lỗi.

Ví dụ:

~~~yaml
# Kubernetes Deployment container fragment minh họa.
containers:
  - name: billing-api
    image: registry.example.internal/billing-api:2.4.1
    ports:
      - name: http
        containerPort: 8080
    startupProbe:
      httpGet:
        path: /startupz
        port: http
      failureThreshold: 30
      periodSeconds: 2
    livenessProbe:
      httpGet:
        path: /livez
        port: http
      periodSeconds: 10
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /readyz
        port: http
      periodSeconds: 5
      failureThreshold: 2
~~~

Con số trong ví dụ là giả định; cần đo startup time, probe latency và hành vi dependency khi triển khai. Một `/readyz` trả 200 không bảo đảm `POST /pay` đang xử lý đúng. Ngược lại, không phải mọi dependency bị lỗi đều buộc readiness phải thất bại: quyết định dựa vào **khả năng nhận request hữu ích và tránh tạo thác lỗi**.

### 7.2. Health endpoint và synthetic transaction

So sánh:

~~~http
GET /livez
HTTP/1.1 200 OK

GET /readyz
HTTP/1.1 200 OK
~~~

với một **synthetic transaction** từ ngoài app:

~~~text
1. Resolve DNS và kết nối HTTPS đến public/internal endpoint hợp lệ.
2. Gửi request kiểm tra có xác thực/nguồn được phép.
3. Xác minh HTTP status, schema và một số hậu điều kiện an toàn.
4. Ghi latency từng giai đoạn và kết quả từ region của probe.
5. Đảm bảo dữ liệu kiểm thử không gây giao dịch tài chính hoặc thay đổi thật.
~~~

Synthetic test có thể bắt lỗi ingress/edge mà readiness bỏ sót. Nhưng nó cũng chỉ kiểm tra **một hành trình mẫu**, không chứng minh mọi chức năng đều đúng.

## 8. Quan sát ngoài vào: synthetic, RUM và business outcome

### 8.1. Synthetic monitoring

Synthetic probes được chạy định kỳ từ những điểm kiểm tra đại diện. Chúng hữu ích khi service ít traffic, khi cần kiểm tra DNS/TLS/edge hoặc khi muốn phát hiện lỗi trước khi người dùng phàn nàn.

Thiết kế probe cần chọn:

- **Điểm đo:** từ cluster nội bộ, từ region ngoài hoặc từ vị trí gần người dùng.
- **Hành trình:** chỉ HTTP GET hay quy trình đăng nhập/gửi form nhiều bước.
- **Ngưỡng:** thành công, latency, nội dung/điều kiện nghiệp vụ.
- **Tần suất:** cân đối khả năng phát hiện và chi phí/tác động.
- **Dữ liệu:** dùng tài khoản/tài nguyên kiểm thử được quản lý; không tạo dữ liệu giả vào production thật.
- **Bảo mật:** secret của probe nằm trong secret manager; logs/probe results không chứa token.

Synthetic không thay thế RUM: một probe chạy từ datacenter tốt có thể bỏ sót vấn đề chỉ xảy ra với người dùng di động ở một khu vực.

### 8.2. Real User Monitoring (RUM)

Với web/mobile, RUM có thể đo latency thực tế trên thiết bị, lỗi client, thất bại navigation và các web vitals phù hợp. Nó giúp phân biệt “backend phản hồi nhanh” với “trang vẫn không dùng được vì JavaScript lỗi hoặc tài nguyên tĩnh tải chậm”.

Tuy nhiên, RUM có giới hạn:

- Sampling và client blocking khiến tập mẫu không đại diện hoàn hảo.
- Thiết bị/mạng/browser khác nhau tạo phân phối phức tạp.
- Quyền riêng tư và chấp thuận thu thập dữ liệu phải được thiết kế theo policy.
- Không ghi URL query, form values, identity hoặc session replay nhạy cảm mặc định.
- Dashboard nên cho phép breakdown theo những chiều hữu hạn, không biến mỗi user ID thành metric label.

### 8.3. Business outcome

Một thanh toán trả HTTP 200 nhưng không được ghi nhận vào hệ thống sổ cái có thể là **thất bại nghiệp vụ**. Để đo điều đó, cần event/result source tin cậy và mô hình định danh giao dịch phù hợp, tránh đếm trùng khi retry.

Ví dụ:

~~~text
Payment requested -> Accepted -> Validated -> Ledger committed -> Receipt sent

SLI A: Tỷ lệ payment accepted có ledger commit hợp lệ trong deadline.
SLI B: Tỷ lệ receipt được gửi đúng hạn.
SLI C: Không có payment ID được commit trùng ngoài quy tắc nghiệp vụ.
~~~

Các SLI này có thể cần thêm event audit hoặc business observability riêng; không chỉ thu từ HTTP server metrics.

## 9. Bẫy “trông xanh” trong hệ thống phân tán

### 9.1. Chỉ đo những request tới application

Nếu load balancer từ chối toàn bộ request, app metrics có thể giảm về 0, `5xx` trong app cũng bằng 0. Dashboard chỉ vẽ `5xx rate` có thể trông “không lỗi” vì không còn traffic.

**Cần:** ingress/gateway metrics, black-box probes và cảnh báo traffic bất thường có điều kiện. Một đợt traffic thật giảm có thể do ngoài giờ làm hoặc thay đổi nhu cầu, nên alert cần baseline và ngữ cảnh, không chỉ ngưỡng tuyệt đối.

### 9.2. Một pod khỏe che pod lỗi

Nếu một số replicas bị lỗi nhưng load balancer vẫn gửi traffic qua các pod còn tốt, user-facing SLI tổng thể có thể đạt trong ngắn hạn. Tuy vậy, khả năng chịu lỗi bị giảm và rủi ro tăng.

**Cần:** resource/capacity alert riêng với mức ưu tiên thấp hơn page về SLO, trừ khi tình trạng đã có tác động rõ. Không bỏ qua pod errors chỉ vì tạm chưa ảnh hưởng người dùng.

### 9.3. Cache che dependency lỗi

Database bị lỗi nhưng phần lớn request dùng cache và vẫn thành công. SLI tổng thể có thể tốt; cache miss hoặc write route có thể bị lỗi nghiêm trọng.

**Cần:** breakdown theo nhóm hành trình/route và dependency; không chỉ dựa vào percentile/average toàn service.

### 9.4. HTTP 202 che workflow thất bại

API tiếp nhận yêu cầu cấp namespace và trả `202 Accepted` trong 50 ms, nhưng job ở queue 40 phút rồi `FAILED`. HTTP latency và status của endpoint tạo request đều tốt; trải nghiệm tự phục vụ vẫn thất bại.

**Cần:** SLI đo **time-to-ready**, terminal success ratio và queue age từ request workflow. Portal cần hiển thị trạng thái trung thực theo request ID.

### 9.5. Error handling “nuốt” lỗi

App bắt exception, trả 200 với payload `{"success":false}`. Metric HTTP success đẹp, nhưng nghiệp vụ lỗi. Nếu hợp đồng bắt buộc dùng HTTP 200 cho một số lỗi nghiệp vụ, cần một **application outcome metric** có taxonomy chuẩn để đo đúng.

### 9.6. Telemetry bị gián đoạn

Collector drop metrics, tracing SDK chưa export hoặc logs agent mất quyền. Một vài chart trống không có nghĩa hệ thống đã hồi phục.

**Cần:** observability của Collector, dữ liệu freshness, ingestion health và trạng thái “không đủ dữ liệu” riêng biệt.

## 10. Hợp đồng metrics để quan sát hai chiều

Template nên cung cấp hai nhóm metrics có tên, unit và scope rõ: **service behavior** và **resource health**. Không nhất thiết tất cả đều phát ra từ application.

| Metric minh họa | Loại | Nguồn | Chú ý |
|---|---|---|---|
| `idp_http_requests_total` | Counter | HTTP server/gateway mapping | Phải định nghĩa eligible requests và status |
| `idp_http_request_duration_seconds_bucket` | Classic histogram bucket | Application instrumentation | Unit giây, route template |
| `idp_business_operations_total` | Counter | Business event handler | Outcome hữu hạn, chống đếm trùng |
| `idp_worker_jobs_completed_total` | Counter | Workflow/job engine | Đếm kết quả cuối, không đếm attempt |
| `idp_worker_queue_oldest_age_seconds` | Gauge | Queue observer | Phân biệt lag và throughput |
| `idp_container_cpu_usage_ratio` | Gauge/derived | Container metrics backend | Định nghĩa denominator là request/limit/cores |
| `idp_container_cpu_throttle_ratio` | Derived | cgroup/container metrics | Tránh diễn giải khi không có CPU quota |
| `idp_container_memory_working_set_bytes` | Gauge | Runtime/agent | Theo container/pod trong phạm vi đúng |
| `idp_k8s_pod_ready` | Gauge | Kubernetes state observer | Không là SLI nghiệp vụ |
| `idp_telemetry_export_dropped_total` | Counter | SDK/Collector | Phát hiện mất dữ liệu quan sát |
| `idp_probe_success` | Gauge | Synthetic probe | Điểm đo/target được quản lý |

Tên metrics mang tiền tố `idp_` là **hợp đồng nội bộ giả định**. Khi triển khai với OpenTelemetry/Prometheus/Kubernetes exporter, tên thật và loại histogram có thể khác. Không sao chép truy vấn dưới đây vào production nếu chưa xác minh data model.

### 10.1. Label và cardinality

Mỗi metric cần label hữu hạn và có ý nghĩa:

~~~text
catalog_entity_id = svc_billing_01
environment = production
route = /invoices/{invoiceId}/pay
method = POST
status_class = 5xx
~~~

Không đưa `userId`, `invoiceId`, `requestId`, `traceId`, full URL hoặc raw error message làm label metrics mặc định. Đây là các giá trị cardinality cao hoặc nhạy cảm, phù hợp hơn với logs/traces được phân quyền.

Resource metrics có thể gắn `pod`, `container` để drill-down nhưng không nên hiển thị mọi pod series ngay trên panel health tổng quan. Service identity phải có nguồn đáng tin từ deployment/catalog; label do ứng dụng tự gửi **không tự là bằng chứng quyền**.

## 11. PromQL minh họa: bắt đầu với hành vi, drill down sang tài nguyên

Giả sử IDP chuẩn hóa metrics theo schema ở trên với labels `catalog_entity_id`, `environment`, `status_class` và classic histogram buckets. Ví dụ dưới đây chỉ dùng để minh họa truy vấn.

### 11.1. Traffic từ phía application

~~~promql
sum(
  rate(idp_http_requests_total{
    catalog_entity_id="svc_billing_01",
    environment="production"
  }[5m])
)
~~~

Panel này nên đi cùng traffic từ ingress/edge hoặc synthetic success để tránh việc **app không nhận request** nhưng dashboard vẫn cho cảm giác khỏe.

### 11.2. Tỷ lệ lỗi 5xx

~~~promql
sum(
  rate(idp_http_requests_total{
    catalog_entity_id="svc_billing_01",
    environment="production",
    status_class="5xx"
  }[5m])
)
/
sum(
  rate(idp_http_requests_total{
    catalog_entity_id="svc_billing_01",
    environment="production"
  }[5m])
)
~~~

Đây là ratio 5xx/all traffic, **không tự động là SLI chính thức**. Nếu denominator không có dữ liệu hoặc bằng 0, cần biểu diễn `No Data` hoặc `Insufficient Samples` đúng nghĩa, không dùng cách cộng một hằng số vào mẫu số rồi hiển thị 0% lỗi như thể có bằng chứng.

### 11.3. p95 HTTP latency từ histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(idp_http_request_duration_seconds_bucket{
      catalog_entity_id="svc_billing_01",
      environment="production"
    }[5m])
  )
)
~~~

Kết quả là **ước lượng** dựa trên classic histogram bucket. Với native histogram, schema và query khác. Không tính p95 toàn service bằng trung bình p95 các pod; phải tổng hợp phân phối/buckets thích hợp trước rồi mới ước lượng percentile.

Muốn tìm route bị chậm, thêm label `route` vào `sum by (le, route)` và giới hạn route templates được phép. Với lưu lượng quá thấp, p95 có thể biến động mạnh: hiển thị request volume cạnh latency.

### 11.4. CPU trung bình — chỉ dùng để chẩn đoán

Một panel resource giả định:

~~~promql
avg(
  idp_container_cpu_usage_ratio{
    catalog_entity_id="svc_billing_01",
    environment="production"
  }
)
~~~

**Định nghĩa “ratio” phải được công bố.** CPU usage so với CPU requests, so với limits hay số core có thể tạo giá trị khác nhau; metric 1.0 không có ý nghĩa nếu không biết denominator. Trung bình mọi container cũng có thể che một replica đang throttled; khi triage nên thêm p95/max theo workload và liên kết tới pod.

### 11.5. Đặt service behavior cạnh resource saturation

Một dashboard hợp lý hiển thị đồng thời:

~~~text
09:00–09:10    Request error ratio tăng
09:01         p95 latency tăng trên /invoices/pay
09:02         DB pool wait duration tăng
09:03         CPU billing-api vẫn thấp

Giả thuyết: nút thắt chờ connection hoặc DB,
không phải thiếu CPU của billing-api.
~~~

Đây là **giả thuyết dựa trên tương quan**, cần trace/log và provider metrics xác minh. Không kết luận “database chắc chắn là nguyên nhân” chỉ từ hai đường biểu đồ trùng thời điểm.

## 12. Thiết kế dashboard: “người dùng trước, tài nguyên sau”

Một dashboard service cần thể hiện đúng **service, owner, môi trường, version** và thời gian.

| Vùng | Nội dung | Người xem nhận được |
|---|---|---|
| **Header** | Catalog ID, service, env, owner/on-call, release | Không điều tra nhầm service/môi trường |
| **User-facing health** | SLI/SLO, error budget, synthetic/RUM khi phù hợp | Biết có ảnh hưởng người dùng |
| **Traffic và outcome** | Eligible requests/s, good/bad, route, job result | Biết phạm vi tác động |
| **Latency/freshness** | p50/p95/p99, time-to-ready, age of result | Biết người dùng phải chờ bao lâu |
| **Dependencies** | DB/queue/downstream latency & error | Khoanh vùng nút thắt |
| **Resource health** | CPU, memory, throttling, pod health, pool saturation | Xác định giới hạn kỹ thuật |
| **Change markers** | Deployment, config, traffic shift | So sánh trước/sau thay đổi |
| **Evidence** | Link logs/traces, exemplar, runbook | Chuyển từ triệu chứng sang bằng chứng |
| **Telemetry quality** | Data freshness, Collector/SDK health | Biết dashboard có đáng tin |
| **Actions** | Owner, escalation, runbook, quyền thao tác phù hợp | Biết bước tiếp theo |

### 12.1. Hai cấp view

**Service overview** ưu tiên điều người dùng nhận được, không hơn một số panel cốt lõi. **Diagnostic drill-down** chứa node/pod metrics, connection pool, GC, network và trace search.

Điều này tránh tình trạng dashboard mở ra hàng chục biểu đồ CPU và che mất lỗi thanh toán. Nhưng ở một tác vụ capacity planning, người vận hành vẫn có thể mở resource detail để phân tích sâu.

### 12.2. Chọn đúng time window và scope

- Cửa sổ 5 phút có ích cho sự cố đột ngột, nhưng dịch vụ ít traffic cần cửa sổ lớn hơn.
- Production và staging không được gộp khi đánh giá SLO.
- Dùng route templates, version, region/availability zone như các chiều phân rã có giới hạn.
- Khi mở logs/traces, giữ time range và service/env filter; không đưa token vào deep link.
- Ghi rõ unit của latency và CPU, denominator của error ratio.
- Không hiển thị màu xanh dựa trên absence of data; có trạng thái “không đủ dữ liệu”.

## 13. Alert theo tác động người dùng, cảnh báo capacity theo mục đích

Một chiến lược alert nên phân loại rõ:

| Loại alert | Ví dụ | Mức hành động |
|---|---|---|
| **User impact / SLO** | Error budget burn cao hoặc tỷ lệ giao dịch thất bại | Page hoặc phản ứng theo severity/runbook |
| **Synthetic journey** | Không hoàn tất được hành trình quan trọng từ nhiều điểm đo | Điều tra edge/app; có thể page |
| **Resource capacity** | CPU throttle tăng, pool gần cạn, disk sắp đầy | Cảnh báo trước, scale/plan capacity |
| **Dependency risk** | Queue age tăng nhưng SLI chưa vi phạm | Điều tra sớm, giảm nguy cơ |
| **Telemetry outage** | Collector drop, metrics missing, probe không chạy | Điều tra hệ thống quan sát |
| **Non-actionable signal** | CPU > một ngưỡng tùy ý vài giây | Tránh page nếu không có kế hoạch xử lý rõ |

### 13.1. Vì sao chỉ page theo CPU dễ gây alert fatigue?

CPU cao có thể là dấu hiệu **ứng dụng dùng tài nguyên hiệu quả**. Nếu vẫn thỏa SLO, page lúc 2 giờ sáng thường không giúp người dùng. Ngược lại, CPU thấp không bảo đảm ổn định. Alert page nên gắn với **tác động hoặc nguy cơ cấp bách có runbook**, còn cảnh báo CPU phù hợp hơn cho capacity planning hoặc saturation kéo dài.

### 13.2. Multi-window/multi-burn SLO alerts

Theo dõi error budget burn rate trên cửa sổ ngắn và dài giúp phân biệt spike ngắn với suy giảm dai dẳng. Ngưỡng phải dựa trên SLO, traffic và mức độ nghiêm trọng, không lấy một hằng số áp cho mọi service.

Mặc định trong IDP có thể là:

~~~yaml
# Chính sách alert khái niệm, không phải cấu hình chạy trực tiếp.
alertPolicy:
  serviceProfile: http-api
  production:
    page:
      - sloErrorBudgetFastBurn
      - sustainedUserJourneyFailure
    ticketOrWarning:
      - resourceCapacityRisk
      - dependencyLatencyIncrease
      - telemetryPipelineDegraded
  staging:
    page: []
    notify:
      - syntheticTestFailure
      - exporterUnhealthy
  ownerResolution: currentCatalogOnCall
  requireRunbookForPaging: true
~~~

Các tên rule ở đây chỉ là logic minh họa; trong triển khai thực phải viết recording rules, evaluation windows, missing-data handling và dedup cho backend đã chọn. Dashboard và alert cùng dùng **service identity và environment đã xác minh**.

## 14. Thực hành điều tra: khi resource và SLI mâu thuẫn

Giả sử `billing-api` có dashboard:

~~~text
Metric                                   09:00     09:10
HTTP success ratio                         99.99%    94.0%
HTTP p95 latency                           150 ms    1800 ms
Container CPU usage                         24%       22%
Pod Ready replicas                          4/4       4/4
DB connection pool wait p95                 10 ms     1400 ms
Payment gateway timeout/s                    0         32
~~~

Các con số **giả định**; bảng minh họa cách đặt tín hiệu cạnh nhau, không phải một điều tra đã xác minh nguyên nhân.

### 14.1. Bước 1 — Khẳng định triệu chứng từ góc nhìn người dùng

- Xác định SLI `billing-api` production suy giảm, không chỉ một chart CPU.
- Kiểm tra error ratio và traffic denominator, khoảng thời gian và route bị ảnh hưởng.
- Xem synthetic probes/gateway metrics để biết lỗi xảy ra ở edge hay bên trong app.
- Đối chiếu trạng thái SLO, mức ảnh hưởng và độ mới của metrics.

### 14.2. Bước 2 — Phân rã theo route, version, region

Nếu chỉ `/invoices/pay` chậm trong khi `GET /invoices/{id}` vẫn nhanh, vấn đề có thể thuộc một dependency hoặc code path cụ thể. Nếu tất cả routes ở một region lỗi, nghi ngờ infrastructure/network chung.

Không group theo raw invoice ID hoặc user ID trong metrics. Đó là nhiệm vụ của logs/traces có phân quyền.

### 14.3. Bước 3 — Từ metrics sang traces và logs

Tìm một trace của request chậm đã được sampling giữ lại:

~~~text
HTTP POST /invoices/{invoiceId}/pay   1800 ms
  auth-service                         35 ms
  validate-invoice                     15 ms
  db.acquire-connection              1320 ms
  db.execute-query                    300 ms
  response-writing                     15 ms
~~~

Log tương ứng có `trace_id` và mã lỗi chuẩn hóa:

~~~json
{
  "timestamp": "2026-12-01T09:10:04Z",
  "severity": "WARN",
  "service.name": "billing-api",
  "deployment.environment.name": "production",
  "message": "payment_operation_waited_for_database",
  "error.code": "DB_POOL_WAIT",
  "trace_id": "4c7a1d94a71b4b3097157ca6d946aa31",
  "duration_ms": 1320
}
~~~

Không đưa tên khách hàng, nội dung hóa đơn, token hay raw SQL chứa giá trị nhạy cảm vào log. Từ đây có thể đặt giả thuyết về pool saturation, query chậm, lock hoặc giới hạn connection rồi kiểm tra DB metrics.

### 14.4. Bước 4 — Kiểm tra thay đổi và ứng phó

- Có deploy/config change, database maintenance, connection limit change hoặc traffic shift đúng thời điểm?
- Tăng replica có giúp hay khiến DB connection pool cạn hơn?
- Nếu policy cho phép, có thể rollback, giảm concurrency, bật circuit breaker hoặc xử lý dependency theo runbook.
- Sau hành động, xác minh **SLI người dùng phục hồi**, không chỉ CPU giảm.

**Tiêu chí kết thúc incident** không phải “pod xanh lại” mà là trải nghiệm đã ổn định theo contract và rủi ro còn lại được ghi nhận.

## 15. Những tình huống đặc biệt trong IDP self-service

### 15.1. Request workflows bất đồng bộ

Người dùng nhấn “Tạo PostgreSQL” trong portal. API trả `202 Accepted` nhưng task chưa bắt đầu. Có ít nhất hai loại hành vi cần đo:

1. **HTTP/API responsiveness:** API tiếp nhận request nhanh và an toàn.
2. **Workflow effectiveness:** yêu cầu cuối cùng `SUCCEEDED` trong hạn, đúng resource/quota/policy; nếu lỗi thì có reason/cleanup.

Một dashboard chỉ theo HTTP 2xx/5xx có thể không bao giờ thấy job provisioning thất bại. Template cho self-service workflow nên có status counters, time-to-ready histograms, queue age và terminal result SLI.

### 15.2. Service chạy nhiều region

Pod ở region A vẫn khỏe nhưng region B bị DNS hoặc ingress outage. Dashboard tổng hợp toàn cầu có thể che khuất người dùng region B vì traffic A lớn hơn.

Cần phân nhóm SLI theo **region/location phù hợp**, các client/edge probe đại diện và một view tổng hợp có khả năng drill-down. Không dùng nhãn location chứa định danh cá nhân.

### 15.3. Retry, timeout và tính đúng đắn

HTTP retry có thể làm tỷ lệ request attempts tăng, nhưng một người dùng chỉ gửi một thao tác logic. Nếu SLI cần đo **user intents**, phải tách **logical operation ID** và attempts trong event store/logs; không dùng một counter attempts làm đại diện giao dịch cuối.

Tương tự, worker xử lý cùng job ba lần sau timeout không có nghĩa ba job nghiệp vụ đã thất bại. Nên có cả **attempt-level diagnostics** và **terminal outcome SLI**.

### 15.4. Preview và staging

Ở preview, không có traffic người dùng thật là bình thường. SLI thích hợp có thể là **time-to-ready**, synthetic route success và kết quả smoke test. CPU cao khi chạy test không tự làm preview “đỏ” nếu vẫn phục vụ mục tiêu; tuy nhiên resource quota phải được quản lý để không ảnh hưởng tenant khác.

### 15.5. Data pipelines

Batch process chạy thành công nhưng ghi dữ liệu bị thiếu cột hoặc trễ 12 giờ. Resource metrics và exit code có thể xanh; **data freshness/completeness** vẫn đỏ. Cần test chất lượng dữ liệu và số liệu nghiệp vụ làm nguồn cho SLI.

## 16. Thiết kế golden path để luôn có cả hai nhóm tín hiệu

Một IDP tự phục vụ không nên bắt từng team nhớ instrument cả SLI và resource metrics thủ công.

### 16.1. Hợp đồng telemetry profile

~~~yaml
# Khung hợp đồng khái niệm, không phải schema của công cụ cụ thể.
observabilityProfile:
  id: http-service-user-health-v2
  scope:
    serviceIdentity: verified-catalog-entity
    environments: [dev, staging, production, preview]

  userBehavior:
    requestCounter:
      metric: idp_http_requests_total
      labels: [routeTemplate, method, statusClass]
    requestDuration:
      metric: idp_http_request_duration_seconds
      type: histogram
      unit: s
    eligibleRequestDefinition: service-owned-and-reviewed
    syntheticJourney:
      profile: http-smoke
      requiredForProduction: true
    slo:
      owner: service-team
      sourcedFrom: service-catalog

  resourceHealth:
    cpuUsage: platform-agent
    cpuThrottling: platform-agent
    memoryWorkingSet: platform-agent
    podReadiness: kubernetes-observer
    dependencyDuration: otel-instrumentation

  correlation:
    structuredLogs: true
    distributedTraces: true
    traceIdInLogs: when-present
    deploymentMarkers: trusted-ci-cd

  reliability:
    telemetryPipelineHealth: required
    distinguishNoDataFromZero: true
    prohibitUserIdAsMetricLabel: true

  discovery:
    serviceCatalogDashboard: generated
    resourceDrilldown: generated
    logSearchLink: generated
    traceSearchLink: generated
    runbookLink: required-for-production
~~~

Các giá trị như `requiredForProduction: true` và `eligibleRequestDefinition` là lựa chọn thiết kế của platform; chúng chỉ có hiệu lực khi generator/validator triển khai đúng. Cần version hóa profile, kiểm thử metric names, đơn vị và labels thực tế.

### 16.2. Quy trình từ template tới dashboard

~~~mermaid
flowchart TD
    A["Developer tạo service từ golden path"] --> B["Catalog xác lập service ID, owner, environment"]
    B --> C["Template cài instrumentation + telemetry profile"]
    C --> D["Deploy + runtime metadata / collector"]
    D --> E["App metrics: outcome, traffic, latency"]
    D --> F["Platform metrics: node, pod, saturation"]
    E --> G["Dashboard: user-facing health"]
    F --> H["Drilldown: resource diagnosis"]
    G --> I["Logs / traces / SLO / runbook"]
    H --> I
    I --> J["Post-deploy checks + ownership"]
~~~

**Service catalog** nên là điểm vào cho đúng dashboard/owner/environment. Đường dẫn log và trace phải được phân quyền tại backend; biết catalog ID hoặc trace ID không cho phép đọc dữ liệu của team khác.

### 16.3. Quyền và trách nhiệm

| Công việc | Platform Team | Service team |
|---|---|---|
| Cung cấp RED/USE, SDK, Collector, dashboard profile | Chủ trì chuẩn hóa, hỗ trợ phiên bản | Dùng template và phản hồi |
| Định nghĩa SLI user journey | Cung cấp framework, review | Quyết định hành vi quan trọng, numerator/denominator |
| Thiết lập SLO/error budget | Cung cấp công cụ và policy | Xác nhận mục tiêu, owner/runbook |
| Resource/telemetry pipeline health | Cung cấp chỉ số và cảnh báo nền tảng | Dùng để điều tra và capacity |
| Business correctness/freshness metrics | Cung cấp ví dụ chống đếm trùng | Sở hữu nguồn dữ liệu và ý nghĩa |
| RBAC/retention/PII protection | Chính sách nền tảng | Không đưa bí mật vào signals |
| Incident response | Escalation theo loại lỗi, hỗ trợ platform | Sở hữu triệu chứng dịch vụ theo on-call |

Khi app SLI đỏ do gateway/cluster chung, service owner có thể là người phát hiện trước; Platform Team chịu trách nhiệm xử lý các lỗi thuộc nền tảng theo quy trình chung. Cần một **đường chuyển giao có bằng chứng** thay vì “CPU của tôi xanh nên không phải đội tôi”.

## 17. Không có dữ liệu: vấn đề quan sát cần được xử lý riêng

Một dashboard cần biểu diễn ít nhất các trạng thái:

| Kết quả quan sát | Ý nghĩa có thể | Hiển thị đúng |
|---|---|---|
| Có traffic, SLI đạt | Có bằng chứng hành vi đạt | “Đạt” với thời gian cập nhật và sample |
| Có traffic, SLI không đạt | Có bằng chứng suy giảm | “Vi phạm/ảnh hưởng” kèm route/region |
| Không có traffic theo mô hình bình thường | Có thể bình thường với batch/staging | “Không đủ traffic để đánh giá” |
| Synthetic probe thất bại, app metrics không có | Có thể outage trước app | “External check failed”, điều tra edge |
| Collector/exporter lỗi | Pipeline mất tín hiệu | “Telemetry degraded/unavailable” |
| Query lỗi hoặc backend timeout | Chưa biết sức khỏe dịch vụ | “Dữ liệu chưa sẵn sàng”, có đường retry |
| Một subset labels biến mất sau deploy | Có thể schema/identity drift | Cảnh báo data quality và mapping |

Một biểu đồ `success rate = 100%` do phép tính lấy 0/0 hoặc denominator được ép thành 1 là rất dễ gây hiểu lầm. Cần test cho **missing-data semantics** trong query và dashboard.

### 17.1. Telemetry của hệ thống observability

Collector/SDK/backend cần phát metrics cho:

- Records received/exported, dropped hoặc rejected.
- Exporter retries/errors, queue fullness và memory/CPU.
- Ingest/query latency, data freshness.
- Service/profile nào mất resource attributes sau deployment.
- Sampling policy và số trace không được giữ theo định nghĩa.
- Tình trạng synthetic probes và quyền đọc của dashboards.

**Audit nghiệp vụ bắt buộc** về phê duyệt/cấp tài nguyên cần độ bền riêng; best-effort logs/traces không thay thế được bằng chứng đó.

## 18. Kiểm thử: mô phỏng lỗi mà dashboard phải diễn giải đúng

Thay vì chỉ kiểm tra chart JSON, IDP cần thử những kịch bản mâu thuẫn giữa resource và user behavior.

| Tình huống | Resource health | User-facing SLI | Kết luận/ứng xử đúng |
|---|---|---|---|
| Happy path có traffic | Ổn | Đạt | Hiển thị bình thường |
| CPU tăng do xử lý hàng loạt | Cảnh báo capacity | Đạt | Không page chỉ vì CPU |
| DB timeout, app CPU thấp | CPU ổn, pool wait tăng | Không đạt | Triage dependency, không scale mù |
| Ingress trả 502 trước khi vào app | Pod Ready | Synthetic/edge thất bại | Phát hiện outage ngoài ứng dụng |
| Pod OOM và restart liên tục | Có lỗi | Có thể không đạt | Kiểm tra tác động, điều chỉnh memory/recovery |
| Một region mất kết nối | Region còn lại khỏe | User SLI một vùng đỏ | Phân rã theo region |
| Endpoint trả 200 nhưng `success=false` | Tài nguyên bình thường | Business outcome không đạt | Chỉ số correctness phát hiện lỗi |
| API tạo job trả 202, job thất bại | API khỏe | Time-to-ready/terminal SLI đỏ | Theo dõi workflow đến kết quả |
| Queue depth 0 do producer lỗi | Worker nhàn rỗi | End-to-end completion đỏ | Không kết luận queue khỏe |
| Worker retry nhiều lần nhưng hoàn tất trong hạn | CPU có thể cao | Terminal SLI đạt | Tách attempt metrics và outcome |
| Scheduled batch không chạy đúng lịch | Process có thể không tồn tại vào lúc xem | Freshness SLI đỏ | Phát hiện missed schedule |
| App không có traffic trong staging | CPU thấp | Chưa đủ dữ liệu | Dùng synthetic probe, không tự 100% |
| Traces bị sampling loại | Không liên quan | Có thể vẫn đạt/không đạt | Không xem thiếu trace là thiếu request |
| Collector mất kết nối | App tiếp tục chạy | Không đủ quan sát | Cảnh báo telemetry outage |
| Metric name đổi sau upgrade | Resource có thể vẫn khỏe | Dashboard query trống | Contract test phát hiện mapping drift |
| Team khác mở dashboard | Không liên quan | Không liên quan | Backend từ chối/giới hạn dữ liệu |
| Service đổi owner | Không ảnh hưởng app | Không ảnh hưởng trực tiếp | Alert routing theo owner hiện hành |
| Preview hết TTL | Pod bị xóa đúng ý định | Preview lifecycle đạt nếu cleanup đúng | Không báo production outage |

### 18.1. Một bộ kiểm thử tích hợp tối thiểu

Với golden path HTTP API + worker:

1. Deploy service staging, bảo đảm catalog ID, env và instrumentation chính xác.
2. Phát synthetic request 2xx có hậu điều kiện hợp lệ.
3. Tạo 5xx giả lập từ app và xác minh error metric/log/trace.
4. Gây 502 từ ingress **trước app**, xác minh black-box/edge check phát hiện.
5. Tạo DB connection wait, xác minh latency SLI giảm dù CPU thấp.
6. Tạo CPU-bound load không ảnh hưởng SLI, xác minh alert classification không page người dùng giả.
7. Gây timeout worker sau `202`, xác minh time-to-ready và terminal outcome phản ánh thất bại.
8. Kiểm tra trace correlation và log redaction bằng credential giả.
9. Tạm dừng exporter/Collector trong test, xác minh pipeline health cảnh báo và dashboard không biến `No Data` thành “đạt”.
10. Đổi label/schema của một metric trong môi trường test, xác minh contract test phát hiện.
11. Dùng hai actor/tenant khác nhau để kiểm thử RBAC.
12. Kiểm tra runtime profile theo preview hoặc scheduled job không đánh giá sai việc “không có traffic”.

**Tiêu chí đạt:** quan sát được **đúng triệu chứng, đúng thời gian và đúng phạm vi người dùng**, đồng thời có đường tới tài nguyên liên quan để điều tra. Chỉ thấy CPU chart thay đổi không đủ để chứng minh giải pháp hoạt động.

## 19. Chẩn đoán theo giả thuyết, không tìm một metric “thần kỳ”

Khi service SLI không đạt, một quy trình điều tra gọn có thể như sau:

~~~text
1. Tín hiệu user-facing có đáng tin không?
   - Traffic/denominator đủ?
   - Synthetic/RUM hoặc business outcome có xác nhận?
   - Telemetry pipeline có khỏe?

2. Phạm vi ảnh hưởng?
   - Route, region, version, tenant, user journey
   - Bắt đầu từ mốc deploy/config nào?

3. Yêu cầu đã đi qua đâu?
   - Edge -> app -> DB/queue/downstream -> worker
   - Trace/log nào có liên quan?

4. Resource nào có saturation/error cùng khoảng thời gian?
   - CPU throttling, OOM, connection pool, queue age
   - Đó là nguyên nhân, hệ quả hay chỉ tương quan?

5. Cần hành động gì?
   - Giảm tác động bằng rollback/limit/feature flag/runbook phù hợp
   - Điều phối đúng owner, xác minh SLI sau xử lý
   - Ghi lại giả thuyết, bằng chứng và việc cải thiện lâu dài
~~~

Quy trình này giảm hai cực đoan:

- **“Tài nguyên xanh nên ứng dụng không có lỗi.”** Sai vì thiếu outside-in và business outcomes.
- **“SLI đỏ nên phải tăng tài nguyên.”** Sai vì lỗi có thể do code, dữ liệu, policy, dependency, edge hoặc thay đổi giao thức.

Khi quyết định scale/rollback, cần phân quyền và guardrail của IDP. Dashboard hỗ trợ chẩn đoán; **không phải giấy phép bỏ qua quy trình phê duyệt hoặc làm thao tác phá hủy**.

## 20. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Dùng CPU/RAM làm trạng thái sức khỏe chung | Bỏ sót lỗi giao dịch và latency | User-facing SLI đứng đầu dashboard |
| Coi `pod Ready` là “người dùng khỏe” | Không thấy edge/logic/dependency errors | SLI, synthetic và hậu điều kiện |
| Chỉ đo server 5xx trong app | Không thấy request bị chặn trước app | Edge metrics và black-box |
| Chỉ dùng HTTP 200 làm “thành công” | Business logic có thể thất bại | Outcome metric có định nghĩa |
| Đếm job `202 Accepted` là hoàn tất | Tô xanh workflow bị kẹt | Terminal result/time-to-ready SLI |
| Page khi CPU > 80% trong 1 phút | Alert fatigue | Page theo tác động/burn; capacity warning riêng |
| CPU bình quân thấp là đủ | Một pod hoặc pool có thể quá tải | Per-component saturation/drill-down |
| Lấy trung bình p95 các pod | SLI latency sai | Tổng hợp histogram đúng ngữ nghĩa |
| Đưa request ID vào metric labels | Cardinality/chi phí và rò dữ liệu | Logs/traces cho ID, metrics cho labels hữu hạn |
| Không định nghĩa denominator | Error ratio vô nghĩa | Eligible request policy và test |
| Coi 0 traffic là 100% availability | Che edge outage/no-data | Traffic, probes, missing-data state |
| Liveness check mọi dependency | Restart storm khi dependency lỗi | Probe theo mục đích, external SLI riêng |
| RUM/probe chỉ chạy từ một điểm đo | Bỏ sót vùng người dùng | Vị trí/scope đại diện, breakdown |
| Không kiểm tra pipeline telemetry | Dashboard trống được hiểu thành phục hồi | Collector/ingest health |
| Lẫn staging với production | Sai SLO và incident impact | Catalog ID + environment scope |
| Không có owner/runbook | Alert không ai nhận hoặc khó xử lý | Owner resolver và escalation |
| Resource green được dùng làm căn cứ phê duyệt production | Bỏ qua guardrail về khả năng phục vụ | Admission policy, smoke test và readiness criteria |
| Không có business correctness | “200 OK” che lỗi dữ liệu | Event/job-based correctness SLI |

## 21. Checklist áp dụng cho golden path mới

Trước khi công bố một action tạo dịch vụ mới trên service catalog, hãy xác nhận:

1. **Hành vi người dùng:** hành trình quan trọng là gì, kết quả nào là “good”?
2. **SLI:** numerator, denominator, time window và các trường hợp loại trừ đã được định nghĩa chưa?
3. **SLO:** owner có xác nhận mục tiêu theo mức quan trọng/môi trường không?
4. **Resource health:** CPU, throttling, memory, pool, pod và dependency metrics có đủ để chẩn đoán không?
5. **Outside-in:** có synthetic/edge/RUM hoặc business measurement phù hợp để thấy lỗi trước app không?
6. **Health probes:** liveness/readiness/startup có đúng mục đích, không gây restart storm không?
7. **Dashboard:** panel user-facing đứng trước diagnostic; có link tới logs/traces/runbook không?
8. **No Data:** dịch vụ ít traffic và telemetry outage được biểu diễn khác lỗi service không?
9. **Workload profile:** HTTP, worker, batch, preview có SLI và dashboards phù hợp không?
10. **Identity:** service/owner/environment có gắn theo nguồn đáng tin và không lẫn tenant không?
11. **Metrics:** label allowlist, histogram unit, query semantics và contract version được kiểm tra chưa?
12. **Alerts:** user impact, capacity risk và telemetry failure được phân loại đúng chưa?
13. **Bảo mật:** logs/traces/RUM có loại secret và dữ liệu cá nhân không cần thiết, quyền xem được bảo vệ không?
14. **Post-deploy validation:** có synthetic fault E2E chứng minh dashboard phân biệt resource và user behavior không?
15. **Vòng đời:** upgrade template/metric contract có thể rollback, có người chịu trách nhiệm không?

### Bài tập thực hành: một lần deploy gây “xanh CPU, đỏ khách hàng”

Đội nền tảng tạo golden path cho `billing-api` gồm HTTP API và `invoice-worker`. Một bản deploy mới khiến một số thanh toán không hoàn tất. Kubernetes cho thấy `4/4 Ready`; CPU trung bình 23% và memory ổn. Tại cùng thời điểm, một nhóm người dùng nhận timeout và worker queue bắt đầu tích tụ.

Hãy xử lý năm tình huống:

**A — Lỗi ở ingress:** app request counter giảm còn 0, nhưng synthetic HTTP từ ngoài cluster nhận 502. Giải thích vì sao **server 5xx rate có thể không phản ánh outage** và cần dữ liệu nào để xác nhận.

**B — Pool kết nối database cạn:** CPU thấp, DB connection wait tăng, p95 latency chạm 2 giây. Đề xuất sequence điều tra từ SLI → trace → pool metrics, và giải thích vì sao scale pod mù quáng có thể làm vấn đề tệ hơn.

**C — HTTP 202 nhưng worker thất bại:** tạo request vẫn nhanh, song job không hoàn tất. Viết SLI đo terminal success/time-to-ready thay vì chỉ HTTP success.

**D — Worker đang backlog nhưng người dùng chưa nhận thấy:** phân biệt **rủi ro saturation** với **sự cố user-facing**, đề xuất alert severity, action và ngưỡng gắn với deadline nghiệp vụ.

**E — Collector mất kết nối:** dashboard không có latency data. Nêu cách chứng minh đây là **sự cố telemetry** thay vì tự khẳng định dịch vụ đã khỏe.

Đầu ra bài tập nên có: một bảng **resource metric → giả thuyết → user-facing SLI → bằng chứng xác minh → hành động**, định nghĩa hai SLI với mẫu số rõ ràng, sơ đồ luồng truy vấn logs/traces, một dashboard 6–8 panel ưu tiên hành vi người dùng và ít nhất tám kiểm thử fault-injection. Đánh giá thành công khi người mới vào team có thể **nhận diện đúng triệu chứng và chuyển tới nhóm có trách nhiệm** mà không chỉ dựa vào màu xanh của CPU hoặc pod.

**Sức khỏe tài nguyên cho biết hệ thống có dấu hiệu đủ năng lực để vận hành; hành vi dịch vụ cho biết người dùng có thực sự nhận được giá trị mong đợi.** Một IDP tốt cung cấp **cả hai góc nhìn trong cùng golden path**, dùng SLI/SLO để đánh giá tác động, resource telemetry để chẩn đoán, và black-box/business measurements để bù điểm mù. Nhờ đó, nhóm phát triển không còn đánh đồng “hạ tầng đang chạy” với “dịch vụ đang phục vụ tốt”, còn Platform Team có thể vận hành, cảnh báo và cải thiện trải nghiệm theo bằng chứng.
