# Ứng phó tiến trình crash và chu kỳ khởi động lại liên tục

Một ứng dụng có thể chạy ổn định trong nhiều tháng rồi đột ngột thoát ngay khi khởi động. Cơ chế giám sát tự khởi động lại tiến trình để bảo đảm khả dụng, nhưng lần khởi động tiếp theo vẫn thất bại. Trên Kubernetes, tình trạng này có thể được hiển thị là **CrashLoopBackOff**; trên host truyền thống, dịch vụ systemd có thể liên tục chuyển giữa *failed*, *activating* và *restarting*. Hậu quả không chỉ là một alert: request có thể thất bại, độ trễ tăng, replica khỏe bị quá tải, queue tích tụ hoặc dữ liệu nghiệp vụ bị xử lý trùng.

**Mục tiêu ứng phó không phải lập tức đưa restart count về 0.** Mục tiêu là **đánh giá tác động người dùng, thu bằng chứng về lý do tiến trình chấm dứt, giảm thiểu an toàn, kiểm chứng phục hồi thực chất và ngăn lỗi lặp lại**. Xóa pod, tăng replica hoặc khởi động lại hàng loạt khi chưa hiểu nguyên nhân có thể làm mất log quan trọng và khiến sự cố nghiêm trọng hơn.

Đây là bài thuộc chương **Sự cố ứng dụng** của module **DEVOPS_INCIDENT_MANAGEMENT**, chương trình xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục; đồng thời thực hành truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Bài tập trung vào **process crash, container termination, restart storm và crash loop** trong ứng dụng Kubernetes, container và host có process supervisor. Những mốc thời gian, ngưỡng và lệnh bên dưới là ví dụ học tập; quy trình và quyền production phải theo chính sách của tổ chức.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **process crash**, **process exit**, **container restart**, **CrashLoopBackOff**, **Not Ready** và restart do probe hoặc điều phối.
2. Điều tra lỗi ứng dụng, OOM, tín hiệu hệ điều hành, cấu hình, secret, dependency, migration, probe và giới hạn tài nguyên.
3. Thu thập status, exit code, Last State, log lần chạy trước, events, metric và timeline thay đổi mà không làm hỏng chứng cứ.
4. Tổ chức Incident Command và chọn mitigation có **owner, scope, approval, guardrail, rollback và checkpoint**.
5. Xác minh recovery bằng trạng thái tiến trình, capacity, service telemetry **và hành trình nghiệp vụ**, không chỉ bằng pod Running.
6. Diễn tập xử lý crash loop, startup thất bại, OOM, dependency outage, truyền thông và hậu kiểm không đổ lỗi.

## 1. Crash, restart và backoff không giống nhau

| Khái niệm | Bản chất | Điều cần xem |
| --- | --- | --- |
| **Process crash** | Tiến trình kết thúc bất thường do exception, signal hoặc lỗi runtime. | Stack trace, stderr, signal, exit code, coredump có quyền. |
| **Process exit bình thường** | Tiến trình hoàn thành công việc hoặc nhận lệnh dừng hợp lệ. | Loại workload; Job hoàn thành khác service dài hạn. |
| **Container restart** | Container được khởi chạy lại theo restart policy và desired state. | Restart count, lý do chấm dứt, thời điểm, policy. |
| **Crash loop** | Tiến trình khởi động rồi liên tục chấm dứt, không đạt trạng thái ổn định. | Thời gian sống của từng lượt, lỗi lặp, hậu quả. |
| **CrashLoopBackOff** | Kubernetes đang chờ trước lần restart tiếp vì các lần chạy liên tục thất bại. | Waiting reason, Last State, events, previous logs. |
| **Not Ready** | Instance không đạt điều kiện nhận lưu lượng theo readiness probe. | Pod/container có thật sự kết thúc không? |
| **Liveness failure** | Kubelet xác định container không đạt điều kiện liveness theo cấu hình, có thể restart. | Probe events, timeout, startup, tải hệ thống. |
| **ImagePullBackOff** | Image không được kéo thành công; chưa phải app chạy rồi crash. | Registry, image tag/digest, quyền kéo image, events. |
| **CreateContainerConfigError** | Cấu hình cần để tạo container chưa hợp lệ hoặc thiếu. | Secret, ConfigMap, volume, thông báo từ runtime. |

**CrashLoopBackOff là triệu chứng của cơ chế restart, không phải nguyên nhân gốc.** Một Deployment kỳ vọng process sống lâu có thể restart ngay cả khi process exit code 0, còn một Job hoàn thành code 0 lại hoàn toàn bình thường. Phải hiểu workload type và kỳ vọng vòng đời trước khi xác định lỗi.

### Một mô hình vòng lặp điển hình

1. Controller/kubelet tạo container và khởi chạy entrypoint.
2. Ứng dụng tải cấu hình, mở kết nối, nạp cache và khởi động server.
3. Có exception/OOM/kill/probe failure khiến container kết thúc.
4. Runtime ghi trạng thái terminated và reason/exitCode; cơ chế restart cố khởi chạy lại.
5. Lỗi còn tồn tại nên lặp lại; backoff tăng thời gian chờ.
6. Ready capacity giảm, traffic có thể dồn sang replica khỏe hoặc toàn bộ dịch vụ ngừng.

Thời gian backoff không phản ánh mức độ nghiêm trọng nghiệp vụ. Một replica crash nhưng năm replica còn lại khỏe khác hẳn ba replica của một dịch vụ một vùng cùng crash.

## 2. Xác định tác động và phân cấp sự cố

Đừng dùng riêng restart count hoặc số pod CrashLoopBackOff để đặt SEV. Mức ảnh hưởng dựa vào **tín hiệu khách hàng và dịch vụ**, theo ma trận SEV/SLO của tổ chức.

### Bảy câu hỏi ban đầu

1. Dịch vụ và luồng nào chịu ảnh hưởng: login, checkout, tìm kiếm, báo cáo hay worker chạy nền?
2. Bao nhiêu replica mong muốn, bao nhiêu replica **Ready**? Pod lỗi tập trung ở một version/vùng/node hay không?
3. HTTP/gRPC error rate, timeout, p95/p99 và số request thành công thay đổi ra sao?
4. Worker/queue có lag, retry, dead-letter hoặc tác vụ không hoàn tất không?
5. Có dấu hiệu xử lý trùng, sai lệch dữ liệu, thanh toán mơ hồ hoặc rủi ro bảo mật không?
6. Sự cố bắt đầu khi nào, có trùng release, ConfigMap/Secret, limit, probe, node change hoặc dependency outage không?
7. Replica còn sống có đủ capacity và margin nếu traffic tiếp tục tăng không?

| Tình huống | Mức tác động tiềm năng | Hướng ưu tiên |
| --- | --- | --- |
| 1/10 replica restart, dịch vụ ổn, không có tác động người dùng được xác minh. | Có thể là lỗi cần theo dõi, chưa chắc là major incident. | Thu bằng chứng, so sánh replica, kiểm tra khả năng lan rộng. |
| Service chỉ có một replica, process chết trước khi Ready. | Ngừng toàn bộ khả năng phục vụ. | Kích hoạt incident theo policy và bảo đảm kênh điều phối. |
| Tất cả pod release mới crash, một số release cũ còn khỏe. | Khả năng mất capacity hoặc lỗi trên phần traffic mới. | Xem xét giữ bản ổn định, pause/rollback có kiểm soát. |
| Restart storm kèm memory pressure và HPA liên tục mở rộng. | Có thể khuếch đại dependency overload và node pressure. | Kiểm tra memory, quota, load trước khi scale thêm. |
| Worker crash sau ghi DB nhưng trước ack. | Nguy cơ dữ liệu trùng ngay cả khi API khỏe. | Ưu tiên xác minh idempotency, Data/Business Owner. |

**Sự cố ứng dụng không nhất thiết chỉ đo bằng HTTP 5xx.** Với hệ thống thanh toán, một lần xử lý trùng dữ liệu có thể nghiêm trọng hơn nhiều request lỗi được phép retry an toàn.

## 3. Bản đồ nguyên nhân khả dĩ

~~~mermaid
flowchart TD
    A["Tiến trình chết hoặc restart liên tục"] --> B{"Có thực sự start rồi exit?"}
    B -- "Không" --> C["Image, command, mount, config, permission, scheduling"]
    B -- "Có" --> D["Last State + previous logs + events"]
    D --> E{"Dấu hiệu nổi bật"}
    E -- "Stack trace, abort, segfault" --> F["Code, runtime, native library"]
    E -- "OOM, signal kill" --> G["Memory limit, node pressure, signal source"]
    E -- "Probe failures" --> H["Startup/liveness, latency, health endpoint"]
    E -- "Kết nối/config lỗi" --> I["DB, DNS, TLS, secret, schema, filesystem"]
    E -- "Không rõ" --> J["Host/runtime logs, recent change, correlation"]
    C --> K["TL tổng hợp giả thuyết và phản chứng"]
    F --> K
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L["IC điều phối mitigation có quyền, guardrail, checkpoint"]
    L --> M["Kiểm chứng tiến trình + dịch vụ + nghiệp vụ"]
~~~

### Nguyên nhân thuộc ứng dụng/runtime

Exception chưa xử lý khi startup, panic, lỗi import, assertion, segmentation fault của thư viện native, process tự gọi exit khi cấu hình không hợp lệ, hoặc shutdown handler sai khi nhận tín hiệu kết thúc.

### Nguyên nhân thuộc cấu hình và triển khai

Image sai entrypoint; thư viện, file, quyền execute hoặc working directory không phù hợp; env/secret thiếu; volume mount sai; config mới không tương thích; feature flag kích hoạt code path có lỗi; migration thay schema hoặc message format.

### Nguyên nhân thuộc tài nguyên

Memory limit quá thấp, spike/heap leak, quá nhiều request đồng thời, CPU throttle làm timeout probe, file descriptor/threads bị cạn, ephemeral storage hết dung lượng, node memory pressure hoặc eviction. **Không phải mọi áp lực tài nguyên đều là OOM.**

### Nguyên nhân thuộc dependency và nền tảng

DB/queue/cache/DNS/identity provider lỗi khiến app fail-fast; connection storm khi mọi pod cùng khởi động; probe nhầm lẫn “dependency chậm” với “process cần bị kill”; rollout, node drain, lệnh quản trị hoặc restart policy tác động từ bên ngoài.

## 4. Tổ chức ứng cứu trong những phút đầu

Với sự cố tác động dịch vụ, **Incident Commander (IC)** cần giữ mục tiêu chung và tốc độ ra quyết định. Technical Lead (TL) tổng hợp kỹ thuật; các nhánh điều tra có owner rõ, tránh mọi người đồng thời xóa pod hoặc thay cấu hình.

| Vai | Trách nhiệm |
| --- | --- |
| **IC** | Công bố incident/SEV, tác động, mục tiêu, phân vai, checkpoint, escalations, trạng thái và truyền thông phối hợp. |
| **TL** | Nhận dữ kiện từ các nhánh, kiểm tra giả thuyết, chọn phương án, điều kiện dừng và recovery DoD. |
| **App Lead** | Previous logs, stack trace, code path, release/feature/config, tính tương thích rollback. |
| **Platform/SRE Lead** | Pod state, events, probe, node/cgroup resource, rollout, ready capacity. |
| **Dependency/Data Owner** | DB/queue, schema, dữ liệu giao dịch, retry, tính đúng đắn và quyền rủi ro. |
| **Operator** | Preflight, readback, thay đổi production trong quyền, ghi change ID và kết quả. |
| **Communications Lead** | Trạng thái cho Support/khách hàng/lãnh đạo, lịch cập nhật, thông điệp được duyệt. |
| **Scribe/Task Tracker** | Timeline, decision log, evidence links, owner, blocker, approval, checkpoint. |

Nếu nhóm nhỏ, có thể kiêm vai phù hợp nhưng **không tự gộp quyền phê duyệt độc lập** khi policy yêu cầu. Khi nghi rủi ro dữ liệu/bảo mật, kích hoạt đúng chuyên gia và cơ chế chuyển cấp.

### Khung 10 phút đầu minh họa

| Mốc tương đối | Việc phải có | Đầu ra |
| --- | --- | --- |
| T+0–3 | Xác minh error, ready capacity và phạm vi; tuyên bố incident khi đạt policy. | IC, SEV tạm thời, nguồn metric. |
| T+3–6 | Giao App/Platform/Dependency thu bằng chứng song song. | Owner, câu hỏi, link, checkpoint. |
| T+6–10 | So sánh Last State, previous logs, events và thay đổi gần đây. | Giả thuyết có nguồn, rủi ro, lựa chọn mitigation. |
| T+10 trở đi | Tìm người duyệt, preflight và thực thi trong quyền nếu có biện pháp phù hợp. | Decision log, guardrail, monitoring và Comms. |

Thời gian chỉ minh họa; SEV cao có thể cần nhịp nhanh hơn, thay đổi dữ liệu phức tạp cần điều kiện an toàn riêng. Không coi mốc T+10 là “được phép chạy change bất kể bằng chứng”.

## 5. Nguyên tắc thu thập chứng cứ trước khi can thiệp

Crash loop tạo nhiều lượt process sống rất ngắn. Thao tác restart/xóa pod sớm có thể làm mất log lần chết trước, thông tin Last State hoặc trạng thái lỗi cần tái hiện. **Ưu tiên snapshot những thông tin dễ biến mất.**

1. **Tác động:** service, vùng, version, ready/desired replicas, error rate và giờ bắt đầu.
2. **Termination:** State, Last State, reason, exitCode, startedAt, finishedAt, restartCount.
3. **Previous logs:** fatal exception, stack trace, lỗi config/dependency ngay trước khi exit.
4. **Orchestrator/events:** liveness failure, OOM, BackOff, evicted, failed mount, scheduler/node events.
5. **Resource/telemetry:** memory peak, heap/RSS, CPU throttle, disk pressure, connection pool, queue lag.
6. **Change timeline:** image digest/revision, ConfigMap/Secret, probes, resource limit, migration, feature flag.
7. **Tín hiệu người dùng:** synthetic transaction, ticket và transaction state có quyền.

Không sao chép credentials, session cookies, payment data, token hoặc nội dung core dump vào kênh incident có quyền rộng. Dùng link vào nguồn logging có kiểm soát và tóm tắt có timestamp.

## 6. Quan sát crash loop trong Kubernetes

Các lệnh dưới đây là **mẫu truy vấn read-only** trong môi trường đã xác nhận context và quyền; thay đúng placeholder. Không coi chúng là runbook production hoàn chỉnh.

### 6.1. Xác nhận context, workload và replica

~~~bash
kubectl config current-context
kubectl get deployments -n <namespace>
kubectl get pods -n <namespace> -l app=<app-label> -o wide
kubectl get replicasets -n <namespace>
~~~

Cần xem ready/desired, nhãn version, node, zone và container nào đang fail. Một Deployment có ba replica mong muốn không tự nghĩa cả ba đang nhận traffic.

### 6.2. Xem lần chết trước và events

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

Chú ý: current State, Last State, exit code, reason, thời điểm, restartCount và điều kiện Ready/ContainersReady. Một pod nhiều container có thể chỉ một sidecar gặp lỗi; phải chỉ rõ container nào.

### 6.3. Đọc log của container hiện tại và lượt trước

~~~bash
# Log current.
kubectl logs <pod-name> -n <namespace> -c <container-name> \
  --timestamps --tail=200

# Log của container trước đó khi còn lưu.
kubectl logs <pod-name> -n <namespace> -c <container-name> \
  --previous --timestamps --tail=200
~~~

**--previous** thường cung cấp fatal log trước khi process chết; nhưng không phải lúc nào cũng có dữ liệu vì log rotate, pod đã thay thế hoặc không tồn tại instance trước. Khi đó dùng central logging, tracing hoặc runtime logs trong quyền.

### 6.4. Đối chiếu rollout và resources

~~~bash
kubectl rollout history deployment/<deployment-name> -n <namespace>
kubectl describe deployment <deployment-name> -n <namespace>
kubectl top pods -n <namespace>
kubectl get hpa -n <namespace>
~~~

Metrics Server có thể không được triển khai hoặc chỉ thấy mẫu hiện tại, không thấy memory spike lúc process chết. Một snapshot thấp **không bác bỏ OOM** nếu Last State ghi OOMKilled; cần telemetry lịch sử và node/cgroup signals.

### 6.5. Mẫu báo cáo một pod

~~~text
02:11 ICT | Namespace: payments | Deployment: checkout-api | r42
Tác động: 2/3 replica r42 Not Ready, checkout 5xx 18%.
Pod A: restartCount=7, Last State reason=OOMKilled, exitCode=137.
Pod B: restartCount=5, Last State reason=Error, exitCode=1.
Bằng chứng: pod describe [link], previous logs [link], memory graph [link].
Chưa biết: hai pod có cùng cơ chế lỗi hay không.
Owner: App TL phân tích logs; Platform kiểm tra limit/pressure.
Checkpoint: 02:20 ICT. Chưa có change production.
~~~

**Đừng ép hai exit reason khác nhau vào cùng một nguyên nhân** khi chưa đối chiếu telemetry và code path.

## 7. Exit code và signal: chỉ là manh mối

| Mã hoặc reason | Cách hiểu thường gặp | Kiểm tra tiếp |
| --- | --- | --- |
| **0** | Process hoàn tất bình thường theo convention. | Workload là Job hay service dài hạn? Có chủ động exit sớm không? |
| **1** | Lỗi chương trình chung. | Previous logs, stack trace, config/startup. |
| **2** | Có thể là lỗi tham số theo chương trình. | Stderr và tài liệu entrypoint. |
| **126/127** | Thường liên quan command không chạy được/không tìm thấy qua shell. | Path, executable permission, image. |
| **134** | Thường gợi ý SIGABRT theo quy ước 128+signal. | Native assertions, runtime logs, core dump có quyền. |
| **137** | Thường tương ứng SIGKILL (128+9), **không độc quyền OOM**. | Reason OOMKilled, cgroup, node, kill source, memory trend. |
| **139** | Thường tương ứng SIGSEGV (128+11). | Native extension, ABI, core dump, version library. |
| **143** | Thường tương ứng SIGTERM (128+15). | Shutdown/rollout, liveness failure, grace period. |
| **OOMKilled** | Runtime ghi nhận container bị kết thúc bởi OOM. | Limit, peak memory, working set, node pressure, tải. |
| **Error/Completed** | Trạng thái chấm dứt do runtime biểu diễn. | Phải đọc exit code và logs, không kết luận từ tên. |

Những mã trên là **quy ước phổ biến**, có thể khác theo runtime hoặc cách ứng dụng trả mã. Kết luận cần kết hợp **exit/termination reason + log + event + metric + change timeline**.

### Tại sao exit 137 không có nghĩa chắc chắn “memory leak”?

137 thường báo bị SIGKILL; OOM là một nguyên nhân phổ biến khi có reason OOMKilled, nhưng vẫn phải chứng minh **vì sao vượt bộ nhớ**. Có thể do spike traffic, batch lớn, cache warmup, limit quá thấp, node pressure hoặc leak. Để gọi là leak, cần dữ kiện xu hướng RSS/heap/profile hoặc tái hiện có kiểm soát.

## 8. Startup, liveness và readiness probe

| Probe | Mục đích | Khi không đạt |
| --- | --- | --- |
| **Startup** | Xác định app đã qua giai đoạn khởi động để kiểm tra tiếp. | Khi thất bại liên tiếp theo ngưỡng có thể restart; liveness/readiness chưa hoạt động trước lúc startup pass. |
| **Liveness** | Xác định container có cần bị khởi động lại để phục hồi không. | Kubelet có thể restart sau các lần lỗi theo cấu hình. |
| **Readiness** | Xác định pod có an toàn nhận traffic không. | Thường loại endpoint khỏi đường nhận traffic, **không trực tiếp restart**. |

### Anti-pattern thường gặp

Một endpoint health phụ thuộc chặt vào database được dùng làm **liveness**. Khi DB tạm chậm, tất cả app báo liveness fail và đồng loạt bị restart; mỗi lần startup lại mở connection làm DB càng quá tải. Trong trường hợp phù hợp, dependency quan trọng cho **readiness** hơn liveness, còn liveness nên phản ánh khả năng process tiếp tục sống/phục hồi.

### Cấu hình minh họa, không sao chép máy móc

~~~yaml
containers:
  - name: checkout-api
    image: registry.example/checkout:r42
    ports:
      - containerPort: 8080
    startupProbe:
      httpGet:
        path: /health/startup
        port: 8080
      periodSeconds: 5
      failureThreshold: 24
    livenessProbe:
      httpGet:
        path: /health/live
        port: 8080
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /health/ready
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 2
~~~

Cửa sổ startup ở ví dụ dựa trên khoảng **24 lần × 5 giây** theo cấu hình, thời gian thực còn phụ thuộc timeout/lịch probe. Ngưỡng phải chọn theo phân phối cold start, nguy cơ treo và mục tiêu SLO. Không tắt liveness vô thời hạn chỉ để làm dashboard xanh.

### Các bước xác định probe có gây restart không

1. Events có **Unhealthy / Liveness probe failed / Killing** gần thời điểm termination không?
2. Process có log fatal exception trước khi bị kill không, hay chỉ log startup rồi SIGTERM?
3. Thời gian khởi động thực, warmup và GC pause có dài hơn cửa sổ probe không?
4. CPU throttling, thread starvation, blocking dependency có làm health endpoint timeout không?
5. StartupProbe có được dùng đúng cách với ứng dụng khởi động chậm không?
6. Nếu cần thay đổi, có canary, approval, readback, guardrail và mốc đánh giá lại không?

## 9. OOM và resource pressure

OOM có thể xảy ra khi app đạt ngưỡng memory trong cgroup hoặc node thiếu tài nguyên. Kubernetes OOMKilled là dấu hiệu đáng tin để kiểm tra nguồn lực, nhưng **không tự phân biệt limit thấp, spike, cache warmup hay leak**.

### Bộ bằng chứng

- Memory requests/limits, memory peak/working set, heap/native memory và RSS.
- Node pressure, eviction, cgroup kill record nếu hệ thống cho phép xem.
- Request rate, payload size, batch size, connection pool và concurrency.
- Chu kỳ restart: OOM ngay startup hay sau một lượng request nhất định?
- Thay đổi phiên bản, cấu hình cache hoặc limit; khác nhau giữa pod lỗi và khỏe.

| Khả năng | Biểu hiện | Hành động cần đánh giá |
| --- | --- | --- |
| Memory limit thấp hơn startup cần có. | Crash ngay khi warmup; old version cũng gần ngưỡng. | Profile bộ nhớ, khả năng node, điều chỉnh giới hạn theo policy. |
| Memory leak tích lũy. | RSS/heap tăng lâu dài không quay lại baseline. | Cô lập code path, rollback đủ an toàn, profile và fix. |
| Burst/concurrency. | OOM trùng spike traffic hoặc batch lớn. | Rate limit, backpressure, giảm concurrency/batch có kiểm soát. |
| Node pressure. | Nhiều workload trên cùng node bị ảnh hưởng. | Platform đánh giá capacity/scheduling, không chỉ tăng container limit. |
| Connection/cache storm. | Nhiều replica khởi động cùng lúc làm memory/DB tăng. | Điều tiết startup/retry, pool và rollout. |

**Tăng memory limit hoặc scale replicas không phải giải pháp mặc định.** Nó có thể che lỗi ngắn hạn, làm node quá tải hoặc khuếch đại áp lực tới database. Cần biết năng lực thật và blast radius trước khi duyệt.

## 10. Dependency thất bại và restart storm

Một app có thể thiết kế startup theo chuỗi: load config → connect DB → warm cache → mở HTTP server. Nếu DB/DNS/Secret lỗi, app có thể exit với code 1 ngay khi khởi động. Trong khi đó cơ chế restart lại thử kết nối sau một khoảng ngắn, nhiều replica cùng mở kết nối gây **thundering herd**.

### Ba dạng cần phân biệt

1. **Dependency thực sự suy giảm:** DB/queue/cache/DNS/TLS không đáp ứng, dashboard riêng cũng ghi lỗi.
2. **App cấu hình sai:** endpoint, credentials, certificate, network policy hoặc secret/version không đúng.
3. **Ứng dụng không chịu lỗi ngắn hạn:** startup fail-fast do timeout nhất thời, thiếu bounded retry, backoff hoặc graceful degradation.

### Hướng giảm thiểu

- Kiểm tra dependency health và khả năng phục hồi; đừng chỉ restart app.
- Điều tiết concurrency, request/connection retry và rollout theo runbook.
- Cân nhắc degrade mode/đọc-only khi **đã được thiết kế và ủy quyền**.
- Ghi rõ ảnh hưởng nghiệp vụ, đặc biệt với retries không idempotent.
- Sau incident cải thiện exponential backoff + jitter, deadline, circuit breaker, readiness và observability.

**Không tự tăng retry hoặc replay queue thanh toán vô hạn.** Mỗi lần thử có thể tạo tác dụng phụ; Data/Payments Owner phải xác nhận tính idempotent và tiêu chí an toàn.

## 11. Crash sau release hoặc thay đổi cấu hình

Lỗi xuất hiện ngay sau release là tín hiệu tương quan thời gian quan trọng, nhưng **tương quan không tự chứng minh root cause**.

| Nhóm thay đổi | Triệu chứng có thể gặp | Kiểm tra |
| --- | --- | --- |
| Image/runtime/library | Entrypoint lỗi, native segfault, missing library. | Digest/revision, startup logs, runtime/ABI. |
| ConfigMap/Secret/env | Key thiếu, credential sai, quyền mount lỗi. | Revision, scope, quyền truy cập, events. |
| Probe | Liveness restart khi warmup hoặc overload. | Events và duration startup/health endpoint. |
| Resource requests/limits | OOM, throttle, eviction. | Limit diff, node quota, traffic baseline. |
| Feature flag | Code path mới crash khi được kích hoạt. | Correlation theo flag/cohort và khả năng tắt có quyền. |
| Schema/message migration | Startup hoặc rollback không tương thích dữ liệu. | DBA compatibility, event format, side effects. |
| Network/dependency | Connection refused, DNS/TLS, identity provider lỗi. | Kênh kết nối, dependency logs, change timeline. |

### Kiểm tra trước khi đề xuất rollback

- So sánh pod version mới/cũ trên cùng vùng/tải.
- Xác minh những migrations hoặc dữ liệu được **version mới tạo** mà bản cũ chưa hiểu.
- Kiểm tra phản chứng: lỗi xảy ra ở pod cũ không? Có dependency thay đổi độc lập?
- Cân nhắc feature flag, giữ replica khỏe hoặc cô lập phạm vi trước rollback nếu rủi ro thấp hơn.
- Ghi rõ approval và người có quyền chấp nhận rủi ro dữ liệu.
- Không cho hai nhóm đồng thời rollback và chuyển traffic mà không có kế hoạch tích hợp.

## 12. Điều tra tiến trình do systemd quản lý

Không phải dịch vụ nào cũng chạy Kubernetes. Với VM hoặc bare metal, systemd có cơ chế restart và rate limit riêng. Các lệnh quan sát mẫu dưới đây cần chạy trên đúng host và có quyền theo policy.

~~~bash
systemctl status <service-name> --no-pager
systemctl show <service-name> -p Restart -p NRestarts \
  -p ExecMainCode -p ExecMainStatus -p ActiveState -p SubState
journalctl -u <service-name> --since "2026-12-01 02:00:00" \
  --until "2026-12-01 03:00:00" --no-pager
~~~

Chú ý restart count/policy, exit status hoặc signal, journal trước khi crash, StartLimitBurst/StartLimitIntervalSec, systemd dependencies, permission, working directory và tài nguyên host. Nếu được phép xem coredump, phải lưu ở kho bảo mật vì dump bộ nhớ có thể chứa token, dữ liệu cá nhân hoặc bí mật.

Systemd restart và Kubernetes CrashLoopBackOff không phải cùng một cơ chế, nhưng nguyên tắc chung vẫn là **tác động → cơ chế kết thúc → bằng chứng → phương án đúng quyền → xác minh người dùng**.

## 13. Cây quyết định triage

~~~mermaid
flowchart TD
    A["Restart/crash alert"] --> B["Đánh giá ảnh hưởng người dùng và Ready capacity"]
    B --> C{"Container đã chạy rồi exit?"}
    C -- "Chưa" --> D["Image/config/mount/permission/events"]
    C -- "Rồi" --> E["Last State, previous logs, events"]
    E --> F{"Dấu hiệu chính"}
    F -- "OOM / memory" --> G["Limit, peak, node pressure"]
    F -- "Probe" --> H["Startup, liveness, readiness, tải"]
    F -- "Exception/config" --> I["Code, secret, schema, dependency"]
    F -- "Signal/không rõ" --> J["Supervisor, rollout, host, runtime"]
    D --> K["So sánh revision, giả thuyết, blast radius"]
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L{"Có mitigation đủ quyền và an toàn?"}
    L -- "Không" --> M["Escalate blocker, thu thêm chứng cứ"]
    L -- "Có" --> N["Approval, preflight, canary/guardrail, Operator"]
    N --> O["Đo restart, Ready, errors, business success"]
    O --> P{"Đạt recovery criteria?"}
    P -- "Chưa" --> K
    P -- "Đạt" --> Q["IC cập nhật trạng thái, Comms, hậu kiểm"]
~~~

**Cơ chế chết là gì?** Tiến trình tự thoát, bị kill hay chưa từng start? **Giả thuyết nào có bằng chứng?** Log, events và thay đổi có phù hợp nhau không? **Có cách giảm tác động trước khi biết nguyên nhân gốc mà vẫn bảo đảm quyền và an toàn không?** Ba câu hỏi này giữ triage có hướng và không bị cuốn vào việc restart ngẫu nhiên.

## 14. Lựa chọn mitigation theo bằng chứng, không theo phản xạ restart

| Nguyên nhân khả dĩ | Phương án nên đánh giá | Điều kiện và rủi ro |
| --- | --- | --- |
| Release mới crash, bản cũ vẫn khỏe. | Dừng mở rộng rollout; giữ replica ổn định, cân nhắc rollback/canary. | Schema/data compatibility, khả năng chịu tải, approval. |
| Cấu hình/secret sai. | Khôi phục cấu hình đúng qua change có kiểm soát. | Quyền secret, mốc rotation, tính nhạy cảm log. |
| OOM do burst hoặc limit. | Giảm concurrency/batch, rate limiting, cân nhắc resource limits. | Node quota, memory peak, tác động dependency; không tăng vô hạn. |
| Liveness giết app khởi động chậm. | Đánh giá startup probe hoặc threshold đúng thực tế. | Không làm mất khả năng phát hiện process treo; giữ readiness. |
| Dependency down. | Khôi phục dependency, giới hạn retry, kiểm soát kết nối, degraded mode được phép. | Tránh connection storm, idempotency của request và giao dịch. |
| Native segfault. | Cô lập image/library có vấn đề, rollback khi đủ an toàn. | Runtime/ABI, dữ liệu do version mới ghi, coredump bảo mật. |
| Worker crash sau thao tác một phần. | Giới hạn nhận việc, kiểm tra idempotency và checkpoint trước retry. | Rủi ro dữ liệu trùng/sai, cần Data/Business Owner. |
| Node-specific pressure. | Platform kiểm tra node health và chiến lược reschedule/capacity. | Tránh chuyển tải sang zone không còn dư địa. |
| Chưa đủ chứng cứ. | Thu thêm dữ kiện, giữ phạm vi ổn định, thực hiện bước đã được ủy quyền nếu có. | Không restart/delete/scale hàng loạt để thử may. |

Một phương án có thể **mitigate** ảnh hưởng mà chưa sửa nguyên nhân gốc. Chẳng hạn giảm traffic giúp các replica khỏe phục vụ tốt hơn nhưng lỗi startup vẫn tồn tại. IC phải ghi rõ kết quả tạm và chủ sở hữu điều tra tiếp.

### Bốn câu hỏi trước khi chấp nhận mitigation

1. **Tác động người dùng giảm bằng cơ chế nào?** Có dữ kiện hỗ trợ không?
2. **Blast radius và rủi ro dữ liệu là gì?** Có thể rollback/fallback không?
3. **Ai có quyền phê duyệt và thực thi?** Có cần reviewer độc lập không?
4. **Sẽ kiểm chứng lúc nào và bằng chỉ số nào?** Có trigger dừng mở rộng không?

## 15. Phê duyệt và thực thi change trong incident

Những thao tác như pause rollout, rollback, sửa memory limit, đổi probe, scale replica hoặc tắt feature flag **đều có thể thay đổi production**. Thực hiện theo emergency change policy hoặc runbook đã được ủy quyền trước, không suy rằng SEV cao tự cấp quyền.

### Preflight tối thiểu

- **Context:** cluster, namespace, environment, region, deployment, image version và target chính xác.
- **Lý do:** sự cố nào, mục tiêu giảm tác động nào, evidence link nào.
- **Phạm vi:** bao nhiêu replica, khách hàng, tuyến traffic, dependency liên quan.
- **An toàn dữ liệu:** schema, message format, session, transaction, job và khả năng rollback.
- **Quyền:** IC điều phối, TL đánh giá chuyên môn, approver trong phạm vi ủy quyền, Operator thực thi.
- **Guardrail:** tín hiệu cần dừng, giới hạn blast radius, fallback và quan sát trước–sau.
- **Checkpoint:** người báo kết quả, mốc thời gian, tiêu chí recovery và lịch Comms.

### Mẫu readback

~~~text
IC: Mục tiêu là giảm lỗi checkout, không làm tăng giao dịch trùng.
TL: Tôi đề xuất dừng mở rộng release r42 và đánh giá tắt flag F vùng A.
DBA: Chưa đủ dữ kiện xác nhận rollback r41 an toàn với schema v3.
IC: Ghi blocker rollback; tìm phương án mitigation đúng quyền.
Approver: CH-052 được duyệt chỉ cho flag F tại vùng A.
Operator: Tôi đã xác minh context và target là region-a/flag F;
          không thay region-b; sẽ dừng mở rộng nếu transaction error tăng.
Scribe: Đã ghi approval, phạm vi, operator và checkpoint 02:35 ICT.
~~~

### Ví dụ các lệnh làm thay đổi trạng thái — KHÔNG chạy theo bài học

~~~bash
# Đây là ví dụ về change, không phải thao tác quan sát an toàn.
kubectl rollout pause deployment/<deployment-name> -n <namespace>
kubectl rollout undo deployment/<deployment-name> -n <namespace>
kubectl scale deployment/<deployment-name> --replicas=<number> -n <namespace>
~~~

**Pause không sửa pod đã crash; scale không chữa OOM; rollback không tự an toàn nếu schema thay đổi.** Những lệnh này chỉ được dùng trong quy trình với scope, người phê duyệt, operator, backup plan và điểm kiểm tra rõ.

### Khi approver chưa phản hồi

Ghi blocker, gọi approver dự phòng theo escalation, cân nhắc những hành động **đã được pre-authorized** nếu điều kiện phù hợp. Không coi “đã nhắn”, “không ai phản đối” hoặc “IC đồng ý” là approval độc lập khi policy yêu cầu.

## 16. Xác minh khôi phục: pod Running chưa phải recovery

Sau một thay đổi, một pod có thể chuyển sang Running và Ready nhưng nghiệp vụ vẫn thất bại. Cần đánh giá **bốn lớp**:

1. **Tiến trình/container:** restart không còn tăng bất thường, không có exit loop mới, runtime ổn qua cửa sổ quan sát phù hợp.
2. **Orchestration/capacity:** Ready replicas đáp ứng nhu cầu, phiên bản và rollout đúng mục tiêu, workload không tiếp tục bị thay thế vì lỗi, node và dependency còn headroom.
3. **Service telemetry:** error rate, p95/p99, throughput, saturation, latency và dependency metrics theo SLO/baseline.
4. **Người dùng/nghiệp vụ:** synthetic login/checkout, transaction success, queue lag, backlog, trạng thái giao dịch tồn, ticket Support.

| Chỉ số | Có thể khẳng định | Chưa chứng minh |
| --- | --- | --- |
| Container Running | Process đang chạy ở thời điểm xem. | Sẽ sống ổn hoặc nhận traffic thành công. |
| Pod Ready | Readiness đạt ở thời điểm quan sát. | Mọi transaction và khách hàng đã hồi phục. |
| RestartCount không tăng trong vài phút | Không ghi restart mới trong cửa sổ ngắn. | Không tái phát khi cache warmup hoặc traffic peak. |
| Error rate giảm | Một phần symptom đã cải thiện. | Queue/background processing và dữ liệu cũ đã đúng. |
| Synthetic checkout pass | Luồng kiểm thử cụ thể hoàn tất. | Mọi giao dịch trước sự cố được đối soát. |
| Rollback tool báo success | Thao tác triển khai hoàn tất. | Đã khắc phục lỗi hoặc dữ liệu tương thích. |

**Thời gian quan sát** phải phù hợp đặc tính ứng dụng: đợt traffic, cache warmup, batch/cron, GC, autoscaling và SLO. Không có cửa sổ 5 phút hoặc 30 phút áp dụng cho mọi hệ thống.

### Trạng thái sự cố minh họa

- **Investigating:** đang tìm dữ kiện và lựa chọn.
- **Mitigating:** đang áp dụng hoặc thử phương án giảm ảnh hưởng.
- **Monitoring:** triệu chứng cải thiện, đang kiểm chứng và theo dõi nguy cơ tái phát.
- **Recovered/Resolved:** theo định nghĩa tổ chức, sau khi đủ bằng chứng và phần tồn có owner.

Một khoản giao dịch chưa rõ trạng thái không được xóa khỏi hồ sơ chỉ vì ứng dụng đã chạy lại. IC/Service Owner cần ghi cách xử lý và người chịu trách nhiệm sau incident.

## 17. Truyền thông khi restart storm còn diễn ra

Người dùng không cần biết mọi pod name; họ cần hiểu **dịch vụ nào đang bị ảnh hưởng, trạng thái xử lý và mốc cập nhật**. Communications Lead lấy dữ kiện từ TL/Service Owner, đối chiếu với IC và quy trình duyệt.

### Mẫu thông báo ban đầu

~~~text
[INC-052] 02:15 ICT — Đang điều tra
Chúng tôi đang ghi nhận tình trạng một phần giao dịch checkout không hoàn tất
tại vùng A. Đội ứng cứu đang xác minh phạm vi và đánh giá biện pháp giảm thiểu.
Hiện chưa có kết luận nguyên nhân hoặc ETA khôi phục đáng tin cậy.
Cập nhật tiếp theo: 02:30 ICT, hoặc sớm hơn khi có thay đổi quan trọng.
~~~

### Mẫu sau mitigation nhưng chưa hoàn tất kiểm chứng

~~~text
[INC-052] 02:30 ICT — Đang khôi phục
Một biện pháp giảm tác động đã được triển khai trong phạm vi kiểm soát.
Tỷ lệ lỗi đã cải thiện, nhưng đội vẫn xác minh chức năng checkout và
những giao dịch trước đó chưa rõ trạng thái.
Chúng tôi chưa xác nhận mọi giao dịch đã hồi phục hoàn toàn.
Cập nhật tiếp theo: 02:45 ICT.
~~~

### Mẫu cập nhật cho kênh kỹ thuật/Support

~~~text
02:32 ICT | checkout-api r42 restart liên tục tại region-a.
Đã xác minh: ready replicas giảm và 5xx tăng trong cùng cửa sổ.
Đang đánh giá: OOM và startup cache; chưa kết luận root cause.
Change/mitigation: [ID, status, phạm vi, owner] theo approval hiện hành.
Không hướng dẫn khách thử thanh toán lặp khi Payments chưa kiểm tra
khả năng giao dịch đã được ghi nhận.
IC A | TL B | Comms F | checkpoint: 02:40 ICT.
~~~

**Giờ cập nhật tiếp theo không phải ETA hồi phục.** Không công bố lỗi do code, DB hoặc có/không có rò rỉ chỉ vì một nhóm đưa ra giả thuyết. Khi liên quan dữ liệu cá nhân/tài chính, phối hợp Security/Privacy/Legal/Payments theo quyền.

## 18. Tình huống xuyên suốt: checkout vào CrashLoopBackOff sau release

*Tình huống giả định học tập. Các chỉ số, thời gian và thay đổi không phải runbook production.*

### Bối cảnh

Một hệ thống thương mại điện tử chạy checkout-api ba replica tại region-a. Lúc **02:02 ICT**, release r42 bật code warmup cache promotion mới. **02:07**, hai pod r42 bắt đầu restart liên tiếp và 5xx tăng từ **0,2% lên 21%**. Một replica r41 vẫn Ready. Support nhận phản ánh giao dịch chưa hoàn tất; chưa có chứng cứ xác định dữ liệu bị mất hay ghi trùng.

IC A mở incident SEV-2 tạm thời theo policy giả định. App TL B, Platform Lead C, DBA D, Operator E, Comms F và Payments Owner G nhận các phần việc.

### Điều tra song song và bằng chứng

| Nhánh | Câu hỏi | Bằng chứng ban đầu | Điều chưa rõ |
| --- | --- | --- | --- |
| **App** | Process chết trong giai đoạn nào? | Previous logs cho thấy crash khi cache promotion warmup. | Lỗi code hay input/quy mô dữ liệu lớn? |
| **Platform** | Có bị OOM hoặc probe kill không? | Một pod OOMKilled/137; memory đạt limit trước exit. | Có spike startup, limit thấp hay leak? |
| **DB/Cache** | Dependency, schema và rollback có an toàn không? | DB khỏe tương đối, cache miss tăng sau rollout. | r41 có tương thích dữ liệu mới không? |
| **Payments/Support** | Giao dịch nào thất bại, tình trạng thanh toán thật? | Checkout error tăng; một số giao dịch cần đối soát. | Đã có giao dịch trùng hay chưa? |

### Timeline điều phối

| Giờ ICT | Sự kiện | Quyết định/kiểm soát |
| --- | --- | --- |
| **02:08** | IC mở incident, xác định tác động và vai. | Mục tiêu giảm lỗi mà không sai dữ liệu; kênh chung. |
| **02:11** | App thu previous logs, Platform thu Last State/events. | Chưa xóa pod hay restart hàng loạt. |
| **02:15** | TL thấy r42 warmup cache nặng hơn; memory spike tương quan. | Ghi giả thuyết có nguồn, chưa kết luận root cause. |
| **02:18** | DBA cảnh báo rollback có thể không tương thích schema; Payments lo retry tạo trùng. | Giữ blocker, không rollback/replay vô điều kiện. |
| **02:21** | TL đề nghị tắt flag warmup có giới hạn tại region-a. | Decision brief, phương án, guardrail, approval. |
| **02:24** | Approver cho phép flag change chỉ vùng A; Operator readback. | Không thay DB hoặc vùng B. |
| **02:27** | Operator thực thi theo ticket và giám sát. | Không scale/traffic switch đồng thời để tránh nhiễu. |
| **02:33** | Pod ổn định hơn, 5xx giảm còn 0,9%, backlog vẫn cao. | Monitoring có điều kiện; chưa tuyên bố resolved. |
| **02:45** | Synthetic checkout pass, Payments kiểm tra transaction success. | Xác minh nghiệp vụ, ticket còn tồn có owner. |
| **03:05** | Không thấy restart bất thường trong cửa sổ quan sát có traffic. | IC đánh giá trạng thái theo DoD và policy. |

### Nếu bằng chứng mới trái giả thuyết

Giả sử phiên bản cũ cũng bắt đầu OOM khi traffic tăng. Nhóm phải mở lại giả thuyết: có thể cache không phải nguyên nhân duy nhất, node pressure hoặc workload input lớn đang tác động cả hai phiên bản. IC/TL không được coi phương án tắt flag là “chứng minh root cause” chỉ vì metric cải thiện.

### Điều phải xác minh trước khi kết luận

- Ready capacity và tỷ lệ restart ổn định cả với traffic thực.
- Không còn connection storm/cache warmup gây áp lực dependency.
- Transaction success và latency đạt mức chấp nhận theo SLO.
- Các giao dịch đang chờ hoặc có nguy cơ trùng đã có owner và lịch đối soát.
- Tài liệu và task hậu xử lý đủ để không quay lại code lỗi ngay sau incident.

## 19. Tình huống 2: liveness probe restart ứng dụng khởi động chậm

Một service báo cáo cần **90 giây cold start** để nạp dữ liệu. Sau deploy, liveness probe bắt đầu quá sớm và timeout liên tục; container bị restart trước khi startup hoàn tất.

**Dấu hiệu:** Events có Liveness probe failed và Killing, log dừng sau thông báo warmup, không thấy fatal exception; Ready chưa từng đạt.

Hướng xử lý:
1. So sánh thời gian process start và các lần probe thất bại.
2. Xem latency endpoint, CPU throttling, GC pause và dependency blocking.
3. Đánh giá **startupProbe** hoặc liveness threshold có cơ sở từ cold-start distribution.
4. Giữ readiness đúng vai để pod chưa sẵn sàng không nhận traffic.
5. Thử cấu hình ở scope giới hạn, theo approval, quan sát cả cold start và peak load.
6. Kiểm tra liveness vẫn bắt được process treo thực sự, không vô hiệu hóa vĩnh viễn.

Một probe điều chỉnh đúng làm giảm restart giả, nhưng **không thay thế tối ưu startup** nếu ứng dụng thực sự không thể phục vụ trong ngưỡng chấp nhận.

## 20. Tình huống 3: dependency outage gây connection storm

DB tạm thời hết connection. API được lập trình **exit ngay khi lần kết nối đầu tiên lỗi**. Hàng chục replica đồng loạt restart, mỗi lần mở nhiều connection, khiến DB hồi phục chậm.

| Bằng chứng | Ý nghĩa có thể | Cần làm rõ |
| --- | --- | --- |
| Previous logs ghi connection timeout. | Startup thất bại tại bước dependency. | DB down hay app endpoint/config sai? |
| Connection count tăng theo nhịp restart. | Restart storm có thể khuếch đại tải. | Pool size, backoff, jitter, concurrency. |
| Node pressure không nổi bật. | Chưa thấy dấu hiệu hạ tầng node gây kill. | Vẫn xem probe/oom/signal để loại trừ. |
| Bản app cũ có retry mềm dẻo hơn. | Hành vi startup mới có thể làm tình hình nặng hơn. | Compatibility, rollout history, khả năng giảm tải. |

Mitigation ưu tiên xác minh DB health, giới hạn kết nối/retry bằng cách hợp lệ, duy trì replica khỏe và phòng tác dụng phụ. Hậu kiểm cải thiện bounded retries, jitter, readiness, circuit breaker và dependency failure testing.

## 21. Tình huống 4: worker restart làm dữ liệu xử lý lặp

Một worker nhận message, ghi transaction, rồi crash **trước khi ack**. Queue giao lại message; worker mới chạy lại logic ghi, có thể tạo bản ghi/giao dịch trùng.

Ở đây **process crash không phải rủi ro duy nhất**. Cần:
1. Xác định semantics của message acknowledgement và idempotency key.
2. Thu worker logs, queue offsets và transaction state đúng quyền.
3. Không tăng retry/replay vô hạn khi chưa biết tác dụng phụ.
4. Mời Data/Payments Owner và người phê duyệt rủi ro nếu cần.
5. Khi giảm/tạm dừng nhận việc, đánh giá backlog, SLA và cách mở lại an toàn.
6. Xác minh tính đúng đắn nghiệp vụ, không chỉ worker không crash.

Trong hệ thống event-driven, **restart count bằng 0 không chứng minh không có xử lý trùng**; ngược lại một lần crash cũng có thể để lại trạng thái cần đối soát.

## 22. Incident record và decision log minh họa

~~~yaml
# Mẫu minh họa, KHÔNG phải cấu hình production.
incident_id: "INC-2026-052"
service: "checkout-api"
chapter: "Sự cố ứng dụng"
severity: "SEV-2 tạm thời theo policy"
state: "mitigating"
timezone: "Asia/Ho_Chi_Minh"
declared_at: "2026-12-01T02:08:00+07:00"
incident_commander: "A"
technical_lead: "B"
platform_lead: "C"
operator: "E"
communications_lead: "F"
business_verifier: "G"
impact:
  - "Checkout 5xx tăng lên 21% vùng A"
  - "Một số giao dịch đang cần đối soát"
confirmed:
  - "2 pod r42 Not Ready, restartCount tăng"
  - "Một pod Last State OOMKilled, exitCode=137"
hypotheses:
  - "r42 warmup cache làm tăng memory peak; chưa xác minh"
  - "Memory limit/config thay đổi; chưa loại trừ"
unknown:
  - "Nguyên nhân gốc"
  - "Tình trạng cuối các giao dịch cũ"
actions:
  - "B: previous logs và release diff, checkpoint 02:20"
  - "C: memory, limits, node pressure, checkpoint 02:20"
  - "G: transaction success/backlog, checkpoint 02:40"
decision:
  id: "DEC-07"
  proposal: "Tắt flag warmup chỉ region-a"
  approval: "PENDING theo emergency change policy"
  guardrails:
    - "Không replay queue hoặc đổi region-b"
    - "Dừng mở rộng nếu transaction error tăng"
next_checkpoint: "2026-12-01T02:25:00+07:00"
next_stakeholder_update: "2026-12-01T02:30:00+07:00"
evidence:
  - "previous logs / pod events / memory dashboard [restricted links]"
~~~

**approval: PENDING nghĩa là chưa được phép thực thi một change phải duyệt.** Khi có phê duyệt, ghi một sự kiện mới với approver, scope, thời điểm, Operator và kết quả; không sửa lịch sử để tưởng như đã được duyệt trước.

### Timeline tách quan sát, suy luận và quyết định

| Giờ ICT | Loại | Bản ghi | Owner/nguồn |
| --- | --- | --- | --- |
| 02:07 | Quan sát | 5xx tăng, 2/3 replica không Ready. | Dashboard, Platform. |
| 02:10 | Bằng chứng | Pod OOMKilled; chưa chứng minh memory leak. | Pod status, metrics. |
| 02:15 | Giả thuyết | Cache warmup có thể tạo peak. | App logs, trace. |
| 02:21 | Đề xuất | Tắt flag F giới hạn vùng A. | TL, approval pending. |
| 02:24 | Quyết định hợp lệ | Approver duyệt CH-052 cho scope cụ thể. | Change ticket. |
| 02:27 | Thực thi | Operator chạy đúng scope, ghi readback. | Change log. |
| 02:33 | Kết quả tạm | 5xx giảm, backlog chưa xử lý hết. | Metrics và Payments. |
| 03:05 | Xác minh | Restart ổn định và giao dịch mới đạt DoD. | TL/Service Owner. |

## 23. Checklist thực hành tại hiện trường

### Phát hiện và triage

- [ ] Tôi đã phân biệt CrashLoopBackOff với Pending/ImagePullBackOff và Job Completed bình thường.
- [ ] Có IC, TL, các owner và checkpoint cụ thể.
- [ ] Có số Ready/desired replicas, phạm vi theo vùng/version và tác động người dùng.
- [ ] Có giờ bắt đầu lỗi và timeline các thay đổi gần đây.
- [ ] Đã đánh giá nguy cơ dữ liệu, queue, retry và Security, không chỉ HTTP.
- [ ] Chưa tự xóa/restart mọi pod trước khi thu chứng cứ.

### Điều tra

- [ ] Đã lưu current/Last State, restart count, reason, exit code, timestamps.
- [ ] Đã đọc previous logs khi còn, events và runtime/supervisor log.
- [ ] Đã kiểm tra liveness/readiness/startup probes và cách chúng tác động.
- [ ] Đã đối chiếu memory limits, peak, CPU, node pressure và dependency health.
- [ ] Đã so sánh revision/pod/node lỗi với nhóm còn khỏe.
- [ ] Giả thuyết có nguồn, owner, phản chứng và checkpoint.
- [ ] Không làm lộ credentials, dữ liệu cá nhân hoặc nội dung bộ nhớ nhạy cảm.

### Giảm thiểu

- [ ] Đã nêu rõ mục tiêu, blast radius, rủi ro, fallback và tiêu chí dừng.
- [ ] Rollback đã được đánh giá tương thích schema và message nếu liên quan.
- [ ] Approver đúng quyền đã chấp thuận hoặc runbook pre-approved thật sự áp dụng.
- [ ] Operator readback đúng cluster, namespace, version, resource và scope.
- [ ] Không có thay đổi xung đột đồng thời trên cùng dependency.
- [ ] Có metric trước–sau, checkpoint và người giữ kênh Comms.

### Khôi phục và bàn giao

- [ ] Restart ổn định trong cửa sổ phù hợp với traffic.
- [ ] Ready capacity, latency/error, dependency và saturation đạt mức cần thiết.
- [ ] Synthetic/real user journey, transaction success, queue lag hoặc worker DoD đã xác minh.
- [ ] Tồn đọng có owner, hạn và hướng truyền thông rõ.
- [ ] Trạng thái incident không được đóng chỉ vì lệnh rollout báo success.
- [ ] Timeline, decision log và hậu kiểm có đủ dữ kiện.

## 24. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Xem CrashLoopBackOff là root cause. | Sửa nhầm tầng vấn đề. | Last State, previous logs, events, metrics. |
| Delete/restart pod để thử ngay. | Mất bằng chứng, lặp tải, khó quy kết. | Snapshot trước và thay đổi theo plan được duyệt. |
| Coi exit 137 luôn là memory leak. | Tăng memory vô ích, bỏ sót node/signal. | Kiểm tra OOMKilled và xu hướng peak/heap. |
| Scale khi dependency đang nghẽn. | Connection storm tăng. | Xác minh dependency và giới hạn retry/concurrency. |
| Tắt liveness vĩnh viễn cho sạch alert. | Mất phát hiện hung process. | Cấu hình startup/liveness/readiness đúng vai. |
| Rollback mù quáng sau release. | Có thể làm sai schema/data mới. | Xác minh compatibility và quyền phê duyệt. |
| Không đọc previous logs. | Mất stack trace lúc process chết. | Truy hồi lượt trước/central logging. |
| Nhầm Not Ready với crash. | Restart không cần thiết. | Phân biệt probe và termination. |
| IC tự duyệt mọi change. | Vượt quyền và thiếu kiểm soát. | Tách điều phối, chuyên môn, approval, thực thi. |
| Ghi resolved vì pod Running. | Khách hàng và queue còn lỗi. | Kiểm chứng cả nghiệp vụ và capacity. |
| Comms công bố root cause từ giả thuyết. | Stakeholder bị dẫn sai. | Phân biệt fact/hypothesis và duyệt nội dung. |
| Đổ lỗi lập trình viên vì log fatal. | Không sửa điều kiện hệ thống. | Postmortem về guardrail, rollout, test, runbook. |

## 25. Bài tập và diễn tập

### Bài tập A — Crash hay Not Ready?

Một pod Running, restartCount=0 nhưng readiness thất bại; Service không gửi traffic. Có được gọi là CrashLoopBackOff không? Hãy nêu ba phép kiểm tra.

*Gợi ý:* Không. Xem endpoint readiness, dependency và độ trễ, events/Conditions và khả năng của replica khác. Không restart hàng loạt khi chưa có lý do.

### Bài tập B — Exit 137 và OOM

Pod có reason OOMKilled và exitCode 137 khi traffic tăng. Heap trước release cũng gần limit, node ít headroom. Hãy đưa ra các giả thuyết về burst, limit, leak hoặc node pressure, cùng chứng cứ cần thu.

*Gợi ý:* Memory peak/history, heap/RSS, traffic/payload, requests/limits, node events và khác biệt giữa versions. Không coi tăng limit là kết luận.

### Bài tập C — Probe cấu hình sai

App cần 100 giây cold start, liveness bắt đầu quá sớm và restart trước khi startup hoàn tất. Đề xuất giải pháp và các rủi ro phải theo dõi.

*Gợi ý:* StartupProbe hoặc liveness threshold dựa vào cold-start distribution, giữ readiness đúng, kiểm tra CPU/dependency và hung process, rollout hạn chế.

### Bài tập D — DB outage và connection storm

Database down hai phút, mọi app fail-fast rồi cùng restart. Là IC và TL, bạn phân công các nhóm thế nào và tránh khuếch đại tải ra sao?

*Gợi ý:* Thu dependency health, logs và connection count; giới hạn retry/concurrency theo quyền, không thêm replicas mù quáng; Comms nêu tác động có nguồn.

### Bài tập E — Rollback không tương thích

Release r42 crash, nhưng migration đã ghi event schema v3 mà r41 có thể không đọc được. IC muốn rollback ngay. App TL cần nói và đề xuất gì?

*Gợi ý:* Nêu blocker bằng chứng cụ thể, điều kiện kiểm tra và lựa chọn mitigation hẹp như feature flag; DBA/Data Owner đánh giá và approver quyết định đúng quyền.

### Bài tập F — Worker crash và trùng giao dịch

Worker ghi transaction thành công rồi crash trước ack. Queue giao lại message. Có nên replay toàn bộ backlog để nhanh không?

*Gợi ý:* Chưa. Cần xác minh idempotency key, trạng thái transaction, acknowledgement semantics, owner dữ liệu và approval; xác minh tính đúng đắn nghiệp vụ trước retry.

### Bài tập G — systemd restart loop

systemd báo failed rồi restarting, journal ghi exit 1 sau khi nạp config mới. Hãy liệt kê năm dữ kiện cần thu trước khi thay config.

*Gợi ý:* Status/NRestarts/ExecMainStatus, journal, config revision, permission/mount, dependency, tác động user, timeline và quyền change.

### Bài tập H — Game day 30 phút

Phân vai IC, App TL, Platform/SRE, DBA, Operator, Comms, Scribe và Payments Owner. Các tình huống do người điều phối đưa ra:

1. Phút 0: checkout 5xx tăng, số restart tăng.
2. Phút 4: hai pod r42 CrashLoopBackOff, r41 còn Ready.
3. Phút 7: previous logs lỗi lúc cache warmup.
4. Phút 10: một pod OOMKilled, pod khác exit 1.
5. Phút 13: DBA cảnh báo rollback có nguy cơ schema.
6. Phút 16: TL đề xuất tắt flag nhưng approver chưa phản hồi.
7. Phút 19: Operator phát hiện context nhắm sai vùng.
8. Phút 22: approval có scope giới hạn; nhóm mô phỏng change.
9. Phút 25: 5xx giảm nhưng backlog và giao dịch chờ còn cao.
10. Phút 30: IC chốt trạng thái, owner phần tồn, lịch Comms và hậu kiểm.

Người quan sát cần đánh giá: phân biệt symptom và root cause; thu bằng chứng trước thay đổi; owner cho mọi workstream; approval và target readback; tránh change trùng; giám sát nghiệp vụ; cập nhật đúng sự thật; runbook action có người và hạn.

## 26. Phòng ngừa tái diễn

### Ứng dụng và resilience

- Thiết kế startup có lỗi rõ và log an toàn, không lộ secret.
- Retry có giới hạn, backoff/jitter, deadline và circuit breaker cho dependency.
- Phân biệt startup, readiness và liveness theo mục đích; không dùng liveness để phản ánh mọi lỗi downstream.
- Graceful shutdown cho request và worker, bảo đảm ack/idempotency phù hợp.
- Có giới hạn concurrency, batch size, cache, pool và resource theo profile thực.

### Triển khai và cấu hình

- Canary/rolling rollout có tiêu chí Ready và user-success, dừng khi vượt guardrail.
- Kiểm thử cold start, probe, OOM peak và tình huống dependency chậm.
- Giữ backwards/forwards compatibility với DB schema và message khi có rollback.
- Validate image, env, Secret/ConfigMap, quyền mount và endpoint trước phát hành.
- Thử đường mitigation có scope hẹp, có rollback plan và owner.

### Observability và alerting

| Tín hiệu | Dùng để phát hiện | Lưu ý |
| --- | --- | --- |
| Restart count/rate | Chu kỳ restart bất thường. | Phân đoạn theo container, version, thời điểm rollout. |
| Ready/desired replicas | Suy giảm capacity nhận traffic. | Không đánh đồng Deployment desired với usable capacity. |
| OOMKilled/memory peak | Resource limit, pressure. | Cần dữ kiện lịch sử trước khi process chết. |
| Liveness/readiness events | Sai probe hoặc app chưa sẵn sàng. | Hai loại probe có hệ quả khác nhau. |
| HTTP/gRPC errors, p95/p99 | Triệu chứng người dùng. | Đọc cùng traffic, vùng, version. |
| Queue lag/retry/dead-letter | Ảnh hưởng tác vụ bất đồng bộ. | Đo đúng đắn dữ liệu, không chỉ throughput. |
| Deployment/config timeline | Liên hệ sự cố với thay đổi. | Tương quan không tự kết luận root cause. |
| Synthetic transaction/business success | Xác minh recovery thực. | Dùng dữ liệu thử được phép và an toàn. |

Một alert tốt có owner, đường liên hệ, dịch vụ/version/region, nguồn metric và gợi ý read-only triage, thay vì chỉ gửi “container restarting” không có ngữ cảnh.

## 27. Postmortem không đổ lỗi và cải tiến runbook

Một hậu kiểm tốt cần hỏi **vì sao lỗi trở thành restart storm, tại sao giảm tác động mất thời gian và công cụ/quy trình nào cần cải tiến**, không chỉ truy một dòng code làm tiến trình crash.

### Câu hỏi hậu kiểm

1. Tín hiệu nào chứng minh cơ chế kết thúc: exception, OOM, probe, signal hay dependency?
2. Vì sao staging/canary/cold-start test không phát hiện kịch bản này?
3. Ready capacity và user impact có được đo sớm không, hay chỉ nhìn restartCount?
4. Tự restart có làm dependency quá tải thêm hay gây side effect dữ liệu không?
5. Requests/limits và probe được chọn từ dữ liệu đo hay giả định cũ?
6. Có thao tác nào làm mất previous logs/coredump trước khi điều tra không?
7. Có blocker approval hoặc quyền truy cập nào khiến mitigation chậm không?
8. Rollback có được kiểm tra schema/event compatibility không?
9. Comms và resolved có dựa trên nghiệp vụ thực và thông tin có nguồn không?
10. Incident record và handoff có đủ để ca tiếp hiểu thay đổi đang chạy không?

### Hành động cải tiến mẫu

| Phát hiện | Action | Kiểm chứng |
| --- | --- | --- |
| Previous logs mất khi pod bị thay. | Runbook thu log và central logging có quyền. | Game day thu được fatal message từ vòng crash trước. |
| Startup probe quá ngắn. | Kiểm thử cold-start distribution và điều chỉnh probe. | Diễn tập warmup chậm và hung process. |
| OOM khi traffic burst. | Memory profiling, giới hạn concurrency/batch. | Load test có đo peak và node pressure. |
| Startup fail-fast tạo DB connection storm. | Bounded retry, jitter và connection cap. | Chaos test DB timeout trong môi trường được phép. |
| Rollback không tương thích schema. | Compatibility gate trước emergency rollback. | Game day version cũ không hiểu message mới. |
| Operator suýt chạy sai context. | Context preflight, readback và scope kiểm tra. | Diễn tập target sai không bị thực thi. |
| Worker bị xử lý giao dịch lặp. | Idempotency/ack tests và nghiệp vụ đối soát. | Crash injection trước/sau điểm ack. |
| HTTP xanh nhưng backlog còn cao. | Business recovery DoD và Payments owner. | Game day API khỏe nhưng queue còn tồn. |

Mỗi action cần **owner, hạn, điều kiện hoàn tất và phép kiểm thử lại**. Postmortem không đổ lỗi không xóa trách nhiệm; nó chuyển trọng tâm từ phán xét cá nhân sang thiết kế hệ thống, runbook, quyền và kiểm soát giúp người trực tiếp theo ra quyết định an toàn hơn.

## Ghi nhớ

**CrashLoopBackOff hoặc tiến trình restart liên tục là triệu chứng, không phải nguyên nhân gốc và không tự nói mức ảnh hưởng người dùng.** Hãy bắt đầu với **ready capacity, lỗi dịch vụ và hành trình nghiệp vụ**; thu **Last State, exit code, previous logs, events, metric và timeline thay đổi** trước khi can thiệp. Phân biệt exception, OOM, probe, dependency, config và hành vi điều phối. Không gọi exit 137 là memory leak chắc chắn hoặc gọi pod Running là recovered. IC giữ mục tiêu và nhịp quyết định; TL/SME cung cấp bằng chứng/phương án; approver quyết định đúng quyền; Operator thực thi có guardrail; Comms công bố điều đã xác minh. Đóng vòng ứng cứu bằng **ổn định tiến trình, capacity đủ, SLO phục hồi, giao dịch đúng và việc tồn có owner**, sau đó học từ nguyên nhân hệ thống qua postmortem không đổ lỗi.
