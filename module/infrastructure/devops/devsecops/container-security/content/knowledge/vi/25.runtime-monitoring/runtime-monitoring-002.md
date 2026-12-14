# Thu thập sự kiện thực thi, tệp, mạng và nâng quyền

> **Chương:** Giám sát runtime  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY  
> **Phạm vi:** Linux container runtime, Docker/containerd/Kubernetes, tiến trình và `exec`, filesystem, socket/network flows, Linux credential/capability changes, audit/eBPF/LSM telemetry, Kubernetes API audit, detection và incident response.  
> **An toàn thực hành:** Chỉ quan sát tài nguyên mà người học được phép truy cập; ưu tiên dữ liệu giả lập và lệnh đọc. Không cài eBPF/audit/DaemonSet đặc quyền lên production, không cố khai thác container escape, không ghi credential hoặc nội dung tệp nhạy cảm vào log. Tên cluster, image, địa chỉ IP và dữ liệu trong ví dụ đều là giả định.

Một container có thể khởi chạy từ image đã quét CVE, dùng user không phải root và qua admission policy mà vẫn xảy ra sự cố sau khi chạy: ứng dụng bị khai thác rồi mở shell, đọc nhầm tệp bí mật, tạo kết nối lạ hoặc nhận thêm quyền từ cấu hình runtime. **Runtime monitoring** giúp phát hiện hành vi đó bằng những sự kiện phát sinh ở host kernel, container runtime, network plane, API server và các hệ thống liên quan.

Với chủ đề **“Thu thập sự kiện thực thi, tệp, mạng và nâng quyền”**, mục tiêu không phải bật một công cụ rồi kết luận đã nhìn thấy mọi hành vi. Hệ thống cần biết **đúng sự kiện nào được thu thập, nguồn nào quan sát, ngữ cảnh Pod/container/identity nào được gắn kèm, mất mát/độ trễ nào có thể xảy ra, dữ liệu nào bị che giấu và cảnh báo nào đủ bằng chứng để xử lý**.

Hãy hình dung một workload web bình thường chỉ cần thực thi một binary server, đọc vài tệp cấu hình và gọi một database đã biết. Nếu đột nhiên nó tạo process shell, ghi vào thư mục nhạy cảm, kết nối tới IP ngoài baseline hoặc gọi Kubernetes API bằng token không mong đợi, đó là tín hiệu cần điều tra. Tuy nhiên, một lần `execve` hoặc `connect` riêng lẻ **chưa chứng minh bị tấn công**: init process, shell healthcheck, package update, TLS reconnect, DNS hoặc debug được phê duyệt cũng có thể tạo sự kiện tương tự.

**Nguyên tắc xuyên suốt:** Thu thập dữ liệu ở đúng tầng, giảm dữ liệu nhạy cảm, tương quan theo thời gian và danh tính, thiết lập baseline theo workload, thử cả trường hợp phát hiện lẫn không phát hiện và không coi “không có alert” là bằng chứng “không có hoạt động”.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt runtime telemetry với application logs, Kubernetes API audit và network flow logs.
2. Mô tả đường đi từ Linux syscall/tracepoint/audit event tới sensor, enrichment, queue, detection engine, SIEM và incident ticket.
3. Phân loại các tín hiệu **process execution**, **file activity**, **network activity** và **privilege/credential changes**.
4. Phân biệt hành vi được *yêu cầu* (ví dụ gọi `execve`) với hành vi *thực sự thành công* (return code/exit outcome).
5. Lựa chọn nguồn quan sát phù hợp: Linux Audit, eBPF/tracepoints/LSM hooks, runtime metadata, CNI flow logs, DNS, Kubernetes audit và application logs.
6. Hiểu giới hạn của eBPF, auditd, fanotify/inotify, network flow telemetry và container runtime; tránh tuyên bố thu thập toàn bộ syscalls/packets/files.
7. Thiết kế event schema có timestamp, source, event type, host, Pod UID, container ID, process identity, operation, outcome và confidence.
8. Tương quan PID với process start time, cgroup/container ID và Kubernetes Pod UID để tránh nhầm PID tái sử dụng, Pod restart và IP tái sử dụng.
9. Biết các rủi ro quyền khi triển khai node sensors: hostPath, hostPID, `CAP_BPF`, `CAP_PERFMON`, `CAP_SYS_ADMIN` và quyền đọc dữ liệu host.
10. Thiết kế các rule phát hiện đáng tin cậy cho shell bất thường, ghi vào path nhạy cảm, egress lạ và thay đổi đặc quyền, có exception/allowlist được quản trị.
11. Xử lý event loss, sampling, buffer overflow, clock skew, telemetry drift, metadata enrichment lỗi và sensor outage.
12. Thiết kế bảo vệ bí mật, redaction, access control, retention và phân tách tenant cho pipeline logs/sự kiện.
13. Thực hiện các lab **offline hoặc chỉ đọc trên sandbox** và tạo bằng chứng allow/alert/no-alert rõ ràng.
14. Viết runbook phản ứng sự cố dựa trên nhiều tín hiệu, không tự chạy lệnh phá Pod/node khi chưa được phê duyệt.

## 1. Runtime monitoring nằm ở đâu trong vòng đời bảo mật container?

### 1.1. Trước và sau thời điểm Pod được chấp nhận

```mermaid
flowchart TD
  A["Source code / Dockerfile / dependencies"]
  B["CI: SAST, SCA, image scan, SBOM"]
  C["Sign/provenance + protected registry"]
  D["Kubernetes API, RBAC, admission policies"]
  E["Pod scheduled, runtime starts containers"]
  F["Host kernel: process / file / network / credentials"]
  G["Runtime sensors + audit + CNI / DNS / API events"]
  H["Normalize / enrich / privacy / queue"]
  I["Detect / correlate / alert / incident response"]
  J["Contain, recover, tune rules, remediate"]
  A --> B --> C --> D --> E --> F --> G --> H --> I --> J
```

Image scanning xem **những gì có trong artifact** tại thời điểm được quét. Admission xem **resource được yêu cầu** trước khi API lưu. Runtime monitoring xem **những hoạt động quan sát được sau khi workload tồn tại**. Các lớp bổ sung lẫn nhau; một image sạch khi build không bảo đảm hành vi sau khi chạy là hợp lệ.

### 1.2. Bốn câu hỏi cần tách

| Câu hỏi | Nguồn phù hợp | Ví dụ |
|---|---|---|
| Ai **yêu cầu** tạo/thay Pod? | Kubernetes API audit, authentication/RBAC/admission logs | ServiceAccount tạo Pod mới |
| Process nào **thực thi** trên node? | Linux audit/eBPF runtime sensor/process telemetry | App process tạo `sh` |
| Tệp/socket nào được **truy cập**? | Syscall/LSM/audit/fs events, CNI flow logs/DNS | Đọc tệp config, kết nối endpoint ngoài |
| Ứng dụng đã **thực hiện nghiệp vụ** gì? | Application audit logs, database audit, tracing | User tải báo cáo nào |

Không dùng một runtime file-open event để kết luận nội dung tệp đã được đọc thành công nếu event chỉ cho biết yêu cầu mở file; không dùng một network `connect` để kết luận dữ liệu đã bị chuyển đi.

### 1.3. Runtime detection khác runtime prevention

- **Observe:** Sensor nhận sự kiện và lưu metadata.
- **Detect:** Engine so sánh với policy/baseline và phát cảnh báo.
- **Prevent/Enforce:** LSM, policy engine hoặc sản phẩm hỗ trợ thực hiện chặn có chủ đích; không phải mọi sensor đều có cơ chế chặn.
- **Respond:** Người vận hành/automation đã phê duyệt cô lập, giảm quyền, rotate tokens hoặc rebuild workload.

Việc một agent “có thể chặn” không có nghĩa nên bật enforcement ngay trên production. Cần kiểm tra impact đến app, driver support, failure policy và quyền cấp cho agent.

### 1.4. Vùng quan sát khác vùng bảo vệ

Một node sensor có thể thấy container processes nhưng không thấy nội dung Kubernetes API request tạo Pod nếu không lấy API audit. CNI flow logs có thể thấy traffic nhưng không biết process nào tạo socket. Application log biết user ID trong HTTP request nhưng không xác nhận host process UID. Khi muốn truy ra “user nào khiến Pod nào tạo process kết nối tới host nào”, phải nối dữ liệu **qua nhiều nguồn**, đồng thời ghi rõ độ tin cậy và khoảng trống.

### 1.5. Tập nguồn đầu tiên nên ưu tiên

1. Kubernetes Pod/container inventory: Pod UID, owner references, node, container ID/image digest.
2. Runtime process exec metadata: executable path/name, PID/TGID, PPID, UID/GID, outcome.
3. File activity có scope: sensitive directories/secret mount/config paths, event type và result.
4. Network connect/flow/DNS tùy CNI/sensor capabilities; không mặc định ghi toàn bộ packet payload.
5. Privilege/credential operations: Linux capabilities/UID/GID transitions và host/namespace changes khi có nguồn quan sát.
6. Sensor health: event drops, probe coverage, node version, pipeline lag, time synchronization.

Không phải càng thu thập nhiều argv/env/file bytes càng tốt: log có thể trở thành kênh rò rỉ bí mật.

## 2. Khái niệm sự kiện: từ syscall đến một bản ghi có thể điều tra

### 2.1. Syscall entry và exit có nghĩa khác nhau

Ví dụ process gọi `openat` để mở tệp:

```text
Process:
  openat("/app/config.yaml", O_RDONLY)

Entry observation:
  Có ý định open file, path tham số có thể hiện diện.

Exit observation:
  Return code >= 0 thường cho biết nhận file descriptor.
  Return code < 0 nghĩa lỗi theo errno, ví dụ EACCES/ENOENT.
```

Một event “attempted open” hữu ích cho detection; một event “successful open” hữu ích để xác nhận hành động đã diễn ra. **Không được bỏ outcome** rồi viết “tệp bị đọc” khi chỉ thấy request.

### 2.2. Sự kiện kernel và hành vi cấp ứng dụng

`execve` thành công cho thấy executable được nạp; nó không tự nói user nào ở lớp ứng dụng đã yêu cầu. `connect` thành công cho thấy socket connection established theo semantics; nó không tự nói HTTP request đã gửi nội dung gì. `chmod` trên file thể hiện thay permission khi thành công; nó không tự chứng minh toàn bộ directory tree đã bị thay. Phân biệt hành động kernel, ý nghĩa ở tầng application và kết luận điều tra.

### 2.3. Một event tối thiểu có những phần nào?

```json
{
  "schema_version": "1.0",
  "event_id": "lab-node-a-000001",
  "occurred_at": "2026-12-14T08:12:00.123Z",
  "ingested_at": "2026-12-14T08:12:00.442Z",
  "source": "synthetic-linux-exec-sensor",
  "node": "lab-node-a",
  "cluster": "sandbox-cluster",
  "kind": "process.exec",
  "action": "execve",
  "outcome": "success",
  "process": {
    "pid": 412,
    "ppid": 1,
    "start_time_ns": 4861000000,
    "exe": "/usr/bin/python3",
    "uid": 10001,
    "gid": 10001
  },
  "container": {
    "id": "synthetic-container-id-01",
    "runtime": "containerd"
  },
  "kubernetes": {
    "namespace": "orders",
    "pod_name": "orders-demo-abc123",
    "pod_uid": "lab-pod-uid-01",
    "container_name": "app"
  },
  "detection": {
    "policy_id": null,
    "severity": null
  }
}
```

**Tất cả giá trị là fixture**, không phải sự kiện thật. Khi vận hành, schema phải phân biệt trường được sensor đo trực tiếp với trường được suy ra khi enrich (ví dụ Pod name có thể chưa resolve).

### 2.4. Những khóa tương quan bền vững

| Khóa | Công dụng | Cạm bẫy |
|---|---|---|
| `event_id` + source/node | De-duplicate event khi retry | Không phải mọi source cấp globally unique ID |
| `occurred_at` và `ingested_at` | Sắp thời gian, đo trễ | NTP/clock skew, buffering |
| `node_uid` hoặc node identity | Xác định nơi probe chạy | Node name có thể được tái sử dụng |
| `container.id` | Gắn event với runtime container | ID có thể thay khi restart; prefix dễ trùng |
| `pod_uid` | Phân biệt các đời Pod cùng tên | Pod metadata có thể bị xóa trước enrichment |
| `process.pid + process.start_time` | Giảm nhầm PID reuse trên node | Namespace PID khác host PID |
| `cgroup_id`/`mntns_id` | Liên kết Linux process với workload | IDs có lifecycle và version-specific semantics |
| `image.digest` | Liên kết artifact/provenance | Image tag không phải digest bất biến |
| `network 5-tuple` + time | Phân biệt flows | NAT/conntrack và ephemeral ports tái dùng |

### 2.5. Không dùng một PID làm danh tính duy nhất

Linux tái sử dụng PIDs. Trong PID namespace, process có thể thấy PID 1 nhưng host thấy PID khác. Một rule “PID 123 hôm nay giống PID 123 ngày trước” rất dễ gán nhầm nếu bỏ **node, PID namespace, start time và container lifecycle**. Khi sensors bắt được PID/TGID, PPID và process start time, cần join theo keys đủ mạnh và đặt TTL cho process cache.

### 2.6. Chất lượng dữ liệu là một trường của sự kiện

Để tránh kết luận quá mức, có thể thêm:

```yaml
# Metadata quality fields; documentation-only, not a mandatory vendor schema.
quality:
  collection_mode: syscall-exit
  result_observed: true
  process_enrichment: resolved
  container_enrichment: partial
  kubernetes_enrichment: resolved
  sampling: none-configured
  event_loss_at_source: unknown
  record_truncated: false
  confidence: medium
```

Không tự phát minh `confidence: high` chỉ vì đầy đủ field. Sự kiện kernel có thể xác thực một hành động nhưng attribution tới user/tenant vẫn có uncertainty.

## 3. Nguồn quan sát: Linux Audit, eBPF, kernel events và control plane

### 3.1. Linux Audit framework / auditd

Linux Audit thu thập các audit records theo rules và kernel audit subsystem; `auditd` có thể nhận và ghi records trên các hệ thống dùng nó. Có thể theo dõi syscalls, credential changes và file/path access trong phạm vi rule/kernel support.

**Ưu điểm:** Cơ chế hệ điều hành có lịch sử lâu, syscall-level và identity context tốt trong nhiều tình huống, có quy tắc và audit records rõ.

**Giới hạn:** Rule quá rộng có thể tạo overhead/volume lớn, audit events có nhiều record liên quan cần ghép, path/mount namespace có cạm bẫy, permission host cần kiểm soát; không coi auditd là sensor cấp Pod hoàn chỉnh nếu chưa có enrichment.

### 3.2. eBPF, tracepoints, kprobes và LSM hooks

eBPF cho phép chương trình đã qua kiểm tra phù hợp chạy ở các hook được kernel hỗ trợ để quan sát hoặc trong một số cơ chế áp chính sách. Một sensor eBPF có thể bắt process execution, socket connect, file operations hay các sự kiện khác theo hook/runtime implementation.

**Ưu điểm:** Có thể quan sát kernel activity mà không cần sửa ứng dụng, hỗ trợ nhiều context, selective capture, event streaming và một số kỹ thuật CO-RE/BTF giúp portable hơn.

**Giới hạn:** Kernel/BTF/hook compatibility, privileges khi load/attach programs, event ring/perf buffers, metadata attribution, event loss, security of sensor và sự khác biệt giữa syscall entry/exit, LSM hooks và các kernel versions.

Không suy rằng “eBPF agent đang chạy” nghĩa **mọi** syscalls/events đều được ghi không mất.

### 3.3. Container runtime và kubelet metadata

Docker/containerd/CRI cung cấp container lifecycle và metadata như container IDs, image refs, starts/exits, đôi khi exec sessions theo APIs/logs. Nhưng:

- Container lifecycle event không bằng syscall event cho mọi `execve` trong container.
- Một application process fork/exec không nhất thiết xuất hiện như một Docker `exec` command.
- Runtime API access không thay process telemetry; việc truy cập socket thường có quyền cao.
- Đường enrichment CRI cần bảo vệ node data và xử lý container restarts.

### 3.4. Kubernetes API audit và Events

API audit ghi metadata/stages của request tới API server theo audit policy, ví dụ actor tạo Pod, sửa Deployment, gọi `pods/exec`, tạo RoleBinding hoặc dùng `TokenRequest`. Kubernetes Events giúp chẩn đoán scheduling/pulls/crashes nhưng không phải nhật ký syscall.

**Cần tương quan** API audit với runtime:

- Pod `CREATE` API request và thời điểm process xuất hiện trên node.
- `pods/exec` API request và interactive process exec nếu sensor bắt được.
- Thay ServiceAccount/RBAC và hành vi process kết nối Kubernetes API.
- Deployment rollout và tệp/network activity mới xuất hiện sau image change.

Không lưu full Kubernetes API `RequestResponse` cho Secrets nếu không có policy redaction và quyền kiểm soát nghiêm ngặt.

### 3.5. Network observability: CNI, eBPF flow, conntrack, DNS

Các nguồn có thể ghi:

- Socket connect attempts/outcomes gắn process.
- Network flow 5-tuple/bytes/direction qua CNI data plane.
- DNS queries/answers qua resolver logs/CNI DNS visibility.
- L7 HTTP metadata nếu có proxy/service mesh/ingress logging.
- Firewall/NetworkPolicy allow/deny decisions nếu platform hỗ trợ.

Một event `connect` không nói payload gửi đi; một flow record không luôn biết PID tạo traffic (đặc biệt NAT/proxy/sidecar); DNS query không đảm bảo đã kết nối domain đó hoặc host dùng DNS thay vì địa chỉ IP trực tiếp.

### 3.6. Filesystem notification: inotify/fanotify

`inotify` hữu ích theo dõi events trên files/directories trong phạm vi watches, nhưng không phải full host audit: có giới hạn watch count, queue overflow, race, mount namespaces/overlay paths và không phải mọi action đều có semantic “ai đọc tệp”. `fanotify` có cơ chế khác, có thể hỗ trợ permission events tùy kernel/setup, nhưng vẫn có hạn chế/privileges.

Khi cần actor attribution ở mức syscalls, Linux Audit/eBPF/LSM events có thể phù hợp hơn; khi cần change notifications cho một directory cụ thể, inotify/fanotify hữu ích. Không coi mọi file event là file content access.

### 3.7. Ma trận nguồn và điều kiện

| Nguồn | Process exec | File operations | Network | Privilege changes | Ngữ cảnh Kubernetes |
|---|---|---|---|---|---|
| Auditd/Linux Audit | Có theo rules/kernel | Có theo rules/syscalls | Một phần nếu được cấu hình | Có theo rules | Cần enrichment |
| eBPF/LSM runtime sensor | Có tùy hooks | Có tùy hooks | Có tùy hooks | Có tùy hooks | Cần enrichment/agent |
| Container runtime lifecycle | Starts/exits, exec API events một phần | Không bao phủ mọi file syscall | Không bao phủ mọi socket | Không đầy đủ | Container metadata |
| CNI flow logs | Không trực tiếp | Không | Mạnh về flows/policy | Không | Pod/IP identity tùy plugin |
| Kubernetes API audit | API `pods/exec`, Pod CREATE | Không thấy app file operations | API request metadata | API privilege/RBAC changes | Mạnh về user/SA/Pod operations |
| Application logs | Theo app | Theo app | Theo app HTTP/RPC | Theo app | App/user identity |

“Có” nghĩa **có thể thu khi được cấu hình và hỗ trợ**, không phải đảm bảo mặc định và không phải một checkbox compliance đủ.

## 4. Kiến trúc pipeline thu thập: từ node tới điều tra

### 4.1. Thành phần và đường dữ liệu

```mermaid
flowchart LR
  subgraph Node["Kubernetes node"]
    K["Kernel / audit / eBPF / LSM"]
    S["Runtime sensor"]
    M["Container / cgroup / PID metadata"]
    K --> S
    M --> S
  end
  KAPI["Kubernetes API audit + Pod watch metadata"]
  NET["CNI flows / DNS / proxy"]
  COL["Collector / agent gateway"]
  PRIV["Normalize + redact + tag data quality"]
  QUEUE["Bounded queue / stream"]
  DET["Correlation + rules"]
  STORE["Protected search / retention store"]
  SOC["Alert + incident workflow"]
  S --> COL
  KAPI --> COL
  NET --> COL
  COL --> PRIV --> QUEUE
  QUEUE --> DET --> SOC
  QUEUE --> STORE
```

**Phân chia trách nhiệm:**

- **Sensor:** Quan sát đúng hook, thu các trường giới hạn, đo mất event; nên tối ưu ít tài nguyên.
- **Collector:** Chuyển định dạng, xử lý mTLS, retry và batch có giới hạn.
- **Enrichment:** Ghép Pod UID/container ID/image digest/namespace/owner nếu giải được.
- **Privacy filter:** Redact argv/path/query chứa secrets, không phụ thuộc người xem cuối.
- **Queue:** Hấp thụ burst trong một khoảng hữu hạn, có chính sách overflow minh bạch.
- **Detection:** Đánh giá rule, baseline và correlation windows; ghi nguyên nhân alert.
- **Store/SIEM:** Tìm kiếm theo quyền, retention/partition theo tenant.
- **Response:** Chỉ automation đã phê duyệt mới tác động Pod/network/identity.

### 4.2. Node agent không phải sidecar của mọi ứng dụng

Một node-level eBPF/audit sensor có thể theo dõi nhiều processes trên node, nhưng thường cần quyền kernel/host cao hơn ứng dụng. Sidecar trong Pod có thể lấy application logs hoặc traces nhưng thường **không** có quyền/khả năng quan sát tất cả syscalls trên node. Các lựa chọn:

| Mô hình | Phạm vi | Đánh đổi |
|---|---|---|
| Node agent/DaemonSet | Nhiều Pods trên node, kernel-facing hooks | Quyền cao, kernel compatibility, blast radius node |
| In-process SDK | Application-level context/user identity | Không thấy mọi kernel activities, phụ thuộc app |
| Sidecar log collector | Logs/metrics của Pod/container | Có thể không thấy syscall/file/other Pod processes |
| CNI or service mesh telemetry | Traffic/flow/L7 metadata theo support | Không thay host process exec/file capture |
| Kubernetes API audit | Actions qua API server | Không theo dõi trực tiếp kernel syscalls |

Việc triển khai DaemonSet phải do platform/security owner đánh giá host privileges, resource budgets, failure behavior và software supply chain.

### 4.3. Event flow: đồng bộ hay bất đồng bộ?

Phần lớn pipeline quan sát được thiết kế **bất đồng bộ**: kernel sinh activity, sensor đẩy bản ghi vào buffer, collector/queue/store xử lý sau. Cảnh báo có thể đến trễ. Nếu có prevention mechanism dựa trên kernel/LSM hoặc runtime-specific enforcement, latency/decision path khác và phải kiểm tra riêng.

Không dựa vào asynchronous alert để đảm bảo syscall đầu tiên bị chặn. Ngược lại, nếu bật blocking trên kernel path, phải xem hậu quả false deny và availability.

### 4.4. Backpressure và event loss

Các nguyên nhân thường gặp:

1. Hook tạo nhiều events hơn tốc độ buffer đọc.
2. Agent bị CPU throttling hoặc memory pressure.
3. Network tới collector/SIEM lỗi.
4. Queue đầy; drop hoặc reject theo policy.
5. Sensor bị restart/upgraded hoặc node reboot.
6. Fields quá lớn (argv/path) bị truncate.
7. Sampling/rate limiting được cấu hình nhưng alert không biết.
8. Timestamp lệch khiến correlation window bỏ sót.

Nên ghi số liệu **đã phát, đã nhận, bị drop/overwrite, bị bỏ qua vì filter, parse failed, enrichment failed, ingestion lag** nếu công cụ hỗ trợ. Chỉ nhìn “sensor Pod Running” không chứng minh pipeline đầy đủ.

### 4.5. Đo coverage chứ không chỉ đếm alerts

```text
Observation coverage questions:
  Node nào đang có sensor healthy?
  Kernel / runtime / BTF compatibility có được hỗ trợ?
  Hook classes nào đã attach thành công?
  Event source có sampling/rate limit?
  Có event loss / parse errors / queue lag?
  Cgroup/Pod UID mapping đạt bao nhiêu phần trăm?
  Data retention còn trong yêu cầu?
  Quyền truy vấn events đã phân tách tenant?
```

Một tỷ lệ “99% Pods được monitor” cần định nghĩa mẫu số (Pods trên node Linux? init containers? ephemeral containers? short-lived Jobs? hostNetwork/static Pods?), cách đo và time window.

### 4.6. Control plane và data plane có failure modes khác nhau

Nếu Kubernetes API metadata watch mất kết nối nhưng node sensor vẫn chạy, raw syscall events có thể tiếp tục vào queue nhưng thiếu Pod name/namespace. Nếu sensor down nhưng API audit vẫn chạy, bạn biết ai tạo Pod nhưng không thấy process trong container. Nếu CNI flow exporter down, network traffic có thể tiếp tục nhưng giảm visibility. **Không xóa event không enrich được**: giữ raw event với quality flag và TTL cho backfill khi có thể, tuân thủ privacy.

## 5. Sự kiện thực thi tiến trình: exec, fork, exit và process tree

### 5.1. Phân biệt các loại sự kiện

| Event / syscall | Ý nghĩa ở mức khái niệm | Điều không thể suy |
|---|---|---|
| `fork`/`clone`/`clone3` | Tạo task/process/thread theo flags và kernel support | Binary mới đã được chạy |
| `execve`/`execveat` | Thay image của process bằng chương trình khác | Process có quyền root hoặc attack thành công |
| `exit`/`exit_group` | Task/process kết thúc | Lý do ứng dụng dừng nếu thiếu exit status/context |
| Container start/stop | Runtime quản lý lifecycle container | Mọi process con có exec event được ghi |
| Kubernetes `pods/exec` | Client dùng API exec vào container | Shell có thực được tạo/đã làm gì nếu thiếu runtime telemetry |

Một process có thể fork mà không gọi exec; một process có thể chạy `execve` nhiều lần; nhiều threads chia TGID; exec có thể thất bại. Cần chọn đúng hook để ghi “created” hay “successfully executed”.

### 5.2. Trường quan trọng cho process execution

```json
{
  "kind": "process.exec",
  "action": "execve",
  "outcome": "success",
  "process": {
    "host_pid": 15243,
    "pid_namespace_pid": 12,
    "tgid": 15243,
    "parent_host_pid": 15001,
    "start_time_ns": 782451000,
    "exe": "/bin/sh",
    "comm": "sh",
    "uid": 10001,
    "euid": 10001,
    "gid": 10001,
    "egid": 10001
  },
  "container": {"id": "synthetic-cid-02"},
  "kubernetes": {"pod_uid": "synthetic-pod-02", "namespace": "web"},
  "quality": {"argv_redacted": true, "result_observed": true}
}
```

**Không đưa argv/env thực vào ví dụ** vì arguments có thể chứa access token, password, connection URL hoặc nội dung người dùng. Process `comm` là tên ngắn do kernel/trình xử lý cung cấp và có thể bị đổi/truncate; executable path/namespace context cũng có corner cases.

### 5.3. Process ancestry để hiểu nguyên nhân

```text
Pod app:
  PID 1: /app/web-server
    └── child PID 16: /bin/sh
          └── child PID 18: /usr/bin/id

Investigation:
  Shell này là debug được duyệt?
  Là startup script?
  Hay app spawn shell sau HTTP request bất thường?
  Có matching kubectl exec API audit?
  Có process tạo network connection hoặc truy cập secret path không?
```

Một detector “process `sh` xuất hiện” có thể nhiều false positives vì shell scripts hợp lệ. Tín hiệu mạnh hơn khi shell là **unexpected child of app server**, ngoài deployment/maintenance window, và đồng thời có file/network/credential actions không thuộc baseline.

### 5.4. Entry/exit semantics và shell detection

Trong một số bộ cảm biến, event thu tại syscall entry chưa chắc exec thành công; có thể thất bại vì `ENOENT`, `EACCES`, binary architecture mismatch. Một rule điều tra cần hiển thị `attempted` hoặc `success` rõ ràng. Khi chỉ thấy process name và PID mà không thấy return value, không thể khẳng định binary đã chạy hoàn chỉnh.

### 5.5. User/application identity không trùng Linux UID

Một HTTP service chạy UID 10001 xử lý requests của hàng ngàn người. Linux event gắn UID 10001 **không xác định** người dùng cuối đã kích hoạt hành vi. Cần application request ID/tracing, user audit event, timestamp và dữ liệu đã được cho phép. Đừng gán người dùng cuối chỉ vì IP/Unix UID giống nhau.

### 5.6. Script interpreter và shell wrapper

Một script có shebang có thể xuất hiện như interpreter process tùy probe; container entrypoint có thể là `sh -c`, init process hoặc wrapper; executable path/argv có thể thay qua symlinks, overlayfs, mount namespaces. Detection chỉ so `proc.name == bash` dễ bỏ lọt hoặc báo động sai. Kết hợp:

- Image command/entrypoint baseline.
- Executable identity/path/digest khi sensor hỗ trợ.
- Parent/ancestor process và owner Pod.
- Namespace/container lifecycle.
- User/session/TTY nếu có và không làm lộ data.
- Event outcome và sequence.

### 5.7. Khi nào process event đáng cảnh báo?

- Shell hoặc tool quản trị xuất hiện trong production app container vốn không cần.
- Process tree khác baseline ngay sau network request bất thường.
- Binary được thực thi từ thư mục writable tạm thời trong workload có image rootfs read-only expectation.
- Process chạy dưới UID/GID khác expected identity không có deployment change.
- Exec trực tiếp từ Pod mới tạo bởi ServiceAccount lạ.
- Exec trong namespace/tenant có policy cấm interactive debugging.
- Shell exec kèm suspicious network/file/privilege events trong một cửa sổ thời gian nhỏ.

Không mặc định một tên binary là malware; cần owner-based allowlist, approved maintenance window và evidence.

### 5.8. Phân biệt exec qua Kubernetes API và tự phát trong ứng dụng

```mermaid
sequenceDiagram
  participant O as Operator/kubectl
  participant API as Kubernetes API server
  participant K as Kubelet/runtime
  participant P as Container process
  participant S as Node sensor
  O->>API: pods/exec request
  API->>K: Authorized exec stream
  K->>P: Start exec process
  P-->>S: execve/process activity
```

Nếu API audit ghi `pods/exec` và sensor ghi shell start cùng Pod/time, correlation tăng confidence đó là operator action. Nếu không có API audit match, **không tự kết luận attacker**: app có thể spawn shell nội bộ, audit policy có thể không ghi subresource, time skew hoặc event loss có thể xảy ra.

## 6. Sự kiện tệp: mở, tạo, sửa, xóa và thay quyền

### 6.1. Những syscall/hook thường hữu ích

| Nhóm hoạt động | Ví dụ interfaces | Cách diễn giải |
|---|---|---|
| Mở file | `open`, `openat`, `openat2` | Attempt/return code; open không chứng minh đã đọc bytes |
| Tạo file | `openat` với create flags, `creat` | File creation attempt/success theo outcome |
| Ghi file | `write`, `pwrite64`, `writev`, mmap-related paths | Syscall write tới fd; cần fd→path correlation |
| Rename/move | `rename`, `renameat`, `renameat2` | Đổi tên/đường dẫn, có thể thay file atomically |
| Xóa | `unlink`, `unlinkat`, `rmdir` | Remove link/path; không luôn nghĩa data physical đã mất |
| Quyền/chủ sở hữu | `chmod`, `fchmodat`, `chown`, `fchownat` | File mode/UID/GID changes khi thành công |
| Link/symlink | `link`, `symlink`, variants | Path aliases và traversal risks |
| Mount/filesystem | `mount`, `umount2`, `open_tree`, `move_mount` theo support | Mount namespace changes, thường cần privilege |

Các syscall không phải nguồn duy nhất. Các kỹ thuật như mmap, splice, page cache, overlayfs, file descriptors được truyền qua process boundaries khiến “mọi bytes read/write” khó suy từ một tập probe đơn giản. Cần mô tả **coverage thật**.

### 6.2. Quyền file ở container khác backend thực

Trong Pod:

- Root filesystem có thể là overlay/union mount.
- `emptyDir` có lifecycle theo Pod.
- PVC có thể là local/CSI/NFS/SMB, với UID/GID/ACL/server enforcement khác nhau.
- Secret/ConfigMap/projected volumes được kubelet quản lý theo semantics riêng.
- `subPath` thay mount path thực.
- User namespaces thay mapping UID/GID giữa host và container.

Một path như `/var/run/secrets/...` trong container không nhất thiết là cùng inode/path string trên host. Sensor phải gắn **mount namespace/container context**; không dựa duy nhất vào host absolute path để kết luận file access của Pod.

### 6.3. Theo dõi những vùng nhạy cảm nào?

Ví dụ policy theo data classification:

| Vùng | Điều muốn biết | Lưu ý |
|---|---|---|
| Secret/projection mount | Workload nào mở token/secret ngoài baseline | Tuyệt đối không ghi content của secret |
| `/etc/passwd`, `/etc/shadow` trong container | Process lạ cố đọc/chỉnh identity metadata | File trong image khác host, allowlist system processes |
| Writable `/tmp`/`/dev/shm` | Binary mới hoặc file đáng ngờ được tạo | Có nhiều temp files hợp lệ |
| App config directory | Thay config ngoài rollout | Kubernetes projected volumes có update behavior |
| Application binary path | Rename/overwrite binary | RO rootfs có thể chặn; kiểm tra outcome |
| PVC tenant share | Unauthorized attempts/cross-tenant writes | Backend ACL, CSI, group mapping |
| Host-mounted paths | Host writes/reads bởi Pod | Cần hostPath admission policy và privileged agent review |

Đừng thu thập mọi lần đọc file ứng dụng trên toàn cluster khi chỉ cần kiểm soát vài sensitive paths; I/O overhead và privacy impact có thể không chấp nhận được.

### 6.4. Ví dụ phân biệt attempt với success

```json
{
  "kind": "file.open",
  "occurred_at": "2026-12-14T08:13:11.001Z",
  "container": {"id": "synthetic-cid-02"},
  "process": {"pid": 16, "exe": "/bin/sh", "uid": 10001},
  "file": {
    "path": "/var/run/secrets/kubernetes.io/serviceaccount/token",
    "access": "read",
    "content_collected": false
  },
  "outcome": "denied",
  "errno": "EACCES"
}
```

Diễn giải chính xác: **process cố mở path được ghi nhận và kernel từ chối**, chưa có bằng chứng nội dung token được đọc. Nếu sensor không thấy outcome, phải ghi `unknown` chứ không suy `success`.

### 6.5. FDs, rename và process association

Kernel làm việc với file descriptors; một file có thể đổi tên sau khi mở, FD được kế thừa qua fork, hoặc path trong container khác host. Để quy cho process nào thực sự ghi bytes, sensor có thể cần theo dõi lifecycle FD, open flags, mount namespace, inode/dev, rename/unlink và thread/process identity. Một event “write(fd=7)” mà thiếu fd mapping không thể gán đúng file path.

### 6.6. Vì sao `inotify` không đủ làm toàn bộ audit

Một inotify watcher nhận file change events trong watched subtree, nhưng:

- Không tự ghi đầy đủ UID/process lineage đã thao tác.
- Có thể gặp queue overflow/watched paths không bao phủ volumes.
- Không phản ánh mọi read access semantics.
- Path/mount rename và lifecycle tạo gaps.
- Không thay host-level kernel/syscall policy enforcement.

Nó phù hợp kiểm soát integrity của một số directories nhỏ; kết hợp Linux Audit/eBPF/LSM hoặc application audit nếu cần attribution.

### 6.7. Phát hiện file tampering cần kiểm chứng outcome

Một detector hữu ích:

```text
If workload_class = immutable-web
AND file operation = successful write/rename/unlink
AND target_path is executable/config directory
AND event is not from approved rollout/controller
THEN alert: unexpected code/config modification.
```

Đây là **pseudorule**, không phải cú pháp Falco/Tetragon áp dụng trực tiếp. Hãy xem read-only rootfs, PVC mounts, file watcher policy, app behavior và time window. Nếu write bị kernel từ chối, có thể tạo alert về **attempted tampering** với mức độ khác.

## 7. Sự kiện mạng: socket, flow, DNS và kết luận đúng

### 7.1. Một kết nối có nhiều giai đoạn

```text
Application process
  -> socket()
  -> connect(remote_ip, port) [attempt]
  -> connect returns / async completion
  -> send()/recv() data
  -> close()

Network telemetry:
  Could observe socket connect, connection state, packets,
  flow bytes, DNS, proxy HTTP metadata, policy allow/deny.
```

`connect()` có thể trả `EINPROGRESS` ở non-blocking sockets: không nên phân loại mọi nonzero code thành “không kết nối được” nếu không theo dõi trạng thái hoàn tất. UDP không luôn có connect và nhiều packet/flow patterns khác TCP. DNS-over-HTTPS và IP literals có thể không xuất hiện trong DNS logs thông thường.

### 7.2. Các trường mạng nên thu

| Trường | Ý nghĩa | Nguy cơ |
|---|---|---|
| Source Pod UID/container ID/process identity | Ai tạo socket/flow | Proxy/sidecar và NAT làm sai attribution |
| Source/destination IP, port, protocol | Kết nối tới đâu | IP tái sử dụng/Service IP/NAT |
| Direction/namespace/node | Ingress/egress, host vs Pod namespace | hostNetwork có semantics khác |
| Connect outcome/state | Attempt vs established | Async TCP, retransmits, connection pooling |
| Bytes in/out | Quy mô hoạt động | Flow bytes không nói payload type |
| DNS query/response | Intent/lookup domain | Caching, DoH, query không dẫn tới connection |
| NetworkPolicy action | Allow/deny do CNI hỗ trợ | Không phải mọi CNI xuất policy verdict |
| TLS SNI/HTTP host (nếu có) | Hostname cấp giao thức | ECH/HTTPS/proxy/privacy/field availability |

**Không** ghi payload, headers Authorization, cookie hoặc DNS query chứa dữ liệu khách hàng nhạy cảm trừ khi có scope và pháp lý cụ thể; thông thường metadata/flow counts đã đủ cho runtime detection.

### 7.3. CNI flow khác socket eBPF

- Socket telemetry biết PID/process/container tạo `connect` nếu sensor bắt đúng hook.
- CNI flow telemetry thường mạnh ở IP/Pod/namespace/policy verdict và packet/flow metadata.
- Service mesh proxy logs có thể cho L7 request/span nhưng traffic có thể được tạo bởi **sidecar process** thay vì app PID.
- Cloud VPC flow logs nhìn network at infrastructure layer nhưng không luôn phân biệt containers trên một host/NAT.

Tương quan nhiều nguồn để giảm ambiguity: flow 5-tuple, timestamp, Pod IP, namespace, destination, request ID nếu có và các transformation qua NAT.

### 7.4. Ví dụ synthetic flow

```json
{
  "kind": "network.flow",
  "occurred_at": "2026-12-14T08:14:20.105Z",
  "source": "synthetic-cni-flow",
  "kubernetes": {
    "namespace": "orders",
    "pod_uid": "lab-pod-uid-01"
  },
  "flow": {
    "direction": "egress",
    "protocol": "tcp",
    "src_ip": "192.0.2.15",
    "src_port": 45512,
    "dst_ip": "198.51.100.25",
    "dst_port": 443,
    "bytes_out": 1024,
    "policy_verdict": "allowed"
  },
  "quality": {"process_attribution": "unknown", "payload_collected": false}
}
```

Các IP thuộc dải **TEST-NET** dùng cho tài liệu, không phải endpoint production. Diễn giải: flow metadata cho biết 1.024 bytes outbound theo exporter, **không biết** payload là gì và không tự chứng minh exfiltration. Nếu có correlation với shell/process/tệp nhạy cảm thì mức ưu tiên điều tra tăng.

### 7.5. DNS và domain enrichment

Nên lưu query name đã được kiểm soát privacy, response IP/TTL, resolver context và timestamp khi thật sự cần. Nhưng:

- DNS cache có thể khiến connection không có query gần đó.
- Nhiều domains có thể resolve cùng IP/CDN.
- DNS response không chứng minh client dùng địa chỉ đó.
- DNS tunneling/exfil patterns cần baseline và chuyên môn, không suy từ một query dài.
- Internal service names có thể nhạy cảm.

Trong một môi trường privacy-restricted, có thể lưu domain category, normalized suffix hoặc hash/suppression thay vì FQDN raw theo chính sách.

### 7.6. Detect egress bất thường theo workload

```text
Baseline for workload orders-api:
  Allowed dependencies:
    orders-db:5432
    internal-telemetry:4317
  No direct public internet egress.

Observed:
  Container app process opens new TCP connection to public IP:443
  No approved change window
  Source Pod matches sensitive workload

Action:
  Alert on unexpected destination and verify CNI flow
  Correlate process tree, DNS, prior file accesses,
  IAM/API usage, and network policy enforcement.
```

Không tự block toàn bộ HTTPS ở một service mới trước khi owner xác định dependency thay đổi; dùng canary/audit, policy review, then enforcement.

### 7.7. Những blind spots mạng quan trọng

- Traffic qua hostNetwork, node-local proxy hoặc egress gateway có attribution khác.
- Connections dài hạn có thể không tạo connect event mới trong cửa sổ điều tra.
- UDP/QUIC patterns không giống TCP connect.
- Encryption che payload; quan sát metadata không được diễn giải thành decrypted content.
- Traffic nội bộ Pod qua loopback có thể không đi qua CNI policy path như cross-Pod traffic.
- Runtime sensor có thể thiếu capture ở network namespace của sandbox/VM guest.
- NAT, kube-proxy/eBPF service load balancing thay IP/port trong flow logs.
- Pod IP nhanh chóng được tái sử dụng; phải ghép **Pod UID + time**.

## 8. Sự kiện nâng quyền: UID/GID, capabilities, credentials và namespaces

### 8.1. “Privilege escalation” có nhiều nghĩa

Trong container security, nâng quyền không chỉ là UID 10001 đổi sang UID 0. Những tình huống khác nhau:

- **Credential transition ở Linux:** Real/effective/saved UID/GID thay đổi, ví dụ qua `setuid`, `setresuid`, `setgid`, `setgroups`.
- **Capabilities thay đổi:** Process cố thêm/dùng các Linux capabilities như `CAP_SYS_ADMIN`, `CAP_SYS_PTRACE`, `CAP_DAC_OVERRIDE` tùy ngữ cảnh.
- **Setuid/setgid executable:** Executable có file mode/setuid có thể ảnh hưởng effective identity khi exec theo điều kiện kernel, mount, `no_new_privs`, userns và LSM.
- **Namespace/container boundary:** Process gọi `unshare`, `setns`, mount-related operations trong phạm vi quyền; bản thân lời gọi chưa chứng minh container escape.
- **Kubernetes API permission:** ServiceAccount được cấp RoleBinding/ClusterRoleBinding mạnh hơn, tạo Pod đặc quyền hay gọi subresource; đây là **control-plane privilege**, cần Kubernetes audit.
- **Cloud IAM elevation:** Token có quyền nhận role hoặc thực hiện high-risk cloud API action; cần cloud audit, không suy chỉ từ Linux UID.
- **Runtime privilege change:** Pod mới được tạo với `privileged`/hostPath/capabilities, driver attach; admission/API audit + runtime validation.

**Cần định nghĩa threat category** trước khi viết detector; một rule chỉ theo dõi `setuid(0)` không phát hiện tất cả đường nâng quyền.

### 8.2. Syscall và các quan sát thường dùng

| Signal | Ý nghĩa cần kiểm chứng | Rủi ro khi diễn giải |
|---|---|---|
| `setuid`, `setreuid`, `setresuid` | Yêu cầu đổi credentials UID | Có thể fail; root inside userns ≠ host root |
| `setgid`, `setregid`, `setresgid`, `setgroups` | Yêu cầu đổi group credentials | Group changes có thể là hoạt động hợp lệ |
| `capset`, `prctl` | Thay capabilities, no-new-privileges hoặc process attributes theo flags | Không phải mọi `prctl` đều là escalation |
| `execve` on setuid binary | Exec có thể đổi effective credentials | `nosuid`, `no_new_privs`, LSM và userns ảnh hưởng |
| `unshare`/`setns` | Tạo/gia nhập namespaces theo quyền | Nhiều use cases hợp lệ; không đồng nghĩa escape |
| `mount`/`pivot_root`/`chroot` | Thay filesystem view theo quyền | Privilege/namespace context quyết định impact |
| `bpf`/`perf_event_open` | Truy cập kernel interfaces trong điều kiện cho phép | Phụ thuộc kernel/capabilities và use case |
| Kubernetes RoleBinding change | Thay authorization graph | Không phải Linux process credential event |
| `pods/exec`, new privileged Pod | API action/Pod privilege intent | API audit + admission/runtime context |

**Không có danh sách syscall cố định áp dụng cho mọi Linux version/LSM/runtime**. Việc gọi syscall, tham số, return value và effective post-state có thể khác nhau; sensor phải ghi cụ thể source và stage.

### 8.3. Process UID và effective UID

Linux có nhiều credential IDs: real UID, effective UID, saved-set UID và filesystem UID (cùng GID variants); namespace UID mapping có thể khiến giá trị nhìn thấy trong container khác host. Một detector chỉ lấy `uid=0` không đủ đánh giá:

- Host UID hay container UID?
- Real, effective hay filesystem UID?
- Process nằm trong user namespace nào?
- UID change có thành công không?
- Capability sets trước/sau như thế nào?
- Có `no_new_privs`, `nosuid`, LSM policy?
- Credentials đó truy cập được tài sản nào?

### 8.4. Ví dụ thay credentials thất bại

```json
{
  "kind": "process.credential_change",
  "occurred_at": "2026-12-14T08:16:30.000Z",
  "source": "synthetic-kernel-audit",
  "action": "setresuid",
  "process": {
    "pid": 41,
    "exe": "/app/worker",
    "uid_before": 10001,
    "euid_before": 10001
  },
  "requested": {"euid": 0},
  "outcome": "denied",
  "errno": "EPERM",
  "quality": {"effective_uid_after": "unknown"}
}
```

**Kết luận đúng:** Có attempt xin effective UID 0 bị kernel từ chối; không chứng minh process đã thành root. Đây có thể là ứng dụng kiểm tra khả năng, thư viện gọi bất thường hoặc exploit attempt; cần baseline/parent process và time correlation.

### 8.5. Không suy từ capability name rằng actor đã dùng nó

Container securityContext có thể cho biết caps được cấp theo cấu hình; runtime process cap sets (permitted/effective/inheritable/ambient/bounding) có thể được quan sát khi hỗ trợ. Một capability tồn tại trong set **khác** với một syscall cụ thể đã được thực thi thành công nhờ quyền đó. Rule nên phân biệt:

1. Pod **được cấu hình** có capability nguy hiểm.
2. Process **đang có** capability ở effective set.
3. Process **thử** kernel operation cần capability đó.
4. Operation **thành công** và có hậu quả quan sát được.

### 8.6. Alert nâng quyền kết hợp nhiều nguồn

```text
Window: 5 minutes (example, tune per workload)
Signals:
  Pod created/updated with privileged=true or hostPath policy violation
  OR process effective UID unexpectedly transitions to 0
  OR process requests sensitive capability/namespace operation outside baseline
  AND workload is standard unprivileged app

Context:
  Compare deployment revision, approved maintenance,
  userns mapping, image startup identity and SA/RBAC changes.

Response:
  Raise contextual alert; confirm actual outcome;
  restrict access only through approved incident runbook.
```

Đây là **pseudologic**, không phải detector đã được chứng minh. Cần cẩn thận precedence của AND/OR khi hiện thực bằng Falco/CEL/SQL; viết unit tests cho điều kiện nhóm.

### 8.7. Các hoạt động hợp lệ dễ gây false positive

- Entry point dùng root để setup quyền rồi drop privileges về UID thấp hơn.
- Pod system agent (CSI/CNI/observability) có host capabilities được phê duyệt.
- Container rootless/user namespace làm UID 0 nội bộ không đồng nghĩa host root.
- Maintenance Job cần chgrp/chown hoặc permission migration có approval.
- App sử dụng setuid helper theo thiết kế.
- Debug session `kubectl exec` có authorization/audit.

Rule cần baseline theo workload class, image digest và scheduled changes, không suppression toàn bộ namespace vĩnh viễn.

### 8.8. Điều tra Kubernetes API privilege song song

Một RoleBinding mới cấp `cluster-admin` không tạo Linux `setuid` event. Cần xem:

- Audit `create/update/patch` RoleBinding/ClusterRoleBinding.
- Ai cấp quyền và principal được bind?
- Tài nguyên/namespace scope, admission exemptions và escalation/bind/impersonate permissions.
- Sau khi thay binding có `secrets` reads, Pod creations hoặc token requests bất thường không?
- Runtime events trong những Pods được tạo/điều khiển bởi principal đó.

Một alert có thể liên kết control-plane privilege escalation với runtime activity, nhưng attribution phải dựa trên **Pod UID/SA/audit event/time**, không giả định process UID là Kubernetes user.

## 9. Tương quan bốn loại sự kiện thành câu chuyện có căn cứ

### 9.1. Ví dụ storyline với dữ liệu giả

```text
08:12:00  process.exec      web-server -> /bin/sh        success
08:12:02  file.open         /app/private/config.yaml    success
08:12:03  network.connect   198.51.100.25:443           established
08:12:04  network.flow      bytes_out=1024              observed
08:12:10  process.cred      setresuid(0)                EPERM / denied

All records:
  node=lab-node-a, pod_uid=lab-pod-uid-01, container_id=synthetic-cid-02
  data source and time accuracy verified in fixture.
```

Cách nói phù hợp: Có shell bất thường sau web server, process mở một tệp được phân loại riêng tư, kết nối ra địa chỉ ngoài baseline và có attempt chuyển effective UID thất bại. **Đây là một chuỗi đáng điều tra**, không đủ để kết luận nội dung config bị truyền qua kết nối, attacker đã lấy được secret hay đã nâng quyền. Cần application tracing, network policy verdict/flow timing, file read outcome và IAM audit.

### 9.2. Correlation graph

```mermaid
flowchart TD
  A["Process exec: unexpected shell"]
  B["Process parent: web server"]
  C["File open: sensitive path"]
  D["Network flow: unexpected egress"]
  E["Credential change: attempted UID 0"]
  F["Pod UID + container ID + process lineage + time window"]
  G["Context: deployment revision, SA, maintenance, data classification"]
  H["Alert: investigate, confidence qualified"]
  A --> F
  B --> F
  C --> F
  D --> F
  E --> F
  F --> G --> H
```

Không nối chỉ theo `namespace=prod` hoặc cùng IP đích: nhiều Pods trong namespace có thể thực hiện các hoạt động hợp lệ giống nhau. Dùng identifiers, causality (parent-child/FD/socket) và event outcomes khi có.

### 9.3. Thời gian sự kiện và thời gian nhận

Một queue có thể làm `ingested_at` đến sau vài giây/phút. Nếu correlation dùng ingestion timestamp thay vì `occurred_at`, các sự kiện thực liên quan có thể nằm ngoài window. Cần:

- Đồng bộ đồng hồ node/collector.
- Giữ timestamps gốc với timezone/precision rõ.
- Dùng bounded lateness/processing-time considerations.
- Đo p95/p99 event lag, watermark (nếu streaming engine dùng).
- Không ghép events từ node clock lệch mà không gắn uncertainty.

### 9.4. Process identity không phải Kubernetes identity

Một process có UID 10001 không chứng minh user `alice` tạo nó. Một Pod `serviceAccountName=web` chưa chứng minh Kubernetes API request tới SA đó là hợp lệ. Để liên kết actor:

1. Kubernetes API audit cho Pod create/update/exec request: caller identity, timestamp, object UID khi có.
2. Pod metadata: owner refs, SA, image digest, node assignment.
3. Runtime process tree: container ID, cgroup, PID namespace, start time.
4. Application logs/tracing: user/session/request ID khi business logic ghi và privacy cho phép.
5. Cloud IAM/database audits: actual remote actions.

Đặt cờ `actor_attribution=partial` nếu chưa có bằng chứng từ một mắt xích.

### 9.5. Join process → file

Một file open event mang PID cùng start time có thể được liên kết với exec event trước đó. Nhưng nếu process đã exec thành binary khác, command/exe hiện tại có thể đổi; nếu FD được forked/received, “process mở file” và “process ghi file” có thể khác. Khi không có FD history, đừng khẳng định chính executable ban đầu ghi dữ liệu.

### 9.6. Join process → network

Một CNI flow có Pod UID nhưng không có PID. Nếu Pod chỉ có một app container và không có sidecar, attribution có thể khá tin cậy; nếu có proxy/sidecar/hostNetwork/NAT, phải thận trọng. Gắn `process_attribution: unresolved` thay vì sao chép PID của event gần nhất.

### 9.7. Join Kubernetes API → runtime

```text
API audit:
  user=system:serviceaccount:ci:deployer
  verb=create, resource=pods, namespace=demo

Pod inventory:
  pod_uid=lab-pod-uid-51
  node=lab-node-3, SA=worker

Runtime event:
  pod_uid=lab-pod-uid-51
  process.exec=/bin/sh
```

Kết luận: Principal deployer đã tạo Pod, sau đó có process shell trong Pod đó. Không tự suy deployer trực tiếp ra lệnh mở shell: shell có thể được image entrypoint hoặc attacker kích hoạt sau deploy.

### 9.8. Tương quan khi Pod đã bị xóa

Short-lived Jobs và attacker-created Pods có thể biến mất trước enrichment. Nên có metadata cache/index với Pod UID, container ID, owner refs, image digest và lifecycle timestamps, retention phù hợp. Không chỉ join bằng Pod name vì tên có thể tái sử dụng; không yêu cầu cluster-wide `kubectl get pods -A -o yaml` mỗi khi cần enrich.

### 9.9. Alert confidence và điều kiện đóng incident

| Tín hiệu | Độ chắc chắn của event | Mức kết luận hợp lệ |
|---|---|---|
| Exec success of shell | Cao cho thực thi nếu hook/outcome chuẩn | Shell đã chạy, chưa chắc là attacker |
| File open success | Cao cho mở file theo semantics | Chưa chắc file content được exfiltrate |
| Network flow bytes_out | Có số lượng outbound theo exporter | Chưa biết nội dung và người dùng cuối |
| Attempted UID 0 denied | Cao cho attempt bị từ chối | Không có bằng chứng thành root |
| RoleBinding change | Cao cho API change đã persist nếu audit stage phù hợp | Không chứng minh tài nguyên đã bị lạm dụng |

Incident severity nên xét classification của dataset, actor trust, multiple corroborating events, actual success outcomes và business impact; không để tên syscall quyết định severity một mình.

## 10. Gắn sự kiện với container và Kubernetes metadata

### 10.1. Container ID, cgroup và namespaces

Runtime sensor chạy trên node có thể quan sát host PID/cgroup/mount namespace. Enrichment service cần map đến:

- CRI/container ID và container runtime.
- Pod UID/namespace/name/container name.
- Node và owner controller.
- Image digest, image ID và workload labels/annotations an toàn.
- ServiceAccount name, không phải token value.
- Tenant/data classification từ nguồn inventory đáng tin.

Tùy runtime/kubelet/cgroup v1-v2, cách suy container ID từ cgroup path khác nhau; không coi regex path cố định dùng được trên mọi cluster.

### 10.2. Pod UID quan trọng hơn Pod name

StatefulSet có thể tạo lại Pod cùng tên nhưng UID mới; ReplicaSet tạo Pods mới khi rollout; Pod IP/host PID tái sử dụng. Dùng **Pod UID + time interval** để xác định đúng instance và tránh gán alert của phiên trước sang Pod mới.

### 10.3. Các tình huống đặc biệt

| Tình huống | Cần xử lý |
|---|---|
| Init container | Lifecycle ngắn, process có thể kết thúc trước enrich |
| Ephemeral container | Được thêm qua subresource; cần API audit/PSA/runtime context |
| Sidecar | Cùng Pod/localhost/volumes nhưng process/container ID khác |
| hostNetwork Pod | Network attribution có thể không còn Pod IP riêng |
| Static Pod | Có thể chạy từ kubelet host manifest, không qua admission CREATE thông thường |
| Docker ngoài Kubernetes | Không có Pod UID; cần host/container runtime metadata khác |
| Sandboxed runtime/VM-based Pod | Host sensor có thể thấy proxy/VMM thay vì guest syscalls |
| Restart loop | Nhiều container IDs và start times trong một Pod |
| Node reboot | Boot ID/monotonic timestamps thay, PID namespace IDs tái sử dụng |

### 10.4. Những field có thể không có

Một event có thể thiếu Pod UID khi runtime bắt quá sớm, pod đã bị xóa, API access lỗi hoặc sensor chạy trên host process không thuộc Pod. **Đừng gắn nhãn “host compromise” chỉ vì không giải được Pod metadata**. Giữ `container_context: unknown`, source/node/time để điều tra và đo enrichment failure rate.

### 10.5. Host process và node agent không phải tenant Pod

Node-level processes như kubelet, CRI runtime, CNI/CSI agents, OS daemons có thể có activity nguy hiểm nhưng hợp lệ. Nên tách baseline:

- Workload containers thường.
- Privileged system DaemonSets.
- Host OS/platform agents.
- CI runner / untrusted code node pool.
- VM sandbox runtime host-side processes.

Không suppress toàn bộ `kube-system` hoặc host PIDs vĩnh viễn: chính nhóm có quyền cao cũng là tài sản cần giám sát và bảo vệ.

### 10.6. User namespace ảnh hưởng diễn giải UID

Trong rootless/userns container, UID 0 bên trong có thể map sang host UID không đặc quyền. Event collector phải biết field `uid` ở **namespace nào**; nếu sensor chỉ thu host uid, “UID 100000” có thể tương đương container root của một Pod. Không gắn nhãn privilege escalation đơn giản từ host UID numeric.

### 10.7. Container lifecycle race

Process có thể phát sinh trước khi Kubernetes metadata cache nhận Pod `ADDED` event; sidecar/envoy proxy có thể bắt đầu trước app readiness. Thiết kế:

1. Thu raw event từ node với stable keys.
2. Thử enrich từ local runtime inventory trước.
3. Cache metadata theo Pod UID/container ID và time.
4. Cho phép late enrichment có giới hạn.
5. Ghi tỷ lệ unresolved events và TTL sau Pod deletion.

Không block sensor event flow chỉ vì API server tạm thời không reachable.

## 11. Đánh giá cảm biến eBPF và Linux Audit trước triển khai

### 11.1. Quyền triển khai là một rủi ro riêng

Để load/attach kernel-facing programs hoặc đọc audit/syscall data, nhiều công cụ cần quyền đặc biệt tùy kernel/distribution: `CAP_BPF`, `CAP_PERFMON`, `CAP_NET_ADMIN`, `CAP_AUDIT_READ`/`CAP_AUDIT_CONTROL` hoặc trong một số môi trường `CAP_SYS_ADMIN` và host mounts. Kubernetes Pod có thể cần hostPID/hostPath đến BPF fs, tracefs hoặc container runtime metadata.

**Không có danh sách capabilities chung cho mọi sản phẩm/version.** Tư duy đúng:

- Đọc vendor prerequisites theo kernel/feature version.
- Cấp tối thiểu và hạn chế agent vào node pool được quản trị.
- Ký/scan agent image và bảo vệ supply chain.
- Không mount host root hoặc runtime socket nếu có giải pháp scoped thay thế.
- Tách quyền đọc kernel telemetry và quyền tự động enforcement/kill Pod.
- Audit ai có thể thay rules/config và agent deployments.

### 11.2. CO-RE/BTF không bảo đảm chạy trên mọi node

eBPF Compile Once – Run Everywhere (CO-RE) và BTF giúp portable kernel structure accesses trên kernels hỗ trợ. Nhưng:

- BTF/hook có thể không có trên một số node kernels.
- Verifier constraints/hook semantics thay theo kernel versions.
- Các symbols/kprobes có thể khác nhau và không ổn định.
- Managed Kubernetes provider có security policies riêng.
- Sandbox guest kernel khác host kernel; host-side probe không luôn thấy guest syscalls.

Cần matrix node OS/kernel/BTF/runtime và tests sau upgrades.

### 11.3. Sensor nào chạy trong VM sandbox?

Nếu dùng gVisor/Kata/microVM, một host eBPF sensor có thể thấy VMM/proxy hoặc các host kernel operations chứ **không thấy toàn bộ guest processes/syscalls** theo cách thấy runc container. Muốn visibility guest-level có thể cần supported guest agent, runtime-specific tracing hooks hoặc application logs, nhưng agent trong guest có trust/overhead/attestation implications.

Nếu người vận hành khẳng định “100% process exec của mọi VM-based Pod”, yêu cầu **bằng chứng cụ thể** về instrumented layer và guest/host correlation; không chấp nhận chỉ vì eBPF đang chạy trên host.

### 11.4. Đo overhead và tác động khả dụng

Đánh giá:

- CPU/memory agent/node và event throughput.
- Kernel hook overhead trên syscall-heavy workload.
- Buffer allocation/queue bytes và event drop ratio.
- Audit backlog và failure modes.
- Container startup times, pod scheduling/evictions.
- Disk/network usage của event shipping.
- Latency p95/p99 của collector và detection engine.
- Hành vi khi SIEM/network unavailable: bounded buffering, drop/retry; không làm node hết disk.

Chỉ test trên staging/benchmark được phê duyệt; không bật audit toàn bộ `openat` trên production fleet rồi quan sát hệ thống “chịu nổi không”.

### 11.5. Bảo vệ đường kiểm soát sensor

Nếu attacker có cluster-admin/host-root hoặc quyền sửa DaemonSet config, họ có thể dừng/tắt sensor, thay rules hoặc xóa logs nếu không có control-plane separation. Cần:

1. Tách sensor config owner và application deployer.
2. Admission/RBAC bảo vệ DaemonSet/node access.
3. Signed runtime sensor images và protected image registry.
4. Sensor heartbeat/tamper alerts độc lập.
5. Immutable/log append-only shipping theo architecture.
6. Audit rule/config deployments/changes.
7. Alert khi node không có sensor coverage hoặc output lag kéo dài.

Một agent tự báo “healthy” chưa đủ nếu toàn bộ telemetry heartbeat cũng do chính agent/host bị compromise điều khiển; xem độ tin cậy nguồn giám sát.

## 12. Công cụ runtime observability: Falco, Tetragon, Tracee và lựa chọn nguồn

### 12.1. Chọn sản phẩm theo telemetry cần có, không theo nhãn “eBPF”

| Hướng / dự án | Khả năng tiêu biểu | Những điều phải kiểm tra |
|---|---|---|
| **Falco** | Runtime threat detection từ syscall/nguồn plugins và rules theo Falco fields/macros | Driver/kernel, ruleset version, plugin fields, sampling/event drop và output |
| **Cilium Tetragon** | eBPF-based process/FS/network observability, một số enforcement/tracing policies theo kernel/runtime support | Event type/selector scope, version/privileges, kernel/BTF, Pod metadata |
| **Aqua Tracee** | eBPF runtime security and tracing theo event selection/signature support | Kernel compatibility, event fields, signature version, collection mode |
| **Linux Audit/auditd** | Audit records/syscall/path/credential observations theo kernel rules | Audit rules/backlog, parser correlation, container enrichment |
| **Cilium/Hubble, CNI flow logs** | Network flows, policy verdicts và endpoint identity theo plugin | CNI/plugin compatibility, L3/L4/L7 coverage, NAT/sidecars |
| **Kubernetes API audit** | API server requests, userInfo, resources, stages và authorization path | Audit policy, redaction, latency and retention |
| **OpenTelemetry/collector** | Export, normalization, transport, trace/log/metric correlation | Không tự tạo kernel syscalls; cần nguồn sensor |

Không tuyên bố mọi dự án hỗ trợ cùng một event field hoặc prevention feature ở mọi release. Cần đối chiếu tài liệu chính thức của **phiên bản triển khai**, kernel, permissions, Kubernetes distribution và license/config.

### 12.2. Falco: rules cần biết nguồn field/macro

Ví dụ **tham khảo mang tính huấn luyện** về ý tưởng phát hiện shell trong container:

```yaml
# CONCEPTUAL FALCO-LIKE RULE.
# Không apply nguyên xi: phụ thuộc phiên bản Falco,
# syscall event source, macros 'spawned_process', plugin/ruleset.
- rule: Unexpected shell in standard app container
  desc: Shell process in a workload that normally should not start one
  condition: >
    spawned_process and container
    and proc.name in (sh, bash, dash)
  output: >
    Possible unexpected shell in container
    (time=%evt.time container=%container.id proc=%proc.name
    parent=%proc.pname user=%user.name)
  priority: WARNING
  tags: [container, process, runtime]
```

Điểm cần review:

- `spawned_process` có được định nghĩa/loaded trong ruleset đang dùng không?
- `container` là macro/field condition có sẵn như quy tắc Falco version không?
- Process shell có thể là entrypoint/healthcheck/batch Job hợp lệ?
- Output fields có được driver/plugin hỗ trợ và dữ liệu đã redacted?
- Need workload/class/namespace exception thay vì alert tất cả shell?
- Event có thấy exec success và process lineage đầy đủ không?

**Bài này không yêu cầu cài Falco hay nạp rule lên cluster.** Rule này là ví dụ để review logic; trong production nên dùng và kiểm thử syntax theo ruleset/vendor release, không mặc định copy/paste.

### 12.3. Tetragon và TracingPolicy

Tetragon có các cơ chế dựa trên kernel/eBPF để quan sát process execution và hoạt động khác, có CRDs/tracing policies tùy phiên bản. Một biểu mẫu policy logic:

```yaml
# PSEUDOPOLICY. KHÔNG PHẢI TracingPolicy API VALIDATED.
policy_id: observe-standard-app-exec
scope:
  namespace: production-web
  workload_class: standard-app
signals:
  - process_exec
  - file_open_sensitive
  - network_connect_unexpected
action: alert
data:
  include: [timestamp, pod_uid, container_id, pid, exe, uid, outcome]
  exclude: [raw_env, credentials, file_content, packet_payload]
```

Không áp YAML này như `kind: TracingPolicy`; schema, selectors, hook types và actions phải lấy từ **đúng Tetragon version**. Khi có chức năng enforcement, phải đánh giá khả năng deny/chặn với latency và compatibility, không bật trên node production chỉ để thử một alert.

### 12.4. Falco vs Tetragon vs Auditd không là phép chọn một

Một tổ chức có thể dùng:

- Falco cho alert/rules về unexpected process/file operations.
- Tetragon cho process lineage và các execution/security events theo supported hooks.
- Cilium/Hubble cho CNI flow verdict/Pod network identity.
- Kubernetes API audit cho RoleBinding, Pod creation và `pods/exec`.
- Auditd cho một số host-level authentication/filesystem syscall records.

Điểm khó nhất là chuẩn hóa identifiers, deduplicate, control event volume và đảm bảo **không thu cùng một hành động ba lần rồi đếm thành ba incidents**.

### 12.5. Signature-based vs behavior/baseline detection

| Hướng | Ví dụ | Điểm mạnh | Điểm yếu |
|---|---|---|---|
| Signature/rule | Shell trong app container | Rõ lý do, dễ negative-test | Evasion theo naming/allowlist, false positive |
| Baseline theo workload | App chỉ gọi DB, nay egress lạ | Phù hợp behavior cụ thể | Cold start, deployment changes, noisy workloads |
| Sequence/correlation | Shell → sensitive file → unexpected flow | Context mạnh hơn single event | Missing events/time skew, causal ambiguity |
| Anomaly/ML | Process tree lạ trong namespace | Có thể phát hiện pattern chưa viết rule | Explainability, drift, privacy, adversarial inputs |
| Integrity monitoring | Binary/config thay ngoài rollout | Gắn với desired state | Overlayfs/mount updates và approved changes |

Không chỉ dùng một anomaly score để tự động xóa Pod; cần explainability, owner review và severity policy.

### 12.6. Plugin event sources có thể không phải syscall

Một số detection engines hỗ trợ nhiều event sources; rule từ Kubernetes audit/plugin fields không phải runtime syscall rule. Khi review rule, luôn ghi:

- `source` và event semantics.
- Available fields/macros theo plugin version.
- Agent/kernel permissions.
- Process/container identity completeness.
- Output privacy requirements.
- Test fixture event schema.

Không kết luận rule sai chỉ vì một field không hiện: có thể thiếu plugin, version hoặc collector mapping.

## 13. Kubernetes API audit: tương quan thao tác quản trị với runtime

### 13.1. Audit policy có nhiều mức chi tiết

Kubernetes API auditing có thể ghi levels như `None`, `Metadata`, `Request` và `RequestResponse` theo audit policy. Stage như `RequestReceived`, `ResponseStarted`, `ResponseComplete` và `Panic` có thể có tùy request/stage configuration.

**Rủi ro dữ liệu:** Request/response bodies của Secrets hoặc resource nhạy cảm có thể chứa token/password/base64 values. Với giám sát runtime, thông thường metadata-level log cho các resources/operators quan trọng an toàn hơn full bodies, trừ khi security/legal controls cho phép.

### 13.2. Những API operations nên có telemetry

| API hoạt động | Tác động tới runtime | Kiểm soát/điều tra |
|---|---|---|
| `CREATE Pod`/update Deployment | Pod/processes mới trên node | So actor/image digest/admission/revisions |
| `pods/exec` / `pods/attach` | Truy cập interactive/runtime process | Join với process tree và session approval |
| `pods/ephemeralcontainers` | Container debug bổ sung vào Pod | Kiểm tra requester, RBAC và runtime exec |
| `create/update RoleBinding` | Thay quyền Kubernetes API | Correlate new API calls/secrets access |
| `create TokenRequest` | Cấp projected token theo permissions | Theo audience/SA/TTL, không log token |
| `create/update Secret` | Credentials được tạo/thay | Metadata/audit policy; không log data |
| `update Namespace` labels | Thay PSA/admission scope | Policy bypass/drift detection |
| `create/update DaemonSet` | Agent host-level privileges có thể thay | Review hostPath/caps/admission/owner |
| `create/update RuntimeClass` | Trỏ CRI handler mới | Cluster-scoped policy control |
| `delete Pod`/eviction | Runtime restart/cleanup | Phân biệt response với process crash |

### 13.3. API audit event không nhất thiết có object persisted

Một request `CREATE Pod` có thể bị RBAC hoặc admission từ chối; audit ở stage phù hợp vẫn ghi attempt theo policy. Không tự kết luận Pod đã được tạo từ một audit event `verb=create`: phải kiểm tra `responseStatus`/stage/object UID và state/lifecycle.

### 13.4. Một record audit giản lược, không có dữ liệu nhạy cảm

```json
{
  "apiVersion": "audit.k8s.io/v1",
  "kind": "Event",
  "level": "Metadata",
  "auditID": "synthetic-audit-001",
  "stage": "ResponseComplete",
  "requestURI": "/api/v1/namespaces/demo/pods",
  "verb": "create",
  "user": {
    "username": "system:serviceaccount:ci:deployer"
  },
  "objectRef": {
    "resource": "pods",
    "namespace": "demo",
    "name": "test-demo",
    "apiVersion": "v1"
  },
  "responseStatus": {"code": 201}
}
```

Đây là **fixture giản lược**; audit schema/stages/fields thật phải xem tài liệu API và cluster configuration. `code: 201` cho biết request được server ghi nhận thành công ở HTTP/API level trong ví dụ, **không** chứng minh container đã chạy.

### 13.5. Quyền cluster audit storage có độ nhạy cao

Audit logs có principal names, IP addresses, resource paths, error messages và đôi khi payloads. Cần RBAC/ACL, retention, mTLS, encryption at rest, tamper resistance, access logging và tenant partition theo policy. Không tập trung full cluster audit vào không gian mà application developer có thể chỉnh/xóa.

### 13.6. Runtime alert cần dẫn về change history

Khi process mới xuất hiện trong Pod:

1. Có Deployment rollout không?
2. Image digest đã thay?
3. Có `kubectl exec`/ephemeral debug session được cấp phép?
4. Có RoleBinding/SA/Namespace policy thay ngay trước không?
5. Có app traffic burst/incident khác không?
6. Runtime event là attempt hay success?

Không đưa lời kết “attacker tạo process” khi có bằng chứng rõ ràng đó là healthcheck hoặc Job mới được duyệt.

## 14. Chuẩn hóa event schema, timestamp và chất lượng attribution

### 14.1. Trước khi normalize, giữ raw semantics

Một Linux Audit record và CNI flow record không có cùng meaning; ép cả hai thành `action=access` làm mất giá trị điều tra. Schema cần tách:

- `kind`: `process.exec`, `file.open`, `network.flow`, `process.credential_change`, `k8s.audit`.
- `action`: syscall/API operation cụ thể.
- `phase`: attempted/entry, exit, state change, completed.
- `outcome`: success/denied/error/unknown.
- `source`: kernel audit, eBPF sensor, CNI exporter, API audit.
- `entity`: process/container/pod/node/cloud principal.
- `quality`: truncation/sampling/attribution status.

### 14.2. Schema naming nhất quán

Ví dụ prefix:

```text
event.id, event.kind, event.action, event.outcome,
event.occurred_at, event.ingested_at,
host.id, host.boot_id,
process.host_pid, process.pidns_pid, process.start_time_ns,
process.exe, process.uid, process.euid,
container.id, container.runtime,
k8s.cluster, k8s.namespace, k8s.pod.uid,
k8s.pod.name, k8s.container.name, k8s.service_account,
file.path, file.operation,
network.src.ip, network.dst.ip, network.dst.port,
event.quality.truncated, event.quality.attribution.
```

Đây là schema gợi ý tự định nghĩa, không tuyên bố đúng cú pháp OpenTelemetry semantic conventions hay ECS version. Nếu tổ chức theo một schema có sẵn, lập **mapping versioned** và tests bảo đảm không đánh mất outcome/source.

### 14.3. Normalization không xóa đơn vị đo

CPU/duration/bytes/exit code có units rõ; timestamps có UTC và monotonic fields nếu sensor cung cấp. Một event field `duration: 50` không có đơn vị dễ gây sai correlation. Integer `pid` thiếu namespace cũng vậy.

### 14.4. Không biến null thành false

| Dữ liệu | Giá trị thiếu | Giá trị false thực |
|---|---|---|
| `privileged` trong Pod spec | Không khai báo/default theo API | Explicit false |
| `allowPrivilegeEscalation` | Không rõ effective/default/PSA context | Explicit false |
| `file.open.outcome` | Source chỉ thấy entry | Kernel exit báo denied |
| `network.policy_verdict` | Exporter không có verdict | Explicit denied/blocked |
| `process.euid_after` | Không quan sát post-state | Xác nhận không đổi |
| `sensor.dropped_events` | Không cung cấp metric | 0 events dropped có evidence |

Empty field không phải bằng chứng secure. Khi sensor không hỗ trợ, gắn `not_collected` thay vì tự đặt `success=false` hay `drops=0`.

### 14.5. Enrichment phải có provenance

Một field `k8s.pod.uid` có thể đến từ:

- Kernel cgroup metadata được sensor map trực tiếp.
- Container runtime API.
- Kubernetes watch cache.
- Offline join trong SIEM.

Ghi `enrichment_source` và update time nếu cần cho investigation. Nếu cache stale do Pod restart, event có thể bị gắn sai tenant; do đó caching policy/lifecycle invalidation là security control.

### 14.6. Dedupe và duplicate delivery

Các collectors có thể retry gửi event khi không nhận acknowledgment; cùng event đến nhiều lần. Thiết kế idempotent ingestion theo source event ID/node/boot/session; khi source không có stable ID, dùng composite fingerprint thận trọng, **không xóa hai events thật chỉ vì cùng PID/command trong một giây**.

### 14.7. Event time và host clock

Nếu node-A lệch +90 giây, network flow node-B có thể “đến trước” process exec node-A trên biểu đồ dù thực tế ngược lại. Nên đo NTP sync/clock offset, giữ raw host time, store ingest time, và gắn time confidence. Các timeline có uncertainty cần ghi bằng range, không suy causality chỉ từ thứ tự hiển thị.

### 14.8. Schema migration và detector version

Khi đổi sensor/version/field naming:

1. Giữ schema version.
2. Mapping old/new trong pipeline.
3. Regression test parsers/rules trên events fixture.
4. Duy trì side-by-side hoặc compatibility window.
5. Alert parse errors và null spikes.
6. Không silently drop unknown event kinds.
7. Document unit/field semantics changes.

Điều tra sự cố lịch sử cần biết rule/schema version tại thời điểm event được ghi.

## 15. Thiết kế detection rule: baseline, độ tin cậy và exceptions

### 15.1. Không có rule nào hoàn hảo cho mọi workload

Một shell trong `nginx` app container có thể bất thường; shell trong một CI build container lại là hoạt động bình thường. Một `chmod` trong immutable app image có thể đáng ngờ; trong migration Job nó hợp lệ. Một TCP kết nối ngoài baseline có thể là exfiltration, nhưng cũng có thể là service endpoint mới sau release.

**Detection rule phải gắn với workload class, business context, time window và outcome.**

### 15.2. Xây inventory baseline

```yaml
# DOCUMENTATION FIXTURE; không phải Kubernetes/Falco/Tetragon policy.
workload: orders-api
namespace: prod-orders
owner: team-orders
image_digest: sha256:APPROVED_DIGEST_PLACEHOLDER
identity:
  uid: 10001
  service_account: orders-app
processes:
  expected_executables:
    - /app/orders-server
  interactive_shell: not-approved
filesystem:
  writable:
    - /tmp
  sensitive_read_paths:
    - /app/config
  immutable:
    - /app/bin
network:
  egress_dependencies:
    - orders-database:5432
    - internal-telemetry:4317
privilege:
  privileged_container: false
  expected_uid_change: none
  expected_host_capabilities: none
response:
  on_unexpected_shell: alert-and-triage
```

Baseline là policy intent; cần compare với actual runtime events và exception inventory. Đừng lưu credential/value của configuration file.

### 15.3. Độ ưu tiên dựa trên risk + corroboration

Một công thức xếp hạng định tính:

```text
Priority increases when:
  sensitive workload / untrusted actor,
  successful unexpected operation,
  multiple independent signals,
  matching process + Pod UID + time,
  no approved change or maintenance,
  unusual network/secret/API activity.

Priority decreases / confidence becomes uncertain when:
  result is unknown or denied,
  sensor dropped events,
  process/PID attribution ambiguous,
  legitimate startup/maintenance explanation,
  only a shared IP/namespace matches.
```

Không thay thế review bằng một số điểm không có phương pháp định nghĩa và validation.

### 15.4. Rule mẫu theo từng loại sự kiện

| Rule ID | Điều kiện chủ đạo | Để giảm false positives |
|---|---|---|
| PROC-001 | Shell success trong standard app container không có approval | Parent, image, workload class, `pods/exec` audit |
| PROC-002 | Binary exec từ writable path ngoài baseline | Digest/executable identity, approved installation steps |
| FILE-001 | Successful write/rename vào immutable app path | Deployment revision, updater PID, config projections |
| FILE-002 | Sensitive token path opened từ unexpected executable | Outcome, path context, token injection/projection |
| NET-001 | New egress destination ngoài declared dependencies | Proxy/NAT, DNS, rollout và approved change |
| NET-002 | Unexpected network flow bytes after sensitive file access | Causal uncertainty; flow payload không biết |
| PRIV-001 | Effective UID transitions to 0 unexpectedly | User namespace mapping, startup transitions, outcome |
| PRIV-002 | Host privilege/namespace/mount operation unusual for app | System agents exceptions, kernel support |
| API-001 | RoleBinding grants sensitive rights ngoài approval | Actor, policy owner, approved change ID |
| CORR-001 | Shell + sensitive-file open + unusual egress in same Pod/time | Join Pod UID/process lineage, account for lag |

### 15.5. Exception theo scope, không theo regex “tắt cảnh báo”

Một exception nên có:

```yaml
# DOCUMENTATION FIXTURE.
exception_id: RUNTIME-EXC-LAB-001
rule_id: PROC-001
namespace: prod-reports
workload: reports-migration-job
image_digest: sha256:APPROVED_MIGRATION_DIGEST
allowed_binary: /bin/sh
reason: "Approved one-time migration script"
owner: reports-platform
approver: security-oncall
expires_at: "2027-01-31T00:00:00Z"
evidence: "approved-change-reference"
scope_review: "before-every-next-deployment"
```

Không allowlist toàn bộ `sh` trên mọi namespace, hoặc “mọi events từ kube-system”, chỉ để giảm alert count. Mỗi exception cần expiry/review; actor không được tự tạo annotation `security-skip=true` để vô hiệu hóa mandatory detection.

### 15.6. Chạy rule ở audit-only trước block

Quy trình:

1. Viết giả thuyết và event schema.
2. Unit test bằng events giả có positive/negative/edge cases.
3. Chạy alert-only trên staging (không gỡ Pod).
4. Đo detection coverage, event loss, false positive, owner impact.
5. Triaging playbook và exception approval.
6. Nếu sản phẩm có enforcement, test khả năng rollback/compatibility trước.
7. Tăng scope theo canary/namespace tiers.
8. Revalidate sau sensor/kernel/workload upgrades.

Block một syscall hoặc kill Pod chỉ nên làm khi risk owner và platform có phê duyệt; đây là hành động có thể phá ứng dụng hoặc mất dữ liệu.

### 15.7. Không đánh đồng detector rule và forensic proof

Rule PROC-001 có thể được gọi là “unexpected shell” nhưng không phải bằng chứng user đã khai thác lỗ hổng. Rule FILE-002 có thể chứng minh process cố mở token, không chắc token đã đọc. Rule NET-002 có thể thấy outbound bytes, không chắc có exfiltration. Alert text và incident narrative phải nói đúng **what observed**, **what inferred** và **what still unknown**.

## 16. Hai mươi use case giám sát thường gặp

| Use case | Signal | Secondary evidence | Mức thận trọng |
|---|---|---|---|
| Shell ngoài baseline | `execve` success, parent | Pod image/entrypoint, `pods/exec` audit | Legitimate debug/entrypoint |
| Tool quản trị được chạy | Process exec of admin binary | Change ticket, SA/actor | Binary name không chứng minh ý định |
| Process mới từ writable mount | Executable path and exec | Mount/readOnly/creator process | Path aliases/overlayfs |
| Suspected file tamper | Successful write/rename/unlink | Image digest, deployment revision | FD/path mapping |
| Token path access | File open/LSM event | SA token mount, eUID, intended process | Attempt vs actual read |
| Group permission change | `chmod/chown` success | Data owner, migration Job, ACL | May be legitimate repair |
| Privilege transition | UID/GID change outcome | Userns, no_new_privs, parent | Host root ≠ container root |
| Capability operation | `capset/prctl`/kernel operation | Effective caps, workload class | Not all calls are elevation |
| Namespace manipulation | `unshare/setns` | Pod privileges, approved agent | Some tools do this legitimately |
| Host mount interaction | Mount/file operations | Pod hostPath, runtime/node audit | Namespace/path context |
| Unexpected public egress | Socket/flow | CNI verdict, DNS, rollout | May be new dependency |
| External DNS anomaly | DNS logs | Proxy/SNI/flow | DNS query ≠ connection |
| Large outbound transfer | Flow bytes | Application logs, DLP policy | Bytes ≠ sensitive content |
| API RoleBinding drift | Kubernetes audit | GitOps/approval record | API actor vs runtime actor |
| New privileged Pod | Pod CREATE/admission/runtime | Controller owner, exception | Existing Pods may predate rule |
| Interactive exec session | `pods/exec` audit + process | Operator identity/session approval | Missing exec event ≠ no action |
| Unexpected CI runtime process | Exec + image/tag | PR trust, runner identity | Build tools execute many binaries |
| Crypto-mining suspicion | CPU/network/process patterns | Image and app baseline | CPU burst alone insufficient |
| Sensor stop/tamper | Missing heartbeat/events, agent update | Node health, RBAC/audit | Node offline vs attacker |
| Short-lived suspicious Pod | Pod create/delete + runtime events | UID/cache/lifecycle, image digest | Missing events at startup possible |

**Không coi tên use case là detection đã có**: mỗi dòng cần implementation, event-source coverage, false positive evaluation, owner và runbook riêng.

## 17. Bảo vệ dữ liệu telemetry: logs có thể trở thành kho bí mật mới

### 17.1. Tại sao runtime events nhạy cảm?

Process arguments, environment, file paths, network DNS names và Kubernetes metadata có thể chứa:

- Access tokens đặt nhầm trên command line.
- Database connection URLs có password.
- API keys trong flags/env hoặc file path.
- Tên người dùng, customer IDs, tenant identifiers.
- Internal service names, infrastructure addresses.
- ServiceAccount names/RoleBindings và audit metadata.
- Secrets khi công cụ capture file contents hoặc payload theo cấu hình nguy hiểm.

Một pipeline bảo mật nhưng thu thập quá mức và cho nhiều người truy cập có thể làm tăng blast radius. **Giảm dữ liệu từ đầu** tốt hơn “log hết rồi redact bằng một truy vấn SIEM về sau”.

### 17.2. Thu mức dữ liệu tối thiểu

| Field | Giá trị điều tra | Nguy cơ | Phương án giảm thiểu |
|---|---|---|---|
| Executable path | Xác định process ngoài baseline | Lộ internal paths/tenant names | Normalize hoặc scope access |
| Full argv | Hỗ trợ một số detections | Có thể chứa password/token | Tắt hoặc redact flags nhạy cảm, ưu tiên proc.name/exe |
| Full environment | Thường không cần | Chứa secrets | Không thu mặc định |
| File path | Phát hiện sensitive path access | User/customer names trong path | Path category/template/hashed path |
| File contents | Điều tra forensics có điều kiện | Rò toàn bộ dữ liệu | Không thu trong routine monitoring |
| Network 5-tuple | Egress detection | Infrastructure topology/IP privacy | RBAC, TTL, truncate/hash theo policy |
| HTTP URL/query | App request context | Token/PII trong query | Bỏ query/headers hoặc redact |
| Kubernetes audit body | Forensic details | Secret.data, credentials | Metadata level, scoped exceptions |
| Pod UID/image digest | Correlation | Internal infrastructure context | Retention/access partitions |

### 17.3. Redaction trước và sau enrichment

Thiết kế dữ liệu theo tầng:

1. **Sensor collection:** Chỉ capture fields cần, không lấy env/file payload.
2. **Collector privacy filter:** Normalize token patterns, truncate paths/argv theo chính sách; không in raw data khi parse lỗi.
3. **Enrichment:** Ghép Pod/tenant IDs từ nguồn đáng tin, hạn chế truy cập sensitive labels.
4. **Storage:** Encryption, tenant-aware RBAC, retention, tamper-resistance.
5. **Export/incident ticket:** Chỉ chứa metadata và references, không copy raw secrets.

Nếu phải lưu raw high-fidelity events cho forensics, dùng separate restricted tier với approvals và TTL ngắn, không mở cho mọi developer.

### 17.4. Redaction không chỉ là regex token

Một password có thể:

- Nằm trong `--password=value`.
- Ở URL `https://user:pass@host`.
- Nằm trong base64/token tùy format.
- Bị split vào nhiều argv parts.
- Là customer name/ID được mã hóa.
- Nằm trong custom application arguments.

Regex tự viết khó bảo đảm 100%. Chiến lược giảm rủi ro tốt nhất là **không đặt secrets trên command line**, hạn chế capture argv/env, dùng allowlist fields, classification và access controls.

### 17.5. Multi-tenant observability

Một tenant không nên xem được process/path/DNS của tenant khác chỉ vì cả hai share node sensor. Phân quyền ở tầng backend theo tenant/project/scope, hạn chế console/export tokens, audit truy cập và giới hạn cross-tenant search. SOC/platform có thể cần view rộng nhưng phải theo role được duyệt.

### 17.6. Retention theo nhu cầu điều tra

Retention cân bằng:

- Mức độ nhạy của events.
- Mục đích bảo mật, audit và quy định áp dụng.
- Event rate/storage cost.
- Khả năng điều tra late-discovered incidents.
- Data subject/tenant obligations.
- Right-to-delete hoặc legal hold khi phù hợp.

Không ghi “lưu 365 ngày” như mặc định toàn cầu. Xác định policy tổ chức và mức dữ liệu (raw/detail/aggregate) có thời hạn khác nhau. Nếu cần retention dài cho evidence, lưu aggregates/sanitized metadata thay raw argv.

### 17.7. Log integrity và chain of custody

Để dùng trong incident:

- Ghi source/node/collection time/schema version.
- Bảo vệ timestamp and ingestion provenance.
- Bảo vệ access logs và write-once/immutable store theo khả năng.
- Hash/sign bundles khi chuyển cho forensics theo quy trình.
- Kiểm soát hệ thống SIEM/admin roles độc lập workload owners khi cần.
- Ghi gaps/drops và không sửa/xóa raw evidence tùy tiện.

Một checksum chỉ bảo vệ integrity của bundle hiện tại, không chứng minh sensor đã thu tất cả events.

### 17.8. Quyền truy cập node sensor là dữ liệu có giá trị cao

Sensor có khả năng quan sát processes/filenames trên mọi tenants của node thường có quyền host khá lớn. Hạn chế ai được:

- Sửa DaemonSet image/config/privileges.
- Đổi event filters/rules.
- Đọc raw telemetry.
- Dừng agent hoặc xóa buffer.
- Thiết lập destinations/webhooks xuất dữ liệu.
- Chạy commands trong sensor Pod hoặc trên host.

Audit riêng các thao tác quản trị này; phòng chống telemetry exfiltration cũng là một phần của security design.

## 18. Hiệu năng, event loss và độ tin cậy vận hành

### 18.1. Điều gì xảy ra khi một node phát nhiều events?

Một ứng dụng tạo nhiều files nhỏ hoặc chạy nhiều subprocesses có thể phát hàng ngàn syscall events/giây. Nếu sensor capture mọi `openat`/`write`/`connect` và collector chậm:

- Ring/perf buffer có thể overflow.
- User-space consumer không đọc đủ nhanh.
- Backpressure lên queue/collector/store.
- Agent CPU/memory tăng, có thể bị throttling/OOM.
- SIEM ingestion lag tăng; alerts đến muộn.
- Rule correlation bị thiếu một nửa chuỗi sự kiện.

Đây là lý do **filter tại nguồn, theo workload/risk, đo drops và test bursts** cần thiết hơn việc capture toàn bộ không giới hạn.

### 18.2. Chỉ số SLO cần xác định

| SLO/metric | Câu hỏi | Ghi chú |
|---|---|---|
| Node sensor coverage | Bao nhiêu node Linux dự kiến đang có sensor healthy? | Exclusions/VM guest rõ |
| Hook attach success | Bao nhiêu event classes đang được quan sát? | Kernel/BTF/privileges |
| Event drop/loss | Mất bao nhiêu theo source/buffer? | Counter 0 cần supporting metric |
| Event ingestion lag | `ingested_at - occurred_at` p50/p95/p99? | Clock skew có thể bóp méo |
| Parse failures | Bao nhiêu events không normalize được? | Alert schema drift |
| Metadata enrichment success | Bao nhiêu events resolve được Pod UID? | Short-lived workloads/loops |
| Alert delivery latency | Sự kiện tới SOC trong bao lâu? | End-to-end, không chỉ sensor |
| Detection recall on fixtures | Positive tests có alert? | Chỉ là synthetic coverage |
| False positive rate | Bao nhiêu alerts được owner xác nhận benign? | Cần sampling/triage policy |
| Agent resource usage | CPU/memory/storage/network overhead | Baseline under load |
| Retention/access | Có giữ đủ evidence mà không lộ data? | Security+compliance |
| Heartbeat/tamper | Sensor nào vắng/lỗi lâu? | Independent view nếu có |

Không định nghĩa ngưỡng tùy tiện như “mọi node 100% event capture” khi kernel/source không hỗ trợ; đặt mục tiêu đo được và ghi exceptions.

### 18.3. Loss counters không luôn đồng nhất

Tùy công cụ:

- Kernel ring buffer lost events.
- Perf buffer lost samples.
- Userspace queue drops.
- Throttled/sampled events theo filter.
- Collector parse or export failures.
- Backend ingestion rejection.

Những counters cần được **quy về từng tầng**; “Falco drop 0” không nói collector hoặc SIEM đã nhận đầy đủ. Một sensor không có metric loss không nên bị hiểu là loss=0.

### 18.4. Sizing theo peak, không chỉ average

```text
Example sizing worksheet (illustrative):
  Nodes: 50
  Average events/node/sec: 150
  Burst events/node/sec: 1,000
  Average normalized bytes/event: 500

Average raw ingest:
  50 * 150 * 500 = 3,750,000 bytes/sec

Simultaneous burst:
  50 * 1,000 * 500 = 25,000,000 bytes/sec

Before considering metadata/index, compression, replication, retries,
queue overhead, retention, and real workload characteristics.
```

Không lấy con số worksheet làm capacity recommendation cho một cluster thật. Nếu pipeline khó chứa burst, dùng selective collection, traffic shaping, tiered retention, queue sizing và risk-based rules; không âm thầm drop loại sự kiện critical.

### 18.5. Sensor outage phải được coi như security signal

```text
Expected:
  Every node has sensor version approved and heartbeat < threshold.

Observed:
  Sensor on node-a stopped reporting for 12 minutes.

Investigation:
  Node down? Network partition? DaemonSet upgrade?
  Agent crash? RBAC/config changed? Host compromise?
  CNI/collector outage? Time skew?

Do not assume compromise; do not assume healthy.
```

Sự vắng mặt telemetry phải có alert riêng và được điều tra, nhưng cần phân biệt bảo trì/node scale-in với hoạt động phá giám sát.

### 18.6. Bảo vệ node khỏi monitoring overload

- Giới hạn CPU/memory agent hợp lý, dành priority class cho platform control khi được phê duyệt.
- Không dùng host disk không giới hạn để buffer logs.
- Có spool quota, drop policy và metric.
- Tối ưu rule/filter, tránh quá nhiều wildcard file watches.
- Dùng batching/compression mà vẫn giữ event IDs/outcomes.
- Có autoscaling/backend capacity plan và circuit breakers.
- Test upgrade/rollback/rollout order.
- Không tự động retry vô hạn khiến network/storage bị nghẽn.

Nếu chính sensor gây node instability, đó cũng là an toàn hệ thống cần xử lý, không chỉ “một dashboard đang chậm”.

### 18.7. eBPF runtime sensor và Linux kernel upgrades

Mỗi lần thay node image/kernel:

1. Xác minh BTF/tracepoints/kprobe support.
2. Kiểm tra sensor kernel program load/attach successes.
3. Chạy synthetic process/file/network/privilege fixtures trong sandbox.
4. So sánh event schema/fields/outcomes.
5. Đo drops/agent overhead.
6. Kiểm tra Pod UID/cgroup mapping và guest VM coverage.
7. Có canary node pool và rollback plan.

Một DaemonSet pod `Running` nhưng eBPF attach bị lỗi có thể tạo **silent visibility gap**.

## 19. Ví dụ bộ sự kiện giả lập để luyện phân tích

### 19.1. Mục đích của dữ liệu

Để không cần chạy eBPF hoặc thao tác Pod thật, dùng một tập **synthetic records** có khóa tương quan. Mỗi bản ghi dưới đây là tình huống huấn luyện, không phải log từ cluster. Chúng không chứa secrets, file content hoặc network payload.

### 19.2. Tập 8 records (JSON Lines)

```jsonl
{"event_id":"e01","time":"2026-12-14T09:00:00Z","kind":"process.exec","pod_uid":"p-web-01","container_id":"c-web-01","pid":20,"exe":"/app/web","outcome":"success"}
{"event_id":"e02","time":"2026-12-14T09:01:00Z","kind":"process.exec","pod_uid":"p-web-01","container_id":"c-web-01","pid":31,"parent_exe":"/app/web","exe":"/bin/sh","outcome":"success"}
{"event_id":"e03","time":"2026-12-14T09:01:03Z","kind":"file.open","pod_uid":"p-web-01","container_id":"c-web-01","pid":31,"path":"/app/private/config.yaml","outcome":"success"}
{"event_id":"e04","time":"2026-12-14T09:01:05Z","kind":"network.connect","pod_uid":"p-web-01","container_id":"c-web-01","pid":31,"dest_ip":"198.51.100.25","dest_port":443,"outcome":"success"}
{"event_id":"e05","time":"2026-12-14T09:01:08Z","kind":"process.credential_change","pod_uid":"p-web-01","container_id":"c-web-01","pid":31,"requested_euid":0,"outcome":"denied"}
{"event_id":"e06","time":"2026-12-14T09:02:00Z","kind":"process.exec","pod_uid":"p-job-02","container_id":"c-job-02","pid":13,"exe":"/bin/sh","outcome":"success"}
{"event_id":"e07","time":"2026-12-14T09:02:01Z","kind":"file.write","pod_uid":"p-job-02","container_id":"c-job-02","pid":13,"path":"/tmp/report.txt","outcome":"success"}
{"event_id":"e08","time":"2026-12-14T09:03:00Z","kind":"network.flow","pod_uid":"p-web-01","container_id":"c-web-01","dest_ip":"198.51.100.25","dest_port":443,"bytes_out":1024,"outcome":"observed"}
```

Mỗi dòng có `time` ở UTC, event ID riêng, Pod UID và container ID. Những bản ghi này cố ý **lược bỏ** host boot ID, PID start time, network policy verdict và process lineage đầy đủ. Trong một hệ thống thật, những thiếu hụt đó làm hạn chế mức tin cậy của join, dù fixture có thể dùng để minh họa logic.

### 19.3. Hai workload baselines

```yaml
# DOCUMENTATION FIXTURE.
workloads:
  p-web-01:
    class: standard-web
    expected_executables: ["/app/web"]
    allowed_writes: ["/tmp"]
    allowed_egress:
      - "192.0.2.55:5432"
    privilege_transitions: []
  p-job-02:
    class: approved-batch
    expected_executables: ["/bin/sh"]
    allowed_writes: ["/tmp"]
    allowed_egress: []
    privilege_transitions: []
```

`p-web-01` có chuỗi e02/e03/e04/e05 đáng điều tra; `p-job-02` chạy shell và ghi `/tmp` phù hợp baseline của Job. **Không** coi e08 chứng minh exfiltration của nội dung `config.yaml`: flow chỉ ghi 1.024 outbound bytes theo fixture.

### 19.4. Ma trận diễn giải kỳ vọng

| Event ID | Quan sát | Cách diễn giải |
|---|---|---|
| e01 | Executable web server expected | Benign baseline, không alert |
| e02 | Shell success, parent web server | PROC-001 candidate |
| e03 | Config file open success | FILE-002 candidate, cần data classification |
| e04 | Unexpected public IP connect | NET-001 candidate |
| e05 | Requested eUID 0 denied | PRIV-001 attempt, **không elevated** |
| e06 | Shell trong approved batch Job | Benign/exemption có scope |
| e07 | Write dưới `/tmp` của approved Job | Benign nếu path/actor đúng |
| e08 | Outbound bytes trên flow từ Pod web | Tăng ưu tiên investigation, không chứng minh contents |

### 19.5. Những giới hạn của fixture

Tập này không chứng minh e02 đã được trigger bởi một HTTP request, e03 đã đọc bytes cụ thể, e08 gửi config hay e05 đã nâng UID. Nó chỉ hỗ trợ **detection logic exercise**. Một investigation thật cần sensor health, event source semantics, application traces, network policy, API audit và confirmation.

## 20. Quy trình thử nghiệm an toàn cho runtime monitoring

### 20.1. Nguyên tắc tổ chức lab

Các lab trong bài được chia mức:

- **Offline:** Đọc dữ liệu giả, bảng hoặc code Python standard library không kết nối mạng.
- **Local benign:** Chỉ thao tác thư mục tạm do người học sở hữu và process không có đặc quyền, nếu tự thực hiện.
- **Kubernetes sandbox read-only:** Dùng `kubectl auth can-i`, `kubectl get`/JSONPath với quyền đã cấp.
- **Optional canary sensor validation:** Chỉ khi platform owner đã triển khai sensor ở sandbox và cấp telemetry đã redacted.

**Không cài Falco/Tetragon/auditd, không chỉnh Linux audit rules/kernel settings, không chạy DaemonSet privileged, không mở Docker socket hoặc tạo network exfiltration lab trên production.**

### 20.2. Trình tự kiểm chứng bốn chiều

1. **Positive:** Synthetic event đúng điều kiện tạo đúng alert.
2. **Negative:** Legitimate workload behavior không bị gán alert sai.
3. **Edge case:** Missing outcome, timestamp skew, loss, PID reuse, absent Pod UID.
4. **Observability health:** Sensor/collector coverage và event drops được ghi, không suy từ không có alert.

### 20.3. Bằng chứng lab nên nộp

```text
Lab ID:
  ...
Fixture version and inputs:
  ...
Expected detections:
  ...
Observed detections (if run):
  ...
False positive tests:
  ...
Missing-field/loss tests:
  ...
Security/privacy assessment:
  ...
Limitations of the evidence:
  ...
Reviewer:
  ...
```

Chỉ ghi **actual observed results** nếu người học đã thực chạy test ở môi trường phù hợp. Một output được in trong tài liệu là **expected output**, không phải bằng chứng test đã chạy ở cluster thật.

## 21. Lab A — Phân tích thủ công sự kiện tiến trình, tệp, mạng và nâng quyền

### 21.1. Mục tiêu

Lab A **100% offline**, không dùng cluster, Docker, Python hay quyền admin. Dùng tám sự kiện giả lập ở mục 19 để viết một báo cáo evidence-based mà không đọc nội dung file, secret hoặc network payload.

### 21.2. Bước A1 — Phân nhóm

Tạo bảng:

| Event ID | Nguồn giả định | Nhóm | Outcome | Pod UID | Có cần investigate? |
|---|---|---|---|---|---|
| e01 | Process sensor | Process exec | success | p-web-01 | Không, baseline |
| e02 | Process sensor | Process exec | success | p-web-01 | Có |
| e03 | File sensor | File open | success | p-web-01 | Có, theo classification |
| e04 | Socket sensor | Network connect | success | p-web-01 | Có |
| e05 | Credential sensor | Credential change attempt | denied | p-web-01 | Có, nhưng không thành root |
| e06 | Process sensor | Process exec | success | p-job-02 | Không, approved Job |
| e07 | File sensor | File write | success | p-job-02 | Không, path thuộc allowlist |
| e08 | CNI exporter | Network flow | observed | p-web-01 | Bổ sung context, không đủ attribution PID |

Điền cột `source_version`/`metadata_quality` giả định còn thiếu để thấy vì sao nguồn thực tế cần thêm thông tin.

### 21.3. Bước A2 — Ghép sự kiện theo Pod và process

Vẽ sequence:

```text
Container c-web-01 / Pod p-web-01:
  e01: normal web app starts
  e02: web app -> shell
  e03: shell PID 31 opens /app/private/config.yaml
  e04: shell PID 31 connects external IP:443
  e05: same PID requests eUID 0, denied
  e08: Pod-level outbound flow, PID attribution missing
```

**Không** tự thêm một giả định “shell đã chuyển config ra ngoài”; e08 chỉ có flow bytes và thiếu process identity. Bản ghi có PID 31 còn thiếu start time nên chỉ đáng dùng trong cùng một synthetic fixture/time window.

### 21.4. Bước A3 — Phân biệt ba loại kết luận

- **Observed:** e02 exec shell success, e03 file open success, e04 connect success, e05 UID change denied.
- **Inferred:** Có khả năng chuỗi hoạt động không phù hợp baseline của web service.
- **Unknown:** Ai phát lệnh, dữ liệu nào được truyền, có RCE hay không, có successful privilege escalation hay không (e05 cho thấy attempt đó denied).

### 21.5. Bước A4 — Đánh giá negative case

Với e06/e07, đừng gắn nhãn malicious chỉ vì shell và file write. Job baseline cho phép `/bin/sh` và `/tmp/report.txt`. Nếu đổi policy khiến một Jobs đáng tin vẫn báo động, ghi đó là false positive, không xóa evidence hoặc thêm allowlist toàn namespace.

### 21.6. Bước A5 — Câu hỏi mở

1. Nếu e03 là `outcome: denied`, alert severity thay đổi thế nào?
2. Nếu e04 không thấy do sensor drops, có thể kết luận không có egress không?
3. Nếu e02 và e04 thuộc container IDs khác nhau cùng Pod, có thể gán cùng process không?
4. Nếu event e08 được ghi 2 phút trễ, so timestamp nào?
5. Nếu có `pods/exec` audit do SRE được duyệt ở 09:00:59, điều đó ảnh hưởng triage ra sao?
6. Nếu image vừa rollout với healthcheck shell hợp lệ, exception nên scope thế nào?
7. Nếu web Pod thuộc tenant nhạy cảm, mức ưu tiên nào cần tăng?
8. Field nào có thể chứa secret và không được gửi vào incident ticket?

### 21.7. Đáp án trọng tâm

Một correlation alert tốt kết luận **có chuỗi sự kiện đáng ngờ cần điều tra**, nêu rõ source/outcome/uncertainty, không khẳng định việc lộ dữ liệu/nâng quyền nếu thiếu bằng chứng. Negative case e06/e07 không nên alert trong điều kiện baseline đã cho.

## 22. Lab B — Bộ phát hiện tương quan bằng Python standard library (offline)

### 22.1. Phạm vi

Chương trình dùng **fixtures hardcoded trong bộ nhớ**, không mở file, không kết nối API, không truy cập internet, không cài package và không thực thi syscall giám sát. Worker **chỉ soạn ví dụ, không chạy Python**. Người học có thể lưu thành `runtime_event_lab.py` trong thư mục học riêng rồi dùng Python 3 hỗ trợ f-strings/standard library để chạy.

Mục tiêu là mô phỏng:

- Correlation theo Pod UID, container ID và PID.
- Event trong cửa sổ 15 giây.
- Shell thực thi thành công ngoài baseline.
- File open sensitive path **thành công**.
- Kết nối ngoài baseline.
- Nâng eUID bị từ chối được ghi thành **attempt**, không thành công.
- Job batch chạy shell hợp lệ không bị gắn alert.
- Negative tests không nhầm event container khác hoặc outcome denied.

### 22.2. Script hoàn chỉnh

```python
#!/usr/bin/env python3
"""Synthetic runtime telemetry lab; no filesystem writes/network/API calls."""

from datetime import datetime


def ts(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


events = [
    dict(id="e01", time="2026-12-14T09:00:00Z",
         kind="process.exec", pod="p-web-01", container="c-web-01",
         pid=20, exe="/app/web", outcome="success"),
    dict(id="e02", time="2026-12-14T09:01:00Z",
         kind="process.exec", pod="p-web-01", container="c-web-01",
         pid=31, exe="/bin/sh", parent_exe="/app/web",
         outcome="success"),
    dict(id="e03", time="2026-12-14T09:01:03Z",
         kind="file.open", pod="p-web-01", container="c-web-01",
         pid=31, path="/app/private/config.yaml", outcome="success"),
    dict(id="e04", time="2026-12-14T09:01:05Z",
         kind="network.connect", pod="p-web-01", container="c-web-01",
         pid=31, dest_ip="198.51.100.25", dest_port=443,
         outcome="success"),
    dict(id="e05", time="2026-12-14T09:01:08Z",
         kind="process.credential_change", pod="p-web-01",
         container="c-web-01", pid=31, requested_euid=0,
         outcome="denied"),
    dict(id="e06", time="2026-12-14T09:02:00Z",
         kind="process.exec", pod="p-job-02", container="c-job-02",
         pid=13, exe="/bin/sh", parent_exe="/app/approved-job",
         outcome="success"),
    dict(id="e07", time="2026-12-14T09:02:01Z",
         kind="file.write", pod="p-job-02", container="c-job-02",
         pid=13, path="/tmp/report.txt", outcome="success"),
]

BASELINES = {
    "p-web-01": {
        "kind": "standard-web",
        "shell_parent": "/app/web",
        "sensitive_paths": {"/app/private/config.yaml"},
        "allowed_egress": {("192.0.2.55", 5432)},
    },
    "p-job-02": {
        "kind": "approved-batch",
        "shell_parent": None,
        "sensitive_paths": set(),
        "allowed_egress": set(),
    },
}


def within(event, pivot, seconds=15):
    delta = (ts(event["time"]) - ts(pivot["time"])).total_seconds()
    return 0 <= delta <= seconds


def same_process(event, pivot):
    # Real systems ALSO need host node, pid namespace and process start time.
    return (
        event.get("pod") == pivot.get("pod")
        and event.get("container") == pivot.get("container")
        and event.get("pid") == pivot.get("pid")
    )


def analyze(records):
    findings = []
    for pivot in records:
        if pivot.get("kind") != "process.exec":
            continue
        if pivot.get("outcome") != "success":
            continue
        if pivot.get("exe") not in {"/bin/sh", "/bin/bash", "/bin/dash"}:
            continue

        baseline = BASELINES.get(pivot.get("pod"))
        if not baseline or baseline["kind"] != "standard-web":
            continue
        if pivot.get("parent_exe") != baseline["shell_parent"]:
            continue

        related = [
            e for e in records
            if e is not pivot
            and same_process(e, pivot)
            and within(e, pivot)
        ]

        file_access = [
            e["id"] for e in related
            if e.get("kind") == "file.open"
            and e.get("outcome") == "success"
            and e.get("path") in baseline["sensitive_paths"]
        ]
        network = [
            e["id"] for e in related
            if e.get("kind") == "network.connect"
            and e.get("outcome") == "success"
            and (e.get("dest_ip"), e.get("dest_port"))
            not in baseline["allowed_egress"]
        ]
        denied_privilege = [
            e["id"] for e in related
            if e.get("kind") == "process.credential_change"
            and e.get("requested_euid") == 0
            and e.get("outcome") == "denied"
        ]

        findings.append({
            "pod": pivot["pod"],
            "pivot": pivot["id"],
            "sensitive_file": file_access,
            "unexpected_egress": network,
            "denied_euid0_attempt": denied_privilege,
        })
    return findings


findings = analyze(events)
assert len(findings) == 1
assert findings[0]["pivot"] == "e02"
assert findings[0]["sensitive_file"] == ["e03"]
assert findings[0]["unexpected_egress"] == ["e04"]
assert findings[0]["denied_euid0_attempt"] == ["e05"]
print("web findings:", findings[0])

# Negative: a denied file-open attempt is NOT a successful file open.
denied_file = dict(events[2], outcome="denied")
with_denied_file = [*events[:2], denied_file, *events[3:]]
assert analyze(with_denied_file)[0]["sensitive_file"] == []

# Negative: an identical PID in another container is NOT the same process.
other_container = dict(events[3], container="c-other")
with_other_container = [*events[:3], other_container, *events[4:]]
assert analyze(with_other_container)[0]["unexpected_egress"] == []

# Negative: an approved batch shell is NOT an unexpected web shell.
assert all(row["pod"] != "p-job-02" for row in findings)

# Negative: no observed egress event does not prove no egress occurred.
without_network = [e for e in events if e["id"] != "e04"]
assert analyze(without_network)[0]["unexpected_egress"] == []

print("LAB PASS")
```

### 22.3. Expected output

```text
web findings: {'pod': 'p-web-01', 'pivot': 'e02', 'sensitive_file': ['e03'], 'unexpected_egress': ['e04'], 'denied_euid0_attempt': ['e05']}
LAB PASS
```

**Lưu ý:** Output ở trên là kết quả **dự kiến** khi chạy script như được viết; nó không phải kết quả thực thi của Worker trên máy người học. Script chỉ có fixtures, không thể chứng minh một workload thật đã bị tấn công.

### 22.4. Vì sao script chủ động không kết luận exfiltration?

- `file.open` success chưa cho biết bytes thực sự được đọc.
- `network.connect` success chưa cho biết nội dung gửi.
- Network flow e08 có bytes, nhưng không có PID và có thể do process khác trong Pod.
- Cùng PID trong một khoảng ngắn chưa đủ chắc nếu không có process start time, host boot ID và PID namespace.
- Một process bị RCE có thể vẫn dùng các allowed app APIs bình thường.

Trong hệ thống thật, confidence cần data source, process lineage/FD flow, timestamps, application request trace, network context và analyst review.

### 22.5. Nhiệm vụ mở rộng

1. Thêm field `process_start_time_ns` và `node_boot_id` vào fixture; sửa `same_process`.
2. Thêm egress event cùng PID nhưng cách pivot 30 giây; phải không match window 15 giây.
3. Thay `network.connect.outcome` thành `denied`; không được ghi đã established.
4. Thêm event từ Pod khác nhưng cùng IP; không match.
5. Thêm field `quality.sensor_drops=unknown` và đề xuất status `INSUFFICIENT_EVIDENCE`.
6. Thêm `process.exec` shell trong approved maintenance interval và scope exception.
7. Thêm network `flow` chỉ có Pod UID và thử biểu diễn correlation yếu hơn theo confidence.
8. Thêm test timestamp ngược do clock skew; không sửa code bằng cách sắp events theo ingestion time mà bỏ qua source time.
9. Thêm output JSON không chứa arguments, env, file contents.
10. Viết một báo cáo dài 200–300 từ phân biệt *observed, inferred, unknown*.

### 22.6. Tại sao không dùng simulator làm production detector?

Script không quan sát kernel, không có event stream, không xử lý PID reuse thật, namespace mapping, rate limiting, duplicate delivery, JSON schema migration, event loss, signed telemetry hoặc SIEM privacy. Nó chỉ là **unit-test của ý tưởng correlation**. Quy trình production cần sensor capabilities/version và validation end-to-end.

## 23. Lab C — Hoạt động tiến trình/tệp cục bộ an toàn và quan sát giới hạn

### 23.1. Điều kiện

Lab C là **tùy chọn** trên một máy Linux sandbox riêng của người học. Không cần root, sudo, container privileged, kernel tracing, audit rules hoặc network. Chỉ thao tác thư mục tạm **vừa tạo** thuộc quyền người học, không chỉ định host paths hoặc dữ liệu công ty.

Nếu môi trường không có shell Linux hoặc học viên không được phép chạy chương trình, làm Lab A–B hoặc phân tích lệnh ở đây trên giấy.

### 23.2. Tạo activity lành tính

```bash
# Chỉ chạy trên Linux sandbox riêng.
# Tạo thư mục tạm mới an toàn do người dùng hiện tại sở hữu.
lab_dir="$(mktemp -d)"
printf 'runtime-observability-lab\n' > "$lab_dir/demo.txt"

# Quan sát identity và metadata của CHÍNH file vừa tạo.
id
stat "$lab_dir/demo.txt"
cat "$lab_dir/demo.txt"

# Thay permission của chính file lab (không đụng file hệ thống).
chmod 600 "$lab_dir/demo.txt"
stat "$lab_dir/demo.txt"

# Tạo một benign subprocess.
sh -c 'printf "benign-process-exec\n"'

# Dọn đúng file và thư mục lab khi người học tự xác nhận path.
rm -- "$lab_dir/demo.txt"
rmdir -- "$lab_dir"
```

**Hạn chế:** Các command trên được đưa để minh họa hoạt động, **không phải lệnh Worker đã thực thi**. Lệnh `rm` cuối chỉ hướng tới file và directory được chính lab tạo, nhưng vẫn cần người chạy xác minh `lab_dir` trỏ đúng sandbox; tuyệt đối không biến thành `rm -rf` trên paths khác. Nếu không muốn dọn tự động, bỏ hai lệnh cuối và tự quản lý dữ liệu giả.

### 23.3. Các tín hiệu kỳ vọng nếu có sensor phù hợp

| Hành động | Event có thể xuất hiện | Điều không được hứa chắc |
|---|---|---|
| `mktemp` | Process exec và file/dir create | Hook/filter có thể không bắt |
| `printf > file` | Shell exec/file open/write | Độ chi tiết file write tùy sensor/FD |
| `stat` | Process exec và metadata-related syscalls | Không chắc mỗi stat được sensor ghi |
| `cat` | Exec và file open/read | Không nên log file content |
| `chmod 600` | Exec và chmod/fchmod syscall success | App/container namespace attribution cần context |
| `sh -c ...` | Shell exec/child process | Process timing và PID reuse cần handle |
| `rm`/`rmdir` | Unlink/rmdir operations | Có thể không log nếu không rule match |

Không có sensor được cài/khai báo trong lab này nên **không khẳng định** các events đã được thu. Mục tiêu là liên hệ Linux actions với sự kiện có thể quan sát.

### 23.4. Cách ghi kết quả

```text
Benign action:
  create demo.txt
Expected OS operation category:
  file create/open/write
Did a configured sensor actually record it?:
  NOT TESTED unless authorized sensor output exists
What does a successful file-open event prove?:
  File descriptor acquired; not that specific bytes were exfiltrated
Privacy:
  File content is synthetic and not sent to telemetry
```

### 23.5. Không yêu cầu thử privilege escalation thật

Lab không chạy `sudo`, không thay `setuid` bit, không cấp Linux capabilities, không chroot/unshare/setns, không gắn host paths. Nhóm nâng quyền được học qua event fixture `e05` và cách phân biệt `denied` với `success`, tránh việc “thử tấn công” để hoàn thành mục tiêu học tập.

### 23.6. Docker local read-only bổ sung (tùy chọn)

Chỉ khi người học có Docker sandbox riêng và được phép truy vấn daemon:

```bash
# Metadata của containers được phép xem; không yêu cầu docker.sock mount.
docker ps --format 'table {{.Names}}\t{{.ID}}\t{{.Image}}\t{{.Status}}'

# Với container do chính người học sở hữu:
docker inspect --format '{{.Id}} {{.State.Status}} {{.Config.User}}' LAB_CONTAINER_NAME
```

**Lưu ý:** Thành viên nhóm `docker` trên rootful daemon có thể có quyền hệ thống rất cao; không yêu cầu tự thêm mình vào nhóm Docker hoặc mount socket để chạy lab. `docker ps`/`inspect` không cung cấp đầy đủ mọi process.exec/file/network syscall events. Không trích xuất `docker inspect` toàn bộ vì có thể chứa environment secrets.

## 24. Lab D — Kubernetes metadata và runtime alerts trong sandbox (chỉ đọc)

### 24.1. Điều kiện bắt buộc

- Namespace `runtime-monitoring-lab` đã tồn tại và platform owner cấp quyền đọc phù hợp.
- Kubernetes cluster được quản trị riêng cho lab; không dùng production/kubeconfig người khác.
- Không thay audit policy, install DaemonSet, grant cluster-admin hoặc modify node/sysctl.
- Nếu có Falco/Tetragon/CNI agent, operator cung cấp **sanitized sample alerts** hoặc dashboard với role chỉ đọc.
- Không thực hiện `kubectl exec` vào container thực để tạo shell chỉ vì muốn có event; dùng offline fixture hoặc canary đã được chủ sở hữu phê duyệt.

### 24.2. Bước D1 — Xác minh quyền của principal

```bash
# Chỉ hỏi RBAC; không thay Roles/Bindings.
kubectl auth can-i get pods -n runtime-monitoring-lab
kubectl auth can-i get events -n runtime-monitoring-lab
kubectl auth can-i get deployments -n runtime-monitoring-lab
```

Nếu `no` hoặc `Forbidden`, dừng phần truy vấn và dùng fixture. Không mượn cluster-admin, không giả danh ServiceAccount khác để lấy telemetry.

### 24.3. Bước D2 — Lấy metadata Pod có phạm vi

```bash
# Pod name/UID/node/SA: không lấy env/token hoặc secret data.
kubectl get pod POD_NAME -n runtime-monitoring-lab \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.uid}{"\t"}{.spec.nodeName}{"\t"}{.spec.serviceAccountName}{"\n"}'

# Container names và IDs (field có thể rỗng nếu chưa start).
kubectl get pod POD_NAME -n runtime-monitoring-lab \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.restartCount}{"\n"}{end}'
```

Không paste full `kubectl get pod -o yaml` vào ticket công khai; annotations hoặc Pod specs có thể chứa nhạy cảm. Kết quả trên là metadata cần cho correlation, **không xác nhận exec event đã được quan sát**.

### 24.4. Bước D3 — Lấy Events phục vụ lifecycle context

```bash
# Kubernetes Events chỉ giải thích lifecycle, không thay syscall audit.
kubectl get events -n runtime-monitoring-lab \
  --field-selector involvedObject.name=POD_NAME \
  --sort-by=.lastTimestamp
```

Kubernetes Events có TTL/aggregation và provider behavior riêng, không phải toàn bộ lịch sử Pod. Với Events API khác nhau/field selectors không hỗ trợ theo môi trường, tham khảo platform runbook và đừng suy “không có Event” là không có hành vi bất thường.

### 24.5. Bước D4 — Ghép với event fixture có sẵn

Giả sử operator cung cấp alert đã redacted:

```json
{
  "event_id": "synthetic-alert-021",
  "source": "runtime-sensor-sandbox",
  "kind": "process.exec",
  "occurred_at": "2026-12-14T10:00:03Z",
  "kubernetes": {
    "namespace": "runtime-monitoring-lab",
    "pod_uid": "lab-pod-uid-070"
  },
  "container": {"id": "synthetic-container-070"},
  "process": {"exe": "/bin/sh", "uid": 10001},
  "outcome": "success",
  "quality": {"process_parent": "unknown"}
}
```

Người học phải tìm xem `pod_uid`/`container_id`/time có khớp Pod metadata được cấp hay không; nếu khác thì **không** tự gán alert cho Pod có tên tương tự. Không kết luận nguyên nhân shell nếu không có parent process và API `pods/exec` context.

### 24.6. Bước D5 — Sensor coverage (platform-provided evidence)

Yêu cầu operator cung cấp bảng không chứa raw customer data:

```text
Node pool:
  sandbox-workers
Sensor version / driver mode:
  platform-confirmed
Kernel compatibility:
  supported / partial / unsupported
Hook classes attached:
  exec: yes, file: partial, network: yes, credential: no
Event drop counters:
  measured values or not-reported
Pod UID enrichment:
  measured percentage and time window
Known VM guest blind spots:
  documented
```

Nếu không có credential-change probe, tuyệt đối không tuyên bố lab đã phủ nhóm nâng quyền. Có thể vẫn có Kubernetes RBAC/API audit trong control plane, nhưng **không tương đương** kernel credential monitoring.

### 24.7. Bài nộp

| Bằng chứng | Đã kiểm tra? | Kết luận cho phép |
|---|---|---|
| `auth can-i` | Yes/No | Principal có/không có RBAC đọc metadata |
| Pod UID/container ID | Yes/No | Có khóa tương quan Pod instance |
| Kubernetes Events | Yes/No | Lifecycle context trong phạm vi retention |
| Sanitized runtime alert | Yes/No | Một loại kernel event được báo cáo |
| Sensor hook/health | Yes/No | Phạm vi coverage theo platform evidence |
| Loss/lag metrics | Yes/No | Khả năng phát hiện có quality/latency |
| Incident verdict | Needs review/benign/suspicious | Dựa trên actual evidence, không suy đoán |

Không viết `PASS_RUNTIME_MONITORING` nếu chưa có coverage/outcome/loss telemetry thật.

## 25. Lab E — Tabletop mất sự kiện, rò log và phản ứng sự cố

### 25.1. Kịch bản

Một doanh nghiệp chạy 120 Kubernetes nodes, nhiều workloads web và CI. Node sensor ghi `execve` và network connect; file collector chỉ theo dõi một số sensitive paths; Kubernetes API audit ghi metadata. Một ngày có ba vấn đề:

```text
09:00  App rollout tạo nhiều subprocesses hợp lệ.
09:03  Event buffer drop counter tăng trên 12/120 nodes.
09:05  Collector latency p99 tăng lên 4 phút.
09:07  Runtime alert báo shell của web process + unknown egress.
09:08  SIEM export log chứa tham số "--auth-token=..." từ một build job.
09:10  Sensor Pod trên một worker node dừng heartbeat.
```

Tình huống là **tabletop**, không tương tác với cluster thật.

### 25.2. Câu hỏi về điều tra

1. Vì sao không thể tính “đã không có event” cho 12 nodes bị drop?
2. Trễ 4 phút ảnh hưởng correlation window 30 giây ra sao?
3. Shell/egress alert có đủ bằng chứng lộ dữ liệu chưa?
4. Nên so thời gian sự kiện hay thời gian ingest?
5. Log argv có token là sự cố data privacy, cần response nào?
6. Có thể chặn upload telemetry ngay không, hay sẽ làm mất evidence?
7. Sensor heartbeat mất là node down, agent crash, outage collector hay tampering?
8. Alert từ CI build có cần suppression khác web app không?
9. API audit `pods/exec`/RoleBinding có giúp triage actor không?
10. Ai có quyền disable sensor/change collector destination?
11. Có nên bật syscall capture toàn cluster để điều tra missing events không?
12. Điều kiện nào phải đạt trước khi khẳng định monitoring phục hồi?

### 25.3. Kế hoạch xử lý theo các nhánh

**Nhánh A — Availability/coverage:**

- Ghi node IDs, kernel/sensor versions, drop counters, backlog, buffer sizes và timestamps.
- Xác định burst từ rollout hay sự cố kernel/collector.
- Khôi phục ingestion/service/capacity theo runbook; không tăng capture không giới hạn.
- Backfill dữ liệu từ queues hợp lệ nếu còn, đánh dấu khoảng không thể khôi phục.
- Alert downstream consumers về confidence giảm trong outage window.

**Nhánh B — Secret leak trong telemetry:**

- Hạn chế ngay quyền xem/export logs bị ảnh hưởng theo quy trình.
- Xác định token đã vào những storage/collector/backup nào, ai truy cập.
- Revoke/rotate credential theo owner, kiểm tra unauthorized API use.
- Sửa ứng dụng không đưa token lên argv và collection redaction policy.
- Bảo toàn incident evidence đã sanitized; không gửi token vào ticket/chat.

**Nhánh C — Shell và egress bất thường:**

- Correlate Pod UID/container/process/time và detector evidence.
- Kiểm tra Deployment rollout/approved debug/`pods/exec` audit.
- Xác minh file open, flow verdict/bytes, RBAC/cloud IAM usage.
- Không kết luận data exfiltration chỉ từ bytes_out.
- Escalate/contain theo sensitive data impact và owner-approved IR procedures.

**Nhánh D — Sensor heartbeat mất:**

- Kiểm tra node health, agent restart/DaemonSet, network route, event storage.
- Kiểm tra config/image/RBAC changes và sensor tamper indicators.
- Restore approved agent version/connection và chạy canary synthetic tests.
- Ghi gap trong monitoring evidence và thời gian phục hồi.

### 25.4. Bài toán tính coverage

```text
Expected nodes:            120
Nodes with attached probes: 108
Nodes with drop indication: 12
Collector receives 9,000 events/s.
Source sensors report 10,000 events/s (in same aligned time window).

Questions:
  Basic node attach ratio = 108 / 120 = 90%.
  Observed rate gap = 1,000 events/s = 10% of source rate.

But:
  Is that rate gap loss, filtering, aggregation, buffering, or clock skew?
  Are the 12 dropped nodes part of the 108 attached nodes?
  Are source/collector counters measured at the same pipeline stage?
  Can short-lived Pods on other nodes be trusted without direct tests?
```

**Câu trả lời:** 90% là tỷ lệ nodes được ghi có probe attach theo dữ liệu fixture, không phải “90% syscalls được thu”. Khoảng chênh rate chỉ là **observed discrepancy**; phải reconcile filter/retry/lag trước khi gọi nó là 10% loss.

### 25.5. Kế hoạch phục hồi và tiêu chí đóng

1. All expected Linux node pools có sensor coverage hoặc exception được ghi.
2. Hook attach success và kernel support xác minh theo loại event.
3. Source/collector/backend counters trong ngưỡng SLO.
4. Event lag p95/p99 được đo và trở về mức chấp nhận.
5. Synthetic positive/negative tests ở staging pass.
6. Token đã được revoke/rotate theo owner và logging leak được remediate.
7. Alerts gắn PID/Pod identities rõ, không mislabeled CI jobs.
8. Gap window và residual uncertainty được ghi vào incident report.
9. Rule/schema versions và rollback/upgrade plan cập nhật.
10. Access controls/retention của telemetry store được kiểm tra.

### 25.6. Mẫu báo cáo tabletop

```yaml
# SYNTHETIC INCIDENT REPORT — không apply.
incident_id: RUNTIME-OBS-LAB-001
type: telemetry-coverage-and-secret-leak
cluster: synthetic-k8s
start: "2026-12-14T09:03:00Z"
assets:
  - runtime-detection-coverage
  - ci-build-token-confidentiality
observations:
  node_probe_coverage_ratio: "108/120"
  source_rate_events_per_sec: 10000
  received_rate_events_per_sec: 9000
  actual_loss_estimate: unknown
  backend_lag_p99: "4m"
  secret_in_argv_export: true
decisions:
  - investigate-buffer-and-collector
  - restrict-export-access-and-rotate-credential
  - preserve-sanitized-alert-evidence
  - validate-sensor-recovery-and-rules
owner: platform-security
status: NEEDS_REVIEW
```

Đây chỉ là fixture. Không sử dụng bản báo cáo giả làm bằng chứng sự cố production, và không đưa token thực vào bất kỳ trường nào.

## 26. Troubleshooting: sự kiện không đến, đến trễ hoặc gắn nhầm Pod

### 26.1. Ma trận triệu chứng

| Triệu chứng | Giả thuyết có thể | Kiểm tra an toàn |
|---|---|---|
| Sensor Pod Running nhưng không có exec events | eBPF attach lỗi/kernel unsupported/rules quá hẹp | Agent readiness/hook attach/driver status, sanitized logs |
| Có exec nhưng không thấy file events | File hook chưa enable/filter, volume/guest path khác | Coverage matrix, rootfs/PVC/guest support |
| Có network flows nhưng không có PID | CNI exporter chỉ biết Pod/IP, proxy/NAT | Pod UID/time/5-tuple correlation và quality flag |
| Container ID có nhưng Pod UID trống | Kubernetes watch cache outage/race | CRI/container metadata, cache latency/TTL |
| Alert gắn nhầm tenant/Pod | Pod name/IP/PID reuse hoặc stale cache | Pod UID, process start time, container lifecycle |
| PID xuất hiện hai lần | Host PID reuse hoặc PID namespace khác | Node/boot ID/pidns/start time |
| File path khác path trong container | Overlayfs, subPath, mount namespace, userns | Mount mapping theo quyền, sensor source semantics |
| `openat` xuất hiện nhưng app không đọc file | Attempt failed hoặc FD chưa read | Return code/outcome và application behavior |
| `chmod` có event nhưng mode không đổi | Syscall denied, race, backend ACL/CSI | Result + stat metadata trên fixture |
| Không thấy privilege transition dù Pod root | Không có transition; process start root | Startup credentials/caps, Pod spec vs events |
| UID 0 báo false positive trên rootless | Userns host/container UID mapping | User namespace information, baseline |
| Credential-change event chỉ thấy `EPERM` | Attempt denied | Không kết luận successful escalation |
| Mạng có flow nhưng không có connect | Existing connection, UDP, host/proxy, hook gap | Protocol/flow type/source coverage |
| DNS query không có matching flow | Cache, lookup-only, denied traffic | DNS answer/TTL, flow timestamps, verdict |
| Unexpected external IP vì service proxy | Sidecar/egress gateway/NAT | Process/Pod/service mesh routing |
| Event bùng nổ khi deploy | Init scripts, healthchecks, package updates | Deployment revision/change context |
| Ingest lag lớn | Backend throttling, queue, network outage | p95/p99 lag, queue depth, retry metrics |
| Events bị duplicate | Collector retry/multiple sensors | Event IDs/source/boot/time, dedupe logic |
| Events biến mất sau kernel upgrade | BTF/kprobe/verifier/driver compatibility | Kernel/agent versions, attach errors, canary |
| Falco rule không load | Macro/field/plugin/event source version khác | Rule validation và release docs; không tắt sensor |
| Rule load nhưng không alert | Scope/filter/expected outcome/allowlist | Positive fixture, source event counts |
| Too many false positives | Baseline quá chung, shell/CI normal behavior | Workload classes, parent/maintenance exceptions |
| Missing VM guest process events | Host sensor không thấy guest syscalls | Supported guest telemetry/runtime integration |
| Secrets xuất hiện trong logs | argv/env/body capture hoặc parse error dump | Restrict access, rotate, suppress field collection |
| Sensor process OOM | Too many events, queue/cache unlimited | CPU/mem budget, filter, buffering |
| Host disk đầy do logs | Unbounded spool/audit backlog | Storage quota, retention, spool/drop policy |
| Auditd/events không liên tục | Audit backlog/rules conflict/node restart | Audit metrics/config từ platform, boot ID |
| Một alert đã “success” nhưng process không chạy | Hook gắn entry thay exit hoặc semantics mapping sai | Source/version/outcome stage |
| API `pods/exec` không có | API audit policy/stage không log, actor qua app | Audit config và data source gaps |
| Sensor bị stop có chủ ý | Upgrade/maintenance hoặc tampering | Change ticket, RBAC/audit, independent heartbeat |

### 26.2. Tìm lỗi theo đường pipeline

```mermaid
flowchart TD
  A["Không thấy expected event/alert"]
  B{"Hoạt động thật xảy ra theo fixture/nguồn độc lập?"}
  C["Không có activity; kiểm tra giả thuyết/test setup"]
  D{"Sensor hook hỗ trợ/attached?"}
  E["Kernel/version/privileges/guest coverage"]
  F{"Raw event có ở source?"}
  G["Filter/phase/outcome/capture loss"]
  H{"Collector nhận và parse?"}
  I["Transport/queue/schema/drop/lag"]
  J{"Kubernetes enrichment đúng?"}
  K["Pod UID/container ID/cache/time skew"]
  L{"Rule match đúng?"}
  M["Ruleset/version/baseline/exceptions"]
  N["Alert được lưu/gửi và triage?"]
  A --> B
  B -->|"Không"| C
  B -->|"Có"| D
  D -->|"Không"| E
  D -->|"Có"| F
  F -->|"Không"| G
  F -->|"Có"| H
  H -->|"Không"| I
  H -->|"Có"| J
  J -->|"Không"| K
  J -->|"Có"| L
  L -->|"Không"| M
  L -->|"Có"| N
```

Tránh nhảy từ “SIEM không có alert” sang “Pod không làm hành động” khi chưa kiểm tra sensor coverage, buffer, rule, enrichment và timing.

### 26.3. Kế hoạch kiểm chứng khi thiếu process events

1. Xác định node/kubelet/CRI/kernel và Pod/container type.
2. Sensor Pod có running/readiness và đúng version không?
3. eBPF/audit hook process exec có attach thành công?
4. Có filter loại bỏ namespace/container/image/UID không?
5. Có event loss/rate limiting tại source?
6. Event có bị parse/reject do schema change?
7. Pod UID/container ID enrichment có thất bại không?
8. Rule có match source event type và outcome thực?
9. Is this a VM guest with different telemetry surface?
10. Cần canary lab có owner, không chạy exploit để “tạo sự kiện”.

### 26.4. File events thiếu trên NFS/overlayfs

Kiểm tra:

- Event monitor ở host filesystem hay trong mount namespace của container?
- Directory watch có bao phủ bind mount/`subPath` mới không?
- NFS server-side operations có đi qua local kernel hook như kỳ vọng?
- File descriptor được mở ở process khác rồi được truyền qua IPC không?
- Event captured at syscall entry hay exit?
- Path đã rename/unlink và event có inode/dev mapping không?
- Backend ACL và permissions có làm thao tác bị deny?

Không sửa PVC group/ACL hoặc remount production chỉ để tạo event test. Dùng file giả trong sandbox.

### 26.5. Network events thiếu dù ứng dụng có traffic

Cân nhắc:

- Connections persistent mở trước window.
- UDP/QUIC, proxy/sidecar, service mesh.
- HostNetwork/vsock/guest VM network.
- NAT và endpoint address rewrite.
- DNS cache/DoH/IP literal.
- CNI exporter capture level (L3/L4/L7).
- NetworkPolicy verdict không được exporter hỗ trợ.
- Sensor hook lỗi/filters theo PID namespace.

Kết luận chỉ theo **observed layer**, không buộc mọi thứ thành `connect` event.

### 26.6. Một con số zero không chứng minh hệ thống an toàn

```text
Dashboard says:
  suspicious_exec_alerts: 0

Review:
  Was there any exec telemetry from the node?
  Were hooks attached on all expected nodes?
  Did rule parse/load?
  Were events filtered/sampled/dropped?
  Did the workload actually run?
  Were Pod metadata mappings correct?
  Is alert delivery healthy?
```

Nếu không trả lời được, status nên là `INSUFFICIENT_VISIBILITY` thay vì `NO_THREATS`.

### 26.7. Các kiểm tra không được thực hiện bừa bãi

- Không bắt toàn bộ `execve/openat/connect` ở production rồi dump ra stdout vô hạn.
- Không cấp privileged/root cho app container để đọc kernel logs.
- Không mount runtime socket hoặc host `/proc`/`/sys` rộng vào Pod người học.
- Không tắt seccomp/LSM/NetworkPolicy vì một trace agent lỗi.
- Không tải or execute exploit kernel/privilege escalation PoCs.
- Không SSH vào nodes production chỉ để kiểm tra một alert không có approval.
- Không ghi raw token/argv/Secret contents vào ticket/chat.

Thay vào đó, yêu cầu platform owner cung cấp sanitized sensor/driver/health telemetry, kiểm tra static config/fixtures và thực hiện canary trên node sandbox được phê duyệt.

## 27. Incident response: ghép chứng cứ, bảo toàn và hạn chế tác động

### 27.1. Phân biệt loại incident

| Loại | Ví dụ evidence | Ưu tiên |
|---|---|---|
| Suspected application compromise | Unexpected app-child shell, sensitive file open, unusual egress | Điều tra process lineage/data impact |
| Suspected container escape | Host activity/namespace/mount anomalies, node integrity alert | Cô lập node/trust boundary theo IR |
| Token/identity abuse | SA token access + unusual Kubernetes API | Revoke/rotate và audit authorized actions |
| Privilege escalation attempt | eUID 0 request denied, cap/namespace operations | Xác minh success vs failed attempt |
| Privileged Pod/role drift | API audit RoleBinding/Pod changes | Khôi phục policy/RBAC, xem workloads tạo sau đó |
| File integrity incident | Successful write/rename vào immutable path | Preserve data/backup, trace process/owner |
| Suspected exfiltration | Sensitive read signal + outbound flow/bytes | Không kết luận payload chưa được chứng minh |
| Telemetry tampering/loss | Sensor stop, counters drop, unknown hook coverage | Phục hồi visibility + đánh dấu gap |
| Telemetry data leak | Token/PII trong argv/audit/file logging | Hạn chế truy cập, rotate credential, privacy IR |
| Denial of service | Process storm, cgroup pressure, agent overrun | Khôi phục availability, tránh mất evidence |

### 27.2. Runbook 12 bước

1. **Detect:** Nhận alert cùng policy ID, event IDs, nguồn, timestamp và quality flags.
2. **Classify:** Xác định tài sản, workload class, dữ liệu nhạy cảm và loại ảnh hưởng.
3. **Verify source:** Sensor hook/event outcome có thực, không phải simulation/entry-only?
4. **Correlate:** Join Pod UID/container ID/process start/node/boot/time và API/flow/file evidence.
5. **Scope:** Các Pods/nodes/tenants/image digests cùng threat boundary, event drop windows.
6. **Protect evidence:** Giữ sanitized events, raw restricted evidence, audit, image/Pod revisions, node metadata.
7. **Contain:** Theo incident commander, giới hạn network/API/identity hoặc isolate node/Pod khi phù hợp, tránh destructive actions mặc định.
8. **Identity response:** Revoke/rotate credentials, kiểm tra RBAC/cloud IAM và access logs nếu exposed.
9. **Data response:** Kiểm tra file/volume access, integrity, backup/snapshot/DB audit; không suy exfil chỉ từ flow.
10. **Remediate:** Patch app/image/kernel/runtime, sửa SA/RBAC/NetworkPolicy/PVC ACL/admission, replace compromised hosts.
11. **Validate:** Synthetic canary detection, negative access tests, sensor health/loss, restored workload behavior.
12. **Learn:** Postmortem với timeline, certainty/gaps, rule tuning, owner/expiry và updated threat model.

### 27.3. Containment phải hiểu rủi ro availability

Tự động `kubectl delete pod` khi thấy `sh` có thể:

- Phá data writes/transactions.
- Gây mất forensic evidence trong ephemeral filesystem.
- Kích hoạt controller tạo Pod mới và lặp lại hành vi.
- Cắt dịch vụ quan trọng do false positive.
- Không thu hồi token đã bị sao chép.

Nếu automation được phép, nên dùng graded response (ticket/alert, tăng giám sát, hạn chế egress, token revoke, cô lập workload) theo classification và approval; recovery phải có validation/rollback.

### 27.4. Tình huống nghi xâm nhập nhưng không có file exfil proof

```text
Observed:
  Unexpected shell exec success
  Secret path open success
  Outbound flow 1.2 MB to external destination

Unknown:
  Which bytes were read from the file
  Whether flow contained those bytes
  Which application user triggered shell

Required investigation:
  Process/FD lineage, application request traces,
  network/proxy audit, IAM usage, secrets rotation decision,
  host/sensor event-loss and trust evidence.
```

Report với ngôn ngữ “nghi rò rỉ dữ liệu và đang xác minh” khi chưa có proof, không đánh dấu “confirmed exfiltration” từ metadata đơn lẻ.

### 27.5. Sự cố privilege escalation bị từ chối

Nếu event `setresuid(0) -> EPERM`:

- Đây là attempt thất bại theo outcome của nguồn.
- Cần xem process/userns/capabilities/entrypoint baseline.
- Có thể là hành động khám phá quyền, thư viện/app bug hoặc malicious attempt.
- Cần tìm các operation tiếp theo và host integrity evidence.
- Không nói attacker đã thành root chỉ từ event đó.

Nếu có evidence effective UID/capability **thật sự đổi** không được phép, escalation severity phù hợp với tài sản/quyền host/Pod và cần containment.

### 27.6. Khi sensor bị tắt hoặc mất event

Một node không có telemetry trong 20 phút cần:

1. Phân biệt node down, scheduled maintenance, agent crash, transport outage hoặc tampering.
2. Thu audit về DaemonSet/ConfigMap/RBAC/rules changes theo scope.
3. Kiểm tra version/driver/attach/drops trên node qua platform owner.
4. Cố gắng lấy chứng cứ từ API audit, CNI flows, cloud logs độc lập.
5. Ghi chính xác thời gian **blind interval**.
6. Khi phục hồi, dùng synthetic canary để xác minh coverage và routing, không kết luận events trước đó đã được backfill nếu không có nguồn.

Không tạo “giả sự kiện” vào production incident store như evidence thật. Đánh dấu fixtures/canary tách biệt.

### 27.7. Nếu telemetry đã làm lộ credential

Quy trình:

- Hạn chế access/export logs có token; không gửi token qua email/ticket.
- Đánh giá nơi token hiện diện: agent buffer, queue, SIEM, backups, chatops.
- Revoke/rotate theo secret owner, đánh giá unauthorized usage trong khoảng exposure.
- Sửa root cause: ứng dụng đưa token lên argv/env hoặc collector không redact.
- Cập nhật collection schema: allowlist, masking, logs permissions và retention.
- Bảo toàn evidence dạng đã redacted cùng access audit.
- Thông báo theo incident/privacy procedures nếu cần.

Sự kiện rò log vừa là **security incident** vừa có thể liên quan privacy compliance; response phải kết hợp cả hai.

### 27.8. Mẫu báo cáo investigation không có secrets

```yaml
# DOCUMENTATION FIXTURE, not a Kubernetes API object.
incident_id: RUNTIME-IR-LAB-001
severity: NEEDS_ASSESSMENT
cluster: synthetic-cluster
namespace: prod-orders
pod_uid: synthetic-pod-001
container_id: synthetic-container-001
event_ids: [e02, e03, e04, e05, e08]
observed:
  - unexpected-shell-exec-success
  - classified-file-open-success
  - unexpected-network-connect
  - denied-uid-change-attempt
uncertainties:
  - actor-not-attributed
  - file-content-exfiltration-unproven
  - network-flow-process-attribution-partial
  - event-loss-status-unknown
evidence_storage: "restricted-sanitized-event-references"
next_actions:
  - correlate-k8s-api-audit
  - review-app-requests-and-iam
  - verify-sensor-health
  - evaluate-credential-rotation
owner: security-oncall
status: investigating
```

Không đưa customer files, Kubernetes Secret.data, raw argv token hoặc network payload vào incident report.

### 27.9. Sau khắc phục phải chứng minh được gì?

| Mục tiêu | Bằng chứng |
|---|---|
| Root cause đã xử lý | App/runtime/image patch, policy or identity change đã review |
| Attack path bị hạn chế | Negative tests về Pod exec/file/network/credential access phù hợp |
| Telemetry đã phục hồi | Sensor hooks, event drops, queue lag, Pod UID enrichment measured |
| Incident impact hiểu đúng | Data/API/host investigations với certainty/gaps ghi rõ |
| Credential response | Rotation/revocation completion và audit |
| Recovery không làm hỏng dữ liệu | Data integrity/restore tests, owner signoff |
| Tái diễn giảm | Rule/policy regression tests, exception review, alert tuning |

Không đóng sự cố chỉ vì Pod mới Running và alert counter về 0.

## 28. Mười bốn tình huống thực tế

### Tình huống A — Shell trong web container

Runtime sensor báo `/app/web-server` spawn `/bin/sh` tại 02:00. Pod đang dùng image đã ký, securityContext non-root và có `seccompProfile: RuntimeDefault`.

**Phân tích:** Hardening không đảm bảo app không thể spawn shell nếu syscall hợp lệ và executable tồn tại. Cần process tree, Pod UID/container ID, app request logs, `pods/exec` audit, deployment change và network/file context.

**Hành động:** Alert theo PROC-001, xác minh có approved debug/entrypoint không; nếu không giải thích được và dữ liệu nhạy cảm, nâng mức IR. Không kết luận RCE chỉ từ tên shell.

### Tình huống B — Shell hợp lệ trong CI runner

Một Job build chạy hàng trăm lệnh `sh`/`bash` do pipeline được phê duyệt; rule mặc định “bất kỳ shell trong container” phát hàng nghìn alerts.

**Phân tích:** False positives đến từ thiếu workload classification. Code trong CI có thể không tin cậy nhưng *shell existence* không là tín hiệu bất thường đủ mạnh.

**Hành động:** Baseline CI theo trust level, quan sát privileged access/host mounts/secrets/network/code signing hơn là cấm mọi shell. Exception có scope và expiry, không suppress mọi events từ CI namespace.

### Tình huống C — File token được mở nhưng bị từ chối

Sensor ghi process cố mở `/var/run/secrets/kubernetes.io/serviceaccount/token`, kết quả `EACCES`, rồi không có network event.

**Phân tích:** Có access attempt đáng xem, nhưng không chứng minh token đã bị đọc. Nếu workload không cần token, cần check auto-mount/manual token projection và app behavior.

**Hành động:** Điều tra process purpose, ServiceAccount/RBAC, hidden flows/event loss. Không tự ghi “token stolen”.

### Tình huống D — Ghi file vào rootfs read-only

Web app có `readOnlyRootFilesystem: true`, sensor ghi file write attempt tới `/app/bin/server` với `EROFS`.

**Phân tích:** Ghi bị chặn theo kết quả syscall, không có evidence binary đã bị thay. Đây vẫn có thể là hoạt động đáng ngờ nếu nằm ngoài baseline.

**Hành động:** Xem process/UID/request context, recent rollout và file operation outcome. Phân biệt attempted tampering với successful integrity violation.

### Tình huống E — File bị rename rồi ghi qua FD cũ

Collector ghi file open `/tmp/report.tmp`, rename sang `/data/report.csv` và write(fd=7) sau đó; dashboard chỉ gắn write vào path cũ.

**Phân tích:** File descriptor/inode lifecycle và rename cần correlation; host/container paths có thể khác vì mount namespace. Không suy từ string path đơn.

**Hành động:** Review sensor FD tracking, inode/device/mount namespace, operation outcome và test trên file giả; tránh chown/rewrite production PVC.

### Tình huống F — Process UID 0 trong rootless container

Dashboard thấy `uid=0` và báo “host-root escalation”; node dùng user namespace mapping, UID 0 trong container map sang host UID 100000.

**Phân tích:** Numeric UID không có namespace context làm false positive. UID 0 trong userns không tự là host-root authority.

**Hành động:** Xem host/container UID mapping, capabilities, effective credential transitions và assets thực có thể truy cập. Không suppress mọi UID 0, nhưng sửa field semantics.

### Tình huống G — RoleBinding thay đổi nhưng không có `setuid` event

ServiceAccount được bind quyền `list secrets` trong một namespace; process không đổi Linux UID, sau đó có API reads bất thường.

**Phân tích:** Đây là **control-plane privilege** chứ không phải Linux syscall escalation. Chỉ kernel `setuid` detection sẽ không phát hiện.

**Hành động:** Kubernetes audit/RoleBinding revisions, actor/SA/RBAC graph, API/Secret read logs và credentials response. Kết hợp runtime network/process telemetry nếu có.

### Tình huống H — Egress qua sidecar proxy

CNI thấy outbound traffic từ proxy sidecar process chứ không từ app PID; detector gán IP đích cho process có exec gần nhất là `sh`.

**Phân tích:** Sidecar và application cùng Pod nhưng khác containers/PIDs; proxy routing làm attribution mơ hồ.

**Hành động:** Giữ attribution ở Pod level khi chưa có matching app request/FD evidence; correlate sidecar traces/request IDs/CNI flow, không gán exfiltration cho shell tự động.

### Tình huống I — UDP/QUIC không có `connect`

Ứng dụng gửi UDP traffic qua socket không dùng `connect`. Sensor chỉ hook TCP connect và SIEM kết luận “không có egress”.

**Phân tích:** Network telemetry coverage sai; UDP `sendto`/flow exporter cần được xem tùy workload/protocol.

**Hành động:** Điều chỉnh coverage matrix, CNI flow visibility, protocol-aware tests trên sandbox. Không suy từ absence of TCP connect event.

### Tình huống J — Pod IP được tái sử dụng

Pod A bị xóa, Pod B nhận cùng Pod IP. SIEM gắn network flow của A vào B vì chỉ join `src_ip` và namespace, bỏ Pod UID/time.

**Phân tích:** IP và Pod name có lifecycle; phải dùng Pod UID/container ID + timestamps và CNI identity/conntrack semantics.

**Hành động:** Sửa enrichment cache/time joins, review prior alerts có attribution sai; không gán trách nhiệm tenant B khi thiếu evidence.

### Tình huống K — Falco rule sau upgrade không load

Node agent vẫn Running, nhưng Falco rules dùng macro/field không còn phù hợp với plugin/ruleset version, nên không có alerts.

**Phân tích:** Lỗi ở detector layer, không có nghĩa workload an toàn. Có thể có raw events nhưng rule load/validation fail.

**Hành động:** Test rule syntax/field availability theo release, alert rule-load failures, run synthetic positive+negative fixtures, canary before rollout.

### Tình huống L — VM sandbox guest che process khỏi host sensor

Workload chuyển sang Kata-based RuntimeClass. Host eBPF sensor vẫn theo dõi node, nhưng không còn thấy guest process exec chi tiết.

**Phân tích:** Host thấy VMM/proxy và host-side operations, không tự thấy mọi guest syscalls.

**Hành động:** Xác minh supported guest tracing/runtime integration, workload app telemetry và limitations; cập nhật coverage dashboard. Không tuyên bố “monitor 100% processes” chỉ vì sensor host healthy.

### Tình huống M — Log thu được token từ command line

Một build job dùng CLI argument chứa API token. Sensor capture full argv, forwarding qua collector; log được export tới dashboard dùng chung.

**Phân tích:** Chính observability pipeline tạo bí mật thứ cấp bị lộ; logs có thể được replicate/backup. Token không nên nằm trên command line nếu app hỗ trợ phương án khác.

**Hành động:** Restrict access, revoke/rotate token, audit log viewers/export destinations, sửa app/collector capture/redaction và retention. Không copy token vào incident report.

### Tình huống N — 10% event rate gap sau rollout

Source sensors report 10.000 events/s trong lúc SIEM ghi 9.000 events/s; collector delay tăng, có queue filter và retry.

**Phân tích:** 10% chênh rate **không tự chứng minh 10% loss**. Có thể do time window, filtering, retry dedupe, buffering hoặc source/drop counters.

**Hành động:** Đối chiếu counters cùng stages/time, đo drops/parse errors/lag, kiểm tra kernel/agent/collector/backend, đánh dấu uncertainty trong alerts của outage interval.

### 28.1. So sánh bốn tình huống dễ nhầm

| Tình huống | Điều thật sự quan sát | Điều không được khẳng định |
|---|---|---|
| File open bị `EACCES` | Attempt denied | Secret đã bị đọc |
| `setresuid(0)` trả `EPERM` | Privilege attempt denied | Process đã thành host root |
| Network flow có bytes_out | Outbound bytes qua exporter | File cụ thể bị exfiltrate |
| Pod có RuntimeClass sandboxed | Requested runtime class | Host probe thấy mọi guest processes |

### 28.2. Bài học chung

Chỉ một tín hiệu có thể tạo detection hypothesis; chuỗi multi-source kèm timestamp, outcome và correct identity giúp tăng confidence. Nhưng correlation sai khóa, event mất hoặc logging thiếu privacy có thể khiến một hệ thống giám sát **tự tạo ra rủi ro hoặc kết luận sai**. Cần xét cả tính đúng đắn và khả năng vận hành.

## 29. Mười lăm bài tập tự đánh giá

### Bài tập 1 — Bốn nhóm sự kiện

Phân loại các operations `execve`, `openat`, `renameat`, `setresuid`, `capset`, `connect`, `sendto`, `pods/exec`, `create RoleBinding`. Chỉ rõ sự kiện nào thuộc kernel/runtime và sự kiện nào thuộc Kubernetes API audit. Vì sao một syscall có thể phục vụ nhiều kịch bản?

### Bài tập 2 — Attempt khác success

Một process thử `openat` path token, return `-EACCES`, tiếp đó gọi `setuid(0)` trả `-EPERM`. Hãy viết hai câu “observed” đúng nghĩa và ba kết luận **không thể** suy ra. Nếu kernel event chỉ có syscall entry thì còn bất định gì?

### Bài tập 3 — PID, Pod UID và thời gian

Pod A có PID 31 tại 10:00, sau restart Pod B cùng node cũng có PID 31 lúc 10:30. Tạo event correlation key gồm node/boot ID, PID namespace, process start time, container ID và Pod UID. Điều gì xảy ra nếu Pod IP cũng được tái sử dụng?

### Bài tập 4 — Process tree và Kubernetes `pods/exec`

Một web server spawn shell. 20 giây trước có API audit `pods/exec` do on-call SRE, nhưng workload còn nhận external HTTP traffic. Hãy lập danh sách evidence phân biệt authorized debug với app-triggered shell và giới hạn attribution.

### Bài tập 5 — File descriptors và path semantics

Một process mở `/tmp/a.tmp`, rename thành `/data/a.csv`, sau đó ghi qua FD. Nếu sensor chỉ ghi syscall write fd=7, nó có thể xác định path nào? Thiết kế metadata/FD/inode/mount namespace cần thiết và test trên file giả.

### Bài tập 6 — Network flow vs connect

Một CNI flow report outbound bytes qua `198.51.100.25:443` nhưng không có PID, và một socket connect event có PID với IP khác vì proxy. Hãy nêu lý do không được gán payload exfiltration cho process gần nhất. Cần những nguồn nào?

### Bài tập 7 — UID/GID/capabilities

So sánh:

- Container UID 0 trong rootless user namespace.
- Host-root process có capability hiệu lực theo kernel.
- Container non-root gọi `setresuid(0)` thất bại.
- Kubernetes ServiceAccount được tăng RoleBinding.

Ai đang có quyền gì? Sự kiện nào là config, syscall attempt hay API permission change?

### Bài tập 8 — Chọn nguồn quan sát

Thiết kế một ma trận cho:

1. Process exec trong Pod.
2. File open vào Secret mount.
3. Egress UDP qua CNI.
4. Quyền RoleBinding thay đổi.
5. Guest process trong Kata VM.

Với mỗi item, nêu source, fields, độ tin cậy và blind spots.

### Bài tập 9 — eBPF/LSM/audit tradeoffs

Giải thích khác nhau giữa syscall entry/exit, eBPF tracepoints/kprobes/LSM hooks, Linux Audit và inotify. Một sensor có `CAP_BPF` cần xét rủi ro gì? Vì sao CO-RE/BTF không chứng minh hỗ trợ tất cả node kernels?

### Bài tập 10 — Falco/Tetragon rules

Review conceptual rule PROC-001:

- Source/ruleset macro phụ thuộc version nào?
- Shell hợp lệ trong CI có báo động sai không?
- Nếu một sidecar chạy shell thì nên gắn workload identity nào?
- Có thể kiểm tra final Pod/ServiceAccount/approved maintenance không?
- Cần negative tests và scope exceptions gì?

### Bài tập 11 — Data privacy và retention

Một sensor capture `argv` chứa password và SIEM export vào kênh team. Viết plan hạn chế quyền, revoke/rotate, rà destinations/backup/retention, sửa app không truyền secrets qua argv, sửa collector và kiểm chứng không còn leak. Không đưa credential thật trong bài nộp.

### Bài tập 12 — SLO và capacity

50 nodes, mỗi node trung bình 150 events/s, mỗi event 500 bytes; peak 1000 events/s/node. Tính ingest bytes/sec ở average và peak, rồi giải thích vì sao đó chưa phải disk capacity cần dùng sau index/replication/compression và retention.

### Bài tập 13 — Lab Python

Đọc/đánh giá `runtime_event_lab.py`:

1. Vì sao pivot là event e02?
2. Vì sao e06 của Job không alert?
3. Vì sao e05 chỉ ghi denied eUID attempt?
4. Vì sao đổi container ID ở e04 làm correlation không match?
5. Bổ sung host boot ID và process start time.
6. Nêu ba trường hợp script có thể false negative do sensor loss/clock skew.
7. Đề xuất output chỉ dùng metadata không có token.

### Bài tập 14 — Kubernetes read-only

Từ giả định một namespace sandbox được cấp quyền, viết kế hoạch chỉ dùng:

- `kubectl auth can-i`.
- Pod UID/container IDs/restart counts.
- Pod lifecycle Events.
- Sanitized sensor dashboard và hook/coverage metrics do owner cung cấp.

Hãy nêu vì sao `kubectl get pods` không thay `execve` capture và vì sao `pods/exec` audit cũng không chứng minh file access trong container.

### Bài tập 15 — Báo cáo security monitoring production

Hệ thống gồm 80 nodes, apps production, public CI, một node pool Kata và CNI có flow telemetry. Ứng dụng thanh toán cần điều tra:

- Shell success trong app process.
- Attempt mở token mount.
- External flow to new IP.
- Change RoleBinding của ServiceAccount.
- Sensor drops 3% trong 10 phút.

Hãy soạn:

1. Threat model/data classifications.
2. Source coverage matrix gồm host vs guest blind spots.
3. Event schema/identifiers/time/outcome.
4. Baselines cho payments, CI và system agents.
5. Correlation logic có confidence và false positive controls.
6. Privacy/redaction và logs RBAC/retention.
7. Alert severity và incident runbook.
8. Test fixtures positive/negative/missing data.
9. SLO/hook attach/drops/lag thresholds được duyệt.
10. Network/file/UID privilege interpretation.
11. Release gates `PASS_CONFIG`, `PASS_TELEMETRY`, `PASS_DETECTION`, `PASS_OPERATIONAL`.
12. Những kết luận không thể đưa ra từ event loss/metadata đơn lẻ.

**Tiêu chí chấm:** Không suy “không có event là không có tấn công”, không suy “connect = exfil”, không coi `EPERM` là successful root escalation; không yêu cầu triển khai root/privileged sensor bằng chính tài khoản người học.

## 30. Checklist kiểm tra giám sát runtime trước production

Checklist dùng cho **mỗi node pool, workload class, event source và pipeline**. Nếu không có evidence, đánh dấu `UNKNOWN/NEEDS_REVIEW`, không tự gọi PASS. Với item không áp dụng, ghi lý do, owner và thời hạn review.

### 30.1. Asset, threat model và mục tiêu

- [ ] Đã phân loại workloads: trusted application, untrusted CI, multi-tenant, system agent, VM sandbox.
- [ ] Danh sách assets: secrets, customer data, privileged node interfaces, Kubernetes/cloud APIs, service availability.
- [ ] Xác định attackers/entry points: web RCE, supply chain, CI code, misconfigured RBAC, node admin.
- [ ] Biết security events nào thực sự cần phát hiện: exec, file, network, privilege và control plane.
- [ ] Mỗi detector có owner, priority, triage instructions và approved response.
- [ ] Có các vùng không thể quan sát, exception và residual risk đã ghi.
- [ ] Không coi runtime monitoring thay image scan, Pod hardening, RBAC/admission hoặc backup.

### 30.2. Process execution events

- [ ] Thu được process exec success/attempt semantics theo sensor capability.
- [ ] Có PID/TGID/PPID và process start time hoặc ghi giới hạn thiếu fields.
- [ ] Host PID và namespace PID được phân biệt.
- [ ] Thu executable/parent process identity đủ cho baseline, không thu secrets mặc định.
- [ ] Container/POD UID correlation có time/lifecycle awareness.
- [ ] Shell/exec rules có workload class/maintenance exceptions hẹp.
- [ ] Các process events của init containers/short-lived jobs/sidecars được thử.
- [ ] `pods/exec` API audit được dùng bổ sung, không coi là mọi execve.
- [ ] Unknown outcome/failed exec không bị tự gắn nhãn successful execution.

### 30.3. File events

- [ ] File open/create/write/rename/unlink/chmod/chown coverage được ghi đúng hook.
- [ ] Có outcome/errno để phân biệt attempt và success.
- [ ] Sensitive path sets có data owner, path mapping và review.
- [ ] Overlayfs/mount namespace/`subPath`/PVC/CSI semantics được kiểm tra.
- [ ] Nếu ghi write(fd), FD/path correlation có bằng chứng hoặc uncertainty.
- [ ] File contents/secrets không được capture vào routine telemetry.
- [ ] Access tới projected token/Secret mounts được theo dõi theo risk, không đọc token data.
- [ ] File watches có capacity/overflow/rename behavior tests nếu dùng inotify/fanotify.
- [ ] Legitimate config update/migration jobs không bị false alert thường xuyên.

### 30.4. Network events

- [ ] Socket connect/UDP/QUIC và CNI flow coverage theo protocol đã được kiểm kê.
- [ ] Network source/5-tuple/bytes/direction/verdict có schema/units rõ.
- [ ] IP/port attribution xét NAT, proxy, sidecar, hostNetwork, egress gateway.
- [ ] Pod IP reuse được xử lý bằng Pod UID/time và conntrack context.
- [ ] DNS data được lưu đúng privacy policy, không xem DNS query là connection.
- [ ] Flow bytes không được diễn giải là file exfiltration nếu không có evidence khác.
- [ ] Egress baseline theo workload có approved dependencies, exceptions.
- [ ] CNI NetworkPolicy enforcement và telemetry support được xác minh trên cluster target.
- [ ] VM guest/vsock/sidecar traffic blind spots được ghi.

### 30.5. Privilege/identity events

- [ ] Monitor capability/credential operations theo kernel/runtime support.
- [ ] UID/GID real/effective/host/user namespace semantics được phân biệt.
- [ ] `setuid/setresuid/capset/prctl/unshare/setns` attempt vs outcome không bị nhầm.
- [ ] Rootless/userns UID 0 không tự bị coi host-root.
- [ ] Privileged Pod/capabilities/hostPath changes được xem trong API audit/admission.
- [ ] RoleBinding/ClusterRoleBinding/TokenRequest privilege changes được audit qua API.
- [ ] Cloud IAM role/token events dùng cloud provider audit khi relevant.
- [ ] System privileged agents có allowlist hẹp và audit riêng.
- [ ] Một `EPERM` không bị report thành successful escalation.

### 30.6. eBPF, Audit và agent privileges

- [ ] Agent kernel/OS/containerd/CRI versions nằm trong support matrix.
- [ ] eBPF BTF/CO-RE/tracepoint/LSM support được kiểm tra thực trên nodes.
- [ ] Audit rules/backlog và driver load/hook attachment được đo.
- [ ] Agent có minimal host capabilities/paths cho công năng yêu cầu.
- [ ] Không cấp host root mount/runtime socket tùy tiện.
- [ ] Signed/verified agent image và protected config/upgrade path.
- [ ] Agent node pool/DaemonSet privileges được platform owner phê duyệt.
- [ ] Sensor health/hook load failure/event drop alerts hoạt động.
- [ ] GVisor/Kata/VM guest coverage được đánh giá, không suy từ host agent healthy.
- [ ] Có staging canary và rollback khi kernel/runtime/agent nâng cấp.

### 30.7. Schema, correlation và data quality

- [ ] Có schema version và event IDs/source identities nhất quán.
- [ ] Phân biệt `occurred_at`, `ingested_at`, source clock/boot ID.
- [ ] Có Pod UID, container ID, host/node và process start time khi hỗ trợ.
- [ ] Không nối events chỉ theo namespace name, PID, IP hoặc Pod name.
- [ ] Event source/outcome/phase và errno được lưu rõ.
- [ ] Có field `attribution=partial/unknown` khi enrichment chưa giải được.
- [ ] Queue/retry/dedupe không làm xóa events thật hoặc đếm gấp đôi.
- [ ] Có late enrichment và Pod metadata cache TTL/lifecycle correctness.
- [ ] Sensor drops/sampling/truncation/parse errors được gắn quality flags.
- [ ] Rule CI fixtures có positive/negative/edge cases theo schema version.

### 30.8. Detection, alert và exceptions

- [ ] Rules phát hiện theo workload baselines thay vì một danh sách binary global.
- [ ] Process/file/network/credential detectors dùng đúng source fields.
- [ ] Alert output nói “observed vs inferred vs unknown”.
- [ ] Exceptions được giới hạn Pod/image/workload/path/time, có owner+expiry.
- [ ] Không suppress toàn namespace `kube-system` hoặc all CI jobs vô thời hạn.
- [ ] False positive/false negative tests có expected behavior.
- [ ] Correlation window xử lý event delay/time skew hợp lý.
- [ ] Alert severity theo asset sensitivity, actual outcome, multi-source evidence.
- [ ] Automation containment có risk approval, reversible action và human oversight khi cần.
- [ ] Detector không tự coi data exfiltration là confirmed nếu chỉ thấy flow bytes.

### 30.9. Privacy và telemetry trust boundary

- [ ] Raw argv/env/file content/network payload không được thu mặc định.
- [ ] Token/PII/path/query redaction trước storage/export được thiết kế.
- [ ] Logs/SIEM RBAC phân tách tenants, audit viewers/exporters.
- [ ] Transport mTLS/auth và encryption at rest phù hợp.
- [ ] Retention/TTL/backup/legal hold policy rõ cho raw vs sanitized events.
- [ ] Parser errors không in nguyên raw AdmissionReview/Secret/argv.
- [ ] Secret exposure response có revoke/rotation và audit.
- [ ] Agent/collector destination changes được bảo vệ bởi RBAC/change review.
- [ ] Incident ticket chỉ dùng sanitized metadata và protected evidence references.
- [ ] Host-level sensor có quyền xem peer Pods được quản trị độc lập tenants.

### 30.10. SLO, operations và khôi phục

- [ ] Node sensor coverage denominator và exclusions được định nghĩa.
- [ ] Hook attach success theo event class có metric/alert.
- [ ] Source/buffer/collector/backend event counters được phân tách.
- [ ] p95/p99 ingestion/detection lag nằm trong SLO được phê duyệt.
- [ ] Sampling/drop/filter policy minh bạch và không tự gắn loss=0 khi unknown.
- [ ] Buffer/backlog có giới hạn và không làm node disk đầy.
- [ ] CPU/memory/IO overhead benchmark trên staging, có capacity for burst.
- [ ] Node reboot/kernel upgrade/CRI restart/agent crash recovery được test.
- [ ] Có independent heartbeat/tamper monitoring khi risk yêu cầu.
- [ ] Restore alert routing/collector/SIEM có runbook và diễn tập.
- [ ] Gap windows được đánh dấu không thể kết luận đầy đủ.
- [ ] IR playbook có owner và dùng nguồn API/CNI/app độc lập khi sensor down.

### 30.11. Bằng chứng nghiệm thu và quyết định release

| Kết luận | Điều kiện tối thiểu |
|---|---|
| **BLOCK** | Agent quyền cao không được review, log rò secrets, pipeline mất events critical không phát hiện hoặc attribution sai tenant |
| **NEEDS_REVIEW** | Không biết kernel/hook support, event loss metrics, guest coverage, privacy retention hoặc ownership |
| **CONDITIONAL_APPROVAL** | Blind spot đã phân tích, controls bù trừ/owner/expiry, monitoring và remediation plan |
| **PASS_CONFIG** | Rules/pipeline/schema/agent manifests/phân quyền đã được review |
| **PASS_TELEMETRY** | Sources/hook attach/events/Pod enrichment/drops/lag đo được trên sandbox |
| **PASS_DETECTION** | Positive/negative/loss/false-positive tests đạt theo workload baseline |
| **PASS_OPERATIONAL** | Retention, privacy, access controls, SLO, upgrade/rollback/incident runbooks được chứng minh |

**Không đánh đồng** `PASS_CONFIG` với việc sensor thật đã thu events. Một DaemonSet Running chưa chứng minh hooks attached; một test `LAB PASS` trên Python fixture chưa chứng minh kernel/VM guest coverage. Nghiệm thu production cần actual evidence theo từng tầng.

## 31. Câu hỏi thường gặp

**1. Runtime monitoring khác image scanning như thế nào?**

Image scanning đánh giá artifact/dependencies tại thời điểm quét; runtime monitoring quan sát hành vi process/file/network/credentials sau khi workload chạy. Một lớp không thay lớp kia.

**2. Giám sát runtime có thay admission controller không?**

Không. Admission có thể chặn Pod spec không đạt policy **trước khi lưu**, runtime detection quan sát behavior **sau khi chạy**; cả hai vẫn cần RBAC/host controls.

**3. Cần chạy sensor trong mọi container mới có dữ liệu không?**

Không nhất thiết. Node-level agents có thể quan sát nhiều Pods; application-side SDK và CNI/API logs bổ sung ngữ cảnh. Node agent thường có privilege và coverage limitations riêng.

**4. `execve` có chứng minh shell đã chạy thành công không?**

Nếu chỉ có entry event thì chưa. Cần return/outcome hoặc process state semantics của sensor để xác nhận; lỗi như ENOENT/EACCES có thể ngăn thực thi.

**5. `fork` và `execve` có giống nhau không?**

Không. Fork/clone tạo task/process theo flags; execve thay executable image của process. Một process có thể fork không exec hoặc exec nhiều lần.

**6. Mọi shell trong container có đáng chặn không?**

Không. Healthchecks, entrypoints, CI runners và maintenance jobs có thể cần shell. Rule cần workload class, parent/image, approval và context.

**7. Linux PID là khóa correlation đủ chưa?**

Chưa. PIDs tái sử dụng và có PID namespaces; cần node/boot, process start time, namespace/container ID, Pod UID và timestamp.

**8. Pod name có tốt bằng Pod UID không?**

Không. Tên có thể xuất hiện lại sau restart/recreate, nhất là StatefulSet. Pod UID xác định instance; cũng cần time/lifecycle metadata.

**9. Container ID có thể đổi khi Pod restart không?**

Có. Container instance có ID riêng; Pod UID có thể giữ nguyên qua container restart trong cùng Pod hoặc đổi khi Pod được recreate. Cần mô hình lifecycle.

**10. `openat` thành công có nghĩa file đã bị đọc hết không?**

Không. Nó thường chứng minh mở file/nhận FD theo outcome; read bytes cần evidence riêng, và exfiltration cần thêm chứng cứ nữa.

**11. File write event có luôn biết filename không?**

Không. `write(fd)` có thể chỉ biết FD; cần mapping FD→inode/path/mount namespace, có thể bị ảnh hưởng rename/fork/overlayfs.

**12. inotify có thay syscall/audit telemetry không?**

Không. inotify theo dõi file/directory notifications trong phạm vi watches và có queue/coverage limits; không tự cung cấp full process identity/read semantics.

**13. Một event `chmod` có nghĩa permission đã đổi không?**

Không nếu chỉ quan sát attempt. Cần syscall outcome/post-state; operation có thể bị deny hoặc backend semantics khác.

**14. `connect` có chứng minh dữ liệu đã được gửi đi không?**

Không. Nó nói về socket connection attempt/completion; dữ liệu gửi cần network flow/send metrics hoặc application evidence, không tự biết payload.

**15. CNI flow có thể chỉ ra process nào tạo traffic không?**

Không phải lúc nào. CNI thường mạnh về Pod/IP/flow/policy; PID attribution có thể thiếu, nhất là qua sidecar/NAT/hostNetwork.

**16. DNS query có chứng minh app đã kết nối tới domain đó không?**

Không. DNS lookups có thể không dẫn tới connect; caching, shared IP/CDN, DoH và IP literals làm correlation khó.

**17. Làm sao quan sát UDP/QUIC?**

Đánh giá socket send/recv hooks, CNI flows và protocol-specific telemetry; không chỉ dựa vào TCP `connect`. Cần kiểm tra tool/kernel support.

**18. Bytes_out lớn có chứng minh dữ liệu nhạy cảm bị exfiltrate không?**

Không. Nó chỉ là lượng bytes theo exporter; cần data access, process/app context, destination, policy và forensic evidence để kết luận contents.

**19. UID 0 có luôn là root của host không?**

Không. Rootless/user namespaces có thể map UID 0 trong container thành host UID khác; capabilities và security context cũng quyết định quyền.

**20. `setuid(0)` báo `EPERM` có là privilege escalation thành công không?**

Không. Đó là attempt bị từ chối; cần điều tra mục đích nhưng không thể nói process đã được nâng quyền từ event đó.

**21. Monitoring Linux `setuid` có phát hiện RoleBinding cấp quyền Kubernetes không?**

Không. RoleBinding là thay đổi authorization trong Kubernetes API, phải xem API audit/RBAC graph và các API actions liên quan.

**22. Có thể dùng eBPF để thu mọi syscall của mọi container không?**

Không thể tuyên bố vậy chỉ từ việc bật eBPF. Coverage phụ thuộc hooks, kernel/BTF/runtime, privilege, filters, buffer loss và guest VM boundaries.

**23. Falco có phải là eBPF agent duy nhất cho runtime detection không?**

Không. Falco hỗ trợ các nguồn/driver và plugin theo version; Tetragon, Tracee, Linux Audit, CNI telemetry và nhiều hệ thống khác có phạm vi khác nhau.

**24. Falco rule có chạy giống nhau trên mọi version không?**

Không nên giả định. Macro, fields, plugins, event sources và ruleset versions cần kiểm tra; test trên sandbox và dùng release docs.

**25. Tetragon TracingPolicy có thể copy một YAML pseudopolicy trong bài để apply không?**

Không. Pseudopolicy minh họa ý tưởng; schema Tetragon cụ thể và kernel support phải xem đúng version, không áp dụng trực tiếp.

**26. Linux Audit và eBPF có thể bổ sung nhau không?**

Có. Auditd có hệ thống audit records/rules; eBPF có hooks và enrichment khác. Phải tránh duplicate incidents và biết tradeoffs về performance/privacy.

**27. Vì sao host sensor không nhất thiết thấy guest exec trong Kata VM?**

Guest kernel xử lý process syscalls; host sensor có thể chỉ thấy VMM/proxy/host I/O. Cần guest/runtime-specific telemetry để chứng minh coverage.

**28. Kubernetes Events có thay runtime process logs không?**

Không. Events giải thích lifecycle/scheduling/crashes theo API controller; không ghi mọi kernel `execve`/`openat`/network call.

**29. Kubernetes `pods/exec` audit có cho biết mọi shell được mở không?**

Không. Nó ghi API operations đi qua API server theo audit policy; app có thể spawn shell mà không dùng `pods/exec`, và audit coverage cũng có giới hạn.

**30. Có thể dùng Pod IP để tìm toàn bộ activity của một Pod không?**

Không đủ tin cậy vì Pod IP tái sử dụng, NAT/proxies và hostNetwork. Cần Pod UID/container ID/time và other identifiers.

**31. Không thấy alert có nghĩa workload an toàn không?**

Không. Hook có thể không attach, sensor down, events dropped/filtered, rule không load hoặc Pod chưa được enrich.

**32. `dropped_events=0` có luôn chứng minh không mất gì không?**

Không nếu counter chỉ phản ánh một tầng hoặc không hỗ trợ tất cả loss paths. Cần source/buffer/collector/backend metrics và cùng time window.

**33. Vì sao phải giữ cả occurred_at và ingested_at?**

Để dựng timeline thực và đo pipeline delay; ingest có thể đến muộn hoặc out-of-order, còn host clocks có thể lệch.

**34. Có nên thu argv và environment đầy đủ để tăng visibility không?**

Không mặc định. Chúng có thể chứa tokens/passwords/PII. Ưu tiên minimal fields, redaction, privacy controls và restricted evidence capture nếu thật cần.

**35. Có cần lưu file contents để phát hiện file open bất thường?**

Thông thường không. File path/operation/outcome/process identity thường đủ cho alert; file contents tăng nguy cơ lộ dữ liệu.

**36. Nếu sensor log đã chứa token thì làm gì?**

Restrict access, đánh giá nơi token được export, revoke/rotate, audit misuse, sửa app/collector collection/redaction và retention; không paste token vào ticket.

**37. Có nên cho developer sửa rule exceptions bằng label tùy ý không?**

Không đối với controls bắt buộc. Exceptions cần owner/approver/scope/expiry/audit để tránh bypass.

**38. Có nên tự động xóa Pod khi thấy shell?**

Không mặc định. False positive có thể gây outage/mất forensic evidence và token đã lộ không được thu hồi bằng xóa Pod. Cần approved response policy.

**39. Khi kernel upgrade xong sensor Pod vẫn Running, đã đủ chưa?**

Chưa. Phải kiểm tra hook attach, synthetic events, loss/lag, parser/rules và Pod UID enrichment sau upgrade.

**40. Khi nào nói hệ thống giám sát runtime đạt yêu cầu?**

Khi threat-aligned event coverage được đo, telemetry source/outcome/identity đáng tin, negative tests và alerts hoạt động, drop/lag/SLO và privacy/retention được kiểm soát, có runbook cùng evidence actual từ sandbox/platform—không chỉ một dashboard xanh.

## 32. Tài liệu tham khảo và hướng học tiếp

Các nguồn dưới đây giúp kiểm chứng behavior trên **Linux kernel, Kubernetes, container runtime, Falco/Tetragon/Tracee/CNI và observability backend version cụ thể**. Trong môi trường production, tham khảo tài liệu của **phiên bản đang chạy** và vendor support matrix trước khi nạp probes/rules hoặc bật enforcement. Bài học này không thực thi tool và không tuyên bố một tool đang có trên cluster.

### 32.1. Linux kernel, Audit, syscalls và filesystem

- [Linux man-pages — execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html): executable replacement và error semantics.
- [Linux man-pages — clone(2)](https://man7.org/linux/man-pages/man2/clone.2.html): process/thread creation và namespaces flags.
- [Linux man-pages — open(2)](https://man7.org/linux/man-pages/man2/open.2.html): `open`/`openat`, file descriptors, permissions, flags.
- [Linux man-pages — read(2)](https://man7.org/linux/man-pages/man2/read.2.html): read bytes và result.
- [Linux man-pages — write(2)](https://man7.org/linux/man-pages/man2/write.2.html): write semantics và return status.
- [Linux man-pages — rename(2)](https://man7.org/linux/man-pages/man2/rename.2.html): rename operations và atomicity constraints.
- [Linux man-pages — chmod(2)](https://man7.org/linux/man-pages/man2/chmod.2.html): file mode changes.
- [Linux man-pages — credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html): real/effective/saved/fs UID/GID.
- [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): Linux capability sets và semantics.
- [Linux man-pages — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): user namespace UID/GID mapping.
- [Linux man-pages — namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): Linux namespaces identity/scope.
- [Linux man-pages — inotify(7)](https://man7.org/linux/man-pages/man7/inotify.7.html): file change notifications và limitations.
- [Linux man-pages — fanotify(7)](https://man7.org/linux/man-pages/man7/fanotify.7.html): filesystem event monitoring/permission events.
- [Linux man-pages — connect(2)](https://man7.org/linux/man-pages/man2/connect.2.html): socket connect, `EINPROGRESS` và status.
- [Linux man-pages — socket(2)](https://man7.org/linux/man-pages/man2/socket.2.html): socket interfaces.
- [Linux man-pages — bpf(2)](https://man7.org/linux/man-pages/man2/bpf.2.html): BPF system call và permissions.
- [Linux kernel documentation — BPF](https://docs.kernel.org/bpf/): BPF infrastructure, verifier, BTF và kernel-specific capabilities.
- [Linux Audit documentation](https://github.com/linux-audit/audit-documentation): Linux Audit records, rules và userspace.
- [Linux Audit userspace](https://github.com/linux-audit/audit-userspace): auditd/tools documentation và releases.

### 32.2. Kubernetes API, Pods, RBAC và runtime

- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): audit policy levels/stages, sinks, event schema và privacy.
- [Kubernetes — Audit API](https://kubernetes.io/docs/reference/config-api/apiserver-audit.v1/): audit configuration structure theo version.
- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/): Pod lifecycle và container contexts.
- [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/): kubelet-to-runtime boundary, container lifecycle.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload API identities/token mounts.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): quyền đối với Pods, Secrets, subresources và Roles.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): kiểm soát Pod/API resources trước lưu.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Pod privilege policies.
- [Kubernetes — Configure Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID/GID, Linux capabilities, seccomp, LSM.
- [Kubernetes — Runtime Class](https://kubernetes.io/docs/concepts/containers/runtime-class/): runtimes khác nhau/VM-based guest visibility concerns.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): API enforcement tùy CNI implementation.
- [Kubernetes — Events API](https://kubernetes.io/docs/reference/kubernetes-api/cluster-resources/event-v1/): object lifecycle event schema.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): controller rollout/revisions.

### 32.3. Runtime threat detection, eBPF và network flow

- [Falco — Documentation](https://falco.org/docs/): drivers, syscall sources, rules, outputs, dropped events và plugin ecosystem.
- [Falco — Rules](https://falco.org/docs/concepts/rules/): macros/lists/rule syntax, conditions và fields theo version.
- [Tetragon — Documentation](https://tetragon.io/docs/): eBPF observability, process events, tracing policies và runtime enforcement boundaries.
- [Tetragon — Source and releases](https://github.com/cilium/tetragon): kernel/runtime support, capabilities and event schema changes.
- [Aqua Tracee — Project](https://github.com/aquasecurity/tracee): Linux eBPF runtime tracing/security detection concepts và versioned docs.
- [Cilium — Hubble observability](https://docs.cilium.io/en/stable/observability/hubble/): flow metadata, Pod/network identity, policy visibility.
- [Cilium — NetworkPolicy overview](https://docs.cilium.io/en/stable/security/policy/): enforcement semantics theo Cilium.
- [gVisor documentation](https://gvisor.dev/docs/): sandboxed syscall interception/guest vs host visibility considerations.
- [Kata Containers](https://katacontainers.io/): VM-based sandbox runtime và guest kernel boundary.
- [OpenTelemetry — Documentation](https://opentelemetry.io/docs/): logs, metrics, traces, collectors và semantic conventions; **không tự tạo kernel syscalls**.

### 32.4. Threat modeling, detection và vận hành bảo mật

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): image/host/runtime/orchestrator threats.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): Pod hardening, RBAC, NetworkPolicy, container security monitoring.
- [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): runtime privileges, host/kernel attack surface và configuration.
- [MITRE ATT&CK — Containers Matrix](https://attack.mitre.org/matrices/enterprise/containers/): kỹ thuật tấn công container và mapping detection use cases.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes): platform/node hardening review.
- [SLSA](https://slsa.dev/): software supply-chain provenance để đối chiếu image digest/runtime artifact.
- [Sigstore](https://docs.sigstore.dev/): artifact signatures và verification ecosystem.
- [NIST Computer Security Incident Handling Guide (SP 800-61)](https://csrc.nist.gov/pubs/sp/800/61/r2/final): nền tảng incident response; kiểm tra phiên bản hiện hành khi thiết kế chính sách.

### 32.5. Glossary nhanh

| Thuật ngữ | Ý nghĩa trong bài |
|---|---|
| **Runtime event** | Activity được quan sát khi process/Pod đang chạy |
| **Syscall entry** | Thời điểm process đề nghị kernel operation, chưa chắc thành công |
| **Syscall exit/outcome** | Return/decision cho phép phân biệt success/denied/error |
| **Process lineage** | Quan hệ parent/child/process exec và identifiers |
| **PID namespace** | Tách góc nhìn PIDs; khác host PID |
| **Pod UID** | ID phân biệt một instance Pod |
| **Container ID** | ID instance container theo runtime |
| **Cgroup ID** | Metadata resource grouping có thể giúp map process/container |
| **Linux Audit** | Kernel/userspace audit records theo rules |
| **eBPF** | Chương trình chạy ở supported kernel hooks cho observability/enforcement |
| **BTF/CO-RE** | Công nghệ hỗ trợ BPF type information và portability theo kernel |
| **LSM** | Linux Security Modules, gồm các hooks/security controls |
| **Falco** | Runtime detection engine với rules/driver/plugin sources |
| **Tetragon** | eBPF runtime process/security observability/enforcement tooling |
| **Tracee** | eBPF-based tracing/runtime security project |
| **CNI flow** | Network event theo plugin/data plane, thường có Pod/network identity |
| **Kubernetes API audit** | Nhật ký requests qua Kubernetes API server |
| **Event enrichment** | Thêm Pod/container/image/tenant metadata từ nguồn đáng tin |
| **Event loss** | Sự kiện bị mất ở source/buffer/collector/backend hoặc do filter có chủ đích |
| **Ingestion lag** | Thời gian từ event xảy ra tới backend nhận |
| **False positive** | Alert khi hành vi hợp lệ bị đánh giá đáng ngờ |
| **False negative** | Hành vi cần phát hiện nhưng detector không cảnh báo |
| **Correlation** | Nối events theo keys/time/causal evidence |
| **Attribution** | Gán event cho process/Pod/container/actor với mức chắc chắn rõ |
| **Allowlist/exception** | Phạm vi hành vi được phê duyệt có owner/expiry |
| **Data minimization** | Thu ít dữ liệu cần thiết nhất để đạt mục đích |
| **PASS_CONFIG** | Kiểm tra cấu hình/source/rules hợp lệ |
| **PASS_TELEMETRY** | Xác minh sensor thực sự thu event và chất lượng |
| **PASS_DETECTION** | Xác minh positive/negative tests theo rule |
| **PASS_OPERATIONAL** | SLO/privacy/retention/IR/rollback đã đạt |

### 32.6. Mẫu phiếu nghiệm thu runtime detection

```yaml
# DOCUMENTATION RECORD — không phải Kubernetes resource.
review_id: RUNTIME-MONITORING-LESSON-002
workload_class: standard-web
scope:
  cluster: lab-cluster
  namespace: prod-orders
  required_node_pools: [standard-linux]
required_event_classes:
  - process_exec
  - file_access_sensitive
  - network_egress
  - privilege_change_attempt
sources:
  kernel_sensor: "VERIFY_KERNEL_DRIVER_AND_HOOKS"
  api_audit: "VERIFY_AUDIT_POLICY"
  cni_flows: "VERIFY_NETWORK_EXPORTER"
correlation_keys:
  - pod_uid
  - container_id
  - node_and_boot_id
  - pid_namespace_and_process_start
  - event_occurred_at
data_quality_requirements:
  - no_undocumented_sampling
  - source_and_backend_drops_measured
  - enrichment_failure_rate_measured
  - event_ingestion_lag_measured
  - guest_vm_blind_spots_declared
privacy:
  collect_raw_env: false
  collect_file_content: false
  collect_network_payload: false
  argv_capture: "disabled_or_redacted"
  tenant_rbac: required
  retention: "per_org_policy"
tests:
  - unexpected_shell_positive
  - batch_shell_negative
  - denied_file_access_negative
  - unexpected_egress_positive
  - denied_uid0_not_successful_escalation
  - metadata_and_event_loss_edge
  - sensor_outage_alert
status: NEEDS_REAL_SENSOR_VERIFICATION
owner: platform-security
```

Đây là **biểu mẫu minh họa**. Không chuyển sang `PASS_OPERATIONAL` chỉ vì tất cả fields có giá trị; cần evidence của cluster, kernel, CNI, sensor, pipeline, rule tests và incident processes thực.

## Tổng kết

**Giám sát runtime cho container phải thu thập và giải thích chính xác bốn nhóm sự kiện: thực thi tiến trình, thao tác tệp, hoạt động mạng và thay đổi đặc quyền.** `execve`, `openat`, `connect`, `setuid` hay `capset` cung cấp tín hiệu ở tầng kernel nhưng một syscall attempt không tự chứng minh thành công; một file open không chứng minh dữ liệu đã bị lấy; một flow có bytes không chứng minh payload cụ thể; một request nâng UID bị `EPERM` không phải successful escalation.

**Cách hiểu đáng tin cậy cần nhiều nguồn:** Audit/eBPF/LSM cho hoạt động kernel, container/Pod metadata cho identity, CNI/DNS cho network, Kubernetes API audit cho actor/RBAC/Pod changes và application tracing cho user/business context. Tương quan theo Pod UID, container ID, process start time, node/boot ID và thời gian event, luôn ghi uncertainty khi proxy/NAT/userns/VM guest, clock skew hoặc event loss cản trở attribution.

**Một sensor không chỉ cần hoạt động mà còn phải an toàn để vận hành.** Đánh giá quyền host, kernel compatibility, buffers/drops, latency, schema/PII redaction, tenant RBAC, retention, tamper detection và upgrade/rollback. Falco, Tetragon, Tracee, Linux Audit, CNI và OpenTelemetry có vai trò khác nhau; chọn theo coverage/evidence, không theo tên công cụ.

Quy trình DevSecOps khuyến nghị là **threat model → chọn event sources → schema/outcome/identity → baseline & rules → synthetic positive/negative tests → triển khai sensor có giới hạn quyền → đo coverage/loss/lag → correlation và triage → privacy/retention → incident response và cải tiến liên tục**. Một dashboard không có alert hoặc một Pod sensor `Running` không đủ bằng chứng; chỉ kết luận hệ thống đạt khi **có khả năng quan sát được kiểm chứng, detection phù hợp workload và một cơ chế vận hành bảo vệ cả dữ liệu lẫn hạ tầng**.
