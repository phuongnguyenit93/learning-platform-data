# Giới hạn cổng quản trị, HTTP API và luồng mạng giữa node

> **Chương:** Bảo mật  
> **Phạm vi:** RabbitMQ AMQP 0-9-1, Management UI/HTTP API, kết nối giữa các node Erlang, Java/Spring AMQP, firewall và Kubernetes. Các số cổng nêu dưới đây là **mặc định**; cần kiểm tra cấu hình thực tế trước khi triển khai.

## 1. Bài toán: broker chạy bình thường nhưng bề mặt tấn công quá rộng

Một hệ thống có cụm RabbitMQ ba node `rabbit-1`, `rabbit-2`, `rabbit-3`. Ứng dụng Order Service kết nối AMQP, đội vận hành dùng Management UI, Prometheus thu metrics, còn các node trao đổi dữ liệu để duy trì cluster và quorum queue.

Để xử lý nhanh sự cố mạng, một nhóm mở toàn bộ cổng RabbitMQ ra Internet hoặc cho phép mọi máy trong VPC truy cập mọi node. Hệ thống có thể chạy được nhưng đánh đổi bằng ba rủi ro:

1. **Cổng quản trị bị truy cập trái phép:** Management UI và HTTP API có khả năng quan sát và, nếu tài khoản đủ quyền, thay đổi queue, exchange, user, policy, message và cấu hình vận hành.
2. **Giao tiếp cluster bị phơi bày:** Erlang distribution và EPMD không được thiết kế như dịch vụ công khai. Nếu để lộ các cổng này, kẻ tấn công có thêm đường tiếp cận cơ chế quản lý node.
3. **Quy tắc mạng thiếu chính xác:** Chặn nhầm cổng giữa các node hoặc cổng cần cho công cụ CLI sẽ làm cluster không hình thành được, phân vùng mạng hoặc cản trở xử lý sự cố.

Bài học hướng dẫn áp dụng **least privilege ở tầng mạng**, bổ sung cho authentication, authorization, TLS và các cơ chế độ tin cậy như publisher confirm, consumer acknowledgement, quorum queue.

**Mục tiêu học tập:**

- Phân biệt cổng AMQP, HTTP API, metrics, EPMD và Erlang distribution.
- Thiết kế ma trận nguồn–đích–cổng theo vai trò mạng, chỉ cho phép các luồng thực sự cần.
- Hạn chế Management UI/HTTP API bằng bind address, HTTPS, private network, proxy và RBAC.
- Giải thích cổng `35672–35682` của CLI **khác** cổng server distribution `25672` thế nào.
- Kiểm soát cookie/TLS cho liên lạc node-to-node và không làm đứt cluster vì firewall.
- Quan sát, kiểm chứng dương/âm và triển khai thay đổi chính sách mạng an toàn.

## 2. Bốn mặt phẳng mạng của RabbitMQ

Một cluster RabbitMQ không có “một cổng RabbitMQ” duy nhất. Phải tách:

| Mặt phẳng | Nguồn kết nối | Đích | Vai trò |
| --- | --- | --- | --- |
| **Data plane** | Java/Spring AMQP, publisher, consumer | AMQP listener | Publish, consume, publisher confirms, acknowledgements |
| **Management plane** | Trình duyệt admin, công cụ `rabbitmqadmin`, automation | Management UI và HTTP API | Quản trị, quan sát, khai báo hoặc thay đổi tài nguyên |
| **Cluster/control plane** | Node RabbitMQ khác, CLI được ủy quyền | EPMD và Erlang distribution | Khám phá node, RPC giữa node, trạng thái cluster và các tác vụ phân tán |
| **Monitoring plane** | Prometheus/agent giám sát | Metrics endpoint | Thu thập chỉ số, không phải kênh publish/consume |

```mermaid
flowchart LR
    subgraph APP["Mạng ứng dụng"]
      A["Java / Spring AMQP"]
    end
    subgraph OPS["Mạng quản trị"]
      B["Admin qua VPN / bastion"]
      C["Prometheus"]
    end
    subgraph CLUSTER["Subnet cluster riêng"]
      N1["rabbit-1"]
      N2["rabbit-2"]
      N3["rabbit-3"]
    end
    A -->|"5671/TLS hoặc 5672 nội bộ"| N1
    B -->|"15671/HTTPS qua proxy"| N1
    C -->|"15692 metrics riêng"| N2
    N1 <-->|"4369 và 25672"| N2
    N2 <-->|"4369 và 25672"| N3
    N1 <-->|"4369 và 25672"| N3
```

Đây là sơ đồ logic; với cluster thực, ứng dụng thường dùng private load balancer hoặc danh sách node, còn monitoring và management có thể đi qua endpoint riêng. **Không** để mọi đường trên cùng một load balancer/public ingress chỉ vì cùng thuộc sản phẩm RabbitMQ.

## 3. Bảng cổng cần nhận diện

Các cổng mặc định thường gặp trên RabbitMQ hiện đại:

| Cổng TCP mặc định | Thành phần | Nguồn **nên** được phép | Có cần public Internet? |
| --- | --- | --- | --- |
| `5672` | AMQP 0-9-1/1.0 không TLS | Ứng dụng tin cậy trong mạng riêng nếu chưa thể dùng TLS | **Không** |
| `5671` | AMQP có TLS, nếu bật listener TLS | Ứng dụng qua mạng đã kiểm soát | Thông thường **không**, kể cả khi có TLS |
| `15672` | Management UI và HTTP API qua HTTP | Chỉ localhost/private admin network nếu còn dùng | **Không** |
| `15671` | Management UI và HTTP API qua HTTPS nếu đã cấu hình | Admin VPN/bastion/reverse proxy tin cậy | **Không**; hạn chế theo nguồn |
| `4369` | Erlang Port Mapper Daemon (`epmd`) | Các node trong cluster và máy CLI thực sự cần | **Không** |
| `25672` | Erlang distribution listener, kết nối giữa node và CLI | Các node trong cluster, host CLI được duyệt | **Không** |
| `35672–35682` | Dải **cổng cục bộ phía client CLI** (mặc định) | CLI process sử dụng khi mở phiên distribution | Không phải tập cổng server cần public |
| `15692` | Prometheus HTTP metrics nếu bật plugin | Prometheus hoặc agent giám sát | **Không** |
| `15691` | Prometheus metrics TLS, nếu cấu hình | Monitoring được duyệt | **Không** |
| `5552/5551` | RabbitMQ Stream protocol thường/TLS (nếu bật) | Stream clients cụ thể | **Không** |
| `6000–6500` | Stream replication giữa các node khi sử dụng streams | Các node cluster liên quan | **Không** |
| `1883/8883` | MQTT thường/TLS nếu bật plugin | MQTT clients được cấp phép | Chỉ sau khi thiết kế ingress và auth cụ thể |
| `61613/61614` | STOMP thường/TLS nếu bật plugin | STOMP clients | Chỉ nếu thực sự cần và đã bảo vệ |

**Không phải tất cả cổng đều tự mở**: `15672` chỉ có khi management plugin được bật, `15671` chỉ khi đã cấu hình HTTPS, `15692` cần Prometheus plugin và các cổng protocol phụ thuộc plugin tương ứng. Hãy kiểm kê **listener thực tế** thay vì mở mọi cổng xuất hiện trong bảng.

Các cổng có thể thay đổi theo cấu hình. Ví dụ `RABBITMQ_NODE_PORT` đổi từ `5672` thì giá trị distribution mặc định thường được tính lại theo quy tắc `RABBITMQ_NODE_PORT + 20000`; `RABBITMQ_DIST_PORT` có thể đặt trực tiếp cổng distribution. Chỉ dùng bảng mặc định để lập **giả thuyết**, không coi là kết quả quan sát của cluster đang chạy.

## 4. Ma trận allowlist: ai cần gọi đến ai?

Với cluster chạy trong subnet riêng và ứng dụng Spring ở subnet ứng dụng:

| Nguồn | Đích | TCP destination | Mục tiêu | Quyết định |
| --- | --- | --- | --- | --- |
| Application pods/VMs | RabbitMQ private listener | `5671` (ưu tiên) | Publish/consume | **ALLOW** từ danh sách ứng dụng |
| Application pods/VMs | Management UI/API | `15672/15671` | Không cần cho AMQP messaging | **DENY** mặc định |
| Admin VPN/bastion | Private management endpoint | `15671` | Dùng UI/API HTTPS | **ALLOW** với RBAC/TLS |
| Internet trực tiếp | Broker management endpoint | `15672/15671` | Không có nhu cầu mặc định | **DENY** |
| Cluster node A | Node B, C | `4369` và `25672` (hoặc giá trị thực tế) | EPMD + Erlang distribution | **ALLOW** theo peer IP/identity |
| Internet trực tiếp | EPMD/distribution | `4369/25672` | Không có lý do công khai | **DENY** |
| Host vận hành CLI | Node cần quản trị | `4369/25672`, khi cần | `rabbitmqctl`/`rabbitmq-diagnostics` | Chỉ từ bastion/máy quản trị |
| Prometheus | Metrics endpoint | `15692` hoặc TLS `15691` | Scrape chỉ số | **ALLOW** theo nguồn |
| Máy bất kỳ | Các plugin listener chưa sử dụng | Tùy plugin | Không có nhu cầu | **DENY** và tắt plugin/listener |

Bảng trên là **quy tắc ingress tại đích**. Nếu hệ thống dùng firewall có kiểm tra trạng thái, gói trả lời của kết nối được cho phép thường tự đi qua; nếu dùng policy egress deny-all (đặc biệt trong Kubernetes), phải cấu hình **egress tương ứng** và DNS/peer discovery hợp lệ. Không chỉ mở cổng trên một node rồi cho rằng kết nối cluster là hai chiều.

**Nguyên tắc quan trọng:** Không mở cả dải `0–65535` vì CLI gặp vấn đề kết nối; phải tìm cổng server phân phối, quy tắc trả lời, dải cổng phía CLI và cấu hình thực tế. Cũng không mở `4369` và `25672` ra public chỉ để xem Management UI.

## 5. Cổng quản trị 15672 và 15671: cùng một hệ thống HTTP API

RabbitMQ Management Plugin cung cấp **hai bề mặt trên cùng HTTP server**:

- **Management UI:** ứng dụng web để quản trị, thống kê, xem queue/exchange và kết nối.
- **HTTP API:** REST endpoints, ví dụ `/api/overview`, `/api/queues`, `/api/whoami`, API thay đổi queue/permission/policy tùy quyền.

UI gọi HTTP API phía sau. **Chặn UI trên reverse proxy mà vẫn cho truy cập trực tiếp `/api/** không phải là bảo mật. Tương tự, nếu HTTPS ở `15671` đã bật mà cổng HTTP `15672` vẫn cho client không tin cậy truy cập, kẻ tấn công có thể dùng đường không mã hóa hoặc bỏ qua proxy.

Management API **không phải cổng AMQP**: publisher/consumer Spring AMQP kết nối `5672/5671`, không gửi `basic.publish` qua `15672`. Dù HTTP API có endpoint hỗ trợ publish/get message cho mục đích quản trị, nó không phải đường dữ liệu chính của ứng dụng.

**Vì sao cần hạn chế đặc biệt?** Với principal đủ quyền, HTTP API có thể tạo/xóa queue, cập nhật binding, người dùng và policy, nhập/xuất definitions và đôi khi thực hiện thao tác với message. HTTP GET thuần có thể phơi bày metadata, topology và thông tin vận hành; HTTP method thay đổi trạng thái còn có thể gây gián đoạn dữ liệu. Không đặt Management UI/API trên một URL công khai rồi coi mật khẩu là lớp bảo vệ duy nhất.

## 6. Bước một: giới hạn interface mà management listener bind

RabbitMQ hỗ trợ `management.tcp.ip` và `management.tcp.port`. Trên máy có reverse proxy hoặc SSH tunnel **cùng host**, có thể chỉ mở HTTP listener vào loopback.

Ví dụ `rabbitmq.conf` cho **môi trường thử nghiệm/cấu trúc riêng**:

```ini
# HTTP UI/API chỉ nhận kết nối từ cùng host.
management.tcp.ip = 127.0.0.1
management.tcp.port = 15672
```

Kết nối `http://127.0.0.1:15672` từ **chính host broker** (hoặc quá trình phù hợp cùng network namespace) có thể tới UI/API; một máy khác không thể kết nối trực tiếp qua IP private/public của broker bằng listener IPv4 này.

**Giới hạn của cấu hình:**

1. Trong Docker/Kubernetes, `127.0.0.1` là loopback của **container/pod/network namespace**, không phải loopback của laptop hay một ingress controller khác. Nếu cần proxy, thiết kế đúng topology proxy–broker trước khi bind.
2. Nếu có **IPv6** hoặc listener khác, chỉ thay `management.tcp.ip` IPv4 không đảm bảo mọi endpoint khác đã bị đóng. Phải kiểm tra danh sách listener thực tế.
3. Host firewall/security group vẫn cần thiết; bind address hạn chế socket, còn firewall giới hạn nguồn và segment mạng.
4. Nếu dùng load balancer, service mesh hoặc port forward, cần hiểu nơi TLS được kết thúc, nơi xác thực người dùng và ai được kết nối vào upstream.

Đừng cấu hình `management.tcp.ip = 0.0.0.0` trong môi trường có public network mà không có cơ chế hạn chế riêng: giá trị đó bind tất cả địa chỉ IPv4, không mang nghĩa “chỉ cho phép nội bộ”.

## 7. Bước hai: HTTPS cho management và kiểm soát đường HTTP còn lại

Khi quản trị từ máy khác, ưu tiên **HTTPS** với chứng chỉ đáng tin cậy và endpoint nằm trong **private management network**. Ví dụ:

```ini
# HTTP giữ ở loopback để phục vụ proxy nội bộ (nếu thực sự cần).
management.tcp.ip   = 127.0.0.1
management.tcp.port = 15672

# HTTPS phục vụ mạng quản trị riêng; IP chỉ là ví dụ.
management.ssl.ip       = 10.20.0.11
management.ssl.port     = 15671
management.ssl.cacertfile = /etc/rabbitmq/tls/ca.pem
management.ssl.certfile   = /etc/rabbitmq/tls/rabbit-1.pem
management.ssl.keyfile    = /etc/rabbitmq/tls/rabbit-1-key.pem
```

Ví dụ áp dụng cho node giả định `10.20.0.11`; mỗi node cần đúng IP/certificate/DNS SAN của mình. Quyền truy cập private key phải bị hạn chế, không commit cert key hoặc mật khẩu khóa vào git.

Nếu tổ chức yêu cầu xác thực client certificate cho kênh quản trị, RabbitMQ có thể cấu hình `management.ssl.verify = verify_peer` và `management.ssl.fail_if_no_peer_cert = true` cùng CA thích hợp. **mTLS chỉ hoạt động khi cả client và server được cấu hình đúng**; xác thực bằng client cert ở tầng TLS không tự cấp quyền `administrator` trong RabbitMQ.

**Điểm vận hành dễ bỏ sót:** Bật HTTPS **không nhất thiết tắt HTTP**. RabbitMQ có thể chạy `15671` và `15672` cùng lúc. Phải kiểm tra thực tế và chặn/thu hẹp HTTP không mã hóa; đừng dựa vào việc browser đang dùng URL HTTPS để kết luận HTTP đã biến mất.

Nếu dùng reverse proxy terminate TLS:

```text
Admin VPN -> HTTPS 443 (proxy)
                         |
                         +-> HTTP 15672 (chỉ trên loopback/private segment
                             được bảo vệ) -> RabbitMQ management
```

Đoạn proxy → RabbitMQ đi HTTP **không được chảy qua mạng không tin cậy**. Nếu proxy chạy ở host khác, cân nhắc HTTPS/mTLS cả upstream hoặc network đã cô lập mạnh. Reverse proxy nên có allowlist nguồn, rate limit, thời hạn session, log truy cập và auth phù hợp; không loại bỏ nhu cầu RabbitMQ RBAC.

## 8. Bước ba: xác thực, phân quyền và giới hạn HTTP API

Truy cập HTTP API đòi authentication và quyền ứng dụng phù hợp. Trong Management Plugin, **user tags** quy định nhóm thao tác ở UI/API; chúng **khác** quyền `configure/write/read` trên resource của từng vhost.

| Tag điển hình | Khả năng chính | Cẩn trọng |
| --- | --- | --- |
| Không có management tag | Không truy cập Management UI/API như user quản trị | Vẫn có thể được phép AMQP theo ACL riêng |
| `management` | Xem/quản lý những tài nguyên trong phạm vi quyền của user; xem thống kê liên quan | Không biến tài khoản thành admin toàn cluster |
| `policymaker` | Bao gồm management và thao tác policy/parameter trong phạm vi cho phép | Có thể tác động TTL/DLX và làm thay đổi đường dữ liệu |
| `monitoring` | Xem thông tin giám sát rộng hơn, gồm node/cluster | Metadata vận hành nhạy cảm vẫn cần bảo vệ |
| `administrator` | Quản trị rộng, user/vhost/permission và cấu hình liên quan | Chỉ cấp cho admin/automation có kiểm soát |

Không dùng tài khoản `administrator` cho dashboard chỉ xem thống kê hoặc cho ứng dụng Spring AMQP chạy hằng ngày. Thực hành phân tách:

- **Ứng dụng:** AMQP connection trên `5671`, chỉ quyền `write/read` đúng exchange/queue.
- **Quan sát:** account hoặc cơ chế auth có quyền tối thiểu; ưu tiên metrics endpoint riêng cho Prometheus.
- **Vận hành thông thường:** management/monitoring theo nhu cầu, không mặc định admin.
- **Thay đổi topology/policy:** service account riêng, công việc có audit và quyền có thời hạn.
- **Admin khẩn cấp:** break-glass account quản lý qua kho bí mật, MFA/SSO ở lớp truy cập và giám sát truy cập.

API dùng HTTP Basic nếu cấu hình xác thực tương ứng; chuỗi Basic chỉ được **Base64**, không phải mã hóa. Vì vậy luôn dùng TLS trên đường không tin cậy, không đưa password vào URL hoặc log. Management Plugin còn hỗ trợ cơ chế OAuth 2.0/SSO tùy cấu hình và phiên bản; token/role mapping vẫn phải thiết kế đúng.

**Một HTTP endpoint an toàn không chỉ nhờ giới hạn HTTP method:** Reverse proxy không nên tự suy luận `GET = không nhạy cảm` và `POST = nguy hiểm` rồi thay thế cho ACL. Các API đọc có thể lộ metadata, còn API được cấp quyền thay đổi có thể tác động message/cluster. Áp dụng RBAC của RabbitMQ và kiểm soát proxy cùng lúc.

## 9. Ví dụ kiểm tra HTTP API bằng CLI an toàn

Dùng tài khoản **chỉ có quyền quan sát** trên môi trường lab, endpoint HTTPS private và CA nội bộ:

```bash
# curl -u chỉ nhận username và sẽ hỏi password tương tác.
# Không đặt USER:PASSWORD trong câu lệnh hoặc biến log CI.
curl --fail --silent --show-error \
  --cacert /path/to/management-ca.pem \
  -u ops-monitor \
  https://rabbitmq-mgmt.internal.example:15671/api/whoami

curl --fail --silent --show-error \
  --cacert /path/to/management-ca.pem \
  -u ops-monitor \
  https://rabbitmq-mgmt.internal.example:15671/api/overview
```

Trên Windows PowerShell, dùng `curl.exe` để tránh nhầm alias của `curl` trong một số bản PowerShell. Câu lệnh `curl` phía trên chỉ là ví dụ đọc API; nó **không** cấu hình RBAC hoặc tạo user. Trong CI nên dùng secret store hoặc cơ chế token/credential phù hợp, tránh prompt tương tác.

Nếu gọi endpoint gắn với vhost mặc định `/`, dấu slash phải được URL-encode trong path, thường là `%2F`. Reverse proxy phải xử lý path encoding chính xác; đừng decode/rewrite tùy tiện làm API truy cập sai vhost.

### 9.1. Điều gì nên được ghi lại?

Ghi **timestamp, nguồn, HTTP method, path đã lọc, status, request ID và principal** nhưng không lưu:

- Authorization header, password, cookie/session, bearer token.
- Nội dung message có PII hoặc thông tin kinh doanh nhạy cảm.
- Toàn bộ definitions export trong log công khai.
- Certificate private key hay Erlang cookie.

Không mặc định RabbitMQ tự ghi mọi HTTP API request: Management Plugin có tùy chọn access log riêng, và reverse proxy có thể cung cấp audit tốt hơn. Cần bảo đảm việc bật log không làm lộ header/response nhạy cảm.

## 10. Cổng 4369 và 25672: giao tiếp giữa các node

RabbitMQ cluster dựa trên Erlang distribution cho liên lạc giữa các node. Hai thành phần chính:

1. **`epmd` trên TCP 4369:** helper giúp tìm cổng distribution của Erlang node theo tên node.
2. **Distribution listener của RabbitMQ:** mặc định `25672`, được dùng cho Erlang distribution giữa các node và công cụ CLI từ xa được cho phép.

Trên node dùng cổng AMQP mặc định `5672`, distribution port thường được tính theo `5672 + 20000 = 25672`. Có thể điều chỉnh qua `RABBITMQ_DIST_PORT` hoặc cấu hình `distribution.listener.port_range.min/max`, cần nhất quán với firewall và cách node/CLI khám phá nhau.

```mermaid
sequenceDiagram
    participant A as rabbit-1
    participant E as epmd trên rabbit-2:4369
    participant B as rabbit-2:25672
    A->>E: hỏi cổng distribution của rabbit-2
    E-->>A: trả cổng distribution thực tế
    A->>B: kết nối Erlang distribution
    Note over A,B: Cookie/TLS nếu đã cấu hình
    B-->>A: cluster RPC / dữ liệu theo giao thức
```

Đây là ví dụ luồng khám phá cổng, không phải mỗi thông điệp quorum queue đều thực hiện lại query epmd. Kết nối distribution có thể sống lâu và được tái lập sau lỗi.

**Luồng giữa các node là hai chiều:** Khi node A, B, C cùng trong cluster, chính sách mạng phải cho phép các node liên quan tiếp cận **cổng server distribution của nhau** và `epmd` theo thiết kế. Chặn A → B rồi chỉ mở B → A có thể gây kết nối bất đối xứng hoặc phân vùng. Nếu dùng stateful firewall, cần cho phép luồng trả lời của những kết nối đã được cho phép.

## 11. Dải 35672–35682 của CLI không phải 11 cổng public broker

Một điểm dễ cấu hình sai là đọc danh sách `35672–35682` rồi mở dải này **inbound từ Internet vào RabbitMQ server**.

RabbitMQ CLI như `rabbitmqctl` và `rabbitmq-diagnostics` là **Erlang distribution clients**. Mặc định chúng sử dụng một dải cổng **phía client** được tính từ server distribution port `+ 10000` tới `+ 10010`. Đây là dải cổng phục vụ quá trình CLI, **không đồng nghĩa broker lắng nghe 11 cổng này để nhận publisher/consumer**.

```text
CLI host (nguồn CLI distribution port trong dải 35672..35682)
    |
    |  kết nối đến epmd/server distribution ở RabbitMQ node
    v
RabbitMQ node:4369  +  RabbitMQ node:25672
```

Những điều cần lưu ý:

- Để quản trị từ xa, phải xem cả kết nối CLI → node, phản hồi và chính sách egress ở host CLI; dải cổng nguồn/tiến trình có thể quan trọng với firewall nghiêm ngặt.
- Có thể thay dải CLI bằng `RABBITMQ_CTL_DIST_PORT_MIN` và `RABBITMQ_CTL_DIST_PORT_MAX`. Giới hạn một cổng duy nhất có thể làm **nhiều phiên CLI đồng thời** thất bại.
- Nên chạy CLI **ngay trên broker host/pod qua công cụ quản trị được ủy quyền** khi phù hợp, thay vì mở `4369/25672` cho toàn subnet workstation.
- Không nhầm cổng nguồn của CLI với API HTTPS `15671`; đó là hai giao thức và mô hình auth khác nhau.

Nếu hệ thống không dùng CLI từ xa, đừng mở giao tiếp distribution cho các máy vận hành không cần thiết. Dùng tunnel/bastion được kiểm soát cho HTTP API hoặc thủ tục `kubectl exec`/SSH có audit khi phải chẩn đoán node.

## 12. Erlang cookie là bí mật xác thực, không phải mã hóa lưu lượng

Node RabbitMQ và các công cụ CLI dùng **Erlang cookie** làm bí mật chia sẻ để xác thực kết nối distribution. Các node muốn tạo cluster thông thường cần cookie phù hợp; CLI muốn giao tiếp tới node cũng cần cookie tương thích.

Điều phải làm:

- Lưu cookie trong secret manager hoặc file có quyền rất hạn chế, chỉ tiến trình RabbitMQ/admin được cấp quyền đọc.
- Dùng cơ chế provisioning để tạo/cấp phát nhất quán cho các node trước khi tham gia cluster.
- Không commit cookie vào source repo, Docker image công khai hoặc log CI.
- Xem việc lộ cookie là sự cố bảo mật nghiêm trọng vì nó giúp truy cập cơ chế đặc quyền giữa node/CLI khi kèm khả năng kết nối mạng.

**Điều cookie không làm:** Nó **không mã hóa** dữ liệu giữa các node. Nếu cần chống nghe lén/giả mạo trên mạng nội bộ, phải dùng TLS cho Erlang distribution theo tài liệu RabbitMQ, bên cạnh network segmentation.

## 13. Mã hóa kết nối liên node và CLI bằng TLS

RabbitMQ có hướng dẫn riêng về **Securing Cluster (Inter-node) and CLI Tool Communication with TLS**. Đây **không** phải cùng listener TLS với AMQP `5671` hoặc Management HTTPS `15671`:

| Kết nối | Cách bảo vệ TLS | Chứng chỉ/thiết lập |
| --- | --- | --- |
| App ↔ RabbitMQ | AMQP TLS listener `5671` | Broker và Java/Spring AMQP client |
| Admin ↔ Management | Management HTTPS `15671` hoặc TLS proxy | Management UI/API và admin client |
| Node ↔ node | **Erlang distribution TLS** | Mọi node và runtime Erlang |
| CLI ↔ node | CLI cũng phải dùng TLS distribution tương thích | CLI host và RabbitMQ node |
| Prometheus ↔ metrics | Prometheus HTTPS `15691` hoặc TLS qua mạng bảo vệ | Monitoring agent và metrics listener |

Để bật distribution TLS, hướng dẫn chính thức dùng cấu hình Erlang runtime như `-proto_dist inet_tls` và đường dẫn CA/certificate/key thông qua runtime flags thích hợp. Toàn bộ node trong cluster cần thống nhất cơ chế, đồng thời cấu hình **CLI** tương thích; CLI dùng plain distribution sẽ không kết nối được vào node bắt buộc TLS.

Đây là một thay đổi **hạ tầng cluster** cần rollout có kế hoạch, không phải thêm ba dòng TLS vào Spring Boot. Trước khi triển khai:

1. Cấp certificate có SAN/hostname đúng cho **từng node** và các máy CLI cần dùng.
2. Đồng bộ CA, tính năng verify peer, thời gian hiệu lực và chính sách rotation.
3. Thử với cluster riêng (và thử restart/failover) thay vì đổi trực tiếp trên cả cụm production.
4. Xác minh Erlang distribution TLS thực sự đang dùng; đừng chỉ kiểm tra AMQP TLS thành công.
5. Giữ `4369/25672` và các cổng distribution thực tế **chỉ trong subnet tin cậy**, ngay cả khi đã bật TLS.

**Không tự tắt TLS peer verification** để khắc phục lỗi hostname/certificate trên production. Sửa certificate/DNS/trust store và dùng quy trình rotation có kiểm chứng.

## 14. Metrics endpoint không phải API quản trị

RabbitMQ Prometheus Plugin có endpoint metrics riêng, thường `15692` (HTTP) hoặc `15691` (TLS nếu đã cấu hình). Nó khác `15672/15671` của Management Plugin.

Lợi ích của phân tách:

- Prometheus không cần tài khoản administrator chỉ để thu thập metrics.
- Có thể đặt allowlist **chỉ** từ IP/namespace của monitoring.
- Không cần cho Grafana/browser truy cập trực tiếp HTTP API RabbitMQ để vẽ dashboard.
- Dữ liệu metrics thời gian dài thường phù hợp với Prometheus/Grafana hơn việc liên tục polling HTTP API `/api/queues` rất rộng.

**Tuy nhiên metrics không có nghĩa “có thể public”.** Metric labels có thể tiết lộ tên queue, vhost, thông lượng và cấu trúc hệ thống. Giữ endpoint trong mạng riêng hoặc TLS/auth theo cơ chế được triển khai; kiểm tra plugin có thực sự bật và listener đã được bind như dự định.

Nếu monitoring bị chia subnet, mở `15692` **chỉ** từ Prometheus/agent thay vì cấp toàn bộ `15672` cho cùng nguồn.

## 15. Kubernetes NetworkPolicy mẫu: tách ứng dụng, admin, cluster, monitor

Đây là **ví dụ giả định để học**, không được apply trực tiếp vào production khi chưa kiểm tra labels, CNI, NetworkPolicy egress và các port thực tế.

Giả định:
- RabbitMQ pods có label `app: rabbitmq` trong namespace `messaging`.
- Namespace ứng dụng có label `network-role: apps`.
- Namespace admin có label `network-role: ops` và pod proxy có label `role: rabbit-admin`.
- Namespace monitoring có label `network-role: monitoring`.
- Node peer là các pod RabbitMQ cùng namespace, cùng label.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: rabbitmq-ingress-restricted
  namespace: messaging
spec:
  podSelector:
    matchLabels:
      app: rabbitmq
  policyTypes:
    - Ingress
  ingress:
    # AMQP TLS từ ứng dụng.
    - from:
        - namespaceSelector:
            matchLabels:
              network-role: apps
      ports:
        - protocol: TCP
          port: 5671

    # HTTPS management chỉ từ proxy admin được phép.
    - from:
        - namespaceSelector:
            matchLabels:
              network-role: ops
          podSelector:
            matchLabels:
              role: rabbit-admin
      ports:
        - protocol: TCP
          port: 15671

    # Erlang distribution/EPMD giữa các RabbitMQ pods.
    - from:
        - podSelector:
            matchLabels:
              app: rabbitmq
      ports:
        - protocol: TCP
          port: 4369
        - protocol: TCP
          port: 25672

    # Monitoring từ namespace chuyên dụng.
    - from:
        - namespaceSelector:
            matchLabels:
              network-role: monitoring
      ports:
        - protocol: TCP
          port: 15692
```

**Đọc chính xác YAML:**

- Policy chọn RabbitMQ pods và hạn chế **ingress** vào chúng theo các rule trên.
- Peer rule có `podSelector` đơn lẻ nên chọn pod RabbitMQ **cùng namespace**.
- Một rule có cả `namespaceSelector` và `podSelector` trong **cùng item** nghĩa là giao của hai điều kiện, phù hợp admin proxy được nhận diện.
- Namespace labels là **giả định**; phải gắn/thẩm định thật trước khi triển khai.
- Kubernetes NetworkPolicy mặc định không bảo đảm chặn truy cập qua mọi `hostNetwork`, host port, node hoặc load balancer; phụ thuộc CNI/triển khai.
- Nếu egress bị deny ở namespace RabbitMQ, cần có rule egress cho **peer node**, EPMD/distribution, DNS/peer discovery, các dependency cần thiết và traffic trả lời theo hỗ trợ CNI. Đây mới là policy ingress minh họa.
- Nếu cluster dùng Stream replication hoặc đổi distribution port, phải điều chỉnh allowlist. Nếu AMQP TLS `5671` chưa bật, rule ứng dụng chỉ `5671` sẽ khiến ứng dụng không kết nối được; cần triển khai listener trước.

Không mở một `Service type=LoadBalancer` công khai cho `4369/25672` để xử lý cluster discovery. Cluster communication dùng endpoint nội bộ, IP/DNS ổn định theo hạ tầng triển khai.

## 16. Kiểm tra listener, đường mạng và quyền trước/sau thay đổi

### 16.1. Trên chính node RabbitMQ

Lệnh đọc trạng thái (không sửa cluster):

```bash
rabbitmq-diagnostics -s listeners

# Nếu có Erlang Port Mapper Daemon trên host:
epmd -names

# Linux: kiểm tra socket đang LISTEN.
ss -lntp
```

`rabbitmq-diagnostics -s listeners` giúp biết node hiện tại có listener ở cổng/interface nào (AMQP, HTTP API, metrics, v.v.). `epmd -names` hiển thị tên Erlang node và cổng distribution mà epmd biết, ví dụ `rabbit at port 25672`.

**Không đủ chỉ kiểm tra trên một node**: mỗi node trong cluster có thể có cấu hình plugin, bind interface, TLS và cổng khác nhau. Khi có load balancer, kiểm tra listener và network policy **cả backend**.

### 16.2. Từ nguồn được phép và nguồn không được phép

Cần kiểm tra cả hai hướng:

| Phép kiểm tra | Nguồn | Đích | Kỳ vọng |
| --- | --- | --- | --- |
| Management HTTPS | Bastion/admin VPN | `15671` | TCP/TLS thành công, auth và RBAC hoạt động |
| Management HTTP | Máy ngoài vùng cho phép | `15672` | Không kết nối được |
| HTTP API với quyền hạn chế | Admin được ủy quyền | `/api/whoami` hoặc `/api/overview` | Chỉ thấy dữ liệu được phép |
| HTTP API với account ứng dụng | Application subnet | `15671` | Bị chặn ở mạng, không cần dựa vào mật khẩu |
| AMQP TLS | Pod ứng dụng | `5671` | Kết nối AMQP + TLS thành công |
| EPMD/distribution | Node A | Node B `4369/25672` | Liên lạc giữa node thành công |
| EPMD/distribution | Mạng người dùng | `4369/25672` | Không truy cập được |
| Prometheus metrics | Agent monitor | `15692` | Scrape được chỉ số |
| Prometheus metrics | Máy ngoài monitoring | `15692` | Không truy cập được |

**Ví dụ đọc HTTP API từ host đã có quyền:**

```bash
# curl sẽ hỏi mật khẩu, không ghi password trực tiếp trên dòng lệnh.
curl --fail --silent --show-error \
  --cacert /path/to/management-ca.pem \
  -u ops-monitor \
  https://rabbitmq-mgmt.internal.example:15671/api/whoami
```

Không cần dùng `nmap` quét toàn mạng production để hoàn thành bài thực hành. Dùng kiểm tra kết nối tới **những endpoint đã được cho phép**, theo phạm vi vận hành, và quan sát firewall logs. Nếu phép kiểm tra âm trả về HTTP 401/403 thay vì TCP fail, nghĩa là cổng vẫn **truy cập được ở tầng mạng** dù authentication/authorization từ chối yêu cầu. Đừng nhầm hai mức bảo vệ.

### 16.3. Spring AMQP ở phía application

Trong Spring Boot, connection AMQP được cấu hình độc lập:

```yaml
spring:
  rabbitmq:
    # Chỉ ví dụ endpoint nội bộ của private load balancer.
    host: rabbitmq-amqp.internal.example
    port: 5671
    virtual-host: prod.orders
    ssl:
      enabled: true
    connection-timeout: 5s
    requested-heartbeat: 30s
```

Cấu hình này **không bật TLS management** hoặc TLS Erlang distribution. Đối với production, phải xác minh CA, hostname verification, certificate chain và cấu hình SSL của Spring Boot đúng version, không vô hiệu hóa kiểm tra danh tính server. Mã ứng dụng không cần quyền truy cập `15672` chỉ vì có `RabbitTemplate` hoặc `@RabbitListener`.

Publisher confirms, consumer acknowledgements, retry và dead-letter vẫn hoạt động qua đường AMQP đã thiết lập; các tính năng ấy không biện minh cho việc mở cổng quản trị tới mọi application pod.

## 17. Triển khai firewall an toàn, tránh tự gây network partition

Không áp dụng một deny-all policy cho toàn cụm production khi chưa kiểm kê port và kiểm thử phân vùng. Trình tự thực dụng:

1. **Inventory:** ghi phiên bản RabbitMQ, plugins đang bật, listener thực tế, node names, IP/subnet, Erlang distribution port, CLI hosts, client endpoints, Prometheus endpoint, proxy/LB và cả IPv4/IPv6.
2. **Mô hình traffic:** vẽ ma trận nguồn–đích–cổng, xác định owner của từng rule. Cẩn trọng với Kubernetes DNS, peer discovery, NAT, hostNetwork và service meshes.
3. **Giữ đường quản trị an toàn:** bảo đảm còn bastion/console/kubectl exec đúng quyền trước khi hạn chế API/CLI; tránh tự khóa khả năng khôi phục.
4. **Bật TLS trước khi ép dùng cổng TLS:** xác minh AMQP TLS `5671` và Management HTTPS `15671` trước khi chặn cổng plain nếu chúng đang được dùng.
5. **Kiểm tra kết nối giữa mọi node:** xác minh `4369` và cổng distribution thực tế theo các chiều và đúng nguồn. Với quorum queue, kiểm tra leader/follower health và message flow.
6. **Rollout có giai đoạn:** cập nhật một nhóm nhỏ node hoặc môi trường staging trước; giữ kế hoạch rollback network rule/SSL config rõ ràng.
7. **Smoke test end-to-end:** publish với publisher confirm, consume/ACK, kiểm tra queues/quorum health; phép kiểm tra này cho biết dịch vụ đã thực sự hồi phục, không chỉ port mở.
8. **Negative tests:** từ nguồn không thuộc allowlist, chứng minh `15672/15671`, `4369/25672` và `15692` không truy cập được.
9. **Theo dõi sau thay đổi:** kiểm tra node disconnect, net split, repeated connection retries, blocked connections, HTTP 401/403/5xx, TLS handshake failures, metrics scrape failures và queue backlog.
10. **Audit:** ghi thời điểm, change ID, rule, nguồn/đích, kết quả test, owner và cách rollback. Không log cookie, private key, Authorization header.

### Vì sao phải lo phân vùng cluster?

Nếu firewall làm Erlang distribution bị gián đoạn, các node có thể mất khả năng liên lạc, bầu leader và phối hợp hoạt động. Quorum queue phụ thuộc quorum có thể tạm thời không chấp nhận thao tác khi thiếu đa số replica. Consumer bị ngắt, publisher confirm bị timeout hoặc requeue/redelivery có thể xảy ra.

**Không suy luận “node process còn chạy” = “cluster khỏe”**. Phải quan sát cluster membership, net splits, queue leader, publisher confirm, consumer ACK và độ trễ sau thay đổi.

Nếu khóa các cổng CLI trong lúc xử lý sự cố, việc kiểm tra bằng `rabbitmqctl` từ xa có thể lỗi dù AMQP clients vẫn hoạt động. Cần có đường quản trị địa phương/bastion được duyệt trước khi đưa firewall vào production.

## 18. Các sai lầm thường gặp

| Anti-pattern | Hậu quả | Thay thế |
| --- | --- | --- |
| Public `15672` vì “chỉ là trang trạng thái” | Lộ topology và mở bề mặt API quản trị | Private VPN/bastion, HTTPS, RBAC |
| Bật HTTPS nhưng vẫn mở HTTP `15672` trên mọi interface | Có đường truy cập không TLS/bỏ qua proxy | Bind loopback hoặc chặn HTTP bằng firewall; xác minh listener |
| Cho mọi application pod gọi HTTP API | Tăng bề mặt tấn công và khả năng thay đổi tài nguyên | App chỉ dùng AMQP `5671/5672` |
| Dùng `administrator` cho exporter/automation chỉ đọc | Quyền quá rộng, tăng tác động khi lộ credential | Tài khoản riêng, tags/ACL tối thiểu |
| Mở `4369/25672` ra Internet để cluster join | Phơi bày Erlang distribution | Chỉ cluster peer CIDR và host CLI được duyệt |
| Chặn `4369/25672` giữa node vì không thấy app dùng | Cluster mất liên lạc, quorum thất bại | Rule node-to-node hai chiều |
| Cho rằng `35672–35682` là cổng management server | Mở firewall sai | Phân biệt CLI-side port và server distribution |
| Có Erlang cookie nghĩa là inter-node được mã hóa | Có thể lộ traffic trên mạng | TLS distribution + phân đoạn mạng + cookie secret |
| Cho Grafana truy cập trực tiếp `15672` từ public | Lộ quản trị và metadata | Prometheus private metrics `15692`, dashboard riêng |
| Chỉ test HTTP 403 và kết luận firewall đã chặn | TCP vẫn tới endpoint, chỉ bị từ chối ở tầng app | Test cả mạng/TLS/auth với nguồn không tin cậy |
| Không kiểm tra IPv6 hoặc listener khác | Cổng vẫn lộ trên interface khác | Inventory `listeners`/OS sockets cho toàn node |
| Chỉ mở cổng ở một chiều trong cluster | Network partition hoặc join lỗi | Đối chiếu ma trận source/destination + egress/return |

## 19. Thực hành trên môi trường lab cô lập

Chỉ chạy trên RabbitMQ local/container test. Không tự thay đổi firewall, TLS hoặc port của cluster đang phục vụ người dùng khác.

### Bài A — không publish management ra tất cả địa chỉ host

Khởi chạy container test và bind các cổng **chỉ vào loopback của host**:

```bash
docker run --rm -d --name rabbit-net-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  rabbitmq:4-management

docker exec rabbit-net-lab rabbitmq-diagnostics -s listeners
```

Docker publish `127.0.0.1:15672` trên **host** khác với cấu hình `management.tcp.ip=127.0.0.1` **bên trong container**. Đây là ví dụ giảm khả năng truy cập từ ngoài host để thử nghiệm, không phải giải pháp quản trị production. Nếu host có Docker bridge/network có quy tắc riêng, vẫn cần xác nhận firewall và hành vi thực tế.

**Tiêu chí:** Host không công khai cổng `15672` ra mọi interface; RabbitMQ vẫn có listener management trong container.

### Bài B — phân loại listener và plugin

1. Chạy `rabbitmq-diagnostics -s listeners`.
2. Ghi lại địa chỉ bind, port, giao thức và plugin của mỗi listener.
3. So sánh `5672` với `15672`: thử dùng AMQP client kết nối `15672` và giải thích vì sao sai giao thức.
4. Kiểm tra vì sao `15671` hoặc `15692` không xuất hiện nếu chưa cấu hình.

**Tiêu chí:** Có bảng listener **quan sát được**, không mở port dựa trên danh sách mặc định.

### Bài C — tạo ma trận traffic cho ba node

1. Vẽ sơ đồ ba node cluster, hai nhóm application, một bastion, một Prometheus.
2. Chỉ rõ nguồn được phép tới `5671`, `15671`, `15692`, `4369`, `25672`.
3. Phân biệt server distribution `25672` và dải CLI-side `35672–35682`.
4. Bổ sung các luồng peer discovery/DNS và lưu ý chiều egress.

**Tiêu chí:** Không có đường public vào inter-node ports và không chặn node-to-node.

### Bài D — Management HTTPS và RBAC

Trên cluster test có TLS cert hợp lệ:

1. Cấu hình `management.ssl.port`, CA, cert, key.
2. Bật listener HTTPS trong private subnet.
3. Tạo tài khoản monitoring/management giới hạn, không cấp `administrator`.
4. Từ bastion được duyệt, gọi `GET /api/whoami` bằng HTTPS với CA tin cậy.
5. Từ subnet ứng dụng, kiểm tra management endpoint bị chặn ở tầng mạng.
6. Kiểm tra listener HTTP plain `15672` còn mở hay không.

**Tiêu chí:** HTTPS thực sự hoạt động, tài khoản tối thiểu, không còn đường HTTP public.

### Bài E — phát hiện và sửa lỗi kết nối cluster

Trong **cluster test**:

1. Thu thập `epmd -names` và `rabbitmq-diagnostics -s listeners` trên từng node.
2. Mô phỏng rule chặn `25672` **chỉ trong lab**, quan sát health và logs.
3. Phục hồi rule, kiểm tra membership, quorum queue và kết nối application.
4. So sánh triệu chứng với lỗi thiếu quyền HTTP API; tránh nhầm network partition với HTTP 401.

**Tiêu chí:** Nêu rõ cổng cần liên lạc giữa node và có kế hoạch rollback trước thay đổi.

### Bài F — monitoring không cần quyền admin

1. Bật `rabbitmq_prometheus` trên broker test nếu phù hợp.
2. Kiểm tra metrics listener `15692`.
3. Đặt rule chỉ cho Prometheus hoặc agent được cấp quyền vào cổng này.
4. Chứng minh Grafana có thể dùng Prometheus metrics mà không cần API account `administrator`.
5. Kiểm tra nguồn không thuộc allowlist không gọi được metrics endpoint.

**Tiêu chí:** Monitoring plane tách management plane, endpoint không public.

### Bài G — Kubernetes ingress policy

1. Sao chép NetworkPolicy mẫu sang manifest lab đã được cho phép.
2. Thay đúng labels, namespace, số cổng thực tế.
3. Xác minh app TLS thành công, admin proxy HTTPS hoạt động, peer Erlang kết nối được và Prometheus scrape được.
4. Từ pod không được cấp quyền, xác minh không tới Management/metrics/distribution.
5. Nếu áp dụng deny-all egress, thêm DNS và peer egress cần thiết rồi chạy lại test.

**Tiêu chí:** Rule cho phép đúng đường cần thiết, deny nguồn không tin cậy và không làm đứt cluster.

### Bài H — sự cố sau thay đổi firewall

Giả định một thay đổi rule khiến `rabbit-2` rời cluster, ứng dụng vẫn kết nối được `5671` vào `rabbit-1` nhưng publisher confirms bắt đầu timeout:

1. Nêu các kiểm tra theo thứ tự: listener, `4369`, distribution port thực tế, peer DNS, cookie, TLS distribution.
2. Kiểm tra quorum availability, node membership, queue leader và net split.
3. Đề xuất rollback network rule trước khi reset/xóa queue.
4. Nêu vì sao không được purge queue hoặc tăng retry vô hạn để “sửa” lỗi port.

**Tiêu chí:** Phân biệt đường AMQP client và đường node-to-node, không phá dữ liệu để chữa lỗi mạng.

## 20. Checklist đưa vào production

- [ ] Management UI/HTTP API không có endpoint public không kiểm soát.
- [ ] HTTP `15672` được vô hiệu hóa ở đường bên ngoài hoặc bind loopback/private + chặn mạng phù hợp.
- [ ] HTTPS `15671` có certificate hợp lệ, hostname verification và private admin access.
- [ ] HTTP API dùng principal riêng, tags/ACL tối thiểu, không dùng `administrator` cho ứng dụng thường.
- [ ] Secret, token, cookie và private key không xuất hiện trong log, repo hoặc câu lệnh CI công khai.
- [ ] App chỉ được phép truy cập đúng AMQP listener; TLS được bật nơi cần.
- [ ] Peer nodes được phép trao đổi `4369` và đúng distribution port; không phơi ra Internet.
- [ ] Dải CLI-side `35672–35682` được hiểu đúng và remote CLI chỉ từ host quản trị.
- [ ] Erlang cookie được quản lý như secret; inter-node TLS được đánh giá nếu mạng cần mã hóa.
- [ ] Prometheus endpoint chỉ cho phép monitoring subnet; không công khai metrics.
- [ ] Plugin listeners không sử dụng đã tắt hoặc bị chặn.
- [ ] Đã kiểm tra cả IPv4, IPv6, container port mapping, LB và Kubernetes NetworkPolicy.
- [ ] Đã thử từ nguồn được phép và nguồn bị cấm, không chỉ kiểm tra HTTP status.
- [ ] Đã xác minh quorum/cluster health và luồng publish → consume sau rollout.
- [ ] Có owner, change record, metric cảnh báo và phương án rollback bảo toàn message.

## 21. Câu hỏi tự kiểm tra

1. Vì sao `15672` không phải cổng dùng cho `RabbitTemplate.convertAndSend`?
2. Management UI và HTTP API có dùng cùng listener không? Tại sao chỉ chặn UI mà cho mở `/api` không an toàn?
3. Nếu bật `15671`, liệu `15672` chắc chắn đã tự tắt?
4. `management.tcp.ip=127.0.0.1` khác gì việc chỉ dùng URL `http://localhost:15672` trên browser?
5. Cổng `4369` do thành phần nào phục vụ?
6. Giá trị distribution port mặc định `25672` được tính từ cổng AMQP ra sao?
7. Dải `35672–35682` là cổng broker nhận AMQP hay dải cổng phía CLI?
8. Vì sao phải cho phép node A và node B liên lạc hai chiều theo đúng policy?
9. Erlang cookie bảo vệ điều gì và **không** bảo vệ điều gì?
10. TLS của Spring AMQP trên `5671` có mã hóa Erlang distribution giữa node không?
11. Vì sao HTTP 403 từ nguồn không tin cậy **không** chứng minh firewall đã chặn?
12. Khi nào nên đặt HTTP API phía sau VPN/bastion/reverse proxy có TLS?
13. Tag `monitoring` có giống tag `administrator` không? Vì sao không dùng admin cho dashboard?
14. `management` user tag khác `configure/write/read` trên vhost ở điểm nào?
15. Vì sao Prometheus nên thu `15692` thay vì cần tài khoản admin gọi `/api/queues` liên tục?
16. Một Kubernetes NetworkPolicy chỉ có ingress đã đủ khi namespace đang deny-all egress không?
17. Nếu IPv4 management chỉ bind loopback, điều gì còn phải kiểm tra về IPv6 và các listener khác?
18. Nếu ứng dụng vẫn mở được AMQP nhưng quorum queue không xử lý publish, kiểm tra luồng nào?
19. Vì sao mở `4369/25672` cho toàn Internet để chạy CLI là sai?
20. Khi thay đổi firewall một cluster production, cần lập rollback và smoke test gồm những gì?

## Tài liệu tham khảo

- [RabbitMQ — Networking and Port Access](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Management Plugin, UI, HTTP API, TLS and Tags](https://www.rabbitmq.com/docs/management)
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Clustering, Node Names and Ports](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Securing Inter-node and CLI Tool Communication with TLS](https://www.rabbitmq.com/docs/clustering-ssl)
- [RabbitMQ — TLS Support for Client Connections](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ — Authentication and Authorisation](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Prometheus Plugin](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure)
- [Spring Boot — RabbitMQ AMQP Configuration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
