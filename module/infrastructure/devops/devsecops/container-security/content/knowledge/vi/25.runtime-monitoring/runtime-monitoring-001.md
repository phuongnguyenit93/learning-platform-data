# Phân biệt nhật ký ứng dụng, runtime, host và Kubernetes audit

> **Chương:** Giám sát runtime  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Bối cảnh:** Đã kiểm image, SBOM, chữ ký, registry, SecurityContext, secrets và chính sách Pod vẫn chưa có nghĩa workload sẽ luôn hành xử đúng. Khi triển khai, một request bất thường, container crash, kubelet mất kết nối hoặc API request vượt quyền có thể để lại bằng chứng ở **những tầng nhật ký khác nhau**. Muốn giám sát và ứng phó sự cố DevSecOps container chính xác, phải biết **ai tạo nhật ký, tầng nào quan sát được điều gì, bản ghi nào có thể thiếu, và làm sao liên kết bằng chứng mà không tiết lộ bí mật**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt rõ **application logs**, **container stdout/stderr & CRI log files**, **runtime daemon/kubelet logs**, **host/kernel/LSM logs**, **Kubernetes Events** và **Kubernetes API audit logs**.
2. Chọn đúng nguồn điều tra cho lỗi HTTP 500, container OOM/crash, image pull, thay đổi Pod, truy cập Secret hoặc yêu cầu tạo Pod đặc quyền.
3. Giải thích đường dữ liệu từ ứng dụng → stdout/stderr → container runtime/CRI → kubelet → `kubectl logs` và log collector; nhận diện log rotation, restart, node loss và retention.
4. Hiểu audit policy, các audit levels/stages, các trường quan trọng như `auditID`, `user.username`, `verb`, `objectRef`, `responseStatus`; không nhầm Kubernetes Event với API audit.
5. Thiết kế structured logging, correlation ID/trace ID, thời gian UTC, namespace/Pod/container/Node labels, độ tin cậy và chi phí lưu trữ.
6. Giảm nguy cơ lộ Secret, ServiceAccount token, Authorization header, PII và dữ liệu khách hàng trong logs; áp least privilege cho log agents, log readers và retention.
7. Thực hành Docker/Kubernetes sandbox và bộ audit records giả lập; thực hiện cả positive/negative tests an toàn và lưu bằng chứng có thể kiểm.
8. Xây workflow triage đa nguồn, dashboard/cảnh báo, incident response và checklist cho monitoring production.

**Giới hạn:** Ví dụ chủ yếu dành cho Linux containers trong Docker và Kubernetes. Tên file, journald service, CRI format/rotation, managed control-plane logging và quyền audit khác nhau giữa runtime, node OS, phiên bản Kubernetes, cloud provider và cấu hình cluster. Không tự kết luận một tính năng log **đang được bật** chỉ vì Kubernetes/Docker hỗ trợ về mặt lý thuyết.

## 1. Năm câu hỏi, sáu nguồn dữ liệu

Khi nói “xem log Kubernetes” cần hỏi **log của cái gì**. Ví dụ:

- **Ứng dụng đã làm gì?** HTTP request, order creation, lỗi business logic → application log/trace.
- **Process/container đã in gì?** stdout/stderr, stack trace, log từ sidecar → container log stream theo CRI.
- **Container được tạo, dừng, restart thế nào?** Container runtime events, runtime daemon, kubelet và Pod status.
- **Node/kernel đã phát hiện gì?** OOM, filesystem pressure, auditd, AppArmor/SELinux denial, kernel errors.
- **Ai yêu cầu Kubernetes API làm gì, kết quả được API trả ra sao?** Kubernetes API server audit log.
- **Kubernetes controller/scheduler đang báo điều gì?** Kubernetes Events (đối tượng API events), Pod conditions và controller logs.

### 1.1. Bảng phân biệt nhanh

| Nguồn | Ai sinh dữ liệu? | Câu hỏi trả lời tốt | Không chứng minh được |
| --- | --- | --- | --- |
| Application log | Code app/framework/sidecar | Request, error, business event, trace context | Mọi lệnh kernel hoặc mọi thay đổi RBAC |
| Container stdout/stderr (CRI log) | Process trong container; runtime thu nhận stream | App đã in gì qua stdout/stderr, từng container/restart | Bản ghi này mặc nhiên là log daemon hay API audit |
| Runtime daemon / kubelet log | containerd, CRI-O, dockerd, kubelet | Sandbox creation, image pull, runtime failure, log rotation | Ý nghĩa business của HTTP request |
| Host/kernel/LSM log | Linux kernel, journald, auditd, SELinux/AppArmor, node agents | OOM, disk, syscall/LSM denial, host health | Ai gọi Kubernetes API trừ khi có correlation |
| Kubernetes Event | Scheduler, kubelet, controllers, thành phần phát Event | FailedScheduling, Pulling, BackOff, eviction | Hồ sơ đầy đủ, bền vững của mọi API caller |
| Kubernetes API audit | API server audit subsystem theo audit policy | API verb/resource/actor/result, admission/request stages | Mọi lệnh `exec` bên trong container hoặc mọi truy cập dữ liệu ứng dụng |

**Quy tắc:** Một sự cố có thể cần **nhiều nguồn**. Container crash có thể để lại stack trace trong stdout, OOM reason trong Pod status, OOM tại kernel/node, và API audit của lệnh deploy gây lỗi. Không có nguồn nào tự bao phủ toàn bộ.

### 1.2. Sơ đồ luồng quan sát

~~~mermaid
flowchart TD
    APP["Process ứng dụng<br/>structured app events"] --> OUT["stdout / stderr"]
    OUT --> CRI["CRI runtime log files<br/>container + timestamp + stream"]
    CRI --> KUBELET["kubelet: container log access<br/>rotation / retention"]
    KUBELET --> KLOG["kubectl logs qua API/kubelet"]
    CRI --> AGENT["Node log collector<br/>metadata enrichment"]
    RUNTIME["containerd / CRI-O / Docker daemon"] --> HOST["node journald / runtime logs"]
    KERNEL["Linux kernel / OOM / LSM / auditd"] --> HOST
    HOST --> AGENT
    EVENTS["K8s Events API"] --> EVWATCH["Event watcher / exporter"]
    APISERVER["Kubernetes API server"] --> AUDIT["API audit backend<br/>log / webhook"]
    AGENT --> SIEM["Central logs / SIEM / search"]
    EVWATCH --> SIEM
    AUDIT --> SIEM
    SIEM --> ALERT["Alerting / incident investigation"]
~~~

Sơ đồ là kiến trúc **khái niệm**, không mặc định tất cả kết nối đã được triển khai. Managed Kubernetes có thể xuất control-plane audit qua dịch vụ riêng; một số node image không dùng journald, và collector phải được cấu hình quyền cụ thể.

## 2. Application logs: sự kiện nghiệp vụ do chính ứng dụng hiểu

### 2.1. Những trường ứng dụng nên phát

Một log line có cấu trúc JSON giúp truy vấn và correlation dễ hơn:

~~~json
{
  "timestamp": "2026-12-14T03:15:26.351Z",
  "level": "WARN",
  "service": "orders-api",
  "environment": "staging",
  "event": "payment_authorization_failed",
  "request_id": "req-demo-7f2",
  "trace_id": "demo-trace-008",
  "http_method": "POST",
  "route": "/api/orders/{orderId}/authorize",
  "http_status": 502,
  "duration_ms": 187,
  "error_code": "PAYMENT_UPSTREAM_UNAVAILABLE"
}
~~~

Đây là **dữ liệu giả lập**, không phải request của người dùng thật. `timestamp` nên theo UTC RFC 3339/ISO 8601 với độ chính xác phù hợp; `trace_id`/`request_id` là correlation hints, **không phải credential hoặc bằng chứng danh tính được xác thực**.

Các trường hữu ích: severity, service/version, environment, operation, HTTP route **đã chuẩn hóa**, error code, latency, request/trace/span IDs, retry attempt, workload/tenant ID đã băm/giảm định danh theo chính sách. **Không** log nguyên HTTP bodies, Authorization header, passwords, private keys, access tokens, cookies, raw connection strings hoặc PII theo thói quen debug.

### 2.2. Nên ghi stdout/stderr trong container khi nào?

Một ứng dụng container phổ biến ghi:

- **stdout:** sự kiện thông tin và nhật ký đã chuẩn hóa theo log policy.
- **stderr:** errors/warnings nếu logging stack được thiết kế như vậy.

Docker/CRI thu nhận hai stream riêng, nhưng **stdout không đồng nghĩa an toàn và stderr không luôn đồng nghĩa lỗi**: severity nằm trong nội dung hoặc metadata stream, cần schema ổn định. Một framework có thể ghi toàn bộ log ra stderr; không tự gán mọi dòng stderr thành security incident.

Không yêu cầu ứng dụng ghi file log vào `/var/log/app` trong image RO nếu không thật sự cần. Nếu app bắt buộc ghi file, mount storage riêng, cấu hình rotation, quota, retention và log collector phù hợp.

### 2.3. Health check/metrics/trace là dữ liệu khác log

Metrics đo tỷ lệ lỗi, latency p95, CPU/memory theo chuỗi thời gian. Trace biểu diễn quan hệ giữa spans qua dịch vụ. Log cho biết thông điệp/sự kiện chi tiết. Ba nguồn bổ sung nhau; **một dòng log có trace_id không tự tạo được distributed trace**.

### 2.4. Mối đe dọa log injection

Input người dùng chứa newline, ký tự điều khiển hoặc chuỗi trông giống JSON có thể làm giả cấu trúc log nếu ứng dụng nối chuỗi không an toàn. Sử dụng logger structured-encode, giới hạn kích thước fields, normalize/control-character escaping và không đưa raw untrusted text vào các field dùng để phân tích security. Central log pipeline phải tách metadata tin cậy từ collector với trường mà app tự khai.

## 3. Container logs: stdout/stderr, CRI và `kubectl logs`

### 3.1. Đường đi cơ bản trên Kubernetes

Thông thường, stdout/stderr của process/container được runtime ghi dưới dạng CRI logs trên node, ví dụ đường log Pod thuộc `/var/log/pods/...` với symlinks dưới `/var/log/containers/...`. Đây là **đường thường gặp**, không phải hợp đồng trên mọi node OS/container runtime. Kubelet quản lý truy cập logs và có cơ chế rotation theo cấu hình node; collector thường theo dõi file/stream này.

Một dòng CRI log thường có cấu trúc:

~~~text
2026-12-14T03:15:26.351000000Z stdout F {"level":"INFO","event":"request_completed","request_id":"req-demo-7f2"}
2026-12-14T03:15:27.101000000Z stderr F upstream timeout
~~~

Trong CRI text format, có timestamp, stream (`stdout`/`stderr`), tag biểu diễn record full/partial (thường `F` hoặc `P`) và nội dung. Dòng `F` là bản ghi hoàn chỉnh theo quy ước stream-framing, **không có nghĩa request business thành công**. Record quá dài có thể chia thành partial records; collector phải hỗ trợ ghép và kiểm truncation.

### 3.2. Lấy log qua Kubernetes API

~~~bash
# Chỉ đọc namespace/Pod mà bạn được cấp phép.
NS="security-sandbox"
POD="example-api"

kubectl logs -n "$NS" "$POD" -c app \
  --timestamps --since=10m --tail=100

# Pod có nhiều containers thì chọn tên rõ:
kubectl logs -n "$NS" "$POD" \
  --all-containers=true --timestamps --tail=100

# Khi container đã restart và logs của instance trước còn:
kubectl logs -n "$NS" "$POD" -c app \
  --previous --timestamps --tail=100
~~~

**Những điều kiện thực tế:** `--previous` chỉ lấy được logs của instance container trước mà kubelet còn giữ. Nếu container chưa restart, logs cũ đã rotation/purge, Pod bị xóa, Node mất hoặc retention không đủ thì command có thể fail hoặc không có dữ liệu. `kubectl logs` không phải kho log lịch sử có SLA lưu giữ lâu dài.

### 3.3. Docker logs không đồng nghĩa Docker daemon logs

~~~bash
# Dữ liệu stdout/stderr của process trong container:
docker logs --timestamps --since 10m --tail 100 my-sandbox-container

# Events của daemon về start/die/restart/other lifecycle:
docker events --since 10m --until 0s \
  --filter container=my-sandbox-container
~~~

`docker logs` phụ thuộc logging driver/dual logging và cơ chế daemon hỗ trợ, không đọc được dữ liệu từ mọi driver như nhau. `docker events` là lifecycle/daemon event stream, **không phải** toàn bộ stdout/stderr hoặc diagnostic logs của dockerd.

### 3.4. Container runtime daemon và container output là hai nguồn

Một app `panic` được in qua stderr sẽ có trong container log; containerd/CRI-O có thể ghi lỗi tạo sandbox/network/storage ở daemon/node logs. Nếu chỉ xem app log, có thể không thấy lỗi tạo container vì process chưa từng start. Nếu chỉ xem daemon logs, có thể không thấy request ID và stack trace của app.

### 3.5. Log rotation và mất dữ liệu

Kubelet chỉ giữ giới hạn file/size theo cấu hình; trên containerd/CRI-O, collector cần xử lý file rename/inode rotation, partial lines, duplicated reads và Pod recreation. Kubelet `containerLogMaxSize`, `containerLogMaxFiles` và hành vi retrieval khác nhau giữa versions/configuration. Hãy kiểm config node được quản trị, collector checkpoint/offset và retention trung tâm.

Một Pod tạo ra 1 GiB stdout/phút trong lúc collector lỗi có thể làm tràn ephemeral storage, bị eviction hoặc mất log do rotation. Giới hạn log volume tại ứng dụng, resource quotas và dùng backpressure/alert thay vì tăng log level DEBUG vô hạn.

## 4. Runtime daemon, kubelet và host logs

### 4.1. Log của thành phần nào?

| Thành phần | Những điều thường được ghi | Vị trí/nguồn truy cập tùy môi trường |
| --- | --- | --- |
| `kubelet` | Pod sandbox creation, probes, mount, image pull, log rotation, CNI/CSI interactions | journald, node log service, managed node logging |
| `containerd` | CRI/runtime operations, snapshots, image unpack, shim/container lifecycle errors | journald/service logs hoặc provider node diagnostics |
| `CRI-O` | Pod sandbox/container creation, OCI runtime, storage/network errors | journald hoặc logging config của CRI-O |
| `dockerd` | Docker Engine daemon, networking, logging driver, container lifecycle lỗi | service logs/daemon diagnostics trên Docker host |
| `kernel` | OOM kill, filesystem, kernel warnings, network/device errors | journald kernel stream, `dmesg` hoặc syslog theo node |
| `auditd`/LSM | Audit rules, AppArmor/SELinux denials, một số syscall security events | host audit records, `ausearch`, journal/OS-specific audit |

Node Linux có thể dùng journald:

~~~bash
# CHỈ trên node/lab Linux mà bạn được quyền quan sát.
# Các unit names thay đổi theo distro/managed service.
journalctl -u kubelet --since "10 minutes ago" --no-pager
journalctl -u containerd --since "10 minutes ago" --no-pager
journalctl -k --since "10 minutes ago" --no-pager
~~~

Nếu các lệnh trên không có dữ liệu, có thể vì kubelet chạy qua service tên khác, CRI-O thay containerd, provider không cho đọc host journal, node OS không dùng systemd, quyền user thiếu hoặc retention đã hết. Không suy ngay “runtime không có lỗi”.

**Quyền truy cập:** Host journal và audit logs có thể chứa tên Pod, đường storage, endpoint nội bộ hoặc dữ liệu nhạy cảm. Không hướng dẫn nhân viên tự SSH vào node production, thêm hostPath để đọc `/var/log` hoặc chạy DaemonSet privileged chỉ để thu thập logs. Nhờ platform/SRE thiết lập collector với quyền và phạm vi được phê duyệt.

### 4.2. Khác biệt lỗi kubelet và lỗi ứng dụng

**Tình huống A:␣** Pod không chạy vì `FailedCreatePodSandBox`. Process ứng dụng có thể chưa tồn tại: `kubectl logs` thường thiếu dữ liệu. Nên xem Pod Events, kubelet/CRI/CNI logs và node health.

**Tình huống B:␣** Container chạy, app log ghi database timeout rồi exit code 1; Pod `CrashLoopBackOff`. Nên xem application stdout/stderr và `kubectl logs --previous`, Pod restart count/status, database/NetworkPolicy DNS metrics. `CrashLoopBackOff` là trạng thái/backoff khi khởi động lại; nó không tự chỉ ra root cause.

**Tình huống C:␣** Container bị OOM kill. Kubelet/Pod status có thể có `reason: OOMKilled` hoặc exit code 137 tùy trường hợp, kernel/cgroup metrics có bằng chứng bổ sung. **Exit code 137 một mình không chứng minh OOM**: process có thể nhận SIGKILL vì nguyên nhân khác.

### 4.3. OOM, disk pressure và network errors

Khi node có pressure, Pod có thể bị evict; kiểm `kubectl describe node` (theo RBAC), Node conditions và metrics, kubelet Events, host kernel storage/journal logs. Khi CNI lỗi, Pod có thể bị kẹt tạo sandbox, còn `kubectl logs` chưa thể tồn tại. Đừng bật hostNetwork hoặc privileged như một “cách sửa” mặc định.

### 4.4. Kết hợp host security telemetry

Falco/eBPF runtime detections, Linux auditd, AppArmor/SELinux denials và file-integrity monitoring có thể giúp phát hiện:

- Process không mong đợi khởi chạy trong container;
- Truy cập đường file/host device bị policy từ chối;
- Việc cố mở Kubernetes ServiceAccount token/host runtime socket;
- Container bắt đầu network connection trái baseline;
- Một process cố syscall bị seccomp/LSM chặn.

Các hệ thống này có **phạm vi quan sát và độ tin cậy khác nhau**. Ví dụ eBPF sensor có thể không nhìn thấy guest process bên trong sandbox VM theo cùng cách với host Linux container. Một security alert là **tín hiệu cần điều tra**, không tự xác nhận hành vi độc hại hoặc nguồn gốc người dùng.

## 5. Kubernetes Events: trạng thái và diễn biến vận hành, không phải audit trail

Kubernetes Events là các API objects do scheduler, kubelet, controllers và thành phần khác phát sinh để mô tả diễn biến như `Scheduled`, `Pulling`, `FailedScheduling`, `BackOff` hoặc `Killing`.

~~~bash
NS="security-sandbox"

kubectl get events -n "$NS" \
  --sort-by=.lastTimestamp

kubectl describe pod -n "$NS" example-api

# API events.k8s.io/v1 khi cluster hỗ trợ:
kubectl get events.events.k8s.io -n "$NS" -o yaml
~~~

**Độ bền:** Kubernetes Events có TTL/aggregation/rate limits, nhiều Event cùng loại có thể được gom count và recent occurrence. Không dùng `kubectl get events` làm nguồn duy nhất cho audit compliance hoặc lịch sử khởi chạy Pod vài tháng trước.

### 5.1. Mẫu Event giải thích vì sao không phải API audit

~~~yaml
apiVersion: events.k8s.io/v1
kind: Event
metadata:
  name: synthetic-backoff-event
  namespace: training
reason: BackOff
type: Warning
note: Back-off restarting failed container app
regarding:
  kind: Pod
  namespace: training
  name: example-api
reportingController: kubelet
reportingInstance: demo-node
eventTime: "2026-12-14T03:16:20Z"
action: BackOff
~~~

Đây chỉ là **ví dụ rút gọn dùng để đọc hiểu**, không phải manifest cần tạo trong cluster. Nó giải thích kubelet đang báo BackOff, nhưng **không** cho biết API user nào đã tạo Deployment/Pod hoặc ai sửa RBAC. Events có thể không chứa cả request và response tương ứng.

### 5.2. Tránh nhầm Event “Killing” với truy vết kill process

Một Kubernetes Event mang reason `Killing` có thể liên quan lifecycle Pod/container. Nó không tự xác nhận Linux signal origin, OOM nguyên nhân hay attacker killed process. Cần đối chiếu Pod status, kernel/cgroup logs, kubelet logs và audit của thao tác delete/evict nếu có.

### 5.3. Khi nào dùng Events?

Events rất hữu ích **ngay lúc triage** để xác định tầng scheduler, image pull, probes hoặc volume mount; nhưng nên chuyển sang log/metric có retention và security audit backend khi điều tra sự cố kéo dài hoặc compliance.

## 6. Kubernetes API audit: ai gọi API, làm gì, kết quả ra sao?

Kubernetes API server có **audit subsystem** tạo records về yêu cầu tới API theo **audit policy**. Đây là một cơ chế phía **control plane**; nó không phải log của process ứng dụng và không nhất thiết được bật/retained mặc định ở mọi cluster hoặc dịch vụ managed Kubernetes.

**Ví dụ câu hỏi:**

- User nào yêu cầu tạo Pod với privileged container?
- ServiceAccount nào thử `get/list/watch secrets`?
- Ai `patch rolebindings`, đổi namespace PSA label hoặc thêm ephemeral container?
- Request bị API server từ chối hay được phép? HTTP status và API verb?
- Một lệnh `kubectl exec` được yêu cầu trên Pod/container nào (nhưng **không** có transcript mọi lệnh shell bên trong)?

### 6.1. Các trường audit cơ bản

Một record đại diện được rút gọn:

~~~json
{
  "kind": "Event",
  "apiVersion": "audit.k8s.io/v1",
  "level": "Metadata",
  "auditID": "f0000000-1234-4000-8000-000000000001",
  "stage": "ResponseComplete",
  "requestURI": "/api/v1/namespaces/training/secrets",
  "verb": "list",
  "user": {
    "username": "system:serviceaccount:training:reporter",
    "groups": ["system:serviceaccounts", "system:serviceaccounts:training", "system:authenticated"]
  },
  "sourceIPs": ["192.0.2.25"],
  "userAgent": "kubectl/v1.example (synthetic)",
  "objectRef": {
    "resource": "secrets",
    "namespace": "training",
    "apiVersion": "v1"
  },
  "responseStatus": {
    "metadata": {},
    "status": "Failure",
    "reason": "Forbidden",
    "code": 403
  },
  "requestReceivedTimestamp": "2026-12-14T03:17:00.000000Z",
  "stageTimestamp": "2026-12-14T03:17:00.021000Z"
}
~~~

Đây là **audit record giả lập**, không phải bản ghi từ cluster. `responseStatus.code: 403` cho biết request bị từ chối; `user.username` xác định principal API được audit ghi nhận theo cơ chế xác thực/impersonation; **không chứng minh** ai thực sự điều khiển process đã sử dụng credential. `sourceIPs` có thể là IP proxy/NAT, API gateway hoặc network hop theo môi trường, không luôn là IP người dùng cuối.

### 6.2. Audit levels: chọn mức tối thiểu phù hợp

| Level | Dữ liệu thường được ghi | Trade-off |
| --- | --- | --- |
| `None` | Không audit các request match rule | Khoảng trống điều tra; chỉ dùng theo quyết định rõ |
| `Metadata` | Metadata request, caller, resource, timestamps, status; không lưu request/response bodies | Bảo vệ dữ liệu tốt hơn, đủ cho nhiều security questions |
| `Request` | Metadata + request body (nếu có/phù hợp) | Có thể lưu object nhạy cảm, chi phí lớn |
| `RequestResponse` | Metadata + request/response bodies (khi có và được capture) | Chi phí cao, nguy cơ lộ Secret/token/PII; hạn chế nghiêm ngặt |

**Khuyến nghị thiết kế:** Ưu tiên `Metadata` cho những tài nguyên nhạy cảm như Secrets và token requests; tránh `RequestResponse` cho Secrets, ServiceAccount tokens, ConfigMaps chứa credential nhầm, admission payload chứa dữ liệu khách hàng. Đảm bảo audit sink, SIEM và những người có quyền xem logs có phân quyền không thấp hơn tài nguyên gốc.

### 6.3. Audit stages: vòng đời một API request

Các stages phổ biến gồm:

- `RequestReceived`: request được API server tiếp nhận;
- `ResponseStarted`: response headers gửi đi, thường liên quan long-running requests như watch/streaming;
- `ResponseComplete`: request đã hoàn tất theo API server;
- `Panic`: request có panic.

Một policy có thể `omitStages: ["RequestReceived"]` để giảm event volume. Nếu chỉ nhìn `ResponseComplete`, phải biết một số long-running requests có thể có stage khác; không suy thiếu stage tương đương request chưa từng xảy ra.

### 6.4. Audit backend và giới hạn managed Kubernetes

API server audit có thể xuất tới log file hoặc webhook backend theo cấu hình control plane. Managed Kubernetes thường có công tắc cấu hình và cloud log service riêng; người dùng namespace thường **không** được đọc hay chỉnh toàn bộ API audit. Cần có:

1. Ownership của audit policy và backend;
2. Tư cách truy cập/control-plane permissions;
3. Encryption, transmission, retention, tamper protection;
4. Clock sync, ingestion delays, failure/backpressure alerts;
5. Định nghĩa coverage khi API audit bị tắt, dropped hoặc rotated.

Không cố mount control-plane audit log hoặc đăng nhập node control-plane production để truy xuất dữ liệu nếu chưa có quyền.

## 7. Audit policy: có gì, thiếu gì và vì sao không ghi mọi payload

### 7.1. Mẫu audit policy định hướng an toàn

Đây là ví dụ cấu trúc **chỉ để thảo luận/kiểm tra tĩnh**, **không** triển khai lên API server hiện tại. Đường chạy audit policy, flags, webhook config, encryption, policy version và log retention do cluster/platform owner điều phối.

~~~yaml
apiVersion: audit.k8s.io/v1
kind: Policy
omitStages:
  - RequestReceived
rules:
  # Không lưu body của request/response về secrets.
  - level: Metadata
    resources:
      - group: ""
        resources:
          - secrets
          - serviceaccounts
          - serviceaccounts/token
  # Ghi metadata của những thay đổi về quyền và policies.
  - level: Metadata
    resources:
      - group: rbac.authorization.k8s.io
        resources:
          - roles
          - rolebindings
          - clusterroles
          - clusterrolebindings
      - group: admissionregistration.k8s.io
        resources:
          - mutatingwebhookconfigurations
          - validatingwebhookconfigurations
          - validatingadmissionpolicies
          - validatingadmissionpolicybindings
  # Chú ý thay đổi namespace/Pod và debug/exec subresources.
  - level: Metadata
    resources:
      - group: ""
        resources:
          - namespaces
          - pods
          - pods/exec
          - pods/attach
          - pods/ephemeralcontainers
          - pods/log
  # Catch-all; do not infer all workloads are equally noisy.
  - level: Metadata
~~~

**Cách đánh giá:**

- Rules được xét theo thứ tự; rule đầu tiên match quyết định audit level cho request. Cần mô phỏng/đánh giá volume trước khi áp.
- Audit metadata của `secrets` có thể nêu **ai đã yêu cầu gì**, không tự chứa Secret value như body. Nhưng URI, object names, labels và user agents cũng có thể chứa thông tin nhạy cảm.
- `pods/exec` hoặc `pods/attach` audit có thể cho biết request API bắt đầu, nhưng **không phải terminal transcript** của các lệnh người dùng nhập trong shell.
- `pods/log` audit có thể chỉ cho biết user yêu cầu đọc log, **không** đồng nghĩa audit chứa các dòng stdout/stderr.
- `ResponseComplete` với `responseStatus.code=200` chỉ cho biết thành công ở API operation đó; không chứng minh tác động trên host hoặc ứng dụng đã hoàn tất.
- `catch-all Metadata` có thể tạo lưu lượng lớn; hệ thống cần cân đối audit scope, retention, SIEM cost và rủi ro mất log. Không thay mặc định toàn production bằng ví dụ này.

### 7.2. Chọn tài nguyên cần ưu tiên

| Resource/subresource | Những câu hỏi Security muốn trả lời | Tối thiểu cần kiểm |
| --- | --- | --- |
| `secrets` | SA/user nào get/list/watch Secret? | user, verb, objectRef, status, thời gian |
| `serviceaccounts/token` | Ai xin cấp token cho SA nào? | caller, namespace, SA, request result; **không lưu token** |
| `pods/exec` / `pods/attach` | Ai mở session vào Pod nào? | principal, object, subresource, time/stage/status |
| `pods/ephemeralcontainers` | Ai thêm debug container? | principal, action, Pod target, denial/result |
| `rolebindings` / `clusterrolebindings` | Ai thay quyền của subject? | actor, verb, name, response |
| `namespaces` | Ai đổi label PSA enforce level? | actor + metadata; để biết giá trị cũ/mới cần source bổ sung/policy đã được duyệt |
| `validatingadmissionpolicies` | Ai đổi gate chặn privileged/mount? | actor, resource, result |
| `deployments` / `pods` | Ai rollout PodSpec mới? | API actor, objectRef, action; xem GitOps commit/PodSpec để hiểu thay đổi |
| `events` | Ai query/xóa Event object? | API audit nếu có policy; **khác với nội dung Events** |

**Caveat:** Một số hành động đọc có thể bị giám sát bằng metrics hoặc audit sampling nếu volume quá lớn; không giả định mức logging trong bảng đã hoạt động trên mọi cluster. Nếu yêu cầu tuân thủ cần full coverage, đo tải và loss rate trước khi chấp nhận.

### 7.3. Trạng thái API, authentication và authorization không đồng nghĩa

- HTTP `401 Unauthorized` thường chỉ vấn đề xác thực/credentials hợp lệ, tùy API path/flow.
- HTTP `403 Forbidden` thường là authentication đã xác định principal nhưng authorizer/admission cấm thao tác; cần đọc `responseStatus.reason`, admission message và authentication chain.
- HTTP `404 NotFound` không chứng minh resource chưa từng tồn tại hoặc API actor vô hại; có thể resource đã bị xóa, path sai, hoặc policy cố giảm rò rỉ metadata.
- HTTP `2xx` không bảo đảm nghiệp vụ/app thành công, resource cuối cùng Running hoặc Pod được scheduler chạy.

**Lưu ý impersonation:** Nếu user có quyền `impersonate`, audit có thể chứa thông tin về caller và identity bị impersonate theo schema/cấu hình. Đừng xóa các trường liên quan khi normalize và đừng quy kết người thật chỉ từ `user.username`.

### 7.4. Kubernetes Events không có level RequestResponse

Các audit levels thuộc **Kubernetes API audit subsystem**. Kubernetes Event object chỉ có các fields diễn tả trạng thái/sự kiện; không thể thêm `audit level: RequestResponse` vào Event để tự ghi mọi API call. Phải cấu hình audit ở đúng control plane, với quyền theo vai trò.

## 8. Correlation: ghép timeline mà không ghép sai đối tượng

### 8.1. Tại sao cần khóa liên kết?

Pod tên `orders-api-7b6...` có thể bị xóa và tên khác xuất hiện sau rollout; container ID đổi khi restart. Dựa duy nhất vào tên Pod hoặc IP có thể nối nhầm các lần chạy. Các trường nên ưu tiên:

| Loại evidence | Các khóa nên xem | Độ tin cậy/giới hạn |
| --- | --- | --- |
| App logs | request_id, trace_id, span_id, service/version | Có thể do app/client gửi; không chứng minh API caller |
| Container logs | container ID, Pod UID, container name, stream, restart attempt, node | Metadata collector cần được đối chiếu với API/kubelet |
| K8s Pod/Events | Pod UID, namespace/name, involved object/`regarding`, reason, timestamps | Event TTL/aggregation, Object name có thể tái dùng |
| Runtime/kubelet | Container/sandbox ID, Pod UID, node name, CRI error, timestamps | Mã định danh/runtime format khác theo vendor |
| Host/kernel | boot ID, node ID, PID, cgroup path, container ID khi enrichment có | PID tái sử dụng; host clocks/collector mapping có giới hạn |
| API audit | `auditID`, user, verb, objectRef, requestURI, sourceIPs, responseStatus, stage | AuditID định danh một API request, không phải trace ID của app |

**Cảnh báo:** Một pod name, node name hoặc IP không đủ làm khóa định danh dài hạn. Metadata từ central collector/kubelet thường đáng tin cho vị trí container hơn một string `"pod":"some-name"` mà ứng dụng tự ghi. Dữ liệu từ app là **untrusted input** khi dùng cho quy kết security.

### 8.2. Đồng bộ thời gian và độ trễ ingestion

Lưu tối thiểu hai mốc khi cần:

- `event_time`: thời gian nguồn phát sinh sự kiện.
- `ingest_time`: thời gian collector/backend nhận bản ghi.

Thiết bị/Node clock lệch, buffer, retries và time zone có thể làm đảo thứ tự trên dashboard. Ưu tiên UTC, time synchronization và ghi chú clock skew. **Không** giả định hai bản ghi có timestamps sát nhau thuộc cùng request nếu thiếu key/correlation.

### 8.3. Timeline minh họa cho một request thất bại

~~~text
03:15:26.351Z  APP    req-demo-7f2 POST /orders/authorize -> 502
03:15:26.355Z  TRACE  req-demo-7f2 service orders-api -> payment-api timeout
03:15:27.001Z  K8S    Pod worker restart count changed 2 -> 3
03:15:27.020Z  KUBELET container failed / probe result
03:15:27.025Z  HOST   OOM/cgroup event?  [to be verified]
03:17:00.000Z  AUDIT  SA reporter list secrets -> 403 [separate signal]
~~~

**Không được nối mù quáng:** API audit `list secrets` lúc 03:17 có thể độc lập với HTTP 502 lúc 03:15. Muốn quy kết phải kiểm principal/Pod UID, request trace, Node identity, network flows và audit timeline. Dòng “OOM/cgroup event?” là **giả thuyết cần xác minh**, không phải bằng chứng.

### 8.4. Mẫu correlation statement trong báo cáo

~~~text
Observation:
  Pod UID=..., containerID=..., node=...
  App request_id=... failed with code ...
  Kubelet/runtime event at time ... states ...
  API auditID=... user=... verb=... status=...

Correlation:
  Strong: exact Pod UID/container ID or request/trace ID when available.
  Moderate: same service/node/short time window with supporting event.
  Weak: name/IP/time only; cannot establish causality.

Unknowns:
  Missing host logs from node ...
  Audit policy excludes subresource ...
  Collector ingestion gap ...
~~~

Ngôn ngữ báo cáo nên tách **observed**, **inferred** và **unknown**; không biến sự trùng thời điểm thành khẳng định về thủ phạm.

## 9. Kiến trúc thu thập: phân luồng và phân quyền theo loại log

### 9.1. Mô hình production tham khảo

~~~text
Application stdout/stderr       API server audit backend
       |                                 |
       v                                 v
CRI log files (node)             Control-plane audit sink
       |                                 |
       v                                 v
Node log agent -> Enrichment    Secure transport/auth
       |                                 |
Node runtime/kubelet/kernel  ---+--------+
       |                       |
       +--> Central log pipeline / SIEM
                 |    \
                 |     +--> Short hot searchable retention
                 +--------> Encrypted restricted archive
                 |
          Alerting + incident evidence
~~~

Không dùng **một quyền read-all** cho mọi dashboard:

- App team: logs/metrics của service/namespace được phép, có redaction.
- Platform SRE: runtime/kubelet/node logs khi phục vụ vận hành.
- Security/IR: audit API có principal/thay đổi quyền và host security evidence; quyền xem theo nhu cầu.
- Compliance: archive immutable/tamper-evident theo chính sách, không tự cấp quyền đọc Secret.

### 9.2. Collector enrichment và nguồn metadata

Node log agent có thể gắn namespace, Pod UID/name, container name, Node, workload labels, image digest và cluster ID qua API/kubelet. Cần:

1. Chỉ lấy trường thực cần cho filter/correlation; tránh gắn toàn bộ annotations có secrets.
2. Bảo vệ ServiceAccount của log agent (RBAC read cần thiết) và mounted host paths nếu có.
3. Dùng namespace/Pod UID do API/CRI cung cấp thay vì tin giá trị app tự khai.
4. Kiểm tính đúng đắn khi Pod bị recreate, image pull đổi digest, node reboot, log rotation.
5. Ghi rõ provenance của enrichment: `cluster_id`/`node`/`container_id` là từ collector nào?

### 9.3. Node DaemonSet collector không nhất thiết phải privileged

Một số collectors cần mount log directories hoặc đọc systemd journal trên host. Quyền đó có thể rất nhạy cảm dù mount RO, vì có thể đọc token/PII trong logs. Hãy chọn mô hình được platform vendor hỗ trợ, hạn host volumes, Linux capabilities, seccomp, IAM, network egress và ServiceAccount; tránh cấp privileged chỉ vì mẫu Helm chart mặc định.

Với managed services, ưu tiên node/control-plane logging integration chính thức đã được đánh giá thay vì chạy một DaemonSet hostPID/hostPath tự chế.

### 9.4. Delivery semantics: mất, trùng và thiếu thứ tự

Collector có thể gửi **at-least-once** (trùng khi retry) hoặc có đoạn **at-most-once** (mất nếu crash/queue đầy), tùy sản phẩm/config. Không mặc định log pipeline là exactly-once.

Thiết kế nên có:

- Record ID/ingestion source + offset hoặc deterministic fingerprint nếu backend hỗ trợ;
- Buffer/quota/overflow behavior rõ; tránh log agent làm đầy node;
- Compression/batching, encryption in transit, retry/backoff và rate limits;
- SLO ingestion delay, dropped lines, parse failures, index errors;
- Kiểm field cardinality: request_id/trace_id không nên làm metric labels có cardinality vô hạn.

### 9.5. Logs, metrics và alerts nên liên kết

Không alert trên mọi dòng ERROR. Hãy kết hợp:

- App error rate và p95 latency;
- Pod restart rate và `lastState.terminated.reason`;
- Kubelet/CRI sandbox failure rate;
- Node disk/inode/memory pressure;
- Audit các thao tác RBAC/Secret/Pod exec bất thường;
- Runtime eBPF/LSM alerts và network egress.

**Ví dụ:** 100 dòng HTTP 404 có thể là traffic bình thường; một lần `clusterrolebinding` thêm quyền cluster-admin hoặc disable PSA có thể nghiêm trọng dù không có ERROR trong app log.

## 10. Bảo mật nhật ký: bí mật, quyền truy cập, tính toàn vẹn và retention

### 10.1. Những dữ liệu phải tránh log nguyên văn

| Dữ liệu | Nguy cơ nếu đi vào log | Cách giảm |
| --- | --- | --- |
| API tokens, JWT, Authorization header | Bị tái sử dụng như bearer credential | Redact tại nguồn, không đưa vào body audit |
| Kubernetes Secrets, cloud credentials | Bypass RBAC/IAM khi log viewer có quyền thấp | Audit Metadata, masking và hạn người xem |
| Password, DB URI có credentials | Truy cập hệ thống downstream | Structured scrubber + secret scanning |
| Cookie/session ID, PII | Chiếm session/privacy leak | Dùng stable surrogate/hashing có salt nếu phù hợp |
| Raw request/response body | Có thể chứa PII hoặc business secrets | Log route/status/error code thay vì payload |
| Stack trace & environment dump | Có thể chứa file paths, env secrets, config | Hạn debug, sanitizer và access controls |
| ServiceAccount token file | Có thể dùng gọi Kubernetes API hoặc federation | Không `cat` token trong lab/triage |

**Rủi ro hai lớp:** Log application có thể vô tình chứa dữ liệu nhạy cảm; audit `RequestResponse` cũng có thể vô tình thu payload đó. Security logging không nên tạo kho Secret mới dễ đọc hơn hệ thống gốc.

### 10.2. Bảo vệ nguồn, đường truyền và nơi lưu

- **Nguồn:** sanitize log statements, hạn log level DEBUG và untrusted field size.
- **Agent:** chạy ít quyền; log sources/symlinks được chuẩn hóa; chống log spoofing/tampering theo threat model.
- **Transit:** TLS và identity riêng cho agent, certificate rotation; tách network path của audit backend.
- **Storage:** encryption at rest, RBAC/ABAC theo team/namespace/data sensitivity, tamper-evident hoặc append-only storage khi cần compliance.
- **Access:** audit ai query/export logs; `kubectl logs` cũng là hành động cần RBAC `pods/log`.
- **Lifecycle:** retention theo legal/compliance; dữ liệu nhạy cảm cần expiration/redaction; không giữ vô hạn chỉ vì “có thể điều tra”.
- **Backups:** archive snapshots cũng phải có encryption/retention và quyền truy cập tương ứng.

### 10.3. Cẩn trọng với quyền `pods/log` và `pods/exec`

RBAC cho `get pods/log` có thể để user đọc stdout/stderr chứa dữ liệu nhạy cảm. Quyền `create pods/exec` có thể cho user mở shell vào container, đọc mounted tokens/Secrets nếu filesystem permissions cho phép. Đây là **hai quyền khác nhau**, đều cần giới hạn.

Audit API có thể ghi request đọc log hoặc exec nhưng không lưu toàn bộ nội dung user đã xem/chạy. Để giảm rủi ro, thiết kế app không log token, chạy non-root, hạn Secret mounts, dùng break-glass cho interactive debug và giám sát API audit khi có quyền truy cập.

### 10.4. Quản lý phản ứng khi phát hiện secret in log

1. Xem log store như **đã tiếp xúc credential**, không chỉ xóa dòng khỏi dashboard.
2. Khoanh vùng: credential type, TTL, backend, đối tượng được phép đọc log/exports/archives, thời gian lộ.
3. Rotate/revoke token/key đúng hệ (Kubernetes, cloud STS, DB, signing key) và đánh giá session đã phát hành.
4. Redact/purge các bản sao theo chính sách retention và khả năng backend; giữ forensic metadata mà không giữ raw credential phổ biến.
5. Sửa log source, pipeline masking, CI secret scanning và tests chống tái diễn.

Không hứa “xóa một log line” sẽ thu hồi một JWT đã bị copy.

## 11. Phương pháp triage: bắt đầu từ dấu hiệu, chọn đúng log

### 11.1. Cây quyết định

~~~text
SỰ CỐ ĐƯỢC BÁO
    |
    +-- Có API request bất thường / nghi ai đổi quyền?
    |     +-- API AUDIT: actor, verb, objectRef, status, auditID
    |     +-- RBAC/admission/GitOps context và current resource state
    |
    +-- Pod không khởi động?
    |     +-- EVENTS + Pod conditions
    |     +-- Nếu FailedScheduling: scheduler/node/quota
    |     +-- Nếu FailedCreatePodSandBox: kubelet / CRI / CNI
    |     +-- Nếu ImagePullBackOff: registry/pull credentials/egress
    |
    +-- App trả lỗi khi container Running?
    |     +-- APP LOG + TRACE + METRICS
    |     +-- CONTAINER LOG (đúng container, đúng Pod UID)
    |     +-- Network/DB/backends liên quan
    |
    +-- Container crash/OOM/restart?
    |     +-- POD STATUS + previous container logs
    |     +-- KUBELET / KERNEL / cgroup metrics
    |     +-- App stack trace và resource profile
    |
    +-- Nghi host/privilege abuse?
          +-- HOST/KERNEL/LSM + runtime sensor
          +-- PodSpec, image, host mounts, node/CSI IAM
          +-- API AUDIT ai tạo/sửa Pod/role/namespace policy
~~~

**Không tuyệt đối hóa một nhánh:** Một image pull lỗi có thể do registry auth/secret/NetworkPolicy, còn Kubernetes API audit có thể giúp biết ai vừa thay `imagePullSecret` hay ServiceAccount. Dùng nhánh đầu để ưu tiên nguồn, sau đó xác nhận bằng correlation đa nguồn.

### 11.2. Bảng lỗi và bằng chứng

| Triệu chứng | Nguồn ưu tiên | Điều cần xác minh | Điều KHÔNG nên kết luận |
| --- | --- | --- | --- |
| HTTP 500 tăng | App JSON logs, traces, metrics | request_id, route, upstream, app version | Kubelet hoặc attacker gây ra khi chưa có evidence |
| `CrashLoopBackOff` | Previous container stdout/stderr, status, events | Exit reason/restart, startup probe, config | Mọi crash do OOM |
| `OOMKilled` | Pod status, cgroup/node metrics, kubelet/kernel | Memory usage/limit, node pressure | Exit 137 luôn là OOM |
| `FailedScheduling` | Scheduler Events, Node conditions, quotas | Taint, affinity, CPU/memory, admission | Image hay runtime daemon đã khởi chạy |
| `FailedCreatePodSandBox` | Pod Events, kubelet/CRI/CNI logs | Runtime handler, network, sandbox ID | App log sẽ có đủ dữ liệu |
| Image pull fail | Events, kubelet/CRI, registry/network | Digest, credentials, DNS, rate limit | App process đã được chạy |
| `get secrets` denied | API audit, RBAC, admission | principal, verb, status 403, objectRef | Token không bị lộ chỉ vì một request bị deny |
| Privileged Pod xuất hiện | Live PodSpec, API audit, PSA/admin changes | actor, controller, approvals, host mounts | Runtime sandbox đã bảo vệ Node tuyệt đối |
| SELinux denial | Host audit/LSM + Pod/volume metadata | Label, access path, policy | Chỉ cần chmod 777 |
| Audit đột ngột không có dữ liệu | Audit pipeline/control-plane settings, sink metrics | Enablement, error/drops, filter rules, retention | Không có activity API |

### 11.3. Từ giả thuyết đến kết luận có căn cứ

Một investigation tốt dùng ba nhãn:

- **Observed:** log/source/timestamp/ID đã kiểm, mô tả đúng dữ liệu thu được.
- **Inferred:** kết luận từ ít nhất một mối liên hệ có lý do, có độ tin cậy và giả định rõ.
- **Unknown:** khoảng thời gian thiếu log, unavailable audit policy, clock drift, identity chưa liên kết, artefact chưa kiểm.

Ví dụ “sau deploy 03:14 có 500 spike” chỉ là tương quan thời gian; để kết luận deployment gây lỗi cần trace/metrics/code changes/runtime evidence hoặc test hồi quy.

## 12. Ba tình huống ứng phó sự cố đa nguồn

### 12.1. Tình huống A — API trả 502 sau rollout

**Quan sát giả lập:** Dashboard error rate `orders-api` tăng; application log có `payment_upstream_timeout`; Pod không restart.

**Nguồn và trình tự:**

1. App logs: lọc route đã chuẩn hóa, request_id, upstream, app version, duration.
2. Traces: kiểm span gọi payment service, DNS/connect/TLS/server response nếu instrumentation có.
3. Deployment/Pod metadata: image digest, rollout time, Pod UID/Node, probes.
4. Kubernetes Events: nếu không có Events thì chưa thể kết luận Node khỏe; chỉ ghi “không thấy Event phù hợp trong retention window”.
5. API audit/GitOps: nếu được bật, tìm actor và request update Deployment/ConfigMap, đối chiếu commit đã duyệt.
6. Runtime/network: kiểm node metrics/CNI/network latency khi app logs gợi ý cơ sở hạ tầng.

**Không làm:** Bật privileged hoặc mount host daemon socket để debug HTTP 502, dump Authorization headers vào logs, hoặc tắt NetworkPolicy trước khi có bằng chứng.

### 12.2. Tình huống B — ServiceAccount cố liệt kê Secrets

**Quan sát giả lập:** Audit record `system:serviceaccount:training:reporter` `list secrets` → 403.

**Các câu hỏi bắt buộc:**

1. KSA này được Pod/Job nào sử dụng? Có nhiều Pod dùng chung SA không?
2. Actor là application, init/sidecar, debug session hay attacker dùng JWT đã bị copy? Audit alone chưa trả lời.
3. Pod có mount token tự động, explicit projected token, env credential hoặc cloud federated role?
4. Có các API calls khác thành công trước/sau 403 không? Có egress tới cloud metadata/STS?
5. GitOps/CI có thay image hoặc RBAC, SA token audience/expiration hoặc Secret grants gần thời điểm này?
6. Có cần rotate/revoke token/session, giảm quyền, cô lập workload và giữ audit evidence không?

**Kết luận đúng:** `403` chứng minh request cụ thể bị deny. Nó **không chứng minh** credentials chưa bị rò rỉ, app vô hại hoặc data plane hoàn toàn an toàn.

### 12.3. Tình huống C — Pod không Ready vì runtime handler

**Quan sát giả lập:** Pod có `runtimeClassName: sandboxed`, nodeName đã được gán, Event `FailedCreatePodSandBox`.

**Nguồn ưu tiên:**

- Pod Events và kubelet log của đúng node;
- CRI/runtime handler logs, guest/VMM logs nếu sandbox runtime dùng VM;
- RuntimeClass object, node labels, containerd/CRI config do platform team xác minh;
- Image pull status và Node/Pod conditions;
- API audit nếu muốn biết ai đã đổi RuntimeClass/Pod template, không nhằm thay kubelet diagnostics.

**Không làm:** Xóa `runtimeClassName` để workload untrusted chạy tạm trên default runtime yếu hơn. Giữ fail-closed, khôi phục đúng runtime handler hoặc chuyển sang pool/trust tier đã được duyệt.

### 12.4. Một timeline mẫu để bàn giao ca

~~~text
Incident ID: INC-TRAINING-001 (synthetic)
Service / namespace: orders-api / training
Pod UID / container ID / Node: <collected values>
Time window UTC: 03:10 - 03:30

Observed:
  03:14 Deployment version changed in GitOps history.
  03:15 App error rate and HTTP 502 increased.
  03:15 No matching Pod restart found in current status.
  03:17 One API audit request list secrets -> 403 by KSA reporter.

Hypotheses:
  H1: Upstream payment provider degraded.
  H2: New application config increased timeout risk.
  H3: Separate security anomaly unrelated to payment 502.

Missing:
  Trace sampling gap; host logs not available; audit coverage unknown.

Next actions:
  Preserve evidence; verify provenance of rollout;
  compare canary and prior version without exposing secrets;
  review ServiceAccount activity separately.
~~~

Không trộn “root cause nghiệp vụ” và “anomaly an ninh” thành cùng một sự cố chỉ vì chúng xuất hiện trong cùng 5 phút.

## 13. Lab A — Docker: tách stdout, stderr, lifecycle và daemon logs

**Mục tiêu:** Tạo một container **không có đặc quyền**, phát log app giả lập ra stdout/stderr, quan sát exit status và Docker lifecycle events; hiểu vì sao `docker logs` không đồng nghĩa journal của Docker daemon.

**Điều kiện:** Docker Engine/CLI với quyền trên một **daemon local sandbox** và shell Bash/WSL/Linux/macOS. Không chạy trên Docker context production, không mount host path, không dùng Secrets. Image `busybox:1.36` được dùng cho lab; production phải pin digest đã duyệt.

### Bước 1. Preflight và chuẩn bị tên riêng

~~~bash
docker context show
docker version

# Xác nhận Docker context thuộc môi trường lab do bạn sở hữu.
LAB_CONTAINER="runtime-monitor-demo-$(date +%s)"
START_UTC="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

docker pull busybox:1.36
~~~

**Chú ý:** Nếu Docker context trỏ tới remote server hoặc daemon nhiều người dùng mà bạn không được phép thao tác, **dừng lab**. Không thay context bằng remote root daemon hoặc sửa logging driver để tạo bài thực hành.

### Bước 2. Tạo container non-root và phát bản ghi

~~~bash
docker create \
  --name "$LAB_CONTAINER" \
  --network none \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges=true \
  busybox:1.36 \
  sh -c '
    echo "{\"level\":\"INFO\",\"source\":\"app\",\"event\":\"request_started\",\"request_id\":\"req-demo-1\"}"
    echo "{\"level\":\"WARN\",\"source\":\"app\",\"event\":\"simulated_timeout\",\"request_id\":\"req-demo-1\"}" >&2
    echo "{\"level\":\"INFO\",\"source\":\"app\",\"event\":\"request_finished\",\"http_status\":504}"
    exit 17
  '

docker start "$LAB_CONTAINER"
RESULT="$(docker wait "$LAB_CONTAINER")"
printf 'Exit status from docker wait: %s\n' "$RESULT"
test "$RESULT" = "17"
~~~

**Kỳ vọng:** Container tạo/chạy/dừng, process thoát code 17 **do script cố ý**. Exit 17 không có nghĩa “Docker bị lỗi”; nó là exit code do process trả. Trong production, phải dựa vào app/Pod state và logic nghiệp vụ để diễn giải exit code.

### Bước 3. Xem stdout/stderr qua Docker logging driver

~~~bash
docker logs --timestamps "$LAB_CONTAINER"
docker inspect "$LAB_CONTAINER" \
  --format 'Name={{.Name}} Status={{.State.Status}} ExitCode={{.State.ExitCode}} LogDriver={{.HostConfig.LogConfig.Type}}'
~~~

**Kỳ vọng:** Có ba JSON lines của script, kèm timestamp do log interface bổ sung; dòng WARNING có nguồn stderr bên trong engine nhưng `docker logs` hiển thị cả hai stream (cách phân biệt stream trong output/collector phụ thuộc logging driver/API). `docker inspect` ghi ExitCode 17 và trạng thái exited.

**Giới hạn:** Nếu log driver không hỗ trợ Docker log readback hoặc log đã bị rotate/đẩy đi, `docker logs` có thể không trả đủ dữ liệu; không coi đó là chứng minh app chưa từng in log.

### Bước 4. Xem daemon lifecycle events trong cùng cửa sổ

~~~bash
END_UTC="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

docker events \
  --since "$START_UTC" \
  --until "$END_UTC" \
  --filter "container=$LAB_CONTAINER" \
  --format '{{.Time}} {{.Action}} {{.Actor.ID}}'
~~~

**Kỳ vọng:** Có thể thấy các actions như `create`, `start`, `die`, tùy daemon/event retention và timestamp precision. Nếu container được tạo và kết thúc trong cùng giây, có thể cần chọn cửa sổ `--since` rộng hơn. **Không** tự coi output trống là “không có lifecycle event”; daemon event storage có giới hạn.

Nếu lab host dùng systemd, chỉ khi bạn có quyền và thực sự cần phân tích daemon:

~~~bash
# Tùy chọn trên Linux host lab của bạn; có thể không tồn tại:
journalctl -u docker --since "10 minutes ago" --no-pager
~~~

Ba luồng đã khác nhau: JSON app logs, Docker daemon lifecycle events và host daemon journal. Không có lý do để chúng chứa cùng nội dung.

### Bước 5. Dọn tài nguyên theo tên riêng

~~~bash
docker rm "$LAB_CONTAINER"
~~~

Không dùng `docker system prune` hoặc `docker rm -f $(docker ps -aq)`. Không cần giữ container đã chết: lưu bằng chứng không nhạy cảm như exit code/log excerpts và xóa đúng đối tượng lab.

### Mẫu bảng kết quả

| Kiểm chứng | Dự kiến | Đánh giá |
| --- | --- | --- |
| stdout | `request_started` và `request_finished` | PASS nếu thấy cả hai |
| stderr | `simulated_timeout` được app in | PASS nếu thấy nội dung warning |
| Exit status | `17` | PASS nếu inspect/wait đúng |
| Lifecycle events | Có create/start/die trong window (nếu daemon còn event) | Nếu thiếu, ghi retention/window limitation |
| Daemon journal | Có thể có log infrastructure, không phải JSON app | Không bắt buộc khi host không cho phép |
| Credential handling | Không dùng token/Secret/host path | Bắt buộc PASS |

**Kết luận lab:** `docker logs` cho thấy thông điệp **process đã in**, `docker events` cho biết **vòng đời daemon quản lý**, và Docker host journal là **diagnostic của service**. Một nguồn không thể thay thế tất cả nguồn khác.

## 14. Lab B — kind: app logs, nhiều container, Events và Pod status

**Mục tiêu:** Trên cluster Kubernetes `kind` local, chạy một Pod có app container và sidecar container **không privileged**, xem log từng container, Pod UID/restart count, Events và hiểu giới hạn `kubectl logs --previous`.

**Điều kiện:** `kind`, Docker/engine hỗ trợ kind, `kubectl`, shell Bash, đủ tài nguyên tạo cluster. Không dùng cluster công ty, không tạo DaemonSet privileged, không mount host logs hoặc runtime socket.

### Bước 1. Tạo cluster độc lập, không trùng tên

~~~bash
set -euo pipefail
LAB_CLUSTER="runtime-log-sandbox"
CTX="kind-$LAB_CLUSTER"

if kind get clusters | grep -Fxq "$LAB_CLUSTER"; then
  echo "STOP: lab cluster already exists, do not overwrite" >&2
  exit 1
fi

kind create cluster --name "$LAB_CLUSTER"
kubectl --context "$CTX" get nodes -o wide
~~~

**Bảo vệ context:** `kind create cluster` có thể thay kubeconfig current context. Mọi lệnh Kubernetes tiếp theo đều khai `--context "$CTX"` để không tình cờ thao tác cluster khác.

### Bước 2. Tạo namespace PSA Restricted

~~~bash
cat > runtime-log-namespace.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: runtime-log-lab
  labels:
    owner: runtime-log-lab
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
YAML

kubectl --context "$CTX" apply -f runtime-log-namespace.yaml
kubectl --context "$CTX" get namespace runtime-log-lab --show-labels
~~~

Đây là namespace **trong kind local**. PSA có thể từ chối một Pod sai cấu hình trước runtime; trong production, thay namespace label là hành động cần RBAC/approval.

### Bước 3. Tạo Pod có hai luồng log

~~~bash
cat > runtime-log-pod.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: multi-container-logger
  namespace: runtime-log-lab
  labels:
    lab: runtime-monitoring
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: busybox:1.36
      command: ["sh", "-ec"]
      args:
        - |
          i=0
          while [ "$i" -lt 12 ]; do
            echo "{\"level\":\"INFO\",\"source\":\"api\",\"event\":\"heartbeat\",\"seq\":$i,\"request_id\":\"req-demo-k8s\"}"
            i=$((i + 1))
            sleep 2
          done
          echo "{\"level\":\"WARN\",\"source\":\"api\",\"event\":\"synthetic_retry\"}" >&2
          sleep 3600
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
    - name: sidecar
      image: busybox:1.36
      command: ["sh", "-ec"]
      args:
        - |
          echo "{\"level\":\"INFO\",\"source\":\"sidecar\",\"event\":\"started\"}"
          sleep 3600
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML

kubectl --context "$CTX" apply --dry-run=server -f runtime-log-pod.yaml
kubectl --context "$CTX" apply -f runtime-log-pod.yaml
kubectl --context "$CTX" -n runtime-log-lab wait \
  --for=condition=Ready pod/multi-container-logger --timeout=180s
~~~

**Kỳ vọng:** Một Pod Ready gồm `api` và `sidecar`; app viết heartbeat JSON, sidecar viết dòng startup. Pod `automountServiceAccountToken: false` và tất cả containers drop ALL capabilities, non-root, rootfs RO. Nếu Pod chưa Ready do image pull/node resources/PSA, dùng Events để tách lỗi, không tắt bảo vệ.

### Bước 4. Đọc từng container và phân biệt event source

~~~bash
kubectl --context "$CTX" -n runtime-log-lab logs \
  multi-container-logger -c api \
  --timestamps --tail=30

kubectl --context "$CTX" -n runtime-log-lab logs \
  multi-container-logger -c sidecar \
  --timestamps --tail=30

kubectl --context "$CTX" -n runtime-log-lab logs \
  multi-container-logger --all-containers=true \
  --timestamps --tail=50
~~~

**Kỳ vọng:** `api` có heartbeat và request_id cố định cho lab; `sidecar` chỉ chứa message của sidecar. Cùng Pod nhưng **container log streams khác nhau**. Log `--all-containers` hữu ích khi triage nhưng có thể cần thêm prefix/metadata ở collector để biết dòng nào thuộc container nào.

### Bước 5. Kiểm Pod identity, status và Kubernetes Events

~~~bash
kubectl --context "$CTX" -n runtime-log-lab get pod \
  multi-container-logger \
  -o jsonpath='{.metadata.uid}{" node="}{.spec.nodeName}{" phase="}{.status.phase}{"\n"}'

kubectl --context "$CTX" -n runtime-log-lab get pod \
  multi-container-logger -o json |
  jq -r '.status.containerStatuses[] |
    [.name,.containerID,(.restartCount|tostring),(.state|keys|join(","))] |
    @tsv'

kubectl --context "$CTX" -n runtime-log-lab get events \
  --sort-by=.lastTimestamp

kubectl --context "$CTX" -n runtime-log-lab describe pod \
  multi-container-logger
~~~

**Kỳ vọng:** Có Pod UID, nodeName, containerIDs và restartCount. Events có thể có Scheduled/Pulling/Started, nhưng **không bảo đảm** còn đủ do TTL/aggregation. Container log heartbeat không phải Event API và Event API không phải audit record của request tạo Pod.

### Bước 6. Khi nào `--previous` có ý nghĩa?

~~~bash
# Pod này không chủ đích crash, nên previous logs có thể không tồn tại.
# Chỉ kiểm để thấy thông báo thiếu previous instance:
kubectl --context "$CTX" -n runtime-log-lab logs \
  multi-container-logger -c api --previous --tail=10
~~~

Nếu command báo không có terminated previous instance, đó là **kết quả dự kiến** cho Pod chưa restart. **Không tạo crash/eviction trên cluster khác** để “bắt buộc” previous log có dữ liệu. Nếu cần thử crash, tạo một Pod khác trong sandbox với `restartPolicy: Always` và command thoát có chủ đích, nhưng phải tách lỗi ứng dụng khỏi kubelet/CRI.

### Bước 7. Dọn cluster theo đúng tên lab

~~~bash
kind delete cluster --name runtime-log-sandbox
~~~

Không dùng `kubectl delete pods --all -A` hoặc `docker system prune`. **Lab B không tự bật Kubernetes API audit**; vì vậy có thể thu được Events/Pod/app logs nhưng chưa có audit log control plane tương ứng. Lab C sẽ dùng audit records **giả lập**, không mạo nhận dữ liệu cluster thật.

## 15. Lab C — phân tích audit JSONL giả lập và tránh kết luận sai

**Mục tiêu:** Phân tích hai request API khác nhau — một request **403 Forbidden** khi ServiceAccount liệt kê Secrets và một request **201 Created** khi người dùng tạo Pod — bằng `jq`. Nhận diện `auditID`, `user.username`, `verb`, `objectRef`, timestamps và status; không cần token hay cluster.

**Điều kiện:** Bash, `jq` và quyền ghi trong thư mục **scratch cá nhân**, không phải thư mục repository/bài học. Các records hoàn toàn **synthetic**, dùng dải địa chỉ dành cho tài liệu và không chứa dữ liệu production.

### Bước 1. Tạo thư mục scratch và audit records giả lập

~~~bash
set -euo pipefail
LAB_DIR="$(mktemp -d /tmp/k8s-audit-training.XXXXXX)"
cd "$LAB_DIR"

cat > audit.jsonl <<'JSONL'
{"kind":"Event","apiVersion":"audit.k8s.io/v1","level":"Metadata","auditID":"demo-0001","stage":"ResponseComplete","requestURI":"/api/v1/namespaces/training/secrets","verb":"list","user":{"username":"system:serviceaccount:training:reporter","groups":["system:authenticated","system:serviceaccounts:training"]},"sourceIPs":["192.0.2.25"],"objectRef":{"resource":"secrets","namespace":"training","apiVersion":"v1"},"responseStatus":{"status":"Failure","reason":"Forbidden","code":403},"requestReceivedTimestamp":"2026-12-14T03:17:00Z","stageTimestamp":"2026-12-14T03:17:00.021Z"}
{"kind":"Event","apiVersion":"audit.k8s.io/v1","level":"Metadata","auditID":"demo-0002","stage":"ResponseComplete","requestURI":"/api/v1/namespaces/training/pods","verb":"create","user":{"username":"operator@example.invalid","groups":["system:authenticated"]},"sourceIPs":["198.51.100.18"],"objectRef":{"resource":"pods","namespace":"training","name":"demo-logger","apiVersion":"v1"},"responseStatus":{"status":"Success","code":201},"requestReceivedTimestamp":"2026-12-14T03:18:00Z","stageTimestamp":"2026-12-14T03:18:00.130Z"}
JSONL

jq -e . audit.jsonl >/dev/null
echo "PASS: both synthetic JSONL records parse"
~~~

`auditID` trong lab chỉ là string đại diện, **không phải định danh UUID thật do API server cấp**. Không gửi file này vào SIEM production hoặc giả mạo nó là evidence sự cố.

### Bước 2. Xem quyết định API theo principal

~~~bash
jq -r '
  [
    .auditID,
    .stage,
    .user.username,
    .verb,
    (.objectRef.namespace // "-"),
    (.objectRef.resource // "-"),
    (.objectRef.name // "-"),
    ((.responseStatus.code // 0) | tostring)
  ] | @tsv
' audit.jsonl
~~~

**Kỳ vọng:**

~~~text
demo-0001  ResponseComplete  system:serviceaccount:training:reporter  list    training  secrets  -            403
demo-0002  ResponseComplete  operator@example.invalid                 create  training  pods     demo-logger  201
~~~

Định dạng tab thực tế khác khoảng trắng hiển thị ở minh họa. `403` và `201` là kết quả của **hai request độc lập**, không phải “403 rồi 201 trong một request”.

### Bước 3. Chỉ lấy các request bị từ chối

~~~bash
jq -r '
  select(.responseStatus.code == 403) |
  [.auditID, .user.username, .verb, .objectRef.resource, .requestURI] |
  @tsv
' audit.jsonl
~~~

**Kỳ vọng:** Chỉ có `demo-0001`. Câu hỏi điều tra: “SA reporter có quyền gì, Pod nào dùng token, có egress hoặc API calls khác trong window không?”. Không kết luận token chưa bị lộ chỉ vì request bị từ chối.

### Bước 4. Kiểm một record không chứa request/response body

~~~bash
jq -r '
  [.auditID,
   (has("requestObject") | tostring),
   (has("responseObject") | tostring),
   .level] | @tsv
' audit.jsonl
~~~

**Kỳ vọng:** `false` cho cả `requestObject` và `responseObject` vì hai record được xây ở level `Metadata`. **Lưu ý:** Thấy `Metadata` trong hai dòng giả lập không chứng minh audit policy production đang ở Metadata; phải xem cấu hình thật hoặc sample có provenance.

### Bước 5. Không suy diễn “người dùng thực”

Giả sử attacker copy ServiceAccount token và gọi API từ một máy ngoài cluster. API audit vẫn có thể ghi username của **ServiceAccount** mà token đại diện. `sourceIPs`, userAgent, requestURI và time là manh mối, không phải bằng chứng chắc chắn người điều khiển. Để quy kết phải kết hợp token lifecycle, workload/node network, cloud STS, app/CRI logs và sự kiện triển khai.

### Bước 6. Dọn đúng thư mục scratch

~~~bash
# Chỉ sau khi đã đối chiếu đường thư mục do mktemp cấp:
printf 'Lab scratch directory: %s\n' "$LAB_DIR"

# Không dùng rm -rf trên biến rỗng hoặc đường tùy ý.
if [ -n "$LAB_DIR" ] &&
   [ -d "$LAB_DIR" ] &&
   [ "$(basename "$LAB_DIR" | cut -c1-19)" = "k8s-audit-training." ]; then
  rm -f "$LAB_DIR/audit.jsonl"
  rmdir "$LAB_DIR"
fi
~~~

**Tiêu chí PASS:** Hai records parse, `403` lọc đúng một record, `201` biểu diễn một request riêng, không có bodies/tokens và người học giải thích được **identity trong audit ≠ người điều khiển thực**.

## 16. Lab D — kiểm tra bằng chứng thực tế chỉ đọc trên cluster đã cấp quyền

**Mục tiêu:** Kiểm namespace, Pod, Events, logs và quyền RBAC hiện có để hiểu **nguồn nào đang khả dụng**. Lab này không cố bật audit backend/control plane logging, không cài DaemonSet, không sửa Pod, không lấy secret.

**Điều kiện:** `kubectl` ở context đã được người vận hành phê duyệt. Nếu chỉ có quyền trong một namespace, giữ nguyên phạm vi; không xin cluster-admin chỉ để làm bài.

### Bước 1. Xác minh context và quyền API

~~~bash
NS="APPROVED_NAMESPACE"

kubectl config current-context
kubectl auth whoami

kubectl auth can-i get pods -n "$NS"
kubectl auth can-i list events -n "$NS"
kubectl auth can-i get pods/log -n "$NS"
kubectl auth can-i create pods/exec -n "$NS"
kubectl auth can-i get secrets -n "$NS"
~~~

**Kỳ vọng:** Mỗi `can-i` trả yes/no, nếu API và credentials hỗ trợ. `no` cho `get secrets` hoặc `pods/exec` có thể là **điều kiện bảo mật mong muốn**; không nâng quyền. Nếu `auth whoami` không có trên phiên bản client/server, ghi “không xác minh principal bằng lệnh này”.

### Bước 2. Kiểm log và Events của Pod đã được chỉ định

~~~bash
NS="APPROVED_NAMESPACE"
POD="APPROVED_POD_NAME"
CONTAINER="APPROVED_CONTAINER"

kubectl get pod -n "$NS" "$POD" -o wide
kubectl describe pod -n "$NS" "$POD"
kubectl get events -n "$NS" --sort-by=.lastTimestamp

# Không in environment hoặc Secret.
kubectl logs -n "$NS" "$POD" -c "$CONTAINER" \
  --timestamps --since=15m --tail=100
~~~

Nếu `get pods/log` trả no, **bỏ bước logs** và báo RBAC limitation. Nếu log chứa PII/token, **không copy sang ticket hoặc cửa sổ chia sẻ công khai**; dùng redact/export approved system.

### Bước 3. Kiểm Pod UID, container restarts và node

~~~bash
kubectl get pod -n "$NS" "$POD" -o json |
  jq '{
    namespace: .metadata.namespace,
    name: .metadata.name,
    uid: .metadata.uid,
    node: .spec.nodeName,
    phase: .status.phase,
    containerStatuses: [
      .status.containerStatuses[]? |
      {name, containerID, restartCount, state, lastState}
    ]
  }'
~~~

**Giải thích:** UID giúp không lẫn Pod tái tạo; restartCount/lastState giúp quyết định có thử `kubectl logs --previous`. Các trường trạng thái runtime **không** cung cấp business request trace hoặc API audit.

### Bước 4. Đánh giá API audit coverage mà không tự đọc file control plane

Chỉ dùng nguồn đã được tổ chức cung cấp:

1. Platform owner xác nhận audit backend đã được bật cho cluster và API version.
2. Kiểm audit policy version/levels/stages (nếu được cấp tài liệu hợp lệ).
3. Query bằng SIEM/cloud audit viewer được cấp quyền với bộ lọc namespace, time, resource; **không tải raw Secret payload**.
4. Tìm API request mà bạn có cơ sở biết đã xảy ra (ví dụ user được phép GET Pod metadata). `ResponseComplete` có thể xuất hiện nếu rule và sink capture nó.
5. Nếu không thấy record, kiểm ingestion delay, audit policy exclude, backend loss/retention và query permission; không kết luận “không có API calls”.

Không áp audit policy hoặc restart API server trong bài này; đó là thay đổi cấp cluster của platform team.

### Bước 5. Bảng kết quả không gây lộ bí mật

| Nguồn | Có quyền quan sát? | Có records trong time window? | Coverage/giới hạn |
| --- | --- | --- | --- |
| Container logs | yes/no | Có/không/chưa kiểm | stdout/stderr, đúng Pod UID/container |
| Events API | yes/no | Có/không/chưa kiểm | TTL và aggregation |
| Kubelet/CRI logs | Theo platform owner | Có/không/chưa kiểm | Node/host permission |
| Host/kernel/LSM | Theo platform owner | Có/không/chưa kiểm | OS/LSM/sensor support |
| API audit | Theo platform owner | Có/không/chưa kiểm | Policy/backend/stages/retention |
| App traces/metrics | Theo owner | Có/không/chưa kiểm | Sampling/trace coverage |

**Tiêu chí PASS:** Không thay đổi tài nguyên cluster; các trường hợp không có quyền được ghi rõ; phân biệt được nguồn thực sự có record với nguồn **chưa được cấu hình hoặc chưa được cấp quyền**. Không kết luận “cấu hình an toàn” chỉ vì dashboard trống.

## 17. Thiết kế detection & alert: tránh nhiều log nhưng ít tín hiệu

### 17.1. Tín hiệu có ích cho DevSecOps container

| Phát hiện | Nguồn ưu tiên | Kịch bản hợp lý | False positive cần kiểm |
| --- | --- | --- | --- |
| ServiceAccount bị deny `get/list secrets` nhiều lần | Kubernetes API audit | Token misuse, RBAC probing | Controller được triển khai sai quyền |
| Actor tạo/sửa ClusterRoleBinding nguy hiểm | API audit + GitOps | Privilege escalation hoặc thay đổi không được duyệt | Thay đổi release được approve |
| User mở `pods/exec` ngoài change window | API audit + IAM/SSO | Interactive access bất thường | Break-glass đã được phê duyệt |
| Namespace PSA label bị hạ | API audit + namespace inventory | Bypass admission guardrail | Maintenance exception có TTL |
| Pod mới privileged/hostPath/socket | Admission, PodSpec inventory, runtime monitoring | Host exposure/lateral movement | CNI/CSI agent có exception hẹp |
| Container restart rate tăng | Pod status/kubelet/metrics | Crash-loop, cấu hình lỗi, exploit impact | Planned rolling upgrades |
| App 5xx/p99 tăng sau deploy | App logs/traces/metrics | Regressions, downstream failure | Traffic burst, dependency outage |
| Runtime sandbox failures tăng | Events + kubelet/CRI logs | Handler/guest/CNI misconfig | Node pool rolling upgrade |
| Host OOM/LSM denial tăng | Kernel/host audit/metrics | Resource abuse hoặc truy cập cấm | Stress test được phê duyệt |
| Logging agent stopped/queue full | Collector telemetry | Blind spot, evidence loss | Planned maintenance có kiểm soát |

### 17.2. Detection logic tham khảo — không triển khai nguyên xi

~~~text
RULE SA_SECRET_ENUMERATION:
  SOURCE kubernetes_api_audit
  MATCH verb IN ["get", "list", "watch"]
  AND objectRef.resource == "secrets"
  GROUP BY cluster_id, user.username, objectRef.namespace
  WINDOW 5 minutes
  ALERT IF unusual burst OR denied attempts above approved baseline
  ENRICH WITH service_account_owner, Pod UID, token usage audit

RULE PSA_DOWNGRADE:
  SOURCE api_audit + namespace live-state/GitOps diff
  MATCH resource == "namespaces" AND verb IN ["patch", "update"]
  CONFIRM pod-security.kubernetes.io/enforce changed to weaker level
  ALERT IF not covered by approved change/exception

RULE RUNTIME_OBSERVABILITY_GAP:
  SOURCE collector_health_metrics
  ALERT IF ingestion missing, queue drops high, node logs unavailable
  ANNOTATE incident timeline WITH coverage gap
~~~

Đây là pseudocode để thiết kế detector, không phải YAML rule cho Falco, Sigma hay SIEM cụ thể. Cần bổ sung schema chuẩn, threshold có baseline, sampling, suppressions, nguồn allowlist **được quản trị** và data access checks.

### 17.3. Negative test không dùng hành vi nguy hiểm

Thay vì thực sự thử lấy Secret production, có thể:

- Dùng **audit records giả lập** của Lab C để unit-test parser/detector trong môi trường CI riêng;
- Dùng namespace sandbox và principal được ủy quyền hỏi `kubectl auth can-i get secrets` (authorization review) để kiểm RBAC mà không đọc payload;
- Dùng server-side dry-run trên cluster kind cho Pod vi phạm PSA, xác minh reason `Forbidden/violates PodSecurity` mà không tạo Pod privileged thật;
- Tạo app logs vô hại có request IDs giả để thử parser, timestamp và routing.

**Giới hạn:** `kubectl auth can-i` không tạo cùng audit event `get secrets` như một request GET thật; dry-run denial cũng khác event của Pod thật được tạo. Khi báo cáo, nêu rõ test đang xác minh **detector/policy nào**, không lẫn “đã test authorization” với “đã test SIEM nhận audit production”.

### 17.4. Phân biệt high-confidence với high-volume

Chỉ số “500 lỗi app” có thể cần on-call SRE. Một `patch clusterrolebindings` bởi principal lạ có thể cần Security ngay cả khi hệ thống không có lỗi. Tách severity:

- **Critical:** thay đổi quyền/control-plane, host escape/secret exfil có bằng chứng và scope rõ.
- **High:** lặp lại API denial đáng ngờ, Pod mới có quyền host trái baseline, các blind spots quan trọng.
- **Medium/Info:** app restart, image pull, audit policy warn, nhưng không có dấu hiệu vượt quyền.

Đây là ví dụ phân loại; severity thật phụ thuộc tài sản, threat model, confidence, business impact và tổ chức. Đừng báo critical chỉ vì một dòng `WARN` trong stderr.

## 18. Incident response và bảo toàn chuỗi bằng chứng

### 18.1. Playbook theo thứ tự an toàn

1. **Xác định mục tiêu:** cluster/namespace/service, Pod UID, Node, container ID, người chịu trách nhiệm, khoảng thời gian UTC.
2. **Giữ dữ liệu dễ mất:** app logs gần đây, `kubectl logs --previous` nếu có, Kubernetes Events/Pod status, Node journal/CRI logs theo quyền, audit backend và runtime sensor alerts.
3. **Kiểm provenance:** mỗi file/record lấy từ đâu, query/filter gì, ingestion timestamp, collector version, access controls, hash nếu quy trình yêu cầu.
4. **Ghép timeline:** dùng auditID cho API calls, Pod UID/container ID cho lifecycle, request_id/trace_id cho app flow; ghi clock skew và missing windows.
5. **Phân loại sự cố:** lỗi app/registry/scheduling, credential misuse, privileged Pod, host compromise, data access hay nhiều sự cố song song.
6. **Khoanh vùng có phê duyệt:** giảm egress, hạn RBAC, cô lập Pod/node, rotate credentials theo runbook; đánh giá tính sẵn sàng trước khi xóa/drain.
7. **Khôi phục:** redeploy từ image digest đáng tin, sửa PodSecurity/NetworkPolicy/IAM, patch runtime/node nếu cần; không đơn thuần xóa logs.
8. **Kiểm lại:** negative tests, alert pipeline health, audit coverage, token/session revocation, behavior sau recovery.
9. **Hậu kiểm:** root cause, timeline, coverage gap, thay đổi logging policy, quy trình incident response và owner/ETA remediation.

### 18.2. Bảo toàn evidence thay vì sao chép tràn lan

Nên lưu:

~~~text
Case: IR-TRAINING-002
Collection source: kubectl logs / central SIEM / K8s API audit / node journal
Collector & identity: authorized platform/Security account
Collected at UTC: ...
Source time range UTC: ...
Cluster/namespace/Pod UID/Node/container ID: ...
Exact query/filter (without secrets): ...
Hash of evidence artifact: ... (if required)
Storage location: approved restricted evidence system
Access control + retention: ...
Known gaps: audit not enabled for ..., node log rotated at ..., clock skew ...
~~~

Không cần lưu nguyên JWT/cookie, private key hoặc Secret value để chứng minh có request denial. Nếu phải giữ dữ liệu cực nhạy cho điều tra pháp lý, áp quy trình vault/encrypted evidence riêng và hạn quyền theo need-to-know.

### 18.3. Lựa chọn hành động theo lớp lỗi

| Quan sát | Hành động thường phù hợp | Điều không nên làm |
| --- | --- | --- |
| App stack trace lộ secret | Rotate/revoke, sửa logger, xử lý copies | Chỉ xóa line rồi coi an toàn |
| Node journal có runtime crash | Điều tra node/CRI, drain có phê duyệt, fix image/handler | Tắt seccomp hoặc chạy privileged để chữa |
| API audit cho thấy RoleBinding mở quyền | Review actor/change, revoke theo incident, audit lateral use | Quy kết ngay một developer không có bằng chứng |
| Kubernetes Events mất do TTL | Tăng monitoring/central retention theo quy trình | Tự bịa events cũ hoặc nói chưa từng xảy ra |
| Log collector unavailable | Tạo coverage alert, phục hồi sink/queue, giảm risk window | Coi dashboard trống là workload sạch |
| API audit bị disable | Điều tra change/health, khôi phục policy, audit gap | Bật RequestResponse cho mọi Secret để “ghi đủ” |

### 18.4. Trách nhiệm phối hợp

- **Application owner:** business errors, structured log schema, request traces, redaction và logging volume.
- **Platform/SRE:** kubelet/CRI/node health, CNI/CSI, log shipping, time sync, capacity/retention.
- **Security:** API audit policy, SIEM detections, log data classification, credential compromise response, escalation.
- **IAM/compliance:** quyền truy cập audit/archive, retention, incident legal hold và deletion.

Một đội không nên dùng quyền quản trị host để bỏ qua phân tách nhiệm vụ nếu chỉ cần đọc app logs theo RBAC.

## 19. Checklist production: “có log” chưa đủ để “có khả năng điều tra”

| Nhóm kiểm soát | Điều kiện PASS | Bằng chứng nên lưu |
| --- | --- | --- |
| App logging | Structured fields, severity, timestamp UTC, request/trace IDs | Schema, sanitized sample, test |
| Log safety | Không token/password/raw Secret/PII ngoài policy | CI tests, redaction configuration |
| stdout/stderr | Process logs đi vào CRI/engine đúng container | Runtime test với app/sidecar |
| Container identity | Collector gắn Pod UID, container ID/name, node, cluster | Enriched sample + provenance |
| Multi-container | Có cách phân biệt sidecar/init/app | Per-container log query |
| Restart visibility | Có previous logs khi còn, central retention vượt node rotation | Crash test sandbox và query |
| Rotation | Size/files/ephemeral-storage limit, không lấp đầy node | Kubelet/CRI config, capacity alerts |
| Runtime daemon | Thu được kubelet/CRI diagnostics theo node pool | Node logging configuration |
| Host/kernel/LSM | Có OOM/security denials khi được hỗ trợ | Audited sensor/journal coverage |
| Kubernetes Events | Thu thập event stream nếu cần lịch sử > TTL | Exporter config + retention |
| API audit enabled | Audit policy đúng scope/levels, backend thật sự hoạt động | Control-plane config + audit sample |
| Audit sensitivity | Không lưu Secret/token bodies; hạn RequestResponse | Policy rules, data protection review |
| Actor attribution | Có user/verb/namespace/objectRef/status/auditID | Audit record sample đã redacted |
| Long-running API | Có plan cho `ResponseStarted` và stage omissions | Audit stage coverage test |
| API access to logs | `pods/log` chỉ cấp đúng người/nhóm | RBAC check + access review |
| Log collector RBAC | Agent ít quyền, host mounts hạn chế | ServiceAccount/PodSpec inventory |
| Transport/storage | TLS, encryption, backend ACL, tamper evidence khi cần | Config/audit/access tests |
| Retention | Hot/cold retention phù hợp incident/compliance | Approved schedule and deletion tests |
| Pipeline health | Alert mất ingestion, parser errors, queue drops, lag | Dashboard + test alert |
| Correlation | Tách source timestamp/ingest timestamp, Pod UID và trace ID | Example incident timeline |
| Detection | Có test logic cho API RBAC/PSA/Secret events và OOM | Detection-as-code tests |
| CI/CD | Image digest/SBOM/provenance gắn với version log | Deployment evidence |
| Runtime incidents | Runbooks liên kết app→CRI→node→audit, có owner | Incident drill và results |
| Privileged access | Không lạm dụng hostPath/socket để đọc logs | Admission policy và exception audit |
| Coverage gaps | Có inventory cluster/node không phát log hoặc sink chưa bật | Gap register, owner, remediation |

**Điều kiện nghiệm thu:** Người học phải chứng minh ít nhất **bốn nguồn** khác nhau bằng giải thích và ba loại bằng chứng lab (app/container stdout, lifecycle/Events, audit record giả lập), biết nơi thực sự có quyền truy cập; giải thích được vì sao thiếu data không phải “không có sự kiện”, và phân biệt audit API với runtime telemetry.

## 20. Câu hỏi tự đánh giá và bài tập tình huống

### 20.1. Câu hỏi kiến thức

**Câu 1.** Một ứng dụng viết dòng JSON `{"level":"ERROR","request_id":"x"}` ra stderr. Đó là application log, Docker daemon log hay Kubernetes API audit?

**Câu 2.** Container chưa được kubelet khởi tạo vì `FailedCreatePodSandBox`. Có nên kỳ vọng `kubectl logs` của app có đủ stack trace không?

**Câu 3.** Trong một file log dạng CRI, ký hiệu `stdout F` có nghĩa HTTP request của app đã thành công không?

**Câu 4.** Khác biệt giữa `docker logs` và `docker events` là gì?

**Câu 5.** Trên Kubernetes, `kubectl logs --previous` dùng khi nào và vì sao có thể thiếu dữ liệu?

**Câu 6.** Một Pod có ba container; tại sao không dùng một dòng app log để đại diện cho toàn Pod?

**Câu 7.** Một Event `FailedScheduling` có cung cấp danh tính user đã tạo Deployment hay không?

**Câu 8.** Kubernetes API audit ghi `verb=list`, `resource=secrets` và `responseStatus.code=403`. Kết luận tối thiểu được phép là gì?

**Câu 9.** Một ServiceAccount username xuất hiện trong API audit. Có thể khẳng định request được process trong Pod hiện tại thực hiện không?

**Câu 10.** Audit level `Metadata` khác `RequestResponse` ở điểm nào và vì sao Secrets cần thận trọng?

**Câu 11.** `auditID` có phải cùng loại ID với application `trace_id` không?

**Câu 12.** Kubernetes API audit có ghi toàn bộ transcript các lệnh shell sau khi user chạy `kubectl exec` không?

**Câu 13.** Vì sao API audit và Kubernetes Events có chính sách retention/coverage khác nhau?

**Câu 14.** Một dòng app log có `pod_name`. Nó có đáng tin tương đương Pod UID do API/kubelet cung cấp không?

**Câu 15.** Container exit code 137 có luôn là bằng chứng kernel OOM-kill không?

**Câu 16.** Một namespace không thấy `kubectl get events` nào trong 24 giờ. Có chứng minh không xảy ra thay đổi Pod không?

**Câu 17.** Tại sao một user được quyền `get pods/log` có thể thấy dữ liệu nhạy cảm dù không có `get secrets`?

**Câu 18.** Vì sao không bật audit `RequestResponse` cho mọi tài nguyên chỉ để phục vụ forensics?

**Câu 19.** Nếu trung tâm SIEM không nhận log trong 30 phút, kết luận về việc attacker có hoạt động gì trong khoảng đó là gì?

**Câu 20.** Để điều tra `BackOff` do container crash, nên lấy những nguồn nào trước?

**Câu 21.** Vì sao một runtime sandbox như Kata/microVM có thể làm host eBPF sensor khó thấy process bên trong guest?

**Câu 22.** Một API audit response status code 201 chứng minh Pod sẽ được scheduler và runtime chạy Ready chưa?

**Câu 23.** Một app log chứa JWT đã hết hạn hôm qua; có thể coi không có rủi ro và không cần xử lý log store không?

**Câu 24.** Nếu đồng hồ Node A nhanh hơn Node B 3 giây và collector backlog 15 giây, điều tra sự kiện bằng timestamp phải làm gì?

### 20.2. Đáp án gợi ý

1. **Application log** do process phát ra, được container logging thu nhận qua stderr; không phải Docker daemon diagnostics hay API server audit.
2. **Không.** Process chưa start nên cần Pod Events và kubelet/CRI/CNI logs; stdout/stderr app có thể trống.
3. **Không.** `F` là full record framing trong CRI log, không phải success status của app.
4. `docker logs` đọc stdout/stderr theo logging driver; `docker events` thể hiện lifecycle/action của daemon.
5. Khi muốn log của instance container ngay trước restart; có thể thiếu vì chưa restart, log rotation, Pod/node mất, retention/config.
6. Mỗi container có stdout/stderr stream và lifecycle riêng; phải xác định đúng container name/ID, bao gồm init/sidecars khi điều tra.
7. **Không đầy đủ.** Event mô tả scheduler decision; API audit/GitOps mới giúp truy nguyên actor tạo/sửa resource.
8. Một API request cụ thể liệt kê Secrets bị deny (thường Forbidden); không kết luận KSA token chưa bị chiếm hoặc không có quyền khác.
9. **Không.** Token có thể bị copy và dùng nơi khác; cần đối chiếu Pod UID, credential lifecycle, sourceIPs, network, audit và session.
10. Metadata không lưu request/response object bodies; RequestResponse có thể chứa bodies nhạy cảm, bao gồm Secret values/tokens nếu không hạn.
11. **Không.** AuditID định danh API request; trace ID liên kết spans/request của ứng dụng, cần correlation riêng.
12. **Không.** Audit có thể ghi việc mở/khởi tạo exec subresource, không tự ghi mọi lệnh gõ sau đó.
13. Events có TTL/aggregation và phát bởi controllers/kubelet; API audit do API server theo policy/backend, scope và retention tách biệt.
14. **Không.** App tự khai Pod name có thể bị giả/spoof; Pod UID từ collector/API đáng tin hơn cho lifecycle identity.
15. **Không.** Exit code 137 là process bị SIGKILL trong nhiều trường hợp; kiểm Pod terminated reason, OOM/cgroup metrics và kernel/kubelet evidence.
16. **Không.** Event TTL/permissions/aggregation/collector gaps có thể làm trống truy vấn; kiểm Pod history, GitOps/API audit và logs khác.
17. App có thể vô tình in token/PII vào stdout; người đọc logs thấy nội dung dù không được đọc Secret API trực tiếp.
18. Tốn dung lượng, hiệu năng và có thể lưu raw Secret/PII/authorization payload; cần data minimization và role-based access.
19. **Chưa biết.** Đó là coverage gap; cần phục hồi pipeline, tìm audit ở nguồn thay thế và ghi uncertainty.
20. `kubectl describe pod`/Events, container logs hiện tại/`--previous`, terminated state/restart count, kubelet/CRI và host/cgroup metrics nếu cần.
21. Guest kernel/VMM có process/kernel boundary riêng; host sensor có thể không có visibility syscall/guest process tương đương Linux container.
22. **Chưa.** API 201 cho biết create object thành công; scheduler, image pull, kubelet/runtime, probes và app startup xảy ra sau đó.
23. **Vẫn phải xem xét.** Credential có thể đã bị copy khi còn hiệu lực và log/archive có nhiều bản sao; xác minh expiry, revoke/rotation và downstream sessions.
24. Giữ event_time và ingest_time, ghi clock skew, dùng Pod UID/auditID/trace IDs, so source order và tránh kết luận dựa vào timestamp đơn độc.

### 20.3. Bài tập tình huống tổng hợp

Một service `inventory-api` thuộc namespace `production` bắt đầu trả nhiều HTTP 503. Trong 10 phút gần đó:

~~~text
03:14:00  GitOps: new Deployment image digest approved
03:14:03  API audit: user ci-deployer patch deployments -> 200
03:14:08  Kubernetes Event: Scheduled Pod inventory-api-xyz
03:14:12  Container stdout: app started version 2.4
03:14:30  App log: upstream db connection timeout, req-demo-001
03:14:33  Metric: HTTP 503 rate rises
03:17:00  API audit: SA inventory-reader get secrets -> 403
03:18:00  Kubelet Event: BackOff restarting container app
03:18:02  Host journal: no OOM entry available in current query
~~~

Hãy viết một đoạn incident note trả lời:

1. Những dòng nào là **application**, **CRI/container**, **Events**, **API audit**, **host** và **metrics**?
2. Dòng `API audit ci-deployer patch deployments→200` chứng minh gì, chưa chứng minh gì?
3. `inventory-reader get secrets→403` có chắc là nguyên nhân 503 không? Vì sao?
4. Sau `BackOff`, lệnh read-only nào nên chạy để lấy previous container logs?
5. “Không có OOM entry” có đủ để loại giả thuyết OOM chưa?
6. Những dữ liệu nào tuyệt đối không đưa nguyên văn lên ticket công khai?
7. Hai hành động đầu tiên nên làm để giảm tác động mà không nới SecurityContext/NetworkPolicy?

**Đáp án định hướng:** GitOps/audit là deployment context; Event Scheduled/BackOff là Kubernetes state; stdout là container stream chứa app startup; timeout là application log; 503 rate là metrics; host journal chỉ có giới hạn của query. API audit 200 không chứng minh Pod Ready hoặc app khỏe. 403 là một anomaly cần điều tra riêng; chưa đủ liên hệ nhân quả với HTTP 503. Lấy `kubectl logs -n production POD -c app --previous` theo RBAC. Không loại OOM nếu source/retention chưa đầy đủ. Giữ token/headers/PII ngoài ticket; xác nhận rollout & app/backend traces, cân nhắc rollback **release ứng dụng đã được duyệt** nếu evidence chỉ ra regression, đồng thời điều tra SA anomaly riêng.

## 21. Tài liệu tham khảo

### Kubernetes: logs, Events, API audit

- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): stdout/stderr, node logging, CRI, kubelet, rotation và cluster-level logging.
- [Kubernetes — kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/): `--previous`, `--timestamps`, `--tail`, `--since`, multi-container flags.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): audit policy levels, stages, backends và các rủi ro RequestResponse.
- [Kubernetes — Audit Event API](https://kubernetes.io/docs/reference/config-api/apiserver-audit.v1/): schema audit events/policy, fields và request stages.
- [Kubernetes — Event API](https://kubernetes.io/docs/reference/kubernetes-api/cluster-resources/event-v1/): Event objects của Kubernetes.
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): logs, status, Events và chẩn đoán lỗi.
- [Kubernetes — Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/): nguyên nhân eviction và Node conditions.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): Pod status, container states/restarts và conditions.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): phân quyền `pods/log`, `pods/exec`, Secrets và resource khác.
- [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): tránh lộ credential qua logs/mount.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): bảo vệ collector/workloads bằng restricted security settings.
- [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/): vai trò CRI runtime và kubelet.

### Docker, hệ điều hành và observability

- [Docker — Container logs](https://docs.docker.com/engine/logging/): stdout/stderr, logging drivers, retention và các điều kiện `docker logs`.
- [Docker — docker container logs CLI](https://docs.docker.com/reference/cli/docker/container/logs/): truy vấn log container theo driver.
- [Docker — docker system events CLI](https://docs.docker.com/reference/cli/docker/system/events/): daemon event stream.
- [Docker — View daemon logs](https://docs.docker.com/engine/daemon/logs/): chẩn đoán Docker Engine daemon, khác application logs.
- [OpenTelemetry — Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/): timestamp, observed time, severity, body, attributes và trace correlation.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): field naming và liên kết service/trace/logs.
- [Linux — systemd journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html): đọc journal theo unit/time window khi node OS hỗ trợ.
- [Linux — auditd](https://linux-audit.com/): tổng quan Linux audit; dùng tài liệu hệ điều hành/nhà cung cấp để cấu hình chính xác.
- [Falco — Runtime Security](https://falco.org/docs/): ví dụ hệ thống detection runtime; tùy sensor/container/guest visibility.
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): cluster sandbox để thực hành.

**Hướng học tiếp:** Kết nối bài này với *workload identity* (ServiceAccount token và audit attribution), *Pod Security* (process/capabilities/LSM), *container networking* (egress/traces), *secrets* (log redaction) và *incident response* (containment, rotation, forensic preservation). Khi triển khai công nghệ cụ thể, kiểm phiên bản Kubernetes, Docker/CRI, collector, node OS và cloud audit service thực tế.

---

**Điểm cốt lõi:** **Application log** trả lời “code đã ghi nhận điều gì”; **container/CRI log** giữ stdout/stderr của đúng container; **runtime/kubelet và host/kernel logs** giải thích những sự kiện tạo, chạy, dừng hoặc bị chặn ở node; **Kubernetes Events** mô tả diễn biến vận hành có TTL; **Kubernetes API audit** cho biết principal nào yêu cầu API operation nào và kết quả theo audit policy. Không nguồn nào là “sự thật toàn diện”. Hãy ghép theo Pod UID/container ID, auditID, request/trace ID và timestamps có độ tin cậy rõ, bảo vệ token/PII, quan sát được độ trễ/mất log và luôn báo cáo khoảng thiếu bằng chứng trước khi kết luận sự cố container.







