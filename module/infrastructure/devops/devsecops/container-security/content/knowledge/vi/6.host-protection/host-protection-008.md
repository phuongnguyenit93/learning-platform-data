# Cấu hình nhật ký, đồng bộ thời gian và theo dõi tính toàn vẹn

## 1. Vì sao ba năng lực này phải đi cùng nhau?

Một node Linux chạy container có thể đã được cập nhật kernel, giảm Linux capabilities, bật seccomp và áp Pod Security Standards nhưng vẫn không được bảo vệ đầy đủ nếu đội vận hành **không biết điều gì đã xảy ra**, **không thể sắp xếp chính xác các sự kiện** hoặc **không phát hiện tệp hệ thống bị sửa trái phép**. Ba năng lực bổ sung cho nhau:

1. **Nhật ký (logging/auditing):** ghi lại sự kiện hệ thống, thao tác quản trị, trạng thái runtime và dấu hiệu bất thường.
2. **Đồng bộ thời gian (time synchronization):** giữ dấu thời gian đủ đáng tin để liên kết sự kiện từ host, container, Kubernetes API, registry và hệ thống CI.
3. **Giám sát tính toàn vẹn (file/configuration integrity monitoring):** phát hiện các thay đổi không nằm trong bản cấu hình, package hoặc image đã được phê duyệt.

Trong chương **Bảo vệ host** của module **DEVSECOPS_CONTAINER_SECURITY**, mục tiêu không phải chỉ cài một log collector hoặc tạo checksum. Người học cần xây một chuỗi bằng chứng xuyên suốt quá trình build, phân phối và chạy workload: **commit → image digest → manifest → node/runtime → hành vi quan sát được → thay đổi có hoặc không được phê duyệt**.

Ba yếu tố phụ thuộc lẫn nhau. Nếu đồng hồ node sai 8 phút, log của container có thể xuất hiện trước thao tác API đã tạo nó. Nếu log chỉ nằm trên node bị chiếm quyền, kẻ tấn công có thể xóa hoặc thay đổi chúng. Nếu baseline FIM được lấy sau khi host đã bị xâm nhập, so sánh checksum có thể khẳng định nhầm rằng trạng thái độc hại là “bình thường”.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Lập bản đồ nguồn log trên host Linux, container runtime và các thành phần Kubernetes.
- Thiết kế pipeline thu thập, truyền, lưu và truy vấn log theo nguyên tắc bảo mật, toàn vẹn và giới hạn tài nguyên.
- Phân biệt systemd-journald, syslog, Linux Audit và Kubernetes audit; biết khi nào mỗi nguồn có ích.
- Cấu hình và xác minh đồng bộ thời gian, phân biệt UTC, wall clock, monotonic clock và độ lệch đồng hồ.
- Xác định những tệp/cấu hình trọng yếu cần kiểm tra tính toàn vẹn và xây baseline đáng tin.
- Thực hành đọc log, quan sát đồng hồ, kiểm tra hash trong lab mà không sửa chính sách host production.
- Tạo cảnh báo và quy trình ứng phó khi mất log, lệch giờ hoặc xuất hiện thay đổi trái phép.

## 2. Threat model và ranh giới tin cậy

Xét một node Linux trong cluster Kubernetes chạy ứng dụng dịch vụ. Kubelet nhận khai báo Pod từ control plane, containerd/CRI-O kéo image và tạo container. Một log collector lấy sự kiện từ node và gửi đến hệ thống quan sát tập trung.

~~~mermaid
flowchart TB
    CI["CI / registry / image digest"] --> K["Kubelet + container runtime"]
    AP["Kubernetes API / admission"] --> K
    K --> P["Pod / container workloads"]
    H["Linux kernel + host filesystem"] --> L["journald / auditd / node logs"]
    K --> L
    P --> C["CRI stdout/stderr log files"]
    L --> AG["Node log collector"]
    C --> AG
    AG -->|"TLS + identity + queue"| S["Remote log store / SIEM"]
    T["Time sources tin cậy"] --> CH["Host clock / time synchronization"]
    CH -.-> L
    CH -.-> C
    CH -.-> AP
    F["FIM baseline từ nguồn đáng tin"] --> M["Integrity scanner / measurements"]
    H --> M
    M --> AG
    S --> I["Alerting / incident response"]
~~~

Đây là mô hình logic: trên thực tế control plane và CI có đồng hồ, log pipeline và domain tin cậy riêng. Không nên giả định một node có thể bảo vệ một bản ghi **khỏi chính root hoặc kernel đã bị chiếm quyền**; tính toàn vẹn mạnh hơn cần được hỗ trợ bởi dịch vụ ngoài node, chính sách quyền và bảo vệ nguồn bằng chứng.

### 2.1. Tài sản cần bảo vệ

| Tài sản | Câu hỏi bảo mật | Hậu quả khi mất khả năng bảo vệ |
|---|---|---|
| Host kernel và dịch vụ node | Ai thực hiện thao tác đặc quyền, khởi động dịch vụ, thay cấu hình? | Không truy được chuỗi tấn công hoặc thay đổi hệ thống |
| File cấu hình kubelet/runtime/systemd | Có ai sửa flags, unit file hoặc chính sách runtime? | Node chạy sai cấu hình, mất giới hạn bảo mật |
| Nhật ký host và container | Sự kiện có đầy đủ, đúng nguồn và được chuyển đi kịp thời? | Không phát hiện được hoặc không điều tra được |
| Đồng hồ host/control plane | Các sự kiện có dấu thời gian liên kết được không? | Sai thứ tự sự kiện, khó đánh giá thời điểm xâm nhập |
| Baseline FIM và kết quả kiểm tra | Baseline có được tạo từ trạng thái đã kiểm chứng không? | Báo cáo sai do baseline bị sửa hoặc được tạo sau xâm nhập |
| Danh tính collector, SIEM và quyền tra cứu | Ai có quyền gửi, sửa, xóa hoặc đọc log? | Log bị giả mạo, xóa hoặc làm lộ secret |
| Registry, image digest và bằng chứng CI | Artifact đang chạy có đến từ bản phát hành được duyệt không? | Khó phân biệt cập nhật hợp lệ và mã độc |

### 2.2. Kịch bản đe dọa

**Kịch bản A — Xóa dấu vết:** kẻ tấn công vào container, có thêm quyền ghi vào thư mục log host hoặc truy cập giao diện quản trị logging. Họ thử làm mất/gián đoạn log trong lúc hoạt động.

**Kịch bản B — Làm sai chuỗi thời gian:** clock nguồn bị lỗi, node mất đồng bộ hoặc cấu hình time service sai. Cùng một hành động xuất hiện với timestamp khác nhau ở gateway, Pod và API server.

**Kịch bản C — Sửa cấu hình để duy trì hiện diện:** attacker thay unit systemd, cấu hình runtime, binary hoặc file được mount nhạy cảm; dịch vụ vẫn hoạt động nên lỗi không lộ qua chỉ số sức khỏe thông thường.

**Kịch bản D — Lạm dụng log pipeline:** một workload cố tình tạo lượng log lớn để làm đầy đĩa, chiếm băng thông hoặc gây nghẽn collector. Nếu không giới hạn resource, cơ chế giám sát tự trở thành nguyên nhân mất dịch vụ.

**Kịch bản E — Baseline không đáng tin:** người quản trị tự cập nhật baseline ngay khi công cụ báo file lạ thay đổi mà không kiểm chứng release, vô tình “hợp thức hóa” thay đổi độc hại.

Các kịch bản có thể cùng xảy ra. Một kế hoạch phòng thủ tốt cần có **dấu hiệu phát hiện, kiểm soát hạn chế tác động và nơi lưu bằng chứng đáng tin** cho từng trường hợp.

## 3. Bản đồ nguồn nhật ký từ host đến container

Không có một log duy nhất chứa toàn bộ sự kiện. Hãy phân biệt **nhật ký hoạt động**, **nhật ký kiểm toán**, **sự kiện orchestration** và **dữ liệu đo lường**.

| Nguồn | Nội dung điển hình | Nơi xem / cách thu thập | Giới hạn |
|---|---|---|---|
| Kernel/journald | Kernel messages, unit start/stop, service errors | `journalctl -k`, `journalctl -u <unit>` | Một số thành phần không dùng systemd; rate limiting hoặc retention có thể làm thiếu sự kiện |
| Linux Audit (auditd/kauditd) | Các sự kiện theo audit rules: syscall, file/path, quyền, login | `auditctl`, `ausearch`, audit log collector | Chỉ thấy các nguồn/rules được cấu hình; có overhead và rủi ro log flood |
| Kubelet | Pod lifecycle, image pull, probe, start/stop và lỗi liên quan node | Journald hoặc nơi cấu hình kubelet ghi log | Không thay cho application logs hay API audit |
| Container runtime (containerd/CRI-O) | Lỗi image, sandbox, runtime/plugin, container lifecycle | Journald/service logs, runtime telemetry | Không ghi toàn bộ hoạt động bên trong ứng dụng |
| Container stdout/stderr | Logs do ứng dụng/process xuất ra | `kubectl logs`, tệp theo định dạng CRI và collector | Không tự chứng minh người dùng nào đã thay kernel/config |
| Kubernetes Events | Scheduling, image pull, readiness, eviction và thông điệp controller | `kubectl describe`, `kubectl get events` | Events có retention hữu hạn; không phải audit trail lâu dài |
| Kubernetes API audit | Request tới API server: ai, verb, resource, kết quả | Audit backend do control plane quản lý | Tách khỏi Linux kernel audit; có thể không sẵn có trên managed clusters |
| Node metrics/runtime security | CPU/RAM, process exec, syscalls bất thường, network activity | Monitoring agent, eBPF/audit theo quyền | Metrics tổng hợp không thay thế bản ghi sự kiện chi tiết |
| Registry/CI | Ai build, push, ký hoặc thay image; build ID và digest | CI audit, registry logs | Nằm ngoài node; cần tương quan với log runtime |

**Phân biệt quan trọng:** `auditd` theo dõi các sự kiện của kernel Linux trên host; **Kubernetes audit** do API server ghi những request tới Kubernetes API. Bật cái này **không tự bật** cái kia.

### 3.1. Thiết kế sự kiện có đủ ngữ cảnh

Một sự kiện chuẩn hóa nên mang:

- Timestamp có múi giờ hoặc biểu diễn UTC chuẩn, kèm độ chính xác/nguồn thời gian khi cần.
- Tên cluster, environment, node, namespace, Pod UID, container ID, image digest.
- Actor hoặc service account, command/operation, tài nguyên chịu tác động.
- Source type, severity, outcome, request/trace ID và correlation ID nếu hợp lệ.
- Mã policy/rule phát hiện, ID phiên bản detector, đường dẫn tham chiếu raw event.

Ví dụ cấu trúc JSON minh họa (không phải schema bắt buộc của Kubernetes):

~~~json
{
  "timestamp": "2026-12-14T09:15:31.245Z",
  "source": "node-security-agent",
  "cluster": "training-cluster",
  "node": "node-02",
  "namespace": "payments",
  "pod_uid": "EXAMPLE-POD-UID",
  "container_id": "EXAMPLE-CONTAINER-ID",
  "image_digest": "sha256:EXAMPLE",
  "event_type": "sensitive_file_change",
  "path": "/etc/systemd/system/example.service",
  "severity": "high",
  "policy": "host-integrity-v1",
  "change_ticket": null
}
~~~

Thông tin này là **minh họa về trường dữ liệu**. Collector không được giả định có mọi trường; thiếu trường phải được ghi nhận rõ và bổ sung bằng Kubernetes metadata hoặc inventory từ nguồn đáng tin.

## 4. Cấu hình journald: lưu, giới hạn và truy vấn

Nhiều bản phân phối Linux dùng **systemd-journald** thu nhật ký của unit systemd và các luồng liên quan. Cơ chế khác nhau theo distribution, đặc biệt với node tối giản hoặc immutable OS. Trước khi thay đổi, xác nhận node có dùng systemd hay không.

### 4.1. Volatile và persistent

Hai vị trí phổ biến:

- `/run/log/journal`: nhật ký volatile trong môi trường runtime, có thể mất khi reboot.
- `/var/log/journal`: nhật ký persistent trên filesystem, tồn tại qua reboot khi được cấu hình và còn dung lượng.

Ví dụ phần cấu hình quản trị trong `journald.conf` (chỉ áp dụng ở lab/host được phép):

~~~ini
[Journal]
Storage=persistent
Compress=yes
SystemMaxUse=1G
SystemKeepFree=2G
MaxRetentionSec=14day
RateLimitIntervalSec=30s
RateLimitBurst=10000
~~~

Đây là **giá trị ví dụ**, không phải chuẩn áp cho mọi node. Quota log phải được chọn theo dung lượng disk, traffic, SLO và yêu cầu lưu trữ. `Storage=persistent` giúp giữ log trên node nhưng **không ngăn root/node bị chiếm quyền xóa hoặc sửa log**; cần chuyển log ra nơi lưu tập trung để có bằng chứng mạnh hơn. Journald có thể áp quy tắc retention/rotation khác nhau theo cấu hình, trạng thái filesystem và disk pressure.

**Cần kiểm tra giới hạn tốc độ:** rate limiting giúp node chống bão log, nhưng có thể khiến sự kiện lặp bị bỏ bớt. Không dựa vào journald có rate limit để đảm bảo sự kiện security-critical nào cũng được giữ; nên có kênh audit và alert phù hợp cho những sự kiện đó.

### 4.2. Đọc log mà không thay đổi cấu hình

~~~bash
# Log từ boot hiện tại, hiển thị timestamp UTC:
journalctl -b --utc --no-pager -n 100

# Kernel messages trong boot hiện tại:
journalctl -k -b --no-pager

# Unit kubelet hoặc runtime nếu có trên node:
journalctl -u kubelet --since "1 hour ago" --no-pager
journalctl -u containerd --since "1 hour ago" --no-pager

# Danh sách các boot có log được giữ:
journalctl --list-boots
~~~

Các service có thể mang tên khác (chẳng hạn `crio`), hoặc logging chạy qua cơ chế khác journald. Không kết luận “không có lỗi” chỉ vì `journalctl -u containerd` không trả dữ liệu.

Một số log host yêu cầu quyền quản trị hoặc thành viên nhóm đọc journal. Cấp quyền đọc **tối thiểu**; logs có thể chứa token, tên tài nguyên nhạy cảm hoặc dữ liệu người dùng do phần mềm ghi sai.

### 4.3. Tính liên tục khi reboot và luân chuyển

Kiểm tra:

1. Sau reboot có còn bản ghi boot trước không?
2. Dung lượng log tăng trong một tình huống phát sinh lỗi liên tục như thế nào?
3. Rate limiting/rotation có làm mất sự kiện cần điều tra không?
4. Collector có chuyển log trước khi local retention hết hạn không?
5. Host vẫn chạy được khi collector hoặc mạng SIEM tạm thời không sẵn sàng không?

Đối với nút có ổ đĩa nhỏ, cần cân nhắc **buffer hữu hạn**, cơ chế backpressure và alert khi gần quota thay vì mở rộng local log vô hạn.

## 5. Linux Audit: ghi dấu thao tác nhạy cảm

**Linux Audit** theo dõi những sự kiện mà kernel và các thành phần userspace gửi vào cơ chế audit, theo policy/rules đang áp dụng. `auditd` thường làm nhiệm vụ nhận và lưu/forward các bản ghi audit trên Linux; khả năng phụ thuộc kernel config, distribution và policy.

### 5.1. Đọc trạng thái trước khi can thiệp

Trên host lab có công cụ Audit:

~~~bash
# Trạng thái audit subsystem:
sudo auditctl -s

# Danh sách các rule đang chạy:
sudo auditctl -l

# Tìm sự kiện theo key đã định nghĩa trong rule:
sudo ausearch -k identity_changes -ts recent
~~~

Các lệnh chỉ đọc này có thể yêu cầu `sudo`; nếu công cụ chưa cài hoặc kernel/audit config khác, cần tham khảo platform team. Không tự động cài hoặc bật audit trên node production chỉ để chạy bài lab.

### 5.2. Ví dụ watch rule trong lab

Một rule quan sát thay đổi tệp danh tính:

~~~bash
# Chỉ thực hiện trên máy lab được cấp quyền quản trị:
sudo auditctl -w /etc/passwd -p wa -k identity_changes
~~~

Rule minh họa ghi các thao tác được kernel audit diễn giải theo `w` (write) và `a` (attribute change) đối với đối tượng theo quy tắc watch. `-k identity_changes` gắn key tìm kiếm. Cần kiểm tra tương thích kernel, filesystem và cơ chế audit; một watch rule **không bảo đảm** phát hiện mọi cách thay đổi/giả mạo hệ thống nếu attacker kiểm soát kernel hoặc audit subsystem.

Quy tắc tạo bằng `auditctl` khi đang chạy thường **không phải cấu hình bền vững sau reboot**. Đối với hệ thống thật, quản lý rule bằng cơ chế của distribution và IaC theo quy trình có review, đo overhead và xác minh audit vẫn hoạt động sau reboot. Không hướng dẫn tắt audit vì gây overhead nếu chưa có quyết định vận hành rõ ràng.

### 5.3. Nên giám sát điều gì?

| Nhóm | Đối tượng ví dụ | Lý do |
|---|---|---|
| Identity và quyền host | `/etc/passwd`, `/etc/group`, `/etc/shadow`, sudo policy | Thay đổi tài khoản, quyền quản trị hoặc credential |
| Đăng nhập/SSH | SSH daemon config, auth logs, ssh authorized keys theo phạm vi hợp lệ | Truy cập quản trị ngoài kế hoạch |
| Systemd và khởi động | Unit files/override, cron/systemd timers | Thiết lập persistence hoặc đổi command chạy dịch vụ |
| Kubelet và runtime | Kubelet config, runtime config, flags trong systemd units | Thay cách node tạo/chạy container |
| Runtime/Kubernetes credentials | Certificate/configuration file liên quan node (chỉ metadata và access events) | Truy cập trái phép danh tính node |
| Security controls | Audit rule configuration, seccomp/LSM policy files, monitoring agent config | Hạ cấp cơ chế bảo vệ hoặc vô hiệu hóa giám sát |

Các đường dẫn trên là **ví dụ có điều kiện**, không phải mọi Linux distro đều dùng cùng cấu trúc. Khi thiết kế audit rule cần quyết định chính xác sự kiện muốn bắt, độ phủ rename/replace, giới hạn log volume và quyền đọc log; không đưa secret content vào log.

### 5.4. Linux Audit không phải Kubernetes Audit

Khi một service account tạo Pod trái phép, **Kubernetes API audit** hỗ trợ trả lời: danh tính nào, verb `create`, resource, namespace, thời gian và kết quả request. Linux Audit có thể thấy thao tác file/process trên node nhưng **không tự biểu diễn ý nghĩa RBAC của request tới API server**.

Muốn điều tra từ lệnh CI đến container mới xuất hiện, cần kết hợp ít nhất: CI log, API audit, kubelet events/runtime logs, image digest và tình trạng node.

## 6. Thu thập log container và tác động của vòng đời Pod

Ứng dụng container nên ghi log có cấu trúc vào **stdout/stderr**, thay vì ghi file bên trong image layer. Kubelet/runtime có thể lưu log theo định dạng CRI vào các đường dẫn trên node; triển khai phổ biến có `/var/log/pods` và symlink trong `/var/log/containers`. Đường dẫn chính xác phụ thuộc distribution/runtime và cấu hình node.

~~~bash
kubectl -n <namespace> logs <pod> -c <container> --timestamps
kubectl -n <namespace> logs <pod> -c <container> --previous --timestamps
kubectl -n <namespace> describe pod <pod>
kubectl -n <namespace> get events --sort-by=.lastTimestamp
~~~

Lệnh `--previous` chỉ hữu ích nếu container trước đó đã kết thúc và log vẫn còn. Khi Pod/Node bị thay thế, log local có thể đã mất; do đó cần **ship log từ node ra hệ thống tập trung** trước khi nó bị rotate, evict hoặc xóa.

Không ghi secret vào stdout/stderr. Một giá trị xuất hiện trong log có thể được sao chép qua collector, message queue, SIEM, backup và nhiều tài khoản có quyền xem. Redaction ở collector có ích, nhưng **ưu tiên ngăn dữ liệu nhạy cảm được ghi ngay tại ứng dụng**.

### 6.1. Metadata cần gắn trước khi lưu tập trung

Trong mỗi bản ghi container, nên cố gắng gắn:

- Cluster/environment/node.
- Namespace, Pod UID, container name/ID.
- Workload owner (Deployment/Job), image digest hoặc reference đáng tin.
- Source stream stdout/stderr và timestamp nguồn.
- Trace/request ID nếu có, không dùng các ID này làm credential.

Metadata có thể được enrich từ Kubernetes API, nhưng cần giới hạn quyền service account của collector: chỉ đọc những resource metadata thật sự cần. Không cấp quyền đọc `secrets` cho log collector khi không có nhu cầu hợp lệ.

### 6.2. Log rotation, retention và backpressure

Kubelet có cấu hình liên quan container log rotation như `containerLogMaxSize` và `containerLogMaxFiles`, nhưng cách cấu hình/hiệu lực phụ thuộc phiên bản kubelet và nền tảng managed Kubernetes. Không giả định `kubectl logs` là kho lưu lâu dài.

Khi collector tạm mất mạng:

1. Có buffer bền vững hoặc queue phù hợp để chịu mất kết nối ngắn hạn?
2. Buffer có trần dung lượng và cảnh báo disk pressure không?
3. Khi quá tải, log có bị drop hay hệ thống có thể bị block? Điều này có được mô tả trong runbook không?
4. Có phân luồng ưu tiên cho sự kiện bảo mật quan trọng không?
5. Khi kết nối hồi phục, có theo dõi backlog, duplicate events và thời gian ingestion lag không?

Đặt giới hạn resource cho collector để một Pod phát sinh log ồ ạt không làm nghẽn cả node. Đồng thời, không đặt limit quá thấp khiến collector bị OOM rồi làm mất log trong chính sự cố cần điều tra.

## 7. Lưu tập trung và bảo vệ tính toàn vẹn của log

Đối thủ chiếm quyền root trên node có thể có khả năng sửa hoặc xóa nhiều nguồn log local. Vì vậy, một chiến lược phòng thủ hợp lý là **chuyển dữ liệu sớm đến kho ngoài miền tin cậy của node**.

### 7.1. Các lớp bảo vệ cần thiết

| Lớp | Mục tiêu | Ví dụ kiểm soát |
|---|---|---|
| Transport | Ngăn nghe lén và giả mạo kênh chuyển log | TLS/mTLS, xác minh CA và danh tính collector |
| Authentication | Biết node/agent nào có thể gửi log | Workload identity, credential ngắn hạn, rotation |
| Authorization | Agent chỉ được ghi vào đúng stream/index | Phân quyền write-only cho ingest, tách quyền đọc/xóa |
| Retention | Giữ log đúng yêu cầu an ninh/vận hành | Chính sách thời hạn theo nguồn và mức độ nhạy cảm |
| Tamper resistance | Ngăn hoặc phát hiện sửa/xóa sau khi nhận | Object lock/WORM hoặc cơ chế append-only, audit truy cập, chữ ký/hash chain khi phù hợp |
| Confidentiality | Không làm lộ secret hoặc dữ liệu người dùng | Data minimization, redaction, mã hóa at-rest, RBAC đọc |
| Availability | Thu thập tiếp khi hệ thống khác lỗi | Buffer hữu hạn, retry, giám sát queue/lag/drop |
| Traceability | Chứng minh thứ tự, nguồn, tính đầy đủ | Source ID, sequence/offset, ingestion timestamp, schema version |

**TLS không bảo đảm log không bị sửa sau khi ghi vào kho.** Chữ ký/hash chain cũng không tự bảo đảm **không bị thiếu sự kiện** nếu attacker đã chặn logger trước khi bản ghi được tạo. Cần kết hợp monitoring về tốc độ ingest, heartbeat của agent, audit trên nơi lưu và kiểm tra gap.

### 7.2. Quyền truy cập và quản lý dữ liệu

Log có thể chứa địa chỉ IP, identifier người dùng, error stack và đôi khi là dữ liệu nhạy cảm. Thiết kế:

- Chỉ thu các trường cần cho vận hành và điều tra; tránh payload HTTP/secret toàn phần.
- Dùng chính sách phân quyền theo nhóm, tenant và mục đích truy cập.
- Ghi audit của các thao tác tìm kiếm, export, thay đổi retention, sửa hoặc xóa index.
- Mã hóa dữ liệu khi truyền và khi lưu, quản lý khóa ở hệ thống được phê duyệt.
- Có thời hạn lưu phù hợp với yêu cầu pháp lý/hợp đồng và chính sách tổ chức; không suy diễn một số ngày là bắt buộc ở mọi nơi.

### 7.3. Sự kiện cần alert tức thời

Đặc biệt theo dõi:

- Collector ngừng gửi dữ liệu dù node còn hoạt động.
- Số lượng log giảm đột ngột, tăng đột biến, hoặc ingestion lag vượt ngưỡng.
- Quyền xóa log/đổi retention hoặc cấu hình log pipeline bị thay đổi.
- Audit subsystem bất ngờ báo lỗi, backlog bất thường hoặc mất bản ghi.
- Log nguồn có timestamp lệch lớn so với ingestion timestamp.

Thêm `received_at` từ phía collector/store giúp điều tra việc nhận trễ, nhưng **không thay thế timestamp do nguồn tạo**.

## 8. Đồng bộ thời gian: nền tảng của timeline điều tra

Một vụ việc thường liên quan nhiều hệ thống:

~~~text
09:15:30 UTC  — API audit: service account tạo Pod
09:15:31 UTC  — kubelet: yêu cầu pull image
09:15:33 UTC  — runtime: container bắt đầu chạy
09:15:41 UTC  — runtime monitor: tiến trình bất thường
09:15:42 UTC  — SIEM: nhận cảnh báo
~~~

Nếu clock của node **chậm 3 phút**, log của kubelet có thể mang timestamp 09:12 trong khi API audit đúng giờ. Người điều tra có thể suy luận sai rằng container đã chạy **trước** khi Pod được tạo. Thậm chí khoảng thời gian ngắn cũng ảnh hưởng các phân tích dựa trên sequence, certificate validity hoặc token expiration.

### 8.1. UTC, timezone và clock

| Khái niệm | Ý nghĩa | Cần lưu ý |
|---|---|---|
| **UTC** | Chuẩn biểu diễn thời gian nhất quán | Ưu tiên timestamp có timezone `Z` hoặc offset rõ ràng |
| **Local timezone** | Cách hiển thị theo địa phương | Không nhầm đổi timezone với sửa clock; nên lưu log bằng UTC |
| **Realtime/wall clock** | Đồng hồ dân sự hệ điều hành | Có thể bị chỉnh/step theo đồng bộ hoặc quản trị |
| **Monotonic clock** | Đồng hồ tăng dần để đo duration trong cùng boot theo semantics kernel | Không dùng trực tiếp để so giờ giữa các host |
| **Boot ID** | Định danh một phiên khởi động của Linux | Kết hợp với monotonic timestamp để sắp sự kiện trên một node |
| **Clock offset** | Chênh lệch với nguồn thời gian tham chiếu | Cần đo và cảnh báo khi vượt yêu cầu dịch vụ |
| **Ingestion time** | Thời điểm SIEM nhận bản ghi | Có ích để phát hiện queue delay/gap nhưng không đồng nghĩa event time |

Khi muốn biết một thao tác mất bao lâu, nên dùng **monotonic time** trong chính tiến trình nếu công cụ hỗ trợ, thay vì trừ hai wall-clock timestamps có thể chịu điều chỉnh giờ. Khi cần tương quan cross-host, dùng UTC đã đồng bộ và lưu ý sai số/offset ước lượng.

### 8.2. NTP, NTS và PTP

- **NTP:** giao thức đồng bộ clock với các máy chủ thời gian. Trên Linux có thể dùng chrony, systemd-timesyncd hoặc dịch vụ tương đương. Chúng có khả năng/độ chính xác và policy khác nhau.
- **NTS (Network Time Security):** bổ sung xác thực bảo vệ trao đổi NTP qua cơ chế NTS trên những client/server hỗ trợ; cần xem trust anchors, DNS, TLS và khả năng kết nối.
- **PTP:** thường dùng ở môi trường cần độ chính xác cao hơn, có yêu cầu hỗ trợ phần cứng/network cụ thể; không phải mặc định bắt buộc cho mọi node container.

Chỉ chọn **một mô hình client time synchronization được quản trị rõ ràng** cho một host; tránh nhiều daemon cùng cố điều chỉnh clock mà không có thiết kế phối hợp. Cloud VM và managed nodes có thể đã có dịch vụ thời gian của nhà cung cấp.

### 8.3. Threat model của nguồn thời gian

- Nguồn NTP không tin cậy hoặc bị giả mạo có thể làm hệ thống lệch giờ.
- Mất kết nối time server dẫn đến drift lâu dài.
- Cấu hình hostname/DNS của time server bị thay đổi sẽ dẫn đến nguồn sai.
- Quản trị viên điều chỉnh giờ thủ công không có change record.
- VM suspend/resume, host migration hoặc clock instability gây bước nhảy.

Kiểm soát cần có: time sources do tổ chức phê duyệt, phân tách quyền sửa cấu hình, giám sát offset và reachability, lựa chọn xác thực NTS khi phù hợp, cảnh báo thay đổi clock đột ngột, và audit của hành vi quản trị thời gian.

## 9. Cấu hình và xác minh thời gian trên Linux

### 9.1. Kiểm tra trước, không thay đổi đồng hồ ngay

Các lệnh quan sát tương đối an toàn:

~~~bash
date --utc --iso-8601=seconds
timedatectl status
timedatectl show -p NTPSynchronized -p Timezone

# Nếu node dùng chrony:
chronyc tracking
chronyc sources -v
~~~

`timedatectl` cần systemd; `chronyc` chỉ hoạt động khi có chronyd và phù hợp cấu hình. `NTPSynchronized: yes` là một tín hiệu, **không phải cam kết mọi event timestamp đều chính xác tuyệt đối**. Kiểm tra cả offset, nguồn đồng bộ, trạng thái reachability và cảnh báo lịch sử.

### 9.2. Ví dụ chính sách nguồn chrony

Phần cấu hình minh họa trong `chrony.conf` tại **lab hoặc host được cấp quyền**:

~~~text
# Các tên host dưới đây là ví dụ, phải thay bằng nguồn time nội bộ được phê duyệt.
server ntp1.internal.example iburst
server ntp2.internal.example iburst
server ntp3.internal.example iburst

minsources 2
rtcsync
~~~

Lựa chọn `minsources 2` yêu cầu có ít nhất hai nguồn phù hợp trước khi cập nhật clock theo điều kiện của chrony; điều này giúp giảm phụ thuộc một nguồn nhưng **có thể khiến host chưa đồng bộ** nếu mạng hoặc hai nguồn không khả dụng. Thiết kế thực tế phải xét tính sẵn sàng, độ tin cậy và môi trường cloud.

Không sao chép đoạn cấu hình này sang node production nếu chưa xác nhận daemon đang quản lý thời gian, chính sách của nhà cung cấp, firewall/DNS và yêu cầu chính xác. Sau khi triển khai bằng hệ thống cấu hình được quản lý, kiểm tra lại `chronyc tracking` và `chronyc sources -v`.

### 9.3. NTS trong môi trường có hỗ trợ

Với phiên bản chrony và nguồn thời gian hỗ trợ NTS, cấu hình có thể dùng tùy chọn `nts` của `server` theo tài liệu phiên bản đó. Nhưng cần kiểm tra quá trình NTS-KE/TLS, chứng chỉ và firewall; NTS không tự bảo đảm độ chính xác nếu hệ thống chọn nguồn không phù hợp hoặc có lỗi mạng.

**Không tự gọi `chronyc makestep` hoặc chỉnh `date -s` trên node production** chỉ để làm log “khớp giờ”. Điều chỉnh bước lớn của wall clock có thể ảnh hưởng token/certificate validity, workload lập lịch và phân tích forensic. Nếu cần khắc phục lệch giờ nghiêm trọng, phối hợp platform team, lưu offset trước/sau và ghi change record.

### 9.4. Thiết kế ngưỡng cảnh báo

Không có một ngưỡng offset chung phù hợp mọi ứng dụng. Ví dụ trong môi trường không yêu cầu độ chính xác microsecond, đội vận hành có thể đặt:

- Alert **warning** khi offset vượt ngưỡng theo SLO trong một khoảng thời gian.
- Alert **critical** khi mất đồng bộ kéo dài hoặc offset ảnh hưởng xác minh token/chuỗi sự kiện.
- Bản ghi riêng khi clock step, nguồn NTP đổi hoặc daemon đồng bộ khởi động lại.
- Dashboard so sánh source timestamp và ingestion timestamp để phát hiện drift/queue lag.

Đặt ngưỡng dựa trên yêu cầu nghiệp vụ, độ chính xác log, môi trường ảo hóa và kết quả đo. Nếu timestamp chỉ có độ phân giải giây, không thể dùng nó để tuyên bố thứ tự chính xác ở mức millisecond.

## 10. Theo dõi tính toàn vẹn: xác minh điều gì đã thay đổi?

**File Integrity Monitoring (FIM)** so sánh trạng thái hiện tại của tệp/thư mục với một baseline đã được xác minh. Baseline có thể gồm hash nội dung, owner/group, mode, kích thước, thời điểm và một số thuộc tính khác.

**Không phải mọi thay đổi đều là tấn công.** Patch kernel, cập nhật container runtime, thay certificate hoặc cập nhật kubelet config có thể là thay đổi hợp lệ. Quy trình FIM cần trả lời: “File đã thay đổi thế nào?” và “Sự thay đổi có khớp một change/release được phê duyệt không?”.

### 10.1. Những gì nên đưa vào phạm vi FIM

| Nhóm | Ví dụ trên Linux/Kubernetes node | Điều cần xác minh |
|---|---|---|
| Cấu hình SSH/sudo | `/etc/ssh/sshd_config`, sudoers và include files | Quyền quản trị và truy cập từ xa |
| Danh tính host | `/etc/passwd`, `/etc/group`, các file liên quan | Tài khoản/nhóm mới hoặc bị sửa |
| Systemd và persistence | Unit files, override trong `/etc/systemd/system`, timers | Tiến trình lạ được chạy khi boot hoặc định kỳ |
| Kubelet/runtime | Các config/unit/flags của kubelet và containerd/CRI-O | Image policy, runtime endpoint, node security |
| Kernel modules/boot | Kernel image, modules, bootloader configuration | Thay đổi low-level execution path |
| Logging và time | journald, auditd, collector, chrony/time service config | Đường quan sát/timeline bị vô hiệu hóa |
| LSM/seccomp | AppArmor/SELinux profiles, security agent config, seccomp profiles trên node | Chính sách bị hạ cấp |
| Binary trọng yếu | kubelet, container runtime, sshd, sudo và công cụ quản trị | Binary bị thay thế ngoài package/release |
| Static Pod manifests | Thư mục static Pod cấu hình nếu node có sử dụng | Workload control-plane/host được thêm hoặc sửa |
| Image và deployment | Image digest, chữ ký, provenance, PodSpec | Artifact/khai báo thay đổi ngoài luồng phát hành |

Đường dẫn **tùy distribution và loại cluster**, đặc biệt với managed Kubernetes hoặc immutable OS. Không quét theo một danh sách cố định rồi tuyên bố an toàn khi hệ thống dùng đường dẫn khác.

### 10.2. Những nơi FIM gây nhiều nhiễu

Thư mục có thay đổi liên tục (cache, runtime sockets, logs, kubelet state, container writable layers) có thể sinh quá nhiều cảnh báo nếu so hash mọi file. Hãy:

- Chọn danh sách tệp cấu hình và binary có ý nghĩa bảo mật.
- Tách tài nguyên **bất biến cần giữ nguyên** khỏi tài nguyên **động cần giám sát bằng sự kiện/behavior**.
- Có rule ngoại lệ cụ thể theo đường dẫn hoặc kiểu thay đổi, không bỏ qua cả thư mục chứa dữ liệu quan trọng.
- Lập lịch đo phù hợp và ưu tiên file nhạy cảm khi có sự kiện nghi vấn.
- Kiểm tra symlink, mount, overlay filesystem và thuộc tính mở rộng khi xây baseline; một phép hash file đơn giản không nhìn thấy mọi kiểu thay đổi metadata.

### 10.3. “Đã đổi hash” không luôn có nghĩa “đã bị hack”

Hash trả lời **nội dung byte có khớp không**. Nó không tự trả lời:

- Ai thay đổi tệp?
- Thay đổi có được phê duyệt không?
- File có bị thay bởi symlink/mount ngoài dự kiến không?
- Một tiến trình đã đọc secret nhưng không sửa file có bị phát hiện không?
- Kernel hoặc FIM agent có đang bị attacker kiểm soát không?

Kết hợp FIM với audit events, change management, CI/package provenance, hash/chữ ký từ nguồn tin cậy và runtime telemetry để phân loại.

## 11. Xây và bảo vệ baseline FIM

Một baseline có giá trị phải được tạo từ trạng thái **known-good**. Không đơn thuần chạy công cụ init sau khi một cảnh báo nghiêm trọng rồi coi trạng thái mới là chuẩn.

### 11.1. Quy trình baseline đúng

1. **Khởi tạo host tin cậy:** node được tạo từ golden image hoặc quá trình provisioning được xác minh.
2. **Áp cấu hình đã phê duyệt:** kernel/runtime packages, kubelet config, logging, time, security agent.
3. **Ghi liên kết phiên bản:** OS image/package versions, node ID, cluster, CI/release record và thời điểm.
4. **Tạo baseline:** lựa chọn hash và metadata theo chính sách FIM, ghi rõ rule set/version.
5. **Bảo vệ baseline:** chuyển đến kho ngoài node có quyền ghi/xóa giới hạn, audit và tính toàn vẹn kiểm chứng được.
6. **Định kỳ so sánh:** trên node hoặc qua trusted measurement agent; gửi kết quả tới nơi lưu tập trung.
7. **Phân loại thay đổi:** đối chiếu change ticket, deployment window và nguồn package.
8. **Cập nhật baseline có kiểm duyệt:** chỉ sau khi xác minh thay đổi hợp lệ; lưu bản baseline cũ phục vụ điều tra.

### 11.2. AIDE — công cụ FIM theo baseline

**AIDE** (Advanced Intrusion Detection Environment) có thể tạo cơ sở dữ liệu thuộc tính/hash của các tệp theo quy tắc cấu hình, sau đó so sánh trạng thái hiện tại.

Ví dụ **cú pháp khái niệm** khi AIDE đã được cài và cấu hình trên máy lab:

~~~bash
sudo aide --init
sudo aide --check
~~~

Đường dẫn và cách “promote” database khởi tạo (ví dụ tên `aide.db.new`) phụ thuộc distribution và file cấu hình AIDE. **Không tự động ghi đè baseline thật bằng database mới sau khi phát hiện khác biệt**. Trước khi triển khai trên production, kiểm tra các thư mục loại trừ, chi phí I/O, quyền truy cập database và phương án bảo vệ baseline khỏi attacker có quyền root.

### 11.3. Kiểm tra tệp theo package manager

Package manager có cơ chế xác minh tệp đã cài:

~~~bash
# Trên hệ thống RPM (nếu có):
rpm -Va

# Trên một số hệ Debian/Ubuntu (nếu dpkg hỗ trợ và áp dụng):
dpkg -V
~~~

Những lệnh này **không phải** trình quét malware và cũng không kiểm tra mọi file ngoài package manager. Chúng có thể báo thay đổi hợp lệ ở file cấu hình, permission hoặc checksum. Cần hiểu chính xác định dạng kết quả và package metadata, kết hợp với change record.

### 11.4. Nguồn đối chiếu độc lập

Để giảm nguy cơ tin nhầm dữ liệu trên node đã bị kiểm soát:

- So sánh binary/config với **package hoặc golden image đã ký** từ pipeline phê duyệt.
- Liên kết image digest của các container đang chạy với registry/CI evidence.
- Lưu baseline trong storage độc lập, có versioning và quyền chỉ đọc cho node/agent.
- Nếu cần mức bảo đảm cao hơn, cân nhắc cơ chế đo/attestation, boot integrity hoặc hardware-backed root of trust phù hợp với nền tảng.

Ngay cả khi scanner báo “không đổi”, kết luận hợp lý là **không tìm thấy khác biệt trong phạm vi, thuật toán và thời điểm kiểm tra**, không phải chứng minh host không thể đã bị xâm nhập.

## 12. Linux IMA/EVM, fs-verity và dm-verity: khác gì FIM truyền thống?

Ngoài FIM theo lịch, Linux có các cơ chế hỗ trợ kiểm tra tính toàn vẹn ở mức thấp hơn. Chúng không đồng nghĩa:

| Cơ chế | Mục tiêu chính | Đặc điểm và giới hạn |
|---|---|---|
| **AIDE / FIM** | So sánh file và metadata với baseline | Thường kiểm tra theo lịch hoặc trigger, có thể phát hiện thay đổi sau khi xảy ra |
| **IMA measurement** | Ghi phép đo file vào measurement list theo policy | Hỗ trợ attestation; chính sách và nền tảng quyết định cái gì được đo |
| **IMA appraisal** | Đánh giá file có thỏa policy chữ ký/hash trước một số thao tác không | Có thể thực thi chính sách với key/trust và cấu hình kernel phù hợp |
| **EVM** | Bảo vệ tính toàn vẹn của metadata bảo mật trên file | Bổ trợ cho IMA/LSM; cần quản lý xattr/key/policy |
| **fs-verity** | Xác minh nội dung file được bật verity bằng Merkle tree khi đọc | Hữu ích với file được bảo vệ và read-only semantics, không tự cấp danh tính tin cậy cho digest |
| **dm-verity** | Xác minh tính toàn vẹn block device/immutable filesystem image | Phù hợp OS image/partition bất biến, cần root hash/trust chain đáng tin |

Chọn công nghệ dựa trên chiến lược host: node bất biến có thể ưu tiên signed OS image + dm-verity; node truyền thống cần FIM/audit; hệ thống có yêu cầu cao có thể dùng IMA attestation. **Không bật IMA/EVM enforcement đột ngột trên production** nếu chưa thử nghiệm, vì policy/key sai có thể chặn binary hợp lệ hoặc khiến node không khởi động/hoạt động bình thường.

Đối với container: scan/SBOM/signature ở **image layer** xác minh artifact khi build và phân phối; FIM/IMA trên **host** giám sát binary/config/node state; runtime monitoring kiểm tra hành vi sau khi khởi chạy. Ba lớp bổ sung nhau, không thay thế nhau.

## 13. Thực hành an toàn A — Đọc log và kiểm tra clock

Thực hành này **chỉ đọc trạng thái** trên host Linux lab được cho phép. Không sửa thời gian, restart daemon hoặc thay cấu hình host.

### 13.1. Thu thông tin nền

~~~bash
date -u --iso-8601=seconds
timedatectl status

# Chỉ nếu chrony đang được sử dụng:
chronyc tracking
chronyc sources -v
~~~

Ghi vào bảng:

| Mục cần ghi | Ví dụ cách giải thích |
|---|---|
| UTC hiện tại | Timestamp dạng ISO 8601 có `+00:00` hoặc `Z` |
| Time synchronization | Đang bật hay không; daemon nào thực sự quản lý |
| Nguồn tham chiếu | Nguồn time nào được chọn, có reachable không |
| Offset / thời điểm đo | Mức lệch do client báo và khoảng thời gian quan sát |
| NTP/NTS status | Có xác thực NTS không, có bằng chứng hay chỉ giả định |

Đừng sao chép token, số định danh nội bộ hoặc địa chỉ nhạy cảm từ output của node vào bài nộp công khai.

### 13.2. Đọc nhật ký host

~~~bash
journalctl -b --utc --no-pager -n 30
journalctl -k -b --no-pager -n 30
journalctl --list-boots
~~~

Nếu môi trường không có systemd, mô tả nguồn log tương ứng mà host dùng và lý do không thể chạy `journalctl`. Kiểm tra timestamp, timezone, nguồn unit/process và khả năng đọc boot trước.

### 13.3. Đọc trạng thái audit khi có quyền

~~~bash
sudo auditctl -s
sudo auditctl -l
~~~

Không thêm audit rule trên host này trong bài thực hành đọc-only. Ghi nhận audit đang bật hay không và lý do nếu không có công cụ. **Không suy luận** rằng mọi hoạt động trên node đã được ghi chỉ vì audit status là enabled.

### 13.4. Câu hỏi phân tích

1. Một event trong journal có timestamp UTC nhưng ứng dụng hiển thị giờ địa phương: đây là lỗi clock hay chỉ là cách hiển thị?
2. Khi container restart, log `--previous` và host journal có giữ đủ sự kiện không?
3. Nếu không có log ở `journalctl -u kubelet`, cần kiểm tra thêm nguồn nào trước khi kết luận kubelet không ghi log?
4. Nếu collector ngừng hoạt động 10 phút, log được giữ ở đâu, có nguy cơ bị rotate/đẩy node vào DiskPressure không?

## 14. Thực hành an toàn B — Phát hiện thay đổi bằng SHA-256

Lab này tạo **thư mục tạm riêng do bạn sở hữu**, tạo file cấu hình giả, tính checksum, thay đổi dữ liệu và phát hiện khác biệt. Không sửa `/etc`, kubelet, log hay binary hệ thống.

### 14.1. Tạo baseline trong thư mục tạm

~~~bash
LAB_DIR="$(mktemp -d)"
chmod 700 "$LAB_DIR"
cd "$LAB_DIR"

printf 'allowed_registry=registry.example.test\n' > settings.conf
sha256sum settings.conf > baseline.sha256
sha256sum --check baseline.sha256
~~~

Lần kiểm tra đầu thường trả `settings.conf: OK`. Đây là baseline cho **file do lab vừa tạo**, chưa chứng minh trạng thái của một host production.

### 14.2. Mô phỏng một thay đổi cần xác minh

~~~bash
printf 'privileged_mode=true\n' >> settings.conf
sha256sum --check baseline.sha256
~~~

Lần kiểm tra sau phải trả kết quả **FAILED** hoặc mã exit khác 0 vì nội dung đã thay đổi. Trong môi trường DevSecOps, kết quả này phải được đối chiếu release/change ticket. Không tự cập nhật `baseline.sha256` để làm kiểm tra xanh nếu chưa được người sở hữu hệ thống phê duyệt.

### 14.3. Dọn thư mục lab

Chỉ sau khi xác minh biến `LAB_DIR` trỏ đến đúng thư mục tạm bạn vừa tạo:

~~~bash
printf 'Lab directory: %s\n' "$LAB_DIR"
cd /
# Chỉ chạy nếu đã xác minh đây đúng là thư mục lab và không chứa dữ liệu khác:
rm -f -- "$LAB_DIR/settings.conf" "$LAB_DIR/baseline.sha256"
rmdir -- "$LAB_DIR"
~~~

Trên shell đã mở phiên khác hoặc khi biến `LAB_DIR` bị mất, không chạy lệnh xóa suy đoán. Việc lưu một bản hash trong cùng thư mục với file và cho cùng một user sửa được là **hạn chế cố ý của lab**; ở production baseline cần được bảo vệ độc lập và liên kết với nguồn cấu hình/ảnh đã được phê duyệt.

### 14.4. Ý nghĩa và giới hạn

- SHA-256 cho biết **cùng nội dung hay đã khác** theo hash được tính.
- Hash không biết **ai sửa**, **vì sao sửa** hoặc **bản mới có được phê duyệt không**.
- Attacker có thể đổi cả file và baseline nếu kiểm soát nơi lưu của cả hai.
- File integrity scanner cần quyền đọc phù hợp; dữ liệu đọc được không nhất thiết bao trùm file đã bị thay thế/mount hoặc metadata.
- Baseline đáng tin, quyền truy cập và sự kiện audit là thành phần không thể bỏ qua.

## 15. Liên kết ba năng lực trong một tình huống điều tra

Giả sử hệ thống cảnh báo file cấu hình container runtime thay đổi trên node ngoài change window. Cách phân tích có kiểm chứng:

| Bước | Câu hỏi | Bằng chứng |
|---|---|---|
| 1. Xác nhận | File nào, hash/owner/permission thay đổi gì? | FIM alert, baseline version, actual metadata |
| 2. Kiểm tra thời gian | Node có đồng bộ không, offset là bao nhiêu? | chrony/timesyncd status, time-source logs |
| 3. Sắp timeline | Có process nào sửa file và lúc nào? | Linux Audit, journald, runtime agent |
| 4. Kiểm tra quản trị | Có CI/change ticket hoặc thao tác người quản trị hợp lệ không? | IaC/deployment pipeline, change record, auth log |
| 5. Đánh giá tác động | Runtime đã restart? Pod mới có cấu hình khác? | Kubelet/containerd logs, Pod events, node state |
| 6. Liên hệ artifact | Image digest và provenance của workload nào đang chạy? | Kubernetes Pod status, registry/CI records |
| 7. Ứng phó | Đã cần cô lập node hay chỉ sửa drift cấu hình? | Incident severity, asset criticality, quyết định on-call |

Ví dụ event từ FIM ghi 09:14 UTC, journal có thao tác sửa lúc 09:11 UTC và API audit ghi Pod được tạo lúc 09:12 UTC. Nếu node chậm 5 phút, thứ tự này có thể bị hiểu sai. **Luôn giữ lại timestamp gốc và offset đã đo**, ghi cả ingestion time; khi tái dựng timeline, dùng khoảng sai số và các quan hệ nhân quả đã biết, không âm thầm sửa log gốc.

### 15.1. Phân loại kết quả

**Hợp lệ:** một đợt cập nhật node do pipeline phê duyệt, package có chữ ký, đúng change window và baseline được cập nhật sau review. Không nhất thiết là sự cố.

**Đáng ngờ:** thay đổi ngoài lịch, không khớp image/config được phê duyệt, audit cho thấy account bất thường hoặc log đột ngột mất. Cần mở điều tra và giữ bằng chứng.

**Nguy cơ cao:** binary runtime hoặc audit/time config bị sửa, đồng thời collector mất heartbeat hoặc xuất hiện process/mount trái phép. Có thể cần cô lập node và điều phối ứng phó sự cố.

Đừng đánh giá chỉ bằng severity của FIM. Một thay đổi nhỏ ở `/etc/systemd/system` có thể quan trọng hơn nhiều file cache thay đổi, tùy bối cảnh và quyền của người thực hiện.

## 16. Thiết kế cảnh báo hữu ích, giảm nhiễu

| Cảnh báo | Nguồn | Điều kiện định hướng | Phản ứng |
|---|---|---|---|
| Node mất log heartbeat | Collector/SIEM | Node còn Ready nhưng ingest dừng quá ngưỡng | Kiểm tra pipeline, disk, quyền collector, network; mở incident nếu log quan trọng |
| Tốc độ log tăng đột biến | Journald/CRI/collector metrics | Vượt baseline và buffer/rotation gần giới hạn | Tìm workload nguồn; bảo vệ disk/node và khả năng giữ log |
| Time drift | chrony/NTP metrics | Offset hoặc mất đồng bộ vượt ngưỡng SLO | Xác minh nguồn time/mạng; ghi timeline offset |
| Clock step bất thường | System logs/time daemon | Có điều chỉnh wall clock đáng kể ngoài change window | Xem quyền quản trị, nguồn thời gian, tác động certificate |
| File trọng yếu đổi ngoài lịch | FIM + change inventory | Hash/owner/mode thay đổi, không khớp bản phát hành | Bảo toàn bằng chứng, đối chiếu CI/config, đánh giá cô lập |
| Audit rule/config đổi | Linux Audit, FIM | Thao tác không thuộc danh tính/quy trình được duyệt | Chuyển security/on-call kiểm tra ngay |
| Binary/runtime thay đổi | FIM, package verification | Digest không khớp gói/image tin cậy | Không vội promote baseline; đánh giá host integrity |

Ngưỡng phải dựa trên số liệu thật: log rate của worker batch có thể khác API; chrony offset của host ảo hóa khác hệ thống cần PTP; tần suất thay file config có thể tăng trong rollout. Alert thiếu ngữ cảnh gây fatigue, còn alert quá rộng làm bỏ sót.

### 16.1. SLO cho log và integrity monitoring

Thiết lập mục tiêu rõ:

- **Coverage:** phần trăm node gửi journald/audit/container logs và FIM results đúng nguồn.
- **Freshness:** độ trễ p95/p99 từ event time đến SIEM ingest, kèm phân bố queue.
- **Completeness:** tỷ lệ sự kiện bị drop, số log gaps, số node không có heartbeat.
- **Clock health:** tỷ lệ node synced, offset vượt ngưỡng, nguồn time không reachable.
- **Integrity response:** thời gian từ thay đổi file nhạy cảm đến phát hiện, triage và quyết định.
- **Recoverability:** khả năng truy xuất log sau restart/replacement của node.

Không gộp tất cả thành một “logging enabled = yes”. Khả năng điều tra thực tế phụ thuộc việc sự kiện có được ghi, chuyển, giữ, truy vấn và liên kết hay không.

## 17. Quy trình ứng phó khi nghi ngờ host bị can thiệp

### 17.1. Phát hiện và triage

Thu thập ngay: node ID, cluster, boot ID, thời điểm phát hiện, trạng thái clock/offset, collector lag, file path/digest cũ mới, actor nếu biết, Pod/container đang chạy, runtime version và change window.

Xác định liệu có bằng chứng host compromise hay chỉ drift cấu hình:

- Chỉ một file đổi sau patch hợp lệ?
- Có nhiều nguồn log độc lập cùng mô tả thay đổi?
- Có hành vi bất thường liên quan credentials, service account, image pull hoặc process exec?
- Audit bị tắt/mất sự kiện không?
- Các node khác có nhận cùng bản cập nhật?

### 17.2. Giảm tác động

Nếu nghi ngờ node đã bị chiếm quyền, đội vận hành có thể cân nhắc ngừng schedule Pod mới (ví dụ cordon), áp network isolation ở lớp phù hợp, di chuyển workload và thu hồi credential liên quan. **Cordon không cô lập mạng, không dừng tiến trình đang chạy**. Việc drain/xóa Pod có thể làm mất bằng chứng trong container, nên cần cân bằng ứng phó và thu thập forensic.

Không chạy lệnh sửa clock, xóa log hoặc “accept baseline” để dọn cảnh báo trước khi xác minh. Những thao tác này có thể phá hỏng timeline hoặc làm mất chứng cứ.

### 17.3. Bảo toàn bằng chứng

- Thu log đã ship đến SIEM, Kubernetes API audit, registry/CI records.
- Khi được phép và có công cụ phù hợp, thu journald/audit state, metadata FIM, package inventory, node/runtime configuration.
- Ghi UTC timestamp và offset lúc thu thập; đánh dấu nguồn và chain of custody.
- Phân loại mức tin cậy: log local trên host nghi ngờ compromise có thể bị giả mạo; log remote có thể đáng tin hơn nhưng vẫn cần kiểm tra tính liên tục.
- Giới hạn quyền xem dữ liệu chứa secrets; dùng quy trình forensic do tổ chức phê duyệt.

### 17.4. Khôi phục

1. Xác định nguyên nhân: patch drift, credential, user access, lỗ hổng container escape, package supply chain, misconfiguration hay tấn công.
2. Đóng đường xâm nhập, thu hồi/rotate token và khóa có nguy cơ ảnh hưởng.
3. Nếu host integrity không còn đáng tin, ưu tiên **rebuild/reimage node từ golden image tin cậy** hơn là chỉ sửa vài file tại chỗ.
4. Redeploy các workload theo image digest đã được scan/verify; kiểm tra RBAC, security context và secrets.
5. Kiểm tra thời gian đồng bộ, logging pipeline và FIM baseline mới từ trạng thái sạch đã phê duyệt.
6. Theo dõi lại các alert, log heartbeat, drift và sự kiện runtime sau khôi phục.
7. Viết post-incident review, điều chỉnh policy, coverage và runbook.

Không coi “FIM check đã pass lại” là bằng chứng node sạch nếu chưa giải quyết nguy cơ attacker kiểm soát baseline, scanner hoặc kernel.

## 18. Những ngộ nhận phổ biến

| Ngộ nhận | Thực tế |
|---|---|
| “Bật journald là đã có log bất biến.” | Journald chủ yếu là lưu cục bộ; root/host compromise có thể ảnh hưởng log. Cần remote storage và quyền/tính toàn vẹn độc lập. |
| “Kubernetes Events đủ để điều tra truy cập API.” | Events là trạng thái hoạt động có TTL; cần Kubernetes API audit cho actor/verb/request. |
| “`kubectl logs` luôn giữ mọi log của Pod đã xóa.” | Log local theo CRI và rotation có vòng đời hữu hạn; cần log collection riêng. |
| “Timestamp ISO 8601 luôn đúng giờ.” | Format chuẩn không chứng minh đồng hồ đã đồng bộ; phải đo offset và nguồn. |
| “Đổi timezone thành UTC là đã đồng bộ thời gian.” | Timezone là cách hiển thị; clock offset cần NTP/PTP và xác minh. |
| “Chrony synchronized = thời gian mọi host chính xác tuyệt đối.” | Vẫn có sai số, nguồn không tin cậy, độ trễ và tình huống clock step. |
| “Hash không đổi tức không có tấn công.” | FIM chỉ quan sát phạm vi đã định; memory-only attack, đọc dữ liệu hoặc baseline bị chiếm có thể không đổi hash. |
| “Có FIM nên không cần audit.” | FIM chỉ ra thay đổi; audit giúp tìm actor/hành động/timeline trong phạm vi rules. |
| “AIDE báo thay đổi thì cứ update baseline.” | Phải xác minh change được phê duyệt trước, tránh chấp nhận trạng thái độc hại. |
| “Image đã ký chứng minh host không thể bị sửa.” | Image supply-chain và host file integrity là các ranh giới khác nhau. |
| “Log càng nhiều càng tốt.” | Log quá nhiều có thể lộ secret, làm đầy disk và gây mất sự kiện cần thiết. |
| “Cordon node đã cô lập được host.” | Cordon chỉ ngăn scheduling mới, không ngăn giao tiếp mạng hoặc xử lý đang chạy. |

## 19. Tình huống tự kiểm tra

### Tình huống 1 — Mất đồng bộ giữa API và node

API audit ghi Pod được tạo lúc 10:01:00 UTC, kubelet ghi kéo image lúc 09:58:05 UTC. Node vừa được phát hiện có clock chậm khoảng ba phút.

**Câu hỏi:** Có kết luận Pod chạy trước khi được tạo không? Cần giữ những timestamp nào?

**Gợi ý:** Chưa thể. Giữ timestamp gốc, ingestion timestamp, offset và thời điểm đo, chrony history/boot ID nếu có; tái dựng timeline có ghi rõ sai số.

### Tình huống 2 — File kubelet config bị sửa

FIM thấy config thay đổi, nhưng team platform vừa rollout phiên bản kubelet. Không có event CPU bất thường.

**Câu hỏi:** Xử lý bằng cách cập nhật baseline ngay không?

**Gợi ý:** Không. Đối chiếu change ticket, checksum từ release/OS package đáng tin, hiệu lực cấu hình và nhật ký sửa file; chỉ cập nhật baseline sau khi xác nhận thay đổi hợp lệ.

### Tình huống 3 — Collector mất kết nối trong sự cố

Trong 20 phút có lượng lớn request và container stderr tăng mạnh. Collector không thể gửi log ra SIEM, node gần hết dung lượng lưu trữ.

**Câu hỏi:** Phải phối hợp biện pháp nào?

**Gợi ý:** Kiểm tra buffer/quota, log rotation và ingestion lag, giới hạn lượng log không cần thiết, giữ sự kiện bảo mật ưu tiên, khôi phục pipeline, theo dõi DiskPressure. Không để cơ chế logging tự gây DoS node.

### Tình huống 4 — Pod log trống sau khi restart

Pod bị thay thế trong rollout, `kubectl logs --previous` báo không có log. SRE cho rằng không có sự cố.

**Gợi ý:** Log cũ có thể đã bị rotate/xóa hoặc Pod cũ không còn tồn tại. Xem central log store, node journald/kubelet/runtime logs, Events và rollout history.

### Tình huống 5 — Xác minh file bằng SHA-256

Một file config bị sửa, attacker cũng sửa được file chứa checksum baseline trong cùng thư mục.

**Câu hỏi:** Vì sao check có thể pass và phải cải thiện gì?

**Gợi ý:** Baseline không độc lập nên có thể bị làm giả. Lưu baseline trong kho có quyền riêng, versioning/immutability hoặc chữ ký, đối chiếu CI/OS image và audit.

### Tình huống 6 — Cần chọn một nguồn log

Service account có quyền `create pods` bất thường. Một container mới xuất hiện trên node và bắt đầu chạy tiến trình ngoài kế hoạch.

**Câu hỏi:** Dùng Linux Audit hay Kubernetes audit để xác định ai gửi request tạo Pod? Cần thêm gì để lần theo container?

**Gợi ý:** Kubernetes API audit cho actor/verb/resource, kết hợp Pod UID, kubelet/runtime events, container ID, image digest, registry/CI data và Linux/runtime telemetry.

### Tình huống 7 — Phân biệt log và dữ liệu đo

Hệ thống chỉ có biểu đồ CPU theo phút và phát hiện node tăng tải đúng lúc có FIM alert. Có đủ kết luận một binary lạ đã chạy không?

**Gợi ý:** Chưa. Metrics cho biết tài nguyên; cần process exec/audit/runtime alerts, file integrity evidence và log liên quan.

## 20. Checklist bảo vệ host cho DevSecOps

### Nguồn và pipeline log

- [ ] Xác định các nguồn host/kernel, journald, Linux Audit, kubelet, runtime, container stdout/stderr, Kubernetes API audit và CI/registry tương ứng.
- [ ] Có bản đồ nơi lưu, phương thức forward, retention, owner và quyền truy cập của từng nguồn.
- [ ] Log collector dùng danh tính tối thiểu và kênh TLS; phân quyền write-only ingest khi phù hợp.
- [ ] Cấu hình rotation, queue, disk budget và cảnh báo log drop/backpressure.
- [ ] Từng bản ghi có timestamp chuẩn, cluster/node/Pod/container/image metadata đủ để truy vết.
- [ ] Không để secret/token lộ trong log; có redaction và quy tắc xử lý dữ liệu.
- [ ] Có lưu ngoài node và cơ chế chống sửa/xóa có thể kiểm chứng; theo dõi heartbeat/gap.

### Thời gian

- [ ] Biết host dùng chrony, systemd-timesyncd hay dịch vụ thời gian của nền tảng.
- [ ] Chỉ dùng nguồn time được phê duyệt, giám sát trạng thái đồng bộ và offset.
- [ ] Lưu UTC hoặc timezone rõ ràng; phân biệt event time và ingestion time.
- [ ] Có cảnh báo clock step, mất nguồn time và offset vượt yêu cầu dịch vụ.
- [ ] Không tự ý sửa giờ production khi chưa đánh giá ảnh hưởng và lưu chứng cứ.

### Tính toàn vẹn

- [ ] Chọn tệp nhạy cảm: identity/sudo/SSH, systemd, kubelet/runtime, audit/time/security configs, binary và static Pod manifests tùy hệ thống.
- [ ] Tạo baseline từ host/OS image và cấu hình đã được phê duyệt.
- [ ] Bảo vệ baseline độc lập khỏi host, có phiên bản và lịch sử thay đổi.
- [ ] Phân biệt sự kiện FIM hợp lệ sau patch với thay đổi ngoài luồng.
- [ ] Kết hợp FIM với audit, package verification, image signature/provenance và runtime telemetry.
- [ ] Cân nhắc IMA/EVM/fs-verity/dm-verity nếu phù hợp với kiến trúc và mức đảm bảo.
- [ ] Có test phát hiện file sửa trái phép, mất log và clock drift trong lab.

### Ứng phó

- [ ] Có runbook phân loại mất log, lệch giờ và FIM violation.
- [ ] Thu thập/bảo vệ log remote, timestamp gốc, clock offset, image digest và chain of custody.
- [ ] Có quyết định cô lập/rebuild node và thu hồi credential khi host integrity không đáng tin.
- [ ] Sau khôi phục, xác minh log collection, time sync và baseline mới từ trạng thái sạch.

## 21. Tài liệu tham khảo

Các tài liệu chính thức hữu ích khi áp dụng trên phiên bản Linux/Kubernetes cụ thể:

1. [systemd — journald.conf](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html): chế độ lưu, quota, retention và rate limiting.
2. [systemd — journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html): cách đọc log theo unit, boot và thời gian.
3. [Linux Audit documentation](https://github.com/linux-audit/audit-documentation): audit rules, event model và vận hành audit subsystem.
4. [chrony documentation](https://chrony-project.org/documentation.html): cấu hình, nguồn time và `chronyc tracking/sources`.
5. [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): node/container logs, logging agent và cơ chế thu thập.
6. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): Kubernetes API audit policy và backends.
7. [AIDE documentation](https://aide.github.io/): database baseline và kiểm tra file integrity.
8. [Linux kernel — IMA documentation](https://docs.kernel.org/security/IMA-templates.html): các mẫu đo IMA và khái niệm liên quan.
9. [Linux kernel — fs-verity](https://docs.kernel.org/filesystems/fsverity.html): kiểm chứng nội dung file bằng Merkle tree.
10. [Linux kernel — dm-verity](https://docs.kernel.org/admin-guide/device-mapper/verity.html): kiểm chứng tính toàn vẹn của block devices.

## 22. Ghi nhớ

**Nhật ký cho biết hệ thống đã làm gì; đồng bộ thời gian giúp xác định sự kiện xảy ra khi nào và theo thứ tự nào; FIM giúp biết trạng thái host có thay đổi so với baseline được chấp nhận hay không.** Nhưng cả ba đều có giới hạn: log cục bộ có thể bị xóa, đồng hồ có sai số và hash/baseline có thể bị làm giả nếu cùng chịu sự kiểm soát của attacker.

Thiết kế bảo vệ host vững chắc cần **thu thập nhiều nguồn → ghi UTC và đo offset → chuyển log an toàn ra miền tin cậy độc lập → xác minh baseline từ artifact/chính sách đáng tin → tương quan log với thay đổi và image digest → cảnh báo, điều tra, cô lập và rebuild khi cần**.

Đây là nền tảng để đội DevSecOps không chỉ triển khai container có cấu hình an toàn mà còn chứng minh được **host đã thực thi cấu hình nào, điều gì thay đổi sau khi triển khai và bằng chứng nào còn đáng tin khi xảy ra sự cố**.
