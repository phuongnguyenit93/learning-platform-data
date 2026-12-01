# Phân biệt container đã chạy với dịch vụ đã sẵn sàng

## 1. “Container chạy rồi” không có nghĩa ứng dụng dùng được

Một stack Docker Compose thường có nhiều tiến trình phụ thuộc nhau: API cần database, worker cần message broker, test runner cần API phản hồi HTTP. Người mới học dễ đồng nhất hai câu:

- **Container đã chạy:** Docker Engine đã khởi động tiến trình chính trong container; trạng thái container là `running`.
- **Dịch vụ đã sẵn sàng:** Ứng dụng đã hoàn thành những bước khởi tạo cần thiết và có khả năng phục vụ thao tác mà service khác sắp thực hiện.

Hai câu trên **không tương đương**. Một PostgreSQL container có thể đang chạy trong khi database còn khởi tạo cluster; một API có thể đang chạy nhưng chờ migration hoặc connection pool; một web server có thể đã mở tiến trình nhưng chưa lắng nghe cổng; một broker có thể nhận kết nối TCP nhưng chưa nạp xong cấu hình.

Ví dụ:

```text
00:00  Docker tạo container "db"
00:01  Tiến trình PostgreSQL bắt đầu → container RUNNING
00:04  Database chuẩn bị dữ liệu, kiểm tra cấu hình
00:07  Database chấp nhận kết nối → có thể xem là READY theo tiêu chí kiểm tra
00:08  API bắt đầu kết nối database
```

Nếu API được khởi chạy ở giây `00:01` và thử kết nối ngay, nó có thể thất bại dù lệnh `docker compose ps` báo database `Up` hoặc `running`. Đây là **race condition lúc khởi động**: việc tạo/chạy container đi trước khả năng phục vụ của ứng dụng.

Bài thuộc chương **Phụ thuộc và thứ tự chạy** của module **DEVOPS_DOCKER_COMPOSE**, nơi bạn học khai báo và vận hành stack đa container qua service, network, volume, biến môi trường, healthcheck và các lệnh Compose. Mục tiêu trực tiếp là nhận diện được ranh giới giữa **process lifecycle** và **application readiness**.

Sau bài, bạn có thể:

1. Giải thích sự khác biệt giữa trạng thái `created`, `running`, `healthy`, `unhealthy` và `exited`.
2. Dự đoán hành vi `depends_on` với `service_started` và `service_healthy`.
3. Tạo healthcheck phản ánh đúng điều kiện phụ thuộc, không chỉ xác nhận tiến trình tồn tại.
4. Thực hành một backend khởi động chậm và hai client để quan sát kết quả.
5. Sử dụng `docker compose up --wait` đúng chỗ; phân biệt **chờ sẵn sàng** với **chờ job kết thúc**.
6. Thiết kế startup an toàn cho development, kiểm thử tích hợp và deploy trên một máy chủ: có kiểm tra đầu vào, retry, timeout, log và phương án giữ dữ liệu.

> **Phạm vi:** Bài dùng Docker Compose V2 trên Docker Engine cục bộ. Ví dụ được thiết kế riêng để minh họa readiness; tình trạng healthy không thay thế kiểm thử nghiệp vụ, bảo vệ secrets, migration hay giám sát production.

## 2. Ba tầng phải kiểm tra riêng

### 2.1. Container lifecycle — Docker quan sát tiến trình chính

Docker Engine theo dõi tiến trình chính (`PID 1`) của container. Một số trạng thái có thể quan sát:

| Trạng thái container | Diễn giải | Điều **chưa** được bảo đảm |
| --- | --- | --- |
| `created` | Container đã được tạo nhưng tiến trình chưa chạy | Chưa có ứng dụng phục vụ |
| `running` | Tiến trình chính còn hoạt động | Ứng dụng đã nghe cổng, có thể kết nối database, xử lý request |
| `restarting` | Container đang trong chu kỳ restart | Dịch vụ đang phục vụ liên tục |
| `exited` | Tiến trình chính đã kết thúc, có exit code | Công việc thành công; phải xem mã thoát |
| `paused` | Container đang tạm dừng | Ứng dụng có thể xử lý request bình thường |

`docker compose ps -a` có thể hiện cả container đã dừng. `docker inspect` cung cấp `.State.Status`, `.State.Running`, `.State.ExitCode` và các thông tin khác.

**Running là tín hiệu của tiến trình, không phải cam kết nghiệp vụ.** Docker không thể suy ra “PostgreSQL đã tạo xong schema” chỉ từ việc tiến trình `postgres` còn tồn tại.

### 2.2. Health — Docker thực thi phép kiểm tra do bạn định nghĩa

Một container có thể khai báo **healthcheck**. Khi đó, Docker định kỳ chạy một lệnh trong container để tự kiểm tra một điều kiện được định nghĩa trước.

| Health status | Ý nghĩa |
| --- | --- |
| `starting` | Healthcheck chưa đạt kết luận cuối cùng; thường gặp lúc service vừa khởi động |
| `healthy` | Healthcheck gần nhất đạt theo cơ chế đánh giá của Docker |
| `unhealthy` | Đủ số lần kiểm tra thất bại theo chính sách healthcheck |
| Không có health status | Image/service không khai báo healthcheck hiệu lực |

Health status không thay thế container status. Một container có thể **`running (unhealthy)`**: tiến trình vẫn còn sống nhưng lệnh healthcheck liên tiếp thất bại.

Khi ứng dụng khởi động thành công:

```text
Container status: running
Health status:    starting → healthy
```

Khi lỗi về readiness:

```text
Container status: running
Health status:    starting → unhealthy
```

Healthcheck chỉ tốt bằng **tiêu chí mà bạn viết**. Ví dụ `test -f /app/started` có thể báo healthy dù API đang từ chối mọi request. Một HTTP request đến endpoint `/ready` hữu ích hơn khi endpoint ấy thực sự kiểm tra các phụ thuộc bắt buộc.

### 2.3. Nghiệp vụ — ứng dụng sẵn sàng cho thao tác cụ thể

Ngay cả khi Docker báo `healthy`, một thao tác nghiệp vụ vẫn có thể lỗi nếu healthcheck không kiểm tra tới điều kiện liên quan.

Ví dụ:

- `pg_isready` báo PostgreSQL chấp nhận kết nối, nhưng **không chứng minh** schema đã migrate hoặc dữ liệu test đã seed.
- HTTP `GET /health` trả 200, nhưng request tạo đơn hàng vẫn có thể lỗi nếu message broker hoặc payment dependency không sẵn sàng.
- Redis trả `PONG`, nhưng ứng dụng có thể không đủ quyền thao tác key hoặc thiếu dữ liệu cần thiết.

Vì vậy phải phân biệt:

1. **Alive/liveness:** tiến trình có đang sống và có thể được coi là hoạt động?
2. **Ready/readiness:** có thể nhận yêu cầu cụ thể cần thiết cho hệ thống khác hay không?
3. **Business correctness:** luồng nghiệp vụ có thực sự cho kết quả đúng hay không?

Không phải hệ thống nào cũng có ba endpoint riêng. Điều quan trọng là không gán cho healthcheck một ý nghĩa rộng hơn điều nó đo được.

## 3. `depends_on` điều khiển thứ tự, nhưng điều kiện mới quyết định chờ gì

Docker Compose cho phép khai báo service phụ thuộc bằng `depends_on`. Hãy xét API cần Redis:

```yaml
services:
  api:
    image: example/api:1.0  # Chỉ minh họa, không phải image của lab
    depends_on:
      - cache

  cache:
    image: redis:7-alpine
```

Cú pháp danh sách ngắn yêu cầu Compose khởi động `cache` trước `api`. Nó **không đồng nghĩa Compose đợi Redis sẵn sàng trả lời PING**. Điều kiện tương ứng về mặt ý nghĩa là `service_started`.

### 3.1. Chờ `service_started`

Viết tường minh:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      cache:
        condition: service_started

  cache:
    image: redis:7-alpine
```

Compose chỉ cần bảo đảm dependency đã được **khởi động**, không bảo đảm ứng dụng trong dependency đã hoàn tất khởi tạo hoặc phục vụ ổn định.

Đây không phải lỗi Docker Compose. Một hệ điều phối container không thể tự biết “ready” nghĩa là gì với từng ứng dụng nếu bạn không khai báo phép kiểm tra phù hợp.

### 3.2. Chờ `service_healthy`

Khi bạn cần Redis sẵn sàng theo tiêu chí cụ thể:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      cache:
        condition: service_healthy

  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s
```

Compose sẽ **đợi `cache` đạt health status `healthy`** trước khi bắt đầu service `api` phụ thuộc. Trong ví dụ, phép kiểm tra chạy `redis-cli ping` bên trong container Redis.

**Lưu ý:**

- Điều kiện `service_healthy` cần dependency có **healthcheck hiệu lực** để Compose xác nhận trạng thái; nếu thiếu, cấu hình không có tín hiệu health thích hợp.
- Nó chỉ phối hợp giai đoạn khởi động/tạo service theo hoạt động Compose. Redis có thể mất kết nối **sau khi** API đã chạy.
- Mọi kết nối trong ứng dụng vẫn nên có timeout và retry hợp lý, thay vì giả định phụ thuộc sẽ khỏe mạnh mãi mãi.

### 3.3. Chờ `service_completed_successfully` là trường hợp khác

Một job hữu hạn như migration cần **kết thúc thành công** trước khi API chạy:

```yaml
services:
  migrate:
    image: example/migrator:1.0
    restart: "no"

  api:
    image: example/api:1.0
    depends_on:
      migrate:
        condition: service_completed_successfully
```

Ở đây Compose chờ `migrate` **thoát với exit code 0**. Nó không phải `service_started` hay `service_healthy`. Hai image là placeholder diễn giải; để chạy thật phải thay bằng image/command hợp lệ.

### 3.4. Bảng chọn điều kiện

| Điều kiện trong `depends_on` | Compose chờ gì ở dependency? | Dùng khi nào? | Không bảo đảm |
| --- | --- | --- | --- |
| `service_started` | Container dependency đã được khởi động | Thứ tự tiến trình khi ứng dụng tự xử lý readiness | Kết nối đến dependency thành công |
| `service_healthy` | Healthcheck của dependency đạt `healthy` | API cần DB/cache/broker đủ sẵn sàng theo probe | Phụ thuộc tiếp tục healthy mãi, dữ liệu nghiệp vụ đúng |
| `service_completed_successfully` | Job dependency dừng với exit code 0 | Migration, seed hoặc preflight hữu hạn | Các service lâu dài cũng đã ready |

**Đừng dùng `service_completed_successfully` cho PostgreSQL hoặc web server vốn được thiết kế chạy lâu dài.** Compose có thể chờ mãi nếu service không bao giờ kết thúc bình thường. Ngược lại, không nên dùng `service_healthy` để đánh giá một job batch cần thực sự hoàn tất và trả kết quả.

## 4. Viết healthcheck có ý nghĩa

### 4.1. Cấu trúc cơ bản

Ví dụ HTTP service có tiện ích `wget`:

```yaml
services:
  web:
    image: nginx:stable-alpine
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s
```

Giải thích:

- `test`: lệnh chạy **bên trong container** để đánh giá tình trạng. Exit code `0` thường có nghĩa healthcheck thành công; mã khác 0 báo thất bại.
- `interval`: khoảng thời gian giữa các lần kiểm tra theo chính sách Engine.
- `timeout`: giới hạn thời gian mỗi phép kiểm tra.
- `retries`: số lần thất bại liên tiếp cần thiết để container bị đánh giá `unhealthy` theo quy tắc Docker.
- `start_period`: khoảng ân hạn lúc mới start. Các lần thất bại trong khoảng này không bị tính như các lần thất bại sau đó; **nếu có lần thành công sớm, Docker có thể bắt đầu tính các lần thất bại tiếp theo ngay trong start period**.

`start_period` **không phải lệnh ngủ** và cũng không bảo đảm service “đủ 10 giây mới sẵn sàng”. Nếu probe thành công ngay, container có thể đạt `healthy` trước khi hết 10 giây.

### 4.2. `CMD` và `CMD-SHELL`

Với `CMD`:

```yaml
healthcheck:
  test: ["CMD", "python", "-c", "import sys; sys.exit(0)"]
```

Docker chạy chương trình và đối số theo cách exec. Ví dụ trên **luôn thành công**, nên chỉ hữu ích để minh họa cú pháp; **không** phải healthcheck đáng dùng cho production.

Với `CMD-SHELL`:

```yaml
healthcheck:
  test: ["CMD-SHELL", "test -f /run/app/ready.flag"]
```

Docker chạy lệnh qua shell của container; có thể dùng phép so sánh, pipeline hoặc toán tử shell. Tuy nhiên image phải có shell và công cụ được gọi. Image distroless có thể **không có `sh`, `curl` hay `wget`**; khi đó dùng công cụ có sẵn trong image, lệnh kiểm tra do ứng dụng cung cấp, hoặc thiết kế probe theo năng lực runtime.

### 4.3. Không chỉ kiểm tra “tiến trình có tồn tại”

Những healthcheck có tín hiệu yếu:

```yaml
healthcheck:
  test: ["CMD-SHELL", "ps aux | grep app"]
```

Lệnh này có thể báo thành công sai vì chính `grep` cũng tồn tại trong process list, và không chứng minh app có khả năng nhận request.

Những phép kiểm tra có ý nghĩa hơn:

| Service | Ví dụ kiểm tra | Giới hạn cần nhớ |
| --- | --- | --- |
| HTTP API | `GET /ready` trả mã thành công, có timeout | Endpoint phải kiểm tra đúng phụ thuộc, tránh làm quá nặng |
| PostgreSQL | `pg_isready -U appuser -d appdb` | Chấp nhận kết nối không chứng minh migration/seed hoàn tất |
| Redis | `redis-cli ping` | PONG không bảo đảm mọi lệnh ứng dụng chạy thành công |
| Broker | Lệnh/endpoint readiness do broker hỗ trợ | Phải kiểm tra đúng vhost/cluster/credentials nếu cần |
| Worker | Kiểm tra worker đã kết nối broker và đăng ký xử lý | Không đồng nghĩa mọi job tương lai chắc chắn thành công |

Healthcheck có thể được định nghĩa trong Dockerfile hoặc ghi đè bằng `healthcheck` của Compose service. Nếu image có sẵn healthcheck hiệu quả, bạn không nhất thiết phải khai báo lại; nhưng cần đọc đúng hành vi thực tế trước khi dựa vào `service_healthy`.

### 4.4. Bảo mật probe

Tránh để healthcheck in password, token hoặc connection string chứa secrets lên log. Không đưa credential trực tiếp vào YAML nếu chúng có thể lộ qua repository hoặc `docker compose config`. Với hệ thống thật, cân nhắc cơ chế runtime secrets và một endpoint readiness được thiết kế để trả tín hiệu **ít thông tin nhạy cảm nhất**.

Một healthcheck báo thành công không thay thế cấu hình auth, TLS, network isolation hoặc backup dữ liệu của PostgreSQL. Nó chỉ nói rằng **phép thử cụ thể vừa thành công**.

## 5. Lab chuẩn bị: backend khởi động chậm có chủ đích

Để quan sát khác biệt mà không phụ thuộc vào việc máy nhanh hay chậm khởi tạo database, lab dùng **Python HTTP backend tự trì hoãn 12 giây** trước khi mở cổng. Trong thời gian đó, tiến trình Python đã chạy, nhưng HTTP chưa phục vụ.

Hai client:

- `client-started`: chỉ chờ container backend **started**, rồi thử HTTP **một lần**.
- `client-healthy`: chờ backend **healthy**, rồi thử cùng một HTTP request.

Hai lượt thực hành dùng **hai project name khác nhau** để backend của lượt đầu không trở thành container đã healthy sẵn của lượt sau.

### 5.1. Yêu cầu

- Docker Engine đang chạy và Docker Compose V2 hoạt động.
- Máy có thể pull `python:3.12-alpine` và `busybox:1.36`.
- Tạo thư mục **riêng** cho bài học, chẳng hạn `compose-readiness-lab/`.
- Lab chỉ dùng network nội bộ; **không cần publish cổng ra host**, không cần database thật và không tạo named volume.

### 5.2. Tạo `compose.yaml`

```yaml
services:
  backend:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import time
        from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

        print("Backend process started; warming up", flush=True)
        time.sleep(12)
        print("Backend HTTP ready on port 8000", flush=True)
        server = ThreadingHTTPServer(
            ("0.0.0.0", 8000),
            SimpleHTTPRequestHandler,
        )
        server.serve_forever()
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import urllib.request
          urllib.request.urlopen(
              "http://127.0.0.1:8000/",
              timeout=2,
          ).close()
      interval: 2s
      timeout: 3s
      retries: 10
      start_period: 3s
    networks:
      - labnet

  client-started:
    image: busybox:1.36
    profiles: ["started"]
    depends_on:
      backend:
        condition: service_started
    command:
      - sh
      - -c
      - |
        echo "Client after service_started: testing HTTP once"
        if wget -q -O /dev/null http://backend:8000/; then
          echo "REQUEST_OK"
          exit 0
        else
          echo "REQUEST_FAILED_EARLY"
          exit 10
        fi
    restart: "no"
    networks:
      - labnet

  client-healthy:
    image: busybox:1.36
    profiles: ["healthy"]
    depends_on:
      backend:
        condition: service_healthy
    command:
      - sh
      - -c
      - |
        echo "Client after service_healthy: testing HTTP once"
        if wget -q -O /dev/null http://backend:8000/; then
          echo "REQUEST_OK"
          exit 0
        else
          echo "REQUEST_FAILED"
          exit 11
        fi
    restart: "no"
    networks:
      - labnet

networks:
  labnet:
```

### 5.3. Vì sao ví dụ này phân biệt hai trạng thái?

**`backend`:**

- Chạy Python như tiến trình chính. Docker có thể báo container `running` ngay khi Python bắt đầu thực thi.
- Python in `Backend process started; warming up` rồi **ngủ 12 giây** trước khi tạo HTTP listener ở `0.0.0.0:8000`.
- Healthcheck dùng Python `urllib.request` (đã có trong image) gọi `http://127.0.0.1:8000/` **bên trong chính container backend**.
- Trước khi HTTP listener xuất hiện, probe thường trả lỗi kết nối; khi server phục vụ được, probe thành công và container đạt `healthy`.

**`client-started`:**

- Có `condition: service_started`, nên không cần đợi healthcheck thành công.
- Gửi đúng **một** request, không retry. Nếu backend chưa sẵn sàng, job in `REQUEST_FAILED_EARLY` rồi thoát với exit code `10`.
- Dùng `profiles: ["started"]` để chỉ chạy trong thí nghiệm riêng.

**`client-healthy`:**

- Có `condition: service_healthy`, nên Compose phải đợi healthcheck của backend thành công trước khi khởi động client.
- Gửi cùng một request HTTP; kết quả dự kiến `REQUEST_OK` và exit code `0`.
- Dùng profile `healthy` riêng, tránh vô tình khởi động cả hai client một lúc.

**`networks.labnet`:** Cả ba service có cùng network. Client gọi `http://backend:8000/` theo **tên service và cổng container**, không dùng `localhost` của client và không cần `ports` publish ra Docker host.

**`restart: "no"`:** Các client là job hữu hạn, giúp xem exit code sau khi job đã dừng. Nó khác restart policy dành cho web server chạy lâu dài.

> Thời gian 12 giây được chọn để lỗi startup dễ quan sát, nhưng lịch chạy container trên từng host vẫn có biến động. Mục đích là chứng minh cơ chế; nếu client-started tình cờ chạy sau khi backend đã sẵn sàng và cũng thành công, điều đó **không làm `service_started` trở thành đảm bảo readiness**. Hãy quan sát thứ tự log và trạng thái thay vì chỉ đánh giá một lần chạy.

## 6. Thí nghiệm A — container started, HTTP chưa ready

### 6.1. Preflight

Trong thư mục chứa `compose.yaml`:

```bash
docker compose -p ready-started --profile started config --quiet
docker compose version
```

Lệnh `config --quiet` kiểm tra mô hình Compose trước khi tạo tài nguyên. Vì lab không có secrets thật, có thể xem đầy đủ cấu hình qua `docker compose -p ready-started --profile started config` nếu cần đối chiếu.

### 6.2. Khởi động client phụ thuộc `service_started`

```bash
# Chỉ chọn client-started; Compose tự khởi động backend cần thiết
docker compose -p ready-started --profile started up -d client-started

# Đợi job client kết thúc; lệnh wait đợi container dừng, không đợi healthy
docker compose -p ready-started --profile started wait client-started

# Xem trạng thái cuối của cả project và log
docker compose -p ready-started --profile started ps -a
docker compose -p ready-started --profile started logs backend client-started
```

Khi startup diễn ra theo thứ tự dự kiến:

1. Docker khởi động container `backend`; Python in log `Backend process started; warming up`.
2. Container `backend` ở trạng thái `running` nhưng HTTP port 8000 **chưa lắng nghe**.
3. Compose thấy dependency **đã started**, rồi khởi động `client-started`.
4. Client gửi request tới `backend:8000` quá sớm; request lỗi, client in `REQUEST_FAILED_EARLY` và dừng với exit code **10**.
5. Sau khoảng trễ đã cấu hình, backend mở HTTP listener và healthcheck về sau có thể thành `healthy`.

**Bản chất thất bại:** DNS tên service có thể đúng, network đã kết nối, image đã chạy — nhưng ứng dụng chưa ready. Thêm `ports:`, `expose:` hay đổi hostname **không giải quyết** thời điểm readiness trong trường hợp này.

### 6.3. Đọc trạng thái và exit code đúng tầng

`docker compose ps -a` cho biết client đã `exited`, nhưng để đọc chính xác mã thoát của client từ Docker Engine, trên bash/zsh:

```bash
cid="$(docker compose -p ready-started --profile started ps -a -q client-started)"
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' "$cid"
```

Trên PowerShell:

```powershell
$cid = docker compose -p ready-started --profile started ps -a -q client-started
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' $cid
```

Khi request thất bại như dự kiến, kết quả có dạng `exited 10`. Lệnh `docker compose wait` kết thúc vì **client đã dừng**; không được xem việc nó trả quyền điều khiển là bằng chứng client **thành công**.

Kiểm tra health của backend bằng bash/zsh:

```bash
bid="$(docker compose -p ready-started ps -q backend)"
docker inspect --format '{{.State.Status}} / {{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' "$bid"
```

Nếu chạy ngay sau `up`, bạn có thể thấy `running / starting`; nếu chạy sau khi backend phục vụ HTTP và probe thành công, bạn có thể thấy `running / healthy`. **Cùng một container** có thể đi qua các health status đó mà `.State.Status` vẫn là `running`.

### 6.4. Không “chữa” race bằng cách giả định mọi request sẽ may mắn

Nếu bạn chạy lại client khi backend đã healthy, nó có thể thành công ngay cả với `service_started`. Đây không phải bằng chứng cấu hình cũ đã đúng: container phụ thuộc **đã qua giai đoạn khởi động chậm**. Để đánh giá có hệ thống, cần kiểm thử trên stack **mới**, quan sát thời gian chờ và dùng điều kiện phù hợp.

## 7. Thí nghiệm B — đợi `service_healthy` rồi mới chạy client

Lượt này dùng project name khác `ready-healthy`, để có một backend mới phải trải qua quá trình khởi động chậm từ đầu.

```bash
docker compose -p ready-healthy --profile healthy config --quiet

# Compose dựng backend, đợi healthcheck healthy rồi mới chạy client-healthy
docker compose -p ready-healthy --profile healthy up -d client-healthy

# Client là job ngắn; chờ nó hoàn tất
docker compose -p ready-healthy --profile healthy wait client-healthy

docker compose -p ready-healthy --profile healthy ps -a
docker compose -p ready-healthy --profile healthy logs backend client-healthy
```

Kết quả **dự kiến**:

- `backend` chạy tiến trình Python trước, trải qua các lần healthcheck chưa thành công trong lúc ngủ.
- Sau khi Python mở cổng HTTP và probe thành công, Docker báo `backend` **healthy**.
- Compose mới bắt đầu `client-healthy`; nó gọi `http://backend:8000/` thành công và in `REQUEST_OK`.
- `client-healthy` dừng với exit code **0**; `backend` tiếp tục chạy.

Đọc exit code:

```bash
cid="$(docker compose -p ready-healthy --profile healthy ps -a -q client-healthy)"
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' "$cid"
```

Nếu điều kiện được đáp ứng, kết quả chứa `exited 0`.

### So sánh hai lượt

| Quan sát | Lượt A: `service_started` | Lượt B: `service_healthy` |
| --- | --- | --- |
| Backend trước khi client được phép bắt đầu | Container đã start | Healthcheck backend đã thành công |
| Backend có thể đang ngủ/khởi tạo không? | **Có** | Không còn ở giai đoạn chưa vượt probe theo thiết kế lab |
| Client thử HTTP lúc nào? | Ngay khi được start theo điều kiện yếu hơn | Sau khi health thành công |
| Kết quả thường thấy trên lab | `REQUEST_FAILED_EARLY` / exit 10 | `REQUEST_OK` / exit 0 |
| Đảm bảo dài hạn sau khi client chạy? | Không | **Cũng không**; backend có thể lỗi về sau |

Điều bạn học được không phải “lúc nào `service_started` cũng thất bại”, mà là **`service_started` không bảo đảm readiness, còn `service_healthy` yêu cầu chứng cứ health trước khi khởi động phụ thuộc**.

### Dọn hai project lab

Vì bài không tạo volume, sau khi đọc log và thu kết quả:

```bash
docker compose -p ready-started --profile started down
docker compose -p ready-healthy --profile healthy down
```

Hai lệnh dùng hai project name riêng nên không chạm stack Compose khác. Không cần `down --volumes`. Đừng dùng lệnh dọn tương tự trên project chứa PostgreSQL production nếu chưa kiểm tra tên project và dữ liệu bền vững.

## 8. `docker compose up --wait`: chờ trạng thái running hoặc healthy

Ngoài `depends_on`, Compose V2 còn có tùy chọn `--wait` của lệnh `up`:

```bash
docker compose -p ready-check up -d --wait --wait-timeout 60 backend
```

Trong ví dụ này:

- `up` dựng container `backend`.
- `-d` chạy nền; `--wait` cũng mang ý nghĩa chạy detached trên phiên bản Compose hỗ trợ.
- `--wait` đợi service đạt **running/healthy** theo tiêu chí Compose: service có healthcheck cần đạt healthy, service không có healthcheck có thể đạt yêu cầu ngay khi running.
- `--wait-timeout 60` đặt giới hạn chờ 60 giây; quá hạn có thể báo thất bại.

Khi dùng `backend` trong lab, Compose phải chờ HTTP healthcheck, không chỉ chờ Python process chuyển sang running.

Sau khi lệnh hoàn tất thành công:

```bash
docker compose -p ready-check ps
docker compose -p ready-check logs --tail=30 backend
docker compose -p ready-check down
```

### `up --wait` không đồng nghĩa `depends_on: service_healthy`

| Công cụ | Đang chờ điều kiện nào? | Áp dụng ở đâu? |
| --- | --- | --- |
| `depends_on: service_started` | Dependency được start | Ràng buộc thứ tự trước khi một service phụ thuộc bắt đầu |
| `depends_on: service_healthy` | Dependency báo healthy | Ràng buộc readiness trước khi một service phụ thuộc bắt đầu |
| `up -d --wait` | Các service được khởi chạy đạt running/healthy | Lệnh CLI chờ stack/service sẵn sàng trước khi trả quyền điều khiển |
| `docker compose wait job` | Container của job dừng | Chờ **hoàn thành**, không chờ readiness |
| `service_completed_successfully` | Dependency hữu hạn dừng mã 0 | Cho service kế tiếp chạy sau một job thành công |

Nếu service **không có healthcheck**, `up --wait` **không tự phát minh** một phép kiểm tra ứng dụng đủ sâu; trạng thái `running` có thể đủ để lệnh trả về. Do đó, với service cần ready thực sự, phải khai báo healthcheck phù hợp.

**Bẫy với job ngắn:** `up --wait` không phải cách đáng tin cậy để chờ một công việc batch **hoàn thành thành công**. Job có thể `running` trước khi xử lý xong, hoặc kết thúc trước khi Compose thấy nó đáp ứng điều kiện chờ. Với job, dùng `service_completed_successfully`, kiểm tra exit code, `docker compose wait` kết hợp inspect, hoặc `up --exit-code-from <job>` / `run --rm <job>` theo quy trình CI.

## 9. Khi dependency đang healthy rồi trở thành unhealthy

Đây là giới hạn rất quan trọng của `depends_on`.

Giả sử:

1. Redis trở thành `healthy`.
2. Compose khởi động API nhờ `depends_on: service_healthy`.
3. API bắt đầu xử lý request.
4. Mạng gặp sự cố hoặc Redis treo, health status của Redis chuyển thành `unhealthy`.

Compose **không tự động dừng API rồi tạo lại nó ngay lập tức chỉ vì dependency không còn healthy**. `depends_on` chủ yếu xử lý **thứ tự và điều kiện lúc các service được Compose khởi động**; nó không phải bộ điều phối khắc phục mọi thay đổi trạng thái sau đó.

Tương tự, Docker Engine không mặc nhiên restart một container **chỉ vì health status chuyển unhealthy** nếu tiến trình chính vẫn running. Một restart policy thông thường dựa vào vòng đời/exit của container; muốn hành vi phục hồi theo health phải có cơ chế khác được thiết kế và kiểm chứng.

### 9.1. Viết client có timeout và retry

Ngay cả khi dependency healthy lúc API khởi động, kết nối vẫn có thể thất bại vì restart, network partition, giới hạn tài nguyên hoặc thay đổi DNS khi container được tạo lại.

Pseudo-code:

```text
for attempt in 1..MAX_ATTEMPTS:
    try:
        connect to database with connection timeout
        perform a small required operation
        success → continue
    catch transient connection error:
        if attempts exhausted → fail with clear error
        wait with capped exponential backoff + jitter

start application listeners only after mandatory initialization
```

Nguyên tắc:

- Có **giới hạn số lần thử** hoặc deadline; không retry vô hạn làm sự cố bị che khuất.
- Phân biệt lỗi tạm thời với lỗi không thể phục hồi (sai credentials, schema không tương thích).
- Giữ timeout để request không treo mãi.
- Tránh tạo “thundering herd” khi nhiều replica khởi động cùng lúc, dùng backoff và jitter.
- Ghi log trạng thái rõ ràng nhưng không in secrets.

### 9.2. `depends_on.restart: true` không phải auto-recovery tổng quát

Trong Compose long syntax có thể thấy:

```yaml
depends_on:
  db:
    condition: service_healthy
    restart: true
```

`restart: true` **ở trong `depends_on`** liên quan đến việc Compose thực hiện một số thao tác cập nhật/restart dependency một cách tường minh và có thể restart service phụ thuộc tương ứng. Nó **không** có nghĩa “nếu DB crash hoặc unhealthy thì API luôn tự khởi động lại”, và cũng **khác** `restart: unless-stopped` ở cấp service. Kiểm tra phiên bản Compose đang dùng và thử hành vi mong muốn thay vì coi đây là thay thế cho retry.

## 10. Mẫu thực tế: PostgreSQL, API và migration

Lab Python giúp thấy cơ chế rõ ràng. Trong một stack thực tế, dependency có thể là PostgreSQL và API. Một cấu hình định hướng:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD: example_only_not_for_production
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    networks:
      - backend

  api:
    image: example/private-api:1.0   # Image minh họa, không bảo đảm tồn tại
    environment:
      DATABASE_HOST: db
      DATABASE_PORT: "5432"
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

networks:
  backend:

volumes:
  db_data:
```

**Giải thích đúng trọng tâm:**

- PostgreSQL container có thể `running` trước khi `pg_isready` trả thành công.
- `api` chờ healthcheck của `db` thành công khi dựng stack.
- API kết nối qua DNS `db:5432` trên Compose network `backend`, không dùng `localhost` của container API và không cần publish cổng PostgreSQL ra host.
- Dữ liệu PostgreSQL ở named volume `db_data` có thể tồn tại qua `up/down`; dữ liệu cũ **không tự được khởi tạo lại** chỉ vì đổi image/biến.
- `pg_isready` không khẳng định schema đã migrate. Nếu API đòi phiên bản schema cụ thể, cần job migration riêng hoặc quy trình khởi tạo có kiểm soát.

**Lưu ý bảo mật:** Password trong ví dụ là giá trị **giả để giải thích**, không dùng production. Không commit hoặc in mật khẩu thật trong YAML, output `docker compose config` hoặc log. Khi triển khai, sử dụng cơ chế secret phù hợp và quản lý quyền truy cập.

### 10.1. Migrations phải hoàn thành, không chỉ “đã chạy”

Một thiết kế có job `migrate` có thể yêu cầu cả hai điều kiện:

```yaml
services:
  db:
    image: postgres:16-alpine
    # Healthcheck và volume tương tự ví dụ phía trên.

  migrate:
    image: example/private-migrator:1.0  # Minh họa
    restart: "no"
    depends_on:
      db:
        condition: service_healthy

  api:
    image: example/private-api:1.0
    depends_on:
      migrate:
        condition: service_completed_successfully
```

Ý nghĩa:

1. Compose đợi database **healthy** trước khi khởi chạy migration.
2. Migration chạy và **phải kết thúc với exit code 0**.
3. Chỉ sau đó API mới được phép khởi động theo ràng buộc đã khai báo.

Đây là một **mẫu cấu trúc**; các image ứng dụng/migration ở ví dụ không được cung cấp nên không thể chạy nguyên văn. Trong production, migration phải được viết idempotent khi thích hợp, có cơ chế khóa/tránh chạy song song, backup phù hợp và kế hoạch rollback/schema compatibility.

## 11. Kiểm thử tích hợp và CI: tránh bài test chạy trước khi sẵn sàng

Trong CI, lỗi “test lúc được lúc không” thường xuất hiện vì test runner chạy ngay sau lệnh `docker compose up -d` mà không kiểm tra readiness.

Một luồng tốt hơn:

1. Chọn project name riêng cho mỗi job CI, ví dụ `-p ci-4821`, để tách container/network/volume được namespace theo project.
2. Cấp image và biến môi trường hợp lệ; bảo vệ secrets trong CI, không in ra log.
3. Khởi động service phụ thuộc bằng `up -d --wait --wait-timeout ...` khi chúng có healthcheck phù hợp.
4. Chạy migration/seed/fixture cần thiết sau khi database đã ready; không suy ra schema hoàn chỉnh từ `pg_isready`.
5. Chạy test runner với exit code được chuyển đúng cho CI; lưu logs và artifact trước khi cleanup.
6. Chạy cleanup kể cả lúc test thất bại, nhưng không để exit code của lệnh cleanup che kết quả test.

Ví dụ khung lệnh (giả định file Compose có service `db` và `api` hợp lệ):

```bash
# Chờ các service được dựng đạt running/healthy
docker compose -p ci-4821 up -d --wait --wait-timeout 90 db api

# Chạy kiểm thử riêng và để test runner quyết định exit code
docker compose -p ci-4821 run --rm test

# Thu log để phân tích
docker compose -p ci-4821 logs --no-color --timestamps db api

# Dọn đúng project ở bước finally/always của hệ thống CI
docker compose -p ci-4821 down
```

Đây là **mẫu quy trình**, không phải lệnh chạy được nếu `test` chưa được khai báo trong Compose hoặc image `api` chỉ là placeholder. Trong CI thực tế, cần bảo đảm cleanup nằm ở bước **luôn chạy** và exit code của `run --rm test` được giữ lại.

### Cổng host không chứng minh readiness

Ngay cả khi `docker compose ps` hiển thị `0.0.0.0:8080->3000/tcp`, điều đó chủ yếu chứng minh Docker đã cấu hình **port mapping**. Nó không chứng minh API đã bind port 3000 hoặc xử lý yêu cầu thành công.

Với test runner cùng Compose network, hãy truy cập `http://api:3000` theo **tên service và container port**, không cần publish host port cố định. Điều này giúp nhiều job CI chạy song song ít xung đột hơn.

## 12. Chẩn đoán khi container chạy nhưng service chưa sẵn sàng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra / xử lý |
| --- | --- | --- |
| `docker compose ps` báo running nhưng API kết nối DB bị từ chối | DB còn init, chưa lắng nghe hoặc chưa chấp nhận kết nối | Thêm healthcheck thực sự, dùng `service_healthy` và retry |
| `depends_on` danh sách ngắn nhưng API vẫn start quá sớm | Danh sách ngắn chỉ bảo đảm thứ tự khởi động | Chuyển sang long syntax với `condition: service_healthy` |
| `up --wait` trả về quá nhanh với service chưa dùng được | Service không có healthcheck hiệu lực | Thêm readiness probe; đừng coi `running` là đủ |
| Health status mãi `starting` | Probe chưa thành công, khoảng khởi động còn được ân hạn hoặc cấu hình không phù hợp | Xem log, thử lệnh healthcheck trong image, kiểm tra `start_period` |
| Health status `unhealthy` dù app process vẫn running | Probe lỗi, ứng dụng chưa ready hoặc sai command/path/port | Xem `docker inspect .State.Health`, logs và thử endpoint |
| Healthcheck lỗi `curl: not found` | Image không có công cụ `curl` | Dùng công cụ phù hợp image hoặc healthcheck do ứng dụng cung cấp |
| HTTP healthcheck báo 200 nhưng test nghiệp vụ lỗi | Endpoint quá nông, phụ thuộc hoặc schema chưa sẵn sàng | Cải thiện readiness, chạy migration/seed, kiểm tra nghiệp vụ |
| `depends_on: service_healthy` không tự restart API khi DB unhealthy sau đó | Điều kiện chủ yếu áp dụng khi Compose khởi động service | Bổ sung retry, timeout và cơ chế giám sát/phục hồi |
| `wait backend` giữ terminal chờ dù backend healthy | `docker compose wait` đợi **container dừng** | Dùng `up --wait` để chờ readiness |
| Service job kết thúc nhưng CI lại báo PASS | Chỉ đợi container dừng, không đọc exit code | Kiểm tra `.State.ExitCode` hoặc dùng `--exit-code-from` / `run --rm` |
| Test kết nối tới `localhost:5432` từ API container bị lỗi | `localhost` là chính container API, không phải PostgreSQL | Dùng tên service `db:5432` trên network chung |
| Thay YAML healthcheck rồi `restart`, hành vi vẫn cũ | Restart không tạo lại container để áp dụng cấu hình mới | `docker compose config` rồi `up -d`, quan sát container mới |
| DB lần đầu healthy chậm, các lần sau nhanh | Volume đã có dữ liệu nên bỏ qua phần khởi tạo đầu | Test cả đường khởi tạo sạch và dữ liệu nâng cấp; quản lý volume an toàn |
| Container repeatedly restarts nên chưa ready | Tiến trình PID 1 thoát, restart policy hoặc config sai | Xem `ps -a`, log, exit code và giới hạn tài nguyên |

### Bộ lệnh quan sát không phá hủy

```bash
# Kiểm tra mô hình Compose sau nội suy
docker compose -p ready-healthy --profile healthy config

# Cả container đang chạy và đã dừng
docker compose -p ready-healthy --profile healthy ps -a

# Theo dõi log backend và client
docker compose -p ready-healthy --profile healthy logs --tail=100 backend client-healthy

# Lấy ID backend để inspect trạng thái
docker compose -p ready-healthy ps -q backend

# Xem phiên bản/cờ hỗ trợ của CLI đang dùng
docker compose version
docker compose up --help
```

Khi truy vấn Docker inspect, `.State.Health.Log` có thể chứa kết quả những lần healthcheck gần đây nếu container có healthcheck. Chỉ xuất log hoặc `docker compose config` cho nơi có quyền phù hợp; chúng có thể chứa đường dẫn, endpoint hoặc giá trị nhạy cảm do ứng dụng in ra.

### Phân biệt lỗi DNS, listener và readiness

Nếu từ client request `http://backend:8000/` lỗi, điều tra theo thứ tự:

1. **Network:** client và backend có ở chung Docker network không? Tên service có đúng không?
2. **DNS:** service name `backend` có được phân giải từ client không?
3. **Listener:** backend đã bind `0.0.0.0:8000` (hoặc IP container phù hợp) chưa, hay chỉ bind `127.0.0.1` bên trong backend?
4. **Readiness:** listener có thể nhận request nhưng backend đã đáp ứng điều kiện nghiệp vụ chưa?
5. **Auth/config:** secrets, database permissions, schema và biến runtime có đúng không?

Không sửa sự cố readiness bằng cách thêm `ports` ra host nếu client vốn cùng network. `ports` publish host port; kết nối service-to-service dùng cổng **container** và tên DNS trên network Compose.

## 13. Bài tập tự kiểm tra

### Câu 1. Chạy chưa đồng nghĩa sẵn sàng

Container PostgreSQL đã `running`, nhưng API kết nối `db:5432` thất bại trong 5 giây đầu. Có thể kết luận PostgreSQL container không chạy đúng không?

**Đáp án gợi ý:** Chưa. Tiến trình container chạy không đồng nghĩa database đã chấp nhận kết nối. Xem healthcheck, log DB, khả năng lắng nghe và cấu hình kết nối; dùng `service_healthy`, timeout và retry.

### Câu 2. Short syntax của `depends_on`

```yaml
services:
  api:
    depends_on:
      - db
```

Compose chờ gì ở `db`?

**Đáp án gợi ý:** Chủ yếu chờ `db` được **start**, không phải đợi database healthy. Cú pháp long syntax `condition: service_healthy` cần có healthcheck để chờ readiness.

### Câu 3. Healthcheck sai tiêu chí

API có healthcheck `test: ["CMD", "true"]`. Container báo `healthy`. Có thể dùng tín hiệu này để chứng minh API phản hồi HTTP không?

**Đáp án gợi ý:** Không. Probe luôn thành công mà không kiểm tra HTTP. Healthy chỉ phản ánh lệnh test, nên cần probe có ý nghĩa như request đến `/ready` cùng timeout và tiêu chí phù hợp.

### Câu 4. Phải chờ migration hay chờ database healthy?

API đòi database đã migrate xong, nhưng `pg_isready` thành công ngay khi PostgreSQL chấp nhận kết nối. Chỉ dùng `depends_on: db: condition: service_healthy` có đủ không?

**Đáp án gợi ý:** Không nhất thiết. Cần job migration/seed hoàn tất, ví dụ service migration phụ thuộc database healthy, còn API phụ thuộc migration với `service_completed_successfully`; đồng thời kiểm soát tương thích schema và retry.

### Câu 5. `up --wait` khi không có healthcheck

Một service chạy Python, ngủ 20 giây rồi mới mở HTTP listener. Không có healthcheck. `docker compose up -d --wait` có chắc đợi HTTP sẵn sàng không?

**Đáp án gợi ý:** Không. Với service không có healthcheck, `running` có thể đủ để `--wait` hoàn tất. Cần thêm healthcheck HTTP hoặc bước kiểm thử readiness khác.

### Câu 6. `docker compose wait` đang chờ cái gì?

Một developer chạy `docker compose wait backend` với web server chạy liên tục. Lệnh không trả quyền điều khiển mặc dù health đã `healthy`. Vì sao?

**Đáp án gợi ý:** `compose wait` đợi **container dừng**, không đợi sẵn sàng. Để chờ running/healthy, dùng `up --wait`; để chờ batch kết thúc, dùng `wait` với job hữu hạn và kiểm tra exit code.

### Câu 7. Dependency hỏng sau khi API đã chạy

API đã được start sau khi Redis healthy. Nửa giờ sau Redis unhealthy. Compose có tự restart API vì `depends_on: condition: service_healthy` không?

**Đáp án gợi ý:** Không mặc nhiên. Điều kiện này phối hợp lúc Compose khởi động service; hệ thống cần retry, timeout, health monitoring và chính sách phục hồi phù hợp khi dependency hỏng về sau.

### Câu 8. So sánh hai project trong lab

Lần `ready-started`, client thoát mã 10; lần `ready-healthy`, client thoát 0. Sự khác biệt đến từ đâu, nếu cả hai cùng gọi `http://backend:8000/`?

**Đáp án gợi ý:** Khác ở điều kiện `depends_on`: `service_started` cho chạy khi container đã start nhưng backend có thể vẫn ngủ; `service_healthy` đợi healthcheck HTTP thành công. Kết quả thực tế có thể phụ thuộc timing, nhưng ý nghĩa đảm bảo là khác nhau.

### Câu 9. Healthcheck có tự ngăn dữ liệu lỗi?

PostgreSQL healthy, nhưng một migration lỗi làm schema chỉ được cập nhật một phần. Docker báo DB healthy. Điều đó chứng minh gì?

**Đáp án gợi ý:** Chỉ chứng minh phép kiểm tra DB đã khai báo thành công (thường là khả năng nhận kết nối). Schema/transaction/migration phải được kiểm soát bằng quy trình riêng, có backup và kiểm tra dữ liệu; healthcheck không thay thế kiểm thử tương thích nghiệp vụ.

## 14. Checklist khi thiết kế startup cho nhiều service

- [ ] Tôi phân biệt **container đang running** với **dịch vụ đáp ứng readiness**.
- [ ] Tôi không coi `depends_on` dạng danh sách ngắn là cơ chế chờ database sẵn sàng.
- [ ] Tôi dùng `condition: service_healthy` khi phụ thuộc thực sự cần đạt health trước khi chạy service khác.
- [ ] Dependency có healthcheck **thực thi được trong image** và đo điều kiện hữu ích.
- [ ] Tôi phân biệt `running`, `healthy`, `unhealthy` và `exited` khi xem `ps`/`inspect`.
- [ ] Tôi có timeout, retry và báo lỗi rõ ràng cho kết nối có thể mất sau khi khởi động.
- [ ] Tôi không xem `up --wait` là cách kiểm tra nghiệp vụ đầy đủ nếu service không có healthcheck.
- [ ] Tôi dùng `service_completed_successfully` hoặc cơ chế exit code phù hợp cho job migration/test hữu hạn.
- [ ] Tôi không dùng `docker compose wait` để chờ web server healthy.
- [ ] Tôi không mở host port không cần thiết chỉ để hai service cùng network giao tiếp.
- [ ] Tôi không đưa mật khẩu production vào healthcheck/YAML/log; có phương án quản lý secrets phù hợp.
- [ ] Tôi quản lý volume database/seed và migration riêng, không xóa dữ liệu để khắc phục mọi lỗi startup.
- [ ] Tôi thử cả **cold start** và lần start với dữ liệu đã có, đặc biệt trong kiểm thử tích hợp.
- [ ] Tôi dùng cùng project name, bộ file `-f`, env source và Docker context khi kiểm tra, khởi động và dọn stack.

**Ghi nhớ:** **`running`** cho biết tiến trình chính còn hoạt động; **`healthy`** cho biết healthcheck do bạn định nghĩa đã thành công. Với Docker Compose, **`service_started` chỉ chờ khởi động**, còn **`service_healthy` chờ dependency đạt health trước khi service phụ thuộc bắt đầu**. Kể cả khi đã healthy, ứng dụng vẫn cần retry, timeout, kiểm soát migration và giám sát lỗi sau khởi động. Thiết kế đúng ranh giới này giúp stack đa container tránh race condition, test CI ít chập chờn và triển khai đáng tin cậy hơn.
