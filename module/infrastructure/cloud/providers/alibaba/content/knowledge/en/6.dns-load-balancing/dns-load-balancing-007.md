# NLB cho kết nối TCP, UDP và tải ở tầng truyền tải

## 1. Bài toán và mục tiêu học tập

Một ứng dụng không phải lúc nào cũng chỉ phục vụ HTTP. Hệ thống có thể cần tiếp nhận kết nối TCP kéo dài từ thiết bị IoT, game server, dịch vụ truyền tệp, message broker hoặc gói UDP từ bộ thu thập telemetry, dịch vụ thời gian thực và một số giao thức mạng. Khi số lượng client tăng, một máy chủ đơn lẻ khó đảm bảo năng lực và khả năng sẵn sàng; đồng thời việc cho người dùng truy cập thẳng IP của từng máy khiến mở rộng và thay thế backend trở nên khó khăn.

**Network Load Balancer (NLB)** của Alibaba Cloud phân phối lưu lượng ở **tầng 4 (transport layer)**, chủ yếu theo thông tin kết nối TCP/UDP và chính sách phân phối tới các backend khỏe mạnh. NLB cung cấp điểm vào ổn định cho dịch vụ, hỗ trợ nhiều vùng khả dụng, cơ chế health check, chọn server group và cấu hình bảo mật phù hợp. Nó không cần hiểu đường dẫn URL hay nội dung nghiệp vụ để chọn server như một bộ cân bằng tải HTTP tầng 7.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học thiết kế và vận hành ứng dụng trên Alibaba Cloud qua tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu, container, serverless và sự kiện; đồng thời phải cân bằng an toàn, khả năng mở rộng, giám sát và chi phí. Bài thuộc chương **DNS và cân bằng tải** này giải thích cách dùng NLB để triển khai dịch vụ **TCP, UDP và TLS trên TCP** trong VPC, từ chọn kiến trúc tới kiểm thử và vận hành.

Sau bài học, người học có thể:

- Giải thích được NLB hoạt động ở tầng 4 và phân biệt nó với ALB/CLB cùng các giới hạn đối với giao thức ứng dụng.
- Thiết kế NLB công khai hoặc nội bộ, IPv4 hoặc dual stack, nhiều zone và phân giải DNS theo tên miền riêng.
- Tạo logic **listener → server group → backend** với thuật toán điều phối và health check đúng giao thức.
- Xác định cách giữ IP client qua **Client IP Preservation** hoặc **Proxy Protocol** và các điều kiện tương thích.
- Giải thích điểm khác nhau giữa TCP connection, UDP datagram, độ bền kết nối, health check và connection draining.
- Xây dựng một bài lab TCP/UDP, thử failover, theo dõi metric và ước tính các nhóm chi phí liên quan.

## 2. NLB ở tầng 4 giải quyết điều gì?

Trong mô hình OSI, tầng 4 có các khái niệm cổng (port), kết nối TCP và datagram UDP. Khi client kết nối tới điểm vào NLB, NLB lựa chọn backend theo listener, server group, thuật toán và trạng thái sức khỏe; sau đó chuyển lưu lượng theo khả năng của sản phẩm.

```mermaid
flowchart LR
    TCP["TCP client: kết nối tới :9000"]
    UDP["UDP client: gửi datagram tới :9001"]
    DNS["DNS tên miền ứng dụng"]
    NLB["Alibaba Cloud NLB<br/>Layer 4"]
    LT["TCP listener :9000"]
    LU["UDP listener :9001"]
    GT["TCP server group"]
    GU["UDP server group"]
    T1["ECS TCP A"]
    T2["ECS TCP B"]
    U1["ECS UDP A"]
    U2["ECS UDP B"]
    TCP --> DNS --> NLB
    UDP --> DNS
    NLB --> LT --> GT
    NLB --> LU --> GU
    GT --> T1
    GT --> T2
    GU --> U1
    GU --> U2
```

Sơ đồ là kiến trúc logic; mỗi listener phải liên kết tới nhóm backend có protocol phù hợp. Một NLB có thể phục vụ nhiều listener và nhóm server khác nhau trong giới hạn/quota được hỗ trợ.

### 2.1. So sánh NLB, ALB và CLB

| Tiêu chí | NLB | ALB | CLB |
|---|---|---|---|
Tầng chính | L4, TCP/UDP/TCPSSL | L7, HTTP/HTTPS và các tính năng web tùy phiên bản | Dịch vụ cân bằng tải cổ điển, hỗ trợ cả L4 và một số L7 |
Đơn vị điều phối | Kết nối/luồng theo thuộc tính giao vận | Request HTTP và điều kiện ứng dụng | Theo loại listener được dùng |
Định tuyến theo path, header HTTP | Không phải chức năng chính của TCP/UDP listener | Có, phù hợp website/API | Phụ thuộc loại listener |
Ví dụ tải | TCP lâu dài, UDP telemetry, TCP TLS offloading | REST API, website, route theo hostname/path | Workload sử dụng CLB hoặc cần tương thích thiết kế cũ |
Tình huống nên chọn | Cần bảo toàn ngữ nghĩa L4, TCP/UDP hoặc kết nối nhiều và ổn định | Cần phân tuyến/kiểm soát HTTP chi tiết | Có yêu cầu cụ thể hoặc hệ thống đã dùng CLB |

Một API Spring Boot chỉ có REST/HTTP thông thường thường thuận tiện hơn với **ALB** nếu cần định tuyến theo path, host, header hoặc các khả năng ở tầng 7. NLB vẫn có thể chuyển TCP chứa HTTP nhưng không cung cấp những luật định tuyến HTTP tương đương.

### 2.2. NLB không tự sửa đặc tính của giao thức

- **TCP** là luồng byte có kết nối, xác nhận và truyền lại gói. NLB phân phối một kết nối đã chọn tới backend; không thể tự bảo đảm giao dịch ứng dụng tiếp tục nguyên vẹn trên máy khác khi kết nối bị đứt.
- **UDP** không có handshake và xác nhận ở tầng vận chuyển. NLB nhận và phân phối datagram; ứng dụng vẫn phải tự xử lý mất gói, thứ tự, retry, idempotency và session logic nếu cần.
- **TLS** có thể được kết thúc ở NLB qua listener TCPSSL hoặc đi xuyên TCP listener để backend tự xử lý. Chọn phương án theo yêu cầu bảo mật và certificate.
- **NLB không biến một giao thức stateful thành stateless**. Backend lưu trạng thái phiên cục bộ có thể cần cơ chế affinity hoặc đồng bộ trạng thái phù hợp.

## 3. Thành phần của Alibaba Cloud NLB

| Thành phần | Vai trò | Điểm cần xác minh |
|---|---|---|
NLB instance | Điểm vào logic trong một region, liên kết VPC và các zone/vSwitch | Loại mạng, IP version, zone, hạn mức và bảo vệ xóa/sửa |
VIP/EIP | VIP nội bộ trên VPC và EIP cho public NLB | Địa chỉ theo zone; không hard-code một VIP để làm phương án HA |
DNS name của NLB | Tên do Alibaba Cloud cấp, quản lý phân giải tới các IP phù hợp | Dùng **CNAME từ tên miền ứng dụng** theo hướng dẫn sản phẩm |
Listener | Nhận TCP, UDP hoặc TCPSSL trên port/cấu hình cụ thể | Port, timeout, Proxy Protocol, TLS settings, server group |
Server group | Tập backend để phân phối lưu lượng | Loại server/IP, protocol, trọng số, thuật toán, health check |
Backend server | ECS/ENI/ECI hoặc địa chỉ IP private theo loại group | Dịch vụ phải thực sự lắng nghe port, có đường mạng và đủ năng lực |
Health check | Quyết định backend có đáp ứng điều kiện kiểm tra không | Chọn TCP/HTTP/UDP và tiêu chí đúng với workload |
Security group/ACL liên quan | Điều khiển luồng vào và ra tại các lớp tương ứng | Chính sách tại NLB khác chính sách host/backend |
CloudMonitor/RAM/ActionTrail | Quan sát, phân quyền, kiểm toán thay đổi | Quyền và nguồn metric/log cần cấu hình đúng |

**Server-type group** hỗ trợ các backend được sản phẩm chấp nhận như ECS, ENI và ECI trong VPC liên quan. **IP-type group** sử dụng địa chỉ IP riêng; một số trường hợp có thể trỏ tới backend khác VPC, khác region hoặc IDC nếu mạng/route đáp ứng điều kiện. Không được đưa **public IP** trực tiếp vào IP-type server group, và không coi kết nối cross-VPC/IDC tự hoạt động nếu chưa có CEN/VPN/Express Connect cùng route hai chiều thích hợp.

## 4. Chọn NLB public, private và kiểu IP

### 4.1. Public hay internal?

- **Internet-facing (public) NLB** dành cho dịch vụ mà client ngoài Internet cần truy cập. Dịch vụ gắn EIP và thành phần băng thông Internet theo hình thức cấu hình; chịu phí liên quan.
- **Internal-facing (private) NLB** dành cho ứng dụng nội bộ VPC hoặc mạng kết nối riêng được hỗ trợ. NLB nhận VIP riêng; việc client từ mạng khác VPC có truy cập được hay không còn phụ thuộc route/DNS và chính sách.
- NLB có thể hỗ trợ thay đổi loại mạng public/private theo điều kiện sản phẩm; **đổi loại mạng là thay đổi ảnh hưởng kết nối**, phải đánh giá DNS và EIP trước khi thực hiện.

Ví dụ: hệ thống nhận telemetry từ thiết bị ngoài Internet có thể dùng public NLB UDP; backend quản trị giỏ hàng chỉ được gọi từ microservices khác có thể dùng private NLB TCP.

### 4.2. IPv4 và dual stack

NLB hỗ trợ IPv4 hoặc **IPv4/IPv6 dual stack** tại những region được hỗ trợ. Dual stack cho phép client dùng cả hai họ địa chỉ, nhưng đường backend vẫn cần lựa chọn cấu hình hợp lệ và kiểm thử theo từng họ. Theo tài liệu sản phẩm hiện hành, **chỉ chọn dual stack khi tạo NLB mới; NLB IPv4 đang tồn tại không chuyển trực tiếp thành dual stack**. Do đó cần lên kế hoạch tạo NLB mới và chuyển DNS khi mở IPv6 cho một hệ thống cũ.

Việc client IPv6 truy cập backend IPv4 có thể làm thay đổi cách giữ địa chỉ IP nguồn; cần xem phần **Proxy Protocol** trước khi thiết kế audit hoặc rate limit theo IP.

## 5. Luồng TCP: chọn backend và quản lý kết nối

TCP có ba bước bắt tay (SYN, SYN-ACK, ACK), sau đó truyền dữ liệu qua một **byte stream**. NLB có thể phân phối kết nối theo thông tin L4 thay vì hiểu câu lệnh riêng của ứng dụng.

```mermaid
sequenceDiagram
    autonumber
    participant C as TCP client
    participant N as NLB TCP listener
    participant B as Backend TCP
    C->>N: SYN tới hostname:port
    N->>B: Chuyển kết nối tới backend được chọn
    B-->>N: SYN-ACK / đáp ứng TCP
    N-->>C: Kết nối TCP được thiết lập
    C->>N: Dữ liệu ứng dụng qua TCP
    N->>B: Chuyển các byte của luồng
    B-->>N: Phản hồi ứng dụng
    N-->>C: Dữ liệu trả về
    Note over C,B: Kết nối đang mở không tự chuyển nguyên trạng sang backend khác khi lỗi
```

Sơ đồ lược bớt chi tiết triển khai của NLB; mục tiêu là minh họa tính nhất quán của một kết nối và việc backend phải tự quản lý trạng thái nghiệp vụ.

### 5.1. Một ví dụ thực tế

Ứng dụng có máy chủ TCP ở port `9000`. Client gửi bản tin nhị phân và giữ kết nối trong 10 phút. Khi thêm ECS B vào group, **kết nối mới** có thể được phân phối tới B; những kết nối đang hoạt động trên A vẫn thuộc đường đi/phiên tương ứng. Nếu A lỗi, client cần có **reconnect**, cơ chế tiếp tục phiên hoặc gửi lại dữ liệu theo protocol ứng dụng; NLB không tự phục hồi các byte/giao dịch đang xử lý.

### 5.2. Timeout và giới hạn tài nguyên

- **Idle timeout:** kết nối không truyền dữ liệu đủ lâu có thể bị đóng theo cấu hình. Cần thiết kế application-level heartbeat/keepalive và timeout của client/server phù hợp.
- **New connections per second:** tải có nhiều kết nối ngắn khác tải ít kết nối giữ lâu; phải đo cả hai, ngoài tổng băng thông.
- **Concurrent connections:** bộ nhớ, file descriptor, thread/event loop và connection pool của backend phải chịu được số kết nối đồng thời; scale NLB không nâng giới hạn OS của ECS.
- **Connection draining:** khi đưa backend khỏi server group hoặc rolling deployment, cần xác minh cách NLB duy trì/đóng kết nối hiện hữu theo cấu hình. Không chỉ xóa server và cho rằng mọi client đã xử lý xong.
- **Application protocol:** nếu giao thức yêu cầu affinity hoặc sticky state, lựa chọn thuật toán điều phối, store phiên và reconnect phải nhất quán.

## 6. Luồng UDP: datagram, affinity và tính trạng thái ứng dụng

UDP gửi **datagram**; không có phiên TCP hay ACK mặc định. Một datagram có thể mất, đến trễ hoặc đến khác thứ tự; tự NLB không bổ sung độ tin cậy. Các hệ thống game, telemetry, DNS, thoại hoặc protocol tùy biến có thể cần UDP vì độ trễ, kích thước header hoặc đặc điểm giao thức.

```mermaid
sequenceDiagram
    autonumber
    participant C as UDP client
    participant N as NLB UDP listener
    participant B as Backend UDP
    C->>N: Datagram #1 tới :9001
    N->>B: Forward tới backend theo thuật toán
    B-->>N: Datagram phản hồi nếu ứng dụng có gửi
    N-->>C: Phản hồi
    C->>N: Datagram #2
    N->>B: Forward theo logic luồng/affinity đang cấu hình
    Note over C,B: Không có xác nhận/đảm bảo gửi nhận ở tầng UDP
```

### 6.1. Chọn thuật toán theo protocol

| Tình huống | Cân nhắc điều phối | Rủi ro cần xử lý |
|---|---|---|
Mỗi UDP datagram tự chứa đủ dữ liệu | Weighted round robin hoặc cách phân phối phù hợp | Trùng/lạc gói, xử lý idempotent |
Một client có trạng thái trên một backend | Source IP hashing hoặc 4-tuple hashing nếu phù hợp | Nhiều client chung NAT một IP; thay backend phá state |
QUIC hoặc protocol có connection ID | QUIC ID hashing khi tính năng/thuật toán hỗ trợ | Không dùng thuật toán phân phối không hiểu connection ID cho session QUIC stateful |
Giao thức cần duy trì phiên lâu | Thiết kế affinity và state store riêng | Khi backend chết, client phải kết nối/khôi phục phiên |

Theo tài liệu NLB hiện hành, server group có các thuật toán **round robin, weighted round robin, source IP hashing, four-element hashing và QUIC ID hashing** tùy giao thức/tính năng. Thuật toán dựa trên hash có thể giữ luồng đi cùng backend trong điều kiện hoạt động bình thường, nhưng **không thay thế** thiết kế session khi thêm/bớt backend, failover hoặc thay đổi cấu hình.

### 6.2. Lưu ý về UDP response

Trong UDP, việc client gửi gói tới NLB không bảo đảm server sẽ gửi gói phản hồi; điều đó phụ thuộc protocol. Nếu ứng dụng dùng một chiều (telemetry fire-and-forget), bài kiểm tra “gửi gói không báo lỗi” **không chứng minh** backend đã nhận được. Cần xác minh số gói nhận trong ứng dụng, metric hoặc phản hồi được thiết kế riêng.

## 7. Listener: TCP, UDP và TCPSSL

| Listener | Client gửi gì? | Backend group | Khi dùng |
|---|---|---|---|
**TCP** | Luồng TCP thông thường, có thể chứa TLS end-to-end | Backend TCP | Dịch vụ TCP nhị phân, TLS do backend kết thúc |
**UDP** | Datagram UDP | Backend UDP | Telemetry, thời gian thực, UDP protocol |
**TCPSSL** | TCP có TLS, NLB xử lý TLS handshake/certificate | Backend TCP theo tài liệu sản phẩm | Muốn giảm xử lý TLS ở backend hoặc quản trị cert tại điểm vào |

### 7.1. TCPSSL khác TCP passthrough

```text
Phương án A: TCP listener, TLS end-to-end
Client --TLS/TCP--> NLB (chuyển tiếp TCP) --TLS/TCP--> Backend
  -> Certificate và TLS endpoint được backend quản lý.

Phương án B: TCPSSL listener, TLS offload
Client --TLS/TCP--> NLB (giải mã TLS) --TCP plaintext--> Backend
  -> Certificate và TLS policy được cấu hình trên NLB.
```

**TCPSSL listener của NLB có ràng buộc quan trọng:** server group backend phải dùng TCP và **không thể bật Client IP Preservation** cho group gắn TCPSSL. Muốn backend biết IP nguồn, cấu hình **Proxy Protocol** khi cả listener và backend hỗ trợ. Do dữ liệu từ NLB tới backend là plaintext theo chế độ offloading này, phải đánh giá đường mạng riêng, bảo mật dữ liệu và chính sách của tổ chức. Nếu cần mã hóa tới tận backend, cân nhắc TCP listener chuyển tiếp TLS hoặc giải pháp được hỗ trợ khác.

Không hiểu TCPSSL thành router HTTPS theo path/header; TLS offload L4 không thay thế routing logic L7.

## 8. Server groups và thuật toán phân phối

### 8.1. Các loại backend

**Server-type group** cho phép đăng ký ECS/ENI/ECI phù hợp trong VPC; **IP-type group** đăng ký địa chỉ IP private. Với IP-type backend ngoài VPC, còn phải có kết nối mạng, route hai chiều và quyền truy cập thích hợp. Sự kiện một IP “nằm ngoài CIDR VPC” không có nghĩa NLB có thể tự tìm đường tới nó.

Một listener chuyển lưu lượng tới server group được cấu hình. Backend có thể có **weight**; trọng số cao thường nhận phần lớn kết nối mới hơn theo thuật toán cân bằng tương ứng. Trọng số không phải cam kết số kết nối hoặc lượng byte chính xác, vì kết nối có độ dài và tải khác nhau.

### 8.2. Ví dụ lựa chọn

| Backend | Port | Weight minh họa | Vai trò |
|---|---|---|---|
`ecs-tcp-a` | `9000` | 100 | Service TCP zone A |
`ecs-tcp-b` | `9000` | 100 | Service TCP zone B |
`ecs-udp-a` | `9001` | 100 | Service UDP zone A |
`ecs-udp-b` | `9001` | 100 | Service UDP zone B |

Đây là **hai server group khác nhau** do protocol TCP và UDP. Một NLB có thể có hai listener cùng hoạt động trên hai port, song mỗi listener cần trỏ đúng nhóm/giao thức.

### 8.3. Khi nào dùng connection draining?

Khi chuẩn bị triển khai bản mới hoặc rút một ECS khỏi group, hãy dùng quy trình drain nếu phù hợp. NLB cho phép đặt thời gian connection draining trong giới hạn của dịch vụ. Theo tài liệu server group, tính năng này **mặc định tắt**; khi bật, NLB duy trì kết nối hiện hữu tới thời hạn drain rồi chủ động đóng; khi tắt, kết nối hiện hữu có thể tiếp tục cho tới lúc client ngắt hoặc phiên hết hạn theo cơ chế NLB. Vì thế trạng thái “đã remove backend” không luôn có nghĩa mọi kết nối biến mất ngay.

Ứng dụng cần hỗ trợ graceful shutdown, reject new work, timeout và cơ chế reconnect; phải thử với kết nối TCP kéo dài và luồng UDP có trạng thái.

## 9. Health check: khác nhau giữa socket sống và nghiệp vụ khỏe

Health check quyết định backend nào được coi là đủ điều kiện nhận lưu lượng. Nhưng một kiểm tra không đúng có thể cho kết quả **healthy giả** hoặc **unhealthy giả**.

| Loại kiểm tra | Cách hoạt động điển hình | Đo được điều gì? | Giới hạn |
|---|---|---|---|
**TCP** | Gửi SYN, chờ SYN-ACK trên port | Port TCP mở và phản hồi | Không chứng minh nghiệp vụ, DB, queue hoạt động |
**HTTP** | Gọi GET/HEAD tới path và xét status | Endpoint ứng dụng trả lời theo tiêu chí | Cần backend hỗ trợ HTTP ở port kiểm tra |
**UDP port** | Kết hợp ICMP reachability và UDP probe, xem phản hồi lỗi port | Tín hiệu khả dụng UDP theo cách kiểm tra | Có thể bị ảnh hưởng ICMP/firewall; không chứng minh xử lý nghiệp vụ |
**UDP custom request/response** | Gửi payload kiểm tra và so khớp response | Xác minh handler UDP thực sự xử lý gói thăm dò | Cần backend triển khai logic trả đúng thông điệp |

Một TCP health check có thể hoàn thành handshake rồi gửi **RST**; backend có thể ghi một số thông báo `Connection reset by peer` trong log. Không vội suy ra có tấn công hoặc lỗi ứng dụng khi nguồn chính là probe đã biết. Tài liệu NLB cũng mô tả **best-effort mode** khi mọi backend đều unhealthy, có thể vẫn chuyển request đến các backend để cố duy trì dịch vụ; vì thế không được xem health check là cam kết ngắt hoàn toàn lưu lượng trong mọi tình huống.

### 9.1. Chọn check cho TCP

Đối với Spring Boot HTTP trên TCP, nếu chỉ kiểm tra port `8080` có thể không phát hiện DB bị lỗi. Có thể cấu hình **HTTP health check** vào endpoint `/actuator/health/readiness` hoặc endpoint phù hợp, nếu đã khai báo dependency và chế độ readiness đúng. Cần cân đối: probe phụ thuộc quá nhiều downstream có thể làm tất cả backend “unhealthy” chỉ vì một dependency tạm thời lỗi.

Với protocol TCP nhị phân không có HTTP endpoint, có thể dùng TCP port check kèm **synthetic business probe** riêng, hoặc dựng một health endpoint kiểm tra đủ điều kiện phục vụ.

### 9.2. Chọn check cho UDP

Nếu ứng dụng UDP có thể trả lời payload chuẩn, hãy chọn **UDP custom request/response** để chứng minh server xử lý datagram. Nếu chỉ dùng kiểu UDP port probe với ICMP, phải xem xét firewall và cách backend xử lý cổng đóng/mở. Không dùng response mẫu giống credential hoặc dữ liệu khách hàng.

### 9.3. Một tình huống sai cấu hình

Nhóm bật UDP listener `9001` nhưng health check HTTP trỏ vào `/health` trên `9001`, trong khi backend port đó chỉ xử lý UDP. Probe thất bại vì protocol không tương thích dù ứng dụng UDP vẫn chạy. Cần đổi health check sang UDP theo cơ chế hỗ trợ hoặc cung cấp HTTP health port riêng và kiểm chứng hành vi.

## 10. Multi-zone, DNS và khả năng sẵn sàng

Một NLB có thể được triển khai trên **nhiều availability zone** bằng các vSwitch tương ứng. Public NLB có EIP theo zone; private NLB có VIP theo zone. Sử dụng **tên miền riêng trỏ bằng CNAME tới DNS name NLB** thay vì cấu hình client gọi cố định một VIP/EIP, vì cơ chế DNS của NLB có thể loại bỏ địa chỉ ở zone không khỏe.

```mermaid
flowchart TB
    C["Client TCP / UDP"]
    HOST["tcp.example.com hoặc udp.example.com"]
    CNAME["CNAME -> DNS name của NLB"]
    NLB["NLB nhiều zone"]
    Z1["Zone A: VIP/EIP + backend A"]
    Z2["Zone B: VIP/EIP + backend B"]
    C --> HOST --> CNAME --> NLB
    NLB --> Z1
    NLB --> Z2
```

NLB hỗ trợ cấu hình **cross-zone load balancing**: có thể phân phối từ một zone tới backend ở zone khác theo quy tắc và trạng thái tương ứng. Cần quan sát độ trễ, traffic và mức độ phụ thuộc giữa zone trước khi thay đổi.

Theo FAQ của Alibaba Cloud, dùng IP VIP trực tiếp cho sản xuất **không được hưởng cơ chế failover theo DNS của NLB** như truy cập qua CNAME. Một ứng dụng mới nên dùng hostname nghiệp vụ; chỉ dùng VIP khi chẩn đoán có mục tiêu.

### 10.1. Điểm cần tránh khi đổi DNS

- Đổi DNS/CNAME có thể chịu ảnh hưởng TTL và cache resolver của thiết bị IoT/client; lưu kế hoạch chuyển đổi và phương án chạy song song.
- Địa chỉ kết nối TCP đang mở không tự chuyển theo DNS mới; client cần reconnect và resolve lại hostname khi phù hợp.
- Với UDP, client gửi vào IP đã cache có thể tiếp tục gửi tới địa chỉ cũ; thiết kế TTL/refresh địa chỉ và telemetry đo lỗi.
- NLB mới có thể yêu cầu **tên miền ứng dụng CNAME trỏ tới DNS name NLB**; không dựa vào việc truy cập trực tiếp tên miền mặc định của NLB. Xem tài liệu **ALB/NLB domain name upgrade**.
- Nếu hệ thống cần truy cập nội bộ tới private NLB, dùng PrivateZone/DNS nội bộ theo thiết kế; đừng tái sử dụng hostname công khai cho mọi đường mạng khi điều đó không được hỗ trợ.

## 11. Client IP Preservation và Proxy Protocol

Địa chỉ IP nguồn giúp rate limit, audit, chống gian lận hoặc phân tích lưu lượng. Với NLB, **cách backend nhận IP gốc phụ thuộc loại listener, server group, IP version và cấu hình**.

| Tình huống | Hướng xử lý | Điều cần kiểm chứng |
|---|---|---|
TCP/UDP server-type group tương thích | Bật **Client IP Preservation** khi được hỗ trợ | Backend thấy IP client thật, route và SG phù hợp |
TCPSSL listener | Dùng **Proxy Protocol** nếu cần thông tin client | TCPSSL không kết hợp group bật Client IP Preservation |
IP-type server group | Cân nhắc **Proxy Protocol** để lấy IP nguồn | Client IP preservation không tự chuyển IP gốc theo cách mong muốn |
IPv6 client → IPv4 backend | Dùng Proxy Protocol nếu cần IP nguồn | Backend/parser xử lý đúng họ IP |
Backend không hỗ trợ Proxy Protocol | Giữ nguyên truyền TCP thông thường hoặc chọn giải pháp khác | Bật Proxy Protocol có thể làm parser protocol lỗi |

**Proxy Protocol** thêm metadata đầu luồng/packet theo phiên bản được hỗ trợ để server biết IP, port gốc. Nó **không phải HTTP header `X-Forwarded-For`**. Khi bật ở listener, ứng dụng hoặc proxy phía backend phải hiểu đúng định dạng; nếu là server TCP tùy biến chưa hỗ trợ, các byte Proxy Protocol có thể bị hiểu nhầm thành dữ liệu ứng dụng và làm lỗi giao thức.

Chỉ tin metadata Proxy Protocol từ đường kết nối NLB được kiểm soát. Không để client tùy ý gửi dữ liệu trông giống metadata mà backend lại coi là danh tính được xác thực. Giữ chính sách source IP/allowlist, access log và parser địa chỉ IPv6 thống nhất.

## 12. Bảo mật NLB và các backend

NLB là đầu vào mạng, không thay thế IAM của ứng dụng, TLS hay bảo vệ nghiệp vụ. Khi mở dịch vụ TCP/UDP ra Internet, nên thiết kế các lớp kiểm soát sau:

1. **NLB security group/ACL theo khả năng sản phẩm:** giới hạn nguồn, protocol và cổng cần thiết. Đánh giá cả IPv4/IPv6; đừng vô tình mở `0.0.0.0/0` hoặc `::/0` cho cổng quản trị.
2. **Backend security group/host firewall:** chỉ cho phép lưu lượng từ nguồn thực tế do kiến trúc NLB sử dụng. Nếu bật Client IP Preservation, backend có thể nhìn thấy địa chỉ client thật, không còn là một địa chỉ NLB cố định.
3. **TLS:** với TCP protocol cần bảo vệ, chọn TCP passthrough để backend xử lý TLS hoặc TCPSSL với security policy/certificate; đánh giá đoạn plaintext từ NLB tới backend trong phương án offload.
4. **Authentication/authorization nghiệp vụ:** một thiết bị kết nối được TCP/UDP chưa được phép đọc dữ liệu hay gửi lệnh quản trị.
5. **Rate limit và chống lạm dụng:** xác định số kết nối mới, số datagram/giây, giới hạn payload và chính sách DDoS theo dịch vụ được hỗ trợ. NLB không tự cung cấp mọi luật HTTP/WAF tầng ứng dụng.
6. **Quản trị tài nguyên:** dùng RAM role/policy tối thiểu để tạo/sửa listener, server group, EIP và NLB; bật log audit thay đổi cấu hình khi được hỗ trợ.
7. **Tách môi trường:** dev/test/prod dùng server group và danh tính tách biệt; tránh cho NLB thử nghiệm trỏ vào database hoặc listener production.

### 12.1. Kiểm tra lớp bảo vệ theo đường kết nối

```text
Internet client
  -> EIP / NLB security rules
  -> TCP/UDP listener + protocol features
  -> server group / health check
  -> backend SG / host firewall
  -> application authentication + authorization
  -> database/queue/storage permissions
```

Một NLB listener khỏe mạnh mà backend cho phép đăng nhập admin không mật khẩu vẫn là hệ thống nguy hiểm. Security group chỉ làm một phần việc, không thay thế xác thực và kiểm soát dữ liệu.

## 13. Quy trình triển khai NLB TCP/UDP

Các bước theo thứ tự phụ thuộc, với giao diện console và giới hạn có thể thay đổi theo region/tài khoản.

### Bước 1 — Kiểm kê workload và chọn điểm vào

Ghi rõ protocol, port, số kết nối đồng thời, connection rate, băng thông, tần suất UDP, độ dài phiên TCP, các yêu cầu IP client, TLS, region/zone, IPv6 và quy định truy cập Internet. Xác định **public hay private NLB** và điều kiện bảo mật của từng listener.

### Bước 2 — Chuẩn bị VPC và nhiều vSwitch

Tạo/chọn VPC cùng ít nhất hai zone khi cần HA. Đảm bảo vSwitch đủ địa chỉ trống, backend ECS/ENI có private IP và route hoạt động. Một NLB có thể tiêu thụ nhiều địa chỉ trong mỗi vSwitch cho VIP, giao tiếp backend và health check; tài liệu NLB khuyến nghị **dự phòng ít nhất tám địa chỉ trống** trong mỗi vSwitch để phục vụ co giãn.

### Bước 3 — Chuẩn bị backend

Triển khai dịch vụ TCP port `9000` trên hai ECS, dịch vụ UDP port `9001` trên hai ECS hoặc một tập backend khác. Mở đúng firewall/security group, kiểm tra CPU, RAM, file descriptor, giới hạn kết nối và log. Cấu hình readyness/liveness riêng cho ứng dụng khi phù hợp.

### Bước 4 — Tạo NLB instance

Chọn region, VPC, public/private, IPv4/dual stack và các zone/vSwitch. Nếu public, cấu hình EIP và phương án Internet bandwidth; bật service-linked role **`AliyunServiceRoleForNlb`** khi console yêu cầu và tổ chức cho phép. Gắn resource group/tag/owner, cân nhắc deletion protection cho production.

### Bước 5 — Tạo hai server group

- TCP server group: backend protocol TCP, add ECS A/B port `9000`, thuật toán và weight phù hợp.
- UDP server group: backend protocol UDP, add ECS A/B port `9001`; chọn UDP custom health check nếu ứng dụng có response phù hợp.
- Cấu hình client IP preservation hoặc Proxy Protocol theo loại backend/listener **trước** khi đưa vào production.
- Bật/điều chỉnh connection draining và health thresholds dựa trên đặc điểm giao thức.

### Bước 6 — Tạo listener

Tạo TCP listener `9000` → TCP group; UDP listener `9001` → UDP group. Nếu cần TLS termination tại NLB, chọn TCPSSL listener theo ràng buộc riêng, certificate/TLS policy và backend TCP. Kiểm tra protocol/port xung đột, hạn mức listener và timeout.

### Bước 7 — Cấu hình DNS đúng cách

Tạo hostname như `tcp.example.com` hoặc `udp.example.com`, thêm **CNAME tới DNS name của NLB** theo tài liệu. Nếu private NLB, dùng tên miền riêng nội bộ/PrivateZone để client nằm trong phạm vi mạng hợp lệ phân giải. Không triển khai production bằng cách pin một VIP.

### Bước 8 — Kiểm thử, quan sát và hoàn tất

Thử TCP/UDP từ mạng mục tiêu, quan sát ứng dụng nhận thông điệp và phản hồi; kiểm tra health status, connection count, throughput, latency và lỗi. Thực hiện deploy/drain và mô phỏng mất backend/zone theo kế hoạch. Bật cảnh báo và dự báo chi phí.

## 14. Ví dụ Spring Boot: TCP backend qua NLB

Một API Spring Boot chạy trên ECS port `8080` có thể được NLB TCP chuyển tiếp, dù NLB không đọc path HTTP. Cấu hình ứng dụng tối thiểu:

```yaml
# application.yml - cấu hình Spring Boot minh họa
server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
```

Khi dùng Spring Boot Actuator tương thích, endpoint readiness thường được cung cấp tại `/actuator/health/readiness` nếu probes được bật và môi trường hỗ trợ. Cần bổ sung dependency Actuator, xác minh path và readiness group thực tế trước khi đặt NLB HTTP health check. Nếu chưa có health endpoint, dùng TCP check trong lab nhưng không coi đó là phép kiểm chứng nghiệp vụ.

Tình huống lựa chọn:

- Nếu chỉ cần cân bằng kết nối HTTP trên TCP, NLB có thể chuyển tiếp `8080`.
- Nếu muốn định tuyến `/api/orders` và `/api/catalog` tới các service group khác nhau theo URL, nên đánh giá **ALB**.
- Nếu client yêu cầu HTTPS và muốn TLS do Spring Boot terminate, dùng TCP passthrough với HTTPS listener ở backend; nếu chọn TCPSSL, TLS terminate tại NLB và backend nhận plaintext TCP theo chế độ đó.

## 15. Ví dụ Java UDP echo dành cho lab

Để health check UDP thực sự thử handler thay vì chỉ kiểm tra cổng, có thể tạo UDP server đơn giản phản hồi chuỗi kiểm tra. Ví dụ dưới đây dùng **JDK** để minh họa mạng, không dùng cho dữ liệu thật hoặc public production.

```java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.nio.charset.StandardCharsets;

public class UdpLabServer {
    public static void main(String[] args) throws Exception {
        try (DatagramSocket socket = new DatagramSocket(9001)) {
            byte[] buffer = new byte[2048];
            while (true) {
                DatagramPacket request =
                    new DatagramPacket(buffer, buffer.length);
                socket.receive(request);

                String input = new String(
                    request.getData(), request.getOffset(),
                    request.getLength(), StandardCharsets.UTF_8);
                String answer = "NLB_HEALTH".equals(input)
                    ? "NLB_OK"
                    : "ACK:" + input;
                byte[] payload =
                    answer.getBytes(StandardCharsets.UTF_8);
                DatagramPacket response = new DatagramPacket(
                    payload, payload.length, request.getSocketAddress());
                socket.send(response);
            }
        }
    }
}
```

Với lab, cấu hình UDP listener `9001` và UDP server group có custom health request `NLB_HEALTH`, expected response `NLB_OK` theo chức năng NLB trong region. Chạy cùng chương trình trên ECS A/B; phân biệt backend bằng log hoặc response có instance identifier khi muốn chứng minh phân phối. Thử từ client trong mạng được cho phép. **Không mở ví dụ echo ra Internet rộng rãi**, vì nó chưa có authentication, giới hạn payload, rate limiting hay kiểm soát abuse.

Lệnh thử UDP bằng `nc` (cú pháp thay đổi theo OS/phiên bản):

```bash
# TCP backend được NLB nhận qua DNS và listener 9000
nc -vz -w 5 tcp.example.com 9000

# Gửi UDP datagram qua NLB tới backend
printf 'NLB_HEALTH' | nc -u -w 3 udp.example.com 9001

# Kiểm tra DNS tên miền custom đã trỏ đúng NLB
dig CNAME tcp.example.com +short
dig A tcp.example.com +short
```

Một số bản `nc` không hiển thị UDP response ổn định dù đã gửi thành công. Hãy đối chiếu log/metric backend hoặc dùng client UDP có timeout nhận phản hồi rõ ràng. Đối với TCP, `nc -vz` chỉ chứng minh mở kết nối, chưa chứng minh nghiệp vụ hoạt động.

## 16. Kiểm thử thực tế: phép thử nào chứng minh điều gì?

| Phép thử | Kỳ vọng | Bằng chứng |
|---|---|---|
DNS CNAME của hostname ứng dụng | Resolve tới điểm vào NLB theo thiết kế | `dig`/resolver phù hợp |
Client TCP mở kết nối | Có handshake và trao đổi protocol thành công | TCP client + log server |
Client UDP gửi datagram | Server nhận và phản hồi theo protocol | Log/metric backend và UDP response |
Backend A bị rút khỏi group | Kết nối mới tới backend còn healthy | Metric group, log A/B |
TCP kết nối lâu đang mở khi drain | Hành vi phù hợp timeout/ứng dụng | Log ngắt kết nối và reconnect |
Backend không trả UDP health | NLB đánh dấu theo chính sách health | Trạng thái target, log health |
Backend TCP còn port nhưng DB hỏng | TCP check có thể vẫn healthy | Synthetic business probe phát hiện lỗi |
Thử IP client preservation | IP source theo mong đợi | Log nguồn + cấu hình server group |
TCPSSL bật Proxy Protocol | Backend parser đọc IP gốc đúng | Test định dạng Proxy Protocol |
Một zone gặp sự cố | Tên miền phục vụ qua zone còn khả dụng theo thiết kế | DNS, synthetic probe nhiều mạng |
Rule chặn port trái phép | Traffic bị từ chối | SG/firewall logs, client failure |
Giới hạn băng thông/connections | Phát hiện điểm nghẽn dưới tải | NLB/host metric, test có kiểm soát |

**Lưu ý quan trọng:** khi mọi backend cùng fail health check, NLB có thể vào **best-effort mode** và vẫn thử forward. Khi thử failover, cần quan sát thật thay vì suy rằng “toàn bộ backend unhealthy” đồng nghĩa mọi kết nối sẽ bị chặn hoàn toàn.

## 17. Quan sát, lỗi thường gặp và chẩn đoán

### 17.1. Dashboard tối thiểu

| Nhóm metric | Ví dụ cần đo | Hành động khi bất thường |
|---|---|---|
Kết nối TCP | New connections/s, active connections, reset/error | Kiểm tra idle timeout, backend sockets, file descriptors |
UDP | Packets/s, throughput, drop/response rate ở ứng dụng | Kiểm tra NLB UDP group, port, payload và firewall |
Health | Số target healthy/unhealthy theo group và zone | Kiểm tra port/service readiness và route |
Latency | RTT TCP/UDP probe, latency nghiệp vụ theo zone | Phân biệt network và ứng dụng |
Traffic/LCU | Băng thông, connection rate, bytes xử lý, LCU | Điều chỉnh năng lực và dự báo hóa đơn |
Client IP | Phân bố nguồn, IPv4/IPv6, Proxy Protocol parsing | Kiểm tra policy/độ tin cậy dữ liệu nguồn |
Audit | Thay listener, weight, SG, server group, loại mạng | Đối chiếu change window và người thực hiện |
Business SLO | Tỷ lệ telemetry được nhận, lệnh TCP xử lý thành công | Không đánh đồng health mạng với sức khỏe nghiệp vụ |

Sử dụng **CloudMonitor** cho metric hỗ trợ của NLB và máy chủ; **ActionTrail** để theo dõi thay đổi cấu hình; **SLS/ARMS** hoặc APM/log application tùy kiến trúc. Không mặc định NLB cung cấp đầy đủ log payload TCP/UDP; thiết kế log nghiệp vụ tại server và giữ riêng credential/token nhạy cảm.

### 17.2. Chẩn đoán theo triệu chứng

| Triệu chứng | Khả năng nguyên nhân | Cách điều tra |
|---|---|---|
`CNAME` resolve nhưng không kết nối | SG/firewall, listener sai port/protocol, NLB instance chưa sẵn sàng | DNS → listener → NLB/SG → backend |
TCP `connection refused` | Backend không listen, target unhealthy, policy mạng | `ss -lnt`, health check, SG |
UDP gửi thành công nhưng không phản hồi | Gói không tới server, backend không trả lời, UDP firewall/route | Backend packet count, socket, server group |
UDP target unhealthy | ICMP bị chặn, UDP probe/response sai hoặc app không xử lý custom health | Kiểm tra method, payload, firewall và log |
HTTP chạy qua NLB nhưng route theo path không được | NLB không phải reverse proxy HTTP L7 | Đánh giá ALB hoặc định tuyến tại app |
Ứng dụng thấy IP NLB thay vì client | Client IP Preservation bị tắt/không hỗ trợ, thiếu Proxy Protocol | Loại group, listener, phiên bản IP, parser |
Backend báo giao thức sai sau khi bật Proxy Protocol | Server không parse phần mở đầu/metadata | Bật parser tương ứng hoặc tắt chức năng |
TCPSSL hoạt động nhưng backend không thấy TLS | TLS đã kết thúc tại NLB | Kiểm tra offload design và bảo vệ private path |
Một số client lỗi sau khi đổi DNS | Client cache IP cũ, pin VIP, resolver TTL | Xem DNS, reconnect và rollback rollout |
Lỗi khi tăng số connection | Giới hạn socket/port/CPU backend hoặc năng lực NLB | Theo dõi concurrent/new connections, LCU, ENI/vSwitch IP |
Backend bị remove nhưng socket vẫn tồn tại | Draining hoặc hành vi kết nối hiện hữu | Kiểm tra trạng thái drain và timeout |

Đối với NLB, thao tác tối ưu đầu tiên là tìm **lớp lỗi**: DNS, loại mạng/EIP, listener, server group, health check, SG/route, host socket hay protocol ứng dụng. Thay đổi nhiều cấu hình cùng lúc làm mất bằng chứng nguyên nhân.

## 18. Chi phí và năng lực

Theo mô hình tính phí hiện hành, NLB thường gồm **instance fee**, **Load Balancer Capacity Unit (LCU) fee** và **Internet transfer/bandwidth fee** nếu là public NLB. Các thành phần đi kèm như EIP, Internet Shared Bandwidth, log và backend ECS cũng cần tính vào tổng chi phí ứng dụng.

| Thành phần | Yếu tố ảnh hưởng | Hướng kiểm soát |
|---|---|---|
NLB instance | Số instance và thời gian tồn tại | Dọn lab theo lịch; gắn owner và environment |
LCU | New connections, concurrent connections, data processing và chỉ số liên quan theo biểu phí | Đo tải thật, giới hạn connection flood và tối ưu protocol |
Internet transfer/EIP | Lưu lượng public, phương thức tính phí, số EIP | Chọn public/private phù hợp và theo dõi egress |
Backend ECS/ECI | CPU/RAM, network throughput, instances, số zone | Scale theo demand đo được |
Observability | Metric, log ingest, retention, synthetic probes | Thu thập có mục đích, tránh log payload nhạy cảm |
Sự sẵn sàng | Thêm zone, số backend, test failover | Gắn năng lực dự phòng với SLO |

Không dùng một mức giá hoặc hạn mức LCU cố định cho mọi region. Khi báo giá phải xác minh **ngày, region, cấu hình, billing method và quota**, nhất là với public/dual stack, TLS offloading và lưu lượng lớn.

Tối ưu NLB không đồng nghĩa giảm số backend tối thiểu cho HA. Với dịch vụ kết nối lâu, cần dự trù tốc độ reconnect hàng loạt sau deploy/failover, vì nó có thể làm tăng new connections/s đột biến.

## 19. Bài thực hành: dịch vụ nhận lệnh TCP và telemetry UDP

### 19.1. Bối cảnh

Một đội xây dựng nền tảng thiết bị thông minh:

- Thiết bị gửi **TCP message** đến dịch vụ điều khiển port `9000`, kết nối thường giữ lâu.
- Thiết bị gửi **UDP telemetry** đến port `9001`, mỗi datagram chứa số đo độc lập; backend cần ghi nhận đủ tỷ lệ gói trong giới hạn được xác định.
- Hạ tầng có hai ECS ở hai zone, VPC không chồng lấn, đội cần failover, audit, ngân sách và đường nâng cấp ứng dụng.
- Đây là lab, chỉ dùng dữ liệu giả lập; nếu triển khai public thật phải bổ sung xác thực thiết bị, giới hạn gói và chống lạm dụng.

### 19.2. Thiết kế đề xuất

```mermaid
flowchart TB
    DEV["Client giả lập TCP/UDP"]
    DNS["CNAME tới DNS name NLB"]
    NLB["NLB public hoặc private theo bài tập"]
    TLIST["TCP listener :9000"]
    ULIST["UDP listener :9001"]
    TSG["TCP server group"]
    USG["UDP server group"]
    A["ECS A Zone A"]
    B["ECS B Zone B"]
    MET["CloudMonitor + application metrics"]
    DEV --> DNS --> NLB
    NLB --> TLIST --> TSG
    NLB --> ULIST --> USG
    TSG --> A
    TSG --> B
    USG --> A
    USG --> B
    A -. "telemetry" .-> MET
    B -. "telemetry" .-> MET
```

### 19.3. Các bước thực hiện

1. Tạo VPC, hai vSwitch ở hai zone, hai ECS. Bảo đảm security group chỉ mở TCP/9000 và UDP/9001 từ mạng test, cộng với cổng health check cần thiết.
2. Chạy ứng dụng TCP test trên cả hai ECS; chạy Java UDP lab ở trên hoặc service UDP hỗ trợ trả lời custom health.
3. Tạo NLB; chọn public/private nhất quán với vị trí client. Lưu ID, DNS name, zone, loại IP, owner và ngân sách.
4. Tạo TCP server group và UDP server group, mỗi group có hai backend; cấu hình health đúng loại.
5. Tạo TCP listener và UDP listener, associate nhóm, xác minh state healthy. Đặt hostname nghiệp vụ và CNAME.
6. Thử client TCP mở kết nối liên tục, gửi lệnh có request ID; thử UDP theo một bộ request có sequence number để đo số gói nhận/mất.
7. Thêm hoặc loại backend theo quy trình có kiểm soát; quan sát connection draining, session reset, retry và luồng mới.
8. Chạy kịch bản failover một backend, so sánh lỗi TCP/UDP, thời gian hồi phục, alert và hành vi phía client.
9. Kiểm tra log nguồn IP khi thay Client IP Preservation/Proxy Protocol trên môi trường thử; không đưa trực tiếp vào production nếu backend chưa hỗ trợ.
10. Ghi metric, đối chiếu chi phí, rollback/dọn tài nguyên sau khi kết thúc lab.

### 19.4. Bảng đánh giá

| Tiêu chí | Đạt khi |
|---|---|
DNS | Client dùng tên miền ứng dụng với CNAME tới NLB |
TCP | Kết nối và yêu cầu ứng dụng thành công qua NLB |
UDP | Backend ghi nhận datagram, có cách xác minh phản hồi hoặc số gói |
Healthy target | Probe đúng protocol; không có kết luận healthy giả do check sai |
Nhiều zone | Khi lỗi một backend, dịch vụ còn đường tới backend khỏe khác |
Graceful deploy | Có đo connection close/retry, không hứa giữ nguyên TCP session |
Security | Chỉ port/source được phép; không có secret hoặc test payload nhạy cảm trong log |
Observability | Có metric kết nối, packet, target health và tỷ lệ lỗi nghiệp vụ |
Chi phí | Có owner, tag, ngưỡng cảnh báo và kế hoạch thu hồi |

## 20. Sai lầm phổ biến

| Nhận định | Cách hiểu đúng |
|---|---|
“NLB cân bằng từng HTTP request giống ALB.” | NLB hoạt động ở L4, không định tuyến theo path/header như ALB. |
“Có NLB là TCP reconnect không mất dữ liệu.” | Client và ứng dụng vẫn phải quản lý reconnect, state và idempotency. |
“UDP listener tự làm gói UDP đáng tin cậy.” | UDP không có cơ chế giao hàng bảo đảm; cần logic ứng dụng và metric. |
“TCP port healthy chứng minh xử lý đặt hàng OK.” | Port còn mở chưa chứng minh DB và nghiệp vụ khỏe. |
“Tất cả backend UDP nhận health probe như nhau.” | Method có thể dùng ICMP/UDP hoặc request-response tùy cấu hình. |
“Server group có thể nhận mọi public IP.” | IP-type group chỉ nhận private IP, cần kết nối/route hợp lệ. |
“Bật TCPSSL là backend vẫn nhận ciphertext.” | TCPSSL offload giải mã ở NLB và forward TCP plaintext tới backend. |
“TCPSSL có thể bật Client IP Preservation như TCP.” | TCPSSL không gắn group bật preservation; dùng Proxy Protocol nếu cần IP gốc. |
“Bật Proxy Protocol không cần sửa server.” | Server phải có parser tương ứng, nếu không payload bị hiểu sai. |
“Pin EIP/VIP giúp dịch vụ ổn định hơn DNS.” | Pin một IP có thể mất lợi ích chuyển zone qua DNS của NLB. |
“Hai zone thì ứng dụng chắc chắn HA.” | Backend, database, session, DNS và client reconnect phải cùng chịu lỗi. |
“Chỉ cần xem NLB healthy metric.” | Cần synthetic probe và metric xử lý nghiệp vụ. |
“Private NLB không bao giờ cần bảo mật.” | Mạng nội bộ vẫn cần SG, IAM, xác thực và phân đoạn. |
“Dùng NLB sẽ tự giảm chi phí.” | Vẫn có instance fee, LCU, Internet transfer và phí backend. |

## 21. Câu hỏi ôn tập

1. Tại sao NLB phù hợp với TCP/UDP nhưng không thay thế ALB cho routing HTTP theo URL?
2. Listener, server group và backend có vai trò khác nhau ra sao? Một TCP listener có thể dùng UDP backend trực tiếp không?
3. Đối với TCP connection giữ 30 phút, điều gì xảy ra nếu ECS đang phục vụ nó bị lỗi?
4. UDP custom health check giải quyết vấn đề gì so với chỉ kiểm tra ICMP/port?
5. Tại sao một backend TCP đã mở port nhưng truy vấn DB thất bại vẫn có thể được TCP health check đánh dấu healthy?
6. Tại sao dùng CNAME tới DNS name của NLB quan trọng hơn hard-code VIP cho thiết kế multi-zone?
7. Nêu khác biệt giữa Client IP Preservation và Proxy Protocol khi backend cần log IP nguồn.
8. Khi nào chọn TCPSSL và khi nào chọn TCP TLS passthrough? Đoạn kết nối nào được mã hóa trong mỗi phương án?
9. Vì sao source IP hashing không tự bảo đảm session của client UDP sống sót sau failover?
10. Đề xuất các phép thử và metric chứng minh dịch vụ TCP/UDP đáp ứng SLO sau khi rút một backend khỏi server group.
11. Những nhóm chi phí nào cần báo cáo khi dùng public NLB cho lưu lượng lớn?

## 22. Tài liệu chính thức và giới hạn áp dụng

Tài liệu dưới đây là nguồn kiểm tra tiếp theo khi chọn region, loại listener, quota, phiên bản IP, mức phí và quy trình console/API; các tính năng có thể thay đổi theo thời điểm:

- [Alibaba Cloud — What is NLB?](https://www.alibabacloud.com/help/en/slb/network-load-balancer/product-overview/what-is-nlb/)
- [Alibaba Cloud — Create and manage NLB instances](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/create-and-manage-an-nlb-instance)
- [Alibaba Cloud — NLB instance, network and IP versions](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-instance/)
- [Alibaba Cloud — Add a TCP listener](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/add-a-tcp-listener)
- [Alibaba Cloud — Add a UDP listener](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/add-a-udp-listener)
- [Alibaba Cloud — Add a TCPSSL listener](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/create-a-listener-that-uses-ssl-over-tcp)
- [Alibaba Cloud — NLB server groups](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/create-and-manage-a-server-group)
- [Alibaba Cloud — NLB health checks](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-health-check-overview/)
- [Alibaba Cloud — Obtain client IP addresses](https://www.alibabacloud.com/help/en/slb/network-load-balancer/use-cases/obtain-client-ip-addresses)
- [Alibaba Cloud — NLB frequently asked questions](https://www.alibabacloud.com/help/en/slb/network-load-balancer/nlb-faq)
- [Alibaba Cloud — NLB billable items](https://www.alibabacloud.com/help/en/slb/network-load-balancer/product-overview/nlb-billable-items)

**Mốc đối chiếu nội dung:** tháng 11/2026. Trước khi triển khai production phải xác minh tính khả dụng theo region, phiên bản tài nguyên, listener/server group, mạng IPv4/IPv6, giá và giới hạn hiện hành.

NLB giúp đặt một điểm vào TCP/UDP có thể mở rộng và quan sát được trước nhiều backend. Một thiết kế tin cậy cần đồng thời đúng **listener, thuật toán phân phối, health check, server group, DNS/CNAME, bảo vệ nguồn IP, mạng backend và cơ chế reconnect của client**; chính các lựa chọn đó quyết định dịch vụ còn hoạt động hay không khi lưu lượng tăng hoặc backend gặp sự cố.
