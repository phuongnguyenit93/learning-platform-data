# Chẩn đoán container truy cập được bằng IP nhưng sai DNS hoặc cổng publish

Một ứng dụng `web` trong Docker mở trang thành công khi gọi `http://172.20.0.5:8080` từ một container khác. Tuy nhiên `http://web:8080` lại báo không tìm thấy tên; trên host, `http://localhost:18080` báo `connection refused`. Một kỹ sư có thể nghĩ “container không có mạng” rồi restart Docker, tắt firewall hoặc publish toàn bộ cổng. Những thao tác đó thường không giải quyết đúng vấn đề và còn làm thay đổi bề mặt tấn công.

Thực tế ba phép thử này đi qua **ba cơ chế khác nhau**: phân giải tên trong mạng Docker, kết nối TCP tới địa chỉ/cổng đang được ứng dụng lắng nghe, và ánh xạ cổng **host → container**. Một phép thử bằng IP thành công chỉ chứng minh một luồng cụ thể tại một thời điểm, **không chứng minh DNS, publish, TLS hay HTTP Host header đều đúng**.

Bài học thuộc chương **Thực hành tổng hợp** của module **NETWORK_TROUBLESHOOTING**. Tư duy xuyên suốt: xác định triệu chứng và phạm vi, đi theo chuỗi DNS → IP/routing → TCP → TLS → HTTP, thu chứng cứ từ nhiều network namespaces, log, packet và cấu hình thực tế, rồi mới đề nghị thay đổi có phê duyệt. Mọi bước dưới đây có thể áp dụng cho Docker Engine trên Linux, với ghi chú riêng khi Docker Desktop, rootless Docker, Compose hoặc Kubernetes có cơ chế khác.

> **An toàn thực hành:** Chỉ thao tác với Docker daemon, container và network mà bạn có quyền quản trị. Ưu tiên các lệnh **chỉ đọc** như `docker inspect`, `docker ps`, `docker network inspect`, `docker logs`, `ss`, `getent` và một vài HTTP GET an toàn. Những lệnh tạo container, nối mạng, publish port, thay DNS/firewall/NAT hoặc khởi động lại dịch vụ chỉ dùng trong **lab cô lập hoặc change đã được phê duyệt**; không làm trên workload production để “thử xem”. Đừng publish cổng quản trị ra `0.0.0.0`, đừng tắt TLS/hostname validation hay mở Docker socket cho người không được cấp quyền. Docker socket/nhóm `docker` thường cho khả năng quản trị máy chủ ở mức rất cao. Tên, IP, port và log dưới đây là ví dụ; không giả chúng là địa chỉ thực của môi trường bạn.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Vẽ được luồng **container A → container B**, **host → published port**, **máy ngoài → host**, phân biệt Docker embedded DNS với DNS của host.
2. Giải thích namespace mạng, interface `eth0`, bridge, veth, default route và **loopback riêng của mỗi container**.
3. Đọc đúng `-p [hostIP:]hostPort:containerPort`, `-P`, `EXPOSE` và bản đồ `HostIp/HostPort` trong Docker inspect.
4. Giải thích vì sao IP truy cập được nhưng tên không phân giải: khác Docker network, thiếu network alias, sai tên dịch vụ, search domain, DNS forwarder hoặc application cache.
5. Hiểu Docker DNS `127.0.0.11` trên **user-defined networks**, đồng thời phân biệt default `bridge` và Compose service discovery.
6. Phân biệt listener bind `127.0.0.1` với `0.0.0.0`/`::` **bên trong container** và tác động tới published port.
7. Dùng `docker ps`, `docker inspect`, `docker network inspect`, `docker port`, `ip`, `ss`, `getent`, `curl` và `tcpdump` có chọn lọc.
8. Phân biệt DNS failure, TCP `connection refused`, connect timeout, TLS handshake error, HTTP 404/502/503 và container/app health state.
9. Khoanh lỗi DNS, host firewall, Docker forwarding/NAT, proxy, port collision, IPv4/IPv6, custom networks, Docker Desktop/rootless và Compose.
10. Thực hiện lab có thể tái hiện với success criteria, evidence matrix, negative tests, cleanup và không mở cổng ngoài ý muốn.
11. Phân tích 16 tình huống lỗi A–P từ dữ liệu mô phỏng, trả lời 40 bài tập và lập báo cáo có nguyên nhân/owner/rollback.
12. Xác minh sửa lỗi **không làm hỏng kết nối giữa container, bảo mật host hoặc kết nối từ bên ngoài**.

## 2. Bản đồ luồng trước khi chạy một lệnh

```mermaid
flowchart LR
  CA["Container client<br/>netns A"] -->|"DNS service name + TCP"| CB["Container web<br/>netns B, :8080"]
  H["Docker host<br/>localhost:18080"] -->|"publish/NAT/proxy"| CB
  R["Remote client"] -->|"host-IP:18080 + firewall"| H
  CA -. "Docker embedded DNS<br/>on user-defined bridge" .-> DN["127.0.0.11<br/>within container"]
```

Lưu ý: sơ đồ khái niệm này giả định `web` đã được publish cổng host 18080 về container 8080 và client cùng user-defined Docker network. Ở Docker Desktop, Linux daemon nằm trong máy ảo; kết nối host→container được Docker Desktop forward qua lớp bổ sung. Ở rootless Docker, có thể tồn tại user-space forwarding stack thay vì cơ chế iptables trên host truyền thống.

**Ba câu hỏi khóa sổ:**

- *Ai đang gọi?* Máy ngoài, host Docker, container client hay chính container server? Mỗi phía có network namespace/DNS/route khác.
- *Tên và cổng nào?* `web:8080` chỉ có ý nghĩa trong Docker network nơi tên `web` được đăng ký; `localhost:18080` từ host là một mục tiêu khác.
- *Đến điểm nào bị dừng?* Không giải được tên (DNS), giải ra IP nhưng TCP fail, TCP OK nhưng TLS fail, hay HTTP trả lỗi.

Nếu chưa chốt được ba điều này, **chưa có căn cứ sửa firewall hoặc Docker DNS**.

## 3. Bảng phân loại triệu chứng và bằng chứng đầu tiên

| Triệu chứng thực tế | Lớp ưu tiên | Phép đọc tiếp |
| --- | --- | --- |
| `Could not resolve host: web` | Resolver/Docker network alias | `getent hosts web` ở **client container**, inspect networks |
| `Temporary failure in name resolution` | DNS timeout/SERVFAIL/resolver | `/etc/resolv.conf`, source DNS context, logs |
| `Name or service not known` | NXDOMAIN/lookup/search domain | Tên service chính xác, network membership |
| `curl http://IP:8080` OK, `http://web:8080` fail | DNS/alias/name cache | So lookup qua NSS/actual IP trên cùng client |
| `web` resolve đúng IP, TCP `Connection refused` | Port/listener/RST | `ss -lnt` trong server namespace, service logs |
| `web` resolve đúng IP, TCP timeout | Route/ACL/drop/listener backlog | SYN/SYN-ACK, network inspect, firewall counters |
| `localhost:18080` từ host refused | Publish/bind/listener/host network | `docker port`, inspect Ports, host `ss` |
| Host access OK, remote client timeout | HostIP bind, firewall/cloud ACL/route | Published HostIp, reachability từ remote, logs |
| TCP OK nhưng TLS `PKIX`/SAN error | Certificate/SNI/trust path | HTTPS endpoint/hostname, JSSE/OpenSSL evidence |
| HTTP 404 từ gateway | HTTP Host/path routing | Request Host/URL, access log, upstream route |
| HTTP 502/503 sau TCP/TLS | Reverse proxy/backend/readiness | Upstream logs, backend service/port |
| `docker ps` có container `Up` | Process còn chạy | **Chưa** chứng minh listener/health/port mapping đúng |

**Không gộp** `connection refused` với `timeout`: RST thường hàm ý một thiết bị/host trả lời rằng kết nối không được chấp nhận; timeout có thể là packet drop/routing/peer unreachable hoặc tool chưa nhận response. Một DNS error không thể sửa bằng `-p` nếu container client chưa xác định được IP.

## 4. Network namespace: `localhost` có nhiều nghĩa

Trong Linux, một container thông thường chạy trong **network namespace riêng** với:
 
- Interface loopback `lo` và IP `127.0.0.1`/`::1` riêng.
- Interface `eth0` (thường nối qua veth tới Docker bridge), IP và route riêng.
- TCP/UDP listeners và các port độc lập với namespace của host.
- Resolver configuration (`/etc/resolv.conf`), hosts mapping (`/etc/hosts`) và NSS/app DNS cache riêng.
 
```mermaid
flowchart LR
  HOST["Host namespace<br/>127.0.0.1"] --> V["Docker bridge / forwarding"]
  V --> C["web container namespace<br/>eth0 172.20.0.5"]
  C --> L["Container localhost<br/>127.0.0.1:8080"]
```

Nếu ứng dụng **chỉ bind `127.0.0.1:8080` trong container**, một tiến trình **bên trong cùng container namespace** gọi loopback có thể thành công, nhưng client container khác kết nối tới `172.20.0.5:8080` sẽ không tới listener ấy. Publish port không tự biến listener loopback thành listener trên `eth0`. Ngược lại, host `127.0.0.1:8080` là host loopback, **không phải** container loopback.

**Ngoại lệ:** `--network host` trên Linux đặt process vào host network namespace; khi đó ý nghĩa `localhost` khác và Docker `-p` thường bị bỏ qua/cảnh báo. Chế độ host networking trên Docker Desktop/Windows/macOS phụ thuộc phiên bản/tính năng; không giả giống Linux.

## 5. Listener bind: `0.0.0.0` khác `127.0.0.1`

| App bind trong container | Test `localhost:8080` từ chính container | Test containerIP:8080 từ peer | Host publish 18080→8080 |
| --- | --- | --- | --- |
| `127.0.0.1:8080` | Thường OK | Thường refused / không tới listener | Thường không kết nối được tới listener qua containerIP |
| `0.0.0.0:8080` | OK nếu app khỏe | Có thể OK nếu cùng network/ACL | Có thể OK khi publish/host path đúng |
| `172.20.0.5:8080` | Loopback có thể không OK | OK trên IP ấy nếu app chạy | Có thể OK khi publish đúng |
| `[::]:8080` | Tùy IPv6-only/dual-stack socket | Tùy IPv6 enable/`IPV6_V6ONLY` | Tùy Docker/daemon IPv6/publish config |
| Không có listener | Refused/timeout theo stack | Refused/timeout | Publish không thể tạo HTTP service |

Đối với web framework trong container, nhiều dịch vụ nên lắng nghe trên interface thích hợp (thường `0.0.0.0` cho IPv4) **sau khi đã áp dụng bảo mật đúng ở Docker network/gateway/firewall**. Nhưng không tự đổi bind address production: có thể vô tình mở service cho các container khác, làm hỏng tenant isolation. Xác minh network policy và scope trước khi thay đổi.

### 5.1. Lệnh xác định listener thực

```bash
# Chỉ trong đúng server container, khi có ss; chỉ đọc:
docker exec web ss -lnt

# Nếu image minimal không có ss, dùng logs/đọc process config;
# hoặc chẩn đoán trong lab bằng một container tool phù hợp.
docker logs --since 10m --tail 100 web
```

Nhiều image minimal không cài `ss`, `curl`, `bash` hay package manager. Thiếu tool **không phải** chứng cứ ứng dụng thiếu listener. Không cài debug tools vào container production khi chưa được phép; có thể dựa host instrumentation hoặc disposable diagnostic container trong lab đã duyệt.

## 6. Docker network driver: bridge mặc định và user-defined bridge

Trong Docker Engine Linux thông dụng:

- **Default `bridge` network**: các container có thể giao tiếp bằng IP trong bridge theo networking rules, nhưng **automatic container-name DNS discovery không tương đương user-defined bridge**. Legacy `--link` có hành vi riêng đã không còn là lựa chọn thiết kế khuyến nghị.
- **User-defined bridge**: Docker cung cấp **embedded DNS** để containers cùng network phân giải tên/container aliases theo phạm vi network; thường hiển thị resolver `127.0.0.11` trong container.
- **Compose** thường tạo một **user-defined network** riêng theo project; service names được đăng ký để các services trên cùng network truy cập.
- **Overlay** (Swarm) có service discovery/virtual IP/DNS riêng; không đồng nhất với Docker bridge standalone.
- **Host/macvlan/ipvlan/none** có các đặc tính routing, discovery và publish port khác nhau; không dùng giả định “bridge + NAT” cho tất cả drivers.

### 6.1. Cùng IP subnet chưa đủ kết luận cùng Docker network

Hai containers có thể có IP nhìn giống dải `172.x.x.x` nhưng ở **hai namespaces/bridges khác nhau**. Kiểm **network ID** và membership chứ không chỉ nhìn ba octets đầu của IP. Nếu một container có nhiều network attachments, một tên có thể resolve sang IP ở network chung, và việc chọn network của application/proxy phụ thuộc cấu hình.

```bash
# Read-only, chỉ cho các containers/networks bạn được quyền xem:
docker network ls
docker inspect web --format '{{json .NetworkSettings.Networks}}'
docker inspect client --format '{{json .NetworkSettings.Networks}}'
docker network inspect app_net
```

Output Docker inspect có thể chứa network topology, container labels, environment metadata hoặc internal IPs. Giới hạn chia sẻ/redact; không dump toàn bộ sang ticket công khai.

## 7. Docker embedded DNS `127.0.0.11`

Trên các user-defined Docker networks, container resolver thường trỏ tới `127.0.0.11`. Docker embedded DNS phục vụ tên/aliases nội mạng và forward các truy vấn ngoài phạm vi theo cấu hình daemon/host.

```text
Inside a user-defined network container:
  /etc/resolv.conf:
    nameserver 127.0.0.11
    options ndots:0        # just an example; options vary

Client resolves "web":
  embedded DNS → IP of web on shared Docker network

Client resolves "example.org":
  embedded DNS → configured upstream resolver path
```

**Không coi `127.0.0.11` là server DNS bên ngoài** hoặc địa chỉ phải ping. Đây là loopback/namespace interface phục vụ cơ chế embedded DNS, có thể xuất hiện khác với DNS của host. Các resolver libraries có thể cache answer, use `/etc/hosts` hoặc đọc `resolv.conf` theo cách khác.

### 7.1. Lệnh kiểm từ đúng client container

```bash
docker exec client cat /etc/resolv.conf
docker exec client cat /etc/hosts
docker exec client getent hosts web

# Khi image có nslookup:
docker exec client nslookup web
```

`getent` theo NSS/system resolver không nhất thiết giống `nslookup` (chủ yếu DNS). Chúng còn khác **app-level cache**: Java có thể cache tên trong JVM, Node.js/Go/library client có resolver semantics riêng, và app có thể reuse kết nối TCP thay vì tra DNS lại. Đừng kết luận DNS server đang lỗi chỉ vì app vẫn gọi IP cũ nếu nó đang giữ connection pool.

## 8. Compose service name, container name, alias và project scope

Trong một Compose project thông dụng, service `web` được truy cập bằng **service name `web` và container port** từ service khác cùng network. Chẳng hạn `http://web:8080` nếu web lắng nghe 8080. Host publish `18080:8080` **không làm `web:18080` đúng** cho internal calls.

Một số thực tế cần kiểm:
 
1. Compose project thường có network riêng như `<project>_default`; chạy hai projects khác nhau mặc định **không chung DNS scope**.
2. `container_name`, `hostname`, network `aliases` và **service name** là những cơ chế khác nhau; xác nhận alias effective qua inspect thay vì dựa đoán.
3. Một service có nhiều replicas: tên service có thể trả nhiều endpoint IPs; IP container thay khi recreate. **Không hardcode IP** cho ứng dụng lâu dài.
4. Network alias chỉ có ý nghĩa trên network được khai báo/attach; cùng alias trên hai networks có thể tạo kết quả phụ thuộc scope.
5. Docker Compose `depends_on` mặc định điều phối thứ tự khởi động, **không bảo đảm app đã sẵn sàng nhận HTTP**; health/readiness cần kiểm riêng, tùy cú pháp/phiên bản Compose.
6. `links`, alias tự đặt và `extra_hosts` có thể override hoặc tạo resolution khác mong đợi. `/etc/hosts` entry cũ có thể làm tên đúng nhưng IP sai.

### 8.1. Mô hình Compose trong lab

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
    networks:
      - app_net

  client:
    image: busybox:stable
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - app_net

networks:
  app_net:
    driver: bridge
```

Đây là **snippet minh họa**, không yêu cầu tạo file khác. Nginx trong image chuẩn thường lắng nghe container port 80; `client` có thể dùng `wget -qO- http://web:80/`, trong khi host có thể thử `curl http://127.0.0.1:18080/`. Việc image tags/availability/Compose version thay đổi theo môi trường; không coi ví dụ là contract production. Nếu máy chủ Docker nằm từ xa, `127.0.0.1` trong lệnh `curl` phải là **host Docker thực**, không phải máy laptop nơi CLI SSH tới.

## 9. DNS scope: tên `web` không phổ quát

`web` trong container user-defined network là một tên nội bộ **theo phạm vi Docker network**. Nó không tự trở thành DNS record của host, laptop, Internet hoặc mạng doanh nghiệp. Tương tự, `localhost` không phải service discovery.

| Nguồn chạy lệnh | `web` resolution | Địa chỉ phù hợp khi đúng config |
| --- | --- | --- |
| `client` cùng user-defined `app_net` | Thường phân giải được | `http://web:80` |
| Container ở network khác | Thường không có alias `web` | Cần network architecture/policy phù hợp |
| Docker host shell | Không tự có Docker DNS name `web` | `http://127.0.0.1:18080` nếu publish loopback |
| Laptop từ xa | Không tự biết tên `web` | Host IP/DNS doanh nghiệp + published port, firewall |
| Backend trong cùng Pod Kubernetes | Không dùng Compose name như mặc định | Kubernetes Service DNS/localhost theo Pod model |
| Container `--network host` | Không dùng embedded bridge DNS như bridge model | Host network resolver/sockets |

Nếu host `getent hosts web` thất bại nhưng container client `getent hosts web` thành công, đó có thể là **thiết kế đúng**, không phải lỗi DNS.

## 10. `ports` vs `expose` vs `EXPOSE` vs `-P`

| Cấu hình | Ý nghĩa | Không đồng nghĩa |
| --- | --- | --- |
| Dockerfile `EXPOSE 80` | Metadata/documentation về container port được dự kiến | Không tự mở listener/publish host |
| Compose `expose: ["80"]` | Khai báo port container cho service/metadata; các containers chung network vốn có thể kết nối các cổng được policy cho phép | Không tạo host mapping |
| Compose `ports: ["18080:80"]` | Host port 18080 → container port 80; HostIP mặc định phụ thuộc cấu hình daemon | Không đổi container listener thành 18080 |
| `docker run -p 127.0.0.1:18080:80` | Publish host loopback IPv4 18080 → container TCP/80 | Không công bố DNS name `web` cho host |
| `docker run -P` | Publish các exposed container ports sang **host ports được Docker cấp** | Không đảm bảo host port = container port |
| `--network host` | Container dùng host network stack theo platform | `-p` thường không có hiệu lực |

**Cảnh báo:** Khi không chỉ rõ Host IP, Docker Engine có thể bind trên mọi host interfaces (ví dụ `0.0.0.0`/`::` tùy daemon/IPv6 config), khiến dịch vụ lộ ra ngoài nếu firewall cho phép. Trong lab ưu tiên `127.0.0.1:18080:80` và xác nhận sau publish. Một số phiên bản Docker cũ có caveat về loopback publishing với host cùng L2 segment; không dựa duy nhất vào bind localhost như một security boundary mà không kiểm Docker version/firewall/host exposure.

## 11. Đọc chính xác mapping `HostIP:HostPort:ContainerPort`

Ví dụ `-p 127.0.0.1:18080:80/tcp` có ba tọa độ:

```text
Docker host TCP destination: 127.0.0.1:18080
              |
              | Docker publish / forwarding
              v
Container destination: <container IP>:80/tcp
              |
              v
Process listening inside container on :80
```

- `18080` là **port trên host**.
- `80` là **port container được forward tới**.
- `127.0.0.1` là **HostIP trên host**, không phải container IP.
- `tcp` là transport protocol; UDP cần khai báo riêng `.../udp`.
- Publish host port không ảnh hưởng container client gọi web bằng `web:80` trên cùng network.
 
```bash
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
docker port web
docker inspect web --format '{{json .NetworkSettings.Ports}}'
```

Inspect có thể hiện:

```json
{
  "80/tcp": [
    { "HostIp": "127.0.0.1", "HostPort": "18080" }
  ]
}
```

Nếu `80/tcp: null`, điều đó có thể nghĩa Docker biết cổng nhưng **không có host mapping**. Nếu mapping tới `8080/tcp` trong khi Nginx chỉ nghe `80`, host forward tới cổng **không có listener**. Đọc **actual container port** từ inspect, không suy theo “image expose port” hoặc port trong URL của host.

## 12. Docker publish không sửa DNS và không thay tên ứng dụng

Một câu cấu hình `ports: ["18080:80"]` chỉ tạo đường **host:18080 → web:80**. Tình huống:
 
- `client` cùng `app_net` gọi `http://web:80`: không cần publish host port.
- `client` gọi `http://web:18080`: thường sai, vì `18080` là host port, không phải process listener container.
- Host gọi `http://localhost:18080`: cần mapping tồn tại và listener ở container port 80.
- Host gọi `http://web:80`: có thể không giải được `web` vì host resolver không dùng Docker embedded DNS.
- Laptop bên ngoài gọi `http://127.0.0.1:18080`: gọi **loopback của laptop**, không phải Docker host; cần host address phù hợp và ingress exposure được cho phép.
 
**Không “sửa DNS” bằng cách publish cổng**, và không “sửa published port” bằng cách gán `/etc/hosts` tùy tiện. Chúng là **hai lớp khác nhau**; có thể cùng lỗi nhưng cần chứng cứ riêng.




## 13. Phân biệt Docker IP với host IP và Service VIP

Một IP như `172.20.0.5` có thể là địa chỉ **container interface** trên một bridge do Docker tạo. Nó không phải địa chỉ host public. Một IP như `192.0.2.10` trong tài liệu có thể đại diện địa chỉ host; dải `192.0.2.0/24`, `198.51.100.0/24` và `203.0.113.0/24` dành cho ví dụ, không phải mạng production.

| IP | Thuộc thành phần nào? | Từ đâu có thể truy cập? |
| --- | --- | --- |
| Container `eth0` IPv4 | Endpoint trong Docker network | Containers cùng network/path được phép; host tùy engine |
| Docker bridge/gateway IP | Host bridge side | Container→host bridge, tùy firewall |
| Host loopback `127.0.0.1` | Host namespace | Chỉ client trong host namespace theo phạm vi loopback |
| Host LAN/public IP | Host NIC/VM/VPC | Máy ngoài với route, ACL và published listener phù hợp |
| Service VIP/Compose alias | DNS/service routing abstraction | Phạm vi network/service discovery cụ thể |
| Docker Desktop VM IP | Daemon Linux VM | Không nhất thiết route được từ host OS |
| Kubernetes ClusterIP | Virtual Service address | Chủ yếu trong cluster, không tự là Docker publish |

Docker IP có thể đổi sau recreate. **Dùng DNS service name nội mạng** thay vì hardcode container IP cho cấu hình bền vững, nhưng trong chẩn đoán có thể test IP như một **đối chứng tạm thời**. Không dựa vào IP cố định để “fix” DNS trong production nếu chưa xác định chính sách addressing.

## 14. HTTP từ container tới container: đúng port và đúng Host

Giả sử service `api` trong container nghe TCP/8080, được publish host port 19090:
 
```yaml
services:
  api:
    image: example/api:approved
    ports:
      - "127.0.0.1:19090:8080"
  worker:
    image: example/worker:approved
```

Hai services cùng Compose network mặc định:
 
- Worker gọi `http://api:8080/health`, **không** `api:19090`.
- Host gọi `http://127.0.0.1:19090/health`.
- Nếu gọi `http://api:8080` giải ra IP và connect OK nhưng nhận HTTP 404, kiểm **Host header/path/router**. DNS và TCP không còn là giả thuyết đầu tiên.
- Nếu backend dùng HTTPS, không gọi bằng IP rồi bỏ hostname validation: certificate SAN và SNI có thể yêu cầu tên `api.internal.example`. Dùng DNS/hostname đúng hoặc test chỉ thay resolution mà giữ SNI khi được phép.

**Đừng nhầm `localhost` trong worker** với `localhost` trong API container. Worker `http://localhost:8080` gọi chính worker network namespace.

## 15. Mô hình phân giải tên: `getent`, `nslookup`, `dig` và app cache

Các lệnh không đo cùng một điều:

```bash
# Từ đúng client container:
docker exec client getent hosts web
docker exec client cat /etc/resolv.conf
docker exec client cat /etc/hosts

# Khi có tool:
docker exec client nslookup web
```

- `getent hosts` đi qua NSS, có thể dùng `/etc/hosts` và các nguồn khác; **không phải DNS-only proof**.
- `nslookup`/`dig` thường query DNS trực tiếp hoặc theo resolver configuration, có thể khác search path/NSS.
- Java, Node.js, Go, curl có **cache/resolver behavior riêng**; một app đang reuse TCP không lookup lại tên.
- `/etc/hosts` có thể map `web` đến IP cũ, khiến `getent` “thành công” nhưng **sai peer**.
- Docker embedded DNS trả service aliases trong network scope, nhưng external domains cần upstream resolver và network path hoạt động.
 
**Để khoanh:** ghi timestamp UTC, source container, resolver config, `getent` result, DNS rcode/answer khi cần, actual `remote_ip` của request và application stack/cache TTL. **Không** ép flush mọi DNS cache production chỉ để thử.

## 16. Kiểm đúng thời điểm và đúng container revision

Một lỗi “chỉ lúc deploy” có thể do service `web` chưa sẵn sàng, container đã bị recreate với IP mới, tên alias chưa đăng ký trên đúng network hoặc proxy cache upstream cũ.

Cần ghi:
 
1. Container name, ID ngắn, image digest/version, Created/StartedAt, restart count.
2. Compose project label và network memberships.
3. Resolver config tại **client đang chạy** và trước/sau recreate.
4. DNS answer + TTL và actual peer IP của app.
5. Health status vs application listener readiness.
6. Proxy/backend upstream cache/reload event.
7. Connection pool/new vs old requests, retry/timeout settings.
 
```bash
docker ps --no-trunc --format 'table {{.Names}}\t{{.ID}}\t{{.Status}}\t{{.Ports}}'
docker inspect web --format '{{json .State}}'
docker inspect web --format '{{json .NetworkSettings.Networks}}'
docker logs --since 10m --tail 100 web
```

`docker ps` là snapshot, không chứng minh trạng thái vào đúng giây lỗi. So timestamps/logs events, không tự xóa/recreate containers làm mất chứng cứ.

## 17. Quy trình kiểm DNS từ nguồn bị lỗi

**Bước A — Chỉ ra chính xác caller:**
 
```text
Client=worker@project-a
Target=http://api:8080/health
Actual error=Could not resolve host: api
Time=2026-12-08T09:15:00Z
```

**Bước B — Tìm network chung:**

```bash
docker inspect worker --format '{{json .NetworkSettings.Networks}}'
docker inspect api --format '{{json .NetworkSettings.Networks}}'
```

Nếu hai containers không chung network có service discovery alias phù hợp, đó là bằng chứng mạnh; tuy vậy một DNS server external hoặc `extra_hosts` vẫn có thể giải tên. Không khẳng định “Docker DNS hỏng” khi network topology không hỗ trợ tên ấy.

**Bước C — So tên và aliases:**

```bash
docker inspect api --format '{{json .NetworkSettings.Networks}}'
docker network inspect <approved-network-name>
```

Tìm network ID, aliases/endpoint names và containers. **Không** giả field aliases có format giống nhau trên mọi Docker Engine/driver/version.

**Bước D — Test resolver ở client:** `getent hosts api`, `/etc/resolv.conf`, `/etc/hosts`; nếu DNS response thực rỗng, phân biệt NXDOMAIN, SERVFAIL, timeout. Nếu có IP thì tiến đến TCP; nếu IP khác dự kiến, so source network attachment, alias conflicts và app cache.

**Bước E — Xác nhận endpoint thật:** TCP tới đúng `api:8080` hoặc resolved IP:8080; kiểm listener và logs ở server. Nếu DNS đã giải đúng mà TCP không thông, đừng tiếp tục sửa DNS theo cảm tính.

## 18. Quy trình kiểm host published port

**Bước A — Quan sát mapping:**

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port api
docker inspect api --format '{{json .NetworkSettings.Ports}}'
```

**Bước B — Xác định chính xác host chạy Docker:** hostname/IP của daemon, không nhầm máy chạy CLI. `docker context ls` có thể cho biết context đang chọn, nhưng output có endpoints và metadata nên chỉ chia sẻ phần được phép.

**Bước C — Xác định HostIp bind:** `127.0.0.1` chỉ dành cho host-local tests; nếu remote phải truy cập, HostIp/host firewall/ACL cần thiết kế và phê duyệt. **Không tự đổi thành `0.0.0.0`** để “thử có hoạt động không”.

**Bước D — Xác định containerPort listener:** ứng dụng có đang nghe ở container port? Bind loopback hay any interface? `docker inspect` mapping đúng không? Nếu port 18080 forward tới container port 8080 mà app chỉ nghe 80, vấn đề là **mapping target mismatch**.

**Bước E — Test theo ranh giới:** cùng container → container IP từ peer → host loopback:HostPort → remote hostIP:HostPort (chỉ khi được phép). Quan sát bước đầu thất bại.

```bash
# Từ đúng host Docker, sau khi xác nhận published HostIp 127.0.0.1:
curl --connect-timeout 2 --max-time 5 --retry 0 \
  -sS -o /dev/null -w 'http=%{http_code} peer=%{remote_ip} total=%{time_total}\n' \
  http://127.0.0.1:18080/
```

HTTP status khác 200 chưa chắc network lỗi: có thể auth/redirect/Host. `curl` exit code 0 không có nghĩa HTTP status được ứng dụng đánh giá là success.

## 19. Đọc `docker port` và `docker ps` đúng cách

Hai lệnh giúp thấy **port mapping được cấu hình/đang hiện diện**, không tự chứng minh listener khỏe.

```text
docker ps:
web   Up 2 minutes   127.0.0.1:18080->80/tcp

docker port web:
80/tcp -> 127.0.0.1:18080
```

Kết luận được: Docker đang công bố TCP/80 của container qua host loopback 18080. Chưa kết luận:
 
- Nginx/app đang listen TCP/80.
- TLS/certificate/HTTP Host đều phù hợp.
- Remote client truy cập được host 18080.
- Host firewall/iptables/nftables forwarding đang không có policy drop.
- Docker Desktop/VM forwarding chain đã hoàn tất.
 
**Phép thử phù hợp:** đọc listener trong container, GET từ host, sau đó từ allowed remote source; ghép logs/packet để khoanh hop nếu thất bại.

## 20. Sai kiểu giao thức: HTTP, HTTPS và UDP publish

- `http://host:18080` gọi HTTP plaintext; `https://host:18080` đòi TLS. Nếu app chỉ HTTP, TLS client có thể báo `wrong version number` hoặc reset.
- Reverse proxy container nghe HTTPS/443 nhưng mapping host 18443→80 sẽ không tạo TLS server; phải nhìn **actual listener protocol**.
- `-p 5353:53/udp` publish UDP/53; `-p 5353:53` mặc định TCP, không thay thế UDP (và ngược lại).
- HTTP/2 gRPC đòi TLS/ALPN `h2` hoặc h2c theo đúng cấu hình; một TCP connect thành công chưa chứng minh gRPC status=OK.
- Redis/PostgreSQL/MySQL dùng giao thức riêng: `curl` tới port của chúng không phải phép thử ứng dụng đúng.
 
```bash
# Chỉ đọc mapping protocol cho container đã cấp quyền:
docker inspect dns_service --format '{{json .NetworkSettings.Ports}}'
```

Đừng “đổi thử” từ HTTPS sang HTTP để bỏ kiểm chứng TLS trong production. Nếu cần đối chứng trong lab, ghi rõ protocol/verification được dùng.

## 21. Host port đã bị chiếm

Triệu chứng khi chạy container trong lab có thể là:

```text
Error response from daemon:
  driver failed programming external connectivity on endpoint web ...
  Bind for 127.0.0.1:18080 failed: port is already allocated
```

Đây là **lỗi cấp phát host port**, không phải Docker DNS hay app container port 80. Có thể listener khác đang dùng cùng HostIP:port/transport, hoặc Docker daemon/proxy giữ mapping.

```bash
# Read-only trên host Linux thực:
ss -lnt
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

Xác minh cả IPv4/IPv6 bindings, host namespace và daemon instance. **Không kill** process không rõ chủ sở hữu, không chọn một port mới rồi expose công khai nếu chưa có chủ sở hữu/chính sách. Nếu owner đồng ý thay host port, ghi thay đổi ở deployment, clients và firewall; host port **không cần trùng container port**.

## 22. Host firewall, Docker forwarding và NAT

Trên Docker Engine Linux bridge mode, publish port thường sử dụng netfilter NAT/forwarding rules và/hoặc userland proxy tùy daemon/version/config. Một packet từ máy ngoài đến host:18080 có thể đi:
 
```mermaid
flowchart TD
  R["Remote SYN<br/>hostIP:18080"] --> H["Host NIC / ingress firewall"]
  H --> N["Docker port publishing<br/>DNAT / proxy"]
  N --> B["Bridge / veth / containerIP:80"]
  B --> L{"Container app listens?"}
  L -->|Có| A["TCP established → HTTP"]
  L -->|Không| E["RST / timeout depending path"]
```

Hệ thống firewall trên Linux có thể dùng iptables (legacy/nft backend), nftables rules, cloud security groups, host firewalld hoặc CNI policies. **Không tự giả tất cả traffic published port đi qua chain INPUT**; forwarded traffic thường có đường đi khác. Docker-managed chains như `DOCKER-USER` xuất hiện ở một số cấu hình iptables backend, nhưng chi tiết phụ thuộc Docker Engine version/firewall backend. **Không xóa Docker chains**, flush iptables/nftables hoặc tắt UFW/firewalld như phép thử.

### 22.1. Read-only host observations

```bash
ip -s link
ip route
ss -lnt

# Chỉ khi owner cho phép đọc rule set; output có thể nhạy cảm:
sudo -n iptables -S
sudo -n iptables -t nat -S
# Nếu host dùng nftables:
sudo -n nft list ruleset
```

**Giới hạn:** listing rules rất dài, nhạy cảm, và không trực tiếp chứng minh packet cụ thể match rule nào. Cần connection tuple, interface, mark/VRF, rule counters/flow logs và two-point capture. Không đọc/copy nguyên ruleset tenant khác vào ticket công khai.

## 23. Publish loopback và remote access

Nếu mapping là `127.0.0.1:18080->80/tcp`:

- Từ host Docker, `curl http://127.0.0.1:18080` có thể thành công.
- Từ laptop khác, `curl http://127.0.0.1:18080` sẽ gọi **laptop đó**, không truy cập Docker host.
- Từ laptop gọi `http://<docker-host-lan-ip>:18080` có thể timeout/refused vì host **không bind** tới LAN IP.
- Việc thay binding thành `0.0.0.0:18080` có thể làm cổng mở trên nhiều interfaces và cần security review, host firewall, cloud ingress ACL và TLS/reverse proxy nếu là service nhạy cảm.

**Không “fix remote access” bằng cách vô hiệu firewall** hoặc đổi HostIp không có phạm vi. Một giải pháp đúng có thể là **reverse proxy được quản lý** với TLS/auth, hoặc không cho remote access nếu service chỉ dành cho host. Trước khi đổi, phải rõ yêu cầu sản phẩm là **host-local** hay **remote-reachable**.

## 24. `host.docker.internal` và việc container truy cập host

Khi một container cần gọi dịch vụ trên **host Docker**, `localhost` của container **không phải** host. Một số nền tảng cung cấp hostname đặc biệt:
 
- Docker Desktop thường có `host.docker.internal` để container truy cập host qua networking backend của Desktop.
- Docker Engine Linux có thể sử dụng `--add-host host.docker.internal:host-gateway` hoặc Compose `extra_hosts` với `host-gateway` trong các phiên bản hỗ trợ, **khi kiến trúc/owner cho phép**.
- Host gateway IP của bridge có thể truy cập được từ container trong một số cấu hình, nhưng **không phải API/contract phổ quát** cho mọi platforms, rootless hay Docker Desktop.
- Nếu host service chỉ bind `127.0.0.1` trong host namespace, gọi qua gateway IP không nhất thiết tới listener; vẫn phải kiểm service host bind address.
 
**Không tự thêm `extra_hosts` production** để tránh sửa DNS vì nó có thể che service discovery sai và khóa địa chỉ host khi thay nền tảng.

## 25. Docker Desktop, rootless Docker và remote daemon

| Môi trường | Điểm phải nhớ khi so với Linux native |
| --- | --- |
| Docker Engine Linux rootful | Bridge/veth, host firewall, iptables/nftables thường trực tiếp trên host |
| Docker Desktop macOS/Windows | Docker daemon và bridge chạy trong Linux VM/backend; host OS ↔ VM có forwarding riêng |
| Rootless Docker Linux | User namespace/user-space networking có thể thay cách publish, đặc biệt port thấp/forwarding |
| Remote Docker context | `docker` CLI chạy ở laptop nhưng container/host port nằm trên máy daemon remote |
| WSL2 | Linux/Windows localhost port forwarding và firewall path phụ thuộc WSL/Docker version |
| Container trong Kubernetes Pod | Không dùng `docker -p` như NodePort/Service; nhiều CNI/Ingress/Service layers |

Khi chạy `docker inspect` bằng remote context, IP container là trong mạng **remote Docker host/VM**, không mặc định route từ laptop. **Không đưa container IP đó vào trình duyệt trên máy cá nhân** rồi kết luận Docker DNS lỗi nếu trình duyệt không thể định tuyến.

## 26. IPv6 và dual-stack: hai đường khác nhau

Một DNS name có thể có A và AAAA. Một container/app hoặc Docker daemon có thể không bật IPv6 trên network; host published port có thể chỉ hỗ trợ một IP family. Các lỗi phổ biến:

- `web` resolve ra IPv4 và IPv6 tùy cấu hình; app chọn IPv6 trước nhưng network không có route/ACL.
- App chỉ bind IPv4 `0.0.0.0:80`, nhưng client thử IPv6 `[::]:80` hoặc ngược lại.
- Host published `127.0.0.1:18080` không tự tương đương `[::1]:18080`.
- Dual-stack socket behavior `IPV6_V6ONLY` và daemon proxy khác nhau theo hệ điều hành/config.
- Docker network IPv6 DNS/route khác với host DNS/route.

```bash
# Ví dụ read-only trong container khi tool tồn tại:
docker exec client getent ahosts web
docker exec client cat /etc/resolv.conf

# Trên host, nhìn IPv4/IPv6 listeners:
ss -lnt
```

Không disable IPv6 toàn hệ thống để “sửa” một URL timeout theo đoán. Nếu application contract chỉ IPv4, ghi rõ. Nếu dual-stack là mục tiêu, kiểm riêng cả hai families trong cùng source/điều kiện và lưu actual peer.



## 27. DNS thành công nhưng vẫn tới nhầm container: alias trùng và IP cũ

Một tên `api` trả về IP chưa chắc là **đúng service instance**:

- Alias `api` được gán cho hai containers cùng network; DNS có thể trả nhiều addresses, kết quả phụ thuộc backend implementation/chọn IP.
- `/etc/hosts` bên client ghi `api=oldIP`, override Docker DNS.
- Reverse proxy/app cache IP cũ sau recreate/redeploy.
- Container join network vừa tạo nhưng client ở network khác cùng tên alias.
- Một ứng dụng dùng `localhost` do cấu hình environment thay vì service name.
- Client đang dùng DNS search domain/NSS khác dự kiến hoặc custom resolver.

**Bài thử:** so `getent hosts api` với actual `remote_ip` của app và `docker inspect api` network addresses trong cùng UTC window. Nếu tên trả một IP khác, hỏi **ai cấp mapping đó**, không mặc định embedded DNS sai. Sau khi thay alias/deployment được duyệt, cần hậu kiểm cả lookup mới và **kết nối cũ đang được pool giữ lại**.

## 28. Tên đúng nhưng port sai: ứng dụng nghe cổng khác với image metadata

Dockerfile có `EXPOSE 80` nhưng ứng dụng thực tế có thể chạy `APP_PORT=8080`. Hoặc Compose dùng `command` override, Spring Boot `server.port`/Node `PORT` đổi khi deploy.

```text
Inspect:
  ExposedPorts: 80/tcp
  PortBindings: 127.0.0.1:18080 → 80/tcp

Actual server logs:
  Started HTTP server at 0.0.0.0:8080

Client inside same network:
  http://api:8080/health → HTTP 200
  http://api:80/health   → Connection refused

Host:
  http://127.0.0.1:18080/health → Connection refused
```

**Kết luận:** host publish đang forward tới container port 80 nhưng listener ở 8080. Không thêm DNS alias để “chữa” port mismatch. Đổi `ports`/app config qua owner/deployment change và hậu kiểm security exposure; có thể cần update healthcheck, reverse proxy upstream target và docs.

## 29. Khi ứng dụng chỉ nghe loopback trong container

Ví dụ server log:

```text
2026-12-08T09:10:00Z server listening on 127.0.0.1:8080
```

Phép thử:
 
```text
Inside web container: http://127.0.0.1:8080 → HTTP 200
From peer:           http://172.20.0.5:8080   → TCP refused
Host publish:        127.0.0.1:18080→8080    → TCP refused
```

Điều này phù hợp **listener không mở trên container interface**, không phải IP subnet sai. Đọc `ss -lnt`/app config và network mode. Nếu được owner phê duyệt, app thường phải bind trên `0.0.0.0:8080` để nhận từ containers khác trong allowed network. Nhưng thay bind address **mở rộng phạm vi listener bên trong network**, cần kiểm Docker network isolation/ACL/TLS/auth trước.

**Ngoại lệ:** Một reverse proxy trong cùng container network namespace có thể nghe `0.0.0.0:80` rồi proxy vào app `127.0.0.1:8080`; khi đó app bind loopback là **thiết kế đúng**. Phải xác định thành phần nào đáng ra được publish.

## 30. HTTP Host header và HTTPS SNI: IP test thành công nhưng tên trả 404

Một reverse proxy có thể route theo `Host` hoặc TLS SNI:

```text
Client requests http://172.20.0.5:80/   with Host: default
  → default site, HTTP 200
Client requests http://web.internal.example:80/ with Host: web.internal.example
  → route not configured, HTTP 404
```

Đây **không nhất thiết là lỗi DNS**. Khi tên đã resolve và TCP/HTTP có response, chuyển sang kiểm HTTP routing/certificate:

```bash
# HTTP only, lab/approved endpoint. Host header override for controlled comparison:
curl --connect-timeout 2 --max-time 5 --retry 0 \
  -H 'Host: web.internal.example' \
  'http://172.20.0.5:80/health'
```

Với HTTPS, không dùng `curl -k` để ép IP certificate mismatch “thành công”. Để test một IP cụ thể mà **giữ hostname cho SNI và certificate validation**, có thể dùng `--resolve` (đúng phiên bản/tool) trong lab:

```bash
curl --resolve web.internal.example:443:172.20.0.5 \
  --connect-timeout 2 --max-time 5 --retry 0 \
  'https://web.internal.example/health'
```

Điều kiện: cert phải hợp lệ cho `web.internal.example` và CA được client tin, route/source được phép. `--resolve` chỉ override resolution của curl, **không sửa DNS toàn hệ thống**, không chứng minh app Java dùng cùng truststore/proxy. Với HTTP Host và TLS SNI khác nhau cần kiểm cả hai.

## 31. `docker exec` probe vs disposable diagnostic container

Tốt nhất chạy phép thử **trong network namespace và DNS context của caller thực**. Tuy nhiên container production có thể không có tools. Có những lựa chọn cần phân biệt:

| Phương pháp | Ưu điểm | Giới hạn/rủi ro |
| --- | --- | --- |
| `docker exec client getent hosts api` | Cùng container resolver/fs/process environment nếu tool có | Không đảm bảo app DNS cache giống NSS |
| `docker exec client curl ...` | Cùng netns/cgroup, thường gần app path | Image minimal thiếu curl, auth/proxy khác process |
| Disposable debug container vào **same Docker network** | Có công cụ sẵn, không sửa image app | Khác IP/MAC/iptables/app DNS cache; là **nguồn khác** |
| Debug container với `--network container:<id>` | Có thể chia sẻ netns/socket perspective | DNS file, env, process identity vẫn có thể khác, có security risk |
| Host probe | Xem host publish/NAT | Không đại diện container-to-container DNS |
| Remote source probe | Kiểm exposure thật | Không nên tạo traffic ngoài phạm vi approved |

Không chạy một `docker run --privileged ...` trên production để quan sát: privileged, `--net host` và mount Docker socket có rủi ro lớn. Dùng platform owner, pre-approved debug image/ephemeral environment trong lab; nếu không có quyền, ghi **NOT OBSERVED** và đề nghị owner cung cấp log/trace read-only.

## 32. Packet capture: phân biệt DNS query, TCP SYN và HTTP

Nếu công cụ resolver/app logs không đủ, capture có giới hạn có thể chỉ ra:

```mermaid
flowchart LR
  A["Client name lookup"] --> B{"DNS answer?"}
  B -->|No| C["NXDOMAIN/SERVFAIL/timeout<br/>DNS layer"]
  B -->|Yes| D["TCP SYN to resolved IP:port"]
  D --> E{"SYN-ACK?"}
  E -->|No| F["Routing/ACL/drop/refused<br/>Need both ends"]
  E -->|Yes| G["TLS handshake if HTTPS"]
  G --> H["HTTP request/response<br/>if TLS accepted"]
```

Bắt ở đúng interface/namespace và giới hạn thời gian, packet count, snaplen để bảo vệ dữ liệu:

```bash
# Chỉ dùng ở host/network namespace đã được owner duyệt.
sudo timeout -s INT 12s tcpdump -i eth0 -nn -s 160 -c 50 \
  'host 198.51.100.20 and tcp port 80'

# Bắt DNS riêng với bộ lọc đúng đường được phép:
sudo timeout -s INT 10s tcpdump -i eth0 -nn -s 160 -c 50 \
  '(udp port 53 or tcp port 53)'
```

**Cảnh báo quan trọng:** Docker embedded DNS `127.0.0.11` và container loopback traffic có thể không xuất hiện trên host `eth0`; một host capture `udp port 53` không thấy lookup **không chứng minh DNS query không xảy ra**. DNS có thể đi loopback namespace, runtime cache, local resolver hoặc DoH/DoT. Bắt metadata trên correct interface/namespace theo quyền. TLS 1.3 mã hóa Certificate/HTTP payload; capture không tự xác nhận truststore/app status.

### 32.1. SYN không thấy SYN-ACK nghĩa là gì?

Có nhiều khả năng: packet không được gửi, routing sai, ACL chặn chiều đi/về, backend không phản hồi, TCP listen backlog/conntrack, capture sai interface/filter, dropped packets ở collector. Cần two-point captures với timestamps/5-tuple hoặc firewall flow logs. `tcpdump ... dropped by kernel` là chỉ số **capture loss**, không tự chứng minh network loss.

## 33. Khoanh bằng mô hình “điểm cuối cùng đã xác minh”

Bảng dưới định nghĩa các phép thử theo thứ tự nhưng không bắt buộc chạy tất cả:

| Chặng | Bằng chứng PASS | Nếu FAIL thì điều tra gì? |
| --- | --- | --- |
| A. Source caller identity | Đúng client/netns/Pod/daemon | Sai nguồn test/remote context |
| B. Resolver | Tên trả endpoint IP phù hợp | Network shared/alias/hosts/resolver |
| C. Route/adjacency | Có route/neighbor theo đúng source | Bridge membership, PBR, VRF, IPv6 |
| D. TCP to containerIP:port | Connect completed | Listener bind/port, ACL/bridge |
| E. TLS | Host/SNI/cert verification completed | Trust/SAN/proxy/listener protocol |
| F. HTTP/gRPC | Expected contract result | Host/path/backend/auth/readiness |
| G. Host published mapping | HostIp:hostPort→containerPort đúng | Missing/wrong mapping, host conflict |
| H. Host local request | Host → published port OK | NAT/proxy/host firewall |
| I. Remote request | Remote → hostIP:hostPort OK khi được phép | Host bind, cloud ACL/route/edge proxy |
| J. Repetition/rollout | Same behavior after restart/recreate | DNS cache, dynamic IP/aliases, timing |

**Nơi đầu tiên khác kỳ vọng** là boundary ưu tiên. Ví dụ A–F PASS nhưng G sai port: sửa lớp publish, không chỉnh Docker DNS. Nếu B fail nhưng IP test D OK: sửa tên/network alias hoặc resolver, không mở thêm host port.

## 34. Quy trình chẩn đoán 12 bước áp dụng production có giới hạn

1. **Xác định symptom:** lỗi text, time UTC, caller identity, URL (ẩn token), port/protocol, nguồn/đích.
2. **Xác định kiến trúc:** Docker Engine/Desktop/rootless, remote daemon, network driver, Compose project, proxy/ingress.
3. **Lấy snapshot read-only:** `docker ps`, container/network inspect, service logs, health, exposed vs published ports.
4. **Chốt phép thử đối chứng** trên cùng caller: tên vs IP với cùng protocol/port, giữ Host/SNI khi cần.
5. **Kiểm resolver** `getent`/`/etc/hosts`/`resolv.conf`, network alias/membership và actual peer IP.
6. **Kiểm server listener** (đúng container port, bind address, process readiness) qua `ss`/logs/config.
7. **Kiểm container-to-container flow** trong cùng Docker network, phân biệt refusal vs timeout/HTTP errors.
8. **Kiểm host publish** qua `docker port`/`.NetworkSettings.Ports`, HostIP/hostPort/containerPort/protocol.
9. **Kiểm host→publish** từ đúng Docker host/daemon; Docker Desktop/remote context có forwarding khác.
10. **Nếu remote access cần thiết**, kiểm host firewall/ACL/route/port exposure từ approved source, không tự mở mọi interfaces.
11. **Ghép logs/packet/metrics** để tìm chặng đầu thất bại; đối chiếu proxy, TLS/Host, connection reuse và recreate timelines.
12. **Đề xuất thay đổi theo owner**, có expected outcome, negative security tests và rollback; hậu kiểm cả internal DNS/TCP và host publish theo scope.

Mỗi bước thất bại nên có **observation + hypothesis + falsifying test**. Không thể viết “Docker network lỗi” mà không nói lỗi lookup, TCP hay HTTP xảy ra ở bước nào.

## 35. Thử tên và IP là đối chứng, nhưng chưa tự chứng minh root cause

Nếu `curl http://172.20.0.5:80` thành công còn `curl http://web:80` fail, có ít nhất hai lớp khả dĩ:
 
- Không phân giải được `web` → DNS/service discovery issue.
- `web` phân giải sang **IP khác** (old endpoint/alias collision/hosts override) → lookup hoạt động nhưng answer wrong.
- `web` phân giải đúng IP nhưng client gửi **Host header `web`**, backend virtual host config khác → HTTP 404/421.
- HTTPS by IP vs by name có **SNI/SAN/trust verification khác**, nên one test bypass identity sẽ không tương đương.
- IP test chạy trong client container, name test chạy trên host hoặc laptop → **source network khác**, không phải một A/B test.
 
**Quy tắc:** để xác nhận DNS là chặng lỗi, chạy **cùng source**, **cùng scheme/port/path**, ghi `getent`/actual peer, giữ Host/SNI phù hợp và tắt retry tự động nếu phép thử cho phép. Không “đóng incident” chỉ dựa vào việc IP URL hoạt động.

## 36. Bảng chứng cứ: cái gì được chứng minh và chưa được chứng minh

| Bằng chứng | Kết luận có thể rút | Chưa chứng minh |
| --- | --- | --- |
| `docker ps` thấy `Up` | Process container chạy | Ứng dụng sẵn sàng và nghe đúng port |
| `docker port web` có `18080->80` | Publish mapping được cấu hình | Host/remote TCP request thành công |
| `getent hosts web` trả `172.20.0.5` | NSS resolver ở caller nhận IP | Java app cache dùng cùng IP |
| Peer `curl IP:80` trả 200 | TCP/HTTP endpoint ở IP ấy hoạt động | Docker DNS alias đúng |
| Host `curl 127.0.0.1:18080` trả 200 | Host-local publish flow hoạt động | Remote access được phép/khỏe |
| Remote `curl hostIP:18080` refused | Có active refusal ở path | Nguyên nhân là firewall hay listener |
| `ss` thấy `127.0.0.1:8080` trong container | Process chỉ bind loopback IPv4 | Peer container có thể gọi containerIP:8080 |
| Host firewall không log deny | Không quan sát deny trong logs có phạm vi | Mọi packet đã qua firewall |
| Container HTTP 404 | Có HTTP responder | Đúng backend/Host/path đã được chọn |
| TCP SYN tới bridge không thấy reply | Reply không quan sát ở điểm bắt | Backend không gửi reply, khi capture có gaps |

Để tránh kết luận quá mức, báo mức chắc chắn: **confirmed**, **strongly supported**, **suspected**, **unknown**. Một missing log entry không tự là “request chưa tới” nếu log sampling hoặc retention không đầy đủ.



## 37. Tình huống A — Hai containers không ở chung Docker network

**Triệu chứng:** Từ `client`, `curl http://172.20.0.5:80` hoạt động theo một đường định tuyến được cho phép, nhưng `curl http://web:80` báo không resolve được `web`. `docker inspect` cho thấy:

```text
client networks: integration_net
web networks:    app_net
web IP observed: 172.20.0.5 (on app_net)
client /etc/resolv.conf: nameserver 127.0.0.11
getent hosts web: no result
```

**Giả thuyết:** `web` không có alias trong **DNS scope của network mà client đang dùng**. Test IP thành công có thể do custom routing/bridge interconnection, nên không lấy nó làm bằng chứng hai containers chung Docker network.

**Phép kiểm:** đọc network IDs, aliases/endpoint members trong đúng daemon, kiểm source client netns và `getent hosts web`, so với network design. Hỏi owner liệu hai services **có được phép** share network không.

**Xử lý sau phê duyệt:** đưa client/server vào shared approved network, sửa Compose network attachments hoặc tạo DNS/service discovery hợp lệ; không tự `docker network connect` sản xuất vì có thể mở thêm đường ngang qua tenant boundary.

**Kết luận:** vấn đề **service discovery scope/network membership**, không phải host port publish.

## 38. Tình huống B — Legacy default `bridge` thiếu automatic name discovery

**Triệu chứng:** Hai containers chạy trên default Docker `bridge`, mỗi bên truy cập IP của nhau được, nhưng `http://db:5432` không giải tên. Một người thêm `-p 5432:5432` vào db, DNS vẫn fail.

```text
docker inspect:
  client NetworkMode: bridge
  db NetworkMode: bridge
  no shared user-defined network alias registration
client: getent hosts db → no record
client: TCP to db containerIP:5432 → connected
```

**Giả thuyết:** trên default bridge, **automatic name-to-IP discovery không tương đương user-defined bridge**. Host publishing không tự đăng ký container name vào internal DNS của default bridge.

**Phép kiểm:** `docker network inspect bridge` và app DB URL/port, xác nhận cơ chế legacy links/hosts có được dùng không; không suy từ name strings.

**Khắc phục đúng:** owner di chuyển vào user-defined bridge/Compose network hoặc DNS architecture phù hợp; kiểm lại authentication và database exposure. Không mở host DB port công khai chỉ để hai containers gọi nhau.

## 39. Tình huống C — Compose projects khác nhau có tên `api` giống nhau

**Triệu chứng:** Project `shop-a` có service `api`; project `worker-b` có service `client`. `client` không resolve `api` dù cả hai dùng cùng Docker host. Một container khác trong `shop-a` gọi `api` được.

```text
shop-a API network: shop-a_default
worker-b client network: worker-b_default
client /etc/resolv.conf: 127.0.0.11
client lookup api: NXDOMAIN / no record
```

**Giả thuyết:** Compose default network tách theo **project**, service name không phổ biến xuyên projects.

**Đối chứng:** cùng client chạy `getent hosts api`, đọc `NetworkSettings.Networks` của cả hai; test từ caller bên `shop-a` (nếu được phép) để xác định DNS scope.

**Khắc phục:** chủ sở hữu xác định có cần external shared network/service gateway không, áp quyền truy cập đúng. Đừng sửa `container_name` thành cùng tên hay attach mọi container vào network toàn cục.

## 40. Tình huống D — `/etc/hosts` override tên, trỏ IP cũ

**Triệu chứng:** Sau recreate API, Docker network IP mới là `172.20.0.9`. `client` vẫn gọi `api` ra `172.20.0.5` và timeout, trong khi `nslookup api` ra IP mới. Từ client, IP mới:8080 trả 200.

```text
client /etc/hosts:
  172.20.0.5 api

client getent hosts api:
  172.20.0.5

client nslookup api:
  172.20.0.9

docker inspect api:
  IPAddress=172.20.0.9
```

**Suy luận:** NSS ưu tiên `/etc/hosts` theo cấu hình, trong khi DNS query trả IP mới. **Không phải** Docker DNS cache nhất thiết hỏng; cần xác minh nguồn extra_hosts/static hosts override.

**Khắc phục:** owner loại mapping stale khỏi deployment hoặc cập nhật theo cách quản lý hợp lệ, tránh hardcode ephemeral container IP. **Đối chứng:** kiểm actual peer từ ứng dụng, bởi application có thể dùng JVM cache hoặc pool khác `getent`.

## 41. Tình huống E — Resolver nội bộ hoạt động, DNS external bị chặn

**Triệu chứng:** Trong user-defined network, `getent hosts web` trả đúng `172.20.0.5` và nội bộ HTTP 200. Nhưng API container không resolve được `auth.company.example` bên ngoài:

```text
/etc/resolv.conf: nameserver 127.0.0.11
lookup web: 172.20.0.5
lookup auth.company.example: timeout / SERVFAIL
host resolver: upstream DNS configured on enterprise interface
firewall flow log: DNS egress to approved resolver denied
```

**Giả thuyết:** Docker embedded DNS xử lý tên nội bộ, nhưng **forwarding upstream DNS** hoặc egress/resolver path thất bại. `127.0.0.11` xuất hiện không chứng minh upstream DNS được phép.

**Kiểm:** thực tế source namespace, DNS query rcode, upstream resolver selection, network route/firewall, DoH/custom app resolver và IPv4/IPv6. Không edit `/etc/resolv.conf` thủ công trong live container production vì Docker có thể tái tạo file và network/security boundary thay.

**Bàn giao:** network/DNS platform owner, không sửa `-p` hoặc đổi ngẫu nhiên `8.8.8.8` vi phạm enterprise DNS policy.

## 42. Tình huống F — App cache IP cũ mặc dù `getent` đã đúng

**Triệu chứng:** Sau deployment đổi container IP, `getent hosts api` trong client trả IP mới, nhưng Java service vẫn timeout đến địa chỉ cũ trong logs; restart test app lab làm lỗi biến mất.

**Bằng chứng giả lập:**

```text
09:00Z old api endpoint=172.20.0.5
09:10Z new api endpoint=172.20.0.9
09:11Z getent api=172.20.0.9
09:12Z client Java pooled socket peer=172.20.0.5
09:12Z request failure=connect timeout / closed pooled socket
```

**Giả thuyết:** **application DNS cache/connection pool** giữ endpoint cũ. `getent` và app có source/version/timing khác. Chưa chứng minh DNS trả sai ở 09:12.

**Kiểm:** client stack/JVM DNS TTL, connection pool age, actual peer IP per attempt, server drain/readiness/connection close semantics. Sửa cache/pool/dynamic discovery theo owner, không restart toàn production như phép thử thô; restart có thể che race mà không sửa root cause.

## 43. Tình huống G — App chỉ bind loopback trong container

**Triệu chứng:** Bên trong `web`, `curl localhost:8080/health` trả 200. Container `client` lookup `web` ra IP đúng, nhưng `curl web:8080` refused. Host publish `127.0.0.1:18080→8080` cũng refused.

```text
web ss -lnt:
  LISTEN 127.0.0.1:8080

web container IP:
  172.20.0.5

client getent hosts web:
  172.20.0.5
```

**Kết luận mạnh:** listener chỉ bind **loopback của web namespace**, không lắng nghe trên `eth0`. DNS đang hoạt động; publish forward tới containerIP không thể tự tới socket loopback.

**Hành động có kiểm soát:** nếu thiết kế yêu cầu peers truy cập trực tiếp, owner đổi bind thành interface phù hợp và kiểm network ACL/TLS/authz. Nếu có proxy trong cùng namespace lắng nghe port khác, publish đúng proxy listener thay vì mở app nội bộ.

## 44. Tình huống H — Publish nhầm container port

**Triệu chứng:** Client container `http://api:8080/health` trả 200; host `http://localhost:19090/health` refused. Inspect:

```text
docker port api:
  80/tcp -> 127.0.0.1:19090

api logs:
  HTTP listener started on 0.0.0.0:8080
api ss -lnt:
  LISTEN 0.0.0.0:8080
```

**Suy luận:** host 19090 đang forward về **container port 80 không có listener**, còn service thực ở 8080. Không sửa `/etc/resolv.conf` hay publish thêm host 8080 tùy ý.

**Phép xác minh:** test direct IP:8080 từ allowed peer, inspect exact `.NetworkSettings.Ports` và listener, ghi container version/config. Owner sửa mapping thành host 19090→container 8080 (nếu đúng design) qua change rollout, rồi hậu kiểm host-local, internal DNS và security exposure.



## 45. Tình huống I — Dockerfile `EXPOSE` nhưng không hề publish cổng host

**Triệu chứng:** Từ container `worker` cùng network, `http://api:80` trả HTTP 200. Host `curl 127.0.0.1:18080` refused. Người vận hành nhìn Dockerfile `EXPOSE 80` và nghĩ Docker phải tự mở 18080.

```text
docker inspect api:
  ExposedPorts: {"80/tcp": {}}
  NetworkSettings.Ports: {"80/tcp": null}

docker ps PORTS:
  80/tcp
  (no 127.0.0.1:18080->80/tcp mapping)
```

**Kết luận:** cổng trong Dockerfile là **metadata**, chưa có host port publishing. Internal container-to-container connectivity vẫn có thể bình thường.

**Xử lý:** trước tiên xác định **host access có thực sự là yêu cầu** hay không. Nếu API chỉ internal, không publish là **thiết kế an toàn**. Nếu host-local access cần thiết, owner dùng deployment-managed mapping theo scope ví dụ `127.0.0.1:18080:80`, không mở internet-facing port theo phản xạ.

## 46. Tình huống J — Host-local publish đúng, remote máy khác không vào

**Triệu chứng:** Host Docker `curl http://127.0.0.1:18080` trả 200, laptop `http://192.0.2.10:18080` timeout, trong khi app internal vẫn OK.

```text
docker port api:
  80/tcp -> 127.0.0.1:18080

Host-local:
  TCP connected, HTTP 200

Remote:
  TCP connect timeout to dockerHostLAN:18080
```

**Suy luận:** host bind **loopback-only**, không dành cho remote connections. Nếu Docker host từ xa, laptop `localhost` cũng là laptop, không phải server.

**Không tự đổi `127.0.0.1` thành `0.0.0.0`**: có thể lộ API nhạy cảm. Chủ sở hữu quyết định có cần public/enterprise ingress không; nếu có, thiết kế reverse proxy, TLS/auth, source CIDR/firewall/cloud ACL, rollback và chứng cứ từ approved remote source. Nếu chỉ host-local theo yêu cầu, remote timeout không phải bug.

## 47. Tình huống K — Host port collision, container chưa khởi động đúng

**Triệu chứng:** Compose deploy báo:

```text
Bind for 127.0.0.1:18080 failed:
  port is already allocated
```

Một process khác hoặc container cũ đã sử dụng TCP/18080 trên HostIP phù hợp. `docker ps` cho thấy `api` không `Up` hoặc không có mapping mong đợi.

**Suy luận:** Docker không cấp được host binding; không phải lỗi resolver `127.0.0.11`. `ss -lnt`/`docker ps` trên **host Docker thật** sẽ giúp xem owner của port theo quyền. IPv6 wildcard/IPv4 reuse rules có thể khiến port-conflict phức tạp; tránh chỉ nhìn một dòng.

**Xử lý:** owner giải quyết xung đột bằng cấu hình ports của stack hoặc làm sạch service lifecycle **sau khi xác minh quyền sở hữu**. Không kill/stop container khác theo đoán; không tự đổi sang port random rồi công bố external IP.

## 48. Tình huống L — Publish TCP trong khi client gửi UDP

**Triệu chứng:** DNS service trong container lắng nghe UDP/53; host mapping hiển thị `1053:53/tcp`. Một client ở host gửi DNS UDP tới host port 1053 và timeout, trong khi TCP test có thể connect.

```json
{
  "53/tcp": [
    { "HostIp": "127.0.0.1", "HostPort": "1053" }
  ],
  "53/udp": null
}
```

**Suy luận:** Publish **TCP** không tự mở **UDP**. DNS thường dùng UDP và có thể fallback TCP theo response/transport; QUIC và các ứng dụng UDP khác có yêu cầu riêng.

**Phép xác minh:** inspect protocol-specific bindings, listeners/packet captures riêng UDP/53 vs TCP/53, app config. Nếu owner xác nhận cần UDP from host, thiết kế mapping `.../udp` với ACL nguồn phù hợp; không mở cả TCP/UDP/53 public tuỳ tiện.

## 49. Tình huống M — Docker CLI ở laptop, daemon chạy trên server khác

**Triệu chứng:** `docker inspect web` trên laptop hiển thị container IP `172.20.0.5` và mapping `127.0.0.1:18080:80`. Laptop gọi `http://127.0.0.1:18080` thất bại, kỹ sư nghĩ Docker NAT hỏng.

```text
Docker CLI host: laptop
Docker context endpoint: remote-linux-daemon
Container IP: 172.20.0.5 (on remote Docker host)
Host published: 127.0.0.1:18080 (on remote Docker host)
```

**Suy luận:** Host loopback của mapping thuộc **remote Docker server**, không phải laptop. Container IP của remote bridge cũng không nhất thiết có route từ laptop.

**Phép kiểm:** `docker context ls`/daemon endpoint redacted, đăng nhập host Docker theo quyền để chạy host-local probe, hoặc dùng approved tunnel/reverse proxy path có auth. Không thay HostIp thành public chỉ để browser trên laptop truy cập trong khi scope host-local là chủ đích. Docker Desktop/WSL2 có lớp VM forwarding riêng cần xác minh bằng platform docs/runbook phù hợp version.

## 50. Tình huống N — IP trả 200, tên trả HTTP 404 do virtual host

**Triệu chứng:** Trong `client`, `curl http://172.20.0.5:80/` trả default welcome 200. `getent hosts web.internal.example` trả cùng IP, nhưng `curl http://web.internal.example/` trả 404.

```text
Client resolved IP (both requests): 172.20.0.5
TCP established: yes
HTTP Host for IP URL: 172.20.0.5
HTTP Host for DNS URL: web.internal.example
Reverse proxy vhost table: no route for web.internal.example
```

**Suy luận:** DNS và TCP **đều hoạt động**; lỗi ở **HTTP Host-based routing**. Nếu HTTPS, SNI/cert SAN còn thêm lớp; IP URL có thể cần cách test khác để không bypass verification.

**Phép kiểm:** HTTP access log, route/vhost config, Host header; với TLS, kiểm correct URL hostname, SNI và leaf SAN/trust chain. Hành động là owner sửa virtual-host route hoặc tên endpoint contract, không chỉnh Docker embedded DNS/host publish bừa bãi.

## 51. Tình huống O — IPv4 thành công, IPv6 và published HostIp khác

**Triệu chứng:** Từ host, `curl -4 http://localhost:18080` thành công, `curl -6 http://localhost:18080` refused. Từ container client, tên `web` resolve/đi theo IPv4 và hoạt động; app khác ưu tiên IPv6 rồi chậm/fail.

```text
Published binding:
  HostIp=127.0.0.1, HostPort=18080
  no confirmed ::1 binding

App inside container:
  LISTEN 0.0.0.0:80
  no observed [::]:80 listener

Client dual-stack:
  retries/fallback may occur
```

**Suy luận:** IPv4/IPv6 không đồng nhất. `localhost` có thể resolve cả `127.0.0.1` và `::1`, client/address family selection khác. Không suy IPv6 thất bại là Docker DNS hỏng nếu target không được cấu hình IPv6 theo contract.

**Phép kiểm:** resolved A/AAAA, HostIp bindings, listener family và route/ACL cho từng family, same-source `curl -4`/`-6` trong môi trường được phép. Nếu dual-stack là yêu cầu, owner bổ sung IPv6 publishing/listening theo baseline bảo mật; không bật `::` global tùy tiện.

## 52. Tình huống P — Published port có nhưng firewall/return path chặn từ remote source

**Triệu chứng:** Service trên host Docker bind `0.0.0.0:18443→443/tcp` theo change đã phê duyệt; host-local HTTPS với đúng hostname/SNI OK, remote client tại allowed site timeout:

```text
Host-local:
  HostIP 127.0.0.1:18443 → TLS verified, HTTP 200

Remote site-A:
  DNS resolves docker-host.internal.example → 192.0.2.10
  SYN sent to 192.0.2.10:18443
  client has no SYN-ACK
Host ingress capture:
  SYN observed
Host forwarded/container-side capture:
  no matching SYN observed during bounded window
Firewall flow log:
  one matching policy drop on ingress/forwarding path
```

**Suy luận:** có bằng chứng packet tới host nhưng không tới container ở capture window, hướng ưu tiên là **host forwarding/firewall/security group/NAT policy**. Tuy vậy phải kiểm interface/filter/capture drops và NAT tuple transformation; absence alone chưa là proof. Cũng cần kiểm return route/conntrack nếu SYN đã tới container nhưng SYN-ACK bị mất.

**Hành động:** owner firewall/network xem rule ID, matching flow tuple/epoch và điều chỉnh **đúng CIDR/port/path** theo approval nếu remote access được phép; không xóa Docker chains, disable firewall hoặc thêm wildcard accept-all.

### 52.1. Tóm tắt 16 tình huống A–P

| Ca | Triệu chứng | Điểm khoanh chính |
| --- | --- | --- |
| A | IP OK, tên fail vì khác networks | Docker DNS scope/network membership |
| B | Default bridge IP OK, tên fail | User-defined service discovery thiếu |
| C | Compose khác projects | DNS scope project isolation |
| D | `getent` sai, `nslookup` đúng | Stale `/etc/hosts`/NSS override |
| E | Docker service name OK, external DNS fail | Embedded DNS upstream/egress |
| F | App dùng IP cũ sau recreate | App DNS cache/connection pooling |
| G | Container localhost OK, peer refused | Listener chỉ bind loopback |
| H | Internal :8080 OK, host publish refused | Wrong containerPort mapping |
| I | `EXPOSE` có nhưng không publish | Missing host port mapping / intended isolation |
| J | Host-local OK, remote fail | HostIp loopback-only / security design |
| K | `port is already allocated` | Host port collision |
| L | UDP client fail qua TCP mapping | Transport-specific publish |
| M | Docker daemon ở remote host | Host/daemon namespace confusion |
| N | IP 200, tên 404 | HTTP Host/SNI virtual-host routing |
| O | IPv4 OK, IPv6 fail | Family-specific bind/publish/route |
| P | Host-local OK, remote SYN drop | Host ingress/forward firewall/return path |

**Mẫu chung:** Chỉ khi chứng minh **tên không được giải hoặc giải sai** ở đúng caller mới ưu tiên DNS. Chỉ khi container listener và internal route khỏe nhưng **host mapping hoặc external path** không đáp ứng mục tiêu mới ưu tiên port publishing/NAT. Những trường hợp còn lại cần nhìn TCP/TLS/HTTP hoặc resource/readiness chứ không “đổi cả DNS lẫn firewall”.



## 53. Lab tổng hợp: container dùng IP được nhưng sai DNS hoặc publish

### 53.1. Mục tiêu, phạm vi và điều kiện an toàn

**Mọi bước dưới đây chỉ được thực hành trên Docker Engine/Compose LAB của chính người học hoặc môi trường được chủ sở hữu chỉ định.** Không áp dụng các thao tác `docker compose up`, `network connect`, publish port, restart/recreate hay sửa app bind vào production chỉ để tái hiện lỗi.

Mục tiêu của lab:
 
1. Phân biệt **DNS name resolution**, **container TCP listener**, **Docker publish** và **remote reachability** bằng các phép thử độc lập.
2. Ghi run ID, caller namespace, network ID, source/destination IP, URL Host/SNI và UTC timestamps.
3. Chứng minh chính xác ý nghĩa của `web:80` từ container và `127.0.0.1:18080` từ host.
4. Đọc `docker inspect`/`docker port`, phân biệt EXPOSE, internal port và host mapped port.
5. Giải bốn bộ dữ liệu lỗi khác nhau không bằng restart theo đoán.
6. Đề xuất một thay đổi nhỏ nhất đủ xử lý nguyên nhân, kèm **security negative checks** và cleanup.

### 53.2. Topology lab

```mermaid
flowchart LR
    C["client<br/>busybox<br/>app_net"] -->|"web:80<br/>embedded DNS"| W["web<br/>nginx port 80<br/>app_net"]
    H["Docker host<br/>127.0.0.1:18080"] -->|"published TCP/80"| W
    R["Remote machine<br/>not authorized by default"] -. "should not access loopback-only publish" .-> H
```

Chọn **tên project lab riêng** để không trùng containers/network thật. Để tránh đặt cấu hình global, compose dùng network do project quản lý và publish chỉ loopback. Nginx web mẫu có HTTP plaintext, không là phương án triển khai ứng dụng nhạy cảm public.

### 53.3. Compose YAML ví dụ

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
    networks:
      - app_net

  client:
    image: busybox:stable
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - app_net

networks:
  app_net:
    driver: bridge
```

Nếu image tag, proxy, Docker Compose version hoặc port 18080 xung đột, **dừng và hỏi lab owner**, không tự dừng process khác. Không tạo volume persistent hoặc bind Docker socket cho lab này.

### 53.4. Baseline khởi chạy trong lab cô lập

Các lệnh sau là **mẫu để người học chủ động thực hiện trong lab đã được cấp phép**, không phải công việc worker đang chạy:

```bash
# Trong thư mục lab chỉ chứa compose.yaml ở trên, không phải production stack.
docker compose -p netdiag-lab config
docker compose -p netdiag-lab up -d
docker compose -p netdiag-lab ps

# Chỉ một vài phép đọc để xác minh, không tạo traffic volume lớn.
docker compose -p netdiag-lab exec client nslookup web
docker compose -p netdiag-lab exec client wget -qO- http://web:80/

# Trên chính Docker host khi publish localhost IPv4:
curl --connect-timeout 2 --max-time 5 --retry 0 \
  -sS -o /dev/null -w 'http=%{http_code} remote=%{remote_ip}\n' \
  http://127.0.0.1:18080/
```

**Kết quả mong đợi** trong Engine Linux/Compose có networking mặc định bình thường: tên `web` resolve từ `client`, request tới `web:80` trả trang Nginx, host GET tới 127.0.0.1:18080 HTTP 200. Không yêu cầu người học truy cập từ bên ngoài; với HostIP loopback, remote reachability **không phải điều kiện cần PASS**.

### 53.5. Snapshot kiểm chứng network và mapping

```bash
# Container names sinh theo project có thể khác, lấy ID qua Compose.
docker compose -p netdiag-lab ps -q web
docker compose -p netdiag-lab ps -q client

# Ví dụ minh họa: thay <ID> bằng ID thực trong lab.
docker inspect <web-container-id> --format '{{json .NetworkSettings.Networks}}'
docker inspect <client-container-id> --format '{{json .NetworkSettings.Networks}}'
docker inspect <web-container-id> --format '{{json .NetworkSettings.Ports}}'
docker port <web-container-id>
```

Các IP/aliases cần lấy từ **giá trị thực**, không hardcode `172.20.0.5` để chứng minh. Nếu Docker Desktop dùng VM, host `127.0.0.1` test từ máy OS đang chạy Desktop thông qua port forwarding; cần ghi Docker version và platform nếu không giống Engine Linux.

### 53.6. Bảng kết quả chuẩn: không trộn nguồn và đích

| Phép thử | Source | Name/URL | Bước được kiểm | Kỳ vọng |
| --- | --- | --- | --- | --- |
| T1 | `client` container | `getent/nslookup web` | Service discovery trong app_net | IP/answer có thể sử dụng |
| T2 | `client` container | `http://web:80/` | DNS + container TCP/HTTP | HTTP 200 |
| T3 | `client` container | `http://web:18080/` | Sai port internal cố ý | Thường refused |
| T4 | Docker host | `http://127.0.0.1:18080/` | Host publish mapping | HTTP 200 |
| T5 | Docker host | `http://web:80/` | Host resolver ngoài Docker DNS | Có thể name lookup fail |
| T6 | Remote machine | `hostLAN:18080` | Remote access | **Không phải expected** cho loopback-only |
| T7 | Docker host | `docker port web` | HostIP/HostPort/ContainerPort | `127.0.0.1:18080→80/tcp` |
| T8 | `client` | `/etc/resolv.conf` | Embedded DNS config | Có thể thấy `127.0.0.11` |

Không gọi T3, T5 hoặc T6 là “Docker hỏng”: chúng **kiểm tra âm tính** có dự đoán theo thiết kế. Ghi actual errors theo đúng version/network architecture.

### 53.7. Dataset A — DNS sai scope, IP đôi khi vẫn truy cập được

```text
RUN=LAB-A
client NetworkID: 2b...a / network=client_net
web NetworkID:    7f...9 / network=web_net
client getent hosts web: no result
client curl http://172.20.0.5:80/: HTTP 200 via approved inter-network route
host docker port web: 80/tcp -> 127.0.0.1:18080
host curl localhost:18080: HTTP 200
```

**Câu hỏi:** cổng publish đang hoạt động có phủ định lỗi DNS không? **Đáp án:** không. Host publish có thể khỏe, container resolver không biết alias `web` vì network scope khác. Tại sao IP vẫn được? Dữ kiện giả lập có route/ACL cho direct IP. Hãy kiểm shared network IDs, service alias và caller context, không dùng `-p` để “sửa” container name.

**Kết luận:** lỗi chính ở **service discovery scope**, mức chắc chắn cao khi effective network membership/alias đã được xác minh.

### 53.8. Dataset B — DNS đúng, listener chỉ ở loopback

```text
RUN=LAB-B
client getent hosts web: 172.20.0.5
web IP: 172.20.0.5
web ss -lnt: LISTEN 127.0.0.1:8080
web curl 127.0.0.1:8080: HTTP 200
client curl web:8080: Connection refused
host port: 18080 -> container 8080/tcp
host curl localhost:18080: Connection refused
```

**Đáp án:** Docker DNS đã trả đúng IP. Server chỉ bind loopback riêng của web namespace; host publish không tự tới listener loopback. Nếu app không có internal reverse proxy, owner cân nhắc bind interface thích hợp, đồng thời giữ isolation/TLS/auth. Nếu web dự kiến có proxy khác fronting port 80, host publish phải trỏ đúng proxy service; **chưa đủ** cơ sở để yêu cầu toàn ứng dụng bind 0.0.0.0 trong mọi thiết kế.

### 53.9. Dataset C — Publish sai target container port

```text
RUN=LAB-C
client getent hosts api: 172.20.0.9
client curl api:8080/health: HTTP 200
api ss -lnt: LISTEN 0.0.0.0:8080
docker port api: 80/tcp -> 127.0.0.1:19090
host curl localhost:19090/health: Connection refused
api image metadata: EXPOSE 80
```

**Đáp án:** app nghe 8080 nhưng mapping publish forward về 80; `EXPOSE 80` là metadata cũ/không phản ánh runtime listener. **Lỗi cấu hình published containerPort**, không phải DNS. Phải đối chiếu startup logs và app config thay vì sửa HostPort thành 8080 theo cảm tính. Owner sửa mapping 19090→8080 qua change, rồi kiểm internal `api:8080`, host `localhost:19090` và negative remote exposure.

### 53.10. Dataset D — Host-local tốt, remote không được phép

```text
RUN=LAB-D
docker port web: 80/tcp -> 127.0.0.1:18080
host curl 127.0.0.1:18080: HTTP 200
laptop curl 127.0.0.1:18080: Connection refused (laptop itself)
laptop curl docker-host-LAN:18080: timeout
Policy: web test endpoint is host-local only
```

**Đáp án:** không có incident nếu policy chủ đích host-local. Remote laptop `localhost` là laptop, HostIP publish không phải LAN. **Không đổi wildcard bind/disable firewall** chỉ để làm T6 xanh. Nếu business yêu cầu remote, cần kiến trúc ingress/TLS/authz/approved CIDRs mới; đó là một change có scope khác.

### 53.11. Dataset E — DNS/TCP khỏe nhưng HTTP Host không đúng

```text
RUN=LAB-E
getent hosts web.internal.example: 172.20.0.5
curl http://172.20.0.5:80/: HTTP 200 (default vhost)
curl http://web.internal.example:80/: HTTP 404
both remote_ip: 172.20.0.5
both TCP connections: established
reverse proxy log: no route for Host web.internal.example
```

**Đáp án:** **không sửa Docker DNS hoặc publish**. Cả hai URLs tới cùng IP và port; khác HTTP `Host`, vì vậy vhost/router policy không có route. Owner application gateway điều chỉnh host mapping theo service contract. Nếu dùng HTTPS, thêm TLS SNI/SAN/trust checks; không bypass TLS bằng `-k`.

### 53.12. Worksheet người học phải nộp

```text
RUN_ID / UTC window / Docker version / platform:
Docker daemon host and CLI location/context:
Client container ID, image revision, network namespace:
Server container ID, image revision, effective networks:
Expected service DNS name/alias, actual NSS and DNS answers:
Source network IP/family, actual peer IP and listener:
URL scheme, Host, SNI (if TLS), expected application path:
Dockerfile EXPOSE vs actual application listener port:
Server bind address (127.0.0.1 / 0.0.0.0 / :: / specific IP):
Publish mapping HostIp:HostPort:ContainerPort/protocol:
Client to IP test: exact command/result/time:
Client to name test: exact command/result/time:
Host-local published port test result:
Remote test required by policy? If yes, approved source/path:
DNS vs TCP vs TLS vs HTTP last known successful stage:
Evidence: docker inspect/port/logs/ss/packet counters:
Observations vs hypotheses vs unknowns:
Smallest proposed change, owner, security impact and rollback:
Post-change positive and negative validations:
Cleanup/retention of test artifacts:
```

### 53.13. Kết thúc lab và cleanup an toàn

Chỉ xóa những resources **được chính lab tạo** và xác nhận Compose project `netdiag-lab` đang trỏ đúng Docker daemon/context:

```bash
# Lab only: verify context/project and target resources first.
docker context ls
docker compose -p netdiag-lab ps

# Chỉ dừng project lab do mình tạo.
docker compose -p netdiag-lab down
```

**Không thêm `-v`** nếu chưa được yêu cầu vì có thể xóa volumes dữ liệu; không dùng `docker system prune` hoặc `docker network prune` để “dọn nhanh” vì ảnh hưởng workloads khác. Dừng container lab cũng có thể làm mất logs/traces, nên lưu evidence đã được phép trước khi cleanup.

### 53.14. Tiêu chí PASS của bài thực hành

Một bài nộp đạt khi:
 
1. Phân biệt đúng **service name trong container** và **published host port**.
2. Có source, network ID, actual IP/port và actual response/error cho mỗi thử nghiệm.
3. Không gọi `127.0.0.11` là external DNS, không coi `EXPOSE` là publish.
4. Chứng minh được listener bind ở đúng namespace, đúng containerPort và protocol.
5. Khi IP tốt nhưng tên fail, kiểm lookup/aliases/Host/SNI trước khi sửa NAT.
6. Khi nội mạng tốt nhưng host-local fail, kiểm mapping/HostIP/daemon và listener trước khi sửa DNS.
7. Khi remote fail nhưng host-only là policy, nhận diện expected negative outcome.
8. Nêu rõ bằng chứng còn thiếu và chủ sở hữu, không restart/recreate “để thử”.
9. Không mở wildcard port, không tắt firewall hoặc TLS verification ngoài phê duyệt.
10. Hậu kiểm được cả DNS nội bộ, host publish đúng scope, HTTP application outcome và sự không lộ cổng ngoài chủ đích.



## 54. Bài tập tự kiểm tra có đáp án

### Bài 1 — Container A gọi IP của B được nhưng tên B không resolve, cần sửa ngay `-p`?

**Đáp án:** không. `-p` publish container port lên host, không tự đăng ký DNS service name giữa containers. Kiểm nguồn A, user-defined network chung, aliases, `/etc/hosts`, actual lookup và app cache.

### Bài 2 — Tại sao `localhost` trong container không phải Docker host?

**Đáp án:** mỗi container bridge thông thường có network namespace và loopback riêng. `127.0.0.1`/`::1` trỏ về chính namespace của caller. `--network host` là ngoại lệ platform-dependent.

### Bài 3 — `0.0.0.0:8080` trong `ss` của container nghĩa là gì?

**Đáp án:** listener bind trên mọi IPv4 local interfaces **bên trong container namespace**, không tự công khai TCP/8080 trên Docker host hay Internet. Còn cần network reachability/publish/security policy.

### Bài 4 — App nghe `127.0.0.1:8080`, peer gọi containerIP:8080 bị refused

**Đáp án:** có thể listener chỉ bind loopback; kiểm server `ss`/logs và network architecture. Chỉ đổi bind nếu peers được phép truy cập, không bỏ qua ACL/TLS/auth.

### Bài 5 — Dockerfile `EXPOSE 80` có tạo host port?

**Đáp án:** không. `EXPOSE` là metadata/documentation; muốn host publishing dùng `-p`/Compose `ports` hoặc `-P` khi exposed ports đã khai báo.

### Bài 6 — `-P` làm gì?

**Đáp án:** yêu cầu publish các exposed container ports lên host ports Docker tự cấp theo cấu hình. Cần `docker port` để biết actual HostPort; không suy bằng container port.

### Bài 7 — Ý nghĩa `-p 127.0.0.1:18080:80/tcp`?

**Đáp án:** Docker host IPv4 loopback TCP/18080 forward tới TCP/80 trong container. Container client cùng network thường gọi `web:80`, không `web:18080`.

### Bài 8 — Một container trong Compose gọi service `api` bằng host port có đúng không?

**Đáp án:** thường sai. Các services chung Compose network gọi `api:<containerPort>`; host port dành cho host/remote theo HostIP publish.

### Bài 9 — Host không resolve được tên service `api` nhưng peer container resolve được

**Đáp án:** có thể hoàn toàn đúng theo DNS scope. Docker embedded DNS dành cho containers trong networks phù hợp; host resolver không tự biết Compose service names.

### Bài 10 — `127.0.0.11` là DNS server public?

**Đáp án:** không. Nó thường là embedded resolver của Docker trong user-defined network container; external queries có thể được forward tới DNS upstream theo config. Không dùng ping `127.0.0.11` làm availability proof.

### Bài 11 — Default `bridge` có automatic service-name DNS như user-defined bridge?

**Đáp án:** không nên giả như vậy; user-defined bridge hỗ trợ Docker embedded DNS/container names/aliases. Default bridge legacy discovery có khác biệt; kiểm driver và config thực.

### Bài 12 — Hai Compose projects có service names giống nhau, cùng Docker host

**Đáp án:** mặc định các project networks tách biệt. Tên service của project A không tự hiện trong DNS scope project B. Kiểm network IDs/attachments, thiết kế shared network nếu chủ sở hữu cho phép.

### Bài 13 — `docker network inspect` cho thấy client và server khác networks

**Đáp án:** ưu tiên service discovery/network membership. IP route có thể vẫn tồn tại bằng custom rules, nhưng automatic DNS alias theo network khác không tự áp.

### Bài 14 — `getent hosts api` ra IP cũ, `nslookup api` ra IP mới

**Đáp án:** kiểm `/etc/hosts`, NSS order, extra_hosts và app cache. `getent` và `nslookup` không đo cùng resolver path; không khẳng định Docker embedded DNS đã trả IP cũ.

### Bài 15 — `getent` đúng IP mới, Java vẫn gửi request tới IP cũ

**Đáp án:** có thể Java DNS cache, connection pool/keepalive hoặc app-level address registry. Ghi actual connection peer, JVM/client config và timestamps; không flush DNS production tùy tiện.

### Bài 16 — Container tên `api` có nhiều replicas/IPs

**Đáp án:** IP có thể thay khi recreate/scale; kiểm service discovery/aliases/endpoint selection và app retries. Không hardcode một container IP lâu dài hoặc suy chỉ một IP đại diện mọi replicas.

### Bài 17 — `docker ps` báo `Up`, có chứng minh HTTP đã sẵn sàng?

**Đáp án:** không. Process đang chạy khác listener/health/readiness. Kiểm `docker inspect .State.Health` nếu có, logs và thực tế TCP/HTTP contract.

### Bài 18 — `docker port api` hiện `80/tcp→127.0.0.1:19090`, app nghe 8080

**Đáp án:** mapping target container port sai. DNS của `api` có thể hoàn toàn khỏe; owner sửa mapping về port app thực sự nghe, kiểm security/exposure.

### Bài 19 — `docker inspect Ports` có `"80/tcp": null`

**Đáp án:** không có HostPort mapping cho 80/tcp trong object này. Có thể image exposed port nhưng chưa publish; không tự kết luận process không nghe port 80.

### Bài 20 — Container internal HTTP 200, host `localhost:18080` refused

**Đáp án:** kiểm HostIP/hostPort/containerPort/protocol, Docker daemon host, container listener bind, publish state, port conflicts và host firewall/NAT. Đừng chuyển ngay sang sửa DNS.

### Bài 21 — Host `localhost:18080` OK, laptop `localhost:18080` fail

**Đáp án:** mỗi host có loopback riêng; laptop đang gọi chính laptop. Muốn remote access hợp lệ cần host LAN/DNS và ingress design có approval, không mặc định mở wildcard port.

### Bài 22 — `127.0.0.1:18080` publish có bảo đảm remote không vào tuyệt đối?

**Đáp án:** host-loopback bind chủ yếu hướng tới host-local; nhưng cần kiểm Docker/daemon version và firewall, có những caveat lịch sử. Không coi nó là biện pháp kiểm soát duy nhất cho service nhạy cảm.

### Bài 23 — Host port 18080 đã bị process khác chiếm

**Đáp án:** Docker có thể fail bind `port is already allocated`. Kiểm host `ss` và containers đang publish; owner giải xung đột, không kill người khác hoặc mở một port public bất kỳ.

### Bài 24 — Publish TCP/53 nhưng client gửi DNS UDP

**Đáp án:** TCP publish không mở UDP. Inspect `53/tcp` và `53/udp` riêng; triển khai protocol mappings đúng nếu đã được duyệt.

### Bài 25 — HTTP URL gửi tới HTTPS listener trả lỗi protocol

**Đáp án:** kiểm URL scheme và listener TLS/plaintext; TCP connect OK không có nghĩa HTTP/TLS protocol match. Không tắt cert validation để ép thành công.

### Bài 26 — IP URL HTTP 200 nhưng DNS URL 404, cùng peer IP

**Đáp án:** có thể HTTP Host-based route/vhost khác. DNS và TCP có thể tốt; kiểm Host header, virtual host config và HTTP logs.

### Bài 27 — HTTPS gọi bằng IP fail certificate nhưng hostname thành công

**Đáp án:** certificate SAN/SNI/hostname verification yêu cầu tên đúng; không suy DNS hỏng hoặc tắt `-k` để workaround. Dùng đúng hostname hoặc controlled `curl --resolve` giữ SNI/verification trong lab.

### Bài 28 — `curl --resolve name:443:IP` dùng để làm gì?

**Đáp án:** override address resolution cho riêng curl nhưng giữ URL hostname để TLS SNI và hostname validation phù hợp. Không thay DNS thật hay app Java cache; cần CA chain hợp lệ.

### Bài 29 — Docker Desktop có thể gọi container bridge IP trực tiếp từ host OS không?

**Đáp án:** không nên giả. Bridge nằm trong Linux VM/backend, port forwarding riêng; kiểm Docker Desktop/version. Host→published port thường là API sử dụng, không mặc định host OS route vào container subnet.

### Bài 30 — Docker CLI ở laptop điều khiển daemon remote, `localhost` là đâu?

**Đáp án:** với `docker -p 127.0.0.1:18080:80`, host-local binding thuộc **remote daemon host**, không phải laptop chạy CLI. Dùng đúng Docker context/host khi test.

### Bài 31 — Container gọi `host.docker.internal` mà Linux Engine không resolve

**Đáp án:** đây không phải tên phổ quát mặc định mọi engine. Docker Desktop thường hỗ trợ; Linux Engine có thể dùng host-gateway mapping với phiên bản hỗ trợ và phê duyệt. Kiểm host service bind/route/policy.

### Bài 32 — IPv4 `curl -4` OK, IPv6 `curl -6` refused

**Đáp án:** kiểm IPv6 contract, AAAA, listeners `[::]`, HostIP publish `::1`/`127.0.0.1`, route/ACL và dual-stack behavior. Không tắt IPv6 toàn production theo đoán.

### Bài 33 — Vì sao `ss -lnt` trong host không luôn cho đủ bằng chứng publish?

**Đáp án:** Docker publish có thể được thực hiện bởi NAT/forwarding rules, userland proxy hoặc Desktop/VM backend; thiếu process lắng nghe ở host theo `ss` không tự chứng minh không publish. Đọc inspect/`docker port` và thực tế TCP test.

### Bài 34 — Không thấy DNS query ở host `eth0`

**Đáp án:** Docker embedded DNS có thể dùng container loopback `127.0.0.11`, cache hoặc interface khác. Kiểm đúng netns/capture point và DNS/tool semantics trước khi nói DNS không được gửi.

### Bài 35 — TCP SYN có ở host nhưng không thấy ở container

**Đáp án:** có thể host firewall/NAT/forwarding, sai capture point/filter, DNAT tuple khác hoặc collector drops. Ghép two-point captures/flow logs và kiểm counter epoch, không flush firewall.

### Bài 36 — `tcpdump dropped by kernel` tăng thì WAN mất packet?

**Đáp án:** không chắc. Nó thường phản ánh loss của capture subsystem. Giảm scope/overhead và kiểm packet evidence độc lập ở hai đầu.

### Bài 37 — `docker exec web curl localhost:8080` OK, peer refused

**Đáp án:** xác định web bind loopback, port/proxy sidecar và namespace. Không suy peer DNS sai nếu peer đã resolve đúng IP và TCP RST.

### Bài 38 — Khi nào nên đưa service ra remote host?

**Đáp án:** chỉ khi có yêu cầu sản phẩm/chính sách rõ, ingress TLS/auth/source controls, security review, published HostIP, firewall/route và rollback. Nếu host-only đúng thiết kế, remote failure là expected.

### Bài 39 — Sau sửa port mapping, một host HTTP 200 đủ chưa?

**Đáp án:** chưa. Kiểm internal service-name DNS/port, selected backend, HTTPS/mTLS/Host, IPv4/IPv6 theo yêu cầu, remote exposure không vượt scope, app logs và connection behavior sau recreate.

### Bài 40 — Viết kết luận khi chưa được quyền đọc firewall rules

**Đáp án:** “Đã xác minh DNS→TCP trong network và host-local published mapping; remote SYN đến host nhưng chưa thấy forward tới container ở capture có giới hạn. Chưa xác nhận rule cụ thể vì thiếu quyền. Đề nghị network/security owner cung cấp matching flow logs/rule counters theo 5-tuple/time; không tự vô hiệu firewall.” Nêu giới hạn thay vì khẳng định nguyên nhân tuyệt đối.



## 55. Câu hỏi thường gặp trong vận hành container networking

### 55.1. Tôi nên bắt đầu từ `docker network inspect` hay `docker port`?

Phụ thuộc **symptom**. Khi container gọi `web` bằng tên không resolve, ưu tiên **caller DNS context/network membership/aliases**. Khi internal container IP/port hoạt động nhưng host-local port fail, ưu tiên `docker port`, actual server listener và host/daemon path. Đừng bắt đầu từ rule changes chỉ vì thấy chữ “network”.

### 55.2. Vì sao IP truy cập được nhưng tên sai?

Có thể caller không chung user-defined Docker network, alias không đăng ký, dùng default bridge, Compose projects cô lập, `/etc/hosts` stale, external DNS forwarding fail hoặc app cache/connection pool giữ IP cũ. Ngoài ra tên có thể resolve **đúng IP** nhưng tạo HTTP Host/SNI khác nên application response sai.

### 55.3. Thấy `127.0.0.11` là Docker DNS khỏe chưa?

Chưa. Nó thường là embedded DNS resolver address trong container, không chứng minh forwarder/upstream DNS làm việc hoặc tất cả aliases tồn tại. Cần actual query results/timeouts và network scope; nếu app dùng cached address thì còn phải xem actual peer.

### 55.4. Tại sao `docker run -p 8080:80` vẫn không nhận HTTP?

Có thể app không nghe port 80, chỉ bind 127.0.0.1 trong container, image/config override port, application chưa ready, host port conflict, host forwarding/firewall, Docker Desktop forwarding, hoặc HTTP/TLS scheme sai. Publish không tự bật process listener.

### 55.5. Có cần publish host port cho microservices gọi nhau?

Thông thường **không** nếu hai services chung Docker network và dùng đúng container port, discovery/network policy. Host port publish là cách **host hoặc remote** vào container, không phải điều kiện service-to-service. Mở thêm port có thể tăng attack surface.

### 55.6. Có nên đổi `0.0.0.0` để khắc phục ngay?

Chưa. Phải biết `0.0.0.0` là **host binding** hay **app binding trong container**. App bind any IPv4 trong container có thể cần thiết cho peers, nhưng host `0.0.0.0:HostPort` có thể công khai trên nhiều interfaces. Cả hai cần scope/security approval tương ứng.

### 55.7. Tại sao Compose service name hoạt động trong một project nhưng không project khác?

Mỗi project mặc định có network riêng; service DNS aliases chỉ có phạm vi các network mà service/client cùng tham gia. Sử dụng shared network/gateway chỉ theo kiến trúc được duyệt, không ghép tất cả projects vào cùng network để “dễ DNS”.

### 55.8. Phải gọi `web:80` hay `web:18080`?

Nếu `web` lắng nghe container port 80 và `18080` là HostPort publish, internal caller thường gọi `web:80`. Chỉ gọi `web:18080` nếu **ứng dụng thực sự lắng nghe 18080 trong container** hoặc có proxy cụ thể trên cổng ấy.

### 55.9. `EXPOSE` có phải firewall allow rule?

Không. `EXPOSE` là metadata; nó không tạo listener hoặc firewall rule cho host. Network connectivity còn phụ thuộc Docker driver, shared network, actual process listen và security controls.

### 55.10. Vì sao Docker Desktop không cho host gọi `172.x` container IP?

Vì bridge thường nằm bên trong Linux VM/daemon backend. Host OS có thể không có route tới subnet ấy; Docker Desktop thiết lập port forwarding riêng. Cần phân biệt **Docker host Linux VM**, host OS chạy Desktop và máy remote.

### 55.11. `--network host` có giải quyết DNS/publish không?

Không nên dùng nó như workaround. Host networking thay namespace/isolation và port collision/security model; `-p` có thể bị bỏ qua. Một lỗi Docker network alias cần sửa bằng service discovery/architecture đúng, không thay toàn bộ network mode theo đoán.

### 55.12. `getent` ra IP đúng nhưng curl báo 404

Có thể DNS và TCP khỏe, HTTP virtual host/Host header/path sai, hoặc proxy trả 404. So actual peer, HTTP response origin, Host/SNI, access logs; không chỉnh DNS nếu name resolution đã chứng minh đúng.

### 55.13. Docker resolver có luôn chạy ở `127.0.0.11`?

Trong user-defined network của Docker Engine thường thấy địa chỉ này, nhưng network driver/daemon/platform/client config có thể khác. Không hardcode `127.0.0.11` vào ứng dụng hoặc giả là một DNS server reachable từ host.

### 55.14. Có thể kiểm port bằng `ping` không?

Không. `ping` dùng ICMP, không kiểm TCP listener, TLS certificate hay HTTP routing. Một host có thể chặn ICMP nhưng TCP/443 hoạt động, hoặc trả ping dù app HTTP bị refused. Chọn phép thử đúng transport và endpoint.

### 55.15. Khi nào cần tcpdump?

Khi đã xác định caller/peer, DNS/port/listener và vẫn chưa biết packet bị dừng ở đâu, hoặc cần đối chiếu firewall/NAT/return route. Capture có giới hạn/time-filter trên đúng namespace/interface; không bắt full payload/credentials hay giám sát vô hạn.

### 55.16. Một phép thử từ laptop có đại diện phép thử từ container không?

Không nhất thiết. Laptop có resolver/route/proxy/CA store, IPv4/IPv6 policy và Docker context khác. Để kiểm Docker service DNS, ưu tiên phép thử từ **container caller thực** hoặc nguồn lab tương đương; ghi khác biệt nếu chỉ có host tests.

### 55.17. Cần restart Docker khi một tên không resolve?

Không phải bước đầu. Restart daemon có thể gián đoạn nhiều containers và xóa evidence. Đọc network membership, effective aliases, `/etc/hosts`, resolver response và app cache trước. Nếu phát hiện lỗi daemon thực sự, handoff platform owner với change/rollback.

### 55.18. Khi nào có thể kết luận đã sửa?

Khi phép thử từ **đúng caller** giải tên tới endpoint dự kiến, TCP/TLS/HTTP hợp đồng thành công, host publish hoạt động **ở đúng phạm vi HostIP/HostPort** nếu cần, và các negative security checks vẫn giữ nguyên. Nếu chỉ smoke test một container, phải ghi giới hạn source/network/platform/time.

## 56. Mẫu báo cáo điều tra và bàn giao

Một báo cáo kỹ thuật tốt không chỉ nói “Docker DNS fail” mà phải nêu **điểm quan sát cuối cùng thành công**, chứng cứ lỗi và thay đổi nhỏ nhất cần chủ sở hữu xác nhận.

```text
INCIDENT_ID / RUN_ID / UTC WINDOW:
SERVICE_NAME=NETWORK_TROUBLESHOOTING
Reported symptom and affected applications/users:
Exact caller container/process and client network namespace:
Docker daemon host/context, engine/version/platform:
Docker Compose project/network driver if applicable:
Server container ID/name/image/config revision:
Target logical DNS name/URL, scheme, port, path:
Source resolver (/etc/hosts, resolv.conf, NSS, app cache):
NSS/DNS query result, rcode, answer, expected alias:
Client effective networks and network IDs:
Server effective networks, IPs, aliases, gateway:
Actual remote IP of failed and successful attempts:
Container listener bind IP/port/protocol (ss/log evidence):
Docker EXPOSE metadata vs actual listener:
Host publishing HostIp:HostPort:ContainerPort/protocol:
Test A: same-container loopback result:
Test B: peer container to server IP:containerPort result:
Test C: peer container to name:containerPort result:
Test D: host-local HostIp:HostPort result:
Test E: approved remote source to Docker host result:
HTTP Host and HTTPS SNI, cert validation if relevant:
Proxy/service mesh/ingress origin and upstream host:
DNS → TCP → TLS → HTTP first failing stage:
Firewall/NAT/route flow logs and capture scope:
Attempt timestamps, TTL/cache/recreate event timeline:
Observed facts / hypotheses / counterexamples:
Missing data/permissions and confidence level:
Proposed minimal remediation and owning team:
Security exposure, approval/change ID and rollback:
Post-change positive checks and negative security checks:
Cleanup and data retention:
```

### 56.1. Mẫu kết luận tốt: tên fail vì khác Compose networks

> “Tại `2026-12-08T09:15:00Z`, container client trong project `worker-b` gọi `http://api:8080/health` và nhận lỗi name lookup. `getent hosts api` trong chính client không có kết quả; `/etc/resolv.conf` dùng Docker embedded resolver. `docker inspect` cho thấy client tham gia `worker-b_default`, API tham gia `shop-a_default`, **không có shared network/alias**. Đường IP tùy chỉnh tới API đôi khi trả HTTP 200, và host published port cũng hoạt động, nhưng hai kết quả ấy không tạo DNS alias trong network của client. Giả thuyết được hỗ trợ mạnh: service discovery scope khác kiến trúc mong đợi. Đề nghị platform owner xác nhận nhu cầu cross-project connectivity và triển khai approved shared network/service gateway; không tự mở port DB/API ra mọi interfaces. Sau change, kiểm lại service-name lookup, container TCP/HTTP, host publish không đổi và tenant isolation.”

### 56.2. Mẫu kết luận tốt: publish sai port

> “Server app logs và `ss` cho thấy `0.0.0.0:8080`; client cùng network gọi `api:8080` HTTP 200. Docker inspect cho thấy HostPort 19090 được forward về **container TCP/80**, không có listener. Vì thế host-local `127.0.0.1:19090` bị refused, trong khi DNS nội mạng khỏe. Đề nghị owner sửa mapping về container TCP/8080 theo change control. Hậu kiểm host-local HTTP, alias internal và security-negative remote access. Không cần sửa resolver hoặc tắt firewall.”

### 56.3. Mẫu kết luận chưa đạt

> “IP được, DNS lỗi. Bật `--network host`, `-p 0.0.0.0:80:80`, tắt firewall rồi restart Docker.”

Sai vì chưa xác định **caller**, network driver/aliases, container listener, host mapping, app routing và policy. Những thay đổi ấy có thể làm lộ cổng/đứt dịch vụ nhưng không giải quyết vấn đề DNS, Host header hoặc port mapping sai.

### 56.4. Bàn giao owner theo ranh giới

| Ranh giới lỗi đã có bằng chứng | Owner | Dữ liệu cần bàn giao |
| --- | --- | --- |
| Embedded DNS/alias/network scope | Docker/Compose platform | Client/server network IDs, effective aliases, getent/NS results |
| Hosts/NSS/cache stale | App/platform | `/etc/hosts`, app DNS cache/peer IP, recreate timeline |
| App listener bind/port | Application owner | Logs, actual listener IP:port, runtime config |
| Docker HostPort publish | Deployment/platform | `docker port`, `NetworkSettings.Ports`, expected mapping |
| Host port collision | Host platform | Host listener/process owner, mapping and error event |
| Host firewall/NAT/ACL | Network security | Source/dest tuple, interface, HostIP, forward rules, capture |
| Docker Desktop/rootless/remote | Container platform | Docker context/version, VM forwarding path |
| TLS SNI/cert/HTTP Host | API gateway/PKI | Host/SNI/SAN, upstream route and TLS validation logs |
| IPv4/IPv6 family mismatch | Network/platform | A/AAAA, listener families, publish bindings, family route |
| Readiness/deploy/recreate race | App release/SRE | Health, restart, Endpoint/alias timelines, new connections |

Nếu không được quyền đọc một nguồn dữ liệu, ghi **unknown** và yêu cầu đúng owner cung cấp phần evidence đã được redact. Không tự leo thang quyền hoặc mở Docker socket để hoàn tất checklist.



## 57. Checklist kết thúc: DNS và cổng publish được khoanh đúng lớp

Một tình huống **“container truy cập được bằng IP nhưng sai DNS hoặc cổng publish”** chỉ nên được báo hoàn thành khi:

1. **Xác định caller thực:** container/client nào, namespace, Docker daemon/context nào, source node/host nào; không dùng laptop thay cho client container mà không ghi khác biệt.
2. **Định nghĩa đúng target:** hostname, scheme HTTP/HTTPS, Host/SNI, path, container port và host published port; không trộn các URL có semantic khác.
3. **Thu nguyên văn lỗi có timestamp:** name lookup error, refused, timeout, TLS alert, HTTP 404/502/503, không gán tất cả là “mạng lỗi”.
4. **Đọc network driver/topology:** default bridge, user-defined bridge, Compose project, overlay, host, Docker Desktop/rootless hoặc CNI; không áp giả định bridge cho mọi môi trường.
5. **So network IDs và aliases:** client/server có shared network thích hợp không; tên service nào thực sự được đăng ký ở network nào.
6. **Kiểm resolver tại caller:** `/etc/resolv.conf`, `/etc/hosts`, `getent`/DNS query khi có quyền, thực tế A/AAAA answer và application cache.
7. **Không nhầm `127.0.0.11` với DNS của host:** phân biệt embedded Docker DNS và upstream resolver/outbound DNS reachability.
8. **Đối chiếu actual IP:** tên có resolve đúng peer không; container IP sau recreate có thay không; pool/retry còn dùng IP cũ không.
9. **Đọc listener thực:** process bind `127.0.0.1`, `0.0.0.0`, `::` hoặc interface cụ thể trên **container namespace**; đúng container port và transport protocol không.
10. **Phân biệt `EXPOSE`/`expose`/`-p`/`-P`:** metadata không tự mở HostPort; port host không phải port container.
11. **Xác nhận mapping ba thành phần:** HostIP:HostPort→ContainerPort và `tcp`/`udp` theo Docker inspect/port, không suy từ tên image.
12. **Thử tại đúng ranh giới:** same-container loopback → peer container name/IP→containerPort → Docker host published port → approved remote source khi contract đòi.
13. **Kiểm HostIP và remote exposure:** host loopback chỉ intended host-local; không tự mở `0.0.0.0` hoặc xóa firewall để “xanh” remote test.
14. **Kiểm HTTP/TLS sau TCP:** Host route, proxy upstream, SNI/SAN, certificate/truststore/mTLS, gRPC status; không coi HTTP 404 hay TLS error là DNS error.
15. **Kiểm route/firewall/NAT bằng chứng cứ:** source/dest/5-tuple, host forwarding, bridge/veth, packet ở hai đầu, capture scope/counter; không flush Docker chains.
16. **Lưu ý platform differences:** remote Docker context, Docker Desktop VM, rootless port forwarding, host networking và IPv4/IPv6 dual-stack.
17. **Phân biệt lỗi gián đoạn:** health/readiness, deployment/recreate, DNS cache/TTL, connection reuse, LB replicas, proxy configuration propagation.
18. **Hạn chế tác động:** probes read-only có timeout và số lần giới hạn; không chạy privileged debug container hoặc quét cổng/network ngoài scope.
19. **Trình bày root cause có phạm vi:** observation → hypothesis → falsifying test → last known good boundary → correct owner, kèm unknowns và confidence.
20. **Hậu kiểm hai chiều và security:** DNS nội bộ đúng, listener/port publish đúng, HTTP/TLS contract đúng, unauthorized remote không bị mở, rollback/cleanup và artifact retention theo approval.

**Kết luận cốt lõi:** IP truy cập được **không chứng minh** tên dịch vụ đúng; tên giải được **không chứng minh** ứng dụng đang nghe đúng cổng; `docker -p` hiện diện **không chứng minh** HostIp/HostPort→ContainerPort có một HTTP listener khỏe; và host-local HTTP 200 **không chứng minh** remote access được phép. Hãy đo theo đúng **caller namespace và đường đi của từng luồng**, từ Docker DNS → IP/route → TCP listener → publish/NAT → TLS → HTTP, ghi lại bằng chứng và chỉ sửa thành phần gây lỗi sau khi kiểm chứng. Đó là thực hành tổng hợp **NETWORK_TROUBLESHOOTING**: **phân biệt điều đã quan sát với điều mới suy đoán, giữ nguyên an ninh và hậu kiểm trong phạm vi được phê duyệt.**