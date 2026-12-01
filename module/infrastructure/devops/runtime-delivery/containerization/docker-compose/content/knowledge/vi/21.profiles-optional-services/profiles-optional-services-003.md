# Kích hoạt profile qua CLI hoặc COMPOSE_PROFILES

Trong chương **Profiles và dịch vụ tùy chọn** thuộc module **DEVOPS_DOCKER_COMPOSE**, một stack phát triển thường có thành phần **luôn cần** như web, API, database, cache, nhưng cũng có thành phần **chỉ dùng khi cần** như công cụ chẩn đoán, trang quản trị, mock server, smoke test hoặc bộ thu thập log. Nếu khởi động toàn bộ service mỗi lần, môi trường trở nên nặng, tăng thời gian khởi động, dễ va chạm cổng và mở rộng phạm vi truy cập không cần thiết.

Docker Compose cho phép gắn **`profiles` cho từng service**. Khi không kích hoạt profile tương ứng, service tùy chọn không nằm trong tập service mặc định được khởi chạy. Bạn có thể bật chúng bằng **`docker compose --profile <tên> up -d`** hoặc biến **`COMPOSE_PROFILES`**, không phải duy trì nhiều bản sao cấu hình gần giống nhau chỉ để thêm/bớt một service.

Bài này hướng dẫn từ cách gắn profile, kích hoạt qua CLI hoặc biến môi trường, tới cách kiểm tra thực tế trên stack gồm Nginx, Redis, container debug và smoke test. Các ví dụ có network, named volume, environment và healthcheck để bạn thấy **profile chỉ quyết định lựa chọn service**, không thay thế DNS, readiness, secrets hoặc quản lý dữ liệu bền vững.

## 1. Profile giải quyết bài toán gì?

Một project Compose có thể chứa hai loại service:

- **Service mặc định**: không khai báo `profiles`. Chúng được chọn khi chạy những lệnh như `docker compose up -d` mà không bật profile.
- **Service tùy chọn**: khai báo `profiles: ["debug"]` hoặc `profiles: ["test"]`. Compose chỉ chọn chúng trong điều kiện kích hoạt profile thích hợp hoặc khi **chỉ đích danh service** theo quy tắc Compose hỗ trợ.

Ví dụ tối giản:

```yaml
services:
  web:
    image: nginx:stable-alpine

  toolbox:
    image: alpine:3.20
    profiles:
      - debug
    command: ["sh", "-c", "sleep 3600"]
```

Khi chạy bình thường:

```bash
docker compose up -d
```

Compose chọn `web`; `toolbox` không tự chạy. Khi cần công cụ debug:

```bash
docker compose --profile debug up -d
```

Compose chọn `web` **và** `toolbox`. Bạn không phải sửa YAML chỉ để bật một service dùng tạm.

### Hình dung tập service được chọn

```mermaid
flowchart TB
    C["compose.yaml"]
    C --> W["web: không có profiles"]
    C --> R["cache: không có profiles"]
    C --> D["debug: profiles [debug]"]
    C --> T["smoke: profiles [test]"]
    A["Không bật profile"] --> W
    A --> R
    B["--profile debug hoặc COMPOSE_PROFILES=debug"] --> W
    B --> R
    B --> D
    E["--profile test hoặc COMPOSE_PROFILES=test"] --> W
    E --> R
    E --> T
```

**Profile không tạo một project mới.** Nếu cùng dùng `name: profile-lab`, container của service core và service tùy chọn vẫn thuộc cùng một Compose project và có thể chia sẻ network, volume theo cấu hình. Muốn tách hai môi trường độc lập, cần xem xét **project name** (`-p`), đường dẫn dữ liệu, cổng host và network — không chỉ dùng profile khác nhau.

## 2. Khai báo profiles đúng vị trí

`profiles` là thuộc tính **của service**:

```yaml
services:
  web:
    image: nginx:stable-alpine

  debug:
    image: alpine:3.20
    profiles: ["debug"]
    command: ["sh", "-c", "sleep 3600"]

  smoke:
    image: alpine:3.20
    profiles:
      - test
    command: ["sh", "-c", "sleep 3600"]
```

Một service có thể thuộc **nhiều profile**:

```yaml
services:
  viewer:
    image: alpine:3.20
    profiles: ["debug", "test"]
    command: ["sh", "-c", "sleep 3600"]
```

Trong trường hợp này, kích hoạt **một trong hai profile** là đủ để chọn `viewer`. Danh sách `profiles` trên cùng một service có nghĩa **OR**, không phải yêu cầu bật **đồng thời** tất cả profile.

| Service | `profiles` | Không bật profile | Bật `debug` | Bật `test` |
|---|---|---|---|---|
| `web` | Không khai báo | Chọn | Chọn | Chọn |
| `cache` | Không khai báo | Chọn | Chọn | Chọn |
| `debug` | `["debug"]` | Không chọn | Chọn | Không chọn |
| `smoke` | `["test"]` | Không chọn | Không chọn | Chọn |
| `viewer` | `["debug","test"]` | Không chọn | Chọn | Chọn |

Các tên profile nên dùng ký tự chữ, số, dấu gạch ngang, gạch dưới hoặc dấu chấm theo quy tắc tên được Compose hỗ trợ; ví dụ `debug`, `test`, `dev-tools`. Dùng tên rõ nghĩa và thống nhất giữa máy phát triển, tài liệu chạy và CI. Không đặt cấu hình `profiles` ở cấp `volumes:` hoặc `networks:` với ý định bật/tắt các tài nguyên đó như service.

**Không khai báo `profiles` không có nghĩa service không thể dừng**; nó chỉ có nghĩa service luôn được đưa vào mô hình mặc định của Compose khi chọn các service mặc định.

## 3. Kích hoạt bằng tùy chọn CLI --profile

Đối với Docker Compose V2, dùng tùy chọn **`--profile` ở mức lệnh Compose**, trước tên subcommand như `up`, `config`, `ps`:

```bash
# Không có profile: chỉ chọn service mặc định.
docker compose up -d

# Kích hoạt debug cùng các service mặc định.
docker compose --profile debug up -d

# Kích hoạt test cùng các service mặc định.
docker compose --profile test up -d

# Bật đồng thời hai profile, lặp cờ --profile.
docker compose --profile debug --profile test up -d
```

Nếu CLI hỗ trợ cú pháp đặc biệt bật tất cả profile, có thể dùng:

```bash
docker compose --profile '*' up -d
```

Dấu nháy quanh `*` giúp shell không biến nó thành danh sách tên file tại thư mục hiện tại. Tuy nhiên, **chỉ dùng cách bật tất cả trong môi trường kiểm thử có chủ đích**: profile có thể chứa công cụ debug, job dùng một lần hoặc service không phù hợp chạy đồng thời.

### Xem những profile được khai báo

```bash
docker compose version
docker compose --help
docker compose config --profiles
```

`docker compose config --profiles` cho biết **các tên profile được khai báo** trong cấu hình Compose, không phải chứng cứ rằng container thuộc tất cả profile đang chạy. Để xác nhận service thực tế được start, dùng `docker compose ps --all` và quan sát log.

Một số lệnh hỗ trợ bộ cờ khác nhau tùy phiên bản CLI; trước khi tự động hóa, kiểm tra `docker compose --help` và trợ giúp của subcommand trên chính runner. Trong ví dụ này, dùng Compose V2 và cú pháp phổ biến `docker compose --profile ...`.

### Khi dùng nhiều file -f

Nếu project ghép tệp cơ sở và override:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml --profile debug up -d
```

Hai việc này **khác nhau**: `-f` quyết định file cấu hình được ghép, còn `--profile debug` quyết định service theo profile nào được chọn từ **mô hình cấu hình hiệu lực**. Giữ cùng bộ tham số `-f` và `--profile` cho lúc kiểm tra, khởi chạy và thu thập log.

## 4. Kích hoạt bằng biến môi trường COMPOSE_PROFILES

`COMPOSE_PROFILES` là biến môi trường được Docker Compose CLI dùng để chọn profile. Nó có thể thay vai trò nhập `--profile` lặp lại trên mỗi lệnh trong một session hoặc pipeline.

### 4.1. Linux/macOS: biến môi trường shell

Với shell POSIX như Bash:

```bash
# Một profile.
export COMPOSE_PROFILES=debug
docker compose up -d

# Hai profile, cách nhau bằng dấu phẩy.
export COMPOSE_PROFILES=debug,test
docker compose up -d

# Bỏ cấu hình profile từ shell khi hoàn tất.
unset COMPOSE_PROFILES
```

Trong cú pháp trên, `debug,test` là **hai tên profile**, không phải một profile có tên chứa dấu phẩy. Có thể truyền trực tiếp cho **một lệnh** mà không duy trì trong cả session:

```bash
COMPOSE_PROFILES=debug docker compose up -d
```

Nếu CLI chạy trong một shell khác hoặc một CI job khác, biến này có thể **không tự được kế thừa**. Hãy kiểm tra môi trường thật của process chạy Compose thay vì suy ra từ terminal khác.

### 4.2. PowerShell trên Windows

```powershell
$env:COMPOSE_PROFILES = "debug"
docker compose up -d

$env:COMPOSE_PROFILES = "debug,test"
docker compose up -d

Remove-Item Env:COMPOSE_PROFILES
```

PowerShell không dùng cú pháp `export COMPOSE_PROFILES=...` giống Bash. Ngược lại, không copy cú pháp `$env:COMPOSE_PROFILES = ...` sang Bash mà mong nó hoạt động.

### 4.3. Đặt trong .env

Bạn cũng có thể để biến cấu hình CLI trong file `.env` cạnh project Compose:

```dotenv
COMPOSE_PROFILES=debug
WEB_PORT=8091
```

Sau đó:

```bash
docker compose up -d
```

Khi Compose nạp đúng file `.env` và không có nguồn ưu tiên cao hơn ghi đè, `debug` được kích hoạt mà không cần gõ `--profile`. Đây là tiện lợi cho **môi trường phát triển cá nhân**, nhưng có thể gây bất ngờ nếu đồng đội tưởng `up -d` luôn chỉ khởi chạy service mặc định.

Để mọi người dễ hiểu và CI tái tạo được, nên quyết định rõ profile nào là mặc định trong tài liệu/scripts. Tránh commit một file `.env` chứa lựa chọn profile dành riêng cho máy cá nhân nếu team không muốn bật công cụ debug mặc định; với ứng dụng thật, `.env` chứa credential cũng không nên xem là secret store an toàn.

### 4.4. Phân biệt COMPOSE_PROFILES với env_file của service

| Cơ chế | Ai đọc? | Tác dụng |
|---|---|---|
| `docker compose --profile debug up -d` | Docker Compose CLI | Kích hoạt profile `debug` cho lệnh gọi đó. |
| `COMPOSE_PROFILES=debug` trong môi trường chạy CLI | Docker Compose CLI | Chọn profile cho các lệnh Compose sử dụng môi trường đó. |
| `COMPOSE_PROFILES=debug` trong file `.env` được CLI nạp | Docker Compose CLI | Có thể thiết lập lựa chọn profile cho lần gọi Compose. |
| `env_file: ./app.env` dưới một service | Compose nạp biến **cho container service** | **Không** phải cách mặc định để đặt `COMPOSE_PROFILES` cho tiến trình Compose CLI. |
| `environment:` dưới một service | Docker cấp environment cho **container** | Không bật profile của chính service hay service khác từ bên trong container. |
| `--env-file ./ci.env` ở CLI | Docker Compose CLI | Chỉ rõ file biến đầu vào của CLI; cần xem giá trị `COMPOSE_PROFILES` và nguồn biến khác theo môi trường. |

Ví dụ **không có tác dụng kích hoạt profile theo ý tưởng sai**:

```yaml
services:
  web:
    image: nginx:stable-alpine
    environment:
      COMPOSE_PROFILES: debug
```

Ở đây biến chỉ được cấp **cho container web** khi nó chạy, quá muộn để tác động tới việc Compose chọn service trong mô hình. Nếu muốn bật profile, hãy khai báo biến **ở môi trường chạy CLI**, dùng file `.env` được Compose nạp hoặc chỉ rõ `--profile`.

### 4.5. Nguồn biến, thứ tự ưu tiên và sự bất ngờ

Nếu bạn đặt `COMPOSE_PROFILES=debug` ở shell nhưng `.env` có `COMPOSE_PROFILES=test`, giá trị shell có thể được ưu tiên cho lần chạy tương ứng. Nếu truyền thêm tùy chọn `--profile`, cách Compose kết hợp cờ/biến phải được xác nhận bằng **cấu hình và lệnh đang chạy thực tế**, không phỏng đoán dựa vào một nguồn duy nhất.

Biện pháp ít nhầm nhất trong CI là dùng **một quy ước duy nhất** (ví dụ luôn truyền profile bằng cờ trong script hoặc luôn cấu hình biến rõ ràng theo job), kiểm tra `COMPOSE_PROFILES` có tồn tại trong môi trường runner và ghi lại tên project/service đã start.

## 5. Lab chạy được: web + Redis + debug + smoke test

Chúng ta sẽ dùng một file `compose.yaml` để chạy hai chế độ **mặc định** và **tùy chọn** mà không cần sao chép cấu hình.

- **`web`**: Nginx có healthcheck HTTP và một cổng host chỉ bind loopback để quan sát.
- **`cache`**: Redis có healthcheck `PING` và named volume `cache_data` để giữ dữ liệu.
- **`debug`**: Alpine có `profiles: ["debug"]`, chạy nền để người học dùng `nslookup`/`wget` kiểm tra network.
- **`smoke`**: Alpine có `profiles: ["test"]`, thực hiện một phép thử HTTP đơn giản rồi giữ container chạy để tiện xem log.
- **`app_net`**: Docker network chung cho cả bốn service khi chúng được chọn.

### 5.1. Chuẩn bị file compose.yaml

Tạo một thư mục riêng `profile-lab` và file `compose.yaml`:

```yaml
name: profile-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8091}:80"
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

  debug:
    image: alpine:3.20
    profiles: ["debug"]
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    environment:
      WEB_URL: http://web:80
      CACHE_HOST: cache
    depends_on:
      web:
        condition: service_healthy
      cache:
        condition: service_healthy
    networks:
      - app_net

  smoke:
    image: alpine:3.20
    profiles: ["test"]
    environment:
      TEST_URL: http://web:80
    depends_on:
      web:
        condition: service_healthy
    command:
      - /bin/sh
      - -c
      - |
        if wget -q -O /dev/null "$${TEST_URL}"; then
          echo "SMOKE_PASS: web responded"
        else
          echo "SMOKE_FAIL: web unreachable" >&2
          exit 1
        fi
        while true; do sleep 3600; done
    networks:
      - app_net

volumes:
  cache_data:

networks:
  app_net:
```

Cấu hình được thiết kế để **lệnh `docker compose up -d` không bật profile** vẫn hợp lệ: `web` và `cache` hoạt động độc lập, **không phụ thuộc** vào `debug` hay `smoke`.

Giải thích các thành phần trọng tâm:

| Đoạn cấu hình | Ý nghĩa |
|---|---|
| Không có `profiles` ở `web`, `cache` | Hai service là phần core, được chọn mặc định. |
| `profiles: ["debug"]` ở `debug` | Chỉ chọn theo profile debug hoặc khi service được gọi đích danh. |
| `profiles: ["test"]` ở `smoke` | Chỉ chọn theo profile test hoặc khi service được gọi đích danh. |
| `depends_on: condition: service_healthy` | Khi service tùy chọn được chọn, Compose chờ dependency core healthy lúc khởi động. |
| `TEST_URL: http://web:80` | Smoke test dùng **tên service + cổng container** trên network; không dùng cổng host 8091. |
| `"$${TEST_URL}"` trong `command` | `$$` ngăn Compose nội suy sớm; `/bin/sh -c` trong container mới đọc `TEST_URL`. |
| `127.0.0.1:8091:80` | Cổng host phục vụ kiểm tra từ máy host; không bắt buộc cho giao tiếp container-to-container. |
| `cache_data:/data` | Named volume giữ dữ liệu Redis, không tách riêng theo profile khi ở cùng project. |

**Lưu ý bảo mật:** Redis trong lab không đặt mật khẩu và **không publish ra host**; chỉ dùng trong môi trường thực hành cô lập. Khi đưa debug tool vào cùng network, tool có thể kết nối tới các service khác trên mạng đó. Vì vậy, không mặc định profile `debug` là một ranh giới bảo mật; không mount Docker socket hoặc secrets vào debug tool nếu không cần thiết.

### 5.2. Kiểm tra profile được khai báo

Đảm bảo terminal **không còn `COMPOSE_PROFILES` từ bài thử khác**. Trên Bash dùng `unset COMPOSE_PROFILES`; trên PowerShell dùng `Remove-Item Env:COMPOSE_PROFILES` nếu biến đã tồn tại. Không tạo file `.env` có `COMPOSE_PROFILES` trong lần thử mặc định.

Chạy:

```bash
docker compose version
docker compose config --quiet
docker compose config --profiles
docker compose config --services
```

`config --profiles` thường liệt kê các tên profile `debug` và `test`. `config --services` cung cấp danh sách tên service theo cách Compose hiển thị mô hình hiệu lực; để kết luận service nào **đang chạy thật**, cần kiểm tra `ps --all` sau khi khởi động.

### 5.3. Chạy cấu hình mặc định — không profile

```bash
docker compose up -d
docker compose ps --all
```

Các service **core** `web` và `cache` được khởi chạy. Hai service `debug` và `smoke` chưa được bật theo profile nên không được khởi chạy **trong lần tạo stack mới**.

Thử HTTP trên **máy đang chạy Docker host**:

```bash
curl -I http://127.0.0.1:8091
```

Có thể kiểm tra Redis bằng công cụ bên trong container Redis:

```bash
docker compose exec cache redis-cli PING
```

Khi Redis đã sẵn sàng, lệnh trả `PONG`. Nếu Docker Engine ở máy từ xa, `127.0.0.1` của terminal gọi CLI không nhất thiết là host chứa container; cần xác định Docker context và nơi cổng được publish.

### 5.4. Bật profile debug từ CLI

```bash
docker compose --profile debug up -d
docker compose --profile debug ps --all
docker compose --profile debug exec debug nslookup web
docker compose --profile debug exec debug nslookup cache
docker compose --profile debug exec debug wget -qO- http://web:80
```

Kết quả mong đợi:

- `web` và `cache` vẫn được chọn; nếu đã chạy với cùng project, Compose có thể tái sử dụng các container đang có.
- `debug` được khởi chạy sau khi hai dependency thỏa `service_healthy`.
- `smoke` **không** tự bật, vì profile `test` chưa được kích hoạt.
- `nslookup` từ `debug` phân giải tên `web`/`cache` theo DNS của network `app_net`; `wget` đọc được trang Nginx qua `web:80`.

Chạy `docker compose --profile debug exec debug printenv WEB_URL` hoặc `CACHE_HOST` để kiểm tra biến đã cấp. Không phải thêm cổng host cho Redis chỉ để debug container cùng network có thể thấy nó.

### 5.5. Bật profile test qua COMPOSE_PROFILES

Để tránh làm nhiễu bởi profile `debug` trước đó, có thể tháo lab bằng `docker compose --profile debug down` (theo phạm vi project đang thử) rồi khởi chạy lại. Thao tác `down` giữ named volume `cache_data` theo mặc định.

Trên Bash:

```bash
export COMPOSE_PROFILES=test
docker compose up -d
docker compose ps --all
docker compose logs --tail=50 smoke
unset COMPOSE_PROFILES
```

Trên PowerShell, đặt `$env:COMPOSE_PROFILES = "test"` trước khi chạy các lệnh Compose, và xóa biến khi kết thúc thử nghiệm.

Đối với một project mới sau `down`:

- `web`, `cache` và `smoke` được chọn.
- `debug` không được chọn.
- `smoke` chờ Nginx đạt healthcheck healthy, thực hiện một yêu cầu HTTP rồi ghi log `SMOKE_PASS: web responded` nếu thành công.
- `smoke` tiếp tục ngủ để người học đọc log. Đây **không phải mẫu tối ưu cho một CI job kết thúc ngay**; với test job thực tế cần mã thoát phản ánh kết quả và cleanup có kiểm soát.

Có thể đọc log mà không cần bật lại profile bằng cờ nếu `COMPOSE_PROFILES=test` vẫn tồn tại trong môi trường của lệnh. Nếu biến đã bị xóa, dùng tường minh:

```bash
docker compose --profile test logs --tail=50 smoke
docker compose --profile test ps --all
```

### 5.6. Bật hai profile cùng lúc

```bash
docker compose --profile debug --profile test up -d
docker compose --profile debug --profile test ps --all
```

Bốn service `web`, `cache`, `debug` và `smoke` đều có thể được chọn. Cách tương đương khi chủ động dùng biến shell:

```bash
export COMPOSE_PROFILES=debug,test
docker compose up -d
docker compose ps --all
unset COMPOSE_PROFILES
```

Nếu đang thử trên một project đã chạy từ bước trước, **đừng hiểu sự vắng mặt của profile trong lần gọi mới là yêu cầu Docker tự xóa ngay container profile cũ**. Hãy kiểm tra `docker compose ps --all`, quản lý vòng đời service rõ ràng và thực hiện `down` với tập profile phù hợp khi dọn lab.

## 6. Gọi đích danh một service có profile

Có một hành vi dễ gây bất ngờ: **khi chỉ đích danh một service đã khai báo profile**, Compose cho phép chạy service đó ngay cả khi profile chưa được bật tường minh.

Ví dụ sau khi lab đã sạch và biến `COMPOSE_PROFILES` không đặt:

```bash
docker compose up -d debug
```

Compose có thể tự kích hoạt phần cần thiết cho service **được chỉ đích danh** và khởi động các dependency qua `depends_on`. Bạn không nhất thiết phải thêm `--profile debug` trong tình huống này.

Tương tự, một tác vụ tương tác hoặc chạy một lần có thể được gọi:

```bash
docker compose run --rm debug nslookup web
```

Lệnh `run` có thể khởi động dependency cần thiết theo quy tắc của lệnh và tạo container tạm cho service `debug`. `--rm` dọn container chạy một lần khi lệnh kết thúc; **không** tự xóa các service dependency đang chạy. Nếu cần dùng terminal tương tác, `docker compose run --rm debug sh` là một ví dụ khác.

### Gọi đích danh không có nghĩa bật cả nhóm profile

Giả sử bạn bổ sung một service thứ hai:

```yaml
services:
  metrics:
    image: alpine:3.20
    profiles: ["debug"]
    command: ["sh", "-c", "sleep 3600"]
```

Khi chạy `docker compose up -d debug`, Compose **không nhất thiết khởi động `metrics`** chỉ vì nó cũng cùng profile debug; nó tập trung vào service được chọn rõ tên và dependency của service đó.

Nếu mục tiêu là **chạy mọi service thuộc nhóm debug**, hãy dùng:

```bash
docker compose --profile debug up -d
```

Đây là khác biệt giữa **chỉ đích danh một service** và **kích hoạt profile để chọn cả nhóm**.

## 7. Profiles và depends_on: tránh phụ thuộc ngược vào service tùy chọn

**Nguyên tắc quan trọng:** service core nên hoạt động được khi **không có profile**. Nếu core service `api` lại yêu cầu một service `debug` chỉ tồn tại khi profile debug bật, việc chạy mặc định có thể tạo **mô hình phụ thuộc không hợp lệ**.

### Thiết kế đúng: service tùy chọn phụ thuộc core

```yaml
services:
  web:
    image: nginx:stable-alpine

  debug:
    image: alpine:3.20
    profiles: ["debug"]
    depends_on:
      - web
    command: ["sh", "-c", "sleep 3600"]
```

Không bật profile, chỉ `web` chạy. Khi bật debug, `debug` được chọn và `web` là dependency có sẵn.

### Thiết kế dễ lỗi: core phụ thuộc service bị loại bởi profile

```yaml
services:
  web:
    image: nginx:stable-alpine
    depends_on:
      - debug

  debug:
    image: alpine:3.20
    profiles: ["debug"]
    command: ["sh", "-c", "sleep 3600"]
```

Khi không bật profile debug, `web` là service được chọn nhưng `debug` không nằm trong mô hình hoạt động. Compose có thể báo lỗi về dependency không khả dụng/không hợp lệ, thay vì tự chạy service `debug` như thể nó không còn tùy chọn. **Không thiết kế một dependency bắt buộc rồi đặt nó sau profile tùy chọn mà không xử lý điều kiện áp dụng.**

Nếu một service thật sự là dependency bắt buộc, hãy bỏ profile hoặc đưa các service liên quan vào cùng một chế độ được thiết kế có chủ đích. Ở các Compose CLI hỗ trợ dạng dài có `required: false`, bạn có thể mô tả một dependency **không bắt buộc**; nhưng chỉ dùng khi ứng dụng có thể hoạt động an toàn nếu dependency vắng mặt và đã kiểm chứng phiên bản CLI.

### Khi các service có profile khác nhau

Nếu `debug` thuộc profile `debug` nhưng phụ thuộc `reporter` chỉ thuộc profile `report`, việc bật riêng `debug` có thể chưa tạo một mô hình hợp lệ. Cần xem **tập profile active**, quan hệ `depends_on` và cơ chế gọi đích danh service. Không coi `profiles` là công cụ tự động bật toàn bộ cây phụ thuộc tùy ý bất chấp phạm vi profile.

Bảng suy luận:

| Tình huống | Điều cần xác nhận |
|---|---|
| Core → core | Thường hợp lệ khi cả hai được chọn mặc định. |
| Optional debug → core | Thường phù hợp; debug chỉ chạy khi cần, core luôn có mặt. |
| Core → optional debug | Nguy cơ lỗi model nếu debug bị loại mà core vẫn cần nó. |
| Optional A → optional B khác profile | Cần điều kiện/profile phù hợp; đừng trông đợi tự suy ra mọi profile. |
| Target trực tiếp một service optional | Service được chọn riêng và dependencies cần thiết theo khả năng/mô hình Compose; không tự bật toàn bộ sibling cùng profile. |

**`depends_on` và `profiles` giải quyết hai câu hỏi khác nhau:** chọn service **có tham gia** hay không, và nếu có thì service nào phải được khởi động **trước**. Cả hai đều không bảo đảm kết nối mạng thành công hoặc nghiệp vụ sẵn sàng sau startup.

## 8. Profiles không thay thế network, healthcheck, volume và secrets

### Network và DNS

Khi `debug` được bật, nó dùng network `app_net` như `web` và `cache` trong lab. Nó có thể phân giải `web` và `cache` theo tên service. **Profile không tạo network riêng**; nếu muốn hạn chế một tool chỉ nhìn thấy một số service, cần phân tách `networks` rõ ràng.

Nếu container debug được cho vào network có database nội bộ, bản thân nó đã có một đường kết nối tới database. Vì vậy phải áp dụng nguyên tắc **least privilege**, giới hạn công cụ và không đưa credential vào debug container nếu không cần.

### Cổng host

Trong lab, `web` publish `127.0.0.1:8091:80`. Dù bật `debug` hay `test`, port host vẫn do `web` publish vì nó là core service. Một service tùy chọn nếu cũng publish cùng cổng host có thể gây xung đột, nhất là khi bật **cùng lúc nhiều profile** hoặc chạy hai project song song trên một Engine.

Không publish cổng Redis chỉ vì một service debug cần kết nối: hai container cùng network sử dụng `cache:6379` hoặc công cụ Redis thích hợp.

### Healthcheck và readiness

`profiles` chỉ lọc service; nó **không** biến `running` thành `healthy`. Trong lab, `debug` có `depends_on: service_healthy` để chờ `web` và `cache` đạt healthcheck lúc start. Khi dependency mất kết nối sau đó, tool hoặc ứng dụng vẫn cần kiểm tra lại, timeout và retry.

`smoke` dùng phép thử HTTP ở `command`, nhưng **không có healthcheck riêng**. Nếu chỉ thấy `smoke` running thì chưa chắc bài test đã hoàn tất; phải đọc log `SMOKE_PASS` hoặc viết job có exit code để CI xác nhận kết quả. Nếu dùng `docker compose up --wait` ở CLI hỗ trợ, cần nhớ service **không có healthcheck** thường được đánh giá qua trạng thái running chứ không tự được kiểm thử nghiệp vụ.

### Volume và dữ liệu

`cache_data` là named volume của **project**, không phải volume riêng cho từng profile. Bật `debug` rồi `test` trong cùng project không tạo hai Redis database độc lập. Nếu cần môi trường test tách hẳn dev, dùng project name khác và thiết kế volumes/data tương ứng.

Ví dụ ghi dữ liệu:

```bash
docker compose exec cache redis-cli SET lesson:profiles retained
docker compose exec cache redis-cli GET lesson:profiles
```

Khi `docker compose down` (không `--volumes`) rồi khởi chạy lại cùng project, Redis AOF trên named volume thường giữ dữ liệu. **Không dùng `down --volumes` chỉ để tắt profile debug** vì có thể xóa dữ liệu cache/database của project.

### Secrets và biến môi trường

`COMPOSE_PROFILES` là cấu hình **của Compose CLI**, không phải secret. Nó không thay thế `environment` hoặc `env_file` bên trong service. Để công cụ tùy chọn kết nối API có xác thực, vẫn cần cơ chế cấp credential/secrets với phạm vi tối thiểu.

**Không in secret bằng `printenv` hoặc `docker compose config` công khai**. Bật một profile có tool chẩn đoán cũng không nên mặc định mount Docker socket hoặc toàn bộ thư mục chứa file cấu hình nhạy cảm cho tool.

## 9. Quản lý vòng đời khi bật/tắt profile nhiều lần

Một tình huống thực tế là:

1. `docker compose up -d` bật core.
2. `docker compose --profile debug up -d` thêm debug.
3. Lần tiếp theo chỉ chạy `docker compose up -d` mà không bật debug.

**Không nên coi bước 3 là lệnh “tắt mọi container thuộc debug”**. Compose có các quy tắc chọn service, xác định container trong project và phát hiện orphan tùy model/lệnh; điều quan trọng là **kiểm tra container đang tồn tại trước khi kết luận đã dọn profile**.

Một số cách quản lý minh bạch:

```bash
# Xem trạng thái project.
docker compose --profile debug ps --all

# Dừng riêng service debug, giữ các service core chạy.
docker compose --profile debug stop debug

# Nếu chỉ cần dọn một container debug đã dừng:
docker compose --profile debug rm -f debug

# Tháo toàn bộ stack lab, dùng tập profile đã chạy.
docker compose --profile debug --profile test down
```

`docker compose down` dừng/xóa các container và network nằm trong phạm vi project/lệnh, không đồng nghĩa “chỉ tắt service debug”. Nếu còn cần core chạy, **đừng dùng down**; hãy dùng `stop debug` hoặc `rm debug` có chủ đích.

Cẩn trọng với `--remove-orphans`: nó có thể xóa container bị nhận diện là orphan trong phạm vi project, kể cả service profile hoặc cấu hình khác đang được dùng có chủ đích. Không dùng như một thao tác dọn dẹp mặc định nếu chưa xem project và các service đang hoạt động.

### Không quên scope khi đổi Docker context hoặc project name

`docker compose -p lab-a --profile debug up -d` và `docker compose -p lab-b --profile debug up -d` là hai project khác nhau, dù cùng file Compose. Nếu quên `-p` khi `down`, có thể dọn **sai project** hoặc không dọn được project mong muốn. Kiểm tra `docker context show`, `docker compose ps --all` và cùng bộ cờ trước khi thao tác phá hủy tài nguyên.

## 10. Kết hợp profiles với CI và nhiều file Compose

Profiles rất hữu ích khi một pipeline chỉ cần thêm **service kiểm thử** mà môi trường phát triển thông thường không cần. Ví dụ:

```bash
docker compose -p ci-example --profile test config --quiet
docker compose -p ci-example --profile test up -d
docker compose -p ci-example --profile test ps --all
docker compose -p ci-example --profile test logs --tail=50 smoke
```

Sau đó chạy **assertions thực sự** của pipeline. Với lab này, log `SMOKE_PASS` là minh họa cho việc kiểm tra; một CI tốt hơn sẽ có một job hữu hạn **thoát với mã 0 khi pass, mã khác 0 khi fail** và pipeline thu nhận exit code đó. Không đánh đồng `up -d` thành công với test pass.

Cleanup trong pipeline phải chạy **cả khi bước test lỗi** (ví dụ `finally` hoặc `after_script`):

```bash
docker compose -p ci-example --profile test down
```

Lệnh ở cuối một script Bash **không tự đảm bảo** sẽ chạy nếu shell/CI dừng ngay khi gặp lỗi. Cần cấu hình cơ chế teardown thực tế của công cụ CI.

### Profiles không tách các job CI thành các môi trường độc lập

Nếu hai job chạy cùng Docker Engine và chỉ khác `COMPOSE_PROFILES` nhưng không khác project name, chúng có thể dùng chung network/container/volume; điều đó không phù hợp với kiểm thử độc lập.

Thiết kế tốt hơn thường gồm:

- **Project name riêng theo job** bằng `-p`, được truyền nhất quán cho `up`, `logs` và `down`.
- **Profile rõ ràng theo mục tiêu**: `test` cho smoke/integration, `debug` cho chẩn đoán khi cần.
- **Cổng host không trùng** giữa các job hoặc tránh publish khi test có thể chạy trong container cùng network.
- **Secrets/volume có phạm vi phù hợp** cho mỗi job, không dùng credentials production.
- **Timeout, healthcheck và retry** phù hợp để giảm race startup.
- **Thu thập log chẩn đoán khi test fail**, nhưng không làm lộ token/password.

### Ví dụ ghép override và chọn test profile

```bash
docker compose -f compose.yaml -f overlays/ci.yaml \
  -p ci-example --profile test up -d
```

Đây là **mẫu cú pháp** nếu project thật có `overlays/ci.yaml`; file đó không thuộc lab chạy được ở mục 5. `-f` ghép mô hình, `--profile` chọn service, `-p` đặt project name. Đường dẫn tương đối trong cấu hình ghép cần được kiểm tra theo quy tắc của nhiều `-f`, thường lấy file đầu làm base.

## 11. Chẩn đoán profile không chạy hoặc chạy sai service

| Hiện tượng | Khả năng cần kiểm tra | Cách xác minh |
|---|---|---|
| `debug` không chạy khi gọi `up -d` | Chưa bật profile `debug`. | Xem `profiles: ["debug"]`, dùng `--profile debug` hoặc `COMPOSE_PROFILES=debug`. |
| `debug` chạy dù không gõ `--profile` | `COMPOSE_PROFILES` còn trong shell/`.env`; service có thể được target trực tiếp hoặc đang tồn tại từ lần trước. | Kiểm tra môi trường CLI, file `.env`, lịch sử lệnh và `ps --all`. |
| Chỉ một service debug chạy, các service khác cùng profile không chạy | Có thể bạn chỉ đích danh `up debug` hoặc `run debug`. | Dùng `docker compose --profile debug up -d` để chọn cả nhóm. |
| `up` báo dependency không hợp lệ/không tồn tại | Service core phụ thuộc một optional service bị loại bởi profile. | Xem `depends_on`, profile ở cả hai phía và mô hình hiệu lực. |
| `COMPOSE_PROFILES=debug,test` không có tác dụng | Biến đặt trong container `environment` hoặc ở shell khác, không ở tiến trình chạy Compose CLI. | Kiểm tra nơi biến được xuất, đường dẫn `.env` hoặc `--env-file`. |
| Bật profile nhưng `debug` vẫn không kết nối được Redis | Network khác, sai service name, Redis chưa healthy hoặc thiếu quyền. | `nslookup cache`, `ps`, `logs cache`, healthcheck và credential. |
| `smoke` running nhưng log test thất bại | Test là bước runtime; `up -d` không kiểm chứng assertion. | Xem `logs smoke`, exit code/healthcheck thực tế; sửa test hoặc dependency. |
| Bật hai profile gây `bind: address already in use` | Hai service hoặc project cùng publish một cổng host. | Xem `ports` và tập service được chọn; dùng cổng riêng hoặc mạng nội bộ. |
| Profile bị “tắt” nhưng container cũ vẫn thấy | Thay biến profile không đồng nghĩa đã dọn runtime state. | Dùng `ps --all`, dừng/xóa service cụ thể hoặc cleanup project rõ ràng. |
| `docker compose config --profiles` liệt kê tên nhưng `up` không start service tương ứng | `config --profiles` hiển thị profile được khai báo, không phải lệnh kích hoạt. | Kiểm tra `--profile`/`COMPOSE_PROFILES` của chính lệnh `up`. |

Quy trình điều tra nhanh:

```bash
docker compose version
docker compose config --quiet
docker compose config --profiles
docker compose ps --all

docker compose --profile debug up -d
docker compose --profile debug ps --all
docker compose --profile debug logs --tail=100 debug
docker compose --profile debug exec debug nslookup web
docker compose --profile debug exec debug wget -qO- http://web:80
```

Nếu `debug` chưa được tạo/start vì `web` hoặc `cache` chưa healthy, `docker compose exec debug ...` chưa chạy được. Hãy xem log/healthcheck của dependency trước, không vội sửa DNS service name hay hard-code IP.

Nếu môi trường không hỗ trợ tùy chọn hoặc hành vi profile đang dùng, xem `docker compose version`, `docker compose --help` và các tài liệu/kiểm tra của chính phiên bản CLI đang triển khai. Không đồng nhất công cụ `docker-compose` cũ với Compose V2 trong automation.

## 12. Bài thực hành và câu hỏi tự kiểm tra

**Bài 1 — Dự đoán service mặc định.** Trong lab có `web`, `cache`, `debug` và `smoke`, lệnh `docker compose up -d` trên project sạch, không đặt `COMPOSE_PROFILES`, sẽ chọn service nào? Vì sao hai service còn lại không khởi động?

**Bài 2 — CLI và biến môi trường.** So sánh `docker compose --profile debug up -d` với việc đặt `COMPOSE_PROFILES=debug` rồi gọi `docker compose up -d`. Khác nhau ở phạm vi tác dụng của lựa chọn profile ra sao?

**Bài 3 — Nhiều profile.** Muốn bật cả `debug` và `test`, hãy viết một lệnh dùng hai cờ `--profile` và một cách dùng `COMPOSE_PROFILES`. Danh sách `profiles: ["debug","test"]` trong **một service** có đòi cả hai đều active không?

**Bài 4 — Hai loại .env.** Vì sao `COMPOSE_PROFILES=debug` trong `.env` được Compose CLI nạp có thể bật profile, còn `COMPOSE_PROFILES` nằm trong `environment:` của `web` lại không thay đổi tập service được chọn?

**Bài 5 — Kiểm tra debug.** Bật `debug`, sau đó dùng `nslookup web`, `nslookup cache` và `wget http://web:80` từ container debug. Các lệnh đó chứng minh điều gì về network, DNS và readiness? Có cần publish cổng Redis ra host không?

**Bài 6 — Chỉ đích danh service.** Sau khi xóa `COMPOSE_PROFILES`, chạy `docker compose up -d debug`. Vì sao `debug` vẫn có thể start? Nếu thêm service `metrics` cùng profile debug, `metrics` có tự chạy theo lệnh đích danh đó không?

**Bài 7 — Phụ thuộc ngược.** Nếu `web` không profile nhưng `depends_on: [debug]`, còn `debug` chỉ thuộc profile debug, điều gì có thể xảy ra khi chạy mặc định? Thiết kế quan hệ phụ thuộc nào an toàn hơn?

**Bài 8 — Smoke test và mã thoát.** Tại sao `smoke` còn running sau khi in `SMOKE_PASS` không đồng nghĩa CI đã được bảo đảm kết quả kiểm thử? Bạn sẽ thiết kế job hữu hạn và thu nhận exit code như thế nào?

**Bài 9 — Volume và profile.** Ghi dữ liệu vào Redis khi profile debug đang bật, rồi đổi sang test trong cùng project. Dữ liệu `cache_data` có tự nhân bản thành hai bản không? Nếu muốn test độc lập dev, nên thay đổi yếu tố nào?

**Bài 10 — Bảo mật debug.** Một debug container được nối vào network database và mount Docker socket cùng file chứa password. Rủi ro là gì? Vì sao profile debug không tạo ranh giới bảo mật mặc định?

**Bài 11 — Dọn service đúng phạm vi.** Sau khi bật debug, chỉ muốn tắt `debug` mà giữ `web`/`cache`. Vì sao không nên gọi `docker compose down`? Lệnh nào phù hợp hơn và cần kiểm tra gì trước khi `rm`?

**Bài 12 — CI song song.** Hai CI jobs chạy cùng Engine, một job bật test và job kia bật debug, nhưng cùng `name: profile-lab` và cùng cổng host 8091. Hãy nêu nguy cơ và cách dùng `-p`, network/volume/cổng riêng, cleanup nhất quán.

**Bài 13 — Kết hợp nhiều file.** Một project có `compose.yaml` và `overlays/ci.yaml`. Hãy giải thích vai trò của `-f`, `--profile test` và `-p ci-run` trong cùng lệnh, cũng như cách tránh lỗi đường dẫn tương đối và lỗi dọn nhầm project.

### Dọn lab sau thực hành

Nếu đã bật nhiều profile, tại **đúng thư mục chứa `compose.yaml`**, chạy:

```bash
docker compose --profile debug --profile test down
```

Lệnh `down` mặc định dừng/xóa container và network trong phạm vi Compose project nhưng **giữ named volume `cache_data`**. Khi chỉ muốn tắt debug mà giữ core hoạt động, chọn `stop debug` hoặc loại bỏ riêng container debug có chủ đích, **không dùng `down` cho cả stack**.

Không thêm `--volumes` trừ khi bạn thực sự muốn xóa dữ liệu Redis test. Nếu chạy với `-p` khác, phải truyền đúng `-p` lúc cleanup.

## 13. Ghi nhớ

- **`profiles` là nhãn lựa chọn service**: service không có profile chạy mặc định, service có profile chỉ được chọn khi profile active hoặc được gọi đích danh theo quy tắc Compose.
- **Dùng `docker compose --profile debug up -d` hoặc `COMPOSE_PROFILES=debug`** để bật profile. Với nhiều profile, lặp cờ `--profile` hoặc ngăn cách tên bằng dấu phẩy trong `COMPOSE_PROFILES`.
- **`COMPOSE_PROFILES` là cấu hình CLI**, không phải biến đặt trong container qua `environment` hoặc `env_file` của service.
- **Kích hoạt profile khác với nhắm trực tiếp một service**: `up -d debug` không mặc nhiên chọn mọi service khác cũng mang profile debug.
- **Profile không thay thế `depends_on`, network, healthcheck, secrets hoặc volume**. Core service không nên phụ thuộc bắt buộc vào service tùy chọn bị loại khi profile tắt.
- **Dọn theo project và profile thực tế**; bật/tắt biến không tự bảo đảm xóa container cũ. Kiểm tra `ps`, dùng `stop` khi chỉ dừng tool, `down` khi muốn tháo stack và bảo vệ named volume.
