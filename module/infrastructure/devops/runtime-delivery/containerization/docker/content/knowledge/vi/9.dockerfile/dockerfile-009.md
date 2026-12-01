# EXPOSE mô tả cổng nhưng không tự công bố cổng ra máy chủ

Khi đóng gói một ứng dụng HTTP trong Dockerfile, ta thường thấy `EXPOSE 80` hoặc `EXPOSE 8080`. Người mới học dễ hiểu nhầm rằng chỉ thị đó làm ứng dụng có thể truy cập ngay từ máy chủ bằng `http://localhost:8080`. **Thực tế, `EXPOSE` chỉ công bố thông tin về cổng mà image dự kiến sử dụng; nó không tạo ánh xạ cổng từ container ra host**. Để truy cập ứng dụng qua cổng của host, cần cấu hình **publish port** khi chạy container, ví dụ `docker run -p 8080:8000`, hoặc thuộc tính `ports` trong Docker Compose.

Bài thuộc chương **Dockerfile** của module Docker, liên hệ trực tiếp với kiến trúc Docker Engine, network namespace, image metadata, Docker Compose và vận hành dịch vụ an toàn. Hiểu đúng EXPOSE giúp đọc Dockerfile, kiểm tra container không truy cập được, thiết kế mạng nội bộ và tránh vô tình đưa một service quản trị ra Internet.

> **Phạm vi:** Các ví dụ xây dựng một HTTP server nhỏ trong **Linux container** với Docker Engine hoặc Docker Desktop. Người học thực hành trên máy được phép sử dụng Docker, dùng cổng host còn trống và không đưa dịch vụ thử nghiệm ra mạng công cộng.

## 1. Kết quả cần nắm vững

Sau khi học, bạn có thể:

1. Giải thích `EXPOSE` được lưu ở đâu và **không** thực hiện những việc gì.
2. Phân biệt **cổng lắng nghe trong container**, **cổng host được publish** và **cổng được khai báo trong image**.
3. Dùng `docker run -p` và `docker run -P` đúng ngữ nghĩa, kể cả TCP/UDP và IP được bind.
4. Chứng minh container trong cùng Docker network có thể kết nối qua cổng nội bộ **không cần publish** và thậm chí không cần EXPOSE.
5. Kiểm tra bằng `docker ps`, `docker port`, `docker inspect` và xử lý các lỗi mạng phổ biến.
6. Phân biệt `EXPOSE` với `expose` / `ports` của Docker Compose, gắn với yêu cầu bảo mật khi triển khai.

## 2. Ba khái niệm phải phân biệt

Một ứng dụng chạy trong container thuộc **network namespace** của container. Nó có thể mở socket lắng nghe trên một địa chỉ IP và cổng của namespace đó. Docker có thể tạo ánh xạ từ địa chỉ/cổng của **host** sang địa chỉ/cổng của container thông qua cấu hình mạng.

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Ứng dụng lắng nghe** | HTTP server bind `0.0.0.0:8000` *bên trong container* | Có tiến trình thực sự mở socket tại cổng 8000 |
| **Dockerfile EXPOSE** | `EXPOSE 8000/tcp` | Ghi metadata: image dự kiến dùng cổng 8000 qua TCP |
| **Publish port** | `docker run -p 127.0.0.1:8080:8000` | Yêu cầu Docker chuyển lưu lượng từ **host loopback 8080** đến **cổng 8000 của container** |

```mermaid
flowchart LR
    B["Trình duyệt trên host<br/>127.0.0.1:8080"] -->|"Publish bằng -p"| H["Host port 8080"]
    H -->|"Docker port forwarding"| C["Container port 8000<br/>HTTP server đang lắng nghe"]
    E["Dockerfile<br/>EXPOSE 8000/tcp"] -.->|"Chỉ lưu metadata<br/>không tạo đường kết nối"| C
    P["Container khác<br/>cùng Docker network"] -->|"Gọi trực tiếp :8000<br/>không cần -p"| C
```

**Hai điều độc lập:** Có `EXPOSE` nhưng không có server lắng nghe thì không có dịch vụ hoạt động. Có server lắng nghe nhưng không có `EXPOSE` vẫn có thể truy cập qua mạng Docker hoặc qua cổng được publish đúng cách.

## 3. EXPOSE thực sự làm gì?

Cú pháp Dockerfile:

```dockerfile
EXPOSE 8000
EXPOSE 8000/tcp
EXPOSE 5353/udp
EXPOSE 53/tcp 53/udp
```

- `EXPOSE 8000` mặc định chỉ định giao thức **TCP**, tương đương `EXPOSE 8000/tcp`.
- Để mô tả dịch vụ dùng UDP, viết tường minh `/udp`. Có thể khai báo cùng số cổng với hai giao thức, chẳng hạn `53/tcp` và `53/udp`.
- Có thể khai báo nhiều cổng trong Dockerfile, theo từng dòng hoặc trong cùng chỉ thị.
- EXPOSE là **metadata của image**, có thể đọc qua `docker image inspect` ở trường `.Config.ExposedPorts`.
- EXPOSE không tạo listener, không sửa chương trình `CMD`/`ENTRYPOINT`, không mở firewall của host, không cấp quyền mạng và **không tự thêm ánh xạ host → container**.
- Tùy chọn `docker run -P` có thể sử dụng danh sách cổng đã EXPOSE để quyết định những cổng nào được tự publish; do đó EXPOSE vẫn có tác dụng như một **mô tả hợp đồng giao diện mạng** của image.

**Không viết `EXPOSE 8080:8000` trong Dockerfile:** cú pháp `HOST_PORT:CONTAINER_PORT` thuộc lệnh `docker run -p` hoặc cấu hình `ports`, không thuộc EXPOSE. Trong Dockerfile chỉ khai báo cổng dự kiến **bên trong container**.

### 3.1. Vì sao cần EXPOSE nếu nó không mở cổng?

EXPOSE giúp người đọc Dockerfile biết dịch vụ dự kiến dùng giao thức/cổng nào; công cụ và quy trình đóng gói có thể dùng metadata đó để lập tài liệu, kiểm tra hoặc hỗ trợ `-P`. Khi image có nhiều port (HTTP, metrics, debug), cách khai báo tường minh cũng giúp tránh nhầm cổng ứng dụng.

Tuy vậy, đây chỉ là **lời mô tả**, không phải một cơ chế kiểm chứng tự động. Docker không ngăn ứng dụng chạy trên cổng khác số được EXPOSE, cũng không bảo đảm một cổng EXPOSE có tiến trình lắng nghe. Metadata sai có thể làm `-P` publish nhầm cổng.

### 3.2. EXPOSE không có nghĩa “các container khác mới được kết nối”

Trên mạng bridge do người dùng tạo, các container cùng mạng thường có thể kết nối đến các cổng mà tiến trình ở container đích **thực sự lắng nghe trên địa chỉ có thể truy cập**, bất kể Dockerfile có EXPOSE hay không. Docker network kiểm soát khả năng kết nối ở mức mạng; EXPOSE **không phải quy tắc firewall hay danh sách cho phép**.

Kết nối từ container A tới B cũng không cần publish cổng B ra host. Vì vậy, cổng dùng để service nội bộ giao tiếp với nhau và cổng mở cho host/người dùng bên ngoài là hai quyết định khác nhau.

## 4. Thực hành 1 — EXPOSE nhưng chưa publish ra host

Thực hành tạo một HTTP server có nội dung cố định để dễ quan sát. Trong **thư mục riêng, trống** trên máy đang chạy Docker CLI, tạo file `Dockerfile` như sau:

```dockerfile
FROM python:3.12-alpine

WORKDIR /site
RUN printf 'Hello from EXPOSE demo\n' > index.html

# Cổng ứng dụng dự kiến sử dụng (TCP)
EXPOSE 8000/tcp

# HTTP server lắng nghe trên mọi interface TRONG container
CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
```

Build image:

```bash
docker build -t expose-lab:1 .
docker image inspect --format '{{json .Config.ExposedPorts}}' expose-lab:1
```

Đầu ra về `ExposedPorts` thường tương tự:

```json
{"8000/tcp":{}}
```

Tiếp theo, chạy **không có `-p`**:

```bash
docker run -d --name expose-lab-unpublished expose-lab:1
docker ps --filter name=expose-lab-unpublished
docker port expose-lab-unpublished
```

`docker ps` có thể hiển thị cột `PORTS` là `8000/tcp`, cho biết cổng được khai báo nhưng **chưa có ánh xạ ra host**. `docker port expose-lab-unpublished` sẽ không liệt kê ánh xạ host nào (một số phiên bản CLI có thể in thông báo hoặc mã thoát khác khi không có cổng được publish).

Quan sát cấu hình container:

```bash
docker inspect --format '{{json .Config.ExposedPorts}}' expose-lab-unpublished
docker inspect --format '{{json .NetworkSettings.Ports}}' expose-lab-unpublished
```

Trong `NetworkSettings.Ports`, một port chưa được publish có thể có giá trị `null` hoặc không có entry ánh xạ host. Điều này khác với `Config.ExposedPorts` vốn chỉ thể hiện cổng được khai báo.

**Kết luận thí nghiệm:** image có EXPOSE và container có HTTP server chạy, nhưng chưa có đường ánh xạ cổng từ host. Nếu trên host tình cờ đã có dịch vụ khác lắng nghe cổng 8000, `curl localhost:8000` có thể trả kết quả của **dịch vụ khác**, không chứng minh Docker đã publish cổng.

## 5. Thực hành 2 — Publish cổng bằng -p

Tạo một container khác, lần này yêu cầu Docker publish cổng host 8080 tới cổng container 8000:

```bash
docker run -d --name expose-lab-published \
  -p 127.0.0.1:8080:8000 \
  expose-lab:1

docker ps --filter name=expose-lab-published
docker port expose-lab-published
curl http://127.0.0.1:8080/
```

Kết quả HTTP dự kiến:

```text
Hello from EXPOSE demo
```

Lệnh `docker port` sẽ chỉ ra liên kết giữa host IP/port và container port, ví dụ `8000/tcp -> 127.0.0.1:8080`. Đây mới là bằng chứng **publish port**, khác với dòng `8000/tcp` đơn thuần ở cột PORTS.

### 5.1. Đọc đúng cú pháp -p

```text
-p HOST_PORT:CONTAINER_PORT
-p HOST_IP:HOST_PORT:CONTAINER_PORT
-p HOST_IP:HOST_PORT:CONTAINER_PORT/PROTOCOL
```

| Lệnh minh họa | Ý nghĩa |
| --- | --- |
| `-p 8080:8000` | Publish TCP 8000 của container ra host 8080, dùng địa chỉ bind mặc định của Docker |
| `-p 127.0.0.1:8080:8000` | Chỉ publish trên loopback IPv4 của host (cấu hình thường phù hợp cho bài lab local) |
| `-p 192.0.2.10:8080:8000` | Bind vào một IP host cụ thể, chỉ khi IP thực sự thuộc host và được Docker/network hỗ trợ |
| `-p 5353:53/udp` | Publish UDP 53 của container ra UDP 5353 của host |
| `-p 5353:53/tcp` | Publish TCP 53 của container ra TCP 5353 của host |

`-p 8080:8000` thường bind tới **các địa chỉ host** theo mặc định daemon/network (thường bao gồm `0.0.0.0`, và có thể cả IPv6). Điều này có thể khiến cổng truy cập được từ máy khác, tùy firewall, routing, Docker Desktop và cấu hình mạng. **Không dùng dạng bind mọi interface cho một service nội bộ khi chưa có chủ đích công bố nó.**

`127.0.0.1` ở **phía host** khác với `127.0.0.1` mà tiến trình bind **bên trong container**. Trong ví dụ, HTTP server bind `0.0.0.0:8000` trong container để có thể nhận lưu lượng chuyển tiếp từ Docker.

### 5.2. Không cần EXPOSE để dùng -p

Lệnh `docker run -p` có thể publish một cổng **ngay cả khi image không có EXPOSE tương ứng**. Điều kiện thực tế là tiến trình bên trong container phải lắng nghe đúng địa chỉ/cổng/giao thức và quy tắc mạng, firewall cho phép.

Ngược lại, `EXPOSE 8000` vẫn không thể khiến một ứng dụng chỉ lắng nghe `127.0.0.1:8000` trong container tự nhiên trở nên truy cập được qua mạng bridge. Docker có thể tạo ánh xạ đúng nhưng kết nối đến địa chỉ mạng của container vẫn không gặp socket đang lắng nghe trên loopback nội bộ. Khi gặp lỗi, hãy kiểm tra **địa chỉ bind của ứng dụng**, không chỉ kiểm tra EXPOSE và -p.

### 5.3. Host port trùng không phải do EXPOSE

Nhiều container có thể dùng cùng **cổng 8000 bên trong container** vì mỗi container có network namespace riêng. Nhưng hai container không thể đồng thời publish cùng **host IP + host port + giao thức** theo một kiểu ánh xạ xung đột.

Ví dụ, nếu đã có container dùng `127.0.0.1:8080/tcp`, việc tạo thêm ánh xạ y hệt có thể thất bại với thông báo kiểu `port is already allocated`. Thử host port khác như `8081`, hoặc dừng đúng service đang chiếm cổng sau khi xác nhận được quyền.

## 6. -P: Tự publish các cổng đã EXPOSE

Docker CLI phân biệt **`-p` (chữ thường)** và **`-P` (chữ hoa)**:

| Tùy chọn | Cơ chế | Khi phù hợp |
| --- | --- | --- |
| `-p 8080:8000` | Ánh xạ host port đã chọn tới cổng container | Cần port host dự đoán được |
| `-p 127.0.0.1:8080:8000` | Như trên nhưng hạn chế địa chỉ host được bind | Thực hành hoặc dịch vụ local |
| `-P` / `--publish-all` | Tự chọn host port cho các cổng image khai báo bằng EXPOSE và các cổng được chỉ định bằng `--expose` | Khởi chạy nhanh khi không cần chọn trước host port |
| Không có `-p/-P` | Không yêu cầu Docker publish cổng từ container ra host | Service nội bộ trên Docker network |

Thực hành:

```bash
docker run -d --name expose-lab-auto -P expose-lab:1
docker port expose-lab-auto
docker port expose-lab-auto 8000/tcp
```

Đầu ra ví dụ (port thực tế do Docker chọn):

```text
0.0.0.0:49183
```

Tùy phiên bản Docker, `docker port` có thể liệt kê một hoặc nhiều địa chỉ IPv4/IPv6. **Không hardcode 49183**: Docker chọn cổng khả dụng cho từng lần tạo container, có thể đổi khi xóa/tạo lại.

Điểm quan trọng: **`-P` mới dùng metadata EXPOSE để quyết định cổng tự publish**; bản thân chỉ thị EXPOSE không tạo mapping. Nếu image không có khai báo cổng nào và không có `--expose` khi chạy, `-P` không có cổng tương ứng để publish.

Trong môi trường cần giới hạn người truy cập, sử dụng `-P` có thể không phù hợp vì Docker sẽ bind port theo mặc định mạng/daemon. Ưu tiên `-p 127.0.0.1:HOST:CONTAINER` cho ví dụ truy cập local, hoặc cấu hình network/gateway theo chính sách triển khai.

## 7. Container-to-container: không cần publish cổng

Để kiểm tra đường mạng **nội bộ**, kết nối container không publish từ mục 4 vào một user-defined bridge network:

```bash
docker network create expose-lab-net
docker network connect expose-lab-net expose-lab-unpublished
```

Trên cùng mạng `expose-lab-net`, tạo một container công cụ BusyBox tạm thời:

```bash
docker run --rm --network expose-lab-net busybox:1.36 \
  wget -qO- http://expose-lab-unpublished:8000/
```

Kết quả dự kiến vẫn là `Hello from EXPOSE demo`. Điều này **không mâu thuẫn** với việc host chưa có publish port:

- Container gọi đến tên `expose-lab-unpublished` thông qua DNS tích hợp trên **user-defined Docker network**.
- HTTP server ở container đích thực sự lắng nghe cổng 8000 của network namespace.
- Kết nối đi trong Docker network; không cần có host port `8080`.
- EXPOSE không phải quy tắc allowlist. Nếu xóa `EXPOSE 8000` khỏi Dockerfile, build lại image và chạy cùng cấu hình mạng, kết nối service-to-service vẫn có thể hoạt động.

```mermaid
flowchart TD
    A["Host bên ngoài Docker network"] -->|"Muốn vào qua host: cần publish, route hoặc giải pháp mạng được cấu hình"| B["Host / Docker networking"]
    B -.-> C["Container web:8000"]
    D["Container client cùng bridge network"] -->|"http://web:8000<br/>không cần -p"| C
    E["EXPOSE 8000"] -.->|"Chỉ ghi metadata"| C
```

Không suy rằng mọi container trên mọi network đều kết nối được: khác network, chính sách cô lập, firewall, runtime rootless hoặc overlay/driver khác có thể hạn chế truy cập. Với Docker Compose, các service trong cùng network mặc định có thể dùng **tên service** để kết nối với nhau.

## 8. Docker Compose: expose khác ports

Docker Compose có hai thuộc tính trông gần giống nhau nhưng vai trò khác nhau:

| Trong `compose.yaml` | Ý nghĩa | Tạo host port? |
| --- | --- | --- |
| `expose: ["8000"]` | Mô tả cổng dành cho kết nối nội bộ của service; không publish ra host | **Không** |
| `ports: ["8080:8000"]` | Publish host port 8080 tới container port 8000 | **Có** |
| `ports: ["127.0.0.1:8080:8000"]` | Publish trên loopback host | **Có, với IP bind đã chỉ định** |

Một ví dụ cấu hình:

```yaml
services:
  web:
    build: .
    expose:
      - "8000"
    ports:
      - "127.0.0.1:8080:8000"
```

Thư mục Compose cần chứa Dockerfile Python ở mục 4. Có thể dùng:

```bash
docker compose up -d --build
docker compose ps
curl http://127.0.0.1:8080/
docker compose down
```

Trong ví dụ trên, `ports` mới là nơi khai báo host port; `expose` chỉ mô tả cổng nội bộ. Trên mạng mặc định do Compose tạo, container service khác có thể gọi `http://web:8000` ngay cả khi xóa `expose`; điều kiện là ứng dụng đang lắng nghe và chúng thuộc mạng cho phép kết nối.

**Phân biệt Dockerfile và Compose:** Dockerfile `EXPOSE 8000` nói image dự kiến dùng cổng nào; Compose `expose` mô tả cổng nội bộ ở mức service; còn Compose `ports` mới yêu cầu publish cổng. Nếu đã có `ports`, không bắt buộc phải thêm EXPOSE để publishing hoạt động.

## 9. Kiểm tra từ metadata đến kết nối thực tế

Một quy trình xử lý sự cố hiệu quả cần kiểm tra **theo từng lớp**, không chỉ thấy EXPOSE trong Dockerfile:

```mermaid
flowchart TD
    A["Không truy cập được dịch vụ"] --> B{"Ứng dụng đang chạy và lắng nghe đúng cổng?"}
    B -->|"Không"| C["Kiểm tra container logs, command, bind address và lỗi app"]
    B -->|"Có"| D{"Client và server ở cùng Docker network?"}
    D -->|"Có"| E["Kiểm tra DNS service name, IP/port và policy network"]
    D -->|"Client qua host"| F{"Có publish port?"}
    F -->|"Không"| G["Thêm -p hoặc Compose ports rồi tạo lại container"]
    F -->|"Có"| H["Kiểm tra host IP:port, firewall, Docker Desktop và route"]
```

### 9.1. Những lệnh đọc trạng thái hữu ích

```bash
# Metadata trên image: cổng mà image công bố
docker image inspect --format '{{json .Config.ExposedPorts}}' expose-lab:1

# Xem container, trạng thái và ánh xạ cổng
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'

# Xem mapping cụ thể của một container
docker port expose-lab-published
docker inspect --format '{{json .NetworkSettings.Ports}}' expose-lab-published

# Xem nhật ký của HTTP server
docker logs --tail 30 expose-lab-published

# Xem network mà container đã kết nối
docker inspect --format '{{json .NetworkSettings.Networks}}' expose-lab-published
```

**Đọc kết quả đúng cách:**

- `.Config.ExposedPorts` hiện `8000/tcp` chỉ xác nhận metadata.
- `.NetworkSettings.Ports` có `HostIp` và `HostPort` mới phản ánh mapping Docker đang có.
- `docker ps` hiển thị `8000/tcp` không đủ để kết luận đã publish. Cột có dạng `127.0.0.1:8080->8000/tcp` mới nói về mapping host.
- `docker logs` giúp thấy ứng dụng đã khởi động hay crash; `docker port` không chứng minh tiến trình có listener và không chứng minh ứng dụng đã sẵn sàng.

### 9.2. Bảng sự cố điển hình

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Có `EXPOSE 8000` nhưng `localhost:8000` không truy cập được | Không publish port, hoặc host không dùng cổng 8000 | `docker port`, `docker ps` |
| `docker ps` chỉ hiển thị `8000/tcp` | Container có metadata EXPOSE nhưng không có host mapping | Dùng `-p` hoặc Compose `ports` khi thật sự cần |
| Có `-p 8080:8000` nhưng kết nối thất bại | Server không chạy, bind `127.0.0.1` trong container, hoặc service chạy cổng khác | Kiểm tra log, cấu hình ứng dụng, listener và `NetworkSettings.Ports` |
| Lỗi `port is already allocated` | Host IP/port/protocol đã được dùng | Chọn host port khác hoặc xử lý xung đột đã xác định |
| Kết nối từ host được nhưng từ máy khác thất bại | Bind loopback, firewall, routing hoặc Docker Desktop/network policy | Kiểm tra `HostIp`, firewall, đường mạng và quy tắc truy cập |
| Dùng `-P` nhưng không biết cổng host | Docker tự chọn host port | Dùng `docker port CONTAINER` để tra cứu |
| Dùng `-P` nhưng publish sai cổng | EXPOSE không trùng cổng ứng dụng đang nghe | Kiểm tra `Config.ExposedPorts` và cấu hình server |
| Container A không gọi được container B bằng tên | Hai container không ở chung user-defined network hoặc dùng sai tên DNS | `docker network inspect`, kiểm tra network, tên service/container |
| UDP không hoạt động dù đã `EXPOSE 53/udp` | Chưa publish `/udp`, firewall UDP hoặc chương trình không nghe UDP | Kiểm tra mapping `-p .../udp`, giao thức và listener |
| Thêm `-p` trong Dockerfile nhưng build lỗi | Nhầm CLI runtime flag với Dockerfile instruction | Dùng EXPOSE trong Dockerfile, `-p` khi `docker run` hoặc Compose `ports` |

### 9.3. Vì sao thay đổi -p thường cần tạo lại container?

Mapping port là một phần cấu hình networking **khi tạo container**. Nếu container đã được tạo không có publish port, `docker restart` thường vẫn dùng cấu hình cũ. Cách tiêu chuẩn là **xóa và tạo lại container với `-p` thích hợp** (hoặc thay đổi `ports` trong Compose và để Compose tạo lại service).

Khi thay thế container có dữ liệu quan trọng, hãy lưu dữ liệu trên volume/bind mount phù hợp và lập kế hoạch dừng có kiểm soát. Không xóa container production chỉ để thử cổng mà chưa kiểm tra khả năng sao lưu, rollback và ảnh hưởng tới người dùng.

## 10. Bảo mật khi publish cổng

**EXPOSE không phải tường lửa.** Việc *không* viết EXPOSE cũng không ngăn một container khác cùng network truy cập socket đang nghe; ngược lại, chỉ viết EXPOSE không mở mạng ngoài. Chính sách bảo mật cần quyết định **ai được truy cập thông qua network, địa chỉ bind, firewall, reverse proxy và cơ chế xác thực của ứng dụng**.

Một số thực hành khuyến nghị:

- Với bài lab, ưu tiên `-p 127.0.0.1:8080:8000`, không publish mọi interface nếu không cần. Cần chú ý đặc tính cấu hình/version Docker Engine và network; loopback binding không thay thế toàn bộ kiểm soát firewall.
- Với database, queue admin UI hoặc metrics endpoint chỉ dành cho service nội bộ, thường **không cần publish ra host**; đặt chúng trong network riêng và cấu hình policy truy cập giữa các service.
- Khi thực sự cần nhận lưu lượng từ bên ngoài, đặt reverse proxy/gateway có TLS, xác thực và kiểm soát truy cập trước dịch vụ; không coi việc dùng cổng khó đoán là bảo mật.
- Đặt cấu hình port trong Compose hoặc manifest có quản lý phiên bản để môi trường staging/production nhất quán. Không dựa vào `-P` nếu deploy cần host port ổn định.
- Kiểm tra cả IPv4/IPv6 và Docker Desktop/network host thực tế. Trên một số cấu hình, publish port có thể làm thay đổi đường đi của lưu lượng khác so với giả định của firewall trên host.
- Khi cần cô lập nhiều tenant hoặc workload không tin cậy, kết hợp network policy/segmentation và cơ chế runtime phù hợp; EXPOSE không ngăn được giao tiếp giữa các container có đường mạng tới nhau.

## 11. Checklist thực hành và dọn tài nguyên

### 11.1. Checklist xác nhận cổng

| Bước | Cách kiểm tra | Tiêu chí đúng |
| --- | --- | --- |
| 1. Image | `docker image inspect ...Config.ExposedPorts` | Biết image khai báo cổng/giao thức nào |
| 2. Tiến trình | `docker logs` và kiểm thử trong container/network | Ứng dụng đã chạy và lắng nghe đúng IP/port |
| 3. Mạng nội bộ | `docker network inspect` và gọi từ container cùng network | Các service nội bộ kết nối được khi chính sách cho phép |
| 4. Host mapping | `docker port`, `NetworkSettings.Ports` | Có mapping host IP/port nếu yêu cầu truy cập từ host |
| 5. Truy cập từ host | `curl http://127.0.0.1:8080/` | Đúng ứng dụng và nội dung mong đợi |
| 6. Bảo mật | Kiểm tra địa chỉ bind, firewall và quyền truy cập | Không vô tình công bố service nội bộ ra mạng ngoài |

### 11.2. Dọn các đối tượng của bài lab

Sau khi hoàn thành các bước và xác nhận đây chỉ là những đối tượng **do chính bài tập tạo ra**, dừng/xóa container rồi xóa network:

```bash
docker rm -f expose-lab-unpublished expose-lab-published expose-lab-auto
docker network rm expose-lab-net
docker image rm expose-lab:1
```

Nếu một container không được tạo vì đã bỏ qua thí nghiệm, `docker rm` có thể báo “No such container”; hãy chỉ liệt kê các container hiện có của bài tập. Nếu bạn vừa chạy Docker Compose với tên project khác, hãy dùng `docker compose down` trong đúng thư mục dự án để dọn service của Compose trước khi xóa image. Không dùng `docker system prune` trên host dùng chung để dọn bài này.

## 12. Câu hỏi tự đánh giá

1. Vì sao `EXPOSE 8000` trong Dockerfile **không** khiến trình duyệt trên host truy cập được `http://localhost:8000`?
2. Phân biệt `EXPOSE 8000/tcp`, `-p 8080:8000` và việc HTTP server lắng nghe `0.0.0.0:8000` bên trong container.
3. Nếu image không có EXPOSE, bạn có thể chạy `docker run -p 8080:8000 IMAGE` hay không? Điều kiện còn lại để request thành công là gì?
4. Vì sao hai container cùng user-defined bridge có thể giao tiếp qua `web:8000` mà không cần publish ra host?
5. Khác nhau giữa `docker run -p` và `docker run -P` là gì? Cách nào được dùng khi cần host port ổn định?
6. Một ứng dụng bind `127.0.0.1:8000` bên trong container. Vì sao host mapping có thể đúng nhưng kết nối qua bridge vẫn thất bại?
7. Khi triển khai qua Compose, tại sao `expose` không thay thế được `ports` nếu muốn trình duyệt trên host truy cập?
8. Dùng `-p 8080:8000` trên một máy chủ công cộng có thể mang lại rủi ro gì so với `-p 127.0.0.1:8080:8000`?
9. Có thể kết luận `docker ps` hiển thị `8000/tcp` tức cổng đã publish không? Cần thêm bằng chứng nào?
10. Vì sao thay đổi EXPOSE rồi build lại image không tự đổi mapping của container đã được tạo trước đó?

**Bài tập mở rộng:** Sửa Dockerfile ở mục 4 thành `EXPOSE 9000/tcp` **nhưng giữ server chạy ở cổng 8000**. Build một image mới và thử hai cách: `-p 127.0.0.1:8081:8000` và `-P`. Dự đoán cách nào có thể truy cập HTTP server, cách nào publish sai cổng do metadata không khớp. Giải thích bằng `docker port` và log ứng dụng.

## Tài liệu tham khảo

- [Dockerfile reference — EXPOSE](https://docs.docker.com/reference/dockerfile/#expose): EXPOSE là metadata, TCP/UDP và khác biệt với publish.
- [Docker CLI — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `-p`, `-P` / `--publish-all` và `--expose`.
- [Docker CLI — docker container port](https://docs.docker.com/reference/cli/docker/container/port/): kiểm tra cổng thực sự đã được publish.
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): trường `Config.ExposedPorts`, `NetworkSettings.Ports`.
- [Docker Docs — Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): phân biệt exposing và publishing với ví dụ mạng.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): đường mạng nội bộ và port publishing.
- [Docker Compose file reference — services](https://docs.docker.com/reference/compose-file/services/): `expose` và `ports` trong Compose.
