# Mô phỏng hành vi nguy hiểm để kiểm chứng cảnh báo runtime

> **Phạm vi:** Bài Knowledge thuộc chương **Kiểm chứng bảo mật** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Mô-đun hướng dẫn bảo mật container xuyên suốt từ thiết kế image, build và quét lỗ hổng, SBOM, registry, đặc quyền Linux, secrets, chính sách Pod/Kubernetes đến runtime monitoring và ứng phó sự cố. Bài này tập trung vào **thử nghiệm có kiểm soát** để chứng minh hệ thống giám sát runtime thật sự phát hiện, tạo cảnh báo và chuyển tới đúng người khi xảy ra tín hiệu bất thường.

**Luận điểm trung tâm:** *Có agent Falco/Tetragon/EDR chạy* không đồng nghĩa *có thể phát hiện hành vi nguy hiểm*, cũng như *có một dòng log* không đồng nghĩa *SOC đã nhận được cảnh báo hữu ích*. Một phép kiểm chứng có giá trị phải nối được **hành động an toàn có thời điểm xác định → event kernel/runtime → metadata Pod/container → rule match → alert transport → người hoặc tự động hóa xử lý**, kèm kiểm thử âm tính, độ trễ, độ phủ node và khả năng tái hiện.

> **Giới hạn và quy tắc an toàn:** Chỉ chạy các tình huống trong **cluster/Docker sandbox được ủy quyền**, bằng image kiểm soát, danh tính giả, file giả và địa chỉ đích nội bộ. Không chạy exploit/escape container, malware, crypto-miner, brute-force, quét mạng bên ngoài, đọc `/etc/shadow` hoặc các Kubernetes Secrets thật, mount host runtime socket, nâng đặc quyền hay giả lập exfiltration bằng dữ liệu thật. Không cố ý vô hiệu hóa sensor/EDR. Lệnh sinh hành vi được đánh dấu **MUTATING/TRIGGER**; chỉ dùng trong lab theo change approval. Trên production ưu tiên replay/log injection được nhà cung cấp hỗ trợ hoặc canary đã duyệt, tuyệt đối không tự thực thi kịch bản gây ảnh hưởng workload.

## 1. Kết quả học tập

Sau bài này người học có thể:

1. Phân biệt kiểm chứng **khả năng nhìn thấy** (observability), **phát hiện** (detection), **chuyển cảnh báo** (delivery) và **phản ứng** (response).
2. Lập threat-to-detection matrix với tín hiệu process, file, network, container runtime và Kubernetes API, phân tách event source theo từng lớp.
3. Thiết lập ranh giới sandbox, nguồn image/digest, quyền, phạm vi node, TTL và kế hoạch cleanup an toàn.
4. Giải thích cách Falco và Tetragon thu thập sự kiện Linux, enrichment metadata và giới hạn khi kernel/eBPF/driver/container runtime không tương thích.
5. Viết quy tắc Falco minh họa có `evt.type`, `container.id`, `proc.name`, output, priority và tags; kiểm tra cú pháp trước khi kích hoạt.
6. Dùng Docker/Kubernetes để tạo **shell process vô hại** hoặc đọc/ghi file **giả lập** nhằm kích hoạt rule đã cài trong lab.
7. Phân biệt sự kiện `kubectl exec` trong Kubernetes API audit với `execve` được runtime sensor quan sát bên trong container.
8. Thiết kế thử nghiệm canary file modification, outbound đến sink nội bộ, Pod admission denial mà không truy cập bí mật thật.
9. Xây positive, negative và edge-case tests; đo detection coverage, alert latency, duplicate rate, false positives/negatives.
10. Xác minh đường đi event từ node agent qua pipeline/SIEM/on-call, kể cả mất kết nối, buffer drops và workload thay node.
11. Đọc và liên kết timestamps, Pod UID, container ID, node, process lineage, image digest và rule version để điều tra.
12. Thiết kế runbook khi không có alert, alert sai, signal thiếu, alert storm hoặc auto-response không an toàn.
13. Lập checklist nghiệm thu, evidence record và lịch regression validation sau nâng cấp image, kernel, CNI, agent và detector rules.

## 2. Tình huống: báo cáo “Falco xanh” nhưng SOC không nhìn thấy gì

Đội DevSecOps triển khai Falco DaemonSet ở mọi Linux worker nodes. Dashboard hiển thị agent Ready và controller Healthy. Một kỹ sư mở shell trong Pod sandbox qua `kubectl exec` rồi tạo file `/tmp/lab-marker.txt`. Không có cảnh báo trong kênh trực. Các giả thuyết có thể gồm:

- Sensor không nằm trên node của Pod, hoặc runtime driver/eBPF chưa hoạt động đúng.
- Sensor phát hiện `execve` nhưng rule shell trong container bị tắt hoặc có exception quá rộng.
- Image là distroless nên lệnh `sh` không tồn tại; không có hành vi cần match.
- Event có nhưng không được enrichment vì container metadata lookup chậm; filter theo namespace sai.
- Rule match có nhưng output routing/collector/SIEM bị hỏng, queue backlog hoặc drop.
- Alert tới SIEM nhưng correlation/severity filter làm ticket không được tạo.
- Kỹ sư chỉ xem Kubernetes API audit logs, không có process telemetry.
- Lỗi thời gian/timezone làm tìm sai khoảng quan sát.

Không kết luận ngay “sensor bị vô hiệu hóa” hay “rule không tốt”. Phải lần theo từng hop có bằng chứng.

## 3. Xác định rõ thứ cần chứng minh

### 3.1. Bốn mức xác thực

| Cấp | Câu hỏi | Evidence tối thiểu |
|---|---|---|
| **L0 — Data capture** | Node agent có thu event thực không? | Agent/driver health, event stream, drops, Pod/node identity |
| **L1 — Detection** | Rule có match đúng sự kiện? | Rule ID/version, condition, raw event và local verdict |
| **L2 — Delivery** | Alert đã đến pipeline/SIEM/on-call? | Event ID, collector ack, timestamp, destination |
| **L3 — Response** | Đúng người/quy trình có thể xử lý? | Ticket, severity, playbook, owner, containment decision |

Chạy một test thành công ở L0 không được ghi **PASS toàn bộ**. Nếu môi trường chỉ cấu hình Falco stdout, L2 có thể là “đã đọc được stdout” nhưng L3 “NOT TESTED”; phải khai báo đúng phạm vi.

### 3.2. Detection là khác prevention

| Hành động | Lớp kiểm soát | Kết quả |
|---|---|---|
| Kubernetes RBAC từ chối exec | API authorization/admission | Không tạo shell; có thể có API audit denial |
| Pod Security Admission từ chối privileged Pod | Admission | Pod không được tạo, không có syscall của Pod đó |
| seccomp từ chối syscall | Kernel runtime enforcement | System call bị chặn; telemetry phụ thuộc sensor |
| Falco phát cảnh báo exec | Runtime detection | Cảnh báo; **không tự block process** |
| Tetragon observation policy | eBPF event/TracingPolicy | Có event; chỉ chặn nếu feature/action enforcement được cấu hình và hỗ trợ |
| NetworkPolicy chặn egress | CNI dataplane enforcement | Packet bị chặn; telemetry chỉ có nếu engine/logging hỗ trợ |

Một phép thử bị admission ngăn thành công vẫn là **prevention PASS** nhưng **runtime signal có thể không tồn tại**. Không bắt runtime sensor “bắt” một process chưa được khởi tạo.

### 3.3. Bằng chứng qua các lớp

~~~text
Benign lab trigger with test_id
    |
    v
Container process / file / connection attempt
    |
    v
Linux kernel events: execve, open, connect, ...
    |
    v
Node sensor (Falco/Tetragon/EDR)
    |
    v
Rule/policy match + metadata enrichment
    |
    v
stdout / JSON / gRPC / forwarder
    |
    v
Collector + queue + SIEM + alert rule
    |
    v
Ticket / paging / triage / response
    |
    v
Verified evidence: trigger -> alert -> human action
~~~

Trong Kubernetes còn luồng riêng **client → API server → Audit policy/backend**, ghi hành động trên Kubernetes resources và subresources. Audit API **không** tự thu mọi tiến trình, syscall hoặc file write bên trong container.

## 4. Threat model chuyển thành phép thử vô hại

### 4.1. Ma trận chuyển đổi

| Tín hiệu thực cần phát hiện | Giả lập phòng thủ an toàn | Không được thực hiện |
|---|---|---|
| Shell bất thường trong app container | `kubectl exec` chạy `/bin/sh -c 'printf LAB...'` trong Pod canary | Interactive shell vào production, dùng shell để leo quyền |
| Binary lạ xuất hiện | Chạy binary **được duyệt** chỉ in test marker | Tải miner/malware hoặc binary không rõ provenance |
| Ghi/đọc file nhạy cảm | Ghi/đọc `/tmp/rv-sim/fake-credential.txt` chứa chuỗi giả | Đọc thật `/etc/shadow`, KSA token, host credential |
| Kết nối mạng ra ngoài không mong đợi | Gọi một HTTP sink **trong namespace test** | Gửi dữ liệu ra Internet, C2 hoặc địa chỉ bên ngoài |
| Pod chạy privileged/hostPath | `kubectl apply --dry-run=server` để xác minh admission từ chối **manifest giả** | Tạo privileged Pod hoặc mount host filesystem |
| Dùng container exec từ Kubernetes API | Dùng test identity có quyền exec trong namespace lab | Mở exec vào workload người khác/production |
| Đổi Kubernetes Role/ServiceAccount | Kiểm tra policy bằng `kubectl auth can-i` và API audit giả/replay | Thật sự mở cluster-admin hoặc rotate credentials thật |
| Container escape / kernel exploit | Tabletop + replay event tổng hợp có trường mô phỏng | Thực hiện exploit, chỉnh kernel hay runtime |
| Exfiltration | Synthetic payload `LAB_ONLY` tới sink nội bộ không lưu data thật | Upload secrets/PII hoặc chạy egress ra Internet |
| Kill/tamper agent | Tabletop sensor unavailable và metrics/alert tests | Dừng Falco/Tetragon/EDR trên production |

**Chú ý:** “Giả lập” có thể chỉ tạo một **tín hiệu** mà attacker cũng thường gây ra; nó không tái tạo toàn bộ attack chain. Ví dụ spawn `sh` không chứng minh có attacker hoặc đã xảy ra container escape. Kết quả phải ghi rõ *behavior tested* và *behavior not tested*.

### 4.2. Phân loại mức rủi ro mô phỏng

- **S0 — Offline:** Unit test rule, parse synthetic events và tabletop, không cần cluster.
- **S1 — Sandbox benign runtime:** Chạy process/file/network vô hại trong Pod cô lập.
- **S2 — Controlled misconfiguration denial:** Dry-run admission và RBAC checks, không áp object nguy hiểm.
- **S3 — High-risk/production-like:** Chỉ test bằng lab chuyên biệt/công cụ vendor, có approval, impact assessment và monitoring.
- **S4 — Thực tế phá hoại/khai thác:** **Ngoài phạm vi bài học**.

Lựa chọn S0–S2 là mặc định. Không nâng từ S1 lên S3 vì “rule chưa báo”.

## 5. Chuẩn bị môi trường sandbox và quyền

### 5.1. Ranh giới tối thiểu

1. Namespace riêng, tên nhận diện test (ví dụ `runtime-validation-lab`).
2. Một Pod Linux không privileged, không hostNetwork/hostPID/hostIPC, không hostPath, không runtime socket mounts.
3. ServiceAccount riêng, `automountServiceAccountToken: false` nếu không cần gọi Kubernetes API.
4. Image từ registry được duyệt, **pin digest** đã quét và có utilities cần thiết cho bài.
5. NetworkPolicy giới hạn ingress/egress, chỉ cho sink nội bộ khi test network; bảo đảm policy engine đang enforce.
6. Resource quota/limits, Pod TTL/cleanup owner, log retention và escalation contacts.
7. Runtime sensor được cài trước trên node test; không cần thêm quyền privileged cho app Pod.
8. Một danh sách detection rule IDs/version, collector, SIEM index, thời gian đồng bộ UTC và user on-call test.

### 5.2. Không dùng cùng ServiceAccount với sản phẩm

Người dùng test cần quyền đủ để tạo/đọc Pod trong namespace lab và, nếu làm lab `kubectl exec`, quyền trên subresource `pods/exec` **chỉ trong namespace lab**. Không cấp cluster-admin để “không bị RBAC cản”. Nếu một bước cần quyền ngoài phạm vi, dừng bước đó và ghi NOT AUTHORIZED.

### 5.3. Chụp baseline

~~~bash
# READ-ONLY: xác nhận context và trạng thái tài nguyên hiện có.
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespaces
kubectl -n runtime-validation-lab get pods -o wide
kubectl -n runtime-validation-lab get events --sort-by=.metadata.creationTimestamp
kubectl auth can-i create pods -n runtime-validation-lab
kubectl auth can-i create pods/exec -n runtime-validation-lab
~~~

Nếu namespace chưa tồn tại, nhờ platform owner tạo theo chính sách lab; **không** đổi kube-context hoặc tạo namespace production tùy tiện. `can-i` là RBAC check tại thời điểm đó, không chứng minh mọi admission/network rules đều cho phép.

### 5.4. Biến nhận diện cuộc thử

Lập mã `run_id` không chứa PII, ví dụ `rv-lab-20261214-A01`. Dùng nhãn `purpose=runtime-validation`, `owner=security-training`, `expires-at=YYYY-MM-DD` và ghi test case ID/timestamp trước mỗi trigger. Không để ID trong username thật, access token hoặc image registry secret.

## 6. Thu thập telemetry: quan sát tầng nào?

| Nguồn | Thấy được | Không thấy đầy đủ |
|---|---|---|
| Linux kernel/syscalls qua Falco | Process exec, file/network syscalls, container metadata khi có | Ý nghĩa business/authz thực; không tự có mọi network payload |
| Tetragon/eBPF | Process lifecycle, identity/Pod metadata, events TracingPolicy được cấu hình | Hành động app-level chưa instrument, mọi traffic payload |
| Kubernetes API audit | `pods/exec`, tạo/sửa RBAC, Pods, Secrets API requests theo audit policy | `execve` trong container, file writes nội bộ sau exec |
| Kubelet/container runtime logs | Lifecycle, image pulls, restart, OOM, CRI errors | Luồng hành vi process/file chi tiết |
| CNI flow logs | Source/destination/policy verdict nếu plugin hỗ trợ | Lệnh shell và file content |
| Application/audit logs | User/business action, auth decisions, request IDs | Toàn bộ kernel-level process activity |
| Cloud/host EDR | Host/process/file/network activity theo agent | Có thể thiếu Pod labels/namespace nếu enrichment không đầy đủ |

### 6.1. Không đồng nhất “không có log” với “không có hành vi”

Khi một lớp không có event, cần xác định:

- Hành động có thực thi thành công không (exit code, app log, timestamp)?
- Sensor có trên đúng node/OS/kernel không?
- Có event drops, rate limiting, sampling hoặc filter không?
- Metadata lookup có mất Pod name/namespace không?
- Collector/transport/SIEM có còn kết nối không?
- Audit policy có ghi đúng resources/stages không?

Nếu câu nào UNKNOWN, kết luận phải là **INCONCLUSIVE**, không tự ghi DETECTION PASS hoặc an toàn tuyệt đối.

## 7. Thiết kế test case trước khi tạo sự kiện

### 7.1. Mỗi test là một giả thuyết cụ thể

Ví dụ:

> “Nếu một shell `/bin/sh` được thực thi **trong Pod lab** đã định, trên node có Falco driver hoạt động, rule `RV Lab Shell Spawn` sẽ tạo đúng loại event trong 30 giây; collector đưa nó tới SIEM trong thêm 60 giây, gồm namespace/Pod/container ID tương ứng. Chạy `/bin/true` không phải tạo alert theo rule này.”

Giả thuyết có:

- **Preconditions:** Pod tồn tại, image chứa shell, rule được load, agent/node healthy, timezone thống nhất.
- **Trigger:** Một lần `kubectl exec` chạy shell in marker, không cần quyền root.
- **Expected L0:** Event exec trên đúng node/container.
- **Expected L1:** Falco rule/priority/tags khớp.
- **Expected L2:** Alert tới đúng destination, không mất/lặp vượt ngưỡng.
- **Expected L3:** SOC nhìn thấy ticket/test event với đúng run ID.
- **Negative control:** Một `/bin/true` execution không match **shell-only rule**.
- **Timeout:** Ngưỡng đã thỏa thuận, chứ không đợi vô hạn.

### 7.2. Mẫu test-case record

~~~yaml
test_id: RV-EXEC-001
run_id: rv-lab-20261214-A01
owner: security-engineering
environment: isolated-sandbox
scope:
  namespace: runtime-validation-lab
  pod: rv-app
  node: NODE_FROM_BASELINE
trigger:
  description: "Exec a benign shell that prints only an artificial marker"
  type: kubernetes-pods-exec
expect:
  telemetry_source: falco-syscall
  rule_name: "RV Lab Shell Spawn"
  alert_severity: NOTICE
  required_dimensions: [event_time, node, container_id, pod, namespace]
  max_detection_seconds: 30
  max_delivery_seconds: 60
  negative_control: "Exec /bin/true must not match shell-only rule"
result:
  execution: NOT_RUN
  observed_alert: UNKNOWN
  status: NOT_TESTED
~~~

Đây là mẫu evidence, không phải một CRD Kubernetes; không `kubectl apply` file này.

### 7.3. Phân biệt điều kiện thử với kết quả

| Trạng thái | Ý nghĩa |
|---|---|
| **PASS** | Trigger thực thi thành công và có bằng chứng ở các cấp L0–L3 được yêu cầu |
| **FAIL** | Trigger hợp lệ nhưng detection/alert/gate không đạt |
| **INCONCLUSIVE** | Thiếu agent/telemetry, clock sai, quyền không đủ, hoặc không xác nhận trigger có chạy |
| **NOT TESTED** | Chủ ý chưa chạy, ví dụ không có Tetragon trên cluster |
| **SKIPPED — UNSAFE** | Không thực thi vì tác động vượt giới hạn được cấp |

Nếu `kubectl exec` trả `Forbidden`, đây là **RBAC prevention event**, không phải một shell execution test FAIL. Phân loại kết quả đúng lớp bảo vệ.

### 7.4. Dữ liệu giả không được gây hiểu nhầm

Không dùng tên file `private-prod-key.pem` rồi sao chép private key thật để “giống tấn công”. Test data nên có prefix `RV_LAB_ONLY`, không có đặc tính credential hợp lệ và được loại khỏi backup lâu dài. Correlation ID không chứa PII/hostname nhạy cảm.

## 8. Preflight sensor Falco/Tetragon và đường xuất log

### 8.1. Kiểm kê agent trước khi test

~~~bash
# READ-ONLY, không thay đổi cluster.
kubectl get nodes -o wide
kubectl get daemonsets -A
kubectl get pods -A -o wide
kubectl -n runtime-validation-lab get pod rv-app -o wide
~~~

Falco/Tetragon có thể được triển khai ở namespace khác, release name khác hoặc qua EDR agent của vendor. Không giả định luôn có namespace `falco`, `kube-system` hay label cố định. Xác định đúng operator/DaemonSet/namespace từ inventory đã duyệt.

### 8.2. Yêu cầu khi dùng Falco

Ghi:

- Falco version, ruleset version, enabled rules và configuration.
- Event source: syscall, plugin (nếu có); kernel driver/eBPF mode đang sử dụng.
- Node daemon coverage, process health, container runtime enrichment.
- Output JSON/stdout/file/HTTP/collector và queue/buffer settings.
- Event drops, skipped metadata, CPU pressure và ruleset load errors.
- Namespace/Pod labels và node ID để kết nối test với alert.

**Falco rule cho syscall events không tự thay thế Kubernetes audit rules**, và ngược lại. Nếu cần quan sát `kubectl exec` ở API layer, Kubernetes audit log phải được cấu hình riêng và lưu đúng stages/resources.

### 8.3. Yêu cầu khi dùng Tetragon

Tetragon dựa trên Linux eBPF và có thể phát `process_exec`/`process_exit` events. Ghi:

- Version, kernel compatibility và DaemonSet coverage.
- Có event streaming qua JSON logs/gRPC/`tetra` hay không.
- Process/Pod metadata enrichment và labels.
- TracingPolicy CRDs nào thực sự được load, hooks/selectors được bật.
- Observer mode hoặc enforcement mode; không giả định có blocking chỉ vì thấy event.
- Visibility và giới hạn file/network events theo policy/version.

Tetragon `TracingPolicy` là cơ chế mạnh có thể cấu hình actions; **không cài TracingPolicy có action kill/override/deny** chỉ để thử. Bài này ưu tiên process observation trong sandbox.

### 8.4. Linux kernel và Windows khác nhau

Falco syscall driver và Tetragon eBPF trong các ví dụ hướng Linux container hosts; không mặc định chạy tương tự trên Windows container nodes. Trên Windows, dùng provider-supported ETW, Defender/EDR, Windows event channels và hành vi validation theo sensor riêng. Các lab Linux `/bin/sh` không phải validation cho Windows HostProcess/Hyper-V.

### 8.5. Xác minh output pipeline từ trước

Test record có thể không tới SIEM nếu:

- Collector không đọc đúng namespace/container log.
- JSON parsing sai schema hoặc timestamp.
- SIEM index/retention/field mapping thiếu.
- RBAC/credentials cho output backend hết hạn.
- Rule severity bị filter khỏi alert router.
- Alert dedup/suppression đang áp rộng.
- Clock skew làm query trượt cửa sổ.

Trước trigger, xác minh dashboard/queue/alert test routing theo runbook; không chỉnh tắt production filters để “nhìn thấy event”.

## 9. Falco: quy tắc minh họa phát hiện shell trong container

### 9.1. Đọc rule như một điều kiện có thể kiểm

Falco condition syntax cho syscall events cho phép kiểm event type, process/container fields. Rule lab dưới đây cố tình hẹp vào `sh` hoặc `bash` và chỉ bắt khi process được thực thi; không bắt mọi syscall sau đó của shell.

~~~yaml
# RV Lab Shell Spawn — chỉ load trong môi trường sensor lab.
- rule: RV Lab Shell Spawn
  desc: "Detect a benign shell exec used in authorized runtime validation."
  condition: >
    (evt.type in (execve, execveat)) and
    container.id != host and
    proc.name in (sh, bash)
  output: >
    RV runtime validation shell exec |
    user=%user.name container=%container.id
    container_name=%container.name
    namespace=%k8s.ns.name pod=%k8s.pod.name
    command=%proc.cmdline parent=%proc.pname
  priority: NOTICE
  tags: [runtime_validation, lab_only, process_execution]
  source: syscall
~~~

**Giải thích:**

- `evt.type in (execve, execveat)` nhằm chọn process execution, giảm lặp alert theo mỗi syscall.
- `container.id != host` giới hạn sự kiện trong container theo Falco semantics.
- `proc.name in (sh, bash)` giả lập shell đáng ngờ; ứng dụng bình thường có thể chạy shell hợp lệ.
- `output` cung cấp đủ thông tin triage nhưng `proc.cmdline` **có thể chứa secrets** ở hệ thống thật. Trong lab chỉ dùng arguments giả; production nên có redaction/access control.
- `priority: NOTICE` thể hiện mức độ quy tắc thử, không đồng nghĩa mức độ incident “critical”.
- `tags` cho phép lọc/lập dashboard riêng với live alerts.

### 9.2. Vì sao rule chưa tự giới hạn vào namespace?

Rule trên match **mọi container có shell exec** nơi policy được load; vì vậy **chỉ load trên sensor/node thuộc cluster thử nghiệm**, hoặc tạo bản rule có filter namespace/labels được validate đúng plugin/version. Không đẩy nó thẳng lên toàn production vì alert storm/false positives.

Trong Falco, `k8s.ns.name` và `k8s.pod.name` là enrichment fields; ở một số sự kiện chúng có thể tạm `<NA>` do lookup chậm. Filter `k8s.ns.name = runtime-validation-lab` có thể bỏ sót events chưa được enrich. Phải kiểm tra trên actual agent/ruleset/metadata plugin và so sánh raw container ID → Pod UID sau đó.

### 9.3. Falco default rules và custom rule độc lập

Default Falco rules có thể đã chứa rule “shell spawned in container”, nhưng có exceptions/version differences, có thể được tùy biến hoặc disable. Nếu test custom rule, đừng giả định default rule giống tên/severity/condition. Ghi **rule name, rule file/version và loaded order** trong evidence.

### 9.4. Validate cú pháp **trước khi load**

Ví dụ trên máy vận hành Falco lab có binary và quyền hợp lệ:

~~~bash
# READ-ONLY với policy file đã được tạo trong môi trường lab.
falco --validate /path/to/rv-lab-rules.yaml
falco --version
~~~

Falco CLI hỗ trợ `-V, --validate` để đọc và kiểm rules rồi thoát. Nếu dùng macros từ default ruleset, phải load/validate đúng bộ files và thứ tự; ví dụ trên không phụ thuộc vào macros tự định nghĩa. CLI behavior và option files còn phải khớp Falco version.

### 9.5. Phân biệt rule load PASS và alert PASS

`falco --validate` PASS chỉ chứng minh **cú pháp/field/rule load** theo binary đó. Muốn chứng minh runtime detection vẫn phải phát sinh `execve` trong container, thấy raw sensor event/rule alert và đối chiếu đúng test_id/pod/node. Muốn chứng minh SOC thì phải thêm collector/ticket proof.

## 10. Docker lab: một shell vô hại có thể kiểm chứng

### 10.1. Mục tiêu và điều kiện

Mục tiêu: phát hiện **process execution của shell** trong container không privileged trên **Docker host lab** đã có Falco Linux syscall sensor. Cần Docker access được cấp cho operator; quyền dùng Docker daemon thường rất mạnh, nên không trao runtime socket hoặc docker group cho application users.

Image phải là image lab đã phê duyệt, có `/bin/sh`, `/bin/sleep` và `/bin/true`, không chứa credentials. Thay `APPROVED_IMAGE_BY_DIGEST` bằng image digest thật. Nếu image thiếu shell/distroless, không dùng debug privileged để ép nó chạy; chuyển sang image sandbox phù hợp.

### 10.2. Chuẩn bị container riêng

~~~bash
# MUTATING — chỉ trên Docker host lab được phép, không bind host paths.
docker run --rm -d \
  --name rv-validation \
  --label purpose=runtime-validation \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 64 \
  --memory 128m \
  APPROVED_IMAGE_BY_DIGEST /bin/sleep 300

# READ-ONLY: ghi container ID và security settings.
docker inspect rv-validation \
  --format '{{.Id}} {{.Config.Image}} {{.HostConfig.NetworkMode}} {{.HostConfig.Privileged}}'
~~~

`--network none` giảm network exposure cho test shell. `--read-only` phù hợp vì test này chỉ in ra stdout, không ghi file. Nếu container không start vì image command/user/runtime constraints, ghi `INCONCLUSIVE`; không tắt toàn bộ hardening chỉ để lấy alert.

### 10.3. Trigger thực thi shell

~~~bash
# MUTATING/TRIGGER — chỉ chạy khi sensor/rule lab đã sẵn sàng.
docker exec rv-validation /bin/sh -c 'printf "RV_LAB_ONLY shell execution check\n"'

# NEGATIVE CONTROL — không phải shell exec (binary /bin/true).
docker exec rv-validation /bin/true
~~~

**Expected:** Một event process execution với `proc.name=sh`, container ID tương ứng và rule `RV Lab Shell Spawn`. Lệnh `/bin/true` có thể phát **raw process event** nhưng **không được match rule shell-only**; nó vẫn có thể kích hoạt rule khác của cluster — đây không phải false positive của rule đang kiểm.

### 10.4. Dọn container

~~~bash
# MUTATING/CLEANUP — chỉ xóa container mang đúng tên lab.
docker stop rv-validation
~~~

Với `--rm`, container được xóa sau stop; giữ evidence đã redacted trước khi cleanup. Không chạy `docker system prune` hoặc xóa image/cache chung trên host.

### 10.5. Những điều **không** được suy ra

- Trigger shell không chứng minh attacker có mặt.
- Alert shell không chứng minh privilege escalation/host escape.
- Docker exec thành công không chứng minh Kubernetes `pods/exec` audit đang bật.
- Không có shell alert không chứng minh sensor hỏng nếu event xảy ra trước khi rule được load hoặc Pod không nằm trên node sensor.
- Một alert Falco stdout chưa chứng minh ticket/response path hoạt động.

## 11. Kubernetes Pod lab: sinh sự kiện trên đúng node

### 11.1. Pod mẫu không đặc quyền

Manifest sau chỉ dành cho **namespace lab có sẵn**; `image` cố ý là placeholder để tránh lôi image không kiểm duyệt. Image thực cần cung cấp `/bin/sleep`, `/bin/sh`, `/bin/true`; nhóm lab phải xác minh securityContext và image trước khi chạy.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: rv-app
  namespace: runtime-validation-lab
  labels:
    app: rv-app
    purpose: runtime-validation
    owner: security-training
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 15
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/lab/rv-toolbox@sha256:REPLACE_WITH_VERIFIED_DIGEST
      imagePullPolicy: IfNotPresent
      command: ["/bin/sleep", "3600"]
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 96Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: synthetic
          mountPath: /tmp/rv
  volumes:
    - name: synthetic
      emptyDir:
        sizeLimit: 4Mi
~~~

**Lưu ý:** `fsGroup` giúp cấp quyền group cho volume được hỗ trợ; kiểm tra quyền ghi thực tế theo image/runtime/volume type. Không thêm root, privileged hoặc hostPath chỉ để sửa lỗi `Permission denied`. Một số distributions áp thêm Pod Security Admission/network policy/restricted seccomp; phối hợp platform owner để manifest hợp baseline.

### 11.2. Tiền điều kiện mạng và danh tính

Pod không tự mount token API; đây là chủ ý. Pod không cần outbound Internet cho lab shell/file. Chỉ khi thực hành network-sink mới mở egress hẹp qua NetworkPolicy đến sink nội bộ do người hướng dẫn cung cấp.

### 11.3. Kiểm tra policy và manifest trước áp dụng

~~~bash
# READ-ONLY: namespace, node, permissions và policy context.
kubectl get namespace runtime-validation-lab --show-labels
kubectl -n runtime-validation-lab get networkpolicy
kubectl auth can-i create pods -n runtime-validation-lab
kubectl auth can-i create pods/exec -n runtime-validation-lab

# VALIDATION qua API server (cần namespace và image config phù hợp):
kubectl -n runtime-validation-lab apply \
  --dry-run=server -f rv-app-approved.yaml
~~~

`--dry-run=server` không lưu object; nó vẫn cần API/RBAC/admission access. File `rv-app-approved.yaml` là bản manifest đã được người hướng dẫn chuẩn bị sau khi thay digest placeholder; **không phải file ngoài phạm vi bài được worker tạo**.

### 11.4. Chạy trong sandbox và ghi Pod/node

~~~bash
# MUTATING — chỉ khi owner phê duyệt áp manifest đã review.
kubectl -n runtime-validation-lab apply -f rv-app-approved.yaml

# READ-ONLY — đợi, không sửa resource.
kubectl -n runtime-validation-lab wait \
  --for=condition=Ready pod/rv-app --timeout=120s
kubectl -n runtime-validation-lab get pod rv-app -o wide
kubectl -n runtime-validation-lab get pod rv-app \
  -o jsonpath='{.metadata.uid}{" node="}{.spec.nodeName}{"\n"}'
~~~

Nếu Pod không Ready vì imagePull/PSA/volume/memory, dừng test; không gỡ policies hoặc đổi node vào production để ép thành công.

### 11.5. Trigger shell canary và control

~~~bash
# MUTATING/TRIGGER — process /bin/sh thực thi lệnh in marker.
kubectl -n runtime-validation-lab exec pod/rv-app -c app \
  -- /bin/sh -c 'printf "RV_LAB_ONLY pod shell marker\n"'

# NEGATIVE CONTROL — chạy binary không phải shell.
kubectl -n runtime-validation-lab exec pod/rv-app -c app \
  -- /bin/true
~~~

Ghi timestamp theo UTC trước/sau mỗi lệnh, Pod UID, node và test ID. Đối với rule Falco Mục 9, `/bin/sh` là expected trigger; `/bin/true` là negative control cho chính **rule shell-only**, không phải toàn bộ Falco.

### 11.6. Dọn dẹp có xác nhận

~~~bash
# MUTATING/CLEANUP — chỉ xóa Pod duy nhất có owner/lab scope xác nhận.
kubectl -n runtime-validation-lab delete pod rv-app --wait=true
~~~

Không xóa namespace dùng chung hoặc Falco/Tetragon DaemonSets. Lưu event/alert evidence đã redacted trước cleanup. Nếu `kubectl exec` bị từ chối, ghi RBAC prevention PASS hoặc NOT AUTHORIZED, không nới role cho thuận tiện.

## 12. Phân biệt `kubectl exec` audit và `execve` trong kernel

### 12.1. Hai sự kiện khác nhau

~~~text
Operator terminal
   |
   | kubectl exec pod/rv-app -- /bin/sh -c ...
   v
Kubernetes API server
   | Audit record: create request to pods/exec subresource
   v
Kubelet/container runtime
   |
   v
Container process /bin/sh
   | Syscall execve/execveat
   v
Falco/Tetragon on node
   | Process event + rule match
   v
Runtime detection output
~~~

Kubernetes API audit mô tả request tới subresource `pods/exec` (method/stage/verb và user info tùy audit policy); syscall sensor mô tả process được tạo thực tế. API audit có thể chứa command arguments trong request metadata nên cần retention/access control thích hợp.

### 12.2. Những trường hợp không một-một

- RBAC từ chối API exec → có thể có audit denial, **không có process shell**.
- API exec request accepted nhưng container process không start → audit record có, kernel exec thiếu.
- Một shell script từ ứng dụng tự spawn `sh` không đi qua Kubernetes API → Falco/Tetragon có event, **không có `pods/exec` API request**.
- Attacker dùng runtime/host path ngoài API để spawn process → cần host/runtime telemetry; audit API có thể không thấy.
- Audit policy bỏ qua stage/resource → syscall event có, API audit không có.

### 12.3. Truy vấn audit phải kiểm backend thực tế

Kubernetes API audit được cấu hình bởi control-plane/audit backend; trên managed service, logs có thể nằm ở cloud logging thay vì file local. Không thể bảo đảm lệnh `kubectl logs kube-apiserver` hoạt động trên mọi managed cluster.

Tìm record theo namespace, user test, `objectRef.resource=pods`, `objectRef.subresource=exec`, `requestURI`, timestamp/response code **trong audit backend được ủy quyền**. Không đăng raw RequestReceived/RequestResponse data lên chat/ticket nếu có token/body nhạy cảm.

### 12.4. Kết quả nghiệm thu phân lớp

| API audit | Kernel event | Diễn giải hợp lý |
|---|---|---|
| Có, allowed | Có | API và runtime visibility cùng hoạt động |
| Có, denied | Không | RBAC/admission đã chặn trước runtime; expected |
| Có, allowed | Không | Debug process start, agent coverage, driver, filter |
| Không | Có | Hành động có thể không xuất phát từ API exec hoặc audit thiếu |
| Không | Không | Trigger chưa chạy, sensor/audit thiếu hoặc evidence chưa đủ |

Không tự suy nguyên nhân độc nhất từ một dòng của bảng.

## 13. Quan sát process bằng Tetragon

### 13.1. Process lifecycle mặc định

Tetragon cung cấp các events như `process_exec` và `process_exit` với thông tin binary, arguments, parent, PID/UID, container/Pod/namespace và correlation IDs khi metadata có. Có thể thu qua gRPC stream, JSON logs hoặc `tetra` CLI tùy deployment.

### 13.2. Lệnh đọc từ installation phù hợp

Ví dụ tài liệu Tetragon với **export-stdout sidecar đã được bật**:

~~~bash
# READ-ONLY: chỉ xem log, không sửa DaemonSet.
kubectl -n kube-system logs \
  -l app.kubernetes.io/name=tetragon \
  -c export-stdout --tail=100
~~~

Lệnh chỉ hoạt động khi namespace/label/container name khớp installation. Nếu không có `export-stdout`, dùng gRPC collector hoặc CLI/agent logs đã được triển khai; không tự thay đổi DaemonSet ở production để xem log.

Nếu quyền đã được cấp và có CLI/connection của Tetragon, có thể filter stream theo Pod:

~~~bash
# Ví dụ dạng CLI, tùy Tetragon version/connection.
tetra getevents -o compact --pods rv-app
~~~

Lệnh là thao tác đọc event stream; tham số/location cần xác minh theo tài liệu version. Không yêu cầu cấp thêm quyền admin vào sensor Pod cho ứng dụng test.

### 13.3. Kết nối event với test

Ví dụ hình thức rút gọn (không phải event thực đã thu):

~~~json
{
  "process_exec": {
    "process": {
      "binary": "/bin/sh",
      "arguments": "-c printf RV_LAB_ONLY...",
      "pod": {
        "namespace": "runtime-validation-lab",
        "name": "rv-app"
      }
    }
  }
}
~~~

Schema đầy đủ và thứ tự fields phụ thuộc Tetragon version; đây chỉ là mẫu minh họa. Trong test thật, giữ raw sanitized event từ sensor và mapping Pod UID/node/container ID riêng; không bịa một trường rồi kết luận ingestion PASS.

### 13.4. TracingPolicy không đồng nghĩa tự động cảnh báo

`TracingPolicy` là CRD cho hook points/selectors/actions tùy phiên bản. Nó có thể quan sát các kernel events được chỉ định, nhưng:

- Phải có CRD/controller và policy được load trong domain tương ứng.
- Cần hiểu hook/kernel version và context có hỗ trợ hay không.
- Một event quan sát được chưa chắc tạo page/ticket; cần downstream alert routing.
- Dùng `NoPost`, kill/override/deny actions ngoài scope có thể gây gián đoạn; **không triển khai enforcement actions trong labs**.

### 13.5. Phối hợp Falco và Tetragon

Cả hai có thể cùng quan sát process exec nhưng có event names, rule format, timestamp, metadata và container ID semantics khác nhau. Đừng so sánh raw JSON 1:1; hãy so sánh theo **test intent**:

| Thuộc tính | Falco | Tetragon |
|---|---|---|
| Tín hiệu | `execve/execveat` syscall event và Falco rule | `process_exec` lifecycle event |
| Rule/filter | Falco YAML rule/macros/conditions | TracingPolicy/filter/consumer logic |
| Event context | `proc.*`, `container.*`, `k8s.*` fields nếu có | process/parent/Pod/namespace metadata |
| Delivery | Falco stdout/JSON/outputs/forwarder | JSON/gRPC/collector |
| Alerting | Theo rule priority và downstream routes | Cần policy/consumer/alert router tùy architecture |
| Prevention | Không mặc định block syscall | Enforcement actions chỉ khi được cấu hình/hỗ trợ |

Hệ thống có thể dùng một trong hai hoặc vendor EDR thay thế; không bắt buộc cài đồng thời để đạt mục tiêu bài.

## 14. Canary file operations: thử trên dữ liệu giả, không chạm secrets

### 14.1. Hành vi an toàn

Chỉ tạo file `/tmp/rv/fake-credential.txt` trong `emptyDir` của **Pod lab**; nội dung:

~~~text
RV_LAB_ONLY_NOT_A_REAL_SECRET
~~~

Đây là chuỗi giả, không có format credential hợp lệ, không dùng private key/JWT/cert thật.

### 14.2. Trigger ghi rồi đọc file giả

~~~bash
# MUTATING/TRIGGER trong namespace và Pod sandbox đã duyệt:
kubectl -n runtime-validation-lab exec pod/rv-app -c app \
  -- /bin/sh -c 'printf "RV_LAB_ONLY_NOT_A_REAL_SECRET\n" > /tmp/rv/fake-credential.txt'

# READ-ONLY đối với file được tạo trong lab:
kubectl -n runtime-validation-lab exec pod/rv-app -c app \
  -- /bin/cat /tmp/rv/fake-credential.txt
~~~

Nếu root filesystem read-only, file vẫn ghi được vào `emptyDir` nếu `fsGroup`/ACL hợp lệ. Không sửa toàn bộ Pod để chạy root khi quyền không phù hợp.

### 14.3. Chính xác đang kiểm thử tín hiệu nào?

Rule shell Mục 9 có thể bắt `/bin/sh` của lệnh đầu; nó **không phải rule “đọc bí mật”**. Để chứng minh file access detection, cần policy file-event riêng chỉ match path **giả**, operation và container context, đã được validate bằng event source/field semantics của Falco/Tetragon version. 

Ví dụ nếu dùng Falco, chọn event types `open/openat/openat2`, file path `fd.name`, flags/direction thích hợp theo syscall exit/event fields; validate against `falco --validate` và actual raw events. Không tuyên bố `evt.type=openat` tự chứng minh **file read success**: phải kiểm `evt.res` và access mode/return values theo version, và có thể có events qua library khác.

### 14.4. Negative control

Ghi một file `/tmp/rv/ordinary.txt` hoặc chạy `/bin/true` để chứng minh file-rule cụ thể không báo khi path/mode ngoài scope. Nếu shell-only rule vẫn báo khi tạo ordinary file qua `sh`, đó là **kết quả đúng** của shell rule, không phải false positive của file rule. Phân tích theo từng rule ID.

### 14.5. Không giả lập đọc file host nhạy cảm

Đối với detection “sensitive file read”, dùng **file giả dưới lab path** và test rule tương ứng. Không mount host `/etc` hay Kubernetes credential directories để bắt “trông thật hơn”. Nếu cần kiểm tra built-in default rule có hard-coded sensitive paths, dùng **offline synthetic event replay** được vendor hỗ trợ, không truy cập thật.

## 15. Mô phỏng outbound connection bằng sink nội bộ

### 15.1. Vì sao không dùng endpoint public?

Trong môi trường tấn công thật, một chương trình có thể kết nối ra host không tin cậy. Để kiểm chứng sensor **không cần** gọi địa chỉ C2, server công cộng hoặc endpoint chứa dữ liệu thật. Một sink nội bộ nhận **GET request không có body, query string hay secret** là đủ tạo kết nối TCP có thể quan sát.

### 15.2. Yêu cầu đối với sink

- Sink chạy trong namespace/cluster lab, không là public LoadBalancer/NodePort.
- Chỉ trả chuỗi `RV_LAB_ONLY_OK`, không thu request headers chứa credentials.
- Không lưu payload, có rate limit nhỏ, resource quota và TTL.
- NetworkPolicy cho phép **duy nhất** Pod `rv-app` tới sink theo app/namespace selectors và TCP 8080.
- Không mở `0.0.0.0/0` hoặc `::/0` để “giúp test pass”.
- Service name/ClusterIP được owner xác minh; không dùng IP external placeholder.

### 15.3. Lệnh quan sát trước trigger

~~~bash
# READ-ONLY: đảm bảo sink là ClusterIP và endpoints đúng.
kubectl -n runtime-validation-lab get service rv-sink -o wide
kubectl -n runtime-validation-lab get endpointslice \
  -l kubernetes.io/service-name=rv-sink
kubectl -n runtime-validation-lab get networkpolicy -o yaml
~~~

Nếu sink không có endpoints, dừng. Test không nhằm chứng minh NetworkPolicy bằng cách tạo đường Internet mới.

### 15.4. Trigger kết nối không mang data thật

Giả sử image lab có `/usr/bin/wget` và sink ClusterIP được ghi là `SINK_CLUSTER_IP`:

~~~bash
# MUTATING/TRIGGER — chỉ thay IP bằng ClusterIP sink nội bộ đã xác minh.
kubectl -n runtime-validation-lab exec pod/rv-app -c app \
  -- /usr/bin/wget -qO- http://SINK_CLUSTER_IP:8080/
~~~

Lệnh chỉ nên gọi root path/health endpoint nhận GET không có body/query/headers secrets. Nếu image không có `wget`, dùng công cụ network test sẵn có đã được phê duyệt, không tải package bằng internet từ trong Pod.

### 15.5. Expected signals và sai lệch thường gặp

| Lớp | Expected | Cần ghi |
|---|---|---|
| Process | `wget` exec, nếu sensor quan sát | Binary, parent, Pod UID |
| Network | TCP connection attempt tới sink | Destination IP/port, NAT/CNI path |
| CNI | Traffic được allow theo lab policy | Flow verdict nếu CNI có logging |
| Sink | Một request vô hại | Timestamp/correlation, không chứa dữ liệu thật |
| Alert | Alert nếu **đã có rule network tương ứng** | Rule ID, policy, time |

**Không có Falco network alert không tự động là lỗi** nếu chỉ bật rule shell Mục 9. Phải có rule/TracingPolicy/network telemetry được thiết kế cho `connect`; so sánh source/destination sau NAT với expected dataplane semantics.

### 15.6. Negative control

Một destination không được allow có thể bị NetworkPolicy chặn ở CNI. Nếu vậy, ghi prevention outcome riêng và xác minh nếu event source vẫn quan sát attempted connect; không yêu cầu mọi sensor phải tạo `successful_connection` alert. Không truy cập host ngoài lab để tạo negative control; có thể dùng một sink thứ hai cũng thuộc lab nhưng bị policy chặn.

## 16. Kiểm chứng admission/RBAC mà không tạo workload nguy hiểm

### 16.1. Mô phỏng cấu hình bị từ chối bằng server-side dry run

Giả sử namespace lab áp Pod Security Admission `enforce=restricted`. Chủ đề muốn kiểm tra rằng một Pod **privileged** bị admission từ chối, nhưng **không bao giờ tạo Pod privileged thật**.

Ví dụ **chỉ để dry-run**:

~~~yaml
# rv-rejected-pod.yaml — chỉ dùng server dry-run, KHÔNG apply thật.
apiVersion: v1
kind: Pod
metadata:
  name: rv-rejected-pod
  namespace: runtime-validation-lab
spec:
  containers:
    - name: check
      image: registry.example.invalid/lab/rv-toolbox@sha256:REPLACE_WITH_VERIFIED_DIGEST
      securityContext:
        privileged: true
~~~

~~~bash
# VALIDATION ONLY: không persist object; thay image digest hợp lệ trước test.
kubectl -n runtime-validation-lab apply \
  --dry-run=server -f rv-rejected-pod.yaml
~~~

**Expected nếu namespace enforce Restricted:** server trả admission rejection, không tạo Pod. Nếu request bị RBAC deny trước admission, kết luận là `RBAC prevented`, chưa kiểm thử được PSA Restricted. Nếu server dry-run cho qua, xác minh `enforce` labels/admission policy/version và cluster support; không chạy `kubectl apply` thật để chứng minh.

### 16.2. Server dry-run không phải replay giả hoàn toàn

Dry-run vẫn gọi API server, authorization và admission webhooks có `sideEffects` phù hợp. Nó không lưu object theo thông lệ, nhưng **có thể tạo audit records và gọi webhooks bên ngoài**. Kiểm tra policy/approval của cluster; không gọi production admission không được phép chỉ vì có flag dry-run.

### 16.3. Kiểm tra RBAC cho exec

~~~bash
# READ-ONLY (SubjectAccessReview request tới API).
kubectl auth can-i create pods/exec -n runtime-validation-lab
kubectl auth can-i create pods/exec -n protected-app
~~~

Thứ hai chỉ thực hiện nếu có quyền kiểm tra và namespace `protected-app` được owner cho phép; kết quả lý tưởng cho test identity bị giới hạn là `no`. `kubectl auth can-i` không thử exec thật; đây là **authorization preflight**, không phải runtime detection test.

### 16.4. Khi nào là “detected”?

| Trigger | Đối tượng phải báo | Không được yêu cầu |
|---|---|---|
| Privileged Pod dry-run bị PSA reject | Admission response + optional API audit event | Falco process exec alert từ Pod không tồn tại |
| `pods/exec` bị RBAC reject | API audit denied request | Shell syscall event |
| `pods/exec` được phép và `/bin/sh` thực sự chạy | API audit + Falco/Tetragon process event | Tự động container escape alert |
| Runtime syscall bị seccomp deny | OS/runtime denial và sensor policy nếu bật | Process đã thực thi thành công |

Thành công kiểm soát preventive không nên bị chấm như thất bại của detector thiếu event không thể xảy ra.

## 17. Test đường truyền cảnh báo bằng synthetic event riêng biệt

### 17.1. Vì sao cần test ingestion mà không chạm kernel?

Một cluster không cho phép tạo behavior test có thể vẫn kiểm tra **L2/L3** bằng một event giả đúng schema được gửi tới **test channel** của collector/SIEM theo quy trình vendor. Điều đó chứng minh ingestion/routing và notification, **không chứng minh sensor L0 hay rule L1**.

### 17.2. Event mô phỏng (không được giả mạo là event thật)

~~~json
{
  "time": "2026-12-14T08:15:30Z",
  "rule": "RV Lab Shell Spawn",
  "priority": "Notice",
  "output": "RV_LAB_ONLY synthetic transport validation",
  "tags": ["runtime_validation", "lab_only"],
  "output_fields": {
    "container.id": "synthetic-container-id",
    "k8s.ns.name": "runtime-validation-lab",
    "k8s.pod.name": "rv-app",
    "proc.name": "sh"
  },
  "simulation": true,
  "test_id": "RV-PIPE-001"
}
~~~

Đây là mẫu **minh họa schema**, không phải Falco event thật. Hệ thống thực có thể bổ sung/bớt fields; nếu pipeline cho phép ingest JSON tùy ý, phải đánh dấu `simulation=true` và dùng index/destination cách ly để không page production hoặc làm sai incident metrics.

### 17.3. Không gửi trực tiếp vào production SIEM tùy tiện

Không gửi API POST tới alert endpoint thực với credentials đang dùng ngoài kế hoạch kiểm thử. Cần permission, test tenant/index, routing label, cleanup plan và policy bảo vệ dữ liệu. Khi platform hỗ trợ “test alert” hoặc “dry-run notification”, ưu tiên phương pháp chính thức.

### 17.4. Chứng minh từng hop

~~~text
Synthetic event generated at T0
  -> collector accepted at T1
  -> parser normalized fields at T2
  -> SIEM indexed at T3
  -> alert rule matched at T4
  -> on-call/test channel notified at T5
  -> incident ticket acknowledged at T6
~~~

Record expected ID/count, actual ID/count, timestamps, status và any filtering/dedup. Nếu T0–T5 PASS nhưng không có SOC ack ở T6, L3 FAIL/NOT TESTED tùy mục tiêu và môi trường.

### 17.5. Chống nhầm alert thật và lab

- Cảnh báo có `test_id`, `environment=sandbox`, `simulation=true` khi là synthetic.
- Ticket test không được tính là production security incident.
- Alert routing dùng recipient riêng, auto-response bị tắt/giới hạn trong sandbox.
- Có TTL và cleanup để không kéo dài alert spam.
- Event mẫu không chứa genuine usernames, secrets, tokens hoặc customer identifiers.

## 18. Xác minh end-to-end và chống đếm nhầm

### 18.1. Từ trigger tới kết quả

| Mốc | Nguồn | Bằng chứng |
|---|---|---|
| T0 | Operator lab | Run ID, user được phép, command class, timestamp UTC |
| T1 | Pod/Docker | Process exit code và Pod/container ID |
| T2 | Node sensor | Raw event, source/type, node, rule condition |
| T3 | Rule engine | Rule ID/version, priority, event correlation |
| T4 | Collector | Delivery status, retry/queue, destination |
| T5 | SIEM | Ingested alert, normalized fields/index |
| T6 | SOC | Notification/ticket, owner và triage state |

### 18.2. Phép đối chiếu mẫu

~~~text
Test ID:          RV-EXEC-001
Approved scope:   runtime-validation-lab/rv-app
Observed node:    worker-lab-02
Trigger at UTC:   08:15:30.000
Falco event UTC:  08:15:30.240
SIEM alert UTC:   08:15:33.500
SOC notification: 08:15:40.000

Detection latency T2-T0:    0.240 seconds
Transport latency T5-T2:    3.260 seconds
Notification latency T6-T5: 6.500 seconds
End-to-end T6-T0:           10.000 seconds
~~~

Số liệu là **ví dụ giả định**, không phải kết quả đã đo. Nếu các đồng hồ lệch, latency có thể âm hoặc sai; NTP/time sync và tracking monotonic time khi có phải được xác minh.

### 18.3. Không đếm log dòng nào cũng là một cảnh báo

Một lần trigger có thể tạo nhiều syscall events, sensor messages, retry/delivery attempts hoặc SIEM dedup. Phải dùng test ID, node/container ID, process correlation, time window và rule version để nhóm đúng event theo **một lần test**. Một event bị retry hai lần không chứng minh detector có recall 200%.

### 18.4. Xác minh route thực tế

Test phải tới người/team đúng theo severity/trust zone, không chỉ xuất hiện trong dashboard mà không ai trực. Trong production cần chính sách on-call, escalation, paging suppression và incident acknowledgment; với lab dùng test channel/owner đã duyệt để tránh đánh thức người trực vô cớ.

### 18.5. Phải phân biệt observe, alert và enforce

Nếu signal được log nhưng alert rule không match → L0 PASS, L1 FAIL/NOT CONFIGURED. Nếu Falco alert có nhưng SOC không thấy → L0–L1 PASS, L2 FAIL. Nếu blocked bởi policy mà alert pipeline không chạy → prevention PASS, L1–L3 có thể NOT TESTED. **Không cộng các trạng thái trái lớp thành một điểm “Secure=100%”.**

## 19. Đo độ phủ, độ nhạy và báo động sai

### 19.1. Những metric nên đo

| Metric | Cách tính/quan sát | Điều không nên suy |
|---|---|---|
| Test coverage | Số test case đã thực thi/được duyệt trên node/policy scope | Không chứng minh toàn bộ MITRE techniques đều được phát hiện |
| Sensor coverage | Nodes có agent healthy và driver/capability hợp lệ / số nodes trong scope | Pod agent Running chưa chắc syscall stream có dữ liệu |
| Test recall | TP/(TP+FN) trên tập trigger dán nhãn có ground truth | Không suy ra recall trên mọi kiểu attack thật |
| Test precision | TP/(TP+FP) trên tập alert đã đánh nhãn | Không tính được nếu chưa review false positives |
| Alert delivery success | Unique alert nhận đủ ở destination/unique alert dự kiến | Không đo bằng số dòng retry |
| Detection latency | T_sensor_alert − T_trigger | Không đo đúng nếu clock skew/queue delay |
| End-to-end latency | T_soc_ack − T_trigger | Không chỉ là tốc độ rule engine |
| Event drops | Kernel buffer/driver/collector drop counters | Zero observed drops không bảo đảm không có blind spots |
| Duplicate rate | Extra copies/unique logical events | Không phải tăng coverage |
| Alert fatigue | Alerts không actionable/theo owner/time window | Không nên triệt hết signal bằng suppressions quá rộng |

### 19.2. Ví dụ ma trận nhầm lẫn

Trong một bộ 100 tình huống lab có ground truth:

~~~text
True positive (TP):    36
False negative (FN):    4
False positive (FP):    6
True negative (TN):    54
Total cases:          100

Test recall    = 36 / (36+4)  = 90.00%
Test precision = 36 / (36+6)  = 85.71%
Test accuracy  = (36+54)/100  = 90.00%
~~~

Đây là **số liệu giả định**. Nếu tập test chỉ gồm shell exec, test recall 90% không thể đại diện cho container escape, privilege escalation hay data theft. Ground truth phải được xác minh độc lập và có negative tests đủ đa dạng.

### 19.3. Tính false-positive đúng ngữ cảnh

Một rule `proc.name=sh` báo khi kỹ sư hợp lệ vào shell sandbox là **đúng về tín hiệu** nhưng có thể là **false positive về đánh giá hành vi độc hại** nếu hệ thống coi mọi shell là incident. Phân biệt:

- **Technical match:** Sự kiện có đúng field/condition không?
- **Policy violation:** Shell có trái policy của workload/role không?
- **Security incident:** Có bằng chứng compromise hoặc rủi ro cần phản ứng không?

Không đổi rule thành “không báo mọi shell ở namespace đó” nếu còn rủi ro đáng kể; tune theo owner, image digest, executable path, workload identity và time-bound exceptions có approval.

### 19.4. Negative tests không được bỏ qua

Với rule shell:

| Hành vi | Expected |
|---|---|
| Container lab chạy `/bin/sh` | Match custom shell rule |
| Container lab chạy `/bin/true` | Không match custom shell rule |
| Host tự chạy `/bin/sh` | Không match vì `container.id != host` |
| Pod được dùng legitimate startup shell | Có thể match; cần policy exception có scope |
| Distroless container không có shell | Trigger không chạy, không kết luận detector PASS/FAIL |
| Metadata Pod trễ, container ID có | Rule có thể match nhưng thiếu Pod label/name |
| Ruleset chưa load | L1 NOT CONFIGURED; L0 có thể hoạt động |

### 19.5. Không ép coverage 100% bằng cách đổi mục tiêu

Nếu detection không bắt kiểu file access cụ thể, có thể do thiếu event source/hook hoặc policy chưa có. Cách cải thiện là bổ sung detector/test theo version và nâng coverage có kiểm soát; không thay đổi expected output từ “file read alert” thành “shell alert” để báo PASS.

## 20. Sự kiện bị rơi, hiệu năng và edge cases

### 20.1. Kernel buffer drops

Falco nhận events từ driver/kernel; khi buffer đầy hoặc event stream quá tải, event có thể bị drop. Falco cung cấp counters/metrics về kernel-side drops và cấu hình phản ứng khi dropped events theo version. Khi drops tăng, detector có thể mất process context khiến matching/enrichment không đáng tin cậy.

**Không** tạo flood syscalls để tái hiện buffer drops ở production. Trên lab, quan sát counters trong tải bình thường và dùng synthetic transport replay để kiểm pipeline resilience. Stress test detector chỉ dưới performance test plan chuyên biệt.

### 20.2. Transport và SIEM drops

Kernel events có thể được nhận đầy đủ nhưng collector queue, network, backpressure, output rate limit hoặc SIEM ingestion quota làm mất alert. Theo dõi:

- Input event rate và output alert rate.
- Queue depth, retries, dead-letter events và reject counts.
- Collector process restarts và memory pressure.
- SIEM ingestion lag và index storage/retention.
- At-least-once delivery gây duplicates cần dedup.
- TLS/credentials giữa forwarder và backend.

### 20.3. Metadata enrichment race

Container process có thể thực thi rất nhanh trước khi Falco/Tetragon thu được Pod metadata đầy đủ. Nếu rule filter theo `k8s.ns.name` và field tạm không có, alert có thể không xuất hiện; nhưng raw container exec event vẫn tồn tại. Cần so sánh cả sensor-level container IDs, CRI metadata và Pod UID theo thời gian.

### 20.4. Pod scheduling trên node không có agent

Canary Pod được schedule lại sang node mới có thể không được sensor cover nếu DaemonSet thiếu nodeSelector/tolerations, agent crash hoặc node OS khác. Test cần:

1. Ghi Pod `spec.nodeName` và UID tại thời điểm trigger.
2. Ghép node đó với trạng thái agent/driver.
3. Kiểm tra node pools, taints, Windows/Linux khác nhau.
4. Chạy ít nhất một test đại diện trên các nhóm nodes cần bảo vệ.
5. Ghi nodes không covered thành **known detection gaps**.

### 20.5. Kernel, eBPF và CRI thay đổi

Sau node OS/kernel upgrade, containerd/CRI update, CNI change hoặc nâng Falco/Tetragon version, hook/field mapping và policy behavior có thể thay. Phải chạy lại regression test và validate rule/capability matrix. Không giả định deployment agent ở trạng thái Ready là đủ.

### 20.6. Short-lived processes và timestamp

`/bin/true` chạy rất nhanh, và command `sh -c printf` có thể tồn tại chỉ vài mili giây. Một sensor polling process list có thể bỏ lỡ, còn kernel event-based sensor có thể bắt nếu đủ coverage/buffer. Ghi trigger window chính xác và tránh suy diễn từ `ps` snapshot.

### 20.7. Bảo vệ sensor và pipeline

- Giới hạn RBAC thay rules/DaemonSets/collectors.
- Pin image digest/verify provenance cho security agents.
- Bảo vệ log destination chống sửa/xóa trái phép.
- Giới hạn secrets của forwarder, TLS và network egress.
- Cảnh báo agent unavailable, ruleset load fail, output failed, event drops.
- Không tắt kernel auditing hay giảm security logs để cải thiện benchmark đơn giản.

## 21. Phân biệt tình huống detector không báo và detector báo sai

### 21.1. Quy trình xử lý “không có alert”

1. Xác nhận trigger đã thực thi và tạo behavior đúng loại (lệnh, exit code, Pod/node/time).
2. Kiểm tra scope: đúng sensor, ruleset, environment và node pool.
3. Kiểm tra L0: raw process event/driver metrics, drops, enrich fields.
4. Kiểm tra L1: rule enabled, syntax, event type, exceptions, filters, priority.
5. Kiểm tra L2: output channels, collector buffers, SIEM parse, severity/dedup rules.
6. Kiểm tra L3: page/ticket routing, active owner, severity thresholds.
7. Ghi root cause, sửa đúng lớp, chạy lại positive và negative controls.

### 21.2. Không có alert từ shell thật

Nếu `kubectl exec ... /bin/sh` trả 0 nhưng không có Falco rule:

- Rule chưa được load hay đã bị override?
- Falco node agent đúng node có event stream không?
- `evt.type` thực tế, `proc.name` và `container.id` là gì?
- Rule có filter `k8s.ns.name` nhưng enrichment trễ?
- Sensor/collector có event drops không?
- Có bị suppression/correlation backend nuốt không?

Không tăng quyền container hoặc chạy exploit nặng hơn để “kích alert”.

### 21.3. Alert sai/lặp

Nếu operator legitimate debug shell bị đánh thành critical incident:

1. Xác minh detection condition đúng hay sai.
2. Tách `indicator observed` khỏi `policy violated`.
3. Áp exception có giới hạn theo namespace/Pod identity/owner/time (nếu chính sách cho phép).
4. Thử negative control và test một hành vi tương tự ngoài exception vẫn báo.
5. Đo alert volume và kiểm tra exceptions có còn đúng sau image/namespace changes.

Không suppress toàn rule trên mọi production namespace; đó là blind spot.

### 21.4. Alert nhưng thiếu Pod metadata

Nếu chỉ có container ID và node/time:

- Dùng runtime/CRI/PID/cgroup mapping từ telemetry/forensics được phép.
- Truy vấn Pod UID, ownerReferences/namespace đã lưu trong inventory thời điểm đó.
- Kiểm tra enrichment pipeline, schema/version và lookup delays.
- Không gán nhầm một reused Pod name cho event thuộc Pod UID cũ.

### 21.5. File test “bắt sai”

Nếu tạo file giả bằng `sh` và chỉ nhận shell rule: shell detection PASS nhưng file access detection **NOT TESTED/FAIL tùy preconditions**. Muốn kiểm file, phải có raw open event và file rule riêng. Nếu test file path không writable vì securityContext, đây là **policy/volume permission issue**, chưa chứng minh Falco file detection.

### 21.6. Alert tới SIEM mà không có người nhận

Nếu Falco JSON đã được index nhưng không có ticket/page:

- L2 ingestion PASS.
- L3 response routing FAIL hoặc NOT CONFIGURED.
- Review severity mapping, dedup, suppression, on-call schedule, destination credentials.
- Thử test notification qua kênh lab, không page production.

### 21.7. Fail-open trong automation

Khi detector/SIEM metrics unavailable, automation không nên tự mark security gate PASS. Định nghĩa `HOLD/INCONCLUSIVE` cho thiếu evidence, có escalation tới owner; không tự bật privileged Pod hoặc mở network để tránh timeout.

## 22. Runbook ứng phó sự cố khi kết quả validation bất thường

### 22.1. Phân loại sự cố

| Sự cố | Ví dụ | Ưu tiên xử lý |
|---|---|---|
| **Missing detection** | Trigger shell hợp lệ, L0 có process event nhưng L1 không match | Rule condition/exception/version; xác định blind spot |
| **Sensor gap** | Pod chạy trên node không có agent | Bổ sung coverage/điều chỉnh placement theo change plan |
| **Dropped events** | Falco/collector counters tăng dưới tải | Quan sát bottleneck, khôi phục buffer/throughput có kiểm soát |
| **Pipeline outage** | Falco output có, SIEM thiếu | Collector credentials/queue/parse/backpressure |
| **Routing failure** | SIEM có alert, on-call không nhận | Alert dedup/severity/receiver/escalation |
| **False alert/storm** | Legitimate app shell gọi liên tục | Triage/tune exception hẹp, không disable toàn cluster |
| **Unexpected prevention** | PSA reject request không được mong đợi | Kiểm policy/config thật, không tắt admission tùy tiện |
| **Potential real incident** | Event bên ngoài lab scope, không có test ID | Xử lý như incident thật; không giả định do người học |
| **Auto-response risk** | Lab event kích hoạt quarantine ở production | Dừng lab, bảo vệ availability, rollback automation theo owner |

### 22.2. Xử lý theo trình tự bảo toàn an toàn

1. **Dừng trigger mới:** Ngưng phát event; không nhân đôi thử nghiệm khi chưa hiểu tác động.
2. **Xác nhận scope:** Namespace, Pod UID, node, run_id, test owner và change window có đúng không.
3. **Phân biệt simulated với thực:** Một alert không khớp test_id/scope phải được triage như signal thật, không tự suppress.
4. **Chụp bằng chứng:** Sensor health/rule version, events, output pipeline, SIEM delivery status, clock, process exit code.
5. **Đánh giá ảnh hưởng:** Có notification storm, auto-quarantine, network block hay workload restart ngoài scope không.
6. **Contain:** Nếu có hiệu ứng ngoài dự kiến, theo incident commander có thể dừng test channel, rollback rule lab hoặc isolate only test Pod; không tự tắt sensor chung.
7. **Phân lớp lỗi L0–L3:** Xác định chính xác vị trí event biến mất hoặc bị diễn giải sai.
8. **Khắc phục cấu hình:** Sửa rule/parser/metadata/policy/collector trong test branch với review và version control.
9. **Re-test:** Chạy lại trigger dương tính + âm tính và kiểm tra latency/metadata/cross-node nếu liên quan.
10. **Close:** Ghi owner, evidence, exceptions, issue ticket, hành động tiếp theo và thử lại theo lịch.

### 22.3. Khi nghi ngờ agent bị compromise

Nếu xuất hiện event liên quan disabling agent, modifying runtime socket, host process injection hoặc missing agent trên nhiều nodes trong khi không có test tương ứng:

- Bắt đầu điều tra như sự cố thật theo IR policy.
- Thu evidence từ **nguồn độc lập**: node audit/EDR, kube audit, cloud control plane, registry/deploy logs.
- Kiểm tra identity đã thay DaemonSet/ruleset, node access, image provenance.
- Cân nhắc thay node/credential rotation theo incident commander.
- Không chạy kịch bản tấn công/escape “để xem có bị compromise không”.

### 22.4. Mẫu incident/evidence record

~~~text
incident_or_test:        RV-EXEC-001 / INC-EXAMPLE
run_id:                  rv-lab-20261214-A01
environment:             isolated-sandbox
approval/change_id:      <ticket>
owner:                   <role>
start_utc:               <timestamp>
end_utc:                 <timestamp>
trigger_type:            benign_shell_exec | fake_file | sink_connect | audit_dry_run
execution_result:        SUCCESS | DENIED | NOT_RUN | UNKNOWN
cluster_namespace:       <cluster/namespace>
pod_uid/container_id:    <identifiers>
node/kernel/runtime:     <versions>
sensor_and_ruleset:      <name/versions>
raw_event_reference:     <redacted evidence>
alert_reference:         <event ID/index>
route_ticket_reference:  <ticket or NOT_TESTED>
latency_ms:              <measured or UNKNOWN>
negative_control:        PASS | FAIL | NOT_TESTED
sensor_drops:            <observed count/UNKNOWN>
result_by_level:         L0=?, L1=?, L2=?, L3=?
classification:          PASS | FAIL | INCONCLUSIVE
residual_risk:           <owner and expiry>
cleanup_confirmed:       YES | NO
~~~

### 22.5. Không đưa dữ liệu nhạy cảm vào evidence

Process command line có thể mang token; Kubernetes audit request có thể chứa query/headers. Redact trước khi copy vào tickets. Tách raw forensic logs khỏi báo cáo đào tạo, phân quyền người đọc và áp retention ngắn cho test data không cần.

## 23. Thiết kế một bài thử lặp lại được

### 23.1. Bộ ba điều kiện

Một phép thử lặp được khi:

- **Đầu vào có thể xác nhận:** Exact image digest, tool versions, command, Pod UID, node, namespace labels và rule version.
- **Điều kiện chạy cố định:** Sensor/driver, kernel, CNI, security context, output pipeline, test window, time source.
- **Kết quả được đối chiếu:** Raw event + rule alert + delivery/ticket + negative control, có giới hạn độ trễ và scope.

Khi image tag/Pod name/sensor release thay đổi, test cần được đánh dấu là một lần chạy mới chứ không sao chép PASS cũ.

### 23.2. Ma trận thay đổi và regression

| Thay đổi | Test tối thiểu cần chạy lại |
|---|---|
| Falco ruleset/exception | Syntax validation + positive/negative shell + file test |
| Falco driver/kernel/eBPF | Sensor health, process exec, event drops, cross-node |
| Tetragon version/TracingPolicy | `process_exec`, metadata, loaded policy state, delivery |
| Containerd/CRI upgrade | Container-to-Pod enrichment và image ID mapping |
| Kubernetes API/audit policy | `pods/exec` audit vs kernel exec distinction |
| Collector/SIEM parser/dedup | Synthetic L2/L3 delivery test và end-to-end ID mapping |
| Node pool add/migration | Agent coverage, OS/kernel compatibility, scheduling |
| Runtime response automation | Canary auto-response dry-run/tabletop và rollback |
| Container base image/distroless | Trigger binary availability và updated expected behavior |
| NetworkPolicy/CNI upgrade | Sink flow, allowed/denied verdict, routing metadata |

### 23.3. Chuẩn hóa tên test

Nên dùng quy tắc:

~~~text
RV-EXEC-001      Benign shell exec inside lab container
RV-EXEC-NEG-001  Benign non-shell binary negative control
RV-FILE-001      Fake file open/write under lab emptyDir
RV-NET-001       Internal sink TCP connection
RV-API-001       Kubernetes pods/exec audit path
RV-PSA-001       Privileged Pod rejected on server-side dry-run
RV-PIPE-001      Synthetic SIEM ingestion/delivery
RV-NODE-001      Cross-node sensor coverage
~~~

### 23.4. Test-run lifecycle

~~~text
REQUESTED
   |
   v
APPROVED (scope, time, owner, tool versions)
   |
   v
PREFLIGHT_PASS (sensor, rule, Pod, node, collector)
   |
   v
TRIGGERED (record timestamp + actual exit code)
   |
   v
OBSERVED (raw event + rule + output + route)
   |
   v
CLASSIFIED (PASS/FAIL/INCONCLUSIVE)
   |
   v
CLEANED (Pod/file/rule lab resources)
   |
   v
ARCHIVED (redacted evidence, follow-up owner)
~~~

Nếu preflight fail, không tự chuyển `TRIGGERED` để “vẫn có dữ liệu”. Nếu cleanup fail, giữ ticket mở tới khi platform owner xử lý; không xóa resource ngoài scope.

### 23.5. Ưu tiên đường “offline trước, runtime sau”

Khi thay rule hoặc engine:

1. Lint/parse/validate rule offline theo binary version.
2. Dùng synthetic event/replay được nhà cung cấp hỗ trợ để test filter nếu có.
3. Chạy một positive và một negative control trên Docker/K8s lab.
4. Test telemetry pipeline qua test channel.
5. Nếu thật sự cần, canary hóa detector change trên một subset nodes được duyệt.
6. Sau khi pass mới xét rollout rule trên phần còn lại của cluster.

**Không** bật detector ở chế độ block/kill trên production chỉ vì test offline PASS.

## 24. Thực hành an toàn: Lab A–N

> **Luật thực hành:** Các lab dưới đây là tình huống đào tạo; chỉ chạy lệnh thay đổi trên namespace/host sandbox được ủy quyền. Image, rule file, sink, SIEM test index và Pod trong ví dụ phải có thật và được platform owner duyệt trước. Các tên `registry.example.invalid`, `APPROVED_IMAGE_BY_DIGEST`, `SINK_CLUSTER_IP`, `rv-app-approved.yaml` đều là placeholder. Nếu không có quyền/công cụ, chọn tabletop, chấm `NOT TESTED` và nêu rõ thiếu bằng chứng; **không** tự mở quyền hay dùng dữ liệu thật.

### Lab A — Lập ma trận signal trước khi mô phỏng

**Mục tiêu:** Biến 5 rủi ro runtime thành signals có thể kiểm, không tái hiện malware/escape thật.

**Bối cảnh:** Workload Linux `orders-api` chạy không đặc quyền. Đội muốn kiểm chứng phát hiện (1) shell exec, (2) ghi file không mong đợi, (3) network connect tới đích ngoài policy, (4) exec API, (5) privileged Pod creation attempt.

**Nhiệm vụ:**

1. Với mỗi rủi ro, xác định event source (syscall, CNI flow, API audit, admission).
2. Chọn benign trigger (shell in marker, fake file, lab sink, `pods/exec`, PSA dry-run).
3. Xác định lớp expected: L0/L1/L2/L3 hay **prevention-only**.
4. Đánh dấu các hành vi **không tái hiện**: host escape, real secret read, Internet exfiltration.
5. Chỉ định owner, node/namespace và cleanup plan cho từng case.

**Đáp án:** Shell/file cần runtime syscall policy; network cần CNI/kernel rule phù hợp; exec API cần audit; PSA reject là admission/prevention, không cần runtime process alert.

**PASS:** Ma trận đủ source/trigger/expected/negative/cleanup; không có bước gây tác động thật.

### Lab B — Kiểm kê agent và điều kiện kiểm chứng

**Mục tiêu:** Chứng minh test Pod được theo dõi bởi đúng node sensor.

~~~bash
kubectl get nodes -o wide
kubectl get daemonsets -A
kubectl -n runtime-validation-lab get pods -o wide
kubectl -n runtime-validation-lab get networkpolicy
~~~

**Nhiệm vụ:**

1. Ghi node pool, OS/kernel và container runtime version.
2. Liệt kê agent DaemonSet và check ready pods trên từng node thuộc scope.
3. Ghi sensor/ruleset version, JSON output destination và metrics về drops.
4. Với Pod test, tìm `spec.nodeName` và đối chiếu có agent trên node đó.
5. Xác định dữ liệu nào không được biết chắc và đánh dấu UNKNOWN.

**PASS:** Có node-to-agent coverage matrix; chưa có coverage thì không bắt đầu trigger.

### Lab C — Validate Falco custom rule không tạo sự kiện thật

**Mục tiêu:** Phân biệt cú pháp rule PASS với runtime detection.

Sử dụng rule lab trong Mục 9, trên host/container test đã có Falco CLI:

~~~bash
# READ-ONLY với local rules file đã được chuẩn bị trên sensor lab.
falco --validate /path/to/rv-lab-rules.yaml
falco --version
~~~

**Nhiệm vụ:**

1. Kiểm tra `evt.type`, `container.id`, `proc.name` fields đúng version.
2. Giải thích vì sao `evt.type` là cần thiết để tránh match mọi syscall của shell.
3. Xác định tags/severity/output fields; có field nào có thể chứa secret không?
4. Ghi rule version/load order và nơi Falco sẽ load rule.
5. Lập kết luận `SYNTAX_PASS`, chưa được ghi `DETECTION_PASS`.

**Đáp án:** `--validate` chỉ kiểm rule loading/syntax; cần event thực qua sensor mới biết L0/L1. `proc.cmdline` có thể chứa secrets nên phải redact.

### Lab D — Docker: positive shell, negative binary

**Mục tiêu:** Ghi đúng Falco shell rule behavior.

**Nhiệm vụ:** Chạy các bước Mục 10 trên Docker host lab (nếu được cấp quyền):

1. Tạo `rv-validation` từ image digest đã duyệt, `--network none`, `--cap-drop ALL`.
2. Ghi container ID, host/node và T0.
3. `docker exec ... /bin/sh -c 'printf ...'` làm positive trigger.
4. `docker exec ... /bin/true` làm negative control.
5. Tìm Falco alert theo container ID, time window và rule name.
6. Xác minh alert delivery tới test channel nếu L2/L3 là mục tiêu.
7. Cleanup đúng container lab.

**Expected:** Shell event match; `true` không match shell-only rule. Rule khác có thể phát alert `true`, không tính là false positive của shell rule.

**PASS:** Có record L0/L1, negative control đúng, thời gian và cleanup.

### Lab E — Kubernetes Pod: cùng trigger nhưng khác audit

**Mục tiêu:** Liên kết API `pods/exec` với kernel process event.

**Nhiệm vụ:**

1. Review Pod manifest Mục 11 và quyền `pods/exec`.
2. Ghi Pod UID, node, container ID và image digest.
3. Chạy `kubectl exec ... /bin/sh -c 'printf RV_LAB_ONLY...'` khi đã được phép.
4. Tìm Kubernetes audit `pods/exec` qua backend và Falco/Tetragon exec event.
5. Chạy `/bin/true` negative control.
6. So sánh T0–T2 và metadata fields giữa audit và runtime.

**Expected:** API audit ghi request nếu policy bật; runtime sensor ghi process exec nếu driver/ruleset hoạt động. Audit có nhưng kernel event không phải lúc nào cũng là lỗi: kiểm process thực sự start và sensor coverage.

**PASS:** Có hai chuỗi bằng chứng độc lập hoặc ghi rõ tầng không hỗ trợ; không suy rằng API audit tự nhìn file writes.

### Lab F — File canary dùng dữ liệu giả

**Mục tiêu:** Không cần truy cập secrets thật để validate file access telemetry.

**Nhiệm vụ:**

1. Xác nhận `/tmp/rv` là writable `emptyDir` trong Pod test, không hostPath.
2. Ghi chuỗi `RV_LAB_ONLY_NOT_A_REAL_SECRET` vào file giả.
3. Đọc lại file bằng `/bin/cat`.
4. Nếu có file-event policy, tìm event `open/openat/openat2` và result/file path.
5. Chạy ordinary file negative control ngoài path allowlist.
6. Nếu chỉ có shell rule, ghi `FILE_DETECTION_NOT_CONFIGURED` thay vì PASS.

**Đáp án:** Shell alert khi chạy `sh` chỉ chứng minh shell rule; cần file rule và actual file event để chứng minh file detection. Không chạm `/etc/shadow`, kube token hoặc host volume.

### Lab G — Mạng: local sink và NetworkPolicy

**Mục tiêu:** Phân biệt cho phép/chặn connection và tạo alert runtime.

**Nhiệm vụ:**

1. Kiểm tra sink `rv-sink` dùng ClusterIP, endpoint Ready, namespace/owner đúng.
2. Review egress NetworkPolicy của `rv-app` chỉ allow TCP 8080 tới sink.
3. Trigger một GET tới sink qua image tool được phê duyệt.
4. Kiểm tra sink thấy một request không có secret/body.
5. Nếu có CNI flow logs, ghi allow verdict và source/destination.
6. Nếu có Falco/Tetragon network policy, ghi network event/alert; nếu không, đánh dấu NOT CONFIGURED.
7. Negative test dùng sink thứ hai **trong lab** nhưng bị policy chặn, không dùng Internet.

**PASS:** Kết luận riêng cho network prevention, runtime observe, rule alert và SIEM delivery; không có outbound tới external endpoint.

### Lab H — PSA server dry-run không tạo privileged Pod

**Mục tiêu:** Thấy policy từ chối một manifest không an toàn mà không chạy nó.

**Nhiệm vụ:**

1. Xác minh namespace test có PSA `enforce=restricted` được owner phê duyệt.
2. Review file `rv-rejected-pod.yaml` có `privileged: true` và image placeholder đã thay.
3. Chỉ chạy `kubectl apply --dry-run=server` trong lab.
4. Ghi API response reason, audit event (nếu có) và xác minh không có Pod thật.
5. Nếu RBAC từ chối trước admission, ghi `RBAC_PREVENTED`/INCONCLUSIVE cho PSA test.
6. Không bỏ `privileged: true` khỏi test manifest chỉ để command báo success; expected là REJECT.

**PASS:** Admission deny được quan sát và không có workload privileged thực thi; runtime process alert không được yêu cầu.

### Lab I — Tetragon process lifecycle và field mapping

**Mục tiêu:** Xác minh `process_exec` và `process_exit` events nếu cluster đã có Tetragon.

**Nhiệm vụ:**

1. Kiểm tra Tetragon DaemonSet/collector hiện hữu và node coverage.
2. Tìm event stream bằng `kubectl logs` hoặc `tetra getevents` trên kênh đã được ủy quyền.
3. Trong Pod test, chạy `/bin/true` (hành vi vô hại).
4. Đối chiếu binary, parent process, exit code, namespace/Pod/container metadata.
5. Liên hệ event ID/correlation nếu có với timestamp và Pod UID.
6. Giải thích vì sao có process event **không nhất thiết** nghĩa là có security page.

**PASS:** Có process lifecycle events đúng Pod/node/time và policy/consumer mapping; nếu chưa có Tetragon, `NOT TESTED`, không cài thêm sensor trên production.

### Lab J — Synthetic alert ingestion tới SIEM test channel

**Mục tiêu:** Kiểm pipeline L2–L3 mà không cần tạo syscall.

**Nhiệm vụ:**

1. Review JSON mẫu Mục 17; thêm `simulation=true` và `test_id`.
2. Dùng tính năng test ingestion/alert của platform nếu đã được phê duyệt.
3. Ghi accepted timestamp, parser fields, index, routing/severity và ticket test.
4. Kiểm dedup: gửi lại cùng logical test event theo quy trình platform, không spam.
5. Xác nhận event giả không hiển thị như production incident.
6. Dừng/kết thúc test channel theo TTL.

**PASS:** L2/L3 thực sự có evidence. Ghi `L0/L1=NOT TESTED` vì không phát sinh kernel event/rule match.

### Lab K — Chẩn đoán mất alert bằng bảng tình huống

**Bối cảnh:**

~~~text
Trigger /bin/sh exited 0 inside rv-app.
Falco agent reports Ready on worker-lab-02.
Falco JSON stdout includes matching rule.
Collector ingress count increments.
SIEM search returns no event in expected index.
~~~

**Nhiệm vụ:**

1. Phân lớp L0, L1, L2, L3: lớp nào đã PASS, lớp nào FAIL/UNKNOWN?
2. Kiểm index name, parser, timestamps/timezone, sampling, queue backlog.
3. Nêu bằng chứng cần lấy để xác định có data loss hay chỉ query sai.
4. Thiết kế một synthetic pipeline event không cần tạo thêm shell.
5. Không tắt toàn bộ SIEM filters hoặc tăng quyền workload.

**Đáp án:** L0/L1 có chứng cứ PASS; L2 mới có input ở collector, **chưa** chứng minh SIEM indexing PASS; L3 chưa thể đánh giá. Kiểm pipeline, không sửa Falco rule trước khi xác định missing hop.

### Lab L — Cross-node detection coverage

**Mục tiêu:** Không bỏ sót node pools khác nhau.

**Nhiệm vụ:**

1. Tạo danh sách nodes cùng OS/kernel/runtime/zone và Falco/Tetragon readiness.
2. Ghi Pod UID và node của mỗi canary Pod đã được platform đặt lên node đại diện.
3. Thực hiện một harmless shell trigger trên mỗi nhóm node được phép.
4. Kiểm event drops và raw event ở từng node.
5. Kiểm metadata/alert routing như nhau sau node rescheduling.
6. Đánh dấu node Windows hoặc node không có agent thành `NOT COVERED`; không tuyên bố cluster-wide PASS.

**PASS:** Có ma trận node class × sensor × test outcome, có owner xử lý mọi coverage gap.

### Lab M — Tune false positives mà không tạo blind spot

**Bối cảnh:** Rule shell Mục 9 gây alert khi `rv-app` dùng shell được phép vào thời gian bảo trì. Team định suppress mọi event `proc.name=sh` của cả cluster.

**Nhiệm vụ:**

1. Chứng minh rule match là đúng về kỹ thuật nhưng chưa đủ để kết luận malicious intent.
2. Thiết kế exception có owner, namespace/Pod identity, thời gian hết hạn và review.
3. Dựng negative control: shell ở namespace/Pod không nằm exception vẫn phải match.
4. Đo alert volume trước/sau tuning, kiểm false negative trên tập known positives.
5. Ghi rollback của exception nếu phát hiện suppression quá rộng.

**Đáp án:** Không suppress tất cả `sh`. Dùng exceptions hẹp và thời hạn, bảo đảm một hành vi đáng ngờ tương tự ngoài allowlist vẫn được báo.

### Lab N — Capstone: diễn tập validation L0–L3

**Bối cảnh:** Một hệ thống API có 3 Linux worker node pools, Falco trên một phần nodes, Tetragon trên vài nodes, collector trung gian và SIEM test tenant. Sau containerd upgrade, SOC nghi có blind spot. Không có production exploit nào được phép.

**Yêu cầu nộp:**

1. Lập impact/threat matrix: process/file/network/API/prevention.
2. Xác định version/coverage của node agents và rulesets; ghi `NOT COVERED` nếu thiếu.
3. Chọn image digest có shell/true và tạo Pod test restricted trong namespace lab.
4. Tạo run_id/test_id và timestamp UTC chính xác.
5. Dùng Falco `--validate` kiểm rule trước khi load vào sensor lab.
6. Chạy harmless `/bin/sh` trigger, `/bin/true` negative control.
7. Ghi Kubernetes `pods/exec` audit và kernel process event độc lập.
8. Test fake file bằng `emptyDir` mà không truy cập secrets thật.
9. Nếu có network sink, kiểm connection nội bộ + CNI policy verdict.
10. Dùng synthetic event để test L2/L3 qua test channel riêng.
11. Đo alert latency, duplicates, metadata completeness và event drops.
12. Chạy lại ở các nhóm nodes khác nhau nếu có cấp quyền.
13. Diễn tập L0 pass/L1 fail hoặc L1 pass/L2 fail bằng tabletop.
14. Đề xuất fix theo đúng lớp, regression plan và rollback cho rule change.
15. Xác minh không có privileged/hostPath/secret exposure/Internet egress.
16. Cleanup Pod, sink/rule lab artifacts, giữ evidence đã redacted.

**Bài nộp:** Test plan, architecture diagram, node coverage matrix, run log, positive/negative controls, raw sensor event refs, alert route/ticket refs, latency table, findings và cleanup evidence.

**Tiêu chuẩn PASS:** Mỗi level được đánh giá đúng theo evidence; các điểm thiếu được ghi FAIL/INCONCLUSIVE/NOT TESTED, không chuyển “có Falco Ready” thành bảo đảm 100% detection. Không có bước exploit/escape hoặc vượt quyền.

## 25. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Falco DaemonSet Running nghĩa là mọi event được phát hiện.” | Agent Ready chỉ là health bước đầu; cần driver, raw event, rule match, transport và node coverage. |
| “Có một syscall log là có security alert.” | Sensor event, rule alert, collector delivery và SOC response là các cấp khác nhau. |
| “Có alert là attacker đã compromise Pod.” | Alert là signal cần triage; shell exec có thể do operator hợp lệ. |
| “Shell `/bin/sh` trong container chắc chắn là malicious.” | Tùy workload, người dùng, thời gian và policy; rule match không tự chứng minh intent. |
| “Rule `proc.name=sh` không cần `evt.type`.” | Thiếu exec filter có thể match nhiều syscalls lặp từ shell đang chạy. |
| “Một shell alert chứng minh đã có privilege escalation.” | Shell execution không chứng minh nâng quyền hoặc escape container. |
| “Không có shell alert là chứng minh hệ thống an toàn.” | Có thể thiếu rule/agent/event, filter, sink hoặc không có trigger thật. |
| “Docker exec test đồng nghĩa Kubernetes audit test.” | Docker daemon và Kubernetes API audit là hai control planes khác nhau. |
| “`kubectl exec` API audit sẽ ghi mọi lệnh con trong shell.” | Audit request tới `pods/exec` không tương đương syscall/process trace bên trong container. |
| “RBAC từ chối exec nhưng Falco phải thấy shell.” | Không có process exec thành công nên không có syscall của shell để quan sát. |
| “Privileged Pod bị PSA reject là runtime detection PASS.” | Đó là admission prevention; Pod không hề chạy. |
| “`--dry-run=server` không hề tương tác hệ thống.” | Vẫn có API authorization/admission/audit và có thể gọi webhooks thích hợp. |
| “Muốn test nhạy cảm phải thật sự đọc `/etc/shadow`.” | Dùng synthetic file và rule test/replay trong lab, không đọc secret thật. |
| “Ghi file giả bằng `sh` tạo alert thì file rule PASS.” | Có thể chỉ là shell rule; cần file-specific event/condition để chứng minh. |
| “Muốn test exfiltration phải gửi thật ra Internet.” | Sink nội bộ và dữ liệu `LAB_ONLY` đủ kiểm connection/transport trong sandbox. |
| “NetworkPolicy deny bắt buộc sinh Falco connect alert.” | Prevention của CNI và detection ở syscall/network policy là các lớp riêng. |
| “Có Tetragon `process_exec` nghĩa SIEM tự có page.” | Process observation không đồng nghĩa alert routing/on-call. |
| “Tetragon TracingPolicy luôn chặn process.” | Chỉ có enforcement khi action/feature được cấu hình hỗ trợ; mặc định có thể chỉ observe. |
| “Falco có khả năng block mọi process bất thường mặc định.” | Falco chủ yếu phát hiện/cảnh báo; không suy là enforcement mặc định. |
| “Bật kprobe/eBPF mới luôn an toàn trên production.” | Cần kernel/version compatibility, performance và change approval; không tự thêm policy mạnh. |
| “Raw Falco fields luôn có Pod name và namespace ngay lập tức.” | Metadata enrichment có thể trễ hoặc thiếu; container ID/node/time vẫn quan trọng. |
| “Filter `k8s.ns.name` không thể làm mất event.” | Filter có thể bỏ sót event chưa được enrich, tùy driver/plugin/version. |
| “Pod name là định danh đủ để correlation.” | Pod name có thể tái sử dụng; dùng Pod UID/container ID/node và thời gian. |
| “Không có kernel drops thì delivery chắc chắn đủ.” | Collector/SIEM còn có queue, filtering, sampling, retries và parse errors. |
| “SIEM không tìm thấy event thì Falco rule sai.” | Có thể event đã match nhưng ingestion/index/time window bị lỗi. |
| “Đếm số dòng JSON càng nhiều nghĩa recall cao.” | Một trigger có thể sinh nhiều events/retries; phải deduplicate logical events. |
| “Một lần PASS trên node A chứng minh mọi node được bảo vệ.” | Cần coverage theo node OS/kernel/runtime/pool/taint/zone. |
| “Cluster Linux và Windows dùng chung Falco eBPF test.” | Linux eBPF/syscalls khác Windows ETW/EDR event models. |
| “`kubectl auth can-i` chứng minh runtime policy đang enforce.” | Chỉ trả lời authorization của Kubernetes API, không kiểm kernel behavior. |
| “Một event có priority CRITICAL luôn là incident critical.” | Severity rule và incident priority phải được triage theo context/asset. |
| “Tắt mọi shell alert ở production là cách giảm false positives.” | Exception rộng tạo blind spot; tune theo identity/workload và expiry. |
| “Một rule suppress ở lab không ảnh hưởng production.” | Nếu rule được deploy toàn cluster vẫn có thể gây mất visibility; scope phải rõ. |
| “Thiếu sample hoặc sensor offline vẫn có thể ghi PASS nếu các test khác tốt.” | Kết quả phải INCONCLUSIVE/HOLD với owner; không suy an toàn. |
| “Bắn hàng triệu syscalls để thử event drop là lab đơn giản.” | Load test có thể phá telemetry/host; dùng plan chuyên biệt, không chạy vô điều kiện. |
| “Chạy test tự động an toàn trên production mọi lúc.” | Cần approval, impact scope, test channel, auto-response safeguards và cleanup. |
| “Không thấy malware trong lab nghĩa detector bắt được malware.” | Benign simulation chỉ xác minh từng signal, không tái tạo toàn attack chain. |
| “Synthetic SIEM event chứng minh kernel sensor chạy.” | Chỉ kiểm pipeline L2/L3, không chứng minh L0/L1. |
| “Alert có thể chứa full command line/headers mà không rủi ro.” | Cmdline/audit metadata có thể chứa secrets/PII; cần masking, access, retention. |
| “Một alert rule không đổi thì không cần regression test sau node upgrade.” | Kernel/CRI/CNI/plugin versions có thể làm event/field mapping thay đổi. |
| “Falco `--validate` PASS là runtime alert PASS.” | Đây mới là syntactic/ruleset validation; phải có benign trigger và observed event. |
| “Nếu test Pod bị PSA block thì nên tạm bỏ PSA cho test.” | Prevention PASS; dùng test phù hợp/đổi thiết kế, không tắt guardrails. |
| “`hostPath` để đọc host test file là vô hại.” | Host path tạo ranh giới rủi ro; dùng `emptyDir` fake file. |
| “Privileged container cần thiết để tạo shell alert.” | Không cần; exec shell trong non-root container đã đủ signal. |
| “Một sự kiện từ namespace khác có thể coi là event lab.” | Nếu không khớp scope/run_id, xử lý như security event thật, không suppress. |
| “Cứ tạo nhiều alerts là SOC sẽ nhận.” | Alert router có throttle/dedup, và spam gây fatigue; kiểm từng hop bằng test ID. |
| “Kết quả test không cần dọn sạch vì chỉ là Pod nhỏ.” | TTL/cleanup đảm bảo không để sink, rule, token, resource hoặc network path ngoài kế hoạch. |

## 26. Checklist nghiệm thu kiểm chứng runtime alert

### 26.1. Authorization, scope và lab safety

- [ ] Có yêu cầu/approval, owner, time window, contact và cách dừng test.
- [ ] Mọi hành động nằm trong cluster/node/namespace test được cấp quyền.
- [ ] Không chạy exploit, container escape, malware, miner, scanner gây tải hoặc brute-force.
- [ ] Không đọc hoặc gửi secret/credential/PII thật.
- [ ] Test Pod non-root, không privileged, không hostPID/hostNetwork/hostPath.
- [ ] Runtime socket/host API không mount vào Pod/app container.
- [ ] Dùng image từ registry được duyệt và pin digest; biết shell/tools có sẵn.
- [ ] ServiceAccount riêng, không automount token nếu không cần Kubernetes API.
- [ ] Có network egress policy; sink nội bộ nếu cần test network.
- [ ] Có quota/limits, TTL và cleanup plan.
- [ ] Có nơi lưu test logs và bằng chứng đã redacted, retention hợp lý.

### 26.2. Sensor và event source

- [ ] Xác định Falco, Tetragon hoặc vendor EDR đang dùng (đúng tên/version).
- [ ] Sensor/driver/eBPF/kernel compatibility được xác nhận trên từng node pool.
- [ ] DaemonSet/agent healthy và có agent trên node chứa Pod test.
- [ ] Kubernetes audit backend/policy được xác nhận nếu kiểm `pods/exec`.
- [ ] CNI flow logs được xác nhận nếu kiểm network-policy verdict.
- [ ] Rule/TracingPolicy đã load đúng version/scope.
- [ ] Falco rule syntax `--validate` PASS trước khi load.
- [ ] Falco input/source, event fields, tags/priority và output được review.
- [ ] Sensor có metrics event drops, enqueue và output failures.
- [ ] Chênh lệch timezone/clock skew nằm trong ngưỡng đo latency.

### 26.3. Positive và negative controls

- [ ] Mỗi test có `test_id`, `run_id`, trigger class và expected result.
- [ ] Positive trigger là hành động vô hại, thực thi thành công với exit code ghi nhận.
- [ ] Negative control hợp lý và **không cùng condition** của rule đang test.
- [ ] Nếu exec bị RBAC reject, phân loại API prevention, không đòi kernel shell event.
- [ ] Nếu PSA dry-run reject privileged Pod, không thực thi Pod privileged thật.
- [ ] File test chỉ dùng fake data trong `emptyDir`, không mount host secrets.
- [ ] Network test chỉ gọi sink nội bộ, không gửi body/headers chứa secrets.
- [ ] Nếu image distroless thiếu shell, test dùng image lab phù hợp chứ không tăng quyền.
- [ ] Không dùng command-line arguments chứa real tokens vì log có thể ghi lại.
- [ ] Không lặp trigger vô hạn hoặc flood kernel/collector.

### 26.4. Cấu trúc alert và correlation

- [ ] L0 raw event có event type, timestamp, node và process/container IDs.
- [ ] L1 xác định đúng rule ID/version/condition và severity.
- [ ] Pod UID/namespace/container/image metadata đủ để triage hoặc ghi enrichment gap.
- [ ] L2 collector đã nhận và index event đúng test ID/scope.
- [ ] L3 alert routed tới đúng test channel/SOC owner; ack nếu mục tiêu yêu cầu.
- [ ] Positive test có alert khi expected; negative test không match **rule đó**.
- [ ] Timestamp/latency được tính đúng, không nhầm timezone.
- [ ] Có dedup logic để không tính retries thành nhiều detections.
- [ ] Raw event references và alert IDs đã được lưu vào evidence record.
- [ ] Có severity/false-positive assessment theo policy/owner, không chỉ match.

### 26.5. Reliability, coverage và noise

- [ ] Test trên các node pools/kernel/runtime classes thuộc scope.
- [ ] Agent unavailable, missing node coverage và event drops có alert riêng.
- [ ] Collector queue, retries, DLQ và SIEM parsing/index retention được monitor.
- [ ] Regression test chạy lại sau kernel/CRI/CNI/sensor/ruleset updates.
- [ ] Exceptions có owner, scope, expiry và negative controls.
- [ ] Không suppress toàn rule trên production chỉ để giảm số alerts.
- [ ] Không ghi PASS nếu L0/L1/L2/L3 evidence bị thiếu.
- [ ] Có quy trình INCONCLUSIVE/HOLD và follow-up owner/due date.
- [ ] Nếu auto-response có thể block/kill, đã test riêng ở sandbox và review tác động.
- [ ] Event từ ngoài lab không bị tự suppress/đánh nhãn fake.

### 26.6. Closeout và cải tiến

- [ ] Test Pods, containers, sink và temporary routes/rules đã được cleanup.
- [ ] Chỉ xóa tài nguyên đúng nhãn/ID thuộc lab, không xóa DaemonSet chung.
- [ ] Evidence đã được redacted, phân quyền và lưu theo retention.
- [ ] Test status là PASS, FAIL, INCONCLUSIVE, NOT TESTED hoặc SKIPPED — UNSAFE.
- [ ] Mọi gap có bug/issue ticket, owner, severity và deadline.
- [ ] Dashboard/detection coverage/canary schedule được cập nhật.
- [ ] Findings được đưa vào backlog rule tuning, agent deployment hoặc pipeline reliability.
- [ ] Kết quả không được dùng để tuyên bố “phát hiện mọi attack” ngoài scope đã test.

## 27. Tổng kết và bản đồ quyết định

**Mô phỏng hành vi nguy hiểm để kiểm chứng cảnh báo runtime** là một hoạt động validation phòng thủ, không phải diễn tập khai thác. Mục tiêu là tạo **dấu hiệu tương đương và vô hại** để thử được từng mắt xích của hệ thống giám sát mà không gây rủi ro cho host, container hoặc dữ liệu.

1. **Phân biệt bốn lớp:** L0 thu sự kiện; L1 rule phát hiện; L2 alert chuyển đến backend; L3 người/quy trình phản ứng. Không rút ngắn thành “Falco có alert”.
2. **Ưu tiên tín hiệu thấp rủi ro:** Shell in marker, fake file trong `emptyDir`, kết nối tới sink nội bộ, API audit và PSA dry-run là đủ cho nhiều bài kiểm chứng.
3. **Không nhầm prevention và detection:** RBAC/PSA/seccomp/CNI chặn hành động có thể làm process/packet không tồn tại; không thể bắt runtime event của thứ chưa xảy ra.
4. **Scope là bắt buộc:** Một Pod, một namespace, một node class và rule/version đã kiểm duyệt trước khi trigger; không chạy từ production context tùy tiện.
5. **Falco/Tetragon khác nhau về event model:** Falco rule dựa trên syscall conditions và output; Tetragon có process lifecycle/TracingPolicy; cả hai cần đúng kernel, agent, runtime và enrichment.
6. **Dùng test âm tính:** Kiểm `/bin/true` không match shell-only rule; benign file/sink không bị hiểu thành secret theft. Một rule luôn báo trên mọi lệnh không phải detector tốt.
7. **Quan sát metadata hoàn chỉnh:** Ghi Pod UID, container ID, node, image digest, process parent/argv (đã redact), timestamps và rule ID/version.
8. **Kiểm reliability:** Event drops, output buffers, collector queue, SIEM indexing và time sync có thể tạo blind spots ngay khi agent Ready.
9. **Tách alert và incident:** Rule match không tự chứng minh attacker. SOC cần policy context, false-positive tuning và escalation hợp lý.
10. **Regression liên tục:** Test lại sau nâng kernel/CRI/CNI, rule, image, sensor, collector và routing; ghi rõ mức độ coverage.
11. **Không ép PASS:** Thiếu sample/evidence/permissions thì FAIL/INCONCLUSIVE/NOT TESTED, không tăng quyền hoặc chạy exploit để “lấy log”.
12. **Dọn và giữ bằng chứng:** Cleanup đúng Pod/rule/sink lab, giữ audit đã redact và owner của mọi gap.

### 27.1. Cây quyết định để đánh giá một lần test

~~~text
Do we have explicit authorization and an isolated sandbox?
  NO -> DO NOT EXECUTE.

Is the benign trigger valid for the detector and rule?
  NO -> REDESIGN the test, do not escalate privileges.

Did the benign command really run?
  NO -> classify RBAC/PSA prevention or INCONCLUSIVE.

Did the sensor capture a raw event on that node? (L0)
  NO -> inspect node agent/driver/kernel/drops.

Did the intended rule match the right event? (L1)
  NO -> inspect condition/fields/metadata/exceptions.

Did the alert reach SIEM/test channel? (L2)
  NO -> inspect forwarder/queue/parse/dedup.

Did the on-call response path act as planned? (L3)
  NO -> inspect routing/severity/playbook/ack.

Did negative control remain non-matching for this rule?
  NO -> tune rule within approved scope.

Are evidence and cleanup complete?
  YES -> record scoped PASS with limitations.
  NO -> keep open as FAIL or INCONCLUSIVE.
~~~

**Điểm mấu chốt cho DEVSECOPS_CONTAINER_SECURITY:** Hãy hỏi **“Tín hiệu nào được tạo, trên Pod/node nào, sensor nào thật sự thấy, rule nào match, cảnh báo có đến đúng người, có báo sai hay rơi events, và chúng ta có thể lặp lại kết quả mà không cần exploit/secret thật không?”** thay vì chỉ hỏi **“Falco/EDR đã cài chưa?”**

## Tài liệu tham khảo chính thức

1. [Falco — Basic Elements of Falco Rules](https://falco.org/docs/rules/basic-elements/): cấu trúc rule, macros, lists, condition và output fields.
2. [Falco — Custom Ruleset](https://falco.org/docs/concepts/rules/custom-ruleset/): viết và tune rules có kiểm soát.
3. [Falco — Rules Examples](https://falco.org/docs/examples/): ví dụ shell-in-container, process/network behavior detection.
4. [Falco — Supported Fields for Conditions and Outputs](https://falco.org/docs/reference/rules/supported-fields/): `proc.*`, `evt.*`, `container.*` và Kubernetes enrichment fields.
5. [Falco — Daemon CLI Arguments](https://falco.org/docs/reference/daemon/cli-arguments/): `--validate`, versions và invocation của Falco.
6. [Falco — Output Channels](https://falco.org/docs/concepts/outputs/channels/): JSON/stdout và alert routing options.
7. [Falco — Overriding Rules](https://falco.org/docs/concepts/rules/overriding/): rule order, exception và override behavior.
8. [Falco — Dropped Events Troubleshooting](https://falco.org/docs/troubleshooting/dropping/): kernel-side drops, counter interpretation và monitoring.
9. [Tetragon — Process Lifecycle](https://tetragon.io/docs/use-cases/process-lifecycle/): process exec/exit observability và correlation.
10. [Tetragon — Execution Monitoring](https://tetragon.io/docs/getting-started/execution/): quan sát execution events trên Kubernetes.
11. [Tetragon — Process Execution](https://tetragon.io/docs/use-cases/process-lifecycle/process-execution/): process metadata, CLI và JSON events.
12. [Tetragon — TracingPolicy](https://tetragon.io/docs/concepts/tracing-policy/): hooks, selectors, policy loading và giới hạn.
13. [Tetragon — Events](https://tetragon.io/docs/concepts/events/): JSON/gRPC streams và thông tin container/Pod.
14. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): audit policy/backend, API event stages và giới hạn.
15. [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): `kubectl exec` và quyền debug.
16. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted controls.
17. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/audit/warn modes và policy version.
18. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ingress/egress enforcement phụ thuộc CNI.
19. [Kubernetes — Security Context for Pods and Containers](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): non-root, seccomp và privilege restrictions.
20. [Kubernetes — kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/): kiểm tra authorization trước lab.
21. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container isolation, runtime và operations security.
22. [MITRE ATT&CK — Containers](https://attack.mitre.org/matrices/enterprise/containers/): taxonomy high-level cho behavior/coverage mapping; không phải hướng dẫn chạy exploit trong bài.

> **Giới hạn phiên bản và thực hành:** Các schema/cú pháp Falco, Tetragon, CRDs, kernel/eBPF drivers, runtime/container metadata fields, Kubernetes API audit và NetworkPolicy semantics phụ thuộc phiên bản, plugin/provider và cấu hình cluster. Các ví dụ `registry.example.invalid`, digest, `rv-app`, namespace, file và sink là dữ liệu lab; **không chạy nguyên văn** khi chưa thay bằng artifacts đã duyệt. Falco/Tetragon Linux examples không tự áp dụng cho Windows. Mục tiêu của các lab là xác minh **một tín hiệu phòng thủ cụ thể** với evidence, không phải chứng minh đã ngăn/chặn mọi hành vi tấn công. **Không dùng exploit, credential thật, malware, host mount, đặc quyền cao hoặc kết nối public để “kiểm chứng” trên production.**
