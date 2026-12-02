# Kết nối giữa các container mà không công bố cổng ra máy chủ

## 1. Vì sao hai container có thể giao tiếp dù không dùng `-p`?

Trong ứng dụng nhiều thành phần, web frontend thường gọi API, API gọi database hoặc message broker. Những kết nối này diễn ra **giữa các container**, không nhất thiết phải đi qua cổng công bố trên máy chủ Docker (*published host port*).

Giả sử hai container `web` và `api` nằm trên cùng một **user-defined bridge network**. Nếu API đang lắng nghe TCP port `8080` trên interface mạng của nó, web có thể gọi:

```text
http://api:8080/
```

Ngay cả khi lệnh chạy API **không có `-p`** và Compose **không khai báo `ports:`**. Tên `api` được Docker DNS giải quyết thành địa chỉ của container trên mạng chung, còn `8080` là **cổng bên trong container đích**.

```mermaid
flowchart LR
    subgraph H["Một Docker Engine / host"]
      subgraph N["User-defined bridge: app-net"]
        W["Container web<br/>client"] -->|"http://api:8080"| A["Container api<br/>listen 0.0.0.0:8080"]
        A -->|"db:5432"| D["Container db<br/>listen 5432"]
      end
      P["Host port mapping"]
    end
    N -. "Không cần -p cho traffic nội bộ" .-> P
```

**Phân biệt ba việc:**

1. **Ứng dụng lắng nghe một cổng** — chương trình mở socket trong network namespace container.
2. **Container khác kết nối tới cổng đó** — thông qua mạng Docker mà hai container cùng tham gia.
3. **Docker công bố cổng ra máy chủ** — thêm đường vào từ host hoặc những client được phép tới host port bằng `-p`/`--publish`.

Chúng liên quan nhưng không đồng nghĩa nhau. Cổng nội bộ không phải “đóng” chỉ vì chưa publish; cũng không tự biến thành cổng công khai chỉ vì xuất hiện trong Dockerfile.

## 2. Cổng nội bộ, cổng host và địa chỉ bind

Một kết nối TCP dùng **địa chỉ đích và cổng đích**. Với Docker bridge, cần hiểu:

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **Container port** | `8080` của API | Cổng server mở trong network namespace của container |
| **Container IP** | `172.19.0.3` (minh họa) | Địa chỉ của container trên một Docker network; có thể thay đổi |
| **Container/service name** | `api` | Tên DNS nội bộ được hỗ trợ trên user-defined network |
| **Host port** | `18080` | Cổng trên Docker host khi **có** port publishing |
| **Published mapping** | `127.0.0.1:18080:8080` | Host loopback port `18080` chuyển vào container port `8080` |
| **Listener bind address** | `0.0.0.0:8080` | Ứng dụng nhận kết nối đến các interface IPv4 của network namespace container |

Nếu hai container cùng network, client gọi `http://api:8080` — **không gọi `localhost:18080` và không phải dùng host port**. Docker DNS và routing của network đưa request đến container đích.

### 2.1. Tại sao server thường phải bind `0.0.0.0`?

Ví dụ một server trong container:

```bash
# Chỉ nhận kết nối từ chính network namespace của container.
python -m http.server 8080 --bind 127.0.0.1

# Nhận kết nối IPv4 qua các interface của container.
python -m http.server 8080 --bind 0.0.0.0
```

Ở chế độ đầu, server chỉ nghe **loopback của container**; container khác dù cùng network thông thường vẫn không truy cập được qua địa chỉ mạng của server. Ở chế độ sau, server có thể nhận kết nối đến IP của container trên bridge, nếu network và chính sách truy cập cho phép.

`0.0.0.0` trong lệnh server là **địa chỉ bind**, không phải URL đích mà client cần gọi. Container khác gọi tên `api` hoặc IP phù hợp, không gửi request đến `0.0.0.0`.

Trên IPv6, ứng dụng còn có thể dùng listener và binding khác, ví dụ `::`; hành vi dual-stack phụ thuộc ứng dụng, kernel và cấu hình Docker network. Ví dụ trong bài tập trung vào IPv4 để tránh trộn hai vấn đề.

### 2.2. `localhost` luôn phụ thuộc vị trí tiến trình

`localhost` hoặc `127.0.0.1` trong container A trỏ về **container A**, không trỏ tới container B. `localhost` của Linux host trỏ tới host; `localhost` trên máy developer khi dùng remote Docker context lại là máy developer, không phải server từ xa.

Vì vậy:

```text
Trong container frontend:
  http://localhost:8080  -> chính container frontend
  http://api:8080        -> container/service api cùng Docker network

Trên host:
  http://127.0.0.1:18080 -> container api CHỈ KHI đã publish host port này
```

Không đổi `api` thành `localhost` chỉ vì hai container cùng chạy trên một máy chủ.

## 3. User-defined bridge: mạng chung và Docker DNS nội bộ

Trên Docker Engine Linux thông thường, container không khai báo network được gắn vào mạng `bridge` mặc định. Để giao tiếp có **name resolution** rõ ràng và khả năng quản lý tách biệt, cách thực hành tốt là tạo **user-defined bridge network**.

```bash
docker network create --driver bridge app-net
docker network ls
docker network inspect app-net
```

Khi các container cùng tham gia `app-net`:

- Mỗi container được cấp IP và route trên mạng đó theo cấu hình Engine.
- Docker cung cấp cơ chế **DNS nội bộ**, giúp tra tên container hoặc network alias thay vì giữ IP cố định.
- Các container được phép giao tiếp qua những cổng mà chương trình đích đang nghe; **không cần publish** từng port để container cùng mạng gọi nhau.
- Một container có thể tham gia **nhiều Docker networks** để kết nối tới những nhóm dịch vụ khác nhau.

### 3.1. Default bridge và user-defined bridge không giống nhau

| Đặc điểm | Default `bridge` | User-defined `bridge` |
|---|---|---|
| Tạo mạng | Engine thường có sẵn | `docker network create ...` |
| DNS tự động bằng tên container | Không có cơ chế khám phá tên tự động như user-defined bridge; cách cũ dựa vào legacy links | Có Docker embedded DNS cho tên/alias |
| Cách quản lý nhóm ứng dụng | Nhiều container có thể cùng chia sẻ bridge mặc định | Dễ cô lập theo project/dịch vụ |
| Kết nối container với network lúc chạy | Theo network mode được chọn | Hỗ trợ attach/detach với `docker network connect/disconnect` |
| Có cần `-p` để hai container nói chuyện? | Không phải vì cùng bridge mà cần publish; khám phá địa chỉ/tên có thể khó hơn | **Không**; dùng tên và container port |

Mục tiêu của bài là luồng **container → container**. Nếu cần hỗ trợ tên service, ưu tiên user-defined bridge hoặc mạng mặc định được Compose tạo cho project. Legacy `--link` không phải hướng triển khai mới nên ưu tiên.

### 3.2. Phạm vi của network name

Tên `api` chỉ được Docker DNS phân giải đúng khi client nằm trên **network mà api tham gia**, hoặc có network alias thích hợp. Hai container ở hai network khác nhau không tự khám phá và gọi được nhau chỉ vì cùng host.

Địa chỉ nội bộ mà `docker network inspect` hiển thị có thể thay đổi khi container được recreate. Vì thế hostname/service name là **hợp đồng kết nối tốt hơn** so với hardcode `172.x.x.x`.

## 4. Thực hành tự chứa: gọi HTTP giữa hai container, không publish cổng

Ví dụ dùng `python:3.13-alpine` làm HTTP server và `alpine:3.20` làm client. Không cần Dockerfile, source repo hoặc cài thêm thư viện. Cần Docker CLI/Engine hoạt động và có thể pull image nền nếu chưa có trong máy.

**Trước khi bắt đầu:** chỉ sử dụng tài nguyên lab mới có tên `private-net-lab` và `private-api-lab`. Nếu tên đã tồn tại, kiểm tra owner rồi chọn tên khác; đừng xóa một ứng dụng đang chạy chỉ để giải phóng tên.

### 4.1. Bước 1 — Tạo network riêng

```bash
docker network create --driver bridge private-net-lab
docker network inspect private-net-lab
```

Ví dụ được viết theo POSIX shell (Linux/macOS). Với PowerShell, chuyển các lệnh nhiều dòng thành một dòng hoặc dùng cách nối dòng của PowerShell. Mọi thao tác diễn ra trên **Docker Engine mà Docker context hiện tại trỏ tới**.

### 4.2. Bước 2 — Chạy API server không dùng `-p`

```bash
docker run -d \
  --name private-api-lab \
  --network private-net-lab \
  python:3.13-alpine \
  sh -c 'mkdir -p /site && printf "private-api-ok\n" > /site/index.html && exec python -m http.server 8080 --bind 0.0.0.0 --directory /site'
```

Chú ý lệnh chạy **không có `-p`, `--publish` hoặc `-P`**. HTTP server vẫn lắng nghe port `8080` trong container. `exec` thay shell bằng process Python để khi dừng container, Docker gửi tín hiệu tới tiến trình chính phù hợp hơn.

Đọc trạng thái:

```bash
docker ps --filter name=private-api-lab
docker logs --tail 20 private-api-lab
docker port private-api-lab
```

Vì chưa publish port, `docker port private-api-lab` thông thường **không có ánh xạ host port** để hiển thị. Điều này chỉ chứng minh Docker không công bố cổng, **không chứng minh server chưa mở socket 8080**.

### 4.3. Bước 3 — Container thứ hai gọi API qua DNS nội bộ

```bash
docker run --rm \
  --network private-net-lab \
  alpine:3.20 \
  wget -qO- http://private-api-lab:8080/
```

Output dự kiến:

```text
private-api-ok
```

Lúc này có hai network namespaces và hai container độc lập, nhưng chúng chia sẻ mạng `private-net-lab`. Docker DNS giải tên `private-api-lab` thành địa chỉ phù hợp trên network; BusyBox `wget` trong Alpine gọi **container port 8080** trực tiếp.

**Không có giai đoạn nào cần gọi host port.** Một container có thể phục vụ HTTP cho container khác mà không xuất hiện đường vào từ cổng host đã publish.

Nếu lệnh chạy trước khi server sẵn sàng, có thể gặp `connection refused` tạm thời. Đọc `docker logs private-api-lab`, xác minh server lắng nghe, rồi thử lại; trong hệ thống thật cần healthcheck/readiness thay vì chỉ dựa vào thứ tự start.

### 4.4. Bước 4 — Chứng minh name resolution phụ thuộc network

Thử một client **không tham gia** `private-net-lab`:

```bash
docker run --rm --network bridge alpine:3.20 \
  wget -qO- http://private-api-lab:8080/
```

Trong cấu hình lab tiêu chuẩn, lệnh này thất bại vì container ở default bridge **không có Docker DNS mapping cho tên `private-api-lab` thuộc mạng riêng**. Mã thoát khác 0 là kết quả dự kiến, không cần sửa bằng cách publish host port.

Nếu đã cấu hình DNS ngoài hoặc network đặc biệt, thông báo có thể khác. Chỉ kết luận sau khi kiểm tra network memberships và resolver; **không lấy một mã lỗi duy nhất làm quy luật cho mọi host**.

### 4.5. Bước 5 — Xác minh cấu hình và đường đi

```bash
# Xem container tham gia mạng nào và IP nào được gán.
docker inspect private-api-lab \
  --format '{{json .NetworkSettings.Networks}}'

# Xem mạng và các container đang tham gia.
docker network inspect private-net-lab

# Xem Docker có publish bất kỳ host port nào không.
docker inspect private-api-lab \
  --format '{{json .NetworkSettings.Ports}}'
```

Trường `.NetworkSettings.Ports` có thể rỗng hoặc thể hiện một số container ports chưa được bind host tùy image và cấu hình; **không được nhầm một entry `8080/tcp` với host mapping như `0.0.0.0:18080->8080/tcp`**. Điều cần tìm là `HostIp`/`HostPort` đã được cấp hay chưa.

Để xác minh tên DNS, có thể xem resolver của một container trên cùng network:

```bash
docker run --rm --network private-net-lab alpine:3.20 \
  cat /etc/resolv.conf
```

Trên mạng tự tạo, Docker thường cung cấp embedded DNS tại `127.0.0.11` trong container. Đó là địa chỉ resolver **nội bộ container**, không phải IP của API hay địa chỉ DNS mà nên hardcode vào ứng dụng.

### 4.6. Bước 6 — Dọn đúng lab

```bash
docker stop private-api-lab
docker rm private-api-lab
docker network rm private-net-lab
```

Chỉ xóa tài nguyên mà bạn tạo ở phần thực hành. Nếu network còn được container khác tham chiếu, Docker có thể từ chối xóa; dùng `docker network inspect` để xác định chủ sở hữu thay vì ép xóa.

## 5. `EXPOSE`, `--expose`, `-p` và `-P` khác nhau thế nào?

Đây là nguồn nhầm lẫn phổ biến nhất trong bài toán “không công bố cổng”.

| Cú pháp | Tác dụng | Có tạo host port mapping? | Bắt buộc để container cùng network gọi nhau? |
|---|---|---|---|
| `EXPOSE 8080` trong Dockerfile | Metadata mô tả cổng ứng dụng dự kiến lắng nghe | **Không** | **Không** |
| `docker run --expose 8080` | Khai báo thêm metadata exposed port cho container | **Không** | **Không** |
| `docker run -p 18080:8080` | Publish port 8080 của container qua host port 18080 | **Có** | **Không** |
| `docker run -p 127.0.0.1:18080:8080` | Publish qua host loopback IPv4, theo phạm vi cấu hình | **Có** | **Không** |
| `docker run -P` | Publish các exposed ports sang host ports được Docker chọn | **Có** | **Không** |
| `ports:` trong Compose | Khai báo host port mappings | **Có** | **Không** |
| `expose:` trong Compose | Khai báo container ports được mô tả cho các service, không publish lên host | **Không** | **Không** |

Ví dụ Dockerfile:

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
EXPOSE 8080
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
```

Ngay cả khi **xóa dòng `EXPOSE 8080`**, server vẫn có thể hoạt động và được container cùng network truy cập qua port 8080. Ngược lại, khai báo `EXPOSE 8080` nhưng không chạy chương trình lắng nghe sẽ **không tạo HTTP server**.

Một số công cụ khám phá mạng hoặc sinh cấu hình dùng metadata `EXPOSE`/`expose` làm thông tin mô tả. Tuy nhiên kết nối thực tế vẫn phụ thuộc socket đang lắng nghe, Docker network, DNS, route và chính sách truy cập.

## 6. Docker Compose: giao tiếp nội bộ không cần `ports:`

Docker Compose mặc định tạo network cho project và cung cấp tên DNS theo **service name**. Hai service có thể liên hệ bằng tên nội bộ mà không cần publish port nào ra host.

Ví dụ file `compose.yaml`:

```yaml
services:
  api:
    image: python:3.13-alpine
    command:
      - sh
      - -c
      - 'mkdir -p /site; printf "compose-private-ok\n" > /site/index.html; exec python -m http.server 8080 --bind 0.0.0.0 --directory /site'
    # Không có ports:; expose: cũng không bắt buộc.

  client:
    image: alpine:3.20
    command: ["wget", "-qO-", "http://api:8080/"]
```

Chạy trong thư mục có `compose.yaml`:

```bash
docker compose up -d api
docker compose ps
docker compose run --rm client
```

Kết quả kỳ vọng từ client:

```text
compose-private-ok
```

Trong Compose, client và API cùng tham gia mạng mặc định của project; `api` được Docker DNS giải tới container API. Lời gọi dùng **port 8080 của service**, không dùng host port. Không cần `links`, `container_name` hoặc IP tĩnh để giải quyết service discovery thông thường.

Các điều cần lưu ý:

1. Tên DNS ổn định nên là **tên service**; IP container có thể thay khi `docker compose up --force-recreate` hoặc rollout.
2. `docker compose up -d api` chỉ khởi động container, không chắc API đã sẵn sàng ở mili-giây tiếp theo. Nếu client lỗi kết nối ban đầu, kiểm tra logs và readiness rồi thử lại.
3. `docker compose run --rm client` tạo container chạy một lần, rồi xóa nó; không cần mở published port.
4. Mặc định Compose network phục vụ các service trong cùng project. Hai Compose projects khác nhau không tự chia sẻ network DNS chỉ vì chúng chạy trên cùng host.
5. `docker compose down` dọn container/network do project này quản lý; chỉ thực hiện trong đúng thư mục/project lab, không dùng cho ứng dụng production đang phục vụ.

### 6.1. Có cần thêm `expose: ["8080"]`?

Không bắt buộc để API nhận kết nối từ service khác. Nếu muốn mô tả cổng nội bộ trong Compose:

```yaml
services:
  api:
    image: python:3.13-alpine
    expose:
      - "8080"
```

`expose` không giống `ports` và không tạo host port mapping. Thậm chí nếu không có `expose`, container khác trên mạng chung vẫn có thể truy cập **những cổng mà server đích thực sự mở**.

### 6.2. Vừa có kết nối nội bộ vừa muốn host truy cập API thì sao?

Chỉ khi cần host truy cập (ví dụ developer test trong browser), mới bổ sung:

```yaml
services:
  api:
    image: python:3.13-alpine
    ports:
      - "127.0.0.1:18080:8080"
```

Khi đó:

- Container khác vẫn gọi `http://api:8080/`.
- Host có thể gọi `http://127.0.0.1:18080/` theo mapping.
- **Host port 18080** không phải cổng để service khác trong mạng Docker bắt buộc sử dụng.

Đây chỉ là mảnh cấu hình minh họa cho ý nghĩa `ports`; nếu dùng riêng để chạy thì cần bảo đảm API thực sự có lệnh mở port 8080.

## 7. Thiết kế nhiều network: chỉ container nào cần nói chuyện mới chia sẻ mạng

Một mạng chung duy nhất đủ cho lab, nhưng production thường cần giới hạn **ai có thể nối tới ai**. Ví dụ kiến trúc frontend → API → database:

```mermaid
flowchart LR
    subgraph FN["frontend-net"]
      F["frontend"]
      A["api"]
      F -->|"api:8080"| A
    end
    subgraph BN["backend-net"]
      A2["api (cùng container)"]
      DB["database"]
      A2 -->|"db:5432"| DB
    end
    A -. "API tham gia cả hai network" .-> A2
```

Compose file minh họa mạng riêng:

```yaml
services:
  frontend:
    image: nginx:alpine
    networks:
      - frontend_net

  api:
    image: python:3.13-alpine
    command: ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
    networks:
      - frontend_net
      - backend_net

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD: "LAB_ONLY_NOT_A_REAL_SECRET"
    networks:
      - backend_net

networks:
  frontend_net:
  backend_net:
    internal: true
```

Đây là **ví dụ mô tả topology**, không phải một stack production: frontend chưa được cấu hình reverse proxy; API Python chưa nói chuyện với PostgreSQL; password lab không được dùng ngoài thử nghiệm. Với database thật, cần quản lý secret và volume bền vững riêng.

Ý nghĩa topology:

- Frontend và API cùng `frontend_net`, nên frontend có thể tìm `api`.
- API và DB cùng `backend_net`, nên API có thể tìm `db`.
- Frontend **không trực tiếp tham gia `backend_net`**, nên không có kết nối trực tiếp qua mạng này tới DB.
- `internal: true` yêu cầu network kiểu cách ly mạng ngoài theo khả năng driver; nó không có nghĩa DB tự có authentication hoặc dữ liệu được mã hóa.

**Lưu ý về an toàn:** Docker network membership giảm bề mặt kết nối nhưng không phải ranh giới tin cậy tuyệt đối. Với container có quyền điều khiển Docker daemon, network topology có thể bị thay đổi; một container có nhiều network còn có thể trở thành trung gian chuyển tiếp nếu cấu hình ứng dụng/OS cho phép. Dùng thêm auth, TLS, secrets, firewall/network policy và least privilege.

### 7.1. Network alias

Nếu một service muốn được gọi bằng tên logic khác tên container:

```bash
docker network create alias-lab
docker run -d --name api-real --network alias-lab \
  --network-alias api.internal \
  python:3.13-alpine python -m http.server 8080 --bind 0.0.0.0

docker run --rm --network alias-lab alpine:3.20 \
  wget -qO- http://api.internal:8080/
```

Server trong ví dụ trả danh sách thư mục HTML, không phải chuỗi cố định. Network alias hoạt động trong phạm vi network đã khai báo. Không sử dụng domain `api.internal` với kỳ vọng DNS ngoài Docker tự tạo bản ghi tương ứng.

Dọn tài nguyên minh họa khi chắc chắn chúng thuộc lab: `docker stop api-real`, `docker rm api-real`, `docker network rm alias-lab`.

## 8. Không publish port có phải hoàn toàn cách ly khỏi host và Internet?

**Không.** “Không publish” chỉ có nghĩa bạn không yêu cầu Docker thiết lập **host port mapping** thông qua `-p`/`ports`. Nó **không đồng nghĩa**:

- Container khác trên cùng network bị cấm kết nối tới port.
- Docker host không thể truy cập IP container trong mọi cấu hình.
- Container không thể kết nối **ra ngoài** Internet.
- Dịch vụ bên trong container đã có authentication hoặc TLS.
- Mọi container trên host đều không thể đọc lưu lượng hoặc truy cập Docker API.

### 8.1. Host Linux có thể có route tới container IP

Trên Docker Engine chạy trực tiếp trên Linux, host thường có interface bridge/routing liên quan tới mạng container. Trong nhiều cấu hình, **tiến trình trên host** có thể kết nối trực tiếp tới IP container dù chưa publish cổng, nếu listener và firewall cho phép.

Trên Docker Desktop với Linux containers trên macOS/Windows, bridge nằm trong môi trường Linux VM, nên host OS thường **không route trực tiếp** tới container IP. Cách host truy cập thông thường là publish port.

Điều này quan trọng khi đánh giá bảo mật: **không publish không phải tuyên bố “host chắc chắn không bao giờ truy cập được”**. Phạm vi đúng phải kiểm tra theo backend mạng và vị trí client.

### 8.2. Container vẫn có thể outbound

Mạng bridge thông thường cho container đi ra ngoài qua route/NAT phù hợp. Một API không publish host port vẫn có thể gọi package registry, external HTTP API hoặc database trên mạng khác nếu routing và policy cho phép.

Để chủ động hạn chế outbound, xem xét `internal` network và các kiểm soát egress của host/orchestrator, nhưng cần kiểm tra cách thực thi thực tế theo Docker network driver. Một container cũng có thể được nối vào **nhiều mạng**, trong đó có mạng có egress.

### 8.3. Nội bộ mạng vẫn cần xác thực

Không publish database port ra host là thực hành giảm bề mặt truy cập ngoài mạng Docker. Nhưng nếu một container bị chiếm quyền và nó nằm trên cùng network với database, nó có thể mở kết nối tới database port. Do đó database vẫn cần credentials, quyền tối thiểu, kiểm soát TLS khi cần và theo dõi truy cập.

## 9. Điều gì khác khi chuyển sang Docker Desktop hoặc máy chủ khác?

### 9.1. Linux native so với Docker Desktop

| Tình huống | Linux Docker Engine native | Docker Desktop (Linux containers) |
|---|---|---|
| Hai container cùng user-defined bridge gọi `api:8080` | Có theo Docker DNS/network | Có theo nguyên tắc Docker DNS/network bên trong Linux VM |
| Có cần host port publishing cho container→container? | Không | Không |
| Host OS truy cập container IP trực tiếp | Có thể trong nhiều cấu hình, tùy route/firewall | Thường không, vì bridge nằm trong Linux VM |
| Browser host truy cập API | Publish port hoặc route đặc biệt theo môi trường | Publish port là cách thông dụng |
| Container gọi dịch vụ host | Host gateway/address phù hợp; `host.docker.internal` có thể cần mapping | Thường dùng `host.docker.internal` khi được hỗ trợ |

Với Docker Desktop, Docker CLI và Engine thường phối hợp qua VM/network backend. Tuy nhiên **một kết nối container→container trên cùng user-defined network vẫn dùng tên và container port**, không cần chạy vòng ra host loopback.

### 9.2. Hai container ở hai Docker Engines khác nhau

User-defined **bridge** thường chỉ cung cấp kết nối trong phạm vi **một Docker Engine/host**. Một container trên server A không tự phân giải tên container trên server B chỉ vì hai bên cùng tạo network tên `app-net`.

Nếu ứng dụng phân tán qua nhiều máy:

- Dùng một network driver/orchestrator hỗ trợ **multi-host networking** (ví dụ overlay network trong những môi trường Docker phù hợp), hoặc
- Cung cấp service discovery, ingress/service endpoints, load balancer và routing xuyên host phù hợp, hoặc
- Sử dụng một endpoint DNS/IP được quản trị qua hạ tầng mạng thay vì trông chờ tên local Docker bridge.

Đừng dùng `docker network create --driver bridge app-net` trên hai host và suy luận hai mạng đã kết nối với nhau. Cùng tên network **không tạo tunnel hay service discovery xuyên host**.

### 9.3. Remote Docker context

Nếu laptop dùng `docker context use remote-server`, mọi lệnh `docker run`/`docker network create` sẽ thao tác trên Docker Engine ở remote server. Client container đang chạy ở remote server gọi service nội bộ theo network của **server đó**; `localhost` trên laptop là một nơi khác.

Luôn chạy:

```bash
docker context show
docker info --format 'Name={{.Name}} OS={{.OSType}}'
docker network ls
```

trước khi kết luận “Docker không kết nối được”, nhất là khi local và remote có các container/network trùng tên.

## 10. Quy trình chẩn đoán từ DNS đến TCP rồi ứng dụng

Khi container A không gọi được B, hãy kiểm tra theo **từng lớp**:

```mermaid
flowchart TD
    S["Client muốn gọi http://api:8080"] --> D{"Có cùng Docker network?"}
    D -->|"Không"| DN["Nối đúng network / sửa Compose networks"]
    D -->|"Có"| N{"DNS giải tên api?"}
    N -->|"Không"| NN["Kiểm tra service/container name, alias, DNS"]
    N -->|"Có"| T{"TCP kết nối tới port 8080?"}
    T -->|"Không"| TT["Ứng dụng bind, port, process, firewall"]
    T -->|"Có"| H{"HTTP trả kết quả mong đợi?"}
    H -->|"Không"| HH["Ứng dụng, path, auth, readiness, logs"]
    H -->|"Có"| OK["Kết nối nội bộ hoạt động"]
```

### 10.1. Bước 1 — Kiểm tra Docker context và network membership

```bash
docker context show
docker network ls
docker network inspect private-net-lab
docker inspect private-api-lab --format '{{json .NetworkSettings.Networks}}'
```

Các tên trong lệnh dành cho lab ở phần 4; nếu đã dọn hoặc dùng hệ thống thật, thay bằng network/container còn tồn tại. Docker network membership chỉ ra client và server có giao điểm network hay không.

### 10.2. Bước 2 — Kiểm tra DNS và route từ **bên trong client**

```bash
docker run --rm --network private-net-lab alpine:3.20 \
  sh -c 'cat /etc/resolv.conf; cat /etc/hosts'

docker run --rm --network private-net-lab alpine:3.20 \
  nslookup private-api-lab
```

BusyBox trong Alpine thường cung cấp `nslookup`, nhưng hành vi tra cứu có thể khác theo phiên bản image. Nếu không có công cụ, dùng một image debug phù hợp/được tổ chức cho phép; đừng cài packet analyzer vào image production chỉ để kiểm tra DNS.

### 10.3. Bước 3 — Kiểm tra TCP/HTTP và trạng thái server

```bash
docker ps -a --filter name=private-api-lab
docker logs private-api-lab

docker run --rm --network private-net-lab alpine:3.20 \
  wget -S -O- http://private-api-lab:8080/
```

Nếu DNS giải được nhưng TCP refused, kiểm tra server có chạy, lắng nghe port nào và bind `0.0.0.0` hay `127.0.0.1`. Nếu kết nối được nhưng trả `404`/`500`, đó thường là vấn đề **ứng dụng/path**, không phải yêu cầu phải publish host port.

Một số image tối giản không chứa `ss`, `netstat` hoặc shell; có thể dùng container debug cùng network hoặc công cụ quan sát từ host có quyền, thay vì thêm công cụ vào image ứng dụng chỉ vì một lần debug.

### 10.4. Bước 4 — Xác minh host port có thực sự không được publish

```bash
docker port private-api-lab
docker inspect private-api-lab \
  --format 'Ports={{json .NetworkSettings.Ports}}'
```

Nếu không có mapping, đó là đúng yêu cầu **không công bố cổng ra máy chủ**. Không thêm `-p` chỉ để chữa lỗi `api:8080` giữa hai container; hãy sửa đúng DNS, network membership, port đích hoặc listener.

## 11. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân hay gặp | Hướng xử lý |
|---|---|---|
| `wget http://api:8080` báo tên không tìm thấy | Hai container không cùng network; sai service name | Kiểm tra network, dùng tên service/alias đúng |
| DNS giải được nhưng `Connection refused` | Server không chạy, bind loopback, dùng sai port | Kiểm tra logs/listener, bind phù hợp `0.0.0.0` |
| Container gọi `localhost:8080` nhưng không thấy API | `localhost` trỏ về chính client | Gọi `http://api:8080` trên network chung |
| API không có `EXPOSE 8080` nên người học tưởng không thể gọi | Nhầm metadata EXPOSE với socket/network | Không cần EXPOSE; cần server thực sự lắng nghe |
| Dockerfile có `EXPOSE 8080` nhưng request vẫn lỗi | Ứng dụng chưa lắng nghe hoặc mạng sai | Xem process, bind, DNS, firewall |
| `docker port api` không trả mapping | Không dùng `-p` hoặc `ports:` | Đây là hành vi mong muốn cho dịch vụ chỉ dùng nội bộ |
| Thêm `-p` rồi client vẫn không giải được `api` | Host publishing không tạo DNS chung giữa các container | Nối client vào đúng network |
| Hai Compose projects đều có service `api` nhưng không gọi nhau | Network project mặc định tách biệt | Dùng network chung được quản trị, alias tránh xung đột |
| Host macOS không mở được IP `172.x.x.x` | IP bridge nằm trong Docker Desktop Linux VM | Đây không phải endpoint host được hỗ trợ thông thường; publish nếu cần |
| Host Linux có thể gọi IP container dù chưa `-p` | Host có route tới bridge; không publish không đồng nghĩa host bị chặn | Kiểm tra firewall/routing và yêu cầu bảo mật thực |
| Container kết nối được ra Internet dù chưa publish | Outbound traffic khác inbound publishing | Thiết kế egress policy/`internal` network nếu cần |
| Dùng `ports:` để database hoạt động giữa service | Publish không bắt buộc cho kết nối nội bộ | Bỏ mapping nếu không có client ngoài network cần dùng |
| API container có hai network và frontend vẫn gọi DB qua API | API có thể làm trung gian ở tầng ứng dụng | Tách quyền, auth/TLS, chính sách truy cập, không chỉ network |
| Service chạy trên host B không tìm được hostname của container host A | Bridge network không tự xuyên host | Dùng multi-host networking/service discovery thích hợp |
| Compose client chạy quá sớm và timeout | Service API chưa ready | Healthcheck và retry có kiểm soát |
| Trùng tên/alias gây sai đích | Nhiều endpoint dùng chung alias trên network | Quy hoạch tên network/service và kiểm tra kết quả DNS |

## 12. Tối ưu kiến trúc: port nào cần publish?

Một dự án ba lớp có thể có chiến lược:

| Thành phần | Ai phải truy cập? | Kết nối đề xuất | Có cần host port mapping? |
|---|---|---|---|
| Reverse proxy / ingress | Người dùng bên ngoài | Host/ingress → proxy | **Có**, tại điểm vào phù hợp |
| Web frontend nếu chỉ được proxy gọi | Reverse proxy | Proxy → `frontend:PORT` cùng network | Không |
| Backend API nội bộ | Frontend hoặc reverse proxy | `api:8080` trên network chung | Không, nếu không có client host trực tiếp |
| PostgreSQL / Redis | Chỉ API/worker được phép | `db:5432` hoặc `redis:6379` trên backend network | Thường **không** |
| Worker nội bộ | Message broker/API | Service name/container port | Thường không |
| Metrics endpoint chỉ nội bộ | Collector cùng network | `service:METRICS_PORT` | Không nếu collector ở cùng network |

Nếu một công cụ vận hành cần truy cập database từ host, cân nhắc kênh có kiểm soát (tunnel, proxy, admin job gắn network phù hợp) thay vì publish database ra toàn bộ interface host. **Không publish** giúp giảm các đường truy cập từ bên ngoài Docker network, nhưng vẫn phải bảo vệ các port nội bộ.

### 12.1. Checklist trước khi phát hành

1. Dịch vụ chỉ cần kết nối nội bộ có nằm trên **mạng phù hợp** không?
2. Client có dùng **tên service và container port**, không hardcode container IP hoặc host port?
3. Server có lắng nghe interface và port phù hợp, tránh bind loopback khi cần traffic qua bridge?
4. Có thể **bỏ `ports:`/`-p`** đối với database, cache, worker API không cần host client?
5. Các service nhạy cảm có network segmentation, authentication, TLS và secrets đúng mức không?
6. Image và Compose có vô tình khai báo `-P` hoặc auto publish port không?
7. Hệ thống đang chạy trong một Engine, nhiều Engines hay orchestrator đa host? DNS/service discovery đã phù hợp chưa?
8. Đã kiểm tra kết nối từ **container client thực** và kiểm tra cổng host không bị publish ngoài ý muốn chưa?
9. Nếu cần truy cập từ host, phạm vi bind host IP, firewall và TLS đã được rà soát chưa?
10. Có healthcheck, logs và quy trình điều tra DNS/TCP/HTTP mà không mở thêm cổng công khai không?

## 13. Câu hỏi tự kiểm tra

1. Vì sao hai container cùng user-defined bridge có thể gọi nhau dù không dùng `docker run -p`?
2. `8080` trong `http://api:8080` là host port hay container port?
3. Một server chỉ bind `127.0.0.1:8080` trong container B có dễ được container A gọi qua Docker bridge không? Vì sao?
4. `EXPOSE 8080`, `--expose 8080` và `-p 18080:8080` khác nhau ở đâu?
5. Trong Compose, nếu bỏ hoàn toàn `ports:` và `expose:`, service A còn gọi service B trên port ứng dụng mở không?
6. Tại sao gọi `localhost` từ container client không tìm được server trong container khác?
7. Vì sao dùng `docker network create app-net` phù hợp hơn chỉ dựa vào default bridge cho DNS container?
8. Nếu client và server không cùng Docker network, thêm `-p` ở server có tự giải quyết DNS tên service của client không?
9. Việc `docker port` không trả host mapping có chứng minh TCP port server bên trong container đã đóng không?
10. Không publish database port có làm database không còn cần password và quyền truy cập không?
11. Docker host Linux có thể truy cập trực tiếp IP của container không publish trong trường hợp nào? Docker Desktop khác gì?
12. Container không publish port có thể gửi HTTP request ra Internet không?
13. Hai Docker Engines trên hai host cùng có bridge tên `app-net` có tự tạo một network chung không?
14. Vì sao nên dùng service name thay vì cố định địa chỉ `172.x.x.x` khi container được recreate?
15. Khi DNS giải đúng tên nhưng request trả `500`, nên kiểm tra tầng nào trước khi thêm host port mapping?
16. Với kiến trúc frontend → API → database, thành phần nào thực sự cần host port publishing?

### Gợi ý đối chiếu

- **Câu 1–3:** Container cùng mạng có routing và Docker DNS; `8080` là container port. Listener chỉ bind loopback không nhận traffic qua interface bridge của container.
- **Câu 4–6:** `EXPOSE`/`expose` là metadata, `-p` publish host port; giao tiếp nội bộ không cần khai báo metadata. `localhost` gắn với network namespace của client.
- **Câu 7–9:** User-defined bridge hỗ trợ name resolution. Publish host port không cấp DNS cho network khác; `docker port` trống không chứng minh ứng dụng không nghe.
- **Câu 10–12:** Không publish giảm bề mặt inbound nhưng không thay auth, firewall hoặc egress policy; host Linux có thể có route tới container IP, Desktop thường khác.
- **Câu 13–14:** Bridge là mạng phạm vi một Docker Engine, trùng tên không tạo multi-host overlay; tên service ổn định hơn IP container.
- **Câu 15–16:** HTTP 500 gợi ý vấn đề ứng dụng; chỉ ingress/reverse proxy hoặc endpoint thật sự cần client bên ngoài mới phải publish host port.

**Kết luận:** Để container kết nối với container **không cần công bố cổng ra máy chủ**. Điều kiện cốt lõi là hai container có network phù hợp, client dùng **tên service + container port**, server lắng nghe trên interface nhận được traffic và các chính sách truy cập cho phép. `EXPOSE` không mở cổng host; `-p` là cơ chế riêng khi muốn có đường vào từ host/bên ngoài. Tách đúng hai luồng này giúp triển khai Docker và Compose với topology rõ ràng, giảm bề mặt tấn công, tránh lệ thuộc IP container và chẩn đoán sự cố kết nối chính xác hơn.
