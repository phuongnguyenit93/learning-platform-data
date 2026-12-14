# Bridge, host, overlay và tác động đến bề mặt tấn công

> **Ngữ cảnh:** Bài thuộc chương **Mạng container** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Mô-đun xây dựng tư duy bảo mật container từ build, phân phối image, kiểm tra CVE/SBOM, bảo vệ registry đến giảm đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Bài này đi sâu vào **bridge, host và overlay networking**, phân tích cách mỗi mô hình thay đổi ranh giới cô lập và bề mặt tấn công, rồi áp dụng các biện pháp kiểm tra, phân đoạn, giảm phơi lộ và quan sát lưu lượng.

**Thông điệp chính:** Chọn driver mạng không chỉ là lựa chọn kết nối. Nó quyết định container dùng network namespace nào, gói tin đi qua bridge/host NIC/đường hầm nào, cổng dịch vụ xuất hiện ở đâu, ai có thể giao tiếp với ai và firewall/chính sách nào thực sự thực thi. **Bridge không tự biến mọi container thành sandbox an toàn; host làm mất lớp cô lập network namespace; overlay không tự mã hóa hoặc phân đoạn mọi lưu lượng chỉ vì đã dùng đường hầm.**

> **Phạm vi kiểm thử:** Ví dụ dùng môi trường Linux/Docker Engine, Docker Swarm hoặc Kubernetes sandbox đã được phép quản trị. Không thay host firewall, route, CNI, Docker daemon hoặc mở cổng trên máy production để làm lab. Docker Desktop, rootless mode, Windows containers, cloud CNI và các phiên bản công cụ có thể khác về khả năng và cách triển khai; đối chiếu tài liệu tương ứng trước khi áp dụng.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích `network namespace`, `veth pair`, Linux bridge, virtual interface, NAT, routing, port publishing, overlay tunnel và VXLAN.
2. So sánh Docker `bridge`, `host` và `overlay` theo mô hình kết nối, phạm vi host, network isolation, cổng mở và các mối đe dọa.
3. Phân biệt **default bridge** với **user-defined bridge**, và hiểu vì sao chỉ tạo mạng riêng chưa đủ bảo vệ traffic east-west.
4. Nhận diện tác động của `-p`/`--publish`, bind `0.0.0.0`, bind loopback và IPv6 lên bề mặt tấn công north-south.
5. Giải thích vì sao container `--network host` dùng network namespace host nhưng **không tự được cấp mọi Linux capabilities**, đồng thời nêu rõ các rủi ro khi process và cổng chia sẻ host.
6. Hiểu overlay cho Docker Swarm: VXLAN, control/data plane, ports giữa nodes, dịch vụ discovery, encrypted overlay và giới hạn bảo vệ.
7. Phân biệt Docker overlay với kiến trúc Kubernetes Pod network/CNI; hiểu `hostNetwork`, `hostPort`, Service/Ingress/Gateway và ý nghĩa của NetworkPolicy.
8. Xây threat model cho đường ingress/egress/east-west, container compromise, lateral movement, DNS/metadata endpoint, port binding và host firewall.
9. Thiết kế biện pháp phòng thủ nhiều lớp: phân đoạn network, deny-by-default policies, TLS/mTLS, quyền Linux tối thiểu, runtime observation và policy kiểm soát deployment.
10. Thực hành kiểm tra `docker network inspect`, `docker port`, `ss`, Kubernetes YAML/NetworkPolicy, thử kết nối được phép/bị từ chối và ghi bằng chứng.

## 2. Tình huống mở đầu: một API chỉ định cho nội bộ lại xuất hiện trên Internet

Đội phát triển có ứng dụng `orders-api` (cổng 8080) và PostgreSQL (cổng 5432). Mục tiêu: API nhận request qua ingress được duyệt; PostgreSQL chỉ nhận kết nối từ API. Một người vận hành chạy:

~~~bash
# ANTI-PATTERN: chỉ là ví dụ rủi ro; không thực thi trên host production.
docker run -d --name orders-api -p 8080:8080 example/orders-api:demo
docker run -d --name orders-db -p 5432:5432 postgres:demo
~~~

Với Docker Engine trong cấu hình phổ biến, `-p 5432:5432` **không chỉ nối API với DB**: nó publish cổng database ra các interface của host theo binding mặc định. Nếu host/firewall/cloud security group cho phép, database có thể truy cập từ mạng ngoài dự kiến. Với `-p` không chỉ rõ host IP, Docker thường bind mọi địa chỉ thích hợp, có thể gồm IPv4/IPv6 tùy cấu hình.

**Một phương án hạn chế phơi lộ hơn** là dùng mạng private dành cho backend và **không publish cổng DB**. API chỉ được publish theo yêu cầu, tốt hơn nữa là qua reverse proxy/gateway có authentication/TLS:

~~~text
Internet / clients
        |
  Approved ingress / gateway
        |
  Published API endpoint
        |
  Application container --(private backend network)--> PostgreSQL
                                      no host port published
~~~

Nhưng ngay cả phương án này vẫn còn câu hỏi: container khác được nối vào backend network có thể truy cập DB không? DB có authentication, TLS, quyền schema tối thiểu không? Ai được quản lý Docker daemon và attach container vào network đó? **Không có một network mode nào thay thế các kiểm soát còn lại.**

## 3. Nền tảng: Linux network namespace là ranh giới gì?

### 3.1. Các tài nguyên network được tách

Trên Linux, network namespace có thể cô lập một số đối tượng network như interfaces, địa chỉ IP, routing tables, port/socket space và các thiết lập network namespace liên quan. Một container thông thường có namespace mạng riêng; nó có thể nhìn thấy `lo` cùng các virtual interfaces được gán, thay vì trực tiếp thấy mọi NIC trên host.

**Điểm quan trọng:** Network namespace không phải một VM. Container vẫn dùng **chung kernel host**, có thể chia sẻ resources khác theo cấu hình. Nếu tiến trình có quyền/capabilities quá rộng hoặc runtime/container escape xảy ra, ranh giới network namespace không phải tuyến phòng thủ cuối cùng.

### 3.2. Veth pair và bridge

~~~text
Host Linux namespace                         Container namespace
--------------------                         -------------------
                                  veth pair
  eth0 ---> LAN / Internet         |
                                   |
  [linux bridge br-demo] -- veth-host <====> eth0 (container, 172.x.y.z)
       |
       +-- veth-host2 <=====================> eth0 (container B)

  IP routing / NAT / firewall
~~~

Một đầu `veth` nằm trong namespace host/bridge, đầu còn lại nằm trong namespace container. Các container trên cùng bridge thích hợp có thể giao tiếp trực tiếp thông qua bridge; truy cập ra ngoài có thể đi qua routing/NAT của host. **Routing/NAT không đồng nghĩa firewall policy**: thay đổi kết nối đến từ topology, Docker rules và host/network policy.

### 3.3. Ba hướng luồng dữ liệu

| Luồng | Ý nghĩa | Ví dụ rủi ro |
|---|---|---|
| **North-south ingress** | Mạng ngoài đi vào container/service | Cổng debug/admin/DB bị publish công khai |
| **North-south egress** | Container đi ra Internet/cloud endpoints | Exfiltration, command-and-control, tải payload, metadata API |
| **East-west** | Container/service giao tiếp nội bộ | Lateral movement sang DB, secrets service, sidecar, control plane |

**Chú ý:** Docker bridge, host và overlay đều có thể mang cả ba loại luồng; tên driver không đủ để kết luận traffic có được lọc, ghi log hay mã hóa không.

## 4. Định nghĩa nhanh: bridge, host và overlay

| Tiêu chí | **Bridge** (Docker local) | **Host** | **Overlay** (Docker Swarm) |
|---|---|---|---|
| Network namespace container | Riêng trong cấu hình phổ biến | Chia sẻ namespace mạng host | Thường là namespace riêng cho task/container |
| Phạm vi kết nối | Thường cùng Docker host trên một bridge | Cùng stack mạng của host | Kết nối containers/services giữa nhiều Swarm nodes |
| IP/port container | IP riêng; host publish theo cấu hình | Dùng IP/port namespace của host | Endpoint trong overlay network, service discovery/VIP/DNS tùy Swarm |
| Expose vào host/public network | Qua port publish, routing và firewall | Process bind trực tiếp trên host namespace | Qua service port publish/routing mesh/host publish hoặc gateway, tùy service |
| Network separation mặc định | Có tách namespace; container trên cùng network thường kết nối được | **Không có cô lập namespace mạng khỏi host** | Có overlay network membership; không mặc nhiên microsegment cùng network |
| Cross-node | Không tự tạo chỉ bằng local bridge | Không tự cung cấp container network cross-node | Có, thông qua overlay control/data plane |
| Mã hóa traffic nội bộ | Không tự động application TLS | Không tự động TLS | Không mặc định toàn bộ data plane mã hóa; có tùy chọn encrypted overlay với giới hạn |
| Rủi ro điển hình | Publish quá rộng, cùng bridge lateral movement, egress tự do | Port collision, host service exposure, giảm isolation | VXLAN/underlay phơi lộ, overlay rộng, control plane và node compromise |

**Phạm vi bảng:** Mô tả Docker Engine Linux và Docker Swarm thường gặp. Kubernetes Pod networking dùng CNI theo plugin; một CNI có thể dùng VXLAN/IP-in-IP/native routing/eBPF thay vì Docker `overlay` driver.

### 4.1. Không nhầm “mô hình kết nối” với “chính sách an ninh”

- `bridge` là cơ chế kết nối layer 2 trên một host trong Docker.
- `host` là quyết định dùng chung network namespace host.
- `overlay` tạo mạng ảo nhiều host, thường dựa vào encapsulation.
- **NetworkPolicy/ACL/firewall** quyết định ai được phép giao tiếp.
- **TLS/mTLS** bảo vệ xác thực và/hoặc tính bí mật ở tầng transport/application.
- **Linux capabilities, seccomp, AppArmor/SELinux** giảm khả năng tiến trình lạm dụng kernel/host.

Không một công nghệ riêng lẻ nào trong các lớp trên là “chống lateral movement” hoàn chỉnh.

## 5. Docker default bridge và user-defined bridge

### 5.1. Default bridge `bridge`

Docker Engine thường tạo default bridge network khi cài đặt (thường liên hệ với `docker0` trên Linux). Container không chỉ rõ network có thể tham gia default bridge. Trong nhiều cấu hình, container trên cùng default bridge có thể kết nối bằng IP; DNS name-based service discovery không tiện như user-defined bridge (một số cơ chế legacy linking khác biệt theo version).

**Rủi ro của default bridge dùng chung:**

- Container thuộc các ứng dụng/đội khác nhau bị gom vào cùng một broadcast/network segment mà không chủ ý.
- Nếu có giao tiếp nội bộ được cho phép, container bị xâm nhập có thể scan/lateral-move tới peer.
- Khó áp quản trị vòng đời network theo ứng dụng.
- Một số ràng buộc IP/routing/firewall mặc định có thể bị thay bởi cấu hình daemon.

### 5.2. User-defined bridge

Tạo một network bridge riêng cho ứng dụng:

~~~bash
# Chỉ chạy trên host Docker lab có quyền; thao tác tạo network, không sửa host production.
docker network create --driver bridge lab-app-net

# Quan sát cấu hình và các container đang tham gia.
docker network inspect lab-app-net
~~~

User-defined bridge hỗ trợ DNS resolution theo container names/network aliases, lifecycle riêng, khả năng gắn/tách container theo network và giảm giao tiếp với containers nằm trên **các Docker bridge networks khác** trong cấu hình thông thường. Tuy nhiên containers **trong cùng** một user-defined bridge thường có thể kết nối đến các ports đang listen nếu firewall/ứng dụng không chặn.

**Không coi user-defined bridge như một firewall “chỉ API được tới DB”** nếu API, DB và container không tin cậy đều nằm trên cùng network.

### 5.3. Nhiều bridge networks để tách lớp

~~~text
           frontend bridge (lab-front)
                   |
         gateway / reverse proxy
                   |
            orders-api container
                   |
           backend bridge (lab-back)
                   |
               postgres

     billing-api (không attach lab-back)  X  postgres
~~~

API có thể có hai network interfaces khi attach vào frontend và backend. DB chỉ attach backend. Gateway chỉ attach frontend và API-facing network. **Đây là phân đoạn topology**, không thay DB authentication/TLS; người có quyền Docker daemon thường có thể attach một container khác vào network, vì vậy Docker daemon/socket access phải được bảo vệ.

### 5.4. `--internal` và các giới hạn

Docker hỗ trợ tạo bridge network dạng internal:

~~~bash
docker network create --driver bridge --internal lab-db-internal
~~~

Chế độ `--internal` nhằm hạn chế kết nối ngoài network qua cơ chế routing mà Docker cấu hình. Nhưng mức cách ly thực tế phụ thuộc driver, daemon, phiên bản và host networking. **Không khẳng định `--internal` ngăn mọi truy cập từ host, container privileged, proxy/port publishing hoặc daemon administrator.** Phải thử egress/ingress theo topology cụ thể và thêm các kiểm soát host/application.

### 5.5. `EXPOSE` không phải `-p`

~~~dockerfile
EXPOSE 8080
~~~

`EXPOSE` khai báo/ghi metadata cổng ứng dụng dự kiến dùng trong image; nó **không tự publish cổng lên host**. Trái lại:

~~~bash
docker run --publish 8080:8080 ...
~~~

đề nghị Docker publish host port. Không đánh giá phơi lộ chỉ bằng `EXPOSE` trong Dockerfile; phải kiểm tra cấu hình lúc chạy.

## 6. Port publishing: điểm phơi lộ thường bị bỏ sót

### 6.1. Ba cách publish và ý nghĩa

~~~bash
# Không chỉ rõ host IP: thường publish trên mọi host interface tương ứng.
docker run --publish 8080:8080 ...

# Chỉ yêu cầu bind IPv4 loopback trên Docker host.
docker run --publish 127.0.0.1:18080:8080 ...

# Publish UDP port có chủ đích (không đồng nghĩa cùng bảo vệ như TCP).
docker run --publish 127.0.0.1:15353:5353/udp ...
~~~

Các lệnh có dấu `...` là **minh họa**, không thể chạy nguyên văn. Với production, phải kiểm tra Docker Engine/Desktop phiên bản, IPv6, firewall và network routing; loopback binding không nên bị coi là chứng cứ cô lập tuyệt đối nếu có reverse proxy/tunnel hoặc cấu hình host bất thường.

### 6.2. Mối quan hệ với NAT/firewall

~~~text
External client -> host eth0:8080
  -> Docker port publishing/NAT/routing rules
  -> container IP:8080 trên bridge
  -> application listener
~~~

Lưu lượng vào một Docker-published port có thể được chuyển tiếp bằng firewall/NAT ở host. Các rule Docker đặt có thể ảnh hưởng cách host firewall xử lý forwarding; **một host INPUT rule cho TCP 8080 không chắc là điểm duy nhất lọc lưu lượng đã DNAT và forward**.

### 6.3. `0.0.0.0` không phải “chỉ truy cập từ container”

Một process bind `0.0.0.0:8080` bên trong **network namespace của container bridge** có nghĩa listen trên các interface IPv4 trong namespace đó. Nó **chưa tự** publish host port. Nhưng nếu có `-p 0.0.0.0:8080:8080` hoặc policy routing phù hợp, host có thể nhận kết nối từ mạng ngoài.

Ngược lại, process bind `127.0.0.1` **bên trong container** chỉ nhận traffic từ loopback container, nên publish host port vào container IP có thể **không** tới listener này. Phải phân biệt *bind address inside container* và *host publish bind address*.

### 6.4. IPv6 làm thay đổi đánh giá

- Host có thể có IPv4 lẫn IPv6 interfaces.
- Published port không chỉ rõ IP có thể bind cả IPv6 trong cấu hình hỗ trợ.
- Host firewall v4 và v6 có policy khác nhau.
- Container/network có thể bật IPv6 và routing trực tiếp tùy driver/daemon.

**Không kết luận “chỉ mở IPv4” chỉ vì kiểm tra `ss -lnt4` hoặc một lệnh `curl -4`.** Kiểm tra listen/routing/firewall cho cả hai protocol stacks khi môi trường hỗ trợ.

### 6.5. Cổng đã publish còn có thể được forward từ nơi khác

Một cổng chỉ bind loopback trên host có thể được reverse proxy, SSH tunnel hoặc port forwarding công bố ra ngoài. Khi triage, vẽ **toàn bộ đường ingress từ client đến container**; không chỉ nhìn kết quả `docker port`.

## 7. Host networking: ít lớp mạng hơn, ít cô lập hơn

### 7.1. Ý nghĩa của `--network host`

Trên Linux Docker Engine, container ở host network mode chia sẻ network namespace của host. Process dùng các interface, routing table và port space của host; container không được cấp IP bridge riêng cho interface ứng dụng theo mô hình này.

~~~text
                  Linux host network namespace
        +--------------------------------------------+
        | eth0, lo, routes, listening TCP/UDP ports  |
        | host services                              |
        | process from container --network host      |
        +--------------------------------------------+
~~~

### 7.2. Những tác động bảo mật trực tiếp

1. Process có thể bind host ports trực tiếp theo capabilities/permissions và host policy.
2. Port conflicts với host services hoặc containers host-network khác.
3. Application listener có thể bị phơi lộ qua mọi interface host nếu bind `0.0.0.0`/`::`.
4. Ranh giới giữa các containers và host ở lớp network namespace bị mất; `localhost` của process trỏ host loopback, có thể tiếp cận host-local listeners không dự định cho container.
5. Host traffic observation, firewall/routing behavior và khả năng thay network config phụ thuộc các capabilities thực cấp cho process.

**Quan trọng:** Host mode **không tự cấp** `CAP_NET_ADMIN`, `CAP_NET_RAW` hay UID 0. Nhưng nếu đi kèm `--privileged`/capabilities cao, rủi ro tăng mạnh. Ngay cả khi chạy non-root và drop capabilities, dùng chung network namespace vẫn bỏ đi một lớp tách biệt.

### 7.3. `-p` không có ý nghĩa port mapping như bridge

Trên Docker Engine, `--publish`/`-p` khi dùng `--network host` không tạo NAT port mapping như bridge và thường bị bỏ qua kèm cảnh báo. Port mà tiến trình bind chính là port ở host namespace. Vì thế không dùng `-p 127.0.0.1:18080:8080` để mong giới hạn một app host-network vốn listen `0.0.0.0:8080`.

### 7.4. Host mode không phải lựa chọn mặc định cho hiệu năng

Host networking có thể giảm một số overhead do bridge/NAT hoặc hỗ trợ ứng dụng cần network stack host. Nhưng cái giá gồm mất network namespace isolation, port collisions, rủi ro mở host services và phức tạp firewall/observability. Chỉ chọn khi có yêu cầu đo đạc/architecture rõ, có compensating controls.

### 7.5. Phân biệt Linux Docker Engine và Docker Desktop

Host networking trên Docker Desktop có hỗ trợ/tùy chọn riêng tùy phiên bản (như Docker Desktop 4.34 trở lên có hỗ trợ lựa chọn host networking theo tài liệu), nhưng không đồng nhất hoàn toàn với việc dùng host Linux network namespace của một bare-metal Docker Engine. Windows containers, rootless Docker và các nền tảng khác cũng có giới hạn riêng. **Không sao chép kết quả lab Linux host mode sang mọi OS mà không kiểm tra tài liệu.**

## 8. Docker Overlay: kết nối nhiều node bằng mạng ảo

### 8.1. Một overlay network hoạt động thế nào?

Trong Docker Swarm, overlay networking giúp các services/tasks trên các nodes khác nhau thuộc cùng network giao tiếp. Một triển khai phổ biến dùng **VXLAN (Virtual Extensible LAN)** để encapsulate layer-2 frames qua underlay IP network.

~~~text
Swarm node A                                  Swarm node B
--------------------                          --------------------
Container A                                   Container B
  eth0 (overlay IP)                              eth0 (overlay IP)
       |                                               |
    local endpoint                                  local endpoint
       |                                               |
    VXLAN encapsulation  ===== UDP underlay =====  VXLAN decapsulation
       |                                               |
    host physical NIC ---- routers / switches ---- host physical NIC
~~~

VXLAN là cơ chế vận chuyển, **không phải bằng chứng end-to-end encryption hoặc application authorization**.

### 8.2. Docker Swarm control plane và data plane

Khi triển khai Swarm overlay, tài liệu Docker thường yêu cầu các ports giữa nodes liên quan:

| Port/protocol | Vai trò phổ biến | Kiểm soát |
|---|---|---|
| **TCP 2377** | Swarm cluster management/control (manager) | Chỉ các Swarm nodes/management paths được duyệt |
| **TCP/UDP 7946** | Node discovery/communication | Giới hạn vào node network tin cậy |
| **UDP 4789** | VXLAN overlay data path mặc định | **Không phơi ra mạng không tin cậy/Internet** |

Con số trên là Docker Swarm defaults thường gặp; network topology hoặc data-path port có thể được tùy chỉnh. **Không mở các port này cho 0.0.0.0/0** trên Internet chỉ để các node kết nối được. Dùng underlay private network/VPN hoặc bảo vệ tương đương và host/cloud firewall allowlist theo node addresses.

### 8.3. Overlay membership không tự microsegment

Nếu nhiều services đều tham gia một overlay network, chúng có thể giao tiếp ở mức network theo policies và app listeners. Tạo “một overlay toàn production” cho mọi team có thể làm lateral movement lan rộng khi một service bị chiếm.

Thiết kế networks theo trust zone:

~~~text
overlay-edge     : reverse proxy -> API
overlay-app-db   : API -> database
overlay-metrics  : approved metrics agents -> application endpoints

Unrelated worker: không attach overlay-app-db.
~~~

**Bảo vệ Docker daemon/Swarm role:** Principal có quyền tạo services/attach workloads vào overlay có thể thay connectivity, nên overlay membership chỉ là một phần của kiểm soát truy cập.

### 8.4. Swarm routing mesh và published ports

Với Docker Swarm services, mặc định `--publish` ingress mode có thể sử dụng **routing mesh**: node nhận kết nối trên published port rồi chuyển tới task ở node khác. Do đó **một service chạy chỉ trên node B vẫn có thể có published port trên node A**. Khi audit bề mặt tấn công, kiểm tra port publish của Swarm service, không chỉ container ports hoặc node đang chạy task.

Swarm cũng có khả năng `mode=host` cho service port publishing theo cấu hình, nghĩa là exposed port phụ thuộc node có task; không nhầm với `--network host` của Docker container. Phải đọc cấu hình service port mode và network attachment.

### 8.5. Mã hóa overlay và giới hạn

Docker Swarm có tùy chọn tạo **encrypted overlay network** trên các môi trường hỗ trợ (ví dụ `--opt encrypted`) để bảo vệ traffic giữa overlay endpoints/nodes bằng cơ chế IPSec theo triển khai Docker. Không mặc định **mọi overlay traffic** mã hóa khi chỉ dùng `--driver overlay`.

Giới hạn:

- Control plane TLS không tự đồng nghĩa overlay application data plane mã hóa.
- Encrypted overlay có requirements/platform caveats và performance cost.
- Cấu hình encryption không bảo vệ dữ liệu khi endpoint/application bị compromise.
- Các workloads không thuộc overlay (hostNetwork, published ports, external clients) có thể đi đường khác.
- mTLS giữa workloads vẫn có giá trị cho **service identity, mutual authentication và authorization**, nhất là zero-trust.

### 8.6. `--attachable` không phải thuộc tính chỉ thuần tiện dụng

Một Swarm overlay `--attachable` cho phép standalone containers được attach theo quyền Docker và khả năng nền tảng. Nếu cấp quyền Docker daemon quá rộng, người vận hành/attacker có thể đưa container thử vào network của service khác. Cần giới hạn daemon/API access, network creation và membership operations.

## 9. Docker Overlay và Kubernetes CNI: không đánh đồng

Kubernetes định nghĩa mô hình Pod network và dùng **CNI plugin** hoặc giải pháp networking để hiện thực kết nối. Plugin có thể dùng bridge/veth, VXLAN, Geneve, IP-in-IP, native routing, eBPF hoặc cơ chế cloud VPC; không mặc định dùng **Docker Swarm overlay driver**.

| Khía cạnh | Docker Swarm overlay | Kubernetes Pod networking |
|---|---|---|
| Control plane | Swarm cluster management/services | Kubernetes API/control plane + CNI management |
| Data plane | Docker overlay/VXLAN theo cấu hình | Phụ thuộc CNI: VXLAN, IPIP, native routing, eBPF... |
| Service discovery | Swarm DNS/VIP/tasks | Kubernetes Services/DNS, kube-proxy hoặc eBPF equivalents |
| Segment workloads | Docker networks, service attachments, firewall | Namespaces + NetworkPolicy (nếu CNI enforce) + additional policies |
| Host namespace | Docker `--network host` | Pod `hostNetwork: true` |
| Encryption | Docker overlay `--opt encrypted` trên môi trường hỗ trợ | CNI/platform-specific WireGuard/IPsec/mTLS; **không mặc định** |
| Policy portability | Docker-specific | Kubernetes NetworkPolicy API chung, enforcement phụ thuộc CNI |

Một Kubernetes Service có ClusterIP **không phải firewall**, và một Pod ở namespace riêng **không tự bị cô lập network** khi không có NetworkPolicy hoặc sản phẩm riêng thực thi.

### 9.1. Pod namespace khác container namespace đơn lẻ

Các container thông thường **trong cùng một Kubernetes Pod** chia sẻ network namespace và địa chỉ IP/port space; chúng có thể giao tiếp qua `localhost`. Điều này khác với nhiều Docker bridge containers riêng biệt. Khi threat model sidecar, xem Pod như một trust unit ở tầng mạng.

### 9.2. CNI overlay không tự yêu cầu mở đúng các port Swarm

Flannel VXLAN, Calico VXLAN/IP-in-IP, Cilium Geneve/VXLAN hay cloud VPC implementations có underlay ports/protocols và yêu cầu firewall khác nhau. **Không mở TCP 2377, TCP/UDP 7946, UDP 4789 chỉ vì cluster là Kubernetes.** Dùng tài liệu CNI phiên bản và mode thực tế để xác định underlay ACL cần thiết.

## 10. Kubernetes Pod network, `hostNetwork` và cổng ngoài cluster

### 10.1. Pod network model

Kubernetes thông thường cấp IP cho từng Pod; các containers trong cùng Pod dùng chung network namespace và `localhost`. Pod ở những nodes khác nhau có thể giao tiếp theo mô hình cluster networking mà CNI hiện thực (dưới điều kiện policy/network). Điều đó **không** đồng nghĩa chúng dùng một Ethernet broadcast domain thực tế hoặc cùng một Docker bridge.

~~~text
Node A                                Node B
  Pod orders-api (10.244.x.y)           Pod orders-db (10.244.a.b)
        |                                      |
    CNI veth/routing                    CNI veth/routing
        |                                      |
      node NIC ===== underlay / tunnel ===== node NIC
~~~

### 10.2. `hostNetwork: true`

~~~yaml
# Pseudocode Pod fragment, không tự triển khai trong production.
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
  containers:
    - name: node-agent
      image: registry.example.invalid/team/node-agent@sha256:REPLACE_WITH_DIGEST
~~~

Pod với `hostNetwork: true` dùng network namespace của node thay vì Pod network namespace thông thường. Nó có thể cần cho một số node agents hoặc networking components, nhưng có rủi ro:

- Process có thể listen trực tiếp trên node IP/interfaces.
- Dùng chung host port space, dễ port collision.
- Traffic đến host services/loopback khác với Pod bridge model.
- Phân tích NetworkPolicy không còn áp cùng cách với Pod thường; tùy CNI, hostNetwork traffic có thể **không được** Kubernetes NetworkPolicy mặc định cô lập.
- Cần quyền Linux, Pod Security Standards và runtime security context phù hợp; `hostNetwork` không tự đồng nghĩa `privileged` nhưng là mở rộng bề mặt tấn công.

**Đừng giả định:** Một NetworkPolicy default-deny dành cho Pod có `hostNetwork` luôn chặn nó với đầy đủ semantics. Hãy kiểm tra tài liệu CNI và dùng host firewall/host endpoint policy nếu sản phẩm hỗ trợ.

### 10.3. `hostPort` và `NodePort` khác nhau

- `containerPort`: khai báo metadata về cổng container, không tự mở node.
- `hostPort`: ánh xạ Pod/container port lên một cổng cụ thể ở node theo cơ chế runtime/CNI; làm tăng phơi lộ và có khả năng gây tranh chấp cổng.
- `Service type: NodePort`: yêu cầu Kubernetes expose service qua port trên node network theo cấu hình cluster; không chỉ node đang chạy Pod.
- `Service type: LoadBalancer`: có thể tạo load balancer bên ngoài cluster theo cloud/controller; reachability phụ thuộc provider/firewall.
- `Ingress/Gateway`: routing HTTP/TCP/UDP theo controller, thường là đường vào ứng dụng; không tự thay backend policies.

**Audit theo end-to-end path**: DNS/public LB → node/ingress/gateway → Service/Pod IP → app listener. Đừng chỉ nhìn `containerPort` rồi nói service chưa công khai.

### 10.4. Pod Security Standards

Kubernetes Pod Security Standards (PSS) có ràng buộc liên quan `hostNetwork`, `hostPort` và host namespace trong những security profiles (ví dụ Baseline/Restricted không cho host namespaces). Cần enforce bằng Pod Security Admission hoặc policy engine tương đương, có exception theo namespace/workload được phê duyệt và audit. Không dùng mỗi NetworkPolicy để ngăn việc một team tạo Pod hostNetwork nếu họ được phép create workload và policy admission không kiểm soát.

## 11. NetworkPolicy: microsegmentation ở Pod layer

### 11.1. NetworkPolicy không tự hoạt động nếu CNI không hỗ trợ

Kubernetes NetworkPolicy API mô tả ý định ingress/egress cho pods, nhưng việc thực thi thuộc CNI/network policy provider. Một cluster có thể nhận và lưu object `NetworkPolicy` thành công trong API mà dataplane **không enforce** nếu plugin không hỗ trợ hoặc tính năng bị tắt.

**Bắt buộc xác minh bằng lưu lượng thật**: Sau khi tạo policy, một kết nối phải bị từ chối từ Pod ngoài scope, trong khi đường được phép vẫn hoạt động. `kubectl get networkpolicy` không phải chứng cứ enforcement đủ.

### 11.2. Mặc định nếu không có policy

Theo Kubernetes NetworkPolicy model, Pod không được chọn bởi ingress/egress isolation policies có thể nhận/gửi traffic theo network reachability mặc định. Việc tạo namespace riêng **không tự áp default-deny**.

### 11.3. Default-deny mẫu

~~~yaml
# Chỉ triển khai trong namespace demo thuộc sandbox vì có thể chặn mọi giao tiếp.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: demo
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Policy này chọn các Pod trong namespace `demo` và tạo isolation cả ingress/egress theo model của NetworkPolicy; vì không có allow rules, nó deny traffic thuộc phạm vi policy **trừ ngoại lệ/đặc tính CNI/host traffic được triển khai**.

**Nguy hiểm khi thử production:** Một default-deny egress có thể làm hỏng DNS, kết nối DB, metrics, external APIs, readiness probe hoặc các luồng node/system đặc biệt tùy platform. Phải lập allow rules và rollout theo từng namespace/canary.

### 11.4. Ingress: chỉ API được vào PostgreSQL

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: db-ingress-from-orders-api
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: orders-db
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 5432
~~~

Rule này chỉ cho phép **ingress đến Pods `app=orders-db` trong namespace `demo` từ Pods `app=orders-api` cũng trong namespace đó** trên TCP/5432 theo NetworkPolicy semantics. Nếu có default-deny egress ở client, **phải cấp egress tương ứng**; chỉ ingress allow một phía chưa bảo đảm kết nối thành công.

### 11.5. Egress: chỉ API đến DB trên TCP/5432

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-egress-to-db
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: orders-db
      ports:
        - protocol: TCP
          port: 5432
~~~

Nếu đã có `default-deny-all` ở `demo`, hai rules ingress/egress trên kết hợp sẽ cho phép luồng API→DB; các kết nối khác vẫn có thể bị chặn. Return traffic của connections được cho phép thường được xử lý theo connection tracking của dataplane/CNI; cách thực thi chi tiết cần kiểm tra khi debug.

### 11.6. DNS thường bị quên sau default-deny

Trong nhiều clusters, DNS chạy trong `kube-system` với các Pods CoreDNS. Ví dụ egress DNS:

~~~yaml
# MẪU cho cluster có CoreDNS pods mang label k8s-app=kube-dns trong kube-system.
# Nếu dùng NodeLocal DNSCache, DNS ngoài cluster hoặc labels khác, phải điều chỉnh.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-egress-dns
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
~~~

Ở đây **namespaceSelector và podSelector trong cùng một phần tử `to`** có nghĩa giao của hai điều kiện (AND). Các phần tử `to` riêng biệt lại là lựa chọn thay thế (OR). Một lỗi YAML thụt dòng có thể vô tình cho phép DNS tới mọi Pod ở namespace hoặc mọi namespace có Pod label tương ứng.

**Ghi chú kỹ thuật:** NodeLocal DNSCache, hostNetwork DNS, NAT trước/sau NetworkPolicy và Service VIP có thể làm chính sách này không đủ/không có hiệu lực như kỳ vọng. Kiểm tra CNI mode và test cả UDP/TCP DNS trong lab.

### 11.7. NetworkPolicy là tập các allow rules cộng dồn

Nếu nhiều NetworkPolicies cùng chọn một Pod, những luồng được allow theo từng chiều được **hợp (additive/union)** lại. Standard NetworkPolicy không có một `DENY` rule riêng luôn ưu tiên hơn mọi allow khác. Vì thế:

- Một default-deny và một rule allow rộng có thể mở thêm lưu lượng ngoài dự kiến.
- Mọi Pod/namespace labels được dùng làm security selector phải được quản trị.
- Có những policy extensions của CNI hỗ trợ priority/deny/FQDN/L7, nhưng đó **không phải** semantics của NetworkPolicy API chuẩn.
- Để traffic giữa hai Pods được phép, egress của source **và** ingress của destination phải không bị policy chặn.

### 11.8. Namespace label và selector rủi ro

Nếu quyền sửa namespace labels được cấp rộng, một người có thể đổi label để lọt vào whitelist `namespaceSelector`. Bảo vệ RBAC/admission với label dùng cho security policy. Với label chuẩn `kubernetes.io/metadata.name`, vẫn cần kiểm tra tính nhất quán của platform/phiên bản Kubernetes và đừng nhầm tên namespace với trust level của toàn bộ Pods trong đó.

## 12. NetworkPolicy không phải tường lửa cho mọi ngóc ngách

### 12.1. Những trường hợp cần chú ý

| Trường hợp | Giới hạn quan trọng |
|---|---|
| `hostNetwork` Pods | Enforcement có thể khác hoặc không thuộc chuẩn pod policy của CNI |
| Traffic từ host/node tới Pod | Có ngoại lệ/semantics riêng; không coi NetworkPolicy chặn toàn bộ |
| NodeLocal DNSCache | DNS có thể qua node-local IP, không match CoreDNS Pod selector |
| Service VIP/NAT | Address mà policy engine thấy có thể khác IP đích từ client, tùy dataplane |
| Ingress controller | Traffic tới Pod có thể mang source IP của gateway/node hoặc được SNAT |
| Pod→cloud metadata endpoint | Cần host/cloud metadata protections ngoài NetworkPolicy |
| L7 identity/auth | Standard NetworkPolicy lọc network/port, không hiểu user/JWT/HTTP path |
| TLS certificate verification | Không được NetworkPolicy cung cấp |
| Network traffic cùng Pod | Containers chia sẻ network namespace và localhost |
| Privileged attacker/host compromise | Có thể thay netfilter/eBPF/routes và vượt nhiều lớp network policy |

### 12.2. NetworkPolicy không mã hóa

Một policy cho phép TCP/5432 không tự tạo TLS cho PostgreSQL. Nếu traffic đi qua node boundary hoặc môi trường đa tenant, hãy cấu hình **TLS/mTLS đúng endpoint**, xác thực certificate/identity và hạn chế database user privileges; hoặc dùng CNI encryption khi phù hợp nhưng không thay application authentication.

### 12.3. CNI-specific policies

Một số CNI hỗ trợ mở rộng như global network policies, host endpoint policies, L7-aware eBPF policies, FQDN-based egress hoặc policy tiers. Chúng giúp xử lý những giới hạn của standard NetworkPolicy **nếu được cấu hình và kiểm thử đúng**, nhưng không portable giữa tất cả CNI. Ghi version, kernel prerequisites và phương thức quan sát policy verdict trước khi dựa vào các tính năng này.

## 13. Host firewall, Docker firewall backend và thứ tự xử lý gói

### 13.1. Không chỉ nhìn host `INPUT` chain

Một packet từ ngoài đến Docker published port có thể bị DNAT/chuyển tiếp, nên đường qua Linux forwarding/firewall chains có thể khác packet đến host local process. Docker tự tạo firewall/NAT rules theo backend để triển khai network. Kết quả còn phụ thuộc các rules host/cloud CNI, iptables/nftables backend, rootless/Desktop mode và phiên bản.

### 13.2. `DOCKER-USER` không phải câu trả lời cho mọi host

Với Docker Engine cấu hình **iptables firewall backend**, `DOCKER-USER` là chain thường được tài liệu Docker nêu để quản trị rules bổ sung trên forwarded traffic trước Docker forwarding rules. Nhưng **không được mặc định chain này tồn tại hay có cùng ý nghĩa khi Docker dùng nftables backend**, vì backend nftables khác về hook/chain và cách tích hợp.

**Thực hành:** Kiểm tra Docker Engine version/firewall backend, host firewall framework và đường packet thực tế; phối hợp platform/security owner trước khi viết rules. Không paste lệnh flush/nftables/iptables từ bài blog vào host production.

### 13.3. Ví dụ câu hỏi debug

- Request đến host `eth0:8080` đi tới chain nào trước DNAT và sau DNAT?
- Có cloud security group hoặc provider firewall chặn ingress ngoài host không?
- Docker container có listen `0.0.0.0` trong namespace của nó hay chỉ `127.0.0.1`?
- `docker port` hiển thị `0.0.0.0`, `127.0.0.1` hay IPv6 bind?
- Overlay task có được expose qua Swarm routing mesh trên nodes khác không?
- Có proxy, load balancer, SSH tunnel hoặc ingress làm thay nguồn IP không?

### 13.4. Điều kiện đầy đủ để một port bị phơi lộ

~~~text
Exposure = listener exists
           AND path exists (routing / publish / proxy / service)
           AND network/firewall allow
           AND peer can reach protocol/address
           AND application accepts connection
~~~

Các yếu tố có thể khác nhau theo IPv4/IPv6 và theo node. **Không dùng một dấu tích “port published” làm kết luận duy nhất; nhưng publish không cần thiết vẫn là rủi ro phải loại bỏ.**

## 14. DNS, service discovery và lateral movement

### 14.1. DNS là điểm thuận tiện cũng là điểm tấn công

Trong user-defined Docker bridge và overlay/Swarm, DNS/service discovery giúp containers tìm nhau theo tên. Kubernetes cũng dùng DNS cho Services/Pods theo cấu hình. Nếu container bị chiếm và có network reachability, việc tìm `orders-db`, `vault`, `metrics` hay service names có thể giảm công sức reconnaissance.

**Biện pháp:** Network segmentation, DNS egress controls khi phù hợp, authentication/mTLS ở service đích, logging DNS/connection anomalies, bảo vệ credentials và ứng dụng. Không chỉ đổi tên service để “ẩn” database.

### 14.2. IP không phải danh tính dịch vụ

Một IP container/Pod có thể đổi sau restart/rescheduling. Firewall theo IP tĩnh khó bảo trì và có thể cấp nhầm quyền khi IP tái sử dụng. Dùng workload identity/policy selectors được quản lý, ServiceAccounts, mTLS identity và release provenance khi hệ thống hỗ trợ.

### 14.3. Network exposure không đồng nghĩa application authorization

Ngay cả khi chỉ API kết nối được DB port 5432, nếu DB không yêu cầu tài khoản mạnh hoặc ứng dụng có quyền database quá rộng, compromise API vẫn gây mất dữ liệu. **NetworkPolicy giảm đường lateral movement, không thay least-privilege DB credentials, TLS, secrets rotation và truy vấn an toàn.**

## 15. Egress: đường thoát dữ liệu từ container bị chiếm

### 15.1. Bridge/NAT thường cho phép outbound trong cấu hình thông dụng

Một container có thể không publish port nào nhưng vẫn có network egress thông qua host NAT/routing; attacker có thể gọi external C2/HTTP endpoint hoặc truy xuất internal metadata/secret systems nếu policy cho phép.

### 15.2. Threat model egress

~~~text
Compromised app container
       |
       +--> external HTTPS endpoint: data exfiltration
       +--> registry/package manager: tải payload hoặc image giả
       +--> internal database: lateral movement
       +--> cloud metadata endpoint: credential theft (tùy cloud/policy)
       +--> DNS: domain resolution hoặc DNS-based exfil
~~~

### 15.3. Kiểm soát gợi ý

1. Egress allowlist theo **đúng services/ports** cần thiết.
2. Qua approved proxy/gateway khi cần kiểm soát domain/TLS/HTTP.
3. Host/cloud metadata protection (ví dụ giới hạn metadata identity theo workload và cloud mode).
4. DNS controls có chính sách và giám sát.
5. Secret injection với quyền tối thiểu, không lưu credential dài hạn trong image.
6. Runtime alerts đối với destinations/ports bất thường.
7. Không cho Pod/service account ngoài scope sửa NetworkPolicies hoặc route.

**Cảnh báo:** IP-based policies không nhất thiết enforce FQDN trong standard Kubernetes NetworkPolicy; DNS record có thể đổi và CDN có nhiều IP. Nếu cần FQDN-aware egress policy, dùng CNI/proxy hỗ trợ cụ thể và kiểm chứng khi DNS thay đổi.

## 16. Mã hóa: VXLAN, IPsec, WireGuard và TLS không giống nhau

| Cơ chế | Bảo vệ thường mong đợi | Không tự bảo vệ |
|---|---|---|
| VXLAN encapsulation | Kết nối layer-2 overlay trên layer-3 underlay | Bí mật dữ liệu, xác thực ứng dụng |
| Docker encrypted overlay | Có thể bảo vệ overlay data plane theo IPsec trên môi trường hỗ trợ | Traffic nằm ngoài overlay, endpoint compromise |
| CNI WireGuard/IPsec mode | Node/pod dataplane encryption tùy plugin/config | Client/service identity/application auth |
| TLS/mTLS service-to-service | Bảo mật truyền tải và xác thực peers nếu cấu hình đúng | Malicious/compromised endpoint, CVE ở app |
| Kubernetes NetworkPolicy | Giới hạn reachability theo Pod/port/peer | Encryption và user-level authorization |
| Host firewall | Lọc theo address/port/state/routing | Trust image, secret protection và code vulnerabilities |

**Không bật encryption chỉ dựa vào tên giao diện “overlay”.** Kiểm tra cấu hình thật, đường traffic, key management, certificate verification, hiệu năng và test packet observation theo quyền được cấp. Nếu có transport encryption nhưng attacker làm chủ endpoint thì dữ liệu vẫn có thể bị đọc tại endpoint.

### 16.1. Overlay encrypted là một lựa chọn vận hành

Trong Docker Swarm lab có thể tạo:

~~~bash
# Chỉ trên Swarm sandbox đã chuẩn bị; không chạy trên production.
docker network create --driver overlay --attachable --opt encrypted lab-overlay-secure
~~~

Điều kiện: Swarm đã init/join đúng, underlay ports cho phép trong **node trust zone**, daemon/OS hỗ trợ tính năng và người học có quyền tạo network. Nếu môi trường không có Swarm hoặc chính sách hạn chế, chỉ phân tích cấu hình trên giấy thay vì init cluster.

### 16.2. Mã hóa nội bộ có thể đi kèm mTLS

Một overlay/tunnel có thể mã hóa giữa nodes nhưng không nhất thiết định danh app A đang kết nối app B. Với zero-trust service-to-service, mTLS/certificate identity và app authorization giúp giới hạn trust ở tầng service. Phải tránh lỗi “mọi workload có thể gửi tới DB chỉ vì cùng overlay”.

## 17. Kernel/network privileges và giảm năng lực lạm dụng mạng

### 17.1. `CAP_NET_ADMIN` và `CAP_NET_RAW`

Một container với `CAP_NET_ADMIN` có thể thực hiện các thao tác quản lý network trong namespace phù hợp (ví dụ interfaces/routes/firewall theo quyền kernel cho phép). `CAP_NET_RAW` có thể cho phép sử dụng raw/packet sockets, cần được đánh giá kỹ cho các workloads không có nhu cầu. Không mặc định cấp capability chỉ để công cụ `ping`/`tcpdump` chạy được.

### 17.2. Ví dụ cấu hình Docker hạn chế quyền

~~~bash
# Chạy trong lab, image phải do tổ chức cho phép và đã kiểm tra.
# Network bridge được tạo trước; không cần đặc quyền quản lý network cho app.
docker run --rm --network lab-app-net \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only \
  busybox:1.36.1 sh -c 'id; cat /proc/net/dev'
~~~

Lệnh có thể thất bại nếu image/application cần ghi vào filesystem hoặc capability nhất định. Đây là **minh họa giảm đặc quyền**, không bảo đảm mọi app chạy chỉ với các tùy chọn này.

### 17.3. Rootless và user namespace

Rootless Docker/Podman có thể dùng user-space networking như `slirp4netns`/`pasta` hoặc cơ chế tương đương; đường traffic, port publishing, host exposure và performance có thể khác Linux rootful bridge. Rootless **giảm quyền của daemon/process**, nhưng không tự loại bỏ mọi egress, secret leak hoặc nguy cơ mở cổng. Khi dùng rootless, thử lại từng assumption, không copy nguyên firewall/topology notes của rootful Docker.

### 17.4. `--privileged` để sửa lỗi mạng là anti-pattern

Nếu một ứng dụng báo thiếu quyền bind hoặc truy cập network, không cấp `--privileged` hay `CAP_NET_ADMIN` toàn bộ để “chạy được” trước khi xác định:

- Process đang bind port nào, interface nào?
- Có cần `hostNetwork` hay chỉ cần một port publish cụ thể?
- Có yêu cầu raw socket thực hay đang debug sai?
- Có thể dùng sidecar/gateway/proxy được duyệt thay vì cấp đặc quyền?
- Kubernetes Pod Security/SELinux/AppArmor/seccomp đang chặn thao tác nào?

## 18. Quan sát network đúng nơi và không gây tổn hại

### 18.1. Bằng chứng từ Docker

~~~bash
# Read-only trong Docker lab.
docker network ls
docker network inspect lab-app-net
docker ps --format 'table {{.Names}}\t{{.Networks}}\t{{.Ports}}'
docker port lab-web
docker inspect -f '{{.HostConfig.NetworkMode}}' lab-web
~~~

`docker port` cho thấy published port mappings, không phải tất cả listeners trong container. `docker network inspect` mô tả membership/config, không chứng minh egress được chặn hay TLS được bật.

### 18.2. Bằng chứng từ host

~~~bash
# Chỉ đọc; lệnh phụ thuộc Linux tool availability.
ss -lntu
ip address show
ip route show
~~~

`ss` trên host quan sát host network namespace; không chắc liệt kê mọi sockets trong container namespaces riêng. Để kiểm tra listener trong container cần tool/debug tương ứng và được cấp quyền; tránh tăng capabilities trên production chỉ để debug.

### 18.3. Bằng chứng từ Kubernetes

~~~bash
# Scope vào namespace mà người học có quyền; không apply policy production.
kubectl -n demo get pods -o wide
kubectl -n demo get services
kubectl -n demo get networkpolicies
kubectl -n demo describe networkpolicy default-deny-all
~~~

Những lệnh này cho biết resources/policy objects, nhưng **không tự chứng minh dataplane enforcement**. Cần kết hợp connection tests/flow logs/CNI observability để xác minh.

### 18.4. Packet capture an toàn

Packet capture trên host/overlay có thể nhìn thấy thông tin ứng dụng nhạy cảm nếu chưa mã hóa. Nó thường cần quyền cao, có thể ảnh hưởng hiệu năng và data privacy. Trong lab, dùng capture sandbox trên traffic giả, chỉ giữ headers/metadata cần thiết; **không chạy `tcpdump -i any` trên host production để học thử**.

### 18.5. Các câu hỏi phải trả lời trong một network audit

- Container/Pod dùng network namespace nào?
- Host listen/publish những cổng nào (IPv4/IPv6)?
- Services nào được phép gọi backend DB?
- Ingress đến từ gateway hay node/host trực tiếp?
- Egress tới Internet/metadata/other namespaces có bị giới hạn không?
- Underlay VXLAN/Swarm ports có bị mở ra Internet không?
- Overlay data plane có mã hóa hay không?
- NetworkPolicy có được CNI thực thi không?
- Workload cần `hostNetwork`/`hostPort` vì lý do đã đo/duyệt gì?
- Log/flow metadata có đủ để điều tra lateral movement không?

## 19. Kiến trúc tham khảo: tách frontend, API và database

### 19.1. Mục tiêu bảo mật

Một ứng dụng ba lớp có:

- Gateway là entry point duy nhất cho HTTP/HTTPS được phép.
- API nhận traffic chỉ từ gateway và gọi database bằng thông tin xác thực riêng.
- Database không có host-published port hoặc cloud public IP.
- Các image được pin theo digest, scan/SBOM/signature theo release pipeline.
- CI/network/security owners có quyền cần thiết nhưng **không mặc định** kiểm soát Docker daemon hoặc cluster toàn bộ.

~~~mermaid
flowchart LR
    U["Allowed clients"] --> G["Gateway"]
    G -->|"TCP 8080 / TLS hoặc mTLS"| A["orders-api"]
    A -->|"TCP 5432 + DB auth/TLS"| D["orders-db"]
    X["Unrelated container"] -. "DENY by topology/policy" .-> D
    A -->|"restricted DNS/approved APIs"| E["Egress gateway/DNS"]
~~~

### 19.2. Compose minh họa về network attachment

~~~yaml
# TÀI LIỆU THIẾT KẾ, không phải stack deploy production.
# Các image digest placeholder và gateway config phải được thay bằng artifacts thật.
services:
  gateway:
    image: registry.example.invalid/team/gateway@sha256:REPLACE_GATEWAY_DIGEST
    ports:
      - "127.0.0.1:18080:8080"  # lab localhost; production dùng LB/ingress được duyệt
    networks:
      - edge
      - app

  orders-api:
    image: registry.example.invalid/team/orders-api@sha256:REPLACE_API_DIGEST
    networks:
      - app
      - backend
    # Không publish 8080 trực tiếp ra host.

  orders-db:
    image: registry.example.invalid/team/orders-db@sha256:REPLACE_DB_DIGEST
    networks:
      - backend
    # Không publish 5432 ra host.

networks:
  edge:
    driver: bridge
  app:
    driver: bridge
  backend:
    driver: bridge
    internal: true
~~~

**Giới hạn ví dụ:** Compose này mô tả **topology** chứ không có cấu hình thực thi gateway, credentials, DB volumes, readiness/health checks, TLS certs hay production secret store. Không giả định mặc nhiên gateway forward đúng API; phải cấu hình route và bảo vệ ingress. Với `backend.internal: true`, API vẫn cần app/edge networks để nhận request và làm egress theo chính sách. Internal network không tự chặn API truy cập nơi khác qua interface khác.

### 19.3. Các điều kiện bổ sung

| Lớp | Kiểm soát cần có |
|---|---|
| Gateway | TLS, authentication, rate limits, request validation, access logs |
| API | Non-root, read-only filesystem khi phù hợp, drop capabilities, secrets ngoài image |
| DB | Không publish public port, user privileges tối thiểu, TLS/password policy, network restricted |
| Runtime | Signature/provenance verification, digest pinning, CVE triage, seccomp/AppArmor/SELinux |
| Network | No unnecessary host mode, explicit ports, egress policy, host firewall và IPv6 review |
| Operations | Audit được network membership changes, publish port changes, runtime anomalies |

### 19.4. Không để Docker socket phá vỡ topology

Một process có quyền điều khiển Docker daemon trên host có thể tạo container mới, attach vào mạng backend, bind mounts hoặc thay cấu hình networks. Vì vậy **đường điều khiển Docker daemon/API** phải giới hạn nghiêm ngặt và không được đưa `/var/run/docker.sock` vào workload không tin cậy chỉ để lấy service discovery.

## 20. Khi nào chọn bridge, host hoặc overlay?

### 20.1. Ma trận quyết định

| Tình huống | Lựa chọn thường hợp lý | Phương án bảo vệ |
|---|---|---|
| Một host Docker, vài services nội bộ | User-defined bridges theo trust zone | Chỉ publish gateway, không publish DB, network membership review |
| Một ứng dụng cần gọi dịch vụ khác trên cùng host | Bridge và host-published port **nếu thật sự cần** | Bind loopback/approved interface + firewall + authentication |
| Node agent cần truy cập native host networking | Host mode theo yêu cầu cụ thể | PSS/approval, cap drop, non-root, host firewall, audit |
| Nhiều nodes trong Docker Swarm | Overlay networks theo service trust zone | Underlay ACL, encrypted overlay nếu phù hợp, mTLS và port publish review |
| Kubernetes cluster | CNI networking theo platform, NetworkPolicy và admission | Không chọn Docker Swarm overlay driver thay CNI |
| Môi trường đa tenant/trust zones | Tách namespace/project/network và IAM, có thể tách clusters/hosts | Microsegmentation và policy enforcement thực sự, không chỉ bridge name |
| Traffic nhạy cảm giữa nodes | Overlay/routed CNI + encryption được verify | TLS/mTLS cho services, CNI/underlay encryption khi cần |
| Ứng dụng performance-critical | Benchmark trên network options hỗ trợ | Đo trước khi chọn host mode, giám sát security tradeoffs |

### 20.2. Chọn bridge không đủ khi attacker cùng trust domain

Nếu một container khác cùng network bị compromise, nó có thể gửi traffic trực tiếp đến DB không publish host port. Cần database authentication và tách workloads không liên quan; trong Kubernetes cần pod-level NetworkPolicy.

### 20.3. Chọn overlay không giải quyết mối đe dọa node compromise

Nếu attacker có quyền admin trên node/daemon hoặc Swarm manager, họ có thể can thiệp workloads/network membership và quan sát traffic trước/sau mã hóa. Overlay encryption giúp data-in-transit giữa nodes trong phạm vi triển khai nhưng không thay node hardening, mTLS/app authorization và khả năng phát hiện compromise.

### 20.4. Chọn host mode chỉ khi rủi ro được phê duyệt

Một workload cần chạy `hostNetwork` để có thể sử dụng multicast/low-level protocols hoặc host networking performance không nên được cấp `privileged` chỉ vì host mode. Cần làm rõ yêu cầu ứng dụng, listener bindings, expected ports, capability budget, PSS exception, host firewall và kế hoạch rollback.

## 21. Tình huống 1: bridge container bị lộ cổng database

**Giả lập:** Một người chạy PostgreSQL container trên user-defined bridge và publish:

~~~text
Container: orders-db, namespace riêng, 172.20.0.3:5432
Host published: 0.0.0.0:5432 -> 172.20.0.3:5432
Cloud firewall: TCP/5432 allowed from an overly broad CIDR
App owner nghĩ: "database chỉ nằm trong bridge, nên an toàn"
~~~

### 21.1. Điều tra

1. `docker port orders-db` cho thấy host binding 0.0.0.0.
2. Docker daemon và cloud firewall cho phép đường từ Internet tới host.
3. PostgreSQL listener/database auth có mở cho nguồn đó không?
4. Có IPv6 binding/forwarding path khác không?
5. Có proxy/load balancer hoặc host firewall rules nào làm thay path?

### 21.2. Giảm rủi ro

- Thu hẹp hoặc bỏ `ports`/`--publish` của DB; **không chỉ đổi `EXPOSE`**.
- Chỉ cho API và approved admin path đến DB; dùng backend-only network hoặc policy.
- Kiểm tra credential/auth/TLS và rotate nếu có dấu hiệu truy cập trái phép.
- Ghi change, test allowed API→DB và denied external client→DB.
- Reconcile image/runtime state sau redeploy, không quên compose/service configs tạo lại port.

**Bài học:** Network namespace bridge không ngăn một published port được đưa lên host interface.

## 22. Tình huống 2: host mode vượt qua giả định network segmentation

**Giả lập:** Một monitoring agent được cấu hình `--network host`, trong khi team cho rằng nó sẽ bị cô lập bằng bridge network `monitoring`. Agent có listener debug bind `0.0.0.0:6060`.

### 22.1. Vấn đề

- Agent không có địa chỉ bridge riêng cho service port.
- Debug listener có thể xuất hiện trực tiếp trên node interfaces.
- Host port 6060 có thể bị scan từ bên ngoài nếu network/firewall cho phép.
- Agent có thể kết nối host-local sockets/services qua `127.0.0.1` mà không được phép từ bridge riêng.
- K8s NetworkPolicy cho Pod thường hoặc Docker bridge ACL không nhất thiết kiểm soát host-mode traffic.

### 22.2. Hành động

1. Xác nhận `HostConfig.NetworkMode` hoặc `spec.hostNetwork`.
2. Liệt kê listeners/host interface binds ở sandbox, đối chiếu `ss -lntu`.
3. Hạn chế debug listener theo interface/loopback hoặc tắt hẳn.
4. Áp host firewall/underlay ACL và app authentication.
5. Giảm Linux capabilities, không chạy privileged nếu không cần.
6. Đánh giá chuyển agent sang network namespace riêng nếu không có nhu cầu thực.

**Bài học:** Host networking là quyết định **chia sẻ network namespace**, không chỉ một shortcut để dễ dùng cổng.

## 23. Tình huống 3: Swarm overlay có data plane không được bảo vệ

**Giả lập:** Swarm có 4 nodes qua mạng cloud/public; UDP/4789 được mở từ mọi nguồn để “overlay chạy được”. Các services dùng chung một overlay; không bật encryption hoặc application mTLS.

### 23.1. Rủi ro

- VXLAN data plane dưới một mạng ngoài trust boundary có thể bị quan sát hoặc làm nhiễu tùy threat model và underlay topology.
- Mở underlay UDP port rộng làm tăng attack surface của node/encapsulation implementation.
- Nhiều services trong cùng overlay tăng potential lateral movement.
- Swarm routing mesh service ports có thể hiện diện trên nhiều nodes, mở rộng ingress.
- Control plane TLS, nếu có, không thay encryption/data authorization giữa workloads.

### 23.2. Mitigation

- Chuyển Swarm node traffic sang private/segmented underlay được kiểm soát; allowlist node CIDRs/peers.
- Bảo vệ TCP/2377, TCP/UDP 7946, UDP/4789 theo roles và địa chỉ thực dùng.
- Tách overlays theo trust zones; không cho mọi service cùng một overlay toàn cục.
- Bật encrypted overlay ở môi trường hỗ trợ sau khi kiểm thử performance/compatibility.
- Dùng mTLS giữa các services cần strong identity.
- Audit `docker service inspect`/network membership/port publishing và bảo vệ manager/daemon access.

**Bài học:** Overlay là cơ chế kết nối nhiều nodes; underlay ACL và app-layer authentication vẫn phải được thiết kế.

## 24. Tình huống 4: Kubernetes default-deny nhưng API vẫn không gọi được DB

Đội triển khai `default-deny-all` và chỉ tạo policy ingress cho PostgreSQL. Kết quả: API gọi DB vẫn timeout.

**Nguyên nhân khả dĩ:** API bị deny egress bởi default-deny; DB ingress allow **chưa đủ**. Ngoài ra DNS lookup `orders-db` có thể fail do không có DNS egress rule.

### 24.1. Thứ tự kiểm tra

1. Pod labels/namespace có match selectors không?
2. API source egress có allow đích DB TCP/5432 không?
3. DB destination ingress có allow source API không?
4. DNS resolution có hoạt động không? NodeLocal DNS hay CoreDNS?
5. CNI có enforce policies thật không?
6. App DB listener và credentials đúng không?
7. Traffic đi qua Service VIP/NAT có behavior đặc thù CNI không?

### 24.2. Cách sửa đúng

- Tạo egress allow policy từ API tới DB và ingress allow từ API vào DB.
- Cho DNS UDP/TCP 53 theo DNS topology thực của cluster.
- Chạy allowed connection test và denied connection test có kết quả rõ.
- Giữ lại default-deny; không mở `egress: - {}` cho tất cả destinations chỉ để hết timeout.
- Nếu policy engine không enforce, sửa CNI/admission platform thay vì tuyên bố segmentation đã thành công.

## 25. Runbook điều tra sự cố network exposure/lateral movement

### 25.1. Dấu hiệu

- Container đang listen một host/public port chưa được phê duyệt.
- DNS/flow logs có Pod/Container quét nhiều ports ở peer services.
- Unexpected egress từ container tới Internet hoặc cloud metadata endpoint.
- VXLAN/Swarm underlay traffic đến node từ địa chỉ ngoài allowlist.
- Một workload dùng host network mặc dù policy/architecture yêu cầu isolated Pod network.
- NetworkPolicy objects tồn tại nhưng denied traffic vẫn kết nối được.

### 25.2. Kế hoạch ứng phó

1. **Declare scope:** Host, container/Pod, network namespace, OCI image digest, cluster/node/network ID, owner.
2. **Preserve evidence:** Read-only Docker/Kubernetes/network config, ports, flow logs, timestamps, CNI version; không xóa container hoặc flush firewall vội.
3. **Map packet path:** Client → underlay/host/publish/routing/NAT → namespace/Pod IP → listener.
4. **Assess exposure:** IPv4/IPv6, public/private LB, reverse proxies, swarm routing mesh, hostNetwork/hostPort/NodePort.
5. **Assess lateral movement:** Peer networks/Pods/services reachable, authentication/secrets, DB privileges, egress destinations.
6. **Contain carefully:** Chặn ingress/egress hoặc quarantine workload theo incident decision; tránh phá các services thiết yếu hoặc làm mất forensics.
7. **Fix configuration:** Gỡ unnecessary publish, đổi host mode sang bridge/Pod network khi phù hợp, tách bridge/overlay, bổ sung NetworkPolicy và host firewall rules.
8. **Hardening:** Giảm capabilities, rootless/non-root, secrets, mTLS, image verification/vulnerability gate.
9. **Verify:** Allowed + denied connection tests, port bindings/flow logs, runtime imageIDs/policy version.
10. **Postmortem:** Infrastructure-as-code drift, ai đã tạo network, tại sao policy/test không bắt, alert gap và owner/deadline.

### 25.3. Mẫu evidence record

~~~text
incident_id:     <internal-ID>
timestamp:       <RFC3339 with timezone>
host/node:       <host or node ID>
runtime:         Docker / containerd / CRI-O
network_mode:    bridge / host / overlay / CNI-specific
network_names:   <Docker networks / Kubernetes namespace>
image_digest:    sha256:<actual-image-manifest-or-index>
container_or_pod: <stable workload reference>
listener:        <TCP/UDP local and advertised ports>
publish_path:    <hostIP:port, LB, NodePort, ingress, mesh>
underlay_path:   <VXLAN/cross-node path if any>
policy_version:  <host firewall/CNI/admission revision>
observed_flow:   <source/destination/action, sanitized>
scope:           <reachable victims and external endpoints>
containment:     <action, owner, approval>
verification:    <allow/deny tests and time>
~~~

Không lưu bearer tokens, DB passwords, packet payload có dữ liệu nhạy cảm hoặc private keys vào report. Ghi **điều chưa biết** là `UNKNOWN`, không tự kết luận từ topology diagram.

## 26. Thiết kế chuẩn cấu hình và quyền quản trị mạng

### 26.1. Những điều nên coi là security change

- Thêm `--network host` hoặc `hostNetwork: true`.
- Thêm `--publish` hoặc mở `hostPort`/`NodePort`/LoadBalancer.
- Chuyển bind loopback sang `0.0.0.0`/`::`.
- Gắn một workload vào backend bridge/overlay hoặc Kubernetes namespace trust zone khác.
- Thêm static route, bật IP forwarding hoặc đổi gateway.
- Mở VXLAN/gossip/control plane ports giữa nodes.
- Tắt overlay encryption hoặc NetworkPolicy enforcement.
- Thêm Linux network capabilities, `privileged`, Docker socket mount.
- Đổi CNI dataplane mode giữa VXLAN/native/eBPF hoặc host firewall backend.

### 26.2. Kiểm soát IaC và admission

Sử dụng review, policy-as-code và kiểm thử sandbox để bắt các thay đổi trên:

~~~yaml
# Mẫu policy INTENT để rà soát, không phải Kubernetes/CNI API thật.
workloadNetworkRequirements:
  defaultMode: isolated-pod-or-bridge
  allowHostNetwork:
    onlyFor:
      - approved-node-agents
    requireSecurityReview: true
  forbidUnexpectedPublishedPorts: true
  requireDeclaredIngressPath: true
  requireDeclaredEgressDestinations: true
  preferDefaultDenyNetworkPolicy: true
  prohibitPrivilegedNetworkDebugInProduction: true
  verifyIPv4AndIPv6: true
  requireEncryptionForSensitiveCrossNodeTraffic: true
  auditNetworkAttachmentChanges: true
~~~

Nếu policy engine không hỗ trợ một trường (ví dụ “forbid all host network” tùy admission controller), phải chuyển thành rules thực thi được và test; **một file YAML intent không tự tạo bảo mật**.

### 26.3. Kiểm soát người có quyền thay network

| Hệ thống | Quyền cần bảo vệ |
|---|---|
| Docker Engine | Access Docker daemon/socket, `docker network create/connect`, `docker run -p` |
| Swarm | Manager/API permissions, create service/network, publish ports, attachable overlay |
| Kubernetes | Create/update Pods/Deployments, `hostNetwork/hostPort`, Services NodePort/LB, NetworkPolicy edits |
| CNI | Operator/CRD/global policies, node agent access, host firewall and routing |
| Cloud | Security groups, load balancers, VPC routing/firewall/metadata policies |
| Host | Root/network capabilities, nftables/iptables, kernel sysctls |

Người có quyền quản trị các lớp bên dưới có thể vô hiệu nhiều network controls, vì vậy RBAC, credential TTL, GitOps approval, logging và tách nhiệm vụ quan trọng không kém topology.

## 27. Bài thực hành có hướng dẫn và tiêu chí kiểm chứng

> **Quy định an toàn chung:** Chỉ dùng **host Docker/Swarm/Kubernetes sandbox** hoặc tabletop; cần có quyền sử dụng runtime theo chính sách. Lệnh `docker run` dưới đây cần image được tổ chức chấp thuận (có thể tải sẵn); trong production phải pin images theo digest được xác minh. Không thực thi lệnh xóa container, network hay firewall trên host dùng chung. Các tên `lab-sec-*` dùng để phân biệt lab artifacts; nếu tên đã bị sử dụng trên hệ khác, **không được xóa đối tượng đó**. Không mở cổng database ra Internet để “test” và không capture dữ liệu nhạy cảm.

### Lab A — Phân loại bridge, host và overlay từ yêu cầu

Ba workload:

~~~text
W1: orders-api và orders-db trên một Docker host; DB chỉ cần API gọi.
W2: network telemetry agent cần đọc traffic host; ứng dụng đã được review.
W3: frontend/backend services trên ba Docker Swarm nodes.
~~~

**Nhiệm vụ:**

1. Chọn network mode cho từng workload và biện minh bằng ranh giới namespace.
2. Chỉ ra nơi có nguy cơ publish port ngoài dự kiến.
3. Nêu kiểm soát egress/lateral movement tương ứng.
4. Với W2, xác định vì sao `host` mode không tự đòi `--privileged`.
5. Với W3, phân biệt VXLAN và encryption.

**Đáp án định hướng:** W1 nên dùng user-defined bridges, backend không publish, DB auth/TLS; W2 có thể cần host mode **nếu** thật sự cần host namespace, nhưng giới hạn capabilities, listener ports và host firewall; W3 dùng Swarm overlay theo trust zones, bảo vệ underlay ports và cân nhắc encrypted overlay + mTLS. Không kết luận W3 được mã hóa chỉ vì dùng VXLAN.

### Lab B — Tạo bridge và chứng minh network membership

Trên Docker lab riêng, tạo hai bridge networks và các containers dành riêng cho lab:

~~~bash
# Precondition: các tên lab-sec-* chưa tồn tại, port host 18080 chưa bị dùng.
docker network create --driver bridge lab-sec-front
docker network create --driver bridge --internal lab-sec-back

# Dịch vụ web mẫu ở frontend, publish vào host loopback.
docker run -d --rm --name lab-sec-web \
  --network lab-sec-front \
  -p 127.0.0.1:18080:80 \
  nginx:alpine

# Client ở frontend.
docker run -d --rm --name lab-sec-client \
  --network lab-sec-front \
  busybox:1.36.1 sleep 1800

# Service backend mẫu chạy HTTP/80 (KHÔNG phải PostgreSQL).
docker run -d --rm --name lab-sec-backend \
  --network lab-sec-back \
  nginx:alpine

# Chỉ web được gắn thêm backend network.
docker network connect lab-sec-back lab-sec-web
~~~

**Quan sát topology:**

~~~bash
docker network inspect lab-sec-front
docker network inspect lab-sec-back
docker ps --filter name=lab-sec --format 'table {{.Names}}\t{{.Networks}}\t{{.Ports}}'
docker port lab-sec-web
~~~

**Kiểm tra giao tiếp:**

~~~bash
# Client và web ở cùng network frontend -> HTTP dự kiến thành công.
docker exec lab-sec-client wget -T 3 -qO- http://lab-sec-web/

# Client không tham gia backend -> tên backend không được giải qua DNS của frontend,
# và không có network path được cấp qua topology lab. Dự kiến thất bại.
docker exec lab-sec-client wget -T 3 -qO- http://lab-sec-backend/

# Web có tham gia backend -> dự kiến thành công.
docker exec lab-sec-web wget -T 3 -qO- http://lab-sec-backend/

# Chỉ web frontend được publish ra host loopback.
curl --max-time 3 -I http://127.0.0.1:18080/
~~~

**Tiêu chí PASS:** Client→web được phép; client→backend không truy cập được theo DNS/topology; web→backend được phép; backend **không có `docker port` published mapping**. Nếu test fail vì image thiếu `wget`, DNS hoặc container chưa sẵn sàng, ghi nguyên nhân thay vì coi là policy thất bại. Một kết nối denied chỉ chứng minh topology hiện tại, không bảo đảm chống một Docker daemon admin.

**Dọn dẹp đúng tên lab, chỉ khi xác nhận do bạn tạo:**

~~~bash
docker stop lab-sec-web lab-sec-client lab-sec-backend
docker network rm lab-sec-front lab-sec-back
~~~

Không chạy cleanup này trên tên trùng với workload của người khác hoặc trong production.

### Lab C — Phân biệt bind loopback host và bind trong container

Cho ba trạng thái:

~~~text
A: Container app bind 0.0.0.0:8080, Docker publishes 127.0.0.1:18080:8080.
B: Container app bind 127.0.0.1:8080, Docker publishes 0.0.0.0:18080:8080.
C: Container app bind 0.0.0.0:8080, Docker publishes 0.0.0.0:18080:8080.
~~~

**Câu hỏi:**

1. Trường hợp nào dự kiến chỉ có **host-local ingress** trong cấu hình Linux Docker hỗ trợ, không tính proxy/tunnels?
2. Trường hợp nào có thể là app không nhận traffic qua published port vì listener chỉ bind container loopback?
3. Trường hợp nào mở host interface cho mạng ngoài nếu firewall cho phép?
4. Với IPv6 và reverse proxy, còn điều gì phải kiểm tra?

**Đáp án định hướng:** A yêu cầu host bind loopback; B có thể không tới listener vì Docker forward tới container IP, không tới `lo` bên trong; C có nguy cơ công khai. Kiểm tra Docker version, IPv4/IPv6 và các path gián tiếp. Không kết luận “có `-p`” là app luôn đáp ứng nếu không có listener đúng.

### Lab D — Docker `EXPOSE` và runtime `--publish`

Cho:

~~~dockerfile
FROM nginx:alpine
EXPOSE 80
~~~

**Yêu cầu:**

- Giải thích vì sao chỉ `EXPOSE 80` không làm host listen cổng 80 cho image mới.
- Trong lab B, đọc `docker port lab-sec-web` để xem published host port.
- Nếu container có nhiều listening ports, cái nào tự hiện lên host khi không được publish?
- So sánh Compose `expose` và `ports` theo tài liệu phiên bản đang dùng.

**Đáp án:** `EXPOSE` là metadata/intent; `--publish`/Compose `ports` tạo host mapping theo network mode. Các service peers cùng bridge có thể truy cập container listener mà **không cần `-p`**; đây là lý do cần segmentation nội bộ.

### Lab E — Network namespace: host khác bridge ra sao?

Trên một **Linux Docker lab**, so sánh namespace của host và hai container không tạo listener:

~~~bash
# Lệnh đọc inode namespace trên host.
readlink /proc/self/ns/net

# Container bridge có network namespace riêng.
docker run --rm --network bridge busybox:1.36.1 \
  readlink /proc/self/ns/net

# Container dùng chung network namespace host theo Docker Engine Linux.
docker run --rm --network host busybox:1.36.1 \
  readlink /proc/self/ns/net
~~~

**Yêu cầu:**

1. Ghi các inode/netns IDs và giải thích sự khác biệt kỳ vọng.
2. Nêu vì sao host mode có port collision.
3. Nếu là Docker Desktop/rootless, kết quả quan sát có thể khác như thế nào?
4. Vì sao network namespace host không tự cấp mọi Linux capabilities?

**Đáp án định hướng:** Trong Linux Docker Engine rootful điển hình, host-mode process chia sẻ network namespace host, bridge container có namespace khác. Namespace identity không đồng nghĩa UID/capability identity. Nếu nền tảng dùng VM/rootless network, giải thích khác biệt và kiểm tra docs; không ép phải ra cùng inode host Desktop.

### Lab F — Threat model IPv4/IPv6 và đường ingress

Một deployment có:

~~~text
Docker published port: 0.0.0.0:8443 -> container:443
Host eth0: private IPv4, public IPv6
Cloud firewall IPv4: restrict to office CIDR
Cloud firewall IPv6: no explicit restriction
Reverse proxy: terminates TLS and forwards HTTP to app
~~~

**Nhiệm vụ:** Vẽ client path cho cả IPv4/IPv6, xác định potential exposure, đặt bốn câu hỏi kiểm chứng về listener/proxy/Docker firewall và đưa ra hành động.

**Đáp án định hướng:** Không dựa IPv4 firewall để kết luận IPv6 bị chặn. Kiểm tra Docker binding `[::]`, IPv6 routing, host/cloud firewall v6 và proxy upstream. Chỉ mở interfaces/protocols cần thiết, bảo đảm TLS/backend trust và policy logs.

### Lab G — Docker Swarm overlay: thiết kế node ACL

Cho Swarm lab có 3 nodes:

~~~text
manager-a: 10.20.0.10
worker-b : 10.20.0.11
worker-c : 10.20.0.12
underlay: private VPC subnet 10.20.0.0/24
workload: API on worker-b, DB on worker-c
~~~

**Yêu cầu:**

1. Liệt kê Docker Swarm control/data ports mặc định cần đánh giá (TCP 2377, TCP/UDP 7946, UDP 4789).
2. Đề xuất allowlist giữa nodes thay vì Internet-wide ingress.
3. Giải thích routing mesh có thể mở API published port trên những nodes nào.
4. Giải thích ý nghĩa và giới hạn `--opt encrypted`.
5. Nêu rủi ro attachable overlay và Docker daemon compromise.

**Gợi ý:** Điều chỉnh firewall theo node role/topology thật, kiểm tra data-path port tùy chỉnh và private underlay. Overlay encryption là tính năng theo môi trường và không thay DB auth/mTLS. **Không chạy `docker swarm init` trên production** để thử.

### Lab H — Docker Swarm network inspect (chỉ lab chuẩn bị sẵn)

Nếu người hướng dẫn đã cung cấp Swarm sandbox:

~~~bash
# Chỉ chạy khi đã ở Swarm sandbox được cấp quyền.
docker network ls
docker network inspect <swarm-overlay-network-name>
docker service ls
docker service inspect <service-name>
~~~

**Nhiệm vụ:** Tìm network driver, member services/containers, published ports và mode ingress/host. Nếu chưa có Swarm sandbox, phân tích metadata mô phỏng và ghi `NOT_EXECUTED_NO_SWARM`.

**Kết quả mong đợi:** Báo cáo service port publishing và overlay membership; không lẫn `mode=host` **của service publish** với `--network host` network driver/container mode.

### Lab I — Viết default-deny Kubernetes trong namespace sandbox

Người hướng dẫn đã tạo namespace `demo` và kiểm tra khả năng CNI enforcement. Dùng policy ở Mục 11.3.

**Yêu cầu:**

1. Xác định Pods nào bị `podSelector: {}` chọn.
2. Vì sao một default-deny ingress không đồng nghĩa default-deny egress?
3. Nếu trước đó Pod truy cập DNS/DB, điều gì có thể bị gián đoạn sau khi áp `default-deny-all`?
4. Tại sao cần thử traffic thay vì chỉ kiểm tra API object?

Có thể kiểm tra manifest trên lab:

~~~bash
# File được tạo từ mẫu đã kiểm tra, trên namespace sandbox của bạn.
kubectl apply --dry-run=client -f ./default-deny-all.yaml
kubectl -n demo get networkpolicy
~~~

**Chỉ người có quyền quản lý sandbox mới apply thật**; client dry-run chỉ kiểm tra syntax/định dạng ở mức được hỗ trợ, **không chứng minh policy được enforce**. Khi apply vào sandbox thật, ghi trước/sau allowed/denied connections cùng CNI/version.

### Lab J — Allow API→DB dưới default-deny

Cho namespace `demo` với labels:

~~~text
Pod orders-api: app=orders-api
Pod orders-db : app=orders-db
orders-db listens TCP 5432.
default-deny-all selects every Pod in demo.
~~~

**Nhiệm vụ:**

1. Dùng policy Mục 11.4 và 11.5 để cho phép API egress tới DB và DB ingress từ API.
2. Cho biết vì sao chỉ một policy ingress chưa đủ.
3. Nêu thêm DNS egress cần cho service name resolution.
4. Thiết kế negative test từ `unrelated-client` tới DB.
5. Điều tra nếu API vẫn timeout: CNI, endpoints, database auth, DNS, Service VIP/NAT.

**Đáp án:** Kết nối cần hai chiều policy cho phép (source egress, destination ingress) theo model. Các policy cộng dồn; DB còn cần auth và TLS. Negative test phải được phép chạy trên sandbox, không tự cố brute-force DB.

### Lab K — NamespaceSelector và PodSelector: AND so với OR

Hai snippets:

~~~yaml
# A: namespace AND pod label trong cùng một network peer item.
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: frontend
    podSelector:
      matchLabels:
        role: gateway
~~~

~~~yaml
# B: namespaceSelector và podSelector ở hai peer items => OR.
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: frontend
  - podSelector:
      matchLabels:
        role: gateway
~~~

**Câu hỏi:** A và B cho phép đối tượng nào? Với B, `podSelector` không kèm `namespaceSelector` chọn Pod ở namespace nào? Rủi ro nếu namespace label dùng để authorize nhưng người dùng được tùy ý sửa nó?

**Đáp án:** A chỉ cho Pods `role=gateway` trong namespace `frontend`; B cho **mọi Pods từ namespace frontend** hoặc **Pod role=gateway ở namespace hiện tại** (nơi NetworkPolicy tồn tại). B có thể rộng hơn đáng kể. Quản trị labels/RBAC và review YAML indentation trước khi apply.

### Lab L — DNS và NodeLocal DNSCache

Sau khi áp egress default-deny, client dùng `nslookup orders-db.demo.svc.cluster.local` bị timeout. Operator thêm policy chỉ cho `kube-system` CoreDNS Pods nhưng vẫn timeout.

**Nhiệm vụ:**

1. Tìm `/etc/resolv.conf` của một test Pod được phép đọc.
2. Xác định nameserver là CoreDNS Service IP, NodeLocal DNSCache IP hay upstream DNS.
3. Đối chiếu CNI enforcement trước/sau Service NAT.
4. Kiểm tra cả UDP và TCP/53 theo khả năng.
5. Không mở egress toàn Internet chỉ để DNS hoạt động.

**Gợi ý:** Một cluster dùng NodeLocal DNSCache trên node-local address có thể không match policy cho CoreDNS Pods. Cần phương án policy/plugin cụ thể và DNS flow logs. Nếu hostname chưa resolve được, trước hết xác định DNS failure **không phải** DB connection denial.

### Lab M — Quét bề mặt tấn công không cần quét mạng trái phép

Người học được cung cấp Docker/Pod/Kubernetes inventory logs và định dạng:

~~~text
Container A: bridge, -p 127.0.0.1:18080:80, service web
Container B: bridge, -p 0.0.0.0:5432:5432, service DB
Container C: host, bind 0.0.0.0:9090, metrics endpoint
Container D: user bridge private, no host port, can access C via host route
Swarm S: API published ingress-mode port 8443, task only on worker-b
K8s P: hostNetwork=true, privileged=false, binds node port 9100
~~~

**Yêu cầu:**

1. Xếp thứ tự kiểm tra exposure theo threat model (không chỉ theo số port).
2. Vẽ external/internal paths có thể tồn tại cho B, C, S và P.
3. Nêu dữ kiện còn thiếu: host firewall, IPv6, cloud ACL, auth, TLS, image digests, node roles.
4. Đề xuất controls giúp giảm bề mặt tấn công mà không gây downtime ngoài kế hoạch.
5. Đề xuất evidence đọc-only để xác minh mà không chạy nmap trên mạng ngoài quyền.

**Gợi ý:** B có DB port 0.0.0.0 host, C và P chia host networking, Swarm S có routing mesh trên nhiều nodes. Cần kiểm tra firewall và ứng dụng trước khi kết luận Internet-reachable; high risk ở chỗ service nhạy cảm lộ không cần thiết.

### Lab N — Tabletop incident lateral movement từ bridge sang DB

**Tình huống giả định:**

~~~text
08:00 orders-api container bị compromise do lỗ hổng ứng dụng.
08:05 Attacker thấy Docker service DNS và orders-db reachable.
08:10 orders-api có DB credentials quá rộng; xuất hiện query bất thường.
08:20 Egress to external HTTPS endpoint tăng mạnh.
08:30 SOC phát cảnh báo, runtime inventory xác nhận image digest A.
09:00 SRE muốn tắt mọi Docker bridge network trên host.
~~~

**Yêu cầu nhóm:**

1. Xác định nguyên nhân/vùng ảnh hưởng và những điều chưa biết.
2. Phân biệt traffic path nội bộ bridge với host-published port; liệu DB có bị lộ ngoài Internet không?
3. Đưa ra containment giảm egress/lateral movement nhưng giữ evidence và availability theo incident commander.
4. Nêu cách rotate DB secret, thu hẹp privilege và vá ứng dụng.
5. Xác định network topology/policy mới, allowed/denied tests, image B và rollout.
6. Vì sao “xóa toàn bộ bridge networks” không phải phản ứng mặc định đúng?
7. Thiết kế SLI: detection lag, exposed port count, denied-flow rate, compromised-digest workloads, egress anomalies.

**Đầu ra:** Timeline, diagram đường packet, danh sách impacted services/credentials, owner/approval log, remediation evidence, runtime imageID verification và postmortem. Không tiết lộ dữ liệu DB hoặc secrets trong report.

### Lab O — Tổng hợp quyết định kiến trúc cho production

Cho hai phương án deploy `payments-api` xử lý dữ liệu nhạy cảm:

~~~text
Option 1: Host networking, app bind 0.0.0.0:8443, no NetworkPolicy.
Option 2: Kubernetes Pod networking, ingress gateway + default-deny policy,
          allow gateway->API, API->DB; mTLS for cross-node service traffic.
~~~

**Nhiệm vụ:** Không chọn theo khẩu hiệu; so sánh isolation, port collisions, underlay encryption, CNI enforcement, latency, operability, credentials, observability và rollback. Nếu Option 1 bắt buộc vì networking requirement, thiết kế host firewall/PSS exception/least privilege/monitoring. Nếu Option 2 được chọn, chứng minh policies được enforce, DNS vẫn hoạt động và hostNetwork workloads không phá boundary.

**Đáp án định hướng:** Option 2 thường đem lại segmentation rõ hơn cho ứng dụng thông thường **khi CNI policy enforce đúng**, nhưng yêu cầu vận hành đầy đủ. Option 1 cần justification và compensating controls mạnh; không tự giả định Host mode “nhanh hơn nên tốt hơn”.

## 28. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Container bridge không thể bị truy cập từ ngoài host.” | Port publishing, routing, proxy và host firewall có thể cho ingress ngoài vào. |
| “Tạo một user-defined bridge là đã có zero-trust.” | Containers cùng bridge thường reach nhau; vẫn cần segmentation/app authentication. |
| “Các container trên default bridge luôn tự bị chặn nói chuyện với nhau.” | Tùy config, chúng có thể kết nối bằng IP và lateral-move. |
| “Container trên bridge khác có thể tự động truy cập DB vì DNS biết tên.” | DNS resolution và actual routing/reachability là hai việc riêng; isolation phụ thuộc daemon/network rules. |
| “`EXPOSE 5432` trong Dockerfile công khai DB.” | `EXPOSE` khai báo metadata, không tự publish host port. |
| “Không có `-p` thì không container nào gọi được service đó.” | Peers cùng network có thể dùng IP/container ports mà không cần host publish. |
| “App bind `0.0.0.0` bên trong bridge nghĩa listen trên mọi host interfaces.” | Nó bind trong **namespace container**; host exposure cần đường publish/routing khác. |
| “App bind `127.0.0.1` trong container chắc chạy qua `-p`.” | Docker forward tới container IP; listener ở container loopback có thể không nhận traffic. |
| “`-p 8080:8080` chỉ mở cho host localhost.” | Không chỉ rõ host IP thường bind mọi interface, theo config IPv4/IPv6. |
| “`127.0.0.1:18080` luôn đảm bảo không ai ngoài máy tới được.” | Proxy/tunnels/firewall và khác biệt phiên bản có thể tạo đường gián tiếp; phải kiểm tra thực tế. |
| “Cloud firewall IPv4 chặn là đủ.” | IPv6 có thể có đường ingress riêng. |
| “`docker port` liệt kê mọi listener của application.” | Chỉ cho published port mappings; không liệt kê toàn bộ sockets trong namespace. |
| “Host mode tạo IP container riêng giống bridge.” | Trên Linux Docker Engine, nó dùng chung host network namespace/IP/port space. |
| “`--network host -p 127.0.0.1:18080:80` tự NAT vào host mode.” | `-p` không hoạt động như bridge ở host mode; listener bind trực tiếp host namespace. |
| “Host mode tự cấp quyền root và `CAP_NET_ADMIN`.” | Host namespace và Linux credentials/capabilities khác nhau; vẫn có rủi ro network dù cap drop. |
| “Host mode lúc nào cũng tốt hơn về hiệu năng.” | Phải benchmark và so chi phí isolation, firewall, port collisions, portability. |
| “Docker Desktop host networking giống hệt bare-metal Linux.” | Có virtualization/feature support và version-specific limits. |
| “`--internal` là firewall hoàn hảo, chặn mọi host access.” | Phạm vi phụ thuộc Docker network mode/backend và host admin, phải test thực tế. |
| “VXLAN nghĩa traffic đã mã hóa.” | VXLAN là encapsulation, không mặc định bảo mật nội dung. |
| “Docker Swarm mTLS control plane tự mã hóa overlay data traffic.” | Control và data planes khác nhau; cần encrypted overlay/app TLS theo yêu cầu. |
| “Overlay network cô lập toàn bộ service ngay cả khi cùng network.” | Membership của cùng overlay vẫn cho nhiều service reach nhau nếu không có chính sách khác. |
| “Docker Swarm overlay có cùng underlay ports với mọi Kubernetes CNI.” | CNI modes/ports khác nhau; không copy ACL Swarm sang Kubernetes. |
| “Chỉ node đang chạy task mới có Swarm published port.” | Routing mesh ingress publishing có thể nhận traffic trên nhiều nodes. |
| “`mode=host` của Swarm service publish giống hệt `--network host`.” | Publish mode và network driver/namespace là hai cấu hình khác nhau. |
| “Bật encrypted overlay thay thế TLS và DB authentication.” | Encryption between nodes không cung cấp ứng dụng mutual auth/authorization. |
| “Kubernetes namespace tạo default-deny network.” | Namespace không tự cô lập network; cần NetworkPolicy được CNI thực thi. |
| “Tạo object NetworkPolicy nghĩa chắc chắn đã chặn traffic.” | Plugin phải hỗ trợ/enforce, cần connectivity tests và flow evidence. |
| “Kubernetes Service ClusterIP chỉ cho một ứng dụng gọi.” | Service là abstraction kết nối, không mặc định là firewall/allowlist. |
| “Một Policy ingress allow đủ nếu source Pod đang bị default-deny egress.” | Cần cả source egress và destination ingress được phép. |
| “Default-deny chỉ ảnh hưởng ứng dụng, không ảnh hưởng DNS.” | DNS egress có thể bị chặn; NodeLocal DNS cần policy phù hợp. |
| “NetworkPolicy có DENY rule ưu tiên hơn tất cả ALLOW.” | Standard NetworkPolicy dùng các allow rules cộng dồn; deny mở rộng tùy CNI riêng. |
| “Hai YAML entries `namespaceSelector` và `podSelector` luôn là AND.” | Cùng một peer item là AND; tách làm hai items thường là OR. |
| “`hostNetwork` Pod luôn bị cùng NetworkPolicy cô lập như Pod thường.” | Enforcement hostNetwork/host endpoint phụ thuộc CNI; cần host policies. |
| “Pod có nhiều containers thì mỗi container có IP riêng.” | Containers cùng Pod thông thường chia sẻ network namespace/IP/loopback/port space. |
| “`hostPort`, `NodePort` và `containerPort` là một.” | Các trường tác động exposure khác nhau; phải vẽ đường packet. |
| “Có deny egress thì container không thể gọi cloud metadata endpoint.” | Phải verify node/cloud metadata path và CNI semantics. |
| “NetworkPolicy đã chọn Pod thì đảm bảo app dùng TLS.” | NetworkPolicy chủ yếu xử lý reachability, không tạo app encryption. |
| “Container non-root sẽ không thể gọi host-local services trong hostNetwork.” | Non-root không tạo namespace cô lập, kết nối vẫn phụ thuộc host listener/policy. |
| “Muốn debug mạng phải cấp `--privileged`.” | Có nhiều công cụ read-only; nâng capability phải có lý do và quyền được duyệt. |
| “Docker `DOCKER-USER` chain luôn tồn tại ở mọi firewall backend.” | Nó đặc thù iptables backend; nftables backend khác. |
| “Mở UDP 4789 từ Internet giúp Swarm overlay ổn định.” | Tăng exposure; chỉ cho trusted underlay node peers. |
| “Quét một host port từ Internet là cách duy nhất xác minh bảo mật.” | Dùng authorized inventory, firewall audit và sandbox connectivity tests; không scan ngoài phạm vi. |
| “Network segmentation thay thế secrets và quyền database.” | Compromise API vẫn có thể tận dụng credentials; cần defense-in-depth. |
| “Tắt toàn bộ bridge/overlay sau incident chắc an toàn.” | Có thể gây outage, mất chứng cứ và không giải quyết root cause/compromised image. |

## 29. Checklist triển khai và kiểm chứng bảo mật network

### 29.1. Kiến trúc và network modes

- [ ] Mỗi service có network mode được ghi rõ; `bridge`/`host`/`overlay`/CNI do yêu cầu kỹ thuật và risk review quyết định.
- [ ] Ứng dụng thông thường không dùng host networking khi user-defined bridge/Pod network đáp ứng nhu cầu.
- [ ] Host-network workloads/agents có danh sách ports, capabilities, owners, change approvals và phương án giám sát.
- [ ] Docker default bridge không chứa nhiều ứng dụng/trust zones không liên quan nếu có phương án phân đoạn tốt hơn.
- [ ] User-defined bridges được tách frontend/backend; database không attach vào network không cần thiết.
- [ ] Swarm overlay networks được chia theo service trust boundaries; attachable được review.
- [ ] Kubernetes CNI mode và dataplane (VXLAN/IPIP/Geneve/native/eBPF/cloud) được xác định từ platform thực, không suy từ sơ đồ.
- [ ] Containers cùng một Pod được coi là chung network trust boundary.
- [ ] Không cấp Docker socket/privileged network controls cho workload không được duyệt.

### 29.2. Cổng và ingress paths

- [ ] Liệt kê mọi published TCP/UDP ports trên Docker, Compose, Swarm và Kubernetes.
- [ ] Kiểm tra `docker port`, container listeners và host `ss`; không chỉ xem Dockerfile `EXPOSE`.
- [ ] Không publish database/admin/debug ports trừ khi có yêu cầu được phê duyệt và bảo vệ.
- [ ] Host bind IP có chủ đích (`127.0.0.1`/interface cụ thể) và được test theo version/platform.
- [ ] IPv4 và IPv6 exposure đều được kiểm chứng.
- [ ] Có sơ đồ proxy/load balancer/ingress/NodePort/hostPort/routing mesh, không chỉ một đường đi mong muốn.
- [ ] Host/cloud firewall filters phù hợp với Docker firewall backend thực tế và các DNAT/forward paths.
- [ ] Không mặc định `-p` hạn chế port khi container dùng host mode.
- [ ] Swarm ingress port publishing được kiểm tra trên các nodes theo mode thực.
- [ ] App/DB vẫn dùng TLS/auth/least privilege kể cả khi cổng không public.

### 29.3. Overlay, underlay và encryption

- [ ] Với Docker Swarm: TCP 2377, TCP/UDP 7946, UDP 4789 được đánh giá và giới hạn vào trusted peers theo role.
- [ ] Không expose VXLAN/data plane hoặc cluster management ports ra Internet không kiểm soát.
- [ ] Underlay ACL/segmentation thực tế được kiểm tra bằng cloud/host network rules.
- [ ] Overlay data encryption được bật **chỉ khi hỗ trợ, có requirement và đã test tương thích/hiệu năng**.
- [ ] Không nhầm encrypted overlay với application mTLS.
- [ ] Kubernetes CNI tunnel ports và encryption được đánh giá theo plugin/mode thực, không dùng mặc định Swarm.
- [ ] Có kế hoạch nếu node/daemon/Swarm manager bị chiếm; overlay không phải boundary tuyệt đối.
- [ ] Registry/image artifact đã được xác minh; network encryption không thay trust vào image.

### 29.4. Kubernetes NetworkPolicy

- [ ] Cluster CNI hỗ trợ và thực thi Kubernetes NetworkPolicy hoặc policy extension được phê duyệt.
- [ ] Namespaces/prod workloads có default-deny strategy được triển khai có kiểm soát.
- [ ] Mỗi allow rule có owner, source, destination, protocol, port và business purpose.
- [ ] Ingress và egress policies được kiểm tra **ở cả source/destination khi đều isolated**.
- [ ] DNS UDP/TCP 53, NodeLocal DNSCache và Service NAT behavior được xác minh theo cluster thực.
- [ ] Rules dùng `namespaceSelector`/`podSelector` được review AND/OR, indentation và label trust.
- [ ] Các rules không mở egress toàn Internet một cách vô tình.
- [ ] HostNetwork/hostPort/NodePort/LoadBalancer exceptions có PSS/admission/security review.
- [ ] Policy được test bằng **allowed và denied connections**, không chỉ `kubectl get`.
- [ ] Label/RBAC để chọn Pod/namespace theo security policies được bảo vệ.
- [ ] NetworkPolicy chỉ là một lớp; TLS/mTLS, auth và runtime protections vẫn tồn tại.

### 29.5. Least privilege và egress

- [ ] Container processes chạy non-root và hạn chế capabilities theo nhu cầu, không dùng `--privileged` để sửa lỗi network.
- [ ] `CAP_NET_ADMIN`/`CAP_NET_RAW` chỉ được cấp khi có use case và risk approval.
- [ ] Network management APIs, Docker daemon, CNI controller và host firewall được hạn chế theo IAM/RBAC.
- [ ] Egress destinations/ports được allowlist; có kiểm soát DNS/proxy khi cần.
- [ ] Cloud metadata identity/endpoint được bảo vệ và không cho app đọc credential ngoài nhiệm vụ.
- [ ] Secrets không nằm trong image, có rotation và scope nhỏ nhất.
- [ ] Có runtime flow logs/alerts cho unusual east-west scans, egress spikes và unexpected listener exposure.
- [ ] Packet capture/debug có quyền và giới hạn privacy/retention; không dùng traffic payload thật khi học.

### 29.6. Testing, vận hành và incident

- [ ] Có bảng inventory service→network mode→ports→source/destination trust zones.
- [ ] Có test plan allowed/denied cho bridge/overlay/NetworkPolicy.
- [ ] Có regression tests cho IPv6, DNS, host networking, published ports và Swarm routing mesh.
- [ ] Có change review khi mở port hoặc đổi CNI/host firewall backend.
- [ ] Network tests chạy trong sandbox/CI, không quét hoặc thay firewall ngoài phạm vi.
- [ ] Có quy trình debug `401/403` ứng dụng khác với network timeout, DNS failure và TCP reset.
- [ ] Mỗi incident lưu image digest, Pod/container ID, listener bind, network path, policy version và evidence.
- [ ] Khi containment, ưu tiên giảm blast radius mà vẫn bảo toàn logs và kế hoạch availability.
- [ ] Remediation không dừng ở thay network policy: vá image/deps, rotate secrets và xác minh runtime imageIDs khi cần.
- [ ] Chủ sở hữu có thể chứng minh không còn exposed ports/workloads ngoài phạm vi hoặc có exception được duyệt.
- [ ] Có postmortem và cập nhật IaC/CI gate để tránh tái tạo cấu hình mạng rủi ro.

## 30. Tổng kết

**Bridge, host và overlay thay đổi cách packet đi qua container, host và nhiều nodes — từ đó thay đổi bề mặt tấn công.** Sự khác biệt quan trọng:

1. **Bridge:** Có network namespace riêng và kết nối cục bộ qua Linux bridge, nhưng host-published port có thể mở dịch vụ ra mạng ngoài; container trên cùng network vẫn có đường east-west và egress tùy policy. Hãy dùng user-defined bridges theo trust zones, giảm publish và bảo vệ daemon.
2. **Host:** Chia sẻ network namespace của host. Đây là lựa chọn phù hợp cho một số agents hoặc networking use cases nhưng làm mất một lớp cô lập và khiến listener trực tiếp chiếm host port space. Không cấp `hostNetwork` và `privileged` theo thói quen.
3. **Overlay:** Kết nối nhiều nodes, có thể dùng VXLAN. Overlay data plane **không mặc nhiên mã hóa**, underlay ports cần được bảo vệ và overlay-wide membership không thay microsegmentation.
4. **Kubernetes CNI:** Không đồng nhất với Docker Swarm overlay. CNI quyết định dataplane thực, còn standard NetworkPolicy chỉ có ý nghĩa khi plugin enforce. Default-deny + precise allow rules + DNS/egress tests cần được kiểm chứng bằng traffic.
5. **Defense in depth:** Network segmentation chỉ giảm khả năng tiếp cận; authentication, TLS/mTLS, secret management, image verification, least-privilege capabilities và runtime monitoring vẫn bắt buộc.
6. **Verification:** Đọc config chưa đủ. Hãy kiểm tra network namespaces, published ports, IPv4/IPv6, CNI policy enforcement, allowed và denied paths, image/runtime identity, audit logs và egress behavior.

Trong **DEVSECOPS_CONTAINER_SECURITY**, câu hỏi cần trả lời không phải chỉ là *“Container đang ở bridge, host hay overlay?”* mà là: **“Từ nguồn nào packet có thể tới process nào, qua host/namespace/encapsulation/firewall nào, dưới quyền của ai, có được mã hóa/xác thực không và chúng ta đã chứng minh các đường không được phép thực sự bị chặn chưa?”**

## Tài liệu tham khảo chính thức

1. [Docker Engine — Networking overview](https://docs.docker.com/engine/network/): network drivers, isolation, published ports và cấu hình mạng container.
2. [Docker — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): default/user-defined bridges, DNS và network options.
3. [Docker — Host network driver](https://docs.docker.com/engine/network/drivers/host/): Linux host networking và `--publish` behavior.
4. [Docker — Overlay network driver](https://docs.docker.com/engine/network/drivers/overlay/): Swarm overlay, inter-node ports, encrypted/attachable options.
5. [Docker — Publishing and exposing ports](https://docs.docker.com/engine/network/port-publishing/): host bind addresses, NAT và IPv4/IPv6 considerations.
6. [Docker — Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): Docker firewall/NAT interaction.
7. [Docker — Docker with iptables](https://docs.docker.com/engine/network/firewall-iptables/): `DOCKER-USER` và iptables backend.
8. [Docker — Docker with nftables](https://docs.docker.com/engine/network/firewall-nftables/): khác biệt nftables firewall backend và chain handling.
9. [Docker — Swarm networking](https://docs.docker.com/engine/swarm/networking/): routing mesh, publish modes, control/data planes.
10. [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/): Compose networks, service discovery và publish ports.
11. [Docker Engine — Rootless mode](https://docs.docker.com/engine/security/rootless/): các giới hạn/quyền khi daemon chạy rootless.
12. [Linux — network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html): network namespaces và kernel network resource isolation.
13. [Linux — veth(4)](https://man7.org/linux/man-pages/man4/veth.4.html): virtual Ethernet pair semantics.
14. [Kubernetes — Cluster Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/): Pod/network model, networking components.
15. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): policy selectors, ingress/egress isolation và CNI enforcement.
16. [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/): ClusterIP/NodePort/LoadBalancer và exposure.
17. [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/): DNS/service discovery và Pod resolv.conf.
18. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): ràng buộc host namespaces, host ports và workload privileges.
19. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): admission enforcement và namespace policy.
20. [Kubernetes — NetworkPolicy API](https://kubernetes.io/docs/reference/kubernetes-api/policy-resources/network-policy-v1/): API fields cần đối chiếu version Kubernetes đang chạy.
21. [CNI — Container Network Interface Specification](https://github.com/containernetworking/cni): interface, plugins và lifecycle của Pod network.
22. [Calico — Networking](https://docs.tigera.io/calico/latest/networking/): routing/encapsulation và policy theo mode.
23. [Cilium — Network Policy](https://docs.cilium.io/en/stable/security/policy/): eBPF/Cilium policy, host/network identity và observability theo version.
24. [Flannel](https://github.com/flannel-io/flannel): Kubernetes pod networking và backend modes.
25. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container host/network/registry runtime risk controls.

> **Giới hạn và cách áp dụng:** Docker Engine/Swarm, Docker Desktop, rootless container runtime, Kubernetes versions, CNI vendors, firewall backends và cloud underlay có nhiều khác biệt. Các ví dụ hostnames/image digests/CIDRs, ports, lab network names và YAML policy trong bài là dữ liệu học tập; không phải topology đang vận hành của người học. Trước khi triển khai, xác minh tài liệu theo phiên bản thực, cấu hình TLS/IPv6, network namespaces, publish paths, CNI NetworkPolicy enforcement và quyền quản trị. **Không mở host/overlay ports công khai, bật privileged container hoặc thay network/firewall production chỉ để kiểm chứng bài lab.**
