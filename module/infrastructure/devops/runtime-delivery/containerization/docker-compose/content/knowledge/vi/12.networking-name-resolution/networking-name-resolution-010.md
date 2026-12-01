# Kiểm tra DNS, tuyến đường và kết nối khi service không giao tiếp được

Một service Docker Compose có thể đang ở trạng thái `running` nhưng vẫn không thể gọi service khác. Ví dụ, ứng dụng `api` báo `getaddrinfo ENOTFOUND db`, `connection refused` hoặc `connection timed out` dù container `db` vẫn tồn tại. Ba thông báo này chỉ đến **những lớp sự cố khác nhau**: phân giải tên, kết nối tới cổng đích hoặc đường đi của gói tin. Nếu sửa ngay `ports:` hoặc đổi IP container mà chưa phân lớp, bạn có thể khiến cấu hình phức tạp hơn mà không giải quyết đúng nguyên nhân.

Bài thuộc chương **Mạng và phân giải tên** trong module **DEVOPS_DOCKER_COMPOSE**. Ta sẽ xây dựng một cách chẩn đoán có thứ tự cho stack phát triển và kiểm thử tích hợp nhiều container: xác nhận Compose project/network, phân giải DNS **từ container gọi đi**, kiểm tra tuyến đường và kết nối TCP, rồi đánh giá tiến trình lắng nghe, healthcheck và phụ thuộc. Các ví dụ cũng chỉ ra tác động của network, volume, biến môi trường, secrets và việc recreate container tới khả năng giao tiếp giữa service.

## 1. Phân chia lỗi theo đúng lớp

Giả sử service `api` đang cần truy cập `http://catalog:8000`. Quá trình thành công có thể hình dung:

```text
api (container gọi đi)
   │
   ├─ (1) Tên "catalog" phân giải ra IP nào?
   │           └─ DNS nội bộ của Docker trên network chung
   │
   ├─ (2) Có route tới IP đích không?
   │           └─ Interface/network namespace, bridge, route table
   │
   ├─ (3) TCP có kết nối được tới cổng 8000 không?
   │           └─ Tiến trình phải listen đúng IP và port
   │
   └─ (4) Giao thức và ứng dụng có phản hồi đúng không?
               └─ HTTP status, TLS, readiness, quyền truy cập
```

| Biểu hiện | Lớp nên kiểm tra trước | Điều **chưa thể kết luận** |
| --- | --- | --- |
| `Name or service not known` / `no such host` / `ENOTFOUND` | DNS, tên service, network chung, alias | Chưa biết port hay ứng dụng có chạy được không. |
| `Network is unreachable` hoặc `No route to host` | Route, interface, network attachment, chính sách mạng | Chưa kết luận DNS sai; tên có thể đã phân giải đúng. |
| `Connection refused` | IP đến được, nhưng port không có listener hoặc bị từ chối | Không có nghĩa tên DNS sai. |
| `Connection timed out` | Kết nối không nhận được phản hồi trong thời gian giới hạn | Có thể là route, firewall, đích không phản hồi hoặc timeout quá ngắn. |
| HTTP `404` / `401` / `500` | TCP và HTTP đã có phản hồi; xem path, auth và ứng dụng | Không phải lỗi phân giải tên. |
| `running` nhưng `unhealthy` | Healthcheck thất bại; ứng dụng có thể chưa sẵn sàng | Trạng thái container đang chạy không bảo đảm readiness. |

Các thông báo cụ thể phụ thuộc ngôn ngữ, thư viện HTTP, hệ điều hành và lớp proxy. Khi chẩn đoán, hãy ghi lại **URL/host/port cụ thể**, bên **gọi đi**, bên **nhận**, và thời điểm phát sinh lỗi.

## 2. Compose DNS dựa trên network chung, không dựa trên tên host của máy

Với cấu hình Compose thông thường, project có một user-defined network mặc định. Hai service cùng tham gia network này có thể giao tiếp bằng **tên service**:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "local-demo-only"
```

Trong network mặc định của project, `api` có thể tìm tên `db` qua DNS nội bộ do Docker cung cấp. Tuy nhiên, tên đúng chỉ giúp tìm **địa chỉ IP**; database còn phải được khởi động, lắng nghe cổng đúng, có tài khoản hợp lệ và sẵn sàng nhận truy vấn.

### Tên service, địa chỉ IP và cổng

- **Tên service (`db`)** là điểm định danh nên sử dụng cho liên lạc trong Compose network. Địa chỉ IP riêng của container có thể thay đổi khi recreate; không hard-code IP vào biến cấu hình.
- **Network alias** có phạm vi theo từng network mà service tham gia. Alias dùng chung giữa nhiều container có thể khiến kết quả phân giải tên không xác định duy nhất; không lấy alias trùng làm cơ chế cân bằng tải có bảo đảm.
- **Hostname nội bộ, `container_name` và tên service là các khái niệm khác nhau.** Thông thường bạn không cần `container_name` để các service gọi nhau. Tên container cố định còn làm tăng nguy cơ xung đột khi chạy hai project hoặc scale service.
- **Tên project** giúp Compose quản lý network riêng như `myproject_default`. Hai project khác nhau thường **không tự nhìn thấy tên service của nhau**, trừ khi chúng chủ động kết nối cùng network.
- **`127.0.0.1` / `localhost` trong một container** chỉ trỏ tới network namespace của chính container đó. Từ `api`, `localhost:5432` không phải cổng database của service `db`, ngoại trừ cấu hình chia sẻ network namespace đặc biệt.

Trên các user-defined bridge network thông thường, Docker cung cấp embedded DNS, thường xuất hiện là `nameserver 127.0.0.11` trong `/etc/resolv.conf` của container. Địa chỉ này là dịch vụ DNS **nhìn từ container**, không phải IP để ứng dụng kết nối database. Đừng thay tùy tiện DNS mặc định hoặc hard-code IP container khi chưa hiểu cách name resolution trên network đang dùng.

### Cổng container khác cổng công bố lên host

Xét:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18080:80"
```

- Từ **container khác cùng network**, gọi `http://web:80` — **cổng 80 bên trong container**, không phải `18080`.
- Từ **máy host** trong môi trường hỗ trợ publish như khai báo, gọi `http://127.0.0.1:18080`.
- `ports:` dùng để publish cổng ra phía host, **không phải điều kiện cần** để hai service chung network giao tiếp.
- `expose:` mô tả cổng container dùng trong network; nó **không publish cổng lên host** và bản thân nó không phải firewall. Một process đang listen trên interface thích hợp vẫn có thể được service khác cùng network truy cập dù không khai báo `expose`.

Một lỗi rất thường gặp là đặt biến `DATABASE_URL=postgres://db:15432/...` trong API vì `15432:5432` được dùng để publish database lên host. Trong Compose network, API phải nhắm **`db:5432`**; cổng `15432` dành cho truy cập từ host, nếu được publish.

## 3. Xác nhận phạm vi thật trước khi truy lỗi mạng

**Đừng bắt đầu bằng cách sửa file Compose.** Trước hết kiểm tra CLI đang làm việc với đúng project/daemon và service đang ở trạng thái nào. Từ thư mục chứa `compose.yaml`:

```bash
docker context show
docker compose version
docker compose -p netdiag-lab -f compose.yaml config --quiet
docker compose -p netdiag-lab -f compose.yaml config --services
docker compose -p netdiag-lab -f compose.yaml ps -a
```

`netdiag-lab` chỉ là tên project của **bài thực hành ở phần sau**. Trong dự án thật, dùng đúng project name từ `-p`, `COMPOSE_PROJECT_NAME`, `name:` hoặc quy tắc tên thư mục. Nếu service thuộc project khác hoặc đang dùng Docker context khác, mọi quan sát network/hostname tiếp theo có thể nhắm nhầm tài nguyên.

Khi đọc `docker compose config` đầy đủ, xem kỹ các trường:

| Cấu hình | Câu hỏi cần trả lời |
| --- | --- |
| `services.<name>.networks` | Service gọi và service nhận có **ít nhất một network chung** không? |
| `services.<name>.network_mode` | Có service đang dùng `host`, `none` hoặc chia sẻ network namespace thay vì network Compose thông thường không? |
| `networks.<name>.external`, `name`, `internal` | Network riêng hay dùng chung; có hạn chế kết nối ra bên ngoài không? |
| `services.<name>.ports`, `expose` | Port nào thuộc container, port nào dành cho host? |
| `services.<name>.environment`, `env_file` | URL đích có dùng đúng tên service và cổng nội bộ không? |
| `services.<name>.dns`, `dns_search`, `extra_hosts` | Có override name resolution không? |
| `services.<name>.healthcheck`, `depends_on` | Service nhận có thực sự ready trước khi bên gọi kết nối không? |

`docker compose config --quiet` chỉ kiểm tra cấu hình được parser chấp nhận. Nếu muốn xem mô hình hiệu lực đã nội suy, dùng `docker compose ... config` trong môi trường có quyền, vì output có thể chứa mật khẩu, token hoặc các giá trị từ `env_file`. Việc YAML hợp lệ không chứng minh hai service kết nối được.

## 4. Phòng lab: DNS trên network chung và network tách biệt

Để dễ quan sát các lớp, lab này dùng Python HTTP server làm service nhận và Alpine làm service gọi đi. Chúng ta sẽ tạo hai network tách biệt:

```text
Project: netdiag-lab

       Network "front"                    Network "isolation"
   ┌─────────────────────┐              ┌───────────────────┐
   │  web                │              │  outsider         │
   │  python HTTP :8000  │              │  Alpine client    │
   │           ▲         │              │                   │
   │           │         │              └───────────────────┘
   │  client  ─┘         │                 Không có front
   │  Alpine             │                 nên không được
   └─────────────────────┘                 cấp tên DNS web
         DNS: web                         trên mạng này
```

Chuẩn bị một thư mục thực hành mới, lưu cấu hình sau vào `compose.yaml`:

```yaml
services:
  web:
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
    expose:
      - "8000"
    networks:
      - front
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 10

  client:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - front
    depends_on:
      web:
        condition: service_healthy

  outsider:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - isolation

networks:
  front: {}
  isolation: {}
```

Với Compose V2 có hỗ trợ `depends_on.condition: service_healthy`, service `client` chỉ được khởi tạo/khởi động sau khi `web` được đánh giá healthy. Điều này giúp bài lab ổn định hơn, nhưng không bảo đảm ứng dụng `web` sẽ luôn khỏe trong tương lai hoặc thay thế retry khi kết nối.

### Bước 1 — Kiểm tra và dựng stack

```bash
docker context show
docker compose -p netdiag-lab -f compose.yaml config --quiet
docker compose -p netdiag-lab -f compose.yaml up -d
docker compose -p netdiag-lab -f compose.yaml ps
docker compose -p netdiag-lab -f compose.yaml logs --tail=30 web
```

Kỳ vọng có ba service `web`, `client`, `outsider` chạy; `web` được báo healthy sau khi HTTP server sẵn sàng. Image cần pull nếu chưa có cache; nếu container không chạy, dùng `ps -a` và `logs` để xem lỗi trước khi thử DNS.

### Bước 2 — Phân giải tên từ đúng container gọi đi

```bash
docker compose -p netdiag-lab -f compose.yaml exec -T client cat /etc/resolv.conf
docker compose -p netdiag-lab -f compose.yaml exec -T client nslookup web
```

Alpine thông thường có lệnh `nslookup` từ BusyBox; các image tối giản khác có thể không có. Bạn sẽ thấy nameserver của mạng Docker và kết quả phân giải `web` sang IP của một endpoint trên network `front`. Đừng ghi cứng IP đó vào cấu hình ứng dụng vì endpoint có thể đổi sau recreate.

Kiểm tra ứng dụng ở lớp HTTP:

```bash
docker compose -p netdiag-lab -f compose.yaml exec -T client \
  wget -T 3 -S -O - http://web:8000/
```

BusyBox `wget` của Alpine hỗ trợ yêu cầu HTTP đơn giản. Kỳ vọng nhận HTTP `200 OK` và nội dung directory listing từ Python HTTP server. Bước này kiểm tra được DNS **và** TCP **và** HTTP từ góc nhìn của `client`.

### Bước 3 — Kiểm tra service không chung network

```bash
docker compose -p netdiag-lab -f compose.yaml exec -T outsider nslookup web
```

`outsider` chỉ có network `isolation`, trong khi `web` chỉ ở `front`. Do đó Docker DNS trên mạng này **không cung cấp tên `web`** cho `outsider`. Lệnh thường không phân giải được tên Compose này; nếu DNS bên ngoài của môi trường tình cờ biết một hostname trùng tên, kết quả đó **không chứng minh** hai container có network chung. Phải kiểm tra network attachment thực tế.

Lệnh dưới đây kiểm kê đúng hai network của lab:

```bash
docker network inspect netdiag-lab_front
docker network inspect netdiag-lab_isolation
```

Các tên `netdiag-lab_front` và `netdiag-lab_isolation` đến từ quy tắc đặt tên network theo project Compose thông thường. Nếu bạn đổi project name hoặc khai báo `networks.<name>.name` thì tên thực có thể khác; dùng `docker network ls --filter label=com.docker.compose.project=netdiag-lab` để tìm đúng.

### Bước 4 — Quan sát route và gateway

Lệnh kiểm tra route table **bên trong container gọi đi** (nếu image có `ip`/BusyBox `ip`):

```bash
docker compose -p netdiag-lab -f compose.yaml exec -T client \
  sh -c 'ip route || cat /proc/net/route'
```

Đối chiếu dải subnet/gateway của network `front` với thông tin trong `docker network inspect netdiag-lab_front`. `/proc/net/route` là bảng tuyến IPv4 ở dạng máy đọc, không thân thiện như output `ip route`, nhưng vẫn giúp xác định có interface/route hay không khi image rất tối giản.

Đừng suy ra một default route bảo đảm mọi kết nối đến được: Docker bridge, firewall host, NAT, routing policy, mạng `internal: true`, VPN hay proxy có thể ảnh hưởng. Muốn kết luận về kết nối, phải thử chính **địa chỉ đích và port đích** từ network namespace của service gọi.

Nếu cần bộ công cụ đầy đủ hơn (ví dụ `iproute2`, `dig`, `ss`, `tcpdump`), hãy dùng một container chẩn đoán có các gói đó, gắn vào **đúng network** bằng cách quản lý nó riêng trong lab, hoặc cài tạm trong container thử nghiệm khi được phép. Không nên cài thêm gói vào container production chỉ để gỡ lỗi; điều này có thể làm thay đổi filesystem, tăng quyền hoặc gây nhiễu môi trường. Cũng không cần mở `privileged` cho các bước DNS/HTTP cơ bản ở trên.

### Bước 5 — Dọn lab

```bash
docker compose -p netdiag-lab -f compose.yaml down
```

Lệnh này dừng/xóa container và network do project tạo. Lab không có named volume và không đòi xóa image. Trong dự án thật có volume lưu database hoặc upload, `down` thông thường giữ named volume; **không dùng `down --volumes` chỉ để sửa lỗi mạng**.

## 5. Chẩn đoán theo thứ tự: DNS → route → TCP → ứng dụng

Khi service `api` báo không gọi được `db`, lần lượt xác định các lớp sau.

### A. Xác minh tên đích và DNS

Kiểm tra URL cuối cùng mà service gọi đi nhận được từ `environment` hoặc `env_file`. Ví dụ `DB_HOST=db` và `DB_PORT=5432`, không phải `localhost:5432` hay cổng publish cho host.

Từ **container gọi**:

```bash
# Thay api và db bằng tên service trong dự án của bạn
docker compose exec -T api cat /etc/resolv.conf
docker compose exec -T api nslookup db
```

Nếu image thiếu `nslookup`, có thể dùng `getent hosts db` nếu hệ thống có `getent`, hoặc dùng một container debug trên cùng network. **Không chạy `nslookup db` trên host rồi kết luận DNS Compose hỏng**: host không mặc định nằm trong hệ DNS service nội bộ của network.

Nếu không tìm thấy tên, kiểm tra service nhận có chạy và có network chung với service gọi hay không. Kiểm tra cả alias, tên service thực, việc dùng external network, và cấu hình `dns`/`extra_hosts` có can thiệp kết quả hay không.

### B. Xác minh network attachment và tuyến đường

```bash
docker compose ps -a
docker network ls
docker network inspect <ten-network-thuc-te>
```

`<ten-network-thuc-te>` là placeholder phải thay bằng tên từ `docker network ls`. `docker network inspect` giúp xem danh sách endpoint, subnet, gateway và label project; đây là góc nhìn daemon. Trong container gọi, `ip addr` và `ip route` (nếu đã có công cụ) giúp xem interface/route thuộc namespace đó. Hai góc nhìn phải được đối chiếu.

Nếu service đang gắn vào network khác, sửa `services.*.networks` và triển khai lại bằng `docker compose up -d` để Compose thực hiện thay đổi cấu hình. **`docker compose restart` không áp dụng được các thay đổi network attachment trong Compose YAML**; container có thể cần recreate.

Đối với `network_mode: none`, container không có kết nối mạng thông thường. Với `network_mode: host`, mô hình network namespace/DNS/port khác chế độ bridge và không phù hợp để suy ra tất cả hành vi từ lab trên; tính khả dụng còn phụ thuộc nền tảng. Với `internal: true` trên network do Compose quản lý, đường ra bên ngoài bị hạn chế theo thiết kế; đây là điểm cần xem khi service gọi registry/API bên ngoài.

### C. Kiểm tra kết nối cổng đích, không nhầm cổng host

Sau khi tên đã phân giải được, dùng IP/tên đích với **cổng container**. Trong lab, phép thử là:

```bash
docker compose -p netdiag-lab -f compose.yaml exec -T client \
  wget -T 3 -S -O - http://web:8000/
```

Trong môi trường khác, tùy công cụ có sẵn, có thể thử `curl -v --connect-timeout 3 http://web:8000/` hoặc `nc -vz -w 3 web 8000` từ container caller. Chỉ dùng khi image debug có `curl`/`nc`; công cụ thiếu không phải bằng chứng network lỗi. `ping` có thể thất bại do ICMP/chính sách mạng dù TCP vẫn hoạt động, nên không dùng `ping` làm phép thử duy nhất.

Phân biệt kết quả:

- **Phân giải không thành công:** tập trung vào tên và network.
- **Phân giải thành công, `connection refused`:** kiểm tra tiến trình bên nhận có listen đúng cổng và bind vào đúng interface hay không.
- **Phân giải thành công, timeout:** xem routing/firewall, địa chỉ, tình trạng bên nhận và thời gian timeout.
- **HTTP trả lỗi:** chuyển sang kiểm tra ứng dụng, auth, path, backend, TLS, secrets hoặc dependency.

### D. Xác minh tiến trình nhận đang listen

Một HTTP server chỉ bind `127.0.0.1:8000` **bên trong chính container nhận** có thể trả lời `curl localhost:8000` ngay tại container đó nhưng không nhận kết nối từ container bên ngoài. Để phục vụ client khác cùng Compose network, server thường phải bind `0.0.0.0:8000` hoặc IP interface container thích hợp.

Trong lab, Python được khởi động với `--bind 0.0.0.0` để minh họa đúng cách. Khi debug service thật:

1. Đọc startup log của service nhận: nó listen ở host/port nào?
2. Từ **bên trong service nhận**, thử `127.0.0.1:<port>` để biết ứng dụng có phản hồi tại local không.
3. Từ **service gọi**, thử `<service-name>:<container-port>`.
4. Nếu hai kết quả khác nhau, tập trung vào bind address, route, network attachment hoặc chính sách lọc gói.

Các công cụ như `ss -lntp`, `netstat -lnt` chỉ dùng được khi image có cài đặt. `docker compose logs <service>` và `docker compose ps` thường là điểm bắt đầu an toàn hơn trên image tối giản.

### E. Kiểm tra readiness, dependency và giao thức ứng dụng

`depends_on` dạng ngắn giúp Compose sắp xếp thứ tự khởi động, **không bảo đảm ứng dụng đã sẵn sàng**. Nếu một service cần đợi database hoặc API, khai báo healthcheck phù hợp rồi dùng `depends_on.condition: service_healthy` khi phiên bản Compose hỗ trợ:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "local-demo-only"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      timeout: 3s
      retries: 12
```

Đây là **mẫu cấu hình phụ thuộc độc lập**, không phải ứng dụng API hoàn chỉnh và không dùng để kết nối tới database production. Password công khai trong ví dụ chỉ phục vụ môi trường học; dự án thật cần quản lý secrets phù hợp. Ngay cả với healthcheck, ứng dụng phải có retry/reconnect vì database vẫn có thể restart hoặc mất kết nối sau khi API đã khởi động.

Khi DNS và TCP đều hoạt động nhưng HTTP/TLS vẫn lỗi, kiểm tra phương thức HTTP, đường dẫn, chứng chỉ, tên miền được yêu cầu bởi TLS/SNI, reverse proxy, credential và schema ứng dụng. Đừng thay network để che một lỗi `401 Unauthorized` hoặc HTTP `500`.

## 6. Gỡ lỗi khi tên service phân giải sai hoặc không ổn định

### Hai network và nhiều alias

Một service có thể tham gia nhiều network:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    networks:
      backend:
        aliases:
          - catalog-api
      monitoring: {}

networks:
  backend: {}
  monitoring: {}
```

Alias `catalog-api` có hiệu lực trên network `backend`. Một client chỉ nằm ở network `monitoring` không thể suy ra alias `catalog-api` ở `backend` phải phân giải được cho nó. Nếu hai service cùng chia sẻ một alias trên cùng network, độ phân giải có thể trả về một trong các endpoint và thứ tự không được bảo đảm; trong tình huống cần định tuyến rõ ràng, hãy đặt alias duy nhất.

Các external network dùng chung giữa các Compose project có thể cố ý cho phép giao tiếp chéo, nhưng cũng thu hẹp khả năng cô lập. Khi phát sinh lỗi tên trùng, kiểm tra network thực và endpoint bằng `docker network inspect` trước khi thêm alias mới.

### `extra_hosts`, `dns`, proxy và cache phân giải

- `extra_hosts` có thể thêm mapping tĩnh vào `/etc/hosts` của container. Mapping đó có thể ghi đè ý định dùng DNS động; nếu IP service đã đổi khi recreate, entry tĩnh dễ trở thành stale.
- `dns` và `dns_search` thay đổi cấu hình phân giải tên. Chỉ thêm DNS server tùy chỉnh khi biết rõ ảnh hưởng đến việc tìm service nội bộ và tên miền bên ngoài.
- `HTTP_PROXY`, `HTTPS_PROXY` và `NO_PROXY` có thể khiến client gửi request đi qua proxy thay vì gọi trực tiếp tên service. Kiểm tra thiết lập proxy của service gọi khi DNS đã phân giải nhưng ứng dụng vẫn báo không kết nối được.
- Một số runtime/thư viện cache kết quả DNS hoặc giữ TCP connection lâu. Sau khi container nhận được recreate, IP có thể đổi; ứng dụng cần tôn trọng TTL và có retry/reconnect. Thông thường nên dùng **tên service**, không pin IP container.

Khi xác minh, lấy kết quả từ **đúng container gọi**. `docker exec` vào service khác hoặc kiểm tra DNS từ host có thể sử dụng namespace, DNS config và proxy khác, khiến kết luận sai.

## 7. Kết nối host, container và dịch vụ ở bên ngoài

| Nguồn gọi → đích | Địa chỉ phù hợp thường gặp | Ghi chú |
| --- | --- | --- |
| Container `api` → container `db` cùng Compose network | `db:5432` | Dùng tên service và **cổng container**. |
| Host → container web đã publish `127.0.0.1:18080:80` | `127.0.0.1:18080` | Host dùng cổng publish; không gọi trực tiếp tên service `web` theo DNS Compose. |
| Container → dịch vụ trên host (Docker Desktop) | `host.docker.internal:<port>` khi nền tảng hỗ trợ | Đây là hostname đặc biệt phụ thuộc môi trường, **không phải** service name của Compose. |
| Container → host trên Linux Engine | Có thể cấu hình `extra_hosts: ["host.docker.internal:host-gateway"]` nếu Engine hỗ trợ | Xác minh route/firewall và địa chỉ thực; không giả định mọi host/daemon đều hỗ trợ như Docker Desktop. |
| Container → Internet/registry | Hostname bên ngoài, route/DNS egress phù hợp | Kiểm tra proxy, firewall, DNS upstream, mạng `internal` và chính sách mạng. |
| Container project A → service project B | Network chung được cấu hình và tên/alias hợp lệ | Mặc định project network tách biệt; chia sẻ là quyết định kiến trúc có tác động bảo mật. |

Ví dụ định nghĩa host mapping cho môi trường Linux Engine thích hợp:

```yaml
services:
  client:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

Chỉ dùng khi mục tiêu là kết nối tới **dịch vụ host**, không phải kết nối giữa hai service Compose. Một service trong container vẫn cần listen trên địa chỉ mà host-gateway có thể tiếp cận; nếu process trên host chỉ bind một interface không được tiếp cận từ mạng Docker, tên host đặc biệt cũng không tự giải quyết được. Đây là cấu hình khác lab chính.

## 8. Hướng dẫn khoanh vùng lỗi theo biểu hiện

| Triệu chứng | Khả năng thường gặp | Bước kiểm chứng ưu tiên |
| --- | --- | --- |
| `api` gọi `localhost:5432` và thất bại | `localhost` trỏ lại chính container `api` | Sửa URL thành `db:5432` nếu hai service chung network. |
| `nslookup db` không ra tên | Không chung network, tên/alias sai, service không có endpoint hoặc DNS bị tùy chỉnh | Xem `config`, `ps`, `network inspect` và `/etc/resolv.conf` từ caller. |
| DNS được IP nhưng `connection refused` | Server bind `127.0.0.1` hoặc listen sai port, process chưa chạy | Xem log/listener bên nhận; thử cổng container thật. |
| DNS đúng nhưng connect timeout | Route/firewall, network internal, policy lọc gói hoặc đích không phản hồi | Kiểm tra route caller, network attachment, gateway và timeout. |
| `api` gọi `web:18080`, nhưng host truy cập port đó được | Nhầm host published port với container port | Từ container dùng `web:80` nếu cấu hình publish `18080:80`. |
| Một service `unhealthy`, service khác không gọi được | Ứng dụng chưa ready, lệnh healthcheck sai, dependency lỗi | `docker compose ps`, `logs`, kiểm thử HTTP/TCP từ caller. |
| Sau `up --force-recreate` IP đổi và client lỗi | Dùng IP tĩnh hoặc DNS cache/kết nối cũ | Dùng service name, retry/reconnect và kiểm tra alias. |
| Hai project không gọi được nhau | Network do project quản lý không chung | Nếu cần kết nối chéo, thiết kế external/shared network có quyền và chủ sở hữu. |
| Host truy cập được nhưng container khác không | Host dùng publish port, container dùng network khác hoặc listener chỉ bind loopback | So sánh nguồn gọi, địa chỉ, IP/port và network chung. |
| Container giao tiếp nội bộ tốt nhưng không ra Internet | DNS upstream, default route, proxy hoặc firewall; network `internal` | Xem route, DNS ngoài, proxy env và chính sách egress. |
| DNS có kết quả nhưng app trả `401` hoặc `500` | Kết nối đã tới lớp ứng dụng | Kiểm tra auth/secrets, API path, log và dependency. |
| Không dùng được `ping` hoặc `ss` trong image | Image tối giản không cài công cụ hoặc ICMP bị chặn | Dùng lệnh có sẵn (`nslookup`/`wget`), hoặc debug container phù hợp trên cùng network. |

**Không mở public port, tắt firewall hoặc cấp `privileged` như phản xạ đầu tiên.** Các thao tác đó có thể làm tăng bề mặt tấn công và che giấu lỗi thiết kế network. Chẩn đoán đúng lớp sẽ giúp sửa ít nhất nhưng đủ.

## 9. Quy trình chẩn đoán dùng trong dự án và CI

1. **Ghi nhận nguồn gọi/đích và lỗi:** tên service, hostname, scheme, container port, thời gian, mã lỗi cụ thể; tránh chỉ mô tả “không kết nối được”.
2. **Xác nhận daemon/project:** `docker context show`, `docker compose version`, project name, Compose files và profiles đang có hiệu lực; không nhìn nhầm môi trường.
3. **Xem service lifecycle:** `docker compose ps -a`, healthcheck và logs của cả caller lẫn target. Container `running` không đồng nghĩa ready.
4. **Kiểm tra network attachment:** caller và target phải có network chung để dùng tên service; kiểm tra external/internal network, aliases và `network_mode`.
5. **Kiểm tra DNS từ caller:** `nslookup <service>` hoặc công cụ tương đương, đối chiếu kết quả với network endpoint thực; không dùng DNS trên host để kết luận.
6. **Kiểm tra route và port:** `ip route` hoặc công cụ sẵn có, thử TCP/HTTP tới tên service **và cổng container**, không nhầm cổng host.
7. **Kiểm tra listener và readiness:** service nhận listen ở interface thích hợp, protocol đúng, healthcheck hợp lệ, timeout/retry của caller đủ.
8. **Kiểm tra cấu hình có thể thay đổi:** `environment`, `env_file`, secrets, proxy, TLS, `extra_hosts` hoặc cache DNS. Khi thay network/port/env của container, dùng `docker compose up -d` để áp dụng cấu hình mới; `restart` thông thường không recreate.
9. **Xác minh từ đầu đến cuối:** một truy vấn thật qua network, log/tracing, kiểm tra khi service nhận bị recreate; tránh dựa vào một lần `ping` thành công.
10. **Dọn lab và bảo toàn dữ liệu:** `docker compose down` trên đúng project; không xóa volume/database để khắc phục sự cố giao tiếp.

Với CI, nên chạy healthcheck/kiểm thử kết nối từ một **service test thuộc cùng network** thay vì gọi hostname Compose từ runner host và mong nó tự phân giải được. Nếu job cần kiểm thử bằng HTTP, đợi healthcheck của backend và có timeout/retry có giới hạn; một container start thành công không chứng minh API đã trả kết quả hợp lệ.

### Các lệnh gọn cho lab

```bash
# 1. Kiểm kê cấu hình và trạng thái
docker compose -p netdiag-lab -f compose.yaml config --quiet
docker compose -p netdiag-lab -f compose.yaml ps -a

# 2. Kiểm tra DNS và kết nối từ chính caller
docker compose -p netdiag-lab -f compose.yaml exec -T client nslookup web
docker compose -p netdiag-lab -f compose.yaml exec -T client wget -T 3 -S -O - http://web:8000/

# 3. Kiểm tra network và log bên nhận
docker network inspect netdiag-lab_front
docker compose -p netdiag-lab -f compose.yaml logs --tail=50 web

# 4. Dọn riêng stack thực hành
docker compose -p netdiag-lab -f compose.yaml down
```

## 10. Checklist và câu hỏi tự kiểm tra

- [ ] Luôn xác định **container gọi đi** khi thực hiện `nslookup`, kiểm tra route hay thử TCP.
- [ ] Biết Compose DNS phân giải tên service trên network chung, không mặc định trên host.
- [ ] Phân biệt tên service, IP container, network alias, hostname và `container_name`.
- [ ] Biết từ container dùng **container port**, còn host có thể dùng **published host port**.
- [ ] Biết `localhost` trong container không phải địa chỉ service khác.
- [ ] Biết kiểm tra `docker compose ps`, logs, `/etc/resolv.conf`, `docker network inspect` và route table.
- [ ] Phân biệt lỗi `ENOTFOUND`, `connection refused`, timeout và HTTP error để chọn bước chẩn đoán.
- [ ] Xác nhận tiến trình bên nhận listen ở interface phù hợp và healthcheck phản ánh readiness.
- [ ] Hiểu `depends_on` không thay retry/reconnect của ứng dụng.
- [ ] Không hard-code IP có thể thay đổi sau recreate, không mở public port hoặc xóa volume để chữa lỗi DNS.

**Câu hỏi 1:** `web` publish `18080:80`. `client` nằm cùng Compose network với `web` và cần gọi HTTP. Chọn `http://web:18080` hay `http://web:80`? **`http://web:80`**, vì hai container giao tiếp qua cổng bên trong container nhận; `18080` là cổng host.

**Câu hỏi 2:** `client` chạy `nslookup web` thành công nhưng `wget http://web:8000` trả `connection refused`. DNS có hỏng không? **Chưa có bằng chứng DNS hỏng.** Hãy kiểm tra process bên nhận có listen cổng `8000` trên interface phù hợp, service đã ready chưa và network chính sách có từ chối kết nối không.

**Câu hỏi 3:** `outsider` của lab không tìm được tên `web`, trong khi `client` tìm được. Có nên sửa `/etc/hosts` của outsider để trỏ vào IP hiện tại của web? **Không nên.** Đầu tiên cần xác nhận mục tiêu cô lập; nếu thật sự cần giao tiếp, thiết kế cho hai service tham gia network chung với quyền phù hợp, tránh hard-code IP thay đổi sau recreate.

**Câu hỏi 4:** Database healthy khi khởi động, rồi container bị recreate và đổi IP. `api` vẫn dùng IP cũ nên mất kết nối. Làm gì? **Chuyển sang tên service `db`, xử lý retry/reconnect và TTL/cache DNS phù hợp**, thay vì cố giữ IP container.

**Kết luận:** Gỡ lỗi giao tiếp giữa service Docker Compose hiệu quả nhất khi đi theo một chuỗi có kiểm chứng: **đúng project và network → DNS từ caller → route → port/listener → giao thức và readiness của ứng dụng**. Tên service giải quyết vấn đề định danh trong network, nhưng không thay thế định tuyến, quyền truy cập hay khả năng sẵn sàng. Chỉ khi xác định rõ lớp bị lỗi, bạn mới nên chỉnh Compose file, tái tạo container hoặc thay cấu hình ứng dụng.
