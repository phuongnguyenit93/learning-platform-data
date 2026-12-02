# Phân biệt cổng ứng dụng, cổng container và cổng máy chủ

## 1. Vấn đề: ứng dụng chạy nhưng không truy cập được

Một ứng dụng HTTP chạy trong Docker có thể báo “Listening on port 8080” và container hiện `running`, nhưng truy cập `http://localhost:18080` từ máy phát triển lại thất bại. Trong một dự án khác, hai container gọi nhau được bằng `http://api:8080`, trong khi truy cập cổng đó từ host không được. Hoặc Dockerfile có `EXPOSE 8080` mà bên ngoài vẫn không kết nối được.

Muốn giải quyết đúng, phải phân biệt **ba góc nhìn về cổng**:

1. **Cổng ứng dụng:** cổng TCP/UDP mà tiến trình thực tế mở để nhận kết nối/gói tin, kèm **địa chỉ bind** và giao thức; ví dụ HTTP server lắng nghe `0.0.0.0:8080/tcp`.
2. **Cổng container:** cổng nhìn từ **network namespace của container**, nơi gói tin được chuyển đến. Trong mô hình một ứng dụng chạy trực tiếp trong container, số này thường **chính là cổng ứng dụng**; Docker không tự tạo ra một lớp cổng thứ ba có số độc lập.
3. **Cổng máy chủ (host port):** cổng trên host chạy Docker Engine mà Docker có thể **publish** để chuyển lưu lượng đến cổng container; ví dụ `127.0.0.1:18080/tcp` trên host được ánh xạ tới `8080/tcp` bên trong container.

Bài thuộc chương **Cổng và kết nối** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**. Trong module học về Docker Engine, image, container, mạng, volume, Dockerfile, BuildKit, Compose, tối ưu bản dựng, bảo mật chuỗi cung ứng và vận hành, việc hiểu đường đi của lưu lượng là nền tảng để triển khai dịch vụ, giới hạn bề mặt tấn công và xử lý lỗi kết nối.

Sau bài học, bạn có thể:

- Giải thích mối quan hệ giữa **ứng dụng lắng nghe**, **cổng trong container**, **cổng trên host** và **giao thức TCP/UDP**.
- Phân biệt `0.0.0.0`, `127.0.0.1`, địa chỉ IP của container và địa chỉ IP của host.
- Đọc cú pháp `docker run -p`/`--publish`, `-P`/`--publish-all`, Dockerfile `EXPOSE` và Compose `ports`/`expose`.
- Xác định tại sao container-to-container thường **không cần publish cổng**.
- Nhận ra khác biệt của bridge, host, none và overlay/Swarm khi xét truy cập cổng.
- Quan sát bằng `docker ps`, `docker port`, `docker inspect`, `docker network inspect` và thử HTTP từ đúng vị trí.
- Thực hành các tình huống đúng/sai về port mapping mà không tác động đến container ngoài phạm vi lab.
- Khoanh vùng lỗi connection refused, timeout, sai cổng, xung đột host port và rủi ro publish dịch vụ ra ngoài.

## 2. Mô hình ba lớp: cổng của ứng dụng, container và host

### 2.1 Ví dụ xuyên suốt

Giả sử một API trong container tên `api-demo` lắng nghe trên `0.0.0.0:8080/tcp`. Khi tạo container ta dùng:

```bash
docker run -d \
  --name api-demo \
  -p 127.0.0.1:18080:8080/tcp \
  example-api:demo
```

`example-api:demo` là image giả định; chưa thể chạy nguyên lệnh nếu bạn chưa xây image. Bài thực hành ở phần sau sẽ tạo image thật cho ví dụ tương đương.

Giải mã:

| Thành phần | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Tiến trình ứng dụng | `0.0.0.0:8080/tcp` | HTTP server bind vào các địa chỉ IPv4 thích hợp **trong namespace container** |
| Cổng container | `8080/tcp` | Đích của ánh xạ Docker; phải có tiến trình lắng nghe để phục vụ |
| Địa chỉ host được publish | `127.0.0.1` | Địa chỉ bind trên host Docker, hướng tới chỉ nhận kết nối qua loopback host trong môi trường hỗ trợ |
| Cổng máy chủ | `18080/tcp` | Cổng client trên host dùng để truy cập API |
| Docker mapping | `127.0.0.1:18080 → container:8080/tcp` | Quy tắc chuyển tiếp lưu lượng do Docker Engine thiết lập |

```mermaid
flowchart LR
    CLIENT["HTTP client trên Docker host"] -->|"127.0.0.1:18080/TCP"| HP["Host published port :18080"]
    HP -->|"Docker forwarding / NAT theo môi trường"| CP["Container endpoint :8080"]
    CP -->|"Ứng dụng đang listen"| APP["HTTP server :8080"]
    OTHER["Container khác cùng network"] -->|"api-demo:8080 trực tiếp"| CP
```

**Điểm rất quan trọng:** hai khối “container endpoint :8080” và “HTTP server :8080” ở trên thể hiện **hai góc nhìn cùng một cổng** trong trường hợp thường gặp. Docker không tạo ra một tiến trình proxy nội bộ ở cổng ứng dụng khác chỉ vì đã publish port. Ánh xạ `-p` chủ yếu chuyển lưu lượng từ host đến địa chỉ/cổng đích của container.

### 2.2 Số cổng có thể giống hoặc khác nhau

Bạn có thể publish `8080:8080` hoặc `18080:8080`:

```text
Client -> Docker host :8080  -> container :8080 -> app :8080
Client -> Docker host :18080 -> container :8080 -> app :8080
```

Hai cấu hình đều hợp lý nếu **cổng container là 8080** và ứng dụng lắng nghe/nhận lưu lượng ở cổng đó. Không có yêu cầu host port phải bằng container port.

Tuy nhiên:

```text
Client -> host :18080 -> container :8080 -> app chỉ listen :9090
                                                   ^
                                            Không có listener :8080
```

Mapping không tự đổi cấu hình ứng dụng từ `9090` thành `8080`. Nếu ứng dụng thực tế listen `9090`, mapping phù hợp sẽ là `-p 18080:9090`, hoặc phải sửa cấu hình ứng dụng để listen `8080`.

### 2.3 Một container có thể có nhiều cổng

Một ứng dụng có thể mở:

- HTTP API `8080/tcp`.
- Metrics `9090/tcp`.
- Giao thức dữ liệu `5353/udp` hoặc một cổng UDP khác.
- Một listener quản trị nội bộ chỉ bind loopback container.

Bạn không bắt buộc publish tất cả. Chỉ publish giao diện cần có người dùng ngoài container network truy cập; các listener quản trị, database hoặc metrics thường cần giới hạn bằng network, gateway, authentication và chính sách riêng.

Cũng không nhất thiết mỗi container chỉ có một tiến trình/cổng: Docker không giới hạn theo quy tắc đó. Nhưng một container có quá nhiều trách nhiệm sẽ khó giám sát, phân quyền và vận hành; việc phân tách service cần dựa trên kiến trúc ứng dụng.

## 3. Địa chỉ bind quan trọng không kém số cổng

### 3.1 Ba trường hợp dễ nhầm

| Địa chỉ ứng dụng bind trong container | Ý nghĩa với container bridge thông thường | Truy cập từ container khác / publish |
| --- | --- | --- |
| `127.0.0.1:8080` | Chỉ lắng nghe trên loopback **của container** | Kết nối tới IP network của container ở port 8080 thường không được ứng dụng nhận |
| `0.0.0.0:8080` | Lắng nghe trên các địa chỉ IPv4 của namespace container | Có thể nhận lưu lượng gửi đến IP container:8080 nếu network/chính sách cho phép |
| `172.x.x.x:8080` (IP container cụ thể) | Chỉ bind vào interface/IP đó | Chỉ nhận qua địa chỉ tương ứng; IP có thể đổi sau recreate |

Không có một địa chỉ cố định `172.x.x.x` cho mọi Docker network. IP thực tế phụ thuộc IPAM, Docker Engine, network driver và thời điểm container được tạo.

**Ví dụ lỗi phổ biến:** ứng dụng Node/Python/Java chỉ bind `127.0.0.1` bên trong container. `docker exec` vào container rồi gọi `http://127.0.0.1:8080` có thể thành công, nhưng client từ host qua `-p 18080:8080` lại thất bại. Lý do là đường forward hướng tới **địa chỉ mạng của container**, không phải loopback bên trong container.

### 3.2 `0.0.0.0` có tự mở cổng ra Internet không?

Không. `0.0.0.0` là địa chỉ **bind của tiến trình trong namespace hiện tại**, không phải lệnh publish cổng của Docker. Trong user-defined bridge thông thường, nếu bạn không dùng `-p`, client ngoài host thường không thể truy cập container qua một host port chỉ vì ứng dụng bind `0.0.0.0`.

Tuy nhiên không nên coi “không publish” là cam kết cách ly tuyệt đối: mạng có định tuyến trực tiếp tới subnet container, cấu hình gateway đặc biệt, các mạng như macvlan/ipvlan hoặc mạng host có thể có đường truy cập khác. Luôn đánh giá theo topology thực tế và firewall.

### 3.3 Bind của host cũng là một quyết định riêng

Trong cú pháp publish:

```bash
-p 127.0.0.1:18080:8080/tcp
```

`127.0.0.1` là **host IP**, không phải địa chỉ mà server bên trong container phải bind. Ứng dụng có thể bind `0.0.0.0:8080` trong container, trong khi Docker chỉ publish cổng đó trên loopback của host.

Nếu không chỉ định host IP:

```bash
-p 18080:8080/tcp
```

Docker thường publish trên các địa chỉ host theo cấu hình mạng và Engine, có thể khiến dịch vụ truy cập được từ bên ngoài host. Cần xem output của `docker port`/`docker ps`, firewall và cấu hình daemon/driver thay vì mặc định nó chỉ có thể được gọi qua `localhost`.

**An toàn:** giới hạn loopback làm giảm phạm vi truy cập trong nhiều môi trường, nhưng không thay thế firewall. Một số phiên bản/cấu hình Engine có các hành vi định tuyến, IPv6 hoặc forwarding khác; cần cập nhật và nghiệm thu từ máy khác khi dịch vụ nhạy cảm.

### 3.4 IPv4 và IPv6 không được đánh đồng

`0.0.0.0` là ký hiệu IPv4; IPv6 dùng địa chỉ như `::` và `::1`. Việc một server lắng nghe IPv4 không chứng minh nó cũng nhận IPv6. Published ports có thể xuất hiện ở cả IPv4/IPv6 theo cấu hình Docker, địa chỉ bind và hỗ trợ của network.

Khi debug:

- Kiểm tra client đang kết nối qua IPv4 hay IPv6.
- Kiểm tra ứng dụng có IPv6 listener không, và Docker/network có IPv6 không.
- Tránh kết luận cổng “đã mở” chỉ vì `curl localhost` thành công trên một họ địa chỉ.
- Với Compose, dùng cú pháp dài `ports` khi cần khai báo host IP/protocol rõ ràng.

## 4. Dockerfile `EXPOSE` là metadata, không phải lệnh publish

Ví dụ:

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY app.py ./
EXPOSE 8080/tcp
CMD ["python", "/app/app.py"]
```

`EXPOSE 8080/tcp` ghi vào **image configuration** rằng ứng dụng dự kiến dùng cổng TCP 8080. Nó **không**:

- Khởi động server lắng nghe trên 8080.
- Sửa `app.py` để đổi cổng.
- Cấp public IP cho container.
- Tự tạo quy tắc host port 8080.
- Mở firewall hoặc cấp quyền truy cập Internet.
- Bảo đảm ứng dụng khỏe hoặc trả HTTP 200.

Bảng so sánh:

| Đối tượng | Ai cấu hình? | Có tạo listener? | Có publish cổng host? |
| --- | --- | --- | --- |
| App config / code (ví dụ `PORT=8080`) | Ứng dụng hoặc môi trường runtime | **Có**, nếu ứng dụng bind thành công | Không |
| `EXPOSE 8080/tcp` trong Dockerfile | Người xây image | Không | Không |
| `docker run -p 18080:8080` | Người tạo container / Docker Engine | Không tự tạo listener trong app | **Có**, theo network mode hỗ trợ |
| Compose `ports:` | Mô hình triển khai | Không | **Có**, theo Engine/driver/mode |
| Compose `expose:` | Mô hình service | Không | Không |
| `docker run -P` | Người tạo container / Engine | Không | Publish các exposed ports theo cấu hình với host ports được chọn |

Có thể publish port **không được khai báo bằng `EXPOSE`**:

```bash
docker run -p 18080:8080 image-khong-expose-port
```

Nếu ứng dụng thực sự listen `8080` thì ánh xạ vẫn có thể hoạt động. Ngược lại, image có `EXPOSE 8080` mà app chỉ listen `9090` sẽ không được “sửa” bằng metadata.

### 4.1 `EXPOSE` hỗ trợ `-P` ra sao?

`docker run -P` (hay `--publish-all`) yêu cầu publish **những cổng được image khai báo `EXPOSE`**, thường chọn host port tự động. Với image không có exposed port, `-P` không tự đoán mọi port ứng dụng có thể mở.

Ví dụ:

```dockerfile
EXPOSE 8080/tcp
EXPOSE 5353/udp
```

Khi dùng `-P`, Docker có thể publish cả hai giao thức với **host ports riêng** phù hợp. Để biết số host port thực tế, dùng `docker port <container>`; không suy từ Dockerfile.

## 5. Cú pháp publish port trong Docker CLI

### 5.1 Đọc từ phải sang trái

Cú pháp thông dụng:

```text
docker run -p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL] IMAGE
```

Dấu ngoặc vuông biểu thị phần tùy chọn trong mô tả cú pháp, **không phải** ký tự phải gõ nguyên văn. Giao thức mặc định là TCP khi không chỉ định.

Ví dụ:

| Cú pháp | Tác dụng chính |
| --- | --- |
| `-p 18080:8080` | Host port 18080 chuyển tới TCP port 8080 trong container, host IP theo mặc định |
| `-p 127.0.0.1:18080:8080` | Giới hạn bind host về IPv4 loopback trong môi trường hỗ trợ |
| `-p 192.0.2.10:18080:8080` | Bind một host IP cụ thể **nếu IP thực sự tồn tại trên host**; địa chỉ này là ví dụ tài liệu |
| `-p 18080:8080/tcp` | Chỉ định rõ TCP |
| `-p 18080:8080/udp` | Ánh xạ UDP, **không tự ánh xạ TCP** |
| `-p 8080` | Cho Docker chọn host port và publish container port 8080, tùy cấu hình |
| `-P` | Publish toàn bộ cổng `EXPOSE` của image với host port do Docker chọn |

Không được dùng một địa chỉ ví dụ như `192.0.2.10` để triển khai thực tế nếu host không có IP đó. Với IPv6 host IP, cú pháp quoting/brackets và khả năng bind phụ thuộc CLI/Engine; khi cần chính xác hãy tham khảo help của phiên bản đang dùng.

### 5.2 TCP và UDP có chung số nhưng là hai luồng khác nhau

Ví dụ một ứng dụng vừa nhận TCP vừa nhận UDP tại số cổng 5353. Đây là hai socket/giao thức độc lập. Nếu cần publish cả hai:

```bash
docker run -d \
  -p 127.0.0.1:15353:5353/tcp \
  -p 127.0.0.1:15353:5353/udp \
  example-dual-protocol:demo
```

Lệnh chỉ minh họa cú pháp: image phải tồn tại và app phải thực sự listen cả TCP lẫn UDP. Việc host dùng số 15353 cho hai protocol có thể hợp lệ vì TCP và UDP có không gian cổng khác nhau, nhưng vẫn cần kiểm tra xung đột theo từng giao thức.

HTTP/1.1 thường qua TCP; HTTP/3 thường dùng QUIC trên UDP, nên không được kết luận một service HTTP/3 hoạt động chỉ vì đã publish port TCP cùng số.

### 5.3 Một cổng container có thể publish ra nhiều host endpoints?

Trong một số cấu hình, có thể có nhiều ánh xạ khác nhau tới cùng cổng container, chẳng hạn cho nhiều địa chỉ/cổng host, khi Docker/host cho phép. Nhưng không có nghĩa mọi cổng host đều truy cập được: firewall, IP binding và network route vẫn có thể giới hạn.

Không cần tạo nhiều host ports để **hai container trong cùng user-defined bridge** giao tiếp với nhau. Họ nên dùng network DNS và cổng đích bên trong network, không đi vòng qua published ports của host nếu không có lý do.

### 5.4 Cổng do Docker chọn tự động

Một ví dụ an toàn cho thí nghiệm, tránh chiếm cổng cố định:

```bash
docker run -d --name auto-port-example -p 8080 example-api:demo
docker port auto-port-example
```

Lệnh trên chỉ hoạt động nếu image `example-api:demo` tồn tại và có app ở port 8080. `docker port` giúp đọc cổng máy chủ đã được Docker cấp. Cổng đó có thể đổi giữa các lần tạo container, không phù hợp để hardcode vào bookmark hoặc callback URL production.

Với `-P`, tập port được publish phụ thuộc `EXPOSE`, khác với `-p 8080` có thể chọn publish cổng 8080 dù image không có metadata `EXPOSE`.

## 6. Tên và địa chỉ: kết nối từ đâu mới đúng?

### 6.1 Ma trận điểm xuất phát

Giả sử một container `api` kết nối user-defined bridge `app-net`, app listen `0.0.0.0:8080`, mapping là `127.0.0.1:18080:8080/tcp`:

| Điểm xuất phát của client | Địa chỉ thường nên gọi | Vì sao |
| --- | --- | --- |
| Chính tiến trình trong container `api` | `127.0.0.1:8080` | Loopback của container và cổng listener |
| Container `worker` cùng user-defined bridge | `api:8080` | Embedded DNS/tên container hoặc service trên network chung |
| Chương trình chạy trên Docker host | `127.0.0.1:18080` | Host published port đang bind loopback |
| Máy tính khác qua LAN/Internet | Không mặc định đi được qua `127.0.0.1:18080` của host | Loopback host không phải địa chỉ công khai; muốn truy cập xa phải có binding và chính sách phù hợp |
| Người chạy Docker CLI tới Engine từ xa | Không mặc định dùng `localhost:18080` trên laptop | Port được publish trên **host Engine từ xa**, không phải host chạy CLI |
| Container trên một Docker Engine khác | Không tự truy cập được bằng tên `api` của bridge | Bridge có phạm vi một Engine; cần cơ chế mạng/routing/liên host phù hợp |

### 6.2 Hai container trong cùng network không cần `-p`

Khi service `api` và `worker` cùng user-defined bridge, client trong `worker` có thể gọi `http://api:8080` nếu ứng dụng tại `api` listen đúng IP/cổng. Không cần `-p 8080:8080`.

```mermaid
flowchart LR
    WORKER["worker container"] -->|"api:8080 (Docker DNS)"| API["api container :8080"]
    HOST["Docker host"] -->|"127.0.0.1:18080"| PUB["Published port :18080"]
    PUB --> API
    EXT["Máy khác"] -.->|"Không dùng loopback của host làm public endpoint"| PUB
```

Nếu một service truy cập qua `http://localhost:18080` từ **container worker**, nó đang gọi loopback của worker, không phải loopback của host. Đó là một trong những nguyên nhân phổ biến nhất gây “connection refused” dù host truy cập được.

### 6.3 User-defined bridge và DNS nội bộ

Đặt tên container hoặc network alias giúp service discovery trên user-defined bridge:

```bash
docker network create --driver bridge app-net-001
docker run -d --name api-001 --network app-net-001 example-api:demo
docker run --rm --network app-net-001 busybox:1.36 nslookup api-001
```

Ví dụ chỉ là hình thức minh họa, phải dùng image/tên network hợp lệ và môi trường lab. Không coi `nslookup` thành công là bằng chứng HTTP đã hoạt động: còn phải kiểm tra listener, port, giao thức và ứng dụng.

Với default network tên `bridge`, cơ chế phân giải tên container không tương đương user-defined bridge; thường nên tự tạo network hoặc dùng network mặc định của Compose cho ứng dụng nhiều service.

### 6.4 Không hardcode container IP

Container IP có thể thay đổi khi tạo lại, scale hoặc nối vào network khác. Gắn cấu hình ứng dụng với IP như `172.18.0.5` khiến deploy dễ vỡ. Ưu tiên:

- Tên service/network alias trong Compose hoặc Swarm khi cùng network phù hợp.
- DNS hostname hoặc service discovery bên ngoài khi đi qua host/cluster/network khác.
- Load balancer/API gateway khi cần endpoint ổn định và phân phối request.
- Timeout/retry phù hợp vì DNS giải tên đúng không đồng nghĩa endpoint đang khỏe.

## 7. Docker Compose: `ports` khác `expose`

### 7.1 Ví dụ hai service

```yaml
services:
  api:
    build:
      context: .
    image: ports-lab-001:demo
    environment:
      APP_PORT: "8080"
    ports:
      - "127.0.0.1:18080:8080"
    networks:
      - backend

  worker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - backend

networks:
  backend:
    driver: bridge
```

Khi hai service cùng Compose project network `backend`:

- Từ host, truy cập API qua `127.0.0.1:18080` khi Docker Engine và port mapping hỗ trợ.
- Từ `worker`, truy cập API qua **`api:8080`**, không cần và không nên đi qua port 18080 của host.
- `APP_PORT` là **biến môi trường dành cho ứng dụng**. Docker không mặc định biết biến này hoặc tự cấu hình listener theo nó; app phải đọc và dùng nó.
- `ports` tạo đường publish ra host. Nếu worker là service duy nhất cần API, có thể **bỏ hẳn `ports`** và vẫn giao tiếp qua backend network.

Docker Compose thường tạo một user-defined bridge mặc định cho project nếu không chỉ định networks. Tên network thực có thể được prefix theo project; không hardcode tên vật lý khi không cần.

### 7.2 `expose` trong Compose

```yaml
services:
  db:
    image: postgres:17
    expose:
      - "5432"
    networks:
      - backend
```

`expose` mô tả cổng dự kiến phục vụ giao tiếp giữa các container, **không publish cổng ra host**. Nó cũng **không phải firewall rule giới hạn những cổng khác**: các container có kết nối mạng phù hợp thường có thể truy cập các listener khác đang mở, bất kể chúng được khai báo `expose` hay không.

**Không nhầm:**

- `ports`: publish host port → container port.
- `expose`: khai báo cổng có ý nghĩa nội bộ trong mô hình Compose, không cấp host port.
- `EXPOSE` trong Dockerfile: metadata của image.
- App `listen`: hành vi thực tế của tiến trình.

Database vẫn cần credentials, quyền truy cập tối thiểu và chính sách mạng; việc không dùng `ports` chỉ loại bỏ một đường publish phổ biến, không cung cấp bảo mật toàn diện.

### 7.3 Compose ports dạng dài

Khi cần giao thức và host IP rõ ràng:

```yaml
services:
  api:
    image: ports-lab-001:demo
    ports:
      - target: 8080
        published: "18080"
        host_ip: 127.0.0.1
        protocol: tcp
```

Ý nghĩa: `target` là **cổng container**, `published` là **cổng host**, `host_ip` là IP bind ở host, `protocol` là TCP hoặc UDP. Cấu hình chi tiết được Compose triển khai qua khả năng của Docker Engine/driver, vì vậy cần kiểm tra môi trường thực tế.

Nếu dùng cú pháp ngắn `"8080:8080"`, nên đặt chuỗi trong dấu nháy để tránh cách hiểu kiểu số/timestamp trong YAML parser và bảo đảm đọc đúng các thành phần port.

### 7.4 Khi thay đổi `ports` phải áp dụng lại mô hình

Thay `ports:` trong Compose file chưa có nghĩa container đang chạy được cập nhật tức thì. Thường cần chạy `docker compose up -d` để Compose áp dụng thay đổi và **tạo lại container** khi cần; `docker compose restart` đơn thuần không phải cách tổng quát để áp dụng thay đổi mapping đã khai báo lúc tạo container.

Trước khi áp dụng:

```bash
docker compose config
docker compose ps
```

Kiểm tra xem cổng host có bị chiếm không, project name đúng không và có service khác đang dùng network không. Thực hiện `docker compose up -d` trên môi trường được phép vì nó có thể tạo/thay thế container.

## 8. Network driver làm thay đổi ý nghĩa published port

### 8.1 Bridge: tình huống thông dụng

Với Docker Engine standalone và bridge, `-p`/Compose `ports` tạo điểm vào trên host và chuyển lưu lượng tới IP/cổng container theo cơ chế networking của Engine. Đường đi có thể dùng NAT/firewall rules hoặc userland proxy tùy platform, phiên bản và cấu hình.

```text
Máy khách -> HOST_IP:HOST_PORT -> Docker forwarding -> CONTAINER_IP:PORT
```

Đây là mô hình chính của bài. Trong khi đó, container cùng bridge có thể gọi thẳng `service-name:CONTAINER_PORT` qua DNS nội bộ.

### 8.2 Host network: ứng dụng dùng cổng host trực tiếp

Trên Linux Engine hỗ trợ:

```bash
docker run --network host example-api:demo
```

Với host networking, tiến trình dùng network namespace host. Nếu ứng dụng bind `0.0.0.0:8080`, nó đang sử dụng cổng 8080 của host. Cú pháp `-p` thường **bị bỏ qua hoặc không có tác dụng publish như ở bridge**.

Hệ quả:

- Không có cặp host port độc lập với container port theo kiểu NAT bridge.
- Hai ứng dụng host-mode không thể cùng bind một host IP/port/protocol đang bị chiếm theo cách thông thường.
- App bind `127.0.0.1` thì loopback của nó là loopback host trong chế độ host network Linux.
- Giảm mức cô lập network namespace; cần cân nhắc bảo mật, khả năng hỗ trợ Docker Desktop/Windows/rootless và giới hạn nền tảng.

Đừng chọn host network chỉ để né lỗi `-p` mà chưa hiểu nguyên nhân. Nếu bài toán là cổng ứng dụng đang bind sai, host mode không phải cách sửa có kiểm soát.

### 8.3 None network: không có đường IP thông thường

Khi container dùng `--network none`, Docker không cung cấp endpoint mạng thông thường để client truy cập qua bridge; container thường chỉ có loopback. `-p` không thể biến một container không có đường mạng ấy thành service publish bình thường.

Có thể phù hợp với batch offline không cần giao tiếp qua IP, nhưng **không** thay thế quyền filesystem, kiểm soát Unix sockets được mount, seccomp hoặc các lớp bảo vệ khác.

### 8.4 Overlay và Swarm publish

Trong Docker Swarm, các service task có thể giao tiếp qua overlay network bằng tên dịch vụ và cổng đích. Khi cần tạo đường từ ngoài cluster tới service, Swarm cung cấp **service published ports** với mode như ingress/routing mesh hoặc host.

Ví dụ minh họa cho **Swarm manager của cluster lab được cấp quyền**:

```bash
docker service create \
  --name sample-api \
  --network app-overlay \
  --publish published=18080,target=8080,protocol=tcp,mode=ingress \
  example-api:demo
```

Ở đây:

- `target=8080` là cổng dịch vụ **bên trong task container**.
- `published=18080` là cổng công bố cho truy cập vào service theo mode được chọn.
- `mode=ingress` liên quan Swarm routing mesh, **không giống** một container bridge độc lập dùng `docker run -p`.
- Với publish `mode=host` ở Swarm, đường publish có tính chất theo node/task và quy tắc placement khác ingress; **đừng đồng nhất** mode này với Docker container network driver `host`.

Đây không phải lệnh nên chạy trên production để thử: cần network `app-overlay`, image thật, Swarm đã cấu hình, quyền manager và đường truyền giữa node phù hợp. Số replica đang running cũng không chứng minh app đã listen ở cổng target.

## 9. Bài lab 1: ba cổng với ứng dụng HTTP nhỏ

**Mục tiêu:** xây một HTTP server đơn giản, xác nhận port thực, publish `18080:8080`, quan sát ánh xạ và thử kết nối từ host.

**Điều kiện:** Docker Engine thử nghiệm (ưu tiên Linux containers), có thể pull image Python, thư mục làm việc riêng có quyền ghi, host port 18080 còn trống. Lệnh shell mẫu dùng Docker CLI; không chạy trực tiếp trong repository học liệu của hệ thống nội dung. Nếu CLI kết nối Engine từ xa, điều chỉnh nơi thử HTTP cho đúng host Engine.

### 9.1 Tạo `app.py`

```python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.getenv("APP_PORT", "8080"))

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            data = b"ok\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self.send_error(404)

if __name__ == "__main__":
    print(f"HTTP listening on 0.0.0.0:{PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
```

Ứng dụng:

- Đọc biến `APP_PORT`, mặc định 8080.
- Bind **`0.0.0.0` trong container**.
- Cung cấp `GET /health` trả HTTP 200.
- Không có framework/dependency ngoài thư viện chuẩn Python.
- Không phải server production đầy đủ; chưa có TLS, graceful shutdown, access control, rate limiting hoặc telemetry chuyên nghiệp.

### 9.2 Tạo Dockerfile

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY app.py ./
USER 65532:65532
EXPOSE 8080/tcp
CMD ["python", "/app/app.py"]
```

`EXPOSE 8080/tcp` mô tả cổng mặc định. `USER` giúp server chạy không cần đặc quyền root trên cổng 8080; file `app.py` copy theo quyền đọc thông thường.

Với hệ thống thật, cần xem nguồn/phiên bản base image, pin digest theo policy, kiểm tra bảo mật và cập nhật định kỳ. Tag trong bài là ví dụ dễ đọc, không bảo đảm bất biến theo thời gian.

### 9.3 Build image và chạy với mapping rõ ràng

```bash
docker context show
docker build --progress=plain -t ports-lab-001:demo .
docker run -d --name ports-http-001 \
  -p 127.0.0.1:18080:8080/tcp \
  ports-lab-001:demo
```

Trước khi chạy `docker run`, xác nhận `ports-http-001` chưa tồn tại và port host 18080 chưa bị chiếm. Nếu tên/port đã được sử dụng, đổi tên lab hoặc chọn host port khác; **không xóa workload không phải của bài lab**.

### 9.4 Quan sát hai phía

```bash
docker ps --filter name=ports-http-001
docker port ports-http-001
docker logs --tail 20 ports-http-001
docker inspect --format '{{json .NetworkSettings.Ports}}' ports-http-001
docker inspect --format '{{json .HostConfig.PortBindings}}' ports-http-001
```

Kỳ vọng đọc được mapping host loopback `18080/tcp` đến container `8080/tcp`. Log ứng dụng ghi cổng thật đang listen, là bằng chứng khác với metadata `EXPOSE`.

Thử từ **host Docker**:

```bash
curl -fsS http://127.0.0.1:18080/health
```

Kỳ vọng body `ok` nếu ứng dụng và port mapping hoạt động. Nếu muốn xem status/header dùng:

```bash
curl -i http://127.0.0.1:18080/health
```

Không coi output dự kiến là kết quả đo thật khi chưa chạy trong môi trường của người học.

### 9.5 Thử bên trong container

```bash
docker exec ports-http-001 python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/health", timeout=2).status)'
```

Dòng này dùng Python có sẵn trong image để gọi loopback **của container**. Kỳ vọng status 200.

Kết quả từ `docker exec` trả 200 mà curl từ host không kết nối được gợi ý kiểm tra **published port, Docker context, host firewall hoặc đường chuyển tiếp**, không chỉ sửa ứng dụng.

### 9.6 Dọn đúng container lab

```bash
docker rm -f ports-http-001
```

Image lab có thể giữ lại cho các bài thử sau. Không chạy `docker system prune` chỉ để dọn một container.

## 10. Bài lab 2: thay đổi APP_PORT nhưng quên sửa target port

**Mục tiêu:** nhìn rõ vì sao container `running` và app listen đúng `9090` vẫn không nhận request qua mapping `host:18081 → container:8080`.

### 10.1 Tạo container với cấu hình sai có chủ đích

Dùng image `ports-lab-001:demo` đã build ở lab 1:

```bash
docker run -d --name ports-mismatch-001 \
  -e APP_PORT=9090 \
  -p 127.0.0.1:18081:8080/tcp \
  ports-lab-001:demo
```

Trong container này:

- **Cổng ứng dụng:** 9090/tcp, vì app đọc `APP_PORT=9090`.
- **Cổng container đích của mapping:** 8080/tcp, vì `-p ...:8080`.
- **Cổng máy chủ:** 18081/tcp.

Docker có thể tạo port mapping dù **không có tiến trình nào listen ở 8080**. Log có thể báo app listen 9090, còn `docker port` vẫn hiện `18081:8080`.

### 10.2 Kiểm tra nguyên nhân thay vì đoán

```bash
docker logs --tail 20 ports-mismatch-001
docker port ports-mismatch-001
docker inspect --format '{{json .Config.ExposedPorts}}' ports-mismatch-001
```

Thử HTTP từ host:

```bash
curl -v --max-time 3 http://127.0.0.1:18081/health
```

Dự kiến **không nhận được phản hồi HTTP 200 từ ứng dụng** qua mapping sai. Tùy nền tảng/proxy/firewall, lỗi bề mặt có thể là connection reset/refused hoặc timeout; không gắn cứng một thông điệp lỗi cho mọi Docker Engine.

Để chứng minh ứng dụng vẫn chạy, thử cổng thật **trong container**:

```bash
docker exec ports-mismatch-001 python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:9090/health", timeout=2).status)'
```

Kỳ vọng 200. Điều đó chỉ ra lỗi ở ánh xạ chứ không phải ứng dụng chết.

### 10.3 Sửa đúng mapping

```bash
docker rm -f ports-mismatch-001

docker run -d --name ports-corrected-001 \
  -e APP_PORT=9090 \
  -p 127.0.0.1:18081:9090/tcp \
  ports-lab-001:demo

docker port ports-corrected-001
```

Thử lại từ host:

```bash
curl -fsS http://127.0.0.1:18081/health
```

**Kỳ vọng:** HTTP 200 và `ok`, vì host port 18081 nay forward tới cổng container 9090, đúng nơi ứng dụng listen.

Bài học: muốn thay host port, chỉ cần đổi số bên trái; muốn thay port ứng dụng, phải cấu hình ứng dụng **và** bảo đảm số port đích bên phải khớp. Metadata `EXPOSE 8080` không thể ép ứng dụng đang listen 9090 đổi cổng.

Dọn container lab:

```bash
docker rm -f ports-corrected-001
```

## 11. Bài lab 3: chứng minh bind loopback bên trong container khác bind host loopback

### 11.1 Tạo server chỉ listen loopback container

Từ image đã build, override `CMD` thành một HTTP server Python chỉ bind `127.0.0.1` bên trong container:

```bash
docker run -d --name ports-internal-loopback-001 \
  -p 127.0.0.1:18082:8080/tcp \
  ports-lab-001:demo \
  python -m http.server 8080 --bind 127.0.0.1
```

Ở đây:

- Host mapping là `127.0.0.1:18082 → container:8080/tcp`.
- Tiến trình server **trong container** lại bind `127.0.0.1:8080`.
- Vì listener không bind vào IP bridge của container, đường publish thông thường không tới được listener đó.

### 11.2 So sánh hai vị trí thử

Từ host:

```bash
curl -v --max-time 3 http://127.0.0.1:18082/
```

Trong container:

```bash
docker exec ports-internal-loopback-001 python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/", timeout=2).status)'
```

Kỳ vọng host không nhận được phản hồi HTTP 200 qua published port, trong khi lệnh trong container trả 200. Đây là **hai địa chỉ loopback khác namespace** dù cùng được viết là `127.0.0.1`.

Trong một số backend/proxy không giống Linux bridge thuần, đường forward có thể có chi tiết khác; bài học áp dụng cho mô hình Docker bridge thông thường và cần quan sát thực tế.

### 11.3 Dọn lab

```bash
docker rm -f ports-internal-loopback-001
```

Không “sửa” bài lab bằng `--network host`. Giải pháp đúng của ứng dụng web trong bridge thường là bind địa chỉ thích hợp của namespace container (ví dụ `0.0.0.0`) và publish cổng cần thiết ở host theo phạm vi an toàn.

## 12. Bài lab 4: truy cập nội bộ mà không publish port

**Mục tiêu:** hai container cùng user-defined bridge kết nối HTTP qua **tên container và port 8080**; host không phải mở port cho service này.

### 12.1 Tạo network và API không publish

```bash
docker network create --driver bridge ports-net-001

docker run -d --name ports-internal-api-001 \
  --network ports-net-001 \
  ports-lab-001:demo
```

Ứng dụng vẫn listen `0.0.0.0:8080` bên trong container, nhưng không dùng `-p`.

### 12.2 Dùng client khác trên cùng bridge

```bash
docker run --rm --network ports-net-001 \
  busybox:1.36 nslookup ports-internal-api-001

docker run --rm --network ports-net-001 \
  busybox:1.36 wget -qO- http://ports-internal-api-001:8080/health
```

Kỳ vọng tên được phân giải và response body `ok`. Kiểm tra:

```bash
docker port ports-internal-api-001
docker network inspect ports-net-001
```

Vì container không publish port, `docker port` thường không có mapping nào để hiển thị, nhưng truy cập từ container cùng bridge vẫn hoạt động. `docker network inspect` cho biết endpoint trên network.

### 12.3 Dọn tài nguyên chỉ thuộc bài lab

```bash
docker rm -f ports-internal-api-001
docker network rm ports-net-001
```

Nếu đối tượng trùng tên với workload hiện có hoặc network còn endpoint không thuộc bài lab, **không xóa**. Thay tên lab ngay từ đầu hoặc xác định owner trước.

## 13. Các lệnh đọc trạng thái cổng trong Docker

### 13.1 Docker CLI trên host

```bash
docker context show
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port ports-http-001
docker inspect --format '{{json .HostConfig.PortBindings}}' ports-http-001
docker inspect --format '{{json .NetworkSettings.Ports}}' ports-http-001
docker inspect --format '{{json .Config.ExposedPorts}}' ports-http-001
docker inspect --format '{{json .HostConfig.NetworkMode}}' ports-http-001
```

Các lệnh trên giả định container `ports-http-001` đang tồn tại; nếu đã dọn lab, đổi tên thành container có thật.

| Lệnh/trường | Trả lời câu hỏi gì? | Không chứng minh |
| --- | --- | --- |
| `docker ps` cột `PORTS` | Docker đang biểu diễn exposed/published ports ra sao? | App chắc chắn đang listen hoặc trả HTTP thành công |
| `docker port` | Host IP/port hiện map vào container port nào? | Listener thực sự tồn tại |
| `HostConfig.PortBindings` | Mapping đã được yêu cầu khi tạo container | Firewall bên ngoài cho phép kết nối |
| `NetworkSettings.Ports` | Kết quả mapping hiện có theo cấu hình Engine | Tình trạng app hoặc health |
| `Config.ExposedPorts` | Cổng được khai báo trong image/container config | Cổng được publish và app bind đúng |
| `HostConfig.NetworkMode` | Container dùng mode/network nào | Đường truyền TCP tới app đã hoạt động |
| `docker context show` | CLI đang trỏ Docker Engine nào | Cổng published có trên laptop khi daemon ở xa |

### 13.2 Quan sát listener thật bên trong container

Nếu image có công cụ:

```bash
docker exec my-container ss -lnt
docker exec my-container cat /etc/resolv.conf
```

`ss -lnt` liệt kê TCP listeners (nếu binary `ss` có trong image). Để xem UDP, các tùy chọn của `ss` khác và cần chọn cách đọc phù hợp. Runtime image tối giản có thể không có `ss`, `netstat` hay shell; thiếu tool không có nghĩa cổng ứng dụng không chạy.

Với image Python ở bài lab, có thể sử dụng chương trình Python để thử socket/HTTP mà không cần cài `curl` hoặc cấp đặc quyền quản trị.

Lệnh đọc app logs:

```bash
docker logs --tail 100 my-container
```

Log có thể cho biết app thực sự bind cổng nào, lỗi “address already in use”, exception hoặc quá trình startup chưa hoàn tất. Kết quả này cần đối chiếu với dữ liệu mapping từ Engine.

### 13.3 Kiểm tra từ đúng điểm xuất phát

Để xác định lỗi thuộc lớp nào, thử tuần tự:

1. **Trong chính container** tới `127.0.0.1:APP_PORT`.
2. **Từ container khác cùng Docker network** tới `service-name:CONTAINER_PORT`.
3. **Trên host Docker** tới `HOST_BIND_IP:HOST_PORT` nếu đã publish.
4. **Từ máy bên ngoài** tới địa chỉ host có thể truy cập và port được cho phép nếu chính sách yêu cầu.

Mỗi lần thử từ một vị trí khác nhau đo một đường đi khác nhau. Một phép thử thành công **không tự khẳng định tất cả các đường** đều hoạt động.

### 13.4 Port và healthcheck là tín hiệu độc lập

Một cổng TCP mở chưa đủ chứng minh API khỏe. Một chương trình có thể accept socket nhưng trả HTTP 500 hoặc xử lý chậm. Dockerfile `HEALTHCHECK` và các cơ chế giám sát ở tầng HTTP/ứng dụng giúp đánh giá tình trạng phục vụ ở cấp độ cao hơn.

Ngược lại, HTTP healthcheck gọi `127.0.0.1:8080` **từ trong container** có thể báo healthy dù publish port ở host sai. Vì vậy cần cả health status, app logs và một phép thử end-to-end phù hợp điểm truy cập thực.

## 14. Chẩn đoán lỗi: phân lớp từ tiến trình đến client

### 14.1 Sơ đồ điều tra

```mermaid
flowchart TD
    FAIL["Client không truy cập được API"] --> C{"Ứng dụng có đang listen đúng APP_PORT?"}
    C -->|"Không"| APP["Xem log/config, process exit, bind IP và port"]
    C -->|"Có"| N{"Từ container cùng network tới CONTAINER_PORT được?"}
    N -->|"Không"| NET["Xem bind 127.0.0.1, DNS, network endpoint, routing"]
    N -->|"Có"| P{"Đã cần và có host port mapping đúng?"}
    P -->|"Không"| PUB["Sửa -p/Compose ports hoặc dùng đường nội bộ"]
    P -->|"Có"| H{"Từ Docker host tới HOST_IP:HOST_PORT được?"}
    H -->|"Không"| HOST["Kiểm tra port binding, host firewall, network mode"]
    H -->|"Có"| EXT["Kiểm tra client ngoài: route, DNS, firewall, proxy/TLS"]
```

Không phải mọi hệ thống đều có client trên container khác; nếu ứng dụng chỉ phục vụ qua host, có thể bỏ qua bước không liên quan. Điều quan trọng là **di chuyển từ điểm gần app ra điểm xa**, thay vì đổi ngẫu nhiên nhiều cờ Docker cùng lúc.

### 14.2 Phân biệt các lỗi bề mặt

| Triệu chứng | Khả năng cần kiểm tra | Bước xác minh ưu tiên |
| --- | --- | --- |
| `Connection refused` | Không có listener ở IP/port được gọi, hoặc thiết bị chủ động reject | App logs, bind address, target port và kết nối từ đúng namespace |
| `Connection timed out` | Firewall/drop, route sai, host không tới được, app/network quá tải | Network path, host firewall, NAT, container CPU và packet loss |
| HTTP `404` | Đã kết nối HTTP nhưng path hoặc upstream không đúng | URL/path, router, app logs; chưa phải lỗi port |
| HTTP `502/503` từ reverse proxy | Proxy đã nhận request nhưng upstream không sẵn sàng hoặc bị lỗi | Proxy upstream host/port, DNS, health và logs |
| TLS handshake error | Sai scheme, chứng chỉ, TLS listener hoặc SNI | Kiểm tra HTTP/HTTPS, đúng cổng TLS, certificate chain |
| `Address already in use` khi publish | Host IP/port/protocol đã bị chiếm hoặc xung đột binding | `docker ps`, host listener, chọn port khác |
| Docker hiển thị mapping nhưng app không phản hồi | App chưa listen, bind loopback container, sai protocol/port | `docker port` và thử trong container |
| Container-to-container DNS không phân giải | Khác network hoặc dùng default bridge thiếu DNS như kỳ vọng | `docker network inspect`, DNS tên service/alias |
| Chỉ lỗi khi truy cập từ máy khác | Host binding loopback, firewall/cloud SG, route hoặc DNS | Kiểm tra host IP đang bind và phép thử từ ngoài |
| Truy cập từ laptop thất bại khi daemon ở xa | Nhầm host Docker với host CLI | `docker context show`, thử trên daemon host thích hợp |
| TCP hoạt động nhưng UDP thất bại | Chưa publish UDP, app không listen UDP, firewall chặn | Đối chiếu `/tcp` và `/udp` riêng |
| App đọc `APP_PORT=9090`, mapping tới `8080` | Sai target port trong `-p` | Log listener và tạo lại container với target 9090 |
| Đổi Compose ports rồi chỉ chạy `restart` | Mapping tạo khi container được tạo, restart chưa áp dụng model mới | `docker compose config` và recreate có kiểm soát |
| `EXPOSE 8080` nhưng host không có cổng | EXPOSE là metadata | Thêm `-p`/Compose `ports` nếu thực sự cần publish |
| Cổng host xuất hiện `0.0.0.0:...` ngoài dự kiến | Bind trên mọi IPv4 địa chỉ phù hợp | Thu hẹp host IP, firewall, xác minh IPv6 và exposure |
| Swarm service chạy nhưng không truy cập qua node | Ingress/host publish mode, routing mesh, underlay lỗi | Kiểm tra `--publish`, network overlay, node firewall/placement |
| Container không có `curl`/`ss` | Image tối giản thiếu công cụ | Dùng app health endpoint, debug container được phép hoặc host tool |

Đừng dựa vào một thông báo “timeout” để tự động mở port ra toàn Internet. Trước hết phải xác định lưu lượng **đáng lẽ** phải đi từ đâu đến đâu và các lớp bảo vệ cần giữ.

### 14.3 Ví dụ chẩn đoán từng bước

Giả sử:

```text
docker ps: 127.0.0.1:18080->8080/tcp
app logs: Listening on 127.0.0.1:8080
client host: curl 127.0.0.1:18080 -> lỗi
```

Chuỗi suy luận:

1. Mapping tồn tại nhưng không chứng minh app listen trên IP bridge.
2. App chỉ bind loopback **trong container**.
3. Published port của bridge hướng tới IP container, không tới loopback container.
4. Thử trong container tới `127.0.0.1:8080` có thể thành công.
5. Sửa ứng dụng bind `0.0.0.0:8080` (với kiểm soát network/publish phù hợp), rebuild/redeploy nếu cần, rồi kiểm tra end-to-end.
6. Không cần đổi host port 18080 nếu số bên phải đang đúng là 8080.

Nếu log thay bằng `Listening on 0.0.0.0:9090`, nguyên nhân là **target port 8080 sai**, không phải bind loopback; phải cập nhật mapping hoặc app port.

## 15. Bảo mật khi publish port

### 15.1 Published port có thể mở bề mặt tấn công

Lệnh:

```bash
docker run -p 5432:5432 postgres:17
```

có thể làm database PostgreSQL lắng nghe qua host port 5432 theo địa chỉ bind mặc định và cấu hình Engine, khiến cổng có khả năng truy cập từ ngoài host nếu network/firewall cho phép. Đây **không** phải cách nên dùng theo mặc định để API container trên cùng bridge truy cập database.

Giải pháp thường phù hợp:

- Không publish DB port nếu chỉ API nội bộ cần kết nối.
- API dùng `db:5432` trên một user-defined bridge/backend network.
- Database yêu cầu xác thực mạnh, quyền tối thiểu và TLS khi chính sách yêu cầu.
- Nếu cần truy cập quản trị từ host, bind loopback hoặc dùng đường truy cập quản trị được kiểm soát (VPN/SSH tunnel/gateway) thay vì mở public port rộng.
- Kiểm tra firewall và external exposure bằng phép thử từ vị trí thích hợp.

### 15.2 `127.0.0.1` không thay thế đánh giá mạng

Publish `-p 127.0.0.1:18080:8080` thường giúp giới hạn truy cập trực tiếp qua loopback host. Nhưng:

- Địa chỉ bind cần được hiểu ở **Docker host**, không phải laptop CLI khi dùng remote context.
- Docker Desktop, rootless hoặc cấu hình forwarding có đường đi riêng.
- Các phiên bản Engine, host routing/firewall và hành vi IPv6 có thể ảnh hưởng phạm vi truy cập.
- Reverse proxy hoặc tunnel được cài trên host có thể cố ý chuyển tiếp loopback service ra mạng khác.
- Ứng dụng vẫn cần authentication và các bảo vệ tầng ứng dụng khi có dữ liệu quan trọng.

Đừng coi một chuỗi `127.0.0.1` trong Compose là bằng chứng cuối cùng rằng dịch vụ không thể bị truy cập từ ngoài.

### 15.3 Docker firewall và cloud firewall là các lớp khác nhau

Trên Linux, Docker có thể tạo các quy tắc NAT/filter để quản lý port forwarding. Thứ tự giữa Docker rules và firewall quản trị host có thể khác kỳ vọng đối với một số cấu hình. Ngoài ra, cloud security group, router ACL, VPN, load balancer và các reverse proxy tạo thêm những lớp định tuyến/cho phép kết nối.

Cần đánh giá **đường đi thực tế** thay vì chỉ xem một bảng firewall hoặc một cờ Docker. Không vô hiệu hóa firewall, TLS verification hay bật `--privileged` để “sửa” lỗi cổng.

### 15.4 Giữ các nguyên tắc tối thiểu

1. Chỉ publish service nào thực sự cần truy cập từ bên ngoài Docker network.
2. Chỉ publish giao thức cần thiết; TCP không thay UDP.
3. Chọn host IP rõ ràng khi có yêu cầu hạn chế phạm vi.
4. Dùng reverse proxy/API gateway cho nhiều web service nếu phù hợp thay vì publish tràn lan các cổng.
5. Không dùng host networking nếu không có nhu cầu/đánh giá rủi ro rõ ràng.
6. Dùng container user không đặc quyền, giảm capabilities, bảo vệ secrets và filesystem mounts.
7. Cấu hình TLS, authentication, authorization và rate limiting ở tầng phù hợp.
8. Giám sát thay đổi port bindings, truy cập bất thường và logs.
9. Kiểm tra lại exposure sau Compose redeploy, thay đổi Engine hoặc chuyển môi trường.
10. Ghi chép owner, mục đích, giao thức và luồng được phép cho mỗi published port.

## 16. Thiết kế cổng cho nhiều môi trường

### 16.1 Development

Một host developer có thể chạy nhiều API cùng sử dụng container port 8080 nhưng publish **host ports khác nhau**:

```text
api-A: host 127.0.0.1:18081 -> container 8080
api-B: host 127.0.0.1:18082 -> container 8080
api-C: host 127.0.0.1:18083 -> container 8080
```

Điều đó không có gì mâu thuẫn: các container có network namespace riêng nên nhiều app có thể cùng dùng 8080. Chỉ **cổng host** có nguy cơ xung đột nếu cùng host IP/protocol và cổng đã bị chiếm.

### 16.2 CI và integration tests

Trong CI chạy song song, hardcode cùng host port (ví dụ `18080:8080`) có thể gây xung đột giữa jobs trên cùng runner. Cân nhắc:

- Test container-to-container trên user-defined network và không publish khi không cần.
- Dùng host port được Engine cấp động, truy vấn bằng `docker port` hoặc API của môi trường test.
- Đặt project/network/container names riêng cho mỗi CI job.
- Không giả định Docker Engine của runner là local máy thực thi test code nếu dùng remote builder/daemon.

Một test có thể dùng Dockerfile `EXPOSE` làm metadata nhưng vẫn phải xác định cách lấy host port thực tế khi gọi từ ngoài container network.

### 16.3 Production sau reverse proxy

Một mô hình thường gặp:

```mermaid
flowchart LR
    USER["Người dùng Internet"] -->|"443/TCP HTTPS"| LB["Load balancer / reverse proxy"]
    LB -->|"API service:8080"| API["API container :8080"]
    API -->|"db:5432"| DB["Database container :5432"]
```

Trong mô hình này:

- Người dùng chỉ thấy **cổng 443** tại gateway/load balancer.
- API listen `8080` bên trong container, không nhất thiết publish rộng ra Internet.
- Database listen `5432` nhưng không cần published host port cho toàn bộ người dùng.
- TLS có thể terminate ở gateway hoặc tiếp tục tới backend tùy chính sách.
- Các service vẫn cần network segmentation, auth, healthcheck và resource limits.

Không cố ép mọi component dùng số cổng 443 chỉ vì public endpoint là HTTPS. Cổng bên ngoài và cổng nội bộ có thể khác nhau theo kiến trúc.

### 16.4 Service thay đổi port trong bản phát hành mới

Nếu ứng dụng đổi listener từ 8080 sang 9090:

1. Cập nhật app config/healthcheck.
2. Cập nhật `EXPOSE` cho phù hợp nếu đang dùng làm metadata.
3. Cập nhật port đích bên trong Docker `-p` hoặc Compose `ports: target`.
4. Cập nhật upstream reverse proxy/gateway hoặc service discovery **nếu chúng dùng cổng nội bộ**.
5. Cập nhật monitoring, liveness/readiness, tài liệu và rule firewall cần thiết.
6. Recreate/redeploy container theo quy trình được phép.
7. Test tại container, network, host và end-to-end trước khi đưa lưu lượng thật.
8. Cân nhắc rollout tương thích/rollback nếu nhiều phiên bản cùng chạy.

Thay đổi chỉ `EXPOSE` mà không sửa ứng dụng hoặc mapping thực tế thường không giải quyết kết nối.

## 17. Checklist trước khi triển khai và kiểm tra sau triển khai

### Trước khi tạo container

- [ ] Đã xác định **giao thức TCP/UDP**, cổng và địa chỉ app thực sự lắng nghe.
- [ ] Đã biết container dùng network driver/mode nào.
- [ ] Đã xác định client ở cùng network, cùng host, ở host khác hay bên ngoài Internet.
- [ ] Chỉ publish port nếu có yêu cầu truy cập từ ngoài Docker network.
- [ ] Host IP và host port được chọn phù hợp chính sách bảo mật và không xung đột.
- [ ] Cổng container đích khớp listener ứng dụng, không chỉ khớp `EXPOSE` metadata.
- [ ] Với Compose, phân biệt `ports` và `expose`; kiểm tra `docker compose config`.
- [ ] Với Swarm, hiểu target/published/ingress và giới hạn liên node.
- [ ] Đã tính đến Docker context từ xa, Docker Desktop/rootless và IPv6 nếu có.
- [ ] Đã có authentication/TLS/firewall/healthcheck/logging thích hợp.

### Sau khi tạo container

- [ ] `docker ps` và `docker port` phản ánh mapping dự kiến.
- [ ] App logs hoặc listener check xác nhận đúng cổng thực tế.
- [ ] Từ chính container, API/health endpoint hoạt động.
- [ ] Từ container khác cùng network, truy cập service bằng tên và cổng đúng.
- [ ] Từ host, chỉ cổng đã publish hoạt động như thiết kế.
- [ ] Từ bên ngoài, dịch vụ chỉ truy cập được theo các luồng được phê duyệt.
- [ ] TCP và UDP được kiểm tra riêng khi ứng dụng cần cả hai.
- [ ] Proxy/load balancer/healthcheck dùng đúng upstream IP hoặc DNS/cổng.
- [ ] Recreate, scale hoặc restart không làm client lệ thuộc IP/cổng động chưa được quản lý.
- [ ] Có bằng chứng thử kết nối và cách rollback mapping khi deploy lỗi.

## 18. Câu hỏi tự kiểm tra

1. **Cổng ứng dụng là gì?** Số cổng/giao thức mà tiến trình thực sự mở socket lắng nghe, đi kèm địa chỉ bind.
2. **Cổng container có phải luôn khác cổng ứng dụng không?** Không. Trong container một ứng dụng thông thường, chúng thường là cùng số; “container port” là góc nhìn network namespace/đích forwarding.
3. **Trong `-p 18080:8080`, số nào là cổng host?** `18080`.
4. **Ứng dụng chỉ lắng nghe 9090 nhưng mapping `-p 18080:8080` có tự chạy được không?** Không; target port 8080 không có listener phù hợp.
5. **`EXPOSE 8080` có tạo listener hay publish cổng không?** Không; nó là metadata của image.
6. **Có thể publish một cổng mà Dockerfile không khai báo EXPOSE không?** Có, nếu ứng dụng thực sự listen và network mode hỗ trợ.
7. **`-P` dựa vào thông tin nào để chọn cổng container?** Những port được khai báo `EXPOSE` trong image/config.
8. **Vì sao `127.0.0.1` trong container khác `127.0.0.1` trên Docker host?** Vì mỗi network namespace có loopback riêng trong chế độ bridge.
9. **Ứng dụng bind `127.0.0.1:8080` trong bridge có thể bị lỗi khi publish không?** Có; forwarding thường hướng đến IP mạng của container chứ không loopback container.
10. **Đặt app bind `0.0.0.0` có tự mở cổng public không?** Không; điều đó chỉ cấu hình listener trong namespace, đường vào phụ thuộc network/publish/routing.
11. **Tại sao hai container trên cùng user-defined bridge không cần host port cho giao tiếp nội bộ?** Chúng có thể dùng tên DNS và container port trên network chung.
12. **Container gọi `localhost:18080` có chắc tới published port của host không?** Không. `localhost` của container là chính container đó.
13. **Nếu Docker Engine nằm trên máy từ xa, host port được mở ở đâu?** Trên host chạy Docker daemon, không mặc định trên máy chạy Docker CLI.
14. **`ports` và `expose` trong Compose khác nhau thế nào?** `ports` publish tới host; `expose` chỉ khai báo cổng nội bộ, không tạo host mapping.
15. **Trong Compose dạng dài, `target` và `published` là gì?** `target` là cổng container, `published` là cổng host.
16. **TCP và UDP cùng số cổng có tự được publish cùng lúc không?** Không; phải cấu hình từng giao thức theo yêu cầu.
17. **Container host network có sử dụng `-p` như bridge không?** Không; tiến trình dùng network stack host và mapping kiểu bridge không áp dụng.
18. **`--network none` có cho phép truy cập host port thông thường không?** Không có endpoint mạng IP thông thường do Docker thiết lập.
19. **Swarm ingress publish port khác Docker bridge ở đâu?** Nó có cơ chế service-level routing mesh qua cluster, không chỉ một container trên một Engine.
20. **`docker port` trả mapping đúng có chứng minh HTTP server khỏe không?** Không; cần thử listener và HTTP/health endpoint.
21. **Vì sao `docker compose restart` có thể không áp dụng thay đổi `ports`?** Port mappings thường được thiết lập khi container được tạo; có thể phải recreate.
22. **Lỗi HTTP 404 có luôn là lỗi Docker port không?** Không. Đó thường là phản hồi từ HTTP server/router, nghĩa là request đã tới một thành phần HTTP.
23. **Vì sao dùng `-p 5432:5432` cho DB có thể rủi ro?** Có thể publish database trên các interface host ngoài dự kiến; nên chỉ mở khi có nhu cầu được bảo vệ.
24. **Hai container cùng chạy cổng 8080 có xung đột nhau không?** Thường không nếu chúng có network namespaces riêng; xung đột xảy ra khi cùng bind một host endpoint được publish.
25. **Kiểm tra những gì khi host curl thành công nhưng máy khác không truy cập được?** Host IP binding, firewall/cloud security group, route, proxy, IPv4/IPv6 và chính sách truy cập.
26. **Nếu Dockerfile thêm EXPOSE 9090 nhưng app vẫn listen 8080, có cần cập nhật mapping không?** Mapping phải hướng tới listener thực tế 8080, trừ khi đổi cấu hình ứng dụng.
27. **Tại sao DNS phân giải đúng service name vẫn chưa đủ?** Cổng, listener, ứng dụng và network policy vẫn có thể sai.
28. **Trình tự chẩn đoán tốt là gì?** Kiểm tra app listener → trong container → từ network chung → từ Docker host → từ client ngoài.

**Ghi nhớ:** **Cổng ứng dụng** là nơi tiến trình thực sự lắng nghe; **cổng container** là đích trong network namespace của container (thường trùng cổng ứng dụng); **cổng máy chủ** chỉ tồn tại như một điểm publish khi cấu hình Docker/Compose và network mode hỗ trợ. `EXPOSE` không mở cổng, `-p HOST_PORT:CONTAINER_PORT` không tự đổi cấu hình ứng dụng, và `localhost` luôn thuộc namespace của phía đang gọi. Chọn địa chỉ bind, port mapping và chính sách truy cập theo đúng vị trí client; kiểm chứng từ từng lớp để triển khai có thể vận hành và an toàn.

