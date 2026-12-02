# Kiểm tra lỗi khởi động, readiness và phụ thuộc chưa sẵn sàng

Một dịch vụ có thể ngừng phục vụ mà tiến trình không thực sự crash: image đã khởi chạy, log báo “HTTP server listening”, nhưng readiness vẫn thất bại, Kubernetes không đưa pod vào danh sách endpoint sẵn sàng nhận traffic. Ở tình huống khác, ứng dụng không vượt qua bước nạp cấu hình hoặc migration nên liên tục khởi động lại. Cũng có trường hợp tất cả pod cùng chờ database hoặc identity provider khôi phục; mỗi lần pod restart lại tạo một làn sóng kết nối mới khiến dependency càng quá tải.

**Khởi động thành công, sẵn sàng nhận việc và thật sự phục vụ người dùng là ba trạng thái phải kiểm chứng riêng.** Điều tra cần tìm **điểm chặn trên đường từ process start đến readiness và hành trình nghiệp vụ**, đồng thời phân biệt lỗi ứng dụng với dependency, probe, rollout, service discovery và cơ chế điều phối traffic. Chạy lệnh restart hàng loạt hoặc chỉnh probe cho xanh không tự giải quyết vấn đề và có thể che lỗi dữ liệu.

Bài thuộc chương **Sự cố ứng dụng** trong module **DEVOPS_INCIDENT_MANAGEMENT**: xây dựng năng lực phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra và giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, viết postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Trọng tâm là **kiểm tra lỗi khởi động, readiness và phụ thuộc chưa sẵn sàng** trong dịch vụ Kubernetes, container hoặc máy chủ có process supervisor. Các lệnh, mốc giờ, ngưỡng và cấu hình là ví dụ học tập; mọi can thiệp production phải theo policy và quyền của tổ chức.

> **Nguyên tắc:** Khi một workload chưa sẵn sàng, hỏi **đang kẹt ở giai đoạn nào, vì bằng chứng gì và tác động tới người dùng ra sao**. Readiness sai không được sửa bằng cách gửi traffic vào pod không đủ điều kiện; dependency tạm lỗi cũng không nên mặc định kích hoạt liveness restart cho toàn bộ fleet.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **startup failure, init container blocker, container restart, Running, ContainersReady, Pod Ready, readiness probe và khả năng phục vụ thực tế**.
2. Hiểu vai trò khác nhau của **startup, liveness và readiness probes** và quan hệ của chúng với traffic routing.
3. Điều tra cấu hình/biến môi trường, secret, network/DNS, TLS, DB migration, service discovery, external API và các dependency trong quá trình khởi động.
4. Thu thập bằng chứng Kubernetes, log hiện tại/lần trước, events, EndpointSlice, rollout, app telemetry và dependency health mà không làm lộ bí mật.
5. Thiết kế giả thuyết có kiểm chứng, phân biệt **dependency cần thiết cho readiness** với dependency chỉ cần cho một nhánh chức năng.
6. Chọn mitigation theo phạm vi và rủi ro, có **approval, guardrail, Operator readback, rollback và tiêu chí dừng**.
7. Xác nhận recovery bằng ready capacity, đường nhận traffic, SLO, kết nối mới và hành trình nghiệp vụ.
8. Thực hành incident record, tình huống điển hình, checklist và diễn tập phản hồi không đổ lỗi.

## 1. Mô hình vòng đời: từ được triển khai đến phục vụ thành công

Một ứng dụng trải qua nhiều tầng chuyển trạng thái. Không có một cột trạng thái duy nhất chứng minh toàn bộ hệ thống đã sẵn sàng.

| Giai đoạn | Điều gì đang diễn ra? | Ví dụ blocker | Bằng chứng cần xem |
| --- | --- | --- | --- |
| **Được lên lịch** | Scheduler chọn node và chuẩn bị tài nguyên workload. | Thiếu CPU/memory, node selector, taint/toleration, quota. | PodScheduled condition, scheduling events. |
| **Chuẩn bị container** | Image pull, volume mount, Secret/ConfigMap materialization, network sandbox. | ImagePullBackOff, FailedMount, thiếu secret/key, storage. | Pod events, container waiting reason. |
| **Init** | Init container hoặc bước khởi tạo theo thiết kế chạy. | Init đang đợi DB, migration lock, init error. | Init container status, logs, events. |
| **Process start** | Entrypoint chạy, nạp config và runtime. | Missing env, sai command/permission, exception, runtime error. | Current/previous logs, exit code, Last State. |
| **App initialization** | Warmup, load cache/schema, tạo connection pool, đăng ký route. | DB down, TLS, startup timeout, pool exhaustion. | Startup milestones, spans, dependency errors. |
| **Ready for traffic** | Probe/điều kiện readiness của workload đạt. | Health endpoint fail, custom readiness gate chưa đạt. | Pod conditions, probe events, application readiness. |
| **Discovered/routed** | Service, EndpointSlice, mesh, ingress hoặc LB nhìn thấy backend phù hợp. | Selector sai, target port sai, EndpointSlice stale, policy. | Service/EndpointSlice/ingress/mesh metadata. |
| **Business healthy** | Request và tác vụ thực hoàn tất theo tiêu chí. | 5xx, latency, sai giao dịch, queue backlog, auth errors. | SLO, traces, synthetic transaction, business metrics. |

Một container có trạng thái **Running** chỉ cho biết tiến trình đang chạy tại thời điểm đó. Pod **Ready** phản ánh điều kiện orchestration được cấu hình, không tự chứng minh từng luồng nghiệp vụ đều thành công. Thậm chí một pod Ready có thể không nhận traffic nếu Service selector, networking hoặc upstream routing bị sai.

### Ba câu hỏi tách biệt

- **Chạy được chưa?** Process và container đã start, có exit/restart không?
- **Sẵn sàng chưa?** Ứng dụng có đáp ứng contract readiness, các điều kiện khác của pod có đạt không?
- **Dùng được chưa?** Traffic thực tới đúng backend và người dùng hoàn thành tác vụ mà không làm sai dữ liệu không?

Phân biệt ba câu này ngăn incident “đã khôi phục vì pod Running” khi khách hàng vẫn timeout.

## 2. Nhận diện đúng trạng thái Kubernetes

**Pod phase**, **container state**, **Pod conditions** và các reason dạng Waiting là các lớp riêng. Chúng không nên được gộp thành một nhãn duy nhất.

| Quan sát | Có thể diễn giải | Không được mặc định |
| --- | --- | --- |
| **Pod Pending** | Chưa hoàn tất scheduling/chuẩn bị; có thể chờ init/image/volume. | Ứng dụng đã thực thi rồi crash. |
| **Pod Running** | Pod đã gắn node, container chính có thể đang chạy hoặc bắt đầu lại. | Mọi container và app đều Ready. |
| **Pod Succeeded** | Tất cả container tương ứng hoàn thành theo workload. | Service dài hạn đang phục vụ. |
| **Pod Failed** | Pod đã kết thúc không thành công theo chính sách/điều kiện. | Tất cả lỗi đều là code bug. |
| **ImagePullBackOff** | Kéo image thất bại và đang backoff. | Process đã chạy và crash. |
| **CreateContainerConfigError** | Có vấn đề cấu hình để tạo container, có thể thiếu key/ref. | Readiness endpoint sai. |
| **CrashLoopBackOff** | Container trước đó liên tục kết thúc, kubelet chờ restart. | Root cause là Kubernetes. |
| **Init:…** | Giai đoạn init chưa hoàn tất hoặc đang gặp lỗi. | Main app đã chạy. |
| **0/N Ready** | Không đủ số container/pod đạt điều kiện readiness. | Chắc chắn do probe; còn có init, startup và các conditions. |
| **ContainersReady=True, Ready=False** | Containers có thể đạt readiness nhưng Pod còn điều kiện/gate khác chưa đạt. | Probe của ứng dụng hỏng. |
| **Deployment Available=False/Progressing=False** | Controller đang báo điều kiện availability/progress chưa đạt theo cấu hình. | Nguyên nhân cụ thể là một pod crash. |

**CrashLoopBackOff không phải Pod phase chuẩn.** Nó thường là **reason** của trạng thái Waiting của container. Khi người trực chỉ gửi ảnh “CrashLoopBackOff” mà không có Last State/exit code/log, đội chưa biết vì sao process kết thúc.

### Các thông tin phải ghép theo cùng Pod và container

- **Container State:** Waiting, Running hoặc Terminated.
- **Last State:** lần kết thúc trước, reason, exit code, timestamps.
- **Restart Count:** có đang tăng và bắt đầu từ lúc nào?
- **Ready/Started:** trạng thái của container trong pod status.
- **Init container statuses:** đã hoàn tất chưa; có container init thất bại không?
- **Pod conditions:** PodScheduled, Initialized, ContainersReady, Ready và readiness gates nếu có.
- **Events:** image, mount, probe, scheduling, eviction, network.
- **Revision/node/zone:** lỗi tập trung theo phiên bản hay hạ tầng?

Trong pod nhiều container, một sidecar bị lỗi hoặc chưa Ready cũng có thể ảnh hưởng readiness toàn pod. Không chỉ nhìn logs của container ứng dụng chính.

## 3. Startup, liveness và readiness probes: ba câu hỏi khác nhau

| Loại probe | Câu hỏi cần trả lời | Hậu quả thường gặp khi không đạt |
| --- | --- | --- |
| **Startup probe** | Ứng dụng đã hoàn thành giai đoạn khởi động ban đầu chưa? | Kubelet có thể restart container khi thất bại vượt ngưỡng; khi startup probe đang chờ thành công, liveness/readiness của container đó chưa hoạt động. |
| **Liveness probe** | Tiến trình có ở trạng thái cần restart để tự phục hồi không? | Sau các lần thất bại theo cấu hình, kubelet có thể restart container. |
| **Readiness probe** | Instance có đang ở trạng thái phù hợp nhận traffic ngay bây giờ không? | Container/Pod bị đánh dấu chưa Ready, thường không được chọn làm endpoint sẵn sàng cho Service; **không trực tiếp restart container**. |

**Readiness failure không phải crash.** Nếu readiness trả 503 vì database unavailable, kubelet thông thường không giết container chỉ do readiness. Ngược lại, liveness quá nhạy có thể biến một dependency tạm chậm thành hàng loạt container restarts.

### Startup probe và ứng dụng khởi động chậm

Startup probe hữu ích khi ứng dụng cần warmup JVM, preload model, cache hoặc schema trong thời gian dài. Khi được cấu hình, nó cho ứng dụng cửa sổ khởi động trước khi liveness/readiness bắt đầu kiểm tra theo cơ chế Kubernetes. Nhưng cửa sổ quá dài có thể che **startup thực sự mắc kẹt**; quá ngắn có thể khiến container bị giết lặp lại.

### Liveness không nên phản ánh mọi dependency

Một endpoint liveness gọi tất cả DB, cache, message broker và provider có thể trả fail khi bất kỳ dependency nào chậm. Khi toàn bộ fleet restart đồng thời:
1. Ready capacity giảm;
2. connection pools bị tạo lại;
3. caches warmup cùng lúc;
4. dependency nhận connection storm;
5. service càng khó phục hồi.

Nếu process vẫn có thể đợi dependency và tiếp tục sau khi phía ngoài hồi lại, **liveness nên phản ánh khả năng sống/phục hồi của chính process**. Những dependency quyết định nhận traffic có thể thuộc readiness; dependency tùy chọn nên có chính sách degrade/route riêng. Đây là nguyên tắc thiết kế, không phải yêu cầu endpoint giống nhau cho mọi service.

### Readiness cũng không nên kiểm tra vô hạn

Một readiness endpoint gọi DB, cache và provider nối tiếp có thể timeout vì chính nó tốn tài nguyên. Việc kiểm tra quá thường xuyên có thể thêm tải lên dependency đang suy giảm. Hãy xác định một **readiness contract** đủ mạnh để bảo vệ traffic nhưng nhẹ, có timeout, không tạo tác dụng phụ và phù hợp chức năng của service.

## 4. Readiness contract: “đủ sẵn sàng” nghĩa là gì?

Contract readiness phải được định nghĩa cho **loại workload và luồng được phục vụ**, thay vì đơn giản “HTTP server trả 200”.

### Bảng phân loại dependency cho readiness

| Dependency hoặc điều kiện | Có bắt buộc cho readiness không? | Cách suy luận |
| --- | --- | --- |
| Router/HTTP stack chưa khởi tạo. | Thường có. | Chưa thể nhận bất kỳ request hữu ích nào. |
| Cấu hình và quyền tối thiểu chưa hợp lệ. | Có nếu không thể vận hành an toàn. | Không gửi traffic vào ứng dụng dùng endpoint/identity sai. |
| Database bắt buộc để xử lý mọi request. | Có thể có, tùy architecture. | Nếu mọi request đều thất bại, nên loại instance khỏi traffic; nhưng tránh kiểm tra quá nhạy và cascade. |
| Database chỉ dùng cho tác vụ ghi, API còn chức năng đọc. | Phụ thuộc contract và khả năng route/degrade. | Có thể cần readiness theo loại traffic hoặc degraded mode. |
| Dịch vụ analytics không thiết yếu cho checkout. | Thường không nên làm readiness của checkout phụ thuộc vào nó. | Có thể bỏ qua/queue analytics khi provider lỗi nếu thiết kế an toàn. |
| Cache có thể tái tạo và có fallback. | Thường không nhất thiết. | Miễn fallback đủ capacity và không làm quá tải DB. |
| Mô hình ML bắt buộc nạp trước khi inference. | Thường có cho worker inference. | Chỉ Ready sau khi model có thể trả kết quả hợp lệ. |
| Consumer Kafka chưa có assignment. | Tùy worker contract. | Không nên dùng readiness của HTTP Service như thay thế health của job worker. |
| Migration không tương thích còn đang chạy. | Có thể cần chặn Ready. | Nếu app phục vụ sẽ tạo/đọc dữ liệu sai schema, phải giữ an toàn. |
| Downstream provider lỗi toàn vùng. | Tùy khả năng degrade, traffic routing và tính toàn cục của lỗi. | Gating toàn fleet đôi khi làm toàn bộ Service không còn endpoint. |

Không nên mặc định tất cả dependency đều bắt buộc. Một hệ thống có 20 dependency nhưng chỉ hai dependency quan trọng cho request nhận vào cần được phân loại dựa trên **đường găng nghiệp vụ**.

### Điều kiện an toàn và điều kiện tiện lợi

- **Safety requirement:** chặn traffic vì nhận request có thể ghi dữ liệu sai hoặc lộ dữ liệu. Thường phải ưu tiên.
- **Functional requirement:** chặn traffic vì service thực sự chưa thể hoàn thành chức năng cốt lõi.
- **Performance/warmup:** ứng dụng có thể phục vụ nhưng chậm ban đầu; cân nhắc startup/readiness và capacity.
- **Optional dependency:** có thể degrade có kiểm soát; không nhất thiết đưa vào liveness/readiness.
- **Background task:** không nhất thiết gắn vào readiness của HTTP listener; phải theo dõi riêng tiến triển và tính đúng đắn.

Việc lựa chọn phụ thuộc SLO, kiến trúc, định nghĩa chức năng và chính sách. Tránh “sửa readiness bằng cách luôn trả 200” nếu điều đó đưa traffic tới instance không thể hoàn thành yêu cầu.

## 5. Điều gì xảy ra khi Pod chưa Ready?

Với Kubernetes Service thông thường, controller phản ánh Pod conditions trong các endpoint resources như **EndpointSlice**. Những endpoint chưa sẵn sàng thường không được đưa vào tập backend khả dụng theo logic Service. Nhưng **đường dữ liệu thực tế còn gồm ingress controller, service mesh, proxy, connection pool, external load balancer và kết nối đang mở**.

### Các tầng cần phân biệt

1. **Container readiness probe** có đạt?
2. **Pod Ready condition** có đạt, có custom readiness gates?
3. **Service selector** có chọn đúng pod labels?
4. **EndpointSlice** có địa chỉ/port/conditions phù hợp?
5. **Service/ingress/mesh/LB** đã nhận thay đổi route và health chưa?
6. **New requests/connections** có đến backend khỏe không?
7. **Existing sessions/long-lived connections** có còn đi tới backend cũ không?
8. **Business response** có đúng từ góc nhìn người dùng không?

**Readiness không bảo đảm ngắt tức thì mọi kết nối đã tồn tại.** Phụ thuộc network components và giao thức (HTTP keep-alive, WebSocket, gRPC streaming), traffic đang chạy có thể tiếp tục hoặc bị điều phối theo cơ chế riêng. Khi drain/restart, cần phối hợp termination grace, application shutdown và routing nếu service yêu cầu.

### Hai tình huống đối lập

- **Pod Not Ready, Service không có endpoint:** Dù process Running, client nhận timeout/503 hoặc lỗi route. Cần xem readiness và số backend còn hoạt động.
- **Pod Ready nhưng Service selector sai:** Readiness xanh nhưng EndpointSlice trống hoặc chọn nhầm pods; phải sửa Service/discovery/routing theo change policy.

Không kết luận “readiness probe hỏng” khi vấn đề thật là Service selector hoặc gateway health check.

## 6. Phân loại lỗi ở điểm khởi động

| Giai đoạn lỗi | Dấu hiệu | Nhánh điều tra |
| --- | --- | --- |
| **Scheduling** | Pending, FailedScheduling, quota hoặc node constraint. | Platform: capacity, affinity, taints/tolerations, quota. |
| **Image pull** | ErrImagePull/ImagePullBackOff. | Registry, image ref, service identity, network. |
| **Secret/ConfigMap/volume** | CreateContainerConfigError, FailedMount. | Namespace, resource/key refs, CSI, IAM/RBAC, sync status. |
| **Init step** | Init container error/loop/đợi quá lâu. | Init logs, migration lock, dependency readiness, retries. |
| **Entrypoint/runtime** | Container exit nhanh, CrashLoopBackOff, exitCode. | Command, permission, executable, code exception, missing env. |
| **Startup probe** | Startup probe failed, Killing, restart. | Startup duration, path, port, failureThreshold, CPU, dependencies. |
| **Liveness probe** | App có thể Running rồi bị restart, events Unhealthy/Killing. | Health contract, GC, CPU throttle, endpoint timeout. |
| **Readiness probe** | Process Running, Ready=False, restartCount không tăng. | Endpoint, container port, app readiness state và dependency. |
| **Custom readiness gate** | ContainersReady=True, Pod Ready=False. | Gate controller/condition và chính sách được tổ chức định nghĩa. |
| **Service discovery** | Pod Ready nhưng không được route. | Labels/selectors, EndpointSlice, port/targetPort, ingress/mesh. |
| **Business readiness** | Probe 200, người dùng vẫn lỗi. | Auth, DB operation, queue, synthetic transaction và routing thực. |

Một thông điệp “startup failure” trên dashboard có thể bao hàm cả **chưa tạo được container** và **đã chạy nhưng không bao giờ Ready**. Phân nhánh trước khi đổi application code.

## 7. Bộ quan sát Kubernetes: thu bằng chứng read-only

Các lệnh sau minh họa cách đọc **trạng thái và metadata** trên cluster/namespace đã được phép. Đừng chạy lệnh khác hoặc thao tác production chỉ dựa trên bài học. Kết quả có thể chứa tên dịch vụ, image, annotation hoặc dữ liệu cấu hình nội bộ; chỉ chia sẻ phần đã làm sạch theo quyền.

### 7.1. Xác nhận đúng môi trường và workload

~~~bash
kubectl config current-context
kubectl get deployments -n <namespace>
kubectl get pods -n <namespace> -l app=<app-label> -o wide
kubectl get replicasets -n <namespace>
kubectl get service <service-name> -n <namespace>
~~~

Kiểm tra **desired/updated/ready/available**, revisions, pod age, node/zone và Service selector. Không chỉ lấy kết quả từ một pod; hãy xem tỷ lệ toàn fleet và các phiên bản khác nhau.

### 7.2. Đọc Pod status và event

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

**Cảnh báo:** Pod YAML và describe có thể chứa env literals hoặc annotations nhạy cảm; không copy nguyên văn vào kênh incident rộng. Khi cần xem cụ thể env/Secret refs, dùng quyền thích hợp và **redact** trước khi chia sẻ; không in toàn bộ giá trị secret.

Trong kết quả, tập trung vào:
- **PodScheduled / Initialized / ContainersReady / Ready** và readiness gates.
- Init container state/Last State và logs liên quan.
- Container Waiting/Running/Terminated, Last State reason và restartCount.
- Events như FailedScheduling, FailedMount, BackOff, Unhealthy, Killing.
- **Probes** path, port, timing và event reason theo đúng container.
- **Timestamp** của lần khởi động, chuyển trạng thái và thời điểm lỗi.

### 7.3. Thu logs đúng container, đúng lượt

~~~bash
# Log container hiện tại.
kubectl logs <pod-name> -n <namespace> -c <container-name> \
  --timestamps --tail=200

# Log lần chạy trước nếu container đã restart và dữ liệu còn.
kubectl logs <pod-name> -n <namespace> -c <container-name> \
  --previous --timestamps --tail=200

# Log init container được chỉ định.
kubectl logs <pod-name> -n <namespace> -c <init-container-name> \
  --timestamps --tail=200
~~~

**Previous logs** hữu ích khi startup exception khiến container sống rất ngắn. Nhưng không phải luôn có bản cũ: pod có thể đã thay, log rotate hoặc không có lần restart. Khi đó dùng central logging và trace đúng quyền.

### 7.4. Kiểm tra Service và EndpointSlice

~~~bash
kubectl describe service <service-name> -n <namespace>
kubectl get endpointslices -n <namespace> \
  -l kubernetes.io/service-name=<service-name>
kubectl describe endpointslice <endpointslice-name> -n <namespace>
~~~

EndpointSlice chứa **địa chỉ, ports và endpoint conditions**, có thể gồm ready/serving/terminating tùy trạng thái và phiên bản. Diễn giải cần tính đến Service config, pod termination và network layer. **Không in URL chứa token hoặc header xác thực** khi thử từ góc nhìn client.

### 7.5. Đối chiếu Deployment rollout

~~~bash
kubectl describe deployment <deployment-name> -n <namespace>
kubectl rollout history deployment/<deployment-name> -n <namespace>
kubectl get pods -n <namespace> -o wide
~~~

Chú ý:
- Pod thuộc revision nào và cách rollout tạo Pod mới?
- Ready replicas/available replicas có đạt mức an toàn trong quá trình triển khai?
- Pod mới không Ready khiến rollout bị kẹt hay pod cũ đang được giảm?
- Có condition **ProgressDeadlineExceeded** trên Deployment không? Đó là tín hiệu controller không đạt tiến triển theo deadline, **không phải nguyên nhân gốc**.
- Có khác biệt về probe/config/namespace/service account/node ở nhóm lỗi?

## 8. Lựa chọn đúng log, metric và phép thử

Khi app không Ready, cần kết hợp **hành vi bên trong process** và **điều kiện từ bên ngoài**, tránh chỉ “curl /health”.

| Nguồn dữ kiện | Trả lời câu hỏi | Giới hạn |
| --- | --- | --- |
| App startup logs | Đã đến mốc nạp config, kết nối, cache, route chưa? | Có thể bị sampling hoặc thiếu thời điểm; tránh log secrets. |
| Init container logs | Migration/init/bootstrap đang làm gì? | Main container có thể chưa chạy. |
| Startup duration histogram | Cold start thực mất bao lâu theo version/zone? | P99 quan trọng hơn một lần thử thành công. |
| Readiness transition metrics | Pod chuyển Not Ready→Ready/Ready→Not Ready khi nào? | Không chứng minh routing hoặc business healthy. |
| Probe events | Probe nào fail, vì lý do gì, gần với restart không? | Error message có thể gộp timeout/network/app response. |
| Dependency traces | App đang chờ bước DNS, TLS, DB auth, connection pool hay query? | Phải có trace context; sampling có thể bỏ sót. |
| DNS/network telemetry | Tên có resolve đúng, route/network policy hợp lệ? | Không chứng minh credential hoặc application semantics. |
| DB/cache/provider health | Downstream đang down, chậm, auth reject hay quá tải? | Healthy dashboard tổng thể có thể che lỗi theo tenant/vùng. |
| Service/EndpointSlice/mesh | Backend có được chọn và route đúng không? | Existing connections có thể còn theo route cũ. |
| Synthetic transaction | Người dùng thực hiện được luồng trọng yếu không? | Một test có thể bỏ sót cohort/tenant và dữ liệu tồn. |

### Mẫu startup milestones an toàn

~~~text
10:12:08.120Z  startup_phase=config_validation outcome=success
10:12:08.490Z  startup_phase=dependency_dns outcome=success
10:12:09.100Z  startup_phase=database_auth outcome=success
10:12:09.210Z  startup_phase=migration_compatibility outcome=success
10:12:11.940Z  startup_phase=cache_warmup outcome=in_progress
10:12:13.600Z  readiness_state=false reason=warmup_incomplete
10:12:19.500Z  readiness_state=true version=r42
~~~

Không log password, connection string có credential, access token, session cookie hoặc payload người dùng. Các **reason codes và mốc pha** thường đủ để chẩn đoán vị trí bị kẹt.

## 9. Lỗi cấu hình, secret và thiếu biến môi trường

Lỗi startup có thể do config/schema hoặc quyền chứ không phải process code. Một Deployment r42 yêu cầu DB_HOST, DB_USER và secret reference nhưng manifest chỉ cung cấp tên cũ.

### Dấu hiệu cần phân biệt

1. **Thiếu key env tại runtime:** app báo missing required setting, có thể exit 1; previous log chứa tên khóa.
2. **Secret reference không tồn tại:** container chưa khởi tạo đúng, events có thông tin config error.
3. **Secret có tồn tại nhưng app không nạp:** sai namespace, key, envFrom naming, source sync hoặc cơ chế reload.
4. **Credential không hợp lệ:** process start nhưng DB/IDP trả lỗi auth, readiness có thể fail.
5. **Rotation chưa đồng bộ:** một số pod mới dùng phiên bản khác pod cũ; connection mới lỗi khi credential cũ bị revoke.
6. **Trust/TLS failure:** CA bundle, hostname, mTLS identity, expiry hoặc thời gian đồng bộ sai.
7. **Config precedence:** file/env/flags/remote config ghi đè nhau, app dùng endpoint khác mong đợi.

### Thu bằng chứng mà không lộ secret

- So sánh **tên khóa/reference**, source config revision và application version.
- Kiểm tra Kubernetes events, metadata Secret/ConfigMap, sync controller conditions.
- Hỏi IAM/Secrets Owner về permission/expiry/version trong hệ thống có quyền.
- Xác minh **new connection authentication outcome**, không in credential.
- Không dùng lệnh in toàn bộ environment, Secret YAML/base64 hay private key vào incident chat.
- Không tắt TLS verify, chuyển Secret sang ConfigMap hoặc dùng credential của người khác để làm dashboard xanh.

**Secret tồn tại không chứng minh app đã sử dụng đúng phiên bản.** Đặc biệt env injected khi container start không tự refresh theo thay đổi Secret/ConfigMap; file projection có thể cập nhật sau một độ trễ nhưng app phải hỗ trợ reload hoặc restart có kiểm soát.

## 10. DNS, service discovery, network và TLS trước readiness

Ứng dụng có thể bị kẹt ở bước tìm dependency, dù dependency thực tế vẫn hoạt động ở nơi khác.

### Các failure mode

| Nhóm | Triệu chứng | Hướng kiểm tra |
| --- | --- | --- |
| **DNS resolve** | Name resolution failed, NXDOMAIN hoặc timeout. | Hostname, search domain, service name/namespace, DNS service health. |
| **Service selector/endpoints** | Pod Ready nhưng Service không tìm thấy backend. | Selector/labels, EndpointSlice, readiness và target port. |
| **Network route/policy** | Connection timeout, reset hoặc refused theo vùng. | Route, NetworkPolicy, firewall, listener port, egress identity. |
| **TLS certificate/CA** | Handshake failed, unknown CA, cert expired, hostname mismatch. | Expiry, issuer, chain, SNI/trust, không tắt verify. |
| **mTLS/service mesh** | Proxy sidecar chưa Ready, identity/trust chưa đồng nhất. | Mesh configuration, sidecar startup/readiness và policy. |
| **Provider rate limit** | 429/503 khi nhiều pod cùng initialize. | Quota, concurrency, retry/backoff/jitter, vùng. |
| **Auth/IAM** | 401/403/AccessDenied dù TCP thành công. | Credential version, audience, role, provider auth logs. |

### Phân biệt ba lỗi kết nối

- **Connection refused:** địa chỉ và route có thể tới nơi nhưng không có listener thích hợp hoặc kết nối bị từ chối.
- **Connection timeout:** có thể là mất đường đi, policy, quá tải hoặc endpoint không phản hồi; chưa đủ kết luận DNS hay auth.
- **TLS/auth rejection:** có kết nối đến một bước giao thức nhưng identity/trust/permission không đạt.

Đừng dùng “ping thành công” làm bằng chứng HTTP/gRPC/TLS và nghiệp vụ thành công; kiểm tra ở **đúng giao thức, từ đúng vị trí mạng và bằng phương thức có quyền**.

## 11. Database: sẵn sàng kết nối khác với sẵn sàng dùng schema

Database health endpoint trả OK không có nghĩa ứng dụng đã có:
- user/role với quyền đúng;
- schema và migration tương thích;
- connection pool có headroom;
- dữ liệu tham chiếu/cache cần để phục vụ;
- transaction isolation phù hợp và lock contention trong ngưỡng;
- khả năng thực thi query thật theo SLA.

### Phân biệt giai đoạn kết nối

| Giai đoạn | Lỗi điển hình | Người cần tham gia |
| --- | --- | --- |
| DNS/connect | Wrong host, timeout, route. | Platform/Network/DBA. |
| TLS/auth | Cert chain, password rotated, IAM token expired. | DBA/IAM/Security. |
| Connection pool | Connections exhausted, checkout wait quá dài. | App TL và DB Owner. |
| Schema compatibility | Column/table thiếu, version app-schema không khớp. | App Lead, DBA/Data Owner. |
| Migration bootstrap | Lock/migration chạy quá lâu hoặc thất bại. | Migration Owner, DBA, TL. |
| First useful query | Query timeout, permission, lock hoặc dữ liệu lỗi. | DBA, Service Owner, Business Owner. |

### Cẩn trọng với migration trong startup

Nếu mỗi replica đều chạy schema migration khi khởi động, nhiều pod có thể tranh cùng migration lock hoặc phụ thuộc vào một migration đang thất bại. Một số migration thay đổi dữ liệu không thể rollback đơn giản. **Không kill migration, drop lock hoặc chạy lại thủ công** khi chưa biết trạng thái commit và phê duyệt Data Owner. Trong incident, tách trách nhiệm:
- Migration Owner/DBA xác minh tiến triển, lock và tính tương thích.
- App TL xác định startup cần block đến giai đoạn nào.
- IC điều phối lựa chọn giảm tác động, thời gian và truyền thông.
- Operator chỉ thay đổi production theo runbook/approval.

Khởi động “thành công” sau khi bỏ kiểm tra schema có thể khiến app ghi dữ liệu sai. Guardrail dữ liệu quan trọng hơn màu xanh của readiness.

## 12. Khi dependency chưa sẵn sàng: fail-fast, retry hay degrade?

Ba cách tiếp cận có ưu và rủi ro riêng; không có một đáp án áp dụng cho mọi dependency.

### Fail-fast

App cố kết nối và **thoát process** nếu dependency không có mặt. Có thể hợp lý nếu không còn cách chạy an toàn, nhưng nếu dependency chỉ chậm vài giây, toàn bộ fleet có thể restart storm và connection storm.

### Retry tại startup

App chờ và thử lại trong **ngân sách thời gian hữu hạn**, có timeout, exponential backoff/jitter và observability. Cần tránh:
- retry đồng loạt không jitter;
- giữ init container mãi mà không có alert/escalation;
- startup deadline quá ngắn so với dependency warmup;
- startup deadline quá dài khiến rollout đứng mà không phát hiện;
- retries không idempotent hoặc tạo tác dụng phụ dữ liệu.

### Degraded mode

App cho phép một phần chức năng chạy khi dependency tùy chọn down. Cần quy định rõ **khả năng nào vẫn an toàn**, thông điệp/HTTP status theo nghiệp vụ, và giám sát degraded functionality. Không degrade bằng cách bỏ kiểm tra authorization, đọc/ghi sai dữ liệu hoặc tự retry thanh toán.

### Bảng ra quyết định

| Dependency | Nếu down thì sao? | Khả năng phản ứng |
| --- | --- | --- |
| DB bắt buộc cho mọi request ghi. | Có nguy cơ request đều thất bại hoặc sai tính toàn vẹn. | Readiness có thể false; cần điều tiết traffic và thông tin rõ. |
| Cache có fallback và DB còn capacity. | Có thể chậm nhưng phục vụ được. | Tiếp tục Ready với degraded metric và rate protection nếu phù hợp. |
| Analytics/telemetry ngoài đường găng. | Không nên làm checkout hoàn toàn dừng. | Queue/log/skip theo design, không chặn readiness. |
| Payment provider để tạo giao dịch. | Chức năng thanh toán không hoạt động, không được tạo kết quả giả. | Degrade UI/flow, báo tạm ngưng, idempotency và owner nghiệp vụ. |
| Feature config service bị ngắt. | Tùy có thể dùng last-known-good an toàn hay không. | Có giới hạn TTL, nguồn đã xác thực, không dùng giá trị bí mật hết hạn. |
| Model/asset bắt buộc cho inference. | Không thể tạo kết quả chính xác. | Startup/readiness gating tới khi load xong; SLO và capacity cần giám sát. |

**Liveness không nên giết cả fleet chỉ vì dependency ngắn hạn down** nếu process vẫn có thể tự hồi phục. Readiness có thể chặn traffic khi thật sự không đáp ứng contract nhưng cũng cần tránh cả fleet bị đánh dấu không Ready do dependency tùy chọn.

## 13. Connection storm và vòng phản hồi khi restart

~~~mermaid
flowchart TD
    A["DB/cache/provider tạm chậm hoặc lỗi"] --> B["Nhiều app khởi động cùng lúc"]
    B --> C["Connection/retry/cache warmup đồng loạt"]
    C --> D["Dependency càng quá tải"]
    D --> E["Startup/readiness kéo dài"]
    E --> F{"Probe/lifecycle policy"}
    F -- "Liveness hoặc startup kill" --> G["Container restart và lại warmup"]
    G --> B
    F -- "Readiness fail" --> H["Ready capacity giảm, traffic dồn replica còn lại"]
    H --> I["Replica khỏe cũng dễ quá tải"]
    I --> C
    E --> J["IC/TL cần điều tiết, đo và chọn mitigation an toàn"]
~~~

### Cắt vòng phản hồi bằng cách nào?

- **Giảm áp lực:** giới hạn concurrency/retry, traffic admission, canary/rolling startup, tránh đồng loạt restart.
- **Phân loại dependency:** readiness chỉ phụ thuộc các điều kiện tối thiểu an toàn.
- **Ổn định startup:** bounded retries, backoff có jitter, timeouts, pool cap, tránh tạo nhiều session cùng lúc.
- **Bảo vệ capacity:** giữ replica khỏe, kiểm tra maxUnavailable/maxSurge và khả năng zone/node.
- **Kiểm soát tác dụng phụ:** startup/migration/queue retry phải idempotent hoặc có cơ chế reconciliation.
- **Theo dõi dependency:** không chuyển toàn bộ traffic sang một nơi vừa hồi phục mà chưa đo headroom.

Tăng số pod không nhất thiết giúp nếu tất cả pod đều chờ cùng một database. Nó có thể nhân số kết nối và làm database tệ hơn.

## 14. Thiết kế probe phù hợp với thực tế khởi động

Ví dụ cấu hình dưới đây là **minh họa hình dạng**, không phải cấu hình khuyến nghị chung cho mọi dịch vụ.

~~~yaml
# Ví dụ giả định cho HTTP API trên Kubernetes.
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
      failureThreshold: 36
      timeoutSeconds: 2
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
      successThreshold: 2
~~~

Ở ví dụ, startup được dành ngân sách kiểm tra cỡ **36 × 5 giây**, còn thời gian thực phụ thuộc scheduling và timeout; không chép giá trị cho hệ thống khác. **successThreshold** của readiness có thể giảm flapping nhưng cũng kéo dài thời gian phục hồi Ready. Trong triển khai thật, cần cân đối:
- phân phối cold-start p50/p95/p99 và warmup theo loại node;
- dependency startup bình thường mất bao lâu;
- lưu lượng và giới hạn CPU/memory;
- số replica và mức dư địa capacity;
- thời gian phát hiện process thực sự bị treo;
- semantics của từng endpoint (HTTP/TCP/exec/gRPC theo ứng dụng);
- mục tiêu SLO và alert về startup vượt ngưỡng.

### Các hình thức kiểm tra

- **HTTP GET:** có thể xác minh ứng dụng trả status phù hợp trên path/port được cấu hình.
- **TCP socket:** biết port chấp nhận kết nối TCP, **chưa chứng minh application-level readiness**.
- **exec:** chạy lệnh trong container; cần chú ý chi phí và quyền, tránh lệnh gây tác dụng phụ hoặc in secrets.
- **gRPC health:** dùng giao thức/health service phù hợp khi nền tảng/runtime hỗ trợ, xác minh service name và cổng.

Một TCP probe thành công vì cổng mở trong khi DB chưa kết nối **không có nghĩa API đã sẵn sàng thực hiện checkout**. Một HTTP readiness endpoint 200 nhưng luôn trả OK cũng không bảo vệ người dùng.

## 15. Readiness flapping: tại sao Ready thay đổi liên tục?

**Flapping** là trạng thái liên tục chuyển Ready↔Not Ready. Hệ quả có thể là endpoints churn, giảm capacity tạm thời, traffic dồn vào số replica còn lại và bất ổn load balancing.

### Nguyên nhân phổ biến

- Probe quá nhạy so với GC pause, CPU throttling hoặc thread pool busy.
- Health endpoint đang chờ dependency chậm với timeout bằng hoặc cao hơn probe timeout.
- Dependency có lỗi ngắn hạn/flaky, readiness trực tiếp phản ánh từng lần lỗi.
- Cache/connection pool warmup theo chu kỳ.
- App readiness state chưa được đồng bộ đúng giữa các worker.
- Node network jitter, TLS handshake hoặc DNS intermittent.
- Sidecar/proxy hoặc readiness gate chưa đạt ổn định.

### Chẩn đoán

1. Vẽ thời gian Ready/Not Ready cùng error rate, CPU, GC, probe failures và dependency latency.
2. Xem **events thật** thay vì chỉ snapshot pod ở một thời điểm.
3. Phân biệt Not Ready do probe với do custom gate/sidecar.
4. So sánh endpoints và traffic theo thời gian, không coi mọi request đều ngừng tức thì.
5. Xem thời gian probe, success/failure thresholds, initialDelay và startup probe nếu liên quan.
6. Đánh giá thay đổi contract/threshold **bằng số liệu đo**, có approver/guardrail; không chỉnh tất cả probes để “hết đỏ”.

### Khi nên giữ Not Ready?

Nếu pod có thể ghi dữ liệu sai hoặc trả kết quả giả vì dependency cốt lõi chưa an toàn, giữ Not Ready là **biện pháp bảo vệ đúng**, dù tạm giảm capacity. IC cần dùng biện pháp khác để giảm tác động người dùng, không phá điều kiện an toàn.

## 16. Rollout không tiến triển: phân biệt nguyên nhân với hậu quả

Một Deployment có thể bị kẹt vì pod mới chưa Ready, trong khi pod cũ còn đang phục vụ. **ProgressDeadlineExceeded** là dấu hiệu rollout chưa tiến theo deadline, không chỉ ra gốc là code, probe, image, IAM hay dependency.

### Những dữ kiện cần lấy

- Desired/current/updated/ready/available replicas theo revision.
- Lịch rollout, image/config revision và Pod start times.
- Trạng thái readiness theo version, node/zone và container.
- Progressing/Available conditions và events.
- Cấu hình chiến lược rollout như **maxSurge, maxUnavailable, minReadySeconds** và pod disruption constraints theo workload.
- Số replica cũ còn đủ phục vụ traffic và nguy cơ khi tiếp tục thay.
- Cơ sở dữ liệu hoặc event schema có tương thích với bản cũ khi pause/rollback hay không?

### Rủi ro hành động sai

- **Pause rollout** có thể giữ nguyên tỷ lệ bản đang chạy nhưng không làm pod lỗi tự trở nên Ready.
- **Rollback** có thể quay lại version không còn tương thích với schema hoặc credential đã rotate.
- **Scale lên nhiều pod** có thể tăng startup storm hoặc tăng áp lực DB.
- **Xóa tất cả pod cũ** khi bản mới chưa Ready có thể đưa Service về 0 endpoint.
- **Hạ ngưỡng readiness tùy tiện** có thể gửi traffic vào bản mới chưa bảo đảm tính đúng đắn.

Đối với SEV cao, IC cần chủ động giữ capacity khỏe và làm rõ **điều kiện an toàn cho từng phương án** trước khi Operator thực thi.

## 17. Tổ chức Incident Command cho sự cố startup/readiness

Trong incident, nhiều người có thể cùng kiểm tra pod. Nếu không phân vai, cả nhóm dễ nhìn cùng một log, trong khi chưa ai kiểm tra **Service có endpoint hay không** hoặc **giao dịch người dùng có thành công không**.

| Vai trò | Trách nhiệm trọng tâm |
| --- | --- |
| **Incident Commander (IC)** | Xác nhận tác động/SEV, mục tiêu, ưu tiên, giao owner, escalation, checkpoint và lịch truyền thông. |
| **Technical Lead (TL)** | Tích hợp bằng chứng từ app/platform/dependency, đặt giả thuyết, so sánh mitigation và đề xuất guardrails. |
| **Application Lead** | Startup milestones, config validation, readiness contract, startup logs, feature/version và code path. |
| **Platform/SRE Lead** | Pod/container conditions, events, probes, init, scheduling, resources, Deployment/EndpointSlice/Service. |
| **DB/Dependency Owner** | DB auth/schema, migration, connection pool, service discovery, dependency availability và quota. |
| **IAM/Security Owner** | Secret, identity, TLS, permission, nguy cơ credential bị lộ hoặc sai trust. |
| **Operator** | Preflight target/approval, thực thi change có audit, quan sát kết quả và báo dừng. |
| **Service Owner/Business Verifier** | Luồng người dùng, queue, transaction correctness, backlog và tiêu chí xác nhận recovered. |
| **Communications Lead** | Nội dung đã xác minh, tình trạng người dùng, kỳ cập nhật theo kênh được duyệt. |
| **Scribe/Timekeeper** | Timeline, nguồn chứng cứ, quyết định, giả thuyết, blocker, task owner và checkpoint. |

**Điều phối khác quyền phê duyệt.** IC có thể quyết định cần tìm phương án khác nhưng không tự tạo quyền để rollback database, bỏ TLS verification hoặc áp dụng Secret mà không có approval. Người có chuyên môn đánh giá điều kiện; Operator chỉ thực hiện trong phạm vi đã được phép.

### Mẫu giao việc 5 phút đầu

~~~text
INC-105 | 10:08 ICT
Tác động: checkout 5xx tăng, Deployment mới 0/3 Ready tại region-a.
IC: A, SEV-2 tạm thời theo policy, mục tiêu bảo toàn checkout + dữ liệu.
App Lead B: xác định startup milestone cuối và schema compatibility.
Platform C: Pod conditions, events, init status, EndpointSlice, rollout.
DBA D: DB/connectivity, migration lock và schema version.
Operator E: không change trước khi có decision/approval.
Business F: synthetic checkout, payment pending và queue backlog.
Comms G: cập nhật đầu tiên 10:15 ICT, chỉ dùng thông tin đã xác minh.
Scribe H: timeline/owners; checkpoint kỹ thuật 10:12 ICT.
~~~

Câu “đang làm gì” phải luôn đi kèm “**ai làm, khi nào trả lời, nguồn bằng chứng là gì**”. Không để task “kiểm tra readiness” tồn tại mà thiếu owner hoặc mốc kết thúc.

## 18. Runbook triage 12 bước có điểm ra quyết định

Đây là khung tư duy, không phải hạn định xử lý cho mọi cấp SEV.

1. **Xác minh ảnh hưởng:** SLO, luồng khách hàng, Ready/desired, vùng, phiên bản, backlog và tác động dữ liệu.
2. **Phân loại tầng lỗi:** Pending/image/mount/init/process exit/startup probe/readiness/Service routing/business.
3. **Chốt owner và snapshot:** không chạy rollout/restart/xóa pod trước khi thu status/events/log cần thiết.
4. **Kiểm tra Pod conditions:** PodScheduled, Initialized, ContainersReady, Ready; xem từng container/sidecar và readiness gates.
5. **Đọc container State/Last State:** exit reason, restartCount, timestamps; không nhầm readiness với crash.
6. **Đọc đúng log:** current logs, previous logs, init logs, startup milestone/trace.
7. **Đối chiếu probes:** cái nào fail, events, path, port, timeout, threshold, startup time thực.
8. **Kiểm tra source/config/secret:** tên khóa, tham chiếu, schema, scope, quyền, version, không đọc bí mật.
9. **Kiểm tra dependency:** DNS, network, TLS, auth, connection pool, DB/schema, provider health, rate limits.
10. **Kiểm tra routing:** Service selector, EndpointSlice, mesh/gateway và đường client thật.
11. **Đề xuất mitigation:** rủi ro, blast radius, quyền, rollback/fallback, guardrail và checkpoint.
12. **Xác minh recovery:** đủ capacity, startup/reload ổn, endpoint đúng, SLO/nghiệp vụ đạt và tồn đọng có owner.

### Cách ghi giả thuyết để tránh bám một kết luận sai

~~~text
Giả thuyết H1: startup probe ngắn hơn cold start thực.
Ủng hộ: logs cho thấy warmup mất ~150 s; kubelet giết gần mốc 120 s.
Phản chứng cần xem: pod có crash exception trước mốc probe không?
Phép kiểm tra: so events, startup duration histograms và CPU quota.
Owner: Platform + App Lead. Checkpoint 10:20.
Rủi ro nếu sai: nới startup có thể che deadlock, rollout chờ lâu hơn.

Giả thuyết H2: DB migration lock bị giữ trên r42.
Ủng hộ: init logs đứng ở "waiting migration lock".
Phản chứng: DBA cho biết migration đã hoàn tất và lock đã nhả.
Phép kiểm tra: trạng thái migration table/lock theo quyền DBA.
Owner: DBA. Checkpoint 10:20.
~~~

Một incident có thể gồm **nhiều failure modes đồng thời**. Chẳng hạn init chờ DB nhưng startup probe của app cũng quá ngắn sau khi DB trở lại; sửa đúng một tầng chưa chắc đã khôi phục.

## 19. Ma trận mitigation theo điểm lỗi

| Tầng lỗi | Biện pháp cần đánh giá | Rủi ro và điều kiện |
| --- | --- | --- |
| Scheduling thiếu capacity. | Platform điều phối capacity, quota hoặc placement hợp lệ. | Không đẩy workload sang node/zone đã quá tải, cần approval. |
| Image/config không tạo được container. | Sửa image ref, registry permission, resource/key reference có kiểm soát. | Tránh thay env secret bằng plaintext và bỏ qua pipeline. |
| Init thất bại do migration. | DBA xác định trạng thái/mốc, giải pháp compatibility, single migration owner. | Không kill lock/replay migration gây sai dữ liệu. |
| Startup cold/warmup dài nhưng hợp lệ. | Đánh giá startupProbe đủ cửa sổ và resource headroom. | Đừng che deadlock; canary và cảnh báo quá thời gian. |
| Liveness đánh nhầm dependency tạm down. | Sửa liveness contract, dùng readiness/degrade hợp lý. | Không vô hiệu hóa phát hiện process treo. |
| Readiness luôn false vì optional dependency. | Phân loại lại dependency; triển khai degraded mode đã được thiết kế. | Không trả 200 nếu nhận traffic làm sai dữ liệu. |
| DB/auth/TLS chưa sẵn sàng. | Phối hợp owner sửa nguồn lỗi, giới hạn retry và khôi phục kết nối. | Không bỏ TLS/authorization; credential rotation cần phê duyệt. |
| Service selector/targetPort sai. | Sửa routing metadata theo change plan. | Nhắm sai deployment hoặc đưa traffic tới pod khác. |
| Mesh/ingress chưa route dù pod Ready. | Kiểm tra proxy/gateway state và config propagation. | Existing sessions, new connections, service-wide blast radius. |
| Rollout mới bị kẹt, bản cũ khỏe. | Giữ phiên bản khỏe, tạm dừng tiến trình thay hoặc rollback nếu an toàn. | Image rollback không khôi phục Secret đã revoke/schema mới. |
| Restart storm gây dependency overload. | Giảm tốc startup, giới hạn concurrency/backoff/jitter, giữ healthy capacity. | Tránh autoscale hoặc restart đồng loạt tạo thundering herd. |
| Chưa rõ nguyên nhân. | Thu chứng cứ, hạn chế blast radius, chuyển cấp chuyên môn. | Không xóa pod và sửa nhiều thứ cùng lúc để “thử”. |

### Một số biện pháp chỉ mang tính tạm thời

Khởi động lại có thể loại bỏ trạng thái process bị treo, nhưng nếu dependency vẫn down, app có thể quay lại vòng chờ hoặc crash. Pause rollout có thể giữ thêm replica khỏe, nhưng không sửa Secret thiếu. Tăng timeout có thể tránh probe failure giả nhưng cũng kéo dài phát hiện lỗi thật. **Mọi mitigation tạm cần có điều kiện đánh giá lại và owner sửa nguyên nhân gốc**.

## 20. Emergency change: approval, scope và Operator readback

Những thao tác **đổi probe, sửa env/Secret reference, cập nhật Service selector, pause/rollback rollout, scale, đổi kết nối, migration hoặc restart hàng loạt** có thể tác động production. Chỉ thực hiện qua pre-approved runbook phù hợp hoặc emergency change được duyệt.

### Trước khi thay đổi

- **Mục tiêu người dùng:** giảm timeout, duy trì tính đúng đắn giao dịch hay khôi phục capacity?
- **Bằng chứng:** Pod conditions, events, startup logs, dependency metrics, error rate/queue lag.
- **Điều chưa biết:** root cause, trạng thái migration, credential/version, session đang mở.
- **Target:** cluster, namespace, Deployment, container, port/path, version, region/zone.
- **Blast radius:** số pod/cohort, traffic, dữ liệu và dependency chịu ảnh hưởng.
- **Rủi ro dữ liệu:** schema, idempotency, task đang chạy, transactions pending.
- **Thẩm quyền:** TL đề xuất, approver quyết định đúng loại rủi ro, Operator thực thi trong quyền.
- **Rollback/fallback:** có thật sự đảo ngược được không? DB migration/secret revoke có thể không.
- **Guardrail:** error/p99, Ready capacity, endpoint/routing, auth/DB, business success.
- **Checkpoint:** khi nào dừng và đo, ai cập nhật IC/Comms.

### Mẫu readback có vòng xác nhận

~~~text
IC: Mục tiêu giữ checkout hoạt động nhưng không ghi sai đơn hàng.
TL: Tôi đề xuất chỉnh startup probe cho r42 trong 1 canary vì
    cold start được đo lâu hơn cửa sổ đang cấu hình.
DBA: Migration đã hoàn tất; chưa có dấu hiệu lock đang giữ.
Change Approver: CH-105 được duyệt đúng 1 canary vùng A, không vùng B.
Operator: Tôi xác nhận prod-a / payments / checkout-api / r42,
          chỉ thay startup probe theo CH-105; không đổi liveness/readiness.
          Tôi kiểm tra Ready, SLO, dependency load và transaction success;
          nếu startup vẫn treo, dừng mở rộng và báo IC.
Scribe: Decision, scope, người duyệt, mốc bắt đầu và checkpoint đã ghi.
~~~

### Ví dụ thao tác làm thay đổi trạng thái — không thực thi theo bài

~~~bash
# Các lệnh sau là ví dụ về CHANGE production, không phải bước read-only.
kubectl rollout pause deployment/<deployment-name> -n <namespace>
kubectl rollout undo deployment/<deployment-name> -n <namespace>
kubectl scale deployment/<deployment-name> --replicas=<count> -n <namespace>
~~~

Lưu ý: pause không sửa pod lỗi; undo có thể không an toàn sau schema/Secret rotation; scale có thể tạo connection storm. Cần xác minh context và phê duyệt trước khi dùng.

## 21. Ứng cứu ngoài Kubernetes: systemd, VM và load balancer

Trên VM/bare metal, **process đã active** vẫn không tự có nghĩa app đã sẵn sàng nhận traffic. Process supervisor, init script, deployment agent và external LB health checks là các tầng khác nhau.

### Ví dụ quan sát host Linux/systemd

~~~bash
# Chỉ xem trên host và service được phép.
systemctl status <service-name> --no-pager
systemctl show <service-name> -p ActiveState -p SubState \
  -p ExecMainStatus -p Restart -p NRestarts
systemctl list-dependencies <service-name> --no-pager
journalctl -u <service-name> --since "2026-12-01 10:00:00" \
  --until "2026-12-01 11:00:00" --no-pager
~~~

Tùy loại service, trạng thái **active** của systemd có thể phản ánh đã khởi chạy process hoặc cơ chế thông báo readiness riêng (ví dụ kiểu notify); không dùng active như bằng chứng SLO. Tiếp tục kiểm tra:
- application startup milestones và port listener;
- cấu hình môi trường/credential references theo quyền;
- dependency services/network mounts và DNS/TLS;
- local/remote health, LB target health và việc traffic được route;
- latency, error và synthetic transaction thực;
- coredump/log có rủi ro dữ liệu, không đẩy lên kênh rộng.

### VM restart cũng có nguy cơ dependency storm

Khi nhiều process services tự restart sau DB outage, tất cả cùng tạo pool kết nối. Kiểm soát retry/backoff, startup rate và capacity như với container; không coi VM khác về bản chất của rủi ro **đồng bộ khởi động**.

## 22. Đo startup và readiness bằng những chỉ số thích hợp

Một dashboard tốt phải phân biệt **“không thể start”** với **“đã start nhưng chưa đủ điều kiện”**, và cho thấy tác động người dùng.

| Metric/quan sát | Tác dụng | Cạm bẫy |
| --- | --- | --- |
| **Startup duration** theo version/region | Nhận diện cold start và warmup kéo dài. | Average che p99; một số process chết trước khi xuất metric. |
| **Time from container start to Ready** | Đo khung khởi động thực theo pod. | Có thể bị ảnh hưởng readiness gates/controller timing. |
| **Ready / desired / available replicas** | Capacity còn phục vụ được. | Desired không bằng Available, Ready không bằng business success. |
| **Probe failures by type/reason** | Phân biệt startup/liveness/readiness. | Nhãn Unhealthy không tự nói nguyên nhân bên trong. |
| **Restart count/Last State reason** | Nhận diện process termination và restart loop. | Readiness failure không nhất thiết tăng restart count. |
| **Dependency connection/auth/latency** | Xác định DB/API/TLS/IAM blocking. | Dashboard tổng thể có thể che theo cohort/vùng. |
| **Migration status/lock age** | Startup chờ schema hoặc migration. | Không tự kết luận migration treo khi chưa xem tiến triển. |
| **EndpointSlice backend count** | Service có tập endpoints phù hợp không? | Ingress/mesh có lớp routing riêng. |
| **External LB/mesh health** | Gateway đã thấy backend khỏe chưa? | Existing sessions và đồng bộ config có trễ. |
| **HTTP/gRPC errors, p95/p99, RPS** | Tác động người dùng. | Mức traffic thấp có thể làm error rate trông đẹp. |
| **Queue lag/job completion** | Tác động tác vụ nền và backlog. | API Ready không bảo đảm worker hoàn thành. |
| **Synthetic/business success** | Luồng cốt lõi chạy được và dữ liệu đúng. | Một luồng thử không đại diện mọi tenant/cohort. |

### Hai định nghĩa về thời gian không nên trộn

- **Startup latency:** từ mốc process/container start đến app sẵn sàng theo contract.
- **Recovery time:** từ lúc incident bắt đầu ảnh hưởng đến khi người dùng và nghiệp vụ đạt điều kiện phục hồi.

Startup ngắn không bảo đảm MTTR thấp nếu routing/DB sai; startup dài có thể được chấp nhận nếu đã có capacity dự phòng không làm người dùng chịu lỗi.

## 23. Tiêu chí xác nhận phục hồi qua năm lớp

Recovery cần dựa trên **bằng chứng có thời gian và nguồn**, không phải người trực thấy biểu đồ xanh nhất thời.

1. **Container/process:** init thành công, không có exit loop bất thường, startup milestones hợp lệ.
2. **Pod/Deployment:** Ready/Available đủ, rollout đạt trạng thái dự định, không có probe failure lặp hoặc readiness flapping đáng kể.
3. **Service/routing:** Service chọn đúng backend, EndpointSlice/mesh/ingress/LB nhìn thấy và route new traffic đúng, kết nối cũ được xử lý phù hợp.
4. **Dependency và SLO:** DB/auth/TLS/queue healthy, latency/errors/throughput và resource headroom đạt chuẩn ở tải đại diện.
5. **Business correctness:** synthetic/real user journeys thành công, giao dịch/queue/batch nhất quán, phần pending có owner.

### Bảng chống kết luận sớm

| Quan sát | Có thể khẳng định | Chưa thể khẳng định |
| --- | --- | --- |
| Image pull thành công. | Container image có thể lấy được. | Process đã start hoặc app Ready. |
| Log “server listening”. | Listener đã mở. | DB/schema/auth và business request đã chạy được. |
| Pod Running. | Container/process đã được chạy. | Pod Ready và traffic được route. |
| Pod Ready. | Các điều kiện readiness đang đạt. | Service selector/mesh route đúng hoặc giao dịch hoàn tất. |
| EndpointSlice có backend Ready. | Controller nhìn thấy backend có thể phục vụ. | Client đang đi qua đúng gateway và SLO đạt. |
| HTTP /health 200. | Health endpoint trả thành công. | Checkout/payment/data path không lỗi. |
| Request success tăng sau change. | Tác động có dấu hiệu cải thiện. | Không còn backlog và không tái phát ở traffic peak. |
| Rollout tool báo complete. | Công cụ hoàn tất theo điều kiện của nó. | Root cause đã sửa và nghiệp vụ đã recovered. |

### Cửa sổ quan sát phải theo điểm từng gây lỗi

- Cold start chỉ lỗi khi cache trắng: cần quan sát **một cold start đại diện**, không chỉ pod lâu năm.
- Dependency lỗi ở token refresh: cần owner thử refresh khi điều kiện xảy ra.
- Migration startup bị race: cần kiểm tra concurrency và lần deployment tiếp theo an toàn.
- Readiness flapping khi traffic peak: phải đo qua tải đại diện, không chỉ giờ ít request.
- Scheduled worker dùng credential theo giờ: không kết luận toàn hệ thống recovered khi job chưa chạy; ghi owner/hẹn kiểm thử.
- Stateful message consumer: kiểm tra ack/replay/idempotency trước khi tuyên bố xử lý xong.

## 24. Tình huống 1: startup probe giết ứng dụng khởi động chậm

*Tất cả tình huống bên dưới là giả định để học, không phải runbook production hoặc ngưỡng áp dụng chung.*

### Bối cảnh

Một Java API nạp mô hình phân loại và cache trước khi nhận request. Sau release r42, cold start tăng từ khoảng 50 giây lên **140–170 giây**. Startup probe chỉ cho cửa sổ khoảng 90 giây. Pod liên tục bị restart trước khi warmup hoàn thành; Deployment không có replica r42 Ready, còn r41 vẫn phục vụ một phần traffic.

### Bằng chứng cần thu

- Pod Last State, exit reason, events **Startup probe failed / Killing**.
- Startup milestones cho thấy warmup đã tiến bộ nhưng bị kết thúc sớm.
- Phân phối cold start của r41/r42 theo node, cache và CPU throttling.
- Readiness/liveness chưa được kiểm tra do startup chưa pass.
- Số replica r41 còn khỏe, SLO và capacity khi rollout dừng.

### Timeline điều phối

| Giờ ICT | Sự kiện | Hành động hợp lý |
| --- | --- | --- |
| **10:02** | Rollout r42 bắt đầu, pod mới không Ready. | Ghi mốc deploy, owner và available capacity. |
| **10:06** | Startup failure events, process bị kill trước khi warmup xong. | Thu logs, phân biệt exception và probe kill. |
| **10:10** | Cold start p99 đo dài hơn cửa sổ probe. | TL đặt giả thuyết probe quá ngắn; kiểm tra CPU/memory trước. |
| **10:13** | App Lead xác nhận không có dữ liệu migration nguy hiểm. | Đánh giá điều chỉnh startup budget có guardrail. |
| **10:16** | Approver duyệt canary chỉnh startupProbe trong scope. | Operator readback đúng một replica vùng A. |
| **10:20** | Canary hoàn tất warmup và Ready; synthetic API pass. | Kiểm tra capacity, latency và workload thật trước mở rộng. |
| **10:28** | Các replica mới ổn định, SLO đạt; không còn restart bất thường. | Monitoring theo policy, action tối ưu cold start. |

**Không phải** cứ nới startupProbe là đúng: nếu startup thật sự deadlock, nới deadline chỉ làm incident kéo dài hơn. Cần có progress markers, hard timeout hợp lý và alert khi warmup vượt budget.

## 25. Tình huống 2: readiness phụ thuộc database tạm chậm

### Bối cảnh

Một checkout API sử dụng database cho đơn hàng. Khi DB gặp gián đoạn ngắn, readiness endpoint của toàn bộ app truy vấn DB đồng bộ. Mọi pod đổi Not Ready, Service không còn endpoint sẵn sàng dù process vẫn Running. Các pod cũ liên tục gọi health check vào DB đang quá tải.

### Câu hỏi cần trả lời

1. DB đang down hoàn toàn hay chỉ chậm/connection pool cạn?
2. Nếu nhận traffic, app có thể **đọc một phần** hay mọi checkout đều thất bại?
3. Readiness kiểm tra DB bao lâu một lần, có timeouts và cache kết quả không?
4. Probe có tự tạo query/tác vụ nặng làm DB quá tải thêm không?
5. Liveness có phụ thuộc DB và đang restart toàn fleet không?
6. Có canary/region khác chứa healthy capacity hoặc degraded mode hợp lệ không?

### Phương án cần đánh giá

- Điều phối DBA khôi phục kết nối/sức chứa; không chỉ restart app.
- Giảm áp lực query/probe, retry có backoff/jitter, giữ pod process sống khi còn khả năng tự phục hồi.
- Nếu contract cho phép, chuyển sang degraded mode và readiness chỉ đánh giá các chức năng còn an toàn.
- Nếu nhận traffic sẽ làm sai dữ liệu hoặc chắc chắn thất bại, **giữ Not Ready** có thể đúng; IC cần thông báo outage và ưu tiên dependency.
- Khi DB hồi, kiểm tra không xảy ra connection storm, pool warmup và luồng thanh toán thật.

**Không ép readiness trả 200 chỉ để có endpoint**, đặc biệt khi DB không bảo đảm transaction đúng. Cũng không gán DB ngắn hạn vào liveness rồi gây restart cascade.

## 26. Tình huống 3: init container đợi migration lock

### Bối cảnh

Một service r42 yêu cầu migration schema. Mỗi pod có init container đợi bảng migration hoàn tất. Một migration chạy chậm, một nhóm pods bị kẹt ở Init state, main container chưa khởi chạy. Một kỹ sư đề nghị xóa lock table để “mở khóa rollout”.

### Cách xử lý đúng

1. **App/Platform:** xác minh init status/logs; không tìm lỗi ở readiness của container chính chưa chạy.
2. **DBA/Migration Owner:** kiểm tra migration đang tiến, lock holder, transaction status, dữ liệu đã thay và rollback semantics.
3. **TL:** xác định phiên bản r41/r42 có tương thích schema đang chuyển tiếp; đánh giá giữ replica cũ.
4. **IC:** điều phối tác động, checkpoint, approval và các tuyến chuyên gia.
5. **Operator:** không xóa lock/drop column/chạy lại migration khi chưa có lệnh hợp lệ và kế hoạch dữ liệu.
6. **Business Owner:** kiểm tra các giao dịch đã xử lý trong giai đoạn mixed versions.

Nếu migration chưa thể hoàn tất, pause rollout có thể giữ capacity cũ nhưng phải đánh giá backward compatibility. **Migration lock là cơ chế bảo vệ**; bỏ nó có thể tạo hai tiến trình migration đồng thời và làm hỏng dữ liệu.

## 27. Tình huống 4: pod Ready nhưng không có endpoint trong Service

### Bối cảnh

Deployment r42 tạo pod labels **app=checkout-v2**, nhưng Kubernetes Service vẫn chọn **app=checkout**. Các pod r42 đều Running/Ready, Deployment báo đủ replicas; khách hàng vẫn nhận lỗi vì Service không chọn bất kỳ pod phù hợp nào sau khi các pod r41 bị loại.

### Dữ kiện

- Pod conditions xác nhận r42 Ready.
- Service selector và pod labels khác nhau.
- EndpointSlice của Service không chứa backend phù hợp.
- Synthetic request qua Service thất bại dù thử trực tiếp pod ở môi trường an toàn có thể thành công.
- Error rate tăng sau khi r41 bị thay.

### Quy trình điều phối

1. App TL phân biệt app startup khỏi routing.
2. Platform kiểm tra labels/selectors, target port, revision và mesh/ingress.
3. IC đánh giá có thể giữ r41 hoặc sửa selector trong phạm vi có approval.
4. Operator readback **Service name, namespace, selector và expected backends**, không đổi nhầm Service của vùng khác.
5. Kiểm chứng new requests qua đường client thật, Ready capacity và business success.

**Pod Ready là điều kiện cần trong nhiều kiến trúc, không đủ cho routing thành công.**

## 28. Tình huống 5: secret rotation, app cũ còn session hoạt động

### Bối cảnh

Identity provider đã kích hoạt token signing key hoặc database credential mới. Một nhóm pod có env được inject từ trước vẫn giữ credential cũ; các session/connection đã mở còn hoạt động, nhưng **new connections và token refresh** bắt đầu báo 401/403. Pod Ready do health endpoint chỉ kiểm tra HTTP listener.

### Phân biệt giai đoạn lỗi

| Tầng | Bằng chứng cần xem | Điều chưa chứng minh |
| --- | --- | --- |
| Secret source | Version mới active, audit metadata. | Pod đã nạp version đó. |
| Sync/materialization | Controller healthy, resource reference hợp lệ. | Process đã reload env/credential. |
| App startup | Pod mới start và config validation pass. | Provider chấp nhận credential. |
| New connection | Auth attempt và TLS outcomes theo pod/version. | Session cũ/cron worker đã chuyển. |
| Business request | Login/checkout synthetic và SLO. | Mọi giao dịch tồn đã hoàn tất. |

### Mitigation

- Gọi IAM/Secret Owner và provider để xác minh overlap/revoke và quyền.
- Tránh in Secret value, base64 data hoặc kết quả printenv.
- Nếu cần restart/rollout để process nhận biến môi trường mới, thực hiện **canary có approval và đủ capacity**.
- Không rollback image về credential cũ đã revoke một cách vô thức.
- Kiểm tra new sessions, token refresh, batch workers và idempotency nếu có transaction retries.

**Một pod Ready dùng session cũ không có nghĩa ngày mai token refresh sẽ hoạt động.** Cửa sổ quan sát phải khớp vòng đời credential hoặc có test đủ quyền.

## 29. Tình huống 6: service mesh sidecar chưa sẵn sàng

Một ứng dụng trả health 200 trên port nội bộ nhưng sidecar proxy vẫn đang nhận cấu hình/trust từ control plane. Pod có thể bị ảnh hưởng bởi sidecar readiness hoặc traffic qua mesh thất bại. Lệnh curl trực tiếp từ trong app container cho kết quả khác so với đường client qua Service/ingress.

### Cần tách ba nguồn

- **App:** port, startup milestones, readiness chính.
- **Sidecar/proxy:** state, cert/trust, config distribution, proxy listener/endpoints và readiness.
- **Traffic path:** Service, EndpointSlice, ingress/gateway, network policy và existing sessions.

### Hành động

1. Thu metadata từ pod/container conditions, events, mesh status trong quyền.
2. Đối chiếu pod Ready, proxy Ready, EndpointSlice và kết quả request qua đường client.
3. Gọi mesh/platform owner nếu control plane hoặc mTLS lỗi.
4. Không bypass TLS/mTLS hoặc tháo sidecar chỉ để test production nhanh.
5. Can thiệp theo change scope, sau đó kiểm tra new connections và traffic thực.

**Đừng sửa app readiness** nếu app đã sẵn sàng nhưng đường proxy/mesh chưa phục vụ; đây là lỗi ở tầng routing/identity riêng.

## 30. Tình huống 7: readiness flapping khi CPU bị throttle

Sau khi giảm CPU limit, một Java API có warmup và GC pause dài hơn. Readiness endpoint cùng thread pool với request nên có những đợt timeout, Pod Ready chuyển liên tục; liveness đôi lúc cũng fail và restart.

### Triệu chứng

- CPU throttling tăng sau resource change.
- Readiness failures và p99 latency có cùng cửa sổ.
- Log không có exception startup fatal rõ ràng.
- Một số pod Ready khi traffic thấp rồi Not Ready khi tải tăng.
- Liveness failure có thể làm restart dù ứng dụng vẫn có khả năng hồi phục.

### Nhánh điều tra

1. Platform so CPU requests/limits, throttling, node load và revision.
2. App TL xem GC, thread pool, health endpoint và deadlock/blocked work.
3. IC đánh giá tác động người dùng, capacity và khả năng giữ traffic trên nhóm khỏe.
4. Change Owner đánh giá phục hồi resource limit hoặc thiết kế probe tách biệt, có approval/guardrail.
5. Kiểm chứng qua **traffic peak đại diện**, không chỉ một lần probe OK.

Không gọi đây là “readiness bug” chỉ từ HTTP probe timeout; có thể do thiếu tài nguyên. Đồng thời không bỏ liveness để che deadlock thực.

## 31. Mẫu incident record và decision log

~~~yaml
# Ví dụ giả định; không lưu Secret value hay thông tin khách hàng.
incident_id: "INC-2026-105"
chapter: "Sự cố ứng dụng"
lesson: "Kiểm tra lỗi khởi động, readiness và phụ thuộc chưa sẵn sàng"
service: "checkout-api"
severity: "SEV-2 tạm thời theo policy"
state: "investigating"
timezone: "Asia/Ho_Chi_Minh"
declared_at: "2026-12-01T10:08:00+07:00"
incident_commander: "A"
technical_lead: "B"
platform_lead: "C"
database_owner: "D"
operator: "E"
communications_lead: "G"
business_verifier: "F"
impact:
  - "Checkout 5xx tăng vùng A sau rollout r42"
  - "Deployment mới 0/3 Ready, r41 còn capacity hạn chế"
observations:
  - "Pod r42 Running; readiness false, restartCount=0"
  - "Startup milestone cuối: waiting_for_database"
  - "DB connection checkout p99 tăng từ thời điểm 10:04 ICT"
  - "EndpointSlice đang có 1 backend Ready của r41"
hypotheses:
  - "DB pool saturation khiến r42 không qua readiness; đang kiểm chứng"
  - "Startup configuration r42 thay timeout; chưa loại trừ"
unknowns:
  - "Trạng thái cuối các checkout đã timeout"
  - "Có migration incompatibility hay không"
actions:
  - "B: so startup milestones và config revision; checkpoint 10:12"
  - "C: Pod events/probes/endpoints; checkpoint 10:12"
  - "D: DB pool/lock/schema; checkpoint 10:15"
  - "F: synthetic checkout và pending transactions; checkpoint 10:20"
decision:
  id: "DEC-105"
  proposal: "Giữ rollout và đánh giá mitigation DB pressure trong scope"
  approval_state: "PENDING theo emergency change policy"
  guardrails:
    - "Không tự xóa migration lock hoặc đổi database"
    - "Không giảm readiness nếu ghi giao dịch có thể sai"
    - "Theo dõi Ready capacity, DB latency và transaction success"
next_technical_checkpoint: "2026-12-01T10:12:00+07:00"
next_stakeholder_update: "2026-12-01T10:15:00+07:00"
evidence:
  - "pod/events [restricted link]"
  - "startup traces [restricted link]"
  - "DB metrics [restricted link]"
  - "change record [restricted link]"
~~~

**approval_state=PENDING** nghĩa hành động cần duyệt vẫn chưa được phép thực thi. Khi có approval và Operator bắt đầu change, ghi sự kiện bổ sung với thời gian/scope/kết quả, không sửa lịch sử để tạo cảm giác đã có quyền từ trước.

### Timeline phân loại nguồn thông tin

| Giờ ICT | Loại | Nội dung | Nguồn/owner |
| --- | --- | --- | --- |
| **10:03** | Change | r42 bắt đầu rollout ở vùng A. | Deployment history. |
| **10:05** | Quan sát | r42 Running nhưng Ready=False; r41 tiếp tục nhận traffic. | Pod conditions, Service endpoints. |
| **10:07** | Bằng chứng | Startup đang chờ DB pool, không thấy container restart. | App milestones/trace. |
| **10:09** | Giả thuyết | Connection pool wait cao làm readiness không đạt. | App TL + DB telemetry. |
| **10:12** | Phản chứng | DB Owner xác minh migration không bị khóa. | DBA. |
| **10:14** | Đề xuất | Giảm áp lực connection và giữ revision khỏe. | TL decision brief. |
| **10:17** | Approval | Approver duyệt giới hạn scope, guardrails. | Change ticket. |
| **10:20** | Hành động | Operator chạy change có readback. | Audit. |
| **10:27** | Kết quả | r42 Ready cải thiện, error rate giảm; queue còn tồn. | Platform/Service Owner. |
| **10:40** | Kiểm chứng | Luồng mới đạt DoD; backlog có owner. | Business/Support. |

## 32. Truyền thông trạng thái startup/readiness

Truyền thông nên mô tả **khả năng sử dụng dịch vụ**, không chỉ “pod chưa Ready” nếu đối tượng là khách hàng. Comms chỉ dùng dữ kiện đã được IC/TL/Service Owner xác minh.

### Bản ban đầu

~~~text
[INC-105] 10:10 ICT — Đang điều tra
Một phần yêu cầu checkout tại vùng A đang phản hồi chậm hoặc thất bại.
Đội ứng cứu đang xác minh tình trạng sẵn sàng của dịch vụ và kết nối
tới hệ thống phụ thuộc, đồng thời đánh giá phương án giảm tác động an toàn.
Chưa có ETA phục hồi đáng tin cậy.
Cập nhật tiếp theo: 10:25 ICT, hoặc sớm hơn khi có thay đổi lớn.
~~~

### Sau mitigation có tín hiệu cải thiện

~~~text
[INC-105] 10:30 ICT — Đang khôi phục
Một biện pháp giảm tác động đã được thực hiện có kiểm soát.
Khả năng phục vụ và tỷ lệ yêu cầu thành công đang cải thiện; chúng tôi
vẫn theo dõi tính ổn định và kiểm tra những giao dịch trước đó bị chậm.
Chưa xác nhận tất cả giao dịch tồn đọng đã hoàn tất.
Cập nhật tiếp theo: 10:45 ICT.
~~~

### Cập nhật kỹ thuật nội bộ

~~~text
10:32 ICT | checkout-api region-a: 3/3 r42 hiện Ready sau mitigation.
Đã xác minh: startup phase database_connection đã pass và Service
có endpoints phù hợp; new synthetic checkout requests thành công.
Chưa xác minh: job theo giờ và một số giao dịch pending.
Change: CH-105 đã thực hiện trong scope được duyệt, đang monitoring.
DB Owner D kiểm tra pool/locks; Business F đối soát phần tồn.
IC A | TL B | Comms G | technical checkpoint 10:40 ICT.
~~~

Không gán lỗi cho database chỉ vì app đang chờ connection; cần điều tra host, IAM, connection pool và schema. **Giờ cập nhật không phải ETA phục hồi**. Với rủi ro dữ liệu/bảo mật, phối hợp Data/Security/Privacy/Legal theo quyền.

## 33. Checklist ứng cứu tại hiện trường

### Tác động và phân loại

- [ ] Có IC, TL, App Lead, Platform, Dependency/DB, Operator, Comms và Business Owner phù hợp.
- [ ] Đã đo người dùng, 5xx/timeout, p95/p99, Ready/desired và queue.
- [ ] Xác định chính xác namespace, revision, pod/container, vùng và mốc thay đổi.
- [ ] Phân biệt Pending/image/mount/init/process crash/startup probe/readiness/routing.
- [ ] Không xem Running, Ready hoặc rollout complete là kết luận recovered.

### Thu bằng chứng

- [ ] Đã xem Pod conditions, container State/Last State, restartCount và init containers.
- [ ] Có logs hiện tại/lần trước, init logs, events và mốc startup.
- [ ] Đã xác định loại probe fail, thông số thời gian, path, port và nguyên nhân có nguồn.
- [ ] Đã kiểm tra Service selectors/EndpointSlice và đường mesh/ingress nếu liên quan.
- [ ] Đã phân biệt dependency DNS, TLS, auth, pool, migration, quota và provider health.
- [ ] Đã so sánh config/secret reference/version, không in giá trị nhạy cảm.
- [ ] Có giả thuyết, phản chứng, owner và checkpoint.

### Mitigation và quyền

- [ ] Có mục tiêu, scope, blast radius, rủi ro dữ liệu, fallback và guardrail.
- [ ] App/DB Owner đã xác nhận compatibility trước rollback/migration.
- [ ] Approver đúng quyền hoặc pre-approved runbook thực sự áp dụng.
- [ ] Operator readback context, workload, version, region và thay đổi cụ thể.
- [ ] Không xóa hàng loạt pod, migration lock hoặc tắt probes không được phép.
- [ ] Đã đánh giá retry/concurrency để tránh connection storm.
- [ ] Comms có giờ cập nhật và dữ liệu đã được xác minh.

### Recovery và hậu kiểm

- [ ] Init/startup thành công, không còn restart/probe fail bất thường.
- [ ] Ready/Available capacity đủ và EndpointSlice/routing đúng.
- [ ] Dependency, latency/error/throughput và node/resource headroom đạt.
- [ ] Synthetic/real requests, transaction, queue, cron và worker DoD được kiểm chứng.
- [ ] Tác vụ/giao dịch tồn có owner và kế hoạch không xử lý trùng.
- [ ] Timeline, decision log và communication phản ánh đúng trạng thái.
- [ ] Postmortem action có owner, hạn và cách thử lại.

## 34. Các sai lầm thường gặp

| Anti-pattern | Hậu quả | Cách thay thế |
| --- | --- | --- |
| Thấy Pod Running thì coi đã sẵn sàng. | Không thấy readiness/routing/business failure. | Kiểm tra conditions, EndpointSlice và SLO. |
| Thấy Not Ready thì khởi động lại ngay. | Tạo restart storm, mất log và capacity. | Xác định init/probe/dependency/config trước. |
| Chỉnh readiness luôn trả 200 để có traffic. | Gửi request tới app không an toàn. | Xác định readiness contract và degraded mode hợp lệ. |
| Cho liveness gọi tất cả dependency. | Dependency tạm lỗi gây restart toàn fleet. | Tách liveness khỏi readiness/degrade phù hợp. |
| Tăng startup timeout vô thời hạn. | Che deadlock và rollout kẹt lâu. | Dựa vào cold-start distribution, progress markers và alert. |
| Chỉ xem log app mà bỏ qua init container. | Không thấy migration/bootstrap blocker. | Đọc init status/logs và DB lock. |
| Gọi mọi Startup failure là CrashLoopBackOff. | Điều tra nhầm khi image/mount/scheduling lỗi. | Phân loại Pod/container stages. |
| Service selector sai nhưng sửa app probe. | Routing vẫn trống dù pod Ready. | So labels, selector, EndpointSlice và gateway. |
| Tăng replica khi DB đang nghẽn. | Connection storm làm dependency tệ hơn. | Backoff/jitter/concurrency và capacity toàn tuyến. |
| Xóa migration lock để pod start. | Có thể làm hỏng schema/dữ liệu. | DBA đánh giá transaction/migration và quyền. |
| Rollback image sau credential revoke. | App vẫn dùng credential không còn hợp lệ. | Đánh giá cả app/config/secret/dependency. |
| In Secret/env đầy đủ vào incident chat. | Lộ token, password, dữ liệu nội bộ. | Metadata, redacted logs, links phân quyền. |
| Tin một lần probe 200 là recovered. | Có thể chỉ một pod, một luồng, tải thấp. | Recovery năm lớp và cửa sổ theo failure mode. |
| Chỉ nhìn HTTP mà quên background jobs. | Queue/batch/giao dịch có thể còn sai. | Business/worker DoD và owner tồn đọng. |
| Postmortem quy trách nhiệm cho một lần timeout. | Không sửa được test, contract, rollout, observability. | Phân tích cơ chế và cải tiến kiểm chứng được. |

## 35. Bài tập tình huống và gợi ý

### Bài tập A — Running nhưng không Ready

Một pod Running, restartCount=0, readiness 503 và Service không đưa pod vào endpoints Ready. Có phải CrashLoopBackOff không? Ba phép kiểm tra tiếp theo?

*Gợi ý:* Không. Kiểm tra app readiness logs/contract, probe events/path/port và dependency, rồi đối chiếu Pod conditions/EndpointSlice. Không restart theo phản xạ.

### Bài tập B — Startup probe quá ngắn

Ứng dụng thường cold start 160 giây, startupProbe chỉ cho khoảng 90 giây. Pod có events Killing sau startup probe fail, không có exception. Nêu phương án và guardrail.

*Gợi ý:* So startup histogram/cpu/GC, xác minh có tiến triển, đề xuất cửa sổ startup hợp lý qua canary và approval; theo dõi stuck startup, Ready capacity, SLO và dependency load.

### Bài tập C — Init migration bị kẹt

Init logs ghi đang chờ migration lock, main container chưa start. Một người muốn chạy SQL xóa lock. Có nên làm ngay không?

*Gợi ý:* Không. DBA kiểm tra lock owner/transaction/progress/schema compatibility; IC giữ capacity và điều phối đúng quyền. Không thao tác dữ liệu thiếu approval.

### Bài tập D — Service selector sai

Pod r42 Ready nhưng Service không có endpoint. Label r42 là app=checkout-v2, Service chọn app=checkout. Đây là lỗi probe hay routing?

*Gợi ý:* Routing/selector. Kiểm tra EndpointSlice, selector, ports, ingress/mesh; sửa qua change đúng scope và verify traffic qua Service.

### Bài tập E — Dependency optional gây Not Ready toàn fleet

Checkout API không thể kết nối analytics service, nhưng checkout vẫn có thể ghi đơn an toàn. Readiness lại gọi analytics và toàn bộ pod Not Ready. Điều chỉnh theo nguyên tắc nào?

*Gợi ý:* Phân loại dependency theo chức năng, không buộc luồng cốt lõi phụ thuộc analytics tùy chọn; đánh giá degraded mode, contract và monitoring rồi thay đổi theo policy.

### Bài tập F — Liveness làm DB outage lan rộng

DB down hai phút. Tất cả pod có liveness gọi DB nên bị restart; khi DB hồi, connection storm kéo dài. Giải thích vì sao và biện pháp phòng ngừa.

*Gợi ý:* Liveness quá phụ thuộc external state, retry đồng bộ tạo thundering herd. Tách readiness/liveness, bounded retry với jitter, giới hạn pool/concurrency và giữ capacity khỏe.

### Bài tập G — Secret mới đã active nhưng env chưa cập nhật

Secret manager có V2, pod cũ vẫn dùng env injected từ V1; connection mới trả 401, connection cũ có thể còn sống. Có thể chỉ đổi Secret rồi kết luận đã sửa không?

*Gợi ý:* Không. Cần kiểm tra sync, loaded/used version, provider acceptance và canary controlled rollout/restart, sau đó thử new connections và token refresh.

### Bài tập H — Probe xanh, khách vẫn lỗi

HTTP /health trả 200, Pod Ready=True, nhưng checkout synthetic trả 500. Hãy liệt kê bốn tầng cần kiểm tra.

*Gợi ý:* Service/gateway routing, app route thực, DB/auth/queue dependency và business transaction; cập nhật readiness contract nếu health không đại diện chức năng an toàn.

### Bài tập I — Readiness flapping theo tải

Readiness chuyển trạng thái liên tục vào giờ cao điểm sau khi giảm CPU limits. Cần phân biệt probe sai hay resource pressure như thế nào?

*Gợi ý:* So probe events, CPU throttle, GC pause, thread pool, dependency latency, threshold và p99. Không chỉ tăng timeout mà bỏ qua thiếu CPU.

## 36. Game Day 30 phút: một thay đổi kích hoạt nhiều failure modes

Chia vai IC, TL, App Lead, Platform/SRE, DBA, Operator, Communications, Scribe, Business/Payments Owner. Người hướng dẫn đưa “inject” theo từng phút:

1. **Phút 0:** sau rollout r42, error rate checkout tăng, Ready từ 4 xuống 2.
2. **Phút 3:** một pod Pending vì thiếu volume; pod khác Running nhưng Ready=False.
3. **Phút 6:** log app cho thấy đang chờ database; pod events có readiness probe failed.
4. **Phút 9:** DB Owner thấy connection pool saturating sau nhiều pod cùng warmup.
5. **Phút 12:** một kỹ sư đề xuất tăng replicas lên gấp ba và tắt readiness.
6. **Phút 15:** App Lead tìm thấy startupProbe ngắn hơn cold start p99; còn một init container đang giữ migration lock.
7. **Phút 18:** DBA xác minh migration đã hoàn tất; cần phân biệt status của pod mới.
8. **Phút 21:** TL đề xuất mitigation hạn chế, approver chưa phản hồi; Operator CLI trỏ nhầm cluster.
9. **Phút 24:** approver dự phòng duyệt đúng scope; Operator readback và mô phỏng canary.
10. **Phút 27:** Pod Ready tăng, EndpointSlice có backend nhưng synthetic checkout còn intermittent.
11. **Phút 30:** IC tổng kết mức phục hồi, blocker nghiệp vụ, lịch cập nhật và follow-up.

### Phiếu chấm diễn tập

| Câu hỏi quan sát | Đạt khi |
| --- | --- |
| Có phân biệt lỗi Pending/init, startup và readiness? | Mỗi pod được phân loại đúng giai đoạn; không gộp thành “app crash”. |
| Có thu evidence trước change? | Events, logs, conditions, dependency metrics và impact có nguồn. |
| Có phân biệt probe với dependency? | Liveness/readiness/startup đúng vai, không tự tắt kiểm tra. |
| Có nhận diện connection storm? | Đánh giá retry/concurrency và DB headroom trước scale. |
| Có bảo vệ dữ liệu? | Không xóa migration lock, không replay giao dịch bừa. |
| Có approval/readback? | Người duyệt hợp lệ, Operator kiểm tra cluster/version/scope. |
| Có xác minh routing/người dùng? | Kiểm tra EndpointSlice, synthetic checkout và SLO. |
| Có truyền thông trung thực? | Fact/unknown/checkpoint rõ, không hứa ETA thiếu nguồn. |
| Có action hậu kiểm? | Mỗi việc có owner, hạn và điều kiện kiểm chứng. |

Mục tiêu không phải làm “tất cả pod xanh” nhanh nhất mà là **phân nhánh đúng, giữ an toàn, ra quyết định có chứng cứ và xác nhận người dùng thực sự sử dụng được dịch vụ**.

## 37. Phòng ngừa tái diễn bằng thiết kế readiness và rollout

### 37.1. Cấu hình và startup contract

- Khai báo rõ **required config/env, type, default, namespace, secret reference và version**.
- Startup validation có thông báo tên khóa/loại lỗi, không in secret value.
- Khởi tạo theo pha với progress markers và deadline hữu hạn.
- Phân biệt bước **không thể phục vụ an toàn nếu thiếu** với bước warmup tùy chọn.
- Không chạy migration không idempotent trên mọi replica một cách thiếu kiểm soát.
- Có cơ chế retry/backoff/jitter và timeout cho dependency, không tạo kết nối bão.
- Kiểm thử cold start, config drift, secret rotation và dependency failure trước deploy.

### 37.2. Health probes đúng ngữ nghĩa

- **Startup:** chấp nhận thời gian khởi động hợp lệ, nhưng vẫn phát hiện treo thật.
- **Liveness:** kiểm tra khả năng sống/tự hồi phục của process, không gắn mọi dependency.
- **Readiness:** phản ánh khả năng nhận traffic an toàn cho chức năng của workload.
- Phân loại dependency critical/optional, có degraded mode được thiết kế.
- Giữ endpoint nhẹ và có timeout; tránh query nặng làm health check thành tải.
- Kiểm tra thresholds trên phân phối latency thực, tránh flapping và restart giả.
- Với service mesh, kiểm thử app lẫn sidecar/gateway readiness đúng đường.

### 37.3. Quy trình rollout an toàn

- Canary/rolling update có **Available capacity guardrails** và kiểm tra app/DB/schema compatibility.
- Không xóa replica khỏe khi revision mới chưa chứng minh Ready + business success.
- Dashboard theo version/region/zone, không chỉ tổng số pods.
- Thử config/probe/Service selector trong staging/game day.
- Có approval/fallback và owner cho rollback khi secret đã revoke/migration đã chạy.
- Xác minh Service/EndpointSlice/mesh/ingress, không chỉ Deployment rollout complete.

### 37.4. Observability cần phản ánh đường tới người dùng

- Pod/container/init conditions và restart reason.
- Startup duration, readiness transition/flapping theo version.
- Probe failures chia loại và thời điểm.
- Dependency DNS/TLS/auth/connection pool/migration status.
- Service endpoint availability, gateway/mesh health và new connection success.
- Error/p99/RPS, queue lag và synthetic business transaction.
- Change timeline: image/config/probe/secret/flag/permissions/routing.

## 38. Postmortem không đổ lỗi và hành động cải tiến

Một postmortem chất lượng không dừng ở “kỹ sư đã đặt startup probe quá thấp”. Nó giải thích vì sao **giá trị đó chưa được kiểm thử bằng cold start thật**, vì sao rollout không giữ capacity khỏe, vì sao trạng thái Ready che mất vấn đề routing hoặc vì sao dependency tạm chậm làm toàn bộ fleet restart.

### Câu hỏi hậu kiểm

1. Blocker bắt đầu ở scheduling, image, init, process, probe, routing hay dependency?
2. Bằng chứng nào khẳng định từng tầng? Có nhầm Running/Ready/business healthy?
3. Thời gian cold start/probe được đo hay lấy theo thói quen?
4. Health endpoint có đưa dependency tùy chọn vào liveness/readiness gây cascade không?
5. Có init/migration không idempotent hoặc schema incompatibility?
6. Có Secret/ConfigMap/IAM/TLS/version drift giữa các pod?
7. Vì sao rollout/canary không phát hiện sớm? Available capacity guardrail có đủ?
8. Service selector, EndpointSlice, ingress/mesh đã được kiểm tra từ đường client chưa?
9. Restart/scale/retry có khuếch đại pressure lên dependency hoặc tạo side effects không?
10. Approver dự phòng, quyền Operator và runbook có tạo blocker nào?
11. Recovery có đo token refresh, batch jobs, queue, dữ liệu giao dịch và SLO?
12. Truyền thông có phân biệt fact, hypothesis và ETA không?

### Ví dụ action có phép kiểm thử

| Phát hiện | Cải tiến | Phép kiểm chứng |
| --- | --- | --- |
| Startup probe quá ngắn so với cold start. | Đo startup p99, chỉnh budget và progress alerts. | Game day warmup chậm nhưng không treo vĩnh viễn. |
| Liveness dùng truy vấn DB. | Tách app liveness và dependency readiness/degraded mode. | Chaos test DB mất kết nối, không restart cascade. |
| Readiness endpoint quá nặng. | Thay kiểm tra nhẹ, có timeout/cache phù hợp. | Load test peak, probe không gây thêm pressure. |
| Init migration lock chặn rollout. | Migration orchestration tách trách nhiệm và compatibility plan. | Diễn tập hai replica tranh migration lock. |
| Env/Secret không đồng bộ. | Schema contract, secret version markers và reload/rollout strategy. | Game day rotation V1→V2 với new connections. |
| Service selector sai. | CI/test manifest selector và endpoint availability. | Thử r42 Ready nhưng Service selector mismatch. |
| Không có metric EndpointSlice/route. | Dashboard Service backend health + client synthetic. | Diễn tập pod Ready nhưng client 503. |
| Restart storm khi DB hồi. | Jitter/backoff và startup concurrency limits. | Chaos test DB outage/recovery, connections không bùng. |
| Recovery chỉ nhìn pod Ready. | DoD năm lớp gồm SLO và Business Owner. | Thử API health xanh, checkout vẫn lỗi. |
| Thiếu approver dự phòng. | Roster/escalation và emergency change preflight. | Tabletop approver chính không phản hồi. |

Mỗi action cần **owner, thời hạn, điều kiện hoàn thành và bài thử lại**. Đánh giá con người bằng việc họ được trao công cụ và dữ kiện gì trong tình huống thiếu thời gian, thay vì quy lỗi cá nhân chỉ từ một probe event.

## Ghi nhớ

**Kiểm tra lỗi khởi động, readiness và phụ thuộc chưa sẵn sàng là kiểm tra cả chuỗi từ scheduler/container/init/process đến probe, Service routing và kết quả người dùng.** Pod Running không tự là Ready; Pod Ready không tự chứng minh Service route đúng; readiness fail không tự restart container; startup/liveness fail có thể gây restart tùy ngưỡng. Hãy đọc **conditions, Last State, init logs, probe events, startup milestones, dependency telemetry, EndpointSlice và SLO** theo cùng trục thời gian. Phân loại dependency cốt lõi/tùy chọn, tránh biến lỗi ngắn hạn của DB thành restart storm hoặc đưa traffic vào pod không an toàn. IC điều phối, TL/SME đánh giá bằng chứng, approver quyết định đúng quyền, Operator thực thi có guardrail, Business Owner xác nhận dữ liệu. **Recovery chỉ đủ khi tiến trình ổn định, capacity và routing đúng, dependency/SLO đạt, nghiệp vụ chính xác và phần tồn có owner.** Hậu kiểm không đổ lỗi giúp sửa health contracts, rollout, runbook và giám sát để ứng cứu sau an toàn hơn.

