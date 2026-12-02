# Tránh đưa công cụ gỡ lỗi hoặc giao diện quản trị ra mạng ngoài

Trong chương **Bảo mật ứng dụng Compose** của module **DEVOPS_DOCKER_COMPOSE**, một stack có thể vận hành nhiều service, network, volume, healthcheck và biến môi trường. Các thành phần đó tạo điều kiện tái tạo môi trường phát triển và kiểm thử tích hợp, nhưng cũng làm xuất hiện nguy cơ **vô tình công bố cổng của một công cụ chỉ dành cho người vận hành**. Một container chạy Adminer, giao diện quản lý queue, dashboard nội bộ hoặc trình gỡ lỗi từ xa có thể chỉ nhằm phục vụ vài phút chẩn đoán; nếu đặt `ports: ["8080:8080"]`, giao diện ấy có thể bị mở trên các network interface của Docker host.

Bài này tập trung vào nguyên tắc **mặc định không publish các service gỡ lỗi/quản trị**, giới hạn chúng vào network thích hợp, chỉ bật khi cần thông qua `profiles`, và khi thật sự phải mở giao diện cho người vận hành thì **bind trên loopback**, dùng đường truy cập được bảo vệ, rồi tắt/xóa cổng sau buổi làm việc. Chúng ta sẽ phân biệt `ports` với `expose`, địa chỉ `127.0.0.1` với `0.0.0.0`, vai trò của Docker network, và giới hạn của từng lớp bảo vệ.

Một lab hoàn chỉnh dùng **Nginx + PostgreSQL + Adminer + Alpine toolbox** để quan sát các cấu hình an toàn và một cấu hình ngoại lệ cho truy cập quản trị cục bộ. Lab có healthcheck PostgreSQL, network riêng, named volume giữ dữ liệu và secret file mẫu. Các cảnh báo quan trọng: **profile không phải firewall**, **loopback không phải cơ chế xác thực**, và **một debug service có quyền truy cập Docker socket có thể cực kỳ nguy hiểm dù không mở cổng**.

## 1. Phân loại service theo bề mặt truy cập cần thiết

Trong một ứng dụng nhiều container, không phải service nào cũng cần được truy cập từ ngoài Docker host.

| Vai trò | Ví dụ | Nhu cầu truy cập thường gặp | Chính sách mặc định nên cân nhắc |
|---|---|---|---|
| **Điểm vào công khai** | Reverse proxy, cổng HTTPS được kiểm soát | Client bên ngoài cần truy cập | Chỉ publish cổng cần thiết, có TLS, auth, routing và kiểm soát mạng. |
| **Ứng dụng nội bộ** | API sau reverse proxy, worker | Các service trên network cần gọi | Không publish host port nếu không cần. |
| **Cơ sở dữ liệu/broker** | PostgreSQL, Redis, RabbitMQ | API, worker và job nội bộ | Không publish host port mặc định; xác thực và phân quyền riêng. |
| **Giao diện quản trị** | Adminer, dashboard broker, database console | Người vận hành được ủy quyền, sử dụng không thường xuyên | Không publish theo cấu hình mặc định; bật có chủ đích, truy cập được bảo vệ. |
| **Công cụ gỡ lỗi** | Toolbox, SQL client, profiler, remote debugger | Developer/ops chẩn đoán một sự cố | Tốt nhất dùng `exec` hoặc container dùng một lần; không publish cổng debug. |
| **Metrics/log UI** | Giao diện thống kê nội bộ | Monitoring/ops | Xem xét thông tin nhạy cảm, auth và network trước khi mở. |

**Nguyên tắc thiết kế:** cho mỗi service, hãy hỏi *ai cần kết nối đến nó, từ đâu, bằng cơ chế nào và trong bao lâu*. Không nên suy luận “container chạy được” có nghĩa “phải có `ports`”. Các container cùng Docker network có thể gọi nhau bằng **tên service và cổng container** mà không cần publish cổng lên host.

### Ví dụ một đường truy cập có chủ đích

```mermaid
flowchart LR
    U["Browser / client trên host"] -->|"127.0.0.1:8096"| W["public_web: Nginx"]
    W --- FN["frontend_net"]
    D["db: PostgreSQL 5432"] --- BN["backend_net, internal"]
    A["adminer: 8080, không publish"] --- BN
    T["toolbox: chẩn đoán, không publish"] --- BN
    OP["Developer/ops"] -->|"docker compose exec/run qua Engine"| T
    OP -.->|"Chỉ khi bật override local"| L["127.0.0.1:18080"]
    L -.-> A
```

Sơ đồ mô tả lab: Nginx là một **web service minh họa** không cần kết nối DB; Adminer và toolbox cùng tham gia network backend với PostgreSQL. Trong một ứng dụng thật, backend API có thể cần kết nối DB, khi đó hãy cấp đúng network cho API — **không đưa toàn bộ công cụ quản trị vào network frontend** theo thói quen.

## 2. ports, expose và không khai báo port: ba trường hợp khác nhau

### 2.1. ports công bố cổng container ra Docker host

Ví dụ dễ gây nhầm:

```yaml
services:
  adminer:
    image: adminer:latest
    ports:
      - "18080:8080"
```

Với cú pháp ngắn `"18080:8080"` **không nêu host IP**, Docker thường publish cổng 18080 lên các địa chỉ mạng của host theo cấu hình Engine, có thể bao gồm `0.0.0.0` và hành vi IPv6 tùy platform. Nếu Docker host nằm trên LAN/VPS hoặc có rule NAT/firewall phù hợp, giao diện có thể được truy cập từ nơi bạn không dự định.

Trong cú pháp `HOST_IP:HOST_PORT:CONTAINER_PORT`:

```yaml
services:
  adminer:
    image: adminer:latest
    ports:
      - "127.0.0.1:18080:8080"
```

- **`127.0.0.1`**: địa chỉ bind phía **Docker host** trong ví dụ này.
- **`18080`**: cổng được publish trên host.
- **`8080`**: cổng process Adminer lắng nghe **trong container**.

Nhờ chỉ rõ loopback host, mục tiêu là chỉ cho tiến trình trên **chính Docker host** kết nối trực tiếp tới cổng đó, thay vì phát hành lên các interface ngoài. Đây là lựa chọn tốt hơn `"18080:8080"` cho một giao diện quản trị dùng tạm, nhưng **không phải kiểm soát truy cập đầy đủ**: tiến trình không tin cậy trên host, SSH tunnel, proxy hoặc cấu hình routing đặc biệt vẫn có thể tạo đường truy cập.

**Lưu ý tương thích thực tế:** Docker Engine đời cũ, đặc biệt các phiên bản trước **28.0.0**, từng có trường hợp host cùng phân đoạn L2 có thể tiếp cận cổng publish trên localhost. Docker Desktop, remote Engine, IPv6 và chính sách firewall/NAT cũng có khác biệt. Vì vậy, loopback phải đi kèm **phiên bản Engine đã kiểm tra, xác thực, quyền truy cập và xác minh từ một máy bên ngoài** khi mức rủi ro đòi hỏi.

### 2.2. Cú pháp ports dạng dài

Có thể viết rõ ràng hơn:

```yaml
services:
  adminer:
    image: adminer:latest
    ports:
      - target: 8080
        published: "18080"
        host_ip: 127.0.0.1
        protocol: tcp
```

`target` là cổng container; `published` là cổng host; `host_ip` giới hạn địa chỉ bind và `protocol` là TCP. Nếu backend không hỗ trợ một host IP được chỉ định, Compose có thể báo lỗi; không tự bỏ `host_ip` đi cho lệnh chạy thành công nếu mục tiêu là bảo vệ giao diện.

Chọn một trong hai cú pháp theo quy ước dự án và kiểm tra output sau khi triển khai. **Không thêm cả hai khai báo `ports`** vì có thể làm phát sinh mapping không mong muốn khi ghép file override.

### 2.3. expose không giống ports

```yaml
services:
  adminer:
    image: adminer:latest
    expose:
      - "8080"
```

`expose` mô tả cổng container phục vụ kết nối giữa các service/network; **nó không tự publish cổng đó lên Docker host**. Các service cùng một Docker network thường có thể kết nối trực tiếp tới cổng container **ngay cả khi không khai báo `expose`**, nếu process đang lắng nghe và policy mạng cho phép.

Vì vậy:

- `ports` tạo mapping host ↔ container: đây là thao tác cần kiểm soát trước khi mở giao diện quản trị.
- `expose` không tự mở cổng host; nhưng **không phải firewall** để chặn các container cùng network.
- Không khai báo `ports`/`expose` cũng không làm service hoàn toàn không thể truy cập: service cùng network vẫn có thể gọi vào cổng container thực tế.

**Dockerfile `EXPOSE 8080` cũng không tự publish cổng.** Nó là metadata/khai báo ý định của image, không tương đương `ports` trong Compose.

### 2.4. Bảng quyết định nhanh

| Cấu hình service | Có host port publish? | Ai có thể kết nối trong bối cảnh thông thường? |
|---|---|---|
| Không có `ports`, cùng network backend | **Không** | Service khác trên backend network nếu có quyền/cấu hình kết nối. |
| `expose: ["8080"]` | **Không** | Service khác trên network phù hợp; expose không bổ sung auth. |
| `ports: ["18080:8080"]` | **Có** | Host và có thể máy từ bên ngoài tùy Engine, interface, routing/firewall. |
| `ports: ["0.0.0.0:18080:8080"]` | **Có** | Các interface IPv4 của Docker host; **không phù hợp** cho admin UI mặc định. |
| `ports: ["127.0.0.1:18080:8080"]` | **Có, giới hạn loopback IPv4 phía host** | Chủ yếu process trên Docker host, với lưu ý về version, tunnel, proxy và network. |
| `network_mode: host` | Không dùng cơ chế publish port bridge thông thường | Process chia sẻ network stack host; cần kiểm soát listener ở cấp ứng dụng/host. |

**Không dùng `network_mode: host` để “né lỗi port” của Adminer/debugger.** Nó bỏ qua một lớp cách ly network của container, và nếu process lắng nghe `0.0.0.0` thì bề mặt truy cập phụ thuộc trực tiếp vào interface của host.

## 3. Docker network thu hẹp phạm vi, nhưng không thay xác thực

Trong Compose, các service trên một **user-defined network** thường phân giải nhau bằng **tên service**, ví dụ:

```text
adminer → db:5432
toolbox → adminer:8080
```

Không có yêu cầu publish `5432` hoặc `8080` ra Docker host chỉ để các kết nối trên hoạt động.

### Tách frontend_net và backend_net

Ví dụ:

```yaml
services:
  public_web:
    image: nginx:stable-alpine
    networks: [frontend_net]

  db:
    image: postgres:16-alpine
    networks: [backend_net]

  adminer:
    image: adminer:latest
    networks: [backend_net]

networks:
  frontend_net:
  backend_net:
    internal: true
```

`internal: true` yêu cầu Docker tạo một network có tính chất **cách ly khỏi mạng ngoài** theo khả năng backend. Đây là lớp bảo vệ hữu ích cho các service chỉ cần giao tiếp nội bộ; nhưng không phải quy tắc có thể thay thế mọi kiểm soát:

- Các service **cùng backend network** vẫn có thể kết nối đến cổng ứng dụng nếu ứng dụng đang lắng nghe.
- Một container tham gia **cả backend và frontend** có thể trở thành cầu nối logic nếu bị cấu hình hoặc khai thác sai.
- Container được nối thêm network khác có thể có đường đi ra ngoài qua network đó.
- Quyền Docker daemon, host và cơ chế network của backend ảnh hưởng mức cách ly thực tế.
- Nếu có `ports` publish hoặc reverse proxy forward tới Adminer thì phải kiểm tra **đường truy cập đã mở**; đừng chỉ nhìn `internal: true` rồi kết luận không thể truy cập từ ngoài.

**Network isolation không phải authentication/authorization.** Nếu một database dùng mật khẩu yếu hoặc Adminer không có lớp bảo vệ ở ingress, một container khác cùng network vẫn có thể tấn công vào giao diện/tài khoản đó. Trong hệ thống thật, dùng tài khoản riêng, quyền tối thiểu, secret store, logging và network policy phù hợp.

## 4. Profiles giúp không khởi chạy công cụ, nhưng không phải ranh giới bảo mật

Đối với một công cụ chỉ thỉnh thoảng sử dụng:

```yaml
services:
  adminer:
    image: adminer:latest
    profiles: ["admin"]

  toolbox:
    image: alpine:3.20
    profiles: ["debug"]
    command: ["sh", "-c", "sleep 3600"]
```

Mặc định `docker compose up -d` trên project sạch không chọn `adminer`/`toolbox`. Khi cần:

```bash
docker compose --profile admin up -d
docker compose --profile debug up -d
```

Tuy nhiên:

1. **Profile chỉ lựa chọn service**, không cấp firewall rule hoặc quyền truy cập cho nó.
2. Một service có profile vẫn có thể khởi động nếu **được nhắm trực tiếp** bằng lệnh như `docker compose up adminer`.
3. Việc bỏ `--profile admin` ở lần gọi tiếp theo **không tự bảo đảm xóa container Adminer đã tồn tại** từ lần trước.
4. Nếu service admin có `ports` mở `0.0.0.0`, **bật profile là mở cổng đó** ngay khi container start.
5. Biến `COMPOSE_PROFILES=admin` trong môi trường CLI hoặc file `.env` có thể làm công cụ được bật mà người chạy không gõ cờ `--profile`. Không đặt biến này vào `environment:` của container rồi tưởng đã bật profile.

**Quy tắc thực hành an toàn:** admin/debug service **không có `ports` trong file Compose mặc định**. Nếu buộc cần host port, tách mapping vào **override chuyên dụng**, dễ review và có hướng dẫn dọn ngay sau phiên chẩn đoán.

## 5. Lab: Nginx + PostgreSQL + Adminer + toolbox

Mục tiêu của lab là chứng minh ba hành vi:

1. `public_web` có cổng HTTP **chỉ trên loopback host** để người học kiểm tra.
2. `db` chứa dữ liệu bền vững và **không publish port 5432**.
3. `adminer` và `toolbox` hoạt động **chỉ khi chọn profile**, và Adminer không publish cổng mặc định dù process đang lắng nghe port 8080 bên trong container.

Sau đó, một file `compose.admin-local.yaml` sẽ bổ sung **duy nhất mapping `127.0.0.1`** cho Adminer khi muốn truy cập bằng browser trên Docker host.

> **Phạm vi lab:** Adminer cho phép người dùng thao tác database qua web và có thể tạo/xóa dữ liệu nếu đăng nhập bằng tài khoản đủ quyền. Chỉ dùng **dữ liệu thử nghiệm**, mật khẩu riêng của lab và một Docker Engine do bạn kiểm soát. Không dùng cùng credential với production. `adminer:latest` thuận tiện để minh họa; môi trường thật nên pin một version/digest được kiểm tra bảo mật, hoặc không triển khai Adminer vào production.

### 5.1. Tạo thư mục và password thử nghiệm

Cấu trúc:

```text
admin-boundary-lab/
├── compose.yaml
├── compose.admin-local.yaml
└── secrets/
    └── db_password.txt
```

Chỉ cần tạo `compose.yaml` và file secret trước; `compose.admin-local.yaml` được thêm ở mục 7. Trong Bash/Linux/macOS:

```bash
mkdir -p secrets
printf '%s\n' 'only-local-demo-password-123' > secrets/db_password.txt
```

Hoặc tạo `secrets/db_password.txt` bằng editor. File phải chứa **chính mật khẩu thử nghiệm**, không phải `POSTGRES_PASSWORD=...`. Không dùng một password đang dùng ở hệ thống thật; không commit file này vào Git. Có thể thêm `secrets/` vào `.gitignore`, nhưng `.gitignore` không tự gỡ file từng bị Git track hay xóa thông tin trong lịch sử.

Về quyền file: bảo vệ file gốc để những tài khoản không cần thiết trên host không đọc được, nhưng đảm bảo process trong container PostgreSQL **thực sự đọc được mount secret** trên Docker Engine đang sử dụng. File-backed Compose secrets có đặc điểm khác nhau theo hệ điều hành/backend; đừng giả định `uid`/`gid`/`mode` luôn chỉnh được như Docker Swarm secrets. Nếu đặt quyền quá chặt khiến user trong container không đọc được file, cần xử lý ownership/mapping an toàn thay vì mở quyền toàn bộ hệ thống.

### 5.2. File compose.yaml hoàn chỉnh

```yaml
name: admin-boundary-lab

services:
  public_web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8096}:80"
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - frontend_net

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: demo_db
      POSTGRES_USER: demo_user
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    networks:
      - backend_net

  adminer:
    image: adminer:latest
    profiles: ["admin"]
    environment:
      ADMINER_DEFAULT_SERVER: db
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend_net
    # Cố ý KHÔNG khai báo ports ở file mặc định.

  toolbox:
    image: alpine:3.20
    profiles: ["debug"]
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - backend_net
    # Không mount Docker socket, không privileged, không secrets.

networks:
  frontend_net:
  backend_net:
    internal: true

volumes:
  pg_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Trong lab:

- `public_web` được publish tại `127.0.0.1:8096` mặc định **trên Docker host** và có healthcheck Nginx. Đây là trang Nginx mặc định, độc lập với DB; mục tiêu là minh họa **một cổng web chủ động được phép mở**.
- `db` không có `ports`, chỉ nằm trên `backend_net`, dùng `pg_data` lưu PostgreSQL data và file secret qua `POSTGRES_PASSWORD_FILE`.
- `adminer` có profile `admin`, mặc định không tạo container khi project sạch; khi được bật nó gọi DB theo tên `db` trên `backend_net`.
- `toolbox` có profile `debug`, không publish port, không nhận password của DB và **không mount `/var/run/docker.sock`**.
- `backend_net.internal: true` giúp giảm đường kết nối tới mạng ngoài của nhóm backend; không vì thế mà bỏ xác thực DB.
- `ADMINER_DEFAULT_SERVER: db` chỉ gợi ý hostname DB cho giao diện Adminer, **không tự đăng nhập**, không cấp quyền DB cho bất kỳ ai.

**Không cần mount `secrets/db_password.txt` vào Adminer.** Người vận hành muốn đăng nhập tự nhập tài khoản `demo_user` và mật khẩu lab trong giao diện khi kết nối, và chỉ làm việc qua đường truy cập được bảo vệ. File secret được cấp **chỉ cho DB** trong ví dụ này.

### 5.3. Kiểm tra cấu hình trước khi chạy

Tại `admin-boundary-lab`:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --profiles
docker compose config
```

Trong output `config`, hãy xác nhận:

1. `public_web` là service duy nhất có mapping host port `8096:80`; host IP phải là `127.0.0.1`.
2. `db`, `adminer` và `toolbox` **không có mapping `ports`** trong file mặc định.
3. `adminer` có `profiles: [admin]`, `toolbox` có `profiles: [debug]`.
4. `backend_net` có thuộc tính `internal: true`.
5. `db` có healthcheck, named volume `pg_data` và secret `db_password` đúng tên.

**`docker compose config --quiet` chỉ kiểm tra mô hình YAML**, không chứng minh cổng mạng được bind đúng hoặc quyền secret đủ để Postgres start. `docker compose config` của dự án thật có thể chứa environment đã nội suy hoặc đường dẫn nội bộ; không đưa toàn bộ output vào log công khai nếu có dữ liệu nhạy cảm.

### 5.4. Chạy service mặc định

```bash
docker compose up -d
docker compose ps --all
docker compose logs --tail=50 db public_web
```

Trên project mới không đặt `COMPOSE_PROFILES`, Compose start **`public_web` và `db`**. `adminer`, `toolbox` không được start.

Kiểm tra web từ **Docker host**:

```bash
curl -I http://127.0.0.1:8096/
```

Bạn sẽ thấy HTTP response của Nginx khi web healthy. Không có trang Adminer ở `127.0.0.1:18080` tại bước này, vì **chưa publish** cổng Adminer.

Nếu `COMPOSE_PROFILES` đã được đặt từ một bài trước, hủy biến shell tương ứng trước khi thử mặc định (Bash: `unset COMPOSE_PROFILES`; PowerShell: `Remove-Item Env:COMPOSE_PROFILES`). Cũng nên kiểm tra file `.env` của project có lựa chọn profile nào khác hay không.

### 5.5. Bật Adminer nhưng vẫn không mở host port

```bash
docker compose --profile admin up -d
docker compose --profile admin ps --all
```

`adminer` bây giờ có thể chạy và lắng nghe **cổng 8080 bên trong container**, nhưng vì file mặc định không có `ports` nên **không tạo host port mapping** cho giao diện. `db` và `public_web` vẫn được quản lý trong cùng project.

Có thể chứng minh Adminer truy cập được **từ một container cùng backend network** qua toolbox dùng một lần:

```bash
docker compose --profile admin --profile debug \
  run --rm --no-deps toolbox \
  wget -q -O /dev/null http://adminer:8080/
```

Lệnh `run --rm` tạo một toolbox container tạm, gọi Adminer theo DNS `adminer` và cổng container 8080 trên backend network rồi xóa toolbox khi xong. `--no-deps` không tự khởi động dependency; vì vậy **phải start Adminer trước**. Khi chỉ cần một câu lệnh chẩn đoán, `run --rm` giúp không phải giữ debug service chạy liên tục.

Nếu cần kiểm tra riêng Postgres trên chính DB container:

```bash
docker compose exec db pg_isready -h 127.0.0.1 -U demo_user -d demo_db
```

Lệnh này chạy *bên trong DB container*, không mở `5432` ra host. `pg_isready` chỉ kiểm tra khả năng chấp nhận kết nối, **không phải xác thực nghiệp vụ đầy đủ**.

**Nếu không truy cập được Adminer qua host ở bước này thì đó là kết quả đúng mong muốn.** Đừng “sửa lỗi” bằng `ports: ["8080:8080"]`; khi thật sự cần giao diện ở host, hãy sử dụng override giới hạn loopback ở mục kế tiếp.

## 6. Tại sao không mount Docker socket vào toolbox?

Một đề xuất thường gặp khi debug là:

```yaml
services:
  toolbox:
    image: alpine:3.20
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
```

Đây là **phản ví dụ không nên triển khai** trong lab. Docker socket thường cho phép gọi Docker API với quyền rất lớn, có thể tạo container mới, mount file từ host, đọc secrets hoặc tác động workload khác. Đặt socket ở dạng `:ro` **không biến Docker API thành read-only authorization**: quyền đọc một socket file không giới hạn loại API request có thể gửi qua kết nối.

Cũng tránh thêm các quyền không cần thiết như:

```yaml
services:
  toolbox:
    privileged: true
    network_mode: host
```

Đoạn này cũng là **phản ví dụ**. `privileged: true` mở rộng quyền container rất mạnh; `network_mode: host` làm service chia sẻ network stack host thay vì network bridge tách biệt. Việc gộp chúng với debugger/admin GUI tạo bề mặt tấn công nghiêm trọng.

**Cách thay thế:** dùng `docker compose logs`, `docker compose exec`, `docker compose run --rm`, `docker inspect` hoặc công cụ giám sát có **quyền tối thiểu** từ phía người vận hành được ủy quyền. Nếu phải có một agent đọc Docker API, hãy dùng cơ chế phân quyền/proxy/socket access được thiết kế có chủ đích, không đưa full daemon socket vào container tiện ích tùy ý.

## 7. Override chỉ dành cho truy cập Adminer ở localhost

Khi người vận hành cần mở Adminer trên browser để thao tác DB thử nghiệm, tạo **file `compose.admin-local.yaml`** bên cạnh `compose.yaml`:

```yaml
services:
  adminer:
    ports:
      - "127.0.0.1:${ADMIN_PORT:-18080}:8080"
```

File override chỉ bổ sung **một mapping loopback host** cho Adminer. Cấu hình chính **vẫn không publish Adminer**; để bật bản có mapping, người chạy phải **chủ động dùng cả file override và profile admin**.

### 7.1. Kiểm tra mô hình ghép và khởi chạy

```bash
docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin config --quiet

docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin config

docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin up -d

docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin ps --all
```

Trong `config`, xác nhận mapping của **`adminer`** là **`127.0.0.1:18080:8080`**, không phải `0.0.0.0:18080:8080` hay `"18080:8080"`. Nginx vẫn được publish trên `127.0.0.1:8096`, còn PostgreSQL vẫn **không có host port**.

Kiểm tra binding Adminer:

```bash
docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin port adminer 8080

curl -I http://127.0.0.1:18080/
```

`docker compose port adminer 8080` hiển thị mapping host mà Compose/Docker cung cấp cho cổng container. Trong môi trường phù hợp, output có thể là `127.0.0.1:18080`. `curl -I` kiểm tra giao diện đáp ứng HTTP từ **chính Docker host**, chứ **không chứng minh đã có authentication, network firewall hoặc không có đường truy cập khác**.

Nếu dùng Docker Desktop, cổng host do Docker Desktop/VM forward về máy người dùng; kiểm tra hành vi thực tế của bản Desktop đang dùng. Với remote Docker context, `127.0.0.1` của mapping thuộc **Docker host/Engine**, không tự chuyển thành localhost trên laptop chạy Compose CLI.

### 7.2. Truy cập web UI cho dữ liệu test

Trên máy chứa điểm publish cổng, mở:

```text
http://127.0.0.1:18080/
```

Dùng server `db`, username `demo_user`, database `demo_db` và password đã lưu trong **file secret lab**. Bạn không cần publish PostgreSQL port 5432 ra host chỉ vì Adminer được truy cập từ browser: **Adminer → db:5432** vẫn đi qua Docker backend network.

**Giao diện Adminer không đồng nghĩa được bảo vệ bởi mật khẩu của chính giao diện:** nó cung cấp màn hình đăng nhập vào database và phụ thuộc vào xác thực/quyền của DB. Nếu để lộ ra ngoài, kẻ khác có thể thử credential, khai thác phiên bản lỗi hoặc tấn công người vận hành. Chỉ sử dụng với dữ liệu demo, không mở ra Internet, không lưu browser password production và đóng giao diện sau khi hoàn tất.

### 7.3. Dừng công cụ ngay khi xong

Nếu muốn giữ `public_web` và `db` chạy nhưng dừng Adminer:

```bash
docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin stop adminer
```

Để kiểm tra:

```bash
docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin ps --all
```

Adminer đã **stopped** sẽ không còn process lắng nghe ở container đó. Khi muốn xóa hẳn container Adminer đã dừng, có thể dùng lệnh `rm` nhắm đích và xác minh project/service đúng:

```bash
docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin rm -f adminer
```

**Không coi việc bỏ file override khỏi lệnh hoặc unset `COMPOSE_PROFILES` là cách chắc chắn đóng cổng ngay lập tức.** Nếu container cũ vẫn đang chạy, hãy dừng/xóa nó có chủ đích và kiểm tra runtime. Khi muốn tháo **cả project lab**, dùng `down` ở mục dọn dẹp.

## 8. Remote Docker host: đường truy cập quản trị qua SSH tunnel

Với một Docker Engine ở máy chủ từ xa, mapping:

```yaml
ports:
  - "127.0.0.1:18080:8080"
```

thường chỉ mở trên loopback **máy chủ chạy Docker**, không phải loopback laptop của bạn. Nếu cả máy chủ và tài khoản đều đã có **SSH an toàn**, có thể dùng **SSH local port forwarding** để truy cập Adminer mà không publish nó ra interface ngoài.

Ví dụ mẫu chạy **trên laptop**:

```bash
ssh -L 18080:127.0.0.1:18080 operator@docker-host.example
```

Khi đường SSH được thiết lập tới đúng Docker host có Adminer đang bind loopback, browser trên laptop mở:

```text
http://127.0.0.1:18080/
```

Giải thích:

1. `18080` đầu là cổng được mở **trên laptop** cho phiên SSH local forwarding.
2. `127.0.0.1:18080` sau là điểm đến được nhìn **từ máy SSH server**. Nó phải thực sự là máy có port Adminer đã publish loopback, hoặc có tuyến truy cập đúng.
3. SSH cung cấp một lớp kiểm soát kết nối và mã hóa đường hầm nếu host key/credentials/policy được cấu hình đúng.
4. Adminer và database vẫn phải có quyền truy cập phù hợp; **SSH tunnel không sửa thay lỗi authorization của DB hay lỗ hổng trong Adminer**.
5. Khi dừng SSH tunnel hoặc Adminer, đường truy cập đó không còn hoạt động.

Đây chỉ là ví dụ; không tự mở SSH server, firewall rule hoặc cấp quyền mới trên máy sản xuất để thực hành. Trong môi trường có bastion/VPN/SSO, tuân theo luồng truy cập của tổ chức.

### Khi SSH tunnel cũng chưa đủ

Nếu giao diện có khả năng thay đổi dữ liệu sản xuất, đòi hỏi có thể gồm MFA/SSO, tài khoản DB read-only, phê duyệt quyền tạm thời, audit và thời gian truy cập giới hạn. Không nên xem một tunnel tự động làm cho một công cụ chưa được cập nhật bảo mật trở thành an toàn.

## 9. Các cổng gỡ lỗi còn nguy hiểm hơn UI thông thường

Một số công cụ debug có khả năng **đọc bộ nhớ, thay đổi trạng thái process hoặc thực thi mã**. Những cổng này không được thiết kế như API public có authentication mạnh.

| Ví dụ công cụ | Cổng thường thấy (tùy cấu hình) | Rủi ro khi expose không kiểm soát |
|---|---|---|
| Node.js Inspector | `9229` | Gỡ lỗi process, quan sát môi trường/biến, có thể thực thi code theo quyền process. |
| Python debugpy | `5678` | Remote debugging có thể cho phép điều khiển process ở mức sâu. |
| Java JDWP | `5005` thường được chọn | Khả năng debug JVM, xem dữ liệu và thực thi thao tác dưới quyền tiến trình. |
| Database admin GUI | `8080`/`8081` hoặc cổng tùy image | Truy cập giao diện quản trị, thử credential hoặc thao tác database. |
| Metrics/diagnostics endpoint | `9090`/`6060` hoặc cổng tùy ứng dụng | Lộ topology, thông số vận hành, trạng thái nội bộ; đôi khi có endpoint điều khiển. |

Các cổng chỉ là **ví dụ**, không phải hợp đồng rằng mọi framework chạy ở đúng cổng đó.

### Phản ví dụ: remote debugger công khai

Không nên bật một debugger để lắng nghe trên mọi interface rồi publish nguyên cổng ra host/LAN:

```yaml
services:
  api:
    image: node:22-alpine
    command: ["node", "--inspect=0.0.0.0:9229", "server.js"]
    ports:
      - "9229:9229"
```

Đây là **phản ví dụ**, không phải stack chạy được: chưa có `server.js` và không được dùng mẫu trên làm hướng dẫn phát hành. `--inspect=0.0.0.0` có thể tạo đường remote code execution/debug theo đặc tính của inspector. Bind cổng host ra mạng ngoài còn mở rộng bề mặt rủi ro.

Cách an toàn hơn khi có nhu cầu hợp lệ:

- Ưu tiên `docker compose logs`, trace/metrics đã được kiểm soát, test và CLI debugging.
- Chỉ bật debug mode **trong môi trường dev được cách ly**, với giới hạn thời gian.
- Nếu IDE cần attach, thiết kế một đường truy cập **chỉ localhost/tunnel/VPN** và xác minh đúng địa chỉ mà process debug đang lắng nghe **bên trong container**.
- Không giả định publish host `127.0.0.1` đủ nếu debug agent vẫn lắng nghe `0.0.0.0` trên một Docker network được service khác truy cập.
- Không cấp secrets production hoặc Docker socket cho debug container.

**Chú ý hai lớp địa chỉ bind:** process debugger lắng nghe `127.0.0.1` **bên trong container** có thể không nhận kết nối đi vào địa chỉ IP container qua bridge, dù host port mapping đã được khai báo. Ngược lại, nếu process lắng nghe `0.0.0.0` **bên trong container**, các container cùng network có thể kết nối trực tiếp dù host publish chỉ trên loopback. Cần kiểm tra cả process listener, Docker network và host publication.

## 10. Cách kiểm tra những cổng đã thực sự bị publish

**Kiểm tra file Compose thôi chưa đủ**, nhất là khi project sử dụng nhiều `-f`, file `.env`, `COMPOSE_PROFILES` hoặc container còn tồn tại từ lần chạy trước.

### 10.1. Xác minh cấu hình hiệu lực

```bash
docker compose config --quiet
docker compose --profile admin --profile debug config
```

Với phiên admin-local:

```bash
docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin config
```

Đọc kỹ toàn bộ `services.<name>.ports` và các `network_mode`. Nếu một service admin/debug có mapping từ host mà không nằm trong danh sách ngoại lệ được phép, đó là điều cần điều tra.

### 10.2. Xác minh container thực tế

```bash
docker compose --profile admin --profile debug ps --all
docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin port adminer 8080
```

Trong bối cảnh đúng, `ps` thể hiện cổng được publish. Nhưng `ps` là thông tin tổng hợp; khi cần xem chi tiết theo container ID:

```bash
CID="$(docker compose -f compose.yaml -f compose.admin-local.yaml ps -q adminer)"

docker inspect --format '{{json .NetworkSettings.Ports}}' "$CID"
docker inspect --format '{{json .HostConfig.PortBindings}}' "$CID"
```

Đoạn Bash trên giả định Adminer đang chạy và bạn dùng **đúng Compose project/context**. `NetworkSettings.Ports` thể hiện mapping runtime; `HostConfig.PortBindings` thể hiện bind yêu cầu. Với PowerShell, lấy ID bằng:

```powershell
$cid = docker compose -f compose.yaml -f compose.admin-local.yaml ps -q adminer
docker inspect --format '{{json .NetworkSettings.Ports}}' $cid
```

**Không dựa vào output lý thuyết ở tài liệu để kết luận mạng ngoài có/không có truy cập.** Kiểm tra trên Engine thật; nếu được ủy quyền và có môi trường kiểm thử hợp lệ, dùng một máy khác trên LAN/ngoài host thử kết nối để xác nhận policy. Không mở một lỗ hổng cố ý trong production chỉ để làm bài.

### 10.3. Phân biệt listener, publish và firewall

Một endpoint có thể không truy cập được từ bên ngoài vì nhiều nguyên nhân:

1. Ứng dụng không lắng nghe trên cổng container.
2. Container không nằm trên network phù hợp.
3. Không có `ports` hoặc port bị bind loopback.
4. Firewall/host routing chặn kết nối.
5. Reverse proxy, SSH tunnel hoặc network overlay có (hoặc không có) đường forward.
6. Authentication/application policy từ chối request.

Để kết luận **“Adminer được cách ly theo thiết kế”**, cần chứng minh **không có đường truy cập ngoài được cho phép** và giữ cấu hình đó theo thời gian. “Hiện tại curl trả lỗi” không tự chứng minh không có exposure vì có thể app đang tạm dừng.

## 11. Khi có reverse proxy: chỉ route điểm vào cần thiết

Một stack production thường có một reverse proxy TLS ở phía trước API/web. Cần phân biệt:

- **API/web public:** được công bố qua route cụ thể, có TLS, auth/rate limiting phù hợp.
- **Admin UI:** **không có route public mặc định**, kể cả container đã nối network với proxy.
- **Debug endpoint:** không route qua proxy công khai; ưu tiên chỉ phục vụ dev/private operational access.

Ví dụ ý tưởng, không phải proxy config chạy được:

```text
Internet → HTTPS reverse proxy → public API
                  |
                  +-- (KHÔNG có route /admin cho Adminer)
                  +-- (KHÔNG route cổng debugger)
```

Nếu bắt buộc có một admin portal thật sự truy cập từ xa, phải thiết kế nó như một sản phẩm có kiểm soát: access gateway, SSO/MFA, allowlist/VPN, TLS, audit, session timeout và database role tối thiểu. **Không dùng “đổi path từ /admin sang /secret-panel” như biện pháp bảo vệ**; tên đường dẫn khó đoán không thay authentication.

Khi cập nhật proxy config, file Compose và DNS cùng lúc, nên kiểm tra **toàn bộ luồng truy cập**. Không thể kết luận an toàn chỉ dựa vào việc container Adminer không có `ports` nếu reverse proxy trên cùng Docker network chủ động forward tới `adminer:8080`.

## 12. Secrets, dữ liệu bền vững và sự cố quyền truy cập

### 12.1. Không dùng quyền admin DB cho mọi thành phần

Lab dùng user `demo_user` với quyền cần thiết để dễ học. Ở production, nên tách:

- **Application role:** chỉ quyền đọc/ghi bảng mà app cần.
- **Migration/admin role:** quyền DDL hoặc quản trị được cấp **theo nhiệm vụ và thời gian**, không dùng liên tục trong API.
- **Read-only role:** đủ cho phần lớn hoạt động chẩn đoán, giảm tác động của thao tác nhầm hoặc bị xâm nhập.

Một Adminer không publish cổng vẫn có thể gây tác động nghiêm trọng **nếu người dùng đăng nhập bằng superuser** rồi chạy nhầm lệnh. Network isolation là một lớp, còn quyền DB và quy trình thay đổi mới quyết định giới hạn tác động.

### 12.2. File secret không phải phép màu mã hóa

Trong lab:

```yaml
secrets:
  db_password:
    file: ./secrets/db_password.txt
```

File `db_password.txt` vẫn tồn tại trên host và cần được bảo vệ bằng quyền truy cập, Git ignore, backup policy và secret management phù hợp. Compose local file-backed secret **không tự biến file nguồn thành vault được mã hóa**.

- Không đưa password vào `environment: POSTGRES_PASSWORD: ...` nếu có phương án file secret phù hợp và yêu cầu bảo mật.
- Không ghi credential vào Dockerfile, image layer, Compose log hoặc test report.
- Không mount secret vào toolbox/debugger chỉ vì chúng “cùng project”.
- Không in `docker compose config` nguyên văn khi nó có secret value đã nội suy.
- Khi secret thật từng bị push lên Git, cần **thu hồi/rotate** credential và xử lý lộ dữ liệu theo quy trình, không chỉ thêm `.gitignore`.

**Một lưu ý PostgreSQL:** đổi nội dung `POSTGRES_PASSWORD_FILE` trong Compose **không tự đổi mật khẩu role của cluster đã khởi tạo và lưu trong `pg_data`**. Với dữ liệu thật, rotation phải thực hiện qua quy trình thay đổi password trong PostgreSQL/secret store có kiểm soát; không xóa named volume để ép DB chạy lại init.

### 12.3. Không xóa volume chỉ để đóng giao diện admin

`docker compose stop adminer` dừng Adminer, không phải xóa PostgreSQL. `docker compose down` theo project bình thường giữ named volume `pg_data`. `down --volumes` có thể xóa PGDATA của project, gây mất dữ liệu.

**Không dùng `down --volumes`, `docker system prune -a` hay `docker volume prune` như một cách “đóng cổng admin”.** Dừng/xóa service quản trị hoặc áp lại cấu hình publish đúng là đủ cho mục tiêu giảm exposure; việc dọn dữ liệu là một quyết định riêng và có thể phá hủy thông tin quan trọng.

## 13. CI/CD: tránh mang tool debug/admin sang môi trường không đúng

Một quy trình kiểm thử tích hợp có thể cần PostgreSQL và API nhưng **không cần Adminer**. Nguyên tắc:

1. **Service admin/debug nằm sau profile**; file mặc định không publish cổng quản trị.
2. **Không đặt `COMPOSE_PROFILES=admin,debug` ở môi trường chung** nếu pipeline không thật sự cần các công cụ đó.
3. Nếu CI cần kiểm tra DB, ưu tiên **one-shot CLI test container** với credential test, không khởi chạy web admin GUI.
4. **Project name riêng** theo job và giữ nhất quán ở `up`, `ps`, `logs` và `down`.
5. **Secrets test riêng**, không cho job từ nguồn code không tin cậy nhận password production hoặc Docker socket.
6. **Không chia sẻ Docker Engine** giữa các job thiếu cách ly quyền nếu pipeline xử lý code không tin cậy.
7. **Cleanup được bảo đảm chạy** ngay cả khi test fail (ví dụ `finally`/`after_script`/trap).
8. **Kiểm tra cổng runtime**, không chỉ YAML tĩnh, trước khi kết luận một release không mở admin/debug endpoint.

Mẫu lệnh cho lab CI có project name tách biệt:

```bash
docker compose -p ci-admin-boundary config --quiet
docker compose -p ci-admin-boundary up -d
docker compose -p ci-admin-boundary ps --all

# Chạy bộ integration test có timeout của project ở đây.
# Không tự bật profile admin/debug nếu test không cần.

docker compose -p ci-admin-boundary down
```

Đây là **khung thao tác**, không phải file pipeline hoàn chỉnh: muốn cleanup kể cả khi một lệnh lỗi, phải dùng cơ chế teardown của công cụ CI. Nếu job được chạy song song trên **cùng Docker Engine**, project name khác nhau chưa ngăn va chạm cổng `127.0.0.1:8096`; cấp host port riêng, hoặc không publish web port và chạy test từ một container cùng network.

### Nâng cao: kiểm soát file override theo môi trường

Có thể có:

```text
compose.yaml                 # Không publish admin/debug
compose.admin-local.yaml     # Chỉ publish Adminer trên 127.0.0.1
compose.ci.yaml              # Chỉ bổ sung service/test config cần thiết
```

Không nên tự động nạp `compose.admin-local.yaml` vào production deployment. Review thứ tự `-f`, biến môi trường và kết quả `docker compose config`. File override được ghép có thể **thêm `ports` ngay cả khi file base không có**; vì vậy scanner chỉ kiểm tra `compose.yaml` là chưa đủ.

## 14. Chẩn đoán khi công cụ bất ngờ truy cập được từ ngoài

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Adminer truy cập được qua IP public | `ports: "18080:8080"` hoặc mapping `0.0.0.0` từ override, proxy route hoặc host networking. | Xem `config` đã merge, `ps`, inspect port binding và proxy/firewall; dừng admin service trước khi điều tra sâu. |
| `docker compose up -d` tự chạy Adminer | `COMPOSE_PROFILES=admin` từ shell/`.env`, hoặc container còn từ lần trước. | Kiểm tra biến môi trường CLI, `ps --all` và lịch sử start. |
| Adminer không mở được từ host khi chỉ bật profile | Không có `ports` — đây **có thể là hành vi an toàn mong muốn**. | Dùng CLI debug nội bộ hoặc override localhost được phê duyệt; không publish tất cả interface. |
| `curl localhost` thành công từ laptop nhưng Engine từ xa | Có thể port forwarding của Desktop/SSH hoặc Docker context khác dự đoán. | Xác định chính xác Engine, host publish, tunnel/proxy và network path. |
| Service cùng Docker network gọi được admin dù host không có port | Container-to-container không cần `ports`; `expose` không phải firewall. | Chia network, phân quyền DB và kiểm soát service được nối vào network. |
| Debug endpoint lộ dữ liệu mặc dù port host chỉ localhost | Process/debugger lắng nghe trên container network, hoặc có proxy/tunnel. | Xem cả listener trong container, network topology và host publication. |
| PostgreSQL bị truy cập trái phép dù DB không publish port | Container khác cùng network có credential, Adminer bị xâm nhập hoặc chính sách quyền yếu. | Phân đoạn network, cấp role tối thiểu, rotate credential, audit. |
| `backend_net.internal` không ngăn container egress | Container cũng nối network khác, hoặc backend/runtime có đặc tính riêng. | Xem toàn bộ networks/container, không chỉ một khai báo. |
| Không thể đọc secret file | File nguồn/UID/GID/file-sharing backend không phù hợp. | Kiểm tra quyền cần thiết cho DB process, không mở quyền rộng hoặc in password. |
| Adminer tắt nhưng port vẫn bị chiếm | Container khác hoặc bản Adminer từ project/override khác vẫn đang publish. | `docker compose ps --all`, Docker context, inspect port mapping theo container ID. |
| Bật debug tool khiến host bị kiểm soát | Có Docker socket mount, privileged hoặc host network. | Dừng tool, xem quyền và incident process, loại bỏ cấp quyền không cần thiết. |
| `down` xong nhưng database dữ liệu vẫn còn | `down` mặc định giữ named volume. | Đây thường là chủ đích; không dùng `--volumes` nếu còn cần dữ liệu. |

### Trình tự phản ứng khi phát hiện mở cổng sai

1. **Khoanh vùng ngay:** service nào, project nào, Docker context nào đang publish cổng? Nếu là giao diện có rủi ro cao, chủ động dừng service hoặc hạn chế ingress theo quy trình vận hành.
2. **Xác minh mapping runtime:** `docker compose ps --all`, `port`, `docker inspect` và reverse proxy config nếu có.
3. **Kiểm tra môi trường tạo ra cấu hình:** file override, `COMPOSE_PROFILES`, `--profile`, `-p` và nguồn biến.
4. **Đánh giá quyền và dấu vết:** tài khoản DB, credential, log truy cập, thay đổi dữ liệu; nếu có dấu hiệu bị truy cập trái phép, xử lý như sự cố an ninh.
5. **Sửa cấu hình tối thiểu:** bỏ mapping ngoài ý muốn, chỉ để loopback/đường bảo vệ khi thật sự cần; không bật privileged/socket để debug.
6. **Recreate/dừng đúng service và xác minh lại:** chỉ sửa YAML không tự biến cổng đang publish của container cũ thành an toàn nếu container chưa được cập nhật.
7. **Bổ sung kiểm tra CI:** xem cấu hình merge và runtime để tránh lặp lại lỗi.

## 15. Checklist trước khi chạy một stack Compose

| Câu hỏi kiểm tra | Chuẩn mong đợi |
|---|---|
| Service nào thật sự cần cổng từ bên ngoài? | Chỉ các điểm vào đã được kiểm soát; không publish DB/admin/debug mặc định. |
| Mapping `ports` có host IP tường minh không? | Dùng loopback cho quyền truy cập chỉ trên host; kiểm tra cả IPv4/IPv6 và Engine version. |
| Có service nào đang dùng `network_mode: host`? | Nếu có, phải có lý do/phê duyệt và hiểu listener phía host. |
| Network frontend/backend được phân tách chưa? | Cấp đúng network cho từng service; không gắn admin vào network public nếu không cần. |
| `internal: true` đã được hiểu đúng chưa? | Là một lớp cách ly network, không phải auth hay bảo đảm tuyệt đối. |
| Admin/debug có `profiles` không? | Không chạy trong stack mặc định; vẫn cần không có `ports` ở base. |
| Có debugger lắng nghe `0.0.0.0` trong container không? | Không để endpoint điều khiển process bị truy cập trái phép qua network/proxy. |
| Tool có Docker socket hoặc `privileged` không? | Mặc định **không**; nếu buộc cần phải đánh giá quyền và thiết kế giám sát riêng. |
| Credentials và secret được cấp thế nào? | Chỉ cho service cần, giữ ngoài Git/image/log, dùng role tối thiểu. |
| Có reverse proxy route đến admin UI không? | Không có route public mặc định; nếu có, cần auth gateway/audit. |
| Cấu hình đã được merge và container đã chạy đúng chưa? | Kiểm tra `docker compose config`, `ps`, `port`, `inspect` trên đúng context/project. |
| Cleanup có xóa đúng phạm vi không? | Tắt Adminer/debug sau sử dụng; không xóa volume để đóng cổng. |

## 16. Bài thực hành và câu hỏi tự kiểm tra

**Bài 1 — Host port mặc định.** So sánh `"18080:8080"` với `"127.0.0.1:18080:8080"`. Mapping nào có nguy cơ mở ra các interface ngoài? Vì sao loopback vẫn chưa thay thế authentication?

**Bài 2 — ports và expose.** Khi xóa `ports` ở Adminer, tại sao `toolbox` trên cùng backend network vẫn có thể gọi `adminer:8080`? Thêm `expose: ["8080"]` có làm cổng mở ra host không?

**Bài 3 — Chạy project mặc định.** Dựng lab mà không bật profile. Dịch vụ nào được start? Vì sao `curl http://127.0.0.1:8096` có thể thành công trong khi `curl http://127.0.0.1:18080` chưa có Adminer để truy cập?

**Bài 4 — Profile không phải firewall.** Bật `--profile admin` nhưng không thêm override. Điều gì thay đổi về container đang chạy và điều gì **không thay đổi** về host port?

**Bài 5 — Debug nội bộ dùng một lần.** Chạy `docker compose --profile admin --profile debug run --rm --no-deps toolbox wget ...`. Tại sao không cần publish cổng Adminer hoặc mount Docker socket?

**Bài 6 — Override local.** Ghép `compose.admin-local.yaml` và kiểm tra `docker compose config` cùng `docker compose port adminer 8080`. Vì sao phải xác nhận `host_ip=127.0.0.1` thay vì chỉ nhìn đúng số cổng 18080?

**Bài 7 — Remote Engine.** Compose CLI nằm trên laptop nhưng Docker Engine chạy trên server. `127.0.0.1` trong host port binding thuộc về máy nào? Đường SSH tunnel có điều kiện gì để hoạt động đúng?

**Bài 8 — Network internal.** Giải thích `backend_net: internal: true` giúp giảm bề mặt truy cập ra sao và vì sao nó không chặn một container khác cùng network gọi DB/Adminer.

**Bài 9 — Docker socket.** Một người đề nghị mount `/var/run/docker.sock:/var/run/docker.sock:ro` vào toolbox để xem log dễ hơn. Vì sao `:ro` không đảm bảo Docker API chỉ có quyền đọc?

**Bài 10 — Remote debugger.** Nếu Node Inspector chạy ở `0.0.0.0:9229` trong container và port 9229 được publish lên mọi host interface, rủi ro là gì? Nếu chỉ publish host loopback, các container cùng network còn có thể kết nối trực tiếp không?

**Bài 11 — Secret scope.** Tại sao secret DB chỉ được cấp cho `db` trong lab? Nếu cần một công cụ quản trị có quyền truy cập database, bạn sẽ cấp role nào và quản lý thời gian truy cập như thế nào?

**Bài 12 — Đóng giao diện sau sử dụng.** Sau khi Adminer được bật bằng override localhost, bạn chỉ muốn giữ PostgreSQL và web chạy. Nên dùng lệnh nào? Vì sao không nên dùng `down --volumes`?

**Bài 13 — CI đồng thời.** Hai CI jobs dùng project name khác nhau nhưng cùng host port 8096. Điều gì vẫn có thể xung đột? Bạn thiết kế test container cùng network hoặc cổng động thế nào?

**Bài 14 — Reverse proxy và exposure.** Một Adminer không có `ports` nhưng proxy cùng network có route public `/db-admin` đến `adminer:8080`. Có thể coi Adminer đã được cách ly không? Cần kiểm tra những lớp nào?

**Bài 15 — Incident response.** Phát hiện trên production một admin UI bị publish `0.0.0.0:18080` trong nhiều ngày. Hãy sắp xếp các bước khoanh vùng, dừng exposure, kiểm tra log/role, rotation credential và xác minh cấu hình sau sửa.

**Bài 16 — Chính sách phát hành.** Viết checklist review Compose nhiều file: cổng được publish, địa chỉ bind, profiles, network, Docker socket, privileged, secrets, reverse proxy, quyền DB, kiểm tra runtime và cleanup đúng project.

### Dọn lab

Nếu đang chạy với override admin-local và đã dùng các profile admin/debug, tại đúng thư mục `admin-boundary-lab`:

```bash
docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin --profile debug down
```

`down` sẽ dừng/xóa container và network thuộc project theo phạm vi lệnh nhưng **giữ named volume `pg_data` mặc định**. Nếu chỉ muốn đóng Adminer mà giữ PostgreSQL/Web hoạt động, dùng `stop adminer` hoặc xóa riêng container đã dừng như mục 7.3, không tháo toàn bộ project.

File `secrets/db_password.txt` vẫn nằm trên host sau khi `down`: quản lý/xóa file password thử nghiệm theo chính sách workspace. **Không dùng `down --volumes` chỉ để đóng giao diện quản trị**; thao tác này có thể xóa PGDATA của project.

## 17. Ghi nhớ

- **Không publish admin/debug service mặc định.** Các service trên cùng Docker network có thể kết nối theo tên service và cổng container mà không cần `ports`.
- **`ports` mở mapping host; `expose` không publish host port.** `"18080:8080"` có nguy cơ bind mọi interface; `"127.0.0.1:18080:8080"` giới hạn loopback phía host nhưng chưa thay xác thực và kiểm tra môi trường.
- **`profiles` giúp chỉ chạy tool khi cần, không phải firewall.** Bật profile, gọi đích danh service và container còn sót có thể khiến công cụ vẫn chạy; phải kiểm tra `ps`/`port` và dừng sau sử dụng.
- **Tách frontend/backend network, cân nhắc `internal: true`, không mount Docker socket hoặc bật privileged vô cớ.** Network isolation không thay DB auth, quyền tối thiểu, reverse proxy access policy và secret management.
- **Giao diện quản trị nên dùng qua đường được bảo vệ** (local loopback, SSH tunnel/VPN/SSO theo yêu cầu) và không route public mặc định. Công cụ gỡ lỗi từ xa có khả năng điều khiển process phải được bảo vệ nghiêm ngặt hơn.
- **Đọc cả cấu hình đã merge lẫn runtime thực tế** bằng `docker compose config`, `ps`, `port` và `docker inspect` trên đúng Docker context/project; kiểm tra exposure là một phần của CI và quy trình phản ứng sự cố.
- **Dừng/xóa đúng service, bảo vệ dữ liệu bền vững.** `down` không xóa named volume theo mặc định, còn `down --volumes` có thể làm mất dữ liệu PostgreSQL; không dùng xóa dữ liệu để chữa lỗi mở cổng.
