# Phân biệt mạng bridge, host và overlay theo môi trường đang dùng

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt **network driver bridge, host và overlay** của Docker theo nơi triển khai: Docker Engine trên Linux, Docker Desktop/WSL 2, Docker Compose và Docker Swarm nhiều node.
- Vẽ đúng đường đi của packet từ **container namespace → veth/bridge → host routing/NAT → NIC/vpn/firewall → đích**, hoặc mô hình host network không có namespace mạng riêng, hoặc overlay đóng gói qua underlay.
- Giải thích sự khác nhau giữa **default bridge** và **user-defined bridge**: Docker embedded DNS, container-name/service-name discovery, network isolation, outbound NAT và port publishing.
- Giải thích **host network** trên Docker Engine Linux, giới hạn của `-p/--publish` khi dùng host mode và sự khác nhau của tính năng host networking trên Docker Desktop.
- Phân biệt **overlay service-to-service** trong Docker Swarm với **ingress routing mesh**, published-port `mode=host`, cùng các trường hợp container chỉ chạy trên Compose/local bridge.
- Thu thập đúng bằng chứng **source/destination IP:port, container ID, node, driver/scope, interface, route, DNS, port mapping, NAT, firewall, packet capture và thời điểm** trước khi thay cấu hình.
- Dùng phép thử có kiểm soát để nhận diện lỗi DNS, bind/listener, container–host route/NAT, MTU, VLAN/VPN, UDP overlay/underlay, firewall/Swarm membership và lỗi TLS/HTTP ứng dụng.
- Ghi báo cáo có mục **đã quan sát, giả thuyết, chưa chứng minh, phép thử tiếp theo, owner và rollback**, tránh kết luận “overlay hỏng” chỉ vì request bị timeout.

Bài thuộc chương **Docker và container** của mô-đun **NETWORK_TROUBLESHOOTING**. Mô-đun rèn quy trình chẩn đoán từ triệu chứng và phạm vi ảnh hưởng tới DNS, IP, routing, TCP, TLS và HTTP bằng công cụ đo đạc, packet capture và log để khoanh vùng nguyên nhân thay vì thay đổi cấu hình theo phỏng đoán.

> **Phạm vi:** Các địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và hostname `api.example.test` là dữ liệu tài liệu. Tên container, stack và mạng trong ví dụ đều giả định. Chỉ quan sát những host/cluster được phép. Các lệnh `docker run`, tạo network, sửa firewall, thay MTU, đổi Swarm membership hoặc tạo traffic test có thể làm thay đổi hệ thống; những ví dụ loại này chỉ là mô tả cơ chế và cần môi trường lab/approval, **không phải các bước mặc định trên production**.

## 1. Đầu tiên xác định “môi trường đang dùng” là gì

### 1.1. Cùng tên network nhưng đường đi có thể rất khác

~~~text
A. Docker Engine trên Linux (bridge)
Container netns -> eth0 -> veth -> Linux bridge -> host routing/NAT -> uplink
            |                          |
         172.18.0.2             172.18.0.1 (ví dụ)

B. Docker Engine trên Linux (host)
App container -> dùng network namespace của host -> host routing -> uplink
                 (không có container eth0 riêng do Docker tạo cho host mode)

C. Docker Swarm nhiều node (overlay)
Container A -> overlay endpoint -> VXLAN/underlay giữa node -> Container B
                  |                   UDP transport                  |

D. Docker Desktop trên Windows/macOS
Container Linux -> Linux VM/WSL2 backend -> Desktop forwarding/NAT
                    -> host Windows/macOS -> physical/VPN network
~~~

Trong A, `172.18.0.2` là IP **bên trong container**; remote server có thể thấy source là IP của host sau SNAT. Trong B, process container trên **Docker Engine Linux native** dùng host network namespace và cạnh tranh trực tiếp cổng với process host. Trong C, IP overlay không đồng nghĩa IP underlay của node; VXLAN có thể chở packet giữa nodes. Trong D, Linux bridge của Docker thường nằm **trong Linux VM/WSL backend**, không phải một Ethernet bridge tương ứng có thể truy cập trực tiếp từ Windows LAN.

### 1.2. Bảng định hướng nhanh

| Tiêu chí | Bridge (Linux Engine) | Host (Linux Engine native) | Overlay (Docker Swarm) |
| --- | --- | --- | --- |
| Phạm vi thông thường | Một Docker Engine host | Chung network namespace host | Nhiều Docker Swarm nodes |
| Container có IP riêng? | Có, trên bridge subnet | Không có IP độc lập do driver host | Có endpoint IP trên overlay network |
| Chuyển traffic | veth/bridge, Linux routing/NAT | Linux network stack/route của host | Endpoint overlay, đóng gói/định tuyến qua underlay |
| DNS tên container/service | User-defined bridge có Docker embedded DNS | Dùng DNS stack/cấu hình của host mode và ứng dụng | Service discovery Swarm trên network dùng chung |
| Port publish từ container | Thường dùng `-p` cho truy cập từ ngoài host | `-p` bị bỏ qua/không có ý nghĩa; app listen trực tiếp trên host port | Swarm service có thể publish ingress hoặc host mode |
| Host/guest isolation | Network namespace container riêng | Chia sẻ network namespace với host | Mỗi task/endpoint nằm trong ngăn xếp và overlay context |
| Dấu hiệu lỗi hay gặp | DNS/service name, port mapping, SNAT, host firewall, bind | Port conflict, listener bind, host firewall/route | Node-to-node UDP/VXLAN, MTU, membership, service VIP/ingress |
| Điều không nên suy | Bridge IP phải truy cập được từ mọi máy LAN | Docker Desktop host mode giống hệt Linux namespace | Một overlay tự hoạt động giữa mọi Docker hosts không tham gia Swarm |

**Quan trọng:** Bảng mô tả **Docker Engine Linux và Docker Swarm**. Docker Desktop có tính năng host networking trên những bản hỗ trợ với điều kiện/giới hạn riêng, không nhất thiết lộ network interfaces hoặc L2 như engine Linux native. Một Kubernetes CNI overlay (Flannel/Calico VXLAN, v.v.) **không đồng nghĩa** Docker Swarm overlay driver dù cùng dùng thuật ngữ overlay.

### 1.3. Ba khái niệm phải tách

- **Network driver:** `bridge`, `host`, `overlay`, hoặc loại khác như `none`, `macvlan`, `ipvlan`. Driver định nghĩa cách endpoint của container nối mạng.
- **Network scope:** local hoặc swarm tùy driver và network object. Một bridge user-defined thông thường chỉ tồn tại **trên một Engine**, còn overlay Swarm phục vụ liên node.
- **Orchestrator/runtime context:** `docker run`, Docker Compose, Docker Swarm service, Docker Desktop/WSL2 hoặc Kubernetes. “Có Docker” không có nghĩa đang dùng Swarm overlay.

Mỗi sự cố phải ghi **driver + scope + deployment + OS/backend**, không chỉ một chữ “network”.

## 2. Quy tắc chẩn đoán: từ nguồn và đích cụ thể, không từ tên mạng

### 2.1. Sơ đồ các điểm đo

~~~text
Client ngoài host
     |
     | TCP A tới hostIP:publishedPort
     v
[Host NIC / firewall / NAT]
     |
     | Chuyển đến containerIP:containerPort
     v
[Container eth0 -> ứng dụng listen]

Có thể có:
- proxy/LB ở ngoài host
- Docker Desktop VM và host-side forwarding
- container-to-container bridge trực tiếp (không publish)
- Swarm ingress routing mesh
- overlay VXLAN qua nodes khác
~~~

Nếu người dùng báo “container không truy cập được”, cần ghi chính xác:

1. **Nguồn:** container A, Docker host, máy LAN, WSL, node Swarm khác hay Internet?
2. **Đích:** service name, container IP, host IP, VIP, domain, gateway hay LB?
3. **Protocol/port:** TCP/443, TCP/8080, UDP/53, UDP/4789, gRPC/HTTP2?
4. **Đường đi:** cùng bridge, khác bridge, host publish, overlay peer, ingress published port hay VPN?
5. **Thời điểm:** lúc tạo task, lúc DNS resolve hay lúc timeout? Có deploy/restart/tạo network gần đó không?

Không dùng một phép `ping` từ host để kết luận Docker DNS, NAT, TLS và Swarm service discovery đều hoạt động.

### 2.2. Tách các lớp lỗi

| Lớp | Câu hỏi | Dữ liệu tối thiểu |
| --- | --- | --- |
| Runtime/orchestrator | Container, task và network có tồn tại/attach? | `docker ps`, `docker inspect`, `docker service ps` nếu Swarm |
| DNS | Tên có phân giải? Được server nào trả IP gì? | `getent hosts`/`resolv.conf`/Docker DNS/service VIP |
| IP/route | Source, đích, gateway và interface nào? | `ip addr`, `ip route get` trong đúng netns; host routes |
| L2/virtual forwarding | veth/bridge/vSwitch có kết nối đúng? | Host link/bridge, network inspect, counters |
| NAT/publish/firewall | Port được publish ở đâu, traffic được cho phép chiều nào? | `docker port`, host firewall/NAT policy, cloud ACL |
| TCP/UDP | SYN và phản hồi đi tới đâu? | `ss`, TCP test, PCAP với đúng điểm đo |
| TLS/HTTP/gRPC | Chứng thư, SNI, status, application endpoint? | `curl`, logs, traces, upstream response |

Ví dụ: DNS container trả đúng IP của service nhưng SYN bị drop giữa các Swarm nodes là lỗi **data plane**, không phải Docker DNS. TCP connect được tới published port nhưng HTTP 404 là bằng chứng đã lên L7, chưa phải “bridge không hoạt động”.

## 3. Bridge: mạng cục bộ của một Docker Engine

### 3.1. Default bridge và user-defined bridge

Docker Engine trên Linux thường có default bridge (thường là `bridge`, phía Linux thường thấy `docker0`) và có thể tạo nhiều **user-defined bridge networks**.

| Thuộc tính | Default `bridge` | User-defined bridge |
| --- | --- | --- |
| Phạm vi | Local host | Local host |
| Kết nối container khi không chỉ định network | Thường là default bridge của Engine | Container phải được gắn vào network tương ứng |
| DNS theo tên container | Không cung cấp cùng mức tự động name resolution như user-defined bridge; các cơ chế legacy khác có thể tồn tại | Embedded DNS thường hỗ trợ container names, aliases, Compose service names trên cùng network |
| Phân đoạn | Nhiều container mặc định chung bridge | Tạo nhiều networks để tách nhóm workload |
| Truy cập giữa hai container cùng network | Theo địa chỉ/port và chính sách áp dụng | Theo IP hoặc tên/alias, tùy service listener |
| Đến container ở network khác | Cần route, publish/proxy hoặc mạng chung được thiết kế | Không tự thấy mọi network khác chỉ vì cùng host |

**Không dùng tên `docker0` để đại diện cho mọi user-defined bridge.** User-defined bridge trên Linux có thể có interface kiểu `br-<network-id>`. Tên host interface, subnet, gateway và cách Docker quản lý firewall phụ thuộc Engine/driver và platform.

### 3.2. Đường đi container-to-container trong cùng bridge

~~~text
Container web                            Container api
eth0 172.18.0.5                          eth0 172.18.0.6
       |                                        ^
       v                                        |
      veth --- Linux bridge (br-...) --- veth --
       \_________ same user bridge ___________/

web -> api:8080:
  Docker embedded DNS resolve "api" -> container address
  TCP 172.18.0.5:ephemeral -> 172.18.0.6:8080
  Không cần publish port ra host để web gọi api trên cùng network.
~~~

IP và interface là minh họa. Hai container cần **cùng network** (hoặc topology định tuyến phù hợp) và service cần listen trên địa chỉ mà peer có thể truy cập. Nếu API chỉ bind `127.0.0.1:8080` **bên trong container api**, container web thường không thể gọi `172.18.0.6:8080`; đổi network driver không giải quyết được listener bind sai.

### 3.3. Tên service trong Docker Compose

Một dự án Compose thường tạo user-defined bridge mặc định kiểu `<project>_default`; các services gắn vào cùng network có thể phân giải **service name** qua Docker embedded DNS, ví dụ `api`.

~~~yaml
# Ví dụ mô tả Compose, không phải lệnh triển khai production.
services:
  web:
    image: example/web:lab
    networks: [appnet]
  api:
    image: example/api:lab
    networks: [appnet]
    expose:
      - "8080"

networks:
  appnet: {}
~~~

Trong ví dụ, `web` dùng `http://api:8080` qua network `appnet` nếu api thật listen TCP/8080. `expose` có vai trò mô tả/khai báo port trong cấu hình; **không thay cho published port** ra host. Khi hai services nằm ở hai Compose projects/networks khác nhau, cùng tên `api` không có nghĩa có DNS connectivity xuyên network. Cần biết actual network attachments, aliases và project scope.

Không chạy `docker compose up` để thử kết nối trong production nếu chưa được phép: nó có thể tạo/đổi container, network và volumes.

### 3.4. Docker embedded DNS thường xuất hiện ở 127.0.0.11

Trong container trên Docker user-defined network, `/etc/resolv.conf` thường có:

~~~text
nameserver 127.0.0.11
options ndots:0
~~~

`127.0.0.11` là endpoint của Docker embedded DNS **trong network namespace/container**, không phải DNS public và không phải địa chỉ loopback host. Docker DNS giải tên/alias phù hợp network và có thể forward các truy vấn bên ngoài tới upstream resolver theo cấu hình Engine.

**Tránh hai suy luận sai:**

1. Container có `nameserver 127.0.0.11` **không** chứng minh mọi tên service trên mọi bridge đều resolve; DNS có phạm vi network.
2. Docker DNS resolve một tên thành IP **không** chứng minh TCP port đang listen hay route/firewall cho phép đến IP đó.

Default bridge, host mode, custom resolv.conf, Docker Desktop và các bản runtime có thể biểu hiện khác. Phải đọc resolver thực của **đúng container**.

### 3.5. Lối ra ngoài: thường có host routing và masquerade

~~~text
Container: 172.18.0.5:43210
    |
  veth / bridge
    |
 Host routing + NAT (nếu Docker/network policy sử dụng)
    |
Host uplink: 192.0.2.47:translated-port
    |
Internet server: 203.0.113.20:443
~~~

Container có thể gửi tới Internet qua host **SNAT/masquerade**, nên remote chỉ thấy IP host/uplink. Nếu corporate VPN chặn forwarded traffic, host có thể truy cập đích nhưng container **không** truy cập được. Một Docker bridge không tự vượt chính sách VPN/host/cloud firewall.

Docker Engine có thể dùng iptables/nftables backends, bridge gateway mode, direct routing hoặc firewall policies tùy phiên bản. Do đó không coi “SNAT luôn tồn tại” là bất biến: cần kiểm tra network driver options và host routing/NAT thực.

### 3.6. Port publishing không giống container listen

Ví dụ ánh xạ khái niệm:

~~~text
Client: 198.51.100.15:50000
        |
        v
Host:   192.0.2.47:18080  (published)
        |
      NAT/proxy/forwarding theo platform
        |
        v
Container api: 172.18.0.6:8080 (target)
~~~

Trong ngữ cảnh Docker bridge, option `-p 18080:8080` thường có nghĩa **host port 18080** chuyển vào **container port 8080**. `-p 127.0.0.1:18080:8080` thường ràng buộc published port với loopback host theo môi trường hỗ trợ. `-p 0.0.0.0:18080:8080` có thể đưa cổng ra nhiều interface host, cần xem firewall và mức độ exposure.

Không nhầm:

- `EXPOSE 8080` trong Dockerfile hoặc Compose `expose`: metadata/khai báo, không tự publish ra ngoài Docker host.
- App process `listen 8080`: cần có listener thực.
- `ports: "18080:8080"` trong Compose: cấu hình published mapping.
- Docker network connectivity: container khác **cùng network** thường gọi thẳng `api:8080` không cần host port 18080.
- **Host firewall/cloud security rules**: có thể vẫn chặn client LAN dù port đã publish.

Port publishing có thể được thực hiện qua NAT/userland forwarding tùy nền tảng/cấu hình; đừng khẳng định một implementation cụ thể khi chưa xem Engine version/backend.

### 3.7. Host gọi container và container gọi host là hai hướng khác

| Nguồn → đích | Cách nghĩ đúng |
| --- | --- |
| Container A → Container B cùng user bridge | Gọi name/IP B + **container port**; không cần `-p`. |
| Host Linux → Container B | Có thể đi trực tiếp container bridge IP trên native Linux hoặc qua published host port tùy thiết kế. |
| LAN peer → Container B | Thường dùng **host IP:published port**; container private IP không mặc định route được từ LAN. |
| Container B → Host Linux | Có thể dùng host gateway address/alias được cấu hình; `127.0.0.1` luôn là loopback **container**, không phải host. |
| Windows host → Linux container Docker Desktop | Thường dùng **published port/host forwarding**, không giả định Windows có route trực tiếp đến Linux bridge IP. |
| Container → external FQDN | Resolver + host route/NAT/VPN/firewall hoặc proxy, khác container-to-container. |

Trên Docker Desktop, tên `host.docker.internal` thường được hỗ trợ để container truy cập host. Trên Docker Engine Linux, alias này **không mặc định có ở mọi phiên bản/cấu hình**; một thiết lập được phép như `--add-host host.docker.internal:host-gateway` có thể được sử dụng khi được thiết kế. Không sửa `/etc/hosts` hoặc `docker run` parameters production chỉ để thử trước khi xác định host-gateway thực.

## 4. Host driver: network namespace của host trên Linux native

### 4.1. Đường đi host mode

~~~text
Linux host:
  eth0: 192.0.2.47
  default gateway: 192.0.2.1
  host loopback: 127.0.0.1

Container chạy --network host:
  process dùng network namespace của host
  TCP/8080 listener cạnh tranh trực tiếp host TCP/8080
  source addresses/route/ports theo host stack
  không có Docker bridge/NAT cho đường host-mode đó
~~~

Điểm quan trọng: **host networking bỏ mức cách ly network namespace của container**, không có container IP độc lập như bridge. Container vẫn có các namespace/cgroup khác và không vì vậy thành “toàn quyền host”; bảo mật phụ thuộc runtime privileges, mounts, capabilities và chính sách.

### 4.2. Không publish port khi đang host mode

Với Linux Docker Engine host networking, tham số `-p`/`--publish` **không có tác dụng dùng để tạo mapping mới** (Docker có thể cảnh báo rằng published ports bị bỏ qua). Nếu app listen `0.0.0.0:8080` trong host netns, nó dùng **host port 8080**, không phải “host port 18080 chuyển vào container 8080”.

~~~text
Bridge:
  host 18080 -> container 8080  (port publish)

Host mode:
  app listen :8080 -> host :8080 trực tiếp
  không có mapping host 18080 -> container 8080 do -p
~~~

**Port conflict:** Nếu host process khác hoặc container host-mode khác đã listen TCP/8080 cùng local address, ứng dụng mới có thể báo `EADDRINUSE`/bind failure. Khi đó kiểm tra `ss -ltnp` trên Linux host và container logs; không đổ lỗi DNS/MTU.

### 4.3. Loopback trong host mode

Ở Docker Engine native Linux host mode, container process dùng cùng host network namespace, nên `127.0.0.1` của process là loopback **host** ở tầng network. Điều này khác `bridge`, nơi `127.0.0.1` của container là loopback container.

Tuy nhiên **không dùng sự thật Linux này để suy cho Docker Desktop Windows/macOS**: host networking trên Docker Desktop khi được hỗ trợ được tích hợp qua backend Desktop, có giới hạn ở mức kết nối TCP/UDP và không cho container truy cập toàn bộ host interface/L2 như native Linux. Điều kiện opt-in và compatibility thay đổi theo bản Desktop. Cần kiểm tra docs/version và đo thực trên hệ đang vận hành trước khi áp dụng expectation của Linux native.

### 4.4. Host networking có lợi/hại gì?

**Lợi ích có thể có:** giảm bước bridge/NAT, dễ quan sát cùng host socket/route trong một số workload, bớt nhầm mapping. **Đổi lại:** giảm cách ly mạng, chiếm host ports, khó chạy nhiều instances listen cùng port, ảnh hưởng host firewall exposure và policy.

Không “sửa” bridge networking bằng cách đổi toàn bộ services sang host mode: có thể tạo port collisions và phơi bày dịch vụ không mong muốn. Phải cân nhắc bảo mật, deployment model, LB và rollback.

### 4.5. Compose host network không phải công cụ sửa DNS

Một service Compose có thể cấu hình `network_mode: host` trên môi trường hỗ trợ. Khi đó nó không còn cùng mô hình DNS user-defined bridge, không tự tìm `api` bằng Docker embedded DNS như một service trên bridge. Nếu ứng dụng đang dùng `http://api:8080` nội bộ, chuyển một service sang host mode có thể **làm hỏng service-name discovery** hoặc chia sẻ namespace dự kiến. Không đổi network_mode mà chưa xét địa chỉ kết nối, DNS, firewall và port collisions.

## 5. Docker Desktop: bridge và host có thêm lớp VM/WSL

### 5.1. Docker Desktop không đồng nghĩa Docker Engine native trên Windows/macOS

~~~text
Windows/macOS CLI
      |
Docker Desktop backend
      |
Linux VM / WSL 2 environment
      |
Docker Engine bridge / container netns
      |
Desktop networking, port forwarding, NAT
      |
Windows/macOS physical adapter / VPN / firewall
~~~

Linux Docker Engine của Docker Desktop thường chạy **trong backend Linux VM/WSL2**, do đó Docker bridge IP không nhất thiết được Windows/macOS host route trực tiếp như khi Docker chạy trên Linux native. Truy cập tới container từ host thường dùng **published port**, không nên ping `172.18.0.6` trên Windows rồi kết luận Docker container không có mạng.

Với Windows, còn phân biệt **Linux containers** và **Windows containers**: network drivers và host/overlay support không thể mặc định giống nhau. Bài tập trung mô hình Linux containers của Docker Engine; khi sử dụng Windows containers/HNS phải kiểm tra driver và backend riêng.

### 5.2. VPN và Docker Desktop có hai tầng chọn đường

Windows host có thể truy cập nội bộ qua corporate VPN trong khi container Linux trong Desktop báo timeout bởi:

- DNS container không đi đúng VPN split DNS/NRPT.
- Backend Linux VM/WSL có route/DNS khác Windows host.
- NAT/forwarded packets không được VPN client cho phép.
- Proxy/`NO_PROXY` settings khác nhau ở CLI, daemon, container và application.
- Firewall Windows/Hyper-V/endpoint security chặn flow từ VM.
- MTU khác do tunnel/NAT overhead.

Không tự đổi Docker DNS thành resolver public nếu tên nội bộ cần split DNS. Nếu Docker CLI chạy trên Windows nhưng daemon remote, các lệnh `docker network inspect` phản ánh **daemon host**, không phải route và adapter của laptop Windows đang cầm CLI.

### 5.3. Host networking trên Desktop là tính năng cần xác minh

Một số Docker Desktop versions hỗ trợ host networking cho Linux containers với điều kiện bật tính năng và giới hạn của Desktop. Điều quan trọng cho chẩn đoán:

- Không giả định nó cho phép container thấy/đổi địa chỉ IP của tất cả physical adapters hoặc giao thức L2 tùy ý.
- Có thể hoạt động ở mức L4/TCP/UDP và backend forwarding, khác native Linux network namespace.
- `-p` không biến thành NAT mapping của bridge khi chọn host mode.
- IPv4/IPv6, Enhanced Container Isolation, rootless hoặc Windows-container compatibility có thể chịu giới hạn phiên bản/cấu hình.
- Phải **đo thử đúng TCP/UDP flow** và ghi Desktop/Engine version, backend và host OS.

Không bật host networking như một “fix” nhanh cho mọi port mapping; nó thay threat model và có thể không sửa được VPN/DNS policy.

## 6. Overlay trong Docker Swarm: mạng logic trên nhiều node

### 6.1. Phân biệt underlay và overlay

~~~text
Node A (underlay 192.0.2.11)         Node B (underlay 192.0.2.12)
  Service task A                       Service task B
  overlay IP: 10.0.2.10                overlay IP: 10.0.2.20
        |                                     ^
        v                                     |
  Overlay endpoint                       Overlay endpoint
        |                                     ^
  VXLAN encapsulation --- underlay IP network --->
             thường UDP 4789 (mặc định Swarm data path)
~~~

**Underlay** là mạng IP thật giữa Docker nodes (LAN/cloud/VPN): phải có route và cho phép lưu lượng cần thiết. **Overlay** tạo network logical giúp tasks trên nodes khác nhau giao tiếp theo IP/service discovery mà không yêu cầu ứng dụng dùng trực tiếp IP underlay.

Không đánh đồng:

- Docker `overlay` driver trong **Swarm**.
- VXLAN bridge/CNI overlay của Kubernetes.
- VPN overlay network (WireGuard, Tailscale, doanh nghiệp) mang tên overlay theo ngữ cảnh rộng.
- Overlay `ingress` phục vụ published-port routing mesh và user-defined overlay service-to-service.

### 6.2. Docker Swarm service-to-service overlay

Một Swarm service gắn vào cùng user-defined overlay network có thể gọi service khác qua tên theo cơ chế Docker service discovery, thường dùng virtual IP/VIP hoặc DNS round-robin tùy endpoint mode.

~~~text
Service front (task on Node A)
   |
   | lookup "api" on app-overlay
   v
Docker DNS service discovery
   |
   +-- VIP (mặc định trong nhiều Swarm services)
   |       |
   |       +-- L4 load distribution to api tasks
   |
   +-- DNSRR nếu service configured endpoint-mode dnsrr
           |
           +-- tên resolve thành IP của tasks phù hợp
~~~

Không kết luận “task B không trả DNS” khi service name trả **VIP chứ không phải IP container/task**; đó có thể là hành vi đúng theo endpoint mode. Khi một task chết/restart, tasks/IP có thể thay; tên service/VIP được thiết kế để giữ ổn định ở mức phù hợp.

### 6.3. Overlay không tự kết nối hai Docker host độc lập

Có hai Docker Engine Linux không thuộc cùng Swarm mà mỗi host có network tự đặt tên `app-overlay` **không có nghĩa** chúng có cùng overlay. Docker Engine overlay driver thông thường cần môi trường Swarm và network/endpoint được quản lý theo Swarm. Standalone container tham gia một overlay Swarm yêu cầu network **attachable** và điều kiện phù hợp; network không tự cho mọi host bất kỳ vào.

Nếu chỉ có Docker Compose trên **một host**, driver `bridge` thường là lựa chọn mặc định phù hợp. Docker Compose không tự triển khai overlay xuyên host; `docker compose up` không có nghĩa đã chạy Swarm scheduler và overlay. Swarm services được triển khai/quản trị bằng các cơ chế Swarm riêng.

### 6.4. Overlay control plane và data plane

Ở cấu hình Swarm Docker Engine thông thường, cần phân biệt các nhóm port theo vai trò:

| Port/giao thức mặc định | Vai trò phổ biến | Lưu ý |
| --- | --- | --- |
| TCP 2377 | Swarm cluster management/control (đặc biệt tới managers) | Không mở public Internet; giới hạn đúng trusted nodes/manager roles. |
| TCP/UDP 7946 | Node discovery/communication giữa Swarm nodes | Traffic membership khác dữ liệu ứng dụng. |
| UDP 4789 | VXLAN overlay data path giữa nodes | Có thể chịu firewall/NAT/MTU/underlay; data-path port có thể cấu hình khác. |

Đây là **các giá trị mặc định thường gặp**, không phải mọi triển khai đều dùng nguyên xi. Security groups, host firewalls, VPN và routing phải theo **địa chỉ và port underlay thực được cluster cấu hình**. Việc mở UDP 4789 ra toàn Internet là rủi ro bảo mật; chỉ mở giữa node peers được phép.

### 6.5. Một Swarm healthy không chứng minh overlay data plane healthy

Các tình huống hay gặp:

- `docker node ls` cho nodes `Ready` nhưng UDP VXLAN giữa node A và B bị firewall drop.
- Manager/control port thông, gossip membership hoạt động nhưng packet ứng dụng bị PMTU blackhole.
- Task A và task B cùng node giao tiếp tốt; khi scheduler đặt B lên node khác thì TCP timeout.
- DNS trả đúng VIP nhưng phía backend task không listen đúng port.
- Host đã publish service, request vào ingress routing mesh khác với internal overlay request.

Bởi vậy cần test **same-node vs cross-node** và phân biệt service-to-service traffic với ingress published port.

### 6.6. Overlay encryption và overhead

Một Docker overlay có thể được tạo với tùy chọn mã hóa dataplane trên nền tảng hỗ trợ; cơ chế và hỗ trợ OS/version cần xác minh. Mã hóa có thể làm tăng CPU/overhead và giảm MTU hữu dụng; đừng coi một route underlay hỗ trợ Ethernet MTU 1500 là bảo đảm inner overlay TCP payload 1500 byte đi trọn.

Khi underlay còn VPN/encapsulation (IPsec, WireGuard, GRE, VLAN stack), cần xem **Path MTU**, inner/outer headers, ICMP fragmentation-needed/Packet Too Big và retransmissions. Không tăng Docker overlay MTU tùy ý để thử; điều chỉnh phải có owner, số đo và rollout/rollback.

## 7. Overlay service network khác Swarm ingress routing mesh

### 7.1. Hai con đường tới một Swarm service

~~~text
(1) Service-to-service trong overlay "app-overlay"

    Front task on Node A -- overlay/VIP/DNS --> API task on Node B
             |                                    ^
             +------ logical overlay dataplane ---+

(2) Client bên ngoài gọi published port

    Client --> Node A:publishedPort (có thể không có task ở Node A)
                         |
                    ingress routing mesh
                         |
                 API task on Node B
~~~

Cả hai có thể dựa trên Swarm networking, nhưng **điểm đầu, published port, VIP/endpoint và network** khác nhau. Một truy cập `front → api:8080` trong cùng overlay không phải phép thử đồng nghĩa với `client → nodeA:18080` qua ingress.

### 7.2. Ingress publish

Swarm routing mesh theo mặc định của một số kiểu published-port cho phép node trong Swarm tiếp nhận published port và chuyển tới task đang chạy trên node khác. Vì vậy:

- **Node không có task** vẫn có thể nhận `nodeIP:publishedPort`, khi ingress routing mesh được cấu hình và hoạt động đúng.
- TCP connection tại public node có thể được chuyển tới backend task ở node khác; backend không nhất thiết thấy địa chỉ nguồn client như khi kết nối trực tiếp.
- Một Swarm service có nhiều replicas có thể được load balance qua VIP/ingress, trong khi service discovery nội bộ dùng overlay và endpoint mode.
- Không nên kết luận “Node A trả lời nên task A ở Node A” chỉ từ published port.

Đối chiếu `docker service ps` để xem task placement, `docker service inspect` để xem published-port mode và `docker network inspect` để biết network loại ingress hay application overlay.

### 7.3. Publish mode=host khác Docker host network driver

Một Swarm service có thể **publish port với `mode=host`**. Đây là **chế độ publish service port**; nó không tự đồng nghĩa task đang dùng Docker `--network host`.

~~~text
Swarm publish mode=ingress:
  Client -> Node A:18080 -> routing mesh -> task trên Node B (nếu đúng)

Swarm publish mode=host:
  Client -> Node B:18080 -> task được publish tại Node B
  Node A không có task tương ứng có thể không listen port ấy.

Docker Engine container --network host (Linux native):
  App listen trực tiếp bằng host network namespace.
  Không dùng Docker bridge port-mapping.
~~~

Nếu publish `mode=host` với port cố định và nhiều replicas trên cùng node, có thể có **port scheduling/conflict constraints**; không tự chuyển mode ingress để né lỗi nếu routing mesh/IP nguồn/client affinity có yêu cầu riêng.

### 7.4. Đừng suy publish từ Dockerfile EXPOSE

Trong Docker Swarm/Compose/Engine, `EXPOSE 8080` chỉ là khai báo metadata, không tự cấu hình inbound router, ingress hay mở host port. Phải kiểm tra **service ports/publish specification**, task listener và firewall thực.

## 8. Quy trình nhận dạng đúng mạng trước khi chẩn đoán

### 8.1. Xác nhận CLI đang nói chuyện với Docker daemon nào

~~~bash
docker version
docker context show
docker info --format '{{.ServerVersion}} {{.OperatingSystem}} swarm={{.Swarm.LocalNodeState}}'
~~~

Chú ý:

- `docker context` có thể trỏ **remote daemon**. Adapter của laptop chạy CLI không nhất thiết là adapter host chạy container.
- `docker version` có thể in riêng Client/Server; network behavior nằm ở **server backend**, không chỉ phiên bản CLI.
- `Swarm.LocalNodeState=inactive` (khi field hỗ trợ) gợi ý daemon này không vận hành Swarm, nên không mặc định có Swarm overlay.
- Nếu `docker info` bị từ chối permission hoặc daemon unreachable, đó là blocker của việc đọc telemetry; **không** chứng minh containers đã mất network.

Không copy output cấu hình daemon/context có chứa credential hoặc internal endpoint lên ticket công khai.

### 8.2. Liệt kê network, driver và scope

~~~bash
docker network ls
docker network ls --filter driver=bridge
docker network ls --filter driver=overlay
~~~

Ví dụ giả định:

~~~text
NETWORK ID   NAME             DRIVER     SCOPE
c9d3...      bridge           bridge     local
a08f...      app_default      bridge     local
9b67...      host             host       local
4f12...      ingress          overlay    swarm
92dd...      app-overlay      overlay    swarm
~~~

Không phải mọi Engine đều có đủ năm dòng: daemon không ở Swarm có thể không có ingress/overlay objects; Docker Desktop/Windows backend có thể có network drivers/objects khác. Cùng **tên** trên hai Docker daemons không có nghĩa là một network liên thông.

### 8.3. Inspect network metadata theo network được giao

~~~bash
docker network inspect app_default
docker network inspect --format '{{.Name}} driver={{.Driver}} scope={{.Scope}} internal={{.Internal}} attachable={{.Attachable}} ingress={{.Ingress}}' app_default
~~~

Những trường đáng kiểm tra:

| Trường | Câu hỏi |
| --- | --- |
| `Driver` | `bridge`, `host`, `overlay` hay driver khác? |
| `Scope` | Network local hay swarm? |
| `IPAM.Config` | Subnet/gateway nào được cấp; có đụng host/VPN subnets không? |
| `Internal` | Network bị giới hạn external connectivity theo cấu hình? |
| `Attachable` | Standalone container có thể attach overlay không, khi có Swarm? |
| `Ingress` | Network dùng cho Swarm ingress routing mesh? |
| `Containers`/endpoints | Container ID, IP và attachment nào xuất hiện? |
| `Options` | Bridge name, MTU/gateway options, driver-specific fields (nếu có). |

Lệnh `docker network inspect` có thể lộ topology/IP nội bộ; giới hạn output đúng network và quyền. Không xem `Network Internal: true` là “mạng hỏng”: đây có thể là chủ đích cô lập egress.

### 8.4. Container đang ở network nào?

~~~bash
docker ps --format 'table {{.Names}}\t{{.ID}}\t{{.Status}}\t{{.Ports}}'
docker inspect --format '{{.Name}} netmode={{.HostConfig.NetworkMode}}' api
docker inspect --format '{{json .NetworkSettings.Networks}}' api
docker port api
~~~

`api` là container name/ID minh họa, phải thay bằng container được phép. `NetworkSettings.Networks` nêu networks, IP, aliases; `HostConfig.NetworkMode` giúp phân biệt `host`, `bridge`, network name hoặc mode đặc biệt. Với Swarm task, dùng cả `docker service inspect`/`docker service ps`, không chỉ một container.

`docker port api` chỉ hiển thị published port mappings khi áp dụng. Không có mapping **không** có nghĩa container-to-container trên cùng bridge không truy cập được; và host mode không dùng port publishing như bridge.

### 8.5. Compose service vs container name

~~~bash
docker compose ps
docker compose config --services
~~~

`docker compose config --services` giúp xem service names mà không xuất toàn bộ configuration có thể chứa secrets. Compose project name/network aliases có thể khác giữa lần deploy, working directory hoặc cờ project. Một container tên `api-1` không mặc định có DNS alias đó ở network khác; kiểm tra actual attachments và DNS trên cùng network.

### 8.6. Swarm metadata và task placement

Trên daemon thuộc Swarm và đúng quyền:

~~~bash
docker node ls
docker service ls
docker service ps api
docker service inspect api
docker network inspect app-overlay
~~~

Lưu ý:

- `docker node ls` và một số service operations yêu cầu truy cập Swarm manager.
- `docker service ps api` thể hiện tasks/nodes/trạng thái; không nhất thiết mô tả network packet path.
- `docker service inspect api` cho endpoint mode, network attachments và published ports của service.
- Một task có thể được reschedule, đổi IP; cần ghi timestamp và task ID đang sống khi đo.
- Không triển khai/redeploy service chỉ để xuất hiện task trên node khác trước khi có approval.

## 9. Quan sát thật trong container: IP, DNS, route và listener

### 9.1. Thực thi công cụ đọc-only trong container được phép

Nếu image/container có sẵn shell/tool tương ứng và có quyền truy cập:

~~~bash
docker exec api sh -c 'ip -br addr; ip route; cat /etc/resolv.conf'
docker exec api sh -c 'getent hosts db || true'
docker exec api sh -c 'ss -ltn || true'
~~~

`docker exec` tạo **một process mới trong container** dù các lệnh bên trong chủ yếu đọc; có thể không phù hợp với container locked-down/distroless/production, và không phải image nào có `sh`, `ip`, `getent`, `ss`. Không tự cài package vào running container hoặc restart nó để có lệnh chẩn đoán. Nếu thiếu tools, ưu tiên inspect metadata, logs/counters, hoặc công cụ quan sát được phê duyệt từ host.

Trong `host` network mode, `ip addr`/`ip route` trong container Linux có thể phản ánh host netns; không vì thấy host eth0 mà kết luận container đang “trên bridge”.

### 9.2. Không dùng localhost sai nơi

~~~text
Container bridge:
  127.0.0.1:8080 -> chính container đó.
  api:8080       -> container/service trên shared Docker network.

Docker Linux host mode:
  127.0.0.1:8080 -> host network namespace.

Docker Desktop:
  localhost forwarding/published ports từ host phụ thuộc backend.
  Không khẳng định mọi container có thể gọi host qua 127.0.0.1.

Swarm:
  api:8080 có thể resolve VIP/tasks trong overlay.
  NodeIP:publishedPort có thể đi ingress/host publish.
~~~

Nếu container A cố gọi `http://localhost:5432` khi database là container B trên bridge, nó đang gọi **chính A**, không phải B. Sửa đúng hostname/DNS/network attachment, không đổi bridge thành host mode theo phản xạ.

### 9.3. Phân biệt DNS fail và TCP fail

Dùng **đúng container/distro**, hostname và port đã được phép:

~~~text
Test A: resolve "api" thành IP gì?
Test B: có route tới IP được trả không?
Test C: TCP connect tới IP:8080 có thành công không?
Test D: HTTP/gRPC có đúng status, hostname và protocol không?
~~~

Ví dụ có `curl` trong container:

~~~bash
docker exec web sh -c 'getent hosts api'
docker exec web sh -c 'curl -sS --connect-timeout 3 --max-time 8 http://api:8080/health'
~~~

Nếu hostname `api` không resolve, kiểm tra network shared, aliases, Docker DNS. Nếu resolve được nhưng `connection refused`, ưu tiên listener/port/process hoặc firewall reject. Nếu timeout, xem routing/firewall/overlay/return path; không gán root cause chỉ từ timeout.

Nếu HTTP trả 404/403, packet đã tới một HTTP endpoint trong phép thử; cần đọc app routing/auth chứ không sửa DNS nếu DNS resolve đúng. Với gRPC, xem TCP/TLS/HTTP2 và `grpc-status` trong trailers khi có, không chỉ HTTP status.

### 9.4. Network namespace và cổng service

Trong bridge, container thường có interface `eth0` và route default qua bridge gateway. Trên cùng bridge, peer traffic có thể đến trực tiếp qua bridge chứ không qua host published port. App trong container cần listen địa chỉ phù hợp:

~~~text
Listen 127.0.0.1:8080:
  Chính container gọi localhost được.
  Container khác gọi containerIP:8080 có thể bị refused/timeout.

Listen 0.0.0.0:8080:
  App nghe mọi IPv4 interfaces trong container netns.
  Tuy vậy Docker network/firewall/policy vẫn có thể chặn peer/host/LAN.
~~~

Một app chỉ có IPv6 `[::]:8080` có thể hoặc không nhận IPv4 tùy socket options; phải kiểm tra thực. Không thay bind thành `0.0.0.0` mà quên authentication, security group hoặc public published-port exposure.

## 10. Bridge path: quan sát veth, route, NAT và host firewall

### 10.1. Trên Linux Docker host native

Nếu là host Linux được phép và có quyền đọc:

~~~bash
date --iso-8601=seconds
ip -br addr
ip -br link
ip route
ip -s link
bridge link
ss -ltn
~~~

Ghi:

- Interface uplink thật `eth0`/`ens...` nào, trạng thái và IP?
- Bridge interfaces `docker0` và `br-...` hiện có hay không?
- Veth peer nào nối với bridge tương ứng?
- Host có route tới container subnet (ví dụ `172.18.0.0/16`) không?
- Docker container có attach đúng network không theo `docker inspect`?
- Host port đang listen/forward thế nào?

**Đừng dùng tên `br-...` để suy ID bằng mắt** khi host có nhiều bridges; dùng network inspect/driver options và interface mapping. Một số Engine dùng nftables backend hoặc mô hình khác; nếu `iptables -t nat` không có chain quen thuộc, không mặc định Docker không NAT.

### 10.2. Port mapping và policy

~~~bash
docker port api
docker inspect --format '{{json .NetworkSettings.Ports}}' api
~~~

Sau đó xem host firewall/NAT theo công cụ và quyền hệ thống:

~~~bash
# Chỉ lệnh xem, không thay rule:
sudo iptables -t nat -S
sudo iptables -S
sudo nft list ruleset
~~~

Các lệnh này có thể in ruleset lớn và thông tin nhạy cảm; chọn lọc output thích hợp cho điều tra. Docker networking, host firewall, nftables, iptables-legacy và cloud security groups có thứ tự/semantics tùy phiên bản. Không tự thêm ACCEPT/DOCKER-USER rule hoặc xóa NAT chain khi chưa xác minh root cause.

**Rủi ro bảo mật:** Một published port bind `0.0.0.0` có thể được truy cập từ ngoài theo Docker/firewall rules dù UI host firewall trông hạn chế. Kiểm tra thực từ **nguồn được phép** và host/cloud policy thay vì suy chỉ từ một danh sách local listeners.

### 10.3. Container → host gateway

Container bridge gọi `127.0.0.1` sẽ quay về **container**, không đến host. Một dịch vụ host cần:

- Bind IP mà container có thể tới (ví dụ bridge gateway/host interface), nếu thiết kế cho phép.
- Có route và firewall phù hợp nguồn container subnet.
- Nếu dùng alias `host.docker.internal`, xác minh nó được hỗ trợ/cấu hình đúng môi trường.
- Không cố gọi host qua IP public/VPN nếu chính sách không cho phép hairpin/self-connect.

Ngược lại, host gọi container bridge IP có thể làm được trên native Linux nhưng từ một Windows/macOS máy khác thường cần published host port; Docker Desktop có backend VM, không cùng L3 route như Linux host.

### 10.4. Trùng subnet Docker với VPN/LAN

Ví dụ:

~~~text
Docker bridge subnet: 172.20.0.0/16
Corporate VPN route: 172.20.0.0/16
Destination internal: 172.20.8.10
~~~

Host có thể chọn **route on-link Docker bridge** thay vì VPN đến corporate host do trùng prefix/metric. Kết quả: Windows/host hoặc container không tới được corporate service dù DNS trả đúng `172.20.8.10`.

Cách điều tra:

1. Ghi Docker network `IPAM.Config`, host route table và VPN routes.
2. `ip route get <actual-internal-ip>` trên Linux host và trong đúng container.
3. Kiểm tra source IP/interface/next hop được chọn, neighbor/ARP khi cần.
4. So trạng thái khi VPN bật/tắt **chỉ nếu được phê duyệt**; không tắt VPN policy theo phản xạ.
5. Nếu trùng subnet được chứng minh, lên kế hoạch **IPAM/subnet change** với owner. Đổi network subnet có thể yêu cầu recreate network/container và làm gián đoạn dịch vụ, không phải chỉnh “live” đơn giản.

Không quy mọi VPN timeout do Docker DNS; phải kiểm tra route prefixes.

## 11. Swarm overlay: test underlay trước và sau dataplane

### 11.1. Control plane không thay cho UDP dataplane

Trên từng node liên quan:

- Xác minh **underlay IP/source** của nodes và route tới nhau.
- Xác minh các node biết nhau qua cluster membership.
- Kiểm tra firewall/security-group đã cho các port Swarm **đúng peer và direction** theo thiết kế.
- Kiểm tra UDP dataplane (thường `4789/udp`) có qua được underlay thật, không chỉ `2377/tcp`.
- Xác nhận task A/B đang ở node nào và cùng **overlay network ID**, không chỉ cùng network name trên hai daemon rời rạc.

Một TCP test tới `2377` thành công không chứng minh VXLAN UDP dataplane thông. Ngược lại, gửi UDP không có phản hồi **không tự chứng minh firewall drop** nếu không có listener/protocol response; cần capture/counters và test protocol đúng.

### 11.2. Same-node vs cross-node là phép đối chứng quan trọng

Giả sử service `front` và `api` trên user overlay `app-overlay`:

~~~text
Scenario A:
  front task và api task cùng Node A -> PASS

Scenario B:
  front task Node A, api task Node B -> TIMEOUT
~~~

Mẫu này hỗ trợ điều tra **cross-node underlay/VXLAN/MTU/firewall**, nhưng chưa đủ kết luận overlay driver bug: task trên Node B cũng có thể không listen, firewall của Node B khác, disk/CPU quá tải hoặc backend service chưa sẵn sàng. Kiểm tra task IP, endpoint mode, listener và node logs cùng thời điểm.

### 11.3. Overlay underlay và MTU

~~~text
Inner TCP/IP packet (container A -> container B)
    |
    +--> Overlay encapsulation (VXLAN over UDP/IP)
             |
             +--> Underlay physical/VPN IP path
                      |
                      +--> Node B decapsulation
                                |
                                +--> Inner packet to task B
~~~

Inner packet size phải nhỏ hơn path MTU sau khi trừ encapsulation overhead. Nếu underlay chứa VPN/tunnel có MTU thấp, inner ICMP/PMTUD bị chặn có thể làm packet nhỏ qua, payload lớn stall.

Dấu hiệu cần quan sát:

- TCP connect/health nhỏ thành công, response lớn timeout.
- Retransmissions tăng quanh kích thước nhất định.
- ICMPv4 Fragmentation Needed / ICMPv6 Packet Too Big bị lọc.
- Underlay ingress/egress counters, encapsulated UDP packets không tới node kia.
- Overlay encryption tăng overhead, CPU/pps bottleneck.

Không đoán một MTU “chuẩn” áp cho mọi Swarm; phải biết underlay IP family, VLAN/VPN, encryption, Docker network MTU và PMTU. Thay MTU/container network có thể yêu cầu recreate rollout, cần test/owner/rollback.

### 11.4. Bắt gói trong cửa sổ được phép

Nếu đã có quyền và lệnh `tcpdump` trên **Linux node thực**, ví dụ giới hạn 100 packets:

~~~bash
# Underlay dataplane thường UDP 4789; chỉ đo ở node được phép.
sudo tcpdump -i ens160 -nn -s 128 -c 100 'udp port 4789'

# Control/gossip, nếu cần hỏi membership theo đúng node pair.
sudo tcpdump -i ens160 -nn -s 128 -c 100 'tcp port 2377 or tcp port 7946 or udp port 7946'
~~~

Phải thay `ens160` bằng đúng underlay interface/VRF/tunnel và port theo cluster; một số hệ dùng data-path port khác. `tcpdump` cần quyền và có thể chứa metadata nhạy cảm. Nếu workload không phát traffic lúc capture, không thấy UDP VXLAN là **bình thường**; không gọi dataplane down.

Trong container/task khác node có thể thu inner TCP nếu cho phép; ở underlay node thu outer VXLAN. Hai capture có **địa chỉ nguồn/đích và packet size khác nhau**, không so bằng string IP container một cách máy móc.

### 11.5. Chọn đúng layer để xác định drop

| Quan sát | Giả thuyết | Bước xác minh |
| --- | --- | --- |
| Container A có SYN tới task B, Node A không có VXLAN UDP outbound | Overlay forwarding/NAT policy hoặc capture sai điểm | Task/endpoint ID, underlay interface/port, logs/capture completeness. |
| Node A gửi VXLAN, Node B không nhận | Underlay firewall/VPN/route/MTU hoặc Node B capture sai | Cặp nodes, outer IP/port, firewall counters/capture đúng chặng. |
| Node B nhận VXLAN nhưng task B không thấy inner SYN | Overlay decapsulation/endpoint/container firewall hoặc capture thiếu | Overlay network membership/task route, node kernel/daemon logs. |
| Task B nhận SYN nhưng không SYN-ACK | Listener, guest local firewall, backlog, app process | `ss` trong task, service logs, backend packet capture. |
| SYN-ACK từ B nhưng A không nhận | Return overlay/underlay route hoặc captures thiếu | TCP tuple/timestamps và capture hai chiều. |
| TCP PASS nhưng HTTP 502/504 | L7 proxy/upstream/backend | HTTP traces, gRPC status, request ID/timeout budget. |

Đối chiếu IP **inner** vs IP **outer**, encapsulation và NAT; đừng quy một UDP packet không thấy trên `ens160` cho firewall nếu traffic thật chạy qua `bond0` hoặc tunnel khác.

## 12. Host mode: xác định port conflict, source và security

### 12.1. Lệnh quan sát host Linux native

~~~bash
ss -ltn
ss -tun
ip -br addr
ip route
docker inspect --format '{{.Name}} mode={{.HostConfig.NetworkMode}}' api
~~~

Nếu container `api` dùng host mode và app báo “address already in use”, xác minh host port trước khi thử đổi network. Một host-mode container có thể trực tiếp listen trên tất cả host interfaces nếu app bind `0.0.0.0`; cần xem host firewall, external ACL và service authentication.

### 12.2. Lỗi do hiểu nhầm `-p`

~~~text
Người vận hành mong:
    host 18080 -> app 8080 trong host-mode container

Thực tế native Linux host mode:
    Không có bridge port mapping.
    App sẽ listen :8080 trên host, không phải :18080.

Lỗi quan sát:
    curl http://host:18080 -> connection refused
    curl http://host:8080  -> có thể thành công (nếu bind/policy đúng)
~~~

Đây là lỗi **cấu hình phương thức công bố port**, không mặc định lỗi TCP stack. Đừng thêm `-p` nhiều lần cho host mode. Sửa compose/service exposure theo yêu cầu và an toàn, sau approval.

### 12.3. Rootless và network drivers phải được kiểm tra riêng

Docker rootless dùng user namespace và networking stack riêng/forwarding (có thể qua rootlesskit/slirp4netns hoặc biến thể), nên khái niệm bridge/host và port accessibility có **caveats** so với rootful native Docker. Không mặc định rootless host networking là “chung netns host vật lý và bind mọi interface”. Xem engine mode và tài liệu của phiên bản trước khi suy source/port.

## 13. Lưu ý cho Kubernetes, containerd và công cụ khác

Tên **overlay** xuất hiện rộng trong Kubernetes CNI, SDN, VPN, nhưng quy tắc Docker Swarm `docker network inspect overlay` không tự áp dụng cho pod networking:

- Kubernetes Pod thường có IP riêng theo CNI; Pod-to-Pod path, NetworkPolicy và Service/ClusterIP quản lý bởi CNI/kube-proxy/eBPF khác Docker Swarm VIP.
- Một cluster dùng VXLAN/encapsulation nhưng không có Swarm overlay object; cần đọc CNI mode/pod netns/node routes.
- `hostNetwork: true` trên Kubernetes có nét giống chia sẻ network namespace node, nhưng scheduling, DNS policy và port conflict theo Pod/Node cần đọc riêng, không coi là Docker host driver.
- Nếu user thực đang debug Kubernetes, không áp blindly các lệnh `docker service ps` hoặc Swarm port 4789; kiểm tra CNI-specific underlay port/encapsulation thật.

Bài này tập trung **Docker Engine/Compose/Swarm**; đưa các công nghệ khác vào chỉ để ngăn suy diễn sai môi trường.

## 14. Quy trình khoanh vùng từ triệu chứng tới điểm lỗi

### Bước 1 — Ghi flow thay vì ghi “Docker mất mạng”

Ví dụ: “`web` trong Compose `store-a` không gọi được `http://api:8080/health` lúc 10:20; DNS `api` trả NXDOMAIN”, hoặc “`front` Swarm task trên Node A timeout tới `api:8080` task trên Node B, nhưng hai tasks cùng Node A lại thành công”.

Ghi container/service name, endpoint, IP thực, protocol/port, node, thời điểm và trạng thái deploy. Không dùng `ping` tới một địa chỉ chưa biết làm tiêu chí thành công.

### Bước 2 — Kiểm tra daemon và network driver

Đọc `docker context show`, `docker version`, `docker network ls` và `docker network inspect <actual-network>`. Xác nhận local bridge, Linux native host, Swarm overlay hay Docker Desktop VM. Nếu context trỏ remote daemon thì không dùng route của laptop làm route Docker host.

### Bước 3 — Xác định network attachment

`docker inspect` hoặc `docker service inspect` cho network ID, aliases, container/task IP, endpoint mode và published ports. Nếu hai services không cùng network, đừng mặc định Docker DNS giải tên lẫn nhau.

### Bước 4 — Kiểm tra resolver theo đúng nguồn

Trong container/guest được phép xem `/etc/resolv.conf`, `getent hosts <name>`; với Swarm kiểm tra VIP/tasks và endpoint mode. Phân biệt `127.0.0.11` với DNS host/VPN. Cần biết ứng dụng có proxy/DNS riêng không.

### Bước 5 — Kiểm tra route/source và listener

Trong container Linux dùng `ip route get`, `ss -ltn` nếu có. Trên Linux host dùng `ip route`, `ss` và network namespaces thực. Với host mode, kiểm tra port trên **host**, không suy có port mapping.

### Bước 6 — Kiểm tra published port/NAT/firewall

`docker port` cho mapping khi áp dụng, `docker inspect` cho host binding và `docker service inspect` cho Swarm publish mode. Kiểm tra host firewall/NAT, cloud ACL và application bind. Một published port trỏ container port 8080 trong khi app chỉ listen 127.0.0.1 bên trong container có thể vẫn không reachable.

### Bước 7 — Tách cùng host và khác node

Nếu bridge: kiểm tra peer trên cùng user-defined bridge. Nếu overlay: so cùng node vs khác node; dưới Swarm cần phân biệt ingress vs service-to-service. Nếu khác node fail, kiểm tra underlay UDP/MTU/ACL và worker placement.

### Bước 8 — Đối chiếu DNS, TCP, TLS, HTTP/gRPC

DNS pass chỉ chứng minh tên trả được IP trong phép thử. TCP connect pass không chứng minh TLS/SNI. HTTP 502/504 có thể do proxy upstream; gRPC có `grpc-status` riêng. Không dùng một thông số để giải thích tất cả.

### Bước 9 — Lấy evidence đúng cửa sổ

Ghi timestamp/timezone, counter deltas, Docker/host/guest logs, TCP sockets, CPU/disk nếu liên quan, packet capture có giới hạn tại đúng interface. Với overlay, so **inner** TCP tại task và **outer** UDP tại node underlay; với bridge NAT, so source trước/sau SNAT.

### Bước 10 — Kết luận có mức độ chắc chắn

Lập bảng **observed / hypothesis / not proven**, đặt một phép đối chứng nhằm loại trừ giả thuyết. Chỉ thay network/subnet/publish mode/firewall/Swarm configuration với owner, approval, baseline và rollback. Không chạy `docker network prune`, restart Docker daemon hoặc redeploy toàn stack theo phỏng đoán.

## 15. Tình huống A — Compose web không giải tên api vì khác bridge

**Bối cảnh giả định:** `web` thuộc Compose project `store-a`, `api` thuộc project `store-b`. Hai dự án tạo user-defined bridges khác nhau. Từ `web`, `getent hosts api` không trả service IP.

**Chẩn đoán có chứng cứ:**

1. `docker network ls` thấy hai local bridges `store-a_default` và `store-b_default`.
2. `docker inspect` cho thấy `web` chỉ attach network A, `api` chỉ attach network B.
3. Embedded DNS `127.0.0.11` trong `web` không có alias `api` trong network chung.
4. Vì DNS name không resolve, chưa thể quy kết TCP/8080 bị firewall chặn.
5. Nếu hai ứng dụng cần giao tiếp, nên có **network chung được thiết kế**, aliases phù hợp, security policy và owner; không tự dùng `--network host` để bỏ cách ly.

**Kết luận:** network attachment/DNS scope là nguyên nhân phù hợp. Một bridge user-defined có tên trên host này không tự là network global của Compose khác hoặc Swarm.

## 16. Tình huống B — Container listen loopback, published port vẫn bị refused

**Bối cảnh:** container `api` trên bridge, host publish `18080:8080`. Bên trong container `curl 127.0.0.1:8080` thành công, nhưng từ host `curl localhost:18080` thất bại.

**Kiểm tra:**

- `docker port api` xác nhận published mapping thật.
- `ss -ltn` trong container cho `127.0.0.1:8080` thay vì container IP/`0.0.0.0`.
- Container khác gọi `api:8080` cũng fail; điều này hỗ trợ giả thuyết app bind loopback.
- Kiểm tra host firewall/NAT cũng cần thiết nếu listener đã đúng, nhưng lúc này app bind là dấu hiệu rõ.
- Không coi metadata `EXPOSE 8080` là bằng chứng app listen mọi interface.

**Kết luận:** listener binding sai so với yêu cầu peer access. Sửa app bind trên network phù hợp **kèm authentication/firewall** và redeploy có kiểm soát, không chỉ thêm `-p` hoặc đổi driver.

## 17. Tình huống C — `--network host` làm `-p` không có tác dụng

**Bối cảnh:** Docker Engine Linux container chạy host mode, app listen :8080. Người trực kỳ vọng `-p 18080:8080` khiến máy khác kết nối vào :18080. Kết quả :18080 refused, :8080 có listener.

**Phân tích:**

- `docker inspect` cho network mode `host`.
- `ss -ltn` trên host cho app listen TCP/8080 trực tiếp.
- `docker port` không có bridge NAT mapping tương ứng.
- Một process host khác có thể chiếm :8080, gây bind failure nếu app mới dùng cùng port.
- Host firewall/cloud ACL ảnh hưởng cổng :8080 trực tiếp.

**Kết luận:** đây là hiểu nhầm **host driver vs bridge published port**, không phải DNS/overlay lỗi. Cần thiết kế chính xác cổng listen/exposure; không chạy host mode chỉ để tránh debug NAT.

## 18. Tình huống D — Docker Desktop Windows không ping được bridge IP

**Bối cảnh:** Linux container chạy qua Docker Desktop Windows/WSL 2 backend, có `172.18.0.6`. `curl.exe http://localhost:18080` từ Windows PASS, nhưng `ping 172.18.0.6` từ Windows FAIL.

**Diễn giải:**

- Bridge IP tồn tại **trong Docker Linux backend**, Windows không nhất thiết có L3 route trực tiếp tới subnet.
- Port publish/forwarding đã cho phép HTTP trên host localhost, đây là path khác với Windows→containerIP.
- ICMP Echo có thể khác TCP port path và bị chặn; ping thất bại không phủ định HTTP success.
- Nếu cần truy cập từ LAN, kiểm tra host binding, Windows firewall, Docker Desktop forwarding và security policy; localhost PASS không tự có nghĩa LAN PASS.

**Kết luận:** Windows không ping trực tiếp private bridge IP có thể là hành vi bình thường của Docker Desktop. Không mở route thủ công tới VM bridge subnet khi chưa hiểu topology và quản trị.

## 19. Tình huống E — Docker bridge subnet trùng route VPN

**Bối cảnh:** Corporate VPN yêu cầu `172.20.0.0/16`; một Docker user-defined bridge cũng sử dụng `172.20.0.0/16`. Container gọi `172.20.8.10:443` bị timeout sau khi cấu hình mới được triển khai.

**Cần đo:**

1. `docker network inspect` xác nhận bridge subnet/IPAM thật.
2. Linux host `ip route get 172.20.8.10` và trong container `ip route get 172.20.8.10`.
3. VPN routes và chính sách split tunnel, interface metrics, ARP/neighbor behavior.
4. DNS `172.20.8.10` có thể hoàn toàn đúng nhưng route on-link Docker bridge lấy mất traffic.
5. Phải có owner/IPAM change plan và rollback nếu thật sự trùng prefix; thay bridge subnet có thể đòi recreate.

**Kết luận:** lỗi **route prefix overlap** hỗ trợ tốt hơn “VPN DNS sai” khi cả record và endpoint đúng. Không tắt VPN policy hoặc chỉnh routing hàng loạt để né xung đột.

## 20. Tình huống F — Swarm same-node PASS, cross-node timeout

**Bối cảnh:** `front` và `api` trên `app-overlay`. Khi scheduler đặt cả hai tasks lên Node A, HTTP/8080 PASS. Khi `api` nằm trên Node B, front timeout.

**Phân tích phân lớp:**

- Network inspect cho cùng overlay ID/scope và tasks attach phù hợp.
- Swarm membership vẫn Healthy/Ready nhưng chưa chứng minh UDP VXLAN giữa hai node.
- `api` task ở Node B thực listen TCP/8080; xem app health và CPU.
- Linux underlay nodes A/B có route, ACL và đúng port data path; UDP 4789 là mặc định thường gặp, có thể custom.
- Có thể còn MTU/encapsulation, encryption overhead, asymmetric route hoặc host firewall.
- Capture ở A/B với đúng source/destination UDP và inner TCP theo thời gian được phép.

**Kết luận có điều kiện:** lỗi cross-node data path là giả thuyết mạnh; **không quy ngay do UDP 4789 bị chặn** khi chưa có drop/capture chứng minh. Không tự mở UDP 4789 cho `0.0.0.0/0`.

## 21. Tình huống G — Overlay packet nhỏ PASS, response lớn timeout

**Bối cảnh:** một health check trên Swarm overlay PASS, nhưng trả response lớn thì TCP retransmission/timeout tăng. Underlay đi qua VPN có MTU thấp hơn dự kiến.

**Điều tra:**

1. Xác định traffic là cùng overlay/task/route hay đã đổi backend.
2. Đo kích thước inner packets, VXLAN outer packets và packet capture điểm nguồn/đích.
3. Kiểm tra outer path MTU, ICMP Fragmentation Needed/Packet Too Big và policy.
4. So overlay encryption, VPN encapsulation và NIC offload/capture artifacts.
5. Dùng phép thử kích thước payload có giới hạn trong lab được phép; không tạo flood.
6. Chỉ sau khi định vị mới cân nhắc giảm overlay/container MTU hoặc sửa PMTUD/ICMP/underlay với owner.

**Kết luận:** PMTU blackhole là ứng viên mạnh khi có **size threshold** và bằng chứng liên quan; không đủ để kết luận chỉ vì “health nhỏ PASS, file lớn FAIL” (disk/app/backpressure cũng có thể gây mẫu tương tự).

## 22. Tình huống H — Swarm ingress trả lời trên node không có task

**Bối cảnh:** service `api` chỉ có task trên Node B. Client kết nối vào `NodeA:18080` vẫn thành công, khiến người trực cho rằng đã có task trên Node A.

**Giải thích:** nếu service published port dùng **ingress routing mesh**, Node A có thể nhận cổng published và chuyển đến task ở Node B. `docker service ps api` cho task placement; `docker service inspect api` cho published-port mode.

Nếu chuyển sang publish `mode=host` trong cấu hình thích hợp, Node A không có task thường **không** nhận cổng đó; đó là hành vi khác, không phải ingress hỏng. Không tự đổi publish mode trên production vì có thể làm thay đổi public endpoint, LB và traffic flow.

## 23. Tình huống I — Swarm service name trả VIP thay vì task IP

**Bối cảnh:** `getent hosts api` trong task `front` trả một IP logic khác các task IP nhìn thấy khi inspect. Người trực kết luận Docker DNS sai.

**Phân tích:**

- Với endpoint mode VIP, tên service có thể phân giải ra VIP thay vì IP của từng task.
- Docker service load balancing có thể chuyển từ VIP tới tasks phù hợp.
- Với DNSRR mode, hostname có thể resolve thành nhiều task IP theo endpoint mode.
- Phải kiểm tra `docker service inspect` và network/service attachments, không chỉ so một IP string.

**Kết luận:** VIP không khớp task IP **có thể là đúng thiết kế**. Nếu DNS resolve nhưng TCP fail, cần xem task listener, overlay forwarding và service endpoint health, không mặc định sửa DNS.

## 24. Tình huống J — Host Docker Desktop truy cập VPN, container không

**Bối cảnh:** Windows host có corporate VPN, Windows `curl.exe` tới intranet PASS; container trên Docker Desktop không phân giải được FQDN hoặc phân giải đúng nhưng TCP timeout.

**Hai nhánh phải tách:**

- **DNS fail:** kiểm tra DNS container, `127.0.0.11`, upstream DNS, Docker Desktop/WSL backend, NRPT/split DNS, app proxy.
- **DNS PASS, TCP fail:** kiểm tra bridge NAT→Desktop VM→Windows VPN, corporate policy đối với forwarded traffic, route overlap, firewall/return path.

Không có cơ sở nói “Docker Desktop networking bug” khi VPN client cố ý cấm guest forwarded traffic. Escalate để dùng giải pháp được bảo mật cho phép, không bypass bằng bridge/host mode tùy ý.

## 25. Tình huống K — Host mode port conflict và lộ dịch vụ

**Bối cảnh:** hai containers được cấu hình `network_mode: host` trên Linux, cả hai muốn listen TCP/9090. Container thứ hai restart liên tục và log `address already in use`.

**Đo:**

- `docker inspect` cho cả hai dùng host network mode.
- `ss -ltnp` trên host chỉ một listener TCP/9090.
- Logs cho thấy process thứ hai bind thất bại.
- Network firewall có thể vô tình cho phép cổng 9090 từ LAN nếu app bind `0.0.0.0`.
- Không có Docker bridge port remapping để dùng host :19090 cho container 2 bằng `-p`.

**Kết luận:** host network **chia sẻ socket namespace và port space**, nên cần thiết kế port unique/đổi driver hoặc proxy theo owner. Không chỉ tăng retry delay vì root cause là port collision.

## 26. Tình huống L — Reverse proxy trả 502, bridge vẫn vận hành

**Bối cảnh:** `web` và `api` cùng user-defined bridge. `getent hosts api` trả đúng IP. Proxy web trả HTTP 502; một số requests khác từ web tới api TCP/8080 vẫn thành công.

**Các khả năng cần xem:**

- Proxy config upstream dùng port khác app listener hoặc protocol HTTPS vs HTTP không khớp.
- API reset connection, crash/restart, TLS handshake upstream fail.
- Pool connection stale, backend process quá tải, timeout budget.
- Container DNS sau redeploy trả IP/task mới, proxy cache upstream IP cũ.
- HTTP 502 là status do proxy tạo; không tự chỉ ra bridge dataplane lỗi.

**Phép đo:** so proxy access/error logs với API logs, `docker inspect`/container events, đúng 5-tuple, TCP connect và TLS/gRPC protocol, packet capture ngắn nếu được phép. Không xóa Docker network để sửa status 502 chưa rõ nguyên nhân.

## 27. Bảng quyết định ngắn theo bằng chứng

| Bằng chứng tại đúng nguồn và thời điểm | Ưu tiên kiểm tra | Không nên suy |
| --- | --- | --- |
| `docker network ls` chỉ có bridge local | Local bridge/Compose | Đang dùng Swarm overlay. |
| Hai Compose services khác networks, name không resolve | Shared network/DNS alias | Firewall giữa hai nodes. |
| `nameserver 127.0.0.11` trên user bridge | Docker embedded DNS | Docker container có IP 127.0.0.11 trên LAN. |
| DNS service PASS, TCP refused | Listener/bind/port/reject policy | DNS hỏng. |
| Container loopback PASS, peer container FAIL | Bind loopback/network attachment | Host port publish luôn sai. |
| Host `18080` publish, app listen `8080` | Mapping/NAT/firewall và app bind | App phải listen `18080` trong container. |
| Linux host mode + `-p` không hoạt động | Host socket/port semantics | Docker bridge thiếu rule. |
| Docker Desktop Windows host không ping containerIP | Backend VM/routing, dùng published port | Container chắc chắn offline. |
| Host VPN PASS, container VPN FAIL | NAT/WSL/desktop proxy, split DNS, guest policy | VPN server chắc chắn down. |
| Bridge IPAM trùng VPN subnet | Route overlap/IPAM | DNS A sai. |
| Swarm Ready, cross-node tasks timeout | Underlay UDP/MTU/firewall hoặc task B lỗi | Overlay data plane chắc chắn thông. |
| Same-node PASS, cross-node FAIL | Cross-node forwarding/VXLAN | UDP 4789 đã xác định bị chặn. |
| Small response PASS, large stall | MTU/PMTUD, loss hoặc app/storage | MTU chắc chắn lỗi. |
| Node không có task vẫn nhận published port | Swarm ingress routing mesh | Task đang chạy trên node nhận. |
| Name trả VIP khác task IP | VIP endpoint mode | Docker DNS bị sai. |
| `Get-NetNat` không thấy NAT Docker Desktop | Backend VM/forwarding/HNS quản lý khác | Không có NAT. |
| Service `EXPOSE 8080` nhưng LAN không tới | Chưa publish hoặc firewall/bind | EXPOSE tự mở cổng LAN. |
| HTTP 502/504 sau TCP connect | Proxy/upstream/TLS/app/timeout | Bridge chắc chắn gây lỗi. |

## 28. Mẫu biên bản chẩn đoán bridge/host/overlay

Tất cả thông tin trong mẫu đều **giả định**, không phải log của hệ thống thật.

~~~yaml
incident_id: NET-DOCKER-20261208-010
lesson: "Phân biệt mạng bridge, host và overlay theo môi trường đang dùng"
status: investigating
incident:
  symptom: "Service front timeout khi api task chạy trên node khác"
  first_seen_at: "2026-12-08T10:20:00+07:00"
  affected_scope: "app-overlay, cross-node requests; chưa xác minh toàn cluster"
  user_impact: "Một số request HTTPS/gRPC timeout"
environment:
  runtime: "Docker Engine trên Linux"
  docker_server_version: "cần lấy từ docker version"
  orchestrator: "Swarm (ví dụ)"
  docker_context: "cần kiểm tra daemon thật"
  node_a_underlay_ip: "192.0.2.11"
  node_b_underlay_ip: "192.0.2.12"
  desktop_backend: "không áp dụng trong ví dụ"
  rootless: "chưa xác minh"
network:
  name: "app-overlay"
  driver: "overlay"
  scope: "swarm"
  ingress: false
  attachable: "chưa xác minh"
  mtu: "chưa đo"
  encrypted: "chưa xác minh"
  data_path_port_udp: "4789 mặc định; cần kiểm chứng config"
  node_peers: "cần đối chiếu membership"
service:
  source_service: "front"
  source_task_node: "Node A"
  target_service: "api"
  target_task_node: "Node B"
  target_container_port: 8080
  endpoint_mode: "VIP hoặc DNSRR; cần xác minh"
  published_port: "không dùng trong test service-to-service"
flow:
  fqdn_or_service_name: "api"
  dns_result: "cần ghi VIP/task IP"
  source_inner_ip: "cần lấy từ task A"
  destination_inner_ip: "cần lấy từ task B"
  source_outer_ip: "192.0.2.11"
  destination_outer_ip: "192.0.2.12"
  protocol: "TCP/8080 (inner), VXLAN UDP (outer)"
  app_request_id: "req-728 (minh họa)"
tests:
  same_node_service_to_service: "PASS theo tình huống giả định"
  cross_node_service_to_service: "TIMEOUT theo tình huống giả định"
  ingress_published_port: "chưa đo; test khác đường"
  dns_inside_task: "chưa xác minh"
  tcp_listener_task_b: "chưa xác minh"
  node_route_underlay: "chưa xác minh"
  udp_4789_capture_or_counters: "chưa có"
  mtu_icmp_pmtud: "chưa xác minh"
observed:
  - "Timeout xuất hiện khi task api chuyển Node B (mẫu giả định)"
hypotheses:
  - "Underlay cross-node UDP không tới đích do firewall/route"
  - "MTU overlay qua VPN/encapsulation bị giới hạn"
  - "Node B task listener hoặc local firewall đang lỗi"
not_proven:
  - "Chưa chứng minh UDP 4789 bị chặn tại một firewall cụ thể"
  - "Chưa chứng minh overlay DNS/VIP sai"
  - "Chưa loại trừ capture drop hoặc task restart"
next_actions:
  - "Rà Docker network/service inspect, placement và listeners"
  - "So underlay A/B routes và firewall counters theo đúng port"
  - "Capture hạn chế inner/outer packet tại A/B nếu được phép"
  - "Kiểm tra MTU/path và task app logs cùng request ID"
changes_made: "Không mở firewall toàn Internet, không xóa network, không redeploy"
owner: "Docker/Swarm platform phối hợp network và service owner"
security:
  credentials_in_ticket: false
  raw_pcap_access: "chỉ người được cấp quyền"
~~~

Báo cáo thực cần ghi exact command/phiên bản, timestamp có timezone, node/interface, 5-tuple trước và sau NAT/encapsulation, packet count/drop stats và nguồn chứng cứ. Không xuất toàn bộ `docker inspect` hoặc môi trường process lên nơi công khai nếu chúng lộ private keys, secrets, registry credentials hay IP topology nhạy cảm.

## 29. Bài tập thực hành và đáp án định hướng

### Bài A — Default bridge khác user-defined bridge

**Đề:** Hai containers trên user-defined bridge gọi nhau qua tên `api` được, nhưng khi chuyển client container sang default `bridge` thì `getent hosts api` fail. Docker DNS hỏng?

**Đáp án:** Chưa. Embedded DNS/name discovery thường có scope theo user-defined network; default bridge không có cùng cơ chế name resolution tự động. Kiểm tra network attachments/aliases; không tự sửa resolver public.

### Bài B — Compose `expose` không publish port

**Đề:** Compose `api` có `expose: ["8080"]`, `web` cùng network gọi `api:8080` thành công, máy LAN không gọi `host:8080` được. Có mâu thuẫn không?

**Đáp án:** Không. `expose` không tự publish host port; local peer giao tiếp trực tiếp qua bridge. Để từ LAN vào cần publish/bind/firewall theo thiết kế được duyệt.

### Bài C — Host port khác container port

**Đề:** Mapping `18080:8080`, bên trong container server listen `0.0.0.0:8080`. Client ngoài host nên thử cổng nào?

**Đáp án:** Thường `hostIP:18080` (và phải có firewall/policy phù hợp). Container peer trong cùng bridge gọi `api:8080`. Không bắt app đổi listen sang 18080.

### Bài D — Container `127.0.0.1`

**Đề:** Container web gọi `127.0.0.1:5432`, database ở container db cùng bridge. Vì sao refused?

**Đáp án:** Loopback của web trỏ về chính web, không phải db. Dùng tên/địa chỉ db và container port đúng, đồng thời kiểm tra listener và shared network.

### Bài E — Docker Linux host mode và `-p`

**Đề:** App trong host-mode container listen :8080, operator dùng `-p 18080:8080` nhưng `host:18080` refused. Có phải Docker NAT thiếu rule?

**Đáp án:** Không. Host mode trên Linux native không dùng bridge port publishing. App listen trực tiếp host :8080; kiểm tra `ss`, firewall và conflicts.

### Bài F — Desktop Windows bridge IP

**Đề:** Windows `curl.exe localhost:18080` PASS nhưng `ping 172.18.0.6` FAIL. Kết luận?

**Đáp án:** Docker Desktop Linux bridge nằm trong VM/WSL backend, Windows không nhất thiết route trực tiếp bridge IP. Host published forwarding có thể vẫn hoạt động; ICMP không tương đương TCP.

### Bài G — Docker `context` đang trỏ remote

**Đề:** Laptop dùng Docker CLI, `docker network inspect` thấy subnet Docker ở server khác. Có được dùng `route print` laptop để giải thích host NAT của container?

**Đáp án:** Không. Network path thuộc **daemon/host runtime thực**; phải xác định Docker context, server OS, host routes/firewall và nguồn chạy container.

### Bài H — DNS `127.0.0.11`

**Đề:** Container `/etc/resolv.conf` ghi `nameserver 127.0.0.11`. Đây có phải DNS loopback Windows host?

**Đáp án:** Không. Trong Docker user-defined network, đây thường là Docker embedded DNS endpoint trong container namespace. Nó có phạm vi aliases/networks phù hợp; không có nghĩa host DNS public hỏng.

### Bài I — Bridge subnet trùng VPN

**Đề:** Docker bridge và corporate VPN đều dùng `172.20.0.0/16`. DNS nội bộ trả đúng `172.20.8.10` nhưng container không kết nối. Đo gì?

**Đáp án:** `docker network inspect` IPAM, host/guest routes `ip route get`, VPN route/metric/next hop; nghi prefix overlap. Không chỉnh A record hoặc đổi DNS trước khi kiểm tra route.

### Bài J — Swarm service name trả VIP

**Đề:** `getent hosts api` cho `10.0.2.8`, task API IP là `10.0.2.20`. DNS sai?

**Đáp án:** Chưa. Swarm service endpoint mode VIP thường trả VIP rồi load distribute đến tasks. Xem `docker service inspect` endpoint mode; DNSRR thì semantics khác.

### Bài K — Cross-node vs same-node

**Đề:** Tasks cùng node PASS, khác node TIMEOUT; `docker node ls` vẫn Ready. Vấn đề chắc chắn nằm ở UDP 4789?

**Đáp án:** Chưa. Nghi underlay/VXLAN/MTU/firewall, nhưng phải kiểm tra task listener và service network, port config, capture counters và return path; Swarm Ready không chứng minh overlay dataplane khỏe.

### Bài L — VXLAN MTU

**Đề:** Health TCP request nhỏ PASS, tải body lớn nhiều retransmission trên overlay qua VPN. Vì sao cần xem MTU?

**Đáp án:** VXLAN/VPN encapsulation làm tăng outer overhead; inner payload lớn có thể vượt PMTU. Kiểm tra size threshold, ICMP PTB, capture inner/outer, disk/app và encryption overhead, không tự giảm MTU production.

### Bài M — Swarm ingress trên node không có task

**Đề:** Service API task nằm Node B, client gọi Node A published port vẫn PASS. Scheduler có tự chạy task ẩn trên Node A?

**Đáp án:** Không cần. Ingress routing mesh có thể nhận published port trên Node A và chuyển tới task Node B. Kiểm tra `docker service ps` và published-port mode.

### Bài N — Publish mode host khác host driver

**Đề:** Swarm service có port publish `mode=host`. Có nghĩa task dùng Docker host network driver?

**Đáp án:** Không. Đó là **cách publish port** của Swarm service; network attachment của task vẫn cần inspect riêng. Node không có task có thể không nhận published port này.

### Bài O — Container host-network port collision

**Đề:** Hai host-mode containers đều muốn bind TCP/9090 và container thứ hai báo `EADDRINUSE`. Sửa DNS?

**Đáp án:** Không. Cùng Linux host port namespace dẫn tới collision; xem `ss -ltnp` và logs, thiết kế port/concurrency đúng. `-p` không tạo remap host mode.

### Bài P — Docker Desktop + VPN

**Đề:** Windows host vào intranet qua VPN được, Docker container resolve intranet đúng nhưng TCP timeout. Có nên đặt DNS container thành public DNS?

**Đáp án:** Không. DNS đã trả IP; điều tra backend VM/WSL NAT, guest forwarding VPN policy, route overlap, firewall, proxy và return path. Không bypass enterprise policy.

### Bài Q — HTTP 502 trên bridge

**Đề:** `web` cùng bridge với `api`, DNS và TCP/8080 PASS nhưng reverse proxy trả 502 theo thời điểm. Bridge chắc chắn lỗi?

**Đáp án:** Không. Xem proxy upstream protocol/port/TLS/timeouts, API logs/process/restart/overload, stale connections và request ID. HTTP 502 chỉ là phản hồi ở L7 do gateway/proxy.

### Bài R — Mở firewall rộng để thử overlay

**Đề:** Cross-node Swarm lỗi, người trực đề nghị mở UDP 4789/7946 và TCP 2377 trên toàn Internet. Có hợp lý không?

**Đáp án:** Không. Đây là các cổng có rủi ro bảo mật, chỉ cho phép giữa trusted Swarm nodes và đúng port/addresses theo thiết kế. Cần chứng cứ outer packet/drop, owner, approval và rollback.

### Bài S — Rootless host network

**Đề:** Docker rootless host mode không cho thấy host physical interface như hướng dẫn Docker rootful Linux. Docker đang sai?

**Đáp án:** Chưa. Rootless networking có ngăn xếp forwarding/user namespace riêng; semantics khác. Xác minh rootless/Engine version, backend và test đúng capability, không áp giả định native rootful một cách máy móc.

### Bài T — Kubernetes CNI overlay

**Đề:** Pod trên Kubernetes dùng VXLAN nhưng `docker network ls` không hiện `overlay`. Có thể kết luận cluster không có overlay?

**Đáp án:** Không. Kubernetes CNI tạo dataplane theo hệ riêng, không cần Docker Swarm network object. Phải dùng công cụ/telemetry CNI và pod/node thật, không áp Swarm driver/ports mặc định.

## Checklist cuối buổi chẩn đoán

1. Đã biết **Docker daemon/backend thật** là Linux Engine, Docker Desktop VM/WSL, remote context hay rootless chưa?
2. Có xác định **Docker run/Compose/Swarm/Kubernetes** chứ không chỉ “Docker container” không?
3. Đã ghi **driver bridge/host/overlay, scope local/swarm, IPAM, Internal/Attachable/Ingress**, khi áp dụng?
4. Với bridge, đã phân biệt **default bridge** và **user-defined bridge/Docker DNS 127.0.0.11**?
5. Hai services cần trao đổi có **shared network/aliases** phù hợp, không chỉ tên container giống nhau?
6. Có xác định **container listen address/port** và phân biệt `EXPOSE` với `-p`/Compose `ports` chưa?
7. Có biết `127.0.0.1` trong container bridge là **loopback container**, còn host mode native Linux dùng host netns?
8. Có kiểm tra host mode **không dùng bridge port mapping**, port conflicts và firewall exposure?
9. Docker Desktop có được đối chiếu **host OS/backend VM/WSL/port forwarding** trước khi thử truy cập bridge IP trực tiếp?
10. Nếu có VPN, đã kiểm tra **split DNS/NRPT, guest forwarding, IPAM overlap, host/container routes và proxy**?
11. Nếu overlay, có xác định **Swarm membership, network ID, task placement, VIP/DNSRR, endpoint mode**?
12. Có phân biệt **Swarm ingress routing mesh, publish mode=host và Docker host network driver** chưa?
13. Có xác minh **underlay node-to-node IP/route/firewall/UDP dataplane**, thay vì chỉ Swarm manager/control-port health?
14. Khi khác node fail, đã so **same-node vs cross-node**, task listener, firewall và actual data-path port?
15. Có kiểm tra **MTU/PMTU, VXLAN/VPN/encryption overhead và ICMP PTB** khi tải lớn chậm hơn gói nhỏ?
16. Có phân biệt **DNS, IP route, TCP connect, TLS/SNI, HTTP/gRPC** và error classes khác nhau?
17. Nếu dùng PCAP, có chọn đúng **container inner vs node outer** interface và ghi NAT/encapsulation/timestamps/capture drops?
18. Có tránh lệnh phá trạng thái như `docker network prune`, Docker daemon restart, disable firewall/VPN, redeploy toàn stack trước khi đủ chứng cứ?
19. Biên bản có **observed/hypothesis/not proven**, owner, approvals và phép kiểm chứng lại?
20. Có bảo vệ **cluster addresses, firewall policies, tokens, credentials và raw PCAP** bằng phân quyền thích hợp?

## Ghi nhớ

**Bridge, host và overlay không chỉ là ba tên Docker network: chúng thay đổi network namespace, phạm vi kết nối, DNS, NAT/port publishing và điểm đo.** Bridge thường dùng cho container trên một Engine, user-defined bridge có service-name discovery; host mode trên Linux native chia sẻ host network stack và không tạo `-p` remapping; overlay Docker Swarm kết nối tasks giữa các nodes qua underlay/VXLAN và có thể dùng riêng ingress routing mesh. Docker Desktop, rootless và Kubernetes có những giới hạn hoặc mô hình khác, không thể sao chép nguyên assumptions của Linux Engine. Khi lỗi xuất hiện, hãy xác định **đúng nguồn/đích, driver/scope, host và node, resolver, IP nguồn, route/port mapping, listener, firewall, VXLAN/MTU, TCP/TLS/HTTP**, đối chiếu log và packet capture trên đúng chặng trước khi thay đổi cấu hình theo phỏng đoán.
