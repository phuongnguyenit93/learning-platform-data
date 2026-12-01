# Mô hình giao tiếp giữa container, máy chủ và hệ thống bên ngoài

Một web API chạy bình thường trong Docker container nhưng trình duyệt trên máy chủ không truy cập được `http://localhost:8080`. Trong trường hợp khác, API gọi `localhost:5432` để kết nối PostgreSQL và nhận `connection refused`, dù PostgreSQL cũng đang chạy bằng Docker. Ngược lại, một container không hề công bố cổng vẫn có thể truy cập Internet. Những hiện tượng này không mâu thuẫn: **mỗi hướng giao tiếp đi qua những ranh giới mạng và cơ chế định tuyến khác nhau**.

Bài học thuộc chương **Mạng container** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Việc hiểu mô hình giao tiếp kết nối kiến thức Docker Engine, image/container, Dockerfile, Compose và network với mục tiêu triển khai đúng, kiểm soát tài nguyên/bề mặt tấn công, chẩn đoán DNS, cổng, routing, firewall và các vấn đề vận hành. Trọng tâm là trả lời: **ai đang gọi ai, địa chỉ nào được hiểu trong network namespace nào, lưu lượng đi qua đâu và khi nào phải publish port**.

## 1. Bốn phạm vi phải phân biệt trước khi chẩn đoán

Trong một ứng dụng Docker, có ít nhất bốn phạm vi liên quan:

1. **Container:** tiến trình, network namespace và địa chỉ mạng riêng của nó.
2. **Docker network:** môi trường kết nối giữa những container cùng được attach vào mạng và, tùy driver, với host.
3. **Docker host / daemon:** máy thực thi Docker Engine và container, có mạng và firewall của host.
4. **Hệ thống bên ngoài:** máy người dùng, server khác, Internet, dịch vụ database hoặc proxy ở nơi khác.

```mermaid
flowchart LR
    C1["Container API"] <-->|"Mạng Docker chung"| C2["Container DB"]
    C1 <-->|"Bridge, gateway, host routing"| H["Docker host / Engine"]
    H <-->|"LAN, firewall, router"| LAN["Máy khách trong LAN"]
    H <-->|"Router, NAT, policy"| EXT["Internet / dịch vụ ngoài"]
    CLI["Docker CLI trên laptop"] -->|"Docker API, có thể là remote"| H
```

**Docker CLI không nhất thiết chạy trên Docker host.** Khi `docker context` trỏ tới daemon từ xa, cổng publish và địa chỉ host thuộc **máy chạy daemon**, không tự xuất hiện ở `127.0.0.1` trên laptop dùng CLI. Docker Desktop có cơ chế VM và chuyển tiếp mạng riêng, nhưng không làm mất đi ranh giới về nơi Engine thực thi container.

### Tư duy theo chiều giao tiếp

| Chiều giao tiếp | Địa chỉ thường dùng | Có cần `-p`? |
| --- | --- | --- |
| Container A → container B cùng user-defined network | Tên service/container/alias và **cổng lắng nghe trong container B** | **Không** |
| Container → dịch vụ ở Docker host | Địa chỉ host có thể truy cập từ container, hoặc `host.docker.internal` trong môi trường hỗ trợ | Không dùng `-p` để tạo chiều này |
| Docker host → container qua cổng host | `HOST_IP:HOST_PORT` ánh xạ tới `CONTAINER_PORT` | **Có**, trong mô hình bridge phổ biến |
| Client ngoài → dịch vụ trong container qua host | Địa chỉ host có thể được định tuyến + published port, qua firewall/proxy | **Có**, hoặc giải pháp ingress/routing khác |
| Container → Internet | DNS/IP của dịch vụ ngoài và cổng đích | Thông thường **không** |
| Container → service ở host/máy khác | IP/DNS của service đó từ góc nhìn container | Không bắt buộc publish trên container nguồn |
| Container ở hai Docker networks tách biệt | Chỉ giao tiếp khi có đường kết nối/route/proxy theo thiết kế | `-p` không mặc định nối hai mạng riêng |
| Client ngoài → IP riêng của container | Phụ thuộc routing, network driver và topology | Không là cách truy cập mặc định, ổn định qua Internet |

Bảng mô tả trường hợp Docker Engine chạy Linux containers với mạng bridge thông dụng. Những driver như `host`, `none`, `overlay`, `macvlan` hoặc môi trường rootless/Desktop có hành vi khác; cần kiểm tra trước khi áp dụng suy luận.

## 2. Network namespace: vì sao `localhost` có thể trỏ sai?

Trên Linux, network namespace giúp cô lập các thành phần mạng như interfaces, địa chỉ IP, routes và sockets. Một container dùng mạng bridge thông thường có **network namespace riêng** với host và container khác.

Ví dụ:

```text
Container API:
  127.0.0.1:8080   -> chính API container
  127.0.0.1:5432   -> chính API container, không phải DB container

Container DB:
  127.0.0.1:5432   -> chính DB container

Docker host:
  127.0.0.1:8080   -> loopback của host
```

Do đó đoạn cấu hình trong API container:

```text
DATABASE_URL=postgresql://user:password@localhost:5432/app
```

không thể tự kết nối PostgreSQL đang chạy ở **container khác**. Nếu cả hai được attach vào cùng user-defined Docker network, nên dùng **tên DNS của service DB** và cổng của nó:

```text
DATABASE_HOST=db
DATABASE_PORT=5432
```

Đây chỉ là minh họa tên host/cổng; với ứng dụng thực, secret không được ghi cứng trong Dockerfile, repository hoặc log. Dùng cơ chế secrets/credential management được phê duyệt.

### `127.0.0.1`, `0.0.0.0` và IP của container khác nhau thế nào?

- `127.0.0.1` là **địa chỉ loopback trong network namespace** của tiến trình.
- `0.0.0.0` khi **bind socket** nghĩa là lắng nghe trên mọi địa chỉ IPv4 thích hợp trong namespace đó; nó không phải một IP đích để các client ở máy khác kết nối.
- IP như `172.x.y.z` là một địa chỉ có thể được Docker cấp cho endpoint trên bridge network, **không phải định danh ổn định** qua recreate.
- IPv6 có ngữ nghĩa tương ứng nhưng còn phụ thuộc cấu hình Docker network, host và khả năng route.

Để ứng dụng trong container nhận kết nối qua bridge từ container khác hoặc cổng publish của host, thường cần bind vào `0.0.0.0:PORT` hoặc IP giao diện container thích hợp. Nếu service chỉ listen trên `127.0.0.1:PORT` **bên trong container**, việc khai báo `-p` thường không làm service có thể truy cập từ host.

**Ngoại lệ có chủ đích:** với `--network host` trên Linux, container dùng network namespace của host; lúc đó `localhost` không còn theo cách phân biệt như bridge thông thường. Chế độ host có đánh đổi về cô lập và phân bổ cổng, không phải giải pháp mặc định để sửa lỗi kết nối.

## 3. Một gói tin đi qua mạng bridge như thế nào?

Trong mô hình Linux bridge điển hình, Docker tạo một đầu endpoint mạng cho container, dùng cặp virtual Ethernet (`veth`) để nối namespace container với bridge của host. Khi container gửi packet tới destination, kernel dựa vào routing và các quy tắc NAT/firewall để chuyển tiếp.

```mermaid
flowchart LR
    subgraph NS_A["Namespace container A"]
      A["eth0: IP A"]
    end
    subgraph NS_B["Namespace container B"]
      B["eth0: IP B"]
    end
    subgraph HOST["Docker host"]
      VA["veth phía host A"] --> BR["Linux bridge"]
      BR --> VB["veth phía host B"]
      BR --> ROUTE["Routing / firewall / NAT"]
      ROUTE --> NIC["NIC host"]
    end
    A --> VA
    VB --> B
    NIC --> OUT["LAN / Internet"]
```

Đây là mô hình khái niệm. Tên interface, bridge (`docker0`, `br-...`), quy tắc iptables/nftables và cách Engine tổ chức forwarding phụ thuộc driver, version, network mode và cấu hình máy.

### Luồng container A → container B trong cùng bridge

1. Container A giải tên B qua DNS phù hợp, nhận IP của B trong mạng chung.
2. A mở kết nối tới **IP B và port dịch vụ B đang listen**.
3. Lưu lượng di chuyển qua interface ảo/bridge tới B; **không cần published port**.
4. Firewall/network policy hoặc ứng dụng có thể từ chối, dù hai container cùng network.

### Luồng container → Internet

1. Container gửi request tới địa chỉ đích bên ngoài; khi dùng tên miền, nó cần DNS.
2. Route mặc định hướng lưu lượng qua gateway/đường ra do network driver quản lý.
3. Với nhiều mạng bridge IPv4 thông dụng, host thực hiện forwarding và **masquerade/NAT** để container đi ra ngoài bằng đường kết nối của host.
4. Packet phản hồi quay về qua stateful routing/NAT; kết nối outbound **không đòi hỏi `-p`**.

Đây là mô hình phổ biến, không phải quy tắc cho mọi network: `--network none`, `--internal`, chính sách egress, proxy bắt buộc, IPv6 routing hoặc network driver khác có thể hạn chế/thay đường đi.

## 4. Default `bridge` và user-defined bridge không giống nhau

Một Docker Engine Linux thường có network mặc định tên `bridge`. Khi không truyền `--network`, container sử dụng network mặc định (trừ khi daemon/config thay đổi).

```bash
docker network ls
docker network inspect bridge
```

Docker cũng cho phép tạo **user-defined bridge**:

```bash
docker network create lesson-net
```

Sự khác biệt quan trọng:

| Tiêu chí | Default `bridge` | User-defined `bridge` |
| --- | --- | --- |
| Tạo bằng Engine | Thường có sẵn | Người dùng/Compose tạo |
| Phân giải tên container tự động | Không có cùng mô hình DNS tên tự động thông dụng; cơ chế legacy `--link` không nên dùng | Có DNS nội bộ hỗ trợ tên/alias của container cùng network |
| Phân nhóm ứng dụng | Container không chỉ định network có thể cùng chia sẻ | Tạo mạng riêng cho nhóm service |
| Cấu hình địa chỉ và kết nối | Bị giới hạn bởi default network | Linh hoạt hơn với network options/subnet/aliases |
| Kết nối container ↔ container | Có thể qua IP khi cho phép, nhưng không nên dựa vào IP động | Nên dùng tên DNS và cổng nội bộ |
| Bảo vệ tuyệt đối khỏi mọi lưu lượng | Không | Cũng **không**; cần chính sách bảo mật bổ sung |

**Khuyến nghị:** trong ứng dụng nhiều container, tạo user-defined network hoặc dùng network mặc định do Compose tạo. Docker cung cấp DNS nội bộ cho các endpoint trong user-defined network, thường thể hiện qua resolver `127.0.0.11` trong container; đó là **địa chỉ DNS nội bộ**, không phải IP service cần gọi.

### DNS tên container và service name

Ví dụ container tên `orders-db` trên network `orders-net` có thể được container khác cùng mạng gọi bằng `orders-db:5432` nếu dịch vụ lắng nghe ở cổng đó. DNS nên được dùng để tránh phải hardcode IP cấp động.

Tuy nhiên:

- Không phải mọi tên đều phân giải được ở **mọi network**.
- Các container không attach chung network thường không được tự khám phá tên của nhau.
- Container có thể được tái tạo với IP khác; client nên xử lý reconnect và refresh DNS.
- Nhiều endpoints/replicas có thể chia sẻ tên hoặc alias; DNS không bảo đảm một IP duy nhất.
- DNS hoạt động không có nghĩa TCP/UDP service đã sẵn sàng nhận yêu cầu.

## 5. Container → container: gọi cổng nội bộ, không dùng host port

Giả sử hai container cùng gắn vào network `app-net`:

```text
web  -> service HTTP lắng nghe 0.0.0.0:80
api  -> service HTTP lắng nghe 0.0.0.0:8080
```

Bên trong `web`, URL tới API thường có dạng:

```text
http://api:8080/
```

Nó **không** phải `http://localhost:8080/`, bởi `localhost` trỏ vào `web` container. Nó cũng thường **không** phải `http://api:18080/` nếu `18080` là cổng host dùng để publish `8080`.

```mermaid
flowchart LR
    CLIENT["Container web"] -->|"api:8080"| API["Container api"]
    API -. "port 8080 trong network app-net" .- CLIENT
    HOST["Host"] -->|"127.0.0.1:18080"| PUB["Published port"]
    PUB -->|"api:8080"| API
```

Trong hệ nhiều service, nên truyền **tên service và cổng nội bộ** qua environment/config thay vì dựa vào địa chỉ IP tĩnh. Đừng đưa mật khẩu database vào URL minh họa được lưu trong repository; secrets cần kênh riêng.

### Hai container ở hai network riêng

Nếu `web` chỉ attach `public-net` còn `db` chỉ attach `data-net`, `web` không tự có route/DNS service `db` chỉ nhờ Docker Engine cùng host. Một container gateway/API có thể attach **hai network** để làm trung gian theo thiết kế:

```text
web -- public-net -- api -- data-net -- db
```

Điều này hỗ trợ phân tách mặt phẳng mạng, nhưng không thay thế authentication, TLS, network policy và quy tắc firewall. Nếu app bị chiếm quyền và nó attach vào cả hai network, nó có thể trở thành điểm di chuyển ngang.

## 6. Host → container: phải hiểu `docker run -p`

Với Docker bridge networking, cách phổ biến để máy host/trình duyệt truy cập service trong container là **publish port**:

```bash
docker run -d \
  --name demo-web \
  -p 127.0.0.1:18080:80 \
  nginx:alpine
```

Các thành phần:

```text
127.0.0.1 : 18080 : 80
   │          │      └── port ứng dụng trong container
   │          └───────── port nhận kết nối ở Docker host
   └──────────────────── địa chỉ phía host nhận kết nối
```

Sau đó trên **chính máy chạy Engine** (hoặc môi trường Docker Desktop có forwarding thích hợp):

```bash
curl --fail http://127.0.0.1:18080/
```

Lệnh trên chỉ là ví dụ; cần bảo đảm container đã khởi động và port `18080` chưa có dịch vụ khác sử dụng.

### Ba kiểu publish dễ nhầm

| Cấu hình | Ý nghĩa thông dụng |
| --- | --- |
| `-p 18080:80` | Publish host port 18080 đến container port 80; thường bind mọi địa chỉ host thích hợp nếu không cấu hình khác |
| `-p 127.0.0.1:18080:80` | Bind host IPv4 loopback, mục tiêu chỉ truy cập từ host |
| `-p 18080:80/udp` | Publish giao thức UDP; không tự publish TCP |
| `-P` hoặc `--publish-all` | Tự gán host ports cho những cổng được đánh dấu `EXPOSE` trong metadata image |
| `--expose 80` | Khai báo cổng container theo metadata, không giống publish host port |

Port mapping là **cặp host port và container port**, có thể khác nhau. Một ứng dụng listen 80 trong container không cần đổi để nhận request từ host port 18080.

**Không được hiểu `-p 18080:80` là mặc định an toàn chỉ ở localhost.** Khi bỏ host IP, cấu hình Docker thông thường có thể bind trên nhiều interface, mở dịch vụ cho LAN hoặc Internet tùy routing/firewall. Trong production, hãy xác định rõ bề mặt public, reverse proxy, firewall và cloud security groups.

### `EXPOSE` trong Dockerfile không mở cổng host

```dockerfile
FROM nginx:alpine
EXPOSE 80
```

`EXPOSE 80` mô tả một cổng ứng dụng dự kiến sử dụng. Nó **không tạo host port mapping**, không đảm bảo process lắng nghe ở port 80 và không cấp quyền cho client ngoài.

Muốn publish khi chạy:

```bash
docker run -d -p 127.0.0.1:18080:80 nginx:alpine
```

Trong Compose, `expose:` cũng không đồng nghĩa `ports:`. Các service có thể giao tiếp trên network chung mà không cần `expose:`; điều quyết định là network connectivity, dịch vụ listen và policy.

## 7. Container → host: vì sao `localhost` thường không dùng được?

Ứng dụng ở container muốn gọi service HTTP chỉ chạy trên Docker host tại port 9000:

```text
Docker host:    service ở port 9000
API container:  gọi service đó qua mạng
```

Trong container bridge, `http://localhost:9000` thường đi tới **container**, không tới Docker host.

### Docker Desktop

Trong nhiều cấu hình Docker Desktop, tên DNS đặc biệt:

```text
host.docker.internal
```

được dùng để container liên hệ host qua cơ chế của Desktop:

```bash
# Chỉ minh họa khi host thực có HTTP service port 9000:
docker run --rm alpine:3.21 \
  wget -qO- http://host.docker.internal:9000/
```

Lệnh chỉ thành công khi service trên host tồn tại, được phép truy cập từ container và Desktop/network policy hỗ trợ. Không giả định mọi service bind `127.0.0.1` trên host đều hoạt động trong mọi môi trường/phiên bản giống nhau.

### Linux Docker Engine

Trên Linux Engine hỗ trợ `host-gateway`, có thể thêm mapping tên host:

```bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.21 \
  cat /etc/hosts
```

Ví dụ trên chỉ xác minh tên được khai báo trong container; nó **không cần** host có service HTTP. Khi dùng tên để gọi dịch vụ thật:

```bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.21 \
  wget -qO- http://host.docker.internal:9000/
```

Phải xác định service trên host listen trên địa chỉ **có thể truy cập từ container**, host firewall cho phép kết nối và gateway thực tế đúng. Nếu host service chỉ bind `127.0.0.1`, container đi qua gateway IP có thể bị từ chối dù tên đã resolve.

**Không nên hardcode `172.17.0.1` như một địa chỉ host bất biến.** Gateway khác nhau giữa network do người dùng tạo, Docker context, rootless Engine hoặc Docker Desktop; cách `host-gateway` được giải quyết cũng chịu cấu hình daemon.

### `--network host` là một lựa chọn khác, không phải bản vá chung

Trên Linux Engine, host network mode cho container dùng chung network namespace của host:

```bash
docker run --rm --network host alpine:3.21 \
  sh -c 'echo "This container shares host networking"'
```

Trong mode này, port publishing bằng `-p` không có ý nghĩa như bridge; các cổng do tiến trình container listen có thể va chạm với cổng host. Chế độ này làm giảm mức cô lập mạng và thay đổi phạm vi `localhost`. Docker Desktop có khả năng hỗ trợ host networking trong những phiên bản/cấu hình cụ thể, nhưng không nên coi tương đương hoàn toàn Linux native host mode.

## 8. Container → Internet: outbound khác inbound

Một container trong bridge network mặc định có thể gửi request tới Internet dù **chưa publish bất kỳ cổng nào**:

```bash
docker run --rm alpine:3.21 \
  wget -qO- https://example.com/
```

Ví dụ cần DNS, Internet access, CA certificates và chính sách egress cho phép. `example.com` là domain minh họa; đừng dùng kết quả một endpoint duy nhất để kết luận cả Internet đang hoạt động.

Phân biệt:

- **Outbound:** container chủ động kết nối dịch vụ ngoài; hệ thống bridge/host định tuyến, thường NAT IPv4; không cần `-p`.
- **Inbound:** client ngoài chủ động kết nối dịch vụ trong container; trên bridge thông thường cần host port publish hoặc ingress/routing đã cấu hình.
- **Phản hồi của outbound:** gói phản hồi đi theo kết nối đã thiết lập, không có nghĩa service trong container đã được mở công khai.

### Những nguyên nhân outbound thất bại

1. Container không có default route hoặc ở `--network none`/internal network không có đường ra.
2. DNS không phân giải được tên miền, dù gọi trực tiếp IP có thể hoạt động.
3. Docker host/VM không có route, proxy hoặc NAT phù hợp.
4. Firewall, security group, VPN hoặc egress policy chặn lưu lượng.
5. Image tối giản thiếu CA bundle, khiến HTTPS thất bại **sau khi mạng đã kết nối được**.
6. Container chạy user không đủ quyền thao tác đặc biệt, hoặc ứng dụng cấu hình proxy/TLS sai.

Không sửa mọi lỗi Internet bằng cách chuyển sang `--network host`, tắt firewall hoặc chạy `--privileged`: những thay đổi này có tác động bảo mật lớn và có thể không giải quyết nguyên nhân.

## 9. Internet/LAN → container: công bố dịch vụ có kiểm soát

Ví dụ muốn client trong mạng truy cập HTTP service qua IP của Docker host:

```bash
docker run -d \
  --name public-demo \
  -p 18081:80 \
  nginx:alpine
```

Cấu hình thường làm host nhận kết nối tới cổng 18081 trên các địa chỉ phù hợp, rồi chuyển tới container port 80. **Đây chỉ là ví dụ minh họa, không nên chạy trên host production/public** nếu chưa thiết kế firewall, authentication, TLS và phạm vi truy cập.

```mermaid
sequenceDiagram
    participant U as Client từ LAN/Internet
    participant R as Router / Firewall
    participant H as Docker host :18081
    participant C as Nginx container :80
    U->>R: TCP tới HOST_IP:18081
    R->>H: Cho phép và chuyển tiếp khi có route
    H->>C: Port publish/NAT hoặc proxy
    C-->>H: HTTP response
    H-->>U: Phản hồi theo đường định tuyến
```

**Điều kiện để client ngoài kết nối được:**

- Client có route tới đúng host IP, network/VPN và router cho phép.
- Host firewall, cloud security group và Docker network rules cho phép luồng TCP/UDP tương ứng.
- Port publish gắn trên host address có thể truy cập từ client, không chỉ `127.0.0.1`.
- App đang listen trên đúng port/giao diện **bên trong container**.
- Reverse proxy/load balancer (nếu có) đang cấu hình đúng endpoint, TLS và health checks.

Published port có thể được thực thi bằng các cơ chế NAT/proxy khác nhau tùy Engine/platform. Với Docker Desktop, VM/host forwarding làm đường đi khác Linux Engine native. Ngoài ra, kết nối có thể truy cập bằng **direct routing tới container IP** trong một số cấu hình đặc thù, nhưng không được coi là hành vi mặc định xuyên Internet của Docker bridge.

### Một API nên public, database thường không

Mô hình thường dùng:

```text
Client Internet
    ↓ HTTPS :443
Reverse proxy (published port)
    ↓ internal Docker network
Application API (no published port)
    ↓ internal data network
Database (no published port)
```

Nên chỉ publish những điểm vào cần thiết; API và DB nội bộ có thể giao tiếp qua Docker networks mà **không mở host ports**. Tuy nhiên network segmentation không tự thay thế xác thực, mật mã TLS nội bộ khi cần và cơ chế giới hạn quyền truy cập database.

## 10. Docker network drivers thay đổi đường đi như thế nào?

Không phải mọi container dùng mô hình `veth → Linux bridge → NAT`.

| Driver / network mode | Mô hình chính | Tình huống và cảnh báo |
| --- | --- | --- |
| `bridge` | Các container trên cùng Linux host kết nối qua bridge, thường có gateway/NAT | Phổ biến cho Docker Engine đơn host |
| `host` | Chia sẻ network namespace host trong môi trường hỗ trợ | Không có mức cô lập network namespace như bridge; có nguy cơ va chạm cổng |
| `none` | Không gắn network ngoài loopback theo cấu hình thông dụng | Thích hợp cho tác vụ không cần mạng |
| `overlay` | Kết nối các node trong hệ Docker Swarm | Phù hợp multi-host Swarm, cần control plane và hạ tầng mạng tương ứng |
| `macvlan` | Cấp endpoint như thiết bị riêng trên mạng lớp 2 | Cần thiết kế switch/LAN, host–container connectivity có thể bị hạn chế mặc định |
| `ipvlan` | Chia sẻ đặc điểm lớp mạng theo cấu hình ipvlan | Cần hiểu routing/L2/L3 và policy hạ tầng |
| Driver plugin / rootless | Cách thực thi tùy plugin, user-mode networking hoặc VM | Kiểm tra capability và giới hạn môi trường |

**Không suy ra hành vi `-p`, DNS hay routing từ tên “Docker container” mà bỏ qua driver.** Ví dụ ở host networking trên Linux, `-p` không thực hiện ánh xạ như bridge; với overlay/Swarm, cách publish và routing mesh khác `docker run` đơn host.

### Một container có thể tham gia nhiều mạng

Có thể attach một container vào nhiều user-defined networks:

```bash
docker network connect SECOND_NETWORK CONTAINER_NAME
```

`SECOND_NETWORK` và `CONTAINER_NAME` là placeholder; chỉ thực hiện khi network/container có thật và được phép thay đổi. Container nhiều network có nhiều endpoints/IP và default gateway selection phải được xem xét; DNS aliases có phạm vi theo network.

Không đặt tất cả service trên một mạng lớn chỉ vì muốn “gọi nhau bằng tên”. Phân chia mạng theo ranh giới trust và nhu cầu giao tiếp thực tế giúp giảm bề mặt tấn công.

## 11. Docker Compose: service discovery và phân biệt `ports`/`expose`

Compose thường tạo một user-defined network mặc định riêng cho project. Các service trong project cùng mạng có thể gọi nhau bằng **tên service** và cổng nội bộ.

Ví dụ `compose.yaml`:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18083:80"

  probe:
    image: alpine:3.21
    command: ["sleep", "3600"]
```

Sau khi Compose tạo project, container `probe` có thể gọi:

```text
http://web:80/
```

Trong khi máy host của Docker Engine truy cập web qua:

```text
http://127.0.0.1:18083/
```

Vì Compose gắn các service vào mạng chung, `probe` không cần biết host published port `18083`.

### `ports` và `expose` có phạm vi khác nhau

| Trường Compose | Ý nghĩa | Điều không làm |
| --- | --- | --- |
| `ports: ["127.0.0.1:18083:80"]` | Publish container port 80 qua host loopback port 18083 | Không tự làm web chỉ có thể bị gọi từ một service cụ thể trong network |
| `ports: ["18083:80"]` | Publish host port 18083 theo bind address mặc định phù hợp | Không bảo đảm chỉ có client nội bộ |
| `expose: ["80"]` | Khai báo/document container port 80 cho các service có liên quan | Không publish port lên host |
| Không khai báo `ports`/`expose` | Service vẫn có thể được gọi từ cùng network nếu nó listen và policy cho phép | Không phải cơ chế tắt mạng nội bộ |

Với nhiều replicas, tên DNS của service có thể tương ứng nhiều endpoint. Không hardcode IP container: khi Compose recreate, địa chỉ có thể đổi nhưng tên service vẫn là điểm kết nối logic.

### Docker Compose không tự giải quyết mọi lỗi

- `depends_on` theo cấu hình cơ bản chỉ điều phối thứ tự tạo/khởi động, không tự đảm bảo database đã sẵn sàng nhận kết nối. Có thể dùng healthcheck và điều kiện phù hợp, đồng thời ứng dụng phải xử lý retry.
- `docker compose restart` không tự tạo lại container theo tất cả thay đổi trong network/port config. Khi thay Compose configuration, phải dùng quy trình recreate thích hợp.
- Hai project Compose khác nhau thường ở các mạng mặc định khác nhau; tên service không nhất thiết phân giải xuyên project.
- Khi Docker Engine ở xa, `127.0.0.1:18083` là loopback của **daemon host** trong cách triển khai bridge; không phải tự động của máy dùng CLI.

## 12. Thực hành A: container giao tiếp qua user-defined network

**Điều kiện:** Docker Engine/Docker Desktop chạy Linux containers, Docker CLI truy cập đúng Engine, được phép pull `nginx:alpine` và `alpine:3.21`, và có quyền tạo network/container. Các tên dưới đây chỉ dành cho bài tập; nếu host đã có tài nguyên trùng tên, chọn tên khác. Không thực hành trên môi trường production không được cấp phép.

### Bước 1 — Tạo network

```bash
docker network create net-lab-net
docker network inspect net-lab-net
```

Mặc định trên Linux Engine thông thường, đây là network với driver bridge. Hãy kiểm tra trường `Driver` thay vì giả định cấu hình daemon không bị thay đổi.

### Bước 2 — Tạo web container không publish port

```bash
docker run -d \
  --name net-lab-web \
  --network net-lab-net \
  nginx:alpine
```

Nginx listen ở port 80 **bên trong container**. Không có `-p` nghĩa là bài này **không tạo host published port**.

### Bước 3 — Từ container khác cùng network, gọi qua DNS name

```bash
docker run --rm \
  --network net-lab-net \
  alpine:3.21 \
  wget -qO- http://net-lab-web:80/
```

Kết quả mong đợi: nhận HTML trang mặc định của Nginx. Điều này chứng minh:

1. Container thử nghiệm có thể resolve tên `net-lab-web` qua network DNS.
2. Nó có thể kết nối service trên cổng **80 trong container đích**.
3. Không cần `docker run -p` cho giao tiếp cùng Docker network.

Nếu lỗi, kiểm tra container Nginx đã chạy, network attachment và ứng dụng thực sự listen ở cổng nào. Không coi mọi lỗi `wget` là lỗi DNS.

### Bước 4 — Quan sát network attachment

```bash
docker container inspect --format \
  '{{json .NetworkSettings.Networks}}' \
  net-lab-web

docker network inspect net-lab-net
docker logs net-lab-web
```

Network inspect cho biết endpoints, tên và địa chỉ IP mà Engine đang quản lý. Địa chỉ này hữu ích khi chẩn đoán nhưng không nên dùng làm dependency cố định giữa các lần deploy.

### Bước 5 — Thử tên container từ network khác

Trên default network, ví dụ:

```bash
docker run --rm \
  alpine:3.21 \
  wget -qO- http://net-lab-web:80/
```

Trong cấu hình mặc định, container này **không thuộc `net-lab-net`** và tên `net-lab-web` không tự được DNS network đó phân giải; lệnh dự kiến lỗi phân giải/kết nối. Đây là quan sát có thể bị ảnh hưởng bởi cấu hình DNS/network đặc thù của Engine; khi chẩn đoán cần kiểm tra networks thực tế thay vì chỉ dựa vào một thông báo lỗi.

Không dùng `--link` kiểu cũ để “sửa” lỗi này. Hãy attach đúng network hoặc thiết kế gateway/proxy service có chủ đích.

## 13. Thực hành B: publish port để host gọi container

Tiếp tục bài trước, tạo một web container khác trên cùng network nhưng publish host port **chỉ ở loopback**:

```bash
docker run -d \
  --name net-lab-published \
  --network net-lab-net \
  -p 127.0.0.1:18080:80 \
  nginx:alpine
```

### Bước 1 — Xem port mapping

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port net-lab-published
```

Kết quả mong đợi cho container này có ánh xạ tương đương `127.0.0.1:18080 -> 80/tcp`. Tên/định dạng chính xác phụ thuộc CLI.

### Bước 2 — Gọi từ Docker host

Trên **chính máy chạy Engine**, thử:

```bash
curl --fail --show-error http://127.0.0.1:18080/
```

Nếu Engine cục bộ, lệnh có thể chạy ở terminal host. Nếu Docker context chỉ đến Engine từ xa, `127.0.0.1` của laptop **không tự phải** là published port của host remote. Cần dùng công cụ trên daemon host, một SSH tunnel được phê duyệt hoặc phương án routing đúng; không tùy tiện đổi bind address ra `0.0.0.0` chỉ để thử.

### Bước 3 — Gọi từ container cùng mạng bằng cổng nội bộ

```bash
docker run --rm \
  --network net-lab-net \
  alpine:3.21 \
  wget -qO- http://net-lab-published:80/
```

Điều này không cần host port 18080. Nếu thay `:80` bằng `:18080`, thường request không tới service vì Nginx **không listen cổng 18080 bên trong container**.

### Bước 4 — Dọn đúng tài nguyên thử nghiệm

```bash
docker stop net-lab-published net-lab-web
docker rm net-lab-published net-lab-web
docker network rm net-lab-net
```

Chỉ xóa **những đối tượng do bài thực hành tạo**. Nếu network vẫn đang có container kết nối, Engine có thể từ chối xóa; hãy kiểm tra bằng `docker network inspect` thay vì dùng các lệnh prune toàn hệ thống.

## 14. Thực hành C: kiểm tra mạng service bằng Compose

Tạo một thư mục riêng chứa đúng file `compose.yaml`:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18083:80"

  client:
    image: alpine:3.21
    command: ["sleep", "3600"]
```

### Bước 1 — Khởi động và xem service

```bash
docker compose config
docker compose up -d
docker compose ps
```

Compose thường tạo network `<project>_default`; tên thực phụ thuộc project name. Nếu cổng 18083 đã được sử dụng, chọn cổng host khác trong file và kiểm tra lại cấu hình.

### Bước 2 — Kiểm tra tên dịch vụ trong network

```bash
docker compose exec client \
  wget -qO- http://web:80/
```

Nếu nhận HTML, nghĩa là container `client` đã kết nối được `web` trên **cổng nội bộ 80**. Không cần gọi `web:18083` từ container `client`.

Trên host chạy Engine (hoặc Docker Desktop forwarding phù hợp):

```bash
curl --fail http://127.0.0.1:18083/
```

Đây là giao tiếp **host → published port**, khác với **container → service name** ở lệnh trước.

### Bước 3 — Inspect và dọn

```bash
docker compose ps
docker compose down
```

`down` xóa các container và network thuộc project bài tập; nó không phải lệnh cần chạy trên project đang phục vụ người dùng. Không thêm `-v` một cách máy móc, vì với project khác có named volumes quan trọng, tùy chọn đó có thể xóa dữ liệu.

## 15. Chẩn đoán lỗi kết nối theo lớp thay vì thử ngẫu nhiên

Đối với lỗi “không gọi được service”, cần tách **DNS**, **đường đi IP**, **TCP/UDP port**, **process listen**, **firewall** và **logic ứng dụng**.

### 15.1. Một bộ lệnh quan sát hữu ích

```bash
docker context show
docker ps -a
docker network ls
docker network inspect NETWORK_NAME
docker container inspect --format \
  '{{json .NetworkSettings.Networks}}' CONTAINER_NAME
docker container inspect --format \
  '{{json .NetworkSettings.Ports}}' CONTAINER_NAME
docker port CONTAINER_NAME
docker logs CONTAINER_NAME
```

`NETWORK_NAME` và `CONTAINER_NAME` là placeholder phải thay. Đọc `.NetworkSettings.Networks` để biết container đang attach network nào, `.NetworkSettings.Ports` để biết mapping publish thực tế; **không** giả định port ghi trong Dockerfile đã được publish.

Từ một **container debug cùng network**, có thể dùng lệnh phù hợp với image:

```bash
docker run --rm --network NETWORK_NAME \
  alpine:3.21 \
  wget -qO- http://SERVICE_NAME:PORT/
```

Thay `NETWORK_NAME`, `SERVICE_NAME`, `PORT` bằng đối tượng thật. Công cụ `wget`, `curl`, `nslookup`, `ip`, `ss` **không luôn có sẵn** trong production image, đặc biệt distroless/scratch. Dùng một image debug được cho phép, không mặc định cài package hoặc nâng quyền container production.

### 15.2. Bảng lỗi thường gặp

| Hiện tượng | Nguyên nhân hay gặp | Kiểm tra phù hợp |
| --- | --- | --- |
| `Connection refused` khi gọi `localhost:5432` từ API container | `localhost` trỏ chính API container | Sử dụng tên service DB và cùng Docker network |
| `bad address`/DNS thất bại với tên service | Hai container khác mạng, sai alias/tên hoặc DNS cấu hình khác | `docker network inspect`, Compose service name |
| DNS resolve được nhưng TCP kết nối bị từ chối | Ứng dụng đích không listen hoặc dùng sai port | `docker logs`, kiểm tra listener và cổng nội bộ |
| Host gọi `127.0.0.1:8080` không được | Chưa publish, sai host port hoặc daemon ở host khác | `docker port`, `docker context show` |
| Container có `EXPOSE 8080` nhưng không truy cập từ host | `EXPOSE` chỉ là metadata | Dùng `-p`/`ports` khi cần |
| Có `-p` nhưng host vẫn không gọi được | Ứng dụng chỉ bind `127.0.0.1` bên trong container, process lỗi | Xem listen address/log và target port |
| Dùng published port để gọi service từ container khác | Nhầm host port với container port | Gọi `http://service:CONTAINER_PORT` |
| Container không gọi được host qua `localhost` | Network namespace khác | `host.docker.internal`/host gateway hoặc địa chỉ host phù hợp |
| `host.docker.internal` không phân giải trên Linux | Engine chưa có mapping mặc định | Xem hỗ trợ `host-gateway`, cấu hình `--add-host` |
| Tên host resolve nhưng host service từ chối | Host service chỉ bind loopback, firewall hoặc sai port | Kiểm tra listener trên host và đường route |
| Container ra Internet bằng IP nhưng không qua domain | DNS resolver/search/proxy lỗi | Kiểm tra DNS container/daemon, kết nối DNS |
| HTTP hoạt động nhưng HTTPS thất bại | CA/TLS, proxy, clock hoặc SNI, không nhất thiết lỗi routing | TLS error, trust store và host time |
| Ngoài LAN không truy cập published port | Publish chỉ loopback, firewall/cloud SG/router không cho | Inspect publish host IP và chính sách inbound |
| Service thành public ngoài ý muốn | `-p HOSTPORT:PORT` bind rộng | Chỉ bind `127.0.0.1` hoặc thiết kế ingress kiểm soát |
| `docker compose restart` không áp dụng cổng mới | Container cũ không được recreate theo config | `docker compose config`, up/recreate có kiểm soát |
| Tự đặt IP container rồi IP thay đổi | Container recreate cấp endpoint mới | Dùng DNS service name |
| Hai services dùng cùng host port | Cổng host bị chiếm/xung đột | Chọn host port khác, tránh publish service nội bộ |
| Container nhiều networks gọi không đúng đường | Nhiều routes/gateway, network selection hoặc DNS aliases | Inspect endpoint, routes, policies |
| `--network none` không có Internet | Chủ đích không có network ngoài loopback | Chọn mode phù hợp nhu cầu, không tắt bảo vệ tùy tiện |
| Lỗi chỉ trên Docker Desktop/remote Engine | VM forwarding, context và host filesystem/network khác Linux native | Xác minh daemon endpoint và cơ chế Desktop/VM |

### 15.3. Quy trình chẩn đoán năm câu hỏi

1. **Nguồn là ai?** Host, container, máy bên ngoài hay trình duyệt trên laptop?
2. **Đích là ai?** Một container cùng network, Docker host hay service Internet?
3. **Tên/IP đang resolve tới đâu?** `localhost` của namespace nào; tên service có trong network không?
4. **Port đang dùng là port nào?** Cổng **bên trong container** hay **host published port**; TCP hay UDP?
5. **Đường đi bị chặn ở đâu?** Process chưa listen, DNS, route/NAT, firewall/security group, TLS hoặc authentication?

Sau năm câu hỏi, mới quyết định sửa Dockerfile, cấu hình `ports`, network attachment, host listener hay ứng dụng. Không dùng `--privileged`, `--network host` hoặc tắt firewall như một mẹo “sửa mọi lỗi mạng”.

## 16. Bảo mật khi mở mạng container

Các network constructs chủ yếu tạo **khả năng kết nối**. Chúng không tự chứng minh một service đã an toàn.

### Nguyên tắc giảm bề mặt tấn công

- **Chỉ publish ingress cần thiết.** Database, cache và admin API thường không cần cổng host public.
- **Ưu tiên bind host loopback** cho dịch vụ chỉ phục vụ tooling trên host; cần xem thêm chính sách firewall, version Engine và topology.
- **Dùng user-defined networks theo trust boundaries.** Không attach mọi container vào tất cả networks.
- **Mã hóa và xác thực ở tầng ứng dụng** khi yêu cầu, kể cả service-to-service; không dựa chỉ vào DNS name hoặc network alias.
- **Giới hạn egress** với firewall, network policy, proxy hoặc kiến trúc mạng thích hợp. Một container không publish port vẫn có thể chủ động kết nối ra ngoài.
- **Không hardcode secret** vào URL, Dockerfile `ENV`/`ARG` hoặc log; dùng secret management.
- **Tránh đặc quyền Docker socket/host mode** cho workload không tin cậy; truy cập Docker daemon có thể dẫn tới đặc quyền lớn trên host.
- **Theo dõi logs và flow telemetry**; phân biệt lỗi network với lỗi app/TLS để có phản ứng đúng.
- **Ghi rõ Docker context và host IP** trong runbook/CI, tránh publish hoặc thao tác trên daemon nhầm.
- **Kiểm tra quyền của firewall và cloud security groups** cùng cấu hình Docker Engine: Docker có thể quản lý quy tắc chuyển tiếp riêng; không suy luận một cấu hình firewall host đơn giản đã chặn tất cả published ports.

### Nhận diện rủi ro khác giữa các môi trường

Trên một host Linux native, container bridge và host firewall thường tương tác với kernel networking trực tiếp. Trên Docker Desktop, Engine chạy trong VM và Desktop có port-forwarding/file-sharing riêng. Trong rootless Docker, user-mode networking và quy tắc publish port có thể khác. Trên Swarm overlay, ingress/routing mesh có cơ chế riêng.

Vì vậy không nên sao chép cấu hình `-p` hoặc network driver từ môi trường dev sang production mà không **kiểm tra đường đi packet và quyền truy cập thực tế**.

## 17. Checklist thiết kế mô hình giao tiếp cho production

| Câu hỏi | Tiêu chí cần có |
| --- | --- |
| Service nào phải gọi service nào? | Sơ đồ luồng ingress/egress và cổng nội bộ |
| Container đang dùng network driver nào? | `bridge`, `host`, `overlay` hoặc driver khác được xác minh |
| Có user-defined network cho các nhóm dịch vụ? | Tên/alias/service discovery ổn định |
| Container có bind listener đúng interface? | `0.0.0.0` hoặc IP container phù hợp, không vô tình chỉ loopback |
| Cổng nào cần publish lên Docker host? | Ánh xạ hostIP:hostPort:containerPort có chủ đích |
| Dịch vụ nào chỉ cần nội bộ? | Không có host published port không cần thiết |
| Docker Engine chạy ở đâu? | Context/daemon endpoint và host firewall được ghi rõ |
| Container có cần gọi host? | Host gateway/Desktop mechanism, service listen và policy phù hợp |
| Có cần outbound Internet không? | DNS, proxy, NAT/routing, egress policy, CA trust |
| Client từ LAN/Internet đi qua đâu? | Router, firewall, LB/reverse proxy, TLS và authentication |
| Có xử lý container recreate/IP thay đổi? | DNS name, reconnect/retry, readiness/health |
| Kết nối khác network có được thiết kế? | Gateway/proxy hoặc nhiều network attachments có kiểm soát |
| Có kiểm thử trên môi trường đích? | Linux/Windows, ARM/AMD64, Desktop/remote Engine và security settings |
| Có telemetry/chẩn đoán? | Logs, network inspect, kiểm tra DNS/TCP/TLS, tracing |
| Các giới hạn tài nguyên và chính sách dữ liệu? | CPU/RAM, volume, host access, secrets và backup theo nhu cầu |

## 18. Câu hỏi tự kiểm tra

1. Vì sao `localhost:5432` từ API container không tự trỏ tới PostgreSQL container khác?
2. `0.0.0.0` khi ứng dụng listen khác gì IP đích mà client cần dùng?
3. Với container bridge, veth, Linux bridge và host routing tham gia vào đường đi packet như thế nào?
4. Container A có thể gọi B cùng user-defined network bằng cách nào nếu B chưa publish port?
5. Vì sao default `bridge` không tiện cho DNS tên container như user-defined bridge?
6. Cổng nội bộ `8080` và host published port `18080` phải được dùng ở những nơi nào?
7. Dockerfile `EXPOSE 80` có tự làm máy host kết nối được port 80 không?
8. `docker run -p 127.0.0.1:18080:80` khác gì `-p 18080:80` về phạm vi bind?
9. Vì sao không nên publish database port ra mọi network interface?
10. Nếu Docker CLI đang dùng remote context, `127.0.0.1:18080` được hiểu ở host nào?
11. Container gọi host service qua `host.docker.internal` cần những điều kiện gì trên Desktop và Linux?
12. Vì sao host service chỉ listen `127.0.0.1` có thể không nhận kết nối từ container bridge qua gateway?
13. Một container ra Internet được nhưng client ngoài không gọi vào: điều đó có bất thường không?
14. DNS resolve được nhưng TCP bị `connection refused`: cần chẩn đoán những gì?
15. Docker `bridge`, `host`, `none` và `overlay` khác nhau về mô hình kết nối ra sao?
16. Vì sao gắn một API vào cả `public-net` và `data-net` có thể hữu ích nhưng vẫn tạo rủi ro?
17. Trong Compose, `ports` và `expose` có vai trò khác nhau như thế nào?
18. Khi Compose recreate, vì sao không nên phụ thuộc vào IP cố định của service?
19. Trong ví dụ Nginx, vì sao container cùng network gọi `http://net-lab-published:80` thay vì `:18080`?
20. Ba loại nguyên nhân khiến HTTPS thất bại ngoài route/NAT là gì?
21. Vì sao Docker Desktop, remote Engine và rootless Docker có thể cho kết quả network khác nhau?
22. Các bước xác minh nào cần làm trước khi công bố một cổng service ra LAN/Internet?

**Ghi nhớ:** Hãy bắt đầu từ **hướng giao tiếp** và **network namespace**. **Container → container cùng user-defined network** thường dùng **tên DNS và cổng nội bộ**, không cần publish. **Host hoặc client ngoài → container** trên bridge thường đi qua **host published port**, với phạm vi phụ thuộc host IP, firewall và routing. **Container → host** không dùng `localhost` của container như địa chỉ host; **container → Internet** thường đi qua route/NAT và không cần `-p`. Compose, Docker Desktop, remote Engine, network driver và chính sách bảo mật có thể thay đổi đường đi thực tế. Muốn xử lý lỗi chính xác, cần kiểm tra **nguồn, đích, DNS, cổng, route và process đang listen** thay vì chỉ thêm `-p` hoặc tắt firewall.
