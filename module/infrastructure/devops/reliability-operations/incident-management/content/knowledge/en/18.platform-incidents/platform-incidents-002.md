# Phân biệt lỗi ứng dụng với lỗi mạng, lưu trữ và lớp điều phối

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích bốn nhóm nguyên nhân thường bị nhầm lẫn khi dịch vụ có lỗi: **ứng dụng (application)**, **mạng (network)**, **lưu trữ (storage/data path)** và **lớp điều phối (orchestration/control plane)**; nhận biết chúng có thể tác động lẫn nhau.
- Phân biệt **triệu chứng quan sát**, **nguyên nhân gần**, **nguyên nhân hệ thống** và **giả thuyết chưa được xác minh**.
- Truy vết đường đi của request từ người dùng đến DNS, load balancer, ingress, service, pod/VM, dependency và dữ liệu để chọn **phép kiểm tra phân biệt giả thuyết**.
- Đọc đúng các tín hiệu như HTTP 5xx, timeout, DNS failure, TCP reset, TLS error, `CrashLoopBackOff`, `Pending`, `NotReady`, mount error, I/O latency và control-plane timeout.
- Tổ chức triage an toàn với **Incident Command**, service owner, Platform/SRE, Network, Storage/Database và nhóm phụ thuộc; giữ một nguồn thông tin và quyết định có trách nhiệm.
- Thực hiện những kiểm tra **chủ yếu chỉ đọc** bằng dashboard, tracing, Kubernetes và Linux; tránh xóa pod/node/PVC, restart hàng loạt hoặc thay routing khi chưa có bằng chứng và guardrail.
- Chọn phương án giảm thiểu đúng tầng, xác minh hiệu quả bằng **SLI, hành trình người dùng, tính đúng của dữ liệu, backlog và năng lực dự phòng**.
- Viết runbook, sơ đồ quyết định, diễn tập và postmortem không đổ lỗi nhằm giảm thời gian chẩn đoán sai và phòng ngừa lặp sự cố.

Bài học thuộc chương **Sự cố nền tảng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module hướng tới năng lực quản lý sự cố từ **phát hiện, phân cấp mức độ ảnh hưởng và Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục**, đồng thời học **truyền thông trong khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập**. Trong một incident, việc phân biệt lỗi giữa các tầng không nhằm tranh luận “đội nào có lỗi”, mà giúp **chọn đúng hành động giảm tác động và tránh làm hỏng những thành phần đang khỏe**.

> **Nguyên tắc:** HTTP 503 không mặc nhiên là bug ứng dụng; node `NotReady` không mặc nhiên là máy chết; PVC `Bound` không chứng minh I/O hoạt động; và `Pod Running` không đồng nghĩa người dùng giao dịch được. Luôn hỏi: **tín hiệu đo ở đâu, thể hiện điều gì, không thể hiện điều gì, và phép kiểm tra kế tiếp nào có khả năng phân biệt các giả thuyết?**

## 1. Bốn nhóm lỗi và ranh giới trách nhiệm kỹ thuật

Một dịch vụ có thể trả cùng triệu chứng “request timeout” vì nhiều nguyên nhân. Vì vậy, tên nhóm lỗi là **mô hình phân tích**, không phải kết luận về đội chịu trách nhiệm.

| Nhóm | Đối tượng thường liên quan | Dấu hiệu gợi ý | Điều không được suy ra |
| --- | --- | --- | --- |
| **Ứng dụng** | Code, config, runtime, dependency client, thread/goroutine, connection pool | Exception, crash, deploy mới, saturation nội bộ, route sai | Có stack trace không chứng minh bug ứng dụng là nguyên nhân gốc |
| **Mạng** | DNS, route, firewall, CNI, service mesh, TCP, TLS, LB, NAT, kết nối giữa zone | DNS lookup failure, packet loss, connect timeout, handshake error | Network timeout không luôn là lỗi hạ tầng mạng; backend quá tải cũng gây timeout |
| **Lưu trữ / dữ liệu** | Block/file/object storage, filesystem, database disk, volume, replication | I/O timeout, read-only filesystem, mount/attach failure, latency ghi tăng | `PVC Bound` hoặc database process running không chứng minh dữ liệu ghi đúng |
| **Điều phối** | Kubernetes scheduler/controllers, node agent, autoscaler, deployment, service discovery/controller, cloud API | Pod `Pending`, replica không đủ, rollout kẹt, scheduler không đặt workload | `kubectl` timeout không đồng nghĩa mọi ứng dụng đang ngừng phục vụ |

Có hai trục khác cần xét **song song**:

- **Data plane:** đường thực tế xử lý request/đọc ghi dữ liệu của người dùng.
- **Control plane:** đường cấu hình, quan sát, điều phối, quản lý lịch triển khai hoặc tạo tài nguyên.

Sự cố control plane có thể làm đội không scale/rollback được trong khi workload hiện tại vẫn phục vụ. Ngược lại, control plane xanh không bảo đảm data plane khỏe.

### 1.1. Ranh giới không cứng

Ví dụ:

- Deploy ứng dụng mới có cấu hình sai địa chỉ database → DNS/TCP báo lỗi, nhưng thay đổi kích hoạt nằm ở **config ứng dụng**.
- CNI không cấp được network cho pod → pod không phục vụ và rollout kẹt, vừa có triệu chứng **điều phối**, vừa có lỗi **network**.
- Lưu trữ chậm khiến database query kéo dài → ứng dụng hết connection pool, HTTP 503, auto-scaler tăng pod nhưng không giúp.
- Mất API server → scheduler không lập lịch được pod mới; data plane cũ vẫn chạy cho đến khi thiếu capacity.
- Một lỗi chung của IAM/KMS → nhiều dịch vụ không đọc secret hoặc giải mã volume; không thuộc duy nhất một trong bốn nhóm.

**Hãy tách “tầng phát triệu chứng” khỏi “tầng chứa điều kiện kích hoạt”**. Incident có thể mang nhiều nhãn kỹ thuật và nhiều workstream, nhưng chỉ cần một timeline/Incident Command thống nhất.

## 2. Từ người dùng tới dữ liệu: vẽ đường đi request

Một request tới Payment API có thể đi qua nhiều thành phần. Không kiểm tra theo thứ tự sẽ khiến việc “restart pod” trở thành phản xạ thay vì chẩn đoán.

~~~mermaid
flowchart LR
    U["Client / Synthetic"] --> D["DNS"]
    D --> E["Edge / LB / Ingress"]
    E --> S["Service discovery / route"]
    S --> P["Pod / VM ứng dụng"]
    P --> M["Service mesh / mạng nội bộ"]
    M --> DB["Database / Queue / Storage"]
    P --> V["External provider"]
    C["Scheduler / Controller / Cloud API"] -. "Tạo, đặt và cấu hình workload" .-> P
    C -. "Cập nhật endpoint và tài nguyên" .-> S
~~~

### 2.1. Phân biệt đoạn request bằng phép đo

| Chặng | Câu hỏi nên hỏi | Quan sát phù hợp |
| --- | --- | --- |
| **Client → DNS** | Tên phân giải đúng IP/record tại vantage point nào? | DNS query, TTL/cache, resolver logs |
| **DNS → LB** | Có kết nối TCP/TLS được? LB có listener và certificate hợp lệ? | TCP connect time, TLS handshake, LB connection metrics |
| **LB → target** | Health check và routing đang chọn backend nào? | Healthy targets, endpoint list, LB 502/503/504 |
| **Service → pod/VM** | Có endpoint ready, pod đúng port/protocol, network policy cho phép? | EndpointSlice, readiness, route, CNI |
| **Ứng dụng** | Request vào process chưa? Route/middleware/auth/config có lỗi? | Trace, request logs, exception, app latency |
| **Ứng dụng → dependency** | Connect/pool/timeout/TLS tới DB, queue, vendor ra sao? | Dependency spans, errors, conn pool, DB metrics |
| **Dữ liệu** | Đọc/ghi có thành công và đúng nghiệp vụ? | Storage I/O, transaction test, replication, backlog |
| **Điều phối** | Replica, rollout, node placement và scaling có đúng? | Deployment conditions, scheduler events, node/volume state |

Một cách triage tốt là xác định **request đã đi được đến chặng nào**, rồi kiểm tra đầu tiên chặng bị đứt. Không thể rút ra điều đó từ một dashboard CPU tổng hợp.

### 2.2. Bốn câu hỏi về vị trí quan sát

1. **Ai đo?** Client ngoài hệ thống, LB, sidecar, ứng dụng, database hay control plane?
2. **Đo từ đâu?** Region, AZ, node, namespace, VPC, thiết bị người dùng?
3. **Đo gì?** Kết nối, giao thức, request thành công, dữ liệu được commit hay khả năng điều khiển?
4. **Ở thời điểm nào?** Timestamp có timezone, cửa sổ quan sát, trước/sau deployment hoặc failover?

Hai phép kiểm tra `curl` từ hai nơi có thể cho kết quả khác nhau **và cả hai đều đúng trong phạm vi của chúng**.

## 3. Triệu chứng, nguyên nhân gần và nguyên nhân hệ thống

Không nên nhầm ba cấp:

- **Triệu chứng:** “Payment API 5xx tăng”.
- **Nguyên nhân gần được xác minh:** “App request thất bại vì kết nối DB timeout”.
- **Điều kiện hệ thống gây ra:** ví dụ “route đến DB qua AZ B bị lỗi sau thay đổi network” hoặc “DB quá tải do query mới”; phải kiểm tra bằng bằng chứng.

### 3.1. Bảng “cùng triệu chứng, nhiều giả thuyết”

| Triệu chứng | Ứng dụng | Mạng | Lưu trữ/dữ liệu | Điều phối |
| --- | --- | --- | --- | --- |
| **HTTP 503** | App tự trả do quá tải/pool hết | LB không đến được backend | DB không ghi được làm app fail fast | Service không có endpoint ready sau rollout |
| **HTTP 504 / timeout** | Handler treo hoặc downstream call kéo dài | Packet loss, route, proxy timeout | I/O hoặc DB query chậm | Pod thiếu capacity, autoscaler không scale |
| **Connection refused** | Process không listen port đúng | Port đích có TCP RST, chính sách proxy hoặc target sai | Thường gián tiếp | Service target tới pod cũ/port sai |
| **DNS resolution error** | App dùng hostname sai | DNS resolver, CoreDNS, upstream lỗi | Không trực tiếp, trừ phụ thuộc DNS dùng chung | Cấu hình DNS pod/service/controller không đúng |
| **Pod restart** | Crash, OOM, probe cấu hình không phù hợp | Probe không tới được endpoint | Startup chờ volume/DB; filesystem read-only | Node eviction/rollout hoặc kubelet quyết định restart |
| **Pod Pending** | Resource requests quá cao trong manifest | CNI chỉ thường bộc lộ ở giai đoạn tạo sandbox sau schedule | PVC unbound/topology | Thiếu node, taint, affinity, quota hoặc scheduler lỗi |
| **Giao dịch chậm** | Query/code không hiệu quả | RTT tăng, packet retransmit | DB/volume IOPS bão hòa | Placement lệch zone, replica thiếu |
| **Node NotReady** | Không phải bằng chứng lỗi code ứng dụng | Node không liên lạc API | Disk pressure/I/O treo | Kubelet, node controller, API path lỗi |

Bảng là **gợi ý hình thành giả thuyết**, không phải thuật toán quyết định nguyên nhân. Một lỗi có thể tạo nhiều hàng triệu chứng.

### 3.2. Phân biệt tương quan và nhân quả

“5xx bắt đầu sau deploy” là một tương quan đáng xem; chưa chứng minh deploy gây lỗi. Có thể đúng lúc đó provider DNS lỗi. Ngược lại, “tất cả pod lỗi đều ở AZ B” gợi ý failure domain, nhưng vẫn cần kiểm tra cấu hình ứng dụng riêng ở AZ B.

Hãy thu:

- **Timeline sự kiện**: alert bắt đầu, deployment/change, route, node/VM/storage events.
- **Cohort so sánh**: phiên bản cũ/mới, AZ A/B, pod khỏe/lỗi, request path.
- **Sự khác biệt duy nhất** mà phép kiểm tra có thể cô lập.
- **Bằng chứng phản bác**: có pod cùng phiên bản ở zone khỏe không? Có request cùng route không lỗi không?

Đưa vào incident log cả **giả thuyết bị bác bỏ** để responder sau không lặp lại các phép thử nguy hiểm.

## 4. Phân cấp tác động và tổ chức Incident Command

Triage tầng lỗi không thay thế câu hỏi đầu tiên: **người dùng và dữ liệu đang bị ảnh hưởng ra sao?**

### 4.1. Dữ liệu xác định severity

- Hành trình người dùng nào lỗi: đăng nhập, đặt hàng, thanh toán, tra cứu?
- Tỷ lệ thành công, latency, khối lượng request hợp lệ theo region/customer segment?
- Có nguy cơ **mất, trùng, sai hoặc chậm dữ liệu**?
- Một dependency trọng yếu bị hỏng có gây lỗi dây chuyền không?
- Đang có workaround, lượng capacity dự phòng và thời điểm có thể cạn?
- Lỗi ảnh hưởng production hay chỉ staging/test?
- Có tác động về bảo mật, quyền truy cập hoặc nghĩa vụ truyền thông không?

Một `Pod Pending` trong môi trường test có thể chỉ là ticket. Một lỗi mạng khiến giao dịch thanh toán thất bại trên nhiều region có thể là Sev1 theo **severity policy của tổ chức**.

### 4.2. Vai trò khi sự cố vượt nhiều tầng

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident Commander (IC)** | Điều phối theo impact, phân vai, thống nhất nguồn sự thật, quyết định theo policy và nhịp cập nhật |
| **Service/technical lead** | Chịu trách nhiệm tác động end-to-end của dịch vụ, tổng hợp giả thuyết và phương án giảm thiểu |
| **Application owner** | Code/config/rollout, app logs, trace, runtime, retry/connection pool |
| **Network SME** | DNS, route, TCP/TLS, CNI, ingress/LB, firewall, mesh |
| **Storage/DB SME** | I/O, volume, quorum, replication, correctness, recovery và fencing |
| **Platform/orchestration SME** | Kubernetes control plane, node, scheduler, controllers, autoscaler, rollout |
| **Communications lead** | Cập nhật stakeholder/khách hàng dựa trên dữ liệu đã xác minh |
| **Scribe** | Timeline, thử nghiệm, quyết định, operator, kết quả, open work |
| **Provider liaison** | Support ticket, phạm vi hạ tầng nhà cung cấp, mốc cập nhật |
| **Authority approver** | Quyết định rủi ro dữ liệu, chi phí/nguồn lực hoặc DR vượt quyền vận hành |

**Không cần biết nguyên nhân cuối cùng mới gọi IC** nếu tác động đáng kể. Ngược lại, IC không mặc nhiên có quyền thao tác DB, ép quorum hoặc phê duyệt chấp nhận mất dữ liệu.

### 4.3. Escalation theo loại

- **No-ACK:** responder được page không xác nhận → backup/tuyến cuối theo đồng hồ paging.
- **Functional:** thiếu chuyên môn hoặc quyền → Network, Storage, Platform, Security, vendor SME.
- **Management/authority:** cần nguồn lực, ưu tiên hoặc quyết định đánh đổi vượt quyền.
- **Incident Command:** điều phối đồng thời nhiều workstream, không phải tuyến “đổ lỗi” cho đội nào.

## 5. Quy trình triage theo pha, tránh “restart trước, hỏi sau”

| Pha | Hành động | Kết quả tối thiểu |
| --- | --- | --- |
| **A. ACK và impact** | Xác nhận người nhận, đo SLI/user journey và dữ liệu | Incident ID, severity tạm, phạm vi |
| **B. Xác định đường gãy** | Vẽ request path, xem điểm đo client/LB/app/dependency | Danh sách chặng lỗi và nguồn bằng chứng |
| **C. So sánh cohort** | Theo AZ, version, node, pod, namespace, tenant, endpoint | Mẫu lỗi có thể phân biệt giả thuyết |
| **D. Phân tầng** | App, network, storage, orchestration, shared services | Giả thuyết ưu tiên và điều chưa biết |
| **E. Kiểm tra rủi ro** | Writer/quorum, volume, route, capacity, rollback, quyền | Điều không được làm và operator hợp lệ |
| **F. Thử nhỏ có kiểm soát** | Phép đo chỉ đọc, canary/mitigation được duyệt | Dữ kiện hỗ trợ hoặc bác bỏ |
| **G. Giảm thiểu** | Chọn tác động lớn nhất có thể giảm với rủi ro thấp | Change log, SLI trước/sau |
| **H. Xác minh phục hồi** | Giao dịch thật, backlog/data, network, capacity, control plane | Mitigated/recovered và việc còn mở |

### 5.1. Câu hỏi triage đầu tiên

1. **Người dùng đang thấy gì, không phải dashboard nền tảng nói gì?**
2. **Từ đâu vào đâu thất bại?** Có khác nhau giữa client ngoài, node nội bộ và pod không?
3. **Điều gì thay đổi ngay trước đó?** Version, config, network policy, storage migration, node placement?
4. **Một lỗi hay nhiều lỗi đồng thời?** Có dấu hiệu chung về AZ, pool, DNS, IAM, LB hoặc database?
5. **Biện pháp nào giảm tác động mà không phá dữ liệu hoặc làm mất capacity?**

### 5.2. Thứ tự xử lý không phải lúc nào cũng tuyến tính

Khi Sev1 đang tác động mạnh, đội có thể **song song**:

- Service owner đo tác động người dùng.
- Network/Platform xác minh đường kết nối và endpoints.
- Data team bảo vệ writer/quorum/transaction correctness.
- IC chuẩn bị phương án giảm thiểu và truyền thông.

Không phải chờ hoàn tất mọi kiểm tra mới giảm tác động; nhưng **mỗi thay đổi trạng thái phải có operator, guardrail, điều kiện dừng và quyền rõ**.

## 6. Chẩn đoán lỗi ứng dụng: code, config và runtime

Lỗi ứng dụng thường được gợi ý khi **request đã đến đúng process**, rồi thất bại ở logic, config, runtime hoặc cách gọi dependency.

### 6.1. Dấu hiệu ưu tiên

- Lỗi tập trung ở **một version/rollout** dù mạng/zone như nhau.
- Stack trace hoặc error type chỉ rõ nhánh code; request/trace đi vào handler.
- Endpoint mới lỗi trong khi endpoint cũ ổn, với dependency chung.
- Memory leak, deadlock, thread/goroutine pool bão hòa, queue nội bộ đầy.
- Connection pool không được giải phóng, timeout client đặt sai, retry gây amplification.
- Feature flag, secret/config, schema/migration và backward compatibility.
- Health endpoint đáp ứng nhưng **business endpoint** không thành công.
- Lỗi phát sinh khi downstream khỏe nhưng app xử lý response sai.

### 6.2. Phân biệt lỗi logic và lỗi dependency

Ví dụ Payment API trả 500 và logs có `database timeout`:

- **Ứng dụng** có thể mở quá nhiều connection hoặc tạo query không hiệu quả.
- **Mạng** tới DB có thể mất gói hoặc route sai.
- **DB/storage** có thể chậm I/O, hết connection, thiếu quorum.
- **Orchestration** có thể tạo quá nhiều pod làm pool DB bão hòa.

Do đó logs chỉ cho biết **điểm phát hiện lỗi**, không chứng minh tầng gây lỗi. Kiểm tra **DB-side metrics, network, thay đổi scale và query spans**.

### 6.3. Phân tích version/cohort

| So sánh | Gợi ý khi chỉ một cohort lỗi | Phép xác minh tiếp |
| --- | --- | --- |
| Version mới vs cũ cùng zone | Code/config/flag tương ứng version | Logs, traces, deployment diff, canary |
| Cùng version ở AZ A vs B | Zone/network/storage/dependency theo AZ | Network/volume/LB health theo AZ |
| Endpoint thanh toán vs endpoint read-only | Write path, transaction, database hoặc logic cụ thể | Trace, DB query, data integrity |
| Cùng request qua edge vs gọi nội bộ | Ingress/LB/TLS/network policy hoặc auth khác | So sánh đường đi và headers được phép |
| Một tenant vs nhiều tenant | Dữ liệu/cấu hình/limit theo tenant hoặc sharding | Segment SLI, shard/DB metrics theo quyền |

**Không phục hồi bằng rollback ứng dụng chỉ vì “vừa deploy”** nếu có bằng chứng lỗi network/storage độc lập. Tuy nhiên rollback canary có kiểm soát có thể là phép giảm thiểu hữu ích nếu thay đổi ứng dụng là giả thuyết mạnh, có người duyệt và dữ liệu tương thích.

### 6.4. Runtime symptom có thể là hậu quả

`OOMKilled` có thể do memory leak nhưng cũng có thể do lượng request tăng đột biến khi một AZ chết. `CrashLoopBackOff` có thể do app startup crash, thiếu config, không kết nối DB hoặc volume không mount. Đừng tự xếp mọi restart vào nhóm “bug code”.

## 7. Chẩn đoán lỗi mạng: DNS, TCP, TLS, proxy và load balancer

**Mạng** bao gồm nhiều tầng; một lỗi `connection timeout` phải được chia nhỏ.

### 7.1. Chuỗi kiểm tra kết nối

| Tầng | Quan sát | Giả thuyết cần tách |
| --- | --- | --- |
| **DNS** | Tra hostname → bản ghi | Tên sai, resolver lỗi, TTL/cache, split-horizon DNS |
| **Định tuyến IP** | Có route tới đích, source/destination đúng | VPC/subnet/route table/overlay, network partition |
| **TCP connect** | SYN có phản hồi hay timeout/refused | Firewall, listener, target chưa chạy, packet loss |
| **TLS handshake** | Certificate, SNI, trust chain, phiên bản/protocol | Certificate expired, hostname mismatch, mesh cert, TLS policy |
| **HTTP/gRPC** | Status code, headers, latency, retry | Ingress/LB/app route, auth, request-size, timeout |
| **Backend endpoint** | LB/Service chọn target nào | Endpoint thiếu, health probe, port, selector |
| **East-west traffic** | Pod→pod, app→DB, service mesh | CNI/network policy, mTLS, DNS, proxy sidecar |
| **Cross-zone/external** | AZ-to-AZ và vendor egress | NAT, firewall, DNS resolver, provider network |

### 7.2. Timeout và refused khác nhau

- **Connect timeout:** client không thiết lập được kết nối trong thời gian cho phép; có thể do packet loss, route/firewall, backend bão hòa hoặc đích không phản hồi.
- **Connection refused:** thường có tín hiệu từ chối ở tầng TCP, chẳng hạn không có listener ở địa chỉ/port, hoặc thành phần trung gian chủ động reject; không chứng minh “mạng tốt toàn bộ”.
- **TLS handshake failure:** TCP có thể thành công nhưng xác thực/chính sách giao thức sai.
- **Read timeout:** TCP đã kết nối, server/proxy/dependency không trả dữ liệu kịp; nguyên nhân có thể ở app, DB/storage hoặc mạng.
- **HTTP 502/503/504:** phải xem **thành phần nào phát mã**. Gateway 503 vì không có healthy backend khác với ứng dụng tự trả 503 vì quá tải.

### 7.3. DNS không chỉ là một lệnh `nslookup`

Kết quả DNS có thể khác nhau theo:

- Resolver hệ điều hành vs resolver của pod.
- Search domain và `ndots` trong Kubernetes.
- Cache của ứng dụng, JVM, proxy hoặc node.
- Split-horizon DNS giữa mạng nội bộ/ngoài.
- TTL của record và tình trạng failover.
- IPv4/IPv6 ưu tiên, NAT và route đến địa chỉ đã phân giải.
- Vị trí truy vấn: zone A khỏe, zone B lỗi, mạng của người dùng bên ngoài.

Một truy vấn thành công từ máy vận hành **không chứng minh pod lỗi có thể resolve**. So sánh cùng hostname từ **nhiều vantage point được phép**.

### 7.4. Mạng dịch vụ và Service Mesh

Với Kubernetes, một request có thể đi qua `Service`, `EndpointSlice`, kube-proxy hoặc implementation eBPF, CNI và proxy sidecar. Triệu chứng có thể đến từ:

- Service selector không chọn pod tương ứng.
- Pod chưa Ready nên không xuất hiện trong endpoint đủ điều kiện.
- Port/`targetPort` sai giữa Service và container.
- NetworkPolicy deny traffic mới sau rollout.
- Sidecar không kết nối control plane của mesh, mTLS certificate lỗi.
- Ingress/Gateway route hoặc rewrite sai.
- Load balancer target health probe không phản ánh endpoint nghiệp vụ.

Không mặc định mọi cluster dùng kube-proxy hoặc mọi mesh có sidecar; chi tiết phụ thuộc triển khai.

### 7.5. Bằng chứng trước khi sửa network

Ghi rõ **source/destination, protocol, port, AZ/namespace, hostname, timestamp, kết quả DNS, TCP, TLS và HTTP**. Khi sửa firewall, route hoặc mesh policy, cần đánh giá blast radius: thay đổi network toàn cluster có thể gây incident lớn hơn lỗi ban đầu.

## 8. Chẩn đoán lưu trữ và đường dữ liệu

Một hệ thống có CPU thấp vẫn có thể ngừng xử lý vì **đường đọc/ghi dữ liệu chậm hoặc không khả dụng**.

### 8.1. Ba kiểu storage cần phân biệt

| Kiểu | Ví dụ | Failure mode |
| --- | --- | --- |
| **Block storage** | VM disk, PV dạng block | Attach/mount lỗi, disk I/O timeout, độ trễ/IOPS, volume theo AZ |
| **File storage** | NFS/SMB/distributed file systems | Treo I/O, stale handle, network partition, permission, lock |
| **Object storage** | S3-compatible/object API | API latency/5xx, auth/key, bucket policy, endpoint network, consistency theo sản phẩm |
| **Database/queue** | DB engine trên storage, message broker | Quorum, replication, commit lag, WAL/fsync, backlog, transaction semantics |

Database là **dịch vụ dữ liệu ở tầng cao hơn storage**; lỗi của nó có thể đến từ query, resource, network, quorum hoặc disk. Không gom mọi lỗi DB vào lỗi ổ đĩa.

### 8.2. Triệu chứng thường gặp

- Filesystem chuyển sang chế độ **read-only** sau lỗi I/O.
- Process đang chờ `fsync` hoặc disk I/O, request latency tăng đột ngột.
- Pod `ContainerCreating` hoặc `Pending` vì PVC/volume chưa attach/mount.
- Storage class, PV node affinity hoặc CSI controller/driver có vấn đề.
- Database `read-only` do mất quorum/leader hoặc chế độ bảo vệ dữ liệu.
- Replication lag và queue backlog tăng mặc dù HTTP endpoint còn trả thành công.
- Một volume nằm ở AZ không còn khả dụng; pod ở AZ khác không mount được.
- KMS/IAM lỗi khiến volume hoặc object không được giải mã/truy cập dù network kết nối.

### 8.3. `PVC Bound` nghĩa là gì?

`PersistentVolumeClaim Bound` biểu thị PVC đã gắn với một PV theo cơ chế binding. Nó **không chứng minh** volume hiện mount thành công trong pod, không chứng minh database ghi/đọc được, không xác nhận dữ liệu đúng.

Phải kiểm tra thêm:

- Pod events về attach/mount.
- Tình trạng CSI/cloud volume và topology/zone.
- Node đang gắn volume có còn quyền ghi không.
- Filesystem usage, read-only, I/O latency và lỗi kernel.
- DB/queue transaction-level tests.
- Replication/quorum và điểm commit.

### 8.4. Đặc biệt với stateful failover

Nếu node cũ không liên lạc nhưng vẫn có thể đang chạy, **force-delete pod hoặc force-detach volume** có thể tạo hai writer hoặc trạng thái dữ liệu phân kỳ. Cần cơ chế **fencing, consensus/lease, storage access control và runbook của sản phẩm**, với người có thẩm quyền rõ.

Một hệ consensus đa số thường yêu cầu `floor(N/2)+1` voting members có thể giao tiếp để tạo đa số, nhưng **khả năng ghi thực tế còn phụ thuộc leader, replication và thiết kế sản phẩm**. Không tự tăng số member hoặc promote replica chỉ để thấy trạng thái xanh.

### 8.5. Storage timeout và network timeout có thể giống nhau

NFS, object storage và distributed DB **dùng mạng để truyền dữ liệu**. Một mount bị treo có thể do:

- Network tới storage lỗi.
- Storage server quá tải hoặc I/O backend lỗi.
- Client driver, retry/timeout, auth hoặc mount config không đúng.
- Storage quorum không còn hoặc lease bị chặn.

Vì vậy phải so sánh **network path** và **service-side storage metrics**, không tranh luận “đây là lỗi network hay storage” bằng cảm tính. Điều quan trọng là **khôi phục đường dữ liệu an toàn**.

## 9. Chẩn đoán lớp điều phối: Kubernetes và cloud control plane

Lớp điều phối đảm bảo workload được **khai báo, tạo, đặt, cập nhật và theo dõi**, không đảm bảo mỗi request nghiệp vụ đều đúng.

### 9.1. Những thành phần cần phân biệt

| Thành phần | Vai trò | Khi lỗi có thể thấy |
| --- | --- | --- |
| **API server / etcd** | Lưu và cung cấp trạng thái điều khiển Kubernetes | `kubectl` lỗi, controller không cập nhật; data plane cũ có thể vẫn chạy |
| **Scheduler** | Chọn node cho pod chưa được gán | Pod `Pending` vì không tìm được node phù hợp hoặc scheduler có vấn đề |
| **Controller manager** | Reconcile Deployment/ReplicaSet/StatefulSet và tài nguyên khác | Desired vs actual diverge, thay thế pod chậm |
| **Kubelet / container runtime** | Quản lý pod/container trên node | Node `NotReady`, container không khởi động, logs runtime |
| **CNI / networking controller** | Cấp network cho pod và kết nối | Pod sandbox lỗi, pod-to-pod không đi được |
| **CSI / storage controller** | Provision, attach/mount volume | PVC hoặc pod bị kẹt, lỗi volume |
| **Autoscaler** | Tăng/giảm replica hoặc node theo tín hiệu/chính sách | Không scale khi tải tăng; cũng có thể bị quota chặn |
| **Ingress/Gateway controller** | Đồng bộ cấu hình routing của edge | Route hoặc backend không cập nhật dù manifest đã đổi |
| **Cloud management API** | Tạo VM/network/storage và cập nhật hạ tầng | Không scale/replace VM, dù VM hiện hữu còn phục vụ |

### 9.2. Phân biệt trạng thái và nguyên nhân

| Trạng thái | Ý nghĩa gần đúng | Câu hỏi cần hỏi |
| --- | --- | --- |
| `Pending` | Pod chưa hoàn tất giai đoạn được schedule/start | Scheduler event? PVC? quota? image? taint/affinity? |
| `ContainerCreating` | Runtime đang chuẩn bị container/sandbox | CNI, image pull, volume mount, secret/config? |
| `CrashLoopBackOff` | Container liên tục thoát và bị backoff khi khởi động lại | Exit reason, logs trước crash, dependency/config? |
| `ImagePullBackOff` | Không lấy được image sau các lần thử | Registry auth/network/name/tag/policy? |
| `Running` | Pod đã được bind vào node và ít nhất container phù hợp đang chạy | Ready? ứng dụng có phục vụ endpoint nghiệp vụ? |
| `Ready=False` | Pod/Container không đạt readiness theo probe hoặc trạng thái liên quan | Probe đúng? dependency, listen port, app start? |
| `Node NotReady/Unknown` | Control plane không coi node sẵn sàng hoặc không có thông tin mới | Guest/host thực trạng? kubelet/API/network/storage? |
| `Deployment Available` | Đủ minimum available theo điều kiện controller | User-facing success, route và dữ liệu có thật sự khỏe? |

Các chi tiết trạng thái có thể khác theo Kubernetes version, runtime, loại workload và controller. **Đọc event và nguồn telemetry** trước khi quyết định.

### 9.3. Readiness, liveness và startup probe

- **Readiness:** báo container sẵn sàng nhận traffic theo logic cấu hình. Nó không phải giao dịch nghiệp vụ hoàn chỉnh.
- **Liveness:** báo có cần restart container theo probe. Probe cấu hình sai hoặc phụ thuộc ngoài không ổn định có thể tạo vòng restart.
- **Startup:** giúp giai đoạn khởi động dài không bị liveness xử lý quá sớm.

Nếu một dependency chung suy giảm, readiness của tất cả pod cũng có thể đồng loạt fail và làm service **mất toàn bộ endpoints**, dù việc đợi dependency hồi phục an toàn hơn restart hàng loạt. Thiết kế probe phải phù hợp **semantics** của dịch vụ và retry path.

### 9.4. PDB và replica placement

`PodDisruptionBudget` chủ yếu bảo vệ một số thao tác **eviction tự nguyện** qua API, không ngăn node/hypervisor hỏng. Replica count cao nhưng tất cả cùng một node/AZ cũng không tạo khả năng chịu lỗi tương ứng. Cần kiểm tra:

- `topologySpreadConstraints` và affinity/anti-affinity thực tế.
- Autoscaling capacity, resource request/limit, priority, taint/toleration.
- PDB áp dụng cho loại disruption đang xem.
- Readiness và endpoints ở zone còn lại.
- Storage locality với StatefulSet/volume.
- Việc controller có quyền tạo workload mới khi API/etcd/cloud API lỗi.

## 10. Cookbook kiểm tra chủ yếu chỉ đọc

Các lệnh sau dành cho **môi trường được cấp quyền** và phục vụ quan sát. Một số câu lệnh tạo **kết nối thử** hoặc đọc logs có thể xuất hiện trong audit; không chạy tùy tiện vào hệ thống production không được ủy quyền. Các giá trị đặt trong dấu `<...>` chỉ là chỗ điền minh họa.

### 10.1. Xác định đúng cluster và tình trạng workload

~~~bash
# Đọc context đang chọn, tránh quan sát nhầm cluster.
kubectl config current-context

# Tổng quan nodes và zone (nếu cluster có nhãn topology).
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone

# Danh sách deployment/statefulset và tình trạng sẵn sàng.
kubectl get deployments,statefulsets -A -o wide

# Workload trong namespace cần điều tra.
kubectl get pods -n <namespace> -o wide
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp

# Chi tiết điều kiện và sự kiện của pod/node.
kubectl describe pod <pod-name> -n <namespace>
kubectl describe node <node-name>
~~~

**Lưu ý:** `kubectl describe` có thể hiển thị annotation, env/config hoặc thông tin nhạy cảm tùy cách triển khai. Chỉ chia sẻ log và output trong kênh có quyền phù hợp; đừng dán nguyên văn secrets, tokens hoặc dữ liệu khách hàng vào ticket công khai.

### 10.2. Kiểm tra Service, endpoints và route

~~~bash
# Danh sách Service và endpoint của namespace.
kubectl get services -n <namespace> -o wide
kubectl get endpointslices -n <namespace>

# Xem selector, ports và sự kiện liên quan tới Service.
kubectl describe service <service-name> -n <namespace>

# Xem route cấp ingress, nếu môi trường dùng Ingress.
kubectl get ingress -n <namespace>
kubectl describe ingress <ingress-name> -n <namespace>

# Nếu có Gateway API, đối chiếu resources theo quyền/loại đã cài.
kubectl get httproutes -n <namespace>
~~~

`EndpointSlice` phản ánh **thông tin discovery của Kubernetes**, không chứng minh mỗi target có thể xử lý giao dịch đúng. Với Gateway API, `HTTPRoute` chỉ tồn tại nếu CRD/resource được cài; lệnh có thể báo “resource type not found” mà không phải nguyên nhân outage.

### 10.3. Kiểm tra storage và scheduler

~~~bash
# PVC, PV và StorageClass là dữ liệu quản trị.
kubectl get pvc -n <namespace>
kubectl get pv
kubectl get storageclass

# Tình trạng pod và các event liên quan tới scheduling/mount.
kubectl describe pod <pod-name> -n <namespace>

# PDB và node capacity / metrics nếu API tương ứng có sẵn.
kubectl get pdb -n <namespace>
kubectl top nodes
kubectl top pods -n <namespace>
~~~

`kubectl top` phụ thuộc Metrics API; lỗi truy vấn không chứng minh CPU/memory thực tế bằng 0 hoặc cluster không khỏe. Event có thể đã hết hạn giữ; cần kết hợp metrics/logs lịch sử và dữ liệu cloud/provider.

### 10.4. Kiểm tra mạng từ vantage point được phê duyệt

~~~bash
# Từ máy hoặc container được cấp quyền, quan sát DNS.
getent hosts <service-hostname>

# Kiểm tra route, không thực hiện thay đổi cấu hình.
ip route get <destination-ip>

# Quan sát socket TCP hiện hành theo hệ điều hành Linux.
ss -s

# Thử endpoint riêng của dịch vụ bằng GET không làm biến đổi dữ liệu.
# Chỉ dùng endpoint kiểm tra được thiết kế idempotent và đã được duyệt.
curl --max-time 5 -sS -o /dev/null \
  -w 'http=%{http_code} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  https://<service-hostname>/healthz
~~~

Không dùng endpoint tạo thanh toán/đơn hàng để làm synthetic thử nghiệm **nếu chưa có môi trường, dữ liệu và cơ chế idempotency được duyệt**. Không đưa credential/API key vào command line hoặc chia sẻ output chứa dữ liệu nhạy cảm. Lệnh `getent`, `ip` và `ss` không có sẵn trong mọi container/OS; thay bằng công cụ quan sát phù hợp khi cần.

### 10.5. Kiểm tra OS/VM khi có quyền

~~~bash
# Các lệnh quan sát trên Linux, không thay đổi cấu hình.
date -Is
uptime
df -h
free -h
ip -brief address

# Nếu dùng systemd và kubelet, quan sát tình trạng/log tương ứng.
systemctl status kubelet --no-pager
journalctl -u kubelet --since "30 minutes ago" --no-pager

# Thông tin kernel/I/O mới nhất, tùy quyền truy cập.
journalctl -k --since "30 minutes ago" --no-pager
~~~

Không SSH vào node bị nghi network partition để chạy restart/format/delete trước khi xác minh cơ chế bảo vệ stateful writer. Đọc log không thay thế quan sát **I/O throughput, storage backend, DB transaction và customer SLI**.

## 11. Cây quyết định: lỗi ở tầng nào?

~~~mermaid
flowchart TD
    A["User-facing SLI suy giảm"] --> B{"DNS từ client phù hợp có trả kết quả?"}
    B -- "Không" --> C["Kiểm tra resolver, record, TTL, tên gọi và shared DNS"]
    B -- "Có" --> D{"TCP/TLS tới LB/ingress có thành công?"}
    D -- "Không" --> E["Route, firewall, target, listener, TLS/cert và mạng"]
    D -- "Có" --> F{"LB có healthy backend / Service endpoints?"}
    F -- "Không" --> G["Readiness, selector, ports, pod placement, scheduler"]
    F -- "Có" --> H{"Request vào app process và handler?"}
    H -- "Không rõ/không" --> I["Ingress, mesh, CNI, network policy, route"]
    H -- "Có" --> J{"App xử lý nội bộ hay gọi dependency lỗi?"}
    J -- "Nội bộ" --> K["Code/config/runtime/version, resources, concurrency"]
    J -- "Dependency" --> L{"DB/storage/queue I/O và data path khỏe?"}
    L -- "Không" --> M["Quorum, volume, backend I/O, network tới storage"]
    L -- "Có/không rõ" --> N["Trace, pool, timeout, TLS, egress, shared services"]
    C --> O["So sánh bằng chứng theo zone/version/time"]
    E --> O
    G --> O
    I --> O
    K --> O
    M --> O
    N --> O
    O --> P["IC chọn mitigation ít rủi ro, đo lại SLI và dữ liệu"]
~~~

Cây này là **heuristic**: không có thứ tự bắt buộc khi nhiều tầng cùng hỏng. Nếu DNS từ một client lỗi nhưng từ client khác khỏe, phải phân đoạn theo resolver/vantage point. Nếu service data plane đã khỏe nhưng `kubectl` timeout, hãy mở nhánh **control plane** riêng thay vì giả định app outage.

### 11.1. Nhánh kiểm tra orchestration độc lập

Khi rollout/scaling thất bại, kể cả user-facing SLI chưa suy giảm:

- API server/etcd có trả trạng thái đáng tin cậy?
- Deployment desired/available/current replicas có chênh lệch?
- Scheduler có event `FailedScheduling` không?
- Node còn capacity, quota, taint/affinity và đúng topology?
- CNI/CSI tạo sandbox/volume thành công?
- Cloud provider API và autoscaler có tạo tài nguyên được?
- Có PodDisruptionBudget hoặc admission/policy đang hạn chế thay đổi?
- Existing data plane đang phục vụ ra sao và chịu được bao lâu nếu replica khác mất?

Đây là **rủi ro khả năng vận hành/khả năng chịu lỗi**; severity phụ thuộc cam kết và hậu quả dự kiến, không chỉ tình trạng API.

## 12. Đối chứng và phép thử phân biệt giả thuyết

### 12.1. Chọn phép thử có giá trị thông tin cao

Khi có nhiều giả thuyết, chọn phép thử **ít làm thay đổi production** nhưng có khả năng làm ít nhất một giả thuyết sai.

| Giả thuyết cạnh tranh | Phép đối chứng | Diễn giải có điều kiện |
| --- | --- | --- |
| Bug bản mới vs network AZ | So sánh version cũ/mới trong **cùng zone** và cùng request path | Chỉ version mới lỗi gợi ý app/change |
| Network AZ vs storage AZ | So sánh TCP/TLS path và storage I/O từ node khỏe/lỗi | Network path tốt nhưng volume I/O lỗi nghi storage |
| LB route sai vs app không xử lý | So sánh edge request với request từ vantage point nội bộ có phép | Nội bộ OK, edge lỗi gợi ý ingress/LB/TLS |
| DB query chậm vs app CPU cao | Trace DB span, DB server metrics, app CPU/thread/pool | DB latency tăng trước app pool exhaustion nghi dependency |
| Scheduler lỗi vs thiếu resource | `FailedScheduling` event, node resource/taint/affinity | Có scheduler event rõ và node không phù hợp thì không phải “scheduler chết” |
| PVC bind vs mount lỗi | PV/PVC và pod events/CSI/OS mount evidence | Bound chỉ là binding; mount path mới là nơi lỗi |
| API server lỗi vs data plane outage | External synthetic, LB targets, app metrics độc lập | API lỗi nhưng user requests OK cho thấy ảnh hưởng điều khiển |
| DNS lỗi vs app wrong hostname | So sánh config hostname, resolver logs, kết quả nhiều vantage points | Tên sai ở bản deploy mới gợi config, không phải DNS global |

### 12.2. Thử nhỏ không phải thay đổi mù

**Đọc log, metrics và trace** là ưu tiên. Những thử nghiệm thay đổi trạng thái cần có:

- Người chịu trách nhiệm và quyền/approval theo policy.
- Mục tiêu, giả thuyết, kết quả mong đợi.
- Giới hạn phạm vi (canary, một subset traffic hoặc một replica khi phù hợp).
- Stop condition, guardrail, rollback và cách xác minh.
- Timeline ghi trước/sau để không mất dấu tác động.
- Kiểm tra stateful/data trước khi đổi node/volume/leader.

Không thử “xóa một StatefulSet pod xem có tự lên không” để phân biệt network với storage.

### 12.3. Đừng bỏ qua đồng hồ và độ trễ quan sát

Các nguồn log có thể:

- Khác timezone hoặc đồng hồ lệch.
- Có sampling, mất spans khi collector lỗi.
- Ghi timestamp lúc nhận log chứ không phải lúc sự kiện xảy ra.
- Có cache khiến màn hình quan sát trạng thái cũ.

Vì vậy, khi suy luận “A xảy ra trước B”, hãy ghi **nguồn timestamp, độ chắc chắn và độ phân giải dữ liệu**. Đừng đặt toàn bộ incident theory lên một event đã hết hạn lưu.

## 13. Shared dependency làm nhầm lẫn nhiều tầng

Một lỗi chung có thể khiến bốn nhóm đều phát tín hiệu đỏ.

### 13.1. Ví dụ thường gặp

- **DNS/CoreDNS:** app gọi dependency thất bại, LB health check chập chờn, pod startup fail.
- **IAM/KMS/secret manager:** app không lấy credential, CSI không mount volume mã hóa, cloud API không tạo VM.
- **Certificate/mTLS:** network handshake fail, app trả 503, sidecar đánh lỗi; nguyên nhân có thể ở cấp cert hoặc control plane cấp cert.
- **Database shared service:** nhiều ứng dụng timeout, autoscaler scale tăng gây quá nhiều kết nối.
- **Network partition:** node `Unknown`, storage client treo và leader election thay đổi.
- **Registry:** image pull fail khiến rollout kẹt, dù pod hiện hữu vẫn phục vụ.
- **Cloud control API:** không tạo node/volume/LB changes được, dịch vụ cũ có thể còn ổn.
- **Observability backend:** metrics/logs biến mất trong khi hệ thống chưa chắc hỏng; đội cần synthetic check độc lập.

### 13.2. Dấu hiệu của common-mode failure

Nếu nhiều service **không liên quan code** đột nhiên lỗi cùng lúc:

1. Tìm phụ thuộc dùng chung theo network/identity/storage/control plane.
2. So sánh các cohort không dùng dependency nghi ngờ.
3. Xác định thay đổi tập trung gần thời điểm incident.
4. Kiểm tra monitoring có nằm trong cùng failure domain.
5. Huy động SME của dependency mà không đổ toàn bộ trách nhiệm sang đội ứng dụng.
6. Giữ **impact theo từng service** và một incident chung khi có bằng chứng quan hệ.

Không gộp các incident chỉ vì chúng gần thời gian nhau; hai lỗi độc lập có thể xảy ra đồng thời.

## 14. Phân biệt lỗi nền tảng với lỗi ứng dụng khi deploy

Deploy thường là điểm nghi ngờ đầu tiên. Để tránh rollback sai, kiểm tra những lớp thay đổi cụ thể:

| Loại thay đổi | Triệu chứng có thể có | Hướng xác minh |
| --- | --- | --- |
| **App image/version** | 5xx, crash, memory/CPU, route | So sánh canary/old version, traces |
| **Config/feature flag** | Lỗi chọn endpoint, TLS, secret, timeout | Diff config/flag theo quyền, phạm vi impact |
| **Schema migration** | DB error, lock, query latency, data correctness | DB metrics, migration log, compatibility |
| **Kubernetes manifest** | Pod Pending, readiness, port, selector, affinity | Describe, events, actual endpoints |
| **Ingress/Gateway config** | LB 404/502/503/504, route đến sai service | Policy diff, target health, route |
| **Network policy/CNI config** | Connect timeout ở east-west path | Source/destination policy, flow logs |
| **StorageClass/PVC/CSI** | Mount failure, data path không phù hợp topology | PV/PVC, CSI events, zone and volume state |
| **Node image/runtime** | Nhiều pod trên node crash/không khởi động | Node version, runtime/kubelet logs |
| **Autoscaler policy** | Thiếu capacity hoặc scale bão hòa downstream | Desired/current, quotas, resource metrics |

**Rollback một tầng có thể không giải quyết triệu chứng của tầng khác.** Ví dụ revert image ứng dụng không sửa route bị chặn bởi network policy, còn rollback schema khi database có transaction mới có thể gây mất dữ liệu. Mỗi rollback phải được đánh giá riêng.

## 15. Giảm thiểu theo tầng: làm đủ ít nhưng đúng

### 15.1. Phương án ứng dụng

- Rollback phiên bản hoặc feature flag theo chính sách khi có bằng chứng thay đổi làm lỗi.
- Giảm tải công việc không cốt lõi, thiết kế timeout/retry/backoff và circuit breaker.
- Điều chỉnh connection pool hoặc concurrency khi có số liệu, tránh đẩy gánh nặng sang DB.
- Dừng một rollout gây lỗi và giữ bản đang phục vụ khỏe nếu các phiên bản tương thích.
- Tăng instrumentation/runbook khi chỉ thấy triệu chứng mà chưa có dữ liệu đủ rõ.

### 15.2. Phương án mạng

- Loại backend lỗi khỏi LB/traffic có kiểm soát, sau khi xác minh capacity vùng lành.
- Khắc phục route, DNS, firewall, NetworkPolicy hoặc mesh configuration có phạm vi nhỏ nhất.
- Dùng fallback path đã thiết kế khi một zone/endpoint bị lỗi.
- Kiểm tra TTL và resolver cache trước khi kỳ vọng DNS change có hiệu lực ngay.
- Tránh thay firewall “allow all” hoặc tắt mTLS tùy tiện để chữa timeout.

### 15.3. Phương án lưu trữ

- Phục hồi đường đọc/ghi hoặc giảm tải I/O theo runbook của dịch vụ dữ liệu.
- Chuyển leader/replica khi đã có cơ chế consensus/fencing và RPO phù hợp.
- Phục hồi từ backup/snapshot chỉ sau khi đánh giá dữ liệu mới nhất, tính nhất quán, quyền chấp thuận.
- Đối soát giao dịch/queue nếu request timeout có thể đã được commit.
- Không xóa PVC/PV, reset quorum, force-detach storage hoặc cho hai writer cùng hoạt động để “thử”.

### 15.4. Phương án điều phối

- Sửa selector/port/topology/taint/affinity sau khi đọc đúng trạng thái scheduler.
- Khôi phục capacity/quota hợp lệ trước khi tăng replica hàng loạt.
- Tạm dừng rollout hoặc dùng fallback triển khai nếu control plane bị ảnh hưởng.
- Giữ data plane hiện tại khi API quản trị lỗi, tránh tạo thêm thay đổi thiếu quan sát.
- Xem PDB là bảo vệ cho loại disruption phù hợp, không coi nó cứu được mọi node outage.

### 15.5. Ma trận rủi ro hành động

| Hành động | Khi có thể cân nhắc | Phải kiểm tra trước |
| --- | --- | --- |
| **Rollback app** | Cohort bản mới lỗi, tương thích dữ liệu vẫn an toàn | Config/schema, traffic, cách kiểm chứng |
| **Traffic shift** | LB/zone lỗi và có target khác | Headroom, DB downstream, dữ liệu, rollback |
| **Scale pod/node** | Thiếu capacity đã chứng minh | Quota, budget, placement, dependency limit |
| **Sửa NetworkPolicy** | Flow đúng đích bị rule deny có bằng chứng | Scope, review bảo mật, quan sát lại |
| **Restart process/pod** | Có runbook và nguyên nhân hợp lý | Stateful role, số replica, PDB, thao tác đang chạy |
| **Replace VM/node** | Host chết được xác minh và workload có thể tái tạo | Volume, storage writer, fencing, capacity |
| **Storage failover** | Primary không còn đáp ứng và quy trình sản phẩm hỗ trợ | Quorum, lag, RPO, fencing và approver |
| **Giữ nguyên và theo dõi** | Tác động thấp, auto-recovery an toàn | SLI, deadline, rủi ro lan rộng, người owner |

**Không có biện pháp “restart tất cả” trong triage mặc định.** Mọi thay đổi cần một operator chính, log thực thi và điều kiện đảo hoặc dừng.

## 16. Khi kết luận tầng lỗi chưa chắc chắn

Trong incident thực, bằng chứng có thể mâu thuẫn:

- App logs timeout DB, nhưng DB team báo SQL query nhanh.
- Cloud status page xanh, nhưng một AZ có packet loss.
- Pod Ready, nhưng synthetic thanh toán lỗi.
- PV Bound, nhưng storage logs báo I/O retry.
- `kubectl` lỗi nhưng customer SLI vẫn bình thường.

Không bắt một đội “nhận lỗi” chỉ để được chuyển quyền điều phối. IC có thể giữ trạng thái:

> **Chẩn đoán tạm:** Path client→LB có kết nối tốt; request tới ứng dụng; 40% call từ app ở AZ B đến database timeout. Chưa xác minh root cause. Hai nhánh đang kiểm tra song song: network AZ B→DB và storage/DB backend latency. Chưa có bằng chứng bug code từ bản phát hành. Mitigation đề xuất: giảm traffic khỏi AZ B nếu A/C đủ capacity, do Network và App owner phối hợp. Sẽ cập nhật theo mốc đã công bố.

### 16.1. Mức chắc chắn bằng ngôn ngữ rõ

- **Đã xác minh:** có ít nhất một nguồn trực tiếp đáng tin và kiểm tra phù hợp.
- **Có bằng chứng mạnh:** nhiều nguồn độc lập nhất quán nhưng chưa đủ để kết luận tuyệt đối.
- **Giả thuyết đang kiểm tra:** có lý do nhưng cần phép phân biệt.
- **Chưa biết:** dữ liệu thiếu, không tự lấp bằng suy đoán.
- **Đã loại trừ trong phạm vi:** kết quả chỉ áp dụng cohort/vantage point đã thử, không tuyên bố toàn hệ thống.

Thói quen này làm truyền thông tốt hơn và giảm việc đội mới lặp lại kết luận không có căn cứ.

## 17. Case study: cùng một HTTP 503 có bốn nguồn

**Bối cảnh giả định:** Payment API production chạy Kubernetes trên ba AZ. Một số request trả `503`. Đội có dashboard SLI, distributed tracing, LB metrics, cluster events và DB telemetry. Không có thông tin xác nhận nguyên nhân ban đầu.

### 17.1. Nhánh A – lỗi ứng dụng

- Sau rollout `v2`, chỉ các pod `v2` trả 503 ở cả AZ A/B/C.
- Trace cho thấy request đến handler rồi fail do cấu hình pool quá nhỏ hoặc logic xử lý lỗi ở `v2`.
- Các pod `v1` cùng zone và dependency vẫn đáp ứng request tương đương.
- Giả thuyết mạnh: thay đổi ứng dụng/config, không phải toàn bộ network.
- Mitigation: dừng rollout, rollback/canary theo chính sách nếu tương thích, đo lại SLI.

**Bằng chứng cần tránh nhầm:** nếu version `v2` chỉ được đặt ở AZ B thì version và zone bị **confounded**; cần đối chứng đúng trước khi kết luận.

### 17.2. Nhánh B – lỗi mạng/ingress

- LB tạo 503 nhưng app logs **không ghi các request tương ứng**.
- EndpointSlice cho thấy target hoặc readiness đúng ở mức metadata, nhưng ingress route/NetworkPolicy/mesh không đưa được traffic tới pod.
- Curl nội bộ từ vantage point được duyệt thành công, request qua edge thất bại.
- Mitigation: sửa routing/endpoint hoặc chuyển target có kiểm soát, theo dõi SLI.

**Giới hạn:** “không có logs” có thể do sampling hoặc logging backend lỗi; kết hợp LB trace/request ID trước khi kết luận request không đến app.

### 17.3. Nhánh C – lỗi lưu trữ

- Request tới app, trace gắn 503 với database call timeout.
- DB host còn running nhưng disk I/O latency/fsync cao; storage backend báo degraded.
- App connection pool cạn là **hệ quả** của DB chậm, không nhất thiết là nguyên nhân gốc.
- Mitigation: Data/Storage SME bảo vệ write path, giảm tải hợp lệ hoặc recovery theo runbook, kiểm tra dữ liệu và queue.

**Giới hạn:** network tới DB lỗi cũng có thể làm query spans dài. Cần DB-side I/O và network evidence từ cùng thời điểm.

### 17.4. Nhánh D – lỗi điều phối

- Rollout mới có `desired=8` pod, nhưng chỉ `available=2`.
- Nhiều pod `Pending` do thiếu resource/taint/volume placement, hoặc readiness làm endpoints còn rất ít.
- LB quá ít target khỏe; 503 tăng khi peak traffic.
- Mitigation: xử lý capacity, scheduler constraints hoặc tạm dừng rollout có kiểm soát; không restart hai pod đang phục vụ.

**Giới hạn:** scheduler event chứng minh pod không đặt được, nhưng nguyên nhân có thể là quota, affinity hay mất AZ; không gọi chung “scheduler lỗi” khi scheduler vận hành đúng chính sách thiếu node.

### 17.5. Bảng đối chiếu bốn nhánh

| Điểm đo | App issue | Network/ingress | Storage/data | Orchestration |
| --- | --- | --- | --- | --- |
| Request vào app? | Thường có | Có thể không | Thường có | Có thể ít/không có do endpoint |
| App logs/trace | Logic/version exception | Thiếu request hoặc upstream error | Downstream I/O timeout | Request capacity/scheduling symptoms |
| LB targets | Có thể khỏe | Route/probe có thể sai | Có thể khỏe lúc đầu | Healthy target count thiếu |
| Pod/node status | Có thể healthy/crash | Có thể healthy | Có thể Ready dù dữ liệu lỗi | Pending/NotReady/rollout mismatch |
| DB/storage metrics | Có thể khỏe | Có thể khỏe | I/O/quorum/lag bất thường | Có thể khỏe |
| Phép phân biệt | Same-zone version comparison | Edge vs internal path | DB-side I/O vs network RTT | Scheduler/PVC/placement events |
| Mitigation ví dụ | Rollback phiên bản | Sửa route | Recovery theo DB runbook | Scale/sửa placement |

Mỗi nhánh là **tình huống độc lập được giả lập**, không phải bốn kết luận đồng thời cho cùng một incident.

## 18. Case study tổng hợp: timeout thanh toán sau node outage

### 18.1. Bối cảnh

Lúc **02:10 ICT**, một số node ở AZ B không đáp ứng heartbeat; Payment API error rate tăng và khách hàng gặp timeout. Các pod còn lại ở AZ A/C có thể phục vụ; database chạy ba voting members, mỗi AZ một thành viên. Provider chưa công bố sự cố. Đội trực nhận page Sev1 theo chính sách giả định.

### 18.2. Timeline minh họa

| Giờ ICT | Bằng chứng | Suy luận có điều kiện | Quyết định |
| --- | --- | --- | --- |
| **02:10** | Synthetic payment lỗi, SLI giảm | Tác động user-facing đã xác minh | ACK, mở incident/IC |
| **02:13** | Nhiều node B `Unknown` | B có vấn đề, chưa chắc host chết | Network/Platform điều tra, không xóa node |
| **02:16** | LB còn route một phần vào target B chập chờn | Có lỗi đường phục vụ theo zone | Kiểm tra healthy targets và headroom A/C |
| **02:19** | App A/C vẫn xử lý; DB A/C có quorum theo cluster metrics | Có cơ sở duy trì write path, cần tiếp tục kiểm tra consistency | Data SME giữ theo dõi, không force-promote |
| **02:22** | Network probes cho thấy B→DB mất kết nối, nhưng DNS ở A/C khỏe | Network failure domain có bằng chứng mạnh | Đề xuất traffic shift khỏi B |
| **02:26** | A/C có khả năng chịu tải đã xác minh trong guardrail | Có thể giảm tác động bằng route có kiểm soát | IC xác nhận operator, chuyển dần traffic |
| **02:31** | HTTP 5xx giảm, queue retry tăng | Đã mitigated một phần; data obligations chưa kết thúc | Tiếp tục theo dõi backlog/transactions |
| **03:00** | Pod B vẫn `NotReady`, A/C user SLI ổn | Node màu đỏ không đồng nghĩa còn user outage | Kiểm tra recovery criteria và rủi ro redundancy |
| **03:40** | Provider xác minh network AZ B có vấn đề và bắt đầu phục hồi | Nguyên nhân tầng mạng tăng độ chắc chắn | Không vội trả traffic về B |
| **05:15** | Synthetic, DB correctness, queue đạt tiêu chí giả định | Có thể xem xét recovery theo policy | IC công bố trạng thái, open-work owner |
| **Ca kế tiếp** | B được kiểm tra network, volume, workload, capacity | Failback là thay đổi riêng | Runbook, canary, rollback và người nhận |

Các mốc là **số liệu hư cấu để đào tạo**, không xác định RTO hay SLA của một nhà cung cấp.

### 18.3. Tại sao không kết luận “app bị lỗi”?

App trả timeout là triệu chứng cuối đường; còn lỗi điều khiển node, mất kết nối B→DB và LB route sai cùng tồn tại. Nếu chỉ rollback app:

- Có thể không sửa được network B.
- Tăng số pod ở B có thể làm lỗi nhiều hơn.
- Có nguy cơ người trực khác đang thay route, gây thay đổi chồng chéo.
- Không xử lý backlog/giao dịch đã timeout nhưng có thể được commit.

### 18.4. Tại sao không xóa mọi node B?

`Unknown` có thể do partition. Nếu một node còn chạy database writer hoặc gắn volume, thao tác cưỡng bức có thể tạo **dual writer**. Đội phải xác minh data quorum/fencing và sử dụng quy trình node/VM replacement riêng khi đã đủ bằng chứng.

### 18.5. Bàn giao nếu kéo dài qua ca

Tóm tắt ca sau cần có:

- User SLI và vùng ảnh hưởng, mốc cuối cập nhật.
- Điều đã xác minh, giả thuyết chưa đủ chứng cứ.
- Tình trạng LB/traffic shift, số target, capacity vùng lành.
- Quorum/replication/volume và rủi ro transaction/queue.
- Các thay đổi đã làm, operator, rollback và điều kiện dừng.
- Incident ID, IC, technical lead, SMEs, provider ticket và mốc thông báo.
- Việc mở, người nhận có ACK và thời điểm xác minh failback.

## 19. Những sai lầm thường gặp và cách tránh

| Sai lầm | Vì sao nguy hiểm | Thực hành tốt hơn |
| --- | --- | --- |
| **“503 = lỗi code”** | 503 có thể từ gateway, network target, pool hoặc storage | Xác định nơi phát status và request path |
| **“Ping được = mạng tốt”** | ICMP khác TCP/TLS/HTTP, route/ACL khác nhau | Thử đúng protocol/port/vantage point |
| **“Ping không được = máy chết”** | ICMP bị chặn hoặc network partition | Kết hợp guest/host/cloud/network telemetry |
| **“Node NotReady = nên delete”** | Node có thể vẫn chạy, có stateful writer | Kiểm tra control/data plane và fencing |
| **“Pod Running = dịch vụ khỏe”** | Readiness/endpoint/user transaction có thể lỗi | Synthetic và SLI end-to-end |
| **“PVC Bound = data path tốt”** | Binding không phải mount hay transaction success | Pod/CSI/OS/DB evidence |
| **“kubectl timeout = tất cả ứng dụng chết”** | Có thể chỉ API server/control-plane | External SLI và LB/data-plane telemetry |
| **“Restart hết sẽ tự hết”** | Tạo outage thứ cấp, mất cache và state | Khoanh phạm vi và chọn hành động ít rủi ro |
| **“Rollback deploy luôn đúng”** | Lỗi có thể là network/DB hoặc migration không đảo được | Kiểm tra cohort, dữ liệu và compatibility |
| **“Có 3 replica là chịu lỗi AZ”** | Replica có thể cùng zone/node | Kiểm tra actual placement và capacity |
| **“CPU thấp nên DB khỏe”** | I/O bottleneck, lock, quorum lỗi vẫn có thể xảy ra | Read/write transaction metrics và storage |
| **“5xx giảm thì incident xong”** | Queue, transaction trùng/mất và redundancy có thể chưa phục hồi | Verify data, backlog, failure readiness |
| **“Provider status xanh là không có outage”** | Status công bố trễ/phạm vi khác | Tương quan với bằng chứng của tenant/dịch vụ |
| **“Thay nhiều thứ cho nhanh”** | Không thể quy kết kết quả, tăng rủi ro | Một operator/change, guardrail, timeline |

## 20. Mẫu runbook chẩn đoán theo lớp

Mẫu sau là cấu trúc Markdown để đội điều chỉnh theo công cụ, quyền và kiến trúc thực tế. Không ghi token, PII hoặc credentials vào tài liệu chia sẻ rộng.

~~~markdown
# Layered incident triage — <service / environment>

## 1. Thông tin sự cố
- Incident ID, severity, thời điểm với timezone:
- SLI/user journey và phạm vi tác động:
- IC, technical lead, primary/backup và kênh liên lạc:
- Snapshot lấy lúc, dashboard/traces/alerts:

## 2. Đường request
- Client → DNS → LB/Ingress → Service/Pod/VM:
- App → dependency → storage/database/queue/vendor:
- Vantage points đã thử và kết quả:
- Điều đã xác minh / điều chưa biết:

## 3. Bốn tầng phân tích
| Tầng | Dấu hiệu | Bằng chứng | Giả thuyết | Phép phân biệt | Owner |
| --- | --- | --- | --- | --- | --- |
| App | ... | ... | ... | ... | ... |
| Network | ... | ... | ... | ... | ... |
| Storage/Data | ... | ... | ... | ... | ... |
| Orchestration | ... | ... | ... | ... | ... |

## 4. Shared dependency và thay đổi gần đây
- DNS/IAM/KMS/cert/registry/mesh/control plane:
- Deploy/config/DB migration/network change:
- Zone/node/version/tenant/endpoint cohort comparison:

## 5. Bảo vệ an toàn
- Workload stateful, writer, quorum, volume locality, fencing:
- Capacity/quota, LB target và khả năng rollback:
- Quyền và approver cho các thay đổi rủi ro cao:
- Điều không được thực hiện trước khi đủ bằng chứng:

## 6. Mitigation và quan sát
- Phương án, giả thuyết và tiêu chí thành công:
- Operator, approval, guardrail, stop condition:
- Timeline thay đổi + SLI trước/sau:
- Dependency, data correctness và backlog:

## 7. Phục hồi
- Khi nào mitigated? Khi nào recovered?
- Chỉ số end-to-end/DB/queue/network/control plane:
- Rủi ro còn lại, failback và owner:
- Nhịp truyền thông, stakeholder update:
- Postmortem/action items và thời điểm review:
~~~

### 20.1. Ví dụ ghi một giả thuyết tốt

> **H-NET-03:** 40% payment timeout chỉ xảy ra khi app ở AZ B gọi DB. Bằng chứng: request traces và network probe từ AZ B cùng timestamp; app version ở A/C không lỗi. Chưa biết DB server có I/O degradation riêng hay không. Phép kiểm tra tiếp theo: đối chiếu TCP connect/retransmit và DB-side latency từ vantage point được duyệt. Không force-replace node DB trước khi xem quorum/fencing. Owner Network SME; mốc cập nhật theo IC.

Tuyên bố này **phân biệt điều đã biết với điều chưa biết**, giúp đội khác tiếp tục điều tra dù người phụ trách đổi ca.

## 21. Pseudo-policy định tuyến và giới hạn hành động

Đoạn sau **chỉ minh họa tư duy**, không phải cấu hình áp dụng trực tiếp vào Kubernetes, Alertmanager hoặc hệ thống cloud.

~~~yaml
# PSEUDO-POLICY — đào tạo, không dùng làm cấu hình production.
service_id: payment-api
environment: production
incident_module: DEVOPS_INCIDENT_MANAGEMENT

detection:
  prefer_user_facing_sli: true
  include_data_correctness: true
  collect_independent_vantage_points: true
  correlate_by: [service, environment, region, az, version]

triage:
  maintain_hypotheses:
    - application_code_or_configuration
    - network_dns_tcp_tls_lb_cni
    - storage_volume_database_queue
    - orchestration_scheduler_controller_node
    - shared_dependency
  do_not_conclude_from_single_symptom: true
  record_evidence_and_disproving_tests: true

incident_command:
  assign_ic_by_impact_policy: true
  preserve_service_owner: true
  escalate_to_specialists_as_needed: true
  distinguish_no_ack_from_functional_escalation: true

safety:
  do_not_delete_stateful_pod_or_volume_by_default: true
  check_quorum_writer_fencing: true
  protect_credentials_and_customer_data: true
  require_one_operator_per_stateful_change: true
  require_guardrail_stop_condition_and_rollback: true

mitigation:
  prefer_small_verified_changes: true
  check_surviving_capacity_and_dependencies: true
  monitor_effect_on_user_sli_and_data: true

recovery:
  verify_end_to_end_customer_journey: true
  verify_database_and_queue_correctness: true
  preserve_open_work_owner: true
  failback_separately_with_checks: true
~~~

## 22. Ma trận diễn tập và kiểm tra phân tầng

Các bài kiểm thử nên thực hiện bằng **tabletop, staging, sandbox hoặc failure injection đã phê duyệt**. Không gây outage production để “xem chuyện gì xảy ra” khi không có giới hạn tác động và phương án dừng.

| ID | Tình huống | Kết quả cần đạt |
| --- | --- | --- |
| **LY01** | App v2 lỗi chỉ một endpoint, v1 khỏe | Phân biệt app/version qua cohort cùng network |
| **LY02** | HTTP 503 do LB không có healthy target | Không kết luận app 503 nếu request chưa vào app |
| **LY03** | HTTP 503 do handler ứng dụng | Đọc logs/traces đúng chỗ phát code, xử lý app |
| **LY04** | DNS query fail chỉ trong một namespace | Phân biệt DNS resolver/config/network policy |
| **LY05** | DNS từ máy quản trị OK nhưng pod fail | Không dùng một vantage point khẳng định mọi nơi |
| **LY06** | TCP connect được nhưng TLS handshake lỗi | Phân biệt certificate/SNI/trust với TCP route |
| **LY07** | TCP connect timeout AZ B nhưng A khỏe | Khoanh network path theo zone; điều tra partition |
| **LY08** | Read timeout do DB slow I/O | DB/storage evidence được xác minh, không chỉ app logs |
| **LY09** | DB timeout do app connection pool | Phân biệt pool exhaustion và DB backend thực tế |
| **LY10** | PVC Bound nhưng CSI mount lỗi | Không coi Bound là storage đã phục hồi |
| **LY11** | Volume theo AZ không attach sang node mới | Phát hiện topology, tránh force-detach không an toàn |
| **LY12** | Primary DB cũ chỉ mất kết nối control plane | Ngăn dual writer, kiểm tra fencing/quorum |
| **LY13** | Pod Pending vì thiếu CPU | Scheduler event chỉ rõ thiếu capacity, không restart app |
| **LY14** | Pod Pending vì taint/affinity | Xác định ràng buộc, không tăng node mù quáng |
| **LY15** | ImagePullBackOff do registry auth | Không nhầm với app crash hay node chết |
| **LY16** | Pod Running nhưng readiness false | Không tuyên bố service healthy vì phase Running |
| **LY17** | Probe liveness sai gây restart loop | Kiểm tra probe config và dependency, không rollback tùy tiện |
| **LY18** | API server lỗi, data plane vẫn xanh | Nhận diện control plane outage và rủi ro không scale được |
| **LY19** | CNI lỗi sau node upgrade | Phân biệt pod sandbox/network với application code |
| **LY20** | Service selector/targetPort sai | Endpoints và route evidence hướng tới orchestration config |
| **LY21** | NetworkPolicy deny gọi tới queue | Nêu source/dest/port/decision, sửa scope nhỏ |
| **LY22** | Database hết quorum nhưng pod đang Running | Không dùng pod phase làm tiêu chí data health |
| **LY23** | Hết capacity khi một AZ mất | Kiểm tra quota, downstream và traffic shift guardrail |
| **LY24** | Cùng lúc nhiều service lỗi vì IAM/KMS | Nhận diện shared dependency thay vì nhiều bug độc lập |
| **LY25** | Metrics backend mất số liệu | Không coi thiếu metric là khỏe; dùng synthetic độc lập |
| **LY26** | Một request timeout nhưng đã commit giao dịch | Đối soát idempotency; tránh retry trùng |
| **LY27** | Rollback app không sửa network outage | Quan sát kết quả và đổi giả thuyết, không lặp restart |
| **LY28** | Critical alert mới tới khi IC đang điều phối | Backup/responder riêng nhận, không suppress vì đã có incident |
| **LY29** | Incident kéo dài qua mốc đổi ca | Bàn giao IC/technical lead/risks có ACK, alert mới vẫn có primary |
| **LY30** | HTTP success phục hồi nhưng data backlog còn | Không đóng recovery thiếu data owner |
| **LY31** | Provider status xanh nhưng tenant bị lỗi | Tin vào bằng chứng user/service và provider ticket |
| **LY32** | Storage API lỗi nhưng app instance healthy | Phân biệt compute healthy và data path unhealthy |
| **LY33** | Retry storm làm downstream bão hòa | Nhận biết lỗi thứ cấp do amplification, giới hạn an toàn |
| **LY34** | Network/DNS và rollout xảy ra cùng lúc | Phép đối chứng loại giả thuyết nhầm theo thời gian |
| **LY35** | Một thay đổi mitigation làm Sev1 xấu đi | Guardrail kích hoạt dừng/rollback an toàn |

### 22.1. Bằng chứng cần lưu từ diễn tập

- Scenario ID, service, môi trường, failure domain giả lập và mốc timezone.
- Trạng thái trước/sau ở mỗi tầng: client, LB, app, network, storage, controller.
- Giả thuyết, nguồn bằng chứng, phép đối chứng và điều bị loại trừ.
- Người nhận alert, IC, SME, phân vai và mốc read-back.
- Lệnh kiểm tra đã dùng, quyền và giới hạn bảo mật.
- Bước nào có thay đổi trạng thái, operator, guardrail, kết quả/rollback.
- SLI, transaction correctness, data backlog và phản ứng sau mitigation.
- PASS/FAIL/BLOCKED, nguyên nhân, owner cải tiến và mốc thử lại.

**Bài test “không đạt” là kết quả cần lưu trung thực.** Nếu staging không phản ánh topology production, ghi rõ giới hạn; không dùng một bản demo đơn giản để tuyên bố “chịu được mọi network/storage outage”.

## 23. Chỉ số đánh giá tốc độ chẩn đoán và an toàn

| Chỉ số | Mục tiêu | Hạn chế khi diễn giải |
| --- | --- | --- |
| **Time to detect customer impact** | Phát hiện sớm mất SLI/end-to-end | Phụ thuộc độ độc lập của monitoring |
| **Time to qualified ACK/engagement** | Người phù hợp bắt đầu triage | `Delivered` không đồng nghĩa ACK |
| **Time to first discriminating evidence** | Có bằng chứng phân biệt giả thuyết, không chỉ triệu chứng | Tránh ép kết luận khi chưa đủ dữ kiện |
| **Wrong-layer intervention count** | Nhận biết thao tác trên tầng không liên quan làm tăng rủi ro | Không dùng để quy lỗi cá nhân; xem runbook/observability |
| **Time to mitigation** | Giảm tác động người dùng | Không tự bằng node Ready hoặc pod Running |
| **Time to verified recovery** | Dịch vụ và dữ liệu đạt tiêu chí | Dữ liệu có thể được xác minh muộn hơn HTTP |
| **Critical ownership gaps** | Tìm thời gian alert/việc quan trọng chưa có owner | Không loại ca không ACK khỏi mẫu số |
| **Rollback/abort on guardrail** | Đo an toàn của thay đổi | Dừng đúng lúc có thể là thành công, không phải thất bại |
| **Repeat incidents by failure mode** | Xem lỗi nào tái diễn vì chưa có cải tiến | Cần taxonomy/nhãn nhất quán |
| **Runbook and drill coverage** | Các failure mode có thử nghiệm và người sở hữu | Số bài test không chứng minh chất lượng |
| **Stateful unsafe-action near miss** | Cảnh báo rủi ro dual writer/volume | Báo cáo không đổ lỗi, ưu tiên guardrail kỹ thuật |

### 23.1. Công thức minh họa

~~~text
Time to first discriminating evidence =
    Thời điểm đầu tiên có bằng chứng đủ để loại/chọn một giả thuyết
    - Thời điểm bắt đầu triage được ghi

Verified recovery latency =
    Thời điểm IC/người được ủy quyền xác minh các tiêu chí phục hồi
    - Thời điểm bắt đầu tác động được ghi
~~~

Không có một ngưỡng áp dụng chung. Nếu không biết chính xác thời điểm tác động bắt đầu, hãy ghi **khoảng ước lượng và độ tin cậy** thay vì tự tạo số chính xác.

## 24. Postmortem không đổ lỗi theo chuỗi nhân quả

Sau incident, mục tiêu không phải chứng minh “đội ứng dụng” hay “đội nền tảng” sai. Hãy dựng chuỗi sự kiện:

1. Người dùng bị tác động gì? Chỉ số và bằng chứng?
2. Thành phần nào thất bại đầu tiên theo dữ kiện có thể tin?
3. Lỗi lan qua những tầng nào? Ví dụ DNS → app dependency timeout → pool exhaustion → HTTP 503.
4. Điều kiện nào khiến hệ thống không chịu được lỗi ban đầu? Single-AZ, thiếu headroom, probe sai, no-ACK?
5. Những quyết định nào giảm tác động? Những quyết định nào làm tác động tăng và **vì sao hệ thống khiến lựa chọn đó hợp lý tại thời điểm đó**?
6. Quan sát còn thiếu gì khiến đội chọn nhầm tầng? Trace, network flow, DB metrics, controller events?
7. Runbook, guardrail, quyền và cơ chế phối hợp nào cần sửa?
8. Có cần cải tiến lịch trực, SME coverage, emergency call tree hoặc relief?
9. Việc dữ liệu/khách hàng còn tồn có owner và tiêu chí hoàn thành không?
10. Hành động nào có **owner, thời hạn, test lại và tiêu chí nhận biết hiệu quả**?

### 24.1. Ví dụ action items

| Phát hiện | Cải tiến | Kiểm chứng |
| --- | --- | --- |
| LB 503 bị chẩn đoán nhầm app 503 | Bổ sung LB-generated status metric và request ID correlation | Drill edge vs internal path |
| Pod Pending do volume zone | Rà soát topology/CSI runbook và thiết kế storage replica | Test zone outage có control |
| Logs thiếu dependency span | Thêm tracing theo đường app→DB, bảo vệ dữ liệu | Test phân biệt network vs DB latency |
| Một SME bị gọi mọi Sev1 | Cross-training, runbook, quyền phù hợp cho backup | Drill SME unavailable |
| Failback quá sớm tạo lỗi mới | Checklist data/capacity/canary và owner | Test failback giả lập |
| Provider outage làm metrics mất | Synthetic từ failure domain độc lập | Drill monitoring failure |

Ghi nhận điều kiện kỹ thuật và tổ chức; **không dùng postmortem để trách responder vì không đoán đúng ngay từ phút đầu**.

## 25. Bài thực hành: cùng triệu chứng, bốn kế hoạch triage

### 25.1. Bài toán

Dịch vụ Checkout API production trả 503/504 tăng từ 09:10 ICT. Hệ thống chạy Kubernetes ở AZ A/B. Ghi nhận:

- Có rollout phiên bản `v3` vừa bắt đầu lúc 09:05.
- EndpointSlice cho thấy số ready endpoints giảm từ 8 xuống 3.
- Một số pod `Pending`, hai pod `Running` nhưng readiness không đạt.
- Khách hàng gọi qua public LB bị lỗi; một số request nội bộ tới pod còn khỏe thành công.
- Logs ứng dụng có cả `dependency timeout` và `config invalid` trên những pod khác nhau.
- PVC của một workload stateful đang `Bound` nhưng event báo mount delay ở AZ B.
- Database metrics I/O latency tăng, nhưng chưa rõ quan hệ với network.
- Cloud controller và scheduler có event gần cùng thời điểm.

### 25.2. Câu hỏi

1. Severity nên dựa vào dữ kiện nào, không dựa đơn thuần pod count?
2. Hãy lập ít nhất **bốn giả thuyết khác tầng** từ dữ liệu.
3. Vì sao rollout `v3` là đầu mối quan trọng nhưng chưa chứng minh root cause?
4. `EndpointSlice` còn ba ready targets: điều này chứng minh điều gì và không chứng minh gì?
5. Phép đối chứng nào phân biệt LB route lỗi với handler ứng dụng lỗi?
6. `PVC Bound` và mount delay phải được kiểm tra tiếp ở tầng nào?
7. Làm sao phân biệt DB I/O chậm và network tới DB mất gói?
8. Nếu một pod stateful ở AZ B đang có writer, điều gì phải xác minh trước khi thay?
9. Nêu ba biện pháp mitigation có thể cân nhắc, cùng guardrail tương ứng.
10. Những vai trò nào nên tham gia Incident Command nếu tác động Sev1?
11. Khi 503 giảm, cần xác minh gì trước khi tuyên bố recovered?
12. Viết một cập nhật stakeholder **không kết luận nguyên nhân chưa xác minh**.

### 25.3. Hướng giải

**1. Severity:** đo tỷ lệ giao dịch hợp lệ thất bại, latency, phạm vi khách hàng, nguy cơ dữ liệu và khả năng lan rộng; áp dụng severity policy.

**2. Giả thuyết:** app `v3` config/logic lỗi; ingress/LB endpoint/routing sai; storage mount/DB I/O suy giảm; scheduler thiếu capacity/topology; network AZ B tới DB; có thể nhiều nguyên nhân cùng lúc.

**3. Rollout:** thời điểm gần nhau tạo nghi ngờ hợp lý, nhưng cần đối chứng cùng zone/version/endpoint và xem shared infrastructure events. Không đồng nhất tương quan với nguyên nhân.

**4. EndpointSlice:** số endpoints được ghi là sẵn sàng/được công bố để route theo chính sách hiện hành; không chứng minh ba pod xử lý giao dịch đúng hoặc LB đã đồng bộ route.

**5. Đối chứng:** kiểm tra public LB request ID và gateway error source; gọi endpoint idempotent nội bộ qua đường được duyệt; so sánh traces/logs và healthy targets. Tránh request tạo giao dịch thật khi test.

**6. Storage:** xem Pod events, CSI attach/mount, PV topology, node/VM/OS I/O, storage provider health và DB correctness; không force-detach.

**7. DB:** so sánh dependency span, TCP/RTT/retransmission theo AZ và DB-side queue/IOPS/latency/quorum trong cùng thời gian. I/O metrics tăng trên server là bằng chứng quan trọng nhưng vẫn có thể có đồng thời network lỗi.

**8. Stateful:** đánh giá leader/quorum, last committed, fencing, access mode, writer cũ có thể vẫn chạy và dữ liệu consistency. Chỉ theo runbook/phê duyệt thích hợp.

**9. Mitigations:** tạm dừng/rollback canary `v3` nếu an toàn về schema, điều chỉnh LB target khi xác minh route sai và capacity đủ, khôi phục scheduling/capacity khi biết lý do `Pending`; nếu storage/DB lỗi thì phải dùng runbook dữ liệu. Mỗi phương án có operator, stop condition, dữ liệu và rollback riêng.

**10. Vai trò:** IC, service lead, app, network/ingress, storage/DB, platform/scheduler, communications và scribe; gọi provider khi cần bằng chứng ngoài quyền quan sát.

**11. Recovery:** SLI, synthetic end-to-end, DB/queue correctness, data/backlog, capacity/redundancy, alert/routing và thời gian ổn định theo policy; có owner cho việc tồn.

**12. Ví dụ:** “Checkout API đang ghi nhận tỷ lệ lỗi và độ trễ tăng từ 09:10 ICT. Chúng tôi đã xác minh số endpoint phục vụ giảm; đồng thời điều tra các tín hiệu ứng dụng, điều phối và lưu trữ. Đội đang đánh giá biện pháp giảm tác động có kiểm soát, chưa xác minh nguyên nhân cuối cùng. Bản cập nhật tiếp theo theo mốc do IC công bố.”

### 25.4. Tiêu chí đánh giá

Bài làm đạt nếu:

- Không kết luận nguyên nhân chỉ từ **một mã lỗi, trạng thái pod hoặc sự kiện triển khai**.
- Nêu được bằng chứng và phép đối chứng cho **app/network/storage/orchestration**.
- Dùng đúng ranh giới control plane/data plane và ghi điều chưa xác minh.
- Không đưa ra lệnh phá stateful volume/writer hoặc network policy quá rộng.
- Có **owner, IC, guardrail và cập nhật stakeholder**.
- Chỉ tuyên bố khôi phục sau khi kiểm tra **người dùng, dữ liệu và rủi ro còn lại**.

## 26. Checklist sử dụng trong ca trực

### Phân tích ban đầu

- [ ] Có alert/incident ID, timestamp và người ACK.
- [ ] Đã xác minh mức tác động với **SLI và hành trình người dùng**, không chỉ pod/node trạng thái.
- [ ] Có sơ đồ request path và các dependency chính.
- [ ] Phân biệt symptom, proximate cause, giả thuyết và điều đã xác minh.
- [ ] Ghi vantage point/zone/version/time của mỗi phép đo.
- [ ] Đánh giá control plane và data plane riêng.

### Kiểm tra bốn tầng

- [ ] **Ứng dụng:** version, code/config, trace, handler, pool, runtime, rollout.
- [ ] **Mạng:** DNS, route, TCP, TLS, LB, ingress, CNI/NetworkPolicy/mesh.
- [ ] **Lưu trữ:** PVC/PV, attach/mount, filesystem, I/O, quorum/replication/data.
- [ ] **Điều phối:** Deployment/StatefulSet, scheduler, endpoints, node, autoscale, control API.
- [ ] Đã kiểm tra shared dependencies như IAM/KMS, DNS, cert, registry, DB.
- [ ] Có phép đối chứng để phân biệt ít nhất hai giả thuyết ưu tiên.
- [ ] Không dùng thiếu logs hoặc monitoring lỗi như bằng chứng dịch vụ khỏe.

### Giảm thiểu an toàn

- [ ] Có IC và owner của từng workstream khi mức tác động yêu cầu.
- [ ] Một operator chịu trách nhiệm từng thay đổi, có approval/guardrail/rollback.
- [ ] Không restart/xóa đồng loạt nếu chưa biết blast radius.
- [ ] Đã xem stateful writer/quorum/fencing trước thay node, pod, volume.
- [ ] Đã xem capacity và downstream trước traffic shift hoặc scale.
- [ ] Không chia sẻ token, PII, secret trong log/ticket không được phép.
- [ ] Không tắt giám sát critical để làm bảng dashboard đẹp.

### Xác minh và hậu sự cố

- [ ] Sau mitigation, đo lại SLI, transaction end-to-end và dữ liệu.
- [ ] Queue/backlog, replication, retry và rủi ro còn lại có owner.
- [ ] Failback có kế hoạch/canary riêng, không trả tải về chỉ vì node xanh.
- [ ] Lịch trực/backup có người nhận alert mới nếu incident kéo dài qua ca.
- [ ] Có nhịp cập nhật và thông tin phân biệt điều biết/chưa biết.
- [ ] Timeline giữ giả thuyết, quyết định và kết quả thử nghiệm trung thực.
- [ ] Có ticket cải tiến runbook, alert, tracing, topology và diễn tập theo failure mode.
- [ ] Postmortem tập trung **điều kiện hệ thống và khả năng ra quyết định**, không đổ lỗi cá nhân.

## Tổng kết

Phân biệt lỗi ứng dụng với lỗi mạng, lưu trữ và lớp điều phối không phải cuộc thi đoán nhanh “đội nào phải sửa”. Cùng một HTTP 503 có thể sinh từ handler ứng dụng, ingress không có target, database I/O suy giảm hoặc deployment không đủ replica. Mấu chốt là **vẽ đường request, biết phép đo nằm ở đâu, đối chứng theo version/zone/vantage point và liên tục cập nhật mức chắc chắn của giả thuyết**.

Quy trình ứng phó đáng tin cậy là **ACK → đo tác động → Incident Command theo severity → chẩn đoán bằng bằng chứng đa tầng → chọn phép thử an toàn → giảm thiểu có guardrail → xác minh end-to-end và dữ liệu → cải tiến runbook/postmortem không đổ lỗi**. Khi bảo toàn ownership, quyền quyết định, thời gian nghỉ của người trực và đường liên hệ dự phòng, đội vận hành có thể giải quyết sự cố phức hợp mà không tạo thêm lỗi do xử lý nhầm tầng.
