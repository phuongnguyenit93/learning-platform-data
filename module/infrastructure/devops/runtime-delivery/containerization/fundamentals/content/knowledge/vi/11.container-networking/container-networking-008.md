# Mạng container, DNS và công bố dịch vụ

## Phân biệt cổng ứng dụng, cổng container và cổng công bố trên host

Khi chạy ứng dụng trong container, một dịch vụ có thể được nhắc tới bằng nhiều con số port khác nhau. **Cổng ứng dụng** là cổng mà tiến trình bên trong container thực sự mở để nhận kết nối. **Cổng container** là cổng đích trong network namespace của container mà cấu hình mạng Docker chuyển tiếp tới; nó thường trùng với cổng ứng dụng. **Cổng công bố trên host** là cổng mà Docker mở hoặc ánh xạ trên địa chỉ của máy chủ để client bên ngoài truy cập dịch vụ.

Ba khái niệm này có liên quan nhưng không bắt buộc dùng cùng một số. Ví dụ, ứng dụng lắng nghe cổng `8080` trong container; Docker publish cổng `18080` trên host tới cổng `8080` của container. Client bên ngoài kết nối `host.example:18080`, còn ứng dụng vẫn nhận kết nối trên cổng `8080` của chính nó.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Phân biệt đúng các loại port giúp cấu hình Dockerfile, `docker run`, Compose và firewall chính xác, đồng thời tránh lỗi ứng dụng chạy nhưng không thể truy cập từ host hoặc mạng bên ngoài.

### 1. Ba loại port trong một luồng kết nối

Giả sử ứng dụng HTTP bên trong container mở TCP port `8080`. Container tham gia bridge network và có địa chỉ IP `172.22.0.10`. Docker publish host port `18080` tới container port `8080`:

```bash
docker run -d \
  --name orders-api \
  -p 18080:8080 \
  my-company/orders-api:1.0
```

Khi client gọi `http://host-address:18080`, Docker chuyển tiếp kết nối tới `172.22.0.10:8080`. Tiến trình ứng dụng không cần đổi sang port `18080`; nó vẫn listen trên `8080` trong network namespace của container.

| Khái niệm | Ví dụ | Nằm ở đâu? | Ai sử dụng? |
|---|---|---|---|
| Cổng ứng dụng | TCP `8080` | Socket của tiến trình trong container | Ứng dụng và các client có đường mạng tới container |
| Cổng container | TCP `8080` | Địa chỉ IP/interface trong network namespace của container | Docker port mapping và các container cùng network |
| Cổng publish trên host | TCP `18080` | Địa chỉ IP của host và port được publish | Client truy cập qua host, load balancer hoặc firewall |

Trong ví dụ đơn giản, cổng ứng dụng và cổng container thường giống nhau. Cổng host có thể khác. Nếu ứng dụng listen `3000`, container target `3000`, còn host publish `8088`, client truy cập host port `8088` và Docker chuyển tiếp tới container port `3000`.

```mermaid
flowchart LR
    U[Client\nHost-IP:18080] --> P[Host published port\nTCP 18080]
    P --> N[Docker forwarding / NAT]
    N --> C[Container IP\n172.22.0.10:8080]
    C --> A[Application socket\nTCP 8080]
```

### 2. Cổng ứng dụng: nơi tiến trình thực sự lắng nghe

Cổng ứng dụng là port mà server socket của ứng dụng bind và listen. Giá trị này đến từ cấu hình ứng dụng, tham số command line, biến môi trường hoặc mặc định của framework.

Ví dụ một ứng dụng Node.js:

```javascript
const http = require("node:http");

const port = Number(process.env.PORT || 3000);
const host = process.env.HOST || "0.0.0.0";

const server = http.createServer((req, res) => {
  res.writeHead(200, { "content-type": "text/plain" });
  res.end("orders api is ready\n");
});

server.listen(port, host, () => {
  console.log(`Listening on ${host}:${port}`);
});
```

Trong ví dụ này, ứng dụng mở port `3000` nếu không có biến `PORT`. Có thể thay đổi cổng ứng dụng bằng cấu hình runtime:

```bash
docker run -d \
  --name orders-api \
  -e PORT=3000 \
  my-company/orders-api:1.0
```

Docker không tự thay đổi port mà ứng dụng mở chỉ vì Dockerfile có `EXPOSE` hoặc lệnh `docker run` có `-p`. Nếu ứng dụng được cấu hình nghe `3000`, mapping cần chuyển tới container port `3000`. Publish host port `8088:80` trong khi ứng dụng chỉ nghe `3000` sẽ không làm ứng dụng tự chuyển sang port `80`.

#### 2.1. Địa chỉ bind cũng quan trọng như port

Ngoài port, ứng dụng còn bind vào một địa chỉ IP cụ thể. Đây là điểm thường gây nhầm lẫn khi đưa ứng dụng vào container.

| Địa chỉ bind trong container | Ý nghĩa điển hình |
|---|---|
| `127.0.0.1` hoặc `localhost` | Chỉ nhận kết nối đi tới loopback bên trong network namespace đó |
| `0.0.0.0` | Nhận kết nối IPv4 trên mọi interface của container |
| Một IP cụ thể của container | Chỉ nhận trên interface/IP đó; cần IP tồn tại và ổn định theo cấu hình |
| `::` | Bind wildcard IPv6; hành vi nhận IPv4-mapped connection phụ thuộc socket option và hệ điều hành |

Nếu ứng dụng chỉ listen trên `127.0.0.1:8080` bên trong container, Docker port mapping tới `container-IP:8080` thường không thể kết nối tới socket đó. Hãy cấu hình server listen trên `0.0.0.0` hoặc địa chỉ interface container phù hợp. Bind `0.0.0.0` trong container không tự động công bố dịch vụ ra Internet; phạm vi bên ngoài vẫn phụ thuộc network và port publishing.

Ví dụ với Spring Boot:

```properties
server.port=${SERVER_PORT:8080}
server.address=0.0.0.0
```

Với ASP.NET Core có thể cấu hình `ASPNETCORE_URLS=http://+:8080`; với Go, Node.js hoặc Python, cần chọn host bind tương ứng trong code/config. Cách cấu hình cụ thể tùy framework.

### 3. Cổng container: cổng đích trong network namespace

Container có network namespace riêng. Trong namespace đó, tiến trình mở socket trên địa chỉ IP và port của container, ví dụ `172.22.0.10:8080`. Khi Docker publish một port, phần port phía container trong mapping phải khớp với port mà ứng dụng thực sự nhận kết nối.

Thuật ngữ “container port” thường được dùng trong Docker CLI, Docker Compose và giao diện quản trị để chỉ cổng đích của container. Nó không tạo ra một lớp port riêng độc lập với port ứng dụng và cũng không phải cổng vật lý trên host. Nếu ứng dụng listen TCP `8080`, thì `8080` là port của socket ứng dụng và cũng là container target port mà Docker cần chuyển tiếp tới.

Các container trên cùng user-defined bridge có thể truy cập nhau trực tiếp qua IP hoặc DNS name mà không cần publish port ra host:

```bash
docker network create app-net

docker run -d \
  --name api \
  --network app-net \
  my-company/api:1.0

docker run --rm \
  --network app-net \
  curlimages/curl:latest \
  http://api:8080/health
```

Trong ví dụ, client container kết nối tới `api:8080`. Không cần thêm `-p` chỉ để các container cùng network giao tiếp. Docker DNS phân giải tên `api` thành địa chỉ IP trên user-defined network; server vẫn phải listen đúng port và firewall/policy phải cho phép traffic.

### 4. Cổng publish trên host: điểm vào từ bên ngoài

Host published port là port mà Docker ánh xạ trên một địa chỉ IP của host tới port bên trong container. Cú pháp phổ biến:

```text
-p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]
```

Ví dụ:

```bash
# Host 8080 -> container 8080, TCP mặc định
docker run -d -p 8080:8080 my-api:1.0

# Host 18080 -> container 8080
docker run -d -p 18080:8080 my-api:1.0

# Chỉ bind host loopback
docker run -d -p 127.0.0.1:18080:8080 my-api:1.0

# Chỉ rõ UDP
docker run -d -p 5353:5353/udp my-dns:1.0
```

Trong `18080:8080`, số bên trái là host port; số bên phải là container port. Thứ tự này rất quan trọng. Viết nhầm `8080:18080` sẽ khiến Docker chuyển tiếp tới container port `18080`, dù ứng dụng có thể đang listen ở `8080`.

Nếu không chỉ định `HOST_IP`, Docker thường publish trên các địa chỉ host phù hợp (thường là wildcard IPv4 và có thể cả IPv6 tùy cấu hình). Điều đó có thể làm dịch vụ truy cập được từ mạng bên ngoài nếu firewall và routing cho phép. Khi chỉ cần truy cập từ chính host, bind vào `127.0.0.1` để giới hạn phạm vi.

### 5. Port publishing là chuyển tiếp mạng, không phải đổi port ứng dụng

Với bridge network, Docker thiết lập cơ chế forwarding/NAT hoặc proxy để chuyển traffic từ host endpoint tới IP và port container. Với IPv4, quy tắc thường liên quan DNAT; chiều phản hồi được conntrack xử lý để kết nối nhìn từ client vẫn thuộc host endpoint đã gọi.

Luồng kết nối ví dụ:

1. Client mở kết nối tới `192.0.2.10:18080` (host IP và published port).
2. Host nhận gói tin và Docker networking áp dụng quy tắc chuyển tiếp.
3. Destination được chuyển tới `172.22.0.10:8080` (container IP và target port).
4. Socket ứng dụng đang listen trên container port `8080` nhận kết nối.
5. Gói phản hồi quay về qua conntrack và đường mạng của host.

Docker không cần thay đổi cấu hình `server.port` của ứng dụng trong luồng này. Nếu muốn ứng dụng đổi từ `8080` sang `9090`, cần thay đổi cấu hình ứng dụng và cập nhật container target port trong mapping tương ứng.

### 6. `EXPOSE` không giống `-p`

Chỉ thị `EXPOSE` trong Dockerfile mô tả port mà ứng dụng dự kiến lắng nghe. Nó được lưu như metadata image và có thể giúp người đọc hiểu cách sử dụng image. `EXPOSE` không tự mở cổng trên host và không tạo port forwarding.

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar

# Metadata cho biết ứng dụng dùng TCP 8080
EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Để truy cập từ host, vẫn cần publish:

```bash
docker run -d \
  --name java-api \
  -p 18080:8080 \
  java-api:1.0
```

`EXPOSE 8080` không bảo đảm ứng dụng thật sự listen trên `8080`. Nếu code lại bind `9090`, metadata và hành vi thực tế không khớp; cần sửa Dockerfile hoặc cấu hình ứng dụng cho thống nhất.

Có thể xem metadata port của image:

```bash
docker image inspect \
  --format '{{json .Config.ExposedPorts}}' \
  java-api:1.0
```

### 7. `-p`, `-P` và port mapping ngẫu nhiên

`-p` hoặc `--publish` khai báo mapping cụ thể. `-P` hoặc `--publish-all` yêu cầu Docker publish các port được khai báo bằng `EXPOSE` lên các host port được cấp tự động.

```bash
# Publish host 18080 -> container 8080
docker run -d -p 18080:8080 java-api:1.0

# Publish các EXPOSE port bằng host port động
docker run -d -P java-api:1.0
```

Khi dùng `-P`, host port thường được cấp từ dải ephemeral port do Docker/host quản lý. Không giả định nó luôn là một số cố định. Xem mapping thực tế:

```bash
docker port java-api
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

`-P` chỉ dựa trên metadata `EXPOSE`; nếu Dockerfile không khai báo port, không có port nào để tự động publish. Nếu cần endpoint ổn định cho client hoặc load balancer, thường nên dùng `-p` với host port đã hoạch định hoặc một reverse proxy/load balancer có cấu hình rõ ràng.

### 8. TCP và UDP là hai mapping riêng

Port luôn gắn với transport protocol. TCP port `8080` và UDP port `8080` là hai endpoint khác nhau. Docker mặc định dùng TCP khi không ghi protocol trong `-p`.

Ví dụ ứng dụng cần cả TCP và UDP port `9000`:

```bash
docker run -d \
  --name media-service \
  -p 9000:9000/tcp \
  -p 9000:9000/udp \
  media-service:1.0
```

Một host port/protocol/address mapping không thể được hai container cùng chiếm trên cùng địa chỉ host và protocol nếu chúng xung đột. Nhưng TCP `9000` và UDP `9000` có thể cùng tồn tại vì là hai protocol khác nhau. Tương tự, cùng một port có thể được bind trên hai host IP khác nhau nếu hệ điều hành và Docker mapping hỗ trợ.

Một số ứng dụng dùng nhiều port hoặc dải port (ví dụ control và data channel). Cần publish đúng protocol và toàn bộ dải cần thiết, đồng thời kiểm soát firewall. Không mở toàn bộ port tùy tiện vì điều đó mở rộng bề mặt truy cập.

### 9. Host port không nhất thiết bằng container port

Một lý do phổ biến để dùng hai số khác nhau là tránh xung đột port trên host hoặc giữ cổng ứng dụng nhất quán bên trong image.

| Ứng dụng listen | Container target | Host published | Client truy cập |
|---:|---:|---:|---|
| `8080` | `8080` | `8080` | `host:8080` |
| `8080` | `8080` | `18080` | `host:18080` |
| `3000` | `3000` | `8088` | `host:8088` |
| `5432` | `5432` | Không publish | Container cùng network truy cập `db:5432` |
| `9090` | `9090` | `127.0.0.1:19090` | Chỉ host local truy cập `127.0.0.1:19090` |

Trong môi trường nhiều container trên cùng host, mỗi container có network namespace riêng nên có thể cùng listen port `8080`. Host published port lại thuộc phạm vi địa chỉ host; hai container không thể cùng chiếm một mapping `0.0.0.0:8080/tcp` trên cùng host theo cách thông thường. Hãy chọn host port khác nhau hoặc đặt reverse proxy phía trước để định tuyến theo hostname/path.

### 10. Cấu hình port trong Docker Compose

Compose có hai trường dễ bị nhầm:

- `expose`: khai báo port container dùng cho giao tiếp nội bộ và metadata; không publish port lên host.
- `ports`: tạo port mapping từ host tới container.

Ví dụ:

```yaml
services:
  api:
    image: my-company/api:1.0
    expose:
      - "8080"

  web:
    image: my-company/web:1.0
    ports:
      - "18080:8080"
```

Trong ví dụ, service `api` khai báo `expose` để mô tả cổng nội bộ nhưng không tạo host published port. Service `web` publish host port `18080` tới container port `8080`.

Compose short syntax có thể chứa host IP, host port, container port và protocol:

```yaml
services:
  api:
    image: my-company/api:1.0
    ports:
      - "127.0.0.1:18080:8080/tcp"
      - "5353:5353/udp"
```

Nên đặt giá trị dạng chuỗi trong YAML để tránh parser hiểu các dấu `:` theo kiểu dữ liệu khác. Có thể dùng long syntax để rõ từng trường:

```yaml
services:
  api:
    image: my-company/api:1.0
    ports:
      - target: 8080
        published: "18080"
        host_ip: 127.0.0.1
        protocol: tcp
        app_protocol: http
```

`target` là container port; `published` là host port; `host_ip` giới hạn địa chỉ host bind; `protocol` xác định TCP/UDP. `app_protocol` là metadata tùy phiên bản Compose và không thay đổi port mà ứng dụng listen.

### 11. Reverse proxy và load balancer

Trong triển khai nhiều dịch vụ, không nhất thiết publish mọi container port trực tiếp lên host. Có thể chỉ publish cổng HTTP/HTTPS của reverse proxy hoặc load balancer, còn các backend giao tiếp nội bộ trên user-defined bridge.

```mermaid
flowchart TD
    U[Browser / Client\nHost:443] --> RP[Reverse proxy container\ncontainer:443]
    RP --> A[API container\napi:8080]
    RP --> W[Web container\nweb:3000]
    A --> DB[Database container\ndb:5432]
```

Ví dụ Compose:

```yaml
services:
  proxy:
    image: nginx:alpine
    ports:
      - "443:443"
    networks:
      - frontend
      - backend

  api:
    image: my-company/api:1.0
    expose:
      - "8080"
    networks:
      - backend

  db:
    image: postgres:16
    expose:
      - "5432"
    networks:
      - backend

networks:
  frontend: {}
  backend: {}
```

Client bên ngoài chỉ truy cập host port `443`. Reverse proxy chuyển request tới `api:8080` hoặc backend tương ứng. Database không cần publish port nếu chỉ API trong cùng backend network cần truy cập. Điều này giảm số cổng host mở và giúp kiểm soát điểm vào tập trung.

### 12. Bind host IP và phạm vi truy cập

Published port có thể bind trên một host IP cụ thể:

```bash
# Chỉ truy cập từ chính host
docker run -d -p 127.0.0.1:8080:80 nginx:alpine

# Bind vào một địa chỉ LAN cụ thể
docker run -d -p 192.0.2.10:8080:80 nginx:alpine

# Không chỉ định host IP: thường bind wildcard theo mặc định
docker run -d -p 8080:80 nginx:alpine
```

Bind `127.0.0.1` phù hợp cho dịch vụ chỉ được reverse proxy chạy trên host truy cập. Bind địa chỉ LAN cụ thể giúp giới hạn interface, nhưng vẫn cần firewall và routing đúng. Không chỉ dựa vào việc “port đã publish” để kết luận dịch vụ công khai hay riêng tư; phải xem địa chỉ bind, host firewall, cloud security group và đường mạng.

Với IPv6, Docker có thể publish trên địa chỉ IPv6 hoặc wildcard IPv6 tùy cấu hình daemon và network. Hãy kiểm tra mapping thực tế bằng `docker port`, `ss -lntup`, firewall IPv6 và thử từ đúng network nguồn.

### 13. Host network mode là trường hợp khác

Khi dùng `--network host` trên Linux, container chia sẻ network namespace của host thay vì có bridge network riêng theo mô hình thông thường. Ứng dụng bind port trực tiếp trong network namespace của host; do đó `-p`/`--publish` không có ý nghĩa như bridge mapping và Docker cảnh báo hoặc bỏ qua port publishing tùy phiên bản.

```bash
docker run --network host my-api:1.0
```

Nếu ứng dụng listen trên `8080`, nó chiếm host port `8080` trực tiếp. Không có bước chuyển tiếp từ một host port khác tới container port như `18080:8080`. Điều này cũng có nghĩa port collision với tiến trình khác trên host xảy ra trực tiếp.

Host networking thay đổi ranh giới cô lập mạng và khả năng truy cập; chỉ dùng khi có lý do cụ thể. Trên Docker Desktop, hành vi host networking phụ thuộc phiên bản và nền tảng, không nhất thiết giống Linux Engine thuần.

### 14. Đọc port mapping và xác minh cấu hình

Các lệnh thường dùng:

```bash
# Xem port mapping của một container
docker port orders-api

# Xem cột PORTS trong danh sách container
docker ps --format 'table {{.Names}}\t{{.Ports}}'

# Xem port metadata của image
docker image inspect --format '{{json .Config.ExposedPorts}}' my-api:1.0

# Xem cấu hình port binding của container
docker inspect --format '{{json .HostConfig.PortBindings}}' orders-api

# Xem địa chỉ và port container trong network settings
docker inspect --format '{{json .NetworkSettings.Ports}}' orders-api
```

Trên Linux host, có thể dùng `ss` để xem socket đang listen:

```bash
sudo ss -lntup
```

Tuy nhiên, không phải mọi cơ chế Docker port publishing đều tạo socket listener dễ thấy trong `ss`; một số đường đi được thực hiện bằng firewall/NAT. Vì vậy, kết hợp `docker port`, `docker inspect`, firewall rules và kiểm tra kết nối thực tế.

Trong container, kiểm tra socket của ứng dụng:

```bash
docker exec orders-api sh -c 'ss -lntp || netstat -lntp'
```

Image tối giản có thể không chứa `ss` hoặc `netstat`. Khi đó, dùng công cụ chẩn đoán tạm thời hoặc endpoint health của ứng dụng.

### 15. Chẩn đoán khi published port không truy cập được

Nếu client không truy cập được dịch vụ, kiểm tra theo thứ tự:

1. **Ứng dụng có chạy không?** Xem process, log và trạng thái container.
2. **Ứng dụng listen port nào?** Xác nhận `server.port`, biến `PORT` hoặc cấu hình tương ứng.
3. **Ứng dụng bind địa chỉ nào?** Nếu chỉ bind `127.0.0.1` trong container, port mapping tới container IP có thể không hoạt động.
4. **Container target port có đúng không?** Kiểm tra phần bên phải trong `-p HOST:CONTAINER`.
5. **Host mapping có tồn tại không?** Dùng `docker port` và `docker inspect`.
6. **Host IP bind có đúng không?** Kiểm tra mapping có chỉ bind loopback hoặc một interface khác.
7. **Firewall/routing có cho phép không?** Kiểm tra host firewall, cloud security group, router và NAT.
8. **Protocol có đúng không?** TCP mapping không tự phục vụ UDP và ngược lại.
9. **Có xung đột host port không?** Kiểm tra container khác hoặc tiến trình host đã chiếm port.

Một số lệnh hỗ trợ:

```bash
docker ps -a
docker logs --tail 100 orders-api
docker port orders-api
docker inspect orders-api
docker exec orders-api ip addr
docker exec orders-api ip route
sudo ss -lntup
```

Thử kết nối từ nhiều vị trí để khoanh vùng:

```bash
# Từ chính host
curl -v http://127.0.0.1:18080/health

# Từ container cùng network (dùng tên service và container port)
docker run --rm --network app-net curlimages/curl:latest \
  -v http://orders-api:8080/health

# Từ máy client khác: dùng host IP và host published port
curl -v http://192.0.2.10:18080/health
```

Nếu kết nối nội bộ tới `orders-api:8080` thành công nhưng truy cập `host:18080` thất bại, vấn đề thường nằm ở port publishing, host bind, firewall hoặc đường mạng bên ngoài. Nếu cả kết nối nội bộ cũng thất bại, kiểm tra ứng dụng, container port, network membership và DNS trước.

### 16. Các lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể có | Hướng xử lý |
|---|---|---|
| Container running nhưng host không truy cập được | Chưa publish port hoặc publish sai host port | Kiểm tra `docker port`, `ports` và `-p` |
| Kết nối tới host port bị refused | Ứng dụng không listen hoặc container target port sai | Xác minh socket trong container và phần container port của mapping |
| Publish `18080:8080` nhưng app listen `3000` | Container port không khớp port ứng dụng | Sửa mapping thành `18080:3000` hoặc cấu hình app listen `8080` |
| App chỉ nghe `127.0.0.1` | Socket chỉ nhận loopback trong container | Bind `0.0.0.0` hoặc interface phù hợp |
| `EXPOSE` có nhưng host không truy cập được | EXPOSE chỉ là metadata | Dùng `-p`/Compose `ports` để publish |
| Hai container không thể dùng cùng host port | Xung đột host IP/port/protocol | Chọn host port khác hoặc dùng reverse proxy |
| `-P` trả về port khác dự kiến | Docker tự cấp host port động cho EXPOSE | Dùng `docker port` để xem port thực tế |
| TCP chạy nhưng UDP thất bại | Chỉ publish TCP | Khai báo `/udp` riêng và kiểm tra ứng dụng UDP |
| Chỉ host truy cập được | Port bind vào loopback hoặc firewall chặn từ ngoài | Kiểm tra host IP binding và firewall |
| Host network mode không dùng được `-p` | Container chia sẻ network namespace host | Cấu hình ứng dụng bind trực tiếp host port; bỏ kỳ vọng NAT mapping |

### 17. Nguyên tắc công bố port an toàn

- Xác định chính xác port và protocol mà ứng dụng thực sự listen.
- Cấu hình ứng dụng bind vào interface có thể nhận traffic từ đường mạng dự kiến.
- Dùng container target port khớp với port ứng dụng.
- Chỉ publish host port khi client ngoài container network cần truy cập.
- Bind vào `127.0.0.1` nếu dịch vụ chỉ dành cho host hoặc reverse proxy local.
- Không xem `EXPOSE` hoặc Compose `expose` là thao tác mở cổng host.
- Tránh publish database, cache hoặc admin port ra mọi interface nếu không cần.
- Kiểm soát TCP/UDP riêng và tránh xung đột host port.
- Kết hợp firewall, security group, reverse proxy và authentication để giới hạn truy cập.
- Xác minh mapping thực tế bằng `docker port`, `docker inspect` và thử kết nối từ đúng vị trí.

Cổng ứng dụng là nơi tiến trình thực sự lắng nghe; cổng container là đích trong network namespace mà Docker chuyển tiếp tới; cổng publish là điểm vào trên host dành cho client bên ngoài. Khi ba giá trị được cấu hình có chủ đích, người vận hành có thể giữ port nội bộ ổn định, chọn host port phù hợp, giới hạn địa chỉ bind và chẩn đoán rõ lỗi giữa ứng dụng, Docker network và firewall.
