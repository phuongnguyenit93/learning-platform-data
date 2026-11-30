# Thiết kế đường vào ứng dụng qua nhiều Availability Zone trên Alibaba Cloud

## 1. Bài toán: đường vào phải sống sót khi một AZ gặp sự cố

Một ứng dụng đặt hàng phục vụ qua `https://orders.example.com` có ba máy chủ ECS phía sau một load balancer. Nếu cả ba ECS, load balancer hoặc dữ liệu quan trọng đều phụ thuộc cùng một Availability Zone (AZ), sự cố của AZ đó có thể khiến toàn bộ website ngừng phục vụ. Bổ sung ECS ở AZ thứ hai mới chỉ giải quyết một phần: phải bảo đảm **đường vào từ tên miền, điểm nhận HTTPS, cân bằng tải, backend và dữ liệu** đều được thiết kế và vận hành với mục tiêu chịu lỗi rõ ràng.

Trong chương **DNS và cân bằng tải** của module **CLOUD_PROVIDERS_ALIBABA**, bài học tập trung vào việc thiết kế **ingress đa AZ** cho ứng dụng chạy trên Alibaba Cloud. Mô hình có thể kết hợp Alibaba Cloud DNS, Application Load Balancer (ALB), Network Load Balancer (NLB) hoặc Classic Load Balancer (CLB) tùy giao thức, cùng ECS/ACK, VPC/vSwitch, RDS, giám sát, bảo mật và quản trị chi phí.

Sau bài học, người học có thể:

- Mô tả đầy đủ luồng `DNS → điểm vào công khai → load balancer → backend nhiều AZ → dữ liệu`.
- Chọn ALB, NLB hoặc CLB theo lớp giao thức, loại ứng dụng và chức năng cần thiết.
- Chọn ít nhất hai AZ, bố trí vSwitch và IP dành cho load balancer và backend.
- Thiết lập listener, server group, health check, TLS, routing và kiểm soát truy cập.
- Tính năng lực của AZ còn lại khi một AZ ngừng hoạt động, thay vì chỉ đếm số bản sao.
- Thiết kế kiểm thử lỗi backend, mất một AZ, DNS cache, kết nối dài hạn và rollback.
- Xác định các điểm cần đo về độ sẵn sàng, độ trễ, hiệu năng và chi phí.

### 1.1. Ba khái niệm phải tách riêng

**Khả năng sẵn sàng của điểm vào** là khả năng load balancer tiếp tục nhận kết nối khi một thành phần hoặc AZ xảy ra lỗi. **Khả năng sẵn sàng của ứng dụng** là khả năng còn backend khỏe và đủ tải để xử lý. **Khả năng sẵn sàng của dữ liệu** là khả năng truy cập dữ liệu nhất quán với mục tiêu khôi phục. Ba điều kiện này liên quan nhưng không tự thay thế nhau.

Một kiến trúc có ALB ở hai AZ nhưng toàn bộ ECS và RDS chỉ ở AZ A **vẫn không đạt mục tiêu chịu lỗi AZ A**. Ngược lại, hai nhóm ECS đa AZ nhưng chỉ có một điểm vào tự quản lý trên một ECS cũng tạo điểm lỗi đơn lẻ.

## 2. Phạm vi mạng: Region, AZ, VPC và vSwitch

Một Region Alibaba Cloud có thể có nhiều Availability Zone. **VPC** thuộc một Region; **vSwitch** thuộc một VPC và một AZ. Tài nguyên sử dụng vSwitch, chẳng hạn ECS hoặc các tài nguyên mạng của ALB, được triển khai theo các yêu cầu về AZ cụ thể của dịch vụ.

```text
Region R — VPC orders-prod 10.42.0.0/16
|
+-- AZ A
|   +-- vSwitch-ingress-a   10.42.20.0/24
|   +-- vSwitch-app-a       10.42.0.0/24
|   +-- vSwitch-data-a      10.42.10.0/24
|
+-- AZ B
    +-- vSwitch-ingress-b   10.42.21.0/24
    +-- vSwitch-app-b       10.42.1.0/24
    +-- vSwitch-data-b      10.42.11.0/24
```

| Thành phần | Vai trò trong thiết kế | Sai lầm thường gặp |
| --- | --- | --- |
| Region | Phạm vi địa lý và triển khai của VPC, ALB và workload | Coi hai AZ khác nhau như hai Region độc lập |
| AZ | Đơn vị triển khai để giảm phụ thuộc sự cố hạ tầng | Tạo hai vSwitch nhưng cả hai cùng một AZ |
| VPC | Mạng riêng chứa workload và các vSwitch | Nghĩ VPC tự động tạo HA cho ứng dụng |
| vSwitch | Dải IP gắn với một AZ | Tạo subnet quá nhỏ khiến ALB/ENI/ECS hết địa chỉ |
| ALB/NLB | Cung cấp điểm vào có thể triển khai đa AZ | Chỉ bật hai AZ ở LB nhưng backend còn một AZ |
| ECS/ACK | Chạy các bản sao ứng dụng | Không bảo đảm ít nhất một replica ở mỗi AZ |
| RDS/dữ liệu | Duy trì trạng thái nghiệp vụ | Dùng database một AZ rồi kỳ vọng ứng dụng đa AZ tự phục hồi |

Trong bài, các tên `AZ A`, `AZ B` và CIDR chỉ là ví dụ. Khi tạo tài nguyên thật, phải chọn Zone ID đang hỗ trợ loại instance, ALB/NLB, ACK, RDS và công suất khả dụng trong Region.

### 2.1. Vùng dành riêng cho load balancer

Tài liệu Alibaba Cloud về ALB hiện hành cho biết ALB được nâng cấp sử dụng **ba IP trên mỗi vSwitch đã chọn**: một VIP phục vụ client và hai địa chỉ local để giao tiếp backend/health check. Hãng khuyến nghị dự phòng **ít nhất tám IP khả dụng cho mỗi vSwitch đặt ALB** nhằm hỗ trợ tính co giãn; NLB cũng cần dự phòng địa chỉ tương ứng theo tài liệu dịch vụ.

Không lấy kích thước `/28` hay số IP lý thuyết rồi suy ra toàn bộ có thể dùng cho load balancer: Alibaba Cloud giữ một số IP hệ thống, và còn quota, ENI và các tài nguyên khác. Ví dụ sử dụng vSwitch `/24` riêng cho điểm vào ở mỗi AZ giúp dễ lập kế hoạch mở rộng, nhưng vẫn phải tính chi phí/địa chỉ thực tế và ràng buộc của dịch vụ.

**Điểm kiểm tra:** trong lúc lập kế hoạch, ghi số IP khả dụng của `ingress-a` và `ingress-b`, đánh giá quy mô LB dự kiến và tránh dùng một vSwitch đã gần cạn địa chỉ.

## 3. Chọn dịch vụ cân bằng tải đúng với giao thức

Alibaba Cloud có nhiều lựa chọn nhận traffic; không chọn theo tên sản phẩm mà dựa vào lớp giao thức và tính năng.

| Dịch vụ | Lớp và mục tiêu chính | Tình huống phù hợp | Điều cần kiểm tra |
| --- | --- | --- | --- |
| **Application Load Balancer (ALB)** | Layer 7, HTTP/HTTPS/QUIC theo hỗ trợ | Website, REST API, host/path routing, TLS, nhóm backend ứng dụng | Listener, rule, certificate, health check, edition và multi-AZ |
| **Network Load Balancer (NLB)** | Layer 4, TCP/UDP/TCPSSL theo tính năng | TCP service, game, MQTT, giao thức không dựa vào HTTP, thông lượng kết nối | Listener, client IP, idle timeout, health check, multi-AZ |
| **Classic Load Balancer (CLB)** | Dịch vụ cân bằng tải truyền thống, hỗ trợ L4/L7 tùy cấu hình | Vận hành hệ thống cũ hoặc nhu cầu tương thích | Năng lực của instance/edition, zone, các hạn chế rule và phương án chuyển sang ALB/NLB |
| **Global Traffic Manager (GTM)** | DNS traffic steering và health check nhiều endpoint | Đường vào đa Region hoặc qua nhiều cụm endpoint | TTL DNS, độ trễ hội tụ, cấu hình failover và health check |
| **Web Application Firewall (WAF)** | Lớp bảo vệ ứng dụng web theo tích hợp được hỗ trợ | Chặn tấn công web và giảm rủi ro ở cổng HTTP(S) | Phương thức tích hợp, policy, log và tác động độ trễ |

**Quyết định mẫu:** với ứng dụng Orders là REST/HTTPS cần định tuyến theo hostname và đường dẫn, chọn **ALB Internet-facing** ở hai AZ. Nếu backend là dịch vụ TCP thuần, cân nhắc **NLB**. Nếu đang dùng CLB, đánh giá khả năng multi-zone và các yêu cầu nâng cấp trước khi di chuyển.

ALB, NLB và CLB có thể dùng các mô hình hiển thị địa chỉ public/private khác nhau theo cấu hình. Một load balancer **internal-facing** chỉ phục vụ phạm vi riêng theo kiến trúc; một load balancer **Internet-facing** cần địa chỉ/public endpoint và các lớp bảo vệ được thiết lập đúng. Tên vSwitch `public` không tự làm endpoint trở nên công khai.

## 4. Kiến trúc tham khảo: DNS, ALB và ứng dụng ở hai AZ

Mục tiêu: đưa `orders.example.com` đến một ứng dụng HTTP(S) gồm nhiều replica ở AZ A và AZ B; backend không có public IP riêng. Nếu một AZ không còn phục vụ, AZ kia tiếp tục xử lý trong giới hạn công suất đã thiết kế.

```mermaid
flowchart TB
    C["Client Internet"] --> DNS["Recursive DNS / Alibaba Cloud DNS"]
    DNS --> ALBDNS["CNAME của orders.example.com\n→ DNS name của ALB"]
    C -->|HTTPS tới đích đã phân giải| ALB["Internet-facing ALB\nlistener 443 + TLS"]
    subgraph VPC["Region R — VPC 10.42.0.0/16"]
      subgraph ZA["AZ A"]
        IA["vSwitch ingress-a"]
        AA["vSwitch app-a\nECS/ACK replica A"]
        DA["Data subnet A"]
      end
      subgraph ZB["AZ B"]
        IB["vSwitch ingress-b"]
        AB["vSwitch app-b\nECS/ACK replica B"]
        DB["Data subnet B"]
      end
      SG["ALB server group\nhealth check / forwarding"]
      DB["RDS HA / data tier\nmode theo dịch vụ hỗ trợ"]
      IA --- ALB
      IB --- ALB
      ALB --> SG
      SG --> AA
      SG --> AB
      AA --> DB
      AB --> DB
      DA -. "Vị trí/HA theo edition RDS" .- DB
    end
```

**Cách hiểu sơ đồ:** ALB có tài nguyên mạng tại những AZ/vSwitch đã chọn, nhận request và chuyển tiếp đến nhóm backend khỏe. Hai mũi tên từ server group đến hai nhóm ứng dụng thể hiện mục tiêu phân phối traffic, không phải cam kết mỗi request được xử lý trong chính AZ mà client đi vào. Khả năng chuyển tiếp thực tế và địa chỉ nguồn phải theo chức năng ALB đã cấu hình.

Các bước luồng HTTPS:

1. Recursive resolver phân giải `orders.example.com` qua record CNAME tới **DNS name do ALB cung cấp**. Cache DNS giữ câu trả lời theo TTL.
2. Client mở kết nối HTTPS tới địa chỉ được phân giải; ALB có listener `443`, chứng chỉ phù hợp hostname, và điều phối theo forwarding rules.
3. ALB chuyển request tới một backend đủ điều kiện trong server group. Backend có thể là ECS/ENI/IP hoặc loại khác được ALB edition hỗ trợ; với ACK, có thể quản lý qua ALB Ingress Controller.
4. Backend phục vụ logic Orders, truy cập RDS/OSS/cache thông qua endpoint, RAM và network policy thích hợp.
5. Hệ thống ghi access log/metric, health check theo server group; đội vận hành theo dõi chất lượng request thực tế.

Tuyến HTTPS từ client đến ALB **không đồng nghĩa** tuyến ALB đến backend tự được mã hóa. Nếu bắt buộc TLS end-to-end, cấu hình HTTPS tới backend theo tính năng listener/server group được hỗ trợ và quản lý chứng chỉ nội bộ.

### 4.1. DNS là điểm khám phá dịch vụ, không thay thế khả năng HA của ALB

Khi dùng một ALB đa AZ, website thường trỏ CNAME tới DNS name của ALB, để Alibaba Cloud quản lý các địa chỉ dịch vụ theo cấu hình. Đừng tự lấy một VIP/IP tạm thời của ALB rồi đặt vào record `A` và coi đó là địa chỉ bất biến nếu sản phẩm khuyến nghị CNAME.

DNS resolver và client có thể cache kết quả; việc sửa record DNS hoặc chuyển sang ALB khác không ảnh hưởng tất cả người dùng ngay lập tức. Khi chỉ sửa backend trong cùng ALB mà không đổi hostname, quá trình phục hồi lỗi backend thường phụ thuộc health check và forwarding của ALB nhiều hơn là TTL DNS công cộng.

## 5. Đặt load balancer và backend qua nhiều AZ

### 5.1. Yêu cầu tối thiểu cho ALB đa AZ

Tài liệu Alibaba Cloud về **Create and manage ALB instances** hướng dẫn chọn **ít nhất hai Availability Zone** khi Region hỗ trợ nhiều AZ, cùng một **vSwitch trong từng AZ** để triển khai ALB. Kiểm tra tình trạng hỗ trợ ALB của từng Zone ID và đủ IP trên hai vSwitch. Với ALB Internet-facing, quản lý EIP/public network type theo cơ chế được dịch vụ hỗ trợ, vì thay AZ có thể thay đổi EIP và chi phí.

Kế hoạch tham khảo:

| Thành phần | AZ A | AZ B | Tiêu chí nghiệm thu |
| --- | --- | --- | --- |
| ALB placement | `ingress-a 10.42.20.0/24` | `ingress-b 10.42.21.0/24` | Cùng ALB instance, hai AZ khác nhau, đủ IP |
| Backend ECS/ACK | `app-a 10.42.0.0/24` | `app-b 10.42.1.0/24` | Có ít nhất một replica khỏe mỗi AZ |
| Ứng dụng | Replica A, không lưu session duy nhất trên local disk | Replica B cùng version/cấu hình tương thích | Request ở bất kỳ replica nào xử lý nhất quán |
| Dữ liệu | Theo vị trí primary/standby của RDS hoặc DB được chọn | Theo cấu hình HA thực của DB | Phù hợp RTO/RPO; đã thử failover |
| Monitoring | Log, metrics và synthetic check | Log, metrics và synthetic check | Nhận cảnh báo khi một AZ lỗi |

ALB multi-zone giúp tăng tính sẵn sàng của **lớp load balancer**; không tự đặt ECS hay database sang AZ khác. Cần tạo server group, đăng ký backend thực tế và kiểm tra chúng đang chạy trong những AZ mục tiêu.

### 5.2. Backend cân bằng hai AZ

Với ECS dùng Auto Scaling, cấu hình các vSwitch ứng dụng ở hai AZ, chính sách phân bổ phù hợp và giới hạn scaling. Với ACK, đặt worker nodes ở nhiều AZ theo khả năng cluster, dùng replica, scheduling constraints/topology spread hoặc pod anti-affinity để tránh dồn tất cả pod vào cùng một AZ; có thể dùng ALB Ingress nếu phù hợp.

Chỉ tạo `replicas: 4` **không bảo đảm** Kubernetes đặt hai pod ở mỗi AZ. Cần kiểm tra `topology.kubernetes.io/zone`, affinity/anti-affinity hoặc topology spread constraints và năng lực tài nguyên mỗi AZ.

Ví dụ minh họa phần scheduling của một workload ACK:

```yaml
# Trích đoạn Kubernetes Deployment; cần bổ sung metadata/template/container.
spec:
  replicas: 4
  template:
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: orders-api
```

Để rule trên hoạt động đúng, pod phải có nhãn `app: orders-api`, node có label zone hợp lệ, và cluster có node đủ tải ở nhiều AZ. Đây là **trích đoạn mô tả chiến lược placement**, không phải manifest có thể áp dụng độc lập.

### 5.3. Có bao nhiêu replica là đủ?

Giả sử tải đỉnh là **1.200 request/giây** và mỗi replica qua kiểm thử chịu ổn định **300 request/giây** tại latency mục tiêu. Nếu cần chịu lỗi một AZ mà không giảm khả năng xử lý, AZ còn lại phải đủ năng lực cho toàn bộ 1.200 rps, tức **ít nhất bốn replica tương đương**, cộng dự phòng theo dữ liệu đo và giới hạn thật. Thiết kế 4 replica ở AZ A và 4 ở AZ B là điểm khởi đầu dễ hiểu; không phải khuyến nghị mặc định cho mọi hệ thống.

```text
Tải peak mục tiêu                        = 1.200 rps
Năng lực đo được/replica                =   300 rps
Replica cần trong AZ sống sót tối thiểu = ceil(1.200 / 300) = 4
Thiết kế ví dụ                         = 4 tại A + 4 tại B
```

**Quan trọng:** số liệu ở ví dụ là giả định. Nếu mỗi replica chỉ đạt 300 rps trong điều kiện DB/Redis khỏe, nhưng khi AZ A lỗi thì DB failover làm tăng latency, năng lực hệ thống có thể thấp hơn. Kiểm tra cả công suất ALB, EIP/bandwidth, quota instance, database connections, rate limit và giới hạn downstream. Có thể áp dụng mô hình **N+1**, active-active hoặc active-standby tùy mục tiêu kinh doanh, nhưng phải tính năng lực còn lại khi mất một AZ.

## 6. Listener, server group và thuật toán phân phối

### 6.1. Listener

Listener quy định giao thức, cổng và chính sách nhận kết nối của ALB/NLB. Với Orders HTTP(S), thiết lập:

- `443/HTTPS`: chứng chỉ cho `orders.example.com`, TLS policy phù hợp và routing đến server group.
- `80/HTTP`: nếu phải hỗ trợ yêu cầu HTTP, có thể redirect sang HTTPS theo khả năng listener/rule, không mở backend riêng không cần thiết.
- Rule theo host/path: ví dụ `orders.example.com/api/*` đi tới nhóm `orders-api`; `orders.example.com/static/*` có thể đi tới tuyến phục vụ phù hợp nếu dịch vụ hỗ trợ.

Chứng chỉ TLS cần có domain đúng trong SAN, vòng đời gia hạn và phương án triển khai/rollback. Kiểm tra cấu hình SNI, redirect, HSTS và ứng dụng không tạo vòng lặp redirect khi đứng sau proxy.

### 6.2. Server group và backend

Server group chứa đối tượng nhận request, cổng, trọng số, health check và một số đặc tính như session persistence. Để phân tán theo AZ, thêm backend ở **hai AZ** vào cùng nhóm hoặc thiết kế các nhóm/rules theo mục tiêu routing, và luôn kiểm tra luồng thực tế bằng log.

| Tham số | Tác động | Rủi ro khi cấu hình sai |
| --- | --- | --- |
| Backend port | Cổng ứng dụng thực sự lắng nghe | Health check và request thất bại |
| Weight | Điều chỉnh tỷ lệ traffic giữa backend khỏe | Lệch tải; weight 0 sẽ không nhận request mới |
| Scheduling algorithm | Chọn backend theo thuật toán hỗ trợ | Hệ thống có thể không cân bằng như ước lượng đơn giản |
| Session persistence | Cố gắng giữ client về backend quen thuộc | Lệch tải, phụ thuộc session local, ảnh hưởng khi AZ lỗi |
| Health check | Loại backend lỗi theo tín hiệu cấu hình | Kiểm tra quá nông hoặc quá nhạy gây 503/chuyển tuyến sai |
| Connection draining | Duy trì/đóng các kết nối khi loại backend theo cơ chế hỗ trợ | Request bị cắt đột ngột khi deploy hoặc failover |

Với ứng dụng web stateless, nên lưu session ở thành phần dùng chung phù hợp (hoặc token có thiết kế đúng), tránh phụ thuộc vào RAM/local disk của một ECS. Với WebSocket, gRPC hoặc kết nối dài hạn, cần đánh giá listener/protocol, idle timeout, drain và behavior khi mất AZ; health check chuyển **kết nối mới** không có nghĩa mọi kết nối cũ tự phục hồi mà không bị gián đoạn.

## 7. Health check và các giới hạn của tự động failover

### 7.1. Thiết lập kiểm tra sức khỏe

ALB thực hiện health check theo server group, thường dựa trên HTTP/HTTPS hoặc TCP theo hỗ trợ. Với REST API, tạo endpoint `/ready` trả kết quả ổn định cho biết instance có thể nhận request.

Ví dụ phản hồi:

```http
GET /ready HTTP/1.1
Host: orders.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{"status":"ready"}
```

Trên ứng dụng thật, không nên để endpoint readiness tiết lộ secret, topology nội bộ hay dữ liệu khách hàng. Nếu health check yêu cầu đúng `Host`, path, response code hoặc protocol, phải cấu hình tương ứng để tránh bị coi là unhealthy vì truy vấn probe khác truy vấn người dùng.

**Liveness khác readiness:** liveness giúp xác định process cần khởi động lại; readiness xác định process có nên nhận request mới. Một endpoint kiểm tra quá nông có thể báo `200` dù ứng dụng không kết nối DB; endpoint quá sâu phụ thuộc vào dịch vụ chung đang lỗi có thể đánh dấu tất cả backend unhealthy cùng lúc. Chọn độ sâu phù hợp với khả năng xử lý request và chiến lược failover của hệ thống.

### 7.2. Các thông số ảnh hưởng thời gian phát hiện lỗi

| Thông số | Ý nghĩa | Trade-off |
| --- | --- | --- |
| Health check interval | Khoảng cách giữa các lần probe | Ngắn hơn có thể phát hiện lỗi nhanh hơn nhưng tăng probe |
| Timeout | Thời gian chờ phản hồi probe | Quá ngắn dễ gây false negative khi mạng/GC dao động |
| Unhealthy threshold | Số lần lỗi liên tiếp để coi backend không khỏe | Thấp hơn phản ứng nhanh, dễ dao động |
| Healthy threshold | Số lần thành công để nhận lại traffic | Cao hơn giảm flapping nhưng kéo dài thời gian quay lại |
| HTTP status/path | Tín hiệu đánh giá đúng hoạt động | Kiểm tra sai path/Host khiến tất cả backend bị loại |

Ví dụ interval 5 giây, unhealthy threshold 3 và timeout 2 giây **không có nghĩa chính xác 15 giây là chuyển tuyến hoàn tất**. Còn có thời điểm bắt đầu probe, xử lý trạng thái, các kết nối đang tồn tại, timeout ở client và các thành phần khác. Đo thời gian phục hồi thực tế bằng thử nghiệm, không dùng phép nhân interval × threshold làm SLA.

### 7.3. Trường hợp đặc biệt: toàn bộ server group unhealthy

Tài liệu Alibaba Cloud ALB về health checks mô tả hành vi **fail-open**: nếu tất cả backend của một server group cùng bị đánh dấu unhealthy, ALB vẫn có thể thử phân phối lưu lượng tới các backend theo thuật toán thay vì từ chối ngay mọi request. Điều này giảm khả năng cắt toàn bộ traffic do health check quá nghiêm ngặt, nhưng **không bảo đảm các request thành công**.

Ví dụ DB chung lỗi khiến cả bốn backend AZ A và bốn backend AZ B trả health check `503`. Khi đó tất cả backend có thể bị đánh dấu unhealthy; ALB không có nơi khỏe để chuyển đến. Cần cảnh báo ở cả lớp ALB lẫn ứng dụng, sửa dependency/health policy, không coi hành vi fail-open là khả năng dự phòng AZ.

**Cách kiểm thử:** chủ động làm lỗi đúng một backend trong lab và xác nhận request mới được chuyển sang backend khỏe. Sau đó mô phỏng toàn server group không khỏe trong lab để quan sát mã lỗi/thời gian phản hồi và cảnh báo; không làm trên Production.

### 7.4. Cho phép lưu lượng health check qua security controls

ALB có địa chỉ nguồn riêng phục vụ giao tiếp backend và probes; dải nguồn có thể khác giữa **ALB upgraded** và **ALB cũ**. Theo tài liệu ALB hiện hành, upgraded ALB dùng local IP thuộc vSwitch của ALB, trong khi non-upgraded ALB có thể dùng dải `100.64.0.0/10` cho health check. Đừng hardcode một dải trong security group chỉ vì đọc ví dụ; kiểm tra loại instance và địa chỉ nguồn hiển thị ở console.

Khi Security Group, Network ACL, iptables hoặc phần mềm an ninh chặn health check, ALB sẽ coi backend unhealthy dù ứng dụng vẫn có thể phục vụ. Cấu hình allowlist dựa trên nguồn thực sự của ALB, cổng backend, phạm vi VPC và cơ chế của loại LB đang sử dụng.

## 8. Bảo mật đường vào và địa chỉ nguồn của client

Đường vào Internet là ranh giới tin cậy cao:

```text
Internet client
      |
  DNS / HTTPS
      |
  Anti-DDoS / WAF (nếu tích hợp)
      |
  ALB listener 443 + TLS
      |
  Backend allowlist / Security Group
      |
  ECS / ACK private subnet
      |
  RDS / OSS / dịch vụ phụ thuộc (IAM + network policy)
```

| Lớp | Kiểm soát gợi ý | Điểm kiểm chứng |
| --- | --- | --- |
| DNS | Quản trị zone, quyền thay record, TTL hợp lý | CNAME trỏ đúng DNS name của ALB |
| Internet exposure | Chỉ endpoint công khai cần thiết | Backend ECS không có public endpoint không cần thiết |
| TLS | Certificate hợp lệ, chính sách TLS, gia hạn | SNI/SAN và HTTPS hoạt động với domain thật |
| WAF/Anti-DDoS | Bật theo kiến trúc và khả năng tích hợp thực tế | Chính sách không chặn nhầm traffic hợp lệ; log hữu ích |
| ALB listener/routing | Chỉ port/rule cần thiết, hạn chế default catch-all | Host/path sai không bị đưa vào backend nhạy cảm |
| Network | SG/NACL cho ingress từ LB đến app, app đến DB | Internet không truy cập thẳng ECS/DB |
| Identity và data | RAM Role, quyền OSS/RDS, mã hóa và secret | Backend chỉ có quyền dịch vụ cần thiết |
| Audit | Access log, config change, metrics, cảnh báo | Truy vết request và thay đổi cấu hình |

**Địa chỉ IP client:** khi traffic đi qua ALB/proxy, backend có thể quan sát địa chỉ của proxy và header chuyển tiếp như `X-Forwarded-For` theo thiết lập. Chỉ tin tưởng các header do **proxy thực sự được tin cậy** cung cấp; nếu backend mở trực tiếp cho Internet và tự tin vào header client gửi thì có thể bị giả mạo nguồn. Đặt ranh giới proxy/forwarded-header trong ứng dụng rõ ràng và xác minh bằng request thật.

Nếu ALB tích hợp WAF, CDN hoặc nhiều proxy, cần phân biệt IP người dùng ở tầng edge, IP backend quan sát và chuỗi header, đặc biệt khi cấu hình rate limit, audit hoặc allowlist.

## 9. Tầng dữ liệu và dependency khi một AZ bị lỗi

Đường vào chỉ thực sự hữu ích nếu backend còn khả năng xử lý nghiệp vụ. Ví dụ:

- **RDS:** chọn cấu hình HA theo edition/engine/AZ hỗ trợ; đo thời gian failover và tình trạng reconnect của connection pool.
- **Redis/cache:** dùng mode có dự phòng phù hợp; ứng dụng có chiến lược retry/backoff và không xem cache là nguồn dữ liệu duy nhất.
- **Message queue/event:** xác định độ bền dữ liệu, retry và idempotency khi consumer đổi AZ.
- **OSS:** dùng endpoint và policy phù hợp; không tự suy ra placement hay replication của OSS từ AZ của ECS.
- **Session:** tránh lưu duy nhất trên memory của một replica; thiết kế cookie/session/token phù hợp khi backend bị thay thế.
- **DNS nội bộ:** xác định tên service/endpoint trong VPC; không hardcode IP của một ECS hoặc một DB primary.

Nếu failover database ngắt kết nối đang có, app phải xử lý retry và khởi tạo connection mới trong phạm vi an toàn; HTTP frontend đa AZ không tự làm giao dịch đang dở dang hoàn tất.

### 9.1. Phân biệt đa AZ và đa Region

ALB đa AZ hoạt động trong phạm vi **một Region** theo cấu hình instance. Nó giúp xử lý một số sự cố cấp AZ, nhưng không tự bảo vệ trước sự cố cả Region. Nếu yêu cầu DR cấp Region, cần thêm kiến trúc đa Region gồm endpoint/load balancer riêng ở từng Region, đồng bộ dữ liệu, điều phối DNS/GTM và runbook failover/rollback.

Không trỏ tất cả lưu lượng đến một Region rồi gọi đó là đa Region chỉ vì cấu hình DNS record ở nhà cung cấp toàn cầu.

## 10. Sử dụng ALB Ingress trong ACK

Đối với ứng dụng chạy trong **Container Service for Kubernetes (ACK)**, có thể dùng **ALB Ingress** để quản lý việc đưa Kubernetes Service ra ngoài qua ALB. Cần cấu hình ingress controller/AlbConfig theo phiên bản hỗ trợ, chọn hai vSwitch ở hai AZ cho ALB, listener và rule. Server group/backend registration được controller điều phối theo mô hình triển khai.

Sơ đồ logic:

```text
orders.example.com
       |
    Public ALB (AZ A + AZ B)
       |
    Ingress Rule: host=orders.example.com, path=/api
       |
    Kubernetes Service: orders-api
       |
    Pods trên node AZ A và AZ B
```

Ví dụ Ingress ở mức cú pháp Kubernetes chung, **chưa bao gồm** cấu hình controller, certificate, class và ALB instance cụ thể:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: orders-ingress
  namespace: orders
spec:
  ingressClassName: alb
  rules:
    - host: orders.example.com
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: orders-api
                port:
                  number: 8080
```

Ví dụ chỉ làm rõ ánh xạ **hostname → path → Kubernetes Service**, không phải tệp hoàn chỉnh để phát hành HTTPS. Cách khai báo `AlbConfig`, class, listener HTTPS, chứng chỉ, service type và annotations phụ thuộc version ACK/ALB Ingress Controller. Dùng tài liệu tương ứng với version đang chạy.

**Điểm kiểm tra:** kiểm tra cả **placement của ALB** lẫn **placement của pod**. Một ALB đa AZ với các pod dồn trong một AZ vẫn có điểm lỗi ở ứng dụng. Cần xác minh topology spread, node capacity, endpoint readiness, IP/ENI trong các vSwitch và hành vi lúc node bị drain.

## 11. Triển khai có kiểm soát và rollback

### 11.1. Thay phiên bản backend mà giữ nguyên điểm vào

Khi đã có ALB production đa AZ, lựa chọn ít phụ thuộc DNS hơn là giữ `orders.example.com` trỏ cùng ALB và thay đổi server group/routing/backend có kiểm soát.

Các chiến lược có thể gồm:

1. **Rolling deployment:** thay dần ECS/pod, bảo đảm số replica khỏe tối thiểu tại cả hai AZ.
2. **Blue/green:** chuẩn bị server group mới đã qua health check; chuyển rule sang nhóm mới, giữ nhóm cũ để rollback.
3. **Canary:** chia traffic theo tỷ lệ bằng chức năng weighted forwarding của ALB edition/listener khi hỗ trợ; đo traffic HTTP thực tế thay vì dựa vào DNS weighting để ước lượng request.

Tất cả các chiến lược phải tính đến session persistence, connection draining, timeout và thay đổi schema dữ liệu. Nếu ứng dụng cũ không tương thích với schema mới, đổi rule của ALB về server group cũ chưa đủ để rollback nghiệp vụ.

### 11.2. Thay ALB mới

Nếu cần tạo ALB mới để thay ALB cũ, chuẩn bị listener/TLS/server group/health check, kiểm thử bằng hostname thực mà không đổi DNS trước. Sau đó giảm TTL DNS **trước ít nhất một TTL cũ** nếu thay đổi CNAME, lập mốc T0, giữ cả ALB cũ và mới phục vụ đến khi cache phân tán giảm, và có bản ghi rollback.

DNS cache không cho phép đổi đồng thời tất cả client trong một giây. Khả năng HA đa AZ của ALB mới không làm TTL DNS cũ biến mất. Đừng giải phóng ALB cũ ngay sau thao tác đổi record.

### 11.3. Điều kiện go/no-go

Trước mỗi đợt triển khai, xác nhận:

- Hai AZ có backend khỏe, capacity và IP dự phòng.
- ALB listener, TLS/Host/path routing và health check hoạt động từ endpoint thực.
- Hệ thống lưu trữ/dữ liệu và thông tin xác thực có thể phục vụ cả phiên bản cũ và mới trong thời gian chuyển tiếp.
- Dashboard và cảnh báo đang hoạt động, xác định người trực vận hành và ngưỡng rollback.
- Có phương án phục hồi định tuyến, DNS hoặc deployment với thời gian dự kiến do doanh nghiệp tự đặt từ kết quả diễn tập.

## 12. Quan sát, đo độ sẵn sàng và khả năng chịu lỗi

Để biết ingress thực sự khỏe, phải đo theo **trải nghiệm người dùng** thay vì chỉ nhìn trạng thái `Healthy` của ALB:

| Chỉ số | Dấu hiệu | Ứng dụng |
| --- | --- | --- |
| Request rate/QPS | Lưu lượng qua LB và từng AZ/backend | Phát hiện chuyển tải và lệch vùng |
| HTTP 4xx/5xx | Lỗi client, auth, backend hoặc load balancer | Phân biệt lỗi ứng dụng và lỗi network |
| p95/p99 latency | Độ trễ đuôi request | Phát hiện backend thiếu tải hoặc DB failover chậm |
| Healthy backend count | Số backend đủ điều kiện tại mỗi AZ | Phát hiện mất năng lực dự phòng |
| New/active connections | Tải kết nối và ảnh hưởng keep-alive | Phát hiện ngưỡng/connection drain |
| TLS/handshake failures | Lỗi chứng chỉ, protocol hoặc tài nguyên | Nghiệm thu HTTPS và bản nâng cấp TLS |
| ALB access logs | Host/path/status/source IP/latency theo trường được hỗ trợ | Điều tra sự cố và xác minh routing |
| Synthetic transaction | Đăng nhập/đặt hàng mô phỏng từ nhiều mạng | Kiểm tra đầu-cuối gồm DNS, TLS, ALB, app và data |
| DNS resolution | Record CNAME, TTL, resolver response | Phát hiện trỏ sai đích hoặc cutover chưa hội tụ |
| Cost metrics | LB CU/LCU, EIP/bandwidth, traffic, backend | Đối chiếu chi phí khi tăng vùng/tải |

Các metric và công thức tính phí cụ thể phụ thuộc dịch vụ, edition và thời điểm. Tích hợp **CloudMonitor**, access logs (ví dụ Log Service/SLS theo tính năng hỗ trợ) và monitoring ứng dụng. Thiết lập cảnh báo theo tác động kinh doanh: tỷ lệ checkout thất bại, backend khỏe dưới ngưỡng, một AZ không có replica, latency tăng vượt mục tiêu.

### 12.1. Các mục tiêu SLO minh họa

Giả sử doanh nghiệp đặt SLO `99,9%` cho đường API trong tháng, cùng ngưỡng latency p95 và tỷ lệ lỗi. Mục tiêu này là một cam kết vận hành **do đội tự xác định**, không phải SLA mặc định của Alibaba Cloud. Khi tính availability, phải xác định phạm vi đo: thành công từ client ngoài Internet đến API thật, hay chỉ là listener trả TCP/HTTP.

Nếu ALB còn khỏe nhưng ứng dụng không kết nối RDS được, SLO end-to-end vẫn có thể thất bại. Vì vậy dashboard LB là cần thiết nhưng không đủ.

## 13. Bài thực hành: xây dựng đường HTTPS đa AZ cho Orders

**Bối cảnh:** Doanh nghiệp muốn đưa ứng dụng Orders trên ECS/ACK lên Alibaba Cloud. Trong Region được chọn có hai AZ hỗ trợ ALB và loại instance phù hợp. Ứng dụng nhận HTTPS tại `orders.example.com`, backend HTTP nội bộ cổng `8080`, lưu dữ liệu ở RDS và cần phục vụ tiếp khi một AZ lỗi.

### 13.1. Nhiệm vụ

1. **Thiết kế mạng:** chọn VPC `10.42.0.0/16`, tạo hai vSwitch ingress `10.42.20.0/24` (AZ A), `10.42.21.0/24` (AZ B), hai vSwitch app `10.42.0.0/24` và `10.42.1.0/24`. Tính IP có thể dùng và nêu lý do không chồng CIDR.
2. **Chọn LB:** giải thích vì sao dùng ALB thay NLB cho HTTPS/Host/path routing; nêu trường hợp nào nên chọn NLB.
3. **Tạo ALB đa AZ:** chọn đúng Region/VPC/hai Zone ID/vSwitch, cấu hình Internet-facing theo yêu cầu và kiểm tra IP dự phòng ở cả hai vSwitch.
4. **Tạo server group:** đăng ký backend ở cả AZ, port 8080, readiness endpoint `/ready`, ngưỡng health check phù hợp. Bảo đảm traffic không bị dồn toàn bộ vào một AZ.
5. **HTTPS và DNS:** cấu hình listener 443, certificate hợp lệ cho domain lab, rule host/path, CNAME tới DNS name của ALB. Kiểm tra end-to-end với đúng SNI/Host.
6. **Bảo mật:** chặn Internet trực tiếp tới ECS/RDS; chỉ cho ALB/health probe truy cập cổng backend hợp lệ, giới hạn app→DB, cấu hình WAF hoặc phương án bảo vệ khi phù hợp.
7. **Capacity:** giả định peak 1.200 rps và năng lực replica đã đo 300 rps; tính số replica tối thiểu tại AZ sống sót và thử nghiệm với tải phù hợp.
8. **Failover:** vô hiệu hóa một backend, sau đó một nhóm backend AZ A trong môi trường lab; quan sát số request thành công, latency, health check và connection reset.
9. **Rollback:** thực hiện canary/blue-green giữa hai server group nếu edition hỗ trợ và ghi lại các bước phục hồi về nhóm cũ.
10. **Vận hành:** lập dashboard, cảnh báo, chi phí ALB/EIP/ECS/RDS và sơ đồ người chịu trách nhiệm.

**Lưu ý:** Nếu chỉ làm bài thiết kế, có thể mô phỏng placement và tính toán capacity; không bắt buộc tạo tài nguyên có phí. Khi dùng lab thật, phải có quyền thử nghiệm và dọn tài nguyên theo quy trình sau khi hoàn tất.

### 13.2. Bảng kiểm thử nghiệm thu

| Mã | Kịch bản | Kết quả mong đợi và bằng chứng |
| --- | --- | --- |
| T01 | Tra cứu `orders.example.com` | CNAME đến DNS name ALB; HTTPS đúng chứng chỉ |
| T02 | Kiểm tra placement | ALB có hai AZ/vSwitch khác nhau, backend có replica khỏe ở hai AZ |
| T03 | Truy cập API bình thường | HTTP 200 và nội dung hợp lệ; latency trong ngưỡng |
| T04 | Vô hiệu hóa một ECS/pod AZ A | ALB dừng gửi request mới đến backend unhealthy sau khi health check phát hiện |
| T05 | Ngừng nhóm backend AZ A (trong lab) | AZ B tiếp tục xử lý; đủ công suất trong ngưỡng đã đặt |
| T06 | Cố gọi port backend trực tiếp từ Internet | Kết nối bị chặn theo security controls |
| T07 | Truy vấn DB từ backend hợp lệ | Thành công, không mở truy cập từ nguồn ngoài phạm vi |
| T08 | Xoá/cô lập kết nối backend trong khi có request | Quan sát draining/timeout/connection errors, báo cáo tác động |
| T09 | Thử toàn bộ server group unhealthy trong lab | Ghi nhận fail-open/bản ghi lỗi thực tế, cảnh báo và cách phục hồi |
| T10 | Chuyển traffic giữa blue/green server groups | Tỷ lệ HTTP thực tế phù hợp kỳ vọng; rollback hoạt động |

**Yêu cầu bằng chứng:** sơ đồ topology, bảng CIDR/AZ, ảnh/chỉ số ALB backend health, cấu hình TLS/host routing, kết quả `curl` từ client, metric và log trước/sau lỗi, ghi nhận RTO thực tế và giới hạn quan sát.

### 13.3. Ví dụ lệnh kiểm chứng từ client

```bash
# Kiểm tra DNS CNAME và đích đã phân giải
dig orders.example.com CNAME +noall +answer
dig orders.example.com A +noall +answer

# Kiểm tra TLS, redirect, header và response
curl -v https://orders.example.com/health

# Thử lại nhiều lần để quan sát status; vẫn cần metric/log LB
for n in 1 2 3 4 5; do
  curl -sS -o /dev/null -w "%{http_code} %{time_total}\n" \
    https://orders.example.com/api/orders/health
done
```

Tên miền trong ví dụ chỉ là placeholder. Lệnh `curl` không thể tự chứng minh request đã đi tới AZ nào nếu ứng dụng không phát ra thông tin phục vụ kiểm thử hoặc không đối chiếu access log; đừng đưa thông tin nội bộ nhạy cảm vào response production chỉ để phục vụ lab.

## 14. Xử lý những sự cố điển hình

| Triệu chứng | Giả thuyết cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| Không tạo được ALB đa AZ | Chọn sai Zone ID, thiếu vSwitch hoặc không đủ IP | Xem thông tin AZ hỗ trợ, CIDR/IP khả dụng, quota |
| CNAME trỏ ALB nhưng HTTPS lỗi | Chứng chỉ không khớp domain, listener/SNI sai | Kiểm tra TLS/SAN, rule Host và certificate lifecycle |
| Tất cả backend bị unhealthy | Probe source bị chặn, sai path/Host/port, readiness phụ thuộc DB lỗi | Kiểm tra health check và các lớp SG/NACL/firewall/ứng dụng |
| API trả 502/503 nhiều dù LB còn chạy | Backend timeout, exception, cạn connection pool, server group không có backend khỏe | Quan sát access log, metric backend và dependency |
| Mất AZ A thì toàn bộ ứng dụng lỗi | Replica chỉ ở A; DB hoặc dependency single AZ; AZ B không đủ tải | Kiểm tra placement, dữ liệu và diễn tập failover end-to-end |
| Backend ở AZ B không nhận traffic | Weight bằng 0, health check fail, sai server group/rule | Kiểm tra weights, trạng thái và target rule |
| Client thấy lỗi trong đợt deploy | Backend bị loại đột ngột, connection draining/timeout không phù hợp | Tinh chỉnh lifecycle, graceful shutdown và readiness |
| Truy vấn DNS còn trỏ ALB cũ | Recursive resolver cache CNAME cũ | Kiểm tra authoritative và TTL, duy trì ALB cũ khi cutover |
| Lệch tỷ lệ traffic giữa các AZ | Session stickiness, weight, công suất hay thuật toán phân phối | Kiểm tra request log, metric và cấu hình server group |
| Chỉ người dùng IPv6 bị lỗi | AAAA/dual-stack, cấu hình public IPv6, gateway hoặc TLS | Kiểm tra type record và khả năng dual-stack thực tế |

**Quy trình chẩn đoán theo đường request:** xác định hostname client dùng → record DNS trả về → kết nối tới ALB public/private endpoint → listener/TLS/rule → server group → health/weight backend → SG/NACL → ứng dụng → DB/OSS/queue. Ghi rõ account, VPC, AZ, backend ID, thời điểm, request ID và phạm vi ảnh hưởng, sau đó thử lại đúng luồng.

## 15. Chi phí và giới hạn vận hành

Triển khai đa AZ tăng tính sẵn sàng nhưng có thể thay đổi chi phí:

- **ALB/NLB:** instance usage và các đơn vị xử lý/lưu lượng theo mô hình giá, edition và Region.
- **EIP/Internet bandwidth:** chi phí địa chỉ, băng thông hoặc traffic public tùy gói.
- **ECS/ACK:** replica dự phòng, node và IP/ENI theo cách triển khai; cần đủ công suất khi mất AZ.
- **RDS/cache/queue:** cấu hình HA hoặc bản sao theo nhu cầu ứng dụng.
- **Cross-AZ traffic:** traffic giữa AZ có thể chịu chi phí hoặc độ trễ khác nhau theo từng dịch vụ và hướng truyền.
- **Observability/WAF:** lưu log, giám sát, bảo mật và yêu cầu retention.

Không lấy ví dụ giá cố định áp dụng cho mọi môi trường. Khi lập budget, ghi Region, số AZ, edition, peak rps/connections, lượng dữ liệu, dung lượng backend, EIP mode, tỷ lệ cross-AZ và biểu phí đang áp dụng. Có thể tối ưu chi phí bằng right-sizing và Auto Scaling, nhưng cần giữ năng lực phục hồi tối thiểu thay vì tắt toàn bộ capacity dự phòng.

## 16. Checklist thiết kế trước Production

- [ ] Chọn Region có ít nhất hai AZ hỗ trợ tất cả dịch vụ cần dùng.
- [ ] ALB hoặc NLB dùng vSwitch ở hai AZ khác nhau; đủ IP cho co giãn và health checks.
- [ ] Backend ECS/ACK có replica khỏe ở hai AZ, có kiểm soát placement.
- [ ] AZ còn lại có đủ capacity cho peak/critical traffic theo kết quả load test.
- [ ] Có HTTPS listener, certificate, SNI/Host/path routing và CNAME đúng đích.
- [ ] Health check đúng endpoint, threshold và source allowlist; có giám sát trạng thái toàn server group unhealthy.
- [ ] Đường Internet→LB→app→data được bảo vệ bằng network policy, TLS/IAM và log.
- [ ] Session, queue, database và cache có phương án HA/khôi phục nhất quán với RTO/RPO.
- [ ] Có canary/rollback và kế hoạch giữ endpoint cũ khi đổi DNS.
- [ ] Đã diễn tập mất backend, mất AZ và phục hồi dữ liệu trong lab, có bằng chứng kết quả.
- [ ] Dashboard theo request thực tế, backend per AZ, độ trễ, 5xx và chi phí hoạt động.

## 17. Tài liệu Alibaba Cloud tham khảo

- [Create and manage ALB instances](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances) — chọn AZ/vSwitch, dự phòng IP và network type.
- [What is Application Load Balancer (ALB)?](https://www.alibabacloud.com/help/en/slb/application-load-balancer/what-is-alb) — chức năng L7, kiến trúc và hiệu năng.
- [Configure and manage ALB health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check) — ngưỡng, địa chỉ health probes và fail-open.
- [Create and manage ALB server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group) — backend, weights, persistence và health check.
- [Listener forwarding rules](https://www.alibabacloud.com/help/en/slb/application-load-balancer/manage-forwarding-rules-for-a-listener) — host/path routing và điều phối server groups.
- [Create and manage NLB instances](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/create-and-manage-an-nlb-instance) — L4 multi-zone và yêu cầu IP.
- [ALB Ingress in ACK](https://www.alibabacloud.com/help/en/slb/application-load-balancer/use-an-alb-ingress-to-expose-services-in-an-ack-cluster) — AlbConfig, ingress và vSwitch đa AZ.
- [Cloud Config: SLB multi-zone](https://www.alibabacloud.com/help/en/cloud-config/latest/slb-instance-multi-zone) — kiểm tra tính tuân thủ multi-zone của SLB được hỗ trợ.

**Ghi chú triển khai:** Những địa chỉ, con số tải, port, hostname và sơ đồ trong bài là ví dụ. Khả năng multi-zone, cấu hình IP, loại server group, mức phí, dải nguồn probe, công thức tính hiệu năng và tính năng ingress có thể khác theo Region, edition và phiên bản Alibaba Cloud. Cần kiểm tra tài liệu của đúng sản phẩm đang sử dụng và xác minh bằng thử nghiệm trong môi trường được phép trước khi đưa hệ thống vào Production.
