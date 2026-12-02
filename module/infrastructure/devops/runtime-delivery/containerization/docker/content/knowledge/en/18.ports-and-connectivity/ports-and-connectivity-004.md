# Công bố TCP, UDP và kiểm tra bằng docker port

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **cổng mà ứng dụng lắng nghe bên trong container**, **cổng được publish trên host** và cổng chỉ được khai báo bằng `EXPOSE`.
- Dùng `docker run --publish`/`-p` cho **TCP** và **UDP**; hiểu vì sao không chỉ định giao thức thì Docker dùng **TCP**, và vì sao TCP/UDP cùng số cổng vẫn là hai endpoint khác nhau.
- Đọc chính xác output của `docker port CONTAINER`, `docker port CONTAINER PRIVATE_PORT/PROTO`, `docker ps` và `docker container inspect`.
- Giải thích sự khác biệt giữa **ánh xạ cổng được cấu hình** và **service thực sự hoạt động**; kiểm chứng HTTP/TCP bằng request, UDP bằng gửi/nhận datagram.
- Chọn host bind address `127.0.0.1` khi chỉ dùng local, nhận diện rủi ro khi publish mặc định lên mọi interface; hiểu giới hạn Docker Desktop, Docker context từ xa và IPv6.
- Phân biệt `-p` với `-P` và biết cách cấu hình TCP/UDP bằng Compose.
- Hoàn thành lab tự chứa có một HTTP server ở `8080/tcp` và UDP echo server ở `9090/udp`, sau đó kiểm tra đúng hai host port với `docker port`.
- Chẩn đoán lỗi chiếm host port, sai giao thức, listen sai interface, firewall, DNS, UDP timeout và các khác biệt giữa mạng container với host.

## 1. Bức tranh tổng thể: công bố cổng có nghĩa là gì?

Ứng dụng chạy bên trong Docker container có thể lắng nghe các socket TCP hoặc UDP. Với mô hình bridge network phổ biến, Docker Engine có thể **publish** một hoặc nhiều cổng ở phía host để client bên ngoài network namespace của container kết nối tới ứng dụng.

~~~mermaid
flowchart LR
    A["Client HTTP trên host<br/>127.0.0.1:18080/TCP"] --> B["Docker host port mapping<br/>18080/tcp → 8080/tcp"]
    C["Client UDP trên host<br/>127.0.0.1:19090/UDP"] --> D["Docker host port mapping<br/>19090/udp → 9090/udp"]
    B --> E["Container<br/>HTTP server: 0.0.0.0:8080/TCP"]
    D --> F["Cùng container<br/>UDP echo: 0.0.0.0:9090/UDP"]
~~~

Một container có thể phục vụ **nhiều protocol/cổng cùng lúc**. Host port không nhất thiết phải bằng container port; trong hình, container phục vụ HTTP ở cổng 8080, nhưng client trên host gọi cổng 18080.

**Điểm mấu chốt:** Docker thiết lập đường chuyển tiếp/định tuyến cho một cổng và giao thức. Docker **không tự tạo TCP server hoặc UDP server**. Process trong container vẫn phải thật sự bind và xử lý dữ liệu ở cổng tương ứng.

### Ba câu hỏi phải trả lời riêng

| Câu hỏi | Đối tượng cần kiểm tra | Ví dụ |
| --- | --- | --- |
| Ứng dụng lắng nghe ở đâu? | Socket/process trong network namespace của container. | `0.0.0.0:8080/tcp` và `0.0.0.0:9090/udp`. |
| Docker đã publish những gì? | Cấu hình và trạng thái port mapping của container. | `127.0.0.1:18080→8080/tcp`. |
| Client thật có trao đổi dữ liệu được không? | Request/response và log ứng dụng. | HTTP 200; UDP echo trả nội dung đã gửi. |

**Đừng kết luận thành công chỉ vì `docker port` có dòng mapping.** Lệnh đó báo mapping, không chứng minh ứng dụng khỏe, nhận đúng giao thức hay trả kết quả hợp lệ.

## 2. TCP và UDP khác nhau thế nào trong bài toán Docker port?

Cả TCP và UDP đều dùng **port number** nhưng có ngữ nghĩa truyền dữ liệu khác nhau:

| Đặc điểm | TCP | UDP |
| --- | --- | --- |
| Mô hình | Kết nối, có thiết lập và trạng thái phiên. | Datagram, không thiết lập kết nối kiểu TCP. |
| Độ tin cậy | Cung cấp truyền dữ liệu có thứ tự, retransmission và kiểm soát luồng ở tầng TCP. | Không đảm bảo datagram đến nơi, đúng thứ tự hay không bị lặp. |
| Ứng dụng thường gặp | HTTP/1.1, HTTP/2 truyền qua TCP, SSH, PostgreSQL. | DNS truy vấn phổ biến, syslog tùy cấu hình, game, VoIP; QUIC/HTTP/3 chạy trên UDP. |
| Kiểm tra từ host | HTTP client, `curl`, TCP connect/test phù hợp. | UDP client có gửi datagram và quan sát phản hồi/log. |
| Docker publish | `-p HOST:CONTAINER/tcp`. | `-p HOST:CONTAINER/udp`. |

**Một số cổng có cả TCP lẫn UDP.** Ví dụ service DNS có thể dùng `53/udp` và `53/tcp`. Đây là **hai endpoint khác nhau** dù số 53 trùng nhau.

~~~text
53/tcp != 53/udp
8080/tcp != 8080/udp
~~~

Không thể sửa lỗi UDP bằng cách kiểm tra TCP connect tới cùng số cổng. Tương tự, một HTTP server TCP không trở thành UDP server chỉ vì Docker được yêu cầu publish cổng UDP.

### Ví dụ cấu hình nhầm

~~~bash
# Không ghi /udp thì Docker hiểu là TCP.
docker run -p 19090:9090 my-udp-image:1.0
~~~

Lệnh trên tạo mapping `19090/tcp → 9090/tcp`. Nếu ứng dụng chỉ lắng nghe `9090/udp` thì client UDP gửi tới host `19090/udp` sẽ **không tới đúng server qua mapping này**.

Sửa thành:

~~~bash
docker run -p 19090:9090/udp my-udp-image:1.0
~~~

Tên image là minh họa; cần image thực có UDP server. **Giao thức nằm ở cuối container port**, không đặt `/udp` vào host port.

## 3. Cú pháp `-p`/`--publish`: host IP, host port, container port, protocol

Dạng thông thường:

~~~text
docker run --publish [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL] IMAGE
docker run -p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL] IMAGE
~~~

Với:

- **`HOST_IP`**: địa chỉ phía host nhận traffic. Có thể bỏ qua, hoặc chỉ định `127.0.0.1` cho lab local.
- **`HOST_PORT`**: cổng client kết nối vào **host chạy Docker Engine**.
- **`CONTAINER_PORT`**: cổng đích trong **network namespace của container**.
- **`PROTOCOL`**: thường dùng `tcp` hoặc `udp`; **mặc định là `tcp`** nếu bỏ trống.

### Ví dụ đọc nhanh

| Flag | Mapping có chủ đích |
| --- | --- |
| `-p 8080:80` | Host tất cả interface mặc định `8080/tcp` → container `80/tcp`. |
| `-p 127.0.0.1:18080:8080/tcp` | Host IPv4 loopback `18080/tcp` → container `8080/tcp`. |
| `-p 127.0.0.1:19090:9090/udp` | Host IPv4 loopback `19090/udp` → container `9090/udp`. |
| `-p 5353:5353/udp` | Publish UDP ở số cổng bằng nhau; cần kiểm tra cổng host không bị chiếm. |
| `-p 127.0.0.1:18080:8080/tcp -p 127.0.0.1:19090:9090/udp` | Cùng container có hai mapping TCP và UDP độc lập. |

Bạn có thể lặp lại `-p` nhiều lần cho một container. Docker không giới hạn một container chỉ có một published port.

### Cùng host port number có thể dùng cho TCP và UDP?

Hai protocol có không gian socket riêng, nên trong điều kiện thông thường có thể publish **cùng số cổng host** cho TCP và UDP:

~~~bash
# Ví dụ cú pháp; image phải thực sự phục vụ cả hai protocol.
docker run \
  -p 127.0.0.1:15353:5353/tcp \
  -p 127.0.0.1:15353:5353/udp \
  my-dns-server:1.0
~~~

Hai mapping cần được xác minh riêng bằng `docker port CONTAINER 5353/tcp` và `docker port CONTAINER 5353/udp`. Khi dùng IPv6, rootless/desktop proxy hoặc runtime đặc thù, cần kiểm chứng khả năng publish của môi trường thực tế.

## 4. `EXPOSE` trong Dockerfile không phải publish

Dockerfile có thể khai báo nhiều cổng và protocol:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY server.py .
EXPOSE 8080/tcp
EXPOSE 9090/udp
CMD ["python", "-u", "server.py"]
~~~

`EXPOSE` mô tả **cổng mà image dự kiến sẽ sử dụng**. Nó không:

- Khởi động process lắng nghe ở cổng đó.
- Tạo host port mapping khi chạy `docker run IMAGE` đơn thuần.
- Mở host firewall hoặc cấp quyền truy cập từ mạng ngoài.
- Bắt ứng dụng phải dùng đúng giao thức/cổng.

Kiểm tra metadata image:

~~~bash
docker image inspect \
  --format '{{json .Config.ExposedPorts}}' \
  IMAGE:TAG
~~~

Output minh họa:

~~~json
{"8080/tcp":{},"9090/udp":{}}
~~~

Đây là metadata của **image**, không phải kết quả của `docker port` cho container đã được tạo.

### Không có EXPOSE vẫn có thể publish

Nếu server thật lắng nghe `8080/tcp` nhưng Dockerfile không khai báo `EXPOSE`, lệnh `docker run -p 18080:8080/tcp ...` vẫn có thể publish cổng đó. Ngược lại, khai báo `EXPOSE 8080` mà không publish sẽ không tự tạo host port.

Trong cùng Docker network, các container có thể giao tiếp tới service qua container port nếu network policy cho phép, kể cả khi không có host port mapping và không cần `EXPOSE`.

## 5. `-p` khác `-P` như thế nào?

Docker hỗ trợ hai lựa chọn dễ nhầm:

| Tùy chọn | Cơ chế | Khi dùng |
| --- | --- | --- |
| `-p` hoặc `--publish` | Công bố **cổng cụ thể** theo chỉ định, có thể chọn host IP, host port, container port và protocol. | Phát triển có port cố định, tích hợp reverse proxy, lab cần dễ kiểm chứng. |
| `-P` hoặc `--publish-all` | Công bố **tất cả port đã khai báo EXPOSE/--expose** tới các host port được Docker tự chọn. | Lab/test không quan trọng host port cụ thể, tránh xung đột port. |

Ví dụ `-P`:

~~~bash
# Chỉ dùng trên Engine lab được phép; có thể mở port trên nhiều host interface.
docker run -d --name ports004-auto -P ports004-dual:1.0
docker port ports004-auto
~~~

Với Dockerfile có `EXPOSE 8080/tcp` và `EXPOSE 9090/udp`, Docker có thể tự chọn **hai host port khác nhau**. Kết quả minh họa:

~~~text
8080/tcp -> 0.0.0.0:49160
9090/udp -> 0.0.0.0:49161
~~~

Các số 49160/49161 là **ví dụ**, không cố định. Với `-P`, host bind address còn phụ thuộc thiết lập Docker Engine/network; **đừng giả định tự động chỉ mở trên localhost**.

Kết thúc thử nghiệm này:

~~~bash
docker stop ports004-auto
docker rm ports004-auto
~~~

**Lưu ý bảo mật:** Nếu bạn chỉ muốn truy cập từ laptop, nên ưu tiên `-p 127.0.0.1:HOST:CONTAINER/PROTO` tường minh. Đừng dùng `-P` trên server công cộng chỉ vì tiện.

## 6. Lệnh `docker port` chính xác trả lời câu hỏi nào?

Cú pháp chính thức:

~~~text
docker port CONTAINER [PRIVATE_PORT[/PROTO]]
docker container port CONTAINER [PRIVATE_PORT[/PROTO]]
~~~

Lệnh này **liệt kê mapping của một container** từ container port/protocol sang host IP/port tương ứng.

Ví dụ:

~~~bash
docker port ports004-app
docker port ports004-app 8080/tcp
docker port ports004-app 9090/udp
~~~

Khi đã tạo container với cấu hình ở bài lab, output minh họa:

~~~text
8080/tcp -> 127.0.0.1:18080
9090/udp -> 127.0.0.1:19090
~~~

Hai lệnh lọc theo protocol trả lần lượt:

~~~text
127.0.0.1:18080
~~~

và:

~~~text
127.0.0.1:19090
~~~

### Vì sao phải ghi `/tcp` và `/udp` khi tra cứu?

Một container có thể publish cả `53/tcp` và `53/udp`. Nếu chỉ hỏi `docker port CONTAINER 53`, bạn không diễn đạt chính xác protocol cần tìm. Hãy dùng `53/tcp` hoặc `53/udp` để tránh kết luận sai.

Ví dụ nếu chỉ có UDP mapping:

~~~bash
# Có dữ liệu nếu đã publish 9090/udp.
docker port ports004-app 9090/udp

# Báo không có mapping TCP tương ứng; đó là hành vi dự kiến.
docker port ports004-app 9090/tcp
~~~

**Không có mapping được công bố** khác với **service không lắng nghe**, và cũng khác **Docker Engine không chạy**. Cần phân loại thông báo lỗi theo từng tầng.

### `docker port` không phải lệnh kiểm tra sức khỏe

| `docker port` có thể xác nhận | `docker port` không xác nhận |
| --- | --- |
| Container có host port mapping nào. | Process trong container đã bind đúng address/port chưa. |
| Mapping đang dùng TCP hay UDP. | UDP server có nhận/trả datagram không. |
| Host IP/host port được cấu hình. | Firewall, proxy, VPN, route và client thật có đi được không. |
| Một container port có nhiều host mappings. | HTTP 200, database đã ready hoặc ứng dụng đã xác thực đúng. |

Nếu bạn cần chứng minh **TCP request hoạt động**, hãy gọi HTTP/TCP client thật. Nếu cần chứng minh **UDP hoạt động**, hãy gửi datagram và kiểm tra **response hoặc log** ở ứng dụng.

## 7. Đọc `docker ps` và `docker inspect` để đối chiếu

Ba công cụ bổ sung cho nhau:

~~~bash
docker ps --filter name=ports004-app
docker port ports004-app
docker container inspect ports004-app
~~~

Chỉ xem một số trường từ inspect:

~~~bash
docker container inspect \
  --format 'Exposed={{json .Config.ExposedPorts}}' \
  ports004-app

docker container inspect \
  --format 'PortBindings={{json .HostConfig.PortBindings}}' \
  ports004-app

docker container inspect \
  --format 'Ports={{json .NetworkSettings.Ports}}' \
  ports004-app

docker container inspect \
  --format 'Status={{.State.Status}} Running={{.State.Running}}' \
  ports004-app
~~~

| Trường | Diễn giải |
| --- | --- |
| `Config.ExposedPorts` | Metadata các cổng/protocol được expose trong cấu hình container/image. |
| `HostConfig.PortBindings` | Những yêu cầu bind host IP/port cho cổng/protocol container khi tạo container. |
| `NetworkSettings.Ports` | Những mapping mà Docker Engine báo cáo trong trạng thái networking; hữu ích khi host port được chọn tự động. |
| `State.Status` | Container còn running, exited, created...; không phải application healthcheck. |

**Cẩn thận:** Một port có thể được khai báo `EXPOSE` nhưng không publish; `NetworkSettings.Ports` có thể chứa key với mapping rỗng/`null` tùy trường hợp. Vì vậy không lấy **sự xuất hiện của key** làm bằng chứng host có endpoint.

`docker ps` trình bày cột `PORTS` thuận tiện để nhìn nhanh, nhưng khi có nhiều mapping TCP/UDP hoặc IPv4/IPv6, **`docker port` theo `PRIVATE_PORT/PROTO`** là cách đọc rõ hơn.

## 8. Host bind address: `127.0.0.1` so với `0.0.0.0`

So sánh:

~~~bash
# Chỉ publish host IPv4 loopback cho lab.
docker run -p 127.0.0.1:18080:8080/tcp IMAGE

# Không chỉ định host IP: thường publish trên tất cả interface host.
docker run -p 18080:8080/tcp IMAGE
~~~

Với mặc định bridge/NAT phổ biến, lệnh thứ hai có thể hiển thị:

~~~text
8080/tcp -> 0.0.0.0:18080
~~~

Điều đó có thể cho phép máy khác truy cập qua địa chỉ mạng của host, nếu các lớp mạng/firewall cho phép. **`0.0.0.0` là địa chỉ bind wildcard**, không phải hostname mà người dùng phải nhập vào trình duyệt.

Lệnh thứ nhất giảm phạm vi công bố khi chỉ cần local. Tuy nhiên, trên Docker Engine **cũ hơn 28.0.0**, tài liệu Docker lưu ý một số trường hợp host cùng mạng L2 vẫn có thể truy cập port publish lên loopback. Không dùng riêng localhost binding thay thế hoàn toàn host firewall, kiểm soát truy cập và cập nhật Engine.

### Hai lớp bind address độc lập

~~~text
Client trên host
   -> HOST_IP:HOST_PORT (cấu hình bởi -p)
   -> CONTAINER_IP:CONTAINER_PORT (Docker forwarding)
   -> server socket (địa chỉ do ứng dụng bind)
~~~

Ví dụ:

- Docker publish `127.0.0.1:18080 → 8080/tcp` ở host.
- HTTP server trong container phải lắng nghe ở địa chỉ có thể nhận traffic đến container IP, thường là `0.0.0.0:8080`.
- Nếu server chỉ bind `127.0.0.1:8080` **trong container**, host forwarding thông thường không tới được socket ấy dù `docker port` vẫn liệt kê mapping.

Không “sửa” server bind loopback bằng cách đổi host port. Cần xác nhận server listener trong **network namespace container**.

## 9. Docker Desktop, remote Docker context và vị trí host port

Nếu Docker CLI điều khiển Docker Desktop trên cùng laptop, Docker Desktop cung cấp cơ chế chuyển tiếp từ port host OS đến Engine/Linux VM. Với Engine Linux native, port mapping được thực hiện ở môi trường host chạy daemon.

Kiểm tra trước:

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
~~~

| Tình huống | `127.0.0.1:18080` trỏ tới đâu? |
| --- | --- |
| Docker Engine local trên Linux | Loopback của host chạy Engine. |
| Docker Desktop local (Linux containers) | Loopback của máy người dùng theo cơ chế port forwarding của Desktop. |
| Docker CLI trên laptop, Engine ở server từ xa | Mapping thuộc **host server chạy daemon**; localhost trên laptop không tự đi qua đó. |
| Browser người dùng ở máy khác | Loopback của **máy người dùng**, không phải host Docker. |

Nếu dùng remote context, không đặt `-p 127.0.0.1:...` rồi kỳ vọng laptop truy cập `localhost`. Hãy dùng endpoint remote được phép, reverse proxy hoặc tunnel được quản lý; **không tự mở port public** để khắc phục một lỗi kiểm thử.

### IPv4 và IPv6

Trong một số môi trường hỗ trợ IPv6, Docker có thể publish cả địa chỉ IPv4/IPv6 hoặc chỉ một họ địa chỉ. Ví dụ cú pháp IPv6 có thể có dạng:

~~~bash
# Chỉ minh họa; yêu cầu Engine/network có hỗ trợ IPv6 phù hợp.
docker run -p '[::1]:18080:8080/tcp' IMAGE
~~~

Nếu `docker port` in `[::]:HOST_PORT` hoặc `[::1]:HOST_PORT`, đó là **địa chỉ IPv6 phía host**. Đừng suy ra socket IPv4 cũng được publish; cần kiểm tra Engine/network configuration, công cụ client và firewall. Các network mode `routed` có thể không sử dụng host port giống chế độ bridge NAT mặc định.

## 10. Không publish vẫn có thể kết nối container-to-container

Hai container trên cùng user-defined bridge có thể trao đổi qua **container port**:

~~~bash
# Ví dụ mô hình; ứng dụng image phải có thật.
docker network create example-net
docker run -d --name backend --network example-net some-backend:1.0
docker run --rm --network example-net alpine:3.21 \
  wget -qO- http://backend:8080/
~~~

Trong mô hình này không cần `-p` nếu chỉ có client ở cùng network truy cập backend. DNS nội bộ Docker phân giải `backend` đến địa chỉ container.

Ví dụ Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_HOST: db
      DB_PORT: "5432"

  db:
    image: postgres:18
    # Chỉ có traffic từ các service ở network nội bộ.
    # Database thật phải có credential, volume, healthcheck và backup.
~~~

Trong `api`, client database cần dùng `db:5432`, **không phải `localhost:5432`** trừ khi hai tiến trình cố ý chia sẻ network namespace.

**Port publishing không phải service discovery.** Nó mở đường từ host/client phù hợp vào container. DNS theo tên service và quy tắc network mới là cơ chế kết nối container-to-container thông dụng.

## 11. Lab tự chứa: một container phục vụ TCP và UDP

Bài thực hành tạo một image Python dùng standard library: HTTP server trả `tcp-ok` trên `8080/tcp` và UDP echo server trả chuỗi bắt đầu `udp-ok:` trên `9090/udp`. Như vậy ta có thể kiểm chứng **thực sự có hai giao thức độc lập**, không chỉ nhìn metadata Docker.

**Điều kiện:** Docker Engine chạy Linux containers trên máy local/lab được phép; có mạng pull `python:3.12-alpine` nếu chưa được cache; host port `18080/tcp` và `19090/udp` chưa bị chiếm. Không thử nghiệm trên Docker context production. Lệnh nối dòng `\` là Bash/Zsh; PowerShell có thể viết thành một dòng.

### Bước 1 — Tạo dự án

~~~text
ports004-lab/
├── Dockerfile
├── server.py
├── udp_client.py
└── .dockerignore
~~~

Hai file Python được viết riêng: `server.py` chạy **trong container**; `udp_client.py` được dùng **trên host nếu host có Python 3**, không bị copy vào image. Bạn có thể tạo các file bằng editor và đặt đúng tên.

### Bước 2 — File `server.py`: HTTP và UDP echo

~~~python
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404)
            return
        body = b"tcp-ok\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def serve_udp():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("0.0.0.0", 9090))
        print("udp-ready 0.0.0.0:9090", flush=True)
        while True:
            data, peer = sock.recvfrom(2048)
            print(f"udp-recv {len(data)} bytes", flush=True)
            sock.sendto(b"udp-ok:" + data, peer)


threading.Thread(target=serve_udp, daemon=True).start()
httpd = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
print("tcp-ready 0.0.0.0:8080", flush=True)
httpd.serve_forever()
~~~

**Cách hoạt động:**

- HTTP server dùng **TCP** và trả nội dung `tcp-ok` cho `/` hoặc `/health`.
- UDP server bind `0.0.0.0:9090`, nhận một datagram rồi trả `udp-ok:` cộng với nội dung client gửi.
- Hai server cùng process Python; UDP chạy ở một thread daemon, HTTP phục vụ ở thread chính.
- Output readiness/log được ghi ra stdout để `docker logs` kiểm tra.

Code chỉ phục vụ **lab mạng local**, không có authentication, rate limit hoặc xử lý lỗi production. UDP echo công khai có thể bị lạm dụng để khuếch đại/lạm dụng mạng nếu đưa ra Internet; **chỉ publish trên loopback host trong bài**.

### Bước 3 — File `Dockerfile`

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine
WORKDIR /app
COPY server.py ./server.py
USER 10001:10001
EXPOSE 8080/tcp
EXPOSE 9090/udp
CMD ["python", "-u", "server.py"]
~~~

Chú ý:

- `EXPOSE` khai báo **hai protocol/cổng**, không tự mở host port.
- `USER` chạy process không phải root; hai cổng 8080 và 9090 không cần bind cổng đặc quyền.
- `-u` giúp Python đưa log ra stdout/stderr kịp thời.
- `COPY server.py` không đưa `udp_client.py` vào image; chỉ có server được đóng gói.

File `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
__pycache__/
*.pyc
*.log
~~~

Lab không dùng secret. Trong ứng dụng thực tế, tránh đưa token/credential vào image hay build context.

### Bước 4 — File `udp_client.py` dùng ở host

~~~python
import socket
import sys

host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
port = int(sys.argv[2]) if len(sys.argv) > 2 else 19090

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
    client.settimeout(3.0)
    payload = b"ping-from-host"
    client.sendto(payload, (host, port))
    try:
        data, peer = client.recvfrom(2048)
    except socket.timeout:
        raise SystemExit("UDP timeout: khong nhan duoc phan hoi")

    print(data.decode("utf-8"))
    print("response-from:", peer)
~~~

Client sử dụng UDP socket, **không tạo TCP connection**. Có timeout 3 giây để tránh chờ vô hạn khi datagram thất lạc, bị chặn hoặc server không trả lời.

Nếu host không cài Python 3, vẫn có thể hoàn thành kiểm tra TCP và các mapping; phần UDP host sẽ cần công cụ gửi/nhận UDP tương đương. Mục 15 có hướng dẫn riêng dùng PowerShell/.NET khi không muốn cài Python trên Windows.

## 12. Lab: build image, inspect EXPOSE, publish cả hai giao thức

### Bước 1 — Kiểm tra Docker context và tên tài nguyên

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker ps -a --filter name=ports004-app
docker image ls ports004-dual
~~~

Nếu tên container/image đã được dùng bởi công việc khác, chọn tên khác cho toàn bộ bài lab. Kiểm tra host port `18080/tcp` và `19090/udp` chưa có ứng dụng/container khác sử dụng. Chọn **Docker Engine local** thay vì remote production.

### Bước 2 — Build image

Chạy trong thư mục `ports004-lab`:

~~~bash
docker build --tag ports004-dual:1.0 .
docker image inspect --format 'Exposed={{json .Config.ExposedPorts}}' ports004-dual:1.0
~~~

Phần `Exposed` mong đợi có cả `8080/tcp` và `9090/udp`. **Lúc này chưa có container hay host mapping** chỉ vì build thành công.

### Bước 3 — Tạo container và publish

~~~bash
docker run -d --name ports004-app \
  --publish 127.0.0.1:18080:8080/tcp \
  --publish 127.0.0.1:19090:9090/udp \
  --restart no \
  ports004-dual:1.0
~~~

Trên PowerShell, dùng một dòng:

~~~powershell
docker run -d --name ports004-app --publish 127.0.0.1:18080:8080/tcp --publish 127.0.0.1:19090:9090/udp --restart no ports004-dual:1.0
~~~

### Bước 4 — Xác minh trạng thái và log sẵn sàng

~~~bash
docker ps --filter name=ports004-app
docker ps -a --filter name=ports004-app
docker logs --tail 30 ports004-app
~~~

Log dự kiến có:

~~~text
udp-ready 0.0.0.0:9090
tcp-ready 0.0.0.0:8080
~~~

Thứ tự hai dòng có thể khác nhau vì UDP chạy trong thread riêng. Nếu chưa thấy readiness, kiểm tra container có còn running và ứng dụng có lỗi Python/permission hay không.

## 13. Lab trọng tâm: dùng `docker port` để kiểm tra mapping

### Bước 1 — Liệt kê mọi mapping

~~~bash
docker port ports004-app
~~~

Kết quả mong đợi tương tự:

~~~text
8080/tcp -> 127.0.0.1:18080
9090/udp -> 127.0.0.1:19090
~~~

### Bước 2 — Hỏi riêng từng protocol

~~~bash
docker port ports004-app 8080/tcp
docker port ports004-app 9090/udp
~~~

Hai kết quả tương ứng:

~~~text
127.0.0.1:18080
~~~

~~~text
127.0.0.1:19090
~~~

Nếu cố hỏi `docker port ports004-app 9090/tcp`, Docker báo không có **TCP mapping** cho container port 9090. Đây là kết quả bình thường: chỉ có `9090/udp` được công bố.

### Bước 3 — So sánh với inspect

~~~bash
docker container inspect \
  --format '{{json .HostConfig.PortBindings}}' ports004-app

docker container inspect \
  --format '{{json .NetworkSettings.Ports}}' ports004-app
~~~

Kết quả minh họa có thể gồm:

~~~json
{
  "8080/tcp": [{"HostIp": "127.0.0.1", "HostPort": "18080"}],
  "9090/udp": [{"HostIp": "127.0.0.1", "HostPort": "19090"}]
}
~~~

Không phụ thuộc vào thứ tự key hay định dạng whitespace của output. **Nếu không thấy đúng một trong hai giao thức**, hãy xem lại lệnh `docker run`, thay vì đoán rằng ứng dụng server bị lỗi.

### Bước 4 — Đọc nhanh từ `docker ps`

~~~bash
docker ps --filter name=ports004-app
~~~

Cột `PORTS` có thể hiển thị hai mapping và các metadata khác. Để xác định rõ một cổng ứng dụng cụ thể, dùng `docker port ports004-app 9090/udp` sẽ dễ đọc hơn nhìn toàn cột.

## 14. Lab: kiểm tra TCP bằng HTTP request thật

Trên Linux/macOS có `curl`:

~~~bash
curl -i --max-time 5 http://127.0.0.1:18080/
curl -i --max-time 5 http://127.0.0.1:18080/health
~~~

Trên Windows PowerShell, có thể dùng `curl.exe` để tránh alias `curl` trong Windows PowerShell 5.1:

~~~powershell
curl.exe -i --max-time 5 http://127.0.0.1:18080/
~~~

Kết quả kỳ vọng có HTTP status `200` và body:

~~~text
tcp-ok
~~~

Kiểm tra log:

~~~bash
docker logs --tail 30 ports004-app
~~~

Trong tình huống này bạn đã xác minh **cả ba lớp**: Docker có `8080/tcp→18080/tcp`, process chạy và HTTP request thật nhận phản hồi.

### Một lỗi dễ hiểu sai

~~~bash
# Đây vẫn là HTTP/TCP, không kiểm tra UDP.
curl http://127.0.0.1:19090/
~~~

`curl` với URL HTTP thông thường cố kết nối TCP đến host port 19090. Nhưng lab chỉ publish **UDP** ở port ấy, nên việc lệnh thất bại **không chứng minh UDP server bị lỗi**.

## 15. Lab: kiểm tra UDP bằng datagram và phản hồi

Trên host có Python 3, ở thư mục chứa `udp_client.py`:

~~~bash
python udp_client.py 127.0.0.1 19090
~~~

Trên Windows nếu lệnh Python Launcher khả dụng:

~~~powershell
py -3 udp_client.py 127.0.0.1 19090
~~~

Kết quả mong đợi:

~~~text
udp-ok:ping-from-host
response-from: ('127.0.0.1', 19090)
~~~

Dòng địa chỉ nguồn chỉ là ví dụ; cách biểu diễn tuple/địa chỉ phản hồi có thể khác tùy OS/proxy. Dòng quan trọng là **`udp-ok:ping-from-host`**. Nó chứng minh UDP datagram gửi từ host đến container và phản hồi đi ngược lại đã đến client.

### Test UDP bằng PowerShell/.NET, không cần Python host

Trong Windows PowerShell:

~~~powershell
$client = [System.Net.Sockets.UdpClient]::new()
try {
    $client.Client.ReceiveTimeout = 3000
    $payload = [System.Text.Encoding]::UTF8.GetBytes("ping-from-host")
    [void]$client.Send($payload, $payload.Length, "127.0.0.1", 19090)
    $remote = [System.Net.IPEndPoint]::new([System.Net.IPAddress]::Any, 0)
    $reply = $client.Receive([ref]$remote)
    [System.Text.Encoding]::UTF8.GetString($reply)
}
finally {
    $client.Dispose()
}
~~~

Kết quả cũng nên là:

~~~text
udp-ok:ping-from-host
~~~

Nếu timeout, **không mặc định kết luận Docker không publish UDP**: kiểm tra `docker port`, logs nhận datagram, server bind, host firewall, Desktop port forwarding và địa chỉ host. UDP không có bước handshake TCP cho bạn một bằng chứng connect nhanh tương đương.

### Test ngay trong network namespace container

Khi host chưa có công cụ UDP client phù hợp, có thể kiểm tra **socket UDP của ứng dụng bên trong chính container**:

~~~bash
docker exec ports004-app python -c \
  'import socket; s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.settimeout(3); s.sendto(b"internal-test",("127.0.0.1",9090)); print(s.recvfrom(2048)[0].decode()); s.close()'
~~~

Kỳ vọng:

~~~text
udp-ok:internal-test
~~~

**Giới hạn:** Test này chỉ xác minh ứng dụng UDP trong container. Nó **không đi qua host port 19090**; muốn chứng minh port publishing end-to-end vẫn cần client UDP chạy từ host hoặc từ một nơi bên ngoài network namespace container và đi qua host endpoint phù hợp.

## 16. Lab: đọc log để phân biệt gói UDP đến hay không

UDP server của lab ghi dòng mỗi khi nhận datagram:

~~~bash
docker logs --timestamps --tail 50 ports004-app
~~~

Ví dụ:

~~~text
udp-ready 0.0.0.0:9090
tcp-ready 0.0.0.0:8080
udp-recv 14 bytes
~~~

Một request UDP đã tới ứng dụng khi bạn thấy `udp-recv ... bytes`. Nếu client timeout nhưng server **có log nhận**, hãy xem xét đường phản hồi, firewall, địa chỉ nguồn, timeout hoặc lỗi ở UDP client. Nếu **không có log nhận**, quay lại port mapping, daemon, host interface và listener.

Không phải mọi ứng dụng UDP thực tế đều trả echo: syslog, telemetry hoặc streaming có thể chỉ nhận dữ liệu hoặc trả lời theo protocol riêng. Với ứng dụng đó, cần dùng **client/protocol đúng** và xác minh bằng application logs/metrics, không chỉ chờ một câu trả lời ngẫu nhiên.

## 17. Dọn dẹp đúng container và image của lab

Khi đã hoàn tất mọi request:

~~~bash
docker ps -a --filter name=ports004-app
docker stop ports004-app
docker rm ports004-app
docker image rm ports004-dual:1.0
~~~

Chỉ dùng các lệnh xóa nếu tài nguyên thực sự do **bài lab của bạn** tạo. Nếu chưa tạo container hoặc đã đổi tên, xem `docker ps -a` và sửa đúng tên. Nếu Docker báo image đang được container khác dùng, **không thêm `-f` để ép xóa**.

Thư mục `ports004-lab` chứa `Dockerfile` và các file Python vẫn còn trên host; Docker không xóa source code khi bạn xóa container/image.

**Không dùng `docker system prune -a`** để dọn bài thực hành: lệnh đó có thể ảnh hưởng image/cache/tài nguyên của công việc khác.

## 18. Cấu hình tương đương trong Docker Compose

Từ chính thư mục `ports004-lab`, bạn có thể tạo file `compose.yaml`:

~~~yaml
services:
  dual:
    build:
      context: .
      dockerfile: Dockerfile
    image: ports004-dual:1.0
    ports:
      - target: 8080
        published: "18080"
        host_ip: 127.0.0.1
        protocol: tcp
      - target: 9090
        published: "19090"
        host_ip: 127.0.0.1
        protocol: udp
~~~

Trường của dạng dài:

| Trường | Ý nghĩa |
| --- | --- |
| `target` | Container port. |
| `published` | Host port; viết dạng chuỗi giúp biểu đạt đúng kể cả range. |
| `host_ip` | Host bind address. |
| `protocol` | `tcp` hoặc `udp`; nếu bỏ qua mặc định là TCP. |

**Trước khi dùng Compose**, phải dừng/xóa `ports004-app` nếu nó đang chiếm `18080/tcp` hoặc `19090/udp`. Nếu không, Compose có thể báo host port đã được sử dụng.

~~~bash
docker compose -p ports004demo -f compose.yaml config
docker compose -p ports004demo -f compose.yaml up -d --build
docker compose -p ports004demo -f compose.yaml ps
docker compose -p ports004demo -f compose.yaml logs --tail 30 dual
~~~

Kiểm tra HTTP/UDP giống lab trước, nhưng container thực tế có **tên do Compose quản lý**. Bạn có thể xem tên/ID bằng `docker compose ps` và kiểm tra `docker port TEN_CONTAINER` trên container tương ứng.

Dọn Compose:

~~~bash
docker compose -p ports004demo -f compose.yaml down
~~~

`down` không tự xóa image được build; khi không còn container dùng, bạn có thể gỡ riêng image lab nếu muốn.

### Dạng ngắn Compose và lỗi UDP

~~~yaml
services:
  dual:
    image: ports004-dual:1.0
    ports:
      - "127.0.0.1:18080:8080/tcp"
      - "127.0.0.1:19090:9090/udp"
~~~

**Luôn ghi `/udp`** cho UDP. Nếu thiếu, Compose hiểu mapping đó là TCP. Dạng dài rõ ràng hơn khi cần review nhiều protocol/host IP.

### `expose` không thay `ports`

Trong Compose, `expose` mô tả container port cho mục đích cấu hình/mạng nội bộ; `ports` mới là khai báo publish ra host. Các service cùng Compose network có thể gọi service đích theo hostname/port container mà không cần mở host port.

## 19. Địa chỉ và giao thức khi chạy trong host network mode

Trong Linux host networking:

~~~bash
# Mẫu chỉ minh họa network_mode=host; không chạy trên production.
docker run --network host IMAGE
~~~

Container chia sẻ network namespace của host; không có port translation theo bridge mapping thông thường. Nếu đồng thời chỉ định `-p`/`-P`, Docker **bỏ qua published ports** và có thể cảnh báo.

Như vậy:

- `docker port CONTAINER` không phải nơi để tìm một mapping host→container theo bridge trong host mode.
- Port mà ứng dụng trực tiếp bind có thể chiếm luôn port đó trên host và xung đột với process khác.
- Docker Desktop hỗ trợ host networking trong các phiên bản/cấu hình nhất định nhưng có giới hạn, không hoàn toàn giống Linux native.

**Không chuyển sang `--network host` chỉ để chữa một lỗi `-p`**. Trước tiên kiểm tra giao thức, port, địa chỉ listen và Docker context.

## 20. Port mapping trong môi trường từ xa, IPv6 và network đặc biệt

Các bài lab trên giả định Docker Engine dùng **bridge network với NAT phổ biến**. Trong thực tế còn có:

- **Rootless Docker:** cơ chế user-space networking/port forwarding có thể khác, đặc biệt với cổng đặc quyền và interface binding.
- **Docker Desktop:** Linux VM/WSL backend có lớp chuyển tiếp port tới host OS, nên cách kiểm tra listener và firewall khác Linux native.
- **Remote context:** mapping thuộc host của remote daemon, không phải máy chạy CLI.
- **IPv6:** cần xem địa chỉ publish IPv6, cổng, firewall và cấu hình dual-stack.
- **Bridge routed gateway mode:** có thể publish theo cơ chế direct routing, không sử dụng host port giống NAT; `docker port`/inspect có thể thể hiện `HostPort` rỗng ở họ địa chỉ routed.
- **Swarm/Kubernetes:** service ingress, NodePort, LoadBalancer và endpoint abstraction có quy tắc riêng, không đồng nhất với `docker run -p`.

**Giới hạn của bài:** Trọng tâm là Docker container/Compose kiểu bridge thông thường. Không dùng ví dụ `-p 127.0.0.1:...` để suy luận cho mọi network driver, mọi orchestrator và mọi phiên bản Engine.

## 21. Xử lý lỗi theo triệu chứng

| Triệu chứng | Giả thuyết cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `docker port` rỗng dù Dockerfile có `EXPOSE` | Container chưa dùng `-p`/`-P`; EXPOSE không publish. | Kiểm tra `docker ps`, tạo container mới với mapping đúng. |
| `docker port CONTAINER 9090/udp` báo không có public port | Chỉ publish TCP hoặc sai container port. | Kiểm tra `docker port CONTAINER` và cú pháp `-p .../udp`. |
| `docker port` hiển thị UDP, `curl http://host:port` thất bại | HTTP/curl đang dùng TCP, không test UDP. | Dùng UDP client/protocol thật, xem logs/metrics. |
| HTTP `curl` host bị từ chối nhưng `docker port` có mapping | Server chưa chạy, sai cổng hoặc chỉ bind container loopback. | `docker logs`, inspect state, thử request trong container, sửa listen address. |
| `bind: address already in use` | Host IP:port/protocol đã bị chiếm. | Kiểm tra container/host process, chọn host port khác hoặc giải phóng đúng service. |
| Hai container cùng host port không chạy được | Trùng host bind cùng protocol/địa chỉ. | Mỗi container cần host port khác hoặc reverse proxy; phân biệt TCP và UDP. |
| Container chạy nhưng UDP client timeout | Không có UDP mapping, firewall, server không reply hoặc datagram thất lạc. | `docker port .../udp`, log `udp-recv`, địa chỉ/port, client timeout. |
| UDP client trả lỗi không rõ dù process `Up` | UDP không có TCP handshake, ứng dụng chưa ready hoặc response bị chặn. | Test datagram có echo/ack hợp lệ và quan sát cả hai phía. |
| Compose báo host port đã được sử dụng | Container của lab thủ công còn giữ port. | `docker ps`, stop/remove đúng lab container hoặc đổi `published`. |
| `docker port` có IPv4 nhưng client IPv6 thất bại | Không publish IPv6 hoặc listener/firewall khác. | Kiểm tra `[::1]`, `[::]`, Engine IPv6 settings và client family. |
| Truy cập từ laptop không đến remote Engine | Port mapping ở host remote daemon. | `docker context show`, dùng endpoint remote/tunnel có phép. |
| Host loopback truy cập được nhưng máy khác không truy cập | Chủ động bind `127.0.0.1` hoặc firewall hạn chế. | Nếu thực sự cần remote, thiết kế TLS/reverse proxy/firewall trước khi mở host interface. |
| Host port không chỉ định `-p 18080:8080` bị truy cập ngoài ý muốn | Mặc định publish trên mọi interface host theo môi trường. | Bind IP cụ thể, dùng firewall và network policy; kiểm tra Engine version. |
| `docker run -P` chọn host port lạ | `-P` tự chọn port cho các EXPOSE ports. | `docker port` để tra cứu, hoặc dùng `-p` fixed port. |
| Kết nối container A → B bằng `localhost` thất bại | Loopback thuộc namespace A. | Dùng tên container/service trên network chung + container port. |
| `docker port` không có mapping với `--network host` | Host mode không thực hiện port mapping bridge. | Kiểm tra process listen trực tiếp trên host và bỏ `-p`. |
| `docker image inspect` có EXPOSE nhưng runtime chỉ dùng UDP | Metadata có thể khác listener thực tế. | Đọc Dockerfile, process/log và gửi probe đúng protocol. |

### Quy trình điều tra theo thứ tự

1. **Đúng Engine?** Xem `docker context show` và `docker info`.
2. **Đúng container đang chạy?** Xem `docker ps -a`, `docker logs` và `State`.
3. **Đúng protocol?** `/tcp` hay `/udp`? Đây là câu hỏi cần trả lời trước khi thử client.
4. **Đúng mapping?** `docker port CONTAINER PRIVATE_PORT/PROTO`.
5. **Đúng listener?** Process có listen đúng container IP/interface và port?
6. **Đúng nơi test?** Host của daemon, Docker Desktop host hay container client/network khác?
7. **Đúng giao thức kiểm tra?** HTTP/TCP request hoặc UDP datagram/response.
8. **Đúng chính sách mạng?** Firewall, VPN, proxy, host bind address, IPv6 và remote routing.

Tránh dùng `--privileged`, tắt firewall hoặc mở `0.0.0.0` trên host chỉ để bỏ một thông báo lỗi mà chưa xác định tầng gây lỗi.

## 22. Case study: DNS service publish nhầm TCP

Một nhóm đóng gói dịch vụ DNS tùy biến chạy trên `5353/udp`. Dockerfile khai báo:

~~~dockerfile
EXPOSE 5353/udp
~~~

Nhưng lệnh khởi động là:

~~~bash
docker run -d --name dns-demo -p 15353:5353 my-dns:1.0
~~~

Client UDP gửi đến host cổng 15353 không nhận phản hồi. Người vận hành nhìn `docker ps` thấy mapping và nghĩ UDP đã được publish.

**Phân tích:** Lệnh `-p 15353:5353` mặc định dùng **TCP**. Metadata `EXPOSE 5353/udp` trong image **không tự đổi giao thức của `-p`**.

Kiểm tra:

~~~bash
docker port dns-demo
docker port dns-demo 5353/udp
~~~

Lệnh thứ hai không tìm thấy UDP mapping theo giả thiết. Cách sửa là **tạo lại container** với `-p 15353:5353/udp`. Với container đã tạo, không thể sửa port binding tại chỗ chỉ bằng việc đổi Dockerfile hay `docker restart`; cần recreate container với cấu hình đúng.

**Bằng chứng hoàn thành:** `docker port` báo `5353/udp→15353/udp`, một DNS/UDP client nhận phản hồi hợp lệ và log service xác nhận request; không chỉ có dòng publish.

## 23. Case study: Docker port đúng, HTTP từ host vẫn lỗi

Một ứng dụng framework chỉ listen `127.0.0.1:8080` **bên trong container**. Người dùng tạo container:

~~~bash
docker run -d --name app-demo -p 127.0.0.1:18080:8080/tcp app:1.0
~~~

`docker port app-demo` cho kết quả:

~~~text
8080/tcp -> 127.0.0.1:18080
~~~

Nhưng `curl http://127.0.0.1:18080/` thất bại.

**Nguyên nhân:** Port publishing đã tạo đường đi, nhưng socket server bind vào **loopback riêng trong container**. Forwarding thông thường đi tới container IP, không tới socket chỉ lắng nghe loopback.

**Cách sửa:** Cấu hình ứng dụng bind `0.0.0.0:8080` trong container nếu cần nhận traffic từ ngoài namespace, giữ host publish `127.0.0.1:18080:8080/tcp` để chỉ truy cập local. Khi thay đổi cấu hình process/image, tạo lại container và kiểm tra bằng HTTP request thật.

Không chuyển host IP sang `0.0.0.0` để “sửa”; việc đó có thể **mở rộng bề mặt truy cập** mà vẫn không giải quyết socket bind sai trong container.

## 24. Bảo mật khi công bố TCP/UDP

Port publishing thay đổi **mặt phẳng tiếp xúc mạng** của workload. Các nguyên tắc:

- **Chỉ publish những cổng cần dùng từ ngoài host/network**. Nếu chỉ có service nội bộ gọi nhau, ưu tiên network riêng và tên service.
- **Chỉ định host IP** như `127.0.0.1` cho lab local; nếu cần public endpoint, dùng reverse proxy, TLS và access controls được review.
- **Giới hạn cả TCP lẫn UDP**. Đừng nghĩ chỉ HTTP/TCP mới cần firewall; UDP echo, DNS, game server và telemetry có thể bị scan, flood hoặc abuse.
- **Tránh UDP amplification**: không cung cấp service phản hồi tùy ý quy mô lớn cho Internet không xác thực; thiết kế rate limiting/validation.
- **Không dùng `EXPOSE` như security boundary**: Docker network, routing và application listeners quyết định đường truy cập thực.
- **Không tin mỗi `docker port`**: luôn làm health/protocol verification, giám sát log, metrics và error rate.
- **Không để credentials trong log ứng dụng**, URI debug hoặc image; dùng Docker/Compose secrets và nguyên tắc least privilege khi cần.
- **Kiểm tra firewall Docker Engine thực tế**: Docker có thể tạo quy tắc forwarding riêng, nên không mặc định một UFW rule đã chặn được mọi published port.
- **Cân nhắc Engine/Desktop version và network mode** trước khi dựa vào host loopback hoặc IPv6 binding như lớp bảo vệ duy nhất.

Trong production, lưu lại danh sách published port/protocol như một phần của network inventory, review khi image/service thay đổi và thực hiện probe từ đúng phía mạng theo chính sách vận hành.

## 25. Câu hỏi tự kiểm tra

**Câu 1.** `EXPOSE 53/udp` có tự publish UDP cổng 53 trên Docker host không?

*Gợi ý:* Không. `EXPOSE` chỉ là metadata; cần publish tương ứng khi tạo container nếu muốn host truy cập.

**Câu 2.** `-p 15353:53` mặc định công bố giao thức gì?

*Gợi ý:* TCP; cần `-p 15353:53/udp` cho UDP.

**Câu 3.** Vì sao `53/tcp` và `53/udp` phải được xem là hai mapping khác nhau?

*Gợi ý:* Chúng thuộc hai giao thức transport khác nhau; một DNS server có thể cần cả hai.

**Câu 4.** `docker port myapp 9090/udp` in `127.0.0.1:19090`. Điều gì được chứng minh?

*Gợi ý:* Container có UDP mapping từ container port 9090 đến host loopback port 19090; không chứng minh server UDP nhận gói.

**Câu 5.** Tại sao `curl http://127.0.0.1:19090` không phải bài test UDP?

*Gợi ý:* HTTP trên URL đó dùng TCP; cần UDP socket client/protocol phù hợp.

**Câu 6.** Host publish `127.0.0.1:18080:8080/tcp`, server trong container bind `127.0.0.1:8080`. Host có chắc truy cập được không?

*Gợi ý:* Không. Server chỉ lắng nghe loopback của container, forwarding thường đi qua interface container.

**Câu 7.** `docker run -P` chọn host port như thế nào?

*Gợi ý:* Docker tự cấp host ports cho các cổng được EXPOSE/--expose; kiểm tra giá trị thật bằng `docker port`.

**Câu 8.** Có cần publish database cổng 5432 để một container API cùng user-defined bridge gọi được không?

*Gợi ý:* Không. API dùng tên service/địa chỉ container và container port nếu network cho phép.

**Câu 9.** Lệnh `docker port` báo mapping nhưng UDP client timeout. Nên kiểm tra gì trước?

*Gợi ý:* Đúng protocol, UDP server listener, log nhận datagram, firewall, địa chỉ bind và đường phản hồi.

**Câu 10.** Vì sao `-p 8080:80` có thể nguy hiểm hơn `-p 127.0.0.1:8080:80` trong lab?

*Gợi ý:* Không chỉ định host IP thường publish trên nhiều/all host interfaces, có khả năng bị client ngoài truy cập.

**Câu 11.** Bạn chạy Docker CLI trên laptop nhưng context trỏ tới remote server. `-p 127.0.0.1:18080:8080` mở port ở máy nào?

*Gợi ý:* Trên host của remote Docker Engine; không tự mở/tunnel về laptop.

**Câu 12.** `--network host` có phù hợp để dùng `docker port` quan sát host→container NAT mapping không?

*Gợi ý:* Không. Host mode không có port mapping bridge theo cơ chế đó; `-p` bị bỏ qua.

## 26. Checklist trước khi xác nhận cổng được công bố đúng

- [ ] Đúng Docker context/Engine và runtime mode?
- [ ] Đúng container và image version đã chạy?
- [ ] Server thực sự listen ở container port được cấu hình?
- [ ] Listener bind interface có thể nhận traffic từ client dự kiến?
- [ ] `-p` có **đúng protocol** `/tcp` hoặc `/udp`?
- [ ] Host IP/host port có đúng và chưa bị service khác chiếm?
- [ ] Đã đối chiếu `docker port CONTAINER PRIVATE_PORT/PROTO` với `docker inspect`?
- [ ] Nếu dùng `-P`, đã tra host port động và đánh giá phạm vi host interface?
- [ ] Với Compose, `ports.protocol`/`host_ip`/`published`/`target` có đúng?
- [ ] Client đang ở host, browser, container khác hay remote machine? Có dùng đúng endpoint không?
- [ ] Đã kiểm tra thực bằng TCP request hoặc UDP datagram/response thay vì chỉ đọc mapping?
- [ ] Đã đánh giá firewall, IPv4/IPv6, Docker Desktop, remote context và network driver?
- [ ] Không publish database/management port khi chỉ dùng nội bộ?
- [ ] Có log, health/protocol check và kế hoạch thay container khi cấu hình mapping cần đổi?

## 27. Tổng kết

**Công bố cổng bằng Docker là một ánh xạ có cả số cổng và giao thức.** TCP và UDP không thể thay thế nhau; `docker run -p` mặc định dùng TCP, còn UDP phải được khai báo tường minh bằng `/udp`. Lệnh `docker port` là công cụ phù hợp để xác minh **Docker Engine đã công bố những cổng/protocol nào và trên host IP/port nào**.

Để kết luận ứng dụng thật sự truy cập được, hãy đi hết chuỗi: **Dockerfile EXPOSE (metadata) → process listen → container được tạo với mapping → `docker port`/`inspect` → client test đúng TCP hoặc UDP → logs/health**. Khi có lỗi, phân biệt host bind address với server bind address, host port với container port, localhost của host với localhost của container và Docker Engine local với remote.

Hiểu rõ các ranh giới này giúp triển khai an toàn hơn, tránh mở port ngoài ý muốn, chẩn đoán đúng TCP/UDP và phối hợp Docker Engine, BuildKit, Compose trong môi trường phát triển lẫn vận hành.

## Tài liệu tham khảo chính thức

- [Docker Docs — docker container port](https://docs.docker.com/reference/cli/docker/container/port/): cú pháp và cách đọc port mapping theo `PRIVATE_PORT/PROTO`.
- [Docker Docs — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): NAT, host IP, IPv4/IPv6, bridge gateway modes và lưu ý bảo mật localhost.
- [Docker Docs — Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): `-p`, `-P` và host port được chọn tự động.
- [Docker Docs — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--publish`, `--expose` và mạng container.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `EXPOSE` cho TCP/UDP.
- [Docker Docs — Docker networking overview](https://docs.docker.com/engine/network/): kết nối container, drivers và published ports.
- [Docker Docs — Compose services/ports](https://docs.docker.com/reference/compose-file/services/): `ports` dạng ngắn/dài và protocol, `expose`, network mode.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): service DNS và khác biệt host port/container port.
- [Docker Docs — Host network driver](https://docs.docker.com/engine/network/drivers/host/): trường hợp `-p` không áp dụng.
