# Thiết kế nhóm ECS phục vụ ứng dụng qua load balancer

## 1. Bối cảnh và mục tiêu bài học

Một ứng dụng web chỉ chạy trên **một Elastic Compute Service (ECS)** có thể hoạt động tốt khi thử nghiệm. Nhưng khi số người dùng tăng, việc bảo trì, quá tải CPU, lỗi ổ đĩa hoặc mất một Availability Zone (AZ) có thể làm ứng dụng ngừng phục vụ. Cách khắc phục không đơn thuần là nâng cấu hình một máy lớn hơn: cần thiết kế **nhiều ECS cùng phục vụ một ứng dụng**, có một điểm vào ổn định, tự loại backend lỗi và điều chỉnh số máy khi lưu lượng thay đổi.

Trên **Alibaba Cloud**, mô hình điển hình dùng **Application Load Balancer (ALB)** trước một **server group** gồm các ECS, kết hợp **Auto Scaling (ESS)** để quản lý số lượng máy. Các ECS nằm trong VPC/vSwitch private, dùng RAM role phù hợp, kết nối RDS/Redis/OSS cho dữ liệu và được giám sát bằng CloudMonitor, Simple Log Service (SLS) và ActionTrail.

Bài thuộc chương **Máy chủ ảo ECS** trong module **CLOUD_PROVIDERS_ALIBABA**. Trong bức tranh xây dựng và vận hành ứng dụng Alibaba Cloud từ tài khoản/RAM, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless, sự kiện, bảo mật, mở rộng, giám sát và kiểm soát chi phí, nhóm ECS sau load balancer là kiến trúc nền tảng cho nhiều ứng dụng HTTP/HTTPS.

Sau bài này, bạn có thể:

- Vẽ kiến trúc **ALB → server group → nhiều ECS ở các AZ khác nhau**, cùng các thành phần dữ liệu.
- Phân biệt **ALB**, **NLB**, **CLB**, DNS, server group và Auto Scaling.
- Lập kế hoạch VPC/vSwitch, security group, RAM role, image, bootstrap và cấu hình ứng dụng giống nhau.
- Thiết kế **health check**, readiness, slow start, weight, connection draining và hoạt động chuyển hướng khi backend lỗi.
- Tạo ECS Auto Scaling group có cấu hình mẫu, min/desired/max, scaling rule, warmup và lifecycle hook.
- Tổ chức triển khai ứng dụng không gián đoạn theo *rolling replacement* hoặc nhóm backend blue-green có kiểm soát.
- Thử lỗi ECS, quá tải, lỗi AZ, scale-out/scale-in; phân tích log, chi phí và giới hạn kiến trúc.

**Phạm vi:** bài ưu tiên ứng dụng HTTP/HTTPS trên ECS qua ALB. Các giá trị IP, cấu hình CPU, ngưỡng và chi phí nếu xuất hiện là **giả định để học**, không phải số đo hay báo giá từ một tài khoản Alibaba Cloud thật.

## 2. Vì sao cần nhiều ECS và load balancer?

**Scale up (vertical scaling)** là tăng vCPU/RAM của một ECS; cách này có giới hạn cấu hình, có thể cần thời gian bảo trì và không giải quyết điểm lỗi đơn ở cấp instance. **Scale out (horizontal scaling)** là thêm ECS giống chức năng để chia request; cách này phù hợp nhiều ứng dụng web/API có thể chạy đồng thời.

| Tiêu chí | Một ECS công khai | Nhiều ECS sau ALB |
| --- | --- | --- |
| Điểm vào | EIP/IP hoặc domain trỏ máy | Domain trỏ DNS name ALB; ECS backend dùng private IP |
| Khi ECS lỗi | Ứng dụng ngừng phục vụ | ALB chuyển request mới sang ECS khỏe, nếu còn backend và đủ capacity |
| Khi tăng tải | Nâng cấu hình một máy | Thêm ECS thủ công hoặc bằng Auto Scaling |
| Thay phiên bản | Dễ gián đoạn khi restart process | Có thể thay từng instance hoặc chuyển traffic theo nhóm |
| Phạm vi sự cố | Một máy, có thể một AZ | Có thể phân tán ECS trên nhiều AZ |
| Quản lý state | Dữ liệu/session thường lưu cục bộ | Phải tách state chung ra RDS/Redis/OSS hoặc dịch vụ phù hợp |
| Vận hành | Ít thành phần, nhưng rủi ro SPOF | Nhiều thành phần, cần quan sát và kiểm soát chi phí |

**ALB không tạo ra ECS hoặc tự sửa ứng dụng.** Nó định tuyến request đến backend theo listener, rule, server group và health check. **Auto Scaling không thay ALB**: ESS tạo/xóa ECS và gắn/gỡ backend khỏi server group đã liên kết theo chính sách; ALB mới quyết định nơi chuyển mỗi request.

~~~mermaid
flowchart TB
    U["Người dùng / client"] --> DNS["DNS CNAME: app.example.com"]
    DNS --> ALB["Application Load Balancer: HTTPS 443"]
    ALB --> SG["ALB Server Group: web-api"]
    SG --> A["ECS A: AZ-1, private IP"]
    SG --> B["ECS B: AZ-2, private IP"]
    SG --> C["ECS C: AZ-2, private IP"]
    ESS["Auto Scaling (ESS)"] -. "Tạo/xóa ECS, tự đồng bộ server group" .-> SG
    ESS -. "Scaling configuration + lifecycle" .-> A
    A --> DB["RDS HA: dữ liệu giao dịch"]
    B --> DB
    C --> DB
    A --> CACHE["Redis/session store"]
    B --> CACHE
    C --> CACHE
    A --> OSS["OSS: tệp & nội dung tĩnh"]
    B --> OSS
    C --> OSS
~~~

Sơ đồ thể hiện luồng logic, không có nghĩa mọi lưu lượng ECS→RDS/OSS đi qua ALB. Trên thực tế, ALB nằm ở **đường nhận request từ client**; database, cache và OSS được các ECS gọi trực tiếp theo endpoint và quyền dịch vụ.

## 3. Chọn đúng loại load balancer

Alibaba Cloud cung cấp nhiều loại Server Load Balancer (SLB):

| Loại | Cấp độ | Điểm mạnh | Khi dùng |
| --- | --- | --- | --- |
| **Application Load Balancer (ALB)** | Layer 7: HTTP/HTTPS/QUIC theo hỗ trợ | Host/path forwarding, TLS, server group, health check, WebSocket và các tính năng HTTP | Web, REST API, nhiều hostname, ứng dụng Spring Boot |
| **Network Load Balancer (NLB)** | Layer 4 | TCP/UDP và lưu lượng không cần hiểu URL | Dịch vụ TCP chuyên biệt, gateway/protocol không phải HTTP |
| **Classic Load Balancer (CLB)** | Load balancer thế hệ trước | Hỗ trợ các listener Layer 4/7 theo sản phẩm | Hệ thống cũ hoặc yêu cầu tương thích cụ thể |

Với mục tiêu bài là **ECS chạy ứng dụng web/API**, chọn **ALB** để thực hành. Nếu ứng dụng dùng giao thức TCP thuần như một cổng dịch vụ riêng, hãy đánh giá NLB thay vì ép mọi traffic qua HTTP. Load balancer và server group khác nhau: một ALB có thể có nhiều listener/rule, các rule có thể chuyển đến nhiều server group; cùng một server group chứa nhiều ECS.

**DNS** giúp client tìm điểm vào ALB. DNS không đọc URL `/api/orders`; ALB thực hiện phân luồng HTTP. Để vận hành tên miền riêng trong production, dùng **CNAME** tới DNS name của ALB và certificate hợp lệ; không hardcode public IP của một ECS vào DNS.

## 4. Kiến trúc tham chiếu: ứng dụng web đa AZ

Giả sử doanh nghiệp bán hàng cần một API Java/Spring Boot và giao diện web, dự kiến có hai AZ khả dụng trong cùng Region.

~~~mermaid
flowchart TB
    INTERNET["Internet"] --> DNS["app.example.com"]
    DNS --> LB["ALB Internet-facing: 2 AZ, HTTPS"]
    subgraph VPC["VPC: 10.20.0.0/16"]
      subgraph Z1["AZ-A / vSwitch-app-a 10.20.1.0/24"]
        ECS1["ECS app-a1: :8080"]
      end
      subgraph Z2["AZ-B / vSwitch-app-b 10.20.2.0/24"]
        ECS2["ECS app-b1: :8080"]
      end
      LB --> ECS1
      LB --> ECS2
      ECS1 --> RDS["RDS HA / private endpoint"]
      ECS2 --> RDS
      ECS1 --> REDIS["Redis: session/cache"]
      ECS2 --> REDIS
    end
    AS["ESS scaling group: min=2 desired=2 max=6"] -. "Instance lifecycle" .-> ECS1
    AS -. "Instance lifecycle" .-> ECS2
    CDN["OSS + CDN: static"] -. "Phục vụ assets qua domain riêng nếu thiết kế" .-> INTERNET
~~~

**Thiết kế phân vùng:**

- **ALB** có ít nhất hai AZ/vSwitch được sản phẩm hỗ trợ, dành IP trống cho VIP/local IP. Trong ALB nâng cấp, cần các local IP tại vSwitch để trao đổi với backend; tài liệu khuyến nghị dự phòng ít nhất tám IP cho mỗi vSwitch gắn ALB.
- **ECS backend** nằm ở vSwitch private trong VPC, phân tán AZ; không nhất thiết có EIP riêng. Hai AZ trong hình là ký hiệu logic, không phải tên AZ cố định của Region.
- **RDS/Redis** dùng endpoint private và HA/replica phù hợp; cần kiểm tra kiến trúc riêng của từng dịch vụ và giới hạn AZ.
- **NAT Gateway** chỉ cần nếu ECS private phải tự kết nối Internet để cập nhật gói/tải artifact, và không có đường private/endpoint tương đương. NAT không phải điểm vào HTTP của ứng dụng.
- **ESS** được gắn với ALB server group, tạo ECS theo scaling configuration đã duyệt. ALB kiểm tra khả năng nhận request của backend trước khi phân phối.

**Hai AZ không đồng nghĩa bảo đảm RTO bằng 0.** Nếu một AZ mất, AZ còn lại phải có đủ năng lực chịu tải trong thời gian ESS tạo thêm máy. Cần lập SLO, đo phục hồi và có dự phòng phù hợp.

## 5. Lập kế hoạch mạng và phân quyền

### 5.1. VPC, vSwitch và Security Group

Bảng địa chỉ minh họa:

| Tài nguyên | Ví dụ | Lưu ý |
| --- | --- | --- |
| VPC | `10.20.0.0/16` | Tránh trùng CIDR với VPN/CEN và mạng khác |
| vSwitch AZ-A | `10.20.1.0/24` | ECS và những tài nguyên được hỗ trợ |
| vSwitch AZ-B | `10.20.2.0/24` | ECS tương ứng ở AZ khác |
| Backend service | `TCP 8080` | Không mở công khai cho toàn Internet |
| Health endpoint | `/ready` trên port 8080 | Phải hoạt động từ nguồn probe ALB |
| Admin/SSH | Qua Cloud Assistant/Bastionhost hoặc mạng quản trị | Không mở SSH 22 rộng khắp Internet |
| ALB listener | `HTTPS 443` | Certificate/TLS policy cho tên miền |

**Security group đề xuất**: ALB cho phép client 443 theo mục tiêu public/internal; SG ECS chỉ cho TCP 8080 từ các **local IP hoặc vSwitch CIDR ALB thật sự sử dụng** theo loại instance, cùng cổng health check. Với ALB chưa nâng cấp, tài liệu có nêu nguồn probe từ `100.64.0.0/10`; phải xem loại ALB trên console, không sao chép một rule chung cho mọi hệ thống. Nếu dùng NACL stateless, phải mở luồng đi lẫn trả lời ở các vSwitch liên quan.

Backend phải kiểm tra điều kiện thật: ứng dụng lắng nghe `0.0.0.0:8080` hoặc private IP, chứ không chỉ `127.0.0.1:8080`; host firewall không chặn; VPC route table giữa ALB và ECS đúng.

### 5.2. RAM role cho ECS

Mỗi ECS nên có **instance RAM role** để nhận credential tạm thời khi gọi OSS hoặc các API Alibaba Cloud khác. Quyền ví dụ có thể chỉ cho `oss:GetObject` trên prefix cấu hình hoặc ghi log vào SLS; không đưa AccessKey Secret vào image, user-data, repository hay log.

| Principal | Quyền cần cân nhắc | Điều không nên cấp |
| --- | --- | --- |
| Auto Scaling service role | Tạo/gỡ ECS và gắn server group theo cơ chế ESS | Quyền quản trị tổ chức cho người vận hành ứng dụng |
| ECS instance role | Đọc cấu hình/artifact, ghi log hoặc gọi dịch vụ app cần dùng | `Aliyun*FullAccess` không giới hạn |
| CI/CD deploy role | Tạo image và kích hoạt instance refresh/rolling release theo phạm vi | Quyền tự ý xóa toàn bộ VPC, bucket, RDS |
| Ops/Support | Đọc health/status/log và thao tác bảo trì được duyệt | AccessKey root cố định trên ECS |

Phân quyền RAM quyết định ai được **điều khiển dịch vụ Alibaba Cloud**; security group quyết định traffic mạng; xác thực ứng dụng/RDS quyết định quyền truy cập nghiệp vụ. Ba lớp không thay thế nhau.

## 6. Nhóm ECS phải được cấu hình đồng nhất

Một backend mới chỉ có ích nếu nó chạy cùng phiên bản ứng dụng, cấu hình tương thích và có thể phục vụ request. **Scaling configuration** hoặc **launch template** định nghĩa cách ECS được tạo: instance type/attributes, image, đĩa hệ thống, SG, RAM role, user data, tag và tùy chọn mạng.

### 6.1. Golden image và user data

Hai cách dựng backend:

1. **Golden image / custom image** chứa OS đã cập nhật, runtime, cấu hình cơ sở và có thể bao gồm artifact ứng dụng đã version hóa. Khởi động nhanh, dễ tái lập; cần pipeline vá lỗi và tạo image mới.
2. **Public base image + user data/Cloud Assistant** cài runtime và lấy artifact lúc boot. Linh hoạt nhưng phụ thuộc repo/network và có thể khởi động chậm hoặc không đồng nhất nếu dùng `latest`.

Có thể kết hợp: image chứa JDK và agent quan sát, user data chỉ nhận **version cố định** và thông tin runtime không nhạy cảm. Luôn có **bootstrap timeout**, idempotency và báo trạng thái nếu triển khai lỗi.

Ví dụ cấu hình khai báo **mô phỏng cho bài tập**, không phải một manifest chính thức có thể gửi trực tiếp lên Alibaba Cloud:

~~~yaml
scalingConfiguration:
  name: shop-api-2026-11-r3
  image: custom-image-with-jre-and-app-r3
  vcpu: 2
  memoryGiB: 4
  systemDiskGiB: 40
  network: private-vswitch
  securityGroup: sg-shop-api
  ramRole: ecs-shop-api-role
  appPort: 8080
  healthPath: /ready
  artifactVersion: 2026.11.3
  tags:
    service: shop-api
    environment: production
~~~

**Không lưu DB password, private key hoặc token** trong YAML/image/user data. Lấy secret từ cơ chế quản lý bí mật được phê duyệt, chỉ cấp quyền đọc cho instance role và kiểm tra cách quản lý vòng đời/rotation.

### 6.2. Khi instance mới khởi động

Một chuỗi sẵn sàng hợp lý:

~~~mermaid
sequenceDiagram
    participant E as Auto Scaling
    participant I as ECS mới
    participant L as Lifecycle hook
    participant A as ALB server group
    E->>I: Tạo ECS từ image/scaling configuration
    E->>L: Scale-out hook: Pending Add (nếu cấu hình)
    I->>I: Boot OS, lấy cấu hình, start app
    I->>I: Kết nối RDS/Redis và kiểm tra readiness
    I-->>L: App đã sẵn sàng, hoàn tất hook
    L->>A: Cho phép thêm ECS vào backend group
    A->>I: HTTP health check /ready
    I-->>A: HTTP 200 khi ready
    A->>I: Chuyển request; slow start nếu bật và được hỗ trợ
~~~

Lifecycle hook có thể trì hoãn thêm ECS vào backend trong lúc bootstrap. **Đừng coi hook tự thực hiện triển khai**: cần có OOS/custom automation/agent để chạy công việc và gọi hoàn tất hook khi đủ điều kiện. Timeout phải lớn hơn thời gian boot thực tế nhưng có giới hạn, tránh treo scale-out.

## 7. ALB server group và thuật toán cân bằng

Với ứng dụng HTTP thông thường, tạo một **ALB server group kiểu Server** chứa các ECS trong **cùng VPC với server group**; ALB và backend phải được kết nối theo khả năng sản phẩm hỗ trợ. Trong lab đơn giản, ALB/server group/ESS group nằm cùng VPC.

Một group có backend cùng port `8080` và health path `/ready`. Listener HTTPS 443 forward vào group. Nếu nhiều ứng dụng hoặc phiên bản cần health policy khác, tạo server group riêng.

| Cấu hình | Ý nghĩa | Khuyến nghị mở đầu |
| --- | --- | --- |
| Backend type | ECS/ENI/ECI trong Server group | ECS cho bài thực hành |
| Backend port | Cổng app thực nghe | `8080`, đồng nhất trên tất cả máy |
| Weight | Trọng số phân phối request | Bằng nhau khi các instance đồng hạng |
| Scheduling algorithm | Thuật toán điều phối request | Chọn theo thời lượng request và profile tải, kiểm thử trước |
| Health check | Kiểm tra server sẵn sàng | `/ready`, HTTP 200, timeout hợp lý |
| Sticky session | Cố gắng giữ client về cùng backend | Tránh trừ khi nghiệp vụ bắt buộc |
| Slow start | Tăng dần lưu lượng tới backend mới | Cân nhắc cho Java app cache/JIT nóng máy |
| Connection draining | Giữ kết nối cũ trong một khoảng khi loại backend | Bật khi cần graceful deploy, edition hỗ trợ |
| Cross-zone load balancing | Chuyển traffic giữa backend các AZ | Mặc định có thể bật; kiểm tra chi phí/latency và phân bổ |

ALB có hành vi **fail-open** khi **tất cả** backend trong một server group cùng unhealthy: vẫn có thể chuyển request tới chúng thay vì tuyệt đối ngừng chuyển. Không coi toàn bộ group Unhealthy là bằng chứng request chắc chắn sẽ bị chặn. Cần alert, xử lý sự cố và đủ năng lực ở nhiều AZ. ALB ưu tiên server healthy khi vẫn còn backend khỏe.

**Slow start, connection draining và cross-zone behavior** phụ thuộc ALB edition, server group type và cấu hình. Tài liệu hiện hành nêu connection draining cho Standard và WAF-enabled Server groups; không giả định Basic hay mọi edition đều có.

## 8. Health check: thành phần quyết định HA

Một ECS **Running** chưa chắc ứng dụng **Ready**. Ví dụ JVM đang khởi động, database connection pool chưa tạo, migration chưa xong hoặc app đang trả HTTP 500. Vì thế cần ba mức kiểm tra:

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| ECS instance status | Máy có ở trạng thái Running và qua kiểm tra hạ tầng không? | Health check của Auto Scaling ở mức instance |
| ALB target health | HTTP/TCP backend có nhận request đúng port, path và status không? | `GET /ready` → 200 |
| Application end-to-end | Người dùng thực sự đặt hàng/đọc dữ liệu thành công không? | Synthetic check từ ngoài qua HTTPS/DNS |

### 8.1. Tách liveness và readiness

- **Liveness** (`/live`): process còn hoạt động; không nên phụ thuộc quá sâu vào RDS/third party đến mức lỗi tạm thời làm app liên tục bị restart.
- **Readiness** (`/ready`): app đã đủ điều kiện nhận traffic mới; có thể kiểm tra những phụ thuộc thiết yếu và trạng thái bảo trì.
- **Business health**: giao dịch giả lập hoặc truy vấn chỉ đọc đi qua toàn bộ stack, chạy riêng với ngưỡng cảnh báo và không nhất thiết là health probe có tần suất cao.

Ví dụ Spring Boot Actuator trong lab (chỉ mô tả ý định, cần cấu hình security và probe URL thực tế):

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
~~~

Với cấu hình Actuator probes, các đường dẫn thường là `/actuator/health/liveness` và `/actuator/health/readiness`, **không mặc nhiên là `/ready`**. Muốn ALB gọi `/ready`, ứng dụng phải tự cung cấp endpoint hoặc cấu hình probe path tương ứng. Chỉ nhận HTTP 200 khi instance thật sự đủ điều kiện phục vụ. Các nhóm dependency cần được chọn cẩn thận để không gây hiệu ứng “toàn bộ máy mất readiness” khi một dependency phụ gặp sự cố nhẹ.

### 8.2. Tham số health check

| Tham số | Ý nghĩa | Lỗi nếu cấu hình sai |
| --- | --- | --- |
| Protocol | HTTP, HTTPS, TCP tùy group/edition | Dùng HTTP probe vào HTTPS port gây 400/timeout |
| Method | HEAD/GET | Backend chỉ hỗ trợ GET nhưng ALB gửi HEAD → 405 |
| Host header | Tên host dùng trong probe | Virtual host backend trả 404/403 nếu thiếu Host |
| Path | Ví dụ `/ready` | Sai path → 404 |
| Port | 8080 hoặc dedicated health port | Port không lắng nghe |
| Healthy/Unhealthy threshold | Số lần thành công/thất bại liên tiếp | Quá nhạy gây flapping; quá chậm làm tăng thời gian phát hiện |
| Interval/timeout | Chu kỳ và hạn phản hồi | Timeout nhỏ hơn startup/latency bình thường |
| Healthy status code | Thường 2xx/3xx theo cấu hình | Chấp nhận 4xx/5xx có thể che lỗi app |

Một lỗi rất phổ biến: `curl http://127.0.0.1:8080/ready` thành công **trên ECS**, nhưng ALB báo Unhealthy vì app chỉ bind localhost. Phải kiểm tra **private IP:port**, SG, local IP của ALB, NACL và host firewall.

**Cẩn trọng với nguồn probe:** ALB nâng cấp dùng local IP thuộc vSwitch, ALB đời trước có thể dùng `100.64.0.0/10`. Không mở `0.0.0.0/0` trên ECS để chữa lỗi health check; xác định đúng nguồn và chỉ mở phạm vi cần thiết.

## 9. Auto Scaling (ESS): quản lý số lượng ECS

**ECS scaling group** là tập ECS được Auto Scaling quản lý theo cấu hình và giới hạn công suất. Khi gắn **ALB server group** vào scaling group, những ECS do ESS thêm/bớt có thể được tự đồng bộ vào backend group; người vận hành không phải đăng ký thủ công từng ECS mới.

Một scaling group VPC-based phải cùng **VPC với ALB server group** khi dùng liên kết kiểu này, và server group ở trạng thái khả dụng. Hãy kiểm tra điều kiện API/console của phiên bản ESS thay vì mặc định có thể gắn tùy ý các VPC khác nhau.

### 9.1. Ba giá trị số lượng không giống nhau

| Tham số | Vai trò | Ví dụ lab |
| --- | --- | ---: |
| **Minimum instances** | Số ECS tối thiểu ESS cố duy trì | 2 |
| **Desired capacity** | Mục tiêu số ECS hiện hành (với chế độ sử dụng desired capacity) | 2 |
| **Maximum instances** | Trần số lượng để ngăn scale quá mức | 6 |
| **Instance configuration** | Mẫu image/instance type/SG/role/disk/user data | `shop-api-2026-11-r3` |
| **vSwitches** | Những subnet/AZ được chọn để tạo ECS | AZ-A và AZ-B |
| **Health check mode** | Chỉ xét trạng thái instance hay tích hợp ALB/NLB health | Chọn theo rủi ro và sản phẩm |
| **Scaling rule** | Cách quyết định thay đổi số ECS | Target tracking CPU hoặc ALB QPS per backend |

`desired=2` không có nghĩa một cặp ECS nhất định luôn tồn tại. Khi instance lỗi hoặc scale-in/refresh, ESS có thể thay bằng ECS mới với instance ID và private IP khác. Vì vậy không hardcode IP ECS trong app, DNS hoặc whitelist DB; dùng mô hình endpoint/quyền phù hợp.

### 9.2. Chính sách mở rộng theo tải

Các lựa chọn thường gặp:

- **Scheduled scaling:** tăng trước khung giờ chương trình, giờ sale hoặc batch job đã biết.
- **Simple/step scaling:** khi CloudMonitor vượt ngưỡng, thêm bớt số instance cố định hoặc theo bậc.
- **Target tracking:** tự điều chỉnh để duy trì metric gần giá trị mục tiêu, ví dụ CPU trung bình hoặc **ALB QPS per Backend Server**.
- **Predictive scaling:** cân nhắc khi có mẫu lưu lượng có tính chu kỳ, sau khi đủ dữ liệu.

**Không chỉ dựa vào CPU** nếu API bị nghẽn vì DB, connection pool hoặc I/O. Một ứng dụng CPU 25% vẫn có thể trả 504 khi database quá tải; scale thêm ECS có thể làm RDS chịu thêm kết nối. Phải đo RPS, p95 latency, error rate, DB saturation và request queue cùng lúc.

### 9.3. Warmup, cooldown và lifecycle hooks

- **Warmup:** ECS mới cần thời gian khởi động app, chuẩn bị connection pool, làm nóng cache. Với target tracking, instance warmup giúp tránh đưa số liệu của máy chưa sẵn sàng vào phép tính scale.
- **Cooldown:** khoảng thời gian điều tiết sau hoạt động scale để tránh dao động liên tục.
- **Lifecycle hook scale-out:** tạm dừng trước khi ECS mới chính thức tham gia backend, chạy/bootstrap/kiểm tra app.
- **Lifecycle hook scale-in:** tạm dừng khi sắp gỡ ECS để xử lý request đang chạy, flush log hoặc bảo toàn tác vụ.
- **Connection draining tại ALB:** giữ các kết nối cũ theo timeout khi backend bị gỡ; cần phối hợp cùng hook/timeout của ứng dụng.

Không thiết lập timeout bằng cảm tính: đo p99 bootstrap và p99 request duration trong thử nghiệm; cần giá trị đủ dài nhưng không khiến lỗi bị treo kéo dài.

### 9.4. Hai loại health check của ESS

Tài liệu Auto Scaling hiện hành phân biệt:

1. **Instance Status Check:** phát hiện ECS không Running; không biết chắc Java web service đã trả 200 hay chưa.
2. **Load Balancer Health Check:** với lựa chọn hỗ trợ ALB/NLB, dùng health status từ load balancer để đánh giá instance trong scaling group; **CLB không thuộc lựa chọn này** theo tài liệu cấu hình ECS scaling group hiện hành.

Khi ESS dùng load balancer health để thay instance, một lỗi health path cấu hình sai có thể làm **ESS liên tục thay ECS đang khỏe ở mức hạ tầng**. Phải kiểm thử kỹ trên lab, đặt ngưỡng khởi động và đảm bảo health endpoint phản ánh đúng readiness.

## 10. Capacity planning: bao nhiêu ECS là đủ?

Muốn chọn `min/desired/max`, cần xuất phát từ **workload đo được**, không từ số lượng người dùng đăng ký. Một cách ước tính đơn giản cho API đồng nhất là:

\[
N_{\text{needed}} =
\left\lceil
\frac{\text{peak requests/second}}
{\text{measured sustainable requests/second per ECS}\times
\text{target utilization fraction}}
\right\rceil
\]

Giả định load test có kết quả:

- Peak: **1.200 request/giây**.
- Mỗi ECS 2 vCPU/4 GiB xử lý **300 request/giây** tại giới hạn đo được mà vẫn đạt SLO trong bài test.
- Mục tiêu chỉ chạy ở **70%** công suất đã đo để còn headroom.

Khi đó:

\[
N=\left\lceil \frac{1200}{300\times0.70}\right\rceil
=\left\lceil 5.714...\right\rceil=6\text{ ECS}
\]

**Sáu ECS chỉ là kết quả cho giả định trên**, không phải khuyến nghị cố định cho Spring Boot hay Alibaba Cloud. Còn phải tính availability của từng AZ, yêu cầu N+1, p95 latency, tỷ lệ lỗi, giới hạn RDS/Redis và tốc độ scale-out.

### 10.1. Thiết kế dự phòng khi mất AZ

Nếu có **3 ECS tại AZ-A và 3 tại AZ-B**, việc mất AZ-A làm còn 3 ECS. Ở mức 210 request/giây/ECS theo giả định trên, ba máy chỉ xử lý khoảng **630 request/giây** tại mục tiêu headroom, thấp hơn peak 1.200. Muốn chịu mất một AZ **mà không chờ scale-out**, phải provision đủ năng lực ở AZ còn lại, hoặc chấp nhận suy giảm có kiểm soát trong RTO/SLO.

Cân bằng giữa độ sẵn sàng và giá:

| Mục tiêu | Phương án | Đánh đổi |
| --- | --- | --- |
| Tiết kiệm, chỉ cần phục hồi trong vài phút | Min 2, scale dựa metric, nhiều AZ | Có khoảng trễ khi tạo ECS mới |
| Chịu mất một AZ ở peak mà không giảm capacity | Dự phòng đủ ECS tại mỗi AZ | Chi phí nhàn rỗi cao hơn |
| Tải theo lịch bán hàng | Scheduled scale-out trước giờ cao điểm | Phải dự báo và chuẩn bị trước |
| Tải thất thường | Target tracking + warmup + capacity buffer | Có thể gặp thiếu stock/instance quota |

**Scale-out không tức thời.** Thời gian khởi tạo instance, image download, bootstrap, init app, health check và thêm backend là phần phải đo trong thử nghiệm tải thật.

## 11. Cấu hình ALB listener và đường đi request

Với ứng dụng web, tạo **HTTPS listener :443** gắn certificate phù hợp `app.example.com`; nếu bật HTTP :80, cấu hình redirect sang HTTPS theo yêu cầu. Tại listener, default rule forward tới `sg-shop-api`.

Nếu một ALB phục vụ nhiều ứng dụng:

| Priority ví dụ | Host | Path | Server group |
| ---: | --- | --- | --- |
| 10 | `api.example.com` | `/v2/*` | `sg-api-v2` |
| 20 | `api.example.com` | `/v1/*` | `sg-api-v1` |
| 30 | `app.example.com` | `/*` | `sg-shop-web` |
| Default | Không khớp | Bất kỳ | Fallback an toàn |

ALB xét rule theo priority và condition. Với một nhóm ECS thuần backend, chỉ cần **một default server group** để đơn giản; thêm nhiều group/rule khi có nhu cầu thực. **Đừng đặt backend quản trị làm default** cho mọi Host không xác định.

### 11.1. Client IP và proxy headers

Khi ALB terminate HTTPS và forward HTTP tới backend, backend có thể thấy IP của ALB, không phải IP client gốc. Để ghi log/audit, dùng các header được sản phẩm hỗ trợ như **X-Forwarded-For** và **X-Forwarded-Proto**, nhưng chỉ tin header từ chuỗi reverse proxy được bảo vệ. Nếu ECS vẫn có cổng mở trực tiếp cho Internet, client có thể tự giả header.

### 11.2. Session, cookie và request state

Với hai ECS A/B, nếu người dùng đăng nhập trên A rồi request tiếp theo đến B, dữ liệu session lưu **trong RAM của A** không tồn tại trên B. Các giải pháp:

- Sử dụng session/token có thể xác minh đồng nhất và không dựa vào bộ nhớ cục bộ.
- Lưu server-side session trong Redis được quản lý, có TTL và mô hình HA.
- Lưu tệp người dùng trong **OSS**, không lưu trên disk chỉ tồn tại ở ECS.
- Dùng sticky session nếu thật sự cần cho hệ thống cũ, nhưng đó **không phải giải pháp HA đầy đủ**: khi A lỗi, B vẫn cần đọc được state.

WebSocket/long polling cần kiểm tra timeout, kết nối dài và **draining**; khi nâng cấp, phiên đang mở có thể bị đóng theo timeout. Thiết kế client reconnect, idempotency và lưu trạng thái ngoài node.

## 12. Triển khai phiên bản mới không gián đoạn

Chỉ có nhiều ECS chưa đủ cho deploy an toàn. Một lệnh restart ứng dụng trên **tất cả ECS cùng lúc** vẫn làm ngừng dịch vụ. Cần cơ chế đưa từng máy vào/ra vòng phục vụ.

### 12.1. Rolling replacement bằng Auto Scaling

Một luồng thực tế:

1. Build artifact và tạo **custom image mới** có version rõ ràng; chạy test bảo mật và thử khởi động.
2. Tạo **scaling configuration mới** tham chiếu image đó.
3. Chạy **instance refresh** cho ECS scaling group nếu điều kiện nhóm hỗ trợ.
4. Giới hạn tỷ lệ replacement theo batch, duy trì đủ số ECS Healthy.
5. ECS mới khởi động, hook/readiness và ALB health check thông qua; sau đó ECS cũ được gỡ dần.
6. Giám sát p95 latency, lỗi 5xx và khả năng kết nối database. Khi vượt ngưỡng, dừng rollout, xử lý/rollback về image cũ theo cơ chế được hỗ trợ.

**Instance refresh** khác với sửa code trực tiếp trên ECS: refresh tạo instance mới theo image/scaling configuration rồi thay máy cũ theo đợt. Tài liệu có ràng buộc về loại scaling group và chế độ reclaim; cần kiểm tra trước khi chọn.

~~~mermaid
sequenceDiagram
    participant CI as CI/CD
    participant ESS as ESS instance refresh
    participant OLD as ECS v1
    participant NEW as ECS v2
    participant LB as ALB
    CI->>ESS: Yêu cầu refresh sang image v2
    ESS->>NEW: Tạo/khởi động ECS mới
    NEW-->>ESS: Readiness đã đạt
    ESS->>LB: Đưa ECS v2 vào server group
    LB->>NEW: Health check → Healthy
    ESS->>LB: Gỡ ECS v1 theo kế hoạch
    LB->>OLD: Connection draining cho request cũ
    ESS->>OLD: Hết thời gian drain/hook → dừng và release
~~~

Thứ tự chi tiết phụ thuộc cấu hình ESS/ALB; sơ đồ thể hiện **mục tiêu vận hành**, không cam kết callback tự xảy ra cho mọi edition.

### 12.2. Blue-green hoặc canary

Khi cần rollback nhanh, có thể duy trì **hai server group** `sg-blue` và `sg-green` với hai tập ECS đã chuẩn bị. Chỉ đổi forwarding rules hoặc dùng **weighted forwarding** trên listener nếu edition hỗ trợ để chuyển dần request.

| Chiến lược | Cách dùng | Rủi ro cần xét |
| --- | --- | --- |
| Rolling | Thay ECS từng đợt trong cùng scaling group | Version mixed một thời gian; migration DB phải backward compatible |
| Blue-green | Hai tập ECS độc lập, chuyển từ blue sang green | Tốn gấp capacity trong thời gian chuyển; cần tránh state nằm trên node |
| Canary | Một phần request vào green để quan sát | Dùng weighted rule/phiên bản riêng; đo kết quả theo version |

**Không chạy database migration phá tương thích trước khi toàn bộ bản cũ ngừng dùng schema cũ.** Dùng expand-and-contract migration và phương án rollback dữ liệu phù hợp.

## 13. Mối quan hệ với RDS, Redis, OSS và các dịch vụ khác

Scale số ECS cũng làm thay đổi tải lên hệ thống phụ thuộc:

| Phụ thuộc | Nguy cơ khi thêm ECS | Thiết kế giảm rủi ro |
| --- | --- | --- |
| **RDS** | Mỗi instance tạo connection pool mới; dễ vượt max connections | Giới hạn pool/node, theo dõi query latency, nâng DB đúng kế hoạch |
| **Redis** | Nhiều request đồng thời, cache stampede | TTL, giới hạn concurrency, HA/failover, bảo vệ cache miss |
| **OSS** | Backend ghi cùng object key, cấu hình credential không đồng nhất | Key namespace theo tenant/request, quyền RAM tối thiểu, idempotency |
| **External API** | Nhiều ECS làm vượt quota/rate limit | Circuit breaker, retry có backoff, global rate limit |
| **Message queue** | Có nhiều consumer cùng xử lý job | Consumer group, idempotency, visibility timeout phù hợp |
| **Scheduled task** | Cron chạy ở mọi ECS gây nhân đôi giao dịch | Dùng scheduler tập trung, distributed lock/leader election |
| **Local disk** | File/log mất khi ECS bị release | OSS, SLS, external storage, immutable replacement |

Một thiết kế scale tốt cần **stateless ở request path** hoặc biết cách externalize state. Cần kiểm tra cả ứng dụng có thể chạy hai phiên bản song song trong đợt rolling deployment hay không.

### 13.1. Readiness và phụ thuộc database

Đừng cho readiness kiểm tra một câu SQL nặng lặp lại từ hàng trăm ECS mỗi vài giây: health check có thể trở thành nguồn tải gây lỗi DB. Chỉ kiểm tra phụ thuộc tối quan trọng bằng phép nhẹ, cache trạng thái hợp lý và có synthetic check riêng cho giao dịch đầy đủ.

## 14. Bảo mật nhóm ECS sau ALB

| Rủi ro | Biện pháp |
| --- | --- |
| ECS mở EIP/port ứng dụng ra Internet | Dùng private backend; inbound SG chỉ từ nguồn ALB cần thiết |
| Truy cập SSH quản trị quá rộng | Dùng Bastionhost/Cloud Assistant, MFA, log thao tác, IP/mạng quản trị được duyệt |
| Secret trong image/user data | Instance RAM role + kho bí mật được phê duyệt; rotation và kiểm toán |
| Client giả X-Forwarded-For | Chỉ tin ALB/proxy chain hợp lệ; không cho bypass backend |
| HTTP truyền mật khẩu | HTTPS listener với certificate/TLS policy phù hợp; cân nhắc HTTPS backend |
| DDoS/bot và request độc hại | WAF, rate limiting, CloudMonitor, kiểm soát app |
| Một ECS bị xâm nhập có quyền quá rộng | RAM least privilege, SG egress tối thiểu, patch OS, container/process isolation |
| Health endpoint lộ dữ liệu nội bộ | Trả status tối giản, không xuất secret/stacktrace, kiểm soát đường vào |
| Rollout image không tin cậy | Kiểm tra provenance, scan image, cập nhật định kỳ, rollback |
| ECS hết hạn hoặc cấu hình lệch | Dùng IaC/template, immutable instance và chính sách drift detection |

ALB không thay cho **authentication/authorization** của ứng dụng. Admin URL nằm trên một host/path riêng vẫn cần login, RBAC và hạn chế truy cập. Nếu app dùng RDS/OSS, tiếp tục áp dụng chính sách dữ liệu theo account, Region và yêu cầu tuân thủ.

## 15. Quan sát hệ thống và SLO

Nên đo các chỉ số từ **ba phía**: client → ALB, ALB → backend, và ESS/host:

| Thành phần | Chỉ số | Câu hỏi |
| --- | --- | --- |
| ALB | Request count, QPS, HTTP 4xx/5xx, latency, new/active connections | Người dùng có truy cập được không? |
| ALB server group | Healthy/unhealthy count, backend response time, status | Có đủ ECS đang nhận traffic? |
| ECS | CPU, memory (agent), disk, network, OS health | Máy có quá tải hoặc thiếu tài nguyên? |
| ESS | Current/desired/min/max, scaling activities, failed actions, warmup | Có tạo/gỡ đúng số lượng và thời điểm? |
| App | p50/p95/p99, error rate, queue length, GC pauses, thread pool | Vì sao request chậm dù CPU thấp? |
| RDS/Redis | DB connections, query time, CPU, lock/contention, cache hit ratio | Scale app có làm hỏng backend dữ liệu? |
| Cost | ECS hours, ALB LCU, EIP/traffic, SLS logs, RDS | Chi phí mỗi giao dịch có hợp lý? |

**CloudMonitor** và agent có thể cung cấp ECS metrics, ALB/ESS metrics và alert; **ALB access logs vào SLS** cho biết HTTP Host/URI, status, upstream status và latency tùy cấu hình; **ActionTrail** giúp truy nguyên người đã sửa security group, server group hoặc scaling configuration khi sự kiện được ghi nhận.

**Đề xuất SLO minh họa**: trong các giờ cao điểm, API đạt 99,9% request thành công và p95 latency dưới 500 ms. Đây chỉ là mục tiêu giả định; cần định nghĩa tập request, lỗi client 4xx có tính thất bại hay không, cách tính theo khoảng thời gian và budget rủi ro để đưa vào giám sát.

### 15.1. Alert tối thiểu

- **Healthy ECS count** giảm dưới ngưỡng vận hành trong một khoảng thời gian.
- ALB 5xx và backend 5xx tăng; p95 latency vượt SLO.
- ESS scale-out thất bại vì hết quota/IP/stock hoặc nhiều instance không Ready.
- ECS CPU/memory/disk bất thường, OOM/restart tăng.
- RDS connection saturation hoặc query latency tăng ngay sau scale-out.
- Chi phí ECS/ALB/traffic tăng vượt dự toán.

Không cảnh báo chỉ theo mỗi CPU cao. Hãy kết hợp tín hiệu có tác động đến người dùng và những cảnh báo phòng ngừa.

## 16. Chi phí của một nhóm ECS có load balancer

Chi phí mô hình có các thành phần:

~~~text
Monthly application infrastructure cost ≈
    Σ(ECS instance-hours × price per instance-hour)
  + disks and snapshots
  + ALB instance fee + ALB LCU fee
  + internet EIP/bandwidth or traffic fees
  + NAT / cross-zone traffic if incurred
  + RDS / Redis / OSS / CDN
  + SLS log storage and monitoring
  + deployment and operating overhead
~~~

**Không dùng công thức để dự đoán hóa đơn tuyệt đối**; đơn giá thay đổi theo Region, instance family, billing method, lưu lượng và gói cam kết. ALB có chi phí theo capacity unit/LCU; Auto Scaling chỉ điều chỉnh số ECS, **không tự giảm phí RDS, ALB hay những tài nguyên không scale theo**.

| Lựa chọn | Lợi ích | Đánh đổi |
| --- | --- | --- |
| **Pay-as-you-go ECS** | Co giãn, trả theo sử dụng | Giá đơn vị có thể cao hơn cam kết |
| **Subscription/Savings Plans/Reserved** theo hỗ trợ | Tốt cho baseline ổn định | Cần cam kết, theo dõi utilization và khả năng áp dụng |
| **Spot ECS** | Giảm chi phí workload chịu gián đoạn | Có thể bị thu hồi; không đặt toàn bộ capacity quan trọng trên Spot |
| **Schedule scaling** | Có capacity trước giờ cao điểm, giảm giờ nhàn | Phụ thuộc dự báo lịch |
| **Target tracking** | Phản ứng theo tải | Nếu metric sai có thể scale liên tục hoặc không đủ |
| **ALB dùng chung nhiều service** | Giảm số điểm vào, quản trị tập trung | Thêm rủi ro dùng chung, policy và quota/LCU tăng |
| **OSS/CDN phục vụ static** | Giảm tải ECS và băng thông origin | Cần cache-control, policy và chi phí CDN |

**FinOps:** gắn tag `service`, `env`, `owner`, `cost-center` cho ECS, ALB, server group, disks và logs. Đặt budget/alert; ghi chi phí khi tăng `maxInstances`, đổi instance family hoặc bật log retention dài hạn.

## 17. Lab 1: hai ECS phục vụ một ứng dụng qua ALB

**Mục tiêu:** tự tạo hai ECS ở hai AZ, chạy một web service lab giống nhau, đặt sau ALB và xác minh khi một máy lỗi thì máy còn lại nhận request. Lab dùng account/sandbox đã được phép; không thực hiện trên production.

### 17.1. Chuẩn bị

1. Tạo một VPC `vpc-shop-lab`, hai vSwitch ở hai AZ được ALB hỗ trợ, CIDR không chồng lấn.
2. Tạo SG backend chỉ mở **TCP 8080** từ local IP/vSwitch CIDR của ALB theo cấu hình thật. Giới hạn cổng quản trị.
3. Tạo hai ECS (ví dụ mỗi máy 2 vCPU/4 GiB; kích thước chỉ giả định), cùng image, cùng ứng dụng lab, private IP, một máy mỗi AZ.
4. Trên mỗi ECS, chạy dịch vụ web thật có endpoint `/ready` trả 200 và endpoint `/` trả tên node dạng vô hại để biết backend nào phục vụ.
5. Nếu dùng domain public, chuẩn bị domain thuộc quyền quản lý và certificate; nếu chưa có, chỉ kiểm thử trong phạm vi được phép bằng EIP ALB cho HTTP lab.

Ví dụ cấu hình Nginx tối giản trên **backend lab**, không phải cấu hình ALB:

~~~nginx
server {
    listen 8080;
    server_name _;

    location = /ready {
        default_type text/plain;
        return 200 "READY\n";
    }

    location / {
        default_type text/plain;
        return 200 "Hello from lab backend\n";
    }
}
~~~

Muốn phân biệt server trong response, thay nội dung `Hello from lab backend` bằng `Hello from ECS-A` hoặc `ECS-B` trên từng máy. Trong production, cả hai nên chạy **cùng phiên bản artifact**; chỉ nên để tên node trong lab hoặc trong trường quan sát nội bộ, không phát private topology/secret ra công khai.

### 17.2. Tạo ALB

1. Mở **Server Load Balancer → Application Load Balancer**, tạo ALB tại Region/VPC lab, chọn **ít nhất hai AZ/vSwitch** khi sản phẩm hỗ trợ.
2. Chọn **public** cho bài lab Internet-facing được cấp phép, hoặc **internal** nếu kiểm thử qua mạng private.
3. Tạo server group `sg-shop-lab` kiểu **Server**, thêm hai ECS ở port 8080, weight bằng nhau.
4. Cấu hình **HTTP health check** đúng path `/ready`, method GET/HEAD được app hỗ trợ, healthy status 200 và interval/timeout hợp lý.
5. Tạo HTTP listener 80 forward tới `sg-shop-lab`. Nếu cần HTTPS, tạo listener 443 với certificate hợp lệ và redirect 80→443.
6. Vào trang server group xác minh **hai target Healthy** và hai AZ đều có backend.
7. Tạo CNAME `app.lab-example.com` (domain minh họa) tới DNS name ALB thực tế nếu kiểm thử tên miền; không dùng hostname ví dụ làm URL production.

**Lưu ý DNS:** tên miền mặc định ALB mới không nên dùng trực tiếp làm domain trang web. Dùng CNAME sang domain riêng. Nếu test tạm bằng EIP trên lab, phải hiểu đó **không** là thiết kế DNS multi-AZ production.

### 17.3. Kiểm thử đúng backend và lỗi máy

Từ máy client hoặc ECS test có đường mạng đến ALB:

~~~bash
# Thay tên miền bằng domain do bạn kiểm soát.
for i in 1 2 3 4 5 6; do
  curl --connect-timeout 3 --max-time 10 -sS http://app.lab-example.com/
  echo
done

# Từ mạng có quyền truy cập ECS backend (IP ví dụ của lab):
curl -i http://10.20.1.10:8080/ready
curl -i http://10.20.2.10:8080/ready
~~~

**Kỳ vọng:** response qua ALB tới những ECS được phép theo thuật toán điều phối; không nhất thiết xen kẽ A/B tuyệt đối vì connection reuse và scheduling algorithm. Khi **cố ý dừng ứng dụng** trên ECS-A của lab (có quyền và có thể phục hồi), chờ health check chuyển Unhealthy; ALB sẽ gửi request mới tới ECS-B nếu nó Healthy. Khôi phục ECS-A và xác nhận nó qua healthy threshold trước khi trở lại vòng phục vụ.

**Không dừng ECS production hoặc chủ động gây lỗi AZ** để thử bài. Ghi trạng thái trước/sau, thời gian phát hiện, 5xx trong giai đoạn chuyển và hệ quả nếu tất cả backend không khỏe.

## 18. Lab 2: gắn Auto Scaling với ALB server group

**Mục tiêu:** chuyển từ hai ECS thủ công sang nhóm ECS có thể tự tạo/xóa, không phải đăng ký từng node mới vào ALB. Có thể dùng môi trường lab mới thay vì tái sử dụng những instance hiện hữu để tránh thay đổi quyền sở hữu/lifecycle không chủ đích.

### 18.1. Tạo scaling group

1. Mở **Auto Scaling → Scaling Groups → Create Scaling Group** loại **ECS**, chọn VPC `vpc-shop-lab`.
2. Chọn vSwitch ở **cả hai AZ**; xác nhận subnet còn đủ IP và quota ECS.
3. Chọn `min=2`, `desired=2`, `max=6` cho lab, tùy console hỗ trợ trường desired capacity.
4. Chọn phương án health check phù hợp: **Instance Status** trong lab ban đầu hoặc **Load Balancer Health Check** sau khi đã kiểm thử chính xác health path, tùy hỗ trợ sản phẩm và nghiệp vụ.
5. Tạo **Scaling Configuration** dùng cùng image, app port 8080, SG, RAM role, user data/golden image có version.
6. Bật scaling configuration và scaling group. Kiểm tra ESS tạo đủ instance trước khi thử scaling rule.

**Chú ý:** nếu muốn ESS quản lý lifecycle của những ECS được tự tạo, hãy xác nhận cách gỡ/xóa máy khi scale-in. ECS tự tạo thông thường có thể bị **release**. Đừng đặt file dữ liệu không thể khôi phục lên disk của những máy này.

### 18.2. Gắn ALB server group

1. Tại cấu hình scaling group, **Attach ALB Server Group** `sg-shop-lab` theo tính năng tích hợp ESS.
2. Xác nhận VPC của scaling group và server group trùng, server group ở trạng thái khả dụng, account/Region và permission hợp lệ.
3. Nếu group còn chứa hai ECS thủ công từ Lab 1, xử lý **trùng backend** theo kế hoạch migration, tránh có ECS vừa được ESS đồng bộ vừa được add tay không đúng ownership.
4. Thử **manual scale-out** từ 2 lên 3 trong sandbox. Kiểm tra instance mới xuất hiện ở ECS, vào ALB server group và chuyển Healthy sau bootstrap.
5. Giảm desired về 2 và quan sát instance bị gỡ. Nếu có connection draining/hook, kiểm chứng request đang chạy được xử lý đúng thời gian.

### 18.3. Thêm target tracking rule

Ví dụ thiết lập target tracking theo **CPU trung bình 55%** hoặc **ALB QPS per Backend Server** theo mục tiêu đo được. Khi dùng QPS, phải chọn chính xác ALB server group. Warmup đặt theo thời gian bootstrap đo được; min/max giữ giới hạn capacity và chi phí.

Nếu muốn thử scale-out bằng tải giả, chỉ tạo tải **trên ứng dụng lab**, có quyền và giới hạn RPS/thời lượng để không gây tốn phí hay ảnh hưởng dịch vụ khác. Không dùng bài lab như công cụ flood hệ thống public. Sau thử nghiệm, dừng workload và kiểm tra scale-in, billing, còn sót ECS/disk/EIP nào không.

### 18.4. Bảng acceptance test

| Test | Thao tác | Kỳ vọng |
| --- | --- | --- |
| S01 | Tạo scaling group min=2 | Có ít nhất hai ECS theo điều kiện nhóm, đều ở trạng thái hoạt động |
| S02 | Gắn ESS với ALB server group | ECS do ESS quản lý được thêm/gỡ vào backend theo integration |
| S03 | Khởi động ECS mới nhưng app chưa Ready | ALB chưa gửi request mới cho target chưa Healthy |
| S04 | Scale-out lên 3 instance | Backend mới xuất hiện và qua health check |
| S05 | Scale-in về 2 instance | Backend bị gỡ, request cũ được drain khi tính năng hỗ trợ |
| S06 | Một ECS fail readiness | ALB loại khỏi vòng chọn backend mới khi còn máy khỏe |
| S07 | Tất cả backend fail readiness | Có alert; nhận biết hành vi ALB fail-open |
| S08 | Phiên user đi qua nhiều ECS | Session vẫn đúng nếu state externalized |
| S09 | Chạy instance refresh image mới | Duy trì đủ backend khỏe, có khả năng rollback |
| S10 | Mất một AZ trong **mô phỏng được kiểm soát** | Đo SLO/RTO và capacity AZ còn lại, không giả định không gián đoạn |
| S11 | App tăng traffic, RDS saturated | Alert DB hoạt động; không mù quáng scale ECS |
| S12 | Tải kết thúc | ESS điều chỉnh trong giới hạn, không phát sinh máy ngoài kế hoạch |

## 19. Troubleshooting theo triệu chứng

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra |
| --- | --- | --- |
| ALB trả 503 khi mới tạo | Server group rỗng, target không Healthy, listener/rule sai | Server group, listener, target health, default group |
| ECS Running nhưng ALB Unhealthy | App chưa start/bind localhost, probe path/method/Host sai | Curl private IP:port/path, `ss`, app logs |
| Health check 403/404/405 | Auth/path/HTTP method sai | Cấu hình HEAD/GET, Host, endpoint readiness |
| Không kết nối từ ALB đến ECS | SG/NACL/host firewall chặn local IP ALB | Xem local IP trên ALB, SG inbound, route |
| Request rơi vào backend sai | Rule Host/Path priority hoặc default | Listener forwarding rules theo thứ tự |
| Một máy overloaded dù group có nhiều máy | Session affinity, weight khác nhau, slow queries | Server group weights, sticky, app/DB logs |
| ALB Healthy nhưng 502/504 | App xử lý request thật lỗi, timeout hoặc quá tải | ALB upstream status/latency, thread/DB pools |
| Scale-out có ECS nhưng không có backend mới | ESS chưa attach đúng ALB group/VPC, hook treo | Scaling group associations, lifecycle logs |
| ESS không tạo được ECS | Hết quota, thiếu IP, AZ hết stock, image/quyền sai | Scaling activity reason, quota, vSwitch |
| ECS bị thay liên tục | Load Balancer Health Check sai, app boot chậm | ESS health mode, ALB health status, warmup/hook |
| Deploy có lỗi rải rác | Instance mới chưa Ready, quá nhiều ECS thay một lúc | Refresh batch, health, drain, version logs |
| Người dùng mất session sau scale-in | Session chỉ lưu tại node cũ | Redis/stateless token, cookie/session settings |
| Một AZ mất, toàn bộ traffic lỗi | Capacity AZ còn lại thiếu; database cũng mất | AZ placement, RDS HA, load test failover |
| Chi phí tăng bất thường | Scale policy sai, scale-in bị disable, Spot bị thay liên tục | ESS desired/max, activity history, billing/alerts |

### 19.1. Runbook điều tra trong incident

1. Ghi **thời gian UTC, hostname, request URL, mã lỗi, tỷ lệ ảnh hưởng và SLO**.
2. Kiểm tra DNS → ALB listener → forwarding rule → server group đúng mục tiêu.
3. Xem server group có bao nhiêu backend **Healthy/Unhealthy** và phân bố theo AZ.
4. So sánh `ALB 5xx` với `backend/upstream 5xx`, latency, connection count và access logs SLS.
5. Kiểm tra ECS app process, port listen, `/ready`, CPU/memory/disk, GC, error logs; phân loại lỗi máy hay lỗi app.
6. Đối chiếu SG/NACL/host firewall với local IP nguồn ALB, health-check method/path/Host.
7. Nếu instance thiếu, xem ESS scaling activities, min/max/desired, quota, tồn kho AZ và lifecycle hooks.
8. Nếu timeout dù ECS khỏe, xem RDS/Redis/external API; không chỉ tăng ECS.
9. Sửa nhỏ nhất tại đúng lớp; ưu tiên rollback image/rule gần nhất nếu có tương quan thời gian.
10. Kiểm thử lại HTTP thực, sức khỏe backend, scale behavior và bảo toàn session; lưu bằng chứng và postmortem.

## 20. Những sai lầm cần tránh

| Sai lầm | Hệ quả | Thay bằng |
| --- | --- | --- |
| Có hai ECS nhưng nằm cùng một AZ | Mất một AZ làm mất tất cả | Phân tán AZ và kiểm tra capacity |
| Trỏ DNS vào IP của ECS riêng lẻ | Bỏ qua ALB, failover thất bại | CNAME tới DNS name ALB |
| ALB backend dùng EIP công khai | Mở rộng bề mặt tấn công | ECS private và SG nguồn ALB |
| Chỉ kiểm tra ECS Running | Ứng dụng lỗi vẫn có thể nhận request | Readiness/ALB health + synthetic monitoring |
| Health check gọi API có auth/DB query nặng | False unhealthy, quá tải DB | Endpoint nhẹ, ổn định, đúng method |
| Cấp quyền FullAccess cho instance | Một ECS bị lộ quyền quá lớn | Instance RAM role least privilege |
| Lưu session/upload trên disk ECS | Mất dữ liệu khi request sang node khác hoặc scale-in | Redis/OSS/RDS theo loại dữ liệu |
| Tạo thêm ECS bằng tay mãi | Khó duy trì và phân bố khi tăng tải | ESS + image/configuration versioned |
| Dùng target tracking CPU cho mọi loại nghẽn | Không xử lý DB/queue bottleneck | Chọn metric phản ánh bottleneck, đo cả tầng dữ liệu |
| Không có warmup/draining | Request lỗi khi khởi động/tắt node | Lifecycle hooks, readiness, draining |
| Restart toàn bộ backend cùng lúc | Downtime dù có ALB | Rolling/blue-green |
| Bỏ qua ALB fail-open | Tưởng toàn bộ unhealthy sẽ không nhận request | Alert tất cả backend unhealthy và kế hoạch phục hồi |
| Không giới hạn max ECS | Tăng phí hoặc quá tải DB | Min/max, budget, quota và review |
| Test failover bằng cách dừng production | Nguy cơ sự cố thật | Lab/staging và diễn tập được phê duyệt |

## 21. Case study: nền tảng bán hàng trên ECS + ALB

**Bối cảnh giả định:** hệ thống bán hàng phục vụ khách hàng tại Việt Nam, API Spring Boot chạy ECS ở một Region Alibaba Cloud phù hợp yêu cầu dữ liệu. Lưu lượng bình thường 150 RPS, có thể tăng tới 900 RPS vào dịp khuyến mãi. Dữ liệu giao dịch dùng RDS, session/cache dùng Redis, hình ảnh dùng OSS/CDN. Doanh nghiệp muốn hỗ trợ bảo trì từng máy mà không ngừng dịch vụ.

**Quyết định thiết kế:**

1. Một VPC có hai vSwitch app ở hai AZ; ALB public HTTPS là điểm vào. ECS app private.
2. `sg-shop-api` chứa các ECS đồng nhất port 8080, health check `/actuator/health/readiness`.
3. ESS ECS scaling group với hai vSwitch đa AZ, custom image version, instance RAM role, **min=2, desired=2, max=8** làm cấu hình học tập cần hiệu chỉnh qua load test.
4. Target tracking theo QPS/Backend hoặc CPU sau khi kiểm chứng metric nào có quan hệ với độ trễ và tải.
5. Scale-out trước chiến dịch marketing theo lịch; có warmup và alert khi scale-out thất bại.
6. RDS HA, giới hạn connection pool/node, Redis HA cho session; dùng OSS cho upload và SLS cho log.
7. CI/CD tạo image mới, instance refresh theo batch; không deploy bằng SSH trực tiếp lên mọi ECS.
8. Theo dõi ALB 5xx, app p95, Healthy ECS count, RDS connections, ESS activity và giá hạ tầng.

### 21.1. Ma trận lỗi cần diễn tập

| Kịch bản | Tín hiệu mong đợi | Hành động |
| --- | --- | --- |
| Một ECS Java crash | `/ready` lỗi; backend thành Unhealthy | ALB chuyển request sang ECS còn Healthy, ESS thay nếu chế độ health phù hợp |
| Một AZ mất | ECS của AZ đó biến mất/lỗi | AZ còn lại phục vụ trong năng lực dự phòng; ESS khôi phục theo RTO |
| RDS phản hồi chậm | App latency/DB pool tăng, có thể 504 | Điều tra RDS, giới hạn request và tránh scale mù |
| Deploy image lỗi | ECS mới không Ready hoặc 5xx tăng | Dừng refresh, rollback về image cũ |
| Bùng nổ request | QPS/backend và p95 tăng | Auto Scale + buffer trước peak, xác minh DB capacity |
| Thay đổi SG sai | Tất cả health check lỗi | So nguồn ALB local IP, rollback SG đã đổi |
| User mất session sau scale-in | 401/đăng xuất khi đổi ECS | Kiểm tra session store và token, không phụ thuộc node |

**Tiêu chí thành công:** ALB định tuyến đúng, phần lớn sự cố đơn ECS không gián đoạn trải nghiệm vượt SLO, ECS mới tự tham gia server group, phiên người dùng không mất vì thay node, thay phiên bản có rollback, và chi phí nằm trong ngân sách được theo dõi.

## 22. Bài tập tổng hợp

Một ứng dụng API đặt vé nhận tối đa 1.000 RPS. Load test cho thấy một ECS xử lý an toàn 200 RPS ở mức utilization mục tiêu. Khách hàng cần hệ thống phục vụ được khi hỏng một ECS bất kỳ; đồng thời muốn giảm chi phí khi thấp điểm.

**Yêu cầu người học:**

1. Tính số ECS tối thiểu theo mô hình capacity; giải thích vì sao yêu cầu N+1 khiến cần dự phòng thêm.
2. Vẽ VPC/vSwitch hai AZ, ALB public/internal, backend ECS, RDS/Redis/OSS và điểm giám sát.
3. Nêu inbound/outbound SG cho ALB và ECS, phân biệt TLS client→ALB với ALB→ECS.
4. Chọn một ALB server group, health path, method, thresholds và timeout. Nêu vì sao ECS Running không đủ.
5. Thiết kế ESS group `min/desired/max`, instance configuration, target tracking và warmup; ghi giả định bootstrap.
6. Mô tả quy trình scale-out từ 2→4 và scale-in về 2 bằng lifecycle hooks/draining.
7. Mô tả rolling instance refresh thay image, khả năng chạy song song hai schema DB và rollback.
8. Lập 10 acceptance tests: fail ECS, app unhealthy, loss of AZ, DNS/TLS, no backend, misconfigured SG, session continuity, spike load, failed bootstrap, DB saturation.
9. Lập bảng metric & alert, ước lượng tương đối chi phí theo số giờ ECS + ALB LCU + EIP + logs.
10. Giải thích tại sao ALB fail-open và IP của ECS thay đổi không nên bị bỏ qua trong runbook.

**Tiêu chí đạt:** thiết kế không có ECS công khai không cần thiết, đủ dự phòng theo SLO, readiness/health check khớp ứng dụng, ESS gắn đúng server group, state được externalize và có kế hoạch kiểm thử/rollback/cost.

## 23. Câu hỏi tự kiểm tra

**1. Chỉ thêm ECS thứ hai có tự chia traffic không?** Không. Phải có điểm vào và cơ chế định tuyến (ALB), DNS và server group đúng.

**2. ALB và Auto Scaling khác nhau thế nào?** ALB phân phối request tới backend; ESS điều chỉnh số ECS và đồng bộ backend khi cấu hình liên kết.

**3. ECS Running nhưng ALB Unhealthy có mâu thuẫn không?** Không. Máy đang chạy nhưng ứng dụng/port/path có thể chưa Ready hoặc bị firewall chặn.

**4. Vì sao cần ECS ở ít nhất hai AZ?** Để tránh lỗi đơn AZ làm mất toàn bộ các backend; vẫn phải tính AZ còn lại có đủ capacity.

**5. Scale-in có thể làm mất dữ liệu không?** Có nếu dữ liệu chỉ nằm trên disk hoặc bộ nhớ của ECS bị release; phải externalize state.

**6. Vì sao ALB health check có thể khiến Auto Scaling thay nhiều ECS?** Khi chế độ ESS dựa trên health ALB được bật, probe sai có thể khiến toàn bộ máy được đánh giá unhealthy.

**7. Sticky session có thay được Redis session store không?** Không hoàn toàn. Khi backend lỗi hoặc bị scale-in, session cục bộ vẫn biến mất.

**8. Vì sao cần warmup và draining?** Warmup giúp instance sẵn sàng trước khi đóng góp năng lực; draining cho request cũ hoàn tất khi gỡ instance.

**9. Đang gặp DB bottleneck, thêm nhiều ECS có luôn giúp không?** Không; có thể làm tăng connection/query load tới DB.

**10. Hệ thống có hai AZ sẽ luôn sống khi mất một AZ?** Không. Cần năng lực dự phòng, các dịch vụ dữ liệu HA và đã diễn tập khôi phục.

## 24. Tài liệu chính thức Alibaba Cloud

Các liên kết sau hỗ trợ đối chiếu về ECS, ALB và Auto Scaling khi triển khai. Region, edition, quota, API và tên giao diện có thể thay đổi; hãy kiểm tra tài liệu mới nhất cùng tài khoản thực tế:

1. [ECS – Data backup and high availability architecture](https://www.alibabacloud.com/help/en/ecs/user-guide/ecs-data-backup-mechanism-and-high-availability-architecture): nhóm ECS đa AZ, ALB/ESS và dữ liệu HA.
2. [ALB – Quickstart: IPv4 load balancing](https://www.alibabacloud.com/help/en/slb/application-load-balancer/use-an-alb-instance-to-provide-ipv4-services): hai ECS ở hai AZ, server group, ALB listener và DNS.
3. [ALB – Create and manage server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group): backend ECS/ENI/ECI, weight, slow start, cross-zone và connection draining.
4. [ALB – Configure and manage health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check): path, timeout, source IP, fail-open.
5. [ALB – Troubleshoot backend health check failures](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors): lỗi 403/404/405, SG, local IP và quá tải ECS.
6. [ALB – Connection draining](https://www.alibabacloud.com/help/en/slb/application-load-balancer/smooth-transition-of-alb-request-by-connection-graceful-interrupt): graceful removal và giới hạn edition.
7. [ALB – Use Auto Scaling to manage backend servers](https://www.alibabacloud.com/help/en/slb/application-load-balancer/use-a-scaling-group-to-scale-an-alb-instance): liên kết ALB server group với ESS.
8. [Auto Scaling – Create an ECS scaling group](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-an-ecs-scaling-group): VPC/vSwitch đa AZ, min/max, health check mode.
9. [Auto Scaling – Create a scaling configuration](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-scaling-configurations-of-the-ecs-type/): instance types, custom image, RAM role và user data.
10. [Auto Scaling – Attach ALB server groups](https://www.alibabacloud.com/help/en/auto-scaling/developer-reference/api-ess-2014-08-28-attachalbservergroups): điều kiện VPC và server group.
11. [Auto Scaling – Target tracking scaling rules](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/target-tracking-scaling-rules): CPU, ALB QPS/backend, warmup, target metric.
12. [Auto Scaling – Use lifecycle hooks to ensure application availability](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/use-lifecycle-hooks-to-ensure-service-availability): kiểm soát bootstrap và scale-in.
13. [Auto Scaling – Instance refresh](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/instance-refresh): thay image theo batch, giới hạn tính năng.
14. [ECS – Deployment sets](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-43): kiểm soát vị trí ECS để giảm lỗi cùng hạ tầng.
15. [Auto Scaling – Overview](https://www.alibabacloud.com/help/en/auto-scaling/product-overview/what-is-auto-scaling): loại scaling policies và lifecycle.

**Tổng kết:** một nhóm ECS đáng tin cậy không chỉ là nhiều máy phía sau một IP. Kiến trúc hoàn chỉnh phải có **phân tán AZ, private backend, ALB health check đúng, scaling configuration tái lập, ESS có giới hạn, state bên ngoài node, deploy có draining và rollback, quan sát theo SLO và dự toán chi phí**. Khi các phần này được thử cùng nhau, nhóm ECS mới thực sự có khả năng mở rộng và phục hồi.
