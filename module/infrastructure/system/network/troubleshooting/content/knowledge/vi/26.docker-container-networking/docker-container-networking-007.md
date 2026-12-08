# Phân tích NAT, firewall và cổng trên đường vào container

Một dịch vụ web chạy trong Docker trả lời bình thường khi gọi `http://127.0.0.1:8080/health` **từ bên trong container**, nhưng người dùng ở máy khác không truy cập được `http://192.0.2.10:8443/health`. Kỹ thuật viên thấy cấu hình ứng dụng có `EXPOSE 8080` và kết luận firewall chặn cổng 8080. Trên thực tế, `EXPOSE` không tự tạo một cổng public; container có thể chỉ nghe trên `127.0.0.1:8080`, hoặc Docker đã publish **host port 8443 → container port 8080** qua DNAT nhưng gói bị chặn ở một ranh giới khác. Nếu chỉ mở nhầm host port 8080 trên firewall, vấn đề không nhất thiết được giải quyết và bề mặt tấn công có thể tăng.

Bài thuộc chương **Docker và container** của module `NETWORK_TROUBLESHOOTING`. Phù hợp mục tiêu của module, người học bắt đầu từ triệu chứng, phạm vi ảnh hưởng, rồi dùng IP, routing, TCP, NAT/conntrack, firewall, packet capture và log để khoanh vùng lỗi, thay vì xóa rules hay đổi cấu hình theo phỏng đoán. Trọng tâm là **phân tích NAT, firewall và cổng trên đường vào container** trong Docker bridge networking trên Linux; các chế độ host, rootless, IPv6 và những biến thể implementation cũng được phân biệt để tránh áp mô hình sai.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phân biệt host IP, host port, container IP, container port, published port và ứng dụng thực sự đang listen.
2. Giải thích `EXPOSE`, `-p/--publish`, `-P/--publish-all` và Compose `ports` không đồng nghĩa nhau.
3. Đọc `docker ps`, `docker port`, `docker inspect`, cấu hình network và socket trong container.
4. Phác thảo đường đi qua host interface, netfilter DNAT, quyết định route/FORWARD, Docker bridge/veth và network namespace, đồng thời ghi rõ biến thể dùng userland proxy.
5. Phân biệt SNAT/MASQUERADE cho traffic đi ra với reverse translation của một kết nối đã DNAT trên đường vào.
6. Hiểu vì sao một quy tắc firewall chỉ áp ở `INPUT` không nhất thiết kiểm soát được packet đã được chuyển tiếp tới container.
7. Quan sát firewall iptables/nftables, Docker-managed chains, `DOCKER-USER` (nếu backend hỗ trợ) và conntrack mà không sửa rules.
8. Chọn điểm capture trước/sau DNAT, ghép TCP 5-tuple và timestamp để xác định nơi packet bị chặn hoặc mất.
9. Phân biệt host-published cổng IPv4/IPv6, bind localhost/all interfaces, bridge/host/rootless, container-to-container và proxy/ingress.
10. Điều tra TCP/UDP khác nhau, routing chiều về, DNS/TLS/HTTP và khả năng ứng dụng chỉ bind loopback.
11. Dùng bộ lệnh chẩn đoán read-only hoặc phép thử TCP/HTTP có giới hạn trên hệ thống được cấp phép.
12. Viết biên bản có giả thuyết, bằng chứng, điều chưa thể kết luận, owner thay đổi và hậu kiểm.

> **An toàn:** Các IP `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` là dải tài liệu; `172.18.0.0/16` và tên container trong bài chỉ là ví dụ. Các lệnh đo có thể chứa IP, hostnames, rules và dữ liệu nhạy cảm; chỉ chạy trong môi trường được phép. Không chạy `docker run -p` mới, sửa Compose, khởi động lại Docker, flush `iptables/nftables`, tắt UFW/firewalld, đổi `ip_forward`, sửa `DOCKER-USER` hoặc xóa conntrack trên production để “thử cho hết lỗi”. Những thay đổi đó phải được owner xem xét, có rollback và kiểm chứng an ninh.

---

## 2. Phân biệt bốn địa chỉ/cổng trước khi điều tra

Giả sử một ứng dụng trong container nghe TCP `8080`; Docker publish từ host `192.0.2.10:8443` tới container `172.18.0.5:8080`.

```text
External client                   Docker host                     Container
198.51.100.25:52344          192.0.2.10:8443               172.18.0.5:8080
       |                           |                               |
       | SYN dst 192.0.2.10:8443   |                               |
       +-------------------------->| netfilter DNAT/proxy          |
                                   | dst -> 172.18.0.5:8080       |
                                   +------------------------------>|
                                   |             TCP listener 0.0.0.0:8080
       <-----------------------------------------------------------+
                 Reply tracked/retranslated as applicable
```

Cần ghi rõ:

| Thành phần | Ví dụ | Câu hỏi |
|---|---|---|
| Client source | `198.51.100.25:52344` | Client thực đến từ đâu? Sau NAT phía client không? |
| Host destination | `192.0.2.10:8443` | Publish trên host IP/port nào? |
| Container destination | `172.18.0.5:8080` | Đây có phải backend và listener thật? |
| Protocol | TCP | Rule/test có đúng TCP hay nhầm UDP? |
| Network | Docker bridge `app-net` | Host có route/veth vào subnet đó không? |
| Application bind | `0.0.0.0:8080` trong container | App có nhận kết nối đến container IP không? |
| Source sau proxy/NAT | Phụ thuộc path | Container có thấy client IP gốc không? |
| TLS/HTTP identity | `api.internal.example` | SNI/Host có đúng endpoint không? |

Host port và container port **không bắt buộc cùng số**. Bên ngoài gọi TCP/8443, trong container ứng dụng nhận TCP/8080. Một firewall rule nhắm TCP/8080 trên interface internet có thể không tương ứng với đích **trước DNAT**; còn rule ở FORWARD sau DNAT có thể thấy đích container port 8080.

### 2.1. Một container có nhiều IP/đường mạng

Container có thể nối nhiều Docker networks, mỗi network cung cấp địa chỉ và interface riêng. Với bridge networking, bridge mặc định thường có tên `docker0`, nhưng **user-defined bridge** thường có tên kiểu `br-<id>`. Không kết luận tất cả traffic đi qua `docker0`; phải đọc thông tin network thật và xác minh điểm capture.

### 2.2. Port số là thuộc tính của endpoint và protocol

TCP/8443 và UDP/8443 là hai dịch vụ khác nhau. `docker port` hoặc `docker inspect` có thể cho biết `8080/tcp`, `8080/udp`; không gộp. DNS/QUIC/game servers thường dùng UDP; HTTP/1.1 và HTTP/2 phổ biến trên TCP/TLS, còn HTTP/3 dùng QUIC/UDP. Một lần TCP SYN thành công không chứng minh UDP tới cùng số port cũng hoạt động.

## 3. EXPOSE, publish và listen: ba khái niệm không được nhầm

### 3.1. EXPOSE là metadata, không tự mở cổng public

Trong Dockerfile, chỉ thị sau có thể mô tả cổng dự kiến của ứng dụng:

```dockerfile
EXPOSE 8080/tcp
```

Đây là metadata của image, **không buộc process listen** và **không tự publish host port**. Container chỉ listen nếu ứng dụng thực mở socket; Docker chỉ tạo mapping host theo publish/config phù hợp.

### 3.2. -p là mapping hostIP:hostPort:containerPort/protocol

Cú pháp minh họa, **không phải lệnh cần chạy trong bài chẩn đoán**:

```text
-p 192.0.2.10:8443:8080/tcp
```

Ý nghĩa: nhận kết nối TCP trên `192.0.2.10:8443` ở Docker host và đưa tới TCP/8080 của container theo networking mode/implementation hỗ trợ. Không có nghĩa ứng dụng trong container phải listen ở cổng 8443.

Một dạng rút gọn:

```text
-p 8443:8080
```

Có thể bind host port ở nhiều địa chỉ host theo giá trị default binding, thường là `0.0.0.0` nếu không chỉ định host IP, nhưng có thể thay đổi theo Docker daemon/network config và IPv6. Vì vậy **không giả định** thiếu host IP đồng nghĩa chỉ localhost hoặc luôn toàn bộ interfaces; phải đọc published binding thực tế.

### 3.3. Compose ports và expose

Ví dụ YAML **chỉ để giải thích**, không áp dụng lên hệ thống thật:

```yaml
services:
  web:
    image: example/web:latest
    ports:
      - "192.0.2.10:8443:8080/tcp"
    expose:
      - "8080"
```

Trong Compose, `ports` tạo yêu cầu publish, còn `expose` mô tả ports trong network cho service; `expose` **không tự tạo host mapping**. Các containers cùng network có thể truy cập lẫn nhau bằng container IP/service name ở cổng nội bộ mà **không cần publish**, tùy isolation/policy và listener.

### 3.4. -P hoặc publish-all

`-P/--publish-all` có thể tự động publish những ports được `EXPOSE` khai báo lên host ports do Docker chọn. Host port vì vậy có thể **khác và thay đổi khi container được tạo lại**. Khi gặp `0.0.0.0:32770->8080/tcp`, đừng thử cố định `host:8080`; đọc `docker port`/inspect.

### 3.5. Container app phải listen ở địa chỉ phù hợp

Trong namespace của container:

```text
Application listener: 127.0.0.1:8080    (only container loopback)
Docker forward target: 172.18.0.5:8080 (container eth0 address)
```

Nếu app chỉ bind `127.0.0.1`, `curl http://127.0.0.1:8080` **bên trong** có thể PASS nhưng publish từ host tới `172.18.0.5:8080` vẫn FAIL. Cần xác minh `ss -lnt` trong container, application bind config và packet đến container interface.

Không sửa app bind sang `0.0.0.0` vô điều kiện: làm vậy có thể mở rộng phạm vi lắng nghe và cần kiểm soát network/firewall/authentication.

## 4. Đọc trạng thái thật trước khi nghĩ đến firewall

Trên Linux Docker host, các lệnh đọc-only:

```bash
# Liệt kê trạng thái, tên, ports đang publish
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'

# Mapping port của một container cụ thể
docker port webapp

# Metadata port bindings và network endpoints, output JSON
docker inspect --format '{{json .HostConfig.PortBindings}}' webapp
docker inspect --format '{{json .NetworkSettings.Ports}}' webapp
docker inspect --format '{{json .NetworkSettings.Networks}}' webapp

# Mode network thực tế
docker inspect --format '{{.HostConfig.NetworkMode}}' webapp
```

Output giả định:

```text
docker ps:
  NAMES   STATUS         PORTS
  webapp  Up 2 hours     192.0.2.10:8443->8080/tcp

docker port webapp:
  8080/tcp -> 192.0.2.10:8443

NetworkSettings.Networks:
  app-net => IPAddress 172.18.0.5
```

**Đừng chỉ đọc PORTS của `docker ps`**: trường đó có thể liệt kê cả `8080/tcp` được expose mà **không có** `hostIP:hostPort->...`. Nếu image có EXPOSE nhưng `docker port webapp` không có mapping, remote client không tự nhiên có đường vào host port 8080.

### 4.1. Docker context và host đang điều tra

`docker` CLI có thể đang kết nối remote Docker daemon qua context; `docker ps` có thể liệt kê containers của **host khác** với host mà bạn chạy `ip route` hoặc `tcpdump`.

```bash
# Chỉ xem Docker context/endpoint đang chọn
docker context show
docker context ls

# Docker Engine info nếu quyền và chính sách cho phép
docker info
```

`docker info` có thể chứa metadata nhạy cảm; chỉ lưu các trường cần thiết. Chốt rằng Docker daemon, published host IP và host network commands cùng nhắm **một hệ thống** trước khi so output.

### 4.2. Container có đang chạy đúng version/service không?

Container cũ có thể vẫn publish port nhưng ứng dụng đã crash, không có listener, hoặc health check thất bại.

```bash
docker ps --filter name=webapp
docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' webapp
```

Lệnh inspect health ở trên chỉ có ý nghĩa nếu container **được khai báo HEALTHCHECK** và trường Health tồn tại; có thể dùng inspect State dạng JSON để tránh lỗi trường vắng:

```bash
docker inspect --format '{{json .State}}' webapp
```

`docker logs` có thể chứa token, dữ liệu khách hàng và headers; chỉ đọc phạm vi thời gian/người được phép, không xuất cả file log lên ticket công khai.

## 5. Quyết định networking mode trước khi vẽ packet path

| Mode/case | Published port có ý nghĩa gì? | Ranh giới quan sát |
|---|---|---|
| Default/user-defined bridge | Host port thường được NAT/proxy tới container IP:port | Host firewall, bridge/veth, container namespace |
| Host networking trên Linux | Container chia sẻ host network namespace; publish flags không áp như bridge | Host listener và host firewall, không DNAT bridge thường lệ |
| None | Không có interface mạng thông thường ngoài loopback | Không thể mặc định publish ra ngoài |
| Rootless Docker | User-mode networking/port forwarding có thể khác Linux rootful netfilter | RootlessKit, slirp4netns/pasta và user service |
| Docker Desktop | Container chạy trong VM/network backend riêng | Host OS, VM networking, Desktop port forwarding |
| Overlay/Swarm ingress | Service published port có thể qua routing mesh/IPVS/overlay | Nhiều nodes, VIP/task, ingress policy |
| macvlan/ipvlan | Container có thể trực tiếp tham gia L2/L3 theo config | Không mặc định qua bridge DNAT |
| User-defined bridge internal | Có thể hạn chế external connectivity | Kiểm tra gateway/routing/firewall/network options |

**Bài tập chính** dùng Docker Engine **rootful trên Linux, bridge driver, published TCP port**. Không đem nguyên kết luận DOCKER-USER/bridge forwarding sang host network, rootless, Desktop hoặc Swarm khi chưa kiểm tra implementation.

## 6. Chuỗi xử lý điển hình của một packet inbound

Trong một triển khai Docker bridge rootful trên Linux sử dụng netfilter NAT, hình dung:

```text
Client SYN: 198.51.100.25:52344 -> 192.0.2.10:8443
                            |
                     [HOST eth0 RX]
                            |
                     [PREROUTING NAT]
                      DNAT destination
                            |
               172.18.0.5:8080
                            |
                     [ROUTING DECISION]
                     Forward to br-app
                            |
                     [FORWARD FILTER]
                  Docker/firewall policy
                            |
                        [BRIDGE/veth]
                            |
                 [CONTAINER eth0 RX]
                            |
              socket listener 172.18.0.5:8080
                            |
                        [TCP response]
                            |
                  conntrack reverse NAT
                            |
Client sees: reply from 192.0.2.10:8443 (normal published flow)
```

Đây là **một mô hình logic điển hình**, không phải thứ tự tất cả hooks cho mọi version/backend:

- Tùy iptables/nftables backend, Docker có các chains/rules khác nhau.
- Host-local clients thường đi đường `OUTPUT` NAT hoặc userland proxy, không cùng inbound PREROUTING path.
- Userland proxy có thể tạo socket/process riêng và **hai kết nối** ở hai chặng.
- Rootless/Desktop/Swarm có cơ chế forwarding khác.
- IPv6 native routing, bridge gateway mode hoặc direct routing có thể không giống IPv4 DNAT ví dụ.
- Firewall ở cloud/provider hoặc host input ACL có thể drop **trước** lúc gói chạm Docker bridge.

Khi cần xác nhận thật, **đo ở mỗi ranh giới** chứ không suy mọi thứ từ sơ đồ.

### 6.1. Original tuple và translated tuple

Trước DNAT:

```text
SRC 198.51.100.25:52344 -> DST 192.0.2.10:8443/TCP
```

Sau DNAT:

```text
SRC 198.51.100.25:52344 -> DST 172.18.0.5:8080/TCP
```

Gói trả lời thuộc cùng connection được conntrack xử lý reverse translation thích hợp để remote nhìn như đang nói với published host endpoint. Nếu capture trên bridge thấy container trả từ `172.18.0.5:8080` thì **không đồng nghĩa client ngoài Internet trực tiếp nhìn thấy** private source ấy.

### 6.2. Quyết định INPUT hay FORWARD?

Khi gói đến hostIP:hostPort và **được DNAT tới containerIP** trước routing decision, đích sau dịch không còn là host local: packet thường đi nhánh **FORWARD**, không chỉ INPUT. Một quy tắc INPUT allow TCP/8443 không tự chứng minh gói qua FORWARD và Docker-managed chains.

Với **userland proxy**, host có thể có local listener và packet tới host có thể đi nhánh INPUT, sau đó proxy mở kết nối riêng tới container. Vì vậy không đặt một mô hình netfilter duy nhất lên mọi deployment.

## 7. NAT: DNAT khác SNAT/MASQUERADE

- **DNAT**: thay destination IP/port cho packet vào (ví dụ hostIP:8443 → containerIP:8080).
- **SNAT**: thay source IP/port, thường phục vụ egress hay một số tình huống hairpin/bridge.
- **MASQUERADE**: biến thể SNAT chọn địa chỉ source phù hợp interface egress, phổ biến cho container outbound.
- **Conntrack**: theo dõi kết nối, lưu thông tin translation/state phục vụ packet các chiều.

Khi container chủ động truy cập Internet:

```text
Container 172.18.0.5:51515 -> Remote 203.0.113.50:443
 Host egress may SNAT/MASQUERADE 172.18.0.5 -> 192.0.2.10
```

Khi remote truy cập **published host port**, không được nói “MASQUERADE từ container ra host chính là cơ chế publish”. Đường vào dùng DNAT/port forward theo triển khai; đường về thường là reverse mapping của connection được track, và có thể có SNAT bổ sung trong hairpin/proxy cases.

**Điểm mấu chốt:** vẽ **hai tuples** trước/sau NAT và đừng coi IP ở mỗi capture phải giống hệt nhau.

## 8. Đúng cổng nhưng sai địa chỉ bind trên Docker host

Các binding thường gặp:

| Host binding quan sát được | Đường vào dự kiến |
|---|---|
| `127.0.0.1:8443->8080/tcp` | Host loopback, thông thường không mở trực tiếp tới remote ngoài host |
| `192.0.2.10:8443->8080/tcp` | Host IP cụ thể, subject to routing/firewall và Docker version |
| `0.0.0.0:8443->8080/tcp` | Tất cả IPv4 host addresses theo cấu hình hiệu lực |
| `[::]:8443->8080/tcp` | IPv6 bind; dual-stack behavior phụ thuộc backend/config |
| `32770->8080/tcp` | Host port được tự chọn theo publish-all |
| `8080/tcp` (không có arrow) | Port được expose/khai báo, chưa chắc host-published |

Đừng suy `0.0.0.0` là “IP client phải truy cập”. Client cần địa chỉ routable của Docker host hoặc ingress; `0.0.0.0` là wildcard bind, không phải destination address khả dụng trên mạng.

### 8.1. 127.0.0.1 không phải biện pháp bảo mật duy nhất

Publish trên `127.0.0.1` thường nhằm giới hạn truy cập từ chính host, nhưng các phiên bản Docker cũ, mạng cùng L2, direct routing hoặc proxy/backends có thể tạo ngoại lệ. Security phải dựa trên threat model, firewall policy, authentication và phiên bản Engine/OS thật; không tự hứa localhost binding bảo đảm tuyệt đối trong mọi môi trường.

### 8.2. Host IP là IP của host chứ không phải container

Cú pháp:

```text
192.0.2.10:8443:8080
```

Trường đầu là host IP dùng để publish, không phải IP trong container. Nếu host không còn giữ IP đó do DHCP/failover, mapping có thể không hoạt động như mong đợi. Kiểm tra `ip -br addr`, Docker binding và routing/NAT; không sửa hostIP trong compose mà chưa xác nhận owner/HA.

## 9. Cổng trong container: verify listener thật

Nên xác nhận cả service state và socket **trong network namespace của container**.

```bash
# Tùy image, có thể không cài ss
docker exec webapp ss -lnt

# Xem process/container state và log có giới hạn, cần quyền
docker inspect --format '{{json .State}}' webapp
docker logs --since 10m --tail 100 webapp
```

Output giả định:

```text
State: LISTEN local address 127.0.0.1:8080
State: LISTEN local address 0.0.0.0:8080
```

Đây là **hai trạng thái giả định đối lập**, không phải hai dòng được mặc định đồng thời. App chỉ nghe trên container loopback vẫn có thể PASS khi gọi từ container:

```bash
# Chỉ nếu image có curl và endpoint test được phép
docker exec webapp curl --max-time 5 -fsS http://127.0.0.1:8080/health
```

Nhưng kết quả PASS không chứng minh app nghe tại `172.18.0.5:8080` để Docker DNAT. Test riêng tới container IP từ vị trí phù hợp, hoặc đọc socket bind và capture.

### 9.1. Image tối giản có thể không có ss, curl, sh

Distroless/scratch image có thể thiếu shell và công cụ. Lệnh `docker exec webapp ss` lỗi “executable not found” **không chứng minh** network lỗi. Khi đó dùng app logs, metrics, `docker inspect` và capture từ host/network namespace theo quyền được cấp, không cài gói công cụ vào production image chỉ để chẩn đoán.

### 9.2. 0.0.0.0 trong container không tự publish host port

App listen `0.0.0.0:8080` làm socket chấp nhận traffic tới các IPv4 addresses phù hợp trong container namespace, nhưng nếu Docker chưa publish, remote bên ngoài không tự được routing/NAT vào. Hai điều kiện **listener** và **host publishing** là độc lập.

## 10. Host listener: vì sao ss trên host có thể không thấy 8443?

Trong kernel DNAT mode, host có thể không có userspace process `LISTEN :8443`. Packet được DNAT/routed tới container socket. Vì thế:

```bash
# Chỉ đọc host sockets, không tìm thấy không tự chứng minh port chưa publish
sudo ss -lntp
```

Nếu `ss` không thấy `0.0.0.0:8443` nhưng `docker port webapp` và NAT rule tồn tại, đó có thể là behavior hợp lệ. Nếu dùng `docker-proxy` (userland proxy), host có thể thấy process proxy lắng nghe port.

**Không dùng một lệnh ss trên host thay `docker port` + NAT/firewall + container ss**. Ngược lại, một process `LISTEN :8443` trên host không bảo đảm Docker publish tới đúng container; có thể là service khác hoặc proxy bị cấu hình sai.

## 11. Vì sao remote, host-local và container-local tests khác nhau?

Ba phép thử thường bị trộn:

| Điểm gọi | Địa chỉ gọi | Điều được kiểm tra chính |
|---|---|---|
| Bên trong container | `127.0.0.1:8080` | App loopback listener |
| Trên Docker host | `172.18.0.5:8080` | Host→container direct bridge route khi hỗ trợ |
| Trên Docker host | `127.0.0.1:8443` | Host-local published path qua OUTPUT/proxy nếu bind phù hợp |
| Trên Docker host | `192.0.2.10:8443` | Host-local access tới host published address |
| Remote client | `192.0.2.10:8443` | Full ingress path từ mạng ngoài |
| Remote client | `172.18.0.5:8080` | Chỉ khi direct routing tới container subnet thực sự được cấu hình/cho phép |

Host-local request **không nhất thiết đi cùng netfilter hooks và firewall** như remote request. Vì vậy “curl trên host PASS” không phủ định firewall/cloud ACL drop ở chiều ingress từ remote.

Đối với remote, public IP/edge forwarding có thể được NAT bởi router/cloud trước khi tới Docker host; đừng mặc định source/destination bạn thấy tại Docker host trùng nguyên vẹn với client bên ngoài.

## 12. Cấu trúc bài chẩn đoán theo từng ranh giới

Trước khi chạy test, chia đường thành ranh giới để xác định đúng nơi thiếu gói:

```text
A. Client network -> upstream router/cloud firewall
B. Router/cloud -> Docker host NIC
C. Host NIC -> DNAT/policy routing
D. Host FORWARD -> Docker bridge/veth
E. Container eth0 -> listening socket
F. Application -> TLS/HTTP response
G. Container reply -> reverse NAT -> client
```

Mỗi ranh giới có dữ liệu xác minh riêng:

- A/B: traceroute/path, upstream ACL/security group counters, ingress capture.
- C: published host binding, NAT rules, conntrack original/reply tuple.
- D: FORWARD/filter/DOCKER-USER hoặc nftables policy, bridge/veth capture.
- E: container IP, listening port/interface, endpoint app health.
- F: TLS SNI/certificate, HTTP status, app logs.
- G: reply TCP seq/ack, NAT state, egress interface, client capture.

Mục tiêu không phải tìm một rule để đổ lỗi, mà xác định **packet đã đến ranh giới nào và biến mất hay đổi tuple ở đâu**.

## 13. Đọc NAT rules và firewall rules trên Docker host

Trên Linux Docker Engine rootful, Docker có thể thiết lập firewall/NAT rules để publish ports và cô lập bridges. Tuy nhiên backend có thể là **iptables**, iptables frontend dùng nftables, hoặc Docker **nftables backend** tùy cấu hình/phiên bản. Vì vậy không mặc định trên mọi host đều có chain tên `DOCKER` hoặc `DOCKER-USER` trong đúng layout.

### 13.1. Khi backend sử dụng iptables

Những lệnh sau **chỉ xem**, không thay đổi rules:

```bash
# NAT chains/rules; có thể dài và chứa thông tin hạ tầng
sudo iptables -t nat -S

# Filter forwarding policy/rules
sudo iptables -t filter -S FORWARD

# Nếu DOCKER-USER tồn tại trong backend đang dùng
sudo iptables -t filter -S DOCKER-USER

# IPv6 nếu được dùng và backend có ip6tables
sudo ip6tables -t filter -S FORWARD
sudo ip6tables -t nat -S
```

Không phải tất cả lệnh đều thành công trong mọi backend: `iptables: No chain/target/match by that name` có thể nghĩa là **chain đó không tồn tại trong ruleset đang xem**, không phải Docker networking đã hỏng.

Đọc các rule theo:

- Chain/table thực tế, hook và thứ tự jump.
- Match interface nguồn/đích, protocol, source/destination IP:port.
- NAT rule trên host **trước DNAT** so với filter rule nhìn packet **sau DNAT**.
- Rule counter hit (nếu công cụ hỗ trợ đọc) trước/sau một test có kiểm soát.
- Policies accept/drop/reject, ct state established/related và direct routing.
- Docker-managed rules có thể được tái tạo khi daemon/container/network thay đổi.

### 13.2. Khi sử dụng nftables

Quan sát khi host có nftables:

```bash
# Chỉ đọc; output có thể dài, cần quyền phù hợp
sudo nft list ruleset
```

Với nftables backend của Docker, tên tables/chains và hooks có thể khác iptables; cách chèn user policy cũng có thể khác. Đặc biệt **DOCKER-USER không phải cơ chế mặc định tương đương cho nftables backend**. Không cố tạo chain `DOCKER-USER` trong nftables rồi kỳ vọng Docker tự jump vào.

Docker có thể dùng nftables-native rules, hoặc iptables-nft compatibility để tạo chains trong nftables. **Tên công cụ nft không đủ xác định ai sở hữu rule**; cần xem `docker info`, Engine/backend config theo quyền, ruleset và phiên bản. Các lệnh `iptables -S` và `nft list ruleset` có thể đang trình bày những lớp khác nhau, cần đối chiếu tránh đếm trùng.

### 13.3. Những rules có thể do công cụ khác sở hữu

Trên host có thể có:

- UFW hoặc firewalld.
- Docker managed bridge isolation.
- Cloud security group, network ACL, provider edge firewall.
- CNI/eBPF/XDP/tc policies.
- VPN overlay, WireGuard/IPsec.
- Reverse proxy/WAF/rate limiter.

**Không kết luận “không có firewall” khi `iptables -S` rỗng**. Một số filter ở cloud hoặc upstream có thể drop trước host, trong khi nftables backend có rules khác iptables frontend.

## 14. DOCKER-USER: hiểu mục đích và giới hạn

Ở Docker Linux dùng **iptables backend**, chain `DOCKER-USER` thường cho phép operator đặt filter policy trên traffic **được forward** trước một số Docker-managed forwarding rules. Đây là vị trí thường được sử dụng khi muốn kiểm soát packet vào published containers mà không chỉnh chain Docker-managed trực tiếp.

Nhưng cần xác nhận:

1. Host thực dùng backend có `DOCKER-USER` và chain này được gọi trong `FORWARD`.
2. Packet của flow thật đang đi nhánh forwarding, không phải host-local proxy listener.
3. Rule nhìn thấy tuple **sau DNAT** ở filter stage.
4. Rule nằm trước/sau các điều kiện conntrack/state khác theo chain order.
5. Có IPv4 và IPv6 rules riêng nếu cần.
6. Docker daemon/Engine version và firewall manager có ảnh hưởng implementation.

### 14.1. Rule filter nhìn destination port nào?

Ví dụ remote client gọi:

```text
Original: 198.51.100.25:52344 -> 192.0.2.10:8443
Translated: 198.51.100.25:52344 -> 172.18.0.5:8080
```

Ở nhánh `FORWARD` sau DNAT, packet thường có **destination port 8080**, không phải 8443. Vì vậy rule lọc `--dport 8443` trên FORWARD có thể không match packet DNAT như operator nghĩ.

Nếu chính sách cần khớp destination **trước DNAT**, conntrack có thể lưu original destination/port, và iptables conntrack matcher có cơ chế tương ứng như original destination/port fields. Tuy nhiên việc match conntrack original tuple có thể tốn hiệu năng và phụ thuộc backend; nội dung bài chỉ hướng dẫn **đọc trạng thái**, không đề xuất chèn rule mới.

**Bẫy:** “UFW đã cho phép TCP/8443 ở INPUT, vậy container chắc chắn nhận” — sai nếu packet đã đi qua FORWARD/Docker chains và chịu chính sách khác.

### 14.2. Không chèn trực tiếp vào Docker-managed chains

Docker có thể tạo/điều chỉnh rules khi network/containers thay đổi. Thay đổi trực tiếp chain do Docker quản lý có thể bị ghi đè hoặc phá mạng khác. Owner phải xác định firewall ownership, engine backend, policy deployment tool và rollback, không sửa tay một rule vì thấy `DROP`.

## 15. UFW và firewalld: tại sao policy nhìn đúng vẫn có thể không hiệu lực?

Một số hệ thống dùng UFW chỉ thiết lập input rules, trong khi published Docker traffic được DNAT/forward theo Docker rules và chains khác. Do vậy **UFW status** đơn lẻ không chứng minh một published port được chặn hoặc được cho phép.

Các phép quan sát đọc-only, nếu đúng hệ thống:

```bash
# Chỉ đọc host firewall status
sudo ufw status verbose

# Nếu host dùng firewalld, thông tin runtime zones
sudo firewall-cmd --state
sudo firewall-cmd --get-active-zones
sudo firewall-cmd --list-all

# Đối chiếu ruleset thực
sudo iptables -t nat -S
sudo iptables -t filter -S FORWARD
sudo nft list ruleset
```

Docker có thể tích hợp với firewalld theo phiên bản/config, ví dụ bridge interfaces nằm trong zone riêng. **Không gọi mọi firewalld configuration là lỗi** chỉ vì zone name lạ.

Khi remote không vào được nhưng host-local curl PASS:

- Chụp packet ở **host external NIC** xem SYN có tới không.
- Nếu SYN không tới NIC, điều tra cloud SG/router/edge ACL trước UFW.
- Nếu SYN tới, kiểm tra NAT translation, FORWARD/drop counters và bridge capture.
- Nếu bridge nhận SYN, kiểm tra container listener, reply và app.
- Nếu TCP đã hoàn tất nhưng HTTP 403, điều tra app/WAF/authz, không chỉ firewall IP.

**Không chạy `ufw disable` hoặc `systemctl stop firewalld`** để thử mù; có thể phơi toàn bộ host và thay hành vi nhiều applications.

## 16. Conntrack: state và bản đồ hai chiều của kết nối

Connection tracking (conntrack) giữ thông tin flow/NAT translation trên Linux netfilter path. Trong một published-port flow, có thể cần đối chiếu **original tuple**, **reply tuple** và trạng thái TCP.

Ví dụ logic:

```text
Original request:
  198.51.100.25:52344 -> 192.0.2.10:8443

After DNAT:
  198.51.100.25:52344 -> 172.18.0.5:8080

Expected reply through connection:
  172.18.0.5:8080 -> 198.51.100.25:52344
  Reverse NAT as appropriate:
  192.0.2.10:8443 -> 198.51.100.25:52344
```

Bản ghi conntrack thực có thể có một tập original/reply fields khác hình minh họa tùy NAT, TCP state, routing, proxy/hairpin và khả năng công cụ. Không suy kết nối đã **thành công ở ứng dụng** chỉ vì có conntrack entry.

### 16.1. Xem trạng thái với phạm vi hẹp

Khi owner cho phép và host có `conntrack-tools`:

```bash
# Chỉ đọc, lọc protocol và source client; output vẫn có thể chứa dữ liệu hạ tầng
sudo conntrack -L -p tcp --orig-src 198.51.100.25

# Thống kê conntrack nếu có quyền/công cụ
sudo conntrack -S

# Một số mức sử dụng/trần qua sysctl read-only
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
```

Các tùy chọn `--orig-src` phụ thuộc bản `conntrack`; dùng help của tool trên host khi cần. `conntrack -L` có thể tốn tài nguyên trên máy có bảng lớn, vì thế tránh chạy liên tục/không filter ở production.

### 16.2. Không đủ entry không phải lúc nào là “firewall drop”

Conntrack entry có thể:

- Chưa được tạo vì packet chưa tới host.
- Đã expire khi điều tra viên bắt đầu đọc.
- Không tồn tại vì flow đi userland proxy/khác netfilter path.
- Bị bỏ qua bởi notrack/chế độ offload.
- Được quản lý trong network namespace khác.
- Không xuất hiện trong kết quả vì filter sai original tuple.

Nếu `nf_conntrack_count` gần `nf_conntrack_max`, đó là tín hiệu **nguy cơ table pressure**, không tự chứng minh gói cụ thể đã bị drop. Cần counters, kernel logs, timeline và captures.

**Không chạy `conntrack -F` hoặc delete entries** trong bài này; làm vậy gián đoạn các sessions đang sống và mất bằng chứng.

## 17. Hai điểm capture: trước và sau DNAT

Chẩn đoán port publishing tốt nhất khi so các packet ở ranh giới **external NIC** và **Docker bridge/veth**.

Giả sử:

- Client `198.51.100.25`.
- Host external `eth0`, IP `192.0.2.10`.
- Host published TCP/8443.
- Container IP `172.18.0.5`, port TCP/8080.
- Docker bridge interface tên `br-app` **chỉ là tên minh họa**.

### 17.1. Capture tại external NIC

```bash
# Chỉ khi được phép, giới hạn số packet và payload headers
sudo tcpdump -ni eth0 -tttt -s 160 -c 100 \
  'host 198.51.100.25 and tcp port 8443'
```

Ở đây kỳ vọng SYN từ client tới hostIP:8443 **nếu packet thật tới external NIC và không bị chuyển đường khác trước điểm này**.

### 17.2. Capture tại Docker bridge

```bash
# Tên bridge phải xác minh từ Docker network inspect trước
sudo tcpdump -ni br-app -tttt -s 160 -c 100 \
  'host 172.18.0.5 and tcp port 8080'
```

Ở đây có thể thấy translated destination `172.18.0.5:8080` sau DNAT. Nếu capture trước thấy SYN, sau không thấy, điều tra NAT/FORWARD/route/bridge hoặc capture loss. Nếu cả hai thấy SYN tới container nhưng không SYN-ACK, nghi listener, container firewall hoặc reply path.

**Cảnh báo về điểm đo:** `tcpdump -i any` trên Linux có thể thấy cùng flow nhiều lần trên bridge/veth và cooked link types; không coi các record trùng nhau là network retransmission trước khi phân biệt interface. NIC offload có thể làm checksum/packet length trông khác trên host capture.

### 17.3. Phân biệt drop thật với capture thiếu

Nếu không thấy packet:

- Đúng interface/veth và network namespace chưa?
- Đúng TCP/UDP port ở **bên nào của DNAT**?
- Capture bắt đầu trước request chưa?
- BPF có bỏ qua ICMP/TLS proxy chặng khác không?
- Kernel/NIC/capture packet drops bao nhiêu?
- Có rootless/host network/IPv6 path không?
- Có cloud/load balancer forwarding nên host thấy client source đã NAT khác IP giả định không?

**Không kết luận “Docker firewall drop” chỉ vì một PCAP ở sai bridge không có SYN.**

## 18. Gói SYN, SYN-ACK, RST nói gì?

| Quan sát | Các giả thuyết còn lại | Bước phân biệt |
|---|---|---|
| Không thấy SYN tại host NIC | Upstream ACL, DNS sai IP, client route, host khác | Client capture, cloud/router logs |
| SYN tại NIC, không qua bridge | Publish rule, DNAT, FORWARD filter, backend khác | Ruleset, counters, post-DNAT capture |
| SYN tới container IP, không thấy SYN-ACK | Listener chỉ loopback, app không listen, container firewall | Container socket, logs, veth capture |
| SYN tới container, RST phát từ container | Không có listener hoặc process reject | `ss` trong container, app log |
| SYN-ACK rời container nhưng không tới host NIC | Reverse NAT, host forwarding, conntrack, routing | Reply tuples/capture hai phía |
| SYN-ACK ra host NIC nhưng client không nhận | Upstream return path/firewall, client ACL | Client capture, router/SG logs |
| TCP handshake xong, HTTP 404/403 | App routing/authz/WAF hoặc Host header | HTTP request ID, backend log |
| TCP handshake xong, TLS fail | SNI/certificate/CA/mTLS, proxy | TLS diagnostics |
| Chỉ packet lớn timeout | PMTU/ICMP black hole, tunnel overhead | TCP MSS/PTB, two-sided capture |

Một RST cần được quy về **nguồn thật** trong captures/logs; RST có thể do firewall REJECT, TCP stack container hoặc proxy tạo. Một RST không tự khẳng định Docker daemon sinh ra.

## 19. Traffic host-local: OUTPUT/hairpin khác remote ingress

Khi client là process trên **chính Docker host** gọi `127.0.0.1:8443` hoặc `192.0.2.10:8443`, packet không nhất thiết đi external `eth0`. Hệ thống có thể thực hiện host-local NAT qua `OUTPUT` hoặc chuyển qua userland proxy.

Vì vậy:

```text
Docker host local curl to 127.0.0.1:8443: PASS
Remote client curl to 192.0.2.10:8443: FAIL
```

không phải mâu thuẫn. Hai phép thử có thể đi qua firewall hooks khác nhau; ngoài ra nếu publish chỉ `127.0.0.1` thì remote FAIL là dự kiến.

### 19.1. Hairpin từ container tới published host port

Một container gọi published host IP:port để đến container cùng bridge hoặc chính nó có thể dùng **hairpin NAT/proxy**. Điều này phụ thuộc bridge gateway mode, NAT rules, userland proxy, IP family và mạng thực. Trong hairpin, source được ứng dụng nhận có thể là host gateway hoặc một address đã SNAT, không giống original container source.

Không suy từ container-to-container request tới published host port rằng remote Internet path cũng hoạt động. Khi cần, test trực tiếp service name/container IP trong cùng network để phân biệt internal service discovery với published ingress, không chỉnh endpoint production trái thiết kế.

## 20. Rootless Docker, Docker Desktop và host networking

Một mô hình netfilter DNAT/FORWARD của rootful Linux **không dùng nguyên xi** ở mọi triển khai.

### 20.1. Rootless Docker

Trong rootless mode, Docker daemon/network có thể dùng RootlessKit, user-mode port forwarding, slirp4netns hoặc pasta. Traffic từ host port tới container có thể đi qua helper/process thay vì root-owned Docker iptables FORWARD rules thông thường.

Khi debug:

- Xác nhận Docker context/rootless status theo owner.
- `docker port` và `docker inspect` vẫn hữu ích để biết publish intent.
- Tìm helper/process listening nếu có quyền, không mặc định phải có DOCKER-USER.
- Xem rootless networking logs/namespace và host port binding.
- Ghi rõ IP mà container thực thấy: user-mode forwarding có thể thay source IP.

Không chạy rootful iptables flush rồi kỳ vọng sửa rootless port forwarding.

### 20.2. Docker Desktop

Trên Windows/macOS Docker Desktop, container thường nằm trong VM/WSL/network backend riêng. `docker0` trong Linux VM không phải interface host OS hiển thị giống Linux rootful. Published ports có thể được Docker Desktop chuyển tới host thông qua proxy/NAT nhiều lớp.

Phải xác định **máy nào** đang nghe host port, Docker context đang trỏ đâu, OS firewall và Desktop port forward ra sao. Packet capture trên host Windows có thể thấy một chặng khác capture bên trong VM.

### 20.3. Host networking trên Linux

Với `network_mode: host`, container chia sẻ host network namespace; app listen trực tiếp trên host IP/port. Các publish flags có thể bị bỏ qua hoặc không áp dụng theo chế độ này. Không tìm DNAT `host:8443 → container:8080` nếu app thực listen trực tiếp host port `8080`.

Phân tích như một host service: `ss -lntp` trên host, host firewall INPUT, TLS/app logs. Bỏ mô hình bridge khi mode đã khác.

## 21. IPv6 và dual-stack publishing

Đừng mặc định Docker IPv6 có cùng behavior với IPv4:

- Host có thể publish `[::]:8443` hoặc một IPv6 address cụ thể.
- Bridge có thể có hoặc không có IPv6 subnet/forwarding.
- Docker daemon có thể dùng userland proxy hoặc IPv6 NAT/direct routing theo config.
- IPv4-only container và IPv6 host bind có thể dùng forwarder trong vài cấu hình; không tự suy từ output port.
- IPv6 security groups và ip6tables/nftables policy có thể khác IPv4.
- Client có thể chọn AAAA và đi một đường khác A do Happy Eyeballs/connection logic.

Bộ lệnh quan sát:

```bash
# Host addresses IPv4/IPv6
ip -4 address show
ip -6 address show

# Routes và listen sockets
ip -6 route show
sudo ss -lntp

# Docker actual published ports
docker port webapp
docker inspect --format '{{json .NetworkSettings.Ports}}' webapp
```

Nếu HTTPS A hoạt động còn AAAA fail, kiểm tra remote IP thực, host IPv6 route, published IPv6 binding, firewall v6, container v6 listener và proxy; không xóa AAAA hoặc tắt IPv6 cả host khi chưa có bằng chứng/approval.

## 22. UDP publish khác TCP publish

Một container chạy QUIC/HTTP3 trên UDP/443 hoặc game server UDP/27015 có thể cần mapping `/udp`. Cấu hình:

```text
HostIP:8443 -> ContainerIP:8080/tcp
```

**không** mở `UDP/8443` hoặc `UDP/8080`. Khi điều tra phải ghi protocol:

```bash
# Inspect mapping theo transport
docker inspect --format '{{json .NetworkSettings.Ports}}' webapp
docker port webapp
```

Một lệnh `nc -vz host 8443` thường kiểm tra **TCP**, không chứng minh UDP forwarding. UDP không có TCP handshake; không thấy response có thể do app protocol/timeout/response suppression, NAT/conntrack, policy hoặc sai payload test.

Không dùng UDP flood hoặc UDP test rate cao khi không được phép. Với QUIC, cần QUIC endpoint logs/qlog và packet/counter có giới hạn, chứ không suy trực tiếp từ TCP health.

## 23. Docker network inspect: bridge, subnet và options

Để khớp container IP với đúng bridge:

```bash
# Liệt kê networks (chỉ đọc)
docker network ls

# Xem driver/subnet/containers/options, có thể chứa cấu hình nhạy cảm
docker network inspect app-net

# Chọn một số trường nhằm giảm output
docker network inspect --format '{{.Driver}} {{json .IPAM.Config}}' app-net
docker network inspect --format '{{json .Options}}' app-net
```

Ghi lại:

- Network name/ID, driver, scope.
- Bridge name nếu được cấu hình hoặc từ thực tế.
- IPAM subnet/gateway, container endpoint IP.
- Internal mode, enable IPv6.
- Gateway mode và direct routing options khi có.
- Default bridge hay user-defined bridge.
- Docker daemon firewall mode/IPv4 forwarding nếu được cấp quyền xem.

Đừng dựa vào một IP cũ từ ticket khi container được recreate có IP mới. Với user-defined bridge, dịch vụ cùng network thường có DNS/service discovery nội bộ; published host port là một đường khác.

### 23.1. Bridge network isolation không giống cloud firewall

Docker bridge separation thường ngăn containers ở các networks khác tự do giao tiếp theo chính sách được đặt. Nhưng một public host port có thể expose đường vào có chủ đích. Cloud security group vẫn có thể hạn chế remote trước khi gói tới host NIC. Khi debug phải xem **cả hai lớp**, không khẳng định Docker isolation đã thay external firewall.

## 24. Reverse proxy và nhiều lớp port forwarding

Một hệ thống thường có cấu trúc:

```text
Client HTTPS :443
       |
       v
Public Load Balancer / WAF
       |
       v
Nginx/Traefik/Caddy on Docker host :8443
       |
       v
Docker-published backend :8080 or internal service :8080
       |
       v
Application in container
```

Nếu client thấy HTTP 502, có thể TCP/TLS đến proxy **đã tốt**, nhưng proxy không kết nối backend container vì:

- Proxy cấu hình nhầm host port/container port.
- Proxy đặt cùng Docker network nhưng vẫn trỏ `127.0.0.1:8080` (trong **namespace proxy**, không phải backend).
- Container đổi IP, proxy hardcode IP cũ.
- App chỉ bind loopback.
- Ingress firewall/container network isolation.
- HTTPS upstream dùng sai SNI/CA.
- Backend trả 503 hoặc quá tải.

Phải tách **client→proxy** và **proxy→container** thành hai (hoặc nhiều) connections với IP:port riêng, log request ID xuyên chặng. Không đánh đồng HTTP 502 với Docker NAT mặc định.

### 24.1. 127.0.0.1 trong proxy container là của ai?

Nếu reverse proxy và backend ở hai containers khác nhau:

```text
proxy container: 127.0.0.1 = chính proxy container
backend container: 127.0.0.1 = chính backend container
host: 127.0.0.1 = Docker host network namespace
```

Những loopback addresses này **không chỉ về cùng một nơi**. Một Nginx upstream `http://127.0.0.1:8080` trong container proxy thường không tự đến backend khác. Dùng tên service/container network đã được thiết kế khi các containers cùng user-defined network, với đúng listener port và firewall.

### 24.2. TLS termination đổi điểm kiểm tra

Proxy có thể terminate TLS ở :443 rồi upstream HTTP/8080 plaintext. Nếu client HTTPS thành công nhưng backend HTTP lỗi, đây là **hai đoạn giao thức khác nhau**. Không chạy `openssl s_client` tới HTTP plaintext port 8080 rồi kết luận backend TLS hỏng khi backend không được thiết kế TLS.

## 25. Kiểm tra DNS và đường tới đúng Docker host trước khi bắt NAT

Một hostname `api.internal.example` có thể trả IP load balancer, reverse proxy, Docker host hoặc CDN edge. Không mặc định hostname trỏ thẳng `192.0.2.10` chỉ vì host đó đang chạy container.

Các câu hỏi:

1. Client đang gọi hostname/URL/port nào?
2. DNS trả A hay AAAA, và client thật chọn IP nào?
3. Có load balancer/WAF/VPN/NAT upstream không?
4. Port public là :443 hay :8443? Đường dịch có mấy chặng?
5. Cloud SG/edge ACL chặn trước Docker host không?
6. Docker context đang trỏ host nào? Host nào có published binding?
7. Client có proxy bắt buộc không?
8. Lệnh `curl` có đang dùng HTTPS proxy từ environment không?

Nếu hostname trả IP của load balancer `198.51.100.10`, việc chạy `tcpdump -ni eth0 'dst host 198.51.100.10'` trên Docker backend host có thể **không thấy packet** vì LB đã thay destination/source. Cần dựa vào LB target/translation logs và backend host packets thực.

### 25.1. Kiểm tra client request có giới hạn

Trên client test được cho phép:

```bash
# Ví dụ app backend HTTP plaintext trên cổng công khai giả định 8443
curl --verbose --connect-timeout 5 --max-time 15 \
  'http://192.0.2.10:8443/health'
```

Đừng lấy HTTP plaintext ví dụ để thay URL thực nếu dịch vụ được thiết kế HTTPS. Với HTTPS phải dùng URL hostname thật để giữ SNI/Host và certificate verification:

```bash
# Nếu endpoint public thực sự dùng TLS và DNS/route được phép
curl --verbose --connect-timeout 5 --max-time 15 \
  'https://api.internal.example/health'
```

Đọc TCP connect, remote IP, proxy usage, TLS errors, HTTP status và body response. Không dùng `-k` để che certificate mismatch, không bypass corporate proxy nếu policy không cho phép.

## 26. Dùng địa chỉ gốc và đích đúng ở hai phía NAT

Khi nghiên cứu firewall hit counters, cần phân biệt tuple:

| Giai đoạn | Source | Destination |
|---|---|---|
| Client trước mọi NAT | `198.51.100.25:52344` | `192.0.2.10:8443` |
| Host external NIC trước Docker DNAT | Có thể là source đã NAT bởi upstream | Host IP:8443 |
| Host Docker bridge sau Docker DNAT | Original client source hoặc source đã đổi bởi proxy/hairpin | ContainerIP:8080 |
| Container socket | Tùy NAT/proxy path | Local listener :8080 |
| Phản hồi trước reverse NAT | ContainerIP:8080 | Client IP:52344 |
| Phản hồi ngoài host | HostIP:8443 | Client IP:52344 |

Nếu **cloud load balancer hoặc userland proxy** thay source/destination ở một chặng, các giả định về original client IP có thể không đúng. Phải ghi capture thực và logs; không cố ghép theo source chưa xác minh.

### 26.1. Nếu rule FORWARD match dport 8080 thay vì 8443

Bởi DNAT thường xảy ra trước filter FORWARD, một rule matching `dport 8080` và container IP có thể nhìn flow đúng, còn `dport 8443` ở cùng hook không match. Điều này **không có nghĩa host không publish 8443**. Host published port tồn tại ở original destination trước DNAT; rule kiểm tra tại một hook khác quan sát packet đã được dịch.

### 26.2. Nếu conntrack không có entry dự kiến

Xem connection còn sống lúc tra chưa, path có userland proxy không, namespace/backend và filter original fields đã đúng chưa. Đừng dùng absence of entry từ một lần `conntrack -L` để khẳng định firewall DROP, đặc biệt khi bảng có rate cao/expiry hoặc traffic chưa đến host.

## 27. Quy trình chẩn đoán 12 bước không sửa cấu hình

### Bước 1 — Đóng băng một case cụ thể

Ghi request timestamp, source client, hostname, URL/port/protocol, timeout/error, scope (một client hay tất cả), request ID. Không điều tra chỉ bằng câu “Docker port không vào được”.

### Bước 2 — Xác định host/network mode

`docker context show`, `docker inspect ...NetworkMode` và Docker network info. Nếu rootless/Desktop/Swarm/host, chọn sơ đồ đường đi tương ứng thay vì áp Linux rootful bridge.

### Bước 3 — Xác định published binding thực

`docker ps`, `docker port webapp` và `docker inspect .NetworkSettings.Ports`. Viết rõ **hostIP:hostPort/protocol → containerIP:containerPort/protocol**, không chỉ “port 8080”.

### Bước 4 — Xác minh container IP và listener

`docker inspect ...NetworkSettings.Networks`, `docker exec webapp ss -lnt` nếu có, app logs và đúng network namespace. Phân biệt loopback `127.0.0.1` với `0.0.0.0` hoặc container eth0 IP.

### Bước 5 — Thử theo từng vòng từ trong ra ngoài

Chọn những phép thử được phép: trong container `localhost:8080`, host→containerIP:8080, host→published hostIP:8443, remote→hostIP:8443. Không lấy một PASS làm bảo đảm các đường khác.

### Bước 6 — Kiểm tra incoming packet đến Docker host chưa

Capture có giới hạn tại external NIC ở đúng destination/port **trước** DNAT. Nếu không thấy SYN nhưng client có gửi, điều tra upstream route, DNS, LB, SG, NAT trước host và capture accuracy.

### Bước 7 — Xác minh DNAT/port forward implementation

Đọc Docker networking mode, NAT rules/port proxy. Ở Linux rootful iptables backend xem nat chains; ở nft backend đọc nft ruleset; rootless xem port-forward helper. Không tự tạo/xóa rules.

### Bước 8 — Xem FORWARD/host firewall đúng hook

Nếu path được DNAT/forward, xem forwarding filter, DOCKER-USER khi backend iptables dùng chain đó, nftables policies, UFW/firewalld, Docker network isolation. Ghi counter delta đúng khoảng, không diễn giải chỉ số cộng dồn.

### Bước 9 — Capture sau DNAT trên bridge/veth

Xác nhận bridge tên thật; filter containerIP:containerPort. Nếu SYN có đến, tiếp tục container listener/reply. Nếu không, khoanh ranh giới NAT→FORWARD→bridge và kiểm tra capture drop.

### Bước 10 — Xem chiều trả lời và conntrack

Có SYN-ACK đi từ container không? Có tới host external interface với translated source không? Có đến client không? Ghép tuples/seq/ack/timestamp; xem conntrack và return route.

### Bước 11 — Tách network khỏi TLS/HTTP/gRPC

Nếu TCP/QUIC transport hoàn tất, kiểm tra SNI, certificate, HTTP Host, proxy upstream, status codes, request IDs và container logs. Không mở port khi backend trả authz 403.

### Bước 12 — Kết luận và xác minh hậu thay đổi

Báo *đã thấy / chưa thấy / chưa thể kiểm tra*, owner, proposed action và rollback. Sau change được duyệt, xác minh remote end-to-end TCP/TLS/HTTP lẫn security exposure; không chỉ nhìn `docker ps` rồi đóng ticket.

## 28. Bộ câu hỏi quan sát theo triệu chứng

| Triệu chứng | Giả thuyết cần kiểm chứng | Bằng chứng ưu tiên |
|---|---|---|
| Trong container curl localhost PASS, remote FAIL | Listener chỉ loopback; chưa publish; firewall | Container `ss` + `docker port` + hai capture |
| Docker ps chỉ ghi `8080/tcp` | EXPOSE không publish | `docker inspect .NetworkSettings.Ports` |
| Publish `127.0.0.1:8443`, remote FAIL | Chỉ local binding | `docker port` và network security policy |
| Host curl published PASS, remote FAIL | Host-local path khác ingress, cloud SG | External NIC packet capture, upstream ACL |
| External NIC SYN, bridge không có | DNAT/FORWARD/bridge isolation | NAT/filter counters và bridge capture |
| Bridge SYN, không SYN-ACK | Container listener/namespace/app | Container socket, logs, capture |
| Có SYN-ACK ở bridge, không có ở NIC | Reverse path/NAT/conntrack/filter | Conntrack, egress capture |
| Client TCP connected, HTTP 502 | Reverse proxy upstream/app lỗi | Proxy access/upstream logs và backend socket |
| TCP :8443 PASS, UDP :8443 FAIL | Protocol publish/ACL khác nhau | Port mapping tcp/udp, UDP logs |
| Docker host ss không LISTEN :8443 | Kernel DNAT có thể không cần listener host | Docker port, NAT rules, container listener |
| Nhiều containers cùng subnet nhưng chỉ một fail | App listener/port bind/config khác | Per-container inspect/log/capture |
| Chỉ IPv6 FAIL | IPv6 binding/routing/filter khác | IP family, published ports, v6 capture |

Bảng này là **lựa chọn phép thử**, không phải bảng kết luận nguyên nhân chắc chắn. Một sự cố có thể kết hợp DNS/IP, NAT và TLS cùng lúc.

## 29. Tổng hợp một lượt đọc-only trên host

Lệnh theo môi trường Linux Docker Engine (chỉ thực thi khi owner cho phép):

```bash
# Docker scope và port binding
docker context show
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port webapp
docker inspect --format '{{.HostConfig.NetworkMode}}' webapp
docker inspect --format '{{json .NetworkSettings.Ports}}' webapp
docker inspect --format '{{json .NetworkSettings.Networks}}' webapp

# Xác định Docker network đang gắn với container
docker network ls
docker network inspect app-net

# Host interfaces/routes/sockets
ip -br addr
ip -4 route show
sudo ss -lntp

# Packet filtering backend tùy host; các lệnh có thể không áp dụng đồng thời
sudo iptables -t nat -S
sudo iptables -t filter -S FORWARD
sudo nft list ruleset
```

Kết quả từ một lệnh **không phải bắt buộc thành công** trong mọi platform; không cài/chạy công cụ thiếu sẵn bằng cách thay đổi production image/daemon trong bài này. Nếu Docker command đọc metadata bị permission denied, làm việc với owner/cấp quyền đúng phạm vi, không cấp blanket root cho toàn bộ user.

### 29.1. Kiểm tra dấu hiệu sai phiên bản container

`docker inspect` và `docker logs --since` có thể xác nhận container vừa recreate/restart, port mapping đổi hoặc image version khác expected. Một file Compose trên repo không nhất thiết là config **đang chạy**. Cần ưu tiên Docker daemon current inspect và deployment history được owner xác nhận.

## 30. Counter delta: đọc firewall đúng thời điểm

Một rule counter tổng 100.000 hits **không chứng minh** request lỗi vừa rồi match rule; counter có thể tích lũy nhiều ngày và nhiều flows.

Quy trình:

1. Ghi timestamp T0, đọc rule counter tại chain/hook liên quan.
2. Gửi **một** TCP/HTTP test được phép từ source client đã xác định.
3. Ghi timestamp T1, đọc counter lần hai.
4. Tính delta cho **rule cụ thể** và xét traffic nền/cross traffic.
5. Ghép packet capture/conntrack để loại nhầm nhiều flow match cùng rule.
6. Đừng reset counters bằng lệnh thay đổi trạng thái vì mất baseline.

Đối với iptables có thể đọc counters bằng lệnh list read-only:

```bash
# Chỉ xem counters, đừng thêm tham số -Z (zero)
sudo iptables -t filter -L FORWARD -n -v -x

# DOCKER-USER chỉ khi chain thực tồn tại
sudo iptables -t filter -L DOCKER-USER -n -v -x
```

Nếu Docker dùng nftables backend, dùng cách đọc nft counters theo ruleset thực; không tự giả định mọi rule có counter được bật. **Counter không tăng** có thể do packet chưa tới hook, match sai tuple, fast-path/offload khác hoặc đọc nhầm backend.

## 31. Docker daemon có thể quản lý ip_forward và FORWARD policy

Một số cấu hình Docker Engine rootful có thể yêu cầu IPv4 forwarding cho bridge networking, và khi khởi động Docker/network có thể quản lý một số sysctl/firewall policies theo phiên bản/backend. Một policy FORWARD mặc định `DROP` không tự chứng minh container network fail; Docker có thể có explicit allow chains cho traffic cụ thể.

Lệnh xem:

```bash
# Read-only kernel forwarding status
sysctl net.ipv4.ip_forward

# IPv6 forwarding, chỉ có ý nghĩa khi host dùng IPv6
sysctl net.ipv6.conf.all.forwarding

# Read-only filter routes/rules
sudo iptables -t filter -S FORWARD
sudo nft list ruleset
```

Nếu `ip_forward=0` ở rootful bridge deployment cần forward, đó là tín hiệu cần owner xem xét, nhưng vẫn phải xác định path/proxy thực trước khi kết luận. **Không bật sysctl** bằng lệnh trực tiếp trong điều tra; việc bật forwarding có ảnh hưởng bảo mật và các subnet khác.

## 32. MTU, MSS và packet lớn trên đường vào container

Triệu chứng: HTTP health check nhỏ PASS, POST body lớn hoặc TLS handshake stall. Published port có thể hoạt động, nhưng data packets lớn bị mất trong VPN/overlay/cloud network.

Khả năng:

- Docker bridge MTU và host outer interface MTU khác.
- Tunnel/VXLAN/WireGuard/IPsec làm giảm Path MTU.
- TCP SYN MSS quảng bá không phù hợp đường đi.
- ICMPv4 Fragmentation Needed/ICMPv6 Packet Too Big bị lọc.
- PMTUD bị black hole, TCP retransmission tăng.
- NIC TSO/GRO khiến host capture hiển thị length lớn hơn packet on-wire.

Lệnh quan sát:

```bash
# Interface MTUs, không thay đổi
ip -d link show

# Container interface MTU, nếu image có ip
docker exec webapp ip link show

# Filter TCP flow, có thể cần ICMP capture bổ sung theo phạm vi
sudo tcpdump -ni eth0 -s 256 -c 200 \
  'host 198.51.100.25 and (tcp port 8443 or icmp or icmp6)'
```

BPF ICMP rộng có thể thu traffic khác; giới hạn thời gian, nơi lưu và quyền. Không chỉnh Docker daemon MTU hay giảm MSS hàng loạt chỉ vì file upload lỗi; cần evidence packet sizes, PTB, retransmission và hai điểm đo.

## 33. Các trường hợp cổng trùng, cổng động và container thay đổi

Port publishing có thể fail ở deployment do:

- Host port đã có process khác bind.
- Hai containers muốn publish cùng hostIP:hostPort/protocol.
- Container recreate làm host port ngẫu nhiên đổi với `-P`.
- IP của container đổi, reverse proxy hardcode địa chỉ cũ.
- Host IP publish bị gỡ do interface failover.
- Userland proxy/port helper khởi tạo lỗi.
- Container health failing nhưng mapping vẫn hiển thị.

**Quan sát:** `docker ps -a`, `docker inspect .State`, `docker port`, deployment logs và host sockets. Nếu daemon báo “port is already allocated”, đó là deployment port-binding conflict; không suy firewall chặn traffic đã tới socket app.

### 33.1. Không sửa mappings bằng cách publish ra 0.0.0.0 vô ý

Từ một lỗi remote FAIL với bind `127.0.0.1`, thay ngay thành `0.0.0.0` có thể phơi database/admin endpoints ra mạng. Nếu dịch vụ cần được remote dùng, owner phải thiết kế ingress path, firewall source allowlist, TLS/auth, load balancer và audit, rồi mới đổi publish binding.

## 34. Ca thực hành A — EXPOSE 8080 nhưng không có host mapping

**Triệu chứng:** Dockerfile khai báo `EXPOSE 8080`; `docker ps` hiển thị `8080/tcp` nhưng remote `host:8080` timeout.

**Bằng chứng:**

```text
docker port webapp: no published port
docker inspect .NetworkSettings.Ports:
  8080/tcp -> null
container ss:
  0.0.0.0:8080 LISTEN
```

**Phân tích:** App có listener, image có EXPOSE nhưng Docker chưa publish host port. Không có cơ sở kết luận firewall đã drop packet DNAT vì chưa có mapping tương ứng.

**Kết luận:** Chủ deployment quyết định có cần publish không; nếu chỉ internal service, truy cập bằng service name qua đúng Docker network có thể là thiết kế. Không tự mở cổng public.

## 35. Ca thực hành B — host 8443 bị nhầm với container 8080

**Dữ liệu:**

```text
docker port webapp:
  8080/tcp -> 192.0.2.10:8443

App listener:
  0.0.0.0:8080 inside container
```

Kỹ thuật viên gửi request tới `192.0.2.10:8080` và nói port mapping không làm việc.

**Phân tích:** Docker đang publish host **8443**, không phải 8080. Phép thử hướng tới host:8080 là câu hỏi khác. Kiểm tra remote:8443 và ghi TCP protocol. Không cần sửa firewall nếu phép thử ban đầu sai cổng.

## 36. Ca thực hành C — listener chỉ 127.0.0.1 trong container

**Triệu chứng:** `docker exec webapp curl http://127.0.0.1:8080/health` PASS, Docker publish host:8443, remote FAIL. Container socket:

```text
LISTEN 127.0.0.1:8080
No 0.0.0.0:8080 or 172.18.0.5:8080 listener
```

Bridge capture thấy SYN tới `172.18.0.5:8080`, nhưng không có accept TCP thành công.

**Phân tích:** Docker DNAT không tự rewrite destination thành container loopback. Listener chỉ loopback không nhận packet tới eth0 address của container.

**Kết luận:** Owner cần xét app bind address theo security design; không mở all interfaces thiếu firewall/auth.

## 37. Ca thực hành D — Docker publish localhost, máy khác không vào được

**Dữ liệu:** `docker port webapp` trả `8080/tcp -> 127.0.0.1:8443`. Host-local test qua `127.0.0.1:8443` PASS, remote tới `192.0.2.10:8443` FAIL.

**Phân tích:** Published binding dự kiến cho loopback local, không phải remote host IP. Với Docker version/network caveats, phải xác minh exposure thực tế theo security policy; không đổi binding chỉ để đạt remote PASS.

**Kết luận:** Nếu app chỉ phục vụ reverse proxy trên cùng host, đây có thể là cấu hình **đúng**. Remote cần truy cập proxy public :443, không nhất thiết :8443.

## 38. Ca thực hành E — host curl PASS nhưng external NIC không thấy SYN

**Bối cảnh:** Curl từ Docker host tới `192.0.2.10:8443` PASS; remote request timeout và capture external `eth0` không thấy SYN từ client đã xác minh.

**Giả thuyết:** Cloud security group, upstream router/firewall, wrong DNS/LB, policy route, proxy hoặc IP source đã NAT. Host-local path không kiểm tra được remote ingress.

**Phép thử:** So client capture với edge/firewall logs, đúng public IP/port, NAT trước host và BPF. Không đụng Docker NAT chains khi packet chưa đến Docker host.

## 39. Ca thực hành F — SYN vào eth0 nhưng không thấy trên bridge

**Dữ liệu:**

```text
Host eth0:
  198.51.100.25:52344 -> 192.0.2.10:8443 SYN

Host bridge:
  no 198.51.100.25 -> 172.18.0.5:8080 SYN
```

**Các nguyên nhân còn lại:** DNAT rule thiếu, published binding sai IP, FORWARD policy/DOCKER-USER/nft DROP, route/bridge sai hoặc capture ở bridge/veth khác.

**Phép thử:** Đọc Docker port mapping, current backend NAT and forwarding counters; kiểm tra bridge name, version và capture drops. Chỉ khi thấy counter DROP đúng flow/timestamp mới đủ cơ sở đổ lỗi cho policy cụ thể.

## 40. Ca thực hành G — FORWARD dport 8443 không hit sau DNAT

**Bối cảnh:** Firewall owner có rule FORWARD match TCP destination 8443, nhưng packet inbound đã được DNAT tới container TCP/8080 trước FORWARD.

**Phân tích:** Rule thấy translated destination TCP/8080 nên dport 8443 không match. Host port 8443 vẫn có thể đang publish đúng.

**Hướng điều tra:** Vẽ original/translated 5-tuples, xem hook order và match fields; nếu policy cần original destination, làm việc với owner về conntrack original match hay kiến trúc ingress filter thích hợp. **Không tự chèn rule** trong lúc chẩn đoán.

## 41. Ca thực hành H — UFW báo deny nhưng Docker port vẫn reachable

**Triệu chứng:** UFW INPUT policy deny TCP/8443, nhưng remote có thể kết nối published Docker service.

**Phân tích:** Docker DNAT và FORWARD/chain order có thể khiến traffic bypass những INPUT expectations của operator. Điều này có thể là security exposure, không phải network outage.

**Bằng chứng:** Capture tại external NIC/bridge, iptables/nftables effective rules, exact published binding, engine backend, current Docker version. Security owner cần xem ingress policy ở đúng hook/chặng, không coi UFW summary là enforcement proof.

## 42. Ca thực hành I — host ss không thấy listener, publish vẫn hoạt động

**Triệu chứng:** `sudo ss -lntp` trên host không có TCP/8443, nhưng `docker port webapp` hiển thị `192.0.2.10:8443->8080/tcp`. Remote client nhận HTTP 200.

**Phân tích:** Trong kernel DNAT-based port publishing, host không cần userspace process mở socket TCP/8443; packet được chuyển tiếp tới listener trong container. Việc `ss` không hiển thị host listener **không phải** bằng chứng port chưa publish.

**Phép thử:** Đọc NAT/port bindings, container socket và captures trước/sau DNAT. Nếu có `docker-proxy` process trên host trong cấu hình khác, host ss có thể lại thấy listener. Kết quả khác nhau phản ánh **implementation**, không mặc định lỗi.

## 43. Ca thực hành J — SYN-ACK rời bridge nhưng không tới client

**Dữ liệu giả định:**

```text
External eth0:
  Client SYN -> host 192.0.2.10:8443

Bridge br-app:
  Translated SYN -> 172.18.0.5:8080
  Container SYN-ACK -> client

External eth0:
  No matching correctly translated SYN-ACK observed
```

**Giả thuyết:** return routing, conntrack/NAT, FORWARD egress, host firewall, asymmetric path hoặc capture point/packet drop. Không đổ lỗi cho app listener khi nó đã gửi SYN-ACK.

**Phép thử:** Ghép TCP seq/ack, timestamps, original/reply conntrack tuples, route và capture outbound. Nếu external NIC có SYN-ACK đúng source `192.0.2.10:8443` nhưng client không thấy, chuyển hướng điều tra ra upstream/client path.

## 44. Ca thực hành K — backend trả HTTP 502 qua reverse proxy

**Bối cảnh:** Public client HTTPS tới proxy :443 thành công nhưng nhận HTTP `502 Bad Gateway`. Proxy cùng Docker network với backend; upstream đang chỉ tới `127.0.0.1:8080`.

**Phân tích:** `127.0.0.1` trong **proxy container** là loopback của proxy, không phải backend. Docker port publishing có thể không tham gia đường proxy→backend nếu hai containers cùng network và kết nối bằng service name.

**Phép thử:** Đọc proxy upstream configuration và logs, backend listener, DNS nội bộ Docker network và request ID. Không thêm rule host firewall :8080 theo suy đoán; proxy có thể chỉ cần kết nối backend service ở port nội bộ theo kiến trúc đã thiết kế.

## 45. Ca thực hành L — UDP/8443 thất bại nhưng TCP/8443 tốt

**Dữ liệu:**

```text
docker port quic-service:
  8443/tcp -> 192.0.2.10:8443
  8443/udp -> (not published)

TCP Test-NetConnection/curl: PASS
QUIC/UDP client: no usable response
```

**Phân tích:** TCP publish không tạo UDP publish. Ngoài ra UDP không có TCP SYN/ACK, nên một TCP reachability test không kiểm tra QUIC transport.

**Phép thử:** Kiểm tra `docker inspect ...Ports`, UDP network policy, app UDP listener, bounded UDP capture và QUIC endpoint logs. Owner mới quyết định có cần publish UDP và bảo vệ nó ra sao; không cho phép UDP/8443 ra toàn mạng theo thói quen.

## 46. Ca thực hành M — rootless Docker không có DOCKER-USER mong đợi

**Bối cảnh:** Host đang chạy rootless Docker với user-mode networking. Operator chạy `iptables -S DOCKER-USER` và nhận “chain not found”, cho rằng port forwarding bị hỏng.

**Phân tích:** Rootless mode có thể dùng RootlessKit/slirp4netns/pasta/port helper, không phải đường netfilter FORWARD rootful iptables thông thường. **Không có DOCKER-USER không tự là lỗi**.

**Phép thử:** Xác minh Docker context và rootless setup, Docker `port/inspect`, helper/host listener, rootless logs và actual reachability. Dùng sơ đồ đúng implementation, không sửa host rootful iptables để chữa vấn đề port helper.

## 47. Ca thực hành N — IPv4 PASS nhưng IPv6 FAIL

**Dữ liệu:** Docker publish `0.0.0.0:8443->8080/tcp`, hostname trả A và AAAA, còn firewall IPv6/cloud ACL có chính sách khác IPv4.

**Phân tích:** Bind IPv4 wildcard không bảo đảm IPv6 published path đã hoạt động giống. Client có thể chọn AAAA rồi timeout, trong khi bài test IP IPv4 thành công.

**Phép thử:** `docker port`, host IPv6 addresses/routes, ip6tables/nft rules, IPv6 backend listener/proxy và remote IP thực; phân biệt IPv4/v6. Không tự xóa AAAA hoặc tắt IPv6 để che vấn đề cấu hình.

## 48. Ca thực hành O — chỉ request lớn thất bại qua VPN và Docker bridge

**Bối cảnh:** Health GET nhỏ qua host published port PASS. Upload 20 MiB stall ở một kích thước payload nhất định khi đi qua VPN, không xảy ra khi dùng đường LAN. Packet capture chỉ thấy TCP retransmits; TCP handshake đã hoàn tất.

**Giả thuyết:** Path MTU/MSS, ICMP PTB bị chặn, tunnel fragmentation/overhead hoặc gateway/firewall buffer; cũng có thể do proxy body limit hoặc application disk write.

**Phép thử:** Xem MSS/MTU các chặng, ICMP PTB, retransmits và hai điểm packet capture; so logs proxy/app, HTTP status, body bytes và timeout. Không thay Docker bridge MTU ngay khi một upload fail mà chưa loại trừ proxy/app limits.

## 49. Ca thực hành P — localhost PASS nhưng host publish public làm lộ cổng quản trị

**Bối cảnh:** Database admin UI được thiết kế chỉ dùng qua reverse proxy có xác thực. Deployment bị đổi từ `127.0.0.1:8443:8080` thành `0.0.0.0:8443:8080`. Docker port mapping mới cho phép remote tới service, kể cả clients không qua proxy.

**Phân tích:** Đây có thể là **security exposure**, không phải thành công cần ăn mừng. Docker-managed DNAT/FORWARD có thể tạo đường vào khác policy của UFW INPUT, nên security owner phải đánh giá ruleset và upstream firewall thực.

**Đề xuất đúng:** Ghi current binding, reachability theo nguồn/đích, actual firewall enforcement và owner/incident policy. Khôi phục kiến trúc ingress đúng qua change control; không tùy tiện “mở rộng lắng nghe” để sửa một lỗi ngẫu nhiên.

## 50. Bài tập tự kiểm tra có đáp án

### Bài 1 — EXPOSE 8080 có mở cổng host 8080 không?

**Đáp án:** Không. `EXPOSE` là metadata; phải có host port publishing/ingress phù hợp, container listener và policy cho phép. Container cùng network có thể truy cập cổng nội bộ không cần publish.

### Bài 2 — Ý nghĩa của 192.0.2.10:8443:8080/tcp?

**Đáp án:** Docker host IP `192.0.2.10` nhận TCP/8443, chuyển tới container TCP/8080 theo network mode/backend. Không đồng nghĩa container listen 8443.

### Bài 3 — Docker ps hiển thị 8080/tcp nhưng không có dấu ->?

**Đáp án:** Có thể đó chỉ là exposed port, chưa có host mapping. Kiểm tra `docker port` và `docker inspect .NetworkSettings.Ports`.

### Bài 4 — docker ps cho 127.0.0.1:8443->8080/tcp, remote không vào?

**Đáp án:** Đây có thể là hành vi đúng khi publish chỉ local loopback; kiểm tra ingress design và security trước khi đổi thành `0.0.0.0`. Lưu ý version/implementation và direct routing có thể tạo ngoại lệ cần xác minh.

### Bài 5 — Vì sao container-local curl 127.0.0.1:8080 PASS mà published port FAIL?

**Đáp án:** App có thể chỉ bind loopback **trong container**; DNAT thường gửi tới container eth0 IP chứ không phải `127.0.0.1` trong namespace. Kiểm tra container socket/listener và bridge capture.

### Bài 6 — Một firewall FORWARD rule TCP dport 8443 không match flow đã DNAT đến 8080, tại sao?

**Đáp án:** Trong đường rootful kernel DNAT điển hình, FORWARD nhìn **translated destination** là container port 8080. Original host port 8443 nằm trong original tuple/conntrack; rule phải được thiết kế ở đúng hook và dưới ownership của firewall team.

### Bài 7 — DNAT khác SNAT thế nào?

**Đáp án:** DNAT đổi destination IP/port, SNAT đổi source. Published inbound có thể dùng DNAT; container outbound thường có MASQUERADE/SNAT. Reverse NAT của một connection được conntrack theo dõi, không phải mọi reply đều do một rule SNAT độc lập.

### Bài 8 — Host ss không LISTEN :8443 có chứng minh chưa publish?

**Đáp án:** Không. Kernel DNAT không cần host userspace listener. Nếu userland proxy được dùng, lại có thể thấy socket. Luôn đối chiếu `docker port`, ruleset và container listener.

### Bài 9 — Khi nào tra DOCKER-USER hợp lý?

**Đáp án:** Khi Docker Linux rootful **iptables backend** có chain đó trong forwarding path. Nftables-native backend/rootless/Desktop có thể không có DOCKER-USER với semantics tương đương. Phải xác minh backend.

### Bài 10 — UFW deny 8443 trên INPUT đã đảm bảo chặn container publish chưa?

**Đáp án:** Chưa. DNAT chuyển packet sang forwarding path có thể không đi qua INPUT filter mà operator dự định. Cần xem effective netfilter rules/hooks, Docker chains và external ACL.

### Bài 11 — Host curl published port PASS, remote timeout; kết luận gì?

**Đáp án:** Chỉ kết luận **host-local path hoạt động trong thử nghiệm đó**. Remote đi external NIC/upstream firewall có thể khác. Capture trên host external NIC và đối chiếu remote source/port trước khi chốt.

### Bài 12 — Trước DNAT đích là gì, sau DNAT đích là gì?

**Đáp án:** Trước là `192.0.2.10:8443`, sau là `172.18.0.5:8080` trong ví dụ; source có thể giữ nguyên hoặc đã thay bởi upstream/proxy/hairpin. Cần ghép 5-tuples và timestamp.

### Bài 13 — SYN thấy ở external eth0 nhưng không thấy trên Docker bridge?

**Đáp án:** Nghi NAT mapping, FORWARD filter, bridge routing, wrong bridge capture, backend khác hoặc capture loss. Đọc NAT/filter counters, network inspect và chụp ranh giới, **chưa được quy ngay cho firewall DROP**.

### Bài 14 — SYN đến container nhưng không có SYN-ACK?

**Đáp án:** Kiểm tra socket listen, bind address, app state, container firewall, capture path và possible RST. Không tự tăng timeout TCP vì TCP listener có thể chưa tồn tại.

### Bài 15 — SYN-ACK thấy tại bridge nhưng client không nhận?

**Đáp án:** So external egress capture, conntrack reverse tuple/NAT, return route, host/outbound firewall và upstream/client path. Nếu reply rời host đúng mà client không nhận, lỗi có thể ngoài Docker host.

### Bài 16 — docker exec webapp ss trả executable not found, network lỗi?

**Đáp án:** Không. Image có thể tối giản không chứa ss. Dùng inspect, app logs, host-side namespace/capture khi được phép, không thay image production tùy tiện.

### Bài 17 — TCP/8443 hoạt động có chứng minh UDP/8443 không?

**Đáp án:** Không. Docker publish và firewall thường tách theo protocol. UDP không có TCP handshake; cần mapping UDP, app listener và endpoint/protocol-aware test.

### Bài 18 — Docker rootless mà iptables DOCKER-USER vắng mặt?

**Đáp án:** Có thể hoàn toàn bình thường; rootless networking có thể dùng helper/proxy khác. Chọn đúng implementation và log thay vì sửa rootful firewall.

### Bài 19 — Docker Desktop trên Windows có docker0 ở host Windows không?

**Đáp án:** Không mặc định. Docker Desktop thường dùng VM/WSL/network backend riêng, host port forwarding đi thêm lớp. Phải phân biệt host OS và VM context.

### Bài 20 — Container trong host network mode có cần -p không?

**Đáp án:** Host networking trên Linux chia sẻ namespace mạng host và publish flags không hoạt động như bridge. App trực tiếp dùng host socket/port; debug host listener/INPUT policy.

### Bài 21 — Một reverse proxy container trỏ 127.0.0.1:8080 có tới backend container khác không?

**Đáp án:** Không mặc định. Loopback của proxy container là chính proxy. Nên xác định Docker network/service name/backend listener theo thiết kế, không mở host port vì nhầm namespace.

### Bài 22 — Conntrack count gần max chứng minh một SYN bị drop?

**Đáp án:** Không. Đây là tín hiệu nguy cơ table pressure, cần counters/time alignment, kernel logs và capture thực. Không flush conntrack để thử vì gây gián đoạn.

### Bài 23 — Docker publish 0.0.0.0 có nghĩa client truy cập 0.0.0.0:8443?

**Đáp án:** Không. `0.0.0.0` là wildcard bind IPv4, không phải destination address remote truy cập. Client dùng IP routable/DNS của Docker host hoặc ingress, subject to firewall.

### Bài 24 — Chỉ request lớn fail, health check nhỏ PASS: có phải DNS sai?

**Đáp án:** Không nhất thiết. DNS/TCP có thể đã hoạt động; cần kiểm tra PMTU/MSS/ICMP PTB, retransmits, proxy body limits, timeouts và application I/O, không chỉnh Docker MTU trước evidence.

### Bài 25 — Thế nào là đủ bằng chứng kết luận firewall chặn published flow?

**Đáp án:** Cần đúng host/network mode và bind, packet đến interface trước filter, mapping DNAT đã được xác minh, rule/hook/counter hoặc trace cho flow và timestamp cho thấy packet bị drop/reject, capture sau ranh giới thiếu packet trong điều kiện đáng tin, và loại trừ listener/app/return path. Nếu chưa đo được điều đó, chỉ ghi “nghi firewall”, không khẳng định root cause.

## 51. Mẫu biên bản sự cố vào container

```text
Incident: HTTPS gateway reports upstream timeout
Time window: 2026-12-08T10:00:00+07:00 to 10:10:00+07:00
External client: 198.51.100.25:52344
Public URL: https://api.internal.example/health
DNS selected by client: 192.0.2.10 (illustrative)
Docker daemon/context: correct Linux rootful host verified
Network mode: bridge (iptables backend verified)
Container/service: webapp / app-net
Host publish: 192.0.2.10:8443/tcp -> 172.18.0.5:8080/tcp
App listener: 0.0.0.0:8080 in container namespace
Host firewall:
  NAT DNAT rule found
  FORWARD/DOCKER-USER inspected with timestamp
  Cloud SG status to be confirmed by owner
External NIC capture:
  Client SYN observed to 192.0.2.10:8443 at 10:03:05
Bridge capture:
  SYN to 172.18.0.5:8080 observed at 10:03:05
  Container SYN-ACK NOT observed in this capture window
Tool health:
  Capture drops checked; both points timestamps correlated
Conntrack:
  Matching flow entry observed; state/tuple recorded
App logs:
  No TCP accept for that attempt; app listener still active
Assessment:
  Packet reached container bridge; isolate container socket,
  namespace/filter/endpoint behavior before blaming ingress NAT
Unverified:
  Container-side drop, precise app/TCP behavior; remote TLS/HTTP
Recommended next evidence:
  Container socket state and veth capture synchronized to request
Changes:
  None to Docker, firewall, NAT, rp_filter or compose
Security:
  PCAP sanitized and stored with restricted access
Owner:
  Application and network on-call; remediation only after approval
```

Tất cả giá trị chỉ để giảng dạy. **Không tự điền “capture drops checked” hoặc “DNAT found”** nếu bạn chưa có bằng chứng thật. Khi dữ liệu chưa sẵn có, ghi rõ “not observed”, “not checked” hoặc “unknown” và vì sao.

### 51.1. Cách diễn đạt kết luận dựa trên bằng chứng

Một ví dụ:

> “Trong cửa sổ 10:03, SYN tới `192.0.2.10:8443` được thấy trên external NIC, sau DNAT xuất hiện trên Docker bridge tới `172.18.0.5:8080`. Chưa thấy SYN-ACK trong capture bridge; cần xác nhận socket/backend firewall và tính đầy đủ của capture. Chưa có bằng chứng firewall ingress đã drop, cũng chưa đủ cơ sở khẳng định container ứng dụng không listen.”

Lời kết luận mô tả **điểm cuối đã quan sát được**, khác với phỏng đoán nguyên nhân.

## 52. Checklist trước khi đóng ticket

- [ ] Ghi URL/hostname, IP thật client chọn, source IP, time, protocol và host port.
- [ ] Xác định Docker context/daemon/host đúng và networking mode thật.
- [ ] Phân biệt Docker bridge, host, rootless, Desktop, overlay/Swarm và direct routing.
- [ ] Đọc `docker port`/inspect để xác định hostIP:hostPort → containerIP:containerPort.
- [ ] Không nhầm Dockerfile `EXPOSE`, Compose `expose` với published `ports`.
- [ ] Kiểm tra app listener trong container: loopback vs all interfaces/eth0 IP.
- [ ] Không lấy `ss` trên host một mình làm bằng chứng published port không tồn tại.
- [ ] Phân biệt bind `127.0.0.1` với `0.0.0.0` và exposure rủi ro.
- [ ] Ghi Docker network driver, bridge interface thật, subnet/gateway, container IP hiện tại.
- [ ] Vẽ original và translated tuples, ghi điểm NAT/proxy.
- [ ] Xác nhận firewall backend: iptables, iptables-nft, nftables-native hay userland forwarding.
- [ ] Chỉ tra `DOCKER-USER` khi thực sự có iptables backend/chain tương ứng.
- [ ] Không tin UFW INPUT summary là toàn bộ Docker FORWARD enforcement.
- [ ] Đọc counters theo delta/test window, không reset counters để thử.
- [ ] Xem conntrack original/reply entries có giới hạn và không flush.
- [ ] Thử riêng container-local, host-local và remote ingress khi được phép.
- [ ] Capture đúng interface trước/sau DNAT, kiểm tra packet drops và sync time.
- [ ] Đối chiếu SYN, SYN-ACK, RST, seq/ack, reply NAT và return route.
- [ ] Xét cả IPv4/IPv6 và TCP/UDP theo protocol published.
- [ ] Nếu đi reverse proxy, tách từng connection và loopback namespace.
- [ ] Nếu TCP xong nhưng TLS/HTTP lỗi, đọc SNI/cert/status/proxy/app logs.
- [ ] Nếu request lớn fail, kiểm tra MSS/MTU/ICMP PTB, retransmits và app limits.
- [ ] Không thay `ip_forward`/firewall/Compose/bind hoặc restart Docker theo phỏng đoán.
- [ ] Ghi trạng thái chưa kiểm chứng, quyền/owner, rollback và hậu kiểm security.
- [ ] Sau thay đổi được duyệt, xác minh end-to-end từ remote client cùng security exposure.

**Kết luận:** Phân tích đường vào Docker container đòi hỏi xác định **đúng bốn đầu mối**: host IP/port được publish, container IP/port được đích tới, ứng dụng đang listen trên địa chỉ nào và firewall/NAT xử lý packet ở ranh giới nào. Với rootful Linux bridge, packet thường đi qua DNAT, routing/FORWARD, Docker bridge/veth và conntrack chiều về; nhưng host-local, userland proxy, rootless, Desktop, host network, IPv6 hoặc Swarm có thể khác. Chỉ khi ghép `docker inspect`, ruleset thực, socket, capture hai phía và request logs mới có thể kết luận gói không tới do port binding, NAT, firewall, routing, listener hay tầng TLS/HTTP. Đó là chẩn đoán dựa trên bằng chứng, đúng tinh thần module `NETWORK_TROUBLESHOOTING`.


