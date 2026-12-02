# Mạng overlay và giao tiếp giữa các node

Một ứng dụng có hai container: API đặt trên máy `swarm-a`, worker đặt trên máy `swarm-b`. Hai container đều có địa chỉ IP riêng, nhưng địa chỉ này nằm trong những không gian mạng khác nhau. API có thể gọi worker bằng tên service hay không? Khi một task bị thay và được lập lịch sang node khác, client có phải cập nhật IP? Nếu cổng của container chỉ được publish trên một node, vì sao request gửi tới một node khác vẫn có thể tới service? Và nếu trạng thái Swarm báo `Ready` nhưng hai task không nói chuyện được, lỗi nằm ở cổng điều khiển, VXLAN, DNS hay firewall?

Docker Swarm sử dụng **overlay network** để kết nối các task/container nằm trên nhiều Docker Engine nodes trong cùng một Swarm. Overlay tạo ra một mạng logic ở phía trên mạng vật lý (*underlay*), kết hợp cơ chế mạng của Linux, thông tin thành viên của Swarm, khám phá service qua DNS và đường dữ liệu VXLAN. Nó giải quyết bài toán **giao tiếp liên node**, nhưng không thay việc thiết kế mạng host, firewall, mã hóa, load balancing hoặc phân quyền ứng dụng.

Bài thuộc chương **Docker Swarm** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Trong phạm vi học kiến trúc Docker Engine, container, network, volume, Dockerfile/BuildKit, Compose và vận hành an toàn, trọng tâm là **đường đi gói tin giữa các node, dịch vụ nội bộ, ingress routing mesh, tách mạng và xử lý sự cố có bằng chứng**.

Sau bài này, người học cần có thể:

1. Giải thích quan hệ giữa **underlay network**, **overlay network**, **VXLAN**, **Swarm control plane** và **service discovery**.
2. Xác định các cổng liên node quan trọng: `2377/TCP`, `7946/TCP+UDP`, `4789/UDP` mặc định; yêu cầu bổ sung khi mã hóa overlay.
3. Phân biệt **VIP**, **DNS round-robin**, `tasks.<service>`, **ingress routing mesh** và publish `mode=host`.
4. Tạo overlay riêng cho services, kiểm tra task placement và kết nối từ container ở node này sang container ở node khác.
5. Hiểu phạm vi `--attachable`, overlay encryption, MTU, multi-NIC và rủi ro xung đột subnet.
6. Chẩn đoán lỗi theo từng lớp thay vì thay cấu hình firewall/daemon một cách phỏng đoán.

## 1. Bài toán mà overlay network giải quyết

Với Docker Engine độc lập, một bridge network trên host A không tự mở rộng sang host B:

```text
Host A                                Host B
+------------------------+            +------------------------+
| bridge network         |            | bridge network         |
| container api          |            | container worker       |
| 172.x.x.x              |            | 172.y.y.y              |
+------------------------+            +------------------------+
              \                           /
                 underlay IP network
```

Một container ở host A không thể chỉ giả định rằng địa chỉ `172.y.y.y` trong bridge của host B có thể định tuyến trực tiếp. Docker bridge networks thường phục vụ liên lạc **cục bộ trên một Engine**. Việc expose host port, thiết lập route thủ công hoặc vận hành reverse proxy có thể giải quyết một số luồng riêng lẻ, nhưng khó quản lý nếu tasks thay đổi node liên tục.

Swarm overlay cung cấp một mạng logic:

```mermaid
flowchart LR
    A["Node swarm-a"] --> U["Underlay: IP connectivity giữa các hosts"]
    B["Node swarm-b"] --> U
    C["Node swarm-c"] --> U
    API["Task API trên swarm-a"] --> O["Overlay app-net: IP/subnet logic"]
    WORK["Task worker trên swarm-b"] --> O
    DB["Task khác trên swarm-c"] --> O
    O -->|"VXLAN qua underlay"| U
```

**Đường đi chính:** task gửi packet tới IP trên overlay; runtime/network stack sử dụng thông tin endpoint và cơ chế encapsulation để vận chuyển qua underlay tới node đích; node đích đưa packet tới task trên overlay.

Từ góc nhìn ứng dụng, giao tiếp có thể đơn giản như:

```text
http://worker:8080
```

vì Docker cung cấp DNS/service discovery cho các service được kết nối vào mạng phù hợp.

**Không hiểu sai:** overlay không tự cho các container trên mọi mạng khác nhau gọi nhau. Chúng phải có **mạng chung phù hợp, đường dưới mạng hoạt động và quyền truy cập không bị policy ngăn**.

## 2. Phân biệt network plane và application plane

Một Swarm hoạt động có nhiều luồng mạng:

| Luồng | Thành phần | Dùng để làm gì? |
| --- | --- | --- |
| **Control plane** | Swarm managers, workers, Docker Engine | Join cluster, quản lý trạng thái, lập lịch task, quản trị service/network |
| **Gossip/network discovery** | Các Swarm nodes | Trao đổi thông tin thành viên và endpoint/network |
| **Overlay data plane** | Linux network stack, VXLAN endpoints | Chuyển packets giữa containers ở các nodes |
| **Service discovery** | Docker embedded DNS, VIP/DNSRR | Chuyển tên service thành endpoint có thể truy cập |
| **Ingress routing mesh** | Published ports, ingress network/load balancing | Đưa lưu lượng vào published service thông qua nodes |
| **Application plane** | HTTP, gRPC, database protocols, message queue | Giao tiếp nghiệp vụ cần auth/TLS/retry |

Một node báo còn trong cluster chỉ cho thấy **một phần trạng thái điều khiển**. Nó không khẳng định đường VXLAN/UDP, app TCP listener hoặc DNS đang hoạt động đúng.

```mermaid
flowchart TD
    S["Service API gọi tên backend"] --> DNS["Embedded DNS / service discovery"]
    DNS --> VIP["VIP hoặc task endpoint IP"]
    VIP --> NET["Overlay logical network"]
    NET --> VX["VXLAN / data plane qua underlay"]
    VX --> DEST["Task backend trên node khác"]
    DEST --> APP["Port ứng dụng đang lắng nghe"]
```

Nếu lỗi ở tầng nào, triệu chứng và cách kiểm tra sẽ khác nhau. Ví dụ tên service resolve được nhưng TCP timeout có thể chỉ ra **data plane hoặc listener**, không nhất thiết là DNS.

## 3. Managers, workers, tasks và service endpoints

Swarm có các đối tượng chính:

- **Manager node:** duy trì trạng thái cluster, quản lý services, nhận administrative API và lập lịch tasks.
- **Worker node:** nhận tasks được phân công và chạy chúng theo cơ chế runtime.
- **Service:** khai báo image, số replicas, networks, ports, placement, update policy.
- **Task:** một đơn vị được Swarm lập lịch trên node; vòng đời task là đối tượng riêng.
- **Container:** tiến trình runtime thực thi cho task.
- **Overlay network:** mạng logic mà task/service có thể được gắn vào.
- **Endpoint:** nơi service/task được truy cập trong network theo VIP hoặc DNSRR.

Ví dụ:

```text
Service: api
Replicas mong muốn: 3

Task 1 → Node swarm-a → container api.1...
Task 2 → Node swarm-b → container api.2...
Task 3 → Node swarm-c → container api.3...
```

Khi Task 2 lỗi, Swarm có thể tạo **task mới** ở cùng hoặc node khác. IP của task mới có thể đổi. Client nên dùng **tên service**, DNSRR với cập nhật endpoint thích hợp hoặc một load balancer được quản lý, không lưu cứng IP của từng task.

**Điểm quan trọng:** overlay tạo kết nối giữa tasks, còn **Swarm scheduler quyết định tasks được đặt ở đâu**. Không có yêu cầu các replicas phải chạy trên nhiều nodes nếu chưa có placement/availability strategy.

## 4. Điều kiện nền tảng trước khi tạo overlay

Mạng overlay không hoạt động chỉ bằng việc đặt `-d overlay` trên hai Engine độc lập. Nodes cần tham gia **cùng Swarm**, có underlay IP connectivity và hỗ trợ network driver/runtime tương ứng.

Checklist cơ bản:

1. Các Docker Engines có versions/runtime tương thích theo chính sách vận hành.
2. Nodes có **IP ổn định** và có thể liên lạc hai chiều theo underlay network.
3. Firewall/security groups mở **đúng protocol và port giữa các nodes được tin cậy**.
4. Subnet dành cho overlay không xung đột với các mạng host/VPN/cloud/khách hàng quan trọng.
5. Docker Engine có quyền quản lý network interfaces và VXLAN.
6. MTU/fragmentation phù hợp với underlay và loại encapsulation.
7. Swarm managers có thể duy trì quorum; join tokens/certificates được quản lý an toàn.
8. DNS/services được truy cập **từ container gắn cùng mạng**, không suy luận từ DNS của laptop.

**Không sử dụng các máy thật không thuộc quyền quản trị để tham gia Swarm thử nghiệm.** Thao tác `swarm init`/`join`, mở firewall hoặc đổi daemon network có thể ảnh hưởng workloads khác.

## 5. Các cổng và giao thức liên node cần kiểm soát

Với Docker Swarm Linux và cấu hình data path mặc định, các luồng thường cần là:

| Giao thức/port | Vai trò | Các node cần kết nối |
| --- | --- | --- |
| `2377/TCP` | Swarm management/control plane | Workers/managers đến managers theo topology |
| `7946/TCP` | Network discovery/communication | Giữa Swarm nodes |
| `7946/UDP` | Network discovery/gossip | Giữa Swarm nodes |
| `4789/UDP` | VXLAN overlay data traffic mặc định | Giữa nodes có giao tiếp overlay |
| IP protocol **50 (ESP)** | IPsec payload khi dùng encrypted overlay trên môi trường hỗ trợ | Giữa nodes tham gia encrypted overlay |
| Service published ports | Ingress traffic của ứng dụng | Theo `mode=ingress` hoặc `mode=host`, firewall policy |

**ESP là giao thức IP số 50, không phải “TCP port 50” hay “UDP port 50”.** Chỉ mở TCP/UDP 50 không tương đương cho phép IPsec ESP.

### Mở đúng phạm vi, không công khai tất cả

- Chỉ cho phép traffic liên node từ **các địa chỉ/node thuộc cluster được tin cậy**.
- Không mở `2377`, `7946`, `4789` ra Internet công khai theo kiểu toàn bộ nguồn.
- Các published service ports có security policy riêng; có thể phục vụ client hoặc chỉ internal load balancer.
- Cloud security groups, host firewall, network ACL và network appliance đều cần khớp.
- Đừng nhầm một phép thử TCP port thành bằng chứng UDP VXLAN đã đi qua.

**Lưu ý version:** data path VXLAN port mặc định có thể được tùy chỉnh khi khởi tạo Swarm bằng cờ như `--data-path-port` trên Engine hỗ trợ; nếu đã thay thì không tiếp tục giả định mọi node dùng `4789/UDP`.

## 6. Dòng dữ liệu VXLAN đi như thế nào?

Overlay sử dụng cơ chế **VXLAN** để vận chuyển frame của mạng logic bên trong packet của underlay.

Ví dụ mô hình:

```text
Task A: 10.20.0.3/24          Task B: 10.20.0.7/24
Node A: 192.0.2.11            Node B: 192.0.2.12

A gửi packet tới 10.20.0.7
     ↓
Node A gói traffic overlay vào UDP/VXLAN
     ↓
Underlay: 192.0.2.11 → 192.0.2.12, UDP 4789 mặc định
     ↓
Node B tháo VXLAN encapsulation
     ↓
Task B nhận packet tại 10.20.0.7
```

Đây là địa chỉ ví dụ và khái niệm, **không phải IP của một Swarm thật**. Đừng dùng `192.0.2.0/24` như mạng production.

VXLAN làm tăng overhead header so với việc chỉ gửi packet IP trực tiếp. Nếu underlay MTU nhỏ hoặc kết nối đi qua VPN, firewall, cloud tunnel hay đường link đặc biệt, có thể xuất hiện **packet fragmentation, PMTUD blackhole, timeout với payload lớn**.

### Điều VXLAN không tự làm

- Không tự xác thực một HTTP request.
- Không mặc định mã hóa toàn bộ payload overlay.
- Không cung cấp database consistency.
- Không bảo đảm task đích có port đang lắng nghe.
- Không thể vượt qua firewall chặn UDP data path.
- Không thay năng lực chuyển mạch/định tuyến của mạng vật lý.

## 7. `--advertise-addr`, `--listen-addr` và `--data-path-addr`

Trong Swarm, các địa chỉ này phục vụ những mục đích khác nhau:

| Tham số | Mục đích | Cần chú ý |
| --- | --- | --- |
| `--advertise-addr` | Địa chỉ node công bố cho các thành viên khác liên hệ tới Swarm control plane | IP/DNS ổn định, reachable từ các nodes |
| `--listen-addr` | Địa chỉ/port nơi node lắng nghe kết nối Swarm management | Không nhất thiết là IP mạng dữ liệu |
| `--data-path-addr` | Địa chỉ/interface dùng cho overlay data traffic giữa nodes | Hữu ích khi có NIC riêng cho data |
| `--data-path-port` | UDP port cho overlay data traffic, mặc định thường là 4789 | Phải thống nhất và hỗ trợ trong cluster |

Trên một VM chỉ có một NIC, control và data traffic thường dùng cùng một interface. Trên host có hai NIC:

```text
eth0 / 10.77.0.11   ← management/control
eth1 / 10.78.0.11   ← overlay data traffic
```

Một lựa chọn khởi tạo **chỉ minh họa cho lab được cấp phép**:

```bash
docker swarm init \
  --advertise-addr 10.77.0.11 \
  --data-path-addr 10.78.0.11
```

Cần có mạng underlay kết nối các NIC data của mọi node; lựa chọn một địa chỉ **không thể liên hệ từ node khác** sẽ khiến overlay hỏng dù control plane có thể hoạt động.

### Sai lầm điển hình

- Dùng IP chỉ có trên laptop quản trị, không có trên Docker host.
- Dùng địa chỉ DHCP thay đổi sau reboot.
- Chỉ cho phép TCP 2377 giữa management interfaces, nhưng chặn UDP 4789 giữa data interfaces.
- Chọn một data interface không được route tới các nodes khác.
- Đặt overlay subnet trùng với IP range của network management hoặc VPN.

**Đừng đổi NIC/daemon network settings trên cluster production trước khi có mapping, maintenance và rollback plan.**

## 8. Ba mạng dễ bị nhầm: `ingress`, `docker_gwbridge`, overlay tùy chỉnh

Trong một Linux Swarm node, có thể gặp:

| Network | Bản chất | Vai trò |
| --- | --- | --- |
| `ingress` | Overlay đặc biệt do Swarm quản lý | Routing mesh cho các service published theo `mode=ingress` |
| `docker_gwbridge` | Bridge network cục bộ trên node, không phải overlay chung | Kết nối một số overlay endpoints với mạng ngoài/host |
| `app-net` do quản trị tạo | Overlay network tùy chỉnh | Service-to-service traffic theo scope ứng dụng |
| `bridge` mặc định | Bridge cục bộ trên Docker Engine | Standalone containers trên cùng host, không tự nối multi-host |
| `host` | Network mode dùng host namespace theo platform | Không phải Swarm overlay network |
| `none` | Network isolation | Không có network interface ngoài loopback theo cấu hình |

Mạng `ingress` **không phải lựa chọn mặc định tốt để làm toàn bộ traffic nội bộ của mọi ứng dụng**. Nên tạo những overlay networks riêng theo nhóm services/trust boundaries cần giao tiếp.

**Không xóa hoặc tái tạo `ingress`/`docker_gwbridge` tùy tiện trên Swarm đang hoạt động**. Đây là các tài nguyên hạ tầng có thể ảnh hưởng published ports và các service khác.

## 9. Tạo overlay network riêng cho services

Sau khi đã có Swarm, trên **manager node**:

```bash
docker network create \
  --driver overlay \
  app-net
```

Sau đó:

```bash
docker network ls
docker network inspect app-net
```

Một overlay do người quản trị tạo có **scope swarm** và có thể được dùng bởi services trên các nodes khác. Thông thường network này được phân phối/hiện thực tại nodes khi có endpoints cần đến, vì thế danh sách endpoint cục bộ có thể khác theo node.

### Tại sao tạo network trên manager?

Quản trị overlay network thuộc đối tượng Swarm, cần thực hiện qua manager API phù hợp. Một worker có thể chạy tasks được gắn vào overlay đã khai báo, nhưng không phải nơi tùy tiện tạo network cluster-scoped theo cách của manager.

### Network không tự chứa service

Chỉ tạo `app-net` **chưa làm các container bắt đầu nói chuyện được**. Phải attach services vào mạng:

```bash
docker service create \
  --name api \
  --network app-net \
  --replicas 2 \
  example/api:1.0
```

Dòng `example/api:1.0` là image placeholder, không phải artifact đã được tạo và kiểm thử trong bài. Trong thực tế chọn image đã được publish ở registry mà **mọi node được lập lịch** có thể pull, tốt nhất pin digest và xét platform.

## 10. `--attachable`: cho phép standalone containers tham gia overlay

Một overlay dành cho Swarm services **không mặc định** cho mọi standalone container tùy ý attach vào. Nếu cần một container chạy bằng `docker run` tham gia network Swarm, có thể tạo mạng dạng attachable:

```bash
docker network create \
  --driver overlay \
  --attachable \
  debug-net
```

Trên một node có quyền phù hợp, có thể dùng:

```bash
docker run --rm \
  --network debug-net \
  alpine:3.21 \
  sh -c 'echo "attached for permitted diagnostics"'
```

### Trade-off bảo mật

`--attachable` làm tăng các chủ thể có thể tham gia network: người có quyền Docker API trên node có thể tạo standalone container và cho nó vào overlay đó theo điều kiện runtime. Điều này hữu ích khi debug, nhưng không phải cơ chế cô lập chặt chẽ nhất.

| Lựa chọn | Khi nào phù hợp |
| --- | --- |
| Overlay không attachable | Chỉ Swarm services theo cấu hình quản lý |
| Overlay attachable | Debug/sidecar đặc thù có kiểm soát, standalone membership thực sự cần |
| Network riêng cho debug | Tránh mở rộng quyền vào mạng chứa dữ liệu nhạy cảm |
| Service debug được deploy có thời hạn | Có thể audit và gỡ sau điều tra |

**Không bật `--attachable` cho mọi overlay của production chỉ vì tiện chạy `docker exec`**. `docker exec` vào một task container đang chạy không yêu cầu network attachable; nó thực thi process mới trong chính container đó.

## 11. Khám phá service: vì sao không nên lưu IP của task?

Swarm tasks có vòng đời động. Khi một task bị thay, vị trí node và overlay IP có thể khác. Docker cung cấp service discovery nội bộ trên các networks được gắn.

Ví dụ một API gọi backend theo **service name**:

```text
http://backend:8080
```

Khi cả hai services có chung overlay, DNS nội bộ có thể trả về một VIP hoặc danh sách task IPs tùy endpoint mode.

### Embedded DNS

Container thường dùng một DNS resolver do Docker cung cấp, trong nhiều Linux network configurations là `127.0.0.11`. Đây là **resolver bên trong network namespace**, không phải DNS server công khai của host.

Kiểm tra từ container trên network liên quan:

```bash
cat /etc/resolv.conf
```

```bash
nslookup backend
```

`nslookup` phụ thuộc image có công cụ này. Một image distroless có thể không có shell/diagnostic tools; không nên đưa toàn bộ bộ công cụ debug vào production image chỉ để kiểm tra DNS.

### Điều kiện dịch vụ được resolve

- Client ở network có thể nhìn thấy service.
- Service/task có endpoint trong network tương ứng.
- Embedded DNS và thông tin endpoint đã hội tụ.
- Tên dịch vụ đúng scope; khi dùng stack, tên có thể được prefix theo stack.
- DNS caching trong application có được xử lý khi tasks đổi IP.

**Không suy ra DNS nội bộ của Swarm hoạt động từ việc host `nslookup backend` thành công**: host DNS và embedded Docker DNS là hai nơi khác nhau.

## 12. VIP mode: một địa chỉ đại diện cho service

Mặc định, Swarm service thường dùng endpoint mode **VIP** (*Virtual IP*) trên overlay networks.

```mermaid
flowchart LR
    CLIENT["Client trên app-net"] --> DNS["DNS: backend → VIP"]
    DNS --> VIP["Service VIP"]
    VIP --> T1["Task 1 trên node A"]
    VIP --> T2["Task 2 trên node B"]
    VIP --> T3["Task 3 trên node C"]
```

Khái niệm:

1. Client resolve tên service.
2. DNS có thể trả về **một VIP** của service trên network.
3. Cơ chế nội bộ của Swarm/Linux phân phối traffic tới các task endpoints phù hợp.
4. Khi task bị thay, VIP có thể vẫn ổn định trong vòng đời service/network, còn backend task IP thay đổi.

Kiểm tra:

```bash
docker service inspect backend --format \
  'mode={{.Spec.EndpointSpec.Mode}} virtualIPs={{json .Endpoint.VirtualIPs}}'
```

**VIP không phải TCP proxy tầng ứng dụng với healthcheck chuyên sâu**. Nó không tự đảm bảo request idempotency, circuit breaking, mTLS, retry hoặc session affinity cho ứng dụng.

### Long-lived connections

Nếu client duy trì một kết nối TCP/gRPC lâu tới task A, Swarm không thể tự chuyển **kết nối đang tồn tại** sang task B mà không gián đoạn khi task A chết. Application cần timeout, reconnect, retry và xử lý state thích hợp.

## 13. DNS round-robin: trả về địa chỉ task thay vì VIP

Swarm có endpoint mode `dnsrr`:

```bash
docker service create \
  --name backend-dnsrr \
  --endpoint-mode dnsrr \
  --network app-net \
  --replicas 2 \
  example/backend:1.0
```

Với mode này, truy vấn DNS có thể trả về danh sách **task IPs** thay vì một VIP, để client hoặc external load balancer tự thực hiện phân phối kết nối.

| Tiêu chí | VIP | DNSRR |
| --- | --- | --- |
| Kết quả DNS thông dụng | Một virtual IP | Danh sách task IPs |
| Nơi làm load balancing | Cơ chế service-level internal LB | Client/LB chọn địa chỉ trong DNS answers |
| Ảnh hưởng khi task IP thay | Client thường tiếp tục dùng VIP | Client phải làm mới DNS và xử lý stale IP |
| Kết nối lâu dài | Vẫn cần reconnect/retry | Vẫn cần reconnect/retry |
| Phù hợp với | Phần lớn service-to-service traffic đơn giản | Client/LB có endpoint discovery riêng |
| Caveat | Không phải app-aware load balancing | DNS cache/TTL và stale task list cần xử lý |

### DNSRR và ingress published ports

Trong Swarm, **không nên kết hợp DNSRR endpoint mode với ingress publish mode như một cấu hình được bảo đảm hỗ trợ**; Docker có giới hạn cụ thể đối với việc dùng `dnsrr` cùng `mode=ingress`. Khi cần DNSRR và đưa traffic từ ngoài vào, nên thiết kế **external load balancer** hoặc cân nhắc `mode=host` theo use case, rồi kiểm tra trên Engine version mục tiêu.

Không nên chuyển endpoint mode của production service chỉ để xem DNS có đổi: thay mode có thể gây service update/recreate và tác động kết nối đang sống.

### Tên `tasks.<service>`

Trên nhiều phiên bản Swarm, truy vấn:

```bash
nslookup tasks.backend
```

có thể cung cấp các task addresses thay vì chỉ VIP. Điều này hữu ích khi kiểm tra endpoints trực tiếp nhưng không phải lý do để application tự hardcode danh sách task IP.

## 14. Ingress routing mesh: published port trên nhiều node

Một vấn đề khác là **client bên ngoài Swarm** cần truy cập HTTP service.

Khi publish service port theo `mode=ingress`, Swarm dùng routing mesh. Về mặt hành vi, client có thể gửi tới **published port trên một node thuộc Swarm**, kể cả node đó **không trực tiếp chạy task** của service; packet được định tuyến qua hạ tầng ingress tới một task.

Ví dụ:

```bash
docker service create \
  --name web \
  --network app-net \
  --replicas 2 \
  --publish published=18080,target=80,protocol=tcp,mode=ingress \
  nginx:alpine
```

```mermaid
flowchart TD
    C["External client"] --> A["Node A :18080"]
    C --> B["Node B :18080"]
    A --> IN["Swarm ingress routing mesh"]
    B --> IN
    IN --> T1["Task web.1 trên node A"]
    IN --> T2["Task web.2 trên node C"]
```

**Không nhầm:** ingress publish đưa lưu lượng **từ ngoài vào service**, còn overlay tùy chỉnh như `app-net` phục vụ **nhiều luồng service-to-service nội bộ**. Một service có thể đồng thời tham gia `app-net` và network `ingress` phục vụ published port.

### Routing mesh không tạo HTTP load balancer cao cấp

- Không tự quản lý TLS certificates, HTTP routing theo path/host header.
- Không tự cung cấp WAF, authentication hoặc rate limit.
- Không đảm bảo affinity của ứng dụng.
- Published ports theo ingress có thể lộ trên **nhiều node**, không chỉ node thực sự đặt task.
- Lượng traffic phải đi qua thêm network hops nếu client vào một node khác node chạy task.
- Source IP mà task nhìn thấy có thể khác địa chỉ client thực, tùy ingress/NAT/proxy path.

Để phục vụ traffic production, thường dùng external LB/reverse proxy, TLS, readiness và health monitoring phù hợp, ngay cả khi Swarm ingress đã có routing mesh.

## 15. Publish `mode=host`: chỉ node có task nhận cổng service

Một lựa chọn khác:

```bash
docker service create \
  --name web-host \
  --network app-net \
  --replicas 1 \
  --publish published=18081,target=80,protocol=tcp,mode=host \
  nginx:alpine
```

Với **host publish mode**, published port được gắn trực tiếp trên node **đang chạy task**, không tự dùng ingress routing mesh để nhận traffic qua mọi node.

| Chủ đề | `mode=ingress` | `mode=host` |
| --- | --- | --- |
| Nút nhận traffic | Nhiều node trong Swarm có thể nhận published port | Node nơi service task chạy |
| Đường forwarding | Có ingress routing mesh | Không dùng Swarm ingress routing mesh theo cách đó |
| LB ngoài | Có thể gửi tới nodes tham gia Swarm được mở port | Phải biết những nodes nào đang có task |
| Source IP / network hop | Có thể bị NAT/chuyển tiếp qua node khác | Có thể giảm số hop, nhưng vẫn cần kiểm chứng stack |
| Scale nhiều tasks với published port cố định | Routing mesh xử lý mapping theo service | **Có thể xung đột port** nếu nhiều tasks cùng node |
| Use case | Truy cập service qua mesh đơn giản | External LB quản lý backend nodes rõ ràng, yêu cầu kiểm soát ingress |

**Lưu ý port collisions:** nếu `mode=host` và published port cố định, không phải mọi cách scale/placement đều hợp lệ trên cùng node. Cần cân nhắc one-task-per-node, published port động hoặc cấu trúc load balancer phù hợp.

### Ingress vs host publish không đổi internal DNS

Dù dùng `mode=host` để đưa traffic từ ngoài vào, một service vẫn có thể tham gia overlay `app-net` và được services khác gọi qua DNS nội bộ. Hai cơ chế phục vụ các bài toán khác nhau.

## 16. Các kiểu giao tiếp trong Swarm: bảng tổng hợp

| Người gọi → đích | Đường đi nên cân nhắc | Cần publish port? |
| --- | --- | --- |
| API task → backend service trong cùng overlay | Tên service, VIP/DNSRR, overlay | **Không** |
| Task node A → task node B cùng overlay | VXLAN data plane qua underlay | **Không** |
| Client bên ngoài → HTTP service qua ingress mesh | Published port `mode=ingress` | **Có** |
| Client/LB ngoài → task trên host mode | Published port trên đúng task node | **Có** |
| App → external database trên mạng khác | Egress qua gateway/routing/network policy | Tùy DB, không phải Swarm service publish |
| Quản trị node → manager API | Docker CLI/API và Swarm control plane | Không liên quan app publish |
| Standalone debug container → overlay attachable | Attach network có chủ đích | Không cần nếu debug nội bộ |
| Manager → worker để lập lịch | Control plane, TLS/Swarm protocols | Không liên quan HTTP service port |

**Một service không cần publish port để được gọi từ service khác trên cùng overlay.** Publish cổng chỉ khi có **caller nằm ngoài đường truy cập nội bộ** hoặc kiến trúc thực sự yêu cầu.

## 17. Mạng overlay tạo ranh giới, nhưng không phải full network policy

Nếu API và database ở mạng `private-db`, trong khi frontend ở `public-web`, có thể giới hạn network membership:

```text
Frontend ── public-web ── API
                          │
                          └── private-db ── Database
```

Frontend không được gắn `private-db` sẽ không có đường mặc định qua overlay đó tới database. Đây là một lớp phân tách hữu ích.

Nhưng cần cẩn trọng:

- Một service **đã gắn** vào overlay thường có khả năng kết nối tới những endpoints trên mạng đó nếu không có firewall/LSM/application policy bổ sung.
- Nếu API đồng thời ở cả hai mạng, nó có thể là điểm trung chuyển logic bị lạm dụng nếu ứng dụng bị chiếm quyền.
- Network segmentation không thay database authentication/authorization.
- Không coi overlay name là một secret hoặc một control xác thực.
- Người có quyền quản trị Docker Engine/Swarm có thể tạo hoặc sửa network attachments.
- Không dựa vào việc không publish DB port để cho phép DB không cần password hoặc TLS.

**Least privilege:** mỗi service chỉ tham gia các networks nó cần, chỉ publish ports thực sự phục vụ bên ngoài và dùng authentication/TLS ở lớp ứng dụng.

## 18. Mã hóa overlay: tùy chọn `--opt encrypted`

Đường Swarm control plane có cơ chế xác thực/chứng chỉ của Swarm, nhưng **overlay data traffic không nhất thiết được mã hóa theo mặc định**. Trên Linux Engine hỗ trợ, có thể tạo encrypted overlay:

```bash
docker network create \
  --driver overlay \
  --opt encrypted \
  secure-backend
```

Cơ chế mã hóa overlay của Docker trên những môi trường hỗ trợ dùng IPsec cho traffic VXLAN giữa các node, với yêu cầu thông qua **IP protocol 50/ESP** và network paths liên quan.

```mermaid
flowchart LR
    A["Task A"] --> NA["Node A VXLAN + IPsec"]
    NA -->|"Underlay, ESP protected data"| NB["Node B VXLAN + IPsec"]
    NB --> B["Task B"]
```

### Những giới hạn của encrypted overlay

1. Có **overhead CPU và packet size**, ảnh hưởng throughput/latency/MTU.
2. Chỉ bảo vệ những traffic thuộc **encrypted overlay** theo cơ chế hỗ trợ; traffic đến các mạng khác không tự được mã hóa.
3. Không thay TLS/mTLS giữa các ứng dụng, không bảo vệ trước một node đã bị compromise.
4. Không tự bảo vệ log, cache, volume hoặc dữ liệu ở registry.
5. Một số platform — đặc biệt Windows containers — có giới hạn/không hỗ trợ tính năng mã hóa overlay tương ứng; **không bật bừa trên cluster mixed-OS**.
6. Firewall cần cho ESP thực sự đi qua; một gateway/NAT appliance có thể xử lý IPsec không phù hợp.
7. Không coi cờ đã có trong network options là bằng chứng cryptographic traffic đi qua đúng đường; cần xác minh trên các nodes và network paths được cấp phép.

### Khi nào nên bật?

Cân nhắc nếu traffic giữa nodes đi qua hạ tầng không hoàn toàn tin cậy hoặc có yêu cầu defense in depth. Nhưng với dữ liệu nhạy cảm, **TLS ở lớp ứng dụng vẫn cần thiết** để xác thực danh tính service/endpoint và bảo vệ trên đường đi end-to-end theo chính sách.

## 19. TLS của Swarm control plane khác TLS/mTLS của ứng dụng

Swarm có cơ chế chứng chỉ và xác thực node phục vụ control plane. Nó không tự biến mọi kết nối HTTP bên trong overlay thành HTTPS.

| Lớp | Bảo vệ gì? | Không tự bảo vệ gì? |
| --- | --- | --- |
| Swarm node identity/control-plane TLS | Quản lý node và trao đổi control-plane theo cơ chế Swarm | Plain HTTP app traffic trong overlay thông thường |
| Encrypted overlay/IPsec | Overlay data giữa nodes tham gia network phù hợp | Traffic app ngoài overlay, endpoints trong node bị chiếm quyền |
| App TLS/mTLS | Mã hóa/xác thực giao tiếp giữa các services được cấu hình | Container filesystem và secret đã rò |
| Authn/authz ứng dụng | Ai có quyền gọi API hoặc đọc DB | UDP VXLAN underlay availability |
| Firewall/network ACL | Những node/port/protocol được phép qua underlay | Xác thực payload HTTP ở lớp ứng dụng |

### Join token và node trust

Một Swarm join token là **thông tin nhạy cảm**. Không đưa token vào tài liệu công khai, tickets hoặc CI logs. Việc một host được join vào Swarm không phải thao tác vô hại: node mới trở thành một thành phần của cơ sở hạ tầng cluster và có thể được lập lịch tasks theo vai trò và policy.

Không mount Docker socket hoặc cấp manager credentials cho ứng dụng chỉ để nó khám phá DNS service.

## 20. MTU và payload lớn: lỗi chỉ xuất hiện với một số request

VXLAN encapsulation và encryption làm tăng overhead. Với underlay có MTU 1500, **effective payload MTU của overlay có thể nhỏ hơn 1500**.

Ví dụ:

```text
Underlay Ethernet/IP path MTU: 1500 (giả định)
Outer IP + UDP + VXLAN headers: overhead thêm
Encrypted overlay: overhead có thể tăng tiếp
Overlay effective MTU: thấp hơn underlay
```

Giá trị **không thể áp dụng một con số cố định** cho mọi nền tảng vì còn IPv4/IPv6, VLAN, VPN, ESP, host NIC offloads và network driver.

### Dấu hiệu mismatch MTU

- HTTP healthcheck nhỏ thành công, response hoặc upload lớn bị treo.
- DNS resolve được và TCP handshake có thể thành công, nhưng TLS handshake/data transfer lỗi.
- Một số đường đi node A↔B hoạt động, A↔C thất bại vì underlay khác.
- Retransmission tăng hoặc có `fragmentation needed`/PMTUD issues.
- Không có lỗi rõ ràng trong `docker service ps`; tasks vẫn `Running`.

### Cách chẩn đoán

1. Xác định interface/route của **underlay** giữa source và destination nodes.
2. Xem MTU của interface, VPN, cloud network và security appliance.
3. Quan sát MTU của các overlay interfaces theo công cụ hỗ trợ.
4. Thử những kích thước payload có kiểm soát, không flood mạng production.
5. Kiểm tra ICMP/PMTUD và có firewall nào vô tình chặn thông tin cần thiết không.
6. Nếu dùng encrypted overlay, tính thêm overhead ESP.
7. Thay MTU theo cấu hình chính thức của driver/Engine **sau khi có test và rollback plan**.

**Đừng tắt toàn bộ firewall hoặc giảm MTU tùy tiện** chỉ vì một test HTTP lớn bị timeout.

## 21. Xung đột subnet và địa chỉ overlay

Overlay networks có IP address spaces riêng. Khi chọn subnet:

```bash
docker network create \
  --driver overlay \
  --subnet 10.92.10.0/24 \
  app-net
```

Hãy đảm bảo subnet **không xung đột** với:

- IP subnet của Docker hosts, management VLAN.
- Mạng VPN đi tới databases/partner.
- Cloud VPC/VNet hoặc transit routing.
- Một network khác trong cùng Swarm theo policy.
- Route được quảng bá từ môi trường on-premises.

Địa chỉ `10.92.10.0/24` chỉ là ví dụ private subnet; cần chọn theo IPAM của tổ chức.

### Default address pools

Docker Swarm hỗ trợ cấu hình pools cho overlay allocation theo tính năng/phiên bản Engine, có thể chỉ định khi **khởi tạo Swarm**. Việc thay default pools sau khi cluster đã hình thành không nên coi là một sửa đổi runtime đơn giản; có thể cần migration/recreate theo documentation hỗ trợ.

**Không chạy `docker swarm leave --force` hoặc init lại cluster production để thay subnet.** Phải thiết kế phương án di chuyển networks/services và đánh giá data/state trước.

### Vì sao xung đột subnet gây lỗi “khó hiểu”?

Task có thể gửi traffic tới một IP mà kernel ưu tiên route qua overlay thay vì VPN hoặc ngược lại. DNS phân giải đúng nhưng packet đi sai interface hoặc mất ở NAT/route layer. Vì vậy khi điều tra cần xem **route table và network overlaps**, không chỉ DNS.

## 22. DNS service name và thay đổi task placement

Khi service scale hoặc một task chết:

```text
Task web.1 ở node A → lỗi
Swarm lập lịch task thay thế web.1... ở node C
Task mới có thể nhận IP overlay khác
Service name/VIP vẫn là cách client truy cập
```

Sự hội tụ cần thời gian. Trong giai đoạn chuyển đổi, client có thể gặp:

- Kết nối TCP cũ bị đóng/reset.
- DNS cached task IP đã hết hiệu lực.
- Service chưa đủ replicas healthy.
- Readiness chưa đạt dù container đã `Running`.
- Application load balancer chưa cập nhật backend list.

### Cần làm gì ở tầng ứng dụng?

- Đặt connection timeout, retry có backoff và retry budget.
- Đảm bảo những operations được retry có tính **idempotent** hoặc có idempotency key.
- Có readiness/health để không gửi traffic đến task đang warm-up khi kiến trúc hỗ trợ.
- Đừng cache IP tasks vô thời hạn.
- Không lưu session chỉ trong memory của một task nếu client có thể chuyển sang task khác.
- Tránh dùng direct task IP cho service discovery thường ngày khi không có lý do đặc biệt.

**Overlay giúp định tuyến giữa nodes, nhưng không bảo đảm một request đang xử lý sẽ sống qua việc task bị thay.**

## 23. Docker Compose local khác Swarm stack networking

Một `compose.yaml` có thể khai báo networks, nhưng hai lệnh sau phục vụ mô hình triển khai khác nhau:

```bash
docker compose up -d
```

```bash
docker stack deploy -c stack.yaml mystack
```

`docker compose up` thường tạo **Compose project containers** trên Docker Engine được chọn, không tự biến chúng thành Swarm service tasks đa node. `docker stack deploy` gửi service/network objects theo mô hình Swarm stack; khả năng hỗ trợ từng Compose specification field có thể khác Compose plugin hiện đại.

### Ví dụ stack với overlay rõ ràng

```yaml
services:
  frontend:
    image: nginx:alpine
    networks:
      - app-net
    deploy:
      replicas: 2

  backend:
    image: nginx:alpine
    networks:
      - app-net
    deploy:
      replicas: 2

networks:
  app-net:
    driver: overlay
```

Đây là mô hình minh họa; cả hai service dùng Nginx để tập trung vào mạng. Trong stack thật, frontend phải được cấu hình để gọi backend bằng service name/stack-scoped DNS.

Triển khai từ manager:

```bash
docker stack deploy -c stack.yaml mystack
```

Quan sát:

```bash
docker stack services mystack
docker stack ps mystack
```

### Những điểm cần tránh

- Không giả định `build:` được Swarm stack tự thực thi như `docker compose up --build`.
- Images phải truy cập được bởi nodes có thể nhận tasks.
- `depends_on` trong Compose local **không thay orchestration readiness** cho Swarm services.
- Nhiều fields Compose có semantics khác/không được stack deploy hỗ trợ; kiểm tra bản Engine và kết quả thực.
- Không gắn host bind mount chứa file chỉ có trên manager rồi cho rằng worker có file ấy.
- Stack network name có thể được prefix theo stack project, không luôn là chuỗi đơn giản `app-net`.

## 24. Mạng và storage là hai bài toán khác nhau

Một Swarm task được lập lịch từ node A sang B có thể vẫn kết nối overlay bằng service DNS, nhưng **named volume local trên A không tự di chuyển sang B**.

```text
Node A                         Node B
Task cũ + local volume A  -->  Task mới + ? volume B
       │                               │
       └──── overlay network ──────────┘
```

Overlay chỉ xử lý liên lạc mạng. Nó không đảm bảo:

- Replicate database files.
- Chuyển upload directory qua hosts.
- Shared POSIX filesystem semantics.
- Snapshot/backup state giữa nodes.
- Distributed locking/transactions.

Với stateful services, cần external database/managed storage, volume driver hỗ trợ multi-node hoặc cơ chế replication riêng đã được thiết kế và kiểm chứng. Không dùng `--replicas 2` cho một database local volume rồi tự suy ra HA dữ liệu.

## 25. Lab hai VM: chuẩn bị môi trường Swarm cô lập

Lab nhằm chứng minh **container ở node khác có thể gọi service bằng DNS/VIP qua overlay** và **published port ingress có thể nhận traffic trên node không chạy task**.

### Điều kiện an toàn

1. Có hai Linux VMs mới, riêng biệt, được phép quản trị, không có workload production.
2. Hostnames minh họa là `swarm-a` (manager) và `swarm-b` (worker); đặt đúng trong DNS/hostnames hoặc thay constraint theo tên thực.
3. Underlay IP riêng của VM: `10.77.0.11` (A), `10.77.0.12` (B), **chỉ là giá trị ví dụ**. Trong lab thực phải thay bằng private IP thật.
4. Hai VMs có thể liên lạc **hai chiều** trên `2377/TCP` tới manager, `7946/TCP+UDP`, `4789/UDP` qua host/network firewall.
5. Mỗi VM dùng Docker Engine Linux hỗ trợ Swarm; có thể pull `nginx:alpine` và `alpine:3.21`.
6. Có terminal và quyền Docker CLI trên **cả hai VMs**; không chỉ một remote CLI không rõ context.
7. Ports `18080/TCP` và `18081/TCP` chưa sử dụng và được mở **chỉ trong lab underlay**, không ra Internet.
8. Tên `swlab-overlay`, `swlab-web`, `swlab-client`, `swlab-dnsrr`, `swlab-host` chưa thuộc workload khác.
9. Swarm được tạo **chỉ cho lab**; không join một cluster production, không thực hiện restart Docker Engine/kernel hoặc sửa subnet hệ thống trong bài.
10. Join token/daemon credentials phải được giữ riêng tư; không đưa vào chat, Git hoặc CI logs.

**Không có sẵn hai nodes được phép quản trị thì dừng ở bước thiết kế.** Overlay đa node không thể được chứng minh đúng trên một host bằng cách chạy hai containers trong một bridge network.

## 26. Lab bước 1: tạo Swarm và xác nhận cả hai nodes

Trên manager VM A, chỉ khi đã xác nhận đây là máy thử nghiệm riêng:

```bash
docker swarm init --advertise-addr 10.77.0.11
```

Địa chỉ phải thay bằng IP của **VM A thực tế**, reachable từ VM B. Swarm init có thể in ra một lệnh join có token; **đừng đăng token vào logs công khai**.

Trên manager, một cách lấy join instructions khi thật sự cần:

```bash
docker swarm join-token worker
```

**Lệnh này có thể in token bí mật.** Chỉ xem trong terminal được bảo vệ; nếu đã lộ token cần rotate theo chính sách cluster.

Trên worker VM B, thay token bằng token được nhận qua kênh an toàn:

```bash
docker swarm join \
  --token <WORKER_JOIN_TOKEN> \
  10.77.0.11:2377
```

`<WORKER_JOIN_TOKEN>` là placeholder, không phải token thật. Trên shell dùng ký hiệu `< >` theo nghĩa literal có thể gây redirection hoặc cú pháp lỗi; khi thực thi phải **thay toàn bộ placeholder** bằng chuỗi token thực, không giữ dấu ngoặc nhọn.

Trên manager:

```bash
docker node ls
```

Kỳ vọng có hai nodes, manager và worker, ở trạng thái `Ready`, availability `Active` theo setup bình thường.

### Vì sao hai nodes chưa phải HA managers?

Lab có **một manager duy nhất**; nếu manager mất, cluster control plane có thể không quản lý services được như bình thường. Đây là bài mạng, **không phải cấu hình Swarm HA production**. Production cần số manager/quorum và failure domains theo kiến trúc được phê duyệt.

## 27. Lab bước 2: tạo overlay và service cố định ở node A

Chỉ trên manager A:

```bash
docker network create \
  --driver overlay \
  swlab-overlay
```

Quan sát:

```bash
docker network inspect swlab-overlay
```

Tạo Nginx service chỉ trên node có hostname `swarm-a`:

```bash
docker service create \
  --name swlab-web \
  --network swlab-overlay \
  --constraint 'node.hostname==swarm-a' \
  --replicas 1 \
  --publish published=18080,target=80,protocol=tcp,mode=ingress \
  nginx:alpine
```

**Vì sao constraint?** Nếu để scheduler chọn node bất kỳ, web và client có thể cùng nằm trên một VM. Bài học muốn chứng minh **giao tiếp xuyên node**, nên dùng placement constraints chỉ trong lab.

Kiểm tra:

```bash
docker service ls
docker service ps --no-trunc swlab-web
```

Chỉ tiếp tục khi `swlab-web` task đang `Running` trên `swarm-a`. Nếu `Rejected`/`Pending`, đọc `docker service ps --no-trunc`, image pull status, hostname chính xác và node availability; không vội mở mọi firewall.

### Một lưu ý về image platform

`nginx:alpine` phải có image cho kiến trúc của node A. Nếu node A/B khác CPU architecture, cần registry artifact multi-platform tương thích hoặc pin image riêng; overlay network không tự sửa được lỗi thiếu image platform.

## 28. Lab bước 3: đặt client trên worker B và kiểm tra DNS

Trên manager A tạo client service chạy **trên node `swarm-b`**:

```bash
docker service create \
  --name swlab-client \
  --network swlab-overlay \
  --constraint 'node.hostname==swarm-b' \
  --replicas 1 \
  alpine:3.21 \
  sh -c 'while :; do sleep 3600; done'
```

Quan sát:

```bash
docker service ps --no-trunc swlab-client
```

Chỉ tiếp tục khi `swlab-client` chạy trên `swarm-b`.

### Tìm task container trên VM B

Chạy **trực tiếp trên VM B hoặc Docker context trỏ đúng Engine B**:

```bash
docker ps \
  --filter label=com.docker.swarm.service.name=swlab-client \
  --format '{{.ID}} {{.Names}}'
```

Thay `CLIENT_TASK_CONTAINER_ID` bằng ID thực tế từ lệnh trên; không copy placeholder:

```bash
docker exec CLIENT_TASK_CONTAINER_ID \
  sh -c 'cat /etc/resolv.conf; nslookup swlab-web'
```

Trong image Alpine thông dụng, `nslookup` do BusyBox cung cấp. Nếu image thay đổi và không có diagnostic tool, dùng môi trường debug được phép thay vì sửa production image.

### Kiểm tra HTTP từ client B tới web A

```bash
docker exec CLIENT_TASK_CONTAINER_ID \
  sh -c 'wget -qO- http://swlab-web/ | head -n 3'
```

Kỳ vọng có một phần HTML mặc định của Nginx. Điều đó chứng minh:

1. Client task đã được gắn vào `swlab-overlay`.
2. Docker internal DNS resolve tên service `swlab-web`.
3. Network path từ `swarm-b` qua underlay/VXLAN tới task trên `swarm-a` hoạt động đủ để trao đổi HTTP.
4. Nginx thực sự phục vụ trên port 80.

**Không cần publish 80 của Nginx để client nội bộ gọi `http://swlab-web/`.** Published port `18080` phục vụ thử nghiệm ingress ở bước kế tiếp.

## 29. Lab bước 4: xác minh VIP và task endpoints

Trên manager A:

```bash
docker service inspect swlab-web --format \
  'mode={{.Spec.EndpointSpec.Mode}} virtualIPs={{json .Endpoint.VirtualIPs}}'
```

Trong setup thông dụng, endpoint mode của `swlab-web` là `vip`. Output `VirtualIPs` có thể gồm các entries cho những mạng liên quan; đừng gán một địa chỉ IP trong đó là đúng `swlab-overlay` mà chưa đối chiếu network IDs.

Kiểm tra service networks:

```bash
docker service inspect swlab-web --format \
  '{{json .Spec.TaskTemplate.Networks}}'
```

Kiểm tra overlay:

```bash
docker network inspect swlab-overlay
```

### Vì sao container IP không giống service VIP?

Task container có một IP trên overlay; service cũng có thể có một VIP đại diện cho tập task endpoints. Client resolve service name có thể thấy VIP, không phải IP task cụ thể.

Trong quá trình scale/redeploy:

- VIP tồn tại theo service endpoint lifecycle.
- Task addresses có thể thay.
- DNS/load balancing có thể cập nhật nội bộ.
- Kết nối TCP đã thiết lập với task cũ vẫn có thể bị ngắt khi task đó bị thay.

Không lưu một task IP từ `docker inspect` vào application config như endpoint production lâu dài.

## 30. Lab bước 5: routing mesh qua node không chạy Nginx

Service `swlab-web` được publish `18080` theo `mode=ingress`. Task Nginx bị giới hạn chạy ở VM A, nhưng ingress routing mesh có thể nhận kết nối qua VM B nếu network/firewall cho phép.

Từ **VM A**:

```bash
curl --fail --show-error --max-time 3 \
  http://10.77.0.11:18080/
```

Từ **VM B**:

```bash
curl --fail --show-error --max-time 3 \
  http://10.77.0.12:18080/
```

Thay địa chỉ theo private IP thật của VMs. Cả hai request được kỳ vọng trả HTML Nginx mặc định nếu ingress mesh hoạt động.

Điểm then chốt:

```text
Client → VM B :18080
             ↓
      Swarm ingress mesh
             ↓
      VM A : task swlab-web :80
```

VM B **không cần có task `swlab-web`** để nhận published port `18080` qua ingress mode, nhưng VM B phải là node tham gia Swarm, network/ports được cấu hình đúng và firewall cho phép ingress/data path.

### Nếu VM A thành công nhưng VM B thất bại

Đừng kết luận ngay “DNS overlay hỏng”. Bài kiểm tra này đi qua **published port + ingress mesh**, khác với `wget http://swlab-web/` từ client task trên overlay. Hãy phân loại:

- Host firewall/security group của VM B chặn TCP 18080?
- Overlay ingress VXLAN UDP 4789 bị chặn giữa nodes?
- Swarm ingress network hoặc service published port có vấn đề?
- Client gọi sai IP/interface của VM B?
- Có NAT/router policy khác ở VM B?

Kết hợp với test DNS/HTTP nội bộ của bước 3 để phân biệt.

## 31. Lab bước 6: so sánh với publish mode host

Trên manager A, tạo một service thứ hai **chỉ chạy ở A** và publish host mode:

```bash
docker service create \
  --name swlab-host \
  --network swlab-overlay \
  --constraint 'node.hostname==swarm-a' \
  --replicas 1 \
  --publish published=18081,target=80,protocol=tcp,mode=host \
  nginx:alpine
```

Kiểm tra task placement:

```bash
docker service ps --no-trunc swlab-host
```

Từ VM A:

```bash
curl --fail --show-error --max-time 3 \
  http://10.77.0.11:18081/
```

Từ VM B:

```bash
curl --max-time 3 \
  http://10.77.0.12:18081/
```

Trong setup lab bình thường, cổng `18081` chỉ được publish tại **node A có task**, nên lệnh tới B **không có service listener/routing mesh tương ứng** và có thể fail. Đây là **negative test có chủ đích**; mã lỗi cụ thể phụ thuộc host firewall và routing.

### Kết quả kỳ vọng

| Địa chỉ | `swlab-web` ingress :18080 | `swlab-host` host :18081 |
| --- | --- | --- |
| VM A có Nginx task | Thành công | Thành công |
| VM B không có Nginx task | Có thể thành công qua ingress mesh | Thường không được publish trên B |

Đừng thử nghiệm với cổng internet-facing của host production; phạm vi lab nên được giới hạn trong private underlay network.

## 32. Lab bước 7: DNSRR và danh sách task IP

Trên manager A tạo một service riêng, **không publish ingress port**:

```bash
docker service create \
  --name swlab-dnsrr \
  --network swlab-overlay \
  --endpoint-mode dnsrr \
  --replicas 2 \
  nginx:alpine
```

Chờ cả hai tasks chạy:

```bash
docker service ps --no-trunc swlab-dnsrr
```

Từ client task trên VM B:

```bash
docker exec CLIENT_TASK_CONTAINER_ID \
  sh -c 'nslookup swlab-dnsrr; nslookup tasks.swlab-dnsrr'
```

Ở endpoint mode DNSRR, tên service thường trả **các task IPs**. Số địa chỉ trả về ở một lần truy vấn có thể phụ thuộc trạng thái tasks, cache/resolver và mức hội tụ. Không gán cứng địa chỉ từ output vào app config.

### Khi nào dùng DNSRR?

- Một external/internal LB cần danh sách backend task endpoints.
- Ứng dụng có client-side service discovery với khả năng cập nhật DNS và retry.
- Workload cần tránh service VIP theo kiến trúc đã đánh giá.

**Không dùng DNSRR như biện pháp sửa DNS không hoạt động.** Nếu overlay/gossip bị chặn, cả VIP và DNSRR đều có thể bị ảnh hưởng vì task endpoint information chưa chính xác.

## 33. Lab bước 8: đọc network/task state mà không thay hệ thống

Trên manager A:

```bash
docker network inspect swlab-overlay
docker service inspect swlab-client
docker service inspect swlab-web
docker service ps --no-trunc swlab-web
docker service ps --no-trunc swlab-client
```

Trên VM B:

```bash
docker network ls
docker ps \
  --filter label=com.docker.swarm.service.name=swlab-client
```

Một overlay network được tạo ở manager có thể chỉ xuất hiện/hiện thực tại worker khi node có task/container liên quan; kết quả `docker network ls/inspect` có thể khác theo node và thời điểm. **Không tự kết luận network đã mất chỉ vì worker không hiển thị mọi network object khi chưa có endpoint local**.

### Đọc container networking từ đúng node

Trên VM B sau khi thay ID:

```bash
docker inspect CLIENT_TASK_CONTAINER_ID --format \
  '{{json .NetworkSettings.Networks}}'
```

Đối chiếu tên overlay/network ID và container endpoint. Không dựa chỉ vào `IPAddress` ở một trường chung nếu container có nhiều networks; địa chỉ cần gắn với **đúng network**.

### Kiểm tra DNS phải diễn ra từ đúng nơi

- Host `nslookup swlab-web`: dùng DNS host, có thể không resolve.
- Container `swlab-client` trên `swlab-overlay`: dùng Docker DNS, nên có thể resolve.
- Container không attach overlay: không có quyền/scope khám phá service qua network đó.
- Task của service bị xóa/recreate: container ID cũ có thể không còn hợp lệ cho `docker exec`.

## 34. Lab bước 9: dọn đúng services và overlay của bài thử

Chỉ từ manager của **Swarm lab độc lập**:

```bash
docker service rm \
  swlab-dnsrr \
  swlab-host \
  swlab-web \
  swlab-client
```

Chờ tasks tách khỏi network rồi xác minh:

```bash
docker service ls
docker network inspect swlab-overlay
```

Khi không còn endpoints thuộc lab:

```bash
docker network rm swlab-overlay
```

Nếu network vẫn đang được sử dụng, lệnh có thể báo lỗi do task removal là quá trình bất đồng bộ. **Không xóa network hệ thống hoặc chạy prune toàn Engine để cưỡng bức cleanup.** Kiểm tra các containers/services còn đang gắn trước khi thử lại.

### Có nên chạy `docker swarm leave --force`?

**Không phải bước cleanup mặc định của bài.** `docker swarm leave --force` trên manager có thể phá trạng thái Swarm hoặc ảnh hưởng các services khác. Chỉ teardown cluster nếu hai VMs là **lab dùng một lần, được phép xóa toàn bộ Swarm và đã xác minh không chứa workload khác**. Dọn cluster theo quy trình chủ VM, không copy lệnh xóa của bài vào production.

## 35. Lab tùy chọn: kiểm tra encrypted overlay không phá cấu hình hiện có

Nếu tổ chức muốn thử encryption và có **VM Linux lab, firewall cho ESP và Engine hỗ trợ**, tạo một overlay riêng:

```bash
docker network create \
  --driver overlay \
  --opt encrypted \
  swlab-encrypted
```

Kiểm tra:

```bash
docker network inspect swlab-encrypted
```

Chỉ deploy service test trên network này sau khi kiểm tra hỗ trợ, MTU và đường ESP giữa VMs. Không di chuyển database/production tasks sang encrypted overlay chỉ để thử.

### Những phép đo có ích

- DNS/service connectivity trên encrypted overlay.
- Latency và throughput với workload đại diện.
- CPU usage và packet loss.
- MTU/PMTUD với payload nhỏ và lớn.
- Firewall logs/protocol 50 ESP reachability.
- Behavior sau failover/restart của một task.

**Không dùng packet capture chứa thông tin nghiệp vụ thật để chia sẻ công khai.** Nếu cần chứng minh mã hóa đang hoạt động, làm trong lab có dữ liệu giả và quyền truy cập capture được kiểm soát.

Dọn encrypted network khi không còn endpoint và được phép:

```bash
docker network rm swlab-encrypted
```

## 36. Bốn nhóm lỗi cần phân loại trước khi sửa

| Nhóm | Dấu hiệu | Đầu mối cần kiểm tra |
| --- | --- | --- |
| **Cluster membership/control plane** | Worker không join, node Down, service task Pending | 2377/TCP, manager health/quorum, join token, advertise address |
| **Service discovery/DNS** | `nslookup service` lỗi, tên không tồn tại, sai network | Shared overlay membership, service name, DNS mode, endpoint state |
| **Overlay data path** | DNS resolve nhưng TCP timeout giữa nodes, task cùng node thì OK | 7946/TCP+UDP, VXLAN 4789/UDP, ESP, routing/MTU |
| **Ingress/publish layer** | Internal service OK nhưng external port fail, chỉ một node lỗi | Publish mode, ingress network, host firewall/LB, TCP/UDP port |
| **Application layer** | HTTP 503, auth/TLS fail, process không listening | App logs/health, bind address, port, dependency, resource limits |
| **Storage/placement** | Task chạy node mới nhưng dữ liệu trống hoặc mount fail | Local volume/bind mount, driver, placement constraints |

Bảng có sáu hàng vì hai nhóm cuối thường **bị chẩn đoán nhầm là sự cố overlay** và phải tách ra.

**Nguyên tắc điều tra:** đi từ **node membership → service placement → DNS → data path → ingress → application**, nhưng luôn dựa vào triệu chứng cụ thể để không kiểm tra vòng vo.

## 37. Runbook khi node Ready nhưng service-to-service timeout

Giả sử:

```text
docker node ls            → cả hai nodes Ready
docker service ps          → tasks Running
nslookup swlab-web         → có IP/VIP
wget http://swlab-web/     → timeout
```

Thứ tự tìm nguyên nhân:

1. Xác định source task đang chạy **trên node nào**, destination task trên node nào.
2. Test service HTTP từ một task **cùng node** (nếu có) để xem app listener có hoạt động không.
3. Kiểm tra underlay IP connectivity và route giữa các node theo giao diện đã chọn.
4. Xác minh UDP `4789` (hoặc data-path-port riêng) không bị firewall/cloud ACL chặn.
5. Xác minh `7946/TCP+UDP` để network discovery cập nhật endpoint state.
6. Nếu encrypted overlay, kiểm tra **IP protocol 50/ESP**.
7. Kiểm tra MTU và nested VPN/cloud encapsulation nếu payload lớn bị treo.
8. Kiểm tra overlay subnet có xung đột route/VPN không.
9. Đọc Docker daemon/containerd/network logs và task health.
10. Chỉ thay một network/firewall control sau khi đã xác định bằng chứng và có rollback.

### Vì sao TCP 2377 thành công không đủ?

TCP `2377` cho phép một phần giao tiếp quản lý cluster. Nó **không tự mở đường cho VXLAN UDP**. Một firewall chỉ cho phép control plane có thể tạo trạng thái gây hiểu lầm: nodes join được, service tasks được lập lịch, nhưng data packets giữa nodes bị drop.

### Vì sao `ping` không đủ?

ICMP ping giữa node host addresses chứng minh **một loại traffic underlay** có thể đi qua, không khẳng định UDP 4789 hoặc ESP hoạt động. Ngược lại, một mạng chặn ICMP nhưng cho phép đúng UDP data path vẫn có thể chạy overlay.

## 38. Chẩn đoán ingress khi node không chạy task

Tình huống:

```text
Task web chạy trên A
curl A:18080 OK
curl B:18080 FAIL
wget http://web/ từ client B OK
```

Nhận định:

- Overlay nội bộ có thể vẫn hoạt động vì client B gọi được service web A.
- Vấn đề có thể nằm ở ingress publish path, firewall cho published port trên B, network ingress hoặc cách traffic vào B.
- Không cần thay DNSRR/VIP của service ngay.

Kiểm tra:

```bash
docker service inspect web --format \
  '{{json .Endpoint.Ports}}'
```

```bash
docker service ps --no-trunc web
```

```bash
docker network inspect ingress
```

`docker network inspect ingress` chỉ là lệnh quan sát; **không xóa/tái tạo network đặc biệt này** khi production đang hoạt động.

### Nếu dùng mode host

Nếu service được publish `mode=host`, B không chạy task thì published port **không phải** được nhận trên B theo routing mesh. Đó có thể là **hành vi đúng theo thiết kế**, không phải bug.

### External load balancer cần biết gì?

- Với ingress mode, LB có thể phân phối tới những Swarm nodes được phép nhận published port và đủ healthy.
- Với host mode, LB phải khám phá/giới hạn upstream theo **nodes đang chạy tasks**.
- LB healthchecks và firewall phải được test khi task reschedule.
- Không dựa chỉ vào việc node Docker `Ready` để cho LB coi một HTTP endpoint là healthy.

## 39. Công cụ chẩn đoán trên Linux host: đọc trước khi sửa

Khi được phép trên Docker host Linux:

```bash
ip address
ip route
```

```bash
ss -lnt
ss -lun
```

Đây là các lệnh **đọc trạng thái**. `ss` thấy một socket UDP/TCP đang lắng nghe chưa chứng minh mọi packet từ node khác đi qua network policy.

Trong một lab có quyền quan sát packet:

```bash
sudo tcpdump -ni <UNDERLAY_INTERFACE> \
  'udp port 4789 or udp port 7946 or tcp port 2377'
```

`<UNDERLAY_INTERFACE>` là placeholder, phải thay bằng tên interface thật. Packet capture có thể chứa địa chỉ và payload nhạy cảm; không chạy hoặc lưu capture production khi chưa được phê duyệt.

### Đọc container DNS và route

Trên một task container có công cụ phù hợp:

```bash
cat /etc/resolv.conf
ip route
```

Một image Alpine tối giản có thể không có `ip` vì `iproute2` chưa được cài. Không mặc định mọi image phải chứa package debug. Dùng approved debug image/task trong mạng dành riêng cho chẩn đoán khi cần.

### UDP port tests có giới hạn

Một kết quả `nc -u` hoặc “UDP port open” không đáng tin như TCP handshake: UDP không có handshake buộc dịch vụ trả lời. Cần đối chiếu **packet capture/counters thực tế và HTTP/traffic từ task đích** khi chẩn đoán VXLAN.

## 40. Các lỗi cấu hình thường gặp và cách khắc phục có bằng chứng

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra và hướng sửa |
| --- | --- | --- |
| Worker không join Swarm | Sai advertise address hoặc chặn 2377/TCP | Join command, manager IP, firewall |
| Node Ready nhưng tasks liên node không nói chuyện | VXLAN UDP bị drop | 4789/UDP, data-path-addr, packet counters |
| Overlay chập chờn khi thêm node | 7946/TCP+UDP, gossip/network convergence | Firewall hai chiều, node logs |
| Service name không resolve | Client không cùng overlay hoặc tên sai | `docker service inspect`, network membership |
| Host không resolve được service name | Nhầm host DNS với embedded Docker DNS | Test DNS từ task container |
| Truy vấn service nhận một VIP | Endpoint mode mặc định VIP | `docker service inspect` |
| DNSRR trả IP task đã mất | DNS caching/stale endpoint updates | Task state, cache TTL, retry |
| Task mới chạy node khác, IP thay | Swarm scheduling bình thường | Dùng service name/VIP/LB |
| Client gọi task IP cũ | Hardcode IP hoặc stale DNS | Service discovery và reconnect |
| A:port OK, B:port fail | Ingress/firewall hoặc publish mode host | Endpoint ports, routing mesh, LB |
| Port host mode bị xung đột | Nhiều tasks trên cùng host published port | Placement, one-task-per-node |
| HTTPS với payload lớn treo | Overlay/VPN/ESP MTU/PMTUD | Effective MTU và packet captures |
| Encrypted overlay không hoạt động | ESP bị chặn hoặc platform không hỗ trợ | IP protocol 50, Engine/OS compatibility |
| Vừa đổi address pool, traffic lệch route | Subnet overlap/route conflict | IPAM, host route table |
| Chỉ một node mất kết nối | Firewall/NIC/route/driver trên node ấy | Compare node config và underlay paths |
| Overlay network không hiện ở worker | Chưa có local task endpoint hoặc khác context | Service placement, node network state |
| Task `Rejected` vì image | Registry permission/platform mismatch | `service ps --no-trunc`, pull/digest |
| Task `Running` nhưng HTTP fail | Listener chỉ bind localhost hoặc app unhealthy | App logs, bind address/port |
| DB hoạt động trên A, reschedule sang B mất data | Local volume không theo task | Storage design/replication |
| `docker compose up` không tạo multi-node services | Dùng Compose standalone, không phải Swarm stack | `docker stack deploy` và engine mode |
| Network segmentation không chặn app đã compromise | App có quyền truy cập overlay/credentials | Authn/authz, TLS, least privilege |
| Sau `--attachable`, debug container đọc được app | Network membership được mở rộng | Dùng debug network/role policy |
| Publish ingress lộ trên node không chạy task | Routing mesh đúng thiết kế | Ingress firewall/host mode choice |
| Ingress port bị mở public ngoài ý định | Security groups/firewall policy sai | Giới hạn source, external LB, audit |
| Overlay có nhiều network hops gây latency | VXLAN/ingress forwarding | Placement, host publish, telemetry |
| Node được đánh dấu Down | Control-plane connectivity hoặc host health | 2377, membership, daemon logs |

**Không dùng `docker system prune`, xóa `ingress`, tắt firewall toàn host hoặc `docker swarm leave --force` như một cách xử lý mạng mặc định.** Những hành động này có thể ảnh hưởng services và dữ liệu ngoài phạm vi lỗi.

## 41. Giám sát overlay và giao tiếp giữa nodes

Một chương trình giám sát tốt cần ít nhất bốn lớp:

| Lớp | Chỉ số/bằng chứng |
| --- | --- |
| Swarm control | Manager quorum, node Ready/Active, task Pending/Rejected, service replicas |
| Network underlay | Latency/packet loss, NIC errors, routes, firewall drops, UDP VXLAN reachability |
| Overlay/service discovery | DNS lookup errors, VIP/task endpoint changes, MTU/fragmentation indicators |
| Application | HTTP/gRPC success rate, p95/p99 latency, retries, connection resets, queue lag |

### Canary traffic probes

Có thể triển khai một service canary ở mỗi vùng/node để gọi backend qua overlay một cách đều đặn, thu metric từ **bên trong Docker network**. Một external synthetic probe gọi published port giúp phát hiện ingress failures.

Hai loại probe trả lời câu hỏi khác nhau:

```text
Internal probe:
  Task trên node B → DNS service → overlay → task node A

External probe:
  Client/LB → node published port → ingress/host publish → task
```

Nếu internal probe thành công nhưng external thất bại, tập trung vào ingress/LB/firewall. Nếu external tới A OK nhưng internal liên node lỗi, tập trung overlay/VXLAN/data path.

**Probe vẫn cần giới hạn tốc độ và thông tin truy cập**; không dùng token thật trong log và không tăng traffic chẩn đoán quá mức khi cluster đang yếu.

## 42. Năng lực mở rộng và failure domains

Overlay network giúp Swarm services **di chuyển hoặc phân bố giữa nodes**, nhưng tính sẵn sàng cần nhiều điều kiện khác:

- Nhiều managers đủ quorum.
- Nhiều worker nodes với capacity dự phòng.
- Replicas thực sự được phân tán qua các fault domains.
- External LB hoặc ingress phù hợp.
- State được đưa ra storage có HA hoặc replication.
- Image registry khả dụng cho mỗi node.
- Network underlay có redundancy và latency/MTU phù hợp.
- Application chịu được reconnect/retry và graceful shutdown.

### Khi một node hỏng

Nếu node A mất điện, VXLAN endpoints trên A biến mất; tasks ở A dừng. Swarm có thể lập lịch tasks thay thế sang B/C nếu managers còn quorum và resources thỏa placement. Trong thời gian hội tụ, client có thể gặp lỗi. **Overlay không làm request dang dở tự phục hồi hoặc tự tạo bản sao dữ liệu của task.**

### Khi mạng phân vùng

Một network partition có thể khiến một số nodes không liên hệ managers, hoặc data path giữa nodes bị hỏng trong khi một phần control plane còn hoạt động. Cần phân biệt:

```text
Control plane partition ≠ overlay data path failure
```

hai sự cố có thể chồng lên nhau, nhưng không đồng nhất. Quản trị split-brain/quorum và phục hồi cần theo quy trình Swarm chính thức, không tự `swarm init` một cluster mới trên node đang tách mạng.

## 43. Bảo mật vận hành overlay trong production

Checklist cho network security:

1. Dùng private IP/network được quản trị cho Swarm management và data path.
2. Firewall chỉ cho những nodes đã được phê duyệt nói chuyện trên `2377`, `7946` và VXLAN port.
3. Nếu encrypted overlay, kiểm tra ESP/IP protocol 50 và đo overhead; không mặc định mọi traffic được mã hóa.
4. Không lưu hoặc in Swarm join tokens trong artifact/CI logs.
5. Chỉ manager/admin được phép thay cluster membership và network configuration.
6. Tạo overlay networks riêng theo trust boundary, tránh mạng chung quá rộng.
7. Chỉ publish ports cần thiết, hạn chế ingress bằng LB/firewall/TLS.
8. Không cho standalone debug containers join mạng nhạy cảm khi không cần.
9. Dùng authentication/authorization và TLS/mTLS ở ứng dụng.
10. Không mount Docker socket hoặc cấp daemon credentials cho ứng dụng không tin cậy.
11. Cập nhật Engine/kernel, kiểm soát image digest và registry access.
12. Kiểm tra data path sau mỗi thay đổi firewall, routing, VPN, NIC, MTU hoặc Engine.
13. Đưa dữ liệu stateful ra storage thiết kế riêng, không nhầm overlay với replication.
14. Có incident runbook cho join token leak, node compromise và unauthorized network membership.

**Bảo vệ mạng chỉ là một lớp.** Một process hợp pháp trong overlay đã có database credentials vẫn có thể làm những thao tác mà DB cho phép; cần chính sách ứng dụng và dữ liệu độc lập.

## 44. Checklist triển khai và nghiệm thu một overlay network

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Tất cả nodes thuộc đúng Swarm? | `docker node ls`, cluster ID/context |
| Manager quorum khỏe? | Trạng thái managers và cluster operations |
| Underlay có kết nối hai chiều? | IP route, firewall policy, network monitoring |
| Cổng control 2377/TCP được giới hạn đúng? | Security groups/firewall, không public Internet |
| Gossip 7946/TCP và UDP được cho phép? | Node connectivity/network evidence |
| VXLAN UDP 4789 hoặc port tùy chỉnh mở? | Data path tests/packet counters |
| Data-path-addr đúng NIC? | `swarm init/join` config và underlay reachability |
| Overlay subnet không xung đột? | IPAM review và route table |
| MTU phù hợp VXLAN/ESP? | Packet size/latency tests |
| Cần encryption? | `--opt encrypted`, ESP firewall và support matrix |
| Network membership có nhỏ nhất? | Service-to-network graph |
| `--attachable` có lý do? | Debug/service access policy |
| Services dùng đúng overlay? | Service inspect và task endpoints |
| VIP/DNSRR đã chọn theo use case? | Endpoint mode, DNS behavior |
| App dùng tên service thay task IP? | Configuration và reconnect tests |
| Ports nội bộ có bị publish vô cớ? | Service inspect `.Endpoint.Ports` |
| Ingress vs host publish đã xác định? | Mode, external LB backend config |
| Internal DNS probe cross-node đạt? | Client task trên node B gọi task ở A |
| Ingress published port probe đạt? | External/client probes tới nodes liên quan |
| Task rescheduling đã kiểm thử? | Availability, retry, endpoint updates |
| Overlay có logs/metrics phù hợp? | Network, task, app SLO dashboards |
| Volumes/state không bị nhầm với overlay? | Storage architecture, backup |
| Có kế hoạch rollback thay đổi network? | Config baseline và maintenance plan |
| CI/registry images có thể pull ở mọi node? | Digest/platform/registry access |
| Security review hoàn tất? | Node trust, TLS, secrets, firewall |
| Không đụng mạng hệ thống để debug bừa bãi? | Change approval và safe diagnostics |

**Tiêu chí đạt:** task trên **node B thực sự kết nối được service task ở node A** qua overlay, DNS/VIP/DNSRR có semantics như đã cấu hình, published ports theo đúng ingress/host mode, firewall chỉ mở các đường cần thiết và kết quả được đo cả **internal lẫn external traffic**.

## 45. Câu hỏi tự kiểm tra

1. Overlay network trong Docker Swarm giải quyết bài toán nào so với bridge network cục bộ?
2. Underlay và overlay khác nhau về địa chỉ IP và đường đi packet như thế nào?
3. VXLAN đóng vai trò gì trong việc đưa traffic từ task node A tới task node B?
4. Vì sao node Swarm `Ready` chưa chứng minh service data path hoạt động?
5. Manager, worker, service, task và container khác nhau thế nào?
6. Những port/protocol nào thường cần mở cho Swarm management, gossip và VXLAN?
7. Vai trò của TCP 2377 khác UDP 4789 thế nào?
8. Vì sao phải mở cả TCP và UDP 7946 giữa các nodes?
9. Với encrypted overlay, IP protocol 50 là gì? Nó có phải UDP port 50 không?
10. Vì sao không nên mở các Swarm inter-node ports ra Internet công khai?
11. `--advertise-addr` khác `--data-path-addr` như thế nào?
12. Khi nào nên tách management NIC và data NIC?
13. Vì sao ping thành công giữa hosts chưa chứng minh VXLAN hoạt động?
14. Network `ingress` khác `docker_gwbridge` và overlay tùy chỉnh ra sao?
15. Vì sao không nên xóa `ingress` network trên production để thử sửa lỗi?
16. `docker network create -d overlay` khác việc tạo bridge network bình thường như thế nào?
17. Vì sao nên tạo overlay network trên Swarm manager?
18. `--attachable` cho phép điều gì và có thể tăng những rủi ro nào?
19. Tại sao `docker exec` không cần network `--attachable`?
20. Vì sao task IP không nên được hardcode trong config của một service?
21. Docker embedded DNS thường được quan sát ở địa chỉ nào trong Linux container?
22. Tại sao host `nslookup backend` và container `nslookup backend` có thể khác kết quả?
23. VIP endpoint mode khác DNSRR mode như thế nào?
24. Một service VIP có tự đảm bảo gRPC request không bị ngắt khi task chết không?
25. `tasks.<service>` hữu ích trong tình huống chẩn đoán nào?
26. Vì sao DNSRR cần client hoặc LB xử lý DNS cache và stale task IP?
27. Có giới hạn gì khi kết hợp DNSRR với ingress publishing?
28. Ingress routing mesh cho phép node không chạy task vẫn nhận published port như thế nào?
29. Routing mesh có tự cung cấp WAF, HTTP routing theo host/path hoặc TLS không?
30. `mode=host` khác `mode=ingress` về nodes nhận traffic thế nào?
31. Vì sao publish host mode có thể xung đột port khi scale nhiều tasks trên cùng node?
32. Tại sao internal service-to-service traffic thường không cần publish port?
33. Tại sao overlay segmentation không thay authentication của database?
34. `--opt encrypted` bảo vệ layer nào và không bảo vệ layer nào?
35. Vì sao encrypted overlay vẫn có thể cần app-level TLS/mTLS?
36. MTU mismatch có thể gây lỗi chỉ với payload lớn dù request nhỏ hoạt động như thế nào?
37. Vì sao overlay subnet không nên trùng với VPC/VPN/host route?
38. Trong lab, tại sao dùng placement constraints để chắc chắn có cross-node traffic?
39. Lab nào chứng minh DNS/VIP overlay qua node B sang node A?
40. Lab nào chứng minh ingress routing mesh trên node không chạy Nginx task?
41. Vì sao cổng 18081 host publish không được kỳ vọng có trên worker B?
42. Khi reader/task resolve được service name nhưng HTTP timeout, bạn nên kiểm tra gì tiếp?
43. Vì sao `docker compose up` không tự tạo multi-node Swarm service?
44. `docker stack deploy` có những giới hạn nào so với Compose local?
45. Vì sao service có local named volume không tự mang dữ liệu khi task được lập lịch sang node khác?
46. Khi một node rời cluster, DNS/VIP/task endpoints cần hội tụ ra sao?
47. Những dấu hiệu nào giúp phân biệt ingress lỗi với overlay data path lỗi?
48. Vì sao một phép thử UDP bằng `nc -u` có thể không đủ tin cậy?
49. Khi Swarm bị network partition, vì sao không được tự `swarm init` thêm một cluster trên node tách biệt?
50. Những metrics/probes nào cần có để chứng minh overlay hoạt động bền vững khi task reschedule?

**Ghi nhớ:** **Swarm overlay network nối các task ở nhiều Docker nodes thông qua underlay/VXLAN**, còn managers và cơ chế gossip cung cấp thông tin cluster/endpoint. Các đường quan trọng thường là **`2377/TCP` cho quản lý, `7946/TCP+UDP` cho discovery, `4789/UDP` mặc định cho VXLAN**, và **ESP/IP protocol 50** khi dùng encrypted overlay trên nền tảng hỗ trợ. **DNS/VIP/DNSRR** giải quyết khám phá service bên trong mạng, còn **ingress routing mesh** và publish **`mode=host`** là hai cách đưa traffic từ ngoài vào khác nhau. Chỉ tạo networks cần thiết, giới hạn network membership và published ports, bảo vệ join tokens, sử dụng TLS ở lớp ứng dụng, kiểm tra MTU/subnet và **thực chứng kết nối từ task ở node B tới service ở node A**. Khi lỗi, hãy phân biệt **control plane, DNS, VXLAN data path, ingress và ứng dụng** trước khi sửa firewall, Swarm hoặc storage.
