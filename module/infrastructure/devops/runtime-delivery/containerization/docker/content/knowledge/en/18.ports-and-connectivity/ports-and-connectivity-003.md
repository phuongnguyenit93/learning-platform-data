# Ràng buộc địa chỉ máy chủ để giới hạn nơi có thể truy cập

Một API chạy trong Docker container có thể chỉ phục vụ máy lập trình viên, một reverse proxy trên cùng Docker host, hoặc người dùng từ mạng LAN/Internet. Trong cả ba tình huống, ứng dụng có thể **lắng nghe cùng một cổng bên trong container**, nhưng cách Docker **publish cổng lên địa chỉ của host** quyết định thêm một phần phạm vi mà người khác có thể kết nối.

Ví dụ, `-p 127.0.0.1:18080:8000` và `-p 0.0.0.0:18080:8000` cùng chuyển tiếp tới cổng 8000 trong container, nhưng khác ở **địa chỉ IPv4 của host được nhận kết nối**. Nếu bỏ địa chỉ host trong `-p 18080:8000`, Docker thường dùng địa chỉ bind mặc định, có thể làm cổng trở nên tiếp cận được qua nhiều interface hơn người vận hành dự định.

Bài thuộc chương **Cổng và kết nối** của module Docker, kết nối kiến thức Docker Engine, Dockerfile/EXPOSE, network bridge, Compose và bảo mật khi triển khai. Mục tiêu là biết viết đúng cấu hình bind IP, kiểm thử kết nối **từ phía được phép và phía không được phép**, và hiểu giới hạn của host-IP binding như một cơ chế kiểm soát truy cập.

> **Phạm vi thực hành:** Linux container trên Docker Engine hoặc Docker Desktop, Docker CLI và một terminal Bash/Linux/macOS/WSL có `curl`. Ví dụ dùng image `python:3.13-alpine` và các host port 18080–18086 để tránh đụng cổng phổ biến. Chỉ tạo/xóa container có tiền tố `port-lab-`. Khi làm trên host dùng chung, hãy kiểm tra cổng trống và chính sách mở mạng trước khi thử bind trên mọi interface.

## 1. Có ba địa chỉ/cổng khác nhau cần phân biệt

Khi truy cập một ứng dụng container từ ngoài Docker host, đường đi thông thường gồm:

```mermaid
flowchart LR
    C["Client<br/>127.0.0.1 hoặc máy LAN"] -->|"TCP tới HOST_IP:HOST_PORT"| H["Docker host<br/>published port"]
    H -->|"Port forwarding / NAT hoặc proxy"| I["Container IP<br/>CONTAINER_PORT"]
    I --> L["Process lắng nghe<br/>IP trong container:CONTAINER_PORT"]
```

Đừng trộn lẫn:

1. **Địa chỉ ứng dụng lắng nghe bên trong container.** Ví dụ server bind `0.0.0.0:8000` trong **network namespace của container** để chấp nhận gói tin gửi đến các interface IPv4 của container.
2. **Địa chỉ IP và cổng trên Docker host được publish.** Ví dụ `127.0.0.1:18080`, `192.0.2.10:18080` hoặc `0.0.0.0:18080`. Đây là nơi client kết nối từ góc nhìn mạng host.
3. **Cổng đích trong container.** Ví dụ `8000/tcp`, bất kể host port là 18080, 18081 hay một số khác.

`127.0.0.1` **không chỉ đến cùng một máy trong mọi ngữ cảnh**: trong container, nó là loopback của container; trên Docker host, nó là loopback của host; trên máy laptop khác trong LAN, nó là loopback của chính laptop đó.

### 1.1. Cú pháp đầy đủ của docker run -p

Với TCP, dạng phổ biến:

```text
docker run -p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL] IMAGE

Ví dụ:
  -p 127.0.0.1:18080:8000/tcp
  -p 0.0.0.0:18081:8000/tcp
  -p 192.0.2.10:18082:8000/tcp
  -p 18083:8000/tcp
```

`HOST_IP` chọn địa chỉ host được gắn mapping; `HOST_PORT` là cổng trên host; `CONTAINER_PORT` là cổng mà ứng dụng dùng trong container. Nếu không ghi `/PROTOCOL`, mặc định là TCP. Với UDP phải ghi rõ `/udp` và kiểm thử bằng công cụ UDP phù hợp.

**Lưu ý:** `192.0.2.10` là địa chỉ IPv4 dành cho ví dụ tài liệu (TEST-NET-1); không nên đem chạy nguyên văn. Muốn bind một địa chỉ cụ thể, hãy thay bằng **địa chỉ thực sự được gán/được daemon hỗ trợ trên Docker host**.

## 2. Chọn HOST_IP: khác biệt quan trọng nhất

| Host IP trong `-p` | Ý nghĩa chính | Ai thường có thể truy cập? | Lưu ý bảo mật |
| --- | --- | --- | --- |
| `127.0.0.1` | Chỉ địa chỉ loopback IPv4 trên host | Tiến trình trên Docker host (và đường forwarding host đặc thù của Docker Desktop) | Không dùng thay auth; xem caveat phiên bản Docker cũ và direct routing |
| `0.0.0.0` | Wildcard tất cả địa chỉ **IPv4** phù hợp trên host | Có thể gồm loopback, LAN/WAN tùy đường mạng/firewall | Dễ vô tình lộ dịch vụ trên interface công khai |
| Một IP LAN cụ thể | Gắn mapping với địa chỉ IPv4 được chỉ định | Client có đường mạng tới IP đó và được firewall cho phép | Chỉ chọn IP không tự chặn mọi đường đi qua interface khác khi có routing đặc biệt |
| Bỏ HOST_IP | Dùng mặc định publish của Docker/network | Thường rộng hơn dự kiến: mặc định có thể publish lên mọi địa chỉ | Không giả định chỉ localhost; kiểm tra `docker port` |
| `::1` | Loopback **IPv6** | Client IPv6 trên host | Cần hỗ trợ IPv6 và cú pháp ngoặc vuông |
| `::` | Wildcard **IPv6** | Client đến các IPv6 phù hợp nếu platform/network/firewall cho phép | Không đồng nghĩa literal IPv4 `0.0.0.0`, dù Docker có cơ chế dual-stack tùy cấu hình |

Hai lựa chọn căn bản:

```bash
# Chỉ publish tới IPv4 loopback trên Docker host:
docker run --rm -p 127.0.0.1:18080:8000 IMAGE

# Publish tới tất cả các IPv4 host (nếu không bị chính sách khác ngăn):
docker run --rm -p 0.0.0.0:18081:8000 IMAGE
```

Các lệnh trên chỉ minh họa cú pháp; cần thay `IMAGE` bằng image chạy ứng dụng thực tế trên port 8000. Trong lab bên dưới sẽ dùng Python HTTP server để kiểm chứng.

**Phân biệt “bind” với “firewall”:** `127.0.0.1` giới hạn địa chỉ host mà Docker công bố mapping theo cấu hình thông thường. Nó **không phải** một hệ thống kiểm soát danh tính, không giới hạn các container đang ở cùng Docker network, không thay thế firewall hoặc reverse proxy, và không khẳng định không có đường truy cập khác tới container IP.

## 3. Điều kiện đầu tiên: tiến trình container phải lắng nghe đúng interface

Host-IP binding chỉ có ý nghĩa nếu Docker có thể chuyển gói tới tiến trình thật bên trong container. Một lỗi phổ biến:

```text
Ứng dụng bên trong container: 127.0.0.1:8000
Docker publish trên host: 127.0.0.1:18080 -> container:8000

Kết quả: có mapping nhưng truy cập từ host thường thất bại.
```

Tại sao? Docker thường chuyển tiếp tới địa chỉ **network interface của container**, không đến `127.0.0.1` **bên trong** container. Nếu ứng dụng chỉ bind loopback nội bộ, nó không chấp nhận gói gửi đến IP interface đó. Để container khác hoặc host port mapping tiếp cận được, ứng dụng HTTP thử nghiệm thường cần lắng nghe `0.0.0.0:8000` bên trong container.

| Server bên trong container | Mapping trên host | Kỳ vọng phổ biến |
| --- | --- | --- |
| Bind `0.0.0.0:8000` | `127.0.0.1:18080:8000` | Host gọi `127.0.0.1:18080` thành công |
| Bind `0.0.0.0:8000` | `0.0.0.0:18081:8000` | Host và client có đường mạng/firewall tới host port có thể gọi |
| Bind `127.0.0.1:8000` trong container | `127.0.0.1:18082:8000` | Host mapping thường không tới được listener |
| Không có tiến trình lắng nghe 8000 | Bất kỳ `-p ...:8000` | Mapping có thể tồn tại nhưng kết nối từ chối/hết thời gian |

Điều này còn áp dụng khi sử dụng framework: Flask, Django dev server, Node/Express, Go và Java đều có cấu hình host/interface lắng nghe. Các tùy chọn `--host 0.0.0.0`, `--bind 0.0.0.0` hoặc `ListenAndServe(":8000", ...)` là **cấu hình trong ứng dụng**; đừng nhầm với `-p HOST_IP:...` của Docker.

## 4. Bài lab đầy đủ — chỉ mở trên localhost

Ta dùng Python standard library để tạo HTTP server và không cần Dockerfile:

```bash
docker run -d --name port-lab-local \
  -p 127.0.0.1:18080:8000 \
  python:3.13-alpine \
  python -m http.server 8000 --bind 0.0.0.0
```

Ở đây:

- `python -m http.server 8000` lắng nghe **cổng 8000 trong container**; `--bind 0.0.0.0` nhận TCP từ interface IPv4 của container.
- `-p 127.0.0.1:18080:8000` publish **chỉ IPv4 loopback của host** cho container port 8000.
- `http.server` chỉ dùng trong bài thực hành, **không phải web server production** hoặc chỗ lưu file nhạy cảm.

### 4.1. Quan sát mapping và gọi từ host

```bash
docker ps --filter name=port-lab-local
docker port port-lab-local
docker inspect --format '{{json .NetworkSettings.Ports}}' port-lab-local
docker logs port-lab-local

# Sau khi server sẵn sàng, chạy trên chính Docker host:
curl -v --fail http://127.0.0.1:18080/
```

Kết quả mong đợi: HTTP 200, trang liệt kê thư mục mặc định của image, và `docker port` hiển thị dạng `8000/tcp -> 127.0.0.1:18080`. Nếu lệnh curl chạy quá sớm sau `docker run -d`, hãy xem log và thử lại sau khi server báo đã bắt đầu lắng nghe.

### 4.2. Kiểm tra từ máy thứ hai trong LAN

Trên **máy thứ hai**, nếu chỉ dùng địa chỉ của chính nó là `127.0.0.1:18080`, bạn đang gọi **máy thứ hai**, không phải Docker host. Cần thử địa chỉ LAN thực của Docker host:

```bash
# Chạy ở một máy KHÁC trong LAN; thay IP này bằng IP host thật.
curl -v --connect-timeout 3 http://192.0.2.10:18080/
```

Với lab localhost-only, kết nối qua địa chỉ LAN **không được kỳ vọng thành công** theo hành vi publish thông thường. Tuy nhiên, kiểm tra thực tế còn chịu ảnh hưởng Docker Engine version, Docker Desktop/VM, routing/firewall và cơ chế truy cập gián tiếp. Vì vậy:

- **Đừng xem “curl bị timeout” là bằng chứng duy nhất** rằng dịch vụ an toàn. Nó cũng có thể timeout do mạng lỗi hoặc firewall.
- **Đừng tuyên bố localhost là ranh giới an ninh tuyệt đối**: Docker Engine **cũ hơn 28.0.0** có lưu ý về trường hợp host cùng phân đoạn L2 có thể tới cổng đã publish lên localhost; một số cấu hình direct routing/proxy cũng cần đánh giá riêng.
- Khi làm trên host doanh nghiệp, cần xác minh theo yêu cầu mạng và chính sách hiện hành, không tùy tiện mở port rộng chỉ để làm bài thử.

### 4.3. Dọn container localhost

```bash
docker rm -f port-lab-local
```

Lệnh xóa container nhưng **không xóa image Python** đang dùng bởi bài khác.

## 5. Bài lab thứ hai — bind wildcard IPv4

Chỉ thử trên Docker host dành cho học tập và mạng được phép. Lệnh dưới đây publish trên **mọi địa chỉ IPv4 của host**, thay vì chỉ loopback:

```bash
docker run -d --name port-lab-all \
  -p 0.0.0.0:18081:8000 \
  python:3.13-alpine \
  python -m http.server 8000 --bind 0.0.0.0

docker port port-lab-all
curl --fail http://127.0.0.1:18081/
```

Trên một máy khác được phép truy cập Docker host:

```bash
# Thay 192.0.2.10 bằng IP LAN thật của Docker host.
curl --connect-timeout 3 --fail http://192.0.2.10:18081/
```

Nếu network route và firewall cho phép, kết nối qua IP LAN **có thể thành công**. Nếu không, điều đó chưa chắc là Docker cấu hình sai: firewall, Docker daemon location, Docker Desktop forwarding, host network interface, VPN hoặc chính sách cloud vẫn có thể chặn.

**Rủi ro:** Khi Docker host có IP công khai, `-p 0.0.0.0:18081:8000` có thể làm service tiếp cận được từ các mạng ngoài dự tính. Trước khi publish, cần cân nhắc authentication, TLS, firewall, reverse proxy và host exposure. Dịch vụ thử nghiệm `python -m http.server` không nên được để mở ra mạng không tin cậy.

Dọn sau kiểm tra:

```bash
docker rm -f port-lab-all
```

## 6. Chỉ bind vào một địa chỉ mạng của host

Máy có nhiều network interface có thể có các địa chỉ như loopback, IP LAN, IP trên VPN, IP công khai hoặc nhiều VLAN. Khi bạn muốn publish qua **một địa chỉ cụ thể**, viết nó ở đầu mapping:

```bash
# Ví dụ cú pháp: 192.0.2.10 là địa chỉ dành cho tài liệu.
docker run --rm -p 192.0.2.10:18083:8000 \
  python:3.13-alpine \
  python -m http.server 8000 --bind 0.0.0.0
```

**Lệnh trên cần thay `192.0.2.10` bằng IP thật của Docker host** trước khi chạy. Tùy Docker Engine, network mode và cấu hình port publishing, việc bind IP không thuộc host có thể báo lỗi kiểu “cannot assign requested address” hoặc “bind: address not available”.

### 6.1. Ví dụ kiểm tra IP host

Trên Linux:

```bash
ip -4 addr show
ip route
```

Trên macOS/Windows dùng Docker Desktop, phải phân biệt **địa chỉ host mà người dùng thấy** với **địa chỉ Linux VM/daemon nội bộ**; Docker Desktop có lớp port forwarding và cấu hình cho phép inbound riêng. Vì vậy đừng áp kết luận về network namespace của Linux native Engine nguyên xi cho mọi bản Docker Desktop.

### 6.2. Binding vào IP cụ thể có phải firewall không?

Không hoàn toàn. Nó hạn chế **địa chỉ host được publish mapping**, nhưng **không chứng minh chỉ traffic vào qua một interface vật lý** có thể đến dịch vụ trong mọi cấu hình. Trên Linux khi IP forwarding và direct routing được bật, một published port gắn với host address có thể có những đường truy cập khác qua routing/interface không được dự đoán chỉ từ tên interface.

Muốn giới hạn **nguồn client** (ví dụ chỉ dải mạng quản trị được truy cập) cần firewall/network ACL, ingress controller/reverse proxy có access control và xác thực ứng dụng, không chỉ HOST_IP. Docker có thể quản lý firewall NAT/filter rules bằng iptables/nftables nên cần hiểu tương tác với firewall host trước khi triển khai.

## 7. IPv4, IPv6 và cú pháp ngoặc vuông

`127.0.0.1` là loopback **IPv4**, còn `::1` là loopback **IPv6**. Khi viết host IPv6 address trong publish specification, dùng **ngoặc vuông** để không nhầm dấu hai chấm trong IPv6 với dấu phân tách port:

```bash
# Mẫu tham khảo, cần Docker/platform hỗ trợ IPv6 publishing.
docker run --rm -p '[::1]:18084:8000/tcp' \
  python:3.13-alpine \
  python -m http.server 8000 --bind 0.0.0.0
```

Kết nối thử ở host có IPv6 loopback:

```bash
curl -6 --fail 'http://[::1]:18084/'
```

Tùy daemon, bridge IPv6 và `userland-proxy`, việc host IPv6 mapping sang container IPv4 **có thể được Docker hỗ trợ hoặc không**. Không đánh đồng `-p 127.0.0.1:...` với `-p '[::1]:...'`: chúng ràng buộc **hai họ địa chỉ khác nhau**.

Một số cấu hình Docker khi bỏ HOST_IP sẽ tạo mapping **cả IPv4 và IPv6**, có thể thấy `0.0.0.0:PORT` và `[::]:PORT` trong `docker ps`. Không dựa vào quy tắc “bỏ host_ip nghĩa là chỉ IPv4”; phải kiểm tra kết quả thực tế từ Docker Engine đang dùng.

**Khuyến nghị:** Với ứng dụng chỉ nên phục vụ local dev, ghi rõ `127.0.0.1` (và `::1` nếu thực sự cần localhost IPv6) và chạy phép thử ở cả hai họ địa chỉ theo yêu cầu. Với dịch vụ công khai, thiết kế ingress, firewall, TLS và xác thực cho cả IPv4/IPv6.

## 8. Nếu không ghi HOST_IP hoặc dùng -P

```bash
# Không chỉ rõ HOST_IP: HOST_PORT vẫn là 18085.
docker run --rm -p 18085:8000 \
  python:3.13-alpine \
  python -m http.server 8000 --bind 0.0.0.0
```

Mặc định của Docker thường là publish lên **mọi địa chỉ host phù hợp**, không phải chỉ localhost. Tuy nhiên, có thể cấu hình default binding tại Docker daemon/network, do đó muốn biết chính xác cần xem `docker port`, `docker ps` và kiểm thử thực tế.

`-P` (chữ P viết hoa) khác `-p`: nó publish **các cổng được khai báo bằng `EXPOSE`** trên image tới **các host port tự chọn**, dùng host binding mặc định của môi trường. Nó không có nghĩa “chỉ publish private” hay “chọn localhost”. Ví dụ:

```dockerfile
FROM python:3.13-alpine
WORKDIR /srv
EXPOSE 8000/tcp
CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
```

Giả sử đã lưu Dockerfile vào thư mục lab và build image `port-lab-server:1`:

```bash
docker build -t port-lab-server:1 .
docker run -d --name port-lab-auto -P port-lab-server:1
docker port port-lab-auto 8000/tcp
docker rm -f port-lab-auto
```

Lúc đó `docker port` mới cho biết Docker đã chọn host port nào và publish trên IP nào. `EXPOSE 8000` **chỉ là metadata của image**; nếu không dùng `-P` hoặc `-p` (hoặc cơ chế khác), nó không tự xuất cổng ra host.

### 8.1. Tùy chọn default binding của bridge network

Trong **user-defined bridge network** của Docker Engine trên Linux, có tùy chọn driver `com.docker.network.bridge.host_binding_ipv4` để thay đổi địa chỉ host mặc định khi publish port mà không ghi HOST_IP. Ví dụ minh họa:

```bash
docker network create --driver bridge \
  --opt com.docker.network.bridge.host_binding_ipv4=127.0.0.1 \
  port-lab-private

docker run -d --name port-lab-default \
  --network port-lab-private \
  -p 18086:8000 \
  python:3.13-alpine \
  python -m http.server 8000 --bind 0.0.0.0

docker port port-lab-default
docker rm -f port-lab-default
docker network rm port-lab-private
```

Với network option được hỗ trợ, mapping thường được bind vào `127.0.0.1:18086` thay vì mọi địa chỉ IPv4. Đừng dùng tùy chọn này thay cho việc **viết rõ HOST_IP ở cấu hình dịch vụ**, kiểm soát IPv6, firewall và xác thực. Nó là cấu hình **mặc định của network/driver**, không sửa lại những mapping đã publish cho container cũ.

## 9. Đặt host IP trong Docker Compose

Compose có thể công bố ports bằng **short syntax** hoặc **long syntax**:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      # Chỉ công bố trên IPv4 localhost của Docker host.
      - "127.0.0.1:18080:8000"
```

Với long syntax tương đương:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      - target: 8000
        published: "18080"
        host_ip: "127.0.0.1"
        protocol: tcp
```

Khi `host_ip` không được Docker engine/network backend hỗ trợ theo cấu hình mục tiêu, Compose có thể từ chối cấu hình. Đừng bỏ `host_ip` chỉ để làm lệnh `up` chạy được mà không đánh giá nguy cơ mở port.

### 9.1. Kiểm thử Compose thực tế

Trong thư mục lab riêng, lưu **một trong hai** ví dụ thành `compose.yaml`, rồi chạy:

```bash
docker compose config
docker compose up -d
docker compose ps

curl --fail http://127.0.0.1:18080/
docker compose down
```

`docker compose config` giúp phát hiện nhiều lỗi cú pháp, nhưng **không thay thế kiểm tra runtime port binding**. `docker compose ps` cho biết host port mapping trên service đang chạy. Với Compose service đã tồn tại, đổi `ports` trong file cần tạo lại container bằng cơ chế `docker compose up -d` phù hợp; **`docker compose restart` không áp dụng thay đổi cấu hình publish port**.

### 9.2. ports khác expose và kết nối nội bộ

| Thuộc tính Compose | Vai trò | Công bố ra host? |
| --- | --- | --- |
| `ports` | Publish mapping từ host IP/port đến container port | **Có** |
| `expose` | Khai báo cổng container cho service, không tạo host mapping | **Không** |
| `networks` | Đặt service trong các network để giao tiếp nội bộ | Không tự publish |

Ví dụ chỉ backend nội bộ:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    expose:
      - "8000"
    networks:
      - backend

  client:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      - backend

networks:
  backend:
    driver: bridge
```

Sau `docker compose up -d`, client có thể dùng `docker compose exec client wget -qO- http://api:8000/` khi server sẵn sàng. **Không có host port** dù server đang lắng nghe `0.0.0.0:8000` trong container. Thực tế, các container cùng user-defined network có thể truy cập cổng đang lắng nghe ngay cả khi không khai báo `expose`; `expose` không phải firewall rule.

## 10. Lưu ý khi chạy --network host hoặc trực tiếp qua container IP

`--network host` khác bridge networking. Ở host network mode trên môi trường hỗ trợ, container chia sẻ network namespace của host; `-p`/`--publish` không được áp dụng như ánh xạ bridge và có thể bị Docker cảnh báo là bị bỏ qua.

```bash
# Minh họa cú pháp; cần đánh giá port đang dùng trên host.
docker run --rm --network host \
  python:3.13-alpine \
  python -m http.server 8000 --bind 127.0.0.1
```

Trong host mode, ứng dụng bind `127.0.0.1:8000` là bind loopback **của host** (trên nền tảng hỗ trợ host networking đúng nghĩa), không còn là namespace bridge độc lập. Vì vậy không được suy luận tương đương giữa host mode và bridge mode khi so sánh hai lựa chọn `--bind`.

**Một điểm an ninh quan trọng khác:** `-p 127.0.0.1:...` kiểm soát **host-published address**. Nó không tự bảo vệ container trước những client **được phép truy cập trực tiếp container IP** trên một Docker network hoặc qua direct routing nếu cấu hình host/bridge cho phép. Vì thế, khi mục tiêu là service chỉ dành cho một nhóm caller, cần phối hợp **network segmentation, firewall, application authentication và TLS**.

## 11. Đoạn lab đối chứng: ứng dụng chỉ bind localhost trong container

Thử tình huống ứng dụng nghe sai interface:

```bash
docker run -d --name port-lab-wrong-listener \
  -p 127.0.0.1:18082:8000 \
  python:3.13-alpine \
  python -m http.server 8000 --bind 127.0.0.1

docker port port-lab-wrong-listener

# Lệnh này chạy từ CHÍNH network namespace của container nên thành công:
docker exec port-lab-wrong-listener python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/").status)'

# Lệnh này từ Docker host thường không truy cập được listener:
curl -v --connect-timeout 3 http://127.0.0.1:18082/

docker rm -f port-lab-wrong-listener
```

Nếu `docker exec` trả 200 nhưng `curl` trên host lỗi, đừng tăng phạm vi publish thành `0.0.0.0` để “sửa”. Vấn đề là **listener trong container chỉ bind loopback**. Cách sửa đúng là cho ứng dụng bind `0.0.0.0:8000` trong container rồi **giữ host binding 127.0.0.1** theo yêu cầu bảo mật.

Sự cố tương tự xuất hiện khi API framework mặc định chỉ nghe `localhost`: `docker ps` vẫn hiển thị port mapping, nhưng client bên ngoài container không tới được ứng dụng.

## 12. Chẩn đoán port publishing theo từng tầng

Khi không kết nối được, nên kiểm tra **đúng thứ tự**:

```mermaid
flowchart TD
    A["Client không kết nối được"] --> B{"Container còn chạy?"}
    B -->|"Không"| C["docker ps -a / docker logs"]
    B -->|"Có"| D{"Process lắng nghe đúng container IP:port?"}
    D -->|"Không"| E["Sửa app bind 0.0.0.0 hoặc interface phù hợp"]
    D -->|"Có"| F{"Docker publish đúng HOST_IP:HOST_PORT?"}
    F -->|"Không"| G["docker port / inspect / recreate với -p đúng"]
    F -->|"Có"| H{"Client dùng đúng host IP và giao thức?"}
    H -->|"Không"| I["Sửa URL, IPv4/IPv6, TCP/UDP"]
    H -->|"Có"| J{"Network/firewall/NAT/proxy cho phép?"}
    J -->|"Không"| K["Kiểm tra routing, Docker Desktop, host/cloud firewall"]
    J -->|"Có"| L["Kiểm tra HTTP, TLS, auth và application logs"]
```

### 12.1. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân cần xét | Cách xử lý |
| --- | --- | --- |
| `curl 127.0.0.1:18080` được, máy LAN không gọi được | Host port chỉ bind loopback | Đúng nếu yêu cầu local-only; nếu thật sự cần LAN, chọn host IP phù hợp và firewall/auth |
| Máy LAN truy cập được khi không mong muốn | Bỏ HOST_IP hoặc dùng `0.0.0.0` | Chỉ bind `127.0.0.1` hoặc IP được phê duyệt; rà soát IPv6, firewall và version |
| `docker port` thấy mapping nhưng `curl` thất bại | App chỉ bind loopback trong container, sai cổng hoặc app chết | Xem log/listener của app, chỉnh app `0.0.0.0` trong container |
| `bind: address already in use` / port is already allocated | Host IP/port đã bị chiếm bởi process hoặc mapping khác | Chọn host port trống; kiểm tra Docker containers và listener host |
| `cannot assign requested address` | HOST_IP không có/không được hỗ trợ trên daemon host | Dùng IP thật, xem host interfaces/engine/desktop setup |
| Local IPv4 hoạt động, IPv6 không | Chỉ bind IPv4 hoặc chưa cấu hình IPv6 publish/route | Kiểm tra `docker port`, `curl -4/-6`, bridge và daemon |
| Lệnh `-p 18080:8000` xuất cổng ra nhiều interface | Không ghi HOST_IP, Docker dùng default wildcard | Viết rõ `127.0.0.1:18080:8000` nếu local-only |
| UDP client không nhận phản hồi | Publish TCP trong khi ứng dụng dùng UDP | Dùng `/udp`, kiểm tra bằng client UDP phù hợp |
| `EXPOSE 8000` nhưng host không kết nối được | EXPOSE không tạo port mapping | Dùng `-p` hoặc Compose `ports` khi thực sự cần |
| Compose sửa `ports` nhưng container vẫn mapping cũ | Chỉ `restart`, không recreate | `docker compose up -d` áp dụng cấu hình mới |
| `-p` bị bỏ qua với `--network host` | Host networking không dùng bridge port publishing | Bind trực tiếp listener trên host và chọn host mode đúng nhu cầu |
| Host firewall có rule chặn nhưng port vẫn tiếp cận được | Docker port forwarding/NAT có thể tương tác iptables/nftables/ufw khác mong đợi | Kiểm tra rules thực tế và Docker firewall integration; không suy chỉ từ cấu hình ufw |
| Host chỉ bind IP LAN nhưng client từ interface khác vẫn tới được | Có forwarding/direct routing hoặc mạng host đặc thù | Kiểm tra route, kernel forwarding, firewall theo source/interface, chính sách bridge |

### 12.2. Lệnh kiểm tra nhanh

```bash
docker ps
docker port port-lab-local
docker inspect --format '{{json .HostConfig.PortBindings}}' port-lab-local
docker inspect --format '{{json .NetworkSettings.Ports}}' port-lab-local
docker logs --tail 40 port-lab-local

# Kiểm tra đúng địa chỉ và protocol từ Docker host:
curl -4 -v --connect-timeout 3 http://127.0.0.1:18080/
```

Các lệnh ở trên dùng tên `port-lab-local` nên chỉ hợp lệ **khi container đó còn tồn tại** (mục 4). `PortBindings` ghi cấu hình publish, `NetworkSettings.Ports` mô tả mapping hiện tại; cả hai không thay thế phép thử thực tế.

Trên Linux, `ss -lntp` có thể giúp xem process đang nghe ở host, nhưng **không phải bằng chứng duy nhất** của Docker publishing: triển khai dựa trên NAT/filter có thể không xuất hiện như một user-space listener thông thường. Hãy phối hợp inspect, network test, firewall và application logs.

## 13. Giới hạn an toàn: localhost, reverse proxy và mạng nội bộ

### 13.1. Khi nào nên bind 127.0.0.1?

- API dev dùng trên chính laptop/host, không cho người khác trong LAN truy cập.
- Trang admin/test endpoint chỉ để một reverse proxy **trên cùng host** truy cập qua địa chỉ host loopback, nếu topology đó đúng.
- Công cụ kiểm thử hoặc metrics phục vụ host-local monitoring, có policy xác thực và phân quyền phù hợp.

Ví dụ reverse proxy chạy **trong một container khác** trên Docker bridge thường **không thể** gọi dịch vụ trên host loopback `127.0.0.1` bằng cách dùng chính loopback của proxy container; phải thiết kế network chung, host gateway hoặc cấu hình proxy hợp lệ. Đừng giả định tất cả container đều chia sẻ host loopback.

### 13.2. Khi nào nên publish trên IP LAN hoặc 0.0.0.0?

- Service được phê duyệt cho phép người dùng trong mạng nội bộ hoặc từ ingress đã xác định.
- Có TLS, authentication, firewall/ACL, log và giám sát phù hợp; biết rõ Docker host/VM đang dùng những interface nào.
- Đã kiểm tra từ **client hợp lệ và client không được phép**, kể cả IPv4/IPv6, và có kế hoạch thu hồi mở port nếu phát hiện rò rỉ.

**Không mở `0.0.0.0` chỉ vì `curl localhost` bị lỗi.** Trước tiên hãy chẩn đoán process listener, container port, host IP/port, routing và firewall.

### 13.3. Cổng không publish vẫn có thể dùng trong mạng Docker

Nếu hai container cùng user-defined network, ứng dụng có thể trao đổi qua IP/tên service và **container port**, không cần publish tới host. Đây thường là lựa chọn tốt hơn cho database, broker hoặc dịch vụ backend chỉ phục vụ các container khác trong stack.

Nếu muốn client bên ngoài vào hệ thống, có thể chỉ publish cổng **reverse proxy/ingress**, không publish mọi backend. Tuy nhiên, service discovery và isolation cần đi kèm quyền truy cập hợp lý, network policy và application authentication.

### 13.4. Không dựa vào một lớp bảo vệ duy nhất

Mặc dù `-p 127.0.0.1:...` thường thu hẹp phạm vi host access, nó không thay thế:

- Cập nhật Docker Engine, kiểm tra các cảnh báo về localhost publishing trên phiên bản cũ.
- Firewall theo interface, source IP/network và cloud security group nếu áp dụng.
- Xác thực và phân quyền của ứng dụng; dùng TLS phù hợp khi truyền qua mạng không tin cậy.
- Phân đoạn Docker networks, ngăn container không tin cậy trực tiếp vào service nhạy cảm.
- Kiểm thử bằng máy ngoài host, theo cả IPv4/IPv6 và các đường route được phép.

## 14. Bài tập thực hành và câu hỏi tự đánh giá

### 14.1. Bài tập

1. Chạy `port-lab-local` với `-p 127.0.0.1:18080:8000`. Dùng `docker port`, `docker inspect` và `curl` xác minh bind IP/cổng.
2. Từ một máy khác trong LAN được phép thử, gọi `HOST_LAN_IP:18080`. Giải thích vì sao không nên dùng `127.0.0.1` của máy thứ hai để gọi Docker host.
3. So sánh với `port-lab-all` dùng `-p 0.0.0.0:18081:8000`. Ghi lại khác biệt trong `docker port` và kết quả từ máy ngoài host.
4. Chạy `port-lab-wrong-listener`. Giải thích vì sao Python gọi loopback **trong container** được nhưng host mapping lại không dùng được.
5. Tạo Compose service với `host_ip: 127.0.0.1` rồi đối chiếu long syntax với short syntax `127.0.0.1:18080:8000`.
6. Tạo image có `EXPOSE 8000`, dùng `-P` và quan sát Docker cấp host port/IP thực tế nào.
7. (Tùy chọn) Chạy lab `::1` trên máy hỗ trợ IPv6, ghi lại sự khác biệt khi gọi `curl -4` và `curl -6`.
8. Thiết kế topology có proxy, API, database: chỉ publish cổng proxy phù hợp, để API/database giao tiếp nội bộ qua user-defined Docker networks. Nêu nơi cần TLS, firewall và authentication.

### 14.2. Câu hỏi suy luận

1. Trong `-p 127.0.0.1:18080:8000`, mỗi địa chỉ/cổng thuộc network namespace nào?
2. Vì sao `0.0.0.0` ở host publish khác về ý nghĩa với `0.0.0.0` ở listener trong container?
3. `-p 18080:8000` có bảo đảm chỉ localhost không? Những cấu hình nào có thể ảnh hưởng mặc định?
4. Khi nào một IP cụ thể của Docker host thích hợp hơn `0.0.0.0`? Vì sao vẫn cần firewall/source-based access policy?
5. `EXPOSE`, `-P`, `-p`, Compose `expose` và Compose `ports` khác nhau ở đâu?
6. Tại sao mở wildcard host IP không thể sửa lỗi ứng dụng chỉ bind `127.0.0.1` trong container?
7. Vì sao cần kiểm thử cả `127.0.0.1` và `::1` khi yêu cầu localhost dual-stack?
8. `docker port` cho biết điều gì và tại sao không đủ để chứng minh client từ LAN thực sự vào được?
9. Một reverse proxy container có thể mặc định kết nối tới API host loopback `127.0.0.1` không? Giải thích network namespace.
10. Vì sao không nên dùng `docker compose restart` để áp thay đổi `ports` mới?
11. Vì sao Docker Engine phiên bản cũ, direct routing hoặc firewall host có thể khiến phạm vi tiếp cận khác suy luận đơn giản từ `HOST_IP`?
12. Nếu muốn hạn chế API cho một dải CIDR client, chỉ dùng `-p HOST_IP:...` đã đủ chưa? Cần những lớp kiểm soát nào khác?

### 14.3. Dọn tài nguyên bài lab

Chỉ xóa các container/network và image **được tạo riêng cho các bước thực hành đã chạy**:

```bash
docker rm -f port-lab-local port-lab-all port-lab-wrong-listener \
  port-lab-auto port-lab-default
docker network rm port-lab-private
docker image rm port-lab-server:1
```

Nếu chưa chạy một phần lab hoặc đã dọn ở bước trước, Docker có thể báo “No such container/network/image”; không cần xóa gì khác để sửa lỗi đó. Lệnh Docker Compose `docker compose down` chỉ dùng trong **đúng thư mục Compose lab** và cần biết nó ảnh hưởng đến những service nào. Không dùng `docker system prune` để dọn host đang chia sẻ với dự án khác.

## Tài liệu tham khảo

- [Docker Docs — Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): ý nghĩa `-p`, `0.0.0.0`, IP host và rủi ro public exposure.
- [Docker CLI — docker container run / publish](https://docs.docker.com/reference/cli/docker/container/run/#publish-or-expose-port--p---expose): cú pháp host IP/port, TCP/UDP và cấu hình runtime.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): published port, direct routing, bind address mặc định và network option `com.docker.network.bridge.host_binding_ipv4`.
- [Docker Docs — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): IPv4/IPv6, hạn chế loopback, ghi chú an ninh cho Docker phiên bản cũ và cách publish.
- [Docker Compose — Services reference / ports](https://docs.docker.com/reference/compose-file/services/#ports): `ports` short syntax, long syntax với `host_ip` và `protocol`.
- [Docker Compose — Services reference / expose](https://docs.docker.com/reference/compose-file/services/#expose): `expose` chỉ mô tả cổng nội bộ.
- [Docker Docs — Networking overview](https://docs.docker.com/engine/network/): network namespaces, host networking và container networking.
- [Docker Docs — Packet filtering and firewalls](https://docs.docker.com/engine/network/firewall-iptables/): cách Docker tương tác firewall, NAT và các chain dành cho rule được quản trị.
