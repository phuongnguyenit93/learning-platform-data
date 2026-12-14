# Kịch bản chiếm tài nguyên, đào tiền mã hóa và từ chối dịch vụ

## 1. Vấn đề cần mô hình hóa

Container giúp đóng gói và triển khai ứng dụng nhanh, nhưng tài nguyên vật lý phía dưới vẫn hữu hạn: CPU, bộ nhớ, số tiến trình, dung lượng đĩa, I/O, băng thông mạng, địa chỉ kết nối và khả năng xử lý yêu cầu của các dịch vụ phụ thuộc. Khi kẻ tấn công khai thác một workload hoặc chiếm được quyền điều khiển cluster, họ có thể **biến tài nguyên của tổ chức thành tài nguyên phục vụ mục tiêu của mình**, hoặc cố ý **làm cạn tài nguyên để dịch vụ không còn phục vụ người dùng hợp lệ**.

Trong học phần **Mô hình đe dọa** của **DEVSECOPS_CONTAINER_SECURITY**, ba nhóm kịch bản có liên quan chặt chẽ:

- **Chiếm dụng tài nguyên (resource hijacking / resource abuse):** sử dụng trái phép CPU, RAM, bộ nhớ lưu trữ, mạng, quota hoặc ngân sách cloud. Ví dụ: khởi chạy workload ngoài phạm vi được phép hoặc biến một container bị xâm nhập thành máy thực hiện tác vụ cho kẻ tấn công.
- **Đào tiền mã hóa trái phép (cryptojacking):** một trường hợp điển hình của chiếm dụng tài nguyên, trong đó tài nguyên tính toán bị dùng để đào tiền mã hóa hoặc phục vụ hạ tầng đào. Workload đào có thể cạnh tranh CPU/điện năng với ứng dụng thật, làm tăng chi phí và có thể che giấu sự hiện diện của kẻ tấn công.
- **Từ chối dịch vụ (Denial of Service, DoS):** làm cạn hoặc làm nghẽn tài nguyên để người dùng hợp lệ không truy cập được dịch vụ. **DDoS** là DoS phát sinh từ nhiều nguồn phân tán; không phải mọi DoS đều là DDoS và không phải mọi sự cố quá tải đều là tấn công.

Một cuộc cryptojacking có thể **gây DoS như hệ quả phụ** khi làm cạn CPU hoặc bộ nhớ. Ngược lại, kẻ tấn công DoS có thể chỉ muốn gây gián đoạn, không có mục tiêu kiếm tiền. Phân biệt **mục tiêu**, **điểm xâm nhập**, **cơ chế tiêu thụ tài nguyên** và **tác động** là bước quan trọng khi lập threat model.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định tài sản, tác nhân đe dọa, điểm vào và ranh giới tin cậy liên quan đến tài nguyên container.
2. Phân tích các kịch bản cryptojacking, lạm dụng Kubernetes API và DoS ở lớp ứng dụng/cluster.
3. Phân biệt quá tải hợp lệ, lỗi ứng dụng, noisy neighbor và hành vi tiêu thụ tài nguyên do kẻ tấn công kiểm soát.
4. Thiết kế kiểm soát phòng ngừa, giới hạn tác động, phát hiện và ứng phó cho từng giai đoạn từ build đến runtime.
5. Thực hành quan sát giới hạn CPU/bộ nhớ an toàn trong môi trường lab và đánh giá các bằng chứng sự cố.

## 2. Hệ thống mẫu và ranh giới tin cậy

Xét một dịch vụ đặt hàng chạy trên Kubernetes. Người dùng truy cập qua cổng công khai, dịch vụ xử lý yêu cầu bằng các Pod trên nhiều node, kết nối database/cache và có pipeline CI đẩy image lên registry. Bộ điều khiển cluster có quyền tạo Pod/Job theo khai báo.

~~~mermaid
flowchart LR
    U["Người dùng / nguồn Internet"] -->|"HTTP(S)"| G["Ingress / API gateway"]
    G --> S["Service đặt hàng<br/>các Pod ứng dụng"]
    S --> D["Database / cache"]
    CI["CI runner / build"] --> R["Image registry"]
    R -->|"Pull image"| N["Node / container runtime"]
    AP["Kubernetes API<br/>RBAC + admission"] --> K["Kubelet"]
    K --> N
    N --> S
    S -->|"Egress theo chính sách"| X["Dịch vụ ngoài Internet"]
~~~

Các vùng phải được xem là **khác mức độ tin cậy**:

| Ranh giới | Tài sản/khả năng quan trọng | Điều gì có thể sai? |
|---|---|---|
| Internet → gateway → ứng dụng | Khả năng xử lý request, kết nối, hàng đợi | Lưu lượng/đầu vào bất thường buộc ứng dụng làm quá nhiều công việc |
| Source / CI → image → registry | Tính toàn vẹn artifact, quyền build và push | Image hoặc workflow bị cài thêm tiến trình tiêu thụ tài nguyên |
| Workload → Kubernetes API | Service account token, RBAC | Danh tính của Pod có thể tạo hàng loạt Job/Pod ngoài nhiệm vụ |
| Pod → node/kernel/runtime | CPU, memory, PIDs, disk, network, container runtime | Workload chiếm phần lớn tài nguyên host hoặc thoát khỏi giới hạn dự kiến |
| Namespace / tenant → tài nguyên dùng chung | Quota của cluster, node pool, hệ thống lưu trữ | Một tenant làm ảnh hưởng tenant khác |
| Pod → Internet | Kênh outbound, DNS, proxy | Kết nối tới máy điều khiển, dịch vụ đào hoặc mục tiêu ngoài tổ chức |
| Metrics / audit → đội vận hành | Bằng chứng điều tra và khả năng phát hiện | Không nhìn thấy hành vi xâm nhập hoặc nhầm hoạt động hợp lệ thành tấn công |

**Tài sản cần bảo vệ** gồm: tính sẵn sàng và độ trễ của ứng dụng; CPU/RAM/I/O/băng thông của node; ngân sách cloud; quyền API; registry và chuỗi cung ứng image; dữ liệu và secrets; logs/audit; uy tín dịch vụ. Cryptojacking chủ yếu đe dọa **tính sẵn sàng và chi phí**, nhưng phương tiện chiếm quyền có thể đồng thời đe dọa tính bảo mật và tính toàn vẹn.

## 3. Phân loại tình huống: điểm giống và khác

| Tình huống | Mục tiêu chính | Dấu hiệu có thể gặp | Kiểm soát trọng tâm |
|---|---|---|---|
| Cryptojacking sau khi xâm nhập một Pod | Chiếm CPU/GPU và năng lượng để tính toán ngoài mục đích | CPU cao bền vững, tiến trình lạ, egress bất thường | Vá ứng dụng, non-root, giảm quyền, limit tài nguyên, giới hạn egress, giám sát runtime |
| Tạo Pod/Job/CronJob trái phép | Sử dụng quota cluster, nhân rộng tác vụ | Workload mới không nằm trong release, API audit bất thường, tăng số Pod/chi phí | RBAC tối thiểu, admission, ResourceQuota, LimitRange, audit và kiểm soát danh tính |
| DoS ở endpoint công khai | Giảm khả năng phục vụ của ứng dụng | QPS/latency/error tăng, saturation của thread/DB/connection pool | Rate limiting, timeout, caching, queue/backpressure, WAF/CDN phù hợp |
| Cạn bộ nhớ/PID/disk trong Pod hoặc node | Làm crash/evict Pod, ảnh hưởng node khác | OOMKilled, restart, PID pressure, DiskPressure, eviction | Limit và request phù hợp, giám sát dung lượng, giới hạn log/storage, cô lập workload |
| Noisy neighbor hợp lệ | Không nhất thiết có tác nhân độc hại | Một workload thường lệ tăng tải làm tăng độ trễ nơi khác | Capacity planning, request/limit, quota, phân tách node pool |

**Không suy luận ý đồ tấn công chỉ từ một đồ thị CPU.** CPU cao có thể đến từ batch job được phê duyệt, traffic hợp lệ, vòng lặp lỗi hoặc miner trái phép. Cần đối chiếu dữ liệu triển khai, định danh tiến trình, thay đổi quyền, kết nối mạng, baseline của ứng dụng và lịch sử CI.

## 4. Xây dựng threat model có cấu trúc

Một threat model hữu ích phải trả lời được **ai**, **muốn gì**, **vào bằng cách nào**, **cần điều kiện gì**, **đi qua những ranh giới nào**, **để lại bằng chứng gì** và **chặn tại đâu**.

### 4.1. Tác nhân đe dọa và động cơ

- **Kẻ tấn công Internet:** khai thác lỗ hổng ứng dụng, endpoint xử lý tốn tài nguyên hoặc credential lộ.
- **Kẻ chiếm được danh tính workload/CI:** dùng token sẵn có để khởi chạy tác vụ hoặc đẩy image không được phép.
- **Người dùng/tenant nội bộ có quyền quá rộng:** tạo nhiều workload vượt nhu cầu chính đáng.
- **Tác nhân chuỗi cung ứng:** thay đổi dependency, image, build pipeline hoặc registry artifact trước khi triển khai.
- **Nguồn DDoS phân tán:** tạo lưu lượng lớn về hệ thống mà không nhất thiết chiếm được Pod.

Không phải mọi hoạt động tiêu thụ tài nguyên đều do người ngoài. Phân quyền sai, cấu hình quota thiếu và sai sót vận hành có thể tạo tác động tương tự tấn công.

### 4.2. Chuỗi điều kiện, cơ hội và tác động

Một cách mô hình hóa là tạo **attack tree** ở mức khái niệm:

~~~mermaid
flowchart TD
    A["Mục tiêu: tiêu thụ tài nguyên trái phép<br/>hoặc làm dịch vụ gián đoạn"]
    A --> B["Đường 1: kiểm soát một tiến trình ứng dụng"]
    A --> C["Đường 2: kiểm soát quyền tạo workload"]
    A --> D["Đường 3: kích hoạt xử lý tốn kém từ bên ngoài"]
    B --> B1["Ứng dụng bị khai thác / image bị cài mã độc"]
    C --> C1["RBAC/credential quá rộng<br/>hoặc pipeline bị chiếm quyền"]
    D --> D1["Không đủ rate limit, timeout<br/>hoặc backpressure"]
    B1 --> E["CPU / RAM / disk / egress tăng"]
    C1 --> E
    D1 --> E
    E --> F["Chi phí tăng, độ trễ cao,<br/>OOM, eviction hoặc mất dịch vụ"]
~~~

Đặt thêm một bước cho mỗi nhánh: **điểm nào có thể phá vỡ chuỗi tấn công?** Với nhánh tiến trình: patching, quyền non-root, cgroups và runtime detection. Với nhánh tạo workload: RBAC, token, admission, ResourceQuota. Với nhánh lưu lượng công khai: upstream DDoS protection, ingress rate limit, timeout và giới hạn công việc ở tầng ứng dụng.

### 4.3. Ghi nhận một threat scenario

Mỗi kịch bản nên có tối thiểu các trường sau:

| Trường | Ví dụ |
|---|---|
| Tài sản | CPU node chạy dịch vụ đặt hàng và độ trễ p95 |
| Tác nhân / động cơ | Người ngoài muốn sử dụng compute trái phép |
| Điểm vào | Endpoint ứng dụng có lỗ hổng được khai thác |
| Tiền điều kiện | Workload cho phép thực thi tiến trình ngoài dự kiến; egress mở |
| Chuỗi sự kiện | Xâm nhập Pod → thực thi chương trình không được phép → dùng CPU và egress |
| Tác động | CPU throttling, tăng latency, tăng chi phí, nguy cơ lộ token |
| Phòng ngừa / giới hạn | Vá lỗi, chạy non-root, drop capabilities, limit CPU/RAM, NetworkPolicy, không auto-mount token |
| Phát hiện | Tiến trình bất thường + CPU lệch baseline + kết nối ra ngoài |
| Ứng phó | Cô lập workload, bảo toàn bằng chứng, thu hồi credential, thay image/Pod sạch |
| Chủ sở hữu | App team, platform/SRE, security, incident commander |

Đừng chỉ viết “risk = high” mà không có giả định, tác động và người chịu trách nhiệm.

## 5. Kịch bản A — Cryptojacking sau khi Pod bị xâm nhập

### 5.1. Diễn biến giả định

Một dịch vụ web public có lỗi nghiêm trọng cho phép kẻ tấn công thực thi hành động ngoài phạm vi ứng dụng. Pod chạy bằng tài khoản có nhiều quyền, có thể kết nối outbound tùy ý và không có giới hạn CPU phù hợp.

Chuỗi kịch bản ở mức phòng thủ:

1. Kẻ tấn công tìm được điểm vào trong ứng dụng hoặc dependency.
2. Họ giành khả năng chạy tiến trình trái phép trong phạm vi Pod.
3. Tài nguyên CPU/GPU của Pod được chuyển sang một tác vụ tính toán trái phép; tiến trình có thể giao tiếp với dịch vụ bên ngoài để nhận công việc và gửi kết quả.
4. Container cạnh tranh CPU với ứng dụng; node có thể chịu tải cao, request hợp lệ chậm hơn hoặc thất bại.
5. Nếu ứng dụng có token Kubernetes hoặc mount nhạy cảm, kẻ tấn công có thể cố sử dụng thêm những quyền này, làm tăng phạm vi sự cố.

Không cần mô tả cách triển khai miner để đánh giá kịch bản: điểm quan trọng là **một tiến trình ngoài kế hoạch chạy được, tiêu thụ tài nguyên và duy trì kết nối ngoài phạm vi cho phép**.

### 5.2. Dấu hiệu quan sát

Không có một dấu hiệu đơn lẻ nào chứng minh cryptojacking. Nên kết hợp:

- CPU sử dụng cao liên tục dù lưu lượng request và lịch batch không tăng tương ứng.
- Tên hoặc đường dẫn binary lạ, process tree không phù hợp với image, tiến trình mới sau khi container bắt đầu.
- Kết nối outbound đến endpoint lạ; có thể là giao thức kiểu mining pool/Stratum, nhưng cũng có thể qua proxy hoặc HTTPS thông thường.
- Container có command line, executable, cron hoặc thay đổi filesystem không thuộc release đã phê duyệt.
- Tăng số lượng Pod/CronJob bất thường, nếu đối tượng tấn công có quyền API.
- Số liệu billing hoặc node utilization tăng không giải thích được bởi thay đổi nghiệp vụ.

Một tiến trình có tên giống phần mềm khai thác tài nguyên cũng có thể được đổi tên; chỉ dùng danh sách tên tiến trình hoặc một cổng mạng cố định sẽ bỏ sót nhiều trường hợp.

### 5.3. Điểm cắt chuỗi tấn công

| Thời điểm | Kiểm soát |
|---|---|
| Trước build | Review source, cập nhật dependency, SAST và secret scanning |
| Build và phát hành | Base image tối thiểu, image scan, SBOM, provenance, chữ ký, hạn chế quyền registry |
| Trước khi admission | Chỉ cho phép image/registry/digest được phê duyệt, yêu cầu security context phù hợp |
| Khi khởi chạy | Run as non-root, drop capabilities, no privilege escalation, seccomp, read-only filesystem, giới hạn mounts |
| Khi vận hành | CPU/memory/PID limit, NetworkPolicy egress phù hợp, runtime process monitoring, cảnh báo theo baseline |
| Khi xảy ra sự cố | Bảo toàn dấu vết, cô lập Pod/node tùy mức độ, revoke token, thay workload bằng image tin cậy |

**CPU limit chỉ hạn chế mức CPU được container sử dụng theo cơ chế cgroups**; nó không loại bỏ kẻ tấn công, ngăn mất dữ liệu hay xác định được nguồn xâm nhập. Các giới hạn cần đi cùng kiểm soát danh tính, mạng và quy trình ứng phó.

## 6. Kịch bản B — Lạm dụng quyền Kubernetes để tạo hàng loạt workload

### 6.1. Diễn biến giả định

Một Pod được gán service account có quyền tạo `pods`, `jobs` hoặc `cronjobs` trong namespace, dù nghiệp vụ thực tế chỉ cần đọc một ConfigMap. Token được auto-mount trong Pod; quyền này trở thành tài sản mà tác nhân xâm nhập có thể lạm dụng.

Nếu kẻ tấn công giành được token và cluster thiếu quota/chính sách, họ có thể tạo nhiều workload tiêu thụ CPU hoặc bộ nhớ. Các workload này có thể được scheduler phân bổ lên nhiều node, khiến thiệt hại lan rộng hơn một container đơn lẻ.

**Điểm phân biệt với kịch bản A:** trong kịch bản A, attacker tiêu thụ tài nguyên **bên trong một container bị xâm nhập**; ở đây họ lợi dụng **quyền tạo workload** để gây tải ở phạm vi namespace hoặc cluster.

### 6.2. Tài sản và ranh giới bị vượt

- Ranh giới từ **mã chạy bên trong Pod** sang **Kubernetes API**.
- Quyền của service account đối với Job/Pod, namespace và các controller.
- Ngân sách tài nguyên của namespace và node; nếu có autoscaler, chi phí có thể tăng do node mở rộng.
- Độ tin cậy của manifest và sự tồn tại hợp pháp của workload.

### 6.3. Phòng ngừa và giới hạn tác động

1. **RBAC tối thiểu:** workload không thực sự gọi API thì không cấp quyền gọi API. Tránh Role/ClusterRole có wildcard hoặc quyền create rộng không cần thiết.
2. **Không tự động mount token khi không cần:** dùng `automountServiceAccountToken: false` ở Pod hoặc ServiceAccount phù hợp.
3. **Admission policy:** áp yêu cầu image nguồn tin cậy, quyền container, resource requests/limits và chính sách phù hợp khác.
4. **ResourceQuota theo namespace:** giới hạn tổng requests/limits, số Pod, Job hoặc các loại đối tượng có quota được hỗ trợ, tùy cấu hình.
5. **LimitRange:** cấp giá trị mặc định và đặt ngưỡng min/max cho tài nguyên của container/Pod trong namespace.
6. **Theo dõi Kubernetes audit:** cảnh báo số lượng request create bất thường từ service account, nhất là Job/CronJob hoặc Pod không nằm trong quy trình phát hành.
7. **Giới hạn khả năng tăng quy mô:** kiểm soát node pool, autoscaler, quota cloud và budget alerts.

**ResourceQuota không chặn mọi hành vi lạm dụng.** Nó chủ yếu áp ở cấp namespace và phụ thuộc loại tài nguyên được cấu hình; workload đã được cho phép vẫn có thể làm cạn một phần tài nguyên được cấp, hoặc khai thác lỗ hổng theo cách khác. Nếu không có cơ chế quota chia theo đối tượng và giới hạn runtime phù hợp, chỉ một quy tắc “tổng số Pod” cũng không kiểm soát đủ CPU và bộ nhớ.

## 7. Kịch bản C — DoS và DDoS vào ứng dụng container

### 7.1. Các dạng quá tải

- **Saturation CPU:** một yêu cầu gây xử lý tính toán lớn; nhiều yêu cầu làm hết năng lực xử lý hoặc thread pool.
- **Saturation bộ nhớ:** request tạo đối tượng/buffer lớn, làm tăng garbage collection hoặc chạm memory limit.
- **Cạn kết nối:** quá nhiều kết nối mở hoặc chờ, dẫn đến thiếu connection slot, file descriptor hoặc tài nguyên proxy/backend.
- **Cạn tài nguyên phụ thuộc:** ứng dụng vẫn có CPU nhưng DB connection pool, cache, queue hay dịch vụ bên ngoài bị nghẽn.
- **Saturation mạng:** lưu lượng vào lớn hơn khả năng của đường truyền, load balancer hoặc upstream.
- **Lạm dụng endpoint chi phí cao:** truy vấn phức tạp, tạo báo cáo lớn, xử lý nặng hoặc thao tác không có giới hạn dung lượng/thời gian.

DDoS có thể bắt đầu **ở ngoài cluster**, trước khi request đến Ingress và container. Vì vậy, chỉ đặt CPU limit cho Pod không đủ để bảo vệ băng thông hoặc load balancer trước volumetric attack.

### 7.2. Ví dụ: tấn công làm cạn request worker

Giả sử API cho phép một người dùng yêu cầu xử lý báo cáo tốn 5 giây CPU mà không có timeout hoặc giới hạn đồng thời. Kẻ tấn công lặp lại yêu cầu với tốc độ cao. Khi số tác vụ đang chạy vượt khả năng xử lý, yêu cầu hợp lệ bắt đầu timeout. Autoscaling có thể giúp hấp thụ lưu lượng hợp lệ trong giới hạn, nhưng nếu nguyên nhân là abuse, mở rộng vô hạn sẽ làm tăng chi phí.

Các điểm kiểm soát nên phối hợp:

- **Tại edge:** DDoS protection của nhà cung cấp, rate limiting theo danh tính/IP hoặc tín hiệu phù hợp, WAF khi hiệu quả, giới hạn kích thước yêu cầu.
- **Tại ứng dụng:** xác thực/quota người dùng, timeout, giới hạn concurrency, phân trang, chi phí tối đa cho một yêu cầu, caching, queue có backpressure và hủy tác vụ quá hạn.
- **Tại nền tảng:** request/limit, HPA theo tín hiệu phù hợp, giới hạn scale và ngân sách, phân tách node pool khi cần.
- **Tại phụ thuộc:** connection pool, query timeout, circuit breaker, quota cho queue/DB và bảo vệ tải cho upstream.
- **Giám sát:** QPS, tỉ lệ lỗi, latency p95/p99, hàng đợi chờ, saturation, throttling và số lượng Pod.

Rate limiting và kiểm tra bot có thể gây false positive cho người dùng hợp lệ. Chọn ngưỡng dựa trên traffic thực tế, theo dõi và có cơ chế xử lý ngoại lệ.

## 8. Kịch bản D — Cạn bộ nhớ, PID, đĩa và I/O của node

CPU thường là chỉ số dễ nhìn thấy nhất, nhưng một workload có thể làm hỏng tính sẵn sàng mà không tiêu thụ nhiều CPU.

| Tài nguyên | Kiểu suy giảm | Biểu hiện ở Kubernetes/Linux | Biện pháp chính |
|---|---|---|---|
| **CPU** | Thao tác tính toán lặp hoặc tải quá mức | CPU throttling, latency tăng, node saturation | CPU request/limit phù hợp, ưu tiên traffic, capacity planning |
| **RAM** | Rò rỉ bộ nhớ, dữ liệu lớn, bộ đệm không kiểm soát | OOMKilled, container restart, node MemoryPressure, eviction tùy tình huống | Memory limit/request, giới hạn dữ liệu, profile, alerts |
| **PIDs/threads** | Tạo quá nhiều tiến trình/threads | Không tạo được process mới, cạn PID | PID limit ở runtime/node, giảm quyền và điều tra nguyên nhân |
| **Ephemeral storage** | Log, cache, tệp tạm tăng không giới hạn | DiskPressure, eviction, mất khả năng ghi | Ephemeral-storage request/limit, log rotation, quota lưu trữ, giám sát node |
| **Disk I/O** | Đọc/ghi ồ ạt, khối lượng dữ liệu quá lớn | Latency I/O và dịch vụ phụ thuộc tăng | Quota/IO controls theo nền tảng, workload isolation, capacity planning |
| **Network** | Lưu lượng outbound/inbound bất thường | Băng thông cạn, packet drop, tăng chi phí egress | NetworkPolicy với CNI hỗ trợ, firewall/egress gateway, rate limit ở edge |

**Phân biệt OOMKilled và eviction:** container có thể bị OOM-kill khi dùng bộ nhớ vượt cgroup limit hoặc gặp tình huống OOM; kubelet cũng có thể **evict Pod** khi node thiếu tài nguyên như bộ nhớ hoặc đĩa. Đây là hai cơ chế khác nhau, cần xem `kubectl describe pod` và Events để xác định.

**Requests và limits không đồng nghĩa.** Scheduler dùng **requests** để quyết định vị trí đặt Pod; **limits** giới hạn khả năng dùng tài nguyên theo cơ chế runtime. CPU limit thường gây throttling; vượt memory limit có thể dẫn đến OOM. Nếu tổng requests hợp lệ nhưng limits và workload thực tế vượt khả năng host, node vẫn có thể chịu áp lực tài nguyên.

## 9. Kiểm soát lớp Kubernetes: từ Pod đến namespace

### 9.1. Phòng vệ ở cấp Pod

Ví dụ một phần cấu hình Pod:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: sample-app
  namespace: secure-apps
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.com/team/app@sha256:REPLACE_WITH_APPROVED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
          ephemeral-storage: "64Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
          ephemeral-storage: "256Mi"
~~~

Đây là **mẫu cấu hình để phân tích**, chưa phải manifest có thể chạy nguyên trạng: cần tạo namespace, thay digest thật, bảo đảm ứng dụng hỗ trợ non-root và readonly root filesystem. Đặt request/limit dựa trên đo đạc; limit quá thấp cũng có thể gây DoS do chính cấu hình.

### 9.2. Quota và mặc định ở cấp namespace

`ResourceQuota` giới hạn tổng tài nguyên được yêu cầu trong một namespace; `LimitRange` giới hạn hoặc đặt mặc định requests/limits cho từng container/Pod. Ví dụ cho namespace thử nghiệm:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: devsecops-resource-lab
spec:
  hard:
    pods: "4"
    requests.cpu: "1"
    requests.memory: "512Mi"
    limits.cpu: "2"
    limits.memory: "1Gi"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: devsecops-resource-lab
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "300m"
        memory: "128Mi"
      max:
        cpu: "500m"
        memory: "256Mi"
~~~

ResourceQuota và LimitRange đều hoạt động thông qua admission phù hợp. Để tránh Pod bị từ chối bất ngờ, nhóm vận hành cần kiểm tra cách mặc định request/limit được áp và yêu cầu các workload khai báo tài nguyên rõ ràng.

### 9.3. NetworkPolicy: giới hạn đường đi, không giới hạn băng thông

Một chính sách mặc định chặn mọi egress từ các Pod được chọn có thể giảm đường giao tiếp ra ngoài:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: devsecops-resource-lab
spec:
  podSelector: {}
  policyTypes:
    - Egress
~~~

Áp dụng khi đã lập danh sách egress cần thiết và có thể bổ sung các chính sách allow tới DNS, database, API được phép. **Default deny sẽ chặn cả kết nối hợp lệ** nếu không có ngoại lệ phù hợp. NetworkPolicy chỉ có hiệu lực khi CNI/network implementation hỗ trợ và thực thi; NetworkPolicy chuẩn **không phải công cụ rate limiting** và không tự giải quyết DDoS ngoài cluster.

### 9.4. Các lớp bổ sung

- **Pod Security Admission / policy engine:** ngăn privileged container, hostPath hoặc cấu hình rủi ro theo chính sách; không tự phát hiện mọi hành vi đào tiền.
- **RBAC và service accounts:** thu hẹp quyền truy cập Kubernetes API; tách danh tính CI, controller và ứng dụng.
- **Image verification:** kiểm tra registry/digest, chữ ký/provenance theo chính sách trước admission; đặc biệt hữu ích với nguy cơ supply chain.
- **Node isolation:** dành node pool cho workload nhạy cảm, dùng taint/toleration hoặc chính sách điều phối phù hợp để giảm ảnh hưởng của noisy neighbor.
- **Autoscaling có giới hạn:** đặt min/max replicas và node pool cap; theo dõi ngân sách, vì scale vô hạn dưới lưu lượng lạm dụng có thể biến DoS thành sự cố chi phí.
- **Quota cloud/egress:** kiểm soát resource cấp hạ tầng và cảnh báo chi phí; quota cluster không phải giới hạn ngân sách cuối cùng.

## 10. Thực hành an toàn — Quan sát workload CPU bị giới hạn

Mục đích lab là **tạo tải CPU có thời hạn trên một Job hợp lệ**, quan sát giới hạn cgroups và Kubernetes quota. Lab **không tải hoặc chạy phần mềm đào tiền, không tạo flood vào dịch vụ**.

### 10.1. Điều kiện thực hiện

- Có cluster lab riêng, quyền tạo namespace và Job; chạy trong môi trường được phép.
- Có lệnh `kubectl`; `kubectl top` chỉ hoạt động khi metrics-server hoặc nguồn metrics tương thích khả dụng.
- Chọn namespace mới `devsecops-resource-lab`, không dùng namespace production hay namespace đang có dữ liệu quan trọng.
- Giới hạn workload trong 30 giây và dùng tối đa 200 millicore CPU theo limit minh họa.

### 10.2. Tạo manifest

Lưu đoạn sau thành `resource-lab.yaml` trên máy thực hành:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: devsecops-resource-lab
---
apiVersion: v1
kind: LimitRange
metadata:
  namespace: devsecops-resource-lab
  name: container-defaults
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "300m"
        memory: "128Mi"
      max:
        cpu: "500m"
        memory: "256Mi"
---
apiVersion: v1
kind: ResourceQuota
metadata:
  namespace: devsecops-resource-lab
  name: namespace-budget
spec:
  hard:
    pods: "4"
    requests.cpu: "1"
    requests.memory: "512Mi"
    limits.cpu: "2"
    limits.memory: "1Gi"
---
apiVersion: batch/v1
kind: Job
metadata:
  namespace: devsecops-resource-lab
  name: bounded-cpu
spec:
  backoffLimit: 0
  ttlSecondsAfterFinished: 600
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - 'deadline=$(( $(date +%s) + 30 )); while [ $(date +%s) -lt $deadline ]; do :; done; echo lab-finished'
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "50m"
              memory: "16Mi"
            limits:
              cpu: "200m"
              memory: "64Mi"
~~~

Image `busybox:1.36` là tham chiếu minh họa phục vụ lab; trước khi sử dụng trong quy trình phát hành thật, cần chọn artifact từ registry tin cậy, đánh giá lỗ hổng và pin digest. Công việc thực hành chỉ chạy lệnh shell đếm thời gian, không truy cập Internet và không thực hiện hành vi độc hại. Nếu cluster yêu cầu chính sách registry/ảnh ký khác, dùng image đã được cluster cho phép và có `/bin/sh` cùng `date`.

### 10.3. Áp dụng và quan sát

~~~bash
kubectl apply -f resource-lab.yaml
kubectl -n devsecops-resource-lab get jobs,pods
kubectl -n devsecops-resource-lab top pods --containers
kubectl -n devsecops-resource-lab describe job bounded-cpu
kubectl -n devsecops-resource-lab describe quota namespace-budget
kubectl -n devsecops-resource-lab logs job/bounded-cpu
~~~

Chạy các lệnh quan sát khi Job còn hoạt động. `top` có thể báo không có metrics nếu metrics-server không được cài hoặc Job đã hoàn tất trước khi lấy mẫu. Sau khi Job kết thúc, logs sẽ có `lab-finished`. `describe quota` cho thấy quota đã được đặt; đây **không phải** bằng chứng một cuộc tấn công.

### 10.4. Giải thích kết quả

- **CPU request 50m:** scheduler cân nhắc mức tài nguyên này khi placement; request không phải phần CPU được dành cứng vĩnh viễn.
- **CPU limit 200m:** container bị giới hạn theo cơ chế cgroup, nên không thể tự do lấy toàn bộ năng lực CPU node; hiệu quả và độ trễ đo được phụ thuộc runtime/node.
- **Memory limit 64Mi:** ngăn một container sử dụng bộ nhớ không giới hạn; nếu vượt giới hạn có thể bị OOM-kill.
- **Quota 4 Pod, tổng CPU/memory:** giúp namespace không tăng số Pod/tổng yêu cầu vượt ngân sách đã định.
- **Không mount service account token, non-root, drop capabilities, read-only root:** giảm bề mặt đặc quyền nếu tiến trình có hành vi ngoài kế hoạch.

Để dọn lab, sau khi chắc chắn namespace này chỉ dùng cho bài thực hành:

~~~bash
kubectl delete -f resource-lab.yaml
~~~

Lệnh dọn có thể xóa namespace lab và mọi đối tượng nằm trong namespace đó; chỉ dùng với namespace mới tạo cho thực hành, không dùng trên namespace dùng chung.

### 10.5. Câu hỏi quan sát

1. CPU request và CPU limit có vai trò giống nhau không? Vì sao một Job có thể vẫn chạy chậm dù Pod được schedule?
2. Nếu tạo quá số Pod mà ResourceQuota cho phép, lỗi có xảy ra ở admission hay sau khi container chạy?
3. Nếu ghi log vô hạn lên filesystem, CPU limit có ngăn cạn đĩa không? Cần kiểm soát gì thêm?
4. Nếu Pod không có token Kubernetes, việc ứng dụng bị xâm nhập có tự động cho phép tạo Job mới trong cluster không?
5. Vì sao không thể kết luận “cryptojacking” chỉ từ `kubectl top`?

## 11. Phát hiện và điều tra: tín hiệu nào đáng tin?

### 11.1. Số liệu theo lớp

| Lớp | Metrics / logs hữu ích | Ý nghĩa |
|---|---|---|
| Edge/Ingress | QPS, HTTP 4xx/5xx, latency p95/p99, số kết nối, bytes | Nhận diện áp lực từ bên ngoài và tác động lên người dùng |
| Ứng dụng | Queue depth, worker utilization, DB pool saturation, request cost | Xác định endpoint/công việc gây tải |
| Kubernetes control plane | API audit, create Pod/Job, Deployment revision, admission deny | Xác minh ai đã yêu cầu workload mới và chính sách có chặn không |
| Pod/container | CPU usage, throttling, working set, restart, OOMKilled, process tree | Nhận diện quá tải và thay đổi hành vi trong container |
| Node | CPU/memory pressure, DiskPressure, PID pressure, network I/O | Đánh giá phạm vi lây lan tới workload dùng chung |
| Network / DNS | Egress destinations, tên miền, lưu lượng outbound, proxy logs | Tìm kết nối ngoài mục đích được phép |
| Cloud/registry/CI | Billing, autoscaling events, registry pulls, image digest và build record | Liên hệ thay đổi chi phí với artifact/triển khai |

**Độ tin cậy tăng khi có tương quan:** CPU tăng + request không tăng + xuất hiện executable lạ + egress tới đích không được duyệt + không có deployment hợp lệ là một tín hiệu mạnh hơn CPU tăng đơn lẻ.

### 11.2. Lệnh chẩn đoán Kubernetes

~~~bash
kubectl get pods -A -o wide
kubectl top nodes
kubectl top pods -A --containers
kubectl -n <namespace> describe pod <pod-name>
kubectl -n <namespace> logs <pod-name> -c <container-name>
kubectl -n <namespace> logs <pod-name> -c <container-name> --previous
kubectl -n <namespace> get events --sort-by=.lastTimestamp
kubectl -n <namespace> get jobs,cronjobs,deployments
~~~

Thay các placeholder trước khi chạy. Lệnh `--previous` chỉ có dữ liệu khi container trước đó đã kết thúc và logs còn được giữ. Không mặc định rằng mọi môi trường cho phép `kubectl exec` hoặc thu thập tiến trình trực tiếp: ứng phó sự cố cần tuân theo quy trình lưu bằng chứng và quyền truy cập được phép.

Ví dụ truy vấn Prometheus để xem xu hướng CPU của container, khi môi trường có các metric/label tương ứng:

~~~promql
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{container!="",pod!=""}[5m])
)
~~~

Kết quả có đơn vị tương đương số CPU core được sử dụng trung bình trong cửa sổ đo. Quy đổi và so sánh với CPU limit và traffic baseline của từng workload; tên metric/label có thể khác giữa các cụm thu thập.

### 11.3. Quy tắc cảnh báo mẫu

Không chỉ dựa vào ngưỡng CPU tuyệt đối. Một rule có chất lượng nên xét:

1. **Mức sử dụng và thời gian:** ví dụ CPU cao liên tục 15 phút, loại trừ batch được lập lịch.
2. **Bối cảnh nghiệp vụ:** traffic, request cost, chiến dịch hợp lệ, kế hoạch scaling.
3. **Bằng chứng hành vi:** process start, binary bất thường, egress không thường thấy, token/API use.
4. **Phạm vi ảnh hưởng:** latency khách hàng, OOM/restart, node pressure, chi phí phát sinh.
5. **Hành động định sẵn:** xác minh, phân loại, người nhận cảnh báo và tiêu chí escalation.

Cảnh báo runtime có thể được triển khai qua công cụ quan sát tiến trình/syscall như Falco hoặc Tetragon, kết hợp metrics và audit logs. Cần xây baseline và hiệu chỉnh false positive; eBPF hoặc syscall monitoring không tự cung cấp kết luận hoàn chỉnh về động cơ của một tiến trình.

## 12. Quy trình ứng phó khi nghi ngờ cryptojacking hoặc DoS

### 12.1. Phân loại và xác nhận

Ghi lại thời điểm, namespace, node, Pod UID, container ID, image digest, owner của workload, deployment revision và dấu hiệu bất thường. Xác minh có batch/chiến dịch thay đổi lưu lượng được phê duyệt hay không. Xem đồng thời CPU, request rate, process tree, egress và Kubernetes audit.

**Không tuyên bố bị đào tiền chỉ vì một Pod dùng 100% CPU.** Phân biệt tác vụ hợp lệ, ứng dụng lỗi và hành vi không được phép bằng bằng chứng có thể đối chiếu.

### 12.2. Khoanh vùng tác động

- Với workload có dấu hiệu xâm nhập, cân nhắc chính sách mạng hạn chế egress hoặc cách ly Pod/node theo công cụ nền tảng, sau khi đánh giá ảnh hưởng dịch vụ.
- Với nghi ngờ lạm dụng API, giới hạn hoặc thu hồi credential/service account đã bị ảnh hưởng, thu hẹp RBAC và áp quota/admission.
- Với DoS công khai, phối hợp đội mạng/edge bật rate limiting, bảo vệ DDoS, timeout và bảo vệ backend.
- Với node chịu ảnh hưởng, bảo vệ các workload khác và cân nhắc chuyển workload sạch sang node đáng tin cậy.

`kubectl cordon` chỉ đánh dấu node không nhận Pod mới; **không tự cách ly mạng, không dừng tiến trình đang chạy và không thay thế quy trình cô lập node**.

### 12.3. Bảo toàn bằng chứng

Trước khi xóa Pod hay khởi động lại node (khi tình huống cho phép), thu thập logs, events, trạng thái tài nguyên, container/image metadata, process/network telemetry, Kubernetes audit, CI và registry logs. Ghi lại chuỗi thời gian và ai đã thực hiện thay đổi. Nếu cần forensic image/snapshot, dùng quy trình và công cụ do tổ chức phê duyệt, tránh vô tình làm thay đổi vật chứng.

### 12.4. Loại bỏ nguyên nhân và phục hồi

1. Xác định đường xâm nhập: lỗ hổng ứng dụng, credential, image, registry hay quyền Kubernetes.
2. Vá lỗ hổng, đổi/thu hồi credential có nguy cơ lộ, xử lý image digest bị ảnh hưởng.
3. Rebuild image từ source và builder tin cậy; scan, tạo SBOM, ký/provenance rồi phát hành theo digest.
4. Triển khai Pod mới với policy cứng hơn; không dựa vào việc “dừng miner” trong container đã xâm nhập để coi môi trường sạch.
5. Xác minh không còn Pod/Job/CronJob trái phép, egress bất thường hoặc thay đổi RBAC tồn dư.
6. Theo dõi độ trễ, error rate, tài nguyên, billing và cảnh báo trong giai đoạn hậu sự cố.
7. Điều chỉnh threat model, giảm blast radius và làm post-incident review.

Nếu sự cố đang làm gián đoạn dịch vụ nghiêm trọng, ưu tiên giảm tác động song song với thu thập bằng chứng tối thiểu cần thiết. Quyết định dừng/xóa Pod cần dựa trên mức độ khẩn cấp, RTO và khả năng thu thập forensic của tổ chức.

## 13. Đánh giá rủi ro và ưu tiên kiểm soát

Ví dụ thảo luận định tính cho dịch vụ Internet-facing chạy trên node dùng chung. **Mức độ dưới đây là minh họa với các giả định rõ ràng, không phải điểm số áp dụng cho mọi cluster.**

| Kịch bản | Giả định | Khả năng | Tác động | Ưu tiên đề xuất |
|---|---|---|---|---|
| Cryptojacking trong Pod | Ứng dụng public có lỗ hổng chưa vá; egress rộng, thiếu runtime telemetry | Trung bình | Cao (chi phí, latency, xâm nhập tồn dư) | Cao |
| Lạm dụng tạo Job | Service account có quyền create rộng; thiếu ResourceQuota | Cao | Cao (nhiều node/tenant) | Rất cao |
| DDoS public API | Endpoint chi phí cao; edge không có rate limit/upstream protection | Cao | Cao (mất dịch vụ) | Rất cao |
| Cạn đĩa từ log | Không giới hạn log, không theo dõi ephemeral storage | Trung bình | Trung bình–cao | Cao |
| CPU tăng từ batch hợp lệ | Batch đã được lên lịch và giới hạn bằng quota | Cao về xác suất xảy ra, nhưng không phải tấn công | Phụ thuộc thiết kế | Quản trị capacity và alerting |

Khi ưu tiên, xét thêm: khả năng tiếp cận điểm vào, độ nhạy cảm của workload, quyền service account, bề mặt Internet, độ phủ monitoring, phục hồi, và chi phí thực tế nếu node autoscale. Một hạn chế ở lớp application có thể quan trọng hơn một limit tài nguyên nếu bottleneck là database hoặc Internet edge.

## 14. Bài tập phân tích kịch bản

### Bài tập 1 — CPU tăng nhưng request không tăng

Một Pod dùng 900m CPU liên tục, trong khi QPS ổn định và latency tăng. Sau một đợt deploy, có thêm tiến trình không thuộc danh sách process baseline và lưu lượng outbound mới.

**Yêu cầu:** xác định ít nhất ba giả thuyết, ba bằng chứng cần lấy và ba kiểm soát có thể làm giảm tác động.

**Gợi ý:** giả thuyết gồm batch hợp lệ bị cấu hình nhầm, vòng lặp lỗi, cryptojacking. Kiểm tra image digest và CI, process tree, egress, API audit, metrics. Giảm tác động bằng limit tài nguyên, egress policy, admission/image verification và runtime monitoring.

### Bài tập 2 — Namespace xuất hiện 120 Job

Hệ thống chỉ dự kiến hai Job mỗi ngày, nhưng trong 10 phút có 120 Job mới với cùng một service account. Namespace không có quota.

**Yêu cầu:** liệt kê ranh giới tin cậy bị vượt, cách xác minh danh tính đã tạo Job và kiểm soát tối thiểu cần thêm.

**Gợi ý:** xem Kubernetes audit, service account token, RBAC, nguồn thay đổi manifest và Pod owner reference. Giới hạn quyền create, tắt token mount không cần thiết, dùng admission, ResourceQuota/LimitRange và cảnh báo burst theo API.

### Bài tập 3 — DoS vào endpoint tạo báo cáo

Endpoint tạo báo cáo giữ một worker bận trong nhiều giây. Kẻ tấn công gửi nhiều yêu cầu hợp lệ về mặt cú pháp. HPA tăng số replica, database vẫn quá tải.

**Yêu cầu:** nêu lý do scale Pod không đủ và thiết kế ít nhất bốn điểm kiểm soát.

**Gợi ý:** bottleneck nằm ở phần tính toán và database dùng chung; cần auth quota, giới hạn concurrency, asynchronous jobs, caching, timeout, rate limit ở edge và bảo vệ database.

### Bài tập 4 — Phân biệt OOM và eviction

Một container kết thúc với `OOMKilled`, Pod khác bị evict khi node báo `DiskPressure`. Có nên giải quyết cả hai chỉ bằng tăng CPU limit?

**Gợi ý:** không. Container thứ nhất cần điều tra memory working set, memory limit và logic sử dụng bộ nhớ; trường hợp thứ hai cần điều tra ephemeral storage, log, disk/inode capacity và pressure của node.

### Bài tập 5 — Chọn biện pháp đầu tiên

Một image đã ký, chạy non-root và có CPU limit nhưng Pod vẫn có quyền tạo Job trên namespace. Nhóm vận hành cho rằng workload đã an toàn.

**Gợi ý:** cần rà soát service account/RBAC, quyền tạo workload, quota và audit. Chữ ký và non-root giới hạn các rủi ro khác nhau; chúng không thay quyền API.

## 15. Các ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
|---|---|
| “CPU cao nghĩa là đang đào tiền mã hóa.” | CPU cao là tín hiệu hiệu năng; cần xác nhận tiến trình, nguồn gốc và kết nối mạng. |
| “Đặt CPU limit là chống được cryptojacking.” | Limit giảm phạm vi tài nguyên; kẻ tấn công vẫn có thể duy trì hiện diện, dùng quyền khác hoặc đánh cắp dữ liệu. |
| “ResourceQuota kiểm soát hoàn toàn chi phí cloud.” | Quota cấp namespace không thay hạn mức autoscaling, ngân sách cloud và các dịch vụ ngoài cluster. |
| “NetworkPolicy sẽ chặn DDoS.” | NetworkPolicy kiểm soát lưu lượng Pod theo năng lực CNI; DDoS lớn cần bảo vệ upstream/edge. |
| “Pod Running thì dịch vụ không bị DoS.” | Running không đồng nghĩa Ready hoặc đáp ứng SLO; DB/queue/Ingress có thể đã quá tải. |
| “Container bị OOM và Pod bị evict là cùng một lỗi.” | OOMKilled và eviction có nguyên nhân, điểm quan sát và hành động khắc phục khác nhau. |
| “Chữ ký image ngăn mọi lạm dụng tài nguyên.” | Chữ ký hỗ trợ xác minh artifact theo trust policy; runtime/permission/traffic abuse cần kiểm soát riêng. |
| “Cordon node là đã cô lập hoàn toàn.” | Cordon chỉ ngăn scheduling Pod mới; node và workload hiện có vẫn hoạt động. |

## 16. Checklist threat modeling trước khi triển khai

Đối với mỗi workload container, đội DevSecOps nên trả lời:

- [ ] Workload có endpoint công khai hoặc nhận đầu vào từ nguồn không tin cậy không?
- [ ] Tác vụ nào có thể tiêu thụ CPU/RAM/IO/network bất thường? Có cơ chế timeout, kích thước tối đa và backpressure không?
- [ ] Request/limit CPU, memory, ephemeral storage và PID policy có phù hợp với baseline, SLO và dữ liệu tải thực tế không?
- [ ] Namespace có LimitRange, ResourceQuota và cơ chế quản trị capacity không?
- [ ] Pod có chạy non-root, giảm capabilities, không nâng quyền, hạn chế filesystem/mount và seccomp phù hợp không?
- [ ] Service account có đúng quyền cần thiết? Có thể bỏ việc mount token không?
- [ ] Image đến từ build/registry được phê duyệt, có digest, scan, SBOM, provenance và chính sách chữ ký không?
- [ ] Egress có được kiểm soát theo nhu cầu ứng dụng? Có biết Pod nào đang liên hệ đích Internet nào không?
- [ ] Edge có rate limiting/DDoS protection phù hợp; backend có timeout, quota và circuit breaker không?
- [ ] Có audit create Pod/Job/CronJob, cảnh báo process/egress bất thường và baseline CPU theo workload không?
- [ ] Autoscaling có giới hạn, cảnh báo billing và quy trình ứng phó khi chi phí tăng đột biến không?
- [ ] Khi xảy ra sự cố, đội vận hành có thể truy vết **Pod UID → container ID → image digest → CI run → commit** không?
- [ ] Có runbook để triage, cô lập, giữ bằng chứng, thu hồi credential và triển khai lại workload sạch không?

## 17. Tổng kết

Chiếm dụng tài nguyên, cryptojacking và DoS là những kịch bản khác nhau nhưng có thể hội tụ ở cùng một hậu quả: **mất năng lực phục vụ, giảm hiệu năng, tăng chi phí và mở rộng phạm vi xâm nhập**. Threat model tốt phải xác định **điểm vào, quyền bị lạm dụng, tài nguyên nào bị chiếm, ranh giới tin cậy bị vượt và bằng chứng quan sát được**.

Đặt kiểm soát theo nhiều lớp: bảo vệ source/image/registry từ khi build; giới hạn quyền Kubernetes API và áp admission; cô lập tiến trình bằng quyền Linux và cgroups; kiểm soát egress và lưu lượng từ Internet; theo dõi runtime, tài nguyên, audit và billing; chuẩn bị quy trình ứng phó. Mục tiêu không chỉ là ngăn sự kiện xảy ra, mà còn **giới hạn blast radius, phát hiện kịp thời và phục hồi từ artifact đáng tin cậy**.
