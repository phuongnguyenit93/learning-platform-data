# Đánh giá các ứng dụng chưa phù hợp với cơ chế điều phối đã chọn

Trong module DEVOPS_ORCHESTRATION_FUNDAMENTALS, Kubernetes giúp triển khai workload theo trạng thái mong muốn, tự phục hồi, lập lịch trên cluster và mở rộng theo tải. Tuy nhiên, không phải ứng dụng hiện có nào cũng phù hợp để đưa nguyên trạng vào container hoặc chạy dưới một cơ chế điều phối. Một ứng dụng có thể phụ thuộc địa chỉ IP cố định, ghi dữ liệu vào ổ đĩa cục bộ, cần quyền kernel đặc biệt, giữ session trong bộ nhớ hoặc yêu cầu một máy chủ duy nhất chạy liên tục. Nếu chỉ đóng gói ứng dụng thành image mà không đánh giá các ràng buộc này, việc migration có thể tạo thêm điểm lỗi và làm giảm độ tin cậy.

Đánh giá mức độ phù hợp giúp quyết định ứng dụng nào có thể triển khai trực tiếp, ứng dụng nào cần chỉnh sửa, ứng dụng nào cần kiến trúc lại và ứng dụng nào nên giữ lại hoặc thay thế. Kubernetes được dùng làm nền tảng tham chiếu trong bài; các tiêu chí cũng áp dụng cho những hệ thống điều phối container tương tự, nhưng cần kiểm chứng khả năng cụ thể của nền tảng đã chọn.

## 1. Mục tiêu của đánh giá

Đánh giá một ứng dụng trước migration cần trả lời:

- Ứng dụng có thể chạy trong container với runtime và hệ điều hành được hỗ trợ không?
- Nó phụ thuộc vào dịch vụ, thiết bị, địa chỉ mạng, filesystem hoặc trạng thái cục bộ nào?
- Workload có thể được khởi động, dừng, thay thế và chạy nhiều replica an toàn không?
- Dữ liệu có thể được lưu trữ, backup, restore và di chuyển với RPO/RTO chấp nhận được không?
- Cơ chế điều phối có thể đáp ứng yêu cầu về latency, throughput, availability và scaling không?
- Security, compliance, license và quyền truy cập có phù hợp không?
- Đội ngũ có thể build, deploy, quan sát, xử lý sự cố và nâng cấp ứng dụng sau migration không?
- Tổng chi phí và lợi ích vận hành có hợp lý so với giữ nguyên nền tảng hiện tại không?

Kết quả không chỉ là một điểm số. Mỗi ứng dụng cần có quyết định, các điều kiện tiên quyết, rủi ro còn lại, owner, kế hoạch xử lý và bằng chứng kiểm thử.

## 2. Xác định đúng phạm vi ứng dụng

Trước khi đánh giá, xác định đơn vị cần migration. Một hệ thống nghiệp vụ có thể gồm frontend, API, worker, scheduler, database, cache, message broker, file share và các dịch vụ tích hợp. Không nên gộp toàn bộ thành một mục “ứng dụng” nếu từng thành phần có đặc tính và mức độ phù hợp khác nhau.

Phân rã thành các thành phần:

| Thành phần | Vai trò | Câu hỏi chính |
|---|---|---|
| Web/API | Nhận request từ người dùng hoặc hệ thống khác | Có stateless không? Có thể chạy nhiều replica không? |
| Worker/consumer | Xử lý message hoặc tác vụ nền | Có retry, idempotency và graceful shutdown không? |
| Scheduler/batch | Chạy tác vụ theo lịch hoặc theo đợt | Có thể dùng Job/CronJob và tránh chạy trùng không? |
| Database | Lưu trạng thái giao dịch | Có yêu cầu latency, durability, quorum và backup nào? |
| Cache/session store | Giữ dữ liệu tạm hoặc session | Có thể externalize và chấp nhận cache miss không? |
| File service | Quản lý file và object | Dữ liệu nằm ở local disk, shared filesystem hay object storage? |
| Integration adapter | Kết nối hệ thống bên ngoài | Có phụ thuộc IP, protocol, certificate hoặc firewall đặc biệt không? |
| Agent/daemon | Tương tác với node hoặc thiết bị | Có cần host access, kernel capability hoặc quyền đặc biệt không? |

Mỗi thành phần có thể có chiến lược khác nhau. Ví dụ API có thể chuyển lên Kubernetes trước, database tiếp tục dùng dịch vụ managed, còn batch worker chuyển sau khi bổ sung idempotency.

## 3. Thu thập inventory và bằng chứng

Không đánh giá chỉ dựa vào phỏng vấn hoặc tài liệu kiến trúc cũ. Thu thập bằng chứng từ runtime, cấu hình, monitoring, CMDB, source repository, ticket và người vận hành.

Inventory tối thiểu:

- Tên service, business owner, technical owner và mức độ quan trọng.
- Môi trường đang chạy, số instance, OS, architecture và runtime.
- Ngôn ngữ, framework, version, middleware và dependency.
- CPU, memory, disk IOPS, network throughput và peak usage.
- Port, protocol, DNS, IP allowlist, certificate và kết nối outbound.
- Dữ liệu, database, file share, local disk và backup.
- Startup, shutdown, health check, scheduled task và batch window.
- Authentication, authorization, secret, certificate và quyền hệ điều hành.
- SLO/SLA, RTO, RPO, maintenance window và license.
- Quy trình build, deploy, rollback, monitoring và incident response.

Ưu tiên số liệu trong một chu kỳ nghiệp vụ đầy đủ, bao gồm peak, batch, cuối tháng hoặc mùa cao điểm. Một snapshot usage ở giờ thấp điểm không đủ để sizing workload.

## 4. Phân loại kiểu workload

| Kiểu workload | Đặc điểm | Khả năng phù hợp với Kubernetes |
|---|---|---|
| Stateless HTTP/API | Không lưu trạng thái phiên lâu dài trong process | Thường cao nếu runtime và network tương thích |
| Background worker | Xử lý queue, có thể scale theo backlog | Cao nếu có retry, idempotency và shutdown đúng |
| Scheduled batch | Chạy theo lịch, kết thúc khi hoàn thành | Cao nếu có thể đóng gói thành Job/CronJob |
| Stateful service | Giữ dữ liệu hoặc identity ổn định | Có thể phù hợp nếu có storage, recovery và vận hành rõ ràng |
| Database | Cần durability, replication, backup và latency ổn định | Phụ thuộc engine, operator, storage và năng lực DBA/SRE |
| Singleton/legacy service | Chỉ hỗ trợ một instance hoặc có state local | Cần thiết kế lại hoặc kiểm soát placement/leader |
| Node agent | Cần truy cập kernel, device hoặc host filesystem | Chỉ phù hợp với quyền và phạm vi đặc biệt được kiểm soát |
| GUI/desktop service | Phụ thuộc màn hình, tương tác người dùng hoặc session desktop | Thường không phù hợp với mô hình container server thông thường |

Đây là đánh giá ban đầu, không phải kết luận tuyệt đối. Một database có thể chạy tốt trên Kubernetes khi có operator và đội ngũ đủ năng lực; một API tưởng như stateless vẫn có thể không an toàn nếu ghi file local hoặc giữ session trong bộ nhớ.

## 5. Tương thích hệ điều hành và runtime

Kiểm tra ứng dụng có thể chạy trên OS image và container runtime mà cluster hỗ trợ:

- Linux/Windows version và architecture CPU.
- Thư viện native, shared library và runtime dependency.
- Kernel feature, syscall, cgroup và namespace requirement.
- System service, init script, process supervisor và daemon.
- Font, locale, timezone, certificate store và package hệ điều hành.
- Driver, GPU, USB, serial port, hardware dongle hoặc thiết bị chuyên dụng.
- License phụ thuộc hostname, MAC address, disk serial hoặc machine fingerprint.

Container chia sẻ kernel của node. Ứng dụng cần kernel module riêng hoặc driver không có trên node có thể không chạy được chỉ bằng cách thêm package vào image. Nếu cần Windows container, phải kiểm tra node pool Windows, phiên bản host/container compatibility và các giới hạn tính năng so với Linux.

Các dấu hiệu cần điều tra sâu:

- Ứng dụng yêu cầu privileged mode hoặc mount host filesystem.
- Dùng hostNetwork, hostPID, hostIPC hoặc raw socket.
- Cài kernel module hoặc sửa sysctl trên host.
- Phụ thuộc một địa chỉ MAC, serial number hoặc disk path cố định.
- Khởi chạy nhiều daemon không được quản lý trong cùng container.
- Cần GUI, desktop session hoặc tương tác trực tiếp với thiết bị.

Không coi privileged container là giải pháp mặc định cho mọi vấn đề tương thích. Xác định chính xác capability cần thiết, khả năng thay thế và rủi ro nếu cấp quyền.

## 6. Mô hình tiến trình và vòng đời container

Container thường được thiết kế quanh một tiến trình chính chạy ở foreground. Khi tiến trình chính kết thúc, container kết thúc. Ứng dụng cũ có thể giả định máy chủ luôn tồn tại và được quản lý bởi systemd, Windows Service Manager hoặc một init system.

Cần kiểm tra:

- Process chính có chạy foreground và trả exit code có ý nghĩa không?
- Có thể nhận SIGTERM hoặc tín hiệu dừng tương ứng không?
- Ứng dụng có dừng nhận request/job mới trước khi thoát không?
- Có hoàn tất request đang xử lý, flush buffer và đóng connection không?
- Startup có phụ thuộc thứ tự khởi động nhiều service trên cùng máy không?
- Có tự daemonize/fork và làm container runtime mất tiến trình chính không?
- Shutdown có hoàn tất trong termination grace period không?

Nếu một máy hiện chạy web server, scheduler và worker chung một process group, cân nhắc tách thành các workload riêng. Việc tách giúp scale và restart độc lập, nhưng cần đánh giá dependency và transaction giữa các thành phần.

## 7. Khả năng chạy nhiều replica

Kubernetes có thể tạo nhiều Pod từ một workload controller. Ứng dụng chỉ nên scale ngang khi nhiều instance có thể hoạt động đồng thời mà không gây ghi trùng hoặc xung đột.

Đặt các câu hỏi:

- Hai instance có thể cùng xử lý một request hoặc một job không?
- Session người dùng có được lưu trong process memory không?
- Có file lock, singleton scheduler hoặc leader election không?
- Có thể dùng queue partition, consumer group hoặc distributed lock không?
- Có tạo ID, transaction hoặc side effect trùng khi retry không?
- Có phụ thuộc thứ tự xử lý hoặc một instance duy nhất không?
- Khi một replica bị thay thế, công việc đang xử lý có được phục hồi không?

Nếu chưa thể chạy nhiều replica, có thể tạm dùng một replica và chiến lược rollout phù hợp. Tuy nhiên, một replica không tự tạo high availability; Pod restart hoặc node failure vẫn gây gián đoạn. Cần ghi rõ đây là giới hạn chấp nhận được hay là hạng mục phải sửa trước production.

## 8. State trong memory, local disk và external service

Phân loại từng loại state:

| Vị trí state | Ví dụ | Rủi ro khi Pod bị thay thế | Hướng xử lý |
|---|---|---|---|
| Process memory | Session, cache, lock | Mất khi restart hoặc reschedule | Externalize hoặc chấp nhận tái tạo |
| Container writable layer | File upload, report tạm | Mất khi container được thay | Dùng volume/object storage hoặc ephemeral storage có kiểm soát |
| emptyDir | Scratch file, cache tạm | Mất khi Pod bị xóa khỏi node | Chỉ dùng cho dữ liệu có thể tạo lại |
| hostPath | File trên node | Gắn chặt với node và có rủi ro bảo mật | Thay bằng PVC/object storage hoặc node service được quản lý |
| PersistentVolume | Database/file data | Cần attach, mount, backup và recovery | Chọn CSI/storage class theo workload |
| External database/cache | Transaction, session, cache | Phụ thuộc dịch vụ ngoài cluster | Thiết kế connection, failover và backup |
| Object storage | Media, archive, backup | Phụ thuộc network và IAM | Dùng API, credential ngắn hạn và lifecycle policy |

Không chuyển dữ liệu bền vững vào container writable layer. Container image nên bất biến; dữ liệu cần tồn tại qua Pod replacement phải nằm trong storage có lifecycle và backup được thiết kế rõ ràng.

## 9. Đánh giá database và stateful workload

Đối với database, kiểm tra:

- Engine/version và hỗ trợ chạy trong container.
- IOPS, throughput, latency và storage durability.
- Replication, quorum, leader election và failover.
- Backup, point-in-time recovery và restore drill.
- Volume access mode, topology, resize và snapshot support.
- Encryption at rest/in transit và key management.
- Upgrade, schema migration và compatibility.
- DBA/SRE on-call và quy trình xử lý corruption.

StatefulSet giữ identity và ordinal của Pod, nhưng không tự biến database thành hệ thống HA. PVC giữ volume qua vòng đời Pod, nhưng không thay thế backup. Operator có thể tự động hóa lifecycle, nhưng cần được kiểm chứng với phiên bản database và storage cụ thể.

Nếu database là dịch vụ managed đã đáp ứng SLO và chi phí hợp lý, giữ database bên ngoài cluster có thể là lựa chọn tốt hơn. Migration ứng dụng không bắt buộc phải migration mọi dependency cùng lúc.

## 10. Đánh giá filesystem và storage semantics

Ứng dụng có thể dựa vào đặc tính filesystem không được mọi CSI backend cung cấp giống nhau:

- POSIX permissions, ownership, symlink và file locking.
- Case sensitivity và path length.
- Atomic rename, fsync và durability semantics.
- ReadWriteOnce, ReadWriteMany hoặc ReadOnlyMany.
- Shared filesystem và concurrent writer.
- File watcher/inotify và số lượng open files.
- File size lớn, số lượng file và directory metadata.
- Snapshot consistency và restore time.

Kiểm tra storage class, CSI driver, topology, access mode, expansion, snapshot và backup. Không suy luận rằng volume mount thành công đồng nghĩa mọi thao tác filesystem có semantics giống ổ đĩa hiện tại.

Nếu ứng dụng cần shared writable filesystem từ nhiều replica, thử nghiệm concurrency và file locking trên storage thực tế. Nếu cần throughput cao hoặc latency thấp, benchmark bằng workload gần với production.

## 11. Đánh giá network và service discovery

Ứng dụng cũ có thể phụ thuộc địa chỉ IP tĩnh, hostname máy chủ, DNS suffix, broadcast hoặc firewall rule dựa trên source IP. Trong Kubernetes, Pod IP có thể thay đổi khi Pod được tạo lại; Service cung cấp endpoint ổn định hơn cho nhiều ứng dụng.

Kiểm kê:

- Inbound/outbound port và protocol TCP/UDP.
- DNS name, search domain, TTL và DNS caching.
- Static IP, source IP allowlist và IP-based license.
- Firewall, NAT, proxy và egress route.
- TLS certificate, mutual TLS và trust store.
- L4/L7 load balancer, ingress/gateway và session affinity.
- Broadcast, multicast, raw socket và protocol không phổ biến.
- Kết nối tới hệ thống ngoài cluster, on-premise hoặc nhiều region.

Các câu hỏi quan trọng:

- Ứng dụng có thể gọi dependency bằng DNS/service name thay vì Pod IP không?
- Hệ thống bên ngoài có chấp nhận source IP của egress gateway/NAT không?
- Có cần giữ client IP gốc cho audit hoặc policy không?
- Connection pool có xử lý endpoint thay đổi và reconnect không?
- DNS cache có TTL quá dài khiến ứng dụng giữ địa chỉ cũ không?
- CNI có hỗ trợ NetworkPolicy và tính năng network cần thiết không?

Không giả định Service trong cluster giải quyết mọi vấn đề network. Luồng egress, source NAT, load balancer, ingress, DNS và network policy cần được kiểm thử theo topology thật.

## 12. Dependency mapping và thứ tự khởi động

Vẽ dependency giữa ứng dụng và hệ thống liên quan:

~~~~mermaid
flowchart TD
    U[User or upstream system] --> G[Ingress / API Gateway]
    G --> A[Application API]
    A --> C[Cache]
    A --> D[Database]
    A --> Q[Message broker]
    Q --> W[Background worker]
    W --> D
    W --> O[Object storage]
    A --> I[Identity provider]
    W --> X[External partner API]
~~~~

Với mỗi dependency, ghi:

- Owner và môi trường của dependency.
- Protocol, endpoint, authentication và certificate.
- Latency/availability requirement.
- Timeout, retry, circuit breaker và backoff.
- Quota/rate limit và giới hạn connection.
- Data contract và version compatibility.
- Cách kiểm tra health và cách phục hồi.

Kubernetes không bảo đảm tất cả dependency sẵn sàng theo một thứ tự cố định. Ứng dụng cần retry có giới hạn, timeout và xử lý trạng thái dependency unavailable. Init container có thể chờ một điều kiện trước khi khởi động, nhưng không nên biến nó thành vòng lặp chờ vô hạn khiến Pod treo.

## 13. Cấu hình và secrets

Ứng dụng phù hợp với điều phối nên tách cấu hình khỏi image:

- Endpoint và feature configuration có thể thay đổi theo môi trường.
- ConfigMap phù hợp với cấu hình không nhạy cảm.
- Secret hoặc external secret manager dùng cho credential/certificate.
- Không bake password, token hoặc private key vào image.
- Xác định cách ứng dụng nhận cấu hình: environment, file mount hay config API.
- Xác định cần restart Pod hay có thể reload cấu hình an toàn.

Kiểm tra ứng dụng có hard-code hostname, path, credential hoặc environment-specific value không. Nếu có, cần externalize trước khi promotion giữa dev, staging và production.

Với Secret rotation, ứng dụng phải có cách reload credential hoặc được rollout có kiểm soát. Không lưu giá trị Secret vào log, annotation, image label hay release metadata.

## 14. Resource profile và khả năng scheduling

Thu thập CPU, memory, ephemeral storage, network và tài nguyên đặc biệt:

- CPU baseline, peak và thời gian burst.
- Memory resident set, heap, native memory và peak sau GC.
- Disk IOPS, throughput, ephemeral storage và log volume.
- Số Pod tối đa, file descriptor và thread count.
- GPU, huge pages, device plugin hoặc accelerator.
- Startup time, image size và thời gian pull.

Kubernetes scheduler dựa chủ yếu vào requests khi đặt Pod. Nếu request quá thấp, node có thể bị overcommit; nếu quá cao, Pod có thể Pending và lãng phí capacity. Memory limit quá thấp có thể gây OOMKilled; CPU limit có thể gây throttling.

Đo tải bằng profiling và load test trước khi đặt requests/limits. Không lấy CPU/memory usage trung bình làm request nếu ứng dụng có burst hoặc batch peak. Cần tính cả sidecar, init container, DaemonSet, system reservation và headroom.

## 15. Scaling và concurrency

HPA có thể điều chỉnh replica theo CPU, memory hoặc custom/external metrics nếu metrics pipeline hỗ trợ. Nhưng tăng replica chỉ hữu ích khi ứng dụng và dependency có thể chịu concurrency cao hơn.

Đánh giá:

- Throughput mỗi replica và saturation point.
- Connection pool tới database/cache.
- Queue consumer concurrency và partition count.
- Rate limit của API bên ngoài.
- Shared lock và singleton job.
- Session affinity và cache locality.
- Cold start và thời gian warm-up.
- Khả năng scale down mà không làm mất công việc.

Nếu database chỉ chịu được 100 connection mà mỗi Pod mở 30 connection, HPA tăng từ 3 lên 10 replica có thể làm dependency quá tải. Cần tính ngân sách connection theo tổng replica và đặt giới hạn scaling phù hợp.

## 16. Resilience và xử lý lỗi

Ứng dụng cần chịu được việc Pod hoặc node bị thay thế:

- Request có timeout rõ ràng.
- Retry có giới hạn, backoff và jitter.
- Operation có side effect dùng idempotency key hoặc deduplication.
- Worker xử lý message theo cơ chế ack/retry/dead-letter.
- Connection tự reconnect khi endpoint thay đổi.
- Không phụ thuộc local memory cho trạng thái cần sống qua restart.
- Có graceful shutdown và xử lý SIGTERM.
- Có thể chạy nhiều replica hoặc ghi rõ giới hạn singleton.

Restart policy và self-healing của Kubernetes không sửa được bug logic, dữ liệu lỗi hoặc dependency outage. Nếu ứng dụng crash liên tục, kubelet có thể restart nhưng hệ thống vẫn không phục vụ được. Cần thiết kế retry và recovery trong ứng dụng.

## 17. Health checks và khả năng quan sát

Một ứng dụng phù hợp cần cung cấp tín hiệu health có ý nghĩa:

- Startup probe: cho ứng dụng thời gian khởi động.
- Readiness probe: cho biết Pod có thể nhận traffic.
- Liveness probe: phát hiện process bị kẹt cần restart.
- Metrics: throughput, latency, error rate, queue depth và saturation.
- Logs: có cấu trúc, timestamp và correlation ID.
- Traces: liên kết request qua nhiều service/dependency.

Không dùng liveness probe kiểm tra mọi dependency bên ngoài một cách máy móc. Database tạm thời mất kết nối có thể làm tất cả Pod bị restart liên tục. Readiness có thể phản ánh khả năng nhận traffic, còn liveness nên tập trung vào trạng thái process cần restart.

Nếu ứng dụng không có endpoint health, cần bổ sung hoặc tạo adapter kiểm tra hợp lý. Probe phải có timeout, period, threshold và startup allowance phù hợp với thời gian khởi động thực tế.

## 18. Deployment và release lifecycle

Kiểm tra quy trình hiện tại có tương thích với mô hình desired state:

- Artifact có thể build lặp lại và pin bằng image digest không?
- Config có được version hóa và tách khỏi image không?
- Có thể deploy rolling update, canary hoặc blue-green không?
- Có readiness gate trước khi nhận traffic không?
- Có rollback image và config cùng nhau không?
- Database migration có backward/forward compatibility không?
- Có thể chạy nhiều phiên bản đồng thời trong thời gian rollout không?
- Có cần downtime hoặc maintenance window không?

Nếu ứng dụng chỉ hỗ trợ cài đặt thủ công trên một máy và không có quy trình rollback, cần chuẩn hóa build/release trước hoặc trong migration. Không chuyển một quy trình không thể tái lập sang cluster rồi kỳ vọng Kubernetes tự giải quyết.

## 19. Security, compliance và license

Đánh giá:

- User/group identity và ServiceAccount.
- Quyền filesystem, Linux capabilities và root requirement.
- Privileged mode, hostPath, hostNetwork và host namespace.
- Secret, certificate, encryption at rest/in transit.
- Network segmentation và egress restrictions.
- Image provenance, vulnerability scanning và patch cadence.
- Audit trail và retention.
- Data residency, PCI/PII/regulated data và policy tổ chức.
- License phụ thuộc CPU, core, node, hostname hoặc instance count.

Một ứng dụng có thể chạy được về kỹ thuật nhưng không phù hợp về compliance hoặc license. Cần xác nhận điều khoản nhà cung cấp trước khi nhân bản workload qua nhiều node hoặc region. Không giả định license theo máy ảo sẽ tự động tương thích với container hoặc autoscaling.

## 20. Đánh giá yêu cầu availability và SLO

Ghi lại:

- Availability target và maintenance window.
- RTO/RPO của ứng dụng và từng dependency.
- Latency percentile, throughput và error budget.
- Số failure domain cần chịu được.
- Thời gian khởi động lại và thời gian warm-up.
- Khả năng degrade khi một dependency unavailable.
- Mức độ chấp nhận rolling restart hoặc scale event.

PodDisruptionBudget, topology spread và anti-affinity có thể giúp giảm voluntary disruption hoặc phân bố replica. Chúng không tạo thêm capacity, không thay thế replication của database và không bảo đảm availability nếu mọi replica phụ thuộc cùng một hệ thống ngoài.

## 21. Đánh giá năng lực vận hành

Migration chỉ bền vững khi có người chịu trách nhiệm vận hành:

- Team có thể xây dựng và cập nhật image không?
- Có pipeline CI/CD và quy trình approval không?
- Có GitOps hoặc cơ chế quản lý desired state không?
- Có người hiểu resource requests/limits, probes và scheduling không?
- Có dashboard, alert, runbook và on-call không?
- Có khả năng xử lý incident về CNI, CSI, registry và cluster không?
- Có kế hoạch patch OS/base image và dependency không?
- Có năng lực backup/restore và diễn tập DR không?

Nếu đội ngũ chưa sẵn sàng, có thể chọn managed platform, migration theo wave nhỏ hoặc giữ một số workload ở nền tảng cũ trong thời gian chuyển tiếp. Không đánh giá platform chỉ dựa trên tính năng kỹ thuật mà bỏ qua chi phí kỹ năng và vận hành.

## 22. Bảng đánh giá mức độ phù hợp

Chấm từng tiêu chí theo thang 0-3:

| Điểm | Ý nghĩa |
|---:|---|
| 0 | Không tương thích hoặc chưa có cách xử lý khả thi |
| 1 | Có thể xử lý nhưng cần thay đổi lớn, rủi ro hoặc phụ thuộc chưa giải quyết |
| 2 | Tương thích sau một số thay đổi có thể lập kế hoạch và kiểm thử |
| 3 | Tương thích, có bằng chứng và vận hành được với nền tảng đã chọn |

Scorecard gợi ý:

| Nhóm tiêu chí | Trọng số | Câu hỏi đánh giá |
|---|---:|---|
| Runtime/OS compatibility | 10 | Có chạy trên OS, architecture và runtime được hỗ trợ? |
| Process/lifecycle | 10 | Có startup, shutdown, signal và health check phù hợp? |
| State/storage | 15 | State, volume, backup và recovery có đáp ứng? |
| Network/dependencies | 10 | DNS, IP, protocol, firewall và dependency có tương thích? |
| Scalability/concurrency | 10 | Có thể scale và xử lý nhiều replica an toàn? |
| Resilience/availability | 10 | Có chịu Pod/node failure và dependency outage? |
| Security/compliance/license | 15 | Quyền, dữ liệu, policy và license có được đáp ứng? |
| Observability/release | 10 | Có log, metric, trace, build/deploy và rollback? |
| Operations/team readiness | 10 | Đội ngũ có thể vận hành, nâng cấp và xử lý incident? |
| **Tổng** | **100** | |

Điểm tổng có thể tính bằng tổng của (điểm tiêu chí / 3) nhân trọng số. Ví dụ một tiêu chí đạt 2/3 với trọng số 15 đóng góp 10 điểm trên thang 100.

Điểm số chỉ dùng để so sánh và ưu tiên. Không được để điểm cao ở các nhóm khác bù cho một hard blocker như không thể bảo vệ dữ liệu, license không cho phép, hoặc workload cần kernel/device không được nền tảng hỗ trợ.

## 23. Hard blockers và điều kiện phải giải quyết

Một số vấn đề cần được xem là blocker cho tới khi có phương án được kiểm chứng:

- Không có cách bảo vệ hoặc khôi phục dữ liệu bền vững.
- Ứng dụng phụ thuộc hardware/kernel feature mà node pool không hỗ trợ.
- License hoặc hợp đồng không cho phép mô hình triển khai mới.
- Cần privileged/host access rộng nhưng không có cơ chế kiểm soát chấp nhận được.
- Network protocol hoặc static IP requirement không thể đáp ứng.
- Workload không thể chịu restart/eviction và không có phương án bảo trì.
- RPO/RTO không đạt và không có kế hoạch khắc phục.
- Dependency thiết yếu không thể kết nối từ cluster.
- Chưa có owner hoặc không có người vận hành hệ thống dữ liệu quan trọng.

Với blocker, ghi rõ bằng chứng, ảnh hưởng, owner, lựa chọn khắc phục và ngày quyết định lại. Không đánh dấu “ready” chỉ vì ứng dụng khởi động được trong một lần thử.

## 24. Phân loại quyết định sau đánh giá

| Kết quả | Điều kiện | Hướng xử lý |
|---|---|---|
| Ready to migrate | Không có blocker; PoC đạt; rủi ro trong ngưỡng | Lập kế hoạch triển khai |
| Remediate then migrate | Có vấn đề cụ thể có thể sửa trước | Tạo backlog và tiêu chí hoàn thành |
| Re-architect | Ràng buộc gắn với thiết kế hiện tại | Tách service, externalize state hoặc đổi integration |
| Retain temporarily | Phụ thuộc chưa thể chuyển hoặc chi phí chưa hợp lý | Giữ nền tảng cũ, đặt thời hạn review |
| Replace/repurchase | Sản phẩm hiện tại không còn phù hợp | Đánh giá sản phẩm thay thế |
| Retire | Không còn giá trị nghiệp vụ hoặc đã có hệ thống thay | Lập kế hoạch ngừng và archive dữ liệu |

Một hệ thống có thể có nhiều quyết định cho các thành phần khác nhau. Ví dụ API Ready to migrate, database Retain temporarily, worker Remediate then migrate.

## 25. Chọn chiến lược migration

Có thể dùng các hướng tiếp cận thường gọi là 6R:

| Chiến lược | Ý nghĩa | Khi phù hợp |
|---|---|---|
| Rehost | Chuyển workload gần như nguyên trạng sang hạ tầng mới | Cần chuyển nhanh và ứng dụng đã tương thích |
| Replatform | Điều chỉnh vừa đủ để dùng dịch vụ/nền tảng mới | Muốn tận dụng container, managed database hoặc managed ingress |
| Refactor | Thay đổi kiến trúc đáng kể | Cần stateless, scale ngang, resilience hoặc tách service |
| Replace/Repurchase | Thay ứng dụng bằng sản phẩm khác | Legacy khó sửa hoặc sản phẩm mới đáp ứng tốt hơn |
| Retain | Giữ lại tạm thời hoặc lâu dài | Có ràng buộc, chi phí migration cao hoặc chưa có lợi ích rõ |
| Retire | Ngừng hệ thống | Không còn nhu cầu nghiệp vụ |

Tên gọi 6R có thể khác giữa các framework. Điều quan trọng là ghi rõ mức thay đổi, lợi ích, chi phí, rủi ro và điều kiện thành công của từng lựa chọn.

## 26. Kịch bản PoC theo loại rủi ro

PoC cần chứng minh các giả định có rủi ro cao nhất, không chỉ chạy một container Hello World.

| Kịch bản | Cách kiểm tra | Tiêu chí chấp nhận |
|---|---|---|
| Runtime compatibility | Build image và chạy trên đúng node OS/architecture | Process hoạt động ổn định, dependency đủ |
| Restart/eviction | Xóa Pod hoặc drain node trong môi trường test | Workload phục hồi trong RTO |
| Multi-replica | Chạy nhiều replica và gửi tải đồng thời | Không ghi trùng, mất session hoặc lỗi consistency |
| Storage | Mount PVC và chạy I/O gần production | Đạt latency/IOPS và dữ liệu bền vững |
| Backup/restore | Tạo backup và khôi phục dữ liệu | Đạt RPO/RTO, kiểm tra consistency thành công |
| Network | Kiểm tra DNS, ingress, egress, TLS và allowlist | Luồng hợp lệ hoạt động, luồng bị cấm bị chặn |
| Scaling | Tăng tải, HPA scale out/in | Throughput và latency trong SLO, dependency không quá tải |
| Graceful shutdown | Gửi SIGTERM và dừng Pod trong lúc có request/job | Không mất công việc đã xác nhận, request drain đúng |
| Security | Scan image, kiểm tra RBAC/PSA/NetworkPolicy | Không có quyền vượt phạm vi và policy đạt |
| Observability | Tạo lỗi có kiểm soát | Log/metric/trace hỗ trợ xác định nguyên nhân |
| Deployment/rollback | Deploy phiên bản mới rồi rollback | Có thể khôi phục image và config trong thời gian mục tiêu |
| Dependency outage | Làm dependency test unavailable | Ứng dụng timeout/retry/degrade theo thiết kế |

Ghi lại cấu hình PoC, workload profile, dữ liệu test, kết quả đo và phiên bản platform. Một PoC không có số liệu và tiêu chí chấp nhận rõ ràng khó dùng làm căn cứ quyết định.

## 27. Lập kế hoạch migration theo wave

Không nên chuyển toàn bộ ứng dụng cùng lúc nếu có nhiều dependency và mức độ rủi ro khác nhau. Chia wave theo business criticality, dependency, mức độ phù hợp và khả năng rollback.

Một thứ tự thường dùng:

1. Chọn ứng dụng nội bộ ít criticality, stateless và ít dependency làm pilot.
2. Chuẩn hóa build image, config, health check, logging và deployment.
3. Chuyển API stateless và worker độc lập.
4. Chuyển batch/scheduled workload sau khi kiểm tra duplicate execution.
5. Chuyển stateful service khi storage, backup và recovery đã được chứng minh.
6. Xử lý các ứng dụng legacy có hardware, OS hoặc network constraint bằng project riêng.
7. Ngừng hạ tầng cũ sau khi traffic, dữ liệu, audit và dependency đã được xác nhận.

Thứ tự thực tế phải theo dependency graph. Không chuyển consumer trước khi broker/network/credential sẵn sàng; không chuyển API sang endpoint database mới khi data replication chưa hoàn tất.

## 28. Các mẫu migration dữ liệu

Tùy loại dữ liệu và thời gian downtime cho phép:

- Offline migration: dừng ghi, copy dữ liệu, kiểm tra và chuyển traffic. Đơn giản hơn nhưng cần downtime.
- Backup/restore: tạo backup nhất quán, restore sang đích và xác minh. Phù hợp khi downtime đáp ứng được.
- Replication: đồng bộ dữ liệu liên tục, theo dõi lag rồi chuyển write/read path. Cần kiểm soát consistency và failover.
- Dual-write: ứng dụng ghi vào hai hệ thống trong thời gian chuyển tiếp. Rủi ro cao nếu không có idempotency, reconciliation và xử lý partial failure.
- Strangler migration: chuyển dần endpoint hoặc domain nghiệp vụ sang hệ thống mới, giữ phần cũ cho đến khi hoàn tất.

Không chọn dual-write chỉ vì muốn downtime bằng không. Nếu hai lần ghi không cùng transaction, một bên thành công và bên kia thất bại có thể tạo dữ liệu lệch. Ưu tiên replication hoặc event/outbox pattern có khả năng đối soát.

## 29. Cutover và rollback

Trước cutover:

- Đóng băng thay đổi schema/config theo cửa sổ đã thống nhất.
- Xác nhận backup và replication lag.
- Xác định nguồn dữ liệu authoritative tại từng thời điểm.
- Chuẩn bị DNS, routing, load balancer và certificate.
- Kiểm tra smoke test, synthetic test và business validation.
- Xác định điều kiện abort và người có quyền quyết định.

Trong cutover:

1. Dừng hoặc hạn chế write ở nguồn cũ nếu chiến lược yêu cầu.
2. Chờ replication đạt ngưỡng và xác nhận dữ liệu cuối.
3. Chuyển traffic theo tỷ lệ hoặc theo domain.
4. Theo dõi error rate, latency, saturation và business transaction.
5. Chỉ cho phép write ở hệ thống authoritative đã xác định.

Rollback:

- Chuyển traffic về endpoint cũ theo kế hoạch.
- Xác định dữ liệu phát sinh sau cutover có cần đồng bộ ngược không.
- Tránh để hai hệ thống cùng nhận write không có cơ chế reconciliation.
- Khôi phục config/image và secret reference tương thích.
- Ghi nhận giao dịch chưa hoàn tất và đối soát trước khi mở lại.

Rollback traffic không đồng nghĩa rollback dữ liệu. Nếu schema hoặc dữ liệu đã thay đổi theo hướng không tương thích, có thể cần forward-fix hoặc quy trình phục hồi dữ liệu riêng.

## 30. Ví dụ đánh giá ba ứng dụng

| Ứng dụng | Phát hiện | Quyết định sơ bộ | Việc cần làm |
|---|---|---|---|
| Customer API | Stateless, hỗ trợ nhiều instance, cấu hình còn hard-code endpoint | Remediate then migrate | Externalize config, thêm probes, pin image digest và kiểm tra HPA |
| Invoice worker | Ghi trạng thái job trong memory, retry có thể tạo hóa đơn trùng | Re-architect | Thêm idempotency key, durable queue, graceful shutdown và reconciliation |
| Legacy reporting | Ghi file vào ổ local, phụ thuộc Windows service và license theo hostname | Retain temporarily hoặc Replace | Kiểm tra Windows container/license, chuyển file sang object storage hoặc thay sản phẩm |

Đây là ví dụ minh họa. Quyết định cuối phải dựa trên dữ liệu thực tế, PoC, business owner và đội vận hành.

## 31. Anti-pattern khi đánh giá migration

| Anti-pattern | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ kiểm tra image có build được | Bỏ sót runtime, storage, network và security | Đánh giá end-to-end |
| Chuyển nguyên trạng mọi VM thành Pod | Giữ nguyên ràng buộc cũ và thêm độ phức tạp | Phân rã workload và chọn 6R |
| Coi mọi API là stateless | Session hoặc local state mất khi scale/restart | Kiểm tra state và concurrency |
| Dùng hostPath để giữ dữ liệu local | Workload gắn với node, backup khó | Chọn PVC/object storage |
| Dùng privileged để sửa mọi lỗi | Mở rộng quyền và tăng blast radius | Xác định capability tối thiểu hoặc đổi thiết kế |
| Dùng liveness kiểm tra mọi dependency | Restart storm khi dependency lỗi | Tách readiness và liveness |
| Scale HPA mà không tính connection pool | Quá tải database hoặc partner API | Capacity model cho toàn dependency chain |
| Migration database cùng lúc với API | Tăng phạm vi sự cố và khó rollback | Chia wave, replication và compatibility |
| Chỉ kiểm tra kỹ thuật, bỏ license/compliance | Rủi ro hợp đồng hoặc pháp lý | Review với owner/license/security |
| Chấm điểm cao để bỏ qua blocker | Quyết định không an toàn | Hard blocker có quyền phủ quyết |

## 32. Mẫu hồ sơ đánh giá ứng dụng

Mỗi ứng dụng nên có một record chuẩn:

| Trường | Nội dung cần ghi |
|---|---|
| Service/component | Tên ứng dụng hoặc thành phần |
| Business owner / technical owner | Người chịu trách nhiệm nghiệp vụ và kỹ thuật |
| Criticality | Tier/SLO và tác động khi gián đoạn |
| Runtime | OS, architecture, language, framework, dependency |
| Workload type | API, worker, batch, stateful, singleton, agent |
| State/data | Memory, local disk, PVC, database, object storage |
| Network | Ingress/egress, DNS, IP, protocol, firewall, TLS |
| Security/license | Identity, privilege, data classification, license |
| Resource profile | CPU, memory, storage, network, peak |
| Operations | Build/deploy, probes, logs, metrics, traces, on-call |
| Score | Điểm từng nhóm và tổng trọng số |
| Blockers | Vấn đề chưa được giải quyết và bằng chứng |
| Decision | Ready, remediate, re-architect, retain, replace hoặc retire |
| Migration wave | Wave, dependency và thời gian dự kiến |
| Acceptance | PoC, RTO/RPO, SLO và business validation |

Không chỉ lưu điểm tổng. Cần giữ lý do chấm điểm, nguồn bằng chứng, ngày đánh giá và người xác nhận để có thể review khi workload hoặc platform thay đổi.

## 33. Checklist trước khi phê duyệt migration

**Ứng dụng và runtime**

- Thành phần ứng dụng và dependency đã được phân rã?
- OS, architecture, library và runtime tương thích?
- Process chạy foreground, nhận signal và graceful shutdown?
- Có thể chạy nhiều replica hoặc có kế hoạch singleton rõ ràng?
- Startup, readiness và liveness được xác định đúng?

**Dữ liệu và network**

- State đã được phân loại và externalize phù hợp?
- PVC/storage class, backup, restore và data consistency đã được PoC?
- DNS, IP, firewall, ingress, egress, TLS và protocol đã được kiểm tra?
- Dependency có timeout, retry, circuit breaker và owner?
- Cutover và rollback dữ liệu có kế hoạch?

**Resource, resilience và security**

- CPU/memory/storage requests dựa trên số liệu?
- HPA/concurrency không làm quá tải dependency?
- Pod/node failure và disruption đã được kiểm thử?
- RBAC, ServiceAccount, Secret, network policy và Pod Security đáp ứng?
- License và compliance cho phép mô hình mới?

**Vận hành và quyết định**

- Có CI/CD, GitOps hoặc release workflow có thể lặp lại?
- Có log, metrics, traces, dashboard, alert và runbook?
- Team có owner/on-call và năng lực xử lý incident?
- PoC đạt tiêu chí và hard blocker đã được giải quyết?
- Migration wave, cutover, rollback, RPO/RTO và business acceptance được phê duyệt?

## 34. Những điểm cần nắm vững

- Đánh giá migration phải xét từng component và dependency, không chỉ toàn bộ hệ thống dưới một tên ứng dụng.
- Runtime/OS, process lifecycle, state, storage, network, scaling, security, observability và team readiness đều ảnh hưởng mức phù hợp.
- Container không bảo đảm ứng dụng stateless; local memory, filesystem và singleton behavior cần được tìm ra.
- StatefulSet/PVC hỗ trợ stateful workload nhưng không tự bảo đảm database HA, backup hoặc consistency.
- Pod restart, eviction và scale event là tình huống bình thường cần được ứng dụng xử lý an toàn.
- Hard blocker về dữ liệu, license, security hoặc platform capability không thể được bù bằng điểm cao ở tiêu chí khác.
- Kết quả đánh giá có thể là migrate, remediate, re-architect, retain, replace hoặc retire.
- PoC phải kiểm chứng các rủi ro quan trọng bằng workload gần production và tiêu chí đo được.
- Migration theo wave, data plan, cutover và rollback giúp giới hạn blast radius.
- Chỉ phê duyệt khi có owner, bằng chứng, acceptance criteria và phương án vận hành sau migration.

Đánh giá đúng mức độ phù hợp giúp tổ chức chọn ứng dụng nên chuyển trước, ứng dụng cần thay đổi và ứng dụng cần giữ lại. Kết quả là lộ trình migration có thể kiểm chứng, kiểm soát rủi ro và phù hợp năng lực vận hành của nền tảng đã chọn.
