# Khai báo healthcheck bằng lệnh phù hợp với image

## 1. Vì sao container đang chạy vẫn có thể chưa sẵn sàng?

Khi dùng **Docker Compose** dựng stack nhiều container, lệnh `docker compose up -d` có thể báo container đã ở trạng thái **Up**, nhưng:

- API chưa mở cổng vì còn nạp cấu hình, tải model hoặc khởi tạo database connection pool.
- PostgreSQL vẫn đang startup hoặc recovery nên chưa nhận kết nối bình thường.
- Redis process đang chạy nhưng client không thể kết nối tới Redis server.
- Nginx đang chạy nhưng endpoint chính trả mã HTTP lỗi.
- Một healthcheck dùng `curl` thất bại với lỗi `curl: not found` dù server vẫn phục vụ request: **image không chứa chương trình curl**.

Docker Engine biết tiến trình chính của container đang chạy, nhưng chỉ điều đó **không cho biết ứng dụng đang phục vụ được hay không**. `healthcheck` là một lệnh kiểm tra được chạy theo lịch **bên trong container**, trả mã thoát cho Docker để phân loại sức khỏe.

Bài học thuộc chương **Sức khỏe và khởi động lại** trong module **DEVOPS_DOCKER_COMPOSE**. Trọng tâm là **chọn lệnh healthcheck thật sự có trong image, kiểm tra đúng cổng/endpoint và phản ánh trạng thái sẵn sàng**. Sau đó, bạn sẽ dùng healthcheck cho `depends_on`, quan sát kết quả bằng Docker CLI, và phân biệt healthcheck với restart policy. Các ví dụ gắn với stack phát triển/kiểm thử tích hợp có service, network, volume, môi trường, healthcheck, secrets và phụ thuộc.

> **Nguyên tắc:** một healthcheck được viết đúng YAML nhưng gọi **binary không tồn tại trong image**, dùng sai shell hoặc kiểm tra sai URL có thể khiến container bị đánh dấu `unhealthy` dù ứng dụng chạy bình thường. Hãy kiểm tra **lệnh probe từ bên trong đúng image/container** trước khi kết luận ứng dụng lỗi.

## 2. Ba trạng thái health và điều gì tạo ra chúng?

Khi container có healthcheck hiệu lực, Docker theo dõi một trạng thái bổ sung:

| Trạng thái | Ý nghĩa | Có đồng nghĩa container đã dừng? |
|---|---|---|
| `starting` | Chưa có kết luận khỏe; thường là giai đoạn ngay sau khởi động/khởi động lại | Không |
| `healthy` | Probe gần nhất thành công; mã thoát của lệnh healthcheck là `0` | Không |
| `unhealthy` | Probe thất bại liên tiếp đến ngưỡng `retries` sau điều kiện `start_period` | **Không** — tiến trình chính có thể vẫn đang chạy |
| Không có trạng thái health | Không khai báo healthcheck hiệu lực, hoặc healthcheck đã bị disable | Không thể suy ra readiness từ trạng thái health |

Một container bình thường vẫn có trạng thái runtime `running`, `exited` hoặc `restarting`. Health là **trục đánh giá khác**, không thay thế trạng thái tiến trình.

### Exit code của healthcheck

| Mã thoát | Docker diễn giải |
|---|---|
| `0` | Probe thành công: container được xem là healthy |
| `1` | Probe thất bại |
| `2` | Dành riêng theo Dockerfile reference, **không dùng** như mã thoát chủ ý của probe |
| Các mã khác không bằng `0` | Không phải thành công; thông tin lỗi có thể xuất hiện trong health log |

Vì Docker dựa vào **exit code**, một lệnh in chữ `OK` nhưng vẫn trả mã lỗi không được coi là healthy. Ngược lại, một lệnh luôn trả `0` dù API hỏng là **healthcheck giả thành công**.

Ví dụ ý tưởng:

```sh
# Sai: in thông báo nhưng luôn ép thành công
curl -f http://127.0.0.1:8000/ready || true

# Hợp lý hơn nếu image thật sự có curl:
curl -fsS http://127.0.0.1:8000/ready || exit 1
```

Dòng thứ hai cần đi kèm việc lựa chọn endpoint readiness đúng, vì HTTP 200 từ một trang tĩnh chưa chắc ứng dụng đã xử lý nghiệp vụ được.

### Chu trình trạng thái

```mermaid
flowchart TD
    Create["Docker tạo container có healthcheck"]
    Starting["Health: starting"]
    Check{"Chạy lệnh probe<br/>exit code 0?"}
    Healthy["Health: healthy"]
    Count["Tăng số lỗi liên tiếp<br/>ngoài giai đoạn grace"]
    Unhealthy["Health: unhealthy"]
    Create --> Starting --> Check
    Check -->|"Có"| Healthy
    Healthy --> Check
    Check -->|"Không"| Count
    Count -->|"Chưa đủ retries"| Check
    Count -->|"Đủ retries"| Unhealthy
    Unhealthy --> Check
    Check -->|"Probe thành công trở lại"| Healthy
```

Trong `start_period`, Docker không tính các lỗi probe vào số lần thất bại để kết luận unhealthy; **probe vẫn được chạy**, không phải đợi hết thời gian mới kiểm tra. Nếu đã có một lần probe thành công trong giai đoạn này, Docker xem container đã hoàn tất startup và các thất bại sau có thể được tính bình thường.

**Không có bước “unhealthy → tự restart” mặc định** trong sơ đồ. Docker restart policy thông thường phản ứng với việc tiến trình/container **thoát**, không phải chỉ với healthcheck thất bại.

## 3. Khai báo healthcheck trong compose.yaml

### 3.1. Một ví dụ tối thiểu đúng với image Python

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
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s
```

Tại sao lệnh này phù hợp?

1. Image `python:3.12-alpine` chắc chắn có trình thông dịch `python`, vì đó là thành phần cốt lõi của image.
2. `urllib.request` thuộc **thư viện chuẩn Python**, không cần cài `curl`/`wget`.
3. Probe gọi `127.0.0.1:8000` **bên trong container**, nơi Python HTTP server đang lắng nghe.
4. Khi endpoint không truy cập được hoặc trả HTTP lỗi như 404/500, `urlopen` có thể ném exception và Python kết thúc với mã lỗi khác `0`.
5. `timeout=2` của request ngắn hơn `timeout: 3s` của Docker; probe không bị kẹt vô hạn vì chờ mạng.

Mẫu này chỉ kiểm tra một Python HTTP server đơn giản. Với API thật, nên gọi **endpoint readiness riêng** do ứng dụng định nghĩa, không mặc định root `/` thể hiện database/queue/khả năng phục vụ đã sẵn sàng.

### 3.2. Các trường healthcheck

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| `test` | `["CMD", "python", "-c", "..."]` | Lệnh chạy **bên trong container**, quyết định thành công/thất bại qua exit code |
| `interval` | `5s` | Khoảng thời gian giữa các lượt kiểm tra ở giai đoạn thường |
| `timeout` | `3s` | Thời gian tối đa cho một lần thực thi probe; quá hạn bị coi là thất bại |
| `retries` | `3` | Số lần thất bại liên tiếp cần đạt để đánh dấu `unhealthy` |
| `start_period` | `20s` | Khoảng grace cho khởi động; lỗi trong khoảng này thường không tính vào ngưỡng |
| `start_interval` | `2s` | Nhịp kiểm tra trong giai đoạn startup, cần phiên bản Compose/Engine hỗ trợ |
| `disable` | `true` | Tắt healthcheck của service/image khi chủ ý cần làm vậy |

Dockerfile reference nêu các giá trị mặc định điển hình cho healthcheck là `interval=30s`, `timeout=30s`, `retries=3` và `start_period=0s`. Khi cần startup probe có nhịp riêng, `start_interval` mặc định của Engine hiện đại là khoảng `5s`, nhưng hỗ trợ phụ thuộc phiên bản.

**Phiên bản:** `start_interval` được Compose hỗ trợ từ **Docker Compose 2.20.2**; Docker Engine yêu cầu **25.0+** cho tùy chọn tương ứng. Nếu môi trường cũ, không dùng trường này và đặt `start_period`/`interval` phù hợp.

Ví dụ chỉ thêm `start_interval` khi đã xác minh phiên bản:

```yaml
healthcheck:
  test: ["CMD", "redis-cli", "ping"]
  interval: 10s
  timeout: 3s
  retries: 3
  start_period: 30s
  start_interval: 2s
```

`start_period` **không phải** độ trễ cố định trước probe đầu tiên; nó là giai đoạn miễn trừ lỗi. `start_interval` giúp kiểm tra nhanh hơn trong giai đoạn đó.

### 3.3. Không tính deadline bằng công thức máy móc

Một cấu hình `interval: 5s`, `retries: 3` không bảo đảm trạng thái unhealthy xuất hiện chính xác sau 15 giây. Thời điểm thực tế còn phụ thuộc thời gian chạy từng probe, `timeout`, `start_period`, `start_interval`, quá trình khởi động và scheduler.

Nếu đang xác định mức chờ cho CI, nên dùng `docker compose up --wait --wait-timeout N` với ngân sách thời gian thực tế, chứ không giả định “interval × retries” là một deadline tuyệt đối.

## 4. Chọn CMD hay CMD-SHELL theo image

Compose hỗ trợ các dạng `healthcheck.test` sau.

### 4.1. CMD: gọi executable trực tiếp, không cần shell

```yaml
healthcheck:
  test: ["CMD", "redis-cli", "ping"]
```

Docker tìm chương trình `redis-cli` bên trong container và truyền các argument `ping`. Không qua `/bin/sh -c`, nên:

- Không có mở rộng shell như `$VARIABLE`, pipe `|`, `&&`, `||`.
- Không cần image có shell.
- Dễ kiểm soát quoting và exit code.
- **Vẫn phải bảo đảm executable tồn tại trong image**, cùng thư viện/runtime cần thiết.

Với Redis official image, `redis-cli` là công cụ phù hợp; healthcheck đơn giản có thể dựa vào exit code của lệnh này. Khi Redis được cấu hình authentication/TLS, probe phải được thiết kế tương ứng; đừng thêm mật khẩu literal vào command để lộ qua metadata/log.

### 4.2. CMD-SHELL: dùng shell của container

```yaml
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
```

Docker yêu cầu shell trong container thực thi chuỗi lệnh. Với Linux, đây thường là `/bin/sh`; cấu hình shell có thể được ảnh hưởng bởi image/Engine.

Ưu điểm: có thể dùng pipe, toán tử điều kiện, chuyển hướng, biến môi trường runtime.

Nhược điểm:

- Nếu image **không có shell** (ví dụ image distroless), `CMD-SHELL` sẽ thất bại.
- `wget`/`curl`/`grep` **không chắc có sẵn**, ngay cả khi image có shell.
- Nếu ghép nhiều lệnh, phải bảo đảm exit code phản ánh **kết quả kiểm tra thực sự**, tránh để lệnh cuối vô tình luôn trả 0.

**Chuỗi test viết trực tiếp** tương đương dạng `CMD-SHELL`:

```yaml
healthcheck:
  test: "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"
```

Không nên dùng chuỗi này nếu chưa kiểm tra image có `/bin/sh` và `wget`.

### 4.3. Cú pháp NONE và disable

Khi một image đã có HEALTHCHECK trong Dockerfile nhưng bạn **chủ ý không muốn dùng**:

```yaml
services:
  worker:
    image: an-image-with-healthcheck:approved
    healthcheck:
      disable: true
```

Hoặc dùng `test: ["NONE"]` theo Compose Specification. Đây là **mẫu khái niệm**, cần image thật nếu chạy.

Tắt healthcheck không làm ứng dụng “khỏe hơn”, chỉ loại bỏ tín hiệu đánh giá. Tránh dùng `disable: true` như giải pháp lâu dài cho lệnh probe bị sai; hãy điều chỉnh lệnh sao cho phù hợp image và mục tiêu readiness.

### 4.4. HEALTHCHECK trong Dockerfile và healthcheck trong Compose

Image có thể đã mang healthcheck từ Dockerfile:

```dockerfile
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD /usr/local/bin/healthcheck
```

Nếu service Compose không khai báo `healthcheck`, Docker sử dụng cấu hình image khi container được tạo. Khi Compose khai báo healthcheck, nó có thể **ghi đè** kiểm tra mặc định của image.

Kiểm tra metadata image:

```bash
docker image inspect python:3.12-alpine \
  --format '{{json .Config.Healthcheck}}'
```

Sau khi có container:

```bash
docker inspect <container-id> --format '{{json .Config.Healthcheck}}'
```

Lệnh thứ hai dùng placeholder `<container-id>`, thay bằng ID thực. Với một image không khai báo HEALTHCHECK, metadata của image có thể trống; điều đó không ngăn Compose thêm healthcheck cho container.

## 5. Chọn lệnh theo những gì thật sự có trong image

**Không có một “lệnh healthcheck chuẩn” dùng được cho tất cả image.** Hãy dựa vào runtime và binary mà image cung cấp.

### 5.1. Bảng gợi ý theo loại image

| Image/workload | Công cụ thường phù hợp | Ví dụ test | Giới hạn cần biết |
|---|---|---|---|
| Python HTTP API | `python` + `urllib.request` | `CMD python -c ...` gọi `/ready` | URL/timeout và endpoint phải thuộc ứng dụng thật. |
| Node.js HTTP API | `node` + module `http`/`https` built-in | `CMD node -e ...` | Không cần curl; script phải trả exit code đúng và xử lý timeout. |
| Nginx Alpine | `wget` nếu có trong image | `CMD-SHELL wget -q -O /dev/null ...` | Kiểm tra `command -v wget`; không phải mọi image Nginx đều giống nhau. |
| Redis official image | `redis-cli` | `["CMD","redis-cli","ping"]` | PING không chứng minh mọi nghiệp vụ cache, auth và data đều đúng. |
| PostgreSQL official image | `pg_isready` | `CMD-SHELL pg_isready ...` | Kiểm tra server **nhận kết nối**, không xác nhận credentials hay schema. |
| MySQL/MariaDB | `mysqladmin` hoặc chương trình healthcheck phù hợp, nếu có | Probe do image hỗ trợ | Tên binary, option, auth khác nhau giữa image/phiên bản. |
| Image distroless/scratch | Binary ứng dụng hoặc helper đã được build vào image | `["CMD","/app/healthcheck"]` | Thường **không có shell/curl/wget**; probe phải được đóng gói sẵn. |
| Worker không phục vụ HTTP | Kiểm tra nội bộ không có tác dụng phụ | Binary/flag health hoặc trạng thái worker | Không nên bắt buộc giả tạo HTTP endpoint chỉ để có probe. |

Các dòng trên là **mẫu lựa chọn**, không phải bằng chứng mọi tag của từng image đều chứa các lệnh đó. Image slim, Alpine, distroless và image tự build có thể khác nhau đáng kể.

### 5.2. Python: dùng thư viện chuẩn thay vì cài thêm curl

Ví dụ ứng dụng thực sự có `/ready` trên cổng container 8000:

```yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).close()"
  interval: 5s
  timeout: 3s
  retries: 3
```

Ưu điểm: tận dụng interpreter và thư viện chuẩn đã có trong image Python. **Không** cần cài `requests` hay `curl` chỉ để healthcheck.

Chỉ thành công khi endpoint trả HTTP success thực sự. Nếu endpoint trả 404, Python có thể kết thúc khác 0. Đây là tín hiệu hữu ích nếu đường dẫn chính xác, nhưng là **false negative** nếu ứng dụng không định nghĩa `/ready`.

### 5.3. Node.js: dùng runtime tích hợp

Ví dụ service Node.js lắng nghe `127.0.0.1:3000` trong container và có endpoint `/ready` trả 200:

```yaml
healthcheck:
  test:
    - CMD
    - node
    - -e
    - "const http=require('http'); const req=http.get('http://127.0.0.1:3000/ready',r=>{r.resume();process.exit(r.statusCode===200?0:1)}); req.setTimeout(2000,()=>req.destroy(new Error('timeout'))); req.on('error',()=>process.exit(1));"
  interval: 10s
  timeout: 3s
  retries: 3
```

`node` là công cụ được kỳ vọng có mặt trong image Node.js. Script minh họa dùng module built-in `http` và đánh giá đúng mã HTTP 200. Hãy điều chỉnh giao thức HTTPS/port/đường dẫn theo ứng dụng thật.

Đây là mã JavaScript trong chuỗi YAML, không phải câu lệnh dùng `CMD-SHELL`. Nó không đòi `curl` hoặc `/bin/sh`.

### 5.4. Nginx: không mặc định có curl

```yaml
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
  interval: 10s
  timeout: 3s
  retries: 3
```

Mẫu này phù hợp **nếu image Nginx có shell và wget**. Trong một số image Alpine, BusyBox cung cấp `wget`; trong image tối giản hoặc image custom, có thể không có.

Kiểm tra trước bằng lệnh trong container đang chạy:

```bash
docker compose exec web sh -c 'command -v wget'
```

Nếu image không có `sh`, lệnh kiểm tra này cũng không chạy — hãy đọc Dockerfile/base image hoặc dùng health binary phù hợp. Không mặc định cài package trực tiếp vào container đang chạy; mọi chỉnh sửa thủ công có thể mất khi recreate và làm môi trường khó tái tạo.

### 5.5. Redis: redis-cli PING

```yaml
services:
  cache:
    image: redis:7.4-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s
```

Lệnh `redis-cli ping` ở container Redis phù hợp với Redis không cấu hình auth trong lab; output mong đợi khi server sẵn sàng là `PONG`. Docker dựa vào **exit status**, không chỉ nội dung dòng in ra.

Với Redis production dùng AUTH/ACL/TLS, cần thiết kế probe hợp với chính sách bảo mật; đừng dùng `redis-cli -a password-literal` trong Compose hoặc để secret xuất hiện trong process list/log.

### 5.6. PostgreSQL: pg_isready

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2'
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 20s

secrets:
  db_password:
    file: ./secrets/db_password.txt

volumes:
  db_data: {}
```

Đây là **mẫu thiết kế**, cần tự tạo file secret hợp lệ trước khi chạy; đừng commit mật khẩu thật vào Git.

Tại sao có `$$POSTGRES_USER` và `$$POSTGRES_DB`? Compose nội suy biến `$...` của host khi đọc YAML; `$$` bảo vệ dấu dollar để **shell bên trong container** mở rộng các biến runtime `POSTGRES_USER`/`POSTGRES_DB`.

**Giới hạn quan trọng của pg_isready:** theo tài liệu PostgreSQL, không cần username, password hoặc database name **đúng** để trả lời câu hỏi server có nhận kết nối hay không. Nó không chứng minh ứng dụng đăng nhập thành công, migration đã chạy hoặc dữ liệu đúng. Muốn kiểm tra nghiệp vụ, dùng **integration test riêng**, không biến healthcheck thành truy vấn nặng hoặc thay đổi dữ liệu.

`-h 127.0.0.1` chọn kết nối TCP trong container. Dùng `pg_isready` không có `-h` có thể dùng Unix-domain socket; lựa chọn phù hợp tùy mục tiêu readiness và cách PostgreSQL được cấu hình.

## 6. Chọn endpoint đúng: process alive, liveness hay readiness?

Dù Docker Engine chỉ giữ một **health status** cho container, bạn vẫn phải xác định **đang đo điều gì**.

### 6.1. Ba lớp kiểm tra

| Loại kiểm tra | Câu hỏi | Ví dụ | Nguy cơ nếu dùng sai |
|---|---|---|---|
| **Process running** | PID 1 có đang chạy không? | `docker compose ps` | Chưa chắc dịch vụ chấp nhận request. |
| **Liveness** | Tiến trình có còn thực hiện được công việc tối thiểu không? | Internal loop / heartbeat | Kiểm tra quá nhiều dependency có thể tạo false negative và vòng restart. |
| **Readiness** | Instance đã sẵn sàng nhận công việc thực tế chưa? | HTTP `/ready`; DB nhận kết nối | Probe quá nông có thể healthy khi app chưa đáp ứng nghiệp vụ. |

Compose healthcheck thường được dùng như **readiness gate** cho `depends_on: condition: service_healthy`. Vì vậy, endpoint nên phản ánh **đủ điều kiện phục vụ cho service phụ thuộc**, nhưng không nên quá nặng hoặc gây tác dụng phụ.

### 6.2. Chọn địa chỉ, cổng và giao thức từ góc nhìn container

Giả sử cấu hình port:

```yaml
services:
  api:
    ports:
      - "127.0.0.1:18080:8000"
```

Khi viết healthcheck cho **chính service api**, URL thường là:

```text
http://127.0.0.1:8000/ready
```

**Không phải** `http://127.0.0.1:18080/ready`. Cổng `18080` là **host port được publish**, còn tiến trình API trong container lắng nghe **8000**.

Tương tự, healthcheck trong container `db` không nên gọi `localhost:15432` chỉ vì host publish `15432:5432`. Nó cần kiểm tra `5432` hoặc socket phù hợp ở bên trong container.

### 6.3. Dùng service name khi kiểm tra từ container khác

Một container `client` trên cùng Docker network có thể gọi:

```text
http://api:8000/ready
cache:6379
db:5432
```

Nhưng healthcheck chạy **trong chính container được kiểm tra**. Vì vậy địa chỉ local `127.0.0.1:8000` thường phù hợp để kiểm tra service đó, tránh phụ thuộc DNS hay đường đi qua một container khác nếu không cần thiết.

Nếu ứng dụng chỉ bind vào một interface hoặc socket riêng, phải điều chỉnh endpoint. `127.0.0.1` không phải phép màu khiến app nghe trên cổng sai tự truy cập được.

### 6.4. Không đặt dependency graph vào một healthcheck

Ví dụ healthcheck API liên tục gọi database, Redis, object storage và một API bên ngoài để quyết định healthy. Khi một dependency có sự cố, **toàn bộ service có thể bị đánh dấu unhealthy cùng lúc** và gây nhiễu điều tra. Nên đo đúng những điều kiện thiết yếu để instance sẵn sàng nhận công việc, có timeout hữu hạn và không làm hệ thống tải thêm đáng kể.

Healthcheck tốt thường:

- **Không ghi/xóa dữ liệu**, không chạy migration, không tạo user và không gây side effect.
- **Nhanh và nhẹ**, ít tạo kết nối tốn kém.
- Không trả về secrets hoặc stack trace nhạy cảm.
- Có ngưỡng timeout hợp lý để không kẹt.
- Phù hợp chính image đang chạy, không phụ thuộc công cụ debug vốn không được đóng gói.

## 7. Khởi động có phụ thuộc: depends_on và service_healthy

Ví dụ API cần PostgreSQL sẵn sàng:

```yaml
services:
  api:
    image: your-api-image:dev
    depends_on:
      db:
        condition: service_healthy
    environment:
      DB_HOST: db
      DB_PORT: "5432"

  db:
    image: postgres:17-alpine
    healthcheck:
      test: ["CMD", "pg_isready", "-h", "127.0.0.1"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 20s
```

Đây là **ví dụ khái niệm**, không chạy nguyên trạng nếu image API chưa có và database chưa được cấu hình init/password.

Compose phân biệt các điều kiện:

| `depends_on.condition` | Ý nghĩa |
|---|---|
| `service_started` | Dependency đã được khởi động; **không chờ** kiểm tra khỏe |
| `service_healthy` | Chờ dependency đạt health `healthy` theo healthcheck |
| `service_completed_successfully` | Chờ dependency là job kết thúc thành công, phù hợp migration/one-off task |

`depends_on: service_healthy` giúp **giảm race condition lúc tạo/khởi động** các service theo Compose. Nó **không**:

- Bảo đảm database luôn healthy sau khi API khởi động.
- Tự restart API khi database chuyển sang unhealthy.
- Thay thế retry/backoff và timeout trong code API.
- Xác minh credential/schema/migration nếu healthcheck DB chỉ là `pg_isready`.
- Bảo đảm tất cả request nghiệp vụ của API đã sẵn sàng.

### restart: true trong depends_on không phải restart policy

```yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
        restart: true
```

`depends_on.db.restart: true` có nghĩa Compose có thể khởi động lại service phụ thuộc khi **thực hiện một thao tác Compose rõ ràng** lên dependency (ví dụ restart/update). Đây **không** phải lệnh tự động restart API khi DB đơn thuần bị đánh dấu unhealthy hoặc daemon tự restart container.

Nó cũng khác `services.api.restart: unless-stopped` — là **restart policy của container API khi tiến trình thoát**, theo quy tắc Docker Engine.

## 8. Restart policy không thay thế healthcheck

Ví dụ:

```yaml
services:
  api:
    image: your-api-image:dev
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 3
```

Hai khai báo thực hiện **hai nhiệm vụ độc lập**:

| Cơ chế | Quan sát | Phản ứng điển hình |
|---|---|---|
| `healthcheck` | Kết quả probe bên trong container | Gán trạng thái `starting`, `healthy`, `unhealthy` |
| `restart: no` | Container thoát | Không tự restart theo policy |
| `restart: on-failure` | Tiến trình chính thoát mã khác 0 | Engine có thể tự restart theo policy |
| `restart: always` | Container thoát | Engine có thể restart, có quy tắc riêng khi dừng thủ công |
| `restart: unless-stopped` | Container thoát/Engine khởi động lại | Tự restart trừ trường hợp đã dừng chủ ý theo chính sách |
| `depends_on: condition: service_healthy` | Dependency đạt healthy lúc Compose khởi động service phụ thuộc | Điều phối thứ tự khởi động ban đầu |

**Trạng thái unhealthy đơn thuần không làm Docker Engine tự kill hoặc restart container.** Muốn cơ chế tự chữa lành theo health, cần giải pháp giám sát/điều phối được thiết kế riêng; không nên hứa rằng `restart: always` sẽ giải quyết mọi trường hợp unhealthy.

Khi probe liên tục thất bại nhưng tiến trình vẫn chạy, hành động điều tra ưu tiên là **đọc health log, tái hiện lệnh probe, kiểm tra liveness/readiness thực tế**; không tự xóa named volume hay đổi restart policy cho hết biểu tượng đỏ.

## 9. Lab: chọn lệnh đúng image và quan sát healthy → unhealthy → healthy

Bài lab có ba service:

- `web` dùng image `python:3.12-alpine`, chạy HTTP server cổng **8000** trong container; healthcheck dùng **Python stdlib** kiểm tra một file `/ready.txt` được phục vụ qua HTTP.
- `cache` dùng image `redis:7.4-alpine`; healthcheck dùng `redis-cli ping` đi kèm image. Redis có named volume để minh họa dữ liệu bền vững.
- `probe` dùng Python, chỉ được khởi động sau khi `web` và `cache` đạt `healthy` lần đầu. Nó giúp minh họa **startup dependency**.

Chỉ dùng dữ liệu demo trên Docker Engine phát triển. Không cần secret hay database ở lab này; ví dụ PostgreSQL với secrets được nêu riêng vì cần thao tác và quyền dữ liệu phù hợp.

### 9.1. Cấu trúc thư mục và readiness file

Tạo một thư mục thực hành riêng:

```text
health-image-lab/
├── compose.yaml
└── site/
    └── ready.txt
```

Tệp `site/ready.txt` chỉ chứa văn bản:

```text
ready
```

Trên Bash/Zsh:

```bash
mkdir -p site
printf 'ready\n' > site/ready.txt
```

Trên PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path site
Set-Content -Path site/ready.txt -Value 'ready' -Encoding Ascii
```

Cần đảm bảo thư mục `site` **tồn tại** trước khi chạy Compose; lab dùng long syntax `create_host_path: false` để phát hiện đường dẫn nguồn sai.

### 9.2. compose.yaml đầy đủ

```yaml
name: health-image-lab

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
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready.txt', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 2
      start_period: 10s

  cache:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s

  probe:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    depends_on:
      web:
        condition: service_healthy
      cache:
        condition: service_healthy

volumes:
  cache_data: {}
```

**Giải thích những lựa chọn quan trọng:**

- Python HTTP server được chạy với `--bind 0.0.0.0` để phục vụ qua interface container.
- Docker publish `127.0.0.1:18080:8000`. Tuy nhiên healthcheck gọi **`127.0.0.1:8000` bên trong container**, không gọi host port 18080.
- Probe dùng `CMD python -c ...`, không yêu cầu shell hoặc cài thêm `curl`.
- `urllib.request.urlopen` mở URL thật; khi `ready.txt` không còn, server trả 404, Python nhận lỗi HTTP và healthcheck kết thúc khác 0.
- `cache` dùng đúng binary `redis-cli` trong Redis image; Redis **không publish cổng ra host** vì các service trên cùng default network có thể gọi nhau trực tiếp nếu cần.
- `cache_data` là named volume, nên `down` thông thường không xóa dữ liệu.
- `depends_on` chỉ đợi readiness **lúc đầu**. `probe` đang chạy sẽ không bị Docker tự dừng khi `web` về `unhealthy`.

### 9.3. Preflight và khởi động

Trong thư mục `health-image-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose up -d --wait --wait-timeout 60
docker compose ps
```

`docker compose config --quiet` kiểm tra cú pháp/model, nhưng **không đảm bảo Python code, chương trình Redis, hoặc endpoint tồn tại**. Chỉ khi thực thi probe mới biết đúng.

`--wait` đợi các service ở trạng thái running/healthy theo khả năng Compose; với service không có healthcheck, trạng thái running **không có nghĩa readiness nghiệp vụ**. `--wait-timeout 60` giới hạn thời gian chờ ở mức CLI, không đặt lại `timeout` của từng healthcheck.

Nếu bản Compose không hỗ trợ `--wait` hoặc `--wait-timeout`, dùng `docker compose up -d` rồi quan sát `docker compose ps`, `docker inspect` và log theo các bước sau.

### 9.4. Quan sát healthy và kiểm tra lệnh có trong image

Dùng:

```bash
docker compose ps
docker compose logs --tail=40 web
docker compose logs --tail=40 cache
```

Khi healthcheck thành công, `web` và `cache` dự kiến hiển thị `healthy`; `probe` chỉ cần ở trạng thái running vì không định nghĩa healthcheck riêng.

Kiểm tra lệnh chính xác được chạy bên trong web:

```bash
docker compose exec web python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/ready.txt', timeout=2).status)"
```

Dự kiến in `200`. Kiểm tra Redis:

```bash
docker compose exec cache redis-cli ping
```

Dự kiến in `PONG`.

Để xác minh đường đi từ **host** khi Docker Engine chạy cục bộ:

```bash
curl http://127.0.0.1:18080/ready.txt
```

Dự kiến in `ready`. Trên PowerShell:

```powershell
(Invoke-WebRequest -Uri 'http://127.0.0.1:18080/ready.txt').Content
```

Với remote Docker Engine, cổng publish loopback 18080 thuộc **host của Engine từ xa**, không tự xuất hiện ở laptop đang chạy CLI.

### 9.5. Tạo tình huống unhealthy mà không dừng ứng dụng

Trong thư mục lab, **xóa chỉ file readiness demo** trên host, không xóa thư mục bind mount.

Bash/Zsh:

```bash
rm site/ready.txt
```

PowerShell:

```powershell
Remove-Item -LiteralPath site/ready.txt
```

Python HTTP server **vẫn đang chạy trên cổng 8000** và có thể trả trang liệt kê thư mục tại `/`. Nhưng URL `/ready.txt` trả 404, nên lệnh healthcheck thất bại. Sau một số lượt probe đủ ngưỡng (và ngoài `start_period`), Docker dự kiến đánh dấu `web` là `unhealthy`.

Quan sát:

```bash
docker compose ps
docker compose logs --tail=30 web
```

**Đừng kỳ vọng container web tự restart.** Vẫn có thể thấy `Up (unhealthy)`, vì PID 1 của Python HTTP server chưa thoát. `probe` đã được khởi động trước đó cũng không bị tự dừng chỉ vì web trở thành unhealthy.

Để kiểm tra chính xác mã lỗi probe, chạy thủ công:

```bash
docker compose exec web python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready.txt', timeout=2).close()"
```

Lệnh có thể in traceback HTTP 404 rồi trả exit code khác `0`. Đây là lỗi có chủ đích trong lab, không phải lỗi image hoặc Docker Engine.

### 9.6. Đọc health log từ Docker inspect

Trên Bash/Zsh, khi service đang chạy:

```bash
docker inspect "$(docker compose ps -q web)" \
  --format '{{json .State.Health}}'
```

Trên PowerShell:

```powershell
$id = docker compose ps -q web
docker inspect $id --format '{{json .State.Health}}'
```

Trường `State.Health` chứa trạng thái, số lỗi liên tiếp và các bản ghi probe gần đây, gồm `Start`, `End`, `ExitCode`, `Output`. Docker giới hạn lượng output lưu từ mỗi probe; cần giữ output ngắn, không in token/secret.

`docker compose logs web` chủ yếu cho thấy **stdout/stderr của tiến trình chính**, ví dụ log request của Python server; muốn đọc exit code và stderr của healthcheck thì **`docker inspect .State.Health`** thường hữu ích hơn.

Có thể kiểm tra cấu hình healthcheck hiệu lực:

```bash
docker inspect "$(docker compose ps -q web)" \
  --format '{{json .Config.Healthcheck}}'
```

Lệnh trên giúp phát hiện `CMD`/`CMD-SHELL`, interval và timeout có đúng như cấu hình mong muốn hay không.

### 9.7. Khôi phục readiness file mà không recreate container

Tạo lại `site/ready.txt`:

Bash/Zsh:

```bash
printf 'ready\n' > site/ready.txt
```

PowerShell:

```powershell
Set-Content -Path site/ready.txt -Value 'ready' -Encoding Ascii
```

Đọc lại:

```bash
docker compose exec web python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/ready.txt', timeout=2).status)"
docker compose ps
```

Sau lượt probe thành công tiếp theo, `web` dự kiến trở lại `healthy`. Trong lab dùng **bind mount cả thư mục `site`**, nên tạo/xóa file host được phản ánh trong thư mục container mà không cần mount lại một tệp đơn. Docker không bắt buộc tạo container mới chỉ để chuyển trạng thái health.

**Bài học quan trọng:** sức khỏe có thể chuyển **healthy → unhealthy → healthy** trong **cùng một container đang chạy**. Healthcheck là phép đánh giá liên tục, không phải lệnh sửa hoặc tự restart dịch vụ.

### 9.8. Dọn dẹp an toàn

```bash
docker compose down
```

`down` thường xóa container và network do project quản lý, **không xóa named volume** `cache_data`. Lệnh sau **chỉ để biết**, không dùng nếu muốn giữ dữ liệu:

```bash
docker compose down -v
```

`down -v` có thể xóa named volume và nội dung Redis. Không bao giờ dùng nó như cách sửa một healthcheck sai endpoint hoặc thiếu binary.

## 10. Khi healthcheck thất bại: chẩn đoán theo lớp

Một lỗi `unhealthy` nên được phân tích theo thứ tự:

1. **Lệnh có tồn tại trong image không?** Ví dụ `curl` không có, `/bin/sh` không có.
2. **Cú pháp test có đúng không?** `CMD` không hỗ trợ pipe/shell expansion; `CMD-SHELL` cần shell và quoting đúng.
3. **Đúng endpoint/cổng bên trong container chưa?** Không dùng host published port thay cho container port.
4. **Server có listen ở địa chỉ/giao thức phù hợp không?** HTTP/HTTPS, IPv4/IPv6, Unix socket, TLS.
5. **Probe có trả exit code đúng không?** Không che lỗi bằng `|| true`, không chỉ in `OK`.
6. **Thời gian có hợp lý không?** `timeout` có thể quá nhỏ, `start_period` quá ngắn cho DB init.
7. **App có đang thực sự không sẵn sàng không?** Kiểm tra log ứng dụng, DB, network, config/secrets, volume.
8. **Có false negative do quyền file hoặc dependency không?** Probe chạy dưới user của container và có thể không đọc được file cần kiểm tra.
9. **Thay đổi healthcheck đã được áp dụng vào container mới chưa?** Đổi `healthcheck.test`/interval trong Compose là thay đổi cấu hình container, thường cần `docker compose up -d` để recreate service.
10. **Có thông tin nhạy cảm trong probe output/log không?** Hạn chế log, tránh truyền mật khẩu/secret dưới dạng command-line argument.

### Bảng triệu chứng và cách sửa

| Triệu chứng | Khả năng cao | Cách kiểm tra |
|---|---|---|
| `exec: "curl": executable file not found` | Image không có curl | Dùng runtime đã có (Python/Node), công cụ image-native hoặc thêm helper từ Dockerfile. |
| `/bin/sh: not found` | Image distroless/scratch không có shell | Dùng `CMD` trỏ binary đã có; không dùng `CMD-SHELL`. |
| Probe trả HTTP 404 | Sai đường dẫn hoặc endpoint chưa được triển khai | Thử URL bên trong container; chọn endpoint readiness thật. |
| Probe gọi `localhost:18080` nhưng app nghe `8000` | Nhầm host published port với container port | Gọi `127.0.0.1:8000` trong container. |
| `pg_isready` thành công nhưng API không đăng nhập DB được | pg_isready chỉ đo trạng thái nhận kết nối | Kiểm tra credential, role, DB name, schema bằng integration test phù hợp. |
| Redis healthcheck thất bại sau khi bật AUTH | `redis-cli ping` chưa xác thực hoặc thiếu TLS config | Thiết kế probe được cấp quyền qua cơ chế secret an toàn; không hard-code mật khẩu. |
| Container `starting` lâu | Startup dài hoặc probe chưa thành công | Xem log, `start_period`, response endpoint, timeout, dependencies. |
| Container `unhealthy` nhưng vẫn `Up` | Healthcheck không tự restart PID 1 | Đọc health log và điều tra; restart policy không dựa trên unhealthy đơn thuần. |
| `depends_on service_healthy` khiến API chưa chạy | Dependency probe chưa thành công | Sửa healthcheck/dependency; không đơn giản bỏ condition để che lỗi. |
| `--wait` timeout trong CI | Service chưa running/healthy đúng hạn | Đọc health log, điều chỉnh budget CI hoặc sửa readiness. |
| Probe có pipe rồi luôn healthy | Shell pipeline và exit code không phản ánh phép đo | Kiểm tra mã thoát; tránh `|| true`, xem `pipefail` nếu shell hỗ trợ. |
| Dockerfile HEALTHCHECK đúng nhưng Compose kết quả khác | Compose có thể override healthcheck của image | Xem `.Config.Healthcheck` của container và YAML đã nội suy. |
| Sửa YAML healthcheck nhưng trạng thái không đổi | Container cũ chưa recreate hoặc config chưa được áp dụng | `docker compose config --quiet`, `docker compose up -d SERVICE`, inspect. |
| Healthcheck nặng gây CPU/IO cao | Probe chạy quá thường xuyên hoặc làm công việc nghiệp vụ | Giảm tần suất/đơn giản probe, tránh tạo dữ liệu và truy vấn nặng. |

## 11. Cấu hình nâng cao: timeout, shell expansion và secrets

### 11.1. Escape biến khi dùng CMD-SHELL

Compose thường nội suy `$VAR`/`${VAR}` từ môi trường host khi đọc YAML. Nếu muốn shell trong container mở rộng **runtime environment**, escape dấu dollar bằng `$$`:

```yaml
services:
  db:
    image: postgres:17-alpine
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
```

Ở runtime, shell nhận `$POSTGRES_USER` và `$POSTGRES_DB`, rồi lấy giá trị trong container.

Nếu viết nhầm `$POSTGRES_USER` (một dollar) trực tiếp trong YAML Compose, giá trị host có thể được nội suy trước, dẫn tới probe kiểm tra sai user/db hoặc giá trị rỗng.

Với `CMD`, không có shell expansion tự động:

```yaml
healthcheck:
  test: ["CMD", "pg_isready", "-U", "$$POSTGRES_USER"]
```

Đây **không** là cách truyền giá trị biến runtime vào đối số `-U`, vì `CMD` không chạy shell để mở rộng chuỗi `$POSTGRES_USER`. Hãy dùng tham số cố định hợp lệ, `CMD-SHELL` có shell, hoặc một helper binary biết tự đọc biến môi trường.

### 11.2. Không đưa secret trực tiếp vào probe

Một healthcheck có thể bị lưu trong cấu hình container; output ngắn của nó cũng nằm trong `docker inspect .State.Health`. Vì vậy:

- Không viết mật khẩu hoặc token literal trong `healthcheck.test`.
- Không dùng `echo "$$SECRET"`, `set -x` hoặc in URL kèm credential trong probe.
- Không đưa password dưới dạng tham số lệnh nếu có cách tránh; process list/debug log có thể tiết lộ.
- Nếu cần kiểm tra truy cập có xác thực, dùng cơ chế nạp secret an toàn được ứng dụng hỗ trợ, và hạn chế output.
- Nếu kiểm tra server PostgreSQL chỉ cần liveness/readiness của port, `pg_isready` không yêu cầu gửi password trong lệnh.

### 11.3. Healthcheck có thể ảnh hưởng tài nguyên

Healthcheck chạy định kỳ, nên một probe tạo kết nối đắt, giải nén dữ liệu, đọc toàn bộ DB hoặc gọi hệ thống bên ngoài có thể trở thành **nguồn tải** và gây lỗi vòng lặp.

Chọn `interval` vừa đủ, `timeout` hữu hạn, `retries` để tránh false negative thoáng qua, `start_period` đủ cho khởi động thực tế. Đặt câu hỏi: “Nếu chạy lệnh này hàng nghìn lần mỗi ngày trên mỗi replica, chi phí là bao nhiêu?”

### 11.4. Không dựa vào healthcheck để quản lý toàn bộ vòng đời

Healthcheck không thay thế:

- Restart policy khi tiến trình chính chết.
- Logging, metrics, tracing và cảnh báo.
- Application-level retry/backoff khi mất kết nối dependency.
- Migration job với `service_completed_successfully`.
- Backup/restore cho named volume và database.
- Secret rotation thực sự trong database hoặc identity provider.
- Kiểm thử tích hợp xác nhận response, data consistency và quyền truy cập.

## 12. Checklist thiết kế healthcheck phù hợp image

Trước khi chốt một healthcheck trong Compose, hãy tự kiểm tra:

1. **Image đang dùng là gì?** Tag/digest, OS, kiến trúc, shell và runtime có thể khác môi trường trước đó.
2. **Executable nào chắc chắn có?** `python`, `node`, `redis-cli`, `pg_isready` hay binary health riêng; không tự giả định có curl.
3. **CMD hay CMD-SHELL?** Nếu có shell operator/biến runtime thì cần shell; image không có shell thì dùng `CMD`.
4. **Endpoint nào đại diện readiness?** Đúng port **trong container**, path, HTTP status hoặc protocol.
5. **Exit code có phản ánh thất bại không?** `0` chỉ khi thành công; không vô tình swallow exception.
6. **Timeout/thời gian khởi động hợp lý không?** Đặc biệt với DB init, migrations và cold start.
7. **Probe có idempotent và nhẹ không?** Không ghi/xóa dữ liệu, không làm hại hệ thống khi lặp.
8. **Có lộ thông tin nhạy cảm không?** Không in token, password, certificate private key.
9. **Có dùng depends_on đúng mục đích không?** Chờ healthy lúc startup; service vẫn phải tự retry về sau.
10. **Đã chạy thử trong chính container chưa?** Xem `docker compose exec`, `docker inspect .State.Health` và log thực tế.
11. **Thay healthcheck có được apply không?** Nếu sửa container spec, dùng `docker compose up -d` thay vì chỉ `restart`.
12. **Có backup/dữ liệu quan trọng không?** Không chạy `down -v` khi healthcheck báo unhealthy.

## 13. Bài tập tự kiểm tra

### Câu 1 — CMD gọi binary không tồn tại

Service sử dụng image Python tối giản, nhưng healthcheck là:

```yaml
healthcheck:
  test: ["CMD", "curl", "-f", "http://127.0.0.1:8000/ready"]
```

Container báo unhealthy, trong khi từ một máy khác gọi API vẫn trả 200. Một giả thuyết phù hợp?

**Đáp án:** Image Python có thể **không cài curl**. Docker chạy healthcheck **trong container**, không dùng curl trên laptop. Kiểm tra binary trong image; thay bằng Python `urllib.request` hoặc đóng gói công cụ hợp lệ vào image.

### Câu 2 — Sai cổng trong healthcheck

Compose khai báo:

```yaml
ports:
  - "127.0.0.1:18080:8000"
```

Healthcheck của chính container API nên gọi `localhost:18080` hay `localhost:8000`?

**Đáp án:** `localhost:8000`, vì đó là cổng ứng dụng **trong container**. `18080` là host published port.

### Câu 3 — CMD-SHELL và shell operator

Tại sao `["CMD","curl","-f","http://localhost/","||","exit","1"]` không tương đương `["CMD-SHELL","curl -f http://localhost/ || exit 1"]`?

**Đáp án:** `CMD` gọi executable trực tiếp và chuyển mọi thành phần tiếp theo thành argument, không hiểu toán tử `||`. `CMD-SHELL` sử dụng shell để xử lý biểu thức.

### Câu 4 — Khi nào start_period có ích?

Database cần khoảng 30 giây init volume mới. Probe lỗi trong 15 giây đầu có luôn làm container unhealthy sau `retries: 3` không?

**Đáp án:** Không nhất thiết. Nếu `start_period` đủ dài, các lỗi trong grace period thường không bị tính vào ngưỡng. Tuy nhiên probe vẫn chạy, và một lần probe thành công sớm kết thúc giai đoạn bảo vệ lỗi.

### Câu 5 — Unhealthy có tự restart không?

Container API có:

```yaml
restart: always
healthcheck:
  test: ["CMD", "/app/healthcheck"]
```

Probe thất bại ba lần, container `unhealthy` nhưng PID 1 vẫn chạy. Docker có tự restart chỉ vì unhealthy không?

**Đáp án:** **Không** trong Docker Compose/Engine thông thường. Restart policy liên quan việc container thoát; healthcheck cập nhật trạng thái riêng. Muốn tự chữa theo health cần cơ chế giám sát/điều phối bổ sung.

### Câu 6 — pg_isready có kiểm tra login thật không?

Healthcheck PostgreSQL bằng `pg_isready -U app -d appdb` trả 0. Có khẳng định API chắc chắn đăng nhập được và migrations đã chạy xong?

**Đáp án:** Không. `pg_isready` đo server có đang nhận kết nối; theo tài liệu PostgreSQL, username/database không nhất thiết phải đúng để nhận được kết quả readiness. Cần integration test kiểm chứng auth/schema riêng.

### Câu 7 — depends_on có giám sát suốt đời không?

`api` khai báo `depends_on.db.condition: service_healthy`. Sau khi API đã chạy, DB chuyển sang unhealthy. Compose tự dừng API và chờ DB khỏe lại không?

**Đáp án:** Không. `service_healthy` điều phối startup; về sau ứng dụng phải có retry/backoff và monitoring phù hợp.

### Câu 8 — CMD cần mở rộng biến môi trường

Bạn viết:

```yaml
healthcheck:
  test: ["CMD", "pg_isready", "-U", "$$POSTGRES_USER"]
```

Có thể kỳ vọng `pg_isready` nhận username hiện tại của container không?

**Đáp án:** Không, vì `CMD` không chạy shell để mở rộng `$POSTGRES_USER`. Chọn một username cố định đúng môi trường, dùng helper đọc biến, hoặc dùng `CMD-SHELL` với `$$POSTGRES_USER` trong YAML.

### Câu 9 — Phát hiện thực tế thay vì đoán

`docker compose ps` hiển thị `Up (unhealthy)`, còn `docker compose logs web` không có lỗi rõ ràng. Nên xem thêm gì?

**Đáp án:** Xem `docker inspect <container-id> --format '{{json .State.Health}}'` để đọc exit code/output/timestamps của probe; sau đó chạy thử chính lệnh healthcheck từ bên trong container để kiểm chứng binary, cổng và endpoint.

---

## Tài liệu tham khảo

- [Docker Docs — Compose Specification: healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)
- [Docker Docs — Dockerfile HEALTHCHECK và exit code](https://docs.docker.com/reference/dockerfile/#healthcheck)
- [Docker Docs — Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — docker compose up, --wait và --wait-timeout](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — Docker restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [PostgreSQL Docs — pg_isready: trạng thái nhận kết nối](https://www.postgresql.org/docs/current/app-pg-isready.html)
- [Docker Docs — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/)

**Ghi nhớ:** một healthcheck tốt cần **chạy được trong chính image**, kiểm tra **đúng cổng/endpoint nội bộ**, trả **exit code phản ánh readiness**, và có `interval`/`timeout`/`start_period` phù hợp. Hãy chọn `python` cho image Python, `node` cho Node, `redis-cli` cho Redis và `pg_isready` cho PostgreSQL khi phù hợp; không tự mặc định image nào cũng có `curl` hoặc shell. Trạng thái `unhealthy` **không tự restart container**; `depends_on: service_healthy` giúp chờ lúc startup nhưng ứng dụng vẫn phải xử lý dependency lỗi về sau. Luôn kiểm chứng bằng `docker inspect .State.Health` và thử probe trong container trước khi thay đổi restart policy hoặc dữ liệu volume.
