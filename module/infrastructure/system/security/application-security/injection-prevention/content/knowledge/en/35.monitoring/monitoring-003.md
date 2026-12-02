# Command execution alert: giám sát và cảnh báo thực thi lệnh bất thường để phát hiện injection

> **Chương:** Monitoring  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Trọng tâm:** Command execution alert — thiết kế tín hiệu, quy tắc phát hiện, cảnh báo và quy trình ứng phó khi ứng dụng hoặc workload thực thi tiến trình/lệnh ngoài ý định. Nội dung tập trung vào **OS command injection**, nhưng liên hệ với SQL/NoSQL, LDAP, XPath, template, XSS và prompt injection ở chỗ: dữ liệu không tin cậy có thể đi qua nhiều tầng rồi dẫn tới một thao tác thực thi.  
> **Giới hạn:** Cảnh báo hỗ trợ **phát hiện và ứng phó**, không thay thế phòng ngừa bằng API an toàn, input validation theo ngữ cảnh, phân quyền, hạn chế đặc quyền và quản lý mạng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích command execution alert khác **preventive control**, **process audit**, **application log**, **EDR detection** và **incident** thế nào.
2. Xác định các nguồn giám sát lệnh/tiến trình trên Linux, Windows, container/Kubernetes và tại API gọi process của ứng dụng.
3. Đề xuất schema sự kiện tập trung vào **executable, parent process, argv có chọn lọc, service identity, host/container, policy decision, request/trace correlation** mà không làm lộ secrets.
4. Thiết kế tín hiệu có độ tin cậy cao: web service không được phép spawn shell; executable/command-template ngoài allowlist; bất thường về parent-child, user, working directory, tần suất, network follow-up.
5. Phân biệt **detection intent** với chữ ký chuỗi dễ né; hiểu false positive, false negative, sampling, thiếu telemetry và khả năng kiểm soát của kẻ tấn công.
6. Viết ví dụ policy wrapper và event logger cho `Node.js`, minh họa các quy tắc detection bằng Sigma-style và PromQL; hiểu các giả định cần điều chỉnh khi đưa vào production.
7. Thiết lập severity, correlation, deduplication, routing, escalation, containment và forensics mà không hành động tự động gây hại vô ý.
8. Xây ma trận test bằng process simulator/fixture an toàn, negative tests, validation trên Linux/Windows/container và checklist vận hành.

## 1. Command execution alert là gì?

**Command execution alert** là thông báo có ngữ cảnh được tạo khi một hệ thống quan sát thấy việc thực thi lệnh hoặc tiến trình **đáng ngờ so với chức năng và chính sách được phép**. Một alert hữu ích trả lời:

- **Chuyện gì xảy ra?** Một process được tạo, một API shell được gọi, hay một policy đã chặn một execution attempt?
- **Ở đâu?** Dịch vụ, máy chủ, container, pod, phiên bản deploy, môi trường và workload identity.
- **Ai/điều gì khởi phát?** Parent process, service account, request/trace hoặc job ID nếu có thể liên kết đáng tin cậy.
- **Bất thường vì sao?** Executable không thuộc policy, shell xuất hiện từ HTTP worker, tần suất tăng, thực thi ở thư mục lạ, quyền cao bất thường.
- **Đã xảy ra hậu quả gì?** Attempt bị từ chối trước spawn, process thực sự chạy, có child/connection đáng ngờ, exit status, tài nguyên bị thay đổi.
- **Cần làm gì?** Xác minh nguồn, phạm vi, mức độ khẩn cấp, phân công responder và hành động hạn chế rủi ro.

Không nên coi **bất kỳ process mới nào** cũng là incident: web server, image processor, build worker, backup, cron, job queue và hệ thống vận hành đều có thể chạy process hợp lệ. Ngược lại, một process khởi chạy thành công **chưa chắc** đã tạo alert nếu sensor hoặc correlation thiếu.

### 1.1. Ví dụ tình huống

Một API tạo thumbnail chỉ được phép gọi một executable xử lý ảnh từ đường dẫn cố định. Hệ thống thấy HTTP worker cố chạy một **shell interpreter** không thuộc allowlist, hoặc gọi executable từ vị trí bất ngờ.

Điều cần xác minh không chỉ là command line có ký tự `;`, `|` hay `&&`. Một dấu `&` có thể xuất hiện trong tên file hợp lệ, và attacker có thể dùng cách khác không cần metacharacter quen thuộc. **Tín hiệu mạnh hơn** là: một service có contract rõ ràng “không bao giờ chạy shell” nhưng đã có **process creation event** đi ngược contract ấy.

### 1.2. Monitoring không giống prevention

| Lớp | Câu hỏi | Cơ chế |
|---|---|---|
| Prevention | Có cho phép dữ liệu chọn executable/arguments/capability không? | Fixed executable, argv tách biệt, `shell=false`, allowlist options, least privilege |
| Validation | Input có hợp business grammar không? | ID/enum/path/size constraints, authz |
| Runtime enforcement | Workload có được phép spawn process này không? | OS/container isolation, seccomp/AppArmor/SELinux/Windows application control khi phù hợp |
| Telemetry | Process/attempt nào đã xảy ra? | API wrapper events, OS process creation logs, EDR/eBPF/audit |
| Detection | Sự kiện nào trái baseline/policy? | Quy tắc context-aware, threshold, correlation |
| Alerting | Ai cần phản ứng khi nào? | Severity, routing, dedupe, SLA, runbook |
| Response | Ngăn lan rộng và xác minh impact ra sao? | Triage, isolate, rotate scoped secrets, incident handling |
| QA | Chính sách/detection có hoạt động không? | Safe tests, replay fixtures, coverage/latency metrics |

**Bất biến:** một alert tốt không hợp thức hóa thiết kế cho phép client điều khiển shell. Nếu command API bất an toàn, phải sửa **root cause** chứ không chỉ tăng độ nhạy monitoring.

## 2. Threat model: đường từ dữ liệu không tin cậy tới lệnh

Một đường thực thi thường gồm:

```mermaid
flowchart TD
    A["Untrusted request / file / webhook / queue"] --> B["Controller / worker"]
    B --> C{"Code dùng dữ liệu thế nào?"}
    C -->|"Dữ liệu vào safe API"| D["Fixed executable + argv"]
    C -->|"Ghép thành command source"| E["Shell hoặc interpreter xử lý chuỗi"]
    C -->|"Chọn executable/options trái policy"| F["Unexpected capability"]
    E --> G["Process creation / side effects"]
    F --> G
    D --> H["Legitimate process"]
    G --> I["Process telemetry + app trace"]
    H --> I
    I --> J["Policy + correlation + detection"]
    J --> K["Actionable alert"]
```

### 2.1. Command execution hợp lệ

Ví dụ batch job chạy chương trình chuyển đổi PDF cố định, với arguments theo format đã kiểm soát:

```text
Service: document-worker
Executable: /opt/approved/bin/converter
Arguments: ["--input", "<internal-file-id>", "--output", "<server-output-path>"]
Caller: asynchronous job authorized by application
```

Đây là mẫu **minh họa**, không phải lệnh thực tế để chạy. Nó vẫn cần kiểm tra tool options, path handling và resource quota. Nhưng có thể nằm trong *expected process profile* của `document-worker`.

### 2.2. Command execution bất thường

Một service REST `profile-api` theo thiết kế **không bao giờ** gọi process. Nếu process monitor phát hiện `profile-api → shell`, đây là tín hiệu có độ ưu tiên cao, ngay cả khi command line được redacted hoặc chưa biết attacker payload.

### 2.3. Không chỉ request trực tiếp

Nguồn input có thể là:

- HTTP query/body/path và cookie/header.
- Dữ liệu đã lưu trong database từ người dùng (second-order injection).
- Queue message/event, webhook, CSV/JSON/XML import.
- Tên tệp/path, metadata từ external API.
- Template expression, dynamic code runner hoặc plugin hooks.
- Nội dung ngoài ý định được đưa vào agent/tool execution.

**Request ID có thể vắng mặt** nếu process khởi chạy từ background task nhiều phút sau ingest. Khi ấy dùng job ID, original event ID và data lineage được tạo bởi hệ thống, không giả tạo quan hệ “process này chắc chắn thuộc request X” nếu không có bằng chứng.

### 2.4. Command execution alert không bao phủ mọi injection

SQL injection có thể hoàn toàn nằm trong DB process và **không spawn OS child process**. XSS có thể chạy trong browser; prompt injection có thể tác động một LLM tool workflow; template injection có thể thực thi trong cùng application process. Vì vậy:

- **Command execution alert** bổ trợ, không thay query audit, DOM/XSS telemetry, safe parser checks, prompt/tool authorization.
- Không tuyên bố “không có process alert = không có injection”.
- Tập trung vào **OS-level capability** thực sự có thể quan sát bằng nguồn này.

## 3. Phải định nghĩa rõ “execution attempt”, “spawn” và “observed process”

Ba lớp sự kiện thường bị trộn lẫn:

| Loại sự kiện | Nguồn thường gặp | Ý nghĩa |
|---|---|---|
| `execution_requested` | Wrapper API trước process spawn | Code đã yêu cầu chạy lệnh; có thể bị chặn |
| `execution_denied` | Policy gate hoặc OS enforcement | Yêu cầu bị từ chối theo policy |
| `process_created` / `exec_success` | OS/EDR/audit runtime | Hệ điều hành đã ghi nhận tạo process hoặc chương trình được exec |
| `process_exited` | OS/child process callback | Process kết thúc; exit code/signal |
| `process_network_connection` | Network/EDR correlation | Process có kết nối outbound/inbound, nếu telemetry hỗ trợ |
| `suspicious_execution_alert` | Detection pipeline | Rule quyết định cần báo động, dựa trên một hoặc nhiều events |

### 3.1. Vì sao cần phân biệt?

Một wrapper có thể **ghi attempt và từ chối trước spawn**. Alert severity cao vì input đang cố vượt policy, nhưng không được nói “shell đã chạy thành công”.

Ngược lại, OS event có thể ghi một process được tạo nhưng không biết request nào gây ra. Không tự gán `tenantId` hoặc `userId` chỉ từ timestamp gần nhau; cần **correlation có độ tin cậy và provenance**.

### 3.2. Những điều monitoring có thể bỏ sót

- In-process `eval` hoặc dynamic language execution không tạo OS child.
- Process sensor cài sau khi incident xảy ra.
- Kernel/EDR logs bị mất, sampling, buffer overflow hoặc sensor tắt.
- Short-lived process khởi chạy/kết thúc nhanh, PID reuse hoặc parent process thoát trước khi thu thập.
- Container metadata gắn sau process event, dẫn đến thiếu pod/deployment context.
- Command interpreter chạy qua một binary tên khác hoặc tool cho phép internal execution mà không spawn shell.
- Process được khởi tạo trước khi tracing context gắn vào job.

**Telemetry coverage** phải được đo và giám sát như một tính năng an ninh, không phải giả định luôn đầy đủ.

## 4. Nguồn telemetry cho command execution alert

### 4.1. Instrumentation trong ứng dụng

Một wrapper dùng chung quanh `spawn`/`execFile`/`subprocess.run`/`ProcessBuilder` có thể ghi:

- Service, operation name, approved executable ID/template.
- Request ID/job ID/trace ID do hệ thống tạo.
- Kết quả `allowed`/`denied` và lý do.
- Start/end/exit code, timeout, limit exceeded.
- Số lần gọi và thời gian thực thi.

**Ưu điểm:** context nghiệp vụ tốt, có thể chặn từ sớm, biết policy decision.

**Nhược điểm:** bị bypass nếu developer gọi API tạo process khác, một dependency tự spawn, code bị compromise hoặc process chạy ngoài ứng dụng. Do đó cần **OS-level observation** độc lập.

### 4.2. Linux: audit, eBPF và process monitoring

Nguồn phổ biến:

- **Linux audit framework** khi được cấu hình để ghi những syscalls/process events phù hợp, ví dụ exec transitions.
- **eBPF-based process sensors** hoặc runtime security agent có khả năng theo dõi `execve`/process lifecycle.
- EDR/host telemetry agents.
- Application/systemd/service journal logs, bổ sung ngữ cảnh nhưng không thay syscall/process audit.

Lưu ý kỹ thuật: không có một cấu hình `auditd`, eBPF hook hay agent duy nhất mặc định đầy đủ cho mọi kernel, container hoặc permissions. Những syscalls, namespace, PID, capture limits và event schemas có thể thay đổi theo sản phẩm. **Test trên kernel/runtime được triển khai**.

### 4.3. Windows: process creation và PowerShell telemetry

Trên Windows, có thể dùng:

- Windows Security **Event ID 4688** (*A new process has been created*) khi **Audit Process Creation** được bật; việc ghi command line còn phụ thuộc cấu hình audit riêng.
- **Sysmon Event ID 1** (*Process Create*) nếu Sysmon được cài/cấu hình đúng, thường có richer process metadata.
- PowerShell logging như **Script Block Logging Event ID 4104** nếu được bật và thu thập, để thấy một phần script-level activity.
- EDR sensor metadata, application-control events và lịch sử process tùy deployment.

**Cần kiểm tra trạng thái bật logging, chính sách thu thập, retention và privacy.** Không giả định thấy `4688` đồng nghĩa có full command line, hoặc `4104` là danh sách mọi shell execution; chúng phụ thuộc policy và không thay process observation.

### 4.4. Containers và Kubernetes

Ở containerized workloads, cần liên kết:

```text
host/pod process event
  → container ID
  → pod UID / namespace
  → workload/deployment
  → image digest / service identity
  → node / environment / release
```

Nguồn như Kubernetes API audit logs ghi **Kubernetes API requests** (ví dụ một thao tác liên quan tới `pods/exec`) nhưng **không tự thay thế host/container process creation telemetry**. Có process được tạo trong container mà không hề có Kubernetes `pods/exec` API call.

Ngược lại, người vận hành chạy `kubectl exec` hợp lệ có thể tạo process lạ trong pod; correlation với cluster API audit/authorization và change record giúp giảm false positives, nhưng không nên allowlist bừa mọi session “admin”.

### 4.5. Cloud/serverless runtimes

Một số serverless platforms giới hạn khả năng thấy OS process events hoặc runtime cấm spawn. Trong môi trường đó, ưu tiên:

- Instrumentation tại application/process API.
- Runtime policy/configuration events.
- Provider security logs nếu có và phù hợp.
- Network egress/side effects monitoring.
- Test xem sensor thực sự quan sát được event nào.

**Không tự nhận một EDR/eBPF feature có sẵn trên mọi managed platform.** Nếu không có process-level visibility, cần nêu blind spot và chọn preventive controls phù hợp hơn.

## 5. Mô hình sự kiện tối thiểu: đủ điều tra, ít lộ bí mật

Một sự kiện có chất lượng cần được chuẩn hóa và có nguồn gốc rõ.

| Field | Vai trò | Cảnh báo riêng tư/toàn vẹn |
|---|---|---|
| `event.timestamp` | Thời điểm event do sensor quan sát | Clock skew, timezone, độ chính xác |
| `event.kind` | `requested`, `denied`, `started`, `exited` | Không trộn attempt với success |
| `service.name` | Dịch vụ chịu trách nhiệm | Bản ghi do hạ tầng xác định |
| `deployment.environment` | Prod/staging/dev | Không lấy từ client |
| `host.id` / `container.id` / `pod.uid` | Vị trí runtime | ID do platform cung cấp |
| `process.executable` | Binary path/name quan sát | Không coi basename là identity bất biến |
| `process.entity_id` | Stable process identity nếu sensor có | Tốt hơn PID đơn lẻ |
| `process.pid`, `process.parent_pid` | Process relationship | PID reuse, namespace |
| `process.parent.executable` | Ai khởi tạo process | Có thể mất nếu parent thoát sớm |
| `process.argv_redacted` | Một phần args để điều tra | Có thể chứa mật khẩu, token, PII |
| `process.command_template_id` | Approved operation/template | Do app đặt, không do client chọn |
| `user/actor.id` | Service/user context xác thực | Không suy từ user-controlled header |
| `trace.id`, `request.id`, `job.id` | Correlation | Scope riêng, không tạo liên kết giả |
| `policy.id/version/decision` | Rule và kết quả tại boundary | Cho phép review drift |
| `exit.status` | Kết thúc process | Không chứng minh command không có side effect |
| `rule.id`, `rule.version` | Detection provenance | Dùng để tune/rollback |
| `event.ingest_time` | Khi pipeline nhận event | Đo latency/drop, không nhầm với occurrence |

### 5.1. Event minh họa đã redacted

```json
{
  "event": {
    "kind": "execution_denied",
    "timestamp": "2026-11-30T08:00:00Z"
  },
  "service": {
    "name": "image-api",
    "environment": "production"
  },
  "workload": {
    "identity": "svc:image-api",
    "container_id": "container-example"
  },
  "process": {
    "requested_executable_id": "shell",
    "command_template_id": "unapproved",
    "args_logged": false
  },
  "trace": {
    "id": "trace-example"
  },
  "policy": {
    "id": "image-api-process-v3",
    "decision": "denied",
    "reason_code": "UNEXPECTED_EXECUTABLE"
  }
}
```

Mốc thời gian/IDs trên là **dữ liệu minh họa**. Event này nói một request bị **từ chối**, không nói shell đã chạy. Nếu OS sensor ghi nhận process thực sự tạo ra, nó cần event `process_created` **riêng** và có quy tắc correlation.

### 5.2. Hạn chế ghi raw command lines

`argv` hoặc command line có thể chứa:

- Mật khẩu, API key, session token.
- Access URLs có signed query parameters.
- Tên khách hàng, email, file path chứa PII.
- SQL snippets, thông tin nội bộ.
- Nội dung nhập trực tiếp từ request.

Ưu tiên **template ID, executable allowlist ID, option names/argc, exit code, redaction và bounded hashing** nếu phù hợp. Nếu tổ chức quyết định thu raw args cho incident forensics, cần phân quyền, retention ngắn, encryption và quy trình xử lý dữ liệu nhạy cảm; không dùng raw argv làm Prometheus label hoặc đưa vào public alert message.

### 5.3. Không tin metadata do client tự khai

Một HTTP header `X-Request-Id` do client gửi có thể bị trùng hoặc giả mạo. Gateway nên sinh/validate request ID theo quy tắc của tổ chức; span/trace từ W3C headers có trust-boundary riêng. Actor identity cần được server xác thực, không copy `userId` từ JSON request vào security event mà coi là thật.

### 5.4. Quy định retention và threat model

Quy tắc lưu telemetry cần phân loại dữ liệu:

- Aggregated metrics giữ lâu hơn nếu không chứa PII.
- Process event metadata phục vụ triage theo retention và quyền truy cập.
- Raw command line (nếu có) là dữ liệu nhạy cảm, được hạn chế người xem.
- Forensic exports có chain-of-custody, integrity/hash, thời hạn lưu và quy trình xóa theo policy.

**Không “log mọi thứ” để tạo cảnh báo tốt hơn**: quá nhiều dữ liệu có thể gây lộ bí mật, tăng chi phí và làm alert fatigue.


## 6. Xác định baseline và command policy trước khi viết rule

Một detection chỉ có ý nghĩa nếu biết dịch vụ **được phép làm gì**. Nếu đội vận hành không biết image worker cần binary nào, quy tắc “bất kỳ child process nào cũng bất thường” dễ tạo nhiều false positive.

### 6.1. Process execution inventory

Với mỗi service/workload, mô tả:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Chức năng | Tại sao workload cần thực thi process? |
| Executable | Những binary cụ thể nào cần thiết? Đường dẫn, package/image digest, publisher? |
| Execution API | `spawn`/`execFile`, `subprocess.run`, `ProcessBuilder` hay framework runner? |
| Shell | Có trường hợp hợp lệ cần shell hay không? Nếu không, cấm theo policy. |
| Arguments | Những options nào là cố định, lựa chọn nào nằm trong allowlist? |
| Input | Giá trị nào đến từ request, queue, file metadata? |
| Identity | Process chạy bằng user/service account nào? |
| Runtime | Host/container image/namespace nào? |
| Cardinality | Tần suất thông thường, peak batch, concurrency? |
| Side effects | File system, network, DB, object store, child processes? |
| Owner | Nhóm nào chịu trách nhiệm khi alert? |
| Rollout | Thay executable/profile có đi qua change review không? |

**Baseline tốt là danh sách có chủ đích**, không chỉ học tự động từ lịch sử. Nếu giai đoạn học baseline đang có hành vi bị compromise, hệ thống có thể “học” luôn điều không được phép.

### 6.2. Phân tầng theo loại workload

| Workload | Chính sách giả định | Tín hiệu ưu tiên |
|---|---|---|
| `profile-api` (CRUD thuần) | Không spawn process | **Bất kỳ process execution** từ service đáng điều tra |
| `image-worker` | Chỉ image encoder/decoder approved | Shell/utility khác template hoặc executable |
| `document-worker` | Converter approved, arguments giới hạn | Interpreter, compiler, tool mới, path lạ |
| `build-runner` | Nhiều processes hợp lệ | Identity, build job attestation, project/workspace scope, egress |
| `admin-maintenance` | Process execution hợp lệ có chủ đích | Change ticket, access approval, host/pod, time window |
| `batch-etl` | Script/CLI định kỳ | Lệch executable, user, schedule, arguments/cost |
| `serverless-fn` | Spawn thường bị hạn chế | Attempt bất thường, runtime policy events, egress |

Các tên trên mang tính minh họa. Không có một rule “mọi shell đều là tấn công”: build CI có thể gọi shell liên tục, còn một request-serving worker không cần shell thì chỉ một lần gọi có thể đã nghiêm trọng.

### 6.3. Baseline phải chứa phiên bản

Một thay đổi release hợp lệ có thể thêm approved executable hoặc đổi path. Một exception nên gắn với:

- Service/workload identity cụ thể.
- Binary identity/path/hash hoặc template ID.
- Environment và phạm vi host/container.
- Người duyệt, lý do, expiry/TTL.
- Rule version và change record.

**Không tạo allowlist toàn tổ chức** chỉ vì một dịch vụ cần một công cụ. Rule exception quá rộng là điểm mù lâu dài.

## 7. Detection signals: từ mạnh đến yếu

### 7.1. High confidence: process bị cấm theo contract

Ví dụ:

- Service có policy `process_spawn: none` nhưng OS telemetry ghi process con.
- API process wrapper ghi `execution_denied: UNEXPECTED_EXECUTABLE` với attempt đã có actor/request context.
- Process được thực thi dưới service identity với executable không có trong explicit allowlist.
- Một application worker spawn shell interpreter dù contract không cho shell.

**Vì sao mạnh?** Rule dựa **vi phạm policy đã được phê duyệt**, không chỉ so khớp chuỗi command-line vốn dễ gây false positives.

Tuy nhiên, lỗi triển khai/change chưa cập nhật baseline cũng có thể làm trigger. Vì vậy alert vẫn cần triage để quyết định incident, không mặc định mọi alert là compromise.

### 7.2. Medium confidence: parent-child relationship bất thường

Tín hiệu:

```text
request-serving process
  → unexpected shell/interpreter
  → optional additional child process
```

Cần xét parent process identity, host, workload, deployment, change window và expected behavior. Một shell xuất hiện từ CI runner có ý nghĩa khác shell xuất hiện từ `profile-api`.

### 7.3. Medium/low confidence: command-line pattern

Có thể phát hiện:

- Option làm interpreter nhận command string thay vì file/script approved.
- Hành vi thực thi nội dung encoded/obfuscated ngoài expected workflow.
- Sử dụng utility để tạo process, đọc file cấu hình nhạy cảm hoặc mở kết nối không mong đợi.
- Invocation bất thường của tool chưa nằm trong approved process tree.

Nhưng các patterns thường:

- Dễ bị tránh bằng biến thể cú pháp, alias hoặc interpreter khác.
- Có false positives trong maintenance/debug/build.
- Lộ secrets nếu cần giữ raw arguments.
- Phụ thuộc OS, shell, locale và collector normalization.

**Dùng patterns làm một lớp phụ trợ**, không thay policy-based detection và không công khai payload đầy đủ trong alert.

### 7.4. Behavioral signals và chain correlation

Tín hiệu nguy hiểm hơn khi kết hợp:

1. Endpoint có request input bất thường hoặc nhiều lỗi validation.
2. Worker thực hiện process ngoài baseline trong cùng trace/job context.
3. Process child tiếp tục tạo tiến trình khác, đọc file nhạy cảm hoặc kết nối network ngoài policy.
4. Alert xảy ra dưới service account có quyền truy cập secrets hoặc production data.

Không phải lúc nào tất cả evidence có cùng trace ID. Cần mô hình correlation có **confidence level**:

- **Direct:** wrapper event và process event có stable process entity ID/trace propagation.
- **Strong:** cùng container/service, parent-child chain, thời gian gần nhau và event provenance đáng tin.
- **Weak:** chỉ trùng timestamp/host; không suy gán actor cụ thể.

### 7.5. Kết quả exit code không quyết định an toàn

Một process kết thúc exit code 1 vẫn có thể đã thực hiện side effect trước khi lỗi. Một command bị wrapper reject trước spawn lại có độ rủi ro khác hẳn một command thực sự khởi chạy.

Đừng dùng quy tắc:

```text
exit_code != 0  => incident
exit_code == 0  => safe
```

Exit code chỉ là **một thuộc tính** của observation.

## 8. Quy tắc cảnh báo có thể kiểm toán

Để một rule được vận hành lâu dài, nên có:

- ID phiên bản ổn định, ví dụ `DET-CMD-001`.
- Mục đích/trường hợp phát hiện.
- Điều kiện bằng schema fields cụ thể.
- Data source và assumptions.
- Service scope, environment, exclusions.
- Severity, routing, dedupe window.
- Expected false positives và suppression policy.
- Cách thử positive/negative.
- Playbook link, owner, rollback.
- Telemetry coverage/health dependencies.

### 8.1. Rule A — Service không được spawn process

**Intent:** một API chỉ xử lý HTTP/DB không được spawn OS processes.

```text
IF event.kind == "process_created"
AND service.name IN ["profile-api", "catalog-api"]
AND environment == "production"
THEN create HIGH alert
     group by service.name + container.id + rule.id
```

Đây là **pseudocode**. Để chạy thật cần process telemetry được map đúng workload identity; không coi tên process được khai trong command line là `service.name` đáng tin.

### 8.2. Rule B — Process wrapper từ chối executable

```text
IF event.kind == "execution_denied"
AND policy.reason_code == "UNEXPECTED_EXECUTABLE"
AND environment == "production"
THEN alert HIGH
     unless approved temporary exception matches exact workload
```

Alert này mô tả **blocked attempt**, không được tự đổi thành “process was executed”. Nếu một malicious input được từ chối tại runtime, cần điều tra nguồn và xác minh wrapper/boundary còn nguyên.

### 8.3. Rule C — Executable ngoài profile

```text
IF process_created == true
AND approved_exec_profile(service, image_digest, executable_id) == false
THEN alert MEDIUM/HIGH depending on workload
```

Cần định nghĩa `executable_id` dựa đáng tin (path + binary identity/package/image metadata nếu có), không chỉ tên base file. Một binary ở path giống approved nhưng nội dung bị thay có thể nguy hiểm; image signing/file integrity và runtime enforcement là lớp bổ sung.

### 8.4. Rule D — Burst bất thường

```text
IF app_process_spawn_denied_count(service, 5 minutes)
   > threshold_for_service
THEN alert anomaly / possible probing
```

Một attempt bị chặn có thể cần alert ngay nếu service hiếm khi chạy process. Một service xử lý build có thể cần ngưỡng lớn hơn và thêm dimension như actor/workload. **Threshold phải dựa baseline và risk**, không dùng số mặc định cho mọi service.

### 8.5. Rule E — Process + egress ngoài chính sách

```text
unexpected_child_process
AND outbound_connection_to_unapproved_destination
WITHIN short correlation window
AND stable process/container identity matches
=> critical triage candidate
```

Không phải network connection nào cũng là exfiltration. Cần xét DNS/IP/port, service purpose, expected dependency, proxy policy và provenance. Với telemetry không đủ, không nâng severity chỉ bằng ước đoán địa chỉ.

### 8.6. Rule F — Process tạo từ interactive container access

```text
container_process_created
AND optional Kubernetes API audit:
    pods/exec request by actor X
AND change approval NOT observed
=> investigate interactive access
```

Một process sinh ra trong container **không nhất thiết** do `kubectl exec`, và một Kubernetes API event **không chứng minh** process đã khởi tạo thành công. Hai sources bổ trợ nhau, cần phân biệt authz/audit/actual creation.

### 8.7. Rule G — Sensor health degraded

```text
IF expected process telemetry rate stops
OR collector backlog/dropped_events exceeds threshold
OR last_successful_event_age exceeds SLO
THEN alert "DETECTION_COVERAGE_GAP"
```

Đây là **alert về điểm mù**, không phải command injection confirmation. Tuy nhiên, với production security monitoring, mất sensor phải được ưu tiên xử lý; “không có cảnh báo tiến trình” là vô nghĩa nếu source đang tắt.

## 9. Sigma-style detection: minh họa parent-child bất thường

Sigma là cách mô tả quy tắc tìm kiếm sự kiện theo schema và mapping tới một SIEM backend. Ví dụ sau mang tính **giáo dục**, giả định pipeline đã map tên executable và parent process đúng; **không bảo đảm chạy nguyên trạng trên mọi SIEM**.

```yaml
title: Unexpected Shell Child Of Request Serving Workload
id: 47bfb88c-62c2-4e87-8c6c-30ec9c3f0b18
status: experimental
description: >
  Detect a shell created by an application worker whose
  approved execution profile forbids spawning shells.
logsource:
  category: process_creation
detection:
  selection_parent:
    ParentImage|endswith:
      - '/profile-api'
      - '\profile-api.exe'
  selection_child_unix:
    Image|endswith:
      - '/sh'
      - '/bash'
  selection_child_windows:
    Image|endswith:
      - '\cmd.exe'
      - '\powershell.exe'
      - '\pwsh.exe'
  condition: selection_parent and
    (selection_child_unix or selection_child_windows)
fields:
  - Image
  - ParentImage
  - ProcessId
  - ParentProcessId
  - User
falsepositives:
  - Diagnostic or deployment operations not yet in the baseline
level: high
tags:
  - attack.execution
```

### 9.1. Giới hạn và yêu cầu tune của rule

- `ParentImage|endswith` là **heuristic**, không phải kiểm tra image digest hoặc workload identity; có thể nhận nhầm binary cùng tên.
- Trong container, `ParentImage` có thể là interpreter/runtime process (ví dụ `node`) thay vì tên service custom. Rule cần được ánh xạ theo **cây process thực tế** và container service metadata.
- Danh sách shell không đầy đủ; attacker/legitimate programs có thể dùng tools khác.
- `Image` và `ParentImage` chưa chắc có sẵn ở mọi collector hoặc mapping.
- Với Windows, path separator/Unicode normalization và process identity cần test trên source thật.
- Sigma rule chưa chứa tenant, route, signed deploy, policy exception và correlation; SIEM correlation cần bổ sung.
- Trước production, chuyển sang rule với **service/workload-specific policy** và test fixtures theo từng OS.

**Không xem “triển khai một Sigma YAML” là hoàn thành detection engineering.** Còn phải có data onboarding, tuning, alert routing, coverage tests và runbook.

## 10. Prometheus/PromQL: alert từ policy wrapper metrics

Một application wrapper có thể xuất **counter** theo reason/result, ví dụ:

```text
app_process_spawn_attempts_total{
  service="image-api",
  environment="production",
  decision="denied",
  reason="UNEXPECTED_EXECUTABLE"
}
```

Đây là **tên metrics và labels minh họa**, không phải một metric tự có sẵn trong hệ thống.

### 10.1. Alert bất kỳ attempt bị policy chặn trong khoảng ngắn

```yaml
groups:
  - name: process-execution-security
    rules:
      - alert: UnexpectedProcessExecutionDenied
        expr: |
          sum by (service, environment) (
            increase(app_process_spawn_attempts_total{
              environment="production",
              decision="denied",
              reason="UNEXPECTED_EXECUTABLE"
            }[5m])
          ) > 0
        for: 0m
        labels:
          severity: high
          team: security
        annotations:
          summary: "Unexpected executable was denied by process policy"
          description: >
            Investigate service-level process attempts, trace/job
            linkage and relevant host telemetry. This is a DENIED
            attempt, not evidence the process ran.
```

**Giải thích:**

- Counter tăng theo attempt; `increase(metric[5m])` tính số tăng trong cửa sổ 5 phút theo cách Prometheus suy luận từ samples.
- Group theo `service` và `environment`, không đưa `argv`, `query`, `userId`, `traceId` vào labels.
- `> 0` phù hợp nếu việc vi phạm executable policy là bất thường ngay một lần. Trong môi trường có bootstrap noise, cân nhắc suppression có điều kiện và runbook thay vì bỏ alert vô hạn.
- `for: 0m` mang nghĩa không chờ trạng thái alert kéo dài thêm; alert vẫn phụ thuộc scrape/evaluation interval và rules engine.
- Nếu agent/exporter mất metrics, biểu thức trên có thể không trả gì. Cần **up/telemetry-health alert riêng**.

### 10.2. Alert về độ phủ sensor

Ví dụ cần xác định metric `process_sensor_healthy` do đội monitoring cung cấp:

```yaml
- alert: ProcessSensorUnhealthy
  expr: |
    process_sensor_healthy{environment="production"} == 0
  for: 5m
  labels:
    severity: medium
  annotations:
    summary: "Process telemetry sensor is unhealthy"
```

Lỗi **sensor down nhưng series biến mất** không bị bắt chỉ bằng `== 0`. Cần thêm `absent`/inventory-based checks hoặc synthetic heartbeat tùy kiến trúc. Đừng gọi coverage pass chỉ vì metric đang thiếu.

### 10.3. Đừng dùng raw command làm Prometheus label

Label như `command_line`, `request_id` hay `input_value` tạo high cardinality, tăng chi phí và có thể làm lộ bí mật. Dùng enum/approved IDs; các chi tiết nhạy cảm hơn được lưu ở restricted event store có TTL và phân quyền.

### 10.4. Đếm attempt không đồng nghĩa biết số process thực chạy

`app_process_spawn_attempts_total{decision="denied"}` đo **policy decision** của wrapper. Số process được hệ điều hành tạo phải lấy từ **OS sensor**, hoặc một metric process_started có semantics rõ. Không gộp hai số để báo cáo “x process command injections thành công”.


## 11. Instrumentation tại code gọi process: vừa enforce vừa quan sát

Ứng dụng nên giảm tối đa nhu cầu spawn OS process. Nếu nghiệp vụ bắt buộc, dùng API gọi process **tách executable và arguments**, cố định executable và kiểm soát arguments. Instrumentation ở đây có hai mục tiêu:

1. **Prevention:** từ chối operation không nằm trong allowlist trước khi gọi OS.
2. **Observability:** ghi attempt/decision/start/failure với provenance đáng tin, không ghi raw user input.

### 11.1. Anti-pattern: ghép shell command

```js
import { exec } from "node:child_process";

// KHÔNG AN TOÀN: tham số do người dùng chọn trở thành một phần shell source.
exec("convert-tool --input " + userProvidedPath);
```

Rủi ro không nằm ở một ký tự cụ thể mà ở chỗ **toàn bộ string được shell diễn giải**. Dùng shell command string rồi cố blacklist `;`/`|`/`&` không thể thay thế bảo vệ cấu trúc.

### 11.2. Ví dụ TypeScript: fixed operation và audit event

Mẫu sau chỉ minh họa cấu trúc cho một **internal document conversion job**. Nó không phải một thư viện production hoàn chỉnh. Những đường dẫn, tên binary và service names chỉ là dữ liệu minh họa; trước khi chạy thật cần cấp phát đúng file paths, quyền, container isolation và output limits.

```ts
import { spawn } from "node:child_process";
import { randomUUID } from "node:crypto";

type ApprovedOperation = "convert-preview";

type ProcessAudit = {
  event: "execution_denied" | "execution_requested" |
         "process_started" | "process_failed" | "process_exited";
  attemptId: string;
  operation: string;
  service: string;
  reason?: string;
  childPid?: number;
  exitCode?: number | null;
};

function audit(event: ProcessAudit) {
  // Trong production, gửi tới structured logger/event pipeline;
  // tuyệt đối không log raw argv, PII hoặc secrets mặc định.
  console.info(JSON.stringify(event));
}

const APPROVED = new Map<ApprovedOperation, {
  executable: string;
  argsForId: (id: string) => string[];
}>([
  ["convert-preview", {
    executable: "/opt/approved/bin/converter",
    argsForId: (id: string) => [
      "--input-id", id,
      "--output-mode", "preview",
    ],
  }],
]);

function validateInternalId(raw: string): string {
  // Grammar minh họa cho opaque ID nội bộ.
  if (!/^[a-zA-Z0-9_-]{1,64}$/.test(raw)) {
    throw new Error("INVALID_INTERNAL_ID");
  }
  return raw;
}

export function runApprovedOperation(
  operation: ApprovedOperation,
  inputId: string
): Promise<void> {
  const attemptId = randomUUID();
  const definition = APPROVED.get(operation);

  if (!definition) {
    audit({
      event: "execution_denied",
      attemptId, operation,
      service: "document-worker",
      reason: "UNAPPROVED_OPERATION",
    });
    return Promise.reject(new Error("UNAPPROVED_OPERATION"));
  }

  let validatedId: string;
  try {
    validatedId = validateInternalId(inputId);
  } catch {
    audit({
      event: "execution_denied",
      attemptId, operation,
      service: "document-worker",
      reason: "INVALID_INTERNAL_ID",
    });
    return Promise.reject(new Error("INVALID_INTERNAL_ID"));
  }

  audit({
    event: "execution_requested",
    attemptId, operation,
    service: "document-worker",
  });

  return new Promise((resolve, reject) => {
    const child = spawn(
      definition.executable,
      definition.argsForId(validatedId),
      {
        shell: false,
        cwd: "/var/empty",
        stdio: "ignore",
        timeout: 30_000,
        windowsHide: true,
      }
    );

    child.once("spawn", () => audit({
      event: "process_started",
      attemptId, operation,
      service: "document-worker",
      childPid: child.pid,
    }));

    child.once("error", () => {
      audit({
        event: "process_failed",
        attemptId, operation,
        service: "document-worker",
        reason: "PROCESS_START_OR_RUNTIME_ERROR",
      });
      reject(new Error("PROCESS_FAILED"));
    });

    child.once("close", (code, signal) => {
      audit({
        event: "process_exited",
        attemptId, operation,
        service: "document-worker",
        exitCode: code,
        reason: signal ? "PROCESS_TERMINATED_BY_SIGNAL" : undefined,
      });

      if (code === 0) resolve();
      else reject(new Error("PROCESS_FAILED"));
    });
  });
}
```

### 11.3. Các bảo đảm và giới hạn của mẫu

- `ApprovedOperation` giới hạn operations ở compile time, nhưng runtime check `APPROVED.get` vẫn cần khi JavaScript nhận giá trị từ nguồn bất kỳ.
- Binary path là **cố định**, `shell:false` và arguments tách biệt; không có raw command string.
- `validateInternalId` giới hạn ID theo grammar đã định, không cố dùng URL/HTML escaping làm shell sanitizer.
- `stdio:"ignore"` giảm rủi ro ghi output nhạy cảm vào logs, nhưng có thể không phù hợp job cần output; nếu thu output phải có size/redaction limits.
- `timeout` là một hạn chế của Node child process; cần kiểm tra behavior khi process có grandchildren hoặc không chịu chấm dứt. Dùng OS/container cgroup/resource limits và cancellation phù hợp.
- `cwd:"/var/empty"` chỉ là ví dụ đường dẫn cố định, **không chứng minh sandbox** hoặc filesystem isolation.
- `spawn` event có thể cho PID khi process được tạo; `error`/`close` cần quản lý **đúng một lần resolve/reject** trong implementation thật. Mẫu ngắn minh họa, không xử lý mọi race/cleanup/cancellation cases.
- `console.info` trong demo không thay một event transport có backpressure, integrity, retention và monitoring health.
- **Wrapper không ngăn một dependency khác trực tiếp gọi process API.** Cần OS/container enforcement và external process telemetry để bắt những đường không đi qua wrapper.
- Những arguments có ký tự đặc biệt **không được đưa qua shell**, nhưng **option injection** vẫn có thể xảy ra nếu application cho input điều khiển options của executable. Vì thế arguments cũng cần domain/option allowlist.
- Nếu `converter` là một tool xử lý file chưa tin cậy, cần riêng sandbox, decoder hardening và file/CPU/memory/time limits; `shell:false` không sửa lỗi trong converter.

### 11.4. Đừng đặt raw input vào `reason`

Một error event sai:

```json
{
  "event": "execution_denied",
  "reason": "user requested: <entire command string>"
}
```

Nếu input chứa secrets, newline, terminal control sequences hoặc payload dài, log có thể bị leak/injection hoặc tăng chi phí.

Event tốt hơn:

```json
{
  "event": "execution_denied",
  "reason": "UNAPPROVED_OPERATION",
  "operation": "unknown",
  "args_logged": false
}
```

Nếu cần forensic raw evidence, thu qua một **restricted channel** có field-level access, redaction, retention và điều kiện kích hoạt rõ ràng.

### 11.5. Không gắn danh tính người dùng tùy tiện

Trong một asynchronous worker, `inputId` không chứng minh actor. Nếu job mang `actorId`, hãy xác minh nó được gắn bởi trusted producer, có ownership/resource authorization và workflow identity. Không cho client tự ghi `traceId`/`actorId` vào process audit rồi coi là xác thực.

## 12. Python và Java: API an toàn vẫn cần telemetry

### 12.1. Python: argument vector, không shell concatenation

```python
import subprocess

def run_approved_converter(input_id: str) -> None:
    if not input_id or len(input_id) > 64:
        raise ValueError("INVALID_INPUT_ID")

    if not all(c.isascii() and
               (c.isalnum() or c in "_-") for c in input_id):
        raise ValueError("INVALID_INPUT_ID")

    # Production: structured audit of attempt, decision, outcome.
    subprocess.run(
        [
            "/opt/approved/bin/converter",
            "--input-id", input_id,
            "--output-mode", "preview",
        ],
        shell=False,
        check=True,
        timeout=30,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
```

`shell=False` giúp không đi qua shell khi truyền argument list như trên, nhưng:

- Nếu executable đọc arguments như options, option/parameter validation vẫn cần thiết.
- Nếu executable path có thể thay đổi do untrusted file writes hoặc PATH search, đó là một ranh giới khác.
- `timeout` không bao trùm mọi descendants/resource use.
- `DEVNULL` không có output cho debugging; nếu thu output, phải bảo vệ size/secrets.
- Logging ở nơi gọi function chỉ thấy **calls đi qua function này**.

### 12.2. Java: `ProcessBuilder` và policy boundary

```java
import java.io.IOException;
import java.util.List;

public final class ApprovedProcess {
    public static Process start(String inputId) throws IOException {
        if (!inputId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("INVALID_INPUT_ID");
        }

        ProcessBuilder builder = new ProcessBuilder(
            List.of(
                "/opt/approved/bin/converter",
                "--input-id", inputId,
                "--output-mode", "preview"
            )
        );

        builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        builder.redirectError(ProcessBuilder.Redirect.DISCARD);

        // Production: audit request + actual start outcome.
        return builder.start();
    }
}
```

`ProcessBuilder` dùng argument vector nhưng không có nghĩa mọi input đã an toàn: executable có thể có argument/option injection, arbitrary file access hoặc các vulnerabilities khác. Việc monitor actual process creation và enforce runtime policy vẫn quan trọng.

### 12.3. Test behavior chứ không chỉ test code style

Một code review phát hiện mọi call tới `exec`/`spawn` không bảo đảm:

- Dependency bên thứ ba không spawn.
- Child process không spawn descendants.
- Runtime không có dynamic execution trong process.
- OS sensor không bị tắt.
- Quy tắc detection nhận đúng service identity.

Cần **runtime evidence** và tests ở ranh giới process, không chỉ static grep.

## 13. Correlation: từ request tới process mà không kết luận quá mức

### 13.1. Correlation mạnh: trusted context propagation

Một request có thể sinh `requestId`/`traceId` do gateway/tracing system quản lý. Process wrapper tạo `attemptId` và link tới trace; OS sensor ghi `process entity ID`/PID. Khi ghép được:

```text
HTTP request trace
  → application execution_requested (attemptId)
  → application process_started (childPid)
  → OS process_created (processEntityId)
  → optional descendant process/network events
```

Mức độ tin cậy cao hơn khi có **timestamp + host/container + parent/process entity ID + thread/trace context** khớp, thay vì chỉ trùng command string.

### 13.2. Correlation yếu cần ghi nhãn

Nếu process sensor chỉ có container ID và timestamp, còn app log có request ID, có thể có hàng nghìn requests đồng thời trong container đó. Một process trong cùng 100 ms không chứng minh request nào là nguyên nhân.

Alert nên phân biệt:

```text
Observed: unexpected process in container C at time T
Correlated: service S and deployment R
Possible contributing requests: not established
```

Đừng nói “user U đã thực thi lệnh” nếu không có evidence.

### 13.3. PID reuse và process identity

Một PID có thể được tái sử dụng, nhất là trên long-running hosts. Khi sensor hỗ trợ, dùng stable **process entity ID** hoặc kết hợp PID với start time, host/namespace, parent process identity và event provenance.

Trong containers, PID nhìn từ container và host có thể khác nhau. Chỉ ghép process chain sau khi biết namespace mapping; đừng dùng `pid=1` của container như một định danh duy nhất toàn cluster.

### 13.4. Trace IDs và tenant privacy

Trace ID giúp correlation nhưng cũng có thể bị gửi ra ngoài trong headers. Kiểm tra scope, retention và correlation provenance; không đưa raw user IDs hoặc tenant secrets vào metric labels hay public notifications.

### 13.5. Timeline rõ ràng

Ví dụ:

| Thời điểm tương đối | Event | Có thể khẳng định |
|---|---|---|
| T0 | HTTP request nhận | Request đã tới API |
| T0+20 ms | Policy wrapper `execution_denied` | Attempt bị policy chặn |
| T0+24 ms | HTTP 4xx | Request bị từ chối ở app |
| T0+50 ms | Không thấy OS process | Chưa có process evidence; phụ thuộc sensor health |
| T0+70 ms | Audit event ship thành công | Telemetry được ingest |

Nếu lại có một `process_created` từ OS tại T0+22 ms, phải điều tra một code path khác hoặc policy bypass; không tự giả định đó là cùng attempt nếu process identity không khớp.

## 14. Severity, confidence và blast radius

Một alert nên mang **mức độ nghiêm trọng** và **độ tin cậy bằng chứng** riêng.

### 14.1. Gợi ý phân tầng severity

| Mức | Tình huống minh họa | Hành động ban đầu |
|---|---|---|
| Critical | Process ngoài baseline đã chạy trong production với service identity đặc quyền, kèm bằng chứng ảnh hưởng dữ liệu/egress hoặc hành vi khác nghiêm trọng | Incident response ngay theo on-call runbook |
| High | Web-facing service không được spawn process nhưng OS xác nhận đã tạo shell/interpreter | Triage khẩn, xác minh workload và giới hạn capability |
| High | Application policy chặn attempt dùng executable cấm có request context | Điều tra input/path; xác minh không có process thật |
| Medium | Worker có process hợp lệ nhưng arguments/template/profile lệch và chưa có impact evidence | Owner review, xác minh deploy/job |
| Low/Info | Một sự kiện pattern-level yếu, environment staging hoặc anomaly baseline chưa tune | Quan sát, tune hoặc tạo case theo ngữ cảnh |
| Coverage alert | Sensor/collector down, không phải process evidence | Khôi phục visibility và đánh giá thời gian mù |

Đây là **đề xuất policy**, không phải chuẩn severity phổ quát. Một attempt bị chặn có thể chỉ medium hoặc phải high tùy khả năng attacker tiếp tục thử và tài sản bị nhắm tới.

### 14.2. Confidence không phải severity

- **High confidence, medium impact:** executable trái policy trong một container ít đặc quyền, đã bị chặn.
- **Medium confidence, high impact:** hành vi gợi ý process compromise trên hệ thống nắm secrets, chưa xác minh correlation.
- **Low confidence, unknown impact:** một command-line substring xuất hiện trong CI pipeline.

Tách hai trục để responder biết **mức ưu tiên** và **mức chắc chắn**.

### 14.3. Context làm thay đổi severity

- Production hay development?
- Service có khả năng đọc secrets/PII/payment systems?
- Process chạy với UID/root/capabilities nào?
- Có network egress ra ngoài policy?
- Có change window/diagnostic session được duyệt?
- Event bị blocked trước spawn hay actual process created?
- Sensor health và source integrity đạt không?
- Lặp nhiều lần, cùng actor/job hay nhiều workloads?

**Không hạ mức severity chỉ vì process exit nonzero hoặc request trả 500**; side effect có thể đã xảy ra.

## 15. Alert routing, deduplication và giảm alert fatigue

### 15.1. Alert phải có owner

Mọi rule cần định nghĩa:

- Primary response owner: Security/SOC/on-call.
- Application/service owner.
- Escalation khi owner không phản hồi.
- Mức độ ưu tiên và thời gian xử lý theo chính sách tổ chức.
- Runbook tương ứng rule ID.
- Links tới dashboard/traces/process events có quyền truy cập kiểm soát.

Một alert gửi tới channel chung mà không có owner thường khó được xử lý đúng lúc.

### 15.2. Dedupe theo nguồn đáng tin, không theo raw payload

Ví dụ grouping key:

```text
rule.id + service.name + environment + container.id + short_window
```

Không tạo một incident ticket mới cho mỗi repeated attempt cùng nguồn. Tuy nhiên phải giữ **event count và representative evidence** để không che một burst tăng nhanh.

Không đưa raw command line, user input hoặc full URL token vào dedupe key. Chúng có thể chứa PII/secret, dễ bị attacker thay đổi nhằm phá grouping.

### 15.3. Suppression có điều kiện và thời hạn

Một policy exception hợp lệ cần:

```text
workload = document-worker
binary = approved-converter
environment = production
release = image-digest-approved
expires_at = documented time
reason = documented maintenance change
approved_by = named owner
```

Tránh blanket suppression kiểu “ignore all shell events from production” hoặc “ignore every command when user is admin”. Nếu exception cần cấp cho một diagnostic session, gắn identity, scope, change ticket và TTL rõ.

### 15.4. Chống noisy alert trong triển khai

- Canary/simulate trước khi alert toàn production.
- Đo false-positive rate và exception frequency.
- Ưu tiên high-confidence policy violations.
- Correlate repeated events thành một incident.
- Đảm bảo rule có runbook/action owner.
- Phân biệt maintenance time windows được duyệt và event trái policy.
- Không auto-disable rule khi noise tăng mà chưa đánh giá attack/telemetry drift.

### 15.5. Alert notification không được leak bí mật

Một message phù hợp:

```text
HIGH DET-CMD-001
Production image-api attempted an unapproved executable.
Decision: DENIED before spawn by application policy.
Workload: image-api / container C
First seen: 2026-11-30 08:00 UTC
Count in 5 minutes: 3
Evidence: restricted event reference E-123
Runbook: Command Execution Triage
```

Một message không phù hợp là copy toàn bộ command line, token, query parameters, stdout/stderr hoặc nội dung file nhạy cảm vào chat/on-call pager.


## 16. Runbook: xử lý một Command Execution Alert

**Mục tiêu của runbook** là xác minh trạng thái thực tế, bảo toàn bằng chứng và giảm thiểu rủi ro. Không phải mọi alert đều cần tự động tắt toàn bộ production service.

### 16.1. Bước 1 — Xác nhận loại sự kiện và nguồn

Responder cần xác định:

1. Alert do **application wrapper** hay **OS/EDR process sensor** phát ra?
2. `execution_denied`, `process_started` hay chỉ một **substring pattern**?
3. Sensor có đang healthy không? Có drop/backlog không?
4. Rule ID/version, timestamp, container/host identity và evidence reference?
5. Có approved maintenance/deploy phù hợp scope và thời gian không?

Tránh tuyên bố “remote code execution thành công” chỉ dựa một wrapper denied event.

### 16.2. Bước 2 — Xác định scope

```text
Alert
  → workload/service
  → environment/deployment/version
  → host/container/pod
  → process entity / parent tree
  → trace/job correlation (nếu có)
  → executable/template/policy deviation
  → observed side effects/network events
```

Trong một cluster, cùng container name có thể xuất hiện ở nhiều pods. Cần stable IDs (pod UID/container ID/process identity) để tránh ghép sai nhiều incidents.

### 16.3. Bước 3 — Xác minh hoạt động hợp lệ

Kiểm tra có căn cứ:

- Release/change request được duyệt.
- Image digest và executable identity đúng expected baseline.
- Người vận hành diagnostic session đã được xác thực/ủy quyền.
- Job ID và business operation có tồn tại/hợp lệ.
- Policy exception có hiệu lực đúng workload, host, TTL.
- Tần suất, chain và outbound connections có phù hợp không.

**Không hạ alert chỉ vì một người nói “đây là debug”**; cần change evidence và scope match.

### 16.4. Bước 4 — Đánh giá evidence về injection

Tìm dấu hiệu:

- Controller/worker có ghép user-controlled values vào command string hoặc cấu trúc executable/options không?
- Có đường input từ request, queue, stored metadata hoặc external API tới process invocation?
- Attempt bị blocked hay đã spawn thành công?
- Child process có shell/interpreter không nằm trong chức năng?
- Có thực thi nhiều processes liên tiếp hoặc đọc/ghi tài nguyên khác dự kiến?
- Có stack trace/error events phù hợp với command runner nhưng không cần mở raw secrets?
- Có network egress trái policy không?

Đây là bước **kiểm tra code/config và evidence**, không phải chạy lại untrusted payload trên production.

### 16.5. Bước 5 — Containment theo mức độ và quyền

Hành động có thể gồm:

- Dừng/giới hạn endpoint hoặc job queue cụ thể theo change/incident authority.
- Scale/restart/replace workload qua quy trình vận hành phù hợp, sau khi đánh giá preservation of evidence.
- Cô lập network egress của container/host bị ảnh hưởng.
- Thu hẹp service identity permissions/credentials đang có nguy cơ lộ.
- Block một command template hoặc executable mới ngoài policy.
- Rotate scoped secrets nếu có bằng chứng/khả năng exposure và theo playbook.
- Yêu cầu hỗ trợ SOC, platform, application, database teams.

**Đừng tự động xóa process logs, xóa container/files hoặc terminate toàn bộ cluster** khi chưa có policy/đánh giá blast radius. Automated containment chỉ phù hợp khi đã được phê duyệt, kiểm thử và có rollback path.

### 16.6. Bước 6 — Bảo toàn bằng chứng

Thu thập theo quyền và chính sách:

- Alert/raw event IDs và thời gian.
- Relevant process tree, image digest, host/pod IDs.
- Application request/job trace, authn context đáng tin.
- Change/release records.
- Limited network/DNS observations.
- Relevant files/hashes nếu được incident lead phê duyệt.
- Collector health, dropped events, clock skew.
- Policy/rule version tại thời điểm sự kiện.

Có thể cần lưu bằng chứng bất biến trong forensic store có access audit; tránh đưa full argv, access tokens hoặc PII vào ticket công khai.

### 16.7. Bước 7 — Khắc phục root cause

Nếu có injection:

1. Loại bỏ shell command construction từ untrusted values.
2. Dùng fixed executable/argv, validate operations/options theo allowlist.
3. Giới hạn file/network/OS capabilities, sandbox converter khi cần.
4. Kiểm tra authz ở resource/action boundary.
5. Test mọi đường gọi process có thể bypass wrapper.
6. Cập nhật detection rules và coverage tests.
7. Thêm regression test ngăn lỗi tái xuất hiện.
8. Đánh giá thêm các injection sinks khác nếu cùng nguồn input được dùng ở SQL/template/URL.

**Một alert đóng sau khắc phục code không đảm bảo toàn bộ sự cố đã được xử lý.** Incident response còn cần phạm vi ảnh hưởng, potential data exposure, notification theo policy và xác nhận không còn persistence.

### 16.8. Bước 8 — Đóng incident có evidence

Một closure record nên nêu:

```text
Alert rule/version:
Event type: DENIED ATTEMPT / OBSERVED SPAWN / PATTERN ONLY
Affected workload and deployment:
Source of input (confirmed / probable / unknown):
Evidence and sensor coverage:
Legitimate change? (yes/no/unknown):
Side effects (observed / not observed / not assessable):
Containment action:
Code/config fix:
Detection regression test:
Owner and follow-up:
```

Không dùng “không thấy side effect” như bằng chứng tuyệt đối không có hậu quả nếu telemetry đang thiếu.

## 17. Reliability: chính hệ thống cảnh báo cũng cần được giám sát

### 17.1. Đường dữ liệu

```mermaid
flowchart LR
    A["App process wrapper"] --> D["Security event transport"]
    B["Host/EDR/eBPF process sensor"] --> D
    C["Platform / cloud audit"] --> D
    D --> E["Normalize + redact"]
    E --> F["Enrich workload identity"]
    F --> G["Detect + correlate"]
    G --> H["Alert routing + on-call"]
    G --> I["Restricted evidence store"]
    H --> J["Triage + incident response"]
```

Pipeline này có các failure modes riêng:

- Agent bị crash hoặc thiếu quyền trên host.
- Kernel buffer/event queue bị tràn.
- Log transport chậm/backpressure.
- Field mapping thay đổi sau agent upgrade.
- Container metadata không kịp enrich trước rule.
- Deduper gộp nhầm events từ workloads khác nhau.
- SIEM query không chạy hoặc rule bị disable.
- Alert routing mất credentials/permission.
- Incident ticket đã tạo nhưng không được ai nhận.

### 17.2. Những chỉ số health nên theo dõi

| Tín hiệu | Câu hỏi |
|---|---|
| `sensor_healthy` | Sensor có chạy trên đúng hosts/nodes không? |
| `last_event_age` | Lần gần nhất nhận event hợp lệ cách đây bao lâu? |
| `events_dropped_total` | Có mất process events vì backlog/buffer không? |
| `event_ingest_lag_seconds` | Event đến detection pipeline trễ bao nhiêu? |
| `events_by_source_total` | Nguồn Linux/Windows/app còn dữ liệu không? |
| `parser_mapping_errors_total` | Schema mapping có lỗi khi nâng agent không? |
| `alert_delivery_failures_total` | On-call nhận được alert không? |
| `rule_eval_duration_seconds` | Rule có trễ đến mức bỏ qua cửa sổ correlation không? |
| `detection_test_last_pass` | Synthetic/safe detection test gần nhất có PASS không? |
| `telemetry_coverage_fraction` | Bao nhiêu workload thuộc diện phải giám sát thực sự có sensor? |

Không dùng **số lượng incident thấp** làm chứng minh detection hoạt động tốt. Có thể bạn đơn giản đang mù.

### 17.3. Heartbeat không chứng minh process event coverage

Một agent có heartbeat xanh nhưng kernel hook không hoạt động hoặc process events bị lọc sai. Cần **safe synthetic process activity** và xác minh event đến dashboard/rule, cùng kiểm tra dropped-event metrics.

Synthetic tests phải chạy dưới **một test workload được phép** và tránh thực thi shell/payload tùy ý trong production. Nếu chỉ được phép chạy trên staging, nêu rõ giới hạn confidence đối với production sensor mapping.

### 17.4. Event delay và correlation window

Nếu sensor A gửi event gần real-time còn source B trễ vài phút, một rule yêu cầu sự kiện trong 30 giây có thể bỏ lỡ chain. Cần phân biệt **event time** và **ingestion time**, đo lag và chọn window có đủ coverage.

Không tự nới window quá lớn khiến unrelated requests/processes bị ghép nhầm; kết hợp stable entity IDs và confidence levels.

### 17.5. Tamper resistance và trust boundary

Khi một workload bị compromise, chính nó có thể dừng application-level logging, sửa fields hoặc không gọi wrapper. OS/host sensor và restricted event store nên có identity/integrity độc lập ở mức phù hợp threat model.

**Không tin tuyệt đối một log line do chính process nghi ngờ bị compromise tự ghi**; cần xác minh với OS telemetry, platform audit và network evidence.

## 18. Detection tuning: false positive và false negative

### 18.1. False positive ví dụ

- Deploy mới đưa converter hợp lệ vào image nhưng allowlist chưa cập nhật.
- SRE vào pod để debug theo change ticket.
- Một library phụ trợ hợp lệ spawn utility tạm thời.
- Batch job tăng traffic cuối tháng, khiến burst rule vượt ngưỡng.
- AV/monitoring agent thực thi dưới parent process bất ngờ do cách OS ghi telemetry.
- Worker spawn shell vì một script cũ được phê duyệt, nhưng security baseline vẫn có mục tiêu loại bỏ nó.

Cách xử lý: xác định **business reason, scope, identity, thời gian, version**, thêm exception hẹp/TTL nếu cần và mở issue loại bỏ dependency không mong muốn. Không tạo allowlist rộng chỉ để giảm noise.

### 18.2. False negative ví dụ

- Attacker sử dụng một executable đã allowlisted với options nguy hiểm.
- `shell:false` nhưng user input được đưa vào một tool có command-like option và tạo side effect trái ý.
- In-process dynamic execution không tạo child process.
- Process được gọi từ library không đi qua wrapper; app metrics không có event.
- OS sensor bị thiếu trên node mới hoặc một ephemeral pod.
- SIEM chỉ match command line substring, attacker chọn một technique khác.
- Event bị mất do buffer overflow hoặc correlation window sai.
- Detection chỉ xem process name, binary ở path quen thuộc nhưng đã bị thay.

Cách giảm:

- Enforce input/operation/option allowlist và least privilege.
- OS-level process allowlisting/hardening khi khả thi.
- Theo dõi file integrity/image digest và network policies.
- Duy trì nhiều nguồn telemetry độc lập.
- Có regression tests từng boundary.
- Theo dõi coverage, drop rate, detection latency.

**Không thể đạt 100% detection chỉ bằng command execution alert**. Mục tiêu là quan sát các rủi ro cụ thể, giảm thời gian phát hiện và hỗ trợ ứng phó chính xác.

### 18.3. Rule tune nên có measurement

Các chỉ số như:

- Precision sau triage: alerts đúng policy violation / total triaged alerts.
- False-positive/benign rate theo service và rule.
- True-positive test coverage theo scenarios được phép.
- Time-to-detect từ event occurrence tới alert.
- Time-to-acknowledge/triage và time-to-contain.
- Event coverage trên workloads yêu cầu.
- Telemetry drop rate và enrichment completeness.

**Lưu ý:** precision thật trong production khó đo vì chưa biết toàn bộ missed attacks. Không lấy số alert đã xác nhận làm mẫu tuyệt đối cho mọi hành vi; cần dùng test scenarios và coverage analysis để đo chất lượng detection.

### 18.4. Exception drift

Một exception ban đầu có TTL 1 ngày nhưng sau đó được kéo dài vô hạn có thể che attack paths. Tạo quy trình review:

```text
owner → documented reason → exact scope
      → approval → TTL → metrics
      → expiration/review → removal
```

Kiểm tra exceptions như code changes; không chỉ là thao tác GUI không có audit.

## 19. Tình huống thực tế: thumbnail API bất ngờ thực thi shell

### 19.1. Kiến trúc bình thường

```text
Client uploads image
  → image-api checks authn/size/type
  → image-worker processes trusted internal image ID
  → fixed image converter executable
  → object storage write
```

Một biến thể sai là controller truyền **raw filename** hoặc một user-provided option string vào shell command source. Mặc dù file name có vẻ là “dữ liệu”, shell có thể diễn giải một phần thành cú pháp nếu code ghép chuỗi.

### 19.2. Observations

Giả sử monitoring ghi:

| Nguồn | Event | Ý nghĩa |
|---|---|---|
| API wrapper | `execution_denied`, executable ID ngoài profile | Attempt bị chặn trước spawn |
| OS sensor | Không thấy shell process tương ứng | Chưa có execution evidence nếu sensor healthy |
| HTTP logs | Một số request cùng API route bị 4xx | Correlation cần trace/provenance |
| Deployment metadata | Image digest không đổi | Không chứng minh code hoàn toàn an toàn |
| Queue telemetry | Job ID có liên kết tới request được xác thực | Có thể xác minh context |

**Kết luận có thể phát biểu:** đã có một **attempt ngoài policy** và wrapper báo bị chặn. Chưa đủ evidence kết luận shell đã chạy.

Nếu OS sensor lại ghi:

```text
image-worker → shell process
```

trên cùng container/time, cần mở incident cho **observed process execution** và tìm đường bypass wrapper; mức severity cao hơn tùy ảnh hưởng.

### 19.3. Detection proposal

```text
Rule DET-CMD-IMG-001:
  Image workload must not execute shell interpreter
Signal A: wrapper execution_denied UNEXPECTED_EXECUTABLE
Signal B: OS process_created with shell child in image workload
Action:
  A -> high-priority triage; mark "blocked attempt"
  B -> high/critical depending on observed side effects;
       mark "actual process observed"
```

Cần tránh trộn A và B trong một alert title khiến responder nhầm tình trạng.

### 19.4. Fix cần thực hiện

- Chọn **internal image ID** thay vì raw user filename/path.
- Fixed executable, arguments tách biệt; kiểm tra options và file path server-side.
- Resource limits, sandbox image converter, least privilege, egress restriction.
- Không cho client override executable hoặc output path.
- Regression test rằng input bất thường được **từ chối trước process spawn**.
- OS sensor phát hiện đường spawn trực tiếp ngoài wrapper.
- Đồng thời kiểm soát file upload metadata, MIME/content validation và storage rights.

### 19.5. Báo cáo sau incident

Ghi nguồn input được **xác minh** thay vì phỏng đoán, evidence về process, review side effects/network, phạm vi tác động, alert coverage, rule tuning và corrective actions. Một test FAIL do user input không hợp lệ không tự chứng minh có attacker; có thể là client bug.

## 20. Tình huống thứ hai: batch worker hợp lệ nhưng alert ồn

Một report-worker thường gọi approved formatter hàng nghìn lần vào đầu tháng. Rule “>100 process starts/5m” kích hoạt hàng trăm alerts.

### 20.1. Không chỉ tăng threshold vô hạn

Cần phân tích:

- Formatter có thật sự cần spawn quá nhiều lần, hay có thể dùng thư viện/in-process API?
- Rate có phù hợp workload peak và quota không?
- Có bất kỳ executable mới, shell hoặc user identity khác trong burst không?
- Image digest/release change có đúng không?
- Alerts có bị lặp theo cùng job ID không?
- Một actor không có quyền có thể kích hoạt batch run vô hạn không?

### 20.2. Tuning hợp lý

- Rule **unexpected executable** vẫn alert ngay.
- Rule **expected formatter high rate** dùng threshold theo job class/peak baseline, hoặc theo resource budgets.
- Nhóm repeated events theo job/workload/window với count và histogram.
- Không allowlist mọi process dưới report-worker.
- Có quota cho job submissions và database/output processing.
- Xác minh process sensor vẫn thu đủ sự kiện sau tune.

### 20.3. Kết quả mong muốn

Một batch hợp lệ không làm SOC mất tập trung, nhưng nếu một report job bất ngờ spawn shell hoặc tool mới, rule high-confidence vẫn kích hoạt. **Độ nhạy khác nhau theo chức năng**, không chỉ theo tên process.


## 21. Ma trận kiểm thử Command Execution Alert

**Nguyên tắc:** dùng synthetic events, fake process spawner hoặc test workload/staging được cấp phép. Không gửi payload khai thác vào production để “xem detector có thấy không”.

| Nhóm | Tình huống | Kỳ vọng |
|---|---|---|
| Wrapper denied | Operation không trong allowlist | `execution_denied`, **không OS spawn** |
| Wrapper allowed | Fixed executable + validated ID | `execution_requested` rồi process outcome |
| OS process | API không được spawn nhưng có process mới | HIGH finding ghi **OBSERVED_PROCESS** |
| Blocked vs spawned | Attempt bị deny, không có OS evidence | Không ghi “RCE thành công” |
| Approved job | Document converter đúng policy | Không cảnh báo sai |
| Binary lạ | Worker spawn executable ngoài profile | Alert theo policy |
| Service-to-shell | Web request worker → shell | High-confidence policy violation |
| Binary hợp lệ/option sai | Allowed tool nhưng option trái policy | Argument-policy alert hoặc reject |
| Replacement binary | Path trùng nhưng image/digest sai | File integrity/image policy bắt |
| PID reuse | Hai process cùng PID ở thời điểm khác | Không ghép thành một process |
| Container PID | Host và pod nhìn PID khác | Dùng stable process/container identity |
| Parent exit sớm | Không còn parent metadata | Confidence thấp hơn, không đoán request |
| Request thiếu trace | Background job không HTTP trace | Dùng trusted job ID |
| Fake trace header | Client tự khai request ID/actor | Không suy actor đáng tin |
| Concurrent traffic | Nhiều requests chung container | Không gán user chỉ qua timestamp |
| Short-lived child | Process thoát rất nhanh | Sensor event/drop coverage được đo |
| Child descendants | Process tạo grandchild | Giám sát chain nếu sensor hỗ trợ |
| Interpreter alternative | Không chứa chữ “bash” | Policy executable vẫn bắt vi phạm |
| In-process eval | Không có process con | Nêu blind spot, controls khác xử lý |
| CI legitimately shells | CI runner shell theo job được phép | Baseline không báo giả |
| Approved exception | Exact workload+TTL+change | Suppress đúng phạm vi |
| Expired exception | TTL đã hết | Rule hoạt động trở lại |
| Wrong service exception | Exception của A, event ở B | Không suppress B |
| Batch burst hợp lệ | Formatter nhiều lần theo job | Rate tuning; vẫn bắt executable lạ |
| Repeated blocked attempts | Nhiều attempts trong 5 phút | Một alert có count, routing |
| Sensor off | Node không có sensor | Coverage alert |
| Agent dropped events | Buffer/queue overflow | Loss/backpressure alert |
| Mapping drift | Agent nâng cấp đổi schema | Synthetic detection regression fail |
| Slow ingestion | Event đến chậm | Latency SLO và correlation window |
| Duplicate OS events | Hai nguồn log cùng process | Dedupe theo entity/provenance |
| Secrets in argv | Credential trong process arguments | Không lộ trong pager/log labels |
| Unicode/control chars | Input có CR/LF/Bidi trong log | Structured event không bị forged |
| High-cardinality metrics | User input thành label | Reject/remove unbounded labels |
| Wrapper/OS conflict | Wrapper deny nhưng OS báo process spawned | Mở investigation code path/sensor |
| Exit code nonzero | Process thất bại | Không khẳng định vô hại |
| Egress sau spawn | Child kết nối ngoài policy | Correlate và tăng ưu tiên |
| Kubernetes exec audit | Approved admin interactive session | Đánh giá access và change evidence |
| Autoscaled node | Node mới thiếu sensor | Coverage gate/check |
| Library bypass | Third-party trực tiếp spawn | OS sensor phát hiện |
| Pager down | SIEM tạo finding nhưng delivery fail | Alert delivery health |
| Retention lapse | Evidence quá hạn | Triage ghi rõ unavailable evidence |
| No side effects | API 4xx và DB/queue counters bằng 0 | Test thực tại business boundaries |

### 21.1. Ba bất biến quan trọng

1. **Prevention:** process ngoài policy bị application gate từ chối trước spawn.
2. **Observation:** nếu process thực sự tạo ra ở workload bắt buộc giám sát và sensor healthy, event đến detection trong window công bố.
3. **Alert semantics:** denied attempt, observed process và pattern-only suspicious evidence có **tên trạng thái riêng**; không dùng chung một thông điệp gây hiểu nhầm.

### 21.2. Không lấy unit test làm bằng chứng end-to-end

Unit test fake spawner chứng minh policy logic nhưng **không chứng minh** eBPF/EDR, SIEM mapping hoặc pager thực hoạt động. End-to-end phải chứng minh:

```text
Approved synthetic process in test workload
  → OS/app sensor
  → ingestion & normalization
  → policy detector
  → dedup & severity
  → on-call delivery
  → responder acknowledges
```

Khi sensor chỉ hỗ trợ staging, phải báo giới hạn về production coverage, không tự giả định hai environments giống nhau.

## 22. Ví dụ unit test: phân biệt blocked attempt và observed execution

Một detector thuần không tự tạo OS process. Nó nhận **event đã được chuẩn hóa**, trả finding với evidence semantics đúng.

```ts
import assert from "node:assert/strict";

type Evt = {
  source: "wrapper" | "os";
  kind: "execution_denied" | "process_created";
  service: string;
  environment: "production" | "staging";
  reason?: string;
};

type Finding = {
  id: string;
  severity: "high";
  observation: "BLOCKED_ATTEMPT" | "OBSERVED_PROCESS";
};

const NO_SPAWN_SERVICES = new Set([
  "profile-api",
  "catalog-api",
]);

function detect(e: Evt): Finding | null {
  if (e.environment !== "production") return null;

  if (e.source === "wrapper" &&
      e.kind === "execution_denied" &&
      e.reason === "UNEXPECTED_EXECUTABLE") {
    return {
      id: "DET-CMD-DENIED-001",
      severity: "high",
      observation: "BLOCKED_ATTEMPT",
    };
  }

  if (e.source === "os" &&
      e.kind === "process_created" &&
      NO_SPAWN_SERVICES.has(e.service)) {
    return {
      id: "DET-CMD-PROC-001",
      severity: "high",
      observation: "OBSERVED_PROCESS",
    };
  }

  return null;
}

const denied = detect({
  source: "wrapper",
  kind: "execution_denied",
  service: "profile-api",
  environment: "production",
  reason: "UNEXPECTED_EXECUTABLE",
});
assert.equal(denied?.observation, "BLOCKED_ATTEMPT");

const spawned = detect({
  source: "os",
  kind: "process_created",
  service: "profile-api",
  environment: "production",
});
assert.equal(spawned?.observation, "OBSERVED_PROCESS");

const legitimate = detect({
  source: "os",
  kind: "process_created",
  service: "document-worker",
  environment: "production",
});
assert.equal(legitimate, null);
```

**Giới hạn của ví dụ:** `service` phải được gắn từ trusted workload inventory, không phải do client chọn. Mẫu chưa có process entity ID, exception TTL, approved binary profile, observer confidence, sensor health, actual side effects hoặc incident routing. Đây là **unit demonstration**, không phải production SIEM detection.

### 22.1. Test policy wrapper mà không spawn

Fake process adapter có thể ghi số lần OS spawn được yêu cầu:

```text
input operation = forbidden
audit event = execution_denied
mock_spawn_calls = 0
expected detector = BLOCKED_ATTEMPT
```

Nếu `mock_spawn_calls > 0`, application boundary đã không chặn đúng, dù HTTP response có thể là 4xx. Với approved operations, mock xác nhận executable path là fixed và arguments là tách biệt; không đưa user input thành arbitrary executable/option names.

### 22.2. Test không làm lộ secrets

Tạo fake argument chứa marker `TEST_SECRET_DO_NOT_EXPOSE`. Test rằng marker không xuất hiện trong:

- Prometheus metrics labels.
- Alert summary/description/ticket.
- Normalized event store dành cho người xem không có quyền.
- Application log dòng lỗi thông thường.

Nếu hệ thống có restricted raw evidence store, kiểm tra access control, redaction, encryption và retention theo policy. **Không dùng production secret thật trong test**.

### 22.3. Test độ phủ trên OS/container

Thêm tests theo platform thực tế:

- Linux process lifecycle trên kernel version đang chạy.
- Windows 4688/Sysmon event mapping khi sources được bật.
- Kubernetes host/container/pod metadata và exec API audit khác nhau.
- PID namespace, parent exit, process short-lived.
- Agent restart, version upgrade và collector backpressure.
- Egress correlation và clock skew.
- Alert routing, suppression TTL và on-call acknowledgment.

Mọi test có process thật phải dùng môi trường và executable vô hại **được cấp phép**.

## 23. Các phản ví dụ đáng chú ý

### 23.1. “Chỉ cần keyword `bash` là đủ”

Không. Process có thể dùng interpreter khác hoặc tool hợp lệ với options nguy hiểm. Keyword là tín hiệu hỗ trợ; policy-based executable/operation allowlist và runtime observation quan trọng hơn.

### 23.2. “Bất kỳ shell process nào cũng là RCE”

Không. CI/CD, backup, diagnostics và maintenance có shell hợp lệ. Cần baseline và evidence theo workload/identity/change. Nhưng một web API được thiết kế **không bao giờ spawn** thì một process con là tín hiệu mạnh.

### 23.3. “Denied event chứng minh attacker đã chạy command”

Sai. Denied attempt cần điều tra nhưng **chưa phải observed process**. Tách label và severity để phản ánh đúng bằng chứng.

### 23.4. “Process exit 1 là không có hậu quả”

Sai. Side effect có thể xảy ra trước exit. Cần process tree, file/network/DB observations và policy context.

### 23.5. “Log toàn bộ argv sẽ giảm thời gian triage”

Có thể lộ tokens, PII, URLs có chữ ký và secrets. Dùng template ID/argv redaction/restricted evidence.

### 23.6. “Wrapper là đủ”

Không. Third-party dependency hoặc code path khác có thể spawn ngoài wrapper. OS telemetry và runtime enforcement bổ sung.

### 23.7. “Có OS audit là đủ”

Không. OS event có thể thiếu business context hoặc request lineage; parser/sensor có thể bỏ sót in-process execution. Kết hợp instrumentation và source health.

### 23.8. “Không có process event tức là không có injection”

Không. Sensor có thể down hoặc attack ở SQL, browser, template/in-process, LLM tool workflow. Chỉ kết luận trong phạm vi visibility đã được chứng minh.

### 23.9. “Tắt alert noisy là xong”

Không. Phải điều chỉnh baseline, grouping và exception scope/TTL; giữ high-confidence violations hoạt động.

### 23.10. “Tự động kill toàn cluster khi phát hiện shell”

Hành động quá rộng có thể phá availability và mất bằng chứng. Containment cần quyền, blast-radius analysis, rollback và runbook đã được phê duyệt.


## 24. Bài tập tự đánh giá có đáp án

### Bài A — Blocked attempt và successful execution

`image-api` ghi event:

```json
{
  "event": "execution_denied",
  "reason": "UNEXPECTED_EXECUTABLE",
  "service": "image-api"
}
```

**Câu hỏi:** có thể thông báo “image-api đã thực thi shell” không?

**Đáp án:** Không. Event này chỉ chứng minh application policy **ghi nhận attempt bị từ chối**. Cần OS process evidence mới kết luận process được tạo. Alert có thể high vì ngoài policy, nhưng observation là **BLOCKED_ATTEMPT**.

### Bài B — Web API thuần có child process mới

`profile-api` không được spawn bất kỳ process nào, nhưng OS sensor ghi event `process_created` thuộc workload này.

**Đáp án:** Đây là high-confidence policy violation; điều tra parent/process identity, deployment, service account, diagnostic session và side effects. Không cần chờ thấy metacharacters trong request mới alert.

### Bài C — CI runner thường xuyên tạo shell

Một CI runner chạy shell nhiều lần trong workflow hợp lệ.

**Đáp án:** Không nên áp rule “mọi shell đều high” giống request-serving API. Baseline CI có job identity, approvals, repository permissions, secrets scope, expected process tree và network policy riêng.

### Bài D — Process exit nonzero

Một process đáng ngờ exit code 1.

**Đáp án:** Không được xem nó vô hại chỉ vì thất bại. Có thể đã tạo file, đọc secret hoặc mở connection trước khi exit. Cần evidence cho side effects và quyền của service.

### Bài E — Không có OS process event

Wrapper ghi `execution_denied`, còn sensor không có process event.

**Đáp án:** Nếu sensor healthy, điều này **phù hợp** với attempt bị chặn, nhưng không chứng minh không có bất kỳ process nào khác. Nếu sensor down/drop, đó là coverage gap; cần ghi rõ confidence.

### Bài F — Lộ API key trong command line

Process telemetry có arguments chứa signed URL/token.

**Đáp án:** Không đưa raw argv vào pager/chat/Prometheus labels. Dùng redacted event metadata, restricted evidence access, retention, audit và xử lý secret rotation nếu có exposure thực sự.

### Bài G — Process name không xác định danh tính

Rule kiểm tra `Image.endsWith("/converter")` để allowlist approved converter.

**Đáp án:** Basename/path có thể bị trùng hoặc binary bị thay. Kết hợp signed image/digest/file integrity, workload identity, package provenance và trusted process metadata; rule substring là heuristic, không phải bảo đảm.

### Bài H — PID của hai containers đều bằng 1

Hai containers có process `pid=1`.

**Đáp án:** PID riêng không phải unique global process identity. Dùng container ID/pod UID/host PID namespace, start time và process entity ID khi có.

### Bài I — Alert correlation dựa timestamp

Một container xử lý 3.000 requests/s, process event xuất hiện 20 ms sau một request.

**Đáp án:** Không thể gán actor bằng timestamp đơn thuần. Cần trusted trace/job linkage, parent-child/process identity hoặc mô tả “actor chưa xác minh”.

### Bài J — Rule bị noise vì batch job

Một formatter approved được gọi 2.000 lần đầu tháng.

**Đáp án:** Tách **approved high-rate** metric khỏi **unexpected executable** high-confidence alerts; tune threshold theo job class, quota và baseline. Không tắt mọi process alerts dưới worker.

### Bài K — Kubernetes audit có `pods/exec` event

Có một API audit event về interactive exec vào pod.

**Đáp án:** Nó nói về một Kubernetes API action, không chứng minh toàn bộ OS process activity hay rằng process cụ thể đã chạy thành công. Correlate với host process events, actor authorization và maintenance evidence.

### Bài L — Process alert không thấy SQL injection

Một SQL injection có thể truy vấn trái quyền mà không tạo OS process.

**Đáp án:** Command execution alert không bao phủ các injection không dẫn tới process spawn. Cần database/query audit, parameterization, authz và monitoring riêng cho sink.

### Bài M — Một utility không dùng shell nhưng đọc file trái phép

App dùng `spawn` với `shell:false` nhưng người dùng được chọn arbitrary file path và options.

**Đáp án:** Shell injection có thể đã giảm, nhưng vẫn có file access/option injection và authorization bugs. Cần allowlisted operations/options, opaque resource IDs, path confinement và runtime sandbox.

### Bài N — Synthetic test PASS ở staging

Synthetic event từ staging đến SIEM và pager đúng.

**Đáp án:** Chứng minh đường test ở staging, không tự khẳng định production sensor coverage. Cần inventory production, health/dropped-event metrics và test/assurance phù hợp policy.

### Bài O — Agent báo healthy nhưng process rule im lặng

Agent heartbeat PASS, nhưng process creation mapping từ `Image` sang `process.executable` bị lỗi sau upgrade.

**Đáp án:** Heartbeat một mình không chứng minh detection hoạt động. Cần synthetic known-event/mapping test, schema health và alert về coverage gap.

### Bài P — Alert tự động cô lập workload

Một rule high-confidence muốn tự động cô lập node production.

**Đáp án:** Cần phê duyệt containment automation, đánh giá blast radius, evidence preservation, rollback, circuit-breaker và incident lead policy. Không cho mọi pattern-level heuristic tự động kill hệ thống.

### Bài Q — Nhiều alert có cùng rule nhưng khác người dùng

Attacker có thể thay input để sinh hàng nghìn command lines khác nhau.

**Đáp án:** Dedupe bằng rule/service/workload/window và giữ event count; không tạo grouping key từ raw command/input. Nhưng vẫn phải xem actor/correlation ở restricted case evidence khi có độ tin cậy.

### Bài R — Forensic evidence không còn

Alert tới on-call sau khi raw process event hết retention.

**Đáp án:** Đây là operational gap: điều chỉnh retention/ingest-to-alert SLO, lưu evidence ref an toàn và đánh dấu mức độ xác minh bị hạn chế. Không tự khẳng định một kết luận chỉ từ alert summary.

## 25. Checklist code review và vận hành: Command Execution Alert

### Prevention và business boundary

- [ ] Mọi code path thực thi process được kiểm kê; có service owner và lý do nghiệp vụ.
- [ ] Nếu không cần spawn, workload policy cấm việc đó hoặc giám sát mọi spawn là vi phạm.
- [ ] Nếu bắt buộc spawn, executable cố định, arguments tách biệt, `shell:false` khi phù hợp.
- [ ] Input không được tùy chọn executable, command template, file path hoặc privileged options.
- [ ] Option injection, path traversal, file reading và external network side effects được đánh giá riêng.
- [ ] Runtime permissions/containers/seccomp/AppArmor/SELinux hoặc platform controls được chọn theo threat model.
- [ ] Authentication, tenant/object/action authorization áp trước capability invocation.
- [ ] Timeout, CPU/memory, file size, stdout/stderr capture và process tree quotas được cân nhắc.
- [ ] Monitoring không được viện làm lý do giữ shell concatenation hoặc thiếu authorization.

### Data sources và coverage

- [ ] Có OS/host/container process telemetry phù hợp deployment, không chỉ app wrapper.
- [ ] Linux audit/eBPF/EDR sources được kiểm tra trên kernel version thực.
- [ ] Windows audit 4688/Sysmon Event ID 1/PowerShell 4104 nếu dùng được bật, map đúng và có retention.
- [ ] Container process mapping gắn host/container/pod/workload identity, image digest và node.
- [ ] Kubernetes API audit được phân biệt với process creation trong container.
- [ ] Short-lived processes, PID reuse, namespace và parent-child identity có policy correlation.
- [ ] App wrapper ghi request/decision/outcome mà không log raw secrets.
- [ ] Monitoring biết những execution paths không quan sát được như in-process eval.
- [ ] Có inventory workloads bắt buộc sensor và coverage dashboard.
- [ ] Sensor heartbeat, dropped events, mapping errors, ingest lag và rule evaluation health được giám sát.

### Detection engineering

- [ ] Rule có ID, version, detection intent, data source, owner và false-positive assumptions.
- [ ] Baseline theo service/job/identity, không dùng một threshold/process allowlist toàn tổ chức.
- [ ] Process trái allowlist và app-to-shell bất thường có high-confidence detection.
- [ ] Rule phân biệt `execution_denied` với `process_created`.
- [ ] Command-line substrings chỉ là tín hiệu phụ; không coi là bảo đảm.
- [ ] Process identity xét image/path/provenance/digest khi có thể, không chỉ basename.
- [ ] Alert correlation dùng stable process/container/trace/job provenance, không gán actor từ timestamp.
- [ ] Có exception scopes/TTL/approval/audit, không suppress vô hạn.
- [ ] Dedupe giữ counts và source evidence, không xóa dấu burst.
- [ ] Có sensor-health/coverage-gap alert độc lập với suspicious process alerts.

### Privacy, severity và response

- [ ] Raw argv, signed URLs, credentials, PII và stdout/stderr không xuất hiện ở metrics labels hoặc public notifications.
- [ ] Structured event schema được version hóa và có trusted identity/provenance.
- [ ] Restricted forensic event store có RBAC, retention, audit và redaction.
- [ ] Severity dựa observed vs blocked, production, privileges, possible side effects, egress và business scope.
- [ ] Confidence/evidence quality được biểu diễn tách severity.
- [ ] Pager/ticket gắn đúng on-call team, owner và runbook.
- [ ] Runbook có triage, evidence preservation, containment, code fix và regression tests.
- [ ] Automated containment có scope, approvals, rollback và blast-radius guardrails.
- [ ] Closure record không phát biểu “không có ảnh hưởng” khi telemetry không đầy đủ.

### Kiểm thử và bảo trì

- [ ] Unit tests có approved vs denied vs actual observed fixtures.
- [ ] Mock spawner chứng minh blocked operation **không gọi OS spawn**.
- [ ] Integration tests kiểm tra app events, process telemetry và field mapping trên test workload.
- [ ] End-to-end tests kiểm tra rule → dedupe → pager/ticket → acknowledgment.
- [ ] Test sensor disabled/drop/backpressure và coverage alerts.
- [ ] Test duplicates, PID reuse, container mapping, missing trace và correlation ambiguity.
- [ ] Test raw args chứa test secret không xuất hiện ở notifications/metrics.
- [ ] Test maintenance exceptions, TTL expiration, image update và baseline versioning.
- [ ] Sau nâng OS/kernel, runtime, agent, SIEM pipeline hoặc service image, chạy regression tests.
- [ ] Kết quả viết bài này **không được coi là đã chạy tests hay đã QA học thuật**; vòng chuyên môn thuộc bước quy trình tiếp theo.

## 26. Kế hoạch triển khai theo giai đoạn

### Giai đoạn 1 — Khảo sát và chặn những đường không cần thiết

1. Kiểm kê services/worker jobs có khả năng spawn OS process.
2. Xác định process-free services và approved executables cho workloads cần thiết.
3. Xóa ghép shell command strings từ untrusted data; dùng fixed executable/argv/API an toàn.
4. Kiểm tra option/path validation, authz, least privilege và resource limits.
5. Chỉ định application owner cho từng process execution profile.

### Giai đoạn 2 — Nguồn telemetry và event schema

1. Chọn instrumentation wrapper và OS sensor phù hợp platform.
2. Map event kind, process identity, parent, workload, environment, policy decision.
3. Thiết kế redaction/privacy/retention trước khi mở raw argument collection.
4. Đo sensor coverage và ingest lag/dropped events.
5. Tạo synthetic events/test workload không gây side effects.

### Giai đoạn 3 — Detection và alert routing

1. Triển khai high-confidence policy violation rules trước.
2. Thêm baseline-aware heuristics và rate/network correlation sau.
3. Định nghĩa severity, evidence confidence, owner, dedupe và runbook.
4. Cài exceptions scoped/TTL, change controls và approval.
5. Test end-to-end synthetic events → on-call acknowledgment.

### Giai đoạn 4 — Cải thiện liên tục

1. Review alerts và false positives với application/platform owners.
2. Đánh giá những telemetry blind spots mới từ runtime upgrades và dịch vụ mới.
3. Theo dõi precision, sensor coverage, detection latency và response time.
4. Điều chỉnh baseline để phản ánh nghiệp vụ **mà không nới quyền vô hạn**.
5. Thêm regression tests khi sửa command-execution code hoặc deployment policy.
6. Diễn tập incident/containment theo quy trình được cấp phép.

## Ghi nhớ

**Command execution alert là một năng lực phát hiện và ứng phó**, dựa trên sự kiện application/OS cho biết workload đã yêu cầu, bị từ chối hoặc thực sự khởi tạo process. Giá trị lớn nhất đến từ việc định nghĩa rõ **workload được phép thực thi gì**, sau đó phát hiện những process/executable/operation/parent-child chains **đi ngược hợp đồng đó**.

Cần **phân biệt `execution_denied` với `process_created`**: một blocked attempt đáng điều tra nhưng không phải bằng chứng một lệnh đã chạy. Process telemetry cần nguồn và provenance đáng tin, xử lý PID/container namespace, thiếu trace, ingestion latency và sensor failures. Các rule chỉ match command-line substrings có nhiều điểm mù; dùng allowlist/policy context, correlation, sensor health và validation trên môi trường thực.

Cảnh báo chỉ hữu ích khi **có owner, severity, deduplication, evidence privacy và runbook**. Không log raw command/credential rộng rãi, không gán actor từ timestamp yếu và không tự kill toàn bộ workload từ một pattern chưa xác minh. Đồng thời phải sửa **root cause**: loại bỏ shell concatenation, dùng fixed executable/argv, giới hạn options/capabilities, kiểm tra authz và resource limits.

**Bất biến cuối cùng:** dữ liệu không tin cậy không được quyết định cú pháp lệnh hoặc capability ngoài policy; nếu một attempt/process trái policy xuất hiện, telemetry phải mô tả **đúng điều đã quan sát**, cảnh báo phải đến người có trách nhiệm với bằng chứng đủ an toàn để điều tra, và hệ thống vẫn phải có các lớp prevention độc lập kể cả khi sensor hoặc detector bị lỗi.









