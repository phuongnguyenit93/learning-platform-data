# Kiểm tra địa chỉ bind của ứng dụng và cổng được publish

Một ứng dụng web chạy bên trong Docker container và ghi log `Listening on http://127.0.0.1:8080`. Lệnh `docker ps` lại hiển thị `0.0.0.0:18080->8080/tcp`. Người quản trị thử `curl http://127.0.0.1:18080` trên Docker host thì lỗi kết nối, trong khi `docker exec ... curl http://127.0.0.1:8080` bên trong container trả HTTP 200. Liệu Docker đã hỏng NAT, cổng chưa được mở hay ứng dụng đang **chỉ bind vào loopback bên trong network namespace**?

Bài thuộc chương **Docker và container**, trong module **NETWORK_TROUBLESHOOTING**: rèn phương pháp chẩn đoán từ triệu chứng, phạm vi ảnh hưởng, IP/routing, TCP/TLS và HTTP, dùng phép đo, packet capture, socket table và log để tìm đúng chặng lỗi **trước khi sửa Docker Compose, firewall hay cấu hình server theo phỏng đoán**. Đề bài tập trung vào hai câu hỏi cần phân biệt: **process lắng nghe địa chỉ nào trong container?** Và **Docker đang publish địa chỉ/cổng nào trên host?**

> **Phạm vi và an toàn:** Mọi IP `192.0.2.10`, `198.51.100.20`, `2001:db8:100::10`, hostname `app.lab.test` và log ví dụ đều giả lập. Chỉ đọc container/network được giao quyền; việc publish port, khởi động container thử, chạy packet capture hoặc thay firewall cần được phép. Docker CLI có thể truy cập daemon từ xa với quyền quản trị host; tránh lệnh `docker rm`, `docker network prune`, `docker compose down`, xóa iptables/nftables hoặc thay rule sản xuất để “test nhanh”. Không công khai cổng ứng dụng chưa được xác thực ra Internet.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **địa chỉ bind của ứng dụng**, **container port**, **published host port**, **host bind address**, và **địa chỉ/port mà client kết nối**.
2. Diễn giải kết quả `docker ps`, `docker port`, `docker inspect`, `docker compose ps` và các ánh xạ `-p HOST_IP:HOST_PORT:CONTAINER_PORT`.
3. Chỉ ra vì sao `127.0.0.1` bên trong container **không phải** `127.0.0.1` của Docker host hoặc của container khác; xác định đúng network namespace.
4. So sánh ứng dụng bind `127.0.0.1`, `0.0.0.0`, một container IP cụ thể, `::1` và `::`, kể cả lưu ý `IPV6_V6ONLY`.
5. Thực hiện chuỗi phép thử **trong container → cùng Docker network → trên host → từ máy xa** để định vị chặng không kết nối được.
6. Phân biệt **không có listener**, **Docker không publish/wrong port**, **host-only binding**, **host firewall**, **container network policy**, **DNS**, **TLS** và **HTTP/application errors**.
7. Chẩn đoán các ngoại lệ **bridge/host/none networks**, Docker Compose, Docker Desktop, rootless Docker, reverse proxy, IPv6 và daemon ở máy từ xa.
8. Viết báo cáo có bằng chứng, kiểm tác động bảo mật, thử hồi quy sau thay đổi được duyệt.

## 2. Sơ đồ tinh thần: bốn chặng của một kết nối

Giả sử client bên ngoài gọi `http://192.0.2.10:18080`; Docker chạy trên host `192.0.2.10`, container có IP `172.18.0.2` và ứng dụng dự kiến nghe TCP/8080:

```text
Client / browser
  198.51.100.20:53000
       |
       | TCP SYN to 192.0.2.10:18080
       v
[1] Docker host / OS network namespace
    host IP 192.0.2.10, published TCP/18080?
    firewall, route, Docker port-forwarding / NAT / proxy
       |
       | forwarded toward 172.18.0.2:8080
       v
[2] Container network namespace (bridge example)
    eth0 172.18.0.2, lo 127.0.0.1
       |
       | packet destination 172.18.0.2:8080
       v
[3] Application socket in container
    LISTEN on 172.18.0.2:8080 or 0.0.0.0:8080?
    LISTEN only on 127.0.0.1:8080 would not match eth0 destination
       |
       v
[4] TLS, HTTP handler, backend, application response
```

Từ sơ đồ suy ra **bốn loại bằng chứng độc lập**:

| Chặng | Cần chứng minh | Không thể suy từ nó |
|---|---|---|
| **Ứng dụng** | Socket TCP/8080 bind local IP và family nào? | Cổng đã được Docker publish hay chưa |
| **Docker/container** | Container tham gia network nào, IP nào, port mapping nào? | Tiến trình thật sự đang accept TCP |
| **Host/đường truyền** | Packet tới host IP:host port? NAT/proxy/firewall có chuyển tiếp đúng không? | TLS và HTTP ở app sẽ thành công |
| **Application** | Sau TCP handshake, TLS/SNI/HTTP route/backend trả gì? | Mọi máy ngoài đều truy cập được cùng cổng |

`docker ps` hiển thị `0.0.0.0:18080->8080/tcp` chủ yếu cho biết **Docker được cấu hình publish cổng ở host**, không phải một phép kiểm health hoặc listener TCP thực ở container. Ngược lại, một dòng `LISTEN 0.0.0.0:8080` trong container **không chứng minh host port 18080 đã được publish**.

## 3. Container có network namespace riêng: “localhost” là ai?

### 3.1. Loopback nằm trong namespace hiện tại

Với container Linux chạy ở chế độ bridge thông thường, network namespace có interface `lo` riêng và interface ảo nối vào bridge:

```text
Host namespace                  Container namespace
  lo: 127.0.0.1                   lo: 127.0.0.1
  eth0: 192.0.2.10                eth0: 172.18.0.2
  bridge: 172.18.0.1              default route via 172.18.0.1
            |                         |
            +---------- veth ---------+
```

**`127.0.0.1` bên trong container trỏ tới chính container đó**, không trỏ về Docker host, container khác hay backend. Vì vậy:

- Bên trong container, `curl http://127.0.0.1:8080` có thể trả 200 khi app chỉ bind loopback.
- Từ host, `curl http://127.0.0.1:18080` đi qua host-published port rồi đến **container IP:8080**, không phải loopback trong container.
- Từ container B, `curl http://127.0.0.1:8080` tìm dịch vụ **của B**, không tự tìm dịch vụ của container A.
- `host.docker.internal` có thể là hostname trợ giúp để tới host trên một số nền tảng/cấu hình, **không** có nghĩa `localhost` tự đổi nghĩa.

Có ngoại lệ quan trọng: container dùng `--network host` **chia sẻ host network namespace** trên các nền tảng hỗ trợ; lúc đó `127.0.0.1` của process container là loopback của môi trường host network ấy và `-p` không có ý nghĩa thông thường. Không áp mô hình bridge để kết luận cho host/none/network namespace mode khác.

### 3.2. Container IP có thể thay đổi

`172.18.0.2` ở ví dụ chỉ là IP cấp cho container trên một user-defined bridge. Sau recreate hoặc thay network, IP có thể đổi; không nhét IP container động vào client URL sản xuất. Trong mạng Docker mà service discovery phù hợp, container dùng **tên service/container/alias** để liên lạc với nhau, còn client ngoài dùng DNS/VIP/host publish/reverse proxy theo kiến trúc.

Một host có thể có nhiều bridge networks, overlay network hoặc network namespace. `docker0` không luôn là bridge đang dùng: Compose thường tạo **user-defined bridge** `br-...`; rootless/Desktop có thêm tầng network riêng. Ghi network mode của **container đang lỗi** thay vì giả định mặc định.

## 4. Bind address của ứng dụng: cổng đang nghe ở đâu?

### 4.1. Một socket TCP không tự nghe mọi địa chỉ

| Local bind trong **container** | Họ | Ý nghĩa | Khi host publish → container eth0 IP |
|---|---|---|---|
| `127.0.0.1:8080` | IPv4 | Chỉ loopback container | **Thường không tới được** vì đích là container IP |
| `0.0.0.0:8080` | IPv4 | Wildcard các IPv4 local thích hợp | Có thể nhận TCP tới container IPv4 nếu network/policy đúng |
| `172.18.0.2:8080` | IPv4 | Một IPv4 cụ thể trong container | Nhận trên IP này, không bảo đảm nếu container IP đổi |
| `[::1]:8080` | IPv6 | IPv6 loopback container | Không phải IPv6 external listener |
| `[::]:8080` | IPv6 | IPv6 wildcard, có thể dual-mode tùy socket/platform | Cần xem `IPV6_V6ONLY` và thử IPv4 thực |
| `[2001:db8:...]:8080` | IPv6 | Một IPv6 cụ thể | Cần address tồn tại, route và Docker IPv6 network |

Khi Docker chuyển tiếp host port sang `172.18.0.2:8080`, app chỉ bind `127.0.0.1:8080` thường **không match địa chỉ đích**; đừng tự sửa Docker DNAT vì ứng dụng chỉ nhận loopback. Bản thân `0.0.0.0` là **địa chỉ wildcard khi bind**, không phải IP mà người dùng bên ngoài nên truy cập.

### 4.2. Log “Running on localhost” không luôn đủ

Một framework có thể ghi URL trình bày theo environment variables, trong khi socket thực được tạo ở địa chỉ khác. Một reverse proxy có thể listen `0.0.0.0:80` còn backend app nghe `127.0.0.1:8080` **trong cùng container** — trường hợp này hoàn toàn có thể đúng nếu proxy nội bộ nói chuyện qua loopback. Cần tìm **PID/process và port của tiến trình đang đứng sau host publish**, không nhìn mỗi một log dòng “Listening at”.

Nếu app hỗ trợ tham số kiểu `--host 0.0.0.0`, thay đổi đó có thể giúp nhận packet đến container IP, nhưng **chỉ làm khi thiết kế yêu cầu** và đã đánh giá auth/TLS/firewall. Đổi loopback sang wildcard có thể mở dịch vụ cho mọi peer trên Docker network, dù không publish ra host.

### 4.3. IPv6 wildcard không đương nhiên nhận IPv4

Một socket AF_INET6 bind `::` có thể nhận kết nối IPv4-mapped nếu dual-mode được hỗ trợ và `IPV6_V6ONLY=0`; nếu `IPV6_V6ONLY=1` thì nó chỉ nhận IPv6 trên chính socket đó. `ss` hiện `tcp6 LISTEN :::8080` **không đủ** kết luận app đang IPv6-only hoặc dual-stack. Một app có thể tạo cả AF_INET và AF_INET6 socket; Docker publish IPv4 và IPv6 cũng có thể khác nhau.

## 5. Publish port: ánh xạ ở **host**, không phải đổi socket ứng dụng

### 5.1. Cú pháp cần đọc chính xác

```text
docker run -p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL] IMAGE ...

Ví dụ:
-p 18080:8080/tcp
-p 127.0.0.1:18080:8080/tcp
-p 192.0.2.10:18080:8080/tcp
-p '[::1]:18080:8080/tcp'  # khả năng IPv6 phụ thuộc Docker setup
```

| Cấu hình publish | Khả năng lắng nghe ở host | Ý nghĩa bảo mật/vận hành |
|---|---|---|
| `-p 18080:8080` | Theo mặc định thông dụng, bind trên các host addresses thích hợp, thường hiển thị `0.0.0.0:18080` và có thể `[::]:18080` | Có thể lộ dịch vụ tới mạng ngoài, phụ thuộc IPv6/daemon/firewall |
| `-p 127.0.0.1:18080:8080` | Chỉ IPv4 loopback host theo cấu hình thông dụng | Phù hợp local reverse proxy/tunnel; không kỳ vọng remote client vào host IP |
| `-p 192.0.2.10:18080:8080` | Chọn một IPv4 local của host | Client phải tới đúng host address và có route/policy |
| `-p '[::1]:18080:8080/tcp'` | IPv6 loopback khi engine/network hỗ trợ | Không tương đương IPv4 loopback |
| Không `-p`/`--publish` | Không có mapping publish tự động | Container peer cùng network vẫn có thể tới container port nếu app listen |
| `-P` | Publish **các port được khai báo EXPOSE** đến host port ngẫu nhiên khả dụng | Phải đọc port thực bằng `docker port`; không giả định số host port |

**Số trước dấu hai chấm cuối là HOST_PORT**, số cuối là **CONTAINER_PORT**. Nếu application listen TCP/8080 nhưng cấu hình `-p 18080:80`, Docker chuyển gói tới container port 80 — hoàn toàn khác với listener 8080. Mapping có thể tồn tại mà không có process phục vụ port đích.

### 5.2. TCP và UDP là hai ánh xạ riêng

`-p 18080:8080/tcp` không publish UDP/8080. Nếu ứng dụng dùng QUIC/HTTP3 UDP/443, cần xét UDP port bind/publish/chính sách riêng. Một `Test-NetConnection` hay TCP `curl` thành công không chứng minh UDP/QUIC tới được. Đừng gửi UDP payload ngẫu nhiên rồi kết luận port “đóng” chỉ vì ứng dụng không phản hồi; kiểm giao thức và log hợp lệ.

### 5.3. `EXPOSE` và Compose `expose` không giống `ports`

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
EXPOSE 8080/tcp
CMD ["python3", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
```

`EXPOSE 8080` trong Dockerfile là **metadata/documentation** về port dự định sử dụng. Nó **không** khiến Python phải listen, và **không** tự publish port lên Docker host. `docker run -P` có thể dựa vào metadata `EXPOSE` để publish cổng tự động; còn `docker run -p ...` là ánh xạ tường minh.

Trong Compose, `expose: ["8080"]` mô tả port ở service/container; nó **không tạo host-published port** như `ports:`. Container ở cùng Docker network có thể tới những cổng không được `EXPOSE` nếu ứng dụng lắng nghe và policy cho phép; `EXPOSE` không phải firewall ACL.


## 6. Lệnh quan sát Docker đầu tiên: mapping, mode, trạng thái

Bước đầu phải thu thông tin từ **đúng Docker daemon và container**. Với Docker CLI, câu hỏi “host là máy nào?” rất quan trọng: `docker context` hoặc biến `DOCKER_HOST` có thể trỏ tới daemon **ở máy khác**, còn `127.0.0.1` của terminal dùng `curl` là máy cục bộ đang chạy terminal.

### 6.1. Trước hết, chốt đúng daemon và service

```bash
# Chỉ đọc; ghi context đang active
docker context show
docker context ls

# Liệt kê container và mapping, kèm trạng thái
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'

# Khi được quyền xem đúng container/service
docker inspect --format '{{.State.Status}}' web-app
docker inspect --format '{{.HostConfig.NetworkMode}}' web-app
docker inspect --format '{{json .NetworkSettings.Ports}}' web-app
docker inspect --format '{{json .HostConfig.PortBindings}}' web-app
```

`web-app` là tên giả định. `docker inspect` có thể xuất cả environment/secrets, mount paths, private addresses và metadata nhạy cảm nếu đọc toàn bộ; ưu tiên **các trường có mục đích rõ** và chỉ chia sẻ phần đã che dữ liệu nhạy cảm. Lệnh `docker context ls` có thể lộ tên endpoint/username trong log; không chép nguyên ra ticket công khai.

Đừng coi `State.Status=running` là bằng chứng ứng dụng **ready**. Container có thể chạy mà process port 8080 chưa bind, khởi động chậm, bị OOM/throttle, đang crash-loop hoặc health check thất bại. Kiểm `docker ps`/`docker inspect` cùng process logs và listener.

### 6.2. Phân biệt container port, host port và host IP

```bash
docker port web-app
docker port web-app 8080/tcp

# Số port/protocol mà Docker được cấu hình publish
docker inspect --format '{{json .NetworkSettings.Ports}}' web-app
```

Kết quả mô phỏng:

```text
$ docker port web-app 8080/tcp
127.0.0.1:18080

$ docker ps --format 'table {{.Names}}\t{{.Ports}}'
NAMES     PORTS
web-app   127.0.0.1:18080->8080/tcp
```

Điều này có nghĩa **host IPv4 loopback 18080** được map tới **container TCP/8080**. Máy khác gọi `192.0.2.10:18080` không nên mặc định có quyền/khả năng tới qua mapping loopback. Nếu app chỉ bind `127.0.0.1:8080` **trong container**, kể cả host `127.0.0.1:18080` cũng có thể thất bại.

### 6.3. Kết quả `docker inspect` nào phù hợp với câu hỏi?

| Thuộc tính | Dùng để kiểm | Giới hạn |
|---|---|---|
| `.HostConfig.NetworkMode` | Bridge/host/none/container sharing và tên network mode | Không thay thế quan sát đường đi thực |
| `.NetworkSettings.Networks` | Mạng container tham gia, IP/gateway theo mạng | IP container có thể thay khi recreate |
| `.NetworkSettings.Ports` | Port bindings thấy từ runtime container | Không đảm bảo process đã listen |
| `.HostConfig.PortBindings` | Ý định bind host IP/port từ container config | Kiểm kết hợp runtime và host policy |
| `.Config.ExposedPorts` | Metadata các container port đã khai báo | Không có nghĩa host publish hoặc app đang nghe |
| `.State.Health.Status` | Kết quả health check nếu được cấu hình | Health check có thể chỉ gọi loopback, bỏ qua lỗi publish |
| `.State.ExitCode`/`.State.OOMKilled` | Process exit/OOM có thể giải thích cổng không sẵn sàng | Cần log và timeline để gắn với incident |

Nếu một field không có/giá trị `null`, không tự suy lỗi; tùy container network mode, engine và runtime, cấu trúc thông tin khác nhau. Rootless Docker và Docker Desktop cũng có thể hiển thị mapping/đường đi khác Docker Engine Linux native.

### 6.4. `docker logs` là bằng chứng hỗ trợ, không phải socket table

```bash
# Chỉ đọc log phần mới nhất của container đã được cấp quyền
docker logs --tail 80 --timestamps web-app

# Nếu có health check
docker inspect --format '{{json .State.Health}}' web-app
```

Log `Server started at 127.0.0.1:8080` gợi ý loopback bind; log `Listening on 0.0.0.0` gợi ý wildcard, nhưng cần xác nhận **socket đang chạy** và PID hiện tại vì process có thể restart, log cũ thuộc lần deploy trước, hoặc logger in sai địa chỉ.

**Không thực hiện `docker restart` ngay khi thấy 502/connection refused**. Restart có thể xóa trạng thái sự cố, đổi container IP, rơi kết nối và khiến lỗi tái hiện khó hơn.

## 7. Kiểm tra địa chỉ bind **bên trong** container

### 7.1. Ưu tiên socket table và đúng port/process

```bash
# Chỉ đọc; tool availability phụ thuộc base image
docker exec web-app sh -c 'ss -lntp || netstat -lntp'

# Nếu không có ss/netstat, xem file kernel trong network namespace
docker exec web-app sh -c 'cat /proc/net/tcp; cat /proc/net/tcp6'

# Nếu image có curl, thử loopback và container IP từ chính namespace
docker exec web-app sh -c 'curl -4 -v --connect-timeout 3 http://127.0.0.1:8080/health'
```

**Giới hạn:** image distroless/scratch thường không có `sh`, `ss`, `netstat`, `curl`, `ip` hoặc `ping`. Không tự cài gói/copy binary vào container production chỉ để chẩn đoán. Có thể đọc socket bằng công cụ host/namespace được phép, dùng quan sát ở app log hoặc một debug container trong lab theo quy trình riêng; không coi “`exec: sh not found`” là network error.

`/proc/net/tcp`/`tcp6` là dữ liệu thô: địa chỉ/port mã hex, trạng thái `0A` tương ứng LISTEN trong biểu diễn kernel Linux. Một dòng cho `127.0.0.1:8080` có thể hiển thị IPv4 address theo byte order little-endian là `0100007F:1F90`; wildcard có thể là `00000000:1F90`. **Không** khẳng định đọc được process/PID hay trạng thái health chỉ từ những con số đó.

### 7.2. Kiểm hai địa chỉ trong cùng namespace

Nếu đã xác nhận container IP là `172.18.0.2` và trong image có `curl`:

```bash
docker exec web-app sh -c 'curl --noproxy "*" -4 -v --connect-timeout 3 http://127.0.0.1:8080/health'
docker exec web-app sh -c 'curl --noproxy "*" -4 -v --connect-timeout 3 http://172.18.0.2:8080/health'
```

| Loopback container | Container eth0 IP | Giả thuyết có cơ sở |
|---|---|---|
| HTTP 200 | Connection refused | App có thể bind loopback-only; xác minh `ss` và host firewall |
| HTTP 200 | HTTP 200 | App có thể bind wildcard hoặc nhiều local IP/socket |
| Refused | HTTP 200 | App có thể bind một địa chỉ cụ thể hoặc hostname resolve khác |
| Cả hai refused | Process chưa listen, sai port, process chết hoặc active reject |
| Timeout | Timeout | Firewall/route/sidecar policy hoặc điểm đo chưa đúng; xem SYN |

Hai phép thử **từ cùng container** giúp phân biệt socket local nhưng chưa kiểm host publish. Chúng cũng không chứng minh app đã trả HTTP đúng nghiệp vụ khi `/health` được mock hoặc sidecar trả đáp ứng; đối chiếu PID/log.

### 7.3. Cẩn thận khi process nghe trên nhiều địa chỉ

Một app có thể mở `127.0.0.1:8080` cho admin API và `0.0.0.0:8000` cho traffic người dùng. Host mapping `18080:8080` có thể đang trỏ vào **port quản trị**. Kiểm đúng host port→container port→process name, không thay mọi listener thành wildcard vì nhìn thấy một HTTP health-check thành công.

Nếu có reverse proxy/nginx bên trong container nghe `0.0.0.0:80` và upstream app loopback `127.0.0.1:8080`, mapping hợp lệ thường phải trỏ tới **proxy port 80**, không phải backend 8080, trừ khi thiết kế yêu cầu bỏ qua proxy (thường không an toàn).

## 8. Kiểm host-published port và nguồn truy cập

### 8.1. Chuỗi thử từ gần đến xa

Giả sử `docker port web-app 8080/tcp` cho `127.0.0.1:18080`:

```bash
# Chạy trên chính Docker host, không phải bên trong container
curl --noproxy '*' -4 -v --connect-timeout 3 \
  http://127.0.0.1:18080/health

# Nếu mapping thực sự bind địa chỉ host routable 192.0.2.10
curl --noproxy '*' -4 -v --connect-timeout 3 \
  http://192.0.2.10:18080/health
```

Từ máy khác trong cùng mạng, với sự cho phép:

```bash
curl --noproxy '*' -4 -v --connect-timeout 3 \
  http://192.0.2.10:18080/health
```

**Không dùng máy khác truy cập `127.0.0.1:18080` để test Docker host**: loopback ở máy client là **máy client**. Nếu Docker daemon chạy remote, lệnh `docker ps` trên laptop vẫn điều khiển remote host; lệnh `curl localhost` trên laptop kiểm **laptop**, không phải daemon host.

### 8.2. Đọc kết quả TCP riêng với HTTP

| Client nhận | Tầng có thể đã tới | Bước phân biệt |
|---|---|---|
| `Connection refused` / RST | Có active reject hoặc không listener trên một IP:port | Capture ai phát RST, mapping, socket, firewall REJECT |
| `Connection timed out`, SYN retransmit | TCP chưa xong, chưa định vị điểm mất | Client egress, host ingress, firewall/NAT egress, container ingress |
| HTTP `200` | Có responder ở đường đã thử | Kiểm có đúng app/backend và yêu cầu nghiệp vụ |
| HTTP `404`/`401`/`403` | TCP và HTTP responder tồn tại | Path, Host, auth, proxy/WAF |
| HTTP `502`/`504` | Thường proxy/upstream lỗi sau khi client tới proxy | Proxy→backend network và application logs |
| TLS certificate error | TCP tới một TLS endpoint đã xảy ra | SNI, cert chain/SAN, trust store, protocol |
| `Could not resolve host` | DNS trước TCP | Resolver/hosts/proxy, không quy lỗi Docker publish |

`curl` qua HTTP proxy có thể kết nối **proxy** thay vì đích mong muốn. `--noproxy '*'` được dùng trong ví dụ để yêu cầu đi trực tiếp, nhưng phải tuân thủ chính sách tổ chức: **không bypass proxy bảo mật bắt buộc** ở môi trường thật; nếu chính sách yêu cầu proxy, ghi rõ đích từng TCP hop và đo thêm từ máy được phép đi trực tiếp.

### 8.3. Xem host socket table nhưng biết giới hạn

```bash
# Linux Docker host: quan sát socket đang LISTEN
sudo ss -lntp

# Chỉ đọc rule/config nếu được cấp quyền, không sửa
# Firewall/NAT có thể do iptables/nftables hoặc backend khác quản lý
sudo nft list ruleset
```

**Không thấy `LISTEN :18080` trong `ss` không tự chứng minh Docker chưa publish.** Một số Docker Engine Linux forward bằng kernel NAT mà **không cần userland TCP listener** trên host. Ngược lại, có `docker-proxy LISTEN` cũng không chứng minh app bên trong đang nhận. `docker port` và config runtime là bằng chứng ánh xạ; packet trace và kết nối thật xác nhận forwarding.

Khi Docker dùng userland proxy, rootless forwarding, Docker Desktop VM hoặc daemon/network backend khác, cách mapping hiện ra trong `ss`/`iptables`/`nft` có thể khác. Không áp một lệnh firewall duy nhất như “nguồn chân lý” cho mọi nền tảng.

## 9. Ma trận chẩn đoán năm điểm: tìm chặng lỗi đầu tiên

| Điểm thử | Nguồn | Đích | Nếu OK | Nếu FAIL |
|---|---|---|---|---|
| A | Bên trong container | `127.0.0.1:8080` | App có thể nhận loopback | Sai port/process/loopback bind/host policy |
| B | Trong container hoặc peer được phép | `172.18.0.2:8080` | App nhận trên container-facing IP | Nghi bind loopback-only hoặc container filter |
| C | Docker host | `127.0.0.1:18080` | Local host publication có phản hồi | Mapping/host address/forwarder/protocol |
| D | Docker host | `192.0.2.10:18080` | Publication trên IP host này có phản hồi | Host IP binding/firewall/routing |
| E | Client từ xa | `192.0.2.10:18080` | End-to-end với source đó | Edge firewall/route/security group/ACL |

**Bảng giả định** host publish tới IPv4 container IP. Với mapping host-only `127.0.0.1`, kết quả D/E **không được kỳ vọng thành công**. Với `--network host` hoặc Docker Desktop/rootless, đường đi khác; phải thay điểm thử theo topology.

Đừng lặp đi lặp lại một URL mà không thay đổi **vị trí nguồn**. Cần phép thử phù hợp ở mỗi ranh giới. Khi app nằm sau reverse proxy, lặp lại ma trận cho **front-end→backend** chứ không đồng nhất proxy port 80 với app port 8080.


## 10. Docker Compose: `ports`, `expose` và cấu hình đang chạy

### 10.1. Ví dụ Compose chỉ publish cho Docker host

```yaml
services:
  web:
    image: example/web:1.0      # Image giả lập, không dùng trực tiếp
    ports:
      - "127.0.0.1:18080:8080"
    expose:
      - "8080"
    networks:
      - app-net

  worker:
    image: example/worker:1.0   # Image giả lập
    networks:
      - app-net

networks:
  app-net:
    driver: bridge
```

Trong ví dụ:

- `web` cần lắng nghe ở **container port 8080** trên địa chỉ được kết nối tới (thường `0.0.0.0:8080` với IPv4 bridge).
- `127.0.0.1:18080:8080` giới hạn host publication vào IPv4 loopback host trong mô hình thông thường; nó **không** biến app trong container thành listener `127.0.0.1:8080`.
- `worker` cùng `app-net` có thể gọi `http://web:8080` qua Docker DNS và mạng nội bộ; **không** cần gọi `localhost:18080`.
- `expose` là khai báo port ở service/container, **không tạo host-published port** và không đóng vai trò firewall ACL.
- Image và network trong ví dụ chỉ để giải thích; không đưa Compose này vào production nếu chưa có yêu cầu, quyền và thiết kế an ninh.

### 10.2. Kiểm cấu hình runtime thay vì đoán theo Compose file

```bash
# Chỉ đọc trong project đã được giao quyền
docker compose ps
docker compose port web 8080
docker compose logs --tail 80 --timestamps web

# Khi biết container thực tương ứng với service
docker port web-app
docker inspect --format '{{json .NetworkSettings.Ports}}' web-app
```

Một file Compose vừa chỉnh chưa chắc đã được triển khai. Thay đổi port/network thường cần recreate container; **không tự `docker compose down`, `up --force-recreate` hay restart** để thử nếu chưa có change. Với nhiều Compose project, profiles, override file hoặc service cùng tên, ghi rõ tên project và container ID thực.

`docker compose config` có thể in cấu hình đã nội suy biến môi trường và thông tin nhạy cảm; nếu được phép xem, tránh dán toàn bộ vào ticket. `docker compose run` tạo one-off container và **thường không tự publish các service ports** như khi `up`; so sánh two run modes mà không ghi khác biệt sẽ dẫn tới kết luận sai.

### 10.3. Bảng phân biệt nhanh

| Thành phần | Trả lời câu hỏi nào? | Điều không bảo đảm |
|---|---|---|
| Dockerfile `EXPOSE 8080` | Image công bố port dự định | Host đang publish |
| Compose `expose: ["8080"]` | Service mô tả container port | Host có `:8080` listener |
| Compose `ports: ["18080:8080"]` | Host port map tới container port | App có bind đúng container IP |
| Compose `ports: ["127.0.0.1:18080:8080"]` | Host bind loopback trong cấu hình thông dụng | Remote LAN có quyền truy cập |
| `docker compose port web 8080` | Runtime published address/port | HTTP health check thành công |
| `docker compose run web` | One-off container thử nghiệm | Bắt chước chính xác publication của `up` |

## 11. Container-to-container: tên service, container port và cùng network

### 11.1. Đường đi của một request nội bộ

```text
worker container -- Docker DNS "web" -> 172.18.0.2:8080 --> web container
                                      (container port)
```

Trên user-defined bridge thông dụng, container cùng network có thể phân giải service/network alias và kết nối trực tiếp bằng **container port**. Nếu worker gọi `web:18080`, sai vì 18080 trong ví dụ là host port, không phải port nơi app đang listen. Nếu worker gọi `localhost:18080`, nó tìm một listener của **worker**, không phải web.

### 11.2. Phép thử từ container ngang hàng

```bash
# Chỉ khi worker có sẵn curl và bạn được phép thực thi
docker exec worker sh -c 'curl --noproxy "*" -v --connect-timeout 3 http://web:8080/health'

# Read-only network metadata; chỉ xem đúng container đã giao
docker inspect --format '{{json .NetworkSettings.Networks}}' worker
docker inspect --format '{{json .NetworkSettings.Networks}}' web-app
```

Nếu `web` không resolve, kiểm Docker network membership/alias và embedded DNS; **không sửa bind ngay**. Nếu resolve đúng IP nhưng TCP refused, kiểm app port/listener và active REJECT. Nếu timeout, kiểm route/network isolation/firewall/packet trace. `ping` OK không chứng minh TCP/8080 OK, `ping` lỗi cũng không chứng minh Docker DNS hay TCP hỏng.

### 11.3. Phạm vi bảo mật của host-only publication

Host publish `127.0.0.1:18080` **không tự ngăn** các container khác trên cùng Docker network truy cập `web:8080`. Mạng Docker có chức năng phân đoạn riêng, nhưng một port không `EXPOSE` vẫn có thể nhận kết nối nội bộ nếu app đang listen và policy cho phép. Với endpoint quản trị hoặc chứa dữ liệu nhạy cảm, cần authentication, segmentation, ACL và log, không dựa một mình vào `EXPOSE`/`ports`.

## 12. Docker network mode: đừng áp mô hình bridge cho mọi container

| Mode | Đặc điểm | Hướng kiểm |
|---|---|---|
| **bridge** | Namespace riêng, container IP, host forwarding cho published port | So container bind, IP, host mapping |
| **user-defined bridge** | Namespace riêng và Docker DNS/aliases trong network | Peer gọi service name:container port |
| **host** | Chia sẻ host network namespace trên nền tảng hỗ trợ | App bind trực tiếp host IP/loopback; không áp `-p` như NAT bridge |
| **none** | Không có network outside thông thường, chủ yếu loopback | Không kỳ vọng remote host/peer kết nối |
| **container:ID/NAME** | Hai container chia sẻ network namespace | Localhost và port namespace có thể chung |
| **macvlan/ipvlan** | L2/L3 address/routing đặc thù | Kiểm topology, không suy Docker bridge NAT |
| **overlay/swarm** | Multi-host và có thể routing mesh/ingress publish | Phân biệt service published port với task listener |

### 12.1. Host networking và shared namespace

Ở native Linux, container `--network host` chia sẻ network namespace host: `127.0.0.1` của process container là host loopback, không có container `172.x` đi qua `-p` bridge mapping. `network_mode: host` kết hợp Compose `ports` như NAT bridge có thể bị bác là cấu hình không hợp lệ hoặc không có ý nghĩa mong đợi tùy phiên bản; thay mô hình kiểm trước khi thử.

Với `--network container:other`, hai process có thể truy cập nhau qua `127.0.0.1` **do chia sẻ namespace**, khác hai bridge container độc lập. `none` lại không cung cấp route bên ngoài như bridge. Không tự bật host networking để sửa lỗi publish vì host-mode thay ranh giới an ninh và có thể gây xung đột port.

### 12.2. Swarm, overlay và các mạng đặc biệt

Khi dùng Swarm ingress/routing mesh, request tới published service port có thể được điều phối tới task trên node khác; socket backend có thể không nằm trên host đang nhận kết nối. Với macvlan/ipvlan, container có địa chỉ và routing riêng, đường host↔container có thể chịu các giới hạn giao tiếp đặc thù. Cần xác định đúng mode bằng `docker inspect` và tài liệu cấu hình của môi trường; không lấy `docker0` làm điểm bắt mặc định trong mọi trường hợp.


## 13. Docker Desktop, rootless và remote daemon: địa chỉ host ở đâu?

### 13.1. Docker Desktop trên Windows/macOS

Docker Desktop thường vận hành Linux containers trong một môi trường Linux VM; host OS có lớp port forwarding thích hợp. Vì vậy:

- `localhost:18080` trên Windows/macOS host có thể kết nối qua published port, nhưng `docker0`/veth Linux **không nhất thiết xuất hiện như interface trong host OS**.
- Container IP kiểu `172.18.0.2` thấy trong `docker inspect` **không bảo đảm truy cập trực tiếp được** từ Windows/macOS host, nhất là khi kết nối từ LAN.
- Packet capture trên host OS và trên Linux VM/container có thể quan sát những địa chỉ, NAT/proxy và hop khác nhau; phải ghi điểm bắt chính xác.
- Local host firewall, Docker Desktop forwarding và chính sách VPN có thể ảnh hưởng host-published port riêng với filter Linux của container.

Khi Windows host `curl localhost:18080` OK nhưng máy LAN không truy cập được Windows host IP:18080, kiểm **host port bind và Windows firewall/network profile** trước, không chỉ Docker Linux bridge. Cần phân biệt `127.0.0.1` với `::1` vì một phép thử dùng IPv6 localhost có thể khác mapping chỉ IPv4.

### 13.2. Rootless Docker

Rootless Docker có thể dùng các cơ chế user-space forwarding và network stack không giống rootful Docker Engine Linux. `docker port` vẫn hữu ích để thấy mapping, nhưng host `ss` và `iptables -t nat` có thể không cho cùng dấu vết như Docker rootful. Không kết luận “không thấy DNAT rule nên cổng chưa publish” khi engine dùng rootless forwarding/VM.

Khi một port thấp (privileged) không bind được, nguyên nhân có thể là quyền/chính sách của host hoặc forwarding backend; kiểm startup error/log/runtime mapping. Đừng tăng đặc quyền daemon toàn hệ thống hoặc thay sysctl để thử khi chưa có thiết kế an ninh.

### 13.3. `host.docker.internal` là chiều container → host

Trong Docker Desktop, `host.docker.internal` thường giúp một container truy cập host; trên native Linux, có thể cần cơ chế `host-gateway`/cấu hình phù hợp. Nó **không** làm cho `127.0.0.1` trong container trở thành loopback của host. Nếu app trong container gọi DB trên host, phải kiểm DB bind/route/firewall trên **host**, không áp phép chữa host publish của web service cho kết nối chiều ngược.

### 13.4. `docker context` có thể trỏ máy khác

```text
Laptop:
  docker context show -> remote-prod
  docker ps -> trạng thái container trên REMOTE SERVER
  curl http://127.0.0.1:18080 -> kiểm LAPTOP

Remote server:
  docker port web-app -> 127.0.0.1:18080
  127.0.0.1 trên remote server là loopback SERVER, không phải laptop
```

Khi cần thử cổng remote host loopback, dùng kênh quản trị/tunnel **được phép**, không tự đổi bind sang `0.0.0.0` để laptop truy cập thuận tiện. Ghi tên daemon/context vào mọi biên bản chẩn đoán nhiều môi trường.

## 14. IPv4/IPv6 và published host ports

### 14.1. Đừng đồng nhất `0.0.0.0` với `::`

`docker ps` trên một số cấu hình có thể hiện:

```text
0.0.0.0:18080->8080/tcp, [::]:18080->8080/tcp
```

Điều đó phản ánh host publication qua IPv4 và IPv6 **theo cấu hình được Docker báo**, không chứng minh IPv6 ứng dụng backend đang nghe native IPv6. Tùy platform, userland proxy và bridge IPv6 settings, client IPv6 có thể được chuyển tiếp qua backend IPv4, hoặc IPv6 path không hoạt động như mong đợi. Cần thử end-to-end **riêng hai family** với đúng source và target.

```bash
# Chạy nơi được phép, đúng host service và đúng DNS view
curl --noproxy '*' -4 -v --connect-timeout 3 \
  http://192.0.2.10:18080/health

# Nếu host thực có IPv6 global và đã publish IPv6
curl --noproxy '*' -6 -g -v --connect-timeout 3 \
  'http://[2001:db8:100::10]:18080/health'
```

`2001:db8::/32` là dải dành cho tài liệu, không phải IPv6 Internet có thể kết nối thật. Không coi `curl -4` thành công là IPv6 đã tốt. Với URL HTTPS, dùng đúng hostname/SNI/Host và trust store, không bật `-k` để bỏ qua chứng thư.

### 14.2. Một IPv6 socket có thể dual-mode hoặc v6-only

Trong container Linux, `[::]:8080` là AF_INET6 wildcard; per-socket `IPV6_V6ONLY` quyết định việc nhận IPv4-mapped nếu platform hỗ trợ. Nếu IP forwarding Docker bridge đích là container IPv4 `172.x:8080`, app chỉ v6-only có thể từ chối dù `ss -6` cho thấy LISTEN. Kiểm socket option hoặc **kết nối IPv4 trực tiếp tới container IP** trong namespace/peer phù hợp trước khi đổi cấu hình.

Việc có IPv6 ở Docker host khác với IPv6 address/route trong container. Cấu hình network IPv6, DNS AAAA, v6 route, firewall và published host IP đều cần được phân biệt. Một host publish trên `::1` không mặc định nhận IPv4 `127.0.0.1`.

## 15. Packet capture đa điểm: SYN mất ở đâu?

### 15.1. Từ TCP timeout đến topology có bằng chứng

Giả sử máy client `198.51.100.20` gọi Docker host `192.0.2.10:18080`, Docker chuyển đến container `172.18.0.2:8080`. Nếu client liên tục retransmit SYN, cần quan sát:

```text
Client           Host external NIC          Docker bridge/veth       Container
  | SYN :18080  ------>|                         |                    |
  |                    | DNAT/proxy tới :8080     |                    |
  |                    |---------- SYN --------->|--- SYN :8080 ----->|
  |                    |                         |  app bind đúng?     |
  |                    |<--------- SYN-ACK/ RST? |<-------------------|
  |<---- SYN-ACK/RST? --|                         |                    |
```

**Một điểm capture không đủ phân biệt mọi nhánh**. Nếu host external NIC không nhận SYN, xem client route/ACL/upstream firewall. Nếu host nhận nhưng bridge/veth không thấy, xem host publish/NAT/firewall/routing. Nếu container nhận SYN nhưng trả RST, xem socket/process hoặc active reject. Nếu TCP handshake xong, chuyển sang TLS/HTTP thay vì tiếp tục đổ lỗi publish.

### 15.2. Thu capture có phạm vi

Trên Linux host có quyền capture, ví dụ:

```bash
# NIC ngoài của Docker host: source/client -> host published port
sudo tcpdump -ni eth0 -tttt -c 100 \
  'tcp and port 18080 and host 198.51.100.20'

# Docker bridge thực: packet đã chuyển tới container port
# Thay br-xxxxxxxxxxxx bằng interface network đã xác minh
sudo tcpdump -ni br-xxxxxxxxxxxx -tttt -c 100 \
  'tcp and port 8080'

# Nếu cần cả ICMP và TCP, chỉ trong scope được phép
sudo tcpdump -ni eth0 -tttt -c 120 \
  '(tcp and port 18080) or icmp or icmp6'
```

**Không đoán network interface**: Compose thường tạo `br-...`, Docker Desktop không lộ bridge như Linux native trên host OS, rootless có đường forwarding khác. `tcpdump -i any` có thể ghi **một packet nhiều lần** khi đi qua nhiều interface trong cùng host; không đếm bản lặp thành TCP retransmission. BPF lọc theo `host 198.51.100.20` trên container bridge có thể bỏ sót packet đã bị NAT/source-proxy thay địa chỉ; điều chỉnh filter dựa trên **tuple ở từng chặng**, không dùng một filter cho mọi nơi.

Khi capture trên sender host, TSO/GSO có thể cho thấy packet lớn hơn MTU trước NIC segmentation; checksum offload có thể khiến Wireshark báo checksum sai dù on-wire hợp lệ. Không tắt offload production chỉ để làm PCAP đẹp.

### 15.3. Ma trận packet thường gặp

| Quan sát | Giả thuyết chính | Phép kiểm kế tiếp |
|---|---|---|
| SYN không tới Docker host external | Upstream route/firewall/VPN/security group | Client egress và network path |
| SYN tới host, không thấy packet tới container side | Publish/NAT/forwarding/firewall hoặc capture sai | `docker port`, rule/counters, chính xác interface |
| SYN tới container eth0, host/container gửi RST | App không listen IP:port đó hoặc active reject | `ss` trong namespace, ai phát RST |
| SYN tới container, không có SYN-ACK/RST | Container ingress filter, app/network stack, capture thiếu | Container counters/firewall/stack |
| SYN-ACK rời container nhưng client không nhận | Return path/NAT/stateful filter | Host ingress/egress NAT, reverse route |
| TCP OK, HTTP 502 từ reverse proxy | Proxy→backend lỗi, không phải TCP publish frontend | Proxy upstream logs, backend socket |
| Client nói timeout, host thấy HTTP response | Client path/proxy/capture khác, ứng dụng retry | Cùng 5-tuple, time, source network |

NAT translation có thể đổi IP/port giữa host và container; **không dùng TCP stream index trong Wireshark giữa hai PCAP làm định danh toàn cục**. Dùng original/translated tuple, TCP seq/ack, timestamp và conntrack/forwarder logs nếu được phép.

## 16. Host firewall, Docker NAT và rủi ro mở cổng

### 16.1. Published port là một ranh giới an ninh

`-p 18080:8080` không chỉ “đánh dấu container port”; nó có thể khiến service nhận kết nối từ các network interfaces của host. Nếu app không có authentication, TLS, rate limit hoặc firewall phù hợp, mở host port ra LAN/WAN có thể làm lộ dịch vụ quản trị.

Cần phân biệt **địa chỉ app bind** và **địa chỉ host publish**:

| App bind | Host publish | Kiểm soát truy cập kỳ vọng |
|---|---|---|
| `0.0.0.0:8080` trong container | `127.0.0.1:18080` | Host local publish, nhưng peer trên Docker network có thể vẫn tới app |
| `0.0.0.0:8080` | `0.0.0.0:18080` | Có khả năng phục vụ nhiều host interfaces, yêu cầu firewall/ACL |
| `127.0.0.1:8080` | `0.0.0.0:18080` | Mapping rộng nhưng app chỉ loopback container nên thường fail |
| `0.0.0.0:8080` | Không publish | Container peer cùng network có thể tới, bên ngoài qua host port không tự có |

Host-published loopback là một lớp giới hạn hữu ích nhưng **không thay authentication/authorization và network segmentation**. Một số lịch sử Docker networking có hành vi khác kỳ vọng trong các tình huống L2/phiên bản nhất định; vì vậy luôn kiểm access từ nguồn không được phép nếu bảo mật là yêu cầu.

### 16.2. Docker có thể xử lý traffic qua FORWARD thay vì INPUT

Trên Linux Engine kiểu bridge, Docker có thể thiết lập NAT/forwarding rules riêng; packet đến host port sau DNAT được xử lý qua **FORWARD** thay vì firewall **INPUT** thuần. Do đó một công cụ cấu hình firewall như UFW chỉ thể hiện INPUT allow/deny **không phải kết luận đủ** rằng published Docker port bị chặn hay được phép. Cần kiểm **chính sách có hiệu lực đúng hook, zone, tuple trước/sau NAT và network backend**.

```bash
# Chỉ đọc khi được cho phép; output có thể tiết lộ topology/rules
sudo nft list ruleset

# Trên host dùng iptables backend phù hợp, chỉ đọc
sudo iptables -t nat -S
sudo iptables -S
```

Trên các engine dùng iptables backend, chain `DOCKER-USER` thường được dùng trong thiết kế policy cho forwarded traffic; engine có nftables backend hoặc rootless/Desktop cần cơ chế khác. **Không** tự thêm rule vào `DOCKER-USER`, đổi firewall default policy, tắt Docker iptables management hoặc xóa conntrack entries khi chưa có owner/chính sách/rollback.

### 16.3. Security group, ACL và private endpoint

Ngay cả khi host publish trên `0.0.0.0` và app bind wildcard, máy bên ngoài có thể không tới do **cloud security group, VPC ACL, router WAN port forward, firewall, split VPN route hoặc nguồn bị chặn**. Khi remote E timeout nhưng host C/D thành công, kiểm đúng chặng E→host, không đổi ứng dụng bind đang tốt.

Nếu host có nhiều public/private IP, `-p HOST_IP:...` phải bind địa chỉ **thuộc host/được hỗ trợ bởi engine**; một địa chỉ chỉ tồn tại ở upstream NAT/load balancer không nhất thiết bind được trên host. Đừng gán IP của CDN vào `-p` để “công khai ứng dụng”.

## 17. TCP đã lên: phân biệt TLS, HTTP và reverse proxy

### 17.1. Port forward chỉ đưa request tới TCP endpoint

Một health check đơn giản `curl -v http://127.0.0.1:18080` thành công có thể chứng minh port mapping và HTTP responder trong phép thử đó; chưa chứng minh một URL HTTPS với hostname thật đã hợp lệ. Các lỗi thường gặp:

| Kết quả khi TCP đã thành công | Khả năng | Bằng chứng tiếp |
|---|---|---|
| TLS `wrong version number` | Dùng HTTPS tới cổng HTTP hoặc ngược lại | Protocol port, proxy/tls terminator config |
| TLS cert hostname mismatch | URL/IP/SNI/cert không đúng | SNI, SAN/chain, FQDN, TLS terminator |
| HTTP 404 | Đúng cổng nhưng sai route/Host | HTTP Host/path, app routing logs |
| HTTP 401/403 | Auth/WAF/ACL từ ứng dụng/proxy | User identity, source IP, policy logs |
| HTTP 502/504 | Proxy đã nhận request nhưng upstream không phản hồi đúng | Proxy→backend DNS/TCP/TLS/timeout |
| HTTP 301/302 | Có redirect tới hostname/port khác | Location, DNS/port của URL mới |
| HTTP 200 chỉ trên `/health` | Health responder OK | Kiểm endpoint nghiệp vụ thật |

### 17.2. Giữ FQDN/SNI khi cố định IP

```bash
# Giả định HTTPS host được phép, IP Docker host 192.0.2.10
# --resolve giữ hostname cho SNI/verification/Host nhưng ép IP
curl --noproxy '*' -v --connect-timeout 4 --max-time 15 \
  --resolve app.lab.test:443:192.0.2.10 \
  https://app.lab.test/health
```

Không dùng `curl -k`/`--insecure` để coi lỗi chứng thư là sửa xong Docker networking. Nếu request qua reverse proxy, client chỉ kết nối proxy frontend; proxy có **TCP connection thứ hai tới backend**. Backend app chỉ bind loopback trong container riêng có thể khiến proxy→backend refused dù frontend TLS vẫn OK.

### 17.3. Health check bên trong container không chứng minh host publication

Docker health check thường được cấu hình gọi `localhost:8080` bên trong container. Nếu app chỉ bind loopback, health check **healthy**, nhưng host publish vẫn fail. Ngược lại, host publish hoạt động mà health check fail vì sai path/credentials có thể khiến load balancer loại backend. Đọc `.State.Health` cùng địa chỉ nguồn thực của check, TCP listener và HTTP route.

## 18. Quy trình quyết định tuần tự khi container “chạy nhưng không vào được”

1. **Chốt topology/đúng daemon:** Docker context, Engine/Desktop/rootless, network mode, Compose project, container name/ID.
2. **Chốt endpoint client:** FQDN/IP, nguồn, HTTP/HTTPS, IPv4/IPv6, port, proxy/VPN, lỗi TCP hay HTTP.
3. **Xác nhận container state:** `docker ps`, health, logs, restart/OOM history; không đồng nhất running với ready.
4. **Đọc runtime publish:** `docker port` và inspect: `HOST_IP:HOST_PORT→CONTAINER_PORT/PROTO` hay không.
5. **Đọc process bind:** trong **đúng namespace**, app listen `127.0.0.1`, `0.0.0.0`, `::` hay container IP/port nào?
6. **Thử A/B trong container:** loopback và container-facing IP để kiểm socket thực.
7. **Thử peer cùng network:** service name:container port; tách Docker DNS/network membership khỏi host publication.
8. **Thử trên host:** đúng host IP/host port, cả localhost và routable IP **theo mapping thiết kế**.
9. **Thử client từ xa:** TCP SYN/capture host ingress, Docker forwarding, container ingress và chiều trả lời.
10. **Nếu TCP tốt:** kiểm TLS, SNI, HTTP Host/path, proxy→backend và ứng dụng thật.
11. **Thu bằng chứng/đánh giá an ninh:** xác nhận chặng lỗi, liệu đổi bind/publication có mở exposure trái phép?
12. **Chỉ thay đổi có phê duyệt:** application listen address, Compose ports, reverse proxy, firewall/route theo nguyên nhân; có rollback.
13. **Hậu kiểm:** thử lại client local/remote, container peers, IPv4/v6, đường vốn tốt, sources không được phép và nghiệp vụ.

**Thứ tự chẩn đoán** có thể điều chỉnh theo mode: host networking bỏ bước container IP/host DNAT; Desktop thêm host OS→VM; Swarm thêm routing mesh/task. Nhưng luôn giữ hai câu hỏi độc lập: **app bind ở đâu** và **Docker publish ở đâu**.


## 19. Sơ đồ chẩn đoán: cổng được publish nhưng dịch vụ không vào được

```mermaid
flowchart TD
    A["Client không vào được service container"] --> B["Chốt daemon, mode, FQDN/IP, source, protocol/port"]
    B --> C{"Network mode bridge hay mode khác?"}
    C -->|"Host/none/macvlan/overlay"| D["Dùng topology và đường publish của mode tương ứng"]
    C -->|"Bridge"| E["docker port + inspect: HOST_IP:HOST_PORT tới CONTAINER_PORT"]
    E --> F{"Mapping đúng yêu cầu?"}
    F -->|"Không"| G["Thiếu/sai publish hoặc host IP:port/protocol"]
    F -->|"Có"| H["Đọc listener trong namespace container"]
    H --> I{"App nhận container-facing IP:port?"}
    I -->|"Không"| J["Sai bind: loopback, IP/port, AF_INET6 v6only, app chưa ready"]
    I -->|"Có"| K["Test localhost host và host routable IP theo mapping"]
    K --> L{"Host test hoạt động?"}
    L -->|"Không"| M["Capture host ingress -> Docker bridge, kiểm NAT/proxy/firewall"]
    L -->|"Có"| N{"Remote client hoạt động?"}
    N -->|"Không"| O["Host bind loopback, external ACL/route/security group"]
    N -->|"Có"| P{"TCP thành công nhưng app lỗi?"}
    P -->|"Có"| Q["TLS/SNI/HTTP/redirect/proxy upstream/backend"]
    P -->|"Không"| R["Ghi test end-to-end và kiểm quyền truy cập"]
    D --> S["Báo kết luận theo chặng, có bằng chứng"]
    G --> S
    J --> S
    M --> S
    O --> S
    Q --> S
    R --> S
    S --> T["Change được duyệt -> hậu kiểm localhost, peers, remote và security"]
```

**Sơ đồ là thứ tự câu hỏi, không phải hệ thống tự sửa lỗi.** Nếu network mode là `--network host`, bỏ các phép thử `-p`/DNAT bridge; nếu Docker Desktop có VM, thêm điểm host OS→VM; nếu client kết nối reverse proxy, chẩn đoán cả proxy frontend và proxy→app backend. Khi gặp lỗi, ghi **điểm nào quan sát request lần cuối**, không vội gọi “Docker NAT broken”.

## 20. Lab cô lập: tự chứng minh loopback bind khác host publish

Bài lab này **không cần sửa file thật**, nhưng các lệnh minh họa `docker run` sẽ tạo container và tải image nếu image chưa có. Chỉ chạy trong Docker lab riêng, với port 18080 chưa sử dụng, có quyền và không nối vào mạng nhạy cảm. Không thực thi trên production để chứng minh kiến thức.

### 20.1. Bài thử A: ứng dụng chỉ nghe loopback bên trong

```bash
# Terminal lab: Python HTTP server chỉ bind loopback TRONG container
docker run --rm --name bind-loopback-lab \
  -p 127.0.0.1:18080:8000/tcp \
  python:3.12-alpine \
  python3 -m http.server 8000 --bind 127.0.0.1
```

Trong terminal khác trên **cùng Docker host**, khi lab server đang chạy:

```bash
# Thử từ host qua published port: thường lỗi vì app chỉ bind container lo
curl --noproxy '*' -4 -v --connect-timeout 3 \
  http://127.0.0.1:18080/

# Trên container đã có Python; dùng chính Python để test loopback
docker exec bind-loopback-lab python3 -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/").status)'

# Kiểm cấu hình publish và port runtime
docker port bind-loopback-lab
```

**Kỳ vọng trên Docker bridge Linux thông dụng:** Python local container trả HTTP 200; Docker host port 18080 có thể được publish nhưng **không truy cập được app** vì DNAT/proxy chuyển đến container-facing IP:8000, trong khi Python chỉ lắng nghe 127.0.0.1:8000. Tùy Docker Desktop/proxy/OS, thông báo lỗi ở host có thể là refused, reset hoặc timeout; đọc kết nối thực thay vì đòi đúng một chuỗi lỗi.

**Không** sửa app thành wildcard trên production chỉ vì kết quả lab. Lab này chỉ tách biến bind từ port publish.

### 20.2. Bài thử B: giữ publish, đổi **chỉ** bind của app

Dừng container lab A bằng Ctrl+C trong terminal đang giữ process, sau đó chạy:

```bash
docker run --rm --name bind-wildcard-lab \
  -p 127.0.0.1:18080:8000/tcp \
  python:3.12-alpine \
  python3 -m http.server 8000 --bind 0.0.0.0
```

Kiểm từ Docker host:

```bash
curl --noproxy '*' -4 -v --connect-timeout 3 \
  http://127.0.0.1:18080/
```

Nếu hệ thống lab hỗ trợ mapping bình thường, kết quả bây giờ HTTP 200. **Biến được thay duy nhất là app bind `127.0.0.1` → `0.0.0.0`**, còn host publication vẫn loopback. Cả hai lớp có vai trò riêng: app wildcard giúp nhận gói tại container IP, host loopback vẫn giới hạn nơi Docker nhận kết nối host side.

### 20.3. Bài thử C: đổi host publication với sự cho phép

Nếu cần minh họa khác biệt từ máy peer trong **mạng lab cô lập**, có thể chọn một host IP nội bộ của lab và publish tới đúng host IP đó; cần owner xác nhận cổng có thể được mở. Thử từ **máy khác** tới host IP, không tới `127.0.0.1`. So với bài B, app bind không đổi. Khi kết thúc, dừng process lab; vì `--rm` được dùng, container lab sẽ tự gỡ sau khi dừng. Không dùng `-p 0.0.0.0:...` trên host thật để “tiện test từ điện thoại”.

### 20.4. Tường thuật kết quả tối thiểu của lab

| Chạy thử | App bind | Host publish | Container loopback | Host localhost | Remote theo thiết kế |
|---|---|---|---|---|---|
| A | `127.0.0.1:8000` | `127.0.0.1:18080→8000` | 200 | Thường không vào | Không kỳ vọng |
| B | `0.0.0.0:8000` | `127.0.0.1:18080→8000` | 200 | 200 | Không kỳ vọng |
| C (có phép) | `0.0.0.0:8000` | `HOST_IP:18080→8000` | 200 | Phụ thuộc host bind | Theo ACL/route |

Các kết quả trong bảng là **kỳ vọng mô hình**, không phải kết quả đã chạy. Nếu khác, ghi Docker Engine/Desktop/rootless, network mode, firewall và actual capture; đừng chỉnh mọi biến cùng lúc.

## 21. Case study A — App nghe loopback container, Docker publish wildcard host

**Bối cảnh giả lập:** Node.js API đặt `HOST=127.0.0.1`, `PORT=8080`. Deploy Compose có mapping `18080:8080`. Trong container HTTP health-check thành công nhưng host curl refused.

### 21.1. Đối chứng

```text
docker port api 8080/tcp:
  0.0.0.0:18080

Container socket:
  LISTEN 127.0.0.1:8080, PID=node
  No LISTEN 0.0.0.0:8080 / 172.18.0.2:8080

Container curl 127.0.0.1:8080/health: HTTP 200
Container curl 172.18.0.2:8080/health: ECONNREFUSED
Host curl 127.0.0.1:18080/health: connection refused/reset
```

**Bằng chứng quyết định:** application bind chỉ loopback của namespace container, không nhận packet với đích container IP sau Docker forwarding. `docker port` đúng không giải quyết sai địa chỉ bind. Đây là lỗi **socket bind layer**, không phải chỉ vì “port chưa mở trên host”.

### 21.2. Cách xử lý và bảo mật

Nếu API được phép phục vụ peers qua Docker network, owner điều chỉnh **app listen address** thành IPv4 wildcard `0.0.0.0` hoặc địa chỉ thiết kế, cập nhật health/readiness và chạy deployment theo change đã duyệt. Nhưng mapping wildcard host `18080:8080` có thể đang **phơi API ra ngoài**. Nếu yêu cầu chỉ cho reverse proxy nội bộ, ưu tiên host-published loopback hoặc chỉ kết nối service name trong Docker network, kèm auth/TLS/policy.

**Hậu kiểm:** container IP:8080 hoạt động; host published port hoạt động theo IP được phép; từ nguồn không được cấp quyền vẫn bị chặn; API login/HTTP thật trả đúng kết quả. Không mở rộng Docker publish chỉ để chữa listener bind sai.

## 22. Case study B — Dockerfile có EXPOSE, container chạy nhưng host không publish

**Bối cảnh giả lập:** Dockerfile chứa `EXPOSE 8080`, app listen `0.0.0.0:8080`. Người dùng nghĩ có thể vào `http://docker-host:8080` nhưng `docker ps` chỉ hiện `8080/tcp`, không có `HOST_PORT->8080`.

```text
Inside web-app:
  ss: 0.0.0.0:8080 LISTEN
  curl 127.0.0.1:8080 -> HTTP 200

Docker runtime:
  EXPOSE metadata: 8080/tcp
  docker port web-app: no host binding for 8080
  docker ps Ports: 8080/tcp (no host mapping)

Peer on same app network:
  curl http://web-app:8080 -> HTTP 200
Host curl 127.0.0.1:8080 -> no Docker publication; may be refused
```

**Kết luận:** app nghe đúng trong container, nhưng **host port chưa được Docker publish**. `EXPOSE` không tạo host mapping và không là ACL.

**Hướng khắc phục có điều kiện:** nếu yêu cầu truy cập từ host/remote, owner định nghĩa `ports` theo **host address/host port/protocol** được phê duyệt và triển khai; nếu chỉ cần peer nội bộ, **không phải lúc nào nên publish**. Hậu kiểm host và network peers theo kiến trúc. Tránh mở `-p 8080:8080` tự do trên production để “cho dễ truy cập”.

## 23. Case study C — Map nhầm container port

**Bối cảnh giả lập:** app thực listen TCP/8080; Compose mapping `18080:80` do copy từ image nginx trước đây, nay image chuyển sang app mới.

| Điểm kiểm | Giá trị giả lập |
|---|---|
| `docker port` | `0.0.0.0:18080->80/tcp` |
| Process socket | `0.0.0.0:8080 LISTEN`, không có TCP/80 |
| Container curl `:8080` | HTTP 200 |
| Container curl `:80` | Connection refused |
| Host curl `:18080` | Refused/reset do Docker forward tới :80 |

**Kết luận:** không phải missing publish, mà **host port được map tới sai container port**. Cần kiểm cặp số trước/sau dấu hai chấm trong `ports`/`-p` và công bố đúng endpoint với owner.

Nếu có reverse proxy nginx dự kiến listen port 80 trong cùng container, kiểm nginx có chạy không, thay vì vội chuyển mapping sang app port 8080 và **vô tình bypass TLS/auth proxy**. Kiểm lại security routing, health check và các nguồn truy cập sau thay đổi.

## 24. Case study D — Host publish chỉ trên loopback, remote client timeout

**Bối cảnh giả lập:** app listen `0.0.0.0:8080` trong container, Docker `-p 127.0.0.1:18080:8080`. Host chạy curl localhost OK, một máy LAN gọi host IP `192.0.2.10:18080` không vào.

```text
docker port:
  127.0.0.1:18080 -> 8080/tcp

Container IP:8080 -> HTTP 200
Docker host 127.0.0.1:18080 -> HTTP 200
LAN client 192.0.2.10:18080 -> fail
```

**Đây có thể hoàn toàn đúng thiết kế**: host bind chỉ loopback. Không nói remote failure chứng minh Docker broken nếu cấu hình cố tình hạn chế local access. Trước khi đổi host binding phải xác nhận **mạng nào được phép truy cập**, TLS/auth và firewall; dùng reverse proxy/SSH tunnel được phép khi phù hợp.

**Hậu kiểm cần có nguồn âm tính:** sau mọi thay đổi phê duyệt, kiểm client được phép vào, client không được phép tiếp tục bị chặn. Không xem `curl localhost` là kiểm an ninh đầy đủ.


## 25. Case study E — Container B gọi `localhost` thay vì service name của A

**Bối cảnh giả lập:** Compose có hai services `api` và `worker` cùng network. API listen `0.0.0.0:8080` trong container A, host publish `127.0.0.1:18080`; browser trên host gọi API được nhưng worker logs liên tục `ECONNREFUSED 127.0.0.1:8080`.

```text
Inside api:
  0.0.0.0:8080 LISTEN
Docker host:
  127.0.0.1:18080 -> api:8080
Inside worker:
  GET http://127.0.0.1:8080 -> connection refused
  GET http://api:8080       -> HTTP 200
```

**Nguyên nhân:** worker đang gọi loopback của **chính worker**. Nó không phải Docker host và cũng không phải container API. Nếu app config trong worker trỏ tới `http://localhost:8080`, thay host publish của API sẽ không sửa yêu cầu sai nơi.

**Khắc phục theo thiết kế:** cấu hình client nội bộ gọi `http://api:8080` hoặc service alias hợp lệ cùng mạng; nếu được yêu cầu HTTPS qua proxy, gọi **service proxy** tương ứng thay vì bypass auth/TLS. Hậu kiểm Docker DNS, container network membership, hostname/port, API response và yêu cầu người dùng khác. Không tự đưa mọi container vào cùng network để sửa DNS khi segmentation được quy định.

## 26. Case study F — Reverse proxy trả 502 dù published frontend port hoạt động

**Bối cảnh giả lập:** Nginx hoặc reverse proxy lắng nghe `0.0.0.0:80` trong container `gateway`, Docker host publish `18080:80`. Backend API nằm **container khác**, chỉ listen `127.0.0.1:8080`. Client gọi published port và nhận **HTTP 502**.

### 26.1. Đường đi và dữ kiện

```text
Client -> host:18080 -> gateway-container:80
  TCP: established
  HTTP: 502 Bad Gateway (gateway generated)

Gateway upstream config:
  http://api:8080

api-container:
  LISTEN 127.0.0.1:8080 only
  curl http://127.0.0.1:8080 -> 200 inside api
  curl http://api:8080 -> refused from gateway
```

Gateway đã nhận TCP và sinh HTTP 502: **frontend publication đang hoạt động** ở phép thử này. Điểm lỗi nằm tại **gateway→api**, nơi API loopback-only không chấp nhận kết nối tới IP container từ namespace khác.

### 26.2. Biện pháp theo chủ sở hữu

Nếu kiến trúc cho phép gateway peer gọi API trực tiếp, backend owner cấu hình listen container-facing address trên port 8080, giữ access restrictions qua Docker network/ACL và auth. Nếu API cố tình loopback-only, cần thiết kế **sidecar chung namespace hoặc proxy nội bộ khác** phù hợp, không đơn giản làm wildcard với mọi nguồn. Hậu kiểm HTTP 200 qua gateway, upstream health, TLS/SNI, backend auth và service isolation.

**Không làm:** đổi `-p 18080:8080` trên gateway để bypass Nginx, vì điều đó có thể bỏ qua TLS, authentication, audit hoặc rate limits.

## 27. Case study G — Docker Desktop host OK, LAN không tới do host firewall

**Bối cảnh giả lập:** dev Docker Desktop trên Windows có container web listen `0.0.0.0:8080`; `docker ps` báo host publication `0.0.0.0:18080->8080/tcp`. Windows terminal `curl.exe http://127.0.0.1:18080` nhận 200; máy lab cùng LAN gọi Windows IP:18080 timeout.

| Điểm kiểm | Kết quả giả lập |
|---|---|
| Docker Desktop container status | Running, app healthy |
| Windows host localhost:18080 | HTTP 200 |
| Windows host IPv4 routable | Test theo policy cần xác nhận |
| Máy LAN → Windows IP:18080 | SYN retransmission, timeout |
| Windows Defender Firewall profile | Inbound rule chặn port/ứng dụng forwarding trên network profile hiện tại |
| Container bind | `0.0.0.0:8080`, không có lỗi app |

**Kết luận có điều kiện:** nếu host ingress capture nhận SYN và host firewall log drop đúng flow, điểm lỗi là **host OS inbound policy**, không phải Docker container listener hay Dockerfile EXPOSE. Trên Desktop, lớp VM/forwarder cũng có thể tác động; kiểm đúng mạng và có log/packet trước khi quy firewall.

Nếu LAN access **không được phép**, timeout là hành vi mong muốn. Không tắt Windows firewall hoặc mở mọi inbound port để chứng minh bài lab. Với chính sách cho phép, chỉ owner chỉnh rule đúng source/port/profile và có rollback.

## 28. Case study H — App chỉ AF_INET6 v6-only, host publish IPv4

**Bối cảnh giả lập:** ứng dụng dùng socket `[::]:8080` với `IPV6_V6ONLY=1`, nhưng Docker bridge chỉ chuyển tiếp TCP IPv4 tới `172.18.0.2:8080`. Docker host có `-p 127.0.0.1:18080:8080/tcp`.

```text
Container:
  ss -6: [::]:8080 LISTEN
  ss -4: no 0.0.0.0:8080
  socket IPV6_V6ONLY=1

Test in container:
  http://[::1]:8080       -> HTTP 200
  http://172.18.0.2:8080 -> connection refused

Docker publish:
  127.0.0.1:18080 -> container IPv4:8080
  Host curl IPv4 loopback:18080 -> fail
```

Kết luận: **có IPv6 listener không có nghĩa IPv4 backend port đã hoạt động**. Một số runtime hỗ trợ AF_INET6 dual-mode nếu `IPV6_V6ONLY=0`, hoặc ứng dụng có thể mở AF_INET socket riêng; chọn cách nào tùy yêu cầu, nền tảng và an ninh. Phải thử cả hai address families ở đúng ranh giới.

Không suy Docker IPv6 publication native chỉ từ `[::]` trong output. Docker proxy có thể chuyển giữa IPv6 host và IPv4 backend tùy môi trường, nhưng điều đó không làm app trong container bắt buộc có native IPv6 listener.

## 29. Case study I — Docker CLI ở laptop điều khiển remote daemon

**Bối cảnh giả lập:** trên laptop `docker context show` trả `remote-prod`, `docker ps` thấy web-app có `127.0.0.1:18080->8080/tcp`. Kỹ sư chạy `curl 127.0.0.1:18080` trên laptop, nhận refused rồi khẳng định remote app chết.

**Điều đã xảy ra:** `docker ps` nói về **remote server**, `curl` nói về **laptop**. Hai lệnh dùng hai network namespaces/máy khác nhau. Nếu cần kiểm remote host loopback, phải thực thi phép test trên remote host hoặc qua tunnel quản trị được phép. Không sửa Docker mapping sang `0.0.0.0` chỉ vì test từ sai máy.

**Hậu kiểm:** ghi Docker context/daemon hostname, đường quản trị và vị trí chạy mỗi lệnh vào ticket; phân biệt laptop, Docker host, Desktop VM, container IP và client thật. Mọi report cần có cột **vị trí thực thi lệnh**.

## 30. Case study J — Host networking, nhưng runbook vẫn tìm `-p`

**Bối cảnh giả lập:** container dùng `--network host` trên native Linux. Một kỹ sư tìm `docker port` không có binding rồi báo “port chưa publish”, trong khi app đang listen `0.0.0.0:8080` trong host network namespace.

```text
docker inspect .HostConfig.NetworkMode -> host
docker port -> no bridge-style published port
host ss -lntp -> 0.0.0.0:8080 LISTEN
host curl localhost:8080 -> HTTP 200
remote curl HOST_IP:8080 -> depends on firewall/route
```

Trong host mode, **không có ánh xạ Docker `-p` theo mô hình bridge**. Địa chỉ bind của app chính là bind trong host network namespace. Nếu remote failed, kiểm host IP/firewall/route và service exposure, không tự thêm `-p 18080:8080` như thể Docker đang DNAT.

Lưu ý Docker Desktop host networking có hỗ trợ/giới hạn tùy version/settings; đừng suy một behavior native Linux cho mọi Desktop.

## 31. Những kết luận nhầm phổ biến cần tránh

1. **“`docker ps` báo `-p` nên app chắc chắn đang listen.”** Mapping không bảo đảm process/socket hoặc readiness.
2. **“App bind `127.0.0.1` trong container, host publish `0.0.0.0` sẽ đủ.”** Docker thường forward tới container-facing IP, không phải container loopback.
3. **“`localhost` luôn là Docker host.”** Localhost tùy máy và network namespace hiện tại.
4. **“`EXPOSE` tạo port host.”** Chỉ metadata; `-P` có thể dùng metadata để publish tự động.
5. **“Compose `expose` giống `ports`.”** Không.
6. **“Container peer phải kết nối bằng host port.”** Cùng network thường dùng tên service và **container port**, không phải host port.
7. **“`docker port` có mapping nghĩa host `ss` phải hiện LISTEN.”** Kernel NAT có thể không có userland listener.
8. **“Không thấy `docker0` trên Docker Desktop nghĩa container không có mạng.”** Linux VM/network layer riêng.
9. **“`172.x` trong `docker inspect` chắc chắn truy cập được từ mọi LAN client.”** Docker bridge IP thường private/không routable từ xa mặc định.
10. **“Publish `127.0.0.1` ngăn mọi container peer vào app.”** Peer có thể tới container IP/port qua Docker network.
11. **“`0.0.0.0` trong container và host là cùng địa chỉ.”** Wildcard ở **hai namespace khác nhau**.
12. **“Chặn inbound host INPUT đủ đảm bảo chặn Docker published port.”** Forwarded traffic có thể chịu DNAT/FORWARD hooks riêng.
13. **“Một rule UFW nói deny có nghĩa chắc chắn Docker port bị chặn.”** Cần xác nhận policy có hiệu lực trên thực tế.
14. **“IPv6 `[::]` chắc chắn nhận IPv4.”** Cần kiểm `IPV6_V6ONLY`/socket dual-mode.
15. **“TCP/443 thành công nghĩa QUIC/UDP443 cũng mở.”** Hai protocol mappings/listeners riêng.
16. **“HTTP 502 từ proxy là host port chưa được publish.”** HTTP responder đã nhận request; kiểm upstream.
17. **“Container healthy nghĩa client ngoài truy cập được.”** Health thường test localhost/internal path.
18. **“`docker compose run` kiểm giống `up`.”** One-off service ports có thể không được publish.
19. **“Host-mode container có `-p` như bridge.”** Host networking không cần Docker NAT publication kiểu bridge.
20. **“Remote daemon cùng localhost với laptop.”** Docker context quyết định daemon; `curl localhost` quyết định máy chạy curl.
21. **“Mở `0.0.0.0` luôn là cách sửa tốt.”** Có thể phơi endpoint quản trị và bỏ qua proxy/WAF.
22. **“`curl -k` thành công nghĩa Docker TLS đã sửa.”** Bỏ xác thực chứng thư, không chứng minh an toàn.
23. **“Không có TCP SYN-ACK nghĩa container app không listen.”** SYN có thể chưa tới container do upstream firewall/route.
24. **“Packet không xuất hiện trong capture `-i any` nghĩa bị firewall drop.”** Có thể filter, mirror, offload hoặc namespace khác.
25. **“Restart tất cả container là cách nhanh nhất chẩn đoán.”** Xóa bằng chứng và có thể gây gián đoạn nhiều service.

**Điểm chung:** nhận định “container chạy nhưng port không mở” thường gộp **ít nhất ba địa chỉ khác nhau** — loopback container, container-facing IP và published host IP. Muốn xác định lỗi phải ghi đầy đủ **vị trí nguồn, IP đích và port theo mỗi chặng**.


## 32. Hai mươi bài luyện tập kèm đáp án

**Bài 1.** Container web listen `127.0.0.1:8080`, Docker publish `0.0.0.0:18080->8080/tcp`. Container localhost HTTP 200 nhưng host port refused. Điều nào cần kiểm trước?

*Đáp án:* Kiểm app socket/`ss` trên **container-facing IP**: Docker bridge thường forward tới container IP:8080, không phải loopback của container. Bind loopback-only có thể là điểm lỗi. Không kết luận Docker NAT hỏng chỉ từ mapping.

**Bài 2.** Giải thích ba con số trong `-p 192.0.2.10:18080:8080/tcp`.

*Đáp án:* `192.0.2.10` là **host IP bind**; `18080` là **host port**; `8080` là **container port**; `tcp` là protocol. App phải nghe container port trên địa chỉ phù hợp; host IP và firewall phải cho phép nguồn được cấp quyền.

**Bài 3.** Dockerfile có `EXPOSE 8080`, app listen wildcard, nhưng `docker port` không hiển thị gì. Có phải ứng dụng chắc chắn lỗi?

*Đáp án:* Không. `EXPOSE` không tự publish ra host; app có thể phục vụ peers trong Docker network. Nếu host publication là yêu cầu, cần explicit `ports`/`-p` hoặc `-P` theo thiết kế.

**Bài 4.** Service A ở user-defined bridge nghe `0.0.0.0:8080`. Service B cùng network gọi `http://localhost:8080` và fail. URL khả dĩ đúng hơn?

*Đáp án:* Dùng **service name/network alias** của A, ví dụ `http://api:8080`, nếu Docker DNS và policy đúng. `localhost` trong B là B.

**Bài 5.** `docker ps` hiển thị `127.0.0.1:18080->8080/tcp`. Từ laptop khác trong LAN gọi `192.0.2.10:18080` timeout; ngay trên Docker host gọi localhost OK. Có thể đây là thiết kế mong muốn không?

*Đáp án:* Có. Host-published IPv4 loopback được thiết kế để giới hạn access trên host. Đừng đổi `0.0.0.0` trước khi xác nhận quyền remote access, TLS/auth, firewall và yêu cầu sản phẩm.

**Bài 6.** Vì sao không thể dùng `docker ps` Ports column làm health check?

*Đáp án:* Nó hiển thị mapping được cấu hình, không biết app có listen, readiness, accepted TCP, TLS hoặc HTTP route đúng. Cần socket table và phép connect từ đúng nguồn.

**Bài 7.** Container trong Compose bind `0.0.0.0:8080`, có `expose: ["8080"]` nhưng không có `ports`. Worker cùng network gọi được, host không vào. Đây là lỗi?

*Đáp án:* Không nhất thiết. `expose` không publish port ra host. Nếu yêu cầu chỉ internal service, đây là behavior phù hợp; không nên mở host port vô cớ.

**Bài 8.** Lệnh `ss -lntp` trên Docker host không hiện TCP/18080 trong khi `docker port` báo mapping. Có chứng minh mapping không hoạt động không?

*Đáp án:* Không. Docker Engine Linux có thể forwarding qua kernel DNAT mà không cần userland listener trên host. Thử kết nối và xem Docker NAT/forwarding path bằng capture/runtime mapping.

**Bài 9.** App listen `0.0.0.0:8080` trong container, mapping `18080:80`. Chặng đầu cần kiểm là gì?

*Đáp án:* Container port 80 có listener không? `-p` đang forward tới **80** chứ không phải 8080. Đối chiếu app config/process và vai trò reverse proxy trước khi sửa mapping.

**Bài 10.** Khi Docker Desktop chạy trên Windows, `docker inspect` cho container IP `172.18.0.2` nhưng Windows host không route trực tiếp tới IP đó. Có thể kết luận container không có mạng?

*Đáp án:* Không. Container IP nằm trong Linux VM/network layer; **published host port** là giao diện truy cập dự kiến. Kiểm Desktop forwarding, Windows firewall, host bind và container listener.

**Bài 11.** Với `--network host` trên native Linux, vì sao `docker port` thường không có binding?

*Đáp án:* Process chia sẻ host network namespace; app bind trực tiếp địa chỉ/cổng host, không qua bridge `-p` NAT. Cần host `ss`, route/firewall và actual app listener.

**Bài 12.** Một request HTTP trả `502 Bad Gateway` từ nginx container được publish. Câu nói “Docker host port chưa mở” có phù hợp không?

*Đáp án:* Không phù hợp với flow đã nhận HTTP 502: frontend đã nhận request. Kiểm **proxy→backend TCP/route/bind port**, upstream logs và health, tránh bypass proxy.

**Bài 13.** App chỉ listen `[::]:8080` với `IPV6_V6ONLY=1`. Docker IPv4 bridge chuyển tiếp đến `172.18.0.2:8080`. Có đảm bảo TCP/8080 IPv4 hoạt động không?

*Đáp án:* Không. Socket IPv6 v6-only không nhận IPv4-mapped; cần app AF_INET socket hoặc dual-mode có hỗ trợ theo thiết kế. Kiểm per-family connection và publication riêng.

**Bài 14.** Từ container A gọi `127.0.0.1:3306` và không tới database chạy trên Docker host. Có thể sửa bằng cách publish port của A không?

*Đáp án:* Không nhất thiết. Đây là **container→host**; `127.0.0.1` là A. Xác định DB host address, `host.docker.internal`/host-gateway nếu môi trường hỗ trợ và quyền DB/firewall, không thay host publish của A vô cớ.

**Bài 15.** `docker context show` trả remote; `curl localhost:18080` trên laptop lỗi. Đã kiểm Docker host remote chưa?

*Đáp án:* Chưa. `docker` CLI điều khiển remote daemon, `curl localhost` kiểm laptop. Phải chạy phép thử trên đúng remote host hoặc qua tunnel quản trị được phép.

**Bài 16.** Client bên ngoài SYN timeout; Docker host external NIC **không nhận SYN**. Cần kiểm app bind trước hay network path?

*Đáp án:* Network path **client→host** trước: source route, DNS/IP, cloud security group, WAN firewall, VPN, packet captures. Không có bằng chứng container đã được thử.

**Bài 17.** Host ingress nhận SYN tới TCP/18080; bridge capture thấy SYN tới `172.18.0.2:8080`; container egress trả RST. Root cause chắc chắn do app bind?

*Đáp án:* Chưa chắc; có thể không có listener đúng IP:port hoặc host/container firewall REJECT, process chưa ready. Kiểm socket table/PID và **ai phát RST** cùng logs để thu hẹp.

**Bài 18.** Tại sao cần xác định TCP và UDP riêng trong `-p`?

*Đáp án:* `18080:8080/tcp` chỉ map TCP. Một app QUIC UDP cần UDP port listener/publish và probe giao thức hợp lệ; TCP connect/HTTP2 thành công không chứng minh HTTP3/UDP tốt.

**Bài 19.** Một app có HTTP health-check local tốt nhưng HTTPS qua public FQDN báo certificate hostname mismatch. Đó có phải do Docker NAT?

*Đáp án:* TLS certificate/SNI/hostname verification là hướng điều tra đầu tiên vì TCP tới một TLS endpoint đã xảy ra. Giữ FQDN với `curl --resolve` khi cần ép IP, không dùng `-k` để coi lỗi đã được sửa.

**Bài 20.** Vì sao không được sửa `-p 0.0.0.0:18080:8080` cho mọi lỗi truy cập từ xa?

*Đáp án:* Có thể mở một dịch vụ vốn chỉ dành cho localhost/internal Docker network ra LAN/WAN, bypass proxy/auth/WAF hoặc vi phạm security zone. Chỉ đổi theo quyền và yêu cầu, kiểm nguồn được phép/không được phép và rollback.

### 32.1. Bài tổng hợp: quyết định chặng lỗi

Một service `api` chạy trong bridge container, `docker port` báo `127.0.0.1:18080->8080/tcp`. Bảng kết quả giả lập:

| Phép thử | Kết quả |
|---|---|
| Container `127.0.0.1:8080` | HTTP 200 |
| Container `172.18.0.2:8080` | Connection refused |
| Host `127.0.0.1:18080` | Connection refused |
| Host `192.0.2.10:18080` | Không được publish trên địa chỉ này |
| LAN client `192.0.2.10:18080` | Timeout theo chính sách |

**Hãy chọn phép đo tiếp theo trước khi sửa.**

*Đáp án:* Đọc `ss -4 -lntp` trong container xác nhận app chỉ bind `127.0.0.1:8080` hay host firewall/sidecar khác chặn container IP. Nếu socket loopback-only, lý giải được host-published loopback không thể forward vào container service đúng cách. Nhưng việc LAN client timeout **không tự cần sửa** vì Docker host bind `127.0.0.1` đã cố tình không publish tới LAN. Nếu app phải phục vụ local reverse proxy qua host-published port, owner xem đổi app bind **container-facing**; vẫn giữ host publication loopback và test âm tính từ LAN.

### 32.2. Câu hỏi mở về ứng dụng container có reverse proxy

Một container `gateway` chỉ publish TCP/443 và trả HTTP 504; container `api` không publish host port, nhưng `api` bind `0.0.0.0:8080` và cùng user-defined bridge. Những phép đo nào quan trọng?

*Gợi ý đáp án:* Kiểm `gateway` upstream target service DNS/port, khả năng `gateway→api:8080`, app health/readiness, request trace, proxy timeout, TLS termination và policy giữa containers. Đừng publish API lên host chỉ để sửa proxy→API nếu internal service network đã đủ. Có thể 504 do backend processing chậm chứ không do TCP network.


## 33. Mẫu biên bản sự cố: ứng dụng bind sai địa chỉ và publish đúng cổng

Mẫu này dùng để ghi **quan sát thực**, **giả thuyết** và **nguyên nhân đã được chứng minh** thành ba nhóm riêng. Các giá trị sau là **giả lập**, không phải log đã thu từ một hệ thống cụ thể.

| Trường | Ví dụ minh họa |
|---|---|
| Incident/thời gian | INC-DOCKER-NET-002, 2026-12-08T09:10:00+07:00 |
| Tác động | Web API từ host published port không kết nối được; internal health trong container tốt |
| Môi trường | Docker Engine Linux, bridge mode, không phải Desktop/rootless |
| Docker context/daemon | Local Docker host `192.0.2.10`, context được xác minh |
| Container/service | `api`, image/version và container ID ghi riêng trong hệ thống ticket |
| Container network | `app-net`, container IPv4 `172.18.0.2` tại thời điểm đo |
| Application/process | HTTP service PID đã xác minh, lắng nghe TCP/8080 |
| App local bind | `127.0.0.1:8080`, không có wildcard/container-IP listener |
| Đường host publish | `0.0.0.0:18080->8080/tcp` do `docker port` xác nhận |
| Dockerfile `EXPOSE` | Có `8080/tcp`, chỉ metadata |
| Source thử A | Container `127.0.0.1:8080` → HTTP 200 |
| Source thử B | Container `172.18.0.2:8080` → Connection refused |
| Source thử C | Docker host `127.0.0.1:18080` → Connection refused/reset |
| Source thử D | Remote client→host `192.0.2.10:18080` → FAIL theo phép thử được phép |
| Packet capture nếu có | Host→container SYN tới `172.18.0.2:8080`, TCP RST từ target stack |
| Lỗi tại TCP/TLS/HTTP | TCP connect chưa hoàn tất tại published port, chưa đến TLS/HTTP |
| Firewall/reverse proxy | Đã đối chiếu host/container REJECT rules và topology trong cửa sổ đo |
| Giả thuyết được hỗ trợ | App không nhận trên container-facing IP vì chỉ bind loopback |
| Giả thuyết còn mở | Các host/network/IPv6/UDP khác chưa được kiểm |
| Nguyên nhân đã xác minh | Socket bind không khớp địa chỉ đích của Docker port forwarding trong flow thử |
| Thay đổi đề xuất | Owner cập nhật app listen address theo policy, giữ host publication hạn chế nếu cần |
| Điều kiện an ninh | Không mở public port trái phép; kiểm peer/internal source ACL và auth |
| Change/rollback | Ghi change ID, owner, thời điểm, phiên bản config trước/sau |
| Hậu kiểm | Host endpoint/TLS/HTTP nghiệp vụ OK, container peer OK, nguồn cấm vẫn không được truy cập |

**Lưu ý báo cáo:** Nếu bạn chỉ có `docker port` và `curl localhost` thất bại mà chưa đọc socket trong container, cột “nguyên nhân” phải ghi **chưa đủ bằng chứng**. Tương tự, một RST từ container IP không chắc do app chưa listen nếu host firewall hay container policy có thể chủ động REJECT. Hãy phân biệt **câu đã quan sát** với **câu giải thích có điều kiện**.

### 33.1. Câu kết luận có đủ bằng chứng

> Trong cửa sổ 09:10–09:15, Docker Engine ở chế độ bridge công bố host TCP/18080 tới container `172.18.0.2:8080`. Bảng socket của đúng container chỉ có tiến trình API lắng nghe `127.0.0.1:8080`; phép thử trong container tới `127.0.0.1:8080` thành công nhưng tới `172.18.0.2:8080` bị từ chối. Capture host/container cho thấy SYN đã được chuyển tiếp tới container IP:8080 và nhận RST phù hợp với trạng thái socket; kiểm tra filter không cho thấy rule active REJECT khớp flow. **Nguyên nhân tại endpoint được đo là địa chỉ bind ứng dụng không nhận kết nối qua container-facing IP**, không phải thiếu mapping host port. Cần chủ ứng dụng đánh giá đổi listen address cùng security controls, có phê duyệt và hồi quy các đường truy cập.

### 33.2. Khi chưa đủ packet capture, nêu giới hạn trung thực

> Host published port 18080 không kết nối được, nhưng container health trên localhost thành công. `docker port` xác nhận mapping; chưa có kết quả socket bind theo container IP và chưa biết RST/drop xảy ra tại đâu. Giả thuyết ưu tiên là loopback-only bind, sai container port hoặc forwarding policy. Bước tiếp theo: xác nhận `ss`/`/proc/net/tcp`, thử container IP:port, thu capture tại host và bridge trong cửa sổ lỗi nếu được cấp quyền.

Không diễn đạt “đã chứng minh Docker bridge bug” chỉ vì lệnh `ss -lntp` trên Docker host không thấy host port.

### 33.3. Kiểm nghiệm sau change bằng cả nguồn được và không được phép

| Phép thử | Mục tiêu |
|---|---|
| Container loopback | App vẫn khởi động và health endpoint đúng |
| Container eth0 IP | App nhận trên interface cần thiết, không chỉ loopback |
| Peer cùng Docker network | Service name:container port hoạt động theo ACL |
| Docker host mapped loopback | Local reverse proxy/host client dùng đúng mapping |
| Docker host routable IP | Chỉ mở nếu thật sự được công bố |
| Remote source được phép | TCP/TLS/HTTP nghiệp vụ hoạt động |
| Remote source không được phép | Vẫn bị chặn đúng bảo mật |
| IPv4/IPv6 nếu được hỗ trợ | Mỗi family có listener/route/publication đúng |
| TCP/UDP theo dịch vụ | Không lấy một giao thức thay chứng cứ giao thức khác |
| Container restart/recreate có kế hoạch | Mapping và bind vẫn đúng khi config được tái triển khai |

Đừng chỉ gửi một `curl /health` từ localhost rồi đóng ticket. Nếu ứng dụng có login, upload, webhook hoặc phụ thuộc database, kiểm **luồng nghiệp vụ thật** và access logs sau TLS/HTTP proxy. Nếu thay đổi có thể đổi container IP, không dùng địa chỉ cũ làm tiêu chí kiểm tra.

## 34. Checklist chẩn đoán và tổng kết

- [ ] Xác định đã giao quyền kiểm đúng **Docker daemon/context**, container, project, network mode và môi trường Desktop/rootless/remote.
- [ ] Ghi source client, FQDN/IP đích, host port, protocol TCP/UDP, proxy/VPN, thời điểm và triệu chứng chính xác.
- [ ] Phân biệt **host IP**, **container IP**, **loopback host**, **loopback container** và client localhost.
- [ ] Đọc `docker ps`, `docker port`, `docker inspect` để lấy mapping **HOST_IP:HOST_PORT→CONTAINER_PORT/PROTO**.
- [ ] Không coi `EXPOSE`/Compose `expose` là host publish hoặc security ACL.
- [ ] Đã kiểm process/container state và log; `running`/`healthy` chưa đủ chứng minh external readiness.
- [ ] Đã đọc app socket **trong đúng network namespace**; biết `127.0.0.1`/`0.0.0.0`/`::`/container IP khác nhau.
- [ ] Nếu chỉ `tcp6 LISTEN`, đã kiểm IPv4-mapped, `IPV6_V6ONLY` và phép thử IPv4/IPv6 thực.
- [ ] Đã thử container loopback và container-facing IP **cùng container port**.
- [ ] Đã thử từ peer cùng Docker network bằng **service name và container port** khi được phép.
- [ ] Đã thử Docker host loopback và host routable IP **đúng theo mapping**, không giả định host-only publish phải mở cho WAN.
- [ ] Nếu Docker daemon remote, đã chạy `curl localhost` ở **đúng máy cần kiểm**, không nhầm laptop với server.
- [ ] Nếu Docker Desktop, đã xét VM port-forwarding, host OS firewall và container IP không nhất thiết routable trực tiếp.
- [ ] Nếu host networking/none/macvlan/overlay, đã thay mô hình bridge-NAT bằng network mode thật.
- [ ] Nếu client SYN timeout, đã xác định điểm cuối nhìn thấy SYN: client egress, host ingress, Docker bridge/container ingress.
- [ ] Nếu TCP RST/refused, đã xác định bên phát và socket/filter tương ứng; không kết luận từ một lỗi client đơn lẻ.
- [ ] Nếu đã TCP OK nhưng TLS/HTTP lỗi, đã kiểm SNI/cert/Host/path, redirect và reverse-proxy upstream.
- [ ] Nếu `502`/`504`, đã phân tích **proxy→backend** thay vì tự sửa host publication frontend.
- [ ] Đã xem host firewall/cloud security group/route/policy, nhưng không chỉ nhìn một INPUT rule trong khi Docker có DNAT/FORWARD.
- [ ] Đã kiểm peer access và nguồn không được phép trước khi đổi host bind hoặc app bind thành wildcard.
- [ ] Không tắt firewall, xóa Docker NAT/conntrack, restart tất cả container hoặc mở cổng toàn WAN để thử vận may.
- [ ] Mọi thử nghiệm gây thay đổi chỉ diễn ra trong lab hoặc theo phê duyệt, có baseline và rollback.
- [ ] Biên bản phân biệt **quan sát, giả thuyết, nguyên nhân đã chứng minh và phần chưa đo được**.
- [ ] Sau change, đã xác minh **container → host → remote**, TCP/TLS/HTTP nghiệp vụ, IPv4/IPv6 và tác động an ninh.

### Ghi nhớ

**Địa chỉ bind và cổng publish giải quyết hai câu hỏi khác nhau.** App bind `127.0.0.1:8080` trong container chỉ nhận tại loopback của **chính container**; Docker publish `HOST_IP:18080→CONTAINER_IP:8080` không biến loopback đó thành listener trên container IP. Ngược lại, app bind `0.0.0.0:8080` có thể hoạt động giữa containers nhưng host sẽ không có cổng 18080 nếu Docker không publish. Ngoài bridge mode còn các ngoại lệ host networking, VM/Desktop, rootless, IPv6 và proxy.

Muốn chẩn đoán đúng, hãy đi theo **process socket trong namespace → container-facing IP:port → Docker port mapping trên host → host firewall/NAT/route → client source → TLS/HTTP/backend**; dùng quan sát ở mỗi chặng để định vị nơi kết nối thất bại. **Chỉ sửa bind, publish, firewall hoặc proxy khi đã chứng minh chặng sai và đánh giá phạm vi an ninh**, rồi kiểm lại cả nguồn được phép lẫn nguồn không được phép.








