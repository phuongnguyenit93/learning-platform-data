# NAT, tường lửa và ảnh hưởng đến đường đi của yêu cầu

## Mục tiêu và bối cảnh

Trong chương **Cổng và kết nối** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, việc container chạy ổn định chưa đủ: ứng dụng còn phải **nhận được yêu cầu đúng địa chỉ/cổng**, phản hồi được về client, truy cập các dịch vụ phụ thuộc và tuân thủ chính sách bảo mật mạng. Docker Engine tạo bridge networks và có thể thiết lập quy tắc **Network Address Translation (NAT)** cùng **packet filtering** trên host để những luồng lưu lượng đó hoạt động. Nếu hiểu sai đường đi, kỹ sư dễ gặp tình trạng `docker ps` cho thấy `Up` nhưng không gọi được API, mở nhầm cổng database ra mạng ngoài hoặc tự làm hỏng kết nối khi sửa firewall.

Bài học tập trung vào **Docker Engine chạy Linux containers với network driver `bridge`**, đồng thời giải thích giới hạn khi dùng Docker Desktop, rootless Docker, host networking, IPv6 và các backend firewall khác nhau. Phạm vi phù hợp với mục tiêu học Docker Engine, container, mạng, BuildKit, Compose, kiểm soát tài nguyên/bảo mật chuỗi cung ứng và xử lý lỗi khi vận hành.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **container port**, **host port**, `EXPOSE`, `--publish/-p`, `-P`, DNS, routing, firewall và NAT.
2. Mô tả được đường đi **ingress** của yêu cầu vào một published port, gồm các bước DNAT/forward/filter và đường phản hồi.
3. Mô tả được **egress** từ container qua bridge ra mạng ngoài, khi nào cần SNAT/MASQUERADE và conntrack.
4. Giải thích vì sao hai container ở cùng user-defined bridge thường liên lạc qua IP/tên container **không cần publish port**.
5. Hiểu vai trò của các quy tắc Docker quản lý và các điểm áp chính sách như **`DOCKER-USER` với backend iptables**, đồng thời nhận biết khác biệt ở nftables.
6. Thiết lập port binding giới hạn trên loopback và hiểu rủi ro khi dùng `0.0.0.0`, IPv6, direct routing hoặc môi trường có proxy/host forwarding.
7. Kiểm tra `.NetworkSettings.Ports`, `docker port`, `docker network inspect`, listener ứng dụng, firewall/NAT và kết quả `curl` từ đúng nơi phát sinh request.
8. Thiết kế Compose `ports`/`expose`/`networks` cho mô hình frontend–API–database và biết kiểm tra đường đi thật trước khi phát hành.
9. Điều tra lỗi `connection refused`, `timeout`, `no route`, `502`, lỗi DNS và firewall mà không vội mở toàn bộ port hoặc tắt quy tắc bảo vệ.

> **Luận điểm chính:** `-p 127.0.0.1:18088:80` công bố một đường truy cập từ phía host tới port 80 của container, **không đổi** việc ứng dụng trong container thực tế nghe ở đâu. **NAT thay đổi thông tin địa chỉ/cổng của gói tin**, còn **firewall quyết định lưu lượng nào được phép qua**. Hai cơ chế có thể phối hợp nhưng không đồng nghĩa.

## 1. Trước khi nói về NAT: một request đi qua những địa chỉ nào?

Giả sử trên Linux Docker Engine, container `api` thuộc user-defined bridge `app-net`, có IP giả định `172.25.0.4` và ứng dụng lắng nghe `0.0.0.0:8080`. Container được tạo bằng:

```bash
# Minh họa cú pháp; app-net và image phải tồn tại trước.
docker run -d --name api --network app-net \
  -p 127.0.0.1:18088:8080 my-api:1.0
```

Ở đây:

| Thành phần | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| Host bind address | `127.0.0.1` | Địa chỉ mà Docker công bố cổng trên host, theo cấu hình đang dùng |
| Host port | `18088/tcp` | Điểm client trên host có thể yêu cầu |
| Container port | `8080/tcp` | Điểm đến của lưu lượng được chuyển tiếp trong network namespace container |
| Container IP | `172.25.0.4` | IP của endpoint trên bridge, có thể thay khi recreate |
| App listen address | `0.0.0.0:8080` | Tiến trình chấp nhận kết nối tới các địa chỉ phù hợp trong namespace container |
| Host Docker daemon | Host/VM chạy Docker Engine | Nơi cài đặt cơ chế publish/NAT và kết nối với bridge |

Số `172.25.0.4` **chỉ là ví dụ**, không nên hard-code vào ứng dụng. `my-api:1.0` cũng là image giả định. Nếu API chỉ nghe `127.0.0.1:8080` **bên trong container**, Docker publish port không tự chuyển listener sang container IP; request từ ngoài có thể `connection refused` dù `docker ps` hiển thị port mapping.

### 1.1. Những khái niệm rất dễ nhầm

| Khái niệm | Trả lời câu hỏi | Điều nó không làm |
| --- | --- | --- |
| `EXPOSE 8080` trong Dockerfile | Image tác giả dự kiến dùng cổng nào? | Không tự publish port ra host hoặc mở firewall |
| `-p 18088:8080` | Host port nào ánh xạ tới container port nào? | Không khởi động server trong container |
| `-p 127.0.0.1:18088:8080` | Muốn host bind vào địa chỉ nào? | Không thay thế kiểm tra reachability từ mạng ngoài |
| `-P` / `--publish-all` | Tự publish **các cổng được khai báo EXPOSE** tới host ports động | Không có nghĩa tự publish mọi cổng đang lắng nghe |
| DNS | Tên nào phân giải ra IP nào? | Không chứng minh TCP/UDP listener đang hoạt động |
| Routing | Gói cần đi theo interface/next hop nào? | Không nhất thiết cho phép qua firewall |
| DNAT | Đổi địa chỉ/cổng **đích** của gói | Không chứng minh ứng dụng chấp nhận request |
| SNAT/MASQUERADE | Đổi địa chỉ/cổng **nguồn** khi cần | Không đồng nghĩa mã hóa hay xác thực |
| Packet filtering | Cho phép/chặn/chuyển tiếp theo quy tắc | Không thay thế authentication của API |

### 1.2. Một port có hai góc nhìn

```text
Client trên host                 Docker host / VM               Container api
127.0.0.1:18088  ------------->  published port  ------------>  172.25.0.4:8080
       host endpoint               DNAT/proxy?                    listener
```

Dấu `?` nhắc rằng **chi tiết thực thi phụ thuộc Engine và môi trường**: Docker có thể dùng netfilter NAT, userland proxy cho một số tình huống hoặc forwarding của Docker Desktop VM. Trong tài liệu thiết kế, gọi đây là **published port**; khi điều tra Linux bridge native, mới phân tích thêm rules DNAT/conntrack cụ thể.

## 2. NAT là gì, và vì sao Docker cần NAT?

**Network Address Translation** là cơ chế thay địa chỉ IP và/hoặc cổng nguồn/đích trong gói tin tại một điểm xử lý mạng. Trong Docker bridge mặc định trên Linux, container có IP của mạng bridge riêng, chẳng hạn `172.x.y.z`, thường không được định tuyến trực tiếp trên mạng LAN. Docker cấu hình routing và các quy tắc tương ứng để container có thể đi ra ngoài và để host có thể nhận kết nối ở published ports.

### 2.1. DNAT — đổi địa chỉ/cổng đích khi request đi vào

Ví dụ client truy cập `HOST_IP:18088`, còn ứng dụng thật nằm tại `172.25.0.4:8080`:

```text
Trước DNAT:  CLIENT_IP:CLIENT_PORT  -> HOST_IP:18088
Sau DNAT:    CLIENT_IP:CLIENT_PORT  -> 172.25.0.4:8080
```

Đổi đích giúp traffic đi tới endpoint container. Đường phản hồi của kết nối được **connection tracking (conntrack)** ghi nhận để xử lý chuyển đổi địa chỉ ngược lại; client vẫn thấy peer là endpoint mà nó đã gọi.

Không nên kết luận rằng tất cả gói từ mọi nguồn luôn đi qua một DNAT rule giống nhau: gói từ host local, từ mạng ngoài, từ container khác hoặc từ IPv6 có thể đi qua các hooks và cơ chế proxy khác nhau.

### 2.2. SNAT/MASQUERADE — đổi địa chỉ nguồn khi container đi ra ngoài

Nếu container gọi một API Internet bằng IP bridge:

```text
Trước SNAT:  172.25.0.4:EPHEMERAL -> REMOTE_IP:443
Sau SNAT:    HOST_EGRESS_IP:PORT   -> REMOTE_IP:443
```

`MASQUERADE` là cách SNAT phù hợp cho interface có địa chỉ có thể thay đổi. Với chế độ NAT bridge thường gặp, Docker có thể dùng MASQUERADE để phản hồi từ Internet quay về host rồi được chuyển tới container. Tuy nhiên nếu hạ tầng đã định tuyến trực tiếp các subnet container hoặc cấu hình driver khác, cách xử lý có thể khác.

**Không nhầm egress SNAT với ingress DNAT:** publish một port không phải điều kiện để container gọi ra Internet, và container có thể kết nối outbound mà không có cổng nào được publish. Một `--internal` network, firewall/egress policy hoặc route khác có thể thay đổi khả năng outbound.

### 2.3. Stateful NAT và conntrack

Linux conntrack theo dõi các kết nối/luồng tương ứng với 5-tuple (protocol, source IP/port, destination IP/port) cùng trạng thái. Docker/firewall có thể tận dụng conntrack để cho phép lưu lượng phản hồi và đảo NAT.

```mermaid
flowchart LR
  C["Client<br/>198.51.100.20:54000"] -->|"to host:18088"| H["Docker host<br/>DNAT / filtering"]
  H -->|"to 172.25.0.4:8080"| A["Container API"]
  A -->|"response"| H
  H -->|"conntrack reverse mapping"| C
```

Địa chỉ `198.51.100.20` thuộc dải dành cho ví dụ tài liệu, **không phải** client thật. Khi hệ thống nhiều kết nối, conntrack table có giới hạn và có thể ảnh hưởng latency/throughput nếu quá tải; không nên chỉnh sysctl/conntrack limits trên production khi chưa xác định đây là nút thắt.

### 2.4. NAT không phải mã hóa, xác thực hay firewall

NAT có thể khiến địa chỉ nội bộ không lộ trực tiếp ở một số đường truyền, nhưng nó **không xác minh identity**, không kiểm soát được từng API method và không mã hóa dữ liệu. Một cổng đã publish có thể nhận request từ nguồn không mong muốn nếu host/network policy cho phép. Bảo mật vẫn cần TLS, xác thực ứng dụng, firewall, phân đoạn mạng và giới hạn đặc quyền phù hợp.

## 3. Ba đường đi của request cần tách riêng

### 3.1. Luồng A: client bên ngoài tới published port trên host

```mermaid
flowchart TB
  EXT["Client bên ngoài<br/>HOST_IP:18088"] --> NIC["Host NIC, routing"]
  NIC --> NAT["Docker NAT / proxy<br/>đổi đích khi áp dụng"]
  NAT --> FILTER["Packet filtering / forwarding"]
  FILTER --> BR["Bridge interface / veth"]
  BR --> APP["Container:8080<br/>App listen 0.0.0.0"]
  APP --> RETURN["Response: conntrack/return path"]
  RETURN --> EXT
```

Luồng này phụ thuộc đồng thời:

1. Client phân giải được hostname thành host IP phù hợp.
2. Kết nối tới được **host IP:host port** (routing, security group, host firewall).
3. Docker có published port mapping đúng protocol, host address và target port.
4. Các quy tắc NAT/filtering/proxy của host cho phép traffic tới bridge/endpoint.
5. Ứng dụng lắng nghe đúng container IP/port và sẵn sàng phản hồi.
6. Đường quay về và NAT/conntrack hoạt động; giao thức ứng dụng/TLS cũng phù hợp.

Nếu một bước thất bại, thông báo ở client có thể là `connection refused`, `timeout`, lỗi TLS hoặc HTTP 4xx/5xx; cần kiểm tra theo lớp thay vì kết luận “Docker network hỏng”.

### 3.2. Luồng B: container A gọi container B trong cùng bridge

Ví dụ hai container trên user-defined bridge `lab08-net`:

```text
client container  --DNS-->  lab08-web -> container IP
client container  --TCP-->  lab08-web:80
```

Với user-defined bridge Linux thông thường, hai container cùng mạng có thể trao đổi qua **cổng nội bộ** mà không cần `-p`, không cần đi qua host published port và không cần DNAT host-port. Network bridge vẫn chịu rules isolation/firewall của Docker/host.

Nếu client gọi `http://localhost:80` trong container **client**, địa chỉ đó là loopback của chính client, **không phải container web**. Dùng tên container/service và cổng thực tế mà server đang nghe. Đừng dùng host port (`18088`) thay cho container port (`80`) trừ khi chủ đích đi qua published host endpoint.

### 3.3. Luồng C: container gọi dịch vụ ngoài Docker

```text
Container app:EPHEMERAL
   -> container default route -> bridge/veth
   -> host forwarding/filtering
   -> SNAT/MASQUERADE nếu driver/mode yêu cầu
   -> LAN / Internet / external API
```

Luồng này không phụ thuộc `EXPOSE`/`-p`. Nếu chỉ outbound bị lỗi, nên kiểm tra DNS resolver, default route, egress firewall, proxy, TLS trust, VPN và outbound NAT; **mở thêm inbound port không sửa được lỗi egress**.

### 3.4. Host tự truy cập published port

Host gọi `curl http://127.0.0.1:18088/` là **một loại luồng khác** so với một máy LAN gọi `HOST_LAN_IP:18088`. Trên Linux, gói phát sinh từ chính host có thể đi qua netfilter `OUTPUT` hook hoặc userland proxy; gói từ NIC bên ngoài có thể đi qua `PREROUTING`/forwarding. Docker Desktop còn có một lớp forwarding giữa host OS và Linux VM.

Vì vậy: **host-local curl thành công không chứng minh cổng có thể được máy khác truy cập**; ngược lại, remote access bị chặn cũng không chứng minh ứng dụng/container đã chết. Kiểm thử cả nơi phát sinh request thực tế.

## 4. Published ports: host address, protocol và phạm vi tiếp cận

### 4.1. Đọc đúng các dạng `-p`

Docker CLI hỗ trợ cách viết phổ biến:

```bash
# Chỉ minh họa, mỗi lệnh tạo container riêng; không chạy đồng thời cùng port.
docker run --rm -p 18088:80 nginx:alpine
docker run --rm -p 127.0.0.1:18088:80 nginx:alpine
docker run --rm -p 127.0.0.1:18088:80/tcp nginx:alpine
docker run --rm -p 18053:53/udp some-dns-image:tag
```

`some-dns-image:tag` là placeholder, không phải image để chạy nguyên văn. Cú pháp tổng quát:

```text
-p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/tcp|udp|sctp]
```

Nếu không ghi protocol, mặc định thường là **TCP**. Để publish UDP, phải ghi `/udp`; publish TCP không tự mở UDP cùng số cổng. Tính năng SCTP phụ thuộc kernel/Engine và driver phù hợp.

| Cú pháp | Ý nghĩa và lưu ý |
| --- | --- |
| `-p 18088:80` | Host port 18088 → container port 80; host bind address mặc định có thể trên tất cả interfaces |
| `-p 127.0.0.1:18088:80` | Chỉ định loopback IPv4 host làm địa chỉ publish |
| `-p 192.0.2.10:18088:80` | Chỉ định một host address cụ thể; chỉ có ý nghĩa nếu host/network hỗ trợ địa chỉ đó |
| `-p 18053:53/udp` | Chuyển UDP host 18053 sang container 53/UDP |
| `-p 80` | Docker chọn một host port động cho container port 80 khi publish |
| `-P` / `--publish-all` | Publish các cổng được khai báo trong image bằng `EXPOSE` tới host ports động |

**Cẩn thận với địa chỉ mặc định:** Khi dùng `-p HOST_PORT:CONTAINER_PORT` không chỉ rõ host IP, Docker Engine mặc định có thể publish trên các host addresses (`0.0.0.0`, có thể cả IPv6), tùy daemon/network settings. Đừng coi đó là localhost-only. Kiểm tra `docker port`, `docker inspect`, firewall và một client bên ngoài đã được phép test.

### 4.2. `EXPOSE` không mở port, `-p` không tạo listener

Dockerfile:

```dockerfile
FROM nginx:alpine
EXPOSE 80/tcp
```

`EXPOSE` là metadata giúp mô tả cổng dự kiến; image hoặc Dockerfile có thể đã khai báo sẵn. Khi chạy `docker run -P`, Docker dựa vào các exposed ports để chọn host ports. Tuy nhiên:

- `docker build` không tự publish port ra host.
- `EXPOSE 80` không tự đặt rule NAT/firewall host.
- `-p 18088:80` không sửa cấu hình Nginx hoặc khởi chạy một process khác.
- Ứng dụng phải thật sự lắng nghe cổng 80 **trên địa chỉ mạng phù hợp** trong namespace container.

Kiểm tra image metadata bằng:

```bash
docker image inspect nginx:alpine --format '{{json .Config.ExposedPorts}}'
```

Đây là dữ liệu thiết kế của image, không phải kết quả `ss`/`netstat` của tiến trình. Một image không khai báo `EXPOSE` vẫn có thể dùng `-p` với port thực sự có listener.

### 4.3. `0.0.0.0`, `127.0.0.1` và địa chỉ trong container

Ở *bên trong* container:

- Server bind `0.0.0.0:80`: lắng nghe các địa chỉ IPv4 phù hợp trong network namespace container.
- Server bind `127.0.0.1:80`: chỉ nhận kết nối qua loopback **của container đó**, nên request được chuyển tới container IP qua bridge thường không tới được listener.
- Server bind `172.25.0.4:80`: gắn với một IP endpoint cụ thể, dễ hỏng khi container được recreate/đổi network.

Ở *bên ngoài* container:

- `-p 127.0.0.1:18088:80` yêu cầu Docker publish vào loopback **host**.
- `-p 0.0.0.0:18088:80` có thể cho phép client ngoài host thử kết nối đến cổng host qua các interface IPv4, trừ khi policy chặn.
- Cùng một số `127.0.0.1` ở host và trong container **không trỏ đến cùng network namespace**.

Đặc biệt, host bind loopback là một biện pháp thu hẹp exposure nhưng **không phải chứng nhận an toàn tuyệt đối**. Các phiên bản Engine cũ hoặc cấu hình routing/networking đặc biệt có thể khiến các host trong cùng L2 hoặc route khác tiếp cận published port ngoài dự đoán; phải kiểm tra phần network security của phiên bản đang dùng.

### 4.4. IPv6 và direct routing có thể thay đổi hành vi

Docker có thể publish port trên IPv4 và/hoặc IPv6 tùy host IP binding, daemon settings, network configuration và userland proxy. Một ví dụ output:

```text
0.0.0.0:18088->80/tcp
[::]:18088->80/tcp
```

Đây **không phải** đầu ra mặc định được bảo đảm trên mọi Engine; chỉ là minh họa. Nếu tổ chức chỉ kiểm tra cổng IPv4 nhưng Docker cũng publish trên IPv6, bề mặt truy cập có thể rộng hơn mong đợi.

Với bridge driver, Docker còn hỗ trợ những chế độ gateway/direct-routing trong một số phiên bản, ví dụ NAT và routed mode. Khi direct routing được cho phép, remote host có route hợp lệ tới **container subnet** có thể đi trực tiếp tới published container port (hoặc các port theo chế độ phù hợp), thay vì luôn phải gọi `HOST_IP:HOST_PORT`. Khi dùng `routed` gateway mode, **host port trong quy tắc `-p` có thể không mang cùng ý nghĩa NAT như ở `nat` mode**. Vì vậy không diễn giải mọi hệ thống bằng một hình DNAT duy nhất.

Các cấu hình như `allow-direct-routing`, `com.docker.network.bridge.gateway_mode_ipv4`, `gateway_mode_ipv6`, trusted host interfaces và `ip_forward` mang tính hạ tầng, cần xem chính xác version/driver docs trước khi áp dụng. **Không chạy thay đổi này trong lab trên máy chung.**

## 5. Linux packet filtering: Docker, firewall và thứ tự xử lý

Docker Engine thường cấu hình các quy tắc Linux netfilter để triển khai bridge isolation, published ports, forwarding và masquerading. Tùy phiên bản/cấu hình, Docker có thể dùng **iptables backend**, hoặc **nftables backend** nếu được hỗ trợ/cấu hình. Trên Linux hiện đại, lệnh `iptables` có thể là front-end `iptables-nft`, nhưng việc đó **không tự cho biết** Docker daemon đang quản lý firewall bằng backend nào.

### 5.1. Phân biệt NAT và filter hooks

Sơ đồ khái niệm cho lưu lượng **đi từ NIC ngoài vào bridge** trên host Linux:

```mermaid
flowchart TD
  IN["Packet đi vào host NIC"] --> PRE["PREROUTING<br/>NAT DNAT nếu áp dụng"]
  PRE --> ROUTE{"Routing decision"}
  ROUTE -->|"Đích thuộc host"| INPUT["LOCAL INPUT path<br/>host service/proxy"]
  ROUTE -->|"Đích container qua bridge"| FWD["FORWARD/filter hooks<br/>Docker + chính sách host"]
  FWD --> OUT["Bridge/veth → container"]
  INPUT --> PROC["Host process / userland proxy<br/>nếu có"]
```

Sơ đồ mô tả **luồng phổ biến**, không phải nguyên văn mọi chain cho tất cả môi trường. Gói phát sinh trên host có thể qua `OUTPUT` và đường đi khác; hairpin, overlay, rootless, Docker Desktop, IPv6 routed mode và userland proxy cần được xem riêng.

### 5.2. Với backend iptables: quy tắc Docker và `DOCKER-USER`

Trong Docker Engine Linux dùng iptables firewall backend, Docker thường quản lý các chains liên quan DNAT/filter như `DOCKER`, `DOCKER-FORWARD`, `DOCKER-CT`, `DOCKER-USER` hoặc những tên khác theo phiên bản. Các quy tắc vào chain `DOCKER-USER` là **điểm đặt policy tùy biến cho forwarded traffic** mà Docker dành cho người vận hành ở backend iptables.

Một lưu ý then chốt: Docker DNAT có thể được áp dụng **trước khi** gói đến `DOCKER-USER`, nên tại điểm này **destination IP/port của gói có thể là container IP/port**, không còn là host IP/host port như client gọi. Nếu thật sự cần lọc theo **original destination**, có thể dùng conntrack original-destination matches trong iptables, nhưng phải hiểu ảnh hưởng hiệu năng và policy hiện có.

Không nên đoán rule cụ thể chỉ từ việc `.NetworkSettings.Ports` chứa mapping. Với environment production, cần quan sát rules thật, kiểm tra hook priority và test lưu lượng; **không xóa/sửa các chain Docker tự tạo**.

### 5.3. Với backend nftables: không áp dụng máy móc cách dùng `DOCKER-USER`

Docker hỗ trợ native nftables firewall backend trong những phiên bản/cấu hình nhất định. Ở backend này **không có cơ chế `DOCKER-USER` iptables theo cùng cách**; người quản trị cần thiết kế bảng/chain nftables riêng với hook và priority phù hợp theo tài liệu của phiên bản Docker đang chạy.

Các quyết định `accept` ở một base chain không nhất thiết bỏ qua quyết định `drop` của chain khác tại hook; việc phối hợp nhiều chain theo priority đòi hiểu semantics netfilter. Do đó **không** sao chép một rule `iptables -I DOCKER-USER ...` lên máy dùng nftables rồi khẳng định đã chặn được traffic.

### 5.4. Vì sao `ufw`/`firewalld` có thể cho kết quả bất ngờ?

Một số công cụ firewall cấp host chủ yếu quản lý traffic vào **INPUT** hoặc zone/rules riêng, trong khi Docker published port dùng DNAT và forwarded packets qua **FORWARD**. Chính sách kiểu `ufw deny 18088` không phải luôn đủ để chặn mọi đường đi tới một published container port. Với firewalld, Docker có thể tích hợp network/zone/forwarding theo cách phụ thuộc backend và cấu hình.

Hãy phối hợp policy tại **đúng hook và đường đi**, hoặc ưu tiên hạn chế host bind address, isolate network, dùng reverse proxy/TLS/authentication và firewall cấp hạ tầng. Không coi Docker mặc định là kẻ cố ý “vượt firewall”; đây là hệ quả của các hook, chains và thứ tự NAT/filter cần hiểu.

### 5.5. Lệnh quan sát có kiểm soát, không thay đổi firewall

Trên **Linux Docker daemon host** mà bạn có quyền kiểm tra, có thể quan sát:

```bash
# Yêu cầu quyền đọc bảng firewall của host và các lệnh hiện hữu.
sudo iptables -S
sudo iptables -t nat -S
sudo ip6tables -S
sudo nft list ruleset
```

Không phải host nào cũng cài cả hai nhóm công cụ; Docker Desktop cần xem Linux VM, rootless Docker có đường networking riêng, và chính sách tổ chức có thể không cho phép `sudo`. Các lệnh được đưa ra **chỉ để quan sát**; không dùng `iptables -F`, `nft flush ruleset`, đổi `FORWARD` policy hoặc restart firewall/daemon trong bài.

Nếu cần dùng `tcpdump`, `conntrack -L`, packet counters hoặc tracing, chỉ thực hiện trên máy kiểm thử theo quy trình an toàn và tránh đưa IP/token/nội dung payload nhạy cảm vào log chia sẻ. Trong nhiều sự cố, đọc Docker `inspect`, listener và kết quả kết nối là đủ để khoanh vùng trước khi cần packet capture.

### 5.6. Không lạm dụng giải pháp tắt tính năng firewall của Docker

Docker daemon có cấu hình liên quan tới việc quản lý iptables/ip6tables/nftables tùy môi trường. Vô hiệu hóa tự động thiết lập quy tắc mà không thay bằng network policy/routing đầy đủ có thể khiến **egress NAT, port publishing và isolation** hỏng hoặc trở nên không an toàn. Không dùng cấu hình tắt iptables như “fix nhanh” cho lỗi port; cần điều tra nguyên nhân và tham khảo Docker Engine docs của version thực tế.

## 6. Bài thực hành A — Quan sát hai đường truy cập tới một web container

### 6.1. Điều kiện và giới hạn an toàn

Bài dành cho Docker Engine **Linux containers**, Docker CLI và một daemon **test/local** mà bạn có quyền tạo network/container. Cần kéo được `nginx:alpine` và `busybox:1.36` nếu image chưa có; host nên có `curl`, hoặc dùng công cụ HTTP tương đương. Dùng Bash cho ví dụ kiểm tra; người học PowerShell/Windows cần điều chỉnh lệnh host.

Chỉ sử dụng tên `lab08-net`, `lab08-web`, `lab08-client` và host port `18088` khi chúng **chưa được sử dụng** trên môi trường thử nghiệm. Không tạo thử một published port trên production daemon hoặc shared runner mà chưa kiểm kê; không thay đổi rule firewall, host routing hoặc daemon settings trong lab.

```bash
docker context show
docker version
docker network ls
docker ps -a --format 'table {{.Names}}\t{{.Ports}}\t{{.Status}}'

# Nếu mạng lab08-net đã tồn tại, dừng để xác minh owner.
docker network inspect lab08-net
```

Lệnh `network inspect` cuối dự kiến báo không tìm thấy đối tượng **trước khi tạo**; nếu đã tồn tại, hãy chọn tên lab mới, không xóa mạng chưa xác định quyền sở hữu.

### 6.2. Tạo mạng bridge riêng

```bash
docker network create --driver bridge \
  --label training.lesson=ports-008 \
  lab08-net

docker network inspect lab08-net \
  --format 'Driver={{.Driver}} Internal={{.Internal}}'
docker network inspect lab08-net --format '{{json .IPAM.Config}}'
```

Kỳ vọng `Driver=bridge`. Docker chọn subnet từ pool thích hợp; không cần hard-code IP giả định trong bài. Không tự chọn `--subnet` nếu chưa kiểm tra route/VPN trên host.

### 6.3. Khởi chạy Nginx với host bind loopback

```bash
docker run -d --name lab08-web \
  --network lab08-net \
  --publish 127.0.0.1:18088:80/tcp \
  nginx:alpine

docker ps --filter name=lab08-web
docker port lab08-web

docker inspect lab08-web \
  --format '{{json .NetworkSettings.Ports}}'
```

Nginx image thường phục vụ HTTP trên cổng 80, và Docker đã publish cổng container 80 sang **IPv4 loopback của host:18088**. Output của `docker port` dự kiến chứa `127.0.0.1:18088` ứng với `80/tcp`; đây là mapping thực tế theo Docker Engine, không phải chứng minh client ngoài host tới được.

Nếu `docker run` báo **port already allocated**, không chọn một port bừa trong production: kiểm tra `docker ps`/process sử dụng port và chọn port demo khác còn trống. Cũng không nên `kill` host process đang giữ port chỉ để làm lab.

### 6.4. Truy cập từ host tới published endpoint

```bash
curl --verbose --max-time 5 http://127.0.0.1:18088/
```

Kỳ vọng nhận response HTTP của Nginx và HTML mặc định. `--verbose` giúp xem IP và port mà client kết nối; nó cũng có thể làm lộ metadata HTTP nhạy cảm nếu dùng với ứng dụng thật, nên chỉ sử dụng demo public. Nếu host không có `curl`, dùng công cụ tương đương đã được cài sẵn.

Tại bước này ta chứng minh: host có đường truy cập qua **published port**. Chưa chứng minh NAT rule cụ thể nào được dùng hoặc một máy ở LAN có quyền truy cập — hãy kiểm tra host firewall/netfilter nếu cần bằng các phương pháp quan sát, không đổi rule trong bài.

### 6.5. Truy cập từ container client, không dùng host port

```bash
docker run -d --name lab08-client \
  --network lab08-net \
  busybox:1.36 sh -c 'sleep 3600'

# Phân giải tên qua embedded DNS của user-defined bridge:
docker exec lab08-client nslookup lab08-web

# Truy cập trực tiếp cổng 80 của server ở cùng network:
docker exec lab08-client wget -T 5 -qO- http://lab08-web:80/
```

Đây là **con đường container-to-container**:

```text
lab08-client -> Docker DNS -> lab08-web endpoint IP:80 -> Nginx
```

Client không cần kết nối tới `127.0.0.1:18088` của host, và Nginx không cần publish port để đáp ứng một container cùng mạng. Cùng tên service nếu được dùng trong Compose sẽ có vai trò tương tự khi chúng chia sẻ một network.

### 6.6. Chẩn đoán nhầm `localhost`

```bash
# 127.0.0.1 trong lab08-client trỏ về chính container client.
docker exec lab08-client sh -c \
  'wget -T 3 -qO- http://127.0.0.1:80/ || echo "expected: no listener in client"'
```

Thông thường truy vấn này thất bại do BusyBox client không chạy server ở port 80. **Không** nên đổi URL ứng dụng thành `localhost:18088` để “dùng chung host port”: đó vẫn là loopback của client. Trong cùng user-defined bridge, dùng `http://lab08-web:80/`.

### 6.7. Đối chiếu endpoints và published ports

```bash
docker network inspect lab08-net \
  --format '{{range $id, $c := .Containers}}{{$c.Name}} {{$c.IPv4Address}}{{println}}{{end}}'

docker inspect lab08-web \
  --format '{{json .NetworkSettings.Networks}}'

docker inspect lab08-web \
  --format '{{json .HostConfig.PortBindings}}'

docker inspect lab08-web \
  --format '{{json .NetworkSettings.Ports}}'

docker port lab08-web
```

`HostConfig.PortBindings` biểu thị yêu cầu bind/publish từ cấu hình container; `NetworkSettings.Ports` biểu thị những mappings đã được Docker ghi nhận. `docker port` cho cách nhìn ngắn. `.NetworkSettings.Networks` chỉ IP và network attachments, không tự kể toàn bộ NAT rules hay firewall outcome.

### 6.8. Dọn đúng tài nguyên của lab (sau khi làm cả mục 7)

**Nếu muốn thực hiện tiếp bài B ở mục 7, giữ nguyên `lab08-net`, `lab08-web` và `lab08-client` cho đến khi xong.** Các lệnh dưới đây là bước cleanup cuối cùng của hai bài lab, không phải thao tác bắt buộc trước khi chuyển mục.

```bash
docker ps -a --filter name=lab08
docker network inspect lab08-net --format '{{json .Containers}}'

# Chỉ thực hiện nếu hai container đúng là của bạn trong bài lab:
docker rm -f lab08-client lab08-web

# Chỉ xóa network do bạn tạo khi không có endpoint khác sử dụng:
docker network inspect lab08-net --format '{{json .Containers}}'
docker network rm lab08-net
```

`docker rm -f` có thể dừng/xóa ngay một container đang chạy; **không dùng trên container của người khác**. `docker network rm` thường thất bại nếu còn active endpoints; khi đó phải kiểm tra owner thay vì cưỡng bức xóa bừa. Không dùng `docker system prune`, `docker network prune` hoặc xóa toàn bộ rules firewall để dọn bài.

## 7. Bài thực hành B — Phân biệt thiếu publish, thiếu listener và firewall

Bài này là **chuỗi tình huống kiểm tra**, có thể thực hiện trên mạng demo được tạo lại trong lab A hoặc dùng checklist logic nếu không có quyền khởi chạy môi trường. Ba loại lỗi thường có dấu hiệu gần giống nhau ở phía client.

### 7.1. Không publish: container vẫn có thể phục vụ nội bộ

```bash
# Chỉ chạy trên lab network tồn tại và khi chưa có tên container này.
docker run -d --name lab08-private \
  --network lab08-net \
  nginx:alpine

docker port lab08-private
docker inspect lab08-private --format '{{json .NetworkSettings.Ports}}'
```

Vì không có `-p`, host không có host-port mapping mới cho `lab08-private`. Tuy nhiên `lab08-client` cùng mạng vẫn có thể gọi:

```bash
docker exec lab08-client wget -T 5 -qO- http://lab08-private:80/
```

Để **chạy** hai lệnh này, cần giữ `lab08-net` và `lab08-client` từ mục 6 (hoặc tạo lại nếu đã cleanup). Nếu mạng/client đã bị xóa, ví dụ chỉ mang tính diễn giải. Chỉ dọn `lab08-private` khi chắc chắn tự tạo:

```bash
docker rm -f lab08-private
```

Không thấy published port **không chứng minh** server chưa lắng nghe. Muốn biết tiến trình đang nghe hay không, kiểm tra logs/readiness và network namespace của server.

### 7.2. Published mapping có nhưng app không nghe đúng địa chỉ

Một tiến trình web trong container lắng nghe `127.0.0.1:8080` có thể trả lời yêu cầu từ **chính container**:

```text
Inside app container:
  curl http://127.0.0.1:8080/ -> có thể thành công

From another container on bridge:
  curl http://app-name:8080/  -> thường thất bại

From host published port:
  curl http://127.0.0.1:18088/ -> thường thất bại
```

Để chấp nhận kết nối qua bridge, application server thường cần bind `0.0.0.0:8080` hoặc container interface IP phù hợp; nên ưu tiên cấu hình nghe trên các interface cần thiết **bên trong container**, kết hợp chính sách network/host publish để kiểm soát nguồn được truy cập.

Việc chạy `docker ps` và thấy `0.0.0.0:18088->8080/tcp` chỉ nói Docker cấu hình publish; nó **không chứng minh** app đã mở socket.

### 7.3. Firewall chặn: cùng listener, đường đi khác nhau

Nếu host tự `curl 127.0.0.1:18088` thành công nhưng một máy bên ngoài không truy cập được `HOST_IP:18088`, giả thuyết thường gặp:

- Chỉ publish vào `127.0.0.1`, không vào host LAN interface.
- Firewall host, security group, cloud load balancer hoặc upstream ACL chặn request.
- Public hostname trỏ sai IP, proxy không forward tới đúng port.
- IPv4/IPv6 chọn địa chỉ khác hoặc Docker daemon nằm trong Desktop VM.
- Router/NAT bên ngoài host không có rule port forwarding phù hợp.

Không kết luận host firewall chắc chắn là thủ phạm khi chưa xác định mapping. Đổi sang `-p 0.0.0.0:...` có thể làm ứng dụng **lộ cổng ra ngoài**; chỉ thực hiện khi đã có yêu cầu truy cập, chính sách ingress và kiểm thử từ một client được phép.

## 8. Docker Compose: cấu hình cổng và đường đi ứng dụng

Compose thường tạo user-defined bridge network cho project. Các service chia sẻ network có thể dùng **service name + container port**, nên không cần publish toàn bộ cổng của database hay API nội bộ ra host.

### 8.1. `ports` khác `expose`

Ví dụ `compose.yaml` dùng image mẫu dễ thử:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18088:80"
    networks: [front]

  checker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    networks: [front]

networks:
  front:
    driver: bridge
```

Trong thư mục có `compose.yaml`:

```bash
docker compose config
docker compose up -d
docker compose ps

# Từ host:
curl --max-time 5 http://127.0.0.1:18088/

# Từ service checker:
docker compose exec checker nslookup web
docker compose exec checker wget -T 5 -qO- http://web:80/

# Chỉ dừng/xóa tài nguyên của project demo khi không còn sử dụng:
docker compose down
```

`ports:` tạo host publishing; `checker` truy cập `web:80` qua tên service vì cùng mạng `front`. Nếu cổng `18088` đã được dùng, chọn host port khác đã được kiểm tra là an toàn. `docker compose down` không tự xóa bind-mounted host data; lệnh cũng có tác động tới container và các network của project, nên chỉ chạy trong đúng project demo.

Trong Compose:

```yaml
services:
  api:
    image: example/api:1.0
    expose:
      - "8080"
    networks: [internal]

networks:
  internal:
    driver: bridge
```

`example/api:1.0` là placeholder. `expose` mô tả cổng container dành cho các service kết nối nội bộ, **không** tạo host port mapping. Trong user-defined bridge, container cùng mạng thường vẫn gọi được các port đang lắng nghe **ngay cả khi không có `expose`**, bởi `expose` không đóng vai trò firewall ACL. Để cô lập network, phải khai báo membership/policy phù hợp.

### 8.2. Phân đoạn `frontend`, `backend` và ingress

Mẫu topology:

```yaml
services:
  proxy:
    image: nginx:alpine
    networks: [frontend]
    ports:
      - "127.0.0.1:18088:80"

  api:
    image: example/api:1.0
    networks: [frontend, backend]

  database:
    image: example/database:1.0
    networks: [backend]

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true
```

Ví dụ mang tính **topology**: các image `example/*` không phải image đã xác minh tồn tại và không đảm bảo ứng dụng chạy được. Ý đồ:

- Client ngoài host chỉ đi qua cổng được publish của `proxy` (và lớp firewall/ingress cho phép).
- `proxy` gọi `api` bằng tên service `api` và port do **API** thực sự lắng nghe.
- `api` gọi `database` bằng service name và container port database.
- `database` không cần host published port.

`api` đồng thời tham gia hai network nên có khả năng tiếp cận hai vùng. `backend.internal: true` giúp giới hạn egress từ mạng backend theo driver/Engine, **không thay thế** xác thực database, network firewall và kiểm soát các mạng khác mà `api` kết nối.

### 8.3. Cấu hình `ports` không thay đổi app listener

Ví dụ API trong Compose:

```yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "127.0.0.1:18088:8080"
```

Để hoạt động, application process **bên trong** image này vẫn phải nghe trên `0.0.0.0:8080` hoặc địa chỉ container thích hợp. Nếu app tự chọn `127.0.0.1` hoặc port 3000, sửa cấu hình ứng dụng/lệnh khởi động; `ports` không tự viết lại listener.

Một số Compose implementations hỗ trợ long syntax với `target`, `published`, `host_ip`, `protocol`, `mode`, nhưng hỗ trợ `host_ip` có thể phụ thuộc runtime/platform. Với stack đơn giản, short syntax có host bind rõ ràng dễ kiểm tra qua `docker compose config` và `docker inspect`.

### 8.4. `network_mode: host` không dùng đường publish kiểu bridge

Với host network mode trên nền tảng hỗ trợ, container dùng network namespace của host (hoặc behavior tương ứng trên Docker Desktop), nên không có cơ chế ánh xạ bridge `HOST_PORT:CONTAINER_PORT` giống `-p`; published port options thường bị bỏ qua hoặc cảnh báo. Khi đó process bind `0.0.0.0:8080` có thể là listener trên network stack host, tạo bề mặt truy cập khác.

**Không** chuyển sang `network_mode: host` chỉ để vượt qua lỗi NAT/firewall khi chưa phân tích giới hạn bảo mật. Trong các dự án Compose, `network_mode: host` cũng không dùng cùng mô hình service-name DNS như user-defined bridge. Đây là thay đổi kiến trúc network, không phải tối ưu nhỏ.

## 9. Các môi trường làm đường đi khác mô hình bridge Linux thông thường

### 9.1. Docker Desktop trên Windows/macOS

Docker Desktop thường chạy Linux daemon trong VM và có lớp **host↔VM forwarding**. Host-local request tới `127.0.0.1:18088` có thể qua cơ chế forwarding của Desktop trước khi tới Linux network của Docker. Các công cụ host như PowerShell `Get-NetTCPConnection` hoặc `netstat` không nhất thiết biểu diễn cùng quy tắc DNAT nằm trong Linux VM.

Do đó:

- Kiểm tra Docker context và Docker Desktop đang dùng Linux containers.
- Dùng `docker port`, `docker inspect` để xác minh host mappings theo Docker.
- Kiểm tra quyền inbound của Windows/macOS firewall và cơ chế Desktop nếu truy cập từ máy khác.
- Không chạy lệnh sửa `iptables` trên Windows host rồi kỳ vọng đổi được rule bên trong Linux VM.
- Phân biệt `host.docker.internal` — tên đặc biệt hỗ trợ container tới host trong nhiều cấu hình Desktop — với `localhost`, `web` hay DNS service của Compose; trên Linux Engine tên này không nhất thiết có sẵn nếu không cấu hình thêm.

### 9.2. Rootless Docker và user namespaces

Rootless Docker chạy daemon và containers trong user namespace với cơ chế networking có thể dùng user-mode network stack/port forwarder. Vì thế việc nhìn thấy hoặc không thấy netfilter rules ở **rootful host** chưa đủ giải thích published port của rootless daemon.

Các giới hạn rootless liên quan privileged ports, forwarding, source IP preservation, IPv6 hoặc performance còn phụ thuộc phiên bản và thành phần vận hành. Không áp dụng mặc định các hướng dẫn `iptables` dành cho rootful Linux Engine cho một rootless backend mà chưa xác minh.

### 9.3. Cloud VM, security group và load balancer

Trong cloud, đường đi có thêm những lớp:

```mermaid
flowchart LR
  U["Internet client"] --> LB["Load balancer / WAF"]
  LB --> SG["Cloud security group / VPC ACL"]
  SG --> H["VM host firewall + Docker"]
  H --> APP["Container service"]
```

Một request có thể bị chặn ở load balancer, VPC, host firewall hoặc Docker forwarding. Mở `-p 8080:80` **không tự cấu hình cloud security group**; mở security group **không tự tạo container listener**. Cần xác định ownership của từng lớp và thử lần lượt.

Nếu ingress qua reverse proxy, TCP source IP mà container thấy có thể là proxy/host địa chỉ khác với client gốc. Header HTTP như `X-Forwarded-For` chỉ nên được tin khi proxy tin cậy tạo/chuẩn hóa và app biết danh sách trusted proxies; không coi header do bất kỳ client gửi vào là identity chứng thực.

### 9.4. IPv4, IPv6 và mạng `--internal`

IPv6 có thể được định tuyến trực tiếp hoặc xử lý theo Docker gateway mode khác với IPv4 NAT. Nếu một service hỗ trợ dual stack, cần kiểm tra port binding/ingress policy cả IPv4 và IPv6. Trong quá trình kiểm tra một FQDN, client có thể ưu tiên AAAA record thay vì A record, làm kết quả khác khi dùng IP thẳng.

`--internal` hoặc Compose `internal: true` thay đổi policy routing/egress theo Docker network driver; nó không có nghĩa mọi container trên host đã mất outbound connectivity. Một container gắn đồng thời network internal và network khác có thể vẫn có đường egress. Không đặt kỳ vọng “chặn Internet hoàn toàn” nếu chưa xem `docker inspect` nhiều network attachments, default route và firewall thực tế.

## 10. Quy trình chẩn đoán theo lớp: từ tên miền tới container listener

Khi một người dùng nói “không vào được ứng dụng Docker”, đừng chỉ kiểm tra trạng thái `Up`. Hãy xác định **ai gọi, từ đâu, giao thức gì, host/port đích nào và kết quả cụ thể**.

### 10.1. Kiểm tra từ client tới host endpoint

Trên client được phép thử:

```bash
# Với FQDN/port thực tế, không gửi token hoặc credentials vào lệnh debug.
curl -v --connect-timeout 3 --max-time 8 \
  http://HOSTNAME_OR_IP:HOST_PORT/
```

`HOSTNAME_OR_IP`/`HOST_PORT` là placeholder, **không chạy nguyên văn**. Quan sát các trường:

- DNS có trả về đúng A/AAAA record?
- TCP connection được thiết lập hay timeout/refused?
- Nếu dùng HTTPS, TLS handshake và certificate có hợp lệ?
- Sau đó HTTP status là 2xx, 3xx, 4xx hay 5xx?

Các lỗi ở các lớp khác nhau cần hành động khác nhau. Nếu client nhận HTTP `403` hoặc `502`, nghĩa là thường đã đi xa hơn tầng TCP kết nối đầu tiên; kiểm tra application/reverse-proxy logs, auth và upstream thay vì mở host port theo phản xạ.

### 10.2. Kiểm tra Docker daemon, port mapping và network

```bash
docker context show
docker version
docker ps -a
docker port <container-name>

docker inspect <container-name> \
  --format '{{json .HostConfig.PortBindings}}'

docker inspect <container-name> \
  --format '{{json .NetworkSettings.Ports}}'

docker inspect <container-name> \
  --format '{{json .NetworkSettings.Networks}}'

docker logs --tail 100 <container-name>
```

Các giá trị trong dấu `<...>` là placeholder, thay bằng container thật. `docker port` không có mapping nếu container không publish. Nếu Docker Engine nằm ở daemon remote, các command này phản ánh daemon remote, không nhất thiết địa chỉ IP của máy đang gõ CLI.

**Điểm lưu ý:** `docker ps` hiển thị `PORTS` có thể gồm `80/tcp` từ `EXPOSE` dù **không có** `0.0.0.0:...->80/tcp` hoặc `127.0.0.1:...->80/tcp` host mapping. Đừng xem dòng `80/tcp` đơn lẻ là bằng chứng port đã được publish.

### 10.3. Kiểm tra listener bên trong container

Một ứng dụng `api` cần lắng nghe port 8080; tùy image có công cụ phù hợp, có thể dùng:

```bash
# Nếu image có ss:
docker exec <container-name> ss -lnt

# Nếu image có công cụ HTTP và ứng dụng phục vụ HTTP:
docker exec <container-name> \
  sh -c 'wget -T 3 -qO- http://127.0.0.1:8080/ || true'
```

Không phải image distroless/scratch nào cũng có `sh`, `ss`, `wget`. Trong các trường hợp đó, dùng image/stage debug được phê duyệt hoặc kiểm tra logs/healthcheck từ ứng dụng thay vì cài thêm package vào production container.

Khi `wget localhost:8080` thành công **bên trong server** nhưng client khác không kết nối được, hãy xem server đang bind `127.0.0.1` hay `0.0.0.0`, network attachment và firewall. Nếu chính server cũng không kết nối được, cần giải quyết lỗi ứng dụng/listener trước khi truy cứu DNAT.

### 10.4. Kiểm tra từ một container cùng network

Đường request nội bộ dùng tên dịch vụ và container port:

```bash
# Chỉ chạy khi lab08-net và lab08-web đang tồn tại.
docker run --rm --network lab08-net \
  busybox:1.36 nslookup lab08-web

docker run --rm --network lab08-net \
  busybox:1.36 wget -T 5 -qO- http://lab08-web:80/
```

Nếu DNS không resolve, kiểm tra network membership/aliases; nếu DNS resolve nhưng TCP refused, kiểm tra listener. Nếu truy cập nội bộ được nhưng host published port thất bại, phạm vi điều tra chuyển sang port mapping, host DNAT/proxy và firewall/forwarding.

### 10.5. Kiểm tra host port và firewall có đúng loại gói không?

Trên Linux host đã được phép quan sát:

```bash
# Một số triển khai dùng userland proxy hoặc socket listener ở host.
# Không nhìn thấy port bằng ss KHÔNG nhất thiết là không có NAT rule.
ss -lnt

# Chỉ dùng trên host có công cụ và quyền phù hợp.
sudo iptables -t nat -S
sudo iptables -S
sudo nft list ruleset
```

Một published port có thể được xử lý bằng **kernel netfilter** mà không hiện như một process listener thông thường trong `ss`; ngược lại, `docker-proxy` có thể xuất hiện như một listener trong một số cấu hình. `ss` và `docker port` trả lời **các câu hỏi khác nhau**.

Không sửa hoặc flush rules khi chưa biết backend, các chains được Docker quản lý, hook priorities và firewall policy của host. Khi kiểm tra từ remote client, cần phối hợp người quản trị network/cloud để xác minh route/security group/proxy.

### 10.6. Bảng khoanh vùng nguyên nhân

| Triệu chứng | Các giả thuyết ưu tiên | Phép thử tiếp theo |
| --- | --- | --- |
| `curl: Could not resolve host` | DNS client sai, FQDN không có A/AAAA | Kiểm tra DNS resolver, record, network của client |
| `Connection refused` từ host | Không có port mapping/listener, host/proxy từ chối, target sai | `docker port`, logs, listener, host endpoint |
| Remote timeout nhưng host-local curl thành công | Bind loopback, firewall/SG, router/LB, IPv6, VPN | Kiểm tra `NetworkSettings.Ports` và thử từ remote được cấp phép |
| `docker ps` có `80/tcp` nhưng không có mũi tên publish | Chỉ `EXPOSE`, chưa dùng `-p` | `docker port`, cấu hình run/Compose |
| `-p 8080:80` nhưng gọi `localhost:80` thất bại | Đang gọi sai **host port** | Gọi `localhost:8080`; container-to-container dùng port 80 |
| Host curl thành công, container khác gọi `localhost:8080` fail | Loopback của container khác, không phải host | Dùng service DNS và container port, hoặc host endpoint chủ đích |
| Client resolve service name, nhưng `Connection refused` | App bind loopback bên server, chưa ready hoặc port sai | Logs, listener in container, health |
| `No route to host` | Routing/firewall reject, container network attachments hoặc gateway sai | Network inspect, routes và policy |
| DNS hoạt động, request chỉ bị timeout | Firewall, app hang, proxy, SYN bị drop, MTU | Kiểm tra nhiều lớp, kết hợp tcpdump có kiểm soát |
| Container không gọi được Internet | Egress DNS, default route, SNAT, proxy, internal network | `inspect Networks`, route, egress policy, test HTTPS |
| Published port sai khi dùng UDP | Quên `/udp` hoặc app dùng UDP | `docker port`, `NetworkSettings.Ports`, protocol |
| Port 8080 đã được dùng | Host port collision với container/process khác | `docker ps`, `ss`, chọn host port đã kiểm tra trống |
| `iptables` chain trông rỗng nhưng Docker vẫn chạy | Docker dùng nftables backend hoặc VM/rootless khác | Xác nhận Engine/backend/context, `nft list ruleset` đúng host |
| `ufw deny` nhưng port vẫn reachable | DNAT+FORWARD bypass input-only policy | Thiết kế firewall ở đúng forwarded path, kiểm thử trước/sau |
| HTTP 502 từ reverse proxy | Proxy chạy nhưng upstream sai/mất kết nối | Proxy logs, service name/port, upstream health |
| HTTP 504 từ reverse proxy | Upstream không đáp ứng kịp | Latency, timeout, route, pool/resources |
| HTTP 401/403 | Ứng dụng/proxy nhận request nhưng không cho phép | Auth, ACL, policy ứng dụng, logs |
| HTTPS certificate error | Certificate/hostname/CA trust khác | TLS configuration, reverse proxy, trust store |
| Có thể gọi IPv4, không gọi IPv6 | AAAA, host bind/IPv6 routing/firewall khác | `curl -4/-6`, Docker IPv6, DNS, ingress rules |
| Lỗi chỉ xảy ra ở Docker Desktop | Có thêm host↔VM forwarding/file share/firewall | Kiểm tra Desktop mode, Linux daemon, host firewall |

### 10.7. Sơ đồ điều tra thực dụng

```mermaid
flowchart TD
  A["Request tới ứng dụng Docker thất bại"] --> B{"DNS client đúng?"}
  B -- "Không" --> C["Kiểm tra DNS A/AAAA, FQDN và resolver"]
  B -- "Có" --> D{"TCP/UDP tới host endpoint<br/>có tiếp cận được?"}
  D -- "Không" --> E["Port binding / route / firewall / LB / SG"]
  D -- "Có" --> F{"Docker publish mapping đúng?"}
  F -- "Không" --> G["Sửa docker run -p hoặc Compose ports"]
  F -- "Có" --> H{"Ứng dụng nghe đúng<br/>container IP và port?"}
  H -- "Không" --> I["Sửa listener, readiness, config, logs"]
  H -- "Có" --> J{"Internal container-to-container<br/>request có thành công?"}
  J -- "Không" --> K["Network membership, DNS, policy, host forwarding"]
  J -- "Có" --> L["Đi sâu ingress/host rules,<br/>proxy/TLS/app auth/latency"]
  C --> M["Kiểm thử lại từ đúng client"]
  E --> M
  G --> M
  I --> M
  K --> M
  L --> M
```

Sơ đồ là cách đặt câu hỏi theo thứ tự, không phải thuật toán tự động quyết định mọi trường hợp. Chẳng hạn HTTP 502 cho thấy listener proxy hoạt động nhưng upstream fail; không cần bắt đầu bằng “mở thêm firewall” nếu evidence nói lỗi ở phía ứng dụng.

## 11. Thiết kế an toàn: ít cổng công khai, có bằng chứng

### 11.1. Phân vùng vai trò mạng

Một kiến trúc thường có:

1. **Ingress**: reverse proxy/load balancer, là điểm nhận request được kiểm soát, có TLS/auth/rate limit nếu cần.
2. **Application**: service API chỉ tham gia networks cần thiết và lắng nghe container port.
3. **Data plane**: database/cache/queue, thường không publish host port công khai.
4. **Egress**: policy DNS/proxy/firewall phù hợp cho kết nối ra ngoài, không chỉ dựa vào mặc định NAT.

Trong Compose hoặc orchestrator, ưu tiên khai báo topology rõ ràng thay vì `docker network connect`/`-p` thủ công ngoài cấu hình versioned. Kiểm tra khi triển khai:

```bash
docker compose config
docker compose ps
docker network ls
docker inspect <container-name> --format '{{json .NetworkSettings.Ports}}'
```

Những lệnh này **xác nhận cấu hình/hiện trạng**, nhưng phải kết hợp test từ vị trí có ý nghĩa (host, mạng ngoài, reverse proxy và container client) để có bằng chứng reachability.

### 11.2. Loopback bind, firewall và nguyên tắc phòng vệ nhiều lớp

Với dịch vụ chỉ dành cho local developer hoặc reverse proxy ở cùng host, xem xét `127.0.0.1:HOST_PORT:CONTAINER_PORT`. Tuy nhiên:

- Không tin loopback publish là phòng vệ duy nhất; cần xem Engine version/direct routing/IPv6.
- Đối với internet-facing service, chỉ publish những ports được phê duyệt, dùng TLS và authentication ở lớp phù hợp.
- Ở cloud, giới hạn security group/LB và host forwarding. Đừng dựa vào `ufw` INPUT-only policy nếu published traffic đi qua FORWARD.
- Bảo vệ Docker API/socket và chỉ cho operator tin cậy chỉnh networks/firewall.
- Không cho phép container `--privileged` hoặc `network_mode: host` chỉ vì một bước mạng của bài học chưa chạy được.

### 11.3. Không nhầm NAT với chính sách truy cập ứng dụng

Một HTTP server chỉ có cổng publish vẫn có thể có lỗ hổng API, CSRF, SSRF, weak auth hoặc leak bí mật. NAT/firewall không tự kiểm tra user permission, SQL queries, gói JSON hay token; cần áp dụng application authorization và secrets management. Ngược lại, auth tốt cũng không thay thế firewall để giảm surface của service nội bộ.

Ở reverse proxy, chỉ chấp nhận `X-Forwarded-For`/`Forwarded` khi proxy thực sự thuộc vùng tin cậy và chuỗi header được xử lý đúng; kẻ tấn công có thể tự gửi các header này nếu app không giới hạn trusted proxies. Khi điều tra logs, phân biệt **peer TCP IP** và **client IP do proxy xác thực/truyền tiếp**.

### 11.4. Thay đổi firewall là một thay đổi production có rủi ro

Nếu cần chỉnh quy tắc trên hệ thống thật:

- Xác định backend iptables hay nftables, Engine version, network driver và quy tắc đang sở hữu.
- Ghi lại state hiện hành, có kênh quản trị out-of-band và phương án rollback.
- Thiết kế test từ đúng client, protocol và network; kiểm tra cả IPv4/IPv6 nếu bật dual-stack.
- Thêm quy tắc ở **đúng hook/chain** theo hướng dẫn Docker + firewall policy của tổ chức.
- Không reset/flush cả bảng filter hoặc NAT khi Docker đang chạy; việc này có thể ảnh hưởng tất cả containers.
- Thu thập counters/logs phù hợp và theo dõi connection failures sau thay đổi.

Trong bài học này, chỉ thực hiện **quan sát** firewall/NAT. Không cần yêu cầu học viên cấp root rồi tự sửa quy tắc để “minh họa” packet filtering.

## 12. Checklist trước khi đưa ứng dụng Docker ra ngoài host

| Nhóm | Điều cần xác minh | Bằng chứng |
| --- | --- | --- |
| Docker daemon | Đúng context, Engine và container đang chạy | `docker context show`, `docker version`, `docker ps` |
| Image/application | Ứng dụng nghe đúng port, không chỉ `EXPOSE` | Logs, healthcheck, listener |
| Network | Network membership và container IP/aliases phù hợp | `docker network inspect`, `.NetworkSettings.Networks` |
| Host publishing | Host IP, host port, container port, TCP/UDP chính xác | `docker port`, `.HostConfig.PortBindings` |
| IPv4/IPv6 | Kiểm tra cả hai family được triển khai | DNS A/AAAA, host bind và remote tests |
| DNAT/forwarding | Docker/network backend có xử lý đúng packet path | Host rules/metrics có kiểm soát khi cần |
| Host firewall | Quy tắc nằm đúng hook/path, không chỉ INPUT | Firewall config + kết quả test từ bên ngoài |
| Cloud ingress | SG/NACL/LB/proxy có cho luồng vào đúng đích | Cloud config và logs |
| Runtime security | Không publish database/admin/debug endpoints không cần thiết | Compose/review + port inventory |
| TLS/auth | Certificate, server identity, permissions, trusted proxies | TLS test, application logs |
| Resource/availability | Timeouts, container readiness, conntrack/network saturation | Metrics/health/logs |
| Rollback | Có kế hoạch quay lại cấu hình port/firewall trước | Change record và quy trình khôi phục |

Không xem “`curl localhost` trả 200” là dấu xác nhận hoàn thành toàn bộ checklist. Với dịch vụ có khách truy cập từ mạng ngoài, cần **kiểm thử từ mạng ngoài đã được cấp phép**, đối chiếu đúng IP và protocol và có đánh giá security exposure.

## 13. Bài tập vận dụng

### Bài tập A — Đọc một port mapping và mô tả đường đi

Docker trên Linux bridge chạy:

```bash
docker run -d --name task-api \
  --publish 127.0.0.1:19090:9090/tcp \
  example/api:1.0
```

`example/api:1.0` là image **giả định**, không chạy nguyên văn. Hãy trả lời:

1. Host bind address, host port, container port và protocol lần lượt là gì?
2. Ứng dụng bên trong phải nghe ở đâu để nhận request được chuyển tới container IP?
3. Từ **host**, URL nào tương ứng?
4. Từ **container khác cùng user-defined bridge**, nên dùng địa chỉ/cổng nào nếu được đặt service name `task-api`?
5. Nếu app bind `127.0.0.1:9090` trong container, published mapping có chắc chạy được không?
6. Sau khi đổi cấu hình thành `-p 0.0.0.0:19090:9090`, yếu tố bảo mật nào phải rà lại?

Gợi ý: Luồng host có đích ban đầu `127.0.0.1:19090` và đích ứng dụng là container port 9090, nhưng client cùng bridge có thể đi thẳng tới `task-api:9090`. Đổi host bind sang mọi interface có thể mở rộng phạm vi truy cập, không tự cho phép ứng dụng.

### Bài tập B — Phân biệt DNAT, SNAT và không cần NAT host port

Xét ba request:

1. Browser trên máy ngoài gọi `https://HOST:443`, reverse proxy container được publish `443:443`.
2. Container `api` gọi `https://api.vendor.example/v1/data` qua host bridge NAT.
3. Container `api` gọi `http://db:5432` bên trong mạng `backend` của Docker.

Hãy chọn đường đi có thể liên quan tới **DNAT**, **SNAT/MASQUERADE** hoặc **giao tiếp nội bộ trên bridge không đi qua host published port**. Vì sao trường hợp 3 không yêu cầu `-p 5432:5432`? NAT có thay thế TLS/auth/database ACL không?

### Bài tập C — Host truy cập được, khách bên ngoài thì không

Thông tin:

```text
docker port web:
  80/tcp -> 127.0.0.1:18088

curl http://127.0.0.1:18088/ trên host:
  HTTP 200

curl http://HOST_LAN_IP:18088/ từ laptop khác:
  Connection refused hoặc timeout
```

Hãy xác định giả thuyết ưu tiên từ port binding loopback. Có nên tắt firewall hoặc đổi ngay sang `-p 18088:80` không? Nếu nghiệp vụ **thực sự cần truy cập từ LAN**, đề xuất trình tự thay đổi có kiểm soát và kiểm tra cả IPv4/IPv6, host firewall, Docker Engine version và network policy.

### Bài tập D — `ufw deny`, nhưng cổng container vẫn truy cập được

Một VM Linux dùng Docker bridge và có published port `0.0.0.0:18088:80`. Operator tin rằng rule `ufw deny 18088` sẽ chặn mọi request, nhưng một client LAN vẫn truy cập được.

1. Vì sao quy tắc **INPUT** của host có thể không nằm trên đường đi FORWARD sau DNAT?
2. Nếu Docker dùng **iptables firewall backend**, `DOCKER-USER` có vai trò gì? Tại sao destination port ở điểm lọc có thể đã là container port 80 chứ không phải host port 18088?
3. Nếu Docker dùng **nftables backend**, có nên thao tác trực tiếp vào `DOCKER-USER` như backend iptables không?
4. Nêu cách điều tra **chỉ đọc** trước khi đề xuất thay đổi policy.

Không thực hiện thay đổi firewall thực tế chỉ để trả lời bài tập; đây là tình huống phân tích theo network hooks.

### Bài tập E — API gọi DB qua `localhost`

File Compose (rút gọn):

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_HOST: localhost
      DB_PORT: "5432"
  db:
    image: example/postgres:1.0
```

Giả sử API và DB cùng project default network, Postgres đang nghe trên địa chỉ mạng phù hợp. Vì sao `DB_HOST=localhost` sai trong container API? Nên đổi sang tên nào? Có cần `ports: ["5432:5432"]` ở database để API truy cập không? Nêu cách kiểm chứng DNS + TCP/DB readiness trước khi đổi firewall.

Các image `example/*` mang tính minh họa, không phải tài liệu hướng dẫn triển khai PostgreSQL production.

### Bài tập F — Egress lỗi nhưng ingress vẫn tốt

Service web được publish từ host và nhận HTTP 200, nhưng khi gọi external billing API thì timeout. Hãy lập kế hoạch kiểm tra DNS resolver, container default route, egress policy, network `internal`, SNAT/MASQUERADE, VPN/proxy/TLS và quota conntrack. Vì sao thêm `-p 443:443` vào web container **không giải quyết** một cuộc gọi outbound HTTPS?

### Bài tập G — Phân biệt lỗi firewall và lỗi ứng dụng

Phân loại các hiện tượng:

| Hiện tượng | Gợi ý lớp đang gây lỗi |
| --- | --- |
| DNS không resolve FQDN | DNS trước khi tạo socket |
| TCP `connection refused` từ đúng địa chỉ | Listener/host port/proxy reject hoặc local reject |
| TCP timeout chỉ từ mạng ngoài | Route/firewall/SG/LB hoặc host binding |
| HTTP `401/403` | Request đã đến tầng HTTP nhưng policy/auth từ chối |
| HTTP `502` | Reverse proxy không nhận được upstream response hợp lệ |
| HTTP `504` | Upstream không phản hồi trước timeout |
| `curl` trong container tới `127.0.0.1` được, nhưng qua container IP không được | Listener bind loopback trong container |
| `wget http://web:80` được trên bridge nhưng `curl HOST:18088` fail | Host publish/DNAT/proxy/firewall, không phải chắc chắn DNS nội bộ |

Chọn **hai lệnh kiểm chứng tiếp theo** cho mỗi tình huống và giải thích chúng kiểm tra lớp nào. Không dùng `ping` thành công làm bằng chứng ứng dụng TCP đã hoạt động.

### Bài tập H — Thiết kế đường đi an toàn cho production

Một dịch vụ có Nginx ingress, API, PostgreSQL và một job outbound lấy dữ liệu bên ngoài. Hãy đề xuất:

- Những service nào được publish host ports (nếu có), giới hạn nguồn truy cập nào?
- Những service nào chỉ cần giao tiếp qua Compose networks/service names?
- Những dữ liệu/tài khoản nào cần xác thực/TLS độc lập với NAT?
- Những firewall layers nào cần review tại cloud/LB/host/Docker?
- Các bước test từ máy ngoài đã được cấp quyền, từ reverse proxy và từ API là gì?
- Khi rollback, cần bảo toàn chính sách nào để tránh mở cổng mới hoặc làm mất kết nối?

### Thang đánh giá thực hành

| Năng lực | Bằng chứng đạt |
| --- | --- |
| Đọc đúng `-p` | Phân biệt host IP/port, container IP/port và protocol |
| Phân biệt NAT | Giải thích ingress DNAT, egress SNAT và conntrack |
| Phân biệt network traffic | Biết kết nối container-to-container không cần host port |
| Đọc đúng firewall hook | Hiểu INPUT khác FORWARD và DNAT có thể xảy ra trước filtering |
| Nhận biết backend | Không dùng `DOCKER-USER` sai cách trên native nftables |
| Bảo mật | Chỉ publish tối thiểu, kiểm tra IPv4/IPv6 và host/cloud rules |
| Chẩn đoán | So sánh từ host, remote client và container cùng bridge |
| Compose | Dùng `ports`, `expose`, networks đúng mục đích |
| Khả năng vận hành | Không flush firewall, không dùng privileged/host network như “fix nhanh” |

## 14. Tổng kết

NAT và firewall ảnh hưởng đến đường đi của request vì chúng **chuyển đổi địa chỉ/cổng, định tuyến và quyết định lưu lượng được phép** giữa client, Docker host và network namespace của container. Published host ports thường được triển khai qua DNAT hoặc cơ chế forward/proxy thích hợp, còn egress trên bridge NAT thường sử dụng SNAT/MASQUERADE. Conntrack giúp xử lý đường phản hồi của các luồng có NAT.

Điều quan trọng nhất là **đúng đường đi**: client bên ngoài vào host published port không giống container A gọi container B trên user-defined bridge, và cũng không giống container đi ra Internet. `EXPOSE` không tự publish; `-p` không tạo listener; `localhost` ở mỗi namespace khác nhau; cổng publish trên `0.0.0.0` có thể mở rộng bề mặt tấn công. Docker Engine có thể vận hành với các backend firewall khác nhau, nên không dùng một quy tắc iptables làm kết luận chung cho mọi môi trường.

Quy trình kiểm tra nên bắt đầu bằng **context và endpoint → port binding → listener → network membership/DNS → NAT/filter/route → TLS/app response**, kết hợp kiểm thử từ đúng nguồn. Khi triển khai production, khai báo topology trong Compose hoặc orchestrator, giới hạn port công khai và kiểm chứng chính sách firewall thực tế của cả host lẫn cloud.

## Tài liệu tham khảo

- [Docker Docs — Networking overview](https://docs.docker.com/engine/network/): các network drivers, giao tiếp nội bộ, DNS và port publishing.
- [Docker Docs — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): host binding, IPv4/IPv6, NAT/routing modes và phạm vi truy cập.
- [Docker Docs — Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): iptables/nftables backend, bridge forwarding, `DOCKER-USER` và tương tác firewall.
- [Docker Docs — Docker with nftables](https://docs.docker.com/engine/network/firewall-nftables/): giới hạn và thiết kế user filtering rules trên native nftables backend.
- [Docker Docs — Bridge driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridge, external connectivity và network options.
- [Docker Docs — Host driver](https://docs.docker.com/engine/network/drivers/host/): hành vi network host và vì sao không dùng publish như bridge.
- [Docker Docs — `docker run`](https://docs.docker.com/reference/cli/docker/container/run/): `--publish`, `--publish-all`, `--network`, runtime options.
- [Docker Docs — `docker port`](https://docs.docker.com/reference/cli/docker/container/port/): port mappings của container.
- [Docker Docs — Dockerfile `EXPOSE`](https://docs.docker.com/reference/dockerfile/#expose): thông tin cổng trong image, không publish ra host.
- [Docker Docs — Compose services: `ports`, `expose`, `network_mode`](https://docs.docker.com/reference/compose-file/services/): khai báo host mapping và service settings.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): service-name DNS, networks và cổng giao tiếp nội bộ.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): giới hạn quyền và networking rootless.
- [Docker Docs — Docker Desktop networking](https://docs.docker.com/desktop/features/networking/): Linux VM forwarding và host/container reachability.
