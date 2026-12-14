# Vai trò của eBPF trong quan sát hành vi container

## Mục tiêu học tập và bối cảnh

Trong module **`DEVSECOPS_CONTAINER_SECURITY`**, bảo mật container không dừng ở build image tối giản, quét lỗ hổng, tạo SBOM, ký image hoặc cấu hình Pod Security. Một workload có image hợp lệ và cấu hình triển khai phù hợp vẫn có thể phát sinh hành vi bất thường **sau khi bắt đầu chạy**: một tiến trình con không được dự kiến xuất hiện, ứng dụng thử đọc tệp nhạy cảm, mở kết nối mạng mới, hoặc một dịch vụ bị chiếm quyền thực hiện chuỗi thao tác trái với hành vi bình thường. **Runtime monitoring** bổ sung bằng chứng từ hoạt động thực tế thay vì chỉ từ cấu hình dự kiến.

**eBPF (extended Berkeley Packet Filter)** là một cơ chế của Linux cho phép nạp chương trình được kiểm tra bằng *verifier* và gắn chúng vào các điểm mở rộng/hook mà kernel hỗ trợ. Trong quan sát runtime, eBPF giúp thu nhận hoặc tổng hợp tín hiệu như **process execution, syscall context, file access, network activity, credentials/capabilities và một số sự kiện kernel**. Một thành phần user space sau đó liên kết sự kiện với **container ID, cgroup, Kubernetes Pod, namespace, workload và node**, rồi chuyển thành log/metric/alert phục vụ DevSecOps và incident response.

**Sau bài học, người học có thể:**

1. Giải thích vai trò, kiến trúc và cơ chế an toàn tương đối của eBPF; phân biệt nó với ứng dụng agent user space, auditd, logs ứng dụng và network packet capture.
2. Chọn hook phù hợp: tracepoint, raw tracepoint, kprobe/kretprobe, fentry/fexit, uprobe/USDT, BPF LSM và các hook mạng/cgroup.
3. Hiểu BPF programs, verifier, BTF/CO-RE, BPF maps, ring buffer/perf buffer, loader, kernel/user-space boundary và sự phụ thuộc phiên bản.
4. Gắn sự kiện cấp node với container/Kubernetes Pod **đúng thời điểm**; tránh nhầm PID namespace, cgroup ID, Pod name, Pod UID và container ID.
5. Thiết kế phát hiện theo hành vi, không coi một syscall riêng lẻ là bằng chứng tấn công; đánh giá false positives, false negatives, event drops, overhead và tính toàn vẹn telemetry.
6. Xây dựng pipeline an toàn để giám sát runtime mà không cấp kernel access cho ứng dụng thông thường; kiểm tra năng lực/giới hạn của agent theo Kubernetes.
7. Thực hành trên **dữ liệu tổng hợp hoặc metadata được phép đọc**, có positive/negative cases và evidence rõ ràng; không chạy exploit, không thay đổi eBPF trên production.

> **Phạm vi:** Bài học hướng đến việc **quan sát** và **điều tra**, không hướng dẫn bypass bảo vệ kernel hoặc tự xây công cụ tấn công. eBPF cũng có khả năng hỗ trợ *enforcement* khi dùng loại hook và chính sách phù hợp, nhưng **thu sự kiện không đồng nghĩa tự động chặn hành vi**. Mọi ví dụ dữ liệu ở đây là giả lập trừ khi nói rõ chỉ là lệnh kiểm tra đọc.

## 1. Vì sao cần eBPF khi đã có container logs, scanners và Kubernetes events?

### 1.1. Các lớp bảo mật trả lời những câu hỏi khác nhau

| Lớp | Câu hỏi tiêu biểu | Bằng chứng điển hình | Điều chưa trả lời được |
| --- | --- | --- | --- |
| Dockerfile/image scanning | Image chứa package/CVE/secret gì trước deploy? | Trivy/Grype findings, SBOM | Một process sau deploy có làm gì bất thường không? |
| Signature/provenance | Image xuất phát từ signer/build nào? | OCI digest, attestation, verified identity | Code đã được phát hành có hành vi đúng tại runtime không? |
| Kubernetes RBAC/PSA/NetworkPolicy | Actor/Pod được *cấu hình* quyền gì? | RoleBinding, PodSpec, policy/admission logs | Có hành vi bị lạm dụng hay policy drift ở node không? |
| App logs/traces | Ứng dụng đã ghi nhận request/operation nào? | Request IDs, spans, application errors | Process con, syscall hoặc file operation ngoài phần logging của app |
| Kubelet/CRI/container events | Pod/container được tạo, restart hoặc terminate khi nào? | Pod statuses, events, container lifecycle | Chuỗi exec/file/connect bên trong quá trình chạy |
| **eBPF-based runtime telemetry** | Kernel đã quan sát thao tác nào, của process/cgroup nào? | Exec/file/network/credential events | Ý định nghiệp vụ, toàn bộ payload hay kết luận chắc chắn đã bị tấn công |

eBPF **bổ sung**, không thay thế các lớp còn lại. Một cảnh báo process thực thi `/bin/sh` trong một container không tự chứng minh RCE: có thể đó là script khởi tạo hợp lệ. Một vulnerability scan báo CVE không chứng minh CVE đang bị khai thác. Kết quả tốt đến từ **đối chiếu policy/intended behavior + thực tế kernel + ngữ cảnh workload + evidence liên quan**.

### 1.2. Tại sao không chỉ dùng application logging?

App có thể không ghi được mọi process exec, syscall hoặc network attempt; một tiến trình bị compromise có thể ngừng/giả mạo application logs; các thư viện bên ngoài app cũng có thể tạo hoạt động không lộ ra ở mức request. Node-level telemetry có thể bắt một số hoạt động này **mà không yêu cầu thêm instrumentation vào mọi ứng dụng**. Tuy nhiên kernel visibility vẫn có blind spots và một agent ở cùng node có thể bị ảnh hưởng nếu host đã bị chiếm quyền.

### 1.3. Không dùng eBPF để thay bảo vệ phòng ngừa

PSS Restricted, least privilege, seccomp, AppArmor/SELinux, read-only filesystem, NetworkPolicy, admission image verification và secrets management vẫn quan trọng. eBPF hỗ trợ xác nhận hành vi/detection/forensics; có thể áp enforcement bằng BPF LSM, cgroup hooks hoặc sản phẩm chuyên dụng **nếu kernel và hệ thống triển khai hỗ trợ**. Không tự suy một chương trình kprobe chỉ quan sát sẽ từ chối syscall.

### 1.4. Minh họa vòng đời DevSecOps

```mermaid
flowchart LR
    S[Source & threat model] --> B[Secure image build]
    B --> I[SBOM / CVE / signature]
    I --> A[Admission + workload policy]
    A --> R[Container running on node]
    R --> E[eBPF sensor at selected kernel hooks]
    E --> C[Event enrichment + filtering]
    C --> D[Detection + triage + audit]
    D --> F[Fix config/code/identity and regression tests]
    F --> S
```

## 2. Mô hình hoạt động của eBPF

### 2.1. eBPF không phải “chạy lệnh root tùy ý trong kernel”

Một ứng dụng eBPF thường có hai phần: **program ở kernel context** được kiểm tra bởi verifier khi nạp, và **loader/agent ở user space** thiết lập hooks, maps, policy, exporter. Program chỉ dùng các helper/kfuncs, map operations và khả năng mà loại program/kernel/permissions cho phép. Verifier kiểm đường truy bộ nhớ và nhiều ràng buộc khác, nhằm hạn chương trình nguy hiểm hoặc không hợp lệ. Dù vậy verifier không phải bằng chứng kernel không thể có lỗi; việc nạp chương trình eBPF là một **hành động có đặc quyền** cần được quản trị như thay đổi bảo mật hạ tầng.

### 2.2. Vòng đời program

1. **Viết/biên dịch:** thường dùng C/Clang hoặc framework phù hợp để tạo BPF bytecode/object; Rust/Go có thể dùng qua các hệ sinh thái hỗ trợ.
2. **Load:** user-space loader tạo BPF maps, nạp programs qua BPF syscall; kernel verifier kiểm và có thể từ chối.
3. **Attach:** gắn program vào tracepoint/kprobe/fentry/LSM/cgroup/tc/XDP/... tương ứng; *load thành công* chưa có nghĩa program đã được attach.
4. **Execute:** khi sự kiện ở hook xảy ra, kernel chạy BPF program theo ngữ cảnh và ràng buộc của hook.
5. **Communicate:** program cập nhật counter/map hoặc đẩy record tới perf event buffer/ring buffer để user space nhận.
6. **Enrich/export:** user-space agent ánh xạ cgroup/process → Pod/container, chuẩn hóa fields, lọc, redact, gửi telemetry.
7. **Detach/cleanup:** giải phóng links/maps theo lifecycle và pinning; BPF objects được pin có thể sống qua tiến trình loader nếu quản lý theo cách đó.

```mermaid
flowchart TB
    subgraph Node["Linux worker node"]
      subgraph K["Kernel"]
        H[Tracepoint / kprobe / LSM / cgroup hook]
        P[Verified eBPF program]
        M[BPF maps / ringbuf / perf buffer]
        H --> P --> M
      end
      subgraph U["Trusted user-space agent"]
        L[Loader + BPF links]
        E[Reader / drop & health metrics]
        J[Process + cgroup + CRI + Pod metadata join]
        X[Normalize, redact, aggregate, export]
        L --> P
        M --> E --> J --> X
      end
    end
    X --> Q[Message queue / telemetry backend]
    Q --> T[Rules, risk context, alerts, IR]
```

### 2.3. eBPF maps dùng để làm gì?

Maps là các cấu trúc do kernel quản lý, giúp chương trình BPF lưu trạng thái và trao đổi dữ liệu với userspace/các programs khác. Ví dụ:

| Map hoặc output | Nhu cầu | Lưu ý |
| --- | --- | --- |
| `BPF_MAP_TYPE_HASH` | Count theo cgroup/pid/process key | Key lifecycle, cleanup và memory caps |
| `BPF_MAP_TYPE_LRU_HASH` | Cache processes/flows với eviction | Eviction có thể làm mất ngữ cảnh nếu load cao |
| `BPF_MAP_TYPE_PERCPU_ARRAY` | Counter theo CPU để giảm contention | Reader phải tổng hợp per-CPU và hiểu reset |
| `BPF_MAP_TYPE_RINGBUF` | Chuyển event records kernel → user space | Reservation có thể fail; không đảm bảo không mất dữ liệu |
| `BPF_MAP_TYPE_PERF_EVENT_ARRAY` | Chuyển event samples theo perf buffer path | Per-CPU behavior và event order cross-CPU cần lưu ý |
| Pinned map/link dưới bpffs | Giữ object có lifecycle độc lập loader | Pinning cần quyền, cleanup owner và tránh stale objects |

Một ring buffer **không phải cơ sở dữ liệu sự kiện bền vững**. Kernel có thể không ghi được record khi buffer đầy, agent có thể đọc chậm/không hoạt động và queue/backend có thể drop. Vì vậy phải có **loss counters/health metrics, backpressure handling và policy khi thiếu telemetry**.

### 2.4. BPF ring buffer khác perf buffer

Ring buffer BPF thường sử dụng một buffer có thể nhận events từ nhiều CPUs, giúp bảo tồn thứ tự của **records theo thứ tự reservation** trên một ring; perf buffer thường có per-CPU layout. Nhưng thứ tự toàn cục của các **hành động nghiệp vụ** không thể suy đơn giản từ thời gian nhận events: observation hook, scheduling, reservation/commit, exporter buffering, network delivery và timestamps khác nhau. Ring buffer có thể drop khi hết chỗ; không suy ringbuf == exactly-once. Khi thiết kế correlation, dùng **event timestamp/source/sequence + process identity** và xử lý out-of-order/loss.

### 2.5. BTF và CO-RE giảm phụ thuộc build nhưng không xoá tương thích

**BTF (BPF Type Format)** cung cấp metadata về types/symbols hữu ích cho loaders, map/program inspection và CO-RE. **CO-RE (Compile Once – Run Everywhere)** cùng libbpf có thể tự điều chỉnh truy cập kernel structures theo BTF của kernel đích, giảm nhu cầu biên dịch riêng cho từng kernel. Tuy nhiên **không có nghĩa mọi hook/helper/kfunc, program type, policy hoặc BPF LSM đều sẵn trên mọi kernel/distribution**. Một tính năng có thể phụ thuộc kernel version, compile config, BTF availability, container runtime, privileges, node architecture, LSM stack và vendor backports. Phải test bằng **feature probing** trên node được phép.

### 2.6. Event producer và consumers có trust khác nhau

Chương trình eBPF chạy ở kernel context với quyền đã được cho; exporter user-space có thể cần K8s API, CRI metadata hoặc filesystem nodes. Dữ liệu telemetry có thể chứa **argv, binary paths, PIDs, CWD, network destinations và đôi khi nội dung nhạy cảm**. Vì vậy cả producer, loader và sink phải có ACL, release signature, encryption, retention, audit và redaction phù hợp. Telemetry pipeline không nên trở thành đường tập trung secrets từ tất cả containers.

## 3. Các loại hook và tín hiệu quan sát

### 3.1. Tracepoints và raw tracepoints

Kernel tracepoints được định nghĩa tại các vị trí quan sát cụ thể, ví dụ `sched:sched_process_exec` hoặc `sched:sched_process_exit` trên nhiều Linux kernels. Đây là lựa chọn thuận lợi cho process lifecycle vì có interface trace event có cấu trúc hơn so với việc bám vào offset một function tùy phiên bản. Raw tracepoints cung cấp một cách khác để attach với context khác. **Tên/field/availability vẫn cần xác minh trên kernel đang chạy**; không giả mọi distro đều bật cùng tracepoints.

### 3.2. Kprobes/kretprobes

Kprobes có thể gắn vào entry của kernel functions, kretprobes vào return paths. Hữu ích khi không có tracepoint phù hợp nhưng **kernel internal function names/signatures có thể thay theo version/optimization**, và overhead/độ tin cậy phải được test. Không chạy kprobe instrumentation ngẫu nhiên trên một hot path production mà không benchmark.

### 3.3. Fentry/fexit

Fentry/fexit sử dụng cơ chế tracing/BTF trên những kernels tương thích để instrument kernel function entry/exit; thường ít overhead hơn kprobe ở nhiều trường hợp. Chúng cần feature/config phù hợp. Đừng suy một event missing từ fentry có nghĩa application không gọi function đó: có thể attach không thành công, function không tồn tại hoặc program bị rate-limit.

### 3.4. Uprobes và USDT

Uprobes quan sát functions trong **userspace binaries/libraries**, USDT là các probe points có chủ đích do ứng dụng/library cung cấp. Có thể dùng để theo dõi runtime (ví dụ database client calls) mà không thay app logs, nhưng đòi hiểu binary symbols, container mount namespaces, build IDs, ASLR, instrumentation overhead và dữ liệu nhạy cảm. Uprobe không phải lựa chọn mặc định cho mọi Pod; việc attach đúng binary/library version phải được chứng minh bằng canary.

### 3.5. BPF LSM

Các hook `BPF_PROG_TYPE_LSM` trên kernel có BPF LSM hỗ trợ có thể quan sát các Linux Security Module decision points và **trong thiết kế phù hợp** hỗ trợ trả quyết định từ chối. Đây là **enforcement capability** khác với một kprobe/tracepoint chỉ gửi telemetry. Không tự chặn file access/exec trong production khi chưa hiểu enforcement ordering, LSM stacking, failure modes và rollback. Thu sự kiện syscall entry không đồng nghĩa security check đã được vượt qua.

### 3.6. Cgroup, socket và networking hooks

Cgroup hooks có thể gắn chính sách/quan sát network behaviors của processes trong cgroups khi program type tương ứng có sẵn; socket/sockops/sk_msg hooks quan sát hoặc xử lý hoạt động socket theo cơ chế riêng. TC (traffic control) và XDP xử lý packets ở vị trí của Linux networking datapath, thường dùng trong network observability/policy. **XDP/tc không tự biết Kubernetes Pod names**; muốn gắn tới workload cần join với cgroups/endpoints/Pod metadata. Không đồng nhất packet visibility với application request visibility hoặc TLS payload.

### 3.7. Chọn hook theo câu hỏi thực tế

| Câu hỏi runtime | Hook/signal có thể dùng | Kết luận có thể có | Không tự suy |
| --- | --- | --- | --- |
| Process nào được exec? | `sched_process_exec`, exec-related tracing, process lifecycle sensors | Binary/UID/parent/time (tùy sensor) | “Đây là tấn công” chỉ từ tên process |
| Một process đã kết thúc? | `sched_process_exit`, exit events | Lifecycle/status theo sensor | Đã gửi thành công dữ liệu trước khi exit |
| File nào được thử mở? | VFS/kprobe/fentry/LSM/file tracing | Attempt/path/inode/context | Đọc thành công nếu chỉ thấy entry |
| Kết nối nào được thử? | connect-related hook/cgroup/socket signals | Address/port/UID/CGID/attempt | TLS request đến server đã thành công |
| Network nào được gửi/nhận? | tc/XDP/socket telemetry, flow maps | Direction/bytes/flows theo hook | Đã giải mã HTTP/gRPC bên trong TLS |
| Process có capabilities gì? | Credentials/capabilities hooks hoặc enrichment | Changes/observed sets nếu được thu | Mọi kernel operation được cho phép |
| Một security policy đã deny? | LSM/audit/seccomp status/return results nếu thu đúng | Outcome của kiểm soát tương ứng | Toàn hệ thống được bảo vệ hoàn hảo |
| Pod nào sở hữu event? | Cgroup ID + CRI/K8s inventory + process identity | Pod/container mapping với confidence | PID số học giống nhau = cùng process |

### 3.8. Cảnh báo về “theo dõi mọi syscall”

Trace từng syscall ở mọi Pod có thể phát sinh event volumes cực lớn, CPU overhead, buffer pressure, lộ arguments/file paths và rất nhiều false positives. Ưu tiên **các loại sự kiện có giá trị** như exec/exit, file/credential access ở phạm vi đã duyệt, TCP connect/flows, privilege/namespace transitions và policy denials; áp sampling/aggregation/filters có chủ đích. Sampling giúp scale nhưng tạo blind spots; phải khai báo coverage rõ.

## 4. Từ sự kiện kernel đến Pod/container: bài toán attribution

### 4.1. Kernel nhìn process/cgroup, không tự gắn nhãn “team Payments”

Kernel biết về `task_struct`, PID/TGID, namespaces, cgroups, file descriptors, sockets và credentials. **Kubernetes Pod, namespace (API), Deployment hay ServiceAccount là metadata ngoài kernel**, do kubelet/CRI/Kubernetes API quản lý. Vì vậy một sensor tốt cần bước *enrichment* độc lập, ghép sự kiện kernel với container/workload ở đúng thời điểm.

```mermaid
flowchart LR
    E[eBPF event: PID/TGID, cgroup, time, hook] --> J[Identity resolver]
    C[CRI/container metadata: container ID, sandbox ID] --> J
    K[Kubernetes API cache: Pod UID, namespace, ownerRefs] --> J
    J --> R[Enriched event: node, Pod UID, container ID, process identity]
    R --> D[Detector / incident correlation]
```

### 4.2. Cgroup ID là tín hiệu quan trọng nhưng không phải Pod UID

Mỗi process thuộc các cgroups theo hierarchy của host. Nhiều sensors dùng cgroup ID hoặc cgroup path để phân loại workload, rồi join vào CRI/Pod metadata. Với **cgroups v2**, `bpf_get_current_cgroup_id()` có thể cung cấp cgroup identifier thích hợp ở hook/context được hỗ trợ; với v1, runtime/path/layout và helper support có thể khác. **Không đọc cgroup ID là Pod UID**. Một Pod có nhiều containers/processes/cgroups; cấu trúc cgroup do systemd/cgroupfs/CRI tạo và có thể thay sau restart/upgrade.

### 4.3. Vì sao PID là khóa không đủ?

PID được phân phối trong PID namespace. Con số PID `1` trong container không nhất thiết là host PID `1`. Host PID có thể được tái sử dụng sau process exit. Nếu chỉ lưu `pid=1234`, một event exec hôm nay có thể bị join nhầm với process khác ngày mai. Kết hợp **node identity, process start time/exec ID, PID namespace, cgroup ID và container identity**. Một số sensors phát `exec_id` để liên kết process lifecycle; không giả mọi vendor có cùng schema.

### 4.4. Pod name có thể tái sử dụng, Pod UID mới là identity ổn định của instance

Một Deployment có thể tạo Pod `invoice-api-...` mới sau rollout; cùng labels hoặc tên cũ không chứng minh cùng Pod instance. Khi Pod bị xóa, một tên có thể được dùng lại. Đối với forensic, lưu **cluster ID + node + Kubernetes namespace + Pod UID + container ID + observed timestamp**, rồi lưu ownerReferences/workload revision. Container restart cũng sinh container ID mới, đôi khi trong cùng Pod UID.

### 4.5. Runtime join có thể thất bại trong các trường hợp bình thường

- Event đến trước khi Pod metadata đã đồng bộ vào agent cache.
- Pod rất ngắn sống rồi bị xóa trước khi informer thấy/kịp enrich.
- CRI endpoint/runtime thay đổi, container ID mapping thiếu hoặc permissions đọc metadata bị hạn.
- Agent restart, map/cache eviction hoặc clocks giữa node/backend lệch.
- Một process host không thuộc container nào; hostNetwork/privileged agent dùng cgroup không giống app Pods.
- Kubernetes API bị unreachable hoặc label/ownerRefs bị thay sau event.
- Pod được chuyển/node drained hoặc event exporter kết nối chập chờn.

Vì vậy pipeline nên hỗ trợ **deferred enrichment** với TTL/historical mapping, trạng thái `unresolved`, `host_process`, `ambiguous` thay vì gán bừa cho namespace `default`. Những event không map được có thể quan trọng đặc biệt trong incident; không vứt bỏ toàn bộ nếu thiếu Pod metadata.

### 4.6. Phân biệt user-space và kernel-space attribution

Lọc event theo cgroup trong BPF program giúp giảm volume và latency, nhưng cần map cgroup IDs được cập nhật đúng khi Pods churn. Enrichment trong user space linh hoạt hơn cho Pod UID/labels, nhưng có thể nhận event muộn, bị race hoặc dùng mapping stale. Thường kết hợp **kernel prefilter theo IDs đáng tin + user-space historical metadata join + explicit unknown state**, và kiểm event coverage khi pods thay đổi nhanh.

### 4.7. Quyền truy Kubernetes API của agent

Một DaemonSet agent có thể cần get/list/watch Pods/Nodes hoặc CRI metadata để enrich events. Cấp **read-only scoped RBAC** phù hợp với sản phẩm và phân vùng (một số agents cần watch toàn cluster). Không cấp `get secrets`, `pods/exec` hay cluster-admin nếu chỉ cần tên Pod và owner labels. Xem `hostPath`/CRI socket access nếu agent sử dụng và coi nó là **high-trust infrastructure exception**, không trao cho app workloads.

### 4.8. Mẫu event chuẩn hóa: dữ liệu GIẢ LẬP

Ví dụ dưới đây là **schema học tập tự định nghĩa, không phải raw output của Tetragon, Falco, Tracee hay Cilium**. Chúng ta cố ý không ghi arguments hoặc payload nhạy cảm.

```json
{
  "schema": "org.example.runtime.event/v1",
  "event_id": "evt-001",
  "observed_at": "2026-12-14T05:00:01.200Z",
  "source": {
    "sensor": "ebpf-node-agent",
    "node": "sandbox-worker-01",
    "hook": "process_exec",
    "kernel_ts_ns": 90421200000
  },
  "process": {
    "host_pid": 4268,
    "start_time_ns": 90421100000,
    "uid": 10001,
    "binary": "/usr/bin/worker",
    "parent_exec_id": "proc-init-001"
  },
  "container": {
    "id": "demo-container-id-001",
    "cgroup_id": "cg-001",
    "pod_uid": "demo-pod-uid-001",
    "namespace": "payments-lab",
    "pod": "invoice-worker"
  },
  "outcome": "OBSERVED",
  "attribution": {
    "status": "RESOLVED",
    "method": "cgroup_and_runtime_join"
  }
}
```

Các IDs và timestamps ở trên đều là **synthetic**. Không đặt `pod_uid` bằng hash tự tạo trong hệ thực tế; dùng UID thật lấy từ Kubernetes API có quyền và lưu evidence provenance. `kernel_ts_ns` ở đây là ví dụ monotonic clock của sensor, không phải wall clock chung; converter phải xử lý clock source.

## 5. Hiểu đúng nội dung của một sự kiện runtime

### 5.1. Syscall entry khác syscall completion

Một hook tại entry của `openat()` có thể thấy **ý định thử mở file**, nhưng chưa biết syscall thành công hay trả lỗi `EACCES/ENOENT`. Một hook return hoặc LSM/audit outcome có thể giúp phân biệt, tùy implementation. Nếu detector chỉ có `open_attempt`, thông báo phải là “process attempted to access” chứ không phải “process read secret”. Nếu cần chứng minh data exfiltration, phải có thêm outcome/bytes/flow/backend evidence.

### 5.2. Path resolution có nhiều bẫy

File path có thể là relative path theo CWD/dirfd, symlink, hardlink, mount namespace, overlayfs hoặc các thư mục bị đổi tên. Một event `openat(dirfd, "token.txt")` không cho full host canonical path nếu thiếu resolution context. eBPF sensors có thể instrument VFS/dentry hooks, nhưng output path vẫn có tradeoffs về race, rename, access mode, truncation và permissions. Đừng xây detection cho file nhạy cảm chỉ bằng string contains “secret” rồi tuyên bố mọi access đã được phát hiện.

### 5.3. Process exec không đồng nghĩa command thành công

Exec event cho biết một image process được nạp theo hook semantics. Nó **không chứng minh** lệnh đã hoàn thành, request đã gửi hoặc file đã thay. Có thể kết hợp exec, file, connect, exit, app logs và controls như seccomp/LSM denials. Tên binary có thể bị đổi, PATH khác, hoặc executable nằm dưới overlay mount; hash/digest/inode giúp tăng độ tin cậy nếu sensor hỗ trợ.

### 5.4. Network connect attempt khác mạng đã truyền dữ liệu

`connect()` có thể trả `EINPROGRESS` (nonblocking socket) hoặc thất bại; một số ứng dụng dùng nhiều connection attempts, DNS, proxies, sidecars và connection pooling. `connect_exit=0` vẫn chưa chứng minh TLS handshake hoặc HTTP authorization thành công. Để biết dữ liệu đã ra ngoài, kết hợp **flow counters, network policy logs, egress proxy, DNS/TLS metadata** với privacy controls. eBPF không mặc định giải mã TLS payload.

### 5.5. Kernel timestamp và thời gian thực

Events có thể ghi kernel monotonic timestamp (thường nguồn dạng uptime/boottime) rồi exporter thêm wall-clock observed time. Khi gộp nhiều nodes, cần biết clock source/time sync, event order, exporter latency, queue offsets. Một backend receive timestamp không được coi là thời điểm syscall xảy ra. Trong IR, lưu cả **event_time + ingest_time + node/boot ID + monotonic source** nếu sensor cung cấp.

### 5.6. Dữ liệu nhạy cảm trong argv, env, paths và network metadata

Arguments có thể chứa tokens/passwords; environment variables thường chứa secrets; paths chứa usernames, tenant IDs; network destinations có thể mang business context. Không bật thu `env` toàn cluster để “giàu dữ liệu” mặc định. Dùng **field allowlists, hashing/truncation/redaction có chủ đích, per-tenant access control, retention ngắn phù hợp và audit**. Giữ enough context cho security use case nhưng không biến telemetry thành bản sao bí mật thứ hai.

### 5.7. Kết luận “hành vi bất thường” phải có baseline và context

Một `/bin/sh` là bình thường trong init script, một DNS query tới registry là bình thường ở một số agents, và một process root có thể là node agent được phê duyệt. Detector nên dựa trên **workload identity, phase, expected process tree, image provenance, policy, namespace, service owner, change window và event history**. Không hardcode “mọi shell == compromise”.

## 6. Các use cases quan sát bảo mật container

### 6.1. Phát hiện process execution ngoài hành vi dự kiến

Workload `invoice-api` được thiết kế chạy một process server và không spawn CLI sau startup. eBPF exec events có thể cho biết có process con `/bin/sh` hoặc một binary ngoài allowlist. Đây là **finding để triage**: có thể là debug/healthcheck/migration hợp lệ hoặc dấu hiệu RCE. Kết hợp process parent, Pod UID, image digest, approved deployment revision, admission change và observed argv đã redact; không tự kill Pod vì một shell event.

### 6.2. Process ancestry và thay đổi quyền

Một chuỗi process parent→child bất thường, uid/capability change hoặc unexpected namespace membership có thể giúp phát hiện privilege misuse. Nhưng kernel capabilities thực tế và trường của eBPF sensor khác nhau; phải kiểm **which hook emitted which fields**. Cảnh báo thay đổi `uid=0` không chứng minh process đã thoát container. So sánh process UID ở container/user namespace và host identity, sandbox trust level, PodSpec securityContext.

### 6.3. Truy cập file nhạy cảm

Quan sát attempts tới đường dẫn nhạy cảm do organization định nghĩa (ví dụ mounted credential directory) có thể giúp nhận diện ứng dụng thử truy secrets ngoài nhiệm vụ. **Không tự mount/đọc secrets thật để kích hoạt cảnh báo**. Lab dùng `/tmp/security-lab-public.txt` giả lập; với production, rules cần kernel path semantics, outcome/return code và per-tenant privacy. Một app có quyền đọc mounted secret cũng có thể đọc nó hợp lệ; alert phải xét owner và expected access.

### 6.4. Network egress ngoài allowlist

Một process trong Pod xử lý hóa đơn bất ngờ thử kết nối destination ngoài authorized egress list có thể là misconfiguration hoặc exfiltration attempt. eBPF network hooks giúp thêm process/cgroup context cho flows; CNI/Hubble/NetworkPolicy logs cung cấp policy outcome, DNS/proxy giúp gắn domain/HTTP metadata khi phù hợp. Nếu NetworkPolicy đã chặn connection, kết luận “**attempt blocked**” chứ không phải “**exfiltrated**”.

### 6.5. Điều tra container runtime/host access

Nếu một Pod có hostPath socket hoặc privileged namespace access, eBPF signal có thể hỗ trợ xem process/file/network operations xung quanh thời điểm bất thường. Tuy nhiên **container root không tự thành host root** và một event open socket không đủ chứng minh API admin call thành công. Cần PodSpec, runtime permissions, host audit, container ID/UID, node credentials và IR evidence; không chạy thử host exploit để kiểm.

### 6.6. Kết hợp seccomp/LSM denials và eBPF telemetry

Một số agent/hook có thể quan sát LSM decision points hoặc syscall outcomes; seccomp có log/audit action tùy profile/kernel. Dùng các nguồn này để tìm rule gây lỗi app và attempts bất thường. **BPF tracepoint tự quan sát không thể xác nhận chính nó đã thực thi deny**; cần phân biệt detector action, admission denial, network policy denial và Linux LSM/seccomp enforcement event.

### 6.7. File integrity và persistence signals

Thay đổi files trong container writable layer, mount configuration hoặc executable paths có thể là dấu hiệu bất thường, nhưng không phải mọi write đều độc hại. Quan sát runtime có thể bổ sung **integrity baseline** từ image digest và expected writable directories. eBPF event chỉ cho thấy một phần thao tác filesystem; dùng FIM/IMA/logs/audit/backend evidence nếu cần chứng minh nội dung bị thay đổi hoặc integrity bị vi phạm.

### 6.8. Những câu hỏi eBPF một mình không trả lời

| Câu hỏi | Vì sao eBPF event chưa đủ? | Nguồn bổ sung |
| --- | --- | --- |
| Lỗ hổng CVE cụ thể đã bị khai thác? | Exec/connect patterns không xác nhận exploit chain | App evidence, threat intel, kernel logs, forensics |
| Secret thực sự bị lấy? | File open attempt khác data read/exfil | Access outcome, bytes/flow, vault audit, destination logs |
| HTTP request đã được authorize? | Kernel socket không hiểu business authz | App gateway/API logs, identity policy |
| Một process đã escape container? | Host PID/capabilities cần ngữ cảnh namespaces/LSM | Node runtime/CRI/IR artifacts |
| Một event không xuất hiện nghĩa hành vi không xảy ra? | Hook coverage, drops, agent gaps | Health/loss metrics, alternate telemetry |
| Một Pod clean theo runtime có image không CVE? | Runtime observation không thay inventory | SBOM, Trivy/Grype, CI verification |
| Log có thể được dùng làm bằng chứng pháp lý? | Provenance/tamper/clock/retention chưa xác lập | Signed evidence chain, audit retention, IR process |

## 7. Kiến trúc pipeline quan sát eBPF đáng tin cậy

### 7.1. Chia nhiệm vụ đúng giữa kernel và user space

Trong kernel, chương trình eBPF nên làm công việc **ngắn, giới hạn, an toàn và rẻ**: thu các fields cần thiết, lọc theo cgroup hoặc rule đã được review, cập nhật counters/maps, gửi bounded event records. Không cố đưa toàn bộ correlation theo Kubernetes labels hoặc logic SIEM phức tạp vào BPF program. User-space agent chịu trách nhiệm **đọc buffer, làm giàu Pod/CRI metadata, chuẩn hóa schema, redaction, backpressure, sampling, batching, retries và export**.

### 7.2. Các công đoạn và điểm lỗi

| Công đoạn | Input | Output | Failure mode tiêu biểu |
| --- | --- | --- | --- |
| Hook attachment | Kernel feature/config + approved program | Program active trên node | Attach error, unsupported hook, agent restart |
| Kernel producer | Process/file/network action | BPF map/buffer record | Verifier rejection, filter mismatch, buffer reservation fail |
| Buffer transport | Records in kernel | User-space samples | Ring full, perf lost, consumer lag |
| Identity resolution | PID/cgroup/container/CRI/K8s | Pod UID/namespace/owner | Pod deleted, cache stale, host process, API outage |
| Normalization | Vendor fields/timestamps | Stable event schema | Parser incompatibility, missing/renamed field |
| Privacy controls | Raw event | Redacted/minimized event | Leaked argv/env/path, accidental raw logging |
| Export | Batch/stream | Queue/storage | Network outage, disk full, backpressure, retries |
| Detection | Enriched events + policies | Alert/finding | False positive, missing context, late events |
| Incident response | Alerts + related evidence | Scoped decision | Wrong attribution, stale evidence, lost timeline |

Điều quan trọng: **trạng thái “sensor healthy” phải được chứng minh ở nhiều tầng**, không chỉ DaemonSet Pods `Running`. Kernel program có thể không attach dù Pod chạy; exporter có thể kết nối được nhưng parser drop; detector có thể hoạt động nhưng không nhận fields cần thiết.

### 7.3. Mẫu envelope cho event và health

```json
{
  "schema": "org.example.runtime.envelope/v1",
  "cluster_id": "sandbox-cluster",
  "node": "sandbox-worker-01",
  "sensor_id": "sensor-01",
  "sensor_version": "example-1.0",
  "policy_revision": "rule-set-demo-01",
  "event_id": "evt-002",
  "event_type": "file_open_attempt",
  "event_time": "2026-12-14T05:00:02.100Z",
  "ingest_time": "2026-12-14T05:00:02.180Z",
  "process_exec_id": "proc-002",
  "pod_uid": "demo-pod-uid-001",
  "container_id": "demo-container-id-001",
  "attribution_status": "RESOLVED",
  "outcome": "ATTEMPT_ONLY",
  "redaction": "ARGV_OMITTED"
}
```

Đây là **envelope tự định nghĩa**, không phải field set bắt buộc của mọi agent. Thực tế nên dùng schema versioning, unique event IDs, time source, node boot identity và data classification để downstream không lẫn event nhận lại/retry. `outcome=ATTEMPT_ONLY` chỉ là diễn giải từ loại hook, không tự được kernel gắn nhãn.

### 7.4. Idempotency, ordering và duplicate events

Một exporter có retry `at-least-once` có thể tạo duplicates; một batch thất bại giữa chừng có thể gửi lại. Nếu dùng event `event_id` để deduplicate, ID cần đủ ổn định và unique theo **node/sensor boot/sequence** hoặc cơ chế được product cung cấp. Không suy backend arrival order là process execution order. Correlation windows nên chịu out-of-order và late enrichment; xử lý “process exit đến trước exec” là một trường hợp kiểm thử hợp lệ khi dữ liệu đi qua nhiều queues.

### 7.5. Ring buffer và lost-event accounting

Khi ring buffer không còn chỗ, `reserve` có thể fail; kernel producer không được block/hang node để chờ consumer. Perf buffers thường có các counters/callbacks riêng cho lost events. Cấu hình agent cần đo `events_emitted`, `ring_reserve_failures`, `perf_lost_events`, `userspace_queue_drops`, `export_retries`, `export_drops`, `correlation_unresolved` và latency. Không tổng hợp tất cả thành `lost=0` nếu một tầng không có metric.

### 7.6. Metrics nên có per-node/per-policy dimensions có kiểm soát

Mẫu metric catalog:

| Metric (tên đề xuất) | Ý nghĩa | Hành động nếu bất thường |
| --- | --- | --- |
| `runtime_sensor_programs_expected` | Số chương trình dự kiến được attach | Xác định policy/kernel profile áp dụng |
| `runtime_sensor_programs_attached` | Số chương trình thực tế attach | Tìm error nếu thấp hơn expected |
| `runtime_events_observed_total` | Events được producer/exporter đếm theo scope | Check liveness với known benign workload |
| `runtime_ringbuf_reservation_failed_total` | Buffer reservation failures | Tăng capacity/giảm cardinality/hook load hợp lý |
| `runtime_export_dropped_total` | Events không thể export | Check queue/storage/network/backpressure |
| `runtime_k8s_attribution_unknown_total` | Events chưa map Pod/container | Check CRI/API sync/cache/mapping lag |
| `runtime_export_lag_seconds` | Delay từ event đến sink | SLO alert triage latency |
| `runtime_agent_restart_total` | Agent restarts | Check OOM, privileges, kernel compatibility |
| `runtime_policy_revision_info` | Policy active với node/sensor | Detect drift và canary mismatch |

Các metric names là **đề xuất**, không phải tên chính thức của Tetragon/Falco/Cilium. Label cardinality phải được quản lý: không gắn full Pod UID/PID/filename/socket destination vào mọi Prometheus time series; dùng event logs cho high-cardinality fields.

### 7.7. Mẫu SLO cho runtime security telemetry

SLO cần phân biệt **availability of sensor** với **event completeness**. Ví dụ một tổ chức định nghĩa `95% event delivery < 10s` trên lab test workload và `100% nodes có sensor attach eligible hooks`. Các ngưỡng này phải dựa trên performance benchmark của từng cluster/feature, không phải bảo đảm có sẵn của eBPF. Trong production, ngưỡng thực sự phụ thuộc threat model, audit regulations, data volumes, CNI/runtime và response staffing.

### 7.8. Khi pipeline bị lỗi, tránh silent fail-open trong báo cáo

Nếu sensor không attach, buffer drops > threshold, Pod metadata cache offline hoặc export queue tắc, báo `DEGRADED`/`INCONCLUSIVE` cho phạm vi đó. Một dashboard “0 malicious events” trong lúc sensor chết không phải kết quả sạch. Với use case high-risk, release gates có thể tạm hold workload mới hoặc tăng compensating controls theo runbook; không tự xoá workloads chỉ vì monitoring lỗi nếu chưa có quy trình vận hành duyệt.

## 8. Bảo mật chính eBPF runtime sensor và Kubernetes DaemonSet

### 8.1. Agent cấp node có blast radius lớn

Một DaemonSet eBPF có thể cần quyền tải/attach BPF, đọc kernel trace information, truy cgroup/bpffs, container runtime metadata hoặc API Pod metadata. Trong một số triển khai, agent dùng privileged container và hostPath; trong môi trường khác có thể chạy với tập capabilities hẹp hơn nhờ kernel và toolchain hỗ trợ. **Không có tập capabilities duy nhất đúng cho mọi vendor/kernel/version**. Phải dựa vào vendor docs và thử trên sandbox có hardening.

### 8.2. Capabilities và quyền nạp eBPF

Trên một số Linux kernels hiện đại, các capabilities như `CAP_BPF`, `CAP_PERFMON`, `CAP_NET_ADMIN` được dùng cho nhóm operations khác nhau; trên kernels/daemon setups cũ có thể yêu cầu `CAP_SYS_ADMIN`. Các điều kiện còn phụ thuộc `perf_event_paranoid`, chính sách unprivileged BPF, LSM/lockdown, kernel config và loại program/attach. **Không khuyến nghị “chỉ thêm CAP_BPF là đủ”**: có hooks cần thêm quyền khác, một số kfuncs bị hạn bởi CAP_PERFMON/SYS_ADMIN, và Pod Security Restricted không cho add tùy ý các capabilities này. Nếu agent yêu cầu ngoại lệ, phải đặt trong **namespace/quy trình hạ tầng riêng**.

### 8.3. Những mount cấp node cần review

| Mount/nguồn | Tại sao agent có thể yêu cầu? | Rủi ro |
| --- | --- | --- |
| bpffs /sys/fs/bpf | BPF map/link pinning, introspection | Stale objects/permissions và unintended sharing |
| tracefs/debugfs paths | Tracepoint discovery hoặc debugging | Kernel-level metadata/instrumentation surface |
| cgroup filesystem | Cgroup→container identification | Node process layout/topology exposure |
| `/proc` host | Process metadata hoặc cgroup mapping | Có thể lộ host process/argv/environment |
| CRI/container runtime socket | Container ID/image metadata/namespace mapping | Admin-level runtime API exposure nếu socket rights rộng |
| Kubernetes API token | Pod/Node namespace metadata join | Cluster-wide metadata privacy và RBAC scope |

**Không mount Docker/containerd/CRI socket vào application Pod chỉ để chạy collector**. Một protected node agent có thể cần nó theo sản phẩm; khi đó kiểm exact socket source/mode/permissions/identity. `readOnly: true` trên socket mount **không giới hạn API methods** và không nên được coi là biện pháp bảo vệ đủ.

### 8.4. Kubernetes security policy và ngoại lệ

PSS Restricted/Baseline ngăn nhiều cấu hình host access và capabilities; một số eBPF node agents không đáp ứng các mức đó. Thiết kế theo nguyên tắc:

1. **Application namespaces:** giữ `enforce=restricted` (hoặc baseline được duyệt), cấm privileged/hostPID/hostPath.
2. **Platform agent namespace:** namespace riêng với controls/exception cụ thể, không dùng chung với app teams.
3. **RBAC:** chỉ platform CI/GitOps identity được sửa DaemonSet/BPF policies/Namespace labels/exemptions.
4. **Image trust:** immutable OCI digest, approved signer/provenance/SBOM/scan.
5. **Node scope:** selectors/affinity/tolerations có owner, không để agent tự spread tới mọi node ngoài phạm vi.
6. **Monitoring:** health metrics, changes trong loaded programs/maps, policy revisions, export activity và anomaly alerts.
7. **Lifecycle:** exception ID, expiry, re-review sau upgrade, rollback/uninstall plan và clean up pinned objects.

### 8.5. Mẫu bảng đánh giá ngoại lệ, không phải DaemonSet áp được ngay

```yaml
# SECURITY REVIEW CONTRACT - không phải Kubernetes manifest.
exception_id: RUNTIME-EBPF-AGENT-001
namespace: platform-runtime-observability
controller: daemonset/approved-ebpf-agent
owner: platform-security
approved_image_digest: REPLACE_WITH_SIGNED_DIGEST
kernel_versions_tested: NOT_VERIFIED
cgroup_mode_tested: NOT_VERIFIED
required_bpf_hooks:
  - process_exec
  - process_exit
required_capabilities: TO_BE_VALIDATED_WITH_VENDOR
host_mounts: TO_BE_REVIEWED
cri_socket_access: NOT_APPROVED
kubernetes_rbac: READ_ONLY_MINIMUM
node_pool: APPROVED_LINUX_NODES
exporter_destination: APPROVED_TLS_ENDPOINT
privacy_redaction_policy: REQUIRED
loss_and_health_metrics: REQUIRED
psa_exception_owner: platform-security
approver: NOT_ASSIGNED
expires_at: REPLACE_WITH_APPROVED_DATE
validation_status: NOT_RUN
```

Không thay `NOT_VERIFIED` bằng `PASS` chỉ vì agent Pod là `Running`. Đối với nhiều tenants, agent có thể nhìn thấy metadata từ các Pods khác nhau; query permissions và tenant-specific sinks phải được quản lý chặt.

### 8.6. Kernel verifier không thay vận hành bảo mật

Verifier hạn chương trình không hợp lệ theo hiểu biết của kernel, nhưng **không xác thực source code signer hay business policy**. Một eBPF program hợp lệ về bộ nhớ vẫn có thể thu nhầm dữ liệu nhạy cảm hoặc gây overhead cao. Không nạp arbitrary BPF objects từ pull requests không tin cậy; nếu CI cần test loader, chạy **isolated kernel VM/sandbox với quyền được giao**, không trên workstation/cluster production.

### 8.7. Đặc quyền xuất phát từ nhu cầu quan sát chứ không được lan sang app Pods

Tránh mẫu thiết kế “mỗi application Pod thêm CAP_BPF/privileged và tự attach kprobe”. Nó nhân đôi quyền kernel exposure trên mọi workload. Ưu tiên **một số node-level trusted collectors** quản lý tập trung, cho app chỉ cung cấp logs/metadata với quyền tối thiểu. Một số products có mode không đặc quyền/sidecar tùy tính năng, nhưng phải xác thực capabilities và limitations thay vì assume.

## 9. Độ tin cậy, hiệu năng và giới hạn quan sát

### 9.1. Overhead đến từ hook frequency, logic và export

Một kprobe trên hot function gọi hàng triệu lần/giây sẽ có chi phí khác nhiều so với tracepoint process exec hiếm hơn. Các yếu tố: BPF program complexity, map lookups, ring buffer contention, captured payload size, symbol/path resolution, user-space enrichment, K8s API watch, serialization, queue I/O và remote export. Không có con số “eBPF luôn < 1% CPU” đúng cho mọi sensor/hook/workload.

### 9.2. Kế hoạch benchmark có control và trước/sau

Khi được platform phê duyệt trên **sandbox node pool**, so sánh cùng workload/traffic profile:

- Baseline không sensor và canary sensor enabled, cùng node/kernel/CRI/config.
- Application latency p50/p95/p99, CPU/memory, scheduler latency, system CPU, disk I/O.
- Event rate, dropped/lost, exporter lag, cache miss, ring occupancy.
- Pod startup/restart, kubelet/CRI health, CNI/CSI behavior và node pressure.
- Policy/hook versions; bật một nhóm hooks mỗi lần khi isolate overhead.

Ghi **expected vs observed**, thời lượng/cỡ mẫu và biến nhiễu. Một thử nghiệm 10 requests không thể chứng minh overhead ổn định dưới peak traffic.

### 9.3. Sampling và in-kernel filtering làm giảm chi phí nhưng tạo blind spots

Lọc events theo namespace/cgroup/process hoặc lấy mẫu theo tần suất giúp hạn volume. Tuy nhiên nếu filter update trễ, Pods ngắn sống hoặc attack đi qua process khác, detector có thể bỏ lỡ. Tách **security-critical detections cần completeness cao** khỏi metrics thống kê có thể sample. Ghi rõ `sample_rate`, policy revision, excluded workloads, unknown attribution và loss counters trên báo cáo.

### 9.4. Metadata cache và high-cardinality risks

Một cluster có nhiều ephemeral Jobs/Pods thay liên tục sẽ gây cache churn. Nếu cache theo Pod name mà không theo UID, có thể gán nhầm events; nếu dùng container ID nhưng truncate ID quá ngắn, có collision. Nếu export per PID/path labels lên Prometheus, cardinality có thể tăng không kiểm soát. Giải pháp: **stable IDs, TTL/historical joins, LRU with metrics, scoped event storage và aggregated metrics**.

### 9.5. Kernel / distro / OS giới hạn coverage

eBPF ở đây chủ yếu bàn về **Linux container workloads**. Windows containers không có cùng Linux eBPF tracepoint/cgroup model; Linux nodes cũng khác theo kernel version/backports, BTF, CONFIG_BPF, BPF LSM, lockdown, CNI/CRI và sandboxed runtimes. Một chương trình chạy trên Ubuntu kernel A chưa chắc hoạt động trên Amazon Linux/RHEL kernel B dù số version giống/khác; dùng **feature probes + compatibility matrix** thay vì suy từ version string.

### 9.6. Sandboxed runtimes và virtualization

Với gVisor/Kata/VM-based isolation, host kernel có thể thấy ít chi tiết guest process/syscalls hơn, hoặc chỉ thấy hypervisor/runtime interfaces. eBPF sensor trong host có thể không nhìn được toàn bộ process của guest; sensor trong guest lại có trust/cost tradeoff riêng. Không báo coverage PASS cho sandboxed workloads nếu sensor không được kiểm trong runtime mode đó. Kiểm telemetry cho cả **host side và guest side** khi threat model yêu cầu.

### 9.7. Agent bị compromise và tamper resistance

Nếu attacker có quyền node/kernel cao, họ có thể tác động exporter, disable agent, sửa maps/links nếu được phép hoặc cắt network sink. eBPF **không phải bằng chứng bất biến tự động**. Hỗ trợ bằng immutable/signed releases, restricted RBAC, remote append-only evidence retention, heartbeats, node attestation nếu có, alert khi sensor mất và alternate telemetry như API audit/kubelet/cloud logs.

### 9.8. Không thể “quan sát mọi thứ”

Blind spots thường gặp: thiếu hook, event lost, kernel/user-space probes không attach, rate limit, high churn, namespace mapping race, traffic TLS, out-of-band device access, kernel bypass data path, runtime mới, host compromise hoặc coverage bị tắt trong rollout. Luôn công bố **scope/limitations**. “Không có sự kiện độc hại” chỉ có nghĩa **trong phạm vi hooks/period/quality đã kiểm, không quan sát được rule match**.

## 10. Thiết kế detection rules dựa trên hành vi

### 10.1. Xác định baseline theo workload trước khi bật cảnh báo

Ví dụ giả lập: container `invoice-api` chỉ chạy binary `/usr/local/bin/invoice-api`, ghi tạm vào `/tmp` và kết nối database cũng như audit gateway đã được phê duyệt. Khác với Pod CI runner dùng shell, việc invoice API spawn shell ở **steady-state** có thể đáng nghi. Nhưng baseline còn phụ thuộc healthchecks, migrations, scheduled backups, debug approvals và release version. Không dùng chung một allowlist cho mọi container trong cluster.

### 10.2. Rule là phát hiện bất thường, không phải kết luận xâm nhập

```yaml
# PSEUDO POLICY - tự định nghĩa; KHÔNG phải Falco/Tetragon/Cilium CRD.
rule_id: RUNTIME-EXEC-INVOICE-001
scope:
  cluster: sandbox-cluster
  kubernetes_namespace: payments-lab
  workload: invoice-api
  phase: steady_state
signal:
  event_type: process_exec
  binary_not_in_allowlist:
    - /usr/local/bin/invoice-api
conditions:
  require_attribution: RESOLVED
  require_known_running_container: true
  suppress_during_approved_debug_window: true
response:
  severity: REVIEW
  action: ALERT_ONLY
  include_evidence:
    - event_id
    - event_time
    - node
    - pod_uid
    - container_id
    - process_exec_id
    - binary
    - policy_revision
owner: team-payments
```

Không dùng pseudo rule này để cài chính sách production. Trong detector thực, fields/types phải theo schema sản phẩm và có regression tests. Một event `attribution=UNKNOWN` cần luồng review riêng; không được silently drop vì không match tenant. `ALERT_ONLY` không kill process hoặc quarantine Pod.

### 10.3. Phân biệt tín hiệu và enforcement

| Signal được thấy | Có thể nói | Không nên nói |
| --- | --- | --- |
| Unexpected exec | Process bất thường quan sát trong Pod X | RCE đã xác nhận |
| File open attempt | Process thử mở đường dẫn Y | Secret Y đã bị đọc hoặc xuất |
| Connect attempt IP lạ | Có nỗ lực tạo kết nối ngoài allowlist | Dữ liệu đã rời cluster |
| NetworkPolicy deny record | CNI đã chặn flow tương ứng theo record | Không có đường egress nào khác |
| BPF LSM denial with return result | Operation bị deny tại hook đang theo dõi | Toàn hệ thống được bảo vệ hoàn hảo |
| Exec + exit | Process start/exit với status đã thu | Process không có tác động trước exit |

### 10.4. Correlation rules với nhiều tín hiệu

Severity có thể tăng nếu cùng một process/cgroup/Pod UID có **unexpected exec + sensitive file access attempt + unapproved network connect** trong một cửa sổ thời gian. Không gộp từ hai containers chỉ vì chúng cùng label app. Join bằng **node + Pod UID + container ID + process exec identity + timestamps** và ghi tình trạng data missing. Một detector không quan sát được network hook không thể kết luận process không gọi mạng.

### 10.5. Risk scoring và owner context

Severity tăng nếu Pod có privileged/hostPath, cloud IAM rộng, dữ liệu regulated, image provenance không đạt hoặc node dùng chung tenants. Severity có thể giảm nếu hoạt động diễn ra trong approved maintenance/debug window với TTL, signed image và owner. **Exception không phải bộ lọc vĩnh viễn**; phải có approver, expiry và audit.

### 10.6. Vòng đời detection engineering

1. Viết threat hypothesis cụ thể và expected workload behavior.
2. Chọn event type/hook **có đủ dữ liệu để kiểm** hypothesis.
3. Kiểm kernel/agent support, attribution, privacy, event volume và loss budget.
4. Viết positive/negative fixtures với expected decisions.
5. Chạy canary trên sandbox, benchmark overhead/false positives.
6. Bật alert-only trước, tinh chỉnh baseline với app/security owners.
7. Kết nối IR runbook, suppression có expiry, monitoring health/loss.
8. Re-test khi image, Pod template, runtime, agent hoặc policy đổi.

### 10.7. Không tự động chặn dựa trên một event mơ hồ

Kill process hoặc quarantine Pod sai có thể gây outage. Nếu chọn prevention, phải tách **observation rules** và **enforcement rules** với version/approval riêng, có rollback và SRE on-call. Các lab trong bài này **chỉ sinh finding trong dữ liệu giả**, không nạp BPF hay can thiệp kernel.

## 11. Pseudocode: từ tracepoint exec tới ring buffer

### 11.1. Mục đích và an toàn

Đoạn dưới là **C-like pseudocode**, không phải chương trình libbpf hoàn chỉnh và **không thể copy để compile/load**. Code thật cần headers, BTF, đúng tracepoint struct và helpers/kernel compatibility, map layout, verifier/loader, privileges và tests trong sandbox. Không nạp BPF chương trình của bài lên cluster.

```c
// PSEUDOCODE ONLY: not compilable code.
struct exec_event {
    u64 timestamp_ns;
    u64 cgroup_id;
    u32 host_tgid;
    char comm[16];
};

map events = BPF_RINGBUF(power_of_two_bytes);

on_tracepoint("sched:sched_process_exec") {
    event = ringbuf_reserve(events, sizeof(exec_event));
    if (event == NULL) {
        counters.ringbuf_reservation_failures += 1;
        return;
    }
    event.timestamp_ns = monotonic_kernel_clock();
    event.cgroup_id = current_cgroup_id_if_supported();
    event.host_tgid = current_thread_group_id();
    event.comm = bounded_current_comm();
    ringbuf_submit(event);
}
```

Các hàm `monotonic_kernel_clock`, `ringbuf_reserve` và tên cấu trúc ở trên là ký hiệu học tập, **không phải exact BPF helper API**. Ví dụ cố ý không thu argv/environment nhằm giảm rủi ro dữ liệu nhạy cảm.

### 11.2. User-space consumer làm gì?

```text
for each received event:
  validate record length, event type, schema and source clock
  find historical cgroup/container mapping valid at event_time
  resolve Pod UID, namespace, node, workload and image identity
  if unresolved: keep UNKNOWN attribution; never assume "default" namespace
  normalize event with stable process identity and policy revision
  redact/suppress sensitive argv, paths, identifiers as approved
  deduplicate/mark retries; measure event lag, gaps, buffer drops
  export via authenticated TLS sink with bounded queue and retry policy
  alert only after detector rule/context checks, never blindly block
```

### 11.3. Counter cho reservation failure

`bpf_ringbuf_reserve()` có thể thất bại nếu không đủ chỗ; kernel producer không được block/hang node chờ exporter. Counter map có thể đo failure nếu chương trình thiết kế đúng, và agent user space đọc nó. Nhưng counter cũng có thể mất tác dụng nếu agent chết hoặc hook không attach: cần **independent heartbeat/health checks**.

### 11.4. Vì sao không lấy Kubernetes namespace ngay trong hook?

Kubernetes API namespace là metadata **control plane/user space**, không phải field kernel sẵn ở mọi hook. eBPF chỉ thu identifiers/context được phép; user-space agent join bằng CRI/K8s informer cache. Một eBPF program không phải HTTP API client có thể truy Kubernetes API tùy ý.

### 11.5. Kết quả quan sát phải đi kèm attach coverage

Nếu tracepoint không được attach hoặc kernel không hỗ trợ, `0 exec events` không chứng minh process không chạy. Báo cáo gồm `hooks_requested`, `hooks_attached`, `kernel_version`, `sensor_version`, `event_count`, `buffer_drop_count`, `pod_mapping_coverage` và timestamp.

## 12. Lab A — phân tích eBPF events giả lập, hoàn toàn offline

### 12.1. Mục tiêu và điều kiện

Thực hành **không cần Kubernetes, root, CAP_BPF hoặc eBPF agent**. Người học nhận events JSON Lines tổng hợp từ một sensor giả định và thực hiện:

- Tìm process exec ngoài allowlist của `invoice-api`.
- Loại false positive đến từ debug job có phê duyệt.
- Nhận diện `UNKNOWN` attribution mà không quy nhầm tenant.
- Phân biệt network connect bị chặn với data exfiltration.
- Tổng hợp counts và đánh giá giới hạn của event sample.

Tất cả Pod UID, IDs, filenames, IP và timestamps bên dưới đều là **dữ liệu synthetic, không trích cluster thật**. IP `198.51.100.42` và `192.0.2.10` thuộc các dải TEST-NET dành cho tài liệu. Dùng `jq` đã cài trên máy học tập nếu muốn thực chạy.

### 12.2. Dataset JSONL giả lập

Lưu đúng sáu dòng sau vào file `events-lab.jsonl` **trên máy cá nhân/sandbox được phép**. Các fields là **schema chuẩn hóa tự định nghĩa**, không phải raw Tetragon/Falco/Tracee events. Worker tạo bài học này không thực thi command hoặc tạo file lab ngoài Markdown được giao.

```jsonl
{"event_id":"evt-101","type":"process_exec","time":"2026-12-14T05:00:00Z","node":"sandbox-node-1","namespace":"payments-lab","pod_uid":"pod-demo-1","container_id":"ctr-demo-1","workload":"invoice-api","process_exec_id":"p-101","binary":"/usr/local/bin/invoice-api","attribution_status":"RESOLVED","approved_debug":false}
{"event_id":"evt-102","type":"process_exec","time":"2026-12-14T05:01:00Z","node":"sandbox-node-1","namespace":"payments-lab","pod_uid":"pod-demo-1","container_id":"ctr-demo-1","workload":"invoice-api","process_exec_id":"p-102","binary":"/bin/sh","attribution_status":"RESOLVED","approved_debug":false}
{"event_id":"evt-103","type":"process_exec","time":"2026-12-14T05:01:10Z","node":"sandbox-node-1","namespace":"payments-lab","pod_uid":"pod-demo-2","container_id":"ctr-demo-2","workload":"approved-debug-job","process_exec_id":"p-103","binary":"/bin/sh","attribution_status":"RESOLVED","approved_debug":true}
{"event_id":"evt-104","type":"process_exec","time":"2026-12-14T05:01:20Z","node":"sandbox-node-1","namespace":null,"pod_uid":null,"container_id":null,"workload":null,"process_exec_id":"p-104","binary":"/bin/sh","attribution_status":"UNKNOWN","approved_debug":false}
{"event_id":"evt-105","type":"network_connect","time":"2026-12-14T05:01:21Z","node":"sandbox-node-1","namespace":"payments-lab","pod_uid":"pod-demo-1","container_id":"ctr-demo-1","workload":"invoice-api","process_exec_id":"p-102","dest_ip":"198.51.100.42","dest_port":443,"outcome":"BLOCKED","attribution_status":"RESOLVED"}
{"event_id":"evt-106","type":"network_connect","time":"2026-12-14T05:01:22Z","node":"sandbox-node-1","namespace":"payments-lab","pod_uid":"pod-demo-1","container_id":"ctr-demo-1","workload":"invoice-api","process_exec_id":"p-101","dest_ip":"192.0.2.10","dest_port":5432,"outcome":"OBSERVED_ATTEMPT","attribution_status":"RESOLVED"}
```

`BLOCKED` là outcome **do fixture cung cấp**, không phải tự suy được từ mọi `connect` tracepoint. Trên hệ thật, phải biết nguồn outcome như CNI deny record, LSM return hoặc syscall return được sensor xác nhận. Destination IPs không phải backend thật.

### 12.3. Bài 1 — tìm process exec bất thường trong workload đích

```bash
# LOCAL, chỉ đọc file JSONL synthetic được cung cấp trong bài.
jq -cr '
  select(.type == "process_exec")
  | select(.namespace == "payments-lab" and .workload == "invoice-api")
  | select(.attribution_status == "RESOLVED")
  | select(.binary != "/usr/local/bin/invoice-api")
  | {event_id, pod_uid, container_id, binary, time}
' ./events-lab.jsonl
```

**Expected:** một finding cho `evt-102`, binary `/bin/sh`, Pod `pod-demo-1`. Không match `evt-103` vì nó là debug job đã phê duyệt; không hủy bỏ `evt-104` vì thiếu Pod mapping. Quy tắc này đánh dấu bất thường, **không chứng minh RCE**.

### 12.4. Bài 2 — thống kê đầy đủ dataset

```bash
jq -s '{
  total_events: length,
  process_exec_events: ([.[] | select(.type == "process_exec")] | length),
  network_connect_events: ([.[] | select(.type == "network_connect")] | length),
  unresolved_attribution: ([.[] | select(.attribution_status != "RESOLVED")] | length),
  blocked_connects: ([.[] | select(.type == "network_connect" and .outcome == "BLOCKED")] | length)
}' ./events-lab.jsonl
```

**Expected:** `total_events=6`, `process_exec_events=4`, `network_connect_events=2`, `unresolved_attribution=1`, `blocked_connects=1`. Đây là **đếm records trong một file**, không đo sensor completeness hoặc kernel event loss thật. Fixture không có dropped-event metric, nên `sensor_loss=NOT_VERIFIED`.

### 12.5. Bài 3 — phân biệt blocked với attempt

```bash
jq -cr '
  select(.type == "network_connect")
  | {
      event_id,
      workload,
      process_exec_id,
      destination: (.dest_ip + ":" + (.dest_port | tostring)),
      outcome,
      interpretation: (
        if .outcome == "BLOCKED"
        then "blocked attempt per synthetic data"
        else "connect attempt only; completion unknown"
        end
      )
    }
' ./events-lab.jsonl
```

**Expected:** `evt-105` là **blocked attempt**, `evt-106` là **observed connect attempt** chưa rõ có thành công hay không. Không kết luận đã truyền dữ liệu hay truy database thành công chỉ từ các field đó.

### 12.6. Bài 4 — xử lý unknown attribution

Lấy `evt-104` riêng ra:

```bash
jq -cr '
  select(.attribution_status != "RESOLVED")
  | {event_id, node, process_exec_id, binary, attribution_status}
' ./events-lab.jsonl
```

**Expected:** `evt-104` nằm trong queue `UNKNOWN_ATTRIBUTION_REVIEW`. Không gán nó cho `default` hoặc `payments-lab` chỉ vì hai events gần thời gian; dùng CRI/cgroup/historical mapping nếu có. Nó cũng có thể là host process, nhưng **chưa có evidence xác nhận**.

### 12.7. Bài 5 — giả sử mất event, nên kết luận ra sao?

Nếu event `evt-102` biến mất trong lúc health metrics báo `ringbuf_reservation_failures > 0`, kết luận đúng không phải “invoice-api không spawn shell”. Đó là **`INCONCLUSIVE_FOR_EXEC_COVERAGE`** và cần xét buffer drops, collector lag, alternate telemetry. Một detector chạy bình thường cũng chỉ biết **những events sensor đã quan sát được** trong scope.

### 12.8. Bảng kiểm thử Lab A

| ID | Input | Expected | Sai lầm phải tránh |
| --- | --- | --- | --- |
| LAB-A-01 | Invoice baseline exec | Không alert `evt-101` | “Image không CVE” |
| LAB-A-02 | Invoice shell exec | Alert-only `evt-102` | “RCE chắc chắn” |
| LAB-A-03 | Approved debug job | Không match invoice-app rule | “Mọi debug đều an toàn” |
| LAB-A-04 | Unknown mapping | Flag `evt-104` unresolved | Gán bừa cho team Payments |
| LAB-A-05 | Blocked connect | Báo blocked attempt `evt-105` | “Exfiltration thành công” |
| LAB-A-06 | Connect attempt | Báo attempt `evt-106` | “Kết nối DB thành công” |
| LAB-A-07 | Six synthetic records | 4 exec / 2 network / 1 unresolved / 1 blocked | “Sensor loss=0” |

### 12.9. Worksheet Lab A

```yaml
exercise_id: EBPF-RUNTIME-LAB-A
data_origin: SYNTHETIC_JSONL
expected_records: 6
observed_records: NOT_RUN
unexpected_invoice_exec: NOT_RUN
approved_debug_filtered: NOT_RUN
unresolved_attribution_separated: NOT_RUN
network_outcome_classified: NOT_RUN
sensor_drop_metrics: NOT_AVAILABLE
runtime_evidence_completeness: INCONCLUSIVE
result: NOT_RUN
```

Chỉ đổi `NOT_RUN` thành `PASS` sau khi học viên chạy các lệnh trên **dữ liệu tổng hợp** và ghi output tương ứng. Không dùng production event logs trong bài nộp vì có thể chứa identifiers/PII/secrets.

## 13. Lab B — kiểm tra phạm vi eBPF sensor qua Kubernetes API ở chế độ chỉ đọc

### 13.1. Mục tiêu và điều kiện

Lab này giúp người học **kiểm tra metadata triển khai agent**, không nạp BPF, không tạo privileged Pod, không truy runtime sockets. Chỉ thực hiện trên cluster/sandbox do platform owner xác nhận, với namespace agent và application đã được cấp phép audit. Không mặc định agent nằm ở `kube-system`; môi trường có thể triển khai Tetragon/Tracee/Falco/eBPF exporter hoặc không có sensor.

Thông tin cần thu: cluster context, sensor DaemonSet, image digest/pull policy, PodSpec privileges/host mounts, node selector, ServiceAccount/RBAC scope và agent health evidence. **Pod/DaemonSet Running chưa đủ**; hook attach và event delivery cần nguồn evidence khác.

### 13.2. Preflight quyền và phạm vi

```bash
# READ-ONLY. Thay <approved-agent-namespace> bằng namespace
# do security/platform owner cung cấp; không tự dò toàn cluster.
kubectl config current-context
kubectl -n <approved-agent-namespace> auth can-i get daemonsets
kubectl -n <approved-agent-namespace> auth can-i get pods
kubectl -n <approved-app-namespace> auth can-i get pods
```

Nếu `can-i` trả `no`, không chạy dưới cluster-admin của người khác hoặc xin quyền đọc Secrets. Ghi `NOT_AUTHORIZED` và nhờ auditor hợp lệ. Quyền `get pods/log` khác quyền `get pods`; không mặc định có thể đọc telemetry raw logs.

### 13.3. Xem những PodSpec fields liên quan eBPF agent

```bash
# Chỉ trên namespace agent đã được phê duyệt.
kubectl -n <approved-agent-namespace> get daemonsets -o json \
  | jq '[.items[] | {
      name: .metadata.name,
      namespace: .metadata.namespace,
      desired: .status.desiredNumberScheduled,
      ready: .status.numberReady,
      serviceAccount: .spec.template.spec.serviceAccountName,
      hostPID: .spec.template.spec.hostPID,
      hostIPC: .spec.template.spec.hostIPC,
      hostNetwork: .spec.template.spec.hostNetwork,
      nodeSelector: .spec.template.spec.nodeSelector,
      containers: [.spec.template.spec.containers[] |
        {name,image,securityContext}],
      hostPathVolumes: [(.spec.template.spec.volumes // [])[] |
        select(has("hostPath")) |
        {name, type: .hostPath.type}]
    }]'
```

Ví dụ query chỉ lấy metadata không tiết lộ source path chi tiết; tuy vậy image names/namespace/ServiceAccount cũng có thể nhạy cảm, lưu kết quả trong restricted audit store. **Không coi `numberReady=desired` là proof programs attached**; cần sensor/loader health metrics và hook inventory theo product.

### 13.4. So khớp node coverage qua Pod metadata

```bash
# Chỉ nếu auditor được cấp quyền đọc app Pods trong namespace demo.
kubectl -n <approved-app-namespace> get pods -o json \
  | jq '[.items[] | {
      name: .metadata.name,
      pod_uid: .metadata.uid,
      node: .spec.nodeName,
      phase: .status.phase,
      imageIDs: [.status.containerStatuses[]? |
        {name, imageID, containerID, ready}]
    }]'
```

Nếu có quyền trên agent Pods, auditor có thể so agent `spec.nodeName` với node của workloads theo scope được giao. Nếu app Pod ở node không có agent, báo **coverage gap**; nếu agent có mặt nhưng chưa attach hooks, vẫn là gap. Không suy từ một DaemonSet nằm trên node A rằng nó quan sát mọi Pods trên node B. Một số runtime sandbox/Windows nodes có coverage khác cần profile riêng.

### 13.5. Cách xác minh mà không cần xem raw secrets/logs

Yêu cầu platform cung cấp **sanitized health snapshot** theo node: agent version, expected/attached hook counts, export latency, buffer drops, mapping cache status, enabled event types, policy revision và last heartbeat. Không đọc raw ProcessArgs/env hoặc unrestricted event logs trên cluster đa tenant chỉ để chứng minh sensor đã cài.

### 13.6. Kết quả dự kiến và giới hạn

| Test ID | Điều kiện đầu vào | Expected | Không được kết luận |
| --- | --- | --- | --- |
| LAB-B-01 | Đúng namespace + auditor được phép | Lấy được DaemonSet metadata | Agent đã attach mọi hook |
| LAB-B-02 | DaemonSet desired == ready | Controller Pod availability OK | Mọi runtime events đã được thu |
| LAB-B-03 | Pod apps và agent cùng node được kiểm | Có thể kiểm coverage node | Process attribution đúng 100% |
| LAB-B-04 | Được cấp health snapshot | Ghi attached hooks, drops/lag | “Không có event” nghĩa không có hành vi |
| LAB-B-05 | Agent không triển khai | NOT_INSTALLED/NOT_APPLICABLE theo policy | Container security đã đầy đủ |
| LAB-B-06 | Không đủ RBAC audit | INCONCLUSIVE | DaemonSet không tồn tại |

### 13.7. Worksheet Lab B

```yaml
exercise_id: EBPF-RUNTIME-LAB-B
cluster_context: NOT_VERIFIED
approved_agent_namespace: NOT_PROVIDED
approved_app_namespace: NOT_PROVIDED
agent_product_and_version: NOT_VERIFIED
agent_daemonset_metadata: NOT_READ
node_coverage: NOT_VERIFIED
expected_hooks: NOT_COLLECTED
attached_hooks: NOT_COLLECTED
event_stream_health: NOT_VERIFIED
buffer_drops: NOT_COLLECTED
export_lag: NOT_COLLECTED
pod_attribution_coverage: NOT_COLLECTED
privacy_review: NOT_RUN
decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_APPROVED_AUDIT_REPORT
```

Không kết luận PASS chỉ dựa trên câu lệnh `kubectl get ds` trả về. Nếu một trường chưa đo được, ghi rõ `NOT_COLLECTED` và ảnh hưởng đến confidence.

## 14. Lab C — kiểm chứng event schema và detection với sensor đã được vận hành

### 14.1. Chỉ tiếp tục nếu nền tảng có collector được phê duyệt

Lab C **tùy chọn**, dành cho đội platform/security đã có eBPF sensor được triển khai và có luồng **sanitized event export** riêng cho training. Không cài sensor, không chạy `bpftrace`/`bpftool prog load`, không bật capabilities hoặc sửa tracing policy trên production. Agent logs/raw gRPC streams có thể chứa argv, paths, Pod labels và data của nhiều tenants; chỉ lấy **mẫu đã được owner loại nhạy cảm và lọc phạm vi**.

### 14.2. Sản phẩm chỉ là một implementation, không phải eBPF chuẩn

Ví dụ Tetragon có các events như `process_exec`/`process_exit` với fields process binary, UID, parent, Pod metadata và node name; còn tracing policies có thể thêm kprobe/tracepoint/LSM hooks tùy version. **Đây là schema/capabilities của Tetragon**, không phải output mặc định của mọi eBPF agent. Falco có event/rule model khác, Tracee khác, Cilium/Hubble ưu tiên network flows; không nối dữ liệu bằng cách giả các sản phẩm có cùng JSON schema.

### 14.3. Đọc schema trước khi xây parser

Platform owner chọn **một sample versioned và đã redact**. Parser phải kiểm:

- Event type có được hỗ trợ? Field `process_exec.process.binary` hay field khác theo version?
- Timestamp thuộc loại nào? Có node/cluster identity không?
- Pod UID/container identity có sẵn hay chỉ name/labels? Mapping unresolved phải có state riêng.
- Có argv/env không? Chúng đã được redact theo policy chưa?
- Có lost-event counters/health metrics riêng không?
- Event `exec` là start, `exit` là end, hay policy-triggered event? Có action/outcome đi kèm không?

Đừng chạy `jq '.process_exec.process.binary'` rồi bỏ qua các records bị `null`; cần lọc event type trước, thống kê missing required fields, unknown event types và validation errors.

### 14.4. Ví dụ parser cho **mẫu đã được chuẩn hóa** trong Lab A

```bash
# LOCAL trên synthetic event JSONL, không dùng production logs.
jq -cr '
  select(.type == "process_exec")
  | {event_id, namespace, pod_uid, container_id, binary, attribution_status}
' ./events-lab.jsonl
```

Đây không phải parser Tetragon. Để dùng dữ liệu product thật, cần adapter chuyển raw schema sang envelope của tổ chức, unit tests, privacy controls và version pinning trước khi chạy detection.

### 14.5. Evidence tối thiểu từ sensor có sẵn

| Evidence | Yêu cầu |
| --- | --- |
| Sensor identity | Product/version, image digest, node/cluster owner |
| Hook coverage | List expected và attached hooks theo kernel/node |
| Record schema | Product/schema version, event type và required fields |
| Data integrity | Event ID/source timestamp, collector/exporter identity |
| Attribution | Pod UID/container ID, mapping method, unknown rate |
| Loss and latency | Ring/perf loss, exporter lag/drops, backpressure |
| Privacy | Redaction fields, tenant scope, retention/access audit |
| Detection test | Positive benign event, negative noise case, expected result |
| Decision | PASS/FAIL/INCONCLUSIVE theo controls, không chỉ counts |

### 14.6. Không cố tạo “sự kiện độc hại” để test

Một số hướng dẫn demo trên Internet cho chạy privileged Pod, mount host paths hoặc gửi command bất thường để tạo alert. **Không thực hiện chúng trong module này**. Để kiểm parsing/rules, dùng synthetic events; để kiểm end-to-end ở sandbox, dùng một **benign process** do lab owner phê duyệt (ví dụ lệnh `/bin/true` trong Pod lab không privileged), nhưng chỉ khi quyền `pods/exec` được cấp và instrumentation không làm gián đoạn hệ thống. Nếu không có môi trường phù hợp, dừng ở offline tests và ghi `NOT_RUN`.

### 14.7. Đánh giá kết quả

Một sensor trả event cho benign command chỉ chứng minh **một đường quan sát** hoạt động tại thời điểm đó; không chứng minh mọi file/network/syscall hooks đều có coverage. Nếu event không xuất hiện, trước hết kiểm hook attached, process identity, filters, permissions, ring drops và exporter backlog. Ghi `INCONCLUSIVE` nếu nguồn lỗi/thiếu chứ không tự tuyên bố event không xảy ra.

### 14.8. Worksheet Lab C

```yaml
exercise_id: EBPF-RUNTIME-LAB-C
mode: OPTIONAL_APPROVED_EXISTING_SENSOR
source_data: SANITIZED_EXPORT_ONLY
product_name: NOT_VERIFIED
product_version: NOT_VERIFIED
source_event_schema_version: NOT_VERIFIED
sensor_hook_coverage: NOT_VERIFIED
benign_positive_event: NOT_RUN
negative_event: NOT_RUN
fields_redacted: NOT_VERIFIED
lost_event_metrics: NOT_COLLECTED
pod_attribution_accuracy: NOT_MEASURED
result: INCONCLUSIVE
evidence_reference: REPLACE_WITH_APPROVED_TRAINING_EXPORT
```

## 15. Case study — một process bất thường trong dịch vụ hóa đơn

### 15.1. Kịch bản giả lập

Một cluster sandbox có Pod `invoice-api` thuộc namespace `payments-lab`, chạy image release đã ký và được admission chấp nhận. Service dự kiến chỉ xử lý HTTP, ghi temp files và gọi API database/audit được duyệt. Trong một khoảng phút, hệ thống nhận các sự kiện **synthetic**: ứng dụng tạo process shell ngoài baseline, process đó thử mở một tệp chưa được cấp nhiệm vụ, rồi thử kết nối địa chỉ ngoài allowlist. Network policy cho biết kết nối **bị chặn**. Trong thời gian đó, collector cũng báo ring buffer drop khác 0.

**Chúng ta cần đánh giá**, không kết luận mặc định rằng attacker đã RCE hoặc data exfiltration. Cần xem release change, debug/maintenance tickets, process ancestry, result of file open, network policy outcome, telemetry coverage và host risk.

### 15.2. Timeline giả lập

| Mốc UTC | Event | ID và ngữ cảnh | Ý nghĩa có thể nói |
| --- | --- | --- | --- |
| 05:00:00 | Application baseline process exec | `evt-101`, `pod-demo-1`, `p-101` | Workload process đã được quan sát |
| 05:01:00 | Unexpected shell exec | `evt-102`, `pod-demo-1`, `p-102` | Cần triage vì ngoài baseline |
| 05:01:04 | File open attempt | `evt-file-001`, `p-102`, path lab giả | Chưa biết syscall thành công |
| 05:01:21 | External connect blocked | `evt-105`, `p-102` | Attempt bị chặn theo synthetic data |
| 05:02:00 | Sensor reports drop > 0 | `health-demo-001` | Cửa sổ thiếu quan sát; không cam đoan completeness |

`evt-file-001` và `health-demo-001` là sự kiện minh họa bổ sung, **không có trong sáu dòng JSONL của Lab A**, nên không sửa expected counts Lab A. Để tái tạo timeline ở lab, người học có thể mô tả bằng bảng; không cần tạo file thật hoặc thực hiện file read ngoài sandbox.

### 15.3. Từ “có shell” tới kết luận chính xác

**Giả thuyết A:** app có maintenance/debug operation hợp lệ. Tìm approved debug ticket, trace parent process, người dùng API `pods/exec`, image/build revision và thời điểm.  
**Giả thuyết B:** một thư viện hoặc component bị khai thác làm spawn process ngoài dự kiến. Tìm request/trace correlation, file/network attempts, runtime logs, source code issue và patch status.  
**Giả thuyết C:** metadata bị join nhầm Pod do race/cache. Kiểm node, Pod UID, container ID, cgroup ID, process start time và CRI history.

Không chuyển hypothesis B thành confirmed incident chỉ vì B giải thích hợp lý nhất. Có thể tăng severity và **preserve evidence** trong lúc điều tra, nhưng kết luận phải dựa vào facts.

### 15.4. Những bằng chứng cần bổ sung

| Câu hỏi | Evidence phù hợp | Tránh làm |
| --- | --- | --- |
| Pod nào chính xác? | Pod UID, container ID/imageID, node, cgroup mapping | Join bằng Pod name/PID đơn |
| Binary có thực sự được exec? | Trusted process_exec record và source hook | Suy từ một chuỗi trong app log |
| Lệnh có được phê duyệt? | Deploy/CI history, break-glass ticket, app owner | Tự cho mọi shell là tấn công |
| File có được mở thành công? | File/LSM outcome, permissions, relevant audit | Đọc raw secret để thử |
| Network request có bị chặn? | CNI policy deny/connection outcome, time-correlation | Gọi connect attempt là exfil |
| Có event nào bị mất? | Ring/perf loss metrics, exporter lag, hook status | Bỏ qua counter drop khác 0 |
| Node/credentials có bị tác động? | IR host/CRI/identity evidence nếu scope cho phép | Tự chạy privileged host inspection trong app Pod |

### 15.5. Kết luận đề xuất khi dữ liệu còn thiếu

Một báo cáo thận trọng:

> Tại 05:01 UTC, sensor ghi nhận process exec ngoài baseline trong Pod UID `pod-demo-1`; một network connection attempt liên quan được policy báo blocked. Không có bằng chứng trong dữ liệu được cung cấp về exfiltration thành công. Vì thiếu file-open return outcome và có telemetry drops, mức độ truy cập dữ liệu/coverage chưa thể kết luận. Finding được chuyển security triage, cần app owner/IR xác minh.

Đây là **mẫu diễn đạt**, không phải báo cáo sự cố thật. Có thể triage urgent theo business risk mà không khẳng định chưa có chứng cứ là đã compromise.

### 15.6. Kết nối với những biện pháp có trước runtime

Nếu RootCause là app code bug, fix code/package và dùng SAST/SCA/Trivy; nếu Pod có quyền quá rộng, sửa securityContext/PSA/ServiceAccount; nếu egress lỏng, tighten NetworkPolicy; nếu image signer không đủ, tăng provenance controls. eBPF event giúp **phát hiện và khoanh vùng**, nhưng remediation vẫn phải trở về nguyên nhân: source, image, identity, policy hoặc node architecture.

### 15.7. Gherkin tests cho case study

```gherkin
Feature: Runtime behavior detection with explicit evidence limits

Scenario: Unexpected execution has a precise owner
  Given an approved invoice-api process baseline
  And a process_exec event has a resolved Pod UID and container ID
  When an unapproved shell binary is observed in steady state
  Then create an alert with process and workload context
  And do not declare confirmed RCE without corroborating evidence

Scenario: Blocked network attempt is not data exfiltration
  Given a network_connect event and a validated DENY outcome
  When the destination is outside the workload allowlist
  Then report an unauthorized blocked attempt
  And do not report successful data transfer from that event alone

Scenario: Missing telemetry limits the negative conclusion
  Given a ring buffer reservation drop during the test interval
  When no matching exec event appears in the exported stream
  Then mark runtime coverage INCONCLUSIVE
  And investigate sensor health and alternate evidence

Scenario: Pod attribution is not fabricated
  Given an event whose cgroup cannot be mapped to a known Pod
  When the resolver cannot establish the historical workload identity
  Then retain an UNKNOWN attribution record
  And do not assume that it belongs to the default namespace
```

## 16. Ứng phó sự cố dựa trên runtime telemetry

### 16.1. Từ alert đến security finding

Một alert cần có: rule ID/revision, thời điểm event và ingest, node, cluster, Pod UID/containerID, parent-child process identity, binary, event type/hook/outcome, enrichment confidence, sensor version/health, buffer drops và links tới log/request/CI change. Không đính kèm raw env/args/secret paths công khai. Sự kiện bị lệch đồng hồ hoặc join không rõ phải được ghi uncertainty thay vì sửa thủ công để “khớp”.

### 16.2. Playbook an toàn

1. **Xác minh sensor và phạm vi**: hook attached? event schema đúng? Có loss/throttling/lag? Metadata Pod mapping còn hợp lệ?
2. **Xác minh owner và release**: Pod UID, container ID/image digest, workload owner, Namespace, CI provenance, changed PodSpec và admission policies.
3. **Đánh giá hành vi**: event type là attempt/success/deny? Có process ancestry, file access, network flow, app logs hoặc audit corroboration?
4. **Phân loại mức rủi ro**: misconfiguration vs suspicious behavior vs confirmed compromise; business data/tenant classification, node privileges/host mounts, credential exposure.
5. **Preserve evidence**: append-only/restricted logs, Pod/CRI metadata, API audit, relevant policies, cloud IAM/storage events; ghi clock sources, sensor versions và hash/retention.
6. **Containment có phê duyệt**: block unsafe release, limit egress/identity hoặc isolate impacted workload/node theo SRE/IR; không xóa ngẫu nhiên stateful resources.
7. **Remediate root cause**: sửa code/dependencies/image, RBAC/SA secrets, Pod runtime config, kernel/CRI patches, network policy.
8. **Reverify**: synthetic detection regression, canary traffic, CNI/Pod security controls, sensor hook/loss/attribution coverage và image/identity.
9. **Post-incident**: cập nhật runbook, owner, alert quality, time-bound exception và lessons learned; tránh tự động hóa phản ứng phá hoại.

### 16.3. Đánh giá host/node compromise

Nếu attacker có quyền host/kubelet/runtime socket hoặc một privileged agent bị chiếm, eBPF telemetry trên cùng node có thể **không đáng tin tuyệt đối**. Phối hợp trusted evidence từ control plane/cloud/network, có thể cần cordon/drain/rebuild node, rotate credentials, xem Pods tenants khác cùng node, kiểm dữ liệu/volumes theo IR policy. **Không tự cấp privileged Pod để “điều tra sâu”**; node forensics phải do đội được phê duyệt làm trên môi trường được cô lập.

### 16.4. Evidence provenance và chain of custody

Một event log tốt không chỉ có nội dung, mà còn **ai thu, bằng sensor version nào, từ node/boot identity nào, khi nào, clock source nào, có mất/đổi format không, lưu ở đâu, ai truy cập**. Cần hạn quyền write, append-only hoặc immutable retention khi phù hợp, hash/sign records theo hệ thống IR, và liên kết nguồn API audit/CRI/cloud logs. Không tuyên bố log eBPF tự bất biến vì program ở kernel; exporter/sink vẫn có thể bị sửa.

### 16.5. Incident worksheet

```yaml
# Mẫu báo cáo, KHÔNG phải sự cố thực tế.
incident_id: EBPF-RUNTIME-SYNTHETIC-001
source: SYNTHETIC_LAB_EVENTS
cluster_id: NOT_VERIFIED
node: sandbox-node-1
pod_uid: pod-demo-1
container_id: ctr-demo-1
sensor_product_version: NOT_VERIFIED
active_hook_coverage: NOT_VERIFIED
event_ids:
  - evt-102
  - evt-105
process_identity: p-102
unexpected_exec_observed: true
network_outcome: BLOCKED_IN_SYNTHETIC_RECORD
file_open_outcome: UNKNOWN
ring_buffer_loss: NOT_MEASURED
pod_mapping_confidence: SYNTHETIC_RESOLVED
data_exfiltration: NOT_ESTABLISHED
credential_exposure: NOT_ASSESSED
host_compromise: NOT_ESTABLISHED
containment_approval: NOT_REQUESTED
next_action: SECURITY_TRIAGE_WITH_OWNER
final_classification: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_CASE
```

`NOT_ESTABLISHED` không đồng nghĩa `IMPOSSIBLE`. Không dùng mẫu giả lập trên như báo cáo về một production cluster.

## 17. Tích hợp runtime monitoring vào CI/CD và vận hành Kubernetes

### 17.1. Hai vòng kiểm tra bổ sung

**Pre-deploy**: kiểm Dockerfile, SBOM/CVE, immutable digest/signature, Kubernetes RBAC/PSA/seccomp/NetworkPolicy, agent compatibility và sensor DaemonSet trust.  
**Post-deploy**: xác minh Pod UID/imageID/runtime config, node sensor attached hooks, event source health, benign positive control, detection alerts và loss/latency SLO. Một pipeline chỉ đánh `PASS` trước deploy không đảm bảo quan sát runtime sau deploy.

### 17.2. Trình tự rollout agent an toàn

1. Inventory kernel/OS/CRI/CNI/cgroup modes, BTF/LSM features và sandboxed runtimes trên node pools.
2. Chọn vendor/tool và pinned versions, review image signer, BPF loader/source, capabilities, mounts, RBAC, privacy/data residency.
3. Test trong **dedicated lab node** theo canary policy/hook, cùng benign workload.
4. Thu CPU/memory/latency/event loss/agent restarts, so baseline.
5. Chỉ sau approval mới rollout một phần node pool, giữ rollback/disable procedure được kiểm.
6. Xác minh hook attach và export cho từng node; app release không được suy monitored nếu node chưa được sensor bao phủ.
7. Định kỳ revalidate sau kernel upgrades, image changes, new container runtimes hoặc policy updates.

### 17.3. Một manifest agent là cấu hình có quyền cao

Một DaemonSet BPF agent có thể chứa hostPID, hostPath, privileged hoặc extra capabilities. Trong GitOps, phải review **image digest, ServiceAccount/ClusterRole, host mounts, node placement, mutating webhooks, any TracingPolicy CRD changes** và môi trường áp dụng. Không để tenant CI có thể thay DaemonSet image hoặc import arbitrary tracing policies; tổ chức có thể cần signed policy artifacts/approval. Các TracingPolicies thay hook/capture cũng có thể tăng chi phí và rò dữ liệu.

### 17.4. Khi nào detection policy có thể gây outage?

Rule alert-only không nên trực tiếp ảnh hưởng workload, nhưng **sensor quá tải, exporter log flood, resource exhaustion hoặc policy có enforcement action** vẫn có khả năng gây gián đoạn. Phân biệt export filtering với in-kernel filtering, timeout/backpressure, và verify default behavior khi agent unreachable. Không chấp nhận cấu hình enforcement mặc định mà thiếu rollback khi bài toán chỉ cần quan sát.

### 17.5. Triggers buộc re-evaluate coverage

| Thay đổi | Vì sao làm evidence cũ mất hiệu lực? |
| --- | --- |
| Kernel/OS/BTF/LSM upgrade | Hook/helper/attach compatibility và semantics có thể đổi |
| CRI/containerd/runc/Pod cgroup mode | Cgroup-to-container mapping có thể thay |
| CNI/NetworkPolicy rollout | Network path/outcome/flow visibility thay |
| Agent/BPF program/image/policy update | Event schema, hook set, drops và privacy đổi |
| PSA/RBAC/Namespace label change | Agent privilege/Pod deploy coverage có thể đổi |
| New RuntimeClass/sandboxed container | Host sensor có thể không thấy guest process |
| Pod churn/deployment migration to node pool | Node coverage và historical IDs đổi |
| Collector queue/sink/retention change | Export loss/lag, dedupe và forensics đổi |
| New sensitive field or tenant | Telemetry privacy/data classification phải đánh giá lại |

### 17.6. CI/runtime evidence report minh họa

```yaml
# Contract báo cáo, không phải output sản phẩm.
service: DEVSECOPS_CONTAINER_SECURITY
workload: payments-lab/invoice-api
environment: SANDBOX
source_commit: NOT_VERIFIED
image_digest: NOT_VERIFIED
pod_uid: NOT_VERIFIED
node: NOT_VERIFIED
kernel_and_runtime: NOT_VERIFIED
sensor_image_digest: NOT_VERIFIED
sensor_policy_revision: NOT_VERIFIED
expected_hooks: [process_exec, process_exit]
attached_hooks: NOT_VERIFIED
event_schema_version: NOT_VERIFIED
positive_control: NOT_RUN
negative_control: NOT_RUN
ring_buffer_loss: NOT_MEASURED
exporter_drops: NOT_MEASURED
mapping_unknown_rate: NOT_MEASURED
export_lag_slo: NOT_MEASURED
privacy_redaction: NOT_VERIFIED
decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_APPROVED_REPORT
```

Không đóng release gate bằng `0 alerts` khi `attached_hooks=NOT_VERIFIED` và loss metrics chưa có. Trên application risk thấp, policy có thể cho phép deploy kèm documented gap; trên high-risk tier có thể hold. Quyết định thuộc risk owner, không phải phép màu của eBPF.

## 18. Những ngộ nhận khi dùng eBPF để giám sát container

| Khẳng định sai hoặc thiếu | Điều cần hiểu | Biện pháp kiểm chứng |
| --- | --- | --- |
| “eBPF là một agent duy nhất.” | eBPF là kernel framework; products có nhiều loader/program/event schemas khác nhau | Chỉ rõ product, version, program types và hooks |
| “Có eBPF là đã có runtime detection.” | eBPF có thể dùng cho networking, metrics, tracing, policy; detector cần rule/context | Kiểm active policies và expected event stream |
| “eBPF program là script tùy ý chạy trong kernel.” | Verifier, program types, helpers/kfuncs và privileges giới hạn hoạt động | Kernel/version feature probing và code review |
| “Verifier bảo đảm program không có rủi ro.” | Có thể có kernel bugs, logic sai, privacy leaks hoặc overhead | Signed source, test sandbox, canary, monitoring |
| “CO-RE chạy trên mọi kernel không cần kiểm.” | CO-RE xử lý type relocations, không tạo hooks/helpers thiếu | Kernel/BTF/LSM/CRI compatibility matrix |
| “Kernel tracepoint luôn có trên mọi Linux distribution.” | Tracepoints/fields/config khác nhau, vendor backports | Inspect feature support trong môi trường được phép |
| “Kprobe vào kernel function là API bền vững.” | Internal symbols/signatures có thể đổi | Prefer suitable tracepoints/CO-RE, version tests |
| “fentry luôn hoạt động và nhanh nhất.” | Cần feature/BTF/config; hiệu năng tùy hook/workload | Canary benchmark, attach status |
| “BPF LSM và tracepoint đều tự chặn syscall.” | Tracepoint thường quan sát; LSM/cgroup hooks có thể có enforcement khi dùng đúng semantics | Phân biệt action/outcome và hook/program type |
| “Hook syscall entry cho biết syscall thành công.” | Entry chỉ thấy attempt; cần return/outcome | Thu return/LSM/audit evidence đúng scope |
| “Nhìn thấy open nghĩa đã đọc Secret.” | Open có thể fail, và đọc dữ liệu/exfil cần chứng cứ riêng | Review result, bytes, backend/access logs |
| “connect() nghĩa kết nối TLS đã thành công.” | Nonblocking/failure/handshake/proxy path làm kết quả khác | Flow/CNI/TLS/application outcome |
| “eBPF tự giải mã được mọi HTTPS.” | Kernel network hooks không tự biết plaintext TLS | App/L7 proxy metadata, privacy controls |
| “Process `pid=1` là host PID 1.” | PID namespace riêng; host PID khác | Node + namespace + process start/exec ID |
| “PID không bao giờ tái sử dụng.” | PID reuse có thể gây join nhầm | Process start time/exec ID + cgroup + container ID |
| “Cgroup ID là Pod UID.” | Cgroup thuộc kernel; Pod UID ở K8s API | CRI/Kubernetes historical metadata join |
| “Pod name không đổi thì đó là cùng instance.” | Pod có thể tái tạo với UID mới | Ghi cluster/ns/Pod UID/container ID |
| “Thiếu Kubernetes mapping thì event thuộc namespace default.” | Có thể host process, cache race hoặc unknown | Giữ `UNKNOWN` attribution và điều tra |
| “Ring buffer không mất sự kiện.” | Reserve/consumer/export có thể drop hoặc lag | Loss counters/health/export metrics |
| “Ringbuf đảm bảo thứ tự mọi hành động trên cluster.” | Order của records trong ring có semantics riêng; multi-node export out-of-order | Source timestamps/IDs/queue metadata |
| “Perf buffer và ringbuf giống hệt.” | Per-CPU vs shared ring có tradeoffs riêng | Kiểm product/kernel implementation |
| “0 detections đồng nghĩa 0 attacks.” | Có thể thiếu coverage, dropped events, blind spots | Hooks attached, positive controls, loss & SLO |
| “DaemonSet Ready nghĩa sensor đủ coverage.” | Pods chạy nhưng hook có thể không attach/export | Per-node attached-hooks/flow metrics |
| “Một event shell chắc chắn là RCE.” | Debug/scripts/maintenance có thể hợp lệ | Baseline, parent, owner/ticket, app logs |
| “Phải thu mọi syscall để phát hiện tốt nhất.” | Noise/overhead/privacy và queue pressure rất lớn | Threat model, high-value hooks, selective sampling |
| “Thu toàn bộ argv/env sẽ tăng security.” | Có thể làm lộ credentials/PII | Field allowlist, redaction, privacy/retention |
| “Tăng sampling không ảnh hưởng completeness.” | Sampling tạo blind spots, đặc biệt event hiếm | Tách critical events khỏi statistical metrics |
| “Không cần quyền cao để chạy mọi eBPF program.” | Load/attach privileges phụ thuộc kernel, hook, capabilities | Vendor-approved node profile; không dùng app Pods |
| “CAP_BPF luôn đủ.” | Một số helpers/hooks cần CAP_PERFMON/NET_ADMIN/SYS_ADMIN hoặc policy khác | Per-hook capability testing on sandbox |
| “Privileged DaemonSet là vô hại vì thuộc observability.” | Nó có node/cluster blast radius đáng kể | Signed digest, exact mounts, RBAC, owner/expiry |
| “Mount runtime socket read-only chỉ cho đọc.” | Read-only filesystem mount không chặn socket API methods | Không cấp app; restrict agent access/permissions |
| “BPF telemetry chỉ chứa metadata công khai.” | Binary paths, argv, Pod labels/destinations có thể nhạy cảm | Restricted sinks, redact và audit access |
| “Host sensor nhìn toàn bộ syscalls trong sandboxed VM.” | gVisor/Kata/guest kernels có visibility khác | Runtime-specific host/guest coverage tests |
| “Export queue hoạt động tức không có drops.” | Kernel, user-space queue, network, backend có thể mất data độc lập | End-to-end counters và synthetic controls |
| “BPF event là bằng chứng bất biến.” | Privileged host attacker/exporter có thể can thiệp | Remote evidence, custody, heartbeat, alternate logs |
| “Không cần kiểm parser khi nâng product version.” | Event schemas/field names có thể đổi | Versioned adapters, negative parser tests |
| “Có rule là được phép tự động kill Pod.” | False positives có thể gây outage | Alert-only canary, approved enforcement policy |
| “eBPF thay image scan, PSA và RBAC.” | Runtime observation bổ sung, không thay preventive controls | Defense-in-depth và separate security gates |

## 19. Checklist triển khai và kiểm chứng eBPF runtime monitoring

### 19.1. Mục tiêu quan sát và threat model

- [ ] Đã xác định workload/namespace/node pool cần bảo vệ, owner và loại dữ liệu.
- [ ] Các hành vi cần phát hiện có hypothesis cụ thể: exec, file access, network, credentials, LSM denial.
- [ ] Từng hypothesis gắn với **hook có khả năng quan sát thực**, không chỉ rule syntax.
- [ ] Đã quyết định cái gì là attempt, cái gì cần success/outcome evidence.
- [ ] Không sử dụng eBPF để thay CI SBOM/CVE/signatures hoặc Pod/Kubernetes policy.
- [ ] Có threat model cho untrusted user code, privileged agents và shared-kernel/node risks.
- [ ] Đã ghi yếu tố **không thể quan sát**: sandboxed runtime, TLS payload, unsupported kernels, excluded nodes.

### 19.2. Kernel/agent compatibility và đặc quyền

- [ ] Inventory Linux kernel/OS/node architecture/cgroup v1/v2/CRI/CNI/LSM/BTF.
- [ ] Đã xác minh expected hooks có thể load/attach trên **mỗi nhóm node**.
- [ ] Sensor image pin digest, signer/issuer verified, provenance/SBOM/vulnerability policy đạt.
- [ ] Không trao CAP_BPF/CAP_SYS_ADMIN/privileged cho app Pods để tự attach sensor.
- [ ] BPF agent chạy namespace hạ tầng, chỉ platform identities được sửa DaemonSet/TracingPolicies.
- [ ] Capabilities/host paths/CRI socket/bpffs/cgroup mounts được review hẹp, có owner và expiry.
- [ ] PSA exceptions/Namespace labels/Node selectors/tolerations được bảo vệ; tenant không tự giả mạo.
- [ ] Có rollback/detach/cleanup map pinning plan và runbook khi agent gây overhead.

### 19.3. Event schema và container attribution

- [ ] Mỗi event ghi event ID, type/hook, source node, event time và ingest time.
- [ ] Nếu có, ghi node boot identity/sensor version/sequence/policy revision.
- [ ] Process key dùng host PID + start/exec identity và cgroup/container context; không chỉ PID số.
- [ ] Pod attribution ưu tiên cluster/namespace/Pod UID/container ID tại đúng thời điểm.
- [ ] Có resolver/historical cache cho Pods ngắn sống, restarts, deleted Pods và unknown events.
- [ ] Unknown/ambiguous/host-process events được lưu trạng thái rõ, không gán bừa default namespace.
- [ ] Parser có schema versioning, test missing fields/unknown types và measurement of parse drops.
- [ ] Kernel/perf/ring/user-space/export events được chuẩn hóa mà không nhầm vendor fields.

### 19.4. Reliability, performance và coverage

- [ ] `requested_hooks`/`attached_hooks` được đo theo node, không suy từ DaemonSet readiness.
- [ ] Ring/perf loss, exporter drops, queue length, retry/backpressure, ingest lag có metrics phù hợp.
- [ ] Có benign positive control và negative case trên sandbox; chưa chạy thì ghi NOT_RUN.
- [ ] Bench CPU/memory/app latency p95/p99 dưới representative load và đo effect của policy.
- [ ] Có sampling/filtering rationale và đánh giá false negatives khi workload churn/agent restart.
- [ ] Metrics cardinality/retention hợp lý; không đưa PID/path/full Pod UID thành metric labels tùy tiện.
- [ ] Agent health/degraded state phản ánh actual hook attach + exporter + mapping, không chỉ Pod Running.
- [ ] Khi telemetry mất, dashboard không báo “0 attacks”; phải INCONCLUSIVE/DEGRADED theo risk tier.
- [ ] Revalidate sau kernel/CRI/CNI/runtime/agent/image/policy changes.

### 19.5. Privacy, access control và incident response

- [ ] Không thu environment variables, raw argv/credentials hay file contents mặc định.
- [ ] Redaction/field allowlists và tenant-specific access restrictions được test.
- [ ] TLS sink, secret handling, restricted retention, audit accesses và data residency được duyệt.
- [ ] Có correlation với image digest, CI release, PodSpec, CNI/NetworkPolicy và application request logs.
- [ ] Alert ghi rõ finding vs confirmed compromise, attempt vs success, owner và evidence gaps.
- [ ] Có IR workflow preserve evidence, isolate/revoke an toàn và đánh giá host/node blast radius.
- [ ] Không tạo privileged/hostPath Pod, chạy exploit hoặc nạp arbitrary BPF để thử detector trên production.
- [ ] Incident evidence có source, event times, collector identity, integrity/retention và chain of custody.
- [ ] Rule exceptions/debug suppressions có approver/expiry và định kỳ review.
- [ ] Sau remediation, chạy regression tests + full runtime revalidation, không chỉ merge Git.

### 19.6. Checklist nghiệm thu ba lab

| Lab | Bằng chứng tối thiểu | Kết quả không được ghi sai |
| --- | --- | --- |
| A: synthetic JSONL | 6 records parsed, 4 exec, 2 network, 1 unknown, 1 blocked; unexpected invoice exec `evt-102` | Không suy runtime completeness từ synthetic dataset |
| B: read-only Kubernetes | Exact context/namespace, agent DaemonSet template/ready/node metadata, health snapshot nếu được cấp | Không coi DaemonSet Running là hook coverage PASS |
| C: approved sensor export | Sanitized product schema/version, approved scope, positive/negative, loss/latency, mapping confidence | Không lấy raw all-tenant logs hoặc tự nạp program |

## 20. Câu hỏi tự đánh giá và đáp án diễn giải

### Câu 1: eBPF khác application logging như thế nào?

**Đáp án:** eBPF giúp thu một số sự kiện tại kernel/attach hooks, có thể quan sát process/file/network hoạt động ngoài instrumentation của app. Application logs mô tả nghiệp vụ; cả hai có blind spots và nên correlate. Không giả eBPF thấy được plaintext HTTPS hoặc ý định nghiệp vụ.

### Câu 2: Tại sao eBPF có thể thấy một exec nhưng không biết Pod nào sở hữu?

**Đáp án:** Kernel thấy process/cgroup; Kubernetes Pod UID/namespace là metadata từ control plane/CRI. Agent cần join theo node/cgroup/process identity/time. Race, Pod churn hoặc API/CRI outage có thể làm mapping thiếu; phải giữ UNKNOWN chứ không tự điền.

### Câu 3: Nếu ring buffer đầy, điều gì xảy ra?

**Đáp án:** Reservation có thể fail và event không được gửi; producer không block kernel vô thời hạn. Phải đo loss, alert degraded và không coi “không thấy event” là bằng chứng âm tính hoàn chỉnh.

### Câu 4: BPF LSM và kprobe khác nhau ở điểm nào đối với bảo mật?

**Đáp án:** Kprobe thường dùng để trace kernel function event, không mặc định deny. BPF LSM ở kernel/LSM tương thích có thể hỗ trợ hook security decision/enforcement theo program semantics/policy. Cần test return/outcome, LSM stacking và fail behavior, không tự bật enforcement chỉ vì có telemetry.

### Câu 5: Ringbuf cho sự kiện theo thứ tự; tại sao hệ SIEM vẫn nhận out-of-order?

**Đáp án:** Thứ tự trong một ring liên quan record reservation/visibility, trong khi nhiều CPUs, nodes, producers, buffers, exporters, retries và network delivery có lịch khác nhau. Correlate bằng event/source IDs, timestamps và process identity, không dựa duy nhất vào arrival order.

### Câu 6: CAP_BPF có đủ để chạy mọi sensor không?

**Đáp án:** Không. Phụ thuộc hook/program type/helpers, kernel version, CAP_PERFMON/NET_ADMIN/SYS_ADMIN, LSM/lockdown, BTF/config và vendor setup. Không cấp quyền tùy ý cho application Pod; test signed agent profile trong sandbox node.

### Câu 7: Một `connect` event tới IP ngoài allowlist có chứng minh dữ liệu đã bị lấy?

**Đáp án:** Không. Connect attempt có thể bị deny/fail, và ngay cả connection thành công cũng không chứng minh payload đã gửi hoặc API được authorize. Cần CNI/flow/TLS/app/backend evidence với privacy controls.

### Câu 8: Khi nào có thể kết luận sensor coverage PASS?

**Đáp án:** Chỉ trong scope/nodes/kernels/hooks đã được xác minh attach, có positive control hợp lệ, exporter và attribution hoạt động, drops/latency trong ngưỡng chấp nhận, và evidence mới đúng version. PASS không có nghĩa quan sát được mọi syscall/attack.

### Câu 9: Tại sao phải phân biệt Pod name, Pod UID và container ID?

**Đáp án:** Pod names/labels có thể tái sử dụng sau rollout; Pod UID nhận diện một Pod instance; container restart có thể sinh container ID mới. PID lại còn bị tái sử dụng. Forensics phải join identity theo node và thời gian chính xác.

### Câu 10: Khi một DaemonSet agent eBPF không xuất events, nên làm gì trước?

**Đáp án:** Xác minh sensor pod/node coverage, loader/hook attach status, kernel feature compatibility, filter scope, perf/ring drops, exporter queue/transport, metadata cache và quyền truy sink. Không mặc định “cluster sạch”, cũng không tự chạy exploit để tạo alert.

## 21. Tài liệu tham khảo và hướng đối chiếu theo phiên bản

### 21.1. Linux kernel và eBPF internals

1. [Linux Kernel — BPF Documentation](https://docs.kernel.org/bpf/index.html): các khái niệm, program types, map support và kernel-level notes. Ưu tiên đối chiếu đúng kernel thực tế.
2. [Linux Kernel — BPF verifier](https://docs.kernel.org/bpf/verifier.html): mục đích/ràng buộc của verifier và cách kiểm chương trình.
3. [Linux Kernel — BPF ring buffer](https://www.kernel.org/doc/html/latest/bpf/ringbuf.html): thiết kế ringbuf, record ordering, reservation/commit, dropped reservations và khác biệt với perf buffer.
4. [Linux Kernel — libbpf overview](https://www.kernel.org/doc/html/latest/bpf/libbpf/libbpf_overview.html): lifecycle open/load/attach/teardown, BPF objects, maps và CO-RE.
5. [eBPF Docs — Maps](https://docs.ebpf.io/linux/concepts/maps/): map types, kernel-user exchange và cách dùng map đúng semantics.
6. [eBPF Docs — BTF](https://docs.ebpf.io/concepts/btf/): BPF Type Format và thông tin phục vụ type relocations/inspection.
7. [Linux man-pages — bpf(2)](https://man7.org/linux/man-pages/man2/bpf.2.html): BPF syscall và các command operations theo kernel.
8. [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): quyền Linux, trong đó có BPF/PERFMON/NET_ADMIN/SYS_ADMIN tùy operations và kernel.

### 21.2. Kubernetes và runtime infrastructure

9. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted, host mounts/capabilities restrictions. Bảo vệ application Pods vẫn là mặc định.
10. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/warn/audit, namespace labels và exemptions.
11. [Kubernetes — DaemonSet](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/): node-scoped workload lifecycle; cần quản trị node placement và agent privileges.
12. [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/): runtime differences, đặc biệt khi sandboxed runtimes/VM có visibility khác.
13. [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): quyền list/watch Pod metadata và kiểm soát ServiceAccount/ClusterRoles của collector.
14. [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): pipeline log và vai trò của centralized logging đối với điều tra.

### 21.3. Sản phẩm thực tế — tham khảo schema, không copy ngầm sang mọi agent

15. [Tetragon — Events](https://tetragon.io/docs/concepts/events/): process event JSON, metadata và export filtering; chú ý gRPC stream có thể không chịu cùng filter JSON file.
16. [Tetragon — Process lifecycle](https://tetragon.io/docs/use-cases/process-lifecycle/): `process_exec`/`process_exit` và process/Pod context.
17. [Tetragon — TracingPolicy](https://tetragon.io/docs/concepts/tracing-policy/): cách định nghĩa hooks/selectors và tùy chọn actions trong Tetragon; policies có quyền lớn cần review.
18. [Tetragon — TracingPolicy API](https://tetragon.io/docs/reference/tracing-policy/): CRD fields và capabilities theo version đang dùng.
19. [Tetragon — gRPC API](https://tetragon.io/docs/reference/grpc-api/): event type/field definitions và telemetry health/throttle/drop records.
20. [Tetragon — Daemon configuration](https://tetragon.io/docs/reference/daemon-configuration/): một số options như Kubernetes enrichment, CRI, process environment collection và event rate control. Chỉ chỉnh trên platform-approved staging.

**Nguyên tắc sử dụng tài liệu:** Tên helper, BPF program type, kernel minimum, API schema và khả năng của sản phẩm có thể đổi theo **kernel/distro/agent versions**. Bản tài liệu online “latest” không tự là contract của cluster đang chạy. Với mỗi rollout, ghi **kernel/CRI/cgroup/BTF/LSM/agent/CRD versions** và đánh giá hỗ trợ thực tế. Không áp những demo privileged hoặc hostPath từ hướng dẫn Internet vào production chỉ để tạo alert.

### 21.4. Bảng thuật ngữ tra nhanh

| Thuật ngữ | Ý nghĩa trong bài |
| --- | --- |
| **eBPF program** | Chương trình được kernel kiểm rồi chạy tại BPF hook/context tương thích |
| **Verifier** | Bộ kiểm các ràng buộc an toàn/khả năng của program trước khi load |
| **BPF hook** | Điểm kernel/userspace đã hỗ trợ attach một loại chương trình |
| **Tracepoint** | Kernel-defined tracing event location |
| **Kprobe/fentry** | Cách instrument kernel function, với compatibility/overhead khác nhau |
| **Uprobe/USDT** | Quan sát userspace function/static instrumentation sites |
| **BPF LSM** | Hook Linux security module với khả năng quan sát/enforce tùy policy/kernel |
| **BPF map** | Trạng thái/communication structure giữa BPF programs và user space |
| **Ring buffer** | Hàng đợi event kernel-user, có thể mất record khi đầy |
| **BTF** | Kernel/program type metadata hỗ trợ CO-RE/inspection |
| **CO-RE** | Kỹ thuật biên dịch/relocation giảm phụ thuộc kernel layouts |
| **cgroup** | Kernel process grouping; tín hiệu quan trọng để map workload |
| **CRI** | Container Runtime Interface, có metadata về container lifecycle |
| **Pod UID** | Kubernetes identity của Pod instance, khác tên Pod |
| **Attribution** | Gắn event kernel/process tới container/Pod/workload |
| **Observed attempt** | Hành động được thử theo hook, chưa biết thành công |
| **Denial** | Outcome từ policy/hook cụ thể, cần đúng source evidence |
| **Lost events** | Events không được ghi/chuyển do hook/buffer/queue/exporter |
| **False positive** | Detection cảnh báo nhưng hành vi hợp lệ theo context |
| **False negative** | Hành vi đáng báo không được phát hiện do rule hoặc coverage gap |
| **Enrichment** | Bổ sung metadata Pod/CRI/node/identity vào sự kiện |
| **Coverage** | Phạm vi node/kernel/hook/workload/time thực sự được quan sát |

## Kết luận

**eBPF là một công cụ mạnh để nhìn vào hành vi Linux ở runtime**, giúp quan sát process execution, một số thao tác file/network/credentials và các tín hiệu kernel mà image scanning, Kubernetes manifests hoặc application logs thường không mô tả đầy đủ. Trong hệ Kubernetes, giá trị bảo mật xuất hiện khi collector gắn **event tại kernel với process/cgroup, container ID, Pod UID, Namespace, image identity và thời điểm đúng** để phát hiện hành vi lệch khỏi baseline và hỗ trợ điều tra.

Tuy nhiên, **quan sát không đồng nghĩa chặn**, và một event không tự chứng minh kết quả cuối cùng: file-open có thể bị từ chối, network connect có thể thất bại, shell exec có thể là hoạt động quản trị được duyệt. Tương tự, **thiếu sự kiện không chứng minh thiếu hành vi** nếu program không attach, ringbuf/perf queue mất records, agent/exporter ngừng hoạt động, cgroup mapping không xác định hoặc sensor không quan sát được guest kernel. Một hệ giám sát đáng tin phải có **attached-hook coverage, event schema, identity correlation, dropped-event metrics, privacy controls, positive/negative tests và evidence provenance**.

Trong `DEVSECOPS_CONTAINER_SECURITY`, giải pháp phù hợp là giữ **image/registry/supply-chain controls, Pod Security/RBAC/seccomp/LSM/NetworkPolicy** làm hàng rào phòng ngừa, triển khai **eBPF agent được ký và quản lý như hạ tầng đặc quyền** trên nodes được hỗ trợ, thu những events có giá trị với chi phí và quyền riêng tư có kiểm soát, đối chiếu với ứng dụng/CRI/CNI/audit logs, và chuyển finding thành triage/remediation/verification. **Không tạo privileged Pod, nạp chương trình BPF không được duyệt hoặc mount runtime socket trên cluster dùng chung chỉ để thử detector**; sử dụng dữ liệu tổng hợp, metadata chỉ đọc và sandbox được phê duyệt như trong các lab của bài.
