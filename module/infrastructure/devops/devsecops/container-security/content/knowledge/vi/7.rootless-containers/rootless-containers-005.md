# Hạn chế về mạng, cổng và thiết bị ở chế độ rootless

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Chạy rootless  
> **Chủ đề:** Hạn chế về mạng, cổng và thiết bị ở chế độ rootless
>
> **Câu hỏi trọng tâm:** Chạy container không cần daemon root trên host giúp giảm rủi ro, nhưng vì sao ứng dụng có thể không bind được cổng 80/443, khó quan sát địa chỉ IP gốc, hoặc không thể sử dụng GPU, FUSE, TUN hay một thiết bị host mà container rootful trước đó truy cập được?

## 1. Mục tiêu học tập

Rootless container là một lựa chọn quan trọng trong bảo mật container: thay vì để daemon hoặc process quản lý container chạy với đặc quyền root trên host, hệ thống tận dụng **user namespaces** và các công cụ hỗ trợ để vận hành dưới một người dùng không đặc quyền. Mức đặc quyền host thấp hơn có thể làm giảm hậu quả của một số lỗi daemon/runtime hoặc ứng dụng.

Đổi lại, các tác vụ thường do root thực hiện — **quản trị mạng của host, bind một số cổng, cấu hình packet filtering, tạo thiết bị, truy cập driver hoặc device nodes** — trở nên phức tạp hơn. Rootless cũng không tự tạo một kernel độc lập hoặc chặn toàn bộ nguy cơ sử dụng credential và dữ liệu đã cấp.

Sau bài này, người học có thể:

1. Phân biệt **rootful daemon**, **rootless daemon**, **container chạy non-root**, **userns-remap** và **user namespace trong Kubernetes**.
2. Giải thích vai trò của **RootlessKit**, các giải pháp mạng userspace như `slirp4netns` và các phương án khác tùy runtime/phiên bản.
3. Vẽ đường đi của traffic **egress** và **ingress/port publishing** qua rootless network stack.
4. Phân tích giới hạn bind **privileged ports 0–1023**, các phương án reverse proxy, sysctl hoặc cấp capability cho thành phần cụ thể và rủi ro tương ứng.
5. Giải thích vì sao `--network host` trong rootless có thể không tương đương host networking của daemon rootful.
6. Xác định khả năng giữ **client source IP**, hỗ trợ TCP/UDP, IPv6, DNS, hiệu năng và network visibility tùy backend.
7. Giải thích giới hạn của `--device`, quyền file/ACL, cgroups device controller, LSM, user namespace và drivers.
8. Đánh giá những trường hợp đặc thù: **GPU, `/dev/dri`, FUSE, TUN/TAP, KVM, USB** mà không dùng quyền root rộng một cách máy móc.
9. Thực hành đo trạng thái rootless, kiểm tra port cao, namespace và device permissions bằng các lệnh an toàn trên môi trường lab.
10. Thiết kế cách triển khai rootless có bảo mật mạng, phân quyền thiết bị, giám sát runtime và phương án thay thế khi workload không tương thích.

Bài học liên kết với mục tiêu toàn bộ **DEVSECOPS_CONTAINER_SECURITY**: bảo mật image/registry/SBOM, hạn chế quyền Linux, bảo vệ secrets, áp chính sách Docker/Kubernetes, theo dõi runtime và ứng phó sự cố.

## 2. Rootless là gì, và không phải gì?

### 2.1. Bốn khái niệm cần tách bạch

| Cơ chế | Điều thay đổi chính | Điều không được tự bảo đảm |
|---|---|---|
| **Container non-root** (`USER app`, `--user 10001`) | UID/GID của **process ứng dụng** trong container | Daemon vẫn có thể chạy root trên host |
| **User namespace / userns-remap** | Ánh xạ UID/GID trong container sang các UID/GID khác trên host | Rootful daemon có thể vẫn dùng quyền root |
| **Rootless Docker Engine** | Daemon và container được vận hành dưới người dùng host không đặc quyền theo mô hình rootless | Không tạo kernel mới; API/socket vẫn điều khiển tài nguyên của user |
| **Rootless Podman / công cụ tương tự** | Container được tạo bởi người dùng thường, không bắt buộc daemon rootful | Network/device capabilities và cú pháp có thể khác Docker |

Ví dụ Dockerfile:

```dockerfile
FROM alpine:3.21
RUN addgroup -S app && adduser -S -G app app
USER app
CMD ["id"]
```

`USER app` là lựa chọn tốt để giảm đặc quyền process. Tuy nhiên, **nếu người vận hành chạy image này bằng Docker Engine rootful**, daemon không biến thành rootless. Ngược lại, một process có thể thấy UID 0 bên trong user namespace của container rootless nhưng được ánh xạ sang UID không đặc quyền trên host.

### 2.2. Vì sao ánh xạ user ID quan trọng?

Ví dụ minh họa:

```text
Bên trong user namespace      Trên Linux host
UID 0                    -->   UID 1000 (người sở hữu rootless daemon)
UID 1..N                 -->   dải UID phụ được cấp
```

Mapping chính xác phụ thuộc cấu hình `/etc/subuid`, `/etc/subgid`, runtime và loại namespace. Ví dụ chỉ thể hiện nguyên lý; không phải mọi môi trường ánh xạ giống thế.

Một task có `CAP_NET_ADMIN` **trong user namespace** có thể thay đổi các đối tượng trong network namespace mà task được phép quản trị, nhưng **không tự có `CAP_NET_ADMIN` trên initial user namespace của host**. Điều này giải thích vì sao rootless cần thêm thành phần mạng thay vì trực tiếp cấu hình host networking như daemon rootful.

### 2.3. Phòng thủ mạnh hơn ở ranh giới nào?

Rootless giúp giảm mức độ đặc quyền của daemon/container đối với nhiều tài nguyên host. Nhưng:

- Container vẫn dùng kernel Linux của môi trường chạy nó.
- Một ứng dụng bị RCE vẫn có quyền đọc những secrets/volumes được cấp cho process.
- Docker API của rootless daemon vẫn là **giao diện quản trị nhạy cảm** đối với workload của user đó.
- Lỗi kernel/runtime và các đường lạm dụng kernel interface có thể tồn tại.
- Kết nối mạng outbound vẫn có thể dùng credential/API token để di chuyển ngang.

Vì vậy cần kết hợp non-root ứng dụng, capability tối thiểu, NNP, seccomp, LSM, secrets scope, network egress và cập nhật kernel/runtime.

## 3. Kiến trúc mạng rootless và lý do cần network stack hỗ trợ

### 3.1. Vì sao rootless không tự tạo bridge/NAT trên host?

Một daemon rootful có thể dùng quyền quản trị host để tạo interface/bridge, cấu hình iptables/nftables và routing theo chính sách runtime. Người dùng rootless **không mặc định** có những quyền đó trong network namespace của host.

Các triển khai rootless vì thế thường tạo **network namespace riêng** và sử dụng user-space networking hoặc các thành phần được thiết kế để kết nối giữa namespace đó với network host.

Ví dụ trong hệ sinh thái Docker rootless:

- **RootlessKit** hỗ trợ tách namespace, port forwarding và kết nối tới mạng host bằng cơ chế phù hợp.
- **`slirp4netns`** là một lựa chọn xây dựng network stack/NAT trong userspace.
- Một số nền tảng/runtime hỗ trợ backend khác, chẳng hạn **VPNKit** hoặc **`pasta`** tùy công cụ, phiên bản, cấu hình và môi trường.

Không nên viết “mọi rootless container luôn dùng slirp4netns”: backend mặc định và khả năng tương thích thay đổi theo distro, engine version hoặc rootless runtime. Phải kiểm tra **cấu hình thực tế**.

### 3.2. Sơ đồ egress khái niệm

```mermaid
flowchart LR
    subgraph USER["Vùng rootless của người dùng host"]
        C["Process trong container"]
        N["Network namespace / virtual interfaces"]
        U["Userspace networking: slirp4netns hoặc backend khác"]
        C --> N --> U
    end
    U --> H["Network stack host"]
    H --> FW["Firewall / routing / DNS / VPN"]
    FW --> EXT["Registry, API hoặc Internet"]
```

Tùy backend, traffic có thể được forward/NAT qua user-space process. Vì có lớp trung gian, **source address, route visibility, packet capture và performance** có thể khác rootful bridge networking.

### 3.3. Ingress: port mapping không có nghĩa process bind cổng host trực tiếp

Ví dụ:

```bash
docker run --rm -p 127.0.0.1:18080:8080 \
  busybox:1.36 sh -c 'mkdir -p /tmp/site; printf "rootless lab\n" > /tmp/site/index.html; exec httpd -f -p 8080 -h /tmp/site'
```

Ở góc độ ứng dụng, server lắng nghe **cổng 8080 bên trong container**. Rootless forwarding layer cố gắng mở **cổng 18080 tại loopback của host** rồi chuyển traffic tới container. Mối quan hệ giữa hai cổng không làm server bên trong tự có quyền mở port thấp ở host.

Đây là ví dụ lab; cần kiểm tra engine đang dùng **rootless**, image hỗ trợ BusyBox `httpd` applet, port chưa bị chiếm và port forwarding backend hỗ trợ cú pháp tương ứng.

### 3.4. Sơ đồ ingress khái niệm

```mermaid
flowchart LR
    CLIENT["Client được phép"] --> ADDRESS["Host interface / 127.0.0.1"]
    ADDRESS --> PORT["Rootless port forwarding process"]
    PORT --> NS["Network namespace của rootless engine"]
    NS --> APP["Ứng dụng trong container: 8080"]
    POLICY["Host firewall + API gateway / reverse proxy"] -. "Giới hạn đường vào" .-> ADDRESS
```

**Điểm kiểm chứng:** nên quan sát process nào thực sự bind host port, địa chỉ bind là gì, và việc host firewall/network ACL chặn được những nguồn không được phép hay không. Đừng mặc định mọi backend tạo cùng một NAT/routing path.

## 4. Mạng rootless khác rootful ở những điểm nào?

### 4.1. Bảng so sánh thực tế

| Tiêu chí | Rootful bridge (điển hình) | Rootless networking (điển hình) |
|---|---|---|
| Cấu hình bridge/route trên host | Daemon có quyền host cần thiết | Người dùng thường không tự đổi host bridge/firewall |
| Port publishing | Engine cấu hình NAT/port mapping theo mode | RootlessKit hoặc backend hỗ trợ port forwarding |
| Địa chỉ nguồn thấy trong container | Phụ thuộc bridge/NAT/proxy và đường truyền | Có thể bị thay bởi lớp forwarding; tùy driver |
| Cổng host dưới 1024 | Daemon/rootful path thường có quyền phù hợp | Có thể bị giới hạn bởi privileged-port policy |
| Hiệu năng network | Có thể dùng kernel network path trực tiếp hơn | Có thể tăng CPU/latency do user-space forwarding |
| Giao thức | TCP/UDP và tính năng khác theo driver | Tùy rootless backend; cần thử TCP, UDP, IPv6 riêng |
| Host network mode | Có thể cùng network namespace host ở Linux rootful | Không mặc định đồng nghĩa network namespace host thật |
| Host firewall | Chịu tác động của iptables/nftables và network topology | Vẫn chịu host network controls, nhưng quan sát/rule path có thể khác |
| Quan sát packet/interface | Có thể xem bridge/veth trên host | Giao diện trong namespace userspace có thể khác |
| Phạm vi quyền host | Daemon rootful có quyền mạng cao | Daemon/rootless process giảm quyền host |

Các ô mô tả **khuynh hướng**, không phải cam kết mọi runtime. Tính năng như IPv6, ICMP, source-IP preservation, UDP port forwarding và host-network behavior cần kiểm thử trên **engine/backend cụ thể**.

### 4.2. “Không có bridge host” không có nghĩa “không có mạng”

Rootless container có thể truy cập Internet, registry, API nội bộ và service khác nếu networking được cấu hình. Vì vậy:

- Không có port publish **không đồng nghĩa chặn egress**.
- `EXPOSE 8080` trong Dockerfile không tự mở ingress.
- `--network none` mới là một cách cấu hình lab không có network interfaces thông thường ngoài loopback.
- Một host firewall chặn inbound không tự chặn outbound.
- Rootless tự thân không cung cấp Kubernetes NetworkPolicy.
- Nếu process có token API, outbound traffic vẫn có thể gây lộ dữ liệu dù process không có root host.

### 4.3. Docker network drivers không luôn giữ nguyên semantics

Trong rootless, một container có thể thấy subnet/private IP khác với địa chỉ ở host. Khi mapping qua userspace NAT, khả năng container A truy cập container B, container truy cập host service, multicast, IPv6 và network discovery phụ thuộc runtime backend.

Đừng chuyển một ứng dụng từ rootful sang rootless rồi mặc định:
- Hostnames/subnets/route sẽ giữ nguyên.
- Source IP của remote client vẫn xuất hiện y hệt trong access logs.
- `--network host` có hiệu lực giống trước.
- Network debugging qua `tcpdump` trên host nhìn đúng mọi packet.
- Mọi UDP/multicast use case đều hoạt động không cần sửa.

Các tính chất này cần có **regression test** theo ứng dụng.

## 5. Privileged ports 0–1023 và tại sao rootless thường gặp lỗi

### 5.1. Chính sách cổng thấp của Linux

Trên Linux truyền thống, binding một TCP/UDP port **dưới 1024** thường được coi là thao tác đặc quyền, trừ khi cấu hình kernel/namespace thay đổi ranh giới này. Phạm vi quản lý quyền tùy kernel/network namespace, và việc rootless port forward cần mở **host-side listening socket**.

Vì vậy một lệnh trên rootless engine như:

```bash
# CHỈ ĐỂ PHÂN TÍCH; không cần chạy trên máy production.
docker run -p 80:8080 some-web-image
```

có thể bị từ chối khi rootless forwarding process không đủ quyền mở **host port 80**. Lỗi không nhất thiết do app trong container; server bên trong có thể lắng nghe 8080 hoàn toàn hợp lệ.

**Nhớ:** cổng 80 của host và cổng 8080 của container là hai ranh giới khác nhau.

### 5.2. Đừng nghĩ “container là root thì sẽ bind được host port 80”

UID 0 bên trong user namespace không tự tương đương UID 0 trên host. Capability có thể có hiệu lực trong namespace của container mà không hợp lệ đối với host network namespace. Vì vậy:

- `--user 0` trong container không tự khắc phục rootless host-port denial.
- `--cap-add NET_BIND_SERVICE` của process trong container không nhất thiết giúp **RootlessKit port forwarder bên ngoài container** bind cổng host thấp.
- `--privileged` trên container rootless không biến daemon thành host rootful và không nên dùng để chữa lỗi port.

Hãy xác định **process nào đang gọi `bind()`** với host port; chỉ khi hiểu đường đi mới chọn sửa đúng vị trí.

### 5.3. Các hướng thiết kế

| Giải pháp | Mô hình | Lợi ích | Đánh đổi/rủi ro |
|---|---|---|---|
| **Dùng cổng host cao (≥1024)** | `127.0.0.1:18080 → container:8080` | Tránh cần quyền host để mở port thấp | Client cần proxy hoặc cổng phi chuẩn |
| **Reverse proxy/ingress chuyên dụng** | Trusted proxy bind 80/443 rồi chuyển tới rootless port cao | Tách quyền TLS/edge khỏi app/daemon rootless | Proxy là asset đặc quyền cần harden |
| **Điều chỉnh `net.ipv4.ip_unprivileged_port_start`** | Host policy cho phép user thường bind một dải cổng rộng hơn | Có thể hỗ trợ rootless port trực tiếp | Mở rộng quyền bind cho **nhiều process** theo phạm vi cấu hình; cần change control |
| **Cấp `CAP_NET_BIND_SERVICE` cho binary RootlessKit** | File capability cấp quyền bind cổng thấp cho đúng executable | Thu hẹp quyền hơn một số phương án toàn cục | Binary có privilege mới, lifecycle package/update và filesystem security phải quản trị |
| **Service/socket activation hoặc gateway** | Thành phần được phép mở port rồi forward theo policy | Tách trách nhiệm và logging | Tùy hỗ trợ phần mềm và kiến trúc deployment |

**Khuyến nghị cho nhiều web workloads:** container/app rootless chỉ cần lắng nghe **port cao**; dùng edge proxy/ingress do đội platform quản lý để nhận 80/443 và thực thi TLS, authentication, rate limits, logging.

### 5.4. Quan sát chính sách hiện tại trước khi đổi

Trên Linux host lab, đọc:

```bash
sysctl net.ipv4.ip_unprivileged_port_start
ss -ltnp
id
```

Thông số `net.ipv4.ip_unprivileged_port_start` quy định **cổng TCP/UDP thấp nhất không cần đặc quyền** trong phạm vi network namespace mà giá trị có hiệu lực. Truy vấn từ **đúng host/netns** liên quan tới process bind cổng. Một số môi trường đặt khác giá trị mặc định lịch sử.

Nếu có công cụ và executable thích hợp, quản trị viên có thể **đọc** file capabilities:

```bash
command -v rootlesskit
getcap /usr/bin/rootlesskit
```

`/usr/bin/rootlesskit` chỉ là đường dẫn ví dụ; nếu `command -v` trả đường dẫn khác, đọc đúng file thật. Không phải mọi máy cài RootlessKit trực tiếp ở vị trí này.

**Trong bài học không tự thay sysctl hoặc `setcap`:** đây là thay đổi quyền host cần security review, xác minh binary path, package upgrade behavior và policy tổ chức.

### 5.5. Tại sao hai phương án mở port thấp có rủi ro khác nhau?

Đặt sysctl cho phép unprivileged ports có thể khiến **nhiều users/processes** được mở các cổng trước đây bị hạn chế trong namespace chịu tác động. Ngược lại, cấp capability cho một helper cụ thể tập trung đặc quyền ở executable đó; rủi ro chuyển sang khả năng bảo vệ binary, việc user được chạy helper và cập nhật package làm mất/sửa file capability.

Không có giải pháp “miễn phí đặc quyền”. Chọn phương án phải đi cùng:

1. Owner/approval của network exposure.
2. Host bind address và firewall/network ACL.
3. Quyền file/service của proxy/helper.
4. TLS/certificate management.
5. Audit, phiên bản software và rollback plan.
6. Test chống port conflict, crash/restart, IPv4 và IPv6.

## 6. Chiến lược publish port an toàn

### 6.1. Dùng loopback cho development hoặc backend

Ví dụ:

```bash
docker run -d --rm --name rootless-http-lab \
  -p 127.0.0.1:18080:8080 \
  busybox:1.36 sh -c 'mkdir -p /tmp/site; echo hello-rootless > /tmp/site/index.html; exec httpd -f -p 8080 -h /tmp/site'
```

Ứng dụng trong container phục vụ HTTP 8080; client trên host lab truy cập `http://127.0.0.1:18080`. Loopback giúp tránh chủ động publish ra mọi host interface trong thử nghiệm.

Đừng mặc định `127.0.0.1` có cùng tác dụng trong mọi lớp ảo hóa, proxy hoặc networking version; kiểm tra những client nào thật sự tới được trong môi trường triển khai. Một reverse proxy chạy trên host có thể kết nối tới port này nếu cấu hình phù hợp.

### 6.2. Publish ra interface quản trị/public có chủ đích

Các dạng minh họa:

```text
127.0.0.1:18080:8080  => yêu cầu bind loopback host
0.0.0.0:18080:8080    => yêu cầu bind IPv4 mọi interface liên quan
18080:8080            => bind mặc định theo engine/network mode
```

**Không dùng bind diện rộng chỉ vì curl từ máy khác không chạy được.** Hãy xác định client cần truy cập, firewall, cloud security group và IPv6 behavior trước khi mở.

### 6.3. Reverse proxy tách chức năng

```mermaid
flowchart LR
    INTERNET["Client Internet"] --> FW["Firewall / WAF / edge policy"]
    FW --> PROXY["Trusted proxy: TLS 443"]
    PROXY -->|"HTTP/mTLS qua loopback hoặc network hạn chế"| ROOTLESS["Rootless service: host port 18080"]
    ROOTLESS --> APP["App trong container: port 8080"]
    API["Rootless Docker API socket"] -. "Không đưa vào reverse proxy hay ứng dụng" .-> ROOTLESS
```

Các quyết định cần có:

- Proxy có xác thực client/backend hoặc chỉ TLS termination?
- Truyền identity và real client IP bằng cơ chế nào?
- Backend có thể bị client khác gọi trực tiếp hay chỉ proxy?
- Chỉ trust `X-Forwarded-For`/`Forwarded` khi request đến từ **trusted proxy** đã kiểm soát spoofing.
- Daemon API socket rootless không được đưa vào ứng dụng/proxy chỉ vì chúng cùng user.

## 7. Source IP và network observability

### 7.1. Vì sao logs có thể hiển thị IP không như mong đợi?

Trong một số rootless port-forwarding drivers, connection được relay/NAT bởi userspace component. Ứng dụng có thể thấy IP của proxy/forwarder thay vì IP client ban đầu, ví dụ một địa chỉ loopback/private trong namespace.

Cách quan sát và khả năng giữ **real source IP** phụ thuộc:

- Rootless networking driver và port driver.
- Engine/runtime versions.
- TCP/UDP và mode forwarding.
- Proxy, load balancer, Docker Desktop/VM và firewall.
- Kết nối IPv4/IPv6, NAT trong hạ tầng.

Một số tổ hợp RootlessKit/`slirp4netns` hỗ trợ chế độ port driver nhằm giữ source IP tốt hơn, nhưng có các đánh đổi tương thích/hiệu năng; **không suy ra driver hiện hành chỉ từ việc engine đang rootless**.

### 7.2. Hậu quả bảo mật

- Access logs có thể **không phản ánh IP client thật**.
- Rate limits dựa vào remote IP trong ứng dụng có thể không chính xác.
- IP allowlists trong app có thể chặn nhầm hoặc cho phép nhầm.
- Intrusion detection dùng flow logs cần hiểu nơi thực hiện NAT/proxy.
- Incident response phải ghép **edge proxy, host forwarding và application logs**.

**Không tự động tin header `X-Forwarded-For` do client trực tiếp gửi.** Chỉ chấp nhận forwarded identity từ các proxy được tin cậy và có chính sách ghi đè/chuẩn hóa headers.

### 7.3. Cách kiểm chứng đúng

Một phép thử hợp lệ:

1. Dùng **hai client ở những địa chỉ được phép khác nhau** trong mạng lab.
2. Cho chúng gọi một endpoint test không có dữ liệu nhạy cảm.
3. Ghi client source IP tại edge proxy, rootless forwarding layer nếu có telemetry, và trong ứng dụng.
4. So sánh theo thời gian và request ID.
5. Kết luận với **runtime/network/port driver/version**, không khẳng định áp cho mọi rootless setup.

Không quét mạng hoặc dựng endpoint public chỉ để làm bài học.

## 8. DNS, egress, UDP, IPv6 và ICMP

### 8.1. DNS không nhất thiết đi theo đường host thông thường

Rootless network stack có thể cung cấp DNS resolver hoặc forward các request dựa vào host DNS và backend. Những điểm cần xét:

- Network namespace có resolver config nào?
- Có truy cập DNS internal của VPN/split-DNS không?
- Search domains và service discovery được triển khai ra sao?
- DNS traffic có bị policy egress kiểm soát không?
- Khi host thay VPN/default route, rootless daemon và ứng dụng có cần restart/reconnect không?

Nên kiểm tra bằng request tới domain/endpoint **được phép** trên lab, không chỉ xem `/etc/resolv.conf` vì nó không chứng minh toàn bộ DNS path có thể sử dụng.

### 8.2. Outbound không đồng nghĩa có ingress

Một container có thể resolve domain và gửi HTTPS outbound mà vẫn không có published port. Ngược lại, một port được publish không chứng minh outbound DNS/registry hoạt động.

Tách phép thử:

| Kiểm thử | Kiểm chứng cái gì? |
|---|---|
| DNS lookup trong container | Resolver path, search domain |
| HTTP/HTTPS tới endpoint lab | TCP egress, proxy, TLS và routing |
| UDP tới service lab | UDP forwarding/egress của backend |
| Curl tới published port từ host | Loopback port forwarding và ứng dụng |
| Curl từ host khác được phép | Firewall/source IP/bind interface |
| IPv6 endpoint test | IPv6 enablement và address/route |
| ICMP/ping | ICMP sockets/capabilities/backend behavior; **không thay TCP reachability** |

### 8.3. Ping không phải thước đo kết nối duy nhất

Một số rootless modes không cung cấp đầy đủ ICMP raw socket capabilities, hoặc cần cấu hình host sysctl/permission để ping hoạt động theo cách mong muốn. Vì vậy:

- `ping` thất bại **không chứng minh** HTTPS không hoạt động.
- HTTPS hoạt động **không chứng minh** raw sockets/ICMP được phép.
- Không cấp `CAP_NET_RAW` bừa bãi chỉ để app có thể ping.
- Kiểm thử theo **giao thức nghiệp vụ thực sự** (HTTP, gRPC, DNS, UDP, v.v.).

### 8.4. IPv6 cần kiểm thử như một tính năng riêng

Rootless backend, port driver, Docker Desktop/VM và network configuration có thể khác nhau về:

- Có cấp IPv6 address trong container không?
- Egress IPv6 có được route/translated không?
- Published port có bind IPv6 listener hay chỉ IPv4?
- DNS AAAA resolution và Happy Eyeballs có hoạt động đúng không?
- Firewall rules có bao phủ cả IPv4/IPv6 không?

Không viết “rootless không hỗ trợ IPv6” như quy tắc chung, cũng không suy ra IPv6 được bảo vệ chỉ vì IPv4 đã có firewall.

## 9. `--network host` trong rootless: rất dễ hiểu sai

### 9.1. Host network trong rootful

Với Docker Engine rootful Linux truyền thống, `--network host` yêu cầu container chia sẻ network namespace host, vì vậy ứng dụng có thể bind trực tiếp trên host interfaces theo quyền của process và các chính sách liên quan.

### 9.2. Rootless có lớp network namespace trung gian

Một số triển khai Docker rootless đặt daemon/container trong network namespace do RootlessKit quản lý. Ở các triển khai này, `--network host` có thể chỉ dùng **network namespace ở phạm vi rootless engine/RootlessKit**, **không phải initial host network namespace**.

Hậu quả:

- Container thấy interfaces/route khác host thật.
- Một listener trong namespace đó không tự xuất hiện như listener trên mọi interface host.
- Host port mapping có thể vẫn cần cơ chế forwarding riêng.
- Tên `host` trong lệnh **không bảo đảm** mức network sharing giống rootful.

**Cách diễn đạt đúng:** phải kiểm tra behavior của **phiên bản/runtime cụ thể**; không dùng `--network host` như phương án mặc định để vượt lỗi publish port rootless.

### 9.3. Vì sao không sửa lỗi bằng `--privileged`?

`--privileged` có thể nới lỏng một số restrictions trong phạm vi runtime, nhưng **không tạo quyền host root** cho user rootless. Nó cũng mở rộng bề mặt kernel/device của workload. Thay vì “thử privileged cho chạy được”, xác định:

1. Listener đang bind trong namespace nào?
2. Cổng host nào được forward bởi process nào?
3. Cổng có nằm dưới privileged-port threshold không?
4. Firewall/IP address có cho phép đúng client không?
5. Network driver/port driver hiện hỗ trợ hành vi cần thiết không?

## 10. Hiệu năng và giới hạn quan sát mạng

### 10.1. Network emulation/forwarding có chi phí

Các đường userspace networking có thể tăng context switching, data copies hoặc CPU load, dẫn tới throughput/latency khác rootful bridge. Kết quả phụ thuộc phần cứng, kernel, MTU, driver, packet sizes, số connections và workload.

**Không nên khẳng định** “rootless luôn chậm gấp N lần”. Cần benchmark trên đúng workload và môi trường, thay vì chấm khả năng dùng rootless theo một con số tổng quát.

### 10.2. Các trường hợp cần kiểm thử kỹ

- High-throughput reverse proxy/gateway.
- UDP real-time workloads hoặc game/voice protocols.
- DNS proxy/recursive resolver.
- Many-short-lived-connections hoặc keepalive scale lớn.
- Multicast/broadcast discovery.
- IPv6-only/mixed stacks.
- VPN, transparent proxy, raw packets và network appliances.
- Packet capture/IDS trong namespace khác nhau.

### 10.3. Dữ liệu benchmark tối thiểu

Một phép so sánh rootful/rootless công bằng cần:

| Thuộc tính | Cần giữ nhất quán |
|---|---|
| Image digest và ứng dụng | Cùng binary/config |
| Host/kernel/runtime | Ghi version và network backend cụ thể |
| CPU/RAM constraints | Cùng resource allocation |
| Protocol/MTU | TCP/UDP, IPv4/IPv6 và payload phù hợp |
| Test location | Local loopback, LAN hay remote có độ trễ |
| Concurrent clients | Số kết nối và thời lượng |
| Metrics | Throughput, p50/p95/p99, CPU, packet loss |
| Security requirements | Cấu hình TLS, firewall, identity không bị tắt để tăng benchmark |

**Không hy sinh network policy hoặc rootless security chỉ để đạt throughput đo mẫu**; khi có trade-off, quyết định dựa trên threat model.

## 11. Thiết bị host: tại sao rootless không thể tự “mở mọi /dev”?

### 11.1. Device nodes là tài nguyên host thật

Trong Linux, các file như `/dev/null`, `/dev/fuse`, `/dev/net/tun`, `/dev/dri/renderD128`, `/dev/kvm`, `/dev/video0`, `/dev/snd/*` có thể là **device nodes** trỏ tới kernel drivers hoặc thiết bị vật lý.

Việc hiển thị một device node trong container **không tự đồng nghĩa** có thể mở và sử dụng thiết bị đó. Kernel còn kiểm tra:

- Ownership, permission bits và ACL trên host device node.
- Mapping UID/GID qua user namespace.
- Cgroups device policies và quyền ủy quyền điều khiển devices.
- Linux capabilities trong namespace phù hợp.
- LSM (SELinux/AppArmor) và seccomp.
- Driver/kernel module, ioctl và device-specific permissions.
- Container runtime và device plugin/driver integration.

Một user rootless không có quyền host root **không thể tự cấp tất cả host-device capabilities chỉ bằng `--device` hoặc `--privileged`**.

### 11.2. `--device` làm gì và không làm gì?

Docker có tùy chọn `--device HOST_PATH:CONTAINER_PATH` cho phép đưa thiết bị vào container khi runtime/host cho phép. Với rootless:

- Cần host user có quyền với device node.
- Có thể cần xử lý user namespace GID mapping hoặc supplementary groups.
- Một số runtime/kernel/cgroup combinations không cho tạo/ủy quyền device access theo cách rootful thường làm.
- Có thể cần runtime hooks, driver packages hoặc special setup.
- Nếu permission denied, **không** được tự `chmod 666` mọi host device.

**Tư duy cần có:** trước khi hỏi “làm sao bật `--device`?”, hãy hỏi “thiết bị này thuộc trust boundary nào, workload có cần truy cập trực tiếp không, host user có quyền tối thiểu nào, và đường truy cập nào có thể được audit?”

### 11.3. Device cgroup không phải DAC

Với rootless, không phải mọi cgroup controller hay device policy đều có thể được cấu hình do user không đặc quyền thiếu quyền ủy quyền từ host. Đồng thời, **dù device cgroup cho phép**, một process vẫn cần vượt các kiểm tra DAC/ACL/LSM và các quyền của driver.

| Trạng thái | Khả năng xảy ra |
|---|---|
| Host device file nhìn thấy, DAC từ chối | `EACCES` dù path tồn tại |
| DAC cho phép, LSM từ chối | AVC/AppArmor deny hoặc lỗi permission |
| DAC/LSM cho phép, driver yêu cầu capability khác | `EPERM` hoặc ioctl thất bại |
| Runtime không hỗ trợ mapping/ủy quyền thiết bị | Container creation failure |
| Device map hoạt động, app không tương thích driver | App lỗi chức năng, không nhất thiết lỗi privilege |
| Cgroup controller không được delegated | Một số resource/device flags bị bỏ qua/không áp, cần xác minh |

Vì vậy một lỗi `Permission denied` không đủ chỉ rõ nguyên nhân. Đừng trả lời bằng một lệnh “bật privileged” cho mọi trường hợp.

## 12. GPU và thiết bị đồ họa trong rootless

### 12.1. Những loại device thường gặp

- **DRM/render nodes** như `/dev/dri/renderD128` dùng cho một số workload graphics/video/compute.
- **NVIDIA GPUs** và các device nodes, runtime hooks, container toolkit, driver/user libraries đặc thù.
- Video capture/encode và những accelerator có driver riêng.

Để sử dụng thiết bị trong rootless cần xác minh **host permissions**, thiết bị/driver đang có, runtime integration và user/group mapping. Không phải chỉ thấy GPU trong `lspci` là container rootless đã có thể sử dụng.

### 12.2. Rủi ro của device access

Truy cập GPU/device không chỉ là vấn đề tính năng. Driver interfaces có thể có bề mặt kernel/ioctl lớn, dữ liệu trong GPU memory hoặc tác động DoS/availability của workload khác.

Một phần giảm rủi ro của rootless có thể bị suy yếu nếu workflow yêu cầu:

- Gán device nodes quá rộng.
- Cho process quyền với toàn bộ group thiết bị không cần.
- Vô hiệu device isolation hoặc SELinux/AppArmor một cách toàn cục.
- Dùng privileged helper không có authorization/audit.

**Không dùng `--privileged` và “nvidia no-cgroups” bừa bãi** như một công thức chung. Khả năng tương thích NVIDIA Container Toolkit với rootless và cgroups tùy version; một số giải pháp có cấu hình đặc biệt ảnh hưởng mức cô lập, cần đọc tài liệu chính thức của driver/runtime và thử trên node GPU riêng.

### 12.3. Cách tiếp cận an toàn

1. Xác định thiết bị thực sự cần dùng, ví dụ một render node thay vì toàn bộ `/dev/dri`.
2. Xem owner/group/ACL của host device và identity của rootless daemon user.
3. Kiểm tra runtime/driver compatibility, toolkit và cgroup delegation.
4. Tách node/host GPU có trust boundary phù hợp; không chia sẻ giữa tenant không tin cậy nếu chưa có isolation.
5. Đặt quota, monitoring và chính sách quản lý drivers/kernels.
6. Kiểm tra chức năng thực tế trên lab; đọc logs permission/driver, không đoán nguyên nhân.
7. Nếu không đáp ứng threat model, dùng dịch vụ GPU/VM/agent có kiểm soát thay vì trao quyền host rộng cho container.

## 13. FUSE, TUN/TAP, KVM và các thiết bị đặc biệt

### 13.1. FUSE: userspace filesystem khác với quyền host filesystem

FUSE cho phép phần lớn logic filesystem chạy trong userspace, với kernel interface như `/dev/fuse`. Một số runtime rootless có thể dùng **fuse-overlayfs** cho storage trong điều kiện tương thích.

Điều này **không tự đồng nghĩa** mọi container rootless được phép:

- Mount mọi filesystem host.
- Tạo FUSE mount theo mọi tùy chọn.
- Truy cập một device node `/dev/fuse` mà host không cho phép.
- Vượt SELinux/AppArmor/namespace restrictions.

Cần phân biệt **FUSE dùng bởi storage driver của engine** và **FUSE được đưa vào ứng dụng container** — đây là hai nhu cầu khác nhau và có quyền/rủi ro khác nhau.

### 13.2. TUN/TAP và ứng dụng VPN

`/dev/net/tun` hỗ trợ tunnel interfaces. Một số ứng dụng VPN cần:

- Có device node trong container.
- Quyền mở nó trên host.
- `CAP_NET_ADMIN` trong network namespace phù hợp để cấu hình interface/route.
- Môi trường hỗ trợ route, packet forwarding và user-space network backend.

Nếu VPN muốn thay route **của host thật**, capability trong container user namespace không đủ. Không thể dùng rootless như cách “VPN tự có full quyền host” mà vẫn giữ nguyên security goal.

### 13.3. KVM và ảo hóa lồng nhau

`/dev/kvm` cho phép tương tác với KVM virtualization interface. Một workload cần VM/microVM có thể yêu cầu host device access và cấu hình kernel/hypervisor phù hợp. Nó là **tài nguyên đặc quyền**, cần threat model riêng.

Với rootless Docker:

- Không mặc định container có thể dùng KVM.
- Permissions/LSM và driver behavior phải kiểm tra.
- Phụ thuộc CPU virtualization flags, host policy và có thể thêm sandbox boundaries.
- Nếu workload không cần KVM, **không mount `/dev/kvm`**.

### 13.4. USB, camera, âm thanh và thiết bị IoT

Thiết bị như `/dev/bus/usb`, `/dev/video*` và `/dev/snd/*` thường có quyền gắn với user groups/ACL do udev/logind quản lý. Những quyền này có thể thay đổi sau khi hot-plug/re-login; mapping vào rootless container phải xét identity, namespace và lifetime.

**Không khuyến khích:**

- `chmod -R 777 /dev`.
- Thêm mọi user vào tất cả device groups.
- Gắn toàn bộ `/dev` vào container không tin cậy.
- Vô hiệu LSM để “tránh permission denied”.
- Giữ device mount không cần thiết trong deployment sau khi debug xong.

**Kỹ thuật phù hợp:** chỉ định device cụ thể và permission tối thiểu, có owner, kiểm tra trên đúng host/runtime và ghi rõ rủi ro còn lại.

## 14. Rootless trong Kubernetes không đồng nghĩa Pod non-root

### 14.1. Phân biệt quyền của ứng dụng với quyền của runtime trên node

Một Pod có:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
```

...chỉ yêu cầu process container chạy non-root theo cấu hình Kubernetes. **Không suy ra** kubelet, containerd hay CRI-O trên node đã chạy dưới user không đặc quyền.

Kubernetes dùng CRI để phối hợp container runtime. Việc vận hành **toàn bộ node runtime rootless** là bài toán kiến trúc host có nhiều phụ thuộc, không thể tự bật bằng `runAsNonRoot` hoặc `allowPrivilegeEscalation: false`.

### 14.2. User namespaces cho Pod và rootless daemon là hai cơ chế khác nhau

Một số phiên bản/nền tảng Kubernetes hỗ trợ cấu hình **user namespaces cho Pod**, ví dụ tính năng `hostUsers: false` khi runtime, kernel và feature tương ứng có hỗ trợ. Nó thay đổi cách ánh xạ UID/GID giữa Pod và host, **không đồng nghĩa** toàn bộ kubelet và CRI daemon chạy rootless.

Khi áp dụng cần xác minh:

- Kubernetes version và mức hỗ trợ tính năng ở cluster.
- Runtime/CRI và filesystem hỗ trợ user namespace/ID mapping.
- Tương thích với volume types, fsGroup, SELinux và host resources.
- Admission/policy có cho phép thiết lập đó không.
- Network, host namespace và thiết bị có những hạn chế tương thích nào.
- Process thực tế chạy trong namespace nào và UID/GID map ra host ra sao.

Không đặt `hostUsers: false` vào mọi manifest production nếu chưa kiểm chứng platform. Một Pod dùng user namespace nhưng vẫn cần device hoặc host network phải được đánh giá riêng.

### 14.3. Kubernetes `hostPort` không giống `docker -p` trên daemon rootless

Trên Kubernetes, `hostPort` hoặc Service type NodePort/LoadBalancer thường do CNI, kube-proxy hoặc dataplane của cluster xử lý theo quyền node và kiến trúc network. Vì vậy không thể lấy một lỗi rootless Docker bind cổng 80 để kết luận **mọi Pod non-root không thể phục vụ qua HTTPS cổng 443**.

Ví dụ mô hình phù hợp:

```text
Client TCP/443
    ↓
Load balancer / ingress controller (do platform quản lý)
    ↓
Kubernetes Service
    ↓
Pod app process không đặc quyền, lắng nghe 8080
```

Process ứng dụng không nhất thiết tự bind cổng 443 trên host. Tuy nhiên, edge controller/host agents trở thành tài sản cần bảo vệ và kiểm tra quyền API, TLS, credentials, admission và network segmentation.

### 14.4. Device plugins và node agents

Kubernetes device plugins (GPU, accelerator, networking devices) thường có một **node component với quyền vận hành đặc thù** để công bố/chuẩn bị thiết bị cho Pod. Khả năng cấp thiết bị cho Pod không chứng minh Pod đã rootless, cũng không đồng nghĩa plugin có quyền tối thiểu.

Cần đánh giá:

1. Device plugin/driver chạy trên node với quyền gì?
2. Pod nào được phép yêu cầu device resource?
3. Driver/ioctl và memory isolation có đáp ứng trust boundary không?
4. Kubernetes admission/RBAC và quotas có hạn chế ai được triển khai không?
5. Có thể sử dụng node pool riêng, sandbox hoặc cloud service thay cho gắn thiết bị host không?

## 15. Các mẫu kiến trúc khi rootless cần phục vụ ứng dụng thực

### 15.1. Web service: reverse proxy và cổng cao

Một triển khai điển hình:

| Thành phần | Phạm vi quyền | Giao diện |
|---|---|---|
| Reverse proxy/ingress đã harden | Được phép phục vụ 443, quản lý TLS và logs | Public hoặc quản trị theo thiết kế |
| Host firewall/network ACL | Giới hạn source và destination | Chặn backend port từ nguồn không cần |
| Rootless app backend | UID của user rootless, không cần đặc quyền host | Cổng cao như 18080 qua loopback |
| App process | Non-root và capabilities tối thiểu | Cổng 8080 bên trong container |
| Rootless daemon API | User Unix socket được bảo vệ | Không đưa vào app/proxy |
| Registry/secrets | Pull token, runtime secret được cấp hẹp | Không đưa registry admin token vào image |

Ưu điểm: ứng dụng không cần đặc quyền để bind cổng thấp. Phần proxy vẫn phải được harden, vì lỗi proxy hoặc cấu hình ingress có thể ảnh hưởng public exposure.

### 15.2. Batch job: không publish cổng nếu không cần

Nhiều workload chạy job không cần inbound connection. Với rootless:

- Không publish cổng.
- Network egress có thể giới hạn theo policy phù hợp.
- Không map host devices nếu không có nhu cầu.
- Mount input read-only và output theo đường dẫn hẹp.
- Không đưa rootless Docker socket vào job.
- Dùng user không đặc quyền, `no-new-privileges`, seccomp/LSM và resource limits được hỗ trợ.

**Giảm bề mặt mạng** thường có tác động bảo mật mạnh hơn việc tìm cách hỗ trợ mọi tính năng mạng rootful trong rootless.

### 15.3. Workload dùng phần cứng

Với video encoding, AI inference, camera hoặc USB:

1. Ghi rõ resource/device nào bắt buộc.
2. Xác nhận driver và phiên bản runtime hỗ trợ rootless.
3. Tách host/node theo độ tin cậy và tài sản.
4. Chỉ cấp đúng device nodes hoặc device resources cần thiết.
5. Giữ nguyên group/ACL/udev policy được quản lý; tránh cấp quyền toàn hệ.
6. Theo dõi sự thay đổi device path sau reboot/hotplug.
7. Kiểm tra kernel driver updates và rollback trước production.

Nếu một driver chỉ hoạt động khi cấp host privilege rất rộng, **phải ghi nhận giới hạn của rootless với workload đó**. Có thể chọn VM/node chuyên dụng hoặc một dịch vụ trung gian có policy thay vì giả định mọi workload đều phù hợp một rootless daemon.

## 16. Quy trình chẩn đoán lỗi mạng rootless

### 16.1. Phân loại trước khi đổi quyền

Khi báo cáo “rootless container không có mạng”, đừng mở port 80, dùng host network hoặc tắt firewall ngay. Hãy phân loại:

- Docker/rootless daemon không chạy?
- Container không tạo được network namespace?
- Network backend không có executable/cấu hình phù hợp?
- Container có DNS nhưng không có route egress?
- Egress có nhưng port forwarding inbound thất bại?
- Bind host port thấp bị kernel từ chối?
- Host port đã bị process khác chiếm?
- Firewall/proxy từ chối source?
- Source IP hoặc UDP/IPv6 feature không được backend hỗ trợ?
- Container app không lắng nghe đúng interface/cổng?
- Docker context trỏ sang engine khác với suy nghĩ ban đầu?

### 16.2. Cây quyết định

```mermaid
flowchart TD
    A["Lỗi mạng khi chuyển workload sang rootless"] --> B["Xác minh Docker context và rootless daemon thực tế"]
    B --> C{"Ứng dụng chạy trong container?"}
    C -->|"Không"| D["Kiểm tra image, rootless runtime, logs, namespace"]
    C -->|"Có"| E{"Lỗi egress hay ingress?"}
    E -->|"Egress"| F["DNS, route, proxy/VPN, backend, protocol TCP/UDP/IPv6"]
    E -->|"Ingress"| G["Container listener, published port, host bind address"]
    G --> H{"Host port < 1024?"}
    H -->|"Có"| I["Review privilege threshold, proxy/port cao hoặc ngoại lệ"]
    H -->|"Không"| J["Port conflict, forwarding process, firewall và network path"]
    F --> K["Kiểm thử lại theo luồng nghiệp vụ"]
    I --> K
    J --> K
    D --> K
```

### 16.3. Triệu chứng, giả thuyết và xác minh

| Triệu chứng | Giả thuyết cần kiểm tra | Evidence phù hợp |
|---|---|---|
| `bind: permission denied` khi publish 80 | Host-side port forwarder không có quyền bind privileged port | Rootless status, sysctl và port driver log |
| `address already in use` | Host port bị chiếm, không nhất thiết do privilege | `ss -ltnp`, container mapping, process owner |
| Từ host curl port cao không kết nối được | App không listen, mapping không tồn tại hoặc firewall | `docker ps`, logs, inspect, `ss` |
| Local curl được nhưng remote client không | Bind loopback, host firewall hoặc network path | Listening address, ACL và client reachability |
| IP trong app log luôn là proxy IP | Forwarding/NAT thay source address | Proxy logs, request ID và driver configuration |
| DNS thất bại nhưng TCP tới IP lab hoạt động | Resolver/VPN/split DNS | Resolver config, DNS test, network backend |
| UDP ứng dụng lỗi, HTTP hoạt động | UDP path/driver/policy khác TCP | UDP test tới service được phép |
| Ping lỗi nhưng HTTPS hoạt động | ICMP/raw socket capability khác TCP | Protocol-specific test |
| `--network host` không thấy host interface | Namespace của RootlessKit khác host thật | `/proc/self/ns/net`, route/interface observation |
| Container không thấy GPU device | Mapping/host permissions/driver/plugin thiếu | Device metadata, runtime logs, driver compatibility |

### 16.4. Kiểm tra ứng dụng trước khi đổ lỗi rootless

Đôi khi vấn đề rất đơn giản: server chỉ lắng nghe `127.0.0.1:8080` **trong container** thay vì địa chỉ có thể truy cập qua network namespace của container. Rootless forwarding không thể khắc phục một app không lắng nghe đúng interface/path theo backend.

Khi chạy HTTP server trong container, kiểm tra:

- Server lắng nghe `0.0.0.0:8080` hoặc địa chỉ đúng trong container nếu cần access từ bên ngoài namespace.
- Port mapping host:container đúng.
- Không có port conflict.
- App health check/ready state phù hợp.
- Proxy upstream và headers được cấu hình đúng.
- Không có sự nhầm lẫn giữa Docker CLI client host và Docker daemon host.

## 17. Quy trình chẩn đoán lỗi thiết bị rootless

### 17.1. Bắt đầu bằng câu hỏi “thiết bị nào, quyền nào?”

```mermaid
flowchart TD
    A["Ứng dụng rootless không mở được thiết bị"] --> B["Xác minh /dev path trên host của daemon"]
    B --> C["Xác minh thiết bị và driver hoạt động trên host"]
    C --> D["Kiểm tra owner/group/ACL của device và UID/GID mapping"]
    D --> E["Kiểm tra runtime mapping/driver/device plugin"]
    E --> F["Kiểm tra cgroup delegation, capabilities, seccomp, LSM"]
    F --> G{"Có thể cấp quyền tối thiểu mà vẫn giữ isolation?"}
    G -->|"Có"| H["Thử trong lab, chỉ cấp đúng device; đo lại"]
    G -->|"Không"| I["Node chuyên dụng / VM / managed device service hoặc thiết kế khác"]
```

### 17.2. Phân biệt thông báo lỗi

| Lỗi/hành vi | Giải thích có thể | Không nên vội làm |
|---|---|---|
| `No such file or directory` | Device node chưa được map hoặc chưa có trên host | Tạo device tùy ý, mount `/dev` toàn bộ |
| `Permission denied` | DAC/ACL/LSM hoặc user ID mapping | `chmod 666` hoặc tắt SELinux |
| `Operation not permitted` | Capability/cgroup/driver/ioctl không cho phép | Chạy `--privileged` đại trà |
| Device path thay đổi sau hotplug | udev hoặc thiết bị thay thế | Hardcode một path không có lifecycle |
| Container tạo được nhưng driver không load | Runtime toolkit/host driver version mismatch | Kết luận rootless luôn không hỗ trợ GPU |
| Một nhóm user dùng được, nhóm khác không | Host group/ACL, userns GID mapping hoặc session ACL | Thêm mọi user vào device group |

### 17.3. Bằng chứng tối thiểu

- Rootless daemon user/UID/GID.
- Device path, ownership, mode và ACL trên **host thật**.
- Mapping `/proc/self/uid_map` và `gid_map` của process liên quan.
- Docker/container runtime configuration có device mapping nào?
- Kernel driver và userspace libraries đúng version?
- SELinux/AppArmor audit logs, seccomp status và cgroup delegation.
- Result của functional test với dữ liệu giả trong lab.

Tác vụ này cần quyền truy cập và kỹ năng phù hợp. Việc **đọc ACL không tự cấp thêm quyền cho process**; nếu thiếu quyền để đọc evidence, báo `UNKNOWN` thay vì cấp đặc quyền tùy tiện.

## 18. Bảo vệ rootless Docker API và môi trường người dùng

### 18.1. Rootless daemon vẫn có quyền quản trị

Rootless Docker daemon thường dùng Unix socket trong `XDG_RUNTIME_DIR` của user (ví dụ `/run/user/<uid>/docker.sock`). User có thể điều khiển containers và dữ liệu dưới quyền daemon của mình.

Rủi ro nếu socket bị chia sẻ:

- Workload/agent không đáng tin có thể tạo hoặc thay đổi containers khác trong cùng daemon.
- Secrets và volumes của user bị lộ theo quyền daemon.
- Registry credentials có thể bị lạm dụng.
- Runners thuộc cùng user có thể ảnh hưởng nhau.

Vì vậy, **không mount rootless socket vào mọi container chỉ vì nó không phải rootful socket**. Quyền nhỏ hơn **không đồng nghĩa quyền không đáng kể**.

### 18.2. User service, runtime directory và phiên đăng nhập

Với Docker rootless chạy dưới user systemd service trong một số distro:

- Service có thể được quản lý qua `systemctl --user`.
- Runtime socket thường nằm trong user runtime directory.
- Việc daemon tiếp tục chạy khi logout có thể phụ thuộc user service/lingering configuration.
- Startup và log path có thể khác rootful system service.
- Một số environments không sử dụng systemd user services.

Ví dụ **chỉ quan sát**:

```bash
systemctl --user status docker --no-pager
docker context ls
docker info --format '{{json .SecurityOptions}}'
```

Nếu `systemctl --user` không hoạt động, không tự bật lingering hoặc sửa user service trên production chỉ để thỏa ví dụ; xác định process manager và runbook thực tế.

### 18.3. Không cấp quyền host rộng để “bù” rootless

Các anti-pattern cần tránh:

- Mở rootless daemon API qua TCP không xác thực.
- Dùng host sysctl mở privileged ports toàn cục chỉ để tránh đổi reverse proxy.
- Gán file capabilities cho executable không được quản lý/protected.
- World-writable device nodes hoặc socket.
- Dùng `--privileged` và mount `/dev` toàn bộ.
- Tắt seccomp/LSM hoặc host firewall khi troubleshooting.
- Cho rootless user vào các nhóm host đặc quyền không liên quan nhu cầu.

Rootless bảo vệ chủ yếu nhờ **giữ đường quyền từ user tới host hẹp**. Mỗi lần mở quyền ở host để tương thích workload đều phải được xem như một thay đổi threat model.

## 19. Bài thực hành 1 — Xác minh Docker Engine có thực sự rootless

### 19.1. Điều kiện

Máy Linux lab đã có **rootless Docker Engine** hoặc môi trường lab quản lý rootless sẵn; không cần tự cài hoặc thay OS. Nếu chỉ có rootful Docker, vẫn có thể làm **phần quan sát**, nhưng **không kết luận kết quả là rootless** và không chạy tiếp các phép đo vốn được thiết kế cho rootless.

Không đọc file cấu hình không được cấp quyền, không thay Docker socket và không mở TCP API.

### 19.2. Thu thập thông tin

```bash
docker context ls
docker context show
docker version
docker info --format 'Name={{.Name}} SecurityOptions={{json .SecurityOptions}}'
id
command -v rootlesskit
```

Nếu service dùng systemd user manager:

```bash
systemctl --user status docker --no-pager
```

### 19.3. Diễn giải

| Bằng chứng | Câu hỏi |
|---|---|
| Docker context/endpoint | CLI đang nói chuyện với daemon nào? |
| `SecurityOptions` | Có dấu hiệu `rootless` do server báo không? |
| Client/server version | Có phân biệt Docker CLI version và Engine server version không? |
| `id` | User tại shell client có phải user chạy daemon không? |
| RootlessKit executable | Thành phần có sẵn không; **không đủ** để kết luận daemon đang dùng |
| User service | Daemon do systemd user quản lý hay runtime khác? |

**Quan trọng:** Docker Desktop/remote context có thể kết nối tới Linux daemon khác host shell. Khi cần kết luận, đối chiếu **daemon host**, không chỉ tìm RootlessKit executable ở máy client.

**Kết quả đạt:** giải thích được ít nhất hai bằng chứng hỗ trợ rootless và một giới hạn của phép đo.

## 20. Bài thực hành 2 — Publish HTTP trên cổng cao, không cấp root

### 20.1. Chuẩn bị

Dùng rootless Docker Engine trên **máy lab**, với cổng host 18080 chưa bị chiếm và image BusyBox có sẵn. Chỉ bind loopback; không mở firewall hoặc quản trị host.

### 20.2. Khởi tạo container

```bash
docker run -d --rm \
  --name rootless-port-lab \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  -p 127.0.0.1:18080:8080 \
  busybox:1.36 \
  sh -c 'mkdir -p /tmp/site; echo rootless-hello > /tmp/site/index.html; exec httpd -f -p 8080 -h /tmp/site'
```

Đây là ví dụ dùng BusyBox `httpd` applet; nếu image/build không cung cấp applet, container có thể thoát — khi đó ghi nhận tính tương thích image, không suy ra rootless network bị lỗi.

### 20.3. Quan sát kết quả

```bash
docker ps --filter name=rootless-port-lab
docker port rootless-port-lab
docker logs rootless-port-lab
curl -fsS http://127.0.0.1:18080/
ss -ltnp
```

Dự kiến request thành công trả `rootless-hello`; kết quả phụ thuộc container đã chạy, network backend hoạt động và port chưa bị chiếm. Trên remote Docker context, `curl` ở laptop local **không tự truy cập loopback của remote daemon host**. Chỉ thử trên đúng host, hoặc qua SSH tunneling được phép.

### 20.4. Diễn giải

- Port **8080** là nơi app lắng nghe trong container.
- Port **18080** là host-side published port.
- `127.0.0.1` hạn chế phạm vi bind theo cơ chế engine/backend.
- Không có bước nào yêu cầu process host bind cổng 80.
- `CapEff` và `NoNewPrivs` là lớp khác với khả năng port forwarding.

### 20.5. Dọn dẹp

```bash
docker stop rootless-port-lab
```

Nếu container đã tự thoát, lệnh có thể báo không tìm thấy container; không cần tạo lại chỉ để dọn. Tránh dùng các lệnh `docker system prune` vì có thể xóa tài sản lab khác.

## 21. Bài thực hành 3 — Phân tích privileged port mà không thay quyền host

### 21.1. Đọc chính sách cổng

Trên **Linux daemon host** đã xác minh rootless:

```bash
sysctl net.ipv4.ip_unprivileged_port_start
ss -ltnp
command -v rootlesskit
```

Tùy platform, không có sysctl/tool/RootlessKit ở path đoán trước. Ghi `N/A` hoặc `UNKNOWN` khi phù hợp.

Nếu có công cụ `getcap` và binary RootlessKit ở đúng đường dẫn đã xác nhận, có thể xem file capabilities bằng lệnh đọc:

```bash
# /usr/bin/rootlesskit chỉ là ví dụ; thay bằng executable path thực.
getcap /usr/bin/rootlesskit
```

Không dùng `setcap` hay `sysctl -w` trong bài thực hành này.

### 21.2. Phân tích ba phương án

Giả sử team muốn public HTTPS ở 443:

| Phương án | Ai bind host 443? | Thay đổi cần được phê duyệt |
|---|---|---|
| Reverse proxy/ingress quản lý ở host/edge | Proxy được platform quản lý | TLS/cert, ACL, firewall, upstream |
| Điều chỉnh cổng không đặc quyền trong host/netns | Rootless port forwarder sau khi policy đổi | Sysctl policy, impact tới các users/processes |
| Cấp bind capability cho helper RootlessKit | Executable/helper có file capability | Permission binary, package update, privilege review |

Bài tập yêu cầu so sánh **rủi ro và rollback** của mỗi phương án, không cần mở port 443 thật.

### 21.3. Câu hỏi

1. Nếu app trong container chạy UID 0 thì host-side helper tự bind 443 được không? **Không mặc định.**
2. Vì sao `--cap-add NET_BIND_SERVICE` cho container không nhất thiết giải quyết helper bên ngoài container?
3. Vì sao một thay đổi sysctl có thể ảnh hưởng **nhiều process** chứ không riêng app?
4. Cần ghi bằng chứng gì để kết luận port thấp bị chặn do policy chứ không phải port conflict?

## 22. Bài thực hành 4 — Phân biệt network namespace và khả năng egress

### 22.1. Lệnh trong container với network thông thường

Chạy trên rootless Docker **lab**:

```bash
docker run --rm busybox:1.36 sh -c \
  'echo default-network; ip addr; ip route; cat /proc/self/net/route'
```

`ip` applet hoặc `/proc` có thể có định dạng khác theo image/kernel. Không cần network scan; lệnh chỉ đọc interface/route bên trong container.

### 22.2. So sánh network none

```bash
docker run --rm --network none busybox:1.36 sh -c \
  'echo no-network; ip addr; ip route; cat /proc/self/net/route'
```

Quan sát và giải thích:

- Network namespace nào có interface ngoài loopback?
- Có default route hay không?
- Có thể suy ra Internet access chỉ từ route không? **Không**, còn firewall/DNS/proxy.
- Container có `--network none` có thực hiện HTTP egress bình thường không? Không có network interface thông thường để đi ra ngoài trong thiết kế chuẩn, trừ các kênh/thiết lập đặc thù được cấp.
- Một default route tồn tại có chứng minh ingress publish port không? Không.

### 22.3. Không dùng host-network để “sửa” phép thử

Nếu muốn đối chiếu `--network host`, chỉ làm trên lab, có sự chấp thuận và **không dùng kết quả để khẳng định** container rootless đã vào initial host network namespace.

Phép so sánh chặt cần xem namespace handles/process thực tế:

```bash
readlink /proc/self/ns/net
```

Với một Docker host phù hợp và quyền được cho phép, kiểm tra thêm namespace của process daemon/helper, đối chiếu với namespace host; không tự suy ra chúng giống nhau vì có chữ `host` trong CLI flag.

## 23. Bài thực hành 5 — Kiểm kê thiết bị và quyền truy cập mà không map thiết bị

### 23.1. Điều kiện

Chỉ chạy lệnh đọc trên Linux host lab; **không dùng `--device`, `--privileged`, `sudo chmod` hoặc sửa udev rules**.

```bash
id
ls -l /dev/null /dev/zero /dev/urandom
ls -l /dev/fuse /dev/net/tun
ls -ld /dev/dri
ls -l /dev/dri
ls -l /dev/kvm
```

Một số paths không tồn tại là bình thường: host không có GPU, TUN hoặc virtualization capability tương ứng. Ghi sự vắng mặt, đừng tạo device nodes để làm bài.

### 23.2. Bảng đánh giá

| Thiết bị | Host path tồn tại? | Owner/group/ACL | Mục đích nghiệp vụ | Rootless risks |
|---|---|---|---|---|
| `/dev/null` | Theo host | Thường cho phép rộng | Hệ thống/ứng dụng cơ bản | Mức thấp, vẫn kiểm tra image |
| `/dev/fuse` | Tùy kernel/distro | Tùy policy | Filesystem FUSE | Mount/LSM/userns/driver constraints |
| `/dev/net/tun` | Tùy host | Tùy policy | Tunnel interface | NET_ADMIN đúng namespace, host route access |
| `/dev/dri/renderD128` | Tùy GPU | Thường có group/ACL | Render/compute | Driver/ioctl/GPU isolation |
| `/dev/kvm` | Tùy host | Tùy group/ACL | Ảo hóa | Kernel virtualization attack surface |

Dữ liệu trong bảng là **gợi ý**, không thay số liệu host thực tế.

### 23.3. Câu hỏi

1. Device node tồn tại có chứng minh rootless container được phép dùng nó không?
2. Vì sao UID/GID mapping có thể làm permission trong container khác host?
3. Vì sao mount tất cả `/dev` vào container web là anti-pattern?
4. Nếu ứng dụng chỉ cần GPU compute, cần hỏi gì về driver/runtime/device plugin trước khi cấp quyền?
5. Nếu không thể cấp tối thiểu, còn phương án node/VM/service nào phù hợp?

## 24. Bài thực hành 6 — Thiết kế phương án thay thế cho workload không tương thích

### 24.1. Tình huống A — Web API cần TLS 443

**Yêu cầu:** dịch vụ phải phục vụ HTTPS public, Docker Engine chạy rootless dưới account được quản lý, app lắng nghe 8080.

Thiết kế được ưu tiên:

1. Dùng rootless container published trên **port cao** và bind loopback/backend interface phù hợp.
2. Dùng reverse proxy/ingress do platform quản lý để phục vụ 443.
3. Chỉ cho proxy truy cập backend; không expose backend không cần thiết.
4. TLS keys nằm trong secret store hoặc nơi được phép, không bake vào image.
5. Giám sát access logs, request IDs, latency và forward headers.
6. Không đưa Docker socket vào proxy hoặc app.
7. Kiểm chứng real source IP và IPv4/IPv6 theo backend.

### 24.2. Tình huống B — Job cần GPU

**Yêu cầu:** xử lý dữ liệu sử dụng GPU trên node chia sẻ với các workloads khác.

Câu hỏi cần giải quyết:

- Driver và toolkit đã được vendor xác nhận hỗ trợ rootless/version chưa?
- Có thể cấp đúng render/device resources qua ACL/driver thay vì `/dev` toàn bộ?
- Container có cần kernel capabilities không? Nếu cần, trong user namespace nào?
- Data privacy và GPU memory isolation có phù hợp tenant trust boundary không?
- Có cần tách node GPU riêng hoặc dùng managed GPU service không?
- Làm sao audit device use và thu hồi quyền khi job kết thúc?

### 24.3. Tình huống C — VPN muốn thay route host

**Yêu cầu:** container rootless chạy VPN, định cấu hình route trên **initial host network namespace**.

Điều cần phát hiện: rootless container không mặc định có đặc quyền thay host route, dù có thể tạo tunnel/interface trong namespace phù hợp nếu được cấp device/capability và driver hỗ trợ.

Phương án an toàn hơn tùy yêu cầu: vận hành VPN ở **host/network control plane được quản lý** với quyền riêng, sau đó cung cấp network policy/interface cần thiết cho workload. Không cấp `--privileged` cho app chỉ để thay host route.

### 24.4. Nộp kết quả

Với mỗi tình huống, viết:

| Thuộc tính | Cần nêu |
|---|---|
| Functional requirement | Port/network/device nào thực sự cần |
| Threat boundary | Ai có thể truy cập/kiểm soát tài nguyên |
| Rootless constraint | Permission/kernel/backend nào gây giới hạn |
| Proposed architecture | Proxy, volume/device/service/node pool phù hợp |
| Compensating controls | IAM, firewall, LSM, ACL, audit, sandbox |
| Validation | Functional test, permission negative test, logs |
| Residual risk | Điều nào chưa loại trừ |
| Owner and rollback | Ai triển khai và cách khôi phục |

## 25. Mô hình đe dọa và ưu tiên kiểm soát

### 25.1. Các đường rủi ro không biến mất khi rootless

| Đường rủi ro | Rootless giảm điều gì? | Kiểm soát còn cần |
|---|---|---|
| App RCE → đọc Secret volume | Không tự chặn dữ liệu user được phép đọc | Least-privilege secrets, mount scope, rotation |
| Client → Docker API socket | Giảm quyền host của daemon so với rootful | Unix socket permissions, API authorization, audit |
| App → kernel vulnerability | Có thể thay tiền đề quyền, không tạo kernel mới | Kernel patch, seccomp, LSM, sandbox nếu cần |
| Public ingress → workload | Không tự tạo WAF/TLS/auth | Reverse proxy, network ACL, mTLS, monitoring |
| Outbound → API/cloud resources | Không giới hạn credential/API verbs | Egress policy, workload identity, RBAC/IAM |
| GPU/device misuse | Giảm khả năng cấp host privilege tùy mô hình | Device permissions, driver hardening, node isolation |
| DoS CPU/memory/ports | Không tự giới hạn mọi resource | Cgroups khi được delegated, quotas, telemetry |
| Supply-chain compromise | Không tự xác minh image/digest | Image scanning, SBOM, provenance, registry permissions |

### 25.2. Ưu tiên theo chức năng và tài sản

Một web service không dùng host devices thường có thể vận hành rootless với port cao và reverse proxy. Một workload muốn trực tiếp thao tác networking host/GPU/USB đòi hỏi threat model kỹ hơn. Hãy phân nhóm:

1. **Dễ triển khai rootless:** web backend, batch jobs, xử lý file không cần quyền host.
2. **Cần kiểm thử mạng:** gateway, UDP-heavy, VPN, network appliances, high-throughput services.
3. **Cần kiểm thử thiết bị:** GPU, FUSE application, capture/video, KVM/USB.
4. **Cần cô lập mạnh hơn hoặc thiết kế lại:** code không tin cậy muốn đầy đủ host devices, tenant khác mức tin cậy chia sẻ cùng driver hoặc daemon, workload đòi host-root networking.

Đừng dùng kết luận “không thể chạy rootless” khi nguyên nhân chỉ là port 80; cũng đừng ép chạy rootless khi phải mở hàng loạt đặc quyền host và mất mục tiêu bảo mật ban đầu.

## 26. Kiểm tra production readiness

### 26.1. Network readiness

| Kiểm soát | Bằng chứng cần có |
|---|---|
| Rootless thực sự được bật | Daemon security options, user service/runtime state |
| Backend/driver xác định | Runtime networking và port driver version/config |
| Ingress bind đúng interface | Host listener, port mapping, firewall/network ACL |
| Privileged-port design | Reverse proxy hoặc exception được phê duyệt |
| TLS/AuthN/AuthZ | Proxy/ingress và backend identity policy |
| Source IP | Kiểm thử source IP/forwarded headers đúng vị trí |
| DNS/egress | Kết nối registry/internal APIs được phép, chặn đích không cần |
| UDP/IPv6 | Tests theo giao thức thực tế của ứng dụng |
| Runtime performance | Latency/throughput/CPU đo trên workload |
| Availability | Health checks, restart/user-service lifecycle, port conflicts |

### 26.2. Device readiness

| Kiểm soát | Bằng chứng cần có |
|---|---|
| Device cần thiết đã xác định | Resource requirement rõ ràng |
| Host permission phù hợp | UID/GID mapping, ACL, udev lifecycle |
| Runtime/driver support | Vendor compatibility, kernel/modules, toolkit version |
| Quyền không quá rộng | Device path, groups, LSM, seccomp/capabilities |
| Cgroup delegation | Controller nào có hiệu lực trên rootless |
| Multi-tenant safety | Node segregation hoặc sandbox nếu cần |
| Monitoring | Device usage, errors, workload attribution |
| Recovery | Driver/runtime rollback, node replacement |

### 26.3. Quản trị daemon API và supply chain

- Rootless socket không world-writable, không đưa vào app không cần.
- Users/CI jobs được tách trust boundary và credentials.
- Image lấy từ registry được duyệt, pin digest nếu policy yêu cầu.
- Build secrets, SBOM, CVE scanning và artifact provenance được kiểm soát.
- Rootless daemon/user service và host kernel/runtime có patch lifecycle.
- Logs và incident runbook có thể xác định container ID, image digest, endpoint, network backend và device.
- Exceptions cho privileged-port/sysctl/device có owner, time limit và security review.

## 27. Giám sát, cảnh báo và ứng phó sự cố

### 27.1. Những tín hiệu vận hành/bảo mật nên theo dõi

| Tín hiệu | Nguồn | Nguyên nhân cần phân biệt |
|---|---|---|
| Rootless port forward process bất ngờ lắng nghe interface rộng | `ss`, daemon events, host audit | Deploy hợp lệ hay config drift |
| Rootless socket bị chia sẻ thêm với user/workload | File permissions, mounts, process audit | Ngoại lệ hay rủi ro API misuse |
| High-port backend đột nhiên exposed public | Firewall/proxy config, network tests | Reverse proxy change hay bind mistake |
| Source IP/app logs thay đổi sau nâng driver | Access logs, runtime config, release diff | Forwarding path thay đổi |
| DNS/UDP/IPv6 lỗi sau VPN/host networking update | App/network telemetry | Route, resolver, backend compatibility |
| Device permission bị nới rộng | udev/ACL audit, configuration drift | Workaround không được duyệt |
| Container yêu cầu `--privileged` hoặc map `/dev` rộng | Runtime/admission/config review | Requirement mới hay regression |
| GPU/driver crash, device DoS | Host/driver logs, resource metrics | Compatibility, workload bug hoặc lạm dụng |
| Host port threshold sysctl hoặc RootlessKit file capabilities đổi | Config audit, binary inventory | Thay đổi quyền host có phê duyệt không |
| Runtime/kernel/security policy bất ngờ bị tắt | Host audit, patch/config tool | Sửa lỗi tạm hay dấu hiệu compromise |

### 27.2. Quy trình phản ứng theo loại rủi ro

```mermaid
flowchart TD
    A["Cảnh báo mạng/device trong rootless"] --> B["Xác định user daemon, host, image digest, runtime và thời điểm"]
    B --> C["Thu logs, listeners, network driver, device ACL/LSM và API activity"]
    C --> D{"Có dấu hiệu xâm nhập hay chỉ compatibility?"}
    D -->|"Compatibility"| E["Review yêu cầu chức năng, sửa nhỏ nhất trên lab"]
    D -->|"Nghi xâm nhập"| F["Cô lập workload/host theo IR runbook, bảo toàn bằng chứng"]
    F --> G["Kiểm tra secrets, rootless socket, host user data, registry và network egress"]
    E --> H["Regression tests và least-privilege validation"]
    G --> I["Thu hồi credential, vá root cause, khôi phục trusted state"]
    I --> H
    H --> J["Ghi exception, owner, monitoring và follow-up"]
```

Nếu nghi kernel/host bị chiếm, không coi việc daemon là rootless đã chứng minh toàn bộ node còn đáng tin. Kiểm tra nguồn chứng cứ ngoài node và cân nhắc thay host/rotate credentials theo mức nghi ngờ thực tế.

### 27.3. Một bản ghi sự cố cần có gì?

```text
Asset/daemon host:       <asset id>
Rootless daemon owner:   <user principal, not secret>
Docker context:          <context type>
Runtime/backend:         <versions and network/port drivers>
Container/Image digest:  <IDs, digest>
Network issue:           <ingress/egress/UDP/DNS/IPv6/source IP>
Host port and bind IP:   <port and interface>
Device issue:            <path/driver/permissions, if relevant>
Linux namespace:         <which namespace was observed>
Observed event/time:     <UTC timestamp>
Expected behavior:       <approved requirement>
Identity and secrets:    <redacted references only>
Evidence:                <logs, audit, command outputs>
Hypothesis:              <what is not yet proved>
Fix/revalidation:        <test and result>
Owner/exceptions:        <approvals and expiry>
```

Không đưa private key, registry credential hay nguyên secret vào case report.

## 28. Những nhầm lẫn thường gặp

| Nhận định thiếu/sai | Diễn giải chính xác |
|---|---|
| “Dockerfile có `USER app` nghĩa đang dùng rootless Docker.” | Non-root app không chứng minh daemon rootless. |
| “Rootless có kernel riêng.” | Linux container truyền thống vẫn dùng kernel host chạy runtime. |
| “Root bên trong container có thể bind mọi host port.” | Host-side forwarding cần quyền theo host/netns policy; userns root khác host root. |
| “`--cap-add NET_BIND_SERVICE` luôn sửa lỗi `-p 80`.” | Capability trong container không tự cấp cho RootlessKit port forwarder. |
| “Có port 8080 trong image tức tự publish 8080.” | `EXPOSE` là metadata, ingress cần runtime mapping. |
| “Rootless không có mạng.” | Rootless thường hỗ trợ egress/port forwarding qua backend, có giới hạn cụ thể. |
| “Không publish port nghĩa không thể exfiltrate.” | Egress vẫn có thể hoạt động, cần policy/credential controls. |
| “Rootless luôn chậm hơn N lần.” | Hiệu năng phụ thuộc backend, kernel, workload và cách đo. |
| “Source IP trong app log luôn là IP client thật.” | Port forward/proxy/NAT có thể thay source IP; phải kiểm chứng. |
| “`--network host` rootless tương đương initial host network namespace.” | Với một số triển khai nó chỉ dùng network namespace của rootless engine/RootlessKit. |
| “Ping thất bại tức HTTPS thất bại.” | ICMP capability khác với TCP reachability. |
| “Không thấy IPv6 tức rootless không bao giờ hỗ trợ IPv6.” | Phụ thuộc backend/version/config, phải thử riêng. |
| “`--device` tự cấp quyền mở mọi host device.” | Còn DAC, ACL, userns, LSM, cgroups và driver. |
| “`--privileged` rootless biến container thành host root.” | Không; nó có thể mở rộng quyền trong phạm vi runtime nhưng không tự cấp root host. |
| “GPU support chỉ cần thấy device trong container.” | Cần host driver/toolkit/ACL/mapping và functional test. |
| “FUSE engine dùng được tức mọi FUSE app trong container đều chạy.” | Storage driver của engine và application device access khác nhau. |
| “Có `CAP_NET_ADMIN` trong container thì sửa được route host.” | Capability bị giới hạn theo namespace và các điều kiện khác. |
| “Bật rootless là không cần bảo vệ API socket.” | Socket vẫn quản lý workloads/data của daemon user. |
| “Kubernetes `runAsNonRoot` làm node runtime rootless.” | Chỉ yêu cầu danh tính process Pod; runtime node là lớp khác. |
| “Không chạy được rootless thì chỉ còn cách dùng rootful privileged.” | Có thể dùng reverse proxy, node tách, device service hoặc đổi kiến trúc. |

## 29. Checklist tự đánh giá

Chỉ đánh dấu khi bạn có thể **giải thích bằng cơ chế và bằng chứng thực tế**:

- [ ] Tôi phân biệt container non-root, userns-remap và rootless daemon.
- [ ] Tôi biết rootless user namespace không tự cấp CAP_NET_ADMIN/host root.
- [ ] Tôi mô tả được egress và ingress qua rootless networking backend.
- [ ] Tôi biết RootlessKit/`slirp4netns` chỉ là những thành phần tùy cấu hình/version.
- [ ] Tôi hiểu host port và container port là hai ranh giới khác nhau.
- [ ] Tôi giải thích được nguyên nhân host ports dưới 1024 có thể bị từ chối.
- [ ] Tôi nêu được ba phương án an toàn để phục vụ cổng 80/443.
- [ ] Tôi biết tại sao thay host sysctl hoặc cấp file capability cần review.
- [ ] Tôi không dùng `--privileged` hay host network mode để chữa mọi lỗi port.
- [ ] Tôi kiểm chứng được port cao trên loopback bằng rootless Docker lab.
- [ ] Tôi biết cách kiểm chứng source IP/forwarded headers.
- [ ] Tôi phân biệt lỗi DNS, egress, ingress, UDP, IPv6 và ICMP.
- [ ] Tôi biết đọc interface/route trong namespace của container.
- [ ] Tôi biết thiết bị host cần DAC/ACL/LSM/cgroup/driver ngoài `--device`.
- [ ] Tôi phân tích được trường hợp GPU, FUSE, TUN và KVM trên rootless.
- [ ] Tôi không làm world-writable device nodes hoặc daemon socket.
- [ ] Tôi phân biệt Kubernetes Pod non-root với node rootless runtime.
- [ ] Tôi ghi được threat model và rủi ro còn lại khi thêm ngoại lệ phần cứng.
- [ ] Tôi biết cách thu thập evidence cho network/device issue mà không gây outage.
- [ ] Tôi liên hệ rootless với image provenance, secrets, RBAC/IAM và runtime monitoring.
- [ ] Tôi hoàn thành tối thiểu hai lab, gồm bước đọc, đầu ra, diễn giải và giới hạn phép thử.

## 30. Câu hỏi ôn tập có đáp án ngắn

1. **Rootless Docker khác `USER app` ở đâu?** Rootless giảm quyền daemon/runtime với host; `USER app` chỉ đặt danh tính process ứng dụng.
2. **Rootless có tách kernel không?** Không với Linux container truyền thống; vẫn dùng chung kernel của daemon host.
3. **Vì sao rootless thường cần RootlessKit hoặc backend networking?** User thường không thể cấu hình host bridge/NAT/route như daemon rootful, nên cần cơ chế namespace/userspace forwarding.
4. **Vì sao `-p 80:8080` có thể fail?** Rootless forwarding process phải bind host port thấp và có thể không có quyền theo privileged-port policy.
5. **`--cap-add NET_BIND_SERVICE` có đảm bảo sửa host port 80 không?** Không; capability trong container không mặc định cấp cho host-side forwarder.
6. **Có nên đặt `net.ipv4.ip_unprivileged_port_start=0` cho mọi host?** Không; thay đổi phạm vi quyền bind, cần threat model và change control.
7. **Cách triển khai HTTPS 443 với app rootless 8080 hợp lý?** Reverse proxy/ingress được quản lý bind 443, chuyển tới backend cổng cao/loopback, hạn chế network và bảo vệ TLS.
8. **Không publish port nghĩa không có egress?** Không; app vẫn có thể gửi outbound nếu network/credentials cho phép.
9. **Vì sao logs có thể mất IP client thật?** Userspace forwarding/NAT/proxy có thể thay địa chỉ nguồn; cần ghép logs và test backend.
10. **`--network host` rootless luôn vào host netns?** Không; ở một số triển khai namespace của RootlessKit khác host initial namespace.
11. **Ping thất bại có chứng minh TCP không hoạt động?** Không; ICMP/raw socket có điều kiện riêng.
12. **Vì sao `--device /dev/dri/...` có thể thất bại?** Host user permissions, UID/GID mapping, LSM, cgroup, driver hoặc runtime integration không phù hợp.
13. **FUSE storage driver rootless có chứng minh container app FUSE hoạt động không?** Không; hai đường use case có quyền/device mount khác nhau.
14. **TUN/TAP có thể đổi route host mặc định từ container rootless?** Không; CAP_NET_ADMIN trong container namespace không tự có hiệu lực trên host initial namespace.
15. **Kubernetes `runAsNonRoot` có đồng nghĩa container runtime rootless không?** Không, nó kiểm soát danh tính process.
16. **Nếu app GPU không thể chạy với quyền tối thiểu, nên làm gì?** Đánh giá managed device service, node/VM tách biệt, policy exception và residual risk.
17. **Rootless Docker socket có thể đưa vào app web không?** Không nên; socket vẫn quản lý workload/tài sản của daemon user.
18. **Khi debug port forwarding, cần xác minh ba điều gì trước?** Context/daemon thật, app listener/container port và host-side published port/bind address.
19. **Tại sao một lỗi GPU không tự kết luận thiếu capability?** Có thể do driver mismatch, device path, ACL, mapping, cgroup hoặc LSM.
20. **Mức an toàn của rootless nên đo bằng gì?** Bằng các ranh giới quyền đã giảm, những ngoại lệ host cần mở và kiểm chứng chức năng/giám sát theo threat model.

## 31. Tài liệu tham khảo và kết luận

Tham khảo tài liệu chính thức theo **phiên bản Docker, RootlessKit, slirp4netns, Podman, Linux kernel và phần cứng đang sử dụng**. Không áp một lệnh cấu hình cụ thể nếu distro/feature/network driver đã thay đổi.

- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): cấu hình và hạn chế của Docker rootless, các vấn đề với cổng và môi trường.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): quyền daemon/socket và mô hình bảo mật.
- [Docker Docs — Docker networking](https://docs.docker.com/engine/network/): port publishing, network drivers và các nguyên tắc network.
- [Docker Docs — Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): ý nghĩa host port, container port và bind address.
- [Docker CLI — docker run](https://docs.docker.com/reference/cli/docker/container/run/): `-p`, `--network`, `--device`, security/resource flags.
- [RootlessKit](https://github.com/rootless-containers/rootlesskit): kiến trúc network/user namespaces, network và port drivers.
- [slirp4netns](https://github.com/rootless-containers/slirp4netns): userspace networking cho network namespace không đặc quyền.
- [Podman — Rootless containers](https://docs.podman.io/en/latest/markdown/podman.1.html): mô hình rootless và các khác biệt CLI/runtime.
- [Linux manual — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): UID/GID mapping và quyền trong user namespace.
- [Linux manual — network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html): tách biệt network stack và interface.
- [Linux kernel — IP sysctl](https://docs.kernel.org/networking/ip-sysctl.html): `ip_unprivileged_port_start` và các tham số mạng khác.
- [Linux manual — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): `CAP_NET_BIND_SERVICE`, `CAP_NET_ADMIN` và phạm vi capabilities.
- [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/): tài liệu triển khai GPU containers và các điều kiện rootless/version.
- [Kubernetes — User Namespaces](https://kubernetes.io/docs/concepts/workloads/pods/user-namespaces/): phân biệt user namespace của Pod với node runtime.
- [Kubernetes — Device Plugins](https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/device-plugins/): cấp thiết bị cho Pod và mô hình plugin.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): giới hạn đặc quyền Pod/node.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): bảo vệ container suốt vòng đời.

**Kết luận:** chế độ rootless không phải “rootful nhưng đổi một cờ” mà là **thay đổi ranh giới đặc quyền và đường đi của mạng/thiết bị**. Nhiều ứng dụng web và batch jobs có thể dùng cổng cao, network forwarding và không cần host device; trong khi gateway, VPN, GPU, FUSE, KVM hoặc device-heavy workloads cần kiểm tra backend, user namespace, DAC/ACL, cgroups, kernel/driver và kiến trúc. Khi gặp giới hạn, hãy theo chuỗi **nhu cầu chức năng → host/network/device resource → tiến trình nào cần quyền → quyền đó ở namespace nào → phương án tối thiểu → kiểm chứng → rủi ro còn lại**, thay vì mở đặc quyền host toàn cục. Kết hợp rootless với image/registry security, bảo vệ secrets, Linux privileges, chính sách Kubernetes, runtime telemetry và incident response để đạt phòng thủ nhiều lớp trong DEVSECOPS_CONTAINER_SECURITY.
