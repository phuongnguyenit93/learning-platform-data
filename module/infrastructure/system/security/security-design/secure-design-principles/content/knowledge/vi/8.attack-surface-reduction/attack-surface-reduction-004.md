# Giảm protocol và port mở

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao một giao thức hoặc cổng được lắng nghe, định tuyến hay cho phép từ một vùng mạng khác có thể mở rộng **bề mặt tấn công** (*attack surface*).
2. Phân biệt **listener**, cổng được firewall cho phép, endpoint có thể tiếp cận và chức năng thật sự được công khai.
3. Xác định ranh giới tin cậy; lập danh mục các giao thức, cổng, hướng kết nối và chủ thể cần truy cập trước khi triển khai.
4. Thiết kế nguyên tắc **chỉ mở những kết nối cần thiết**, áp dụng mặc định từ chối, giới hạn cả ingress và egress, phân tách mạng quản trị.
5. Kiểm tra thực tế cấu hình ứng dụng, hệ điều hành, container, cloud và Kubernetes; phát hiện drift giữa thiết kế và deployment.
6. Đánh giá quyết định đóng/mở cổng qua bài kiểm thử cho phép và từ chối, cân đối an toàn với sẵn sàng và nhu cầu vận hành.

## 1. Càng nhiều đường đi vào hệ thống, càng nhiều điểm phải bảo vệ

Trong **secure design**, giảm bề mặt tấn công là loại bỏ hoặc thu hẹp những cách mà một tác nhân có thể tương tác với tài sản của hệ thống. Ở lớp mạng, những cách đó thường biểu hiện qua **giao thức**, **cổng**, **địa chỉ lắng nghe**, **đường định tuyến** và **quy tắc cho phép kết nối**.

Một API có thể chỉ cần nhận HTTPS từ Internet qua cổng TCP 443. Nhưng nếu quá trình triển khai còn làm lộ cổng debug, dashboard metrics, endpoint quản trị, cơ sở dữ liệu hoặc dịch vụ nội bộ, kẻ tấn công sẽ có thêm những nơi để dò tìm, khai thác lỗi, thử thông tin xác thực hoặc làm quá tải.

Mục tiêu không phải là “đóng toàn bộ cổng”. Mục tiêu là **mỗi đường truy cập đều có lý do nghiệp vụ, nguồn truy cập, đích, giao thức, cổng, phương thức xác thực, kiểm soát quyền và chủ sở hữu rõ ràng**. Phần không cần thiết cần bị loại bỏ; phần bắt buộc tồn tại phải được hạn chế phù hợp.

> **Nguyên tắc:** Hãy thiết kế sao cho một thành phần chỉ có thể bị gọi từ những chủ thể, vùng mạng và giao thức cần thiết cho nhiệm vụ của nó; ngay cả khi kết nối được thiết lập, ứng dụng vẫn phải kiểm tra danh tính và quyền tại ranh giới tài nguyên.

### 1.1. Những khái niệm dễ nhầm

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Listener** | Tiến trình đang chờ kết nối trên địa chỉ/giao thức/cổng | API lắng nghe TCP 8080 trên `0.0.0.0` |
| **Port được cho phép** | Firewall, security group hoặc policy cho phép luồng đi qua | Security group cho Internet tới TCP 8080 |
| **Endpoint tiếp cận được** | Bên gọi thật sự có đường mạng đến dịch vụ sau routing, NAT, policy và trạng thái runtime | Người ngoài Internet gọi được API qua public load balancer |
| **Dịch vụ được công khai** | Chức năng ứng dụng có thể sử dụng qua endpoint | `/health`, `/admin` hoặc API tài liệu được route chung qua 443 |
| **Attack surface** | Tập điểm tương tác có thể bị lạm dụng, ở mạng và các lớp khác | Cổng, endpoint, webhook, parser, thư viện, quyền quản trị |

Một listener trên `127.0.0.1:9090` thường chỉ chấp nhận kết nối từ cùng network namespace; điều này khác với lắng nghe trên `0.0.0.0:9090` ở mọi địa chỉ IPv4 cục bộ. Tuy nhiên, container, sidecar, reverse proxy, tunnel hoặc port-forward có thể làm thay đổi ai thực sự tiếp cận được dịch vụ. **Không suy ra phạm vi phơi lộ chỉ từ địa chỉ bind.**

Cổng “mở” không tự động có lỗ hổng, và “không mở cổng TCP” không chứng minh an toàn tuyệt đối. Dịch vụ sử dụng UDP, HTTP qua một reverse proxy hoặc giao thức khác vẫn có thể bị truy cập. Cần đánh giá **đường đi và hành vi thực tế**, không chỉ đếm số cổng.

### 1.2. Giao thức và cổng không phải một thứ

TCP 443 thường phục vụ HTTPS, trong khi HTTP/3 sử dụng QUIC trên UDP 443. Hai luồng này phải được xét riêng nếu policy phân biệt giao thức. TCP 53 và UDP 53 đều có thể được dùng cho DNS tùy tình huống. Một cổng TCP 443 cũng có thể phục vụ nhiều endpoint và nhiều ứng dụng khác nhau dựa trên hostname hoặc đường dẫn.

Vì vậy, khi viết danh mục bề mặt mạng, ít nhất cần lưu **địa chỉ đích, giao thức truyền tải (TCP/UDP...), cổng, nguồn được phép, chức năng ứng dụng và cách bảo vệ**. Ghi “port 443 là an toàn” là không đủ.

## 2. Bắt đầu từ tài sản, luồng dữ liệu và ranh giới tin cậy

Giả sử nền tảng quản lý tài liệu gồm trình duyệt người dùng, cổng HTTPS, Document API, cơ sở dữ liệu, hệ thống theo dõi metrics và kênh quản trị.

```mermaid
flowchart LR
    INTERNET["Internet<br/>người dùng"]
    EDGE["Public gateway<br/>TCP 443"]
    API["Document API<br/>TCP 8080 nội bộ"]
    DB[("Database<br/>TCP 5432 nội bộ")]
    MON["Monitoring collector"]
    ADM["Quản trị viên<br/>qua kênh quản trị"]
    MGMT["Management boundary"]

    INTERNET -->|"HTTPS 443"| EDGE
    EDGE -->|"TCP 8080 được giới hạn"| API
    API -->|"TCP 5432 được giới hạn"| DB
    MON -->|"Metrics, chỉ nguồn được phép"| API
    ADM --> MGMT
    MGMT -->|"Quản trị được xác thực"| API
```

Những đường nối trong sơ đồ là **luồng cần được phép theo chính sách**, không ngụ ý rằng mạng nội bộ đáng tin tuyệt đối. Mỗi lần đi từ Internet sang gateway, gateway sang API, API sang database hoặc miền quản trị sang workload đều là một **ranh giới tin cậy** phải được xác minh.

Với từng luồng, hãy trả lời:

1. **Ai gọi?** Người dùng Internet, gateway, workload, collector, job nền hay người vận hành?
2. **Gọi để làm gì?** Trả API công khai, truy vấn dữ liệu, thu thập metrics, khôi phục hoặc quản trị?
3. **Từ đâu tới đâu?** Phạm vi Internet, namespace, subnet, VPC, tài khoản cloud và cả IPv4/IPv6.
4. **Giao thức nào?** TCP, UDP, TLS, SSH, giao thức cơ sở dữ liệu, HTTP/2, HTTP/3...?
5. **Tài nguyên nào bị phơi lộ?** Endpoint, lệnh quản trị, secret, metadata, dữ liệu tenant hay chức năng nguy hiểm?
6. **Nếu nguồn hoặc đích bị chiếm quyền thì sao?** Kẻ tấn công có thể kết nối thêm tới vùng nào?
7. **Cách chứng minh?** Cấu hình cuối sau triển khai, kiểm tra kết nối hợp lệ và thử các đường lẽ ra phải bị từ chối.

### 2.1. Danh mục kết nối mong muốn

| Nguồn | Đích | Giao thức/cổng | Phạm vi | Quyết định |
| --- | --- | --- | --- | --- |
| Internet | Public gateway | TCP 443 / HTTPS | Public | Cho phép; áp dụng TLS, xác thực/giới hạn yêu cầu theo chức năng |
| Internet | Document API trực tiếp | TCP 8080 | Public | **Từ chối**; đi qua gateway được quản lý |
| Gateway | Document API | TCP 8080 | Network/identity của gateway | Cho phép riêng luồng cần thiết |
| Document API | Database | TCP 5432 | Danh tính/vùng ứng dụng được chỉ định | Cho phép cùng xác thực DB và quyền tối thiểu |
| Internet | Database | TCP 5432 | Public | **Từ chối** |
| Monitoring collector | Metrics endpoint | Cổng/đường endpoint đã định | Vùng giám sát | Cho phép chỉ nguồn cần thiết và có kiểm soát truy cập |
| Internet | Metrics endpoint | Bất kỳ | Public | **Từ chối** |
| Người vận hành | Kênh quản trị | Theo thiết kế quản trị | Nguồn quản trị xác thực | Cho phép có điều kiện |
| Workload | Dịch vụ ngoài | Cổng/đích được phê duyệt | Egress | Cho phép theo nhu cầu; mặc định giới hạn |

Cổng trong bảng là **ví dụ thiết kế**, không phải khuyến nghị mở chúng cho mọi hệ thống. Một số sản phẩm không cần database trực tiếp, metrics listener hoặc SSH; khi đó hãy loại bỏ luồng tương ứng.

## 3. Tìm toàn bộ protocol và port trước khi đóng bớt

Rủi ro phổ biến là chỉ kiểm kê cổng nằm trong tài liệu triển khai, bỏ sót những điểm mở từ runtime hoặc công cụ vận hành. Cần kiểm kê cả **đường nhận kết nối (ingress)** và **đường gọi đi (egress)**.

### 3.1. Nhóm điểm phơi lộ cần tìm

| Nhóm | Ví dụ | Rủi ro khi bị bỏ sót |
| --- | --- | --- |
| **API nghiệp vụ** | HTTP, gRPC, WebSocket, webhook | Endpoint không có phân quyền hoặc còn đường gọi cũ |
| **Giao diện quản trị** | SSH, remote management, admin web UI | Leo quyền, thao tác nhạy cảm ngoài luồng quản lý |
| **Công cụ debug** | Remote debugger, profiler, dev console | Có thể lộ dữ liệu, sửa trạng thái hoặc thực thi mã |
| **Giám sát** | Metrics, tracing receiver, health endpoint | Rò metadata nội bộ hoặc nhận dữ liệu giả mạo |
| **Cơ sở dữ liệu/cache/queue** | PostgreSQL, Redis, message broker | Truy cập trực tiếp dữ liệu hoặc điều khiển tác vụ |
| **Control plane** | Kubernetes API, service discovery, secret manager | Mở rộng quyền tới hạ tầng khác |
| **Giao thức phụ trợ** | DNS, thời gian, đồng bộ, agent update | Mở đường kết nối rộng hoặc phụ thuộc vận hành |
| **Cổng động** | RPC, dịch vụ yêu cầu thêm cổng điều khiển/dữ liệu | Cho phép dải cổng quá rộng vì chưa hiểu giao thức |
| **Đường vòng** | Port-forward, tunnel, proxy, IPv6, load balancer phụ | Vượt qua firewall hoặc thiết kế ingress đã duyệt |

Khả năng bị tấn công không chỉ đến từ việc có listener. Ví dụ, một webhook được route qua cổng 443 vẫn là một endpoint mới cần xác thực nguồn và giới hạn dữ liệu. Một ứng dụng tải URL tùy ý từ client cũng có thể mở rộng bề mặt **egress**, dẫn tới truy cập những địa chỉ nội bộ mà người ngoài không tới được trực tiếp.

### 3.2. Kiểm kê từ ba góc nhìn

**Từ cấu hình mong muốn:** manifest cuối sau khi render, container port, service, ingress, security group, firewall, network policy, reverse proxy, IAM và quy tắc routing.

**Từ runtime:** listener và socket thật trên host/container; địa chỉ bind IPv4/IPv6; port mà workload đang công khai qua Service, Load Balancer, NAT hoặc tunnel; những quyền kết nối còn hiệu lực.

**Từ một nguồn độc lập:** thử kết nối từ các vùng mạng đại diện, ví dụ Internet, gateway, pod/namespace khác, vùng giám sát, vùng quản trị và tenant khác. Kết quả quan sát từ host chưa đủ chứng minh một cổng có bị công khai ra Internet hay không.

Một vài lệnh **chỉ để kiểm tra trên hệ thống được phép quản lý**:

```bash
# Linux: liệt kê socket TCP đang lắng nghe và socket UDP
ss -lntup

# Chỉ TCP listener; không cần giả định mọi listener đều truy cập từ bên ngoài
ss -lnt

# Ví dụ kiểm tra các tài nguyên Kubernetes theo đúng namespace được quản lý
kubectl -n documents get services
kubectl -n documents get networkpolicies
```

```powershell
# Windows: listener TCP và endpoint UDP trên máy được quản lý
Get-NetTCPConnection -State Listen
Get-NetUDPEndpoint
```

Các lệnh đọc trạng thái cục bộ; cần có quyền phù hợp để xem đầy đủ tiến trình hoặc cấu hình. **Không phải cổng UDP nào cũng có trạng thái LISTEN như TCP**; UDP endpoint không bảo đảm dịch vụ có thể nhận lưu lượng từ một nguồn cụ thể. Khi kiểm tra từ mạng, chỉ thử các tài sản và phạm vi đã được phép.

### 3.3. Những chi tiết hay bị bỏ quên

- **IPv6:** mở hoặc đóng ở IPv4 không đồng nghĩa IPv6 cũng có chính sách tương ứng.
- **Địa chỉ bind:** `127.0.0.1`, `0.0.0.0`, `::1` và `::` có phạm vi khác nhau; hành vi dual-stack tùy hệ điều hành và cấu hình.
- **Cổng trả lời tạm thời (ephemeral ports):** một kết nối outbound thường dùng cổng nguồn động. Chính sách stateful có thể cho gói phản hồi của phiên đã cho phép; với bộ lọc stateless cần xem thêm quy tắc chiều về. Đừng mở toàn bộ dải cổng inbound chỉ vì thấy cổng nguồn động.
- **Proxy và ingress:** ứng dụng có thể chỉ listen cổng nội bộ nhưng được proxy route ra Internet qua một cổng khác.
- **Protocol bổ sung:** HTTPS trên TCP 443 và HTTP/3 trên UDP 443 là các đường mạng khác nhau; chỉ bật khi có nhu cầu và cách vận hành phù hợp.
- **Môi trường phụ:** staging, dashboard tạm, backup/restore endpoint hoặc port-forward có thể phơi lộ dữ liệu thật dù production chính đã cấu hình đúng.

## 4. Những quyết định giảm bề mặt tấn công ở cấp kiến trúc

### 4.1. Loại bỏ dịch vụ không cần chạy

Biện pháp mạnh nhất đối với một protocol/port không sử dụng là **không khởi động listener và loại bỏ chức năng phụ thuộc không cần thiết**. Firewall từ chối truy cập giúp giảm khả năng tiếp cận nhưng bản thân dịch vụ vẫn tồn tại, có thể bị gọi qua đường khác hoặc được mở lại khi cấu hình thay đổi.

Ví dụ, nếu không dùng SSH vào container ứng dụng, không nên cài và chạy SSH daemon chỉ để “phòng khi cần”. Nếu đã có hệ thống thu thập metrics theo cơ chế không cần public listener, không cần mở thêm một public metrics endpoint.

### 4.2. Chỉ bind vào phạm vi cần thiết

Một service chỉ phục vụ request từ reverse proxy nằm cùng máy có thể listen trên loopback hoặc Unix domain socket, tùy kiến trúc. Với các container khác nhau, việc bind loopback **bên trong container** thường làm service không nhận được kết nối từ container khác; khi đó phải dùng địa chỉ và chính sách mạng phù hợp.

Không sao chép máy móc một cấu hình `127.0.0.1` sang mọi môi trường. Hãy xác định đường gọi cần thiết và kiểm tra trong mạng namespace thực tế, kết hợp bảo vệ ở lớp mạng và ứng dụng.

### 4.3. Mặc định từ chối, mở có chủ đích (*allowlist*)

**Default deny** nghĩa là không có kết nối mới được phép chỉ vì chưa ai viết rule chặn. Luồng nào cần hoạt động phải có rule cấp phép rõ nguồn, đích, protocol và port.

Với ingress, đây thường là “Internet chỉ được tới gateway; gateway được tới API; API không nhận trực tiếp từ Internet”. Với egress, đây có thể là “API chỉ gọi database, DNS resolver và các dịch vụ nghiệp vụ cần thiết”. Cần kiểm tra những kết nối hạ tầng bắt buộc để tránh khiến ứng dụng ngừng hoạt động.

### 4.4. Tách mặt phẳng quản trị

API người dùng và API quản trị có **mức độ nhạy cảm khác nhau**. Chức năng quản trị nên đi qua kênh quản trị được xác thực, có kiểm soát quyền, nhật ký, giới hạn nguồn và chính sách riêng. “Để đường `/admin` sau HTTPS 443” chưa bảo đảm đủ an toàn nếu người bên ngoài vẫn có thể trực tiếp gọi và thử lạm dụng chức năng.

Đường quản trị nên được tách phù hợp với khả năng tổ chức: gateway chính sách riêng, mạng quản trị, cơ chế truy cập không phơi lộ công khai, xác thực mạnh và quyền có hạn dùng. Không nên biến một điểm bảo trì tạm thời thành lối truy cập thường trực.

### 4.5. Giới hạn egress để giảm di chuyển ngang

Giả sử một worker đọc tệp PDF do người dùng tải lên bị xâm phạm. Nếu worker có thể kết nối đến mọi dịch vụ nội bộ, kho secrets, endpoint quản trị và Internet, kẻ tấn công sẽ có nhiều lựa chọn di chuyển ngang và chuyển dữ liệu ra ngoài.

Giới hạn egress theo chức năng giúp giảm tác động: worker chỉ được gọi kho tệp đầu vào, dịch vụ kết quả và phụ thuộc cần thiết. Tuy nhiên, **allowlist IP/port không thay thế xác thực dịch vụ đích**, và nếu một đích hợp lệ bị lợi dụng làm kênh chuyển dữ liệu thì vẫn cần hạn chế ứng dụng, dữ liệu và giám sát.

### 4.6. Giảm protocol cũng giảm yêu cầu vận hành

Mỗi giao thức bật thêm kéo theo cấu hình, kiểm thử, logging, policy, vá lỗi, hỗ trợ client và xử lý sự cố. Chỉ bật HTTP/3, WebSocket, giao thức quản trị từ xa hoặc một listener mới khi có nhu cầu đo được và có người chịu trách nhiệm.

Khi tắt một protocol, cần kiểm tra các client và cơ chế dự phòng. Ví dụ, nếu đã bật HTTP/3 ở edge, vô hiệu UDP 443 sẽ loại bỏ đường QUIC nhưng client có thể quay lại HTTPS qua TCP 443 **nếu hạ tầng và client hỗ trợ**. Đây là điều cần thử thực tế, không được mặc nhiên giả định.

## 5. Ví dụ cấu hình: chỉ công khai HTTPS, giữ API trong mạng nội bộ

### 5.1. Cấu hình ứng dụng không vô tình mở debug

Đoạn TypeScript sau minh họa cách thiết lập giá trị bind theo chức năng:

```ts
type ListenerConfig = {
  publicApiHost: string;
  publicApiPort: number;
  metricsEnabled: boolean;
  metricsHost: string;
};

function buildListenerConfig(env: NodeJS.ProcessEnv): ListenerConfig {
  return {
    // Ví dụ API có reverse proxy / network policy bảo vệ ở phía trước.
    publicApiHost: env.API_BIND_HOST ?? "0.0.0.0",
    publicApiPort: 8080,
    // Metrics listener là tùy chọn, mặc định tắt.
    metricsEnabled: env.ENABLE_METRICS === "true",
    metricsHost: env.METRICS_BIND_HOST ?? "127.0.0.1"
  };
}
```

Đây là **mã giả cấu hình**, chưa bao gồm parsing nghiêm ngặt, xác minh biến, TLS, chính sách triển khai và kiểm soát mạng. Địa chỉ `0.0.0.0` ở đây chấp nhận lắng nghe trên các giao diện IPv4 trong network namespace của tiến trình; nó **không tự xác nhận rằng API được bảo vệ**. Cần kiểm tra gateway, service routing và firewall/NetworkPolicy. Nếu ứng dụng có thể tự quyết định không khởi động listener quản trị/debug trong production, nên thực hiện điều đó thay vì chỉ dựa vào firewall.

Không nên cho phép biến môi trường tùy ý bật những endpoint nhạy cảm trong production mà thiếu policy kiểm tra. Giá trị `"false"` trong biến môi trường là **chuỗi**, nên cần parse chính xác, tránh logic kiểu `Boolean("false")` khiến cấu hình không đúng dự kiến.

### 5.2. Kubernetes: default-deny và chỉ cho gateway gọi API

Ví dụ dưới đây giả định:

- Document API là pod có label `app: document-api` trong namespace `documents`.
- Gateway nằm trong namespace tên `edge`, pod có label `app: edge-gateway`.
- API nhận từ gateway tại cổng TCP 8080.
- Hệ thống mạng Kubernetes **có triển khai NetworkPolicy** và những label giả định khớp thực tế.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: document-api-default-deny
  namespace: documents
spec:
  podSelector:
    matchLabels:
      app: document-api
  policyTypes:
    - Ingress
    - Egress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: document-api-from-gateway
  namespace: documents
spec:
  podSelector:
    matchLabels:
      app: document-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              app: edge-gateway
      ports:
        - protocol: TCP
          port: 8080
```

Trong một `from` có cả `namespaceSelector` và `podSelector`, hai điều kiện được áp dụng **đồng thời**: pod có đúng label và nằm trong namespace được chỉ định. Đây là điểm quan trọng để không vô tình cho mọi pod có label tương tự ở mọi namespace truy cập.

Chính sách trên **chưa hoàn chỉnh cho ứng dụng thật** vì đã default-deny cả egress. Nếu Document API cần DNS, database, hệ thống xác thực hoặc phụ thuộc khác, phải bổ sung các egress rule đúng đích/giao thức/cổng. Các policy Kubernetes cùng chọn một pod thường cộng hợp các kết nối được phép; không thể suy luận rằng một rule từ chối ở policy khác luôn ghi đè rule cho phép. Cần kiểm tra trạng thái hiệu lực và những chính sách khác đang chọn pod.

Ngoài ra, Kubernetes NetworkPolicy chỉ được thực thi nếu **network plugin hỗ trợ**. Nó không thay thế việc hạn chế public `Service`/`LoadBalancer`/`Ingress`, quyền Kubernetes API, xác thực giữa các service hoặc giới hạn truy cập từ host/node theo đặc tính CNI. Các hành vi chi tiết của đường mạng cần được xác minh trong cluster thực tế.

### 5.3. Đừng coi cấu hình một lớp là bằng chứng hoàn chỉnh

Một security group đóng TCP 5432 từ Internet không đủ nếu database có public endpoint thông qua đường khác hoặc một workload bị chiếm có quyền truy cập dữ liệu rộng. Một NetworkPolicy chặn pod lạ không ngăn được gateway được cấp phép gọi API rồi API bỏ qua phân quyền đối tượng.

Phòng vệ chiều sâu cần ít nhất:

- **Giảm listener không cần thiết** ở ứng dụng và host/container.
- **Giới hạn mạng** tại ingress, firewall, security group, policy và egress.
- **Xác thực và phân quyền** cho mọi hành động có dữ liệu nhạy cảm, kể cả đường nội bộ.
- **Đặc quyền tối thiểu** cho dịch vụ và tài khoản dữ liệu.
- **Giám sát và kiểm tra runtime** khi route hoặc quyền thay đổi sau triển khai.

## 6. Chuyển từ “mở rộng để chạy được” sang thiết kế có kiểm soát

Một lỗi vận hành thường gặp là ứng dụng gặp timeout tới dependency, rồi nhóm tạm mở “mọi cổng từ mọi nguồn” để xác định nguyên nhân. Điều này có thể giải quyết triệu chứng nhưng để lại một đường truy cập nguy hiểm.

Quy trình an toàn hơn:

1. **Lập luồng hợp lệ:** xác định chính xác nguồn, đích, tên dịch vụ, protocol, port và chiều giao tiếp đang thiếu.
2. **Phân biệt lỗi mạng với lỗi ứng dụng:** DNS, định tuyến, TLS, xác thực hoặc authorization thất bại có biểu hiện tương tự timeout ở ứng dụng.
3. **Thử rule phạm vi nhỏ ở môi trường phù hợp:** chỉ mở luồng cần thiết, có owner, lý do và thời hạn đối với ngoại lệ.
4. **Đo kết quả:** kiểm tra chức năng nghiệp vụ, log, health checks và các kết nối dự kiến tiếp tục bị từ chối.
5. **Ghi vào desired state:** sửa IaC/policy được review, không để cấu hình runtime trở thành ngoại lệ vô hạn.
6. **Đối chiếu sau triển khai:** bảo đảm policy thực đúng với manifest, không còn route tạm, secret hoặc listener thử nghiệm.

**Fail securely** trong ngữ cảnh này nghĩa là khi thiếu xác minh hoặc cấu hình policy bắt buộc không rõ, hệ thống không tự mở rộng nguồn truy cập để tiếp tục xử lý thao tác nhạy cảm. Có thể duy trì những chức năng độc lập đã được xác định an toàn, thay vì tắt toàn bộ dịch vụ.

### 6.1. Rollout giới hạn egress theo từng bước

Egress default-deny có thể chặn DNS resolver, OCSP/cơ chế kiểm tra chứng thư (nếu ứng dụng phụ thuộc), dịch vụ xác thực, kho artifact, time sync hoặc cơ chế giám sát tùy hệ thống.

Vì vậy, trước khi áp dụng lên production:

- Thu thập luồng ra thực tế trong khoảng đại diện, phân biệt luồng nghiệp vụ và luồng nền.
- Xác minh luồng nào cần thiết, loại bỏ kết nối dư; không coi mọi kết nối hiện thấy là bắt buộc.
- Thử policy trong môi trường tương đương, có tính đến khởi động lạnh, gia hạn token, khôi phục sau lỗi và workload tự mở rộng.
- Triển khai tăng dần theo phạm vi, theo dõi kết nối bị từ chối và tình trạng chức năng; dùng kế hoạch phục hồi đã xác minh.
- Giữ quyền khôi phục đủ dùng trong thời gian giới hạn, không mở public management port làm lối vào khẩn cấp vĩnh viễn.

Đặc biệt, **không tự động rollback về cấu hình nguy hiểm** chỉ vì một health check thất bại. Cần xác định nguyên nhân, phương án giảm phơi lộ và trạng thái an toàn có thể khôi phục.

## 7. Đánh giá mức giảm bề mặt bằng đường kết nối, không chỉ bằng số cổng

Giả sử một API trước đây mở ba cổng từ Internet: 443, 8080 và 9090. Sau thay đổi chỉ còn public 443, nên số cổng công khai giảm. Đây là dấu hiệu tốt nhưng chưa đủ đánh giá:

- Cổng 443 có thể vẫn route cả endpoint `/admin` và `/metrics`.
- Gateway có thể cho client tự truy cập các backend không được phép qua path hoặc header không được kiểm soát.
- API nội bộ trên 8080 có thể được kết nối từ **mọi** workload nếu không có policy.
- Service account của API có thể đọc mọi database dù số cổng không đổi.
- Một cổng debug có thể tiếp tục lắng nghe nhưng được truy cập qua port-forward hoặc đường quản trị ngoài dự kiến.

Nên đánh giá theo **số và mức độ nhạy cảm của những đường kết nối có thể hoàn thành**, phạm vi nguồn có thể gọi, đặc quyền của đích và những ranh giới bảo vệ còn hiệu lực. Một route quản trị có quyền cao có thể nguy hiểm hơn nhiều listener chỉ phục vụ nội dung công khai.

### 7.1. Chỉ số vận hành gợi ý

| Chỉ số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| Listener không có owner hoặc không có nhu cầu được duyệt | Tìm dịch vụ dư thừa cần tắt | Cần phân biệt listener nội bộ hợp lệ |
| Đường public tới dịch vụ nhạy cảm | Đo phơi lộ từ ngoài ranh giới dự kiến | Phải xét cả IPv4/IPv6 và proxy |
| Rule cho phép nguồn rộng | Phát hiện `0.0.0.0/0`, `::/0` hoặc phạm vi mạng quá lớn | Có thể hợp lệ cho public gateway, không hợp lệ mặc định cho DB |
| Egress ngoài danh sách cần thiết | Tìm đường chuyển dữ liệu hoặc di chuyển ngang | Phải phân loại traffic và ngoại lệ hợp lệ |
| Drift so với baseline | Phát hiện port, protocol và route mở thêm sau deployment | Cần xác định owner, thời gian tồn tại |
| Thời gian đóng exposure không được phép | Đo khả năng phản ứng | Phụ thuộc mức độ rủi ro |
| Tỷ lệ kiểm thử kết nối cho phép/từ chối đạt | Chứng minh chính sách hoạt động thực tế | Không thay thế rà soát mã ứng dụng |

Chỉ số phải gắn với môi trường, tài sản và phạm vi được quản lý. Việc tăng số cổng do bổ sung một chức năng hợp lệ không nhất thiết là thất bại bảo mật nếu các ranh giới cần thiết vẫn được thực thi.

## 8. Kiểm thử thiết kế bằng các kết nối dương tính và âm tính

Trước khi triển khai, mỗi luồng mong muốn nên có **kiểm thử dương tính** (được phép và hoạt động) và **kiểm thử âm tính** (trái chính sách phải bị chặn).

| Kịch bản | Nguồn / đích / protocol | Kết quả mong đợi |
| --- | --- | --- |
| Người dùng gọi API công khai | Internet → Gateway, TCP 443 | HTTPS hoạt động; bảo vệ ứng dụng áp dụng đúng |
| Người ngoài gọi backend trực tiếp | Internet → Document API, TCP 8080 | Không thể thiết lập đường truy cập ngoài chính sách |
| Gateway gọi backend | Gateway đã xác định → API, TCP 8080 | Kết nối hợp lệ và request được xử lý theo quyền |
| Pod không thuộc gateway gọi backend | Namespace khác → API, TCP 8080 | Bị policy từ chối nếu không thuộc allowlist |
| Người ngoài kết nối database | Internet → DB, TCP 5432 | Không có đường kết nối |
| API truy cập database | Document API → DB, TCP 5432 | Kết nối cần thiết hoạt động; DB vẫn xác thực/ủy quyền |
| Người ngoài truy cập metrics | Internet → metrics endpoint | Bị từ chối theo chính sách |
| Giám sát thu thập metrics | Collector được cấp quyền → metrics | Kết nối đúng chức năng được phép |
| Worker cố kết nối control plane | Worker → API quản trị/cloud không có trong allowlist | Bị chặn ở tầng phù hợp |
| Thử IPv6 và UDP | Nguồn thử → cùng chức năng qua `::` hoặc UDP 443 | Không mở đường ngoài thiết kế |

Các bài thử mạng cần thực hiện trong phạm vi hạ tầng được phép. Nếu chính sách yêu cầu xác nhận không tiếp cận, cần kiểm từ **vùng nguồn tương ứng**. Kết quả “timeout” không tự phân biệt bị firewall chặn, thiếu route hay ứng dụng chết; kiểm thêm log policy, cấu hình và kết quả dương tính để giải thích đúng.

### 8.1. Kiểm thử thay đổi và lỗi

- **Thêm một Service/Ingress:** có vô tình xuất hiện public endpoint mới không?
- **Bật debug mode:** có listener nào mở thêm? Có chính sách chặn ở production không?
- **Tạo pod trong namespace mới:** có thể kết nối tới backend ngoài dự kiến không?
- **Thay đổi IP backend hoặc autoscaling:** allowlist có cần cập nhật theo workload identity/label thay vì IP tĩnh không?
- **Đổi DNS hoặc network plugin:** egress và ingress policy còn thực thi đúng không?
- **Một policy không áp dụng được:** luồng nhạy cảm có fail-secure theo thiết kế hay bị mở rộng quyền?
- **Sự cố cần truy cập khẩn cấp:** có dùng được kênh quản trị được thiết kế và sau đó tự hết hạn/thu hồi không?

Các thay đổi này cần được kiểm tra lại sau deployment vì **trạng thái thực** có thể lệch khỏi tài liệu, IaC hoặc cấu hình ứng dụng mặc định.

## 9. Tình huống thực hành: dọn cổng thừa của dịch vụ tài liệu

### Hiện trạng

Đội vận hành ghi nhận một hệ thống tài liệu dùng các kết nối sau:

```text
Internet:
  TCP 443  -> public gateway -> Document API
  TCP 8080 -> Document API trực tiếp (đường debug cũ)
  TCP 9090 -> metrics listener trên API
  TCP 5432 -> PostgreSQL (rule tạm phục vụ bảo trì)
  UDP 443  -> Gateway (HTTP/3 chưa có kế hoạch sử dụng)

Nội bộ:
  Gateway -> Document API: TCP 8080
  Document API -> PostgreSQL: TCP 5432
  Monitoring collector -> metrics endpoint: TCP 9090

Quản trị:
  SSH trên một số máy ứng dụng mở từ mọi địa chỉ IP
  Chưa ghi nhận ai sở hữu quyền truy cập và thời gian tồn tại
```

**Yêu cầu:**

1. Phân loại từng luồng thành **giữ**, **thu hẹp**, **loại bỏ** hoặc **cần xác minh thêm**. Giải thích dựa trên tài sản và nguồn truy cập, không chỉ dựa vào số cổng.
2. Đề xuất sơ đồ ranh giới tin cậy: Internet, gateway, API, database, monitoring và quản trị.
3. Lập bảng allowlist tối thiểu cho ingress và egress, kèm hai lớp bảo vệ bổ sung ngoài firewall.
4. Viết ít nhất ba kiểm thử âm tính và hai kiểm thử dương tính để chứng minh ứng dụng vẫn hoạt động sau thay đổi.
5. Nêu kế hoạch thay đổi production, cách phát hiện drift và cách xử lý khi vô tình chặn DNS hoặc kết nối database hợp lệ.

### Gợi ý đối chiếu

| Luồng | Đề xuất | Lý do |
| --- | --- | --- |
| Internet → Gateway TCP 443 | **Giữ** | Lối vào công khai cần thiết; tiếp tục TLS và bảo vệ ứng dụng |
| Internet → API TCP 8080 | **Loại bỏ** | Cho phép đi vòng gateway và các kiểm soát ở edge |
| Internet → Metrics TCP 9090 | **Loại bỏ** | Chỉ collector được cấp quyền cần truy cập |
| Internet → PostgreSQL TCP 5432 | **Loại bỏ** | Database phải giới hạn nguồn và xác thực riêng |
| Internet → Gateway UDP 443 | **Xác minh rồi tắt nếu không dùng** | Giao thức bổ sung tạo bề mặt cần quản lý; không phải mọi HTTPS đều cần UDP |
| Gateway → API TCP 8080 | **Giữ, thu hẹp** | Chỉ gateway được định danh rõ mới cần gọi backend |
| API → PostgreSQL TCP 5432 | **Giữ, thu hẹp** | Chỉ danh tính/vùng ứng dụng phù hợp, DB dùng quyền tối thiểu |
| Collector → Metrics TCP 9090 | **Giữ, thu hẹp** | Chỉ hệ thống quan sát cần kết nối |
| SSH public trên host | **Loại bỏ hoặc chuyển sang kênh quản trị có kiểm soát** | Không cần phơi lộ điều khiển hệ thống cho toàn Internet |

Việc tắt HTTP/3 cần xác nhận client và proxy còn đường hoạt động hợp lệ trên TCP 443. Khi đóng rule bảo trì, phải bảo đảm có kênh quản trị/khôi phục đã phê duyệt để xử lý sự cố, tránh buộc nhóm mở lại cổng công khai.

**Ví dụ kiểm thử âm tính:** nguồn Internet không gọi được API trực tiếp qua 8080; không truy cập được metrics 9090; không kết nối database 5432. **Kiểm thử dương tính:** người dùng vẫn gọi API qua HTTPS 443 và gateway vẫn gọi API nội bộ; collector vẫn thu thập metrics khi dùng nguồn được phép.

## 10. Mẫu quyết định kiến trúc (ADR)

```text
ADR-031: Thu hẹp cổng và protocol của Document Platform

Bối cảnh:
- Document API cần phục vụ người dùng qua gateway và truy vấn DB.
- Metrics và quản trị chỉ dành cho hệ thống nội bộ/đội vận hành.
- Một số cổng public tồn tại do cấu hình cũ hoặc hỗ trợ sự cố.

Quyết định:
- Chỉ public TCP 443 tại gateway cho API người dùng.
- Không công khai TCP 8080 của API, TCP 5432 của DB hoặc TCP 9090 metrics.
- Chỉ cho gateway hợp lệ kết nối API và API được cấp quyền kết nối DB.
- Quản trị qua kênh xác thực riêng, quyền và thời hạn giới hạn.
- Không bật protocol bổ sung khi chưa có nhu cầu và đánh giá.
- Dùng policy kiểm soát cả ingress/egress, theo dõi trạng thái thực tế.

Kiểm chứng:
- Kiểm thử kết nối được phép và bị từ chối từ từng vùng mạng.
- Kiểm tra IPv4/IPv6, TCP/UDP và route qua proxy/load balancer.
- Kiểm tra runtime không còn listener hoặc đường public không cần thiết.
- Diễn tập rollout/rollback có kiểm soát và tình huống mất phụ thuộc.

Đánh đổi:
- Cần duy trì danh mục kết nối và policy khi thêm tích hợp.
- Cần chuẩn bị đường quản trị an toàn cho tình huống khẩn cấp.

Rủi ro còn lại:
- Kết nối hợp lệ qua 443 vẫn cần xác thực, ủy quyền và giới hạn dữ liệu.
- Gateway hoặc workload bị xâm phạm vẫn có thể lạm dụng quyền được cấp;
  phải kết hợp đặc quyền tối thiểu, phòng vệ chiều sâu và giám sát.
```

## 11. Checklist review trước khi triển khai

- [ ] Đã kiểm kê listener, endpoint, protocol, port và đường ingress/egress đang hoạt động.
- [ ] Đã vẽ ranh giới tin cậy giữa Internet, gateway, workload, database, monitoring và quản trị.
- [ ] Mỗi luồng được phép có mục đích, chủ sở hữu, nguồn, đích, giao thức, cổng và cách xác thực rõ ràng.
- [ ] Dịch vụ, listener, endpoint debug và công cụ quản trị không cần thiết đã bị loại bỏ hoặc vô hiệu.
- [ ] Địa chỉ bind phù hợp môi trường chạy và network namespace.
- [ ] Chỉ công khai gateway/endpoint thật sự cần; backend, database, metrics không phơi lộ ngoài phạm vi thiết kế.
- [ ] Đã giới hạn cả ingress và egress, không chỉ chặn kết nối đến từ Internet.
- [ ] Đã xem xét TCP/UDP, IPv4/IPv6, HTTP/3, proxy, tunnel, port-forward và cổng động.
- [ ] Quy tắc firewall, security group, NetworkPolicy và IAM không cấp quyền rộng trái nhu cầu.
- [ ] Các policy tại nơi áp dụng có hiệu lực và không bị tài khoản ứng dụng/deploy tự ý bỏ qua.
- [ ] Mọi API nhạy cảm tiếp tục xác thực và phân quyền dù kết nối xuất phát từ mạng nội bộ.
- [ ] Đã kiểm thử dương tính và âm tính từ các nguồn mạng đại diện.
- [ ] Đã thử khả năng khởi động, giám sát, DNS, truy cập dependency và khôi phục sau sự cố với policy mới.
- [ ] Có quy trình phát hiện drift, xử lý ngoại lệ có hạn dùng và xác minh sau deploy.
- [ ] Rủi ro còn lại và đánh đổi về vận hành được ghi trong ADR hoặc tài liệu thiết kế.

## 12. Câu hỏi tự đánh giá

1. Một service lắng nghe `0.0.0.0:8080` có chắc đang truy cập được từ Internet không? Cần kiểm chứng những lớp nào?
2. Vì sao chỉ công khai TCP 443 vẫn có thể có bề mặt tấn công lớn?
3. Giảm ingress có đủ nếu một worker bị chiếm vẫn có thể gọi mọi dịch vụ nội bộ không?
4. Sự khác biệt giữa cổng listener, rule firewall và endpoint có thể tiếp cận là gì?
5. Vì sao phải kiểm tra cả UDP 443 khi thiết kế HTTPS/HTTP/3?
6. Những rủi ro nào xuất hiện khi để metrics hoặc database lắng nghe công khai?
7. Nếu áp dụng default-deny egress làm DNS thất bại, bạn sẽ tìm nguyên nhân và sửa chính sách thế nào mà không mở mọi kết nối?
8. Làm sao chứng minh một NetworkPolicy hoặc security group đã thực sự chặn những đường không được phép?
9. Vì sao cần tách truy cập quản trị khỏi API công khai và giới hạn đặc quyền của người vận hành?

**Ghi nhớ:** **Giảm protocol và port mở là giảm những đường kết nối thật sự có thể đưa tác nhân tới tài sản hệ thống.** Hãy bắt đầu từ tài sản và ranh giới tin cậy, loại bỏ listener không cần, chỉ cho phép các luồng có mục đích, kiểm soát ingress và egress, xác minh cả cấu hình lẫn runtime. Kết hợp đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi an toàn và kiểm thử kết nối giúp hệ thống thu hẹp bề mặt tấn công mà vẫn vận hành đúng nhu cầu.
