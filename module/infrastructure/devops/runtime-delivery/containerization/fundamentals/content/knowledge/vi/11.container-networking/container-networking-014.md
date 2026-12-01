# Quan hệ giữa port publishing, firewall của host và phạm vi truy cập

Trong chương **Mạng container, DNS và công bố dịch vụ**, module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi một ứng dụng trong container cần được truy cập từ host hoặc mạng bên ngoài, Docker có thể publish cổng container lên một địa chỉ và cổng của host.

Port publishing quyết định điểm tiếp nhận kết nối trên host và cách chuyển tiếp lưu lượng tới container. Firewall của host quyết định lưu lượng nào được phép đi qua các interface và chain xử lý. Phạm vi truy cập cuối cùng còn phụ thuộc địa chỉ host được bind, route, firewall bên ngoài, nền tảng mạng và việc ứng dụng có thực sự lắng nghe trên cổng container hay không.

Một cấu hình `-p 8080:80` thường làm cổng host 8080 có thể tiếp nhận kết nối trên các địa chỉ host phù hợp, trong khi `-p 127.0.0.1:8080:80` giới hạn điểm publish vào loopback host. Hiểu khác biệt này giúp tránh vô tình đưa dịch vụ nội bộ ra mạng công cộng.

## 1. Port publishing là gì?

Port publishing ánh xạ một cổng trên host tới một cổng trong container. Với Docker bridge networking trên Linux, Docker thường thiết lập rule DNAT và các rule forwarding cần thiết; tùy cấu hình, có thể có userland proxy tham gia.

Cú pháp tổng quát:

```bash
docker run -p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL] IMAGE
```

Ví dụ:

```bash
docker run -d \
  --name web \
  -p 127.0.0.1:8080:80/tcp \
  nginx:alpine
```

Lệnh trên yêu cầu Docker publish cổng TCP 80 của container tại địa chỉ loopback IPv4 của host, cổng 8080. Client trên host có thể truy cập `http://127.0.0.1:8080`; máy khác trong mạng không thể dùng địa chỉ loopback của host để truy cập dịch vụ.

Nếu bỏ `HOST_IP`:

```bash
docker run -d --name web -p 8080:80 nginx:alpine
```

Docker mặc định publish trên các địa chỉ host phù hợp, thường là `0.0.0.0` cho IPv4 và có thể cả `::` khi IPv6 được bật/cấu hình. Điều đó có thể làm dịch vụ tiếp cận được từ nhiều interface của host, bao gồm interface nối mạng LAN hoặc Internet, tùy route và firewall.

### Các thành phần của port mapping

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Host IP | `127.0.0.1` | Địa chỉ trên host nơi cổng được bind/publish |
| Host port | `8080` | Cổng client kết nối vào host |
| Container port | `80` | Cổng ứng dụng lắng nghe bên trong container |
| Protocol | `tcp` hoặc `udp` | Loại lưu lượng được publish; mặc định thường là TCP |
| Image/container | `nginx:alpine` | Image tạo container có ứng dụng nhận kết nối |

Host port và container port có thể khác nhau. Nhiều container có thể cùng lắng nghe cổng 80 trong network namespace riêng, nhưng không thể cùng bind một cặp địa chỉ/cổng/protocol trên cùng host IP nếu mapping bị xung đột.

## 2. Phạm vi truy cập bắt đầu từ địa chỉ bind trên host

Địa chỉ host trong `-p` là yếu tố quan trọng để giới hạn nơi client có thể kết nối. Một số dạng thường gặp:

| Cấu hình | Phạm vi bind dự kiến | Trường hợp sử dụng |
| --- | --- | --- |
| `-p 127.0.0.1:8080:80` | Loopback IPv4 của host | Chỉ truy cập từ host, reverse proxy cục bộ hoặc lab |
| `-p 192.0.2.10:8080:80` | Địa chỉ IPv4 cụ thể của host | Chỉ nhận trên interface mang địa chỉ đó |
| `-p 0.0.0.0:8080:80` | Tất cả interface IPv4 của host | Dịch vụ cần nhận từ nhiều mạng; cần firewall phù hợp |
| `-p '[::1]:8080:80'` | Loopback IPv6 của host | Chỉ truy cập cục bộ qua IPv6 |
| `-p '[::]:8080:80'` | Tất cả interface IPv6 của host | Dịch vụ IPv6 rộng; cần kiểm soát firewall |
| `-p 8080:80` | Mặc định của engine/nền tảng | Thuận tiện nhưng phải kiểm tra phạm vi thực tế |

Địa chỉ `192.0.2.10` trong bảng thuộc dải dành cho tài liệu, chỉ là ví dụ. Hãy thay bằng địa chỉ thật của interface host khi cấu hình.

### Loopback host và loopback container khác nhau

`127.0.0.1` bên trong container là loopback của network namespace container. `127.0.0.1` trong lệnh `-p` là loopback của host. Hai địa chỉ này thuộc hai network namespace khác nhau.

Ứng dụng bên trong container thường phải bind vào `0.0.0.0:80` hoặc IP interface container để nhận gói được chuyển tiếp từ bridge. Nếu ứng dụng chỉ bind `127.0.0.1:80` bên trong container, DNAT tới IP container không tự làm ứng dụng nhận được kết nối.

### Vì sao nên chỉ định host IP rõ ràng?

Nếu một service chỉ dành cho reverse proxy chạy trên cùng host, publish vào `127.0.0.1` giúp giới hạn điểm tiếp nhận. Nếu service cần được truy cập từ một mạng quản trị, có thể bind vào địa chỉ interface quản trị cụ thể và kết hợp firewall. Chỉ bind `0.0.0.0` khi thật sự cần nhận trên mọi interface IPv4 và đã có chính sách lọc phù hợp.

Không nên suy ra phạm vi truy cập chỉ từ việc lệnh `docker run` thành công. Hãy kiểm tra port mapping thực tế, địa chỉ interface host, route và firewall ở mọi lớp.

## 3. Luồng gói tin khi client truy cập cổng đã publish

Giả sử container web có IP `172.20.0.2`, ứng dụng lắng nghe TCP cổng 80. Host publish `127.0.0.1:8080` tới cổng 80 của container:

```bash
docker run -d \
  --name web \
  --network app-net \
  -p 127.0.0.1:8080:80 \
  nginx:alpine
```

Client trên host gửi kết nối tới `127.0.0.1:8080`. Trong bridge networking trên Linux, luồng thường đi qua các bước:

1. Client tạo socket và gửi gói tới địa chỉ host `127.0.0.1`, cổng 8080.
2. Cơ chế publish port nhận kết nối theo địa chỉ/cổng đã cấu hình.
3. Rule DNAT hoặc userland proxy chuyển tiếp kết nối tới IP container `172.20.0.2`, cổng 80.
4. Gói được chuyển qua bridge và veth tới network namespace container.
5. Socket của ứng dụng trong container nhận kết nối nếu đang lắng nghe đúng địa chỉ, cổng và protocol.
6. Gói phản hồi quay về theo trạng thái kết nối và cơ chế NAT/proxy tương ứng.

```mermaid
flowchart LR
    A[Client] --> B[Host IP:8080]
    B --> C[Port publishing]
    C --> D[DNAT hoặc userland proxy]
    D --> E[Host routing / firewall]
    E --> F[Bridge]
    F --> G[Veth]
    G --> H[Container IP:80]
    H --> I[Socket ứng dụng]
```

Đường đi chi tiết phụ thuộc Docker Engine, backend firewall, userland proxy, IPv4/IPv6 và nền tảng. Với Docker Desktop, gói tin có thể đi qua Linux VM; với rootless networking, user-space network stack có thể thay đổi đường đi.

## 4. Firewall của host tham gia ở đâu?

Firewall kiểm soát lưu lượng theo interface, địa chỉ nguồn/đích, cổng, protocol và trạng thái kết nối. Cần phân biệt lưu lượng tới một dịch vụ chạy trực tiếp trên host với lưu lượng được publish tới container.

- Kết nối tới daemon hoặc service chạy trên host thường được xử lý qua đường input của host firewall.
- Kết nối được DNAT/forward tới container thường đi qua đường forward/routing của kernel, không đơn giản chỉ là một kết nối tới socket local của host.
- Lưu lượng giữa các container cùng bridge có thể đi qua datapath bridge và chính sách forwarding tương ứng.

Vì port publishing có thể chuyển lưu lượng vào đường forward trước khi tới container, rule chỉ lọc chain INPUT có thể không kiểm soát được mọi cổng Docker đã publish. Cần hiểu cách firewall frontend và Docker backend được tích hợp trên host.

### Docker và iptables

Trên Linux, Docker Engine có thể tạo các chain và rule iptables phục vụ NAT, port publishing và forwarding. Với backend iptables, chain `DOCKER-USER` được cung cấp làm điểm để quản trị viên thêm chính sách lọc cho lưu lượng được chuyển tiếp tới container trước các rule chấp nhận do Docker quản lý.

Kiểm tra các chain liên quan:

```bash
sudo iptables -S
sudo iptables -t nat -S
sudo iptables -S DOCKER-USER
sudo iptables -S FORWARD
```

`DOCKER-USER` là điểm mở rộng dành cho chính sách người quản trị khi Docker dùng backend iptables. Không nên xóa hoặc flush các chain do Docker tạo để cố sửa một cổng; việc đó có thể làm hỏng port publishing hoặc kết nối của nhiều container.

Lưu ý rằng tại `DOCKER-USER`, gói đã trải qua DNAT trong đường đi thông thường. Vì vậy, rule có thể nhìn thấy địa chỉ IP và cổng container thay vì host port ban đầu. Nếu cần lọc theo host port gốc, phải dùng conntrack match phù hợp và xác minh thứ tự xử lý.

### Docker và nftables

Một số phiên bản/cấu hình Docker có backend nftables. Trong trường hợp này, không nên giả định chain `DOCKER-USER` tồn tại. Cần xem ruleset thực tế:

```bash
sudo nft list ruleset
```

Chính sách bổ sung nên được triển khai trong table/chain do quản trị viên sở hữu, với hook và priority được chọn có chủ đích để rule chạy đúng thời điểm trong packet path. Tránh tạo rule tùy tiện có cùng hook nhưng priority không rõ ràng; thứ tự giữa các base chain có thể ảnh hưởng kết quả lọc.

### UFW và các frontend firewall

UFW là frontend cấu hình firewall phổ biến trên Ubuntu. Tuy nhiên, với Docker trên Linux, rule DNAT và forwarding có thể khiến lưu lượng tới published port không đi qua đường INPUT mà UFW thường quản lý. Do đó, chỉ thêm `ufw deny 8080/tcp` không phải lúc nào cũng đủ để chặn cổng đã publish.

Trước khi dựa vào UFW, firewalld hoặc công cụ tương tự, hãy xác minh rule thực tế trong iptables/nftables và kiểm tra từ một máy khác trong đúng phạm vi mạng. Dùng cơ chế tích hợp phù hợp với phiên bản Docker và firewall của host; không giả định frontend tự động hiểu mọi rule Docker tạo.

## 5. Giới hạn nguồn truy cập bằng firewall

Giả sử một API chỉ được phép nhận kết nối từ subnet quản trị `192.0.2.0/24`. Cần xác định:

- Host interface nhận lưu lượng từ mạng quản trị.
- Bridge/interface nối tới container.
- Host port được publish và container port sau DNAT.
- Backend firewall đang dùng là iptables hay nftables.
- Có rule khác cho phép hoặc chặn gói trước/sau rule dự kiến hay không.

Với Docker dùng backend iptables, có thể thêm chính sách trong `DOCKER-USER`. Ví dụ dưới đây minh họa ý tưởng: cho phép nguồn thuộc subnet quản trị tới container port 8080, sau đó chặn nguồn khác tới cùng dịch vụ. Thay interface, bridge, subnet và port bằng giá trị thực:

```bash
# Cho phép subnet quản trị tới cổng ứng dụng trong container
sudo iptables -I DOCKER-USER 1 \
  -i <wan-or-admin-interface> -o <docker-bridge> \
  -p tcp -s 192.0.2.0/24 --dport 8080 -j ACCEPT

# Chặn các nguồn khác tới cùng cổng container qua đường forward này
sudo iptables -I DOCKER-USER 2 \
  -i <wan-or-admin-interface> -o <docker-bridge> \
  -p tcp --dport 8080 -j DROP
```

Ví dụ chỉ mang tính minh họa cho backend iptables và thứ tự rule trong chain; cần xác nhận gói thực tế có đi qua interface/bridge đã chọn và destination port sau DNAT có đúng là 8080. Trong một hệ thống có nhiều dịch vụ hoặc nhiều đường mạng, nên giới hạn thêm địa chỉ đích container, interface, protocol và trạng thái kết nối để tránh ảnh hưởng workload khác. Thiết kế rule phải tính đến traffic đã established, các mạng nội bộ được phép và thứ tự với rule hiện có.

Nếu Docker dùng nftables backend, hãy tạo chính sách nftables theo kiến trúc hook/priority phù hợp thay vì cố dùng `DOCKER-USER`. Cần kiểm thử rule trong môi trường staging và lưu cấu hình firewall bền vững theo công cụ quản lý của host.

### Firewall có nhiều lớp

Một dịch vụ có thể chịu tác động của nhiều lớp lọc:

1. Firewall trên router hoặc network gateway.
2. Cloud security group hoặc network ACL nếu host chạy trên cloud.
3. Firewall của host Linux.
4. Rule do Docker tạo cho bridge, NAT và forwarding.
5. Firewall hoặc policy bên trong network namespace (nếu được cấu hình).
6. Chính sách ở reverse proxy, service mesh hoặc ứng dụng.

Một rule cho phép ở một lớp không vượt qua được rule chặn ở lớp khác. Ngược lại, chỉ cấu hình firewall host không bảo đảm dịch vụ an toàn nếu security group hoặc router vẫn cho phép truy cập ngoài dự kiến qua đường khác.

## 6. `EXPOSE`, `-p`, `-P` và `ports` trong Compose

Các cấu hình liên quan đến cổng có vai trò khác nhau:

| Cấu hình | Tác dụng | Có publish host port không? |
| --- | --- | --- |
| Dockerfile `EXPOSE 80` | Ghi metadata cổng ứng dụng dự kiến sử dụng | Không |
| `docker run -p 8080:80` | Publish host 8080 tới container 80 | Có |
| `docker run -P` | Publish các cổng được expose lên host port tự chọn | Có |
| Compose `expose: ["80"]` | Mô tả cổng nội bộ cho service/network | Không publish ra host |
| Compose `ports: ["8080:80"]` | Publish host port tới container port | Có |

Ví dụ Compose chỉ cho service khác trong cùng project truy cập API:

```yaml
services:
  api:
    image: orders-api:1.0
    expose:
      - "8080"

  proxy:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
```

Ở đây `api` không publish cổng ra host; `proxy` publish cổng 8080 chỉ trên loopback host. Proxy có thể kết nối tới `api:8080` qua network Compose. `expose` không phải firewall rule và không giới hạn truy cập giữa các container cùng network.

Ví dụ publish cổng API trên mọi interface IPv4:

```yaml
services:
  api:
    image: orders-api:1.0
    ports:
      - "0.0.0.0:8080:8080/tcp"
```

Với cấu hình này, cần firewall phù hợp để giới hạn nguồn truy cập. Nếu không cần public trực tiếp, hãy bind vào loopback hoặc interface riêng và để reverse proxy/gateway kiểm soát truy cập.

## 7. Publish port trên IPv4 và IPv6

IPv4 và IPv6 có địa chỉ bind và đường đi riêng. Một host có thể publish cùng một dịch vụ trên cả hai họ địa chỉ, nhưng phải kiểm tra Docker daemon, network, kernel và firewall đã bật IPv6 phù hợp.

Ví dụ bind loopback IPv6:

```bash
docker run -d \
  --name web-v6-local \
  -p '[::1]:8080:80/tcp' \
  nginx:alpine
```

Ví dụ bind tất cả interface IPv6:

```bash
docker run -d \
  --name web-v6 \
  -p '[::]:8080:80/tcp' \
  nginx:alpine
```

Địa chỉ IPv6 trong cú pháp CLI cần đặt trong dấu ngoặc vuông để phân tách phần địa chỉ với dấu hai chấm của cổng. Bind vào `::` có thể mở dịch vụ trên nhiều interface IPv6; cần firewall IPv6 riêng, không giả định rule IPv4 tự bảo vệ IPv6.

Trong một số cấu hình, Docker có thể dùng IPv6 host address rồi chuyển tiếp tới IPv4 container thông qua cơ chế được hỗ trợ. Hành vi cụ thể phụ thuộc cấu hình daemon và network. Hãy kiểm tra `docker port`, `docker inspect`, `ip -6 address`, `ip -6 route` và ruleset IPv6 trên host.

## 8. Kiểm tra phạm vi publish thực tế

Không nên chỉ dựa vào Dockerfile hoặc file Compose để kết luận dịch vụ đang mở ở đâu. Sau khi tạo container, kiểm tra trạng thái thực tế.

### Xem port mapping

```bash
docker port web
docker inspect web --format '{{json .NetworkSettings.Ports}}'
```

Kết quả cho biết host IP, host port và container port mà Docker ghi nhận. Với Compose:

```bash
docker compose ps
docker compose port api 8080
docker compose config
```

`docker compose config` cho biết cấu hình sau khi nội suy biến và merge file. Tuy nhiên, để biết container đang chạy với mapping nào, vẫn cần kiểm tra container thực tế.

### Xem địa chỉ bind trên host

```bash
ss -lntup
ip -br address
```

Với cấu hình NAT thuần, không phải lúc nào cũng có tiến trình proxy xuất hiện trong `ss` cho mọi published port; rule NAT có thể thực hiện chuyển tiếp ở kernel. Vì vậy, cần kết hợp `docker port`, `iptables`/`nftables` và thử kết nối từ đúng vị trí client.

### Xem firewall và forwarding

```bash
sudo iptables -t nat -S
sudo iptables -S FORWARD
sudo iptables -S DOCKER-USER
sudo nft list ruleset
```

Một số lệnh sẽ báo không tìm thấy chain nếu host dùng backend khác hoặc Docker chưa tạo chain tương ứng. Đó là lý do cần xác định backend đang hoạt động trước khi áp dụng hướng dẫn cụ thể.

### Thử từ nhiều vị trí

Kiểm tra từ các điểm khác nhau để xác định phạm vi:

```bash
# Trên chính host
curl -v http://127.0.0.1:8080/

# Từ một máy khác trong LAN, thay bằng IP host thật
curl -v http://<host-lan-ip>:8080/

# Từ một máy ở mạng ngoài, chỉ thực hiện khi được phép kiểm thử
curl -v --connect-timeout 5 http://<public-host-ip>:8080/
```

Nếu chỉ host truy cập được, có thể port đang bind loopback hoặc firewall chặn mạng khác. Nếu LAN truy cập được nhưng Internet không truy cập được, kiểm tra router, NAT gateway, cloud security group và firewall upstream. Nếu mọi nơi đều không truy cập được, kiểm tra ứng dụng, container port, mapping và firewall host.

## 9. Giới hạn phạm vi bằng reverse proxy

Trong nhiều hệ thống, chỉ reverse proxy cần được publish ra host; các service backend chỉ cần tham gia user-defined bridge network. Ví dụ:

```yaml
services:
  proxy:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - frontend
      - backend

  api:
    image: orders-api:1.0
    expose:
      - "8080"
    networks:
      - backend

  db:
    image: postgres:16
    networks:
      - backend

networks:
  frontend:
  backend:
```

Trong ví dụ lab, proxy chỉ publish trên loopback host. API và database không publish cổng host. Proxy truy cập API qua DNS service `api` trên network `backend`; API truy cập database qua service `db`.

Trong production, có thể bind reverse proxy vào địa chỉ interface cần public và để load balancer hoặc firewall ngoài kiểm soát nguồn truy cập. Database thường không cần publish ra host nếu chỉ backend cần truy cập. Tách network theo vai trò giúp giảm bề mặt tiếp xúc, nhưng cần thiết kế policy mạng phù hợp vì các service cùng network vẫn có thể kết nối theo khả năng của chúng.

## 10. Khác biệt theo network mode và nền tảng

Port publishing và firewall integration không giống nhau trong mọi network mode:

| Môi trường | Hành vi liên quan |
| --- | --- |
| Linux bridge rootful | Docker thường tạo NAT/forward rules và tích hợp firewall host |
| Host network trên Linux | Container dùng network namespace của host; không cần port mapping bridge thông thường và `-p` không có tác dụng như bridge mode |
| None network | Không có kết nối mạng ngoài mặc định để publish theo cách bridge thông thường |
| Rootless Docker | Có thể dùng user-space networking; mapping và firewall có thể không đi qua cùng rule datapath của rootful Docker |
| Docker Desktop | Engine chạy trong Linux VM; host firewall và lớp chuyển tiếp Desktop cùng ảnh hưởng kết nối |
| Overlay network | Lưu lượng có thể đi qua encapsulation và policy của nhiều host; published port có thể do ingress/routing mesh xử lý tùy hệ thống |

Khi dùng `--network host` trên Linux, ứng dụng bind trực tiếp vào network namespace của host. Cổng có thể xung đột với service khác và firewall host xử lý như lưu lượng của host. Port publishing kiểu `-p` không tạo ánh xạ bridge thông thường trong host mode.

Trên Docker Desktop, bind vào `127.0.0.1` hoặc `0.0.0.0` được xử lý qua lớp mạng của Desktop và Linux VM. Không nên suy luận mọi chi tiết iptables bên trong VM từ firewall trên Windows/macOS host. Hãy kiểm tra tài liệu và công cụ chẩn đoán của đúng nền tảng.

## 11. Một số rủi ro bảo mật khi publish port

Publish port có thể làm dịch vụ tiếp cận được từ mạng rộng hơn dự kiến. Những rủi ro thường gặp:

- Publish mọi interface trong khi chỉ cần truy cập nội bộ.
- Publish database hoặc dashboard quản trị trực tiếp ra Internet.
- Chỉ cấu hình UFW INPUT nhưng không kiểm soát đường FORWARD/DNAT của Docker.
- Chỉ lọc IPv4 nhưng bỏ quên IPv6.
- Cho phép toàn bộ subnet không tin cậy tới cổng quản trị.
- Dùng reverse proxy nhưng backend vẫn publish công khai song song.
- Không kiểm tra firewall/router/cloud security group bên ngoài host.

Biện pháp giảm rủi ro:

1. Chỉ publish các cổng cần thiết.
2. Bind vào loopback hoặc địa chỉ interface cụ thể khi không cần public.
3. Giữ backend và database trong network nội bộ, chỉ publish reverse proxy/gateway.
4. Áp dụng firewall ở đúng hook/chain của backend Docker đang dùng.
5. Kiểm tra cả IPv4 và IPv6.
6. Giới hạn nguồn truy cập tới dashboard, API quản trị và endpoint nhạy cảm.
7. Xác minh từ host, LAN và mạng ngoài theo phạm vi được phép.
8. Theo dõi log firewall và log ứng dụng; định kỳ rà soát các published port không còn cần.

## 12. Ví dụ thực hành: chỉ cho phép truy cập từ host

Tạo container web chỉ publish trên loopback host:

```bash
docker run -d \
  --name web-local \
  -p 127.0.0.1:8088:80 \
  nginx:alpine
```

Kiểm tra trên host:

```bash
curl -I http://127.0.0.1:8088/
docker port web-local
```

Từ một máy khác trong LAN, thử truy cập `http://<host-lan-ip>:8088`. Kết nối không nên tới được dịch vụ qua bind loopback host. Nếu có đường truy cập khác, hãy kiểm tra xem một container/service khác có publish cùng dịch vụ trên địa chỉ khác hay không, hoặc có reverse proxy đang chuyển tiếp.

Xóa container:

```bash
docker rm -f web-local
```

## 13. Ví dụ thực hành: publish cho LAN với firewall giới hạn nguồn

Giả sử host có interface quản trị và API cần nhận kết nối từ subnet quản trị. Quy trình an toàn:

1. Xác định host IP của interface quản trị và bridge của container.
2. Publish vào địa chỉ host cụ thể thay vì tất cả interface:

```bash
docker run -d \
  --name admin-api \
  -p 192.0.2.10:8443:8443 \
  admin-api:1.0
```

3. Cấu hình firewall host để chỉ cho subnet quản trị truy cập port được publish, dùng cơ chế tương thích với backend Docker.
4. Nếu host chạy trên cloud, kiểm tra security group/network ACL để chỉ cho nguồn quản trị cần thiết.
5. Kiểm thử từ một máy trong subnet được phép và một máy ngoài subnet.
6. Kiểm tra rule IPv6 nếu host có publish IPv6 hoặc có đường IPv6 tới dịch vụ.

Địa chỉ `192.0.2.10` và subnet quản trị trong ví dụ cần thay bằng địa chỉ thực. Nếu host IP không tồn tại trên máy, Docker có thể từ chối tạo mapping. Hãy xác nhận địa chỉ trước khi triển khai.

## 14. Chẩn đoán lỗi truy cập

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Host truy cập được, máy khác không truy cập được | Bind loopback hoặc firewall chặn nguồn ngoài | `docker port`, host IP, firewall rules |
| Không truy cập được từ host | App không lắng nghe, sai container port hoặc mapping | `ss` trong container, `docker inspect`, log app |
| Publish port nhưng không thấy listener trong `ss` host | DNAT thực hiện trong kernel, không có proxy socket | Kiểm tra NAT rules và `docker port` |
| UFW báo deny nhưng port vẫn truy cập được | Gói publish đi qua FORWARD/DNAT thay vì INPUT | Xác minh iptables/nftables và Docker integration |
| IPv4 bị chặn nhưng IPv6 vẫn vào được | Firewall chỉ áp dụng cho IPv4 hoặc publish IPv6 riêng | `ip6tables`/`nft`, `ip -6 address`, port mapping |
| LAN truy cập được nhưng Internet không vào được | Router NAT, cloud security group hoặc upstream firewall | Kiểm tra gateway và lớp firewall ngoài host |
| Chỉ một số client kết nối được | ACL theo nguồn, route bất đối xứng hoặc policy upstream | Capture gói và đối chiếu source IP |
| Port mapping lỗi khi khởi động | Host port đã được tiến trình/container khác sử dụng hoặc host IP sai | `ss -lntup`, `docker ps`, `ip address` |

Các bước kiểm tra tối thiểu:

```bash
docker port admin-api
docker inspect admin-api --format '{{json .NetworkSettings.Ports}}'
docker exec admin-api ss -lntup
sudo iptables -t nat -S
sudo iptables -S DOCKER-USER
sudo nft list ruleset
```

Chạy các lệnh phù hợp với backend thực tế. Nếu container image không có `ss`, dùng container chẩn đoán trong cùng network namespace hoặc `nsenter`. Không sửa firewall trong lúc chưa xác định đường đi gói tin; ghi lại ruleset trước khi thay đổi.

## 15. Checklist trước khi công bố dịch vụ

| Câu hỏi | Xác nhận |
| --- | --- |
| Dịch vụ có thật sự cần truy cập từ host/mạng ngoài không? | Chỉ publish khi có nhu cầu |
| Host IP nào cần bind? | Loopback, interface quản trị hay mọi interface |
| Container app lắng nghe trên địa chỉ/cổng nào? | Đúng protocol, port và bind address |
| Host port có bị xung đột không? | Kiểm tra socket và mapping hiện tại |
| Firewall backend nào đang dùng? | iptables, nftables hoặc tích hợp nền tảng |
| Rule lọc nằm ở đúng đường đi chưa? | Phân biệt INPUT với FORWARD/DNAT |
| Có giới hạn nguồn truy cập không? | CIDR, interface và protocol rõ ràng |
| IPv6 có được publish không? | Kiểm tra mapping và firewall IPv6 |
| Router/cloud firewall có cho phép không? | Đồng bộ policy ngoài host |
| Có cần reverse proxy không? | Ưu tiên chỉ publish gateway cần thiết |
| Đã thử từ nhiều vị trí chưa? | Host, LAN và mạng ngoài theo phạm vi cho phép |
| Có thể gỡ publish khi không cần nữa không? | Có quy trình rà soát và dọn dẹp |

## Những ngộ nhận thường gặp

**“`-p 8080:80` chỉ mở cổng trên localhost.”** Khi không chỉ định host IP, Docker thường publish trên các địa chỉ host rộng hơn, không chỉ loopback. Hãy chỉ rõ `127.0.0.1` hoặc địa chỉ interface cần dùng khi muốn giới hạn.

**“`EXPOSE` mở firewall và publish cổng.”** `EXPOSE` chỉ là metadata image. Cần `-p` hoặc Compose `ports` để publish host port.

**“Chặn port trong UFW INPUT luôn chặn Docker published port.”** Lưu lượng publish thường được DNAT và chuyển tiếp qua đường FORWARD. Cần kiểm tra backend firewall và rule Docker thực tế.

**“`DOCKER-USER` luôn tồn tại.”** Chain này dành cho backend iptables. Với backend nftables hoặc network mode khác, cách tích hợp và điểm mở rộng có thể khác.

**“Publish cổng nghĩa là mọi client đều kết nối được.”** Bind address, route, firewall, security group và ứng dụng đều có thể giới hạn hoặc chặn kết nối.

**“Firewall IPv4 bảo vệ luôn IPv6.”** IPv6 có ruleset và đường đi riêng. Cần kiểm tra cả hai họ địa chỉ.

**“Ứng dụng bind `127.0.0.1` trong container vẫn nhận được DNAT tới IP container.”** Loopback container không phải interface `eth0`. Ứng dụng thường cần bind `0.0.0.0` hoặc IP container để nhận lưu lượng được chuyển tiếp.

## Kết luận

Port publishing tạo điểm truy cập từ host tới cổng của container. Host IP trong mapping xác định interface/địa chỉ nhận kết nối; bỏ qua host IP thường làm dịch vụ được publish rộng hơn loopback. Firewall cần kiểm soát đúng đường đi của gói, đặc biệt vì lưu lượng Docker publish trên Linux thường đi qua DNAT và FORWARD thay vì chỉ qua INPUT. Backend iptables có `DOCKER-USER` để bổ sung chính sách; backend nftables cần cách tích hợp tương ứng.

Trước khi công bố dịch vụ, hãy xác định rõ client nào cần truy cập, bind cổng vào địa chỉ host phù hợp, kiểm tra ứng dụng lắng nghe đúng interface trong container, giới hạn nguồn bằng firewall ở host và các lớp mạng bên ngoài, rồi xác minh từ nhiều vị trí. Chỉ publish gateway cần thiết, giữ backend nội bộ và kiểm tra riêng IPv4/IPv6. Cách làm này giúp kiểm soát phạm vi truy cập thay vì vô tình biến mọi cổng ứng dụng thành dịch vụ công khai.
