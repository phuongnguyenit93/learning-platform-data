# Kiểm chứng độ bao phủ phát hiện cùng chi phí vận hành

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Bảo mật container xuyên suốt thiết kế image, build, phân phối, quét lỗ hổng, SBOM, registry, Linux privileges, secrets, Kubernetes/Pod Security, giám sát runtime và ứng phó sự cố.  
> **Chương:** Giám sát runtime.  
> **Đề bài:** Xây dựng phương pháp **đo và kiểm chứng độ bao phủ phát hiện**, hiệu quả cảnh báo và **chi phí vận hành** của hệ thống giám sát container/Kubernetes, thay vì chỉ dựa vào nhận định “đã cài agent nên an toàn”.  
> **Phạm vi:** Kubernetes Linux và các nguồn sự kiện liên quan; đề cập Windows, serverless, sandbox runtime, managed clusters và các cấu hình vendor-specific khi cần. Lab chỉ thực hiện trong namespace riêng `detection-lab` được cấp phép, dùng Pod không đặc quyền và dữ liệu tổng hợp. Không chạy exploit, đọc secret thật, scan trái phép, phá node hoặc làm nghẽn telemetry.

## 1. Tình huống mở đầu: 100% node có agent nhưng vẫn không thấy sự cố

Một nền tảng có 80 worker nodes. Dashboard hiển thị “runtime sensor healthy: 80/80”, Falco hoặc một eBPF-based detector khác đang hoạt động, SIEM có hàng triệu sự kiện/ngày. Khi nhóm ứng cứu diễn tập tình huống `kubectl exec` vào một Pod ứng dụng và chạy shell, không có cảnh báo nào đến người trực.

Kiểm tra sâu hơn cho thấy:

- Node agent thu được một số sự kiện tiến trình nhưng enrichment Pod UID/container ID trễ khi Pod tồn tại rất ngắn.
- Bộ luật mặc định đã vô hiệu rule về shell vì từng phát sinh quá nhiều false positives từ automation hợp lệ.
- Một số sự kiện bị drop lúc workload burst CPU; dashboard chỉ đếm node agent “Running”.
- Pipeline forwarder chuyển dữ liệu sang kho phân tích nhưng rule triage dựa vào namespace label thay vì workload identity thực.
- Audit log API server không được ingest, nên đội bảo mật không phân biệt `kubectl exec` với shell do ứng dụng tự khởi chạy.
- Alert tồn tại ở console nhưng không được route tới người trực; thời gian phát hiện hữu ích thực tế gần bằng không.
- Chi phí ingest dữ liệu tăng cao làm nhóm vận hành giảm retention mà không đo ảnh hưởng tới truy vết.

**Bài học:** Độ phủ *triển khai sensor* khác độ phủ *quan sát sự kiện*, *khả năng phát hiện hành vi*, *độ tin cậy của cảnh báo* và *khả năng hành động*. Hệ thống runtime monitoring phải được **kiểm chứng từ đầu đến cuối** và cân bằng với chi phí, độ trễ, nhiễu, quyền truy cập cùng rủi ro dữ liệu.

### 1.1. Câu hỏi cần trả lời

1. Sensor được cài ở bao nhiêu node, và số node đó đại diện cho bao nhiêu workload quan trọng?
2. Mỗi hành vi rủi ro có nguồn tín hiệu nào? Có nhìn thấy API request, process event và network action không?
3. Từ hành vi phát sinh tới alert đến on-call mất bao lâu?
4. Có bao nhiêu event bị drop, sampling hoặc mất metadata?
5. Bao nhiêu alerts là thật, bao nhiêu là noise và có bao nhiêu tình huống bị bỏ sót?
6. Khi cắt 30% logging cost, ta mất loại bằng chứng nào?
7. Agent đang có quyền gì trên node? Nó có thể trở thành đường tấn công mới không?
8. Khi sensor bị tắt, crash hoặc mất kết nối, ai nhận thông báo?
9. Làm sao kiểm thử một cách an toàn, lặp lại được ở các phiên bản Kubernetes/runtime khác nhau?
10. Cần điều kiện GO/HOLD nào trước khi tuyên bố giám sát production đạt yêu cầu?

## 2. Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt **sensor deployment coverage**, **event coverage**, **detection coverage**, **alert-delivery coverage** và **response coverage**.
- Xây dựng ma trận threat scenario → data source → detection logic → test → owner → evidence.
- Lựa chọn đúng nguồn Kubernetes audit, kubelet/CRI, Linux syscall/eBPF, container runtime, CNI/network và cloud identity.
- Giải thích điểm mù của event sampling, short-lived Pods, container ID mapping, host networking, privileged workloads, GPU/driver agents và sandbox environments.
- Thiết kế synthetic canary tests không cần exploit hoặc dữ liệu bí mật thật.
- Đo true positive, false positive, false negative, precision, recall và kiểm soát chất lượng ground truth.
- Theo dõi event loss, ingest latency, alert routing latency và sensor availability theo SLO.
- Phân tích chi phí CPU/memory/IO của node agents, network egress, ingest, index, retention và alert triage.
- Thiết kế data minimization, cardinality/aggregation, retention tiers và bảo vệ thông tin nhạy cảm.
- Tối ưu quy tắc phát hiện bằng allowlist có phạm vi, suppressions có hạn và tests chống regression.
- Xác định quyền cần thiết của eBPF/sensor DaemonSets mà không cấp rộng cho application Pods.
- Xây dựng audit-ready evidence pack, dashboard, checklist, runbook và quyết định GO/HOLD/ROLLBACK.
- Hiểu tại sao telemetry không thể thay prevention từ image trust, PSS, RBAC, secrets, admission và network controls.

## 3. Định nghĩa độ bao phủ: năm lớp phải đo riêng

| Lớp | Câu hỏi đo lường | Ví dụ bằng chứng |
|---|---|---|
| **Triển khai cảm biến (sensor presence)** | Agent có chạy trên các nodes/OS/runtime nằm trong scope không? | DaemonSet desired/ready, inventory node coverage |
| **Quan sát sự kiện (visibility)** | Hành vi thực tế có sinh event đến collector không? | Unique test ID xuất hiện tại nguồn và event sink |
| **Phát hiện (detection)** | Logic có nhận diện event thành finding đúng ngữ cảnh không? | Rule ID, match evidence, ground-truth label |
| **Chuyển cảnh báo (delivery)** | Finding có đến queue/SIEM/on-call đúng deadline không? | Event timestamps, destination ack |
| **Xử lý (response)** | Người/hệ thống có phân loại, điều tra, containment theo runbook không? | Case ID, acknowledgement, action result |

Một node agent `Ready` chỉ là dấu hiệu cho **lớp đầu**. Không nên hiển thị “100% detection coverage” khi chỉ có `DaemonSet ready == desired`.

### 3.1. Định nghĩa toán học cho tỷ lệ theo mẫu kiểm

Với tập kiểm thử có mục tiêu rõ:

\[
\text{Detection recall} = \frac{TP}{TP + FN}
\]

Trong đó TP là các tình huống dương tính được phát hiện đúng, FN là các tình huống dương tính không được phát hiện. Điều kiện: định nghĩa scenario, số lần thử, thời gian chờ và tiêu chí match phải cố định.

### 3.2. Độ bao phủ theo tài sản

Ví dụ `protected_nodes / in_scope_nodes` không phản ánh Pods chạy trên node exempt khỏi DaemonSet hoặc workloads chỉ tồn tại vài giây. Bổ sung tỷ lệ `in_scope_workloads_with_verified_signal / in_scope_workloads_tested` và các đặc thù serverless/Windows nếu có.

### 3.3. Độ bao phủ theo hành vi không phải theo số rule

Có 500 rules không đồng nghĩa phát hiện 500 đường tấn công. Nhiều rules có thể cùng nhìn một syscall; một hành vi quan trọng có thể không có nguồn dữ liệu. Đo theo **kịch bản rủi ro có ưu tiên**, không dựa rule count.

### 3.4. Không che các khoảng không biết

Một tổ hợp “Windows nodes + Linux eBPF-only sensor” là **NOT COVERED** hoặc **NOT APPLICABLE** cho signal cụ thể; không được tính là PASS. Mẫu thử chưa chạy là **NOT TESTED**, không phải true negative.

## 4. Threat model và phạm vi quan sát

Trước khi triển khai detector, chọn đối tượng và kịch bản phù hợp với container security:

| Tài sản | Hành vi rủi ro ưu tiên | Nguồn tín hiệu cần kiểm |
|---|---|---|
| Application container | Bất thường process tree, shell được spawn | Process exec, container metadata |
| Kubernetes API | `pods/exec`, `pods/attach`, ephemeral debug, Pod mutation | Kubernetes audit, RBAC/admission events |
| Runtime boundary | HostPath/privileged runtime access, CRI socket use | PodSpec/admission + process/file access |
| Secrets | Đọc nhầm projected token, cloud credentials | Metadata/authorized audit, file/open signals có privacy controls |
| Container filesystem | Ghi binary vào đường thực thi, chỉnh cấu hình quan trọng | File mutation signals/approved baseline |
| Network egress | Kết nối bất thường tới endpoint/port | CNI/flow/DNS/connection telemetry |
| Image provenance | Chạy image không được duyệt | Admission, registry, Pod imageID/digest |
| Privileged system agents | Driver/DaemonSet bất ngờ thay đổi | Kubernetes audit, GitOps drift, node/process |
| Node integrity | Agent bị tắt, kernel module thay, process host bất thường | Node security/health + out-of-band audit |
| Incident response | Bằng chứng bị mất sau Pod deletion | Durable event pipeline, timestamps/retention |

### 4.1. Luồng phòng thủ nhiều lớp

Runtime detection cần **bổ sung** các controls phòng ngừa: image signing/SBOM/scan, no-root/seccomp/capabilities, Pod Security Admission, RBAC, NetworkPolicy, secrets/workload identity, node hardening và registry authorization. Không biện hộ việc cấp privileged cho ứng dụng vì “đã có runtime monitoring”.

### 4.2. Kịch bản nào cần phát hiện sớm?

Ưu tiên theo khả năng xảy ra, dữ liệu/privileges bị tác động, độ khó phát hiện và khả năng hành động. `kubectl exec` vào Pod chứa production secrets có thể đáng review cao; cùng hành vi ở namespace playground có thể là kỳ vọng. Context quyết định severity, không chỉ tên syscall.

### 4.3. Không chọn kịch bản phá hoại để làm lab

Không thử kernel escape, cryptomining, lateral movement, reverse shell tới Internet, đọc real secrets, tấn công service, làm đầy disk hoặc gây pressure trên node production. Sử dụng **synthetic, harmless events** tương đương đặc trưng mà rule cần quan sát.

## 5. Kiến trúc dữ liệu: từ hành vi tới phản ứng

```mermaid
flowchart LR
    Workload["Pod/Host activity"]
    API["Kubernetes API audit"]
    Sensor["Node eBPF/syscall sensor"]
    Network["CNI/flow/DNS"]
    Enrich["Identity enrichment: Pod UID, image digest, node"]
    Bus["Buffer/forwarder"]
    Detect["Rules/correlation"]
    Sink["SIEM/alert queue"]
    OnCall["On-call triage/runbook"]
    Workload --> Sensor --> Enrich
    Workload --> Network --> Enrich
    API --> Enrich
    Enrich --> Bus --> Detect --> Sink --> OnCall
    Enrich --> Storage["Evidence storage + retention"]
```

### 5.1. Nguồn, chuyển tiếp và xử lý là những điểm có thể mất dữ liệu

Một sự kiện có thể bị drop ở kernel ring buffer, agent queue, exporter, network, message broker, SIEM ingest, parser hoặc rule evaluation. Event sink “healthy” không chứng minh toàn đường đi không mất sự kiện.

### 5.2. Enrichment có thể đến muộn

Container có thể kết thúc trước khi cache metadata nhận được Pod UID/namespace/image digest; event lúc đó chỉ có process/container ID, gây khó correlation. Thiết kế graceful handling cho unknown identity thay vì auto-bỏ mọi event không có namespace.

### 5.3. Event time khác ingest time

- **Event time:** thời điểm hành vi xảy ra ở node.
- **Receive/ingest time:** collector hoặc SIEM nhận.
- **Alert time:** rule phát finding.
- **Acknowledgement time:** người trực nhận/ack.

Cần đồng bộ đồng hồ, mô tả clock skew và đo latency end-to-end theo timestamp đáng tin. Một event đến 15 phút muộn vẫn có giá trị forensic nhưng không đáp ứng near-real-time SLO.

### 5.4. Không lưu dữ liệu thô vô hạn

Sự kiện có thể chứa command arguments, environment, process paths, Pod labels, DNS names hoặc file names nhạy cảm. Áp dụng **thu thập tối thiểu, redaction, mã hóa, RBAC, phân tầng retention và xóa theo chính sách**.

## 6. Nguồn tín hiệu nào nhìn thấy điều gì?

| Nguồn | Điểm mạnh | Điểm mù / lưu ý |
|---|---|---|
| Kubernetes API audit | Ai gọi API/subresource nào, response, user/SA | Không thấy syscall nội bộ container nếu không đi API |
| Linux syscall/eBPF sensor | Process exec, file/network/system calls trong phạm vi hỗ trợ | Phụ thuộc kernel, privileges, hook/program coverage, event loss |
| Container runtime/CRI events | Lifecycle, image/container IDs và trạng thái | Không thay process-level telemetry |
| Kubelet logs/events | Pod lifecycle, sandbox, health/registration | Không là nguồn đầy đủ mọi user-space action |
| CNI/network flow | Kết nối, IP/port/identity theo khả năng plugin | Encryption, DNS over HTTPS, NAT, hostNetwork, sampling làm giảm ngữ cảnh |
| DNS telemetry | Domain resolutions | Không chứng minh process đã truyền dữ liệu; cache/DoH có thể bypass |
| Application logs/traces | Business context, auth failures | App compromise có thể sửa/giấu logs; thiếu host events |
| Admission/GitOps/registry | Image trust, PodSpec quyền cao, source changes | Không thấy shell runtime tự phát |
| Cloud IAM/Object audit | Ai lấy model, bucket/secret/cloud APIs | Không chứng minh process/Pod origin nếu identity chia sẻ |
| GPU/node device telemetry | Health/utilization/driver errors | Không chứng minh data exfiltration/VRAM isolation |

### 6.1. Ví dụ `kubectl exec`

- API audit có thể thấy request đến `pods/exec`, actor, namespace/Pod theo audit policy.
- Node process sensor có thể nhìn thấy process shell được tạo trong container, nếu lệnh thực sự spawn shell và sensor được hỗ trợ.
- App logs có thể không ghi việc shell được khởi tạo.
- Không suy từ **một** nguồn rằng đã biết đầy đủ ai làm gì và dữ liệu nào đã đọc.

### 6.2. Sự kiện process không phải luôn là tấn công

Shell có thể do startup scripts, liveness probes (exec probes), sidecar, automation hoặc incident response hợp lệ. Rule cần context: container image, namespace, user identity, executable path, parent process, Pod annotations/labels được xác thực, ticket/change window.

## 7. Xác định ground truth để tránh “tự đo bằng alert mình sinh ra”

Một kiểm thử detection cần bộ mô tả độc lập với detector.

### 7.1. Test record tối thiểu

```yaml
# TEST FIXTURE DATA — không phải Kubernetes resource.
test_id: rt-exec-001
environment: detection-lab
scenario: harmless_shell_exec_in_test_container
target:
  namespace: detection-lab
  pod_label: "security-test=runtime-canary"
action:
  type: kubectl_exec_shell
  expected_exit: 0
expected_telemetry:
  - api_audit_pods_exec
  - runtime_process_exec
expected_detection:
  rule_family: unexpected_container_shell
  severity: low_in_lab
deadline_seconds: 90
negative_controls:
  - read_only_pod_get
  - pod_log_read_without_exec
owner: security-detection-team
```

### 7.2. Không ép tất cả sensor có cùng expected signals

Nếu cluster audit disabled hoặc policy cố ý không log request bodies, expected fields phải phản ánh thực tế. Nếu process sensor chỉ chạy Linux, Windows test phải được phân loại riêng. **Expected coverage** là một cam kết theo kiến trúc, không phải danh sách ước ao.

### 7.3. Correlation ID đáng tin

Sử dụng `test_id` trong lab records, labels/annotations và điều phối timestamps. Không đặt correlation ID trong sensitive command arguments cho production hoặc buộc detector đọc raw secrets. Nếu runtime event không chứa test_id, correlation dựa Pod UID, thời gian, executable và nguồn audit, với giới hạn độ chắc chắn rõ ràng.

### 7.4. Cần negative controls

Chạy `kubectl get pod` hoặc một process expected/baseline để chứng minh rule không cảnh báo mọi hoạt động như nhau. Nếu chỉ test positives, có thể đạt recall cao bằng cách báo động cho mọi syscall — vô dụng về vận hành.

## 8. Ma trận coverage theo kịch bản và lớp chứng cứ

| Scenario an toàn để test | Audit API | Process/file/network | Rule | Hành động cuối |
|---|---|---|---|---|
| Authorized `kubectl exec` shell trong lab | `pods/exec` nếu thu audit | Process spawn nếu sensor hỗ trợ | Unexpected shell context | Finding đến sink |
| Đọc Pod metadata `kubectl get` | Request read tùy audit policy | Không nhất thiết process trong Pod | Negative control | Không phát alert shell |
| Synthetic write `/tmp/rt-canary.txt` | Không nếu chỉ process nội bộ | File write/exec tùy sensor | Test-only file rule | Event ghi đúng Pod UID |
| Tạo Pod YAML `privileged: true` bằng server dry-run | Admission/audit theo config | Không có process runtime | Admission violation | Denial evidence, không ép runtime alert |
| Test Pod tạo egress tới endpoint nội bộ được duyệt | Không phải API action | Connection/DNS theo CNI | Egress rule scoped lab | Alert/flow nếu configured |
| Image digest không nằm allowlist trong admission test | Admission decision | Không chạy container | Supply-chain gate | Deny; không coi là runtime detection |
| Thay đổi DevicePlugin/DaemonSet manifest giả lập | CI/static diff | Không phát host runtime thật | Protected-change policy | Preventive review finding |
| Node sensor stopped trong canary lab theo mô phỏng | Telemetry heartbeat | Thiếu activity | Health rule | Sensor-gap alert |

### 8.1. Bảng phải phân biệt `PRESENT`, `EXPECTED` và `VERIFIED`

Một dòng không nên ghi “Covered” nếu mới có rule specification mà chưa chạy canary end-to-end. Ghi test version, node/OS/runtime, policy ID, timestamps, route và người duyệt.

### 8.2. Không dùng "expected" để báo cáo cho kiểm toán

`Expected: yes` là thiết kế; `Verified: yes` đòi evidence từ lần chạy test có thời gian, source metadata và rule outcome. Kết quả cũ có thể mất hiệu lực sau agent/kernel/runtime update.

## 9. MITRE ATT&CK và coverage mapping: bản đồ, không phải chứng nhận

Có thể dùng các kỹ thuật MITRE ATT&CK for Containers/Enterprise làm cách đặt tên hành vi: execution, persistence, privilege escalation, defense evasion, credential access, discovery, lateral movement và exfiltration. Nhưng việc gắn rule vào kỹ thuật không đồng nghĩa đã phát hiện được kỹ thuật đó trong cluster.

### 9.1. Nêu rõ điều gì được kiểm

- Technique/sub-technique ID khi có.
- Dạng hành vi cụ thể và preconditions.
- Sensor/data source cần thiết.
- Rule logic/test ID có thể tái lập.
- Platform/version đã verified.
- Dương tính, âm tính, giới hạn attribution và response.
- Residual risks (ví dụ sự kiện thiếu network flow, app layer encrypted traffic).

### 9.2. Không đánh đồng một technique với một test

Ví dụ nhóm kỹ thuật `Execution` có nhiều đường: `kubectl exec`, init script, cron, runtime shell, code injection. Một test `kubectl exec` PASS không chứng minh mọi execution technique đều được quan sát.

### 9.3. Prioritization

Ưu tiên các hành vi gần tài sản quan trọng (sensitive secrets, production control-plane, privileged DaemonSets, unauthorized egress), không chạy mọi ATT&CK emulation trên production. Chỉ dùng test an toàn có approval và tương ứng với runbooks đang có.

## 10. Runtime sensors: hiểu phạm vi Linux eBPF, syscall và kernel

Falco, Tetragon, Tracee và các công cụ khác có thể dựa eBPF, kernel modules, audit hoặc tích hợp runtime tùy phiên bản. Tên sản phẩm không quyết định event coverage; cần xem **cơ chế quan sát thực được bật**.

### 10.1. Các event classes điển hình

- Process start/exec/exit, PID/PPID/container identity.
- File open/write/rename/unlink theo filter/hook hỗ trợ.
- Socket/connect/bind/DNS/flow theo sensor/network integration.
- Linux privilege changes, capabilities và một số syscall nhạy cảm.
- Container lifecycle/kubelet identities và mapping namespace.
- Kernel-level health/lost events và sensor errors.

### 10.2. Không thể bắt mọi hành vi

eBPF hook coverage phụ thuộc kernel version, permissions, BTF/features, event filters, load behavior và verifier/security restrictions. Một syscall event có thể có mà không biết business meaning; encrypted traffic có thể che payload. User-space application có thể dùng nhiều đường thực thi khác nhau khiến rule dựa path/name dễ bỏ sót.

### 10.3. Runtime khác nhau, visibility khác nhau

- Linux worker node thông thường: có thể dùng host-level eBPF sensor nếu được cấp quyền.
- Windows container: không áp Linux eBPF driver; cần Windows-specific telemetry.
- Sandbox runtime như gVisor/Kata: process/kernel visibility từ host có thể khác do VM/user-space kernel boundary.
- Managed serverless Kubernetes/virtual nodes: có thể không chạy DaemonSet có quyền host; phải dùng audit, platform-native logs hoặc workload-level sensors.
- Privileged hostNetwork workloads: metadata và network identity có thể không giống ordinary Pods.

### 10.4. Sensor health không chỉ là `Running`

Kiểm agent version, uptime, attach errors, driver load state, event loss, queue utilization, live event sample, rule set version, config checksum và liveness/forwarder status. Nếu sensor crash/restart do OOM, Pod status hồi phục nhưng có thể đã mất khoảng dữ liệu.

### 10.5. Sensor cũng làm tăng attack surface

Host-level eBPF agent có thể cần capabilities/host mounts/namespace visibility. Cần platform-owned namespace, signed image, least privilege theo implementation, RBAC, seccomp/AppArmor/SELinux phù hợp và rollout canary. Không cấp agent privileges cho ứng dụng tenant vì muốn bật telemetry.
## 11. Kubernetes audit: xác nhận hoạt động API thay vì đoán từ syscall

Kubernetes API audit ghi các request/response metadata theo audit policy, backend và stage được cấu hình. Đây là nguồn quan trọng để xác định **ai yêu cầu** `pods/exec`, `pods/attach`, `pods/portforward`, sửa Pod template, thêm ephemeral container, thay RoleBinding hoặc patch namespace policy.

### 11.1. Audit event có thể giúp liên kết

- API verb và resource/subresource, ví dụ `create` trên `pods/exec` theo semantics/version.
- User, groups, impersonation information nếu được ghi và được phép.
- Namespace, Pod/object name, request URI và response status.
- Source IP/user agent và timestamp (có giới hạn về proxy/NAT/forwarding).
- Audit ID/stage để deduplicate nhiều records của một request.

### 11.2. Audit level ảnh hưởng cả nội dung lẫn chi phí

- `None`: không ghi request tương ứng.
- `Metadata`: metadata không gồm đầy đủ body.
- `Request` hoặc `RequestResponse`: có thể ghi request/response body theo API stage/semantics, tăng chi phí và rủi ro dữ liệu nhạy cảm.

Không bật ghi full request/response cho mọi tài nguyên chỉ vì muốn tăng coverage: Kubernetes Secrets, token-bearing resources hoặc thông tin người dùng có thể bị thu thập vượt nhu cầu. Bắt đầu từ audit policy tối thiểu và có quản trị riêng.

### 11.3. API audit khác terminal session recording

Audit cho thấy action gọi exec/attach, **không tự lưu lại mọi lệnh đã gõ trong phiên terminal**. Muốn có session recording cần cơ chế khác có đánh giá privacy/authorization. Runtime process sensor có thể ghi một số exec/process creation, nhưng cũng không khôi phục được mọi nội dung tương tác shell.

### 11.4. Kiểm chứng

Trong lab được duyệt, tạo Pod ít quyền, chạy `kubectl exec` harmless. Kiểm audit backend có request phù hợp và phân biệt đúng actor. Nếu API audit không sẵn có (managed control plane), ghi coverage gap và dùng nguồn platform-supported thay vì tự tuyên bố có API attribution.

### 11.5. Không cố dùng Kubernetes Events làm audit log

Kubernetes Events dùng vận hành và có thể được tổng hợp, rate-limit/expire; không phải kho bất biến đầy đủ của mọi API request. Muốn forensics, cần audit backend có retention và integrity phù hợp.

## 12. Kiểm chứng `exec`, `attach`, debug và truy cập quản trị

Những hành động này có thể phục vụ vận hành hợp lệ nhưng là đường truy cập có rủi ro khi Pod giữ credentials hoặc dữ liệu nhạy cảm.

### 12.1. Ma trận cần kiểm

| Hành động | Nguồn tín hiệu | Điểm hạn chế |
|---|---|---|
| `kubectl exec -- sh -c ...` | API audit + process exec sensor | Interactive shell built-ins không tạo process mới cho mỗi lệnh |
| `kubectl attach` | API audit attach; process sensor không nhất thiết thấy process mới | Không nhầm không có shell event với audit failure |
| `kubectl debug` thêm ephemeral container | API audit `pods/ephemeralcontainers` + container lifecycle/process | Metadata/permission khác theo Kubernetes version |
| `kubectl port-forward` | API audit `pods/portforward` + connection telemetry | Session nội dung không được API audit ghi hết |
| `kubectl cp` | Có thể dựa exec/tar theo cách triển khai | Không giả định luôn có một event “copy” riêng |
| Truy cập kubelet/CRI socket qua host | Host process/file/socket telemetry | Có thể bypass API audit nếu không gọi API server |

### 12.2. Quyền RBAC là lớp phòng ngừa

`pods/exec`, `pods/attach`, `pods/portforward`, `pods/ephemeralcontainers` có quyền subresource riêng theo API verbs. Bảo vệ bằng RBAC, JIT/break-glass và audit; runtime detection không thay quyền truy cập.

### 12.3. Canaries không nên là reverse shell

Một harmless `sh -c 'printf test'` đủ kiểm rằng process shell được quan sát, nếu sensor/rule có mục tiêu đó. Không cần cài netcat, kết nối attacker server, in env/Secret hoặc mở listening socket trên host.

### 12.4. Context giảm nhiễu

Kubernetes probes, release automation, debug sessions được duyệt và SRE runbooks có thể thường xuyên exec. Hãy thêm fields như namespace, Pod UID, actor, CI identity, window và approval. Không allowlist `/bin/sh` toàn cluster chỉ vì một Helm hook hợp lệ sử dụng shell.

## 13. File activity, Linux privilege và runtime socket signals

### 13.1. Những sự kiện có thể hữu ích

- Tạo executable bất thường tại writable volume, sau đó spawn process.
- Truy cập tài nguyên nhạy cảm trong container như mounted ServiceAccount tokens, nếu sensor có quyền và policy privacy phù hợp.
- Truy cập Docker/containerd/CRI socket từ process không được phê duyệt.
- Chạy lệnh thay đổi capabilities, namespaces, kernel module hoặc filesystem host theo nguồn hỗ trợ.
- Process trong app Pod thực thi tool quản trị không có trong manifest đã duyệt.

### 13.2. Không tự động thu toàn bộ file reads

File-open telemetry đầy đủ trên node nhiều Pods có thể cực lớn và ghi lại path chứa tên khách hàng, model artifacts hoặc secrets. Thực hiện prefix scoping, event class sampling có kiểm chứng và redaction trước khi ingest. Với token/Secret access, ưu tiên sự kiện metadata và policy violation thay vì lưu nội dung file.

### 13.3. Thử nghiệm file-write an toàn

Dùng `emptyDir` trong một Pod lab, tạo file `/tmp/rt-canary.txt` chứa marker không nhạy cảm, rồi xóa trong cùng Pod. Cần biết **file-write rule có được bật không**; không đòi mọi runtime sensor phải phát alert với một file `/tmp` hợp lệ.

### 13.4. Tránh giả lập leo quyền

Để kiểm policy cho privileged host mounts hoặc capabilities, dùng **server-side dry-run và policy-as-code negative tests** với manifest vi phạm, không tạo container thực có quyền node. Detectability của hành vi có thật và preventive admission coverage là hai kết quả phải tách.

## 14. Network, DNS và egress detection: điều gì quan sát được?

### 14.1. Các lớp telemetry

- Connection/socket events từ process/node sensor.
- CNI/eBPF flow logs liên kết nguồn/destination/service identity.
- DNS queries/answers ở resolver hoặc plugin; có thể không thấy DoH/DoT.
- L7/application logs nếu được instrument và authorized.
- Cloud flow logs/VPC egress ở network boundary.

### 14.2. Không coi DNS query là exfiltration

DNS resolution có thể là hành vi hợp lệ. Kết nối thành công có thể vẫn không truyền dữ liệu nhạy cảm. Ngược lại, encrypted traffic có thể làm payload vô hình với network monitor. Cần correlation với workload identity, destination allowlist, data access và traffic volume/behavior.

### 14.3. Safe canary

Chỉ tạo network request tới **endpoint lab do tổ chức vận hành và cho phép**, không tới địa chỉ Internet lạ hoặc endpoint attacker. Nếu lab không có endpoint này, dùng fixture log/flow sample được tạo offline thay vì kết nối thật.

### 14.4. NetworkPolicy và runtime alert

NetworkPolicy/egress allowlists là phòng ngừa; telemetry giúp phát hiện attempts và gaps. Một connection bị deny có thể không hiện như connection established, nhưng vẫn có thể có deny event ở CNI nếu plugin/logging bật. Ghi rõ rule nhằm thấy **attempt** hay **successful flow**.

### 14.5. HostNetwork và NAT gây nhầm attribution

HostNetwork Pods hoặc node agents có thể dùng node IP; NAT/proxy, sidecar và service mesh đổi source/destination. Không suy PID/container identity chỉ từ IP. Cần Pod UID, cgroup/network namespace metadata, flow identity hoặc mTLS identity theo khả năng nền tảng.

## 15. Short-lived Pods và ephemeral workloads: điểm mù thời gian

Một Job có thể start và kết thúc trong vài giây; node agent khởi động chậm, enrichment cache delay hoặc forwarder backlog khiến sự kiện đến sau khi Pod metadata bị xóa.

### 15.1. Một trường hợp thường gặp

1. CronJob tạo Pod với image mới.
2. Process trong Pod exec 2 lần và exit.
3. Pod bị TTL controller xóa.
4. Event được flush từ node sensor sau 20 giây.
5. Collector tra Pod name nhưng object đã không còn.
6. Rule lọc “namespace=unknown” khiến test bị bỏ sót.

### 15.2. Biện pháp

- Enrichment tại nguồn càng sớm càng tốt: container ID, cgroup, Pod UID, namespace, node identity.
- TTL/cache của metadata đủ cho workload churn nhưng không tăng vô hạn.
- Buffer/queue bền vững và metric backlog.
- Test canary Jobs ngắn hạn với test ID riêng trong sandbox.
- Không drop events chỉ vì enrichment thất bại; route với quality label.
- Deduplication theo event ID/Pod UID, không chỉ Pod name (có thể tái sử dụng).

### 15.3. Không nhầm Pod label với danh tính bất biến

Pod name/labels có thể thay đổi hoặc bị tái sử dụng. Khi điều tra, dùng Pod UID và container ID, workload ownerRef/replica revision và image digest để phân biệt phiên bản.
## 16. Đo sự kiện bị mất: định nghĩa mẫu số trước khi tính tỷ lệ

**Event loss** có nhiều tầng: kernel capture drop; deliberate filtering/sampling; agent queue overflow; forwarder/network delivery failure; broker backlog; parser/schema errors; rule evaluation timeout; alert delivery loss. Cần phân biệt **filtered** (bỏ có chủ đích) và **dropped** (mất ngoài ý định).

### 16.1. Mô hình bộ đếm theo pipeline

```text
sensor_captured_total     = events accepted by capture pipeline
sensor_dropped_total      = events lost due to capture/queue limits
sensor_filtered_total     = intentionally excluded by rule/config
forwarder_sent_total      = events transmitted to downstream
sink_ingested_total       = events accepted into sink
parser_rejected_total     = invalid/unparseable events
```

**Các tên trên chỉ minh họa**, không phải metrics mặc định Falco/Tetragon. Dùng metric names và counter semantics thực của agent sau khi kiểm documentation/config. Với một stage có counters đáng tin, tính:

\[
\text{Capture drop ratio} = \frac{\text{Dropped}}{\text{Captured} + \text{Dropped}}
\]

Trong cửa sổ lab nếu capture accepted 9.800 và drop 200, tỷ lệ mất là `200/10000 = 2%`. Không cộng thẳng tỷ lệ mất giữa các stages vì retry, duplicate, sampling và counter reset làm đổi mẫu số.

### 16.2. Không có counter dropped ≠ không mất event

Nếu không có metric, trạng thái phải là **UNKNOWN**; dùng synthetic canaries có số lượng/ID được kiểm để so sự kiện phát ra, sensor nhận, sink lưu và alert đến. Một số dropped events xảy ra trước instrumentation có thể không được đo.

### 16.3. Bảo vệ hệ thống khi load-test

Không tạo process storm, network flood hoặc disk exhaustion ở production để thử sensor. Dùng staging với rate-limited events, node resources cap, stop conditions và approval. Ghi target load tương ứng peak workload thật.

## 17. Độ trễ: từ hành vi tới cảnh báo có thể xử lý

```text
t0 event occurs at node
t1 sensor captures/enriches
t2 collector/queue ingests
t3 rule engine produces finding
t4 SIEM/on-call destination receives
t5 analyst acknowledges
t6 response action is verified
```

### 17.1. Các thành phần latency

- `t1−t0` capture/enrichment.
- `t2−t1` buffering/transport.
- `t3−t2` detection/correlation.
- `t4−t3` alert routing.
- `t5−t4` on-call acknowledgement.
- `t6−t0` incident response end-to-end, nếu có.

Ghi thời điểm bằng UTC, kiểm NTP/clock skew; thời gian đo giữa hai máy khác nhau có thể âm nếu clock lệch. Thử p50/p95/p99 trong peak traffic, không chỉ average.

### 17.2. Ví dụ SLO minh họa

Tùy threat model, nhóm có thể đặt `p95 t4−t0 ≤ 60 giây` cho synthetic critical alerts và độ trễ ack riêng. Đây là mục tiêu nội bộ, không phải tiêu chuẩn có hiệu lực cho mọi tổ chức; phải có owner, test frequency, alert khi violation và error budget.

### 17.3. Không đánh đồng detection với triage

Alert tới SIEM trong 5 giây nhưng không có người trực/route vẫn không đạt mục tiêu phản ứng. Theo dõi delivery success, page acknowledgement, case creation và containment proof riêng.
## 18. Precision, recall, false positives và false negatives

Với ground truth được thiết kế độc lập:

| | Thực tế có hành vi mục tiêu | Thực tế không có |
|---|---|---|
| Detector báo | **TP**: true positive | **FP**: false positive |
| Detector không báo | **FN**: false negative | **TN**: true negative |

\[
\text{Precision} = \frac{TP}{TP+FP}, \quad \text{Recall} = \frac{TP}{TP+FN}
\]

\[
\text{False-positive rate} = \frac{FP}{FP+TN}
\]

### 18.1. Ví dụ có gán nhãn

Trong 200 lượt lab có nhãn trước: 20 lượt phải báo, 180 lượt không nên báo. Detector sinh 16 TP, 4 FN, 12 FP và 168 TN.

- Precision = `16/(16+12) = 57,1%`.
- Recall = `16/(16+4) = 80%`.
- False positive rate = `12/(12+168) = 6,7%`.

Đây là số đo **trên tập test cụ thể**, không tự suy ra tỷ lệ trên toàn production hoặc mọi kỹ thuật.

### 18.2. Ground truth phải độc lập

Định nghĩa test action, expected labels và deadline trước khi chạy. Nếu chỉ dùng các alerts do rule sinh ra rồi cho analyst đánh nhãn, sẽ không thấy các FN. Kết hợp controlled canaries, negative samples và dữ liệu độc lập phù hợp privacy.

### 18.3. Recall production khó đo trực tiếp

Các hành vi không phát hiện thường không có nhãn. Dùng canaries, purple-team được duyệt, incident postmortems và independent forensic sources để ước lượng; ghi sampling bias/unknowns.

### 18.4. Trade-off theo mức độ

Rule critical cần recall cao nhưng vẫn phải giữ noise có giới hạn. Rule precision thấp không nên tạo tự động containment phá production. Có thể phân tầng severity, bổ sung correlation và human review.

## 19. Kiểm thử có chất lượng: positive, negative, load, recovery

### 19.1. Positive

Trigger harmless shell trong Pod lab và xác minh event/alert từ nguồn kỳ vọng. Ghi Pod UID, node, image digest, rule version, thời điểm và test result.

### 19.2. Negative

Chạy `kubectl get pod` hoặc một hành vi baseline không tạo shell, kiểm rule shell không báo sai. Với file rules, dùng marker trong `emptyDir` thay vì file hệ thống.

### 19.3. Cross-platform

Kiểm kernel/distro, containerd/CRI-O, CNI, Pod lifetime, Linux/Windows, sandbox runtimes, GPU nodes, x86_64/arm64 và managed/serverless. Không tuyên bố 100% coverage khi một loại node không hỗ trợ sensor.

### 19.4. Load có kiểm soát

Dùng synthetic generator có tốc độ giới hạn ở staging; đo drop/queue/CPU/memory và stop conditions. Không làm nghẽn production SIEM để thử.

### 19.5. Recovery

Mô phỏng forwarder disconnect hoặc sink slow **chỉ trong lab cô lập**, đo backlog/retry/loss và health alert. Không tắt toàn bộ production node agents.

## 20. Điều chỉnh luật phát hiện: giảm noise không tạo blind spot

### 20.1. Lọc theo context, không disable toàn cục

Khi shell-in-container rule gây false positives do build tools, init scripts và authorized debugging:

- Loại trừ **đúng image digest** và identity đã review, không chỉ mutable tag.
- Hạn namespace + ServiceAccount + controller UID/owner nếu được xác thực.
- Xem parent process, path, Pod securityContext và expected baseline.
- Dùng JIT/change window có thời hạn cho debug hợp lệ.
- Giữ severity cao cho shell ở Pod chứa production secrets.
- Chạy lại positive và negative tests sau mỗi thay đổi.

### 20.2. Wildcard allowlist gây mất coverage

`namespace=*` hoặc `image.repository=trusted-repo` có thể bỏ sót image độc hại được push vào repo. Dùng identities/digests, owner review và expiry.

### 20.3. Suppression khác detection

Suppress page nhưng giữ event/finding có thể giảm noise và vẫn hỗ trợ forensic. Nếu xóa event tại sensor, không thể truy vết lại. Mọi suppressions cần owner, lý do, thời gian hết hiệu lực và negative regression tests.

### 20.4. Không che lỗi bằng đổi severity

Hạ critical → info làm giảm on-call volume nhưng không giảm rủi ro. Đánh giá coverage, context và ảnh hưởng response trước khi thay.

### 20.5. Rule-as-code

Lưu rule ID, version, change ticket, test fixtures, owner và rollback trong protected repository. Kiểm positive/negative bằng synthetic fixtures, triển khai canary trước toàn fleet.
## 21. Tổng chi phí sở hữu của runtime monitoring gồm những gì?

Runtime monitoring không chỉ tiêu tốn phí mua phần mềm hoặc SIEM. Cần tính **node overhead**, **pipeline throughput**, **storage/query**, **on-call workload** và **chi phí rủi ro còn lại**.

| Nhóm chi phí | Đơn vị gợi ý | Nguồn chứng cứ |
|---|---|---|
| CPU agent/kernel programs | CPU-seconds, mCPU/node | Cgroup/container metrics, node pressure |
| RAM agent + caches | MiB/node, working set | Container memory/oom/restarts |
| Disk/IO | IOPS, bytes written, local buffer | Node/volume metrics |
| Network egress | GB/day, cross-zone GB | Telemetry forwarder/network billing |
| Event processing | Events/s, parsing/enrich CPU | Pipeline and broker telemetry |
| SIEM ingest | GB indexed/day, licensed events | Provider bill/ingest metrics |
| Retention | GiB × days, hot/warm/cold | Storage policies and invoice |
| Query/analytics | Query CPU/scan GB | SIEM/warehouse billing |
| Rule engineering | Engineer hours/month | Change records and work logs |
| Analyst triage | Alerts × handling time | Ticket system/case metrics |
| Incident response | Evidence retrieval and containment | Exercise/incident review |
| Data protection | Redaction, encryption, audit review | Compliance/operations |

### 21.1. Công thức lập ngân sách

Một mô hình ước lượng hàng tháng:

\[
C_{\text{total}} = C_{\text{agent}} + C_{\text{transport}} + C_{\text{ingest}} + C_{\text{storage}} + C_{\text{query}} + C_{\text{triage}} + C_{\text{engineering}} + C_{\text{governance}}
\]

Đây là danh mục kiểm chi phí, không phải bảng giá; tất cả các đơn giá phải lấy theo cloud/provider, capacity và contract thực tế. Tránh đếm đôi CPU node agent vào hóa đơn node compute rồi cộng lại một lần nữa nếu budget đã bao gồm.

### 21.2. Đừng tối ưu chỉ một thành phần

Giảm raw logs từ 4GB/ngày xuống 1GB có thể giảm bill nhưng làm analyst phải điều tra lâu hơn, hoặc đánh mất evidence quan trọng. Ngược lại, ingest toàn bộ syscall không lọc có thể phá budget và tạo noise. Quyết định cần **marginal detection value per marginal cost**.

### 21.3. Bảo mật cảm biến cũng có chi phí

Các agent cần privileged host access, upgrades và audit có thể làm tăng risk/maintenance. Không chấp nhận chi phí thấp bằng cách deploy agent unsigned hoặc dùng tài khoản cluster-admin chung.

## 22. Ví dụ lập ngân sách CPU, RAM và dung lượng ingest

> **Tất cả số sau là giả định cho phép tính**, không là đo đạc hay cam kết về Falco/Tetragon/Tracee, cloud hay bất kỳ cluster cụ thể.

### 22.1. Node-level overhead

80 nodes, mỗi node agent dùng trung bình 75mCPU và 150MiB resident memory.

- CPU tổng `80 × 0.075 = 6 vCPU` tương đương khi sử dụng ổn định.
- Memory tổng `80 × 150MiB = 12.000MiB ≈ 11,7GiB`.
- Nếu agent CPU p95 vào giờ peak là 230mCPU/node, capacity phải xem peak `80 × 0.230 = 18,4 vCPU`, không chỉ average.

CPU/RAM sử dụng không đồng nghĩa “bill thêm đúng số vCPU này” khi đã có headroom; chi phí cơ hội và tác động scheduler/node allocatable vẫn tồn tại.

### 22.2. Raw telemetry

Giả sử 2 triệu events/ngày, mỗi event trung bình 1,1KiB sau JSON serialization:

\[
2{,}000{,}000 \times 1.1\,\text{KiB} \approx 2.10\,\text{GiB/ngày}
\]

Nếu indexing/replication/compression configuration tạo hệ số dung lượng effective 2,3 lần (chỉ là giả định), dung lượng tương đương khoảng `4,82GiB/ngày`. Giữ 30 ngày ở tầng đó sẽ cần khoảng `145GiB` trước snapshots, metadata, headroom và policy overhead.

### 22.3. Thay đổi 10 lần event rate

Một đợt burst từ 2 triệu lên 20 triệu events/ngày tăng cả bandwidth, parser CPU, queue size và khả năng ingest phí theo volume. Dung lượng index có thể không tăng tuyến tính nếu nhiều dimensions/fields mới.

### 22.4. Đo chi phí đơn vị

Theo dõi `bytes_per_event`, `events_per_pod_hour`, `agent_mCPU_per_1000_events_s`, `storage_GiB_per_retained_day` và `analyst_minutes_per_actionable_alert`. Định nghĩa sample window và normalized denominator để không so cluster 5 nodes với cluster 500 nodes thiếu ngữ cảnh.

## 23. Cardinality và schema: tác động không thấy khi chỉ đếm GB

Metrics system dạng Prometheus thường dựa vào time series theo bộ labels. Nếu mỗi metric thêm `pod_uid`, `container_id`, `pid`, `command_line` và `destination_ip`, cardinality có thể tăng rất nhanh.

### 23.1. Những labels gây nổ cardinality

- Process ID/PPID, container ID, Pod UID (ngắn hạn, thay liên tục).
- Command arguments, file path có random suffix.
- Destination IP:port, URL path, HTTP request ID.
- Git commit/image digest nếu xuất thành metric label ở mọi events.
- Node/Pod labels có giá trị user-controlled.
- Error message động được biến thành label.

### 23.2. Phân biệt metrics và event logs

**Metrics:** dùng dimensions cardinality thấp, ví dụ cluster, sensor_version, event_class, severity, region, stage.  
**Structured events:** có thể giữ Pod UID, container ID, image digest, process path trong fields được bảo vệ của event store để điều tra. Không cần biến mọi event field thành label Prometheus.

### 23.3. Tại sao một label mới có giá cao?

Giả sử có 40 node agents và metric `runtime_rule_matches_total` với 10 rule families và 3 severity: tối đa vài nghìn series theo các dimensions cố định. Thêm 1.000 Pod UID luân phiên có thể nhân số series lên nhiều bậc và làm tăng memory/query cost. Con số chính xác phụ thuộc label combinations thực.

### 23.4. Biện pháp

- Không gắn raw command/Pod UID làm labels cho counters phổ thông.
- Dùng event store cho high-cardinality forensic fields.
- Aggregation theo cluster, namespace tier, event category, rule ID.
- Giới hạn số labels không được quản lý do người dùng tạo.
- Cardinality budgets và review schema trước release.
- Alert trên active series, scrape payload size và query duration.
- Ghi schema version và đảm bảo parser backward compatibility.

## 24. Retention: bao lâu và giữ dữ liệu gì?

### 24.1. Tầng thời gian theo mục đích

| Tầng | Loại dữ liệu | Mục tiêu | Ví dụ chính sách |
|---|---|---|---|
| Hot | Alerts, high-severity findings, recent correlated events | Triage nhanh | Vài ngày đến vài tuần |
| Warm | Selected structured runtime/audit events | Điều tra gần đây | Vài tuần đến vài tháng |
| Cold/archive | Aggregated forensics, protected incident evidence | Điều tra dài hạn theo luật/chính sách | Theo retention policy đã duyệt |
| Aggregate metrics | Health/coverage/cost trends | Capacity and compliance trends | Dài hơn raw events nếu ít nhạy cảm |

Các khoảng chỉ gợi ý tư duy, không phải thời hạn bắt buộc. Phải dựa vào legal/data classification, incident response needs, region data residency và storage cost.

### 24.2. Data minimization trước retention

Nếu raw event có arguments chứa API tokens, giữ ít ngày cũng có rủi ro. Lọc/redact tại nguồn phù hợp và không thu secrets/data payload không cần. Encryption at rest/in transit và RBAC truy cập SIEM phải được kiểm độc lập.

### 24.3. Incident hold không làm dữ liệu tồn tại mãi

Khi có sự cố, lưu evidence được xác định với chain-of-custody, access logs và hold expiry. Không xuất toàn bộ log cluster sang ticket công khai hoặc giữ memory dumps vô hạn.

### 24.4. Budget khi thay retention

Nếu giảm retention từ 90 xuống 30 ngày, phải trả lời: loại investigation nào thường cần dữ liệu 31–90 ngày? Có thể thay bằng aggregate/selected high-risk events hoặc archived audit evidence, thay vì xóa mọi event không phân biệt severity.

### 24.5. Quyền yêu cầu xóa

Dữ liệu telemetry có thể chứa thông tin nhân sự/người dùng; cần deletion/retention workflows theo quy định và policy tổ chức, phân biệt security evidence hold hợp lệ với lưu trữ vượt mục đích.

## 25. Băng thông, backpressure và cơ chế retry

### 25.1. Pipeline có nhiều nút nghẽn

- Capture ring buffer.
- User-space agent queue.
- Fluent Bit/Fluentd/Vector/OTel Collector hoặc forwarder (nếu dùng).
- Broker partition/topic throughput.
- Network và cross-zone egress.
- SIEM/warehouse ingestion quotas.
- Rule engine throughput, index/query concurrency.

### 25.2. Backpressure dẫn tới gì?

Khi consumer chậm hơn producer, queue tăng. Nếu queue đầy, hệ thống có thể drop, sample, block hoặc spill-to-disk tùy implementation. Block trên host-level sensor có thể tác động ứng dụng; drop làm mất visibility. Hiểu vendor semantics thay vì cho rằng mọi agent fail-closed/fail-open giống nhau.

### 25.3. Duplicates và at-least-once delivery

Retry có thể tạo duplicate events. Dùng stable event IDs nếu sensor hỗ trợ, dedup theo node/source/sequence/time và giữ audit trail. Không gọi "100% ingested" chỉ vì retry làm số events nhận lớn hơn nguồn phát.

### 25.4. Monitor các hàng đợi

- Queue depth và oldest-event age.
- Enqueue/dequeue rate.
- Drops/retries/timeouts.
- Disk spool utilization.
- Pipeline backpressure signals.
- Out-of-order events và parser rejects.
- Ingest quota/throttle responses.
- Alert delivery acknowledgements.

### 25.5. Cách thử an toàn

Trong **lab cô lập** mô phỏng sink chậm với synthetic events tốc độ thấp/giới hạn, kiểm queue/retry/loss. Không chủ động làm gián đoạn SIEM production hoặc bão hòa mạng cluster chỉ để kiểm metric.
## 26. Resource overhead của sensor có thể ảnh hưởng chính ứng dụng

Một eBPF sensor thường cố giảm user-space tracing overhead nhưng vẫn dùng kernel programs/maps, CPU xử lý events, memory/cache, network và storage. Overhead phụ thuộc số lượng process/file/network events, kernel implementation và rule filters.

### 26.1. Số liệu nên lấy trước và sau rollout

- Pod/node CPU p50/p95/p99 và agent CPU seconds.
- Agent RSS/working set, oom kills, restarts.
- Node allocatable/headroom và `MemoryPressure`/`DiskPressure`.
- Application request latency, throughput và error rate.
- Image pull, Pod startup, job duration và batch performance.
- Sensor event loss, queue lag và buffer size.
- I/O rates, disk spool write, network bytes.
- GPU/accelerator node metrics nếu sensor có host-driver interactions.

### 26.2. Đo A/B có kiểm soát

Chọn canary node pools có workload tương tự, cùng kernel/instance type và traffic; so baseline trước và sau trên cùng các time windows. Tránh suy sensor overhead từ 2 nodes khác loại hoặc load không đồng nhất. Ghi confounders như patch, workload release và autoscaler.

### 26.3. Ví dụ guardrail

Một nhóm có thể quyết định rollout HOLD nếu p95 app latency tăng hơn 5% trong canary, agent steady CPU vượt budget 150mCPU/node hoặc unexpected drop ratio tăng đáng kể so baseline. Đây là **ngưỡng ví dụ do team tự chọn**, không là giới hạn chuẩn cho mọi sensor.

### 26.4. Không loại bỏ bảo mật khi overhead vượt budget

Trước khi tắt event class quan trọng: tối ưu field enrichment, scope rules, high-volume harmless signals, queue capacity, exporter aggregation, indexing và sampling **có kiểm chứng recall**. Nếu vẫn chưa đạt, ghi residual risk và plan nâng capacity/thay architecture, không im lặng tắt monitor.

## 27. Analyst workload và chi phí nhiễu cảnh báo

### 27.1. Công thức thô cho công sức triage

\[
\text{Analyst hours} = \frac{\text{Alerts to review} \times \text{Average handling minutes}}{60}
\]

Ví dụ 450 alerts/ngày × 6 phút/alert ≈ 45 analyst-hours/ngày, chưa gồm escalations, coordination và incidents. Nếu chỉ 2% actionable, đây là vấn đề chất lượng rule hoặc routing dù ingest cost thấp.

### 27.2. Các metrics triage

- Alerts per 1.000 Pod-hours.
- Distinct findings vs duplicated events.
- Actionable percentage by rule and environment.
- Median/p95 triage time.
- Case reopen/regression rate.
- On-call interruptions/hour và after-hours pages.
- % alerts thiếu Pod UID/owner/runbook.
- % high-severity alerts được ack/handled đúng SLO.

### 27.3. Không chỉ tối ưu “ít alert hơn”

Nếu disable một detection quan trọng, alert volume giảm nhưng missed attack risk tăng. Dùng controlled canary recall như guardrail song song với analyst burden.

### 27.4. Thiết kế routing đúng đối tượng

High-confidence critical findings route đến SOC/SRE và incident workflow; known-benign lab canaries tới validation channel; noisy low-severity tới digest/review queue có owner. Không chuyển all alerts lên PagerDuty-like on-call nếu không có khả năng actionable.

### 27.5. Con người cũng cần test

Thử synthetic alert và xác minh route, escalation, ticket enrichment, runbook link, acknowledgement; không chỉ kiểm rule engine match. Có thể thiết kế tabletop để tránh trang bị báo động thực giữa đêm.

## 28. So sánh lựa chọn thu thập theo đường cong chi phí–độ phủ

Không có cấu hình “thu mọi syscall” tốt cho tất cả môi trường.

| Cấu hình | Visibility | Chi phí/rủi ro | Khi phù hợp |
|---|---|---|---|
| Node heartbeat + high-severity signals | Thấp–trung bình | Nhẹ | Nền tối thiểu và health |
| Selective process exec + sensitive file/network | Trung bình–cao theo scope | Cần tuning | Application/namespace quan trọng |
| Broad syscall capture | Có thể rộng nhưng rất noisy | Ingest lớn, dữ liệu nhạy cảm | Lab/forensics có hạn, không mặc định toàn fleet |
| Kubernetes audit metadata | Tốt cho API actor/actions | API audit backend và storage | Quản trị Kubernetes |
| API RequestResponse toàn bộ | Chi tiết request theo resource/stage | Privacy, chi phí cao | Chỉ với phạm vi pháp lý/bảo mật được duyệt |
| Aggregated network flow | Network behavior ở mức flow | Payload không thấy, NAT attribution | Egress/traffic anomaly |
| Application traces | Business context | App dependency, high cardinality | Authorized request correlation |
| Short-lived targeted capture | Chi tiết tại incident window | Operational approval và data handling | Forensics đúng scope |

### 28.1. Định nghĩa hàm giá trị

Mỗi nguồn data/rule có thể được đánh giá theo: số high-priority scenarios kiểm được, measured recall, độ trễ, precision, node overhead, bytes/day, analyst time và privacy impact.

### 28.2. Một nguồn event có nhiều giá trị

Kubernetes audit `pods/exec` có thể dùng cho detection, compliance review và incident reconstruction. Khi phân bổ chi phí, tránh tính nó thành ba pipelines riêng nếu cùng event stream phục vụ nhiều mục tiêu.

### 28.3. Không đánh giá dựa marketing features

Một sản phẩm nói “runtime threat detection” chưa đủ. Cần version, chính sách rule, backend, supported kernel, actual test evidence và chi phí đo trong môi trường của mình.

## 29. Optimization guardrails: giảm chi phí mà không làm hỏng phát hiện

### 29.1. Thứ tự tối ưu ưu tiên

1. Bỏ duplicate forwarding hoặc ingest paths không cần thiết.
2. Chặn logging raw secrets và giảm high-risk sensitive payloads.
3. Chọn fields cần cho detector và forensic, chuyển field ít dùng sang archive.
4. Tách metric/cardinality cao khỏi structured event store.
5. Filter high-volume benign events có **negative/positive regression tests**.
6. Dùng aggregation và downsampling cho metrics nhưng giữ critical events.
7. Phân tầng retention theo severity và incident value.
8. Tối ưu rule correlation/routing và analyst queues.
9. Review sampling effects trên rare-but-high-impact behaviors.
10. Chỉ sau khi đo được mới quyết định giảm coverage, ghi exception/risk owner.

### 29.2. Rare-event sampling có thể rất nguy hiểm

Một hành vi hiếm như truy cập runtime socket một lần có thể bị bỏ sót nếu sample 1/100. Trong giám sát security, không dùng uniform sampling để cắt các high-severity event classes mà chưa có bảo vệ khác. Sample những events nhiều và có giá trị thấp hơn theo threat model.

### 29.3. Replay test sau mọi thay đổi pipeline

Một thay đổi parser, field rename, enrichment hoặc suppression có thể khiến rule không match dù sensor vẫn hoạt động. Chạy synthetic canary đầu-cuối, so baseline/canary và rollback nếu giảm coverage ngoài ngưỡng.

### 29.4. Có “budget cho rủi ro” chứ không chỉ dollars

Nếu giảm ingest 40% nhưng mất file modification events ở production secrets-bearing Pods, quyết định phải do security owner phê duyệt, không chỉ FinOps. Ghi residual risk và compensating controls như admission/immutable images.

## 30. Baseline hành vi: phát hiện bất thường phải chống dữ liệu huấn luyện bẩn

Một số detector dùng baseline/behavior profiles thay vì rule tĩnh. Ví dụ learning normal process tree, network destinations hoặc filesystem writes theo workload identity.

### 30.1. Các rủi ro của baseline

- Data training period chứa hoạt động compromise nhưng được coi normal.
- Rolling releases thay image làm normal behavior đổi.
- Canary/test traffic làm nhiễu baseline.
- High-cardinality unique pods khiến baseline không đủ samples.
- Malicious actor “low and slow” tiêm hành vi vào normal.
- Một team whitelist quá rộng khiến rule không phát anomalies sau này.

### 30.2. Giữ versioned baseline

Tách theo image digest, workload/controller, environment, security tier, node OS/runtime và approved operational flows. Có owner, expiry và confidence score. Không chỉ dựa namespace tên `production` để suy workload đó đáng tin.

### 30.3. Có explicit policy bên cạnh anomaly model

Các hành vi high-risk như application container chạy privileged trái policy, mount CRI socket hoặc unauthorized `pods/exec` nên có hard guardrails và detection rõ ràng. Anomaly detection chỉ bổ sung cho unknown behavior, không thay các rules bảo mật căn bản.

### 30.4. Kiểm regression cho model/rule

Một bản deploy bình thường phải là negative case; một harmless unexpected shell canary phải là positive case. Sau retrain model, kiểm precision/recall theo các cohorts và cảnh báo khi coverage suy giảm.
## 31. Kiểm chứng theo cohort: tránh trung bình toàn cluster che điểm mù

Một tỷ lệ coverage 98% toàn fleet có thể che việc **100% GPU nodes không được giám sát** hoặc chỉ 40% production workloads có event enrichment đầy đủ.

### 31.1. Những nhóm nên tách

- Cluster/region/availability zone.
- Production, staging và development.
- Sensitive vs general namespace; payment/data workloads.
- Linux vs Windows; x86_64 vs arm64.
- Kernel/runtime version, containerd vs CRI-O.
- GPU/accelerator, privileged DaemonSet/node pool.
- Sandbox runtimes/virtual nodes/serverless.
- Short-lived Jobs/CronJobs vs long-running Deployments.
- Image digest/release cohorts; high-churn namespaces.

### 31.2. Weighted coverage và rủi ro

Có thể báo số lượng PASS/tests cho từng nhóm và risk-weighted coverage do security owner định nghĩa. **Không dùng một con số % duy nhất** để che nhóm critical chưa được kiểm hoặc không có sensor hỗ trợ.

### 31.3. Không tính data vắng mặt là zero attacks

Nếu collector không nhận được events từ node, nó không thể xác nhận không có hành vi rủi ro. Dashboard nên phân biệt `ZERO_OBSERVED`, `NOT_TESTED`, `SENSOR_DOWN`, `PIPELINE_DOWN` và `UNSUPPORTED`.

### 31.4. Báo cáo các đường không đo được

Dữ liệu thiếu về control-plane managed services, Windows, encrypted flows, host process hay GPU device monitoring cần explicit owners và compensating controls; không để trong “other” của aggregate graph.

## 32. Bảo mật, tính sẵn sàng và phạm vi quyền của sensor

### 32.1. Agent có thể mạnh hơn application Pod

Host sensor có thể cần eBPF access, hostPID/host filesystem mounts, capabilities hoặc privileged context tùy implementation. Một cấu hình như vậy đáng review vì compromised sensor có thể quan sát hoặc tác động nhiều workloads.

### 32.2. Các kiểm soát bổ sung

- Dùng namespace platform/security riêng, protected RBAC và admission exceptions hẹp.
- Pin signed image digest/provenance, scan binary và kiểm SBOM.
- Chỉ mount host paths cần thiết; read-only khi phù hợp; tránh secrets và kubelet credentials không cần.
- Scope ServiceAccount chỉ metadata/resources cần để enrichment; không cấp `get/list secrets`.
- Dùng network egress allowlist đến collectors và TLS/mTLS khi hỗ trợ.
- Giữ config/rule update có review; không cho app deployer patch sensor DaemonSet.
- Cấu hình resource requests/limits và priority theo SRE assessment; không gây OOM node.
- Theo dõi unexpected BPF program unload, agent restart, attach failure, stale rules.
- Rollback nhanh khi agent gây latency/regression hoặc mất dữ liệu.

### 32.3. Privileged exception không được lây sang app

Nếu sensor phải chạy privileged/hostPath theo vendor design, dùng system namespace với approval riêng. Không chuyển namespace ứng dụng sang PSS Privileged để agent và app cùng hoạt động; tách trust boundary.

### 32.4. Sensor bị chiếm vẫn có thể làm sai evidence

Giữ API audit/control-plane logs hoặc cloud security logs từ nguồn độc lập và evidence integrity checks. Một attacker có host root có thể tắt/giả telemetry từ node; **không tin một nguồn node-local duy nhất** cho điều tra host compromise.

## 33. Quyền riêng tư, dữ liệu nhạy cảm và điều tra pháp chứng

Runtime telemetry có thể ghi:

- Process arguments chứa secrets hoặc personal identifiers.
- File paths có customer/account/model names.
- Network endpoints, internal IPs/domain, user identities.
- Pod labels/annotations chứa business metadata.
- Runtime crash dumps, stack traces, model paths hoặc environment contents.
- API audit fields liên quan request parameters.

### 33.1. Nguyên tắc tối thiểu hóa

Chỉ thu metadata cần thiết để phát hiện và điều tra; tách event category và severity. Không tự động ghi raw `/proc/*/environ`, Kubernetes Secret data, tất cả file contents, TLS payloads hoặc memory dumps.

### 33.2. Giới hạn truy cập SIEM

Phân quyền dashboards và raw events theo use case; có approval cho search nhạy cảm, audit query access, retention và region residency. Security team không mặc định có quyền truy cập mọi customer data chỉ vì có detector.

### 33.3. Redaction trước indexing

Nếu ingestion phải xử lý arguments, thiết kế masking/tokenizing cho keys/URLs/tokens theo policy. Cần test redaction bằng fixtures giả lập. Không xem một regex là đủ bảo đảm 100% vì token formats thay đổi; đánh giá logging sources và data handling.

### 33.4. Forensic holds

Khi điều tra thật, preserve events với checksum, access logs, time source và case ID; tài liệu hóa chain-of-custody. Không gửi unredacted memory dump/trace lên ticket thông thường hoặc giữ mãi khi không có nghĩa vụ retention.

## 34. Detection-as-code và trách nhiệm người sở hữu

### 34.1. Mỗi rule nên có metadata

```yaml
# MẪU METADATA MANG TÍNH MINH HỌA; KHÔNG PHẢI schema của Falco/Tetragon.
rule_id: runtime.container_shell.review
rule_version: 4
owner: sec-detection
scope:
  env: production
  platforms: [linux]
  categories: [process_exec]
data_sources:
  - runtime_process_exec
  - kubernetes_api_audit
expected_signal:
  process_name: sh_or_bash
positive_test: rt-exec-001
negative_test: rt-get-001
target_latency_p95_seconds: 60
suppression_review_days: 30
last_verified_at: "2026-12-01T00:00:00Z"
change_ticket: SEC-TEST-001
```

### 34.2. Các kiểm tra CI

- Syntax/schema validation bằng engine version thực.
- Test fixture positives/negatives.
- Kiểm field names/semantics khi exporter/parser upgrade.
- Bảo vệ khỏi suppressions wildcard.
- Tính cardinality/retention impact.
- Review privacy: fields có thể chứa tokens/PII không?
- Canary trên Linux/kernel/runtime cohort tương ứng.
- Rollback nếu accuracy/latency hoặc resource overhead regression.

### 34.3. Lộ trình thay đổi rule

Draft → review → CI test → staging canary → partial production canary → verify coverage/cost → deploy rộng → scheduled regression. Ghi exact rule checksum/version và correlation tới alert cases.

### 34.4. Không coi rule signature là source of truth

Một rule được ký có thể vẫn sai logic hoặc bị quá rộng. Provenance bảo vệ nguồn rule; controlled ground-truth tests chứng minh rule có phát hiện đúng hành vi đã chọn không.

## 35. Nâng cấp Kubernetes/kernel/runtime và thay đổi khả năng quan sát

### 35.1. Các thay đổi có thể gây regression

- Linux kernel mới thay availability/behavior của eBPF features.
- Kubelet/containerd/CRI-O đổi metadata/event mapping.
- CNI/network policy hoặc service mesh đổi network flow attribution.
- Kubernetes audit policy/version đổi API fields, subresource semantics.
- Pod Security Admission hardening làm canary Pod không còn được tạo.
- Sidecars/native sidecar/ephemeral containers đổi process ancestry.
- GPU Operator/kernel driver thay node privileges hoặc host-device activity.
- SIEM parser/schema hoặc connector version đổi field mapping.
- Cloud managed control plane thay logging export permissions/cost.

### 35.2. Canary matrix

| Thành phần | Test cần tái chạy |
|---|---|
| Node kernel/runtime | Agent attach/health, process events, drops, CPU/latency |
| Kubernetes API | API audit `pods/exec`/subresources và actor mapping |
| New container image | Pod UID/image digest enrichment, startup exec negative controls |
| CNI/service mesh | Network flow correlation/egress tests |
| SIEM connector | Parse schema, rule match và delivery SLO |
| Storage/retention config | Forensic query và chain-of-custody |
| Node pool expansion | Sensor coverage auto-provision và node-only blind spots |

### 35.3. Đừng chỉ test agent DaemonSet ready

Khi kernel thay đổi, eBPF program có thể fail attach nhưng agent Pod vẫn Running tùy implementation. Chạy harmless canary trên **node mới** và xác nhận event, rule, alert tới đích.

### 35.4. Rollback có điều kiện

Nếu sensor update gây node pressure/outage, rollback theo protected release; giữ minimum independent API/host telemetry và ghi coverage gap trong thời gian phục hồi. Không xóa evidence hoặc vô hiệu sensor lặng lẽ.

## 36. SLO, error budget và điều kiện GO/HOLD

### 36.1. SLO đề xuất theo nhóm

| Dimension | Ví dụ mục tiêu nội bộ | Cách đo |
|---|---|---|
| Sensor fleet | 99% in-scope nodes báo healthy | Node inventory + heartbeat + canary |
| Critical test recall | 100% critical safe canaries trong tập đã định | Ground-truth test runs |
| Event ingest latency | p95 dưới 60s với critical test events | End-to-end timestamps |
| Capture drops | Dưới ngưỡng team đặt theo load | Actual sensor counters + canaries |
| Alert delivery | 99,9% synthetic critical alerts tới queue | Route acknowledgements |
| Identity enrichment | 99% test events có Pod UID đúng | Join validation |
| Resource overhead | Không vượt CPU/RAM/app SLO guardrails | Canary A/B metrics |
| Privacy | Không có token thật trong pipeline test data | Redaction fixtures/audit |
| Response | Critical synthetic case ack trong target | On-call drill |

**Mọi ngưỡng là ví dụ để thiết kế**, không phải target phổ quát hay bằng chứng sản phẩm đã đạt. SLO phải chia cohort, tính unknowns rõ và có người sở hữu.

### 36.2. Phân biệt error budget và “nới luật”

Nếu SLO event delivery bị vi phạm, cần xem queue/backpressure và data retention. Không giảm độ nhạy security rule chỉ để dashboard delivery đẹp lên. Thay đổi risk/visibility phải được security owner chấp nhận.

### 36.3. GO

Positive/negative tests cho critical scenarios PASS, coverage đầy đủ theo cohort, event drops/latency trong budget, ứng dụng không bị tác động SLO, parser/alert routing và privacy controls hoạt động, runbook có owner.

### 36.4. HOLD

Critical scenario chưa có sensor; unknown event loss; Windows/serverless cohort bị tính là covered sai; false positive/triage vượt năng lực; SIEM routing mất; privileged agent chưa được security review.

### 36.5. ROLLBACK / INCIDENT

Sensor gây outage/Pod scheduling regressions hoặc privileged agent bị compromise thì xử lý emergency process. Preserve evidence và khôi phục approved version; không gọi “giám sát đầy đủ” khi pipeline đang down.
## 37. Case study 1 — Agent khỏe, `kubectl exec` không tạo cảnh báo

**Bối cảnh:** 120/120 node agents báo Ready. Diễn tập shell trong một application Pod lab: API audit thấy request `pods/exec`, runtime sensor thấy process `sh` nhưng SIEM không tạo finding.

### 37.1. Điều tra theo chuỗi

1. Xác nhận Pod, node, test timestamp và API actor.
2. Chứng minh process sensor có record `execve`/process-start liên kết Pod UID.
3. Kiểm raw event có vào collector và bị parser reject không.
4. Kiểm rule ID bị disabled/suppressed/allowlisted vì automation debug trước đó không.
5. Kiểm schema đổi khiến rule tìm field `container.name` cũ thay vì field mới.
6. Kiểm event-class drop ratio, queue age và ingest delays.
7. Kiểm alert routing/channel, có finding nhưng không đến on-call không.
8. Chạy lại một positive canary và một negative `kubectl get` control.

### 37.2. Kết luận

Sensor presence PASS nhưng end-to-end detection FAIL. Fix schema/rule/suppression và route; thêm automated canary để phát hiện regression tương tự sau upgrade.

### 37.3. Về rủi ro

Không tăng quyền Pod hay chạy exploit để kiểm. Nếu `kubectl exec` hiện hữu được RBAC cho phép nhưng không có owner, review authorization riêng, vì giám sát không ngăn request hợp lệ được gửi.

## 38. Case study 2 — Tiết kiệm ingest làm mất sự kiện hiếm

**Bối cảnh:** Event volume tăng từ 1,5 lên 6 triệu/ngày do Pod churn. FinOps yêu cầu giảm 60% SIEM cost. Nhóm vận hành thêm uniform sampling 1/100 trên process/file events và cắt retention từ 60 xuống 7 ngày.

### 38.1. Vì sao rủi ro?

Một hành vi truy cập runtime socket xảy ra đúng 1 lần có thể bị sample mất. Hệ thống có thể vẫn phát hiện các hành vi lặp lại nhiều lần nhưng bỏ rare, high-impact events. Retention ngắn làm các incident phát hiện muộn mất bằng chứng.

### 38.2. Phương án tốt hơn

- Dedupe event trùng từ nhiều forwarders.
- Chuyển high-cardinality fields khỏi metrics labels.
- Giảm debug/noise từ high-volume benign processes được verified.
- Giữ unsampled security-critical event classes.
- Chỉ lưu full raw events ngắn hạn, chuyển selected evidence/higher severity sang tiers dài hơn.
- Giảm index fields, tối ưu compression/query policy.
- Test canary recall, drops và forensic reconstruction sau thay đổi.
- Ghi cost delta **và** measured coverage delta trước khi GO.

### 38.3. Bài học

“Giảm 60% GB ingest” không phải một thành tích nếu mất security-critical event. Quyết định cần tính chi phí tối ưu trên mỗi scenario và residual risk.

## 39. Case study 3 — Node pool mới không có sensor

**Bối cảnh:** Cluster Autoscaler thêm arm64/GPU nodes từ NodePool mới. DaemonSet sensor có nodeSelector chỉ khớp node pool cũ; Pod ML chứa model bí mật được schedule trên nodes mới.

### 39.1. Triệu chứng

Central dashboard hiển thị “sensor healthy 100%” vì đo `ready / desired` của riêng DaemonSet. Desired pods không bao gồm nodes mới do selector, nên con số này che lỗ hổng.

### 39.2. Điều tra

- Lấy **independent node inventory** từ Kubernetes/provider.
- So từng node với supported OS/kernel/architecture/runtime và sensor presence.
- Kiểm taints/tolerations, affinity, RuntimeClass và DaemonSet placement.
- Kiểm Linux vs Windows support và GPU driver interactions.
- Chạy harmless runtime canary trên node loại mới trong staging.
- Kiểm Pod UID→Node identity và event delivery/alert.
- Cập nhật platform node provisioning/DaemonSet deployment policy nếu sensor được hỗ trợ.
- Nếu không có sensor supported, đặt compensating controls hoặc không xếp sensitive workload tới cohort đó.

### 39.3. Bài học

Mẫu số phải là **in-scope nodes từ inventory độc lập**, không chỉ số DaemonSet mong muốn. “100% ready” của subset không đồng nghĩa 100% fleet monitored.

## 40. Case study 4 — 2.000 alerts/ngày, không ai có thời gian điều tra

**Bối cảnh:** Rule cảnh báo mọi lần process `sh` xuất hiện trong container. CI Jobs và probes dùng shell liên tục; on-call nhận 2.000 alerts/ngày. Sau 3 tuần, người trực mute toàn bộ rule.

### 40.1. Nguyên nhân

- Thiếu baseline theo loại workload và container image.
- Không liên kết với API audit actor, parent process hoặc sensitivity.
- Không dedupe theo Pod UID/rule/time window.
- Không có severity/routing phù hợp.
- Không có expiration cho suppressions.
- Không có negative tests cho automation hợp lệ.

### 40.2. Sửa

1. Xây dựng ground-truth set gồm automated CI shells và unexpected shell canaries.
2. Bổ sung context image digest/namespace/security tier/parent/user/API audit.
3. Cho phép suppression **chỉ đúng** approved CI identity + image + time scope.
4. Giữ critical alert khi shell xuất hiện trên sensitive production Pods ngoài change.
5. Group alerts lặp cho cùng Pod/incident, giữ raw evidence phù hợp retention.
6. Route lab canaries tới validation channel, high-confidence production alert tới SOC.
7. Đo precision, recall, triage minutes và routing latency sau tuning.
8. Không triển khai rộng nếu positive canaries bị bỏ sót.

### 40.3. Bài học

Alert volume thấp là mục tiêu vận hành, **không phải** thước đo duy nhất của bảo mật. Độ phủ và precision phải tăng cùng khả năng phản ứng.
## 41. Lab A — Đánh giá coverage của DaemonSet bằng inventory độc lập

> **Loại:** read-only. Cần quyền xem Nodes, Pods và namespace sensor được quản trị. Không đọc Secrets, không patch Node/DaemonSet.

### 41.1. Mục tiêu

Không nhầm `DaemonSet ready/desired` với tỷ lệ nodes cần được bảo vệ. Đối chiếu Node inventory độc lập với điều kiện hỗ trợ và actual agent placement.

### 41.2. Lệnh minh họa

```bash
kubectl get nodes -o wide
kubectl get nodes -L kubernetes.io/os -L kubernetes.io/arch

# Thay security-system bằng namespace sensor được platform cho phép.
kubectl -n security-system get daemonsets
kubectl -n security-system get pods -o wide
kubectl -n security-system get events \
  --sort-by=.metadata.creationTimestamp
```

Không giả định namespace `security-system` hoặc DaemonSet đã tồn tại. Nếu không có RBAC xem node/agent, dùng sanitized inventory do platform owner cung cấp.

### 41.3. Test matrix

| Node cohort | In-scope nodes | Agent present | Sensor event test | Status |
|---|---:|---:|---|---|
| Linux general | 30 | 30 | 30/30 pass | Verified |
| Linux GPU | 6 | 4 | 2/4 pass | Gap |
| Windows | 4 | 0 | Not supported by Linux sensor | Not covered |
| Serverless | 10 virtual nodes | Not applicable | Platform audit only | Partial/unknown |

Đây là số liệu **giả định**. Nếu chỉ tính desired=ready=34, dashboard sai khi gọi 100% in-scope node coverage.

### 41.4. Yêu cầu

1. Phân loại in-scope/out-of-scope bằng threat model được duyệt.
2. So sánh Node inventory với DaemonSet selector/tolerations.
3. Phân loại Linux/Windows/kernel/CRI/GPU/sandbox nodes.
4. Ghi số nodes có agent, heartbeat, live canary và alert delivery.
5. Tạo issue cho unsupported cohorts hoặc agent placement gap.

### 41.5. Đáp án

Agent presence trong ví dụ Linux general+GPU là 34/36, không phải 34/34 nếu cả hai cohorts đều in scope. **Verified detection** còn thấp hơn do GPU canaries. Windows cần nguồn telemetry khác, không tự gắn PASS.

## 42. Lab B — Harmless `kubectl exec` và xác minh từ API tới alert

> **Loại:** positive end-to-end test trong namespace lab có approval và **quyền `pods/exec`**. Không chạy trên Pods production, không in environment/secrets, không tạo reverse shell.

### 42.1. Manifest Pod Restricted dùng làm fixture

Lưu thành `rt-fixture.yaml` trong workspace lab riêng; dùng image BusyBox được platform cho phép, tốt nhất pin approved digest khi triển khai thật.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: rt-fixture
  namespace: detection-lab
  labels:
    app: rt-fixture
    security-test: runtime-canary
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
      volumeMounts:
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 32Mi
```

### 42.2. Preflight quyền và test trong sandbox

```bash
kubectl config current-context
kubectl auth can-i create pods -n detection-lab
kubectl auth can-i create pods/exec -n detection-lab

# Chỉ khi namespace detection-lab do bạn sở hữu và được phép tạo Pod.
kubectl apply --dry-run=server -f rt-fixture.yaml
kubectl apply -f rt-fixture.yaml
kubectl -n detection-lab get pod rt-fixture -o wide

# Chỉ khi Pod Running; lệnh harmless, không truy cập dữ liệu nhạy cảm.
kubectl -n detection-lab exec rt-fixture -c test -- \
  sh -c 'printf "runtime-canary-exec-ok\n"'
```

Nếu registry không có image, PSS/other admission deny, container không hỗ trợ non-root, hoặc không có quyền exec, **không nới security policy**. Chọn approved fixture image/runtime của lab rồi chạy lại.

### 42.3. Expected records

- Test manifest/Pod UID và thời gian action.
- Kubernetes audit event cho API exec **nếu cluster audit được bật và thu**.
- Process event cho shell trong target container **nếu node sensor hỗ trợ và được cấu hình**.
- Finding/alert với rule ID, severity và correct namespace/Pod UID.
- Alert routing tới validation channel, không page production.
- Delivery latency và loại lỗi nếu thiếu field/enrichment.

### 42.4. Điều kiện PASS

Test chỉ PASS end-to-end khi có **đúng** hành vi và finding tới đích được xác định trước, gắn đúng Pod UID trong deadline. Chỉ thấy chữ `runtime-canary-exec-ok` trong terminal không chứng minh detector hoạt động.

### 42.5. Cleanup

Xóa đúng `rt-fixture` do lab tạo khi hoàn tất và theo approval; không xóa namespace/chung workloads của người khác. Giữ test evidence được phép, không lưu thông tin nhạy cảm.

## 43. Lab C — Negative control: thao tác read-only không được thành shell alert

> **Loại:** test rule quality trong namespace lab, không gây tác động tới workload.

### 43.1. Chuẩn bị

Chỉ chạy khi fixture Pod ở Lab B vẫn tồn tại hoặc dùng Pod lab tương đương. Trước khi bắt đầu, ghi start time và route validation channel.

### 43.2. Hành động an toàn

```bash
kubectl -n detection-lab get pod rt-fixture \
  -o jsonpath='{.metadata.uid}{"\n"}'

kubectl -n detection-lab get events \
  --sort-by=.metadata.creationTimestamp

# Không exec vào Pod, không tạo process trong container.
kubectl -n detection-lab describe pod rt-fixture
```

### 43.3. Kỳ vọng

- Kubernetes audit có thể ghi các API reads tùy audit policy.
- Node process sensor **không được kết luận** có shell trong container chỉ từ các commands local này.
- Rule `unexpected_container_shell` không được tạo alert gán nhầm cho Pod rt-fixture.
- Nếu có alert, điều tra correlation error, previous positive test, event delay và Pod UID trước khi gọi false positive.

### 43.4. Đáp án

Một negative control PASS nếu trong quan sát window không có alert shell sai và audit/system hoạt động bình thường. Không thấy event API read không tự là lỗi nếu audit policy cố tình exclude read requests.

### 43.5. Bẫy kiểm thử

Nếu Lab B và C chạy cùng lúc, late alert từ Lab B có thể bị tính cho C. Dùng test run IDs riêng, thời gian chờ phù hợp ingestion p99 và event IDs để chống attribution sai.

## 44. Lab D — File-write canary trên scratch volume

> **Loại:** positive file-activity test; chỉ dùng `emptyDir` của Pod lab. Không chạm `/etc`, kubelet files, ServiceAccount tokens hoặc hostPath.

### 44.1. Hành vi

```bash
# Chỉ sau khi xác minh rt-fixture thuộc namespace lab và đang Running.
kubectl -n detection-lab exec rt-fixture -c test -- \
  sh -c 'printf "canary-only\n" > /tmp/rt-canary.txt'

kubectl -n detection-lab exec rt-fixture -c test -- \
  sh -c 'test -f /tmp/rt-canary.txt && printf "found\n"'

kubectl -n detection-lab exec rt-fixture -c test -- \
  sh -c 'rm /tmp/rt-canary.txt'
```

### 44.2. Thiết kế expected events

- `pods/exec` API audit requests nếu thu.
- Process exec events cho shell/test/rm nếu sensor hỗ trợ.
- File create/write/unlink events cho `/tmp/rt-canary.txt` nếu đã có file telemetry/rule scope.
- Đúng Node/container/Pod identity; không tạo finding “secret access”.
- Alert trong validation channel **chỉ nếu** policy lab đã có rule file canary.

### 44.3. Bẫy

Nếu rule chỉ phát khi ghi vào executable directories hoặc sensitive files, `/tmp` write không tạo alert là **đúng thiết kế**. Test phải có rule dành cho canary path hoặc kiểm raw file event trước khi đánh giá detection.

### 44.4. Kết quả PASS/FAIL

- `EVENT_PASS`: raw file event đúng path/Pod.
- `DETECTION_PASS`: rule được cấu hình cho scenario tạo finding.
- `DELIVERY_PASS`: finding tới channel đúng deadline.
- `NOT_APPLICABLE`: policy không định phát hiện writes vào scratch.
- `FAIL`: missing expected signal ở một tầng đã cam kết và có evidence.

## 45. Lab E — So khớp API audit và process event bằng Pod UID

> **Loại:** phân tích dữ liệu tổng hợp/offline, không cần quyền cluster-admin hoặc đọc audit logs production.

### 45.1. Dữ liệu giả lập

```json
{"source":"kubernetes_audit","ts":"2026-12-14T08:00:00Z","verb":"create","resource":"pods/exec","namespace":"detection-lab","pod":"rt-fixture","actor":"lab-user","auditID":"a-100"}
{"source":"runtime","ts":"2026-12-14T08:00:01Z","event":"process_exec","pod_uid":"uid-test-001","container_id":"ctr-a1","comm":"sh","node":"lab-node-1"}
{"source":"pod_inventory","ts":"2026-12-14T08:00:01Z","namespace":"detection-lab","pod":"rt-fixture","pod_uid":"uid-test-001","node":"lab-node-1","image_digest":"sha256:fixture"}
{"source":"alert","ts":"2026-12-14T08:00:04Z","rule_id":"runtime.container_shell.review","pod_uid":"uid-test-001","destination":"validation-queue"}
```

Các records giả lập cho phép so bằng tên/namespace/UID/timestamp; audit example không có Pod UID trực tiếp, nên mapping phải dựa trên inventory với timestamp và confidence. `sha256:fixture` là placeholder không phải digest thật.

### 45.2. Nhiệm vụ

1. Liên kết audit request với Pod inventory, sau đó runtime event qua Pod UID.
2. Xác nhận `t0=08:00:00`, `t4=08:00:04` → end-to-end delivery 4 giây.
3. Xác định giới hạn: API request và process exec không luôn quan hệ 1:1; attach không tạo process mới.
4. Nếu tên Pod được tái sử dụng, có thể xảy ra collision nào?
5. Nếu runtime event thiếu Pod UID, cần lưu nó như UNKNOWN và triage thế nào?
6. Nếu alert có Pod UID khác, kết luận FAIL enrichment/correlation thay vì “có alert là PASS”.

### 45.3. Đáp án

Dùng event identity + time window + Pod UID khi có, không chỉ tên Pod. Test PASS nếu mapping đúng, no duplicates mơ hồ, alert tới đúng destination và không gắn nhầm tenant. Đánh dấu confidence khi join từ metadata không bất biến.
## 46. Lab F — Tính precision, recall và confidence của bộ kiểm

> **Loại:** bài toán offline, không có hành vi tấn công.

### 46.1. Dữ liệu

Bộ canary có 240 thử nghiệm độc lập gồm 30 positive scenarios và 210 negative controls. Sau khi gán nhãn theo action records: TP=24, FN=6, FP=14, TN=196.

### 46.2. Hãy tính

1. Tổng detector alerts.
2. Precision của các alerts.
3. Recall trên những scenarios cần báo.
4. False positive rate.
5. Điều gì xảy ra nếu một rule mới tạo TP=27, FN=3, FP=45, TN=165?
6. Tại sao kết quả chưa đủ để chứng minh runtime detector phát hiện mọi tấn công thực tế?

### 46.3. Đáp án

- Alerts = TP+FP = `24+14=38`.
- Precision = `24/38 ≈ 63,2%`.
- Recall = `24/30 = 80%`.
- FPR = `14/210 ≈ 6,7%`.
- Rule mới: recall `27/30=90%` nhưng precision `27/(27+45)=37,5%`; tăng recall đổi lấy nhiều noise.
- Chỉ kiểm tập giả lập/hành vi đã chọn và dependent platform version. Không extrapolate sang attack paths/tenants chưa test.

### 46.4. Phần nâng cao

Phân nhóm results theo production/staging, short-lived Job, Linux kernel cohort, namespaces và rule version. Một aggregate tốt có thể che critical scenario còn FN. Yêu cầu nhóm lập quyết định GO/HOLD theo **critical FN** chứ không chỉ toàn cục.

## 47. Lab G — Ước tính chi phí khi tăng/giảm event ingest

> **Loại:** tính toán offline; không yêu cầu truy cập billing hoặc cluster.

### 47.1. Số liệu giả lập

```text
Nodes                         = 60
Sensor CPU average            = 80mCPU / node
Sensor RSS                    = 160MiB / node
Raw events per day            = 3,000,000
Average event size            = 0.9 KiB
Effective index storage ratio = 2.5 x raw
Hot retention                 = 14 days
Alerts per day                = 300
Median analyst handling time  = 4 minutes
```

### 47.2. Yêu cầu

1. Tổng agent CPU equivalents và resident memory.
2. Raw telemetry GiB/ngày.
3. Indexed equivalent GiB/ngày.
4. Hot retention GiB trước headroom/snapshot/replicas khác.
5. Analyst-hours/ngày nếu mọi alert cần review.
6. Hệ quả của việc tăng cardinality bằng Pod UID label.
7. Thiết kế phương án giảm 25% total cost **không cắt high-severity canary coverage**.

### 47.3. Đáp án

- CPU = `60×0.08 = 4,8 vCPU` steady usage.
- RAM = `60×160 = 9.600MiB ≈ 9,38GiB`.
- Raw = `3.000.000 × 0,9KiB ≈ 2,57GiB/ngày`.
- Indexed equivalent = `2,57×2,5 ≈ 6,44GiB/ngày`.
- 14 ngày ≈ `90,1GiB`.
- Analyst time = `300×4/60 = 20 giờ/ngày`.

### 47.4. Giải pháp kiểm được

Dedupe duplicate event forwarding, loại bỏ high-cardinality metric labels, tier retention cho low-risk/raw data, tune rule theo contextual IDs và giảm non-actionable pages. Trước/sau phải so **event drops, critical test recall, p95 latency, triage hours, ingest bill**. Chưa có unit pricing thì chỉ báo resource quantities, không bịa tổng tiền.

## 48. Lab H — Test sampling và khả năng mất sự kiện hiếm

> **Loại:** mô phỏng thống kê offline, không tắt monitoring thật.

### 48.1. Tình huống

Một platform cân nhắc random sampling 10% events ở sensor để giảm ingest. Trong test set, hành vi A xuất hiện 1 lần/ngày, hành vi B 100 lần/ngày.

### 48.2. Câu hỏi

- Nếu mỗi sự kiện được sample độc lập với xác suất 10%, xác suất **thấy ít nhất một event A** là bao nhiêu?
- Với 100 lần B, xác suất thấy ít nhất một là bao nhiêu?
- Tại sao giải pháp có vẻ “vẫn nhìn thấy B” nhưng không an toàn cho A?
- Có nên dùng sampling trên mọi event class, kể cả runtime socket access?
- Những metrics nào chứng minh sampling không tạo blind spot?

### 48.3. Đáp án

- A: `10%`.
- B: `1 − (0,9)^100 ≈ 99,9973%` (giả thiết độc lập).
- Một event hiếm có khoảng 90% khả năng bị bỏ khi sample 10%; do đó random sampling có thể che high-impact one-off action.
- Giữ critical event classes unsampled, sample high-volume benign signals nếu đã có threat review và regression tests.
- Đo test recall từng scenario/cohort, raw vs accepted counters, sampling configuration, event drops và alert delivery.

### 48.4. Đề xuất thay sampling mù

Scope theo workload sensitivity, dedupe tương quan, feature/event categorization, tổng hợp counters low-risk, throttle benign repetitive events theo rule, nhưng vẫn giữ các event cần reconstruct vụ việc.

## 49. Lab I — Tabletop: sink chậm và agent bị mất metadata

> **Loại:** diễn tập giả lập để kiểm availability và runbook, không ngắt SIEM production.

### 49.1. Kịch bản

Một thay đổi forwarder khiến queue tăng từ 5.000 lên 1.000.000 events, p99 delivery latency từ 20 giây lên 15 phút. Node sensor Pods vẫn Ready, nhưng các Job ngắn hạn mất Pod metadata vì enrichment cache TTL 30 giây. SOC không nhận critical alerts đúng thời gian.

### 49.2. Nhiệm vụ nhóm

1. Xác định từng tầng: capture, agent queue, forwarder, sink/parser, rule engine, route.
2. So event-time và ingest-time để đo backlog age.
3. Kiểm dropped, filtered, retried, duplicate và parser rejects.
4. Phân biệt healthy agent readiness với pipeline SLO fail.
5. Quyết định containment/rollback theo change ticket và event loss evidence.
6. Xác định cách giữ alerts critical không bị block bởi low-severity noisy queue.
7. Tăng metadata cache/replay mapping có thể gây chi phí/privacy gì?
8. Ghi known unknowns và phạm vi incidents đang mất visibility.
9. Kiểm sau rollback bằng canary Job ngắn hạn trên node được chọn.
10. Đề xuất health alert độc lập cho queue age, event drops, missing Pod UID và alert route.

### 49.3. Đáp án

Không có lý do tắt rules để queue nhỏ đi nếu nguyên nhân là parser/backpressure. Ưu tiên khôi phục đúng pipeline, buffer theo data safety, preserve evidence, giảm noisy input có kiểm soát và report gap. Re-test end-to-end: raw event, metadata join, finding, delivery trong SLO.

### 49.4. Về chi phí

Buffer tăng có thể tiêu thụ disk/RAM và tăng retention of sensitive events; phải có maximum spool, encryption, permissions, overflow policy và stop/rollback conditions.

## 50. Lab J — Ra quyết định GO/HOLD cho phiên bản runtime sensor mới

> **Loại:** đánh giá dữ liệu giả lập, không deploy vào production.

### 50.1. Báo cáo canary

```text
Target environment             = Kubernetes Linux production
In-scope nodes                 = 80
Sensor deployed nodes          = 80
Live canary tests executed     = 70 / 80 nodes
Critical test recall           = 89% (historical 98%)
High-severity false positives  = +35% vs baseline
Capture drop ratio p95         = 0.8% (budget 0.3%)
Ingest latency p95             = 54s (budget 60s)
Agent CPU p95/node             = 180m (budget 150m)
App latency p95                = +3% (budget +5%)
Alert routing                  = PASS in tested cohorts
Windows / sandbox coverage     = NOT TESTED
Privacy redaction              = PASS on fixtures
```

### 50.2. Nhiệm vụ

- Chọn GO, HOLD hoặc ROLLBACK nếu đã deploy.
- Chỉ ra lý do một chỉ số latency PASS không bù được các chỉ số khác FAIL.
- Phân biệt 80/80 sensor present với 70/80 nodes có live test evidence.
- Xác định metrics cần kiểm trong 10 nodes chưa được test.
- Lập hypothesis về tăng CPU/drop sau cập nhật rule set.
- Đề xuất một plan canary mới sau tuning và rollback condition.
- Xác định owner/security approver và evidence IDs.

### 50.3. Đáp án

**HOLD**, vì critical recall suy giảm, drop ratio vượt budget, agent CPU vượt guardrail, false positives tăng và 10/80 nodes chưa test. Nếu phiên bản mới đã gây tác động production đáng kể, cân nhắc **ROLLBACK** qua approved runbook.

### 50.4. Kế hoạch sửa

Đọc sensor attach/drop metrics, rule changes, event volume cohorts, parser/queue, node kernel versions. Tối ưu không bỏ critical signals; test toàn cohort, đảm bảo recall/CPU/drop/latency/tracing privacy cùng đạt trước promote.
## 51. Troubleshooting: khi test không tạo alert như kỳ vọng

Không sửa bằng cách bật toàn bộ logging, tăng agent privileges hoặc chạy exploit. Xác định tầng đầu tiên có evidence bị thiếu.

| Triệu chứng | Giả thuyết | Bước xác minh |
|---|---|---|
| Agent Pod Ready nhưng không có process events | BPF attach/driver lỗi, event filter chặn | Agent health/attach metrics, safe canary |
| Chỉ thiếu events trên một node pool | DaemonSet selector/taint/OS mismatch | Independent node inventory và actual Pods |
| Canary `kubectl exec` không thấy API actor | Audit policy/backend không ingest | Audit collection, subresource request metadata |
| API audit thấy exec nhưng process sensor không thấy | Hook/filter/short-lived exec/CRI mapping | Runtime canary, node/kernel/agent logs |
| Process event có nhưng Pod UID `unknown` | Metadata enrichment/caching delay | Container ID, cache TTL, Job lifetime |
| Raw events vào collector nhưng không rule match | Schema drift, disabled rule, wrong filter | Rule version/field mapping, fixture replay |
| Finding có nhưng SIEM không nhận | Forwarder/queue/broker/parser | Queue lag, retries, sink reject counters |
| SIEM có alert nhưng on-call không nhận | Routing/dedup/suppression/channel config | Synthetic alert to test channel |
| Alert đến 15 phút trễ | Backpressure/batching/clock skew | Event vs ingest vs route timestamps |
| Chỉ test `/tmp` file-write không có finding | Rule không giám sát scratch writes | Kiểm rule scope, raw file event |
| Nhiều FP khi process shell | CI/probe/init scripts dùng shell hợp lệ | Review parent, image digest, SA, windows |
| Events tăng 20× sau agent update | New hooks, duplicate ingest, filter change | Version diff, event-class breakdown |
| Agent CPU/memory tăng mạnh | High event rate/cardinality/cache | CPU profiles, maps/queues, cgroup metrics |
| Dropped counter luôn zero | Metric thiếu/disabled hoặc thực sự zero | Counter semantics và independent canary |
| Windows node không có eBPF event | Linux eBPF không hỗ trợ Windows | Native Windows/platform telemetry |
| gVisor/Kata thiếu host process context | Sandbox boundary làm host visibility khác | Runtime-specific sensor support |
| HostNetwork traffic không gắn Pod | NAT/process identity mapping thiếu | Network namespace/cgroup/CNI metadata |
| Alert duplicate nhiều lần | At-least-once retries, missing event ID | Dedup key, timestamp/source, broker retries |
| Parser thất bại với new field | Schema version mismatch | Parser errors, sample event schema |
| Retention không đủ để truy incident 45 ngày | Policy chỉ giữ 14 ngày | Archive tiers, legal hold/risk review |
| GPU node mất telemetry sau driver upgrade | Node kernel/vendor changes | Agent attach/host compatibility, canary |
| Rule chỉ báo trên staging, không production | Config divergence, allowlist too broad | Rule checksum, API audit, deployment policy |
| Health alert không phát khi sink down | Heartbeat lấy từ nguồn chung đã bị lỗi | Independent synthetic probes và out-of-band route |

### 51.1. Runbook 10 bước

1. Xác nhận test ID, ground truth, scope và target deadline.
2. Xác nhận action thật đã xảy ra, không chỉ dry-run hoặc command malformed.
3. Kiểm Node/Pod/ServiceAccount identity và container/image digest.
4. Kiểm platform support, sensor presence và attach/health.
5. Kiểm raw event tại nguồn: event category, timestamp, container ID.
6. Kiểm enrichment: Pod UID/namespace/node actor và confidence.
7. Kiểm forwarder/queue/retry/drop/parser/sink ingestion.
8. Kiểm rule enabled/version, suppressions, severity và expected match fields.
9. Kiểm alert routing/ack + response workflow.
10. Sửa **đúng tầng**, lặp lại positive/negative tests và ghi coverage/cost delta.

### 51.2. Không tự suy do thiếu một record

Một canary có thể không đạt vì test Pod image không pull, RBAC exec deny, namespace lab thiếu policy, cluster audit level không hỗ trợ hoặc rule cố ý exclude `/tmp`. Chỉ ghi **DETECTION FAIL** khi hành vi mục tiêu thực hiện và toàn bộ preconditions hợp lệ. Những trường hợp khác ghi `TEST_SETUP_FAIL` hoặc `NOT_APPLICABLE`.

### 51.3. Chứng cứ cần bảo vệ

Logs và SIEM records có thể chứa tên dịch vụ nội bộ, identities và command paths; dùng sanitized references, access-controlled evidence store và retention chính thức, không paste token hoặc raw Secret vào tickets.

## 52. Checklist nghiệm thu độ bao phủ và chi phí runtime monitoring

### 52.1. Phạm vi và threat model

- [ ] Có danh sách scenarios theo tài sản và mức độ rủi ro.
- [ ] Mỗi scenario có expected data sources, rule ID, test ID và owner.
- [ ] Phân biệt sensor presence, visibility, detection, delivery và response.
- [ ] Đã tách Linux/Windows, GPU/sandbox/serverless/short-lived cohorts.
- [ ] Có independent Node/Pod inventory làm mẫu số coverage.
- [ ] Các trường hợp unsupported/unknown/not-tested không bị tính PASS.
- [ ] Đã xác định controls phòng ngừa tương ứng (PSS, RBAC, image trust, secrets, NetworkPolicy).

### 52.2. Sensor và telemetry pipeline

- [ ] Sensor DaemonSet được cấp quyền đúng trong system namespace.
- [ ] Node/kernel/runtime/sensor compatibility được kiểm với phiên bản thực.
- [ ] Agent image/signature/provenance và config/rule checksum được ghi nhận.
- [ ] Event capture còn hoạt động sau kernel/runtime upgrades.
- [ ] Có test direct API audit và process event khi scenario yêu cầu.
- [ ] Pod UID/container ID/image digest enrichment đủ dùng để điều tra.
- [ ] Short-lived Jobs được test, không chỉ Deployments dài hạn.
- [ ] Có counters/rate cho captured, dropped, filtered và sampled (nếu supported).
- [ ] Có queue depth/oldest age/retry/parser rejects và delivery ack.
- [ ] Alert khi agent down/attach failure/coverage gap hoặc sink không khỏe.
- [ ] Có pipeline recovery và queue overflow policy đã được duyệt.
- [ ] Không dùng average-only khi p95/p99 có giá trị vận hành.

### 52.3. Detection quality

- [ ] Có ground-truth records trước khi test.
- [ ] Positive canaries chỉ tạo harmless synthetic actions.
- [ ] Có negative controls để đo FP.
- [ ] Tính TP/FP/FN/TN/precision/recall trên test set đã gán nhãn.
- [ ] Không suy production recall từ alerts alone.
- [ ] Rule changes được kiểm CI, canary, regression và rollback.
- [ ] Không có blanket allowlist/suppression không expiry.
- [ ] Alerts quan trọng có Pod UID/actor/rule ID/evidence link.
- [ ] Routes critical alerts đến người chịu trách nhiệm đúng SLO.
- [ ] Analyst triage và emergency response đã tabletop.
- [ ] Không cho automated response destructive chỉ dựa low-confidence signals.

### 52.4. Chi phí và hiệu năng

- [ ] Đo agent CPU/memory/node pressure trên representative workload.
- [ ] Có canary A/B kiểm p95 app latency và startup/job duration.
- [ ] Event rate, average event size và bytes/day được đo thực.
- [ ] SIEM ingest, index expansion, query và retention bills được đối chiếu.
- [ ] Metrics labels không dùng command line/Pod UID/cardinality không cần.
- [ ] Đã tính triage minutes và engineering maintenance.
- [ ] Có cost per verified high-priority scenario hoặc chi phí theo rule family.
- [ ] Không random sample rare critical events khi chưa được risk review.
- [ ] Mọi tối ưu cost đều có trước/sau accuracy/drop/latency evidence.
- [ ] Retention tiers có mục tiêu, legal review và xóa đúng hạn.
- [ ] Budget/guardrails và owner được ghi cụ thể.

### 52.5. Privacy, trust và governance

- [ ] Không capture raw Kubernetes Secrets, live tokens hay customer payloads không cần.
- [ ] Redaction fixtures được test trước khi lưu/index.
- [ ] In transit/at rest encryption, SIEM RBAC và audit of access hoạt động.
- [ ] Vendor/agent privileges, host mounts và ServiceAccount RBAC được review.
- [ ] Không để application teams patch privileged monitoring DaemonSet.
- [ ] Có cluster audit hoặc nguồn độc lập giúp phát hiện sensor tampering.
- [ ] Incident evidence có chain-of-custody, expiry/hold đúng policy.
- [ ] Detection coverage gaps có owner, deadline, compensating controls.
- [ ] Có change approval khi giảm logging/retention/alert severity.
- [ ] Không tạo/exfiltrate/print credentials trong lab.

### 52.6. Release, phục hồi và duy trì

- [ ] Canary trên node/kernel/runtime cohorts quan trọng đạt.
- [ ] CI policy/rule tests PASS và approved rule artifact version được pin.
- [ ] Live end-to-end critical canaries tới validation queue đúng deadline.
- [ ] Agent/sink failure simulation được làm **trong lab**, không gây outage production.
- [ ] Node pool mới được kiểm inventory→sensor→event→alert.
- [ ] Có rollback/safe degradation plan và stop conditions.
- [ ] Có schedule regression khi Kubernetes/kernel/CRI/CNI/SIEM upgrades.
- [ ] Dashboard phân biệt ZERO_OBSERVED vs NO_SENSOR vs UNKNOWN.
- [ ] Báo cáo GO/HOLD/ROLLBACK có người phê duyệt và evidence IDs.
- [ ] Không gọi “100% detection coverage” chỉ vì agent Pods Ready.

## 53. Mẫu hồ sơ kiểm chứng detection coverage và operational cost

```text
RUNTIME-MONITORING-REVIEW-ID:
Service / environment / team owner:
Threat model / prioritized scenario catalog:
Cluster / region / platform:
Node inventory (source, timestamp):
Linux / Windows / sandbox / GPU cohorts:
Supported vs unsupported sensor coverage:
Sensor name / deployment version / artifact digest:
Kernel / runtime / CNI versions:
Sensor RBAC / host capabilities / security review:
Rule set digest / parser schema / config version:
Kubernetes audit level and backend:
Network/flow logging sources:
Raw event privacy classification / redaction config:
Pod UID / container ID enrichment confidence:
Event capture/filtered/sample/drop definitions:
Backpressure queue depth / oldest event age:
Event ingest latency p50/p95/p99:
Alert route latency / delivery success:
On-call acknowledgement / response SLO:
Positive test IDs / exact scope / run times:
Negative test IDs / exact scope / run times:
Ground truth source and reviewer:
TP / FP / FN / TN / precision / recall:
Coverage gaps / NOT TESTED / UNKNOWN cohorts:
Last successful end-to-end canary:
Agent CPU average/p95 and RAM:
Application SLO impact (A/B canary):
Events/day / average bytes/event:
SIEM ingest GiB/day / indexed storage factor:
Hot/warm/cold retention and deletion controls:
Forwarder/broker network and retry cost:
Analyst alerts/day / minutes per triage:
Monthly engineering/maintenance effort:
Unit prices and cost assumptions:
Data privacy and evidence access controls:
Required exceptions (owner / scope / expiry):
GO / HOLD / ROLLBACK decision:
Security, platform and SRE approvers:
Rollback and incident handling runbook:
Evidence links / checksums / next review date:
```

### 53.1. Nguyên tắc điền

Điền `UNKNOWN` thay vì đoán; không coi "zero alerts" là 100% coverage. Chỉ gắn `VERIFIED` khi có test ID, timestamp, sensor/rule/platform version và saved evidence. Dữ liệu về chi phí phải ghi đơn giá/billing period, tránh báo con số giả làm chi phí thực.

### 53.2. Evidence đủ để người khác lặp lại

Một reviewer độc lập cần biết hành động nào được chạy (harmless), context, image/Pod UID, rule version, destination, result và điều kiện vượt/không vượt. Không lưu token, full process env hoặc unredacted forensic data trong hồ sơ.

### 53.3. Quyết định

- **GO:** critical scenarios đã verified theo cohort, event loss/latency và app overhead trong budget, routing/triage chạy được, privacy controls đạt.
- **HOLD:** có unsupported/unverified sensitive cohort, critical FN, missing pipeline metrics hoặc cost/outage quá ngưỡng.
- **ROLLBACK:** update làm suy coverage, mất alert delivery, vi phạm privacy hoặc gây host/app outage; thực hiện qua approved change/incident runbook.
## 54. Câu hỏi tự đánh giá kèm đáp án

**Câu 1.** Vì sao `DaemonSet ready/desired=100%` chưa chứng minh detection coverage 100%?  
**Đáp án:** Chỉ xác nhận Pods được mong muốn đang Ready; nodes không match selector, attach failure, event loss, rule và alert routing chưa được kiểm.

**Câu 2.** Kể tên năm lớp coverage.  
**Đáp án:** Sensor presence, event visibility, detection, alert delivery và response.

**Câu 3.** Tại sao cần Node inventory độc lập với DaemonSet desired count?  
**Đáp án:** Nodes bị loại bởi selector/taints vẫn nằm trong phạm vi bảo vệ nhưng không được DaemonSet đếm.

**Câu 4.** API audit khác runtime process sensor thế nào khi chạy `kubectl exec`?  
**Đáp án:** Audit xác định API caller/request; runtime sensor có thể thấy process exec trong container, nhưng không tự giải thích mọi API intent.

**Câu 5.** Audit có ghi mọi lệnh bên trong phiên interactive shell không?  
**Đáp án:** Không; nó không phải session recording. Shell built-ins có thể không sinh process mới.

**Câu 6.** `kubectl get pod` có là test dương tính của rule shell không?  
**Đáp án:** Không; là negative control cho rule shell nhưng có thể có API read audit event.

**Câu 7.** Vì sao file-write trong `/tmp` không có alert chưa chắc detector lỗi?  
**Đáp án:** Rule có thể chỉ áp cho sensitive files; expected alert phải dựa policy scope.

**Câu 8.** TP=16, FP=12, FN=4 thì precision/recall?  
**Đáp án:** Precision 16/28 ≈ 57,1%; recall 16/20 = 80%.

**Câu 9.** Production recall có tính được chỉ từ alerts đã nhận không?  
**Đáp án:** Không; missing alerts/FNs cần independent ground truth/canaries.

**Câu 10.** Event filtered và event dropped khác nhau ở đâu?  
**Đáp án:** Filter là loại bỏ có chủ đích; drop là mất ngoài dự kiến. Cả hai ảnh hưởng visibility nhưng metric semantics khác.

**Câu 11.** `dropped=0` có chứng minh zero loss?  
**Đáp án:** Không nếu counter không đo đủ stages hoặc instrumentation thiếu; cần end-to-end verification.

**Câu 12.** Vì sao latency cần p95/p99?  
**Đáp án:** Queue bursts có thể gây latency dài dù trung bình thấp.

**Câu 13.** Khi event-time/ingest-time sai lệch lớn phải làm gì?  
**Đáp án:** Kiểm queue, retries, parser và clock skew/time sync.

**Câu 14.** Tại sao không dùng `pod_uid`, `pid` và raw arguments làm mọi metric labels?  
**Đáp án:** Cardinality/chi phí rất cao, có thể lộ dữ liệu. Giữ trong structured events được bảo vệ khi thực sự cần.

**Câu 15.** Agent trung bình 100mCPU trên 50 nodes tương đương CPU bao nhiêu?  
**Đáp án:** 5 vCPU steady equivalents, chưa tính burst/scheduler opportunity cost.

**Câu 16.** Vì sao ingest bill giảm chưa chắc TCO giảm?  
**Đáp án:** Có thể tăng analyst time, query effort và chi phí sự cố do mất evidence.

**Câu 17.** Có nên uniform sample 1/100 mọi event high-risk hiếm?  
**Đáp án:** Không mặc định; có thể bỏ one-off attacks, cần policy theo event class và risk.

**Câu 18.** Tại sao wildcard shell allowlist nguy hiểm?  
**Đáp án:** Có thể che unexpected shell ở sensitive Pods; dùng identity, image digest và scoped exceptions.

**Câu 19.** Rule được ký có chắc logic chính xác không?  
**Đáp án:** Không; phải kiểm tests, schema và pipeline live.

**Câu 20.** Sensor host-level cần security review vì sao?  
**Đáp án:** Có thể cần eBPF/host permissions và thấy nhiều Pods; compromised sensor có blast radius lớn.

**Câu 21.** Khi một node pool thiếu sensor, ghi “zero incidents” có hợp lệ?  
**Đáp án:** Không; phải ghi NOT COVERED/UNKNOWN và controls bù trừ.

**Câu 22.** Pod bị xóa trước khi enrichment có thể gây vấn đề gì?  
**Đáp án:** Event thiếu Pod UID/owner mapping; cần source metadata/caches và confidence flags.

**Câu 23.** Suppression khác filter tại sensor?  
**Đáp án:** Suppression có thể giữ forensic finding nhưng không page; filter capture có thể xóa evidence gốc.

**Câu 24.** Server dry-run Pod privileged có kiểm runtime process event không?  
**Đáp án:** Không; nó không tạo process, chỉ test API/admission và phải ghi riêng.

**Câu 25.** Điều kiện GO tối thiểu?  
**Đáp án:** Critical canaries/negative controls đạt theo cohort, drops/latency/overhead trong budget, alert route/triage và privacy/RBAC hoạt động, rollback sẵn sàng.

## 55. Thuật ngữ trọng tâm

- **Runtime monitoring:** quan sát hành vi sau khi workload chạy.
- **Sensor/agent:** thu sự kiện từ node, runtime, API hoặc network.
- **eBPF:** cơ chế Linux hỗ trợ programs ở kernel hooks có kiểm chứng; hỗ trợ phụ thuộc phiên bản/kernel.
- **Syscall telemetry:** sự kiện hệ thống không tự mang business meaning.
- **Kubernetes audit:** thông tin requests của API theo audit policy/backend.
- **Process exec event:** record về process execution; không tương đương shell transcript.
- **Pod UID:** danh tính riêng của một Pod object.
- **Container ID/cgroup:** metadata liên kết process/container/node.
- **Enrichment:** bổ sung Pod UID, namespace, owner, image digest cho event.
- **Ground truth:** kết quả đúng được định nghĩa độc lập với detector.
- **Canary:** thử nghiệm an toàn có ID và expected outcome.
- **Positive/negative tests:** hành vi nên tạo/không nên tạo finding.
- **TP/FP/FN/TN:** các ô confusion matrix.
- **Precision:** TP/(TP+FP).
- **Recall:** TP/(TP+FN).
- **False positive rate:** FP/(FP+TN).
- **Coverage:** phần phạm vi có evidence đạt các tầng đã định.
- **Event loss:** sự kiện mất ngoài chủ định trong capture/transport/sink.
- **Sampling:** chỉ giữ một phần events theo policy.
- **Backpressure:** producer tạo events nhanh hơn downstream xử lý.
- **Event time / ingest time:** thời điểm hành vi xảy ra / backend nhận.
- **Alert delivery:** finding được chuyển đến đúng đích.
- **p95/p99:** percentile latency hoặc resource usage.
- **Cardinality:** số time series distinct do tổ hợp labels.
- **Structured event:** record có fields để correlation và forensic.
- **SIEM:** hệ thống quản lý và phân tích security events.
- **Deduplication:** loại/tránh đếm sự kiện lặp.
- **Suppression:** giảm/không gửi alert theo scope/time mà có thể vẫn giữ event.
- **Rule-as-code:** source-control, review và test detection rules.
- **TCO:** tổng chi phí agent, network, storage, analytic và nhân lực.
- **Retention tiers:** các tầng hot/warm/cold storage theo mục đích.
- **SLO/error budget:** mục tiêu đo được và mức sai lệch cho phép.
- **On-call triage:** quy trình tiếp nhận/phân loại cảnh báo.
- **PSS/PSA/RBAC:** lớp phòng ngừa khác với detection.
- **JIT/break-glass:** truy cập đặc biệt có giới hạn thời gian/được audit.
- **Blind spot:** nhóm tài sản/hành vi thiếu tín hiệu đáng tin.
- **Defense in depth:** kết hợp prevention, detection và response.

## 56. Tài liệu tham khảo chính thức

Dùng tài liệu theo **Kubernetes, kernel, CRI, sensor và SIEM versions thực tế**, không suy mặc định metric names:

- Kubernetes — Auditing: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Kubernetes — Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Security Context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Debug Running Pods: https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/
- Kubernetes — Ephemeral Containers: https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/
- Falco documentation: https://falco.org/docs/
- Tetragon documentation: https://tetragon.io/docs/
- Tracee documentation: https://aquasecurity.github.io/tracee/
- OpenTelemetry Collector: https://opentelemetry.io/docs/collector/
- OpenTelemetry Logs Data Model: https://opentelemetry.io/docs/specs/otel/logs/data-model/
- Prometheus Metric Types: https://prometheus.io/docs/concepts/metric_types/
- Prometheus Naming/Labels: https://prometheus.io/docs/practices/naming/
- MITRE ATT&CK Containers Matrix: https://attack.mitre.org/matrices/enterprise/containers/
- NIST SP 800-137 — Information Security Continuous Monitoring: https://csrc.nist.gov/pubs/sp/800/137/final

Các metric names như `sensor_dropped_total`, rule IDs, fixture paths, cost factors và SLO thresholds trong bài **chỉ là giả định minh họa**. Phải đối chiếu schema thật và testing evidence của sản phẩm trước khi dùng vào production.

## 57. Tổng kết: độ bao phủ phải được thử, chi phí phải được đo

Runtime monitoring đáng tin không đồng nghĩa một dashboard có nhiều dấu xanh. Cần chứng minh chuỗi **hành vi → cảm biến → metadata → forwarder → rule → alert → người xử lý** với test ID, timestamps và cách đo nhất quán.

Mười nguyên tắc cần nhớ:

1. **Định nghĩa coverage đúng:** sensor presence, event visibility, rule detection, alert delivery và response là các lớp khác nhau.
2. **Chọn kịch bản ưu tiên:** đo theo hành vi rủi ro và nhóm workload/node quan trọng, không theo tổng số rules.
3. **Có ground truth:** positive canaries, negative controls, deadline, Pod UID và test ID.
4. **Dùng nguồn độc lập:** API audit cho actor/request; runtime sensor cho process/file; network và app context khi cần.
5. **Không che khoảng trống:** unsupported, unknown, sensor down khác “không có tấn công”.
6. **Đo chất lượng và độ trễ:** TP/FP/FN/TN, recall/precision, drops và p95/p99 delivery.
7. **Tính TCO:** CPU/RAM agent, network, SIEM ingest/index/retention, query, analyst và engineering.
8. **Tối ưu có guardrail:** dedupe/noise/cardinality/retention trước khi sample rare critical events.
9. **Bảo vệ sensor và dữ liệu:** privileged trust, image signing, RBAC, redaction, audit và evidence lifecycle.
10. **Kiểm chứng định kỳ:** canary sau kernel/Kubernetes/CRI/CNI/SIEM upgrades và khi có node pools mới.

**Thông điệp cốt lõi:** “Đã cài sensor” chỉ là một tuyên bố về triển khai. “Đã kiểm chứng phát hiện” đòi **test lặp lại được, ground truth, bằng chứng xuyên pipeline và số đo chất lượng/độ trễ/chi phí có thể kiểm toán**. Chi phí vận hành tốt không phải mức chi thấp bằng mọi giá, mà là mức chi duy trì được những khả năng phát hiện quan trọng nhất mà không làm gián đoạn dịch vụ hay thu thập dữ liệu nhạy cảm vượt nhu cầu.












