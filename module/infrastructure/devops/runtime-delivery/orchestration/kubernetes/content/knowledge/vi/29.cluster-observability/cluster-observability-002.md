# Thu thập log container từ stdout hoặc stderr và quản lý log node

Một API đang chạy trong Kubernetes đột nhiên trả lỗi HTTP 500. Developer dùng `kubectl logs` thấy vài dòng lỗi, nhưng sau khi Pod bị thay trong rollout, những dòng đó không còn truy xuất được. Ở một thời điểm khác, node bị `DiskPressure` dù ứng dụng chỉ ghi vào `stdout` chứ không tạo file log riêng. Hệ thống giám sát lại hiển thị hai bản sao cho mỗi message vì pipeline thu thập sai nguồn. Cả ba tình huống đều bắt nguồn từ việc chưa hiểu **log được tạo ở đâu, được runtime/kubelet quản lý ra sao và phải được gửi ra hệ thống tập trung bằng cách nào**.

Trong Kubernetes, hướng triển khai phổ biến là **ứng dụng ghi log ra standard output (`stdout`) và standard error (`stderr`)**, container runtime lưu stream đó thành log files trên node, kubelet phục vụ một phần thông tin qua Kubernetes API khi người dùng gọi `kubectl logs`, còn một **log collector** riêng gửi dữ liệu từ nodes đến backend lưu trữ/truy vấn. Không có bảo đảm rằng `kubectl logs` là kho log lâu dài hoặc rằng các log files trên node tồn tại sau khi Pod/node bị xóa.

Bài thuộc chương **Quan sát hệ thống**, trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Phạm vi module gồm điều phối Pod, Deployment và Service, networking, storage, scheduling, RBAC, autoscaling; triển khai/cập nhật/giám sát/khắc phục sự cố workload dựa trên trạng thái mong muốn và vận hành an toàn. Trọng tâm ở đây là **thu thập log container từ stdout/stderr, cơ chế lưu log trên node và thiết kế quản lý log node có kiểm soát**, không phải chỉ học vài tham số `kubectl logs`.

**Mục tiêu học tập:**

1. Giải thích sự khác nhau giữa `stdout`, `stderr`, log files trong container, CRI log files trên node và logs của chính các dịch vụ node.
2. Mô tả đường đi **application → container runtime → node log files → kubelet/kubectl logs → log collector → backend**.
3. Đọc CRI log record theo timestamp, stream, partial/full flags, payload và hiểu vì sao một logical event có thể tách thành nhiều records.
4. Sử dụng `kubectl logs` với namespace, container, timestamps, previous, since, tail, follow và label selectors đúng mục đích.
5. Hiểu điểm giới hạn của `kubectl logs`: chỉ đọc dữ liệu kubelet còn có, không phải truy vấn cluster-wide lịch sử vô hạn.
6. Phân biệt log container và log node/system (kubelet, container runtime, journal, CNI/CSI agents, kernel) cũng như log control plane.
7. Quản lý kubelet log rotation/retention, disk usage, ephemeral-storage, node pressure và sự mất log khi Pod/node bị thay.
8. Thiết kế pipeline thu thập bằng DaemonSet agents, metadata enrichment, parsing, buffering, batching, retry, TLS và storage/query.
9. Chọn structured logging, correlation IDs, severity/stream semantics, xử lý multiline và tránh cardinality/chi phí quá cao.
10. Bảo vệ bearer tokens, Secrets, PII và dữ liệu tenant khi logs đi qua node, agent, network, backend và dashboard.
11. Làm lab trong namespace riêng với Pod vô hại ghi `stdout`/`stderr`, thử query logs và cleanup, **không tạo bão log hoặc in credentials**.
12. Dùng runbook để chẩn đoán `kubectl logs` trống, log collector lag, duplicate logs, mất logs sau restart/rollout và `DiskPressure`.

> **Nguyên tắc:** **stdout/stderr là giao diện ghi log của process, không phải giải pháp lưu trữ lâu dài**. Độ tin cậy của observability đòi hỏi quản lý vòng đời file trên node, log shipping, retention và khả năng tương quan với Pods/containers/nodes, đồng thời bảo vệ dữ liệu nhạy cảm ngay từ nguồn.

## 1. Phân biệt các loại log thường gặp trong Kubernetes

| Loại log | Nơi tạo | Ví dụ | Cách truy cập/thói quen phù hợp |
| --- | --- | --- | --- |
| **Application container log** | Process chính hoặc sidecar ghi `stdout`/`stderr` | HTTP request, exception, task results | `kubectl logs`, node CRI log files, collector |
| **File log bên trong container** | Process tự mở file như `/app/logs/app.log` | Thư viện chỉ hỗ trợ file output | Không tự có trong `kubectl logs` nếu không chuyển ra stdout/stderr |
| **Kubelet log** | Dịch vụ kubelet trên node | Pod sync, runtime interaction, certificate errors | Node journal/system logs hoặc node observability agent |
| **Container runtime log** | containerd/CRI-O/runtime trên node | Image pull, CRI failures | journal/service files tùy OS/runtime |
| **CNI/CSI/DaemonSet agent log** | Network/storage/node monitoring agents | Network setup, mount errors | Thường là container logs của DaemonSet; đôi khi host system logs |
| **Kernel/node OS log** | Linux kernel, system services | OOM, filesystem, NIC, disk I/O issues | `journalctl`/`dmesg`/system logs khi có quyền |
| **Control plane log** | API server, scheduler, controllers, etcd | Admission, controller reconciliation, consensus | Self-managed node/service logs hoặc managed provider logging |
| **Kubernetes Event** | Controllers/scheduler/kubelet khi có sự kiện | `FailedScheduling`, `FailedMount`, `BackOff` | `kubectl get/describe events`, Event API |
| **Kubernetes audit log** | API server audit pipeline | User, verb, resource, authorization/admission info | Audit backend với chính sách riêng; không đồng nhất app logs |

**Lưu ý:** Kubernetes **Events**, application logs, metrics và traces có mục đích khác nhau. Event là object mô tả sự kiện với vòng đời/retention riêng, không phải kho lịch sử đầy đủ của stdout. Trace biểu diễn hành trình request qua nhiều services; log có thể gắn trace ID nhưng không tự tạo distributed trace.

### 1.1. stdout và stderr là hai stream của process

Trên hệ thống Unix/Linux, process thường có:

~~~text
file descriptor 0: stdin  (standard input)
file descriptor 1: stdout (standard output)
file descriptor 2: stderr (standard error)
~~~

Ví dụ ứng dụng:

~~~python
# Minh họa ứng dụng vô hại; không chạy bên ngoài lab của bài.
import json
import sys
from datetime import datetime, timezone

def emit(stream, level, event, **fields):
    record = {
        "time": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "event": event,
        **fields,
    }
    print(json.dumps(record, ensure_ascii=False), file=stream, flush=True)

emit(sys.stdout, "INFO", "service_started", component="api")
emit(sys.stderr, "ERROR", "sample_validation_error", status=400)
~~~

Container runtime có thể ghi cả hai streams thành log records và đánh dấu nguồn `stdout` hoặc `stderr`. Không suy rằng mọi dòng `stderr` đều là ERROR: một số process/CLI ghi progress, diagnostics hoặc logs INFO vào stderr. Ngược lại, nhiều logging libraries ghi cả ERROR vào stdout. **Severity nên là một trường log riêng, không chỉ suy từ stream**.

### 1.2. Vì sao khuyến nghị ghi ra stdout/stderr?

- Runtime/kubelet có cơ chế chuẩn nhận streams và quản lý log files của containers.
- Tách ứng dụng khỏi chi tiết đường dẫn log trên node và rotation của host.
- Log collector có thể tail một nguồn chuẩn cho Pods thay vì phải biết mọi đường dẫn trong từng image.
- Dễ truy cập ngắn hạn bằng `kubectl logs` mà không cần `kubectl exec` vào container.
- Log records có thể được gắn metadata namespace/Pod/container/node ở collector.

Đây là một **quy ước triển khai rất hữu ích**, không cấm ứng dụng ghi thêm file khi có lý do. Tuy nhiên, file riêng trong image/container filesystem **không mặc định được kubelet thu thập cho `kubectl logs`**.

### 1.3. Đừng chuyển toàn bộ log vào file chỉ để “giữ log lâu hơn”

Ghi `/tmp/app.log` bên trong container không tự làm log bền vững; writable layer có thể mất khi container/Pod bị thay. Ghi vào PVC giữ dữ liệu lâu hơn nhưng tạo thêm bài toán rotation, permissions, multi-writer, storage cost, backup và dữ liệu nhạy cảm. Với nhu cầu quan sát thông thường, **ship logs tới backend có retention** thay vì buộc ứng dụng quản lý một hệ thống file logging độc lập.

## 2. Kiến trúc đường đi log từ process đến người truy vấn

~~~mermaid
flowchart TB
    A["App process: stdout/stderr"] --> R["Container runtime: CRI logging"]
    R --> F["Node log files (ví dụ /var/log/pods)"]
    F --> K["Kubelet: log read API và rotation"]
    K --> API["API server / kubectl logs"]
    F --> C["Per-node collector DaemonSet"]
    C --> P["Parse CRI, metadata, filter, buffer/retry"]
    P --> B["Central logging backend"]
    B --> Q["Search / dashboards / alerts / retention"]
    SYS["kubelet/runtime/systemd/kernel logs"] --> N["Node journal/files"]
    N --> NC["Node log reader (cấu hình riêng)"]
    NC --> B
~~~

Đây là **sơ đồ logic** cho một kiến trúc phổ biến; Kubernetes không mặc định cài Fluent Bit/Vector/OpenTelemetry Collector hay một backend tập trung. Các managed Kubernetes products có thể cung cấp log agent/managed log service riêng với đường đi hoặc quyền truy cập khác.

### 2.1. Luồng khi app ghi một dòng

1. Process ghi bytes vào `stdout` hoặc `stderr`; container runtime nhận streams trong phạm vi container đang chạy.
2. CRI runtime/implementation ghi record vào file log theo format được hỗ trợ, thường trong thư mục Pod log trên node.
3. Kubelet quản lý log path và rotation cho container logs theo cấu hình/kết hợp với runtime.
4. `kubectl logs` yêu cầu Kubernetes API cung cấp log của container thuộc Pod; API server chuyển tiếp đến kubelet/node endpoint và kubelet đọc phần log phù hợp.
5. Collector trên node tail các log files/streams được cấu hình, parse metadata và gửi tới backend. Backend giữ/query dữ liệu theo retention/quota độc lập với vòng đời Pod.

**Một dòng in ra console không cam kết đã tới backend.** Các chặng stream buffer, node disk, file rotation, collector tailing, network, broker và backend ingestion đều có thể gây delay, duplication hoặc loss khi lỗi.

### 2.2. Kubernetes có “centralized logging” mặc định không?

Không nên giả định. Kubernetes cung cấp primitives để logs có thể được đọc ở mức container/node; **giải pháp cluster-level logging** cần được triển khai hoặc do provider quản lý. Nếu không có agent/backend, `kubectl logs` vẫn có thể hoạt động cho Pods đang còn log trên node, nhưng bạn không có cơ chế tra cứu dài hạn theo tenant, request ID hay incident window.

### 2.3. Log collection thường nằm ngoài Pod ứng dụng

Một **node logging agent DaemonSet** có thể chạy một Pod trên mỗi node phù hợp, đọc container log files tại đường dẫn host theo cấu hình. Nó không đòi mỗi app cài riêng SDK hoặc sidecar chỉ để tail stdout. Tuy nhiên, collector cần được harden vì **hostPath read access đến logs của nhiều tenants** là một quyền nhạy cảm.

Một cách khác là sidecar agent cho những apps đặc thù (ví dụ vendor app chỉ ghi file trong shared volume), nhưng thêm sidecar đồng nghĩa có thêm CPU/memory requests, log lifecycle và shared-Pod trust boundary. Chỉ dùng khi lý do rõ ràng.

## 3. CRI log format và những file log trên Linux node

### 3.1. Đường dẫn phổ biến

Trên nhiều Linux clusters dùng CRI runtime, bạn thường thấy:

~~~text
/var/log/pods/<namespace>_<pod-name>_<pod-uid>/<container-name>/<restart-index>.log
/var/log/containers/<pod-name>_<namespace>_<container-name>-<container-id>.log
~~~

`/var/log/containers` thường chứa **symlinks** trỏ tới log files ở `/var/log/pods` (đường dẫn cụ thể và naming details phụ thuộc runtime/Kubernetes version). Collector phải hỗ trợ symlink semantics và tránh đọc cùng một physical file **hai lần** từ cả hai cây thư mục.

**Không khẳng định đây là đường dẫn tuyệt đối cho mọi cluster**: kubelet `podLogsDir` có thể được cấu hình khác; Windows nodes có filesystem/log path khác; managed clusters hoặc alternate runtimes có khác biệt. Xác minh bằng tài liệu/runtime config của platform thay vì hardcode cho mọi node OS.

### 3.2. Một record CRI có cấu trúc gì?

Ví dụ minh họa:

~~~text
2026-11-29T01:12:03.123456789Z stdout F {"level":"INFO","event":"ready"}
2026-11-29T01:12:05.234567890Z stderr F {"level":"ERROR","event":"sample_error"}
~~~

Cấu trúc logic:

~~~text
<CRI-timestamp> <stream: stdout|stderr> <tag: F|P> <payload>
~~~

| Trường | Ý nghĩa |
| --- | --- |
| Timestamp CRI | Thời gian record tại logging layer, thường RFC3339/RFC3339Nano |
| Stream | `stdout` hay `stderr` mà container ghi vào |
| Tag `F` | **Full**: record hoàn tất một log line |
| Tag `P` | **Partial**: record chỉ là một phần của log line |
| Payload | Nội dung mà process ghi, có thể là plain text hoặc structured JSON |

Collector phải **parse lớp CRI wrapper** trước khi áp parser ứng dụng. Nếu ứng dụng ghi JSON, phần JSON là **payload** chứ không phải toàn bộ dòng file CRI. Không nhầm CRI timestamp với `timestamp` trong JSON ứng dụng: clock, buffering và emit time có thể khác nhau.

### 3.3. Partial records và multiline

Process có thể ghi một logical line rất dài, không có newline hoặc một stack trace nhiều dòng. Runtime có thể split stream thành nhiều CRI records:

~~~text
2026-11-29T01:12:10Z stdout P {"event":"large_output","message":"part-1...
2026-11-29T01:12:10Z stdout P ...part-2...
2026-11-29T01:12:10Z stdout F ...end"}
~~~

Đây là ví dụ format, không phải file thực. Collector nên tái hợp **P/F fragments đúng theo CRI semantics** trước khi parsing JSON/logical event, có giới hạn buffer/time để tránh memory blowup. Một stack trace gồm nhiều newline là một bài toán multiline **khác**: có thể tạo nhiều full records `F` mà cần nhóm thành một exception event theo pattern/app schema.

**Rủi ro:** parse multiline quá tham lam có thể gộp lỗi của hai requests, làm log chậm hoặc tiêu tốn RAM collector. Ưu tiên app ghi **một structured JSON object trên một dòng** cho mỗi event; giới hạn kích thước message và độ dài stacktrace.

### 3.4. Container restart và restart-index

Khi một container trong cùng Pod restart, runtime tạo log stream/file tương ứng cho lần chạy mới. Kubelet có thể còn log của lần chạy trước, cho phép `kubectl logs --previous` trong một số điều kiện. Nhưng số lượng versions được giữ, rotation và cleanup giới hạn điều đó.

**Đừng coi `--previous` là truy vấn mọi restart từ trước tới nay**. Nó thường phục vụ **previous terminated instance**, không phải lịch sử vô hạn hay Pods đã bị xóa. Nếu cần phân tích CrashLoopBackOff dài ngày, phải ship logs liên tục tới backend trước khi bị rotate/cleanup.

### 3.5. File offset và symlink identity

Collector thường duy trì offset/checkpoint (position trong file) để biết đã đọc tới đâu. Trường hợp file rotate, symlink đổi target, container ID đổi, node reboot hoặc collector restart cần chiến lược nhận diện file hợp lệ (inode/path/fingerprint theo collector). Nếu checkpoint bị mất, có thể đọc lại và tạo duplicates; nếu checkpoint nhầm, có thể bỏ qua log.

**Không dùng `tail -f` ad hoc trên mọi node như một pipeline production**: nó thiếu lifecycle/checkpoint/retry/metadata/retention và dễ rò dữ liệu vào terminal.

## 4. Đọc log với kubectl: chính xác nhưng có giới hạn

### 4.1. Đọc log một Pod/container

~~~bash
# Kiểm context trước khi lấy log có thể chứa dữ liệu nhạy cảm.
kubectl config current-context
kubectl -n <NAMESPACE> get pods

# Pod chỉ có một container chính:
kubectl -n <NAMESPACE> logs pod/<POD_NAME>

# Pod có nhiều containers hoặc injected sidecar:
kubectl -n <NAMESPACE> logs pod/<POD_NAME> -c <CONTAINER_NAME>
~~~

Nếu Pod có nhiều containers, chọn đúng `-c`; không vội kết luận “ứng dụng không ghi log” chỉ vì bạn đang xem sai sidecar.

### 4.2. Lọc thời gian và giới hạn dữ liệu

~~~bash
kubectl -n <NAMESPACE> logs pod/<POD_NAME> -c <CONTAINER_NAME> \
  --timestamps=true --tail=100

kubectl -n <NAMESPACE> logs pod/<POD_NAME> -c <CONTAINER_NAME> \
  --since=10m --tail=200

kubectl -n <NAMESPACE> logs pod/<POD_NAME> -c <CONTAINER_NAME> \
  --since-time=2026-11-29T00:00:00Z
~~~

- `--tail` giảm lượng output gửi về terminal.
- `--since` là khoảng thời gian tương đối, `--since-time` là timestamp cụ thể dạng RFC3339; không dùng cả hai cùng lúc nếu client/API không hỗ trợ kết hợp.
- `--timestamps=true` hiển thị timestamps do logging layer cung cấp; backend query có thể dùng app event time hoặc ingest time khác.
- Log có thể chứa PII/secrets: **không tự copy hàng nghìn dòng vào ticket, chat hoặc SaaS ngoài tổ chức**.

### 4.3. Theo dõi live và container trước đó

~~~bash
kubectl -n <NAMESPACE> logs pod/<POD_NAME> -c <CONTAINER_NAME> -f \
  --since=1m

# Khi container đã restart và kubelet còn log instance trước:
kubectl -n <NAMESPACE> logs pod/<POD_NAME> -c <CONTAINER_NAME> \
  --previous --tail=100 --timestamps=true
~~~

`-f` follow đến khi stream đóng/lỗi; không phải một subscription bền qua mọi Pod replacement/restart. `--previous` cần Pod/container trước thực sự tồn tại và log còn sẵn. Nếu không có previous terminated instance, Kubernetes có thể trả lỗi thay vì kết quả rỗng.

### 4.4. Deployment và label selectors

~~~bash
# Một Pod được kubectl chọn từ workload (tùy version/selection behavior):
kubectl -n <NAMESPACE> logs deployment/<DEPLOYMENT_NAME> --tail=100

# Chọn một tập Pods qua labels (giới hạn output và concurrency):
kubectl -n <NAMESPACE> logs -l app=<APP_LABEL> \
  --all-containers=true --prefix=true --tail=50 \
  --max-log-requests=5
~~~

Lệnh label-selector không thay công cụ central logging: nó lấy dữ liệu từ Pods/containers đang được chọn, giới hạn concurrency và không đảm bảo thứ tự tổng theo thời gian giữa các Pods. Một số flags/behavior khác nhau theo phiên bản `kubectl`; dùng `kubectl logs --help` tương ứng client để xác minh.

### 4.5. kubectl logs sử dụng quyền RBAC

Các quyền thường cần:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-log-reader
  namespace: team-a
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

`pods` và `pods/log` là **permissions riêng**. Quyền `get pods` không tự cấp quyền `get pods/log`, và quyền đọc log có thể làm lộ application data hoặc vô tình in credentials. Role này mới chứa rules; cần RoleBinding đúng subject để có grant thực sự. Đây là ví dụ cho namespace `team-a`, **không apply lên production khi chưa được phê duyệt**.

### 4.6. Vì sao kubectl logs không thay centralized logging?

| Nhu cầu | kubectl logs | Centralized logging |
| --- | --- | --- |
| Debug nhanh Pod đang chạy | Phù hợp | Phù hợp nếu đã ingest |
| Xem previous container instance | Có trong một số điều kiện | Có nếu collector ingest trước khi bị mất |
| Pods đã bị xóa lâu | Không đáng tin/không còn nguồn | Có nếu retention còn |
| Tìm request ID trên hàng trăm Pods/nodes | Bất tiện, phân tán | Nên hỗ trợ query/index |
| Dashboard/alert theo nhiều services | Hạn chế | Có thể làm theo query/aggregation |
| Retention 30/90 ngày theo chính sách | Không | Backend/storage lifecycle |
| RBAC và tenant access | `pods/log` qua Kubernetes RBAC | Backend authn/authz riêng phải thiết kế |
| Chống mất log khi node chết | Không bảo đảm | Tùy agent buffering, network, persistence |
| Dữ liệu đầy đủ 100% | Không bảo đảm | Cũng **không mặc định bảo đảm**; cần loss monitoring |

Nếu cần log để điều tra security/audit trong thời gian dài, hãy thiết kế **pipeline, retention và integrity** độc lập với vòng đời Pod.

## 5. Container log rotation và retention trên node

### 5.1. Vì sao log rotation bắt buộc phải được hiểu?

`stdout` không “bay thẳng” tới dashboard. Khi runtime lưu stream vào node files, log sẽ tiêu thụ **storage thực tế của node**. Một ứng dụng ghi 50 MiB/phút có thể tạo 3 GiB/giờ; với 20 Pods tương tự là 60 GiB/giờ trước khi tính nén, rotation hoặc backend ingestion. Log quá lớn làm tăng nguy cơ node disk pressure và ảnh hưởng **cả những Pods khác cùng node**.

Kubelet có thể cấu hình **container log rotation** cho log files do CRI runtime tạo, với những tham số thường gặp như:

| Kubelet setting | Vai trò |
| --- | --- |
| `containerLogMaxSize` | Kích thước tối đa mỗi log file trước rotation theo cơ chế kubelet |
| `containerLogMaxFiles` | Số log files/segments được giữ cho mỗi container theo policy |
| `containerLogMonitorInterval` | Chu kỳ kubelet kiểm điều kiện rotate logs khi tính năng/config áp dụng |
| `containerLogMaxWorkers` | Số workers xử lý rotation đồng thời ở các phiên bản hỗ trợ |
| `podLogsDir` | Thư mục gốc chứa Pod logs theo kubelet configuration khi hỗ trợ |

**Không sao chép một tập default values từ bài viết cũ mà không kiểm phiên bản.** Giá trị mặc định và support của các settings có thể thay đổi theo kubelet version/OS/distribution; managed Kubernetes có thể chỉ cho thay đổi qua node-pool config hoặc không cho tùy chỉnh trực tiếp.

### 5.2. Ví dụ cấu hình kubelet — chỉ minh họa, không apply như Pod

~~~yaml
# KubeletConfiguration fragment — chỉ để GIẢI THÍCH.
# Không phải resource để kubectl apply vào namespace.
# Platform/node owner phải kiểm API version và cấu hình kubelet thực tế.
apiVersion: kubelet.config.k8s.io/v1beta1
kind: KubeletConfiguration
containerLogMaxSize: 10Mi
containerLogMaxFiles: 5
~~~

Nếu sử dụng cấu hình như trên và container ghi log nhanh, kubelet có thể rotate, giữ một số segments theo giới hạn. Những giá trị này **không có nghĩa hệ thống tập trung tự động giữ 50Mi log**, cũng không có nghĩa người dùng `kubectl logs` truy xuất được tất cả segments.

### 5.3. Sự thật quan trọng: kubectl logs không phải công cụ đọc tất cả rotated files

Theo hành vi phổ biến của kubelet log serving, `kubectl logs` thường chỉ hiển thị nội dung **log file mới nhất** cho container instance được chọn, không gom lịch sử từ tất cả rotated files. Ví dụ một container đã ghi nhiều hơn `containerLogMaxSize` có thể bị rotate, khiến phần đầu không còn xuất hiện trong `kubectl logs` dù một số rotated segments còn trên node.

~~~text
Node:
  container log segment #1: đã rotate
  container log segment #2: đã rotate
  container log segment #3: active

kubectl logs:
  Thường chỉ lấy dữ liệu active/latest file qua kubelet

Central collector:
  Muốn giữ đủ phải đọc/ship kịp trước khi segments bị xóa,
  hoặc có policy hỗ trợ đọc rotated files theo collector design
~~~

Do đó khi application logs có tốc độ cao, **nâng log retention của backend không giúp** nếu collector chưa ingest data trước khi node xoá segments. Cần cân bằng log volume, kubelet rotation windows, collector lag/buffering và disk budget.

### 5.4. Rotation có nghĩa là mất log không?

Rotation là cơ chế giới hạn kích thước và số files; nó có thể khiến logs cũ không còn trên node, nhưng **không nhất thiết mất khỏi backend** nếu đã ship thành công. Tuy nhiên, nếu backend/network bị lỗi trong thời gian dài và local files bị rotate/xóa trước khi collector đọc, **data loss** có thể xảy ra.

Các chỉ số cần quan sát:

- Container log write rate theo bytes/s hoặc lines/s.
- Kubelet rotation frequency và lag.
- Collector read offset so với write head.
- Collector pending queue/buffer bytes, retries, dropped records.
- Log ingestion success/error rate và backend backpressure.
- Node filesystem usage, inode usage và eviction thresholds.

### 5.5. Node disk pressure và ephemeral storage accounting

Kubernetes có thể tính **container writable layer, container logs và `emptyDir` local disk volumes** vào local ephemeral storage usage theo filesystem layout và kubelet accounting mode. Khi filesystem chứa logs đầy hoặc node gặp `DiskPressure`, kubelet có thể tiến hành node-pressure eviction theo tín hiệu tương ứng.

**Điều này không giống “Pod memory OOM”.** Log files tăng nhanh có thể gây storage pressure ngay khi CPU/RAM usage bình thường.

Các phương án:

1. Giảm số lượng/log level quá chi tiết ở nguồn, đặt rate/size limits.
2. Kiểm container log rotation policy phù hợp với collector reliability và disk capacity.
3. Đặt `resources.requests/limits.ephemeral-storage` theo workload và platform policy khi cần.
4. Theo dõi tổng storage usage, inode pressure, image garbage collection và log collector buffers.
5. Không mở `containerLogMaxSize` quá lớn chỉ để giữ logs trên node mà không kiểm dung lượng node và eviction thresholds.

**Cảnh báo layout:** kubelet local ephemeral-storage tracking/eviction phụ thuộc filesystem layout. Nếu chuyển `podLogsDir` sang filesystem không được accounting đúng, quota/eviction behavior có thể khác dự kiến. Không tự đổi mount/log path trên production nodes nếu không kiểm tài liệu kubelet + container runtime + OS image.

### 5.6. Log rotation của kubelet khác application file rotation

Nếu ứng dụng viết vào `/app/logs/server.log` trong container/PVC, kubelet CRI stdout log rotation **không tự rotate** file đó. Ứng dụng hoặc agent sidecar phải quản lý file log rotation riêng, hoặc chuyển đầu ra ra stdout/stderr.

**Hai cơ chế không nên cấu hình chồng mà không hiểu tác động:** ví dụ app ghi file rồi copy theo batch lên stdout có thể tạo duplicates hoặc khiến timestamp/log order mất chính xác. Khi có legacy app chỉ hỗ trợ file, thiết kế rõ bên nào sở hữu rotation và offset.

### 5.7. Pod/Node lifecycle và dữ liệu mất theo vòng đời

| Sự kiện | Rủi ro đối với local container logs |
| --- | --- |
| Container restart trong Pod còn tồn tại | Có thể đọc `--previous` nếu log instance trước còn; không bảo đảm nhiều lần restart |
| Pod bị xóa trong rollout | Kubelet/runtime cleanup có thể xóa logs liên quan |
| Pod bị evict | Logs có thể mất khi Pod/node cleanup; cần central ingestion trước |
| Node reboot | Logs có thể còn hoặc không tùy filesystem/runtime/cleanup và timing |
| Node bị mất/thay bằng node mới | Local logs trên node cũ có thể không truy cập được |
| Collector bị crash | Offsets/buffers cần persistence; nếu không có thể duplicate/mất |
| Backend unavailable | Queue/buffer đầy, files rotate hoặc network retry hết hạn có thể mất log |
| Retention backend hết hạn | Logs được xóa theo policy dù trước đó đã ingest thành công |

**Thiết kế RPO của logs** không được suy từ “app có stdout”. Nếu cần giữ bằng chứng security/financial audit, phải có chiến lược giữ/đẩy log riêng, retention policy và kiểm integrity/access.

## 6. Log node và system services: không phải tất cả đều đi qua kubectl logs

### 6.1. Kubelet và container runtime là host services

Trên Linux nodes dùng `systemd`, kubelet và runtime thường ghi log vào **journald** hoặc các đích logging của service manager. Ví dụ lệnh đọc-only dành cho người có quyền vào **node thử nghiệm**:

~~~bash
# Chỉ chạy trên Linux node với quyền được duyệt, KHÔNG phải trong Pod app.
sudo journalctl -u kubelet --since "30 minutes ago" --no-pager
sudo journalctl -u containerd --since "30 minutes ago" --no-pager
~~~

Tên unit có thể khác (ví dụ CRI-O thay containerd), và managed nodes có thể không cho SSH/journal access. **Không yêu cầu user chạy `sudo` trên production** chỉ để làm lab; sử dụng platform-managed node log dashboards hoặc hỏi cluster owner.

Các log kubelet có thể hữu ích khi:

- Pod sandbox creation/startup thất bại.
- Kubelet không kết nối runtime hoặc API server.
- Container log rotation/read path lỗi.
- Node bị pressure, disk/inodes đầy hoặc image garbage collection gặp lỗi.
- CSI volume mount, CNI Pod networking setup lỗi.

### 6.2. Kubelet log khác Pod stdout

~~~text
kubectl logs my-pod
  → container logs của my-pod qua kubelet.

journalctl -u kubelet trên node
  → logs của kubelet daemon, không phải log riêng của my-pod.
~~~

Nếu ứng dụng bị `CrashLoopBackOff`, `kubectl logs --previous` có thể cho stacktrace của process; kubelet journal có thể cho lý do runtime không start Pod. Hai nguồn bổ sung nhau. Trên managed Kubernetes, node agent/service logs có thể xuất hiện trong cloud logging service hoặc bị hạn chế.

### 6.3. Các nguồn system logs khác

- Linux kernel/OS: journal, `dmesg` và filesystem/system logs tùy distro.
- Runtime: containerd/CRI-O hoặc sandbox VM/runtime agent logs.
- CNI plugins: DaemonSet container logs, host logs hoặc telemetry backend riêng.
- CSI drivers: CSI node/controller Pod logs, kubelet volume manager events và backend storage logs.
- Node monitoring/security agents: thường là DaemonSet containers; có thể có quyền host mount nhạy cảm.
- Windows nodes: Event Log và Windows-specific paths/collection mechanism; không giả định Linux journal/`/var/log`.

**Node logging không tự mặc định tập trung theo cùng pipeline với container logs.** Agent phải được cấu hình nguồn OS/service logs riêng và có quyền đọc phù hợp. Tránh thu toàn bộ host journal trong một tenant app collector nếu nó chứa logs của hệ thống hoặc các tenants khác.

### 6.4. Control plane logs và managed Kubernetes

Trong self-managed clusters, kube-apiserver/kube-controller-manager/kube-scheduler có thể chạy dạng **static Pods**, nên container logs của chúng xuất hiện theo cơ chế runtime/kubelet; một số dịch vụ hoặc etcd có logging riêng trên control-plane nodes. Trong managed Kubernetes, provider có thể giữ quyền truy cập control plane và chỉ expose qua cloud log integrations/diagnostic settings.

**Không suy rằng `kubectl logs -n kube-system` nhìn thấy toàn bộ API server/audit/etcd logs trên mọi cluster**. Cần biết cách triển khai control plane, quyền RBAC, policies và provider support.

### 6.5. Kubernetes Events bổ sung nhưng không thay app/system logs

~~~bash
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl get nodes
kubectl describe node <NODE_NAME>
~~~

Events giúp nhận diện `FailedScheduling`, `FailedMount`, `BackOff`, `ImagePullBackOff` và node pressure. Chúng là **Kubernetes API objects** với quota/retention và event aggregation riêng; không phải toàn bộ stdout/stderr, cũng không phải kubelet journal.

## 7. Thu thập tập trung: DaemonSet, sidecar hay tích hợp provider?

### 7.1. Ba cách tổ chức

| Cách thu thập | Khi phù hợp | Thách thức |
| --- | --- | --- |
| **DaemonSet per-node collector** | Phổ biến cho CRI container log files + host logs | HostPath, node permissions, taints, symlinks, disk/buffer |
| **Sidecar log collector** | App legacy chỉ ghi file shared volume hoặc cần parser đặc thù | Tăng per-Pod resource/cost, lifecycle, shared trust boundary |
| **Direct app → remote endpoint/SDK** | Audit/event data cần semantics đặc biệt, managed logging | App chịu coupling, retries, backpressure, outage/cost |
| **Provider-managed agent/service** | Cluster đã có cloud logging stack chuẩn | IAM, pricing, filtering, provider schema và region/retention |

Không cần chạy **cả ba** cho cùng một message nếu không có cơ chế dedup và mục tiêu rõ. Trùng đường thu thập là nguyên nhân phổ biến của double billing/duplicate alerts.

### 7.2. Node collector cần những gì?

Một collector kiểu Fluent Bit, Vector hoặc OpenTelemetry Collector chạy per node thường cần:

1. **Input**: tail CRI files qua đường dẫn có hiệu lực; theo dõi file rotations/symlinks.
2. **Parser**: đọc timestamp, stream `stdout/stderr`, tag `P/F` và payload.
3. **Kubernetes metadata**: namespace, Pod UID/name, container name/ID, node, owner workload và một số labels/annotations được cho phép.
4. **Processing**: add environment/cluster ID, normalize severity/timestamps, redact secrets, multiline nếu cần.
5. **Reliability**: checkpoints, memory/disk buffers, batch/retry/backoff, queue limits và dropped-record metrics.
6. **Output**: TLS/mTLS/auth tới gateway/backend, batching/compression và retention/index policy.

Không có bộ config fields dùng chung giữa Fluent Bit, Vector và OpenTelemetry Collector: hãy viết **pipeline design trước**, rồi triển khai bằng schema đúng phiên bản phần mềm được platform chọn.

### 7.3. Mẫu kiến trúc thiết kế collector

~~~text
Inputs:
  - cri_container_files:
      source: paths/log stream theo runtime; đọc symlink được kiểm soát
      checkpoints: durable local state nếu được hỗ trợ
  - optional_node_service_logs:
      source: journald/system logs theo OS/permissions

Processing:
  - parse CRI wrapper, reassemble partial lines
  - parse app JSON nếu đúng schema
  - enrich cluster/namespace/pod_uid/container/node metadata
  - redact credentials/PII theo policy
  - classify tenant/team, giữ labels allowlisted
  - rate/size limits; đưa lỗi parser vào metrics hoặc dead-letter path

Delivery:
  - batch + retry/backoff + bounded buffer
  - TLS + workload identity dành cho collector
  - isolate outputs theo tenant/project
  - ingest logs vào backend với retention/index policy
~~~

Đây là **pseudoconfiguration**, **không phải YAML có thể apply** cho một collector cụ thể. Điểm quan trọng là tách thu thập, parsing, metadata, security, delivery và storage.

### 7.4. HostPath read-only vẫn là quyền nhạy cảm

Ví dụ **fragment khái niệm** của một collector Pod:

~~~yaml
# CHỈ ĐỂ GIẢI THÍCH QUYỀN HOST FILESYSTEM, KHÔNG kubectl apply.
spec:
  volumes:
    - name: varlog
      hostPath:
        path: /var/log
        type: Directory
  containers:
    - name: log-agent
      volumeMounts:
        - name: varlog
          mountPath: /host/var/log
          readOnly: true
~~~

Đây là một **hostPath**, bị Pod Security Standards `Restricted` giới hạn/từ chối theo policy. Chỉ platform owner nên vận hành collector trong namespace/system trust tier được quản lý chặt, với admission exception **cụ thể cho logging agent**, RBAC/serviceaccount hạn chế và node placement rõ. Không vì agent cần đọc log mà cấp `privileged: true` hoặc mount `/` host một cách mặc định.

Read-only host log access vẫn có thể **lộ application secrets/PII của tất cả Pods trên node** nếu app log sai. Tenant không nên tự được tạo một DaemonSet collector có quyền đọc host logs của người khác.

### 7.5. Symlinks và mounts

Nếu collector chỉ mount `/var/log/containers` nhưng symlinks trỏ tới file nằm ngoài mounted tree, nó có thể nhìn thấy symlink mà **không đọc được target**. Một số triển khai mount `/var/log` (read-only) hoặc cả target directories theo thiết kế. Ngược lại, collector đọc cả symlink và target có thể ingest **trùng một record**.

Kiểm input path, symlink resolution, inode tracking và mục tiêu theo runtime layout **trước khi rollout DaemonSet trên tất cả nodes**. Không sửa host paths/symlinks trực tiếp bằng các lệnh shell tùy tiện.

### 7.6. RBAC metadata enrichment

Collector có thể cần quyền `get/list/watch` một số Kubernetes resources để map Pod UID/container/node/namespace và owner. Ví dụ một ClusterRole **chỉ dành cho thiết kế/kiểm duyệt**, chưa có Binding:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: example-log-collector-metadata
rules:
  - apiGroups: [""]
    resources: ["pods", "namespaces", "nodes"]
    verbs: ["get", "list", "watch"]
~~~

**Không phải mọi collector đều cần cả ba resources.** Ưu tiên phiên bản hẹp nhất theo agent metadata capabilities, dùng token/credential ngắn hạn và giới hạn egress. Không cấp `get/list secrets`, `pods/exec` hoặc `cluster-admin` để agent “dễ thu log”; xem xét mức độ nhạy cảm của metadata và cluster-wide list permission.

### 7.7. Coverage của DaemonSet

Một DaemonSet có thể không được scheduled trên mọi node do taints/tolerations, node selectors, OS architecture, scheduling constraints hoặc cluster policy. Ví dụ một logging agent Linux-only sẽ không tự thu Windows Event logs. Kiểm:

~~~bash
kubectl -n <LOGGING_NAMESPACE> get daemonsets
kubectl -n <LOGGING_NAMESPACE> describe daemonset <LOG_AGENT>
kubectl -n <LOGGING_NAMESPACE> get pods -o wide
kubectl get nodes -o wide
~~~

Nếu agent không chạy trên control-plane nodes, tainted GPU nodes hoặc sandbox node pools, bạn có thể có **logging blind spots**. Tolerations cho agents phải được thiết kế bởi platform owner; không mặc định đặt tolerations wildcard rồi xem coverage là bảo mật.

## 8. Structured logging: giữ ý nghĩa của event khi rời container

### 8.1. Một event một dòng JSON là điểm khởi đầu tốt

Với các ứng dụng mới, định dạng **JSON Lines** thường phù hợp: một object JSON trên mỗi dòng stdout/stderr, có trường nhất quán, dễ parse ở collector và backend.

~~~json
{"timestamp":"2026-11-29T02:13:01.432Z","level":"INFO","event":"http_request_completed","service":"orders-api","request_id":"req-demo-1042","method":"GET","route":"/orders/{id}","status_code":200,"duration_ms":18}
{"timestamp":"2026-11-29T02:13:03.512Z","level":"ERROR","event":"db_timeout","service":"orders-api","request_id":"req-demo-1043","dependency":"orders-db","duration_ms":1500}
~~~

Đây là **dữ liệu giả lập**, không chứa customer IDs hoặc credentials thực. Các trường nên có schema/ý nghĩa được quản lý. Một message JSON chứa field `timestamp` không làm kubelet tự dùng timestamp đó cho CRI wrapper; collector/backend phải quyết định **event time**, **observed time** và **ingest time**.

### 8.2. Những trường hữu ích

| Field | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `timestamp` | Thời điểm app tạo event | Dùng timezone/ISO8601/RFC3339 nhất quán; kiểm clock skew |
| `level`/`severity` | Mức độ INFO/WARN/ERROR... | Không chỉ suy từ stdout/stderr |
| `event`/`event_name` | Tên sự kiện ổn định | Tránh dùng message người dùng làm event name |
| `message` | Mô tả cho người đọc | Không chứa raw tokens, PII không cần thiết |
| `service` | Service/application identity | Chuẩn hóa theo deployment owner |
| `request_id` | Correlate request trong một service/hệ thống | Không coi là secret hoặc identifier người dùng cần lộ |
| `trace_id`/`span_id` | Kết nối với distributed tracing | Cần tracing context propagation thật |
| `route` | HTTP route template | Dùng `/orders/{id}`, tránh high-cardinality raw URL |
| `status_code` | Kết quả request | Hỗ trợ cảnh báo lỗi/tỷ lệ |
| `duration_ms` | Độ trễ operation | Units rõ ràng |
| `error_type` | Nhóm lỗi | Tránh stacktrace raw chứa credentials |
| `tenant_id` | Chỉ khi phục vụ isolation/query policy | Có thể là dữ liệu nhạy cảm; kiểm quyền, hashing/redaction |

Khi enrich bằng Kubernetes metadata, collector có thể thêm `k8s.namespace.name`, `k8s.pod.name`, `k8s.pod.uid`, `k8s.container.name`, `k8s.node.name` hoặc các tên fields theo schema backend/OTel Semantic Conventions. **Không nên để process bên trong Pod tự tuyên bố thông tin cluster-trusted** mà không đối chiếu metadata từ nguồn đáng tin.

### 8.3. Severity và stream không đồng nghĩa

Một logging library có thể gửi mọi levels qua stdout, hoặc framework viết stacktrace lên stderr; đây là lựa chọn ứng dụng. Pipeline cần:

1. Giữ `stream` nguồn từ CRI cho debugging.
2. Parse `severity` nếu app ghi structured log.
3. Có fallback cho plain text theo policy (ví dụ INFO/UNSPECIFIED) nhưng tránh tự gán tất cả stderr=ERROR.
4. Không dựa chỉ vào substring `ERROR` để đếm lỗi nghiệp vụ; thông báo do người dùng cung cấp có thể chứa chuỗi ấy.

### 8.4. Trace correlation phải đến từ request context thật

Một API nhận HTTP request có `traceparent`/request context, tạo log `trace_id` cùng với span tương ứng. Khi gọi downstream service, context phải được truyền qua giao thức và instrumentation; nếu chỉ random một `trace_id` trong từng log line thì không tạo quan hệ giữa services.

~~~text
HTTP request X
  orders-api log: trace_id=T, span_id=A
  → payment-api log: trace_id=T, span_id=B
  → database-client log: trace_id=T, span_id=C
  → dashboard có thể lọc tất cả logs theo T
~~~

Traces và logs có retention/sampling khác nhau. Một trace không được lưu vì sampling nhưng log cùng trace ID có thể vẫn tồn tại; truy vấn phải xử lý trường hợp này thay vì báo “không có log”.

### 8.5. Không đưa dữ liệu nhạy cảm vào key/labels

Không nên dùng user email, session token, request URL đầy đủ, account number hoặc raw SQL query làm **label/index key**. Chúng vừa làm tăng cardinality/index cost vừa tạo rủi ro dữ liệu riêng tư. Có thể giữ thông tin thích hợp trong **payload có kiểm soát** hoặc loại bỏ/redact từ nguồn; chỉ đưa các dimensions ổn định như cluster, namespace, service, environment vào index.

### 8.6. Multiline exception nên xử lý thế nào?

Stacktrace dạng plain text:

~~~text
2026-11-29 02:18:00 ERROR service request failed
java.lang.IllegalStateException: sample
  at example.OrderService.call(OrderService.java:41)
  at example.Controller.handle(Controller.java:12)
~~~

Nếu app có thể phát JSON một dòng với fields `error.type`, `error.message` và `error.stacktrace` (đã giới hạn độ dài/sensitive data), collector dễ hiểu boundaries hơn. Nếu không thể đổi app, dùng multiline rules có prefix timestamps và timeout/max size; kiểm các log events từ containers/streams khác **không bị gộp nhầm**.

**Không ghi giant stacktrace hoặc raw request body không giới hạn**: ngay cả structured logging vẫn có thể tạo log flood và node disk pressure.

### 8.7. Timestamps và timezone

Một log record có thể có ba mốc:

~~~text
App event time:       02:00:00.100Z
CRI recorded time:    02:00:00.105Z
Backend ingest time:  02:00:08.900Z
~~~

Khi agent bị lag 8 giây, dashboard query theo ingest time có thể đặt event lệch so với request trace. Nên chuẩn hóa UTC, đồng bộ đồng hồ nodes/containers và cấu hình backend chọn event time/ingest time có chủ đích. Khi parse lỗi timestamp/clock skew, không âm thầm bỏ record; đưa vào fallback/error metrics có giới hạn.

## 9. Độ tin cậy: backpressure, buffer, retry, duplication và loss

### 9.1. Hệ thống log có nhiều điểm gây mất dữ liệu

~~~mermaid
flowchart LR
    APP["App stdout/stderr"] --> FILE["Node CRI file"]
    FILE --> AGENT["Collector + checkpoint"]
    AGENT --> QUEUE["Buffer / batch / retry"]
    QUEUE --> NET["Network / egress gateway"]
    NET --> SINK["Ingestion backend"]
    SINK --> STORE["Indexes + retention storage"]
    FILE -.->|"Rotation trước khi đọc"| LOSS1["Loss"]
    QUEUE -.->|"Buffer đầy / retry hết"| LOSS2["Loss"]
    NET -.->|"Retry sau uncertain ack"| DUP["Duplicate"]
~~~

Không một bước nào tự mang tính **exactly-once** chỉ nhờ bật `retry: true`. Trạng thái nhận ACK của backend đôi khi không rõ sau network timeout, agent retry dẫn tới duplicate. Khi node mất hoàn toàn trước khi ship, logs chưa gửi có thể mất. Pipeline cần quyết định **delivery semantics** thực tế, ví dụ best effort/at-least-once trong phạm vi có buffer, rồi thiết kế dedup nếu cần.

### 9.2. Buffer trong memory hay trên disk?

| Buffer | Ưu điểm | Nhược điểm |
| --- | --- | --- |
| In-memory | Nhanh, ít disk writes | Mất khi agent crash/restart; giới hạn RAM |
| Local disk trên node | Có thể tồn tại qua agent process restart | Chiếm ephemeral storage, có thể bị mất khi node bị thay |
| External durable queue | Độc lập hơn khỏi Pod/node lifecycle | Thêm network, chi phí, vận hành/broker backlog |
| Backend write-ahead log/ingestion queue | Có thể hấp thụ burst | Tùy backend durability, backpressure và retention |

Nếu chọn disk buffer, phải giới hạn buffer size để **collector không làm đầy node**. Buffer disk đặt trên hostPath hoặc PVC có rủi ro quyền truy cập dữ liệu nhạy cảm; cần encryption/access/lifecycle policy. Đặt buffer cùng filesystem với CRI logs có thể gây cạnh tranh storage lúc incident.

### 9.3. Backpressure khi backend chậm

Ví dụ:

~~~text
Applications produce:     30 MiB/min
Collector sends:          20 MiB/min
Backlog growth:           10 MiB/min

Buffer available:         300 MiB
Approximate time to full: 30 min (không tính variation/overhead)
~~~

Sau khoảng đó, collector phải **pause reading, drop records, spill to disk hoặc retry** theo cấu hình. Nếu pause reading mà kubelet tiếp tục rotate files, logs cũ cũng có thể mất. Một pipeline đáng tin cần:

- Ingestion/buffer capacity theo burst và outage window dự kiến.
- Retry với backoff và bounded queue để tránh tự DoS backend.
- Sampling/filtering có chủ đích cho debug logs không quan trọng.
- Metrics về dropped records, retries, failed exports, buffer utilization và source lag.
- Alert khi backend nhận log ít bất thường **so với input**, không chỉ alert khi backend process chết.

### 9.4. Duplicate logs: nguyên nhân và cách kiểm

Trùng bản ghi có thể đến từ:

- Hai collectors cùng tail `/var/log/containers` và `/var/log/pods`.
- Agent restart mất checkpoint, đọc lại đoạn trước.
- Backend đã nhận batch nhưng ACK mất, agent retry.
- Một app tự gửi remote logs đồng thời sidecar/node agent cũng ship stdout.
- Nhiều DaemonSets/logging addons của provider và platform cùng chạy.
- Multiline parser tách/gộp sai và ghi lại fragments.

Cần định danh nguồn: **cluster ID + Pod UID + container ID + stream + file identity/offset + timestamp/event ID** theo backend capabilities. Không phải mọi log có stable unique ID; dedup heuristics có thể bỏ nhầm hai events hợp lệ trùng message. Giữ telemetry về duplicates và xác định trách nhiệm pipeline, không xóa thô mọi records cùng text.

### 9.5. Vì sao liveness của collector không đủ?

Collector Pod `Running/Ready` vẫn có thể:

- Không được host log mount đúng.
- Không follow symlink targets sau rotation.
- Parse lỗi CRI/JSON và drop toàn bộ records.
- Gửi dữ liệu tới sai cluster/tenant index.
- Buffer đầy trong khi backend trả 429/5xx.
- Bị chặn network egress hoặc TLS certificate lỗi.

**Kiểm đầu-cuối** bằng một log canary vô hại với unique marker, query backend, đo ingest lag và kiểm metadata. Không log giả lập credential hoặc PII trong canary.

### 9.6. Dữ liệu ưu tiên cao không nên chỉ dựa trên stdout

Audit bảo mật, giao dịch tài chính hoặc bằng chứng tuân thủ có thể cần durable event processing, integrity, replay/immutable storage và các SLA riêng. Với dữ liệu đó, ứng dụng có thể phải ghi **business/audit events** vào một transactional outbox, queue hoặc hệ thống audit chuyên dụng, song song với operational logs. Đừng dựa duy nhất vào node stdout log + best-effort shipping để bảo đảm không mất giao dịch.

## 10. Retention, index và chi phí tập trung

### 10.1. Retention của node khác retention backend

~~~text
Node local container logs:
  bounded theo file size/count + Pod/node lifecycle

Backend operational logs:
  ví dụ hot 7 ngày, warm 30 ngày, archive 90 ngày
  (CHỈ là ví dụ policy; không phải mặc định Kubernetes)

Audit/security logs:
  retention riêng theo yêu cầu tổ chức/quy định
~~~

Thiết kế hai vòng đời **độc lập**. Nếu chỉ để node giữ 5 rotated files thì không tự có 30 ngày log. Nếu backend giữ 90 ngày nhưng agent mất data 2 giờ lúc outage, backend vẫn thiếu 2 giờ ấy.

### 10.2. Ước lượng ingest volume

Ví dụ namespace có 30 Pods; mỗi Pod phát trung bình 100 KiB/phút:

~~~text
30 Pods × 100 KiB/min = 3000 KiB/min ≈ 2.93 MiB/min
60 min × 24 h ≈ 4.12 GiB/day (ước lượng binary units)
30 days ≈ 123.6 GiB raw payload (chưa compression/index/replica)
~~~

Dung lượng backend thực có thể khác vì nén, index, replicas, metadata, sampling, retention tiers. Các burst do lỗi hoặc debug level tăng có thể vượt xa mức trung bình. Cần đo **bytes/s thực tế và p95/p99**, không lập ngân sách chỉ theo Pod count.

### 10.3. Tránh high-cardinality labels

Một backend như Loki/Elastic/OpenSearch có chiến lược index khác nhau; không áp một quy tắc kỹ thuật giống hệt cho mọi sản phẩm. Tuy nhiên, dùng labels/index dimensions biến thiên rất cao (request_id, pod_uid, full URL có query string, user_id) có thể gây **rất nhiều streams/index entries** và tăng chi phí/query latency.

Thiết kế:

- Dùng dimensions ít thay đổi cho labels/index: `cluster`, `namespace`, `service`, `environment`, có thể `level` tùy backend.
- Đưa `request_id`/`trace_id` vào structured payload; index/search bằng cách phù hợp với backend chứ không gắn làm stream label một cách mù quáng.
- Kiểm labels được inject từ Pods/Namespaces, hạn chế tenant tùy ý tạo dimensions không giới hạn.
- Đặt retention theo log class: debug, app operational, security/audit.

### 10.4. Cost controls không đồng nghĩa vứt bỏ lỗi quan trọng

Một số cách giảm chi phí:

1. Loại health check access logs không mang giá trị theo policy, nhưng vẫn giữ tỷ lệ lỗi/latency dưới dạng metrics.
2. Sampling logs ở mức DEBUG/INFO có kiểm soát; luôn biết sampling có thể bỏ event hiếm.
3. Rate-limit log spam ở app/gateway, không chỉ ở collector sau khi node disk đã bị ghi.
4. Gửi metrics counters/histograms thay vì log một event cho mỗi tick nội bộ.
5. Chuyển retention tiers theo loại logs và yêu cầu incident response.
6. Chuẩn hóa structured fields để tránh index dữ liệu trùng/không cần thiết.

**Không dùng sampling tùy ý cho security audit hoặc dữ liệu phải bảo toàn theo compliance**. Việc drop dữ liệu phải có owner, yêu cầu và đánh giá tác động điều tra.

## 11. Bảo mật dữ liệu log và quyền truy cập

### 11.1. Logs là dữ liệu nhạy cảm

App logs có thể chứa:

- Session cookies, Authorization headers, API keys, refresh tokens.
- Dữ liệu khách hàng, địa chỉ, email, mã định danh cá nhân hoặc business context.
- SQL query parameters, payment metadata, internal URLs.
- Stack traces, environment variables, command-line arguments và đường dẫn hệ thống.
- Secret values do developer vô tình in ra khi debug.

Vì vậy không có chuyện “chỉ là log, ai cũng đọc được”. Quyền đọc `pods/log` và quyền truy cập backend có thể là **quyền đọc dữ liệu nhạy cảm**, phải gắn với data classification và tenant boundaries.

### 11.2. Bảo vệ từ nguồn

Ưu tiên **không log secrets ngay từ đầu**:

~~~python
# Ví dụ minh họa redaction, không phải một framework security hoàn chỉnh.
SENSITIVE_KEYS = {"password", "authorization", "api_key", "token"}

def safe_fields(fields):
    return {
        k: ("[REDACTED]" if k.lower() in SENSITIVE_KEYS else v)
        for k, v in fields.items()
    }
~~~

Đây chỉ là ví dụ allow/deny key đơn giản: secrets có thể nằm trong nested JSON, free-text messages, headers có tên khác hoặc được encode. Production nên dùng **logging schema allowlist**, không log raw request/response bodies trừ khi bắt buộc, và có tests/secret scanning policy phù hợp.

### 11.3. Collector redaction là lớp bổ sung, không phải bảo đảm cuối

Nếu agent đọc raw Secret trong node log file rồi redact trước khi gửi, dữ liệu nhạy cảm **đã từng tồn tại ở node**. Nếu pipeline debug/error logs lại ghi raw original payload, dữ liệu vẫn có thể lộ. Redaction ở collector/backend giúp giảm phát tán nhưng không thay bảo vệ nguồn.

Khi redaction gặp lỗi parse hoặc field lạ, cần có fallback policy an toàn: giữ record ở vùng cách ly được bảo vệ, xóa trường nguy hiểm hoặc drop theo classification/incident policy, chứ không tự gửi mọi raw bytes sang tenant dashboard.

### 11.4. Node collector là tài khoản đọc logs của nhiều Pods

Một collector có quyền đọc `/var/log` trên node có thể xem dữ liệu **nhiều namespaces/tenants**. RBAC của `pods/log` đối với người dùng không tự hạn chế quyền hostPath của collector. Vì vậy:

- Chạy agents do platform sở hữu, không cho tenant tự cài agent hostPath tùy ý.
- Bảo vệ kubelet/node filesystem access; tránh collector privileged nếu không bắt buộc.
- Tách credentials output theo cluster/tenant/security domain.
- Enforce egress chỉ tới approved logging gateways/backends.
- Dùng mTLS/TLS và secrets/identity rotation cho agent.
- Kiểm backend multi-tenant routing, không tin tenant labels do app tự khai báo.
- Cập nhật agent image/plugins và đánh giá supply chain.

### 11.5. Kubernetes RBAC và backend authorization là hai lớp

~~~text
User → kubectl logs
  Kubernetes authn/RBAC cho pods/log

User → Logging dashboard
  Logging backend authn/authz/tenant IAM/RLS/index permissions

Collector → Kubernetes API metadata
  ServiceAccount + narrow Kubernetes RBAC

Collector → Log backend
  TLS + backend credential/IAM + write-only scope khi có thể
~~~

**Không tự đồng bộ “người có quyền get pods thì được xem mọi log trong backend”**. Backend có thể cần chính sách khác cho các log có PII/audit. Một namespace application team không nên truy vấn audit logs của toàn cluster nếu không có lý do và approval.

### 11.6. TLS và storage encryption

Collector nên dùng kết nối mã hóa và xác minh server identity khi gửi logs; backend storage nên đáp ứng mã hóa at rest và key management theo policy. Không dùng `insecure_skip_verify` hoặc HTTP không mã hóa để “chữa lỗi ingestion” production. Khi TLS lỗi, kiểm CA chain, SAN/hostname, clock, certificate rotation và proxy paths.

### 11.7. Log injection và terminal escape

Nếu app in trực tiếp chuỗi do người dùng cung cấp (newline, ANSI escape codes, JSON control chars), logs có thể bị **giả dòng** hoặc gây hiển thị khó hiểu trong terminal/dashboards. Structured JSON serialization, escaping, schema validation và safe rendering giúp giảm rủi ro. Không ghép raw user input thành log prefix kiểu `2026-11-29 ERROR admin...` để đánh lừa người đọc.

### 11.8. Retention, delete request và pháp lý

Vòng đời log có thể chịu chính sách nội bộ, dữ liệu cá nhân hoặc yêu cầu compliance tùy lĩnh vực/vùng pháp lý. Phải xác định owner, dữ liệu nào được thu, nơi lưu, thời gian giữ, quyền xem/export/delete, legal holds và khả năng audit. Không tự đưa ra một con số retention “chuẩn Kubernetes”: Kubernetes không quy định retention của backend logging bên ngoài.

## 12. Lab an toàn: quan sát stdout, stderr và hai containers trong một Pod

Lab chỉ tạo **namespace `container-log-lab`** và một Pod hai containers chạy lệnh vô hại; tổng số messages có giới hạn. Không tạo bão log, không chỉnh kubelet rotation, không SSH vào production node, không log tokens/Secret values và **không cần quyền truy cập hostPath**.

### 12.1. Mục tiêu kiểm chứng

Sau lab, người học quan sát được:

1. Container `app` ghi các structured events ra **stdout** và **stderr**.
2. `kubectl logs` có thể hiển thị cả hai streams trong output thông thường, nhưng **không nhất thiết hiển thị nhãn stdout/stderr** như CRI raw record.
3. Pod có hai containers; muốn đọc log đúng container nên dùng `-c app` hoặc `-c helper`.
4. `--tail`, `--timestamps`, `--since` và `-f` thay đổi cách truy xuất/hiển thị logs.
5. `kubectl logs --previous` **không phù hợp** nếu container chưa có previous terminated instance.
6. Local logs khác với centralized backend: backend chỉ có data nếu logging pipeline của cluster đã được cài và ingest.
7. Kubernetes Events/Pod conditions là nguồn bổ sung, không phải application stdout.

### 12.2. Preflight và quyền

~~~bash
kubectl config current-context
kubectl auth whoami
kubectl auth can-i create namespaces
kubectl auth can-i create pods -n container-log-lab
kubectl auth can-i get pods/log -n container-log-lab
kubectl get namespace container-log-lab
~~~

**Chỉ tiếp tục trên cluster thử nghiệm được phê duyệt.** Nếu namespace đã tồn tại hoặc chứa workloads của người khác, không ghi đè/xóa; dùng namespace mới theo quy trình và thay mọi references. Nếu không có quyền tạo namespace, nhờ platform cung cấp namespace lab.

Quyền `get pods/log` có thể cần để xem container logs; không xin cluster-admin hoặc dùng kubeconfig chung chỉ để xem logs.

### 12.3. Tạo namespace với Pod Security Restricted khi được phép

~~~bash
kubectl create namespace container-log-lab

# Chỉ gắn nhãn vào namespace lab do bạn quản lý.
kubectl label namespace container-log-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace container-log-lab --show-labels
~~~

Không sửa PSA labels ở namespaces dùng chung. Nếu cluster không sử dụng Pod Security Admission, lệnh label có thể không bảo đảm enforce; vẫn giữ cấu hình Pod hardening trong manifest. Nếu policy của provider khác, đọc thông báo chính xác thay vì vô hiệu policy.

### 12.4. Pod có app ghi JSON trên stdout và stderr

Lưu `log-stream-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: stream-demo
  namespace: container-log-lab
  labels:
    app: stream-demo
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["sh", "-c"]
      args:
        - |
          i=1
          while [ "$i" -le 6 ]; do
            printf '{"level":"INFO","event":"sample_tick","component":"app","seq":%s}\n' "$i"
            printf '{"level":"WARN","event":"expected_demo_warning","component":"app","seq":%s}\n' "$i" >&2
            i=$((i+1))
            sleep 2
          done
          sleep 1200
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 50m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
    - name: helper
      image: docker.io/library/busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["sh", "-c"]
      args:
        - |
          echo '{"level":"INFO","event":"helper_started","component":"helper"}'
          sleep 1200
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 50m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

**Điểm kiểm soát:**

- Không có `hostPath`, privileged container hoặc cloud credentials.
- `automountServiceAccountToken: false` vì app không gọi Kubernetes API.
- Hai containers chỉ in **13 events JSON vô hại** (12 events của app, 1 event helper), rồi sleep để người học quan sát.
- Không có loop vô hạn ghi log: sau sáu vòng, cả hai processes chỉ sleep. Giới hạn CPU/memory nhỏ tránh gây tải đáng kể.
- Các `securityContext` fields nhằm tương thích PSS Restricted cho Linux workloads trong các phiên bản phù hợp; admission policy của cluster có thể có yêu cầu khác.
- Images/tags chỉ mang tính học tập; production nên dùng approved registry, pin digest/provenance và security scanning.

### 12.5. Server-side dry-run rồi tạo

~~~bash
kubectl apply --dry-run=server -f log-stream-demo.yaml
kubectl apply -f log-stream-demo.yaml

kubectl -n container-log-lab get pod stream-demo -o wide
kubectl -n container-log-lab wait \
  --for=condition=Ready pod/stream-demo --timeout=180s
~~~

Nếu dry-run hoặc Pod creation bị admission/RBAC deny, **dừng** và xem message; đừng tăng quyền hoặc bật privileged để “cho chạy”. Nếu Pod Pending, kiểm node capacity, image pull, policy và Events. Lab không cần Service hoặc inbound network.

### 12.6. Đọc log đúng container và đúng giới hạn

~~~bash
# Container app có cả JSON INFO (stdout) và WARN (stderr).
kubectl -n container-log-lab logs pod/stream-demo -c app \
  --timestamps=true --tail=30

# Container helper có một event riêng:
kubectl -n container-log-lab logs pod/stream-demo -c helper \
  --timestamps=true

# Quan sát nhiều containers kèm prefix:
kubectl -n container-log-lab logs pod/stream-demo \
  --all-containers=true --prefix=true --tail=20

# Lọc khoảng thời gian tương đối:
kubectl -n container-log-lab logs pod/stream-demo -c app \
  --since=5m --tail=30
~~~

Ví dụ vài dòng có thể xuất hiện:

~~~text
2026-11-29T...Z {"level":"INFO","event":"sample_tick","component":"app","seq":1}
2026-11-29T...Z {"level":"WARN","event":"expected_demo_warning","component":"app","seq":1}
~~~

Thời gian chính xác, thứ tự xen kẽ stdout/stderr và format prefix phụ thuộc runtime/kubectl. **Đừng kỳ vọng log hiển thị raw `stdout F`/`stderr F`**: `kubectl logs` thường phục vụ payload/timestamps thay vì raw CRI file format. Nếu muốn xem stream tag trong central logs, collector phải giữ/enrich thông tin ấy.

### 12.7. Theo dõi live

Pod ghi 12 app events trong khoảng 12 giây đầu; để thấy `-f` liên tục, nên mở lệnh **ngay sau khi tạo Pod**:

~~~bash
kubectl -n container-log-lab logs pod/stream-demo -c app \
  --follow --tail=10 --timestamps=true
~~~

Nếu tất cả events đã ghi xong trước khi bắt đầu follow, `-f` sẽ chờ mà không có logs mới, vì command đã chuyển sang `sleep 1200`. Đây là behavior đúng, **không phải pipeline hỏng**. Dừng bằng Ctrl+C; đừng thay script thành loop ghi vô hạn để có dữ liệu liên tục.

### 12.8. Quan sát Pod spec, Events và container states

~~~bash
kubectl -n container-log-lab describe pod stream-demo
kubectl -n container-log-lab get pod stream-demo \
  -o jsonpath='{.spec.nodeName}{"\n"}'
kubectl -n container-log-lab get pod stream-demo \
  -o jsonpath='{.status.containerStatuses[*].restartCount}{"\n"}'
kubectl -n container-log-lab get events --sort-by=.lastTimestamp
~~~

Tên node, restart counts và Events giúp tìm nguồn log nếu app/container không Ready. Lab không cố restart container; nếu `--previous` không có log thì đó là điều dự kiến.

### 12.9. Kiểm log tập trung nếu cluster đã có logging stack

Nếu team/platform **đã cấp quyền** truy cập dashboard backend:

1. Lọc cluster ID và namespace `container-log-lab`.
2. Lọc Pod `stream-demo` hoặc Pod UID, rồi container `app`.
3. Tìm `event=sample_tick` hoặc `event=expected_demo_warning` trong khoảng thời gian lab.
4. Kiểm số events, ingest lag, timestamp và metadata. Chú ý JSON parser có thể giữ payload nguyên chuỗi hoặc tách các fields khác nhau tùy pipeline.
5. Nếu thiếu, kiểm agent coverage trên node được scheduler chọn, input path, buffer và backend ingestion. **Không cài thêm collector trùng khi platform đã có agent**.

**Nếu cluster không có centralized logging, việc không thấy log trong dashboard là bình thường.** Lab vẫn hoàn thành mục tiêu stdout/stderr và `kubectl logs`. Đừng tạo tài khoản cloud logging hoặc gửi dữ liệu tới endpoint bên ngoài ngoài phạm vi được phê duyệt.

### 12.10. Không tạo log flood hoặc sửa node rotation để học

Lab **không thử**:

- Ghi log vô hạn để đầy filesystem và gây `DiskPressure`.
- Đổi kubelet `containerLogMaxSize`/`containerLogMaxFiles` trên node.
- SSH vào node production, đọc `/var/log/pods` của tenant khác.
- Mount hostPath `/var/log` trong Pod ứng dụng.
- In Secret, bearer token hoặc dữ liệu khách hàng để “test redaction”.
- Xóa collector DaemonSet/namespace logging chung.

Các tình huống rotation/backpressure/incident cần được **mô phỏng trong môi trường cô lập với data giả và capacity guardrails** do platform owner quản lý, không phải bài lab thường ngày trên shared cluster.

### 12.11. Cleanup

~~~bash
kubectl -n container-log-lab get pods
kubectl delete namespace container-log-lab
~~~

**Chỉ xóa nếu namespace do bạn tạo riêng và không chứa tài nguyên của người khác.** Xóa Pod/namespace có thể khiến local logs biến mất; nếu backend đã ingest, dữ liệu đó có thể còn theo retention policy. Hãy làm việc với log retention owner nếu môi trường yêu cầu xóa dữ liệu test trong backend.

## 13. Chẩn đoán theo đường log: nguồn → file → agent → backend → query

### 13.1. Quy trình phân tầng

~~~text
1. App có phát event ra stdout/stderr không?
   │
   ├─ Không → Kiểm app logging config, buffering/flush, error handling.
   └─ Có
       ↓
2. Container đang chạy đúng Pod/container instance không?
   │
   ├─ Không → Chọn đúng -n/-c, restart status, --previous nếu còn.
   └─ Có
       ↓
3. Kubelet có phục vụ log trong kubectl logs không?
   │
   ├─ Không → Kubelet/node health, log file rotation/path, Pod lifecycle, RBAC.
   └─ Có
       ↓
4. Log agent có chạy trên đúng node và đọc nguồn không?
   │
   ├─ Không → DaemonSet coverage, mounts, symlinks, parser, checkpoints.
   └─ Có
       ↓
5. Agent có gửi thành công tới backend không?
   │
   ├─ Không → Network, TLS, auth, 429/5xx, retry/buffer, backpressure.
   └─ Có
       ↓
6. Backend query có đúng cluster/tenant/time/labels không?
   │
   ├─ Không → Ingest timestamp, parser, index/retention/authorization.
   └─ Có → Kiểm event completeness/dedup, alert rules và SLO.
~~~

### 13.2. Nhóm lệnh read-only cho application/Pod

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get pods -o wide
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> logs pod/<POD_NAME> -c <CONTAINER> \
  --timestamps=true --tail=100
kubectl -n <NAMESPACE> logs pod/<POD_NAME> -c <CONTAINER> \
  --previous --tail=100
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl auth can-i get pods/log -n <NAMESPACE>
~~~

Nếu lệnh `--previous` trả lỗi vì không có container instance trước, chuyển sang log hiện tại và container state; không cần cố gắng restart Pod trên production để tạo dữ liệu “previous”.

### 13.3. Khi kubectl logs có data nhưng backend không có

Điều này khoanh vùng khá tốt: app→CRI→kubelet vẫn hoạt động đủ để đọc log hiện tại. Tiếp tục kiểm:

- DaemonSet/logging agent **đang chạy trên node chứa Pod**?
- Container log path/symlink target có được mount read-only hợp lệ?
- Input glob/parser CRI có khớp runtime log format không?
- Agent có đang filter namespace/container hoặc drop INFO/WARN messages?
- Agent queue có đầy, output có lỗi TLS/credential, egress NetworkPolicy bị chặn?
- Backend retention/index/tenant query có đúng?
- Event time có nằm ngoài query range do clock skew/parse không?

Không sửa app logging bằng cách ghi thêm vào file hoặc bật DEBUG toàn cluster khi vấn đề ở collector/backend.

### 13.4. Khi backend có data nhưng kubectl logs không có

Có thể logs đã được ship từ trước nhưng **node file rotated hoặc Pod đã bị xóa**. Backend vẫn giữ theo retention. Điều đó không có nghĩa dữ liệu backend sai. Kiểm:

- Query range và Pod UID/container ID thay vì chỉ tên Deployment.
- Pod đã được rollout/recreated với UID khác chưa?
- Kubelet chỉ còn latest log file hoặc previous instance đã bị cleanup?
- Bạn có đang chọn đúng container và namespace?
- Backend có duplicates hoặc event time khác với node time không?

### 13.5. Kubelet/container runtime logging lỗi

Với platform owner và quyền node phù hợp, kiểm node conditions, runtime health, kubelet journal, log path/disk/inodes và rotation status. Trên managed cluster, dùng node diagnostic/managed logging support thay vì tự SSH nếu không được phép.

**Không xóa bừa `/var/log/pods` hoặc `/var/log/containers` để giải phóng disk**: có thể làm mất bằng chứng, khiến kubelet/collector offsets sai và không giải quyết nguyên nhân log flood. Hãy dùng log rotation/cleanup theo platform runbook.

### 13.6. Khi có `DiskPressure` và node evictions

~~~bash
kubectl get nodes
kubectl describe node <NODE_NAME>
kubectl -n <NAMESPACE> get pods -o wide
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Node `DiskPressure` có thể do image layers, writable container filesystems, local logs, `emptyDir`, agent buffers hoặc files của host services. Dùng node metrics/filesystem accounting/OS logs được phê duyệt để định vị; không suy tất cả disk dùng là CRI logs.

Các phương án xử lý:

1. Nếu log flood từ app, giảm log volume ở source và/hoặc điều chỉnh traffic/debug level theo owner.
2. Nếu agent backlog, sửa backend/network/retry policy và bounded buffers.
3. Nếu rotation không hoạt động, kiểm kubelet/runtime log rotation configuration, disk/inodes và permissions.
4. Dự trù node disk capacity, cleanup images/containers, log retention và ephemeral-storage resource limits.
5. Với node không tin cậy hoặc data integrity issues, isolate/reprovision theo runbook, giữ evidence cần thiết trước cleanup.

Không tăng dung lượng node như giải pháp duy nhất nếu log flood tăng theo số lượng Pods và chưa có admission/log volume limits.

## 14. Quản trị log node: journald, filesystem, rotation và khả năng quan sát

### 14.1. Không dùng một retention policy cho tất cả các nguồn

Trên Linux node, tối thiểu cần phân biệt:

| Nguồn | Cơ chế lưu phổ biến | Ai sở hữu rotation/retention? |
| --- | --- | --- |
| App stdout/stderr qua CRI | Container log files dưới Pod log directory | Kubelet/CRI runtime theo config |
| Kubelet daemon log | systemd-journald hoặc service logging | Node OS/service manager config |
| Container runtime daemon log | journald/OS service logging | Node OS/runtime owner |
| Kernel/system diagnostics | journald/kernel ring buffer/syslog | Node OS logging policy |
| CSI/CNI DaemonSet container stdout | CRI Pod log files | Kubelet và collector |
| Ứng dụng ghi file trong PVC | Application/sidecar file rotation | App/storage team; không tự do kubelet rotate |
| Logging agent buffer | Memory/disk/queue riêng | Logging platform owner |
| Central backend | Object/index storage lifecycle | Observability/data governance owner |

Nếu operator tăng `containerLogMaxFiles` nhưng chính `journald` đang ăn đầy node disk, thay đổi đó không chữa root cause; thậm chí có thể làm local storage pressure lớn hơn. Nếu app ghi file vào PVC, kubelet CRI log rotation không chạm tới file đó.

### 14.2. Journald có retention/rate limit riêng

Trên nodes dùng systemd-journald, cấu hình journal storage có các lựa chọn về dung lượng và rate limiting. Ví dụ **khái niệm**, không phải cấu hình production áp dụng trực tiếp:

~~~ini
# journald.conf fragment GIẢ LẬP, không áp trực tiếp lên node.
[Journal]
SystemMaxUse=1G
RuntimeMaxUse=200M
RateLimitIntervalSec=30s
RateLimitBurst=10000
~~~

Ý nghĩa khái quát:

- `SystemMaxUse` ràng buộc dung lượng persistent journal theo khả năng cấu hình.
- `RuntimeMaxUse` ràng buộc volatile/runtime journal use.
- `RateLimitIntervalSec`/`RateLimitBurst` có thể làm journald **rate-limit/drop** một phần messages khi tốc độ quá cao, tùy tính năng/version.

Các defaults, unit settings và `Storage` mode phụ thuộc OS image/distribution. **Không đặt giá trị này trên production node bằng tài liệu học**: cần owner kiểm disk layout, journald semantics và incident retention requirements.

### 14.3. OS logrotate không phải công cụ mặc định để rotate CRI files

Một số host files trong `/var/log` được quản lý bởi **logrotate** hoặc dịch vụ logging riêng. Không cấu hình logrotate tác động đồng thời lên các CRI files mà kubelet quản lý nếu chưa có thiết kế rõ ràng: hai controllers rotate cùng file có thể tạo lỗi offset, missing logs hoặc khó debug.

Khi filesystem đầy, platform cần phân loại file thuộc:

~~~text
CRI container logs  → kubelet/CRI lifecycle
Journald             → journald storage/rate/rotation
Application file     → app/sidecar/agent riêng
Collector buffers    → collector-specific retention/limits
Other host logs      → system tools/logrotate theo policy
~~~

### 14.4. Tính disk budget cho rotation window

Giả sử node chạy **40 containers** có tốc độ ghi trung bình 25 KiB/s mỗi container trong một incident:

~~~text
Aggregate write rate:
  40 × 25 KiB/s = 1000 KiB/s ≈ 0.977 MiB/s

Trong 10 phút:
  1000 KiB/s × 600 s = 600000 KiB ≈ 586 MiB

Trong 1 giờ:
  1000 KiB/s × 3600 s = 3600000 KiB ≈ 3.43 GiB
~~~

Đây là **ước lượng chưa tính** rotated segments, write amplification, journald/system logs, images, writable layers, collector disk buffers và compression. Nếu backend outage 1 giờ và agent cần giữ tất cả records local, node cần đủ buffer/window theo throughput lớn nhất dự kiến. Nếu kubelet rotation giữ ít hơn lượng sinh ra trong outage, collector có thể mất messages trước khi chúng được ship.

### 14.5. Node file-system isolation và monitoring

Node thường có những filesystem/signals mà kubelet theo dõi như `nodefs`, `imagefs` và tùy runtime layout một số filesystem dành cho container layers. Node log paths và storage placement ảnh hưởng eviction/garbage collection. Layout thực tế có thể khác:

- Root filesystem và image filesystem có thể chung hoặc tách.
- Container logs có thể nằm cùng filesystem với kubelet root dir hoặc được cấu hình path khác.
- Collector disk buffering có thể nằm trên rootfs, hostPath, emptyDir hoặc volume riêng.
- OS journal có thể persistent ở `/var/log/journal` hoặc volatile theo cấu hình.

**Không suy từ một dòng “disk 80%” rằng tất cả volumes hoặc logs đều cùng filesystem.** Khi điều tra, cần mapping mountpoints/usage cùng node signals; chỉ node owner mới thao tác trên host filesystem.

### 14.6. Bảo vệ logs của multi-tenant nodes

Một node chứa Pods từ nhiều namespaces; nếu ai có host filesystem access vào CRI logs hoặc journald, họ có thể xem logs của nhiều workloads dù Kubernetes RBAC không cho `pods/log` ở các namespaces đó. Vì thế:

1. Hạn chế SSH/root/node-admin access.
2. Không cấp hostPath log dirs cho untrusted Pods.
3. Bảo vệ logging DaemonSet bằng platform-owned identity, image policy và node security hardening.
4. Tách tenants ở logging backend bằng namespace/cluster metadata được xác minh.
5. Nếu yêu cầu compliance isolation mạnh, cân nhắc dedicated nodes/clusters thay vì chỉ dựa vào backend label filtering.

### 14.7. Node-level health indicators

| Chỉ số/sự kiện | Diễn giải |
| --- | --- |
| Node condition `DiskPressure` | Node storage/inode pressure, không nhất thiết do app logs |
| Local filesystem used/free/inodes | Dung lượng của filesystem chứa container logs/journal/buffers |
| Kubelet log rotation failures | Khả năng local log lifecycle bị lỗi |
| Collector source read lag | Agent chưa theo kịp tốc độ ghi files |
| Collector buffer bytes / dropped records | Nguy cơ mất dữ liệu hoặc node disk pressure |
| Backend 429/503, retry count | Ingestion bottleneck |
| Events `Evicted`/`NodeHasDiskPressure` | Ảnh hưởng availability của Pods |
| Journal rate-limit/drop counters | Logs host services có thể bị mất |
| Node replacement rate | Local history có nguy cơ biến mất |

## 15. Bảng troubleshooting log container và node

| Triệu chứng | Nguyên nhân có thể | Hướng xác minh và xử lý |
| --- | --- | --- |
| `kubectl logs` báo `Forbidden` | Thiếu quyền `pods/log` hoặc authn/authz khác | `kubectl auth can-i get pods/log -n ...`; xin RoleBinding được duyệt |
| `kubectl logs` trả `container not found` | Sai container name hoặc Pod lifecycle đã đổi | `kubectl get pod -o yaml`, `containerStatuses` |
| `kubectl logs` trống nhưng app hoạt động | App ghi file, buffering không flush, sai container hoặc chưa phát log | App logging config, stdout/stderr, chọn `-c` đúng |
| `kubectl logs --previous` lỗi | Không có terminated previous instance hoặc logs đã mất | Restart count, Pod status; dùng central logs khi có |
| Logs biến mất sau rollout | Pod/container ID đã đổi, old Pod cleanup | Query backend bằng Pod UID/owner + time range |
| Chỉ thấy đoạn cuối của logs | Kubelet rotation/active file limitation | Check `containerLogMaxSize`, log write rate, collector ingestion |
| JSON parsing lỗi trong backend | Chưa strip CRI wrapper hoặc app JSON không hợp lệ | CRI parser, payload schema, bad-record metrics |
| Stacktrace bị chia thành nhiều records | Multiline/partial parsing chưa cấu hình | CRI `P/F` reassembly + multiline app rules |
| Một event bị ghi hai lần | Hai agents/input globs, checkpoint retry hoặc app dual shipping | Inspect source paths, output routes, agent restarts |
| Backend không có Pod logs mới | Agent down/node không covered, network/TLS/backend lỗi | DaemonSet coverage, input offset, queue/retry/429 |
| Có log app nhưng thiếu logs của kubelet | Node host journal không được thu | Node system log pipeline, journald collector support |
| Backend logs thiếu một node | DaemonSet bị taint/selector/OS chặn | Node list vs agent Pods, tolerations/OS architecture |
| Agent báo file not found từ symlink | HostPath mount không chứa symlink target, rotation đổi path | Mount paths, symlink resolution, file identity |
| Collector đọc nhưng không gửi | Wrong credentials, TLS CA, NetworkPolicy, DNS, backend rate limit | Output exporter metrics, TLS/egress config |
| Events có `FailedScheduling` nhưng app logs không có | Pod chưa start container | Xem scheduler Events, không đợi stdout |
| Pod `ImagePullBackOff` không có app logs | Container chưa được start | Image pull events, registry authentication |
| Pod `OOMKilled` và logs cuối bị thiếu | Process chết trước flush, log buffering, collector lag | `--previous`, container status, central logs |
| Node `DiskPressure` | CRI logs, journald, images, emptyDir, buffers, inodes | Node filesystem metrics, kubelet Events, per-source budgets |
| Collector buffer đầy | Backend outage hoặc throughput không đủ | Ingest QPS/bytes, retry, buffer tuning, source rate |
| Timestamps lệch hoặc query không ra | Clock skew, parser event time vs ingest time | Timestamps cả 3 lớp, UTC/NTP, query range |
| Logs hiện ở tenant sai | Metadata enrichment/routing lỗi hoặc tenant label spoof | Pod UID, cluster identity, trusted metadata, backend ACL |
| Log message có token/PII | App log sai hoặc pipeline không redact | Incident response, credential revoke/rotation, data governance |
| Host journald logs bị mất | Journal rotation/rate limit/reboot/volatile storage | Journald config, capacity/rate metrics, central shipping |
| Managed API server logs không tìm được | Provider giới hạn control plane logging | Cloud logging/diagnostic settings, provider docs |
| Thay log level INFO→DEBUG gây spike chi phí | High-volume output + ingest/index amplification | Log volume, quota/cost alert, release control |

### 15.1. Phân biệt app “chưa chạy” với app “không ghi log”

Một Pod `Pending` do không schedule, image pull thất bại hoặc volume mount lỗi thường **chưa có process ghi stdout/stderr**. `kubectl logs` có thể không có dữ liệu và đó là điều bình thường. Hãy xem Pod Events và container states, không vội sửa logging agent.

### 15.2. Phân biệt lỗi logging pipeline với query sai

Backend có thể đã ingest nhưng dashboard đang lọc:

- Sai cluster/project/tenant.
- Namespace alias cũ, Pod name cũ hoặc owner label đổi.
- Time range quá hẹp hoặc timezone lệch.
- Severity filter chỉ hiện ERROR trong khi app ghi INFO.
- Parser không tách `event`/`request_id` như dự kiến.
- Retention/index lifecycle đã chuyển dữ liệu sang cold/archive tier.

Hãy query bằng **Pod UID + broad time window + nguyên văn marker vô hại** trước khi kết luận agent mất log.

### 15.3. Khi cần node logs, không tự mở host access quá rộng

Ứng dụng user có quyền `get pods/log` **không nhất thiết có quyền SSH node/journalctl**. Khi nguyên nhân nằm ở kubelet/runtime, gửi ticket cho platform owner với Pod namespace/name/UID/node, thời điểm, Events và error message đã redact; không đề xuất mount `/var/log` vào app Pod hoặc cấp `privileged` để debug.

### 15.4. Khi app logs có nhiều dữ liệu hơn yêu cầu

Kích hoạt log level DEBUG toàn bộ cluster để chữa một incident nhỏ có thể làm bão log, tăng disk usage, tăng cost và thậm chí khiến lỗi observability nghiêm trọng hơn. Chỉ nâng verbosity theo service/Pod với **time-bound config**, giới hạn size và người phê duyệt. Sau incident, trả về mức logging thông thường và xác minh volume/retention.

## 16. Sáu tình huống thực tế

### 16.1. Case study: CrashLoopBackOff và `--previous`

**Bối cảnh:** Deployment `checkout-api` có Pod restart liên tục. Developer chỉ xem `kubectl logs` của container hiện tại, thấy một vài dòng startup và không thấy stacktrace trước khi crash.

**Điều tra:**

~~~bash
kubectl -n checkout get pod <POD_NAME> \
  -o jsonpath='{.status.containerStatuses[*].restartCount}{"\n"}'
kubectl -n checkout logs pod/<POD_NAME> -c api \
  --previous --tail=100 --timestamps=true
kubectl -n checkout describe pod <POD_NAME>
~~~

Nếu kubelet còn previous instance log, `--previous` có thể cho exception trước restart. Nếu Pod đã được rollout/recreated hoặc log cũ bị cleanup, cần central backend. **Không có bảo đảm rằng tất cả 15 lần restart đều đọc được từ kubelet**.

**Bài học:** log của instance hiện tại, previous instance và lịch sử tập trung là ba phạm vi truy xuất khác nhau.

### 16.2. Case study: Node DiskPressure từ log flood

**Bối cảnh:** service tăng logging lên DEBUG trong một đợt test trên cluster shared. Hàng chục Pods in một event cho mỗi request/đối tượng, tốc độ ghi tăng mạnh. Node còn CPU/RAM nhưng báo `DiskPressure`; một số Pods bị evict.

**Hướng điều tra:**

1. Kiểm thời điểm thay đổi log level và bytes/s của service.
2. Xem node disk/inode pressure, container log file volumes, journald và collector buffer.
3. Kiểm kubelet rotation settings và agent source lag, backend ingestion errors.
4. Giảm spam ở app theo change process, đảm bảo không làm mất logs security-critical.
5. Cân nhắc capacity/retention/quotas và alert sớm.

**Không làm:** chạy command xóa recursive `/var/log/pods` hoặc dừng toàn bộ logging agents trên production. Nó có thể mất bằng chứng và gây sai lệch checkpoint.

**Bài học:** stdout logs tiêu thụ **node ephemeral storage**, không “miễn phí” vì app không tạo file.

### 16.3. Case study: Mỗi event xuất hiện hai lần trong backend

**Bối cảnh:** sau khi cài thêm OpenTelemetry Collector, dashboard thấy mỗi log event từ một Pod xuất hiện hai bản sao. Kubelet/kubectl logs vẫn chỉ hiện một.

**Kiểm nguồn:**

~~~text
Log event trong file CRI: 1 lần
Collector A đọc /var/log/containers: 1 record
Collector B đọc /var/log/pods:       1 record
Backend:                            2 records
~~~

Hoặc chỉ có một collector nhưng retry sau ACK timeout, tạo duplicate. Phải đối chiếu metadata agent/source offset/ingest timestamps để xác định; không mặc định tất cả duplicate đều do đọc hai paths.

**Giải pháp:** chọn một ownership input/output path cho mỗi source, dedup có policy khi cần, checkpoint bền và kiểm khả năng retry. **Bài học:** không cài logging agents trùng trên cùng source mà chưa có kế hoạch routing/dedup.

### 16.4. Case study: Missing logs trong managed Kubernetes

**Bối cảnh:** team có quyền xem Pods trong namespace ứng dụng và chạy `kubectl logs` bình thường, nhưng không tìm được log của API server khi điều tra sự cố webhook.

**Nguyên nhân có thể:** managed control plane không expose component logs như Pods mà người dùng có thể xem, hoặc diagnostic control-plane logging chưa được bật/không có quyền query theo provider IAM.

**Quy trình:**

- Phân biệt app logs với API server/controller/audit logs.
- Kiểm provider logging settings, permissions, retention và chi phí.
- Kết hợp Kubernetes audit/Events từ những nguồn được cấp, không tự tìm đường truy cập etcd/control-plane nodes.
- Với cluster tự quản, kiểm static Pods và host service logs theo owner.

**Bài học:** `kubectl logs -n kube-system` không tự là “toàn bộ logs của control plane”.

### 16.5. Case study: Token bị in vào application logs

**Bối cảnh:** developer thêm debug để in request headers, trong đó có `Authorization: Bearer ...`. Log agent đã gửi dữ liệu tới một backend mà nhiều người có quyền query.

**Phản ứng phù hợp:**

1. Dừng việc ghi headers/credentials qua deploy/config thay đổi an toàn.
2. Xác định phạm vi token, audience, expiry, RBAC/IAM và thời điểm lộ.
3. Revoke/rotate credentials theo owner và xem audit truy cập có dấu hiệu lạm dụng.
4. Kiểm nơi dữ liệu đã đi qua: node file, collector buffer, broker, backend, dashboard exports, tickets.
5. Thực hiện cleanup theo data retention/incident response, không giả định xóa một dashboard record đã xóa mọi copies.
6. Thêm schema allowlist/redaction tests ở nguồn và pipeline.

**Bài học:** log là **đường exfiltration vô tình**; backend RBAC/retention/exports cũng là ranh giới bảo mật.

### 16.6. Case study: Backend downtime làm mất một giờ log dù Pod Running

**Bối cảnh:** backend logging unavailable 90 phút. Agent trên node tiếp tục đọc/queue logs nhưng disk buffer chỉ giữ đủ khoảng 20 phút. Kubelet rotation xóa segments cũ trong khi agent chưa gửi được.

**Quan sát:** `kubectl logs` có thể vẫn cho vài dòng gần đây; backend thiếu khoảng thời gian outage hoặc sau recovery thấy một số duplicates do retry.

**Phương án:**

- Đánh giá ingest backlog, write rate, queue bound và node disk budget.
- Tăng pipeline capacity hoặc giảm log volume ở nguồn theo policy, không chỉ tăng retry vô hạn.
- Xem external durable queue cho logs thật sự cần, và phân biệt operational logging với audit event delivery.
- Theo dõi lost-record metrics, ingest delay, recovery time và source-to-sink canary.
- Khai báo residual loss window có thể chấp nhận; không hứa “zero loss” nếu không có thiết kế bền vững.

**Bài học:** logs cần được đưa **ra khỏi node trước khi rotate/cleanup**; retry không cứu được dữ liệu đã biến mất khỏi mọi buffer.

## 17. Runbook thiết kế và vận hành log tập trung an toàn

### Bước 1 — Phân loại nguồn log và mục đích

Lập inventory:

~~~text
App stdout/stderr:     API, worker, Job/CronJob, sidecar
Host system services:  kubelet, CRI runtime, journald/kernel
Infrastructure Pods:  CNI/CSI, DNS, monitoring controllers
Control plane:         API server, scheduler, controller manager, etcd
Security/audit:        API audit, cloud IAM events, admission policy
Business/audit events: transaction/event pipeline riêng nếu cần durability
~~~

Xác định nhu cầu debug, performance, security, compliance và tenant access cho từng nguồn. Không mặc định thu tất cả app request payloads hoặc toàn bộ journald vào chung một index công khai.

### Bước 2 — Chuẩn hóa application logging contract

Đặt chính sách ứng dụng ghi `stdout`/`stderr`, structured JSON Lines, UTC timestamps, stable event names, severity, request/trace correlation, message size limits và redaction ở nguồn. Với legacy file logging, thiết kế chuyển logs an toàn ra container streams hoặc agent file-tail với rotation rõ ràng.

### Bước 3 — Xác minh runtime/node layout

Xác định:

- Container runtime và CRI log format phiên bản đang dùng.
- Kubelet `podLogsDir`, symlinks và target paths.
- Linux/Windows node differences, managed node limitations.
- Kubelet log rotation policy, journal retention/rate limit và filesystem layout.
- Node disk/inodes capacity, imagefs/nodefs/ephemeral storage accounting.

Không dùng lệnh shell sửa node hoặc truy cập host data ngoài quyền của platform owner.

### Bước 4 — Chọn một ownership rõ cho collector input

Quyết định ai đọc CRI logs trên từng node: provider agent, platform-managed DaemonSet hoặc sidecar cho legacy source. Tránh cài hai agents tail cùng file mà không có dedup design. Kiểm symlink handling, file rotation, restarts, fingerprints/checkpoints và node coverage.

### Bước 5 — Quản lý quyền và mạng của log collector

Collector cần được coi là thành phần **đặc quyền đối với dữ liệu**:

- HostPath chỉ đọc đúng những log paths cần, không mount host root.
- Container securityContext và capabilities tối thiểu; ngoại lệ Pod Security có owner rõ.
- ServiceAccount/RBAC chỉ cho metadata resources cần; không thêm get secrets/exec.
- Egress chỉ tới approved log gateway/backend, TLS verified và credential rotation.
- Tách tenant access ở backend; không tin app-supplied labels làm proof tenant ownership.

### Bước 6 — Parse CRI và app payload chính xác

Kiểm trên mẫu logs vô hại có cả stdout/stderr, CRI full/partial, app JSON, plain text và stacktrace multiline. Đặt giới hạn message length/multiline timeout. Khi parser không hiểu, theo dõi lỗi/dropped records; không âm thầm xóa mọi dòng lỗi.

### Bước 7 — Tính capacity và failure window

Ước lượng bytes/s theo steady state và peak, log size distribution, Pod count, rotation window, node disk budget, queue buffer và backend throughput. Chọn retry/backoff và bounded buffering theo availability goal; xác định rõ **RPO dữ liệu log** chấp nhận khi node chết hoặc backend down.

### Bước 8 — Chọn backend retention, index và quyền truy vấn

Tách operational/debug vs audit/security. Đặt retention phù hợp, cold/archive nếu cần, tránh high-cardinality labels và expose PII. Kết nối backend authn/authz với IAM/SSO, kiểm sharing/export và audit access. Không đồng nhất `pods/log` RBAC với logging backend permissions.

### Bước 9 — Triển khai canary trên vài nodes/namespace

Chạy log canary có marker không nhạy cảm, so sánh:

~~~text
Expected app events → kubectl logs output
                          ↓
                     Agent input records
                          ↓
                     Backend ingest count
                          ↓
                     Query/alert visibility
~~~

Đo ingest lag, parsing errors, duplicated records và node disk effect. Thử agent restart/backend test outage **chỉ trong môi trường cô lập được phê duyệt**, không tắt logging production.

### Bước 10 — Theo dõi nguồn và điểm nghẽn

Thiết lập alerts:

| Alert | Điều kiện tham khảo, cần tune theo môi trường |
| --- | --- |
| Agent missing trên node | Node được hỗ trợ nhưng không có healthy collector Pod |
| Source lag tăng | Collector đang tụt lại so với tốc độ ghi log |
| Dropped records > 0 | Agent bỏ log do parser, buffer hoặc output errors |
| Buffer sắp đầy | Disk/memory buffer gần quota, backend chậm |
| Backend ingest errors | TLS/auth/429/5xx/retry kéo dài |
| Node DiskPressure | Node/ephemeral storage pressure |
| App log volume spike | Log level lỗi hoặc ứng dụng spam |
| Canary missing | Không có event canary end-to-end trong window đã cam kết |
| Cross-tenant query anomaly | Có truy cập vượt phạm vi dữ liệu log |
| Retention mismatch | Query không còn log trước thời gian phải giữ |

Đây là nhóm alert, không phải thresholds mặc định. Một node không có log mới vì không có workload có thể hợp lệ; đo input canary/traffic và ingestion phù hợp để tránh false alarms.

### Bước 11 — Chuẩn bị incident response

Nếu mất logs: xác định first/last known event, node/Pod UID, rotation window, collector buffers, backend errors và scope ảnh hưởng. Nếu lộ credentials: dừng log source, revoke/rotate token, xác định mọi nơi dữ liệu đã được gửi và dùng data governance process để xử lý. Nếu node full: giảm log flood/buffer pressure an toàn, không xóa host log files tùy tiện.

### Bước 12 — Rà lại mỗi lần nâng cấp

Sau khi đổi Kubernetes/kubelet/CRI version, node OS image, DaemonSet collector version, backend schema hoặc network policy:

1. Kiểm source paths, symlink resolution và CRI parser.
2. Kiểm log rotation/journald defaults và node storage filesystem.
3. Kiểm RBAC/hostPath/PSA exceptions và logging agent coverage.
4. Kiểm high-cardinality labels/fields/PII.
5. Kiểm canary end-to-end và query retention.
6. Cập nhật runbook cùng ownership, on-call, SLA/RPO và chi phí.

## 18. Câu hỏi tự kiểm tra

**1. Vì sao ứng dụng Kubernetes thường được khuyến nghị ghi log ra stdout/stderr?**  
Vì container runtime/kubelet có cơ chế nhận streams và quản lý container log files, đồng thời log agent dễ thu thập. Điều đó không tự tạo centralized logging.

**2. `stdout` và `stderr` có tự tương ứng INFO và ERROR không?**  
Không. Stream là nguồn process I/O; severity cần được ứng dụng ghi có cấu trúc hoặc parse riêng.

**3. File `/app/logs/app.log` trong container có tự xuất hiện trong `kubectl logs` không?**  
Không nếu ứng dụng không chuyển nội dung file ra container stdout/stderr hoặc không có pipeline phù hợp.

**4. `kubectl logs` có lấy logs trực tiếp từ backend Loki/Elastic không?**  
Thông thường không. Kubernetes API/kubelet phục vụ container logs từ node logging path, không tự truy vấn external backend.

**5. Trên Linux CRI nodes, `/var/log/containers` và `/var/log/pods` thường liên hệ thế nào?**  
`/var/log/containers` thường là symlinks đến log files trong `/var/log/pods`; chi tiết tùy runtime/kubelet config.

**6. Một CRI log record có những thông tin cơ bản gì?**  
Timestamp, stream stdout/stderr, full/partial flag và payload.

**7. `F` và `P` trong CRI log format là gì?**  
`F` là full log line, `P` là partial fragment cần được reassemble theo parser semantics.

**8. Stacktrace multiline luôn giống CRI partial records không?**  
Không. Stacktrace có nhiều full records riêng; multiline grouping khác reassembly của CRI partial fragments.

**9. Vì sao Pod có nhiều containers nên dùng `kubectl logs -c`?**  
Để chọn đúng container; log của sidecar có thể khác ứng dụng chính.

**10. `kubectl logs --previous` có cho xem mọi lần restart trước đây không?**  
Không. Nó chủ yếu đọc previous terminated instance còn log, không là lịch sử vô hạn.

**11. Sau khi Deployment rollout xóa Pod cũ, `kubectl logs` có chắc chắn đọc được log cũ không?**  
Không. Pod/node logs có lifecycle và cleanup; phải ingest tập trung trước để giữ lịch sử.

**12. Kubelet `containerLogMaxSize` điều khiển phần nào?**  
Ngưỡng kích thước file cho container log rotation theo kubelet config; không phải retention policy backend.

**13. Kubelet `containerLogMaxFiles` có làm `kubectl logs` hiển thị mọi rotated segment không?**  
Không mặc định. `kubectl logs` thường chỉ phục vụ latest active log file cho container instance được chọn.

**14. Pod chỉ in ra stdout, tại sao node vẫn có thể bị DiskPressure?**  
Runtime lưu stdout/stderr vào node container log files, tiêu thụ disk và inode.

**15. Ghi log ra PVC có tự giúp kubelet quản lý rotation file đó không?**  
Không. Application/PVC file logging có lifecycle/rotation riêng.

**16. Kubelet daemon logs có giống logs của một application Pod không?**  
Không. Kubelet thường là host service; Pod logs là container stream output.

**17. Kubernetes Events có phải bản sao application stdout không?**  
Không. Events mô tả sự kiện về trạng thái/điều phối và có retention/aggregation riêng.

**18. Control plane logs trong managed Kubernetes có luôn xem được bằng `kubectl logs` không?**  
Không. Provider có thể quản lý components và expose qua cloud diagnostics/logging khác.

**19. Vai trò phổ biến của logging DaemonSet là gì?**  
Chạy agent trên nodes để đọc/parse/ship logs tới central backend, enrich metadata và quản lý buffering.

**20. Tại sao log collector hostPath read-only vẫn là quyền nhạy cảm?**  
Nó có thể đọc logs của nhiều tenants trên node, gồm credentials/PII nếu app log sai.

**21. Một log agent có cần `cluster-admin` hoặc `get secrets` để enrich Pod metadata không?**  
Thông thường không. Chỉ cấp metadata resources/verbs cần theo collector cụ thể.

**22. Vì sao collector chỉ mount `/var/log/containers` đôi khi không đọc được files?**  
Symlink target có thể nằm ngoài mount, khiến agent thấy symlink nhưng không theo được đến file.

**23. Vì sao đọc cả `/var/log/containers` và `/var/log/pods` dễ tạo duplicate?**  
Hai paths có thể trỏ tới cùng physical log file; nếu hai input tail song song, một message được ingest hai lần.

**24. Khi backend unavailable, tăng retry mãi có bảo đảm zero data loss không?**  
Không. Bounded buffers và kubelet rotation/node failure có thể làm logs biến mất trước khi ship.

**25. Có thể xuất hiện duplicate logs dù collector chỉ có một instance không?**  
Có. ACK timeout/retry, checkpoint reset hoặc ingestion semantics có thể tạo duplicates.

**26. Vì sao cần log canary end-to-end?**  
Để xác minh app→node file→collector→backend→query thực sự hoạt động, không chỉ collector Pod đang Running.

**27. `trace_id` có thể giúp gì?**  
Kết nối log events thuộc cùng distributed trace/request khi tracing context được truyền đúng.

**28. Vì sao không dùng `request_id` làm backend stream label bừa bãi?**  
Cardinality rất cao có thể làm tăng index/stream count, chi phí và chậm query.

**29. Một log JSON có `timestamp` thì CRI timestamp tự dùng nó không?**  
Không. App event time và CRI recorded time có thể khác; collector/backend phải cấu hình mapping.

**30. Vì sao query theo ingest time có thể bỏ sót events?**  
Collector bị lag hoặc clock skew, event time khác ingest time; cần hiểu timestamp semantics và query range.

**31. Kubernetes RBAC `get pods` có tự cho `get pods/log` không?**  
Không. `pods/log` là subresource cần permission riêng.

**32. Quyền đọc `pods/log` có đồng nghĩa quyền xem backend dashboard của mọi tenant không?**  
Không. Backend có IAM/authz/tenant policy và data classification riêng.

**33. Nếu logs có bearer token, cách xử lý chỉ là xóa một dòng khỏi dashboard?**  
Không. Phải revoke/rotate credential, điều tra các copies/exports, kiểm audit và sửa logging ở nguồn.

**34. `journalctl -u kubelet` phù hợp chạy từ Pod ứng dụng không?**  
Không. Đây là lệnh host/node với quyền hạn phù hợp; app Pod không nên được mount host journal hoặc privileged để xem logs.

**35. Vì sao không nên bật DEBUG logging toàn cluster khi một service lỗi?**  
Nó có thể tạo log flood, tăng disk/cost, lộ dữ liệu và làm logging pipeline quá tải. Nên giới hạn scope/thời gian.

**36. `DiskPressure` có chắc do container logs không?**  
Không. Có thể do images, writable layers, `emptyDir`, journald, agent buffers hoặc inode pressure.

**37. Tại sao `readiness` của collector chưa bảo đảm dữ liệu đến backend?**  
Agent có thể không đọc đúng files, parse drop, buffer đầy, output TLS lỗi hoặc query sai tenant.

**38. Kubernetes quy định sẵn retention 90 ngày cho application logs không?**  
Không. Backend retention và data governance do platform/organization thiết kế.

**39. Xóa một Pod có luôn xóa các log events backend đã ingest không?**  
Không. Local Pod log và central storage retention là các vòng đời riêng.

**40. Nếu cần không mất business audit events, có nên dựa duy nhất vào stdout/CRI files không?**  
Không. Cần cơ chế durable audit/event pipeline phù hợp với RPO/integrity/compliance, ngoài operational logging.

## 19. Checklist cuối bài và tài liệu tham khảo

| Hạng mục kiểm tra | Kỳ vọng |
| --- | --- |
| Ứng dụng ghi log thế nào? | Stdout/stderr, structured schema/UTC, giới hạn volume |
| Container nào ghi? | Chọn đúng `namespace/pod/container` |
| Stream hay severity? | Giữ nguồn stdout/stderr, parse severity riêng |
| CRI parser? | Hỗ trợ timestamp, stream, `P/F`, partial reassembly |
| Multiline? | Có rule/time/size limits, tránh gộp nhầm events |
| Local log path? | Kiểm kubelet/runtime/OS, symlinks và `podLogsDir` |
| Kubelet rotation? | `containerLogMaxSize`, `containerLogMaxFiles` và support/version |
| Node storage pressure? | Disk/inodes, images, emptyDir, journald, agent buffers |
| Node service logs? | Kubelet/runtime/OS/CNI/CSI coverage và policy riêng |
| Control plane logs? | Self-managed hoặc provider-managed integration |
| Collector DaemonSet? | Coverage trên nodes, OS, taints, selectors |
| Host mount security? | Read-only paths cần, không cấp privileged/rootfs mặc định |
| Agent metadata RBAC? | Get/list/watch resources cần, không get Secrets nếu không cần |
| Offset/checkpoint? | Xử lý restart, symlink rotation, duplicates |
| Buffer/backpressure? | Bounded memory/disk queue, retry/backoff, alert dropped records |
| Transport security? | TLS verified, output credentials hẹp và rotation |
| Sensitive data? | Redact ở app; collector/backend bảo vệ bổ sung |
| Tenant routing? | Dựa metadata đáng tin, backend authz riêng |
| Schema/index? | Stable fields, controlled labels, tránh high cardinality |
| Retention? | Node khác backend; operational khác audit |
| Availability? | Canary end-to-end, agent health và backend ingest metrics |
| Cost? | Log rate/burst, compression/index/storage, budgets |
| Query? | Đúng tenant/cluster/Pod UID, event vs ingest time |
| Runbook? | Lỗi ở app/file/agent/output/backend/query được phân biệt |
| Lab an toàn? | Namespace riêng, bounded messages, không credentials/host mounts |
| Cleanup? | Chỉ xóa tài nguyên của lab, hiểu backend retention |

Tài liệu tham khảo để đối chiếu với **phiên bản Kubernetes, kubelet/CRI runtime, OS image, CNI và logging platform thực tế**:

- [Kubernetes Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/) — stdout/stderr, node logging, cluster-level logging và rotation.
- [Logging at the Node Level](https://kubernetes.io/docs/concepts/cluster-administration/logging/#logging-at-the-node-level) — CRI files, runtime/kubelet behavior.
- [Log Rotation](https://kubernetes.io/docs/concepts/cluster-administration/logging/#log-rotation) — kubelet rotation và giới hạn truy xuất log.
- [kubectl logs Reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/) — `-c`, `--previous`, `--since`, `--tail`, `--timestamps` và follow.
- [Kubelet Configuration API](https://kubernetes.io/docs/reference/config-api/kubelet-config.v1beta1/) — `containerLogMaxSize`, `containerLogMaxFiles` và các tùy chọn kubelet.
- [DaemonSet](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/) — triển khai per-node agent và scheduling.
- [Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/) — disk/memory pressure và eviction.
- [Local Ephemeral Storage](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage) — resource accounting/limits cho local ephemeral storage.
- [Debugging Kubernetes Nodes with crictl](https://kubernetes.io/docs/tasks/debug/debug-cluster/crictl/) — runtime diagnostics dành cho node owner.
- [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — audit API server riêng với app logs.
- [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — permissions riêng cho `pods/log`.
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — hostPath và privileged controls cho agents.
- [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/) — collector pipeline, processors/exporters.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) — naming metadata/log fields.
- [Fluent Bit Documentation](https://docs.fluentbit.io/manual/) — tail input, Kubernetes enrichment, parsing/buffering.
- [Vector Documentation](https://vector.dev/docs/) — sources, transforms, sinks và delivery.

**Kết luận:** Để quan sát workload Kubernetes đúng cách, hãy để ứng dụng ghi sự kiện có cấu trúc ra **stdout/stderr**; hiểu rằng CRI runtime tạo log files trên node, kubelet phục vụ `kubectl logs` với **giới hạn về rotation và Pod/container lifecycle**, còn logging agent và backend là trách nhiệm triển khai riêng. **Log node** như kubelet, container runtime, journald, CNI/CSI và kernel có nguồn/retention khác application stdout. Hệ thống cần thu logs ra khỏi node **trước khi bị rotate/cleanup**, giữ đúng CRI stream/partial/timestamps, có checkpoints, bounded buffers/retry và đo lường loss/duplicates/ingest lag. Bảo mật quan trọng ngang độ tin cậy: không log credentials/PII ở nguồn, bảo vệ hostPath collector, Kubernetes RBAC `pods/log`, backend tenant access và retention. Một thiết kế tốt kết hợp **structured logs, node storage/rotation policy, central collection, source-to-sink canary, dashboards và runbook** để debug nhanh mà không làm đầy node, mất bằng chứng hoặc phát tán dữ liệu nhạy cảm.





