# Ánh xạ nhu cầu ứng dụng với container, máy ảo hoặc dịch vụ được quản lý

## 1. Bắt đầu từ nhu cầu ứng dụng, không bắt đầu từ tên công nghệ

Trong một **Internal Developer Platform (IDP)**, developer muốn tạo dịch vụ, tác vụ nền, công việc theo lịch hoặc kho dữ liệu với những yêu cầu rõ ràng: phản hồi request đúng thời hạn, xử lý message không trùng, giữ dữ liệu an toàn và vận hành được ở môi trường đã chọn. Người dùng không nhất thiết muốn tự chọn cluster, máy ảo, network subnet, image host hay quy trình vá hệ điều hành.

**Bài toán của runtime platform** là biến các yêu cầu đó thành một lựa chọn triển khai hợp lý: chạy ứng dụng trong container được điều phối, trên máy ảo (VM) hoặc trên một dịch vụ thực thi/quản lý do nhà cung cấp vận hành. Đây là một phần của việc thiết kế Internal Developer Platform như **sản phẩm nội bộ**: tập trung trải nghiệm developer vào ý định của workload, còn đội nền tảng xây dựng golden paths, guardrails, API tự phục vụ, service catalog và khả năng quan sát.

Ví dụ, một tổ chức cần triển khai:

- `orders-api`: HTTP API stateless, triển khai thường xuyên, phụ thuộc database và đòi hỏi độ trễ có thể dự đoán.
- `payment-events-worker`: consumer bất đồng bộ với queue, tự mở rộng theo backlog, có logic idempotency và dead-letter.
- `daily-reconciliation`: công việc đối soát chạy theo lịch, có deadline, dùng nhiều CPU trong khoảng ngắn.
- `legacy-reporting`: ứng dụng cũ chỉ hỗ trợ một phiên bản hệ điều hành, thư viện native và license theo máy.
- PostgreSQL hoặc message broker dùng chung: cần backup, replication, bản vá, khả năng phục hồi và người vận hành có năng lực.

Đưa mọi thứ lên Kubernetes vì “đã có cluster”, hoặc mặc định chọn VM vì “đội ứng dụng quen SSH”, đều bỏ qua hợp đồng thực thi và tổng chi phí vận hành. Ngược lại, dùng dịch vụ managed cho mọi việc cũng không luôn khả thi nếu workload có yêu cầu về kernel, runtime, mạng hoặc dữ liệu đặc thù.

**Nguyên tắc trọng tâm:** chọn mô hình chạy từ **ràng buộc bắt buộc → nhu cầu phi chức năng → trách nhiệm vận hành → bằng chứng thử nghiệm**. Không chọn công nghệ chỉ từ sở thích của người xây platform.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt container, VM và các dạng dịch vụ được quản lý về **ranh giới trách nhiệm**, không chỉ về kiểu đóng gói.
2. Thu thập yêu cầu workload đủ để chọn runtime và ghi rõ các yếu tố chưa biết.
3. Xây quy trình ra quyết định có hard constraints, đánh đổi, review và ngoại lệ.
4. Ánh xạ HTTP service, queue worker, scheduled job, ứng dụng legacy và dữ liệu có trạng thái vào các golden paths phù hợp.
5. Thiết kế hợp đồng API và catalog hiển thị ý định, placement, policy và trạng thái thực tế.
6. Thử nghiệm, ước lượng chi phí, theo dõi SLO và tái đánh giá khi nhu cầu thay đổi.

## 2. Phân biệt lớp đóng gói, lớp thực thi và mức độ managed

Từ “container”, “máy ảo” và “managed service” thường xuất hiện trong một danh sách lựa chọn, nhưng **chúng không phải ba nhóm loại trừ nhau**.

- **Container** là cách đóng gói tiến trình và dependency; container vẫn cần chạy trên host (có thể là VM). Container có thể chạy dưới một orchestration cluster do tổ chức vận hành hoặc trong dịch vụ container managed.
- **VM** cung cấp môi trường hệ điều hành/compute ảo hóa. VM có thể chạy ứng dụng trực tiếp, chạy container runtime, hoặc là worker node của Kubernetes.
- **Managed service** mô tả **phần trách nhiệm do nhà cung cấp hoặc đội platform nhận vận hành**. Ví dụ managed container runtime, application hosting, function-as-a-service, managed database, managed queue và Kubernetes control plane được quản lý có các ranh giới trách nhiệm khác nhau.

Vì vậy một workload có thể đồng thời là **containerized application chạy trên managed container service**, còn một database managed vẫn được xây trên tài nguyên tính toán ở tầng dưới mà application team không quản trị trực tiếp.

### Bốn trục cần mô tả độc lập

| Trục | Các giá trị điển hình | Câu hỏi |
| --- | --- | --- |
| **Đóng gói** | Container image, VM image, application bundle, function package | Artifact được xây, pin và phát hành thế nào? |
| **Môi trường tính toán** | VM, container host, Kubernetes, managed execution runtime | Ai kiểm soát OS, process lifecycle và scheduling? |
| **Mức dịch vụ được quản lý** | Self-managed, managed control plane, managed application runtime, fully managed data service | Ai patch, scale, backup và khôi phục? |
| **Loại workload** | Online service, worker, scheduled/batch job, stateful data service | Hành vi request, message, lịch và dữ liệu ra sao? |

Điều này tránh nhầm lẫn quan trọng: **nâng mức managed thường giảm việc vận hành hạ tầng của đội mình nhưng không chuyển trách nhiệm tính đúng đắn ứng dụng, dữ liệu, IAM hay cấu hình bảo mật cho nhà cung cấp**.

## 3. Bản đồ các lựa chọn runtime thường gặp

| Lựa chọn | Developer cung cấp | Platform/provider đảm nhận | Điểm cần kiểm chứng |
| --- | --- | --- | --- |
| **Container orchestrator** (ví dụ Kubernetes) | Image, resource profile, probes, identity, deployment intent | Scheduling, rollout, service routing và cluster services theo hợp đồng | Cluster operations, policy, capacity, network, observability |
| **Managed container execution** | Container image, entrypoint, service/job config | Tùy sản phẩm: cấp compute, route, scale, patch host | Cold start, execution duration, network, state, quota, region |
| **VM với image chuẩn** | Application bundle/container và cấu hình cần thiết | Hypervisor/VM provisioning; tổ chức thường giữ trách nhiệm guest OS và app | OS patch, hardening, reboot, backup, autoscaling, agent |
| **Managed application/PaaS** | Code hoặc artifact, runtime config | Build/run/route/scale theo capability dịch vụ | Runtime version, file system, connection limits, portability |
| **Functions/event execution** | Handler, dependencies, event binding | Runtime scheduling/invocation theo platform | Timeout, cold start, concurrency, delivery/retry semantics |
| **Managed database/queue/cache** | Schema, client config, data policy, capacity tier | Một phần hoặc phần lớn engine vận hành, patch/backup/replication theo gói dịch vụ | Data ownership, HA/DR, access, migration, quotas, restore |
| **Specialized VM/host** | Native binary, OS/driver và application lifecycle | VM/host orchestration, network/backup tùy ranh giới | Kernel/driver/licensing và kỹ năng vận hành |

Các tên ở bảng là **nhóm khả năng**, không phải cam kết sản phẩm. Một managed container service có thể hỗ trợ job dài, một dịch vụ khác có giới hạn thời gian; một PaaS có thể cho cấu hình private networking, dịch vụ khác không. Quyết định cuối phải dựa trên feature/region/version và điều kiện hợp đồng của nhà cung cấp đang được tổ chức phê duyệt.

### Trách nhiệm vận hành nhìn theo tầng

~~~mermaid
flowchart TD
    A[Nhu cầu ứng dụng] --> B[Contract: kind, SLO, state, policy]
    B --> C{Điều kiện bắt buộc?}
    C -->|Kernel/OS/native control| D[VM hoặc môi trường chuyên biệt]
    C -->|Có hỗ trợ trên managed runtime| E[Managed execution]
    C -->|Cần orchestration/custom controllers| F[Container orchestrator]
    B --> G[Dependency dữ liệu riêng]
    G --> H{Managed DB/queue đủ điều kiện?}
    H -->|Có| I[Managed data service]
    H -->|Không| J[Self-managed với trách nhiệm rõ]
    D --> K[Policy + identity + telemetry]
    E --> K
    F --> K
    I --> K
    J --> K
~~~

Sơ đồ mang tính **gợi ý đường khảo sát**; không có quy tắc chung rằng mọi ứng dụng cần kiểm soát OS đều phải dùng VM chuyên biệt. Nếu một managed runtime đã đáp ứng đầy đủ yêu cầu và policy, nó vẫn có thể được chọn.

## 4. Thu thập yêu cầu bằng workload profile

Nền tảng nên yêu cầu developer khai báo một số **thuộc tính ý định** thay vì chọn tên nhà cung cấp quá sớm. Mỗi thuộc tính phải có ý nghĩa và cách xác minh.

### Bộ câu hỏi đầu vào

| Nhóm yêu cầu | Câu hỏi cần hỏi | Ảnh hưởng tới placement |
| --- | --- | --- |
| Loại chạy | HTTP/gRPC, consumer, scheduled job, long-running process? | Chọn service/job/worker contract phù hợp |
| Thời gian thực thi | Tiến trình luôn bật hay một invocation có điểm kết thúc? | Phân biệt continuous runtime với job/function |
| Lưu trạng thái | Có cần disk bền vững, state trên host hoặc database bên ngoài? | Hạn chế ephemeral execution; yêu cầu volume/data service |
| OS và dependency | Cần kernel module, Windows/Linux cụ thể, driver, license? | Có thể loại trừ runtime bị giới hạn |
| Lưu lượng | QPS, request burst, queue backlog, batch size và pattern | Autoscale, capacity, cold-start và quota |
| Hiệu năng | Latency p95/p99, throughput, GPU, I/O, network jitter? | Placement, warm capacity, phần cứng chuyên biệt |
| Độ tin cậy | SLO, RTO, RPO, thời gian bảo trì cho phép? | HA, multi-zone, failover, backup/restore |
| Dữ liệu | Classification, residency, encryption, audit? | Region, IAM, network và dịch vụ được phép |
| Kết nối | Public/private ingress, egress, IP cố định, hybrid/on-prem? | Managed network support, proxy và routing |
| Phát hành | Tần suất deploy, canary/blue-green, downtime tolerance? | Runtime có rollout và rollback phù hợp |
| Kỹ năng sở hữu | Đội app có năng lực OS/cluster/DB vận hành không? | Mức managed và hỗ trợ của platform |
| Chi phí | Ngân sách, peak/idle, yêu cầu predictability? | Pay-per-use, reserved capacity, vận hành |
| Tuân thủ | Có control bắt buộc, phê duyệt vendor và thời hạn lưu dữ liệu? | Policy gate và trách nhiệm báo cáo |

Không cần hiển thị tất cả câu hỏi cho mọi người. Ví dụ project template worker chỉ hiển thị thêm queue binding, idempotency, concurrency; còn template API chỉ cần exposure, port và profile. Những thuộc tính kỹ thuật chi tiết có thể được suy từ **golden path đã qua review**, nhưng phải cho developer xem preview và giới hạn hợp lệ.

### Ghi rõ giả định chưa có bằng chứng

Nếu workload chưa có số liệu production, có thể chọn profile thử nghiệm đã được duyệt trong dev và đo thực tế. Không tự bịa “5.000 RPS”, “99,99% SLA” hoặc vùng dữ liệu đã được cấp phép. Khi một thuộc tính là **hard constraint**, thiếu thông tin phải dẫn tới trạng thái cần xác minh thay vì chấm điểm như thể đã biết.

## 5. Phân biệt ràng buộc bắt buộc với tiêu chí đánh đổi

Một số yêu cầu không thể được bù bằng lợi ích chi phí:

- Dữ liệu bắt buộc ở region hoặc hệ thống đã được phép.
- Runtime phải hỗ trợ một OS/driver, hoặc có chứng nhận/phạm vi tuân thủ yêu cầu.
- Sản phẩm không được dùng public ingress hoặc chỉ được kết nối bằng private network.
- Workload phải có identity, encryption, retention và khả năng audit đúng policy.
- Deadline, giới hạn thời gian chạy hoặc nhu cầu persistent state mà runtime không hỗ trợ.
- Nhà cung cấp chưa được tổ chức duyệt hoặc không có đường hỗ trợ incident thích hợp.

Nếu một lựa chọn **không đáp ứng ràng buộc bắt buộc**, loại nó khỏi shortlist. Không dùng điểm giá rẻ để “cân bằng” vi phạm bảo mật hoặc residency.

Sau đó mới so sánh những tiêu chí có thể đánh đổi: tốc độ tạo mới, mức tùy chỉnh, chi phí, cold start, portability, công sức vận hành, tính năng rollout và DX. Một phương án phù hợp còn cần bằng chứng từ POC, benchmarks hoặc tài liệu capability đã được kiểm tra.

### Cách ra quyết định hai cổng

~~~mermaid
flowchart TD
    A[Input workload profile] --> B[Validate owner, policy, dữ liệu]
    B --> C{Hard constraints rõ và đáp ứng?}
    C -->|Không| D[BLOCKED hoặc cần assessment]
    C -->|Có| E[Shortlist runtime đủ điều kiện]
    E --> F[Đánh giá SLO, cost, ops, DX, portability]
    F --> G[POC với tải và failure modes thực]
    G --> H{Evidence đạt acceptance?}
    H -->|Không| I[Đổi profile/placement, xin ngoại lệ có kiểm soát]
    I --> E
    H -->|Có| J[Approved placement + decision record]
    J --> K[Provision qua IDP self-service]
    K --> L[Observed state + reassessment]
~~~

Quyết định có thể thay đổi khi tải, yêu cầu dữ liệu hoặc tính năng provider thay đổi. Vì vậy hãy lưu **lý do và bằng chứng**, không chỉ lưu một chuỗi `runtime=kubernetes`.

## 6. Container orchestrator: khi cần tính nhất quán và kiểm soát ở quy mô lớn

Một container orchestrator như Kubernetes phù hợp khi platform đã có năng lực vận hành và nhiều ứng dụng cần **scheduling, rollout, service discovery, policy, workload identity, autoscaling và observability** thống nhất.

### Đặc tính thường hữu ích

- Ứng dụng đã đóng gói container và phần lớn state có thể tách khỏi process.
- Nhiều service cùng chia sẻ cơ sở hạ tầng theo quota, namespace và security boundaries.
- Cần triển khai lặp lại bằng manifest/GitOps, canary, rollout, rollback và health check.
- Có các kiểu workload thường xuyên, background consumer hoặc batch jobs cần điều phối.
- Đội platform có khả năng xử lý cluster upgrades, network plugin, storage, admission và incident.

### Đánh đổi

Container giúp đóng gói, **không tự cung cấp isolation tuyệt đối**. Các container có thể chia sẻ kernel của host, nên security profile, runtime isolation, cgroups, RBAC, network policy và quyền node quan trọng. Ứng dụng vẫn phải xử lý config, graceful shutdown, health và dữ liệu đúng cách.

Tổ chức còn chịu chi phí vận hành: node capacity, cluster upgrade, add-ons, network, storage, certificate, quan sát và khắc phục sự cố. Managed Kubernetes control plane có thể giảm gánh nặng ở control plane nhưng không tự loại bỏ trách nhiệm node, workload, cấu hình và ứng dụng.

### Khi không nên chọn chỉ vì đã có cluster

- Workload rất nhỏ, ít traffic, có managed runtime đơn giản hơn thỏa đầy đủ yêu cầu.
- Ứng dụng buộc dùng OS/driver/kernel không tương thích node pools hiện có.
- Khối lượng data stateful cần kỹ năng và quy trình phục hồi mà platform chưa có.
- Ứng dụng cần cô lập mạnh mà cấu hình multi-tenant cluster hiện tại chưa đáp ứng.
- Team chưa có runbook hoặc SLO vận hành cluster đúng mức rủi ro.

Đây là lý do để **đánh giá**, không phải kết luận “Kubernetes không phù hợp” cho mọi trường hợp tương tự.

## 7. Máy ảo: khi quyền kiểm soát môi trường thực thi là yêu cầu cốt lõi

Máy ảo có thể là lựa chọn hợp lý khi ứng dụng cần **guest OS, kernel/driver, hệ thống file hoặc phần mềm bên ngoài phạm vi runtime container/managed đang hỗ trợ**. Nó cũng có thể là điểm dừng có kiểm soát cho các hệ thống legacy chưa thể đóng gói lại ngay.

### Trường hợp thường cân nhắc VM

- Ứng dụng cũ phụ thuộc Windows/Linux version cụ thể hoặc binary/installer không hỗ trợ runtime khác.
- Cần driver, agent, kernel feature hoặc license gắn với môi trường hệ điều hành.
- Cần kiểm soát sâu quá trình khởi động, filesystem, process supervisor hoặc network stack.
- Có yêu cầu chạy phần mềm thương mại với danh sách môi trường hỗ trợ hạn chế.
- Cần phân tách hoặc isolation ở cấp VM theo mô hình rủi ro và nhà cung cấp hạ tầng cụ thể.

### Nghĩa vụ vận hành không được bỏ qua

Với VM do tổ chức quản lý guest OS, đội platform hoặc ứng dụng phải có **golden image**, hardening, quản lý package, vá bảo mật, quét lỗ hổng, inventory, backup, monitoring, configuration management và quy trình cập nhật/reboot. Chỉ “cấp VM rồi giao SSH” không phải một runtime platform đủ chuẩn.

Ví dụ hợp đồng VM có thể yêu cầu:

~~~yaml
# internal-vm-workload.yaml - schema minh họa, không phải API cloud có sẵn
apiVersion: idp.example/v1
kind: VirtualMachineWorkload
metadata:
  name: legacy-reporting
  ownerRef: group:default/team-finance
spec:
  environment: dev
  baseImageProfile: approved-linux-legacy-compat
  computeProfile: vm-medium
  networkProfile: private-only
  access:
    interactiveLogin: restricted
    managementIdentity: managed-agent
  operations:
    patchWindowProfile: monthly-reviewed
    backupProfile: service-stateful
    monitoringProfile: vm-and-process
~~~

Các giá trị profile là placeholder và phải map sang image/VM size và control do tổ chức phê duyệt. Ví dụ không có nghĩa “vá mỗi tháng” là đủ đối với mọi CVE; bản vá khẩn có thể phải áp theo quy trình mức độ nghiêm trọng.

### VM không đồng nghĩa “an toàn hơn mọi container”

VM thường có boundary ảo hóa khác với container chia sẻ kernel, nhưng độ an toàn thực tế còn phụ thuộc hypervisor, guest patching, IAM, network, backup và hardening. Một VM mở SSH công khai hoặc giữ private key lâu dài có thể có rủi ro cao hơn một managed container được cấu hình tốt. Quyết định cần dựa trên **threat model và các control thật**, không dùng khẩu hiệu.

## 8. Managed container runtime, PaaS và function execution

Dịch vụ được quản lý có thể giúp developer giao image/code và nhận endpoint hoặc job run mà không vận hành node/cluster trực tiếp. Nó đặc biệt hấp dẫn khi platform muốn cung cấp **golden path ít tham số** cho các ứng dụng phù hợp.

### Khi managed runtime có lợi

- Workload dùng ngôn ngữ/OS và cấu hình được provider hỗ trợ.
- Không cần kernel control hoặc local disk bền vững ngoài hợp đồng.
- Có thể externalize state vào database/object store/queue và xử lý restart.
- Traffic có burst hoặc workload không chạy liên tục; billing theo mức sử dụng phù hợp.
- Provider có network, IAM, artifact policy, logging, deployment và region cần thiết.
- Tổ chức chấp nhận ranh giới trách nhiệm và mức phụ thuộc vào provider.

### Các giới hạn phải đo hoặc kiểm tra

| Chủ đề | Điều cần xác minh trên dịch vụ cụ thể |
| --- | --- |
| Thời gian thực thi | Max request/job duration, idle timeout, background process restrictions |
| Khởi động | Cold start, image pull, startup latency và warm capacity |
| Concurrency | Số request/invocation mỗi instance, scale limit và quota |
| Mạng | Private ingress/egress, VPC connectivity, egress IP, DNS/TLS |
| Storage | Ephemeral filesystem, volume support, file descriptor limits |
| Runtime | OS base, supported languages, custom image và native libraries |
| Identity | Workload identity, IAM mapping, secret integration, audit |
| Phát hành | Traffic splitting, deployment revisions, rollback và health |
| Quan sát | Logs/traces, per-instance visibility, queue/job metrics |
| Chi phí | Per request/CPU-second, idle/warm instances, egress và pricing tiers |

Không được khẳng định **mọi** managed runtime đều scale-to-zero hoặc hỗ trợ long-running worker. Một số sản phẩm chỉ xử lý invocation ngắn, một số hỗ trợ container service liên tục, và một số job có giới hạn riêng. IDP cần duy trì **capability catalog có phiên bản** cho những lựa chọn thực sự được phê duyệt.

### Function-as-a-service không phải mặc định cho mọi worker

Function execution thích hợp với các tác vụ nhỏ và event-driven trong giới hạn provider, nhưng cần xem delivery semantics, concurrency burst, thời gian chạy, kết nối database và chi phí invocation. Nếu một tác vụ xử lý kéo dài nhiều giờ, giữ kết nối lâu hoặc cần checkpoint/worker loop, container job hoặc worker runtime khác có thể hợp lý hơn. Cần đánh giá thực nghiệm, không dựa vào tên “serverless”.

## 9. Managed data service: quyết định riêng với nơi chạy mã ứng dụng

Một lỗi kiến trúc thường gặp là gộp “database chạy trên Kubernetes” hoặc “database chạy trên VM” vào cùng quyết định với nơi chạy HTTP API. **Data plane có đặc tính khác compute plane**: bền vững, recovery, schema migration, replication, lưu trữ, encryption và audit.

### Bài toán chọn nơi vận hành dữ liệu

| Thành phần | Lựa chọn thường gặp | Vấn đề chính |
| --- | --- | --- |
| Database giao dịch | Managed relational DB, self-managed DB trên VM/cluster | Durability, HA, backup/restore, schema, IAM, throughput |
| Cache | Managed cache, cache container/VM, local in-process cache | Eviction, consistency, persistence, cost |
| Queue/stream | Managed broker/stream, broker self-managed | Delivery, partition, retention, DLQ, replay, lag |
| Object storage | Managed object store hoặc hệ thống tương đương | Data locality, access policy, retention, lifecycle |
| Search/analytics | Managed engine hoặc self-hosted cluster | Sharding, indexing, upgrade, ingestion, recovery |

Managed database có thể giảm phần việc patching/HA infrastructure, nhưng **đội ứng dụng vẫn sở hữu schema, query, transaction, data quality, phân quyền phù hợp và kiểm tra khả năng phục hồi**. Backup có sẵn không có nghĩa restore đã được kiểm nghiệm; SLA của provider không đảm bảo SLO nghiệp vụ nếu connection pool, query hoặc migration ứng dụng lỗi.

### Nguyên tắc với dữ liệu có trạng thái

- Không đặt dữ liệu quan trọng trong **ephemeral container filesystem** rồi tin rằng restart sẽ giữ nguyên.
- Chọn RPO/RTO cùng business owner và xác minh backup/restore hoặc replication đáp ứng phạm vi.
- Quy định rõ region, encryption, retention và deletion policy.
- Theo dõi sự phát triển dung lượng, throughput, connection count và chi phí lưu trữ.
- Phân biệt **backup**, **high availability** và **disaster recovery**; ba khái niệm giải quyết các dạng sự cố khác nhau.
- Với self-managed data services, phải chứng minh đội vận hành đủ năng lực triển khai/upgrade/backup/failover/incident; không chọn self-managed chỉ vì phí thuê dịch vụ có vẻ thấp.

### Một kiến trúc pha trộn thường hợp lý

~~~mermaid
flowchart LR
    A[HTTP API - managed container] --> B[Managed relational database]
    A --> C[Managed event queue]
    C --> D[Background worker - container orchestrator]
    D --> B
    E[Scheduled job - managed batch execution] --> B
    F[Legacy reporting - private VM] --> B
    G[IDP identity, policy, catalog, observability] --- A
    G --- D
    G --- E
    G --- F
~~~

Đây là **ví dụ mô hình hỗn hợp**, không khẳng định tất cả các kết nối được phép mặc định. Network, identity, data classification, quotas và latency phải được kiểm tra; một database không nhất thiết nên bị truy cập trực tiếp bởi mọi workload.

## 10. Online service: chọn runtime theo latency, traffic và rollout

Với HTTP API như `orders-api`, đầu vào quan trọng gồm traffic shape, p95/p99 latency, private/public exposure, connection behavior, state, tần suất deploy và SLO.

### Đánh giá ba đường

**Managed container/PaaS:** có thể tốt khi service stateless, kết nối với managed data services, cần nhanh có endpoint, tự mở rộng phù hợp và chấp nhận giới hạn provider. Cần đo cold start, request timeout, concurrent requests, private networking và chi phí khi load tăng.

**Container orchestrator:** thường thuận tiện khi tổ chức có nhiều API, cần routing/policy nhất quán, custom rollout, service mesh hoặc advanced scheduling. Cần tính công sức cluster/add-on operation và capacity theo SLO.

**VM:** phù hợp khi API phụ thuộc OS/driver/vendor stack cụ thể hoặc chưa thể containerize an toàn. Cần chiến lược image/patch, multi-instance, load balancing, rollout và health. Nếu chỉ có một VM mà yêu cầu availability cao, cấu hình đó khó đáp ứng dù hiệu năng một máy rất tốt.

### Yêu cầu không đổi theo runtime

- Ứng dụng xử lý request đúng semantics, timeout và backpressure.
- Liveness/readiness hoặc health signal phù hợp; không coi process tồn tại là business healthy.
- Graceful shutdown khi thay phiên bản hoặc scale down.
- Identity, TLS, private networking, rate limit và secret references theo policy.
- Artifact pin bằng digest/immutable revision, CI/CD có quyền tối thiểu.
- Có log/metric/trace cho lỗi, độ trễ và saturation.

**Kết luận:** nếu hai runtime đều đáp ứng hard constraints và SLO, IDP có thể ưu tiên đường managed dễ vận hành hơn; nhưng phải chứng minh không bị giới hạn bởi networking, cold start hoặc sự phụ thuộc provider đặc thù.

## 11. Background worker: mapping theo queue, thời gian xử lý và backpressure

Đối với `payment-events-worker`, câu hỏi không phải “có endpoint HTTP không?” mà là: worker có thể đọc queue được cấp quyền, xử lý side effect đúng, thừa nhận message đúng thời điểm, scale theo backlog và drain khi rollout hay không.

### So sánh khả năng

| Khía cạnh | Container orchestrator | Managed worker/event runtime | VM |
| --- | --- | --- | --- |
| Long-running consumer | Tự quản lý Deployment/worker contract | Tùy capability sản phẩm | Có thể chạy process thường trực |
| Scale theo queue | Custom/external metrics hoặc integration | Có thể có event-driven scaling | Cần autoscaling/process orchestration riêng |
| Broker binding | Tự tích hợp IAM/network/SDK | Tùy supported triggers/connectors | Tự cấu hình agent, IAM/network |
| Shutdown/drain | Hook, termination grace, consumer coordination | Cần xác minh invoke/termination semantics | Process supervisor + lifecycle scripting |
| Backpressure | Điều chỉnh replicas/concurrency | Concurrency limits và quota | Application/pool controls |
| Vận hành | Cluster + worker | Phụ thuộc provider contract | Guest OS + worker process |

### Ràng buộc không được bỏ qua

- **Delivery semantics:** at-least-once/redelivery cần idempotent business logic; nhà cung cấp compute không giải quyết hộ.
- **Ack/visibility timeout:** phải phù hợp thời gian xử lý và thứ tự commit side effect.
- **DLQ/replay:** ai kiểm tra poison message, lưu bao lâu và ai được replay?
- **Concurrency:** tăng worker có thể gây overload downstream hoặc phá thứ tự xử lý.
- **Scale-to-zero:** chỉ dùng nếu cơ chế wakeup từ broker và latency/retention cho phép.
- **Stateful local processing:** cần checkpoint, durable state hoặc kế hoạch phục hồi; không phụ thuộc disk cục bộ dễ mất.

**Ví dụ chọn:** một consumer ngắn, không giữ kết nối lâu và có event trigger được hỗ trợ có thể phù hợp managed event execution. Một worker duy trì session với broker, xử lý liên tục và cần điều phối partition có thể thích hợp trên orchestrator. Một chương trình legacy gắn thư viện native chưa containerize có thể dùng VM có giám sát và runbook, rồi lập kế hoạch chuyển đổi.

## 12. Scheduled job và batch: tính theo run chứ không theo tiến trình luôn bật

Một công việc như `daily-reconciliation` chạy mỗi ngày, xử lý khối dữ liệu nhất định rồi kết thúc. Chạy một VM 24/7 chỉ để thực hiện công việc vài giờ mỗi ngày có thể tốn tài nguyên không cần thiết, nhưng managed jobs vẫn phải đáp ứng deadline, network, dữ liệu và thời lượng chạy.

### Những yếu tố quyết định

| Yêu cầu | Hàm ý lựa chọn |
| --- | --- |
| Chạy không liên tục, khởi động theo lịch | Managed job, Kubernetes Job/CronJob hoặc batch scheduler đều có thể |
| Deadline chặt, thời gian chạy dài | Kiểm tra execution cap, queue wait time, priority và capacity |
| Cần GPU hoặc CPU/memory rất cao | Xem specialized batch pool, VM size, quota và region |
| Dữ liệu lớn nằm trong mạng riêng | Đánh giá network/egress, data locality và IAM |
| Job có khả năng chạy lại | Dùng logical period/run key và idempotency cho kết quả |
| Không được chạy chồng nhau | Concurrency policy phải thực sự được scheduler hỗ trợ |
| Cần backfill nhiều kỳ | Định nghĩa quota, lịch sử run và mức tải khi backfill |

### Lịch chạy có thể bị lặp hoặc bỏ qua

Không được dựa vào tên “scheduler” để khẳng định job sẽ chạy **chính xác một lần**. Trong thực tế cần xét missed schedule, retry, downtime, DST, overlap và manual trigger. Ứng dụng nên dùng **business period key**, ví dụ `reconciliation:2026-12-01`, để một lần chạy lặp không nhân đôi kết quả. Runtime contract cần lưu scheduled time, actual start/end, attempt, final status và output verification.

### Điều kiện bàn giao

Một schedule được đăng ký chưa chứng minh công việc đã thành công. Portal nên phân biệt `SCHEDULED`, `RUNNING`, `LAST_RUN_SUCCEEDED`, `LAST_RUN_FAILED`, `MISSED_DEADLINE`, với ý nghĩa được công bố. Khi lịch đầu tiên chưa tới, không thể gắn “job success” từ một cron expression hợp lệ.

## 13. Legacy và ứng dụng đặc thù: chấp nhận ngoại lệ có thời hạn

Không phải mọi ứng dụng có thể chuyển sang golden path container trong một sprint. VM hoặc môi trường riêng có thể là lựa chọn có trách nhiệm khi:

- Code chưa hỗ trợ container hoặc phụ thuộc ứng dụng thương mại theo OS.
- Yêu cầu kernel/driver/hardware không có trên managed runtimes được duyệt.
- Thay đổi lớn có thể phá nghiệp vụ hoặc dữ liệu, cần một giai đoạn ổn định.
- Chi phí chuyển đổi ngay vượt lợi ích, nhưng có kế hoạch giảm rủi ro rõ.

**Ngoại lệ không phải bỏ quản trị.** IDP vẫn phải tạo/sửa VM qua self-service API có authorization, image chuẩn, audit, secret management, networking, backup, agent giám sát và lifecycle. Một ticket “xin VM rồi tùy bạn SSH” làm đứt service catalog, ownership và khả năng đo DX.

### Phiếu ngoại lệ cần có

| Thông tin | Nội dung |
| --- | --- |
| Lý do không dùng golden path mặc định | Ràng buộc OS/driver/vendor hoặc bằng chứng kỹ thuật |
| Owner và người phê duyệt | Nhóm ứng dụng, platform/security theo quyền |
| Phạm vi | Môi trường, cloud account, region, tài nguyên và dữ liệu |
| Kiểm soát bù trừ | Network isolation, patch cadence, EDR, backup, audit |
| Hỗ trợ | Runbook, on-call/escalation, SLO và giới hạn hỗ trợ |
| Thời hạn tái đánh giá | Mốc review, điều kiện tiếp tục hoặc migration |
| Exit strategy | Khi có thể containerize/chuyển managed, lộ trình và rollback |

Không áp một thời hạn tùy ý cho mọi trường hợp. Thời hạn phải dựa vào mức rủi ro, khả năng chuyển đổi và chính sách có thẩm quyền.

## 14. Bảo mật và shared responsibility là một phần của placement

Sự khác biệt giữa các runtime không chỉ là giá hoặc hiệu năng. Mỗi lựa chọn phân chia **trách nhiệm vận hành và bảo mật** khác nhau.

| Lớp | Container cluster do tổ chức vận hành | VM ứng dụng | Managed application/data service |
| --- | --- | --- | --- |
| Host/guest OS | Platform vận hành node và cấu hình runtime | Chủ sở hữu VM hoặc platform vận hành guest OS | Provider đảm nhiệm một phần/đa phần theo dịch vụ |
| Runtime patching | Platform và application chia theo container/base image | Guest OS + libraries phải có owner rõ | Provider patch runtime trong giới hạn hỗ trợ; app vẫn quản dependency riêng |
| Application code | Service owner | Service owner | Service owner |
| Identity & access | Platform cấp primitives, owner chọn scopes hợp lệ | IAM/network/agent cần quản lý | Customer vẫn cấu hình IAM, accounts, policies |
| Secrets | Secret manager/integration và app usage | Secret manager/agent + app usage | Integration với secrets và quyền do customer định nghĩa |
| Data schema/access | Service owner | Service owner | Service owner, dù DB engine được quản lý |
| Backup/restore | Phân theo loại data service | Phải chỉ định người thực hiện, kiểm thử restore | Provider có capability; customer chọn policy và xác minh |
| Observability | Agent/collector + app instrumentation | Agent + app instrumentation | Provider metrics + app telemetry, quyền/retention |
| Compliance evidence | Platform và các teams cùng cung cấp | Chủ VM và teams liên quan | Provider assurance + bằng chứng cấu hình/usage của customer |

Không nên gọi một managed service “không cần quản lý” hoặc xem VM “hoàn toàn tự chủ”. Hợp đồng phải nêu rõ ai quản lý encryption key, IAM role, schema, networking, log retention, upgrades và incident triage.

### Phân quyền theo điểm thực thi

Một manifest sinh từ template có cấu hình tốt vẫn có thể bị sửa. Các guardrail cần tồn tại tại **self-service API**, CI/CD, provider/IAM, network và admission/policy engine phù hợp. Không cấp credential cluster-admin, VM admin hay database admin đại trà chỉ để đơn giản hóa scaffold.

### Data residency và yêu cầu kết nối

Một managed service có thể không hiện diện ở region được phép hoặc không hỗ trợ private connectivity cần thiết. Khi đó **không chọn**, dù giao diện rất tiện. Nếu dùng VM để vượt hạn chế, phải chứng minh VM thực sự đáp ứng residency và controls; “tự quản” không miễn trừ nghĩa vụ tuân thủ.

## 15. Performance và độ tin cậy: chọn theo bằng chứng

**Yêu cầu phi chức năng (NFR)** phải được diễn đạt thành phép kiểm tra có thể thực hiện, không chỉ câu “dịch vụ cần nhanh và ổn định”.

### Những phép thử nên có

- **Online:** p95/p99 latency, error rate, throughput và saturation ở traffic đại diện; cold start và scale-up delay nếu có.
- **Worker:** throughput, oldest message age, lag, retry/DLQ, behavior khi broker redeliver và tải downstream.
- **Batch:** queue wait, run duration, deadline miss, cold-start overhead và concurrency.
- **Stateful data:** query latency, backup window, restore test, replication lag, failover behavior và integrity.
- **VM/OS-specific:** reboot/patch recovery, process supervisor, network disruption và agent health.

Không dùng benchmark “Hello World” để suy luận latency production khi workload thật phụ thuộc database, mạng, dữ liệu lớn và authorization. POC cần dữ liệu đã làm sạch, tải có hình dạng phù hợp và kiểm tra kịch bản lỗi.

### SLO thuộc tầng nào?

| Tầng | Ví dụ hợp đồng | Chủ thể |
| --- | --- | --- |
| Provider | Availability của dịch vụ managed theo gói cụ thể | Provider theo hợp đồng dịch vụ |
| Platform | Thời gian cấp workload, deploy path, quota API, telemetry availability | Platform Team |
| Application | Request success/latency, queue processing time, batch deadline | Service Owner |
| Business | Đơn hàng hoàn tất, đối soát đúng kỳ, dữ liệu nhất quán | Product/Application Team |

Không cộng hoặc lấy một con số SLA nhà cung cấp làm SLO của cả ứng dụng mà không phân tích dependency. Một API có thể phụ thuộc database và queue; mỗi tầng có failure modes khác nhau. SLO và error budget cần do team có trách nhiệm quyết định, không bịa mục tiêu số trong template.

### RTO/RPO với dữ liệu

**RTO** (Recovery Time Objective) là mục tiêu thời gian phục hồi; **RPO** (Recovery Point Objective) là mức mất dữ liệu tối đa có thể chấp nhận theo thời gian. Cần xác định với business owner trước khi lựa chọn DB hoặc volume. Managed backup và replica không tự chứng minh RTO/RPO đã đạt; phải có bài thử phục hồi phù hợp.

## 16. Chi phí: tổng sở hữu quan trọng hơn giá máy theo giờ

Một lựa chọn placement có chi phí từ nhiều nguồn. Đừng chỉ so mức compute công bố.

| Thành phần chi phí | Container orchestrator | VM | Managed runtime/service |
| --- | --- | --- | --- |
| Compute idle | Node capacity, system pods, overprovision | VM chạy khi idle | Có thể tính theo provisioned/warm capacity hoặc usage |
| Theo tải | Autoscale node/pod, storage/network | VM scale set hoặc tăng instance | Invocation/CPU-memory time/throughput tiers |
| Vận hành | Cluster upgrades, networking, observability | Guest patch, golden image, backups | Quản cấu hình, quota, vendor features; ít OS ops hơn |
| Mạng | Cross-zone/region, load balancer, egress | Tương tự, NAT/LB | Private connector, egress, data transfer tùy dịch vụ |
| Dữ liệu | Storage/backup/snapshot/IOPS | Disk/snapshot/backup | Storage, backup, operations, replicas |
| Rủi ro | Outage/incident, kỹ năng khan hiếm | OS drift, patching toil | Lock-in, quota, migration và incident từ provider |

### Mô hình chi phí để ước lượng, không phải bảng giá

Có thể tính theo các hạng mục: **compute + network + storage + observability + backup + license + vận hành con người + dự phòng rủi ro**, với đơn giá thực tế lấy từ pricing calculator/hợp đồng đã được tổ chức duyệt. Ước lượng tối thiểu cần ba kịch bản: **idle**, **typical**, **peak**; thêm workload growth và outage/failover khi có ý nghĩa.

Các ngộ nhận thường gặp:

- Serverless tính theo sử dụng **không chắc luôn rẻ** khi workload chạy liên tục, cần warm instances hoặc mạng riêng đắt.
- VM có đơn giá compute thấp **không chắc tổng chi phí thấp** nếu đội phải vá OS, restore, trực incident.
- Cluster có capacity sẵn không có nghĩa mỗi workload “miễn phí”; vẫn có opportunity cost, quotas và shared capacity.
- Chi phí chuyển dữ liệu lớn giữa các region hoặc qua managed service có thể chi phối tổng tiền.

Khi có nhiều phương án vượt qua hard constraints, trình bày **dải chi phí dự kiến và giả định**, không dùng một con số “rẻ nhất” không có nguồn.

## 17. Developer experience: ẩn phức tạp nhưng vẫn cho phép giải thích

Một runtime platform được cung cấp như sản phẩm nội bộ nên có **golden path theo loại ứng dụng**, không phải bắt developer điền manifest Kubernetes, VM launch form và cloud console rồi tự nối kết.

### Đề xuất giao diện tự phục vụ

Portal/API có thể yêu cầu:

1. **Workload kind:** HTTP service, background worker, scheduled job, VM-specialized hoặc data dependency.
2. **Owner, environment, data classification** đã đối chiếu identity.
3. **Artifact:** source/repository hoặc image digest từ pipeline chuẩn.
4. **Runtime profile:** kích thước/latency/capacity tier được duyệt.
5. **Bindings:** database, queue, secret, network và schedule phù hợp.
6. **Constraints:** residency, GPU, OS, public ingress hay yêu cầu compliance có thẩm quyền.
7. **Preview:** lựa chọn runtime, lý do, tài nguyên dự kiến, quota, chi phí ước lượng và các kiểm soát.
8. **Create:** operation ID, trạng thái, resource IDs và links thực tế.

Nếu API chọn managed runtime, điều đó không bắt developer chuyển sang làm quen từng cloud API. Nếu yêu cầu đặc thù phải dùng VM, portal vẫn cần đưa owner, patch/backup profile, IAM, monitoring và kênh hỗ trợ vào cùng trải nghiệm.

### Chọn runtime tự động có phải mục tiêu bắt buộc?

Không nhất thiết. **Auto-placement** chỉ hữu ích khi constraints và capability registry đủ tin cậy. Trong giai đoạn đầu, platform có thể hỗ trợ **một default path** cho mỗi workload và cho phép **một số lựa chọn đặc thù có review**. Tối ưu cho tính giải thích và an toàn trước khi tối ưu tự động hóa xếp hạng phức tạp.

## 18. Thiết kế một bản khai báo ý định trung lập nhà cung cấp

Lớp self-service có thể dùng **intent contract** để tách nhu cầu ứng dụng khỏi cơ chế cấp tài nguyên. Đây là **schema nội bộ minh họa**, không phải CRD hay API chuẩn của Kubernetes, Backstage hoặc cloud provider.

~~~yaml
apiVersion: idp.example/v1
kind: WorkloadIntent
metadata:
  name: orders-api
  ownerRef: group:default/team-checkout
spec:
  workload:
    kind: onlineService
    artifactRef: registry.example.internal/checkout/orders-api@sha256:REPLACE_DIGEST
    ports:
      - name: http
        containerPort: 8080
  environment: dev
  requirements:
    networkExposure: internal
    dataClassification: internal
    regionPolicy: approved-region-set
    latencyProfile: interactive
    availabilityProfile: standard
    execution:
      needsKernelCustomization: false
      persistentLocalFilesystem: false
  capacity:
    profile: small
    scalingProfile: http-standard
  bindings:
    databaseRef: checkout-orders-dev
  operations:
    deploymentProfile: rolling
    monitoringProfile: standard-http
~~~

Một input như `needsKernelCustomization: false` **không phải bằng chứng** rằng mã có thể chạy an toàn ở bất kỳ runtime nào. Các điều kiện phải được xác minh từ workload contract, image/test và policy. Caller cũng không tự có quyền vào `approved-region-set` hoặc database binding chỉ vì khai báo đúng tên.

### Từ intent sang quyết định có thể giải thích

~~~yaml
# placement-decision.yaml - output minh họa của placement policy
operationId: op-8127
workloadRef: component:default/orders-api
decision:
  selectedProfile: managed-container-dev
  placementClass: managed-container-execution
  status: approved
  reasons:
    - Stateless HTTP request path đáp ứng profile đã duyệt
    - Private network và workload identity đã được kiểm chứng
    - Không yêu cầu quyền kiểm soát guest OS
  verifiedConstraints:
    - organization-policy-v5
    - runtime-capability-profile-v3
  evidence:
    capabilityRevision: cap-rev-42
    validationRunRef: sandbox-run-123
~~~

Mọi giá trị trên chỉ dùng để minh họa cấu trúc **audit/giải thích**. Nếu chưa có POC, `status` phải thể hiện chưa được xác minh thay vì ghi `approved` giả. Trong triển khai thật, lưu version policy, capability, chủ thể quyết định và timestamp.

## 19. Cơ chế lựa chọn: hard filters rồi so sánh ưu tiên

Một placement engine có thể thực hiện trình tự đơn giản:

~~~typescript
// Pseudocode; các interface phải được hiện thực bằng inventory/policy thật.
async function decidePlacement(intent: WorkloadIntent, caller: Identity) {
  const owner = await identity.resolveOwner(intent.metadata.ownerRef);
  await authorization.assertCanDeploy(caller, owner, intent.spec.environment);

  const requirements = validateIntent(intent);
  const candidates = await capabilityRegistry.listApprovedRuntimeProfiles();

  const eligible = [];
  for (const candidate of candidates) {
    const check = await policy.checkHardConstraints({
      intent: requirements,
      candidate,
      owner
    });
    if (check.allowed && check.evidenceComplete) {
      eligible.push(candidate);
    }
  }

  if (eligible.length === 0) {
    return {
      status: "ASSESSMENT_REQUIRED",
      reasons: ["No approved runtime meets all verified hard constraints"]
    };
  }

  const ranked = await evaluator.rankWithDeclaredPriorities(
    eligible, requirements
  );
  return approval.createExplainableDecision(ranked, requirements);
}
~~~

Điểm quan trọng trong ví dụ:

- Không để **chi phí thấp** ghi đè một hard constraint bị deny.
- Không chấm điểm ứng viên thiếu bằng chứng như thể đã đạt yêu cầu.
- Không lấy `ownerRef` từ payload làm bằng chứng quyền của người gọi.
- Không biến function trên thành quyền deploy: **provisioning backend/provider** vẫn xác thực lại khi tạo resource.

### So sánh với trọng số khi đã qua cổng bắt buộc

Có thể đánh giá theo các tiêu chí như phù hợp latency, effort vận hành, tổng chi phí, độ phức tạp migration, khả năng mở rộng và DX. Điểm số nếu dùng phải công bố **thang điểm, trọng số, giả định, nguồn số liệu**. Kết quả là đầu vào quyết định, **không thay POC và review** khi workload rủi ro cao.

Ví dụ cho một API stateless: managed container và Kubernetes đều đáp ứng policy; managed container đơn giản hơn để vận hành, Kubernetes có nhiều cơ chế canary tùy chỉnh hơn. Phương án cuối phụ thuộc SLO, tần suất deploy, chi phí, network và năng lực đội platform ở thời điểm đánh giá. Không có bảng “Kubernetes luôn tốt hơn managed” hoặc ngược lại.

## 20. Policy, provisioning và hiện trạng chạy phải khớp

Sau khi chọn placement, IDP cần đảm bảo **thao tác cấp tài nguyên thực tế** tuân theo quyết định được phê duyệt. Hệ thống có thể dùng API, IaC/GitOps hoặc orchestrator controller, nhưng cần operation record và idempotency.

~~~mermaid
sequenceDiagram
    participant D as Developer Portal
    participant A as IDP API
    participant P as Identity + Policy
    participant C as Capability Registry
    participant E as Placement Engine
    participant R as Runtime Provider
    participant S as Service Catalog
    D->>A: Submit workload intent
    A->>P: Validate owner, policy, quota
    A->>C: List approved profiles and limits
    C-->>A: Versioned capability data
    A->>E: Select eligible placement
    E-->>A: Decision + evidence
    A->>R: Provision with scoped identity
    R-->>A: Resource IDs + observed state
    A->>S: Register owner, runtime and links
    A-->>D: Operation status + real URLs
~~~

### Idempotency và lỗi một phần

Nếu API tạo workload thành công nhưng catalog registration timeout, đừng báo “không có tài nguyên” rồi tạo mới vô điều kiện. Lưu provider IDs và step states, reconcile trước khi retry. Nếu user hủy khi chưa bàn giao, áp quy tắc cleanup theo resource ownership; **không tự xóa database có dữ liệu chỉ vì một operation tạo project thất bại**.

### Hợp đồng trạng thái đầu ra

| Trạng thái | Ý nghĩa |
| --- | --- |
| `VALIDATED` | Input và policy cơ bản hợp lệ, chưa có nghĩa đã provision |
| `PLACEMENT_APPROVED` | Profile được chọn và có bằng chứng đủ theo hợp đồng |
| `PROVISIONING` | Đang tạo/cập nhật resource ở provider |
| `CONFIGURED` | Desired configuration đã được ghi |
| `RUNTIME_VERIFIED` | Đã đọc lại trạng thái provider và vượt qua smoke test tương ứng |
| `PARTIAL_FAILURE` | Có resource tạo được, bước còn lại chưa hoàn tất |
| `BLOCKED` | Policy/capability/approval hoặc quyền chưa đáp ứng |
| `READY` | Các điều kiện bàn giao đã công bố đều đạt |

Với scheduled job, “schedule registered” và “run đầu tiên thành công” có thể là **hai mốc khác nhau**. Portal không được dùng một badge `READY` để giả định một job chưa tới lịch đã xử lý thành công.

## 21. Migration giữa container, VM và managed runtime

Placement không phải một quyết định bất biến. Lưu lượng tăng, giới hạn nhà cung cấp thay đổi, ứng dụng được refactor hoặc yêu cầu dữ liệu mới xuất hiện có thể dẫn tới migration.

### Các bước chuyển đổi có kiểm soát

1. **Xác định lý do:** hiệu năng, chi phí, OS hết hỗ trợ, security, portability hoặc toil vận hành.
2. **Đo trạng thái trước:** latency/throughput, queue lag, RTO/RPO, resource usage, failure rate và TCO.
3. **Đánh giá khác biệt runtime:** filesystem, process signals, env/config, identity, network, health, scheduler và telemetry.
4. **Tách state khi cần:** chuyển file local, database, session, caches sang dịch vụ/volume có hợp đồng bền vững.
5. **Xây artifact và IaC mới:** pin digest/version, scan, test startup/shutdown và policy.
6. **Chạy contract tests:** API consumer, message delivery, scheduled run, dữ liệu và idempotency.
7. **Canary hoặc song song có kiểm soát:** tránh double writes/duplicate message side effects; quyết định traffic hoặc ownership của consumer group.
8. **Cutover và quan sát:** xác minh route, queue binding, run schedule, provider IDs và dữ liệu mới.
9. **Rollback/roll-forward:** có kế hoạch cho code, state và downstream; không giả định dữ liệu tự đảo ngược.
10. **Dọn tài nguyên cũ:** chỉ sau khi kiểm tra ownership, retention, dependency và phê duyệt.

### Tình huống có trạng thái cần chú ý

| Di chuyển | Nguy cơ | Biện pháp |
| --- | --- | --- |
| VM API → managed container | File/session local bị mất | Externalize state và kiểm tra session behavior |
| Container worker → managed event runtime | Ack/retry/concurrency khác nhau | Contract test, idempotency, bounded retries |
| VM cron → managed scheduler | Timezone, missed runs, overlapping trigger | Logical period key, rehearsal và backfill |
| Self-managed DB → managed DB | Schema, replication cutover, downtime | Backup/restore test, CDC/migration plan và cutover có rollback |
| Kubernetes service → VM | Health/routing/scaling khác | New deployment/HA/patch policy và runbooks |

Với database hoặc job xử lý side effects, rollback không chỉ là đổi image cũ. Cần tránh split-brain, double consumption, dữ liệu thất lạc hoặc duplicate processing. Nếu rủi ro không thể giảm bằng canary, cần maintenance window và phê duyệt phù hợp.

## 22. Kiểm thử và nghiệm thu placement bằng sandbox

Một quyết định “runtime này hỗ trợ Docker image” chưa đủ chứng minh workload thật hoạt động. Đội nền tảng cần các bài kiểm tra **chung cho golden path** và **riêng cho từng runtime**.

### Ma trận nghiệm thu

| Kiểm thử | Container orchestrator | VM | Managed runtime |
| --- | --- | --- | --- |
| Artifact deploy đúng revision | Image digest/manifest và rollout | VM image/app revision | Deployment revision/image mapping |
| Identity và secrets | ServiceAccount/workload identity, secret refs | Agent/IAM/secret manager | Provider identity và secret integration |
| Network | Ingress/egress, DNS, policy | Firewall/SG, route/DNS | Private connector, ingress/egress |
| Health/lifecycle | Readiness, restart, graceful termination | Agent, supervisor, reboot recovery | Health, startup/cold start, platform termination |
| Scale/capacity | Replicas, autoscale, node quotas | Scale group, image boot time | Concurrency/scale limits |
| Failures | Node loss, rollout failure | Guest crash/reboot, disk/full | Provider throttle, quota, invocation timeout |
| Observability | Logs/metrics/traces/alerts | VM agent + app telemetry | Native telemetry + app instrumentation |
| Data durability | PV/managed DB backup & restore | Disk/snapshot/backup | Managed data backup/restore |
| Cost | Idle, peak, network/add-ons | Idle, patching, backup, licenses | Per usage/tiers, warm/egress |
| Policy | Admission/IAM/ruleset | Guest hardening/IAM/network | Provider policy + permissions |

### BDD cho online service

~~~text
Given: orders-api đã khai báo private HTTP workload và profile small
And:   image digest đã được phê duyệt
When:  IDP triển khai vào runtime candidate
Then:  identity và private route đúng scope được cấp
And:   request thử đáp ứng theo contract ở tải đại diện
And:   observed revision trùng artifact đã chọn
When:  một instance bị dừng hoặc rollout phiên bản mới
Then:  khả năng nhận traffic và shutdown được quan sát theo SLO thử nghiệm
~~~

### BDD cho worker

~~~text
Given: payment-events-worker nhận một sự kiện có business key K
When:  worker commit side effect rồi bị restart trước Ack
Then:  runtime/broker có thể redeliver theo contract đã xác minh
And:   handler không tạo side effect trùng đối với K
When:  backlog tăng dưới giới hạn downstream
Then:  scaling và retry/DLQ behavior phù hợp profile đã duyệt
~~~

### BDD cho scheduled job

~~~text
Given: daily-reconciliation có lịch 02:00 UTC mỗi ngày
And:   business period được xác định bằng logical run key
When:  scheduler khởi động run và thử trigger lặp
Then:  không có duplicate business result
And:   trạng thái, duration và deadline được ghi nhận
And:   run quá hạn hoặc bị bỏ được cảnh báo theo contract
~~~

POC nên dùng môi trường sandbox, danh tính ít quyền, test data đã làm sạch và quota rõ. Không tự làm fault injection có tác dụng phá hủy trên production. **Kết quả phải được gắn với phiên bản profile/capability**, vì một provider thay đổi giới hạn hoặc nền tảng nâng version có thể làm giả định cũ không còn đúng.

## 23. Tình huống tổng hợp: kiến trúc Checkout trên một IDP

**Bối cảnh minh họa:** doanh nghiệp muốn vận hành API đặt hàng, xử lý event thanh toán, job đối soát, ứng dụng báo cáo legacy và các thành phần dữ liệu dùng chung. Một nhóm đã có container orchestrator; tổ chức cũng phê duyệt một số managed services và hỗ trợ VM.

### Khuyến nghị sơ bộ có điều kiện

| Workload | Ràng buộc được giả định cho ví dụ | Shortlist | Phương án thử đầu tiên và lý do |
| --- | --- | --- | --- |
| `orders-api` | Stateless HTTP, private, deploy thường xuyên | Managed container; Kubernetes | **Managed container** nếu private network, startup latency và SLO đạt để giảm overhead |
| `payment-events-worker` | Consumer dài hạn, queue lag scaling, drain | Kubernetes worker; managed worker | **Kubernetes worker** nếu consumer group/long-lived session thuận tiện và cluster đã hỗ trợ |
| `daily-reconciliation` | Batch theo lịch, run độc lập, có deadline | Managed job; Kubernetes CronJob | **Managed job** nếu duration/quota/network/period semantics đạt |
| `legacy-reporting` | Native library và OS version cố định | VM; runtime container đặc thù | **VM chuẩn được harden** nếu managed/container profile không hỗ trợ |
| Orders database | Dữ liệu giao dịch, backup và restore bắt buộc | Managed relational DB; self-managed DB | **Managed DB** khi residency, RTO/RPO, connectivity và chi phí hợp lệ |
| Payment queue | Delivery semantics, DLQ, retention, replay | Managed queue; self-managed broker | **Managed queue** khi semantics và access policy phù hợp |

**Đây không phải một danh sách “best practice” tuyệt đối.** Các ràng buộc trong bảng là giả định để luyện phương pháp; cần xác minh capability, tải và chính sách thực của môi trường trước khi phê duyệt hoặc cấp tài nguyên.

### Từng bước ra quyết định

**Bước 1 — Ghi workload profile.** Đội Checkout mô tả service behavior, state, network và yêu cầu latency/lag/deadline. Đội Finance xác nhận period, dữ liệu và quyền đối soát. Application owner không cần chọn tên cloud service ngay.

**Bước 2 — Hard constraint screening.** IDP kiểm tra owner, region, classification, runtime/OS capability, private connectivity, approval và quotas. Nếu managed job không hỗ trợ thời lượng yêu cầu, loại phương án này mà không dùng điểm “dễ sử dụng” để bù.

**Bước 3 — So sánh trade-off.** Giữa managed containers và Kubernetes cho API, ước lượng cold start, rollout, cost, network và công sức platform. Với worker, đo queue lag, rebalance, drain và concurrency. Với job, đo thời gian chờ, deadline và duplicate trigger.

**Bước 4 — POC.** Build artifact đã pin, triển khai sandbox, chạy smoke/contract tests, fault injection và cost observation. Lưu bằng chứng vào decision record với version của runtime profile.

**Bước 5 — Publish golden path.** Portal hiển thị runtime đã duyệt, profile và các điều kiện rõ. Khi user bấm Create/Deploy, API kiểm tra quyền và trả operation ID, resource IDs, links thật.

**Bước 6 — Bàn giao và quan sát.** Catalog phản ánh owner, placement, artifact revision và dashboard. Với API theo dõi request SLI; worker theo dõi lag/DLQ; job theo dõi last successful logical period. VM có patch/backup trạng thái và runbook.

**Bước 7 — Xem lại định kỳ.** Nếu traffic API tăng, managed service lộ giới hạn hoặc VM hết hỗ trợ OS, đội sở hữu cùng platform mở decision record mới và đánh giá migration, không đổi runtime âm thầm.

## 24. Những phản mẫu nên tránh

| Phản mẫu | Tại sao có hại | Thay bằng |
| --- | --- | --- |
| “Mọi thứ phải lên Kubernetes” | Bỏ qua feature fit, toil và managed options | Phân loại workload + constraints |
| “Dùng managed luôn rẻ/an toàn hơn” | Chi phí/feature/tuân thủ và customer configuration vẫn quan trọng | TCO, capability, threat model, POC |
| “VM là cách nhanh nhất, cứ SSH sửa” | Drift, secret, thiếu reproducibility và patch control | Golden image, IaC, agent, audit |
| “Container = VM, chọn cái nào cũng vậy” | Khác boundary và OS control | Xác định isolation và trách nhiệm |
| “Tự chạy database trong app pod” | Dữ liệu không có durability/restore contract | Data service riêng, backup/RTO/RPO |
| “Provider có SLA nên app đạt SLO” | App/dependencies vẫn có thể lỗi | SLI/SLO nhiều tầng, test end-to-end |
| “Function phù hợp mọi task” | Duration, cold start và delivery constraints | Chọn theo workload behavior |
| “Autoscale vô hạn sẽ xử lý queue lag” | Có thể phá downstream và chi phí | Limit concurrency + backpressure |
| “Đã render manifest là deployed” | Desired và observed state có thể khác | Readback, smoke, readiness |
| “Chỉ lưu runtimeType trong catalog” | Không có owner/revision/profile/evidence | Versioned placement decision + links |
| “Chọn rẻ nhất theo CPU giờ” | Bỏ ops, network, data, backup, risk | TCO theo idle/typical/peak |
| “Khóa provider bằng cách tránh managed” | Tốn ops, chưa chắc giảm migration cost | Đánh giá portability có mục tiêu |
| “Nâng template là nâng tất cả VM/app cũ” | Snapshot/repo/runtime có vòng đời riêng | Inventory và migration riêng |
| “Không có đường ngoại lệ” | Developer đi vòng ngoài IDP, mất policy và audit | Exception process rõ, có expiry/review |

## 25. Checklist thiết kế golden path và bản ghi quyết định

### Trước khi chọn runtime

- [ ] Workload đã được phân loại: online, worker, scheduled/batch, stateful, legacy hoặc specialized.
- [ ] Đã xác định owner, environment, data classification, residency, network và phần state cần bền vững.
- [ ] Các hard constraints được kiểm tra trước khi xếp hạng lựa chọn.
- [ ] Capability registry ghi các managed/orchestrator/VM profiles thực sự được tổ chức hỗ trợ và version của chúng.
- [ ] Đã tách quyết định chạy ứng dụng với quyết định DB/queue/cache/object store.
- [ ] Có yêu cầu SLO, RTO/RPO hoặc trạng thái “chưa xác minh” rõ ràng, không tự bịa số liệu.

### Khi đánh giá và triển khai

- [ ] Có shortlist kèm lý do, đánh đổi về cost, operational effort, portability và security.
- [ ] Chi phí được ước lượng với giả định idle/typical/peak, network và dữ liệu.
- [ ] POC hoặc kiểm thử tương thích theo tải thật có kết quả lưu được.
- [ ] Self-service API kiểm tra owner, quyền, profile, quota và policy ở backend.
- [ ] Provisioning dùng credential giới hạn, image/VM refs được duyệt và IaC/GitOps theo chuẩn.
- [ ] Output trả resource IDs/observed state từ provider, không bịa link từ tên.
- [ ] Service catalog có owner, placement profile, artifact revision, monitoring và support route.
- [ ] Có tiêu chí test riêng cho API, worker, job, VM và data service.
- [ ] Có quy trình rollback, data migration và decommission theo ranh giới trách nhiệm.
- [ ] Trường hợp ngoài golden path có review, compensating controls và lịch tái đánh giá.

### Câu hỏi tự luyện

1. Một HTTP API chạy ít traffic và yêu cầu private networking: bạn cần xác minh điều gì trước khi chọn managed container?
2. Worker cần giữ kết nối broker nhiều giờ, xử lý message có thể lặp: vì sao function invocation ngắn có thể không phù hợp?
3. Ứng dụng legacy chạy trên VM có thể coi là “đã hoàn thành platform engineering” sau khi cấp máy không? Còn thiếu hợp đồng gì?
4. Một managed database có backup định kỳ: để chứng minh RTO/RPO của hệ thống cần kiểm tra những gì?
5. API sinh từ template mới nhưng production vẫn chạy digest cũ: catalog nên hiển thị trạng thái ra sao?
6. Khi container orchestrator và managed runtime đều đủ điều kiện, những tiêu chí nào đáng đưa vào so sánh TCO và DX?
7. Một worker được autoscale mạnh khiến database quá tải: đó là lỗi của capacity control, business logic hay cả hai?
8. Khi region được phép không có dịch vụ managed được đề xuất, vì sao không thể cho nó thắng bằng điểm chi phí?

**Kết luận:** ánh xạ nhu cầu ứng dụng với container, máy ảo hoặc dịch vụ được quản lý là một **quyết định thiết kế hợp đồng và phân chia trách nhiệm**, không phải thao tác chọn nhãn công nghệ. IDP nên bắt đầu từ workload profile, loại những lựa chọn vi phạm policy, kiểm chứng hiệu năng và chi phí, rồi cung cấp một golden path có thể tự phục vụ, quan sát và hỗ trợ. Container giúp chuẩn hóa đóng gói và orchestration, VM hữu ích khi cần kiểm soát OS hoặc hỗ trợ legacy, còn managed services giảm một phần gánh nặng vận hành khi capability phù hợp. Điều quan trọng nhất là developer hiểu **vì sao runtime được chọn, điều gì được bảo đảm và ai chịu trách nhiệm khi thực tế khác mong đợi**.
