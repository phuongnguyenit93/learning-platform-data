# Khai báo profiles cho công cụ quản trị, kiểm thử và chẩn đoán

## 1. Bài toán: cùng một stack nhưng không phải công cụ nào cũng cần chạy

Khi dựng ứng dụng nhiều container bằng Docker Compose, một stack phát triển thường cần các service **cốt lõi** như web/API và database. Đôi khi ta còn cần những service **phụ trợ**:

- **Công cụ quản trị**: giao diện truy vấn database, bảng điều khiển nội bộ, công cụ nhập dữ liệu.
- **Công cụ kiểm thử**: container chạy smoke test hoặc integration test rồi thoát.
- **Công cụ chẩn đoán**: container chứa shell và các tiện ích kiểm tra DNS, HTTP, mạng, log hoặc cấu hình.

Nếu khai báo tất cả như những service mặc định, mỗi lần chạy `docker compose up -d` có thể khởi động thêm giao diện quản trị không cần thiết, tạo container chẩn đoán nhàn rỗi hoặc chạy test ngoài ý muốn. Điều đó gây tốn tài nguyên, làm tăng bề mặt truy cập và khiến việc vận hành khó dự đoán.

**Docker Compose profiles** giải quyết bài toán bằng cách **bật hoặc loại service tùy chọn ra khỏi mô hình chạy của một lệnh Compose**, trong khi vẫn giữ các khai báo trong cùng `compose.yaml`.

Bài thuộc chương **Profiles và dịch vụ tùy chọn**, module **DEVOPS_DOCKER_COMPOSE**. Bạn sẽ thực hành thiết kế một stack có web, PostgreSQL, Adminer, smoke test và container debug; biết khi nào dùng `--profile`, `COMPOSE_PROFILES`, gọi đích danh service, và kiểm tra ranh giới dependency, network, secrets, volume, healthcheck và quyền truy cập.

> **Nguyên tắc thiết kế:** service bắt buộc để ứng dụng chạy bình thường **không nên gắn profile**; service quản trị, kiểm thử và chẩn đoán **nên có profile rõ nghĩa**. Profile là công cụ **chọn service**, không phải cơ chế phân quyền hay tường lửa.

## 2. Profiles hoạt động như thế nào?

### 2.1. Khai báo profiles ở cấp service

```yaml
services:
  web:
    image: nginx:stable-alpine

  db:
    image: postgres:17-alpine

  adminer:
    image: adminer:4
    profiles: ["admin"]
    depends_on:
      - db

  diagnostic:
    image: alpine:3.21
    profiles: ["debug"]
    command: ["sleep", "3600"]
```

Đây là **ví dụ minh họa cấu trúc**, chưa phải stack chạy ngay: PostgreSQL cần cấu hình mật khẩu khởi tạo/volume, còn các service cần network và quyền truy cập phù hợp trong môi trường thực tế.

Diễn giải:

- `web` và `db` **không có** `profiles` → luôn nằm trong mô hình service được bật mặc định.
- `adminer` có `profiles: ["admin"]` → chỉ được chọn nếu profile `admin` được kích hoạt hoặc người dùng **gọi đích danh** service `adminer`.
- `diagnostic` có `profiles: ["debug"]` → tương tự với `debug`.
- Cú pháp `profiles` là **mảng tên**, ngay cả khi chỉ có một profile.

### 2.2. Hình dung tập service theo profile

```mermaid
flowchart TD
    Core["Service lõi luôn được chọn<br/>web, db"]
    Profiles{"Lệnh Compose bật profile nào?"}
    Admin["adminer<br/>profiles: [admin]"]
    Test["smoke_test<br/>profiles: [test]"]
    Debug["diagnostic<br/>profiles: [debug]"]
    Core --> Profiles
    Profiles -->|"Không có profile"| Core
    Profiles -->|"admin"| Admin
    Profiles -->|"test"| Test
    Profiles -->|"debug"| Debug
```

Sơ đồ diễn tả **chọn service**, không phải cơ chế tự động gắn thêm tất cả dependency. Khi một service được chọn có `depends_on`, Compose còn phải kiểm tra ràng buộc dependency có hợp lệ trong mô hình đã lọc profile hay không.

### 2.3. Quy tắc chọn

| Khai báo service | Không bật profile | Bật `admin` | Bật `test` | Bật `admin` và `test` |
|---|---|---|---|---|
| Không có `profiles` | **Chọn** | **Chọn** | **Chọn** | **Chọn** |
| `profiles: ["admin"]` | Bỏ qua | **Chọn** | Bỏ qua | **Chọn** |
| `profiles: ["test"]` | Bỏ qua | Bỏ qua | **Chọn** | **Chọn** |
| `profiles: ["admin", "test"]` | Bỏ qua | **Chọn** | **Chọn** | **Chọn** |
| `profiles: ["debug"]` | Bỏ qua | Bỏ qua | Bỏ qua | Bỏ qua |

Một service có nhiều profile dùng logic **OR**: chỉ cần **ít nhất một** profile tương ứng được bật. Không phải đợi tất cả tên trong mảng cùng được bật.

Các tên profile hợp lệ tuân theo mẫu trong Compose Specification `[a-zA-Z0-9][a-zA-Z0-9_.-]+`. Dùng những tên có nghĩa như `admin`, `test`, `debug`, `dev-tools`. Tránh tên chứa khoảng trắng hoặc ký tự `/`; không nhầm **tên profile** với **tên project**.

## 3. Ba cách bật service tùy chọn

### 3.1. Bật một profile cho một lệnh

```bash
docker compose --profile admin up -d
```

Khi bật `admin`, Compose chọn **các service lõi** và **mọi service gắn profile admin**. Không cần sửa YAML hoặc copy sang tệp Compose riêng.

Để chỉ khởi động các service lõi:

```bash
docker compose up -d
```

Để bật cả quản trị và debug:

```bash
docker compose --profile admin --profile debug up -d
```

`--profile` là tùy chọn **cấp lệnh Compose**, đặt trước subcommand `up`/`config`/`down` theo cú pháp thông thường.

### 3.2. Dùng COMPOSE_PROFILES

Trên Bash/Zsh:

```bash
COMPOSE_PROFILES=admin docker compose up -d
COMPOSE_PROFILES=admin,debug docker compose up -d
```

Hoặc trong shell đã đặt biến:

```bash
export COMPOSE_PROFILES=admin,debug
docker compose up -d
```

Trên PowerShell:

```powershell
$env:COMPOSE_PROFILES = "admin,debug"
docker compose up -d
```

**Lưu ý:** khi để biến `COMPOSE_PROFILES` trong terminal hoặc pipeline, những lệnh Compose tiếp theo cũng có thể tiếp tục bật profile đó. Nếu muốn quay về mặc định, hãy xóa hoặc đặt lại biến theo shell; trên PowerShell có thể dùng:

```powershell
Remove-Item Env:COMPOSE_PROFILES -ErrorAction SilentlyContinue
```

Với Bash:

```bash
unset COMPOSE_PROFILES
```

Một tệp `.env` dùng để Compose cấu hình cũng có thể chứa `COMPOSE_PROFILES`. Đừng bỏ sót nguồn này khi thấy một công cụ tùy chọn bất ngờ được kích hoạt trên CI.

### 3.3. Gọi đích danh một service có profile

Đây là điểm **rất quan trọng** đối với công cụ test/debug:

```bash
docker compose run --rm smoke_test
```

Nếu `smoke_test` khai báo `profiles: ["test"]`, Compose **cho phép gọi trực tiếp** service đó dù lệnh không có `--profile test`.

Tương tự:

```bash
docker compose up -d adminer
```

có thể khởi động **riêng service adminer** và các dependency phù hợp dù profile `admin` không được bật tường minh.

Nhưng **không được hiểu** là gọi một service có profile sẽ làm **mọi service khác cùng profile** đều khởi động. Compose chỉ chọn service được chỉ định và những dependency hợp lệ, trừ khi bạn thật sự bật profile cho toàn bộ mô hình.

| Lệnh | Ý nghĩa chính |
|---|---|
| `docker compose up -d` | Bật các service **không có profile**. |
| `docker compose --profile admin up -d` | Bật service lõi cùng **tất cả service thuộc admin**. |
| `docker compose --profile test --profile debug up -d` | Bật lõi, test và debug. |
| `docker compose run --rm smoke_test` | Chạy một container **one-off** của smoke_test và dependency phù hợp; không bật mọi service test khác. |
| `docker compose up -d adminer` | Khởi động service adminer được chỉ đích danh và dependency hợp lệ. |

Chạy `run` là một quyết định khác với `up`: `run` tạo container one-off, `--rm` xóa container one-off khi kết thúc, và **không tự publish service ports** trừ khi dùng `--service-ports`/`-p`. Do đó, với công cụ quản trị giao diện web như Adminer, nên dùng `up -d adminer` thay vì `run adminer` khi cần truy cập cổng host được khai báo.

### 3.4. Bật tất cả profile — chỉ dùng khi thật cần

Docker Compose hỗ trợ:

```bash
docker compose --profile "*" config --services
```

Dấu sao được đặt trong quote để shell không mở rộng thành danh sách file. Lệnh này giúp xem mô hình khi **mọi profile** cùng bật.

Cẩn trọng nếu đổi thành `up -d`: việc bật toàn bộ profile có thể chạy cả các service kiểm thử one-off, công cụ quản trị hoặc container chẩn đoán. **Không nên dùng `--profile "*" up` làm thói quen vận hành.**

## 4. Chọn profile theo chức năng: admin, test và debug

### 4.1. Profile admin: công cụ quản trị

Giao diện quản trị database có thể hữu ích trong development nhưng không nhất thiết cần chạy cả ngày.

```yaml
services:
  adminer:
    image: adminer:4
    profiles: ["admin"]
    environment:
      ADMINER_DEFAULT_SERVER: db
    ports:
      - "127.0.0.1:18081:8080"
    depends_on:
      db:
        condition: service_healthy
```

- `profiles: ["admin"]` giúp giao diện chỉ chạy khi cần.
- `ADMINER_DEFAULT_SERVER: db` trỏ tới **tên service database** trên network Compose, không phải host port.
- `127.0.0.1:18081:8080` publish Adminer trên **loopback của Docker host**, không mở mặc định ra mọi giao diện host.
- `depends_on.db.condition: service_healthy` yêu cầu database có healthcheck phù hợp để chờ lúc khởi động.

**Bảo mật:** profile **không phải quyền truy cập**. Người có quyền điều khiển Docker Engine vẫn có thể gọi `adminer` trực tiếp dù profile không active. Hãy giới hạn tài khoản DB, bảo vệ secrets, tránh công bố Adminer ra Internet và xem xét network/firewall/auth phù hợp. Đối với Engine từ xa, `127.0.0.1` nói tới loopback **của host chạy Engine**, không tự là loopback laptop.

### 4.2. Profile test: công việc chạy rồi kết thúc

```yaml
services:
  smoke_test:
    image: python:3.12-alpine
    profiles: ["test"]
    command: ["python", "-c", "print('test example')"]
    restart: "no"
```

Một test container thường **không cần chạy lâu dài**. Dùng:

```bash
docker compose run --rm smoke_test
```

để chạy khi cần và dọn one-off container sau khi kết thúc. Lệnh `run` truyền exit code của chương trình test theo hành vi CLI, phù hợp làm tín hiệu pass/fail cho CI.

Nếu chạy `docker compose --profile test up -d`, Compose có thể tạo một service container test chạy xong rồi ở trạng thái `Exited`; điều đó **không đồng nghĩa test cần được duy trì chạy nền**. Với quy trình test rõ ràng, gọi test một lần theo mục đích thường dễ quản lý hơn.

Một test thật nên kiểm tra endpoint/credential đúng môi trường, có timeout hữu hạn và không phá dữ liệu của service production.

### 4.3. Profile debug: dụng cụ chẩn đoán chủ động

```yaml
services:
  debug:
    image: alpine:3.21
    profiles: ["debug"]
    command: ["sleep", "3600"]
```

Một container chẩn đoán nên:

- Chỉ chạy **khi điều tra sự cố**.
- Ở trên **Docker network cần kiểm tra**; nếu cần gọi API/DB, dùng tên service và cổng container.
- Có **ít quyền nhất có thể**: tránh `privileged: true`, tránh mount `/var/run/docker.sock`, tránh bind mount cả host filesystem hoặc file secret không cần thiết.
- Có vòng đời rõ ràng: ưu tiên `docker compose run --rm debug ...` khi chỉ cần một lệnh, thay vì để container debug chạy thường trực.
- Không in token, URL chứa credential hoặc payload cá nhân lên output/log.

Đối với nhu cầu network sâu hơn (ví dụ tcpdump), hãy dùng image/capabilities được phê duyệt riêng cho môi trường đó; đừng mặc định thêm `NET_ADMIN` hoặc cấp quyền root rộng chỉ để chạy một phép thử DNS.

## 5. Dependencies: profiles không tự giải quyết mọi ràng buộc

Profile bật/tắt service là một cơ chế **lọc mô hình**, còn `depends_on` là ràng buộc giữa các service trong mô hình đang hiệu lực. Hai cơ chế phải nhất quán.

### 5.1. Thiết kế tốt: optional phụ thuộc core

```yaml
services:
  db:
    image: postgres:17-alpine
    # Cần cấu hình init/password và healthcheck khi chạy thực tế.

  adminer:
    image: adminer:4
    profiles: ["admin"]
    depends_on:
      - db
```

Ở đây, `db` không có profile, nên luôn có mặt trong mô hình. Bật `admin` hoặc gọi đích danh `adminer` không tạo ràng buộc thiếu service. Đây là mẫu rất phù hợp: **công cụ phụ thuộc vào ứng dụng lõi, không phải ngược lại**.

### 5.2. Thiết kế sai: core phụ thuộc vào optional

```yaml
services:
  api:
    image: your-api-image:dev
    depends_on:
      - debug_sidecar

  debug_sidecar:
    image: alpine:3.21
    profiles: ["debug"]
```

Khi `docker compose up` mà không bật `debug`, `api` vẫn được chọn nhưng `debug_sidecar` bị lọc khỏi model. Ràng buộc `depends_on` không được đáp ứng, nên Compose có thể báo **lỗi cấu hình/mô hình không hợp lệ**, thay vì tự kích hoạt profile debug.

**Sửa:** bỏ phụ thuộc bắt buộc của API vào tool debug nếu debug thật sự chỉ là tùy chọn; hoặc thiết kế lại dependency/cùng profile khi dependency thực sự chỉ phục vụ mode đặc biệt. Đừng dùng profile để giấu một dependency bắt buộc của core.

### 5.3. Bẫy cross-profile dependency

```yaml
services:
  test_data:
    image: alpine:3.21
    profiles: ["test"]

  debug_tool:
    image: alpine:3.21
    profiles: ["debug"]
    depends_on:
      - test_data
```

Bật **chỉ** `debug` làm `debug_tool` được chọn nhưng `test_data` vẫn bị loại vì chỉ thuộc `test`. Compose **không tự bật một profile khác** chỉ vì `depends_on` nhắc đến service của profile đó. Theo Compose Specification, cấu hình có thể trở thành không hợp lệ.

Cách xử lý:

- Nếu tool debug cần dependency này mọi khi, đặt service dependency **không có profile** khi nó thực sự là core.
- Nếu cả hai thật sự thuộc cùng mode, gắn **profile chung** thích hợp, ví dụ `test_data.profiles: ["debug", "test"]` và kiểm tra lại các trường hợp.
- Nếu cần phối hợp hai mode rõ ràng, bật **cả hai**: `docker compose --profile debug --profile test ...`.
- Tránh thiết kế trong đó người dùng phải đoán quan hệ ẩn giữa nhiều profile mới có thể chạy công cụ.

**Lưu ý về gọi đích danh:** khi chỉ định `docker compose run debug_tool`, Compose tự xét profile của **debug_tool**, chứ không tự đảm bảo dependency ở một profile khác không liên quan được đưa vào. Hãy kiểm tra tính hợp lệ của đồ thị dependency trước khi dựa vào cơ chế này.

### 5.4. Profiles không lọc tất cả tài nguyên cấp cao nhất

Compose Specification xác định phần **service** (và jobs trong các phiên bản có hỗ trợ) là nơi áp dụng profile. Các khai báo cấp cao như `networks`, `volumes`, `configs`, `secrets` **không tự trở thành tài nguyên “có profile”**.

Điều này không có nghĩa Docker Engine phải tạo mọi volume/network ngay lập tức; việc tạo tài nguyên còn phụ thuộc các service thực sự được chạy. Nhưng khai báo một secret ở cấp cao cũng **không tự cấp nó cho mọi container** — mỗi service vẫn phải được cấp secret qua `services.<name>.secrets`.

Một debug service **không** được có quyền đọc secret chỉ vì nó được bật cùng profile với app đang sử dụng secret đó.

## 6. Lab tự chứa: core web+Postgres, Adminer theo admin, test theo test, debug theo debug

Lab dùng những image phổ biến và không cần build mã ứng dụng. Nó tập trung vào **profile selection** và chứng minh:

1. Chạy mặc định chỉ có **web và database**.
2. Bật `admin` mới chạy **Adminer**.
3. Gọi `smoke_test` đích danh bằng `run --rm` dù không bật `test`.
4. Gọi `debug` đích danh, dùng DNS Docker để chẩn đoán network.
5. Không có service tùy chọn nào được cấp secret database một cách tự động.

### 6.1. Chuẩn bị thư mục

Tạo một thư mục thực hành riêng, ví dụ:

```text
compose-profiles-lab/
├── compose.yaml
├── site/
│   └── ready.txt
└── secrets/
    └── db_password.txt
```

**Chỉ dùng thông tin giả phục vụ lab.** Tệp `db_password.txt` chứa mật khẩu phát triển demo, không dùng lại trên hệ thống thật, không commit vào Git. Trên Bash/Zsh:

```bash
mkdir -p site secrets
printf 'OK\n' > site/ready.txt
printf 'training-only-password' > secrets/db_password.txt
```

Trên PowerShell (dùng encoding ASCII cho nội dung đơn giản):

```powershell
New-Item -ItemType Directory -Force -Path site, secrets
Set-Content -Path site/ready.txt -Value "OK" -Encoding Ascii
Set-Content -Path secrets/db_password.txt -Value "training-only-password" -NoNewline -Encoding Ascii
```

PostgreSQL official image hỗ trợ `POSTGRES_PASSWORD_FILE` để nhận mật khẩu từ file secret. Khi volume database đã khởi tạo, sửa file password **không tự đổi password trong database hiện có**. Lab giả định volume chưa có cluster hoặc đã khởi tạo đúng mật khẩu demo từ trước.

### 6.2. Tệp compose.yaml đầy đủ

```yaml
name: compose-profiles-lab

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
      - --directory
      - /site
    volumes:
      - type: bind
        source: ./site
        target: /site
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:18080:8000"
    networks:
      - appnet
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready.txt', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: labdb
      POSTGRES_USER: labuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - appnet
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2'
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  adminer:
    image: adminer:4
    profiles: ["admin"]
    environment:
      ADMINER_DEFAULT_SERVER: db
    ports:
      - "127.0.0.1:18081:8080"
    networks:
      - appnet
    depends_on:
      db:
        condition: service_healthy

  smoke_test:
    image: python:3.12-alpine
    profiles: ["test"]
    networks:
      - appnet
    depends_on:
      web:
        condition: service_healthy
      db:
        condition: service_healthy
    restart: "no"
    command:
      - python
      - -c
      - |
        import socket
        import urllib.request

        with urllib.request.urlopen("http://web:8000/ready.txt", timeout=3) as r:
            assert r.status == 200
            assert r.read().strip() == b"OK"

        with socket.create_connection(("db", 5432), timeout=3):
            pass

        print("SMOKE_TEST_PASS")

  debug:
    image: alpine:3.21
    profiles: ["debug"]
    command: ["sleep", "3600"]
    networks:
      - appnet
    depends_on:
      web:
        condition: service_started

networks:
  appnet: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Các service không có `profiles` là **web** và **db**. Các service có `profiles` là **adminer**, **smoke_test** và **debug**.

### 6.3. Phân tích thiết kế lab

| Service | Profile | Cách truy cập/ý định | Dependency | Có secret DB? |
|---|---|---|---|---|
| `web` | **Không có** | HTTP nội bộ `web:8000`, host loopback `18080` | Không | Không |
| `db` | **Không có** | PostgreSQL nội bộ `db:5432` | Không | **Có**, qua file |
| `adminer` | `admin` | GUI trên loopback `18081`, kết nối DB qua service DNS | DB healthy | Không; đăng nhập DB bằng credential demo |
| `smoke_test` | `test` | Test HTTP web + kết nối TCP tới DB, kết thúc rồi thoát | Web và DB healthy | Không |
| `debug` | `debug` | Kiểm tra DNS/HTTP trên network Compose | Web started | Không |

Điểm thiết kế quan trọng:

- Không publish port 5432 của PostgreSQL ra host. Adminer, test và debug ở **cùng Docker network** với DB nên dùng tên `db` và cổng container `5432`.
- Healthcheck PostgreSQL dùng `pg_isready`: chỉ cho biết server đang chấp nhận kết nối, **không chứng minh credentials đã đúng hay migrations hoàn thành**.
- `smoke_test` kiểm tra HTTP và **TCP reachability** đến database, chưa phải integration test đăng nhập hay chạy SQL thật. Nếu cần kiểm tra SQL, bổ sung test client có quyền và dữ liệu test riêng.
- `adminer` không cần được cấp file `db_password`; người thực hành đăng nhập bằng mật khẩu **demo** đã tạo ở `db_password.txt`, nhưng không nên cho tool debug được mount file đó mặc định.
- Database có **named volume** để giữ dữ liệu khi service được recreate; profile không thay đổi quy tắc vòng đời volume.
- `web` không dùng DB trực tiếp trong lab nên **không tạo phụ thuộc giả** `web depends_on db`.

### 6.4. Preflight: xem mô hình trước khi chạy

Từ đúng thư mục `compose-profiles-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose config --profiles
docker compose config --services
```

Kết quả `config --profiles` dự kiến liệt kê `admin`, `debug` và `test`, thứ tự hiển thị tùy phiên bản. Danh sách này cho biết **những profile được khai báo**, không có nghĩa chúng đang chạy.

`config --services` khi không bật profile giúp kiểm tra **các service đang được chọn trong model**, dự kiến là `web` và `db`. Nếu `COMPOSE_PROFILES` đã được đặt trong shell hoặc `.env`, kết quả có thể khác; hãy kiểm tra nguồn biến khi thấy công cụ phụ trợ tự xuất hiện.

Xem model khi bật admin:

```bash
docker compose --profile admin config --services
```

Dự kiến có `web`, `db`, `adminer`; không tự thêm `smoke_test` hoặc `debug`.

### 6.5. Chạy mặc định: chỉ core services

```bash
docker compose up -d
docker compose ps
```

Dự kiến `web` và `db` được tạo/khởi động. `adminer`, `smoke_test`, `debug` **không tự chạy** nếu chưa bật profile và chưa chỉ định service.

Kiểm tra web:

```bash
docker compose exec web python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/ready.txt', timeout=3).read().decode().strip())"
```

Dự kiến:

```text
OK
```

Từ Docker host cục bộ cũng có thể gọi:

```bash
curl http://127.0.0.1:18080/ready.txt
```

Nếu Docker Engine là remote context, cổng loopback ở host từ xa; đừng mặc định `localhost:18080` trên laptop phải truy cập được.

### 6.6. Bật admin profile và quản trị DB

```bash
docker compose --profile admin up -d
docker compose --profile admin ps
```

Dự kiến gồm ba service `web`, `db`, `adminer`. Khi database khỏe, truy cập Adminer trên host có Engine local:

```text
http://127.0.0.1:18081/
```

Thông số đăng nhập **chỉ cho lab**:

| Trường Adminer | Giá trị |
|---|---|
| System | PostgreSQL |
| Server | `db` |
| Username | `labuser` |
| Password | Giá trị demo trong `secrets/db_password.txt` |
| Database | `labdb` |

Đừng nhập mật khẩu hệ thống thật vào Adminer không được quản trị/kiểm soát phù hợp. Bind loopback hạn chế bề mặt mạng nhưng **không phải biện pháp xác thực bổ sung**; với remote Engine hoặc Docker Desktop cần kiểm chứng chính sách truy cập thực tế.

Tắt riêng Adminer nếu không còn cần:

```bash
docker compose --profile admin stop adminer
```

`stop` giữ container đã tạo để có thể start lại; nếu muốn dọn các container của một tập profile, xem mục **dọn dẹp cuối lab**. Đừng dùng `down` khi vẫn muốn giữ web/database đang chạy, vì `down` áp dụng tới những service lõi trong model.

### 6.7. Chạy smoke test một lần dù không bật profile

```bash
docker compose run --rm smoke_test
```

Đây là **targeted service**: Compose tự chọn `smoke_test` có profile `test` và khởi động những dependency hợp lệ đã khai báo nếu cần. Những service khác chỉ thuộc `test` **không mặc nhiên chạy theo**.

Kết quả dự kiến:

```text
SMOKE_TEST_PASS
```

Nếu lệnh trả exit code khác 0, test đã thất bại và cần xem output/health status, không kết luận Compose profiles lỗi. Câu lệnh Python này kiểm chứng HTTP response từ web và TCP connection tới DB; **không kiểm tra mật khẩu DB hay truy vấn SQL**.

Với CI, sử dụng exit code của test trong pipeline. `--rm` xóa container one-off sau khi nó kết thúc, nhưng **không xóa named volume database** và **không tự dọn toàn bộ core stack**.

**Phân biệt:** nếu bạn chạy `docker compose --profile test up -d`, `smoke_test` được chọn như một service và có thể chạy xong ở trạng thái `Exited`. Đó không phải cách thích hợp để giữ test “đang sống” lâu dài.

### 6.8. Chạy công cụ chẩn đoán đúng network

Lệnh một lần để kiểm tra nội bộ:

```bash
docker compose run --rm debug sh -c 'wget -qO- http://web:8000/ready.txt && nslookup db'
```

Kỳ vọng thấy `OK` từ web và thông tin DNS về service `db`. Image Alpine có những tiện ích BusyBox cơ bản; nếu một tag image custom thiếu `wget` hay `nslookup`, hãy kiểm tra công cụ sẵn có và chọn image phù hợp thay vì tuyên bố network hỏng.

Lệnh `run --rm debug` chỉ tạo **một container debug one-off**, không khởi động Adminer hoặc test. Tên `web` và `db` được phân giải qua Docker network `appnet`; dùng host port `18080` ở trong container khác sẽ nhầm với container port `8000`.

Muốn mở phiên làm việc tương tác khi terminal hỗ trợ:

```bash
docker compose run --rm debug sh
```

Trong shell của debug, có thể chạy:

```sh
wget -qO- http://web:8000/ready.txt
nslookup db
```

Thoát `sh` để xóa container one-off. Không mount Docker socket, filesystem host hay secret chỉ để chạy hai lệnh trên.

### 6.9. Bật nhiều profile đồng thời

Để thấy cả Adminer và debug tool:

```bash
docker compose --profile admin --profile debug up -d
docker compose --profile admin --profile debug ps
```

Lúc này `debug` là service dài hạn chạy `sleep 3600`, còn `adminer` chạy HTTP server; `smoke_test` không được chọn vì `test` chưa active. Đây là ví dụ cho thấy **bật cả profile** khác với **gọi một service debug one-off**.

Nếu chỉ cần debug một lệnh, `docker compose run --rm debug ...` tiết kiệm tài nguyên và dễ cleanup hơn.

### 6.10. Dọn lab đúng phạm vi, không xóa dữ liệu

Nếu trước đó đã bật cả admin/debug, có thể dọn stack với đủ profile để Compose nhìn thấy các service tùy chọn:

```bash
docker compose --profile admin --profile test --profile debug down
```

`down` không chỉ dừng công cụ tùy chọn; nó cũng dừng và xóa các **core service** và network được Compose quản lý, nên chỉ chạy khi bạn thực sự muốn kết thúc toàn bộ lab.

**Không dùng** lệnh sau nếu muốn giữ PostgreSQL data:

```bash
docker compose --profile admin --profile test --profile debug down -v
```

`down -v` có thể xóa named volume `db_data` và toàn bộ dữ liệu trong đó. Một lần test fail hoặc Adminer không đăng nhập được **không phải lý do** để xóa volume.

**Lưu ý quan trọng:** sau khi chạy một profile với `up -d`, việc gọi lại `docker compose up -d` **không đảm bảo dừng công cụ đã chạy trước đó**. Dùng `stop adminer` hoặc `down` với profile tương ứng khi muốn kiểm soát vòng đời rõ ràng.

## 7. Tại sao profile không thay thế môi trường và quyền truy cập?

### 7.1. Profile không phải bảo mật

Một service `adminer` bị bỏ qua khi chạy `docker compose up` không có nghĩa người có quyền truy cập Docker Engine bị **cấm** chạy Adminer. Họ có thể gọi service đó đích danh. Vì vậy:

- Phân quyền truy cập **Docker Engine** và host phù hợp.
- Không dùng `profiles` để bảo vệ secrets.
- Chỉ cấp `secrets`, `configs` hoặc bind mount nhạy cảm cho service thực sự cần.
- Không publish database port nếu các công cụ nội bộ có thể kết nối bằng Docker DNS.
- Cấp tài khoản database quyền tối thiểu; phân tách tài khoản đọc/ghi nếu có giao diện quản trị.
- Không đặt công cụ chẩn đoán ở mạng production chỉ vì profile `debug` có vẻ “ẩn”.

### 7.2. Profile không phải ranh giới project

Hai project khác nhau có thể đều bật `admin`:

```bash
docker compose -p app-dev --profile admin up -d
docker compose -p app-test --profile admin up -d
```

Hai project có tên volume/network container được phân tách theo quy tắc thông thường, nhưng nếu cả hai cùng publish `127.0.0.1:18081` trên **cùng Engine**, project thứ hai có thể gặp **xung đột host port**.

`-p` quản lý định danh project, còn `--profile` quản lý **service nào được chọn** trong project. Chúng giải quyết hai vấn đề khác nhau.

### 7.3. Không phải mọi công cụ nên tồn tại thường trực

Một công cụ chẩn đoán có quyền truy cập network nội bộ có thể tăng bề mặt quan sát. Một service test chạy theo profile `test` có thể sửa dữ liệu nếu test script được viết như vậy.

Đối với dev/test:

- Dùng `run --rm` cho tác vụ một lần.
- Dùng database test và dữ liệu giả, tránh thao tác lên volume chung với production.
- Đặt tài nguyên debug sau profile và **không bật profile này mặc định trên CI/deploy**.
- Lưu log đủ để điều tra, không ghi password/token lên output.
- Bảo đảm cleanup không đụng vào volume ngoài phạm vi thử nghiệm.

## 8. Profiles so với những cách tách cấu hình khác

Profiles là cách chọn **service**, không phải công cụ biến đổi mọi thuộc tính của service.

| Cơ chế | Giải quyết vấn đề | Ví dụ |
|---|---|---|
| `profiles` | Có chọn service tùy chọn không? | Chỉ bật Adminer khi `admin` active. |
| `-f compose.yaml -f compose.dev.yaml` | Ghi đè/bổ sung cấu hình của service hoặc tài nguyên | Dev bind mount source, đổi host port. |
| `--env-file` / `.env` | Cung cấp giá trị để nội suy cấu hình | Chọn host port, image tag, biến môi trường. |
| `-p` / `COMPOSE_PROJECT_NAME` | Tách định danh container/network/volume theo project | Hai stack chạy song song. |
| `depends_on` + healthcheck | Điều phối dependency lúc startup | Adminer đợi DB healthy. |
| `networks` | Điều khiển đường kết nối giữa service | Debug tham gia đúng network để kiểm tra. |
| `secrets` / `configs` | Cấp dữ liệu nhạy cảm/config theo service | DB nhận password file, debug không tự nhận. |

Nếu bạn muốn bật **Adminer** nhưng cũng muốn **thay memory limit, image tag, command của web** theo môi trường, profiles một mình không thực hiện những ghi đè đó. Có thể kết hợp profiles với override Compose file hoặc biến nội suy, theo thiết kế rõ ràng.

Đừng tạo nhiều profile như `admin-prod`, `admin-test` để thay thế chiến lược phân quyền hoặc quản lý môi trường. Trong sản xuất, công cụ quản trị nên chịu quy trình phê duyệt, network và credential riêng.

## 9. Những lỗi thường gặp khi dùng profiles

### 9.1. Dịch vụ core vô tình bị gắn profile

```yaml
services:
  api:
    image: your-api-image:dev
    profiles: ["dev"]
```

Nếu không bật `dev`, API bị lọc khỏi mô hình khi `docker compose up`. Với những service **luôn phải có mặt**, hãy bỏ `profiles`. Dùng override file nếu chỉ muốn thay cấu hình API trong development.

### 9.2. Tool optional phụ thuộc service thuộc profile khác

```yaml
services:
  test_db:
    image: postgres:17-alpine
    profiles: ["test"]

  debugger:
    image: alpine:3.21
    profiles: ["debug"]
    depends_on:
      - test_db
```

Bật `debug` một mình có thể làm đồ thị dependency không hợp lệ vì `test_db` bị loại. Hãy thiết kế chung profile, kích hoạt cả hai có chủ đích, hoặc tách dependency phù hợp.

### 9.3. Bật profile nhưng tưởng công cụ chỉ chạy một lần

`docker compose --profile test up -d` có thể chạy test như service; nếu test kết thúc, container có thể vẫn được liệt kê ở trạng thái exited. Nếu muốn one-off test và exit code cho CI, dùng `docker compose run --rm smoke_test`.

### 9.4. Gọi trực tiếp tool rồi tưởng mọi tool cùng profile được bật

Một profile `debug` có hai service `debug_shell` và `log_viewer`. Chạy:

```bash
docker compose run --rm debug_shell sh
```

không mặc nhiên khởi động `log_viewer`. Muốn cả nhóm, bật `--profile debug` khi chạy `up`; muốn một công cụ, gọi đích danh như trên.

### 9.5. Port công cụ quản trị bị chiếm

Adminer ở profile `admin` publish host `18081`; một project khác cũng dùng cổng này. Lỗi port allocated là lỗi **host port conflict**, không phải lỗi kích hoạt profile. Đổi host port hoặc dừng đúng service sau khi xác minh, không xóa database volume.

### 9.6. Down không dọn hết tool đã bật

Sau một lần chạy `docker compose --profile admin up -d`, việc gọi `docker compose down` không bật profile có thể chỉ xét core services. Muốn dọn tool còn chạy, dùng cùng profile khi `down` hoặc gọi `stop`/`rm` đúng service, theo lệnh và phiên bản Compose hỗ trợ.

### 9.7. Profile active do biến môi trường quên xóa

CI runner có `COMPOSE_PROFILES=debug`, dẫn tới debug service xuất hiện ngoài ý muốn khi gọi `docker compose up`. Kiểm tra shell/`.env` và `docker compose config --services`; xóa biến tại đúng phạm vi trước khi chạy lệnh dự kiến chỉ có core.

### Bảng khắc phục nhanh

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/khắc phục |
|---|---|---|
| `docker compose up` không tạo Adminer | Adminer nằm trong profile không active | `--profile admin up -d` hoặc gọi `up -d adminer`. |
| Bật debug nhưng dependency không có | Dependency nằm ở profile khác bị loại | Kiểm tra `depends_on`, kích hoạt profile phù hợp hoặc thiết kế lại. |
| Gọi `run debug` mà cổng host không mở | `run` không publish service ports mặc định | Dùng `up` cho GUI/web tool; chỉ dùng `--service-ports` nếu chủ động và port trống. |
| Test chạy xong rồi bị `Exited` | One-off test được chạy bằng `up` | Sử dụng `run --rm` khi cần job kiểm thử một lần. |
| Bật admin nhưng core DB chưa ready | `depends_on` chỉ `service_started` hoặc healthcheck DB sai | Dùng DB healthcheck và `condition: service_healthy`. |
| Tool debug không thấy hostname `db` | Không ở cùng network, DNS/service chưa chạy | Kiểm tra `networks`, `docker compose ps`, thử DNS. |
| Adminer truy cập host không được | Bind loopback ở **remote Engine**, port conflict hoặc firewall | Xác minh Docker context/host port, không mở tất cả interface bừa bãi. |
| Profile vô tình bật trên CI | `COMPOSE_PROFILES` từ shell/`.env` | Xóa/ghi đè biến; đối chiếu `config --services`. |
| Cùng project nhưng lần khác không thấy tool đã dừng | Lệnh chỉ chọn core/profile khác hoặc đã stop tool | Kiểm tra `docker ps -a` theo project, bật đúng profile khi thao tác. |
| Xóa volume sau chạy test | Dùng `down -v` thay vì `run --rm`/`down` | Khôi phục từ backup nếu có; không dùng -v trong cleanup thường lệ. |

## 10. Quy trình vận hành đề xuất

### Khi bắt đầu một ngày phát triển

```bash
docker compose config --quiet
docker compose up -d
docker compose ps
```

Chỉ core nên chạy. Nếu cần quản trị database:

```bash
docker compose --profile admin up -d adminer
```

Sau khi làm xong:

```bash
docker compose --profile admin stop adminer
```

Nếu cần kiểm thử nhanh:

```bash
docker compose run --rm smoke_test
```

Nếu có lỗi DNS/HTTP:

```bash
docker compose run --rm debug sh -c 'nslookup db; wget -qO- http://web:8000/ready.txt'
```

Chỉ dọn **toàn bộ** khi muốn kết thúc stack:

```bash
docker compose --profile admin --profile test --profile debug down
```

### Khi đưa vào CI

- Đặt **project name riêng cho job** nếu nhiều job cùng dùng một Engine, tránh trùng container/network/volume.
- Không bật `admin` hoặc `debug` mặc định; chỉ bật `test` khi test tool thực sự cần.
- Dùng `docker compose run --rm smoke_test` và kiểm tra exit code.
- Healthcheck/`depends_on` giúp giảm race lúc startup nhưng **không thay thế retry và integration test**.
- Không dùng database production hoặc volume external production cho test.
- Dọn đúng project và theo retention policy; không chạy `down -v` thiếu kiểm soát.

### Khi triển khai lên môi trường chia sẻ

- Audit `COMPOSE_PROFILES` và tất cả `--profile` trong script.
- Không coi “không active” là hạn chế quyền: người có Docker Engine access vẫn có thể gọi tool.
- Không để debug container có Docker socket hoặc mount credential không cần thiết.
- Đảm bảo port công cụ quản trị không public; ưu tiên VPN, tunnel, gateway và auth theo chính sách tổ chức.
- Thiết kế backup/rollback cho dữ liệu bền vững; profile không quản lý lifecycle database thay bạn.

## 11. Checklist thiết kế profiles

1. **Xác định core services**: thiếu những service nào thì ứng dụng không phục vụ được?
2. **Để core không có profiles**, tránh lệ thuộc vào một biến shell có thể quên đặt.
3. **Đặt profile theo mục đích**: `admin`, `test`, `debug`; không dùng tên mơ hồ.
4. **Một service có thể thuộc nhiều profile** khi hợp lý; hiểu rằng match **bất kỳ một** profile là đủ.
5. **Optional chỉ phụ thuộc vào core**, hoặc profile tương thích; kiểm tra `depends_on` theo mọi cách bật dự kiến.
6. **Chọn lệnh đúng**: `up` cho GUI cần chạy lâu; `run --rm` cho test/chẩn đoán một lần.
7. **Xem model trước**: `docker compose config --profiles` và `config --services` theo profile active.
8. **Giữ network và port tối thiểu**: không publish DB chỉ vì Adminer hoặc debug cần truy cập nội bộ.
9. **Cấp secrets theo service**, không cấp mặc định cho công cụ test/debug.
10. **Biết nguồn COMPOSE_PROFILES**: shell, `.env`, CI variables; tránh bật công cụ bất ngờ.
11. **Xây cleanup có chủ đích**, nhớ rằng `down` không profile có thể không dọn tool đã bật riêng.
12. **Không xóa named volumes vô cớ** khi tắt profile hay gặp lỗi test.
13. **Kiểm chứng trên đúng Docker Engine/context**, nhất là khi host port chỉ bind loopback.
14. **Không dùng profile làm lớp bảo mật**; cần quyền Engine, auth, network và quy trình vận hành độc lập.

## 12. Bài tập tự kiểm tra

### Câu 1 — Mặc định có những service nào?

```yaml
services:
  app:
    image: nginx:stable-alpine

  db:
    image: postgres:17-alpine

  ui:
    image: adminer:4
    profiles: ["admin"]

  test:
    image: alpine:3.21
    profiles: ["test"]
```

Chạy `docker compose up -d` không bật profile nào. Service nào được chọn?

**Đáp án:** `app` và `db`. `ui` và `test` bị bỏ qua khi profile tương ứng không active, trừ khi được gọi đích danh.

### Câu 2 — Một service có hai profile

```yaml
services:
  inspector:
    image: alpine:3.21
    profiles: ["admin", "debug"]
```

Nếu chỉ bật `debug`, `inspector` có được chọn không?

**Đáp án:** Có. Danh sách profiles có nghĩa **OR**, không phải AND; một profile khớp là đủ.

### Câu 3 — Gọi đích danh test có cần bật profile không?

`smoke_test` thuộc profile `test`. Lệnh nào phù hợp để chạy một lần và dọn container khi xong?

**Đáp án:** `docker compose run --rm smoke_test`. Target service được chọn dù không có `--profile test`, đồng thời Compose xử lý các dependency hợp lệ theo khai báo.

### Câu 4 — Gọi một debug service có bật tất cả debug service?

Có hai service `shell_tool` và `trace_tool`, cùng profile `debug`. Chạy `docker compose run --rm shell_tool sh`. `trace_tool` có tự chạy không?

**Đáp án:** Không. Gọi đích danh chỉ chọn target và dependency cần thiết; muốn cả nhóm thì bật `--profile debug` cho lệnh `up`.

### Câu 5 — Dependency qua profile khác

`debug_tool` thuộc `debug` nhưng `depends_on` service `test_data` chỉ thuộc `test`. Chỉ bật `debug` có bảo đảm chạy được không?

**Đáp án:** Không. Service dependency có thể bị loại khỏi model, khiến cấu hình không hợp lệ. Cần profile chung, bật cả hai có chủ đích hoặc điều chỉnh dependency.

### Câu 6 — Profile có ngăn quyền truy cập Adminer?

Adminer thuộc profile `admin` và không chạy mặc định. Người đã có quyền điều khiển Docker Engine có thể gọi `docker compose up -d adminer` không?

**Đáp án:** Có thể. Profile là cơ chế **chọn service**, không phải ACL. Bảo vệ Adminer bằng quyền Engine, network, auth và secrets phù hợp.

### Câu 7 — Vì sao run không có host port?

`adminer` có `ports: ["127.0.0.1:18081:8080"]` nhưng bạn gọi `docker compose run --rm adminer` và không thấy UI ở host port 18081. Tại sao?

**Đáp án:** `docker compose run` không publish service ports theo mặc định. Dùng `docker compose up -d adminer` cho công cụ web chạy lâu dài, hoặc `--service-ports` khi có yêu cầu đặc biệt và host port còn trống.

### Câu 8 — Sự khác nhau của project name và profile

Hai lệnh:

```bash
docker compose -p demo-a --profile admin up -d
docker compose -p demo-b --profile admin up -d
```

Có bảo đảm hai project không xung đột cổng host không?

**Đáp án:** Không. `-p` tách định danh project và volume/network theo quy tắc thông thường; cả hai vẫn dùng cùng không gian host port trên một Engine. Nếu cùng publish 18081, có thể xung đột.

### Câu 9 — Down có tự xóa volume không?

Bạn đã chạy `--profile admin up -d` với PostgreSQL dùng `db_data`. Có nên chạy `docker compose down -v` chỉ để tắt Adminer không?

**Đáp án:** Không. Dùng `docker compose --profile admin stop adminer` để dừng riêng GUI. `down -v` có thể xóa dữ liệu PostgreSQL, không liên quan nhu cầu tắt công cụ.

### Câu 10 — Phát hiện profile bật ngoài ý muốn

CI báo `debug` được tạo dù pipeline chỉ gọi `docker compose up -d`. Bạn nên kiểm tra gì?

**Đáp án:** Kiểm tra `COMPOSE_PROFILES` trong shell/`.env`/runner và output `docker compose config --services`; xóa biến hoặc xác định lại tập profile đúng trước khi deploy.

---

## Tài liệu tham khảo

- [Docker Docs — Using profiles with Compose](https://docs.docker.com/compose/how-tos/profiles/)
- [Docker Docs — Compose Specification: profiles](https://docs.docker.com/reference/compose-file/profiles/)
- [Docker Docs — Compose services: profiles](https://docs.docker.com/reference/compose-file/services/#profiles)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — COMPOSE_PROFILES](https://docs.docker.com/compose/how-tos/environment-variables/envvars/)
- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — Startup order with depends_on and healthchecks](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/)

**Ghi nhớ:** dùng **`profiles`** để lựa chọn các service **quản trị, kiểm thử, chẩn đoán** mà không làm chúng chạy mỗi khi `docker compose up`. Giữ service lõi không có profile; bật nhóm bằng `--profile`/`COMPOSE_PROFILES`, hoặc gọi đích danh một tool với `run --rm`/`up`. Profile không tự sửa dependency qua các nhóm không tương thích, không publish port cho `run`, không cấp secrets và **không phải ranh giới bảo mật**. Hãy kiểm tra model thực tế, dùng Docker network và healthcheck đúng mục đích, dọn tool theo đúng profile và bảo vệ named volumes.
