# Ánh xạ cổng TCP hoặc UDP và lựa chọn địa chỉ bind trên host

> **Chương:** Mạng container, DNS và công bố dịch vụ

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi ứng dụng chạy trong container, network namespace tạo ra ngăn xếp mạng riêng với địa chỉ IP và các cổng riêng. Để client bên ngoài truy cập dịch vụ, người vận hành có thể công bố một cổng của container qua địa chỉ và cổng trên máy chủ.

Docker hỗ trợ ánh xạ cổng TCP hoặc UDP, chọn cổng host, chọn địa chỉ IPv4/IPv6 để bind và kiểm tra cấu hình đã áp dụng. Lựa chọn địa chỉ bind ảnh hưởng trực tiếp đến phạm vi mạng có thể truy cập dịch vụ. Bind vào loopback thường phù hợp cho dịch vụ chỉ dành cho máy host hoặc reverse proxy cục bộ; bind trên mọi interface có thể làm dịch vụ tiếp cận từ mạng bên ngoài nếu firewall và routing cho phép.

## 1. Cổng trong container và cổng trên host

Một tiến trình trong container lắng nghe trên một cổng thuộc network namespace của container. Ví dụ, web server có thể lắng nghe TCP port `8080` trong container. Máy host có cổng riêng, chẳng hạn `18080`. Docker có thể cấu hình đường chuyển tiếp từ `host:18080` đến `container:8080`.

Các thành phần của ánh xạ:

- **Container port:** cổng mà ứng dụng lắng nghe bên trong container.
- **Host port:** cổng được công bố trên máy host.
- **Host IP / bind address:** địa chỉ mạng của host mà cổng được gắn vào.
- **Protocol:** TCP hoặc UDP; nếu bỏ qua, Docker mặc định dùng TCP.

Luồng kết nối điển hình:

```mermaid
flowchart LR
    C["Client"] --> H["Host IP:18080/TCP"]
    H --> N["Docker port forwarding / NAT"]
    N --> P["Container IP:8080/TCP"]
    P --> A["Application listener"]
```

Ví dụ ánh xạ `127.0.0.1:18080` trên host đến `8080` trong container:

```bash
docker run -d \
  --name web-demo \
  -p 127.0.0.1:18080:8080/tcp \
  web-image:1.0
```

Client trên chính host có thể truy cập `http://127.0.0.1:18080`. Docker chuyển kết nối đến cổng TCP `8080` của container `web-demo`.

Host port và container port không cần giống nhau. Một ứng dụng có thể luôn lắng nghe trên `8080` bên trong container, trong khi mỗi môi trường chọn host port khác nhau để tránh xung đột hoặc tuân theo quy hoạch mạng.

## 2. Cú pháp publish port của Docker

Cú pháp phổ biến:

```text
-p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]
```

Có thể dùng tên đầy đủ `--publish` thay cho `-p`.

Ví dụ:

```bash
# Host port 8080 chuyển đến container port 80, TCP mặc định
docker run -d --name web-a -p 8080:80 nginx:alpine

# Ghi rõ TCP
docker run -d --name web-b -p 8081:80/tcp nginx:alpine

# Bind chỉ trên loopback IPv4 của host
docker run -d --name web-local -p 127.0.0.1:8082:80/tcp nginx:alpine

# Bind trên một địa chỉ IPv4 cụ thể của host
docker run -d --name web-private -p 192.0.2.10:8083:80/tcp nginx:alpine

# Công bố cổng UDP
docker run -d --name dns-demo -p 1053:53/udp dns-image:1.0
```

Địa chỉ `192.0.2.10` trong ví dụ là địa chỉ tài liệu minh họa. Khi vận hành, thay bằng địa chỉ thực đã được gán cho host. Nếu địa chỉ không thuộc host hoặc không được runtime hỗ trợ bind, việc tạo container có thể thất bại.

Trong cú pháp trên, `HOST_IP` là tùy chọn. Nếu bỏ qua, Docker thường bind cổng đã publish trên mọi địa chỉ IPv4 của host (`0.0.0.0`); khi host và daemon được cấu hình IPv6, phạm vi IPv6 cũng cần được kiểm tra riêng. Vì vậy, bỏ `HOST_IP` có thể làm dịch vụ tiếp cận từ các interface mạng khác, tùy firewall và routing.

### 2.1. Chỉ định host port và container port

Ví dụ:

```bash
docker run -d --name api \
  -p 9000:8080 \
  api-image:1.0
```

Kết quả:

- Client kết nối đến host port `9000`.
- Docker chuyển tiếp đến container port `8080`.
- Ứng dụng trong container phải lắng nghe port `8080`.

Nếu ứng dụng lắng nghe port `3000` nhưng cấu hình publish trỏ đến `8080`, kết nối sẽ không tới đúng listener. Docker không tự thay đổi cấu hình port của ứng dụng.

### 2.2. Ghi rõ giao thức

Nếu không ghi `/PROTOCOL`, Docker mặc định ánh xạ TCP. Với dịch vụ UDP, cần ghi rõ `/udp`:

```bash
docker run -d --name metrics-udp \
  -p 8125:8125/udp \
  metrics-image:1.0
```

Một port number có thể được dùng đồng thời cho TCP và UDP vì đây là hai không gian transport riêng. Nếu ứng dụng cung cấp cả hai giao thức, khai báo hai mapping:

```bash
docker run -d --name service-both \
  -p 5353:5353/tcp \
  -p 5353:5353/udp \
  service-image:1.0
```

Mapping TCP không tự động tạo mapping UDP tương ứng. Cần công bố riêng từng protocol.

## 3. Chọn địa chỉ bind trên host

Địa chỉ bind xác định interface hoặc nhóm interface mà Docker công bố host port. Đây là quyết định quan trọng về khả năng truy cập và bề mặt tấn công.

### 3.1. Bind vào 127.0.0.1

Ví dụ:

```bash
docker run -d --name admin-ui \
  -p 127.0.0.1:8080:8080 \
  admin-image:1.0
```

Cổng chỉ được công bố trên loopback IPv4 của host. Người dùng trên chính host có thể truy cập `127.0.0.1:8080`; máy khác trong LAN không thể kết nối trực tiếp qua địa chỉ LAN của host bằng mapping này.

Trường hợp phù hợp:

- Giao diện quản trị chỉ dành cho người vận hành đăng nhập trên host.
- Dịch vụ backend được reverse proxy trên cùng host truy cập qua loopback.
- Công cụ phát triển chỉ cần mở cổng cho máy local.
- API nội bộ không có yêu cầu truy cập từ mạng ngoài.

Bind loopback không thay thế xác thực ứng dụng. Người dùng hoặc tiến trình khác trên cùng host vẫn có thể truy cập dịch vụ nếu có quyền sử dụng host.

### 3.2. Bind vào 0.0.0.0 hoặc bỏ HOST_IP

`0.0.0.0` biểu thị mọi địa chỉ IPv4 local của host. Ví dụ:

```bash
docker run -d --name public-web \
  -p 0.0.0.0:8080:80/tcp \
  nginx:alpine
```

Cách viết ngắn tương đương trong trường hợp mặc định IPv4:

```bash
docker run -d --name public-web-short \
  -p 8081:80 \
  nginx:alpine
```

Khi đó, dịch vụ có thể được truy cập qua các địa chỉ IPv4 phù hợp của host, ví dụ địa chỉ LAN hoặc địa chỉ public nếu host có route và firewall cho phép. Việc publish không tự tạo kết nối Internet nếu host nằm sau NAT hoặc firewall chặn cổng.

Không nên dùng `0.0.0.0` mặc định cho database, dashboard quản trị hoặc API nhạy cảm nếu dịch vụ chỉ cần được truy cập cục bộ. Nếu cần công bố ra mạng, kết hợp firewall, xác thực, TLS và quy tắc phân đoạn mạng.

### 3.3. Bind vào một địa chỉ interface cụ thể

Một host có thể có nhiều interface: LAN, management, VPN, public hoặc mạng storage. Có thể bind vào một địa chỉ cụ thể để giới hạn đường truy cập:

```bash
docker run -d --name internal-api \
  -p 10.20.0.15:8443:8443/tcp \
  api-image:1.0
```

Trong ví dụ, cổng host chỉ được gắn vào địa chỉ `10.20.0.15`. Hãy xác nhận địa chỉ đó đang được gán cho host và route của client phù hợp. Nếu interface thay đổi địa chỉ, cấu hình bind có thể không còn hợp lệ khi khởi chạy container.

Bind vào địa chỉ interface không tự thay thế firewall. Các host khác vẫn có thể truy cập nếu có route, policy và firewall cho phép.

### 3.4. Bind IPv6

Nếu host và Docker daemon hỗ trợ IPv6, có thể chỉ định địa chỉ IPv6 trong cú pháp publish. Địa chỉ IPv6 literal thường cần đặt trong dấu ngoặc vuông để phân tách rõ với dấu hai chấm của cú pháp port:

```bash
# Loopback IPv6
docker run -d --name web-v6 \
  -p '[::1]:8080:80/tcp' \
  nginx:alpine

# Một địa chỉ IPv6 cụ thể của host
docker run -d --name web-v6-private \
  -p '[2001:db8::10]:8080:80/tcp' \
  nginx:alpine
```

`2001:db8::/32` là dải địa chỉ dành cho tài liệu, chỉ dùng minh họa. Khi triển khai thật, cần dùng địa chỉ IPv6 được cấp và cấu hình Docker network/daemon hỗ trợ IPv6. Kiểm tra firewall IPv6 riêng; không giả định firewall IPv4 cũng bảo vệ IPv6.

Địa chỉ bind trên host và địa chỉ listener bên trong container là hai cấu hình khác nhau. Ứng dụng phải lắng nghe trên địa chỉ container phù hợp để traffic được chuyển tiếp đến.

## 4. Ứng dụng phải lắng nghe trên địa chỉ nào trong container?

Một lỗi phổ biến là publish đúng port nhưng ứng dụng vẫn không truy cập được vì chỉ bind vào loopback của container.

Giả sử ứng dụng chạy trong container và bind:

```text
127.0.0.1:8080
```

Listener này chỉ nhận kết nối đi vào loopback bên trong network namespace của container. Kết nối được Docker chuyển đến địa chỉ IP của container không đi qua loopback đó, nên client từ host có thể không truy cập được.

Với dịch vụ cần nhận kết nối từ mạng container, ứng dụng thường phải bind vào:

```text
0.0.0.0:8080
```

hoặc địa chỉ interface phù hợp bên trong container. Ví dụ cấu hình server:

```javascript
server.listen(8080, "0.0.0.0");
```

Đối với server Go:

```go
http.ListenAndServe(":8080", handler)
```

Địa chỉ `:8080` trong ví dụ Go thường lắng nghe trên các địa chỉ local không chỉ định cụ thể, theo cấu hình mạng của hệ điều hành. Hãy kiểm tra hành vi IPv4/IPv6 nếu ứng dụng cần hỗ trợ cả hai.

Không nhầm `0.0.0.0` bên trong container với `0.0.0.0` trên host. Địa chỉ thứ nhất quyết định ứng dụng nhận traffic trên interface container; địa chỉ thứ hai quyết định host port được công bố trên interface nào của máy host.

## 5. EXPOSE không đồng nghĩa với publish port

Dockerfile có thể khai báo:

```dockerfile
FROM nginx:alpine
EXPOSE 80/tcp
```

`EXPOSE` ghi metadata cho biết image dự kiến sử dụng port nào. Nó không tự tạo host port mapping và không mở firewall trên host.

Muốn công bố cổng khi chạy container, dùng `-p` hoặc `--publish`:

```bash
docker run -d --name web \
  -p 8080:80 \
  web-image:1.0
```

Có thể khai báo nhiều dòng `EXPOSE` cho nhiều port hoặc protocol:

```dockerfile
EXPOSE 8080/tcp
EXPOSE 5353/udp
```

Các metadata này giúp người dùng hiểu cách chạy image và được dùng bởi tùy chọn publish-all. Chúng không buộc ứng dụng phải lắng nghe các cổng đó và cũng không đảm bảo listener tồn tại.

### 5.1. Publish tất cả cổng được expose bằng -P

Tùy chọn `-P` hoặc `--publish-all` yêu cầu Docker công bố các cổng được image khai báo bằng `EXPOSE` trên các host port được cấp tự động:

```bash
docker run -d --name web-auto -P web-image:1.0
```

Docker chọn host port khả dụng theo cơ chế cấp port của engine. Dùng `docker port` để xem mapping:

```bash
docker port web-auto
```

`-P` hữu ích trong môi trường thử nghiệm hoặc khi host port cố định không cần thiết. Trong triển khai cần endpoint ổn định, thường nên chỉ định `-p HOST_PORT:CONTAINER_PORT` để biết rõ cổng client phải sử dụng.

`-P` không có nghĩa là publish mọi port mà ứng dụng đang lắng nghe. Nó dựa trên các port được khai báo trong image metadata hoặc cấu hình expose của container.

## 6. Ánh xạ nhiều cổng và tránh xung đột

Một container có thể cần nhiều cổng, ví dụ HTTP, HTTPS, metrics hoặc một giao thức UDP:

```bash
docker run -d --name app \
  -p 127.0.0.1:8080:8080/tcp \
  -p 10.20.0.15:8443:8443/tcp \
  -p 10.20.0.15:8125:8125/udp \
  app-image:1.0
```

Trong ví dụ:

- HTTP chỉ được publish trên loopback.
- HTTPS được publish trên interface có địa chỉ `10.20.0.15`.
- Metrics UDP cũng được publish trên địa chỉ đó.

Host port đã được một tiến trình hoặc mapping khác sử dụng có thể gây lỗi khi Docker tạo container. Xung đột cần được xét theo địa chỉ bind, port và protocol. TCP `8080` và UDP `8080` là hai mapping riêng, nhưng hai container không thể cùng chiếm một host endpoint trùng nhau theo cùng protocol.

Nếu một container cần nhiều instance, có thể giữ nguyên container port và chọn host port khác nhau:

```bash
docker run -d --name api-1 -p 18081:8080 api-image:1.0
docker run -d --name api-2 -p 18082:8080 api-image:1.0
```

Trong triển khai production, reverse proxy hoặc load balancer thường là cách quản lý endpoint ổn định cho nhiều replica. Không cần công bố mọi container port trực tiếp ra host nếu các container chỉ giao tiếp qua một Docker network riêng.

## 7. Cấu hình port trong Docker Compose

Trong Compose, trường `ports` khai báo ánh xạ host-to-container. Cú pháp ngắn:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
```

Nên đặt giá trị ở dạng chuỗi có dấu nháy để YAML không diễn giải sai cú pháp có dấu hai chấm.

Có thể dùng cú pháp dài để thể hiện rõ từng trường:

```yaml
services:
  api:
    image: api-image:1.0
    ports:
      - target: 8080
        published: "18080"
        host_ip: 127.0.0.1
        protocol: tcp

      - target: 5353
        published: "15353"
        host_ip: 10.20.0.15
        protocol: udp
```

Ý nghĩa:

- `target`: cổng bên trong container.
- `published`: cổng trên host.
- `host_ip`: địa chỉ host dùng để bind.
- `protocol`: `tcp` hoặc `udp`.

Nếu bỏ `host_ip`, mapping thường được công bố trên mọi địa chỉ host theo hành vi mặc định của engine. Nếu bỏ `protocol`, mặc định là TCP.

Kiểm tra cấu hình Compose đã render:

```bash
docker compose config
```

Khởi chạy service:

```bash
docker compose up -d
```

Xem mapping của container:

```bash
docker compose ps
docker compose port api 8080
```

Compose chỉ mô tả yêu cầu publish. Khả năng truy cập thực tế còn phụ thuộc Docker Engine, firewall, route, listener trong container và môi trường chạy. Khi dùng nhiều file Compose hoặc biến môi trường, kiểm tra kết quả `docker compose config` để biết giá trị cuối cùng.

## 8. Port publishing trên các loại Docker network

### 8.1. Bridge network

Bridge là lựa chọn phổ biến cho container chạy độc lập trên một Docker host. Container có địa chỉ IP trong bridge network. Publish port tạo đường truy cập từ host đến container port theo cơ chế NAT hoặc proxy mà Docker engine triển khai.

Ví dụ:

```bash
docker network create app-net
docker run -d --name api --network app-net api-image:1.0
docker run -d --name web \
  --network app-net \
  -p 127.0.0.1:8080:80 \
  nginx:alpine
```

Các container cùng user-defined bridge có thể giao tiếp qua tên hoặc địa chỉ mạng nội bộ theo cấu hình DNS của Docker. Giao tiếp container-to-container trên cùng network thường không cần publish port ra host. Chỉ publish những dịch vụ cần client bên ngoài network truy cập.

### 8.2. Host network

Khi container sử dụng network mode `host` trên nền tảng hỗ trợ, container chia sẻ network namespace của host. Ứng dụng bind trực tiếp vào cổng host; tùy chọn `-p` không có tác dụng trong mode này và Docker có thể cảnh báo mapping bị bỏ qua.

Ví dụ:

```bash
docker run --network host api-image:1.0
```

Ứng dụng cần tự chọn port và địa chỉ bind trên host. Hai instance cùng bind một host port sẽ xung đột. Host network cũng làm giảm mức cô lập mạng so với bridge, nên cần cân nhắc trước khi dùng.

Docker Desktop có khác biệt về triển khai host networking so với Docker Engine Linux và phụ thuộc phiên bản/cấu hình. Không suy ra rằng hành vi Linux native sẽ giống hệt trên mọi nền tảng Desktop.

### 8.3. Overlay và Swarm

Trong Docker Swarm, service có thể publish port theo routing mesh hoặc host mode. Routing mesh cho phép truy cập published port trên các node trong swarm và chuyển tiếp đến task phù hợp; host mode gắn published port với node đang chạy task. Đây là mô hình service-level khác với mapping container đơn lẻ.

Khi vận hành Swarm, cần kiểm tra `mode`, port availability trên node, routing mesh, firewall giữa các node và chính sách placement. Không áp dụng máy móc ví dụ `docker run -p` cho service Swarm mà không hiểu mô hình publish của service.

## 9. Cách Docker chuyển tiếp cổng và vai trò firewall

Trên Linux, Docker thường dùng quy tắc NAT của hệ thống firewall để chuyển traffic từ host port đến địa chỉ và port của container. Tùy cấu hình engine và nền tảng, có thể có userland proxy hoặc cơ chế chuyển tiếp khác.

Vì vậy, không phải lúc nào `ss -lntup` cũng hiển thị một tiến trình user-space đang listen trên mỗi host port được publish. Khi chẩn đoán, cần xem cả Docker port mapping, firewall/NAT rules và listener trong container.

Các lớp kiểm soát cần xem xét:

- Docker port publishing xác định endpoint host-to-container.
- Host firewall kiểm soát traffic được phép đi vào hoặc đi qua host.
- Router, security group hoặc network ACL kiểm soát đường từ mạng khác.
- Ứng dụng kiểm soát xác thực, authorization và TLS ở tầng dịch vụ.

Không coi việc publish port là cấu hình firewall hoàn chỉnh. Một mapping bind trên `0.0.0.0` có thể mở dịch vụ trên nhiều interface; firewall cần giới hạn nguồn truy cập theo yêu cầu. Kiểm tra cả IPv4 và IPv6 nếu host hỗ trợ hai giao thức.

## 10. Kiểm tra port mapping và khả năng truy cập

### 10.1. Xem port đã publish

Xem mapping của container:

```bash
docker port web
```

Kết quả có thể có dạng:

```text
80/tcp -> 127.0.0.1:8080
```

Xem cấu hình chi tiết:

```bash
docker inspect --format '{{json .NetworkSettings.Ports}}' web
```

Trường `NetworkSettings.Ports` cho biết mapping mà Docker ghi nhận cho container. Với container chưa chạy hoặc port chưa publish, giá trị có thể rỗng hoặc không có binding tương ứng.

Liệt kê container và port:

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

### 10.2. Kiểm tra từ host

Với dịch vụ HTTP:

```bash
curl -v http://127.0.0.1:8080/
```

Kiểm tra TCP port có thể dùng:

```bash
nc -vz 127.0.0.1 8080
```

Trên Linux, xem socket và tiến trình:

```bash
ss -lntup
```

Như đã nêu, mapping NAT có thể không hiện như socket do một tiến trình user-space listen. Vì vậy, kết hợp `docker port`, `docker inspect`, firewall rules và phép thử kết nối.

### 10.3. Kiểm tra từ máy khác

Nếu mapping bind vào địa chỉ LAN, thử từ một máy khác trong mạng:

```bash
curl -v http://10.20.0.15:8080/
```

Nếu kết nối local thành công nhưng từ máy khác thất bại, kiểm tra:

- Mapping có bind vào loopback thay vì địa chỉ LAN hoặc mọi interface không.
- Firewall host có cho phép traffic đến host port không.
- Router, VLAN hoặc security group có chặn đường không.
- Client có route đến địa chỉ host không.
- Ứng dụng có lắng nghe đúng container port và interface không.

### 10.4. Kiểm tra UDP

UDP không có handshake như TCP. `nc -u` có thể gửi datagram nhưng việc không nhận lỗi không chứng minh ứng dụng đã nhận hoặc xử lý datagram. Hãy kiểm tra phản hồi giao thức, log ứng dụng hoặc capture packet:

```bash
nc -vzu 127.0.0.1 1053
sudo tcpdump -ni any udp port 1053
```

Khi kiểm thử UDP, dùng client hiểu giao thức nếu có, ví dụ `dig` cho DNS. Xác nhận packet đến host, được chuyển tiếp vào container và ứng dụng trả phản hồi phù hợp.

## 11. Thực hành: publish TCP và UDP với bind address khác nhau

Bài thực hành sử dụng một web server mẫu và một UDP service minh họa. Chạy trên Docker Engine Linux hoặc Docker Desktop đã khởi động.

### Bước 1: Chạy web server chỉ trên loopback host

```bash
docker run -d --name web-local-lab \
  -p 127.0.0.1:18080:80/tcp \
  nginx:alpine
```

Kiểm tra từ host:

```bash
curl -I http://127.0.0.1:18080/
docker port web-local-lab
```

Kết quả mong đợi: host port `18080` chuyển đến container port `80/TCP`, chỉ bind vào loopback IPv4.

### Bước 2: So sánh với mapping trên mọi IPv4 interface

```bash
docker run -d --name web-all-lab \
  -p 18081:80/tcp \
  nginx:alpine
```

Kiểm tra:

```bash
docker port web-all-lab
docker inspect --format '{{json .NetworkSettings.Ports}}' web-all-lab
```

So sánh địa chỉ bind của hai container. Mapping thứ hai dùng mặc định của Docker và có thể tiếp cận qua interface host phù hợp nếu firewall/routing cho phép.

### Bước 3: Thử cổng UDP

Dùng một image có UDP server phù hợp với bài lab. Ví dụ, nếu đã có image DNS thử nghiệm lắng nghe UDP port 53:

```bash
docker run -d --name dns-lab \
  -p 127.0.0.1:1053:53/udp \
  dns-lab-image:1.0
```

Kiểm tra bằng client DNS trên host nếu công cụ hỗ trợ chỉ định port:

```bash
dig @127.0.0.1 -p 1053 example.test
```

Đối chiếu log server và packet capture nếu không nhận được phản hồi. Không dùng kết quả của phép thử TCP để kết luận mapping UDP hoạt động.

### Bước 4: Thu dọn

```bash
docker rm -f web-local-lab web-all-lab dns-lab
```

Chỉ chạy lệnh xóa với đúng các container lab đã tạo. Nếu đang dùng tên container khác hoặc muốn giữ dữ liệu/log, điều chỉnh danh sách trước khi thực hiện.

## 12. Lỗi thường gặp và cách xử lý

**Container chạy nhưng host không truy cập được.** Kiểm tra đã publish port chưa bằng `docker port` và `docker inspect`. `EXPOSE` trong Dockerfile không tự publish. Xác nhận ứng dụng lắng nghe đúng container port và không chỉ bind vào `127.0.0.1` bên trong container.

**Truy cập bằng localhost được nhưng máy khác không truy cập được.** Mapping có thể chỉ bind vào `127.0.0.1`. Nếu cần truy cập từ LAN, bind vào địa chỉ interface phù hợp hoặc mọi interface, sau đó giới hạn nguồn bằng firewall.

**Port đã được sử dụng.** Chọn host port khác hoặc xác định container/tiến trình đang giữ endpoint. Kiểm tra cả địa chỉ bind và protocol; TCP và UDP là hai mapping riêng.

**Publish TCP hoạt động nhưng UDP thất bại.** Kiểm tra mapping có `/udp` chưa, ứng dụng có lắng nghe UDP không và firewall có cho phép UDP không. Một mapping TCP không bao gồm UDP.

**Đã publish đúng port nhưng ứng dụng vẫn không phản hồi.** Kiểm tra listener bên trong container, địa chỉ bind, log, trạng thái process và cấu hình ứng dụng. Docker không tự thay đổi port mà server lắng nghe.

**Mapping vào IP host cụ thể không khởi tạo được.** Kiểm tra địa chỉ IP có thực sự được gán cho host tại thời điểm tạo container không và cú pháp IPv6 có dấu ngoặc phù hợp không.

**Không thấy host port trong `ss`.** Docker có thể dùng NAT thay vì tiến trình user-space listen. Kiểm tra Docker mapping và firewall/NAT rules; không chỉ dựa vào `ss`.

**Docker Compose công bố port ngoài dự kiến.** Xem `docker compose config`, kiểm tra dấu nháy YAML, biến môi trường, file override và trường `host_ip`.

**Container dùng host network nhưng -p không có tác dụng.** Trong host network mode, container dùng network namespace của host và port publishing bị bỏ qua. Cấu hình listener trực tiếp trên host và kiểm tra xung đột cổng.

## 13. Lựa chọn bind address theo mục tiêu triển khai

| Nhu cầu | Bind address thường phù hợp | Kiểm soát bổ sung |
|---|---|---|
| Chỉ truy cập từ máy host | 127.0.0.1 hoặc ::1 | Xác thực ứng dụng nếu có nhiều user local |
| Reverse proxy trên cùng host | Loopback hoặc interface nội bộ riêng | Chỉ cho proxy truy cập backend |
| Chỉ phục vụ một mạng LAN/VLAN | IP của interface tương ứng | Firewall giới hạn subnet nguồn |
| Dịch vụ public | Địa chỉ public hoặc mọi interface theo thiết kế | Firewall, TLS, authentication, rate limit |
| Service-to-service cùng Docker network | Thường không cần publish host port | Dùng user-defined network và service discovery |
| Dịch vụ quản trị | Loopback hoặc management interface | VPN, allowlist, authentication và audit |

Đây là hướng lựa chọn, không phải quy tắc cứng. Cần xét cách triển khai thực tế, firewall, reverse proxy, IPv6, Docker Desktop và network mode.

Một nguyên tắc hữu ích là chỉ công bố cổng ra host khi có client bên ngoài Docker network cần truy cập. Các dịch vụ backend có thể giao tiếp qua Docker network riêng bằng service name và container port, giảm số endpoint mở trên host.

## 14. Checklist trước khi publish port

Trước khi triển khai, xác nhận:

- [ ] Ứng dụng lắng nghe đúng container port.
- [ ] Ứng dụng bind vào interface container phù hợp, thường là `0.0.0.0` khi nhận traffic từ Docker network.
- [ ] Chọn đúng protocol TCP hoặc UDP.
- [ ] Host port chưa bị sử dụng.
- [ ] Chọn host IP đúng với phạm vi client cần truy cập.
- [ ] Không bind mọi interface nếu dịch vụ chỉ cần truy cập cục bộ.
- [ ] Firewall IPv4 và IPv6 được cấu hình theo yêu cầu.
- [ ] Không nhầm `EXPOSE` với `-p` hoặc `-P`.
- [ ] Mapping đã được xác nhận bằng `docker port` hoặc `docker inspect`.
- [ ] Đã thử kết nối từ đúng vị trí client thực tế.
- [ ] Dịch vụ nhạy cảm có authentication, TLS và giới hạn nguồn truy cập.
- [ ] Với Compose, đã kiểm tra cấu hình render cuối cùng.
- [ ] Với host network hoặc Swarm, đã xác minh đúng mô hình publish.

## 15. Kết luận

Port publishing tạo đường chuyển tiếp từ host IP/port đến container IP/port và phải chỉ rõ protocol khi dùng UDP. Cú pháp `-p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]` cho phép chọn cổng và phạm vi interface. Bỏ host IP thường làm cổng được công bố trên mọi địa chỉ IPv4 của host; bind vào `127.0.0.1` giới hạn truy cập ở loopback, còn bind vào IP interface cụ thể giới hạn endpoint theo địa chỉ đó.

Để dịch vụ hoạt động, ứng dụng phải lắng nghe đúng container port và interface bên trong container. `EXPOSE` chỉ mô tả metadata; `-p` thực hiện publish, còn `-P` cấp host port tự động cho các cổng được expose. Hãy kiểm tra mapping, firewall, routing và khả năng truy cập từ client thực tế, sau đó chọn bind address theo nguyên tắc chỉ mở đúng phạm vi mạng mà dịch vụ cần.

