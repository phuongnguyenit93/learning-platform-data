# Công bố cổng bằng -p và -P

## 1. Tại sao container chạy được nhưng trình duyệt trên host không vào được?

Một container web có thể đã chạy thành công, tiến trình HTTP đã lắng nghe trên cổng `80` **bên trong container**, nhưng mở `http://localhost:80` trên máy người dùng vẫn không thấy ứng dụng. Lý do phổ biến: container sử dụng **network namespace riêng** và cổng bên trong container **chưa được publish** ra một địa chỉ/cổng của Docker host.

Docker cung cấp hai cách công bố cổng thông dụng khi tạo container:

```bash
# Chọn host port 8080 và chuyển tới container port 80 (TCP).
docker run -d --name demo-web -p 8080:80 nginx:alpine

# Để Docker tự cấp host port cho các cổng mà image khai báo EXPOSE.
docker run -d --name demo-web-auto -P nginx:alpine
```

Đây là ví dụ cú pháp; để thực hành phải dùng tên container chưa tồn tại, host port chưa bị chiếm và Docker Engine được phép thao tác. Nếu chạy lệnh đầu trên Linux Docker Engine thông thường, request tới `http://127.0.0.1:8080` **trên Docker host** thường đến web server ở `:80` của container. Với `-P`, host port được Docker chọn động, nên cần tra cứu thay vì đoán.

Bài thuộc chương **Cổng và kết nối** trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Trong quá trình học Docker Engine, image/container, network, Dockerfile/BuildKit và Compose, bạn cần phân biệt **mở cổng trong image**, **publish trên host** và **kết nối giữa các container**. Cách publish ảnh hưởng trực tiếp đến khả năng truy cập, rủi ro phơi lộ dịch vụ, cấu hình reverse proxy, kiểm thử và chẩn đoán khi vận hành.

Sau bài học, bạn có thể:

1. Giải thích ý nghĩa của **container port**, **host port**, **host IP** và **protocol** trong một port mapping.
2. Dùng `-p`/`--publish` để chỉ định mapping và `-P`/`--publish-all` để publish các cổng được khai báo.
3. Phân biệt `EXPOSE` trong Dockerfile, `--expose` của `docker run` và cơ chế publish thực sự.
4. Chọn binding `127.0.0.1` để giới hạn truy cập qua loopback trong tình huống phù hợp, thay vì vô tình publish trên mọi interface.
5. Xem mapping thực tế bằng `docker ps`, `docker port` và `docker inspect`.
6. Hiểu vì sao `-p` không thay thế Docker DNS/network chung, không tự sửa ứng dụng chỉ bind loopback và không tạo firewall/authentication.
7. Khai báo tương đương bằng `ports` trong Compose và phân biệt với `expose`.
8. Chẩn đoán lỗi port đã bị chiếm, địa chỉ sai, cổng sai, sai giao thức hoặc container không sẵn sàng.

> **Phạm vi:** Ví dụ chủ yếu dành cho Docker Engine chạy **Linux containers**, network `bridge` và Docker Compose v2. Chi tiết IPv6, rootless Docker, Docker Desktop và host network tùy phiên bản/driver/nền tảng. Không thử publish port production hay tắt firewall để hoàn thành bài lab.

## 2. Mô hình chuyển tiếp: host IP:port → container IP:port

Khi bạn chạy:

```bash
docker run -d --name demo-web \
  -p 127.0.0.1:8080:80/tcp \
  nginx:alpine
```

ý định của mapping là:

```mermaid
flowchart LR
    Browser["Client trên Docker host\n127.0.0.1:8080"] --> Bind["Host binding\n127.0.0.1:8080/TCP"]
    Bind --> Forward["Docker port publishing\nNAT/forwarding theo driver"]
    Forward --> Container["Container web\nIP nội bộ:80/TCP"]
    Container --> App["Nginx lắng nghe\ncontainer port 80"]
```

Mỗi phần đóng vai trò khác nhau:

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Host IP** | `127.0.0.1` | Địa chỉ thuộc **Docker host** mà publishing được ràng buộc |
| **Host port** | `8080` | Cổng ở phía Docker host mà client gọi đến |
| **Container IP** | Ví dụ địa chỉ của container trên bridge | Địa chỉ mạng do Docker cấp cho endpoint container |
| **Container port** | `80` | Cổng tiến trình web lắng nghe **trong container** |
| **Protocol** | `tcp` | Giao thức port binding, khác biệt với `udp` |

Mapping `8080:80` **không sửa** Nginx thành ứng dụng nghe cổng 8080 trong container. Nginx vẫn phục vụ ở cổng 80; Docker cung cấp đường truy cập từ một host endpoint tới cổng đó theo network driver được sử dụng.

### 2.1. Công bố cổng và tự động tìm dịch vụ là hai cơ chế độc lập

Hai container thuộc **cùng user-defined network** thường có thể gọi nhau bằng `http://web:80` nhờ DNS nội bộ mà **không cần `-p`**. Ngược lại, client từ ngoài Docker network thường không có DNS record `web`, nên cần địa chỉ host hoặc reverse proxy/ingress phù hợp.

| Client | URL thích hợp khi web nghe cổng 80 | Điều kiện |
| --- | --- | --- |
| Trên Docker host, mapping `127.0.0.1:8080:80` | `http://127.0.0.1:8080` | Binding tồn tại và container phục vụ |
| Container khác cùng user-defined network | `http://web:80` | Cùng mạng, DNS nhận biết service name và web đang listen |
| Container `client` gọi `localhost:8080` | Không phải đường đến web theo mặc định | `localhost` là network namespace của chính client |
| Máy ở mạng ngoài Docker host | `http://HOST_IP:HOST_PORT` nếu có binding/routing cho phép | Host IP, firewall, platform/network policy và cơ chế expose phù hợp |

`EXPOSE`, `-p` và Docker DNS **không thay thế cho nhau**. Một URL cũng phải dùng đúng giao thức ứng dụng: HTTP khác HTTPS, TCP khác UDP.

### 2.2. Port publishing không đồng nghĩa mọi truy cập đều thành công

Ngoài mapping, kết nối thành công cần:

- Process trong container thực sự lắng nghe **container port** được khai báo.
- Listener bind interface phù hợp để nhận request qua container network interface, không chỉ `127.0.0.1` nội bộ.
- Client có đường mạng tới **host IP** đã bind hoặc tới cùng Docker network.
- Firewall, network policy và Docker daemon/driver cho phép.
- Ứng dụng đã sẵn sàng, không bị crash loop, timeout, TLS/auth sai hoặc thiếu dependency.

Do đó, thông báo Docker đã publish port **không tự chứng minh** ứng dụng trả HTTP 200 hay đã sẵn sàng xử lý nghiệp vụ.

## 3. Cú pháp `-p` / `--publish` chi tiết

Cú pháp phổ biến:

```text
-p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]
-p [HOST_IP::]CONTAINER_PORT[/PROTOCOL]
-p CONTAINER_PORT[/PROTOCOL]
--publish ...  # Dạng dài của -p
```

Đây là mô tả các dạng thường dùng, không phải parser grammar đầy đủ cho mọi phiên bản Docker. Ở dạng không chỉ định host port, Docker tự chọn một host port khả dụng; không phải các lệnh đều chọn cùng số cổng.

### 3.1. Chỉ định host port và container port

```bash
docker run -d \
  --name ports-lesson-web \
  -p 8080:80 \
  nginx:alpine
```

Thông thường `-p 8080:80` ánh xạ cổng **8080/TCP của host** sang **80/TCP trong container**. Nếu không chỉ định host IP, binding mặc định thường áp dụng trên các host addresses mà network/daemon hỗ trợ, có thể gồm `0.0.0.0` và IPv6. Vì lý do bảo mật, **không mặc định hiểu `-p 8080:80` là chỉ localhost**.

### 3.2. Bind rõ địa chỉ host

```bash
# Chỉ yêu cầu IPv4 loopback của Docker host.
docker run -d \
  --name ports-lesson-local \
  -p 127.0.0.1:8080:80 \
  nginx:alpine

# Chỉ yêu cầu một địa chỉ IPv4 có thật trên host.
docker run -d \
  --name ports-lesson-private \
  -p 192.0.2.10:8080:80 \
  nginx:alpine
```

`192.0.2.10` là địa chỉ **minh họa dành cho tài liệu**, không phải IP có thật cần dùng trong lab. Một lệnh bind địa chỉ không thuộc host, hoặc bị hạn chế bởi driver, có thể lỗi. Trên hệ thống thực tế, hãy dùng địa chỉ được quản trị cấp và kiểm chứng bằng network config của Docker host.

`127.0.0.1` thường dùng để giới hạn endpoint cho client **trên chính Docker host**. Tuy vậy, không coi loopback binding là cơ chế bảo vệ duy nhất: Docker Desktop, phiên bản Engine, network routing hoặc cài đặt đặc biệt có thể ảnh hưởng mức độ tiếp cận; kiểm tra thực tế và firewall/policy theo môi trường.

### 3.3. Để Docker chọn host port động

```bash
# Không nêu host port: yêu cầu Docker cấp một host port khả dụng.
docker run -d \
  --name ports-lesson-dynamic \
  -p 80 \
  nginx:alpine
```

Sau đó tra cứu:

```bash
docker port ports-lesson-dynamic 80/tcp
```

Output có thể giống `0.0.0.0:49153`, nhưng **số 49153 chỉ minh họa**. Không hard-code một số cổng đoán trước khi dùng `-p 80` hay `-P`; lấy giá trị thực từ Docker.

Một số cấu hình Docker cũng cho phép dạng `-p 127.0.0.1::80` để Docker chọn host port nhưng ràng buộc địa chỉ host. Cần kiểm tra `docker run --help`/phiên bản nếu dùng biến thể cú pháp này; trong quy trình dễ audit, hãy dùng một port đã cấp rõ hoặc xác minh kết quả `docker port`.

### 3.4. Cổng TCP và UDP phải phân biệt

```bash
# TCP được ngầm hiểu khi không nêu protocol.
docker run -d --name ports-lesson-tcp \
  -p 8080:80/tcp nginx:alpine

# Chỉ minh họa mapping UDP cho ứng dụng thực sự dùng UDP.
docker run -d --name ports-lesson-udp \
  -p 127.0.0.1:5353:53/udp SOME_UDP_SERVER_IMAGE
```

Ví dụ UDP có `SOME_UDP_SERVER_IMAGE` là placeholder, **không thực thi nguyên văn**. `-p 5353:53/udp` chỉ publish UDP; nó không tạo DNS server hay làm một ứng dụng TCP tự lắng nghe UDP. Nếu dịch vụ dùng cả TCP và UDP trên cùng container port, cần mapping đúng **hai giao thức** hoặc giải pháp proxy phù hợp.

### 3.5. IPv6 binding và cách đặt dấu ngoặc

Trên môi trường Engine/driver hỗ trợ IPv6, có thể dùng cú pháp host IPv6 có dấu ngoặc:

```bash
# Minh họa; chỉ chạy nếu Docker host/network hỗ trợ IPv6 publishing.
docker run -d --name ports-lesson-ipv6 \
  -p '[::1]:8080:80' \
  nginx:alpine
```

`[::1]` là IPv6 loopback của Docker host. Đặc điểm IPv6 NAT, userland proxy và cách mapping đến container IPv4/IPv6 khác nhau tùy network driver/daemon. **Không** giả định mọi image/host hỗ trợ IPv6 giống nhau, và không gộp mọi output thành “mở toàn Internet” hoặc “đã an toàn” nếu chưa kiểm tra host network.

## 4. `-P` / `--publish-all`: tự động publish các cổng đã EXPOSE

`-P` (chữ **P hoa**) yêu cầu Docker publish **các cổng mà image/container khai báo là exposed** lên những host port được Docker chọn động. Khác với `-p` (chữ **p thường**), bạn không viết mapping `HOST_PORT:CONTAINER_PORT` cho từng cổng trong lệnh.

```bash
docker run -d \
  --name ports-lesson-auto \
  -P \
  nginx:alpine

docker port ports-lesson-auto
```

Với Nginx image có metadata `EXPOSE 80/tcp`, Docker sẽ chọn host port thích hợp để publish cổng container 80/TCP. Hãy đọc kết quả `docker port` hoặc `docker ps` để biết **host port thật**.

### 4.1. `EXPOSE` trong Dockerfile là metadata, không phải publish

Ví dụ:

```dockerfile
FROM nginx:alpine
EXPOSE 80/tcp
```

`EXPOSE` mô tả port/protocol mà image **dự kiến** phục vụ. Nó không ép chương trình lắng nghe cổng đó, không mở firewall và **không tạo host port mapping chỉ bằng thao tác build**.

Điều này giải thích:

- `EXPOSE 80` nhưng chạy `docker run nginx:alpine` không có `-p`/`-P`: thông thường container không có host port mapping mới.
- `EXPOSE 80` và chạy `docker run -P ...`: Docker cố publish port 80/TCP tới **host port động**.
- Không có `EXPOSE` nhưng dùng `docker run -p 8080:8000 ...`: **vẫn publish được** nếu tiến trình thật sự nghe 8000/TCP trên interface thích hợp.
- Có `EXPOSE 80` nhưng chương trình chỉ nghe 8080: `-P` có thể publish 80 dù không có listener trên 80; không tự suy ứng dụng chạy đúng từ metadata.

### 4.2. `--expose` khi tạo container bổ sung cổng exposed

Ngoài `EXPOSE` khai báo trong Dockerfile, Docker CLI có thể thêm cổng exposed vào cấu hình khi tạo container:

```bash
# Ví dụ cú pháp: --expose bổ sung metadata, -P publish toàn bộ exposed ports.
docker run -d \
  --name ports-lesson-exposed \
  --expose 8000/tcp \
  -P \
  SOME_HTTP_SERVER_IMAGE
```

`SOME_HTTP_SERVER_IMAGE` là placeholder: muốn thực hành cần image có process lắng nghe 8000/TCP. `--expose` một mình **không** mở host port. Mọi image metadata exposed sẵn có cũng có thể được `-P` xét đến, vì `-P` không chỉ quan tâm cổng vừa thêm từ `--expose`.

### 4.3. Bảng so sánh bốn cách

| Cấu hình | Có tạo host port mapping? | Host port được chọn thế nào? | Đối tượng được xét |
| --- | --- | --- | --- |
| `EXPOSE 80` trong Dockerfile | **Không** | Không có | Metadata image |
| `docker run --expose 80 IMAGE` | **Không** | Không có | Exposed-port metadata của container |
| `docker run -p 8080:80 IMAGE` | **Có** | Host port **8080** cố định | Container port **80**, dù image có/không có EXPOSE |
| `docker run -P IMAGE` | **Có**, cho những exposed ports | Docker chọn host port động | Các cổng exposed của image/container |
| `docker run -p 80 IMAGE` | **Có** | Docker chọn host port động | Chỉ container port 80 được nêu trong `-p` |

Nếu một image **không khai báo exposed port nào** và bạn không bổ sung `--expose`, `-P` không có cổng nào để tự publish. Nó **không dò tự động mọi process đang listen** trong container.

### 4.4. `-p` và `-P` có thể cùng xuất hiện

Docker có thể nhận cả `-p` chỉ định mapping và `-P` yêu cầu publish các exposed ports còn lại. Tuy vậy, khi có nhiều mapping chồng lên một container port/protocol, hành vi phụ thuộc cách kết hợp và cấu hình; tránh thiết kế mơ hồ. Trong hướng dẫn CI/CD, hãy ưu tiên **mapping tường minh** cho dịch vụ cần host port ổn định và dùng `-P` chủ yếu cho tình huống thử nghiệm nhiều cổng.

**Điều cần nhớ:** Không dùng `-P` vì nghĩ chữ hoa là “publish port một cách an toàn”. Theo cấu hình mặc định, những host ports được Docker cấp có thể ràng buộc các host interfaces rộng hơn mong muốn. Nếu chỉ muốn truy cập localhost, hãy kiểm soát **host IP binding** thay vì dựa vào random port.

## 5. Kiểm tra mapping thực tế sau khi tạo container

Một lần `docker run` thành công chưa đủ; cần biết **mapping thực tế** do Docker Engine áp dụng.

### 5.1. `docker ps` và cột PORTS

```bash
docker ps

docker ps --filter name=ports-lesson-auto
```

Trong cột `PORTS`, hãy phân biệt hai cách thể hiện:

```text
80/tcp                       # Exposed port, chưa nhất thiết có host binding.
0.0.0.0:49153->80/tcp        # Host port 49153 được publish sang container 80/TCP.
127.0.0.1:8080->80/tcp       # Host loopback port 8080 được publish sang container 80/TCP.
```

Các địa chỉ/port ở bảng là **output mô phỏng**. Một hệ thống có IPv6 cũng có thể hiện binding dạng `[::]:...`. Không suy đoán chắc chắn exposed == published chỉ từ việc có `80/tcp` trong cột.

### 5.2. `docker port` là lệnh tra cứu nhanh

```bash
docker port ports-lesson-auto
docker port ports-lesson-auto 80/tcp

docker port ports-lesson-web 80/tcp
```

`docker port CONTAINER [PRIVATE_PORT[/PROTO]]` cho biết các host bindings cho cổng private đã publish. Tên `ports-lesson-web`/`ports-lesson-auto` là của lab; nếu chưa tạo, lệnh sẽ báo không tìm thấy container.

Đặc biệt khi dùng `-P` hoặc `-p 80`, lấy host port động **bằng output của lệnh này** trước khi gửi request từ bên ngoài.

### 5.3. `docker inspect` xem cấu hình và trạng thái network

```bash
docker inspect --format \
  '{{json .NetworkSettings.Ports}}' \
  ports-lesson-auto

docker inspect --format \
  '{{json .HostConfig.PortBindings}}' \
  ports-lesson-auto

docker image inspect \
  --format '{{json .Config.ExposedPorts}}' \
  nginx:alpine
```

- `.NetworkSettings.Ports`: trạng thái mapping thực tế hoặc cổng exposed được trình bày theo container port/protocol.
- `.HostConfig.PortBindings`: yêu cầu port bindings được lưu trong cấu hình host của container.
- `.Config.ExposedPorts` trong image: những cổng mà image khai báo qua metadata; không phải bằng chứng host publishing.

Nếu cần thông tin về network endpoint/IP, đọc thêm `.NetworkSettings.Networks`. Không dựa vào `.Config.ExposedPorts` để kết luận container có thể được truy cập từ Internet.

## 6. Lab 1: công bố một cổng cố định bằng `-p`

Lab dùng image `nginx:alpine`, một host port dành riêng cho bài học và HTTP request đơn giản. Chỉ chạy trên Docker Engine lab mà bạn được phép tạo container, không dùng tên/port đang phục vụ ứng dụng khác.

### 6.1. Kiểm tra Docker Engine và image

```bash
docker context ls
docker version

docker image pull nginx:alpine

docker image inspect \
  --format '{{json .Config.ExposedPorts}}' \
  nginx:alpine
```

Thông thường metadata có `80/tcp`. Nếu image tag được cập nhật hoặc có khác biệt phiên bản, dựa trên output thật thay vì giả định của tài liệu. Nếu Docker CLI kết nối tới **daemon từ xa**, các port được publish thuộc **Docker host từ xa**, không phải máy laptop chỉ đóng vai trò client.

### 6.2. Publish chỉ trên IPv4 loopback host

```bash
docker run -d --rm \
  --name ports-lab-fixed \
  -p 127.0.0.1:18080:80/tcp \
  nginx:alpine
```

Trong lệnh trên:

- Host `127.0.0.1:18080` là endpoint HTTP phục vụ lab trên Docker host.
- Container nhận request ở port `80/tcp`, là nơi Nginx được cấu hình lắng nghe.
- `--rm` tự xóa **container** sau khi nó dừng, không xóa image.
- Không có `-v`, không gắn volume/đường dẫn host chứa dữ liệu ngoài bài học.

Nếu host port 18080 đã được sử dụng, hãy **chọn port lab trống khác**, đổi đồng bộ lệnh run/curl, hoặc dừng **chỉ container lab** do bạn sở hữu nếu đó là nguồn xung đột. Không dừng ứng dụng khác hoặc chỉnh firewall chỉ để lấy lại một host port.

### 6.3. Xác minh mapping và kết nối từ Docker host

```bash
docker ps --filter name=ports-lab-fixed
docker port ports-lab-fixed 80/tcp

docker inspect --format \
  '{{json .NetworkSettings.Ports}}' \
  ports-lab-fixed
```

Trong môi trường lab chạy Docker CLI **trên chính Docker host**, bạn có thể kiểm tra:

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:18080/
```

Kết quả mong đợi chứa HTML của trang mặc định Nginx. Nếu dùng Docker Desktop, cấu trúc forward giữa desktop host và Linux VM thường cho phép truy cập qua `localhost` với port được publish, nhưng cần xác minh theo phiên bản. Nếu Docker CLI trỏ tới **Docker daemon remote**, `127.0.0.1` trên laptop không trỏ đến loopback của server remote; trong trường hợp này không thể thử bằng localhost trên laptop như trên daemon host.

Đừng suy diễn HTTP hoạt động chỉ từ `docker ps` hiển thị mapping: nếu request lỗi, cần xem container logs và ứng dụng trước khi đổi cổng.

### 6.4. Dừng riêng container lab

```bash
docker stop ports-lab-fixed
```

Sau `docker stop`, `--rm` xóa container này. Host port 18080 được giải phóng, còn image Nginx vẫn được lưu. Không cần chạy `docker system prune` hoặc xóa network để dọn một container lab.

## 7. Lab 2: để Docker cấp host port bằng `-P`

Mục đích: thấy rõ **`-P` chọn port động**, khác `-p 127.0.0.1:18080:80` có port cố định.

### 7.1. Tạo container với publish-all

```bash
docker run -d --rm \
  --name ports-lab-auto \
  -P \
  nginx:alpine
```

Nginx image thường `EXPOSE 80/tcp`, nên Docker có cổng để publish. Trên network/daemon mặc định, host port có thể được ràng buộc rộng, không chỉ loopback. **Chỉ chạy trong môi trường lab được phép mở host ports**, kiểm tra host firewall/network policy và dừng sau bài thử; không dùng `-P` cho dữ liệu nhạy cảm chỉ vì số cổng được cấp ngẫu nhiên.

### 7.2. Tra cứu mapping do Docker thực sự cấp

```bash
docker ps --filter name=ports-lab-auto
docker port ports-lab-auto
docker port ports-lab-auto 80/tcp

docker inspect --format \
  '{{json .NetworkSettings.Ports}}' \
  ports-lab-auto
```

Output có thể giống:

```text
80/tcp -> 0.0.0.0:49155
80/tcp -> [::]:49155
```

Địa chỉ, thứ tự và cổng chỉ **minh họa**. Docker host có thể chỉ hiển thị IPv4, hoặc có IPv6 với một cổng khác tùy cách triển khai. Hãy ghi **host port thật** của máy và truy cập nó, ví dụ nếu kết quả là `49155`:

```bash
# Chỉ chạy nếu port thực tế đã được xác minh là 49155.
curl --fail --silent --show-error \
  http://127.0.0.1:49155/
```

Trên host mạng Docker đang chạy, endpoint loopback thường có thể đến binding `0.0.0.0`. Nếu máy người học chỉ là remote Docker client, cần lưu ý `127.0.0.1` của client và Docker host không giống nhau.

### 7.3. Đừng biến host port động thành cấu hình cố định

Giả sử lần chạy này được Docker cấp 49155; khi bạn dừng/xóa container rồi tạo lại, lần sau có thể được một host port khác. Do đó, `-P` phù hợp cho thử nghiệm nhanh, tích hợp test harness có thể **đọc lại port động**, hoặc môi trường phát triển không yêu cầu URL cố định.

Với một public API cần địa chỉ ổn định, dùng mapping `-p` rõ host port/binding, hoặc đặt reverse proxy/load balancer/ingress phù hợp trước service. Không hard-code output từ một lần `docker port` vào cấu hình release lâu dài.

Dọn đúng container:

```bash
docker stop ports-lab-auto
```

### 7.4. Một container có nhiều EXPOSE ports

Ví dụ image mô tả cả hai cổng:

```dockerfile
FROM alpine:3.21
EXPOSE 8080/tcp
EXPOSE 5353/udp
CMD ["sh", "-c", "sleep 600"]
```

Đây chỉ là **Dockerfile minh họa metadata**, vì process `sleep` không lắng nghe 8080/TCP hay 5353/UDP. Nếu build image này rồi chạy `-P`, Docker có thể cấp host bindings cho hai cổng/protocol dù **không có dịch vụ** nhận kết nối. Hãy phân biệt “publish thành công” với “có listener và request được xử lý”.

## 8. Lab 3: `-p` hoạt động ngay cả khi Dockerfile không `EXPOSE`

Trong thực tế, không phải image nào cũng khai báo `EXPOSE`. Điều này **không cản Docker publish** một container port được truyền tường minh qua `-p`.

### 8.1. Dockerfile HTTP server không khai báo EXPOSE

Tạo một thư mục bài tập riêng và file `Dockerfile`:

```dockerfile
FROM python:3.12-alpine

WORKDIR /srv/site
RUN printf '<h1>Port publishing without EXPOSE</h1>\n' > index.html

# Không có EXPOSE; Python tự mở TCP port 8000 ở runtime.
CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
```

Với base image thông dụng không khai báo sẵn exposed ports, Dockerfile trên tạo web server hoạt động ở `8000/tcp` nhưng không khai báo `EXPOSE 8000`. Nếu base image có metadata exposed khác, cần đọc `docker image inspect` thay vì cho rằng `ExposedPorts` luôn rỗng.

### 8.2. Build image và chạy với mapping tường minh

```bash
# Chạy tại thư mục lab đang có Dockerfile của mục 8.1.
docker build -t ports-lab-python:1.0 .

docker image inspect \
  --format 'exposed={{json .Config.ExposedPorts}}' \
  ports-lab-python:1.0

docker run -d --rm \
  --name ports-lab-python \
  -p 127.0.0.1:18081:8000/tcp \
  ports-lab-python:1.0
```

Trên Docker host tương ứng, kiểm tra:

```bash
docker port ports-lab-python 8000/tcp
curl --fail --silent --show-error http://127.0.0.1:18081/
```

Kết quả mong đợi có `Port publishing without EXPOSE`. Đây là bằng chứng thực nghiệm: **`-p` không yêu cầu trước đó phải có `EXPOSE 8000`**, vì lệnh `docker run` đã chỉ rõ container port cần publish.

### 8.3. Vì sao -P sẽ không tự biết port HTTP của Python?

Trong lab này, image không `EXPOSE 8000`. Nếu chạy:

```bash
# Chỉ chạy trong lab; -P có thể publish các cổng khác được base image EXPOSE.
docker run -d --rm \
  --name ports-lab-python-auto \
  -P ports-lab-python:1.0

docker port ports-lab-python-auto
```

Docker chỉ xem **exposed-port metadata**; nó không dò ngầm tất cả process để phát hiện Python đang nghe 8000. Vì vậy, nếu image và runtime không khai báo 8000 là exposed, sẽ **không có host binding tự động cho 8000**.

Để `-P` có thể publish port ấy, có thể thêm `EXPOSE 8000/tcp` vào Dockerfile rồi build lại, hoặc nêu `--expose 8000/tcp` khi tạo container. Cả hai đều không làm Python bắt đầu lắng nghe; đó là trách nhiệm của `CMD`/ứng dụng.

Dọn đúng đối tượng do bạn tạo:

```bash
docker stop ports-lab-python
docker stop ports-lab-python-auto

docker image rm ports-lab-python:1.0
```

Nếu một trong các container không được tạo do lệnh trước thất bại, `docker stop` có thể báo không thấy container; bỏ qua tên không tồn tại, không động tới ứng dụng ngoài lab.

## 9. Publish port trong Compose: `ports` khác `expose`

Docker Compose cung cấp cấu hình khai báo tương ứng để nhóm dịch vụ có cách chạy nhất quán.

### 9.1. Dùng `ports` với host IP và cổng cố định

Ví dụ `compose.yaml` trong project thử nghiệm riêng:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18082:80"
```

Chạy:

```bash
docker compose config
docker compose up -d
docker compose ps

docker compose port web 80
```

`127.0.0.1:18082:80` trong `ports` tương tự yêu cầu `docker run -p 127.0.0.1:18082:80`: bind host IPv4 loopback port 18082, chuyển tới container 80/TCP.

Kiểm thử trên Docker host phù hợp:

```bash
curl --fail --silent --show-error http://127.0.0.1:18082/
```

Dọn riêng project lab bằng `docker compose down` sau khi xác định đúng project. Không dùng `down -v` vì không cần xóa volume.

### 9.2. Vì sao nên quote chuỗi port mapping trong YAML?

Nên viết:

```yaml
ports:
  - "127.0.0.1:18082:80"
  - "8443:443"
```

Thay vì dựa vào cách YAML parser diễn giải những chuỗi chứa dấu hai chấm. Việc quote làm ý định là **chuỗi port mapping** rõ ràng và giúp tránh khác biệt parser/định dạng.

### 9.3. `expose` không publish cổng ra host

```yaml
services:
  web:
    image: nginx:alpine
    expose:
      - "80"

  probe:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
```

`expose` mô tả những cổng mà service mở **trong phạm vi container/network** và thường được hiểu tương tự exposed port metadata. Nó **không tương đương `ports`** và không tự tạo host binding. Trên Compose user-defined network, `probe` vẫn có thể truy cập `http://web:80` **kể cả khi bạn không viết `expose`**, miễn Nginx đang lắng nghe port 80 và network cho phép.

Thử trong project Compose chỉ chứa hai service trên:

```bash
docker compose up -d
docker compose exec probe wget -qO- http://web:80
docker compose ps
```

Cột `PORTS` có thể ghi `80/tcp` mà **không có dấu `HOST:PORT->`**, tức chưa publish host port.

### 9.4. Compose long syntax cho protocol và host binding

Khi cần tường minh:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        published: "18082"
        host_ip: 127.0.0.1
        protocol: tcp
```

Các trường:

- `target`: **container port**.
- `published`: **host port** (string, ở ví dụ là 18082).
- `host_ip`: địa chỉ **host binding**.
- `protocol`: `tcp` hoặc `udp` theo ứng dụng.

Compose còn có các thuộc tính/mode tùy hệ thống điều phối và phiên bản; không dùng một thuộc tính Swarm/cluster để suy mạng bridge standalone có hành vi tương ứng.

### 9.5. `docker compose run` khác `docker compose up` về host ports

Một điều bất ngờ khi thử một service Compose:

```bash
docker compose run --rm web
```

Theo hành vi thông thường, `docker compose run` dành cho tác vụ one-off **không tự publish service ports** đã định nghĩa trong `ports` trừ khi dùng các tùy chọn tương ứng như `--service-ports` hoặc `-p`. Đó là để tránh xung đột với service đã chạy.

Nếu muốn dùng port mapping khai báo sẵn trong lab, hãy dùng `docker compose up -d` hoặc kiểm tra `docker compose run --service-ports` trong môi trường phù hợp. Không đoán mapping của container one-off chỉ từ `compose.yaml`; hãy dùng `docker ps`/`docker port` để xác minh.

## 10. TCP/UDP, nhiều cổng và các giới hạn của port publishing

### 10.1. Mỗi port/protocol là một mapping có ý nghĩa riêng

Một ứng dụng có HTTP và một endpoint UDP độc lập có thể cần:

```bash
# Ví dụ cú pháp; cần image thực có cả hai listener.
docker run -d \
  -p 127.0.0.1:18080:8080/tcp \
  -p 127.0.0.1:19000:9000/udp \
  SOME_MULTI_PROTOCOL_IMAGE
```

Đây không phải image chạy được nguyên văn. Hai mappings **không** tạo hai listener. TCP/UDP dùng các sockets và semantics riêng; một lệnh HTTP như `curl http://...` không tự kiểm tra được dịch vụ UDP.

`-p 8080:80` tương đương TCP khi không chỉ định protocol. Nếu ứng dụng thực sự phục vụ UDP, hãy nêu `/udp` rõ ràng. Nếu một service như DNS cần cả TCP và UDP trên cùng port, phải khai báo hai mappings phù hợp và kiểm tra cả hai giao thức.

### 10.2. `-P` có thể tạo nhiều host ports động

Nếu image khai báo `EXPOSE 80/tcp` và `EXPOSE 443/tcp`, `-P` có thể cấp **hai host ports**; nếu còn `EXPOSE 53/udp` thì có thể thêm UDP binding. Các số host port **không nhất thiết bằng** container port hay có khoảng cách quy luật.

Tra cứu:

```bash
docker port TEN_CONTAINER
docker inspect --format '{{json .NetworkSettings.Ports}}' TEN_CONTAINER
```

Thay `TEN_CONTAINER` bằng tên/ID thật trước khi chạy. Nếu có nhiều protocols trên cùng số container port, chỉ định `80/tcp` hay `53/udp` trong `docker port` để tránh mơ hồ.

### 10.3. Host port có thể xung đột, container port thì không nhất thiết

Hai container khác nhau đều có thể lắng nghe `80/tcp` **trong namespace của chính mình**. Chúng không xung đột chỉ vì cùng container port 80. Nhưng cả hai **không thể đồng thời bind cùng một host IP + host port + protocol** theo cách độc quyền thông thường.

Ví dụ:

```text
Container A: 127.0.0.1:18080  ->  A:80/tcp
Container B: 127.0.0.1:18081  ->  B:80/tcp
```

Hai bindings này có thể cùng tồn tại nếu ports khả dụng. Nếu cả A và B cố publish `127.0.0.1:18080:80/tcp` thì thường container thứ hai thất bại do host port đã được cấp.

### 10.4. `-p` không dùng để tự chuyển TCP thành UDP hoặc HTTP thành HTTPS

Publish chỉ tạo đường chuyển tiếp ở mức network/transport theo driver. Docker không tự:

- Mã hóa HTTP thành HTTPS.
- Tạo TLS certificate hoặc kiểm tra danh tính client.
- Biến TCP service thành UDP service.
- Tạo authentication, access control hoặc rate limiting.
- Bảo đảm HTTP path, gRPC method hoặc database protocol hợp lệ.
- Tự khởi động server nếu `CMD`/`ENTRYPOINT` không chạy.

Nếu cần TLS termination, routing path-based, authentication hay load balancing, hãy thiết kế reverse proxy/ingress hoặc layer ứng dụng riêng.

## 11. Chọn `-p`, `-P` hay không publish?

Không có một cấu hình tối ưu cho mọi container. Trước tiên xác định **ai cần kết nối**, **địa chỉ/cổng có cần ổn định** và **mức phơi lộ được chấp thuận**.

| Tình huống | Lựa chọn gợi ý | Lý do |
| --- | --- | --- |
| Dev trên Docker host truy cập web bằng browser | `-p 127.0.0.1:18080:80` | Host port cố định, ràng buộc IPv4 loopback |
| Test tự động cần nhiều container tạm | `-P` hoặc `-p 80` kết hợp `docker port` | Hạn chế trùng host port; test harness đọc mapping động |
| Public website được đặt sau reverse proxy | Publish tại endpoint của proxy hoặc để proxy cùng Docker network | Quản lý TLS, routing, auth và điểm vào |
| API gọi database cùng user-defined network | **Không publish database** | Dùng `db:5432` trực tiếp qua mạng Docker |
| Admin/metrics chỉ phục vụ host | Bind loopback có chủ đích, kèm xác minh | Tránh phơi lộ rộng ra LAN/Internet |
| Production cần URL ổn định | `-p`/Compose `ports` rõ host port, hoặc ingress/load balancer | Không phụ thuộc port động của từng container |
| Container chạy batch job, không nhận request | **Không publish** | Tránh mở điểm truy cập không cần thiết |
| Chế độ `--network host` (khi hỗ trợ) | Cấu hình listener ở host network | Không dùng cơ chế port forwarding của bridge |

**Nguyên tắc:** Không thêm `-p` theo thói quen cho mọi service. Mỗi host port được mở tăng bề mặt tiếp cận và có thể cần quy trình bảo mật, firewall và vận hành riêng.

## 12. Chẩn đoán port publishing theo đúng tầng lỗi

Khi không kết nối được, hãy tách các trường hợp:

1. **Không có mapping:** container chưa publish, `-P` không thấy exposed port hoặc bạn đang xem sai daemon.
2. **Có mapping nhưng process không lắng nghe:** container đã thoát, nghe sai port hoặc chỉ bind loopback bên trong container.
3. **Có listener nhưng không đi tới host binding:** gọi sai host IP, daemon remote, firewall/network routing, Docker Desktop hoặc rootless forwarding.
4. **HTTP/TCP kết nối được nhưng ứng dụng báo lỗi:** sai giao thức, TLS, path, authentication, dependency hoặc readiness.

### 12.1. Quy trình chẩn đoán sáu bước

**Bước 1 — Kiểm tra Docker daemon và trạng thái container.**

```bash
docker context ls
docker version
docker ps
docker ps -a
```

Nếu dùng Compose:

```bash
docker compose config
docker compose ps
```

Xác nhận container đang chạy, không crash loop hoặc thoát ngay do `CMD`/`ENTRYPOINT` lỗi. Chọn đúng Docker context trước khi diễn giải kết quả.

**Bước 2 — Xem host binding thực tế.**

```bash
docker port ports-lab-fixed
docker inspect --format '{{json .NetworkSettings.Ports}}' ports-lab-fixed
```

`ports-lab-fixed` là tên của lab ở mục 6; thay bằng tên/ID tương ứng trong hệ thống của bạn. Nếu không có mapping `80/tcp`, hãy xem `-p`, `-P`, `EXPOSE` và quá trình tạo lại container.

**Bước 3 — Kiểm tra process trong container.**

```bash
docker logs --tail 100 ports-lab-fixed

# Lệnh này chỉ hoạt động nếu image có wget.
docker exec ports-lab-fixed \
  sh -c 'wget -qO- http://127.0.0.1:80/'
```

Nếu request tới loopback **của chính container web** cũng thất bại, nguyên nhân thường nằm ở ứng dụng/listener trước khi đến host publishing. Nếu image không có công cụ `wget`/`curl`, đó là giới hạn công cụ debug, không đủ chứng minh service hỏng; có thể dùng container kiểm tra trong cùng network hoặc logs/healthcheck.

**Bước 4 — Xác minh cổng và bind address.** Ứng dụng chỉ bind `127.0.0.1:8000` **trong container** thường không nhận request đến container IP qua bridge. Khi cần client từ network, cấu hình listener `0.0.0.0:8000` hoặc interface được phép; không nhầm với việc publish rộng trên host.

**Bước 5 — Gọi đúng host endpoint.** Nếu binding `127.0.0.1:18080` thuộc server Docker từ xa, `127.0.0.1` trên laptop không trỏ đến nó. Kiểm tra context, host routing và chỉ sử dụng điểm truy cập được quản trị cho phép. Đừng mở rộng host binding chỉ để thử may rủi.

**Bước 6 — Đọc lỗi ứng dụng.** Nếu TCP thông, HTTP trả `401`/`403`/`500` hoặc TLS handshake thất bại, xử lý tại tầng app/auth/TLS/dependency. Host port mapping không tự tạo readiness hay quyền truy cập.

### 12.2. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra/sửa |
| --- | --- | --- |
| `port is already allocated` hoặc `address already in use` | Host IP/port/protocol đang được cấp | `docker ps`, xác nhận owner của port, chọn port khác |
| `docker ps` chỉ hiện `80/tcp` | Chỉ có metadata exposed, chưa publish host port | Tạo container mới với `-p` hoặc `-P` |
| `-P` không tạo host binding cho 8000 | Image/container không khai báo `EXPOSE 8000` | `docker image inspect .Config.ExposedPorts` hoặc `--expose 8000` |
| Dùng `-P` nhưng không biết URL | Host port động | `docker port CONTAINER`, đọc IP và port thực |
| Publish `8080:80` nhưng ứng dụng nghe 3000 | Sai **container port** | Đổi mapping đích sang 3000 hoặc cấu hình listener |
| `localhost:8080` trong client container không đến web | `localhost` là chính client container | Dùng `http://web:80` trên network chung |
| Bind loopback trên Docker server nhưng laptop không truy cập localhost | Remote host khác client host | Đúng Docker context; dùng đường truy cập an toàn được cấp |
| DNS phân giải web nhưng HTTP refused | Sai listener interface/port hoặc app chưa ready | Logs, bind address, healthcheck |
| Timeout khi gọi host port | Firewall/route, DNS ngoài, proxy hoặc app treo | Kiểm tra host IP, network path, policy và tài nguyên |
| `curl http://...` không kiểm tra được port `/udp` | Lệch giao thức | Dùng client UDP/protocol thực tế |
| Compose dùng `expose` mà host không vào | `expose` không publish host | Dùng `ports` nếu host cần truy cập |
| `docker compose run web` thiếu port mapping | One-off run không tự publish service ports | Dùng `up` hoặc `run --service-ports` theo mục đích |
| Thay Compose ports rồi restart nhưng mapping không đổi | Port binding là cấu hình khi tạo container | Áp dụng bằng recreate qua Compose, inspect lại |
| `-p` bị bỏ qua với `--network host` | Host networking không sử dụng bridge port publishing | Xem network mode và listener của process trên host |
| Port có mapping nhưng người ngoài không tới | Bind loopback, IPv4/IPv6 mismatch hoặc firewall/driver | Xác minh HostIp, client location và chính sách truy cập |
| Service bị phơi lộ ra LAN dù chỉ muốn dev local | Bỏ host IP, dẫn tới broad host binding | Đặt host IP phù hợp, kiểm tra phiên bản/route/firewall |
| HTTP trả 401/403/500 | Port forwarding có thể đã đúng, lỗi app/auth | Điều tra logs, config, token và nghiệp vụ |

### 12.3. Vì sao thay mapping cần tạo lại container?

Port bindings được thiết lập khi Docker **tạo container**. Nếu đổi Compose từ `"18080:80"` thành `"18082:80"` rồi chỉ chạy `docker compose restart web`, container cũ không tự nhận mapping mới.

Dùng workflow tạo lại bằng `docker compose up -d` theo project config đã sửa và xác nhận `docker compose ps`/`docker compose port`. Không dùng `docker restart` hoặc chỉnh `EXPOSE` trong Dockerfile như cách thay đổi port mapping của một container đã tồn tại.

## 13. Những trường hợp không giống bridge publishing mặc định

### 13.1. `--network host`

Ví dụ cú pháp, **không thử tùy tiện trên host đang phục vụ workload**:

```bash
docker run --network host -p 18080:80 nginx:alpine
```

Ở chế độ host networking trên các nền tảng hỗ trợ, tiến trình container dùng network stack host thay vì network namespace bridge riêng. Docker thường cảnh báo rằng published ports bị bỏ qua; lệnh `-p` không tạo chuyển tiếp host→container như bridge. Process phải trực tiếp lắng nghe cổng phù hợp trên host stack, đồng thời chịu xung đột với host processes.

Host mode cũng thay đổi ranh giới cách ly, nên không dùng chỉ để né việc chẩn đoán bridge. Trên Docker Desktop, hỗ trợ và các giới hạn phụ thuộc phiên bản/cấu hình.

### 13.2. `--network none`

Container dùng network `none` không có kết nối bridge thông thường. Một tham số publish không thể tự tạo đường mạng nội bộ còn thiếu; nếu workload cần nhận HTTP, hãy chọn network mode và điểm kết nối đúng kiến trúc.

### 13.3. Rootless Docker

Rootless daemon có thể dùng một tầng forwarding/helper riêng, ảnh hưởng quyền bind host ports thấp, hiệu năng và công cụ debug. Nếu host port 80/443 không publish được, kiểm tra cấu hình rootless và chính sách privileged/low ports thay vì tự ý chạy cả daemon/container với quyền cao.

### 13.4. Docker Desktop và Docker Engine remote

Docker Desktop thường chạy Linux Engine trong VM và có cơ chế forwarding sang desktop host. Request tới `localhost` của desktop có thể đi được nhờ cơ chế này; **không suy ra** một Docker Engine từ xa bất kỳ cũng tự forward server-localhost về laptop.

### 13.5. IPv4/IPv6, firewall và bridge gateway modes

`0.0.0.0` là IPv4 all interfaces, `127.0.0.1` là IPv4 loopback, `[::]` và `[::1]` là địa chỉ IPv6. Tác động của cờ publish phụ thuộc cấu hình daemon default binding, network driver, IPv6, NAT/routed gateway mode và userland proxy.

Docker có thể quản lý rules iptables/nftables trên host Linux; vì vậy, **đừng chỉ dựa vào một firewall rule thông thường rồi giả định Docker-published traffic bị chặn**. Hãy xác minh từ máy client đúng vị trí dự kiến và tham chiếu chính sách mạng của hệ thống. Trong một số chế độ routed/direct routing, đường truy cập có thể khác với mô hình host-port NAT cơ bản.

## 14. Bảo mật và nguyên tắc publish tối thiểu

### 14.1. Đừng quên host IP

Khác biệt giữa:

```bash
# Giới hạn IPv4 loopback của Docker host trong cấu hình thông thường.
docker run -p 127.0.0.1:18080:80 nginx:alpine

# Không chỉ định host IP; có thể ràng buộc nhiều interfaces.
docker run -p 18080:80 nginx:alpine
```

Với database, Redis, metrics, admin API hoặc công cụ debug, không publish rộng chỉ để truy cập dễ hơn. Nếu chỉ cần host-local, chọn loopback binding và **kiểm tra exposure bằng phép thử thực tế**.

Các phiên bản Docker/thiết lập mạng khác nhau có thể có ngoại lệ về khả năng truy cập tới port được bind loopback, nhất là trong một số phiên bản cũ và các tình huống cùng mạng L2. Vì vậy, nếu cách ly mạng là yêu cầu quan trọng, ngoài binding cần kiểm tra phiên bản Engine và firewall/network policy.

### 14.2. Host port ngẫu nhiên không phải kiểm soát bảo mật

`-P` cấp port động nên khó nhớ hoặc không dự đoán trước, nhưng **không cấp authentication hay encryption**. Khi port động được publish trên host interface có thể tiếp cận, một client khác vẫn có thể kết nối nếu routing/firewall cho phép.

Không bảo vệ admin endpoint chỉ bằng cách chạy `-P` và “giấu số cổng”. Bảo vệ phải dựa vào host binding, firewall, authentication, TLS, phân quyền và giám sát.

### 14.3. Chỉ publish dịch vụ cần phục vụ bên ngoài network

```mermaid
flowchart LR
    External["Người dùng bên ngoài"] --> Entry["Host port 443 / ingress"]
    Entry --> Proxy["Reverse proxy\nfrontend network"]
    Proxy --> API["API\nfrontend + backend"]
    API --> DB["Database\nbackend network"]
    Unknown["Client không được phép"] -. "Không publish DB port ra host" .-> DB
```

Ứng dụng `api` có thể gọi `db:5432` qua mạng Docker chung **mà không cần `-p 5432:5432`** ở database. Cố publish thêm host ports cho các dịch vụ chỉ dùng nội bộ mở ra bề mặt tiếp cận không cần thiết.

### 14.4. Kiểm soát bổ sung

- Chạy container bằng user ít quyền và capabilities phù hợp.
- Dùng TLS/mTLS, authentication và reverse proxy khi cần.
- Kiểm tra host firewall, routing, Docker bridge policy và IPv6/IPv4 binding.
- Không mount Docker socket chỉ để đọc danh sách ports từ một container.
- Không nhúng secret vào Dockerfile, image config hay lệnh `docker run` dễ lưu vào history.
- Ghi rõ owner, môi trường, host IP, host port, protocol, container port và release được triển khai.
- Dùng logs, readiness/healthchecks, rate limiting và monitoring; published port không chứng minh app khỏe.

## 15. Tình huống, câu hỏi ôn tập và checklist

### 15.1. Tình huống A — Cần port cố định trên máy phát triển

Ứng dụng nghe `8080/tcp` trong container, cần truy cập `http://127.0.0.1:18080` trên Docker host.

**Yêu cầu:** Viết `-p 127.0.0.1:18080:8080/tcp`, giải thích vì sao tiến trình phải nghe interface phù hợp bên trong container, và nêu hai lệnh xác minh mapping.

### 15.2. Tình huống B — `-P` không thấy HTTP server

Image Python chạy `python -m http.server 8000 --bind 0.0.0.0` nhưng không có `EXPOSE 8000`. Người vận hành chạy `-P` và không có host port cho 8000.

**Yêu cầu:** Giải thích vì sao Docker không dò process để biết cổng; đề xuất `-p 127.0.0.1:18081:8000` hoặc thêm `EXPOSE 8000`/`--expose 8000` rồi dùng `-P`. Lựa chọn nào cho host port ổn định?

### 15.3. Tình huống C — Hai container đều chạy cổng nội bộ 80

Container A đã publish `127.0.0.1:18080:80`. B cũng lắng nghe 80 nội bộ nhưng cố publish mapping giống A.

**Yêu cầu:** Vì sao không xung đột container port nhưng xung đột ở host port? Cho B dùng `18081:80` hoặc endpoint host khác được phê duyệt; không xóa container A ngoài phạm vi bài học.

### 15.4. Tình huống D — Compose expose nhưng host không vào được

```yaml
services:
  web:
    image: nginx:alpine
    expose:
      - "80"
```

**Yêu cầu:** Phân biệt `expose` với `ports`. Nếu chỉ truy cập từ Docker host, thêm `ports: ["127.0.0.1:18082:80"]`. Từ container `probe` cùng Compose network, URL `http://web:80` có cần `ports` không?

### 15.5. Tình huống E — Docker Engine chạy trên server từ xa

Docker CLI trên laptop trỏ server Linux. Container publish `127.0.0.1:18080:80` **trên server**, nhưng mở `127.0.0.1:18080` trên laptop không được.

**Yêu cầu:** Giải thích hai địa chỉ loopback thuộc hai máy khác nhau. Đề xuất phương án truy cập được phê duyệt (thử trên server, SSH forwarding hoặc reverse proxy có policy) thay vì bỏ host IP để tình cờ mở rộng exposure.

### 15.6. Tình huống F — Port mapping đúng nhưng HTTP refused

Docker báo `0.0.0.0:18080->8000/tcp` nhưng app trong container chỉ nghe `127.0.0.1:8000`.

**Yêu cầu:** Phân biệt container loopback với container network interface, giải thích tại sao phải bind listener `0.0.0.0:8000` hoặc địa chỉ phù hợp nếu cần kết nối từ bên ngoài network namespace.

### 15.7. Câu hỏi tự kiểm tra

1. Host IP, host port, container port và protocol là các thành phần gì trong `-p`?
2. `-p 8080:80` có làm process trong container lắng nghe port 8080 không?
3. Vì sao `-p 127.0.0.1:18080:80` có phạm vi khác `-p 18080:80`?
4. `-p` khác `-P` như thế nào về host port cố định/động?
5. `EXPOSE 80` có tự mở một host port binding không?
6. Image không khai báo `EXPOSE` có thể dùng `-p` không?
7. Khi nào `-P` không có container port nào để publish?
8. `--expose` làm gì, có tương đương `-p` không?
9. Khi dùng `-P`, tại sao cần `docker port CONTAINER`?
10. `.Config.ExposedPorts` và `.NetworkSettings.Ports` cho biết hai loại thông tin nào?
11. Hai container có thể cùng nghe port 80 nội bộ không? Khi nào host ports xung đột?
12. Vì sao TCP và UDP trên cùng số cổng phải kiểm tra mappings riêng?
13. Container khác cùng user-defined network nên gọi `web:80` hay `localhost:8080`?
14. Compose `ports` và `expose` có khác nhau về host publishing không?
15. Vì sao `docker compose run web` thường không tự publish service ports?
16. Sau khi sửa Compose `ports`, có đủ nếu chỉ `docker compose restart` không?
17. Với daemon từ xa, `127.0.0.1` trong `-p` là loopback của máy nào?
18. Vì sao app chỉ nghe `127.0.0.1` trong container có thể không nhận kết nối publish?
19. `-P` với host port động có phải giải pháp authentication không?
20. `-p` có tác dụng như bridge forwarding trong `--network host` không?
21. Những bước gì giúp phân biệt timeout, refused và HTTP 500?
22. Vì sao database chỉ phục vụ nội bộ thường không cần `-p`?

### 15.8. Checklist trước khi publish cổng

- [ ] Docker context/daemon và host IP dự kiến đã được xác nhận.
- [ ] Tiến trình trong container thực sự lắng nghe đúng container port và protocol.
- [ ] Listener bind interface có thể truy cập qua Docker network.
- [ ] Xác định client ở Docker host, LAN, Internet hay container cùng network.
- [ ] Chọn `-p`/Compose `ports` tường minh khi cần host port ổn định.
- [ ] Chỉ dùng `-P` khi chấp nhận host port động và mức exposure đã được duyệt.
- [ ] Nếu muốn host-local, dùng loopback binding và kiểm tra truy cập theo phiên bản/network.
- [ ] Không nhầm `EXPOSE`, `--expose`, Compose `expose` với published ports.
- [ ] Xem `docker ps`, `docker port` hoặc `docker inspect` để biết mapping thật.
- [ ] Kiểm tra xung đột host port và sự khác biệt TCP/UDP, IPv4/IPv6.
- [ ] Không cần publish host ports để các container cùng network dùng service names.
- [ ] Kiểm tra firewall/route/network policy từ vị trí client thực tế.
- [ ] Có logs, healthcheck/readiness và xử lý lỗi khi ứng dụng chưa sẵn sàng.
- [ ] Không publish database, queue, admin APIs khi không có nhu cầu rõ ràng.
- [ ] Có TLS/authentication và kiểm soát quyền tại endpoint được publish.
- [ ] Khi đổi port mapping, tạo lại container và đọc lại binding.

**Ghi nhớ:** **`-p`** chọn mapping cụ thể từ **host IP/host port sang container port/protocol**, còn **`-P`** tự publish **các cổng được khai báo exposed** với host ports động. `EXPOSE` chỉ là metadata và không tự mở host port; `-p` vẫn hoạt động khi image không có `EXPOSE`. Muốn vận hành đúng và an toàn, hãy xác minh bằng `docker port`/`docker inspect`, phân biệt host port với container port và chỉ công bố những dịch vụ thật sự cần truy cập qua Docker host.


