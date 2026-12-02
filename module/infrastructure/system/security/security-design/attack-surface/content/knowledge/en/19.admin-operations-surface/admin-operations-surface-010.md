# Job scheduler

Job scheduler là thành phần lập lịch, khởi chạy và theo dõi các tác vụ tự động theo thời gian, sự kiện hoặc điều kiện. Tác vụ có thể là cron job trên máy chủ, Kubernetes CronJob, cloud scheduler, workflow orchestration, batch processing hoặc enterprise job scheduler. Các job thường chạy với quyền đọc/ghi dữ liệu, gọi API, truy cập object storage, thực hiện backup, đồng bộ dữ liệu, tạo báo cáo hoặc triển khai công việc vận hành.

Trong quản lý admin và operations attack surface, job scheduler là một control plane có khả năng khởi chạy code tự động và lặp lại với identity được cấp. Một job bị sửa có thể thực thi lệnh ngoài dự kiến, đọc secret, truy cập mạng nội bộ, trích xuất dữ liệu hoặc gây tải định kỳ. Một scheduler bị chiếm quyền có thể tạo job mới, thay lịch, thay image/script, đổi service account hoặc chạy lại một tác vụ đã hoàn thành. Vì vậy, cần kiểm soát cả định nghĩa job, trigger, execution identity, artifact, runtime, network, secret, output và lịch sử thực thi.

Mục tiêu là kiểm kê scheduler, job, workflow, trigger, owner, command/image, identity, secret reference, network path và execution history; giới hạn quyền tạo/sửa/chạy job; cô lập môi trường thực thi; bảo vệ artifact và input; kiểm soát retry/concurrency; và giám sát thay đổi. Inventory cần liên kết từng job với ứng dụng, environment, business purpose, schedule, execution identity, resource scope, dependencies, timeout, retry policy, data classification và bằng chứng xác minh.

## 1. Job scheduler là gì?

Job scheduler nhận định nghĩa tác vụ và quyết định khi nào, ở đâu, bằng identity nào và với tham số nào tác vụ được chạy. Scheduler có thể chỉ kích hoạt một command hoặc điều phối workflow nhiều bước có dependency, retry, timeout và trạng thái.

Các dạng phổ biến:

- **Time-based scheduler:** chạy theo lịch cố định hoặc biểu thức cron.
- **Event-driven scheduler:** khởi chạy khi nhận event, message hoặc webhook.
- **Queue-based worker:** lấy job từ queue và thực thi theo năng lực worker.
- **Workflow orchestrator:** điều phối nhiều task, dependency, approval và retry.
- **Kubernetes CronJob/Job:** tạo Pod để chạy tác vụ theo lịch hoặc một lần.
- **Cloud scheduler:** gọi HTTP endpoint, function, container job hoặc workflow.
- **OS scheduler:** cron, systemd timer hoặc Task Scheduler trên máy chủ.
- **Enterprise scheduler:** quản lý batch job xuyên nhiều hệ thống và môi trường.

Một job có thể chạy dưới dạng process trên VM, container, function, Kubernetes Pod hoặc remote agent. Mỗi loại có cách quản lý identity, filesystem, network, secret và log khác nhau. Cần inventory theo cả scheduler và runtime thực tế.

## 2. Job scheduler nằm ở đâu trong admin/operations attack surface?

Scheduler kết nối control plane, hệ thống nguồn, worker và các dịch vụ mà job sử dụng:

| Thành phần | Vai trò | Rủi ro cần xem xét |
|---|---|---|
| Scheduler control plane | Tạo/sửa/xóa job và lịch | Unauthorized job creation/change |
| Job definition | Command, script, image, arguments và environment | Command injection, malicious code |
| Trigger | Cron, event, webhook hoặc queue | Trigger spoofing, schedule abuse |
| Execution agent/worker | Chạy tác vụ | Host/container compromise |
| Service account/IAM role | Identity khi job truy cập tài nguyên | Overprivilege, credential reuse |
| Secret manager | Cấp credential cho job | Secret exposure, rotation gap |
| Artifact registry | Lưu image, package, script | Supply-chain compromise |
| Input/data source | Cung cấp tham số và dữ liệu | Injection, poisoned message |
| Output/storage | Lưu kết quả, log và file | Data leakage, unsafe output |
| Network layer | Cho phép job kết nối dependency | Lateral movement, SSRF, egress abuse |
| Retry/dead-letter system | Xử lý job lỗi | Retry storm, replay, duplicate effects |
| Admin console/API | Quản trị và điều phối | Privileged access, audit gap |

Một job chạy mỗi đêm có thể có quyền truy cập nhiều database và bucket hơn một ứng dụng online. Nếu job definition hoặc scheduler identity bị compromise, attacker có thể khai thác quyền tự động đó mà không cần tương tác trực tiếp với người dùng.

## 3. Control plane và execution plane

Nên phân biệt:

- **Control plane:** API/console quản lý scheduler, job definition, schedule, trigger, approval, identity mapping và policy.
- **Execution plane:** agent, worker, Pod, container, VM hoặc function thực thi job và truy cập tài nguyên.

Control plane quyết định code và tham số nào được chạy; execution plane cung cấp quyền và network path để code hoạt động. Tách hai plane giúp hạn chế tác động khi một worker bị compromise hoặc một tài khoản chỉ cần xem trạng thái.

```mermaid
flowchart TD
    A[Operator / CI-CD Identity] --> C[Scheduler Control Plane]
    C --> J[Job Definition / Schedule / Trigger]
    J --> Q[Execution Queue]
    Q --> W[Isolated Worker / Pod / Function]
    W --> D[Approved Data / API Dependencies]
    S[Secret Manager] --> W
    R[Artifact Registry] --> W
    W --> O[Output / Logs / Result Store]
    C --> L[Audit / Change Monitoring]
    W --> L
```

Không cấp quyền quản trị scheduler cho job runtime chỉ vì job cần đọc trạng thái của chính nó. Không dùng một execution identity có quyền sửa job definition hoặc tạo job khác nếu không có yêu cầu được phê duyệt.

## 4. Job definition và command execution

Job definition có thể chứa command, script, container image, entrypoint, arguments, environment variable, working directory, resource limit và dependency. Đây là một đơn vị triển khai code và cần được quản lý tương tự ứng dụng.

Rà soát:

- Command/script được lấy từ source repository nào?
- Ai có thể sửa definition hoặc tham số runtime?
- Có shell invocation hoặc dynamic command construction không?
- Image/package có được pin version hoặc digest không?
- Environment có chứa secret hoặc dữ liệu nhạy cảm không?
- Working directory và filesystem permission có giới hạn không?
- Job có quyền chạy với user/root hoặc capability nào?
- Definition có được review, test và version hóa không?
- Có thể xác định commit/artifact đã tạo ra một lần execution không?

Không cho phép user nhập command tùy ý nếu chức năng chỉ cần chọn một loại tác vụ. Dùng job template có tham số được validate, allowlist command/action và giới hạn execution identity.

## 5. Command injection và tham số đầu vào

Job có thể nhận input từ API, event, queue, database, file hoặc người vận hành. Nếu input được ghép vào shell command, SQL, script expression hoặc template, dữ liệu có thể thay đổi cấu trúc lệnh.

Rủi ro thường gặp:

- Nối tên file hoặc path vào shell command.
- Ghép tenant ID, report name hoặc date range vào SQL string.
- Dùng shell expansion hoặc eval với giá trị từ queue.
- Tạo URL hoặc command-line option từ input không được kiểm tra.
- Dùng template engine có khả năng thực thi expression.
- Truyền dữ liệu không tin cậy vào script interpreter.

Biện pháp:

- Ưu tiên API/library và argument array thay vì shell string.
- Validate type, length, range, enum và format theo schema.
- Dùng allowlist cho command, subcommand, file path và destination.
- Không gọi eval hoặc dynamic code execution với input.
- Dùng parameterized query cho database.
- Canonicalize path và kiểm tra path traversal.
- Không để input điều khiển executable hoặc interpreter.
- Tách data khỏi command và không serialize input vào shell script.

Nếu cần shell, truyền tham số riêng biệt và dùng quoting phù hợp với shell cụ thể; kiểm thử cả ký tự đặc biệt và encoding. Không giả định escape một chuỗi là an toàn trong mọi context.

## 6. Trigger, schedule và event source

Job có thể được kích hoạt bởi cron expression, timer, message, webhook, file arrival, database event hoặc thao tác thủ công. Mỗi trigger có thể tạo đường thực thi mới.

Rà soát:

- Trigger nào có thể khởi chạy job?
- Ai có quyền tạo hoặc thay đổi trigger?
- Event producer có được xác thực không?
- Webhook trigger có signature và replay protection không?
- Queue trigger có thể nhận message giả hoặc độc hại không?
- File trigger có kiểm tra nguồn, path và loại file không?
- Manual run có yêu cầu role/approval không?
- Trigger có thể chạy dồn dập hoặc tạo vòng lặp không?
- Job có thể bị kích hoạt đồng thời bởi nhiều trigger không?

Không xem event nội bộ là đáng tin tuyệt đối. Xác thực producer, schema, event identity và quyền trên resource trước khi thực hiện side effect.

## 7. Cron expression, timezone và daylight saving time

Schedule dựa trên thời gian có thể sai lệch khi timezone, daylight saving time (DST), đồng hồ hệ thống hoặc cấu hình lịch thay đổi.

Các câu hỏi:

- Schedule dùng UTC hay timezone địa phương?
- DST có thể làm một giờ bị bỏ qua hoặc chạy hai lần không?
- Khi scheduler downtime, job bị miss có được catch up không?
- Cron expression có bị hiểu khác nhau giữa provider và runtime không?
- Có schedule trùng nhau giữa các environment không?
- Lịch có được review khi đổi timezone hoặc region không?
- Thời gian chạy có thể ảnh hưởng đến backup, settlement hoặc batch window không?

Ưu tiên UTC cho job hạ tầng và đồng bộ dữ liệu nếu nghiệp vụ cho phép. Nếu lịch gắn với giờ địa phương, ghi rõ timezone và định nghĩa hành vi DST. Kiểm thử các mốc chuyển giờ và tránh giả định một cron expression có semantics giống nhau trên mọi scheduler.

## 8. Retry, backoff và misfire handling

Retry giúp job phục hồi khi dependency tạm thời lỗi. Tuy nhiên, retry không giới hạn hoặc catch-up quá nhiều job bị miss có thể tạo tải đột biến và lặp lại side effect.

Policy nên xác định:

- Số lần retry tối đa.
- Exponential backoff và jitter.
- Lỗi nào được retry và lỗi nào cần dừng.
- Thời hạn tối đa của job và tổng thời gian retry.
- Cách xử lý job bị miss khi scheduler downtime.
- Có catch up tất cả lần chạy bị bỏ lỡ hay chỉ chạy một lần mới nhất?
- Dead-letter queue hoặc failed state có owner xử lý không?
- Manual retry có audit và authorization không?

Không retry vô hạn hoặc retry ngay lập tức theo vòng lặp. Một job lỗi có thể tạo tải lớn lên database, API hoặc queue; cần circuit breaker, quota và alert.

## 9. Idempotency, duplicate execution và side effects

Job có thể chạy hai lần do scheduler failover, worker timeout, ack bị mất hoặc operator bấm run lại. Nếu tác vụ không idempotent, duplicate execution có thể tạo thanh toán trùng, gửi email lặp, ghi dữ liệu nhiều lần hoặc xóa nhầm tài nguyên.

Thiết kế:

- Gán execution ID ổn định cho mỗi lần chạy logic.
- Dùng idempotency key cho side effect như payment, provisioning hoặc external API.
- Dùng transaction, unique constraint hoặc deduplication record khi phù hợp.
- Phân biệt job ID, schedule occurrence ID và attempt ID.
- Ghi trạng thái trước/sau từng bước quan trọng.
- Có lock/lease để ngăn execution đồng thời khi cần.
- Xác định rõ job có thể chạy lại từ đầu hay resume từ checkpoint.
- Manual rerun phải hiển thị tác động và yêu cầu xác nhận phù hợp.

Không giả định scheduler bảo đảm exactly-once. Phần lớn hệ thống cần thiết kế cho at-least-once hoặc execution có thể lặp; idempotency phải được thực hiện ở tầng nghiệp vụ.

## 10. Concurrency, overlap và distributed lock

Một schedule mới có thể kích hoạt trong khi lần chạy trước chưa hoàn tất. Nhiều worker hoặc scheduler replica cũng có thể tranh chấp cùng một job.

Các lựa chọn:

- **Allow overlap:** cho phép nhiều execution đồng thời khi tác vụ độc lập.
- **Forbid overlap:** bỏ qua lần chạy mới nếu job cũ còn chạy.
- **Replace/cancel:** dừng lần chạy cũ trước khi bắt đầu lần mới, nếu thao tác an toàn.
- **Queue:** xếp các lần chạy vào hàng đợi.
- **Distributed lock/lease:** chỉ một worker giữ quyền thực thi trong thời gian xác định.

Rà soát:

- Có giới hạn concurrency toàn hệ thống, theo job và theo tenant không?
- Lock có TTL, renewal và fencing token phù hợp không?
- Worker chết có giải phóng lock không?
- Lock expiry có thể khiến hai worker cùng chạy không?
- Job có thể ghi đè output của lần chạy khác không?
- Tài nguyên dùng chung có transaction hoặc compare-and-swap không?

Không dùng lock đơn giản không có lease/ownership check cho tác vụ phân tán. Cần xử lý worker pause, network partition và lock hết hạn trong lúc tác vụ vẫn đang chạy.

## 11. Execution identity và least privilege

Mỗi job nên chạy với identity riêng hoặc identity theo nhóm tác vụ có cùng mức tin cậy. Identity đó quyết định job có thể đọc dữ liệu, gọi API, truy cập storage hoặc thay đổi hạ tầng nào.

Nguyên tắc:

- Tách execution identity khỏi scheduler administrator.
- Dùng service account, workload identity hoặc IAM role ngắn hạn khi hỗ trợ.
- Cấp quyền chỉ trên resource cần thiết và trong thời gian cần thiết.
- Tách quyền read, write, delete, deploy, export và administrative action.
- Không dùng tài khoản cá nhân hoặc shared admin account cho job định kỳ.
- Không chạy mọi job bằng cùng một role có quyền toàn hệ thống.
- Hạn chế quyền assume-role hoặc impersonate identity khác.
- Review service account và role binding định kỳ.
- Thu hồi identity của job đã retired.

Job backup có thể cần quyền đọc database và ghi backup bucket nhưng không cần quyền xóa database. Job report có thể cần read-only dataset và không cần quyền quản trị scheduler.

## 12. Secret và credential trong job

Job thường cần API token, database credential, certificate, cloud role hoặc SSH key. Credential có thể bị lộ qua job definition, environment, command-line argument, log, artifact hoặc output.

Biện pháp:

- Lưu secret trong secret manager/vault.
- Cấp secret vào runtime qua identity ngắn hạn hoặc mount được kiểm soát.
- Tách secret theo job, environment và mục đích.
- Không đặt secret trong command line, URL, source code hoặc container image.
- Không log toàn bộ environment hoặc command có credential.
- Giới hạn worker chỉ đọc secret cần thiết.
- Rotation và revoke phải có quy trình cập nhật job.
- Không ghi secret vào retry payload hoặc dead-letter message.
- Quét repository, pipeline log và artifact để tìm secret exposure.

Nếu job cần credential lâu dài do giới hạn hệ thống, dùng secret riêng, scope hẹp, owner rõ và ngày rotation. Không tái sử dụng credential của operator hoặc ứng dụng online.

## 13. Execution isolation và sandbox

Job nên được thực thi trong môi trường có giới hạn để code của một tác vụ không thể truy cập tùy ý host hoặc job khác.

Rà soát:

- Job chạy trong process, container, VM hay function?
- Có chạy bằng root hoặc privileged mode không?
- Filesystem có read-only ở nơi phù hợp không?
- Có giới hạn Linux capabilities, seccomp, AppArmor/SELinux hoặc sandbox tương đương không?
- Có giới hạn CPU, memory, process count, file descriptor và disk không?
- Có thể truy cập host filesystem, container runtime socket hoặc node credential không?
- Temporary directory có permission và cleanup phù hợp không?
- Worker có được tái sử dụng giữa tenant hoặc trust domain khác nhau không?

Ưu tiên execution environment ephemeral cho job không tin cậy hoặc job có nhiều tenant. Không mount Docker/container runtime socket vào job thông thường; không cấp hostPath hoặc host network nếu không có lý do được phê duyệt.

## 14. Container image, package và script supply chain

Job thường thực thi image, package hoặc script được tải từ registry/repository. Nếu artifact bị thay đổi, scheduler có thể tự động chạy code độc hại theo lịch.

Kiểm soát:

- Dùng registry/repository được phê duyệt.
- Pin image bằng digest hoặc artifact version bất biến khi phù hợp.
- Verify signature, provenance và build source nếu hệ sinh thái hỗ trợ.
- Quét dependency và image trước khi deploy.
- Hạn chế quyền push/tag/delete artifact production.
- Không tải script từ URL không kiểm soát tại runtime.
- Không dùng latest tag cho job quan trọng.
- Review dependency update và lockfile.
- Ghi lại artifact digest/commit cho từng execution.
- Có quy trình revoke artifact và rebuild worker khi compromise.

Một job chạy hàng ngày có thể tiếp tục sử dụng image cũ chứa lỗ hổng. Inventory cần ghi version/digest và trạng thái hỗ trợ của runtime.

## 15. Network access, egress và SSRF

Job có thể cần gọi API hoặc storage bên ngoài. Nếu script hoặc tham số cho phép URL tùy ý, worker có thể bị lợi dụng để truy cập internal service, cloud metadata hoặc management endpoint.

Rà soát:

- Job có network access đến subnet, VPC/VNet hoặc cluster nào?
- Egress có bị giới hạn theo hostname, IP, port hoặc proxy không?
- Có thể truy cập metadata endpoint không?
- Có thể truy cập Kubernetes API, node management, database admin hoặc internal dashboard không?
- URL từ input có được parse, resolve và validate không?
- Redirect có bị tắt hoặc validate lại không?
- DNS rebinding có được xét đến không?
- Network policy có tách worker theo trust level không?
- Flow log có ghi nhận destination bất thường không?

Áp dụng default-deny egress khi phù hợp. Job cần truy cập Internet không đồng nghĩa cần truy cập mạng quản trị nội bộ. Nếu job fetch URL từ user input, áp dụng SSRF protection ở application và network layer.

## 16. Input file, path và archive handling

Batch job thường xử lý CSV, ZIP, XML, JSON, PDF hoặc file do user/đối tác tải lên. File có thể chứa path traversal, archive bomb, malformed document hoặc payload kích hoạt parser vulnerability.

Biện pháp:

- Xác minh nguồn, content type và file signature; không tin extension.
- Giới hạn file size, record count, archive expansion ratio và nesting depth.
- Giải nén vào thư mục riêng, không cho path thoát khỏi working directory.
- Không ghi đè file hệ thống hoặc file của job khác.
- Chạy parser trong sandbox với resource limit.
- Cập nhật thư viện xử lý file.
- Quét malware khi phù hợp với threat model.
- Tách file input khỏi executable/script path.
- Xóa file tạm theo retention và bảo vệ output.

Không xử lý file upload bằng quyền root hoặc mount toàn bộ filesystem. Job nên chỉ đọc vùng input và ghi vùng output được cấp.

## 17. Scheduler API và quyền tạo job

Scheduler API/console có thể tạo, sửa, pause, resume, trigger hoặc xóa job. Một principal có quyền tạo job tùy ý thường có thể thực thi code với identity của worker.

Rà soát:

- Ai có quyền create/update/delete job?
- Ai có thể sửa command, image, schedule, environment hoặc service account?
- Ai có thể manual trigger hoặc replay job?
- API token có scope project/namespace/job cụ thể không?
- Có approval cho job production hoặc destructive action không?
- Có giới hạn loại runtime/image/command được phép không?
- Có thể tạo job mới để impersonate service account khác không?
- Có audit cho thay đổi và thao tác run không?

Không cấp quyền sửa schedule đồng nghĩa quyền sửa code nếu hệ thống có thể tách hai quyền đó. Tách operator chỉ được pause/resume khỏi author có thể thay definition và admin quản lý worker.

## 18. Kubernetes Job và CronJob security

Kubernetes Job/CronJob tạo Pod để thực thi tác vụ. Quyền tạo hoặc sửa CronJob có thể dẫn đến thực thi code trong namespace và với service account được chọn.

Rà soát:

- Namespace và service account nào được dùng?
- Pod template có image pin bằng digest không?
- SecurityContext có runAsNonRoot, readOnlyRootFilesystem và drop capabilities phù hợp không?
- Có privileged mode, hostNetwork, hostPID, hostIPC hoặc hostPath không?
- Service account token có cần thiết không; có thể tắt automount không?
- Resource requests/limits, activeDeadlineSeconds và backoffLimit có phù hợp không?
- ConcurrencyPolicy, startingDeadlineSeconds và successful/failed history limit có được cấu hình?
- Pod có network policy và egress restriction không?
- Ai có quyền create/update CronJob, Job, Pod và pods/exec?
- Admission policy có kiểm tra workload template không?

Ví dụ cấu hình tối thiểu mang tính minh họa:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-report
  namespace: reporting
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 300
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 1800
      template:
        spec:
          serviceAccountName: report-reader
          automountServiceAccountToken: false
          restartPolicy: Never
          containers:
            - name: report
              image: registry.example.test/report@sha256:approved-digest
              securityContext:
                runAsNonRoot: true
                allowPrivilegeEscalation: false
                readOnlyRootFilesystem: true
                capabilities:
                  drop: ["ALL"]
              resources:
                requests:
                  cpu: "100m"
                  memory: "128Mi"
                limits:
                  cpu: "500m"
                  memory: "512Mi"
```

Manifest chỉ là ví dụ. Cần kiểm tra trường hỗ trợ theo phiên bản Kubernetes và policy cluster; image, namespace, service account, schedule và resource limit phải phù hợp môi trường thực tế.

## 19. Cloud scheduler và managed job service

Cloud provider có thể cung cấp scheduler, batch service, function, container task hoặc workflow orchestration. Provider quản lý hạ tầng nền tảng nhưng khách hàng vẫn phải kiểm soát IAM, target, network, payload, secret và log.

Rà soát:

- Scheduler rule có thể gọi service/function/job nào?
- IAM role của scheduler có thể invoke resource ngoài scope không?
- Execution role của target có quyền gì?
- Event payload có thể chứa input do user kiểm soát không?
- Dead-letter queue và retry policy có được cấu hình?
- Cross-account target hoặc event bus có được phép không?
- Network/VPC connector có mở rộng reachability không?
- Cloud audit log có ghi create/update/disable/run không?
- Encryption và retention cho payload/output có phù hợp không?
- Service-linked role có quyền vượt nhu cầu không?

Không giả định managed service tự động giới hạn target hoặc execution role. Xác minh policy thực tế, account boundary và resource policy của từng target.

## 20. Job dependencies và workflow orchestration

Workflow nhiều bước có thể gồm task đọc dữ liệu, transform, export, upload và notify. Một bước bị compromise có thể làm sai dữ liệu hoặc truyền dữ liệu sang bước tiếp theo.

Rà soát:

- Dependency graph và thứ tự thực thi có được kiểm soát?
- Mỗi task có identity riêng hay workflow dùng một role chung?
- Output của task trước có được validate trước khi task sau sử dụng?
- Retry của một bước có lặp side effect của bước khác không?
- Có thể skip hoặc manually override một bước không?
- Approval gate có thể bị bypass bởi identity nào?
- Artifact hoặc intermediate file có được bảo vệ?
- Workflow có timeout và compensation/rollback?
- Secret có được truyền qua state payload hoặc execution history không?

Tách task theo quyền khi có thể. Không truyền credential qua workflow state hoặc output; dùng secret reference và identity federation. Validate output ở mỗi trust boundary.

## 21. Data access, export và destructive job

Job có thể đọc hoặc thay đổi lượng lớn dữ liệu trong một lần chạy. Các job export, purge, migration, retention cleanup hoặc reconciliation cần được phân loại rủi ro cao.

Kiểm soát:

- Xác định dataset, tenant và resource scope.
- Tách read-only khỏi write/delete role.
- Giới hạn batch size, row count và output destination.
- Yêu cầu approval cho destructive hoặc bulk export.
- Có dry-run và preview khi phù hợp.
- Dùng checkpoint, transaction hoặc rollback strategy.
- Ghi audit actor, job version, input scope và số lượng record.
- Bảo vệ output bucket/file và đặt retention.
- Xác minh quyền xóa theo policy và retention/legal hold.

Không cấp quyền xóa toàn bộ bucket hoặc database cho job chỉ cần xử lý một partition. Tác vụ cleanup phải có allowlist resource, điều kiện bảo vệ và khả năng dừng.

## 22. Environment separation và promotion

Job dev, staging và production có thể dùng cùng code nhưng khác data, credential, schedule và execution role.

Rà soát:

- Production job có chạy từ artifact đã promote qua staging không?
- Dev identity có thể trigger hoặc sửa production job không?
- Secret và service account có tách theo environment không?
- Job test có thể truy cập production database hoặc bucket không?
- Schedule có bị bật nhầm khi deploy staging không?
- Output và queue có tách môi trường không?
- Có quy trình promotion và rollback không?

Không dựa vào biến tên môi trường để giới hạn quyền. Dùng account/project/namespace, IAM policy và network segmentation riêng khi phù hợp.

## 23. Logging, output và sensitive data

Job có thể ghi log command, arguments, environment, input file, query result, exception và output. Những dữ liệu này có thể chứa secret hoặc thông tin nghiệp vụ nhạy cảm.

Nên ghi:

- Job ID, definition version, schedule occurrence và execution ID.
- Actor/trigger source và execution identity.
- Start/end time, duration, status và attempt count.
- Artifact digest, worker/node và environment.
- Dependency status và error category.
- Resource usage, timeout và retry.
- Output reference và record count.
- Manual run, cancel, pause và override.

Không log secret, token, connection string, toàn bộ environment hoặc payload nhạy cảm. Redact command argument có credential; giới hạn quyền truy cập log và output; đặt retention phù hợp. Với job xử lý PII, ưu tiên log metadata và số lượng thay vì record content.

## 24. Audit, monitoring và alerting

Audit phải liên kết được ai thay đổi job, ai kích hoạt execution, code nào được chạy, identity nào được dùng và tài nguyên nào bị tác động.

Sự kiện nên theo dõi:

- Job/trigger create, update, delete, enable và disable.
- Schedule, timezone, command, image, argument và environment change.
- Service account/IAM role change.
- Secret reference và permission change.
- Manual run, rerun, cancel và replay.
- Artifact publish, tag change và deployment.
- Worker join/leave, agent version và configuration change.
- Job timeout, failure, retry storm và concurrency spike.
- Egress destination và access bất thường.
- Output export, bulk delete hoặc data volume bất thường.

Metrics:

- Success/failure rate theo job và environment.
- Duration, queue age và schedule lag.
- Retry count, duplicate execution và dead-letter volume.
- Concurrent execution và worker saturation.
- Secret access, IAM assumption và authorization failure.
- Resource usage và egress volume.
- Job definition change ngoài change window.
- Job không có owner hoặc quá hạn review.

Alert khi một identity lạ sửa job production, một job mới yêu cầu quyền rộng, image digest thay đổi ngoài pipeline, job truy cập destination mới hoặc output volume tăng đột biến.

## 25. High availability và scheduler failover

Scheduler có thể chạy nhiều replica hoặc phụ thuộc database/queue để lưu trạng thái. Failover có thể tạo duplicate trigger, miss schedule hoặc thực thi job trùng.

Rà soát:

- Scheduler state có được lưu bền vững và backup?
- Leader election/lease có được cấu hình đúng?
- Khi node chết, job đang chạy được đánh dấu thế nào?
- Failover có thể trigger lại cùng occurrence không?
- Queue visibility timeout có phù hợp với job duration không?
- Clock synchronization có được giám sát?
- Scheduler outage có catch-up job quá hạn không?
- Recovery có thể tạo burst execution không?

Thiết kế cho duplicate execution và misfire. Sau outage, không tự động chạy tất cả job bị miss nếu chúng có thể tạo side effect hoặc tải đột biến; dùng policy catch-up theo từng job.

## 26. IaC, versioning và configuration drift

Scheduler, job definition, IAM, trigger, queue và network policy có thể được quản lý bằng IaC hoặc pipeline. Thay đổi thủ công có thể làm runtime khác source of truth.

Biện pháp:

- Quản lý job definition, schedule, identity và policy bằng IaC khi phù hợp.
- Review code/script và schedule trước production.
- Pin artifact version/digest và lưu provenance.
- Bảo vệ state file, pipeline token và repository.
- Dùng policy-as-code để chặn privileged container, broad IAM, public egress hoặc missing timeout.
- Phát hiện drift giữa desired state và runtime.
- Giới hạn console mutation và ghi nhận emergency change.
- Version hóa job definition và có rollback.
- Tự động gắn owner, purpose, environment và expiry.

IaC không thay thế kiểm tra runtime. Cần xác minh execution identity, network path, secret và artifact thực tế mà worker đã dùng.

## 27. Inventory cho job scheduler

Inventory cần ghi scheduler và từng job cụ thể. Một scheduler có thể điều phối nhiều tác vụ với owner, identity và mức tác động khác nhau.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | Scheduler ID, job ID, workflow ID, environment | Xác định tài sản |
| Ownership | Business owner, technical owner, on-call team | Giao trách nhiệm |
| Purpose | Business task, operational task, data processing | Phân loại tác động |
| Trigger | Cron/event/queue/manual, timezone, source identity | Hiểu đường kích hoạt |
| Definition | Command, script, image digest, args, version | Truy vết code |
| Execution | Worker type, namespace, node pool, sandbox | Đánh giá cô lập |
| Identity | Service account, IAM role, DB role | Quản lý quyền |
| Secrets | Secret reference, scope, rotation date | Bảo vệ credential |
| Network | Allowed destinations, egress zone, proxy | Giới hạn reachability |
| Data | Input/output source, classification, retention | Bảo vệ dữ liệu |
| Reliability | Timeout, retry, concurrency, idempotency | Kiểm soát vận hành |
| Governance | Approval, change ticket, IaC source, rollback | Truy vết thay đổi |
| Monitoring | Audit, metrics, alert, last execution | Phát hiện bất thường |
| Lifecycle | Active, paused, deprecated, expiry, review date | Quản lý vòng đời |
| Evidence | Config source, test date, observed_at | Xác minh |

Ví dụ bản ghi:

```yaml
job_id: nightly-invoice-report
scheduler: production-batch-scheduler
environment: production
owner: billing-operations
purpose: generate_customer_invoice_reports
trigger:
  type: cron
  expression: "0 2 * * *"
  timezone: Etc/UTC
execution:
  runtime: container
  image: registry.example.test/invoice-report@sha256:approved-digest
  run_as_non_root: true
  timeout_seconds: 1800
identity:
  workload_role: invoice-report-reader
  scheduler_admin_role: separate
secrets:
  references:
    - vault://billing/report-service
network:
  egress: approved-report-dependencies
  metadata_access: denied
data:
  input: approved-invoice-dataset
  output: private-report-bucket
  classification: confidential
reliability:
  max_attempts: approved-policy
  concurrency: forbid_overlap
  idempotency: execution_id
governance:
  production_approval: required
  rollback_version: tracked
lifecycle:
  status: active
  review_date: recorded-in-evidence
```

Các giá trị chỉ minh họa. Không lưu password, token, private key, raw payload hoặc dữ liệu khách hàng vào inventory; dùng reference đến secret manager và data catalog.

## 28. Kiểm thử job scheduler có phạm vi

Kiểm thử cần xác định scheduler, job, environment, trigger, execution identity, artifact, input và output. Dùng job test, dữ liệu giả lập và destination do nhóm kiểm soát.

Kế hoạch nên ghi:

- Scheduler ID, project/account/cluster và environment.
- Job/workflow ID và owner.
- Trigger type, schedule và event source.
- Command/image/script version và artifact digest.
- Execution identity và quyền tài nguyên.
- Secret reference được phép dùng, không sao chép secret vào bằng chứng.
- Network source, destination và egress scope.
- Giới hạn runtime, concurrency, retry và output size.
- Thao tác destructive hoặc production bị loại trừ.
- Điều kiện dừng, người liên hệ và rollback.
- Audit reference và nơi lưu kết quả.

Các bước xác minh an toàn:

1. Đối chiếu inventory với scheduler runtime, IaC và artifact registry.
2. Kiểm tra ai có quyền create/update/delete/trigger job.
3. Xác minh command, arguments, image digest và nguồn script.
4. Kiểm tra execution identity chỉ có quyền cần thiết.
5. Xác minh secret được cấp qua secret manager và không xuất hiện trong log.
6. Kiểm tra sandbox, user, filesystem, capability và resource limits.
7. Xác minh egress policy chặn destination ngoài scope.
8. Kiểm tra input validation, path handling và command construction bằng fixture.
9. Kiểm tra retry, duplicate, idempotency, overlap và misfire trong môi trường thử nghiệm.
10. Kiểm tra timezone/DST và catch-up behavior.
11. Đối chiếu audit log, output retention và alert.
12. Sau khắc phục, lặp lại test và cập nhật inventory.

Không chạy job destructive, bulk export, stress test hoặc trigger hàng loạt trên production trong kiểm thử thông thường. Không dùng input chứa secret hoặc dữ liệu thật nếu fixture giả lập đủ để xác minh.

## 29. Ứng phó khi scheduler hoặc job bị compromise

Khi phát hiện job lạ, command/image bị đổi, execution identity bất thường hoặc dữ liệu bị xuất trái phép, cần xác định scheduler, job definition và các lần chạy liên quan.

Quy trình xử lý:

1. Xác định scheduler, job ID, environment, worker, execution ID và owner.
2. Bảo toàn audit log, job definition version, artifact digest, queue metadata và network flow.
3. Pause trigger hoặc disable job theo incident plan để ngăn lần chạy mới.
4. Kiểm tra execution đang chạy; cancel hoặc isolate worker theo mức tác động.
5. Thu hồi scheduler token, execution credential và secret có thể bị lộ.
6. Xác định command/image/script, input, destination và resource đã truy cập.
7. Kiểm tra output, object storage, database và external API để đánh giá dữ liệu bị đọc/sửa/xóa.
8. Kiểm tra retry queue và dead-letter queue để ngăn job cũ tiếp tục chạy.
9. Rebuild worker từ artifact đã xác minh và khôi phục job definition từ source tin cậy.
10. Xác minh identity, egress, schedule và alert trước khi resume.
11. Cập nhật inventory, access policy, detection và incident finding.

Không chỉ xóa job definition nếu trigger, queue hoặc workflow state vẫn còn execution pending. Cần kiểm tra toàn bộ đường kích hoạt và các bản sao artifact/output liên quan.

## 30. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên dựa trên quyền execution, dữ liệu mà job truy cập, mức độ tin cậy của artifact/input và tác động của schedule/retry.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Privilege | Job chạy với identity có quyền đọc, ghi, xóa hoặc quản trị gì? |
| Code integrity | Script/image/package có nguồn và digest được xác minh không? |
| Trigger trust | Ai có thể kích hoạt job và event có được xác thực không? |
| Input | Có dữ liệu user/partner được đưa vào command, query hoặc path không? |
| Isolation | Worker có thể truy cập host, metadata hoặc job khác không? |
| Network | Egress có giới hạn và destination có được kiểm soát không? |
| Data impact | Job đọc/xuất/xóa dữ liệu nào và có approval không? |
| Reliability | Retry, concurrency, idempotency và misfire có an toàn không? |
| Governance | Production change có review, audit và rollback không? |
| Confidence | Runtime identity, artifact và network path đã được xác minh chưa? |

Các trường hợp thường cần ưu tiên cao:

- Job chạy bằng root, cluster-admin hoặc cloud-admin không cần thiết.
- User có thể sửa command/image hoặc tạo job với service account đặc quyền.
- Script hoặc image được tải từ nguồn không xác minh.
- Job nhận URL/path/command từ input không tin cậy.
- Worker có thể truy cập metadata, internal admin network hoặc database không liên quan.
- Job export hoặc delete dữ liệu lớn không có approval và audit.
- Retry/catch-up có thể tạo side effect hoặc tải đột biến.
- Secret được đặt trong command line, log hoặc artifact.
- Job production không có owner hoặc không có lịch review.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ job có owner, purpose và review date | Đo governance |
| Tỷ lệ job dùng identity riêng và least privilege | Đo quyền thực thi |
| Số job chạy privileged/root ngoài exception | Phát hiện rủi ro runtime |
| Tỷ lệ artifact pin digest và có provenance | Đo supply-chain integrity |
| Tỷ lệ job có timeout/resource limit | Đo execution control |
| Tỷ lệ job có idempotency và retry policy | Đo độ an toàn vận hành |
| Số job không rõ nguồn hoặc không có IaC | Phát hiện shadow automation |
| Số lần execution ngoài schedule/approval | Phát hiện trigger abuse |
| Tỷ lệ job có audit và egress monitoring | Đo khả năng truy vết |
| Số secret exposure trong definition/log | Theo dõi credential hygiene |
| Thời gian pause/revoke job khi incident | Đo hiệu quả containment |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không đánh giá an toàn chỉ bằng tỷ lệ job thành công; cần xét quyền, code, input, data access và behavior khi lỗi.

## 31. Ví dụ thực hành: job xuất báo cáo hóa đơn hằng đêm

Một nền tảng billing chạy job container lúc 02:00 UTC để đọc invoice, tạo file báo cáo và ghi vào object storage. Job được kích hoạt bởi Kubernetes CronJob, dùng service account có quyền đọc database và ghi bucket. Khi rà soát, nhóm phát hiện job chạy bằng root, image dùng tag latest, command nhận tên bucket từ một ConfigMap có thể sửa trực tiếp và retry không có idempotency key.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Container chạy root | Tăng tác động nếu parser hoặc dependency bị khai thác | Chạy non-root và drop capabilities |
| Image tag latest | Code có thể đổi mà không qua review | Pin digest và kiểm tra provenance |
| Bucket name lấy từ config mutable | Có thể chuyển dữ liệu đến bucket ngoài dự kiến | Allowlist destination và quản lý config qua review |
| Service account có quyền rộng | Compromise job có thể đọc dữ liệu khác | Tách role read dataset và write bucket cụ thể |
| Retry không idempotent | Tạo báo cáo trùng hoặc ghi đè | Stable execution ID và output version |

Nhóm tạo image digest bất biến, giới hạn service account, chuyển bucket allowlist vào policy được quản lý, đặt non-root/read-only filesystem/resource limits và thêm idempotency key. Job có timeout, retry/backoff và concurrencyPolicy phù hợp. Kiểm thử trong namespace staging xác nhận input path không thoát working directory, egress chỉ đến dependency đã duyệt, retry không tạo side effect trùng và audit truy được về commit.

Ví dụ cho thấy một job định kỳ có thể là đường truy cập dữ liệu quan trọng. Bảo vệ scheduler cần bao gồm artifact, identity, input, runtime, network và output.

## 32. Sai lầm thường gặp

- **Coi job là script nhỏ không cần review:** job có thể chạy với quyền rộng và tự động lặp lại.
- **Dùng chung execution identity:** một job bị compromise ảnh hưởng nhiều hệ thống.
- **Cho developer quyền tạo job tùy ý:** có thể biến scheduler thành cơ chế thực thi code.
- **Chạy container bằng root hoặc privileged:** tăng khả năng thoát khỏi isolation.
- **Dùng image latest hoặc tải script runtime:** khó truy vết code đã thực thi.
- **Ghép input vào shell command:** tạo command injection.
- **Không giới hạn network egress:** job có thể truy cập metadata hoặc internal service.
- **Đặt secret trong command/environment/log:** mở rộng nơi credential có thể bị lộ.
- **Retry vô hạn hoặc catch-up mọi lần miss:** tạo retry storm và side effect lặp.
- **Không có idempotency:** duplicate execution có thể gây thanh toán, export hoặc delete lặp.
- **Bỏ qua timezone/DST:** job chạy sai thời điểm hoặc hai lần.
- **Không kiểm tra workflow output:** dữ liệu không tin cậy có thể truyền sang bước đặc quyền.
- **Không audit manual run và definition change:** khó xác định ai khởi chạy code.
- **Chỉ xóa job mà quên queue pending:** worker vẫn có thể thực thi lần chạy cũ.
- **Không cleanup job cũ:** tạo shadow automation và credential không còn owner.

## 33. Checklist quản lý job scheduler

- [ ] Đã kiểm kê scheduler, job, workflow, trigger, owner và environment.
- [ ] Mỗi job có purpose, data classification, dependency và review date.
- [ ] Job definition, script và image được version hóa, review và truy vết.
- [ ] Artifact dùng nguồn tin cậy, digest/provenance và quy trình cập nhật.
- [ ] Command/arguments không ghép input không tin cậy vào shell hoặc interpreter.
- [ ] Trigger/event producer được xác thực và có replay protection phù hợp.
- [ ] Schedule có timezone rõ, xử lý DST, misfire và catch-up được định nghĩa.
- [ ] Execution identity riêng, least privilege và tách khỏi scheduler admin.
- [ ] Secret lấy từ secret manager, scope hẹp, rotation và không xuất hiện trong log.
- [ ] Worker/container chạy non-root, sandbox và resource limit phù hợp.
- [ ] Filesystem, input path, archive và temporary output được giới hạn.
- [ ] Network egress chỉ đến dependency được phê duyệt; metadata/admin access bị chặn khi không cần.
- [ ] Retry, backoff, timeout, concurrency và idempotency được xác định.
- [ ] Destructive/export job có approval, dry-run hoặc rollback khi phù hợp.
- [ ] Kubernetes CronJob/Cloud scheduler/OS scheduler có RBAC và policy riêng.
- [ ] Workflow task tách identity và validate output giữa các bước.
- [ ] Output, queue, DLQ và log có encryption, access control và retention.
- [ ] Audit bao phủ definition, trigger, manual run, identity, artifact và output.
- [ ] IaC, policy-as-code, drift detection và approval bao phủ cấu hình quan trọng.
- [ ] Có runbook pause/cancel, revoke secret và xử lý pending execution.
- [ ] Kiểm thử có scope, fixture, giới hạn runtime và điều kiện dừng.
- [ ] Job stale, orphan hoặc không owner được review và retire.
- [ ] Inventory có evidence, review date, exception và lifecycle status.

Job scheduler là cơ chế thực thi tự động có thể mang theo quyền truy cập và network reachability của workload. Khi tổ chức quản lý job definition như code, tách execution identity, cô lập worker, kiểm soát input và artifact, giới hạn retry/concurrency, bảo vệ secret và audit mọi lần chạy, scheduler có thể hỗ trợ vận hành đáng tin cậy mà không trở thành đường thực thi code hoặc truy cập dữ liệu ngoài ý muốn.
