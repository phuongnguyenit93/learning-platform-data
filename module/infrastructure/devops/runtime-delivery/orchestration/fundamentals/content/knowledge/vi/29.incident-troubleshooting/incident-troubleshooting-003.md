# Ứng dụng liên tục khởi động lại do lỗi tiến trình hoặc kiểm tra sức khỏe

Một Pod có thể được tạo thành công nhưng container bên trong liên tục thoát rồi khởi động lại. Kubernetes thường hiển thị trạng thái Waiting với reason CrashLoopBackOff sau nhiều lần container kết thúc và được thử chạy lại. Trạng thái này mô tả cơ chế lùi thời gian trước lần khởi động tiếp theo; nó không phải nguyên nhân gốc.

Ứng dụng có thể restart vì tiến trình chính tự thoát, lỗi cấu hình, thiếu dependency, bị OOM kill, nhận tín hiệu dừng, hoặc bị liveness/startup probe đánh giá là không khỏe. Readiness probe cũng có thể thất bại nhưng tác động khác: Pod bị loại khỏi endpoint phục vụ traffic, còn container không bị restart chỉ vì readiness fail.

Muốn xử lý đúng, cần xác định container nào restart, lần chạy trước kết thúc vì điều gì, probe nào thất bại, sự kiện nào xảy ra ngay trước thời điểm đó và liệu vấn đề có xuất hiện đồng thời trên nhiều Pod/node hay không. Sau khi xác định nguyên nhân, mới thay đổi cấu hình, tài nguyên hoặc ứng dụng và kiểm tra lại bằng rollout cùng tín hiệu sức khỏe.

Trong module **DevOps Orchestration Fundamentals**, người học tìm hiểu cách Kubernetes quản lý vòng đời Pod, tự phục hồi, kiểm tra sức khỏe và trạng thái mong muốn. Bài học này tập trung vào ứng dụng liên tục khởi động lại do lỗi tiến trình hoặc kiểm tra sức khỏe, từ đó xây dựng quy trình điều tra và khôi phục có kiểm soát.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt container restart, Pod replacement và trạng thái CrashLoopBackOff.
- Đọc termination reason, exit code, restart count và log của lần chạy trước.
- Phân biệt tác động của startup, readiness và liveness probe.
- Xác định lỗi ứng dụng, cấu hình, dependency, OOM và CPU throttling.
- Đánh giá probe path, port, timeout, period và failure threshold.
- Dùng kubectl describe, logs, events và resource metrics để khoanh vùng.
- Chọn biện pháp khôi phục an toàn, tránh che giấu lỗi hoặc tạo restart loop mới.
- Xác minh ứng dụng ổn định sau thay đổi bằng readiness, SLI và rollout status.

## 1. Hiểu đúng hiện tượng restart

Kubernetes quản lý Pod thông qua các controller. Với Deployment, ReplicaSet controller cố gắng duy trì số Pod mong muốn. Trong một Pod, kubelet quản lý vòng đời container theo Pod specification và restart policy.

Có hai hiện tượng dễ nhầm:

**Container restart trong cùng Pod:** container kết thúc, kubelet khởi động lại container theo restartPolicy. Pod UID thường không đổi, restart count của container tăng. Pod có thể hiển thị CrashLoopBackOff trong cột STATUS khi lần khởi động kế tiếp đang bị trì hoãn.

**Pod bị thay thế:** Pod cũ bị xóa hoặc mất node, Deployment/ReplicaSet tạo Pod mới. Pod mới có UID khác và restart count thường bắt đầu lại từ đầu. Số lần restart của container trong Pod mới không phản ánh toàn bộ lịch sử của Pod cũ.

CrashLoopBackOff là trạng thái chờ do Kubernetes áp dụng backoff sau nhiều lần container khởi động rồi thoát. Thời gian chờ tăng dần và có giới hạn theo cơ chế kubelet; giá trị cụ thể có thể phụ thuộc phiên bản và cấu hình. Không nên chỉ xóa Pod để xử lý: nếu nguyên nhân vẫn còn, Pod mới có thể lặp lại cùng lỗi.

### Các trạng thái cần phân biệt

| Trạng thái/Reason | Ý nghĩa thường gặp | Hướng kiểm tra |
|---|---|---|
| CrashLoopBackOff | Container liên tục thoát; kubelet đang chờ trước lần restart tiếp theo | Last termination state, exit code, logs --previous, Events |
| Error | Container hoặc tiến trình kết thúc với lỗi | Exit code và log |
| OOMKilled | Container bị hệ thống kết thúc do vượt giới hạn memory hoặc áp lực memory liên quan | Memory limit, usage, OOM event và node pressure |
| ImagePullBackOff | Không kéo được image; container chưa chạy thành công | Image name/tag/digest, registry, credentials và network |
| CreateContainerConfigError | Không tạo được container do cấu hình tham chiếu sai hoặc thiếu | Secret, ConfigMap, volume và Pod Events |
| RunContainerError | Runtime không tạo/chạy được container | Kubelet/runtime Events và node health |
| Completed | Container kết thúc mã 0; có thể là hành vi đúng của Job | Workload controller và restartPolicy |
| Pod Pending | Pod chưa được schedule hoặc chưa hoàn tất chuẩn bị | Scheduler Events, quota, node capacity và volume |

Một container trong Pod có thể restart trong khi Pod phase vẫn là Running. Vì vậy, không chỉ nhìn Pod phase; hãy xem container state và restart count.

## 2. Quy trình điều tra ban đầu

Khi nhận cảnh báo restart, trước tiên ghi nhận phạm vi và mốc thời gian:

1. Sự cố chỉ xảy ra với một container, một Pod, một Deployment hay nhiều workload?
2. Restart bắt đầu sau lần deploy, đổi ConfigMap/Secret, nâng cấp node hay thay đổi dependency nào?
3. Container restart trong cùng Pod hay Pod liên tục bị thay thế?
4. Restart count tăng liên tục hay chỉ tăng một lần sau rollout?
5. Ứng dụng có mất traffic, tăng latency hoặc error rate không?
6. Có node pressure, eviction, OOM hoặc lỗi network/storage cùng thời điểm không?

Lấy trạng thái:

~~~bash
kubectl get pods -n shop -o wide
kubectl get pods -n shop -w
kubectl get deployment catalog -n shop
kubectl describe pod <pod-name> -n shop
kubectl get events -n shop --sort-by=.lastTimestamp
~~~

Xem trạng thái container, lần kết thúc gần nhất và restart count:

~~~bash
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restart="}{.restartCount}{" state="}{.state}{" lastState="}{.lastState}{"\n"}{end}'
~~~

Nếu Pod có init container hoặc nhiều sidecar, kiểm tra từng container. Một sidecar restart có thể không làm ứng dụng chính restart; ngược lại, sidecar lỗi có thể làm workload mất khả năng phục vụ.

### Đọc log của lần chạy trước

Lệnh logs thông thường đọc container instance hiện tại. Khi container đã restart, log quan trọng có thể nằm ở instance trước:

~~~bash
kubectl logs <pod-name> -n shop -c catalog --previous
kubectl logs <pod-name> -n shop -c catalog --timestamps
~~~

Tham số --previous yêu cầu log của instance trước gần nhất nếu kubelet còn giữ và cung cấp được. Nếu container đã restart nhiều lần, log chỉ có thể bao phủ lần trước, không phải toàn bộ lịch sử. Hãy dùng log tập trung để tìm các lần cũ hơn.

Nếu container thoát quá nhanh trước khi ghi log, kiểm tra entrypoint, command/args, file permission, mounted configuration và runtime Events. Với ứng dụng có nhiều process, xác định process nào là PID 1 và process nào chịu trách nhiệm giữ container sống.

## 3. Diễn giải exit code và termination reason

Exit code giúp hình thành giả thuyết, nhưng không tự chứng minh nguyên nhân. Kết hợp exit code với reason, signal, log và Events.

| Exit code/reason | Diễn giải thường gặp | Cần xác minh |
|---|---|---|
| 0 / Completed | Tiến trình kết thúc bình thường | Container có phải workload chạy một lần hay server phải chạy liên tục? |
| 1 | Ứng dụng báo lỗi chung | Stack trace, config, dependency và startup validation |
| 2 | Lỗi sử dụng tham số hoặc cú pháp ở một số chương trình | Command, args và entrypoint |
| 126 | Không thể thực thi command trong một số shell | Permission, filesystem mount và executable bit |
| 127 | Không tìm thấy command | Image, PATH, command/args và package |
| 137 | Tiến trình bị SIGKILL | OOMKilled, node pressure, timeout khi force terminate hoặc thao tác kill |
| 139 | SIGSEGV trong nhiều môi trường Unix | Native library, memory corruption và crash dump |
| 143 | SIGTERM | Rollout, deletion, eviction, shutdown hoặc graceful termination |

Exit code 137 thường xuất hiện khi container bị OOM kill, nhưng không nên kết luận chỉ từ con số này. Xem lastState.terminated.reason, message, finishedAt, Pod Events và node memory pressure. Exit code 143 thường biểu thị SIGTERM; nếu xuất hiện trong rollout hoặc scale-down, có thể là quá trình dừng bình thường.

Với Pod do Deployment quản lý, restartPolicy thường là Always: ngay cả khi process thoát mã 0, kubelet vẫn khởi động lại container. Với Job, restartPolicy thường là OnFailure hoặc Never để Job controller có thể ghi nhận lần hoàn tất hoặc tạo lần chạy lại theo chính sách. Vì vậy, exit code 0 không tự động có nghĩa container thuộc Deployment sẽ dừng vĩnh viễn.

Xem nhanh termination state:

~~~bash
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" reason="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{" signal="}{.lastState.terminated.signal}{" finished="}{.lastState.terminated.finishedAt}{"\n"}{end}'
~~~

## 4. Phân biệt ba loại probe

Kubernetes có ba probe chính. Cả ba đều kiểm tra sức khỏe container, nhưng phục vụ mục tiêu khác nhau.

### Startup probe

Startup probe dành cho ứng dụng cần thời gian khởi động dài hoặc có quá trình khởi tạo biến động. Khi startup probe được cấu hình, Kubernetes chưa chạy liveness và readiness probe cho container cho đến khi startup probe thành công.

Nếu startup probe thất bại đủ số lần liên tiếp theo failureThreshold, kubelet xem container khởi động không thành công và restart container. Điều này ngăn liveness probe đánh giá ứng dụng quá sớm trong lúc JVM, cache, migration hoặc dữ liệu ban đầu đang được nạp.

### Readiness probe

Readiness probe xác định container có sẵn sàng nhận traffic hay không. Khi readiness fail, Pod được đánh dấu không Ready và endpoint phục vụ có thể bị loại khỏi Service. Readiness failure tự nó không restart container.

Readiness phù hợp để phản ánh ứng dụng đã mở listener, nạp cấu hình cần thiết và có thể xử lý request theo hợp đồng phục vụ. Nếu ứng dụng tạm thời quá tải hoặc đang khởi tạo, readiness có thể fail trong khi tiến trình vẫn sống.

### Liveness probe

Liveness probe xác định container có còn ở trạng thái có thể tự phục hồi hay không. Nếu liveness fail liên tục đến ngưỡng, kubelet restart container. Liveness nên phát hiện trạng thái tiến trình bị treo, deadlock hoặc không thể tiếp tục xử lý.

Không nên dùng liveness để kiểm tra trực tiếp mọi dependency bên ngoài như database, payment API hoặc DNS. Nếu dependency tạm thời lỗi, liveness của tất cả Pod có thể cùng fail và restart đồng loạt, làm tăng tải khởi động hoặc gây cascading failure. Hãy dùng readiness hoặc cơ chế xử lý dependency trong ứng dụng cho những tình huống đó.

### So sánh tác động

| Probe | Câu hỏi | Khi thất bại |
|---|---|---|
| Startup | Ứng dụng đã hoàn tất khởi động chưa? | Restart container nếu vượt ngưỡng |
| Readiness | Container có nên nhận traffic lúc này không? | Đánh dấu Pod không Ready; không restart chỉ vì probe này |
| Liveness | Tiến trình có còn hoạt động và tự phục hồi được không? | Restart container nếu vượt ngưỡng |

## 5. Cấu hình probe hợp lý

Ví dụ Deployment cho một HTTP API có startup chậm:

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
          image: registry.example.com/shop/catalog:2.4.1
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~

Với startup probe ở ví dụ này, ứng dụng có tối đa khoảng 300 giây kiểm tra thất bại liên tiếp trước khi bị xem là khởi động không thành công; thời gian thực tế còn phụ thuộc thời điểm bắt đầu probe và timeout. Khi startup thành công, readiness và liveness mới bắt đầu.

Các endpoint trong ví dụ phải có semantics riêng:

- /health/startup trả thành công khi initialization quan trọng đã hoàn tất.
- /health/ready trả thành công khi instance có thể nhận request.
- /health/live trả thành công khi process/event loop còn hoạt động và không bị deadlock.

Không tạo endpoint chỉ luôn trả HTTP 200 nếu nó không phản ánh trạng thái cần kiểm tra. Ngược lại, endpoint liveness cũng không nên gọi sâu qua mọi dependency, vì một dependency lỗi có thể làm restart cả fleet.

### Các tham số probe

| Tham số | Ý nghĩa | Cách cân nhắc |
|---|---|---|
| initialDelaySeconds | Chờ trước lần probe đầu tiên | Có thể dùng khi không có startup probe; startup probe thường rõ ràng hơn cho app khởi động lâu |
| periodSeconds | Khoảng thời gian giữa các lần probe | Cân bằng tốc độ phát hiện và overhead |
| timeoutSeconds | Thời gian tối đa chờ một probe | Phải đủ cho endpoint trong điều kiện tải dự kiến |
| failureThreshold | Số lần thất bại liên tiếp trước khi đánh dấu fail | Tăng nếu có biến động ngắn, nhưng lưu ý phát hiện chậm hơn |
| successThreshold | Số lần thành công liên tiếp để trở lại trạng thái success | Với liveness/startup phải là 1; readiness có thể dùng giá trị lớn hơn |
| terminationGracePeriodSeconds | Thời gian container được phép dừng sau khi bị kết thúc | Đủ cho shutdown, flush dữ liệu và đóng kết nối |

HTTP probe thành công với response status trong dải 200–399. TCP probe thành công nếu có thể mở kết nối đến port. Exec probe thành công nếu command kết thúc với exit code 0. Chọn loại probe phù hợp với ứng dụng; không dùng TCP open port như bằng chứng đầy đủ rằng request nghiệp vụ có thể xử lý.

## 6. Nguyên nhân do tiến trình và cấu hình ứng dụng

Nếu container thoát với exit code khác 0 và probe không phải nguyên nhân kích hoạt restart, điều tra tiến trình trước.

### Command, args và entrypoint

Các lỗi thường gặp:

- Command trỏ đến file không tồn tại trong image.
- Entrypoint shell script không có quyền execute.
- Đường dẫn tương đối phụ thuộc working directory.
- Tham số môi trường bị thiếu hoặc sai định dạng.
- Shell form và exec form làm tín hiệu SIGTERM không đến đúng process.
- Process khởi tạo xong rồi thoát vì chạy ở chế độ one-shot trong khi Deployment yêu cầu server chạy liên tục.

Kiểm tra Pod spec, image metadata và log startup. Nếu cần chạy lệnh debug, ưu tiên ephemeral debug container hoặc image debug tương thích; không sửa thủ công filesystem của container đang chạy như cách khắc phục lâu dài.

### ConfigMap, Secret và file mount

Ứng dụng có thể thoát ngay khi:

- Thiếu biến môi trường bắt buộc.
- Secret key hoặc ConfigMap key không tồn tại.
- File cấu hình sai cú pháp.
- Secret hết hạn hoặc credential bị rotate nhưng ứng dụng chưa nạp lại.
- File mount có owner/permission không phù hợp với user non-root.
- Volume mount che khuất thư mục chứa file mặc định trong image.

Kiểm tra Pod Events, volumeMounts, env/envFrom và tham chiếu Secret/ConfigMap. Không in nội dung Secret ra terminal hoặc log để chẩn đoán; chỉ kiểm tra tên key, sự tồn tại và quyền truy cập bằng quy trình an toàn.

### Dependency chưa sẵn sàng

Ứng dụng có thể exit nếu database, broker, DNS hoặc API ngoài chưa sẵn sàng lúc startup. Xác định ứng dụng có retry với backoff hay thoát ngay. Với server lâu dài, thường nên xử lý dependency tạm thời bằng retry có giới hạn, timeout, circuit breaker và readiness phù hợp thay vì restart vô hạn.

Nếu migration hoặc bootstrap dữ liệu chỉ được phép chạy một lần, tách thành Job hoặc init container có điều kiện rõ ràng. Không đặt công việc one-shot vào process chính của Deployment nếu process kết thúc là hành vi bình thường.

## 7. Nguyên nhân do memory và CPU

### OOMKilled

Container có thể bị kernel kết thúc khi vượt memory limit. Khi đó Kubernetes thường hiển thị reason OOMKilled và exit code 137. Nguyên nhân có thể gồm:

- Memory limit quá thấp so với working set thực tế.
- Leak hoặc cache tăng không giới hạn.
- Concurrency tăng làm nhiều request giữ dữ liệu đồng thời.
- JVM/native memory, buffer hoặc memory ngoài heap không được tính đúng trong sizing.
- Dataset hoặc payload lớn hơn test.
- Một số container trong cùng Pod cùng tiêu thụ memory.

Kiểm tra:

~~~bash
kubectl describe pod <pod-name> -n shop
kubectl top pod <pod-name> -n shop --containers
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restarts="}{.restartCount}{" last="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{"\n"}{end}'
~~~

kubectl top phụ thuộc Metrics Server và cung cấp usage gần thời điểm hiện tại; nó có thể không hiển thị peak memory ngay trước khi OOM. Dùng metrics time series, container runtime metrics, node logs và OOM events để xác định đỉnh sử dụng.

Không tăng memory limit một cách máy móc. Hãy so sánh requests, limits, working set, node allocatable và số replica. Nếu nâng limit khiến tổng memory requests/limits vượt capacity node, cluster có thể gặp áp lực hoặc eviction ở workload khác.

### CPU throttling và probe timeout

CPU limit quá thấp có thể làm ứng dụng bị throttling. Endpoint health phản hồi chậm hơn timeoutSeconds dù process không bị treo. Kết quả có thể là liveness fail và container restart, làm tải tăng thêm khi ứng dụng đang thiếu CPU.

Kiểm tra CPU usage, throttled time, CPU request/limit và latency endpoint health. Nếu ứng dụng cần CPU burst hoặc có startup computation lớn, xem lại requests/limits và capacity node. Không tăng timeout quá cao để che giấu tình trạng CPU thiếu kéo dài.

## 8. Lỗi do probe cấu hình sai

Các lỗi phổ biến:

- Probe chạy trước khi ứng dụng hoàn tất startup.
- HTTP path sai hoặc endpoint chỉ lắng nghe trên localhost trong khi kubelet probe qua Pod IP.
- Probe port không khớp container port thực tế.
- timeoutSeconds quá ngắn so với latency khi tải cao.
- failureThreshold quá thấp, khiến một vài lần chậm ngắn kích hoạt restart.
- Liveness kiểm tra database hoặc API ngoài cluster.
- Readiness luôn trả thành công dù ứng dụng chưa sẵn sàng.
- Endpoint health bị bảo vệ bởi authentication hoặc redirect không phù hợp.
- TLS/protocol của probe không khớp cấu hình listener.
- Probe exec phụ thuộc binary không có trong image tối giản.

Kubelet thực hiện probe từ node đến Pod theo cơ chế Kubernetes; endpoint bind chỉ vào loopback có thể không truy cập được theo cách probe dự kiến. Hãy kiểm tra địa chỉ bind và loại probe.

### Nhận biết probe-triggered restart

Pod Events có thể ghi nhận thông báo tương tự:

- Liveness probe failed.
- Startup probe failed.
- Readiness probe failed.
- Container will be restarted.

Readiness probe failure thường đi kèm trạng thái Pod NotReady nhưng không phải lý do container restart. Nếu restart count tăng, tìm liveness/startup failure hoặc process termination độc lập.

Lệnh:

~~~bash
kubectl describe pod <pod-name> -n shop
kubectl get events -n shop --sort-by=.lastTimestamp
kubectl logs <pod-name> -n shop -c catalog --previous --timestamps
~~~

Đối chiếu timestamp của probe failure với finishedAt của container trước. Nếu container kết thúc trước khi probe thất bại, nhiều khả năng process tự thoát hoặc bị hệ thống kết thúc. Nếu liveness/startup failure xuất hiện trước termination, probe có thể là tác nhân trực tiếp.

## 9. Điều tra theo cây quyết định

~~~mermaid
flowchart TD
    A[Container restart alert] --> B[Check Pod UID and restart count]
    B --> C{Same Pod UID, restart count increases?}
    C -->|No| D[Investigate Pod replacement: rollout, eviction, node loss]
    C -->|Yes| E[Inspect lastState, reason and exit code]
    E --> F{OOMKilled?}
    F -->|Yes| G[Review memory usage, limit, node pressure and leak]
    F -->|No| H{Startup or liveness probe failed?}
    H -->|Yes| I[Review endpoint, timing, timeout and probe semantics]
    H -->|No| J[Review previous logs, command, config and dependencies]
    G --> K[Apply targeted fix and verify rollout]
    I --> K
    J --> K
    D --> K
    K --> L[Check readiness, SLI and restart trend]
~~~

### Ma trận triệu chứng và hướng điều tra

| Triệu chứng | Giả thuyết đầu tiên | Bằng chứng cần tìm |
|---|---|---|
| Restart ngay sau khi start | Command/config/permission lỗi | Log trước, exit code 1/126/127, Events |
| Restart sau khoảng startup cố định | Startup/liveness probe hoặc timeout | Probe Events, startup duration, endpoint latency |
| Restart khi traffic tăng | CPU throttling, OOM, deadlock hoặc dependency saturation | CPU/memory time series, p95/p99, thread/connection pool |
| Restart cùng lúc trên nhiều Pod | Dependency chung, config/secret rollout hoặc node pressure | Event timeline, deployment revision, dependency metrics |
| Chỉ một node có Pod restart | Node/runtime/kernel/disk/memory pressure | Node conditions, kubelet/runtime logs và node events |
| Readiness fail nhưng restart count không tăng | Ứng dụng không sẵn sàng nhận traffic | Readiness endpoint, dependency và queue |
| Exit 137 và OOMKilled | Vượt memory limit hoặc OOM | Last state, container memory peak, node memory |
| Exit 143 trong rollout | SIGTERM khi thay Pod | Deployment revision, rollout event, shutdown log |

## 10. Biện pháp khôi phục an toàn

Sau khi có giả thuyết được hỗ trợ bởi bằng chứng, chọn thay đổi nhỏ nhất có thể kiểm chứng.

### Nếu lỗi nằm ở ứng dụng hoặc cấu hình

- Sửa command/args, entrypoint hoặc permission trong image.
- Sửa key/format của ConfigMap hoặc Secret bằng quy trình quản lý secret an toàn.
- Điều chỉnh retry, timeout và startup behavior để chịu được dependency khởi động chậm.
- Chuyển tác vụ one-shot sang Job hoặc init container nếu phù hợp.
- Build image mới và triển khai qua pipeline/GitOps.

### Nếu lỗi nằm ở probe

- Thêm startup probe cho ứng dụng khởi động lâu.
- Sửa path, port, scheme hoặc địa chỉ bind.
- Điều chỉnh timeout/period/failureThreshold theo latency thực tế.
- Tách semantics readiness khỏi liveness.
- Bỏ dependency bên ngoài khỏi liveness endpoint.
- Kiểm thử endpoint từ góc nhìn kubelet và Pod network.

### Nếu lỗi nằm ở tài nguyên

- Điều chỉnh CPU/memory requests và limits dựa trên số đo.
- Giảm memory footprint hoặc concurrency nếu ứng dụng vượt capacity.
- Tăng capacity node hoặc thay instance type nếu node không đủ tài nguyên.
- Tối ưu connection pool, queue và database query.
- Giữ headroom để rollout và scale-up không làm tất cả Pod cùng bị throttling/OOM.

### Nếu lỗi chỉ xảy ra trên một node

- Kiểm tra Node Ready, MemoryPressure, DiskPressure và PIDPressure.
- Kiểm tra kubelet, container runtime, disk và network.
- Cordon node nếu có bằng chứng node đang gây lỗi lan rộng và cluster còn capacity.
- Drain theo PDB và runbook trước khi sửa hoặc thay node.
- Xác minh Pod ổn định trên node khác trước khi uncordon node đã sửa.

Không xóa hàng loạt Pod hoặc tăng replica ngay khi chưa hiểu nguyên nhân. Nếu lỗi nằm ở database hoặc config chung, tăng replica có thể làm dependency quá tải hơn.

## 11. Kiểm tra rollout và xác nhận sau sửa

Sau khi cập nhật Deployment:

~~~bash
kubectl apply -f catalog-deployment.yaml
kubectl rollout status deployment/catalog -n shop --timeout=5m
kubectl get pods -n shop -l app=catalog -o wide
kubectl get deployment catalog -n shop
kubectl get events -n shop --sort-by=.lastTimestamp
~~~

Kiểm tra:

- Replica Available đạt số lượng mong muốn.
- Pod mới Ready và Service có endpoint phù hợp.
- Restart count không tiếp tục tăng trong khoảng quan sát.
- Log không còn startup exception hoặc probe timeout.
- CPU/memory usage nằm trong mức dự kiến và không có OOM.
- Latency/error rate và request success trở lại SLO.
- Dependency không bị quá tải do retry hoặc scale-out.

Một rollout thành công chỉ chứng minh Deployment controller đã đạt điều kiện rollout theo chiến lược và trạng thái hiện tại. Nó không thay thế kiểm tra nghiệp vụ hoặc theo dõi đủ lâu để phát hiện restart lặp lại.

Nếu bản phát hành mới gây lỗi, có thể rollback:

~~~bash
kubectl rollout history deployment/catalog -n shop
kubectl rollout undo deployment/catalog -n shop
kubectl rollout status deployment/catalog -n shop --timeout=5m
~~~

Nếu GitOps controller là nguồn khai báo có thẩm quyền, hãy revert version trong repository triển khai để tránh controller reconcile ngược lại thao tác rollback trực tiếp bằng kubectl. Rollback image/manifest không tự rollback database migration hoặc external state. Với thay đổi schema, secret và dữ liệu, cần kiểm tra khả năng tương thích ngược trước khi rollback.

## 12. Graceful shutdown và restart loop

Khi kubelet dừng container, runtime thường gửi SIGTERM và chờ hết termination grace period trước khi force kill. Ứng dụng nên:

- Bắt SIGTERM và ngừng nhận request mới.
- Cho request đang xử lý hoàn tất trong giới hạn thời gian.
- Dừng consumer hoặc ngừng lấy message mới.
- Flush log/metric cần thiết và đóng connection.
- Thoát trước khi hết terminationGracePeriodSeconds.

Readiness có thể chuyển sang false khi bắt đầu shutdown để Service ngừng gửi traffic mới. Liveness không nên tiếp tục thất bại trong lúc shutdown có chủ đích. Nếu process không xử lý SIGTERM, Pod có thể kết thúc với exit 137 sau grace period; cần phân biệt tình huống này với OOMKilled.

Một ứng dụng khởi động chậm, probe quá nhạy hoặc dependency chưa sẵn sàng có thể tạo restart loop. Mỗi lần restart lại làm cache lạnh, tăng connection burst và kéo dài thời gian phục hồi. Cần tránh liveness restart khi ứng dụng chỉ đang quá tải tạm thời; readiness và overload control thường phù hợp hơn.

## 13. Các lệnh tham khảo

~~~bash
# Pod, container và node placement
kubectl get pods -n shop -o wide
kubectl get pod <pod-name> -n shop -o yaml
kubectl describe pod <pod-name> -n shop

# Logs
kubectl logs <pod-name> -n shop -c catalog --previous --timestamps
kubectl logs <pod-name> -n shop -c catalog --since=30m

# Events và rollout
kubectl get events -n shop --sort-by=.lastTimestamp
kubectl rollout status deployment/catalog -n shop
kubectl rollout history deployment/catalog -n shop

# Resource
kubectl top pod <pod-name> -n shop --containers
kubectl top nodes
kubectl describe node <node-name>

# Probe và container state trong manifest
kubectl get deployment catalog -n shop -o yaml
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{.status.containerStatuses}'
~~~

Các lệnh top cần Metrics Server. Dữ liệu Events có retention hữu hạn; log tập trung và metrics time series cần thiết khi sự cố đã xảy ra lâu hơn thời gian giữ Events hoặc container logs trên node.

## 14. Những hiểu lầm thường gặp

**CrashLoopBackOff là nguyên nhân.** Đây là trạng thái backoff sau nhiều lần container kết thúc. Cần tìm termination reason, exit code, log và Events.

**Readiness fail làm container restart.** Readiness chỉ điều khiển trạng thái nhận traffic; liveness/startup hoặc process exit mới có thể dẫn đến restart.

**Exit code 137 luôn là OOM.** 137 thường tương ứng SIGKILL; cần xác minh OOMKilled reason và event.

**Tăng failureThreshold luôn sửa được probe.** Ngưỡng lớn hơn chỉ trì hoãn phát hiện lỗi. Nếu endpoint sai hoặc process deadlock, cần sửa nguyên nhân.

**Liveness nên kiểm tra mọi dependency.** Dependency lỗi có thể làm toàn bộ Pod restart đồng loạt. Liveness nên kiểm tra khả năng tự phục hồi của process.

**Xóa Pod sẽ giải quyết CrashLoopBackOff.** Pod mới thường lặp lại lỗi nếu image, config, dependency hoặc probe không thay đổi.

**Pod phase Running nghĩa là ứng dụng khỏe.** Container có thể restart, Pod có thể NotReady hoặc Service không có endpoint dù phase là Running.

**Rollout thành công nghĩa là nghiệp vụ đã phục hồi.** Cần xác minh SLI/SLO, traffic và giao dịch thực tế.

## 15. Checklist xử lý sự cố

Khi container restart liên tục, kiểm tra lần lượt:

1. Ghi nhận namespace, Pod name, Pod UID, container name và thời điểm bắt đầu.
2. Phân biệt container restart với Pod replacement.
3. Xem restart count, current state và lastState.terminated.
4. Đọc log hiện tại và log của lần chạy trước.
5. Đọc Pod Events, đặc biệt probe failure, OOM, mount và scheduling.
6. Xác định startup/readiness/liveness probe nào đang thất bại.
7. Kiểm tra command, args, image, ConfigMap, Secret, volume và permission.
8. Kiểm tra dependency, DNS, network và database.
9. Kiểm tra CPU throttling, memory peak, OOMKilled và node pressure.
10. So sánh các Pod khác cùng revision và node để xác định phạm vi.
11. Áp dụng một thay đổi có mục tiêu hoặc rollback release nếu cần.
12. Theo dõi rollout, restart trend, readiness, latency và error rate sau khôi phục.

## 16. Nguyên tắc vận hành

- **Đi từ bằng chứng:** kiểm tra last termination, exit code, log trước và Events trước khi thay đổi.
- **Phân biệt probe:** startup bảo vệ khởi động; readiness điều khiển traffic; liveness kích hoạt restart.
- **Giữ liveness đơn giản:** kiểm tra process có thể tự phục hồi, không phụ thuộc mọi dịch vụ ngoài.
- **Thiết kế startup phù hợp:** dùng startup probe khi thời gian khởi động dài hoặc biến động.
- **Đặt readiness theo khả năng phục vụ:** không nhận traffic khi instance chưa sẵn sàng.
- **Đo tài nguyên theo thời gian:** dùng metrics lịch sử để phát hiện OOM, throttling và saturation.
- **Xử lý dependency có backoff:** timeout, retry có giới hạn và circuit breaker để tránh restart storm.
- **Dừng container có kiểm soát:** xử lý SIGTERM, drain request và đóng kết nối trước khi hết grace period.
- **Thay đổi có mục tiêu:** sửa đúng image, config, probe hoặc resource; tránh restart hàng loạt khi chưa rõ nguyên nhân.
- **Xác minh sau khôi phục:** rollout, readiness, restart trend và SLI/SLO phải ổn định.

Ứng dụng liên tục khởi động lại là biểu hiện cho thấy tiến trình không duy trì được trạng thái chạy hoặc Kubernetes chủ động restart sau khi health check thất bại. Khi phân biệt đúng container restart với Pod replacement, đọc log của lần chạy trước, kiểm tra termination reason và hiểu tác động riêng của startup, readiness, liveness, người vận hành có thể xác định đúng nguyên nhân. Khôi phục bền vững đòi hỏi sửa process, cấu hình, dependency, probe hoặc capacity theo bằng chứng, rồi xác minh cả trạng thái Kubernetes lẫn trải nghiệm người dùng.
