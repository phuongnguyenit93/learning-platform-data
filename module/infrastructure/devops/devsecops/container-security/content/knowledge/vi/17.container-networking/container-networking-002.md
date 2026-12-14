# Cổng ứng dụng, EXPOSE và cổng thực sự được công bố

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Mạng container  
> **Chủ đề:** Cổng ứng dụng, EXPOSE và cổng thực sự được công bố  
>
> **Tình huống mở đầu:** Image chứa `EXPOSE 8080`, ứng dụng lắng nghe cổng 8080, nhưng nhóm vận hành không chạy `docker run -p`. Đội phát triển kết luận “ứng dụng hoàn toàn không truy cập được từ bên ngoài”. Trong một môi trường khác, image không có `EXPOSE` nhưng người vận hành lại dùng `-p 0.0.0.0:8080:8080` và máy chủ đã có địa chỉ công khai. Ai đúng? **Câu trả lời phụ thuộc process thực lắng nghe địa chỉ nào, network namespace/driver, host port mapping, đường định tuyến, firewall, IPv4/IPv6 và nơi client thực sự đứng.**

## 1. Mục tiêu học tập và ranh giới an toàn

Bài này làm rõ ba câu hỏi **không thể thay thế nhau**:

1. **Ứng dụng thật sự lắng nghe gì?** Một tiến trình mở TCP/UDP socket, bind vào `127.0.0.1`, `0.0.0.0`, `::1`, `::` hay một IP cụ thể trong network namespace.
2. **Image khai báo gì?** Lệnh Dockerfile `EXPOSE` mô tả cổng dự kiến cho runtime/đọc tài liệu và có thể tác động `docker run -P`, nhưng không tự mở listener hay public host port.
3. **Nền tảng thực sự công bố gì, tới ai?** Docker `-p`/Compose `ports`, Kubernetes Service/NodePort/LoadBalancer, Ingress/Gateway, host network, port-forward, reverse proxy, firewall và cloud routing mới xác định nơi có thể kết nối.

Sau bài học, người học có thể:

- Phân biệt application port, container port, host/published port, port/protocol pair và địa chỉ bind.
- Giải thích vì sao `EXPOSE` không tự chạy server, không tự tạo NAT, không tự bảo vệ hoặc công bố cổng.
- Phân tích `-p HOST_IP:HOST_PORT:CONTAINER_PORT/PROTOCOL`, `-P`, `--expose` và tác động lên Docker bridge.
- Đọc `docker ps`, `docker port`, `docker inspect`, `docker image inspect` và `ss` mà không nhầm metadata với reachability.
- Xác định khác biệt giữa `127.0.0.1` và `0.0.0.0` ở **hai network namespaces** khác nhau.
- Đánh giá IPv4/IPv6, TCP/UDP, NAT, direct routing, bridge network, host networking và rootless/desktop variants.
- Phân biệt Compose `expose` và `ports`; hiểu service-to-service access không bắt buộc host publishing.
- Phân biệt Kubernetes `containerPort`, `hostPort`, `hostNetwork`, Service `port`/`targetPort`/`nodePort` và Ingress/Gateway.
- Lập đường kiểm chứng từ **process listener → container/pod IP → proxy/NAT/service → host/node/LB → client**.
- Thực hiện positive/negative connectivity tests **từ đúng vantage point**, tránh kết luận từ mỗi `curl localhost`.
- Thiết kế least-exposure: backend internal-only, admin port loopback hoặc private access, public frontend qua proxy có TLS/authentication.
- Liên hệ với registry/image signing, SBOM, secrets, Kubernetes NetworkPolicy, runtime monitoring và incident response.
- Thực hành tám lab an toàn, có lựa chọn tabletop khi không có Docker/cluster được cấp quyền.

Bài thuộc module **DEVSECOPS_CONTAINER_SECURITY**, xây dựng tư duy bảo mật container xuyên suốt build, phân phối và runtime. Port exposure chỉ là một lớp: một service “không công khai” vẫn có thể có CVE hoặc bị truy cập từ network nội bộ; một image đã ký vẫn có thể bị triển khai sai với port mapping quá rộng.

**An toàn thực hành:** Các lệnh tạo container hoặc mở listener chỉ được chạy trên **máy ảo lab/namespace/registry được cấp phép**, không trên Internet-facing host hoặc production. Các địa chỉ `192.0.2.0/24`, `198.51.100.0/24` và `203.0.113.0/24` (TEST-NET), cùng `example.invalid`, là dữ liệu minh họa. Không chạy port scan trên mạng không được cấp phép; không dùng một service nhạy cảm thực làm mục tiêu thử nghiệm.

## 2. Sáu khái niệm thường bị nhầm là “một cổng”

| Khái niệm | Ví dụ | Điều nó khẳng định | Điều nó **không** khẳng định |
|---|---|---|---|
| **Process listening socket** | `0.0.0.0:8080/tcp` | Process bind/listen IPv4 trên các interfaces trong namespace hiện tại | Host hoặc Internet có thể đến |
| **Dockerfile EXPOSE** | `EXPOSE 8080/tcp` | Metadata ý định dùng port | Process đang listen hay port được publish |
| **Docker container port** | `8080/tcp` | Đích dịch vụ trong namespace container | Bằng với host port |
| **Docker published host port** | `127.0.0.1:18080->8080/tcp` | Mapping trên host IP và port tới container target (với default bridge NAT) | Client từ Internet vào được |
| **Kubernetes containerPort** | `containerPort: 8080` | Khai báo port trong Pod spec để mô tả và hỗ trợ named ports | Tạo Service/host listener/firewall rule |
| **Kubernetes Service port** | `port: 80, targetPort: 8080` | Virtual service trên cluster/network implementation | Được public Internet nếu `ClusterIP` |
| **L7 route/proxy** | `https://api.example.invalid` → Service 80 | Routing theo host/path/TLS policy của gateway/proxy | Backend listener trực tiếp public |

Nói “port 8080 đã expose” mà không nói **ở đâu, giao thức nào và bằng cơ chế gì** là mô tả thiếu để đánh giá bảo mật.

### 2.1. Port number chỉ có nghĩa với protocol và network namespace

TCP/8080 và UDP/8080 là hai endpoints khác nhau. `127.0.0.1:8080` trong container là loopback của **container namespace**, không phải tự động là localhost của Docker host. Trên Kubernetes, các containers trong cùng Pod thường chia sẻ **một network namespace**, nên cùng `127.0.0.1` của Pod; hai Pods khác nhau không chia sẻ loopback.

### 2.2. “Reachable” cần nguồn truy cập

Một port có thể reachable từ:

- Chính process hoặc namespace chứa nó.
- Container khác trên cùng Docker user-defined bridge network.
- Docker host.
- Một Pod khác trong cluster.
- Một namespace/tenant khác.
- Một node trên mạng nội bộ.
- Internet qua host public IP/LoadBalancer/Ingress.

Phải xác định **source, destination, protocol, IP family, route và policy**. “Không thể kết nối từ laptop tôi” không chứng minh các nguồn khác cũng không thể.

## 3. Đường đi một TCP connection: từ client đến process

```mermaid
flowchart LR
    CLIENT["Client / vantage point"] --> ROUTE["DNS + routing + IPv4/IPv6"]
    ROUTE --> EDGE["Edge firewall / cloud SG / load balancer"]
    EDGE --> HOST["Host IP:published port hoặc node/LB entrypoint"]
    HOST --> MAP["NAT/proxy/service routing"]
    MAP --> CONTAINER["Container/Pod IP:target port"]
    CONTAINER --> LISTEN{"Process LISTEN on reachable address/protocol?"}
    LISTEN -->|"Có, policy allow"| APP["Application accepts connection"]
    LISTEN -->|"Không hoặc bị chặn"| FAIL["Timeout / reset / refused / deny"]
```

Đường đi này là **mô hình tổng quát**: Docker bridge thường NAT/DNAT hoặc proxy; Kubernetes có Service proxy/dataplane (iptables/IPVS/eBPF tùy CNI); Gateway/Ingress có L7 proxy; host networking không cần ánh xạ container→host theo kiểu bridge. Các đường có thể đi qua nhiều/nhiều ít lớp khác nhau.

### 3.1. Ba kiểm tra tối thiểu

1. **Listener exists?** Trên container/Pod namespace có service bind đúng IP, port, protocol?
2. **Reachability path exists?** Có map/Service/route/forward và network policy tương ứng không?
3. **Client authorized?** Host firewall, cloud ACL/SG, Kubernetes NetworkPolicy, TLS/authn/authz và application controls có cho phép kết nối/hành động không?

### 3.2. Một test thành công là minh chứng có đường đi, không phải chứng minh mọi đường đều mở

Nếu `curl http://127.0.0.1:18080` trên Docker host thành công, ta chỉ biết host loopback tới published mapping đó hoạt động. Nó không chứng minh port reachable từ Internet. Muốn đánh giá Internet exposure, phải kiểm **đúng IP công khai, routing/firewall và test từ một nguồn bên ngoài được cho phép**.

### 3.3. Một test thất bại cũng không chứng minh service kín hoàn toàn

Timeout có thể do route, ACL, host-based firewall, proxy, DNS, app không accept, IPv6 mismatch hoặc target không listen. Một đường thất bại chưa loại trừ đường khác (nội bộ, node-local, VPN hoặc IPv6).

## 4. Ứng dụng phải thực sự bind và listen

### 4.1. TCP listening socket

Ví dụ Python server **chỉ để minh họa**:

```bash
# LAB-ONLY: chạy trong VM/namespace cô lập, không phải production.
python3 -m http.server 8080 --bind 127.0.0.1
```

Process sẽ cố lắng nghe TCP/8080 trên **loopback của namespace mà Python đang chạy**. Khi chạy trong một Docker container bridge, `127.0.0.1` là loopback **nội bộ container**; Docker publishing tới container IP thường **không** chuyển vào loopback-only listener này.

Thay `--bind 0.0.0.0` trong một **container lab** để listener chấp nhận trên các IPv4 interfaces của namespace, nhưng chỉ khi đã cấu hình host publishing an toàn; **0.0.0.0 không đồng nghĩa Internet public**, còn phụ thuộc các lớp khác.

### 4.2. Những địa chỉ cần hiểu

| Bind address trong container/Pod | Ý nghĩa | Tác động với Docker bridge `-p` |
|---|---|---|
| `127.0.0.1` | IPv4 loopback nội bộ namespace | Thường không nhận được traffic được DNAT tới container IP |
| `0.0.0.0` | Tất cả IPv4 interfaces trong namespace | Có thể nhận traffic từ published mapping nếu policy allow |
| `<container-ip>` | Chỉ interface/IP cụ thể | Có thể nhận nếu mapping tới đúng IP; dễ lỗi khi IP đổi |
| `::1` | IPv6 loopback nội bộ | Không tự nhận IPv4 DNAT |
| `::` | Các IPv6 addresses trong namespace | IPv4-mapped behavior phụ thuộc `IPV6_V6ONLY`/OS/runtime |
| `<host-ip>` | IP thuộc Docker host, không thuộc container bridge | Thường không bind được nếu container không sở hữu IP đó |

`0.0.0.0` là wildcard address dùng khi **bind**; nó không phải địa chỉ đích để client kết nối. Client phải dùng IP/hostname thật như `127.0.0.1`, container IP, node IP hoặc LB DNS.

### 4.3. Application configuration quan trọng hơn Dockerfile metadata

Ví dụ một application:

```yaml
# application.yaml - ví dụ cấu hình ứng dụng, không phải Kubernetes manifest
server:
  port: 8080
  bindAddress: 127.0.0.1
```

Dù Dockerfile có `EXPOSE 8080`, ứng dụng chỉ bind loopback trong bridge container thì `docker run -p 18080:8080` thường không tiếp cận được process. Phải kiểm log/actual listener và chỉnh đúng bind address theo threat model, không mở host port rộng để “chữa”.

### 4.4. UDP không có TCP LISTEN

UDP socket có bind/receive nhưng không có TCP `LISTEN` state theo cùng nghĩa. Lệnh `ss -lnt` chỉ quan sát TCP listeners, nên không dùng nó để kết luận cổng UDP/5353 không mở. Với UDP dùng `ss -lun` và kiểm application behavior/packet policy riêng.

### 4.5. TLS và HTTP là lớp khác

TCP/443 thường phục vụ HTTPS nhưng port number **không chứng minh** có TLS hoặc certificate hợp lệ. TCP/80 có thể phục vụ giao thức khác; TLS có thể terminate ở reverse proxy/LB, trong khi container chỉ nhận HTTP trên TCP/8080 qua mạng nội bộ. Audit endpoint phải bao gồm L7 config, không chỉ mapping.

## 5. Dockerfile `EXPOSE`: metadata, không phải host publishing

### 5.1. Cú pháp

```dockerfile
# Dockerfile minh họa, bỏ qua các chỉ thị build khác
EXPOSE 8080
EXPOSE 8443/tcp
EXPOSE 5353/udp
```

Theo Dockerfile reference, `EXPOSE <port> [<port>/<protocol>...]` chỉ **thông báo** runtime/consumer cổng dự định sử dụng. Không làm tiến trình mở socket và không có tác dụng tương đương `-p`. Nếu không khai protocol, mặc định là TCP.

### 5.2. `EXPOSE` không chấp nhận host mapping

Sai:

```dockerfile
EXPOSE 127.0.0.1:18080:8080
EXPOSE 18080:8080
```

Đúng:

```dockerfile
EXPOSE 8080/tcp
```

Host binding nằm ở **runtime orchestration** (Docker `-p`/Compose `ports`/K8s Service...), không ở Dockerfile.

### 5.3. `EXPOSE` không bắt buộc để publish

Ngay cả khi image không có `EXPOSE 8080`, Docker vẫn cho phép mapping tường minh:

```bash
# LAB-ONLY: chỉ trên VM được phép, listener trong container phải chạy thật.
docker run --rm -p 127.0.0.1:18080:8080 \
  registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
```

Docker sẽ tạo mapping, **không tự khởi chạy server** nếu entrypoint không làm việc đó. Không dùng ví dụ với repository/digest placeholder để chạy thật.

### 5.4. `EXPOSE` cũng không phải firewall rule

Một process ở container IP:8080 có thể reachable từ Docker host hoặc peers trên cùng bridge network ngay cả khi không có `EXPOSE`, miễn listener/routing/policy cho phép. `EXPOSE` không tạo default-deny/allow security policy. Muốn hạn chế, cần network isolation, host firewalls và application auth.

## 6. `EXPOSE` có ý nghĩa gì với `docker run -P`?

### 6.1. `-P` khác `-p`

- `-P` / `--publish-all`: publish **các exposed ports** từ image metadata hoặc `docker run --expose`, Docker tự chọn host ports khả dụng.
- `-p` / `--publish`: publish **cổng đích được chỉ định tường minh**, không cần `EXPOSE` metadata.

Ví dụ nếu image khai:

```dockerfile
EXPOSE 8080/tcp
EXPOSE 5353/udp
```

thì chạy `docker run -P ...` có thể tạo hai host mappings ngẫu nhiên, **mỗi cặp protocol/port có mapping riêng**. Không tự giả host port là 8080 hoặc 5353.

### 6.2. `--expose` ở runtime

```bash
# LAB-ONLY: đánh dấu port metadata runtime, không host-publish khi thiếu -P/-p.
docker run --rm --expose 9090 \
  registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
```

`--expose` bổ sung danh sách exposed ports trong container config, **không** mở host firewall mapping. Với `-P`, metadata này có thể được publish động.

### 6.3. Vì sao `-P` không phải tùy chọn tốt cho production?

Dynamic host port khó quản trị inventory, kiểm firewall, change approval và monitoring. Nó cũng có thể publish **nhiều cổng được EXPOSE mà không cần thiết** (admin/metrics/debug), tùy image. Trong production ưu tiên declaration tường minh và kiểm toàn bộ host bindings.

### 6.4. Đừng suy số cổng public chỉ từ số dòng EXPOSE

Image có thể `EXPOSE 8080 9090` nhưng runtime chỉ publish `127.0.0.1:18080:8080`; hoặc image không EXPOSE gì mà runtime publish `0.0.0.0:18080:8080`. **Chính runtime mapping và đường route** quyết định exposure, không phải Dockerfile.

## 7. Một Dockerfile ví dụ và ba kiểu chạy khác nhau

### 7.1. Image đơn giản

```dockerfile
# Giả định image nền có binary /app/server và user không phải root.
FROM registry.example.invalid/base/minimal@sha256:<PINNED_BASE_DIGEST>
USER 10001
WORKDIR /app
COPY --chown=10001:10001 server /app/server
EXPOSE 8080/tcp
ENTRYPOINT ["/app/server"]
```

Đây là **sơ đồ Dockerfile**, không build nguyên văn vì digest/binary giả; phục vụ phân tích về metadata. Binary `server` có thể dùng biến `APP_BIND` hoặc cờ host tùy app.

### 7.2. Không publish host port

```bash
# Chỉ chạy trong Docker lab, với image thật được phê duyệt.
docker run --rm --network lab-backend \
  registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
```

Kết quả kỳ vọng với Docker user-defined bridge thông thường:

- Có thể truy cập từ các containers cùng network nếu app bind IP phù hợp.
- Docker host có thể truy cập container IP theo cấu hình bridge/host phù hợp.
- Không có `-p` nên không tạo host published mapping cho Internet.
- **Không được kết luận tuyệt đối không thể truy cập từ nơi khác** nếu daemon dùng routed mode/direct routing, network đặc biệt hoặc người quản trị đã cấu hình bridge/firewall khác mặc định.

### 7.3. Chỉ publish vào loopback host

```bash
docker run --rm -p 127.0.0.1:18080:8080/tcp \
  registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
```

Trên Docker Engine mới và cấu hình bridge NAT thường, chỉ client trên **Docker host** dùng `127.0.0.1:18080` có đường publish này. Caveat quan trọng: **Docker Engine cũ hơn 28.0.0** có lịch sử tình huống host trên cùng L2 segment có thể truy cập ports publish về localhost; cập nhật engine và kiểm actual network/firewall trước khi dựa vào loopback cho secrets.

### 7.4. Publish ra tất cả host interfaces

```bash
# DANGEROUS trên host có public IP: chỉ phân tích, không chạy ở production.
docker run --rm -p 18080:8080 \
  registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
```

Nếu không chỉ định host IP, Docker thường bind trên **all host addresses** (IPv4 `0.0.0.0` và IPv6 tùy bridge/daemon config). Đây có thể là công bố service ra mạng ngoài, tùy firewall/routing/cloud ACL; không nên dùng cho admin/debug/database port.

### 7.5. So sánh

| Runtime | Mapping host | Internal reachability | External exposure |
|---|---|---|---|
| Không `-p` | Không có host published mapping | Cùng network/host theo driver | Thường không external theo bridge mặc định; có ngoại lệ |
| `-p 127.0.0.1:18080:8080` | Host IPv4 loopback | Vẫn có thể truy cập trực tiếp container IP nội bộ | Thường chỉ local published mapping, cần xét version/routing |
| `-p 18080:8080` | All interfaces theo default | Vẫn có internal access | Có thể public nếu host IP routable và policy allow |
| `-P` | Dynamic host ports từ exposed metadata | Vẫn có internal access | Có thể nhiều ports public ngoài ý định |

## 8. Cú pháp `docker run -p` và bảo mật địa chỉ bind

### 8.1. Các hình thức phổ biến

```bash
# IPv4 loopback: host 18080 -> container TCP 8080
-p 127.0.0.1:18080:8080/tcp

# Host private interface/IP cụ thể: 192.0.2.10:18080 -> 8080
-p 192.0.2.10:18080:8080/tcp

# Không chỉ định host IP (thường all interfaces)
-p 18080:8080

# UDP: host 15353 -> container UDP 5353
-p 127.0.0.1:15353:5353/udp

# Explicit IPv6 loopback, dùng dấu ngoặc cho host address
-p '[::1]:18080:8080/tcp'
```

Các dòng trên chỉ là **fragments của tùy chọn lệnh**, không phải script chạy độc lập. Phải dùng host IP thực sở hữu bởi host khi áp dụng và kiểm IPv6 support. Định dạng IPv6 brackets có thể được shell/CLI xử lý khác, nên xác minh bằng `docker run --help` trên bản runtime đang dùng.

### 8.2. Đừng nhầm thứ tự

`-p HOST_PORT:CONTAINER_PORT`, ví dụ `-p 18080:8080` nghĩa host 18080 đi tới container 8080 — **không phải** container đổi listener sang port 18080. App vẫn phải bind port 8080.

### 8.3. Nếu ứng dụng nghe TCP/8081 nhưng Docker publish 8080

`-p 18080:8080` không tự chuyển traffic sang 8081. Nếu backend thật chỉ listen 8081, mapping cần sửa thành `-p 127.0.0.1:18080:8081` hoặc app listener config chỉnh đúng. Đừng thêm `EXPOSE 8081` rồi kỳ vọng mapping `-p ...:8080` tự sửa.

### 8.4. Port collision

Hai containers trên Docker bridge có thể đều listen 8080 **trong namespaces riêng**, nhưng không thể đồng thời bind **cùng host IP:host port:protocol** nếu không có cơ chế proxy/port allocation phù hợp. Docker sẽ báo lỗi khi published host port bị chiếm. `EXPOSE 8080` không gây host port collision.

### 8.5. Host IP riêng không luôn tuyệt đối cô lập theo NIC

Docker docs nêu trong `nat` mode nếu host có IP forwarding, một port publish vào host IP cụ thể có thể được truy cập qua interface khác bằng routing tới địa chỉ host đó. Đừng dựa **duy nhất** vào bind một private IP để phân tách tenants; kết hợp firewall/security groups và test từ relevant network vantage points.

## 9. Đọc bằng chứng: image metadata, container config và socket thực

### 9.1. Image `ExposedPorts`

```bash
# READ-ONLY với image lab được phép.
docker image inspect \
  --format '{{json .Config.ExposedPorts}}' \
  registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
```

Ví dụ:

```json
{"8080/tcp":{}}
```

Đây là **image metadata**, không chứng minh process đang listen hoặc host port đã publish.

### 9.2. Docker container port binding

```bash
# READ-ONLY, thay tên bằng container lab tồn tại.
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port lab-api
docker inspect --format '{{json .HostConfig.PortBindings}}' lab-api
docker inspect --format '{{json .NetworkSettings.Ports}}' lab-api
```

Có thể quan sát:

```text
8080/tcp
127.0.0.1:18080->8080/tcp
0.0.0.0:18080->8080/tcp
[::]:18080->8080/tcp
```

- `8080/tcp` đơn lẻ thường chỉ cho biết exposed port; **không có host binding**.
- `127.0.0.1:18080->8080/tcp` là host mapping.
- `0.0.0.0:18080->8080/tcp` cần coi có khả năng reachable qua IPv4 host interfaces.
- IPv6 binding và NAT/proxy behavior phải kiểm riêng.
- `NetworkSettings.Ports` có thể có `null` cho exposed port chưa publish.

### 9.3. Socket inside namespace

```bash
# LAB-ONLY: chỉ chạy trên container mà bạn được phép exec; cần ss có sẵn.
docker exec lab-api ss -lntup
```

`ss` trong container xem listeners trong namespace; `ss` trên host xem host sockets. Docker NAT có thể tạo published mapping **không cần một userspace process lắng nghe host port**, nên `ss -lnt` trên host **không đủ** để loại trừ Docker `-p`. Kết hợp với Docker inspect, rules/dataplane và connectivity test.

### 9.4. Kết luận audit bằng ba nguồn

```text
Image intended exposure:
  Config.ExposedPorts = {"8080/tcp":{}}

Runtime mapping:
  NetworkSettings.Ports = {"8080/tcp":[{"HostIp":"127.0.0.1","HostPort":"18080"}]}

Actual socket:
  app listens on 0.0.0.0:8080/tcp inside container namespace

Inference:
  Local host mapping is configured and listener exists.
  Verify with a local authorized connection; do not infer Internet reachability.
```

Các trường minh họa, không phải kết quả đo thật. Ghi version Docker/network driver/host IP family để hỗ trợ đánh giá.

## 10. IPv4, IPv6 và lỗi “tôi chỉ mở localhost”

### 10.1. Loopback IPv4 khác IPv6

`127.0.0.1` là IPv4 loopback; `::1` là IPv6 loopback. Một mapping chỉ bind `127.0.0.1` không tự khẳng định đã có hoặc đã khóa hết IPv6. Với host dual-stack, cần kiểm:

- `docker port` và `docker inspect` cho từng protocol/address family.
- Docker bridge có IPv6 enabled/routed không.
- Host firewall IPv4 **và IPv6**.
- Applications bind `::` với `IPV6_V6ONLY` bằng gì.
- Gateway/load balancer có AAAA DNS records hoặc IPv6 listener không.

### 10.2. Mặc định `-p 18080:8080` có thể publish cả hai families

Docker docs cho biết khi bỏ host IP, Engine thường publish tới **tất cả host addresses**, IPv4 `0.0.0.0` và IPv6 `[::]`, tùy network driver/daemon. Với bridge chỉ IPv4 và `--userland-proxy=true`, các kết nối từ IPv6 host address có thể được proxy tới IPv4 container address. Vì vậy chỉ kiểm IPv4 `127.0.0.1` là không đủ.

### 10.3. DNS chỉ là một con đường khám phá

Một service không có public DNS record vẫn có thể được truy cập qua public IP và port nếu routing/firewall cho phép. Ngược lại, DNS trỏ public IP không đảm bảo listener/host mapping hoạt động. Đánh giá cả DNS A/AAAA, IP bindings, LB listeners và firewalls.

### 10.4. Khi nào cần publish cả `127.0.0.1` và `::1`?

Nếu yêu cầu “admin endpoint chỉ localhost” trên Docker host dual-stack, có thể tường minh hai bindings loopback:

```bash
# LAB-ONLY, với image/port thực và Docker Engine hiện hành được kiểm.
docker run --rm \
  -p 127.0.0.1:18080:8080/tcp \
  -p '[::1]:18080:8080/tcp' \
  registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
```

Việc hai mappings cùng trỏ container port có thể phụ thuộc host IPv6/bridge/proxy support. Nếu không cần IPv6 local, có thể chỉ bind IPv4 và **verify absence của IPv6 publishing**; không áp dụng ví dụ một cách mù quáng.

### 10.5. Lịch sử localhost leak trước Docker Engine 28.0.0

Docker docs nêu trong versions **cũ hơn 28.0.0**, hosts nằm trên cùng L2 segment trong một số tình huống có thể truy cập ports được publish tới `127.0.0.1`. Do đó “127.0.0.1 chỉ host” có caveat bảo mật theo version. Khi dùng loopback cho admin/API nhạy cảm:

1. Kiểm Docker Engine version, cập nhật bản an toàn.
2. Kiểm host/kernel/NAT forwarding configuration.
3. Thêm authentication/authorization và phù hợp TLS/reverse-proxy.
4. Nếu cần, dùng UNIX domain socket hoặc private network đường dẫn được kiểm soát thay vì tin hoàn toàn loopback.
5. Kiểm test từ một thiết bị cùng L2 **được phép** khi security review yêu cầu.

## 11. Docker bridge: không publish host vẫn có internal access

### 11.1. Docker bridge model

Trên Linux Docker Engine, bridge network thông thường tạo network namespace cho containers, virtual Ethernet interfaces và network bridge. Docker có thể thiết lập NAT/firewall rules cho host publishing và egress.

```mermaid
flowchart TD
    C1["Container API\n172.20.0.10:8080"] --> BR["User-defined bridge: backend-net"]
    C2["Container worker\n172.20.0.11"] --> BR
    BR --> HOST["Docker host"]
    HOST --> NAT["Optional -p 127.0.0.1:18080:8080"]
    NAT --> LOCAL["Host client 127.0.0.1:18080"]
    BR --> PEER["Bridge peer access without -p"]
    HOST --> ROUTE["Routing / firewall / direct-route policy"]
```

Ở default user-defined bridge, containers thuộc cùng network có thể truy cập listening services bằng container IP/alias/service name **không cần Dockerfile EXPOSE hay `-p`**. Đây là lý do database có thể để internal-only nhưng vẫn phục vụ API.

### 11.2. Docker networks không tự là tenant boundary tuyệt đối

Nếu nhiều workloads không liên quan cùng tham gia một bridge network, chúng có thể trao đổi với nhau theo driver policy, dù không có host port. Tránh mạng mặc định chung cho tất cả app tiers; tạo networks riêng cho frontend/backend và chỉ kết nối những containers thật sự cần.

### 11.3. User-defined bridge và default bridge

User-defined bridge có built-in service-name DNS và các khả năng quản lý khác; default `bridge` có semantics khác. Không đưa ra quyết định security chỉ dựa vào tên network: kiểm **membership, driver, isolation options, host routing và firewall**.

### 11.4. Nguồn truy cập nội bộ cần nằm trong threat model

- Một container bị RCE trên cùng bridge có thể thử truy cập database/metrics của peers.
- Container với Docker socket có thể thao tác daemon và mở rộng reachability.
- Host có thể truy cập container IP trên Linux bridge theo mặc định.
- Container gắn vào nhiều networks có thể nối các trust zones theo các ràng buộc đã cấp.
- Một proxy container có thể làm cổng nội bộ trở thành public dù database không `-p` trực tiếp.

### 11.5. Đừng nhầm “không có host publishing” với “không có ingress”

“Không publish host port” chỉ loại bỏ **một kiểu đường truy cập**. Còn đường service-to-service, host-to-container, overlay, VPN, direct route, reverse proxy và host network. Phải kiểm từng đường liên quan.

## 12. Direct routing, gateway modes và trường hợp ngoài default NAT

### 12.1. Vì sao cần biết?

Docker Engine hỗ trợ bridge gateway modes như `nat`, `routed`, `nat-unprotected` và `isolated` trong những cấu hình phù hợp. Với direct routing, remote hosts có thể có đường tới **container IP** thay vì host-published IP/port.

### 12.2. Ý nghĩa khái quát của modes

| Mode/thiết lập | Ý nghĩa chính theo Docker docs | Rủi ro nếu giả định sai |
|---|---|---|
| `nat` (thông dụng) | NAT/masquerading với published ports, firewall rules | Host port có thể public khi bỏ bind IP |
| `routed` | Không NAT cho published ports, giữ firewall rule cho published container ports | Remote route tới container IP; host port mapping behavior khác |
| `nat-unprotected` | Cho direct route tới cả **unpublished** ports trong network phù hợp | Không publish vẫn có thể reachable qua routing |
| `isolated` | Network nội bộ biệt lập theo cấu hình gateway mode | Không có nghĩa app tự được auth, phải xem network setup |
| `allow-direct-routing`/trusted interfaces | Tùy network setting cho direct routing | Một port được publish vào host IP hạn chế chưa chắc là ranh giới cuối |

**Không** coi các mode có cùng semantics trên mọi Docker versions; xem cấu hình daemon, network driver options và route/firewall thực.

### 12.3. Ví dụ bảng reasoning

```text
Image:
  EXPOSE 8080
Application:
  LISTEN 0.0.0.0:8080 inside container
Docker:
  no -p on container
Network:
  gateway_mode_ipv4 = nat-unprotected
External:
  has route to container subnet; host firewall permits
```

Kết luận: có thể **truy cập trực tiếp container IP:8080** dù không có `-p`. Đó là lý do audit phải kiểm network driver/gateway mode/direct routing chứ không chỉ `docker port`.

### 12.4. Trong `routed` mode, `HostPort` có thể không còn ý nghĩa như NAT

Port mapping có thể chỉ định những container ports được phép route, trong khi không dùng host port NAT truyền thống. Khi inspect, không tự quy đổi mọi dòng thành `HOST:PORT→CONTAINER:PORT`; cần hiểu mode và địa chỉ được route.

### 12.5. Không khuyên cấu hình gateway modes trong lab thiếu quyền

Đổi Docker daemon network settings hoặc bridge gateway modes có thể ảnh hưởng toàn host containers. Các labs của bài dùng tabletop/read-only inspect; mọi thay đổi daemon phải nằm trong VM lab do người quản trị kiểm soát.

## 13. Docker host networking, `--network none` và rootless variants

### 13.1. `--network host` làm mất ranh giới port mapping

Trên Docker Engine Linux, khi container dùng host network, nó chia sẻ network namespace/stack của host, không có container IP riêng theo bridge. Một app bind `0.0.0.0:8080` sẽ trực tiếp dùng các host interfaces/port 8080 tùy quyền/cấu hình. `-p`, `-P` thường **bị bỏ qua và Docker cảnh báo** trong host mode.

```bash
# Chỉ minh họa, không chạy trên host công cộng:
docker run --rm --network host \
  registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
```

**Đặc biệt nguy hiểm** nếu host có public IP và app vô tình bind all interfaces; Dockerfile `EXPOSE` không quyết định điều gì ở đây.

### 13.2. Docker Desktop host network khác Linux native

Docker Desktop có host networking support trong các phiên bản/cấu hình cụ thể, có giới hạn layer/feature theo nền tảng. Docker Desktop còn có Linux VM và forwarding layer, nên không suy trực tiếp host socket behavior từ một Linux bare-metal Engine. Khi đánh giá, ghi platform (Linux native / Desktop / rootless), version và network mode.

### 13.3. `--network none` không hoàn toàn tắt mọi hoạt động của process

`--network none` làm container không được gắn external networking theo Docker mode đó, nhưng loopback network namespace vẫn có thể tồn tại. Nó không bảo đảm không có trao đổi dữ liệu qua mounted volumes, host IPC, files hoặc các cơ chế khác nếu chúng được cấp.

### 13.4. Rootless Docker/Podman

Rootless networking có thể đi qua user-space forwarding như RootlessKit/pasta/slirp4netns tùy runtime. Host port semantics, privileged ports, rootless network backend và IPv6 support khác với rootful Engine. Đừng dùng cùng một lệnh `iptables` để chứng minh mọi rootless publish mappings; inspect runtime metadata và test từ đúng nguồn.

### 13.5. Docker-in-Docker và sidecars

Nested containers/daemon forwarding thêm ít nhất một lớp network khác. Một mapping được publish trong Docker-in-Docker service chưa chắc ở host thật; một shared-network namespace sidecar có thể mở listener trên cùng IP/ports mà application team không thấy khi chỉ xem main image.

## 14. Firewall, Docker NAT và cloud security controls

### 14.1. Host firewall không phải bằng chứng duy nhất

Docker quản lý networking rules của chính nó (thường iptables/nftables backend hoặc cơ chế tương ứng). Trên nhiều cấu hình, Docker-published ports có thể bypass kỳ vọng từ các `ufw` host rules do packet path/NAT/filter chains. Docker docs cảnh báo không dựa vào UFW rules như cơ chế duy nhất để chặn published ports.

### 14.2. Các lớp quyết định reachability

- Listener/protocol trong container namespace.
- Docker bridge/host network mode.
- Docker publish rules/DNAT/userland proxy/direct routing.
- Host packet filter and FORWARD chains/`DOCKER-USER` hoặc nftables equivalents.
- Node routing/IP forwarding.
- Cloud security group/firewall ACL.
- Perimeter/LB/ingress/controller policies.
- VPC/VPN/peering/overlay paths.
- Application TLS/authn/authz.

Một luật deny trên firewall cloud có thể chặn Internet nhưng vẫn cho same-host hoặc same-bridge access. Không dùng “cloud security group closed” để bỏ auth cho internal admin endpoints.

### 14.3. `DOCKER-USER` và packet translation

Với Docker iptables backend, `DOCKER-USER` chain thường dành cho user-defined filtering trước Docker's forward rules. Packet tới published ports có thể đã được DNAT, nên rule cần xem **địa chỉ/port sau NAT** hoặc conntrack original destination nếu chính sách dựa trên original host port. Nếu Docker sử dụng nftables backend hoặc phiên bản khác, áp rules theo **tài liệu chính xác cho backend**, không copy mù `iptables -I DOCKER-USER ...`.

### 14.4. Không tự chỉnh host iptables/nftables ở bài học

Các lab chỉ xem read-only thông tin nếu được host admin cấp quyền. Thay rule có thể cắt kết nối cluster, phá Docker networking hoặc tạo lỗ hổng. Bài nhấn mạnh **reproduce trong VM lab trước**, có change management và rollback.

### 14.5. Cloud LoadBalancer và “cổng thật được public”

Cần xác minh end-to-end:

```text
Public internet → cloud LB:443/TCP
  → security group allows only expected sources
  → reverse proxy:443 with TLS
  → backend Docker host/pod:8080
  → application 0.0.0.0:8080
```

Trong mô hình này, app port 8080 **có thể không được công khai trực tiếp**, nhưng dịch vụ ứng dụng **vẫn công khai qua LB:443**. Khái niệm “không có host -p 8080” không đồng nghĩa ứng dụng không public.

### 14.6. Negative test không dựa vào từ “firewall enabled”

Cần ghi IP address family, source network, destination, protocol/port, expected allow/deny và actual result. Kiểm từ nguồn hợp lệ ở bên ngoài mới có ý nghĩa với public exposure; test từ localhost không thay thế được.

## 15. Docker Compose: `expose` và `ports` là hai loại khai báo

### 15.1. `expose` mô tả cổng nội bộ

```yaml
services:
  db:
    image: registry.example.invalid/lab/db@sha256:<APPROVED_DIGEST>
    expose:
      - "5432"
    networks:
      - backend
networks:
  backend: {}
```

Trong Compose, `expose` ghi các container ports dự định phục vụ services được gắn mạng, **không publish ra host**. Các containers cùng network thường có thể giao tiếp với cổng dịch vụ **ngay cả khi không có `expose`**; nó không phải allowlist/firewall. Dockerfile `EXPOSE` metadata vẫn có thể hiện diện khi Compose không khai `expose`.

### 15.2. `ports` tạo host mapping

```yaml
services:
  api:
    image: registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
    ports:
      - "127.0.0.1:18080:8080"
```

Đây là host IPv4 loopback 18080 → container 8080/tcp trong Docker bridge setup thông dụng. Nếu ghi `"18080:8080"` không chỉ định host IP, default thường là tất cả host interfaces.

### 15.3. Dạng dài dễ review hơn

```yaml
services:
  api:
    image: registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
    ports:
      - target: 8080
        published: "18080"
        host_ip: 127.0.0.1
        protocol: tcp
        name: api-loopback
```

YAML là ví dụ, chưa thể chạy nguyên văn vì image digest giả. Dạng dài nêu rõ target/published/host_ip/protocol. Tùy Compose engine/network settings, hỗ trợ host_ip có thể khác; Compose có thể từ chối nếu engine không hỗ trợ mapping này.

### 15.4. Khi nào `ports` có thể gây lộ database?

```yaml
services:
  database:
    image: registry.example.invalid/lab/db@sha256:<APPROVED_DIGEST>
    ports:
      - "5432:5432"
```

Với host có external interface, cấu hình này có thể làm TCP/5432 reachable ngoài ý định, tùy firewall/routing. API cùng network có thể kết nối tới `database:5432` **không cần** database `ports`. Vì vậy đa số backends nội bộ **không nên publish host port**.

### 15.5. Quote strings để tránh YAML parsing pitfalls

Dùng `"127.0.0.1:18080:8080"` hoặc long syntax, đặc biệt khi có colon và ranges. `ports` và `expose` chỉ khai báo network behavior; không cấu hình TLS/authn cho app.

## 16. Compose network segmentation: frontend và backend

### 16.1. Ví dụ pattern an toàn hơn

```yaml
name: lab-stack
services:
  gateway:
    image: registry.example.invalid/lab/gateway@sha256:<GW_DIGEST>
    ports:
      - "127.0.0.1:18443:8443"
    networks:
      - frontend
      - backend

  api:
    image: registry.example.invalid/lab/api@sha256:<API_DIGEST>
    expose:
      - "8080"
    networks:
      - backend

  database:
    image: registry.example.invalid/lab/database@sha256:<DB_DIGEST>
    expose:
      - "5432"
    networks:
      - backend

networks:
  frontend: {}
  backend:
    internal: true
```

Đây là **mẫu review lab, không phải full production spec**. `internal: true` giúp tạo externally isolated network theo Compose/network driver semantics, nhưng gateway cũng thuộc backend network và có thể forward traffic vào API/database nếu cấu hình sai. Docker networks **không tự lọc L7 traffic giữa tất cả members**, và `expose` không tự giới hạn service-to-service access.

### 16.2. Phân tích đường đi

```mermaid
flowchart LR
    HOST["Docker host local client"] --> PUBLISH["127.0.0.1:18443 → gateway:8443"]
    PUBLISH --> GW["gateway container"]
    GW --> API["api:8080 on backend network"]
    API --> DB["database:5432 on backend network"]
    PEER["Compromised container on backend"] --> API
    PEER --> DB
    INTERNET["Internet client"] -.-> BLOCK["No intended direct gateway host mapping"]
```

Đường chấm “No intended direct gateway host mapping” chỉ nói về mapping được khai trong ví dụ, **không chứng minh Internet không truy cập được qua routing/proxy/firewall khác**. Security requirements cần kiểm thực tế.

### 16.3. Gợi ý tách tầng

Nếu gateway chỉ cần API mà không cần database, thiết kế networks sao cho **gateway không chung network trực tiếp với database**; ví dụ `edge`, `api-net`, `data-net` và chỉ API tham gia `data-net`. Mạng được tách chỉ có giá trị khi container membership không tạo đường vòng quá rộng.

### 16.4. Kiểm tra Compose runtime

```bash
# READ-ONLY trên Compose LAB; quyền đọc Docker daemon vẫn là đặc quyền.
docker compose ps
docker compose port gateway 8443
docker compose config --services
docker network inspect lab-stack_backend
```

`docker compose config` toàn bộ có thể làm lộ environment values/secrets trong cấu hình; ưu tiên `--services` và fields cần thiết. `docker compose port` cho biết mapping được cấu hình, chưa thay thế positive/negative reachability tests.

### 16.5. Internal network không tự ngăn host access trong mọi case

Network driver/daemon rules, direct routing, host mode và connected gateways ảnh hưởng exposure; đừng gọi `internal: true` là biện pháp thay TLS/auth hoặc threat modeling.

## 17. TCP và UDP: kiểm hai lần cho một port number

### 17.1. `EXPOSE` mặc định TCP

```dockerfile
EXPOSE 53
EXPOSE 53/udp
```

Tương ứng TCP/53 (mặc định) và UDP/53. Nếu ứng dụng chỉ nhận UDP/53, `EXPOSE 53` một mình không mô tả đúng giao thức.

### 17.2. Docker publish protocol cụ thể

```bash
# LAB-ONLY: chỉ khi service thật có UDP listener trên 5353.
docker run --rm -p 127.0.0.1:15353:5353/udp \
  registry.example.invalid/lab/udp-service@sha256:<APPROVED_DIGEST>
```

Không thể dùng một TCP `curl` để xác minh UDP service. Nếu cùng port number dùng cả TCP+UDP, cần hai mappings.

### 17.3. Một số ports không phản ánh giao thức ứng dụng

TCP/443 có thể là HTTPS, gRPC over TLS hoặc giao thức tùy biến. UDP/443 thường liên quan QUIC/HTTP3 nhưng không có gì bảo đảm chỉ dựa vào port. Audit L7/TLS termination, public endpoints và auth riêng.

### 17.4. UDP scan/test khó suy luận

UDP không thiết lập handshake như TCP. Một packet không có response không đủ chứng minh port đóng: app có thể im lặng với payload không hợp lệ, firewall drop hoặc ICMP bị lọc. Lab ưu tiên server/packet generator test hợp lệ, nội bộ và được cho phép.

## 18. Chẩn đoán kết nối thất bại theo thứ tự bằng chứng

### 18.1. Cây quyết định

```mermaid
flowchart TD
    TEST["Client cannot reach expected service"] --> SRC["Record source, dst IP, port, protocol, IPv4/IPv6"]
    SRC --> APP{"Actual listener in target namespace?"}
    APP -->|"Không"| FIXAPP["Check app startup/bind address/port"]
    APP -->|"Có"| MAP{"Expected mapping/Service/route exists?"}
    MAP -->|"Không"| FIXMAP["Review Docker -p / Compose ports / K8s Service"]
    MAP -->|"Có"| ACL{"Firewall/SG/NetworkPolicy/proxy permits?"}
    ACL -->|"Không"| REVIEW["Review rule minimally; do not open 0.0.0.0 blindly"]
    ACL -->|"Có"| L7{"TLS/auth/protocol/health correct?"}
    L7 -->|"Không"| APPFIX["Debug application/proxy config"]
    L7 -->|"Có"| OBS["Capture evidence, inspect NAT/route/conntrack as authorized"]
```

### 18.2. Các kiểu lỗi

| Triệu chứng | Nguyên nhân có thể | Kiểm an toàn |
|---|---|---|
| `Connection refused` | Không có listener/route đến IP:port bị reject | `ss` trong namespace, app logs |
| `Connection timed out` | Firewall drop, no route, LB health, protocol mismatch | Source/destination/path, ACL/SG |
| Host `localhost` OK, remote FAIL | Host loopback bind hoặc upstream ACL | Inspect `HostIp` và remote firewall |
| Remote OK nhưng host expected FAIL | Client dùng sai port/IP family; DNS khác | Inspect actual mapping/route |
| Docker `-p` có mà app không reachable | App bind 127.0.0.1 trong container | `ss -lntup` inside container |
| `docker ps` ghi `8080/tcp`, host không vào | Chưa có host publishing | `docker port`/inspect |
| Docker `-P` đổi port sau restart | Dynamic host binding | `docker port` thay vì hardcode |
| IPv4 works, IPv6 fails | Bind/AAAA/bridge/IPv6 routing mismatch | Kiểm cả families |
| TCP works, UDP fails | Chưa publish UDP hoặc app không bind UDP | `-p .../udp` + app UDP tests |
| Same bridge peer works, Internet fails | Không host publication hoặc ingress ACL | Tránh kết luận “app down” |
| Port publish all interfaces ngoài ý định | Bỏ `127.0.0.1`/explicit host IP | Fix Compose/Engine config và audit |

### 18.3. `ss`, `docker port` và `curl` có các bằng chứng khác nhau

- `ss`: listening sockets trong namespace đã quan sát.
- `docker port`: runtime host mapping.
- `curl`: một kết nối HTTP(S) từ một nguồn cụ thể, không đại diện TCP/UDP nói chung.
- `traceroute`/`ip route`: các chỉ dẫn routing, không xác thực app response.
- Firewall/LB audit logs: đường cho phép/chặn của dataplane, có thể thiếu data.

### 18.4. Không chạy nmap trên Internet để “xác minh”

Một port scan diện rộng có thể vi phạm phạm vi và gây ảnh hưởng dịch vụ. Trong lesson dùng **endpoint/vantage point do giảng viên cấp quyền** hoặc tabletop. Với production verification, phải có change approval, định nghĩa targets/rate/time window và log đủ an toàn.

## 19. Kubernetes containerPort là khai báo, không phải lệnh mở socket

### 19.1. Network namespace của Pod

Trong mô hình mạng Kubernetes thông thường, mỗi Pod có Pod IP và network namespace riêng; các container cùng Pod chia sẻ localhost/network namespace. Những Pods khác cần dùng Pod IP hoặc Service và chịu kiểm soát của CNI/network policies.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-review
  namespace: networking-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api-review
  template:
    metadata:
      labels:
        app: api-review
    spec:
      containers:
        - name: api
          image: registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
```

`containerPort: 8080` là thông tin mô tả port và có thể dùng làm named target port. Nó **không làm ứng dụng listen, không mở host port, không tạo Service và không hạn chế các cổng khác**.

### 19.2. Pod vẫn có thể nghe một cổng không khai báo

Nếu process thực bind `0.0.0.0:9090` trong Pod nhưng không khai `containerPort: 9090`, Pod IP:9090 vẫn có thể reachable từ các Pods khác khi routing/CNI policy cho phép. Vì vậy `containerPort` không phải danh sách các port được phép và không phải firewall.

### 19.3. Named port giúp Service mapping

```yaml
ports:
  - name: http
    containerPort: 8080
    protocol: TCP
```

Service có thể dùng `targetPort: http` để map tới named port. Nếu Service dùng số `targetPort: 8080`, việc khai `containerPort` không bắt buộc để traffic tới app đang listen.

### 19.4. Bind address vẫn là vấn đề chính

Nếu process trong Pod chỉ listen `127.0.0.1:8080`, sidecar cùng Pod có thể kết nối qua localhost nhưng Service từ Pod khác tới Pod IP:8080 thường không kết nối được. `containerPort` không tự sửa listener thành `0.0.0.0`.

### 19.5. Pod IP không tự public Internet

Mặc định, Pod IP phục vụ cluster networking; external routing tới Pod CIDR phụ thuộc VPC/VPN/direct routes, CNI, node firewall và các chính sách khác. Không kết luận Pod IP hoàn toàn kín chỉ vì nó không có public DNS.

## 20. Kubernetes Service: ClusterIP, NodePort, LoadBalancer

### 20.1. Service làm gì?

Một Service đưa ra endpoint ổn định và định tuyến đến các backend Pods dựa vào selectors/EndpointSlices. Nó không tự khởi chạy process hoặc chỉnh số port mà app bind. Mô hình Service không đồng nhất với Docker `-p`.

| Service type | Địa chỉ/port đối diện client | Tính công khai |
|---|---|---|
| `ClusterIP` (mặc định) | Cluster virtual IP / Service DNS + port | Không tự public Internet; reachable trong cluster theo network policy |
| `NodePort` | Node IP + nodePort | Có thể reachable từ mạng thấy Node IP khi ACL/firewall cho phép |
| `LoadBalancer` | IP/hostname của LB triển khai bởi cloud/provider/controller | Public hay internal phụ thuộc LB scheme/routing/SG |
| `ExternalName` | DNS CNAME tới tên khác | Không tạo proxy/host port mapping |
| Headless Service | Backend endpoints qua DNS, không virtual ClusterIP | Không tự tạo Internet route |

### 20.2. ClusterIP không phải authentication boundary

Service ClusterIP dùng trong mạng cluster, nơi các Pods có thể thử truy cập nếu không có NetworkPolicy hoặc cơ chế hạn chế khác. Kẻ tấn công có quyền thực thi trong một Pod khác có thể tận dụng các endpoints nội bộ. Cần xác định tenant/namespace trust boundaries, không coi `type: ClusterIP` là tường lửa.

### 20.3. NodePort tạo một lối vào qua Node IP

NodePort thường cấp port từ khoảng mặc định `30000–32767`; cluster có thể cấu hình range khác. Nó mở entrypoint trên Node IPs theo service dataplane, nhưng reachability thực phụ thuộc node address, route, kube-proxy/eBPF, host firewall, cloud ACL và Service health. Một NodePort không tự đồng nghĩa accessible từ mọi IP trên Internet, nhưng là **exposure cần review**.

### 20.4. LoadBalancer có thể public hoặc private

Có LB internet-facing, internal LB và controller triển khai theo nhiều kiểu. Ngay cả khi Service hiện một hostname trong status, vẫn phải kiểm listener, scheme, subnets, SGs, targets, TLS và route. Một internal LB có thể reachable qua VPN/peering dù không public Internet.

### 20.5. Có thể không có NodePort cho một LB

Nhiều LB Services mặc định cấp NodePort; Kubernetes hỗ trợ `allocateLoadBalancerNodePorts: false` cho implementations định tuyến trực tiếp tới Pods và có khả năng hỗ trợ. Không mặc định mọi `LoadBalancer` đều có NodePort. Kiểm cấu hình, actual dataplane và status.

## 21. Ba cổng của Kubernetes Service: port, targetPort, nodePort

### 21.1. ClusterIP ánh xạ cổng ở hai nơi

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api-service
  namespace: networking-lab
spec:
  type: ClusterIP
  selector:
    app: api-review
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
```

Giải thích:

- Client trong cluster gọi `api-service:80/TCP`.
- `port: 80` là Service frontend port.
- `targetPort: 8080` là backend Pod IP port.
- Process thật phải listen trên reachable Pod IP/port.
- Đây chưa phải công bố cổng TCP/80 trên host hoặc Internet.

### 21.2. NodePort thêm một cổng nữa

```yaml
spec:
  type: NodePort
  selector:
    app: api-review
  ports:
    - name: http
      port: 80
      targetPort: 8080
      nodePort: 31080
      protocol: TCP
```

```text
Authorized client -> NodeIP:31080/TCP
  -> Service frontend:80/TCP
  -> PodIP:8080/TCP
  -> Process listening on reachable Pod address:8080
```

Đừng gọi `31080` là “containerPort”, hoặc sửa `containerPort` thành `31080` chỉ vì NodePort dùng số đó.

### 21.3. Named targetPort cần named container port

```yaml
# Service ports fragment:
ports:
  - port: 80
    targetPort: http
    protocol: TCP
```

Khi `targetPort: http`, backing Pods cần khai port name `http` trỏ tới port đúng. Nếu backend Pod không khai đúng named port, việc Service lookup có thể không route như mong đợi.

### 21.4. Service không có ready endpoints

Service YAML có thể đúng, có ClusterIP và NodePort nhưng không có ready backend vì Pod selector sai, Pods chưa Ready hoặc EndpointSlices không phản ánh endpoints. Kiểm `kubectl get endpointslice`/`get pods -l ...`, không vội mở all-interfaces host firewall.

### 21.5. Port 443 không tự bật TLS

Service `port: 443` có thể chỉ forward plaintext HTTP từ proxy tới backend nếu TLS terminate ở LB. Cần phân biệt TLS termination, mTLS giữa hops và application auth, không suy security từ số port.

## 22. Ingress/Gateway: entrypoint public không nhất thiết là backend port

### 22.1. Mô hình L7 thường gặp

```mermaid
flowchart LR
    USER["External client"] --> DNS["api.example.invalid DNS"]
    DNS --> LB["Public LoadBalancer:443"]
    LB --> GATEWAY["Ingress/Gateway proxy\nTLS/auth/rate limits"]
    GATEWAY --> SVC["ClusterIP Service:80"]
    SVC --> POD["Pod IP:8080"]
    POD --> PROCESS["Process listening 0.0.0.0:8080"]
```

Ứng dụng vẫn được công bố cho bên ngoài **qua LB:443**, mặc dù backend `8080` không có NodePort/public host port trực tiếp. Một inventory chính xác phải ghi cả external entrypoint lẫn internal target mapping.

### 22.2. Ingress resource cần controller

Một Ingress YAML không tự vận hành reverse proxy. Cần Ingress controller thực sự hoạt động và route/status phù hợp. Gateway API cần GatewayClass/controller, Gateway listeners và Routes được chấp thuận/attached. Kiểm actual LB/proxy config, không chỉ spec.

### 22.3. TLS có thể chấm dứt ở proxy

Nếu TLS terminate tại edge, traffic proxy→backend có thể là plaintext theo thiết kế. Security review cần xác định liệu internal trust boundary yêu cầu TLS/mTLS, NetworkPolicy hoặc service mesh. HTTPS tại domain public không tự bảo đảm mọi hop đã mã hóa.

### 22.4. Cổng metrics/admin bị expose gián tiếp

Một backend có cổng debug/metrics 9090 vốn không host-published vẫn có thể bị public qua nhầm Ingress path hoặc Gateway route. Một đường public khác có thể bypass gateway policy nếu NodePort/hostPort còn mở.

### 22.5. App authorization không thể bỏ qua

WAF/TLS/rate limiting ở proxy giúp giảm rủi ro, nhưng code ứng dụng vẫn cần authn/authz, secret management và CVE remediation; cluster-internal clients có thể có đường gọi không qua proxy.

## 23. hostPort và hostNetwork: cổng có thể xuất hiện trên Node IP

### 23.1. hostPort không phải NodePort

```yaml
# Container spec fragment
ports:
  - name: metrics
    containerPort: 9090
    hostPort: 19090
    protocol: TCP
```

`hostPort` cấu hình mapping host port cho container qua CNI/runtime port mapping, gắn với Pod placement/node; khác Service NodePort do Kubernetes service dataplane quản lý. Nhiều Pods trên một node cùng yêu cầu hostPort/protocol có thể bị collision hoặc scheduling constraints.

### 23.2. hostNetwork dùng network namespace của node

```yaml
# Pod spec fragment, không deploy nguyên văn
spec:
  hostNetwork: true
  containers:
    - name: agent
      image: registry.example.invalid/lab/agent@sha256:<APPROVED_DIGEST>
      ports:
        - containerPort: 9100
```

Khi hostNetwork enabled, app có thể bind trực tiếp Node IP:9100 theo quyền/runtime. `containerPort` là metadata, không chặn process bind thêm cổng. Agent vô tình listen `0.0.0.0:9100` có thể mở endpoint trên host public IP dù không có Service.

### 23.3. NetworkPolicy và hostNetwork

Kubernetes docs mô tả NetworkPolicy behavior cho hostNetwork Pods là implementation-dependent; nhiều CNI không phân loại được lưu lượng hostNetwork Pods theo podSelector như Pod network thông thường. Không tin NetworkPolicy là lớp duy nhất bảo vệ hostNetwork workloads; dùng host firewall, node isolation và auth.

### 23.4. Tại sao hostNetwork/hostPort thường nên là exception?

- Có thể lộ cổng trên node public interfaces.
- Port collision và placement constraints.
- Khó review multi-node routing.
- Khác biệt giữa môi trường dev và production.
- Potential bypass traffic qua gateway/mesh.
- Node agents nhiều quyền hơn web service cần.

Chỉ bật khi có yêu cầu kỹ thuật của daemon/network agent đã review, với owner, source ACL và runtime port inventory.

## 24. kubectl port-forward: đường truy cập tạm thời có thể tạo exposure

### 24.1. Cách hoạt động

`kubectl port-forward` mở một local listening port trên **máy chạy kubectl** và chuyển traffic qua Kubernetes API/kubelet tới Pod hoặc đối tượng có Pod backend. Tài liệu kubectl quy định mặc định `--address localhost`; nó thử bind loopback IPv4/IPv6 khi phù hợp.

```bash
# LAB-ONLY: cần quyền RBAC và chỉ dùng cluster/namespace được cấp phép.
# Lệnh mở local listener, không chạy từ production/shared bastion tùy tiện.
kubectl -n networking-lab port-forward \
  service/api-service 18080:80
```

Theo ví dụ, `127.0.0.1:18080` là **localhost của máy chạy kubectl**, không phải localhost node hoặc Pod. `service/api-service` có thể map tới targetPort của backend selected Pod.

### 24.2. --address 0.0.0.0 có thể mở đường từ ngoài host

```bash
# KHÔNG CHẠY trên laptop/public/shared CI host; chỉ minh họa rủi ro:
kubectl -n networking-lab port-forward \
  --address 0.0.0.0 service/api-service 18080:80
```

Khi host interface/firewall cho phép, các clients từ mạng khác có thể kết nối tới cổng port-forward và từ đó đi tới Service vốn chỉ có ClusterIP. Đây là **đường công bố mới** nằm ngoài Service type.

### 24.3. RBAC cho port-forward

Quyền tạo phiên port-forward liên quan Kubernetes API subresource `pods/portforward`, subject to cluster RBAC/authorization. Kiểm người có quyền này, access tới kubeconfig, audit events, bastion access, lifecycle của phiên và phạm vi dùng. Không dùng `ClusterIP` để kết luận không có user nào có thể forward ra ngoài.

### 24.4. Không dùng port-forward thay production ingress

Nó phụ thuộc phiên kubectl và lifecycle của Pod; khi selected Pod ngừng hoặc kết nối API bị cắt, forward dừng. Nó không tự cung cấp TLS/auth, rate limiting, HA, WAF hoặc route governance như một production gateway.

### 24.5. Checklist debug an toàn

- Dùng `--address localhost`/`127.0.0.1` và high, unused local port.
- Không chọn `0.0.0.0` nếu không có approved, isolated network.
- Không forward admin/database/metrics nếu không có business need.
- Ghi requestor, source machine, namespace, target service/port và thời gian.
- Dừng port-forward khi xong.
- Không dùng shared runner với nhiều tenants để mở listener tới internal service.

## 25. NetworkPolicy: control traffic chứ không tạo listener hoặc Service

### 25.1. Pod vẫn có thể bị gọi qua port chưa khai

Kubernetes NetworkPolicy định nghĩa ingress/egress isolation dựa trên selectors/IP blocks/ports. Nó **không tạo listening process hoặc public IP**; nó chỉ giới hạn traffic phù hợp với CNI implementation. Nếu app listen TCP/8080 dù `containerPort` không khai, policy có thể cho/deny dựa vào actual destination port.

### 25.2. Default thường không cô lập

Nếu không có ingress NetworkPolicy chọn Pod, mặc định Pod thường non-isolated theo ingress. Một Pod trong namespace khác có thể kết nối nội bộ tới API/DB nếu route/CNI không chặn. Cần CNI có thực thi NetworkPolicy; chỉ tạo YAML object khi CNI không hỗ trợ sẽ không tạo filtering như mong đợi.

### 25.3. Ví dụ default-deny ingress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress
  namespace: networking-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
```

Chỉ là **file review**. `kubectl apply` policy này vào namespace thật có thể chặn ingress hợp lệ và gây outage. Trong lab, chỉ apply khi namespace cô lập đã được cấp phép và có rollback. Nó không tự chặn egress.

### 25.4. Chỉ frontend Pods được vào API TCP/8080

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-frontend
  namespace: networking-lab
spec:
  podSelector:
    matchLabels:
      app: api-review
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              access: frontend
      ports:
        - protocol: TCP
          port: 8080
```

Policy này cho ingress TCP/8080 từ selected peers trong cùng namespace theo semantics của `podSelector` ở đây, **không xác thực user** và không tạo LoadBalancer. Nếu NetworkPolicies khác cũng chọn API, các allow rules có thể cộng dồn, làm phạm vi lớn hơn mong đợi.

### 25.5. Egress cũng cần được xét

Nếu Pod client có egress isolation và API có ingress isolation, cả hai hướng phải cho phép kết nối. NetworkPolicy handling có thể không áp ngay lập tức lúc object mới được tạo tùy CNI, và các kết nối đang tồn tại có behavior implementation-specific. Không coi việc `kubectl get networkpolicy` cho thấy YAML là evidence đủ; cần positive/negative connectivity tests.

### 25.6. Các giới hạn cần nhớ

- Không thay application authn/authz.
- Không mặc định bảo vệ hostNetwork/node-local traffic giống Pod traffic.
- Không trực tiếp chặn loopback trong cùng Pod.
- Không thay TLS/mTLS hoặc L7 route filtering.
- Có thể bị ảnh hưởng bởi source NAT/LB implementations.
- Không nên dùng NetworkPolicy như cơ chế chứng minh admin endpoint không reachable từ mọi nơi nếu còn một port-forward hoặc NodePort.

## 26. Một ứng dụng có thể có nhiều đường public lẫn internal

### 26.1. Các đường phổ biến

```text
Public:
  Internet -> LB:443 -> Gateway -> Service:80 -> PodIP:8080

Internal:
  Worker Pod -> Service:80 -> PodIP:8080
  Sidecar in same Pod -> 127.0.0.1:8080

Administrative:
  Operator laptop -> port-forward local:18080 -> PodIP:8080
  Node IP:31080 -> NodePort -> PodIP:8080

Unexpected:
  Pod hostNetwork 0.0.0.0:9090 on public Node IP
  Proxy wildcard route -> metrics PodIP:9090
```

**Tất cả các đường có thể tồn tại cùng lúc.** Một Service ClusterIP không ngăn proxy/Gateway/port-forward/hostNetwork khác công bố ứng dụng.

### 26.2. Inventory theo entrypoint chứ không chỉ port metadata

Mỗi endpoint cần ghi:

| Trường | Ví dụ |
|---|---|
| Business service | payments-api |
| Public/internal/admin classification | Public via Gateway only |
| Entry point IP/DNS/port/protocol | `api.example.invalid:443/TCP` |
| Client source zones | Internet with WAF/auth |
| Frontend proxy/LB | Gateway listener HTTPS |
| Kubernetes Service | `payments:80/TCP` |
| Actual Pod listener | `0.0.0.0:8080/TCP` |
| Side channel | Debug port 9090 disabled |
| Security control | TLS, auth, NetworkPolicy, no NodePort |
| Evidence time | UTC test timestamp |
| Owner + change approval | Product/Platform Security |

### 26.3. Chú ý TLS termination

Một Gateway HTTPS/443 có thể forward HTTP/8080 bên trong. Nếu threat model yêu cầu mã hóa mọi hop, dùng mTLS/service mesh/HTTP backend TLS với policy đúng. Số port 443 **không tự chứng minh** backend bảo mật.

### 26.4. Public IP không đồng nghĩa public access và ngược lại

Một LoadBalancer có external hostname nhưng security group chặn Internet; một host không có public IPv4 nhưng có IPv6 routable hoặc reverse proxy/port-forward ra ngoài. Muốn kết luận, phải đối chiếu **tất cả address families và đường đi**, kiểm nguồn được cấp quyền.

### 26.5. Monitoring phát hiện public exposure mới

Theo dõi changes của Docker `PortBindings`, Compose `ports`, Kubernetes Service types/NodePorts, Ingress/Gateway routes, LB listeners, Pod `hostPort`/`hostNetwork`, port-forward audit events, và các firewall/security-group rules. Hệ thống kiểm soát nên cảnh báo khi admin/metrics/db xuất hiện trên public edge.

## 27. Thiết kế cổng theo nguyên tắc ít công bố nhất

### 27.1. Quyết định “ai cần kết nối?”

| Port role | Ví dụ | Nên reachable từ đâu? | Bảo vệ bổ sung |
|---|---|---|---|
| Public frontend | Gateway HTTPS/443 | Internet nếu business yêu cầu | TLS, auth, rate limit/WAF, audit |
| Backend API | TCP/8080 | Gateway và các service callers được phép | NetworkPolicy/mTLS/auth |
| Database | TCP/5432 | App/backup operators được phép qua private network | DB auth/TLS, không publish host |
| Metrics | TCP/9090 | Prometheus/monitoring only | Auth, network isolation |
| Debug/admin | TCP/9229, 5005, 6060 | Tắt ở prod hoặc approved bastion loopback | Strong auth, short lifetime, audit |
| Health | TCP/8081 | Kubelet/proxy và monitoring được phép | Không tiết lộ secrets/stack traces |
| System agent | TCP/9100 hoặc UDP custom | Node/monitoring network đã kiểm | Host firewall, LSM/capabilities |
| DNS | UDP/TCP 53 | Chỉ trusted resolvers/clients | Không làm open resolver |

### 27.2. Decision tree

```mermaid
flowchart TD
    INVENTORY["Detected process listener / port metadata"] --> NEED{"External client needs it?"}
    NEED -->|"Không"| PRIVATE["Use internal bridge/Service network"]
    NEED -->|"Có"| CONTROLLED["Public via reviewed LB/Gateway"]
    PRIVATE --> ISOLATE["Segment networks + app auth + policies"]
    CONTROLLED --> EDGE["TLS/auth/allowlist/rate limit"]
    ISOLATE --> CHECK["Verify actual listener + route + allowed/denied sources"]
    EDGE --> CHECK
    CHECK --> RISK{"Unintended path reachable?"}
    RISK -->|"Có"| REM["Remove mapping/route, assess incident, retest"]
    RISK -->|"Không"| MONITOR["Monitor drift + revalidate on changes"]
```

### 27.3. Sửa lỗi ở đúng lớp

- App bind sai IP/port → sửa ứng dụng.
- Docker `-p` thiếu host IP → pin host IP hoặc bỏ publishing.
- Compose `ports` trên DB không cần → bỏ mapping, giữ service-to-service network.
- Docker `-P` publish debug → chỉ publish tường minh ports cần.
- Kubernetes NodePort không cần → dùng ClusterIP và approved Gateway.
- Ingress/HTTPRoute expose admin path → bỏ route hoặc áp policy.
- Port-forward mở `0.0.0.0` → dừng, dùng local-only.
- Host firewall không điều khiển Docker NAT như dự kiến → sửa theo Docker backend docs.
- IPv6 bị bỏ sót → đánh giá family riêng.

### 27.4. Tránh cắt nhầm hệ thống đang hoạt động

Trước khi bỏ DB host port hoặc NodePort, inventory clients hợp lệ (backup/monitoring/ops) và thay bằng đường private được kiểm soát. Thử canary, có rollback và theo dõi connectivity errors; không xóa mapping production để “test xem ai còn gọi” mà không có kế hoạch.

### 27.5. Định nghĩa done rõ ràng

Một public exposure cleanup chỉ được coi hoàn tất khi:

1. Mappings/routes dư đã bị loại bỏ trong desired state.
2. Runtime đã rollout và không còn listeners/mappings ngoài ý định.
3. Positive tests từ approved clients vẫn PASS.
4. Negative tests từ unauthorized zones FAIL theo kỳ vọng.
5. IPv4, IPv6 và TCP/UDP tương ứng đã kiểm.
6. Firewall/SG/NetworkPolicy/proxy actual state được đối chiếu.
7. Audit evidence, owner và follow-up monitor đã ghi.

## 28. Lab 1 — Nhìn Dockerfile và dự đoán cổng nào thật sự reachable

### 28.1. Mục tiêu

Phân biệt **EXPOSE metadata**, listener, Docker host publishing và network peers, không cần chạy container. Bài tabletop phù hợp khi chưa có Docker VM lab.

### 28.2. Image và process mô phỏng

```dockerfile
FROM registry.example.invalid/lab/base@sha256:<APPROVED_DIGEST>
EXPOSE 8080/tcp
EXPOSE 9090/tcp
ENTRYPOINT ["/app/server"]
```

```text
Process sockets:
  API:    0.0.0.0:8080/tcp
  Admin:  127.0.0.1:9090/tcp
Docker: user-defined bridge, default nat mode
```

Có bốn phương án:

- A: không có `-p`.
- B: `-p 127.0.0.1:18080:8080/tcp`.
- C: `-p 18080:8080/tcp`.
- D: `-P`.

### 28.3. Bài tập điền ma trận

| Nguồn → đích | A | B | C | D |
|---|---|---|---|---|
| Process trong container → loopback:8080 | ? | ? | ? | ? |
| Docker peer trên cùng bridge → ContainerIP:8080 | ? | ? | ? | ? |
| Docker host → `127.0.0.1:18080` | ? | ? | ? | ? |
| Remote external → HostPublicIP:18080 | ? | ? | ? | ? |
| Remote external → host port dùng cho admin:9090 | ? | ? | ? | ? |
| Một UDP-only client → 8080/udp | ? | ? | ? | ? |

### 28.4. Hướng giải

- A: không có host published mapping; app vẫn có thể reachable từ peer/host qua container IP theo network driver.
- B: host loopback TCP/18080 được map tới API TCP/8080; từ Internet không tự vào được theo bridge/NAT default và Docker version hiện đại.
- C: Docker có thể publish 18080 trên all host addresses; nếu route/firewall allow, external reachability là có thật.
- D: `-P` dùng exposed metadata và cấp **dynamic host ports**; có thể tạo mapping cho API và admin dù admin chỉ listen loopback và chưa thực nhận DNAT traffic. Nếu admin sau đó đổi bind, mapping hiện hữu có thể dẫn tới rủi ro.
- UDP không tự publish từ TCP `EXPOSE`.
- Phải ghi các caveats: Docker Engine version, IPv6, direct routes, gateway mode, firewall, actual listener.

### 28.5. Câu hỏi phản biện

1. Nếu xóa `EXPOSE 9090`, `-P` còn tự chọn mapping cho admin không? Không, trừ metadata/runtime expose khác.
2. Nếu không `EXPOSE 8080` mà dùng explicit `-p 18080:8080`, Docker có publish không? Có.
3. Nếu container chỉ bind `127.0.0.1:8080`, mapping `-p` có bảo đảm app reachable không? Không.
4. Nếu network chuyển thành `nat-unprotected` và remote được route tới container subnet, A có thể có external path không? Có.
5. Nếu host dual-stack, chỉ kiểm IPv4 đủ chưa? Chưa.

**Đầu ra:** một bảng `source/destination/protocol/expected/evidence` có nêu giả định. **Tiêu chí đạt:** không kết luận public/private chỉ từ Dockerfile.

## 29. Lab 2 — Chứng minh localhost của container khác localhost của Docker host

### 29.1. Điều kiện

Lab tùy chọn chỉ trên **Linux Docker VM được cấp quyền**, dùng image Python test đã được phê duyệt và pin digest. Không chạy trên host Internet-facing/shared CI/production. Chỉ publish host IPv4 loopback và dùng một TCP port chưa bị chiếm.

### 29.2. Thử nghiệm A: Python bind loopback trong container

Terminal A trong VM lab:

```bash
# LAB-ONLY, lệnh giữ terminal; image và digest phải là thật.
docker run --rm --name lab-loopback \
  -p 127.0.0.1:18080:8080/tcp \
  registry.example.invalid/lab/python@sha256:<APPROVED_DIGEST> \
  python3 -m http.server 8080 --bind 127.0.0.1
```

Terminal B, cùng Docker host VM:

```bash
curl --connect-timeout 3 -v http://127.0.0.1:18080/
```

Trên default bridge/NAT, traffic publish đến container IP:8080 thường không vào listener chỉ bind container loopback; kết nối host published port có thể fail. Không giả định kết quả trước khi kiểm actual Docker network/daemon và logs.

### 29.3. Thử nghiệm B: Python bind all IPv4 interfaces trong container

Dừng container A an toàn, rồi:

```bash
# LAB-ONLY: vẫn chỉ publish host loopback, không public all interfaces.
docker run --rm --name lab-wildcard \
  -p 127.0.0.1:18080:8080/tcp \
  registry.example.invalid/lab/python@sha256:<APPROVED_DIGEST> \
  python3 -m http.server 8080 --bind 0.0.0.0
```

Terminal B:

```bash
curl --connect-timeout 3 -I http://127.0.0.1:18080/
docker port lab-wildcard
docker inspect --format '{{json .NetworkSettings.Ports}}' lab-wildcard
```

Test B thường cho HTTP response nếu image, app và mapping hoạt động. Nếu thất bại, kiểm container logs/port binding/firewall, không đổi host binding sang all interfaces để chữa vội.

### 29.4. Các trường hợp âm tính

| Case | Dự kiến |
|---|---|
| `EXPOSE 8080` nhưng server không start | Không có server response |
| App bind container loopback, host DNAT tới container IP | Thường không tới process |
| App bind 0.0.0.0, host publish loopback | Local Docker host có thể kết nối |
| Host publish `18080:8081`, app listen 8080 | Backend port mismatch |
| Peer cùng bridge gọi ContainerIP:8080 | Phụ thuộc app bind và network policy, không cần host -p |
| Remote Internet gọi HostPublicIP:18080 khi -p loopback | Không được mặc định có đường theo Docker hiện đại |

### 29.5. Đáp án và báo cáo

Ghi Docker version, native Linux/desktop/rootless, application bind, output `docker port`, kết quả TCP/HTTP và caveat. **Tiêu chí đạt:** phân biệt loopback ở hai namespaces, biết sửa app bind address thay vì mở host interface rộng.

## 30. Lab 3 — `-P`, ExposedPorts, dynamic host ports và cổng admin

### 30.1. Đề bài

Image metadata:

```dockerfile
EXPOSE 8080/tcp
EXPOSE 9090/tcp
EXPOSE 5353/udp
```

App chạy:

```text
API TCP/8080 binds 0.0.0.0
Admin TCP/9090 binds 0.0.0.0
DNS-like service UDP/5353 is enabled in some environments
```

Một CI job đã dùng `docker run -P`. Security review hỏi những ports nào có thể được public nếu host có public IP.

### 30.2. Quan sát read-only trên container lab đã tồn tại

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port lab-api
docker inspect --format '{{json .Config.ExposedPorts}}' lab-api
docker inspect --format '{{json .NetworkSettings.Ports}}' lab-api
```

Ví dụ output giả:

```text
8080/tcp -> 0.0.0.0:49180
9090/tcp -> 0.0.0.0:49181
5353/udp -> 0.0.0.0:49182
```

Các số host ports chỉ minh họa; Docker có thể chọn khác và có IPv6 mappings.

### 30.3. Nhiệm vụ

1. Liệt kê metadata exposed port/protocol pairs.
2. Liệt kê actual host bindings và source zones có thể kết nối.
3. Cổng admin 9090/TCP có risk thế nào nếu binds all interfaces?
4. Việc xóa `EXPOSE 9090` có sửa được một mapping explicit `-p ...:9090` không? Không.
5. `EXPOSE 5353/udp` có tự tạo TCP 5353 publish không? Không.
6. `docker ps` chỉ ghi `8080/tcp` nói điều gì? Metadata, chưa có host binding.
7. `-P` có mặc định luôn public không? Phải kiểm host binding default/network mode/cloud ACL.
8. Nếu cần API local-only, nên thay `-P` bằng gì? Explicit `-p 127.0.0.1:18080:8080` trên lab.

### 30.4. Nộp bài

| Container port/protocol | EXPOSE? | App LISTEN? | HostIp:HostPort | Risk | Proposed control |
|---|---|---|---|---|---|
| 8080/tcp | Có | Có | Điền | Điền | Điền |
| 9090/tcp | Có | Có | Điền | High if public admin | Không publish trực tiếp |
| 5353/udp | Có | Tùy | Điền | DoS/open service | Chỉ cần nơi hợp lệ |

**Tiêu chí đạt:** không suy host port từ EXPOSE, không bỏ qua UDP, có explicit policy cho admin.

## 31. Lab 4 — Compose expose khác ports và segmentation backend

### 31.1. Bối cảnh

Ứng dụng có API, database và metrics. API phục vụ local development, DB chỉ cần API, metrics chỉ monitoring. Không công bố DB/metrics ra Docker host.

### 31.2. Compose mẫu để review

```yaml
name: security-lab
services:
  api:
    image: registry.example.invalid/lab/api@sha256:<API_DIGEST>
    ports:
      - "127.0.0.1:18080:8080"
    networks:
      - app-net
      - metrics-net
  db:
    image: registry.example.invalid/lab/db@sha256:<DB_DIGEST>
    expose:
      - "5432"
    networks:
      - app-net
  metrics:
    image: registry.example.invalid/lab/metrics@sha256:<METRICS_DIGEST>
    expose:
      - "9090"
    networks:
      - metrics-net
networks:
  app-net:
    internal: true
  metrics-net:
    internal: true
```

Digest placeholders làm file chưa deploy được. `internal: true` có semantics network driver, không thay application authorization/secret policies.

### 31.3. Kiểm mà không tạo container

Nếu đã có file trong workspace lab riêng:

```bash
docker compose -f compose.lab.yaml config --services
docker compose -f compose.lab.yaml config --networks
```

Đây là phép phân tích cấu hình. Không in `docker compose config` đầy đủ ra public logs vì có thể chứa environment/secret values; không chạy `up` trên host không được phép.

### 31.4. Ma trận expected access

| Source | Destination | Expected |
|---|---|---|
| Docker host localhost | API:18080 | Allow trong lab |
| Remote public host | API HostPublicIP:18080 | Deny theo loopback publish khi Docker version/network đúng |
| API | DB:5432 | Allow qua app-net |
| API | Metrics:9090 | Allow qua metrics-net |
| DB | Metrics:9090 | Không có shared network trực tiếp theo design |
| Host external interface | DB:5432 | Không có host mapping |
| Host external interface | Metrics:9090 | Không có host mapping |

### 31.5. Anti-pattern cần sửa

```yaml
services:
  db:
    ports:
      - "5432:5432"
  metrics:
    ports:
      - "9090:9090"
```

Nếu thêm hai cấu hình này vào Compose, có thể mở host/all-interface ports cho DB/metrics, **dù `expose` ở phần khác không đổi**. Giải pháp là bỏ public host mapping, bảo đảm service-to-service network, và review auth/TLS/ingress paths.

### 31.6. Câu hỏi và tiêu chí

Nếu API bị compromise, nó có thể gọi DB qua app-net không? **Có**, network segmentation không thay DB auth. Nếu gateway proxy route wildcard tới metrics, có thể làm metrics public không? **Có**, cần L7 route control. Nếu Dockerfile không EXPOSE 5432, API có thể gọi DB đang listen không? **Có**, trong same network nếu route/policy cho phép.

**Tiêu chí đạt:** phân biệt internal reachability, host publication và network membership, có positive và negative source/destination tests.

## 32. Lab 5 — IPv4/IPv6, loopback và public exposure từ đúng vantage point

### 32.1. Mục tiêu

Không kết luận “port kín” sau khi chỉ thử `curl localhost` hoặc sau khi kiểm một IPv4 security group. Lab này **tabletop + lệnh đọc**; không cần quét mạng thật.

### 32.2. Tình huống giả định

```text
Host Docker Engine: version >=28.0.0
Public IPv4: 203.0.113.10
Public IPv6: 2001:db8::10
Container app: TCP 8080 binds 0.0.0.0
Docker mapping: -p 18080:8080
Cloud IPv4 SG: inbound TCP 18080 denied except from VPN
Cloud IPv6 SG: inbound TCP 18080 allowed from ::/0
DNS A: 203.0.113.10
DNS AAAA: 2001:db8::10
```

Địa chỉ/vulnerability scenario chỉ là **dữ liệu mô phỏng** (TEST-NET và documentation IPv6). Không truy cập hoặc scan các địa chỉ này.

### 32.3. Nhiệm vụ

1. Docker `-p 18080:8080` có thể bind host interfaces IPv4/IPv6 nào?
2. Cloud firewall IPv4 deny có đủ để nói port không public không?
3. DNS AAAA record làm xuất hiện đường kết nối nào?
4. Nếu app chỉ bind `0.0.0.0` mà host IPv6 proxy chuyển vào container IPv4, điều gì có thể xảy ra?
5. Nếu đổi sang `-p 127.0.0.1:18080:8080`, remote IPv6 exposure có tự được loại bỏ không? Phải **verify actual bindings**.
6. Docker Engine cũ hơn 28.0.0 có vấn đề gì với localhost publishing? Same-L2 reachability caveat.
7. Trong `nat-unprotected`, tại sao route trực tiếp tới container IP còn quan trọng?
8. TCP test thành công nói gì về UDP port cùng số? Không chứng minh gì cho UDP.

### 32.4. Bảng kiểm IPv4/IPv6

| Client source | Destination | Expected theo scenario |
|---|---|---|
| Docker host | IPv4 loopback:18080 | Có thể kết nối nếu host mapped/app running |
| External unauthorized IPv4 | 203.0.113.10:18080 | SG deny |
| External unauthorized IPv6 | [2001:db8::10]:18080 | Có thể có đường nếu Docker IPv6 publish/route allow |
| VPN approved IPv4 | 203.0.113.10:18080 | SG may allow |
| Peer same bridge | ContainerIP:8080 | Có thể connect, không phụ thuộc SG Internet |
| External direct route to container subnet | ContainerIP:8080 | Chỉ trong cấu hình cho route/driver/firewall phù hợp |

### 32.5. Lệnh đọc nếu có VM lab thật

```bash
# READ-ONLY: không thay cổng; chỉ xem config và listeners.
docker port lab-api
docker inspect --format '{{json .HostConfig.PortBindings}}' lab-api
docker network inspect lab-backend
ss -lntup
ip -4 route
ip -6 route
```

`ss` trên host không phải nguồn duy nhất chứng minh NAT-published port; kiểm daemon mappings và dataplane. Đừng dùng `nmap -sS` hoặc `nmap -sU` tới public IP không được phép chỉ để hoàn thành lab.

### 32.6. Tiêu chí đạt

Học viên đưa ra kết luận riêng cho **IPv4/IPv6, internal/external sources, TCP/UDP và Docker network mode**, không dựa một test local. Ghi rõ nguồn evidence và uncertainty.

## 33. Lab 6 — Pod containerPort, Service port, targetPort và NodePort

### 33.1. Mục tiêu

Dự đoán đường đi mà không nhầm các số 8080, 80 và 31080. Bài ưu tiên **đọc YAML**, tùy chọn dùng `kubectl get` trong namespace lab được cấp quyền.

### 33.2. Manifest Pod và Service

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: networking-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: api
          image: registry.example.invalid/lab/catalog@sha256:<APPROVED_DIGEST>
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
---
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: networking-lab
spec:
  type: NodePort
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: http
      nodePort: 31080
      protocol: TCP
```

File chỉ để review, không apply nguyên văn vì image digest là placeholder và NodePort có thể public nếu triển khai thật.

### 33.3. Yêu cầu mô tả ba đường

```text
Client Pod -> catalog.networking-lab.svc:80
  -> EndpointSlice -> PodIP:8080 -> app listener

Internal Node/IP client -> NodeIP:31080
  -> Service dataplane -> PodIP:8080

External Internet client -> NodePublicIP:31080
  -> only if route, firewall/SG and backend allow
```

### 33.4. Negative tests

| Thay đổi | Kỳ vọng |
|---|---|
| ContainerPort khai 8080, app thật listen 9090 | Service target 8080 không nhận được HTTP |
| Bỏ containerPort name `http` nhưng Service targetPort là `http` | Named targetPort không resolve đúng |
| Service selector đổi thành `app: other` | Có thể không có backend Endpoints |
| Service đổi `type: ClusterIP` | Bỏ NodePort entrypoint theo Service type |
| App bind `127.0.0.1:8080` trong Pod | Pod-to-Pod Service path thường thất bại |
| Firewall chặn NodePort từ Internet | NodePort không public Internet, dù Service còn |
| CNI không hỗ trợ NetworkPolicy | Policy object không cung cấp isolation như mong đợi |
| Ingress trỏ Service:80 | App có thể public qua gateway dù Service là ClusterIP |

### 33.5. Lệnh đọc trên cluster lab đã cấp quyền

```bash
kubectl config current-context
kubectl -n networking-lab get deploy catalog
kubectl -n networking-lab get svc catalog -o wide
kubectl -n networking-lab get pods -l app=catalog -o wide
kubectl -n networking-lab get endpointslice -l kubernetes.io/service-name=catalog
```

Các lệnh chỉ đọc metadata. Không lấy Kubernetes Secrets, không tạo NodePort/LoadBalancer production để thử. Chú ý Service named targetPort vẫn cần Pods có named port declaration.

### 33.6. Bảng nộp

| Field | Value | Scope |
|---|---|---|
| `containerPort` | 8080 | Pod metadata/named port |
| `Service port` | 80 | ClusterIP Service frontend |
| `targetPort` | http → 8080 | Endpoint backing Pod |
| `nodePort` | 31080 | Node entrypoint |
| Actual listener | Điền khi có runtime | Process in Pod namespace |
| External exposure | Chưa biết khi chỉ có YAML | Route/ACL/SG/Pod health phụ thuộc |

**Tiêu chí đạt:** biểu diễn đúng đường đi và biết cần kiểm runtime listener/EndpointSlices trước khi blame firewall.

## 34. Lab 7 — NetworkPolicy, port-forward và cách một ClusterIP bị truy cập ngoài ý định

### 34.1. Tình huống

Service `admin-api` chỉ có `ClusterIP:443`, app listen PodIP:8443, NetworkPolicy cho frontend Pods gọi backend. Một operator dùng port-forward trên laptop có nhiều interfaces.

Cần đánh giá ba câu lệnh (mô phỏng):

```bash
# Case A: lab-only local listener, mặc định localhost.
kubectl -n networking-lab port-forward service/admin-api 18443:443

# Case B: rủi ro, KHÔNG chạy trên host public/shared.
kubectl -n networking-lab port-forward --address 0.0.0.0 service/admin-api 18443:443

# Case C: chưa có permissions, không tự chạy bypass.
kubectl -n networking-lab auth can-i create pods/portforward
```

`kubectl auth can-i` là read-only authorization query cho identity hiện tại. Lệnh port-forward thật sẽ mở một local socket, vì vậy chỉ dùng trong cluster/host lab được phép.

### 34.2. Phân tích

1. Case A mở listener ở đâu? Local machine loopback.
2. Case B mở listener ở đâu? All IPv4 host interfaces của máy kubectl theo policy/stack; **có khả năng remote reachability**.
3. Service ClusterIP đã tự public Internet chưa? Không; Case B có thể tạo đường khác.
4. NetworkPolicy có chắc chặn Case B không? Phụ thuộc path port-forward qua API/kubelet, CNI behavior; **không dùng NetworkPolicy để giả định kubectl forwarding bị chặn**.
5. Ai có quyền mở port-forward? Kubernetes RBAC cho subresource phù hợp, plus kubeconfig/API access.
6. Cần kiểm host firewall/laptop Wi-Fi/vpn không? Có.
7. Có thể một compromised developer workstation biến thành proxy tới ClusterIP không? Có nếu RBAC/forward permission và local bind cho phép.
8. Cần production fix gì? Hạn chế RBAC, host binding loopback, approved bastion/audit và đóng session sau debug.

### 34.3. NetworkPolicy giả định

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: admin-api-only-frontend
  namespace: networking-lab
spec:
  podSelector:
    matchLabels:
      app: admin-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              access: frontend
      ports:
        - protocol: TCP
          port: 8443
```

Policy này không tự là firewall trên laptop operator. Nếu CNI implements NetworkPolicy, nó quản lý selected Pod ingress theo cluster dataplane, còn port-forward cần RBAC/session controls riêng.

### 34.4. Negative-test cases

| Tình huống | Expected |
|---|---|
| Unauthorized Pod tới PodIP:8443 | Deny nếu NetworkPolicy/CNI áp đúng |
| Authorized frontend Pod tới Service:443 | Allow nếu ingress/egress policies cho phép |
| Laptop local `127.0.0.1:18443` với approved port-forward | Có thể allow |
| Remote client tới laptop public IP:18443 khi Case A | Không qua loopback mapping |
| Remote client tới laptop public IP:18443 khi Case B | Có thể allow tùy firewall/routing |
| Identity không có `pods/portforward` permission | Command phải bị RBAC từ chối |
| App binds only Pod localhost | Pod Service path có thể fail, nhưng port-forward implementation có thể khác |
| Policy đổi khi kết nối đang tồn tại | Behavior phụ thuộc implementation, cần test |

### 34.5. Báo cáo

Ghi `kube context/namespace/service/RBAC/port-forward bind IP/host interface/external client source/policy` và kết quả expected/observed. Không tiết lộ nội dung admin API hoặc token trong logs.

**Tiêu chí đạt:** hiểu ClusterIP không phải biện pháp chống privileged port-forward và không mở `--address 0.0.0.0` tùy tiện.

## 35. Lab 8 — Tabletop incident: cổng debug bị công bố do thay cấu hình

### 35.1. Timeline

```text
09:00 Image D1 built with:
      EXPOSE 8080/tcp
      EXPOSE 9090/tcp
      server: API 0.0.0.0:8080
      debug: 0.0.0.0:9090

09:15 Compose intended: ports "127.0.0.1:18080:8080" only
10:00 Deployment mistake: docker run -P on public host
10:05 Runtime mappings: 0.0.0.0:49180 -> 8080/tcp
                         0.0.0.0:49181 -> 9090/tcp
10:10 External monitoring notices debug TCP/9090 backend through 49181
10:15 Security opens incident
```

Các thời điểm/ports là ví dụ giả, **không yêu cầu scan Internet**.

### 35.2. Sơ đồ điều tra

```mermaid
flowchart TD
    ALERT["Unexpected public host port"] --> INVENTORY["Map host port to container IP/port/protocol"]
    INVENTORY --> LISTENER["Check actual process bind/listen"]
    LISTENER --> SOURCE["Find Docker -P / Compose ports / orchestrator change"]
    SOURCE --> SCOPE{"Who could reach and access sensitive endpoint?"}
    SCOPE --> CONTAIN["Contain mapping/source ACL per IR approval"]
    CONTAIN --> EVID["Preserve registry/image digest, daemon and proxy logs"]
    EVID --> FIX["Replace -P with explicit minimum mapping"]
    FIX --> TEST["Authorized allow + unauthorized deny tests"]
    TEST --> MONITOR["Monitor Docker/Compose/K8s/LB drift"]
```

### 35.3. Cần xác minh điều gì?

- D1 image digest và actual running container ID/image ID.
- `EXPOSE` metadata và actual two process listeners.
- Docker `-P`/`PortBindings`/`NetworkSettings.Ports`.
- Docker host IP families, public interfaces, Engine version, bridge gateway mode.
- Host firewall, cloud SG, direct routing/IPv6 rules.
- Có reverse proxy/gateway nào cũng publish debug không?
- Debug endpoint có authentication/TLS/privileged operations không?
- Logs truy cập, actor identity, time ranges và possible data exposure.
- Có sidecars/services khác chung host/network cũng lộ cổng không?
- Quyền ai đã sửa deployment command từ explicit `-p` sang `-P`.

### 35.4. Trình tự khắc phục

1. Triage scope, preserve relevant logs và artifact digests.
2. Nếu có khả năng bị khai thác, containment theo IR runbook và security owner.
3. Gỡ host-published admin mapping bằng approved deployment change, **không chỉ xóa dòng EXPOSE**.
4. Nếu endpoint không cần thiết ở production, tắt debug listener ngay trong app configuration.
5. Đảm bảo API frontend đi qua approved ingress/proxy với TLS/auth.
6. Giữ internal-only metrics/admin qua private network/bastion.
7. Kiểm IPv4/IPv6, Docker NAT/direct routes và cloud SG.
8. Positive test frontend path từ allowed client.
9. Negative test admin endpoint từ unauthorized zone (chỉ trên endpoint/VM được cấp phép).
10. Nếu có exposure secrets/tokens, thực hiện secret rotation/revocation theo IR scope.
11. Rà các instances/hosts/Compose stacks/Kubernetes routes khác cùng image D1.
12. Bổ sung CI lint/admission chống `-P` và all-interface admin bindings không được duyệt.

### 35.5. Không nhầm image signature với runtime network posture

Image D1 vẫn có thể được ký bằng Cosign và scan lỗ hổng đạt, nhưng deployment `-P` đã đổi exposure. Không đủ để đóng incident chỉ bằng việc “D1 là approved image”. Phải bảo đảm **runtime networking** đã sửa và verify.

### 35.6. Báo cáo nộp

```text
Incident ID / UTC timeline:
Affected host(s), Docker Engine and network driver:
Image digest / container IDs:
Image EXPOSE metadata:
Actual sockets and bind addresses:
HostIp:HostPort -> container/protocol mapping:
IPv4/IPv6 and direct-route exposure:
Cloud/host firewall source rules:
Observed authorized/unauthorized access:
Potentially exposed sensitive data:
Containment / rollback / approval:
Fixed deployment command and service config:
Positive & negative test results:
Monitoring/rule changes, owner and due date:
```

**Tiêu chí đạt:** phân biệt đúng metadata, listener, published port, routing và access-control evidence; khắc phục ở runtime thay vì xóa `EXPOSE`, giữ audit trail, không chạy scan trái phép.

## 36. Checklist xác minh cổng trước khi đưa workload vào production

### 36.1. Ứng dụng và image

- [ ] Đã biết service owner, môi trường (dev/staging/prod) và business need của từng port.
- [ ] Đã xác định image repository và **digest bất biến**, không chỉ mutable tag.
- [ ] Đã review Dockerfile `EXPOSE` cho TCP/UDP ports, không nhầm với publishing.
- [ ] Đã review image config `ExposedPorts` và ghi chú các ports debug/admin/metrics.
- [ ] Đã xác nhận process thật listen trên IP/port/protocol nào **trong đúng namespace**.
- [ ] Đã kiểm IPv4 loopback, IPv4 wildcard, IPv6 loopback/wildcard và dual-stack behavior.
- [ ] Không có unexpected process/new listening socket trong runtime.
- [ ] Không còn debug agent/JVM debug server/Node inspector/pprof mở all interfaces ngoài policy.
- [ ] Đã review ENTRYPOINT/CMD/environment variables điều khiển bind address.
- [ ] App chỉ bind `127.0.0.1` nếu chỉ cần loopback trong chính namespace.
- [ ] App cần nhận traffic từ peer/Service thì bind reachable address **có policy giới hạn**.
- [ ] Không dựa vào EXPOSE như firewall, không dùng `EXPOSE` để chứng minh service đang chạy.
- [ ] Có authn/authz và TLS phù hợp với đường truy cập thực, không dựa số port 443.

### 36.2. Docker Engine và host port publishing

- [ ] Đã đọc `docker ps`, `docker port` và `docker inspect` tương ứng với **container đang chạy**.
- [ ] Đã so `Config.ExposedPorts` với `HostConfig.PortBindings` và `NetworkSettings.Ports`.
- [ ] Không dùng `-P`/`--publish-all` cho production nếu không có policy cụ thể.
- [ ] Mỗi `-p` có lý do và được đặt trên đúng host IP/port/protocol.
- [ ] Không publish DB/metrics/admin/debug ports ra all interfaces khi không cần.
- [ ] Host port được phân biệt với container app port; tránh đảo thứ tự.
- [ ] Đã kiểm `-p` có thể publish port **không EXPOSE**.
- [ ] Đã xác minh bind `127.0.0.1` khác với `0.0.0.0` và khác `::1`/`::`.
- [ ] Docker Engine version được ghi; cảnh báo localhost binding của versions trước 28.0.0 được xét.
- [ ] Docker network driver/gateway mode/`allow-direct-routing` đã được kiểm.
- [ ] Không mặc định “no -p == no reachable path” với `routed`/`nat-unprotected` hoặc proxies.
- [ ] Đã xác định mọi containers cùng bridge/user-defined networks và trust boundaries.
- [ ] Không dùng `--network host` cho web/backend thông thường nếu không có exception.
- [ ] Nếu host mode, không dùng `-p` như cơ chế hạn chế ingress — nó không áp theo cách bridge.
- [ ] Rootless/desktop/remote daemon variations đã được ghi.
- [ ] Đã xác minh host port collision/ephemeral port assignment khi dùng `-P`.
- [ ] Network rules từ Docker backend được kiểm theo iptables/nftables/other dataplane thực.
- [ ] Không dựa duy nhất vào UFW host rules để chặn Docker-published ports.
- [ ] Không chỉnh firewall/daemon config trong production chỉ để thử lab.

### 36.3. Compose

- [ ] `expose` dùng cho metadata/internal ports, không được nhầm thành host publishing.
- [ ] `ports` của mọi service đã review cho host IP/protocol/bind scope.
- [ ] Cấu hình long syntax hoặc quoted strings được dùng rõ ràng.
- [ ] DB/queue/cache/metrics services không bị publish ngoài business need.
- [ ] Frontend/backend/data networks đã được tách theo trust boundary.
- [ ] Network membership không cho một gateway/sidecar truy cập tất cả tài nguyên nếu không cần.
- [ ] `internal: true` được hiểu theo network driver, không thay DB/application auth.
- [ ] Đã xem `docker compose port` cho runtime mappings thay vì suy từ Compose file.
- [ ] Không in `docker compose config` chứa secrets ra shared CI logs.
- [ ] Có policy ngăn developer thêm `"0.0.0.0:5432:5432"` vào production stack.
- [ ] Khi scale services, dynamic host ports/replicas được theo dõi đúng.
- [ ] Sau restart/recreate, runtime mappings được xác minh lại.

### 36.4. Kubernetes

- [ ] `containerPort` được xem là khai báo, không là firewall rule.
- [ ] Process listener và Pod IP/port thực đã xác minh, không suy từ PodSpec.
- [ ] Named `targetPort` trỏ đúng named containerPort hoặc dùng numeric targetPort.
- [ ] Service selector/EndpointSlices/ready endpoints khớp workload.
- [ ] `ClusterIP`/`NodePort`/`LoadBalancer` types và actual reachability được phân biệt.
- [ ] Mỗi NodePort có owner, source ACL, approval và lifecycle.
- [ ] Đã kiểm Node IPs: public/internal IPv4, IPv6, overlay/VPN.
- [ ] LoadBalancer scheme, listeners, SG/firewall/subnet/routes được kiểm.
- [ ] Đã phân biệt `port`, `targetPort` và `nodePort` trong Service.
- [ ] Ingress có controller/IngressClass và thực hiện route đúng hostname/path.
- [ ] Gateway có GatewayClass/controller, listeners và attached Routes đã duyệt.
- [ ] Không có wildcard routes làm public admin/metrics/health diagnostics.
- [ ] TLS termination/mTLS/backends/auth được mô tả cho từng hop.
- [ ] `hostPort` được kiểm về host exposure và scheduling/collision.
- [ ] `hostNetwork` chỉ được dùng khi cần, với node firewall và runtime audit.
- [ ] NetworkPolicy được CNI thực thi, có positive và negative tests từ Pods thích hợp.
- [ ] Có NetworkPolicy cho ingress/egress và DNS/metrics dependencies khi cần.
- [ ] Không dùng NetworkPolicy làm biện pháp duy nhất cho hostNetwork traffic.
- [ ] RBAC `pods/portforward` được giới hạn, port-forward sessions được audit.
- [ ] Không mở `kubectl port-forward --address 0.0.0.0` trên shared/public hosts.
- [ ] Đã kiểm Service ClusterIP có thể trở thành external qua Ingress/Gateway/port-forward.

### 36.5. Kiểm chứng và quan sát

- [ ] Mỗi test ghi **source zone, destination IP/port/protocol, address family và time**.
- [ ] Kiểm listener bằng `ss`/runtime evidence trong đúng namespace nếu có quyền.
- [ ] Kiểm Docker mappings bằng `docker port`/`inspect`, không chỉ host `ss`.
- [ ] Kiểm Service/EndpointSlices/Ingress/LB actual states và policies.
- [ ] Test từ approved client phải PASS.
- [ ] Test từ unauthorized vantage phải FAIL theo policy.
- [ ] Test IPv4 và IPv6 riêng khi host dual-stack.
- [ ] Test TCP và UDP riêng nếu service dùng cả hai.
- [ ] Không kết luận Internet exposure từ mỗi `curl localhost`.
- [ ] Không scan mạng không được cấp phép.
- [ ] Lỗi connection refused/timeout được phân loại theo listener, route, ACL, L7.
- [ ] Logs và firewall/SG changes được giữ với quyền truy cập/retention phù hợp.
- [ ] Có drift monitoring cho `PortBindings`, Compose `ports`, NodePort, LB, Gateway và port-forward.
- [ ] Có incident runbook để xử lý unintended public admin/debug exposure.
- [ ] Có rollback/canary và dependency map trước khi bỏ host ports production.
- [ ] Runtime network posture được kiểm độc lập với image signing/SBOM/CVE findings.

## 37. Những ngộ nhận thường gặp

| Nhận định sai | Điều đúng cần nhớ |
|---|---|
| “`EXPOSE 8080` mở cổng 8080 trên host.” | `EXPOSE` chỉ metadata; host mapping thường cần `-p`/`-P` hoặc cơ chế khác. |
| “EXPOSE sẽ tự start server.” | Không; ứng dụng phải bind/listen. |
| “Không có EXPOSE thì Docker không publish được.” | `-p` có thể publish port không khai EXPOSE. |
| “Xóa EXPOSE làm service không bị truy cập.” | Không nếu app listener và route/mapping vẫn còn. |
| “EXPOSE là firewall allowlist.” | Không; peer network có thể gọi ports khác. |
| “`EXPOSE 8080/udp` tự bật TCP.” | Không; TCP/UDP khác protocol. |
| “`EXPOSE 8080` mặc định UDP.” | Dockerfile default là TCP. |
| “Có EXPOSE là Docker `-P` sẽ lấy host port đúng 8080.” | `-P` chọn dynamic host port. |
| “`-P` và `-p` giống nhau.” | `-P` publish metadata-declared ports; `-p` map explicit target. |
| “`-p 18080:8080` làm app nghe cổng 18080 trong container.” | App vẫn phải listen container port 8080. |
| “Có `-p` là app luôn reachable.” | App có thể không listen hoặc chỉ bind loopback trong container. |
| “Container `127.0.0.1` chính là Docker host `127.0.0.1`.” | Hai network namespaces thường khác. |
| “`0.0.0.0` là public IP để client gọi.” | Đây là wildcard bind address, không phải destination. |
| “App bind `0.0.0.0` nghĩa chắc chắn public Internet.” | Phải có route/publish/firewall path. |
| “App bind `127.0.0.1` luôn an toàn dù container chạy host network.” | Trong host network, loopback thuộc host; risk và exposure model khác. |
| “`docker ps` ghi `8080/tcp` nghĩa host publish.” | Có thể chỉ là exposed metadata. |
| “Không thấy host `ss` listener nên Docker không publish.” | NAT rules có thể không tạo userspace listening process. |
| “`docker port` là bằng chứng Internet truy cập được.” | Chỉ xác nhận mapping; cần route/ACL/test. |
| “`docker image inspect .Config.ExposedPorts` nói runtime mapping.” | Chỉ image metadata. |
| “`NetworkSettings.Ports` non-null nghĩa có app listen.” | Mapping tồn tại nhưng process có thể down/bind sai. |
| “Không có `-p` nghĩa không container nào gọi được.” | Peers trên cùng bridge có thể gọi trực tiếp. |
| “Không `-p` nghĩa Internet không thể route tới container trong mọi case.” | Direct routing/gateway modes có ngoại lệ. |
| “Docker `nat-unprotected` bảo vệ unpublished ports.” | Có thể cho direct routing tới unpublished ports. |
| “Docker `routed` mode dùng host port NAT như `nat`.” | Routing và host-port semantics khác. |
| “UFW deny nghĩa Docker `-p` bị deny.” | Docker networking rules có thể bypass kỳ vọng UFW. |
| “Bind một host private IP luôn ngăn truy cập qua NIC khác.” | IP forwarding/direct route có thể tạo đường khác. |
| “Docker cũ publish localhost tuyệt đối chỉ local.” | Các bản trước 28.0.0 có caveat same-L2 reachability. |
| “Chỉ cần kiểm IPv4 là đủ.” | IPv6 route/bind/AAAA/SG có thể mở khác. |
| “IPv6 host port luôn bắt buộc container có IPv6 address.” | Userland proxy có thể forward host IPv6 tới container IPv4 trong một số cấu hình. |
| “TCP 53 và UDP 53 là một port.” | Hai protocol endpoints riêng. |
| “Một TCP curl thất bại chứng minh UDP không mở.” | Không; UDP cần test riêng. |
| “Cổng 443 luôn dùng TLS hợp lệ.” | Port number không chứng minh protocol/cert/auth. |
| “Host public IP nhưng cloud SG deny nghĩa service không reachable từ bất kỳ đâu.” | Vẫn có internal/host/bridge/VPN paths. |
| “Không có DNS public thì không ai gọi được.” | Direct IP/routing còn tồn tại. |
| “Docker host networking vẫn có `-p` NAT.” | `-p`/`-P` thường bị bỏ qua trong host mode. |
| “Docker rootless có network behavior giống rootful.” | Forwarding backend và permissions có thể khác. |
| “Compose `expose` là firewall.” | Chỉ metadata/internal declaration. |
| “Compose `ports` và `expose` tương đương.” | `ports` host-publish; `expose` không. |
| “DB cần `ports: 5432:5432` để API trong Compose truy cập.” | API cùng network có thể gọi DB:5432 không host publishing. |
| “Compose `internal: true` tự cung cấp authentication.” | Không; network semantics không thay auth. |
| “Bất kỳ container cùng Compose project đều được quyền tối thiểu.” | Network membership phải thiết kế; default network có thể chia sẻ rộng. |
| “Kubernetes `containerPort: 8080` mở host port.” | Không; là Pod metadata/named port. |
| “Không khai containerPort thì Pod không thể nhận traffic.” | Process listener + Pod IP route vẫn có thể nhận. |
| “Kubernetes `containerPort` là allowlist được CNI enforce.” | Không; cần NetworkPolicy. |
| “ClusterIP đồng nghĩa chỉ cùng namespace truy cập.” | Pods khác namespace có thể có route/policy cho phép. |
| “ClusterIP = xác thực request.” | Không; network virtual endpoint không là auth. |
| “NodePort là containerPort.” | NodePort là cổng trên Node IP, backend vẫn dùng targetPort. |
| “NodePort mặc định không thể truy cập từ Internet.” | Phụ thuộc Node IP/routing/firewall, có thể public. |
| “LoadBalancer Service chắc chắn public Internet.” | Có internal LB, private routes và SG restrictions. |
| “LoadBalancer luôn cấp nodePort.” | Có options để không allocate trong implementations phù hợp. |
| “Service `port: 80` là port app phải bind.” | App bind `targetPort`, có thể khác số. |
| “Service tên port đúng nhưng Pod không khai named port vẫn hoạt động.” | Named `targetPort` phải resolve tới named port phù hợp. |
| “Service có ClusterIP nghĩa có backend healthy.” | Endpoints/Readiness/selector có thể sai. |
| “Ingress YAML tự tạo reverse proxy.” | Cần controller và class/route được thực thi. |
| “Ingress route chỉ expose những app containerPort đã khai.” | Controller/Service route tới backend config, không phụ thuộc Docker EXPOSE. |
| “Gateway HTTPS/443 nghĩa backend dùng TLS.” | TLS có thể terminate tại edge. |
| “Backend không public 8080 nghĩa app không public.” | App có thể public qua Gateway:443. |
| “hostPort và NodePort là một.” | Hai cơ chế khác về lifecycle/routing/scheduling. |
| “hostNetwork Pod cần Service mới có host listener.” | Process bind host network trực tiếp, không cần Service. |
| “NetworkPolicy luôn cô lập hostNetwork Pods.” | Implementation-dependent; thường phải có host controls riêng. |
| “Kubernetes mặc định deny Pod-to-Pod ingress.” | Không có policy chọn Pod thường non-isolated. |
| “Tạo NetworkPolicy YAML là chắc chắn đã enforce.” | Cần CNI support và dataplane readiness. |
| “NetworkPolicies theo thứ tự nên deny rule cuối thắng.” | Standard policies cộng dồn allow rules, không phải ordered deny list. |
| “Port-forward chỉ hoạt động bên trong cluster.” | Nó mở local listener trên máy kubectl; có thể mở ra mạng nếu bind all. |
| “ClusterIP thì `kubectl port-forward --address 0.0.0.0` vẫn an toàn.” | Có thể mở external path qua máy operator. |
| “RBAC view pod đồng nghĩa được port-forward.” | Port-forward có quyền subresource tương ứng. |
| “Đã ký image nghĩa runtime port mappings an toàn.” | Signing và exposure policy độc lập. |
| “Không có external alerts nghĩa port không bị lộ.” | Monitoring có blind spots; cần kiểm mapping và negative tests. |
| “Một `curl localhost` đủ chứng minh Internet exposure.” | Chỉ chứng minh đường từ localhost. |
| “Một timeout đủ chứng minh port đóng toàn cầu.” | Có thể chỉ nguồn/route hiện tại bị chặn. |
| “Muốn kiểm exposure phải scan mọi IP trên Internet.” | Không; chỉ test có scope/approval rõ, tận dụng inventory/metadata. |
| “Sửa exposure chỉ cần xóa Dockerfile EXPOSE.” | Phải gỡ runtime binding/routes hoặc tắt listener phù hợp. |

## 38. Câu hỏi ôn tập và đáp án gợi ý

1. **Dockerfile EXPOSE là gì?** Metadata thông báo port dự kiến ở runtime.
2. **EXPOSE có tự publish host port không?** Không.
3. **EXPOSE có tự bật process listener không?** Không.
4. **Không có EXPOSE vẫn dùng `-p` được không?** Được.
5. **`EXPOSE 8080` mặc định TCP hay UDP?** TCP.
6. **Muốn cả TCP/UDP cùng số port làm gì?** Khai rõ hai protocol ports.
7. **`-P` và `-p` khác nhau?** `-P` lấy exposed ports và chọn host ports động; `-p` map explicit.
8. **`-P` dùng thông tin gì?** Dockerfile EXPOSE/`docker run --expose` metadata.
9. **Host port và container port có phải bằng nhau?** Không.
10. **`-p 18080:8080` map thế nào?** Host TCP/18080 → container TCP/8080 khi không khai khác.
11. **`-p 127.0.0.1:18080:8080` nhằm làm gì?** Bind host IPv4 loopback để hạn chế host-published path.
12. **Chỉ `-p` là đủ để app reachable?** Không; app phải listen đúng IP/port/protocol.
13. **`127.0.0.1` trong container là của ai?** Container network namespace.
14. **`0.0.0.0` khi bind có ý nghĩa gì?** Tất cả IPv4 addresses trong namespace.
15. **Có thể dùng `0.0.0.0` làm client destination không?** Không nên; dùng IP/hostname thật.
16. **`::1` là gì?** IPv6 loopback.
17. **`::` khi bind là gì?** IPv6 wildcard, IPv4 mapping tùy OS/socket options.
18. **Docker Engine phiên bản nào sửa caveat localhost L2 được nêu trong docs?** Từ 28.0.0.
19. **Có host mapping mà host `ss` không hiện listener có được không?** Có, NAT dataplane có thể không dùng userspace listener.
20. **`docker ps` hiện `8080/tcp` nói điều gì?** Có thể chỉ metadata, chưa host publish.
21. **Lệnh nào đọc Docker host mapping?** `docker port` và `docker inspect`.
22. **Image ExposedPorts xem ở đâu?** `docker image inspect .Config.ExposedPorts`.
23. **Docker bridge peers có cần host `-p` để gọi nhau không?** Thường không.
24. **Một container không có `-p` có thể bị external direct routing không?** Có trong các cấu hình network đặc biệt.
25. **`nat-unprotected` có nguy cơ nào?** Direct route tới unpublished container ports.
26. **Docker host network có còn `-p` mapping không?** `-p`/`-P` thường bị bỏ qua.
27. **Rootless Docker giống rootful 100% không?** Không, forwarding/network backend khác.
28. **UFW chặn host port có tự chặn Docker DNAT không?** Không bảo đảm.
29. **Một IP private host binding có là access-control tuyệt đối không?** Không, IP forwarding/routing có thể khác.
30. **TCP/53 với UDP/53 khác nhau không?** Có.
31. **DNS A record và AAAA record khác nhau?** A là IPv4, AAAA là IPv6.
32. **`curl localhost` chứng minh Internet reachability không?** Không.
33. **Compose `expose` có tạo host mapping không?** Không.
34. **Compose `ports` dùng để làm gì?** Publish host-to-container mapping.
35. **DB trong Compose cần `ports` để API gọi không?** Không nếu đã cùng network và app listen.
36. **Compose `internal: true` có phải app authentication không?** Không.
37. **Network membership sai có thể gây hậu quả gì?** Peers không được phép có thể gọi DB/internal APIs.
38. **Kubernetes `containerPort` có mở listener không?** Không.
39. **Không khai containerPort thì PodIP:port vẫn gọi được không?** Có nếu app listen và policies cho phép.
40. **Hai containers cùng Pod có dùng chung localhost không?** Có trong Pod network namespace thông thường.
41. **Service `ClusterIP` là gì?** Virtual service endpoint nội bộ cluster.
42. **ClusterIP có phải RBAC/auth không?** Không.
43. **Service `NodePort` tạo đường nào?** Node IP:nodePort tới Service/backend.
44. **NodePort mặc định range thường là gì?** 30000–32767, có thể cấu hình khác.
45. **LoadBalancer Service luôn public Internet không?** Không; có internal LB.
46. **`port` và `targetPort` khác nhau?** Service frontend vs Pod backend port.
47. **`nodePort` có phải app listener port không?** Không.
48. **Named `targetPort` đòi gì?** Backing Pod khai named container port tương ứng.
49. **Service không có ready Endpoints có trả traffic tốt không?** Thường không, phải kiểm selectors/readiness.
50. **Ingress object cần gì để route hoạt động?** Ingress controller/IngressClass và actual proxy/LB.
51. **Gateway API cần gì?** GatewayClass/controller/listeners/routes.
52. **App không public TCP/8080 trực tiếp nhưng có thể public HTTPS/443 không?** Có qua Gateway/Ingress.
53. **`hostPort` khác NodePort thế nào?** Mapping gắn Pod/node vs Service dataplane port.
54. **`hostNetwork: true` có thể expose gì?** Process listener trực tiếp trên Node network interfaces.
55. **NetworkPolicy mặc định có deny mọi ingress không?** Không, nếu không có policy chọn Pod ingress thường non-isolated.
56. **NetworkPolicy có hiệu lực nếu CNI không triển khai không?** Không như mong đợi.
57. **`kubectl port-forward` mở listener ở đâu?** Máy chạy kubectl.
58. **Mặc định `kubectl port-forward --address` là gì?** localhost.
59. **`--address 0.0.0.0` nguy hiểm thế nào?** Có thể mở đường từ remote clients tới internal Service.
60. **Cần test gì để chứng minh least-exposure?** Positive/negative connectivity từ đúng source zones, IPv4/IPv6, TCP/UDP và verify actual runtime mapping.

## 39. Tài liệu chính thức và hướng dẫn tham chiếu

Các liên kết dưới đây là nguồn để kiểm **đúng phiên bản Docker/Kubernetes/CNI/cloud provider thực tế**. Hành vi network có thể thay đổi theo network driver, daemon options, kube-proxy/eBPF dataplane, OS, Docker Desktop/rootless và CNI. Trước khi chạy lệnh thật, kiểm tool version/`--help` và đọc security policies của môi trường.

### 39.1. Docker Engine và Dockerfile

- [Dockerfile reference — EXPOSE](https://docs.docker.com/reference/dockerfile/#expose) — ý nghĩa metadata, TCP/UDP và `-P`.
- [Docker build check — EXPOSE Invalid Format](https://docs.docker.com/reference/build-checks/expose-invalid-format/) — `EXPOSE` không nhận host-port mapping.
- [Docker — Running containers: Exposed Ports](https://docs.docker.com/engine/containers/run/) — `-p`, `-P` và host/container ports.
- [Docker — Port Publishing and Mapping](https://docs.docker.com/engine/network/port-publishing/) — host binding, IPv4/IPv6, direct routing, gateway modes và localhost security caveat.
- [Docker — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/) — isolation và reachability peers.
- [Docker — Host network driver](https://docs.docker.com/engine/network/drivers/host/) — host networking và bỏ qua `-p`.
- [Docker — Packet Filtering and Firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/) — Docker iptables/nftables semantics và DOCKER-USER.
- [Docker — Docker container run CLI](https://docs.docker.com/reference/cli/docker/container/run/) — `--publish`, `--expose`, network options.
- [Docker — Inspect object metadata](https://docs.docker.com/reference/cli/docker/inspect/) — `docker inspect` và runtime fields.
- [Docker — Network drivers overview](https://docs.docker.com/engine/network/drivers/) — bridge/host/none/overlay modes.
- [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/) — rootless constraints, network behavior.

### 39.2. Docker Compose

- [Docker Compose — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/) — default networks, service discovery, host vs container ports, `docker compose port`.
- [Compose file reference — Services](https://docs.docker.com/reference/compose-file/services/) — `expose`, `ports`, long syntax, `network_mode`.
- [Compose file reference — Networks](https://docs.docker.com/reference/compose-file/networks/) — network membership và `internal`.
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/) — kiểm parsed Compose model, chú ý secret values.
- [Docker Compose CLI — port](https://docs.docker.com/reference/cli/docker/compose/port/) — xác định actual published port.

### 39.3. Kubernetes

- [Kubernetes — Connecting Applications with Services](https://kubernetes.io/docs/tutorials/services/connect-applications-service/) — Pod IP, ports, networking.
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/) — ClusterIP, NodePort, LoadBalancer, ExternalName, targetPort.
- [Kubernetes — Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/) — L7 routing qua controller.
- [Gateway API — API Overview](https://gateway-api.sigs.k8s.io/concepts/api-overview/) — GatewayClass, Gateway và Routes.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — ingress/egress isolation và CNI caveats.
- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — shared network namespace trong Pod.
- [kubectl port-forward reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/) — `--address` và port-forward behavior.
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — DNS discovery, không tự là access control.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — privilege controls không thay networking.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — hạn chế hostNetwork/hostPort trong security policies theo version.

### 39.4. Bảo mật container tổng thể

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — threat modeling và runtime security.
- [Sigstore — Cosign verify](https://docs.sigstore.dev/cosign/verifying/verify/) — image digest/signature verification, độc lập với runtime host publishing.
- [CISA — SBOM resources](https://www.cisa.gov/sbom) — inventory of software components, không phải port inventory.

## 40. Tổng kết: xác nhận cổng ở ba tầng, rồi kiểm đúng đường truy cập

### 40.1. Bản đồ tư duy cuối bài

```mermaid
flowchart TD
    CODE["Application process"] --> LISTEN["Actual TCP/UDP socket\naddress + port + protocol"]
    IMAGE["Dockerfile EXPOSE metadata"] --> DISC["Runtime discoverability and -P"]
    LISTEN --> NET["Container/Pod namespace and network driver"]
    DISC --> PUBLISH["Optional Docker -p/-P or Compose ports"]
    NET --> PUBLISH
    NET --> SVC["K8s Service targetPort / EndpointSlices"]
    PUBLISH --> HOST["Host IP:published port"]
    SVC --> NODE["ClusterIP / NodePort / LB / Ingress / Gateway"]
    HOST --> ROUTE["Routing/IPv4/IPv6/firewall/SG"]
    NODE --> ROUTE
    ROUTE --> CLIENT["Authorized and unauthorized clients"]
    CLIENT --> EVID["Positive/negative connectivity tests"]
    EVID --> POLICY["Least exposure + auth/TLS + monitoring"]
```

Sơ đồ ghép các công nghệ để dễ học; **một deployment thực không đồng thời đi qua cả Docker `-p` và Kubernetes Service**. Mỗi nhánh là một lựa chọn kiến trúc, không phải chuỗi bắt buộc.

### 40.2. Năm câu hỏi trước khi đánh giá “đã mở cổng”

1. **Ứng dụng thật sự listen ở đâu?** Kiểm socket `IP:port/protocol` trong đúng container/Pod namespace và đúng process.
2. **Image chỉ khai báo gì?** `EXPOSE` không mở listener hay host port; `containerPort` trong Kubernetes cũng không tự tạo Service.
3. **Runtime đang publish/route gì?** Docker `-p/-P`, Compose `ports`, Kubernetes Service/NodePort/LB/Ingress/Gateway, hostNetwork/port-forward.
4. **Ai thực có đường truy cập?** Cùng bridge/Pod, same node, namespace khác, VPN, Internet IPv4/IPv6; xét firewall/CNI/SG/ACL, TCP/UDP và proxy.
5. **Chứng minh bằng cách nào?** Runtime inspect + listener state + positive test từ approved client + negative test từ unauthorized source + logs/config hashes.

### 40.3. Nguyên tắc tối thiểu

**Một — Không xem `EXPOSE` là security boundary.** Nó chỉ mang ý định của image, giúp tài liệu/`-P`, nhưng không có quyền quyết định app listen hoặc cổng public.

**Hai — Host publishing phải chủ ý và tường minh.** Tránh `-P` và all-interface mappings cho DB/metrics/admin/debug. Chỉ bind host loopback/private interfaces khi phù hợp, và kiểm Docker Engine version, IPv6/direct routing, firewall rules.

**Ba — Nội bộ không đồng nghĩa được tin cậy.** Service cùng Docker bridge/Compose network hoặc Kubernetes ClusterIP có thể reachable từ compromised peers. Dùng segmentation, NetworkPolicy nếu được CNI thực thi và application authentication.

**Bốn — Public entrypoint không nhất thiết dùng cùng port với app.** Một HTTPS Gateway:443 có thể route tới Service:80 → Pod:8080; app là public dù không có host-published TCP/8080. Ngược lại NodePort/hostNetwork/port-forward có thể tạo đường public ngoài thiết kế.

**Năm — Kiểm rủi ro bằng đường kết nối thực tế, không bằng một dòng YAML.** Ghi source, destination, address family, protocol, process, runtime mapping, route/ACL và kết quả positive/negative. Khi remediation, gỡ **đúng mapping/route/listener** và giữ rollout/rollback/audit.

### 40.4. Kết luận

**Bảo mật cổng container bắt đầu bằng việc phân biệt rõ ba tầng: tiến trình đang lắng nghe, image đang khai báo, và runtime/network đang thật sự công bố.** Trong DEVSECOPS_CONTAINER_SECURITY, một quyết định đáng tin phải nối **Dockerfile/EXPOSE → process socket → Docker/Compose/Kubernetes mapping → IPv4/IPv6 routing và firewall → client source → xác minh bằng evidence**, đồng thời không bỏ qua image trust, SBOM/CVE, secrets, Pod security, monitoring và ứng phó sự cố.

**Quy tắc dễ nhớ:** *Không hỏi chỉ “EXPOSE bao nhiêu?”. Hãy hỏi “Ai, từ đâu, dùng giao thức nào, có thể tới process nào qua đường nào — và bằng chứng nào xác nhận được?”.*









