# Ứng dụng chạy nhưng không truy cập được do bind address hoặc publish port

Một container có thể ở trạng thái `running` nhưng người dùng vẫn không truy cập được ứng dụng. Hai nguyên nhân phổ biến là ứng dụng chỉ lắng nghe trên loopback bên trong container hoặc Docker chưa publish đúng cổng ra host. Ngoài ra, mapping sai cổng, xung đột host port, firewall, network mode và khác biệt IPv4/IPv6 cũng có thể làm kết nối thất bại.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container chạy tiến trình trong network namespace riêng, cách Docker kết nối network và cách quản lý vòng đời ứng dụng. Bài học này cung cấp quy trình chẩn đoán từ listener trong container tới cổng host và client bên ngoài, giúp xác định chính xác điểm kết nối bị đứt.

## 1. Phân biệt bind address và publish port

Hai cấu hình giải quyết hai vấn đề khác nhau:

- **Bind address** là địa chỉ IP mà tiến trình ứng dụng lắng nghe bên trong network namespace của container.
- **Publish port** là ánh xạ một cổng trên host tới cổng của container thông qua Docker Engine.

Ví dụ ứng dụng lắng nghe tại `0.0.0.0:8080` bên trong container. Docker publish host port 18080 tới container port 8080:

~~~bash
docker run -d --name web -p 18080:8080 example/web:1.0
~~~

Client truy cập:

~~~text
http://<host-address>:18080
~~~

Đường đi kết nối:

~~~mermaid
flowchart LR
    A[Client] --> B[Host IP:18080]
    B --> C[Docker port mapping]
    C --> D[Container IP:8080]
    D --> E[Application listener]
~~~

Nếu ứng dụng chỉ bind vào `127.0.0.1:8080` bên trong container, kết nối được chuyển tới địa chỉ IP của interface container có thể không tới listener đó. Publish port không tự thay đổi bind address của ứng dụng.

## 2. Hiểu các địa chỉ bind phổ biến

| Bind address | Ý nghĩa trong container |
|---|---|
| `127.0.0.1` | Chỉ lắng nghe trên loopback IPv4 của chính container |
| `localhost` | Thường phân giải về loopback của container; có thể là IPv4 hoặc IPv6 tùy hệ thống |
| `0.0.0.0` | Lắng nghe trên tất cả interface IPv4 của container |
| `::1` | Chỉ lắng nghe trên loopback IPv6 của container |
| `::` hoặc `[::]` | Lắng nghe trên các interface IPv6; khả năng nhận IPv4-mapped connection phụ thuộc cấu hình hệ điều hành |
| Container IP cụ thể | Chỉ lắng nghe trên interface/address đó; IP có thể thay đổi khi container được tạo lại |

Với ứng dụng web trong container bridge network, cấu hình thường cần bind vào `0.0.0.0` để nhận kết nối tới địa chỉ container từ network khác.

Không nhầm `0.0.0.0` trong container với `0.0.0.0` trên host. Nếu Docker publish port không chỉ định host IP, cổng host thường được bind trên các địa chỉ host phù hợp theo cấu hình Engine. Nếu chỉ muốn truy cập từ chính host, có thể bind host port vào `127.0.0.1`.

## 3. Ví dụ lỗi ứng dụng chỉ bind localhost

Giả sử ứng dụng Node.js:

~~~javascript
const http = require("http");

const server = http.createServer((req, res) => {
  res.end("service is running");
});

server.listen(8080, "127.0.0.1");
~~~

Docker container được chạy:

~~~bash
docker run -d --name node-api -p 8080:8080 node-api:1.0
~~~

Container có thể ở trạng thái running và lệnh sau chạy thành công bên trong container:

~~~bash
docker exec node-api node -e "fetch('http://127.0.0.1:8080').then(r => console.log(r.status)).catch(console.error)"
~~~

Nhưng truy cập từ host vào `http://localhost:8080` có thể thất bại vì ứng dụng chỉ lắng nghe trên loopback của container. Sửa ứng dụng để bind tất cả IPv4 interface:

~~~javascript
server.listen(8080, "0.0.0.0");
~~~

Sau đó build lại image và recreate container. Nếu ứng dụng hỗ trợ cấu hình qua biến môi trường, có thể dùng biến như `HOST=0.0.0.0` hoặc `BIND_ADDRESS=0.0.0.0`, tùy framework.

Ví dụ với một số framework:

| Framework/lệnh | Bind address thường cần trong container |
|---|---|
| Node.js `server.listen(port, host)` | `0.0.0.0` |
| Flask `flask run` | `--host=0.0.0.0` |
| Uvicorn | `--host 0.0.0.0` |
| Spring Boot | `server.address=0.0.0.0` hoặc để mặc định bind phù hợp |
| .NET Kestrel | `ASPNETCORE_URLS=http://0.0.0.0:8080` |

Kiểm tra tài liệu framework và cấu hình thực tế. Không phải ứng dụng nào cũng dùng cùng tên biến hoặc mặc định bind address.

## 4. Publish port là gì?

Container có network namespace riêng. Một tiến trình lắng nghe cổng 8080 trong container không tự động khiến host nhận kết nối tại cổng 8080.

Docker publish port tạo đường chuyển tiếp từ host tới cổng container:

~~~bash
docker run -d --name api -p 8080:8080 example/api:1.0
~~~

Cú pháp tổng quát:

~~~text
-p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]
~~~

Ví dụ:

| Cấu hình | Ý nghĩa |
|---|---|
| `-p 8080:8080` | Publish host port 8080 tới container port 8080 |
| `-p 18080:8080` | Host 18080 chuyển tới container 8080 |
| `-p 127.0.0.1:8080:8080` | Chỉ bind host port trên loopback IPv4 |
| `-p 192.0.2.10:8080:8080` | Bind host port trên địa chỉ host cụ thể nếu địa chỉ đó tồn tại |
| `-p 8080:80/tcp` | Publish TCP port |
| `-p 5353:53/udp` | Publish UDP port |

Thứ tự là host port trước, container port sau. Đây là nguyên nhân nhầm lẫn thường gặp khi ứng dụng lắng nghe 8080 nhưng lệnh lại publish `-p 8080:80`.

## 5. EXPOSE không giống publish port

Dockerfile có thể khai báo:

~~~dockerfile
EXPOSE 8080
~~~

`EXPOSE` ghi metadata rằng image dự kiến sử dụng cổng 8080. Chỉ thị này không tự mở cổng trên host và không tạo port mapping.

Muốn truy cập qua host, cần publish khi tạo container:

~~~bash
docker run -d --name api -p 8080:8080 example/api:1.0
~~~

Hoặc publish tất cả cổng được khai báo EXPOSE bằng:

~~~bash
docker run -d -P example/api:1.0
~~~

`-P` chọn các host port khả dụng và ánh xạ tới những cổng được image khai báo bằng EXPOSE. Xem cổng được cấp:

~~~bash
docker port <container>
~~~

EXPOSE hữu ích cho tài liệu và một số công cụ, nhưng không thay thế cấu hình publish port.

## 6. Kiểm tra ứng dụng có thực sự lắng nghe không

Bước đầu tiên là kiểm tra listener bên trong container. Nếu image có `ss`:

~~~bash
docker exec api ss -lntp
~~~

Nếu image có `netstat`:

~~~bash
docker exec api netstat -lntp
~~~

Tìm cổng ứng dụng, ví dụ 8080. Kết quả:

~~~text
LISTEN 0 4096 0.0.0.0:8080 0.0.0.0:*
~~~

cho thấy listener IPv4 trên mọi interface. Trong khi:

~~~text
LISTEN 0 4096 127.0.0.1:8080 0.0.0.0:*
~~~

cho thấy ứng dụng chỉ bind loopback IPv4.

Image tối giản có thể không chứa `ss`, `netstat` hoặc shell. Khi đó:

- Xem log khởi động để tìm port/address mà ứng dụng báo.
- Dùng endpoint health hoặc công cụ chẩn đoán trong container riêng.
- Có thể dùng `docker debug` nếu môi trường đã cài và hỗ trợ công cụ đó.
- Không cài thêm package vào container production chỉ để chẩn đoán tạm thời.

Kiểm tra tiến trình và command:

~~~bash
docker top api
docker inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' api
~~~

Ứng dụng có thể chạy nhưng listener chưa khởi tạo, bị bind nhầm cổng hoặc chỉ mở sau khi khởi tạo dependency. Trạng thái `running` không chứng minh port đã sẵn sàng.

## 7. Kiểm tra từ bên trong container

Nếu có curl:

~~~bash
docker exec api curl -v http://127.0.0.1:8080/health
~~~

Đối với kiểm tra loopback, dùng `127.0.0.1` hoặc `localhost`. `0.0.0.0` là địa chỉ wildcard để bind; không nên dùng nó làm địa chỉ đích của client. Muốn kiểm tra khả năng nhận traffic qua interface container, thử từ container khác cùng network tới container IP hoặc service name.

Kiểm tra địa chỉ container:

~~~bash
docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' api
~~~

Từ một container khác cùng network, thử truy cập container IP và service name:

~~~bash
curl -v http://<container-ip>:8080/health
curl -v http://api:8080/health
~~~

Nếu loopback thành công nhưng container khác không truy cập được, nghi ngờ bind address chỉ là localhost, network không chung hoặc policy network đang chặn.

## 8. Kiểm tra port mapping Docker

Xem port mapping:

~~~bash
docker port api
~~~

Hoặc:

~~~bash
docker inspect --format '{{json .NetworkSettings.Ports}}' api
~~~

Kiểm tra cấu hình tạo container:

~~~bash
docker inspect --format '{{json .HostConfig.PortBindings}}' api
~~~

Ví dụ mapping mong đợi:

~~~text
8080/tcp -> 0.0.0.0:18080
~~~

Điều này cho biết host port 18080 được publish tới container port 8080. Nếu output rỗng hoặc không có mapping cho cổng cần thiết, container chưa được publish cổng đó.

Kiểm tra container đang dùng đúng image và cấu hình:

~~~bash
docker inspect --format '{{.Config.Image}} {{.State.Status}}' api
~~~

Nếu vừa thêm `-p` vào lệnh triển khai nhưng container cũ vẫn tồn tại, hãy kiểm tra container mới đã được tạo hay chưa. Port mapping là cấu hình lúc tạo container; không thể thêm mapping cho container đang chạy bằng `docker update`.

## 9. Kiểm tra host port có đang được lắng nghe

Trên Linux host:

~~~bash
sudo ss -lntp
~~~

Lọc cổng cụ thể:

~~~bash
sudo ss -lntp 'sport = :18080'
~~~

Không phải mọi cấu hình Docker đều hiển thị listener theo cách giống nhau trong `ss`. Docker có thể dùng NAT rules trong kernel mà không cần một tiến trình userland proxy lắng nghe trên mọi mapping. Vì vậy, kết quả `ss` cần được đối chiếu với:

~~~bash
docker port api
docker inspect --format '{{json .HostConfig.PortBindings}}' api
~~~

Kiểm tra cổng host có bị tiến trình khác chiếm trước khi publish:

~~~bash
sudo ss -lntp 'sport = :8080'
~~~

Nếu cổng đã được sử dụng, Docker có thể báo lỗi bind address/port already allocated khi tạo container. Chọn host port khác hoặc giải phóng cổng sau khi xác định tiến trình sở hữu.

## 10. Bind host IP để giới hạn phạm vi truy cập

Không chỉ định host IP:

~~~bash
docker run -d --name api -p 8080:8080 example/api:1.0
~~~

Thông thường Docker publish cổng trên các địa chỉ host phù hợp, khiến dịch vụ có thể truy cập từ bên ngoài nếu firewall và routing cho phép.

Chỉ cho phép truy cập từ chính host:

~~~bash
docker run -d --name api -p 127.0.0.1:8080:8080 example/api:1.0
~~~

Trong cấu hình này, client từ máy khác không thể kết nối trực tiếp qua địa chỉ mạng của host vì mapping chỉ bind loopback.

Publish trên địa chỉ host cụ thể:

~~~bash
docker run -d --name api -p 192.0.2.10:8080:8080 example/api:1.0
~~~

Địa chỉ `192.0.2.10` là địa chỉ tài liệu minh họa; phải thay bằng địa chỉ thực sự được cấu hình trên host. Nếu host không sở hữu địa chỉ đó, Docker có thể từ chối bind.

Bind vào `127.0.0.1` là lựa chọn tốt khi chỉ reverse proxy trên cùng host cần truy cập backend. Chỉ publish ra interface bên ngoài khi có nhu cầu, firewall và kiểm soát truy cập phù hợp.

## 11. Cấu hình ports trong Docker Compose

Compose dùng thuộc tính `ports` để publish:

~~~yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "18080:8080"
~~~

Client truy cập host port 18080, còn ứng dụng bên trong container phải lắng nghe container port 8080.

Chỉ bind loopback của host:

~~~yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "127.0.0.1:18080:8080"
~~~

Compose long syntax làm rõ các thành phần:

~~~yaml
services:
  api:
    image: example/api:1.0
    ports:
      - target: 8080
        published: "18080"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Trong đó:

- `target`: cổng bên trong container.
- `published`: cổng trên host.
- `host_ip`: địa chỉ host dùng để bind.
- `protocol`: `tcp` hoặc `udp`.

Sau khi thay đổi `ports`, áp dụng cấu hình:

~~~bash
docker compose config
docker compose up -d api
docker compose ps
docker compose port api 8080
~~~

Compose thường phải recreate container để thay đổi port mapping. Kiểm tra output của `docker compose port` để biết host address/port được publish.

## 12. expose không publish cổng ra host

Compose có thuộc tính:

~~~yaml
services:
  api:
    image: example/api:1.0
    expose:
      - "8080"
~~~

`expose` ghi nhận cổng nội bộ mà service cung cấp cho các container trong network; nó không publish cổng ra host. Trên user-defined bridge network, các container cùng network thường có thể kết nối tới cổng listener mà không cần khai báo `expose`.

Nếu cần truy cập từ host, dùng `ports`. Nếu chỉ cần service khác trong cùng network gọi API, thường không cần publish port ra host.

## 13. Kết nối giữa các container không cần host publish port

Hai service cùng user-defined network có thể giao tiếp qua service name và container port:

~~~yaml
services:
  frontend:
    image: example/frontend:1.0
    depends_on:
      - api

  api:
    image: example/api:1.0
    expose:
      - "8080"
~~~

Frontend truy cập:

~~~text
http://api:8080
~~~

Không dùng `localhost:8080` từ frontend để gọi API, vì `localhost` trong frontend trỏ về chính container frontend.

Nếu hai container không cùng network, DNS service name có thể không phân giải và route không tồn tại. Kiểm tra:

~~~bash
docker network ls
docker inspect --format '{{json .NetworkSettings.Networks}}' frontend
docker inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

Đưa hai service vào network chung theo cấu hình Compose hoặc Docker network phù hợp. Không publish mọi service ra host chỉ để các container giao tiếp với nhau.

## 14. Kiểm tra IPv4 và IPv6

Một ứng dụng có thể chỉ bind IPv4 trong khi client hoặc Docker mapping đang dùng IPv6, hoặc ngược lại. Kiểm tra listener:

~~~bash
ss -lnt
~~~

Các dạng thường thấy:

- `0.0.0.0:8080`: listener IPv4 wildcard.
- `127.0.0.1:8080`: listener IPv4 loopback.
- `[::]:8080`: listener IPv6 wildcard.
- `[::1]:8080`: listener IPv6 loopback.

Hành vi socket IPv6 có thể chấp nhận IPv4-mapped connections hoặc chỉ IPv6 tùy `IPV6_V6ONLY`, hệ điều hành và ứng dụng. Đừng suy luận rằng `[::]` luôn tương đương `0.0.0.0`.

Thử riêng IPv4:

~~~bash
curl -4 -v http://127.0.0.1:18080/health
~~~

Thử IPv6 loopback:

~~~bash
curl -6 -g -v 'http://[::1]:18080/health'
~~~

Docker hỗ trợ publish IPv4/IPv6 tùy daemon, host kernel và network configuration. Xác minh địa chỉ bind, port mapping và đường đi client theo đúng IP family.

## 15. Phân biệt lỗi refused, timeout và lỗi HTTP

Thông báo từ client giúp khoanh vùng:

| Biểu hiện | Ý nghĩa có thể | Điểm kiểm tra đầu tiên |
|---|---|---|
| Connection refused | Không có listener tại địa chỉ/cổng đích hoặc mapping chuyển tới nơi không có listener | App bind/port, mapping và trạng thái container |
| Connection timed out | Gói tin bị drop hoặc không có đường tới host/container | Firewall, routing, security group, host IP |
| HTTP 404 | Đã tới HTTP server nhưng route không tồn tại | Path, virtual host, reverse proxy |
| HTTP 401/403 | Kết nối tới ứng dụng thành công nhưng bị xác thực/phân quyền từ chối | Credentials, auth policy |
| HTTP 502/504 từ proxy | Proxy không kết nối được upstream hoặc upstream quá chậm | Upstream address/port, network và health |
| Kết nối được từ host nhưng không từ máy khác | Host loopback binding, firewall hoặc security group | Host IP bind và network policy |

Dùng curl verbose:

~~~bash
curl -v --connect-timeout 3 http://127.0.0.1:18080/health
~~~

Ghi lại địa chỉ IP, port, protocol, thời điểm và lỗi cụ thể. “Không truy cập được” có thể là lỗi TCP, TLS, DNS hoặc HTTP; mỗi lớp cần cách xử lý khác nhau.

## 16. Kiểm tra firewall và chính sách mạng

Ngay cả khi Docker port mapping đúng, firewall trên host hoặc security group của cloud có thể chặn kết nối từ client bên ngoài.

Trên Linux host, xem trạng thái firewall theo công cụ đang dùng:

~~~bash
sudo ufw status
sudo firewall-cmd --list-all
sudo nft list ruleset
~~~

Không phải host nào cũng cài cả ba công cụ. Chỉ dùng lệnh phù hợp với hệ thống.

Kiểm tra:

- Host IP mà client đang truy cập có đúng interface không.
- Cổng host đã publish trên interface dự kiến chưa.
- Firewall có cho phép đúng TCP/UDP port từ đúng nguồn không.
- Cloud security group/network ACL có cho phép traffic không.
- Router/NAT phía trước có chuyển tiếp tới host không.
- Reverse proxy có trỏ tới đúng host port hoặc container service name không.

Docker quản lý một phần rule NAT/filter của mình. Không xóa hoặc sửa hàng loạt iptables/nftables chain do Docker tạo để “thử cho chạy”; thao tác đó có thể làm hỏng kết nối của các container khác. Thay đổi firewall theo quy trình quản trị host và chỉ mở đúng nguồn/cổng cần thiết.

## 17. Trường hợp Docker Desktop

Trên Docker Desktop cho Windows hoặc macOS, container thường chạy bên trong Linux VM/backend. Docker Desktop chuyển tiếp port đã publish từ host OS vào môi trường container.

Một số điểm cần nhớ:

- Phải publish port bằng `-p` hoặc Compose `ports:` để truy cập từ host.
- `localhost:<host-port>` thường là địa chỉ truy cập từ máy đang chạy Docker Desktop.
- Địa chỉ IP container bên trong Linux VM không nhất thiết truy cập trực tiếp được từ host hoặc LAN.
- Firewall của Windows/macOS có thể chặn cổng dù mapping trong Docker đúng.
- Bind host port vào loopback chỉ cho truy cập cục bộ, không mở cho máy khác trong LAN.

Ví dụ:

~~~bash
docker run -d --name web -p 127.0.0.1:8080:80 nginx:alpine
~~~

Trên máy host, truy cập `http://127.0.0.1:8080`. Máy khác trong LAN không thể truy cập qua IP LAN của host với mapping loopback này.

## 18. Trường hợp host network mode

Khi chạy:

~~~bash
docker run --network host example/api:1.0
~~~

Container dùng network namespace của host trên nền tảng hỗ trợ host networking. Ứng dụng bind port trực tiếp trên host; tùy chọn `-p` không có tác dụng như bridge mode và có thể bị bỏ qua.

Với host network:

- Ứng dụng phải bind địa chỉ phù hợp trên host.
- Port có thể xung đột với tiến trình khác trên host.
- Network isolation giảm so với bridge mode.
- Hành vi phụ thuộc nền tảng; Docker Desktop có cách triển khai riêng và không nhất thiết giống Linux Engine.

Không chuyển sang host network chỉ để né lỗi publish port trước khi hiểu nguyên nhân. Kiểm tra listener và mapping ở bridge mode trước; host network thay đổi mô hình cô lập mạng.

## 19. Các lỗi mapping thường gặp

| Cấu hình | Vấn đề |
|---|---|
| App nghe 8080, chạy `-p 8080:80` | Publish tới container port 80, không phải 8080 |
| App bind `127.0.0.1:8080`, publish `-p 8080:8080` | Docker chuyển tới container IP nhưng app chỉ nghe loopback |
| Chỉ có `EXPOSE 8080` | Chưa publish host port |
| Compose dùng `expose: 8080` nhưng truy cập từ host | expose không publish |
| Client container gọi `localhost:8080` | localhost trỏ về container client |
| Publish `127.0.0.1:8080:8080`, client từ máy khác truy cập host IP | Host mapping chỉ bind loopback |
| App nghe UDP nhưng publish TCP | Protocol không khớp |
| App nghe 8080 nhưng health check gọi 8081 | Health check kiểm tra sai cổng |
| Container dùng host network nhưng vẫn kỳ vọng -p | Host mode không dùng port mapping bridge theo cách đó |

## 20. Quy trình chẩn đoán theo từng điểm kết nối

Thực hiện theo thứ tự từ gần ứng dụng nhất tới xa client nhất:

1. **Xác nhận tiến trình:** container đang chạy đúng image, command và process chưa thoát.
2. **Xác nhận listener:** dùng `ss -lntp` hoặc log để biết port và bind address.
3. **Thử loopback trong container:** gọi `127.0.0.1:<container-port>`.
4. **Thử container IP:** từ container khác cùng network gọi `<container-ip>:<container-port>`.
5. **Thử service name:** kiểm tra DNS và kết nối nội bộ qua tên service.
6. **Kiểm tra publish mapping:** dùng `docker port` và `docker inspect`.
7. **Thử từ host:** gọi `127.0.0.1:<host-port>` hoặc host IP đúng theo bind.
8. **Thử từ máy khác:** kiểm tra host IP, firewall, routing và security group.
9. **Đối chiếu protocol:** xác nhận TCP/UDP và IPv4/IPv6.
10. **Kiểm tra proxy/TLS:** nếu TCP đã kết nối nhưng HTTP/TLS lỗi, kiểm tra upstream, hostname, certificate và route.

~~~mermaid
flowchart TD
    A[Client không truy cập được] --> B[App listener tồn tại?]
    B -->|Không| C[Kiểm tra process, port và startup]
    B -->|Có| D[App bind 0.0.0.0 hoặc interface phù hợp?]
    D -->|Không| E[Sửa bind address]
    D -->|Có| F[Host port được publish đúng?]
    F -->|Không| G[Sửa -p hoặc Compose ports]
    F -->|Có| H[Truy cập từ host thành công?]
    H -->|Không| I[Kiểm tra mapping, firewall host, protocol]
    H -->|Có| J[Truy cập từ máy khác thành công?]
    J -->|Không| K[Kiểm tra bind host IP, routing, firewall, security group]
    J -->|Có| L[Kiểm tra proxy, DNS và tầng ứng dụng]
~~~

Không bỏ qua bước kiểm tra từ container. Nếu ứng dụng chưa lắng nghe đúng cổng, thay đổi firewall hoặc publish port sẽ không giải quyết được vấn đề.

## 21. Ví dụ thực hành Docker CLI

Tạo container web publish host port 18080 tới container port 80:

~~~bash
docker run -d --name web-lab -p 127.0.0.1:18080:80 nginx:alpine
~~~

Kiểm tra trạng thái và mapping:

~~~bash
docker ps --filter name=web-lab
docker port web-lab
docker inspect --format '{{json .NetworkSettings.Ports}}' web-lab
~~~

Truy cập từ host:

~~~bash
curl -v http://127.0.0.1:18080/
~~~

Nếu muốn client từ mạng ngoài có thể truy cập, cần publish trên interface phù hợp thay vì loopback, đồng thời cấu hình firewall/network policy đúng phạm vi:

~~~bash
docker rm -f web-lab
docker run -d --name web-lab -p 18080:80 nginx:alpine
~~~

Không mở cổng ra mọi interface nếu chỉ cần truy cập cục bộ. Với môi trường thật, chọn host IP cụ thể và giới hạn nguồn truy cập khi có thể.

## 22. Ví dụ thực hành Docker Compose

Tạo cấu hình:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      HOST: "0.0.0.0"
      PORT: "8080"
    ports:
      - "127.0.0.1:18080:8080"
~~~

Cấu hình `HOST` và `PORT` chỉ là ví dụ; ứng dụng phải đọc đúng biến đó. Kiểm tra cấu hình:

~~~bash
docker compose config
docker compose up -d api
docker compose ps
docker compose port api 8080
~~~

Kiểm tra listener:

~~~bash
docker compose exec api ss -lntp
~~~

Nếu image không có `ss`, kiểm tra log ứng dụng hoặc dùng container chẩn đoán. Truy cập từ host:

~~~bash
curl -v http://127.0.0.1:18080/health
~~~

Khi đổi bind address hoặc port mapping trong Compose file, chạy `docker compose up -d api` để Compose áp dụng cấu hình mới và recreate container khi cần. Kiểm tra lại `docker compose ps` và `docker compose port`.

## 23. Troubleshooting nhanh

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Container running nhưng không có listener | App chưa start server hoặc port config sai | Đọc log, kiểm tra process và startup |
| Loopback trong container truy cập được, container khác không được | App chỉ bind localhost | Bind vào interface phù hợp, thường là `0.0.0.0` |
| Container khác truy cập được, host không được | Chưa publish port hoặc mapping sai | Thêm/sửa `-p` hoặc Compose `ports` |
| Host truy cập được nhưng máy khác không được | Host bind loopback hoặc firewall/routing chặn | Kiểm tra host IP binding, firewall và security group |
| Docker báo port already allocated | Host port đang bị tiến trình/container khác dùng | Chọn host port khác hoặc giải phóng port đúng cách |
| Truy cập sai service | Host port map tới nhầm container port | Đối chiếu listener và mapping theo thứ tự host:container |
| TCP kết nối nhưng HTTP 404 | Ứng dụng nhận request nhưng route sai | Kiểm tra path, host header và reverse proxy |
| Chỉ IPv4 hoặc IPv6 truy cập được | Listener/mapping không khớp IP family | Kiểm tra socket và thử curl -4/-6 |
| Compose đổi ports nhưng vẫn không truy cập được | Container cũ chưa được recreate hoặc app vẫn bind sai | Kiểm tra inspect, port và listener |
| Host network mode không dùng mapping -p | Host mode bỏ qua publish port kiểu bridge | Kiểm tra listener trực tiếp trên host |

## 24. Checklist trước khi kết luận lỗi network

- [ ] Container đang chạy đúng image và command.
- [ ] Ứng dụng đã khởi tạo listener.
- [ ] Bind address phù hợp với đường kết nối dự kiến.
- [ ] Container port khớp với port ứng dụng thực sự lắng nghe.
- [ ] Host port khớp với cổng client truy cập.
- [ ] TCP/UDP được cấu hình đúng.
- [ ] Port mapping tồn tại trong `docker port` và inspect.
- [ ] Host IP binding đúng phạm vi cần truy cập.
- [ ] Container peer nằm trên network phù hợp và dùng service name/container port.
- [ ] Firewall, routing và security group cho phép traffic cần thiết.
- [ ] IPv4/IPv6 được kiểm tra riêng khi môi trường hỗ trợ cả hai.
- [ ] Reverse proxy và health check trỏ đúng upstream.
- [ ] Không publish cổng rộng hơn nhu cầu và không dùng host network chỉ để né chẩn đoán.

## 25. Ghi nhớ

- Bind address quyết định interface mà ứng dụng lắng nghe bên trong network namespace của container.
- `127.0.0.1` trong container là loopback của container; ứng dụng web thường cần bind `0.0.0.0` để nhận traffic qua bridge interface.
- Publish port ánh xạ host port tới container port; cú pháp là `HOST_PORT:CONTAINER_PORT`.
- `EXPOSE` và Compose `expose` không tự publish cổng ra host.
- Client từ container khác thường dùng service name và container port, không dùng localhost hoặc host port.
- Host port có thể bind vào loopback để chỉ cho phép truy cập cục bộ.
- `docker port`, `docker inspect`, `ss` và `curl -v` giúp xác định điểm kết nối bị đứt.
- Firewall, routing, cloud security group và IPv4/IPv6 có thể ảnh hưởng dù port mapping đúng.
- Host network mode thay đổi mô hình network và không dùng publish mapping theo cách bridge mode.
- Kiểm tra lần lượt listener, bind address, container network, port mapping, host và client bên ngoài.

Khi phân biệt rõ listener bên trong container với cổng được publish trên host, người vận hành có thể xác định lỗi thuộc ứng dụng, Docker mapping hay mạng bên ngoài. Quy trình kiểm tra từng chặng giúp sửa đúng cấu hình, giữ phạm vi truy cập cần thiết và tránh mở cổng rộng hơn yêu cầu.
