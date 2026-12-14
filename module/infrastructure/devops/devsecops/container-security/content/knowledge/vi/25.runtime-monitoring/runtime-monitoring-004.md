# Thực hành phát hiện hành vi bất thường với Falco

Trong môi trường container/Kubernetes, một image đã được scan và ký vẫn có thể thực thi hành vi ngoài dự kiến khi chạy: khởi tạo shell trong Pod production, ghi vào khu vực cấu hình nhạy cảm, thử kết nối tới endpoint lạ hoặc thay đổi process tree. **Giám sát runtime** giải quyết câu hỏi: *workload thực sự đã làm gì sau khi được triển khai*, thay vì chỉ kiểm tra nó *được phép mang những file nào lúc build*.

**Falco** là dự án phát hiện hành vi dựa trên sự kiện runtime, đặc biệt là các sự kiện hệ thống Linux (syscalls) và các nguồn sự kiện được hỗ trợ qua plugin. Falco so khớp sự kiện với **rules** để sinh cảnh báo có thông tin tiến trình, container và ngữ cảnh liên quan. Falco là công cụ **detection**, không phải một lớp tự động chặn mọi syscall hay một thay thế cho admission control, RBAC, seccomp và runtime isolation.

Bài học thuộc chương **Giám sát runtime** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**: bảo vệ container xuyên suốt build, registry, chữ ký/SBOM, secret, giới hạn đặc quyền Linux, chính sách Pod/Kubernetes, giám sát và xử lý sự cố. Bài sẽ triển khai tư duy **dùng Falco để phát hiện bất thường**, mô tả một quy tắc có thể kiểm thử và hướng dẫn thực hành **không khai thác lỗ hổng, không đọc Secret thật, không mở quyền kernel/host trái phép**.

> **Nguyên tắc thực hành:** Chỉ chạy ví dụ trong namespace/cluster lab được cấp phép. Không tự cài một DaemonSet có quyền host/eBPF trên production. Dùng marker giả, quan sát log của **sensor đã được platform team phê duyệt**, đối chiếu event với hoạt động chủ đích và dọn đúng tài nguyên của lab.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích ranh giới giữa **pre-deploy scan**, **Kubernetes admission** và **runtime detection**.
2. Mô tả pipeline Falco: syscall/plugin event → driver/collector → fields → rule engine → output → SIEM/on-call.
3. Phân biệt driver modern eBPF, eBPF cũ và kernel module; chỉ ra các điều kiện phụ thuộc kernel, quyền host, node và bản Falco.
4. Đọc và viết rule Falco gồm `rule`, `desc`, `condition`, `output`, `priority` và `tags`; hiểu macro/list/exception và hiệu quả của bộ lọc.
5. Tạo quy tắc **chỉ bắt tiến trình shell có marker giả** trong container, với positive/negative test và bằng chứng tương quan.
6. Quan sát hoạt động sensor và độ bao phủ node, nhận ra trường hợp thiếu event, mất enrichment hoặc drop events.
7. Phân biệt **true positive**, **expected activity**, **false positive**, **false negative**, **unknown/inconclusive** và đưa ra quyết định điều chỉnh rule.
8. Thiết kế cảnh báo có ngữ cảnh, độ ưu tiên, người chịu trách nhiệm, runbook ứng phó, kiểm toán và kiểm thử hồi quy.

## 1. Runtime detection nằm ở đâu trong phòng vệ nhiều lớp?

```mermaid
flowchart LR
    A["Code & dependencies"] --> B["Build + scan + SBOM"]
    B --> C["Image ký & registry"]
    C --> D["Kubernetes admission"]
    D --> E["Pod / container chạy"]
    E --> F["Falco: syscall / plugin events"]
    F --> G["Rule evaluation & alert"]
    G --> H["SIEM, on-call, triage"]
    H --> I["Investigation, containment, recovery"]
    J["Linux isolation + PSA + RBAC + NetworkPolicy"] -. "Phòng ngừa" .-> E
```

| Biện pháp | Câu hỏi trả lời | Không thay thế được |
| --- | --- | --- |
| Image scan/SBOM | Image có những package, CVE hoặc dependency nào? | Không cho biết thực tế process nào đã chạy sau deploy |
| Image signing/provenance | Artifact có xuất xứ/chuỗi build tin cậy không? | Không ngăn ứng dụng hợp lệ bị lợi dụng lúc runtime |
| Admission/Pod Security | Manifest có phù hợp policy tại thời điểm tạo Pod không? | Không thấy mọi hành vi phát sinh sau Pod start |
| Seccomp/LSM, non-root, capabilities | Hạn chế hành vi mà process được phép làm | Không tự cung cấp điều tra đầy đủ về những hành vi được phép |
| Falco runtime rules | Sự kiện thực tế có khớp biểu hiện cần cảnh báo không? | Không mặc nhiên chặn syscall, không biết ý định nếu thiếu context |
| Network telemetry/cloud audit | Workload đã giao tiếp hoặc dùng cloud API ra sao? | Không tự thấy đủ process/file events bên trong node |

**Ví dụ:** một lập trình viên truy cập Pod qua `kubectl exec` để chạy shell. Nếu thao tác được RBAC và policy cho phép, Kubernetes có thể cho thực hiện; Falco có thể quan sát sự kiện `execve` và rule về shell trong container có thể cảnh báo. Việc đó **không tự động là xâm nhập**: phải đối chiếu change ticket, người dùng, namespace, owner và thời điểm.

### Tại sao cần runtime monitoring cho DevSecOps?

- **Phát hiện sau khi vào môi trường chạy:** hành vi không lộ rõ qua Dockerfile/manifest.
- **Kiểm tra giả định của policy:** Pod bị cấu hình sai hoặc drift có thể thực thi hành vi mà team tin rằng hiếm gặp.
- **Cung cấp timeline cho IR:** tiến trình, parent process, container/Pod, thời gian và event liên quan.
- **Đo signal/noise:** một rule quá rộng có thể cảnh báo khi mọi Pod khởi động; rule quá hẹp tạo false negative.
- **Bù các khoảng trống:** runtime phát hiện bất thường dù SBOM sạch, nhưng vẫn cần prevention để giới hạn thiệt hại.

## 2. Falco hoạt động theo chuỗi sự kiện

```mermaid
flowchart TD
    subgraph NODE["Linux node: phạm vi sensor"]
      P["Container & host processes"] --> K["Linux kernel events"]
      K --> D["Driver: modern eBPF / cách khác được hỗ trợ"]
      D --> F["Falco engine: filter + rule"]
    end
    PL["Plugin event source (nếu cấu hình)"] --> F
    META["Container/Kubernetes metadata enrichment"] -. "Nếu sẵn có" .-> F
    F --> A{"Rule match?"}
    A -- "Có" --> O["Alert với fields + priority + tags"]
    A -- "Không" --> N["Không phát cảnh báo cho rule này"]
    O --> OUT["stdout / file / gRPC / channel hỗ trợ"]
    OUT --> SIEM["Collector / SIEM / alert routing"]
    SIEM --> SOC["Triage + incident runbook"]
```

**Phân biệt quan trọng:**

1. **Driver/collector** quyết định có thu thập được kernel event hay không.
2. **Falco field extraction/enrichment** quyết định trường như `proc.name`, `container.id`, Kubernetes namespace có mặt hay không.
3. **Rule condition** quyết định một event có match hay không.
4. **Output/forwarder** quyết định event có tới người vận hành hay bị mất ở downstream.

Một luật viết đúng nhưng không có alert **không chứng minh** hoạt động an toàn: có thể driver không chạy, node không có sensor, event bị drop, metadata thiếu, rule chưa được load hoặc output pipeline bị lỗi.

### 2.1 Syscall source và plugin source

Falco thường dùng **`source: syscall`** để quan sát hệ thống Linux như tạo process, truy cập file hoặc mở socket. Các plugin có thể hỗ trợ **nguồn khác** như Kubernetes audit tùy bản cài và cấu hình. **Rule dùng syscall fields không tự áp cho audit plugin events**; event sources và available fields phải được đối chiếu.

| Tín hiệu | Dữ liệu điển hình | Lưu ý |
| --- | --- | --- |
| Process exec | `evt.type=execve`, `proc.name`, `proc.cmdline`, `proc.pname` | Không biết người khởi xướng API nếu không đối chiếu audit |
| File access | `fd.name`, loại open/write/rename, process identity | Path có thể thay đổi qua overlayfs/namespace; cần hiểu file semantics |
| Network syscall | Connect/socket theo field/rule khả dụng | Không thay CNI flow logs, DNS/tầng ứng dụng và cloud audit |
| Container identity | `container.id`, `container.name`, image information nếu enrich được | ID có thể thay theo restart, metadata có thể chậm/thiếu |
| K8s workload | Namespace, Pod, workload owner nếu enrichment khả dụng | Không mặc nhiên tồn tại trên Docker host hoặc mọi node |
| Kubernetes audit (plugin/công cụ khác) | API user, verb, object, response | Nguồn khác syscall; cần bật và bảo vệ audit pipeline |

## 3. Driver, kernel và đặc quyền triển khai

### 3.1 Modern eBPF và các lựa chọn

Falco có thể lấy sự kiện syscall qua **modern eBPF probe** trên Linux kernel hỗ trợ, hoặc các phương án driver khác được bản Falco hỗ trợ như kernel module/legacy eBPF. **Không mặc định** mọi cluster bật `modern_ebpf` sẽ hoạt động: cần kiểm tra kernel features, BPF permissions, kiến trúc node, Linux distribution, runtime, cấu hình sandbox và các hạn chế của managed Kubernetes.

- Modern eBPF giúp tránh một số bước build kernel module theo kernel version, nhưng vẫn cần **quyền quan sát kernel**, tài nguyên và sự tương thích.
- Kernel module có thêm yêu cầu module loading, kernel headers/build compatibility và cơ chế bảo vệ kernel (Secure Boot/lockdown).
- Trong cluster managed/autopilot, có thể **không được phép** chạy DaemonSet có host mounts hoặc BPF privileges. Khi đó cần giải pháp/sensor mà nền tảng hỗ trợ, không tìm cách vượt rào.
- Cập nhật Falco/driver, rule engine, chart và kernel nên có change management, regression tests và rollback.

### 3.2 Vì sao Falco DaemonSet là workload nhạy cảm?

Để giám sát Linux syscalls toàn node, sensor thường cần quyền truy cập kernel và metadata hệ thống vượt mức của một Pod ứng dụng bình thường. Các bản Helm chart có thể khai báo `privileged`, host mounts hoặc Linux capabilities theo driver và phiên bản. **Quyền đó phục vụ instrumentation, không có nghĩa nó an toàn cho mọi workload.**

Biện pháp:

- Chỉ platform/security admin cài đặt vào namespace chuyên biệt, qua Helm chart/image đã được phê duyệt và pin version/digest.
- Xem manifest hiệu lực sau Helm template, gồm ServiceAccount/RBAC, hostPID, hostPath, `securityContext`, requests/limits, tolerations và image pull policy.
- Hạn chế người được sửa ConfigMap/rules/plugin config; rule độc hại hoặc output leak có thể tạo rủi ro.
- Giám sát DaemonSet coverage theo node/OS/arch và tình trạng Ready, không chỉ tổng số Pod.
- Tách `syscall sensor` khỏi plugin/forwarder khi kiến trúc yêu cầu, giới hạn egress tới collector tin cậy.
- Không đặt Falco SA thành `cluster-admin` chỉ để làm giàu metadata; dùng tối thiểu các quyền list/watch cần thiết.

### 3.3 Runtime detection không biến Falco thành admission blocker

Falco thông thường **ghi cảnh báo**, không chặn `execve` đã phát sinh. Các hệ thống phản ứng tự động (ví dụ workflow/SOAR hoặc công cụ response riêng) có thể cô lập Pod hay thay network policy, nhưng đó là **quyền mạnh và quy trình khác**. Không kích hoạt auto-delete/auto-quarantine ở lab mà chưa có owner, policy phê duyệt, guardrails và cách rollback.

## 4. Cấu trúc của Falco rules

Một rule mô tả điều kiện cảnh báo trên event stream:

```yaml
- rule: Lab Marker Shell In Container
  desc: Detect a deliberately marked shell process in a lab container.
  source: syscall
  condition: >
    evt.type in (execve, execveat) and evt.dir = < and
    container.id != host and
    proc.name = sh and
    proc.cmdline contains "falco-lab-marker"
  output: >
    FALCO_LAB_MARKER shell event=%evt.type
    process=%proc.name command=%proc.cmdline
    container_id=%container.id container_name=%container.name
  priority: NOTICE
  tags: [runtime, container, training, synthetic]
```

**Tính chất của rule:**

| Trường | Vai trò |
| --- | --- |
| `rule` | Tên duy nhất để tìm và nhận diện rule trong logs/alerts |
| `desc` | Mô tả mục tiêu, hành vi dự kiến và phạm vi |
| `condition` | Biểu thức lọc các events; phải khớp field và source có thật |
| `output` | Thông điệp có placeholders `%field`; nên tránh trích xuất secret values |
| `priority` | Severity như `DEBUG`, `INFORMATIONAL`, `NOTICE`, `WARNING`, `ERROR`, `CRITICAL`, `ALERT`, `EMERGENCY` theo mức độ hỗ trợ |
| `tags` | Phân nhóm use case, team, framework, training, quy trình routing |
| `enabled` (tùy cấu hình) | Cho phép bật/tắt rule theo phiên bản/cấu hình, không nên dùng như bypass vĩnh viễn |
| `source` (nếu khai báo) | Chỉ định event source, ví dụ syscall, khi hệ thống có nhiều nguồn |

Giải thích expression:

- `evt.type in (execve, execveat)`: quan sát sự kiện chạy chương trình từ syscall phù hợp.
- `evt.dir = <`: chọn chiều **exit event** trong mô hình syscall event của Falco; kiểm tra syntax/driver theo version.
- `container.id != host`: loại sự kiện có container ID là `host`. Không đồng nghĩa mọi host process bị loại nếu metadata runtime không chính xác.
- `proc.name = sh`: giới hạn tên process shell; các loại shell khác cần rule riêng nếu muốn.
- `proc.cmdline contains "falco-lab-marker"`: chỉ bắt **một marker giả được chủ đích đưa vào lệnh**. Đây là bộ lọc cực hẹp cho lab, **không phải rule phát hiện mọi shell bất thường**.
- `output` có prefix `FALCO_LAB_MARKER` giúp tìm test events; command line có thể chứa credential trong đời thật, vì vậy **không đưa `%proc.cmdline` vào log production nếu chưa có policy che dữ liệu và retention phù hợp**.

Một số trường Kubernetes như `k8s.ns.name` hay `k8s.pod.name` chỉ xuất hiện khi phiên bản Falco, container runtime và enrichment/plugin cho phép. Rule demo **không phụ thuộc những field đó** trong điều kiện; khi vận hành thật có thể thêm điều kiện namespace sau khi xác minh source và field names.

### 4.1 Dùng macro và list khi có nhiều rule

```yaml
- list: lab_shell_names
  items: [sh, bash]

- macro: lab_container_exec
  condition: evt.type in (execve, execveat) and evt.dir = < and container.id != host

- rule: Lab Shell Names Example
  desc: Example of list and macro composition; does not perform host writes.
  condition: lab_container_exec and proc.name in (lab_shell_names) and proc.cmdline contains "falco-lab-marker"
  output: "FALCO_LAB_MARKER process=%proc.name container=%container.id"
  priority: NOTICE
  tags: [training]
```

Đây là **biến thể minh họa**, không load cùng rule đầu nếu không có nhu cầu: hai rules cùng match sẽ sinh hai alerts cho một event. Rules phải được load theo đúng thứ tự định nghĩa macro/list và phù hợp cấu hình Falco đang chạy.

### 4.2 Cú pháp đúng chưa có nghĩa cảnh báo hữu dụng

Một rule thực chiến cần:

1. Detection hypothesis rõ: hành vi nào ngoài policy của workload?
2. Một nguồn event và field có thật, kiểm tra được trong bản Falco đang triển khai.
3. Bộ lọc hẹp theo container/namespace/image/workload identity khi metadata đủ.
4. Bảng false positives (debug hợp lệ, health probes, init scripts, package managers).
5. Triage steps và response owner.
6. Metrics về rule hit rate, missing data, event loss và alert latency.
7. Kiểm thử dương/âm không gây thay đổi nhạy cảm và kiểm thử hồi quy khi nâng version/rules.

## 5. Những tín hiệu runtime có giá trị trong container/Kubernetes

| Nhóm hành vi | Ví dụ phòng thủ cần phát hiện | Vì sao đáng quan sát | Cảnh báo không nên kết luận vội |
| --- | --- | --- | --- |
| Shell không dự kiến | Shell được chạy trong container app vốn chỉ chạy webserver | Có thể là `kubectl exec` trái quy trình hoặc exploit dẫn tới process | Có thể là debug có ticket |
| Process bất thường | Package manager/compiler/netcat chạy trong image tối giản | Workload behavior lệch baseline hoặc tool xuất hiện sau compromise | Có thể init/maintenance đã duyệt |
| Write vào path quan trọng | Đổi binary/config/certificate path trong container | Tamper, persistence hoặc thay cấu hình | File path trên overlayfs và writable mounts cần được phân loại |
| Truy cập credentials | Process không thuộc ứng dụng đọc đường dẫn token/secret | Credential access không đúng logic | Không log giá trị credential vào alert |
| Sensitive mount | Container mở Docker socket/runtime socket hoặc path host | Có thể chạm quyền Engine/node | Cần biết mount nào được phê duyệt |
| Network tooling | Process bất thường khởi chạy client mạng | Có thể là thăm dò/lateral movement | Syscall/process event không chứng minh egress thành công |
| Privilege operations | Một process thử tăng quyền hoặc thao tác kernel nhạy cảm | Sai cấu hình privileges hoặc hành vi bất thường | Event phụ thuộc field, driver và syscall coverage |
| Container escape indicators | Tương tác với host namespace, devices hoặc runtime paths | Khả năng ảnh hưởng node | Không tự khẳng định đã escape chỉ từ một alert |

Trong tài liệu này, ví dụ kiểm thử **chỉ sinh shell process có marker giả**. Không thử đọc `/var/run/secrets/kubernetes.io/serviceaccount/token`, `/etc/shadow`, gắn `docker.sock`, mở shell privileged, hoặc gửi dữ liệu ra Internet để chứng minh detection.

## 6. Chuẩn bị môi trường thí nghiệm và điều kiện bảo vệ

### 6.1 Phân chia trách nhiệm rõ ràng

| Công việc | Ai thực hiện | Phạm vi |
| --- | --- | --- |
| Chọn cluster thử nghiệm và kiểm tra node compatibility | Platform/SRE | Node/kernel/arch, managed-cluster restrictions |
| Cài Falco/driver và duyệt host permissions | Platform security | Namespace sensor riêng, chart/rules được pin và review |
| Thêm rule marker giả | Người quản lý Falco qua GitOps | Chỉ lab/staging, có thời hạn xóa |
| Tạo Pod lab ít quyền | Người học có namespace được cấp | Một namespace do chính mình sở hữu |
| Xem alert | Người học theo quyền read-only hoặc SOC hỗ trợ | Chỉ event/alert phù hợp lab; tránh dump toàn bộ logs |
| Đánh giá/tắt rule lab | Platform security | Xóa rule giả, giữ bộ rules production còn nguyên |

**Không có sensor được phê duyệt?** Vẫn có thể làm phần đọc rule, tabletop, và tạo Pod với quyền lab khi được phép. Kết quả phải ghi **`NOT RUN / NO SENSOR`** hoặc `INCONCLUSIVE`, không báo detection PASS. Không được tự cài eBPF/kernel module hoặc tạo DaemonSet `privileged` trên cluster dùng chung.

### 6.2 Điều kiện bắt buộc của môi trường

- Kubernetes cluster lab có Linux worker node, công cụ `kubectl`, quyền create/delete một namespace riêng hoặc namespace lab được platform cấp.
- Falco đã chạy, có syscall source và driver hợp lệ trên **node sẽ chạy Pod**.
- Platform team có thể load rule demo vào cấu hình Falco trong thời gian được duyệt và cho phép đọc thông báo của rule đó qua log hoặc SIEM.
- Kubernetes runtime policy cho phép một Pod non-root, `allowPrivilegeEscalation: false`, `seccompProfile: RuntimeDefault`, `capabilities.drop: ["ALL"]` và một lần `kubectl exec` vào **Pod lab**.
- Không có Secret, service credential, outbound network hoặc PVC trong manifest demo.
- Không dùng một workload production để tạo process giả; không đụng các namespace `kube-system`, workload nhạy cảm hay Falco DaemonSet nếu không phải owner.

### 6.3 Mô hình dữ liệu thí nghiệm

| Giá trị | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| Namespace `falco-runtime-lab` | Ranh giới đối tượng lab | Không dùng nếu namespace đã thuộc người khác |
| Pod `falco-marker-demo` | Workload thử ít quyền | Không chia sẻ host/PVC/secret |
| Container `observer` | Tạo shell process bình thường | Chạy UID 10001 và image demo |
| Marker `falco-lab-marker` | Chuỗi giả trong command line | Không phải credential, không chứa thông tin nội bộ |
| Rule name `Lab Marker Shell In Container` | Chỉ định event muốn quan sát | Không được hiểu là detection production đầy đủ |
| Output prefix `FALCO_LAB_MARKER` | Dùng lọc event test | Không phải đánh dấu độ nghiêm trọng thật |

## 7. Tải và xác minh custom rule an toàn

**Rule dùng cho lab ở mục 4** được platform/security team review và đưa vào bộ rule của Falco qua cơ chế chính thức (chẳng hạn chart `customRules` hoặc GitOps-managed rules mount). Không thay một file rules trong Pod production bằng tay và không ghi đè `falco_rules.yaml` mặc định.

### 7.1 Quy trình chuẩn trước khi bật rule

1. **Xác minh engine/source:** driver syscall đang khỏe, rule fields `evt.type`, `evt.dir`, `container.id`, `proc.name`, `proc.cmdline` có trong phiên bản đang chạy.
2. **Kiểm tra syntax:** dùng lệnh validation hoặc chức năng dry-run/CI ruleset **được chính phiên bản Falco hỗ trợ**, cùng với các default rules/macros nếu rule có phụ thuộc.
3. **Xét phạm vi:** rule chỉ bắt marker giả; tuyệt đối không mở một rule mới phát `proc.cmdline` của mọi process toàn cluster.
4. **Quản trị phiên bản:** gắn change ticket, reviewer, checksum/commit của rules, config version và người chịu trách nhiệm gỡ rule.
5. **Kiểm tra load thành công:** xem log khởi động/rule reload, lỗi syntax, duplicate rule names, enabled/disabled và event pipeline status.
6. **Đo health:** DaemonSet/sensor ready trên Linux node, driver attached, event counters/drop counters ở nguồn telemetry có sẵn.
7. **Thử positive/negative:** ghi thời gian, node, Pod UID và SIEM alert bằng prefix `FALCO_LAB_MARKER`.
8. **Thu hồi:** remove/disable **riêng** rule lab qua GitOps, confirm sensor vẫn hoạt động và các production rules không đổi.

### 7.2 Lưu ý các phiên bản Falco/Helm

Falco chart, container image, cách đặt `customRules`, đường config và các lệnh CLI validation có thể khác giữa phiên bản. Ví dụ thường gặp trong values:

```yaml
# CHỈ MINH HỌA CẤU TRÚC customRules; platform owner phải
# kiểm tra Helm chart values/schema đúng phiên bản, không áp thẳng.
customRules:
  lab-synthetic-marker.yaml: |-
    - rule: Lab Marker Shell In Container
      desc: Detect deliberately marked shell process in a lab container.
      source: syscall
      condition: >
        evt.type in (execve, execveat) and evt.dir = < and
        container.id != host and proc.name = sh and
        proc.cmdline contains "falco-lab-marker"
      output: >
        FALCO_LAB_MARKER process=%proc.name
        container=%container.id cmd=%proc.cmdline
      priority: NOTICE
      tags: [training, synthetic]
```

Đây là một đoạn **values** để thảo luận, không phải Falco CRD được `kubectl apply`. Không nên thay đổi Helm release để làm bài tập nếu bạn không sở hữu chính sách sensor.

### 7.3 Tại sao không filter namespace ngay từ đầu?

Rule demo dùng marker giả để giảm phụ thuộc vào metadata Kubernetes. Trên một số cluster, `k8s.ns.name` có thể bị trễ/rỗng hoặc cần enrichment. Khi đưa rule vào vận hành dài hạn, chỉ thêm điều kiện namespace/image/Pod **sau khi xác minh field thực tế có giá trị**. Nếu điều kiện phụ thuộc metadata thiếu, rule có thể **không match** và khiến bạn tưởng Pod an toàn.

Trong lab, phải correlate alert với **container ID/Pod/node/time**, không chỉ nhìn chuỗi marker. Rule vẫn có thể match một container khác cố tình dùng cùng marker; điều đó không phải bằng chứng của Pod lab.

## 8. Lab A — Kiểm kê Falco sensor và nguồn sự kiện (read-only)

**Mục tiêu:** xác định Falco đang hiện diện ở đâu, ai sở hữu, node nào được bao phủ và log nào chứa event test. Không đọc Secret/config map chứa token, không sửa DaemonSet, không tải kernel module.

### 8.1 Xác nhận cluster và quyền

```bash
set -euo pipefail

kubectl config current-context

# Tên namespace bên dưới chỉ là VÍ DỤ; thay bằng thông tin do
# platform owner cung cấp nếu sensor được cài ở nơi khác.
SENSOR_NS="runtime-security"

kubectl auth can-i get daemonsets.apps -n "$SENSOR_NS"
kubectl auth can-i list pods -n "$SENSOR_NS"
kubectl auth can-i get pods/log -n "$SENSOR_NS"
```

Đây là các câu hỏi RBAC. `yes` không chứng minh DaemonSet Falco tồn tại; `no` nghĩa là thiếu quyền **đọc** từ identity hiện tại, không có nghĩa cluster không triển khai sensor. Nếu `kubectl` báo mất kết nối/API unavailable, ghi `INCONCLUSIVE` và dừng các thao tác tiếp theo.

### 8.2 Tìm sensor đang chạy và tình trạng node coverage

Nếu các quyền phù hợp đã được cấp:

```bash
kubectl get nodes -o wide
kubectl -n "$SENSOR_NS" get daemonsets
kubectl -n "$SENSOR_NS" get pods -o wide
```

Một DaemonSet `DESIRED=4 CURRENT=4 READY=4` cho biết controller đã có bốn Pod ready theo scheduling scope của nó, **không tự chứng minh mọi Linux node đều được quan sát**. Kiểm tra tiếp:

- DaemonSet `nodeSelector`, tolerations, affinity, OS/arch constraints.
- Linux worker nodes trên node pools được bảo vệ; Windows nodes có cơ chế sensor khác nếu cần.
- Pod Falco có thực sự chạy trên **node của Pod lab** hay không.
- Driver/startup log có lỗi `BPF`, `kernel`, `container runtime` hoặc thiếu permission không.
- Mất sự kiện (drops) và output delivery metrics; Ready không đủ chứng minh detection end-to-end.

Nếu môi trường không cấp quyền `get nodes`, yêu cầu platform cung cấp **coverage report**; không đoán.

### 8.3 Ghi bảng bằng chứng

| Thuộc tính | Bằng chứng phù hợp | Kết luận |
| --- | --- | --- |
| Context | `kubectl config current-context` | Đúng cluster được cấp quyền? |
| Falco owner/namespace | GitOps hoặc platform inventory | Ai được sửa rules/DaemonSet? |
| Sensor health | DaemonSet status + Pod status | Ready ở những node nào? |
| Driver loaded | Sensor startup/health/metrics | Syscall source có hoạt động? |
| Output pipeline | Log hoặc SIEM prefix thử nghiệm | Có thể nhận event từ đúng node không? |
| Rule version | Ruleset commit/engine version do owner cung cấp | Rule lab đã được load chưa? |

**PASS tiền điều kiện** chỉ khi có **sensor hoạt động trên đúng node, rule demo đã được load và đường đọc alert được cấp quyền**. Nếu thiếu một trong ba, ghi **NOT READY/INCONCLUSIVE**, không bù bằng cách bật `privileged` cho Pod ứng dụng.

## 9. Lab B — Positive/negative test bằng shell có marker giả

Lab này tạo một Pod không có quyền host, không mount Secret/PVC và không cần mạng ra ngoài. Hai lần `kubectl exec` tạo hoạt động shell bình thường: **lần đầu không chứa marker**, lần sau **chứa marker giả**. Rule chỉ nên bắt lần có marker. Tất cả chỉ áp dụng khi người học có quyền và platform owner đã cài Falco.

### 9.1 Tạo namespace lab có guard

```bash
set -euo pipefail

kubectl config current-context
LAB_NS="falco-runtime-lab"

if kubectl get namespace "$LAB_NS" >/dev/null 2>&1; then
  printf '%s\n' "STOP: namespace $LAB_NS already exists; verify owner" >&2
  exit 1
fi

kubectl create namespace "$LAB_NS"
kubectl label namespace "$LAB_NS" \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  --overwrite
```

**Không chạy** trên cluster dùng chung nếu không có quyền tạo namespace riêng. Nếu namespace đã có sẵn nhưng được admin giao làm lab, cần ghi rõ owner và **không** xóa namespace dùng chung khi dọn.

### 9.2 Pod đơn giản, non-root, không chứa dữ liệu nhạy cảm

Tạo file `falco-marker-demo.yaml` trong **thư mục thực hành của người học**, không ghi thêm tệp vào thư mục bài học:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: falco-marker-demo
  labels:
    app: falco-marker-demo
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: observer
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "sleep 1800"]
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Manifest cố ý không có `hostPID`, `hostPath`, `privileged`, Docker socket, token projection hoặc network port. `busybox` là image lab theo tag; production phải pin digest đã xác minh, scan và tuân thủ admission image policy.

### 9.3 Positive kiểm tra admission và scheduling

```bash
# Server-side dry-run để xác định request được admission chấp nhận.
kubectl create -n "$LAB_NS" \
  --dry-run=server -f falco-marker-demo.yaml -o name

# Chỉ khi dry-run PASS và namespace được cấp quyền:
kubectl create -n "$LAB_NS" -f falco-marker-demo.yaml
kubectl wait -n "$LAB_NS" \
  --for=condition=Ready pod/falco-marker-demo --timeout=120s
kubectl get pod falco-marker-demo -n "$LAB_NS" -o wide
```

Nếu bị từ chối bởi image policy, RBAC, PSA, quota hoặc node không có capacity, **không nới chính sách** để ép lab chạy. Ghi nguyên nhân và yêu cầu platform hỗ trợ. `Ready` chỉ chứng minh Pod có thể chạy, **không** chứng minh Falco đã bắt event.

### 9.4 Định vị sensor trên cùng node của Pod

```bash
LAB_NODE="$(kubectl get pod falco-marker-demo -n "$LAB_NS" \
  -o jsonpath='{.spec.nodeName}')"
printf 'Lab node: %s\n' "$LAB_NODE"

# Đặt theo namespace sensor được platform team xác nhận.
SENSOR_NS="${SENSOR_NS:-runtime-security}"
kubectl -n "$SENSOR_NS" get pods -o wide
```

Chọn **Falco sensor Pod nằm trên đúng node `LAB_NODE`** từ danh sách trên, thông qua owner/nhãn/DaemonSet đã xác minh. Không lấy log của Pod Falco ngẫu nhiên ở node khác rồi kết luận rule không match. Nếu SIEM tập trung, lọc theo node, container ID và khoảng thời gian tương ứng.

Đặt biến `FALCO_POD` **theo tên sensor đã quan sát** (không dùng giá trị dưới đây nguyên văn):

```bash
FALCO_POD="REPLACE_WITH_FALCO_POD_ON_LAB_NODE"
```

Nếu không có Falco Pod trên node này hoặc người học không có quyền đọc logs, ghi **COVERAGE GAP/INCONCLUSIVE** và dừng bước assertion. Cần xác minh **container name** trong Falco Pod trước khi dùng `-c falco` nếu có nhiều containers.

### 9.5 Negative test — shell bình thường, không có marker

```bash
kubectl exec -n "$LAB_NS" pod/falco-marker-demo \
  -c observer -- sh -c 'printf "%s\n" normal-lab-check'
```

**Kỳ vọng:** rule **`Lab Marker Shell In Container` không sinh alert mới**, vì command line không chứa `falco-lab-marker`. Nhưng các rules production khác có thể cảnh báo `Terminal shell in container` — **đó không phải thất bại của rule marker**. Đánh dấu baseline timestamp/truy vấn SIEM trước khi chạy positive, chỉ so số sự kiện **đúng rule/prefix** trong khoảng thời gian negative.

### 9.6 Positive test — lệnh shell có marker giả

```bash
kubectl exec -n "$LAB_NS" pod/falco-marker-demo \
  -c observer -- sh -c 'printf "%s\n" falco-lab-marker'
```

**Kỳ vọng:** trong thời gian event latency/SIEM ingestion được chấp nhận, xuất hiện cảnh báo `FALCO_LAB_MARKER` với `proc.name=sh`, cmdline chứa marker, container ID tương ứng Pod lab, node/time trùng hoạt động. Vì đây là `kubectl exec` đã được phép trong lab, alert **đúng rule** nhưng hành vi là **synthetic/authorized**, không tự tạo incident bảo mật.

### 9.7 Tìm log sensor theo node (khi được cấp quyền)

```bash
# Chỉ khi FALCO_POD đã được xác minh từ bước 9.4;
# thay -c falco nếu container sensor dùng tên khác.
kubectl -n "$SENSOR_NS" logs "$FALCO_POD" \
  -c falco --since=5m --timestamps \
  | grep 'FALCO_LAB_MARKER'
```

Nếu Falco gửi alert **chỉ qua sidecar/forwarder/SIEM**, nó có thể không hiện ở stdout. Khi đó truy vấn collector theo prefix, time, node và container ID, **không** tự sửa Falco DaemonSet/output config để làm bài tập. Nếu không tìm thấy alert, lần lượt kiểm tra: event source, rule load, driver health, Pod/node coverage, labels/metadata, event loss, output sink và thời gian chờ ingestion.

### 9.8 Bảng bằng chứng và tiêu chí PASS

| Test | Kỳ vọng | PASS khi | INCONCLUSIVE khi |
| --- | --- | --- | --- |
| Pod admission | ALLOW theo policy | Server-side dry-run chấp nhận | Bị RBAC/image policy/PSA khác từ chối |
| Sensor coverage | Falco trên node Pod | Có sensor healthy và rule loaded | Node không có sensor hoặc thiếu quyền |
| Negative (normal marker) | Không có **alert mới của rule lab** | So sánh đúng khoảng thời gian/event prefix | Không truy vấn log được hoặc clock chưa đồng bộ |
| Positive (synthetic marker) | Có alert `FALCO_LAB_MARKER` | Match process, container, time/node | Có alert nhưng không chứng minh của Pod lab |
| Tác động hạ tầng | Không tăng quyền host/Pod | Không privileged/hostPath/secret, không network test | Bị buộc nới policy để chạy |

**Cảnh báo:** Không chỉ dựa vào `kubectl exec` exit 0 rồi ghi detection PASS. Exit 0 chứng minh lệnh chạy, **không** chứng minh sensor thấy event. Tương tự, một log prefix cũ không chứng minh event thuộc lần test mới; phải đối chiếu thời gian và container ID.

### 9.9 Dọn tài nguyên đúng chủ sở hữu

```bash
# Kiểm tra context/namespace và danh sách trước khi xóa.
kubectl config current-context
kubectl get pod falco-marker-demo -n "$LAB_NS" -o wide

# Chỉ xóa Pod lab do chính người học tạo.
kubectl delete pod falco-marker-demo -n "$LAB_NS" --ignore-not-found

# Chỉ khi namespace được tạo riêng tại bước 9.1 và không có tài nguyên của ai khác:
kubectl delete namespace falco-runtime-lab
```

Không xóa namespace được platform cấp dùng chung, không chạy `kubectl delete pod --all -A` và **không** xóa DaemonSet Falco/sensor để “dọn lab”. Platform owner cần remove **riêng rule marker** khỏi bộ rules sau buổi thực hành, xác minh sensor vẫn hoạt động và rules production không bị mất.

## 10. Lab C — Tabletop: từ một cảnh báo đến kết luận có bằng chứng

Lab này dùng **alert giả**, không tạo tiến trình nghi vấn hay truy cập credential. Giả sử cùng ngày, hệ thống nhận hai bản ghi sau:

```text
# Event A — dữ liệu GIẢ, không phải log đã thu từ cluster.
time=2026-12-14T03:15:00Z
rule="Lab Marker Shell In Container"
priority=NOTICE
message="FALCO_LAB_MARKER shell event=execve process=sh command=sh -c 'printf falco-lab-marker'"
container.id="lab-container-id-example"
node="linux-worker-02"
k8s.namespace="falco-runtime-lab"
k8s.pod="falco-marker-demo"

# Event B — dữ liệu GIẢ, không có credential thật.
time=2026-12-14T04:30:00Z
rule="Unexpected Shell In Production Container"
priority=WARNING
process="sh"
container.id="unknown-container-id"
node="linux-worker-03"
k8s.namespace="payments"
k8s.pod="payment-api-replica"
change.ticket="not-known"
```

### 10.1 Phân tích Event A

1. Người học có ticket và log `kubectl exec` của lab, đúng thời gian và đúng Pod.
2. Event có prefix, process, container ID và node khớp test.
3. Quyết định: **detector test PASS; hoạt động benign/authorized**. Không tự động mở security incident, không cách ly Pod lab như một cuộc tấn công.
4. Bằng chứng lưu: ID rule, revision, sensor status, context, Pod UID, node, thời gian UTC, kết quả negative/positive; không lưu token.

### 10.2 Phân tích Event B

Đây là tín hiệu đáng điều tra, **chưa đủ để tuyên bố compromise**:

1. Xác minh event thật hay dữ liệu mô phỏng; xác định nguồn logs và độ tin cậy.
2. So Pod owner, image digest, process tree, deployment change window và danh tính `kubectl exec` từ Kubernetes audit.
3. Kiểm tra các hoạt động sau event: process descendants, mounts, file writes, outbound flows, cloud credential usage.
4. Nếu có dấu hiệu lạm dụng, incident commander quyết định cô lập theo runbook; bảo toàn evidence trước khi dọn.
5. Nếu đúng ticket debug hợp lệ, phân loại **expected but noisy** hoặc rule cần scope; không tự động xóa log/rule.

### 10.3 Bảng quyết định cho analyst

| Câu hỏi | Evidence cần tìm | Nếu thiếu |
| --- | --- | --- |
| Alert thuộc node/Pod nào? | Container ID → Pod UID → node → controller owner | `UNKNOWN`, không đoán từ tên ngắn |
| Process có thực thi không? | Falco event, timestamp, process executable/argv | Check sensor drops/field coverage |
| Ai gọi `kubectl exec`? | K8s API audit với user, verb, Pod, response code | Không gán thủ phạm theo `user.name` Linux |
| Workload có được phép chạy shell? | Service runbook, approved debug ticket, release notes | Escalate owner, không đánh dấu benign tự động |
| Có dấu hiệu credential access? | Tín hiệu truy cập **metadata**, KMS/cloud audit, mounts review | Không đọc Secret thô để “xác minh” |
| Có lateral movement hoặc egress bất thường? | CNI flow logs, proxy/DNS logs, cloud audit | Đánh giá coverage gap |
| Có nên cô lập ngay? | Impact, data classification, ongoing harm, IR policy | Quyết định bởi incident commander |

**Đầu ra của lab C:** một phiếu triage có verdict `EXPECTED_TEST / BENIGN_WITH_TICKET / SUSPICIOUS_NEEDS_INVESTIGATION / CONFIRMED_INCIDENT / INCONCLUSIVE` và đường dẫn tới bằng chứng. Quyết định phải gắn với facts; không khẳng định Event B bị tấn công chỉ từ một shell.

## 11. Tương quan Falco với Kubernetes audit và log ứng dụng

Falco quan sát **process/runtime behavior** trên node; Kubernetes API audit (khi bật) ghi nhận **ai gọi API**, bao gồm các hành vi như `create pods/exec`. Hai nguồn này cần nối qua các khóa như:

- UTC timestamp với sai lệch clock đã biết;
- cluster ID và node name;
- namespace, Pod name, **Pod UID** và container ID;
- API user/impersonation identity và verb/subresource từ audit;
- image digest, owner references và GitOps revision;
- process name/command (có lọc dữ liệu nhạy cảm).

```mermaid
flowchart LR
    A["Kubernetes audit: caller + pods/exec"] --> C["Correlation by Pod UID + time"]
    B["Falco syscall: execve + process + container"] --> C
    D["GitOps: deployer + image digest"] --> C
    E["Runtime network + cloud audit"] --> C
    C --> F["Incident evidence with confidence"]
```

**Ví dụ phân biệt danh tính:**

- Falco `user.name`/`user.uid` thường là **Linux identity của process**, không phải username của người gọi API.
- Kubernetes audit `user.username` là **API caller** theo cơ chế authentication/impersonation. Cần xét proxy/controller thực hiện thao tác thay user.
- Nếu Pod chạy `runAsUser: 10001` và Falco báo UID 10001, **không đủ** để kết luận developer có UID 10001 đã chạy lệnh.

Nếu Kubernetes audit không được bật hoặc không lưu subresource events đủ chi tiết, phải ghi **giới hạn attribution**. Không sinh một danh tính “có vẻ đúng” từ tên container hay người sở hữu Git repository.

### 11.1 Phân loại thời gian và tương quan

Một lệnh `kubectl exec` có thể sinh nhiều syscall events; một action ứng dụng có thể chạy nhiều child processes. Vì vậy:

- Dùng cửa sổ thời gian đủ để xét collector latency, nhưng không quá rộng khiến gán sai.
- Tận dụng Pod UID/container ID hơn chỉ Pod name (Pod bị tạo lại có thể trùng tên).
- Lưu event count và dedup key nếu dùng SIEM.
- Không suy luận `1 alert = 1 hành vi người dùng` hoặc `1 command = 1 syscall event`.
- Phân biệt **event_time** với **ingestion_time** để đo trễ và điều tra khi collector offline.

## 12. False positives, false negatives và cách tuning

### 12.1 Từ một alert tới quyết định

| Khái niệm | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **True signal, benign action** | Admin được duyệt chạy shell để debug | Gắn ticket, có thể điều chỉnh scope hoặc giảm severity/routing |
| **Actionable true positive** | Shell trong ứng dụng production không có ticket và có dấu hiệu độc hại | Điều tra/ứng phó theo runbook |
| **False positive theo policy** | Rule coi init shell được phê duyệt là hành vi bất thường | Tuning điều kiện chính xác, giữ event cần thiết |
| **False negative** | Một process rủi ro không match vì rule chỉ lọc `sh`, nó chạy `bash` | Bổ sung detection hypothesis/test sau review |
| **Telemetry gap** | Không có sensor trên node hoặc metadata trống | Sửa coverage/driver/enrichment, không “tune rule” mù |
| **Unknown** | Log thiếu/trễ hoặc không xác thực được | Ghi `INCONCLUSIVE` và chuyển tới owner |

Khái niệm **true/false positive** tùy cách định nghĩa ground truth. Một rule kỹ thuật đúng khi bắt `sh`, nhưng incident triage có thể xếp hành vi là **benign**. Tránh đánh đồng “rule match” với “đã có tấn công”.

### 12.2 Những nguyên tắc tuning

1. Bắt đầu từ **mô hình ứng dụng**: web service bình thường có khởi chạy shell hay trình biên dịch không?
2. Đặt phạm vi theo image digest, namespace/Pod/container và process tree khi field được enrich đủ tin cậy.
3. Dùng **Falco macros/lists/exceptions** để mô tả hành vi được phép, không chèn hàng trăm tên Pod vào expression.
4. Mọi ngoại lệ có owner, lý do, expiry/review date và ví dụ test hồi quy.
5. Đảm bảo negative test vẫn không match và positive test vẫn match sau mỗi thay đổi.
6. Cẩn trọng với `proc.cmdline` và `fd.name`: dữ liệu có thể mang token, tên file nhạy cảm hoặc PII; hạn chế logging và quyền đọc.
7. Đo alert volume, node coverage, event drops, field missing rate và latency trước/sau tuning.
8. Nếu rule quá đắt, giảm số điều kiện tính toán chi phí cao và sử dụng prefilter theo event types; kiểm tra CPU overhead của Falco.

### 12.3 Những cách “giảm noise” nguy hiểm

- Tắt **tất cả** process execution rules vì một app thường chạy shell.
- Exclude toàn bộ namespace production mà không có security review.
- Thêm wildcard image/registry hoặc role name vào allowlist không có TTL.
- Chỉ cho phép rule trên một node rồi công bố coverage toàn cluster.
- Chuyển mọi `WARNING/CRITICAL` thành `INFORMATIONAL` và tắt routing SIEM.
- Loại bỏ output fields quan trọng khi chưa giữ đường điều tra thay thế.

Tuning phải giữ nguyên detection intent; nếu nghiệp vụ thật thường xuyên cần shell, vấn đề có thể nằm ở **quy trình vận hành/debug**, không chỉ cấu hình Falco.

## 13. Thiết kế cảnh báo đủ hành động nhưng không làm lộ dữ liệu

Một cảnh báo hữu dụng nên có:

| Thành phần | Vì sao cần | Cảnh báo quyền riêng tư |
| --- | --- | --- |
| Timestamp UTC & ingest time | Correlation và tính latency | Tránh thời gian local không có múi giờ |
| Rule name/ID, version, priority | Tra detection hypothesis và xử lý | Priority không thay impact/severity điều tra |
| Cluster/node/namespace/Pod UID | Chỉ đúng nơi phát sinh | Không dùng Pod name làm khóa duy nhất |
| Container ID + image digest | Kiểm tra runtime artifact | Digest được pin, không chỉ tag |
| Process & parent info | Hiểu cây tiến trình | `proc.cmdline` có thể chứa secret |
| User UID/ServiceAccount metadata | Phân biệt Linux/K8s identity | Không suy luận user API từ Linux UID |
| Event fields phù hợp | Vì sao rule match | Không dump `/proc/<pid>/environ`, token hoặc payload thô |
| Owner/team & runbook | Ai phải phản hồi | Tránh tự động gửi logs tới kênh công khai |
| Correlation ID + detector health | Debug telemetry gap/dedup | Bảo vệ access log/SIEM |

### 13.1 Falco priority khác incident severity

Rule `priority: NOTICE` trong lab chỉ phản ánh mức độ được gán trong ruleset. Khi triage, severity của incident còn phụ thuộc asset criticality, credential access, network exposure, điều tra có thật và quyền owner. Một process `sh` trong Pod thử nghiệm có thể là bình thường; cùng tín hiệu trong container vận hành KMS, kèm đường truy cập credential bất thường, có thể cần xử lý khẩn.

### 13.2 Routing và độ tin cậy

- Có thể gửi Falco events qua stdout/log collector, hoặc thành phần tích hợp/forwarder được tổ chức duyệt (ví dụ Falcosidekick trong những kiến trúc hỗ trợ).
- Bảo đảm TLS/auth, network policy, retention, redaction và giới hạn quyền đọc SIEM.
- Khi output sink không khả dụng, cần metrics và cơ chế buffer/retry nếu công cụ hỗ trợ; không mặc định mọi alert đều được lưu vĩnh viễn.
- Bảo vệ rule/config từ việc sửa trái phép; log thay đổi nguồn và người duyệt.
- Định nghĩa **SLO phát hiện** gồm node coverage, drops, event→alert latency, alert delivery và thời gian phản hồi.

## 14. Runbook ứng phó sự cố runtime có Falco alert

Tình huống: Falco cảnh báo shell không dự kiến trên Pod xử lý thanh toán; đồng thời phát hiện process mạng lạ trong cùng khoảng thời gian.

### 14.1 Chuỗi quyết định

1. **Verify signal:** Alert thuộc rule nào, nguồn `syscall` nào, sensor trên node nào, driver/drops có bình thường không?
2. **Xác định workload:** cluster, namespace, Pod UID, container ID, image digest, owner, ServiceAccount, node.
3. **Tìm hành động hợp lệ:** GitOps deployment/rollout có thay đổi không; có ticket debug/exec được phê duyệt không?
4. **Liên kết bằng chứng:** Kubernetes audit `pods/exec`, runtime process tree, network flow, DNS, cloud IAM/KMS và registry audit.
5. **Đánh giá nguy cơ:** Có process bất thường/credential access/egress? Dữ liệu nhạy cảm có nguy cơ bị lộ không?
6. **Containment có kiểm soát:** incident commander quyết định giới hạn egress, revoke identity, cô lập Pod/node hoặc tạm ngưng rollout tùy mức độ; bảo toàn chứng cứ.
7. **Khắc phục:** vá bug/vulnerability, thay image từ digest đáng tin, thu hồi/rotate Secret/credential đã có nguy cơ, review RBAC/PSA/NetworkPolicy.
8. **Khôi phục và theo dõi:** verify signed image/provenance, redeploy, regression tests, Falco rules và signal health.
9. **Postmortem:** detection gap, false positive/negative, timeline, data exposure, owner, thời hạn remediation.

**Không tự xóa Pod hoặc node vừa có alert** nếu chưa xác định ảnh hưởng và nhu cầu forensic; nhưng cũng không tiếp tục cho workload nghi rò dữ liệu hoạt động vô hạn chỉ vì muốn giữ log. Quyết định theo playbook của tổ chức và người chỉ huy sự cố.

### 14.2 Không đánh đồng response với detection

Falco phát cảnh báo khi event khớp rule, **không** bảo đảm syscall bị chặn hoặc payload chưa kịp gửi. Nếu tổ chức sử dụng một công cụ tự động cách ly Pod sau Falco alert, hãy có:

- danh mục rule được phép tự động xử lý và ngưỡng confidence;
- phân quyền service account ít nhất có thể, không `cluster-admin` toàn diện;
- cơ chế dry-run, phê duyệt và giới hạn rate/namespace;
- tránh xóa nhầm Pod quan trọng, kiểm tra PodDisruptionBudget/SLO;
- audit trail và rollback;
- đánh giá nguy cơ attacker gây alert giả để kích hoạt DoS qua auto-response.

Lab marker **tuyệt đối không** được gắn action tự động xóa Pod ngoài phạm vi lab.

## 15. Độ bao phủ và độ tin cậy của detector

Có Falco không đồng nghĩa **mọi workload đã được giám sát**. Cần đo ba lớp: **coverage vật lý** (sensor/driver chạy trên Linux node nào), **coverage logic** (rules, fields, exceptions và enrichment có phù hợp không) và **coverage đầu ra** (alert có đến collector/on-call đúng thời gian không).

| SLI/SLO | Cách đo | Khi suy giảm |
| --- | --- | --- |
| Node coverage | Linux nodes được yêu cầu so với nodes có sensor healthy | Review DaemonSet selectors, taints, OS/arch, managed nodes |
| Syscall drops | Counters driver/Falco theo phiên bản | Điều tra CPU, event volume, backpressure |
| Rule load success | Log load/reload, hash ruleset và enabled state | Không tuyên bố coverage khi rule không được load |
| Field enrichment | Tỷ lệ events có container/Pod identity cần thiết | Kiểm tra runtime metadata và plugin |
| Detection test rate | Marker test PASS trên node được chọn | Tìm nguyên nhân source → rule → output |
| Event-to-alert delay | UTC event time so với alert/ingestion time | Kiểm tra output, forwarding, buffering |
| Alert-to-analyst delay | Alert đến SIEM so với on-call notification | Xem routing/queues/dedup |
| Exception expiry | Thời gian tới lúc thu hồi rule exception | Kiểm soát exception debt |

Không gán SLO 100% nếu chưa đo. Với managed nodes hoặc sandboxed workloads, driver/kernel/namespace isolation có thể làm syscall visibility khác nhau; ghi **coverage gap có bằng chứng** và bổ sung telemetry hợp lệ.

### 15.1 Quy trình điều tra khi không có alert

```mermaid
flowchart TD
    A["Lệnh marker đã được cho phép"] --> B{"Process thực sự chạy trong Pod?"}
    B -- "Không" --> C["Kiểm tra RBAC/Pod Ready/exec"]
    B -- "Có" --> D{"Falco trên đúng node?"}
    D -- "Không" --> E["Coverage gap"]
    D -- "Có" --> F{"Driver và rule healthy?"}
    F -- "Không" --> G["Sửa syscall source/rules/drop events"]
    F -- "Có" --> H{"Fields và condition có match?"}
    H -- "Không" --> I["Xem evt.dir, proc.name, cmdline, container.id"]
    H -- "Có" --> J{"Output có đến sink?"}
    J -- "Không" --> K["Kiểm tra collector/latency"]
    J -- "Có" --> L["Correlate time + container ID + node"]
```

Falco không mặc định xuất toàn bộ syscall events thô thành logs; khi rule không match có thể không có dòng nào. Dùng metrics/driver health, rule validation và test có kiểm soát để phân biệt **không có hành vi** với **không thấy hành vi**.

## 16. Vận hành Falco rules bằng GitOps/CI

Quy trình đề xuất: **rule PR** → review detection hypothesis, privacy và blast radius → validation cú pháp/fields → test dương/âm trên staging → rollout có giám sát → quan sát noise/drops/latency → ghi rollback/tuning.

Mỗi rule cần có owner, source (`syscall` hoặc plugin), engine/driver/version requirements, rule ID, tags, severity, test cases, runbook, exception TTL và evidence từ môi trường thử nghiệm.

### 16.1 Bảo vệ quyền chỉnh sửa ruleset

1. Chỉ platform/security owner có quyền sửa DaemonSet/Helm values/rules ConfigMap và output pipelines.
2. GitOps PR phải có review/commit history; không thay rules nóng để che alert.
3. Phát hiện khi có rule bị disable, exception wildcard, collector đổi endpoint hoặc sensor mất coverage.
4. Không cho developer tự chỉnh nhãn namespace để vượt điều kiện phát hiện.
5. Sau mỗi thay đổi Falco/kernel/container runtime, chạy lại positive/negative test và đo hiệu năng.
6. Không gắn auto-response cho rule lab; với rules production phải có dry-run, quyền tối thiểu và rollback.

### 16.2 Falco bổ sung chứ không thay prevention

Tiếp tục yêu cầu signed image/provenance, vulnerability scan/SBOM, Pod Security Admission, least-privilege Linux, seccomp/LSM, Kubernetes RBAC, hạn chế `pods/exec`, NetworkPolicy/egress và bảo vệ credential. **Falco không tự chặn syscall**: nếu detection pipeline lỗi, lớp prevention vẫn phải giới hạn thiệt hại.

## 17. Troubleshooting thực tế

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra an toàn |
| --- | --- | --- |
| Falco Pod không Ready | Kernel, eBPF permission, chart config, resource quota | Platform xem DaemonSet events/driver logs, không nới quyền app |
| Driver không attach | Kernel feature/lockdown, BPF permissions, managed-node policy | Health, driver compatibility, provider support |
| Rule YAML parse fail | Field/operator, macro chưa định nghĩa, version khác | Validate ruleset theo bản Falco thực tế |
| Không bắt marker | Lệnh không tạo `execve` phù hợp, rule chưa load, sai node | Kiểm tra process, driver, fields và container ID |
| Thiếu Pod metadata | Enrichment bị trễ/không hỗ trợ | Correlate container ID với Pod UID bằng nguồn được phép |
| `kubectl exec` bị Forbidden | Thiếu `pods/exec` hoặc admission chặn | INCONCLUSIVE; không xin quyền rộng để ép test |
| Falco stdout không có alert, SIEM có | Alert gửi qua forwarder khác | Kiểm tra đúng output sink và time window |
| Cảnh báo cũ bị lẫn test mới | Query window quá rộng, không so event time | Lọc thời gian/Pod UID/container ID |
| Cùng command có nhiều alerts | Nhiều syscall/rule, forwarder retry | Dedup bằng ID/time/rule, không xóa dữ liệu thô tùy tiện |
| Alerts quá nhiều | Rule rộng hoặc app hợp lệ có shell | Scope theo owner/workload, có exception review |
| `proc.cmdline` là `<NA>` hoặc bị cắt | Event capture/field không đủ hoặc bị redaction | Kiểm tra field/driver, không bịa argv |
| Một node không có Falco | Taint, selector, OS/arch hoặc unsupported driver | Coverage inventory, platform owner |
| Alert latency cao | Collector/forwarder bị backpressure | Đối chiếu event/ingestion time và drop metrics |

### 17.1 Phân loại kết quả phải nhất quán

| Trường hợp | Kết luận |
| --- | --- |
| Negative không marker không có alert lab; positive marker có alert đúng container/time | **PASS detection test trong phạm vi lab** |
| Positive marker chạy, sensor khỏe nhưng không alert sau SLO | **FAIL detection test** |
| Pod không chạy hoặc exec bị RBAC từ chối | **INCONCLUSIVE về detection** |
| Không có sensor trên node của Pod | **FAIL coverage, INCONCLUSIVE detection test** |
| SIEM có alert marker nhưng không chứng minh thuộc Pod/time mới | **INCONCLUSIVE attribution** |
| Default rule khác báo shell trong negative case | Không phải FAIL của rule marker; đánh giá noise riêng |
| Alert tới đúng event nhưng sau SLO | Detection có thể PASS, **latency SLO FAIL** |

## 18. Checklist kiểm chứng Falco runtime monitoring

### Platform và driver

- [ ] Falco được platform phê duyệt, triển khai bằng chart/image/ruleset đã kiểm chứng; không tự cài sensor quyền host trên production.
- [ ] Driver syscall có health evidence, đúng kernel/arch và phiên bản Falco; host permissions đã được review.
- [ ] Coverage inventory có node pool, Linux node count, DaemonSet Ready, selectors/taints và exceptions.
- [ ] ServiceAccount/RBAC, `securityContext`, hostPath, network egress và log delivery của sensor có owner.
- [ ] Có metrics/alert cho driver failure, dropped events, reload fail, missing sensor và output outage.

### Detection rules

- [ ] Rule mô tả detection hypothesis, source, fields, priority, tags, owner và runbook.
- [ ] Đã xác minh field availability; không phụ thuộc metadata Kubernetes chưa được enrich.
- [ ] Có positive/negative regression tests; rule không quá rộng gây noise hoặc quá hẹp tạo false negative.
- [ ] Exception/allowlist có phạm vi, ticket, TTL và người duyệt, không tắt toàn bộ ruleset.
- [ ] Không in Secret, token, private key hoặc PII qua `proc.cmdline`/environment/debug output.
- [ ] Collector/SIEM có auth/TLS/retention/redaction và hỗ trợ correlation theo container/Pod/time.
- [ ] Thay đổi ruleset và sensor được audit/GitOps review, có rollback.

### Lab và kiểm chứng end-to-end

- [ ] Context Kubernetes đúng **cluster lab**, namespace thuộc người thực hành, không đụng production.
- [ ] Falco sensor nằm **trên đúng node** Pod demo; syscall source/rule được load.
- [ ] Pod có `runAsNonRoot`, seccomp, cap-drop, no-new-privileges, token automount off; không hostPath/privileged.
- [ ] Negative `normal-lab-check` không sinh alert **mới của rule marker**.
- [ ] Positive `falco-lab-marker` có alert đúng rule, container ID, node, event timestamp và test window.
- [ ] Không coi một log cũ hoặc event không khớp attribution là PASS.
- [ ] Có evidence của metric drops, delivery path và thiếu metadata; biết khi nào ghi `INCONCLUSIVE`.
- [ ] Không đọc Secret thật, không mount Docker/CRI socket, không chạy network scan/attack trong lab.
- [ ] Dọn **đúng** Pod/namespace do mình tạo; platform owner gỡ riêng rule training sau khi hoàn tất.

### Điều tra và ứng phó

- [ ] Alert triage đối chiếu Kubernetes audit, GitOps owner, cloud/network logs và change ticket.
- [ ] Phân biệt Linux `user.name` với Kubernetes API caller identity.
- [ ] Có workflow phân loại benign debug, suspicious, incident và unknown; alert không tự chứng minh compromise.
- [ ] Incident runbook nêu containment, forensic collection, credential rotation, image rebuild, SLO và rollback.
- [ ] Nếu có response automation, quyền của nó được giới hạn và đã qua dry-run/approval.

## 19. Câu hỏi tự kiểm tra

1. Falco bổ sung những thông tin nào mà image scan và signature verification không cung cấp?
2. Vai trò driver, Falco rule engine, metadata enrichment và output collector khác nhau thế nào?
3. Falco syscall event source khác Kubernetes audit event source ở đâu?
4. Vì sao Falco DaemonSet có thể cần quyền kernel/host, và ai nên quản lý các quyền đó?
5. Trong rule marker, `evt.type in (execve, execveat)` và `evt.dir = <` có vai trò gì?
6. `container.id != host` có tự chứng minh event thuộc namespace lab không?
7. Vì sao rule lọc `proc.cmdline contains "falco-lab-marker"` phù hợp cho lab nhưng không thể thay một rule production?
8. Làm sao phân biệt `kubectl exec` có ticket hợp lệ với thực thi process từ lỗ hổng?
9. Vì sao Linux `user.name` không xác định được người gọi Kubernetes API?
10. Nếu Pod chạy nhưng không có Falco sensor trên node, “không có alert” nên được phân loại thế nào?
11. Một rule load thành công nhưng SIEM không nhận event, cần kiểm tra những lớp nào?
12. Tại sao command line output có thể làm lộ credential và cách giảm rủi ro?
13. Một shell alert có đủ kết luận container escape hay data exfiltration không?
14. Tại sao test âm phải chỉ xét **rule marker** chứ không phải mọi Falco alert?
15. Khi một event báo trễ so với SLO nhưng attribution đúng, detection PASS và latency SLO có thể khác nhau thế nào?
16. Nếu nhiều alerts cùng xuất hiện sau một `kubectl exec`, cần làm gì để tránh triage trùng?
17. Vì sao không nên tự động xóa Pod production khi Falco thấy shell?
18. Những gì cần kiểm chứng sau Falco ruleset upgrade hoặc Linux kernel update?

## Tài liệu tham khảo chính thức

- [Falco — Documentation](https://falco.org/docs/): kiến trúc, runtime security và các cấu phần Falco.
- [Falco — Rules](https://falco.org/docs/concepts/rules/): conditions, outputs, fields, macros, lists, rule priorities và tags.
- [Falco — Event sources](https://falco.org/docs/concepts/event-sources/): syscall và plugin sources.
- [Falco — Installation](https://falco.org/docs/getting-started/installation/): cài đặt theo môi trường, kernel và driver compatibility.
- [Falco — Kernel event source](https://falco.org/docs/concepts/event-sources/kernel/): cách thu thập kernel events và các lựa chọn driver.
- [Falco Security — Helm charts](https://github.com/falcosecurity/charts): Helm chart, `customRules` và values theo phiên bản.
- [Falco — Rules repository](https://github.com/falcosecurity/rules): rules cộng đồng để review, không copy vào production mà không kiểm chứng.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): API audit giúp truy danh tính gọi `pods/exec`.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): hardening mức Baseline/Restricted.
- [Kubernetes — RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): quyền `pods/exec`, `pods/log` và API controls.

**Lưu ý về phiên bản:** Falco, Helm chart, driver, field names, Kubernetes enrichment và output options có thể thay đổi theo release. Trước khi dùng production, đối chiếu tài liệu của **bản Falco/cluster đang chạy**, sensor permissions, node/kernel support và tình trạng triển khai thực tế. Các lab trong bài được mô tả bằng dữ liệu giả; không có yêu cầu triển khai sensor có quyền host hoặc mô phỏng tấn công trên cluster production.

**Ghi nhớ:** Falco phát hiện **hành vi runtime**, không mặc nhiên ngăn hành vi ấy. Một cảnh báo đáng tin cần đi qua đủ chuỗi **syscall/plugin event → driver → rule/fields → đúng node/container → collector/SIEM → triage**. Không có alert không chứng minh an toàn nếu thiếu coverage. Hãy kiểm thử bằng marker giả với nhánh âm/dương, bảo vệ quyền của sensor, giữ phòng ngừa bằng RBAC/Pod Security/seccomp/NetworkPolicy và ứng phó dựa trên bằng chứng.
