# Phát hiện shell ngoài dự kiến và công cụ được tải vào container

> **Chương:** Giám sát runtime  
> **Bài học:** Phát hiện shell ngoài dự kiến và công cụ được tải vào container  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — xây dựng tư duy bảo mật container từ image build, quét lỗ hổng/SBOM, provenance, registry, secrets, bảo vệ Linux/Kubernetes và admission policy đến runtime monitoring, điều tra và ứng phó sự cố.

## 1. Tình huống mở đầu: ứng dụng vẫn Ready nhưng có tiến trình lạ

Một dịch vụ xử lý đơn hàng triển khai bằng image đã ký, chạy dưới UID không phải root, drop tất cả Linux capabilities và dùng Kubernetes Pod Security Restricted. Ứng dụng bình thường chỉ khởi chạy một tiến trình server. Tuy nhiên, sau một lỗi thực thi mã từ xa trong lớp xử lý request, trong container xuất hiện:

- Một tiến trình `sh` hoặc `bash` không nằm trong cây tiến trình kỳ vọng.
- Một trình tải như `curl`, `wget` hoặc một API tải file nằm trong ứng dụng.
- Một tệp mới ghi vào `/tmp` hay writable volume, có thể mang tên trông giống tiện ích quản trị.
- Một executable hoặc script được chạy từ đường dẫn writable trước đó không có trong image.
- Lưu lượng outbound tới đích mà dịch vụ chưa từng cần.
- Pod vẫn `Running/Ready`, CPU có thể thấp và vulnerability scan image ban đầu vẫn “sạch”.

Đây là **runtime drift**: hành vi thực tế của workload khác với hành vi được xây dựng, review và cho phép. Việc image được ký và không có CVE đã biết **không chứng minh** tiến trình lúc chạy không bị chiếm. Runtime monitoring cần phát hiện dấu hiệu mới, gắn đúng Pod/container/image/identity, phân loại hoạt động hợp pháp (debug, sidecar, job định kỳ) và ứng phó kịp thời.

**Cảnh báo:** sự xuất hiện của shell hay downloader **chỉ là tín hiệu**, không tự động là bằng chứng xâm nhập. Ngược lại, một attacker có thể khai thác mà không spawn shell hoặc không dùng `wget`/`curl`. Quy trình phòng vệ phải kết hợp nhiều nguồn và không phụ thuộc một tên executable.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Mô tả các chuỗi hành vi post-exploitation thường gặp: exec shell, chạy trình tải, ghi file, đổi mode, thực thi và egress.
2. Phân biệt telemetry Linux process `execve/execveat` với API audit của Kubernetes `pods/exec`.
3. Giải thích cách phát hiện công cụ được **tải vào** container khác với việc chỉ thấy lệnh tải công cụ được **chạy**.
4. Thiết kế phát hiện theo baseline từng workload và giảm false positive có kiểm soát.
5. Viết rule Falco minh họa cho tiến trình shell, downloader và package manager trong container.
6. Đọc giới hạn của rule dựa tên process, file overlays, writable volumes, memory-only execution và network metadata.
7. Thực hành tạo Pod non-root/Restricted ở namespace lab, kích hoạt shell và tải **file văn bản vô hại từ localhost**, không tải/thi hành binary lạ.
8. Kiểm chứng signal trong runtime sensor **nếu đã được operator triển khai hợp lệ**; phân biệt NOT_RUN với FAIL.
9. Tương quan Kubernetes audit, process tree, file event, network flow, image digest, owner và lịch sử thay đổi.
10. Xây alert severity, coverage regression, signal-quality metrics, response playbook và production checklist.

**Điều kiện:** biết Linux processes/PID, Docker, Pod/ServiceAccount, `kubectl`, securityContext và quyền `pods/exec`. Lab không tự cài Falco, eBPF sensor, DaemonSet privileged hay sửa node; chỉ chạy trên cluster Linux thử nghiệm được cấp quyền. Không dùng công cụ tấn công, không kết nối host bên ngoài, không mount hostPath hoặc runtime socket.

## 2. “Shell ngoài dự kiến” nghĩa là gì?

Shell là chương trình diễn giải lệnh như `sh`, `ash`, `dash`, `bash`, `zsh`, `ksh`; cũng có các cơ chế command execution qua interpreters (Python, Perl, Node.js) hoặc binary gốc không cần shell.

**Shell ngoài dự kiến** phụ thuộc workload và thời điểm:

| Workload | Shell bình thường ở đâu? | Khi nào phải xem là lạ? |
| --- | --- | --- |
| Distroless API server chỉ có process app | Không có shell trong base image | Tìm thấy shell mới hoặc interpreter lạ xuất hiện trong writable mount |
| Legacy image entrypoint `/bin/sh -c ...` | Có một shell tại startup | Shell thứ hai được spawn giữa ca vận hành, khác parent/argv baseline |
| CI Job chạy build scripts | Nhiều shells theo build step | Shell chạy ngoài cửa sổ job hoặc gọi URL/Secret bất thường |
| CronJob maintenance đã duyệt | Script theo lịch, ServiceAccount cụ thể | Cùng command nhưng sai schedule/namespace/image/identity |
| Debug session `kubectl exec` | Shell được admin phê duyệt, có ticket | Shell từ identity lạ, ngoài change window, session không ghi audit |
| Service-mesh/observability sidecar | Có thể có shell trong image vendor | Shell từ app container hoặc không khớp documented sidecar process |

Hỏi đúng câu: **“Tiến trình shell này có nằm trong execution contract của workload không?”**, không chỉ “container có sh hay không?”. Một shell hợp lệ có thể do entrypoint/init script; một shell bất thường không phải lúc nào cũng có TTY hoặc xuất hiện trong application logs.

### 2.1. Shell không nhất thiết là tương tác

- `sh -c` do cron hoặc ứng dụng spawn có thể không có TTY.
- `kubectl exec -it ... -- sh` thường có interactive terminal, nhưng `kubectl exec ... -- sh -c '...'` không cần TTY.
- Process có thể chạy một executable trực tiếp mà không qua shell.
- Một process có tên `sh` có thể đã được đổi tên hoặc là symlink/multicall binary; chỉ dùng `proc.name` chưa đủ để phân tích.
- File system của container có thể không có shell, nhưng debug ephemeral container là một nguồn shell khác cần audit.

## 3. “Công cụ được tải vào container” gồm những dạng nào?

Một công cụ, script hoặc executable có thể xuất hiện **sau khi Pod được tạo**, từ nhiều nguồn:

1. `wget`/`curl` tải file qua HTTP(S) vào filesystem writable.
2. Trình package manager `apk`, `apt`, `dnf`, `yum` cài package khi container chạy.
3. API download được lập trình trực tiếp qua Python/Node/Java/Go, không spawn một binary mang tên wget.
4. `kubectl cp` hoặc exec/tar stream đưa file từ bên ngoài qua Kubernetes API.
5. Init/sidecar chép file vào `emptyDir`/shared PVC; app container sau đó thực thi.
6. File mới xuất hiện qua volume mount, Secret/ConfigMap projection, CSI hoặc controller side effect.
7. Một file được đổi tên/move từ vị trí khác, tạo executable trong writable layer.
8. Interpreter chạy code từ stdin, memory-backed files, JIT hoặc runtime loader mà không có executable mới rõ trên overlay.
9. Build systems tạo binary/scripts hợp pháp trong Job containers.
10. Bản image mới rollout có tool ở **image layer**, không phải “tool được tải lúc runtime”.

**Phân biệt ba sự kiện:**

- **Download client executed:** thấy `wget`/`curl` được gọi; chưa chứng minh transfer thành công.
- **File written/created:** thấy bytes mới được ghi vào writable path; chưa chứng minh file là executable, hay nguồn từ Internet.
- **New executable executed:** thấy process chạy executable không thuộc image ban đầu; cần biết mount/layer và mapping runtime để khẳng định “được thả vào”.

Tín hiệu mạnh khi có chuỗi **download/network → write → chmod (nếu có) → exec**, hoặc **shell + unexpected network destination + new process tree** trong một time window. Một file văn bản tạo bởi Lab không phải mã độc; các ca demo chỉ dùng để kiểm chứng sensor.

## 4. Threat model: từ entry point tới rủi ro host/tenant

Sơ đồ logic, không phải tập lệnh tấn công:

```mermaid
flowchart TD
    A["Ứng dụng bị RCE / credential misuse / exec session bị lạm dụng"] --> B{"Hành vi runtime"}
    B --> C["Spawn shell hoặc interpreter ngoài baseline"]
    B --> D["Gọi downloader/API tải file"]
    B --> E["Ghi file vào writable volume/overlay"]
    C --> F["Thực thi process/binary bất thường"]
    D --> E
    E --> F
    F --> G["Egress / đọc Secret / thao tác container"]
    C --> H["Telemetry: execve, process tree"]
    D --> I["Telemetry: exec + network"]
    E --> J["Telemetry: file write/mode/change"]
    G --> K["Tương quan identity, Pod, node, image, policy"]
    H --> K
    I --> K
    J --> K
    K --> L["Triage, bảo toàn bằng chứng, containment"]
```

Tài sản cần bảo vệ: Secret và token đã mount, ứng dụng và dữ liệu người dùng, service-to-service credentials, node/container runtime, các Pods cùng node, cloud IAM access và supply-chain provenance.

**Blast radius không chỉ là UID root.** Container non-root vẫn có thể đọc credential mà ứng dụng hợp pháp đã được cấp; một reverse egress hay quyền Kubernetes API quá rộng có thể dẫn tới ảnh hưởng lớn ngay khi Linux capabilities đã drop.

### 4.1. Tín hiệu theo MITRE ATT&CK là công cụ tổ chức, không phải chứng minh

Các kỹ thuật như command/script interpreter, transfer ingress tool, ingress tool execution và container escape có thể giúp gắn alert với giai đoạn điều tra. Nhưng không tự kết luận “T1059 xảy ra thành công” chỉ vì có process `sh`; hãy ghi sự kiện quan sát được và mức tin cậy.

## 5. Nguồn telemetry nào thấy được điều gì?

| Nguồn | Phát hiện tốt | Không nên suy diễn |
| --- | --- | --- |
| Kernel syscalls/tracepoints/eBPF: `execve/execveat` | Process mới, executable, PID/PPID, UID, argv, thời điểm | Không chắc ai gọi Kubernetes API; có thể mất events |
| File events: open/create/write/rename/chmod | Tệp mới, đường dẫn, flags, metadata | Không tự biết file là malware, hash/nguồn nếu sensor không thu |
| Network: connect, DNS, flow logs, proxy | IP/domain/port, egress policy, thời gian | Không đọc được nội dung TLS nếu không có giải pháp được phê duyệt |
| Kubernetes audit: `pods/exec`, `pods/attach` | API caller, verb, subresource, Pod, nguồn request | Không chứa đầy đủ cây tiến trình hoặc mọi command chạy nội bộ |
| Kubernetes audit: `pods/ephemeralcontainers` | Ai thêm debug container, khi nào | Không đo mọi syscall chạy trong debug container |
| CRI/kubelet events | Container create/restart/exit, Pod sandbox failures | Không ghi lịch sử từng process exec |
| Image metadata/digest/SBOM | Những binary/dependency được phân phối trong image | Không chứng minh runtime không tải thêm file |
| Application logs | Request context, authentication, business events | Attacker có thể không đi qua logging path, hoặc log bị sửa |
| Host audit/EDR | Đa chiều file/process/network/node events | Cần quyền cao, resource budget, trust và riêng tư |
| Cloud egress/proxy/DNS | Gọi external destinations với identity khả dụng | NAT/CDN có thể gây attribution mơ hồ |

### 5.1. Không dùng một nguồn làm toàn bộ sự thật

Một Kubernetes audit event `pods/exec` có thể giúp truy danh tính người gọi, nhưng **ứng dụng tự spawn shell qua RCE không tạo pods/exec event**. Ngược lại, sensor kernel nhìn process user (ví dụ UID 10001) nhưng không tự biết ai đang dùng kubeconfig/ServiceAccount để khởi tạo session. Cần ghép cả hai khi có thể, bằng Pod UID, container ID, node, thời điểm và request/audit metadata.

**Không nhầm:** `kubectl logs` là luồng stdout/stderr của container, không phải bản ghi toàn bộ syscalls hoặc interactive commands.

## 6. Kubernetes exec, attach, debug và ephemeral containers

### 6.1. `kubectl exec`

Command minh họa trong môi trường được phép:

```bash
kubectl -n runtime-observe-lab exec pod/rt-observe-target -c app -- \
  sh -c 'echo LAB_EXEC_MARKER'
```

API server xử lý yêu cầu qua subresource `pods/exec`; Kubernetes audit **nếu được cấu hình** có thể ghi caller, namespace, resource, requestURI và response stage/status. Runtime sensor trên node có thể thấy process `sh` được tạo trong container.

**Điểm quan trọng:** audit policy/cluster backend khác nhau; không giả định một event luôn có command argv đầy đủ hoặc được lưu vĩnh viễn. Tránh log Secret qua argv vì command lines có thể bị audit/sensor ghi lại.

### 6.2. `kubectl attach`

Attach kết nối vào process/stdio đã tồn tại; bản thân nó **không nhất thiết spawn shell mới**. Do đó API audit có `pods/attach` nhưng rule `execve shell` có thể không bắn. Phân biệt điều này để không gán mọi attach là reverse shell.

### 6.3. `kubectl debug` / ephemeral containers

Ephemeral container được thêm qua `pods/ephemeralcontainers` subresource; quyền `patch/update pods/ephemeralcontainers` được quản lý riêng. Debug container có thể chứa shell và công cụ không có trong app image.

- Không mặc định cấp ephemeralcontainers permission cho mọi developer.
- Pod Security Admission đánh giá ephemeral containers theo tiêu chuẩn tương ứng; admission policy tùy chỉnh cần bao phủ resource/subresource thật.
- Phân biệt process shell trong **debug container** với app container, vì cùng Pod nhưng container ID/image khác nhau.
- Không chạy `kubectl debug node`, `--privileged` hoặc host-level debug để hoàn thành lab này.

**Triage:** một shell sau sự kiện `pods/exec` được duyệt vẫn cần xem scope/ticket/time window; không nên auto-ignore tất cả exec vì tài khoản bị đánh cắp cũng có thể gọi API.

## 7. Process tree và baseline phát hiện bất thường

Các trường nên có trong runtime event:

| Trường | Mục đích điều tra |
| --- | --- |
| Timestamp UTC, event source, node | Sắp xếp và đối chiếu dòng thời gian |
| Pod UID, namespace, name, workload owner | Nhận diện workload bất biến qua Pod recreation |
| Container ID/name/image digest | Tránh nhầm app với sidecar và không tin tag mutable |
| PID, PPID, process name/executable path | Xây cây tiến trình, xác định cha |
| Executable inode/layer/mount (nếu có) | Phân biệt image file với runtime-added artifact |
| UID/GID, effective identity | Hiểu quyền process thực tế |
| argv/command line được lọc dữ liệu nhạy cảm | Gợi ý mục đích, không thu credential thô |
| TTY/session ID | Tăng độ tin cậy khi là interactive session, không phải điều kiện bắt buộc |
| Parent/ancestor process chain | Xác định script hợp pháp hoặc app server sinh shell |
| Network destination, DNS, port | Tương quan downloader và egress |
| File path/mode/hash (nếu có) | Tương quan file drop và execution |
| API caller/verb/response (nếu có) | Audit danh tính thao tác Kubernetes |

Không dựa riêng vào PID vì PID namespace tái sử dụng IDs; gắn thêm container identity, node, start time và process start timestamp.

### 7.1. Baseline theo workload, không theo tên chung

Ví dụ service `orders-api` bình thường: executable là `/app/server`, child process count gần 0, không spawn shell, không dùng package manager; deployment/Job `build-runner` bình thường có nhiều shells theo job stage. Cùng `proc.name=sh` nhưng severity khác nhau.

Baseline gồm image digest, namespaces, entrypoints, expected processes, role, schedule, node type, egress destinations, allowed change windows và operator identities. Cần review mỗi khi image release hoặc Helm/Deployment command thay đổi.

## 8. Tương quan hành vi: tín hiệu đơn lẻ và chuỗi đa bước

| Quan sát | Độ ưu tiên sơ bộ | Cần bổ sung |
| --- | --- | --- |
| App có shell đúng entrypoint | Thấp | So khớp process tree, image/Deployment |
| Shell mới từ web server process | Trung bình/cao | Request context, audit exec, network |
| `wget`/`curl` tải file tài liệu từ localhost trong lab | Thấp | Lab labels, ticket và thời điểm |
| Downloader mới gọi domain ngoài allowlist | Cao | DNS/flow metadata, output file, identity |
| Tệp executable mới được chạy từ writable layer | Cao | Image baseline, inode/layer, hashes, mount |
| Shell + downloader + new exec + Secret access | Khẩn | Ownership, Pod/network/node blast radius |
| Package manager chạy trong production immutable image | Trung bình/cao | Startup/update design, change records |
| Debug ephemeral container với shell ở production | Theo policy | Authorization, ticket, privileged scope |
| “Không có alert” nhưng sensor drop events lớn | **Không kết luận an toàn** | Sensor health/capacity, missing telemetry |

**Gợi ý correlation window:** bắt đầu kiểm thử ở 60–300 giây trong phạm vi Pod UID/container ID/node, rồi điều chỉnh theo latency, collector lag và workload. Đây là lựa chọn kỹ thuật, không phải quy tắc cố định.

## 9. Không đánh đồng tải file và thực thi file

Đối với “công cụ được tải vào container”, đặt câu hỏi riêng:

1. Có lệnh downloader khởi chạy không? Công cụ đó vốn nằm trong image hay vừa mới được thêm?
2. Có kết nối mạng tới endpoint nào không? Đã kết nối thành công chưa?
3. Có file được viết/rename/chmod ở filesystem writable không?
4. File là text, config, script hay executable? Hash và permissions là gì?
5. File đã được thực thi chưa? Tên/path có thể bị đổi hoặc nằm trong volume được share?
6. File thuộc image layer, writable layer, mounted volume hay được inject bởi init/debug?
7. Có business task nào giải thích hành vi không?
8. Có Secret/network/API access bất thường đi cùng không?

Một rule **“exec wget”** nên được đặt tên **“trình tải được gọi”**, không đặt tên **“malware đã được tải”**. Rule “drop-and-execute” có phạm vi file-layer và kernel/runtime riêng; cần xem overlayfs/union filesystem và sensor support.

## 10. Falco: công cụ quan sát syscall theo quy tắc

Falco là một lựa chọn runtime detection trên Linux; có thể lấy events từ kernel driver/eBPF và metadata container/Kubernetes tùy deployment. Quy tắc gồm:

- `condition`: Boolean expression trên `evt.*`, `proc.*`, `container.*` và các fields hỗ trợ.
- `output`: template metadata cần log để điều tra.
- `priority`: gợi ý mức độ nghiêm trọng.
- `tags`: phân loại logic/risk.
- `macro/list/exception`: chia sẻ điều kiện và lọc case hợp lệ theo cấu hình.

Các bản Falco mới có `spawned_process` macro thường dùng `evt.type in (execve, execveat)`. Tránh phụ thuộc `evt.dir` theo tutorial cũ: field direction đã bị deprecated từ Falco 0.42 và có thể bị bỏ trong bản sau. Nên đối chiếu **phiên bản Falco và supported fields** khi viết policy.

**Quan trọng:** cài Falco/eBPF DaemonSet trên node đòi hỏi security review, CRI/runtime compatibility, host access và operator authorization. Bài này **không** tự tạo sensor/privileged DaemonSet; chỉ đưa rule minh họa để operator kiểm thử bằng môi trường đã quản lý.

## 11. Mẫu Falco rules cho shell, downloader, package manager

File sau là **mẫu giáo dục**, không phải policy production đã được xác nhận. Đặt tên `runtime-watch-lab-rules.yaml` trong môi trường lab **theo quy trình Falco operator**, không ghi vào thư mục bài học hoặc tự restart Falco DaemonSet:

```yaml
- rule: Observe Shell Spawn In Container
  desc: Observe sh-like processes starting inside any container.
  condition: >
    (evt.type in (execve, execveat)) and
    container.id != host and
    proc.name in (sh, ash, bash, dash, zsh, ksh)
  output: >
    shell_spawn
    container=%container.name id=%container.id
    process=%proc.name parent=%proc.pname
    exe=%proc.exepath user=%user.name
    command=%proc.cmdline
  priority: NOTICE
  tags: [container, runtime, process, lab]

- rule: Observe Downloader CLI In Container
  desc: Downloader process spawned; does not prove successful transfer.
  condition: >
    (evt.type in (execve, execveat)) and
    container.id != host and
    proc.name in (wget, curl, fetch)
  output: >
    downloader_started
    container=%container.name id=%container.id
    process=%proc.name parent=%proc.pname
    command=%proc.cmdline
  priority: NOTICE
  tags: [container, runtime, network, lab]

- rule: Observe Package Manager In Container
  desc: Package-manager activity may indicate mutable runtime drift.
  condition: >
    (evt.type in (execve, execveat)) and
    container.id != host and
    proc.name in (apk, apt, apt-get, dpkg, dnf, yum)
  output: >
    package_manager_started
    container=%container.name id=%container.id
    process=%proc.name parent=%proc.pname
    command=%proc.cmdline
  priority: WARNING
  tags: [container, runtime, drift, lab]
```

### 11.1. Chính xác rule minh họa phát hiện điều gì?

- Thấy **successful process spawn events** được sensor quan sát, tùy runtime/kernel/driver and field semantics.
- Không đòi TTY; `sh -c` không interactive vẫn có thể được phát hiện.
- Không tự chứng minh process có được qua Kubernetes exec hay application RCE.
- Không chứng minh downloader đã tải thành công, nội dung file là gì, hoặc việc chạy `curl|sh` đã hoàn tất.
- Có thể bỏ sót multicall BusyBox applet khi tên process thực sự khác `wget`.
- Không tự phát hiện file được copy bằng API trong app không sinh child process, hoặc binary mới được load theo cách không có đường executable thông thường.
- Có thể tạo rất nhiều alert ở CI/build containers nếu chưa tune per workload.

**Vấn đề riêng tư:** `proc.cmdline` có thể chứa URL có token, password CLI flags hoặc PII. Trong production, cần mask/suppress argv nhạy cảm tại nguồn/log pipeline hoặc chỉ thu fields tối thiểu; bài demo không chứa dữ liệu thật.

## 12. Giới hạn của Falco rule theo proc.name

| Trường hợp | Nguy cơ thiếu chính xác | Biện pháp |
| --- | --- | --- |
| BusyBox multicall `wget` | Kernel/process name có thể khác tên applet | Xem `proc.exepath`, argv an toàn, parent và test trên image thật |
| Binary bị rename | Tool không còn tên wget/curl | Theo dõi executable path/hash, network/write/exec chain |
| Interpreted download qua Python/Node | Không spawn downloader | Quan sát network egress + file creation + interpreter behavior |
| Distroless app không có shell | Không có shell startup | Alert shell/new interpreter mới phải được xác minh nguồn |
| Init/sidecar có shell hợp lệ | Noise cao | Baseline theo container ID/name/image và time |
| Debug admin hợp lệ | False positive | Correlate approved audit request/changement, không global mute |
| Tệp tạo trong PVC/emptyDir | Không ở writable image overlay | Theo dõi mounts/volumes/file events và runtime process |
| Memory-only payload/JIT | Không thấy executable mới rõ trên disk | Nhiều lớp process/network/memory/EDR và controls phòng ngừa |
| Event drops/kube audit disabled | Không có signal dù có hành vi | Sensor health metrics và telemetry coverage |
| Non-Linux nodes hoặc sandbox runtime | Trường syscall/kernel có thể khác | Windows-native/guest-runtime sensor support matrix |

**Không dùng “không thấy Falco alert” làm bằng chứng container không bị xâm nhập.** Hãy xác minh sensor khỏe, scope đúng và rule thực sự nhận được event phù hợp.


## 13. Kiến trúc thu thập và phân tích sự kiện

Một hệ thống runtime monitoring cần cả **data plane** (sensor) và **control plane** (metadata/audit/owner):

```mermaid
flowchart LR
  K["Kernel: exec/file/network"] --> E["Falco/eBPF/EDR sensor được operator quản lý"]
  A["Kubernetes API audit: exec/debug"] --> I["Collector/SIEM"]
  M["Pod UID, image digest, owner"] --> I
  N["DNS, CNI, proxy egress logs"] --> I
  E --> I
  I --> R["Correlation + workload baseline + suppression"]
  R --> D{"Tín hiệu đáng nghi?"}
  D -->|"No / approved"| T["Event store + tune"]
  D -->|"Yes"| P["Alert + incident response"]
```

**Thiết kế tối thiểu:**

- Node sensor do platform/security operator triển khai; cấp host permissions vừa đủ, kiểm tra image signature và giới hạn quản trị.
- Kubernetes audit records được gửi tới backend có retention, mã hóa và access controls riêng.
- Enrichment theo namespace, Pod UID, container ID/name, image digest, node, owner/controller và service identity.
- Chống mất sự kiện: buffering, retries, dropped-event counters, queue/backpressure alerts và clock synchronization.
- Rules/suppressions được version-control, có code review, test theo image version, owner và expiry.
- SIEM có deduplication, timeline theo process parent/child, risk scoring và runbook.
- Command lines/URLs/query strings có thể chứa passwords/tokens/PII; phải mask hoặc chỉ thu những fields thực sự cần thiết.

Với gVisor/Kata, containerd/CRI khác nhau hay Windows worker nodes, phải xác minh sensor coverage theo **runtime, kernel và OS**. Không mặc định Linux host sensor thấy mọi syscall trong guest/Windows với cùng semantics.

## 14. Lab: giới hạn an toàn và tiêu chí PASS

Các lab A–F dưới đây không cài Falco/Tetragon/Tracee, không chạy DaemonSet privileged, không đọc node filesystem và không thay policy sản xuất. Chúng chỉ:

1. Tạo Pod Linux non-root, `readOnlyRootFilesystem: true`, `allowPrivilegeEscalation: false`, drop ALL và seccomp RuntimeDefault.
2. Phục vụ **file text giả** qua Python HTTP server chỉ bind `127.0.0.1` trong Pod.
3. Tạo shell mới bằng `kubectl exec` được cấp phép.
4. Tải file văn bản qua `wget` từ chính Pod qua loopback; kiểm chứng checksum mà **không thực thi file tải về**.
5. Thu nhận event từ sensor nếu tổ chức đã cài đặt và cấp quyền xem.
6. Kiểm thử âm, phân loại false positive, cleanup chính các tài nguyên lab.

**Không tải executable từ Internet, không gọi shell từ xa, không khai thác CVE, không dùng hostPath/runtime socket hay privileged Pod.** Không dùng thông tin nhạy cảm của tổ chức.

### 14.1. Phân loại kết quả

| Kết quả | Điều kiện |
| --- | --- |
| `LAB_EXECUTION_PASS` | Các thao tác benign trong Pod tạo ra kết quả CLI mong đợi |
| `DETECTION_PASS` | Có alert/event thật với đúng process/container/rule/time window |
| `DETECTION_NOT_RUN` | Chưa cài sensor hoặc không có quyền xem evidence |
| `DETECTION_INCONCLUSIVE` | Sensor unhealthy, drop events, thiếu metadata/rule coverage |
| `DETECTION_FAIL` | Đã xác minh sensor/rule khỏe, event thuộc scope nhưng không phát hiện |
| `CONTROL_DENIED` | Chính sách runtime/filesystem ngăn hành vi, ví dụ noexec volume |

**Không đánh dấu DETECTION_PASS chỉ vì `kubectl exec` trả 0.** Phải có bằng chứng telemetry ở tầng cần đo.

## 15. Lab A — Preflight cluster, namespace và quyền

### 15.1. Kiểm tra cluster thử nghiệm

```bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl auth can-i create pods -n default
```

Nếu không có quyền tạo namespace, chỉ dùng một namespace test được platform cấp và thay đồng bộ trong các manifest. Không xin cluster-admin hoặc sửa RBAC production chỉ để thực hiện lab.

### 15.2. Namespace Pod Security Restricted

```bash
kubectl create namespace runtime-observe-lab

kubectl label namespace runtime-observe-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl auth can-i create pods -n runtime-observe-lab
kubectl auth can-i create pods/exec -n runtime-observe-lab
kubectl get namespace runtime-observe-lab --show-labels
```

**Chỉ tạo và gắn nhãn namespace mới do mình sở hữu.** Nếu tên đã tồn tại/thuộc team khác, chọn tên khác và thay đồng bộ. Trong production pin Pod Security Standards version đã kiểm thử thay vì tùy ý dùng `latest`. Nếu `pods/exec` permission trả `no`, dừng thao tác exec; lỗi authorization **không phải sensor đã chặn shell**.

### 15.3. Tiền điều kiện sensor

Nếu có runtime sensor do operator quản lý, xác minh: sensor trên node Linux nào; driver/event source; rule version; container ID/Pod UID enrichment; dashboards; collector lag; dropped-event metrics; policy suppression nào đang bật cho lab. Nếu chưa có Falco/eBPF sensor, vẫn có thể thực hiện CLI lab nhưng ghi `DETECTION_NOT_RUN`.

## 16. Lab B — Pod hardened với HTTP localhost và emptyDir

Lưu `rt-observe-target.yaml` trên máy lab:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: rt-observe-target
  namespace: runtime-observe-lab
  labels:
    app: rt-observe-target
    security-lab: "true"
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: python:3.12-alpine
      command: ["/bin/sh", "-ec"]
      args:
        - |
          mkdir -p /work/incoming
          printf '%s\n' 'LAB_TEXT_ONLY_NOT_AN_EXECUTABLE' > /work/published.txt
          exec python3 -B -m http.server 8080 --bind 127.0.0.1 --directory /work
      env:
        - name: PYTHONDONTWRITEBYTECODE
          value: "1"
        - name: HOME
          value: /work
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 250m
          memory: 128Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 16Mi
```

**Phạm vi an toàn của Pod:**

- Server chỉ lắng nghe `127.0.0.1:8080` trong network namespace của Pod; không tạo Service, Ingress, hostPort.
- File `published.txt` là văn bản giả cố định, không phải executable, binary hoặc secret.
- UID/GID 10001, drop ALL, APE=false, rootfs chỉ đọc; dữ liệu test nằm trong `emptyDir` 16Mi.
- `fsGroup` giúp writable volume khi kubelet/storage hỗ trợ; nếu `/work` không ghi được, điều tra ownership/permissions, không dùng root/privileged.
- Entrypoint khởi chạy qua shell một lần rồi `exec` chuyển thành Python, giúp minh họa **shell startup hợp lệ**.
- Image tag phục vụ lab; production nên dùng image digest/signature/SBOM/provenance đã kiểm tra.

### 16.1. Admission dry-run trước khi tạo thật

```bash
kubectl apply --dry-run=server -f rt-observe-target.yaml
kubectl apply -f rt-observe-target.yaml

kubectl -n runtime-observe-lab wait \
  --for=condition=Ready pod/rt-observe-target --timeout=120s

kubectl -n runtime-observe-lab get pod rt-observe-target -o wide
```

**Kỳ vọng:** Pod Ready. Pod Ready không bảo đảm HTTP handler đã bind xong hoặc sensor đang ghi events. Nếu không Ready, kiểm tra admission, image pull, filesystem permissions và Pod events thay vì tắt hardening.

### 16.2. Thu baseline metadata

```bash
kubectl -n runtime-observe-lab get pod rt-observe-target \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.spec.containers[0].image}{"\n"}'

kubectl -n runtime-observe-lab logs pod/rt-observe-target -c app --tail=20
```

Ghi mốc thời gian UTC, Pod UID, container ID nếu có, node và image; application logs không phải lịch sử syscalls đầy đủ.

## 17. Lab C — Kích hoạt shell không TTY, rồi test âm

**Mục tiêu:** dùng `pods/exec` tạo một process shell hợp lệ trong namespace lab, không truy cập credential hay Internet. Không bật TTY để kiểm tra rule shell dựa `execve` chứ không dựa `proc.tty != 0`.

```bash
kubectl -n runtime-observe-lab exec pod/rt-observe-target -c app -- \
  /bin/sh -c 'echo LAB_SHELL_MARKER; id; printf "shell lab complete\n"'
```

**Kỳ vọng:** `LAB_SHELL_MARKER` và UID 10001 xuất hiện trên đầu ra exec. Nếu sensor Falco/rule ở mục 11 có hiệu lực, có thể thấy process `sh`, container name/id và shell alert.

- Kubernetes audit (khi bật) ghi request `pods/exec` và caller.
- Kernel sensor ghi process exec với UID của process (10001), không nhất thiết chính là Kubernetes caller.
- App stdout/stderr logs thường không chứa command output này vì nó thuộc stream của exec session.
- Rule chỉ phát hiện terminal shells có thể **không bắn** ở đây; event không có TTY.
- Startup shell của chính container có thể đã tạo event hợp lệ khác khi Pod khởi động.

Test âm bằng process **không phải shell**:

```bash
kubectl -n runtime-observe-lab exec pod/rt-observe-target -c app -- \
  python3 --version
```

**Kỳ vọng:** có thể có audit `pods/exec` và process Python, nhưng rule `Observe Shell Spawn In Container` **không** nên match process Python3. Mỗi detector có test oracle riêng: audit API activity vẫn là đúng, không phải false positive.

## 18. Lab D — Download file text từ chính Pod, không chạy

**Mục tiêu:** tạo downloader process, loopback HTTP connection và file write vào `emptyDir`. File là text, không là tool executable.

```bash
kubectl -n runtime-observe-lab exec pod/rt-observe-target -c app -- sh -ec '
  for i in 1 2 3 4 5; do
    if wget -q -O /work/incoming/tool-marker.txt \
      http://127.0.0.1:8080/published.txt; then
      cmp /work/published.txt /work/incoming/tool-marker.txt
      sha256sum /work/incoming/tool-marker.txt
      ls -l /work/incoming/tool-marker.txt
      echo "LAB_DOWNLOAD_TEXT_ONLY_SUCCESS"
      exit 0
    fi
    sleep 1
  done
  echo "LAB_DOWNLOAD_FAILED"
  exit 1
'
```

**Kỳ vọng:** `cmp` trả 0, `sha256sum` hiển thị hash của text marker, lệnh in `LAB_DOWNLOAD_TEXT_ONLY_SUCCESS`. Không có lệnh thực thi `/work/incoming/tool-marker.txt`.

| Signal | Chứng minh | Chưa chứng minh |
| --- | --- | --- |
| Downloader process spawn | `wget` được gọi; BusyBox applet có thể hiện tên khác | Download đã thành công hay file là mã độc |
| Local network connection | HTTP loopback trong Pod | Egress Internet hoặc data exfiltration |
| File write | Có text mới trong writable volume | File là executable hoặc đã được chạy |
| Hash/content match | Marker văn bản test toàn vẹn | Image/runtime không thể bị tấn công |
| Không có drop-and-execute alert | Phù hợp vì không execute file text | Detector có coverage đủ cho binary thật |

Khi dùng BusyBox `wget`, `proc.name` có thể khác theo multicall binary/driver; kiểm chứng sự kiện trên image thật trước khi tuyên bố downloader rule thất bại. Nếu sensor không thu file events hoặc loopback traffic, ghi coverage **NOT_RUN** cho lớp đó; `ls` thấy file không phải bằng chứng sensor đã quan sát.


## 19. Lab E — Thực thi **binary có sẵn** từ volume (tùy chọn)

Nếu platform operator cho phép kiểm thử file-execution telemetry, có thể dùng **chính binary BusyBox đã nằm trong image** — không tải executable từ Internet hoặc nguồn không tin cậy. Bản sao chỉ chạy subcommand `true` và thoát:

```bash
kubectl -n runtime-observe-lab exec pod/rt-observe-target -c app -- sh -ec '
  cp /bin/busybox /work/incoming/lab-busybox
  chmod 500 /work/incoming/lab-busybox
  /work/incoming/lab-busybox true
  echo "LAB_EXISTING_BINARY_COPIED_AND_EXECUTED"
'
```

**Kỳ vọng lab:** một file executable mới xuất hiện dưới `/work/incoming` nhưng bytes lấy từ chính image, không chứa hành vi độc hại. Nếu `/work` có `noexec` hoặc runtime không cho thực thi file tại mount, ghi `CONTROL_DENIED` — **không bỏ noexec chỉ để lấy alert**.

**Quan trọng:** Falco rule kiểu `Drop and Execute New Binary in Container` sử dụng một số field đặc thù như `is_exe_upper_layer` có thể chỉ áp cho filesystem overlayfs; `emptyDir`/PVC không nhất thiết được báo theo logic layer đó. Test này kiểm tra coverage thực tế cho writable **volume**, không phải tuyên bố mọi hình thức drop-and-execute đều được phát hiện.

Tại đây không chạy `curl|sh`, không thay file setuid, không gắn Linux capabilities, không gọi external endpoint. Mục tiêu là hiểu đường signal **write → chmod → exec**, không “giả lập malware”.

### 19.1. Negative test: downloaded text không phải new executable

Nếu chỉ thực hiện Lab D (text download) mà không chạy Lab E, một detector dành riêng cho **executable thực sự được chạy từ writable path** không nên báo file `tool-marker.txt` là đã thực thi. Nếu rule bắn, phân tích event nào match, path nào và liệu đó có phải process khác trong cùng container (ví dụ Python) hay không.

## 20. Lab F — Thu evidence và cleanup đúng tài nguyên

### 20.1. Đọc metadata cuối

```bash
kubectl -n runtime-observe-lab get pod rt-observe-target \
  -o jsonpath='{.metadata.uid}{"\n"}{.status.containerStatuses[0].containerID}{"\n"}{.spec.nodeName}{"\n"}'

kubectl -n runtime-observe-lab get events \
  --sort-by=.lastTimestamp
```

Container ID có thể mang prefix `containerd://` hoặc format khác theo CRI. Pod name không đủ làm khóa correlation vì object có thể bị tái tạo; ưu tiên Pod UID + container ID + node + process time.

### 20.2. Mẫu event đã làm sạch thông tin

```json
{
  "timestamp": "REPLACE_WITH_OBSERVED_UTC_TIME",
  "event_type": "process_exec",
  "rule_name": "Observe Shell Spawn In Container",
  "namespace": "runtime-observe-lab",
  "pod_uid": "REPLACE_WITH_REAL_LAB_POD_UID",
  "container_name": "app",
  "container_id": "REPLACE_WITH_REAL_CONTAINER_ID",
  "process_name": "sh",
  "process_user": "10001",
  "alert_id": "REPLACE_WITH_SENSOR_ALERT_ID",
  "evidence_source": "operator-approved-runtime-sensor"
}
```

Đây là **schema report tự thiết kế** chứ không phải output Falco mặc định; không được điền dữ liệu giả như thể đó là event có thật. Event nguồn có thể không chứa Pod UID cho tới khi pipeline bổ sung metadata.

### 20.3. Kiểm tra sức khỏe pipeline

- Sensor đã chạy trên node chứa Pod chưa?
- Driver eBPF/tracepoint hỗ trợ kernel/node đó không?
- Process-exec syscalls đã bật trong rule/syscall set chưa?
- Collector có nhận events và queue/backpressure bình thường?
- Dropped-event counters có tăng trong lúc lab chạy?
- Output đã được enrich Pod UID, container ID và image digest chưa?
- Có allowlist hoặc suppression nào che lab events không?
- Collector và node clocks có đồng bộ để ghép API audit/process events không?
- Có nguy cơ `proc.cmdline` hoặc requestURI ghi Secret/PII không?

Nếu một lớp không đo được, báo đúng `NOT_RUN` hoặc `INCONCLUSIVE`; không đổi tên sensor/event giả làm PASS.

### 20.4. Dọn Pod, giữ telemetry theo retention policy

```bash
kubectl -n runtime-observe-lab delete pod rt-observe-target \
  --ignore-not-found

# Chỉ xóa namespace nếu do bạn tạo và không có tài nguyên
# thuộc người khác; không tự chạy nếu chưa xác minh:
# kubectl delete namespace runtime-observe-lab
```

Không xóa Falco/EDR DaemonSets, security namespaces hoặc records trong SIEM. Đánh dấu các events lab là simulation để không gây pager noise nhưng không xóa forensic evidence ngoài retention policy.

## 21. Ma trận regression: event nào cần có ở từng nguồn?

| Test ID | Stimulus | Process telemetry | Kubernetes audit | File/network | Kết luận |
| --- | --- | --- | --- | --- | --- |
| RT-P-01 | Container startup qua shell rồi exec Python | Shell startup có thể được thấy | Pod CREATE nếu audit bật | Tạo marker text | Baseline, không gán là RCE |
| RT-P-02 | `kubectl exec -- sh -c ...` | Phải thấy shell khi sensor healthy | `pods/exec` nếu audit bật | Không yêu cầu | Positive shell detection |
| RT-N-01 | `kubectl exec -- python3 --version` | Python exec, không match shell rule | `pods/exec` vẫn có thể có | Không yêu cầu | Test false positives |
| RT-P-03 | Wget text localhost | Shell + downloader applet | `pods/exec` | Loopback request, text write | Process/file correlation |
| RT-N-02 | Chỉ download text, không exec | Không có exec từ text file | `pods/exec` | File text tạo thành công | Không báo “drop and execute” sai |
| RT-P-04 | Copy image BusyBox sang emptyDir + execute true | Process exe path trong volume | `pods/exec` | Copy/chmod/exec | Optional coverage trên mounts |
| RT-B-01 | `kubectl attach` đã được cấp phép | Không nhất thiết có process mới | `pods/attach` | Không yêu cầu | Không đồng nhất với shell |
| RT-B-02 | Debug ephemeral container | Process ở debug container | `pods/ephemeralcontainers` | Theo image debug | Phải phân loại đúng container |
| RT-B-03 | App bị RCE tự spawn shell | Có thể có process child | Có thể **không có pods/exec** | Tùy payload | Rule không được chỉ phụ thuộc audit |
| RT-F-01 | Sensor absent/event drops cao | Không bảo đảm | Audit có thể vẫn có | Khác nhau | NOT_RUN/INCONCLUSIVE |

Các dòng RT-B-02/RT-B-03 là **thiết kế kiểm thử**, không phải hướng dẫn tạo exploit hay HostProcess debug. Không dùng tấn công thực để kiểm tra detector khi benign lab đã đủ chứng minh pipeline thu process.

## 22. Kubernetes audit policy: giám sát exec, attach, ephemeral debug

Kubernetes audit được API server thực hiện theo policy/retention mà platform operator cấu hình. Mẫu **chỉ để đọc/review**:

```yaml
apiVersion: audit.k8s.io/v1
kind: Policy
rules:
  - level: Metadata
    namespaces: ["runtime-observe-lab"]
    resources:
      - group: ""
        resources:
          - pods/exec
          - pods/attach
          - pods/ephemeralcontainers
  - level: None
```

**Không áp mẫu này lên audit configuration sản xuất.** Dòng `level: None` kết thúc là để minh họa scope lab; nếu áp nguyên vào cluster sẽ bỏ nhiều audit events cần thiết. Trong production, merge với audit policy hiện có theo thủ tục operator đã kiểm thử.

Metadata audit giúp xác định ai làm gì qua API, nhưng URI/metadata đôi khi có thể chứa tham số/command nhạy cảm. Hạn chế truy cập, redaction, export và retention. Không bảo đảm metadata đã che mọi credential.

### 22.1. Kết hợp Kubernetes audit và process events

- `pods/exec`: API user/service account, namespace, Pod, thời gian; không tự chứng minh downloaded tool.
- `execve/execveat`: process/container user, executable, parent/argv; không tự biết Kubernetes API caller.
- `pods/attach`: kết nối vào process đã có, không nhất thiết spawn executable.
- `pods/ephemeralcontainers`: thêm debug container, cần kiểm tra riêng quyền update/patch subresource.
- Application RCE có thể spawn shell trực tiếp, không tạo `pods/exec`.

Tương quan bằng Pod UID, container ID, node, time window, audit ID và approved debug ticket. Nếu nhiều sessions trùng thời điểm, không gán một process tự động cho principal vừa gọi exec mà chưa có evidence.

### 22.2. Những quyền API cần review

```bash
kubectl auth can-i create pods/exec -n runtime-observe-lab
kubectl auth can-i get pods/log -n runtime-observe-lab
kubectl auth can-i update pods/ephemeralcontainers -n runtime-observe-lab
kubectl auth can-i patch pods/ephemeralcontainers -n runtime-observe-lab
```

Lệnh `can-i` chỉ cho biết authorization của caller hiện tại theo bối cảnh. Nó không chứng minh một user khác có quyền hay không. Không cho tất cả developer quyền ephemeral debug chỉ để dễ troubleshooting; dùng break-glass có audit, ticket và expiry.

## 23. Bộ kiểm thử rules và pipeline theo ba tầng

**Tầng 1 — Rule syntax/fields:** kiểm tra YAML, macros, operators và `proc.*`/`evt.*` supported fields với Falco version đang cài. Không dùng tutorial cũ chứa `evt.dir` mà chưa review deprecation. Kiểm tra rule đã thực sự được load, không chỉ file tồn tại trong Git.

**Tầng 2 — Fixture tests:** dùng dữ liệu giả, có positive và negative expectations:

```json
[
  {
    "test": "shell_spawn",
    "event_type": "execve",
    "container": true,
    "process_name": "sh",
    "expect_shell_alert": true
  },
  {
    "test": "python_direct_exec",
    "event_type": "execve",
    "container": true,
    "process_name": "python3",
    "expect_shell_alert": false
  },
  {
    "test": "wget_spawn",
    "event_type": "execve",
    "container": true,
    "process_name": "wget",
    "expect_downloader_alert": true
  },
  {
    "test": "write_only",
    "event_type": "write",
    "container": true,
    "process_name": "python3",
    "expect_downloader_alert": false
  }
]
```

JSON là **test-spec giả lập**, chưa phải Falco replay input hợp lệ. Test harness cần convert đúng event model theo version. Đừng tuyên bố đã chạy unit tests nếu chỉ có fixture.

**Tầng 3 — E2E trên node lab:** chạy các lệnh ở mục 17–19, đối chiếu alert real-time, Pod/container identity, delay và dropped events. Nếu policy CI nhận result không rõ, gate phải báo INCONCLUSIVE hoặc FAIL; không tự đổi thành PASS.

### 23.1. Vì sao kiểm thử âm rất quan trọng?

Một rule shell quá rộng có thể báo trên mọi process Python hoặc mỗi startup shell, khiến đội vận hành mute detector. Một rule chỉ báo khi `proc.tty != 0` bỏ sót shell không interactive. Mục tiêu vừa tăng detection coverage vừa kiểm soát noise; không tăng precision bằng cách suppress toàn bộ namespace production.

## 24. Detection engineering: đánh giá confidence và severity

Đề xuất mức phân loại (cần hiệu chỉnh theo risk của workload):

| Event/correlation | Priority ví dụ | Điều kiện nâng mức |
| --- | --- | --- |
| Shell startup hợp lệ trong CI Job | INFO/không pager | Không cần escalation nếu đúng image/owner/time |
| Shell trong API server container non-interactive | NOTICE/WARNING | App không bao giờ spawn shell theo baseline |
| Downloader bắt đầu trong production API | WARNING | Đích egress lạ, không có change ticket |
| Package manager chạy trong app image immutable | WARNING | Không thuộc approved init/maintenance |
| Executable mới chạy từ volume runtime | HIGH | Có file-write chain và không có release/deploy |
| Shell + downloader + unfamiliar egress | HIGH | Trong cùng Pod UID/container + 2–5 phút |
| Shell + executable mới + Secret access | CRITICAL | Có dấu hiệu credential misuse/exfiltration |
| Unexpected host/runtime socket access | CRITICAL | Có host escape/other Pod reachability |
| Sensor loses coverage trên node nhạy cảm | OPERATIONAL HIGH | SLO coverage bị vi phạm hoặc rơi event |

Đây là ví dụ **tune theo tổ chức**; Falco `priority` khác với SIEM incident severity. Không gắn mọi `sh` thành CRITICAL hoặc bỏ qua mọi `kubectl exec`.

### 24.1. Rule correlation khái niệm

```text
Một Pod/container được đánh dấu risk cao nếu:
  A = shell ngoài baseline
  B = downloader process hoặc file-write mới
  C = destination egress không thuộc allowlist
  D = executable từ writable mount hoặc upper layer
  E = access tới Secret/cloud metadata ngoài kỳ vọng

Nếu A và (B hoặc C) trong cùng Pod UID + cửa sổ thời gian:
  tạo alert điều tra.

Nếu D và (C hoặc E):
  nâng severity, cân nhắc containment.

Nếu chỉ A từ approved debug session:
  lưu audit và xét theo policy, KHÔNG global-ignore tương lai.
```

Đây là logic rule-engine/SIEM **pseudocode**, không phải truy vấn Falco chạy trực tiếp. Cần unit tests cho correlation joins/time windows, event ordering và data missing.

## 25. Không được chỉ dựa vào tên process hay file path

Một actor hoặc ứng dụng hợp pháp có thể:

- Gọi Python/Node HTTP client thay vì wget/curl.
- Đổi tên tool hoặc dùng BusyBox applet.
- Chạy script trực tiếp qua interpreter; không cần shell executable.
- Tạo/mở file trong shared PVC thay vì container upper layer.
- Tải nội dung vào memory hoặc pipe qua stdin mà không lưu executable rõ.
- Exec mã gốc có sẵn trong image nhưng theo cách ứng dụng chưa từng làm.
- Sử dụng một container sidecar/ephemeral có quyền khác app container.
- Dùng một API/identity có quyền sẵn để đọc Secret mà không cần code mới.

Do đó cần nhiều chiều: image/Pod baseline, process ancestry, exec path/inode/layer, network/DNS, file writes/mode, API audit và credentials access. Detection chỉ là lớp **phát hiện**; admission, non-root, drop ALL, no-new-privileges, seccomp/LSM, read-only rootfs, network egress và Secret least privilege vẫn quan trọng.


## 26. Tuning false positives và exceptions mà không tạo vùng mù

Quy tắc “mọi `sh` trong container đều CRITICAL” gây nhiều báo động không hữu ích ở CI, CronJobs, entrypoint scripts và debug sessions. Những false positives kéo dài làm đội vận hành tự tắt sensor hoặc bỏ qua alert. Nhưng suppress quá rộng có thể che tình huống thật.

### 26.1. Quy trình tuning

1. Phân nhóm workload: production API, batch/cron, CI runner, system agents, untrusted-code sandbox.
2. Ghi baseline cho từng nhóm: image digest, process tree, execution schedule, app owner và expected debug behavior.
3. Chỉ áp exception vào **đúng** image/container/namespace/process parent/path/time window khi có lý do.
4. Mọi exception phải có owner, change ticket, expiry và negative regression test.
5. Không suppress alert khi có nhiều signals đồng thời (ví dụ shell + egress bất thường + Secret access).
6. Kiểm tra workload labels có do phía tin cậy quản lý; label do tenant tự sửa không đủ làm identity signal.
7. Định kỳ rà soát exception khi image/Deployment/sensor version thay đổi.

| Exception | Đánh giá |
| --- | --- |
| Startup shell có parent/argv khớp image digest được review | Có thể giảm severity |
| Shell gắn với approved debug ticket và TTL, vẫn lưu audit | Có thể phân loại benign nhưng không xóa record |
| Ignore mọi shell trong toàn namespace production | **Không an toàn** |
| Ignore mọi `kubectl exec` từ nhóm admin bất kỳ thời điểm nào | Có thể che credential compromise |
| Suppress `wget` vì URL chứa một chuỗi `trusted` | Mơ hồ và dễ sai; phải kiểm chứng destination |
| Exception có owner, scope nhỏ, expiry và CI coverage | Lựa chọn có thể kiểm chứng |

**Không nâng độ chính xác chỉ bằng cách tắt toàn bộ detector.** Tối ưu là giảm noise đồng thời bảo toàn true positives ở workload có risk cao.

## 27. Detection-as-code và CI/CD release gate

```text
Threat model + image/process baseline
  ↓
Falco/EDR rule changes in version control
  ↓
Static lint, fields/driver compatibility
  ↓
Unit fixtures: positive + negative + exception
  ↓
Lab E2E: shell, downloader, file write, runtime metrics
  ↓
Performance/privacy review, dropped event budget
  ↓
Canary rollout trên node pool thử nghiệm
  ↓
Production release + versioned rollback + alert ownership
```

**GO khi:**

- Rule đã compile/load trên Falco version thật, không sử dụng fields đã bị bỏ.
- Shell không TTY được phát hiện nếu policy yêu cầu; downloader process có evidence.
- Test âm như Python direct exec không kích hoạt nhầm shell rule.
- Startup shell được phân loại phù hợp mà không suppress toàn bộ workload.
- Sensor có mặt, healthy, không mất events ngoài budget; alert đến SIEM với Pod UID/container ID.
- Command-line/URL/PII đã được redacted hoặc thu ở mức tối thiểu.
- Có owner, SLO, escalation route, expiry cho exceptions.

**NO-GO khi:** thiếu telemetry mà CI báo xanh, sensor dropping events nhưng không alert, suppressions quá rộng, không phân loại được Kubernetes caller, hoặc chưa thử source behavior trên runtime/node thực tế.

## 28. Ví dụ query cho SIEM: chỉ là pseudocode

Một nền tảng SIEM thường có normalized event schema riêng. Ví dụ **SQL-like pseudocode** sau không chạy trực tiếp nếu không map bảng/fields:

```sql
SELECT
  event_time, namespace, pod_uid, container_id,
  image_digest, process_name, process_exe_path,
  parent_process_name, detection_rule
FROM runtime_process_events
WHERE event_type = 'exec'
  AND container_id IS NOT NULL
  AND process_name IN ('sh','ash','bash','dash','zsh','ksh')
  AND approved_workload_process_baseline = FALSE
ORDER BY event_time DESC;
```

Giá trị `approved_workload_process_baseline` phải được xác định từ dữ liệu tin cậy (image, controller, namespace/owner, known process tree), không đọc từ biến môi trường do chính Pod tự khai báo.

### 28.1. Correlation trong một cửa sổ thời gian

```text
Inputs:
  RuntimeExec: pod_uid, container_id, process, parent, timestamp
  FileWrite:   container_id, file_path, event, timestamp
  Network:     pod_uid, destination, port, timestamp
  K8sAudit:    principal, pod_uid, subresource, timestamp

Procedure:
  Normalize UTC timestamps and container IDs.
  Dedupe by event ID, source and process start time.
  Find unexpected shell S.
  Look for downloader D and file write F in same Pod/container.
  Search unfamiliar egress N within a short time window.
  Attach approved kubectl exec/debug audit context if available.
  Raise priority only when independent evidence supports it.
  Mark missing sources / stale metadata in confidence field.
```

Một cửa sổ 2–5 phút chỉ là điểm khởi đầu để benchmark theo workload và collector lag. Không coi thiếu audit exec là chứng minh RCE; không coi sự trùng thời gian là xác nhận danh tính caller.

## 29. Event drops, sensor health và khoảng mù giám sát

Runtime detection phụ thuộc khả năng thu syscall events liên tục. Các nguyên nhân “không có alert” phổ biến:

- Sensor DaemonSet không Ready hoặc không được schedule lên node của Pod.
- Kernel/eBPF/kmod driver, CRI metadata plugin hay field schema bị lỗi sau upgrade.
- Falco rule bị disabled, custom rule file không được load hoặc macro không match.
- Buffer/ring overflow, userspace backpressure, SIEM ingestion limits làm rơi events.
- Filter không theo `execve/execveat`, namespace exception quá rộng hoặc policy mis-scope.
- Clock skew và enrichment thiếu Pod UID gây lỗi correlation.
- Pod chạy trên Windows/sandbox runtime không nằm trong sensor support matrix.
- Tác vụ xảy ra rất nhanh và event pipeline không đủ capacity.

### 29.1. Cách đánh giá dropped-event metrics

Falco có metrics kernel-side syscall drops và event rates, với tên/semantics phụ thuộc driver/version. Theo dõi **chênh lệch counter** trong cùng window:

```text
dropped_in_window = drops_end - drops_start
captured_in_window = events_end - events_start
approx_drop_ratio = dropped_in_window / (dropped_in_window + captured_in_window)
```

Đây là công thức khái niệm; counters phải cùng phạm vi, không nhầm cumulative counters với instantaneous rate. Khi stream event drops tăng, detection coverage **INCONCLUSIVE** cho khoảng thời gian đó; nâng severity vận hành nếu node chứa Secrets hoặc workloads rủi ro cao. Không tự đặt một tỷ lệ “cho phép bỏ sót” chung cho mọi cluster.

### 29.2. Cost của file monitoring

Theo dõi quá nhiều `open/write` trên node bận rộn có thể gây overhead và drop events. Ưu tiên paths, file operations và kết hợp events có độ tin cậy cao; thử canary perf/telemetry budget trước khi triển khai rule ghi mọi syscall ra SIEM.

## 30. Bảo vệ dữ liệu trong alert và audit logs

Telemetry có thể vô tình chứa:

- Token/password trong `proc.cmdline`, HTTP URL query hoặc process argv.
- Kubernetes exec requestURI có tham số nhạy cảm.
- Đường dẫn file chứa tenant identity hay PII.
- Cloud metadata credentials, DB connection string, application request body.
- Dữ liệu incident memory dumps/forensic artifacts nhạy cảm hơn log thường.

**Quy tắc bảo mật:** chỉ thu fields cần thiết; mask command-line/query string tại nguồn hoặc collection pipeline; mã hóa lưu trữ/vận chuyển; RBAC cho dashboard/exports; audit người xem; retention có giới hạn; không chia sẻ raw customer data cho bên ngoài không được phép.

Một alert tối thiểu có thể chỉ cần time, Pod UID, namespace, container ID, image digest, process name/path, parent, user, rule ID, event source, severity và link tới forensic store. Chỉ mở rộng chi tiết khi investigator đã được cấp quyền.

## 31. Triage từng alert trước khi kết luận incident

1. **Xác minh alert:** rule nào, sensor nào, event nào; pipeline có healthy không?
2. **Xác định workload:** namespace, Pod UID, container ID, node, image digest, controller/owner.
3. **Đọc baseline:** process startup, cron/CI/debug window, release gần nhất.
4. **Xây process tree:** PID/PPID, parent/ancestors, executable path và UID; không chỉ process name.
5. **Đối chiếu API audit:** có `pods/exec`, `pods/ephemeralcontainers` hợp pháp? Ai gọi, có ticket/approval không?
6. **Đối chiếu file:** writable layer/emptyDir/PVC, file create/mode/exec, hash nếu đã được thu hợp lệ.
7. **Đối chiếu egress:** DNS/destination/port, NetworkPolicy, proxy logs; không suy đoán payload trong TLS.
8. **Xem quyền dữ liệu:** Secret mounts, service account token, cloud IAM/DB credential exposure.
9. **Đánh giá node:** privileged, hostPath, runtime socket, kernel/CRI vulnerability, Pods cùng node.
10. **Ra quyết định:** approved benign / needs investigation / confirmed incident / inconclusive; ghi ticket và evidence.

Không tùy tiện `kubectl exec` vào Pod production nghi bị chiếm để “xem tình hình”; lệnh điều tra có thể làm thay đổi evidence, hoặc tạo thêm shell alert. Ưu tiên telemetry/read-only API, dùng break-glass khi được phê duyệt.

## 32. Incident response và containment

| Mức nghi vấn | Hành động thường phù hợp | Điều tránh |
| --- | --- | --- |
| Shell hợp lệ theo debug ticket | Log, review expiry, theo dõi tái diễn | Xóa detector shell toàn cluster |
| Downloader trong CI được duyệt | Xác minh source/digest, tune theo scope | Cho phép mọi wget ở production |
| Shell trong API có Secret mounts | Điều tra ưu tiên, hạn chế egress theo IR runbook | Chỉ xóa Pod mà không đánh giá credential |
| New executable + lạ egress | Containment, preserve audit/file/process metadata | Tải file nghi vấn về laptop cá nhân |
| HostPath/runtime socket/privileged | Mở rộng scope tới node và Pods khác | Giả định non-root đủ hạn chế host impact |
| Sensor mất coverage | Sửa pipeline/agent, đánh dấu coverage gap | Báo rằng không có incident |
| Cần khôi phục service | Rebuild/redeploy image digest tin cậy, canary | Tắt PSS/seccomp để rollout nhanh |

### 32.1. Runbook cơ bản

1. Mở incident ID và ghi timestamps UTC, Pod UID/container ID/image digest/node.
2. Giữ event IDs, audit metadata, network flow logs và node/CRI evidence theo retention.
3. Xác định Secret/ServiceAccount/cloud/DB credentials có thể bị truy cập.
4. Cô lập egress/traffic theo chính sách, cân nhắc forensic preservation trước khi terminate Pod.
5. Nếu có host compromise signals, cordon/isolate/reprovision node qua operator runbook.
6. Revoke/rotate credentials ở issuer/provider nếu có khả năng lộ; không chỉ delete Kubernetes Secret.
7. Vá app, image, kernel/runtime/CRI; siết RBAC/network/Secret scopes và admission.
8. Redeploy image digest được xác minh và test lại detection với sensor healthy.
9. Viết root cause, cập nhật positive/negative regression tests và rule coverage.
10. Xem lại exception scope, owner, expiry và response SLO.

**Không auto-kill Pod chỉ vì có một shell** nếu chưa có risk policy rõ ràng: có thể gây outage, phá chứng cứ, gián đoạn debug hợp lệ hoặc làm mất dữ liệu. Auto-response cần confidence threshold, exclusion an toàn, approval và rollback.

## 33. Phòng ngừa bổ sung cho container workloads

- Base image tối giản/distroless khi app không cần shell/package manager.
- Runtime non-root, `allowPrivilegeEscalation: false`, drop ALL, seccomp/LSM, `readOnlyRootFilesystem: true`.
- Writable volumes tối thiểu; dùng `noexec` khi phù hợp và driver hỗ trợ, test nghiệp vụ.
- Không cấp ServiceAccount token khi không cần API; thu hẹp quyền `pods/exec` và ephemeral debug.
- Không mount Docker/containerd socket, hostPath nhạy cảm hay host network/PID cho app thường.
- NetworkPolicy/egress allowlist thực sự enforce trên CNI; giảm đường tới metadata APIs.
- Image digest, provenance/signature/SBOM, CVE scans và registry allowlist trong CI/admission.
- Tách workload chạy code không tin cậy bằng sandbox/node pool nếu threat model yêu cầu.
- Phiên bản kernel/CRI/eBPF sensor được vá và theo dõi security advisories.
- Review Secrets handling, rotation, logging hygiene và runtime file/process drift.

**Không có shell trong image vẫn chưa đủ:** ứng dụng có thể thực thi code qua interpreter/JIT hoặc có shell được mount vào từ nơi khác. `noexec` cũng không phải biện pháp tuyệt đối vì app/interpreter có thể xử lý nội dung dữ liệu mà không exec trực tiếp từ file.

## 34. Troubleshooting khi không thấy alert như mong đợi

| Hiện tượng | Khả năng nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Pod bị PSA từ chối | SecurityContext lỗi hoặc cluster policy khác | Đọc server dry-run message, không hạ policy |
| Pod không Ready | Pull image, CPU/memory, Python startup | Pod events/logs, node resources |
| Không ghi được `/work` | UID/fsGroup/emptyDir ownership | Kiểm tra volume semantics, không nâng privileged |
| HTTP localhost không phản hồi | Server chưa bind hoặc crash | Đợi/retry, xem app logs |
| Wget command missing | Image/tool build không chứa applet | Kiểm tra image lab, không cài root package trên prod |
| `kubectl exec` Forbidden | Không có `pods/exec` RBAC | NOT_RUN, xin test access theo quy trình |
| Falco không báo shell | Driver/rule/filter/metadata hoặc event drops | Kiểm tra sensor health/version/fields |
| Terminal-shell default rule không báo | Lab chạy không TTY | Dùng execve-based detection nếu policy yêu cầu |
| Alert shell lúc startup | Entry point dùng shell | Phân loại baseline theo parent/time |
| Python direct exec tạo shell alert | Rule quá rộng/misconfigured | Đọc matched process/rule events |
| Downloader alert nhưng file không tạo | HTTP failed hoặc thiếu permission | Kiểm tra return code/network/write |
| File tạo nhưng sensor không thấy write | File telemetry chưa bật hoặc path không hỗ trợ | NOT_RUN cho file detection |
| Drop-and-execute không thấy BusyBox trong emptyDir | Upper-layer-specific rule | Dùng detector hỗ trợ volume execution |
| Có pods/exec audit nhưng không có shell | Attach/command không phải shell, mất process event | Phân biệt API và runtime events |
| Shell có nhưng không có pods/exec audit | App tự spawn hoặc audit disabled | Tìm app/network evidence |
| SIEM không có Pod UID | Metadata enrichment lỗi/cache stale | Join containerID/node/CRI metadata |
| Duplicate alerts | Retries, nhiều rules, collector duplication | Dedupe theo source event ID |
| Drops tăng | Event volume, buffer, backpressure | Tối ưu filters/capacity và kiểm chứng lại |

**Không tắt Falco, seccomp, PSS Restricted, NetworkPolicy hoặc image policy trong production để làm một lab xanh.** Thiếu sensor hoặc quyền nghĩa là test chưa được thực hiện đầy đủ.

## 35. Checklist production

### Coverage

- [ ] Mọi workload có owner, image digest, process baseline và trust classification.
- [ ] Detector hiện diện trên node pools phù hợp với Linux/kernel/CRI/sandbox runtime.
- [ ] Process exec, file operations, network/DNS và Kubernetes API audit được đánh giá mức coverage.
- [ ] `pods/exec`/`pods/attach`/`pods/ephemeralcontainers` được audit theo chính sách.
- [ ] Event timestamps, Pod UID/container ID/image digest và owner enrichment đáng tin.
- [ ] Sensor health/dropped-event counters/collector queues có SLO và alert.

### Detection quality

- [ ] Có tests cho shell không TTY, downloader, text-only download, startup shell và Python direct exec.
- [ ] Phân biệt downloader được gọi, transfer thành công, file write và executable run.
- [ ] Có cách nhận diện BusyBox/multicall binary, renamed tool, interpreter download và writable volumes.
- [ ] Không coi overlay upper layer detection là coverage cho mọi PVC/emptyDir.
- [ ] Exceptions giới hạn theo owner/scope/time và có expiry; không mute mọi shell ở prod.
- [ ] Có positive/negative/canary E2E tests, phiên bản rules và rollback.
- [ ] Alert không làm lộ URL tokens, credentials, PII hay file content nhạy cảm.

### Response và controls

- [ ] RBAC exec/debug/ephemeralcontainers được quản lý, audit và review.
- [ ] Image trust/CVE/SBOM/provenance, non-root, APE=false, drop ALL, seccomp/LSM được kiểm tra.
- [ ] Egress và Secret scopes được giới hạn; NetworkPolicy được test qua network thực.
- [ ] Có playbook preserve evidence, network containment, credential rotation, node compromise.
- [ ] Kết quả PASS/FAIL/NOT_RUN/INCONCLUSIVE được phân biệt; không có green giả.
- [ ] Đã diễn tập bằng dữ liệu benign trong namespace riêng, không tải malware hoặc chạy privileged.

## 36. Câu hỏi tự kiểm tra

1. Vì sao shell được spawn không tự là bằng chứng xâm nhập?
2. Vì sao `pods/exec` audit event khác `execve` process event?
3. Ứng dụng RCE có thể spawn shell mà không tạo pods/exec event không?
4. Attach có luôn spawn process mới không?
5. Debug ephemeral container dùng Kubernetes subresource nào?
6. Thấy `wget` exec có chứng minh transfer thành công không?
7. Download qua Python/Node có bắt buộc sinh `curl`/`wget` process không?
8. File write khác drop-and-execute ở đâu?
9. Vì sao `is_exe_upper_layer` có thể bỏ sót file thực thi trong PVC/emptyDir?
10. Quy tắc chỉ dựa TTY sẽ bỏ sót shell nào?
11. Multicall BusyBox hoặc renamed binary ảnh hưởng rule dựa tên thế nào?
12. Khi có audit exec và shell gần nhau, có thể quy luôn process cho API user không?
13. Vì sao cần Pod UID/container ID và image digest?
14. Nếu sensor dropping events, có thể kết luận “không có mối đe dọa” không?
15. Lab `tool-marker.txt` tải từ localhost có chạy mã mới không?
16. Có cần tải script từ Internet để kiểm thử detector không?
17. Vì sao `kubectl logs` không phải syscall trace?
18. Suppression “ignore toàn bộ shell ở prod” gây nguy cơ nào?
19. Phải làm gì nếu shell lạ có khả năng đọc Secret volumes?
20. Sensor chưa có hoặc không được cấp dashboard thì result là gì?

**Gợi ý:** (1) debug/CI/entrypoint hợp lệ; (2) API identity vs process event; (3) có; (4) không; (5) pods/ephemeralcontainers; (6) không; (7) không; (8) ghi file so với thực thi file mới; (9) field áp với overlayfs theo support; (10) noninteractive `sh -c`; (11) tên process không nhất thiết phản ánh công cụ; (12) không, cần correlation evidence; (13) avoid name reuse/wrong attribution; (14) không; (15) không, chỉ là text; (16) không; (17) application stdout/stderr; (18) blind spot; (19) preserve evidence, contain, revoke/rotate nếu nguy cơ lộ; (20) DETECTION_NOT_RUN.

## 37. Tài liệu tham khảo

- [Falco — Basic Elements of Rules](https://falco.org/docs/concepts/rules/basic-elements/) — rule structure, macros và process-spawn conditions.
- [Falco — Rule Conditions](https://falco.org/docs/rules/conditions/) — expression syntax và deprecation của `evt.dir`.
- [Falco — Supported Fields](https://falco.org/docs/reference/rules/supported-fields/) — `proc.*`, `evt.*` và container fields.
- [Falco — Default Rules](https://falco.org/docs/reference/rules/default-rules/) — terminal shell, package managers, suspicious tools, drop-and-execute.
- [Falco — Rule Style Guide](https://falco.org/docs/concepts/rules/style-guide/) — field naming, output và performance.
- [Falco — Dropped Events Troubleshooting](https://falco.org/docs/troubleshooting/dropping/) — driver metrics, buffering và event loss.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit policy/events/retention.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — debug subresource và RBAC.
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — exec/attach/debug permissions.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — non-root/APE/capabilities/seccomp.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted policy.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — egress isolation.
- [Tetragon Documentation](https://tetragon.io/docs/) — lựa chọn runtime process observability dựa eBPF.
- [MITRE ATT&CK — Command and Scripting Interpreter](https://attack.mitre.org/techniques/T1059/) — taxonomy cho process/shell detections.

Các fields/rules/default settings của Falco, kernel driver, CRI và Kubernetes thay đổi theo phiên bản; hãy xác minh trực tiếp ở cluster và sensor đích. **Các lab trong bài mới là hướng dẫn, không tuyên bố đã được chạy thực tế.**

## 38. Ghi nhớ

**Phát hiện shell ngoài dự kiến và công cụ được tải vào container là bài toán đối chiếu hành vi runtime với baseline, không phải nhìn thấy một tên file rồi khẳng định có malware.** Cần gắn process spawn, Kubernetes exec/debug audit, file write/execute và network egress theo Pod UID/container ID/image digest. Luôn phân biệt **shell hợp lệ với shell lạ**, **downloader được gọi với transfer hoàn tất**, **file được ghi với binary được thực thi**. Kiểm thử bằng dữ liệu vô hại ở namespace riêng, ghi rõ PASS/NOT_RUN/INCONCLUSIVE, giám sát event drops, không lộ Secrets trong telemetry và kết hợp runtime detection với image trust, least privilege, admission/egress controls cùng incident response.
